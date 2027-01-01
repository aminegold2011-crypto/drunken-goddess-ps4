#!/usr/bin/env python3
"""Independent data-provenance audit for the p16 FAM recovered catalog.

Task p16 helper slice (agent-59).  Stdlib only, deterministic.

This tool does NOT trust the p08 dossier or the generated C++ include as its
starting point.  It re-extracts the FAM data from the committed raw cooked-data
extraction (`analysis/gameplay/extracted/data/*.json`), then checks three
layers against that raw source:

  1. raw extracted JSON -> p08 dossier `data_evidence`
     (analysis/gameplay/fam_runtime_recovered.json, pinned SHA-256);
  2. raw extracted JSON -> compiled catalog
     (src/gameplay/fam_skill_runtime_data.inc, parsed textually);
  3. provenance pins: original shipping exe SHA-256 (when available), dossier
     `source_files` sizes/hashes, and the rule-0010 / suggest-switch evidence.

It also prints FAM-alcohol-max statistics over the 111 cooked rounds and
counts how many shipped `(FamAlcoholMax, 1.5f)` rounds sit on the tie cases
where the recovered runtime's `fam_current_alcohol_max` disagrees with the
native `0x144df0df0` formula independently confirmed by
tools/gameplay/p16_agent59_fam_native_evidence.py.

Exit code 0 iff every check matches.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import struct
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

EXE_REL = Path(
    "C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/"
    "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_BYTES = 151393064

DOSSIER_REL = Path("analysis/gameplay/fam_runtime_recovered.json")
# Updated after p87 D1/D2 errata (137106 bytes;
# cd39ced13bc5c26ed248797dcca064a42fcd7532c30b2a8f3abff810648f34e8); previous
# agent-21 Femme erratum: 136997 B / 86e603aac6f08e456c4cb07d07b152d1d7ec55aeabe93b5f65b2ea8eb6760d70;
# previous hashes: 136636 B / eeeb9a50d289a86eb28467c1acb44d281eb4408c0d12c4510178395845afe8da
# (agent-32 native CostScaler/GetCurrentFamAlcoholMax), 135823 B /
# 5d908cc6e22194e0b23206c1ae44cdd335c1ac5e1c55424189bef103108e196a (p08).
DOSSIER_SHA256 = "cd39ced13bc5c26ed248797dcca064a42fcd7532c30b2a8f3abff810648f34e8"
DOSSIER_SCHEMA = "dgps4.fam-runtime-recovered.v1"

INC_REL = Path("src/gameplay/fam_skill_runtime_data.inc")
CPP_REL = Path("src/gameplay/fam_skill_runtime.cpp")
H_REL = Path("src/gameplay/fam_skill_runtime.h")
RAW_DIR_REL = Path("analysis/gameplay/extracted/data")
RAW_FILES = [
    "fam_skills.json", "drinks.json", "fam_trick_cutin.json",
    "fam_skill_deck.json", "main_game_rule.json", "game_levels.json",
]

AUDITED_RUNTIME_PINS = {
    "src/gameplay/fam_skill_runtime.cpp":
        "7250f83098609a5bb3d7a7050c66dbadef8b63c9b3e2a6b6441ff5e9bc6b2f3b",
    "src/gameplay/fam_skill_runtime.h":
        "309e3f65a1d7d22427feeb88dfe6bc4c125c38490a0d41c2bbc176599f902d51",
    "src/gameplay/fam_skill_runtime_data.inc":
        "5adf18c1fe84c0558a1f17005d7f5ff4cb8d4a11235dfeca871c1e4fc0879e65",
}

CATEGORY_NUM = {"None": 0, "Bottle": 1, "Rule": 2, "Card": 3}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def f32_bits_from_text(text: str) -> int:
    text = text.strip()
    if text.endswith("f") or text.endswith("F"):
        text = text[:-1]
    value = float(text)
    return struct.unpack("<I", struct.pack("<f", value))[0]


def f64_bits_from_text(text: str) -> int:
    return struct.unpack("<Q", struct.pack("<d", float(text.strip())))[0]


def asset_id(asset_path: str) -> int:
    base = str(asset_path).rsplit("/", 1)[-1]
    match = re.search(r"(\d+)$", base)
    if not match:
        raise ValueError(f"no numeric suffix in asset path {asset_path!r}")
    return int(match.group(1))


def ints_from_braces(text: str) -> list[int]:
    text = text.strip()
    if not text:
        return []
    return [int(x.strip()) for x in text.split(",") if x.strip()]


# ---------------------------------------------------------------------------
# Layer 0: independent extraction from raw cooked-data JSON
# ---------------------------------------------------------------------------

def extract_raw(repo: Path) -> dict:
    raw_dir = repo / RAW_DIR_REL

    def load(name: str):
        return json.loads((raw_dir / name).read_text(encoding="utf-8"))

    raw_skills = load("fam_skills.json")["assets"]
    skills = []
    for asset in sorted(raw_skills, key=lambda a: a["properties"]["SkillItemID"]):
        props = asset["properties"]
        effects = []
        active = None
        for entry in props.get("SkillDataMap", []):
            if entry.get("Key") == "EBCS_SkillType::ActiveSkill":
                active = entry["Value"]
                break
        if active is None:
            raise ValueError(f"{asset['name']}: no active skill entry")
        ranks = active.get("RankDataMap", [])
        if ranks:
            for ref in ranks[0]["Value"].get("SkillEffects", []):
                obj_id = ref["$ref"].rsplit("/", 1)[-1]
                obj_props = asset["objects"][obj_id]["properties"]
                has_mag = "EventMagnitude" in obj_props
                effects.append({
                    "ability_class": obj_props["FamAbilityClass"]["name"],
                    "has_magnitude": has_mag,
                    "magnitude": float(obj_props.get("EventMagnitude", 0.0)),
                })
        raw_category = props.get("CutInCategory")
        skills.append({
            "name": asset["name"],
            "skill_item_id": int(props["SkillItemID"]),
            "enabled_serialized": props.get("bIsEnabled", "default_true"),
            "enabled": props.get("bIsEnabled", True) is not False,
            "cutin_category": raw_category,
            "cutin_category_num": CATEGORY_NUM.get(
                str(raw_category).split("::")[-1], 0) if raw_category else 0,
            "required_unlocked_special_drink_count": int(
                props.get("RequiredUnlockedSpecialDrinkCount", 0)),
            "required_unlocked_drinks": [
                x["asset"] for x in props.get("RequiredUnlockedDrinks", [])],
            "required_fam_alcohol_percent": int(
                props.get("RequiredFamAlcoholPercent", 0)),
            "item_name_key": props["ItemName"]["key"],
            "effects": effects,
            "effect_object_count": len(asset.get("objects", {})),
        })

    raw_drinks = load("drinks.json")["assets"]
    drinks = []
    for asset in sorted(raw_drinks, key=lambda a: a["properties"]["DrinkID"]):
        props = asset["properties"]
        drinks.append({
            "name": asset["name"],
            "drink_id": int(props["DrinkID"]),
            "alcohol": int(props["Alcohol"]),
            "bIsSpecial": bool(props.get("bIsSpecial", False)),
            "bDrawOnlyByTransform": bool(
                props.get("bDrawOnlyByTransform", False)),
        })

    cutin_asset = load("fam_trick_cutin.json")["assets"][0]["properties"]
    cutins = [
        {"key": f["Key"], "asset": f["Value"]["asset"]}
        for f in cutin_asset["Flipbooks"]
    ]

    deck_items = load("fam_skill_deck.json")["assets"][0]["properties"][
        "DeckItems"]
    deck = {
        "slots": len(deck_items),
        "null_slots": sum(
            1 for item in deck_items
            if item.get("SkillItemDataAsset") is None),
    }

    mr_props = load("main_game_rule.json")["assets"][0]["properties"]
    hard = mr_props["HardModifiers"]
    main_rule = {
        "fam_skill_item_data_assets_count": len(
            mr_props["FamSkillItemDataAssets"]),
        "fam_skill_item_ids": [
            asset_id(x["asset"]) for x in mr_props["FamSkillItemDataAssets"]],
        "initial_alcohol_max": int(mr_props["InitialAlcoholMax"]),
        "ignore_alcohol_condition_ids": [
            asset_id(x["asset"])
            for x in hard.get("FamSkillsIgnoringFamAlcoholCondition", [])],
        "combo_weight_multipliers": [
            {"skill_item_id": asset_id(x["SkillItem"]["asset"]),
             "multiplier": float(x["Multiplier"])}
            for x in hard.get("FamSkillComboWeightMultipliers", [])],
        "fam_alcohol_max_multiplier": float(
            hard.get("FamAlcoholMaxMultiplier", 1.0)),
        "game_levels": [
            x["asset"] for x in mr_props.get("GameLevelDatas", [])],
    }

    raw_levels = load("game_levels.json")["assets"]
    levels = []
    for asset in raw_levels:
        props = asset["properties"]
        # Missing properties fall back to the UE class defaults already
        # recorded in the dossier/docs: LevelIndex=1, RerollCostBase=10,
        # FamSkillComboBaseChance=0.0, RandomFamSkillPairCostPercent=100,
        # per-round ints 0 (DA_GameLevel_01 omits all four instance fields).
        rounds = []
        for rnd in props.get("Rounds", []):
            rounds.append({
                "internal_level": int(rnd.get("InternalLevel", 0)),
                "fam_table_level": int(rnd.get("FamTableLevel", 0)),
                "fam_alcohol_max": int(rnd.get("FamAlcoholMax", 0)),
                "reroll_cost_base_override": int(
                    rnd.get("RerollCostBaseOverride", 0)),
            })
        combos = props.get("FamSkillCombos", [])
        levels.append({
            "name": asset["name"],
            "level_index": int(props.get("LevelIndex", 1)),
            "reroll_cost_base": int(props.get("RerollCostBase", 10)),
            "fam_skill_combo_base_chance": float(
                props.get("FamSkillComboBaseChance", 0.0)),
            "fam_skill_items_count": len(props.get("FamSkillItems", [])),
            "fam_skill_item_ids": [
                asset_id(x["SkillItem"]["asset"])
                for x in props.get("FamSkillItems", [])],
            "fam_skill_combos_count": len(combos),
            "random_pair_combos": sum(
                1 for c in combos if c.get("bRandomPair", False)),
            "random_fam_skill_pair_cost_percent": int(
                props.get("RandomFamSkillPairCostPercent", 100)),
            "rounds": rounds,
        })

    return {
        "skills": skills,
        "drinks": drinks,
        "cutins": cutins,
        "deck": deck,
        "main_rule": main_rule,
        "levels": levels,
    }


# ---------------------------------------------------------------------------
# Layer 1: dossier data_evidence -> raw-derived shape
# ---------------------------------------------------------------------------

def shape_dossier(repo: Path) -> dict:
    dossier = json.loads((repo / DOSSIER_REL).read_text(encoding="utf-8"))
    de = dossier["data_evidence"]
    skills = []
    for s in de["fam_skills"]:
        raw_category = s.get("cutin_category")
        enabled_serialized = s.get("b_is_enabled_serialized", "default_true")
        effects = []
        for eff in s.get("effects", []):
            mag = eff.get("event_magnitude")
            effects.append({
                "ability_class": eff["ability_class"],
                "has_magnitude": mag is not None,
                "magnitude": float(mag) if mag is not None else 0.0,
            })
        skills.append({
            "name": s["name"],
            "skill_item_id": int(s["skill_item_id"]),
            "enabled_serialized": enabled_serialized,
            "enabled": enabled_serialized is not False,
            "cutin_category": raw_category,
            "cutin_category_num": CATEGORY_NUM.get(
                str(raw_category).split("::")[-1], 0) if raw_category else 0,
            "required_unlocked_special_drink_count": int(
                s.get("required_unlocked_special_drink_count", 0)),
            "required_unlocked_drinks": list(
                s.get("required_unlocked_drinks", [])),
            "required_fam_alcohol_percent": int(
                s.get("required_fam_alcohol_percent", 0)),
            "item_name_key": s.get("item_name_key", ""),
            "effects": effects,
            "effect_object_count": int(s.get("effect_object_count", 0)),
        })
    drinks = [{
        "name": d["name"],
        "drink_id": int(d["drink_id"]),
        "alcohol": int(d["alcohol"]),
        "bIsSpecial": bool(d.get("bIsSpecial", False)),
        "bDrawOnlyByTransform": bool(d.get("bDrawOnlyByTransform", False)),
    } for d in de["drinks"]]
    cutins = [{"key": c["key"], "asset": c["asset"]}
              for c in de["fam_trick_cutin"]]
    deck = {
        "slots": int(de["fam_skill_deck"].get("slots", 0)),
        "null_slots": int(de["fam_skill_deck"].get("null_slots", 0)),
    }
    mr = de["main_game_rule"]
    hard = mr["hard_modifiers"]
    main_rule = {
        "fam_skill_item_data_assets_count": int(
            mr.get("fam_skill_item_data_assets_count", 0)),
        "fam_skill_item_ids": [int(x) for x in mr["fam_skill_item_ids"]],
        "initial_alcohol_max": int(mr.get("initial_alcohol_max", 0)),
        "ignore_alcohol_condition_ids": [
            asset_id(x["asset"])
            for x in hard.get("FamSkillsIgnoringFamAlcoholCondition", [])],
        "combo_weight_multipliers": [
            {"skill_item_id": asset_id(x["SkillItem"]["asset"]),
             "multiplier": float(x["Multiplier"])}
            for x in hard.get("FamSkillComboWeightMultipliers", [])],
        "fam_alcohol_max_multiplier": float(
            hard.get("FamAlcoholMaxMultiplier", 1.0)),
        "game_levels": list(mr.get("game_levels", [])),
    }
    levels = []
    for lv in de["game_levels"]:
        levels.append({
            "name": lv["name"],
            "level_index": int(lv.get("level_index", 0)),
            "reroll_cost_base": int(lv.get("reroll_cost_base", 0)),
            "fam_skill_combo_base_chance": float(
                lv.get("fam_skill_combo_base_chance", 0.0)),
            "fam_skill_items_count": int(lv.get("fam_skill_items_count", 0)),
            "fam_skill_item_ids": [
                int(x) for x in lv.get("fam_skill_item_ids", [])],
            "fam_skill_combos_count": int(
                lv.get("fam_skill_combos_count", 0)),
            "random_pair_combos": int(lv.get("random_pair_combos", 0)),
            "random_fam_skill_pair_cost_percent": int(
                lv.get("random_fam_skill_pair_cost_percent", 100)),
            "rounds": [{
                "internal_level": int(r.get("InternalLevel", 0)),
                "fam_table_level": int(r.get("FamTableLevel", 0)),
                "fam_alcohol_max": int(r.get("FamAlcoholMax", 0)),
                "reroll_cost_base_override": int(
                    r.get("RerollCostBaseOverride", 0)),
            } for r in lv.get("rounds", [])],
        })
    return {
        "skills": skills, "drinks": drinks, "cutins": cutins, "deck": deck,
        "main_rule": main_rule, "levels": levels,
    }


# ---------------------------------------------------------------------------
# Layer 2: compiled include text -> raw-derived shape
# ---------------------------------------------------------------------------

def parse_inc(repo: Path) -> dict:
    text = (repo / INC_REL).read_text(encoding="utf-8")

    def body(start_marker: str, end_marker: str) -> str:
        start = text.find(start_marker)
        if start < 0:
            raise ValueError(f"missing include marker: {start_marker}")
        end = text.find(end_marker, start)
        if end < 0:
            raise ValueError(f"missing include marker: {end_marker}")
        return text[start:end]

    skills_body = body(
        "const std::vector<RecoveredFamSkillItem>& recovered_fam_skill_items",
        "return kItems;")
    skills = []
    skill_re = re.compile(
        r"\n      RecoveredFamSkillItem\{\n(.*?)\n      \},", re.S)
    for chunk in skill_re.findall(skills_body):
        def field(name: str, pattern: str = r"([^\n]+)") -> str:
            m = re.search(r"/\*" + re.escape(name) + r"=\*/" + pattern, chunk)
            if not m:
                raise ValueError(f"skill field {name} missing in include block")
            return m.group(1).strip()
        req_ids = field("required_unlocked_drink_ids", r"\{([^}]*)\}")
        raw_cat = field("cutin_category_raw", r'"([^"]*)"')
        effects = []
        for eff_cls, has_mag, mag in re.findall(
                r'RecoveredFamSkillEffect\{"([^"]*)", (true|false), ([^}]+)\}',
                chunk):
            effects.append({
                "ability_class": eff_cls,
                "has_magnitude": has_mag == "true",
                "magnitude": float(mag.strip().rstrip("f")),
            })
        skills.append({
            "name": field("name", r'"([^"]*)"'),
            "skill_item_id": int(field("skill_item_id", r"(\d+)")),
            "enabled_serialized": (
                "default_true" if field("enabled", r"(true|false)") == "true"
                else False),
            "enabled": field("enabled", r"(true|false)") == "true",
            "cutin_category": raw_cat if raw_cat else None,
            "cutin_category_num": int(field("cutin_category", r"(\d+)")),
            "required_unlocked_special_drink_count": int(field(
                "required_unlocked_special_drink_count", r"(\d+)")),
            "required_unlocked_drinks": [
                x for x in req_ids.split(",") if x.strip()],
            "required_fam_alcohol_percent": int(field(
                "required_fam_alcohol_percent", r"(\d+)")),
            "item_name_key": field("item_name_key", r'"([^"]*)"'),
            "effects": effects,
            "in_main_game_rule_list": field(
                "in_main_game_rule_list", r"(true|false)") == "true",
            "in_suggest_switch": field(
                "in_suggest_switch", r"(true|false)") == "true",
        })

    rule_body = body(
        "const RecoveredMainGameRule& recovered_main_game_rule",
        "return kRule;")
    def rule_list(name: str) -> list[int]:
        m = re.search(r"/\*" + name + r"=\*/\{([^}]*)\}", rule_body)
        if not m:
            raise ValueError(f"main rule field {name} missing")
        return ints_from_braces(m.group(1))
    combo_mults = [
        {"skill_item_id": int(sid), "multiplier": float(mult.strip().rstrip("f"))}
        for sid, mult in re.findall(
            r"RecoveredFamComboWeightMultiplier\{(\d+), ([^}]+)\}",
            rule_body)]
    main_rule = {
        "fam_skill_item_ids": rule_list("fam_skill_item_ids"),
        "ignore_alcohol_condition_ids": rule_list(
            "ignore_alcohol_condition_ids"),
        "combo_weight_multipliers": combo_mults,
        "fam_alcohol_max_multiplier": float(re.search(
            r"/\*fam_alcohol_max_multiplier=\*/([^,]+),",
            rule_body).group(1).strip().rstrip("f")),
        "initial_alcohol_max": int(re.search(
            r"/\*initial_alcohol_max=\*/(\d+),", rule_body).group(1)),
    }

    levels_body = body(
        "const std::vector<RecoveredGameLevel>& recovered_game_levels",
        "return kLevels;")
    levels = []
    level_re = re.compile(
        r"\n      RecoveredGameLevel\{\n(.*?)\n      \},", re.S)
    for chunk in level_re.findall(levels_body):
        def lfield(name: str, pattern: str) -> str:
            m = re.search(r"/\*" + re.escape(name) + r"=\*/" + pattern, chunk)
            if not m:
                raise ValueError(f"level field {name} missing")
            return m.group(1).strip()
        ids_raw = lfield("fam_skill_item_ids", r"\{([^}]*)\}")
        rounds = [
            {"internal_level": int(a), "fam_table_level": int(b),
             "fam_alcohol_max": int(c),
             "reroll_cost_base_override": int(d)}
            for a, b, c, d in re.findall(
                r"RecoveredGameLevelRound\{(-?\d+), (-?\d+), (-?\d+), (-?\d+)\}",
                chunk)]
        levels.append({
            "name": lfield("name", r'"([^"]*)"'),
            "level_index": int(lfield("level_index", r"(-?\d+)")),
            "reroll_cost_base": int(lfield("reroll_cost_base", r"(-?\d+)")),
            "fam_skill_combo_base_chance": float(
                lfield("fam_skill_combo_base_chance", r"([^\n,]+),").rstrip("f")),
            "fam_skill_item_ids": ints_from_braces(ids_raw),
            "fam_skill_combos_count": int(
                lfield("fam_skill_combos_count", r"(\d+)")),
            "random_pair_combos": int(
                lfield("random_pair_combos", r"(\d+)")),
            "random_fam_skill_pair_cost_percent": int(
                lfield("random_fam_skill_pair_cost_percent", r"(-?\d+)")),
            "rounds": rounds,
        })

    drinks_body = body(
        "const std::vector<RecoveredDrink>& recovered_drinks", "return kDrinks;")
    drinks = [{
        "name": name, "drink_id": int(did), "alcohol": int(alc),
        "bIsSpecial": sp == "true", "bDrawOnlyByTransform": tr == "true",
    } for name, did, alc, sp, tr in re.findall(
        r'RecoveredDrink\{"([^"]*)", (-?\d+), (-?\d+), (true|false), '
        r'(true|false)\}', drinks_body)]

    cutins_body = body(
        "const std::vector<RecoveredTrickCutinAsset>& recovered_trick_cutins",
        "return kCutins;")
    cutins = [{"key": k, "asset": a} for k, a in re.findall(
        r'RecoveredTrickCutinAsset\{"([^"]*)", "([^"]*)"\}', cutins_body)]

    deck_slots = int(re.search(
        r"int recovered_fam_skill_deck_slots\(\) \{\s*return (\d+);",
        text).group(1))
    deck_null = int(re.search(
        r"int recovered_fam_skill_deck_null_slots\(\) \{\s*return (\d+);",
        text).group(1))

    return {
        "skills": skills, "drinks": drinks, "cutins": cutins,
        "deck": {"slots": deck_slots, "null_slots": deck_null},
        "main_rule": main_rule, "levels": levels,
    }


# ---------------------------------------------------------------------------
# Comparison helpers
# ---------------------------------------------------------------------------

def deep_diff(expected, actual, path: str, out: list[str], limit: int = 40) -> None:
    if len(out) >= limit:
        return
    if isinstance(expected, dict) and isinstance(actual, dict):
        for key in expected:
            if key not in actual:
                out.append(f"{path}.{key}: missing actual")
            else:
                deep_diff(expected[key], actual[key], f"{path}.{key}", out, limit)
        for key in actual:
            if key not in expected:
                out.append(f"{path}.{key}: unexpected actual key")
        return
    if isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            out.append(
                f"{path}: length expected {len(expected)} actual {len(actual)}")
            return
        for i, (e, a) in enumerate(zip(expected, actual)):
            deep_diff(e, a, f"{path}[{i}]", out, limit)
        return
    if isinstance(expected, float) and isinstance(actual, float):
        # Compare via exact IEEE-754 bits (magnitudes are doubles, while
        # multipliers are float32 literals rounded here explicitly).
        if struct.pack("<d", expected) != struct.pack("<d", actual):
            out.append(f"{path}: expected {expected!r} actual {actual!r}")
        return
    if expected != actual:
        out.append(f"{path}: expected {expected!r} actual {actual!r}")


def native_alcohol_max(round_max: int, mult: float) -> int:
    """Native formula from 0x144df0df0 (see p16_agent59_fam_native_evidence).

    mult is already a float32 value; returns max(1, RNE((2*mult)*M - 0.5) >> 1)
    in int32 arithmetic.
    """
    m = struct.unpack("<f", struct.pack("<f", mult))[0]
    if not math.isfinite(m) or m < 0.0:
        m = 1.0
    raw = (2.0 * m) * float(round_max) - 0.5
    # Python round() is ties-to-even, matching MXCSR default FE_TONEAREST.
    rounded = int(round(raw))
    q = rounded >> 1
    if q < 1:
        q = 1
    q &= 0xFFFFFFFF
    if q >= 0x80000000:
        q -= 0x100000000
    return q


def runtime_sha256(repo: Path, rel: str) -> str:
    path = repo / rel
    return sha256_file(path) if path.is_file() else "<missing>"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument("--exe", type=Path, default=Path(EXE_REL))
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args(argv)
    repo = args.repo.resolve()

    failures: list[str] = []
    checks: list[dict] = []

    def record(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": ok, "detail": detail})
        if not ok:
            failures.append(f"{name}: {detail}")

    # --- provenance pins -------------------------------------------------
    exe_info = {"path": str(args.exe), "checked": False}
    if args.exe.is_file():
        exe_sha = sha256_file(args.exe)
        exe_size = args.exe.stat().st_size
        exe_info.update({
            "checked": True, "bytes": exe_size, "sha256": exe_sha,
            "matches_pin": exe_sha == EXE_SHA256 and exe_size == EXE_BYTES})
        record("exe_pin", exe_info["matches_pin"],
               f"bytes={exe_size} sha256={exe_sha}")
    else:
        record("exe_pin_skipped", True,
               f"original exe not present at {args.exe}; pin not rechecked")

    dossier_bytes = (repo / DOSSIER_REL).read_bytes()
    dossier_sha = sha256_bytes(dossier_bytes)
    record("dossier_pin", dossier_sha == DOSSIER_SHA256,
           f"bytes={len(dossier_bytes)} sha256={dossier_sha}")
    dossier = json.loads(dossier_bytes.decode("utf-8"))
    record("dossier_schema", dossier.get("schema") == DOSSIER_SCHEMA,
           f"schema={dossier.get('schema')}")

    source_files = dossier.get("source_files", {})
    missing_sources = []
    bad_sources = []
    for rel, meta in source_files.items():
        path = repo / rel
        if not path.is_file():
            missing_sources.append(rel)
            continue
        data = path.read_bytes()
        if len(data) != int(meta.get("bytes", -1)) or \
                sha256_bytes(data) != meta.get("sha256"):
            bad_sources.append(rel)
    record("dossier_source_files",
           not missing_sources and not bad_sources,
           f"files={len(source_files)} missing={missing_sources} "
           f"hash_or_size_mismatch={bad_sources}")

    record("dossier_source_exe_meta",
           dossier.get("source_exe", {}).get("sha256") == EXE_SHA256 and
           int(dossier.get("source_exe", {}).get("bytes", -1)) == EXE_BYTES,
           f"meta_sha256={dossier.get('source_exe', {}).get('sha256')}")

    # --- layer comparisons ----------------------------------------------
    raw = extract_raw(repo)
    dossier_shape = shape_dossier(repo)
    inc = parse_inc(repo)

    raw_counts = {
        "skills": len(raw["skills"]),
        "drinks": len(raw["drinks"]),
        "cutins": len(raw["cutins"]),
        "levels": len(raw["levels"]),
        "rounds": sum(len(lv["rounds"]) for lv in raw["levels"]),
        "deck_slots": raw["deck"]["slots"],
        "deck_null_slots": raw["deck"]["null_slots"],
    }
    record("raw_counts",
           raw_counts == {"skills": 19, "drinks": 12, "cutins": 9,
                          "levels": 5, "rounds": 111, "deck_slots": 20,
                          "deck_null_slots": 20},
           json.dumps(raw_counts, sort_keys=True))

    rule_ev = dossier["rule_0010"]["evidence"]
    raw_main_ids = raw["main_rule"]["fam_skill_item_ids"]
    suggest_ids = set(int(x) for x in rule_ev["suggest_switch_fam_skill_ids"])

    def project_include(section: str, expected_section):
        """Project raw/dossier shape onto fields carried by the .inc file.

        The include intentionally omits derived counts that are recomputable
        from its lists and adds the two rule-list flags, which are derived
        from the rule-0010 evidence and checked here too.
        """
        if section == "skills":
            out = []
            for s in expected_section:
                s2 = dict(s)
                del s2["effect_object_count"]
                # The compiled catalog stores numeric DrinkIDs (asset paths
                # in the raw JSON), matching the runtime `int` field.
                s2["required_unlocked_drinks"] = [
                    str(asset_id(x)) for x in s["required_unlocked_drinks"]]
                s2["in_main_game_rule_list"] = (
                    s["skill_item_id"] in raw_main_ids)
                s2["in_suggest_switch"] = (
                    s["skill_item_id"] in suggest_ids)
                out.append(s2)
            return out
        if section == "main_rule":
            return {k: v for k, v in expected_section.items()
                    if k not in ("fam_skill_item_data_assets_count",
                                 "game_levels")}
        if section == "levels":
            return [{k: v for k, v in lv.items()
                     if k != "fam_skill_items_count"}
                    for lv in expected_section]
        return expected_section

    for layer_name, shape in (("dossier", dossier_shape), ("include", inc)):
        for section in ("skills", "drinks", "cutins", "deck", "main_rule",
                        "levels"):
            expected = raw[section]
            if layer_name == "include":
                expected = project_include(section, expected)
            actual = shape[section]
            diffs: list[str] = []
            deep_diff(expected, actual, f"{layer_name}.{section}", diffs)
            record(f"raw_vs_{layer_name}_{section}", not diffs,
                   "ok" if not diffs else "; ".join(diffs[:8]))

    record("main_rule_ids_vs_rule_evidence",
           rule_ev.get("main_game_rule_fam_ids") == raw_main_ids,
           f"main_ids={raw_main_ids}")
    record("rule_0010_excluded",
           10 not in raw_main_ids and
           rule_ev.get("in_suggest_switch_cases") is False and
           rule_ev.get("suggest_switch_fam_skill_ids") ==
           [i for i in range(1, 20) if i != 10],
           f"suggest_ids={rule_ev.get('suggest_switch_fam_skill_ids')}")
    inc_main_flags = {s["skill_item_id"]: s["in_main_game_rule_list"]
                      for s in inc["skills"]}
    inc_suggest_flags = {s["skill_item_id"]: s["in_suggest_switch"]
                         for s in inc["skills"]}
    record("include_main_rule_flags",
           inc_main_flags == {i: (i in raw_main_ids)
                              for i in range(1, 20)},
           f"true_ids={[i for i, v in inc_main_flags.items() if v]}")
    record("include_suggest_flags",
           inc_suggest_flags == {i: (i != 10) for i in range(1, 20)},
           f"true_ids={[i for i, v in inc_suggest_flags.items() if v]}")

    # --- alcohol-max statistics ------------------------------------------
    max_values = sorted({r["fam_alcohol_max"]
                         for lv in raw["levels"] for r in lv["rounds"]})
    mult = raw["main_rule"]["fam_alcohol_max_multiplier"]
    odd_rounds = 0
    odd_max_values = set()
    tie_diff_values = []
    for lv in raw["levels"]:
        for r in lv["rounds"]:
            m = r["fam_alcohol_max"]
            native_val = native_alcohol_max(m, mult)
            llround_val = max(1, int(math.floor(float(m) * float(mult) + 0.5)))
            if native_val != llround_val:
                odd_rounds += 1
                odd_max_values.add(m)
    for m in max_values:
        native_val = native_alcohol_max(m, mult)
        llround_val = max(1, int(math.floor(float(m) * float(mult) + 0.5)))
        if native_val != llround_val:
            tie_diff_values.append({
                "fam_alcohol_max": m,
                "native_0x144df0df0": native_val,
                "llround_runtime": llround_val,
            })
    stats = {
        "distinct_fam_alcohol_max": len(max_values),
        "min_fam_alcohol_max": min(max_values),
        "max_fam_alcohol_max": max(max_values),
        "hard_multiplier": mult,
        "tie_diff_rounds_at_1_5x": odd_rounds,
        "tie_diff_distinct_values": len(tie_diff_values),
        "tie_diff_values_first5": tie_diff_values[:5],
        "tie_diff_values": tie_diff_values,
    }

    output = {
        "schema": "dgps4.p16-agent59-fam-data-audit.v1",
        "exe": exe_info,
        "dossier_sha256": dossier_sha,
        "raw_counts": raw_counts,
        "runtime_pins": {rel: runtime_sha256(repo, rel)
                         for rel in AUDITED_RUNTIME_PINS},
        "runtime_pins_expected": AUDITED_RUNTIME_PINS,
        "alcohol_max_stats": stats,
        "checks": checks,
        "failures": failures,
    }
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps(output, indent=1, ensure_ascii=True) + "\n",
            encoding="utf-8", newline="\n")

    for check in checks:
        print(f"{'PASS' if check['ok'] else 'FAIL'} {check['name']}: "
              f"{check['detail']}")
    print(f"alcohol_max: distinct={stats['distinct_fam_alcohol_max']} "
          f"min={stats['min_fam_alcohol_max']} "
          f"max={stats['max_fam_alcohol_max']} mult={mult} "
          f"tie_diff_values={stats['tie_diff_distinct_values']} "
          f"tie_diff_rounds={stats['tie_diff_rounds_at_1_5x']}")
    runtime_changed = [rel for rel, pin in AUDITED_RUNTIME_PINS.items()
                       if output["runtime_pins"][rel] != pin]
    if runtime_changed:
        print("note: audited runtime files changed since audit slice authored: "
              + ", ".join(runtime_changed))
    print(f"data audit: checks={len(checks)} failures={len(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
