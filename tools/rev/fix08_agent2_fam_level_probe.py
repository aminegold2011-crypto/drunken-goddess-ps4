#!/usr/bin/env python3
"""fix08 agent-2 (H1): independent native probe of original Fam/level runtime.

Executes the original shipping Win64 exe bodies with Unicorn (x86-64) and
compares against freshly re-extractable cooked data:

  0x144de6b00  GetRoundData(level, requested_round)
  0x144de6ab0  GetRoundCostBase(level, requested_round)
  0x144e0a880  GetCurrentGameLevel(progress)   [boundary-hooked: returns level]
  0x144df17e0  progress getter (round_index-1 @ +0x274) [boundary-hooked]
  0x144e0ab30  GetActiveDifficultyModifiers    [REAL BODY executed]
  0x144de61c0  default modifiers fallback      [boundary-hooked: static 0x14874f600]
  0x144df0df0  GetCurrentFamAlcoholMax         [REAL BODY executed]
  IAT 0x1468f2910 = api-ms-win-crt-math-l1-1-0.dll!_finite [stub for the one
      imported CRT predicate; finite/NaN/Inf handled with IEEE-754 semantics]

The only non-cooked inputs are the fake in-memory structs laid out per the
native field offsets read by these bodies. Cooked level rounds and
RerollCostBase values come straight from analysis/gameplay/extracted/data/
game_levels.json (which this script also verifies against a SHA-256 pin and
whose provenance is the fresh GameplayExtractor re-extraction from the
original paks; DA_GameLevel_01 omits RerollCostBase and the exe ctor at
0x144de68a8 initializes +0x50 = 10).

Usage:
  python tools/rev/fix08_agent2_fam_level_probe.py [--exe PATH] [--out PATH]
Exit 0 iff every native vector matches the independent oracle.
"""
import argparse
import hashlib
import json
import math
import os
import struct
import sys

from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_PROT_ALL
from unicorn.x86_const import (
    UC_X86_REG_RAX, UC_X86_REG_EAX, UC_X86_REG_RCX, UC_X86_REG_RDX,
    UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RSP, UC_X86_REG_RIP,
    UC_X86_REG_XMM0, UC_X86_REG_MXCSR,
)

EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
RAW_SHA256 = "d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705"
DEFAULT_EXE = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"

VA_GET_ROUND_DATA = 0x144DE6B00
VA_GET_ROUND_COST_BASE = 0x144DE6AB0
VA_GET_CURRENT_GAME_LEVEL = 0x144E0A880
VA_PROGRESS_GETTER = 0x144DF17E0
VA_GET_ACTIVE_DIFFICULTY = 0x144E0AB30
VA_DEFAULT_DIFFICULTY_FALLBACK = 0x144DE61C0
VA_GET_CURRENT_FAM_ALCOHOL_MAX = 0x144DF0DF0
VA_STATIC_DEFAULT_ROUND = 0x14793B880
VA_STATIC_DEFAULT_MODIFIERS = 0x14874F600
VA_FINITE_IAT = 0x1468F2910
VA_CTOR_REROLL_BASE_INIT = 0x144DE68A8  # mov dword ptr [rbx + 0x50], 0xa

IMAGE_BASE = 0x140000000
STACK_BASE = 0x10000000
STACK_SIZE = 0x200000
SCRATCH_BASE = 0x20000000
SCRATCH_SIZE = 0x200000
STUB_BASE = 0x30000000
STUB_SIZE = 0x4000
FINITE_STUB = STUB_BASE
SENTINEL = STUB_BASE + 0x1000


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def f32_bits(x):
    return struct.pack("<f", x)


def u64(b):
    return struct.unpack("<Q", b)[0]


def rva_to_off(pe, va):
    rva = va - IMAGE_BASE
    for s in pe.sections:
        if s.VirtualAddress <= rva < s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData):
            return s.PointerToRawData + (rva - s.VirtualAddress)
    raise ValueError("VA not in a section: %#x" % va)


def round_up(x, a):
    return (x + a - 1) & ~(a - 1)


class NativeProbe:
    def __init__(self, exe_path):
        import pefile
        data = open(exe_path, "rb").read()
        self.exe_sha = hashlib.sha256(data).hexdigest()
        if self.exe_sha != EXE_SHA256:
            raise RuntimeError("unexpected exe sha256 %s" % self.exe_sha)
        self.data = data
        self.pe = pe = pefile.PE(data=data, fast_load=True)
        self.image_size = round_up(pe.OPTIONAL_HEADER.SizeOfImage, 0x1000)
        self.uc = uc = Uc(UC_ARCH_X86, UC_MODE_64)
        uc.mem_map(IMAGE_BASE, self.image_size, UC_PROT_ALL)
        uc.mem_write(IMAGE_BASE, data[:pe.OPTIONAL_HEADER.SizeOfHeaders])
        for s in pe.sections:
            if s.SizeOfRawData:
                raw = data[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData]
                uc.mem_write(IMAGE_BASE + s.VirtualAddress, raw)
        # Ensure static constants referenced by the native bodies are mapped.
        for va, extra in ((VA_STATIC_DEFAULT_ROUND, 0x100),
                          (VA_STATIC_DEFAULT_MODIFIERS, 0x100)):
            if (va - IMAGE_BASE) + extra > self.image_size:
                base = va & ~0xFFF
                uc.mem_map(base, 0x2000, UC_PROT_ALL)
        # Put the default modifiers +0x48 = 1.0f (already in image; rewrite to
        # be robust if the image bytes differ).
        uc.mem_write(VA_STATIC_DEFAULT_MODIFIERS + 0x48, f32_bits(1.0))
        uc.mem_map(STACK_BASE, STACK_SIZE, UC_PROT_ALL)
        uc.mem_map(SCRATCH_BASE, SCRATCH_SIZE, UC_PROT_ALL)
        uc.mem_map(STUB_BASE, STUB_SIZE, UC_PROT_ALL)
        uc.mem_write(FINITE_STUB, b"\xc3")
        uc.mem_write(SENTINEL, b"\xf4")
        uc.mem_write(VA_FINITE_IAT, struct.pack("<Q", FINITE_STUB))
        self.state = {"progress_ptr": 0, "level_ptr": 0}
        self._hook_ret(VA_PROGRESS_GETTER, self._set_progress)
        self._hook_ret(VA_GET_CURRENT_GAME_LEVEL, self._set_level)
        self._hook_ret(VA_DEFAULT_DIFFICULTY_FALLBACK, self._set_default_modifiers)
        self._hook_ret(FINITE_STUB, self._finite)
        uc.hook_add(UC_HOOK_CODE, self._sentinel, begin=SENTINEL, end=SENTINEL)
        self.automation = {}
        # verify native constants / instructions on disk
        self.ctor_instr = data[rva_to_off(pe, VA_CTOR_REROLL_BASE_INIT):
                                rva_to_off(pe, VA_CTOR_REROLL_BASE_INIT) + 7]
        self.static_round_row = data[rva_to_off(pe, VA_STATIC_DEFAULT_ROUND):
                                     rva_to_off(pe, VA_STATIC_DEFAULT_ROUND) + 16]
        self.default_mult_bytes = data[rva_to_off(pe, VA_STATIC_DEFAULT_MODIFIERS + 0x48):
                                       rva_to_off(pe, VA_STATIC_DEFAULT_MODIFIERS + 0x48) + 4]
        # verify IAT binding to _finite via import directory
        full = pefile.PE(data=data, fast_load=False)
        iat_hit = []
        for entry in full.DIRECTORY_ENTRY_IMPORT:
            for imp in entry.imports:
                if imp.address == VA_FINITE_IAT:
                    iat_hit.append((entry.dll.decode(), imp.name.decode() if imp.name else str(imp.ordinal)))
        self.finite_import = iat_hit
        self.automation = {
            "ctor_+0x50_init_bytes": self.ctor_instr.hex(),
            "ctor_+0x50_init_int": struct.unpack("<i", self.ctor_instr[3:7])[0],
            "static_default_round_dwords": list(struct.unpack("<4i", self.static_round_row)),
            "static_default_modifiers_mult_float": struct.unpack("<f", self.default_mult_bytes)[0],
            "finite_iat_binding": iat_hit,
        }

    def _hook_ret(self, va, fn):
        self.uc.mem_write(va, b"\xc3")
        self.uc.hook_add(UC_HOOK_CODE, fn, begin=va, end=va)

    def _set_progress(self, uc, addr, size, ud):
        uc.reg_write(UC_X86_REG_RAX, self.state["progress_ptr"])

    def _set_level(self, uc, addr, size, ud):
        uc.reg_write(UC_X86_REG_RAX, self.state["level_ptr"])

    def _set_default_modifiers(self, uc, addr, size, ud):
        uc.reg_write(UC_X86_REG_RAX, VA_STATIC_DEFAULT_MODIFIERS)

    def _finite(self, uc, addr, size, ud):
        xmm0 = uc.reg_read(UC_X86_REG_XMM0) & 0xFFFFFFFFFFFFFFFF
        d = struct.unpack("<d", struct.pack("<Q", xmm0))[0]
        uc.reg_write(UC_X86_REG_EAX, 1 if math.isfinite(d) else 0)

    def _sentinel(self, uc, addr, size, ud):
        uc.emu_stop()

    def scratch_alloc(self, size, align=16):
        self._scratch_off = (getattr(self, "_scratch_off", 0) + align - 1) & ~(align - 1)
        addr = SCRATCH_BASE + self._scratch_off
        self._scratch_off += size
        if self._scratch_off > SCRATCH_SIZE:
            raise RuntimeError("scratch exhausted")
        self.uc.mem_write(addr, b"\x00" * size)
        return addr

    def call(self, va, rcx=0, rdx=0, r8=0, r9=0):
        uc = self.uc
        rsp = STACK_BASE + STACK_SIZE - 0x108
        uc.mem_write(rsp, struct.pack("<Q", SENTINEL))
        uc.reg_write(UC_X86_REG_RSP, rsp)
        uc.reg_write(UC_X86_REG_RCX, rcx)
        uc.reg_write(UC_X86_REG_RDX, rdx)
        uc.reg_write(UC_X86_REG_R8, r8)
        uc.reg_write(UC_X86_REG_R9, r9)
        uc.reg_write(UC_X86_REG_MXCSR, 0x1F80)
        uc.emu_start(va, 0, timeout=2_000_000, count=100_000)
        rip = uc.reg_read(UC_X86_REG_RIP)
        return rip, uc.reg_read(UC_X86_REG_RAX)

    # -- object builders ---------------------------------------------------
    def build_level(self, base_cost, rounds):
        level = self.scratch_alloc(0x60)
        if rounds:
            arr = self.scratch_alloc(16 * len(rounds))
            for i, r in enumerate(rounds):
                self.uc.mem_write(arr + 16 * i, struct.pack(
                    "<4i", r["InternalLevel"], r["FamTableLevel"],
                    r["FamAlcoholMax"], r["RerollCostBaseOverride"]))
            self.uc.mem_write(level + 0x30, struct.pack("<Q", arr))
        self.uc.mem_write(level + 0x38, struct.pack("<i", len(rounds)))
        self.uc.mem_write(level + 0x50, struct.pack("<i", base_cost))
        return level

    def build_modifiers(self, mult):
        mods = self.scratch_alloc(0x60)
        self.uc.mem_write(mods + 0x48, f32_bits(mult))
        return mods

    def build_progress(self, level_index, round0, hard, rule_ptr):
        prog = self.scratch_alloc(0x300)
        self.uc.mem_write(prog + 0x19C, struct.pack("<i", level_index))
        self.uc.mem_write(prog + 0x274, struct.pack("<i", round0))
        self.uc.mem_write(prog + 0x254, struct.pack("<B", 1 if hard else 0))
        self.uc.mem_write(prog + 0x2D0, struct.pack("<Q", rule_ptr))
        return prog

    def build_rule(self, level_count, hard_mods_ptr):
        # ResolveGameLevelByIndex expects count @ +0x120; GetActiveDifficulty
        # returns rule+0x40 as HardModifiers (mult @ +0x48 => rule + 0x88).
        rule = self.scratch_alloc(0x140)
        self.uc.mem_write(rule + 0x120, struct.pack("<i", level_count))
        self.uc.mem_write(rule + 0x118, struct.pack("<Q", 0))
        self.uc.mem_write(rule + 0x40, bytes(self.uc.mem_read(hard_mods_ptr, 0x60)))
        return rule


def oracle_round_slot(count, requested):
    if count <= 0:
        return None
    r8 = requested if (requested - 1) < (count - 1) else count
    slot = r8 - 1
    return slot if slot > 0 else 0


def oracle_round(level, requested):
    slot = oracle_round_slot(len(level["rounds"]), requested)
    if slot is None:
        return {"InternalLevel": 0, "FamTableLevel": 0, "FamAlcoholMax": 10,
                "RerollCostBaseOverride": 0, "default_row": True}
    r = dict(level["rounds"][slot])
    r["default_row"] = False
    return r


def oracle_round_cost_base(level, requested):
    r = oracle_round(level, requested)
    if r["RerollCostBaseOverride"] > 0:
        return r["RerollCostBaseOverride"]
    return level["base_cost"]


def oracle_fam_alcohol_max(round_max, mult):
    """Exact model of 0x144df0df0 arithmetic tail (float32 mult, double ops,
    cvtsd2si round-to-nearest-even, arithmetic >>1, floor at 1)."""
    mult = f32(mult)
    if not math.isfinite(mult) or mult < 0.0:
        mult = 1.0
    doubled = float(mult) + float(mult)
    product = doubled * float(round_max)
    shifted = product - 0.5
    rounded = round(shifted)  # Python round() on float = round-half-even
    if rounded >= (1 << 63) or rounded < -(1 << 63):
        rounded = -(1 << 63)
    shifted_int = rounded >> 1
    if shifted_int < 1:
        return 1
    return shifted_int & 0xFFFFFFFF if shifted_int > 0x7FFFFFFF else shifted_int


def simple_floor_model(round_max, mult):
    mult = f32(mult)
    if not math.isfinite(mult) or mult < 0.0:
        mult = 1.0
    v = float(mult) * float(round_max)
    return max(1, math.floor(v))


def load_raw_levels(raw_json_path):
    raw_bytes = open(raw_json_path, "rb").read()
    raw_sha = hashlib.sha256(raw_bytes).hexdigest()
    data = json.loads(raw_bytes)
    levels = []
    for a in data["assets"]:
        p = a["properties"]
        levels.append({
            "name": a["name"],
            "asset": a["asset"],
            "has_reroll_base_property": "RerollCostBase" in p,
            "base_cost": int(p.get("RerollCostBase", 10)),
            "rounds": p["Rounds"],
        })
    return levels, raw_sha


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--raw-json", default=os.path.join("analysis", "gameplay", "extracted", "data", "game_levels.json"))
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    probe = NativeProbe(args.exe)
    levels, raw_sha = load_raw_levels(args.raw_json)
    failures = []
    checks = 0

    def record(kind, request, native, expected, extra=None):
        nonlocal checks
        checks += 1
        if native != expected:
            failures.append({"kind": kind, "request": request, "native": native,
                             "expected": expected, "extra": extra})

    # ---- 0) sanity of automation facts ----------------------------------
    if probe.automation["ctor_+0x50_init_int"] != 10:
        failures.append({"kind": "ctor_default_reroll_base", "expected": 10,
                         "native": probe.automation["ctor_+0x50_init_int"]})
    if probe.automation["static_default_round_dwords"] != [0, 0, 10, 0]:
        failures.append({"kind": "static_default_round_row", "expected": [0, 0, 10, 0],
                         "native": probe.automation["static_default_round_dwords"]})
    if probe.automation["static_default_modifiers_mult_float"] != 1.0:
        failures.append({"kind": "default_modifiers_mult", "expected": 1.0,
                         "native": probe.automation["static_default_modifiers_mult_float"]})
    finite_binding = [list(x) for x in probe.automation["finite_iat_binding"]]
    if finite_binding != [["api-ms-win-crt-math-l1-1-0.dll", "_finite"]]:
        failures.append({"kind": "finite_iat_binding", "native": finite_binding})

    # ---- 1) GetRoundData / GetRoundCostBase over raw cooked levels ------
    round_summary = []
    for li, level in enumerate(levels, start=1):
        lvl_ptr = probe.build_level(level["base_cost"], level["rounds"])
        count = len(level["rounds"])
        reqs = [-2, -1, 0, 1, 2, count - 1, count, count + 1, count + 7, 1000]
        reqs = sorted(set(r for r in reqs if r >= -2 and r <= 1000))
        ok_rows = 0
        for req in reqs:
            rip, ptr = probe.call(VA_GET_ROUND_DATA, rcx=lvl_ptr, rdx=req & 0xFFFFFFFF)
            if rip != SENTINEL:
                failures.append({"kind": "GetRoundData_no_return", "level": li, "request": req, "rip": hex(rip)})
                continue
            row = struct.unpack("<4i", probe.uc.mem_read(ptr, 16))
            exp = oracle_round(level, req)
            exp_row = (exp["InternalLevel"], exp["FamTableLevel"], exp["FamAlcoholMax"],
                       exp["RerollCostBaseOverride"])
            if row != exp_row:
                failures.append({"kind": "GetRoundData", "level": li, "request": req,
                                 "native": list(row), "expected": list(exp_row)})
            checks += 1
            if "default_row" in exp and exp["default_row"]:
                if ptr != VA_STATIC_DEFAULT_ROUND:
                    failures.append({"kind": "default_round_ptr", "level": li, "request": req,
                                     "native": hex(ptr), "expected": hex(VA_STATIC_DEFAULT_ROUND)})
            rip, cost = probe.call(VA_GET_ROUND_COST_BASE, rcx=lvl_ptr, rdx=req & 0xFFFFFFFF)
            if rip != SENTINEL:
                failures.append({"kind": "GetRoundCostBase_no_return", "level": li, "request": req, "rip": hex(rip)})
                continue
            cost = struct.unpack("<i", struct.pack("<I", cost & 0xFFFFFFFF))[0]
            expc = oracle_round_cost_base(level, req)
            if cost != expc:
                failures.append({"kind": "GetRoundCostBase", "level": li, "request": req,
                                 "native": cost, "expected": expc})
            checks += 1
            ok_rows += 1
        # cost base for the cooked round array, plus explicit override probe row
        costs_by_round = []
        for rnum in range(1, count + 1):
            _, cost = probe.call(VA_GET_ROUND_COST_BASE, rcx=lvl_ptr, rdx=rnum)
            costs_by_round.append(cost & 0xFFFFFFFF)
        round_summary.append({
            "level": li, "name": level["name"], "rounds": count,
            "has_reroll_base_property": level["has_reroll_base_property"],
            "base_cost": level["base_cost"],
            "requests_checked": ok_rows, "cost_by_round": costs_by_round,
        })
    # explicit override row test: base 50, row override 60/0
    ov_level = probe.build_level(50, [{"InternalLevel": 0, "FamTableLevel": 0, "FamAlcoholMax": 6, "RerollCostBaseOverride": 0},
                                      {"InternalLevel": 0, "FamTableLevel": 0, "FamAlcoholMax": 12, "RerollCostBaseOverride": 60}])
    for req, expc in ((1, 50), (2, 60), (9, 60)):
        _, cost = probe.call(VA_GET_ROUND_COST_BASE, rcx=ov_level, rdx=req)
        if (cost & 0xFFFFFFFF) != expc:
            failures.append({"kind": "override_round_cost", "request": req,
                             "native": cost & 0xFFFFFFFF, "expected": expc})
        checks += 1
    # empty level: defaults
    empty_lvl = probe.build_level(77, [])
    ripr, ptr = probe.call(VA_GET_ROUND_DATA, rcx=empty_lvl, rdx=1)
    row = struct.unpack("<4i", probe.uc.mem_read(ptr, 16))
    if ripr != SENTINEL or ptr != VA_STATIC_DEFAULT_ROUND or row != (0, 0, 10, 0):
        failures.append({"kind": "empty_level_round_data", "native": [hex(ptr), list(row)]})
    checks += 1
    _, cost = probe.call(VA_GET_ROUND_COST_BASE, rcx=empty_lvl, rdx=1)
    if (cost & 0xFFFFFFFF) != 77:
        failures.append({"kind": "empty_level_cost_base", "native": cost & 0xFFFFFFFF, "expected": 77})
    checks += 1

    # ---- 2) GetActiveDifficultyModifiers real body ----------------------
    mods_default = probe.build_modifiers(1.0)
    _ = mods_default
    mods_hard = probe.build_modifiers(1.5)
    prog_hard = probe.build_progress(level_index=1, round0=0, hard=True,
                                     rule_ptr=probe.build_rule(5, mods_hard))
    rip, ptr = probe.call(VA_GET_ACTIVE_DIFFICULTY, rcx=prog_hard)
    if rip != SENTINEL or ptr != struct.unpack("<Q", probe.uc.mem_read(prog_hard + 0x2D0, 8))[0] + 0x40:
        failures.append({"kind": "GetActiveDifficulty_hard_ptr", "native": [hex(rip), hex(ptr)]})
    checks += 1
    # normal non-final -> fallback static
    prog_norm = probe.build_progress(level_index=1, round0=0, hard=False,
                                     rule_ptr=probe.build_rule(5, mods_hard))
    rip, ptr = probe.call(VA_GET_ACTIVE_DIFFICULTY, rcx=prog_norm)
    if rip != SENTINEL or ptr != VA_STATIC_DEFAULT_MODIFIERS:
        failures.append({"kind": "GetActiveDifficulty_normal_ptr", "native": [hex(rip), hex(ptr)],
                         "expected": hex(VA_STATIC_DEFAULT_MODIFIERS)})
    checks += 1
    # final level (index == count) with hard flag false -> rule+0x40
    prog_final = probe.build_progress(level_index=5, round0=0, hard=False,
                                      rule_ptr=probe.build_rule(5, mods_hard))
    rip, ptr = probe.call(VA_GET_ACTIVE_DIFFICULTY, rcx=prog_final)
    rule_final = struct.unpack("<Q", probe.uc.mem_read(prog_final + 0x2D0, 8))[0]
    if rip != SENTINEL or ptr != rule_final + 0x40:
        failures.append({"kind": "GetActiveDifficulty_final_ptr", "native": [hex(rip), hex(ptr)],
                         "expected": hex(rule_final + 0x40)})
    checks += 1

    # ---- 3) GetCurrentFamAlcoholMax over every round of every level ----
    fam_vectors = []
    fam_summary = {}
    for li, level in enumerate(levels, start=1):
        lvl_ptr = probe.build_level(level["base_cost"], level["rounds"])
        count = len(level["rounds"])
        prog_cache = {}
        for mode in ("normal", "hard"):
            rule = probe.build_rule(5, mods_hard)
            # progress per (level, round0, hard flag)
            per_mode = []
            for r0 in range(0, count):
                prog = probe.build_progress(level_index=li, round0=r0,
                                            hard=(mode == "hard"), rule_ptr=rule)
                probe.state["progress_ptr"] = prog
                probe.state["level_ptr"] = lvl_ptr
                rip, nat = probe.call(VA_GET_CURRENT_FAM_ALCOHOL_MAX, rcx=prog)
                if rip != SENTINEL:
                    failures.append({"kind": "GetCurrentFamAlcoholMax_no_return", "level": li,
                                     "round": r0 + 1, "mode": mode, "rip": hex(rip)})
                    continue
                nat = struct.unpack("<i", struct.pack("<I", nat & 0xFFFFFFFF))[0]
                mult = 1.0 if mode == "normal" else 1.5
                # Native on final level (li==5) selects rule+0x40 = hard mods
                # even when hard flag is false.
                eff_mult = 1.5 if (li == 5 or mode == "hard") else 1.0
                exp = oracle_fam_alcohol_max(level["rounds"][r0]["FamAlcoholMax"], eff_mult)
                exp_simple = simple_floor_model(level["rounds"][r0]["FamAlcoholMax"], eff_mult)
                if exp != exp_simple:
                    failures.append({"kind": "oracle_floor_mismatch", "level": li,
                                     "round": r0 + 1, "eff_mult": eff_mult, "model": exp, "floor": exp_simple})
                record("GetCurrentFamAlcoholMax", {"level": li, "round": r0 + 1, "mode": mode},
                       nat, exp)
                per_mode.append(nat)
                fam_vectors.append({"level": li, "round": r0 + 1, "mode": mode, "hard_flag": mode == "hard",
                                    "effective_multiplier": eff_mult,
                                    "round_fam_alcohol_max": level["rounds"][r0]["FamAlcoholMax"],
                                    "native": nat, "oracle": exp})
            fam_summary["L%d_%s" % (li, mode)] = per_mode
    # edge round requests through native GetRoundData: 0, count+1, negative
    lvl1 = probe.build_level(levels[0]["base_cost"], levels[0]["rounds"])
    rule_norm = probe.build_rule(5, mods_hard)
    probe.state["level_ptr"] = lvl1
    for r0, exp_round in ((0, 1), (-1, 1), (-100, 1), (3, 3), (4, 3), (50, 3)):
        prog = probe.build_progress(level_index=1, round0=r0, hard=False, rule_ptr=rule_norm)
        probe.state["progress_ptr"] = prog
        rip, nat = probe.call(VA_GET_CURRENT_FAM_ALCOHOL_MAX, rcx=prog)
        nat = struct.unpack("<i", struct.pack("<I", nat & 0xFFFFFFFF))[0]
        exp = oracle_fam_alcohol_max(levels[0]["rounds"][exp_round - 1]["FamAlcoholMax"], 1.0)
        record("GetCurrentFamAlcoholMax_edge_round", {"round0": r0}, nat, exp)

    # fallback tests
    probe.state["progress_ptr"] = 0
    probe.state["level_ptr"] = lvl1
    rip, nat = probe.call(VA_GET_CURRENT_FAM_ALCOHOL_MAX, rcx=0)
    record("fallback_null_progress", {}, struct.unpack("<i", struct.pack("<I", nat & 0xFFFFFFFF))[0], 12)
    prog = probe.build_progress(level_index=1, round0=0, hard=False, rule_ptr=rule_norm)
    probe.state["progress_ptr"] = prog
    probe.state["level_ptr"] = 0
    rip, nat = probe.call(VA_GET_CURRENT_FAM_ALCOHOL_MAX, rcx=prog)
    record("fallback_null_level", {}, struct.unpack("<i", struct.pack("<I", nat & 0xFFFFFFFF))[0], 12)

    # multiplier edge cases (hard path carrying arbitrary float32 multiplier)
    for label, mult in (("nan", float("nan")), ("inf", float("inf")),
                        ("-inf", float("-inf")), ("neg", -1.5), ("zero", 0.0),
                        ("tiny", 0.1), ("1.25", 1.25), ("0.5", 0.5),
                        ("0.75", 0.75), ("1.1", 1.1), ("2.5", 2.5)):
        mods = probe.build_modifiers(mult)
        rule = probe.build_rule(5, mods)
        prog = probe.build_progress(level_index=1, round0=0, hard=True, rule_ptr=rule)
        probe.state["progress_ptr"] = prog
        probe.state["level_ptr"] = lvl1
        rip, nat = probe.call(VA_GET_CURRENT_FAM_ALCOHOL_MAX, rcx=prog)
        nat = struct.unpack("<i", struct.pack("<I", nat & 0xFFFFFFFF))[0]
        # NaN/Inf/-mult fall back to 1.0; 0.0 is finite/non-negative (kept)
        exp = oracle_fam_alcohol_max(6, mult)
        exp_floor = simple_floor_model(6, mult)
        record("multiplier_edge", label, nat, exp)
        if exp != exp_floor:
            failures.append({"kind": "multiplier_floor_mismatch", "label": label, "model": exp, "floor": exp_floor})
        fam_vectors.append({"edge_multiplier": label, "multiplier_f32": None if not math.isfinite(f32(mult)) else f32(mult),
                            "native": nat, "oracle": exp})

    # ---- 4) trace-derivation checks -------------------------------------
    # Fresh candidate trace line at Start state is level=1 round=1 hard=false.
    l1_r1 = fam_vectors[0]
    trace_expected = {
        "level1_round1_normal": fam_summary["L1_normal"][0],
        "level1_round1_hard": fam_summary["L1_hard"][0],
        "level1_round2_normal": fam_summary["L1_normal"][1],
        "level1_round3_normal": fam_summary["L1_normal"][2],
        "level1_cost_base_round1": oracle_round_cost_base(levels[0], 1),
        "level1_round1_fam_round": levels[0]["rounds"][0]["FamAlcoholMax"],
        "level2_round1_cost_base": oracle_round_cost_base(levels[1], 1),
        "level5_round1_normal": fam_summary["L5_normal"][0],
        "level5_round1_hard": fam_summary["L5_hard"][0],
        "level5_round11_cost_base": oracle_round_cost_base(levels[4], 11),
        "level5_round1_cost_base": oracle_round_cost_base(levels[4], 1),
    }
    if trace_expected["level1_round1_normal"] != 6 or trace_expected["level1_cost_base_round1"] != 10:
        failures.append({"kind": "trace_expected_L1R1", "native": trace_expected})

    # Only report a compact set of vectors in the JSON; summary has all rows.
    out = {
        "schema": "fix08_agent2_fam_level_probe/1",
        "tool": "tools/rev/fix08_agent2_fam_level_probe.py",
        "original_exe_sha256": probe.exe_sha,
        "raw_game_levels_sha256": raw_sha,
        "raw_pin_expected": RAW_SHA256,
        "raw_pin_ok": raw_sha == RAW_SHA256,
        "automation_facts": probe.automation,
        "checks": checks,
        "failures": failures,
        "failures_count": len(failures),
        "round_summary": round_summary,
        "fam_summary_by_level_mode": fam_summary,
        "edge_vectors": [v for v in fam_vectors if "edge_multiplier" in v],
        "trace_expected": trace_expected,
        "verdict": "PASS" if not failures and raw_sha == RAW_SHA256 else "FAIL",
    }
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(out, f, indent=1, sort_keys=True)
            f.write("\n")
    print(json.dumps({k: out[k] for k in ("verdict", "checks", "failures_count", "raw_pin_ok",
                                          "automation_facts", "trace_expected", "failures")},
                     indent=1, sort_keys=True))
    print("sha256:", hashlib.sha256(json.dumps(out, sort_keys=True).encode()).hexdigest())
    return 0 if out["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
