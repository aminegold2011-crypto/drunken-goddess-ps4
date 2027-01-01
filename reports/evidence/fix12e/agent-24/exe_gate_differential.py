#!/usr/bin/env python3
"""Independent original-exe differential for the p16_agent38 challenge gates.

Agent-24 (fix12e helper) audit of the p16_agent38 host challenge helpers.
The committed gate-table test compares the host helper against the p06
recovered oracle (26 cases).  This script adds the missing independent leg:
it emulates the ORIGINAL shipping executable's ``AdvanceChallengeRounds``
(VA 0x144e13590) and ``CanAdvanceChallenge`` (VA 0x144e08170) with Unicorn,
letting the original ``GetSkipCost`` (0x144e0a690) run natively, and compares
the exe results against both the host helper output and the p06 oracle on the
26 gate-table cases plus 300 deterministic randomized cases.

Only the three external calls that touch Unreal containers (record lookup
0x144e0aec0, SetLevelWinCount 0x144e12a30, mark-dirty/broadcast 0x144e0d290)
plus the coin broadcast (0x142302eb0) are hooked; all gate instructions and
the GetSkipCost array scan are executed directly from the exe bytes.

Requires: capstone/pefile not needed here; unicorn + pefile + g++.
Attribution-free local evidence script; not part of the game runtime.

Usage:
  python reports/evidence/fix12e/agent-24/exe_gate_differential.py \
      --out reports/evidence/fix12e/agent-24/exe_gate_differential.json
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pefile
import unicorn
from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64, UC_PROT_ALL
from unicorn.x86_const import (
    UC_X86_REG_RAX,
    UC_X86_REG_RBX,
    UC_X86_REG_RCX,
    UC_X86_REG_RDX,
    UC_X86_REG_R8,
    UC_X86_REG_RIP,
    UC_X86_REG_RSP,
)

REPO = Path(__file__).resolve().parents[4]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
GATES_TEST = REPO / "tests" / "parity" / "test_p16_agent38_gates.py"
ORACLE_PATH = REPO / "tools" / "gameplay" / "p06_search_rules_oracle.py"

VA_ADVANCE = 0x144E13590
VA_CAN_ADVANCE = 0x144E08170
VA_GET_SKIP_COST = 0x144E0A690  # executed natively
VA_LOOKUP = 0x144E0AEC0
VA_SET_WIN = 0x144E12A30
VA_MARK_DIRTY = 0x144E0D290
VA_COIN_BROADCAST = 0x142302EB0

STACK_BASE = 0x70000000
STACK_SIZE = 0x200000
HEAP_BASE = 0x60000000
HEAP_SIZE = 0x1000000
SENTINEL = 0x50000000

I32_MIN = -0x80000000


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def u32(v: int) -> int:
    return v & 0xFFFFFFFF


def i32(v: int) -> int:
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v >= 0x80000000 else v


class ExeGateEmulator:
    def __init__(self, exe_path: Path):
        raw = exe_path.read_bytes()
        self.exe_sha256 = hashlib.sha256(raw).hexdigest()
        self.exe_bytes = len(raw)
        pe = pefile.PE(data=raw, fast_load=True)
        self.image_base = pe.OPTIONAL_HEADER.ImageBase
        self.image_size = pe.OPTIONAL_HEADER.SizeOfImage
        self.sections = [
            (s.VirtualAddress, s.PointerToRawData, s.SizeOfRawData) for s in pe.sections
        ]
        self.header_size = pe.OPTIONAL_HEADER.SizeOfHeaders
        self.raw = raw
        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        self.uc.mem_map(self.image_base, self.image_size, UC_PROT_ALL)
        self.uc.mem_write(self.image_base, raw[: self.header_size])
        for vrva, praw, rsize in self.sections:
            if rsize == 0:
                continue
            self.uc.mem_write(self.image_base + vrva, raw[praw : praw + rsize])
        self.uc.mem_map(STACK_BASE, STACK_SIZE, UC_PROT_ALL)
        self.uc.mem_map(HEAP_BASE, HEAP_SIZE, UC_PROT_ALL)
        self.uc.mem_map(SENTINEL, 0x1000, UC_PROT_ALL)
        self.uc.mem_write(SENTINEL, b"\xcc")
        self.heap_ptr = HEAP_BASE
        self.lookup_map: dict[int, dict[int, int]] = {}
        self.uc.hook_add(UC_HOOK_CODE, self._hook_sentinel, begin=SENTINEL, end=SENTINEL)
        self.uc.hook_add(UC_HOOK_CODE, self._hook_lookup, begin=VA_LOOKUP, end=VA_LOOKUP)
        self.uc.hook_add(UC_HOOK_CODE, self._hook_set_win, begin=VA_SET_WIN, end=VA_SET_WIN)
        self.uc.hook_add(UC_HOOK_CODE, self._hook_mark_dirty, begin=VA_MARK_DIRTY, end=VA_MARK_DIRTY)
        self.uc.hook_add(
            UC_HOOK_CODE, self._hook_noop, begin=VA_COIN_BROADCAST, end=VA_COIN_BROADCAST
        )

    # -- memory helpers -----------------------------------------------------
    def alloc(self, size: int) -> int:
        aligned = (size + 15) & ~15
        ptr = self.heap_ptr
        self.heap_ptr += aligned
        if self.heap_ptr > HEAP_BASE + HEAP_SIZE:
            raise RuntimeError("emulator heap exhausted")
        self.uc.mem_write(ptr, b"\x00" * aligned)
        return ptr

    def w8(self, addr: int, value: int) -> None:
        self.uc.mem_write(addr, bytes([value & 0xFF]))

    def w32(self, addr: int, value: int) -> None:
        self.uc.mem_write(addr, u32(value).to_bytes(4, "little"))

    def w64(self, addr: int, value: int) -> None:
        self.uc.mem_write(addr, (value & 0xFFFFFFFFFFFFFFFF).to_bytes(8, "little"))

    def r8(self, addr: int) -> int:
        return self.uc.mem_read(addr, 1)[0]

    def r32(self, addr: int) -> int:
        return int.from_bytes(self.uc.mem_read(addr, 4), "little")

    def r64(self, addr: int) -> int:
        return int.from_bytes(self.uc.mem_read(addr, 8), "little")

    # -- hooks --------------------------------------------------------------
    def _ret_hook(self, rax: int) -> None:
        uc = self.uc
        rsp = uc.reg_read(UC_X86_REG_RSP)
        ret = self.r64(rsp)
        uc.reg_write(UC_X86_REG_RAX, rax & 0xFFFFFFFFFFFFFFFF)
        uc.reg_write(UC_X86_REG_RSP, rsp + 8)
        uc.reg_write(UC_X86_REG_RIP, ret)

    def _hook_sentinel(self, uc, address, size, user_data):
        uc.emu_stop()

    def _hook_noop(self, uc, address, size, user_data):
        self._ret_hook(0)

    def _hook_lookup(self, uc, address, size, user_data):
        # 0x144e0aec0(progress, level): [data+0x120] max_level, level in
        # [1, max_level], record table indexed by (level-1) -> hook table.
        progress = uc.reg_read(UC_X86_REG_RCX)
        level = i32(uc.reg_read(UC_X86_REG_RDX))
        data = self.r64(progress + 0x2D0)
        if data == 0:
            self._ret_hook(0)
            return
        max_level = i32(self.r32(data + 0x120))
        idx = level - 1
        if idx < 0 or idx >= max_level:
            self._ret_hook(0)
            return
        rec = self.lookup_map.get(data, {}).get(level, 0)
        self._ret_hook(rec)

    def _hook_set_win(self, uc, address, size, user_data):
        # 0x144e12a30(progress, new_win): clamp negative to 0, skip store if
        # unchanged, write +0x274.  (record+0x1a0 cosmetic field not compared)
        progress = uc.reg_read(UC_X86_REG_RCX)
        new_win = i32(uc.reg_read(UC_X86_REG_RDX))
        if new_win < 0:
            new_win = 0
        old = i32(self.r32(progress + 0x274))
        if new_win != old:
            self.w32(progress + 0x274, new_win)
        self._ret_hook(0)

    def _hook_mark_dirty(self, uc, address, size, user_data):
        # 0x144e0d290(progress): sets dirty byte +0x41a if not already set.
        progress = uc.reg_read(UC_X86_REG_RCX)
        if self.r8(progress + 0x41A) == 0:
            self.w8(progress + 0x41A, 1)
        self._ret_hook(0)

    # -- case execution -----------------------------------------------------
    def _setup_case(self, case):
        name, variant, max_level, player_level, win, coins, touched, n, cost = case
        self.heap_ptr = HEAP_BASE
        self.lookup_map = {}

        # 8 options pairs [(key,cost)] then record, then data, then progress.
        if variant == 12:
            options = [(5, 400), (10, 800)]
        elif variant == 9:
            options = []
        elif variant == 10:
            options = [(5, -1)]
        elif variant == 11:
            options = [(0, 400), (5, 400)]
        else:
            options = [(5, 400), (10, 800)]

        rec_ptr = 0
        data_ptr = 0
        if variant != 3:
            if variant in (4, 5):
                eff_max = 1 if variant == 4 else 3
                data_ptr = self.alloc(0x140)
                self.w32(data_ptr + 0x120, eff_max)
            else:
                opt_ptr = self.alloc(8 * max(1, len(options)))
                for i, (key, option_cost) in enumerate(options):
                    self.w32(opt_ptr + 8 * i, key)
                    self.w32(opt_ptr + 8 * i + 4, option_cost)
                rec_ptr = self.alloc(0x120)
                enabled = variant != 6
                required_wins = 20
                if variant == 1:
                    required_wins = 10
                elif variant == 2:
                    required_wins = 11
                elif variant == 7:
                    required_wins = 0
                elif variant == 8:
                    required_wins = -3
                self.w8(rec_ptr + 0x90, 1 if enabled else 0)
                self.w32(rec_ptr + 0xA8, required_wins)
                self.w64(rec_ptr + 0x40, opt_ptr)
                self.w32(rec_ptr + 0x48, len(options))
                data_ptr = self.alloc(0x140)
                self.w32(data_ptr + 0x120, max_level)
                self.lookup_map[data_ptr] = {max_level: rec_ptr}

        progress = self.alloc(0x440)
        self.w64(progress + 0x2D0, data_ptr)
        self.w32(progress + 0x19C, player_level)
        self.w32(progress + 0x238, coins)
        self.w32(progress + 0x274, win)
        self.w8(progress + 0x41A, touched)
        self.w32(progress + 0x1DC, 0x11223344)  # should be cleared on success
        self.w8(progress + 0x1E0, 1)
        return progress, data_ptr

    def _call_with_sentinel(self, entry: int, progress: int, edx: int, r8d: int = 0) -> None:
        uc = self.uc
        rsp = STACK_BASE + STACK_SIZE - 0x1000 - 8
        self.w64(rsp, SENTINEL)
        uc.reg_write(UC_X86_REG_RSP, rsp)
        uc.reg_write(UC_X86_REG_RCX, progress)
        uc.reg_write(UC_X86_REG_RDX, u32(edx))
        uc.reg_write(UC_X86_REG_R8, u32(r8d))
        uc.reg_write(UC_X86_REG_RIP, entry)
        uc.emu_start(entry, SENTINEL, count=20000)

    def run_case(self, case) -> dict:
        name, variant, max_level, player_level, win, coins, touched, n, cost = case
        progress, _data_ptr = self._setup_case(case)
        self._call_with_sentinel(VA_ADVANCE, progress, n, cost)
        ok = bool(self.uc.reg_read(UC_X86_REG_RAX) & 0xFF)
        return {
            "name": name,
            "ok": ok,
            "coins": i32(self.r32(progress + 0x238)),
            "win_count": i32(self.r32(progress + 0x274)),
            "touched": self.r8(progress + 0x41A),
            "cleared_1dc": i32(self.r32(progress + 0x1DC)),
            "cleared_1e0": self.r8(progress + 0x1E0),
        }

    def run_can_advance(self, case) -> bool:
        _name, _variant, _ml, _pl, _win, _coins, _touched, n, _cost = case
        progress, _data_ptr = self._setup_case(case)
        self._call_with_sentinel(VA_CAN_ADVANCE, progress, n)
        return bool(self.uc.reg_read(UC_X86_REG_RAX) & 0xFF)


def compile_host_rows(cases, gates_mod, tmpdir: Path):
    compiler = None
    for candidate in ("g++", "clang++", "c++"):
        found = shutil.which(candidate)
        if found:
            compiler = found
            break
    if compiler is None:
        raise RuntimeError("no C++17 compiler")
    harness_text = gates_mod.HARNESS
    entries = []
    for c in cases:
        name, variant, max_level, player_level, win, coins, touched, n, cost = c
        entries.append(
            '{"%s", %d, %d, %d, %d, %d, %d, %d, %d},'
            % (name, variant, max_level, player_level, win, coins, touched, n, cost)
        )
    block = "const GateCase kCases[] = {\n    " + "\n    ".join(entries) + "\n};"
    harness_text, count = re.subn(
        r"const GateCase kCases\[\] = \{.*?\};", lambda _m: block, harness_text, count=1, flags=re.S
    )
    if count != 1:
        raise RuntimeError("could not replace kCases block in HARNESS")
    harness = tmpdir / "exe_gate_host_harness.cpp"
    harness.write_text(harness_text, encoding="utf-8")
    exe = tmpdir / ("exe_gate_host_harness.exe" if os.name == "nt" else "exe_gate_host_harness")
    argv = [
        compiler,
        "-std=c++17",
        "-O0",
        f"-I{gates_mod.REPO_ROOT / 'tools' / 'parity'}",
        f"-I{gates_mod.REPO_ROOT / 'src'}",
        str(harness),
        *[str(src) for src in gates_mod.RUNTIME_SOURCES],
        "-o",
        str(exe),
    ]
    proc = subprocess.run(argv, cwd=str(gates_mod.REPO_ROOT), capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError("host harness compile failed:\n" + proc.stderr)
    run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=120)
    if run.returncode != 0:
        raise RuntimeError("host harness run failed:\n" + run.stderr)
    rows = [json.loads(line) for line in run.stdout.splitlines() if line.strip()]
    return rows


CAN_ADVANCE_HARNESS = r'''
#define main p16_agent38_host_original_main
#include "p16_agent38_host.cpp"
#undef main

#include <cstdio>

namespace {
struct CanCase {
  const char* name;
  int variant;
  int max_level;
  int player_level;
  int win_count;
  int coins;
  int touched;
  int n;
};
const CanCase kCases[] = {
__CASES__
};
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
        rec.has_skip_options = false;
      } else {
        rec.has_skip_options = true;
        if (c.variant == 10) {
          rec.skip_options = {{5, -1}};
        } else if (c.variant == 11) {
          rec.skip_options = {{0, 400}, {5, 400}};
        } else if (c.variant != 9) {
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
    // variant 3 models a null data pointer in the exe; the host helper takes
    // a reference, so the null case is reported false (matching the exe).
    const bool ok = c.variant == 3 ? false : can_advance_challenge(p, data, c.n);
    std::printf("%s %d\n", c.name, ok ? 1 : 0);
  }
  return 0;
}
'''


def compile_host_can_advance_rows(cases, gates_mod, tmpdir: Path):
    compiler = None
    for candidate in ("g++", "clang++", "c++"):
        found = shutil.which(candidate)
        if found:
            compiler = found
            break
    if compiler is None:
        raise RuntimeError("no C++17 compiler")
    entries = []
    for c in cases:
        name, variant, max_level, player_level, win, coins, touched, n, _cost = c
        entries.append(
            '{"%s", %d, %d, %d, %d, %d, %d, %d},'
            % (name, variant, max_level, player_level, win, coins, touched, n)
        )
    source = CAN_ADVANCE_HARNESS.replace("__CASES__", "\n    ".join(entries))
    harness = tmpdir / "exe_can_advance_host_harness.cpp"
    harness.write_text(source, encoding="utf-8")
    exe = tmpdir / ("exe_can_advance_host_harness.exe" if os.name == "nt" else "exe_can_advance_host_harness")
    argv = [
        compiler,
        "-std=c++17",
        "-O0",
        f"-I{gates_mod.REPO_ROOT / 'tools' / 'parity'}",
        f"-I{gates_mod.REPO_ROOT / 'src'}",
        str(harness),
        *[str(src) for src in gates_mod.RUNTIME_SOURCES],
        "-o",
        str(exe),
    ]
    proc = subprocess.run(argv, cwd=str(gates_mod.REPO_ROOT), capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError("can_advance harness compile failed:\n" + proc.stderr)
    run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=120)
    if run.returncode != 0:
        raise RuntimeError("can_advance harness run failed:\n" + run.stderr)
    rows = {}
    for line in run.stdout.splitlines():
        if line.strip():
            name, value = line.split()
            rows[name] = value == "1"
    return rows


def oracle_can_advance_inputs(gates_mod, case):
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
            pass
        else:
            rec["skip_options"] = {"5": 400, "10": 800}
        data = {"max_level": max_level, "records": {str(max_level): rec}}
    player = {
        "level": player_level,
        "win_count": win,
        "coins": coins,
        "touched_41a": touched,
    }
    return player, data


def random_cases(seed: int, count: int):
    rng = random.Random(seed)
    # Weighted toward structurally valid cases so the success/mutation path
    # and each individual gate rejection are both exercised often.
    variants = [0, 0, 0, 0, 0, 1, 1, 2, 6, 7, 8, 9, 10, 11, 12, 3, 4, 5]
    max_levels = [2, 3, 3, 4]
    wins = [-2147483647, -3, -1, 0, 0, 1, 4, 5, 9, 10, 11, 20, 2147483647]
    coins_set = [0, 1, 399, 400, 401, 600, 800, 1000]
    rounds_set = [-5, 0, 5, 5, 5, 7, 10, 10, 11]
    costs = [-2, -1, 0, 399, 400, 400, 401, 800, 801]
    out = []
    structured = count // 2
    for idx in range(count):
        variant = rng.choice(variants)
        # Variants 4/5 encode fixed record-table shapes in both the host
        # harness and gates_mod.oracle_row (max_level 1 / 3, no records).
        if variant == 4:
            max_level = 1
        elif variant == 5:
            max_level = 3
        else:
            max_level = rng.choice(max_levels)
        player_level = max_level if rng.random() < 0.88 else rng.choice([0, 1, 2, 3, 4])
        n = rng.choice(rounds_set)
        cost = rng.choice(costs)
        if idx < structured:
            # Bias half the cases toward matched-record/cost combinations so
            # the success mutation path and late gates are hit frequently.
            variant = rng.choice([0, 0, 0, 1, 1, 2, 2, 10, 11, 12])
            if variant == 10:
                n, cost = 5, -1
            elif variant == 11:
                n = rng.choice([0, 5])
                cost = 400
            elif variant == 12 and rng.random() < 0.25:
                n, cost = 7, -1
            else:
                n = rng.choice([5, 5, 10])
                cost = 400 if n == 5 else 800
                if rng.random() < 0.12:
                    cost += rng.choice([-1, 1])
            max_level = rng.choice([2, 3, 3, 4])
            player_level = max_level if rng.random() < 0.92 else rng.choice([0, 1, 2, 3, 4])
        out.append(
            (
                f"rnd{idx}",
                variant,
                max_level,
                player_level,
                rng.choice(wins),
                rng.choice(coins_set),
                rng.choice([0, 1]),
                n,
                cost,
            )
        )
    return out


def oracle_row(oracle, gates_mod, case):
    return gates_mod.oracle_row(oracle, case)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--out", default="")
    ap.add_argument("--random", type=int, default=300)
    ap.add_argument("--seed", type=int, default=20270101)
    args = ap.parse_args()

    exe_path = Path(args.exe)
    if not exe_path.is_file():
        print(f"SKIP: original exe not found at {exe_path}")
        return 2
    gates_mod = load_module("p16_agent38_gates_mod", GATES_TEST)
    oracle = load_module("p06_oracle_mod", ORACLE_PATH)

    fixed_cases = list(gates_mod.CASES)
    rnd_cases = random_cases(args.seed, args.random)
    cases = fixed_cases + rnd_cases

    host_rows = compile_host_rows(cases, gates_mod, Path(tempfile.mkdtemp(prefix="p16_exe_gate_")))
    if len(host_rows) != len(cases):
        raise RuntimeError(f"host rows {len(host_rows)} != cases {len(cases)}")
    host_can_rows = compile_host_can_advance_rows(
        cases, gates_mod, Path(tempfile.mkdtemp(prefix="p16_exe_can_"))
    )
    emu = ExeGateEmulator(exe_path)

    exe_rows = []
    oracle_rows = []
    host_vs_exe = []
    oracle_vs_exe = []
    host_vs_oracle = []
    can_host_vs_exe = []
    can_oracle_vs_exe = []
    can_host_vs_oracle = []
    can_success = 0
    for case, host in zip(cases, host_rows):
        exe_row = emu.run_case(case)
        exp = oracle_row(oracle, gates_mod, case)
        oracle_rows.append(exp)
        exe_rows.append(exe_row)
        if (host["name"], host["ok"], host["coins"], host["win_count"], host["touched"]) != (
            exe_row["name"],
            exe_row["ok"],
            exe_row["coins"],
            exe_row["win_count"],
            exe_row["touched"],
        ):
            host_vs_exe.append({"case": host["name"], "host": host, "exe": exe_row})
        if (exp["name"], exp["ok"], exp["coins"], exp["win_count"], exp["touched"]) != (
            exe_row["name"],
            exe_row["ok"],
            exe_row["coins"],
            exe_row["win_count"],
            exe_row["touched"],
        ):
            oracle_vs_exe.append({"case": exp["name"], "oracle": exp, "exe": exe_row})
        if host != exp:
            host_vs_oracle.append({"case": host["name"], "host": host, "oracle": exp})

        # can_advance_challenge 0x144e08170 second gate routine
        name = case[0]
        exe_can = emu.run_can_advance(case)
        player, data = oracle_can_advance_inputs(gates_mod, case)
        oracle_can = bool(oracle.can_advance_challenge(player, data, case[7]))
        host_can = bool(host_can_rows[name])
        if exe_can:
            can_success += 1
        if host_can != exe_can:
            can_host_vs_exe.append({"case": name, "host": host_can, "exe": exe_can})
        if oracle_can != exe_can:
            can_oracle_vs_exe.append({"case": name, "oracle": oracle_can, "exe": exe_can})
        if host_can != oracle_can:
            can_host_vs_oracle.append({"case": name, "host": host_can, "oracle": oracle_can})

    # The exe success path clears +0x1dc dword / +0x1e0 byte; verify that the
    # emulated original really does so (host helper does not expose them).
    success_rows = [r for r in exe_rows if r["ok"]]
    cleared_ok = all(r["cleared_1dc"] == 0 and r["cleared_1e0"] == 0 for r in success_rows)
    reject_uncleared = all(
        r["cleared_1dc"] == 0x11223344 and r["cleared_1e0"] == 1
        for r in exe_rows
        if not r["ok"]
    )

    result = {
        "tool": "fix12e-agent-24-exe-gate-differential",
        "status": "pass"
        if not host_vs_exe
        and not oracle_vs_exe
        and not host_vs_oracle
        and not can_host_vs_exe
        and not can_oracle_vs_exe
        and not can_host_vs_oracle
        and cleared_ok
        and reject_uncleared
        else "fail",
        "exe": {
            "path": str(exe_path),
            "bytes": emu.exe_bytes,
            "sha256": emu.exe_sha256,
            "advance_va": hex(VA_ADVANCE),
            "get_skip_cost_va_native": hex(VA_GET_SKIP_COST),
        },
        "unicorn": unicorn.__version__,
        "artifacts": {
            "tools/parity/p16_agent38_host.cpp": hashlib.sha256(
                (REPO / "tools" / "parity" / "p16_agent38_host.cpp").read_bytes()
            ).hexdigest(),
            "tools/gameplay/p06_search_rules_oracle.py": hashlib.sha256(
                ORACLE_PATH.read_bytes()
            ).hexdigest(),
            "tests/parity/test_p16_agent38_gates.py": hashlib.sha256(
                GATES_TEST.read_bytes()
            ).hexdigest(),
        },
        "cases": {
            "fixed_gate_table": len(fixed_cases),
            "deterministic_random": len(rnd_cases),
            "random_seed": args.seed,
            "total": len(cases),
        },
        "comparisons": {
            "advance_challenge_rounds_0x144e13590": {
                "host_vs_exe": {"compared": len(cases), "mismatches": len(host_vs_exe)},
                "oracle_vs_exe": {"compared": len(cases), "mismatches": len(oracle_vs_exe)},
                "host_vs_oracle": {"compared": len(cases), "mismatches": len(host_vs_oracle)},
            },
            "can_advance_challenge_0x144e08170": {
                "host_vs_exe": {"compared": len(cases), "mismatches": len(can_host_vs_exe)},
                "oracle_vs_exe": {"compared": len(cases), "mismatches": len(can_oracle_vs_exe)},
                "host_vs_oracle": {"compared": len(cases), "mismatches": len(can_host_vs_oracle)},
                "true_results": can_success,
            },
        },
        "success_clears_1dc_1e0_all": cleared_ok,
        "reject_paths_preserve_1dc_1e0_all": reject_uncleared,
        "successful_cases": len(success_rows),
        "mismatch_details": {
            "host_vs_exe": host_vs_exe[:20],
            "oracle_vs_exe": oracle_vs_exe[:20],
            "host_vs_oracle": host_vs_oracle[:20],
            "can_host_vs_exe": can_host_vs_exe[:20],
            "can_oracle_vs_exe": can_oracle_vs_exe[:20],
            "can_host_vs_oracle": can_host_vs_oracle[:20],
        },
        "note": (
            "Original exe AdvanceChallengeRounds 0x144e13590 and CanAdvanceChallenge "
            "0x144e08170 emulated with Unicorn; GetSkipCost 0x144e0a690 runs natively "
            "from exe bytes; only record lookup 0x144e0aec0, SetLevelWinCount "
            "0x144e12a30, mark-dirty 0x144e0d290 and coin broadcast 0x142302eb0 are "
            "hooked. Host helpers compared via compiled p16_agent38_host.cpp harness; "
            "variant 3 (null data) is reported false for the host can_advance helper "
            "which takes a data reference. Synthetic gate table + seeded random "
            "vectors; not a live game capture or console run."
        ),
    }
    text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    print(
        "status=%s total=%d advance(host_vs_exe=%d oracle_vs_exe=%d host_vs_oracle=%d) "
        "can_advance(host_vs_exe=%d oracle_vs_exe=%d host_vs_oracle=%d true=%d) "
        "success=%d cleared_ok=%s reject_uncleared=%s"
        % (
            result["status"],
            len(cases),
            len(host_vs_exe),
            len(oracle_vs_exe),
            len(host_vs_oracle),
            len(can_host_vs_exe),
            len(can_oracle_vs_exe),
            len(can_host_vs_oracle),
            can_success,
            len(success_rows),
            cleared_ok,
            reject_uncleared,
        )
    )
    return 0 if result["status"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
