#!/usr/bin/env python3
"""p86 helper (agent-38): independent edge/tie/rounding scoring vectors.

Generates a deterministic supplemental vector corpus for the recovered p07
scoring/result model (`tools/gameplay/p07_scoring_model.py`) focused on the
p86 acceptance edges: exact ties, floor/trunc/half-even rounding, int32/int64
boundaries, float32 multiplier fallbacks and session-controller transition
edges.  Expected outputs are computed by the committed p07 reference model
through `tools/gameplay/p07_vectors.py::RUNNERS`; the C++ runtime is exercised
independently through `dg_p16_agent5_scoring_conformance --extra-vectors ...`
and compared by `tools/gameplay/p16_agent5_scoring_conformance.py`.

The committed corpus lives at `analysis/gameplay/p86_agent38_edge_vectors.json`.

Usage:
  python tools/gameplay/p86_agent38_edge_vectors.py --write
  python tools/gameplay/p86_agent38_edge_vectors.py --check
  python tools/gameplay/p86_agent38_edge_vectors.py --print-summary
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_GAMEPLAY = REPO_ROOT / "tools" / "gameplay"
if str(TOOLS_GAMEPLAY) not in sys.path:
    sys.path.insert(0, str(TOOLS_GAMEPLAY))

import p07_scoring_model as m  # noqa: E402
import p07_vectors as pv  # noqa: E402

OUT_REL = Path("analysis/gameplay/p86_agent38_edge_vectors.json")
SCHEMA = "dgps4.gameplay.p86_agent38_edge_vectors.v1"

INT_MAX = 2147483647
INT_MIN = -2147483648


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _v(case_id: str, units: List[str], runner: str, inputs: Dict[str, Any]) -> Dict[str, Any]:
    if runner not in pv.RUNNERS:
        raise KeyError(f"unknown runner {runner}")
    expected = pv.canonical(pv.RUNNERS[runner](json.loads(json.dumps(inputs))))
    return {
        "id": case_id,
        "units": units,
        "runner": runner,
        "inputs": inputs,
        "expected": expected,
    }


def _row(xp: int, xp_hard: int, alc: int = 10, trick: int = 0, hand: int = 2,
         lp: int = 0, cap: int = 1, variety: int = 1) -> Dict[str, int]:
    return {
        "XPToThisLevel": xp, "XPToThisLevelHard": xp_hard, "AlcoholMax": alc,
        "TrickCount": trick, "HandLimit": hand, "LP": lp,
        "SoulCapacity": cap, "SoulVariety": variety,
    }


def _state(**kw: Any) -> Dict[str, Any]:
    return {k: v for k, v in kw.items()}


def build_vectors() -> List[Dict[str, Any]]:
    v: List[Dict[str, Any]] = []

    # ------------------------------------------------------------------
    # A. ApplyCoinGainedMultiplier: floor rounding, float32 fallbacks, bounds
    # ------------------------------------------------------------------
    A = ["P86_EDGE_ROUNDING"]
    v += [
        _v("A38_R01_mult_half_tie_1", A, "apply_coin_gained_multiplier",
           {"reward": 1, "mult_a": 0.5, "mult_b": 1.0}),
        _v("A38_R02_mult_half_tie_3", A, "apply_coin_gained_multiplier",
           {"reward": 3, "mult_a": 0.5, "mult_b": 1.0}),
        _v("A38_R03_mult_quarters_7", A, "apply_coin_gained_multiplier",
           {"reward": 7, "mult_a": 0.5, "mult_b": 0.5}),
        _v("A38_R04_mult_f32_1p005", A, "apply_coin_gained_multiplier",
           {"reward": 100, "mult_a": 1.005, "mult_b": 1.0}),
        _v("A38_R05_mult_f32_below_one", A, "apply_coin_gained_multiplier",
           {"reward": 1, "mult_a": 0.99999994, "mult_b": 1.0}),
        _v("A38_R06_mult_f32_just_below_half", A, "apply_coin_gained_multiplier",
           {"reward": 2, "mult_a": 0.49999997, "mult_b": 1.0}),
        _v("A38_R07_mult_zero_reward", A, "apply_coin_gained_multiplier",
           {"reward": 0, "mult_a": 2.0, "mult_b": 2.0}),
        _v("A38_R08_mult_negative_reward", A, "apply_coin_gained_multiplier",
           {"reward": -5, "mult_a": 2.0, "mult_b": 2.0}),
        _v("A38_R09_mult_zero_factor_allowed", A, "apply_coin_gained_multiplier",
           {"reward": 10, "mult_a": 0.0, "mult_b": 2.0}),
        _v("A38_R10_mult_negative_fallback", A, "apply_coin_gained_multiplier",
           {"reward": 10, "mult_a": -1.0, "mult_b": 2.0}),
        _v("A38_R11_mult_nan_fallback", A, "apply_coin_gained_multiplier",
           {"reward": 10, "mult_a": "nan", "mult_b": 2.0}),
        _v("A38_R12_mult_inf_fallback", A, "apply_coin_gained_multiplier",
           {"reward": 10, "mult_a": "inf", "mult_b": 2.0}),
        _v("A38_R13_mult_clamp_int_max", A, "apply_coin_gained_multiplier",
           {"reward": INT_MAX, "mult_a": 2.0, "mult_b": 2.0}),
        _v("A38_R14_mult_point3_pair_5", A, "apply_coin_gained_multiplier",
           {"reward": 5, "mult_a": 0.3, "mult_b": 0.3}),
        _v("A38_R15_mult_point3_pair_12", A, "apply_coin_gained_multiplier",
           {"reward": 12, "mult_a": 0.3, "mult_b": 0.3}),
    ]

    # ------------------------------------------------------------------
    # B. CalcDrinkDeckBonus: same==2 trunc(*1.5), same==3 wrap, specials
    # ------------------------------------------------------------------
    B = ["P86_EDGE_ROUNDING"]
    def comp(alc: int, special: int = 0) -> Dict[str, int]:
        return {"alcohol": alc, "is_special": special}
    v += [
        _v("A38_D01_same2_even_base", B, "calc_drink_deck_bonus",
           {"components": [comp(3), comp(3)]}),
        _v("A38_D02_same2_odd_trunc_7p5", B, "calc_drink_deck_bonus",
           {"components": [comp(2), comp(2), comp(1)]}),
        _v("A38_D03_same2_base1_trunc_1p5", B, "calc_drink_deck_bonus",
           {"components": [comp(0), comp(0), comp(1)]}),
        _v("A38_D04_same2_negative_clamp0", B, "calc_drink_deck_bonus",
           {"components": [comp(-3), comp(-3)]}),
        _v("A38_D05_same3_double", B, "calc_drink_deck_bonus",
           {"components": [comp(4), comp(4), comp(4)]}),
        _v("A38_D06_same4_no_double", B, "calc_drink_deck_bonus",
           {"components": [comp(4), comp(4), comp(4), comp(4)]}),
        _v("A38_D07_same2_with_specials", B, "calc_drink_deck_bonus",
           {"components": [comp(5), comp(5), comp(2, 1)]}),
        _v("A38_D08_same2_two_specials", B, "calc_drink_deck_bonus",
           {"components": [comp(2, 1), comp(2, 1)]}),
        _v("A38_D09_same3_wrap_to_zero", B, "calc_drink_deck_bonus",
           {"components": [comp(715827882), comp(715827882), comp(715827882)]}),
        _v("A38_D10_sum_wrap_int_min", B, "calc_drink_deck_bonus",
           {"components": [comp(INT_MAX), comp(1)]}),
        _v("A38_D11_none_components_skipped", B, "calc_drink_deck_bonus",
           {"components": [None, comp(5), None, comp(5, 1)]}),
        _v("A38_D12_mult_half_floor", B, "calc_drink_deck_bonus",
           {"components": [comp(3), comp(3)], "mult_a": 0.5, "mult_b": 1.0}),
        _v("A38_D13_mult_quarter_floor", B, "calc_drink_deck_bonus",
           {"components": [comp(3), comp(3)], "mult_a": 0.5, "mult_b": 0.5}),
        _v("A38_D14_mult_nan_fallback", B, "calc_drink_deck_bonus",
           {"components": [comp(3), comp(3)], "mult_a": "nan", "mult_b": 2.0}),
        _v("A38_D15_empty_components", B, "calc_drink_deck_bonus",
           {"components": []}),
        _v("A38_D16_negative_specials_base", B, "calc_drink_deck_bonus",
           {"components": [comp(-2), comp(-2, 1), comp(-2, 1)]}),
    ]

    # ------------------------------------------------------------------
    # C. CalcVictoryCoinReward: overkill margin tie, multiplier bounds
    # ------------------------------------------------------------------
    C = ["P86_EDGE_OVERKILL"]
    fam = lambda alc, mx: {"alcohol": alc, "alcohol_max": mx}
    pstat0 = {"byte_0x120": 0}
    pstat1 = {"byte_0x120": 1}
    v += [
        _v("A38_V01_overkill_exact_margin_10", C, "calc_victory_coin_reward",
           {"fam": fam(24, 14), "level_multiplier": None, "player_status": pstat0}),
        _v("A38_V02_overkill_below_margin_9", C, "calc_victory_coin_reward",
           {"fam": fam(23, 14), "level_multiplier": None, "player_status": pstat0}),
        _v("A38_V03_overkill_blocked_flag", C, "calc_victory_coin_reward",
           {"fam": fam(24, 14), "level_multiplier": None, "player_status": pstat1}),
        _v("A38_V04_overkill_no_player_status", C, "calc_victory_coin_reward",
           {"fam": fam(24, 14), "level_multiplier": None}),
        _v("A38_V05_margin_zero_clamped_to_1", C, "calc_victory_coin_reward",
           {"fam": fam(15, 14), "level_multiplier": 2, "player_status": pstat0,
            "rule": {"0xEC": 0}}),
        _v("A38_V06_margin_negative_clamped_to_1", C, "calc_victory_coin_reward",
           {"fam": fam(15, 14), "level_multiplier": 2, "player_status": pstat0,
            "rule": {"0xEC": -5}}),
        _v("A38_V07_per_alcohol_negative_zero", C, "calc_victory_coin_reward",
           {"fam": fam(30, 14), "level_multiplier": 2, "player_status": pstat0,
            "rule": {"0xF0": -3}}),
        _v("A38_V08_per_alcohol_zero", C, "calc_victory_coin_reward",
           {"fam": fam(30, 14), "level_multiplier": 2, "player_status": pstat0,
            "rule": {"0xF0": 0}}),
        _v("A38_V09_player_plus_fam_sum", C, "calc_victory_coin_reward",
           {"fam": fam(10, 14), "player": {"alcohol": 5}, "level_multiplier": 3,
            "player_status": pstat0}),
        _v("A38_V10_negative_alcohol_sum_clamp0", C, "calc_victory_coin_reward",
           {"fam": fam(-5, 14), "player": {"alcohol": 2}, "level_multiplier": 2,
            "player_status": pstat0}),
        _v("A38_V11_level_multiplier_zero", C, "calc_victory_coin_reward",
           {"fam": fam(20, 14), "level_multiplier": 0, "player_status": pstat0}),
        _v("A38_V12_level_multiplier_negative", C, "calc_victory_coin_reward",
           {"fam": fam(20, 14), "level_multiplier": -7, "player_status": pstat0}),
        _v("A38_V13_level_multiplier_int_max_clamp", C, "calc_victory_coin_reward",
           {"fam": fam(2, 14), "level_multiplier": INT_MAX, "player_status": pstat0}),
        _v("A38_V14_alcohol_sum_int32_wrap", C, "calc_victory_coin_reward",
           {"fam": fam(INT_MAX, 14), "player": {"alcohol": 1}, "level_multiplier": 2,
            "player_status": pstat0}),
        _v("A38_V15_mult_fraction_half_quarter", C, "calc_victory_coin_reward",
           {"fam": fam(24, 14), "level_multiplier": None, "player_status": pstat0,
            "mult_a": 0.5, "mult_b": 0.5}),
        _v("A38_V16_mult_nan_fallback", C, "calc_victory_coin_reward",
           {"fam": fam(24, 14), "level_multiplier": None, "player_status": pstat0,
            "mult_a": "nan", "mult_b": 2.0}),
        _v("A38_V17_rule_null_defaults", C, "calc_victory_coin_reward",
           {"fam": fam(30, 14), "level_multiplier": None, "player_status": pstat0,
            "rule": "null"}),
        _v("A38_V18_fam_null_player_only", C, "calc_victory_coin_reward",
           {"fam": None, "player": {"alcohol": 9}, "level_multiplier": 2,
            "player_status": pstat0}),
    ]

    # ------------------------------------------------------------------
    # D. IsFamOverkill / GetExcessAlcohol wrap and margin ties
    # ------------------------------------------------------------------
    D = ["P86_EDGE_OVERKILL"]
    v += [
        _v("A38_O01_excess_exact_margin_true", D, "is_fam_overkill",
           {"fam": fam(24, 14), "player_status": pstat0}),
        _v("A38_O02_excess_margin_minus1_false", D, "is_fam_overkill",
           {"fam": fam(23, 14), "player_status": pstat0}),
        _v("A38_O03_excess_zero_false", D, "is_fam_overkill",
           {"fam": fam(14, 14), "player_status": pstat0}),
        _v("A38_O04_status_byte_nonzero_false", D, "is_fam_overkill",
           {"fam": fam(40, 14), "player_status": pstat1}),
        _v("A38_O05_rule_margin_negative_clamp1", D, "is_fam_overkill",
           {"fam": fam(15, 14), "player_status": pstat0, "rule": {"0xEC": -9}}),
        _v("A38_O06_rule_null_margin10", D, "is_fam_overkill",
           {"fam": fam(24, 14), "player_status": pstat0, "rule": "null"}),
        _v("A38_O07_excess_wrap_int_min_minus_int_max", D, "is_fam_overkill",
           {"fam": fam(INT_MIN, INT_MAX), "player_status": pstat0}),
        _v("A38_O08_excess_wrap_rule_margin1_true", D, "is_fam_overkill",
           {"fam": fam(INT_MIN, INT_MAX), "player_status": pstat0, "rule": {"0xEC": 1}}),
        _v("A38_O09_get_excess_wrap", D, "get_excess_alcohol",
           {"fam": fam(INT_MIN, INT_MAX)}),
        _v("A38_O10_get_excess_negative_clamped", D, "get_excess_alcohol",
           {"fam": fam(5, 14)}),
        _v("A38_O11_get_excess_null", D, "get_excess_alcohol", {"fam": None}),
    ]

    # ------------------------------------------------------------------
    # E. Level / XP boundaries: exact ties, hard fallback, overrides
    # ------------------------------------------------------------------
    E = ["P86_EDGE_TIES"]
    rows = pv.ROWS
    # Derive cumulative normal/hard thresholds for the first 4 levels.
    for diff, label in ((0, "normal"), (1, "hard")):
        acc = 0
        for lvl in range(1, min(4, len(rows)) + 1):
            row = rows[lvl - 1]
            inc = row["XPToThisLevelHard"] if (diff == 1 and row["XPToThisLevelHard"] >= 0) else row["XPToThisLevel"]
            acc += inc
            for off, tag in ((-1, "minus1"), (0, "exact"), (1, "plus1")):
                xp = max(0, acc + off) if off < 0 else acc + off
                v.append(_v(
                    f"A38_L{label[0].upper()}{lvl}_{tag}_{xp}",
                    E, "calc_level_for_xp",
                    {"xp": xp, "difficulty": diff}))
    v += [
        _v("A38_L_neg_xp_normal", E, "calc_level_for_xp", {"xp": -1, "difficulty": 0}),
        _v("A38_L_neg_xp_hard", E, "calc_level_for_xp", {"xp": -1, "difficulty": 1}),
        _v("A38_L_int_max_xp", E, "calc_level_for_xp", {"xp": INT_MAX, "difficulty": 0}),
        _v("A38_L_rows_null", E, "calc_level_for_xp", {"xp": 100, "difficulty": 0, "rows": "null"}),
        _v("A38_L_rows_empty", E, "calc_level_for_xp", {"xp": 100, "difficulty": 0, "rows": []}),
        _v("A38_L_hard_neg_falls_back_normal", E, "calc_level_for_xp",
           {"xp": 10, "difficulty": 1,
            "rows": [_row(0, 0), _row(10, -1), _row(20, 30)]}),
        _v("A38_L_override_1", E, "calc_level_for_xp",
           {"xp": 500, "difficulty": 0, "rule": {"0x180": 1}}),
        _v("A38_L_override_3", E, "calc_level_for_xp",
           {"xp": 500, "difficulty": 0, "rule": {"0x180": 3}}),
        _v("A38_L_override_0_ignored", E, "calc_level_for_xp",
           {"xp": 500, "difficulty": 0, "rule": {"0x180": 0}}),
        _v("A38_L_override_neg_ignored", E, "calc_level_for_xp",
           {"xp": 500, "difficulty": 0, "rule": {"0x180": -2}}),
        _v("A38_L_override_gt_rows", E, "calc_level_for_xp",
           {"xp": 500, "difficulty": 0, "rule": {"0x180": 100}}),
        _v("A38_L_cum_table_normal", E, "cumulative_xp_table", {"difficulty": 0}),
        _v("A38_L_cum_table_hard", E, "cumulative_xp_table", {"difficulty": 1}),
        _v("A38_L_cum_table_hard_neg_fallback", E, "cumulative_xp_table",
           {"difficulty": 1, "rows": [_row(0, 0), _row(10, -1), _row(20, 30)]}),
        _v("A38_L_cum_table_rows_null", E, "cumulative_xp_table",
           {"difficulty": 0, "rows": "null"}),
        _v("A38_L_max_level_rows_null", E, "max_player_level", {"rows": "null"}),
        _v("A38_L_max_level_rows_empty", E, "max_player_level", {"rows": []}),
        _v("A38_L_max_level_override", E, "max_player_level", {"rule": {"0x180": 4}}),
    ]

    F = ["P86_EDGE_ROUNDING"]
    v += [
        _v("A38_X01_eff_neg_xp_clamp0", F, "effective_total_xp",
           {"total_xp": -10, "difficulty": 0}),
        _v("A38_X02_eff_normal_ignores_mult", F, "effective_total_xp",
           {"total_xp": 99, "difficulty": 0, "rule": {"0x84": 1.5}}),
        _v("A38_X03_eff_hard_1p5", F, "effective_total_xp",
           {"total_xp": 99, "difficulty": 1, "rule": {"0x84": 1.5}}),
        _v("A38_X04_eff_hard_1p25_floor", F, "effective_total_xp",
           {"total_xp": 99, "difficulty": 1, "rule": {"0x84": 1.25}}),
        _v("A38_X05_eff_hard_0_mult_allowed", F, "effective_total_xp",
           {"total_xp": 99, "difficulty": 1, "rule": {"0x84": 0.0}}),
        _v("A38_X06_eff_hard_neg_fallback", F, "effective_total_xp",
           {"total_xp": 99, "difficulty": 1, "rule": {"0x84": -2.0}}),
        _v("A38_X07_eff_hard_tiny_positive_floor0", F, "effective_total_xp",
           {"total_xp": 99, "difficulty": 1, "rule": {"0x84": 1e-09}}),
        _v("A38_X08_eff_int_max_clamp", F, "effective_total_xp",
           {"total_xp": INT_MAX, "difficulty": 1, "rule": {"0x84": 2.0}}),
        _v("A38_X09_eff_rule_null", F, "effective_total_xp",
           {"total_xp": 99, "difficulty": 1, "rule": "null"}),
        _v("A38_X10_eff_f32_precision_floor", F, "effective_total_xp",
           {"total_xp": 16777217, "difficulty": 1, "rule": {"0x84": 1.0}}),
    ]

    # ------------------------------------------------------------------
    # G. AddBattleXP: early-out, clamp, negative raw, LP carry, hard
    # ------------------------------------------------------------------
    G = ["P86_EDGE_BOUNDS"]
    v += [
        _v("A38_B01_early_out_zero_run_flag", G, "add_battle_xp",
           {"state": _state(total_xp=10, run_alcohol_consumed=5, broadcast_flag=0),
            "amount": 0}),
        _v("A38_B02_early_out_negative_amount", G, "add_battle_xp",
           {"state": _state(total_xp=10, run_alcohol_consumed=5, broadcast_flag=1),
            "amount": -50}),
        _v("A38_B03_early_out_rows_null", G, "add_battle_xp",
           {"state": _state(total_xp=10, run_alcohol_consumed=0), "amount": 50,
            "rows": "null"}),
        _v("A38_B04_zero_xp_keeps_total", G, "add_battle_xp",
           {"state": _state(total_xp=10, level=1, broadcast_flag=0), "amount": 0}),
        _v("A38_B05_sum_clamp_int_max", G, "add_battle_xp",
           {"state": _state(total_xp=INT_MAX - 5, level=1), "amount": 100}),
        _v("A38_B06_negative_total_plus_amount", G, "add_battle_xp",
           {"state": _state(total_xp=-100, level=1), "amount": 50}),
        _v("A38_B07_hard_1p5_mult_level_up", G, "add_battle_xp",
           {"state": _state(total_xp=0, level=1, difficulty=1), "amount": 20,
            "rule": {"0x84": 1.5}}),
        _v("A38_B08_hard_0_mult_no_level_up", G, "add_battle_xp",
           {"state": _state(total_xp=0, level=1, difficulty=1), "amount": 1000,
            "rule": {"0x84": 0.0}}),
        _v("A38_B09_final_level_forces_hard", G, "add_battle_xp",
           {"state": _state(total_xp=0, level=1, difficulty=0, current_game_level=5),
            "amount": 20, "rule": {"0x84": 1.5}}),
        _v("A38_B10_lp_carry_old_max_greater", G, "add_battle_xp",
           {"state": _state(total_xp=0, level=1, lp=10, max_lp=20),
            "amount": 30, "rows": [_row(0, 0, lp=5), _row(30, 30, lp=8)]}),
        _v("A38_B11_lp_carry_negative_old_lp", G, "add_battle_xp",
           {"state": _state(total_xp=0, level=1, lp=-3, max_lp=5),
            "amount": 30, "rows": [_row(0, 0, lp=5), _row(30, 30, lp=9)]}),
        _v("A38_B12_skip_multiple_levels", G, "add_battle_xp",
           {"state": _state(total_xp=0, level=1), "amount": 500}),
        _v("A38_B13_amount_zero_keeps_flag", G, "add_battle_xp",
           {"state": _state(total_xp=10, level=1, broadcast_flag=0,
                            run_alcohol_consumed=0), "amount": 0}),
    ]

    # ------------------------------------------------------------------
    # H. Signed number text bounds / grouping
    # ------------------------------------------------------------------
    H = ["P86_EDGE_BOUNDS"]
    for val, tag in ((0, "zero"), (-1, "neg1"), (999, "999"), (1000, "1000"),
                     (-999, "neg999"), (-1000, "neg1000"), (INT_MIN, "int_min"),
                     (INT_MAX, "int_max")):
        v.append(_v(f"A38_S_{tag}_plain", H, "make_signed_number_text",
                    {"value": val, "leading_space": False}))
        v.append(_v(f"A38_S_{tag}_space", H, "make_signed_number_text",
                    {"value": val, "leading_space": True}))

    # ------------------------------------------------------------------
    # I. WB_Coin step/tick: ceil(diff/25) ties at multiples of 25
    # ------------------------------------------------------------------
    I = ["P86_EDGE_TIES"]
    for cur, goal in ((0, 24), (0, 25), (0, 26), (0, 49), (0, 50), (0, 51),
                      (0, 74), (0, 75), (0, 76), (100, 100), (100, 101),
                      (100, 99), (1000, 0), (0, 1000), (-50, 50)):
        v.append(_v(f"A38_C_step_{cur}_{goal}", I, "wb_coin_step",
                    {"current": cur, "goal": goal}))
    for cur, goal, steps in ((0, 100, 30), (0, 1000, 100), (1000, 0, 100),
                             (50, 50, 5), (0, 26, 5), (100, 97, 3)):
        v.append(_v(f"A38_C_tick_{cur}_{goal}_{steps}", I, "wb_coin_tick_sequence",
                    {"current": cur, "goal": goal, "steps": steps}))

    # ------------------------------------------------------------------
    # J. Coins: AddCoin/SetCoin clamp, cap, no-op, COIN_ZERO
    # ------------------------------------------------------------------
    J = ["P86_EDGE_BOUNDS"]
    v += [
        _v("A38_K01_add_overflow_clamp_cap", J, "add_coin",
           {"state": _state(coin=900), "delta": INT_MAX}),
        _v("A38_K02_add_underflow_clamp0", J, "add_coin",
           {"state": _state(coin=5), "delta": INT_MIN}),
        _v("A38_K03_add_to_zero_coin_zero_event", J, "add_coin",
           {"state": _state(coin=5, broadcast_flag=0), "delta": -5}),
        _v("A38_K04_add_same_no_events", J, "add_coin",
           {"state": _state(coin=5, broadcast_flag=0), "delta": 0}),
        _v("A38_K05_add_cap_zero", J, "add_coin",
           {"state": _state(coin=0), "delta": 10, "rule": {"0xE4": 0}}),
        _v("A38_K06_add_cap_negative", J, "add_coin",
           {"state": _state(coin=3), "delta": 10, "rule": {"0xE4": -1}}),
        _v("A38_K07_add_negative_coin_state", J, "add_coin",
           {"state": _state(coin=-10), "delta": 15}),
        _v("A38_K08_set_negative_clamp0", J, "set_coin",
           {"state": _state(coin=7), "value": -100}),
        _v("A38_K09_set_above_cap", J, "set_coin",
           {"state": _state(coin=7), "value": 5000}),
        _v("A38_K10_set_same_noop", J, "set_coin",
           {"state": _state(coin=7, broadcast_flag=0), "value": 7}),
        _v("A38_K11_add_broadcast_gain_false", J, "add_coin",
           {"state": _state(coin=0), "delta": 10, "broadcast_gain": False}),
        _v("A38_K12_add_int_max_coin_state_wrap", J, "add_coin",
           {"state": _state(coin=INT_MAX), "delta": 1, "rule": "null"}),
    ]

    # ------------------------------------------------------------------
    # K. ApplyLevelRow clamping boundaries
    # ------------------------------------------------------------------
    K = ["P86_EDGE_BOUNDS"]
    v += [
        _v("A38_P01_apply_level_row_caps", K, "apply_level_row",
           {"state": _state(alcohol_max=0), "row": _row(0, 0, alc=500, trick=9,
                                                          hand=-3, lp=-2, cap=-1, variety=-4)}),
        _v("A38_P02_apply_level_row_neg_alc", K, "apply_level_row",
           {"state": _state(alcohol_max=0), "row": _row(0, 0, alc=-5, trick=-1,
                                                          hand=0, lp=3)}),
        _v("A38_P03_apply_level_row_rule_cap", K, "apply_level_row",
           {"state": _state(alcohol_max=99), "row": _row(0, 0, alc=99),
            "rule": {"0xF8": 50}}),
        _v("A38_P04_apply_level_row_no_change_event", K, "apply_level_row",
           {"state": _state(alcohol_max=10), "row": _row(0, 0, alc=10)}),
        _v("A38_P05_param_diff_equal_rows", K, "make_level_up_param_diff",
           {"old_row": _row(0, 0, alc=10, trick=1, hand=2, lp=3),
            "new_row": _row(0, 0, alc=10, trick=1, hand=2, lp=3)}),
        _v("A38_P06_param_diff_only_lp_changed", K, "make_level_up_param_diff",
           {"old_row": _row(0, 0, alc=10, trick=1, hand=2, lp=3),
            "new_row": _row(0, 0, alc=10, trick=1, hand=2, lp=4)}),
    ]

    # ------------------------------------------------------------------
    # L. Retry text / difficulty / growth / result-flow edges
    # ------------------------------------------------------------------
    L = ["P86_EDGE_SESSION"]
    v += [
        _v("A38_T01_retry_hidden_override", L, "resolve_retry_button_text",
           {"hide_retry_button": True, "override_text": "X", "default_text": "D"}),
        _v("A38_T02_retry_override_empty_falls_default", L, "resolve_retry_button_text",
           {"hide_retry_button": False, "override_text": "", "default_text": "D"}),
        _v("A38_T03_retry_override_null_falls_default", L, "resolve_retry_button_text",
           {"hide_retry_button": False, "override_text": None, "default_text": "D"}),
        _v("A38_T04_retry_default_empty", L, "resolve_retry_button_text",
           {"hide_retry_button": False, "override_text": None, "default_text": ""}),
        _v("A38_T05_difficulty_persisted_hard", L, "get_difficulty",
           {"state": _state(difficulty=1)}),
        _v("A38_T06_difficulty_final_level_forces_hard", L, "get_difficulty",
           {"state": _state(difficulty=0, current_game_level=5)}),
        _v("A38_T07_difficulty_final_level_rule_count1", L, "get_difficulty",
           {"state": _state(difficulty=0, current_game_level=1), "rule": {"0x120": 1}}),
        _v("A38_T08_difficulty_demo_build", L, "get_difficulty",
           {"state": _state(difficulty=1, current_game_level=5), "demo_build": True}),
        _v("A38_T09_growth_apply_all_true", L, "apply_game_over_growth",
           {"conds": [True, True, True, True, True]}),
        _v("A38_T10_growth_apply_reset_path", L, "apply_game_over_growth",
           {"conds": [True, True, True, True, False]}),
        _v("A38_T11_growth_apply_short_conds", L, "apply_game_over_growth",
           {"conds": [True, True]}),
        _v("A38_T12_growth_notify_first", L, "notify_growth_finished",
           {"already_notified": False, "delegates": ["a", None, "b"]}),
        _v("A38_T13_growth_notify_repeat", L, "notify_growth_finished",
           {"already_notified": True, "delegates": ["a"]}),
        _v("A38_T14_challenge_setup_demo", L, "setup_challenge_game_over",
           {"challenge_flag_3f0": 1, "demo_build": True, "post_action_returns": True}),
        _v("A38_T15_challenge_setup_post_action_false", L, "setup_challenge_game_over",
           {"challenge_flag_3f0": 1, "post_action_returns": False, "flag_0x341": True}),
        _v("A38_T16_retry_options_challenge", L, "get_retry_open_level_options",
           {"challenge_flag_3f0": 1, "continue_flag_1b7": 1}),
        _v("A38_T17_retry_options_continue", L, "get_retry_open_level_options",
           {"continue_flag_1b7": 1}),
        _v("A38_T18_retry_options_flags", L, "get_retry_open_level_options",
           {"flag_1b5": 1}),
        _v("A38_T19_retry_options_no_gi", L, "get_retry_open_level_options",
           {"has_gi": False}),
    ]

    # ------------------------------------------------------------------
    # M. Advance chain ties / round transitions
    # ------------------------------------------------------------------
    M = ["P86_EDGE_SESSION"]
    lvl = lambda ac: {"name": "L", "advance_condition": ac}
    ac_win = lambda n, req=False, enabled=True: {
        "bEnabled": enabled, "bRequireScriptApproval": req,
        "RequiredLevelWinCount": n, "RequiredKeyItems": []}
    v += [
        _v("A38_A01_advance_win_exact_tie_true", M, "evaluate_advance_condition",
           {"levels_spec": [lvl(ac_win(3))], "win_count": 3}),
        _v("A38_A02_advance_win_below_false", M, "evaluate_advance_condition",
           {"levels_spec": [lvl(ac_win(3))], "win_count": 2}),
        _v("A38_A03_advance_extra_wins_tie", M, "evaluate_advance_condition",
           {"levels_spec": [lvl(ac_win(3))], "win_count": 2, "extra_wins": 1}),
        _v("A38_A04_advance_approval_required_no_latch", M, "evaluate_advance_condition",
           {"levels_spec": [lvl(ac_win(0, req=True))], "win_count": 99}),
        _v("A38_A05_advance_approval_latch_true", M, "evaluate_advance_condition",
           {"levels_spec": [lvl(ac_win(0, req=True))], "script_approval": True}),
        _v("A38_A06_advance_key_item_required", M, "evaluate_advance_condition",
           {"levels_spec": [lvl({"bEnabled": True, "bRequireScriptApproval": False,
                                  "RequiredLevelWinCount": 0,
                                  "RequiredKeyItems": ["KEY_SILVER"]})],
            "owned": ["KEY_SILVER"]}),
        _v("A38_A07_advance_key_item_missing", M, "evaluate_advance_condition",
           {"levels_spec": [lvl({"bEnabled": True, "bRequireScriptApproval": False,
                                  "RequiredLevelWinCount": 0,
                                  "RequiredKeyItems": ["KEY_SILVER"]})],
            "owned": []}),
        _v("A38_A08_advance_disabled_false", M, "evaluate_advance_condition",
           {"levels_spec": [lvl(ac_win(0, enabled=False))]}),
        _v("A38_A09_advance_current_level_clamped", M, "evaluate_advance_condition",
           {"levels_spec": [lvl(ac_win(0)), lvl(ac_win(5))], "current_level": 9,
            "win_count": 4}),
        _v("A38_A10_advance_level_up_clears_approval", M, "try_advance_game_level_on_round_start",
           {"levels_spec": [lvl(ac_win(0)), lvl(ac_win(0))], "script_approval": True,
            "current_level": 1, "win_count": 0}),
        _v("A38_A11_advance_disabled_auto", M, "try_advance_game_level_on_round_start",
           {"levels_spec": [lvl(ac_win(0)), lvl(ac_win(0))], "disable_auto_advance": True,
            "current_level": 1}),
        _v("A38_A12_final_level_cleared_tie", M, "is_final_level_cleared",
           {"levels_spec": [lvl(ac_win(0)), lvl(ac_win(2))], "current_level": 2,
            "win_count": 2}),
        _v("A38_A13_final_level_cleared_below", M, "is_final_level_cleared",
           {"levels_spec": [lvl(ac_win(0)), lvl(ac_win(2))], "current_level": 2,
            "win_count": 1}),
        _v("A38_A14_cleared_round_equal_no_advance", M, "advance_cleared_round_index",
           {"current_level": 1, "round_index": 2, "cleared_round": 2,
            "win_count": 5, "round_wins": {"0": 1, "1": 2}}),
        _v("A38_A15_cleared_round_below_advance", M, "advance_cleared_round_index",
           {"current_level": 1, "round_index": 2, "cleared_round": 1,
            "win_count": 5, "round_wins": {"0": 1, "1": 2}}),
        _v("A38_A16_reset_cleared_round", M, "reset_cleared_round_index",
           {"current_level": 1, "round_index": 2, "cleared_round": 1,
            "win_count": 5, "round_wins": {"0": 1}}),
    ]

    # ------------------------------------------------------------------
    # N. Rank rounding / percent formula ties
    # ------------------------------------------------------------------
    N = ["P86_EDGE_RANK"]
    v += [
        _v("A38_Q01_rank_req_half_even_even", N, "rank_req_value",
           {"thr": 1, "scale": 0.25, "base": 10, "adj": 0}),
        _v("A38_Q02_rank_req_half_even_odd", N, "rank_req_value",
           {"thr": 3, "scale": 0.25, "base": 10, "adj": 0}),
        _v("A38_Q03_rank_req_adj_clamp0", N, "rank_req_value",
           {"thr": 4, "scale": 1.0, "base": 0, "adj": -100}),
        _v("A38_Q04_rank_req_no_adj_negative", N, "rank_req_value",
           {"thr": 4, "scale": 1.0, "base": 0, "adj": 0}),
        _v("A38_Q05_rank_req_negative_scale", N, "rank_req_value",
           {"thr": 2, "scale": -0.5, "base": 5, "adj": 0}),
        _v("A38_Q06_thresholds_pct_zero_max", N, "build_rank_thresholds",
           {"item": {"required_alcohol": 50, "rank_required_alcohol_percent": True},
            "max_alcohol": 0}),
        _v("A38_Q07_thresholds_pct_positive", N, "build_rank_thresholds",
           {"item": {"required_alcohol": 50, "rank_required_alcohol_percent": True},
            "max_alcohol": 25}),
        _v("A38_Q08_thresholds_fixed_negative", N, "build_rank_thresholds",
           {"item": {"required_alcohol": -5}, "max_alcohol": 25}),
        _v("A38_Q09_thresholds_offset_monotonic", N, "build_rank_thresholds",
           {"item": {"rank_required_alcohol": [3, -2, 1], "mode": 1},
            "max_alcohol": 10}),
        _v("A38_Q10_thresholds_offset_zero_max", N, "build_rank_thresholds",
           {"item": {"rank_required_alcohol": [3, 4, 5, 6], "mode": 1},
            "max_alcohol": 0}),
        _v("A38_Q11_trick_rank_tie_current_eq_req", N, "get_effective_trick_rank",
           {"item_id": 1, "stored_rank": 3, "current_alcohol": 13, "max_alcohol": 20,
            "scale": 1.0, "sign_base": 0}),
        _v("A38_Q12_trick_rank_below_tie", N, "get_effective_trick_rank",
           {"item_id": 1, "stored_rank": 3, "current_alcohol": 12, "max_alcohol": 20,
            "scale": 1.0, "sign_base": 0}),
        _v("A38_Q13_trick_rank_stored_gt3_clamped", N, "get_effective_trick_rank",
           {"item_id": 1, "stored_rank": 9, "current_alcohol": 100, "max_alcohol": 20}),
        _v("A38_Q14_trick_rank_fam_skill_unclamped", N, "get_effective_trick_rank",
           {"item_id": 1, "stored_rank": 7, "is_fam_skill": True}),
        _v("A38_Q15_trick_rank_owner_missing_stored", N, "get_effective_trick_rank",
           {"item_id": 1, "stored_rank": 2, "owner_present": False}),
        _v("A38_Q16_trick_req_live_tie", N, "get_effective_trick_required_alcohol",
           {"item_id": 1, "stored_rank": 3, "current_alcohol": 13, "max_alcohol": 20,
            "scale": 1.0, "sign_base": 0}),
        _v("A38_Q17_rank_ops_clamp_and_zero_id", N, "skill_rank_ops",
           {"initial": {"1": 2, "2": 3},
            "ops": [["up", 1], ["up", 2], ["set", 3, 9], ["set", 0, 2],
                    ["reset", 3], ["get", 0], ["up", 0]]}),
    ]

    # ------------------------------------------------------------------
    # O. Overkill widget animation rounding boundaries
    # ------------------------------------------------------------------
    O = ["P86_EDGE_ROUNDING"]
    v += [
        _v("A38_W01_overkill_slide_alpha_half", O, "overkill_widget_sequence",
           {"ops": [["show_start"], ["tick", 0.075], ["tick", 0.075]]}),
        _v("A38_W02_overkill_slide_zero_dt", O, "overkill_widget_sequence",
           {"ops": [["show_start"], ["tick", 0.0], ["tick", 0.0]]}),
        _v("A38_W03_overkill_slide_negative_dt", O, "overkill_widget_sequence",
           {"ops": [["show_start"], ["tick", -0.05], ["tick", 0.2]]}),
        _v("A38_W04_overkill_hide_from_slide", O, "overkill_widget_sequence",
           {"ops": [["show_start"], ["tick", 0.05], ["hide"], ["tick", 0.1],
                    ["tick", 0.1]]}),
        _v("A38_W05_overkill_fade_partial", O, "overkill_widget_sequence",
           {"ops": [["show_start"], ["tick", 0.2], ["hide"], ["tick", 0.1]]}),
        _v("A38_W06_overkill_set_text_present", O, "overkill_widget_sequence",
           {"has_bonus_text": True, "bonus_text": "+0",
            "ops": [["show_start"], ["set_text", "+28"]]}),
        _v("A38_W07_overkill_set_text_absent", O, "overkill_widget_sequence",
           {"ops": [["show_start"], ["set_text", "+28"]]}),
        _v("A38_W08_overkill_zero_slide_duration", O, "overkill_widget_sequence",
           {"defaults": {"slide_duration": 0.0},
            "ops": [["show_start"], ["tick", 0.0]]}),
        _v("A38_W09_overkill_zero_fade_duration", O, "overkill_widget_sequence",
           {"defaults": {"fade_duration": 0.0},
            "ops": [["show_start"], ["tick", 0.2], ["hide"], ["tick", 0.0]]}),
    ]

    # ------------------------------------------------------------------
    # P. Result-flow script plans + show-overkill decision table
    # ------------------------------------------------------------------
    P = ["P86_EDGE_SESSION"]
    v += [
        _v("A38_F01_show_overkill_absent", P, "plan_show_overkill_bonus",
           {"widget_exists": False, "fade_active": False}),
        _v("A38_F02_show_overkill_fading", P, "plan_show_overkill_bonus",
           {"widget_exists": True, "fade_active": True}),
        _v("A38_F03_show_overkill_visible", P, "plan_show_overkill_bonus",
           {"widget_exists": True, "fade_active": False}),
        _v("A38_F04_result_scripts_tie", P, "result_flow_snapshot",
           {"keys": ["event_scripts.CS_Battle_Win", "event_scripts.CS_Battle_Draw",
                     "event_scripts.CS_Battle_Lose"]}),
        _v("A38_F05_result_game_over_choice", P, "result_flow_snapshot",
           {"keys": ["game_over_choice"]}),
    ]

    return v


def build_document() -> Dict[str, Any]:
    vectors = build_vectors()
    ids = [x["id"] for x in vectors]
    if len(ids) != len(set(ids)):
        raise SystemExit("duplicate vector ids")
    doc = {
        "schema": SCHEMA,
        "meta": {
            "tool": "tools/gameplay/p86_agent38_edge_vectors.py",
            "description": (
                "p86 agent-38 independent edge/tie/rounding supplemental vectors "
                "for the recovered p07 scoring/result model"),
            "oracle": "tools/gameplay/p07_scoring_model.py",
            "oracle_sha256": _sha256_file(TOOLS_GAMEPLAY / "p07_scoring_model.py"),
            "runners_source_sha256": _sha256_file(TOOLS_GAMEPLAY / "p07_vectors.py"),
            "vector_count": len(vectors),
            "categories": sorted({u for x in vectors for u in x["units"]}),
        },
        "vectors": vectors,
    }
    return doc


def serialize(doc: Dict[str, Any]) -> bytes:
    text = json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    return text.encode("utf-8")


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write the committed corpus")
    parser.add_argument("--check", action="store_true", help="verify committed corpus is current")
    parser.add_argument("--print-summary", action="store_true")
    parser.add_argument("--out", type=Path, default=REPO_ROOT / OUT_REL)
    args = parser.parse_args(argv)
    doc = build_document()
    payload = serialize(doc)
    if args.print_summary:
        from collections import Counter
        cats = Counter(u for x in doc["vectors"] for u in x["units"])
        runners = Counter(x["runner"] for x in doc["vectors"])
        print(f"vectors={len(doc['vectors'])} bytes={len(payload)} sha256={_sha256_bytes(payload)}")
        print(f"categories={dict(sorted(cats.items()))}")
        print(f"runners={dict(sorted(runners.items()))}")
    if args.write:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_bytes(payload)
        print(f"wrote {args.out} ({len(payload)} bytes, sha256 {_sha256_bytes(payload)})")
    if args.check:
        if not args.out.exists():
            print(f"CHECK FAIL: missing {args.out}", file=sys.stderr)
            return 1
        actual = args.out.read_bytes()
        if actual != payload:
            print(f"CHECK FAIL: {args.out} differs from regenerated bytes "
                  f"(committed {len(actual)} B sha256 {_sha256_bytes(actual)}; "
                  f"expected {len(payload)} B sha256 {_sha256_bytes(payload)})",
                  file=sys.stderr)
            return 1
        print(f"CHECK OK: {args.out} ({len(payload)} bytes, sha256 {_sha256_bytes(payload)})")
    if not (args.write or args.check or args.print_summary):
        parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
