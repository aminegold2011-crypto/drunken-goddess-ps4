#!/usr/bin/env python3
"""Generate src/gameplay/search_collection_data.inc for task g03.

The generated file is the compiled projection of the evidence documented by
b02 (typed gameplay DataAsset extraction) and b10 (search mode / collection
mechanics):

  * analysis/gameplay/extracted/data/*.json (typed e08 extraction):
      main_game_rule.json, game_levels.json, interact_points.json,
      key_items.json, tips.json, souls.json, drinks.json
  * b10 search-mode tables that exist only in b10's report JSON on its task
    branch (not committed to main): IMC_Search mappings, targeting preset,
    map actor flags, BP_Player_Search defaults, search event-script names and
    b10's recorded limitations. Those tables are embedded below as literals
    derived from b10 (docs/gameplay/search_mode.md sections 3.2, 4, 5, 6, 8, 9
    and analysis/gameplay/search_mode.json). Update them by hand if b10 is
    ever amended; --check still verifies the generated .inc matches this
    script + extracted JSON.

Run from anywhere:
  python tools/gameplay/gen_search_collection_data.py          # rewrite .inc
  python tools/gameplay/gen_search_collection_data.py --check  # verify current

Exit codes: 0 ok/up to date, 1 stale or invalid input, 2 usage error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "analysis" / "gameplay" / "extracted" / "data"
OUT = ROOT / "src" / "gameplay" / "search_collection_data.inc"

SOURCES = [
    "main_game_rule.json",
    "game_levels.json",
    "interact_points.json",
    "key_items.json",
    "tips.json",
    "souls.json",
    "drinks.json",
]

# ---------------------------------------------------------------------------
# b10-only literals (see module docstring for provenance)
# ---------------------------------------------------------------------------

# Recovered U07 modifier descriptors for the 15 IMC_Search mappings.
# Serialized defaults come from the shipping-exe constructors (pinned in
# analysis/gameplay/search_rules_recovered.json U07 and the agent-52 raw-PE
# probe); the only cooked IMC_Search export overrides are Negate_0
# (bX=false, bZ=false, bY omitted -> default true) and LookSettings_1
# (Device=Gamepad). Modifier order follows the cooked Mappings list.
IMC_MODIFIER_DEFAULTS = {
    "InputModifierDeadZone": {"kind": "DeadZone", "lower": 0.2, "upper": 1.0, "type": 1},
    "InputModifierScalar": {"kind": "Scalar", "x": 1.0, "y": 1.0, "z": 1.0},
    "InputModifierSwizzleAxis": {"kind": "SwizzleAxis", "order": 0},
    "InputModifierNegate": {"kind": "Negate", "bx": True, "by": True, "bz": True},
    "BCS_InputModifier_LookSettings": {"kind": "LookSettings", "device": 0},
}


def imc_mod(name: str, **overrides):
    params = dict(IMC_MODIFIER_DEFAULTS[name])
    params.update(overrides)
    return (name, params)


IMC_DZ = imc_mod("InputModifierDeadZone")
IMC_SCALAR = imc_mod("InputModifierScalar")
IMC_SWIZZLE = imc_mod("InputModifierSwizzleAxis")
IMC_NEGATE = imc_mod("InputModifierNegate")
IMC_NEGATE_Y_ONLY = imc_mod("InputModifierNegate", bx=False, bz=False)
IMC_LOOK = imc_mod("BCS_InputModifier_LookSettings")
IMC_LOOK_GAMEPAD = imc_mod("BCS_InputModifier_LookSettings", device=1)

B10_IMC_SEARCH = [
    ("IA_Move", "W", [IMC_SWIZZLE], [], True),
    ("IA_Move", "S", [IMC_SWIZZLE, IMC_NEGATE], [], True),
    ("IA_Move", "A", [IMC_NEGATE], [], True),
    ("IA_Move", "D", [], [], True),
    ("IA_Move", "Up", [IMC_SWIZZLE], [], True),
    ("IA_Move", "Down", [IMC_SWIZZLE, IMC_NEGATE], [], True),
    ("IA_Move", "Right", [], [], True),
    ("IA_Move", "Left", [IMC_NEGATE], [], True),
    ("IA_Move", "Gamepad_Left2D", [IMC_DZ, IMC_SCALAR], [], True),
    ("IA_Interact", "E", [], [], True),
    ("IA_Look", "Mouse2D", [IMC_LOOK], [], True),
    ("IA_Look", "Gamepad_Right2D", [IMC_NEGATE_Y_ONLY, IMC_DZ, IMC_LOOK_GAMEPAD], [], True),
    ("IA_Interact", "Gamepad_FaceButton_Bottom", [], [], True),
    ("IA_Interact", "SpaceBar", [], [], True),
    ("IA_Interact", "Enter", [], [], True),
]

# (actor_name, actor_class, spot_short, DA asset name, is_rabbit, appear_on,
#  can_interact_when_lose, inside_fam_room, only_from_front, front_yaw_offset,
#  show_hint_outline_without_aura, required_key_item, focusing_text,
#  action_text, action_text_while_fam_in_room, approach_message)
# Derived from b10 search_mode.json maps.interact_object_map.actors (30 actors:
# 21 BP_InteractObjectReward_C, 8 BP_InteractObject_Rabbit_C, 1 BP_ApproachMessage_C).
B10_ACTORS = [
    ("BP_ApproachMessage_C_0", "BP_ApproachMessage_C", "", "", False, "", False, False, False, 0.0, False, "", "", "", "", "@text:DA_LocalizeTextData_UI:SYS_BAR_TOILET_DOOR"),
    ("BP_InteractObjectReward_C_0", "BP_InteractObjectReward_C", "DoorToToilet", "DA_InteractPoint_DoorToToilet", False, "", False, False, False, 0.0, False, "", "@text:DA_LocalizeTextData_UI:SYS_BAR_TOILET_DOOR", "@text:DA_LocalizeTextData_UI:SYS_05BTN_INT_000", "", ""),
    ("BP_InteractObjectReward_C_1", "BP_InteractObjectReward_C", "Stool", "DA_InteractPoint_Stool", False, "", False, False, False, 0.0, False, "", "", "@text:DA_LocalizeTextData_UI:SYS_BAR_FEMME", "@text:DA_LocalizeTextData_UI:SYS_BAR_NOFEMME", ""),
    ("BP_InteractObjectReward_C_2", "BP_InteractObjectReward_C", "Gramophone", "", False, "", False, False, False, 0.0, False, "", "", "@text:DA_LocalizeTextData_UI:SYS_05BTN_INT_000", "", ""),
    ("BP_InteractObjectReward_C_3", "BP_InteractObjectReward_C", "KeyItemSpot00", "DA_InteractPoint_KeySilver", False, "", False, False, False, 0.0, False, "", "", "@text:DA_LocalizeTextData_UI:SYS_05BTN_INT_000", "", ""),
    ("BP_InteractObjectReward_C_4", "BP_InteractObjectReward_C", "GramophoneBox", "", False, "", False, False, False, 0.0, False, "", "", "@text:DA_LocalizeTextData_UI:SYS_05BTN_INT_000", "", ""),
    ("BP_InteractObjectReward_C_5", "BP_InteractObjectReward_C", "BookPile", "DA_InteractPoint_BookPile", False, "", False, False, True, 50.0, True, "", "", "@text:DA_LocalizeTextData_UI:SYS_05BTN_INT_000", "", ""),
    ("BP_InteractObjectReward_C_6", "BP_InteractObjectReward_C", "WallMirror", "", False, "", False, False, False, 0.0, False, "", "", "@text:DA_LocalizeTextData_UI:SYS_05BTN_INT_000", "", ""),
    ("BP_InteractObjectReward_C_7", "BP_InteractObjectReward_C", "PaintingRight", "", False, "", False, False, False, 0.0, False, "", "", "@text:DA_LocalizeTextData_UI:SYS_05BTN_INT_000", "", ""),
    ("BP_InteractObjectReward_C_8", "BP_InteractObjectReward_C", "PaintingLeft", "", False, "", False, False, False, 0.0, False, "", "", "@text:DA_LocalizeTextData_UI:SYS_05BTN_INT_000", "", ""),
    ("BP_InteractObjectReward_C_9", "BP_InteractObjectReward_C", "Armor", "", False, "", False, False, False, 0.0, False, "", "", "@text:DA_LocalizeTextData_UI:SYS_05BTN_INT_000", "", ""),
    ("BP_InteractObjectReward_C_10", "BP_InteractObjectReward_C", "KeyItemSpot01", "DA_InteractPoint_KeyGold", False, "", False, False, False, 0.0, False, "", "", "@text:DA_LocalizeTextData_UI:SYS_05BTN_INT_000", "", ""),
    ("BP_InteractObjectReward_C_11", "BP_InteractObjectReward_C", "CounterShelf", "", False, "", False, False, False, 0.0, False, "", "", "@text:DA_LocalizeTextData_UI:SYS_05BTN_INT_000", "", ""),
    ("BP_InteractObjectReward_C_12", "BP_InteractObjectReward_C", "FamWallet", "", False, "", False, False, False, 0.0, False, "", "", "@text:DA_LocalizeTextData_UI:SYS_05BTN_INT_000", "", ""),
    ("BP_InteractObjectReward_C_13", "BP_InteractObjectReward_C", "SpecialPoint00", "DA_InteractPoint_KeyGoddessFragment", False, "", False, False, False, 0.0, False, "", "", "@text:DA_LocalizeTextData_UI:SYS_05BTN_INT_000", "", ""),
    ("BP_InteractObjectReward_C_14", "BP_InteractObjectReward_C", "ToiletMirror", "", False, "", True, False, False, 0.0, False, "", "", "@text:DA_LocalizeTextData_UI:SYS_05BTN_INT_000", "", ""),
    ("BP_InteractObjectReward_C_15", "BP_InteractObjectReward_C", "DoorToBar", "DA_InteractPoint_DoorToBar", False, "", True, False, False, 0.0, True, "", "", "@text:DA_LocalizeTextData_UI:SYS_05BTN_INT_010", "", ""),
    ("BP_InteractObjectReward_C_16", "BP_InteractObjectReward_C", "BackRoomDoor", "DA_InteractPoint_BackRoomDoor", False, "", False, False, True, 0.0, False, "", "", "@text:DA_LocalizeTextData_UI:SYS_05BTN_INT_000", "", ""),
    ("BP_InteractObjectReward_C_17", "BP_InteractObjectReward_C", "FamRoomDoorInside", "DA_InteractPoint_FamRoomDoorInside", False, "", False, True, True, 0.0, False, "", "", "@text:DA_LocalizeTextData_UI:SYS_05BTN_INT_000", "", ""),
    ("BP_InteractObjectReward_C_20", "BP_InteractObjectReward_C", "BarPainting", "DA_InteractPoint_BarPainting", False, "", False, False, False, 0.0, False, "", "", "@text:DA_LocalizeTextData_UI:SYS_05BTN_INT_000", "", ""),
    ("BP_InteractObjectReward_C_21", "BP_InteractObjectReward_C", "ToiletPainting", "DA_InteractPoint_ToiletPainting", False, "", True, False, False, 0.0, False, "", "", "@text:DA_LocalizeTextData_UI:SYS_05BTN_INT_000", "", ""),
    ("BP_InteractObjectReward_C_22", "BP_InteractObjectReward_C", "FamRoomPainting", "DA_InteractPoint_FamRoomPainting", False, "", False, True, False, 0.0, False, "", "", "@text:DA_LocalizeTextData_UI:SYS_05BTN_INT_000", "", ""),
    ("BP_InteractObject_Rabbit_C_0", "BP_InteractObject_Rabbit_C", "RabbitBarTable", "", True, "", False, False, False, 0.0, False, "", "", "", "", ""),
    ("BP_InteractObject_Rabbit_C_1", "BP_InteractObject_Rabbit_C", "RabbitBox", "", True, "", False, False, False, 0.0, False, "", "", "", "", ""),
    ("BP_InteractObject_Rabbit_C_2", "BP_InteractObject_Rabbit_C", "RabbitFamRoomSide", "", True, "", False, False, False, 0.0, False, "", "", "", "", ""),
    ("BP_InteractObject_Rabbit_C_3", "BP_InteractObject_Rabbit_C", "RabbitUnderFamTable", "", True, "", False, False, False, 0.0, False, "", "", "", "", ""),
    ("BP_InteractObject_Rabbit_C_4", "BP_InteractObject_Rabbit_C", "RabbitTreasureBox", "", True, "", False, False, False, 0.0, False, "", "", "", "", ""),
    ("BP_InteractObject_Rabbit_C_5", "BP_InteractObject_Rabbit_C", "RabbitToilet", "", True, "Lose", True, False, False, 0.0, False, "", "", "", "", ""),
    ("BP_InteractObject_Rabbit_C_6", "BP_InteractObject_Rabbit_C", "RabbitFamRoomChair", "", True, "", False, True, False, 0.0, False, "KEY_GODDESS_FRAGMENT", "", "", "", ""),
    ("BP_InteractObject_Rabbit_C_7", "BP_InteractObject_Rabbit_C", "RabbitArmorStool", "", True, "", False, False, False, 0.0, False, "", "", "", "", ""),
]

B10_SCRIPT_NAMES = [
    "CS_Search_AcquireSoul",
    "CS_Search_BarDrink",
    "CS_Search_BarDrinkTalk",
    "CS_Search_BarDrink_CheersVoice",
    "CS_Search_BarDrink_DrinkVoice",
    "CS_Search_Continue",
    "CS_Search_DoorToBar",
    "CS_Search_DoorToToilet",
    "CS_Search_FamTalk_Normal",
    "CS_Search_GetKey_Gold",
    "CS_Search_GetKey_Silver",
    "CS_Search_InteractSoul",
    "CS_Search_KeyItem_GoddessFragment",
    "CS_Search_KeyItem_Gold",
    "CS_Search_KeyItem_Silver",
    "CS_Search_Rabbit",
    "CS_Search_StartFromLose",
    "CS_Search_StartFromWin",
    "CS_Search_Tips",
    "CS_Serach_ConfirmFinishSearch",
    "CS_Search_FamRoomDocuments",
    "CS_Search_FamRoomDoor",
    "CS_Search_FamRoomExit",
    "CS_Search_FamRoomMemo",
    "CS_Search_Painting_Bar",
    "CS_Search_Painting_FamRoom",
    "CS_Search_Painting_Toilet",
]

B10_LIMITATIONS = [
    "Search Blueprint K2 extraction is a summary/expression listing only (agent-2: 11 packages, 74 functions, 1,228 expressions; caveat C14); full Kismet VM bytecode is not disassembled/merged, and only class defaults, component defaults, function names, imports and the referenced Chobi script assets are extracted.",
    "CBS_Command_Comment nodes carry no readable text in the cooked export; they are counted per script but omitted from the command tree.",
    "Data_PlayerSearch is a 502-byte BCS_SearchModeCharacterDataAsset; property-bag floats are recovered from the cooked package as MoveSpeed=280.0f (0x438c0000) and CameraRotationSpeedRate=1.5f (0x3fc00000), while native ctor 0x144dc2450 defaults remain 150/1.0 (U13).",
    "The sole FText without a StringTable key (history_type Base) in 126 decoded scripts is CS_Search_BarDrink export 31 SetGlassLabel, Base key c4ca4238a0b923820dcc509a6f75849b (MD5 of \"1\") with source_string \"1\"; the literal \"1\" is preserved verbatim as the glass label instead of an @text:Base token (U16).",
    "CS_EVENT_060_00 is absent from the cooked export (only CS_EVENT_060_01 exists) and is unreachable as shipped: the stool case 0 requires DemoBuild() 0x144480680 whose stub bytes 32 c0 c3 cc return false. T_SRS_G_NoGradient is NOT missing: IoStore package ac42cb88106d1c54 contains a 99-byte 512x1 RGBA8 opaque white PNG (sha256 11d671d5d086cae69529b514cf18059b3986ce21e9cc0e1b23d977989b2d424e) bound in all 16 texture slots of MI_PP_SRSOutline and MI_PP_SRSOutline_Search.",
    "Map actor placements are only extracted as component RelativeLocation/RelativeRotation values; world-space transforms and gameplay volumes were not simulated.",
    "Dialogue lines are stored as localization keys; English and Japanese strings are resolved in localization.texts, the other 13 languages remain only in the source text tables.",
    "9 Reward map actors (Gramophone, GramophoneBox, WallMirror, PaintingLeft, PaintingRight, Armor, CounterShelf, FamWallet, ToiletMirror) and all 8 rabbit actors have no dedicated DA_InteractPoint_* DataAsset; rabbits use the shared BP_InteractObject_Rabbit script, and the 9 Reward actors use the shared BP_InteractObjectReward Blueprint flow (U18) with no dedicated script reference. Only WallMirror and ToiletMirror have explicit soul-data fixed-spot links.",
]


def load(name: str):
    return json.loads((DATA / name).read_text(encoding="utf-8-sig"))


def sha256(name: str) -> str:
    return hashlib.sha256((DATA / name).read_bytes()).hexdigest()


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
            out.append("".join(f"\\x{byte:02x}" for byte in ch.encode("utf-8")))
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def cpp_bool(value: bool) -> str:
    return "true" if value else "false"


def cpp_num(value, default: str = "0") -> str:
    if value is None:
        return default
    if isinstance(value, bool):
        return cpp_bool(value)
    if isinstance(value, int):
        return str(value)
    # floats: emit compact fixed/scientific C++ literal
    text = repr(float(value))
    if "." not in text and "e" not in text and "E" not in text:
        text += ".0"
    return text


def asset_name(ref) -> str:
    if not ref:
        return ""
    asset = ref.get("asset", "") if isinstance(ref, dict) else str(ref)
    return asset.rsplit("/", 1)[-1]


def asset_id(ref) -> int:
    name = asset_name(ref)
    if not name:
        return 0
    marker = name.rsplit("_", 1)[-1]
    if marker.isdigit():
        return int(marker)
    digits = "".join(ch for ch in name if ch.isdigit())
    return int(digits) if digits else 0


def text_key(obj) -> str:
    """Extract the localization key from an extracted FText object."""
    if not obj:
        return ""
    if isinstance(obj, str):
        return obj
    if isinstance(obj, dict):
        if "key" in obj and obj["key"] is not None:
            return str(obj["key"])
        if "asset" in obj:
            return asset_name(obj)
    return ""


def strip_enum(value, sep: str = "::") -> str:
    if not value:
        return ""
    text = str(value)
    return text.rsplit(sep, 1)[-1] if sep in text else text


def spot_short(spot_id: str) -> str:
    return strip_enum(spot_id)


def cpp_str_list(values) -> str:
    return "{" + ", ".join(cpp_str(v) for v in values) + "}"


def cpp_int_list(values) -> str:
    return "{" + ", ".join(str(int(v)) for v in values) + "}"


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------


def generate() -> str:
    main_rule_raw = load("main_game_rule.json")
    levels_raw = load("game_levels.json")
    interact_raw = load("interact_points.json")
    keys_raw = load("key_items.json")
    tips_raw = load("tips.json")
    souls_raw = load("souls.json")
    drinks_raw = load("drinks.json")

    # Lookup maps used to translate asset references to typed ids.
    key_asset_to_id = {}
    soul_asset_to_id = {}
    for a in keys_raw["assets"]:
        key_asset_to_id[a["name"]] = a["properties"]["KeyItemID"]
    for a in souls_raw["assets"]:
        soul_asset_to_id[a["name"]] = a["properties"]["SoulID"]

    lines: list[str] = []
    add = lines.append

    add("// Generated by tools/gameplay/gen_search_collection_data.py - DO NOT EDIT.")
    add("//")
    add("// Sources (sha256 of each file at generation time):")
    for name in SOURCES:
        rel = f"analysis/gameplay/extracted/data/{name}"
        add(f"//   {sha256(name)}  {rel}")
    add("//")
    add("// b10-only literals embedded in the generator (not in extracted data on main):")
    add("//   IMC_Search mappings (15), map interact actors (30), BP_Player_Search defaults,")
    add("//   targeting preset, search event-script names (27), b10 limitations (8).")
    add("//")
    add("// Included from src/gameplay/search_collection.cpp inside")
    add("// namespace dg::gameplay::search { namespace { ... } }.")
    add("")
    add("void populate_generated_catalog(Catalog& catalog) {")

    # ---- DA_MainGameRule ----
    mp = main_rule_raw["assets"][0]["properties"]
    add("  // ---- DA_MainGameRule (search-mode fields) ----")
    add("  catalog.main = SearchRuleDef{};")
    add(f"  catalog.main.initial_alcohol_max = {cpp_num(mp.get('InitialAlcoholMax'), '0')};")
    init_drinks = [asset_id(x) for x in mp.get("InitialUnlockedDrinks", [])]
    add(f"  catalog.main.initial_unlocked_drinks = {cpp_int_list(init_drinks)};")
    add(f"  catalog.main.max_search_available_count = {cpp_num(mp.get('MaxSearchAvailableCount'), '0')};")
    add(f"  catalog.main.search_available_count_denominator = {cpp_num(mp.get('SearchAvailableCountDenominator'), '0')};")
    escape_souls = [soul_asset_to_id.get(asset_name(x), asset_name(x)) for x in mp.get("EscapeSpecialSouls", [])]
    add(f"  catalog.main.escape_special_soul_ids = {cpp_str_list(escape_souls)};")
    add(f"  catalog.main.self_destruct_trick = {asset_id(mp.get('SelfDestructTrick'))};")
    add(f"  catalog.main.self_destruct_use_count = {cpp_num(mp.get('SelfDestructUseCount'), '0')};")
    add(f"  catalog.main.check_skill_item = {asset_id(mp.get('CheckSkillItem'))};")
    add("")

    # ---- Drinks ----
    add("  // ---- Drinks (DA_Drink_*, typed scalars) ----")
    add("  catalog.drinks.clear();")
    for a in drinks_raw["assets"]:
        p = a["properties"]
        add("  {")
        add("    DrinkDef d;")
        add(f"    d.drink_id = {cpp_num(p.get('DrinkID'), '0')};")
        add(f"    d.name_key = {cpp_str(text_key(p.get('DrinkName')))};")
        add(f"    d.alcohol = {cpp_num(p.get('Alcohol'), '0')};")
        add(f"    d.is_special = {cpp_bool(bool(p.get('bIsSpecial', False)))};")
        add(f"    d.draw_only_by_transform = {cpp_bool(bool(p.get('bDrawOnlyByTransform', False)))};")
        add(f"    d.alcohol_follows_bartender = {cpp_bool(bool(p.get('bAlcoholFollowsBartender', False)))};")
        add("    catalog.drinks.push_back(d);")
        add("  }")
    add("")

    # ---- Game levels ----
    add("  // ---- Game levels (5 DA_GameLevel_* DataAssets) ----")
    add("  catalog.levels.clear();")
    for a in levels_raw["assets"]:
        p = a["properties"]
        add("  {")
        add("    GameLevelDef g;")
        add(f"    g.asset_name = {cpp_str(a['name'])};")
        # LevelIndex is omitted on DA_GameLevel_01 (CDO default 1 per b10 section 5.1).
        add(f"    g.level_index = {cpp_num(p.get('LevelIndex'), '1')};")
        has_reroll = "RerollCostBase" in p and p.get("RerollCostBase") is not None
        add(f"    g.has_reroll_cost_base = {cpp_bool(has_reroll)};")
        add(f"    g.reroll_cost_base = {cpp_num(p.get('RerollCostBase'), '0')};")
        for r in p.get("Rounds", []):
            add("    {")
            add("      LevelRoundDef rd;")
            add(f"      rd.internal_level = {cpp_num(r.get('InternalLevel'), '0')};")
            add(f"      rd.fam_table_level = {cpp_num(r.get('FamTableLevel'), '0')};")
            add(f"      rd.fam_alcohol_max = {cpp_num(r.get('FamAlcoholMax'), '0')};")
            add(f"      rd.reroll_cost_base_override = {cpp_num(r.get('RerollCostBaseOverride'), '0')};")
            add("      g.rounds.push_back(rd);")
            add("    }")
        ac = p.get("AdvanceCondition") or {}
        add("    g.advance = AdvanceConditionDef{};")
        add(f"    g.advance.enabled = {cpp_bool(bool(ac.get('bEnabled', True)))};")
        add(f"    g.advance.require_script_approval = {cpp_bool(bool(ac.get('bRequireScriptApproval', False)))};")
        req_keys = [key_asset_to_id.get(asset_name(x), asset_name(x)) for x in ac.get("RequiredKeyItems", [])]
        add(f"    g.advance.required_key_items = {cpp_str_list(req_keys)};")
        add(f"    g.advance.required_level_win_count = {cpp_num(ac.get('RequiredLevelWinCount'), '0')};")
        lost = [key_asset_to_id.get(asset_name(x), asset_name(x)) for x in p.get("KeyItemsLostOnLevelStart", [])]
        add(f"    g.key_items_lost_on_level_start = {cpp_str_list(lost)};")
        for ret in p.get("KeyItemsReturnedOnWin", []) or []:
            add("    {")
            add("      KeyItemsReturnedDef r;")
            add(f"      r.level_win_count = {cpp_num(ret.get('LevelWinCount'), '0')};")
            ids = [key_asset_to_id.get(asset_name(x), asset_name(x)) for x in ret.get("KeyItems", [])]
            add(f"      r.key_items = {cpp_str_list(ids)};")
            add("      g.key_items_returned_on_win.push_back(r);")
            add("    }")
        add(f"    g.search_bgm = {cpp_str(asset_name(p.get('SearchBGM')))};")
        add("    catalog.levels.push_back(g);")
        add("  }")
    add("")

    # ---- Interact points (14) ----
    add("  // ---- InteractPoint DataAssets (14) ----")
    add("  catalog.interact_points.clear();")
    interact_by_name = {}
    for a in interact_raw["assets"]:
        p = a["properties"]
        interact_by_name[a["name"]] = p
        add("  {")
        add("    InteractPointDef ip;")
        add(f"    ip.asset_name = {cpp_str(a['name'])};")
        add(f"    ip.spot_id = {cpp_str(p.get('SpotID', ''))};")
        add(f"    ip.spot_short = {cpp_str(spot_short(p.get('SpotID', '')))};")
        add(f"    ip.script = {cpp_str(asset_name(p.get('Script')))};")
        add(f"    ip.enabled = {cpp_bool(bool(p.get('bIsEnabled', True)))};")
        add(f"    ip.appear_on = {cpp_str(strip_enum(p.get('AppearOn', '')))};")
        add(f"    ip.hidden_painting_material = {cpp_str(asset_name(p.get('HiddenPaintingMaterial')))};")
        src_mats = [asset_name(x) for x in p.get("HiddenPaintingSourceMaterials", [])]
        add(f"    ip.hidden_painting_source_materials = {cpp_str_list(src_mats)};")
        add("    catalog.interact_points.push_back(ip);")
        add("  }")
    add("")

    # ---- Map actors merged into InteractSpotDef ----
    add("  // ---- Map interact actors (b10: 21 Reward, 8 Rabbit, 1 ApproachMessage) ----")
    add("  catalog.spots.clear();")
    add("  catalog.approach_messages.clear();")
    for row in B10_ACTORS:
        (name, cls, spot, da, is_rabbit, appear_on, can_lose, inside, only_front, yaw,
         hint, req_key, focusing, action, action_while, approach) = row
        if cls == "BP_ApproachMessage_C":
            add(f"  catalog.approach_messages.push_back({cpp_str(approach)});")
            continue
        if cls == "BP_InteractObject_Rabbit_C":
            actor_class = "InteractActorClass::Rabbit"
        elif cls == "BP_InteractObjectReward_C":
            actor_class = "InteractActorClass::Reward"
        else:
            actor_class = "InteractActorClass::Unknown"
        da_props = interact_by_name.get(da, {})
        default_enabled = bool(da_props.get("bIsEnabled", True))
        merged_appear = strip_enum(da_props.get("AppearOn", "")) or appear_on
        if is_rabbit:
            script = "CS_Search_Rabbit"
        else:
            script = asset_name(da_props.get("Script"))
        add("  {")
        add("    InteractSpotDef s;")
        add(f"    s.spot_short = {cpp_str(spot)};")
        add(f"    s.actor_name = {cpp_str(name)};")
        add(f"    s.asset_name = {cpp_str(da)};")
        add(f"    s.script = {cpp_str(script)};")
        add(f"    s.actor_class = {actor_class};")
        add(f"    s.is_rabbit = {cpp_bool(is_rabbit)};")
        add(f"    s.has_data_asset = {cpp_bool(bool(da))};")
        add(f"    s.default_enabled = {cpp_bool(default_enabled)};")
        add(f"    s.appear_on = {cpp_str(merged_appear)};")
        add(f"    s.can_interact_when_lose = {cpp_bool(can_lose)};")
        add(f"    s.inside_fam_room = {cpp_bool(inside)};")
        add(f"    s.only_from_front = {cpp_bool(only_front)};")
        add(f"    s.front_yaw_offset = {cpp_num(yaw, '0.0')};")
        add(f"    s.show_hint_outline_without_aura = {cpp_bool(hint)};")
        add(f"    s.required_key_item = {cpp_str(req_key)};")
        add(f"    s.focusing_text = {cpp_str(focusing)};")
        add(f"    s.action_text = {cpp_str(action)};")
        add(f"    s.action_text_while_fam_in_room = {cpp_str(action_while)};")
        add("    catalog.spots.push_back(s);")
        add("  }")
    add("")

    # ---- Key items (3) ----
    add("  // ---- Key items (3) ----")
    add("  catalog.key_items.clear();")
    for a in keys_raw["assets"]:
        p = a["properties"]
        add("  {")
        add("    KeyItemDef k;")
        add(f"    k.asset_name = {cpp_str(a['name'])};")
        add(f"    k.key_item_id = {cpp_str(p.get('KeyItemID', ''))};")
        add(f"    k.name_key = {cpp_str(text_key(p.get('KeyItemName')))};")
        add(f"    k.description_key = {cpp_str(text_key(p.get('Description')))};")
        add(f"    k.display_spot = {cpp_str(spot_short(p.get('DisplaySpotID', '')))};")
        add(f"    k.has_icon = {cpp_bool(bool(asset_name(p.get('Icon'))))};")
        unlock = [asset_id(x) for x in p.get("UnlockDrinksOnFirstGrant", [])]
        add(f"    k.unlock_drinks_on_first_grant = {cpp_int_list(unlock)};")
        add(f"    k.grant_on_fam_defeated_by_skill = {asset_id(p.get('GrantOnFamDefeatedBy'))};")
        add("    catalog.key_items.push_back(k);")
        add("  }")
    add("")

    # ---- Tips (17) ----
    add("  // ---- DA_Tips entries (17) ----")
    add("  catalog.tips.clear();")
    tips_props = tips_raw["assets"][0]["properties"]
    for e in tips_props.get("Entries", []):
        add("  {")
        add("    TipDef t;")
        add(f"    t.id = {cpp_str(e.get('ID', ''))};")
        add(f"    t.text_key = {cpp_str(e.get('TextKey', ''))};")
        tt = e.get("TextTable")
        add(f"    t.text_table = {cpp_str('' if tt in (None, 'None') else tt)};")
        add(f"    t.override_list_text = {cpp_bool(bool(e.get('bOverrideListText', False)))};")
        add("    catalog.tips.push_back(t);")
        add("  }")
    add("")

    # ---- Souls (54) ----
    add("  // ---- Souls (54 DA_Soul_* DataAssets) ----")
    add("  catalog.souls.clear();")
    for a in souls_raw["assets"]:
        p = a["properties"]
        category = strip_enum(p.get("Category", ""))
        if not category:
            if a["name"].startswith("DA_Soul_Common_"):
                category = "Common"
            elif a["name"].startswith("DA_Soul_Special_"):
                category = "Special"
            elif a["name"].startswith("DA_Soul_Unique_"):
                category = "Unique"
        cat_enum = {
            "Common": "SoulCategory::Common",
            "Special": "SoulCategory::Special",
            "Unique": "SoulCategory::Unique",
        }.get(category, "SoulCategory::Unknown")
        add("  {")
        add("    SoulDef s;")
        add(f"    s.asset_name = {cpp_str(a['name'])};")
        add(f"    s.soul_id = {cpp_str(p.get('SoulID', ''))};")
        add(f"    s.category = {cat_enum};")
        add(f"    s.name_key = {cpp_str(text_key(p.get('SoulName')))};")
        add(f"    s.description_main_key = {cpp_str(text_key(p.get('DescriptionMain')))};")
        add(f"    s.description_sub_key = {cpp_str(text_key(p.get('DescriptionSub')))};")
        add(f"    s.accept_description_key = {cpp_str(text_key(p.get('AcceptDescription')))};")
        has_coin = "RequiredCoin" in p and p.get("RequiredCoin") is not None
        add(f"    s.has_required_coin = {cpp_bool(has_coin)};")
        add(f"    s.required_coin = {cpp_num(p.get('RequiredCoin'), '0')};")
        add(f"    s.guaranteed = {cpp_bool(bool(p.get('bGuaranteedWhenAvailable', False)))};")
        add(f"    s.draw_weight = {cpp_num(p.get('DrawWeight'), '0')};")
        add(f"    s.draw_series_id = {cpp_str(p.get('DrawSeriesID', ''))};")
        add(f"    s.appear_on = {cpp_str(strip_enum(p.get('AppearOn', '')))};")
        spots = [spot_short(x) for x in p.get("FixedSpotCandidates", [])]
        add(f"    s.fixed_spots = {cpp_str_list(spots)};")
        cond = p.get("AppearCondition") or {}
        if cond:
            add("    s.appear_condition.present = true;")
            add(f"    s.appear_condition.min_game_level = {cpp_num(cond.get('MinGameLevel'), '0')};")
            allowed = [int(x) for x in cond.get("AllowedGameLevels", [])]
            add(f"    s.appear_condition.allowed_game_levels = {{{', '.join(str(x) for x in allowed)}}};")
            add(f"    s.appear_condition.required_level_win_count = {cpp_num(cond.get('RequiredLevelWinCount'), '0')};")
            req_souls = cond.get("RequiredSoulIDs", [])
            add(f"    s.appear_condition.required_soul_ids = {cpp_str_list(req_souls)};")
            add(f"    s.appear_condition.required_unlocked_special_drink_count = {cpp_num(cond.get('RequiredUnlockedSpecialDrinkCount'), '0')};")
            add(f"    s.appear_condition.required_tip_id = {cpp_str(cond.get('RequiredTipID', ''))};")
        acq = p.get("AcquireEffect") or {}
        if acq:
            add("    s.acquire_effect.present = true;")
            grant_keys = [key_asset_to_id.get(asset_name(x), asset_name(x)) for x in acq.get("GrantKeyItems", [])]
            add(f"    s.acquire_effect.grant_key_items = {cpp_str_list(grant_keys)};")
            unlock = [asset_id(x) for x in acq.get("UnlockDrinks", [])]
            add(f"    s.acquire_effect.unlock_drinks = {cpp_int_list(unlock)};")
            rank_skills = [asset_id(x) for x in acq.get("RankUpSkillItems", [])]
            add(f"    s.acquire_effect.rank_up_skill_items = {cpp_int_list(rank_skills)};")
            add(f"    s.acquire_effect.rank_up_to = {cpp_num(acq.get('RankUpTo'), '0')};")
        add(f"    s.acquire_script = {cpp_str(asset_name(p.get('AcquireScript')))};")
        passive = p.get("PassiveEffect") or {}
        if passive:
            add("    s.passive_effect.present = true;")
            add(f"    s.passive_effect.alcohol_max_bonus = {cpp_num(passive.get('AlcoholMaxBonus'), '0')};")
            add(f"    s.passive_effect.hand_limit_bonus = {cpp_num(passive.get('HandLimitBonus'), '0')};")
            add(f"    s.passive_effect.free_change_count_bonus = {cpp_num(passive.get('FreeChangeCountBonus'), '0')};")
        nre = p.get("NextRoundEffect") or {}
        if nre:
            add("    s.next_round_effect.present = true;")
            add(f"    s.next_round_effect.required_alcohol_offset = {cpp_num(nre.get('RequiredAlcoholOffset'), '0')};")
            add(f"    s.next_round_effect.alcohol_max_bonus = {cpp_num(nre.get('AlcoholMaxBonus'), '0')};")
            has_coin_mult = "CoinGainedMultiplier" in nre and nre.get("CoinGainedMultiplier") is not None
            add(f"    s.next_round_effect.has_coin_gained_multiplier = {cpp_bool(has_coin_mult)};")
            add(f"    s.next_round_effect.coin_gained_multiplier = {cpp_num(nre.get('CoinGainedMultiplier'), '0.0')};")
            add(f"    s.next_round_effect.free_change_count_bonus = {cpp_num(nre.get('FreeChangeCountBonus'), '0')};")
            add(f"    s.next_round_effect.draw_skill_item_count = {cpp_num(nre.get('DrawSkillItemCount'), '0')};")
            for cand in nre.get("DrawSkillItemCandidates", []) or []:
                add("    {")
                add("      WeightedSkillCandidate c;")
                add(f"      c.skill_id = {asset_id(cand.get('SkillItem'))};")
                add(f"      c.weight = {cpp_num(cand.get('Weight'), '0')};")
                add("      s.next_round_effect.draw_skill_item_candidates.push_back(c);")
                add("    }")
            for boost in nre.get("SpecialDrinkRateBoosts", []) or []:
                add("    {")
                add("      SpecialDrinkRateBoost b;")
                add(f"      b.drink_id = {asset_id(boost.get('Drink'))};")
                add(f"      b.multiplier = {cpp_num(boost.get('RateMultiplier'), '1.0')};")
                add("      s.next_round_effect.special_drink_rate_boosts.push_back(b);")
                add("    }")
        add(f"    s.accept_text_key = {cpp_str(text_key(p.get('ChoiceAcceptText')))};")
        add(f"    s.reject_text_key = {cpp_str(text_key(p.get('ChoiceRejectText')))};")
        add("    catalog.souls.push_back(s);")
        add("  }")
    add("")

    # ---- IMC_Search (b10 + recovered U07 modifier parameters) ----
    add("  // ---- IMC_Search (b10: 15 mappings; all InheritSettingsFromAction; U07 recovered modifier params) ----")
    add("  catalog.input_mappings.clear();")
    for action, key, mods, triggers, inherit in B10_IMC_SEARCH:
        add("  {")
        add("    InputMappingDef m;")
        add(f"    m.action = {cpp_str(action)};")
        add(f"    m.key = {cpp_str(key)};")
        add(f"    m.modifiers = {cpp_str_list([name for name, _ in mods])};")
        add(f"    m.triggers = {cpp_str_list(triggers)};")
        add(f"    m.inherit_settings = {cpp_bool(inherit)};")
        for _, params in mods:
            kind = params["kind"]
            add("    {")
            add("      InputModifierDef md;")
            add(f"      md.kind = InputModifierKind::{kind};")
            if kind == "DeadZone":
                add(f"      md.dead_zone_lower = {cpp_num(params['lower'])}f;")
                add(f"      md.dead_zone_upper = {cpp_num(params['upper'])}f;")
                add(f"      md.dead_zone_type = static_cast<std::uint8_t>({int(params['type'])});")
            elif kind == "Scalar":
                add(f"      md.scalar_x = {cpp_num(params['x'])};")
                add(f"      md.scalar_y = {cpp_num(params['y'])};")
                add(f"      md.scalar_z = {cpp_num(params['z'])};")
            elif kind == "SwizzleAxis":
                add(f"      md.swizzle_order = static_cast<std::uint8_t>({int(params['order'])});")
            elif kind == "Negate":
                add(f"      md.negate_x = {cpp_bool(params['bx'])};")
                add(f"      md.negate_y = {cpp_bool(params['by'])};")
                add(f"      md.negate_z = {cpp_bool(params['bz'])};")
            elif kind == "LookSettings":
                add(f"      md.look_device = static_cast<std::uint8_t>({int(params['device'])});")
            add("      m.modifier_defs.push_back(md);")
            add("    }")
        add("    catalog.input_mappings.push_back(m);")
        add("  }")
    add("")

    # ---- Targeting preset (b10) ----
    add("  // ---- DT_TargetPreset_Interact (b10) ----")
    add("  catalog.targeting = TargetingPresetDef{};")
    add('  catalog.targeting.package = "/Game/Bacchus/Gameplay/Search/Player/Ability/DT_TargetPreset_Interact";')
    add('  catalog.targeting.trace_type = "Sphere";')
    add('  catalog.targeting.trace_channel = "TraceTypeQuery3";')
    add('  catalog.targeting.collision_profile = "NoCollision";')
    add("  catalog.targeting.trace_radius = 5.0;")
    add("  catalog.targeting.trace_length = 100.0;")
    add("  catalog.targeting.source_offset[0] = 0.0;")
    add("  catalog.targeting.source_offset[1] = 0.0;")
    add("  catalog.targeting.source_offset[2] = 80.0;")
    add("  catalog.targeting.complex_trace = true;")
    add("  catalog.targeting.ignore_source_actor = true;")
    add("  catalog.targeting.occluded_source_offset[0] = 0.0;")
    add("  catalog.targeting.occluded_source_offset[1] = 0.0;")
    add("  catalog.targeting.occluded_source_offset[2] = 80.0;")
    add('  catalog.targeting.actor_class_filters = {"/Game/Bacchus/Gameplay/Search/InteractObject/BP_InteractObjectReward", "/Game/Bacchus/Gameplay/Search/Rabbit/BP_InteractObject_Rabbit"};')
    add('  catalog.targeting.task_order = {"TargetingSelectionTask_Trace", "TargetingFilterTask_ActorClass", "BCS_TargetingFilterTask_InteractSide", "BCS_TargetingFilterTask_Occluded", "TargetingFilterTask_SortByDistance"};')
    add("  catalog.targeting.sort_by_distance = true;")
    add("  catalog.targeting.has_interact_side_filter = true;")
    add("")

    # ---- Player defaults (b10 + recovered Data_PlayerSearch U13) ----
    add("  // ---- BP_Player_Search defaults + recovered Data_PlayerSearch values (U13) ----")
    add("  catalog.player = PlayerSearchDefaults{};")
    add("  catalog.player.max_walk_speed = 105.0;")
    add("  catalog.player.move_speed = 280.0;")
    add("  catalog.player.camera_rotation_speed_rate = 1.5;")
    add("  catalog.player.capsule_half_height = 90.0;")
    add("  catalog.player.camera_relative_z = 65.0;")
    add("  catalog.player.spotlight_outer_cone_angle = 30.0;")
    add("  catalog.player.spotlight_attenuation_radius = 500.0;")
    add("  catalog.player.spotlight_intensity = 0.0;")
    add("  catalog.player.is_won_cdo = true;")
    add("  catalog.player.data_move_speed_known = true;")
    add("  catalog.player.data_camera_rotation_speed_rate_known = true;")
    add('  catalog.player.ui_class = "WB_SearchMode";')
    add('  catalog.player.data_asset = "Data_PlayerSearch";')
    add("")

    add("  // ---- b10 search event scripts (27) and limitations (8) ----")
    add(f"  catalog.search_event_scripts = {cpp_str_list(B10_SCRIPT_NAMES)};")
    add(f"  catalog.limitations = {cpp_str_list(B10_LIMITATIONS)};")
    add("}")
    add("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify generated file is up to date")
    args = parser.parse_args()
    try:
        text = generate()
    except Exception as exc:  # noqa: BLE001 - report any invalid input as exit 1
        print(f"error: failed to generate search_collection_data.inc: {exc}", file=sys.stderr)
        return 1
    if args.check:
        if not OUT.exists():
            print(f"stale: {OUT} does not exist", file=sys.stderr)
            return 1
        current = OUT.read_text(encoding="utf-8")
        if current != text:
            print(f"stale: {OUT} is out of date; re-run the generator", file=sys.stderr)
            return 1
        print(f"ok: {OUT.relative_to(ROOT)} is up to date ({len(text)} bytes)")
        return 0
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT)} ({len(text)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
