#!/usr/bin/env python3
"""p87 agent-11: recovered Fam per-level/per-round data conformance generator.

Builds and verifies analysis/gameplay/p87_fam_level_conformance.json from the
committed cooked data and the recovered Python reference model:
  * validates raw game_levels.json (5 levels / 111 rounds, including the
    DA_GameLevel_05 InternalLevel/FamTableLevel/RerollCostBaseOverride 60 rows)
    against the recovered dossier and data/gameplay/levels.json field-by-field;
  * evaluates the recovered GetRoundData 0x144de6b00 and GetRoundCostBase
    0x144de6ab0 semantics per round;
  * emits effective GetCurrentFamAlcoholMax 0x144df0df0 values through
    tools/gameplay/fam_runtime_model.py current_alcohol_max for multiplier 1.0
    (normal) and 1.5 (recovered HardModifiers.FamAlcoholMaxMultiplier, active
    on the final level and Hard difficulty);
  * emits deterministic GetRerollCost 0x144df0c30 and GetFamRuleChangeCost
    0x144df1400 vectors through fam_runtime_model.py reroll_cost /
    fam_rule_change_cost using each level/round's recovered cost base.

Sources (all committed, read-only, hash-pinned below):
  * analysis/gameplay/extracted/data/game_levels.json
      raw cooked BCS_GameLevelDataAsset DA_GameLevel_01..05. Each round row is
      {InternalLevel +0x0, FamTableLevel +0x4, FamAlcoholMax +0x8,
      RerollCostBaseOverride +0xc}; level RerollCostBase +0x50, LevelIndex +0x28.
  * analysis/gameplay/fam_runtime_recovered.json
      recovered dossier (functions 0x144de6ab0 GetRoundCostBase,
      0x144de6b00 GetRoundData, 0x144df0df0 GetCurrentFamAlcoholMax,
      0x144df0c30 GetRerollCost, 0x144df1400 GetFamRuleChangeCost; CDO/default
      level values omitted by the raw DA_GameLevel_01 serialization).
  * data/gameplay/levels.json
      normalized data-loader export; rounds are cross-checked field-by-field.
  * tools/gameplay/fam_runtime_model.py
      recovered bit-exact Python model used as the vector oracle.

Native semantics used for expected values:
  * GetRoundData 0x144de6b00: 1-based clamp into level.Rounds; missing level or
    empty rounds -> static default row (0, 0, 10, 0) (CDO at 0x14793b880, see
    p07_scoring_model.get_round_data).
  * GetRoundCostBase 0x144de6ab0: override (+0xc) > 0 ? override :
    level.RerollCostBase (+0x50); missing level -> CDO default 10.
  * GetCurrentFamAlcoholMax 0x144df0df0: current_alcohol_max (missing
    level/skill context -> 12; non-finite or negative multiplier -> 1.0f).
  * GetRerollCost 0x144df0c30 / GetFamRuleChangeCost 0x144df1400:
    reroll_cost / fam_rule_change_cost.

Default mode performs no writes and verifies the committed JSON byte-for-byte.
--write regenerates it. The independent capstone/pefile static executable probe
for these functions lives in tools/rev/p87_agent11_level_cost_probe.py and
writes analysis/gameplay/p87_agent11_level_cost_disasm.json; its D1 finding
(native +0x670 write-back differs from model new_max on the delta path, cost
unchanged) is recorded under model_caveats in this JSON.

Examples:
  python tools/gameplay/p87_fam_level_conformance.py
  python tools/gameplay/p87_fam_level_conformance.py --write
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

RAW_REL = "analysis/gameplay/extracted/data/game_levels.json"
RAW_SHA256 = "d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705"
DOSSIER_REL = "analysis/gameplay/fam_runtime_recovered.json"
DOSSIER_SHA256 = "86e603aac6f08e456c4cb07d07b152d1d7ec55aeabe93b5f65b2ea8eb6760d70"
LEVELS_REL = "data/gameplay/levels.json"
LEVELS_SHA256 = "a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c"
MODEL_REL = "tools/gameplay/fam_runtime_model.py"
MODEL_SHA256 = "be985f23071a3879119b6982264244a1595c03b8be3ff11c04a39a1a4cfffaef"

JSON_REL = "analysis/gameplay/p87_fam_level_conformance.json"

EXPECTED_LEVELS = 5
EXPECTED_ROUNDS = 111
HARD_ALCOHOL_MULT = 1.5  # recovered hard_modifiers.FamAlcoholMaxMultiplier
DEFAULT_ROUND = (0, 0, 10, 0)  # InternalLevel, FamTableLevel, FamAlcoholMax, Override
DEFAULT_LEVEL_COST_BASE = 10  # BCS_GameLevelDataAsset CDO +0x50
DEFAULT_ALCOHOL_MAX_FALLBACK = 12  # GetCurrentFamAlcoholMax missing context

CONFORMANCE_SCHEMA = "dgps4.p87-fam-level-conformance.v1"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def require_source(repo: Path, rel: str, expected_sha: str) -> tuple[bytes, dict]:
    path = repo / rel
    if not path.is_file():
        raise ValueError(f"missing source file: {rel}")
    data = path.read_bytes()
    actual = sha256_bytes(data)
    if actual != expected_sha:
        raise ValueError(
            f"source hash changed for {rel}: expected {expected_sha}, got {actual}"
        )
    return data, {"path": rel, "sha256": actual, "bytes": len(data)}


def load_model(repo: Path) -> object:
    path = repo / MODEL_REL
    spec = importlib.util.spec_from_file_location("p87_fam_runtime_model", path)
    if spec is None or spec.loader is None:
        raise ValueError(f"cannot import {MODEL_REL}")
    module = importlib.util.module_from_spec(spec)
    # dataclasses resolves annotations through sys.modules[cls.__module__].
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def as_int(value, default: int = 0) -> int:
    if value is None:
        return default
    return int(value)


def extract_raw_levels(raw_doc: dict) -> list[dict]:
    assets = raw_doc.get("assets", [])
    if len(assets) != EXPECTED_LEVELS:
        raise ValueError(f"expected {EXPECTED_LEVELS} raw levels, got {len(assets)}")
    out = []
    for asset in assets:
        props = asset["properties"]
        rounds = []
        for idx, row in enumerate(props.get("Rounds") or [], start=1):
            rounds.append(
                {
                    "round": idx,
                    "internal_level": as_int(row.get("InternalLevel")),
                    "fam_table_level": as_int(row.get("FamTableLevel")),
                    "fam_alcohol_max": as_int(row.get("FamAlcoholMax")),
                    "reroll_cost_base_override": as_int(
                        row.get("RerollCostBaseOverride")
                    ),
                }
            )
        out.append(
            {
                "name": asset["name"],
                "asset": asset["asset"],
                "raw_level_index": props.get("LevelIndex"),
                "raw_reroll_cost_base": props.get("RerollCostBase"),
                "rounds": rounds,
            }
        )
    return out


def build_levels(raw_doc: dict, dossier: dict, levels_doc: dict) -> tuple[list[dict], dict]:
    raw_levels = extract_raw_levels(raw_doc)
    dossier_levels = {
        lv["name"]: lv for lv in dossier["data_evidence"]["game_levels"]
    }
    normalized_levels = {
        lv["asset"]: lv for lv in levels_doc["data"]["levels"]
    }
    if len(dossier_levels) != EXPECTED_LEVELS:
        raise ValueError(
            f"expected {EXPECTED_LEVELS} dossier levels, got {len(dossier_levels)}"
        )
    if len(normalized_levels) != EXPECTED_LEVELS:
        raise ValueError(
            f"expected {EXPECTED_LEVELS} normalized levels, got {len(normalized_levels)}"
        )
    expected_order = levels_doc["data"].get("levelOrder", [])
    if len(expected_order) != EXPECTED_LEVELS:
        raise ValueError("normalized levelOrder does not list 5 levels")

    counters = {
        "raw_rows_checked": 0,
        "dossier_rows_checked": 0,
        "normalized_rows_checked": 0,
        "raw_fields_filled_from_dossier": 0,
    }
    levels = []
    for raw in raw_levels:
        name = raw["name"]
        if name not in dossier_levels:
            raise ValueError(f"dossier missing level {name}")
        if raw["asset"] not in normalized_levels:
            raise ValueError(f"normalized levels.json missing level {name}")
        if len(raw["rounds"]) == 0:
            raise ValueError(f"raw level {name} has no rounds")
        dossier_lv = dossier_levels[name]
        norm_lv = normalized_levels[raw["asset"]]

        if raw["raw_level_index"] is None:
            level_index = as_int(dossier_lv.get("level_index"))
            counters["raw_fields_filled_from_dossier"] += 1
        else:
            level_index = as_int(raw["raw_level_index"])
            if level_index != as_int(dossier_lv.get("level_index")):
                raise ValueError(f"{name}: LevelIndex raw vs dossier mismatch")
            if norm_lv.get("levelIndex") is not None and as_int(
                norm_lv["levelIndex"]
            ) != level_index:
                raise ValueError(f"{name}: LevelIndex raw vs levels.json mismatch")
        if raw["raw_reroll_cost_base"] is None:
            reroll_cost_base = as_int(dossier_lv.get("reroll_cost_base"))
            if norm_lv.get("rerollCostBase") is not None:
                raise ValueError(
                    f"{name}: raw omits RerollCostBase but levels.json provides it"
                )
            counters["raw_fields_filled_from_dossier"] += 1
        else:
            reroll_cost_base = as_int(raw["raw_reroll_cost_base"])
            if reroll_cost_base != as_int(dossier_lv.get("reroll_cost_base")):
                raise ValueError(f"{name}: RerollCostBase raw vs dossier mismatch")
            if as_int(norm_lv.get("rerollCostBase")) != reroll_cost_base:
                raise ValueError(f"{name}: RerollCostBase raw vs levels.json mismatch")

        dossier_rounds = dossier_lv.get("rounds", [])
        norm_rounds = norm_lv.get("rounds", [])
        if len(dossier_rounds) != len(raw["rounds"]):
            raise ValueError(f"{name}: dossier round count mismatch")
        if len(norm_rounds) != len(raw["rounds"]):
            raise ValueError(f"{name}: levels.json round count mismatch")

        rounds = []
        for raw_row, d_row, n_row in zip(raw["rounds"], dossier_rounds, norm_rounds):
            expected_d = (
                raw_row["internal_level"],
                raw_row["fam_table_level"],
                raw_row["fam_alcohol_max"],
                raw_row["reroll_cost_base_override"],
            )
            actual_d = (
                as_int(d_row.get("InternalLevel")),
                as_int(d_row.get("FamTableLevel")),
                as_int(d_row.get("FamAlcoholMax")),
                as_int(d_row.get("RerollCostBaseOverride")),
            )
            if actual_d != expected_d:
                raise ValueError(
                    f"{name} round {raw_row['round']}: dossier {actual_d} != raw {expected_d}"
                )
            actual_n = (
                as_int(n_row.get("internalLevel")),
                as_int(n_row.get("famTableLevel")),
                as_int(n_row.get("famAlcoholMax")),
                as_int(n_row.get("rerollCostBaseOverride")),
            )
            if actual_n != expected_d:
                raise ValueError(
                    f"{name} round {raw_row['round']}: levels.json {actual_n} != raw {expected_d}"
                )
            counters["raw_rows_checked"] += 1
            counters["dossier_rows_checked"] += 1
            counters["normalized_rows_checked"] += 1
            rounds.append(dict(raw_row))
        levels.append(
            {
                "name": name,
                "asset": raw["asset"],
                "level_index": level_index,
                "reroll_cost_base": reroll_cost_base,
                "rounds": rounds,
            }
        )

    levels.sort(key=lambda lv: lv["level_index"])
    if [lv["level_index"] for lv in levels] != [1, 2, 3, 4, 5]:
        raise ValueError("cooked level indexes are not 1..5 in order")
    if sum(len(lv["rounds"]) for lv in levels) != EXPECTED_ROUNDS:
        raise ValueError(f"expected {EXPECTED_ROUNDS} total rounds")
    return levels, counters


def round_cost_base(level: dict, round_1based: int) -> int:
    """GetRoundCostBase 0x144de6ab0 for one cooked level."""
    rounds = level["rounds"]
    if not rounds:
        override = DEFAULT_ROUND[3]
    else:
        index = min(max(int(round_1based), 1), len(rounds)) - 1
        override = rounds[index]["reroll_cost_base_override"]
    if override > 0:
        return override
    return level["reroll_cost_base"]


def build_round_vectors(levels: list[dict], model) -> list[dict]:
    vectors = []
    for level in levels:
        for row in level["rounds"]:
            base = round_cost_base(level, row["round"])
            eff_normal = model.current_alcohol_max(row["fam_alcohol_max"], 1.0)
            eff_hard = model.current_alcohol_max(
                row["fam_alcohol_max"], HARD_ALCOHOL_MULT
            )
            vectors.append(
                {
                    "level_index": level["level_index"],
                    "name": level["name"],
                    "round": row["round"],
                    "internal_level": row["internal_level"],
                    "fam_table_level": row["fam_table_level"],
                    "fam_alcohol_max": row["fam_alcohol_max"],
                    "reroll_cost_base_override": row["reroll_cost_base_override"],
                    "round_cost_base": base,
                    "effective_alcohol_max_mult_1_0": eff_normal,
                    "effective_alcohol_max_mult_1_5": eff_hard,
                }
            )
    return vectors


def select_level_rounds(levels: list[dict]) -> list[tuple[dict, int]]:
    pairs = []
    for level in levels:
        count = len(level["rounds"])
        candidates = {1, count}
        if level["level_index"] == 5:
            candidates.update({10, 11})  # last round without / first with override 60
        for rnd in sorted(candidates):
            pairs.append((level, rnd))
    return pairs


REROLL_SCENARIOS = [
    (
        "first_call_epoch_mismatch",
        dict(
            change_count=0,
            cache_epoch=0,
            current_epoch=1,
            cached_max=0,
            free_count=0,
            price_scale=1.0,
            reroll_mult=1.0,
        ),
    ),
    (
        "second_reroll_same_epoch",
        dict(
            change_count=1,
            cache_epoch=1,
            current_epoch=1,
            cached_max=0,
            free_count=0,
            price_scale=1.0,
            reroll_mult=1.0,
        ),
    ),
    (
        "consecutive_reroll_same_epoch",
        dict(
            change_count=2,
            cache_epoch=1,
            current_epoch=1,
            cached_max=1,
            free_count=0,
            price_scale=1.0,
            reroll_mult=1.0,
        ),
    ),
    (
        "free_reroll_partial",
        dict(
            change_count=2,
            cache_epoch=1,
            current_epoch=1,
            cached_max=0,
            free_count=1,
            price_scale=1.0,
            reroll_mult=1.0,
        ),
    ),
    (
        "free_reroll_all",
        dict(
            change_count=1,
            cache_epoch=1,
            current_epoch=1,
            cached_max=0,
            free_count=2,
            price_scale=1.0,
            reroll_mult=1.0,
        ),
    ),
    (
        "scaled_price_and_multiplier",
        dict(
            change_count=3,
            cache_epoch=1,
            current_epoch=1,
            cached_max=0,
            free_count=0,
            price_scale=1.25,
            reroll_mult=1.5,
        ),
    ),
    (
        "epoch_reset_new_epoch",
        dict(
            change_count=4,
            cache_epoch=0,
            current_epoch=2,
            cached_max=5,
            free_count=0,
            price_scale=1.0,
            reroll_mult=1.0,
        ),
    ),
    (
        "cached_max_ahead_edge",
        dict(
            change_count=1,
            cache_epoch=1,
            current_epoch=1,
            cached_max=3,
            free_count=0,
            price_scale=1.0,
            reroll_mult=1.0,
        ),
    ),
    (
        "zero_price_scale",
        dict(
            change_count=1,
            cache_epoch=1,
            current_epoch=1,
            cached_max=0,
            free_count=0,
            price_scale=0.0,
            reroll_mult=1.0,
        ),
    ),
    (
        "negative_multiplier_fallback",
        dict(
            change_count=1,
            cache_epoch=1,
            current_epoch=1,
            cached_max=0,
            free_count=0,
            price_scale=1.0,
            reroll_mult=-2.0,
        ),
    ),
    (
        "negative_free_count",
        dict(
            change_count=1,
            cache_epoch=1,
            current_epoch=1,
            cached_max=0,
            free_count=-3,
            price_scale=1.0,
            reroll_mult=1.0,
        ),
    ),
]

CHANGE_SCENARIOS = [
    (
        "first_change",
        dict(
            has_combo_or_partner=False,
            combo_cost_cached=-1,
            level_has_combos=False,
            combo_cost_lookup=-1,
            change_count=0,
            price_scale=1.0,
            fam_rule_change_mult=1.0,
        ),
    ),
    (
        "second_change",
        dict(
            has_combo_or_partner=False,
            combo_cost_cached=-1,
            level_has_combos=False,
            combo_cost_lookup=-1,
            change_count=1,
            price_scale=1.0,
            fam_rule_change_mult=1.0,
        ),
    ),
    (
        "negative_change_count",
        dict(
            has_combo_or_partner=False,
            combo_cost_cached=-1,
            level_has_combos=False,
            combo_cost_lookup=-1,
            change_count=-1,
            price_scale=1.0,
            fam_rule_change_mult=1.0,
        ),
    ),
    (
        "scaled_change",
        dict(
            has_combo_or_partner=False,
            combo_cost_cached=-1,
            level_has_combos=False,
            combo_cost_lookup=-1,
            change_count=2,
            price_scale=1.25,
            fam_rule_change_mult=1.5,
        ),
    ),
    (
        "combo_cached_cost",
        dict(
            has_combo_or_partner=True,
            combo_cost_cached=210,
            level_has_combos=True,
            combo_cost_lookup=999,
            change_count=5,
            price_scale=1.0,
            fam_rule_change_mult=1.0,
        ),
    ),
    (
        "combo_lookup_scaled",
        dict(
            has_combo_or_partner=True,
            combo_cost_cached=-1,
            level_has_combos=True,
            combo_cost_lookup=140,
            change_count=5,
            price_scale=0.5,
            fam_rule_change_mult=2.0,
        ),
    ),
    (
        "combo_flag_without_level_combos",
        dict(
            has_combo_or_partner=True,
            combo_cost_cached=210,
            level_has_combos=False,
            combo_cost_lookup=140,
            change_count=1,
            price_scale=1.0,
            fam_rule_change_mult=1.0,
        ),
    ),
]


def build_reroll_vectors(levels: list[dict], model) -> list[dict]:
    vectors = []
    for level, rnd in select_level_rounds(levels):
        base = round_cost_base(level, rnd)
        for name, scenario in REROLL_SCENARIOS:
            cost, epoch, cached_max = model.reroll_cost(base_cost=base, **scenario)
            vector = {
                "name": f"L{level['level_index']}_R{rnd}_{name}",
                "level_index": level["level_index"],
                "round": rnd,
                "base_cost": base,
            }
            vector.update(scenario)
            vector.update(
                {
                    "expected_cost": cost,
                    "expected_epoch": epoch,
                    "expected_max": cached_max,
                }
            )
            vectors.append(vector)
    return vectors


def build_change_vectors(levels: list[dict], model) -> list[dict]:
    vectors = []
    for level, rnd in select_level_rounds(levels):
        base = round_cost_base(level, rnd)
        for name, scenario in CHANGE_SCENARIOS:
            cost = model.fam_rule_change_cost(base_change_cost=base, **scenario)
            vector = {
                "name": f"L{level['level_index']}_R{rnd}_{name}",
                "level_index": level["level_index"],
                "round": rnd,
                "base_change_cost": base,
            }
            vector.update(scenario)
            vector.update({"expected_cost": cost})
            vectors.append(vector)
    return vectors


def build_artifacts(repo: Path) -> dict:
    raw_bytes, raw_meta = require_source(repo, RAW_REL, RAW_SHA256)
    dossier_bytes, dossier_meta = require_source(repo, DOSSIER_REL, DOSSIER_SHA256)
    levels_bytes, levels_meta = require_source(repo, LEVELS_REL, LEVELS_SHA256)
    model_bytes, model_meta = require_source(repo, MODEL_REL, MODEL_SHA256)
    del model_bytes
    model = load_model(repo)

    raw_doc = json.loads(raw_bytes.decode("utf-8"))
    dossier = json.loads(dossier_bytes.decode("utf-8"))
    levels_doc = json.loads(levels_bytes.decode("utf-8"))

    hard = dossier["data_evidence"]["main_game_rule"]["hard_modifiers"]
    if float(hard["FamAlcoholMaxMultiplier"]) != HARD_ALCOHOL_MULT:
        raise ValueError("recovered hard FamAlcoholMaxMultiplier is not 1.5")

    levels, counters = build_levels(raw_doc, dossier, levels_doc)
    rounds = build_round_vectors(levels, model)
    rerolls = build_reroll_vectors(levels, model)
    changes = build_change_vectors(levels, model)

    counts = {
        "levels": len(levels),
        "rounds": len(rounds),
        "rounds_per_level": [len(lv["rounds"]) for lv in levels],
        "override_rows": sum(
            1
            for lv in levels
            for row in lv["rounds"]
            if row["reroll_cost_base_override"] > 0
        ),
        "zero_override_rows": sum(
            1
            for lv in levels
            for row in lv["rounds"]
            if row["reroll_cost_base_override"] == 0
        ),
        "level5_fam_table_level_rows": {
            str(k): sum(
                1
                for row in levels[4]["rounds"]
                if row["fam_table_level"] == k
            )
            for k in sorted({r["fam_table_level"] for r in levels[4]["rounds"]})
        },
        "level5_internal_level_rows": {
            str(k): sum(
                1
                for row in levels[4]["rounds"]
                if row["internal_level"] == k
            )
            for k in sorted({r["internal_level"] for r in levels[4]["rounds"]})
        },
        "level5_override_first_round": min(
            row["round"] for row in levels[4]["rounds"] if row["reroll_cost_base_override"] > 0
        ),
        "level5_override_60_rows": sum(
            1
            for row in levels[4]["rounds"]
            if row["reroll_cost_base_override"] == 60
        ),
        "level5_zero_override_rows": sum(
            1
            for row in levels[4]["rounds"]
            if row["reroll_cost_base_override"] == 0
        ),
        "round_vectors": len(rounds),
        "reroll_vectors": len(rerolls),
        "change_vectors": len(changes),
    }
    evidence = {
        "schema": CONFORMANCE_SCHEMA,
        "task": "p87",
        "agent": 11,
        "generator": "tools/gameplay/p87_fam_level_conformance.py",
        "sources": {
            "raw_game_levels": raw_meta,
            "dossier": dossier_meta,
            "levels_json": levels_meta,
            "fam_runtime_model": model_meta,
        },
        "related_evidence": {
            "native_static_probe": "analysis/gameplay/p87_agent11_level_cost_disasm.json",
            "native_probe_generator": "tools/rev/p87_agent11_level_cost_probe.py",
            "note": (
                "Independent capstone/pefile probe verifies GetRoundCostBase, GetRoundData, "
                "table-level, GetRerollBaseCost/GetRerollCost, GetCurrentFamAlcoholMax, "
                "GetFamRuleChangeCost and the lone GetRerollCost caller. See model_caveats "
                "for one native-vs-model cache write-back difference that does not change "
                "the single-call cost vectors."
            ),
        },
        "counts": counts,
        "cross_checks": {
            "raw_vs_dossier": "pass",
            "raw_vs_levels_json": "pass",
            "model_oracle": MODEL_REL,
            "hard_fam_alcohol_max_multiplier": HARD_ALCOHOL_MULT,
            "default_alcohol_max_fallback": DEFAULT_ALCOHOL_MAX_FALLBACK,
            "default_round_row": list(DEFAULT_ROUND),
            "default_level_cost_base": DEFAULT_LEVEL_COST_BASE,
            **counters,
        },
        "model_caveats": [
            {
                "id": "D1_reroll_cache_max_writeback",
                "model": MODEL_REL,
                "vector_fields": ["expected_cost", "expected_epoch", "expected_max"],
                "detail": (
                    "expected_cost/expected_epoch/expected_max are direct outputs of "
                    "fam_runtime_model.reroll_cost(). Static exe probe (0x144df0c30) shows "
                    "native +0x670 is written only on the reset path (epoch mismatch or "
                    "count<cachedMax); on same-epoch count>=cachedMax, jge 0x144df0c77 skips "
                    "stores at 0x144df0c79/0x144df0c81, so native cachedMax stays at its old "
                    "value while the model returns new_max=count. Cost is unaffected."
                ),
            }
        ],
        "levels": [
            {
                "name": lv["name"],
                "asset": lv["asset"],
                "level_index": lv["level_index"],
                "reroll_cost_base": lv["reroll_cost_base"],
                "round_count": len(lv["rounds"]),
            }
            for lv in levels
        ],
        "rounds": rounds,
        "reroll_vectors": rerolls,
        "change_vectors": changes,
    }
    json_text = json.dumps(evidence, indent=2, sort_keys=True) + "\n"
    return {"texts": {JSON_REL: json_text}, "counts": counts}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo",
        default=str(REPO_ROOT),
        help="repository root (default: script's repository)",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="regenerate analysis/gameplay/p87_fam_level_conformance.json",
    )
    args = parser.parse_args(argv)
    repo = Path(args.repo).resolve()

    try:
        artifacts = build_artifacts(repo)
    except ValueError as exc:
        print(f"p87_fam_level_conformance: FAIL: {exc}", file=sys.stderr)
        return 1

    texts = artifacts["texts"]
    if args.write:
        for rel, text in texts.items():
            path = repo / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
        action = "wrote"
    else:
        action = "verified"
        mismatches = []
        for rel, text in texts.items():
            path = repo / rel
            if not path.is_file():
                mismatches.append(f"{rel} (missing)")
            elif path.read_bytes() != text.encode("utf-8"):
                mismatches.append(f"{rel} (content mismatch)")
        if mismatches:
            print(
                "p87_fam_level_conformance: FAIL: "
                + ", ".join(mismatches)
                + " - rerun with --write after confirming source hashes",
                file=sys.stderr,
            )
            return 1

    counts = artifacts["counts"]
    text = texts[JSON_REL]
    print(
        "p87_fam_level_conformance: "
        f"{action} {JSON_REL} levels={counts['levels']} rounds={counts['rounds']} "
        f"override_rows={counts['override_rows']} "
        f"round_vectors={counts['round_vectors']} "
        f"reroll_vectors={counts['reroll_vectors']} "
        f"change_vectors={counts['change_vectors']} "
        f"sha256={sha256_bytes(text.encode('utf-8'))} bytes={len(text.encode('utf-8'))}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
