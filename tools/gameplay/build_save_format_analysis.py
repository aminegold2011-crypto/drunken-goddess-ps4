#!/usr/bin/env python3
"""Build analysis/gameplay/save_format_recovered.json deterministically.

Task p12 (agent-52).  Every value is derived from the recovered codec
(tools/gameplay/bcs_save_codec.py) and the pinned vector manifest
(tests/gameplay/save_vectors/manifest.json); the JSON is validated against
schemas/gameplay/save_format_recovered.schema.json.

Usage (from repo root)::

    python tools/gameplay/build_save_format_analysis.py --write
    python tools/gameplay/build_save_format_analysis.py --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bcs_save_codec as C  # noqa: E402
import gen_save_vectors as G  # noqa: E402

REPO_ROOT = HERE.parent.parent
OUT_PATH = REPO_ROOT / "analysis" / "gameplay" / "save_format_recovered.json"
SCHEMA_REL = "../../schemas/gameplay/save_format_recovered.schema.json"

ORIGINAL_EXE_SIZE = 151393064
ORIGINAL_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"


def _default_json(desc: tuple, default):
    if isinstance(default, C.StructValue):
        return {"struct_default_of": desc[1]}
    if isinstance(default, dict):
        return default
    if isinstance(default, list):
        return default
    if isinstance(default, tuple):
        return list(default)
    return default


def _field_row(schema: C.StructSchema, index: int):
    name, desc, default = schema.fields[index]
    row = {
        "index": index,
        "name": name,
        "type": desc_to_json(desc),
        "type_tree": desc_tree_to_json(C.desc_sig(desc)),
        "default": _default_json(desc, default),
    }
    if schema.name == "BCS_GameUserSettings":
        row["observed_in_ini"] = name in C.INI_OBSERVED_KEYS
        row["ini_gvas_only"] = name in C.INI_GVAS_ONLY_KEYS
    return row


def desc_tree_to_json(sig: tuple) -> dict:
    name, children = sig
    out = {"type": name}
    if children:
        out["children"] = [desc_tree_to_json(c) for c in children]
    return out


def desc_to_json(desc: tuple):
    kind = desc[0]
    scalar = {
        "int": "Int",
        "uint32": "UInt32",
        "int64": "Int64",
        "uint64": "UInt64",
        "float": "Float",
        "double": "Double",
        "bool": "Bool",
        "str": "Str",
        "name": "Name",
        "datetime": "DateTime",
        "intpoint": "IntPoint",
    }
    if kind in scalar:
        return scalar[kind]
    if kind == "enum":
        return {"enum": desc[1]}
    if kind == "struct":
        return {"struct": desc[1]}
    if kind == "array":
        return {"array": desc_to_json(desc[1])}
    if kind == "map":
        return {"map": [desc_to_json(desc[1]), desc_to_json(desc[2])]}
    raise ValueError(desc)


def _schema_block(schema: C.StructSchema, *, slot: str | None = None, note: str | None = None) -> dict:
    block = {
        "name": schema.name,
        "class_name": schema.class_name,
        "property_count": len(schema.fields),
        "properties": [_field_row(schema, i) for i in range(len(schema.fields))],
    }
    if slot is not None:
        block["slot"] = slot
    if note is not None:
        block["note"] = note
    return block


def build_analysis() -> dict:
    manifest = json.loads(G.manifest_bytes(G.build_manifest(G.build_vectors())).decode("utf-8"))

    header_layout = [
        {"offset": 0x000, "size": 4, "field": "magic", "type": "char[4]", "value": "GVAS",
         "wire_le_dword": "0x53415647",
         "evidence": "loader compare at 0x142890283 against 0x53415647; default capture bytes 47 56 41 53"},
        {"offset": 0x004, "size": 4, "field": "FileVersion", "type": "i32", "value": 3,
         "evidence": "loader reads i32 then cmp <3 at 0x1428902f1; writer sets 3 in 0x14289ad60"},
        {"offset": 0x008, "size": 4, "field": "UE4Version", "type": "i32", "value": 522,
         "evidence": "FPackageFileVersion read at 0x142890301 (helper 0x1412a15c0); default capture 0x20a"},
        {"offset": 0x00C, "size": 4, "field": "UE5Version", "type": "i32", "value": 1018,
         "evidence": "same pair read; default capture 0x3fa; loader virtual [rax+0x100]/[rax+0x110] at 0x142890394/0x1428903a7"},
        {"offset": 0x010, "size": 2, "field": "EngineMajor", "type": "u16", "value": 5,
         "evidence": "FEngineVersion serializer helper 0x1412a1690; default capture"},
        {"offset": 0x012, "size": 2, "field": "EngineMinor", "type": "u16", "value": 8,
         "evidence": "0x1412a1690; default capture"},
        {"offset": 0x014, "size": 2, "field": "EnginePatch", "type": "u16", "value": 4,
         "evidence": "0x1412a1690; default capture"},
        {"offset": 0x016, "size": 4, "field": "EngineChangelist", "type": "u32", "value": 58902052,
         "evidence": "0x1412a1690; default capture little-endian 24 c6 82 03"},
        {"offset": 0x01A, "size": 22, "field": "EngineBranch", "type": "FString",
         "value": "++UE5+Release-5.8", "length_prefix": 18,
         "evidence": "FEngineVersion branch FString; 4+18 bytes ends at 0x030"},
        {"offset": 0x030, "size": 4, "field": "CustomVersionFormat", "type": "i32", "value": 3,
         "evidence": "header serializer 0x1428a2480 stores i32 at struct+0x30; writer sets 3; loader reads i32 at 0x1428903c5.. and passes low byte to 0x1412fb1f0"},
        {"offset": 0x034, "size": 4, "field": "CustomVersionCount", "type": "i32", "value": 83,
         "evidence": "FCustomVersionContainer serializer 0x1412fb1f0; writer fills table via 0x1412f8110"},
        {"offset": 0x038, "size": 1660, "field": "CustomVersions", "type": "CustomVersion[83]",
         "entry_size": 20, "entry_layout": "16 raw GUID bytes + i32 version",
         "value": "see custom_versions", "ends": "0x6B4",
         "evidence": "83 * 20 bytes; every captured default save carries the identical table"},
        {"offset": 0x6B4, "size": 33, "field": "SaveGameClassName", "type": "FString",
         "value": "/Script/Bacchus.BCS_SaveGame", "length_prefix": 29,
         "variants": {
             "/Script/Bacchus.BCS_SaveGame": {"length_prefix": 29, "wire_bytes": 33},
             "/Script/Bacchus.BCS_SystemSaveGame": {"length_prefix": 35, "wire_bytes": 39},
             "/Script/Bacchus.BCS_GameUserSettings": {"length_prefix": 37, "wire_bytes": 41},
         },
         "evidence": "loader class FString read at 0x142890426 (0x14115fda0); wrong class rejected by original probe h_badclass"},
        {"offset": 0x6D5, "size": 1, "field": "PostClassLeadingByte", "type": "u8", "value": 0,
         "confidence": "bytes confirmed / semantics hypothesis",
         "evidence": "present as 0x00 in every captured writer output; preserved verbatim (not assumed)"},
        {"offset": 0x6D6, "size": "variable", "field": "Properties", "type": "TaggedPropertyList",
         "value": "zero properties for class-default saves",
         "evidence": "tagged property grammar; see property_grammar"},
        {"offset": 0x6D6, "size": 9, "field": "PropertyListTerminator", "type": "FString",
         "value": "None", "wire_hex": "050000004e6f6e6500",
         "evidence": "captured bytes; loader property loop"},
        {"offset": 0x6DF, "size": 4, "field": "Trailer", "type": "u8[4]", "value": "00000000",
         "evidence": "present after the None terminator in every captured save; preserved verbatim; semantics not decoded"},
        {"offset": 0x6E3, "size": 0, "field": "EndOfDefaultSave", "type": "-", "value": 1763,
         "evidence": "0x38 + 83*20 = 0x6B4; +33 = 0x6D5; +1 = 0x6D6; +9 = 0x6DF; +4 = 0x6E3 = 1763"},
    ]

    custom_versions = [
        {"index": i, "guid": guid, "version": ver}
        for i, (guid, ver) in enumerate(C.CUSTOM_VERSIONS)
    ]

    property_kinds = [
        {"kind": "IntProperty", "type_tree": {"type": "IntProperty"}, "payload": "i32",
         "tag_byte": "0x00", "used_by_bcs": True, "confidence": "confirmed"},
        {"kind": "UInt32Property", "type_tree": {"type": "UInt32Property"}, "payload": "u32",
         "tag_byte": "0x00", "used_by_bcs": False, "confidence": "generic UE support; synthetic test only"},
        {"kind": "Int64Property", "type_tree": {"type": "Int64Property"}, "payload": "i64",
         "tag_byte": "0x00", "used_by_bcs": False, "confidence": "generic UE support; synthetic test only"},
        {"kind": "UInt64Property", "type_tree": {"type": "UInt64Property"}, "payload": "u64",
         "tag_byte": "0x00", "used_by_bcs": False, "confidence": "generic UE support; synthetic test only"},
        {"kind": "FloatProperty", "type_tree": {"type": "FloatProperty"}, "payload": "f32",
         "tag_byte": "0x00", "used_by_bcs": True, "used_by": ["BCS_GameUserSettings.DialogueTextSpeedScale"],
         "confidence": "confirmed (reflected type + typed vector)"},
        {"kind": "DoubleProperty", "type_tree": {"type": "DoubleProperty"}, "payload": "f64",
         "tag_byte": "0x00", "used_by_bcs": False, "confidence": "generic UE support; synthetic test only"},
        {"kind": "BoolProperty", "type_tree": {"type": "BoolProperty"}, "payload": "none (size 0)",
         "tag_byte": "0x10 true / 0x00 false", "used_by_bcs": True, "confidence": "confirmed"},
        {"kind": "StrProperty", "type_tree": {"type": "StrProperty"}, "payload": "FString",
         "tag_byte": "0x00", "used_by_bcs": True, "used_by": ["BCS_SystemSaveGame.CultureName"],
         "confidence": "confirmed"},
        {"kind": "NameProperty", "type_tree": {"type": "NameProperty"}, "payload": "FString",
         "tag_byte": "0x00", "used_by_bcs": True, "confidence": "confirmed"},
        {"kind": "EnumProperty",
         "type_tree": {"type": "EnumProperty", "children": [
             {"type": "EBCS_Difficulty", "children": [{"type": "/Script/Bacchus"}]},
             {"type": "ByteProperty"}]},
         "payload": "FString 'EnumName::Member'", "tag_byte": "0x00", "used_by_bcs": True,
         "confidence": "confirmed (capture Difficulty=Hard; enum TypeTree child order)"},
        {"kind": "StructProperty/DateTime",
         "type_tree": {"type": "StructProperty", "children": [
             {"type": "DateTime", "children": [{"type": "/Script/CoreUObject"}]}]},
         "payload": "u64 ticks (FDateTime)", "tag_byte": "0x08", "used_by_bcs": True,
         "confidence": "confirmed"},
        {"kind": "StructProperty/IntPoint",
         "type_tree": {"type": "StructProperty", "children": [
             {"type": "IntPoint", "children": [{"type": "/Script/CoreUObject"}]}]},
         "payload": "two i32 (X, Y)", "tag_byte": "0x08", "used_by_bcs": True,
         "confidence": "confirmed type tree + tag; BCS use from reflected mappings (synthetic vector)"},
        {"kind": "StructProperty/BCS_SearchSaveState",
         "type_tree": {"type": "StructProperty", "children": [
             {"type": "BCS_SearchSaveState", "children": [{"type": "/Script/Bacchus"}]}]},
         "payload": "nested tagged property list + FString 'None'", "tag_byte": "0x00",
         "used_by_bcs": True, "confidence": "confirmed (capture)"},
        {"kind": "ArrayProperty",
         "type_tree": {"type": "ArrayProperty", "children": ["element TypeTree"]},
         "payload": "i32 count + elements; scalar elements untagged; StructProperty elements are tagged lists each ending 'None'",
         "tag_byte": "0x00", "used_by_bcs": True,
         "confidence": "confirmed (UnlockedDrinkIDs, AcquiredTipIDs, SoulAssignments)"},
        {"kind": "MapProperty",
         "type_tree": {"type": "MapProperty", "children": ["key TypeTree", "value TypeTree"]},
         "payload": "i32 field0 (always 0 in captures; interpreted as removed-key count, hypothesis) + i32 count + count*(key,value)",
         "tag_byte": "0x00", "used_by_bcs": True,
         "confidence": "bytes confirmed; field0 semantic name probable/hypothesis; non-zero field0 refused by codec"},
    ]

    schemas = {
        "BCS_SaveGame": _schema_block(
            C.SCHEMA_SAVEGAME, slot="GameData",
            note="Default CDO omits all 46 fields on the wire. Non-default scalars/bools/enums/"
                 "DateTime/structs are emitted in schema order; empty arrays/maps omitted; "
                 "array-of-struct elements emit every field; map insertion order preserved."),
        "BCS_SearchSaveState": _schema_block(
            C.SCHEMA_SEARCH_STATE,
            note="Nested struct of BCS_SaveGame.SearchState. Default bWin is true (CDO probe 34 "
                 "bytes 00 01). Emitted (with its 'None' terminator) only when non-default."),
        "BCS_SearchSavedSoulAssignment": _schema_block(
            C.STRUCT_SCHEMAS["BCS_SearchSavedSoulAssignment"],
            note="Array element of SearchState.SoulAssignments; element writer emits all fields."),
        "BCS_SearchSavedRabbitAssignment": _schema_block(
            C.STRUCT_SCHEMAS["BCS_SearchSavedRabbitAssignment"],
            note="Array element of SearchState.RabbitAssignments; element writer emits all fields."),
        "BCS_SystemSaveGame": _schema_block(
            C.SCHEMA_SYSTEM, slot="SystemData",
            note="Default file is 1769 bytes (class name 6 bytes longer than BCS_SaveGame)."),
        "BCS_GameUserSettings": _schema_block(
            C.SCHEMA_SETTINGS,
            note="GVAS view of the settings object (18 reflected properties incl. inherited). "
                 "On-disk Windows settings are the INI document; the two GVAS-only fields "
                 "(DialogueTextSpeedScale, bDialogueIgnoreUserTextSpeed) are not observed in "
                 "captured INI files and are only updated when already present."),
    }

    policy_rows = [
        {"situation": "magic != 'GVAS'", "original_loader": "rejects (probe31 g_badmagic)",
         "strict_host": "INVALID_ENVELOPE", "tolerant_host": "INVALID_ENVELOPE"},
        {"situation": "input shorter than 4 magic bytes", "original_loader": "not probed",
         "strict_host": "INVALID_ENVELOPE", "tolerant_host": "INVALID_ENVELOPE"},
        {"situation": "FileVersion < 3 (e.g. 2)",
         "original_loader": "rejects (probe31 d_ver2); loader takes a legacy branch at 0x1428902f1",
         "strict_host": "UNSUPPORTED_VERSION", "tolerant_host": "UNSUPPORTED_VERSION"},
        {"situation": "FileVersion > 3 (e.g. 4)",
         "original_loader": "tolerates (probe31 c_ver4); loader has no upper bound",
         "strict_host": "UNSUPPORTED_VERSION (exact 3 required)",
         "tolerant_host": "accepts and parses with the v3 layout (no upper bound)"},
        {"situation": "UE4Version < 522 or UE5Version < 1018", "original_loader": "not probed lower",
         "strict_host": "UNSUPPORTED_VERSION", "tolerant_host": "accepted (no floor check)"},
        {"situation": "UE4Version 523 / UE5Version 1019", "original_loader": "tolerates",
         "strict_host": "accepted (>= thresholds)", "tolerant_host": "accepted"},
        {"situation": "CustomVersionFormat != 3", "original_loader": "not probed; loader passes low byte to 0x1412fb1f0",
         "strict_host": "UNSUPPORTED_VERSION", "tolerant_host": "UNSUPPORTED_VERSION"},
        {"situation": "CustomVersionCount negative / >4096 / table truncated",
         "original_loader": "loader guards bounds", "strict_host": "PARSE_ERROR", "tolerant_host": "PARSE_ERROR"},
        {"situation": "FileVersion=3 with any bounded custom version list (0..N entries)",
         "original_loader": "not individually probed", "strict_host": "accepted", "tolerant_host": "accepted"},
        {"situation": "wrong class name for typed schema", "original_loader": "rejects (probe31 h_badclass)",
         "strict_host": "KIND_MISMATCH", "tolerant_host": "KIND_MISMATCH"},
        {"situation": "truncated header/body/trailer", "original_loader": "rejects (probe31 j_truncated)",
         "strict_host": "PARSE_ERROR", "tolerant_host": "PARSE_ERROR"},
        {"situation": "extra bytes after the 4-byte trailer", "original_loader": "not probed",
         "strict_host": "PARSE_ERROR", "tolerant_host": "PARSE_ERROR"},
        {"situation": "declared property size negative / beyond payload bounds",
         "original_loader": "loader guards", "strict_host": "PARSE_ERROR", "tolerant_host": "PARSE_ERROR"},
        {"situation": "array/map count negative or beyond remaining bytes",
         "original_loader": "loader guards", "strict_host": "PARSE_ERROR", "tolerant_host": "PARSE_ERROR"},
        {"situation": "duplicate property name in a property list", "original_loader": "not probed",
         "strict_host": "PARSE_ERROR", "tolerant_host": "PARSE_ERROR"},
        {"situation": "known property with wrong TypeTree", "original_loader": "not probed",
         "strict_host": "KIND_MISMATCH", "tolerant_host": "KIND_MISMATCH"},
        {"situation": "unknown property name (known or unknown TypeTree)", "original_loader": "game logic would ignore it",
         "strict_host": "preserved verbatim + reported in unknown_fields",
         "tolerant_host": "preserved verbatim + reported in unknown_fields"},
        {"situation": "unknown enum member, sentinel EBCS_MAX, or missing 'Enum::' prefix",
         "original_loader": "not probed", "strict_host": "VALIDATION_FAILED", "tolerant_host": "VALIDATION_FAILED"},
        {"situation": "SaveDataVersion > 3 (e.g. 4, live 19)",
         "original_loader": "no probed refusal; live original writer emits GameData SaveDataVersion=19 and SystemData=1 (agent-39 captures, re-verified by fix10 agents 33/43)",
         "strict_host": "accepted, value preserved verbatim on re-save",
         "tolerant_host": "accepted, value preserved verbatim on re-save"},
        {"situation": "SaveDataVersion < 0", "original_loader": "not probed",
         "strict_host": "VALIDATION_FAILED (host sanity check)", "tolerant_host": "VALIDATION_FAILED (host sanity check)"},
        {"situation": "map first i32 (removed-key count) != 0", "original_loader": "not probed",
         "strict_host": "PARSE_ERROR (layout not recovered)", "tolerant_host": "PARSE_ERROR"},
        {"situation": "duplicate map key", "original_loader": "not probed",
         "strict_host": "PARSE_ERROR", "tolerant_host": "PARSE_ERROR"},
        {"situation": "Bool payload non-empty or tag not 0x00/0x10", "original_loader": "not probed",
         "strict_host": "PARSE_ERROR", "tolerant_host": "PARSE_ERROR"},
        {"situation": "DateTime/IntPoint tag != 0x08 or scalar tag != 0x00", "original_loader": "not probed",
         "strict_host": "PARSE_ERROR", "tolerant_host": "PARSE_ERROR"},
        {"situation": "trailing bytes inside struct/array/map payload", "original_loader": "not probed",
         "strict_host": "PARSE_ERROR", "tolerant_host": "PARSE_ERROR"},
        {"situation": "non-finite float/double, bool where int expected, int out of range",
         "original_loader": "not probed", "strict_host": "VALIDATION_FAILED", "tolerant_host": "VALIDATION_FAILED"},
    ]

    exe_anchors = [
        {"va": "0x142890130", "name": "LoadGameFromMemory / GVAS loader core",
         "role": "Reads magic, FileVersion, UE4/UE5 package versions, FEngineVersion, custom-version "
                 "format byte + container, save class FString, then deserializes the object.",
         "p12_evidence": "disassembled: magic compare 0x142890283 (0x53415647); FileVersion <3 branch "
                         "0x1428902f1; FPackageFileVersion at 0x142890301/0x142890382; FEngineVersion "
                         "0x1428903a7 via 0x1412a1690; custom-format i32 read 0x1428903b4.. and "
                         "0x1412fb1f0 call 0x142890412; class FString 0x142890426 via 0x14115fda0.",
         "confidence": "confirmed"},
        {"va": "0x1428a2480", "name": "FSaveGameHeader FArchive serializer (read/write)",
         "role": "Bidirectional header serializer: tag u32, FileVersion i32, UE4/UE5 i32 pair, "
                 "FEngineVersion, CustomVersionFormat i32, FCustomVersionContainer, class FString.",
         "p12_evidence": "disassembled; in-memory header field offsets +0x00/+0x04/+0x08/+0x0c/"
                         "+0x10/+0x30/+0x38/+0x48; called from writer 0x14289ad60 at 0x14289aea1.",
         "confidence": "confirmed"},
        {"va": "0x14289ad60", "name": "SaveGameToMemory core",
         "role": "Builds FMemoryWriter-style archive (ctor 0x1412ec0f0, vtable 0x1469449f0), fills "
                 "header magic 0x53415647, FileVersion 3, engine version 5.8.4 CL 58902052, branch "
                 "++UE5+Release-5.8, format 3, 83 custom versions, class FString; calls 0x1428a2480; "
                 "then serializes the object via [vtable+0xc8].",
         "p12_evidence": "disassembled; constants match default capture bytes.",
         "confidence": "confirmed"},
        {"va": "0x1412a15c0", "name": "FPackageFileVersion serializer",
         "role": "Reads/writes the UE4Version+UE5Version i32 pair.", "p12_evidence": "disassembled",
         "confidence": "confirmed"},
        {"va": "0x1412a1690", "name": "FEngineVersion serializer",
         "role": "Reads/writes Major/Minor/Patch u16, Changelist u32, Branch FString.",
         "p12_evidence": "disassembled", "confidence": "confirmed"},
        {"va": "0x1412fb1f0", "name": "FCustomVersionContainer serializer",
         "role": "Reads/writes custom-version array (16 byte GUID + i32 version each).",
         "p12_evidence": "disassembled call targets from loader 0x142890412 and header serializer",
         "confidence": "confirmed"},
        {"va": "0x1413bb4c0", "name": "Custom version format setter / object state init",
         "role": "Stores custom-version format byte at [rdi+0x98]; called with r8b=1 by loader at "
                 "0x142890530 and by writer.",
         "p12_evidence": "disassembled", "confidence": "confirmed"},
        {"va": "0x1428b0590", "name": "SaveGameToSlot",
         "role": "Builds the slot file bytes from the SaveGameToMemory stream; no compression or "
                 "outer envelope (raw GVAS bytes).",
         "p12_evidence": "disassembled; native_functions.jsonl entry; header writer call at 0x1428b07b3",
         "confidence": "confirmed"},
        {"va": "0x1428905b0", "name": "LoadGameFromSlot slot helper",
         "role": "Reads the .sav bytes and feeds the loader; checks magic 0x53415647 at 0x142890768.",
         "p12_evidence": "disassembled", "confidence": "confirmed"},
        {"va": "0x1461b1090", "name": "Active save path builder",
         "role": "Builds %LOCALAPPDATA% + '..' + 'LocalLow' + 'AllianceArts' + "
                 "'PUKEY_GODDESS_SHOT_TRICK' + '<slot>.sav' (format '%s.sav'); invokes legacy scan "
                 "0x1461b0cf0 once at 0x1461b1246 behind a global guard.",
         "p12_evidence": "disassembled; string VAs 0x1474c7a78 LOCALAPPDATA, 0x146939da8 '..', "
                         "0x1474c7ad0 LocalLow, 0x14793b368 AllianceArts, 0x147936a30 "
                         "PUKEY_GODDESS_SHOT_TRICK, 0x147e4d209 '%s.sav'",
         "confidence": "confirmed"},
        {"va": "0x1461b0cf0", "name": "Legacy save scan/migration",
         "role": "Scans %LOCALAPPDATA%/../LocalLow/AllianceArts/DrunkenGoddessReflux/*.sav and "
                 "migrates old saves into the active directory.",
         "p12_evidence": "disassembled; strings 0x147e4d1e0 DrunkenGoddessReflux, 0x14705fad0 '*.sav', "
                         "0x1474c7a78 LOCALAPPDATA, 0x146922a20 '++UE5+Release-5.8'",
         "confidence": "confirmed (migration copy details not re-single-stepped by p12)"},
        {"va": "0x1474c7a78", "name": "String literals (header/paths/settings)",
         "role": "LOCALAPPDATA (0x1474c7a78), '++UE5+Release-5.8' (0x146922a20), "
                 "'GameUserSettings' (0x146956150), '.ini' (0x146955e74), "
                 "'/Script/Engine.GameUserSettings' (0x146eec07f).",
         "p12_evidence": "read from .rdata; 'Saved/Config' and 'Config/Windows' are not contiguous "
                         "in the exe, so the settings path is runtime-composed; its exact value is "
                         "taken from p73 captures (not single-stepped in p12).",
         "confidence": "strings confirmed / settings path from p73 observation"},
    ]

    open_items = [
        {"id": "p12-open-1", "label": "hypothesis",
         "statement": "The single byte after SaveGameClassName (0x00 in every capture) and the "
                      "4-byte trailer after the None terminator are preserved verbatim; their "
                      "semantics are not decoded.",
         "next_probe": "Step the loader object-reader virtual [object vtable] to see whether the "
                       "byte is an object/class serialization flag and whether the trailer is a "
                       "fixed UE writer marker."},
        {"id": "p12-open-2", "label": "hypothesis",
         "statement": "Map payload first i32 is written as 0 in all captured maps; named "
                      "'removed-key count' by analogy with UE map serialization. Non-zero values "
                      "are refused by the codec.",
         "next_probe": "Craft an original-build map with deletion or inspect the UE 5.8 "
                       "MapProperty serializer called by [vtable+0xc8] to confirm the field name "
                       "and removed-key layout."},
        {"id": "p12-open-3", "label": "hypothesis",
         "statement": "INI enum spelling EBCS_Difficulty_Normal/_Hard and acceptance of '::' and "
                      "bare members are extrapolated from observed EBCS_TextSpeedType_* spelling; "
                      "no original INI with a non-default difficulty was captured.",
         "next_probe": "Write Difficulty=Hard in the original game UI and capture the resulting "
                       "GameUserSettings.ini."},
        {"id": "p12-open-4", "label": "hypothesis",
         "statement": "INI float formatting %.6f (e.g. DialogueTextSpeedScale=0.500000) and "
                      "update-only-if-present behaviour for the two GVAS-only keys are host "
                      "policy inferred from their absence in observed INI captures.",
         "next_probe": "Trigger a settings write in the original build with an INI containing "
                       "these keys and diff the file."},
        {"id": "p12-open-5", "label": "confirmed-with-policy-gap",
         "statement": "Original loader tolerates FileVersion>3 (probe31 v4) with no upper bound; "
                      "p12 strict policy refuses anything but 3 and tolerant policy mirrors the "
                      "unbounded v3 parse. Package-version floor checks (522/1018) are host "
                      "strictness only ('not probed lower' in the original).",
         "next_probe": "Probe UE4Version<522 / UE5Version<1018 against the original loader to "
                       "verify whether it accepts them like >= thresholds."},
        {"id": "p12-open-6", "label": "not-probed",
         "statement": "CustomVersionFormat != 3 and individual custom-version entries are not "
                      "validated by the recovered loader path beyond reading the format byte; "
                      "the host refuses format != 3 and accepts any bounded entry list.",
         "next_probe": "Feed modified format/entry headers to the original loader harness."},
        {"id": "p12-open-7", "label": "unresolved-class",
         "statement": "The ChallengeData slot string is recovered (subsystem +0x408), but p12 "
                      "did not locate a distinct ChallengeData save class in the mappings; it is "
                      "assumed to use the same BCS_SaveGame container until shown otherwise.",
         "next_probe": "Inspect the ChallengeData writer call site and the reflected class of "
                       "the object passed to SaveGameToSlot for that slot."},
        {"id": "p12-open-8", "label": "console-PENDING",
         "statement": "PS4 save root /data/DrunkenGoddessReflux and save_io read/write of these "
                      "bytes are host-tested only (agreed interface with p27/p65).",
         "next_probe": "Run the PS4 persistence layer on hardware and compare GameData.sav/"
                       "SystemData.sav/GameUserSettings.ini byte hashes."},
        {"id": "p12-open-9", "label": "probe-provenance",
         "statement": "Live-probe observations (probe31/32/33/34, usmap property shapes, "
                      "GameUserSettings.ini capture) are cited from p73's committed evidence; "
                      "p12 did not re-run the live Windows probe harness. p12 independently "
                      "verified exe disassembly, default/header bytes, all 14 p73 fixture "
                      "hashes, and regenerated the 11 spec .sav bytes from its own codec.",
         "next_probe": "Re-run the probe harness from a51 artifacts if a disputed probe result "
                       "needs first-hand reproduction."},
    ]

    analysis = {
        "$schema": SCHEMA_REL,
        "format": "dgr-save-format-analysis",
        "version": 1,
        "task": "p12",
        "agent": 52,
        "title": "Drunken Goddess Reflux save/profile/settings format (recovered)",
        "generated_by": "tools/gameplay/build_save_format_analysis.py",
        "confidence_legend": {
            "confirmed": "Observed directly in shipping exe disassembly or bytes captured from "
                         "the original build; for p12: disassembly and committed vector bytes.",
            "probable": "Directly implied by confirmed bytes but the writer branch was not "
                        "single-stepped.",
            "hypothesis": "Plausible extension not observed in the original build; labelled.",
            "policy": "Deliberate host-port rule that may be stricter than the original loader.",
            "console-PENDING": "Host-tested only; awaits PS4 hardware evidence.",
        },
        "original_binary": {
            "path": "C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Binaries\\Win64\\"
                    "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "image_base": "0x140000000",
            "size_bytes": ORIGINAL_EXE_SIZE,
            "sha256": ORIGINAL_EXE_SHA256,
            "engine_version": "5.8.4",
            "engine_changelist": 58902052,
            "engine_branch": "++UE5+Release-5.8",
            "p12_tools": {"python": "3.12.10", "capstone": "5.0.7", "pefile": "2024.8.26"},
        },
        "gvas_header": {
            "magic_ascii": "GVAS",
            "magic_le_dword": "0x53415647",
            "writer_defaults": {
                "file_version": C.SAVE_FILE_VERSION,
                "ue4_version": C.UE4_VERSION,
                "ue5_version": C.UE5_VERSION,
                "engine_major": C.ENGINE_MAJOR,
                "engine_minor": C.ENGINE_MINOR,
                "engine_patch": C.ENGINE_PATCH,
                "engine_changelist": C.ENGINE_CHANGELIST,
                "engine_branch": C.ENGINE_BRANCH,
                "custom_version_format": C.CUSTOM_VERSION_FORMAT,
                "custom_version_count": len(C.CUSTOM_VERSIONS),
                "default_class_name": C.CLASS_SAVEGAME,
            },
            "layout": header_layout,
            "custom_versions": custom_versions,
            "fstring_wire": {
                "length": "i32",
                "zero": "empty string, no bytes",
                "positive": "length ANSI bytes including trailing NUL",
                "negative": "-length UTF-16LE code units including NUL terminator",
                "byte_exact": "codec preserves raw bytes for parse->serialize round-trips",
            },
        },
        "property_grammar": {
            "property_list": "property* FString('None')",
            "property": [
                {"field": "name", "type": "FString"},
                {"field": "type_tree", "type": "FString type_name; i32 child_count; child*"},
                {"field": "declared_payload_size", "type": "i32"},
                {"field": "tag", "type": "u8"},
                {"field": "payload", "type": "u8[declared_payload_size]"},
            ],
            "terminator": {"type": "FString", "value": "None", "wire_hex": "050000004e6f6e6500"},
            "trailer": {"type": "u8[4]", "value_hex": "00000000", "semantics": "not decoded; preserved"},
            "property_kinds": property_kinds,
            "unknown_properties": {
                "generic": "any TypeTree + payload preserved raw and re-serialized verbatim",
                "typed": "unknown property names in a typed class preserved in "
                         "unknown_properties, appended after known properties on write, and "
                         "reported in unknown_fields as '<Class>.<Name> (<PropertyType>)'",
                "nested": "reported with path 'BCS_SaveGame.SearchState.<Name> (<Type>)'",
            },
        },
        "enums": {
            name: {
                "values": spec["values"],
                "valid_members": list(spec["members"]),
                "sentinel": spec["sentinel"],
                "gvas_value_form": f"{name}::<Member>",
                "ini_value_form": f"{name}_<Member>",
                "ini_value_confirmed": name == "EBCS_TextSpeedType",
                "sentinel_rejected": True,
            }
            for name, spec in C.ENUMS.items()
        },
        "schemas": schemas,
        "serialization_rules": {
            "typed_savegame": [
                "scalar/bool/name/enum/DateTime/struct properties equal to the class default are omitted",
                "empty arrays and maps are omitted",
                "non-empty properties are emitted in schema order",
                "array-of-struct elements emit every field in schema order regardless of defaults",
                "maps preserve insertion/wire order (dict iteration order)",
                "unknown properties are appended after known properties",
            ],
            "bool_wire": {"true_tag": "0x10", "false_tag": "0x00", "payload_size": 0},
            "native_struct_tags": {"DateTime": "0x08", "IntPoint": "0x08"},
            "default_property_tag": "0x00",
            "bwin_default_true": "BCS_SearchSaveState.bWin defaults to true (CDO probe34); a false "
                                 "value is non-default and emits BoolProperty tag 0x00",
            "roundtrip": "generic parse->serialize and typed load->save are byte-exact on every "
                         "valid vector including unknown properties, UTF-16 strings and "
                         "non-default leading byte/trailer",
        },
        "validation_policy": {
            "strict_policy": {"name": "DEFAULT_POLICY", "file_version": "exactly 3",
                              "ue4_min": 522, "ue5_min": 1018, "custom_version_format": 3,
                              "max_file_version_sanity": 64,
                              "save_data_version": "any int32 >= 0 (no cap; preserved on save)"},
            "tolerant_policy": {"name": "ORIGINAL_TOLERANT_POLICY", "file_version": ">= 3, no upper bound",
                                "ue4_min": None, "ue5_min": None, "custom_version_format": 3,
                                "max_file_version_sanity": None,
                                "save_data_version": "any int32 >= 0 (no cap; preserved on save)",
                                "note": "mirrors observed original-loader acceptance (v4, UE4 523, UE5 1019)"},
            "rows": policy_rows,
            "error_codes": list(C.ERROR_CODES),
        },
        "settings_ini": {
            "observed_windows_path":
                "%LOCALAPPDATA%/PUKEY_GODDESS_SHOT_TRICK/Saved/Config/Windows/GameUserSettings.ini",
            "path_confidence": "p73 capture observation; exe contains only generic "
                               "'GameUserSettings'/'.ini' strings (0x146956150, 0x146955e74) and "
                               "the path segments are runtime-composed",
            "section": C.INI_SETTINGS_SECTION_NAME,
            "section_header_line": C.INI_SETTINGS_SECTION,
            "observed_keys_in_order": list(C.INI_OBSERVED_KEYS),
            "gvas_only_keys": list(C.INI_GVAS_ONLY_KEYS),
            "encoding": {
                "file": "UTF-8 without BOM; strict parser rejects BOM",
                "eol": "each line's EOL preserved (\\r\\n, \\n, \\r, or empty); newline auto-detected "
                       "from the first line, \\r\\n default for new lines",
                "kinds": ["blank", "comment (';' or '#' after optional whitespace)", "section '[Name]'",
                          "key 'Key=Value' split at first '=' with key trimmed and value raw"],
                "strict": "any other line -> PARSE_ERROR including 1-based line number",
                "lossless": "untouched lines emitted byte-for-byte",
            },
            "value_encoding": {
                "int": "decimal integer text",
                "bool": "True | False",
                "enum": "<EnumName>_<Member>; reader additionally accepts '<EnumName>::<Member>' and bare member",
                "name": "raw non-empty text",
                "IntPoint": "(X=<int>,Y=<int>)",
                "float": "%.6f (host formatting; hypothesis, not observed in original INI)",
            },
            "read_rules": [
                "section absent -> class defaults, no error",
                "missing keys keep defaults",
                "malformed values -> VALIDATION_FAILED naming the key",
                "keys in the section outside the 18 BCS properties -> reported in unknown_keys, untouched",
            ],
            "write_rules": [
                "updates/adds the 16 observed keys in canonical order inside the existing section",
                "if section absent and create_if_missing -> appends section with the 16 keys "
                "(blank line separation, existing last line terminated if it lacked EOL)",
                "inherited engine keys, ScalabilityGroups/Engine/Subsystem sections, comments and "
                "unknown keys stay untouched",
                "DialogueTextSpeedScale and bDialogueIgnoreUserTextSpeed are updated only when "
                "already present in the INI (host policy; absent in observed original INI)",
                "modified keys regenerate 'key=value' with the existing line's EOL",
            ],
        },
        "paths_and_slots": {
            "windows": {
                "active_save_root_template": "%LOCALAPPDATA%/../LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK",
                "active_save_root_construction": ["%LOCALAPPDATA%", "..", "LocalLow", "AllianceArts",
                                                  "PUKEY_GODDESS_SHOT_TRICK"],
                "active_save_root_normalized_example":
                    "C:/Users/<user>/AppData/LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK",
                "save_file_pattern": "<save_root>/<slot>.sav (exe format string '%s.sav')",
                "legacy_save_root_template":
                    "%LOCALAPPDATA%/../LocalLow/AllianceArts/DrunkenGoddessReflux",
                "legacy_scan_pattern": "*.sav",
                "settings_path_template":
                    "%LOCALAPPDATA%/PUKEY_GODDESS_SHOT_TRICK/Saved/Config/Windows/GameUserSettings.ini",
                "raw_content": "raw GVAS bytes; no compression, envelope, checksum or size prefix",
            },
            "slots": [
                {"name": C.SLOT_GAME_DATA, "schema": "BCS_SaveGame",
                 "evidence": "FString at BCS_PlayerProgressSubsystem object +0x3f8 (p73 probe)"},
                {"name": C.SLOT_CHALLENGE_DATA, "schema": "BCS_SaveGame (assumed; see p12-open-7)",
                 "evidence": "FString at subsystem object +0x408 (p73 probe)"},
                {"name": C.SLOT_SYSTEM_DATA, "schema": "BCS_SystemSaveGame",
                 "evidence": "used with SaveGameToSlot 0x1428b0590 call sites"},
            ],
            "slot_validation_host": "empty, '.', '..', or any name containing '/', '\\\\', ':' or NUL, "
                                    "or ending in '.'/' ' -> slot_path() returns ''",
            "legacy_candidates_order": ["legacy_save_root/<slot>.sav", "active_save_root/<slot>.sav"],
            "ps4_host_policy": {
                "save_root": C.PS4_SAVE_ROOT,
                "settings_path": C.ps4_settings_path(),
                "confidence": "console-PENDING (agreed interface with p27/p65)",
            },
        },
        "vectors": {
            "manifest": "tests/gameplay/save_vectors/manifest.json",
            "generator": "tools/gameplay/gen_save_vectors.py",
            "codec": "tools/gameplay/bcs_save_codec.py",
            "count": len(manifest["files"]),
            "total_bytes": sum(f["bytes"] for f in manifest["files"]),
            "pinned_spec_hashes_matched": len(G.PINNED_SPEC_HASHES),
            "provenance_summary": {
                "capture_identical_sav": sum(
                    1 for f in manifest["files"] if f["name"].endswith(".sav")
                    and f["provenance"] == "capture-identical"),
                "synthetic_sav": sum(
                    1 for f in manifest["files"] if f["name"].endswith(".sav")
                    and f["provenance"] == "synthetic"),
                "synthetic_ini": sum(
                    1 for f in manifest["files"] if f["name"].endswith(".ini")),
            },
            "files": manifest["files"],
        },
        "exe_anchors": exe_anchors,
        "probe_evidence_from_p73": {
            "note": "Live-probe observations recorded by p73 (agent-51) in committed docs and "
                    "fixtures; p12 verified the committed fixture bytes/hashes and the exe "
                    "disassembly but did not re-run the live Windows probe harness.",
            "observations": [
                "probe31: original loader accepts FileVersion=4, UE4Version=523, UE5Version=1019; "
                "rejects FileVersion=2, bad magic, wrong save class, truncated stream",
                "probe32: BCS_GameUserSettings CDO defaults (TextSpeedType 1, volumes 100, "
                "sensitivity 3, bSpecialScreenEffect 1, FOV 80, speed 100, inverts 0, MoveKeyPreset "
                "WASD, resolution 0,0, DialogueTextSpeedScale 1.0f, bDialogueIgnoreUserTextSpeed 0, "
                "bBacchusDefaultsApplied 1, bMoveKeyPresetInitialized 1)",
                "probe33: BCS_SaveGame / BCS_SystemSaveGame CDO raw defaults (GameLevel=1, "
                "ChallengeMaxStartedInternalLevel=1, PlayerLevel=1, ...)",
                "probe34: loading the default save yields SearchState bytes 00 01 ... -> "
                "bInProgress=false, bWin=true",
                "mappings_save.txt: reflected property shapes for BCS_SaveGame (46), "
                "BCS_SearchSaveState (12), nested struct arrays (2/3), BCS_SystemSaveGame (2), "
                "BCS_GameUserSettings (18)",
                "GameUserSettings.ini captures: section [/Script/Bacchus.BCS_GameUserSettings] with "
                "the 16 observed keys and TextSpeedType=EBCS_TextSpeedType_* spelling",
                "live original captures (agent-39 par06, re-verified byte-exact by fix10 agents "
                "33/43): GameData_live.sav SaveDataVersion=19 (2190 B, 29699fef...); "
                "SystemData.sav SaveDataVersion=1 CultureName=en (1866 B, 7f28e230...); "
                "fresh-save SystemData writer output is byte-identical to that capture",
            ],
        },
        "open_items": open_items,
        "reproduction": {
            "commands": [
                "python tools/gameplay/gen_save_vectors.py --check",
                "python -m unittest discover -s tests/gameplay -p \"test_bcs_save_codec.py\" -v",
                "python tools/gameplay/build_save_format_analysis.py --check",
                "python tools/gameplay/validate_save_format.py",
            ],
            "expected": "generator: 20 vectors + manifest.json, pinned spec hashes 11/11 match; "
                        "unittest: 74 tests OK; analysis check: sha256 matches; validator: OK",
        },
    }
    return analysis


def json_bytes(doc: dict) -> bytes:
    return (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    data = json_bytes(build_analysis())
    if args.write:
        OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        OUT_PATH.write_bytes(data)
        print(f"wrote {OUT_PATH} ({len(data)} bytes sha256 {hashlib.sha256(data).hexdigest()})")
        return 0
    if not OUT_PATH.is_file():
        print(f"missing {OUT_PATH}")
        return 1
    current = OUT_PATH.read_bytes()
    if current != data:
        print(f"FAIL {OUT_PATH} differs: on-disk {len(current)} B sha256 "
              f"{hashlib.sha256(current).hexdigest()} != generated {len(data)} B "
              f"sha256 {hashlib.sha256(data).hexdigest()}")
        return 1
    print(f"OK {OUT_PATH} ({len(data)} bytes sha256 {hashlib.sha256(data).hexdigest()})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
