#!/usr/bin/env python3
"""Generate src/gameplay/bar_rules_data.inc from the extracted gameplay JSON.

Task g01 (bar, drink and skill-item rules) + p15 typed rank-map source fix.
The generated file contains the verified data tables compiled into the rules
module. It is a pure projection of:

  * analysis/gameplay/extracted/data/*.json (e08 typed extraction)
  * analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json
  * analysis/gameplay/extracted/text/DA_LocalizeTextData_FamRule.json
    (used only to flag missing localization keys)
  * analysis/gameplay/bar_rules_blueprints.json (p04 typed DA_SkillItemV2
    rank-map instances and BP_SkillEffect_* CDO defaults for the 9 skills with
    typed maps: DA_SkillItemV2_0001..0009)
  * analysis/gameplay/skill_items.json (b09 raw effect payload candidate
    values, used only for skills outside da_rank_maps and for GiveDeltaAlcohol
    whose typed instances carry no property override; see p04 U05)

Run from anywhere:
  python tools/gameplay/gen_bar_rules_data.py          # rewrite the .inc
  python tools/gameplay/gen_bar_rules_data.py --check  # verify it is current

Exit codes: 0 ok / up to date, 1 stale or invalid input, 2 usage error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "analysis" / "gameplay" / "extracted" / "data"
TEXT = ROOT / "analysis" / "gameplay" / "extracted" / "text"
RAW_SKILL = ROOT / "analysis" / "gameplay" / "skill_items.json"
BLUEPRINTS = ROOT / "analysis" / "gameplay" / "bar_rules_blueprints.json"
OUT = ROOT / "src" / "gameplay" / "bar_rules_data.inc"

EFFECT_CLASSES = {
    "BP_SkillEffect_SelectGlass_CheckGlassAlcohol_C": "CheckGlassAlcohol",
    "BP_SkillEffect_SelectGlassTwice_C": "SelectGlassTwice",
    "BP_SkillEffect_ReduceAlcoholResultRandom_C": "ReduceAlcoholResultRandom",
    "BP_SkillEffect_AddAlcoholToPlayer_C": "AddAlcoholToPlayer",
    "BP_SkillEffect_AddAlcoholMax_C": "AddAlcoholMax",
    "BP_SkillEffect_SelectGlass_MultiplyAlcohol_C": "MultiplyAlcohol",
    "BP_SkillEffect_SelectGlassTwice_Fam_C": "SelectGlassTwiceFam",
    "BP_SkillEffect_RemoveGlass_C": "RemoveGlass",
    "BP_SkillEffect_AddDrawCard_C": "AddDrawCard",
    "BP_SkillEffect_AddDrawCardByAlcoh_C": "AddDrawCardByAlcohol",
    "BP_SkillEffect_SelectGlass_ChangeDrink_CoinFlip_C": "ChangeDrinkCoinFlip",
    "BP_SkillEffect_GiveDeltaAlcohol_C": "GiveDeltaAlcohol",
    "BP_SkillEffect_ClearCards_C": "ClearCards",
    "BP_SkillEffect_ChangeOtherCardRandom_C": "ChangeOtherCardRandom",
    "BP_SkillEffect_OffsetAlcoholResult_C": "OffsetAlcoholResult",
}

CUT_IN = {
    "EBCS_FamTrickCategory::Rule": "CutInCategory::Rule",
    "EBCS_FamTrickCategory::Bottle": "CutInCategory::Bottle",
    "EBCS_FamTrickCategory::Card": "CutInCategory::Card",
}

ALCOHOL_TYPE = {
    "EBCS_DrinkAlcoholType::Weak": "AlcoholType::Weak",
    "EBCS_DrinkAlcoholType::Strong": "AlcoholType::Strong",
}


def load(rel: str | Path):
    p = ROOT / rel if not isinstance(rel, Path) else rel
    return json.loads(p.read_text(encoding="utf-8-sig"))


def sha256(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()


def cpp_str(value) -> str:
    if value is None:
        return '""'
    text = str(value)
    out = []
    for ch in text:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ord(ch) < 32 or ord(ch) > 126:
            # Keep the generated file ASCII-safe.
            out.append("".join(f"\\x{byte:02x}" for byte in ch.encode("utf-8")))
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def cpp_bool(value: bool) -> str:
    return "true" if value else "false"


def asset_id(ref, prefix: str) -> int:
    """Parse the trailing numeric id from an asset reference like DA_Drink_0120."""
    if not ref:
        return 0
    asset = ref.get("asset", "") if isinstance(ref, dict) else str(ref)
    name = asset.rsplit("/", 1)[-1]
    marker = name.rsplit("_", 1)[-1]
    if marker.isdigit():
        return int(marker)
    # Names such as DA_SkillItemV2_0001 keep the numeric suffix after the last '_'.
    digits = "".join(ch for ch in name if ch.isdigit())
    return int(digits) if digits else 0


def int_le(raw_hex: str, offset: int) -> int:
    raw = bytes.fromhex(raw_hex.replace(" ", ""))
    if len(raw) < offset + 4:
        return 0
    return struct.unpack("<i", raw[offset : offset + 4])[0]


def typed_cdo_int(blueprints: dict, blueprint_name: str, prop: str) -> int:
    """Return a BP_SkillEffect_* CDO int property used when a rank instance omits it."""
    bp = (blueprints.get("blueprints") or {}).get(blueprint_name)
    if not bp:
        raise SystemExit(
            f"typed CDO source missing: blueprint {blueprint_name!r} for property {prop!r}"
        )
    props = bp.get("cdo_properties") or {}
    if prop not in props:
        raise SystemExit(f"typed CDO source missing: {blueprint_name}.{prop} not in cdo_properties")
    return int(props[prop])


def typed_effect_param(
    effect_name: str,
    class_name: str,
    props: dict,
    blueprints: dict,
    asset_name: str,
    rank: int,
    instance: str,
):
    """Resolve (param, param2) from a typed DA_SkillItemV2 rank-map instance.

    Sources are the typed per-rank instance properties in
    analysis/gameplay/bar_rules_blueprints.json da_rank_maps plus the recorded
    BP_SkillEffect_* CDO defaults when the instance omits an override. Returns
    None only for effect classes whose typed exports carry no scalar property
    (GiveDeltaAlcohol; the caller keeps the committed b09 raw scalar recorded
    by p04 U05: schema prop 1 value 1 for every rank).
    """
    where = f"{asset_name} rank {rank} {instance} ({class_name})"
    if effect_name == "CheckGlassAlcohol":
        # IntProperty RandomAdditionlalChance; rank0 omits it -> 0.
        return int(props.get("RandomAdditionlalChance", 0)), 0
    if effect_name == "SelectGlassTwice":
        return 0, 0
    if effect_name == "ReduceAlcoholResultRandom":
        if "RandomPercent" not in props:
            raise SystemExit(f"typed property RandomPercent missing in {where}")
        return int(props["RandomPercent"]), 0
    if effect_name in ("AddAlcoholToPlayer", "AddAlcoholMax"):
        if "Value" not in props:
            raise SystemExit(f"typed property Value missing in {where}")
        return int(props["Value"]), 0
    if effect_name == "MultiplyAlcohol":
        # U22: rank0 omits Multiply -> BP CDO default 2; ranks 1..3 carry 3/4/5.
        cdo = typed_cdo_int(blueprints, "BP_SkillEffect_SelectGlass_MultiplyAlcohol", "Multiply")
        return int(props.get("Multiply", cdo)), 0
    if effect_name == "SelectGlassTwiceFam":
        if "RandomPercent" not in props:
            raise SystemExit(f"typed property RandomPercent missing in {where}")
        return int(props["RandomPercent"]), 0
    if effect_name == "RemoveGlass":
        return 0, 0
    if effect_name == "AddDrawCard":
        if "RandomPercent" not in props:
            raise SystemExit(f"typed property RandomPercent missing in {where}")
        extra = props.get("Additional Skill Item Data Assets") or {}
        count = int(extra.get("count", 0))
        items = list(extra.get("items") or [])
        if count != len(items):
            raise SystemExit(
                f"typed array count mismatch in {where}: count={count} items={len(items)}"
            )
        for item in items:
            if not str(item).startswith("DA_SkillItemV2_0001."):
                raise SystemExit(f"unexpected Check item ref {item!r} in {where}")
        return int(props["RandomPercent"]), count
    if effect_name == "AddDrawCardByAlcohol":
        ref = props.get("Additional Skill Item Data Asset")
        if not ref:
            raise SystemExit(f"typed property Additional Skill Item Data Asset missing in {where}")
        asset = str(ref).split(".", 1)[0].rsplit("/", 1)[-1]
        if not asset.startswith("DA_SkillItemV2_"):
            raise SystemExit(f"unexpected DA ref {ref!r} in {where}")
        target_id = int(asset.rsplit("_", 1)[-1])
        tier = target_id - 100
        if tier < 1 or tier > 4:
            raise SystemExit(
                f"AddDrawCardByAlcohol typed asset id {target_id} outside tiers 1..4 in {where}"
            )
        # SkillEffectRef::param keeps the rank_parameters() encoding:
        #   tier = clamp(-param, 1, 4); liver_card_id = 100 + tier
        # (src/gameplay/bar_rules.cpp case 7), i.e. typed refs
        # DA_SkillItemV2_0101..0104 map to param -1..-4. The per-rank typed
        # asset resolution is verified here instead of trusting raw payload.
        return -tier, 0
    if effect_name == "ChangeDrinkCoinFlip":
        # U22: rank0 omits RotateSpeedPercent -> BP CDO default 100.
        cdo = typed_cdo_int(
            blueprints,
            "BP_SkillEffect_SelectGlass_ChangeDrink_CoinFlip",
            "RotateSpeedPercent",
        )
        return int(props.get("RotateSpeedPercent", cdo)), 0
    if effect_name == "GiveDeltaAlcohol":
        # Typed rank instances carry no property override; p04 U05 records the
        # serialized schema prop 1 value 1 for all four exports (raw int32@0=1).
        return None
    if effect_name == "ClearCards":
        # U15: ReplacementSkillItems absent on rank0 -> count 0; ranks 1..3
        # hold 1/2/3 copies of DA_SkillItemV2_0001 (Check).
        repl = props.get("ReplacementSkillItems") or {}
        count = int(repl.get("count", 0))
        items = list(repl.get("items") or [])
        if count != len(items):
            raise SystemExit(
                f"typed array count mismatch in {where}: count={count} items={len(items)}"
            )
        for item in items:
            if not str(item).startswith("DA_SkillItemV2_0001."):
                raise SystemExit(f"unexpected replacement item ref {item!r} in {where}")
        return count, 0
    raise SystemExit(f"no typed param mapping for {where}")


def extract_skill_effects(
    skill_item: dict, raw_item: dict | None, blueprints: dict | None = None
) -> list[dict]:
    """Return rank effects with class, param (int32@0), param2 (int32@4).

    For assets present in bar_rules_blueprints.json da_rank_maps (the 9 p04
    typed DA_SkillItemV2 rank maps) parameters come from the typed rank-map
    instance properties (and BP CDO defaults), cross-checked against the
    extracted RankDataMap objects. Other assets keep the b09 raw payload
    decode. GiveDeltaAlcohol (no typed property override) keeps the raw scalar
    recorded by p04 U05.
    """
    asset_name = skill_item.get("name", "")
    typed_entry = None
    if blueprints:
        typed_entry = (blueprints.get("da_rank_maps") or {}).get(asset_name)
    typed_ranks: dict[int, dict[str, dict]] = {}
    if typed_entry is not None:
        for tr in typed_entry.get("ranks") or []:
            rank_key = int(tr["rank"])
            if rank_key in typed_ranks:
                raise SystemExit(f"duplicate typed rank {rank_key} in {asset_name}")
            effects = {}
            for te in tr.get("effects") or []:
                inst = te.get("instance")
                if not inst:
                    raise SystemExit(
                        f"typed rank map {asset_name} rank {rank_key} effect without instance"
                    )
                if inst in effects:
                    raise SystemExit(
                        f"duplicate typed effect instance {inst} in {asset_name} rank {rank_key}"
                    )
                effects[inst] = te
            typed_ranks[rank_key] = effects

    raw_by_index = {}
    if raw_item:
        for ex in raw_item.get("effect_exports", []):
            raw_by_index[ex.get("index")] = ex
    sdm = skill_item["properties"].get("SkillDataMap") or []
    if not sdm:
        if typed_entry is not None:
            raise SystemExit(f"typed rank map {asset_name} has no extracted SkillDataMap")
        return []
    rank_map = sdm[0]["Value"].get("RankDataMap") or []
    objects = skill_item.get("objects") or {}
    out = []
    for entry in sorted(rank_map, key=lambda e: int(e["Key"])):
        rank = int(entry["Key"])
        rank_effects = []
        seen_instances = []
        for ref in entry["Value"].get("SkillEffects") or []:
            index = int(ref["$ref"].rsplit("/", 1)[-1])
            obj = objects.get(str(index)) or {}
            class_name = obj.get("className", "")
            instance_name = obj.get("name", "")
            enum_name = EFFECT_CLASSES.get(class_name)
            if enum_name is None:
                raise SystemExit(f"unknown skill effect class {class_name!r} in {asset_name}")
            raw_ex = raw_by_index.get(index) or {}
            candidate = raw_ex.get("candidate_values") or {}
            raw_has_param = "int32_at_0" in candidate
            raw_param = int(candidate.get("int32_at_0", 0))
            raw_hex = raw_ex.get("raw_hex", "")
            if enum_name == "AddDrawCard":
                # The second int32 in the unversioned payload is the Check count
                # (localization confirms 1 for Lv.2/Lv.3 and 2 for Lv.MAX).
                raw_param2 = int_le(raw_hex, 4)
            else:
                raw_param2 = int(candidate.get("int32_at_4", 0))
            if typed_entry is not None:
                typed_rank = typed_ranks.get(rank)
                if typed_rank is None:
                    raise SystemExit(f"typed rank map {asset_name} missing rank {rank}")
                te = typed_rank.get(instance_name)
                if te is None:
                    raise SystemExit(
                        f"typed rank map {asset_name} rank {rank} missing effect instance "
                        f"{instance_name!r} (class {class_name})"
                    )
                if te.get("class") != class_name:
                    raise SystemExit(
                        f"typed class mismatch {asset_name} rank {rank} {instance_name}: "
                        f"extracted={class_name} typed={te.get('class')}"
                    )
                seen_instances.append(instance_name)
                typed_vals = typed_effect_param(
                    enum_name,
                    class_name,
                    te.get("properties") or {},
                    blueprints or {},
                    asset_name,
                    rank,
                    instance_name,
                )
                if typed_vals is None:
                    if not raw_has_param:
                        raise SystemExit(
                            f"no typed property and no raw scalar for {asset_name} rank "
                            f"{rank} {instance_name} ({class_name})"
                        )
                    param, param2, has_param = raw_param, raw_param2, raw_has_param
                else:
                    param, param2 = typed_vals
                    has_param = True
            else:
                param, param2, has_param = raw_param, raw_param2, raw_has_param
            rank_effects.append(
                {
                    "effect": enum_name,
                    "class_name": class_name,
                    "param": param,
                    "param2": param2,
                    "has_param": has_param,
                }
            )
        if typed_entry is not None:
            expected = set(typed_ranks.get(rank, {}))
            if set(seen_instances) != expected:
                raise SystemExit(
                    f"typed rank map {asset_name} rank {rank} instance set mismatch: "
                    f"extracted={sorted(seen_instances)} typed={sorted(expected)}"
                )
        out.append(
            {
                "rank": rank,
                "description_key": (entry["Value"].get("SkillDescriptionMain") or {}).get("key", ""),
                "effects": rank_effects,
            }
        )
    if typed_entry is not None:
        extracted_ranks = {int(e["Key"]) for e in rank_map}
        if extracted_ranks != set(typed_ranks):
            raise SystemExit(
                f"typed rank map {asset_name} ranks mismatch: "
                f"extracted={sorted(extracted_ranks)} typed={sorted(typed_ranks)}"
            )
    return out


def build() -> str:
    drinks = load("analysis/gameplay/extracted/data/drinks.json")
    skills = load("analysis/gameplay/extracted/data/skill_items.json")
    fam = load("analysis/gameplay/extracted/data/fam_skills.json")
    main = load("analysis/gameplay/extracted/data/main_game_rule.json")
    keys = load("analysis/gameplay/extracted/data/key_items.json")
    deck_tpl = load("analysis/gameplay/extracted/data/deck_templates.json")
    levels = load("analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json")
    fam_text = load("analysis/gameplay/extracted/text/DA_LocalizeTextData_FamRule.json")
    raw_skills = load("analysis/gameplay/skill_items.json")
    blueprints = load("analysis/gameplay/bar_rules_blueprints.json")

    fam_text_keys = {e.get("key") for e in fam_text.get("entries", [])}
    raw_skill_by_name = {
        it["asset"].rsplit("/", 1)[-1]: it for it in raw_skills.get("skill_items_v2", [])
    }

    main_asset = main["assets"][0]
    mp = main_asset["properties"]

    lines: list[str] = []
    add = lines.append

    sources = [
        "analysis/gameplay/extracted/data/drinks.json",
        "analysis/gameplay/extracted/data/skill_items.json",
        "analysis/gameplay/extracted/data/fam_skills.json",
        "analysis/gameplay/extracted/data/main_game_rule.json",
        "analysis/gameplay/extracted/data/key_items.json",
        "analysis/gameplay/extracted/data/deck_templates.json",
        "analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json",
        "analysis/gameplay/extracted/text/DA_LocalizeTextData_FamRule.json",
        "analysis/gameplay/skill_items.json",
        "analysis/gameplay/bar_rules_blueprints.json",
    ]
    add("// Generated by tools/gameplay/gen_bar_rules_data.py - DO NOT EDIT.")
    add("//")
    add("// Sources (sha256 of each file at generation time):")
    for rel in sources:
        add(f"//   {sha256(rel)}  {rel}")
    add("//")
    add("// Included from src/gameplay/bar_rules.cpp inside")
    add("// namespace dg::gameplay::bar { namespace { ... } }.")
    add("")
    add("void populate_generated_catalog(RulesCatalog& catalog) {")
    add("  // ---- DA_MainGameRule ----")
    add("  catalog.main_rule = MainRuleDef{};")
    add(f"  catalog.main_rule.initial_alcohol_max = {mp['InitialAlcoholMax']};")
    initial_unlocked = sorted(asset_id(r, "DA_Drink_") for r in mp.get("InitialUnlockedDrinks", []))
    add("  catalog.main_rule.initial_unlocked_drinks = {" + ", ".join(map(str, initial_unlocked)) + "};")
    add("  catalog.main_rule.drink_transform_rules.clear();")
    for tr in mp.get("DrinkTransformRules", []):
        src_type = tr.get("SourceType", "")
        is_specific = src_type.endswith("::SpecificDrink")
        add("  {")
        add("    TransformRuleDef t;")
        add(f"    t.source_type = {'TransformSource::SpecificDrink' if is_specific else 'TransformSource::AlcoholType'};")
        add(f"    t.source_drink_id = {asset_id(tr.get('SourceDrink'), 'DA_Drink_')};")
        add(f"    t.source_alcohol_type = {ALCOHOL_TYPE.get(tr.get('SourceAlcoholType', ''), 'AlcoholType::Unknown')};")
        add(f"    t.target_drink_id = {asset_id(tr.get('TargetDrink'), 'DA_Drink_')};")
        add(f"    t.rate = {int(tr.get('Rate', 0))};")
        add(f"    t.require_target_unlocked = {cpp_bool(bool(tr.get('bRequireTargetUnlocked', False)))};")
        add("    catalog.main_rule.drink_transform_rules.push_back(t);")
        add("  }")
    add("  catalog.main_rule.drink_deck_patterns.clear();")
    for pat in mp.get("DrinkDeckPatterns", []):
        add("  {")
        add("    DeckPatternDef d;")
        add(f"    d.strong_count = {int(pat.get('StrongDrinkCount', 0))};")
        add(f"    d.weak_count = {int(pat.get('WeakDrinkCount', 0))};")
        add(f"    d.weight = {int(pat.get('Weight', 0))};")
        add("    catalog.main_rule.drink_deck_patterns.push_back(d);")
        add("  }")

    hm = mp.get("HardModifiers", {})
    add("  catalog.main_rule.hard_modifiers = HardModifiersDef{};")
    ignoring = sorted(
        asset_id(r, "DA_FamSkillItem_") for r in hm.get("FamSkillsIgnoringFamAlcoholCondition", [])
    )
    add(
        "  catalog.main_rule.hard_modifiers.fam_skills_ignoring_fam_alcohol_condition = {"
        + ", ".join(map(str, ignoring))
        + "};"
    )
    add("  catalog.main_rule.hard_modifiers.fam_skill_combo_weight_multipliers.clear();")
    for combo in hm.get("FamSkillComboWeightMultipliers", []):
        add("  {")
        add("    FamComboWeightDef c;")
        add(f"    c.rule_id = {asset_id(combo.get('SkillItem'), 'DA_FamSkillItem_')};")
        add(f"    c.multiplier = {float(combo.get('Multiplier', 0.0))!r};")
        add("    catalog.main_rule.hard_modifiers.fam_skill_combo_weight_multipliers.push_back(c);")
        add("  }")
    add(
        f"  catalog.main_rule.hard_modifiers.fam_alcohol_max_multiplier = {float(hm.get('FamAlcoholMaxMultiplier', 1.0))!r};"
    )
    fam_assets = sorted(asset_id(r, "DA_FamSkillItem_") for r in mp.get("FamSkillItemDataAssets", []))
    add(
        "  catalog.main_rule.fam_rule_data_assets = {" + ", ".join(map(str, fam_assets)) + "};"
    )
    add(f"  catalog.main_rule.check_skill_item = {asset_id(mp.get('CheckSkillItem'), 'DA_SkillItemV2_')};")
    add(
        f"  catalog.main_rule.self_destruct_trick = {asset_id(mp.get('SelfDestructTrick'), 'DA_SkillItemV2_')};"
    )
    add(f"  catalog.main_rule.self_destruct_use_count = {int(mp.get('SelfDestructUseCount', 0))};")
    add(f"  catalog.main_rule.max_search_available_count = {int(mp.get('MaxSearchAvailableCount', 0))};")
    add(
        f"  catalog.main_rule.search_available_count_denominator = {int(mp.get('SearchAvailableCountDenominator', 0))};"
    )
    add("")

    # ---- Drinks ----
    add(f"  // ---- Drinks ({len(drinks['assets'])}) ----")
    add("  catalog.drinks.clear();")
    for asset in drinks["assets"]:
        p = asset["properties"]
        add("  {")
        add("    DrinkDef d;")
        add(f"    d.drink_id = {int(p['DrinkID'])};")
        add(f"    d.alcohol = {int(p.get('Alcohol', 0))};")
        add(f"    d.tp = {int(p.get('TP', 0))};")
        add(f"    d.draw_only_by_transform = {cpp_bool(bool(p.get('bDrawOnlyByTransform', False)))};")
        add(
            f"    d.ignore_per_glass_alcohol_effects = {cpp_bool(bool(p.get('bIgnorePerGlassAlcoholEffects', False)))};"
        )
        add(f"    d.is_special = {cpp_bool(bool(p.get('bIsSpecial', False)))};")
        add(f"    d.alcohol_follows_bartender = {cpp_bool(bool(p.get('bAlcoholFollowsBartender', False)))};")
        skills_list = []
        for entry in p.get("AdditionalSkills", []):
            sid = asset_id(entry.get("Skill"), "DA_SkillItemV2_")
            skills_list.append(f"{{{sid}, {int(entry.get('Weight', 0))}}}")
        add("    d.additional_skills = {" + ", ".join(skills_list) + "};")
        spec = p.get("AdditionalSpecialSkill")
        add(f"    d.additional_special_skill = {asset_id(spec, 'DA_SkillItemV2_') if spec else 0};")
        add(f"    d.name_key = {cpp_str((p.get('DrinkName') or {}).get('key', ''))};")
        add("    catalog.drinks.push_back(d);")
        add("  }")
    add("")

    # ---- Skill items ----
    typed_assets = set((blueprints.get("da_rank_maps") or {}).keys())
    extracted_skill_assets = {a["name"] for a in skills["assets"]}
    missing_typed_assets = sorted(typed_assets - extracted_skill_assets)
    if missing_typed_assets:
        raise SystemExit(
            f"typed DA rank maps missing from extracted skill_items.json: {missing_typed_assets}"
        )
    add(f"  // ---- Skill items ({len(skills['assets'])}) ----")
    add("  catalog.skill_items.clear();")
    for asset in skills["assets"]:
        p = asset["properties"]
        name = asset["name"]
        sdm = p.get("SkillDataMap") or []
        first_type = sdm[0]["Key"] if sdm else ""
        value = sdm[0]["Value"] if sdm else {}
        if name.startswith("DA_SkillItem_"):
            kind = "SkillKind::Legacy"
        elif first_type.endswith("::BuffDebuff"):
            kind = "SkillKind::BuffDebuff"
        else:
            kind = "SkillKind::Active"
        raw_item = raw_skill_by_name.get(name)
        ranks = extract_skill_effects(asset, raw_item, blueprints)
        add("  {")
        add("    SkillItemDef s;")
        add(f"    s.skill_id = {int(p['SkillItemID'])};")
        add(f"    s.kind = {kind};")
        add(f"    s.is_special = {cpp_bool(bool(p.get('bIsSpecial', False)))};")
        add(f"    s.enabled = {cpp_bool(bool(p.get('bIsEnabled', True)))};")
        add(f"    s.random_draw_rate = {int(p.get('RandomDrawRate', 0))};")
        has_decay = "HandCountDrawDecay" in p
        add(f"    s.has_hand_count_decay = {cpp_bool(has_decay)};")
        add(f"    s.hand_count_decay = {float(p.get('HandCountDrawDecay', 0.0))!r};")
        has_req = "RequiredAlcohol" in p
        add(f"    s.has_required_alcohol = {cpp_bool(has_req)};")
        add(f"    s.required_alcohol = {int(p.get('RequiredAlcohol', 0))};")
        rank_req = [int(x) for x in (p.get("RankRequiredAlcohol") or [])]
        add("    s.rank_required_alcohol = {" + ", ".join(map(str, rank_req)) + "};")
        mode = p.get("RankRequiredAlcoholMode", "")
        if mode.endswith("::OffsetFromAlcoholMax"):
            add("    s.rank_mode = RankAlcoholMode::OffsetFromAlcoholMax;")
        else:
            add("    s.rank_mode = RankAlcoholMode::Absolute;")
        add(f"    s.requires_unopened_glass = {cpp_bool(bool(p.get('bRequiresUnopenedGlass', False)))};")
        add(f"    s.force_move_to_select_glass = {cpp_bool(bool(value.get('bForceMoveToSelectGlass', False)))};")
        add(f"    s.can_select = {cpp_bool(bool(p.get('bCanSelect', True)))};")
        add(f"    s.auto_remove = {cpp_bool(bool(p.get('bAutoRemove', False)))};")
        add(f"    s.auto_remove_remain_turn = {int(p.get('AutoRemoveRemainTurn', 0))};")
        item_name = p.get("ItemName") or {}
        add(f"    s.name_key = {cpp_str(item_name.get('key', ''))};")
        refs = []
        if raw_item:
            for ref_name in raw_item.get("referenced_skill_items", []) or []:
                refs.append(int(ref_name.rsplit("_", 1)[-1]))
        add("    s.referenced_skill_items = {" + ", ".join(map(str, refs)) + "};")
        for rank in ranks:
            add("    {")
            add("      SkillRankDef r;")
            add(f"      r.rank = {rank['rank']};")
            add(f"      r.description_key = {cpp_str(rank['description_key'])};")
            for eff in rank["effects"]:
                add("      {")
                add("        SkillEffectRef e;")
                add(f"        e.effect = EffectClass::{eff['effect']};")
                add(f"        e.class_name = {cpp_str(eff['class_name'])};")
                add(f"        e.param = {eff['param']};")
                add(f"        e.param2 = {eff['param2']};")
                add(f"        e.has_param = {cpp_bool(eff['has_param'])};")
                add("        r.effects.push_back(e);")
                add("      }")
            add("      s.ranks.push_back(r);")
            add("    }")
        add("    catalog.skill_items.push_back(s);")
        add("  }")
    add("")

    # ---- Fam rules ----
    add(f"  // ---- Fam rules ({len(fam['assets'])}) ----")
    add("  catalog.fam_rules.clear();")
    for asset in fam["assets"]:
        p = asset["properties"]
        sdm = p.get("SkillDataMap") or []
        value = sdm[0]["Value"] if sdm else {}
        ranks = value.get("RankDataMap") or []
        first_rank = ranks[0]["Value"] if ranks else {}
        desc_key = (first_rank.get("SkillDescriptionMain") or {}).get("key", "")
        name_key = (p.get("ItemName") or {}).get("key", "")
        missing = (name_key not in fam_text_keys) or (desc_key not in fam_text_keys)
        add("  {")
        add("    FamRuleDef f;")
        add(f"    f.rule_id = {int(p['SkillItemID'])};")
        add(f"    f.enabled = {cpp_bool(bool(p.get('bIsEnabled', True)))};")
        add(f"    f.cut_in_category = {CUT_IN.get(p.get('CutInCategory', ''), 'CutInCategory::None')};")
        add(
            f"    f.required_unlocked_special_drink_count = {int(p.get('RequiredUnlockedSpecialDrinkCount', 0))};"
        )
        has_pct = "RequiredFamAlcoholPercent" in p
        add(f"    f.has_required_fam_alcohol_percent = {cpp_bool(has_pct)};")
        add(f"    f.required_fam_alcohol_percent = {int(p.get('RequiredFamAlcoholPercent', 0))};")
        req_drinks = sorted(
            asset_id(r, "DA_Drink_") for r in (p.get("RequiredUnlockedDrinks") or [])
        )
        add("    f.required_unlocked_drinks = {" + ", ".join(map(str, req_drinks)) + "};")
        add(f"    f.localization_missing = {cpp_bool(bool(missing))};")
        add(f"    f.name_key = {cpp_str(name_key)};")
        add(f"    f.description_key = {cpp_str(desc_key)};")
        objects = asset.get("objects") or {}
        for ref in first_rank.get("SkillEffects") or []:
            index = int(ref["$ref"].rsplit("/", 1)[-1])
            obj = objects.get(str(index)) or {}
            props = obj.get("properties") or {}
            ability = props.get("FamAbilityClass") or {}
            if not ability:
                continue
            add("    {")
            add("      FamAbilityRef a;")
            add(f"      a.class_name = {cpp_str(ability.get('name', ''))};")
            add(f"      a.is_native = {cpp_bool(ability.get('nativeModule') == '/Script/Bacchus')};")
            has_mag = "EventMagnitude" in props
            add(f"      a.has_magnitude = {cpp_bool(has_mag)};")
            add(f"      a.magnitude = {float(props.get('EventMagnitude', 0.0))!r};")
            add("      f.abilities.push_back(a);")
            add("    }")
        add("    catalog.fam_rules.push_back(f);")
        add("  }")
    add("")

    # ---- Deck templates ----
    add(f"  // ---- Deck templates ({len(deck_tpl['assets'])}) ----")
    add("  catalog.deck_templates.clear();")
    for asset in deck_tpl["assets"]:
        p = asset["properties"]
        idx = int(asset["name"].rsplit("Template", 1)[-1])
        add("  {")
        add("    DeckTemplateDef d;")
        add(f"    d.template_index = {idx};")
        add(f"    d.rate = {int(p.get('Rate', 0))};")
        add(f"    d.strong_count = {int(p.get('StrongDrinkCount', 0))};")
        add(f"    d.weak_count = {int(p.get('WeakDrinkCount', 0))};")
        add("    catalog.deck_templates.push_back(d);")
        add("  }")
    add("")

    # ---- Level table ----
    rows = levels["rows"]
    add(f"  // ---- DT_PlayerLevelStatus ({levels.get('rowCount', len(rows))} rows) ----")
    add("  catalog.level_table.clear();")
    for level in sorted(rows, key=int):
        r = rows[level]
        add("  {")
        add("    LevelRowDef l;")
        add(f"    l.level = {int(level)};")
        for field, key in [
            ("xp_to_this_level", "XPToThisLevel"),
            ("xp_to_this_level_hard", "XPToThisLevelHard"),
            ("alcohol_max", "AlcoholMax"),
            ("trick_count", "TrickCount"),
            ("hand_limit", "HandLimit"),
            ("lp", "LP"),
            ("soul_capacity", "SoulCapacity"),
            ("soul_variety", "SoulVariety"),
        ]:
            add(f"    l.{field} = {int(r.get(key, 0))};")
        add("    catalog.level_table.push_back(l);")
        add("  }")
    add("")

    # ---- Key items ----
    add(f"  // ---- Key items ({len(keys['assets'])}) ----")
    add("  catalog.key_items.clear();")
    for asset in keys["assets"]:
        p = asset["properties"]
        unlock = sorted(
            asset_id(r, "DA_Drink_") for r in (p.get("UnlockDrinksOnFirstGrant") or [])
        )
        grant = p.get("GrantOnFamDefeatedBy")
        add("  {")
        add("    KeyItemDef k;")
        add(f"    k.key_item_id = {cpp_str(p.get('KeyItemID', ''))};")
        add(f"    k.name_key = {cpp_str((p.get('KeyItemName') or {}).get('key', ''))};")
        add("    k.unlock_drinks_on_first_grant = {" + ", ".join(map(str, unlock)) + "};")
        add(
            f"    k.granted_on_fam_defeated_by_skill = {asset_id(grant, 'DA_SkillItemV2_') if grant else 0};"
        )
        add("    catalog.key_items.push_back(k);")
        add("  }")

    add("}")
    add("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify generated file is up to date")
    args = parser.parse_args()
    content = build()
    data = content.encode("utf-8")
    if args.check:
        if not OUT.exists():
            print(f"stale: {OUT} does not exist")
            return 1
        current = OUT.read_bytes()
        if current != data:
            print(f"stale: {OUT} differs from generator output")
            return 1
        print(f"up to date: {OUT.relative_to(ROOT).as_posix()} ({len(data)} bytes, sha256 {hashlib.sha256(data).hexdigest()})")
        return 0
    OUT.write_bytes(data)
    print(f"wrote {OUT.relative_to(ROOT).as_posix()} ({len(data)} bytes, sha256 {hashlib.sha256(data).hexdigest()})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
