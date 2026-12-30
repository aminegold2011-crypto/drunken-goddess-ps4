#!/usr/bin/env python3
"""Independent native-exe probe for the p16 agent-10 B_LP_START slice (H5/U05).

Recovers the initial-LP assignment of ``StartNewGameWithDifficulty`` from the
original Windows UE 5.8 shipping executable and verifies every decisive
instruction byte (pure stdlib; no capstone/Unicorn required).

Recovered control flow (see evidence JSON for full pseudocode):

    UFunction exec 0x144d2a650 -> StartNewGameWithDifficulty impl 0x144e13350
      -> 0x144e106f0 reset/transition core
         fresh state: +0x1b0 == 0, +0x1b6 == 0, +0x1b4 == 0 -> reset path 0x144e10ca9
         -> XP(+0x250) = max(0, old XP) = 0
         -> effective difficulty (GetDifficulty 0x144e0aad0 semantics)
         -> CalcLevelForXP 0x144e07fb0(threshold 0, difficulty) = 1
         -> new level = max(1, min(GetMaxPlayerLevel 0x144e0b670() = 20, 1)) = 1
         -> GetLevelRow 0x144e0b130(1) -> row 1
         -> ApplyLevelRow 0x144e05e50: MaxLP(+0x248) = row.LP, LP(+0x244) = row.LP
      fresh constructor state (0x144d0f5c0 -> 0x144d11460):
         +0x244 LP = 0, +0x248 MaxLP = 0, +0x24c level = 1, +0x250 XP = 0,
         +0x254 difficulty = 0, +0x1b0..+0x1b7 = 0, +0x3f0 = 0, +0x418.. = 0
      => fresh new game: level 1, LP = 0, MaxLP = 0 (DT row 1 LP column = 0;
         no additive base constant exists in this path).

Usage:
  python tools/rev/p16_agent10_lp_start_probe.py [--exe PATH] [--quiet]
      [--write-evidence PATH] [--verify-evidence PATH]

Exit codes: 0 all checks pass; 1 check failure; 2 exe missing/parse error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_DT = REPO_ROOT / "analysis" / "gameplay" / "extracted" / "data" / "tables" / "DT_PlayerLevelStatus.json"
DEFAULT_EVIDENCE = REPO_ROOT / "analysis" / "gameplay" / "p16_agent10_lp_start_evidence.json"

EXPECTED_EXE_SIZE = 151393064
EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_IMAGE_BASE = 0x140000000
EXPECTED_DT_SHA256 = "f8f6cfe566181998aec867b567b68f6215801937254f43831a9ef7ce2b0a2ccf"

# First 16 bytes of each recovered function (verified against the original exe).
FUNCTION_FINGERPRINTS: Dict[str, Tuple[int, str]] = {
    "StartNewGameWithDifficulty_exec": (0x144D2A650, "48895c24084889742418574883ec2049"),
    "StartNewGameWithDifficulty_impl": (0x144E13350, "48895c2418564883ec2080b918040000"),
    "PlayerProgressSubsystem_ctor_thunk": (0x144D0F5C0, "488b014885c0740b488bd1488bc8e98d"),
    "PlayerProgressSubsystem_ctor": (0x144D11460, "48895c2408574883ec20488bd9e8fefa"),
    "PlayerProgressSubsystem_register": (0x144CFBA40, "4c8bdc4883ec7884c90f85a700000048"),
    "ResetOrTransitionCore": (0x144E106F0, "40555657488d6c24d04881ec30010000"),
    "GetEffectiveTotalXP_thunk": (0x144E0AD70, "40534883ec20488bd9e8025967ff84c0"),
    "GetEffectiveTotalXP_impl": (0x144E07F00, "48895c24084889742410574883ec300f"),
    "CalcLevelForXP": (0x144E07FB0, "8954241053415541574883ec604883b9"),
    "GetMaxPlayerLevel": (0x144E0B670, "48895c24104889742418574883ec3033"),
    "GetLevelRow": (0x144E0B130, "40574883ec40488bb9d802000033c048"),
    "ApplyLevelRow": (0x144E05E50, "48895c24104889742418574883ec2048"),
    "GetDefaultDifficultyModifiers": (0x144DE61C0, "4883ec288b0d26d1d80365488b042558"),
    "NotifyHelper_0x144e124c0": (0x144E124C0, "4885c90f848c000000574883ec20488b"),
    "DeleteOldSave_0x144e11540": (0x144E11540, "48895c240848897c241055488bec4883"),
    "Precheck_0x144e0e300": (0x144E0E300, "48895c2408574883ec20488bd9e86e23"),
    "GetOwner_0x142f057b0": (0x142F057B0, "40534883ec20488b59204885db742b33"),
}

# Exact instruction bytes at decisive sites. ``rel`` anchors are E8/E9/LEA RIP
# relative instructions whose decoded target is verified as well.
INSTRUCTION_ANCHORS: List[Dict[str, Any]] = [
    # UFunction exec thunk -> impl
    {"name": "exec_reads_single_byte_param", "va": 0x144D2A6AE, "bytes": "0fb6542438"},
    {"name": "exec_calls_impl", "va": 0x144D2A6C3, "bytes": "e8888c0e00", "rel_target": 0x144E13350},
    {"name": "exec_writes_result_byte", "va": 0x144D2A6D2, "bytes": "8807"},
    # Registration supplies constructor thunk 0x144d0f5c0 (stored at [r11-0x30])
    {"name": "register_lea_ctor_thunk", "va": 0x144CFBAAF, "bytes": "488d050a3b0100", "rel_target": 0x144D0F5C0},
    {"name": "register_flags_10000000", "va": 0x144CFBACD, "bytes": "c744243000000010"},
    {"name": "ctor_thunk_jmp_ctor", "va": 0x144D0F5CE, "bytes": "e98d1e0000", "rel_target": 0x144D11460},
    # Constructor defaults (0x144d11460; rdi = 0)
    {"name": "ctor_zeros_1b0_qword_including_1b4", "va": 0x144D1160C, "bytes": "4889bbb0010000"},
    {"name": "ctor_zeros_244_qword_LP_and_MaxLP", "va": 0x144D11683, "bytes": "4889bb44020000"},
    {"name": "ctor_sets_24c_qword_level1_xp0", "va": 0x144D1168A, "bytes": "48c7834c02000001000000"},
    {"name": "ctor_zeros_254_difficulty", "va": 0x144D11695, "bytes": "4088bb54020000"},
    {"name": "ctor_zeros_2d0_rule", "va": 0x144D1172B, "bytes": "4889bbd0020000"},
    {"name": "ctor_zeros_2d8_datatable", "va": 0x144D11732, "bytes": "4889bbd8020000"},
    {"name": "ctor_zeros_3d8_save", "va": 0x144D1180D, "bytes": "4889bbd8030000"},
    {"name": "ctor_zeros_3f0_mode", "va": 0x144D11822, "bytes": "4088bbf0030000"},
    {"name": "ctor_zeros_418_419_41a_41b_dword", "va": 0x144D11841, "bytes": "89bb18040000"},
    {"name": "ctor_zeros_41c", "va": 0x144D11847, "bytes": "4088bb1c040000"},
    # StartNewGameWithDifficulty impl 0x144e13350
    {"name": "impl_guard_418", "va": 0x144E1335A, "bytes": "80b91804000000"},
    {"name": "impl_guard_419", "va": 0x144E1336D, "bytes": "80b91904000000"},
    {"name": "impl_mode_check_3f0_eq_1", "va": 0x144E1337A, "bytes": "80b9f003000001"},
    {"name": "impl_saves_old_difficulty", "va": 0x144E13398, "bytes": "0fb6bb54020000"},
    {"name": "impl_calls_precheck_when_3f0", "va": 0x144E13383, "bytes": "e878afffff", "rel_target": 0x144E0E300},
    {"name": "impl_stores_difficulty", "va": 0x144E133B8, "bytes": "888b54020000"},
    {"name": "impl_calls_transition_core", "va": 0x144E133C1, "bytes": "e82ad3ffff", "rel_target": 0x144E106F0},
    {"name": "impl_restores_difficulty_on_false", "va": 0x144E133CF, "bytes": "4088bb54020000"},
    {"name": "impl_calls_get_owner", "va": 0x144E133E9, "bytes": "e8c2230ffe", "rel_target": 0x142F057B0},
    {"name": "impl_calls_notify_no_lp", "va": 0x144E133F1, "bytes": "e8caf0ffff", "rel_target": 0x144E124C0},
    # Reset path of 0x144e106f0 (C7 = reset branch reached for fresh state)
    {"name": "reset_call_delete_old_save", "va": 0x144E11135, "bytes": "e806040000", "rel_target": 0x144E11540},
    {"name": "reset_restores_difficulty", "va": 0x144E11142, "bytes": "888754020000"},
    {"name": "reset_stores_xp_nonnegative", "va": 0x144E11151, "bytes": "898750020000"},
    {"name": "reset_calls_max_level", "va": 0x144E11157, "bytes": "e814a5ffff", "rel_target": 0x144E0B670},
    {"name": "reset_checks_datatable_null", "va": 0x144E1115F, "bytes": "4839b7d8020000"},
    {"name": "reset_calls_effective_xp_thunk", "va": 0x144E111B5, "bytes": "e8b69bffff", "rel_target": 0x144E0AD70},
    {"name": "reset_calls_calc_level", "va": 0x144E111C5, "bytes": "e8e66dffff", "rel_target": 0x144E07FB0},
    {"name": "reset_calls_get_level_row", "va": 0x144E111EF, "bytes": "e83c9fffff", "rel_target": 0x144E0B130},
    {"name": "reset_calls_apply_level_row", "va": 0x144E111FF, "bytes": "e84c4cffff", "rel_target": 0x144E05E50},
    {"name": "reset_stores_new_level_24c", "va": 0x144E111E9, "bytes": "89874c020000"},
    # GetEffectiveTotalXP wrapper/impl
    {"name": "threshold_wrapper_jmp_impl", "va": 0x144E0ADCA, "bytes": "e931d1ffff", "rel_target": 0x144E07F00},
    {"name": "threshold_loads_xp_250", "va": 0x144E07F44, "bytes": "8b9f50020000"},
    {"name": "threshold_loads_multiplier_rule44", "va": 0x144E07F4C, "bytes": "f30f107044"},
    {"name": "threshold_fallback_movss_one", "va": 0x144E07F69, "bytes": "f30f1035c7e3b101"},
    {"name": "threshold_round_floor", "va": 0x144E07F91, "bytes": "660f3a09da01"},
    {"name": "threshold_minsd_intmax", "va": 0x144E07F97, "bytes": "f20f5d1df121b501", "rel_target": 0x14695A190},
    {"name": "threshold_maxsd_zero", "va": 0x144E07F9F, "bytes": "f20f5fd8"},
    {"name": "threshold_cvttsd2si", "va": 0x144E07FA3, "bytes": "f20f2cc3"},
    # CalcLevelForXP 0x144e07fb0
    {"name": "calclevel_null_table_returns_1", "va": 0x144E07FBD, "bytes": "4883b9d802000000"},
    {"name": "calclevel_null_table_mov_eax_1", "va": 0x144E07FCE, "bytes": "b801000000"},
    {"name": "calclevel_cmp_difficulty_eq_1", "va": 0x144E080B4, "bytes": "453ae5"},
    {"name": "calclevel_uses_hard_column_0c", "va": 0x144E080B9, "bytes": "8b430c"},
    {"name": "calclevel_uses_normal_column_08", "va": 0x144E080C0, "bytes": "8b4308"},
    {"name": "calclevel_compares_threshold_sum", "va": 0x144E080C5, "bytes": "39b42488000000"},
    {"name": "calclevel_returns_level_minus_1", "va": 0x144E080DC, "bytes": "8d47ff"},
    {"name": "calclevel_clamps_min_1", "va": 0x144E080E2, "bytes": "410f4cc5"},
    # GetMaxPlayerLevel 0x144e0b670
    {"name": "maxlevel_rowcount_from_table", "va": 0x144E0B6A3, "bytes": "8b5808"},
    {"name": "maxlevel_default_20", "va": 0x144E0B6AA, "bytes": "bb14000000"},
    # ApplyLevelRow 0x144e05e50: row+0x1c copied raw to +0x248 and +0x244
    {"name": "apply_reads_row_LP", "va": 0x144E05EFC, "bytes": "8b471c"},
    {"name": "apply_sets_MaxLP_248", "va": 0x144E05F04, "bytes": "898348020000"},
    {"name": "apply_reads_row_LP_again", "va": 0x144E05F0A, "bytes": "8b471c"},
    {"name": "apply_sets_LP_244", "va": 0x144E05F0D, "bytes": "898344020000"},
]

# Constructor writes decoded into default state (fresh object before Initialize).
CTOR_FIELD_DEFAULTS: List[Dict[str, Any]] = [
    {"field": "pending_flag_byte", "offset": "0x1b4", "value": 0, "source_va": "0x144d1160c",
     "source": "mov qword ptr [rbx+0x1b0], rdi (oversized 8-byte store; +0x1b0..+0x1b7 = 0)"},
    {"field": "lp", "offset": "0x244", "value": 0, "source_va": "0x144d11683",
     "source": "mov qword ptr [rbx+0x244], rdi (+0x244 LP and +0x248 MaxLP = 0)"},
    {"field": "max_lp", "offset": "0x248", "value": 0, "source_va": "0x144d11683",
     "source": "mov qword ptr [rbx+0x244], rdi"},
    {"field": "level", "offset": "0x24c", "value": 1, "source_va": "0x144d1168a",
     "source": "mov qword ptr [rbx+0x24c], 1 (+0x24c level = 1, +0x250 XP = 0)"},
    {"field": "xp", "offset": "0x250", "value": 0, "source_va": "0x144d1168a",
     "source": "mov qword ptr [rbx+0x24c], 1"},
    {"field": "difficulty", "offset": "0x254", "value": 0, "source_va": "0x144d11695",
     "source": "mov byte ptr [rbx+0x254], dil (dil = 0)"},
    {"field": "max_player_level_rule", "offset": "0x2d0", "value": 0, "source_va": "0x144d1172b",
     "source": "mov qword ptr [rbx+0x2d0], rdi"},
    {"field": "player_level_datatable", "offset": "0x2d8", "value": 0, "source_va": "0x144d11732",
     "source": "mov qword ptr [rbx+0x2d8], rdi"},
    {"field": "current_save_object", "offset": "0x3d8", "value": 0, "source_va": "0x144d1180d",
     "source": "mov qword ptr [rbx+0x3d8], rdi"},
    {"field": "alt_mode_flag", "offset": "0x3f0", "value": 0, "source_va": "0x144d11822",
     "source": "mov byte ptr [rbx+0x3f0], dil"},
    {"field": "blocking_flags", "offset": "0x418", "value": 0, "source_va": "0x144d11841",
     "source": "mov dword ptr [rbx+0x418], edi (bytes +0x418,+0x419,+0x41a,+0x41b = 0)"},
    {"field": "alt_mode_flag_41c", "offset": "0x41c", "value": 0, "source_va": "0x144d11847",
     "source": "mov byte ptr [rbx+0x41c], dil"},
]

# Other constructor defaults relevant to level/LP (not individually anchored,
# read from the same constructor dump; kept in evidence for completeness).
CTOR_OTHER_DEFAULTS: Dict[str, Any] = {
    "0x19c": 1, "0x238": 100, "0x23c": 10, "0x240": 0, "0x260": 0, "0x264": 3,
    "0x268": 7, "0x26c": 1, "0x21c_notes": "vtable 0x14790b3c0; UObject base ctor 0x142ef0f70",
}

PSEUDOCODE: Dict[str, Any] = {
    "StartNewGameWithDifficulty_exec_0x144d2a650": [
        "bool exec(rcx=UFunction, rdx=FFrame, r8=RESULT_DECL):",
        "  byte difficulty = read_single_byte_param(rdx)  // 0x144d2a6ae..",
        "  al = StartNewGameWithDifficulty_impl(this=rcx[?], difficulty)  // call 0x144e13350 @0x144d2a6c3",
        "  *r8 = al; return",
    ],
    "StartNewGameWithDifficulty_impl_0x144e13350": [
        "bool impl(this, dl=difficulty):",
        "  if byte[+0x418] != 0 or byte[+0x419] != 0: return false",
        "  if byte[+0x3f0] == 1:",
        "      if !Precheck_0x144e0e300(this): return false",
        "  old_diff = byte[+0x254]",
        "  dword[+0x1b0] = 0",
        "  byte[+0x1d4] = 0",
        "  if ShippingDemoFlag_0x144480680() != 0: difficulty = 0   // always 0 in shipping",
        "  byte[+0x254] = difficulty",
        "  ok = ResetOrTransitionCore_0x144e106f0(this)",
        "  if !ok: byte[+0x254] = old_diff; return false",
        "  // success: notify only (no LP write)",
        "  owner = GetOwner_0x142f057b0(this)",
        "  NotifyHelper_0x144e124c0(owner)",
        "  return true",
    ],
    "PlayerProgressSubsystem_ctor_0x144d0f5c0_to_0x144d11460": [
        "thunk(rcx=&FObjectInitializer): obj = [rcx]; if obj: jmp ctor(obj, rcx)",
        "ctor(rcx=obj, rdx=initializer):",
        "  UObjectBaseCtor_0x142ef0f70(obj)",
        "  vtable[obj] = 0x14790b3c0",
        "  dword[+0x19c]=1; dword[+0x238]=100; qword[+0x23c]=10",
        "  qword[+0x244]=0  => LP(+0x244)=0, MaxLP(+0x248)=0",
        "  qword[+0x24c]=1  => Level(+0x24c)=1, XP(+0x250)=0",
        "  byte[+0x254]=0   => difficulty=0",
        "  dword[+0x264]=3; dword[+0x268]=7  // match DT row 1 SoulCapacity/SoulVariety",
        "  qword[+0x1b0]=0  => byte[+0x1b4] pending-reset flag = 0",
        "  +0x2d0=0; +0x2d8=0; +0x3d8=0; byte[+0x3f0]=0",
        "  dword[+0x418]=0 => bytes +0x418..+0x41b = 0; byte[+0x41c]=0",
    ],
    "ResetOrTransitionCore_0x144e106f0_relevant_path": [
        "bool core(this):",
        "  if ShippingDemoFlag()!=0 and byte[+0x3f0]==1: return AltFlow_0x144e0e970(this)",
        "  if byte[+0x418]!=0 or byte[+0x419]!=0: return false",
        "  if dword[+0x1b0] != 0: ... return true   // legacy clear path, not fresh",
        "  if byte[+0x1b6]!=0 and qword[+0x1c8]!=0: ... return true  // pending apply, not fresh",
        "  byte[+0x1d4]=0; byte[+0x1b7]=0",
        "  if byte[+0x1b4] != 0: ... return true   // pending save/load path, not fresh",
        "  // ---- reset path @0x144e10ca9 ----",
        "  qword[+0x1c8]=0; qword[+0x1c0]=0",
        "  saved = {level=[+0x24c], xp=[+0x250], diff=byte[+0x254], v238=[+0x238], v260=[+0x260]}",
        "  word[+0x1b5]=0; copy legacy flags from old save [+0x3d8] if nonnull",
        "  DeleteOldSave_0x144e11540(this)",
        "  @0x144e1113a: byte[+0x254] = saved.diff",
        "  dword[+0x250] = max(0, saved.xp)          // 0 for fresh state",
        "  r15d = GetMaxPlayerLevel_0x144e0b670(this)  // 20 (table row count, or 20 if null)",
        "  if qword[+0x2d8] != 0:",
        "      threshold = GetEffectiveTotalXP_thunk_0x144e0ad70(this) // impl 0x144e07f00; with xp=0 => 0",
        "      eff_diff  = effective_difficulty(this)                  // 0 if demo; 1 on max-level hard override; else byte[+0x254]",
        "      candidate = CalcLevelForXP_0x144e07fb0(this, threshold, eff_diff)",
        "      // sums row.XPToThisLevelHard if eff_diff==1 else row.XPToThisLevel;",
        "      // returns max(1, i-1) at first level i whose cumulative sum > threshold; else max_level",
        "      // threshold 0 => row1 cumulative 0 not > 0, row2 cumulative 30/33 > 0 => returns 1",
        "  else:",
        "      candidate = saved.level   // DataTable null fallback; fresh saved.level = 1",
        "  level = max(1, min(r15d, candidate))",
        "  dword[+0x24c] = level",
        "  row = GetLevelRow_0x144e0b130(this, level)   // null if +0x2d8 == 0 or out of range",
        "  if row != null: ApplyLevelRow_0x144e05e50(this, row)",
        "  ... allocate new save object, copy subsystem state into it, return true",
    ],
    "ApplyLevelRow_0x144e05e50_LP": [
        "void apply(this, rdx=row):",
        "  // row layout: +0x08 XPToThisLevel, +0x0c XPToThisLevelHard, +0x10 AlcoholMax,",
        "  //              +0x14 TrickCount, +0x18 HandLimit, +0x1c LP, +0x20 SoulCapacity, +0x24 SoulVariety",
        "  eax = dword[row+0x1c]",
        "  dword[this+0x248] = eax   // MaxLP = row.LP (raw, no base)",
        "  eax = dword[row+0x1c]",
        "  dword[this+0x244] = eax   // LP = row.LP (raw, no base)",
        "  // fixed -> LP == MaxLP on reset/new-game/load baseline",
    ],
    "CalcLevelForXP_0x144e07fb0": [
        "int calc(this, edx=threshold, r8b=difficulty):",
        "  if qword[+0x2d8] == 0: return 1",
        "  max_level = GetMaxPlayerLevel_0x144e0b670(this)",
        "  hard = (ShippingDemoFlag()==0 and difficulty == 1)",
        "  total = 0",
        "  for i = 1 .. max_level:",
        "      row = GetLevelRow(this, i); if row == null: return max_level",
        "      xp_add = hard ? (row+0x0c >= 0 ? row+0x0c : row+0x08) : row+0x08",
        "      total += xp_add",
        "      if threshold < total: return max(1, i - 1)",
        "  return max_level",
    ],
    "GetEffectiveTotalXP_thunk_0x144e0ad70_to_impl_0x144e07f00": [
        "thunk(this):",
        "  if ShippingDemoFlag() != 0: dl = 0",
        "  elif [+0x2d0] != 0 and dword[rule+0x120] > 1 and dword[+0x19c] == dword[rule+0x120]: dl = 1",
        "  else: dl = byte[+0x254]",
        "  return impl(this, dl)",
        "impl(this, dl):",
        "  if dl == 1 and qword[+0x2d0] != 0: rule = [+0x2d0] + 0x40 else rule = GetDefaultDifficultyModifiers_0x144de61c0()",
        "  xp = max(0, dword[+0x250]); mult = float[rule+0x44]; if invalid/negative mult: mult = 1.0f",
        "  return clamp(floor(double(xp) * double(mult)), 0.0, 2147483647.0)",
    ],
}

LIMITATIONS: List[str] = [
    "Static exe recovery only; no live runtime capture in this helper slice. "
    "B_RUNTIME_CAPTURE remains open for a fresh-save live confirmation.",
    "Fresh defaults are proven for the freshly constructed subsystem object. If the game's "
    "Initialize/PostInit flow sets [+0x2d0]/[+0x2d8] before StartNewGameWithDifficulty, the "
    "reset path still deterministically yields level 1 / LP 0 / MaxLP 0 because old XP = 0; "
    "if it does not, the DataTable-null fallback uses saved level = constructor 1 and skips "
    "ApplyLevelRow, leaving constructor LP = MaxLP = 0.",
    "External gameplay code (outside the StartNewGameWithDifficulty call graph) could call "
    "SetLP_0x144e12ae0 after new-game creation; only LP writers in the subsystem code range "
    "are ApplyLevelRow (0x144e05f0d), ResetCore load override (0x144e11c35), SetLP (0x144e12b05) "
    "and an AddBattleXP preserve/clamp write (0x144e056a7). StartNewGameWithDifficulty does not call SetLP.",
    "GetMaxPlayerLevel rule+0x180 override and GetDifficulty hard override are modeled from "
    "disassembly; on a freshly constructed subsystem [+0x19c]=1 so the final-level hard override "
    "is inactive unless rule+0x120 == 1 (also excluded by > 1 check).",
]


class PEImage:
    """Minimal PE32+ mapper (pure stdlib)."""

    def __init__(self, data: bytes) -> None:
        self.data = data
        if data[:2] != b"MZ":
            raise ValueError("not a PE file (missing MZ)")
        pe = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe:pe + 4] != b"PE\x00\x00":
            raise ValueError("not a PE file (missing PE signature)")
        machine = struct.unpack_from("<H", data, pe + 4)[0]
        if machine != 0x8664:
            raise ValueError(f"unexpected machine 0x{machine:x}")
        num_sections = struct.unpack_from("<H", data, pe + 6)[0]
        opt_size = struct.unpack_from("<H", data, pe + 20)[0]
        opt = pe + 24
        magic = struct.unpack_from("<H", data, opt)[0]
        if magic != 0x20B:
            raise ValueError(f"unexpected optional header magic 0x{magic:x}")
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        self.sections: List[Tuple[str, int, int, int, int]] = []
        sec = opt + opt_size
        for i in range(num_sections):
            off = sec + i * 40
            name = data[off:off + 8].rstrip(b"\x00").decode("latin1")
            vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", data, off + 8)
            self.sections.append((name, vaddr, vsize, rptr, rsize))

    def va_to_offset(self, va: int) -> int:
        rva = va - self.image_base
        for _name, vaddr, vsize, rptr, rsize in self.sections:
            if vaddr <= rva < vaddr + max(vsize, rsize):
                delta = rva - vaddr
                if delta >= rsize:
                    raise ValueError(f"VA 0x{va:x} is in zero-fill region")
                return rptr + delta
        raise ValueError(f"VA 0x{va:x} not mapped in any section")

    def read(self, va: int, size: int) -> bytes:
        off = self.va_to_offset(va)
        return self.data[off:off + size]


def load_dt(path: Path) -> Tuple[Dict[str, Any], str]:
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    doc = json.loads(raw.decode("utf-8"))
    return doc, sha


def dt_rows_ordered(doc: Dict[str, Any]) -> Dict[str, Dict[str, int]]:
    rows = doc["rows"]
    if not isinstance(rows, dict):
        raise AssertionError("DT_PlayerLevelStatus rows must be an object keyed by level")
    out: Dict[str, Dict[str, int]] = {}
    for k in sorted(rows, key=lambda s: int(s)):
        out[str(int(k))] = {f: int(rows[k][f]) for f in rows[k]}
    return out


# ---------------------------------------------------------------------------
# Independent model derived from the disassembly (E = exe evidence above)
# ---------------------------------------------------------------------------

def get_max_player_level(row_count: int, rule_max_override: int = 0) -> int:
    """GetMaxPlayerLevel 0x144e0b670: max(1,row_count), optional cap rule+0x180 if >=1."""
    n = max(1, row_count)
    if rule_max_override >= 1:
        n = min(n, rule_max_override)
    return n


def get_effective_total_xp(xp: int, multiplier: float = 1.0, demo_flag: bool = False) -> int:
    """GetEffectiveTotalXP_impl 0x144e07f00 (roundpd imm8[1:0]=01 = round toward -inf / floor)."""
    if demo_flag:
        multiplier = 1.0  # demo flag forces Normal (default) rule; default rule+0x44 = 1.0f
    if not math.isfinite(multiplier) or multiplier < 0.0:
        multiplier = 1.0
    ebx = xp if xp >= 0 else 0
    product = float(ebx) * float(multiplier)
    if not math.isfinite(product):
        product = 0.0
    rounded = float(math.floor(product))  # ROUNDPD imm8=1 selects round toward -inf (floor)
    clamped = min(rounded, 2147483647.0)
    clamped = max(clamped, 0.0)
    return int(clamped)


def calc_level_for_xp(
    threshold: int,
    difficulty: int,
    rows: Optional[Dict[str, Dict[str, int]]],
    max_level: Optional[int] = None,
) -> int:
    """CalcLevelForXP 0x144e07fb0."""
    if rows is None:
        return 1
    if max_level is None:
        max_level = get_max_player_level(len(rows))
    hard = (difficulty & 0xFF) == 1
    total = 0
    for lvl in range(1, max_level + 1):
        row = rows.get(str(lvl))
        if row is None:
            return max_level
        if hard:
            add = row["XPToThisLevelHard"]
            if add < 0:
                add = row["XPToThisLevel"]
        else:
            add = row["XPToThisLevel"]
        total += add
        if threshold < total:
            return max(1, lvl - 1)
    return max_level


def fresh_new_game(
    difficulty: int,
    rows: Optional[Dict[str, Dict[str, int]]],
    *,
    demo_flag: bool = False,
    final_level_hard_override: bool = False,
    old_level: int = 1,
    old_xp: int = 0,
    rule_max_override: int = 0,
) -> Dict[str, int | bool]:
    """Model the fresh-subsystem StartNewGameWithDifficulty reset path."""
    # Constructor defaults (0x144d11460) relevant to the reset path.
    state = {"level": old_level, "xp": old_xp, "lp": 0, "max_lp": 0,
             "difficulty": 0, "pending_1b4": 0, "mode_3f0": 0}
    # StartNewGameWithDifficulty_impl 0x144e13350 entry stores difficulty.
    state["difficulty"] = difficulty & 0xFF
    # Reset path 0x144e10ca9 / 0x144e1113a.
    state["xp"] = max(0, state["xp"])
    eff_diff = 0 if demo_flag else (1 if final_level_hard_override else state["difficulty"])
    if rows is None:
        max_level = get_max_player_level(0, rule_max_override)  # null table default 20
        candidate = state["level"]
    else:
        max_level = get_max_player_level(len(rows), rule_max_override)
        multiplier = 1.0  # default difficulty rule multiplier (rule+0x44 == 1.0f for fresh/default rule)
        threshold = get_effective_total_xp(state["xp"], multiplier, demo_flag)
        candidate = calc_level_for_xp(threshold, eff_diff, rows, max_level)
    level = max(1, min(max_level, candidate))
    state["level"] = level
    if rows is not None:
        row = rows.get(str(level))
        if row is not None:
            state["max_lp"] = row["LP"]
            state["lp"] = row["LP"]
    return {
        "level": state["level"],
        "lp": state["lp"],
        "max_lp": state["max_lp"],
        "xp": state["xp"],
        "difficulty": state["difficulty"],
        "table_present": rows is not None,
    }


def derive_vectors(rows: Optional[Dict[str, Dict[str, int]]]) -> Dict[str, Any]:
    fresh_vectors = []
    for diff in (0, 1, 2, 255):
        r = fresh_new_game(diff, rows)
        fresh_vectors.append({"id": f"fresh_new_game_difficulty_{diff}", "difficulty": diff, **r})
    no_table_vectors = []
    for diff in (0, 1):
        r = fresh_new_game(diff, None)
        no_table_vectors.append({"id": f"fresh_new_game_no_table_difficulty_{diff}", "difficulty": diff, **r})
    reset_from_old = fresh_new_game(0, rows, old_level=5, old_xp=0)

    levels = [str(i) for i in range(1, 21)]
    lp_by_level = {lv: int((rows or {})[lv]["LP"]) for lv in levels} if rows else {}
    bands: Dict[str, List[int]] = {}
    for lv, lp in lp_by_level.items():
        bands.setdefault(str(lp), []).append(int(lv))

    normal_checks = [0, 29, 30, 62, 63, 100]
    hard_checks = [32, 33, 70, 71]
    calc_vectors = {
        "normal": [{"xp": x, "level": calc_level_for_xp(x, 0, rows)} for x in normal_checks],
        "hard": [{"xp": x, "level": calc_level_for_xp(x, 1, rows)} for x in hard_checks],
    }
    threshold_vectors = {
        "xp_0_normal_floor": get_effective_total_xp(0, 1.0),
        "xp_0_hard_mult_1_5_floor": get_effective_total_xp(0, 1.5),
        "adjacent_xp_29_mult_1_5_floor": get_effective_total_xp(29, 1.5),
        "adjacent_xp_31_mult_1_5_floor": get_effective_total_xp(31, 1.5),
    }
    return {
        "fresh_new_game": fresh_vectors,
        "fresh_new_game_no_table": no_table_vectors,
        "reset_from_old_level_5": {"id": "reset_from_old_level_5_xp0", **reset_from_old},
        "lp_by_level": lp_by_level,
        "lp_bands": {k: v for k, v in sorted(bands.items(), key=lambda kv: int(kv[0]))},
        "calc_level_for_xp_boundaries": calc_vectors,
        "fresh_thresholds": threshold_vectors,
    }


# ---------------------------------------------------------------------------
# Proposed p07 dossier/doc edits (owner applies; helper keeps new files only)
# ---------------------------------------------------------------------------

H5_MD_OLD_BLOCK = """### H5 — LP column interpretation (partial; blocker `B_LP_START`)

`ApplyLevelRow` `0x144e05e50` copies `row.LP` into both MaxLP (`+0x248`) and current LP
(`+0x244`); TrickCount clamped `[0,5]`; HandLimit `max(0, ...)`; AlcoholMax
`max(0, min(rule+0xf8 MaxAlcoholMax or INT_MAX, row.AlcoholMax))`; SoulCapacity/Variety
raw. Level-up carry adds only the max-LP gain (see H3). Real LP column: rows 1–2 = 0,
row 3 = 1, …, row 20 = 3.

Unresolved: `StartNewGameWithDifficulty` was not decompiled, so whether fresh-save LP
starts at 0 or a native base constant exists is not confirmed. Next probe: decompile
`StartNewGameWithDifficulty` and capture LP in a fresh live save.

Vectors: `H5_U05_001..005` (5)."""

H5_MD_NEW_BLOCK = """### H5 — LP column interpretation (static recovery complete; runtime capture pending `B_RUNTIME_CAPTURE`)

`ApplyLevelRow` `0x144e05e50` copies `row.LP` (`row+0x1c`) directly into both MaxLP
(`+0x248`) and current LP (`+0x244`); TrickCount clamped `[0,5]`; HandLimit
`max(0, ...)`; AlcoholMax `max(0, min(rule+0xf8 MaxAlcoholMax or INT_MAX,
row.AlcoholMax))`; SoulCapacity/Variety raw. Level-up carry adds only the max-LP gain
(see H3). Real LP column: rows 1–2 = 0, row 3 = 1, …, row 20 = 3.

Initial LP (`B_LP_START`, recovered by agent-10 from
`analysis/gameplay/p16_agent10_lp_start_evidence.json`): UFunction exec thunk
`0x144d2a650` calls `0x144e13350`, which stores difficulty `+0x254` and calls the
reset/transition core `0x144e106f0`. On a freshly constructed subsystem (ctor
`0x144d11460` via registration thunk `0x144d0f5c0`: level `+0x24c=1`, XP `+0x250=0`,
LP `+0x244=0`, MaxLP `+0x248=0`, difficulty `+0x254=0`, `+0x1b4=0`, `+0x3f0=0`,
`+0x418..+0x41b=0`) the core takes the reset path `0x144e10ca9`: XP = max(0,0) = 0,
`GetEffectiveTotalXP 0x144e0ad70 -> 0x144e07f00` threshold = 0,
`CalcLevelForXP 0x144e07fb0(0, difficulty)` = 1 for Normal and Hard (row 1 cumulative
0 is not > 0; row 2 cumulative 30/33 is), `GetMaxPlayerLevel 0x144e0b670` = 20,
new level = max(1, min(20, 1)) = 1, `GetLevelRow 0x144e0b130(1)` = row 1, then
`ApplyLevelRow` sets LP = MaxLP = row 1 LP = 0. If the DataTable is not yet loaded
(`+0x2d8=0`), level falls back to old `+0x24c=1` and `ApplyLevelRow` is skipped,
leaving constructor LP = MaxLP = 0. No additive base LP constant exists anywhere in
the `StartNewGameWithDifficulty` path.

Remaining caveat: static recovery only. Live capture should confirm no external
gameplay code calls `SetLP 0x144e12ae0` after new-game creation (`B_RUNTIME_CAPTURE`).

Vectors: `H5_U05_001..005` (5) + agent-10 fresh/level/table vectors in
`p16_agent10_lp_start_evidence.json`."""

U05_TABLE_OLD = ("| U05 | partial | `ApplyLevelRow` writes `LP` to current/max LP; fresh-save base LP unresolved "
                 "| 5 | `B_LP_START`, `B_RUNTIME_CAPTURE` |")
U05_TABLE_NEW = ("| U05 | resolved (static) | `ApplyLevelRow` writes raw row.LP to current/max LP; "
                 "`StartNewGameWithDifficulty` fresh reset -> level 1, LP = MaxLP = row1.LP = 0, no base constant "
                 "| 5 + agent-10 vectors | `B_RUNTIME_CAPTURE` |")

BLOCKER_TABLE_OLD = "| `B_LP_START` | H5/U05 | Decompile `StartNewGameWithDifficulty`; capture fresh-save LP |"
BLOCKER_TABLE_NEW = ("| `B_LP_START` | H5/U05 | Resolved statically by agent-10 "
                     "(`analysis/gameplay/p16_agent10_lp_start_evidence.json`): fresh reset -> level 1, LP=MaxLP=row1.LP=0. "
                     "Remaining live check folded into `B_RUNTIME_CAPTURE` |")


def proposed_updates() -> Dict[str, Any]:
    return {
        "docs/gameplay/scoring_recovered.md": {
            "h5_block_old": H5_MD_OLD_BLOCK,
            "h5_block_new": H5_MD_NEW_BLOCK,
            "u05_table_row_old": U05_TABLE_OLD,
            "u05_table_row_new": U05_TABLE_NEW,
            "blocker_table_row_old": BLOCKER_TABLE_OLD,
            "blocker_table_row_new": BLOCKER_TABLE_NEW,
        },
        "tools/gameplay/p07_scoring_model.py": {
            "BLOCKERS.B_LP_START": {
                "suggested_action": "remove B_LP_START from BLOCKERS (or mark resolved); keep B_RUNTIME_CAPTURE",
                "replacement": {
                    "title": "Resolved statically (agent-10): fresh StartNewGameWithDifficulty -> level 1, LP=MaxLP=0",
                    "detail": "StartNewGameWithDifficulty exec 0x144d2a650 -> 0x144e13350 -> 0x144e106f0 reset "
                              "path; fresh ctor 0x144d11460 defaults (+0x24c=1,+0x250=0,+0x244=0,+0x248=0,+0x1b4=0,"
                              "+0x3f0=0); threshold 0 -> CalcLevelForXP 0x144e07fb0 = 1; GetLevelRow 0x144e0b130(1); "
                              "ApplyLevelRow 0x144e05e50 copies row+0x1c LP raw to +0x248 and +0x244 = 0. No additive "
                              "base exists in this path.",
                    "next_probe": "Live capture only (B_RUNTIME_CAPTURE): confirm no external SetLP 0x144e12ae0 call "
                                  "grants LP immediately after new-game creation.",
                },
            },
            "FUNCTION_FINGERPRINTS": {
                "StartNewGameWithDifficulty_exec": {"va": 0x144D2A650, "entry16": "48895c24084889742418574883ec2049"},
                "StartNewGameWithDifficulty_impl": {"va": 0x144E13350, "entry16": "48895c2418564883ec2080b918040000"},
                "PlayerProgressSubsystem_ctor_thunk": {"va": 0x144D0F5C0, "entry16": "488b014885c0740b488bd1488bc8e98d"},
                "PlayerProgressSubsystem_ctor": {"va": 0x144D11460, "entry16": "48895c2408574883ec20488bd9e8fefa"},
                "ResetOrTransitionCore": {"va": 0x144E106F0, "entry16": "40555657488d6c24d04881ec30010000"},
                "DeleteOldSave_0x144e11540": {"va": 0x144E11540, "entry16": "48895c240848897c241055488bec4883"},
                "NotifyHelper_0x144e124c0": {"va": 0x144E124C0, "entry16": "4885c90f848c000000574883ec20488b"},
            },
        },
        "analysis/gameplay/scoring_recovered.json": {
            "blocker_catalog.B_LP_START": "remove from blocker_catalog and global_blockers",
            "items.H5.status": "resolved (keep B_RUNTIME_CAPTURE if runtime items remain partial)",
            "items.H5.recovered": "ApplyLevelRow 0x144e05e50 copies row.LP raw to MaxLP(+0x248) and LP(+0x244); "
                                  "startup path StartNewGameWithDifficulty 0x144d2a650 -> 0x144e13350 -> reset core "
                                  "0x144e106f0: fresh ctor (0x144d11460) level=1, XP=0, LP=MaxLP=0, difficulty=0, "
                                  "pending flag +0x1b4=0, mode +0x3f0=0; reset sets XP=max(0,0)=0, CalcLevelForXP "
                                  "0x144e07fb0(threshold 0, difficulty)=1 (Normal and Hard), level=1, ApplyLevelRow "
                                  "row 1 => LP=MaxLP=0. DataTable-null fallback: old level=1, no ApplyLevelRow, "
                                  "LP=MaxLP=0. No additive base LP in this path. Static only; live capture pending.",
            "items.H5.evidence_add": ["p16_agent10_lp_start_evidence.json", "StartNewGameWithDifficulty 0x144d2a650/0x144e13350",
                                      "ResetOrTransitionCore 0x144e106f0", "PlayerProgressSubsystem ctor 0x144d11460"],
            "items.U05.recovered": "LP column is the raw life capacity: ApplyLevelRow writes row.LP into both MaxLP and "
                                   "current LP; fresh new game level 1 => LP=MaxLP=0 (agent-10 decompile); "
                                   "rows 1-2=0, 3-5=1, 6-9=2, 10-20=3.",
            "items.U05.status": "resolved (static; runtime capture pending)",
        },
    }


def build_evidence(
    exe_path: Path,
    pe: PEImage,
    exe_sha: str,
    dt_path: Path,
    dt_doc: Dict[str, Any],
    dt_sha: str,
) -> Dict[str, Any]:
    rows = dt_rows_ordered(dt_doc)
    vectors = derive_vectors(rows)
    adjacency = {
        "GetEffectiveTotalXP_rounding_observation": {
            "va": "0x144e07f91",
            "instruction": "roundpd xmm3, xmm2, 1",
            "bytes": "660f3a09da01",
            "semantics": "imm8[1:0]=01 is round toward -infinity (floor), not nearest-even; followed by "
                         "minsd INT_MAX 2147483647.0, maxsd 0.0, cvttsd2si.",
            "examples_with_hard_multiplier_1_5": {
                "xp_29_x_1_5 = 43.5 -> floor": 43,
                "xp_31_x_1_5 = 46.5 -> floor": 46,
            },
            "note": "Corrects agent-10's initial note: p07 floor model is correct. Fresh XP=0 is "
                    "unaffected by the rounding mode; this adjacent observation is outside B_LP_START.",
        }
    }
    anchors_out = []
    for a in INSTRUCTION_ANCHORS:
        raw = pe.read(a["va"], len(bytes.fromhex(a["bytes"])))
        anchors_out.append({
            "name": a["name"],
            "va": f"0x{a['va']:x}",
            "bytes": raw.hex(),
            "rel_target": f"0x{a['rel_target']:x}" if "rel_target" in a else None,
        })
    reg = pe.read(0x144CFBA40, 0x100)
    return {
        "schema": "p16-agent10-lp-start-evidence-v1",
        "task": "p16",
        "helper": "agent-10",
        "slice": "p07 B_LP_START / H5 / U05 static recovery (StartNewGameWithDifficulty initial LP)",
        "source_policy": "Original Windows UE 5.8 shipping exe + cooked DT_PlayerLevelStatus.json only; "
                         "no iOS-port artifacts used.",
        "original_exe": {
            "path": str(exe_path),
            "size": len(pe.data),
            "sha256": exe_sha,
            "image_base": f"0x{pe.image_base:x}",
            "coff_machine": "0x8664",
            "extracted_registration_bytes_144cfba40": reg.hex(),
        },
        "datatable": {
            "path": "analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json",
            "sha256": dt_sha,
            "asset": dt_doc.get("asset"),
            "row_struct": dt_doc.get("rowStruct"),
            "row_count": dt_doc.get("rowCount"),
            "field_offsets": {"XPToThisLevel": "row+0x08", "XPToThisLevelHard": "row+0x0c",
                              "AlcoholMax": "row+0x10", "TrickCount": "row+0x14",
                              "HandLimit": "row+0x18", "LP": "row+0x1c",
                              "SoulCapacity": "row+0x20", "SoulVariety": "row+0x24"},
            "row_1": rows.get("1"),
            "row_2": rows.get("2"),
            "lp_bands": {"0": [1, 2], "1": [3, 4, 5], "2": [6, 7, 8, 9],
                         "3": list(range(10, 21))},
            "lp_by_level": vectors["lp_by_level"],
        },
        "functions": {
            name: {"va": f"0x{va:x}", "entry16": prefix, "role": name}
            for name, (va, prefix) in FUNCTION_FINGERPRINTS.items()
        },
        "constructor_chain": {
            "registration_fn": "0x144cfba40",
            "registration_class_name_str": "0x147919bd0 (BCS_PlayerProgressSubsystem)",
            "registration_module_str": "0x1478458c0 (/Script/Bacchus)",
            "registration_class_slot": "0x148afe418",
            "class_size": 0x510,
            "class_align": 8,
            "class_flags": "0x10000000",
            "ctor_thunk": "0x144d0f5c0",
            "ctor": "0x144d11460",
            "vtable": "0x14790b3c0",
            "uobject_base_ctor": "0x142ef0f70",
            "registration_stack_arg_for_ctor_thunk": "[r11-0x30] = 0x144d0f5c0 (lea @0x144cfbaaf)",
            "note": "ctor_thunk reads obj=[rcx] from FObjectInitializer and jumps to ctor(obj, initializer); "
                    "ctor writes vtable 0x14790b3c0 and all subsystem field defaults below.",
        },
        "fresh_state_defaults": {
            "anchored": CTOR_FIELD_DEFAULTS,
            "other_ctor_defaults": CTOR_OTHER_DEFAULTS,
            "derived_fresh_state": {"level": 1, "xp": 0, "lp": 0, "max_lp": 0, "difficulty": 0,
                                    "pending_flag_1b4": 0, "mode_3f0": 0, "rule_2d0": 0,
                                    "datatable_2d8": 0, "save_3d8": 0, "blocking_418_419": 0},
        },
        "pseudocode": PSEUDOCODE,
        "instruction_anchors": anchors_out,
        "vectors": vectors,
        "adjacent_observations": adjacency,
        "blocker_resolution": {
            "B_LP_START": {
                "status": "resolved-statically (live runtime capture pending as B_RUNTIME_CAPTURE)",
                "answer": "Fresh StartNewGameWithDifficulty yields level 1, LP = 0, MaxLP = 0. "
                          "ApplyLevelRow copies DT row 1 LP (0) raw into both +0x248 and +0x244; "
                          "there is no additive base LP constant in the StartNewGameWithDifficulty path.",
                "fresh_level1_lp": 0,
                "fresh_level1_max_lp": 0,
                "lp_bands": {"1-2": 0, "3-5": 1, "6-9": 2, "10-20": 3},
                "confidence": "high for static control flow and fresh-ctor state; live flow not captured",
            }
        },
        "proposed_p07_updates": proposed_updates(),
        "limitations": LIMITATIONS,
    }


def run_checks(exe_path: Path, dt_path: Path = DEFAULT_DT, quiet: bool = False) -> Tuple[bool, List[str], Dict[str, Any]]:
    failures: List[str] = []
    info: Dict[str, Any] = {}

    def fail(msg: str) -> None:
        failures.append(msg)

    exe_raw = exe_path.read_bytes()
    exe_sha = hashlib.sha256(exe_raw).hexdigest()
    info["exe_sha256"] = exe_sha
    info["exe_size"] = len(exe_raw)
    if len(exe_raw) != EXPECTED_EXE_SIZE:
        fail(f"exe size {len(exe_raw)} != {EXPECTED_EXE_SIZE}")
    if exe_sha != EXPECTED_EXE_SHA256:
        fail(f"exe sha256 {exe_sha} != {EXPECTED_EXE_SHA256}")
    pe = PEImage(exe_raw)
    if pe.image_base != EXPECTED_IMAGE_BASE:
        fail(f"image base 0x{pe.image_base:x} != 0x{EXPECTED_IMAGE_BASE:x}")

    # Function fingerprints.
    for name, (va, prefix) in FUNCTION_FINGERPRINTS.items():
        actual = pe.read(va, 16).hex()
        if actual != prefix:
            fail(f"fingerprint {name} @0x{va:x}: {actual} != {prefix}")

    # Instruction anchors and relative targets.
    for a in INSTRUCTION_ANCHORS:
        va = a["va"]
        expected = bytes.fromhex(a["bytes"])
        actual = pe.read(va, len(expected))
        if actual != expected:
            fail(f"anchor {a['name']} @0x{va:x}: {actual.hex()} != {expected.hex()}")
            continue
        if "rel_target" in a:
            raw = actual
            if raw[0] in (0xE8, 0xE9):
                target = va + 5 + struct.unpack_from("<i", raw, 1)[0]
            elif raw[0] == 0x48 and raw[1] == 0x8D and (raw[2] & 0xC7) == 0x05:
                target = va + 7 + struct.unpack_from("<i", raw, 3)[0]
            elif raw[0] == 0xF2 and raw[1] == 0x0F and raw[2] in (0x10, 0x5D):
                # MOVSS/MINSD xmm, [rip+disp32] (8-byte form) -> disp at offset 4
                target = va + 8 + struct.unpack_from("<i", raw, 4)[0]
            else:
                target = None
                fail(f"anchor {a['name']} @0x{va:x}: cannot decode rel target for {raw.hex()}")
            if target is not None and target != a["rel_target"]:
                fail(f"anchor {a['name']} @0x{va:x}: target 0x{target:x} != 0x{a['rel_target']:x}")

    # Exact constants referenced by decoded anchors.
    if pe.read(0x14695A190, 8) != struct.pack("<d", 2147483647.0):
        fail("0x14695a190 is not double 2147483647.0")
    if pe.read(0x146926338, 4) != struct.pack("<f", 1.0):
        fail("0x146926338 is not float 1.0")
    # Registration arg stack stores flags 0x10000000.
    if pe.read(0x144CFBACD, 8) != bytes.fromhex("c744243000000010"):
        fail("registration flags anchor mismatch")

    # DataTable checks + vectors.
    dt_doc, dt_sha = load_dt(dt_path)
    info["dt_sha256"] = dt_sha
    if dt_sha != EXPECTED_DT_SHA256:
        fail(f"DT sha256 {dt_sha} != {EXPECTED_DT_SHA256}")
    if dt_doc.get("rowCount") != 20 or len(dt_doc.get("rows", {})) != 20:
        fail("DT_PlayerLevelStatus must have 20 rows")
    rows = dt_rows_ordered(dt_doc)
    if set(rows) != {str(i) for i in range(1, 21)}:
        fail("DT rows are not 1..20")
    expected_row1 = {"XPToThisLevel": 0, "XPToThisLevelHard": 0, "AlcoholMax": 15, "TrickCount": 0,
                     "HandLimit": 2, "LP": 0, "SoulCapacity": 3, "SoulVariety": 7}
    if rows.get("1") != expected_row1:
        fail(f"row 1 mismatch: {rows.get('1')}")
    vectors = derive_vectors(rows)
    expected_lp_bands = {"0": [1, 2], "1": [3, 4, 5], "2": [6, 7, 8, 9], "3": list(range(10, 21))}
    if vectors["lp_bands"] != expected_lp_bands:
        fail(f"LP bands mismatch: {vectors['lp_bands']}")

    # Fresh new game derived vectors.
    for v in vectors["fresh_new_game"]:
        if not (v["level"] == 1 and v["lp"] == 0 and v["max_lp"] == 0):
            fail(f"fresh vector {v['id']} expected level=1 lp=0 max_lp=0, got {v}")
    for v in vectors["fresh_new_game_no_table"]:
        if not (v["level"] == 1 and v["lp"] == 0 and v["max_lp"] == 0):
            fail(f"no-table fresh vector {v['id']} expected level=1 lp=0 max_lp=0, got {v}")
    if vectors["reset_from_old_level_5"]["level"] != 1 or vectors["reset_from_old_level_5"]["lp"] != 0:
        fail(f"reset_from_old_level_5 unexpected: {vectors['reset_from_old_level_5']}")

    expected_normal = [{"xp": 0, "level": 1}, {"xp": 29, "level": 1}, {"xp": 30, "level": 2},
                       {"xp": 62, "level": 2}, {"xp": 63, "level": 3}, {"xp": 100, "level": 4}]
    expected_hard = [{"xp": 32, "level": 1}, {"xp": 33, "level": 2},
                     {"xp": 70, "level": 2}, {"xp": 71, "level": 3}]
    if vectors["calc_level_for_xp_boundaries"]["normal"] != expected_normal:
        fail(f"normal CalcLevelForXP boundaries mismatch: {vectors['calc_level_for_xp_boundaries']['normal']}")
    if vectors["calc_level_for_xp_boundaries"]["hard"] != expected_hard:
        fail(f"hard CalcLevelForXP boundaries mismatch: {vectors['calc_level_for_xp_boundaries']['hard']}")
    if vectors["fresh_thresholds"]["xp_0_normal_floor"] != 0:
        fail("fresh threshold normal != 0")
    if vectors["fresh_thresholds"]["xp_0_hard_mult_1_5_floor"] != 0:
        fail("fresh threshold hard != 0")

    evidence = build_evidence(exe_path, pe, exe_sha, dt_path, dt_doc, dt_sha)
    info["vectors"] = vectors
    info["evidence"] = evidence
    if not quiet:
        print(f"exe: size={len(exe_raw)} sha256={exe_sha}")
        print(f"dt : sha256={dt_sha} rows={len(rows)}")
        print(f"checks: fingerprints={len(FUNCTION_FINGERPRINTS)} instruction_anchors={len(INSTRUCTION_ANCHORS)}")
        for v in vectors["fresh_new_game"]:
            print(f"  vector {v['id']}: level={v['level']} lp={v['lp']} max_lp={v['max_lp']}")
        print(f"  LP bands: {vectors['lp_bands']}")
        print(f"failures: {len(failures)}")
        for f in failures:
            print(f"  FAIL: {f}")
    return (len(failures) == 0), failures, info


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    ap.add_argument("--dt", type=Path, default=DEFAULT_DT)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--write-evidence", type=Path, default=None)
    ap.add_argument("--verify-evidence", type=Path, default=None)
    args = ap.parse_args(argv)

    if not args.exe.exists():
        print(f"ERROR: original exe not found: {args.exe}", file=sys.stderr)
        return 2
    try:
        ok, failures, info = run_checks(args.exe, args.dt, args.quiet)
    except (ValueError, OSError, AssertionError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.write_evidence is not None:
        args.write_evidence.parent.mkdir(parents=True, exist_ok=True)
        args.write_evidence.write_text(json.dumps(info["evidence"], indent=1, sort_keys=True) + "\n",
                                       encoding="utf-8", newline="\n")
        if not args.quiet:
            print(f"wrote evidence: {args.write_evidence}")
    if args.verify_evidence is not None:
        if not args.verify_evidence.exists():
            print(f"ERROR: evidence file not found: {args.verify_evidence}", file=sys.stderr)
            return 1
        stored = json.loads(args.verify_evidence.read_text(encoding="utf-8"))
        if stored != info["evidence"]:
            print("ERROR: evidence file differs from probe recomputation", file=sys.stderr)
            return 1
        if not args.quiet:
            print(f"evidence verified: {args.verify_evidence}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
