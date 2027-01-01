#!/usr/bin/env python3
"""P03-E independent differential test: shipping-exe Unicorn emulation vs p07 model (agent-57)."""
from __future__ import annotations

import importlib.util
import json
import math
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from emu_scoring import ScoringEmu  # noqa: E402

MODEL_PATH = Path(r"C:\dgps4-a57\work\cand_par03e2\tools\gameplay\p07_scoring_model.py")
spec = importlib.util.spec_from_file_location("p07_model", MODEL_PATH)
model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(model)

OUT = HERE / "differential_results.json"
se = ScoringEmu()

NAN = float("nan")
INF = float("inf")
INT_MAX = 2147483647
INT_MIN = -2147483648

results = {}
all_mismatches = []
total = 0


def record(group, idx, vec, expected, actual, classification=None):
    global total
    total += 1
    ok = expected == actual
    if isinstance(expected, bool) or isinstance(actual, bool):
        ok = (expected is actual) or (bool(expected) == bool(actual) and type(expected) is type(actual))
    if not ok:
        item = {"group": group, "idx": idx, "vec": vec,
                "model": repr(expected), "emu": repr(actual)}
        if classification is not None:
            item["classification"] = classification
        all_mismatches.append(item)
    results.setdefault(group, {"n": 0, "mismatches": 0, "first": []})
    results[group]["n"] += 1
    if not ok:
        results[group]["mismatches"] += 1
        if len(results[group]["first"]) < 5:
            results[group]["first"].append({"vec": vec, "model": repr(expected), "emu": repr(actual)})


# ------------------------------------------------------------------ 1. ApplyCoinGainedMultiplier
mult_sets = [(1.0, 1.0), (1.1, 1.1), (1.0, 1.5), (2.0, 2.0), (0.0, 5.0),
             (NAN, 2.0), (INF, 2.0), (-INF, 2.0), (-1.0, 2.0), (1e30, 1e30),
             (1e-30, 1e-30), (3.4028234663852886e38, 1.0), (0.5, 0.5), (-0.0, 1.0)]
rewards = [-5, -1, 0, 1, 7, 60, 100, 999, 2147483647, -2147483648]
idx = 0
for r in rewards:
    for a, b in mult_sets:
        exp = model.apply_coin_gained_multiplier(r, a, b)
        act = se.apply_coin_gained_multiplier(r, a, b)
        record("apply_coin_gained_multiplier", idx, [r, a, b], exp, act)
        idx += 1

# ------------------------------------------------------------------ 2. GetExcessAlcohol
alc_pairs = [(-10, 0), (-2147483648, 0), (2147483647, -1), (2147483647, 0),
             (0, 2147483647), (50, 30), (30, 50), (0, 0), (40, 40), (41, 40),
             (-2147483648, -2147483648), (2147483647, 2147483647), (123456, -123456)]
for i, (a, m) in enumerate(alc_pairs):
    exp = model.get_excess_alcohol({"alcohol": a, "alcohol_max": m})
    act = se.get_excess_alcohol(a, m)
    record("get_excess_alcohol", i, [a, m], exp, act)

# ------------------------------------------------------------------ 3. GetEffectiveTotalXP
xp_vals = [0, 1, 37, 100, -1, -2147483648, 2147483647, 1000000]
xp_mults = [1.0, 1.5, 1.1, 0.0, -1.0, NAN, INF, -INF, 1e10, 1e-10, 0.5, 3.4028234663852886e38]
idx = 0
for tv in xp_vals:
    for diff in (0, 1, 2):
        for rp in (True, False):
            mults_to_test = xp_mults if rp else [1.0]
            for mult in mults_to_test:
                rule = model.Rule({0x84: mult}) if rp else None
                exp = model.effective_total_xp(tv, diff, rule)
                act = se.effective_total_xp(tv, diff, rule_present=rp, xp_mult=mult)
                record("effective_total_xp", idx, [tv, diff, rp, str(mult)], exp, act)
                idx += 1

# ------------------------------------------------------------------ 4. GetDifficulty
idx = 0
for diff_byte in (0, 1, 2, 255):
    for count in (0, 1, 2, 5):
        for cur in (0, 1, 4, 5, 6):
            for rp in (True, False):
                rule = model.Rule({0x120: count}) if rp else None
                st = model.PlayerState(difficulty=diff_byte, current_game_level=cur)
                exp = model.get_difficulty(st, rule)
                act = se.get_difficulty(diff_byte, cur, count, rule_present=rp)
                record("get_difficulty", idx, [diff_byte, cur, count, rp], exp, act)
                idx += 1

# ------------------------------------------------------------------ 5. RankAlcoholFromThreshold
thrs = [-100, -10, -1, 0, 1, 5, 13, 25, 37, 100, 1000, 2147483647, -2147483648]
scales = [0.0, 0.5, 0.68, 1.0, 1.5, -1.0, 0.25]
bases = [-5, 0, 2, 10, 100]
adjs = [-10, -1, 0, 1, 5]
idx = 0
def _rank_x86_classification(thr, sc, base, adj, act):
    """Classify a rank_req_value mismatch against the hardware cvtss2si
    integer-indefinite rule: out-of-int32 results return 0x80000000 (INT_MIN)
    instead of a wrapped/truncated int."""
    two_scale = model.f32(sc + sc)
    prod = model.f32(model.f32(float(model.s32(thr))) * two_scale)
    x = model.f32(model.f32(-0.5) - prod)
    rounded = round(x)
    out_of_range = rounded < -2147483648 or rounded > 2147483647
    raw = -2147483648 if out_of_range else int(rounded)
    ecx = model.s32(base - (raw >> 1))
    if adj != 0:
        eax = model.s32(ecx + adj)
        expected_x86 = 0 if eax < 0 else eax
    else:
        expected_x86 = ecx
    return {
        "kind": "out_of_int32_cvtss2si_indefinite" if out_of_range else "UNEXPLAINED_IN_RANGE",
        "x_f32": x,
        "rounded_int": str(rounded),
        "int32_min": -2147483648,
        "int32_max": 2147483647,
        "x86_expected_with_indefinite": expected_x86,
        "matches_x86_indefinite_model": expected_x86 == act,
        "model_is_unbounded_int_round": True,
    }


for thr in thrs:
    for sc in scales:
        for base in bases:
            for adj in adjs:
                exp = model.rank_req_value(thr, sc, base, adj)
                act = se.rank_alcohol_from_threshold(thr, sc, base, adj)
                cls = None
                if exp != act:
                    cls = _rank_x86_classification(thr, sc, base, adj, act)
                record("rank_req_value", idx, [thr, sc, base, adj], exp, act, cls)
                idx += 1

# ------------------------------------------------------------------ 6. BuildRankThresholds
items = []
# shipped skill items
try:
    skills = model.load_skill_items()
    for sid in sorted(skills):
        s = skills[sid]
        items.append({"required_alcohol": s["required_alcohol"] or 0,
                      "percent": s["rank_required_alcohol_percent"],
                      "arr": s["rank_required_alcohol"], "mode": s["mode"],
                      "label": f"skill_{sid}"})
except Exception as exc:  # noqa: BLE001
    print("load_skill_items failed", exc)
# synthetic
items += [
    {"required_alcohol": 0, "percent": False, "arr": [], "mode": 0, "label": "empty_zero"},
    {"required_alcohol": -3, "percent": False, "arr": [], "mode": 0, "label": "empty_neg"},
    {"required_alcohol": 10, "percent": True, "arr": [], "mode": 0, "label": "pct10"},
    {"required_alcohol": 1, "percent": True, "arr": [], "mode": 0, "label": "pct1"},
    {"required_alcohol": 100, "percent": True, "arr": [], "mode": 0, "label": "pct100"},
    {"required_alcohol": 7, "percent": False, "arr": [5], "mode": 0, "label": "arr1"},
    {"required_alcohol": 7, "percent": False, "arr": [-5, 3, -1, 8], "mode": 0, "label": "arr_neg"},
    {"required_alcohol": 7, "percent": False, "arr": [1, 2, 3, 4, 5, 6], "mode": 0, "label": "arr6"},
    {"required_alcohol": 7, "percent": False, "arr": [-4, -3, -2, -1], "mode": 1, "label": "offset"},
    {"required_alcohol": 7, "percent": False, "arr": [-100, 5], "mode": 1, "label": "offset2"},
    {"required_alcohol": 7, "percent": False, "arr": [3, 1, 2, 0], "mode": 0, "label": "nonmono"},
]
max_alcs = [-3, 0, 1, 20, 100]
idx = 0
for it in items:
    for ma in max_alcs:
        m_item = {"required_alcohol": it["required_alcohol"],
                  "rank_required_alcohol_percent": it["percent"],
                  "rank_required_alcohol": it["arr"], "mode": it["mode"]}
        e_item = {"required_alcohol": it["required_alcohol"], "percent": it["percent"],
                  "arr": it["arr"], "mode": it["mode"]}
        exp = model.build_rank_thresholds(m_item, ma)
        act = se.build_rank_thresholds(e_item, ma)
        record("build_rank_thresholds", idx, [it["label"], ma], exp, act)
        idx += 1

# ------------------------------------------------------------------ 7. IsFamOverkill
fams = [None,
        {"alcohol": 50, "alcohol_max": 50},
        {"alcohol": 60, "alcohol_max": 50},
        {"alcohol": 70, "alcohol_max": 50},
        {"alcohol": 50, "alcohol_max": 60},
        {"alcohol": 2147483647, "alcohol_max": -1},
        {"alcohol": -2147483648, "alcohol_max": 0}]
statuses = [None, {"byte_0x120": 0}, {"byte_0x120": 1}, {"byte_0x120": 255}]
rules = [(True, 10), (True, 5), (True, 1), (True, 0), (True, -5), (False, 0)]
idx = 0
for fam in fams:
    for st in statuses:
        for rp, margin in rules:
            rule = model.Rule({0xEC: margin}) if rp else None
            exp = model.is_fam_overkill(fam, st, rule)
            act = se.is_fam_overkill(fam, st, margin, rule_present=rp)
            record("is_fam_overkill", idx, [fam, st, rp, margin], exp, act)
            idx += 1

# ------------------------------------------------------------------ 8. CalcVictoryCoinReward
v_fams = [None, {"alcohol": 20, "alcohol_max": 50}, {"alcohol": 60, "alcohol_max": 50},
          {"alcohol": 2147483647, "alcohol_max": 0}, {"alcohol": -2147483648, "alcohol_max": 0},
          {"alcohol": 0, "alcohol_max": 0}]
v_players = [None, {"alcohol": 10}, {"alcohol": -3}, {"alcohol": 0},
             {"alcohol": 2147483647}, {"alcohol": -2147483648}]
levels = [None, 0, 1, 2, 5, -1, -100, 1000000]
v_rules = [(True, 10, 5), (True, 10, 0), (True, 10, -3), (True, 0, 5), (True, 5, 2), (False, 0, 0)]
v_statuses = [None, {"byte_0x120": 0}, {"byte_0x120": 1}]
v_mults = [(1.0, 1.0), (1.1, 1.1), (NAN, 2.0), (INF, 1.5), (-1.0, 2.0), (2.0, 2.0)]
idx = 0
for fam in v_fams:
    for pl in v_players:
        for lvl in levels:
            for rp, margin, per in v_rules:
                for st in v_statuses:
                    # limit combinatorial explosion: use 2 mult pairs + skip some combos deterministically
                    for ma, mb in (v_mults[0], v_mults[1]) if idx % 3 == 0 else (v_mults[0],):
                        rule = model.Rule({0xEC: margin, 0xF0: per}) if rp else None
                        # Object-semantics mapping: a present player component
                        # (+0xb0 chain) exposes byte +0x120; status None in the
                        # model means "chain absent", so a present player with
                        # no explicit status byte is byte 0.
                        model_st = st if st is not None else (
                            {"byte_0x120": 0} if pl is not None else None)
                        exp = model.calc_victory_coin_reward(fam, pl, lvl, rule, ma, mb, model_st)
                        rule_arg = {"margin": margin, "per": per} if rp else None
                        act = se.calc_victory_coin_reward(fam, pl, lvl, rule_arg, ma, mb, st)
                        record("calc_victory_coin_reward", idx,
                               [fam, pl, lvl, rp, margin, per, st, ma, mb], exp["reward"], act)
                        idx += 1
# level asset resolution missing path + multiplier edge mults once
for ma, mb in v_mults:
    fam = {"alcohol": 60, "alcohol_max": 50}
    pl = {"alcohol": 10}
    rule = model.Rule({0xEC: 10, 0xF0: 5})
    exp = model.calc_victory_coin_reward(fam, pl, None, rule, ma, mb, {"byte_0x120": 0})
    act = se.calc_victory_coin_reward(fam, pl, 999, rule_arg := {"margin": 10, "per": 5}, ma, mb,
                                      {"byte_0x120": 0}, level_asset_exists=False)
    record("calc_victory_coin_reward", idx, ["asset_missing", ma, mb], exp["reward"], act)
    idx += 1

# ------------------------------------------------------------------ 9. CalcDrinkDeckBonus
deck_cases = [
    [],
    [{"alcohol": 3}],
    [{"alcohol": 3, "is_special": 1}],
    [{"alcohol": 3}, {"alcohol": 3}],
    [{"alcohol": 3, "is_special": 1}, {"alcohol": 3}, {"alcohol": 5, "is_special": 1}],
    [{"alcohol": 4}, {"alcohol": 4}, {"alcohol": 4}],
    [{"alcohol": 4}, {"alcohol": 4}, {"alcohol": 4}, {"alcohol": 4}],
    [{"alcohol": 1}, {"alcohol": 2}, {"alcohol": 3}, {"alcohol": 4}, {"alcohol": 5}],
    [{"alcohol": -5}, {"alcohol": 0}],
    [{"alcohol": -5}, {"alcohol": -5}],
    [{"alcohol": 0, "is_special": 2}, {"alcohol": 0, "is_special": 1}],
    [None, {"alcohol": 7, "is_special": 1}, None],
    [None],
    [{"alcohol": 10}, {"alcohol": 10}, {"alcohol": 20}, {"alcohol": 20},
     {"alcohol": 30}, {"alcohol": 30}],
    [{"alcohol": 2147483647}, {"alcohol": 1}],
    [{"alcohol": 2}, {"alcohol": 2}, {"alcohol": 2, "is_special": 1},
     {"alcohol": 2, "is_special": 1}, {"alcohol": 2}],
]
deck_mults = [(1.0, 1.0), (1.1, 1.1), (1.5, 1.0), (NAN, 2.0), (INF, 2.0), (-1.0, 2.0), (0.0, 3.0)]
idx = 0
for comps in deck_cases:
    for ma, mb in deck_mults:
        exp = model.calc_drink_deck_bonus(comps, ma, mb)
        act = se.calc_drink_deck_bonus(comps, ma, mb)
        record("calc_drink_deck_bonus", idx, [comps, ma, mb], exp, act)
        idx += 1

# ------------------------------------------------------------------ 10. Level helpers
rows20 = model.load_level_rows()
print("loaded rows20:", len(rows20), rows20[0], rows20[-1])
synth_rows = [
    {"XPToThisLevel": 10, "XPToThisLevelHard": 12, "AlcoholMax": 5, "TrickCount": 0, "HandLimit": 2, "LP": 0, "SoulCapacity": 0, "SoulVariety": 0},
    {"XPToThisLevel": 20, "XPToThisLevelHard": -1, "AlcoholMax": 6, "TrickCount": 0, "HandLimit": 2, "LP": 0, "SoulCapacity": 0, "SoulVariety": 0},
    {"XPToThisLevel": 30, "XPToThisLevelHard": 35, "AlcoholMax": 7, "TrickCount": 0, "HandLimit": 2, "LP": 0, "SoulCapacity": 0, "SoulVariety": 0},
    {"XPToThisLevel": 40, "XPToThisLevelHard": 0, "AlcoholMax": 8, "TrickCount": 0, "HandLimit": 2, "LP": 0, "SoulCapacity": 0, "SoulVariety": 0},
    {"XPToThisLevel": 50, "XPToThisLevelHard": 60, "AlcoholMax": 9, "TrickCount": 0, "HandLimit": 2, "LP": 0, "SoulCapacity": 0, "SoulVariety": 0},
]
row_sets = [("rows20", rows20), ("synth", synth_rows), ("none", None)]
overrides = [None, 0, -1, 1, 3, 4, 19, 20, 999]
rulesets = [(True, 0, "rule0"), (True, 1, "rule1"), (True, 3, "rule3"), (True, 999, "rule999"), (False, 0, "norule")]
idx = 0
for rname, rows in row_sets:
    for ov in overrides:
        # model: rule None means no override; else Rule with 0x180=ov
        m_rule = model.Rule({0x180: ov}) if ov is not None else None
        e_rule_present = ov is not None
        exp = model.max_player_level(rows, m_rule)
        act = se.get_max_player_level(rows, ov, e_rule_present)
        record("max_player_level", idx, [rname, ov], exp, act)
        idx += 1

idx = 0
xp_tests = [-1, 0, 1, 9, 10, 11, 29, 30, 31, 32, 59, 60, 61, 149, 150, 151, 500, 1000, 5000, 2147483647]
for rname, rows in row_sets:
    for diff in (0, 1, 2):
        for rp, ov, rlabel in rulesets:
            m_rule = model.Rule({0x180: ov}) if rp else None
            for xp in xp_tests:
                exp = model.calc_level_for_xp(xp, diff, rows, m_rule)
                act = se.calc_level_for_xp(xp, diff, rows, ov, rp)
                record("calc_level_for_xp", idx, [rname, diff, rlabel, xp], exp, act)
                idx += 1

idx = 0
for rname, rows in row_sets:
    for diff in (0, 1, 2):
        for rp, ov, rlabel in rulesets:
            m_rule = model.Rule({0x180: ov}) if rp else None
            exp = model.get_cumulative_xp_table(rows, diff, m_rule)
            act = se.get_cumulative_xp_table(rows, diff, ov, rp)
            record("get_cumulative_xp_table", idx, [rname, diff, rlabel], exp, act)
            idx += 1

unexplained = [m for m in all_mismatches
               if m.get("classification", {}).get("kind") != "out_of_int32_cvtss2si_indefinite"
               or not m["classification"]["matches_x86_indefinite_model"]]
class_counts = {}
for m in all_mismatches:
    k = m.get("classification", {}).get("kind", "UNCLASSIFIED")
    class_counts[k] = class_counts.get(k, 0) + 1
summary = {
    "schema": "dgps4.par03e.differential_results/2",
    "model_path": str(MODEL_PATH),
    "emu": "Unicorn 2.x x86_64 of original exe functions (see emu_scoring.py)",
    "total_vectors": total,
    "total_mismatches": len(all_mismatches),
    "mismatch_classification": class_counts,
    "real_mismatches": len(unexplained),
    "synthetic_edge_caveats": len(all_mismatches) - len(unexplained),
    "groups": results,
    "mismatches": all_mismatches,
}
OUT.write_text(json.dumps(summary, indent=1, allow_nan=False), encoding="utf-8")
print(json.dumps({"total_vectors": total, "total_mismatches": len(all_mismatches),
                  "mismatch_classification": class_counts,
                  "real_mismatches": len(unexplained),
                  "groups": {k: {"n": v["n"], "mismatches": v["mismatches"]} for k, v in results.items()},
                  "first_mismatches": all_mismatches[:3]}, indent=1, default=str))
