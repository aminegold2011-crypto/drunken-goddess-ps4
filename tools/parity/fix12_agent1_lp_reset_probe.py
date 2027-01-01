#!/usr/bin/env python3
"""fix12c helper (agent-1) — independent original-exe LP/reset anchor probe.

Static verification of the recovered BCS_PlayerProgressSubsystem LP/reset
semantics against the original shipping executable:

  * ctor 0x144d11460: LP/MaxLP (+0x244/+0x248) = 0, level (+0x24c) = 1,
    difficulty (+0x254) = 0            (no initial_lp=3 member in shipping);
  * ApplyLevelRow 0x144e05e50: MaxLP (+0x248) = LP (+0x244) = row +0x1c;
  * ResetProgressForNewGame 0x144d273e0 -> ResetOrTransitionCore 0x144e106f0;
  * ResetOrTransitionCore reset path @0x144e10cb7..0x144e1121a:
      saved = {level +0x24c, xp +0x250, diff +0x254}
      DeleteOldSave 0x144e11540; diff restored; xp = max(0, xp)
      max_level = GetMaxPlayerLevel 0x144e0b670
      diff = demo ? 0 : (GameLevelCount>1 && current_game_level==count ? 1 : diff)
      effective_xp = GetEffectiveTotalXP 0x144e0ad70 (floor clamp of xp*f32)
      candidate = CalcLevelForXP 0x144e07fb0 (accumulated XPToThisLevel[Hard])
      level = max(1, min(candidate, max_level))
      row = GetLevelRow(level); ApplyLevelRow(row) -> LP = MaxLP = row.LP
  * StartNewGameWithDifficulty 0x144e13350: guards 0x418/0x419, clears
    +0x1b0/+0x1d4, sets difficulty, calls ResetOrTransitionCore 0x144e106f0.

Also verifies the extracted DT_PlayerLevelStatus table pin (sha256
f8f6cfe566181998aec867b567b68f6215801937254f43831a9ef7ce2b0a2ccf, rowCount
20) and its LP bands (rows 1-2: 0, 3-5: 1, 6-9: 2, 10-20: 3), plus an offline
Python model
of the recovered reset/LP recompute rule over fixed vectors.

The shipping exe pin is sha256
9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082, 151393064
bytes, image base 0x140000000.  PE mapping is pure stdlib; Capstone is optional
and adds instruction-text cross-checks when installed.

Run from the repo root:
  python tools/parity/fix12_agent1_lp_reset_probe.py \
      --exe "C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" \
      --out reports/evidence/fix12/agent1/lp_reset_anchors_probe.json \
      --text-out reports/evidence/fix12/agent1/lp_reset_anchors_probe.txt
  python tools/parity/fix12_agent1_lp_reset_probe.py --offline
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.fix12.agent1.lp_reset_anchors.v1"
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064
EXE_IMAGE_BASE = 0x140000000
DT_REL = "analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json"
DT_SHA256 = "f8f6cfe566181998aec867b567b68f6215801937254f43831a9ef7ce2b0a2ccf"
DT_ROW_COUNT = 20
DT_LP_BANDS = {1: 0, 2: 0, 3: 1, 4: 1, 5: 1, 6: 2, 7: 2, 8: 2, 9: 2, 10: 3,
               11: 3, 12: 3, 13: 3, 14: 3, 15: 3, 16: 3, 17: 3, 18: 3, 19: 3,
               20: 3}
DEMO_FLAG_VA = 0x144480680
DEMO_FLAG_BYTES = "32c0c3"  # xor al, al; ret  -> Shipping demo build == false

# (name, va, raw_hex, expected_disasm, group, call_target_or_None)
# Every anchor was independently re-disassembled from the pinned original exe
# (image base 0x140000000); call targets decode the rel32 operand.
ANCHORS = [
    ("ctor_xor", 0x144d11472, "33ff", "xor edi, edi", "ctor", None),
    ("ctor_lp", 0x144d11683, "4889bb44020000", "mov qword ptr [rbx + 0x244], rdi", "ctor", None),
    ("ctor_lvl", 0x144d1168a, "48c7834c02000001000000", "mov qword ptr [rbx + 0x24c], 1", "ctor", None),
    ("ctor_diff", 0x144d11695, "4088bb54020000", "mov byte ptr [rbx + 0x254], dil", "ctor", None),
    ("app_src", 0x144e05efc, "8b471c", "mov eax, dword ptr [rdi + 0x1c]", "apply_level_row", None),
    ("app_maxlp", 0x144e05f04, "898348020000", "mov dword ptr [rbx + 0x248], eax", "apply_level_row", None),
    ("app_src2", 0x144e05f0a, "8b471c", "mov eax, dword ptr [rdi + 0x1c]", "apply_level_row", None),
    ("app_lp", 0x144e05f0d, "898344020000", "mov dword ptr [rbx + 0x244], eax", "apply_level_row", None),
    ("rpn_rax", 0x144d273e6, "488b4220", "mov rax, qword ptr [rdx + 0x20]", "reset_progress_for_new_game", None),
    ("rpn_call", 0x144d273fe, "e8ed920e00", "call 0x144e106f0", "reset_progress_for_new_game", 0x144e106f0),
    ("rpn_mov", 0x144d27403, "8803", "mov byte ptr [rbx], al", "reset_progress_for_new_game", None),
    ("rpn_ret", 0x144d2740a, "c3", "ret", "reset_progress_for_new_game", None),
    ("rc_lvl", 0x144e10cb7, "8b874c020000", "mov eax, dword ptr [rdi + 0x24c]", "reset_core", None),
    ("rc_xp", 0x144e10cc1, "8b8750020000", "mov eax, dword ptr [rdi + 0x250]", "reset_core", None),
    ("rc_diff", 0x144e10ccb, "0fb68754020000", "movzx eax, byte ptr [rdi + 0x254]", "reset_core", None),
    ("rc_clr1b5", 0x144e10d17, "6689b7b5010000", "mov word ptr [rdi + 0x1b5], si", "reset_core", None),
    ("rc_del", 0x144e11135, "e806040000", "call 0x144e11540", "reset_core", 0x144e11540),
    ("rc_restdiff", 0x144e11142, "888754020000", "mov byte ptr [rdi + 0x254], al", "reset_core", None),
    ("rc_cmovs", 0x144e1114e, "0f48c6", "cmovs eax, esi", "reset_core", None),
    ("rc_storexp", 0x144e11151, "898750020000", "mov dword ptr [rdi + 0x250], eax", "reset_core", None),
    ("rc_maxlvl", 0x144e11157, "e814a5ffff", "call 0x144e0b670", "reset_core", 0x144e0b670),
    ("rc_cmptab", 0x144e1115f, "4839b7d8020000", "cmp qword ptr [rdi + 0x2d8], rsi", "reset_core", None),
    ("rc_demo", 0x144e11168, "e813f566ff", "call 0x144480680", "reset_core", 0x144480680),
    ("rc_glc", 0x144e1118d, "8b8820010000", "mov ecx, dword ptr [rax + 0x120]", "reset_core", None),
    ("rc_cmp1", 0x144e11193, "83f901", "cmp ecx, 1", "reset_core", None),
    ("rc_cmplevel", 0x144e11198, "398f9c010000", "cmp dword ptr [rdi + 0x19c], ecx", "reset_core", None),
    ("rc_sethard", 0x144e111a0, "c644244001", "mov byte ptr [rsp + 0x40], 1", "reset_core", None),
    ("rc_diff2", 0x144e111a7, "0fb68754020000", "movzx eax, byte ptr [rdi + 0x254]", "reset_core", None),
    ("rc_effxp", 0x144e111b5, "e8b69bffff", "call 0x144e0ad70", "reset_core", 0x144e0ad70),
    ("rc_calc", 0x144e111c5, "e8e66dffff", "call 0x144e07fb0", "reset_core", 0x144e07fb0),
    ("rc_cmp", 0x144e111d0, "413bc7", "cmp eax, r15d", "reset_core", None),
    ("rc_cmovl", 0x144e111d6, "440f4cf8", "cmovl r15d, eax", "reset_core", None),
    ("rc_mov1", 0x144e111da, "b801000000", "mov eax, 1", "reset_core", None),
    ("rc_cmp1b", 0x144e111df, "4183ff01", "cmp r15d, 1", "reset_core", None),
    ("rc_cmovg", 0x144e111e3, "410f4fc7", "cmovg eax, r15d", "reset_core", None),
    ("rc_storelvl", 0x144e111e9, "89874c020000", "mov dword ptr [rdi + 0x24c], eax", "reset_core", None),
    ("rc_getrow", 0x144e111ef, "e83c9fffff", "call 0x144e0b130", "reset_core", 0x144e0b130),
    ("rc_apply", 0x144e111ff, "e84c4cffff", "call 0x144e05e50", "reset_core", 0x144e05e50),
    ("rc_rest238", 0x144e11204, "8b442470", "mov eax, dword ptr [rsp + 0x70]", "reset_core", None),
    ("rc_rest260", 0x144e11210, "8b442474", "mov eax, dword ptr [rsp + 0x74]", "reset_core", None),
    ("sn_guard418", 0x144e1335a, "80b91804000000", "cmp byte ptr [rcx + 0x418], 0", "start_new_game", None),
    ("sn_guard419", 0x144e1336d, "80b91904000000", "cmp byte ptr [rcx + 0x419], 0", "start_new_game", None),
    ("sn_3f0", 0x144e1337a, "80b9f003000001", "cmp byte ptr [rcx + 0x3f0], 1", "start_new_game", None),
    ("sn_pre", 0x144e13383, "e878afffff", "call 0x144e0e300", "start_new_game", 0x144e0e300),
    ("sn_clr1b0", 0x144e1339f, "89abb0010000", "mov dword ptr [rbx + 0x1b0], ebp", "start_new_game", None),
    ("sn_clr1d4", 0x144e133a5, "4088abd4010000", "mov byte ptr [rbx + 0x1d4], bpl", "start_new_game", None),
    ("sn_demo", 0x144e133ac, "e8cfd266ff", "call 0x144480680", "start_new_game", 0x144480680),
    ("sn_diff", 0x144e133b8, "888b54020000", "mov byte ptr [rbx + 0x254], cl", "start_new_game", None),
    ("sn_reset", 0x144e133c1, "e82ad3ffff", "call 0x144e106f0", "start_new_game", 0x144e106f0),
    ("sn_notify", 0x144e133f1, "e8caf0ffff", "call 0x144e124c0", "start_new_game", 0x144e124c0),
    ("sn_ret1", 0x144e133fb, "b001", "mov al, 1", "start_new_game", None),
    ("demo", 0x144480680, "32c0", "xor al, al", "get_difficulty", None),
    ("gd_demo1", 0x144e0aad9, "e8a25b67ff", "call 0x144480680", "get_difficulty", 0x144480680),
    ("gd_xor", 0x144e0aae2, "32c0", "xor al, al", "get_difficulty", None),
    ("gd_demo2", 0x144e0aaea, "e8915b67ff", "call 0x144480680", "get_difficulty", 0x144480680),
    ("gd_glc", 0x144e0aaff, "8b8820010000", "mov ecx, dword ptr [rax + 0x120]", "get_difficulty", None),
    ("gd_cmp1", 0x144e0ab05, "83f901", "cmp ecx, 1", "get_difficulty", None),
    ("gd_set1", 0x144e0ab0a, "b001", "mov al, 1", "get_difficulty", None),
    ("gd_cmplevel", 0x144e0ab0c, "398b9c010000", "cmp dword ptr [rbx + 0x19c], ecx", "get_difficulty", None),
    ("gd_je", 0x144e0ab12, "7407", "je 0x144e0ab1b", "get_difficulty", None),
    ("gd_diff", 0x144e0ab14, "0fb68354020000", "movzx eax, byte ptr [rbx + 0x254]", "get_difficulty", None),
    ("eg_demo", 0x144e0ad79, "e8025967ff", "call 0x144480680", "effective_total_xp_wrapper", 0x144480680),
    ("eg_glc", 0x144e0ada6, "8b8820010000", "mov ecx, dword ptr [rax + 0x120]", "effective_total_xp_wrapper", None),
    ("eg_cmp1", 0x144e0adac, "83f901", "cmp ecx, 1", "effective_total_xp_wrapper", None),
    ("eg_set1", 0x144e0adb1, "b201", "mov dl, 1", "effective_total_xp_wrapper", None),
    ("eg_cmp", 0x144e0adb3, "398b9c010000", "cmp dword ptr [rbx + 0x19c], ecx", "effective_total_xp_wrapper", None),
    ("eg_je", 0x144e0adb9, "7407", "je 0x144e0adc2", "effective_total_xp_wrapper", None),
    ("eg_diff", 0x144e0adbb, "0fb69354020000", "movzx edx, byte ptr [rbx + 0x254]", "effective_total_xp_wrapper", None),
    ("ec_demo", 0x144e07f1a, "e8618767ff", "call 0x144480680", "effective_total_xp_core", 0x144480680),
    ("ec_add40", 0x144e07f39, "4883c040", "add rax, 0x40", "effective_total_xp_core", None),
    ("ec_xp", 0x144e07f44, "8b9f50020000", "mov ebx, dword ptr [rdi + 0x250]", "effective_total_xp_core", None),
    ("ec_mul", 0x144e07f4c, "f30f107044", "movss xmm6, dword ptr [rax + 0x44]", "effective_total_xp_core", None),
    ("ec_cmovs", 0x144e07f54, "0f48de", "cmovs ebx, esi", "effective_total_xp_core", None),
    ("ec_round", 0x144e07f91, "660f3a09da01", "roundpd xmm3, xmm2, 1", "effective_total_xp_core", None),
    ("ec_min", 0x144e07f97, "f20f5d1df121b501", "minsd xmm3, qword ptr [rip + 0x1b521f1]", "effective_total_xp_core", None),
    ("ec_max", 0x144e07f9f, "f20f5fd8", "maxsd xmm3, xmm0", "effective_total_xp_core", None),
    ("ec_cvtt", 0x144e07fa3, "f20f2cc3", "cvttsd2si eax, xmm3", "effective_total_xp_core", None),
    ("cl_null", 0x144e07fbd, "4883b9d802000000", "cmp qword ptr [rcx + 0x2d8], 0", "calc_level_for_xp", None),
    ("cl_ret1", 0x144e07fce, "b801000000", "mov eax, 1", "calc_level_for_xp", None),
    ("cl_maxlvl", 0x144e07ff9, "e872360000", "call 0x144e0b670", "calc_level_for_xp", 0x144e0b670),
    ("cl_cmpdiff", 0x144e080b4, "453ae5", "cmp r12b, r13b", "calc_level_for_xp", None),
    ("cl_hard", 0x144e080b9, "8b430c", "mov eax, dword ptr [rbx + 0xc]", "calc_level_for_xp", None),
    ("cl_test", 0x144e080bc, "85c0", "test eax, eax", "calc_level_for_xp", None),
    ("cl_jns", 0x144e080be, "7903", "jns 0x144e080c3", "calc_level_for_xp", None),
    ("cl_norm", 0x144e080c0, "8b4308", "mov eax, dword ptr [rbx + 8]", "calc_level_for_xp", None),
    ("cl_add", 0x144e080c3, "03f0", "add esi, eax", "calc_level_for_xp", None),
    ("cl_cmp", 0x144e080c5, "39b42488000000", "cmp dword ptr [rsp + 0x88], esi", "calc_level_for_xp", None),
    ("ml_fallback", 0x144e0b6aa, "bb14000000", "mov ebx, 0x14", "max_player_level", None),
    ("ml_over", 0x144e0b6d4, "8b8080010000", "mov eax, dword ptr [rax + 0x180]", "max_player_level", None),
    ("ml_cmp1", 0x144e0b6da, "3bc6", "cmp eax, esi", "max_player_level", None),
    ("ml_cmpmin", 0x144e0b6de, "3bd8", "cmp ebx, eax", "max_player_level", None),
    ("ml_cmovl", 0x144e0b6e0, "0f4cc3", "cmovl eax, ebx", "max_player_level", None),
    ("lv_null", 0x144e0b13f, "4885ff", "test rdi, rdi", "get_level_row", None),
    ("lv_zero", 0x144e0b13d, "33c0", "xor eax, eax", "get_level_row", None),
]
EXTRA_ANCHORS = [
    ("rc_null_fallback", 0x144e111cc, "8b44246c",
     "mov eax, dword ptr [rsp + 0x6c]", "reset_core", None),
]
ALL_ANCHORS = ANCHORS + EXTRA_ANCHORS


# ---------------------------------------------------------------------------
# PE mapping (stdlib only)
# ---------------------------------------------------------------------------

def parse_pe(data: bytes):
    if len(data) < 0x40 or data[:2] != b"MZ":
        raise ValueError("not a PE file (missing MZ)")
    pe_off = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe_off:pe_off + 4] != b"PE\0\0":
        raise ValueError("not a PE file (missing PE signature)")
    machine, nsec = struct.unpack_from("<HH", data, pe_off + 4)
    opt_size = struct.unpack_from("<H", data, pe_off + 20)[0]
    opt_off = pe_off + 24
    magic = struct.unpack_from("<H", data, opt_off)[0]
    if magic != 0x20B:
        raise ValueError("expected PE32+ (0x20b), got 0x%x" % magic)
    image_base = struct.unpack_from("<Q", data, opt_off + 24)[0]
    sec_off = opt_off + opt_size
    sections = []
    for i in range(nsec):
        o = sec_off + i * 40
        name = data[o:o + 8].rstrip(b"\0").decode("latin1")
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, o + 8)
        sections.append((name, vaddr, vsize, rawptr, rawsize))
    return {"machine": machine, "image_base": image_base, "sections": sections}


def va_to_offset(va: int, pe: dict, n: int) -> int:
    rva = va - pe["image_base"]
    for _name, vaddr, vsize, rawptr, rawsize in pe["sections"]:
        span = max(vsize, rawsize)
        if vaddr <= rva < vaddr + span:
            off = rawptr + (rva - vaddr)
            if off + n <= rawptr + rawsize and off + n <= rawsize + rawptr:
                return off
    raise KeyError("VA 0x%x not mapped in any PE section" % va)


def read_va(data: bytes, pe: dict, va: int, n: int) -> bytes:
    off = va_to_offset(va, pe, n)
    return data[off:off + n]


def rel32_target(va: int, raw: bytes):
    if len(raw) != 5 or raw[0] != 0xE8:
        return None
    rel = struct.unpack_from("<i", raw, 1)[0]
    return (va + 5 + rel) & 0xFFFFFFFFFFFFFFFF


# ---------------------------------------------------------------------------
# Recovered offline model (matches the anchored instruction sequences)
# ---------------------------------------------------------------------------

def _clamp_floor_i32(x: float) -> int:
    if math.isnan(x):
        return 0
    if x <= 0.0:
        return 0
    if x >= 2147483647.0:
        return 2147483647
    return int(math.floor(x))


def _f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", x))[0]


def _f32_finite_nonneg_or_one(x: float) -> float:
    v = _f32(x)
    if not math.isfinite(v) or v < 0.0:
        return 1.0
    return v


def model_effective_total_xp(total_xp: int, difficulty: int,
                             hard_multiplier: float = 1.0) -> int:
    """GetEffectiveTotalXP 0x144e0ad70 -> core 0x144e07f00.

    m = (difficulty == 1) ? rule+0x84 : CDO default (1.0); f32-finite/nonneg
    guard; raw = max(0, total_xp); floor(clamp(raw * m, 0, INT_MAX)).
    """
    m = hard_multiplier if difficulty == 1 else 1.0
    m = _f32_finite_nonneg_or_one(m)
    raw = total_xp if total_xp >= 0 else 0
    return _clamp_floor_i32(float(raw) * m)


def model_get_level_row(rows: dict, level: int):
    row = rows.get(str(level))
    return row if isinstance(row, dict) else None


def model_max_player_level(rows: dict, rule_override: int | None = None) -> int:
    """GetMaxPlayerLevel 0x144e0b670: row count (fallback 15 -> data 20),
    clamped >= 1, then optional rule+0x180 override clamped to >= 1."""
    mx = max(1, len(rows))
    if rule_override is not None and rule_override >= 1:
        mx = min(mx, rule_override)
    return mx


def model_calc_level_for_xp(xp: int, difficulty: int, rows: dict,
                            rule_override: int | None = None) -> int:
    """CalcLevelForXP 0x144e07fb0: null table -> 1; accumulate
    (Hard ? XPToThisLevelHard if >=0 : XPToThisLevel); xp < acc -> max(1,i-1);
    else max_level."""
    if not rows:
        return 1
    mx = model_max_player_level(rows, rule_override)
    acc = 0
    for i in range(1, mx + 1):
        row = model_get_level_row(rows, i)
        if row is None:
            break
        inc = row["XPToThisLevel"]
        if difficulty == 1 and row["XPToThisLevelHard"] >= 0:
            inc = row["XPToThisLevelHard"]
        acc += inc
        if xp < acc:
            return max(1, i - 1)
    return mx


def model_effective_difficulty(diff_byte: int, game_level_count: int,
                               current_game_level: int, demo: bool = False) -> int:
    """GetDifficulty 0x144e0aad0 (and reset-core inline copy @0x144e11168)."""
    if demo:
        return 0
    if game_level_count > 1 and current_game_level == game_level_count:
        return 1
    return diff_byte & 0xFF


def model_reset_lp(saved_level: int, saved_xp: int, saved_diff: int,
                   game_level_count: int, current_game_level: int,
                   hard_multiplier: float = 1.0, demo: bool = False,
                   table_present: bool = True, rule_override: int | None = None):
    rows = DT_ROWS if table_present else {}
    difficulty = model_effective_difficulty(saved_diff, game_level_count,
                                           current_game_level, demo)
    xp = max(0, saved_xp)
    eff = model_effective_total_xp(xp, difficulty, hard_multiplier)
    max_level = model_max_player_level(rows, rule_override) if rows else 15
    if table_present:
        candidate = model_calc_level_for_xp(eff, difficulty, rows, rule_override)
    else:
        candidate = saved_level
    level = max(1, min(candidate, max_level))
    row = model_get_level_row(rows, level)
    lp = row["LP"] if row is not None else None
    return {"difficulty": difficulty, "effective_xp": eff, "level": level,
            "lp": lp, "max_lp": lp}


DT_ROWS: dict = {}

# expected: (saved_level, saved_xp, saved_diff, count, current_gl, mult, demo,
#            table_present, rule_override) -> (difficulty, eff, level, lp)
MODEL_VECTORS = [
    # (label, inputs, expected)
    ("fresh_reset_lp0", (1, 0, 0, 5, 1, 1.0, False, True, None), (0, 0, 1, 0)),
    ("normal_xp30_level2_lp0", (1, 30, 0, 5, 1, 1.0, False, True, None), (0, 30, 2, 0)),
    ("normal_xp59_still_level2_lp0", (1, 59, 0, 5, 1, 1.0, False, True, None), (0, 59, 2, 0)),
    ("normal_xp63_level3_lp1", (1, 63, 0, 5, 1, 1.0, False, True, None), (0, 63, 3, 1)),
    ("normal_xp100_level4_lp1", (1, 100, 0, 5, 1, 1.0, False, True, None), (0, 100, 4, 1)),
    ("normal_xp141_level5_lp1", (1, 141, 0, 5, 1, 1.0, False, True, None), (0, 141, 5, 1)),
    ("normal_xp186_level6_lp2", (1, 186, 0, 5, 1, 1.0, False, True, None), (0, 186, 6, 2)),
    ("normal_xp236_level7_lp2", (1, 236, 0, 5, 1, 1.0, False, True, None), (0, 236, 7, 2)),
    ("normal_xp290_level8_lp2", (1, 290, 0, 5, 1, 1.0, False, True, None), (0, 290, 8, 2)),
    ("normal_xp349_level9_lp2", (1, 349, 0, 5, 1, 1.0, False, True, None), (0, 349, 9, 2)),
    ("normal_xp413_level10_lp3", (1, 413, 0, 5, 1, 1.0, False, True, None), (0, 413, 10, 3)),
    ("normal_xp_huge_cap_level20_lp3", (1, 100000, 0, 5, 1, 1.0, False, True, None), (0, 100000, 20, 3)),
    ("negative_xp_clamped_0_lp0", (1, -5, 0, 5, 1, 1.0, False, True, None), (0, 0, 1, 0)),
    # final game level 5 forces Hard thresholds (+0x120 count == +0x19c)
    ("final_gl5_forces_hard_xp33_lp0", (1, 33, 0, 5, 5, 1.0, False, True, None), (1, 33, 2, 0)),
    ("final_gl5_forces_hard_xp71_lp1", (1, 71, 0, 5, 5, 1.0, False, True, None), (1, 71, 3, 1)),
    ("final_gl5_forces_hard_xp523_lp3", (1, 523, 0, 5, 5, 1.0, False, True, None), (1, 523, 10, 3)),
    ("gl4_no_override_uses_diff_byte", (1, 63, 0, 5, 4, 1.0, False, True, None), (0, 63, 3, 1)),
    ("hard_diff_byte1_effective", (1, 63, 1, 5, 1, 1.0, False, True, None), (1, 63, 2, 0)),
    # Hard multiplier rule+0x84 = 1.5: xp 100 -> floor(150) = 150 -> level 4
    ("hard_mult_1p5_xp100_eff150_level4", (1, 100, 1, 5, 1, 1.5, False, True, None), (1, 150, 4, 1)),
    ("hard_mult_1p5_ignored_when_normal", (1, 100, 0, 5, 1, 1.5, False, True, None), (0, 100, 4, 1)),
    ("demo_build_forces_difficulty0", (1, 100, 1, 5, 5, 1.5, True, True, None), (0, 100, 4, 1)),
    # null +0x2d8 table: candidate falls back to saved level; GetLevelRow is
    # skipped (ApplyLevelRow not called) -> LP stays untouched (no row LP).
    ("table_missing_keeps_saved_level_no_apply", (7, 63, 0, 5, 1, 1.0, False, False, None), (0, 63, 7, None)),
    ("rule_max_level_override_5", (1, 1000, 0, 5, 1, 1.0, False, True, 5), (0, 1000, 5, 1)),
]


def run_model_vectors():
    results = []
    problems = []
    for label, inputs, expected in MODEL_VECTORS:
        out = model_reset_lp(*inputs)
        got = (out["difficulty"], out["effective_xp"], out["level"], out["lp"])
        ok = got == expected
        results.append({"label": label, "inputs": list(inputs),
                        "expected": list(expected), "got": list(got), "ok": ok})
        if not ok:
            problems.append("%s: expected %r got %r" % (label, expected, got))
    return results, problems


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------

def check_dt(repo: Path, problems: list):
    path = repo / DT_REL
    if not path.exists():
        problems.append("missing %s" % DT_REL)
        return {"path": DT_REL, "present": False, "sha256_ok": False,
                "row_count": 0, "lp_bands_ok": False}
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    doc = json.loads(raw.decode("utf-8"))
    rows = doc.get("rows", {})
    DT_ROWS.clear()
    DT_ROWS.update(rows)
    sha_ok = sha == DT_SHA256
    count_ok = doc.get("rowCount") == DT_ROW_COUNT and len(rows) == DT_ROW_COUNT
    lp_rows = {i: rows.get(str(i), {}).get("LP") for i in range(1, DT_ROW_COUNT + 1)}
    lp_ok = lp_rows == DT_LP_BANDS
    spot = {
        "row2": {"XPToThisLevel": 30, "XPToThisLevelHard": 33, "LP": 0},
        "row20": {"XPToThisLevel": 125, "XPToThisLevelHard": 191, "LP": 3,
                  "AlcoholMax": 34},
    }
    spot_ok = True
    for key, fields in spot.items():
        row = rows.get(key.lstrip("row"), {})
        for f, v in fields.items():
            if row.get(f) != v:
                spot_ok = False
                problems.append("DT %s.%s expected %r got %r" % (key, f, v, row.get(f)))
    if not sha_ok:
        problems.append("DT_PlayerLevelStatus sha256 mismatch: %s" % sha)
    if not count_ok:
        problems.append("DT_PlayerLevelStatus rowCount mismatch")
    if not lp_ok:
        problems.append("DT_PlayerLevelStatus LP bands mismatch: %r" % (lp_rows,))
    return {"path": DT_REL, "present": True, "sha256": sha, "sha256_ok": sha_ok,
            "row_count": len(rows), "row_count_ok": count_ok,
            "lp_rows": lp_rows, "lp_bands_ok": lp_ok, "spot_fields_ok": spot_ok}


def check_host_source(repo: Path, problems: list):
    checks = []
    src = repo / "src" / "gameplay"
    session = src / "main_game_session.cpp"
    scoring = src / "scoring_recovered.cpp"
    initial_lp_hits = []
    for p in src.rglob("*"):
        if p.is_file() and p.suffix in (".cpp", ".h", ".hpp"):
            text = p.read_text(encoding="utf-8", errors="replace")
            code_lines = [line.split("//", 1)[0] for line in text.splitlines()]
            if any("initial_lp" in line for line in code_lines):
                initial_lp_hits.append(str(p.relative_to(repo)).replace("\\", "/"))
    checks.append({"check": "no_initial_lp_member_in_src_code", "ok": not initial_lp_hits,
                   "detail": initial_lp_hits})
    if initial_lp_hits:
        problems.append("initial_lp still present in: %r" % (initial_lp_hits,))
    if session.exists():
        s = session.read_text(encoding="utf-8", errors="replace")
        for needle in ("reset_recovered_progress_baseline", "effective_total_xp",
                       "calc_level_for_xp", "get_level_row"):
            ok = needle in s
            checks.append({"check": "main_game_session_has:" + needle, "ok": ok})
            if not ok:
                problems.append("main_game_session.cpp missing %s" % needle)
    else:
        problems.append("missing src/gameplay/main_game_session.cpp")
    if scoring.exists():
        s = scoring.read_text(encoding="utf-8", errors="replace")
        for needle in ("get_difficulty", "get_retry_open_level_options",
                       "apply_level_row", "add_battle_xp"):
            ok = needle in s
            checks.append({"check": "scoring_recovered_has:" + needle, "ok": ok})
            if not ok:
                problems.append("scoring_recovered.cpp missing %s" % needle)
    else:
        problems.append("missing src/gameplay/scoring_recovered.cpp")
    return checks


def check_exe(exe_path: Path, problems: list, use_capstone: bool = True):
    info = {"path": str(exe_path), "present": exe_path.exists()}
    if not exe_path.exists():
        problems.append("original exe not found at %s" % exe_path)
        info["error"] = "not found"
        return info
    data = exe_path.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    info.update({"size": len(data), "sha256": sha,
                 "size_ok": len(data) == EXE_SIZE,
                 "sha256_ok": sha == EXE_SHA256})
    if len(data) != EXE_SIZE:
        problems.append("exe size mismatch: %d != %d" % (len(data), EXE_SIZE))
    if sha != EXE_SHA256:
        problems.append("exe sha256 mismatch: %s" % sha)
    pe = parse_pe(data)
    info["image_base"] = "0x%x" % pe["image_base"]
    info["image_base_ok"] = pe["image_base"] == EXE_IMAGE_BASE
    if pe["image_base"] != EXE_IMAGE_BASE:
        problems.append("image base mismatch: 0x%x" % pe["image_base"])

    md = None
    capstone_version = None
    if use_capstone:
        try:
            import capstone  # type: ignore
            md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
            capstone_version = getattr(capstone, "__version__", "unknown")
        except Exception:
            md = None
    info["capstone_version"] = capstone_version
    info["capstone_used"] = md is not None

    groups = {}
    passed = 0
    failed = []
    call_passed = 0
    call_failed = []
    disasm_checked = 0
    disasm_failed = []
    anchor_rows = []
    for name, va, raw_hex, expected_dis, group, call_target in ALL_ANCHORS:
        want = bytes.fromhex(raw_hex)
        g = groups.setdefault(group, {"total": 0, "passed": 0})
        g["total"] += 1
        row = {"name": name, "va": "0x%x" % va, "group": group,
               "expected_bytes": raw_hex}
        try:
            got = read_va(data, pe, va, len(want))
        except KeyError as exc:
            got = b""
            row["error"] = str(exc)
        row["actual_bytes"] = got.hex()
        bytes_ok = got == want
        row["bytes_ok"] = bytes_ok
        if bytes_ok:
            passed += 1
            g["passed"] += 1
        else:
            failed.append(row)
            problems.append("anchor bytes %s @0x%x: expected %s got %s"
                            % (name, va, raw_hex, got.hex()))
        # rel32 call target
        if call_target is not None:
            tgt = rel32_target(va, got) if got else None
            row["call_target"] = "0x%x" % tgt if tgt is not None else None
            row["expected_call_target"] = "0x%x" % call_target
            ok = tgt == call_target
            row["call_target_ok"] = ok
            if ok:
                call_passed += 1
            else:
                call_failed.append({"name": name, "expected": "0x%x" % call_target,
                                    "got": row["call_target"]})
                problems.append("call target %s @0x%x: expected 0x%x got %s"
                                % (name, va, call_target, row["call_target"]))
        # optional capstone instruction text
        if md is not None and got:
            try:
                insns = list(md.disasm(got, va, count=1))
                if not insns:
                    raise ValueError("no instruction")
                text = " ".join((insns[0].mnemonic + " " + insns[0].op_str).split())
                # capstone prints ret with empty op_str -> "ret"
                row["disasm"] = text
                row["expected_disasm"] = expected_dis
                disasm_checked += 1
                if text != expected_dis.strip():
                    disasm_failed.append({"name": name, "expected": expected_dis,
                                          "got": text})
                    problems.append("disasm %s @0x%x: expected %r got %r"
                                    % (name, va, expected_dis, text))
            except Exception as exc:
                problems.append("capstone failed on %s @0x%x: %s" % (name, va, exc))
        anchor_rows.append(row)

    # demo flag function bytes (xor al, al; ret)
    demo_raw = read_va(data, pe, DEMO_FLAG_VA, 3).hex()
    demo_ok = demo_raw == DEMO_FLAG_BYTES
    if not demo_ok:
        problems.append("demo flag @0x%x: expected %s got %s"
                        % (DEMO_FLAG_VA, DEMO_FLAG_BYTES, demo_raw))
    info.update({
        "anchors_total": len(ALL_ANCHORS),
        "anchors_passed": passed,
        "anchors_failed": failed,
        "groups": groups,
        "call_targets_checked": sum(1 for a in ALL_ANCHORS if a[5] is not None),
        "call_targets_passed": call_passed,
        "call_targets_failed": call_failed,
        "disasm_checked": disasm_checked,
        "disasm_failed": disasm_failed,
        "demo_flag": {"va": "0x%x" % DEMO_FLAG_VA, "bytes": demo_raw,
                      "expected_bytes": DEMO_FLAG_BYTES, "ok": demo_ok,
                      "semantics": "xor al, al; ret -> Shipping build is not demo"},
        "anchor_rows": anchor_rows,
    })
    return info


def build_text(result: dict) -> str:
    lines = []
    lines.append("fix12 agent-1 LP/reset original-exe anchor probe")
    lines.append("schema: %s" % result["schema"])
    lines.append("verdict: %s" % result["verdict"])
    lines.append("")
    exe = result["exe"]
    if "anchors_total" in exe:
        lines.append("exe: size=%d (%s) sha256=%s (%s) image_base=%s (%s)"
                     % (exe["size"], "OK" if exe.get("size_ok") else "MISMATCH",
                        exe["sha256"], "OK" if exe.get("sha256_ok") else "MISMATCH",
                        exe["image_base"], "OK" if exe.get("image_base_ok") else "MISMATCH"))
        lines.append("anchors: %d/%d bytes; call targets %d/%d; capstone=%s disasm %d checked/%d failed"
                     % (exe["anchors_passed"], exe["anchors_total"],
                        exe["call_targets_passed"], exe["call_targets_checked"],
                        exe.get("capstone_version") or "not-installed",
                        exe["disasm_checked"], len(exe["disasm_failed"])))
        for grp in sorted(exe["groups"]):
            g = exe["groups"][grp]
            lines.append("  group %-28s %d/%d" % (grp, g["passed"], g["total"]))
        lines.append("  demo flag @%s bytes=%s (%s)"
                     % (exe["demo_flag"]["va"], exe["demo_flag"]["bytes"],
                        "OK" if exe["demo_flag"]["ok"] else "MISMATCH"))
    else:
        lines.append("exe: SKIPPED (offline mode: %s)"
                     % exe.get("skipped", "not run"))
    dt = result["dt_player_level_status"]
    lines.append("")
    lines.append("DT_PlayerLevelStatus: sha256=%s (%s) rows=%d lp_bands=%s spot_fields=%s"
                 % (dt.get("sha256", "?"), "OK" if dt.get("sha256_ok") else "MISMATCH",
                    dt.get("row_count", 0), "OK" if dt.get("lp_bands_ok") else "MISMATCH",
                    "OK" if dt.get("spot_fields_ok") else "MISMATCH"))
    lines.append("  LP rows: %s" % json.dumps(dt.get("lp_rows", {}), sort_keys=True))
    vec = result["vectors"]
    lines.append("")
    lines.append("model vectors: %d/%d passed" % (vec["passed"], vec["count"]))
    for v in vec["rows"]:
        lines.append("  %-4s %-38s expected=%s got=%s"
                     % ("OK" if v["ok"] else "FAIL", v["label"],
                        v["expected"], v["got"]))
    lines.append("")
    lines.append("host source checks: %d/%d passed"
                 % (sum(1 for c in result["host_source_checks"] if c["ok"]),
                    len(result["host_source_checks"])))
    for c in result["host_source_checks"]:
        lines.append("  %-4s %s%s" % ("OK" if c["ok"] else "FAIL", c["check"],
                                      (" " + json.dumps(c["detail"])) if c.get("detail") else ""))
    lines.append("")
    lines.append("limitations:")
    for lim in result["limitations"]:
        lines.append("  - " + lim)
    if result["problems"]:
        lines.append("")
        lines.append("problems:")
        for p in result["problems"]:
            lines.append("  - " + p)
    return "\n".join(lines) + "\n"


def _display_path(path: Path, repo: Path) -> str:
    try:
        return str(path.resolve().relative_to(repo.resolve())).replace("\\", "/")
    except ValueError:
        return str(path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=".", help="repo root (default .)")
    ap.add_argument("--exe", default=str(Path(
        r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
        r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")))
    ap.add_argument("--out", default="reports/evidence/fix12/agent1/lp_reset_anchors_probe.json")
    ap.add_argument("--text-out", default="reports/evidence/fix12/agent1/lp_reset_anchors_probe.txt")
    ap.add_argument("--offline", action="store_true",
                    help="skip original-exe anchor checks (model + DT + host only)")
    ap.add_argument("--no-capstone", action="store_true")
    ap.add_argument("--stdout-only", action="store_true")
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve()
    problems: list = []

    dt_info = check_dt(repo, problems)
    host_checks = check_host_source(repo, problems)
    vectors, vec_problems = run_model_vectors()
    problems.extend(vec_problems)

    if args.offline:
        exe_info = {"path": str(args.exe), "present": Path(args.exe).exists(),
                    "skipped": "offline"}
    else:
        exe_info = check_exe(Path(args.exe), problems, use_capstone=not args.no_capstone)

    result = {
        "schema": SCHEMA,
        "verdict": "PASS" if not problems else "FAIL",
        "exe_pin": {"sha256": EXE_SHA256, "size": EXE_SIZE,
                    "image_base": "0x%x" % EXE_IMAGE_BASE},
        "exe": exe_info,
        "dt_player_level_status": dt_info,
        "vectors": {"count": len(vectors), "passed": sum(1 for v in vectors if v["ok"]),
                    "rows": vectors},
        "host_source_checks": host_checks,
        "limitations": [
            "Static byte/disasm/data verification only: does not execute the exe "
            "or observe live per-result option bytes at GetRetryOpenLevelOptions time (B_RETRY_OPTION_BYTES remains BLOCKED).",
            "Live original runtime and PS4 console capture are unavailable here (B_RUNTIME_CAPTURE BLOCKED).",
            "Rule CDO defaults and DT row fields are cross-checked from committed "
            "extracted JSON, not from a fresh cooked-pak dump.",
        ],
        "problems": problems,
    }
    text = build_text(result)

    if not args.stdout_only:
        out_path = Path(args.out)
        if not out_path.is_absolute():
            out_path = repo / out_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        text_path = Path(args.text_out)
        if not text_path.is_absolute():
            text_path = repo / text_path
        text_path.parent.mkdir(parents=True, exist_ok=True)
        result["outputs"] = {
            "json": _display_path(out_path, repo),
            "text": _display_path(text_path, repo),
        }
        out_path.write_text(json.dumps(result, indent=2, sort_keys=False) + "\n",
                            encoding="utf-8", newline="\n")
        text_path.write_text(text, encoding="utf-8", newline="\n")
        print(text)
        print("written: %s" % out_path)
        print("written: %s" % text_path)
    else:
        print(text)
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
