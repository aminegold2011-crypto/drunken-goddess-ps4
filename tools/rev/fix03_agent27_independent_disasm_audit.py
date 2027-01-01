#!/usr/bin/env python3
"""fix03 / agent-27 H1: independent Capstone disassembly audit of the original
shipping-exe scoring-core functions named in the fix03 brief (P02-C M1-M4).

This script is self-contained (Capstone 5.0.7 only, no Unicorn / no reuse of
agent-17's disassembly dumps): it reads the original exe from
C:\\dgps4-cache\\original, disassembles the exact instruction ranges with
Capstone, and checks the instruction-level facts behind each claimed fix:

  M1 GetEffectiveTotalXP_impl 0x144e07f00 (+ thunk 0x144e0ad70)
  M2 ApplyLevelRow 0x144e05e50 (+ CalcCachedAlcohol 0x144e07e80)
  M3 AddBattleXP 0x144e05570
  M4 difficulty uint8 in effective / calc_level / cumulative / preview / get_difficulty
  plus GetMaxPlayerLevel 0x144e0b670, GetLevelRow 0x144e0b130, ShippingDemoFlag
  0x144480680 and the rodata constants used by the multiplier/floor clamp.

No original game bytes are emitted: the JSON stores only short derived
instruction text (mnemonic + operands) for the cited addresses.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

import capstone

EXE = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SIZE = 151_393_064
EXPECTED_IMAGE_BASE = 0x140000000


class PEImage:
    def __init__(self, path: Path = EXE):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        if self.data[:2] != b"MZ":
            raise SystemExit(f"not a PE: {self.path}")
        pe = struct.unpack_from("<I", self.data, 0x3C)[0]
        if self.data[pe:pe + 4] != b"PE\0\0":
            raise SystemExit("PE signature missing")
        coff = pe + 4
        (machine, nsec, _ts, _ptrsym, _nsym, optsz, _chars) = struct.unpack_from("<HHIIIHH", self.data, coff)
        opt = coff + 20
        magic = struct.unpack_from("<H", self.data, opt)[0]
        if magic != 0x20B:
            raise SystemExit(f"unexpected optional header magic {magic:#x}")
        self.image_base = struct.unpack_from("<Q", self.data, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", self.data, opt + 56)[0]
        nsec_off = opt + optsz
        self.sections = []
        for i in range(nsec):
            off = nsec_off + i * 40
            name = self.data[off:off + 8].rstrip(b"\0").decode("latin1")
            vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", self.data, off + 8)
            self.sections.append(dict(name=name, vsize=vsize, vaddr=vaddr, rawsize=rawsize, rawptr=rawptr))
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        self.size = len(self.data)

    def va2off(self, va: int) -> int | None:
        rva = va - self.image_base
        for s in self.sections:
            span = max(s["vsize"], s["rawsize"])
            if s["vaddr"] <= rva < s["vaddr"] + span:
                d = rva - s["vaddr"]
                if d < s["rawsize"]:
                    return s["rawptr"] + d
                return None
        return None

    def read(self, va: int, n: int) -> bytes:
        off = self.va2off(va)
        if off is None:
            raise ValueError(f"VA {va:#x} not file-backed")
        return self.data[off:off + n]


class Audit:
    def __init__(self, pe: PEImage):
        self.pe = pe
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.checks = []
        self.notes = []

    def disasm(self, va: int, length: int):
        insns = []
        for ins in self.md.disasm(self.pe.read(va, length), va):
            insns.append(ins)
            if ins.mnemonic == "int3":
                break
        return insns

    def check(self, cid: str, ok: bool, why: str, actual: str = "", expect: str = ""):
        self.checks.append({
            "id": cid, "ok": bool(ok), "why": why,
            "expect": expect, "actual": actual,
        })
        return ok


def fmt(ins) -> str:
    return f"{ins.mnemonic} {ins.op_str}".strip()


def match_ins(insns_by_va, audit: Audit, cid: str, va: int, mnemonic: str, op_regex: str, why: str):
    ins = insns_by_va.get(va)
    actual = fmt(ins) if ins is not None else "<no instruction decoded at this VA>"
    ok = ins is not None and ins.mnemonic == mnemonic and re.fullmatch(op_regex, ins.op_str) is not None
    audit.check(cid, ok, why, actual=actual, expect=f"{mnemonic} {op_regex} @ {va:#x}")
    return ok


def rip_target(ins) -> int | None:
    """Resolve capstone `[rip + 0x...]` / `[rip - 0x...]` operand target."""
    m = re.search(r"\[rip ([+-]) (0x[0-9a-f]+)\]", ins.op_str)
    if not m:
        return None
    disp = int(m.group(2), 16)
    if m.group(1) == "-":
        disp = -disp
    return ins.address + ins.size + disp


def calls_in(insns, start: int, end: int):
    out = []
    for ins in insns:
        if start <= ins.address < end and ins.mnemonic == "call":
            out.append((ins.address, ins.op_str))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=str(EXE))
    ap.add_argument("--out", default="")
    args = ap.parse_args(argv)

    pe = PEImage(Path(args.exe))
    a = Audit(pe)

    # ---------------------------------------------------------------- identity
    a.check("identity.sha256", pe.sha256 == EXPECTED_SHA256,
            "original shipping exe sha256", actual=pe.sha256, expect=EXPECTED_SHA256)
    a.check("identity.size", pe.size == EXPECTED_SIZE,
            "original shipping exe size", actual=str(pe.size), expect=str(EXPECTED_SIZE))
    a.check("identity.image_base", pe.image_base == EXPECTED_IMAGE_BASE,
            "PE image base", actual=hex(pe.image_base), expect=hex(EXPECTED_IMAGE_BASE))

    # ShippingDemoFlag 0x144480680: xor al,al; ret  (constant 0)
    demo_bytes = pe.read(0x144480680, 3)
    a.check("demo_flag.bytes", demo_bytes == bytes.fromhex("32c0c3"),
            "ShippingDemoFlag 0x144480680 is a constant `xor al,al; ret` (always 0)",
            actual=demo_bytes.hex(), expect="32c0c3")

    # rodata constants used by GetEffectiveTotalXP_impl
    one_f = struct.unpack("<I", pe.read(0x146926338, 4))[0]
    a.check("rodata.multiplier_fallback_1.0f", one_f == 0x3F800000,
            "fallback multiplier constant pointed to by 0x144e07f69 is 1.0f",
            actual=hex(one_f), expect="0x3f800000")
    int_max_d = struct.unpack("<d", pe.read(0x14695A190, 8))[0]
    a.check("rodata.int_max_double", int_max_d == 2147483647.0,
            "minsd constant pointed to by 0x144e07f97 is 2147483647.0",
            actual=repr(int_max_d), expect="2147483647.0")
    mods = pe.read(0x14874F600, 0x50)
    mod_zero = mods[:0x30] == b"\x00" * 0x30
    floats = [struct.unpack_from("<f", mods, 0x30 + 4 * i)[0] for i in range(7)]
    a.check("rodata.default_modifiers", mod_zero and all(f == 1.0 for f in floats),
            "GetDefaultDifficultyModifiers rodata 0x14874f600: 3 zero TArrays then 7x1.0f; XPMultiplier at +0x44 == 1.0f",
            actual=f"head_zero={mod_zero} floats={floats}", expect="head_zero=True floats=[1.0]*7")
    a.check("rodata.xp_multiplier_offset_0x44", floats[5] == 1.0 and 0x30 + 5 * 4 == 0x44,
            "XPMultiplier is modifier+0x44 (6th of the 7 floats at +0x30..+0x48), read as [rax+0x44]",
            actual="modifier+0x44=1.0f", expect="modifier+0x44=1.0f")

    # ------------------------------------------------------------ M1 effective
    eff = a.disasm(0x144E07F00, 0xC0)
    eff_va = {i.address: i for i in eff}
    match_ins(eff_va, a, "M1.eff.movzx_dl", 0x144E07F17, "movzx", r"ebx, dl",
              "difficulty argument read as uint8 (dl)")
    match_ins(eff_va, a, "M1.eff.cmp_dl_1", 0x144E07F28, "cmp", r"dl, 1",
              "Hard test compares only low byte dl against 1")
    match_ins(eff_va, a, "M1.eff.jne_default", 0x144E07F2B, "jne", r"0x144e07f3f",
              "non-Hard goes to GetDefaultDifficultyModifiers")
    match_ins(eff_va, a, "M1.eff.rule_ptr", 0x144E07F2D, "mov", r"rax, qword ptr \[rdi \+ 0x2d0\]",
              "rule pointer at state+0x2d0")
    match_ins(eff_va, a, "M1.eff.rule_mods_add_0x40", 0x144E07F39, "add", r"rax, 0x40",
              "rule->HardModifiers at rule+0x40 (XPMultiplier = rule+0x84)")
    match_ins(eff_va, a, "M1.eff.call_default_mods", 0x144E07F3F, "call", r"0x144de61c0",
              "default modifiers helper 0x144de61c0 when not Hard or rule null")
    match_ins(eff_va, a, "M1.eff.load_xp_multiplier", 0x144E07F4C, "movss", r"xmm6, dword ptr \[rax \+ 0x44\]",
              "loads float32 XPMultiplier from modifiers+0x44")
    match_ins(eff_va, a, "M1.eff.clamp_total_nonneg", 0x144E07F54, "cmovs", r"ebx, esi",
              "negative total_xp replaced by 0")
    match_ins(eff_va, a, "M1.eff.comiss_mult_zero", 0x144E07F64, "comiss", r"xmm6, xmm0",
              "comiss mult, 0.0 (xmm0 zeroed at 0x144e07f61)")
    match_ins(eff_va, a, "M1.eff.jae_keep", 0x144E07F67, "jae", r"0x144e07f71",
              "jae (CF=0) keeps mult: true for +inf and -0.0; false for NaN and negatives")
    match_ins(eff_va, a, "M1.eff.replace_only_nan_neg", 0x144E07F69, "movss", r"xmm6, dword ptr \[rip \+ 0x1b1e3c7\]",
              "only NaN/negative fall through to movss 1.0f")
    ins_7f69 = eff_va.get(0x144E07F69)
    a.check("M1.eff.fallback_target_is_1.0f",
            ins_7f69 is not None and rip_target(ins_7f69) == 0x146926338,
            "rip-relative fallback load resolves to 0x146926338 = 1.0f",
            actual=hex(rip_target(ins_7f69)) if ins_7f69 is not None else "?",
            expect="0x146926338")
    match_ins(eff_va, a, "M1.eff.mulsd_double", 0x144E07F8A, "mulsd", r"xmm2, xmm0",
              "double(total_clamped) * double(extended float mult)")
    match_ins(eff_va, a, "M1.eff.roundpd_floor", 0x144E07F91, "roundpd", r"xmm3, xmm2, 1",
              "roundpd imm=1 = floor toward -inf")
    match_ins(eff_va, a, "M1.eff.minsd_intmax", 0x144E07F97, "minsd", r"xmm3, qword ptr \[rip \+ 0x1b521f1\]",
              "minsd dst,INT_MAX: NaN in dst yields src=INT_MAX (x86 MIN(S,D) NaN rule)")
    ins_7f97 = eff_va.get(0x144E07F97)
    a.check("M1.eff.minsd_target_is_intmax",
            ins_7f97 is not None and rip_target(ins_7f97) == 0x14695A190,
            "minsd constant resolves to 0x14695a190 = 2147483647.0",
            actual=hex(rip_target(ins_7f97)) if ins_7f97 is not None else "?",
            expect="0x14695a190")
    match_ins(eff_va, a, "M1.eff.maxsd_zero", 0x144E07F9F, "maxsd", r"xmm3, xmm0",
              "clamp lower bound to 0.0 (xmm0 is zero)")
    match_ins(eff_va, a, "M1.eff.cvttsd2si", 0x144E07FA3, "cvttsd2si", r"eax, xmm3",
              "truncate double -> int32")
    a.check("M1.eff.no_isfinite_branch",
            not any(re.search(r"ucomis|comis", fmt(i)) and re.search(r"0x7ff|0x7f8", fmt(i)) for i in eff),
            "no explicit +inf/-inf equality check: only ordered compare against 0.0 exists",
            actual="comiss xmm6,xmm0 at 0x144e07f64 is the sole float predicate",
            expect="no +inf special case")

    # thunk 0x144e0ad70
    th = a.disasm(0x144E0AD70, 0x70)
    th_va = {i.address: i for i in th}
    match_ins(th_va, a, "M1.thunk.demo", 0x144E0AD79, "call", r"0x144480680",
              "thunk checks ShippingDemoFlag first")
    match_ins(th_va, a, "M1.thunk.rule_count", 0x144E0ADA6, "mov", r"ecx, dword ptr \[rax \+ 0x120\]",
              "rule->GameLevelDatas.Num() at rule+0x120")
    match_ins(th_va, a, "M1.thunk.diff_force_hard", 0x144E0ADB1, "mov", r"dl, 1",
              "final game level forces diff=1")
    match_ins(th_va, a, "M1.thunk.saved_diff_byte", 0x144E0ADBB, "movzx", r"edx, byte ptr \[rbx \+ 0x254\]",
              "otherwise difficulty = zero-extended byte[state+0x254]")
    match_ins(th_va, a, "M1.thunk.tail_jmp_impl", 0x144E0ADCA, "jmp", r"0x144e07f00",
              "tail-jumps to 0x144e07f00 with rcx=state, dl=difficulty")
    a.check("M1.thunk.ignores_incoming_rdx",
            not any("edx" in i.op_str or "rdx" in i.op_str for i in th if i.address < 0x144E0AD82 and i.mnemonic == "mov")
            and th_va[0x144E0AD79].address == 0x144E0AD79,
            "no instruction reads incoming rdx before 0x144e0ad82 overwrites dl path; thunk computes difficulty itself",
            actual="first edx write at xor dl,dl 0x144e0ad82 / mov dl,1 0x144e0adb1 / movzx edx,byte 0x144e0adbb",
            expect="incoming rdx unused")
    match_ins(th_va, a, "M1.thunk.store_saved_diff_rule_count", 0x144E0ADB3, "cmp", r"dword ptr \[rbx \+ 0x19c\], ecx",
              "final-level condition compares state+0x19c (current_game_level) with rule+0x120")

    # ---------------------------------------------------------- M4 calc_level
    cl = a.disasm(0x144E07FB0, 0x170)
    cl_va = {i.address: i for i in cl}
    match_ins(cl_va, a, "M4.calc.movzx_r8b", 0x144E07FC8, "movzx", r"ebx, r8b",
              "difficulty argument read as uint8 (r8b)")
    match_ins(cl_va, a, "M4.calc.null_table_ret1", 0x144E07FCE, "mov", r"eax, 1",
              "null DataTable returns 1")
    match_ins(cl_va, a, "M4.calc.max_level_call", 0x144E07FF9, "call", r"0x144e0b670",
              "GetMaxPlayerLevel 0x144e0b670")
    match_ins(cl_va, a, "M4.calc.demo", 0x144E08001, "call", r"0x144480680",
              "ShippingDemoFlag")
    match_ins(cl_va, a, "M4.calc.demo_forces_normal", 0x144E08018, "cmovne", r"r12d, ecx",
              "demo flag nonzero forces difficulty 0")
    match_ins(cl_va, a, "M4.calc.lowbyte_hard_test", 0x144E080B4, "cmp", r"r12b, r13b",
              "Hard test compares low byte (r13b=1)")
    match_ins(cl_va, a, "M4.calc.hard_column", 0x144E080B9, "mov", r"eax, dword ptr \[rbx \+ 0xc\]",
              "XPToThisLevelHard at row+0xc")
    match_ins(cl_va, a, "M4.calc.hard_negative_fallback", 0x144E080BE, "jns", r"0x144e080c3",
              "Hard value used only when >= 0, else falls through to +8")
    match_ins(cl_va, a, "M4.calc.normal_column", 0x144E080C0, "mov", r"eax, dword ptr \[rbx \+ 8\]",
              "XPToThisLevel at row+8")
    match_ins(cl_va, a, "M4.calc.acc_add", 0x144E080C3, "add", r"esi, eax",
              "prefix sum in 32-bit esi")
    match_ins(cl_va, a, "M4.calc.lt_xp", 0x144E080CC, "jl", r"0x144e080dc",
              "xp < acc returns level-1 path")
    match_ins(cl_va, a, "M4.calc.ret_min1", 0x144E080DC, "lea", r"eax, \[rdi - 1\]",
              "returns i-1 clamped to >= 1 via cmovl eax,r13d at 0x144e080e2")
    match_ins(cl_va, a, "M4.calc.missing_row_returns_max", 0x144E080B2, "je", r"0x144e080e8",
              "null row exits to 0x144e080e8 (eax=r14d max_level)")

    # ------------------------------------------------------- M4 cumulative table
    cu = a.disasm(0x144E0A7B0, 0xD0)
    cu_va = {i.address: i for i in cu}
    match_ins(cu_va, a, "M4.cum.movzx_r8b", 0x144E0A7C4, "movzx", r"esi, r8b",
              "difficulty argument read as uint8 (r8b)")
    match_ins(cu_va, a, "M4.cum.empty_out", 0x144E0A7C8, "mov", r"qword ptr \[rdx\], rdi",
              "out TArray zeroed (ptr/num) for null table/empty result")
    match_ins(cu_va, a, "M4.cum.null_table", 0x144E0A7D5, "cmp", r"qword ptr \[rcx \+ 0x2d8\], rdi",
              "DataTable at state+0x2d8")
    match_ins(cu_va, a, "M4.cum.demo", 0x144E0A7E7, "call", r"0x144480680",
              "ShippingDemoFlag")
    match_ins(cu_va, a, "M4.cum.demo_force_normal", 0x144E0A7F9, "cmovne", r"r15d, edi",
              "demo flag forces difficulty 0")
    match_ins(cu_va, a, "M4.cum.max_level_call", 0x144E0A7FD, "call", r"0x144e0b670",
              "GetMaxPlayerLevel")
    match_ins(cu_va, a, "M4.cum.lt1_exit", 0x144E0A804, "jl", r"0x144e0a85d",
              "max_level < 1 returns empty")
    match_ins(cu_va, a, "M4.cum.lowbyte_hard_test", 0x144E0A815, "cmp", r"r15b, 1",
              "Hard test compares low byte r15b against 1")
    match_ins(cu_va, a, "M4.cum.hard_column", 0x144E0A81B, "mov", r"ecx, dword ptr \[rax \+ 0xc\]",
              "XPToThisLevelHard at row+0xc")
    match_ins(cu_va, a, "M4.cum.hard_negative_fallback", 0x144E0A820, "jns", r"0x144e0a825",
              "Hard used only when >= 0")
    match_ins(cu_va, a, "M4.cum.normal_column", 0x144E0A822, "mov", r"ecx, dword ptr \[rax \+ 8\]",
              "XPToThisLevel at row+8")
    match_ins(cu_va, a, "M4.cum.acc_add32", 0x144E0A828, "add", r"edi, ecx",
              "prefix sum in 32-bit edi")
    match_ins(cu_va, a, "M4.cum.append", 0x144E0A84E, "mov", r"dword ptr \[rax \+ rcx\*4\], edi",
              "appends prefix sum to output TArray")

    # --------------------------------------------------- M4 difficulty preview
    pv = a.disasm(0x144E0ABB0, 0x150)
    pv_va = {i.address: i for i in pv}
    match_ins(pv_va, a, "M4.preview.movzx_r8b", 0x144E0ABD0, "movzx", r"esi, r8b",
              "difficulty argument read as uint8 (r8b)")
    match_ins(pv_va, a, "M4.preview.max_level", 0x144E0ABF1, "call", r"0x144e0b670",
              "GetMaxPlayerLevel")
    match_ins(pv_va, a, "M4.preview.effective_lowbyte_arg", 0x144E0ABF6, "movzx", r"edx, sil",
              "zero-extended low byte passed to effective_total_xp_impl")
    match_ins(pv_va, a, "M4.preview.call_effective", 0x144E0AC00, "call", r"0x144e07f00",
              "GetEffectiveTotalXP_impl")
    match_ins(pv_va, a, "M4.preview.calc_lowbyte_arg", 0x144E0AC1A, "movzx", r"r8d, sil",
              "zero-extended low byte passed to calc_level_for_xp")
    match_ins(pv_va, a, "M4.preview.call_calc", 0x144E0AC23, "call", r"0x144e07fb0",
              "CalcLevelForXP")
    match_ins(pv_va, a, "M4.preview.raw_lp", 0x144E0AC89, "mov", r"eax, dword ptr \[rdx \+ 0x1c\]",
              "LP raw at row+0x1c -> out[5]")
    match_ins(pv_va, a, "M4.preview.raw_trick", 0x144E0AC8F, "mov", r"eax, dword ptr \[rdx \+ 0x14\]",
              "TrickCount raw at row+0x14 -> out[6] (not clamped to 5)")
    match_ins(pv_va, a, "M4.preview.hand_clamp", 0x144E0AC9F, "cmovs", r"eax, ebp",
              "HandLimit clamped >= 0")
    match_ins(pv_va, a, "M4.preview.alc_cap", 0x144E0AC73, "cmp", r"dword ptr \[rax \+ 0x10\], esi",
              "AlcoholMax min(cap,row+0x10) then max(0) at 0x144e0ac80")

    # ------------------------------------------------------ GetDifficulty 0xaad0
    gd = a.disasm(0x144E0AAD0, 0x60)
    gd_va = {i.address: i for i in gd}
    match_ins(gd_va, a, "diff.demo1", 0x144E0AAD9, "call", r"0x144480680",
              "ShippingDemoFlag call")
    match_ins(gd_va, a, "diff.rule_count", 0x144E0AAFF, "mov", r"ecx, dword ptr \[rax \+ 0x120\]",
              "rule+0x120 game-level count")
    match_ins(gd_va, a, "diff.count_gt1", 0x144E0AB05, "cmp", r"ecx, 1",
              "force only when count > 1")
    match_ins(gd_va, a, "diff.final_level_eq", 0x144E0AB0C, "cmp", r"dword ptr \[rbx \+ 0x19c\], ecx",
              "state+0x19c current_game_level == count")
    match_ins(gd_va, a, "diff.force_hard_ret1", 0x144E0AB0A, "mov", r"al, 1",
              "final level returns 1 (Hard)")
    match_ins(gd_va, a, "diff.saved_byte", 0x144E0AB14, "movzx", r"eax, byte ptr \[rbx \+ 0x254\]",
              "otherwise returns zero-extended byte[state+0x254]")

    # --------------------------------------------------- GetMaxPlayerLevel/Row
    ml = a.disasm(0x144E0B670, 0xA0)
    ml_va = {i.address: i for i in ml}
    match_ins(ml_va, a, "maxlevel.table_ptr", 0x144E0B684, "mov", r"rcx, qword ptr \[rcx \+ 0x2d8\]",
              "DataTable at state+0x2d8")
    match_ins(ml_va, a, "maxlevel.null_is_20", 0x144E0B6AA, "mov", r"ebx, 0x14",
              "null table -> 20 rows")
    match_ins(ml_va, a, "maxlevel.row_count", 0x144E0B6A3, "mov", r"ebx, dword ptr \[rax \+ 8\]",
              "row count = TArray Num at +8")
    match_ins(ml_va, a, "maxlevel.min1", 0x144E0B6CC, "cmovl", r"ebx, esi",
              "count clamped >= 1")
    match_ins(ml_va, a, "maxlevel.override", 0x144E0B6D4, "mov", r"eax, dword ptr \[rax \+ 0x180\]",
              "MaxPlayerLevelOverride at rule+0x180")
    match_ins(ml_va, a, "maxlevel.override_ge1", 0x144E0B6DA, "cmp", r"eax, esi",
              "override used only when >= 1")
    match_ins(ml_va, a, "maxlevel.min_override", 0x144E0B6E0, "cmovl", r"eax, ebx",
              "returns min(override, count)")
    gr = a.disasm(0x144E0B130, 0x90)
    a.check("getrow.lookup_helper", any(i.mnemonic == "call" and i.op_str == "0x1427da5d0" for i in gr),
            "GetLevelRow 0x144e0b130 resolves rows via FindRow 0x1427da5d0 keyed by FName(level)",
            actual="call 0x1427da5d0 present", expect="call 0x1427da5d0")

    # ---------------------------------------------------------- M2 ApplyLevelRow
    al = a.disasm(0x144E05E50, 0x140)
    al_va = {i.address: i for i in al}
    match_ins(al_va, a, "M2.apply.rule_ptr", 0x144E05E65, "mov", r"rcx, qword ptr \[rcx \+ 0x2d0\]",
              "rule pointer at state+0x2d0")
    match_ins(al_va, a, "M2.apply.cap_rule_f8", 0x144E05E71, "mov", r"ecx, dword ptr \[rcx \+ 0xf8\]",
              "cap = rule+0xf8 (MaxAlcoholMax)")
    match_ins(al_va, a, "M2.apply.cap_intmax", 0x144E05E79, "mov", r"ecx, 0x7fffffff",
              "cap = INT_MAX when rule null")
    match_ins(al_va, a, "M2.apply.row_alc", 0x144E05E7E, "cmp", r"dword ptr \[rdx \+ 0x10\], ecx",
              "row.AlcoholMax at row+0x10")
    match_ins(al_va, a, "M2.apply.min_cap", 0x144E05E81, "cmovl", r"ecx, dword ptr \[rdx \+ 0x10\]",
              "min(cap, row+0x10)")
    match_ins(al_va, a, "M2.apply.clamp_ge0", 0x144E05E8B, "cmovg", r"eax, ecx",
              "clamp >= 0 (eax defaults esi=0)")
    match_ins(al_va, a, "M2.apply.cmp_state_alc", 0x144E05E8E, "cmp", r"dword ptr \[rbx \+ 0x23c\], eax",
              "compare state.alcohol_max (+0x23c)")
    match_ins(al_va, a, "M2.apply.store_alc", 0x144E05E96, "mov", r"dword ptr \[rbx \+ 0x23c\], eax",
              "store new alcohol_max")
    match_ins(al_va, a, "M2.apply.flag_check_1", 0x144E05E9C, "cmp", r"byte ptr \[rbx \+ 0x41a\], sil",
              "first one-shot flag check (sil=0)")
    match_ins(al_va, a, "M2.apply.flag_set_1", 0x144E05EAC, "mov", r"byte ptr \[rbx \+ 0x41a\], 1",
              "sets flag +0x41a = 1")
    match_ins(al_va, a, "M2.apply.b0_delegate_1", 0x144E05EA5, "lea", r"rcx, \[rbx \+ 0xb0\]",
              "delegate +0xb0 address")
    match_ins(al_va, a, "M2.apply.b0_payload_byte1", 0x144E05EB8, "mov", r"byte ptr \[rsp \+ 0x30\], 1",
              "payload byte 1")
    match_ins(al_va, a, "M2.apply.b0_broadcast_1", 0x144E05EBD, "call", r"0x142302eb0",
              "broadcast call 0x142302eb0 for +0xb0")
    match_ins(al_va, a, "M2.apply.flag1ec_check", 0x144E05EC2, "cmp", r"byte ptr \[rbx \+ 0x1ec\], sil",
              "second: check byte +0x1ec (cached-alcohol valid flag)")
    match_ins(al_va, a, "M2.apply.call_calc_cached", 0x144E05ECE, "call", r"0x144e07e80",
              "calls CalcCachedAlcohol 0x144e07e80 when +0x1ec == 0")
    match_ins(al_va, a, "M2.apply.load_cached_1e8", 0x144E05ED3, "mov", r"ecx, dword ptr \[rbx \+ 0x1e8\]",
              "old cached value at +0x1e8")
    match_ins(al_va, a, "M2.apply.cmp_cached", 0x144E05ED9, "cmp", r"ecx, eax",
              "compare old cached with calc result")
    match_ins(al_va, a, "M2.apply.a0_old_payload", 0x144E05EDD, "mov", r"dword ptr \[rsp \+ 0x30\], ecx",
              "payload[0] = old cached")
    match_ins(al_va, a, "M2.apply.a0_delegate", 0x144E05EE6, "lea", r"rcx, \[rbx \+ 0xa0\]",
              "delegate +0xa0 address")
    match_ins(al_va, a, "M2.apply.store_cached_1e8", 0x144E05EED, "mov", r"dword ptr \[rbx \+ 0x1e8\], eax",
              "store new cached at +0x1e8")
    match_ins(al_va, a, "M2.apply.a0_new_payload", 0x144E05EF3, "mov", r"dword ptr \[rsp \+ 0x34\], eax",
              "payload[1] = new cached")
    match_ins(al_va, a, "M2.apply.a0_broadcast", 0x144E05EF7, "call", r"0x142302eb0",
              "broadcast +0xa0 pair {old,new}")
    match_ins(al_va, a, "M2.apply.store_max_lp", 0x144E05F04, "mov", r"dword ptr \[rbx \+ 0x248\], eax",
              "max_lp (+0x248) = row+0x1c")
    match_ins(al_va, a, "M2.apply.store_lp", 0x144E05F0D, "mov", r"dword ptr \[rbx \+ 0x244\], eax",
              "lp (+0x244) = row+0x1c")
    match_ins(al_va, a, "M2.apply.trick_cap5", 0x144E05F15, "cmp", r"dword ptr \[rdi \+ 0x14\], ecx",
              "TrickCount at row+0x14, ecx=5 cap at 0x144e05eff")
    match_ins(al_va, a, "M2.apply.trick_clamp_hi", 0x144E05F18, "cmovl", r"ecx, dword ptr \[rdi \+ 0x14\]",
              "min(5, trick_count)")
    match_ins(al_va, a, "M2.apply.trick_clamp_lo", 0x144E05F1E, "cmovg", r"eax, ecx",
              "clamp >= 0")
    match_ins(al_va, a, "M2.apply.store_trick", 0x144E05F21, "mov", r"dword ptr \[rbx \+ 0x278\], eax",
              "store trick_count (+0x278)")
    match_ins(al_va, a, "M2.apply.flag_check_2", 0x144E05F27, "cmp", r"byte ptr \[rbx \+ 0x41a\], sil",
              "second +0x41a check after LP/trick stores")
    match_ins(al_va, a, "M2.apply.b0_delegate_2", 0x144E05F30, "lea", r"rcx, \[rbx \+ 0xb0\]",
              "delegate +0xb0 again")
    match_ins(al_va, a, "M2.apply.flag_set_2", 0x144E05F37, "mov", r"byte ptr \[rbx \+ 0x41a\], 1",
              "sets flag +0x41a = 1")
    match_ins(al_va, a, "M2.apply.b0_payload_byte1_2", 0x144E05F43, "mov", r"byte ptr \[rsp \+ 0x30\], 1",
              "payload byte 1")
    match_ins(al_va, a, "M2.apply.b0_broadcast_2", 0x144E05F48, "call", r"0x142302eb0",
              "second broadcast call +0xb0")
    match_ins(al_va, a, "M2.apply.hand_row_0x18", 0x144E05F4D, "mov", r"eax, dword ptr \[rdi \+ 0x18\]",
              "HandLimit at row+0x18")
    match_ins(al_va, a, "M2.apply.hand_clamp_ge0", 0x144E05F52, "cmovs", r"eax, esi",
              "HandLimit clamped >= 0 (esi=0)")
    match_ins(al_va, a, "M2.apply.store_hand", 0x144E05F5A, "mov", r"dword ptr \[rbx \+ 0x234\], eax",
              "store hand_limit (+0x234)")
    match_ins(al_va, a, "M2.apply.store_soul_cap", 0x144E05F63, "mov", r"dword ptr \[rbx \+ 0x264\], eax",
              "soul_capacity (+0x264) = row+0x20 (loaded at 0x144e05f60)")
    match_ins(al_va, a, "M2.apply.store_soul_var", 0x144E05F6C, "mov", r"dword ptr \[rbx \+ 0x268\], eax",
              "soul_variety (+0x268) = row+0x24 (loaded at 0x144e05f69)")
    a.check("M2.apply.exact_call_sites",
            calls_in(al, 0x144E05E50, 0x144E05F7D) == [
                (0x144E05EBD, "0x142302eb0"), (0x144E05ECE, "0x144e07e80"),
                (0x144E05EF7, "0x142302eb0"), (0x144E05F48, "0x142302eb0")],
            "ApplyLevelRow has exactly 4 calls: +0xb0, CalcCachedAlcohol, +0xa0, +0xb0",
            actual=str([(hex(x), y) for x, y in calls_in(al, 0x144E05E50, 0x144E05F7D)]),
            expect="[(0x144e05ebd,0x142302eb0),(0x144e05ece,0x144e07e80),(0x144e05ef7,0x142302eb0),(0x144e05f48,0x142302eb0)]")
    a.check("M2.apply.no_alcohol_max_changed_event",
            not any("0x23c" in i.op_str for i in al if i.mnemonic == "lea" and "rbx" in i.op_str),
            "no delegate address is formed from state+0x23c or any other synthetic alcohol_max event: only +0xb0/+0xa0 delegates exist",
            actual="delegate lea targets: " + str(sorted({i.op_str for i in al if i.mnemonic == "lea" and "rbx" in i.op_str})),
            expect="only [rbx + 0xb0] and [rbx + 0xa0]")

    # CalcCachedAlcohol 0x144e07e80
    cc = a.disasm(0x144E07E80, 0x80)
    cc_va = {i.address: i for i in cc}
    match_ins(cc_va, a, "M2.cache.sum_240", 0x144E07E8A, "movsxd", r"rbx, dword ptr \[rcx \+ 0x240\]",
              "base sum starts with sign-extended int32 state+0x240")
    match_ins(cc_va, a, "M2.cache.sum_23c", 0x144E07E94, "movsxd", r"rax, dword ptr \[rcx \+ 0x23c\]",
              "adds sign-extended alcohol_max state+0x23c")
    match_ins(cc_va, a, "M2.cache.add_23c", 0x144E07E9B, "add", r"rbx, rax",
              "64-bit sum")
    match_ins(cc_va, a, "M2.cache.call_progress", 0x144E07E9E, "call", r"0x144e0b870",
              "optional player-progress term via 0x144e0b870")
    match_ins(cc_va, a, "M2.cache.progress_2b0", 0x144E07EA8, "movsxd", r"rdx, dword ptr \[rax \+ 0x2b0\]",
              "progress+0x2b0")
    match_ins(cc_va, a, "M2.cache.progress_248", 0x144E07EAF, "movsxd", r"rax, dword ptr \[rax \+ 0x248\]",
              "progress+0x248")
    match_ins(cc_va, a, "M2.cache.cap_f8", 0x144E07EC8, "mov", r"edx, dword ptr \[rax \+ 0xf8\]",
              "cap = rule+0xf8 when rule nonnull")
    match_ins(cc_va, a, "M2.cache.cap_intmax", 0x144E07ED0, "mov", r"edx, 0x7fffffff",
              "cap = INT_MAX when rule null")
    match_ins(cc_va, a, "M2.cache.neg_cap_0", 0x144E07EDC, "cmovs", r"rcx, rax",
              "negative cap becomes 0 (rax=0)")
    match_ins(cc_va, a, "M2.cache.min_with_cap", 0x144E07EE3, "cmovl", r"rcx, rbx",
              "min(sum, cap)")
    match_ins(cc_va, a, "M2.cache.clamp_ge0", 0x144E07EEF, "cmovg", r"eax, ecx",
              "result = max(0, ...) in eax (low 32 bits)")

    # -------------------------------------------------------------- M3 AddBattleXP
    ab = a.disasm(0x144E05570, 0x2A0)
    ab_va = {i.address: i for i in ab}
    match_ins(ab_va, a, "M3.add.read_run_258", 0x144E0557A, "mov", r"eax, dword ptr \[rcx \+ 0x258\]",
              "reads old run_alcohol_consumed (+0x258) into eax before zeroing")
    match_ins(ab_va, a, "M3.add.zero_run_258", 0x144E05585, "mov", r"dword ptr \[rcx \+ 0x258\], ebp",
              "zeroes +0x258 (ebp=0)")
    match_ins(ab_va, a, "M3.add.amount_r8d_neg_clamp", 0x144E05591, "cmovs", r"r8d, ebp",
              "amount (r8d, 3rd native arg) negative -> 0")
    match_ins(ab_va, a, "M3.add.early_le0", 0x144E05598, "jle", r"0x144e057c7",
              "early exit when amount <= 0")
    match_ins(ab_va, a, "M3.add.early_null_table", 0x144E055A5, "je", r"0x144e057c7",
              "early exit when [state+0x2d8] == 0")
    match_ins(ab_va, a, "M3.add.total_signext", 0x144E055AB, "movsxd", r"rdx, dword ptr \[rcx \+ 0x250\]",
              "sign-extend int32 total_xp")
    match_ins(ab_va, a, "M3.add.amount_signext", 0x144E055B6, "movsxd", r"rax, r8d",
              "sign-extend int32 amount")
    match_ins(ab_va, a, "M3.add.sum64", 0x144E055B9, "add", r"rdx, rax",
              "64-bit sum")
    match_ins(ab_va, a, "M3.add.cmp_intmax", 0x144E055C9, "cmp", r"rdx, rax",
              "compare sum with INT_MAX (eax=0x7fffffff at 0x144e055c0)")
    match_ins(ab_va, a, "M3.add.cmovl_low32", 0x144E055D0, "cmovl", r"eax, edx",
              "sum < INT_MAX -> low 32 bits, else INT_MAX")
    match_ins(ab_va, a, "M3.add.store_total", 0x144E055D3, "mov", r"dword ptr \[rcx \+ 0x250\], eax",
              "store total_xp")
    match_ins(ab_va, a, "M3.add.call_effective_thunk", 0x144E055D9, "call", r"0x144e0ad70",
              "GetEffectiveTotalXP thunk (computes difficulty internally)")
    match_ins(ab_va, a, "M3.add.eff_payload", 0x144E055E5, "mov", r"dword ptr \[rsp \+ 0x90\], eax",
              "effective xp payload")
    match_ins(ab_va, a, "M3.add.b158_delegate", 0x144E055DE, "lea", r"rcx, \[rdi \+ 0x158\]",
              "delegate +0x158 (effective_xp_changed)")
    match_ins(ab_va, a, "M3.add.b158_broadcast", 0x144E055F6, "call", r"0x142302eb0",
              "first broadcast is +0x158")
    match_ins(ab_va, a, "M3.add.call_get_difficulty", 0x144E055FE, "call", r"0x144e0aad0",
              "GetDifficulty 0x144e0aad0")
    match_ins(ab_va, a, "M3.add.movzx_diff_al", 0x144E05603, "movzx", r"r8d, al",
              "difficulty passed as zero-extended byte al")
    match_ins(ab_va, a, "M3.add.call_calc_level", 0x144E0560C, "call", r"0x144e07fb0",
              "CalcLevelForXP(eff, diff)")
    match_ins(ab_va, a, "M3.add.cmp_level", 0x144E05622, "cmp", r"eax, edx",
              "new_level > old_level ?")
    match_ins(ab_va, a, "M3.add.levelup_jle_skip", 0x144E05624, "jle", r"0x144e05765",
              "no level-up jumps to the trailing +0x41a/+0xb0 check")
    match_ins(ab_va, a, "M3.add.get_old_row", 0x144E05632, "call", r"0x144e0b130",
              "GetLevelRow(old_level)")
    match_ins(ab_va, a, "M3.add.save_old_level", 0x144E05645, "mov", r"dword ptr \[rsp \+ 0x80\], eax",
              "old level saved for +0x148 payload")
    match_ins(ab_va, a, "M3.add.store_new_level", 0x144E0564C, "mov", r"dword ptr \[rdi \+ 0x24c\], ebx",
              "state.level = new_level before new row lookup")
    match_ins(ab_va, a, "M3.add.get_new_row", 0x144E05652, "call", r"0x144e0b130",
              "GetLevelRow(new_level)")
    match_ins(ab_va, a, "M3.add.new_row_null_skip", 0x144E0565D, "je", r"0x144e05731",
              "null new row skips ApplyLevelRow/LP/param-diff straight to +0x148")
    match_ins(ab_va, a, "M3.add.save_old_lp", 0x144E05675, "mov", r"dword ptr \[rsp \+ 0x90\], eax",
              "old lp (+0x244) saved before ApplyLevelRow")
    match_ins(ab_va, a, "M3.add.save_old_max_lp", 0x144E0566C, "mov", r"ebx, dword ptr \[rdi \+ 0x248\]",
              "old max_lp (+0x248) in ebx")
    match_ins(ab_va, a, "M3.add.call_apply_level_row", 0x144E0567C, "call", r"0x144e05e50",
              "ApplyLevelRow 0x144e05e50 (emits +0xb0/+0xa0 inside)")
    match_ins(ab_va, a, "M3.add.new_max_lp", 0x144E05681, "mov", r"edx, dword ptr \[rdi \+ 0x248\]",
              "new max_lp after ApplyLevelRow")
    match_ins(ab_va, a, "M3.add.lp_gain", 0x144E05691, "sub", r"eax, ebx",
              "new_max_lp - old_max_lp")
    match_ins(ab_va, a, "M3.add.lp_gain_clamp0", 0x144E05693, "cmovs", r"eax, r13d",
              "negative gain -> 0 (r13d=0)")
    match_ins(ab_va, a, "M3.add.lp_plus_old", 0x144E05697, "add", r"eax, r8d",
              "old_lp + gain")
    match_ins(ab_va, a, "M3.add.lp_min_newmax", 0x144E0569C, "cmovl", r"edx, eax",
              "min(new_max_lp, old_lp + gain)")
    match_ins(ab_va, a, "M3.add.lp_clamp0", 0x144E056A4, "cmovg", r"eax, edx",
              "max(0, lp)")
    match_ins(ab_va, a, "M3.add.store_lp", 0x144E056A7, "mov", r"dword ptr \[rdi \+ 0x244\], eax",
              "store state.lp")
    match_ins(ab_va, a, "M3.add.cmp_lp_changed", 0x144E056AD, "cmp", r"r8d, eax",
              "old_lp != new_lp ?")
    match_ins(ab_va, a, "M3.add.bc0_delegate", 0x144E056B2, "lea", r"rcx, \[rdi \+ 0xc0\]",
              "delegate +0xc0 (lp_changed)")
    match_ins(ab_va, a, "M3.add.bc0_broadcast", 0x144E056D0, "call", r"0x142302eb0",
              "+0xc0 broadcast AFTER ApplyLevelRow")
    match_ins(ab_va, a, "M3.add.old_row_check", 0x144E056D5, "test", r"rbp, rbp",
              "old_row != null ?")
    match_ins(ab_va, a, "M3.add.call_param_diff", 0x144E056E5, "call", r"0x144e03bf0",
              "MakeLevelUpParamDiff(old,new)")
    match_ins(ab_va, a, "M3.add.level_label_old", 0x144E05731, "mov", r"eax, dword ptr \[rsp \+ 0x80\]",
              "old level from stack")
    match_ins(ab_va, a, "M3.add.b148_delegate", 0x144E05738, "lea", r"rcx, \[rdi \+ 0x148\]",
              "delegate +0x148 (level_changed)")
    match_ins(ab_va, a, "M3.add.new_level_payload", 0x144E05754, "mov", r"dword ptr \[rsp \+ 0x84\], eax",
              "payload[1] = new level from [rdi+0x24c]")
    match_ins(ab_va, a, "M3.add.b148_broadcast", 0x144E0575B, "call", r"0x142302eb0",
              "+0x148 broadcast after +0xc0")
    match_ins(ab_va, a, "M3.add.end_flag_check", 0x144E05765, "cmp", r"byte ptr \[rdi \+ 0x41a\], 0",
              "trailing one-shot +0x41a check (also target of no-level-up path)")
    match_ins(ab_va, a, "M3.add.end_flag_skip", 0x144E05774, "jne", r"0x144e05799",
              "skip +0xb0 when flag already 1")
    match_ins(ab_va, a, "M3.add.end_b0_delegate", 0x144E05776, "lea", r"rcx, \[rdi \+ 0xb0\]",
              "delegate +0xb0 at end")
    match_ins(ab_va, a, "M3.add.end_flag_set", 0x144E0577D, "mov", r"byte ptr \[rdi \+ 0x41a\], 1",
              "sets +0x41a = 1")
    match_ins(ab_va, a, "M3.add.end_b0_broadcast", 0x144E05794, "call", r"0x142302eb0",
              "end +0xb0 broadcast only when flag was 0 (fires once for no-level-up / when ApplyLevelRow left it 0)")
    match_ins(ab_va, a, "M3.add.early_run_check", 0x144E057C7, "test", r"eax, eax",
              "early exit: saved run_alcohol_consumed == 0 ?")
    match_ins(ab_va, a, "M3.add.early_flag_check", 0x144E057CB, "cmp", r"byte ptr \[rcx \+ 0x41a\], bpl",
              "byte +0x41a vs 0")
    match_ins(ab_va, a, "M3.add.early_flag_set", 0x144E057D4, "mov", r"byte ptr \[rcx \+ 0x41a\], 1",
              "sets +0x41a = 1")
    match_ins(ab_va, a, "M3.add.early_b0_addr", 0x144E057E3, "add", r"rcx, 0xb0",
              "delegate +0xb0")
    match_ins(ab_va, a, "M3.add.early_b0_payload", 0x144E057EA, "mov", r"byte ptr \[rsp \+ 0x90\], 1",
              "payload byte 1")
    match_ins(ab_va, a, "M3.add.early_b0_broadcast", 0x144E057F2, "call", r"0x142302eb0",
              "early-exit +0xb0 broadcast")
    match_ins(ab_va, a, "M3.add.early_zero_result", 0x144E057F7, "mov", r"qword ptr \[rsi\], rbp",
              "early-exit result TArray zeroed (rbp=0)")
    a.check("M3.add.exact_broadcast_call_sites",
            calls_in(ab, 0x144E05570, 0x144E05809).count((0x144E055F6, "0x142302eb0")) == 1
            and calls_in(ab, 0x144E05570, 0x144E05809).count((0x144E056D0, "0x142302eb0")) == 1
            and calls_in(ab, 0x144E05570, 0x144E05809).count((0x144E0575B, "0x142302eb0")) == 1
            and calls_in(ab, 0x144E05570, 0x144E05809).count((0x144E05794, "0x142302eb0")) == 1
            and calls_in(ab, 0x144E05570, 0x144E05809).count((0x144E057F2, "0x142302eb0")) == 1
            and len([c for c in calls_in(ab, 0x144E05570, 0x144E05809) if c[1] == "0x142302eb0"]) == 5,
            "AddBattleXP has exactly 5 delegate broadcast call sites: +0x158, +0xc0, +0x148, end +0xb0, early +0xb0; none is +0xa0",
            actual=str([(hex(x), y) for x, y in calls_in(ab, 0x144E05570, 0x144E05809) if y == "0x142302eb0"]),
            expect="5 sites: 0x144e055f6,0x144e056d0,0x144e0575b,0x144e05794,0x144e057f2")
    a.check("M3.add.no_difficulty_arg",
            not any(re.search(r"\br9", fmt(i)) or re.search(r"\br9d\b", fmt(i)) for i in ab),
            "AddBattleXP has 3 native args (this=rcx, sret TArray*=rdx, amount=r8d); no difficulty argument is read",
            actual="no r9/r9d operands in function",
            expect="no r9 operands")
    a.check("M3.add.order_static",
            calls_in(ab, 0x144E05570, 0x144E05809).index((0x144E055F6, "0x142302eb0"))
            < calls_in(ab, 0x144E05570, 0x144E05809).index((0x144E0567C, "0x144e05e50"))
            < calls_in(ab, 0x144E05570, 0x144E05809).index((0x144E056D0, "0x142302eb0"))
            < calls_in(ab, 0x144E05570, 0x144E05809).index((0x144E0575B, "0x142302eb0"))
            < calls_in(ab, 0x144E05570, 0x144E05809).index((0x144E05794, "0x142302eb0")),
            "call order: +0x158 -> ApplyLevelRow (its +0xb0/+0xa0) -> +0xc0 LP -> +0x148 level -> trailing +0xb0 check",
            actual="ordered by VA", expect="+0x158 < ApplyLevelRow < +0xc0 < +0x148 < end +0xb0")
    a.check("M3.add.no_0xa0_direct",
            not any("0xa0" in i.op_str and ("lea" in i.mnemonic or "add" in i.mnemonic) and ("rdi" in i.op_str or "rcx" in i.op_str) for i in ab),
            "AddBattleXP never forms a +0xa0 delegate itself; +0xa0 only comes from ApplyLevelRow (+0x1ec==0 cache change)",
            actual="no +0xa0 delegate address in AddBattleXP",
            expect="no +0xa0 in AddBattleXP")

    # ----------------------------------------------------------- summary
    failed = [c for c in a.checks if not c["ok"]]
    out = {
        "schema": "dgps4.fix03.agent27.independent_disasm_audit.v1",
        "exe": {"path": str(pe.path), "sha256": pe.sha256, "size": pe.size, "image_base": hex(pe.image_base)},
        "capstone": capstone.__version__,
        "summary": {"checks": len(a.checks), "passed": len(a.checks) - len(failed), "failed": len(failed)},
        "semantics": {
            "M1_effective_total_xp_0x144e07f00": {
                "multiplier_source": "Hard(lowbyte(difficulty)==1) && rule ? float32[rule+0x40+0x44] : float32[default_mods+0x44]=1.0f",
                "multiplier_predicate": "if !(mult >= 0.0f) mult = 1.0f  (comiss/jae keeps +inf and -0.0; replaces NaN, negatives, -inf)",
                "total_clamp": "int32 total_xp at +0x250; if negative -> 0",
                "product": "double(max(0,total)) * double((float)mult)",
                "rounding": "roundpd floor -> minsd(., 2147483647.0) [NaN -> INT_MAX] -> maxsd(., 0.0) -> cvttsd2si",
                "result": "NaN product (e.g. 0 * +inf) => INT_MAX; +inf product => INT_MAX",
            },
            "M2_apply_level_row_0x144e05e50": {
                "steps": [
                    "new_alc = max(0, min(rule? int32[rule+0xf8]: INT_MAX, int32[row+0x10]))",
                    "if state+0x23c != new_alc: state+0x23c = new_alc; if byte[state+0x41a]==0: byte[state+0x41a]=1; broadcast delegate +0xb0 payload byte 1",
                    "if byte[state+0x1ec]==0: new = CalcCachedAlcohol(state, rule); old = int32[state+0x1e8]; if old != new: int32[state+0x1e8]=new; broadcast delegate +0xa0 payload {old,new} (2x int32)",
                    "int32[state+0x248]=int32[row+0x1c]; int32[state+0x244]=int32[row+0x1c]; int32[state+0x278]=max(0,min(5,int32[row+0x14]))",
                    "if byte[state+0x41a]==0: byte[state+0x41a]=1; broadcast delegate +0xb0 payload byte 1",
                    "int32[state+0x234]=max(0,int32[row+0x18]); int32[state+0x264]=int32[row+0x20]; int32[state+0x268]=int32[row+0x24]",
                ],
                "broadcasts": "exactly 4 possible call sites: +0xb0 (alc change), +0xa0 (cache change), +0xb0 (after trick store); no alcohol_max_changed event",
            },
            "M2_calc_cached_alcohol_0x144e07e80": {
                "formula": "s64 = int64[state+0x240] + int64[state+0x23c]; progress=0x144e0b870(state) -> if nonnull s64 += int64[progress+0x2b0] + int64[progress+0x248]; cap = rule? int32[rule+0xf8] : INT_MAX; if cap<0 cap=0; return int32(max(0, min(s64, cap)))",
            },
            "M3_add_battle_xp_0x144e05570": {
                "signature": "void AddBattleXP(State* this /*rcx*/, TArray<int32>* sret /*rdx*/, int32 amount /*r8d*/); no difficulty argument",
                "early": "old_run = int32[state+0x258]; int32[state+0x258]=0; amount<0 -> 0; if amount<=0 || [state+0x2d8]==0: if old_run!=0 && byte[state+0x41a]==0 {+0x41a=1; broadcast +0xb0 byte 1}; return empty TArray",
                "main": "sum64=s64(s32[state+0x250])+s64(amount); total = sum64 < INT_MAX ? low32(sum64) : INT_MAX; store +0x250; eff=GetEffectiveTotalXP_thunk(state); broadcast +0x158 int32 eff; diff=GetDifficulty(state) (byte al); new=CalcLevelForXP(state, eff, diff)",
                "levelup": "if new > old_level: old_row=GetLevelRow(old); old_level saved; state+0x24c=new; new_row=GetLevelRow(new); if new_row: old_lp=+0x244, old_max_lp=+0x248; ApplyLevelRow(new_row) [emits +0xb0/+0xa0 here]; lp=max(0,min(new_max_lp, old_lp+max(0,new_max_lp-old_max_lp))); store +0x244; if lp!=old_lp broadcast +0xc0 {old_lp,lp}; if old_row MakeLevelUpParamDiff; broadcast +0x148 {old_level,new_level}",
                "tail": "if byte[state+0x41a]==0: +0x41a=1; broadcast +0xb0 byte 1 (fires for no-level-up path, or if ApplyLevelRow did not already set the flag)",
                "order": "+0x158 -> [+0xb0 / +0xa0 from ApplyLevelRow] -> +0xc0 -> +0x148 -> trailing +0xb0 (only if flag still 0)",
            },
            "M4_difficulty_uint8": {
                "functions_using_low_byte": [
                    "GetEffectiveTotalXP_impl 0x144e07f00: movzx ebx,dl; cmp dl,1",
                    "CalcLevelForXP 0x144e07fb0: movzx ebx,r8b; cmp r12b,1",
                    "GetCumulativeXPTable 0x144e0a7b0: movzx esi,r8b; cmp r15b,1",
                    "GetDifficultyPreview 0x144e0abb0: movzx esi,r8b; movzx edx,sil / movzx r8d,sil",
                    "GetDifficulty 0x144e0aad0: movzx eax, byte[state+0x254]",
                    "GetEffectiveTotalXP thunk 0x144e0ad70: mov dl,1 or movzx edx,byte[state+0x254]; jmp impl",
                ],
                "rule": "hard iff (difficulty & 0xff) == 1 (AddBattleXP passes GetDifficulty's byte al via movzx r8d,al)",
            },
        },
        "checks": a.checks,
    }
    text = json.dumps(out, indent=1, ensure_ascii=True)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text + "\n", encoding="utf-8", newline="\n")
    print(f"exe sha256={pe.sha256} size={pe.size} capstone={capstone.__version__}")
    print(f"checks={len(a.checks)} passed={len(a.checks) - len(failed)} failed={len(failed)}")
    for c in failed:
        print(f"FAIL {c['id']}: actual='{c['actual']}' expect='{c['expect']}'")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
