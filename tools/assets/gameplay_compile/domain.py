"""Core gameplay dataset builders: config, drinks, skill items, Fam rules,
decks, and the derived bar_rules / search_mode / scoring views.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from .common import (
    Inputs,
    check_keys,
    fail,
    norm_asset,
    norm_asset_list,
    norm_bool,
    norm_full_ref,
    norm_int,
    norm_number,
    norm_str,
    norm_text,
    resolve_object_ref,
    sorted_counter,
    summarize_script,
)

SKILL_TEXT_KEYS = (
    "Icons",
    "SkillName",
    "SkillType",
    "bForceMoveToSelectGlass",
    "RankDataMap",
    "SkillVideo",
    "SkillScript",
    "ReactionScript",
    "AfterCheerScript",
)

SKILL_ITEM_PROP_KEYS = (
    "SkillItemID",
    "ItemName",
    "Icon",
    "DescriptionImage",
    "DescriptionImageScale",
    "RandomDrawRate",
    "RequiredAlcohol",
    "RankRequiredAlcohol",
    "bRequiresUnopenedGlass",
    "SkillDataMap",
    "HandCountDrawDecay",
    "bIsSpecial",
    "bNoFadeOnMovieFinish",
    "RankRequiredAlcoholMode",
    "bCanSelect",
    "bAutoRemove",
    "AutoRemoveRemainTurn",
    "bIsEnabled",
)

FAM_SKILL_PROP_KEYS = (
    "ItemName",
    "CutInCategory",
    "SkillItemID",
    "Icon",
    "SkillDataMap",
    "RequiredUnlockedSpecialDrinkCount",
    "RequiredUnlockedDrinks",
    "RequiredFamAlcoholPercent",
    "bIsEnabled",
)

DRINK_PROP_KEYS = (
    "DrinkID",
    "DrinkName",
    "Alcohol",
    "TP",
    "Icon",
    "AdditionalSkills",
    "bDrawOnlyByTransform",
    "bIgnorePerGlassAlcoholEffects",
    "bIsSpecial",
    "AdditionalSpecialSkill",
    "bAlcoholFollowsBartender",
)

MAIN_RULE_PROP_KEYS = (
    "AutoSaveToastClass",
    "CheckSkillItem",
    "DrinkDeckPatterns",
    "DrinkTransformRules",
    "EscapeSpecialSouls",
    "FamAnimationChooserTable",
    "FamSkillItemDataAssets",
    "GameLevelDatas",
    "HardModifiers",
    "InitialAlcoholMax",
    "InitialUnlockedDrinks",
    "LevelLookSrsOutlineMaterial",
    "LevelRoundBannerClass",
    "MaxSearchAvailableCount",
    "NegaPulse",
    "PlayerLevelDataTable",
    "SearchAvailableCountDenominator",
    "SelfDestructTrick",
    "SelfDestructUseCount",
    "TrickCancelButtonClass",
    "TrickCancelButtonOffset",
)


def _int_list(value: Any, where: str, nullable: bool = True) -> list[int] | None:
    if value is None:
        if nullable:
            return None
        fail(f"{where}: expected list, got null")
    if not isinstance(value, list):
        fail(f"{where}: expected list, got {type(value).__name__}")
    out = []
    for i, item in enumerate(value):
        if isinstance(item, bool) or not isinstance(item, int):
            fail(f"{where}[{i}]: expected integer")
        out.append(item)
    return out


def _obj(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        fail(f"{where}: expected object, got {type(value).__name__}")
    return value


def _asset_by_name(inp: Inputs, rel: str) -> dict[str, dict[str, Any]]:
    out = {a["name"]: a for a in inp.assets(rel)}
    if len(out) != len(inp.assets(rel)):
        fail(f"{rel}: duplicate asset names")
    return out


# ---------------------------------------------------------------------------
# skill card normalization (shared by skill_items and fam_rules)
# ---------------------------------------------------------------------------


def normalize_skill_data_map(asset: dict[str, Any], where: str) -> list[dict[str, Any]]:
    props = asset["properties"]
    entries = props.get("SkillDataMap")
    if not isinstance(entries, list) or not entries:
        fail(f"{where}.SkillDataMap: expected non-empty list")
    objects = asset.get("objects") or {}
    if not isinstance(objects, dict):
        fail(f"{where}.objects: expected object")

    out: list[dict[str, Any]] = []
    for i, entry in enumerate(entries):
        ep = f"{where}.SkillDataMap[{i}]"
        check_keys(entry, ("Key", "Value"), ep, ("Key", "Value"))
        key_type = norm_str(entry["Key"], ep + ".Key")
        if not key_type:
            fail(f"{ep}.Key: expected non-empty string")
        value = _obj(entry["Value"], ep + ".Value")
        check_keys(value, SKILL_TEXT_KEYS, ep + ".Value", SKILL_TEXT_KEYS)

        icons = norm_asset_list(value["Icons"], ep + ".Value.Icons", nullable=False)
        skill_name = norm_text(value["SkillName"], ep + ".Value.SkillName")
        skill_type = norm_str(value["SkillType"], ep + ".Value.SkillType")
        if not skill_type:
            fail(f"{ep}.Value.SkillType: expected non-empty string")
        force_move = norm_bool(
            value["bForceMoveToSelectGlass"], ep + ".Value.bForceMoveToSelectGlass"
        )
        if force_move is None:
            fail(f"{ep}.Value.bForceMoveToSelectGlass: missing boolean")

        rank_entries = value["RankDataMap"]
        if not isinstance(rank_entries, list):
            fail(f"{ep}.Value.RankDataMap: expected list")
        ranks: list[dict[str, Any]] = []
        seen_ranks: set[int] = set()
        for j, rank_entry in enumerate(rank_entries):
            rp = f"{ep}.Value.RankDataMap[{j}]"
            check_keys(rank_entry, ("Key", "Value"), rp, ("Key", "Value"))
            key = rank_entry["Key"]
            if not isinstance(key, str) or not key.isdigit():
                fail(f"{rp}.Key: expected canonical non-negative integer string, got {key!r}")
            if len(key) > 1 and key.startswith("0"):
                fail(f"{rp}.Key: non-canonical integer {key!r}")
            rank_num = int(key)
            if rank_num in seen_ranks:
                fail(f"{rp}.Key: duplicate rank {rank_num}")
            seen_ranks.add(rank_num)
            rank_value = _obj(rank_entry["Value"], rp + ".Value")
            check_keys(
                rank_value,
                ("SkillEffects", "SkillDescriptionMain"),
                rp + ".Value",
                ("SkillEffects", "SkillDescriptionMain"),
            )
            effects_in = rank_value["SkillEffects"]
            if not isinstance(effects_in, list):
                fail(f"{rp}.Value.SkillEffects: expected list")
            effects = []
            for k, effect_ref in enumerate(effects_in):
                effect_where = f"{rp}.Value.SkillEffects[{k}]"
                obj_key = resolve_object_ref(effect_ref, objects, effect_where)
                obj = objects[obj_key]
                check_keys(
                    obj,
                    ("name", "className", "outer", "template", "properties"),
                    f"{where}.objects[{obj_key}]",
                    ("name", "className", "outer", "properties"),
                )
                if obj["outer"] != {"$ref": "#"}:
                    fail(f"{where}.objects[{obj_key}].outer: expected {{'$ref': '#'}}")
                template = None
                if obj.get("template") is not None:
                    template = norm_full_ref(
                        obj["template"], f"{where}.objects[{obj_key}].template", nullable=False
                    )
                obj_props = _obj(obj["properties"], f"{where}.objects[{obj_key}].properties")
                effects.append(
                    {
                        "objectKey": obj_key,
                        "name": norm_str(obj["name"], f"{where}.objects[{obj_key}].name"),
                        "className": norm_str(
                            obj["className"], f"{where}.objects[{obj_key}].className"
                        ),
                        "template": template,
                        "properties": obj_props,
                    }
                )
            ranks.append(
                {
                    "rank": rank_num,
                    "rankKey": key,
                    "description": norm_text(
                        rank_value["SkillDescriptionMain"],
                        rp + ".Value.SkillDescriptionMain",
                    ),
                    "effects": effects,
                }
            )
        ranks.sort(key=lambda r: r["rank"])
        out.append(
            {
                "keyType": key_type,
                "skillType": skill_type,
                "name": skill_name,
                "icons": icons,
                "forceMoveToSelectGlass": force_move,
                "ranks": ranks,
                "video": norm_full_ref(value["SkillVideo"], ep + ".Value.SkillVideo"),
                "skillScript": norm_full_ref(value["SkillScript"], ep + ".Value.SkillScript"),
                "reactionScript": norm_full_ref(
                    value["ReactionScript"], ep + ".Value.ReactionScript"
                ),
                "afterCheerScript": norm_full_ref(
                    value["AfterCheerScript"], ep + ".Value.AfterCheerScript"
                ),
            }
        )
    out.sort(key=lambda s: (s["keyType"], s["skillType"]))
    return out


# ---------------------------------------------------------------------------
# config / main game rule
# ---------------------------------------------------------------------------


def normalize_main_rule(props: Any, where: str) -> dict[str, Any]:
    check_keys(props, MAIN_RULE_PROP_KEYS, where, MAIN_RULE_PROP_KEYS)
    offset = _obj(props["TrickCancelButtonOffset"], where + ".TrickCancelButtonOffset")
    check_keys(offset, ("X", "Y"), where + ".TrickCancelButtonOffset", ("X", "Y"))

    patterns = []
    raw_patterns = props["DrinkDeckPatterns"]
    if not isinstance(raw_patterns, list):
        fail(f"{where}.DrinkDeckPatterns: expected list")
    for i, p in enumerate(raw_patterns):
        pp = f"{where}.DrinkDeckPatterns[{i}]"
        check_keys(p, ("StrongDrinkCount", "WeakDrinkCount", "Weight"), pp,
                   ("StrongDrinkCount", "WeakDrinkCount", "Weight"))
        patterns.append(
            {
                "strongDrinkCount": norm_int(p["StrongDrinkCount"], pp + ".StrongDrinkCount"),
                "weakDrinkCount": norm_int(p["WeakDrinkCount"], pp + ".WeakDrinkCount"),
                "weight": norm_int(p["Weight"], pp + ".Weight"),
            }
        )

    transforms = []
    raw_transforms = props["DrinkTransformRules"]
    if not isinstance(raw_transforms, list):
        fail(f"{where}.DrinkTransformRules: expected list")
    for i, t in enumerate(raw_transforms):
        tp = f"{where}.DrinkTransformRules[{i}]"
        check_keys(
            t,
            ("SourceType", "SourceDrink", "SourceAlcoholType", "TargetDrink", "Rate",
             "bRequireTargetUnlocked"),
            tp,
            ("SourceType", "SourceDrink", "SourceAlcoholType", "TargetDrink", "Rate",
             "bRequireTargetUnlocked"),
        )
        transforms.append(
            {
                "sourceType": norm_str(t["SourceType"], tp + ".SourceType"),
                "sourceDrink": norm_asset(t["SourceDrink"], tp + ".SourceDrink", nullable=False),
                "sourceAlcoholType": norm_str(t["SourceAlcoholType"], tp + ".SourceAlcoholType"),
                "targetDrink": norm_asset(t["TargetDrink"], tp + ".TargetDrink", nullable=False),
                "rate": norm_int(t["Rate"], tp + ".Rate"),
                "requireTargetUnlocked": norm_bool(
                    t["bRequireTargetUnlocked"], tp + ".bRequireTargetUnlocked"
                ),
            }
        )

    hard = _obj(props["HardModifiers"], where + ".HardModifiers")
    check_keys(
        hard,
        ("FamSkillsIgnoringFamAlcoholCondition", "FamSkillComboWeightMultipliers",
         "FamAlcoholMaxMultiplier"),
        where + ".HardModifiers",
        ("FamSkillsIgnoringFamAlcoholCondition", "FamSkillComboWeightMultipliers",
         "FamAlcoholMaxMultiplier"),
    )
    multipliers = []
    raw_mults = hard["FamSkillComboWeightMultipliers"]
    if not isinstance(raw_mults, list):
        fail(f"{where}.HardModifiers.FamSkillComboWeightMultipliers: expected list")
    for i, m in enumerate(raw_mults):
        mp = f"{where}.HardModifiers.FamSkillComboWeightMultipliers[{i}]"
        check_keys(m, ("SkillItem", "Multiplier"), mp, ("SkillItem", "Multiplier"))
        multipliers.append(
            {
                "skillItem": norm_asset(m["SkillItem"], mp + ".SkillItem", nullable=False),
                "multiplier": norm_number(m["Multiplier"], mp + ".Multiplier"),
            }
        )

    return {
        "initialAlcoholMax": norm_int(props["InitialAlcoholMax"], where + ".InitialAlcoholMax"),
        "initialUnlockedDrinks": norm_asset_list(
            props["InitialUnlockedDrinks"], where + ".InitialUnlockedDrinks", nullable=False
        ),
        "drinkDeckPatterns": patterns,
        "drinkTransformRules": transforms,
        "gameLevelDatas": norm_asset_list(
            props["GameLevelDatas"], where + ".GameLevelDatas", nullable=False
        ),
        "famSkillItemDataAssets": norm_asset_list(
            props["FamSkillItemDataAssets"], where + ".FamSkillItemDataAssets", nullable=False
        ),
        "playerLevelDataTable": norm_asset(
            props["PlayerLevelDataTable"], where + ".PlayerLevelDataTable", nullable=False
        ),
        "checkSkillItem": norm_asset(
            props["CheckSkillItem"], where + ".CheckSkillItem", nullable=False
        ),
        "selfDestructTrick": norm_asset(
            props["SelfDestructTrick"], where + ".SelfDestructTrick", nullable=False
        ),
        "selfDestructUseCount": norm_int(
            props["SelfDestructUseCount"], where + ".SelfDestructUseCount"
        ),
        "escapeSpecialSouls": norm_asset_list(
            props["EscapeSpecialSouls"], where + ".EscapeSpecialSouls", nullable=False
        ),
        "maxSearchAvailableCount": norm_int(
            props["MaxSearchAvailableCount"], where + ".MaxSearchAvailableCount"
        ),
        "searchAvailableCountDenominator": norm_int(
            props["SearchAvailableCountDenominator"],
            where + ".SearchAvailableCountDenominator",
        ),
        "negaPulse": norm_asset(props["NegaPulse"], where + ".NegaPulse", nullable=False),
        "famAnimationChooserTable": norm_asset(
            props["FamAnimationChooserTable"], where + ".FamAnimationChooserTable",
            nullable=False,
        ),
        "levelLookSrsOutlineMaterial": norm_asset(
            props["LevelLookSrsOutlineMaterial"], where + ".LevelLookSrsOutlineMaterial",
            nullable=False,
        ),
        "autoSaveToastClass": norm_full_ref(
            props["AutoSaveToastClass"], where + ".AutoSaveToastClass", nullable=False
        ),
        "levelRoundBannerClass": norm_full_ref(
            props["LevelRoundBannerClass"], where + ".LevelRoundBannerClass", nullable=False
        ),
        "trickCancelButtonClass": norm_full_ref(
            props["TrickCancelButtonClass"], where + ".TrickCancelButtonClass", nullable=False
        ),
        "trickCancelButtonOffset": {
            "x": norm_number(offset["X"], where + ".TrickCancelButtonOffset.X"),
            "y": norm_number(offset["Y"], where + ".TrickCancelButtonOffset.Y"),
        },
        "hardModifiers": {
            "famSkillsIgnoringFamAlcoholCondition": norm_asset_list(
                hard["FamSkillsIgnoringFamAlcoholCondition"],
                where + ".HardModifiers.FamSkillsIgnoringFamAlcoholCondition",
                nullable=False,
            ),
            "famSkillComboWeightMultipliers": multipliers,
            "famAlcoholMaxMultiplier": norm_number(
                hard["FamAlcoholMaxMultiplier"],
                where + ".HardModifiers.FamAlcoholMaxMultiplier",
            ),
        },
    }


def _main_rule_props(inp: Inputs) -> dict[str, Any]:
    assets = inp.assets("data/main_game_rule.json")
    if len(assets) != 1:
        fail(f"main_game_rule expected 1 asset, got {len(assets)}")
    return assets[0]["properties"]


def normalize_characters(inp: Inputs) -> list[dict[str, Any]]:
    out = []
    for a in inp.assets("data/characters.json"):
        where = f"characters[{a['name']}]"
        props = a["properties"]
        if "/Character/Fam/" in a["asset"] or a["name"] == "Data_Initialize_Fam":
            check_keys(
                props,
                ("AlcoholMax", "LevelUpThreshold", "LevelUpThresholdOffset"),
                where,
                ("AlcoholMax", "LevelUpThreshold", "LevelUpThresholdOffset"),
            )
            off = _obj(props["LevelUpThresholdOffset"], where + ".LevelUpThresholdOffset")
            check_keys(off, ("Min", "Max"), where + ".LevelUpThresholdOffset", ("Min", "Max"))
            out.append(
                {
                    "id": a["name"],
                    "asset": a["asset"],
                    "kind": "fam",
                    "alcoholMax": norm_int(props["AlcoholMax"], where + ".AlcoholMax"),
                    "levelUpThreshold": norm_int(
                        props["LevelUpThreshold"], where + ".LevelUpThreshold"
                    ),
                    "levelUpThresholdOffset": {
                        "min": norm_int(off["Min"], where + ".LevelUpThresholdOffset.Min"),
                        "max": norm_int(off["Max"], where + ".LevelUpThresholdOffset.Max"),
                    },
                }
            )
        else:
            check_keys(
                props,
                ("AlcoholMax", "AbilitySets", "InputConfig"),
                where,
                ("AlcoholMax", "AbilitySets", "InputConfig"),
            )
            out.append(
                {
                    "id": a["name"],
                    "asset": a["asset"],
                    "kind": "player",
                    "alcoholMax": norm_int(props["AlcoholMax"], where + ".AlcoholMax"),
                    "abilitySets": norm_asset_list(
                        props["AbilitySets"], where + ".AbilitySets", nullable=False
                    ),
                    "inputConfig": norm_asset(
                        props["InputConfig"], where + ".InputConfig", nullable=False
                    ),
                }
            )
    out.sort(key=lambda r: r["id"])
    return out


def build_config(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    rule = normalize_main_rule(_main_rule_props(inp), "main_game_rule.properties")
    characters = normalize_characters(inp)

    setup = []
    for a in inp.assets("data/character_setup.json"):
        where = f"character_setup[{a['name']}]"
        check_keys(
            a,
            ("asset", "className", "name", "exportIndex", "properties",
             "decodeStatus", "decodeWarningCount", "decodeWarnings"),
            where,
        )
        props = _obj(a["properties"], where + ".properties")
        warnings = a.get("decodeWarnings") or []
        if not isinstance(warnings, list):
            fail(f"{where}.decodeWarnings: expected list")
        warning_count = a.get("decodeWarningCount") or 0
        if warning_count != len(warnings):
            fail(f"{where}: decodeWarningCount != len(decodeWarnings)")
        status = a.get("decodeStatus") or "ok"
        setup.append(
            {
                "id": a["name"],
                "asset": a["asset"],
                "className": a["className"],
                "exportIndex": a.get("exportIndex", 0),
                "status": status,
                "warningCount": warning_count,
                "warnings": list(warnings),
                "properties": props,
            }
        )
    setup.sort(key=lambda r: r["asset"])

    data = {
        "mainGameRule": rule,
        "characters": characters,
        "characterSetup": setup,
    }
    counts = {
        "mainGameRules": 1,
        "characters": len(characters),
        "characterSetup": len(setup),
        "characterSetupDecoded": sum(1 for s in setup if s["status"] == "ok"),
        "characterSetupFailed": sum(1 for s in setup if s["status"] != "ok"),
        "characterSetupEmptyProperties": sum(1 for s in setup if not s["properties"]),
        "drinkDeckPatterns": len(rule["drinkDeckPatterns"]),
        "drinkTransformRules": len(rule["drinkTransformRules"]),
        "initialUnlockedDrinks": len(rule["initialUnlockedDrinks"]),
        "gameLevels": len(rule["gameLevelDatas"]),
        "famSkillOrder": len(rule["famSkillItemDataAssets"]),
        "escapeSpecialSouls": len(rule["escapeSpecialSouls"]),
    }
    return data, counts


# ---------------------------------------------------------------------------
# drinks
# ---------------------------------------------------------------------------


def build_drinks(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    assets = inp.assets("data/drinks.json")
    skill_items = {a["asset"] for a in inp.assets("data/skill_items.json")}
    out = []
    for a in assets:
        where = f"drinks[{a['name']}]"
        props = _obj(a["properties"], where + ".properties")
        check_keys(props, DRINK_PROP_KEYS, where + ".properties",
                   ("DrinkID", "DrinkName", "Alcohol", "Icon"))
        extra_skills = props.get("AdditionalSkills")
        if extra_skills is None:
            extra_skills = []
        if not isinstance(extra_skills, list):
            fail(f"{where}.AdditionalSkills: expected list")
        skills = []
        for i, s in enumerate(extra_skills):
            sp = f"{where}.AdditionalSkills[{i}]"
            check_keys(s, ("Skill", "Weight"), sp, ("Skill", "Weight"))
            skill_asset = norm_asset(s["Skill"], sp + ".Skill", nullable=False)
            if skill_asset not in skill_items:
                fail(f"{sp}.Skill: unresolved skill item {skill_asset}")
            skills.append(
                {
                    "skill": skill_asset,
                    "weight": norm_int(s["Weight"], sp + ".Weight"),
                }
            )
        special_skill = norm_asset(
            props.get("AdditionalSpecialSkill"), where + ".AdditionalSpecialSkill"
        )
        if special_skill is not None and special_skill not in skill_items:
            fail(f"{where}.AdditionalSpecialSkill: unresolved skill item {special_skill}")
        out.append(
            {
                "id": a["name"],
                "asset": a["asset"],
                "className": a["className"],
                "drinkId": norm_int(props["DrinkID"], where + ".DrinkID"),
                "nameText": norm_text(props["DrinkName"], where + ".DrinkName", nullable=False),
                "alcohol": norm_int(props["Alcohol"], where + ".Alcohol"),
                "tp": norm_int(props.get("TP"), where + ".TP"),
                "icon": norm_asset(props["Icon"], where + ".Icon", nullable=False),
                "additionalSkills": skills,
                "additionalSpecialSkill": special_skill,
                "special": norm_bool(props.get("bIsSpecial"), where + ".bIsSpecial", False),
                "drawOnlyByTransform": norm_bool(
                    props.get("bDrawOnlyByTransform"), where + ".bDrawOnlyByTransform", False
                ),
                "ignorePerGlassAlcoholEffects": norm_bool(
                    props.get("bIgnorePerGlassAlcoholEffects"),
                    where + ".bIgnorePerGlassAlcoholEffects",
                    False,
                ),
                "alcoholFollowsBartender": norm_bool(
                    props.get("bAlcoholFollowsBartender"),
                    where + ".bAlcoholFollowsBartender",
                    False,
                ),
            }
        )
    out.sort(key=lambda r: (r["drinkId"], r["id"]))
    if len({r["drinkId"] for r in out}) != len(out):
        fail("drinks: duplicate DrinkID")
    counts = {
        "drinks": len(out),
        "specialDrinks": sum(1 for r in out if r["special"]),
        "transformOnlyDrinks": sum(1 for r in out if r["drawOnlyByTransform"]),
        "additionalSkillEntries": sum(len(r["additionalSkills"]) for r in out),
        "specialSkillLinks": sum(1 for r in out if r["additionalSpecialSkill"]),
    }
    return {"drinks": out}, counts


# ---------------------------------------------------------------------------
# skill items
# ---------------------------------------------------------------------------


def build_skill_items(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    out = []
    for a in inp.assets("data/skill_items.json"):
        where = f"skill_items[{a['name']}]"
        props = _obj(a["properties"], where + ".properties")
        check_keys(props, SKILL_ITEM_PROP_KEYS, where + ".properties",
                   ("SkillItemID", "ItemName", "Icon", "SkillDataMap"))
        variant = "v2" if a["name"].startswith("DA_SkillItemV2_") else "legacy"
        if variant == "legacy" and not a["name"].startswith("DA_SkillItem_"):
            fail(f"{where}: unexpected legacy asset name")
        out.append(
            {
                "id": a["name"],
                "asset": a["asset"],
                "className": a["className"],
                "variant": variant,
                "skillItemId": norm_int(props["SkillItemID"], where + ".SkillItemID"),
                "enabled": norm_bool(props.get("bIsEnabled"), where + ".bIsEnabled", True),
                "special": norm_bool(props.get("bIsSpecial"), where + ".bIsSpecial", False),
                "canSelect": norm_bool(props.get("bCanSelect"), where + ".bCanSelect", True),
                "autoRemove": norm_bool(
                    props.get("bAutoRemove"), where + ".bAutoRemove", False
                ),
                "autoRemoveRemainTurn": norm_int(
                    props.get("AutoRemoveRemainTurn"), where + ".AutoRemoveRemainTurn"
                ),
                "requiresUnopenedGlass": norm_bool(
                    props.get("bRequiresUnopenedGlass"), where + ".bRequiresUnopenedGlass", False
                ),
                "noFadeOnMovieFinish": norm_bool(
                    props.get("bNoFadeOnMovieFinish"), where + ".bNoFadeOnMovieFinish", False
                ),
                "itemName": norm_text(props["ItemName"], where + ".ItemName", nullable=False),
                "icon": norm_asset(props["Icon"], where + ".Icon", nullable=False),
                "descriptionImage": norm_asset(
                    props.get("DescriptionImage"), where + ".DescriptionImage"
                ),
                "descriptionImageScale": norm_number(
                    props.get("DescriptionImageScale"), where + ".DescriptionImageScale"
                ),
                "randomDrawRate": norm_int(
                    props.get("RandomDrawRate"), where + ".RandomDrawRate"
                ),
                "requiredAlcohol": norm_int(
                    props.get("RequiredAlcohol"), where + ".RequiredAlcohol"
                ),
                "rankRequiredAlcohol": _int_list(
                    props.get("RankRequiredAlcohol"), where + ".RankRequiredAlcohol"
                ),
                "rankRequiredAlcoholMode": norm_str(
                    props.get("RankRequiredAlcoholMode"), where + ".RankRequiredAlcoholMode"
                ),
                "handCountDrawDecay": norm_number(
                    props.get("HandCountDrawDecay"), where + ".HandCountDrawDecay"
                ),
                "skills": normalize_skill_data_map(a, where),
            }
        )
    out.sort(
        key=lambda r: (
            r["skillItemId"] if r["skillItemId"] is not None else -1,
            0 if r["variant"] == "v2" else 1,
            r["id"],
        )
    )
    id_counts = Counter(r["skillItemId"] for r in out)
    duplicate_ids = sorted(k for k, v in id_counts.items() if v > 1)
    skill_entries = sum(len(r["skills"]) for r in out)
    rank_entries = sum(len(s["ranks"]) for r in out for s in r["skills"])
    effect_refs = sum(
        len(rank["effects"]) for r in out for s in r["skills"] for rank in s["ranks"]
    )
    counts = {
        "skillItems": len(out),
        "v2Items": sum(1 for r in out if r["variant"] == "v2"),
        "legacyItems": sum(1 for r in out if r["variant"] == "legacy"),
        "enabledItems": sum(1 for r in out if r["enabled"]),
        "disabledItems": sum(1 for r in out if not r["enabled"]),
        "skillEntries": skill_entries,
        "rankEntries": rank_entries,
        "effectRefs": effect_refs,
        "duplicateSkillItemIds": duplicate_ids,
    }
    return {"skillItems": out}, counts


# ---------------------------------------------------------------------------
# Fam rules
# ---------------------------------------------------------------------------


def build_fam_rules(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    rule = normalize_main_rule(_main_rule_props(inp), "main_game_rule.properties")
    skills = []
    for a in inp.assets("data/fam_skills.json"):
        where = f"fam_skills[{a['name']}]"
        props = _obj(a["properties"], where + ".properties")
        check_keys(props, FAM_SKILL_PROP_KEYS, where + ".properties",
                   ("SkillItemID", "ItemName", "Icon", "SkillDataMap"))
        skills.append(
            {
                "id": a["name"],
                "asset": a["asset"],
                "className": a["className"],
                "skillItemId": norm_int(props["SkillItemID"], where + ".SkillItemID"),
                "enabled": norm_bool(props.get("bIsEnabled"), where + ".bIsEnabled", True),
                "cutInCategory": norm_str(props.get("CutInCategory"), where + ".CutInCategory"),
                "itemName": norm_text(props["ItemName"], where + ".ItemName", nullable=False),
                "icon": norm_asset(props["Icon"], where + ".Icon", nullable=False),
                "requiredUnlockedSpecialDrinkCount": norm_int(
                    props.get("RequiredUnlockedSpecialDrinkCount"),
                    where + ".RequiredUnlockedSpecialDrinkCount",
                ),
                "requiredUnlockedDrinks": norm_asset_list(
                    props.get("RequiredUnlockedDrinks"), where + ".RequiredUnlockedDrinks"
                ),
                "requiredFamAlcoholPercent": norm_number(
                    props.get("RequiredFamAlcoholPercent"),
                    where + ".RequiredFamAlcoholPercent",
                ),
                "skills": normalize_skill_data_map(a, where),
            }
        )
    skills.sort(key=lambda r: (r["skillItemId"], r["id"]))
    skill_assets = {r["asset"] for r in skills}
    if len(skills) != len(skill_assets):
        fail("fam_skills: duplicate asset paths")

    order = rule["famSkillItemDataAssets"]
    for asset_path in order:
        if asset_path not in skill_assets:
            fail(f"fam rules order references unknown Fam skill {asset_path}")
    for asset_path in rule["hardModifiers"]["famSkillsIgnoringFamAlcoholCondition"]:
        if asset_path not in skill_assets:
            fail(f"hardModifiers references unknown Fam skill {asset_path}")
    for mult in rule["hardModifiers"]["famSkillComboWeightMultipliers"]:
        if mult["skillItem"] not in skill_assets:
            fail(f"hardModifiers multiplier references unknown Fam skill {mult['skillItem']}")

    decks = inp.assets("data/fam_skill_deck.json")
    if len(decks) != 1:
        fail(f"fam_skill_deck expected 1 asset, got {len(decks)}")
    deck_asset = decks[0]
    deck_props = _obj(deck_asset["properties"], "fam_skill_deck.properties")
    check_keys(deck_props, ("DeckItems",), "fam_skill_deck.properties", ("DeckItems",))
    raw_items = deck_props["DeckItems"]
    if not isinstance(raw_items, list):
        fail("fam_skill_deck.DeckItems: expected list")
    deck_items = []
    for i, item in enumerate(raw_items):
        where = f"fam_skill_deck.DeckItems[{i}]"
        check_keys(item, ("SkillItemDataAsset", "NeedRoundCount"), where,
                   ("SkillItemDataAsset", "NeedRoundCount"))
        deck_items.append(
            {
                "skillItem": norm_asset(
                    item["SkillItemDataAsset"], where + ".SkillItemDataAsset"
                ),
                "needRoundCount": norm_int(
                    item["NeedRoundCount"], where + ".NeedRoundCount"
                ),
            }
        )
    deck = {
        "id": deck_asset["name"],
        "asset": deck_asset["asset"],
        "className": deck_asset["className"],
        "items": deck_items,
    }

    cutins = inp.assets("data/fam_trick_cutin.json")
    if len(cutins) != 1:
        fail(f"fam_trick_cutin expected 1 asset, got {len(cutins)}")
    cutin_asset = cutins[0]
    cutin_props = _obj(cutin_asset["properties"], "fam_trick_cutin.properties")
    check_keys(cutin_props, ("Flipbooks",), "fam_trick_cutin.properties", ("Flipbooks",))
    raw_flipbooks = cutin_props["Flipbooks"]
    if not isinstance(raw_flipbooks, list):
        fail("fam_trick_cutin.Flipbooks: expected list")
    flipbooks = []
    seen_keys: set[str] = set()
    for i, fb in enumerate(raw_flipbooks):
        where = f"fam_trick_cutin.Flipbooks[{i}]"
        check_keys(fb, ("Key", "Value"), where, ("Key", "Value"))
        key = norm_str(fb["Key"], where + ".Key")
        if not key or key in seen_keys:
            fail(f"{where}.Key: missing or duplicate key {key!r}")
        seen_keys.add(key)
        flipbooks.append(
            {"key": key, "asset": norm_asset(fb["Value"], where + ".Value", nullable=False)}
        )
    flipbooks.sort(key=lambda r: r["key"])
    trick_cutin = {
        "id": cutin_asset["name"],
        "asset": cutin_asset["asset"],
        "className": cutin_asset["className"],
        "flipbooks": flipbooks,
    }

    data = {
        "skills": skills,
        "skillOrder": list(order),
        "hardModifiers": rule["hardModifiers"],
        "skillDeck": deck,
        "trickCutIn": trick_cutin,
    }
    counts = {
        "famSkills": len(skills),
        "enabledFamSkills": sum(1 for r in skills if r["enabled"]),
        "disabledFamSkills": sum(1 for r in skills if not r["enabled"]),
        "famSkillOrderEntries": len(order),
        "skillDeckItems": len(deck_items),
        "skillDeckFilledItems": sum(1 for i in deck_items if i["skillItem"] is not None),
        "trickCutInFlipbooks": len(flipbooks),
    }
    return data, counts


# ---------------------------------------------------------------------------
# decks
# ---------------------------------------------------------------------------


def build_decks(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    rule = normalize_main_rule(_main_rule_props(inp), "main_game_rule.properties")
    drinks = {a["asset"] for a in inp.assets("data/drinks.json")}
    for asset_path in rule["initialUnlockedDrinks"]:
        if asset_path not in drinks:
            fail(f"initialUnlockedDrinks references unknown drink {asset_path}")
    templates = []
    for a in inp.assets("data/deck_templates.json"):
        where = f"deck_templates[{a['name']}]"
        props = _obj(a["properties"], where + ".properties")
        allowed = ("Rate", "StrongDrinkCount", "WeakDrinkCount")
        check_keys(props, allowed, where + ".properties", ("StrongDrinkCount",))
        templates.append(
            {
                "id": a["name"],
                "asset": a["asset"],
                "className": a["className"],
                "rate": norm_int(props.get("Rate"), where + ".Rate"),
                "strongDrinkCount": norm_int(
                    props["StrongDrinkCount"], where + ".StrongDrinkCount"
                ),
                "weakDrinkCount": norm_int(
                    props.get("WeakDrinkCount"), where + ".WeakDrinkCount"
                ),
                "omittedFields": [k for k in allowed if k not in props],
            }
        )
    templates.sort(key=lambda r: r["id"])
    data = {
        "templates": templates,
        "patterns": rule["drinkDeckPatterns"],
        "initialUnlockedDrinks": rule["initialUnlockedDrinks"],
    }
    counts = {
        "deckTemplates": len(templates),
        "deckTemplatesWithOmittedFields": sum(1 for t in templates if t["omittedFields"]),
        "deckPatterns": len(rule["drinkDeckPatterns"]),
        "initialUnlockedDrinks": len(rule["initialUnlockedDrinks"]),
    }
    return data, counts


# ---------------------------------------------------------------------------
# Derived bar rules view
# ---------------------------------------------------------------------------


def build_bar_rules(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    from . import world

    rule = normalize_main_rule(_main_rule_props(inp), "main_game_rule.properties")
    drinks = {r["asset"]: r for r in build_drinks(inp)[0]["drinks"]}
    cards = {r["asset"]: r for r in build_skill_items(inp)[0]["skillItems"]}
    fams = {r["asset"]: r for r in build_fam_rules(inp)[0]["skills"]}
    souls = {r["asset"]: r for r in world.build_souls(inp)[0]["souls"]}
    levels = {r["asset"]: r for r in world.build_levels(inp)[0]["levels"]}
    nega_asset = inp.assets("data/nega_pulse.json")[0]["asset"]

    def drink_ref(asset_path: str) -> dict[str, Any]:
        rec = drinks.get(asset_path)
        if rec is None:
            fail(f"bar_rules: unresolved drink reference {asset_path}")
        return {
            "asset": rec["asset"],
            "id": rec["id"],
            "drinkId": rec["drinkId"],
            "nameText": rec["nameText"],
            "alcohol": rec["alcohol"],
        }

    def skill_ref(asset_path: str) -> dict[str, Any]:
        rec = cards.get(asset_path)
        if rec is None:
            fail(f"bar_rules: unresolved skill item reference {asset_path}")
        return {
            "asset": rec["asset"],
            "id": rec["id"],
            "skillItemId": rec["skillItemId"],
            "itemName": rec["itemName"],
            "variant": rec["variant"],
            "enabled": rec["enabled"],
        }

    def fam_ref(asset_path: str) -> dict[str, Any]:
        rec = fams.get(asset_path)
        if rec is None:
            fail(f"bar_rules: unresolved Fam skill reference {asset_path}")
        return {
            "asset": rec["asset"],
            "id": rec["id"],
            "skillItemId": rec["skillItemId"],
            "itemName": rec["itemName"],
            "enabled": rec["enabled"],
        }

    def soul_ref(asset_path: str) -> dict[str, Any]:
        rec = souls.get(asset_path)
        if rec is None:
            fail(f"bar_rules: unresolved soul reference {asset_path}")
        return {
            "asset": rec["asset"],
            "id": rec["id"],
            "soulId": rec["soulId"],
            "soulName": rec["soulName"],
        }

    def level_ref(asset_path: str) -> dict[str, Any]:
        rec = levels.get(asset_path)
        if rec is None:
            fail(f"bar_rules: unresolved game level reference {asset_path}")
        return {
            "asset": rec["asset"],
            "id": rec["id"],
            "order": rec["order"],
            "levelIndex": rec["levelIndex"],
        }

    if rule["playerLevelDataTable"] != inp.files["data/tables/DT_PlayerLevelStatus.json"]["asset"]:
        fail("bar_rules: PlayerLevelDataTable does not match extracted DT_PlayerLevelStatus")
    if rule["negaPulse"] != nega_asset:
        fail("bar_rules: NegaPulse does not match extracted DA_NegaPulse")
    if set(rule["gameLevelDatas"]) != set(levels):
        fail("bar_rules: GameLevelDatas do not match extracted game levels")
    if len(rule["gameLevelDatas"]) != len(set(rule["gameLevelDatas"])):
        fail("bar_rules: duplicate GameLevelDatas entries")

    transforms = []
    for t in rule["drinkTransformRules"]:
        transforms.append(
            {
                "sourceType": t["sourceType"],
                "sourceDrink": drink_ref(t["sourceDrink"]),
                "sourceAlcoholType": t["sourceAlcoholType"],
                "targetDrink": drink_ref(t["targetDrink"]),
                "rate": t["rate"],
                "requireTargetUnlocked": t["requireTargetUnlocked"],
            }
        )

    hard = rule["hardModifiers"]
    resolved_hard = {
        "famSkillsIgnoringFamAlcoholCondition": [
            fam_ref(a) for a in hard["famSkillsIgnoringFamAlcoholCondition"]
        ],
        "famSkillComboWeightMultipliers": [
            {"skillItem": fam_ref(m["skillItem"]), "multiplier": m["multiplier"]}
            for m in hard["famSkillComboWeightMultipliers"]
        ],
        "famAlcoholMaxMultiplier": hard["famAlcoholMaxMultiplier"],
    }

    data = {
        "constants": {
            "initialAlcoholMax": rule["initialAlcoholMax"],
            "maxSearchAvailableCount": rule["maxSearchAvailableCount"],
            "searchAvailableCountDenominator": rule["searchAvailableCountDenominator"],
            "selfDestructUseCount": rule["selfDestructUseCount"],
            "famAlcoholMaxMultiplier": hard["famAlcoholMaxMultiplier"],
        },
        "initialUnlockedDrinks": [drink_ref(a) for a in rule["initialUnlockedDrinks"]],
        "transformRules": transforms,
        "hardModifiers": resolved_hard,
        "specialItems": {
            "checkSkillItem": skill_ref(rule["checkSkillItem"]),
            "selfDestructTrick": skill_ref(rule["selfDestructTrick"]),
            "escapeSpecialSouls": [soul_ref(a) for a in rule["escapeSpecialSouls"]],
            "negaPulse": {"asset": nega_asset, "id": inp.assets("data/nega_pulse.json")[0]["name"]},
            "playerLevelDataTable": rule["playerLevelDataTable"],
            "gameLevels": [level_ref(a) for a in rule["gameLevelDatas"]],
            "famAnimationChooserTable": rule["famAnimationChooserTable"],
            "levelLookSrsOutlineMaterial": rule["levelLookSrsOutlineMaterial"],
            "widgetClasses": {
                "autoSaveToastClass": rule["autoSaveToastClass"],
                "levelRoundBannerClass": rule["levelRoundBannerClass"],
                "trickCancelButtonClass": rule["trickCancelButtonClass"],
            },
            "trickCancelButtonOffset": rule["trickCancelButtonOffset"],
        },
    }
    counts = {
        "constants": len(data["constants"]),
        "initialUnlockedDrinks": len(data["initialUnlockedDrinks"]),
        "transformRules": len(transforms),
        "hardModifierFamSkills": len(resolved_hard["famSkillsIgnoringFamAlcoholCondition"]),
        "hardModifierComboMultipliers": len(resolved_hard["famSkillComboWeightMultipliers"]),
        "escapeSpecialSouls": len(data["specialItems"]["escapeSpecialSouls"]),
        "gameLevels": len(data["specialItems"]["gameLevels"]),
        "widgetClasses": len(data["specialItems"]["widgetClasses"]),
    }
    return data, counts


# ---------------------------------------------------------------------------
# Search mode
# ---------------------------------------------------------------------------

INTERACT_POINT_PROP_KEYS = (
    "SpotID",
    "Script",
    "bIsEnabled",
    "AppearOn",
    "HiddenPaintingMaterial",
    "HiddenPaintingSourceMaterials",
)

KEY_ITEM_PROP_KEYS = (
    "KeyItemID",
    "KeyItemName",
    "Description",
    "DisplaySpotID",
    "Icon",
    "UnlockDrinksOnFirstGrant",
    "GrantOnFamDefeatedBy",
)


def _event_script_index(inp: Inputs) -> dict[str, tuple[dict[str, Any], str]]:
    index: dict[str, tuple[dict[str, Any], str]] = {}
    for rel in sorted(inp.files):
        if not rel.startswith("event_scripts/") or not rel.endswith(".json"):
            continue
        category = rel.rsplit("/", 1)[-1][:-5]
        for asset in inp.files[rel]["assets"]:
            if asset["asset"] in index:
                fail(f"duplicate script asset {asset['asset']} in {rel}")
            index[asset["asset"]] = (asset, category)
    return index


def build_search_mode(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    rule = normalize_main_rule(_main_rule_props(inp), "main_game_rule.properties")
    drinks = {a["asset"] for a in inp.assets("data/drinks.json")}
    skills = {a["asset"] for a in inp.assets("data/skill_items.json")}
    scripts = _event_script_index(inp)

    interact_points = []
    for a in inp.assets("data/interact_points.json"):
        where = f"interact_points[{a['name']}]"
        props = _obj(a["properties"], where + ".properties")
        check_keys(props, INTERACT_POINT_PROP_KEYS, where + ".properties",
                   ("SpotID", "Script"))
        script_asset = norm_asset(props["Script"], where + ".Script", nullable=False)
        if script_asset not in scripts:
            fail(f"{where}.Script: unresolved script {script_asset}")
        spot_id = norm_str(props["SpotID"], where + ".SpotID")
        if not spot_id:
            fail(f"{where}.SpotID: expected non-empty string")
        interact_points.append(
            {
                "id": a["name"],
                "asset": a["asset"],
                "className": a["className"],
                "spotId": spot_id,
                "enabled": norm_bool(props.get("bIsEnabled"), where + ".bIsEnabled", True),
                "script": script_asset,
                "appearOn": norm_str(props.get("AppearOn"), where + ".AppearOn"),
                "hiddenPaintingMaterial": norm_asset(
                    props.get("HiddenPaintingMaterial"), where + ".HiddenPaintingMaterial"
                ),
                "hiddenPaintingSourceMaterials": norm_asset_list(
                    props.get("HiddenPaintingSourceMaterials"),
                    where + ".HiddenPaintingSourceMaterials",
                ),
            }
        )
    interact_points.sort(key=lambda r: (r["spotId"], r["id"]))
    if len({r["spotId"] for r in interact_points}) != len(interact_points):
        fail("interact_points: duplicate SpotID")
    spot_ids = {r["spotId"] for r in interact_points}

    key_items = []
    for a in inp.assets("data/key_items.json"):
        where = f"key_items[{a['name']}]"
        props = _obj(a["properties"], where + ".properties")
        check_keys(props, KEY_ITEM_PROP_KEYS, where + ".properties",
                   ("KeyItemID", "KeyItemName", "Description", "DisplaySpotID"))
        spot_id = norm_str(props["DisplaySpotID"], where + ".DisplaySpotID")
        if spot_id not in spot_ids:
            fail(f"{where}.DisplaySpotID: unresolved spot {spot_id!r}")
        unlock = norm_asset_list(
            props.get("UnlockDrinksOnFirstGrant"), where + ".UnlockDrinksOnFirstGrant"
        )
        if unlock:
            for d in unlock:
                if d not in drinks:
                    fail(f"{where}.UnlockDrinksOnFirstGrant: unresolved drink {d}")
        grant = norm_asset(props.get("GrantOnFamDefeatedBy"), where + ".GrantOnFamDefeatedBy")
        if grant is not None and grant not in skills:
            fail(f"{where}.GrantOnFamDefeatedBy: unresolved skill item {grant}")
        key_items.append(
            {
                "id": a["name"],
                "asset": a["asset"],
                "className": a["className"],
                "keyItemId": norm_str(props["KeyItemID"], where + ".KeyItemID"),
                "nameText": norm_text(props["KeyItemName"], where + ".KeyItemName",
                                      nullable=False),
                "descriptionText": norm_text(props["Description"], where + ".Description",
                                             nullable=False),
                "icon": norm_asset(props.get("Icon"), where + ".Icon"),
                "displaySpotId": spot_id,
                "unlockDrinksOnFirstGrant": unlock or [],
                "grantOnFamDefeatedBy": grant,
            }
        )
    key_items.sort(key=lambda r: (r["keyItemId"] or "", r["id"]))

    search_scripts = []
    for asset in inp.files["event_scripts/search.json"]["assets"]:
        summary = summarize_script(asset, "search", f"event_scripts/search.json[{asset['name']}]")
        search_scripts.append(
            {
                "asset": summary["asset"],
                "name": summary["name"],
                "className": summary["className"],
                "commandCount": summary["commandCount"],
                "objectCount": summary["objectCount"],
                "textRefCount": len(summary["textRefs"]),
                "assetRefCount": len(summary["assetRefs"]),
                "warningCount": summary["warningCount"],
            }
        )
    search_scripts.sort(key=lambda r: r["asset"])

    data = {
        "searchParams": {
            "maxSearchAvailableCount": rule["maxSearchAvailableCount"],
            "searchAvailableCountDenominator": rule["searchAvailableCountDenominator"],
        },
        "interactPoints": interact_points,
        "keyItems": key_items,
        "searchScripts": search_scripts,
    }
    counts = {
        "interactPoints": len(interact_points),
        "enabledInteractPoints": sum(1 for r in interact_points if r["enabled"]),
        "disabledInteractPoints": sum(1 for r in interact_points if not r["enabled"]),
        "keyItems": len(key_items),
        "searchScripts": len(search_scripts),
        "searchScriptCommands": sum(r["commandCount"] for r in search_scripts),
        "searchScriptObjects": sum(r["objectCount"] for r in search_scripts),
        "searchScriptWarnings": sum(r["warningCount"] for r in search_scripts),
    }
    return data, counts


# ---------------------------------------------------------------------------
# Scoring / difficulty / player level progression
# ---------------------------------------------------------------------------

PLAYER_LEVEL_ROW_KEYS = (
    "XPToThisLevel",
    "XPToThisLevelHard",
    "AlcoholMax",
    "TrickCount",
    "HandLimit",
    "LP",
    "SoulCapacity",
    "SoulVariety",
)
PLAYER_LEVEL_FIELD_NAMES = {
    "XPToThisLevel": "xpToThisLevel",
    "XPToThisLevelHard": "xpToThisLevelHard",
    "AlcoholMax": "alcoholMax",
    "TrickCount": "trickCount",
    "HandLimit": "handLimit",
    "LP": "lp",
    "SoulCapacity": "soulCapacity",
    "SoulVariety": "soulVariety",
}


def build_scoring(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    rule = normalize_main_rule(_main_rule_props(inp), "main_game_rule.properties")
    raw = inp.files["data/tables/DT_PlayerLevelStatus.json"]
    where = "data/tables/DT_PlayerLevelStatus.json"
    check_keys(
        raw,
        ("asset", "className", "name", "exportIndex", "rowStruct", "rowCount", "rows"),
        where,
        ("asset", "className", "name", "rowStruct", "rowCount", "rows"),
    )
    if raw["className"] != "DataTable":
        fail(f"{where}: unexpected className {raw['className']!r}")
    if raw["asset"] != rule["playerLevelDataTable"]:
        fail("scoring: PlayerLevelDataTable does not match extracted table asset")
    raw_rows = raw["rows"]
    if not isinstance(raw_rows, dict):
        fail(f"{where}.rows: expected object keyed by level")
    if raw["rowCount"] != len(raw_rows):
        fail(f"{where}: rowCount {raw['rowCount']} != {len(raw_rows)} rows")
    rows = []
    seen_levels: set[int] = set()
    for key, row in raw_rows.items():
        if not isinstance(key, str) or not key.isdigit() or (len(key) > 1 and key.startswith("0")):
            fail(f"{where}.rows: non-canonical level key {key!r}")
        level = int(key)
        if level in seen_levels:
            fail(f"{where}.rows: duplicate level {level}")
        seen_levels.add(level)
        rw = f"{where}.rows[{key}]"
        check_keys(row, PLAYER_LEVEL_ROW_KEYS, rw, PLAYER_LEVEL_ROW_KEYS)
        norm_row = {"level": level}
        for src_key in PLAYER_LEVEL_ROW_KEYS:
            camel = PLAYER_LEVEL_FIELD_NAMES[src_key]
            norm_row[camel] = norm_int(row[src_key], f"{rw}.{src_key}")
            if norm_row[camel] is None or norm_row[camel] < 0:
                fail(f"{rw}.{src_key}: expected non-negative integer")
        rows.append(norm_row)
    rows.sort(key=lambda r: r["level"])
    levels = [r["level"] for r in rows]
    if levels != list(range(1, len(rows) + 1)):
        fail(f"{where}: player levels are not contiguous from 1: {levels}")
    if len(rows) != 20:
        fail(f"{where}: expected 20 player levels, got {len(rows)}")

    table = {
        "id": raw["name"],
        "asset": raw["asset"],
        "className": raw["className"],
        "exportIndex": raw.get("exportIndex", 0),
        "rowStruct": raw["rowStruct"],
        "rowCount": raw["rowCount"],
        "rows": rows,
    }

    chars = normalize_characters(inp)
    by_kind = {c["kind"]: c for c in chars}
    if set(by_kind) != {"fam", "player"}:
        fail(f"scoring: expected one fam and one player character, got {sorted(by_kind)}")
    total_normal = sum(r["xpToThisLevel"] for r in rows)
    total_hard = sum(r["xpToThisLevelHard"] for r in rows)
    data = {
        "playerLevelTable": table,
        "difficulty": {
            "minLevel": rows[0]["level"],
            "maxLevel": rows[-1]["level"],
            "levelCount": len(rows),
            "totalXpToLevelNormal": total_normal,
            "totalXpToLevelHard": total_hard,
            "maxXpToLevelNormal": max(r["xpToThisLevel"] for r in rows),
            "maxXpToLevelHard": max(r["xpToThisLevelHard"] for r in rows),
        },
        "characters": {"player": by_kind["player"], "fam": by_kind["fam"]},
        "ruleBindings": {
            "initialAlcoholMax": rule["initialAlcoholMax"],
            "playerLevelDataTable": rule["playerLevelDataTable"],
        },
    }
    counts = {
        "playerLevelRows": len(rows),
        "minLevel": rows[0]["level"],
        "maxLevel": rows[-1]["level"],
        "totalXpToLevelNormal": total_normal,
        "totalXpToLevelHard": total_hard,
        "characters": len(chars),
    }
    return data, counts

