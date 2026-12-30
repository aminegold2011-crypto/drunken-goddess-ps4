#!/usr/bin/env python3
"""Deterministic probe/validator for the p42 scoring dossier.

Two jobs:
  1. Pure-Python reference models of the native formulas recovered from the
     original UE 5.8 shipping executable (see docs/rev/scoring_dossier.md).
     These are transcriptions of the observed x86-64 control flow, *not*
     clean-room guesses; every rule is exercised by hard-coded test vectors.
  2. Structural/coverage validation of analysis/rev/scoring_functions.json
     (H1-H10, U01-U20, unique function VAs, required fields) and, when the
     original executable is available, verification that the recorded
     function-entry bytes and SHA-256 match the shipping binary.

Usage:
  python tools/rev/p42_scoring_probe.py                 # vectors + dossier checks
  python tools/rev/p42_scoring_probe.py --json          # machine-readable summary
  python tools/rev/p42_scoring_probe.py --exe PATH      # + verify PE entry bytes
  python tools/rev/p42_scoring_probe.py --require-exe   # fail if exe unavailable

Exit status is non-zero if any vector, dossier check or (requested) exe check fails.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import struct
import sys

INT_MAX = 0x7FFFFFFF
INT_MIN = -0x80000000
FALLBACK_EXE = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DOSSIER = os.path.join(REPO_ROOT, "analysis", "rev", "scoring_functions.json")

# ---------------------------------------------------------------------------
# Data extracted from the cooked assets (analysis/gameplay/extracted/data)
# ---------------------------------------------------------------------------

# DT_PlayerLevelStatus rows 1..20: (XPToThisLevel, XPToThisLevelHard, AlcoholMax,
# TrickCount, HandLimit, LP, SoulCapacity, SoulVariety)
DT_LEVEL_ROWS = {
    1: (0, 0, 15, 0, 2, 0, 3, 7),
    2: (30, 33, 16, 0, 3, 0, 3, 7),
    3: (33, 38, 17, 0, 3, 1, 3, 7),
    4: (37, 44, 18, 0, 3, 1, 3, 7),
    5: (41, 50, 19, 0, 3, 1, 4, 7),
    6: (45, 57, 20, 1, 4, 2, 4, 7),
    7: (50, 64, 21, 1, 4, 2, 4, 7),
    8: (54, 71, 22, 1, 4, 2, 4, 10),
    9: (59, 79, 23, 1, 4, 2, 4, 10),
    10: (64, 87, 24, 1, 4, 3, 5, 10),
    11: (69, 96, 25, 1, 5, 3, 5, 10),
    12: (75, 105, 26, 1, 5, 3, 5, 10),
    13: (80, 114, 27, 1, 5, 3, 5, 10),
    14: (86, 124, 28, 1, 5, 3, 5, 10),
    15: (92, 134, 29, 2, 5, 3, 6, 13),
    16: (98, 145, 30, 2, 6, 3, 6, 13),
    17: (105, 156, 31, 2, 6, 3, 6, 13),
    18: (111, 167, 32, 2, 6, 3, 6, 13),
    19: (118, 179, 33, 2, 6, 3, 6, 13),
    20: (125, 191, 34, 2, 7, 3, 7, 13),
}
ROW_FIELDS = ("XPToThisLevel", "XPToThisLevelHard", "AlcoholMax", "TrickCount",
              "HandLimit", "LP", "SoulCapacity", "SoulVariety")

CUM_NORMAL = [0, 30, 63, 100, 141, 186, 236, 290, 349, 413, 482, 557, 637,
              723, 815, 913, 1018, 1129, 1247, 1372]
CUM_HARD = [0, 33, 71, 115, 165, 222, 286, 357, 436, 523, 619, 724, 838, 962,
            1096, 1241, 1397, 1564, 1743, 1934]

# RankRequiredAlcohol arrays from DA_SkillItemV2_0001..0010 and their modes.
TRICK_RANKS = {
    1: ([1, 13, 25, 37], "Absolute"),
    2: ([2, 14, 26, 38], "Absolute"),
    3: ([2, 14, 26, 38], "Absolute"),
    4: ([10, 22, 34, 46], "Absolute"),
    5: ([10, 22, 34, 46], "Absolute"),
    6: ([2, 14, 26, 38], "Absolute"),
    7: ([1, 13, 25, 37], "Absolute"),
    8: ([2, 14, 26, 38], "Absolute"),
    9: ([-4, -3, -2, -1], "OffsetFromAlcoholMax"),
    10: ([2, 14, 26, 38], "Absolute"),
}


# ---------------------------------------------------------------------------
# Pure reference models transcribed from the native disassembly
# ---------------------------------------------------------------------------

def clamp_int(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def is_finite_f32(v):
    """C _finite(float): False for NaN and +/-Inf."""
    return not (math.isnan(v) or math.isinf(v))


def valid_multiplier(v):
    """Native pattern: (finite(v) && v >= 0) ? v : 1.0."""
    if v is None or not is_finite_f32(v) or v < 0.0:
        return 1.0
    return float(v)


def get_difficulty(demo_build, has_rule, rule_field_120, level_index, saved_difficulty):
    """0x144e0aad0 GetDifficulty.
    Shipping exe 0x144480680 is `xor al,al; ret` so demo_build is always False."""
    if demo_build:
        return 0
    if has_rule and rule_field_120 > 1 and level_index == rule_field_120:
        return 1
    return 1 if saved_difficulty else 0


def effective_total_xp(total_xp, difficulty, hard_xp_multiplier, demo_build=False):
    """0x144e07f00 internal GetEffectiveTotalXP(difficulty); also 0x144e0ad70 wrapper.
    floor(clamp(max(total_xp,0) * multiplier, 0, INT_MAX))."""
    if demo_build:
        difficulty = 0
    raw = total_xp if total_xp > 0 else 0
    mult = hard_xp_multiplier if difficulty == 1 else 1.0
    mult = valid_multiplier(mult)
    val = math.floor(raw * mult)  # roundpd imm=1 = floor, then cvttsd2si
    return clamp_int(val, 0, INT_MAX)


def cumulative_xp_table(difficulty, max_level, demo_build=False, rows=None):
    """0x144e0a7b0 GetCumulativeXPTable. Returns list indexed 0..max_level-1.
    Hard column is used only when difficulty==1 and the hard value is >= 0."""
    rows = DT_LEVEL_ROWS if rows is None else rows
    if demo_build:
        difficulty = 0
    out = []
    acc = 0
    for lvl in range(1, max_level + 1):
        row = rows.get(lvl)
        if row is None:
            break
        val = row[1] if (difficulty == 1 and row[1] >= 0) else row[0]
        acc = clamp_int(acc + val, INT_MIN, INT_MAX * 2)  # 32-bit wraparound not modelled
        out.append(acc)
    return out


def max_player_level(dt_present, table_count, override, demo_build=False):
    """0x144e0b670 GetMaxPlayerLevel.
    table_count default 20 when DataTable missing; clamped >= 1;
    rule override used when >= 1 and clamped to table_count (min)."""
    base = table_count if dt_present else 20
    base = max(base, 1)
    if override is not None and override >= 1:
        return min(override, base)
    return base


def calc_level_for_xp(xp, difficulty, max_level, rows=None, dt_present=True,
                      demo_build=False):
    """0x144e07fb0 CalcLevelForXP (faithful transcription).

    Missing DataTable -> 1. Demo forces difficulty 0. The loop sums the per-row
    values (row+0x8 XPToThisLevel, or row+0xc XPToThisLevelHard when
    difficulty==1 and hard>=0) -- NOT the prefix-summed cumulative table.
    If xp < running sum: return max(level-1, 1). Row lookup failure or loop end
    returns max_level.
    """
    if not dt_present:
        return 1
    if demo_build:
        difficulty = 0
    if max_level < 1:
        return 1
    source = DT_LEVEL_ROWS if rows is None else rows
    acc = 0
    for level in range(1, max_level + 1):
        row = source.get(level)
        if row is None:
            return max_level
        val = row[1] if (difficulty == 1 and row[1] >= 0) else row[0]
        acc += val
        if xp < acc:
            return max(level - 1, 1)
    return max_level


def apply_level_row(row, rule_max_alcohol=None):
    """0x144e05e50 ApplyLevelRow (observed field writes, row tuple order above)."""
    xp, xph, alcohol, trick, hand, lp, soulcap, soulvar = row
    max_alcohol = INT_MAX if rule_max_alcohol is None else max(0, rule_max_alcohol)
    return {
        "MaxAlcohol": max(0, min(max_alcohol, alcohol)),
        "MaxLP": lp,
        "LP": lp,
        "TrickCount": clamp_int(trick, 0, 5),
        "HandLimit": max(hand, 0),
        "SoulCapacity": soulcap,
        "SoulVariety": soulvar,
    }


def level_up_lp(old_lp, old_max_lp, new_max_lp):
    """AddBattleXP LP adjustment: clamp(oldLP + max(0, newMaxLP - oldMaxLP), 0, newMaxLP)."""
    gain = new_max_lp - old_max_lp
    if gain < 0:
        gain = 0
    return clamp_int(old_lp + gain, 0, new_max_lp)


def build_preview(level, max_level, total_xp, coin, alcohol_max, lp, trick_count,
                  hand_limit, row1, rule_max_alcohol=None, rule_max_level=None):
    """0x144e0abb0 GetDifficultyPreview (core fields + four bonus deltas)."""
    if not isinstance(row1, dict):
        # tuple (XP, XPHard, AlcoholMax, TrickCount, HandLimit, LP, ...)
        base = apply_level_row(row1, rule_max_alcohol)
        row1 = {"AlcoholMax": row1[2], "TrickCount": row1[3],
                "HandLimit": base["HandLimit"], "LP": row1[5]}
    cap = INT_MAX if rule_max_alcohol is None else rule_max_alcohol
    eff_alcohol = clamp_int(alcohol_max, 0, max(0, min(cap, INT_MAX)))
    base_alcohol = clamp_int(row1["AlcoholMax"], 0, cap)
    base_trick = row1["TrickCount"]          # row+0x14
    base_hand = max(row1["HandLimit"], 0)    # row+0x18
    base_lp = row1["LP"]                     # row+0x1c
    # GetDifficultyPreview uses the row for the computed level for base fields and
    # re-reads level-1 row for the four delta fields.
    return {
        "Level": max(1, min(level, max_level)),
        "MaxLevel": max_level,
        "EffectiveTotalXP": total_xp,
        "Coin": coin,
        "AlcoholMax": eff_alcohol,
        "LP": lp,
        "InitialHandCount": trick_count,
        "HandLimit": max(hand_limit, 0),
        "AlcoholMaxBonus": max(0, eff_alcohol - base_alcohol),
        "LPBonus": max(0, lp - base_lp),
        "InitialHandCountBonus": max(0, trick_count - base_trick),
        "HandLimitBonus": max(0, max(hand_limit, 0) - base_hand),
    }


def calc_drink_deck_bonus(drinks, mult_gain=1.0, mult_fam=1.0):
    """0x144decde0 CalcDrinkDeckBonus. drinks: iterable of (alcohol, is_special).
    OutSumAlcohol=sum(alcohol); OutSpecial=count(special);
    OutSame=max multiplicity of an alcohol value;
    base=sum+5*special; same==2 -> floor(base*1.5); same==3 -> base*2 (int);
    if base<=0 -> 0; out=floor(base*valid(mult_gain)*valid(mult_fam)) clamped [0,INT_MAX]."""
    total = 0
    special = 0
    counts = {}
    for alcohol, is_special in drinks:
        if alcohol is None:
            continue
        total += alcohol
        if is_special:
            special += 1
        counts[alcohol] = counts.get(alcohol, 0) + 1
    same = max(counts.values()) if counts else 0
    base = total + 5 * special
    if same == 2:
        base = math.floor(base * 1.5)
    elif same == 3:
        base = base * 2
    if base <= 0:
        return 0, total, special, same
    value = math.floor(base * valid_multiplier(mult_gain) * valid_multiplier(mult_fam))
    return clamp_int(value, 0, INT_MAX), total, special, same


def is_fam_overkill(current, max_alcohol, margin, guard_byte, present=True):
    """0x144df26b0 IsFamOverkill.
    excess = max(0, current - max); margin = rule ? max(1, rule+0xec) : 10;
    guard = byte[playerStatus+0x120] != 0; result = present && excess >= margin && !guard."""
    if not present:
        return False
    excess = current - max_alcohol
    if excess < 0:
        excess = 0
    m = max(1, margin) if margin is not None else 10
    return excess >= m and not guard_byte


def calc_victory_coin_reward(level_multiplier, fam_alcohol, player_alcohol, overkill,
                             excess, per_alcohol, gain_mult, fam_gain_mult,
                             level_asset_present=True):
    """0x144ded2b0 CalcVictoryCoinReward -> 0x144deb5f0 ApplyCoinGainedMultiplier.
    level fallback 2 when level/asset null; per_alcohol fallback 5 when rule null and
    clamped >= 0; margin/overkill predicate handled by is_fam_overkill."""
    lm = level_multiplier if level_asset_present else 2
    total = lm * ((fam_alcohol or 0) + (player_alcohol or 0))
    if overkill:
        pa = 5 if per_alcohol is None else max(per_alcohol, 0)
        total += excess * pa
    reward = int(max(0.0, min(float(INT_MAX), math.floor(float(total)))))
    if reward <= 0:
        return 0
    value = math.floor(reward * valid_multiplier(gain_mult) * valid_multiplier(fam_gain_mult))
    return clamp_int(value, 0, INT_MAX)


def make_signed_number_text(value, leading_space):
    """0x144e57270 MakeSignedNumberText: format '{0}{1}{2}' = prefix, sign, |value|."""
    prefix = " " if leading_space else ""
    sign = "+" if value >= 0 else "-"
    digits = str(abs(value))
    return prefix + sign + digits


def set_coin_clamped(value, max_coins=None):
    """0x144e12820 coin clamp/store helper (no multipliers)."""
    cap = INT_MAX if max_coins is None else max_coins
    v = min(value, cap)
    return v if v > 0 else 0


def rank_thresholds(thresholds, mode="Absolute", alcohol_max=0):
    """0x144dcfc10 threshold-array builder (array path, exercised by all 10
    shipped DA_SkillItemV2 assets).

    Four int32 thresholds are filled:
      idx_i = min(count-1, i)  (first entry always arr[0]; count>=1)
      value = arr[idx_i] (+ alcohol_max when mode == OffsetFromAlcoholMax and
              alcohol_max > 0), negative clamped to 0, then cumulative max with
              the previous threshold.
    The no-array / percentage fallback branch (0x144dcfc28..0x144dcfc86) is not
    exercised by shipped assets (all have RankRequiredAlcohol arrays)."""
    count = len(thresholds)
    if count == 0:
        return None
    out = []
    prev = 0
    for i in range(4):
        idx = min(count - 1, i)
        t = thresholds[idx]
        if mode == "OffsetFromAlcoholMax":
            t = t + alcohol_max if alcohol_max > 0 else 0
        if t < 0:
            t = 0
        if t < prev:
            t = prev
        prev = t
        out.append(t)
    return out


def rank_candidates_by_threshold(alcohol, thresholds):
    """Plain comparison used ONLY to name trigger points in the dossier.
    Native GetEffectiveTrickRank 0x144dce5f0 additionally scales thresholds by
    component fields [rbp+0x47c]/[rbp+0x488] and helper 0x144dce9d0's result,
    so this helper is not a claim about the exact effective rank formula."""
    n = 0
    for i, t in enumerate(thresholds):
        if alcohol >= t:
            n = i
    return n


def board_count_up_play_rate(count_up_length, change_end_time, effect_duration):
    """WB_MainGame_Board_Score CountUpPlayRate formula (@1166..@1560)."""
    if change_end_time <= 0.0 or effect_duration <= 0.0 or count_up_length <= 0:
        return 1.0
    inner = (effect_duration / float(count_up_length)) / change_end_time
    if not is_finite_f32(inner) or inner == 0.0:
        return 1.0
    return 1.0 / inner


def coin_step(goal, current):
    """WB_Coin Step = max(1, (abs(Goal-Current) + 24) / 25) integer division (@209..@335)."""
    return max(1, (abs(goal - current) + 24) // 25)


def coin_tick(current, goal):
    """WB_Coin tick (@2431..@2595): Current = Clamp(Goal, Current-Step, Current+Step)."""
    step = coin_step(goal, current)
    return clamp_int(goal, current - step, current + step)


# ---------------------------------------------------------------------------
# Test vectors (hand-computed expectations from the native disassembly)
# ---------------------------------------------------------------------------

def run_vectors():
    results = []

    def check(name, got, want):
        ok = got == want
        results.append({"name": name, "got": got, "want": want, "ok": ok})

    # --- U01/H1 cumulative XP table ---
    check("cum_normal_20", cumulative_xp_table(0, 20), CUM_NORMAL)
    check("cum_hard_20", cumulative_xp_table(1, 20), CUM_HARD)
    check("cum_demo_forces_normal", cumulative_xp_table(1, 20, demo_build=True), CUM_NORMAL)
    synth = {1: (0, -5, 0, 0, 0, 0, 0, 0), 2: (10, -1, 0, 0, 0, 0, 0, 0)}
    check("cum_hard_negative_falls_back_normal",
          cumulative_xp_table(1, 2, rows=synth), [0, 10])
    check("cum_length_is_max_level", len(cumulative_xp_table(0, 5)), 5)

    # --- U02/H2 max level + CalcLevelForXP ---
    check("maxlevel_dt_table_count", max_player_level(True, 20, None), 20)
    check("maxlevel_no_dt_default_20", max_player_level(False, 0, None), 20)
    check("maxlevel_override_clamped_to_table", max_player_level(True, 20, 50), 20)
    check("maxlevel_override_used_when_smaller", max_player_level(True, 20, 5), 5)
    check("maxlevel_override_ignored_below_1", max_player_level(True, 20, 0), 20)
    check("maxlevel_table_count_clamped_min_1", max_player_level(True, 0, None), 1)
    def lvl(xp, diff=0, max_level=20):
        return calc_level_for_xp(xp, diff, max_level)
    check("level_xp_negative", lvl(-5), 1)
    check("level_xp_0", lvl(0), 1)
    check("level_xp_29", lvl(29), 1)
    check("level_xp_30", lvl(30), 2)
    check("level_xp_62", lvl(62), 2)
    check("level_xp_63", lvl(63), 3)
    check("level_xp_100", lvl(100), 4)
    check("level_xp_1371", lvl(1371), 19)
    check("level_xp_1372", lvl(1372), 20)
    check("level_xp_huge_caps_max", lvl(99999), 20)
    check("level_hard_xp_30_still_level1", lvl(30, 1), 1)
    check("level_hard_xp_33", lvl(33, 1), 2)
    check("level_hard_xp_71", lvl(71, 1), 3)
    check("level_override_max5_at_141", lvl(141, 0, 5), 5)
    check("level_override_max5_at_140", lvl(140, 0, 5), 4)
    check("level_demo_forces_normal_table", lvl(71, 1, 20) if not True else
          calc_level_for_xp(71, 1, 20, demo_build=True), 3)

    # --- U03/H3 effective total XP (XPMultiplier applied on read; floor) ---
    check("effxp_normal_no_mult", effective_total_xp(100, 0, 2.5), 100)
    check("effxp_hard_1.5", effective_total_xp(100, 1, 1.5), 150)
    check("effxp_hard_1.25_floor", effective_total_xp(101, 1, 1.25), 126)
    check("effxp_negative_total_clamped_0", effective_total_xp(-50, 1, 1.5), 0)
    check("effxp_negative_mult_fallback_1", effective_total_xp(100, 1, -3.0), 100)
    check("effxp_inf_mult_fallback_1", effective_total_xp(100, 1, float("inf")), 100)
    check("effxp_nan_mult_fallback_1", effective_total_xp(100, 1, float("nan")), 100)
    check("effxp_clamp_int_max", effective_total_xp(2000000000, 1, 2.0), INT_MAX)
    check("effxp_demo_forces_normal", effective_total_xp(100, 1, 2.0, demo_build=True), 100)

    # --- U05/H5 ApplyLevelRow + LP ---
    lvl1 = apply_level_row(DT_LEVEL_ROWS[1])
    check("levelrow_lvl1_maxlp_0", lvl1["MaxLP"], 0)
    check("levelrow_lvl1_lp_0", lvl1["LP"], 0)
    check("levelrow_lvl1_handlimit_2", lvl1["HandLimit"], 2)
    lvl3 = apply_level_row(DT_LEVEL_ROWS[3], rule_max_alcohol=None)
    check("levelrow_lvl3_lp_1", lvl3["LP"], 1)
    lvl3_cap = apply_level_row((0, 0, 17, 0, 3, 1, 3, 7), rule_max_alcohol=16)
    check("levelrow_alcohol_clamped_by_rule", lvl3_cap["MaxAlcohol"], 16)
    lvl_tr_clamp = apply_level_row((0, 0, 17, 9, -4, 1, 3, 7))
    check("levelrow_trick_clamped_5_hand_min0", (lvl_tr_clamp["TrickCount"], lvl_tr_clamp["HandLimit"]), (5, 0))
    check("lp_gain_levelup_0_to_1", level_up_lp(0, 0, 1), 1)
    check("lp_gain_levelup_diff_2", level_up_lp(1, 1, 3), 3)
    check("lp_loss_when_max_drops", level_up_lp(3, 3, 1), 1)
    check("lp_no_negative", level_up_lp(0, 0, 1), 1)
    check("lp_stays_zero_when_max_zero", level_up_lp(0, 0, 0), 0)

    # --- U06 difficulty preview ---
    r1 = apply_level_row(DT_LEVEL_ROWS[1])
    l1 = apply_level_row(DT_LEVEL_ROWS[1])
    r3 = apply_level_row(DT_LEVEL_ROWS[3])
    pv = build_preview(3, 20, 70, 120, r3["MaxAlcohol"], r3["LP"], r3["TrickCount"],
                       r3["HandLimit"], DT_LEVEL_ROWS[1])
    check("preview_lvl3_alcohol_max", pv["AlcoholMax"], 17)
    check("preview_lvl3_lp", pv["LP"], 1)
    check("preview_lvl3_initial_hand", pv["InitialHandCount"], 0)
    check("preview_lvl3_hand_limit", pv["HandLimit"], 3)
    check("preview_bonus_alcohol", pv["AlcoholMaxBonus"], 2)
    check("preview_bonus_lp", pv["LPBonus"], 1)
    check("preview_bonus_trick", pv["InitialHandCountBonus"], 0)
    check("preview_bonus_hand_limit", pv["HandLimitBonus"], 1)
    pv_cap = build_preview(20, 20, 2000, 5, 34, 3, 2, 7, DT_LEVEL_ROWS[1], rule_max_alcohol=30)
    check("preview_alcohol_capped_by_rule", pv_cap["AlcoholMax"], 30)
    check("preview_alcohol_bonus_vs_lvl1", pv_cap["AlcoholMaxBonus"], 15)
    check("preview_hand_limit_bonus_lvl20", pv_cap["HandLimitBonus"], 5)
    check("preview_level_clamped_to_max", build_preview(25, 20, 0, 0, 15, 0, 0, 2, DT_LEVEL_ROWS[1])["Level"], 20)

    # --- U08/H7 victory coin reward + multipliers ---
    check("coin_reward_base_no_overkill",
          calc_victory_coin_reward(2, 12, 20, False, 0, 5, 1.5, 1.25), 120)
    check("coin_reward_with_overkill_excess",
          calc_victory_coin_reward(2, 12, 20, True, 15, 5, 1.5, 1.25), 260)
    check("coin_reward_overkill_excess_minus_clamped",
          calc_victory_coin_reward(2, 10, 10, True, 15, 5, 1.0, 1.0), 115)
    check("coin_reward_no_overkill_ignores_excess",
          calc_victory_coin_reward(2, 10, 10, False, 15, 5, 1.0, 1.0), 40)
    check("coin_reward_level_fallback_2",
          calc_victory_coin_reward(50, 3, 4, False, 0, 5, 1.0, 1.0, level_asset_present=False), 14)
    check("coin_reward_rule_null_per_alcohol_fallback_5",
          calc_victory_coin_reward(2, 10, 10, True, 3, None, 1.0, 1.0), 55)
    check("coin_reward_negative_per_alcohol_clamped_0",
          calc_victory_coin_reward(2, 10, 10, True, 3, -7, 1.0, 1.0), 40)
    check("coin_reward_invalid_mults_fallback_1",
          calc_victory_coin_reward(2, 10, 10, False, 0, 5, float("nan"), -1.0), 40)
    check("coin_reward_zero_short_circuits",
          calc_victory_coin_reward(0, 10, 10, False, 0, 5, 1.5, 1.5), 0)
    check("coin_reward_clamp_int_max",
          calc_victory_coin_reward(2000000000, 2, 2, False, 0, 5, 2.0, 2.0), INT_MAX)
    # Floor, not round-to-even: 2*11=22 base, *1.25*1.25 = 34.375 -> 34
    check("coin_reward_floor_not_round",
          calc_victory_coin_reward(2, 11, 0, False, 0, 5, 1.25, 1.25), 34)

    # --- U10/H9 overkill predicate ---
    check("overkill_exactly_margin_true", is_fam_overkill(110, 100, 10, 0), True)
    check("overkill_below_margin_false", is_fam_overkill(109, 100, 10, 0), False)
    check("overkill_guard_byte_blocks", is_fam_overkill(120, 100, 10, 1), False)
    check("overkill_margin_min_1", is_fam_overkill(101, 100, 0, 0), True)
    check("overkill_margin_fallback_10_when_rule_null", is_fam_overkill(109, 100, None, 0), False)
    check("overkill_margin_fallback_10_equality", is_fam_overkill(110, 100, None, 0), True)
    check("overkill_absent_components_false", is_fam_overkill(110, 100, 10, 0, present=False), False)

    # --- U09/H8 CalcDrinkDeckBonus ---
    check("deck_two_same_floor_40", calc_drink_deck_bonus([(7, False), (7, False), (8, True)]),
          (40, 22, 1, 2))
    check("deck_three_same_double", calc_drink_deck_bonus([(5, True), (5, True), (5, True)]),
          (60, 15, 3, 3))
    check("deck_mixed_no_type_bonus", calc_drink_deck_bonus([(4, False), (5, True), (6, False)]),
          (20, 15, 1, 1))
    check("deck_empty_zero", calc_drink_deck_bonus([]), (0, 0, 0, 0))
    check("deck_null_drink_skipped", calc_drink_deck_bonus([(None, False), (10, False), (10, False)]),
          (30, 20, 0, 2))
    check("deck_multipliers_floor",
          calc_drink_deck_bonus([(10, False), (10, False)], 1.25, 1.0), (37, 20, 0, 2))
    check("deck_invalid_mult_fallback",
          calc_drink_deck_bonus([(10, False), (10, False)], -2.0, float("inf")), (30, 20, 0, 2))
    check("deck_single_special_type1_no_multiplier",
          calc_drink_deck_bonus([(0, True)]), (5, 0, 1, 1))

    # --- U18 signed number text ---
    check("signed_zero_plus0", make_signed_number_text(0, False), "+0")
    check("signed_zero_space_plus0", make_signed_number_text(0, True), " +0")
    check("signed_positive", make_signed_number_text(28, True), " +28")
    check("signed_positive_no_space", make_signed_number_text(28, False), "+28")
    check("signed_negative", make_signed_number_text(-7, False), "-7")
    check("signed_negative_space", make_signed_number_text(-7, True), " -7")
    check("signed_int_min", make_signed_number_text(INT_MIN, False), "-2147483648")

    # --- U08 AddCoinHelper 0x144e12820 clamp (rule MaxCoins at +0xe4, INT_MAX fallback) ---
    check("addcoin_clamp_rule_maxcoins", set_coin_clamped(1500, 999), 999)
    check("addcoin_clamp_negative_0", set_coin_clamped(-5, 999), 0)
    check("addcoin_normal", set_coin_clamped(500, 999), 500)
    check("addcoin_exact_cap", set_coin_clamped(999, 999), 999)
    check("addcoin_rule_null_intmax", set_coin_clamped(2000000000, None), 2000000000)
    check("addcoin_above_intmax_clamps", set_coin_clamped(3000000000, None), INT_MAX)

    # --- U19 trick ranks: 0x144dcfc10 threshold-array builder (shipped assets) ---
    check("rank_thresh_skill1_absolute", rank_thresholds(TRICK_RANKS[1][0]), [1, 13, 25, 37])
    check("rank_thresh_skill2_absolute", rank_thresholds(TRICK_RANKS[2][0]), [2, 14, 26, 38])
    check("rank_thresh_skill4_absolute", rank_thresholds(TRICK_RANKS[4][0]), [10, 22, 34, 46])
    check("rank_thresh_skill9_at_alcoholmax16",
          rank_thresholds(TRICK_RANKS[9][0], "OffsetFromAlcoholMax", 16), [12, 13, 14, 15])
    check("rank_thresh_skill9_at_alcoholmax0", rank_thresholds(TRICK_RANKS[9][0], "OffsetFromAlcoholMax", 0),
          [0, 0, 0, 0])
    check("rank_thresh_offset_clamped_zero",
          rank_thresholds(TRICK_RANKS[9][0], "OffsetFromAlcoholMax", 2), [0, 0, 0, 1])
    check("rank_thresh_negative_entry_clamped_zero",
          rank_thresholds([-5, 4, -1, 8]), [0, 4, 4, 8])
    check("rank_thresh_cumulative_max", rank_thresholds([5, 2, 3, 1]), [5, 5, 5, 5])
    check("rank_thresh_short_array_clamped", rank_thresholds([7, 9]), [7, 9, 9, 9])
    check("rank_thresh_empty_array_none", rank_thresholds([]), None)
    check("rank_trigger_skill1_plain_compare",
          [rank_candidates_by_threshold(a, rank_thresholds(TRICK_RANKS[1][0]))
           for a in (0, 1, 12, 13, 25, 37)], [0, 0, 0, 1, 2, 3])
    check("rank_trigger_skill4_plain_compare",
          rank_candidates_by_threshold(46, rank_thresholds(TRICK_RANKS[4][0])), 3)
    # CalcLevelForXP hard table, missing DT & missing-row paths
    check("level_hard_diff_33_again", calc_level_for_xp(33, 1, 20), 2)
    check("level_missing_table_returns_1",
          calc_level_for_xp(100, 0, 20, dt_present=False), 1)
    check("level_missing_row_returns_max",
          calc_level_for_xp(10, 0, 5, rows={1: DT_LEVEL_ROWS[1]}), 5)

    # --- U12 WB_Coin step/tick ---
    check("coin_step_equal", coin_step(0, 0), 1)
    check("coin_step_1", coin_step(1, 0), 1)
    check("coin_step_25", coin_step(25, 0), 1)
    check("coin_step_26", coin_step(26, 0), 2)
    check("coin_step_250", coin_step(250, 0), 10)
    check("coin_tick_gain_start", coin_tick(0, 100), 4)
    check("coin_tick_gain_mid", coin_tick(4, 100), 8)
    check("coin_tick_gain_last", coin_tick(96, 100), 97)
    check("coin_tick_reach_goal_clamped", coin_tick(99, 100), 100)
    check("coin_tick_loss", coin_tick(100, 0), 96)
    check("coin_tick_at_goal", coin_tick(5, 5), 5)

    # --- U13 board count-up play rate algebra ---
    check("playrate_10x0.5_over_2.5", board_count_up_play_rate(10, 0.5, 2.5), 2.0)
    check("playrate_20x1_over_2", board_count_up_play_rate(20, 1.0, 2.0), 10.0)
    check("playrate_nonpositive_duration_fallback", board_count_up_play_rate(10, 0.5, 0.0), 1.0)
    check("playrate_nonpositive_endtime_fallback", board_count_up_play_rate(10, 0.0, 2.5), 1.0)
    check("playrate_zero_length_fallback", board_count_up_play_rate(0, 0.5, 2.5), 1.0)

    # --- H6/GetDifficulty ---
    check("difficulty_demo_false_never_0", get_difficulty(True, True, 5, 5, 1), 0)
    check("difficulty_rule_gate_match_hard", get_difficulty(False, True, 5, 5, 0), 1)
    check("difficulty_rule_gate_nomatch_saved", get_difficulty(False, True, 5, 4, 1), 1)
    check("difficulty_rule_gate_nomatch_saved0", get_difficulty(False, True, 5, 4, 0), 0)
    check("difficulty_rule_gate_le1_saved1", get_difficulty(False, True, 1, 1, 1), 1)
    check("difficulty_no_rule_saved0", get_difficulty(False, False, 99, 99, 0), 0)

    return results


# ---------------------------------------------------------------------------
# PE / exe verification (stdlib only)
# ---------------------------------------------------------------------------

def parse_pe(path):
    with open(path, "rb") as fh:
        data = fh.read()
    sha = hashlib.sha256(data).hexdigest()
    if data[:2] != b"MZ":
        raise ValueError("not a PE file (missing MZ)")
    pe_off = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe_off:pe_off + 4] != b"PE\0\0":
        raise ValueError("not a PE file (missing PE signature)")
    machine, nsec, timestamp = struct.unpack_from("<HHI", data, pe_off + 4)
    opt_size = struct.unpack_from("<H", data, pe_off + 20)[0]
    opt = pe_off + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    image_base = struct.unpack_from("<Q", data, opt + 24)[0]
    entry_rva = struct.unpack_from("<I", data, opt + 16)[0]
    sections = []
    sec_off = opt + opt_size
    for i in range(nsec):
        o = sec_off + 40 * i
        name = data[o:o + 8].rstrip(b"\0").decode("ascii", "replace")
        vsize, vaddr, raw_size, raw_ptr = struct.unpack_from("<IIII", data, o + 8)
        chars = struct.unpack_from("<I", data, o + 36)[0]
        sections.append({"name": name, "va": image_base + vaddr, "vsize": vsize,
                         "raw_ptr": raw_ptr, "raw_size": raw_size, "chars": chars})
    return {
        "path": path, "size": len(data), "sha256": sha, "machine": machine,
        "timestamp": timestamp, "image_base": image_base,
        "entry_va": image_base + entry_rva, "sections": sections, "data": data,
    }


def read_va(pe, va, n):
    for s in pe["sections"]:
        if s["va"] <= va < s["va"] + max(s["vsize"], s["raw_size"]):
            off = s["raw_ptr"] + (va - s["va"])
            return pe["data"][off:off + n]
    return None


def verify_dossier_against_exe(dossier, exe_path):
    errors = []
    notes = []
    pe = parse_pe(exe_path)
    src = dossier["source_of_truth"]
    if pe["sha256"] != src["exe_sha256"]:
        errors.append("exe sha256 mismatch: %s != %s" % (pe["sha256"], src["exe_sha256"]))
    if pe["size"] != src["exe_size"]:
        errors.append("exe size mismatch: %d != %d" % (pe["size"], src["exe_size"]))
    matched = 0
    total = 0
    for fn in dossier["functions"]:
        total += 1
        va = int(fn["va"], 16)
        raw = read_va(pe, va, len(fn["entry_bytes_hex"]) // 2)
        if raw is None:
            errors.append("function %s VA %s is not mapped in any PE section" % (fn["id"], fn["va"]))
            continue
        if raw.hex() != fn["entry_bytes_hex"]:
            errors.append("entry bytes mismatch for %s (%s): got %s want %s" % (
                fn["id"], fn["va"], raw.hex(), fn["entry_bytes_hex"]))
            continue
        matched += 1
    notes.append("exe sha256=%s size=%d" % (pe["sha256"], pe["size"]))
    notes.append("function entry-byte matches: %d/%d" % (matched, total))
    notes.append("image_base=0x%x entry_va=0x%x sections=%d" % (
        pe["image_base"], pe["entry_va"], len(pe["sections"])))
    return matched, total, notes, errors


# ---------------------------------------------------------------------------
# Dossier structural/coverage validation
# ---------------------------------------------------------------------------

REQUIRED_HYPOTHESES = ["H%d" % i for i in range(1, 11)]
REQUIRED_UNRESOLVED = ["U%02d" % i for i in range(1, 21)]
ALLOWED_H_STATUS = {
    "confirmed", "resolved", "resolved_formula", "resolved_with_residual",
    "partially_resolved", "blocked", "refuted",
}
ALLOWED_U_STATUS = {
    "resolved", "resolved_core", "partially_resolved", "blocked", "refuted",
}
REQUIRED_FUNC_KEYS = ("id", "name", "va", "confidence", "pseudocode", "entry_bytes_hex")


def validate_dossier(dossier):
    errors = []
    warnings = []

    def need(cond, msg):
        if not cond:
            errors.append(msg)

    for key in ("schema", "task", "agent", "generated_at", "source_of_truth",
                "functions", "hypotheses", "unresolved", "ui_bytecode", "blockers"):
        need(key in dossier, "missing top-level key %r" % key)
    if errors:
        return errors, warnings

    need(dossier["task"] == "p42", "task must be 'p42'")
    src = dossier["source_of_truth"]
    for key in ("exe_path_windows", "exe_size", "exe_sha256", "recovery_method"):
        need(key in src, "source_of_truth missing %r" % key)
    need(isinstance(src.get("exe_size"), int) and src["exe_size"] > 0, "bad exe_size")
    need(isinstance(src.get("exe_sha256"), str) and len(src["exe_sha256"]) == 64,
         "exe_sha256 must be 64 hex chars")

    funcs = dossier["functions"]
    need(isinstance(funcs, list) and len(funcs) >= 20, "expected >= 20 recovered functions")
    seen_ids, seen_vas = set(), set()
    for i, fn in enumerate(funcs):
        for key in REQUIRED_FUNC_KEYS:
            need(key in fn and fn[key] not in (None, ""), "function[%d] missing %r" % (i, key))
        fid = fn.get("id", "?")
        need(fid not in seen_ids, "duplicate function id %r" % fid)
        seen_ids.add(fid)
        va = fn.get("va", "")
        need(isinstance(va, str) and va.startswith("0x"), "function %s bad va %r" % (fid, va))
        need(va not in seen_vas, "duplicate function va %s" % va)
        seen_vas.add(va)
        need(fn.get("confidence") in ("high", "medium", "low"), "function %s bad confidence" % fid)
        try:
            int(va, 16)
        except Exception:
            errors.append("function %s va not hex: %r" % (fid, va))
        eb = fn.get("entry_bytes_hex", "")
        need(isinstance(eb, str) and len(eb) >= 16 and all(c in "0123456789abcdef" for c in eb),
             "function %s entry_bytes_hex malformed" % fid)
        need(isinstance(fn.get("pseudocode"), str) and len(fn["pseudocode"]) >= 40,
             "function %s pseudocode too short" % fid)

    hyps = dossier["hypotheses"]
    need(isinstance(hyps, list), "hypotheses must be list")
    hmap = {}
    for h in hyps:
        hid = h.get("id")
        need(hid not in hmap, "duplicate hypothesis %r" % hid)
        hmap[hid] = h
        need(h.get("status") in ALLOWED_H_STATUS, "hypothesis %r bad status %r" % (hid, h.get("status")))
        for key in ("topic", "resolution", "evidence", "confidence"):
            need(h.get(key) not in (None, "", []), "hypothesis %r missing %r" % (hid, key))
    for hid in REQUIRED_HYPOTHESES:
        need(hid in hmap, "missing hypothesis %s" % hid)

    unresolved = dossier["unresolved"]
    need(isinstance(unresolved, list), "unresolved must be list")
    umap = {}
    for u in unresolved:
        uid = u.get("id")
        need(uid not in umap, "duplicate unresolved id %r" % uid)
        umap[uid] = u
        need(u.get("status") in ALLOWED_U_STATUS, "unresolved %r bad status %r" % (uid, u.get("status")))
        for key in ("topic", "resolution", "evidence"):
            need(u.get(key) not in (None, "", []), "unresolved %r missing %r" % (uid, key))
        if u.get("status") in ("blocked", "partially_resolved", "resolved_core"):
            need(u.get("remaining") or u.get("blocker"),
                 "unresolved %r needs remaining/blocker text" % uid)
            need(u.get("next_probe"), "unresolved %r needs next_probe" % uid)
        need(isinstance(u.get("vector_refs", []), list), "unresolved %r vector_refs must be list" % uid)
    for uid in REQUIRED_UNRESOLVED:
        need(uid in umap, "missing unresolved item %s" % uid)

    need(isinstance(dossier["ui_bytecode"], list) and len(dossier["ui_bytecode"]) >= 5,
         "expected >= 5 UI bytecode entries")
    for i, ui in enumerate(dossier["ui_bytecode"]):
        for key in ("widget", "finding", "anchors", "confidence"):
            need(key in ui and ui[key] not in (None, "", []),
                 "ui_bytecode[%d] missing %r" % (i, key))

    need(isinstance(dossier["blockers"], list) and len(dossier["blockers"]) >= 1,
         "expected explicit blockers list")
    for i, b in enumerate(dossier["blockers"]):
        for key in ("id", "summary", "next_probe"):
            need(b.get(key) not in (None, ""), "blockers[%d] missing %r" % (i, key))

    # Every vector_refs entry must exist as a vector name in run_vectors()
    vector_names = {v["name"] for v in run_vectors()}
    for u in unresolved:
        for ref in u.get("vector_refs", []):
            if ref not in vector_names:
                errors.append("unresolved %s references unknown vector %r" % (u.get("id"), ref))

    # Coverage sanity: unresolved statuses should be represented in blockers.
    blocked = [u["id"] for u in unresolved if u.get("status") == "blocked"]
    if blocked and not dossier["blockers"]:
        warnings.append("blocked items without blocker entries: %s" % blocked)
    return errors, warnings


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="print a JSON summary")
    ap.add_argument("--exe", default=None, help="path to shipping executable")
    ap.add_argument("--require-exe", action="store_true", help="fail unless exe verification runs")
    ap.add_argument("--dossier", default=DOSSIER, help="path to scoring_functions.json")
    args = ap.parse_args(argv)

    summary = {"tool": "p42_scoring_probe", "vectors": {}, "dossier": {}, "exe": {}}
    failures = 0

    # 1. Formula vectors
    vec = run_vectors()
    failed = [v for v in vec if not v["ok"]]
    summary["vectors"] = {"total": len(vec), "passed": len(vec) - len(failed), "failed": len(failed)}
    failures += len(failed)

    # 2. Dossier validation
    dossier = None
    try:
        with open(args.dossier, "r", encoding="utf-8") as fh:
            dossier = json.load(fh)
        derr, dwarn = validate_dossier(dossier)
        summary["dossier"] = {"path": args.dossier, "errors": derr, "warnings": dwarn}
        failures += len(derr)
    except Exception as exc:
        summary["dossier"] = {"path": args.dossier, "errors": ["load/validate failed: %s" % exc],
                              "warnings": []}
        failures += 1

    # 3. Optional exe verification
    exe_path = args.exe or FALLBACK_EXE
    if args.require_exe and not os.path.isfile(exe_path):
        summary["exe"] = {"path": exe_path, "status": "required_but_missing"}
        failures += 1
    elif dossier is not None and os.path.isfile(exe_path):
        try:
            matched, total, notes, xerr = verify_dossier_against_exe(dossier, exe_path)
            summary["exe"] = {"path": exe_path, "status": "verified", "entry_matches": matched,
                              "entry_total": total, "notes": notes, "errors": xerr}
            failures += len(xerr)
        except Exception as exc:
            summary["exe"] = {"path": exe_path, "status": "error", "errors": [str(exc)]}
            failures += 1
    else:
        summary["exe"] = {"path": exe_path, "status": "skipped (exe not available)"}

    summary["ok"] = failures == 0
    summary["failures"] = failures
    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        print("vectors: %d/%d passed" % (len(vec) - len(failed), len(vec)))
        for v in failed:
            print("  FAIL vector %s: got=%r want=%r" % (v["name"], v["got"], v["want"]))
        d = summary["dossier"]
        print("dossier: %s" % d.get("path"))
        print("  errors: %d, warnings: %d" % (len(d.get("errors", [])), len(d.get("warnings", []))))
        for e in d.get("errors", []):
            print("  ERROR: %s" % e)
        for w in d.get("warnings", []):
            print("  WARN: %s" % w)
        ex = summary["exe"]
        print("exe: %s" % ex.get("status"))
        for n in ex.get("notes", []):
            print("  %s" % n)
        for e in ex.get("errors", []):
            print("  ERROR: %s" % e)
        print("RESULT: %s" % ("PASS" if summary["ok"] else "FAIL"))
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
