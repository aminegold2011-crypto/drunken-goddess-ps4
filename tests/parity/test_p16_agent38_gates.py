#!/usr/bin/env python3
"""Original-exe gate-table conformance for the p16 agent-38 C++ host.

Compiles the committed ``tools/parity/p16_agent38_host.cpp`` (the real host
translation unit, with ``main`` renamed) together with the recovered search /
scoring / Fam runtime sources and drives its ``advance_challenge_rounds``
against the recovered p06 oracle on the full gate table of the original
``0x144e13590`` challenge-skip routine.

Every gate (and every diagnostic reason) of the native routine is exercised:

  0x144e135ad call 0x144480680 (never blocks) ; [rbx+0x2d0] != null
  0x144e135ca data.max_level > 1
  0x144e135d9 player.level == max_level
  0x144e135ea level record lookup non-null
  0x144e135fb record+0x90 enabled != 0
  0x144e1360d GetSkipCost 0x144e0a690 == cost_arg   (raw compare!)
  0x144e1362b win+1 (32-bit inc) >= 1
  0x144e13633 N > 0
  0x144e13637 cost_arg >= 0
  0x144e1363c coins >= cost_arg
  0x144e13647 required_wins > 0
  0x144e1364f (int64)(win+1) + N <= required_wins

Two host fidelity defects found by this table (fixed in the same change):

  * empty-but-present ``skip_options`` was treated like an absent key and
    accepted via the p06 default table; the original ``GetSkipCost`` walks the
    record array at +0x40/+0x48 and returns -1 (0x144e0a6cd) for an empty
    array, so the call must be rejected ``cost_mismatch``;
  * a missing option with ``cost_arg == -1`` short-circuited to
    ``cost_mismatch`` instead of passing the raw compare and failing
    ``negative_cost`` at 0x144e13637.

The test skips cleanly when no C++17 compiler or recovered runtime sources are
present in the tree.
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

HARNESS = r'''
#define main p16_agent38_host_original_main
#include "p16_agent38_host.cpp"
#undef main

#include <cstdio>
#include <string>

namespace {
struct GateCase {
  const char* name;
  int variant;
  int max_level;
  int player_level;
  int win_count;
  int coins;
  int touched;
  int N;
  int cost;
};
const GateCase kCases[] = {
    {"happy", 0, 3, 3, 0, 1000, 0, 5, 400},
    {"second_happy", 0, 3, 3, 5, 600, 1, 5, 400},
    {"exceed_required", 1, 3, 3, 5, 600, 1, 5, 400},
    {"exact_required", 2, 3, 3, 5, 600, 1, 5, 400},
    {"no_data", 3, 0, 3, 0, 1000, 0, 5, 400},
    {"max_level_le_1", 4, 1, 3, 0, 1000, 0, 5, 400},
    {"not_max_level", 0, 3, 2, 0, 1000, 0, 5, 400},
    {"record_missing", 5, 3, 3, 0, 1000, 0, 5, 400},
    {"disabled", 6, 3, 3, 0, 1000, 0, 5, 400},
    {"cost_mismatch", 0, 3, 3, 0, 1000, 0, 5, 399},
    {"missing_option_cost_minus1", 0, 3, 3, 0, 1000, 0, 7, -1},
    {"missing_option_cost_0", 0, 3, 3, 0, 1000, 0, 7, 0},
    {"win_intmax", 0, 3, 3, 2147483647, 1000, 0, 5, 400},
    {"n_zero", 0, 3, 3, 0, 1000, 0, 0, 400},
    {"n_negative", 0, 3, 3, 0, 1000, 0, -5, 400},
    {"cost_negative", 0, 3, 3, 0, 1000, 0, 5, -1},
    {"insufficient_coins", 0, 3, 3, 0, 399, 0, 5, 400},
    {"required_wins_zero", 7, 3, 3, 0, 1000, 0, 5, 400},
    {"required_wins_negative", 8, 3, 3, 0, 1000, 0, 5, 400},
    {"empty_options_present_default_5", 9, 3, 3, 0, 1000, 0, 5, 400},
    {"empty_options_present_cost_minus1", 9, 3, 3, 0, 1000, 0, 7, -1},
    {"option_negative_cost_match", 10, 3, 3, 0, 1000, 0, 5, -1},
    {"coins_zero", 0, 3, 3, 0, 0, 0, 5, 400},
    {"n_zero_option_zero", 11, 3, 3, 0, 1000, 0, 0, 400},
    {"absent_options_default_5", 12, 3, 3, 0, 1000, 0, 5, 400},
    {"absent_options_n7_cost_minus1", 12, 3, 3, 0, 1000, 0, 7, -1},
};
std::string Escape(const std::string& s) {
  std::string o = "\"";
  for (char c : s) {
    if (c == '"' || c == '\\') o += '\\';
    o += c;
  }
  return o + "\"";
}
}  // namespace

int main() {
  for (const auto& c : kCases) {
    ChallengeData data;
    data.max_level = c.max_level;
    data.cur_level = c.max_level;
    if (c.variant != 3 && c.variant != 4 && c.variant != 5) {
      ChallengeRecord rec;
      rec.enabled = c.variant != 6;
      rec.required_wins = 20;
      if (c.variant == 1) rec.required_wins = 10;
      if (c.variant == 2) rec.required_wins = 11;
      if (c.variant == 7) rec.required_wins = 0;
      if (c.variant == 8) rec.required_wins = -3;
      if (c.variant == 12) {
        rec.has_skip_options = false;  // key absent -> p06 default table
      } else {
        rec.has_skip_options = true;
        if (c.variant == 10) {
          rec.skip_options = {{5, -1}};
        } else if (c.variant == 11) {
          rec.skip_options = {{0, 400}, {5, 400}};
        } else if (c.variant != 9) {  // 9 = present but empty map
          rec.skip_options = {{5, 400}, {10, 800}};
        }
      }
      data.records.emplace(c.max_level, rec);
    }
    ChallengePlayer p;
    p.level = c.player_level;
    p.win_count = c.win_count;
    p.coins = c.coins;
    p.touched_41a = c.touched;
    const ChallengeAdvanceResult r = advance_challenge_rounds(
        p, c.variant == 3 ? nullptr : &data, c.N, c.cost);
    std::printf(
        "{\"name\":%s,\"ok\":%s,\"reason\":%s,\"coins\":%d,\"win_count\":%d,"
        "\"touched\":%d}\n",
        Escape(c.name).c_str(), r.ok ? "true" : "false", Escape(r.reason).c_str(),
        p.coins, p.win_count, p.touched_41a);
  }
  return 0;
}
'''

CASES = [
    ("happy", 0, 3, 3, 0, 1000, 0, 5, 400),
    ("second_happy", 0, 3, 3, 5, 600, 1, 5, 400),
    ("exceed_required", 1, 3, 3, 5, 600, 1, 5, 400),
    ("exact_required", 2, 3, 3, 5, 600, 1, 5, 400),
    ("no_data", 3, 0, 3, 0, 1000, 0, 5, 400),
    ("max_level_le_1", 4, 1, 3, 0, 1000, 0, 5, 400),
    ("not_max_level", 0, 3, 2, 0, 1000, 0, 5, 400),
    ("record_missing", 5, 3, 3, 0, 1000, 0, 5, 400),
    ("disabled", 6, 3, 3, 0, 1000, 0, 5, 400),
    ("cost_mismatch", 0, 3, 3, 0, 1000, 0, 5, 399),
    ("missing_option_cost_minus1", 0, 3, 3, 0, 1000, 0, 7, -1),
    ("missing_option_cost_0", 0, 3, 3, 0, 1000, 0, 7, 0),
    ("win_intmax", 0, 3, 3, 2147483647, 1000, 0, 5, 400),
    ("n_zero", 0, 3, 3, 0, 1000, 0, 0, 400),
    ("n_negative", 0, 3, 3, 0, 1000, 0, -5, 400),
    ("cost_negative", 0, 3, 3, 0, 1000, 0, 5, -1),
    ("insufficient_coins", 0, 3, 3, 0, 399, 0, 5, 400),
    ("required_wins_zero", 7, 3, 3, 0, 1000, 0, 5, 400),
    ("required_wins_negative", 8, 3, 3, 0, 1000, 0, 5, 400),
    ("empty_options_present_default_5", 9, 3, 3, 0, 1000, 0, 5, 400),
    ("empty_options_present_cost_minus1", 9, 3, 3, 0, 1000, 0, 7, -1),
    ("option_negative_cost_match", 10, 3, 3, 0, 1000, 0, 5, -1),
    ("coins_zero", 0, 3, 3, 0, 0, 0, 5, 400),
    ("n_zero_option_zero", 11, 3, 3, 0, 1000, 0, 0, 400),
    ("absent_options_default_5", 12, 3, 3, 0, 1000, 0, 5, 400),
    ("absent_options_n7_cost_minus1", 12, 3, 3, 0, 1000, 0, 7, -1),
]


def load_oracle():
    spec = importlib.util.spec_from_file_location("p16_gate_p06_oracle", ORACLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def oracle_row(oracle, case):
    name, variant, max_level, player_level, win, coins, touched, n, cost = case
    if variant == 3:
        data = {}
    elif variant == 4:
        data = {"max_level": 1, "records": {}}
    elif variant == 5:
        data = {"max_level": 3, "records": {}}
    else:
        rec = {"enabled": variant != 6, "required_wins": 20}
        if variant == 1:
            rec["required_wins"] = 10
        if variant == 2:
            rec["required_wins"] = 11
        if variant == 7:
            rec["required_wins"] = 0
        if variant == 8:
            rec["required_wins"] = -3
        if variant == 9:
            rec["skip_options"] = {}
        elif variant == 10:
            rec["skip_options"] = {"5": -1}
        elif variant == 11:
            rec["skip_options"] = {"0": 400, "5": 400}
        elif variant == 12:
            pass  # key absent -> p06 default table
        else:
            rec["skip_options"] = {"5": 400, "10": 800}
        data = {"max_level": max_level, "records": {str(max_level): rec}}
    player = {
        "level": player_level,
        "win_count": win,
        "coins": coins,
        "touched_41a": touched,
    }
    result = oracle.advance_challenge_rounds(player, data, n, cost)
    return {
        "name": name,
        "ok": result["ok"],
        "reason": result.get("reason", ""),
        "coins": player["coins"],
        "win_count": player["win_count"],
        "touched": player.get("touched_41a", 0),
    }


class TestChallengeGateTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = None
        for name in ("g++", "clang++", "c++"):
            found = shutil.which(name)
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
        if not ORACLE_PATH.is_file():
            raise unittest.SkipTest("p06 oracle missing")
        cls.tmp = tempfile.TemporaryDirectory(prefix="p16_gate_")
        tmpdir = Path(cls.tmp.name)
        harness = tmpdir / "gate_harness.cpp"
        harness.write_text(HARNESS, encoding="utf-8")
        exe = tmpdir / ("gate_harness.exe" if os.name == "nt" else "gate_harness")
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
        proc = subprocess.run(
            argv, cwd=str(REPO_ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
        )
        if proc.returncode != 0:
            raise AssertionError(f"gate harness compile failed:\n{proc.stderr}")
        run = subprocess.run(
            [str(exe)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60
        )
        if run.returncode != 0:
            raise AssertionError(f"gate harness failed rc={run.returncode}:\n{run.stderr}")
        cls.host_rows = [json.loads(line) for line in run.stdout.splitlines() if line.strip()]
        cls.oracle = load_oracle()

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "tmp"):
            cls.tmp.cleanup()

    def test_all_gate_cases_match_oracle(self) -> None:
        expected = [oracle_row(self.oracle, case) for case in CASES]
        self.assertEqual(len(self.host_rows), len(expected))
        for exp, got in zip(expected, self.host_rows):
            self.assertEqual(got, exp, f"gate case {exp['name']} diverged from p06 oracle")

    def test_rejection_paths_do_not_mutate(self) -> None:
        by_name = {row["name"]: row for row in self.host_rows}
        initial = {case[0]: case for case in CASES}
        for name, row in by_name.items():
            if row["ok"]:
                continue
            _, _v, _ml, _pl, win, coins, touched, _n, _cost = initial[name]
            self.assertEqual(row["coins"], coins, name)
            self.assertEqual(row["win_count"], win, name)
            self.assertEqual(row["touched"], touched, name)
        self.assertEqual(by_name["exceed_required"]["reason"], "exceeds_required_wins")
        self.assertEqual(by_name["exceed_required"]["win_count"], 5)
        self.assertEqual(by_name["exceed_required"]["coins"], 600)

    def test_empty_present_options_rejected_like_native_getskipcost(self) -> None:
        by_name = {row["name"]: row for row in self.host_rows}
        row = by_name["empty_options_present_default_5"]
        self.assertFalse(row["ok"])
        self.assertEqual(row["reason"], "cost_mismatch")
        # Absent key keeps the p06 oracle default table and accepts.
        default_row = by_name["absent_options_default_5"]
        self.assertTrue(default_row["ok"])
        self.assertEqual(default_row["coins"], 600)
        self.assertEqual(default_row["win_count"], 5)

    def test_missing_option_negative_cost_reason_order(self) -> None:
        by_name = {row["name"]: row for row in self.host_rows}
        # 0x144e13612 raw compare passes -1 == -1, rejection happens at
        # 0x144e13637 (cost_arg >= 0) -> negative_cost, not cost_mismatch.
        self.assertEqual(by_name["missing_option_cost_minus1"]["reason"], "negative_cost")
        self.assertEqual(by_name["option_negative_cost_match"]["reason"], "negative_cost")
        self.assertEqual(by_name["absent_options_n7_cost_minus1"]["reason"], "negative_cost")

    def test_int32_win_plus_one_wrap_and_exact_boundary(self) -> None:
        by_name = {row["name"]: row for row in self.host_rows}
        self.assertEqual(by_name["win_intmax"]["reason"], "win_plus_one_nonpositive")
        self.assertTrue(by_name["exact_required"]["ok"])
        self.assertEqual(by_name["exact_required"]["win_count"], 10)
        self.assertEqual(by_name["exact_required"]["coins"], 200)


if __name__ == "__main__":
    unittest.main()
