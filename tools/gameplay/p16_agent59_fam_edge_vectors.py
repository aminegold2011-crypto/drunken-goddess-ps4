#!/usr/bin/env python3
"""Independent p16 FAM edge/negative-control vector generator + runner.

Task p16 helper slice (agent-59).  Stdlib only, deterministic.

Generates analysis/gameplay/p16_agent59_fam_edge_vectors.json from hand-authored
edge / negative-control cases.  Expectations come from the independent oracle
in tools/gameplay/p16_agent59_fam_oracle.py (which does NOT import agent-15's
fam_runtime_model.py) and selected cases additionally carry hand-derived
literals asserted against the oracle.  For the two native-vs-dossier defects
owned by agent-32 (0x144df0df0 tie/floor rounding, 0x144decd20 fallback/clamp/
float32 width) each vector records both expectations:

  expect         = current dossier/agent-15 runtime behaviour
  native_expect  = shipping-executable behaviour (when it differs)
  known_open     = true exactly when those differ

With --runner <exe> the tool executes the compiled C++ JSONL conformance
harness (tests/gameplay/p16_agent59/p16_agent59_fam_conformance.cpp) over every
vector and compares the runtime result with both expectations.  Exit is
non-zero only for unexpected mismatches, missing native tests, or harness
errors.
"""
from __future__ import annotations

import argparse
import json
import math
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import p16_agent59_fam_oracle as O  # noqa: E402

REPO_ROOT = HERE.parents[1]
VECTORS_REL = Path("analysis/gameplay/p16_agent59_fam_edge_vectors.json")
RAW_DIR_REL = Path("analysis/gameplay/extracted/data")
SCHEMA = "dgps4.p16-agent59-fam-edge-vectors.v1"
KNOWN_OPEN_KINDS = {"cost_scaler", "alcohol_max"}


def fb(value: float) -> str:
    return O.hex32(O.f32_bits(O.f32(value)))


def f64b(value: float) -> str:
    return O.hex64(O.f64_bits(float(value)))


def drink(drink_id=10, enabled=True, is_special=False,
          draw_only_by_transform=False):
    return {"drink_id": drink_id, "enabled": enabled,
            "is_special": is_special,
            "draw_only_by_transform": draw_only_by_transform}


def item(required_special=0, required_ids=(), required_pct=0):
    return {
        "required_unlocked_special_drink_count": int(required_special),
        "required_unlocked_drink_ids": [int(x) for x in required_ids],
        "required_fam_alcohol_percent": int(required_pct),
    }


def sitem(item_id, weight=1.0, enabled=True, scaling=0, req_pct=0,
          req_special=0, req_ids=(), weight_bits=None):
    return {
        "id": int(item_id), "enabled": bool(enabled),
        "weight_bits": weight_bits if weight_bits is not None else fb(weight),
        "weight_scaling": int(scaling),
        "required_fam_alcohol_percent": int(req_pct),
        "required_unlocked_special_drink_count": int(req_special),
        "required_unlocked_drink_ids": [int(x) for x in req_ids],
    }


def scombo(item_index=-1, partner_index=-1, weight=1.0, scaling=0,
           random_pair=False, change_cost=-1, weight_bits=None):
    return {
        "b_random_pair": bool(random_pair),
        "item_index": int(item_index), "partner_index": int(partner_index),
        "weight_bits": weight_bits if weight_bits is not None else fb(weight),
        "weight_scaling": int(scaling),
        "change_cost": int(change_cost),
    }


def selector_args(items, combos=(), drinks=(), fam_alcohol=50,
                  fam_alcohol_max=100, ignore_ids=(), item_mult=(),
                  combo_mult=(), combo_chance=0.0, force=False,
                  rand15_combo=0, rand15_single=0):
    return {
        "items": list(items), "combos": list(combos),
        "drinks": list(drinks),
        "fam_alcohol": int(fam_alcohol),
        "fam_alcohol_max": int(fam_alcohol_max),
        "diff": {
            "ignore_ids": [int(x) for x in ignore_ids],
            "item_weight_mult": [[int(k), v if isinstance(v, str) else fb(v)]
                                 for k, v in item_mult],
            "combo_weight_mult": [[int(k), v if isinstance(v, str) else fb(v)]
                                  for k, v in combo_mult],
            "combo_chance": float(combo_chance),
        },
        "params": {
            "force_combo_attempt": bool(force),
            "rand15_combo": int(rand15_combo),
            "rand15_single": int(rand15_single),
        },
    }


def build_catalog_expected(repo: Path) -> dict:
    raw = repo / RAW_DIR_REL
    load = lambda n: json.loads((raw / n).read_text(encoding="utf-8"))
    dossier = json.loads(
        (repo / "analysis/gameplay/fam_runtime_recovered.json").read_text(
            encoding="utf-8"))["data_evidence"]

    def asset_id(path: str) -> int:
        return int(path.rsplit("_", 1)[-1])

    mr = load("main_game_rule.json")["assets"][0]["properties"]
    hard = mr["HardModifiers"]
    skills = dossier["fam_skills"]
    enabled_false = sorted(s["skill_item_id"] for s in skills
                           if s.get("b_is_enabled_serialized") is False)
    main_ids = [asset_id(x["asset"]) for x in mr["FamSkillItemDataAssets"]]
    suggest_ids = [i for i in range(1, 20) if i != 10]
    combo_mults = [
        [asset_id(x["SkillItem"]["asset"]), fb(float(x["Multiplier"]))]
        for x in hard["FamSkillComboWeightMultipliers"]]
    lv2 = dossier["game_levels"][1]
    drinks = {d["drink_id"]: d for d in dossier["drinks"]}
    return {
        "skill_count": len(skills),
        "drink_count": len(dossier["drinks"]),
        "cutin_count": len(dossier["fam_trick_cutin"]),
        "deck_slots": dossier["fam_skill_deck"]["slots"],
        "deck_null_slots": dossier["fam_skill_deck"]["null_slots"],
        "level_count": len(dossier["game_levels"]),
        "level_round_counts": [len(lv["rounds"])
                               for lv in dossier["game_levels"]],
        "enabled_false_ids": enabled_false,
        "not_in_main_rule_ids": [i for i in range(1, 20)
                                 if i not in main_ids],
        "not_in_suggest_ids": [i for i in range(1, 20)
                               if i not in suggest_ids],
        "suggest_ids": suggest_ids,
        "fam_skill_item_ids": main_ids,
        "ignore_ids": [asset_id(x["asset"]) for x in
                       hard["FamSkillsIgnoringFamAlcoholCondition"]],
        "combo_weight_multipliers": combo_mults,
        "fam_alcohol_max_multiplier_bits": fb(
            float(hard["FamAlcoholMaxMultiplier"])),
        "initial_alcohol_max": int(mr["InitialAlcoholMax"]),
        "level2": {
            "name": lv2["name"], "level_index": lv2["level_index"],
            "reroll_cost_base": lv2["reroll_cost_base"],
            "combo_chance_bits": O.hex64(O.f64_bits(
                float(lv2["fam_skill_combo_base_chance"]))),
            "items_count": lv2["fam_skill_items_count"],
            "combos_count": lv2["fam_skill_combos_count"],
            "random_pair_combos": lv2["random_pair_combos"],
            "random_pair_cost_percent":
                lv2["random_fam_skill_pair_cost_percent"],
        },
        "missing_skill": True, "missing_drink": True, "missing_level": True,
        "drink_10_alcohol": int(drinks[10]["alcohol"]),
        "drink_120_draw_only": bool(drinks[120]["bDrawOnlyByTransform"]),
    }


def oracle_for(kind: str, args: dict, catalog_expected: dict) -> dict:
    if kind == "eligibility_inner":
        return {"bool": O.eligible_inner(args["item"], args["drinks"])}
    if kind == "eligibility":
        return {"bool": O.eligible(args["item"], args["drinks"],
                                   args["alcohol"], args["alcohol_max"],
                                   args["ignore"])}
    if kind == "weight_scaling":
        return {"f32_bits": O.fbits(O.weight_scaling(
            args["mode"], args["fam_alcohol"], args["fam_alcohol_max"]))}
    if kind == "rng_next":
        state, unit = O.rng_state_next(int(args["state"]))
        return {"state": state, "unit_bits": O.fbits(unit)}
    if kind == "weighted_pick":
        return O.weighted_pick(
            [int(x, 16) for x in args["raw_bits"]],
            [int(x, 16) for x in args["mult_bits"]],
            args["rng_state"], args["rand15"])
    if kind == "combine_categories":
        return {"value": O.combine_categories(args["categories"])}
    if kind == "compare_op":
        return {"bool": O.compare_op(args["op"], int(args["lhs"]),
                                     int(args["rhs"]))}
    if kind == "trick_cutin_eval":
        return {"bool": O.compare_op(args["op"], args["computed_category"],
                                     args["rhs"])}
    if kind == "table_level_eval":
        return {"bool": O.compare_op(args["op"], args["table_level"],
                                     args["rhs"])}
    if kind == "cutin_branch":
        return {"branch": O.cutin_script_branch(args["computed_category"])}
    if kind == "gauge":
        return O.run_gauge(args["init"], args["ops"])
    if kind == "blessed_alcohol":
        counts = {int(k): int(v) for k, v in args["counts"]}
        return {"value": O.blessed_alcohol(counts, args["drink"])}
    if kind == "bless_drink":
        counts = {int(k): int(v) for k, v in args["counts"]}
        return O.bless_drink(counts, int(args["drink_id"]), args["drinks"],
                             int(args.get("owner_id", 7)))
    if kind == "cost_scaler":
        return {"value": O.run_cost_scaler(
            int(args["value"]), int(args["b_bits"], 16),
            int(args["c_bits"], 16))}
    if kind == "alcohol_max":
        value = O.run_alcohol_max(
            args["round_max"], int(args["mult_bits"], 16))
        # None means the current runtime hits std::llround on NaN/Inf:
        # unspecified/domain-error, so there is no dossier expectation.
        return None if value is None else {"value": value}
    if kind == "change_cost":
        return {"value": O.run_change_cost(args)}
    if kind == "reroll_cost":
        return O.run_reroll_cost(args)
    if kind == "selector":
        return O.run_selector(args)
    if kind == "catalog":
        return catalog_expected
    raise ValueError(f"unknown vector kind {kind!r}")


def native_for(kind: str, args: dict):
    if kind == "cost_scaler":
        return {"value": O.native_cost_scaler(
            int(args["value"]), int(args["b_bits"], 16),
            int(args["c_bits"], 16))}
    if kind == "alcohol_max":
        return {"value": O.native_alcohol_max(
            args["round_max"], int(args["mult_bits"], 16))}
    return None


def build_cases(repo: Path):
    raw_catalog = build_catalog_expected(repo)
    vectors: list[dict] = []
    group_counts: dict[str, int] = {}
    known_open_ids: list[str] = []
    hand_checks = [0]

    def add(kind: str, slug: str, args: dict, *, explicit=None,
            notes: str = ""):
        expect = oracle_for(kind, args, raw_catalog)
        if explicit is not None:
            if expect != explicit:
                raise AssertionError(
                    f"{kind}/{slug}: oracle {expect!r} != hand literal "
                    f"{explicit!r}")
            hand_checks[0] += 1
        native = native_for(kind, args)
        known_open = False
        native_expect = None
        if native is not None and native != expect:
            if kind not in KNOWN_OPEN_KINDS:
                raise AssertionError(
                    f"unexpected native divergence in {kind}/{slug}: "
                    f"{expect!r} vs {native!r}")
            known_open = True
            native_expect = native
        vector = {
            "id": f"{kind}.{slug}", "kind": kind, "args": args,
            "expect": expect, "known_open": known_open,
            "group": kind, "notes": notes,
        }
        if native_expect is not None:
            vector["native_expect"] = native_expect
            known_open_ids.append(vector["id"])
        vectors.append(vector)
        group_counts[kind] = group_counts.get(kind, 0) + 1
        return vector

    # ------------------------------------------------------------------
    # Eligibility inner / outer
    # ------------------------------------------------------------------
    add("eligibility_inner", "no_requirements_empty_drinks",
        {"item": item(), "drinks": []}, explicit={"bool": True})
    add("eligibility_inner", "one_special_no_drinks",
        {"item": item(required_special=1), "drinks": []},
        explicit={"bool": False})
    add("eligibility_inner", "one_special_disabled_drink",
        {"item": item(required_special=1),
         "drinks": [drink(50, enabled=False, is_special=True)]},
        explicit={"bool": False})
    add("eligibility_inner", "one_special_draw_only_transform",
        {"item": item(required_special=1),
         "drinks": [drink(120, is_special=True, draw_only_by_transform=True)]},
        explicit={"bool": False})
    add("eligibility_inner", "one_special_non_special_drink",
        {"item": item(required_special=1),
         "drinks": [drink(10, is_special=False)]},
        explicit={"bool": False})
    add("eligibility_inner", "duplicate_special_ids_count_once",
        {"item": item(required_special=2),
         "drinks": [drink(50, is_special=True),
                    drink(50, is_special=True)]},
        explicit={"bool": False})
    add("eligibility_inner", "two_distinct_special_drinks",
        {"item": item(required_special=2),
         "drinks": [drink(50, is_special=True),
                    drink(60, is_special=True)]},
        explicit={"bool": True})
    add("eligibility_inner", "required_id_present_even_disabled",
        {"item": item(required_ids=[77]),
         "drinks": [drink(77, enabled=False, is_special=False)]},
        explicit={"bool": True},
        notes="inner hard list checks DrinkID presence regardless of flags")
    add("eligibility_inner", "required_id_missing",
        {"item": item(required_ids=[77]), "drinks": [drink(10)]},
        explicit={"bool": False})
    add("eligibility_inner", "special_and_required_ids",
        {"item": item(required_special=1, required_ids=[77]),
         "drinks": [drink(50, is_special=True), drink(77)]},
        explicit={"bool": True})

    add("eligibility", "no_req_low_alcohol",
        {"item": item(), "drinks": [], "alcohol": 0, "alcohol_max": 0,
         "ignore": False}, explicit={"bool": True})
    add("eligibility", "pct_50_exact_5_of_10",
        {"item": item(required_pct=50), "drinks": [], "alcohol": 5,
         "alcohol_max": 10, "ignore": False}, explicit={"bool": True})
    add("eligibility", "pct_50_4_of_10",
        {"item": item(required_pct=50), "drinks": [], "alcohol": 4,
         "alcohol_max": 10, "ignore": False}, explicit={"bool": False})
    add("eligibility", "pct_50_zero_max",
        {"item": item(required_pct=50), "drinks": [], "alcohol": 5,
         "alcohol_max": 0, "ignore": False}, explicit={"bool": False})
    add("eligibility", "pct_50_negative_max",
        {"item": item(required_pct=50), "drinks": [], "alcohol": 5,
         "alcohol_max": -10, "ignore": False}, explicit={"bool": False})
    add("eligibility", "ignore_alcohol_bypasses_pct",
        {"item": item(required_pct=90), "drinks": [], "alcohol": 0,
         "alcohol_max": 10, "ignore": True}, explicit={"bool": True})
    add("eligibility", "ignore_does_not_bypass_inner",
        {"item": item(required_special=1, required_pct=90), "drinks": [],
         "alcohol": 0, "alcohol_max": 10, "ignore": True},
        explicit={"bool": False})
    add("eligibility", "pct_zero_always_passes_inner",
        {"item": item(required_pct=0), "drinks": [], "alcohol": -5,
         "alcohol_max": -1, "ignore": False}, explicit={"bool": True})
    add("eligibility", "int64_product_edge_7_of_14",
        {"item": item(required_pct=50), "drinks": [], "alcohol": 7,
         "alcohol_max": 14, "ignore": False}, explicit={"bool": True})
    add("eligibility", "int64_product_edge_3_of_14",
        {"item": item(required_pct=50), "drinks": [], "alcohol": 3,
         "alcohol_max": 14, "ignore": False}, explicit={"bool": False})

    # ------------------------------------------------------------------
    # Weight scaling
    # ------------------------------------------------------------------
    add("weight_scaling", "mode0", {"mode": 0, "fam_alcohol": 5,
        "fam_alcohol_max": 10}, explicit={"f32_bits": "0x3f800000"})
    add("weight_scaling", "mode256_masks_zero",
        {"mode": 256, "fam_alcohol": 5, "fam_alcohol_max": 10},
        explicit={"f32_bits": "0x3f800000"})
    add("weight_scaling", "mode1_half", {"mode": 1, "fam_alcohol": 5,
        "fam_alcohol_max": 10}, explicit={"f32_bits": "0x3f000000"})
    add("weight_scaling", "mode1_clamp_high",
        {"mode": 1, "fam_alcohol": 15, "fam_alcohol_max": 10},
        explicit={"f32_bits": "0x3f800000"})
    add("weight_scaling", "mode1_clamp_low",
        {"mode": 1, "fam_alcohol": -5, "fam_alcohol_max": 10},
        explicit={"f32_bits": "0x00000000"})
    add("weight_scaling", "mode1_max_zero",
        {"mode": 1, "fam_alcohol": 5, "fam_alcohol_max": 0},
        explicit={"f32_bits": "0x00000000"})
    add("weight_scaling", "mode1_max_negative",
        {"mode": 1, "fam_alcohol": 5, "fam_alcohol_max": -10},
        explicit={"f32_bits": "0x00000000"})
    add("weight_scaling", "mode2_half_threshold",
        {"mode": 2, "fam_alcohol": 5, "fam_alcohol_max": 10},
        explicit={"f32_bits": "0x40000000"})
    add("weight_scaling", "mode2_below_threshold",
        {"mode": 2, "fam_alcohol": 4, "fam_alcohol_max": 10},
        explicit={"f32_bits": "0x3f800000"})
    add("weight_scaling", "mode2_max_zero",
        {"mode": 2, "fam_alcohol": 5, "fam_alcohol_max": 0},
        explicit={"f32_bits": "0x3f800000"})
    add("weight_scaling", "mode3_default",
        {"mode": 3, "fam_alcohol": 5, "fam_alcohol_max": 10},
        explicit={"f32_bits": "0x3f800000"})
    add("weight_scaling", "mode_neg1_default",
        {"mode": -1, "fam_alcohol": 5, "fam_alcohol_max": 10},
        explicit={"f32_bits": "0x3f800000"})
    add("weight_scaling", "mode1_one_third_bits",
        {"mode": 1, "fam_alcohol": 1, "fam_alcohol_max": 3},
        explicit={"f32_bits": "0x3eaaaaab"})

    # ------------------------------------------------------------------
    # RNG + weighted pick
    # ------------------------------------------------------------------
    for state in (0, 1, -1, 0x7FFFFFFF, -0x80000000):
        add("rng_next", f"state_{state}", {"state": state})
    add("rng_next", "state_zero_literal", {"state": 0},
        explicit={"state": 0x3619636B, "unit_bits": "0x3e586588"})

    wp = "weighted_pick"
    add(wp, "empty", {"raw_bits": [], "mult_bits": [], "rng_state": None,
        "rand15": None}, explicit={"found": False, "index": 0, "rng_state": 0})
    add(wp, "zero_total", {"raw_bits": [fb(0.0), fb(0.0)], "mult_bits": [],
        "rng_state": None, "rand15": 0},
        explicit={"found": False, "index": 0, "rng_state": 0})
    add(wp, "equal_weights_rand0_picks_first",
        {"raw_bits": [fb(1.0), fb(1.0)], "mult_bits": [], "rng_state": None,
         "rand15": 0}, explicit={"found": True, "index": 0, "rng_state": 0})
    add(wp, "boundary_rand16384_inclusive",
        {"raw_bits": [fb(1.0), fb(1.0)], "mult_bits": [], "rng_state": None,
         "rand15": 16384}, explicit={"found": True, "index": 0, "rng_state": 0})
    add(wp, "boundary_rand16385_second",
        {"raw_bits": [fb(1.0), fb(1.0)], "mult_bits": [], "rng_state": None,
         "rand15": 16385}, explicit={"found": True, "index": 1, "rng_state": 0})
    add(wp, "rand32767_last",
        {"raw_bits": [fb(1.0), fb(1.0)], "mult_bits": [], "rng_state": None,
         "rand15": 32767}, explicit={"found": True, "index": 1, "rng_state": 0})
    add(wp, "rand_neg1_masks_32767",
        {"raw_bits": [fb(1.0), fb(1.0)], "mult_bits": [], "rng_state": None,
         "rand15": -1}, explicit={"found": True, "index": 1, "rng_state": 0})
    add(wp, "rand32768_masks_zero",
        {"raw_bits": [fb(1.0), fb(1.0)], "mult_bits": [], "rng_state": None,
         "rand15": 32768}, explicit={"found": True, "index": 0, "rng_state": 0})
    add(wp, "scaled_mult_first",
        {"raw_bits": [fb(1.0), fb(1.0)], "mult_bits": [fb(2.0), fb(0.0)],
         "rng_state": None, "rand15": 16384},
        explicit={"found": True, "index": 0, "rng_state": 0})
    add(wp, "scaled_mult_zero_skips",
        {"raw_bits": [fb(1.0), fb(1.0)], "mult_bits": [fb(0.0), fb(2.0)],
         "rng_state": None, "rand15": 0},
        explicit={"found": True, "index": 1, "rng_state": 0})
    add(wp, "scaled_all_zero_falls_back_raw",
        {"raw_bits": [fb(2.0), fb(1.0)], "mult_bits": [fb(0.0), fb(0.0)],
         "rng_state": None, "rand15": 32767},
        explicit={"found": True, "index": 1, "rng_state": 0})
    add(wp, "negative_raw_negative_mult_fallback_scaled",
        {"raw_bits": [fb(-10.0), fb(-10.0)],
         "mult_bits": [fb(-1.0), fb(-1.0)], "rng_state": None,
         "rand15": 16384},
        explicit={"found": True, "index": 0, "rng_state": 0})
    add(wp, "missing_mult_defaults_one",
        {"raw_bits": [fb(2.0), fb(1.0)], "mult_bits": [fb(1.0)],
         "rng_state": None, "rand15": 32767},
        explicit={"found": True, "index": 1, "rng_state": 0})
    add(wp, "nan_raw_weight_no_pick",
        {"raw_bits": [O.hex32(O.F32_NAN_BITS), fb(1.0)], "mult_bits": [],
         "rng_state": None, "rand15": 0},
        explicit={"found": False, "index": 0, "rng_state": 0})
    add(wp, "nan_mult_falls_back_raw",
        {"raw_bits": [fb(1.0), fb(1.0)],
         "mult_bits": [O.hex32(O.F32_NAN_BITS)], "rng_state": None,
         "rand15": 16384},
        explicit={"found": True, "index": 0, "rng_state": 0})
    add(wp, "zero_weight_first_skipped",
        {"raw_bits": [fb(0.0), fb(1.0)], "mult_bits": [], "rng_state": None,
         "rand15": 0}, explicit={"found": True, "index": 1, "rng_state": 0})
    add(wp, "rng_state_advances", {"raw_bits": [fb(1.0), fb(1.0)],
        "mult_bits": [], "rng_state": 0, "rand15": 0})
    add(wp, "rng_state_ignores_rand15", {"raw_bits": [fb(1.0), fb(1.0)],
        "mult_bits": [], "rng_state": 1, "rand15": 32767})
    add(wp, "rng_state_not_advanced_when_total_zero",
        {"raw_bits": [], "mult_bits": [], "rng_state": 123, "rand15": 0},
        explicit={"found": False, "index": 0, "rng_state": 123})

    # ------------------------------------------------------------------
    # Cut-in category combiner
    # ------------------------------------------------------------------
    cc = "combine_categories"
    for slug, cats, val in [
        ("empty", [], 0), ("only_null", [None], 0),
        ("single_0", [0], 0), ("single_1", [1], 1),
        ("single_2", [2], 2), ("single_3", [3], 3),
        ("single_4_out_of_range", [4], 0),
        ("null_then_1", [None, 1], 1),
        ("two_nulls_then_2", [None, None, 2], 2),
        ("zero_and_one_mixed_is_null", [0, 1], 0),
        ("null_zero_one_mixed_is_null", [None, 0, 1], 0),
        ("zero_then_nulls", [0, None, None], 0),
        ("bottle_rule", [1, 2], 5), ("rule_bottle_sorted", [2, 1], 5),
        ("bottle_bottle", [1, 1], 4), ("bottle_card", [1, 3], 6),
        ("rule_rule", [2, 2], 7), ("rule_card", [2, 3], 8),
        ("card_card", [3, 3], 9),
        ("third_category_ignored", [3, 1, 2], 6),
        ("null_skipped_then_pair", [None, 1, 2], 5),
        ("null_zero_zero", [None, 0, 0], 0),
        ("uint8_wrap_256", [256, 1], 0),
        ("uint8_wrap_257", [257, 1], 4),
        ("negative_wraps_255", [-1, 1], 6),
        ("null_one_zero_mixed", [None, 1, 0], 0),
    ]:
        add(cc, slug, {"categories": cats}, explicit={"value": val})

    # ------------------------------------------------------------------
    # Comparators + cut-in conditions
    # ------------------------------------------------------------------
    for op, lhs, rhs, val in [
        (0, 5, 5, True), (0, 5, 6, False),
        (1, 5, 6, True), (1, 5, 5, False),
        (2, -1, 0, True), (2, 0, 0, False),
        (3, 0, 0, True), (3, 1, 0, False),
        (4, 1, 0, True), (4, 0, 0, False),
        (5, 0, 0, True), (5, -1, 0, False),
        (6, 1, 1, False), (7, 1, 1, False), (255, 1, 1, False),
        (256, 5, 5, True), (257, 5, 6, True), (-1, 1, 1, False),
    ]:
        add("compare_op", f"op{op}_{lhs}_{rhs}",
            {"op": op, "lhs": str(lhs), "rhs": str(rhs)},
            explicit={"bool": val})
    i64_min = -9223372036854775808
    i64_max = 9223372036854775807
    add("compare_op", "int64_max_gt_min",
        {"op": 4, "lhs": str(i64_max), "rhs": str(i64_min)},
        explicit={"bool": True})
    add("compare_op", "int64_min_lt_max",
        {"op": 2, "lhs": str(i64_min), "rhs": str(i64_max)},
        explicit={"bool": True})
    add("compare_op", "int64_eq_large",
        {"op": 0, "lhs": "4294967296", "rhs": "4294967296"},
        explicit={"bool": True})
    add("compare_op", "int64_ne_2pow32",
        {"op": 1, "lhs": "4294967296", "rhs": "0"},
        explicit={"bool": True})
    add("trick_cutin_eval", "none_eq_none_fullscreen",
        {"computed_category": 0, "op": 0, "rhs": 0},
        explicit={"bool": True})
    add("trick_cutin_eval", "bottle_ne_none",
        {"computed_category": 1, "op": 0, "rhs": 0},
        explicit={"bool": False})
    add("table_level_eval", "level5_ge_5",
        {"table_level": 5, "op": 5, "rhs": 5}, explicit={"bool": True})
    add("table_level_eval", "invalid_op_false",
        {"table_level": 5, "op": 9, "rhs": 5}, explicit={"bool": False})
    add("cutin_branch", "category0", {"computed_category": 0},
        explicit={"branch": "fullscreen_movie"})
    add("cutin_branch", "category1", {"computed_category": 1},
        explicit={"branch": "in_scene_cutin"})
    add("cutin_branch", "category4", {"computed_category": 4},
        explicit={"branch": "in_scene_cutin"})

    # ------------------------------------------------------------------
    # Fam rule gauge scenarios
    # ------------------------------------------------------------------
    def gauge_case(slug, init, ops, expected=None):
        add("gauge", slug, {"init": init, "ops": ops}, explicit=expected)

    gauge_case("set2", {"gauge": 0, "overflow": 0, "max_field": 3},
               [{"op": "set", "value": 2}],
               {"gauge": 2, "overflow": 0, "max": 3, "is_full": False,
                "broadcasts": [[2, 3]]})
    gauge_case("set_same_no_broadcast",
               {"gauge": 0, "overflow": 0, "max_field": 3},
               [{"op": "set", "value": 2}, {"op": "set", "value": 2}],
               {"gauge": 2, "overflow": 0, "max": 3, "is_full": False,
                "broadcasts": [[2, 3]]})
    gauge_case("set_high_clamps_full",
               {"gauge": 0, "overflow": 0, "max_field": 3},
               [{"op": "set", "value": 9}],
               {"gauge": 3, "overflow": 0, "max": 3, "is_full": True,
                "broadcasts": [[3, 3]]})
    gauge_case("max_field_zero_means_one",
               {"gauge": 0, "overflow": 0, "max_field": 0},
               [{"op": "set", "value": 5}],
               {"gauge": 1, "overflow": 0, "max": 1, "is_full": True,
                "broadcasts": [[1, 1]]})
    gauge_case("max_field_negative_means_one",
               {"gauge": 0, "overflow": 0, "max_field": -5},
               [{"op": "set", "value": 5}],
               {"gauge": 1, "overflow": 0, "max": 1, "is_full": True,
                "broadcasts": [[1, 1]]})
    gauge_case("set_negative_clamps_zero",
               {"gauge": 2, "overflow": 0, "max_field": 3},
               [{"op": "set", "value": -1}],
               {"gauge": 0, "overflow": 0, "max": 3, "is_full": False,
                "broadcasts": [[0, 3]]})
    gauge_case("add_zero_and_negative_ignored",
               {"gauge": 1, "overflow": 0, "max_field": 3},
               [{"op": "add", "value": 0}, {"op": "add", "value": -2}],
               {"gauge": 1, "overflow": 0, "max": 3, "is_full": False,
                "broadcasts": []})
    gauge_case("add1", {"gauge": 0, "overflow": 0, "max_field": 3},
               [{"op": "add", "value": 1}],
               {"gauge": 1, "overflow": 0, "max": 3, "is_full": False,
                "broadcasts": [[1, 3]]})
    gauge_case("add_chain_overflow",
               {"gauge": 0, "overflow": 0, "max_field": 3},
               [{"op": "add", "value": 2}, {"op": "add", "value": 2},
                {"op": "add", "value": 2}],
               {"gauge": 3, "overflow": 3, "max": 3, "is_full": True,
                "broadcasts": [[2, 3], [3, 3]]})
    gauge_case("reset_carries_partial_overflow",
               {"gauge": 3, "overflow": 1, "max_field": 3},
               [{"op": "reset"}],
               {"gauge": 1, "overflow": 0, "max": 3, "is_full": False,
                "broadcasts": [[1, 3]]})
    gauge_case("reset_full_no_overflow",
               {"gauge": 3, "overflow": 0, "max_field": 3},
               [{"op": "reset"}],
               {"gauge": 0, "overflow": 0, "max": 3, "is_full": False,
                "broadcasts": [[0, 3]]})
    gauge_case("reset_not_full_drops_overflow",
               {"gauge": 1, "overflow": 2, "max_field": 3},
               [{"op": "reset"}],
               {"gauge": 0, "overflow": 0, "max": 3, "is_full": False,
                "broadcasts": [[0, 3]]})
    gauge_case("negative_overflow_cleared_on_add",
               {"gauge": 1, "overflow": -5, "max_field": 3},
               [{"op": "add", "value": 2}],
               {"gauge": 0, "overflow": 0, "max": 3, "is_full": False,
                "broadcasts": [[0, 3]]})
    gauge_case("add_clamps_overflow_int32_max",
               {"gauge": 3, "overflow": 0x7FFFFFFF, "max_field": 3},
               [{"op": "add", "value": 1}],
               {"gauge": 3, "overflow": 0x7FFFFFFF, "max": 3,
                "is_full": True, "broadcasts": []})
    gauge_case("reset_carry_from_huge_overflow",
               {"gauge": 3, "overflow": 0x7FFFFFFF, "max_field": 3},
               [{"op": "reset"}],
               {"gauge": 3, "overflow": 0x7FFFFFFC, "max": 3,
                "is_full": True, "broadcasts": []})
    gauge_case("max5_add3_then_add3",
               {"gauge": 0, "overflow": 0, "max_field": 5},
               [{"op": "add", "value": 3}, {"op": "add", "value": 3}],
               {"gauge": 5, "overflow": 1, "max": 5, "is_full": True,
                "broadcasts": [[3, 5], [5, 5]]})

    # ------------------------------------------------------------------
    # Drink blessing
    # ------------------------------------------------------------------
    def bless_args(counts, drink_id, alcohol, applied=0, flags=0,
                   skip=False, owner=7, extra_drinks=()):
        d = {"drink_id": drink_id, "alcohol": alcohol, "applied": applied,
             "flags": flags, "skip_applied": skip, "owner_id": owner}
        return d

    def ba(slug, counts, drink_id, alcohol, applied=0, expected=None,
           **kw):
        d = bless_args(counts, drink_id, alcohol, applied, **kw)
        add("blessed_alcohol", slug,
            {"counts": [[k, v] for k, v in counts],
             "drink": {"drink_id": d["drink_id"], "alcohol": alcohol,
                       "applied": applied, "flags": d["flags"],
                       "skip_applied": d["skip_applied"],
                       "owner_id": d["owner_id"]}},
            explicit={"value": expected} if expected is not None else None)

    ba("missing_count", [], 10, 10, expected=10)
    ba("count3_applied1_shift2", [[10, 3]], 10, 10, 1, expected=40)
    ba("count16_applied0_shift16", [[10, 16]], 10, 10, 0, expected=655360)
    ba("count20_capped16", [[10, 20]], 10, 10, 0, expected=655360)
    ba("count5_applied5_no_shift", [[10, 5]], 10, 10, 5, expected=10)
    ba("count5_applied7_negative_clamped0", [[10, 5]], 10, 10, 7,
       expected=10)
    ba("count2_applied_neg2_shift4", [[10, 2]], 10, 10, -2, expected=160)
    ba("count1_alcohol80_no_99_clamp", [[10, 1]], 10, 80, 0, expected=160)
    ba("wrap_i32_to_zero", [[10, 2]], 10, 1073741824, 0, expected=0)
    ba("negative_alcohol", [[10, 1]], 10, -5, 0, expected=-10)
    ba("negative_count_clamps_shift0", [[10, -3]], 10, 10, 0, expected=10)
    ba("applied_neg20_clamps_shift16", [[10, 1]], 10, 10,
       -20, expected=655360)
    ba("count2_applied1_shift1", [[10, 2]], 10, 10, 1, expected=20)

    def bd(slug, counts, drink_id, drinks, owner_id=7, expected=None):
        add("bless_drink", slug,
            {"counts": [[k, v] for k, v in counts], "drink_id": drink_id,
             "drinks": drinks, "owner_id": owner_id}, explicit=expected)

    d10 = {"drink_id": 10, "alcohol": 10, "applied": 0, "flags": 0,
           "skip_applied": False, "owner_id": 7}
    bd("first_blessing_doubles",
       [], 10, [dict(d10)],
       expected={"updated": 1, "new_count": 1, "counts": [[10, 1]],
                 "drinks": [[10, 20, 1, 7]]})
    bd("count4_applied2_three_steps",
       [[10, 4]], 10, [dict(d10, alcohol=10, applied=2)],
       expected={"updated": 1, "new_count": 5, "counts": [[10, 5]],
                 "drinks": [[10, 80, 5, 7]]})
    bd("positive_clamp_99",
       [], 10, [dict(d10, alcohol=60)],
       expected={"updated": 1, "new_count": 1, "counts": [[10, 1]],
                 "drinks": [[10, 99, 1, 7]]})
    bd("negative_clamp_neg99",
       [], 10, [dict(d10, alcohol=-60)],
       expected={"updated": 1, "new_count": 1, "counts": [[10, 1]],
                 "drinks": [[10, -99, 1, 7]]})
    bd("cap16_from15_clamps_to_99",
       [[10, 15]], 10, [dict(d10, alcohol=1)],
       expected={"updated": 1, "new_count": 16, "counts": [[10, 16]],
                 "drinks": [[10, 99, 16, 7]]})
    bd("already_cap16_noop",
       [[10, 16]], 10, [dict(d10, alcohol=12)],
       expected={"updated": 0, "new_count": 16, "counts": [[10, 16]],
                 "drinks": [[10, 12, 0, 7]]})
    bd("already_count20_noop",
       [[10, 20]], 10, [dict(d10, alcohol=12)],
       expected={"updated": 0, "new_count": 20, "counts": [[10, 20]],
                 "drinks": [[10, 12, 0, 7]]})
    bd("wrong_drink_id_skipped",
       [], 10, [dict(d10, drink_id=11, alcohol=12)],
       expected={"updated": 0, "new_count": 1, "counts": [[10, 1]],
                 "drinks": [[11, 12, 0, 7]]})
    bd("wrong_owner_skipped",
       [], 10, [dict(d10, owner_id=8, alcohol=12)],
       expected={"updated": 0, "new_count": 1, "counts": [[10, 1]],
                 "drinks": [[10, 12, 0, 8]]})
    for flag in (0x10200000, 0x10000000, 0x00200000):
        bd(f"skip_flag_{flag:08x}", [], 10,
           [dict(d10, flags=flag, alcohol=12)],
           expected={"updated": 0, "new_count": 1, "counts": [[10, 1]],
                     "drinks": [[10, 12, 0, 7]]})
    bd("unrelated_flag_not_skipped", [], 10,
       [dict(d10, flags=0x1, alcohol=12)],
       expected={"updated": 1, "new_count": 1, "counts": [[10, 1]],
                 "drinks": [[10, 24, 1, 7]]})
    bd("skip_applied_true", [], 10,
       [dict(d10, skip_applied=True, alcohol=12)],
       expected={"updated": 0, "new_count": 1, "counts": [[10, 1]],
                 "drinks": [[10, 12, 0, 7]]})
    bd("old_applied_at_cap_skipped",
       [], 10, [dict(d10, applied=1, alcohol=12)],
       expected={"updated": 0, "new_count": 1, "counts": [[10, 1]],
                 "drinks": [[10, 12, 1, 7]]})
    bd("negative_applied_two_steps",
       [], 10, [dict(d10, applied=-1, alcohol=10)],
       expected={"updated": 1, "new_count": 1, "counts": [[10, 1]],
                 "drinks": [[10, 40, 1, 7]]})
    bd("multiple_one_skipped_updated1",
       [], 10, [dict(d10), dict(d10, drink_id=20),
                dict(d10, flags=0x10200000)],
       expected={"updated": 1, "new_count": 1, "counts": [[10, 1]],
                 "drinks": [[10, 20, 1, 7], [20, 10, 0, 7],
                            [10, 10, 0, 7]]})
    bd("negative_old_count_edge",
       [[10, -1]], 10, [dict(d10)],
       expected={"updated": 0, "new_count": 0, "counts": [[10, 0]],
                 "drinks": [[10, 10, 0, 7]]})

    # ------------------------------------------------------------------
    # Cost scaler: current dossier runtime vs native 0x144decd20
    # ------------------------------------------------------------------
    def cost_case(slug, value, b_bits, c_bits, explicit=None, notes=""):
        add("cost_scaler", slug,
            {"value": str(int(value)), "b_bits": b_bits, "c_bits": c_bits},
            explicit=explicit, notes=notes)

    b1 = f64b(1.0)
    c_half_f = f64b(O.f32(0.5))
    cost_case("100_1_0p5f", 100, b1, c_half_f, {"value": 50})
    cost_case("100_1_0p9f_widened", 100, b1, f64b(O.f32(0.9)),
              {"value": 89}, "float32 0.9f widened; both floor to 89")
    cost_case("100_1_1", 100, b1, f64b(1.0), {"value": 100})
    cost_case("0_1_1", 0, b1, f64b(1.0), {"value": 0})
    cost_case("1_0p5_0p5", 1, f64b(0.5), f64b(0.5), {"value": 0})
    cost_case("3_1p5_1", 3, f64b(1.5), f64b(1.0), {"value": 4})
    cost_case("7_0p3f_0p5", 7, f64b(O.f32(0.3)), c_half_f,
              {"value": 1})
    cost_case("negative_value_clamps_0", -5, b1, f64b(1.0),
              {"value": 0})
    cost_case("nan_b_fallback_1", 100, f64b(float("nan")), f64b(1.0),
              {"value": 100})
    cost_case("inf_b_fallback_1", 100, f64b(float("inf")), f64b(1.0),
              {"value": 100})
    cost_case("negative_b_fallback_1", 100, f64b(-1.0), f64b(1.0),
              {"value": 100})
    cost_case("negative_zero_c", 100, b1, f64b(-0.0), {"value": 0})
    cost_case("c_0p9_double_width_open", 100, b1, f64b(0.9),
              {"value": 90}, "double 0.9 -> current 90, native f32 -> 89")
    cost_case("c_negative_fallback_open", 100, b1, f64b(-1.0),
              {"value": 90}, "native fallback 1.0f -> 100")
    cost_case("c_nan_fallback_open", 100, b1, f64b(float("nan")),
              {"value": 90}, "native fallback 1.0f -> 100")
    cost_case("c_inf_fallback_open", 100, b1, f64b(float("inf")),
              {"value": 90}, "native fallback 1.0f -> 100")
    cost_case("cap_1e9_open", 1000000000, b1, f64b(1.0),
              {"value": 600000000}, "native clamp 2147483647")
    cost_case("cap_600000001_open", 600000001, b1, f64b(1.0),
              {"value": 600000000})
    cost_case("cap_3e9_open", 3000000000, b1, f64b(1.0),
              {"value": 600000000})
    cost_case("cap_1e12_open", 1000000000000, b1, f64b(1.0),
              {"value": 600000000})
    cost_case("b2_c0p9_double_open", 100, f64b(2.0), f64b(0.9),
              {"value": 180}, "current 180, native 179")
    cost_case("huge_double_becomes_f32_inf_open", 1000000000,
              f64b(1e308), f64b(1e308), {"value": 600000000},
              "current prod inf cap 6e8; native casts to f32 inf -> 1.0")
    cost_case("precision_0p29_double_open", 100, f64b(0.29), f64b(1.0))

    # ------------------------------------------------------------------
    # Current Fam alcohol max: dossier llround vs native 0x144df0df0
    # ------------------------------------------------------------------
    def am(slug, round_max, mult, explicit=None, notes=""):
        bits = mult if isinstance(mult, str) else fb(mult)
        add("alcohol_max", slug,
            {"round_max": round_max, "mult_bits": bits},
            explicit=explicit, notes=notes)

    am("missing_round_default_12", None, 1.5, {"value": 12})
    am("7_x_1p5_open", 7, 1.5, {"value": 11},
       "current llround 11; native floor 10")
    am("9_x_1p5_open", 9, 1.5, {"value": 14})
    am("11_x_1p5_open", 11, 1.5, {"value": 17})
    am("13_x_1p5_open", 13, 1.5, {"value": 20})
    am("23_x_1p5_open", 23, 1.5, {"value": 35})
    am("25_x_1p5_open", 25, 1.5, {"value": 38})
    am("1_x_1p5_open", 1, 1.5, {"value": 2}, "native max(1,1)=1")
    am("5_x_1p5_open", 5, 1.5, {"value": 8})
    am("3_x_1p5_open", 3, 1.5, {"value": 5}, "native 4")
    am("2_x_1p5_match", 2, 1.5, {"value": 3})
    am("6_x_1p5_match", 6, 1.5, {"value": 9})
    am("258_x_1p5_match", 258, 1.5, {"value": 387})
    am("258_x_1p1f_open", 258, 1.1, {"value": 284}, "native 283")
    am("10_x_1p1f_match", 10, 1.1, {"value": 11})
    am("15_x_1p1f_open", 15, 1.1, {"value": 17}, "native 16")
    am("14_x_0p75f_open", 14, 0.75, {"value": 11}, "native 10")
    am("5_x_0p75f_open", 5, 0.75, {"value": 4}, "native 3")
    am("2_x_0p75f_open", 2, 0.75, {"value": 2}, "native 1")
    am("7_x_0_match", 7, 0.0, {"value": 1})
    am("7_x_1_match", 7, 1.0, {"value": 7})
    am("7_x_neg1_open", 7, -1.0, {"value": 1},
       "current llround(-7) clamps 1; native sanitizes mult to 1.0")
    am("7_x_nan_open", 7, O.hex32(O.F32_NAN_BITS), None,
       "current std::llround(NaN) unspecified; native 7")
    am("7_x_posinf_open", 7, O.hex32(O.F32_INF_BITS), None)
    am("7_x_neginf_open", 7, O.hex32(O.F32_NEG_INF_BITS), None)
    am("0_x_1p5_match", 0, 1.5, {"value": 1})
    am("neg3_x_1p5_match", -3, 1.5, {"value": 1})
    am("intmax_x_1_match", 0x7FFFFFFF, 1.0, {"value": 0x7FFFFFFF})
    am("2_x_0p5_match", 2, 0.5, {"value": 1})
    am("14_x_0p5_match", 14, 0.5, {"value": 7})
    am("19_x_0p1f_open", 19, 0.1, {"value": 2}, "native floor 1")

    # ------------------------------------------------------------------
    # Rule change cost + reroll cost (normal edge inputs only; the two
    # scaler defects are exercised directly above and owned by agent-32)
    # ------------------------------------------------------------------
    def chg(slug, *, has_combo=False, cached=-1, level_combos=False,
            lookup=-1, change_count=0, base=0, price=1.0, mult=1.0,
            explicit=None):
        add("change_cost", slug, {
            "has_combo_or_partner": has_combo, "combo_cost_cached": cached,
            "level_has_combos": level_combos, "combo_cost_lookup": lookup,
            "change_count": change_count, "base_change_cost": base,
            "price_scale_bits": f64b(price),
            "fam_rule_change_mult_bits": f64b(mult),
        }, explicit=explicit)

    chg("base100_count0", base=100, change_count=0, explicit={"value": 100})
    chg("base100_count2", base=100, change_count=2,
        explicit={"value": 300})
    chg("count_neg1_gives_zero_multiplier", base=100, change_count=-1,
        explicit={"value": 0})
    chg("count_neg5_clamped_zero", base=100, change_count=-5,
        explicit={"value": 0})
    chg("negative_base_clamped_zero", base=-50, change_count=2,
        explicit={"value": 0})
    chg("combo_cached_wins", has_combo=True, level_combos=True,
        cached=200, lookup=999, explicit={"value": 200})
    chg("combo_cached_minus1_uses_lookup", has_combo=True,
        level_combos=True, cached=-1, lookup=300, explicit={"value": 300})
    chg("combo_negative_lookup_clamped", has_combo=True,
        level_combos=True, cached=-1, lookup=-5, explicit={"value": 0})
    chg("combo_without_level_combos_falls_back", has_combo=True,
        level_combos=False, cached=200, lookup=999, base=100,
        explicit={"value": 100})
    chg("no_combo_ignores_combo_fields", has_combo=False,
        level_combos=True, cached=200, lookup=999, base=100,
        explicit={"value": 100})
    chg("price_half_rounds_down", base=101, price=0.5,
        explicit={"value": 50})
    chg("combo_cached_zero", has_combo=True, level_combos=True,
        cached=0, lookup=999, explicit={"value": 0})

    def rr(slug, *, base=10, change=0, cache_epoch=0, current_epoch=0,
           cached_max=0, free=0, price=1.0, mult=1.0, explicit=None):
        add("reroll_cost", slug, {
            "base_cost": base, "change_count": change,
            "cache_epoch": cache_epoch, "current_epoch": current_epoch,
            "cached_max": cached_max, "free_count": free,
            "price_scale_bits": f64b(price), "reroll_mult_bits": f64b(mult),
        }, explicit=explicit)

    rr("first_reroll_no_cache_cost0",
       explicit={"cost": 0, "cached_epoch": 0, "cached_max": 0})
    rr("epoch_mismatch_resets_delta", cache_epoch=1, current_epoch=2,
       change=4, cached_max=1,
       explicit={"cost": 0, "cached_epoch": 2, "cached_max": 4})
    # D1 (p87 agent-11): the native same-epoch count>=cached_max branch
    # computes delta but skips both cache stores, so cached_max is unchanged.
    rr("same_epoch_delta2", cache_epoch=0, current_epoch=0, change=3,
       cached_max=1, base=10,
       explicit={"cost": 20, "cached_epoch": 0, "cached_max": 1})
    rr("same_epoch_below_cached_max", change=3, cached_max=5,
       explicit={"cost": 0, "cached_epoch": 0, "cached_max": 3})
    rr("same_epoch_equal_cached_max", change=3, cached_max=3,
       explicit={"cost": 0, "cached_epoch": 0, "cached_max": 3})
    rr("free_count_covers_delta", change=3, cached_max=1, free=2,
       explicit={"cost": 0, "cached_epoch": 0, "cached_max": 1})
    rr("free_count_partial", change=3, cached_max=1, free=1,
       explicit={"cost": 10, "cached_epoch": 0, "cached_max": 1})
    rr("negative_free_count_clamped0", change=3, cached_max=1, free=-5,
       explicit={"cost": 20, "cached_epoch": 0, "cached_max": 1})
    rr("negative_base_clamped0", base=-10, change=3, cached_max=1,
       explicit={"cost": 0, "cached_epoch": 0, "cached_max": 1})
    rr("cached_max_minus1_delta1", change=0, cached_max=-1, base=10,
       explicit={"cost": 10, "cached_epoch": 0, "cached_max": -1})
    rr("epoch_mismatch_negative_cached", change=0, cache_epoch=0,
       current_epoch=2, cached_max=-50,
       explicit={"cost": 0, "cached_epoch": 2, "cached_max": 0})
    rr("change_count_neg2_clamped0", change=-2, cached_max=-1, base=10,
       explicit={"cost": 10, "cached_epoch": 0, "cached_max": -1})
    rr("change_equal_cached5", change=5, cached_max=5, base=10,
       explicit={"cost": 0, "cached_epoch": 0, "cached_max": 5})

    # ------------------------------------------------------------------
    # Skill selector
    # ------------------------------------------------------------------
    def sel(slug, args, explicit=None, notes=""):
        add("selector", slug, args, explicit=explicit, notes=notes)

    pair_items = [sitem(1), sitem(2)]
    sel("force_explicit_pair",
        selector_args(pair_items, [scombo(0, 1, change_cost=250)], force=True),
        {"item_id": 1, "partner_id": 2, "is_combo": True, "combo_cost": 250})
    sel("force_partnerless_combo_skipped",
        selector_args(pair_items, [scombo(0, -1, change_cost=250)],
                      force=True),
        {"item_id": 1, "partner_id": None, "is_combo": False,
         "combo_cost": -1})
    sel("partner_same_as_item_skipped",
        selector_args(pair_items, [scombo(0, 0)], force=True),
        {"item_id": 1, "partner_id": None, "is_combo": False,
         "combo_cost": -1})
    sel("item_disabled_combo_skipped",
        selector_args([sitem(1, enabled=False), sitem(2)],
                      [scombo(0, 1)], force=True),
        {"item_id": 2, "partner_id": None, "is_combo": False,
         "combo_cost": -1})
    sel("partner_ineligible_combo_skipped",
        selector_args([sitem(1), sitem(2, req_pct=90)],
                      [scombo(0, 1)], force=True),
        {"item_id": 1, "partner_id": None, "is_combo": False,
         "combo_cost": -1})
    sel("ignore_ids_allows_partner_combo",
        selector_args([sitem(1), sitem(2, req_pct=90)],
                      [scombo(0, 1, change_cost=5)], force=True,
                      ignore_ids=[2]),
        {"item_id": 1, "partner_id": 2, "is_combo": True,
         "combo_cost": 5})
    combo_items4 = [sitem(1), sitem(2), sitem(3), sitem(4)]
    combo4 = [scombo(0, 1, weight=2.0, change_cost=10),
              scombo(2, 3, weight=4.0, change_cost=20)]
    sel("combo_pick_boundary_first",
        selector_args(combo_items4, combo4, force=True, rand15_combo=0),
        {"item_id": 1, "partner_id": 2, "is_combo": True,
         "combo_cost": 10})
    sel("combo_pick_boundary_second",
        selector_args(combo_items4, combo4, force=True,
                      rand15_combo=16384),
        {"item_id": 3, "partner_id": 4, "is_combo": True,
         "combo_cost": 20})
    sel("combo_multipliers_change_winner",
        selector_args(combo_items4, combo4, force=True,
                      rand15_combo=16384, item_mult=[(1, 3.0)],
                      combo_mult=[(2, 2.0)]),
        {"item_id": 1, "partner_id": 2, "is_combo": True,
         "combo_cost": 10})
    sel("item_mult_not_partner_and_combo_mult",
        selector_args(combo_items4, combo4, force=True,
                      rand15_combo=16384, item_mult=[(2, 3.0)],
                      combo_mult=[(1, 2.0)]),
        {"item_id": 3, "partner_id": 4, "is_combo": True,
         "combo_cost": 20})
    sel("combo_rand_neg1_masks_to_32767",
        selector_args(combo_items4, combo4, force=True,
                      rand15_combo=-1),
        {"item_id": 3, "partner_id": 4, "is_combo": True,
         "combo_cost": 20})
    sel("chance_equal_roll_strict_single",
        selector_args(pair_items, [scombo(0, 1, change_cost=5)],
                      combo_chance=0.5, fam_alcohol=50,
                      fam_alcohol_max=100, rand15_combo=8192),
        {"item_id": 1, "partner_id": None, "is_combo": False,
         "combo_cost": -1})
    sel("chance_just_above_roll_combo",
        selector_args(pair_items, [scombo(0, 1, change_cost=5)],
                      combo_chance=0.5, fam_alcohol=50,
                      fam_alcohol_max=100, rand15_combo=8191),
        {"item_id": 1, "partner_id": 2, "is_combo": True,
         "combo_cost": 5})
    sel("chance_ratio_zero_when_max0",
        selector_args(pair_items, [scombo(0, 1, change_cost=5)],
                      combo_chance=1.0, fam_alcohol=50,
                      fam_alcohol_max=0, rand15_combo=0),
        {"item_id": 1, "partner_id": None, "is_combo": False,
         "combo_cost": -1})
    sel("chance_ratio_zero_when_alcohol_negative",
        selector_args(pair_items, [scombo(0, 1, change_cost=5)],
                      combo_chance=1.0, fam_alcohol=-5,
                      fam_alcohol_max=100, rand15_combo=0),
        {"item_id": 1, "partner_id": None, "is_combo": False,
         "combo_cost": -1})
    sel("chance_ratio_clamped_one_below",
        selector_args(pair_items, [scombo(0, 1, change_cost=5)],
                      combo_chance=0.2, fam_alcohol=200,
                      fam_alcohol_max=100, rand15_combo=6553),
        {"item_id": 1, "partner_id": 2, "is_combo": True,
         "combo_cost": 5})
    sel("chance_ratio_clamped_one_equal",
        selector_args(pair_items, [scombo(0, 1, change_cost=5)],
                      combo_chance=0.2, fam_alcohol=200,
                      fam_alcohol_max=100, rand15_combo=6554),
        {"item_id": 1, "partner_id": None, "is_combo": False,
         "combo_cost": -1})
    sel("chance_zero_no_combo",
        selector_args(pair_items, [scombo(0, 1)], combo_chance=0.0,
                      rand15_combo=0),
        {"item_id": 1, "partner_id": None, "is_combo": False,
         "combo_cost": -1})
    sel("force_bypasses_zero_chance",
        selector_args(pair_items, [scombo(0, 1, change_cost=9)],
                      combo_chance=0.0, force=True),
        {"item_id": 1, "partner_id": 2, "is_combo": True,
         "combo_cost": 9})
    sel("partnerless_combo_allowed_when_not_forced",
        selector_args(pair_items, [scombo(0, -1, change_cost=77)],
                      combo_chance=1.0, fam_alcohol=100,
                      fam_alcohol_max=100, force=False,
                      rand15_combo=0),
        {"item_id": 1, "partner_id": None, "is_combo": True,
         "combo_cost": 77})
    sel("random_pair_same_picks_falls_back_single",
        selector_args(pair_items, [scombo(random_pair=True)],
                      force=True, rand15_single=0),
        {"item_id": 1, "partner_id": None, "is_combo": False,
         "combo_cost": -1})
    sel("random_pair_different_picks_combo",
        selector_args(pair_items, [scombo(random_pair=True)],
                      force=True, rand15_single=16384),
        {"item_id": 1, "partner_id": 2, "is_combo": True,
         "combo_cost": -1})
    sel("random_pair_three_items_boundary",
        selector_args([sitem(1), sitem(2), sitem(3)],
                      [scombo(random_pair=True)], force=True,
                      rand15_single=10922),
        {"item_id": 1, "partner_id": 2, "is_combo": True,
         "combo_cost": -1})
    sel("random_pair_requires_two_singles",
        selector_args([sitem(1)], [scombo(random_pair=True)], force=True,
                      rand15_single=0),
        {"item_id": 1, "partner_id": None, "is_combo": False,
         "combo_cost": -1})
    sel("weight_scaling_mode2_doubles_to_win",
        selector_args([sitem(1, weight=3.0, scaling=2),
                       sitem(2, weight=4.0)], rand15_single=16384),
        {"item_id": 1, "partner_id": None, "is_combo": False,
         "combo_cost": -1})
    sel("weight_scaling_mode0_baseline",
        selector_args([sitem(1, weight=3.0), sitem(2, weight=4.0)],
                      rand15_single=16384),
        {"item_id": 2, "partner_id": None, "is_combo": False,
         "combo_cost": -1})
    sel("weight_scaling_mode1_zero_at_alcohol0_all_zero",
        selector_args([sitem(1, weight=5.0, scaling=1),
                       sitem(2, weight=5.0, scaling=1)],
                      fam_alcohol=0, fam_alcohol_max=100,
                      rand15_single=0),
        {"item_id": None, "partner_id": None, "is_combo": False,
         "combo_cost": -1})
    sel("negative_and_nan_weights_skipped",
        selector_args([sitem(1, weight=-1.0),
                       sitem(2, weight_bits=O.hex32(O.F32_NAN_BITS)),
                       sitem(3, weight=2.0)], rand15_single=0),
        {"item_id": 3, "partner_id": None, "is_combo": False,
         "combo_cost": -1})
    sel("zero_and_nan_weights_return_null",
        selector_args([sitem(1, weight=0.0),
                       sitem(2, weight_bits=O.hex32(O.F32_NAN_BITS))]),
        {"item_id": None, "partner_id": None, "is_combo": False,
         "combo_cost": -1})
    sel("disabled_and_ineligible_skipped",
        selector_args([sitem(1, weight=10.0, enabled=False),
                       sitem(2, weight=10.0, req_pct=90),
                       sitem(3, weight=1.0)], rand15_single=0),
        {"item_id": 3, "partner_id": None, "is_combo": False,
         "combo_cost": -1})
    sel("special_drink_requirement_missing",
        selector_args([sitem(1, req_special=1), sitem(2, req_ids=[50])],
                      fam_alcohol=20, rand15_single=0),
        {"item_id": None, "partner_id": None, "is_combo": False,
         "combo_cost": -1})
    sel("special_drink_requirement_satisfied",
        selector_args([sitem(1, req_special=1), sitem(2, req_ids=[50])],
                      drinks=[drink(50, is_special=True)],
                      fam_alcohol=20, rand15_single=0),
        {"item_id": 1, "partner_id": None, "is_combo": False,
         "combo_cost": -1})
    sel("combo_scaling_mode1_alcohol0_skipped",
        selector_args(pair_items, [scombo(0, 1, scaling=1)],
                      force=True, fam_alcohol=0, fam_alcohol_max=100),
        {"item_id": 1, "partner_id": None, "is_combo": False,
         "combo_cost": -1})
    sel("combo_inner_nan_falls_back_single",
        selector_args(pair_items, [scombo(0, 1)],
                      force=True, item_mult=[
                          (1, O.hex32(O.F32_NAN_BITS))]),
        {"item_id": 1, "partner_id": None, "is_combo": False,
         "combo_cost": -1})
    sel("single_rand15_negative_masks_to_last",
        selector_args(pair_items, rand15_single=-1),
        {"item_id": 2, "partner_id": None, "is_combo": False,
         "combo_cost": -1})

    add("catalog", "cooked_catalog", {}, explicit=raw_catalog)

    # Independent oracle self-checks and deliberate wrong-expectation controls.
    mult15 = O.f32_bits(1.5)
    mult11 = O.f32_bits(1.1)
    checks = [
        ("native_alcohol_7_x_1.5", 10, O.native_alcohol_max(7, mult15)),
        ("current_alcohol_7_x_1.5", 11, O.run_alcohol_max(7, mult15)),
        ("native_alcohol_258_x_1.1f", 283,
         O.native_alcohol_max(258, mult11)),
        ("current_alcohol_258_x_1.1f", 284,
         O.run_alcohol_max(258, mult11)),
        ("native_cost_1e9", 1000000000,
         O.native_cost_scaler(1000000000, O.f64_bits(1.0), O.f64_bits(1.0))),
        ("current_cost_1e9", 600000000,
         O.run_cost_scaler(1000000000, O.f64_bits(1.0), O.f64_bits(1.0))),
        ("native_cost_c_minus1", 100,
         O.native_cost_scaler(100, O.f64_bits(1.0), O.f64_bits(-1.0))),
        ("current_cost_c_minus1", 90,
         O.run_cost_scaler(100, O.f64_bits(1.0), O.f64_bits(-1.0))),
        ("combine_1_2", 5, O.combine_categories([1, 2])),
        ("combine_mixed_zero", 0, O.combine_categories([0, 1])),
        ("weighted_pick_rand16384_index0", 0,
         O.weighted_pick([O.f32_bits(1.0), O.f32_bits(1.0)], [], None,
                         16384)["index"]),
        ("blessed_alcohol_cap16", 655360,
         O.blessed_alcohol({10: 20}, {"drink_id": 10, "alcohol": 10,
                                      "applied": 0})),
        ("gauge_add_chain_overflow", 3,
         O.run_gauge({"gauge": 0, "overflow": 0, "max_field": 3},
                     [{"op": "add", "value": 2}, {"op": "add", "value": 2},
                      {"op": "add", "value": 2}])["overflow"]),
        ("reroll_d1_jge_no_cache_store", 1,
         O.run_reroll_cost({
             "base_cost": 10, "change_count": 3,
             "cache_epoch": 0, "current_epoch": 0,
             "cached_max": 1, "free_count": 0,
             "price_scale_bits": O.hex64(O.f64_bits(1.0)),
             "reroll_mult_bits": O.hex64(O.f64_bits(1.0))})["cached_max"]),
    ]
    for name, want, got in checks:
        if want != got:
            raise AssertionError(f"oracle self-check {name}: want {want!r} got {got!r}")
    wrong_controls = [
        ("wrong_current_alcohol_expects_native", 10,
         O.run_alcohol_max(7, mult15)),
        ("wrong_native_alcohol_expects_current", 11,
         O.native_alcohol_max(7, mult15)),
        ("wrong_current_cost_expects_native", 1000000000,
         O.run_cost_scaler(1000000000, O.f64_bits(1.0), O.f64_bits(1.0))),
        ("wrong_native_cost_expects_6e8", 600000000,
         O.native_cost_scaler(1000000000, O.f64_bits(1.0), O.f64_bits(1.0))),
        ("wrong_combine_expect", 4, O.combine_categories([1, 2])),
        ("wrong_weighted_pick_index", 1,
         O.weighted_pick([O.f32_bits(1.0), O.f32_bits(1.0)], [], None,
                         16384)["index"]),
        ("wrong_gauge_overflow", 2,
         O.run_gauge({"gauge": 0, "overflow": 0, "max_field": 3},
                     [{"op": "add", "value": 2}, {"op": "add", "value": 2},
                      {"op": "add", "value": 2}])["overflow"]),
    ]
    rejected = 0
    for name, wrong_want, got in wrong_controls:
        if wrong_want != got:
            rejected += 1
        else:
            raise AssertionError(f"negative control {name} was not rejected")
    selfcheck = {
        "oracle_self_checks": {"passed": len(checks), "total": len(checks)},
        "negative_controls": {"rejected": rejected,
                              "total": len(wrong_controls)},
        "hand_literal_assertions": hand_checks[0],
    }
    return vectors, group_counts, known_open_ids, selfcheck


def render(payload: dict) -> str:
    return json.dumps(payload, indent=1, ensure_ascii=True, allow_nan=False) + "\n"


def generate(repo: Path, out: Path, write: bool = True) -> dict:
    vectors, group_counts, known_open_ids, selfcheck = build_cases(repo)
    payload = {
        "schema": SCHEMA,
        "generator": "tools/gameplay/p16_agent59_fam_edge_vectors.py",
        "oracle": "tools/gameplay/p16_agent59_fam_oracle.py",
        "counts": {
            "total": len(vectors),
            "by_kind": dict(sorted(group_counts.items())),
            "known_open": len(known_open_ids),
            "hand_literal_assertions": selfcheck["hand_literal_assertions"],
        },
        "known_open_ids": known_open_ids,
        "selfcheck": selfcheck,
        "vectors": vectors,
    }
    if write:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render(payload), encoding="utf-8", newline="\n")
    return payload


def classify(vector: dict, actual):
    expect = vector["expect"]
    native = vector.get("native_expect", expect)
    known_open = bool(vector.get("known_open", False))
    if actual == native:
        return "PASS_NATIVE"
    if known_open and (expect is None or actual == expect):
        return "KNOWN_OPEN_DIVERGENCE"
    return "FAIL_UNEXPECTED"


def run_harness(runner: Path, vectors_path: Path, payload: dict,
                jsonl_out: Path | None) -> int:
    proc = subprocess.run(
        [str(runner), str(vectors_path), "--negative-controls"],
        capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        print(f"harness exited {proc.returncode}", file=sys.stderr)
        if proc.stderr:
            print(proc.stderr, file=sys.stderr)
        return 1
    if jsonl_out is not None:
        jsonl_out.parent.mkdir(parents=True, exist_ok=True)
        jsonl_out.write_text(proc.stdout, encoding="utf-8", newline="\n")
    by_id = {v["id"]: v for v in payload["vectors"]}
    seen = set()
    counts = {"PASS_NATIVE": 0, "KNOWN_OPEN_DIVERGENCE": 0,
              "FAIL_UNEXPECTED": 0}
    failures: list[str] = []
    harness_summary = None
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except Exception as exc:
            failures.append(f"unparseable JSONL line: {line[:120]!r}: {exc}")
            continue
        vid = rec.get("id")
        if vid == "__summary__":
            harness_summary = rec
            continue
        vec = by_id.get(vid)
        if vec is None:
            failures.append(f"unknown vector id from harness: {vid!r}")
            continue
        if vid in seen:
            failures.append(f"duplicate harness output for {vid}")
            continue
        seen.add(vid)
        status = classify(vec, rec.get("actual"))
        counts[status] += 1
        if rec.get("status") != status:
            failures.append(
                f"{vid}: harness status {rec.get('status')!r} != "
                f"recomputed {status!r}")
        if status == "FAIL_UNEXPECTED":
            failures.append(
                f"{vid}: actual={rec.get('actual')!r} "
                f"expect={vec['expect']!r} "
                f"native_expect={vec.get('native_expect')!r}")
    missing = [v["id"] for v in payload["vectors"] if v["id"] not in seen]
    if missing:
        failures.append(f"missing harness outputs ({len(missing)}): {missing[:5]}")
    if harness_summary is None:
        failures.append("missing __summary__ JSONL line")
    else:
        nc = harness_summary.get("negative_controls", {})
        if nc.get("rejected") != nc.get("total") or not nc.get("total"):
            failures.append(f"harness negative controls failed: {nc!r}")
        if harness_summary.get("vector_count") != len(payload["vectors"]):
            failures.append(
                f"harness vector_count {harness_summary.get('vector_count')} "
                f"!= {len(payload['vectors'])}")
    print(f"vectors={len(payload['vectors'])} "
          f"pass_native={counts['PASS_NATIVE']} "
          f"known_open_divergence={counts['KNOWN_OPEN_DIVERGENCE']} "
          f"unexpected={counts['FAIL_UNEXPECTED']}")
    if harness_summary is not None:
        print("harness_negative_controls="
              f"{harness_summary.get('negative_controls', {}).get('rejected')}/"
              f"{harness_summary.get('negative_controls', {}).get('total')} "
              f"harness_known_open={harness_summary.get('known_open_divergence')}")
    if failures:
        for failure in failures[:20]:
            print(f"FAIL {failure}", file=sys.stderr)
        return 1
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--runner", type=Path, default=None)
    parser.add_argument("--jsonl-out", type=Path, default=None)
    args = parser.parse_args(argv)
    repo = args.repo.resolve()
    out = args.out if args.out is not None else repo / VECTORS_REL
    produced = generate(repo, out, write=False) if args.check else generate(repo, out)
    if args.check:
        existing = out.read_text(encoding="utf-8") if out.is_file() else ""
        fresh = render(produced)
        if fresh != existing:
            print(f"FAIL {out} is stale relative to generator", file=sys.stderr)
            return 1
    payload = produced if produced is not None else json.loads(
        out.read_text(encoding="utf-8"))
    counts = payload["counts"]
    print(f"generated {out}: total={counts['total']} "
          f"known_open={counts['known_open']} "
          f"hand_literals={counts['hand_literal_assertions']} "
          f"oracle_self_checks={payload['selfcheck']['oracle_self_checks']['passed']}/"
          f"{payload['selfcheck']['oracle_self_checks']['total']} "
          f"generator_negative_controls="
          f"{payload['selfcheck']['negative_controls']['rejected']}/"
          f"{payload['selfcheck']['negative_controls']['total']}")
    if args.runner is not None:
        return run_harness(args.runner.resolve(), out.resolve(), payload,
                           args.jsonl_out)
    if not args.check and args.out is None:
        pass
    if args.check:
        print("vectors are byte-identical to fresh generator output")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
