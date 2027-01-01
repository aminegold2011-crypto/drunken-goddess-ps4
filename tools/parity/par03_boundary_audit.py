#!/usr/bin/env python3
"""par03 P03-D boundary audit (owner agent-60).

Runs the candidate C++ scoring vector adapter on the input-only boundary corpus
`analysis/parity/par03_boundary_vectors.json` and checks every output against
hand-derived expectations embedded below.  This script deliberately does NOT
import `tools/gameplay/p07_scoring_model.py`, `p07_vectors.py` or `p07_validate.py`:
the expectations are fixed literals derived independently from the original exe
semantics / DT_PlayerLevelStatus rows (values documented in the notes).

Two check groups are reported separately:
  * boundary  - zero / max / overflow / ties / skip / replay invariants that
                the pinned candidate is expected to satisfy;
  * defect    - expectations from the ORIGINAL exe semantics (agent-43 emulation
                M1/M2/M3/M5/M6) that are KNOWN OPEN on the pinned candidate
                a520f1f1 until fix03 is corrected and merged.

Exit code: 0 when all `boundary` checks pass (defect probes are reported as
open/fixed in the JSON), 1 otherwise, 2 on setup/IO errors.

Usage:
  python tools/parity/par03_boundary_audit.py \
      --harness work/cand_par03/build/bin/dg_p16_agent5_scoring_conformance.exe \
      --vectors analysis/parity/par03_boundary_vectors.json \
      --out reports/evidence/par03/owner/p03d_boundary_audit.json
  python tools/parity/par03_boundary_audit.py --actual <jsonl> [--out ...]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROW20 = {
    "AlcoholMax": 34, "HandLimit": 7, "LP": 3, "SoulCapacity": 7,
    "SoulVariety": 13, "TrickCount": 2, "XPToThisLevel": 125,
    "XPToThisLevelHard": 191,
}
ROW1 = {
    "AlcoholMax": 15, "HandLimit": 2, "LP": 0, "SoulCapacity": 3,
    "SoulVariety": 7, "TrickCount": 0, "XPToThisLevel": 0,
    "XPToThisLevelHard": 0,
}
FN_COIN_ZERO = 0x14793CBD8   # 5495835608
FN_COIN_EARNED = 0x14793CBF0  # 5495835632
INT_MAX = 2147483647
INT_MIN = -2147483648

CHECKS: List[Dict[str, Any]] = []


def exact(vid: str, runner: str, expected: Any, note: str = "", group: str = "boundary",
          defect: Optional[str] = None) -> None:
    CHECKS.append({"check": vid, "vector": vid, "runner": runner, "group": group,
                   "kind": "exact", "expected": expected, "note": note,
                   "defect": defect})


def fields(vid: str, runner: str, expected_fields: Dict[str, Any], note: str = "",
           group: str = "boundary", defect: Optional[str] = None,
           suffix: Optional[str] = None) -> None:
    CHECKS.append({"check": vid + (suffix or ""), "vector": vid, "runner": runner,
                   "group": group, "kind": "fields", "fields": expected_fields,
                   "note": note, "defect": defect})


def defect(vid: str, runner: str, label: str, expected_fields: Dict[str, Any],
           note: str) -> None:
    fields(vid, runner, expected_fields, note=note, group="defect", defect=label,
           suffix="::defect_" + label)


# ---------------------------------------------------------------------------
# A. level rows / tables / XP boundaries
# ---------------------------------------------------------------------------
exact("B01_get_level_row_0", "get_level_row", None, "1-based lookup: level 0 -> null")
exact("B02_get_level_row_neg1", "get_level_row", None, "negative level -> null")
exact("B03_get_level_row_21", "get_level_row", None, "beyond 20 rows -> null")
exact("B04_get_level_row_20", "get_level_row", ROW20, "row 20 exact values from DT_PlayerLevelStatus")
exact("B05_get_level_row_rows_null", "get_level_row", None, "null rows -> null")
exact("B06_max_level_null_rows", "max_player_level", 20, "null rows default count 20")
exact("B07_max_level_empty_rows", "max_player_level", 1, "empty rows max(count,1)=1")
exact("B08_max_level_override_0", "max_player_level", 20, "override<1 ignored")
exact("B09_max_level_override_25", "max_player_level", 20, "override clamped to row count")
exact("B10_max_level_override_5", "max_player_level", 5, "override 5 < 20")
exact("B11_cum_rows_null", "cumulative_xp_table", [], "null rows -> empty table")
exact("B12_cum_rows_empty", "cumulative_xp_table", [], "empty rows -> row1 missing -> break -> []")
exact("B13_cum_single_row1", "cumulative_xp_table", [0], "row1 XP 0 -> [0]")
exact("B14_cum_override1", "cumulative_xp_table", [0], "override 1 -> only row1 (XP 0)")
exact("B15_cum_hard_override1", "cumulative_xp_table", [0], "hard row1 XPToThisLevelHard 0 -> [0]")
exact("B16_calc_level_xp0", "calc_level_for_xp", 1, "xp 0 -> level 1")
exact("B17_calc_level_xp29", "calc_level_for_xp", 1, "29 < row2 XP 30 -> level 1")
exact("B18_calc_level_xp30_norm", "calc_level_for_xp", 2, "xp==30: i2 acc30 not <, i3 acc63 -> 2")
exact("B19_calc_level_xp30_hard", "calc_level_for_xp", 1, "hard row2 XP 33: 30<33 -> 1")
exact("B20_calc_level_xp33_hard", "calc_level_for_xp", 2, "hard: 33 not <33, next acc71 -> 2")
exact("B21_calc_level_xp_max", "calc_level_for_xp", 20, "INT_MAX finishes loop -> max_level 20")
exact("B22_calc_level_xp_neg1", "calc_level_for_xp", 1, "negative xp -> i1 acc0: -1<0 -> max(1,0)=1")
exact("B23_calc_level_rows_null", "calc_level_for_xp", 1, "null rows -> 1")
exact("B24_effective_xp_zero_hard15", "effective_total_xp", 0, "0 * 1.5 = 0")
exact("B25_effective_xp_37_hard15", "effective_total_xp", 55, "floor(37*1.5)=55 (Hard XPMultiplier 1.5)")
exact("B26_effective_xp_neg5_hard15", "effective_total_xp", 0, "raw total clamped >=0 before multiply")
exact("B27_effective_xp_max_norm", "effective_total_xp", INT_MAX, "Normal multiplier 1.0")
exact("B28_effective_xp_max_hard15", "effective_total_xp", INT_MAX, "floor(INT_MAX*1.5) clamped to INT_MAX")

# M1: exe reads difficulty as uint8 (movzx dl/r8b); 257 & 0xFF == 1 -> Hard -> 55.
fields("B29_effective_xp_diff257_hard15", "effective_total_xp",
       {"__root__": 55}, note="exe uint8 difficulty: 0x101 low byte 1 -> Hard -> 55",
       group="defect", defect="M1", suffix="::defect_M1")

# ---------------------------------------------------------------------------
# B. coin zero / overflow / caps / replay flags
# ---------------------------------------------------------------------------
fields("B30_add_coin_zero_delta", "add_coin",
       {"return": 100, "state.coin": 100, "state.broadcast_flag": 0, "events": []},
       "delta 0: new==old early-out, no store/broadcast")
fields("B31_add_coin_from_zero_50", "add_coin",
       {"return": 50, "state.coin": 50, "state.broadcast_flag": 1,
        "events": [["coin_changed_0x40", [0, 50]],
                   ["COIN_EARNED", {"amount": 50, "fname_va": FN_COIN_EARNED}],
                   ["one_shot_flag_broadcast", True]]},
       "from 0: no COIN_ZERO (old not > 0), COIN_EARNED then one-shot")
fields("B32_add_coin_clamp_zero", "add_coin",
       {"return": 0, "state.coin": 0, "state.broadcast_flag": 1,
        "events[0]": ["coin_changed_0x40", [10, 0]],
        "events[2]": ["one_shot_flag_broadcast", True]},
       "10 + (-25) clamps to 0")
defect("B32_add_coin_clamp_zero", "add_coin", "M5",
       {"events[1]": ["COIN_ZERO", {"fname_va": FN_COIN_ZERO, "value": 1}]},
       "exe AddCoinHelper mov r8d,1 at 0x144e128c6 -> COIN_ZERO save-stat value 1; port emits 0")
fields("B33_add_coin_intmax_overflow", "add_coin",
       {"return": INT_MAX, "state.coin": INT_MAX, "state.broadcast_flag": 0, "events": []},
       "INT_MAX + 100 saturates to INT_MAX == old -> early-out")
fields("B34_add_coin_rule_cap_999", "add_coin",
       {"return": 999, "state.coin": 999, "state.broadcast_flag": 1,
        "events": [["coin_changed_0x40", [990, 999]],
                   ["COIN_EARNED", {"amount": 9, "fname_va": FN_COIN_EARNED}],
                   ["one_shot_flag_broadcast", True]]},
       "default MaxCoins 999 clamps 1010 -> 999")
fields("B35_add_coin_already_flagged", "add_coin",
       {"return": 105, "state.coin": 105, "state.broadcast_flag": 1,
        "events": [["coin_changed_0x40", [100, 105]],
                   ["COIN_EARNED", {"amount": 5, "fname_va": FN_COIN_EARNED}]]},
       "broadcast_flag already 1 -> no second one-shot broadcast")
fields("B36_add_coin_gain_false", "add_coin",
       {"return": 105, "state.coin": 105, "state.broadcast_flag": 1,
        "events": [["coin_changed_0x40", [100, 105]], ["one_shot_flag_broadcast", True]]},
       "broadcast_gain=false suppresses COIN_EARNED")
fields("B37_set_coin_negative", "set_coin",
       {"return": 0, "state.coin": 0, "state.broadcast_flag": 1,
        "events[0]": ["coin_changed_0x40", [300, 0]],
        "events[2]": ["one_shot_flag_broadcast", True]},
       "SetCoin wrapper r8b=1, value -5 clamps to 0")
defect("B37_set_coin_negative", "set_coin", "M5",
       {"events[1]": ["COIN_ZERO", {"fname_va": FN_COIN_ZERO, "value": 1}]},
       "exe SetCoin wrapper mov r8b,1 -> COIN_ZERO value 1; port emits 0")
fields("B38_set_coin_same", "set_coin",
       {"return": 120, "state.coin": 120, "state.broadcast_flag": 0, "events": []},
       "same value early-out")
fields("B39_set_coin_cap_999", "set_coin",
       {"return": 999, "state.coin": 999, "state.broadcast_flag": 1,
        "events": [["coin_changed_0x40", [0, 999]],
                   ["COIN_EARNED", {"amount": 999, "fname_va": FN_COIN_EARNED}],
                   ["one_shot_flag_broadcast", True]]},
       "5000 capped to MaxCoins 999")
fields("B40_set_coin_intmin", "set_coin",
       {"return": 0, "state.coin": 0, "state.broadcast_flag": 1,
        "events[0]": ["coin_changed_0x40", [300, 0]],
        "events[2]": ["one_shot_flag_broadcast", True]},
       "INT_MIN clamps to 0")
defect("B40_set_coin_intmin", "set_coin", "M5",
       {"events[1]": ["COIN_ZERO", {"fname_va": FN_COIN_ZERO, "value": 1}]},
       "exe COIN_ZERO payload value 1; port emits 0")

# ---------------------------------------------------------------------------
# C. victory coin / multiplier / excess / overkill / deck bonus
# ---------------------------------------------------------------------------
exact("B41_victory_zero", "calc_victory_coin_reward",
      {"multiplier": 2, "alcohol_sum": 0, "base": 0, "overkill": False,
       "pre_multiplier_reward": 0, "reward": 0}, "all zero -> 0")
exact("B42_victory_null_fam", "calc_victory_coin_reward",
      {"multiplier": 2, "alcohol_sum": 7, "base": 14, "overkill": False,
       "pre_multiplier_reward": 14, "reward": 14}, "null fam contributes 0")
exact("B43_victory_overkill_below_margin", "calc_victory_coin_reward",
      {"multiplier": 2, "alcohol_sum": 20, "base": 40, "overkill": False,
       "pre_multiplier_reward": 40, "reward": 40}, "excess 9 < default margin 10")
exact("B44_victory_overkill_at_margin", "calc_victory_coin_reward",
      {"multiplier": 2, "alcohol_sum": 21, "base": 92, "overkill": True,
       "pre_multiplier_reward": 92, "reward": 92},
      "excess 10 >= 10: 2*21 + 10*5 = 92")
exact("B45_victory_overkill_status_flag1", "calc_victory_coin_reward",
      {"multiplier": 2, "alcohol_sum": 21, "base": 42, "overkill": False,
       "pre_multiplier_reward": 42, "reward": 42}, "player_status byte_0x120 != 0 disables overkill")
exact("B46_victory_overkill_margin5_per3", "calc_victory_coin_reward",
      {"multiplier": 2, "alcohol_sum": 15, "base": 45, "overkill": True,
       "pre_multiplier_reward": 45, "reward": 45}, "margin 5, per-alcohol 3: 2*15 + 5*3 = 45")
exact("B47_victory_overkill_per_neg", "calc_victory_coin_reward",
      {"multiplier": 2, "alcohol_sum": 20, "base": 40, "overkill": True,
       "pre_multiplier_reward": 40, "reward": 40}, "negative per-alcohol clamped to 0")
exact("B48_victory_level_mult_neg", "calc_victory_coin_reward",
      {"multiplier": 0, "alcohol_sum": 15, "base": 0, "overkill": False,
       "pre_multiplier_reward": 0, "reward": 0}, "negative level multiplier -> 0")
exact("B49_victory_level_mult_null", "calc_victory_coin_reward",
      {"multiplier": 2, "alcohol_sum": 15, "base": 30, "overkill": False,
       "pre_multiplier_reward": 30, "reward": 30}, "null multiplier fallback 2")
exact("B50_victory_multiplier_inf", "calc_victory_coin_reward",
      {"multiplier": 2, "alcohol_sum": 15, "base": 30, "overkill": False,
       "pre_multiplier_reward": 30, "reward": 45},
      "_finite(+inf)=0 -> multiplier a falls back 1.0; 30*1*1.5=45")
exact("B51_excess_zero", "get_excess_alcohol", 0, "10-10=0")
exact("B52_excess_negative", "get_excess_alcohol", 0, "5-10<0 -> 0")
exact("B53_excess_null", "get_excess_alcohol", 0, "null fam -> 0")
exact("B54_excess_pos", "get_excess_alcohol", 15, "25-10=15")
exact("B55_overkill_margin_min1", "is_fam_overkill", True, "margin max(1,0)=1, excess 1 >= 1, status 0")
exact("B56_overkill_excess_zero", "is_fam_overkill", False, "excess 0 < 1")
exact("B57_overkill_null_status", "is_fam_overkill", False, "null player_status -> false")
exact("B58_overkill_default_margin_exact", "is_fam_overkill", True, "excess 10 >= default 10")
exact("B59_deck_empty", "calc_drink_deck_bonus",
      {"sum_alcohol": 0, "special_count": 0, "same_alcohol_count": 0, "bonus": 0}, "empty deck")
exact("B60_deck_negative_sum", "calc_drink_deck_bonus",
      {"sum_alcohol": -10, "special_count": 0, "same_alcohol_count": 1, "bonus": 0}, "negative base -> bonus 0")
exact("B61_deck_pair_tie", "calc_drink_deck_bonus",
      {"sum_alcohol": 10, "special_count": 0, "same_alcohol_count": 2, "bonus": 15},
      "same==2: trunc(10*1.5)=15")
exact("B62_deck_triple", "calc_drink_deck_bonus",
      {"sum_alcohol": 12, "special_count": 0, "same_alcohol_count": 3, "bonus": 24},
      "same==3: 12*2=24")
exact("B63_deck_special_count", "calc_drink_deck_bonus",
      {"sum_alcohol": 3, "special_count": 2, "same_alcohol_count": 1, "bonus": 13},
      "3 + 5*2 = 13")
defect("B64_deck_special_byte256", "calc_drink_deck_bonus", "M6",
       {"__root__": {"sum_alcohol": 30, "special_count": 0, "same_alcohol_count": 1, "bonus": 30}},
       "exe cmp byte ptr [rsi+0x48],0 at 0x144deceb6 tests low byte: is_special=256 is NOT special; port emits special_count 1 bonus 35")
exact("B65_deck_mult_zero", "calc_drink_deck_bonus",
      {"sum_alcohol": 10, "special_count": 0, "same_alcohol_count": 1, "bonus": 0}, "mult_a 0 -> bonus 0")
exact("B66_deck_mult_neg", "calc_drink_deck_bonus",
      {"sum_alcohol": 10, "special_count": 0, "same_alcohol_count": 1, "bonus": 10}, "negative mult_a -> fallback 1.0")
exact("B67_mult_reward_zero", "apply_coin_gained_multiplier", 0, "reward 0 early-out")
exact("B68_mult_reward_neg", "apply_coin_gained_multiplier", -10, "reward<=0 returned unchanged")
exact("B69_mult_reward_1", "apply_coin_gained_multiplier", 2, "floor(1*1.5*1.5)=floor(2.25)=2")
exact("B70_mult_inf_a", "apply_coin_gained_multiplier", 200, "_finite(+inf)=0 -> a=1.0; 100*1*2=200")
exact("B71_mult_neg_a", "apply_coin_gained_multiplier", 100, "negative a -> 1.0")
exact("B72_mult_nan_a", "apply_coin_gained_multiplier", 150, "NaN a -> 1.0; 100*1*1.5=150")
exact("B73_mult_huge_clamp", "apply_coin_gained_multiplier", INT_MAX, "floor(INT_MAX*4) clamped INT_MAX")

# ---------------------------------------------------------------------------
# D. signed text / rank thresholds / effective rank
# ---------------------------------------------------------------------------
exact("B74_signed_zero_space", "make_signed_number_text", "+ 0", "zero positive with leading space")
exact("B75_signed_neg_group", "make_signed_number_text", "-1,234", "grouping every 3 digits")
exact("B76_signed_pos_space", "make_signed_number_text", "+ 1,234,567", "plus + leading space + grouping")
exact("B77_signed_intmin", "make_signed_number_text", "-2,147,483,648", "abs(INT_MIN) as 64-bit")
exact("B78_thr_scalar_neg", "build_rank_thresholds", [-5, -5, -5, -5], "non-percent scalar no clamp")
exact("B79_thr_pct_zero_max", "build_rank_thresholds", [0, 0, 0, 0], "percent && max_alcohol<=0 -> zeros")
exact("B80_thr_monotonic", "build_rank_thresholds", [10, 10, 10, 10], "cumulative max over [10,3,7]")
exact("B81_thr_offset_max0", "build_rank_thresholds", [0, 0, 0, 0], "offset mode && max_alcohol<=0 -> zeros")
exact("B82_thr_item1_real", "build_rank_thresholds", [1, 13, 25, 37], "real DA_SkillItemV2_0001 thresholds at max 20")
exact("B83_rank_adj_null_item", "rank_adjustment_helper", 0, "null item -> 0")
exact("B84_rank_adj_this_absent", "rank_adjustment_helper", 0, "this absent -> 0")
exact("B85_rank_adj_offset_item", "rank_adjustment_helper", 0, "offset-mode item -> 0")
exact("B86_rank_adj_fam_skill", "rank_adjustment_helper", 0, "fam skill -> 0")
exact("B87_rank_adj_owner_absent", "rank_adjustment_helper", 0, "owner absent -> 0")
exact("B88_rank_adj_owner228_absent", "rank_adjustment_helper", 0, "owner+0x228 absent -> 0")
exact("B89_rank_adj_soul_absent", "rank_adjustment_helper", 0, "soul subsystem absent -> 0")
exact("B90_rank_adj_ok_neg", "rank_adjustment_helper", -3, "all gates pass -> raw soul+0x2bc (negative preserved)")
exact("B91_rank_adj_ok_7", "rank_adjustment_helper", 7, "all gates pass -> 7")
exact("B92_rank_item1_current13_rank3", "get_effective_trick_rank", 1,
      "thresholds [1,13,25,37] scale 1.0 base 0 adj 0: rank3 req37 fail, rank2 req25 fail, rank1 req13 pass -> 1")
exact("B93_rank_item1_current12_rank3", "get_effective_trick_rank", 0, "12 < req 13 -> 0")
exact("B94_rank_item1_current37_rank3", "get_effective_trick_rank", 3, "37 >= req 37 -> 3")
exact("B95_rank_item1_stored_neg", "get_effective_trick_rank", 0, "stored -1 clamps to 0 -> 0")
exact("B96_rank_item1_stored7_cap3", "get_effective_trick_rank", 3, "stored 7 clamps to rank 3; 37 -> 3")
exact("B97_effective_rank_null_item", "get_effective_trick_rank", 0, "null item -> 0")

# ---------------------------------------------------------------------------
# E. difficulty / result flow / growth / conditions
# ---------------------------------------------------------------------------
exact("B98_get_difficulty_demo", "get_difficulty", 0, "ShippingDemoFlag true -> 0")
exact("B99_get_difficulty_final_hard", "get_difficulty", 1, "final game level 5 of 5 forced Hard")
exact("B100_get_difficulty_nonfinal", "get_difficulty", 0, "level 4 not final -> persisted 0")
exact("B101_get_difficulty_explicit1", "get_difficulty", 1, "persisted difficulty 1")
exact("B102_get_difficulty_count1", "get_difficulty", 0, "game_level_count 1 not >1 -> no force")
exact("B103_get_difficulty_count3_level3", "get_difficulty", 1, "count 3, level 3 final -> Hard")
exact("B104_challenge_check_absent", "challenge_check", False, "no subsystem -> false")
exact("B105_challenge_check_demo", "challenge_check", False, "demo build -> false")
exact("B106_challenge_check_byte256", "challenge_check", False, "byte 0 != 1")
exact("B107_challenge_check_flag2", "challenge_check", False, "byte 2 != 1")
exact("B108_challenge_check_true", "challenge_check", True, "byte 1 -> true")
exact("B109_retry_hide", "resolve_retry_button_text", "", "hide flag -> empty text")
exact("B110_retry_override", "resolve_retry_button_text", "X", "non-empty override")
exact("B111_retry_default_null", "resolve_retry_button_text", "D", "null override -> default")
exact("B112_retry_empty_override", "resolve_retry_button_text", "D", "empty override -> default")
exact("B113_level_up_only_byte256", "is_level_up_only", False, "low byte 0 -> false")
exact("B114_level_up_only_byte1", "is_level_up_only", True, "low byte 1 -> true")
exact("B115_set_level_up_only_preserve_high", "set_level_up_only", 257, "preserve high bytes, set low byte 1")
exact("B116_set_level_up_only_clear", "set_level_up_only", 256, "clear low byte, preserve high")
exact("B117_retry_opts_no_gi", "get_retry_open_level_options", "From=NewGame?", "no GI")
exact("B118_retry_opts_challenge", "get_retry_open_level_options", "", "ChallengeCheck true -> empty")
exact("B119_retry_opts_continue", "get_retry_open_level_options", "From=Continue?", "flag 0x1b7 -> Continue")
exact("B120_retry_opts_flag1d4", "get_retry_open_level_options", "", "flag 0x1d4 -> empty")
exact("B121_retry_opts_default", "get_retry_open_level_options", "From=NewGame?", "default")
G_ALL = {"path": "copy_0x100_from_1c8_plus_0x280_to_3d8_plus_0x280", "sets_0x41c": True, "status_0x2c": 128, "status_0x30": -1}
G_RESET = {"path": "reset_zero_0x100_at_3d8_plus_0x280", "sets_0x41c": True, "status_0x2c": 128, "status_0x30": -1}
G_NONE = {"path": "no_widget", "sets_0x41c": True, "status_0x2c": 128, "status_0x30": -1}
exact("B122_growth_all_true", "apply_game_over_growth", G_ALL, "all five conditions true -> copy 0x100")
exact("B123_growth_widget_only", "apply_game_over_growth", G_RESET, "only ptr[3d8] true -> reset")
exact("B124_growth_none", "apply_game_over_growth", G_NONE, "no widget -> no_widget")
exact("B125_growth_short_list", "apply_game_over_growth", G_NONE, "short conds padded false -> no_widget")
exact("B126_chobi_eq_true", "chobi_game_level_condition", True, "op 0 ==: 10==10")
exact("B127_chobi_lt_true", "chobi_game_level_condition", True, "op 2 <: 9<10")
exact("B128_chobi_lt_equal_false", "chobi_game_level_condition", False, "op 2 <: 10<10 false")
exact("B129_chobi_ge_true", "chobi_game_level_condition", True, "op 5 >=: 10>=10")
exact("B130_wb_coin_step_equal", "wb_coin_step", 1, "max(1,(0+24)//25)=1")
exact("B131_wb_coin_step_1", "wb_coin_step", 1, "(1+24)//25=1")
exact("B132_wb_coin_step_100", "wb_coin_step", 4, "(100+24)//25=4")
exact("B133_wb_coin_step_negdiff", "wb_coin_step", 4, "abs(-100)=100 -> 4")
exact("B134_wb_coin_tick_equal", "wb_coin_tick_sequence",
      {"trace": [10], "final": 10, "reached": True, "step_from_start": 1},
      "equal start/goal: one tick stays at 10, trace [10]")
exact("B135_wb_coin_tick_0_to_5", "wb_coin_tick_sequence",
      {"trace": [1, 2, 3, 4, 5], "final": 5, "reached": True, "step_from_start": 1},
      "step 1 moves 0->1..5 without overshoot")
exact("B136_wb_coin_tick_down", "wb_coin_tick_sequence",
      {"trace": [4, 3, 2, 1, 0], "final": 0, "reached": True, "step_from_start": 1},
      "downward count 5->0")
exact("B137_plan_overkill_missing", "plan_show_overkill_bonus",
      {"create_widget": True, "call_show": True, "restart_slide": True, "set_text": True}, "no widget")
exact("B138_plan_overkill_exists", "plan_show_overkill_bonus",
      {"create_widget": False, "call_show": False, "restart_slide": False, "set_text": True}, "existing, no fade")
exact("B139_plan_overkill_fade", "plan_show_overkill_bonus",
      {"create_widget": False, "call_show": False, "restart_slide": True, "set_text": True}, "fade active -> restart slide")

# ---------------------------------------------------------------------------
# F. difficulty preview boundaries
# ---------------------------------------------------------------------------
exact("B140_preview_zero_xp", "get_difficulty_preview", [1, 20, 0, 0, 15, 0, 0, 2, 0, 0, 0, 0],
      "zero state -> level1 row, no bonuses")
exact("B141_preview_max_xp", "get_difficulty_preview",
      [20, 20, INT_MAX, 999, 34, 3, 2, 7, 19, 3, 2, 5], "INT_MAX xp -> level 20 row + bonuses vs row1")
exact("B142_preview_override_maxlevel_10", "get_difficulty_preview",
      [10, 10, INT_MAX, 999, 24, 3, 1, 4, 9, 3, 1, 2], "override max level 10 -> row10")
exact("B143_preview_rule_alc_cap10", "get_difficulty_preview",
      [1, 20, 0, 300, 10, 0, 0, 2, 0, 0, 0, 0], "rule+0xf8 cap 10 clamps row1 AlcoholMax 15 -> 10")

# ---------------------------------------------------------------------------
# G. apply_level_row / add_battle_xp boundaries
# ---------------------------------------------------------------------------
fields("B144_apply_row6", "apply_level_row",
       {"state.alcohol_max": 20, "state.lp": 2, "state.max_lp": 2,
        "state.trick_count": 1, "state.hand_limit": 4,
        "state.soul_capacity": 4, "state.soul_variety": 7},
       "row6 core fields")
defect("B144_apply_row6", "apply_level_row", "M2",
       {"state.broadcast_flag": 1},
       "exe ApplyLevelRow sets +0x41a and broadcasts +0xb0 byte 1 even when called directly; port leaves broadcast_flag 0")
fields("B145_xp_zero_early_out_run8", "add_battle_xp",
       {"run_before": 8, "state.run_alcohol_consumed": 0, "state.total_xp": 10,
        "state.level": 1, "state.broadcast_flag": 1,
        "result.total_xp": 10, "result.effective_xp": None, "result.level": 1,
        "result.leveled_up": False, "result.level_up_params": [],
        "events": [["one_shot_flag_broadcast", True]]},
       "amount 0 early-out: run alcohol zeroed, one-shot fires because run was 8")
fields("B146_xp_negative_clamp_early_out", "add_battle_xp",
       {"run_before": 0, "state.run_alcohol_consumed": 0, "state.total_xp": 10,
        "state.level": 1, "state.broadcast_flag": 0,
        "result.total_xp": 10, "result.effective_xp": None, "result.level": 1,
        "result.leveled_up": False, "result.level_up_params": [], "events": []},
       "negative amount clamps to 0 early-out, run 0 -> no one-shot")
fields("B147_xp_negative_total_persist", "add_battle_xp",
       {"run_before": 0, "state.total_xp": -15, "state.level": 1,
        "state.broadcast_flag": 1, "result.total_xp": -15,
        "result.effective_xp": 0, "result.level": 1,
        "result.leveled_up": False, "result.level_up_params": []},
       "no lower clamp on raw total: -20+5=-15, effective XP clamps at 0, level stays 1")
fields("B148_xp_exact_level2", "add_battle_xp",
       {"state.total_xp": 30, "state.level": 2, "state.alcohol_max": 16,
        "state.hand_limit": 3, "state.trick_count": 0, "state.soul_capacity": 3,
        "state.soul_variety": 7, "state.lp": 0, "state.max_lp": 0,
        "state.broadcast_flag": 1, "state.run_alcohol_consumed": 0,
        "result.total_xp": 30, "result.effective_xp": 30, "result.level": 2,
        "result.leveled_up": True, "run_before": 0},
       "amount 30 reaches exact Normal level-2 threshold")
fields("B148_xp_exact_level2", "add_battle_xp",
       {"result.level_up_params": [["AlcoholMax", 15, 16], ["HandLimit", 2, 3]]},
       "row1->row2 diff emits only changed descriptors (AlcoholMax, HandLimit); LP/Trick unchanged",
       suffix="::params")
defect("B148_xp_exact_level2", "add_battle_xp", "M3",
       {"events": [["effective_xp_changed", 30], ["one_shot_flag_broadcast", True],
                   ["cached_alcohol_changed", [0, 16]], ["level_changed", [1, 2]]]},
       "exe order with harness default cached_alcohol_flag=0 (emulated 0x144e05570: 0x158, 0xb0, 0xa0, 0x148): +0x158 effective, +0xb0 one-shot (inside ApplyLevelRow), +0xa0 cached-alcohol {0,16}, +0x148 level; port put one_shot last, lacked cached state, and injected synthetic alcohol_max_changed")
fields("B149_xp_just_below_level2", "add_battle_xp",
       {"state.total_xp": 29, "state.level": 1, "state.alcohol_max": 0,
        "state.hand_limit": 0, "state.broadcast_flag": 1,
        "result.total_xp": 29, "result.effective_xp": 29, "result.level": 1,
        "result.leveled_up": False, "result.level_up_params": [],
        "events": [["effective_xp_changed", 29], ["one_shot_flag_broadcast", True]]},
       "29 < 30: no level-up, one-shot fires at end")
fields("B150_xp_intmax_saturate", "add_battle_xp",
       {"state.total_xp": INT_MAX, "state.level": 20, "state.lp": 3,
        "state.max_lp": 3, "state.alcohol_max": 34, "state.trick_count": 2,
        "state.hand_limit": 7, "state.soul_capacity": 7, "state.soul_variety": 13,
        "state.broadcast_flag": 1, "state.run_alcohol_consumed": 0,
        "result.total_xp": INT_MAX, "result.effective_xp": INT_MAX,
        "result.level": 20, "result.leveled_up": True, "run_before": 0},
       "INT_MAX+100 saturates at INT_MAX -> level 20 row20 LP carry 0->3")
fields("B150_xp_intmax_saturate", "add_battle_xp",
       {"result.level_up_params": [
           ["AlcoholMax", 15, 34], ["TrickCount", 0, 2],
           ["HandLimit", 2, 7], ["LP", 0, 3]]},
       "row1->row20 emits all four changed descriptors in table order", suffix="::params")

# ---------------------------------------------------------------------------
# H. skip / replay / cleared-round index / advance chain
# ---------------------------------------------------------------------------
exact("B151_skip_lookup_exact", "challenge_skip_lookup", 20, "pair [5,20] -> 20")
exact("B152_skip_lookup_missing", "challenge_skip_lookup", -1, "n=7 not in table -> -1")
fields("B153_advance_cleared_lt", "advance_cleared_round_index",
       {"cleared_round": 1, "win_count": 1, "round_wins": {"0": 1},
        "pending_win": 0, "pending_flag": False,
        "events": ["broadcast +0x110 {0,1}", "mark_dirty +0xb0"]},
       "cleared 0 < round 2: increment map/win_count/cleared, clear pending")
fields("B154_advance_cleared_eq_noop", "advance_cleared_round_index",
       {"cleared_round": 2, "win_count": 4, "round_wins": {},
        "pending_win": 0, "pending_flag": False, "events": []},
       "cleared == round: pending cleared, no increment/broadcast")
fields("B155_reset_cleared_round", "reset_cleared_round_index",
       {"cleared_round": 0, "win_count": 0, "round_wins": {},
        "events": ["mark_dirty +0xb0"]},
       "reset clears map/win_count/cleared, dirty broadcast only")
exact("B156_eval_win_exact", "evaluate_advance_condition", True, "win_count 5 == required 5")
exact("B157_eval_win_below", "evaluate_advance_condition", False, "win_count 4 < 5")
exact("B158_eval_extra_wins", "evaluate_advance_condition", True, "4 + extra 1 >= 5")
exact("B159_eval_disabled", "evaluate_advance_condition", False, "bEnabled false -> false")
exact("B160_eval_script_approval_missing", "evaluate_advance_condition", False, "script approval required, latch false")
exact("B161_eval_script_approval_set", "evaluate_advance_condition", True, "script approval latch set")
exact("B162_eval_key_missing", "evaluate_advance_condition", False, "required key K1 not owned")
exact("B163_eval_key_owned", "evaluate_advance_condition", True, "required key K1 owned")
exact("B164_final_cleared_true", "is_final_level_cleared", True, "current==max level and condition satisfied")
exact("B165_final_cleared_not_final", "is_final_level_cleared", False, "current 1 < max 2 -> false")
exact("B166_challenge_exact_fit", "can_advance_challenge_rounds", True,
      "win+1+n = 15+5 = 20 <= RequiredLevelWinCount 20; cost 20 <= 25")
exact("B167_challenge_over_required", "can_advance_challenge_rounds", False,
      "win+1+n = 16+5 = 21 > 20")
exact("B168_challenge_cost_too_high", "can_advance_challenge_rounds", False,
      "cost 20 > skip_resource 19")
exact("B169_challenge_cost_exact_resource", "can_advance_challenge_rounds", True,
      "cost 20 == skip_resource 20 allowed")
exact("B170_challenge_client", "can_advance_challenge_rounds", False, "client mode always false")
exact("B171_challenge_not_last_level", "can_advance_challenge_rounds", False,
      "current_level 4 != max level 5")


# Normalize level-up param elements to [field, old_value, new_value] while
# requiring the full descriptor payload keys to be present and non-empty.
for _c in CHECKS:
    if _c["check"] in ("B148_xp_exact_level2::params", "B150_xp_intmax_saturate::params"):
        _c["transform"] = "level_params"


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------
def get_path(obj: Any, path: str) -> Any:
    if path in ("__root__", ""):
        return obj
    cur = obj
    for part in path.split("."):
        name = part
        idx = None
        if "[" in part and part.endswith("]"):
            name, rest = part.split("[", 1)
            idx = int(rest[:-1])
        if name:
            if not isinstance(cur, dict) or name not in cur:
                return _MISSING
            cur = cur[name]
        if idx is not None:
            if not isinstance(cur, list) or idx >= len(cur) or idx < -len(cur):
                return _MISSING
            cur = cur[idx]
    return cur


class _Missing:
    def __repr__(self) -> str:
        return "<missing>"


_MISSING = _Missing()


def canon(v: Any) -> str:
    return json.dumps(v, sort_keys=True, ensure_ascii=False)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_actual(text: str) -> Tuple[Dict[str, Dict[str, Any]], List[str]]:
    by_id: Dict[str, Dict[str, Any]] = {}
    bad: List[str] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as exc:
            bad.append(f"line {lineno}: {exc}")
            continue
        rid = rec.get("id")
        if not isinstance(rid, str):
            bad.append(f"line {lineno}: missing id")
            continue
        by_id[rid] = rec
    return by_id, bad


def main(argv: Optional[List[str]] = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    repo_root = Path(__file__).resolve().parents[2]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vectors", default=str(repo_root / "analysis" / "parity" / "par03_boundary_vectors.json"))
    ap.add_argument("--harness", help="candidate dg_p16_agent5_scoring_conformance.exe")
    ap.add_argument("--actual", help="pre-captured harness JSONL stdout")
    ap.add_argument("--out", help="write JSON evidence here")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)

    vectors_path = Path(args.vectors)
    if not vectors_path.is_file():
        print(f"ERROR: vectors file not found: {vectors_path}", file=sys.stderr)
        return 2
    vectors_doc = json.loads(vectors_path.read_text(encoding="utf-8"))
    vec_list = vectors_doc.get("vectors")
    if not isinstance(vec_list, list) or not vec_list:
        print("ERROR: vectors array missing/empty", file=sys.stderr)
        return 2
    vector_runner: Dict[str, str] = {}
    for v in vec_list:
        vid = v["id"]
        if vid in vector_runner:
            print(f"ERROR: duplicate vector id {vid}", file=sys.stderr)
            return 2
        vector_runner[vid] = v["runner"]
    check_ids = [c["check"] for c in CHECKS]
    if len(check_ids) != len(set(check_ids)):
        dup = sorted({x for x in check_ids if check_ids.count(x) > 1})
        print(f"ERROR: duplicate check ids {dup}", file=sys.stderr)
        return 2

    harness_cmd: Optional[List[str]] = None
    actual_text = ""
    source = ""
    if args.actual:
        actual_path = Path(args.actual)
        actual_text = actual_path.read_text(encoding="utf-8")
        source = f"file:{actual_path} sha256:{sha256_file(actual_path)}"
    elif args.harness:
        harness = Path(args.harness)
        if not harness.is_file():
            print(f"ERROR: harness not found: {harness}", file=sys.stderr)
            return 2
        harness_cmd = [str(harness), "--vectors", str(vectors_path)]
        proc = subprocess.run(harness_cmd, capture_output=True)
        if proc.stderr:
            sys.stderr.write(proc.stderr.decode("utf-8", "replace"))
        if proc.returncode != 0:
            print(f"ERROR: harness exit {proc.returncode}", file=sys.stderr)
            return 2
        actual_text = proc.stdout.decode("utf-8", "replace")
        source = f"harness:{harness} rc:0 stdout_sha256:{hashlib.sha256(actual_text.encode('utf-8')).hexdigest()}"
    else:
        print("ERROR: pass --harness or --actual", file=sys.stderr)
        return 2

    actual_by_id, parse_errors = parse_actual(actual_text)

    results: List[Dict[str, Any]] = []
    mismatches: List[Dict[str, Any]] = []
    vectors_with_checks = {c["vector"] for c in CHECKS}
    missing_outputs = sorted(vid for vid in vector_runner if vid not in actual_by_id)
    uninspected = sorted(vid for vid in vector_runner if vid not in vectors_with_checks)
    unknown_check_vectors = sorted(vid for vid in vectors_with_checks if vid not in vector_runner)
    run_errors = {vid: rec.get("error") for vid, rec in actual_by_id.items() if "error" in rec}

    boundary_total = boundary_pass = boundary_fail = 0
    defect_total = defect_pass = defect_open = 0
    by_defect: Dict[str, Dict[str, int]] = {}

    for chk in CHECKS:
        vid = chk["vector"]
        rec = actual_by_id.get(vid)
        entry: Dict[str, Any] = {
            "check": chk["check"], "vector": vid, "runner": chk["runner"],
            "group": chk["group"], "defect": chk.get("defect"),
            "kind": chk["kind"], "note": chk["note"],
        }
        if rec is None or "output" not in rec:
            entry["status"] = "MISSING_OUTPUT"
            entry["error"] = None if rec is None else rec.get("error")
            mismatches.append(entry)
            ok = False
        else:
            actual_out = rec["output"]
            if vector_runner.get(vid) != chk["runner"]:
                entry["status"] = "RUNNER_MISMATCH"
                entry["expected_runner"] = chk["runner"]
                entry["vector_runner"] = vector_runner.get(vid)
                mismatches.append(entry)
                ok = False
            elif chk["kind"] == "exact":
                ok = canon(actual_out) == canon(chk["expected"])
                entry["expected"] = chk["expected"]
                entry["actual"] = actual_out
                entry["status"] = "PASS" if ok else "FAIL"
            else:
                subs = []
                ok = True
                for path, exp in chk["fields"].items():
                    act = get_path(actual_out, path)
                    if chk.get("transform") == "level_params" and act is not _MISSING:
                        req_keys = ("field", "old_value", "new_value", "parameter_name",
                                    "parameter_name_va", "display_key", "display_key_va",
                                    "display_fallback", "row_offset")
                        if isinstance(act, list) and all(
                                isinstance(e, dict) and all(
                                    k in e and e[k] is not None and e[k] != ""
                                    for k in req_keys) for e in act):
                            act = [[e["field"], e["old_value"], e["new_value"]] for e in act]
                        else:
                            act = _MISSING
                    this_ok = act is not _MISSING and canon(act) == canon(exp)
                    subs.append({"path": path, "expected": exp,
                                 "actual": None if act is _MISSING else act,
                                 "missing": act is _MISSING, "pass": this_ok})
                    ok = ok and this_ok
                entry["subchecks"] = subs
                entry["status"] = "PASS" if ok else "FAIL"
            if not ok:
                mismatches.append(entry)
        if chk["group"] == "boundary":
            boundary_total += 1
            if ok:
                boundary_pass += 1
            else:
                boundary_fail += 1
        else:
            label = chk.get("defect") or "UNLABELED"
            slot = by_defect.setdefault(label, {"total": 0, "pass": 0, "open": 0})
            defect_total += 1
            slot["total"] += 1
            if ok:
                defect_pass += 1
                slot["pass"] += 1
            else:
                defect_open += 1
                slot["open"] += 1
        results.append(entry)

    if parse_errors or missing_outputs or unknown_check_vectors or run_errors:
        verdict = "ERROR"
    elif boundary_fail > 0:
        verdict = "BOUNDARY_FAIL"
    elif defect_open > 0:
        verdict = "BOUNDARY_PASS_KNOWN_DEFECTS_OPEN"
    else:
        verdict = "BOUNDARY_PASS"

    report = {
        "schema": "dgps4.par03.boundary-audit.v1",
        "task": "par03",
        "row": "P03-D",
        "owner": "agent-60",
        "pinned_candidate": vectors_doc.get("pinned_candidate"),
        "original_exe_sha256": vectors_doc.get("original_exe_sha256"),
        "vectors_file": str(vectors_path),
        "vectors_sha256": sha256_file(vectors_path),
        "vector_count": len(vec_list),
        "actual_source": source,
        "harness_command": harness_cmd,
        "parse_errors": parse_errors,
        "missing_outputs": missing_outputs,
        "unknown_check_vectors": unknown_check_vectors,
        "run_errors": run_errors,
        "uninspected_vectors": uninspected,
        "summary": {
            "boundary_total": boundary_total,
            "boundary_passed": boundary_pass,
            "boundary_failed": boundary_fail,
            "defect_probes_total": defect_total,
            "defect_probes_fixed": defect_pass,
            "defect_probes_open": defect_open,
            "defect_by_class": by_defect,
            "checks_total": len(CHECKS),
            "mismatch_count": len(mismatches),
            "verdict": verdict,
        },
        "mismatches": mismatches,
        "checks": results,
    }

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    for entry in results:
        if args.verbose or entry["status"] != "PASS":
            tag = entry["status"]
            if entry["group"] == "defect":
                tag += f"[{entry.get('defect')}]"
            print(f"{tag:24s} {entry['check']}")
            if entry["status"] != "PASS":
                if "subchecks" in entry:
                    for s in entry["subchecks"]:
                        if not s["pass"]:
                            print(f"    {s['path']}: expected={canon(s['expected'])} actual="
                                  f"{'<missing>' if s['missing'] else canon(s['actual'])}")
                elif "expected" in entry:
                    print(f"    expected={canon(entry['expected'])} actual={canon(entry.get('actual'))}")
                if entry.get("error"):
                    print(f"    error={entry['error']}")
    print(f"vectors={len(vec_list)} checks={len(CHECKS)} "
          f"boundary={boundary_pass}/{boundary_total} pass ({boundary_fail} fail) "
          f"defect_probes_fixed={defect_pass}/{defect_total} open={defect_open} "
          f"verdict={verdict}")
    if by_defect:
        print("defect_by_class=" + canon(by_defect))
    if parse_errors:
        print(f"parse_errors={parse_errors}")
    if missing_outputs:
        print(f"missing_outputs={missing_outputs}")
    if unknown_check_vectors:
        print(f"unknown_check_vectors={unknown_check_vectors}")
    if uninspected:
        print(f"uninspected_vectors={uninspected}")
    return 0 if verdict in ("BOUNDARY_PASS", "BOUNDARY_PASS_KNOWN_DEFECTS_OPEN") else 1


if __name__ == "__main__":
    raise SystemExit(main())
