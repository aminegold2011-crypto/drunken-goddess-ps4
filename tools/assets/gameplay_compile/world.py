"""Gameplay world datasets: game levels, souls, level looks, Nega pulse,
tips, and the Chobi asset table.
"""

from __future__ import annotations

from typing import Any

from .common import (
    Inputs,
    check_keys,
    fail,
    norm_asset,
    norm_asset_list,
    norm_bool,
    norm_int,
    norm_number,
    norm_str,
    norm_text,
    sorted_counter,
)

LEVEL_PROP_KEYS = (
    "Rounds",
    "AdvanceCondition",
    "BattleBGMByAlcohol",
    "SearchBGM",
    "FamSkillItems",
    "LevelIndex",
    "RerollCostBase",
    "FamSkillCombos",
    "FamSkillComboBaseChance",
    "LevelLook",
    "KeyItemsLostOnLevelStart",
    "KeyItemsReturnedOnWin",
    "SearchFamTexture",
)

SOUL_PROP_KEYS = (
    "SoulID",
    "SoulName",
    "DescriptionMain",
    "DescriptionSub",
    "AcceptDescription",
    "ChoiceAcceptText",
    "ChoiceRejectText",
    "IconFlipbook",
    "MenuIconFlipbook",
    "Category",
    "AppearOn",
    "DrawSeriesID",
    "DrawWeight",
    "RequiredCoin",
    "bGuaranteedWhenAvailable",
    "FixedSpotCandidates",
    "AcquireScript",
    "AcquireEffect",
    "PassiveEffect",
    "NextRoundEffect",
    "AppearCondition",
)


def _obj(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        fail(f"{where}: expected object, got {type(value).__name__}")
    return value


def _require_int(value: Any, where: str) -> int:
    out = norm_int(value, where)
    if out is None:
        fail(f"{where}: missing integer")
    return out


def _require_number(value: Any, where: str) -> float | int:
    out = norm_number(value, where)
    if out is None:
        fail(f"{where}: missing number")
    return out


def _require_asset(value: Any, where: str) -> str:
    out = norm_asset(value, where, nullable=False)
    assert out is not None
    return out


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


def _str_list(value: Any, where: str, nullable: bool = True) -> list[str] | None:
    if value is None:
        if nullable:
            return None
        fail(f"{where}: expected list, got null")
    if not isinstance(value, list):
        fail(f"{where}: expected list, got {type(value).__name__}")
    out = []
    for i, item in enumerate(value):
        if not isinstance(item, str) or not item:
            fail(f"{where}[{i}]: expected non-empty string")
        out.append(item)
    return out


def _vec2(value: Any, where: str, kind: type = int) -> dict[str, Any]:
    obj = _obj(value, where)
    check_keys(obj, ("X", "Y"), where, ("X", "Y"))
    out = {}
    for key in ("X", "Y"):
        v = obj[key]
        if kind is int:
            if isinstance(v, bool) or not isinstance(v, int):
                fail(f"{where}.{key}: expected integer")
            out[key.lower()] = v
        else:
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                fail(f"{where}.{key}: expected number")
            out[key.lower()] = v
    return out


def _script_assets(inp: Inputs) -> set[str]:
    out: set[str] = set()
    for rel in sorted(inp.files):
        if rel.startswith("event_scripts/") and rel.endswith(".json"):
            for a in inp.files[rel]["assets"]:
                out.add(a["asset"])
    return out


# ---------------------------------------------------------------------------
# Game levels
# ---------------------------------------------------------------------------


def _normalize_advance_condition(
    value: Any, where: str, key_items: set[str]
) -> dict[str, Any]:
    obj = _obj(value, where)
    check_keys(
        obj,
        ("bEnabled", "RequiredKeyItems", "RequiredLevelWinCount", "bRequireScriptApproval"),
        where,
        ("bEnabled",),
    )
    enabled = norm_bool(obj["bEnabled"], where + ".bEnabled")
    if enabled is None:
        fail(f"{where}.bEnabled: expected boolean")
    required = norm_asset_list(
        obj.get("RequiredKeyItems"), where + ".RequiredKeyItems"
    ) or []
    for asset in required:
        if asset not in key_items:
            fail(f"{where}.RequiredKeyItems: unresolved key item {asset}")
    win_count = norm_int(
        obj.get("RequiredLevelWinCount"), where + ".RequiredLevelWinCount"
    )
    require_script = norm_bool(
        obj.get("bRequireScriptApproval"), where + ".bRequireScriptApproval", False
    )
    return {
        "enabled": enabled,
        "requiredKeyItems": required,
        "requiredLevelWinCount": win_count,
        "requireScriptApproval": require_script,
    }


def _normalize_fam_weight_entry(
    value: Any, where: str, fam_skills: set[str]
) -> dict[str, Any]:
    obj = _obj(value, where)
    check_keys(
        obj,
        ("SkillItem", "Weight", "WeightScaling", "ChangeCost"),
        where,
        ("SkillItem", "Weight", "WeightScaling", "ChangeCost"),
    )
    skill = _require_asset(obj["SkillItem"], where + ".SkillItem")
    if skill not in fam_skills:
        fail(f"{where}.SkillItem: unresolved Fam skill {skill}")
    return {
        "skillItem": skill,
        "weight": _require_number(obj["Weight"], where + ".Weight"),
        "weightScaling": norm_str(obj["WeightScaling"], where + ".WeightScaling"),
        "changeCost": _require_int(obj["ChangeCost"], where + ".ChangeCost"),
    }


def _normalize_fam_combo(
    value: Any, where: str, fam_skills: set[str]
) -> dict[str, Any]:
    obj = _obj(value, where)
    check_keys(
        obj,
        (
            "SkillItem",
            "PartnerSkillItem",
            "Weight",
            "WeightScaling",
            "ChangeCost",
            "bRandomPair",
        ),
        where,
        (
            "SkillItem",
            "PartnerSkillItem",
            "Weight",
            "WeightScaling",
            "ChangeCost",
            "bRandomPair",
        ),
    )
    random_pair = norm_bool(obj["bRandomPair"], where + ".bRandomPair")
    if random_pair is None:
        fail(f"{where}.bRandomPair: expected boolean")
    skill = norm_asset(obj["SkillItem"], where + ".SkillItem")
    partner = norm_asset(obj["PartnerSkillItem"], where + ".PartnerSkillItem")
    if not random_pair:
        if skill is None or partner is None:
            fail(f"{where}: non-random combo requires both SkillItem and PartnerSkillItem")
    for label, asset in (("SkillItem", skill), ("PartnerSkillItem", partner)):
        if asset is not None and asset not in fam_skills:
            fail(f"{where}.{label}: unresolved Fam skill {asset}")
    return {
        "randomPair": random_pair,
        "skillItem": skill,
        "partnerSkillItem": partner,
        "weight": _require_number(obj["Weight"], where + ".Weight"),
        "weightScaling": norm_str(obj["WeightScaling"], where + ".WeightScaling"),
        "changeCost": _require_int(obj["ChangeCost"], where + ".ChangeCost"),
    }


def build_levels(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    from .domain import _main_rule_props, normalize_main_rule

    rule = normalize_main_rule(_main_rule_props(inp), "main_game_rule.properties")
    fam_skills = {a["asset"] for a in inp.assets("data/fam_skills.json")}
    key_items = {a["asset"] for a in inp.assets("data/key_items.json")}
    looks = {a["asset"] for a in inp.assets("data/level_looks.json")}
    cue_assets = {
        a["asset"] for a in inp.assets("audio/cues.json")
    } | {
        a["asset"] for a in inp.assets("audio/sound_cues.json")
    }
    rule_order = rule["gameLevelDatas"]

    raw_assets = inp.assets("data/game_levels.json")
    raw_by_asset = {a["asset"]: a for a in raw_assets}
    if len(raw_by_asset) != len(raw_assets):
        fail("game_levels: duplicate asset paths")
    if set(raw_by_asset) != set(rule_order):
        fail(
            "game_levels: extracted levels do not match main rule GameLevelDatas: "
            f"missing={sorted(set(rule_order) - set(raw_by_asset))} "
            f"extra={sorted(set(raw_by_asset) - set(rule_order))}"
        )

    levels = []
    for order, asset_path in enumerate(rule_order, start=1):
        a = raw_by_asset[asset_path]
        where = f"game_levels[{a['name']}]"
        check_keys(
            a,
            ("asset", "className", "exportIndex", "name", "properties"),
            where,
            ("asset", "className", "name", "properties"),
        )
        props = _obj(a["properties"], where + ".properties")
        check_keys(
            props,
            LEVEL_PROP_KEYS,
            where + ".properties",
            ("Rounds", "AdvanceCondition", "BattleBGMByAlcohol", "SearchBGM", "FamSkillItems"),
        )

        rounds = []
        raw_rounds = props["Rounds"]
        if not isinstance(raw_rounds, list) or not raw_rounds:
            fail(f"{where}.properties.Rounds: expected non-empty list")
        for i, r in enumerate(raw_rounds):
            rp = f"{where}.properties.Rounds[{i}]"
            ro = _obj(r, rp)
            check_keys(
                ro,
                ("InternalLevel", "FamTableLevel", "FamAlcoholMax", "RerollCostBaseOverride"),
                rp,
                ("InternalLevel", "FamTableLevel", "FamAlcoholMax", "RerollCostBaseOverride"),
            )
            rounds.append(
                {
                    "internalLevel": _require_int(ro["InternalLevel"], rp + ".InternalLevel"),
                    "famTableLevel": _require_int(ro["FamTableLevel"], rp + ".FamTableLevel"),
                    "famAlcoholMax": _require_int(ro["FamAlcoholMax"], rp + ".FamAlcoholMax"),
                    "rerollCostBaseOverride": _require_int(
                        ro["RerollCostBaseOverride"], rp + ".RerollCostBaseOverride"
                    ),
                }
            )

        raw_bgm = props["BattleBGMByAlcohol"]
        if not isinstance(raw_bgm, list) or not raw_bgm:
            fail(f"{where}.properties.BattleBGMByAlcohol: expected non-empty list")
        bgm = []
        for i, b in enumerate(raw_bgm):
            bp = f"{where}.properties.BattleBGMByAlcohol[{i}]"
            bo = _obj(b, bp)
            check_keys(bo, ("MinAlcohol", "Sound"), bp, ("MinAlcohol", "Sound"))
            sound = _require_asset(bo["Sound"], bp + ".Sound")
            if sound not in cue_assets:
                fail(f"{bp}.Sound: unresolved audio asset {sound}")
            bgm.append(
                {"minAlcohol": _require_int(bo["MinAlcohol"], bp + ".MinAlcohol"), "sound": sound}
            )

        search_bgm = _require_asset(props["SearchBGM"], where + ".properties.SearchBGM")
        if search_bgm not in cue_assets:
            fail(f"{where}.properties.SearchBGM: unresolved audio asset {search_bgm}")

        raw_items = props["FamSkillItems"]
        if not isinstance(raw_items, list):
            fail(f"{where}.properties.FamSkillItems: expected list")
        skill_items = [
            _normalize_fam_weight_entry(
                item, f"{where}.properties.FamSkillItems[{i}]", fam_skills
            )
            for i, item in enumerate(raw_items)
        ]

        combos = None
        if "FamSkillCombos" in props:
            raw_combos = props["FamSkillCombos"]
            if not isinstance(raw_combos, list):
                fail(f"{where}.properties.FamSkillCombos: expected list")
            combos = [
                _normalize_fam_combo(
                    item, f"{where}.properties.FamSkillCombos[{i}]", fam_skills
                )
                for i, item in enumerate(raw_combos)
            ]

        combo_chance = norm_number(
            props.get("FamSkillComboBaseChance"),
            where + ".properties.FamSkillComboBaseChance",
        )

        level_look = norm_asset(props.get("LevelLook"), where + ".properties.LevelLook")
        if level_look is not None and level_look not in looks:
            fail(f"{where}.properties.LevelLook: unresolved level look {level_look}")

        search_texture = norm_asset(
            props.get("SearchFamTexture"), where + ".properties.SearchFamTexture"
        )

        lost = norm_asset_list(
            props.get("KeyItemsLostOnLevelStart"),
            where + ".properties.KeyItemsLostOnLevelStart",
        ) or []
        for item in lost:
            if item not in key_items:
                fail(f"{where}.properties.KeyItemsLostOnLevelStart: unresolved key item {item}")

        returned = []
        raw_returned = props.get("KeyItemsReturnedOnWin")
        if raw_returned is not None:
            if not isinstance(raw_returned, list):
                fail(f"{where}.properties.KeyItemsReturnedOnWin: expected list")
            for i, entry in enumerate(raw_returned):
                rp = f"{where}.properties.KeyItemsReturnedOnWin[{i}]"
                eo = _obj(entry, rp)
                check_keys(eo, ("LevelWinCount", "KeyItems"), rp, ("LevelWinCount", "KeyItems"))
                items = norm_asset_list(eo["KeyItems"], rp + ".KeyItems", nullable=False) or []
                for item in items:
                    if item not in key_items:
                        fail(f"{rp}.KeyItems: unresolved key item {item}")
                returned.append(
                    {
                        "levelWinCount": _require_int(eo["LevelWinCount"], rp + ".LevelWinCount"),
                        "keyItems": items,
                    }
                )

        advance = _normalize_advance_condition(
            props["AdvanceCondition"], where + ".properties.AdvanceCondition", key_items
        )
        if "LevelIndex" in props:
            level_index = _require_int(props["LevelIndex"], where + ".properties.LevelIndex")
        else:
            level_index = None
        reroll_cost = norm_int(
            props.get("RerollCostBase"), where + ".properties.RerollCostBase"
        )

        levels.append(
            {
                "id": a["name"],
                "asset": a["asset"],
                "className": a["className"],
                "exportIndex": a.get("exportIndex", 0),
                "order": order,
                "levelIndex": level_index,
                "levelLook": level_look,
                "searchFamTexture": search_texture,
                "rerollCostBase": reroll_cost,
                "famSkillComboBaseChance": combo_chance,
                "advanceCondition": advance,
                "rounds": rounds,
                "battleBgmByAlcohol": bgm,
                "searchBgm": search_bgm,
                "famSkillItems": skill_items,
                "famSkillCombos": combos,
                "keyItemsLostOnLevelStart": lost,
                "keyItemsReturnedOnWin": returned,
            }
        )

    data = {"levelOrder": list(rule_order), "levels": levels}
    counts = {
        "levels": len(levels),
        "rounds": sum(len(l["rounds"]) for l in levels),
        "battleBgmEntries": sum(len(l["battleBgmByAlcohol"]) for l in levels),
        "famSkillItems": sum(len(l["famSkillItems"]) for l in levels),
        "famSkillCombos": sum(len(l["famSkillCombos"] or []) for l in levels),
        "levelsWithLevelLook": sum(1 for l in levels if l["levelLook"] is not None),
        "levelsWithSearchFamTexture": sum(
            1 for l in levels if l["searchFamTexture"] is not None
        ),
        "levelsWithReturnConditions": sum(
            1 for l in levels if l["keyItemsReturnedOnWin"]
        ),
    }
    return data, counts


# ---------------------------------------------------------------------------
# Souls
# ---------------------------------------------------------------------------


def _normalize_acquire_effect(
    value: Any,
    where: str,
    drinks: set[str],
    skills: set[str],
    key_items: set[str],
) -> dict[str, Any] | None:
    if value is None:
        return None
    obj = _obj(value, where)
    keys = set(obj)
    if keys == {"GrantKeyItems"}:
        items = norm_asset_list(obj["GrantKeyItems"], where + ".GrantKeyItems", nullable=False) or []
        for item in items:
            if item not in key_items:
                fail(f"{where}.GrantKeyItems: unresolved key item {item}")
        return {"kind": "grantKeyItems", "keyItems": items}
    if keys == {"RankUpSkillItems", "RankUpTo"}:
        items = norm_asset_list(
            obj["RankUpSkillItems"], where + ".RankUpSkillItems", nullable=False
        ) or []
        for item in items:
            if item not in skills:
                fail(f"{where}.RankUpSkillItems: unresolved skill item {item}")
        return {
            "kind": "rankUpSkillItems",
            "skillItems": items,
            "rankUpTo": _require_int(obj["RankUpTo"], where + ".RankUpTo"),
        }
    if keys == {"UnlockDrinks"}:
        drinks_list = norm_asset_list(obj["UnlockDrinks"], where + ".UnlockDrinks", nullable=False) or []
        for item in drinks_list:
            if item not in drinks:
                fail(f"{where}.UnlockDrinks: unresolved drink {item}")
        return {"kind": "unlockDrinks", "drinks": drinks_list}
    fail(f"{where}: unsupported AcquireEffect shape {sorted(keys)}")
    raise AssertionError("unreachable")


def _normalize_passive_effect(value: Any, where: str) -> dict[str, Any] | None:
    if value is None:
        return None
    obj = _obj(value, where)
    check_keys(
        obj,
        ("AlcoholMaxBonus", "HandLimitBonus", "FreeChangeCountBonus"),
        where,
    )
    if not obj:
        fail(f"{where}: empty PassiveEffect is ambiguous")
    return {
        "alcoholMaxBonus": _require_int(obj.get("AlcoholMaxBonus", 0), where + ".AlcoholMaxBonus"),
        "handLimitBonus": _require_int(obj.get("HandLimitBonus", 0), where + ".HandLimitBonus"),
        "freeChangeCountBonus": _require_int(
            obj.get("FreeChangeCountBonus", 0), where + ".FreeChangeCountBonus"
        ),
    }


def _normalize_next_round_effect(
    value: Any,
    where: str,
    drinks: set[str],
    skills: set[str],
) -> dict[str, Any] | None:
    if value is None:
        return None
    obj = _obj(value, where)
    keys = set(obj)
    if keys == {"RequiredAlcoholOffset", "DrawSkillItemCount", "DrawSkillItemCandidates"}:
        raw = obj["DrawSkillItemCandidates"]
        if not isinstance(raw, list):
            fail(f"{where}.DrawSkillItemCandidates: expected list")
        candidates = []
        for i, cand in enumerate(raw):
            cp = f"{where}.DrawSkillItemCandidates[{i}]"
            co = _obj(cand, cp)
            check_keys(co, ("SkillItem", "Weight"), cp, ("SkillItem", "Weight"))
            skill = _require_asset(co["SkillItem"], cp + ".SkillItem")
            if skill not in skills:
                fail(f"{cp}.SkillItem: unresolved skill item {skill}")
            candidates.append(
                {"skillItem": skill, "weight": _require_int(co["Weight"], cp + ".Weight")}
            )
        return {
            "kind": "drawSkillItems",
            "requiredAlcoholOffset": _require_int(
                obj["RequiredAlcoholOffset"], where + ".RequiredAlcoholOffset"
            ),
            "drawSkillItemCount": _require_int(
                obj["DrawSkillItemCount"], where + ".DrawSkillItemCount"
            ),
            "candidates": candidates,
        }
    if keys == {"AlcoholMaxBonus"}:
        return {
            "kind": "alcoholMaxBonus",
            "alcoholMaxBonus": _require_int(obj["AlcoholMaxBonus"], where + ".AlcoholMaxBonus"),
        }
    if keys == {"SpecialDrinkRateBoosts"}:
        raw = obj["SpecialDrinkRateBoosts"]
        if not isinstance(raw, list):
            fail(f"{where}.SpecialDrinkRateBoosts: expected list")
        boosts = []
        for i, boost in enumerate(raw):
            bp = f"{where}.SpecialDrinkRateBoosts[{i}]"
            bo = _obj(boost, bp)
            check_keys(bo, ("Drink", "RateMultiplier"), bp, ("Drink", "RateMultiplier"))
            drink = _require_asset(bo["Drink"], bp + ".Drink")
            if drink not in drinks:
                fail(f"{bp}.Drink: unresolved drink {drink}")
            boosts.append(
                {
                    "drink": drink,
                    "rateMultiplier": _require_number(
                        bo["RateMultiplier"], bp + ".RateMultiplier"
                    ),
                }
            )
        return {"kind": "specialDrinkRateBoosts", "boosts": boosts}
    if keys == {"CoinGainedMultiplier"}:
        return {
            "kind": "coinGainedMultiplier",
            "coinGainedMultiplier": _require_number(
                obj["CoinGainedMultiplier"], where + ".CoinGainedMultiplier"
            ),
        }
    if keys == {"FreeChangeCountBonus"}:
        return {
            "kind": "freeChangeCountBonus",
            "freeChangeCountBonus": _require_int(
                obj["FreeChangeCountBonus"], where + ".FreeChangeCountBonus"
            ),
        }
    fail(f"{where}: unsupported NextRoundEffect shape {sorted(keys)}")
    raise AssertionError("unreachable")


def _normalize_appear_condition(value: Any, where: str) -> dict[str, Any] | None:
    if value is None:
        return None
    obj = _obj(value, where)
    check_keys(
        obj,
        (
            "RequiredSoulIDs",
            "RequiredTipID",
            "AllowedGameLevels",
            "MinGameLevel",
            "RequiredLevelWinCount",
            "RequiredUnlockedSpecialDrinkCount",
        ),
        where,
    )
    required_souls = _str_list(obj.get("RequiredSoulIDs"), where + ".RequiredSoulIDs") or []
    allowed_levels = _int_list(obj.get("AllowedGameLevels"), where + ".AllowedGameLevels")
    return {
        "requiredSoulIds": required_souls,
        "requiredTipId": norm_str(obj.get("RequiredTipID"), where + ".RequiredTipID"),
        "allowedGameLevels": allowed_levels,
        "minGameLevel": norm_int(obj.get("MinGameLevel"), where + ".MinGameLevel"),
        "requiredLevelWinCount": norm_int(
            obj.get("RequiredLevelWinCount"), where + ".RequiredLevelWinCount"
        ),
        "requiredUnlockedSpecialDrinkCount": norm_int(
            obj.get("RequiredUnlockedSpecialDrinkCount"),
            where + ".RequiredUnlockedSpecialDrinkCount",
        ),
    }


def build_souls(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    raw = inp.assets("data/souls.json")
    drinks = {a["asset"] for a in inp.assets("data/drinks.json")}
    skills = {a["asset"] for a in inp.assets("data/skill_items.json")}
    key_items = {a["asset"] for a in inp.assets("data/key_items.json")}
    scripts = _script_assets(inp)

    soul_ids: list[str] = []
    for a in raw:
        props = _obj(a["properties"], f"souls[{a['name']}].properties")
        sid = norm_str(props.get("SoulID"), f"souls[{a['name']}].SoulID")
        if not sid:
            fail(f"souls[{a['name']}]: missing SoulID")
        soul_ids.append(sid)
    if len(set(soul_ids)) != len(soul_ids):
        fail("souls: duplicate SoulID")
    soul_id_set = set(soul_ids)

    out = []
    for a in raw:
        where = f"souls[{a['name']}]"
        check_keys(
            a,
            ("asset", "className", "exportIndex", "name", "properties"),
            where,
            ("asset", "className", "name", "properties"),
        )
        props = _obj(a["properties"], where + ".properties")
        check_keys(props, SOUL_PROP_KEYS, where + ".properties", ("SoulID", "SoulName"))
        soul_id = norm_str(props["SoulID"], where + ".SoulID")
        if not soul_id:
            fail(f"{where}.SoulID: expected non-empty string")

        acquire_script = norm_asset(
            props.get("AcquireScript"), where + ".properties.AcquireScript"
        )
        if acquire_script is not None and acquire_script not in scripts:
            fail(f"{where}.AcquireScript: unresolved script {acquire_script}")

        appear = _normalize_appear_condition(
            props.get("AppearCondition"), where + ".properties.AppearCondition"
        )
        if appear is not None:
            for ref_sid in appear["requiredSoulIds"]:
                if ref_sid not in soul_id_set:
                    fail(f"{where}.AppearCondition.RequiredSoulIDs: unknown SoulID {ref_sid}")

        fixed_spots = _str_list(
            props.get("FixedSpotCandidates"), where + ".properties.FixedSpotCandidates"
        ) or []

        out.append(
            {
                "id": a["name"],
                "asset": a["asset"],
                "className": a["className"],
                "exportIndex": a.get("exportIndex", 0),
                "soulId": soul_id,
                "soulName": norm_text(props["SoulName"], where + ".properties.SoulName", nullable=False),
                "descriptionMain": norm_text(
                    props.get("DescriptionMain"), where + ".properties.DescriptionMain"
                ),
                "descriptionSub": norm_text(
                    props.get("DescriptionSub"), where + ".properties.DescriptionSub"
                ),
                "acceptDescription": norm_text(
                    props.get("AcceptDescription"), where + ".properties.AcceptDescription"
                ),
                "choiceAcceptText": norm_text(
                    props.get("ChoiceAcceptText"), where + ".properties.ChoiceAcceptText"
                ),
                "choiceRejectText": norm_text(
                    props.get("ChoiceRejectText"), where + ".properties.ChoiceRejectText"
                ),
                "iconFlipbook": _require_asset(
                    props.get("IconFlipbook"), where + ".properties.IconFlipbook"
                ),
                "menuIconFlipbook": _require_asset(
                    props.get("MenuIconFlipbook"), where + ".properties.MenuIconFlipbook"
                ),
                "category": norm_str(props.get("Category"), where + ".properties.Category"),
                "appearOn": norm_str(props.get("AppearOn"), where + ".properties.AppearOn"),
                "drawSeriesId": norm_str(
                    props.get("DrawSeriesID"), where + ".properties.DrawSeriesID"
                ),
                "drawWeight": norm_int(
                    props.get("DrawWeight"), where + ".properties.DrawWeight"
                ),
                "requiredCoin": norm_int(
                    props.get("RequiredCoin"), where + ".properties.RequiredCoin"
                ),
                "guaranteedWhenAvailable": norm_bool(
                    props.get("bGuaranteedWhenAvailable"),
                    where + ".properties.bGuaranteedWhenAvailable",
                    False,
                ),
                "fixedSpotCandidates": fixed_spots,
                "acquireScript": acquire_script,
                "acquireEffect": _normalize_acquire_effect(
                    props.get("AcquireEffect"),
                    where + ".properties.AcquireEffect",
                    drinks,
                    skills,
                    key_items,
                ),
                "passiveEffect": _normalize_passive_effect(
                    props.get("PassiveEffect"), where + ".properties.PassiveEffect"
                ),
                "nextRoundEffect": _normalize_next_round_effect(
                    props.get("NextRoundEffect"),
                    where + ".properties.NextRoundEffect",
                    drinks,
                    skills,
                ),
                "appearCondition": appear,
            }
        )

    out.sort(key=lambda r: (r["soulId"], r["id"]))
    categories = {}
    for rec in out:
        if rec["category"] is not None:
            categories[rec["category"]] = categories.get(rec["category"], 0) + 1
    kinds = {}
    for rec in out:
        for field in ("acquireEffect", "passiveEffect", "nextRoundEffect"):
            eff = rec[field]
            if eff is not None:
                kind = eff["kind"] if field != "passiveEffect" else "passive"
                kinds[kind] = kinds.get(kind, 0) + 1

    data = {
        "souls": out,
        "categoryHistogram": sorted_counter(categories),
        "effectKindHistogram": sorted_counter(kinds),
    }
    counts = {
        "souls": len(out),
        "withAcquireEffect": sum(1 for r in out if r["acquireEffect"] is not None),
        "withPassiveEffect": sum(1 for r in out if r["passiveEffect"] is not None),
        "withNextRoundEffect": sum(1 for r in out if r["nextRoundEffect"] is not None),
        "withAppearCondition": sum(1 for r in out if r["appearCondition"] is not None),
        "withFixedSpotCandidates": sum(1 for r in out if r["fixedSpotCandidates"]),
        "withAppearOn": sum(1 for r in out if r["appearOn"] is not None),
        "withAcquireScript": sum(1 for r in out if r["acquireScript"] is not None),
        "withChoiceTexts": sum(
            1 for r in out if r["choiceAcceptText"] is not None or r["choiceRejectText"] is not None
        ),
        "guaranteedWhenAvailable": sum(1 for r in out if r["guaranteedWhenAvailable"]),
    }
    return data, counts


# ---------------------------------------------------------------------------
# Level looks
# ---------------------------------------------------------------------------


def build_level_looks(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    out = []
    for a in inp.assets("data/level_looks.json"):
        where = f"level_looks[{a['name']}]"
        props = _obj(a["properties"], where + ".properties")
        check_keys(
            props,
            (
                "PostProcessMaterial",
                "SearchPostProcessMaterial",
                "SrsTintScale",
                "bOverrideScreenDark",
                "ScreenDarkAdd",
                "bOverrideFamTrickDim",
                "MosaicOffStates",
                "bMosaicOffInStatusCheck",
                "MosaicOffCameraOffset",
            ),
            where + ".properties",
            ("PostProcessMaterial", "SearchPostProcessMaterial"),
        )
        raw_states = props.get("MosaicOffStates")
        states = []
        if raw_states is not None:
            if not isinstance(raw_states, list):
                fail(f"{where}.properties.MosaicOffStates: expected list")
            for i, s in enumerate(raw_states):
                sp = f"{where}.properties.MosaicOffStates[{i}]"
                so = _obj(s, sp)
                check_keys(so, ("asset", "name"), sp, ("asset", "name"))
                asset = so["asset"]
                name = so["name"]
                if not isinstance(asset, str) or not asset:
                    fail(f"{sp}.asset: expected non-empty string")
                if not isinstance(name, str):
                    fail(f"{sp}.name: expected string")
                states.append({"asset": asset, "name": name})
        out.append(
            {
                "id": a["name"],
                "asset": a["asset"],
                "className": a["className"],
                "exportIndex": a.get("exportIndex", 0),
                "postProcessMaterial": _require_asset(
                    props["PostProcessMaterial"], where + ".properties.PostProcessMaterial"
                ),
                "searchPostProcessMaterial": _require_asset(
                    props["SearchPostProcessMaterial"],
                    where + ".properties.SearchPostProcessMaterial",
                ),
                "srsTintScale": norm_number(
                    props.get("SrsTintScale"), where + ".properties.SrsTintScale"
                ),
                "overrideScreenDark": norm_bool(
                    props.get("bOverrideScreenDark"),
                    where + ".properties.bOverrideScreenDark",
                    False,
                ),
                "screenDarkAdd": norm_number(
                    props.get("ScreenDarkAdd"), where + ".properties.ScreenDarkAdd"
                ),
                "overrideFamTrickDim": norm_bool(
                    props.get("bOverrideFamTrickDim"),
                    where + ".properties.bOverrideFamTrickDim",
                    False,
                ),
                "mosaicOffStates": states,
                "mosaicOffInStatusCheck": norm_bool(
                    props.get("bMosaicOffInStatusCheck"),
                    where + ".properties.bMosaicOffInStatusCheck",
                    False,
                ),
                "mosaicOffCameraOffset": norm_number(
                    props.get("MosaicOffCameraOffset"),
                    where + ".properties.MosaicOffCameraOffset",
                ),
            }
        )
    out.sort(key=lambda r: r["asset"])
    counts = {
        "levelLooks": len(out),
        "withSrsTintScale": sum(1 for r in out if r["srsTintScale"] is not None),
        "withScreenDarkOverride": sum(1 for r in out if r["overrideScreenDark"]),
        "withMosaicOffStates": sum(1 for r in out if r["mosaicOffStates"]),
        "mosaicOffStates": sum(len(r["mosaicOffStates"]) for r in out),
    }
    return {"levelLooks": out}, counts


# ---------------------------------------------------------------------------
# Nega pulse
# ---------------------------------------------------------------------------


def build_nega_pulse(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    assets = inp.assets("data/nega_pulse.json")
    if len(assets) != 1:
        fail(f"nega_pulse expected 1 asset, got {len(assets)}")
    a = assets[0]
    where = "nega_pulse"
    props = _obj(a["properties"], where + ".properties")
    check_keys(
        props,
        (
            "MinAlcohol",
            "TriggerAnchor",
            "StartTimeFromPlayerDrink",
            "Material",
            "LightColor",
            "Contrast",
            "Nega",
            "NormalNegaScale",
            "ColorShift",
            "BeatSound",
            "BeatSoundVolume",
        ),
        where + ".properties",
        (
            "MinAlcohol",
            "TriggerAnchor",
            "StartTimeFromPlayerDrink",
            "Material",
            "LightColor",
            "Contrast",
            "Nega",
            "NormalNegaScale",
            "ColorShift",
            "BeatSound",
            "BeatSoundVolume",
        ),
    )
    cues = {
        x["asset"] for x in inp.assets("audio/cues.json")
    } | {
        x["asset"] for x in inp.assets("audio/sound_cues.json")
    }
    color = _obj(props["LightColor"], where + ".LightColor")
    check_keys(color, ("R", "G", "B", "A", "Hex"), where + ".LightColor", ("R", "G", "B", "A", "Hex"))
    nega = _obj(props["Nega"], where + ".Nega")
    check_keys(
        nega,
        ("InTime", "HoldTime", "OutTime", "InEase", "InExponent", "OutEase"),
        where + ".Nega",
        ("InTime", "HoldTime", "OutTime", "InEase", "InExponent", "OutEase"),
    )
    color_shift = _obj(props["ColorShift"], where + ".ColorShift")
    check_keys(color_shift, ("InTime",), where + ".ColorShift", ("InTime",))
    beat = _require_asset(props["BeatSound"], where + ".BeatSound")
    if beat not in cues:
        fail(f"{where}.BeatSound: unresolved audio asset {beat}")

    rec = {
        "id": a["name"],
        "asset": a["asset"],
        "className": a["className"],
        "exportIndex": a.get("exportIndex", 0),
        "minAlcohol": _require_int(props["MinAlcohol"], where + ".MinAlcohol"),
        "triggerAnchor": norm_str(props["TriggerAnchor"], where + ".TriggerAnchor"),
        "startTimeFromPlayerDrink": _require_number(
            props["StartTimeFromPlayerDrink"], where + ".StartTimeFromPlayerDrink"
        ),
        "material": _require_asset(props["Material"], where + ".Material"),
        "lightColor": {
            "r": _require_number(color["R"], where + ".LightColor.R"),
            "g": _require_number(color["G"], where + ".LightColor.G"),
            "b": _require_number(color["B"], where + ".LightColor.B"),
            "a": _require_number(color["A"], where + ".LightColor.A"),
            "hex": norm_str(color["Hex"], where + ".LightColor.Hex"),
        },
        "contrast": _require_number(props["Contrast"], where + ".Contrast"),
        "nega": {
            "inTime": _require_number(nega["InTime"], where + ".Nega.InTime"),
            "holdTime": _require_number(nega["HoldTime"], where + ".Nega.HoldTime"),
            "outTime": _require_number(nega["OutTime"], where + ".Nega.OutTime"),
            "inEase": norm_str(nega["InEase"], where + ".Nega.InEase"),
            "inExponent": _require_number(nega["InExponent"], where + ".Nega.InExponent"),
            "outEase": norm_str(nega["OutEase"], where + ".Nega.OutEase"),
        },
        "normalNegaScale": _require_number(
            props["NormalNegaScale"], where + ".NormalNegaScale"
        ),
        "colorShift": {
            "inTime": _require_number(color_shift["InTime"], where + ".ColorShift.InTime")
        },
        "beatSound": beat,
        "beatSoundVolume": _require_number(
            props["BeatSoundVolume"], where + ".BeatSoundVolume"
        ),
    }
    return {"negaPulse": rec}, {"negaPulseAssets": 1}


# ---------------------------------------------------------------------------
# Tips
# ---------------------------------------------------------------------------


def build_tips(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    assets = inp.assets("data/tips.json")
    if len(assets) != 1:
        fail(f"tips expected 1 asset, got {len(assets)}")
    a = assets[0]
    where = "tips"
    props = _obj(a["properties"], where + ".properties")
    check_keys(props, ("Entries",), where + ".properties", ("Entries",))
    raw_entries = props["Entries"]
    if not isinstance(raw_entries, list):
        fail(f"{where}.properties.Entries: expected list")
    entries = []
    seen: set[str] = set()
    for i, e in enumerate(raw_entries):
        ep = f"{where}.properties.Entries[{i}]"
        eo = _obj(e, ep)
        check_keys(
            eo,
            ("ID", "Title", "TextKey", "TextTable", "Body", "bOverrideListText", "ListText"),
            ep,
            ("ID", "Title", "TextKey", "TextTable", "Body", "bOverrideListText", "ListText"),
        )
        entry_id = norm_str(eo["ID"], ep + ".ID")
        if not entry_id or entry_id in seen:
            fail(f"{ep}.ID: missing or duplicate id {entry_id!r}")
        seen.add(entry_id)
        text_key = norm_str(eo["TextKey"], ep + ".TextKey")
        if not text_key:
            fail(f"{ep}.TextKey: expected non-empty string")
        text_table = norm_str(eo["TextTable"], ep + ".TextTable")
        if text_table is None:
            fail(f"{ep}.TextTable: expected string")
        resolved = text_table != "None" and inp.text_key_exists(text_table, text_key)
        entries.append(
            {
                "id": entry_id,
                "title": norm_text(eo["Title"], ep + ".Title"),
                "textKey": text_key,
                "textTable": text_table,
                "body": norm_text(eo["Body"], ep + ".Body"),
                "overrideListText": norm_bool(
                    eo["bOverrideListText"], ep + ".bOverrideListText", False
                ),
                "listText": norm_text(eo["ListText"], ep + ".ListText"),
                "textResolved": resolved,
            }
        )
    entries.sort(key=lambda r: r["id"])
    unresolved = [
        {"id": e["id"], "textTable": e["textTable"], "textKey": e["textKey"]}
        for e in entries
        if not e["textResolved"]
    ]
    data = {
        "tableId": a["name"],
        "tableAsset": a["asset"],
        "entries": entries,
        "unresolvedTextKeys": unresolved,
    }
    counts = {
        "tipsTables": 1,
        "entries": len(entries),
        "resolvedTextKeys": sum(1 for e in entries if e["textResolved"]),
        "unresolvedTextKeys": len(unresolved),
        "tableNoneEntries": sum(1 for e in entries if e["textTable"] == "None"),
        "paintingMemoEntries": sum(1 for e in entries if e["id"].startswith("PaintingMemo")),
        "overrideListTextEntries": sum(1 for e in entries if e["overrideListText"]),
    }
    return data, counts


# ---------------------------------------------------------------------------
# Chobi asset table
# ---------------------------------------------------------------------------


def build_chobi_assets(inp: Inputs) -> tuple[dict[str, Any], dict[str, Any]]:
    assets = inp.assets("data/chobi_asset_table.json")
    if len(assets) != 1:
        fail(f"chobi_asset_table expected 1 asset, got {len(assets)}")
    a = assets[0]
    where = "chobi_asset_table"
    props = _obj(a["properties"], where + ".properties")
    check_keys(props, ("Assets",), where + ".properties", ("Assets",))
    raw = props["Assets"]
    if not isinstance(raw, list):
        fail(f"{where}.properties.Assets: expected list")
    entries = []
    seen: set[str] = set()
    for i, item in enumerate(raw):
        ip = f"{where}.properties.Assets[{i}]"
        io = _obj(item, ip)
        check_keys(io, ("Key", "Value"), ip, ("Key", "Value"))
        key = norm_str(io["Key"], ip + ".Key")
        if not key or key in seen:
            fail(f"{ip}.Key: missing or duplicate key {key!r}")
        seen.add(key)
        entries.append({"key": key, "asset": _require_asset(io["Value"], ip + ".Value")})
    entries.sort(key=lambda r: r["key"])
    data = {
        "tableId": a["name"],
        "tableAsset": a["asset"],
        "className": a["className"],
        "exportIndex": a.get("exportIndex", 0),
        "entries": entries,
    }
    return data, {"chobiTables": 1, "chobiEntries": len(entries)}
