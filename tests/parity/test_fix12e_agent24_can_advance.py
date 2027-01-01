#!/usr/bin/env python3
"""fix12e agent-24 regression: CanAdvanceChallenge 0x144e08170 32-bit wrap.

Found while independently emulating the original exe's challenge gate routines
(see reports/evidence/fix12e/agent-24/exe_gate_differential.py):

  * 0x144e08212..0x144e0821d does ``mov eax,[rdi+0x274]; inc eax; cmp eax,1;
    jl reject`` -- a 32-bit increment, so ``win_count == INT_MAX`` wraps to
    INT_MIN and is rejected.
  * 0x144e08236..0x144e0823f does ``movsxd rcx,eax; add rcx,rbx; cmp rcx,rdx;
    jg reject`` -- sign-extended 32-bit wrapped win+1 plus N compared in 64-bit
    against sign-extended required_wins.

The pre-fix host helper (``tools/parity/p16_agent38_host.cpp``), the recovered
runtime (``src/gameplay/search_collection.cpp native_can_advance_challenge``)
and the p06 oracle used ``win + 1 < 1`` / ``(win + 1) + N > required`` in
C++ signed ``int`` / unbounded Python arithmetic.  GCC folds the signed
overflow (UB) and the host returned ``true`` for ``win_count == INT_MAX``
where the original exe rejects; a large ``required_wins`` exposes the same
class of 32-bit overflow in the final sum.  All three now model the native
32-bit wrap explicitly.

The test compiles the real host translation unit and the recovered runtime
and checks host, runtime and p06 oracle against expectations derived from the
emulated original exe on 25 edge cases.
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
HOST_SRC = REPO_ROOT / "tools" / "parity" / "p16_agent38_host.cpp"
ORACLE_PATH = REPO_ROOT / "tools" / "gameplay" / "p06_search_rules_oracle.py"
RUNTIME_SOURCES = [
    REPO_ROOT / "src" / "gameplay" / "search_collection.cpp",
    REPO_ROOT / "src" / "gameplay" / "scoring_recovered.cpp",
    REPO_ROOT / "src" / "gameplay" / "fam_skill_runtime.cpp",
    REPO_ROOT / "src" / "gameplay" / "data" / "json.cpp",
]

# name, max_level, player_level, win, coins, rec_present, enabled,
# required_wins, options_present, options, N, expected
CASES = [
    ("happy_n5", 3, 3, 0, 1000, 1, 1, 20, 1, [(5, 400), (10, 800)], 5, True),
    ("happy_n10", 3, 3, 0, 1000, 1, 1, 20, 1, [(5, 400), (10, 800)], 10, True),
    ("edge_exact", 3, 3, 9, 1000, 1, 1, 20, 1, [(5, 400), (10, 800)], 10, True),
    ("over_required", 3, 3, 10, 1000, 1, 1, 20, 1, [(5, 400), (10, 800)], 10, False),
    ("win_intmax_wrap", 3, 3, 2147483647, 1000, 1, 1, 20, 1,
     [(5, 400), (10, 800)], 5, False),
    ("win_intmax_req_intmax", 3, 3, 2147483647, 1000, 1, 1, 2147483647, 1,
     [(5, 400), (10, 800)], 5, False),
    ("win_intmax_minus1_sum64", 3, 3, 2147483646, 1000, 1, 1, 2147483647, 1,
     [(5, 400), (10, 800)], 5, False),
    ("win_neg1", 3, 3, -1, 1000, 1, 1, 20, 1, [(5, 400), (10, 800)], 5, False),
    ("win_intmin", 3, 3, -2147483648, 1000, 1, 1, 20, 1,
     [(5, 400), (10, 800)], 5, False),
    ("n_zero", 3, 3, 0, 1000, 1, 1, 20, 1, [(5, 400), (10, 800)], 0, False),
    ("n_negative", 3, 3, 0, 1000, 1, 1, 20, 1, [(5, 400), (10, 800)], -5, False),
    ("coins_short", 3, 3, 0, 399, 1, 1, 20, 1, [(5, 400), (10, 800)], 5, False),
    ("coins_exact", 3, 3, 0, 400, 1, 1, 20, 1, [(5, 400), (10, 800)], 5, True),
    ("disabled", 3, 3, 0, 1000, 1, 0, 20, 1, [(5, 400), (10, 800)], 5, False),
    ("required_zero", 3, 3, 0, 1000, 1, 1, 0, 1, [(5, 400), (10, 800)], 5, False),
    ("required_neg", 3, 3, 0, 1000, 1, 1, -3, 1, [(5, 400), (10, 800)], 5, False),
    ("missing_option", 3, 3, 0, 1000, 1, 1, 20, 1, [(5, 400), (10, 800)], 7, False),
    ("empty_options_present", 3, 3, 0, 1000, 1, 1, 20, 1, [], 5, False),
    ("absent_options_default", 3, 3, 0, 1000, 1, 1, 20, 0, [], 10, True),
    ("not_max_level", 3, 2, 0, 1000, 1, 1, 20, 1, [(5, 400), (10, 800)], 5, False),
    ("max_level_le_1", 1, 1, 0, 1000, 1, 1, 20, 1, [(5, 400), (10, 800)], 5, False),
    ("record_missing", 3, 3, 0, 1000, 0, 1, 20, 1, [(5, 400), (10, 800)], 5, False),
    ("negative_option_cost", 3, 3, 0, 1000, 1, 1, 20, 1, [(5, -1)], 5, False),
    ("option_zero_rounds", 3, 3, 0, 1000, 1, 1, 20, 1, [(0, 400), (5, 400)], 0, False),
    ("win_intmax_n0", 3, 3, 2147483647, 1000, 1, 1, 20, 1,
     [(5, 400), (10, 800)], 0, False),
]

HARNESS_HEAD = r'''
#define main p16_agent38_host_original_main
#include "p16_agent38_host.cpp"
#undef main

#include <cstdio>

namespace {
struct CanCase {
  const char* name;
  int max_level;
  int player_level;
  int win;
  int coins;
  int rec_present;
  int enabled;
  int required_wins;
  int options_present;
  int opt_count;
  int opt_rounds[2];
  int opt_costs[2];
  int n;
  int expected;
};
const CanCase kCases[] = {
__CASES__
};
}  // namespace

int main() {
  for (const auto& c : kCases) {
    ChallengeData hd;
    hd.max_level = c.max_level;
    hd.cur_level = c.max_level;
    if (c.rec_present) {
      ChallengeRecord r;
      r.enabled = c.enabled != 0;
      r.required_wins = c.required_wins;
      r.has_skip_options = c.options_present != 0;
      for (int i = 0; i < c.opt_count; ++i) {
        r.skip_options[c.opt_rounds[i]] = c.opt_costs[i];
      }
      hd.records.emplace(c.max_level, r);
    }
    ChallengePlayer hp;
    hp.level = c.player_level;
    hp.win_count = c.win;
    hp.coins = c.coins;
    const bool host_ok = can_advance_challenge(hp, hd, c.n);

    search::NativeChallengeData nd;
    nd.max_level = c.max_level;
    nd.has_cur_level = true;
    nd.cur_level = c.max_level;
    if (c.rec_present) {
      search::NativeChallengeRecord nr;
      nr.enabled = c.enabled != 0;
      nr.required_wins = c.required_wins;
      nr.has_skip_options = c.options_present != 0;
      for (int i = 0; i < c.opt_count; ++i) {
        nr.skip_options.push_back({c.opt_rounds[i], c.opt_costs[i]});
      }
      nd.records.emplace(c.max_level, nr);
    }
    search::NativeChallengePlayer np;
    np.level = c.player_level;
    np.win_count = c.win;
    np.coins = c.coins;
    const bool runtime_ok = search::native_can_advance_challenge(np, &nd, c.n);
    std::printf(
        "{\"name\":\"%s\",\"host\":%s,\"runtime\":%s,\"expected\":%s}\n",
        c.name, host_ok ? "true" : "false", runtime_ok ? "true" : "false",
        c.expected ? "true" : "false");
  }
  return 0;
}
'''


def load_oracle():
    spec = importlib.util.spec_from_file_location("fix12e_a24_p06_oracle", ORACLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def oracle_inputs(case):
    (name, max_level, player_level, win, coins, rec_present, enabled,
     required_wins, options_present, options, n, expected) = case
    if rec_present:
        rec = {"enabled": bool(enabled), "required_wins": required_wins}
        if options_present:
            rec["skip_options"] = {str(k): v for k, v in options}
        data = {"max_level": max_level, "records": {str(max_level): rec}}
    else:
        data = {"max_level": max_level, "records": {}}
    player = {"level": player_level, "win_count": win, "coins": coins,
              "touched_41a": 0}
    return player, data, n, expected


class TestCanAdvanceChallengeInt32Wrap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = None
        for candidate in ("g++", "clang++", "c++"):
            found = shutil.which(candidate)
            if found:
                compiler = found
                break
        if compiler is None:
            raise unittest.SkipTest("no C++17 compiler on PATH")
        missing = [str(p.relative_to(REPO_ROOT)) for p in RUNTIME_SOURCES if not p.is_file()]
        if missing:
            raise unittest.SkipTest(
                "recovered runtime sources not merged in this tree: " + ", ".join(missing)
            )
        if not HOST_SRC.is_file() or not ORACLE_PATH.is_file():
            raise unittest.SkipTest("p16 host or p06 oracle missing")
        cls.tmp = tempfile.TemporaryDirectory(prefix="fix12e_can_advance_")
        tmpdir = Path(cls.tmp.name)
        entries = []
        for case in CASES:
            (name, max_level, player_level, win, coins, rec_present, enabled,
             required_wins, options_present, options, n, expected) = case
            pad = list(options) + [(0, 0)] * (2 - len(options))
            entries.append(
                '{"%s", %d, %d, %d, %d, %d, %d, %d, %d, %d, {%d, %d}, {%d, %d}, %d, %d},'
                % (
                    name,
                    max_level,
                    player_level,
                    win,
                    coins,
                    rec_present,
                    1 if enabled else 0,
                    required_wins,
                    1 if options_present else 0,
                    len(options),
                    pad[0][0],
                    pad[1][0],
                    pad[0][1],
                    pad[1][1],
                    n,
                    1 if expected else 0,
                )
            )
        source = HARNESS_HEAD.replace("__CASES__", "\n    ".join(entries))
        harness = tmpdir / "can_advance_harness.cpp"
        harness.write_text(source, encoding="utf-8")
        exe = tmpdir / ("can_advance_harness.exe" if os.name == "nt" else "can_advance_harness")
        argv = [
            compiler,
            "-std=c++17",
            "-O0",
            f"-I{REPO_ROOT / 'tools' / 'parity'}",
            f"-I{REPO_ROOT / 'src'}",
            str(harness),
            *[str(src) for src in RUNTIME_SOURCES],
            "-o",
            str(exe),
        ]
        proc = subprocess.run(argv, cwd=str(REPO_ROOT), capture_output=True, text=True)
        if proc.returncode != 0:
            raise AssertionError("can_advance harness compile failed:\n" + proc.stderr)
        run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
        if run.returncode != 0:
            raise AssertionError("can_advance harness run failed:\n" + run.stderr)
        cls.rows = [json.loads(line) for line in run.stdout.splitlines() if line.strip()]
        cls.oracle = load_oracle()

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "tmp"):
            cls.tmp.cleanup()

    def test_host_runtime_and_oracle_match_exe_expectations(self) -> None:
        self.assertEqual(len(self.rows), len(CASES))
        for row, case in zip(self.rows, CASES):
            self.assertEqual(row["name"], case[0])
            self.assertEqual(row["host"], case[11], f"{case[0]} host vs exe")
            self.assertEqual(row["runtime"], case[11], f"{case[0]} runtime vs exe")
            self.assertEqual(row["expected"], case[11])
            player, data, n, expected = oracle_inputs(case)
            self.assertEqual(
                self.oracle.can_advance_challenge(player, data, n),
                expected,
                f"{case[0]} p06 oracle vs exe",
            )

    def test_intmax_win_plus_one_wrap_is_rejected(self) -> None:
        by_name = {row["name"]: row for row in self.rows}
        for name in (
            "win_intmax_wrap",
            "win_intmax_req_intmax",
            "win_intmax_minus1_sum64",
            "win_neg1",
            "win_intmin",
        ):
            self.assertFalse(by_name[name]["host"], name)
            self.assertFalse(by_name[name]["runtime"], name)

    def test_intmax_minus_one_required_intmax_uses_64bit_sum(self) -> None:
        by_name = {row["name"]: row for row in self.rows}
        self.assertEqual(
            by_name["win_intmax_minus1_sum64"],
            {
                "name": "win_intmax_minus1_sum64",
                "host": False,
                "runtime": False,
                "expected": False,
            },
        )


if __name__ == "__main__":
    unittest.main()
