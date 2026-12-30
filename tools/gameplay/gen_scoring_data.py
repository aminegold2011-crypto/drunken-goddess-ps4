#!/usr/bin/env python3
"""Generate src/gameplay/scoring_data.inc for task g02.

The generated file is the compiled projection of the evidence documented by
b14 (reports/tasks/b14.md, docs/gameplay/scoring.md,
analysis/gameplay/scoring.json) and the raw e08 typed extracts:

  * analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json
  * analysis/gameplay/extracted/data/main_game_rule.json
  * analysis/gameplay/extracted/data/game_levels.json
  * analysis/gameplay/extracted/data/key_items.json
  * analysis/gameplay/extracted/data/skill_items.json
  * analysis/gameplay/extracted/text/DA_LocalizeTextData_{UI,Trick,EndingCall,Help,FamRule}.json
  * analysis/gameplay/extracted/audio/cues.json
  * analysis/gameplay/scoring.json (b14 machine analysis: endings, audio map,
    declared un-serialized fields, save fields, hypotheses H1-H10)

Every source hash is recorded in the generated header and in
source_digests(); when a file also appears in scoring.json.evidence_sources
its on-disk SHA-256 is verified against b14's recorded hash.

Run from anywhere:
  python tools/gameplay/gen_scoring_data.py          # rewrite .inc
  python tools/gameplay/gen_scoring_data.py --check  # verify current

Exit codes: 0 ok / up to date, 1 stale or invalid input.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "src" / "gameplay" / "scoring_data.inc"

DATA = "analysis/gameplay/extracted/data"
TEXT = "analysis/gameplay/extracted/text"
AUDIO = "analysis/gameplay/extracted/audio"

B14_PATH = "analysis/gameplay/scoring.json"
SOURCES = [
    B14_PATH,
    f"{DATA}/tables/DT_PlayerLevelStatus.json",
    f"{DATA}/main_game_rule.json",
    f"{DATA}/game_levels.json",
    f"{DATA}/key_items.json",
    f"{DATA}/skill_items.json",
    f"{TEXT}/DA_LocalizeTextData_UI.json",
    f"{TEXT}/DA_LocalizeTextData_Trick.json",
    f"{TEXT}/DA_LocalizeTextData_EndingCall.json",
    f"{TEXT}/DA_LocalizeTextData_Help.json",
    f"{TEXT}/DA_LocalizeTextData_FamRule.json",
    f"{AUDIO}/cues.json",
]
SOURCE_ROLES = {
    B14_PATH: "b14 scoring analysis (endings, audio map, un-serialized fields, hypotheses)",
    f"{DATA}/tables/DT_PlayerLevelStatus.json": "20 BCS_PlayerLevelTableRow rows",
    f"{DATA}/main_game_rule.json": "DA_MainGameRule serialized properties (HardModifiers, unlocks)",
    f"{DATA}/game_levels.json": "5 BCS_GameLevelDataAsset assets (advance conditions, rounds)",
    f"{DATA}/key_items.json": "3 BCS_KeyItemDataAsset assets (first-grant drink unlocks)",
    f"{DATA}/skill_items.json": "10 active trick rank-threshold definitions",
    f"{TEXT}/DA_LocalizeTextData_UI.json": "difficulty cards, result buttons, score labels",
    f"{TEXT}/DA_LocalizeTextData_Trick.json": "trick names and Lv.1/Lv.2/Lv.3/Lv.MAX labels",
    f"{TEXT}/DA_LocalizeTextData_EndingCall.json": "ending names and heading strings",
    f"{TEXT}/DA_LocalizeTextData_Help.json": "HELP_030 coins / HELP_060 LEVEL text",
    f"{TEXT}/DA_LocalizeTextData_FamRule.json": "Fam rule text hints (coin multipliers, Overkill)",
    f"{AUDIO}/cues.json": "SoundWave durations/looping/format for result/coin audio",
}

TEXT_KEYS = [
    # difficulty cards + heading
    "SYS_SELECT_DIFFICULTY",
    "SYS_SELECT_DIFFICULTY_01_TITLE",
    "SYS_SELECT_DIFFICULTY_01_TEXT",
    "SYS_SELECT_DIFFICULTY_02_TITLE",
    "SYS_SELECT_DIFFICULTY_02_TEXT",
    # score panel labels
    "SYS_05BTN_ING_010",
    "SYS_05BTN_ING_011",
    "SYS_05BTN_ING_012",
    "SYS_05BTN_ING_013",
    "SYS_05BTN_ING_020",
    "SYS_05BTN_ING_021",
    "SYS_05BTN_ING_022",
    "SYS_05BTN_ING_030",
    "SYS_05BTN_ING_040",
    "SYS_05BTN_ING_050",
    "SYS_05BTN_ING_051",
    "SYS_05BTN_ING_060",
    "SYS_05BTN_ING_070",
    "SYS_05BTN_ING_080",
    "SYS_05BTN_ING_081",
    "SYS_05BTN_ING_090",
    "SYS_05BTN_ING_091",
    # growth / menu labels
    "SYS_05BTN_MNU_015",
    "SYS_05BTN_MNU_020",
    "SYS_05BTN_MNU_021",
    "SYS_05BTN_MNU_022",
    "SYS_05BTN_MNU_023",
    "SYS_05BTN_MNU_030",
    "SYS_05BTN_MNU_050",
    "SYS_05BTN_MNU_051",
    "SYS_05BTN_END_000",
    "SYS_05BTN_END_010",
    "SYS_05BTN_END_020",
    "SYS_05BTN_TTL_000",
    "SYS_05BTN_TTL_080",
    "SYS_05BTN_TURN_000",
    # trick rank labels + trick names
    "SYS_00TRK_00_01",
    "SYS_00TRK_00_02",
    "SYS_00TRK_00_03",
    "SYS_00TRK_00_04",
    "SYS_00TRK_01_00",
    "SYS_00TRK_02_00",
    "SYS_00TRK_03_00",
    "SYS_00TRK_04_00",
    "SYS_00TRK_05_00",
    "SYS_00TRK_06_00",
    "SYS_00TRK_07_00",
    "SYS_00TRK_08_00",
    "SYS_00TRK_09_00",
    "SYS_00TRK_10_00",
    # ending headings + names
    "END_HEADING_BAD",
    "END_HEADING_TRUE_Q",
    "END_HEADING_TRUE",
    "END_HEADING_HAPPY",
    "END_000",
    "END_010",
    "END_020",
    "END_030",
    "END_040",
    "END_050",
    "END_060",
    "END_070",
    "END_080",
    "END_090",
    "END_100",
    # help / rule hints
    "HELP_030_TITLE",
    "HELP_030_TEXT",
    "HELP_060_TITLE",
    "HELP_060_TEXT",
    "SYS_01RUL_01_00",
    "SYS_01RUL_01_01",
    "SYS_01RUL_02_00",
    "SYS_01RUL_02_01",
    "SYS_01RUL_05_00",
    "SYS_01RUL_05_01",
    "SYS_01RUL_14_00",
    "SYS_01RUL_14_01",
    "SYS_01RUL_17_00",
    "SYS_01RUL_17_01",
]

UNSERIALIZED_LEVEL_FIELDS = [
    "VictoryCoinMultiplier",
    "ChallengeSkipOptions",
    "SoulDropCount",
    "UniqueSoulDrawRate",
    "SoulSpotCandidates",
    "RandomFamSkillPairCostPercent",
]


def load(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8-sig"))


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
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif ord(ch) < 32 or ord(ch) > 126:
            # Octal escapes are capped at three digits and keep the file ASCII.
            out.append("".join(f"\\{byte:03o}" for byte in ch.encode("utf-8")))
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def cpp_bool(value: bool) -> str:
    return "true" if value else "false"


def cpp_double(value) -> str:
    return repr(float(value))


def asset_basename(ref) -> str:
    if not ref:
        return ""
    asset = ref.get("asset", "") if isinstance(ref, dict) else str(ref)
    return asset.rsplit("/", 1)[-1]


def asset_numeric_id(ref, fallback: str = "") -> int:
    name = asset_basename(ref) if not isinstance(ref, str) else ref
    if not name:
        name = fallback
    # Use the trailing numeric suffix: DA_SkillItemV2_0009 -> 9 (not 20009),
    # while DA_Drink_0120 -> 120 and DA_FamSkillItem_0006 -> 6.
    end = len(name)
    start = end
    while start > 0 and name[start - 1].isdigit():
        start -= 1
    if start < end:
        return int(name[start:end])
    digits = "".join(ch for ch in name if ch.isdigit())
    return int(digits) if digits else 0


def build_texts() -> dict[str, str]:
    texts: dict[str, str] = {}
    for name in (
        "DA_LocalizeTextData_UI.json",
        "DA_LocalizeTextData_Trick.json",
        "DA_LocalizeTextData_EndingCall.json",
        "DA_LocalizeTextData_Help.json",
        "DA_LocalizeTextData_FamRule.json",
    ):
        doc = load(f"{TEXT}/{name}")
        for entry in doc["entries"]:
            key = entry["key"]
            if key in texts:
                raise SystemExit(f"duplicate localized key {key} in {name}")
            texts[key] = entry["texts"].get("en", "")
    missing = [k for k in TEXT_KEYS if k not in texts]
    if missing:
        raise SystemExit(f"missing localized keys: {missing}")
    return texts


def check_source_hashes(b14: dict) -> list[tuple[str, str, int]]:
    recorded = {}
    for entry in b14.get("evidence_sources", []):
        recorded[entry.get("path", "")] = entry
    digests = []
    for rel in SOURCES:
        path = ROOT / rel
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if rel in recorded:
            rec = recorded[rel]
            if rec.get("sha256") and rec["sha256"] != digest:
                raise SystemExit(
                    f"hash mismatch vs b14 evidence_sources for {rel}: "
                    f"{digest} != {rec['sha256']}"
                )
            if rec.get("bytes") is not None and int(rec["bytes"]) != len(raw):
                raise SystemExit(
                    f"size mismatch vs b14 evidence_sources for {rel}: "
                    f"{len(raw)} != {rec['bytes']}"
                )
        digests.append((rel, digest, len(raw)))
    return digests


def build() -> str:
    b14 = load(B14_PATH)
    if b14.get("schema") != "dgps4.scoring-analysis.v1":
        raise SystemExit(f"unexpected scoring.json schema {b14.get('schema')!r}")
    digests = check_source_hashes(b14)
    texts = build_texts()

    levels_doc = load(f"{DATA}/tables/DT_PlayerLevelStatus.json")
    main_rule_doc = load(f"{DATA}/main_game_rule.json")
    game_levels_doc = load(f"{DATA}/game_levels.json")
    key_items_doc = load(f"{DATA}/key_items.json")
    skill_items_doc = load(f"{DATA}/skill_items.json")
    cues_doc = load(f"{AUDIO}/cues.json")
    cue_by_name = {}
    for asset in cues_doc.get("assets", []):
        cue_by_name.setdefault(asset.get("name", ""), asset)

    lines: list[str] = []
    add = lines.append

    add("// Generated by tools/gameplay/gen_scoring_data.py - DO NOT EDIT.")
    add("//")
    add("// Sources (sha256 of each file at generation time):")
    for rel, digest, size in digests:
        add(f"//   {digest}  {size:>8}  {rel}")
    add("//")
    add("// Included from src/gameplay/scoring.cpp inside")
    add("// namespace dg::gameplay::scoring { namespace { ... } }.")
    add("")

    # ---- source digests ----
    add("void populate_generated_sources(std::vector<SourceDigest>& out) {")
    add("  out.clear();")
    add(f"  out.reserve({len(digests)});")
    for rel, digest, size in digests:
        add("  {")
        add("    SourceDigest d;")
        add(f"    d.path = {cpp_str(rel)};")
        add(f"    d.sha256 = {cpp_str(digest)};")
        add(f"    d.bytes = {size};")
        add("    out.push_back(d);")
        add("  }")
    add("}")
    add("")

    # ---- localized text ----
    add("void populate_generated_text(std::vector<LocalizedEntry>& out) {")
    add("  out.clear();")
    add(f"  out.reserve({len(TEXT_KEYS)});")
    for key in TEXT_KEYS:
        add("  {")
        add(f"    LocalizedEntry e;")
        add(f"    e.key = {cpp_str(key)};")
        add(f"    e.en = {cpp_str(texts[key])};")
        add("    out.push_back(e);")
        add("  }")
    add("}")
    add("")

    # ---- hypotheses H1-H10 ----
    hyps = b14.get("hypotheses", [])
    add("void populate_generated_hypotheses(std::vector<HypothesisRef>& out) {")
    add("  out.clear();")
    add(f"  out.reserve({len(hyps)});")
    for h in hyps:
        add("  {")
        add("    HypothesisRef h;")
        add(f"    h.id = {cpp_str(h.get('id', ''))};")
        add(f"    h.topic = {cpp_str(h.get('topic', ''))};")
        add(f"    h.hypothesis = {cpp_str(h.get('hypothesis', ''))};")
        add(f"    h.why = {cpp_str(h.get('why', ''))};")
        add(f"    h.evidence = {cpp_str(h.get('evidence', ''))};")
        add(f"    h.verify_by = {cpp_str(h.get('verify_by', ''))};")
        add("    out.push_back(h);")
        add("  }")
    add("}")
    add("")

    # ---- catalog ----
    add("void populate_generated_catalog(ScoringCatalog& catalog) {")
    add("  catalog = ScoringCatalog{};")

    rule_props = main_rule_doc["assets"][0]["properties"]
    hard = rule_props.get("HardModifiers") or {}
    diff_confirmed = b14["confirmed"]["difficulty"]
    unserialized_hard = diff_confirmed.get("hard_modifiers_declared_but_unserialized", [])
    unserialized_rule = b14["confirmed"]["rule_data_asset"].get("unserialized_unknown", [])

    add("  // ---- Difficulty rules and cards ----")
    add("  catalog.difficulty_rules.default_difficulty = Difficulty::Normal;")
    add(f"  catalog.difficulty_rules.heading_key = {cpp_str('SYS_SELECT_DIFFICULTY')};")
    add(
        f"  catalog.difficulty_rules.heading_en = {cpp_str(texts['SYS_SELECT_DIFFICULTY'])};"
    )
    for card_name, diff_enum, title_key, desc_key in [
        ("Card_Normal", "Difficulty::Normal", "SYS_SELECT_DIFFICULTY_01_TITLE", "SYS_SELECT_DIFFICULTY_01_TEXT"),
        ("Card_Hard", "Difficulty::Hard", "SYS_SELECT_DIFFICULTY_02_TITLE", "SYS_SELECT_DIFFICULTY_02_TEXT"),
    ]:
        add("  {")
        add("    DifficultyCardDef c;")
        add(f"    c.card_name = {cpp_str(card_name)};")
        add(f"    c.difficulty = {diff_enum};")
        add(f"    c.title_key = {cpp_str(title_key)};")
        add(f"    c.title_en = {cpp_str(texts[title_key])};")
        add(f"    c.description_key = {cpp_str(desc_key)};")
        add(f"    c.description_en = {cpp_str(texts[desc_key])};")
        add("    catalog.difficulty_rules.cards.push_back(c);")
        add("  }")

    add(
        "  catalog.difficulty_rules.hard_modifiers.fam_alcohol_max_multiplier = "
        f"{cpp_double(hard.get('FamAlcoholMaxMultiplier', 1.5))};"
    )
    for entry in hard.get("FamSkillComboWeightMultipliers") or []:
        sid = asset_numeric_id(entry.get("SkillItem"))
        mult = entry.get("Multiplier", 1.0)
        add("  {")
        add("    FamComboWeightDef w;")
        add(f"    w.fam_skill_id = {sid};")
        add(f"    w.multiplier = {cpp_double(mult)};")
        add(
            "    catalog.difficulty_rules.hard_modifiers."
            "fam_skill_combo_weight_multipliers.push_back(w);"
        )
        add("  }")
    ignore_ids = [
        asset_numeric_id(ref) for ref in (hard.get("FamSkillsIgnoringFamAlcoholCondition") or [])
    ]
    add(
        "  catalog.difficulty_rules.hard_modifiers."
        "fam_skills_ignoring_fam_alcohol_condition = {"
        + ", ".join(str(x) for x in ignore_ids)
        + "};"
    )
    add(
        "  catalog.difficulty_rules.hard_modifiers.declared_unserialized_fields = {"
        + ", ".join(cpp_str(x) for x in unserialized_hard)
        + "};"
    )
    add(
        f"  catalog.difficulty_rules.initial_alcohol_max = {int(rule_props.get('InitialAlcoholMax', 0))};"
    )
    unlocked = [
        asset_numeric_id(ref) for ref in (rule_props.get("InitialUnlockedDrinks") or [])
    ]
    add(
        "  catalog.difficulty_rules.initial_unlocked_drinks = {"
        + ", ".join(str(x) for x in unlocked)
        + "};"
    )
    add(
        "  catalog.difficulty_rules.declared_unserialized_rule_properties = {"
        + ", ".join(cpp_str(x) for x in unserialized_rule)
        + "};"
    )
    add("")

    # ---- player level table ----
    rows = levels_doc["rows"]
    add(f"  // ---- DT_PlayerLevelStatus ({len(rows)} rows) ----")
    add("  catalog.level_table.clear();")
    for level in sorted(rows, key=int):
        r = rows[level]
        add("  {")
        add("    PlayerLevelRow l;")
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

    # ---- rank labels + tricks ----
    add("  // ---- Trick rank labels and 10 active tricks ----")
    add("  catalog.rank_label_keys.clear();")
    add("  catalog.rank_labels.clear();")
    for key in (
        "SYS_00TRK_00_01",
        "SYS_00TRK_00_02",
        "SYS_00TRK_00_03",
        "SYS_00TRK_00_04",
    ):
        add(f"  catalog.rank_label_keys.push_back({cpp_str(key)});")
        add(f"  catalog.rank_labels.push_back({cpp_str(texts[key])});")
    add("  catalog.tricks.clear();")
    trick_assets = []
    for asset in skill_items_doc["assets"]:
        p = asset.get("properties") or {}
        sid = p.get("SkillItemID")
        if asset.get("name", "").startswith("DA_SkillItemV2_") and isinstance(sid, int) and 1 <= sid <= 10:
            trick_assets.append(asset)
    trick_assets.sort(key=lambda a: int(a["properties"]["SkillItemID"]))
    if len(trick_assets) != 10:
        raise SystemExit(f"expected 10 active tricks, got {len(trick_assets)}")
    for asset in trick_assets:
        p = asset["properties"]
        sid = int(p["SkillItemID"])
        name_key = (p.get("ItemName") or {}).get("key", "")
        name_en = texts.get(name_key, "")
        rank_mode = p.get("RankRequiredAlcoholMode") or ""
        mode_enum = (
            "RankAlcoholMode::OffsetFromAlcoholMax"
            if "OffsetFromAlcoholMax" in rank_mode
            else "RankAlcoholMode::Absolute"
        )
        ranks = [int(v) for v in (p.get("RankRequiredAlcohol") or [])]
        has_req = "RequiredAlcohol" in p and p.get("RequiredAlcohol") is not None
        add("  {")
        add("    TrickRankDef t;")
        add(f"    t.skill_id = {sid};")
        add(f"    t.asset_name = {cpp_str(asset['name'])};")
        add(f"    t.name_key = {cpp_str(name_key)};")
        add(f"    t.name_en = {cpp_str(name_en)};")
        add(f"    t.has_required_alcohol = {cpp_bool(has_req)};")
        add(f"    t.required_alcohol = {int(p.get('RequiredAlcohol', 0) or 0)};")
        add(f"    t.rank_mode = {mode_enum};")
        add(f"    t.is_special = {cpp_bool(bool(p.get('bIsSpecial', False)))};")
        add(
            f"    t.requires_unopened_glass = {cpp_bool(bool(p.get('bRequiresUnopenedGlass', False)))};"
        )
        add("    t.rank_required_alcohol = {" + ", ".join(str(x) for x in ranks) + "};")
        add("    catalog.tricks.push_back(t);")
        add("  }")
    add("")

    # ---- key items ----
    add(f"  // ---- Key items ({len(key_items_doc['assets'])}) ----")
    add("  catalog.key_items.clear();")
    for asset in key_items_doc["assets"]:
        p = asset["properties"]
        unlock = [
            asset_numeric_id(ref) for ref in (p.get("UnlockDrinksOnFirstGrant") or [])
        ]
        grant_ref = p.get("GrantOnFamDefeatedBy")
        grant_id = asset_numeric_id(grant_ref) if grant_ref else 0
        add("  {")
        add("    KeyItemDef k;")
        add(f"    k.asset_name = {cpp_str(asset['name'])};")
        add(f"    k.key_item_id = {cpp_str(p.get('KeyItemID', ''))};")
        add(f"    k.name_key = {cpp_str((p.get('KeyItemName') or {}).get('key', ''))};")
        add("    k.unlock_drinks_on_first_grant = {" + ", ".join(str(x) for x in unlock) + "};")
        add(f"    k.granted_on_fam_defeated_by_skill = {grant_id};")
        add("    catalog.key_items.push_back(k);")
        add("  }")
    add("")

    # ---- game levels ----
    add(f"  // ---- Game levels ({len(game_levels_doc['assets'])}) ----")
    add("  catalog.levels.clear();")
    for order_index, asset in enumerate(game_levels_doc["assets"], start=1):
        p = asset["properties"]
        raw_index = p.get("LevelIndex")
        if raw_index is None:
            level_index = order_index
            inferred = True
        else:
            level_index = int(raw_index)
            inferred = False
        ac = p.get("AdvanceCondition") or {}
        req_keys = [asset_basename(ref) for ref in (ac.get("RequiredKeyItems") or [])]
        req_wins = int(ac.get("RequiredLevelWinCount", 0) or 0)
        rounds = p.get("Rounds") or []
        round_values = [int(r.get("FamAlcoholMax", 0)) for r in rounds]
        lost = [
            asset_basename(ref) for ref in (p.get("KeyItemsLostOnLevelStart") or [])
        ]
        returned = p.get("KeyItemsReturnedOnWin") or []
        add("  {")
        add("    GameLevelDef g;")
        add(f"    g.name = {cpp_str(asset['name'])};")
        add(f"    g.has_level_index = {cpp_bool(raw_index is not None)};")
        add(f"    g.level_index = {level_index};")
        add(f"    g.level_index_inferred = {cpp_bool(inferred)};")
        has_reroll = p.get("RerollCostBase") is not None
        add(f"    g.has_reroll_cost_base = {cpp_bool(has_reroll)};")
        add(f"    g.reroll_cost_base = {int(p.get('RerollCostBase', 0) or 0)};")
        add(f"    g.rounds_count = {len(rounds)};")
        add(
            "    g.round_alcohol_values = {"
            + ", ".join(str(x) for x in round_values)
            + "};"
        )
        add("    g.advance_condition.enabled = " + cpp_bool(bool(ac.get("bEnabled", False))) + ";")
        add(
            "    g.advance_condition.require_script_approval = "
            + cpp_bool(bool(ac.get("bRequireScriptApproval", False)))
            + ";"
        )
        add(
            "    g.advance_condition.required_level_win_count = "
            f"{req_wins};"
        )
        add(
            "    g.advance_condition.required_key_items = {"
            + ", ".join(cpp_str(x) for x in req_keys)
            + "};"
        )
        add(
            "    g.key_items_lost_on_level_start = {"
            + ", ".join(cpp_str(x) for x in lost)
            + "};"
        )
        for ret in returned:
            add("    {")
            add("      KeyItemReturnDef r;")
            add(f"      r.level_win_count = {int(ret.get('LevelWinCount', 0))};")
            keys = [asset_basename(ref) for ref in (ret.get("KeyItems") or [])]
            add("      r.key_item_assets = {" + ", ".join(cpp_str(x) for x in keys) + "};")
            add("      g.key_items_returned_on_win.push_back(r);")
            add("    }")
        add(
            "    g.victory_coin_multiplier_serialized = "
            + cpp_bool("VictoryCoinMultiplier" in p)
            + ";"
        )
        add(
            "    g.declared_unserialized_fields = {"
            + ", ".join(cpp_str(x) for x in UNSERIALIZED_LEVEL_FIELDS)
            + "};"
        )
        add("    catalog.levels.push_back(g);")
        add("  }")
    add("")

    # ---- endings ----
    endings = b14["endings"]["entries"]
    add(f"  // ---- Endings ({len(endings)}) ----")
    add("  catalog.endings.clear();")
    for entry in endings:
        show = entry.get("ShowEnding") or {}
        growth = entry.get("growth_command")
        if growth is None:
            follow = "GrowthFollowUp::None"
            retry_key = ""
        elif growth.get("command") == "ShowGrowthScreen":
            follow = "GrowthFollowUp::ShowGrowthScreen"
            retry_key = (growth.get("props") or {}).get("RetryText", "")
        elif growth.get("command") == "ShowGrowthScreenLeftOnly":
            follow = "GrowthFollowUp::ShowGrowthScreenLeftOnly"
            retry_key = ""
        else:
            raise SystemExit(f"unexpected growth_command {growth!r}")
        layout = (
            "EndingLayout::Full"
            if str(show.get("Layout", "")).endswith("Full")
            else "EndingLayout::Normal"
        )
        name_key = show.get("Name", entry.get("story_name_key", ""))
        heading_key = show.get("Heading", entry.get("heading_key", ""))
        name_en = entry.get("story_name_en", texts.get(name_key, ""))
        heading_en = entry.get("heading_en", texts.get(heading_key, ""))
        add("  {")
        add("    EndingDef e;")
        add(f"    e.ending_id = {int(entry['EndingID'])};")
        add(f"    e.script = {cpp_str(entry.get('script', ''))};")
        add(f"    e.name_key = {cpp_str(name_key)};")
        add(f"    e.name_en = {cpp_str(name_en)};")
        add(f"    e.heading_key = {cpp_str(heading_key)};")
        add(f"    e.heading_en = {cpp_str(heading_en)};")
        add(f"    e.fade_seconds = {cpp_double(show.get('FadeSeconds', 0.0))};")
        add(f"    e.layout = {layout};")
        add(f"    e.has_zoom = {cpp_bool('Zoom' in show)};")
        add(f"    e.zoom = {cpp_double(show.get('Zoom', 0.0))};")
        add(f"    e.focus_x = {cpp_double(show.get('FocusX', 0.0))};")
        add(f"    e.focus_y = {cpp_double(show.get('FocusY', 0.0))};")
        add(f"    e.follow_up = {follow};")
        add(f"    e.retry_text_key = {cpp_str(retry_key)};")
        add(
            f"    e.is_challenge_ending = {cpp_bool('CHALLENGE' in str(entry.get('script', '')))};"
        )
        add("    catalog.endings.push_back(e);")
        add("  }")
    add("")

    # ---- audio cues ----
    triggers = b14.get("audio_map", {}).get("managed_se_and_wave_triggers", [])
    add(f"  // ---- Audio cues ({len(triggers)} managed SE/wave triggers) ----")
    add("  catalog.audio_cues.clear();")
    for trig in triggers:
        asset_name = trig.get("asset", "")
        cue = cue_by_name.get(asset_name)
        props = (cue or {}).get("properties") or {}
        stream = (cue or {}).get("stream") or {}
        found = cue is not None
        duration = props.get("Duration") if found else trig.get("duration_s")
        if duration is None:
            duration = 0.0
        looping = bool(props.get("bLooping", trig.get("looping", False)))
        fmt = stream.get("format", "")
        add("  {")
        add("    AudioCueDef a;")
        add(f"    a.name = {cpp_str(asset_name)};")
        add(f"    a.where = {cpp_str(trig.get('where', ''))};")
        add(f"    a.found_in_cues = {cpp_bool(found)};")
        add(f"    a.duration_s = {cpp_double(duration)};")
        add(f"    a.looping = {cpp_bool(looping)};")
        add(f"    a.format = {cpp_str(fmt)};")
        add("    catalog.audio_cues.push_back(a);")
        add("  }")
    add("")

    # ---- save fields ----
    save_fields = b14["confirmed"]["savegame_and_progress"][
        "BCS_SaveGame_fields_confirmed"
    ].get("scoring_progression_fields", [])
    add(f"  // ---- SaveGame scoring/progression fields ({len(save_fields)}) ----")
    add(
        "  catalog.save_scoring_fields = {"
        + ", ".join(cpp_str(x) for x in save_fields)
        + "};"
    )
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
        if OUT.read_bytes() != data:
            print(f"stale: {OUT} differs from generator output")
            return 1
        print(
            f"up to date: {OUT.relative_to(ROOT).as_posix()} "
            f"({len(data)} bytes, sha256 {hashlib.sha256(data).hexdigest()})"
        )
        return 0
    OUT.write_bytes(data)
    print(
        f"wrote {OUT.relative_to(ROOT).as_posix()} "
        f"({len(data)} bytes, sha256 {hashlib.sha256(data).hexdigest()})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
