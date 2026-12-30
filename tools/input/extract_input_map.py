#!/usr/bin/env python3
"""Build the complete Drunken Goddess Reflux input action map (task b07).

Inputs (original files stay outside the repository, in the host cache):
  <cache>/PUKEY_GODDESS_SHOT_TRICK/Config/SteamInput/*.vdf
      Steam Input action manifest + 9 controller mapping VDFs.
  <cache>/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/...-Shipping.exe
      Reflected SteamInputBridge names / fallback messages (string evidence).
  <extracted>/loose/pak/PUKEY_GODDESS_SHOT_TRICK/Config/*.ini
  <extracted>/loose/pak/PUKEY_GODDESS_SHOT_TRICK/Plugins/.../*.ini,*.uplugin
      Staged loose configuration files.
  <extracted>/legacy/...
      retoc-extracted legacy cooked packages; only metadata, hashes and
      reference counts are recorded, never file bytes.
  analysis/input/cooked_input_assets.json
      Committed typed-property dump of the 31 cooked input assets produced by
      tools/ue5/data_asset_dump (CUE4Parse). No raw game bytes.

Output:
  analysis/input/input_map.json   (UTF-8, deterministic, LF newline)

Run from the repository root:
  python tools/input/extract_input_map.py
  python tools/input/extract_input_map.py --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))

import extract_steaminput_manifest as vdf_extract  # noqa: E402

SCHEMA = "dgps4-input-map-v1"
TASK = "b07"
AGENT = "agent-39"
GAME_ROOT_NAME = "PUKEY_GODDESS_SHOT_TRICK"
GAME_EXE_REL = Path("Binaries") / "Win64" / "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
COOKED_ASSETS_REL = Path("analysis") / "input" / "cooked_input_assets.json"
DEFAULT_JSON_REL = Path("analysis") / "input" / "input_map.json"
PS4_HEADER_REL = Path("src") / "input" / "ps4_pad_hook.hpp"

MANIFEST_FILE = "game_actions_4150720.vdf"
PS4_VDF_FILE = "ps4_controller.vdf"

CONFIG_FILES = [
    "Config/DefaultInput.ini",
    "Config/DefaultUINavSettings.ini",
    "Config/DefaultEngine.ini",
    "Config/DefaultGame.ini",
    "Plugins/SteamInputBridge/SteamInputBridge.uplugin",
    "Plugins/UINavigation/Config/DefaultUINavigation.ini",
]

# Controller context display order used by the logical crosswalk.
CONTEXT_ORDER = [
    "IMC_Common",
    "IMC_MainGame",
    "IMC_Search",
    "IMC_Menu",
    "IC_UINav",
    "IMC_SettingMenu",
    "IMC_Debug",
]
EXPECTED_CONTEXT_COUNTS = {
    "IMC_Common": 20,
    "IMC_MainGame": 6,
    "IMC_Search": 15,
    "IMC_Menu": 18,
    "IC_UINav": 18,
    "IMC_SettingMenu": 3,
    "IMC_Debug": 3,
}
EXPECTED_GAMEPLAY_ACTIONS = [
    "IA_Common_Next",
    "IA_Interact",
    "IA_Look",
    "IA_LookGamepad",
    "IA_MouseMove",
    "IA_Move",
    "IA_OpenSettingMenu",
    "IA_Select_Down",
    "IA_Select_Left",
    "IA_Select_Right",
    "IA_Select_Up",
    "IA_ToggleDebugMenu_Hold",
    "IA_ToggleDebugMenu_Trigger",
]
EXPECTED_UINAV_ACTIONS = [
    "IA_MenuDown",
    "IA_MenuLeft",
    "IA_MenuNext",
    "IA_MenuPrevious",
    "IA_MenuReturn",
    "IA_MenuRight",
    "IA_MenuSelect",
    "IA_MenuUp",
]
EXPECTED_ASSET_COUNT = 31
EXPECTED_MAPPING_TOTAL = 83
EXPECTED_VDF_ACTION_COUNT = 21
EXPECTED_CANONICAL_BINDINGS = 25
EXPECTED_CONTROLLER_COUNT = 9

PDATA_TAG_ORDER = ["SteamActionName", "EmulatedKey", "EmulatedKeyX", "EmulatedKeyY", "DeadZone", "bInvertY"]

COOKED_REFERENCE_NEEDLES = [
    "DA_SteamInputMappings_Player",
    "Data_InputConfig_Player",
    "IMC_Common",
    "IMC_MainGame",
    "IMC_Search",
    "IMC_Menu",
    "IMC_SettingMenu",
    "IMC_Debug",
    "IC_UINav",
    "IA_Common_Next",
    "IA_Interact",
    "IA_Look",
    "IA_LookGamepad",
    "IA_MouseMove",
    "IA_Move",
    "IA_OpenSettingMenu",
    "IA_Select_Up",
    "IA_Select_Down",
    "IA_Select_Left",
    "IA_Select_Right",
    "IA_ToggleDebugMenu_Hold",
    "IA_ToggleDebugMenu_Trigger",
    "IA_MenuUp",
    "IA_MenuDown",
    "IA_MenuLeft",
    "IA_MenuRight",
    "IA_MenuSelect",
    "IA_MenuReturn",
    "IA_MenuNext",
    "IA_MenuPrevious",
    "UINavEnhancedInputActions",
    "SteamInputBridge",
    "SIB_Steam",
    "BCS_InputModifier_LookSettings",
    "BCS_InputGuideWidget",
    "BCS_ButtonGuideLibrary",
]

STEAM_OBJECT_TOKENS = [
    "SIB_SteamInputSubsystem",
    "SIB_SteamInputSettings",
    "SIB_SteamInputActionMappings",
    "SIB_SteamAnalogMapping",
    "SIB_SteamDigitalMapping",
    "SIB_SteamNativeInputBridge",
    "SIB_SlateInputObserver",
    "ESIB_SteamInputDeviceType",
    "/Script/SteamInputBridge",
    "Config/SteamInput/game_actions_{AppId}.vdf",
    "GameControls",
    "SearchControls",
]

STEAM_PROPERTY_TOKENS = [
    "bEnableSteamInput",
    "ExplicitAppId",
    "ActionManifestRelativePath",
    "DefaultActionMappings",
    "InGameActionSetName",
    "MenuActionSetName",
    "SearchActionSetName",
    "KeyboardActivityWindowSeconds",
]

STEAM_METHOD_TOKENS = [
    "ActivateActionSet",
    "GetConnectedControllerCount",
    "GetCurrentInputDeviceType",
    "GetMenuLayerDepth",
    "IsSteamInputReady",
    "PopMenuLayer",
    "PushMenuLayer",
    "ShowBindingPanel",
    "HandleControllerChanged",
]

STEAM_WORKSHOP_TOKENS = [
    "SteamInput006",
    "SteamInternal_FindOrCreateUserInterface",
    "Agent",
]

STEAM_INJECTION_TOKENS = [
    "SIB.SteamInput.TestInjectKey",
    "FaceButton_Bottom",
    "ActionSet:%s",
    "Digital:%s",
    "Analog:%s",
]

SCRIPT_OBJECT_TOKENS = [
    "SIB_SteamInputSubsystem",
    "SIB_SteamInputSettings",
    "SIB_SteamInputActionMappings",
    "SIB_SteamNativeInputBridge",
    "SIB_SlateInputObserver",
    "BCS_InputConfig",
    "BCS_InputModifier_LookSettings",
    "BCS_InputGuideWidget",
    "BCS_ButtonGuideLibrary",
    "BCS_ButtonGuideGlyph",
    "BCS_ButtonGuideGlyphs",
    "BCS_ButtonGuideAction",
    "BCS_ButtonGuideDeviceFamily",
    "EBCS_LookInputDevice",
    "BCS_InputLockSubsystem",
    "BCS_InputLockHandle",
    "BCS_MoveKeyPreset",
    "UINavEnhancedInputActions",
    "HandleControllerChanged",
    "ActivateActionSet",
    "GetMenuLayerDepth",
    "FindAbilityInputActionForTag",
    "FindNativeInputActionForTag",
    "RefreshGlyphSetAction",
    "MakeMoveKeysGlyphToDeviceFamily",
    "GetButtonGuideText",
    "AcquireLock",
    "ReleaseLock",
    "LockForSeconds",
    "IsInputLocked",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> tuple[int, str]:
    raw = path.read_bytes()
    return len(raw), sha256_bytes(raw)


def parse_vector_text(text: str):
    """Parse 'X=2.000 Y=70.000 Z=1.000' into {'x':2.0,'y':70.0,'z':1.0}."""
    if not isinstance(text, str):
        return None
    found = re.findall(r"([XYZ])=([-+]?[0-9]*\.?[0-9]+)", text)
    if not found:
        return None
    return {axis.lower(): float(value) for axis, value in found}


# ---------------------------------------------------------------------------
# INI / config parsing
# ---------------------------------------------------------------------------


def parse_ini_document(text: str) -> list[dict]:
    """Parse an Unreal/Windows INI into ordered sections with line numbers.

    Preserves duplicate keys and the +, -, . array operators. Comments and
    blank lines are skipped. Lines before the first section get section ''.
    """
    sections: list[dict] = []
    current: dict | None = None
    for line_no, raw in enumerate(text.splitlines(), 1):
        stripped = raw.strip()
        if not stripped or stripped.startswith((";", "#")):
            continue
        if stripped.startswith("[") and stripped.endswith("]"):
            current = {"name": stripped[1:-1].strip(), "line": line_no, "entries": []}
            sections.append(current)
            continue
        if "=" not in stripped:
            continue
        if current is None:
            current = {"name": "", "line": line_no, "entries": []}
            sections.append(current)
        key_raw, value = stripped.split("=", 1)
        key_raw = key_raw.strip()
        value = value.strip()
        op = ""
        key = key_raw
        if key_raw[:1] in ("+", "-", "."):
            op = key_raw[0]
            key = key_raw[1:]
        current["entries"].append(
            {
                "line": line_no,
                "section": current["name"],
                "key": key,
                "key_raw": key_raw,
                "op": op,
                "value": value,
                "raw": raw.rstrip(),
            }
        )
    return sections


def flatten_ini(sections: list[dict]) -> list[dict]:
    out: list[dict] = []
    for section in sections:
        out.extend(section["entries"])
    return out


def find_section(sections: list[dict], name: str) -> list[dict]:
    for section in sections:
        if section["name"] == name:
            return section["entries"]
    return []


def section_entries(sections: list[dict]) -> dict[str, list[dict]]:
    return {section["name"]: list(section["entries"]) for section in sections}


def parse_axis_config(value: str) -> dict | None:
    """Parse '(AxisKeyName="...",AxisProperties=(DeadZone=...,...))'."""
    m = re.match(r'^\(AxisKeyName="([^"]+)",AxisProperties=\((.*)\)\)$', value.strip())
    if not m:
        return None
    axis_name, props_text = m.group(1), m.group(2)
    props: dict[str, object] = {}
    for item in props_text.split(","):
        if "=" not in item:
            continue
        key, val = item.split("=", 1)
        key = key.strip()
        val = val.strip()
        if val in ("True", "False"):
            props[key] = val == "True"
        else:
            try:
                props[key] = float(val.rstrip("fF"))
            except ValueError:
                props[key] = val
    return {"axis_key_name": axis_name, "properties": props}


def typed_ini_value(value: str):
    if value in ("True", "False"):
        return value == "True"
    if re.fullmatch(r"[-+]?[0-9]+", value):
        return int(value)
    if re.fullmatch(r"[-+]?[0-9]*\.[0-9]+", value):
        return float(value)
    return value


# ---------------------------------------------------------------------------
# Cooked typed-property dump helpers
# ---------------------------------------------------------------------------


def load_cooked_dump(path: Path) -> dict:
    raw = path.read_bytes()
    data = json.loads(raw.decode("utf-8"))
    data["_sha256"] = sha256_bytes(raw)
    data["_bytes"] = len(raw)
    return data


def export_props(export: dict) -> dict:
    return {prop["name"]: prop.get("value") for prop in export.get("properties", [])}


def prop_names(export: dict) -> list[str]:
    return [prop["name"] for prop in export.get("properties", [])]


def asset_short_name(asset: dict) -> str:
    return asset["file"].split("/")[-1]


def asset_basename(asset: dict) -> str:
    return asset_short_name(asset).rsplit(".", 1)[0]


def primary_export(asset: dict) -> dict:
    idx = asset.get("primary_export_index", 0)
    for export in asset["exports"]:
        if export["export_index"] == idx:
            return export
    return asset["exports"][0]


def find_export(asset: dict, name: str) -> dict | None:
    for export in asset["exports"]:
        if export["name"] == name:
            return export
    return None


REF_RE = re.compile(r"^(?P<cls>[A-Za-z0-9_]+)'(?P<inner>[^']+)'$")


def parse_ref(ref: str) -> dict:
    """Decompose an Unreal soft/object reference string like
    InputModifierNegate'/Game/X/Asset.Asset:SubObject' or None."""
    if not isinstance(ref, str):
        return {"raw": ref, "class": None, "package": None, "object": None, "subobject": None}
    m = REF_RE.match(ref)
    if not m:
        return {"raw": ref, "class": None, "package": None, "object": ref, "subobject": None}
    inner = m.group("inner")
    subobject = None
    if ":" in inner:
        inner, subobject = inner.split(":", 1)
    package, _, obj = inner.rpartition(".")
    if not package:
        package = inner
    return {
        "raw": ref,
        "class": m.group("cls"),
        "package": package,
        "object": obj or package.split("/")[-1],
        "subobject": subobject,
    }


def modifier_effective(export_class: str, props: dict) -> tuple[dict, str | None, str]:
    """Return (effective_values, note, confidence). Serialized props in cooked
    unversioned packages are delta-encoded; omitted fields fall back to engine
    or class defaults. b19 confirmed the reflected property schema/enums from a
    CUE4Parse usmap dump of the shipping exe, while the CDO values themselves are
    still not recoverable from cooked packages."""
    if export_class == "InputModifierNegate":
        eff = {
            "bX": props.get("bX", True),
            "bY": props.get("bY", True),
            "bZ": props.get("bZ", True),
        }
        return (
            eff,
            "Omitted axis flags default to true in public UE UInputModifierNegate; b19 schema confirms "
            "bX/bY/bZ are BoolProperty (serialized false values override), but CDO defaults are not in cooked data "
            "and no local UE build was available.",
            "engine_default",
        )
    if export_class == "InputModifierSwizzleAxis":
        eff = {"order": props.get("Order", "YXZ")}
        return (
            eff,
            "Order not serialized; b19 schema confirms Order : EInputAxisSwizzle (YXZ=0,ZYX=1,XZY=2,YZX=3,ZXY=4). "
            "Public UE default YXZ assumed; CDO not verified locally.",
            "engine_default",
        )
    if export_class == "InputModifierDeadZone":
        eff = {
            "lower_threshold": props.get("LowerThreshold", 0.2),
            "upper_threshold": props.get("UpperThreshold", 1.0),
            "type": props.get("Type", "Radial"),
        }
        return (
            eff,
            "No properties serialized; b19 schema confirms LowerThreshold/UpperThreshold FloatProperty and "
            "Type : EDeadZoneType (Axial=0,Radial=1,UnscaledRadial=2). Public UE defaults 0.2 / 1.0 / Radial "
            "assumed; CDO not verified locally.",
            "engine_default",
        )
    if export_class == "InputModifierScalar":
        scalar = parse_vector_text(props.get("Scalar")) if "Scalar" in props else None
        eff = {"scalar": scalar if scalar is not None else {"x": 1.0, "y": 1.0, "z": 1.0}}
        note = (
            "No Scalar serialized; b19 schema confirms Scalar : Vector; public UE default (1,1,1) assumed; "
            "intent of this modifier is unverified."
            if scalar is None
            else None
        )
        return eff, note, ("engine_default" if scalar is None else "confirmed")
    if export_class == "InputModifierResponseCurveExponential":
        curve = parse_vector_text(props.get("CurveExponent")) if "CurveExponent" in props else None
        eff = {"curve_exponent": curve}
        note = (
            None
            if curve is not None
            else "CurveExponent not serialized (schema confirms CurveExponent : Vector); default unknown."
        )
        return eff, note, ("confirmed" if curve is not None else "hypothesis")
    if export_class == "BCS_InputModifier_LookSettings":
        dev = props.get("Device")
        if dev is None:
            return (
                {"device": "EBCS_LookInputDevice::Mouse"},
                "Device omitted on this subobject; b19 shipping-exe usmap schema confirms "
                "BCS_InputModifier_LookSettings has exactly one property Device : EBCS_LookInputDevice "
                "(Mouse=0, Gamepad=1). The sibling subobject on Gamepad_Right2D serializes Gamepad, and delta "
                "serialization omits default-valued fields, so this Mouse2D modifier takes the class default Mouse "
                "(enum value 0). The native CDO is not stored in cooked packages; inferred from schema + delta "
                "serialization.",
                "inferred_default",
            )
        return {"device": dev}, None, "confirmed"
    if export_class == "InputModifierSmooth":
        return (
            {},
            "Native /Script/EnhancedInput.InputModifierSmooth has zero reflected properties in the b19 shipping-exe "
            "usmap and the action-level subobject serializes no properties: there are no parameters in cooked data. "
            "Smoothing constants live in native C++ and are not recoverable from assets. Distinct class "
            "InputModifierSmoothDelta does reflect SmoothingMethod/Speed/EasingExponent but is unused by shipped input assets.",
            "confirmed_no_serialized_parameters",
        )
    return {}, None, "confirmed"


def resolve_subobject(asset: dict, ref: str, kind: str) -> dict:
    """Resolve an array reference to an export subobject in the same package."""
    info = parse_ref(ref)
    subobject = info["subobject"]
    export = find_export(asset, subobject) if subobject else None
    if export is None:
        raise ValueError(f"{asset['file']}: unresolved {kind} subobject {ref!r}")
    props = export_props(export)
    record = {
        "class": export["class"],
        "subobject": subobject,
        "serialized_properties": props,
        "serialized_property_names": prop_names(export),
    }
    if kind == "modifier":
        eff, note, confidence = modifier_effective(export["class"], props)
        record["effective"] = eff
        record["effective_note"] = note
        record["effective_confidence"] = confidence
    elif kind == "trigger":
        if "ChordAction" in props:
            chord = parse_ref(props["ChordAction"])
            record["chord_action"] = chord["object"]
            record["chord_action_package"] = chord["package"]
    return record


# ---------------------------------------------------------------------------
# Staged loose configs
# ---------------------------------------------------------------------------


def resolve_loose_game_root(loose_pak_dir: Path) -> Path:
    if (loose_pak_dir / GAME_ROOT_NAME).is_dir():
        return loose_pak_dir / GAME_ROOT_NAME
    return loose_pak_dir


def select_entries(entries: list[dict], patterns: list[str] | None = None, sections: list[str] | None = None) -> list[dict]:
    rx = re.compile("|".join(patterns)) if patterns else None
    allowed_sections = set(sections) if sections else None
    out = []
    for entry in entries:
        if allowed_sections is not None and entry["section"] not in allowed_sections:
            continue
        if rx is not None and not rx.search(entry["raw"]):
            continue
        out.append(
            {
                "line": entry["line"],
                "section": entry["section"],
                "key": entry["key"],
                "op": entry["op"],
                "value": entry["value"],
                "raw": entry["raw"],
            }
        )
    return out


def load_configs(loose_pak_dir: Path) -> dict:
    game_root = resolve_loose_game_root(loose_pak_dir)
    raw_files: dict[str, dict] = {}
    for rel in CONFIG_FILES:
        path = game_root / rel
        if not path.is_file():
            raise FileNotFoundError(f"required cooked config missing: {path}")
        raw = path.read_bytes()
        raw_files[rel] = {
            "file": rel,
            "bytes": len(raw),
            "sha256": sha256_bytes(raw),
            "text": raw.decode("utf-8-sig"),
        }

    # --- DefaultInput.ini -------------------------------------------------
    di = raw_files["Config/DefaultInput.ini"]
    di_sections = parse_ini_document(di["text"])
    di_entries = flatten_ini(di_sections)
    input_settings_entries = find_section(di_sections, "/Script/Engine.InputSettings")
    settings: dict[str, object] = {}
    settings_lines: dict[str, int] = {}
    axis_removed: list[dict] = []
    axis_added: list[dict] = []
    axis_unparsed: list[dict] = []
    console_removed: list[str] = []
    console_added: list[str] = []
    for entry in input_settings_entries:
        if entry["key"] == "AxisConfig":
            parsed_axis = parse_axis_config(entry["value"])
            if parsed_axis is None:
                axis_unparsed.append({"line": entry["line"], "op": entry["op"], "value": entry["value"]})
                continue
            parsed_axis["line"] = entry["line"]
            parsed_axis["op"] = entry["op"]
            if entry["op"] == "-":
                axis_removed.append(parsed_axis)
            elif entry["op"] == "+":
                axis_added.append(parsed_axis)
            else:
                axis_unparsed.append({"line": entry["line"], "op": entry["op"], "value": entry["value"]})
        elif entry["key"] == "ConsoleKeys":
            if entry["op"] == "-":
                console_removed.append(entry["value"])
            elif entry["op"] == "+":
                console_added.append(entry["value"])
        else:
            settings[entry["key"]] = typed_ini_value(entry["value"])
            settings_lines[entry["key"]] = entry["line"]
    removed_names = {a["axis_key_name"] for a in axis_removed}
    effective_modified = [a for a in axis_added if a["axis_key_name"] in removed_names]
    default_input = {
        "file": di["file"],
        "bytes": di["bytes"],
        "sha256": di["sha256"],
        "line_count": len(di["text"].splitlines()),
        "section": "/Script/Engine.InputSettings",
        "settings": settings,
        "settings_lines": settings_lines,
        "axis_configs": {
            "removed_count": len(axis_removed),
            "added_count": len(axis_added),
            "effective_modified_count": len(effective_modified),
            "effective_modified": effective_modified,
            "added": [
                {"line": a["line"], "axis_key_name": a["axis_key_name"], "properties": a["properties"]}
                for a in axis_added
            ],
            "removed": [
                {"line": a["line"], "axis_key_name": a["axis_key_name"], "properties": a["properties"]}
                for a in axis_removed
            ],
            "unparsed": axis_unparsed,
        },
        "console_keys": {"removed": console_removed, "added": console_added},
        "sections": [{"name": s["name"], "line": s["line"], "entry_count": len(s["entries"])} for s in di_sections],
    }

    # --- DefaultUINavSettings.ini ----------------------------------------
    ui = raw_files["Config/DefaultUINavSettings.ini"]
    ui_sections = parse_ini_document(ui["text"])
    ui_entries = flatten_ini(ui_sections)
    ui_record = {
        "file": ui["file"],
        "bytes": ui["bytes"],
        "sha256": ui["sha256"],
        "line_count": len(ui["text"].splitlines()),
        "sections": [
            {
                "name": s["name"],
                "line": s["line"],
                "entries": [
                    {"line": e["line"], "key": e["key"], "value": e["value"], "raw": e["raw"]}
                    for e in s["entries"]
                ],
            }
            for s in ui_sections
        ],
        "values": {e["key"]: typed_ini_value(e["value"]) for e in ui_entries},
    }

    # --- DefaultUINavigation.ini -----------------------------------------
    un = raw_files["Plugins/UINavigation/Config/DefaultUINavigation.ini"]
    un_sections = parse_ini_document(un["text"])
    un_record = {
        "file": un["file"],
        "bytes": un["bytes"],
        "sha256": un["sha256"],
        "line_count": len(un["text"].splitlines()),
        "sections": [
            {
                "name": s["name"],
                "line": s["line"],
                "entries": [
                    {"line": e["line"], "key_raw": e["key_raw"], "key": e["key"], "op": e["op"], "value": e["value"]}
                    for e in s["entries"]
                ],
            }
            for s in un_sections
        ],
    }

    # --- SteamInputBridge.uplugin (UTF-8 JSON with BOM) -------------------
    up = raw_files["Plugins/SteamInputBridge/SteamInputBridge.uplugin"]
    uplugin = json.loads(up["text"])
    uplugin_record = {
        "file": up["file"],
        "bytes": up["bytes"],
        "sha256": up["sha256"],
        "content": uplugin,
        "module_names": [m.get("Name") for m in uplugin.get("Modules", [])],
        "dependency_plugins": [p.get("Name") for p in uplugin.get("Plugins", [])],
    }

    # --- DefaultGame.ini --------------------------------------------------
    dg = raw_files["Config/DefaultGame.ini"]
    dg_sections = parse_ini_document(dg["text"])
    dg_entries = flatten_ini(dg_sections)
    sib_entries = find_section(dg_sections, "/Script/SteamInputBridge.SIB_SteamInputSettings")
    sib_settings = {
        "section": "/Script/SteamInputBridge.SIB_SteamInputSettings",
        "entries": [
            {"line": e["line"], "key": e["key"], "value": e["value"], "raw": e["raw"]} for e in sib_entries
        ],
        "values": {e["key"]: e["value"] for e in sib_entries},
    }
    common_ui_entries = find_section(dg_sections, "/Script/CommonUI.CommonUISettings")
    default_game = {
        "file": dg["file"],
        "bytes": dg["bytes"],
        "sha256": dg["sha256"],
        "line_count": len(dg["text"].splitlines()),
        "steam_input_bridge_settings": sib_settings,
        "common_ui_settings": {
            "section": "/Script/CommonUI.CommonUISettings",
            "entries": [{"line": e["line"], "key": e["key"], "value": e["value"], "raw": e["raw"]} for e in common_ui_entries],
        },
        "evidence": select_entries(
            dg_entries,
            patterns=[
                r"CommonButtonAcceptKeyHandling",
                r"DirectoriesToAlwaysCook",
                r"DirectoriesToAlwaysStageAsNonUFS",
                r"SteamInputBridge",
                r"DefaultActionMappings",
                r"InGameActionSetName",
                r"MenuActionSetName",
                r"SearchActionSetName",
                r"NextInputAction",
                r"InputGuideWidgetClass",
                r"GlyphFont",
                r"OpenSettingMenu",
                r"DebugMapping",
                r"DemoSteamAppId",
            ],
        ),
    }

    # --- DefaultEngine.ini ------------------------------------------------
    de = raw_files["Config/DefaultEngine.ini"]
    de_sections = parse_ini_document(de["text"])
    de_entries = flatten_ini(de_sections)
    engine_evidence = select_entries(
        de_entries,
        patterns=[
            r"GameViewportClientClassName",
            r"BCS_SteamInput",
            r"SteamInputBridge",
            r"CommonInput\.",
            r"CommonUI\.",
            r"DefaultPlatformService",
            r"SteamDevAppId",
            r"SteamAppId",
        ],
    )
    for entry in de_entries:
        if entry["section"] == "OnlineSubsystemSteam" and entry["key"] == "bEnabled":
            item = {
                "line": entry["line"],
                "section": entry["section"],
                "key": entry["key"],
                "op": entry["op"],
                "value": entry["value"],
                "raw": entry["raw"],
            }
            if item not in engine_evidence:
                engine_evidence.append(item)
    engine_evidence.sort(key=lambda e: (e["line"], e["key"]))
    default_engine = {
        "file": de["file"],
        "bytes": de["bytes"],
        "sha256": de["sha256"],
        "line_count": len(de["text"].splitlines()),
        "evidence": engine_evidence,
    }

    return {
        "default_input": default_input,
        "default_ui_nav_settings": ui_record,
        "default_ui_navigation": un_record,
        "steam_input_bridge_uplugin": uplugin_record,
        "default_game": default_game,
        "default_engine": default_engine,
        "files": [
            {"file": rel, "bytes": raw_files[rel]["bytes"], "sha256": raw_files[rel]["sha256"]}
            for rel in CONFIG_FILES
        ],
        "game_root_relative_to_loose_pak": (
            GAME_ROOT_NAME if (loose_pak_dir / GAME_ROOT_NAME).is_dir() else "."
        ),
    }


# ---------------------------------------------------------------------------
# Steam Input VDF controllers
# ---------------------------------------------------------------------------


def plain_settings(node) -> dict | None:
    if isinstance(node, vdf_extract.VdfNode):
        return {str(k): str(v) for k, v in node.pairs}
    return None


def activators_of_input(input_node) -> list[dict]:
    out: list[dict] = []
    for act in input_node.getall("activators"):
        if not isinstance(act, vdf_extract.VdfNode):
            continue
        for act_name, act_node in act.pairs:
            bindings: list[str] = []
            if isinstance(act_node, vdf_extract.VdfNode):
                for bnode in act_node.getall("bindings"):
                    if isinstance(bnode, vdf_extract.VdfNode):
                        for _bk, bv in bnode.pairs:
                            bindings.append(str(bv))
            out.append({"name": str(act_name), "bindings": bindings})
    return out


def normalised_groups(controller: dict) -> list[dict]:
    groups_out: list[dict] = []
    for gid in sorted(controller["groups"], key=lambda value: int(value)):
        group = controller["groups"][gid]
        inputs_out = []
        inputs_node = group["inputs"]
        if isinstance(inputs_node, vdf_extract.VdfNode):
            for input_name, input_node in inputs_node.pairs:
                if not isinstance(input_node, vdf_extract.VdfNode):
                    continue
                inputs_out.append(
                    {"name": str(input_name), "activators": activators_of_input(input_node)}
                )
        gameactions = group["gameactions"]
        gameactions_out = (
            [{"set": str(k), "action": str(v)} for k, v in gameactions.pairs]
            if isinstance(gameactions, vdf_extract.VdfNode)
            else []
        )
        groups_out.append(
            {
                "id": str(gid),
                "mode": group["mode"],
                "settings": plain_settings(group["settings"]),
                "inputs": inputs_out,
                "gameactions": gameactions_out,
            }
        )
    return groups_out


def controller_group_emissions(controller: dict) -> tuple[list[dict], list[dict]]:
    """Walk presets/groups and emit binding rows with group/activator provenance."""
    rows: list[dict] = []
    extras: list[dict] = []
    input_to_source = vdf_extract.INPUT_TO_SOURCE
    stick_source = vdf_extract.STICK_SOURCE
    direction_by_input = {
        "dpad_north": "up",
        "dpad_south": "down",
        "dpad_east": "right",
        "dpad_west": "left",
    }
    for preset in controller["presets"]:
        preset_name = preset["name"]
        for gid, group_source in preset["group_source_bindings"]:
            group = controller["groups"].get(gid)
            if group is None:
                raise ValueError(f"{controller['file']}: missing group {gid}")
            mode = group["mode"]
            settings = plain_settings(group["settings"])
            if mode in ("four_buttons", "switches", "dpad"):
                if mode == "dpad":
                    if group_source == "joystick":
                        kind = "stick_digital"
                        fixed_source = "left_stick"
                    elif group_source == "dpad":
                        kind = "button"
                        fixed_source = None
                    else:
                        raise ValueError(f"{controller['file']}: unexpected dpad source {group_source!r}")
                else:
                    kind = "button"
                    fixed_source = None
                inputs_node = group["inputs"]
                if not isinstance(inputs_node, vdf_extract.VdfNode):
                    raise ValueError(f"{controller['file']}: group {gid} has no inputs")
                for input_name, input_node in inputs_node.pairs:
                    if not isinstance(input_node, vdf_extract.VdfNode):
                        continue
                    if mode == "dpad":
                        if input_name not in direction_by_input:
                            raise ValueError(f"{controller['file']}: unexpected dpad input {input_name!r}")
                        direction = direction_by_input[input_name] if kind == "stick_digital" else "none"
                        source_id = fixed_source if fixed_source is not None else input_to_source.get(input_name)
                    else:
                        if input_name not in input_to_source:
                            raise ValueError(f"{controller['file']}: unknown input {input_name!r}")
                        direction = "none"
                        source_id = input_to_source[input_name]
                    if source_id is None:
                        raise ValueError(f"{controller['file']}: unbound source for {input_name!r}")
                    for activator in activators_of_input(input_node):
                        for raw_binding in activator["bindings"]:
                            parsed_binding = vdf_extract.parse_game_action_binding(raw_binding)
                            if parsed_binding is None:
                                raise ValueError(f"{controller['file']}: unhandled binding {raw_binding!r}")
                            set_name, action_name = parsed_binding
                            rows.append(
                                {
                                    "preset": preset_name,
                                    "source": source_id,
                                    "kind": kind,
                                    "direction": direction,
                                    "set": set_name,
                                    "action": action_name,
                                    "group": gid,
                                    "group_source": group_source,
                                    "mode": mode,
                                    "activator": activator["name"],
                                    "settings": settings,
                                }
                            )
            elif mode == "joystick_move":
                if group_source not in stick_source:
                    raise ValueError(f"{controller['file']}: unexpected joystick_move source {group_source!r}")
                gameactions = group["gameactions"]
                if not isinstance(gameactions, vdf_extract.VdfNode) or not gameactions.pairs:
                    raise ValueError(f"{controller['file']}: group {gid} joystick_move has no gameactions")
                for set_name, action_name in gameactions.pairs:
                    rows.append(
                        {
                            "preset": preset_name,
                            "source": stick_source[group_source],
                            "kind": "stick_analog",
                            "direction": "none",
                            "set": str(set_name),
                            "action": str(action_name),
                            "group": gid,
                            "group_source": group_source,
                            "mode": mode,
                            "activator": None,
                            "settings": settings,
                        }
                    )
            elif mode == "absolute_mouse":
                inputs_node = group["inputs"]
                if not isinstance(inputs_node, vdf_extract.VdfNode):
                    raise ValueError(f"{controller['file']}: group {gid} absolute_mouse has no inputs")
                for input_name, input_node in inputs_node.pairs:
                    if not isinstance(input_node, vdf_extract.VdfNode):
                        continue
                    for activator in activators_of_input(input_node):
                        for raw_binding in activator["bindings"]:
                            extras.append(
                                {
                                    "preset": preset_name,
                                    "source": "right_trackpad",
                                    "input": str(input_name),
                                    "activator": activator["name"],
                                    "binding": raw_binding,
                                    "group": gid,
                                    "group_source": group_source,
                                    "mode": mode,
                                }
                            )
            else:
                raise ValueError(f"{controller['file']}: unsupported group mode {mode!r} (group {gid})")
    return rows, extras


def binding_key(binding: dict):
    return (
        binding["preset"],
        vdf_extract.KIND_ORDER[binding["kind"]],
        binding["source"],
        binding["direction"],
        binding["set"],
        binding["action"],
    )


def load_controller_entry(steaminput_dir: Path, cfg: dict, canonical_bindings: list[dict]) -> dict:
    path = steaminput_dir / cfg["path"]
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    root = vdf_extract.parse_kv(text)
    mappings = root.get("controller_mappings")
    if not isinstance(mappings, vdf_extract.VdfNode):
        raise ValueError(f"{cfg['path']}: root is not controller_mappings")
    description = str(mappings.get("description", ""))
    parsed = vdf_extract.parse_controller_text(text, cfg["path"])
    if parsed["controller_type"] != cfg["controller_type"]:
        raise ValueError(f"{cfg['path']}: controller_type mismatch")
    reference_canonical, reference_extras = vdf_extract.extract_bindings(parsed)
    if reference_canonical != canonical_bindings:
        raise ValueError(f"{cfg['path']}: canonical bindings differ from manifest order contract")
    emissions, emission_extras = controller_group_emissions(parsed)
    projected_unique = {binding_key(row): {k: row[k] for k in ("preset", "source", "kind", "direction", "set", "action")} for row in emissions}
    projected = [projected_unique[k] for k in sorted(projected_unique)]
    if projected != reference_canonical:
        raise ValueError(f"{cfg['path']}: emission walk disagrees with extract_bindings")
    extra_projection = sorted(
        (
            {"preset": e["preset"], "source": e["source"], "input": e["input"], "binding": e["binding"]}
            for e in emission_extras
        ),
        key=lambda e: (e["preset"], e["source"], e["input"], e["binding"]),
    )
    if extra_projection != reference_extras:
        raise ValueError(f"{cfg['path']}: extra bindings disagree with extract_bindings")
    presets = [
        {
            "id": preset["id"],
            "name": preset["name"],
            "group_source_bindings": [
                {"group": gid, "source": source, "state": "active"}
                for gid, source in preset["group_source_bindings"]
            ],
        }
        for preset in parsed["presets"]
    ]
    activators = sorted(
        {row["activator"] for row in emissions if row["activator"]}
        | {extra["activator"] for extra in emission_extras if extra["activator"]}
    )
    public = {
        "file": cfg["path"],
        "controller_type": parsed["controller_type"],
        "title": parsed["title"],
        "description": description,
        "version": parsed["version"],
        "revision": parsed["revision"],
        "major_revision": str(mappings.get("major_revision", "")),
        "minor_revision": str(mappings.get("minor_revision", "")),
        "bytes": len(raw),
        "sha256": sha256_bytes(raw),
        "preset_names": [preset["name"] for preset in parsed["presets"]],
        "presets": presets,
        "groups": normalised_groups(parsed),
        "canonical_binding_count": len(projected),
        "extra_bindings": emission_extras,
        "activator_names": activators,
    }
    # Internal fields are stripped before output; kept for PS4 section reuse.
    internal = {
        "public": public,
        "parsed": parsed,
        "raw": raw,
        "emissions": emissions,
        "extras": emission_extras,
        "description": description,
    }
    return internal


def scan_vdf_tokens(steaminput_dir: Path) -> list[dict]:
    vdf_files = sorted(steaminput_dir.glob("*.vdf"), key=lambda p: p.name)
    texts = {path.name: path.read_text(encoding="utf-8") for path in vdf_files}
    patterns = [
        "layers",
        "gyro",
        "touchpad",
        "touch_menu",
        "flickstick",
        "radial_menu",
        "StickPadGyro",
        "Full_Press",
        "Soft_Press",
        "absolute_mouse",
        "joystick_move",
        "button_x",
        "button_y",
        "button_back",
    ]
    results: list[dict] = []
    for pattern in patterns:
        rx = re.compile('"' + re.escape(pattern) + '"', re.IGNORECASE)
        per_file: dict[str, int] = {}
        total = 0
        for name in sorted(texts):
            count = len(rx.findall(texts[name]))
            if count:
                per_file[name] = count
                total += count
        results.append({"quoted_pattern": pattern, "total_matches": total, "files": per_file})
    return results


# ---------------------------------------------------------------------------
# Shipping exe / scriptobjects evidence scans
# ---------------------------------------------------------------------------


def scan_exe(exe_path: Path) -> dict:
    raw = exe_path.read_bytes()
    record: dict = {
        "file": GAME_EXE_REL.as_posix(),
        "bytes": len(raw),
        "sha256": sha256_bytes(raw),
        "note": (
            "ASCII/UTF-16LE substring counts. Counts include generic Unreal reflection strings; "
            "first offsets are byte offsets inside the shipped exe (never committed)."
        ),
    }

    def scan_group(tokens: list[str]) -> list[dict]:
        rows = []
        for token in tokens:
            u8 = raw.count(token.encode("utf-8"))
            u16 = raw.count(token.encode("utf-16-le"))
            if u8 == 0 and u16 == 0:
                continue
            rows.append(
                {
                    "token": token,
                    "utf8_count": u8,
                    "utf16le_count": u16,
                    "first_utf8_offset": raw.find(token.encode("utf-8")) if u8 else None,
                    "first_utf16le_offset": raw.find(token.encode("utf-16-le")) if u16 else None,
                }
            )
        return rows

    record["token_groups"] = {
        "steam_input_bridge_objects": scan_group(STEAM_OBJECT_TOKENS),
        "settings_properties": scan_group(STEAM_PROPERTY_TOKENS),
        "subsystem_methods": scan_group(STEAM_METHOD_TOKENS),
        "steamworks_interface": scan_group(["SteamInput006", "SteamInternal_FindOrCreateUserInterface"]),
        "injection_and_trace": scan_group(STEAM_INJECTION_TOKENS),
    }

    anchor_token = "/Script/SteamInputBridge"
    anchor_bytes = anchor_token.encode("utf-16-le")
    anchor = raw.find(anchor_bytes)
    region: dict = {"anchor_token": anchor_token, "anchor_utf16le_offset": anchor, "strings": []}
    if anchor >= 0:
        start = max(0, anchor - 400)
        end = min(len(raw), anchor + 9500)
        seg = raw[start:end]
        for match in re.finditer(rb"(?:[\x20-\x7e]\x00){4,}", seg):
            text = match.group().decode("utf-16-le")
            if "Targeting" in text:
                break
            region["strings"].append({"offset": start + match.start(), "text": text})
        region["window"] = [start, end]
    record["reflected_region"] = region
    return record


def scan_scriptobjects(legacy_dir: Path) -> dict:
    path = legacy_dir / "scriptobjects.bin"
    raw = path.read_bytes()
    tokens = []
    for token in SCRIPT_OBJECT_TOKENS:
        count = raw.count(token.encode("utf-8"))
        if count:
            tokens.append({"token": token, "count": count})
    return {
        "file": "scriptobjects.bin",
        "bytes": len(raw),
        "sha256": sha256_bytes(raw),
        "tokens_scanned": len(SCRIPT_OBJECT_TOKENS),
        "tokens": tokens,
    }


def scan_cooked_references(legacy_dir: Path) -> dict:
    extensions = {".bin", ".uasset", ".uexp", ".umap"}
    files: list[Path] = []
    for root, dirs, names in os.walk(legacy_dir):
        dirs.sort()
        for name in sorted(names):
            if Path(name).suffix.lower() in extensions:
                files.append(Path(root) / name)
    files.sort(key=lambda p: p.relative_to(legacy_dir).as_posix())
    hits: dict[str, list[str]] = {needle: [] for needle in COOKED_REFERENCE_NEEDLES}
    encoded = [(needle, needle.encode("utf-8")) for needle in COOKED_REFERENCE_NEEDLES]
    total_bytes = 0
    for path in files:
        data = path.read_bytes()
        total_bytes += len(data)
        rel = path.relative_to(legacy_dir).as_posix()
        for needle, token in encoded:
            if token in data:
                hits[needle].append(rel)
    return {
        "scanned_files": len(files),
        "scanned_bytes": total_bytes,
        "extensions": sorted(extensions),
        "method": "byte substring search for UTF-8 asset/class tokens across legacy-extracted packages",
        "needles": [
            {"needle": needle, "count": len(hits[needle]), "files": hits[needle]}
            for needle in COOKED_REFERENCE_NEEDLES
        ],
    }


# ---------------------------------------------------------------------------
# Cooked native Enhanced Input / bridge assets
# ---------------------------------------------------------------------------


def legacy_relative_for(asset_file: str) -> str:
    if asset_file.startswith("Bacchus/"):
        return f"{GAME_ROOT_NAME}/Content/{asset_file}"
    if asset_file.startswith("Plugins/"):
        return f"{GAME_ROOT_NAME}/{asset_file}"
    return f"{GAME_ROOT_NAME}/Content/{asset_file}"


def legacy_asset_meta(asset_file: str, legacy_dir: Path) -> dict:
    rel = legacy_relative_for(asset_file)
    path = legacy_dir / rel
    if not path.is_file():
        raise FileNotFoundError(f"legacy cooked asset missing: {path}")
    raw = path.read_bytes()
    return {"legacy_file": rel, "legacy_bytes": len(raw), "legacy_sha256": sha256_bytes(raw)}


def build_input_action_record(asset: dict, domain: str, meta: dict) -> dict:
    primary = primary_export(asset)
    props = export_props(primary)
    triggers_node = props.get("Triggers") or {}
    trigger_items = triggers_node.get("items", []) if isinstance(triggers_node, dict) else []
    modifiers_node = props.get("Modifiers") or {}
    modifier_items = modifiers_node.get("items", []) if isinstance(modifiers_node, dict) else []
    triggers = [resolve_subobject(asset, ref, "trigger") for ref in trigger_items]
    modifiers = [resolve_subobject(asset, ref, "modifier") for ref in modifier_items]
    value_type_serialized = props.get("ValueType")
    return {
        "name": asset_basename(asset),
        "package": asset["package"],
        "domain": domain,
        "file": asset["file"],
        **meta,
        "class": asset["cooked_class"],
        "serialized_properties": props,
        "serialized_property_names": prop_names(primary),
        "value_type_serialized": value_type_serialized,
        "value_type_effective": value_type_serialized or "Boolean",
        "value_type_confidence": "confirmed" if value_type_serialized else "engine_default",
        "bTriggerWhenPaused_serialized": props.get("bTriggerWhenPaused"),
        "bConsumeInput_serialized": props.get("bConsumeInput"),
        "action_description_serialized": props.get("ActionDescription"),
        "modifiers": modifiers,
        "triggers": triggers,
    }


def build_imc_record(asset: dict, domain: str, meta: dict) -> dict:
    primary = primary_export(asset)
    props = export_props(primary)
    default_mappings = props.get("DefaultKeyMappings") or {}
    mappings_node = default_mappings.get("Mappings") or {}
    items = mappings_node.get("items", []) if isinstance(mappings_node, dict) else []
    mappings: list[dict] = []
    for index, item in enumerate(items):
        key_node = item.get("Key")
        key_name = key_node.get("KeyName") if isinstance(key_node, dict) else str(key_node)
        action_ref = item.get("Action")
        action_info = parse_ref(action_ref)
        modifier_items = (item.get("Modifiers") or {}).get("items", [])
        trigger_items = (item.get("Triggers") or {}).get("items", [])
        modifiers = [resolve_subobject(asset, ref, "modifier") for ref in modifier_items]
        triggers = [resolve_subobject(asset, ref, "trigger") for ref in trigger_items]
        mappings.append(
            {
                "index": index,
                "key": key_name,
                "action": action_info["object"],
                "action_package": action_info["package"],
                "action_ref": action_ref,
                "modifiers": modifiers,
                "triggers": triggers,
                "setting_behavior": item.get("SettingBehavior"),
                "player_mappable_key_settings": item.get("PlayerMappableKeySettings"),
            }
        )
    record = {
        "name": asset_basename(asset),
        "package": asset["package"],
        "domain": domain,
        "file": asset["file"],
        **meta,
        "class": asset["cooked_class"],
        "context_description_serialized": props.get("ContextDescription"),
        "serialized_property_names": prop_names(primary),
        "mapping_count": len(mappings),
        "mappings": mappings,
    }
    return record


def build_native_section(cooked: dict, legacy_dir: Path) -> dict:
    assets = cooked["assets"]
    if len(assets) != EXPECTED_ASSET_COUNT:
        raise ValueError(f"expected {EXPECTED_ASSET_COUNT} cooked input assets, got {len(assets)}")
    by_name: dict[str, dict] = {}
    for asset in assets:
        name = asset_basename(asset)
        if name in by_name:
            raise ValueError(f"duplicate cooked asset basename {name}")
        by_name[name] = asset

    meta_by_file: dict[str, dict] = {}
    for asset in assets:
        meta_by_file[asset["file"]] = legacy_asset_meta(asset["file"], legacy_dir)

    def domain_of(asset: dict) -> str:
        return "uinavigation" if asset["file"].startswith("Plugins/UINavigation/") else "gameplay"

    # --- asset manifest ---------------------------------------------------
    asset_manifest = []
    for asset in sorted(assets, key=lambda a: a["file"]):
        meta = meta_by_file[asset["file"]]
        asset_manifest.append(
            {
                "file": asset["file"],
                **meta,
                "package": asset["package"],
                "cooked_class": asset["cooked_class"],
                "export_count": len(asset["exports"]),
                "exports": [
                    {
                        "index": export["export_index"],
                        "name": export["name"],
                        "class": export["class"],
                        "property_names": prop_names(export),
                    }
                    for export in asset["exports"]
                ],
            }
        )

    # --- InputActions -----------------------------------------------------
    actions: list[dict] = []
    for name in EXPECTED_GAMEPLAY_ACTIONS + EXPECTED_UINAV_ACTIONS:
        asset = by_name.get(name)
        if asset is None or asset["cooked_class"] != "InputAction":
            raise ValueError(f"missing InputAction asset {name}")
        actions.append(build_input_action_record(asset, domain_of(asset), meta_by_file[asset["file"]]))
    actual_action_names = sorted(a["name"] for a in actions)
    expected_action_names = sorted(EXPECTED_GAMEPLAY_ACTIONS + EXPECTED_UINAV_ACTIONS)
    if actual_action_names != expected_action_names:
        raise ValueError(f"InputAction contract mismatch: {actual_action_names!r}")

    # --- InputMappingContexts --------------------------------------------
    context_assets = [a for a in assets if a["cooked_class"] == "InputMappingContext"]
    contexts: list[dict] = []
    for asset in sorted(context_assets, key=lambda a: asset_basename(a)):
        contexts.append(build_imc_record(asset, domain_of(asset), meta_by_file[asset["file"]]))
    context_by_name = {ctx["name"]: ctx for ctx in contexts}
    actual_context_names = sorted(context_by_name)
    if actual_context_names != sorted(EXPECTED_CONTEXT_COUNTS):
        raise ValueError(f"unexpected InputMappingContext set: {actual_context_names!r}")
    mapping_counts = {ctx["name"]: ctx["mapping_count"] for ctx in contexts}
    if mapping_counts != EXPECTED_CONTEXT_COUNTS:
        raise ValueError(f"unexpected mapping counts: {mapping_counts!r}")
    mapping_total = sum(mapping_counts.values())
    if mapping_total != EXPECTED_MAPPING_TOTAL:
        raise ValueError(f"expected {EXPECTED_MAPPING_TOTAL} mappings, got {mapping_total}")

    def mapping_signature(ctx: dict) -> list[tuple]:
        return [
            (
                m["key"],
                m["action"],
                tuple(mod["class"] for mod in m["modifiers"]),
                tuple(trig["class"] for trig in m["triggers"]),
            )
            for m in ctx["mappings"]
        ]

    if mapping_signature(context_by_name["IC_UINav"]) != mapping_signature(context_by_name["IMC_Menu"]):
        raise ValueError("IC_UINav mapping signature differs from IMC_Menu")

    # --- UINavEnhancedInputActions ---------------------------------------
    uinav_asset = by_name.get("UINavEnhancedInputActions")
    if uinav_asset is None or uinav_asset["cooked_class"] != "UINavEnhancedInputActions":
        raise ValueError("missing UINavEnhancedInputActions asset")
    uinav_primary = primary_export(uinav_asset)
    uinav_props = export_props(uinav_primary)
    uinav_refs = []
    for key, ref in uinav_props.items():
        info = parse_ref(ref)
        uinav_refs.append({"property": key, "action": info["object"], "package": info["package"]})
    if sorted(r["action"] for r in uinav_refs) != sorted(EXPECTED_UINAV_ACTIONS):
        raise ValueError("UINavEnhancedInputActions property set differs from expected UINav actions")
    uinav_actions_asset = {
        "name": "UINavEnhancedInputActions",
        "package": uinav_asset["package"],
        "file": uinav_asset["file"],
        **meta_by_file[uinav_asset["file"]],
        "class": uinav_asset["cooked_class"],
        "references": uinav_refs,
        "reference_count": len(uinav_refs),
    }

    # --- Data_InputConfig_Player -----------------------------------------
    input_config_asset = by_name.get("Data_InputConfig_Player")
    if input_config_asset is None or input_config_asset["cooked_class"] != "BCS_InputConfig":
        raise ValueError("missing Data_InputConfig_Player asset")
    config_primary = primary_export(input_config_asset)
    config_props = export_props(config_primary)
    ability_map = config_props.get("AbilityInputActions") or {}
    ability_entries = [
        {"tag": entry["key"].get("TagName") if isinstance(entry.get("key"), dict) else entry.get("key"), "value": entry.get("value")}
        for entry in ability_map.get("entries", [])
    ]
    input_config_record = {
        "name": "Data_InputConfig_Player",
        "package": input_config_asset["package"],
        "file": input_config_asset["file"],
        **meta_by_file[input_config_asset["file"]],
        "class": input_config_asset["cooked_class"],
        "serialized_property_names": prop_names(config_primary),
        "ability_input_actions": ability_entries,
        "ability_input_action_count": len(ability_entries),
    }

    # --- DA_SteamInputMappings_Player ------------------------------------
    da_asset = by_name.get("DA_SteamInputMappings_Player")
    if da_asset is None or da_asset["cooked_class"] != "SIB_SteamInputActionMappings":
        raise ValueError("missing DA_SteamInputMappings_Player asset")
    da_primary = primary_export(da_asset)
    da_props = export_props(da_primary)
    action_set_names = list((da_props.get("ActionSetNames") or {}).get("items", []))
    digital_mappings = []
    for item in (da_props.get("DigitalMappings") or {}).get("items", []):
        digital_mappings.append(
            {
                "steam_action_name": item["SteamActionName"],
                "emulated_key": item["EmulatedKey"]["KeyName"],
            }
        )
    analog_mappings = []
    for item in (da_props.get("AnalogMappings") or {}).get("items", []):
        analog_mappings.append(
            {
                "steam_action_name": item["SteamActionName"],
                "emulated_key_x": item["EmulatedKeyX"]["KeyName"],
                "emulated_key_y": item["EmulatedKeyY"]["KeyName"],
                "dead_zone": item["DeadZone"],
                "invert_y": item["bInvertY"],
            }
        )
    bridge_asset = {
        "name": "DA_SteamInputMappings_Player",
        "package": da_asset["package"],
        "file": da_asset["file"],
        **meta_by_file[da_asset["file"]],
        "class": da_asset["cooked_class"],
        "serialized_property_names": prop_names(da_primary),
        "action_set_names": action_set_names,
        "digital_mapping_count": len(digital_mappings),
        "digital_mappings": digital_mappings,
        "analog_mapping_count": len(analog_mappings),
        "analog_mappings": analog_mappings,
    }

    class_counts: dict[str, int] = {}
    for asset in assets:
        cls = asset["cooked_class"]
        class_counts[cls] = class_counts.get(cls, 0) + 1

    summary = {
        "asset_count": len(assets),
        "class_counts": {key: class_counts[key] for key in sorted(class_counts)},
        "input_actions": {
            "total": len(actions),
            "gameplay": sum(1 for a in actions if a["domain"] == "gameplay"),
            "uinavigation": sum(1 for a in actions if a["domain"] == "uinavigation"),
            "gameplay_names": list(EXPECTED_GAMEPLAY_ACTIONS),
            "uinavigation_names": list(EXPECTED_UINAV_ACTIONS),
        },
        "mapping_contexts": {
            "total": len(contexts),
            "gameplay": sum(1 for c in contexts if c["domain"] == "gameplay"),
            "uinavigation": sum(1 for c in contexts if c["domain"] == "uinavigation"),
            "mapping_counts": {name: mapping_counts[name] for name in EXPECTED_CONTEXT_COUNTS if name in mapping_counts},
            "mapping_total": mapping_total,
            "ic_uinav_equals_imc_menu": True,
        },
        "bridge_mappings": {
            "action_set_names": action_set_names,
            "digital": len(digital_mappings),
            "analog": len(analog_mappings),
            "total": len(digital_mappings) + len(analog_mappings),
        },
    }

    return {
        "summary": summary,
        "input_actions": actions,
        "mapping_contexts": contexts,
        "uinav_enhanced_input_actions": uinav_actions_asset,
        "input_config": input_config_record,
        "bridge_action_mappings": bridge_asset,
        "asset_manifest": asset_manifest,
    }


# ---------------------------------------------------------------------------
# PS4 DualShock 4 layout helpers (host header is the only local source)
# ---------------------------------------------------------------------------

PS4_LAYOUT_FIELDS = [
    ("cross", "Cross", "CROSS"),
    ("circle", "Circle", "CIRCLE"),
    ("square", "Square", "SQUARE"),
    ("triangle", "Triangle", "TRIANGLE"),
    ("up", "D-pad Up", "DPAD_UP"),
    ("right", "D-pad Right", "DPAD_RIGHT"),
    ("down", "D-pad Down", "DPAD_DOWN"),
    ("left", "D-pad Left", "DPAD_LEFT"),
    ("l1", "L1", "L1"),
    ("r1", "R1", "R1"),
    ("l2", "L2", "L2"),
    ("r2", "R2", "R2"),
    ("l3", "L3", "L3"),
    ("r3", "R3", "R3"),
    ("options", "Options", "OPTIONS"),
    ("touchpad", "Touchpad", "TOUCH_PAD"),
]
PS4_LABEL_BY_FIELD = {field: label for field, label, _sdk in PS4_LAYOUT_FIELDS}
PS4_SDK_BY_FIELD = {field: sdk for field, _label, sdk in PS4_LAYOUT_FIELDS}
PS4_FIELD_BY_LABEL = {label: field for field, label, _sdk in PS4_LAYOUT_FIELDS}

# VDF physical source -> PS4 pad layout field (only for button/dpad sources).
PS4_VDF_BUTTON_FIELDS = {
    "button_a": "cross",
    "button_b": "circle",
    "button_x": "square",
    "button_y": "triangle",
    "dpad_north": "up",
    "dpad_south": "down",
    "dpad_east": "right",
    "dpad_west": "left",
    "left_bumper": "l1",
    "right_bumper": "r1",
    "button_escape": "options",
}

# Unreal FKey gamepad names -> PS4 layout field.
PS4_UE_GAMEPAD_FIELDS = {
    "Gamepad_FaceButton_Bottom": "cross",
    "Gamepad_FaceButton_Right": "circle",
    "Gamepad_FaceButton_Left": "square",
    "Gamepad_FaceButton_Top": "triangle",
    "Gamepad_DPad_Up": "up",
    "Gamepad_DPad_Down": "down",
    "Gamepad_DPad_Left": "left",
    "Gamepad_DPad_Right": "right",
    "Gamepad_LeftShoulder": "l1",
    "Gamepad_RightShoulder": "r1",
    "Gamepad_Special_Right": "options",
}


def load_ps4_layout(header_path: Path) -> dict:
    text = header_path.read_text(encoding="utf-8")
    masks: dict[str, int] = {}
    for match in re.finditer(r"std::uint32_t\s+(\w+)\s*=\s*0x([0-9A-Fa-f]+)u;", text):
        masks[match.group(1)] = int(match.group(2), 16)
    expected = {field for field, _label, _sdk in PS4_LAYOUT_FIELDS}
    if set(masks) != expected:
        raise ValueError(f"Ps4PadLayout fields {sorted(masks)} != expected {sorted(expected)}")
    table = []
    for field, label, sdk in PS4_LAYOUT_FIELDS:
        table.append(
            {
                "layout_field": field,
                "physical": label,
                "openorbis_name": sdk,
                "mask": f"0x{masks[field]:08X}",
            }
        )
    return {
        "source_file": PS4_HEADER_REL.as_posix(),
        "source_sha256": sha256_bytes(header_path.read_bytes()),
        "confidence": "hypothesis",
        "note": (
            "Bit values copied from src/input/ps4_pad_hook.hpp (public OpenOrbis pad.h ScePadButtonDataOffset layout). "
            "No PS4 SDK header/toolchain was present in this workspace to re-verify them; isolated in overrideable Ps4PadLayout."
        ),
        "masks": masks,
        "table": table,
    }


def ps4_field_info(field: str, layout: dict) -> dict:
    return {
        "physical": PS4_LABEL_BY_FIELD[field],
        "sdk_button": PS4_SDK_BY_FIELD[field],
        "layout_field": field,
        "mask": f"0x{layout['masks'][field]:08X}",
    }


def vdf_binding_ps4_info(binding: dict, layout: dict) -> dict:
    source = binding["source"]
    kind = binding["kind"]
    direction = binding["direction"]
    if kind == "button":
        field = PS4_VDF_BUTTON_FIELDS.get(source)
        if field is None:
            return {"physical": source, "sdk_button": None, "layout_field": None, "mask": None}
        return ps4_field_info(field, layout)
    if kind == "stick_digital":
        return {
            "physical": f"Left Stick {direction.capitalize()}",
            "sdk_button": None,
            "layout_field": None,
            "mask": None,
            "stick_mode": "digital direction via VDF dpad group with joystick source (requires_click=0)",
        }
    if kind == "stick_analog":
        label = "Left Stick (analog)" if source == "left_stick" else "Right Stick (analog)"
        return {"physical": label, "sdk_button": None, "layout_field": None, "mask": None}
    raise ValueError(f"unhandled VDF binding kind {kind!r}")


def ue_gamepad_key_ps4_info(key: str, layout: dict) -> dict | None:
    field = PS4_UE_GAMEPAD_FIELDS.get(key)
    if field is not None:
        return ps4_field_info(field, layout)
    if key == "Gamepad_Left2D":
        return {"physical": "Left Stick (analog)", "sdk_button": None, "layout_field": None, "mask": None}
    if key == "Gamepad_Right2D":
        return {"physical": "Right Stick (analog)", "sdk_button": None, "layout_field": None, "mask": None}
    for prefix, label in (
        ("Gamepad_LeftStick_", "Left Stick "),
        ("Gamepad_RightStick_", "Right Stick "),
    ):
        if key.startswith(prefix):
            direction = key[len(prefix):]
            return {
                "physical": f"{label}{direction}",
                "sdk_button": None,
                "layout_field": None,
                "mask": None,
            }
    return None


# ---------------------------------------------------------------------------
# Logical action crosswalk
# ---------------------------------------------------------------------------

LOGICAL_SPECS = [
    {
        "id": "up",
        "category": "direction",
        "steam_actions": [("GameControls", "Up"), ("SearchControls", "Search_Up")],
        "summary": (
            "Directional up. Steam VDF: D-pad up in both sets; left stick also emits digital Up in GameControls "
            "(dpad group with joystick source). Native: IMC_Common IA_Select_Up (W, Gamepad_LeftStick_Up, Gamepad_DPad_Up), "
            "IMC_Menu/IC_UINav IA_MenuUp (W, Gamepad_DPad_Up); IMC_Search forward movement is IA_Move via W/Up arrow/left stick. "
            "Quirk: IMC_Common IA_Select_Up has no Up-arrow key while Left/Down/Right arrows are present."
        ),
        "ps4_behavior": (
            "D-pad Up (0x00000010) in both action sets. In GameControls, pushing the left stick up emits digital Up "
            "(VDF group 1 dpad with joystick source, requires_click=0). Native UI: D-pad Up drives IMC_Menu/IC_UINav "
            "IA_MenuUp and (with left stick up) IMC_Common IA_Select_Up. In SearchControls forward movement is analog Move "
            "on the left stick, not digital Up."
        ),
    },
    {
        "id": "down",
        "category": "direction",
        "steam_actions": [("GameControls", "Down"), ("SearchControls", "Search_Down")],
        "summary": (
            "Directional down. Steam VDF: D-pad down in both sets; left stick down also emits digital Down in GameControls. "
            "Native: IMC_Common IA_Select_Down (S, Down arrow, Gamepad_LeftStick_Down, Gamepad_DPad_Down), "
            "IMC_Menu/IC_UINav IA_MenuDown (S, Gamepad_DPad_Down); IMC_Search IA_Move back (S/Down arrow, Gamepad_Left2D)."
        ),
        "ps4_behavior": (
            "D-pad Down (0x00000040) in both action sets; GameControls left stick down emits digital Down. "
            "UI: D-pad Down (IMC_Menu/IC_UINav IA_MenuDown) or left stick down (IMC_Common IA_Select_Down); "
            "SearchControls left stick down is analog Move backward."
        ),
    },
    {
        "id": "left",
        "category": "direction",
        "steam_actions": [("GameControls", "Left"), ("SearchControls", "Search_Left")],
        "summary": (
            "Directional left. Steam VDF: D-pad left in both sets; left stick left also emits digital Left in GameControls. "
            "Native: IMC_Common IA_Select_Left (A, Left arrow, Gamepad_DPad_Left, Gamepad_LeftStick_Left), "
            "IMC_Menu/IC_UINav IA_MenuLeft (A, Gamepad_DPad_Left); IMC_Search IA_Move left (A/Left arrow, Gamepad_Left2D)."
        ),
        "ps4_behavior": (
            "D-pad Left (0x00000080) in both action sets; GameControls left stick left emits digital Left. "
            "UI: D-pad Left or left stick left (IMC_Common); menu uses D-pad Left. SearchControls left stick left is analog Move left."
        ),
    },
    {
        "id": "right",
        "category": "direction",
        "steam_actions": [("GameControls", "Right"), ("SearchControls", "Search_Right")],
        "summary": (
            "Directional right. Steam VDF: D-pad right in both sets; left stick right also emits digital Right in GameControls. "
            "Native: IMC_Common IA_Select_Right (D, Right arrow, Gamepad_LeftStick_Right, Gamepad_DPad_Right), "
            "IMC_Menu/IC_UINav IA_MenuRight (D, Gamepad_DPad_Right); IMC_Search IA_Move right (D/Right arrow, Gamepad_Left2D)."
        ),
        "ps4_behavior": (
            "D-pad Right (0x00000020) in both action sets; GameControls left stick right emits digital Right. "
            "UI: D-pad Right or left stick right (IMC_Common); menu uses D-pad Right. SearchControls left stick right is analog Move right."
        ),
    },
    {
        "id": "interact",
        "category": "gameplay_confirm",
        "steam_actions": [("GameControls", "Interact"), ("SearchControls", "Search_Interact")],
        "summary": (
            "Interact / Confirm. Steam VDF: button_a in both sets, bridge emulates Gamepad_FaceButton_Bottom (Cross). "
            "Native gameplay: IMC_MainGame IA_Interact = Cross, SpaceBar, Enter; IMC_Search IA_Interact = Cross, E, SpaceBar, Enter. "
            "UI confirm: IMC_Common IA_Common_Next = LMB, Enter, SpaceBar, Cross; IMC_Menu/IC_UINav IA_MenuSelect = Enter, SpaceBar, Cross."
        ),
        "ps4_behavior": (
            "Cross (0x00004000, VDF button_a) triggers Interact in GameControls, Search_Interact in SearchControls, "
            "IA_Interact in IMC_MainGame and IMC_Search, and IA_MenuSelect / IA_Common_Next in UI contexts. "
            "Keyboard E maps to Interact only in IMC_Search; native main-game Interact also accepts SpaceBar and Enter."
        ),
    },
    {
        "id": "back",
        "category": "back_cancel",
        "steam_actions": [("GameControls", "Back"), ("SearchControls", "Search_Back")],
        "summary": (
            "Back / Cancel. Steam VDF: button_b in both sets, bridge emulates Gamepad_FaceButton_Right (Circle). "
            "Native: IMC_Menu and IC_UINav IA_MenuReturn = Escape, Tab, Gamepad_FaceButton_Right. "
            "IMC_Search has no IA_MenuReturn / Search_Back-equivalent native mapping in the cooked assets."
        ),
        "ps4_behavior": (
            "Circle (0x00002000, VDF button_b) drives Back / Search_Back in Steam Input sets and IA_MenuReturn "
            "(cancel/return) in IMC_Menu/IC_UINav. Search mode has no native IMC_Search back mapping; drive Search_Back "
            "from the action-set state machine (Circle/set switch) or another game-level cancel path."
        ),
    },
    {
        "id": "menu",
        "category": "system_menu",
        "steam_actions": [("GameControls", "Menu"), ("SearchControls", "Search_Menu")],
        "summary": (
            "Menu / open settings. Steam VDF: button_escape in both sets, bridge emulates Gamepad_Special_Right (Options). "
            "Native: IMC_SettingMenu IA_OpenSettingMenu = Escape, Gamepad_Special_Right, O; DefaultGame UserSettings set "
            "OpenSettingMenuAction=IA_OpenSettingMenu, OpenSettingMenuMappingContext=IMC_SettingMenu, priority -10."
        ),
        "ps4_behavior": (
            "Options (0x00000008, VDF button_escape) triggers Menu / Search_Menu and native IA_OpenSettingMenu. "
            "Open the setting menu (IMC_SettingMenu at priority -10) with Options. GameMenu uses IMC_Menu; both InGame and "
            "Menu Steam action sets are configured as GameControls in SIB_SteamInputSettings."
        ),
    },
    {
        "id": "tab_previous",
        "category": "ui_tab",
        "steam_actions": [("GameControls", "TabLeft"), ("SearchControls", "Search_TabLeft")],
        "summary": (
            "Previous Tab. Steam VDF: left_bumper in both sets, bridge emulates Gamepad_LeftShoulder. "
            "Native UI: IMC_Menu and IC_UINav IA_MenuPrevious = Q, Gamepad_LeftShoulder (Q on keyboard)."
        ),
        "ps4_behavior": (
            "L1 (0x00000400, VDF left_bumper) triggers TabLeft / Search_TabLeft and native UI IA_MenuPrevious."
        ),
    },
    {
        "id": "tab_next",
        "category": "ui_tab",
        "steam_actions": [("GameControls", "TabRight"), ("SearchControls", "Search_TabRight")],
        "summary": (
            "Next Tab. Steam VDF: right_bumper in both sets, bridge emulates Gamepad_RightShoulder. "
            "Native UI: IMC_Menu and IC_UINav IA_MenuNext = E, Gamepad_RightShoulder (E on keyboard)."
        ),
        "ps4_behavior": (
            "R1 (0x00000800, VDF right_bumper) triggers TabRight / Search_TabRight and native UI IA_MenuNext."
        ),
    },
    {
        "id": "camera",
        "category": "analog_camera",
        "steam_actions": [("GameControls", "Camera"), ("SearchControls", "Search_Camera")],
        "summary": (
            "Camera look (analog). Steam VDF: right_joystick joystick_move for Camera and Search_Camera; bridge analog "
            "mapping emulates Gamepad_RightX/Gamepad_RightY with DeadZone 0.05 and bInvertY=true. Native: IMC_MainGame "
            "Gamepad_Right2D feeds IA_LookGamepad (DeadZone + exponential curve ^2 + Scalar X=90,Y=70,Z=1) and IA_Look "
            "(Y negated + DeadZone), Mouse2D feeds IA_Look; IMC_Search Gamepad_Right2D feeds IA_Look (Y negated + DeadZone "
            "+ LookSettings Device=Gamepad), Mouse2D feeds IA_Look (LookSettings_0). See camera_gyro_touchpad."
        ),
        "ps4_behavior": (
            "Right stick analog in both GameControls and SearchControls (raw bytes 0..255 -> x right, y up). Apply the "
            "native camera pipeline: deadzone (legacy AxisConfig 0.25 for Gamepad_RightX/Y; IMC DeadZone default assumption), "
            "invert Y (Negate bY / bridge bInvertY=true), and main-game response curve exponent 2 with scalar X=90, Y=70. "
            "Mouse look exists only for host/PC fallback."
        ),
    },
    {
        "id": "move",
        "category": "analog_move",
        "steam_actions": [("SearchControls", "Move")],
        "summary": (
            "Analog movement (SearchControls only). Steam VDF: left_joystick joystick_move -> Move; bridge emulates "
            "Gamepad_LeftX/Gamepad_LeftY with DeadZone 0.05 and bInvertY=false. Native IMC_Search IA_Move: keyboard "
            "W/Up forward, S/Down back, A/Left left, D/Right right using SwizzleAxis/Negate modifiers; Gamepad_Left2D "
            "with DeadZone + Scalar. GameControls has no Move action: left stick is a digital D-pad source there."
        ),
        "ps4_behavior": (
            "Left stick analog in SearchControls only: x right, y up; deadzone 0.25 from DefaultInput AxisConfig and "
            "IMC DeadZone; feeds MoveStick in src/input or IA_Move equivalent. In GameControls the same left stick is "
            "read as a digital D-pad (threshold 0.5 default host stick_as_dpad_threshold) producing Up/Down/Left/Right."
        ),
    },
    {
        "id": "ui_common_next",
        "category": "ui_common",
        "title_english": "Advance / Next Prompt (UI)",
        "steam_actions": [],
        "summary": (
            "IA_Common_Next: IMC_Common = LeftMouseButton, Enter, SpaceBar, Gamepad_FaceButton_Bottom; "
            "InputTriggerDown_1; referenced by DefaultGame NextInputAction for Chobi text advance."
        ),
        "ps4_behavior": (
            "Cross (0x00004000) or host LMB/Enter/Space advances dialogue/prompts through IA_Common_Next; "
            "in menus Cross selects via IA_MenuSelect."
        ),
    },
    {
        "id": "ui_menu_select",
        "category": "ui_menu",
        "title_english": "Menu Select / Confirm (UI)",
        "steam_actions": [],
        "summary": (
            "IA_MenuSelect: IMC_Menu and IC_UINav = Enter, SpaceBar, Gamepad_FaceButton_Bottom; InputTriggerDown_1; "
            "bTriggerWhenPaused=true, bConsumeInput=false in both UINavigation and IMC_Menu contexts."
        ),
        "ps4_behavior": (
            "Cross (0x00004000) confirms the focused UI element via IA_MenuSelect (IMC_Menu / IC_UINav)."
        ),
    },
    {
        "id": "ui_mouse_move",
        "category": "ui_pointer",
        "title_english": "UI Mouse Pointer (UI)",
        "steam_actions": [],
        "summary": (
            "IA_MouseMove: IMC_Common Mouse2D -> IA_MouseMove; Mouse2D AxisConfig DeadZone 0, Sensitivity 0.07 in "
            "DefaultInput.ini. UINavigation DefaultUINavSettings moves mouse to button center via EnhancedInputContext=IMC_Menu."
        ),
        "ps4_behavior": (
            "No native PS4 pointer binding (touchpad/stick-as-pointer) exists in cooked data. Use D-pad/left stick "
            "navigation via UINavigation (UINavGameViewportClient, CommonInput.EnableGamepadPlatformCursor=1); "
            "touchpad-as-pointer would be a port-specific extension, not original behaviour."
        ),
    },
    {
        "id": "debug_toggle_menu",
        "category": "debug",
        "title_english": "Toggle Debug Menu (Debug)",
        "steam_actions": [],
        "summary": (
            "IMC_Debug (priority 100): Enter -> IA_ToggleDebugMenu_Trigger with InputTriggerChordAction "
            "(ChordAction=IA_ToggleDebugMenu_Hold) + InputTriggerPressed; LeftShift / RightShift -> IA_ToggleDebugMenu_Hold "
            "with InputTriggerHold (HoldTimeThreshold=0.0)."
        ),
        "ps4_behavior": (
            "No gamepad binding in IMC_Debug (keyboard-only Shift+Enter chord in the original). On PS4 debug builds "
            "this chord is unavailable unless a port-specific shortcut is added; keep disabled in shipping."
        ),
    },
]

UNMAPPED_NATIVE_KEYS: dict[str, str] = {}


def classify_native_mapping(context: str, mapping: dict) -> tuple[str, str]:
    action = mapping["action"]
    key = mapping["key"]
    if context == "IMC_Common":
        simple = {
            "IA_Common_Next": ("ui_common_next", "advance/next prompt"),
            "IA_MouseMove": ("ui_mouse_move", "UI mouse pointer delta"),
            "IA_Select_Up": ("up", "UI select up"),
            "IA_Select_Down": ("down", "UI select down"),
            "IA_Select_Left": ("left", "UI select left"),
            "IA_Select_Right": ("right", "UI select right"),
        }
        if action in simple:
            return simple[action]
    if context == "IMC_MainGame":
        if action == "IA_Interact":
            return "interact", "gameplay interact"
        if action == "IA_LookGamepad":
            return "camera", "gameplay camera look (gamepad processed path: deadzone, exp curve, scalar)"
        if action == "IA_Look":
            if key == "Mouse2D":
                return "camera", "gameplay camera look (mouse)"
            return "camera", "gameplay camera look (gamepad alternate path: Y negated, deadzone)"
    if context == "IMC_Search":
        if action == "IA_Move":
            by_key = {
                "W": "move forward (keyboard)",
                "Up": "move forward (keyboard arrow)",
                "S": "move back (keyboard)",
                "Down": "move back (keyboard arrow)",
                "A": "move left (keyboard)",
                "Left": "move left (keyboard arrow)",
                "D": "move right (keyboard)",
                "Right": "move right (keyboard arrow)",
                "Gamepad_Left2D": "analog move (left stick)",
            }
            if key in by_key:
                return "move", by_key[key]
        if action == "IA_Interact":
            return "interact", "search-mode interact"
        if action == "IA_Look":
            if key == "Mouse2D":
                return "camera", "search camera look (mouse)"
            return "camera", "search camera look (gamepad: Y negated, deadzone, LookSettings Gamepad)"
    if context in ("IMC_Menu", "IC_UINav"):
        dirs = {
            "IA_MenuUp": "up",
            "IA_MenuDown": "down",
            "IA_MenuLeft": "left",
            "IA_MenuRight": "right",
        }
        prefix = "menu" if context == "IMC_Menu" else "UINavigation"
        if action in dirs:
            return dirs[action], f"{prefix} navigate {dirs[action]}"
        if action == "IA_MenuSelect":
            return "ui_menu_select", "menu select/confirm"
        if action == "IA_MenuReturn":
            return "back", "menu return/cancel"
        if action == "IA_MenuNext":
            return "tab_next", "next tab"
        if action == "IA_MenuPrevious":
            return "tab_previous", "previous tab"
    if context == "IMC_SettingMenu" and action == "IA_OpenSettingMenu":
        return "menu", "open setting menu"
    if context == "IMC_Debug":
        if action == "IA_ToggleDebugMenu_Trigger":
            return "debug_toggle_menu", "debug menu chord trigger (Enter + Shift hold)"
        if action == "IA_ToggleDebugMenu_Hold":
            return "debug_toggle_menu", "debug menu chord hold modifier"
    raise ValueError(f"unclassified native mapping: {context}/{action} key={key}")


def group_input_keys(mappings: list[dict], predicate, kind: str) -> list[dict]:
    order: list[str] = []
    table: dict[str, dict] = {}
    for mapping in mappings:
        key = mapping["key"]
        if not predicate(key):
            continue
        if key not in table:
            table[key] = {"key": key, "kind": kind, "uses": []}
            order.append(key)
        table[key]["uses"].append(
            {
                "context": mapping["context"],
                "action": mapping["action"],
                "semantic": mapping["semantic"],
            }
        )
    return [table[key] for key in order]


def build_logical_section(
    manifest: dict,
    bridge_asset: dict,
    contexts: list[dict],
    ps4_emissions: list[dict],
    layout: dict,
) -> tuple[dict, list[dict]]:
    action_info: dict[tuple[str, str], dict] = {}
    all_vdf_actions: list[tuple[str, str]] = []
    for action_set in manifest["action_sets"]:
        for action in action_set["actions"]:
            entry = {
                "action_set": action_set["name"],
                "action_set_title_english": action_set["title_english"],
                "action_set_title_japanese": action_set["title_japanese"],
                "action": action["name"],
                "kind": action["kind"],
                "title_key": action["title_key"],
                "title_english": action["title_english"],
                "title_japanese": action["title_japanese"],
                "input_mode": action["input_mode"],
            }
            action_info[(action_set["name"], action["name"])] = entry
            all_vdf_actions.append((action_set["name"], action["name"]))
    if len(all_vdf_actions) != EXPECTED_VDF_ACTION_COUNT:
        raise ValueError(f"expected {EXPECTED_VDF_ACTION_COUNT} VDF actions, got {len(all_vdf_actions)}")

    covered_vdf = [pair for spec in LOGICAL_SPECS for pair in spec["steam_actions"]]
    if sorted(covered_vdf) != sorted(all_vdf_actions):
        raise ValueError("logical crosswalk does not cover every VDF action exactly")
    if len(covered_vdf) != len(set(covered_vdf)):
        raise ValueError("logical crosswalk maps a VDF action more than once")

    bridge_by_action: dict[str, list[dict]] = {}
    for item in bridge_asset["digital_mappings"]:
        bridge_by_action.setdefault(item["steam_action_name"], []).append(
            {"type": "digital", "emulated_keys": [item["emulated_key"]]}
        )
    for item in bridge_asset["analog_mappings"]:
        bridge_by_action.setdefault(item["steam_action_name"], []).append(
            {
                "type": "analog",
                "emulated_keys": [item["emulated_key_x"], item["emulated_key_y"]],
                "dead_zone": item["dead_zone"],
                "invert_y": item["invert_y"],
            }
        )
    mapped_bridge_actions = sorted(bridge_by_action)
    vdf_action_names = sorted({name for _set_name, name in all_vdf_actions})
    if mapped_bridge_actions != vdf_action_names:
        raise ValueError(
            f"bridge DA mapping mismatch: missing={sorted(set(vdf_action_names) - set(mapped_bridge_actions))}, "
            f"extra={sorted(set(mapped_bridge_actions) - set(vdf_action_names))}"
        )

    ps4_emission_index: dict[tuple, dict] = {}
    for emission in ps4_emissions:
        key = (
            emission["preset"],
            emission["source"],
            emission["kind"],
            emission["direction"],
            emission["set"],
            emission["action"],
        )
        ps4_emission_index[key] = emission

    canonical = manifest["canonical_bindings"]
    if len(canonical) != EXPECTED_CANONICAL_BINDINGS:
        raise ValueError(f"expected {EXPECTED_CANONICAL_BINDINGS} canonical bindings, got {len(canonical)}")

    context_by_name = {ctx["name"]: ctx for ctx in contexts}
    enriched: list[dict] = []
    counts_by_logical: dict[str, int] = {}
    for context_name in CONTEXT_ORDER:
        ctx = context_by_name[context_name]
        for mapping in ctx["mappings"]:
            logical_id, semantic = classify_native_mapping(context_name, mapping)
            record = {
                "context": context_name,
                "domain": ctx["domain"],
                "mapping_index": mapping["index"],
                "key": mapping["key"],
                "action": mapping["action"],
                "action_package": mapping["action_package"],
                "modifiers": mapping["modifiers"],
                "triggers": mapping["triggers"],
                "semantic": semantic,
                "_logical": logical_id,
            }
            enriched.append(record)
            counts_by_logical[logical_id] = counts_by_logical.get(logical_id, 0) + 1
    if len(enriched) != EXPECTED_MAPPING_TOTAL:
        raise ValueError(f"native mapping assignment count {len(enriched)} != {EXPECTED_MAPPING_TOTAL}")
    known_ids = {spec["id"] for spec in LOGICAL_SPECS}
    if set(counts_by_logical) - known_ids:
        raise ValueError(f"mapping assigned to unknown logical ids: {sorted(set(counts_by_logical) - known_ids)}")

    logical_actions: list[dict] = []
    for spec in LOGICAL_SPECS:
        logical_id = spec["id"]
        steam_actions_out: list[dict] = []
        vdf_ps4_bindings: list[dict] = []
        emulated_entries: list[dict] = []
        emulated_keys: list[str] = []
        first_info = None
        for set_name, action_name in spec["steam_actions"]:
            info = action_info[(set_name, action_name)]
            if first_info is None:
                first_info = info
            bindings_for_action = []
            for b in canonical:
                if b["set"] == set_name and b["action"] == action_name and b["preset"] == set_name:
                    bindings_for_action.append(
                        {
                            "preset": b["preset"],
                            "source": b["source"],
                            "kind": b["kind"],
                            "direction": b["direction"],
                        }
                    )
                    key = (b["preset"], b["source"], b["kind"], b["direction"], b["set"], b["action"])
                    emission = ps4_emission_index.get(key)
                    ps4_info = vdf_binding_ps4_info(b, layout)
                    vdf_ps4_bindings.append(
                        {
                            **ps4_info,
                            "preset": b["preset"],
                            "group": emission["group"] if emission else None,
                            "group_source": emission["group_source"] if emission else None,
                            "mode": emission["mode"] if emission else None,
                            "activator": emission["activator"] if emission else None,
                            "source": b["source"],
                            "kind": b["kind"],
                            "direction": b["direction"],
                            "set": b["set"],
                            "action": b["action"],
                        }
                    )
            bridge_entries = bridge_by_action.get(action_name, [])
            emulated_entries.extend(bridge_entries)
            for entry in bridge_entries:
                for key_name in entry["emulated_keys"]:
                    if key_name not in emulated_keys:
                        emulated_keys.append(key_name)
            steam_actions_out.append(
                {
                    **info,
                    "bindings": bindings_for_action,
                    "ps4_bindings": [row for row in vdf_ps4_bindings if row["set"] == set_name and row["action"] == action_name],
                    "bridge_emulated": bridge_entries,
                }
            )
        # de-duplicate analog emulated entries appended once per action (already unique per action)
        native_records = [
            {k: v for k, v in row.items() if k != "_logical"} for row in enriched if row["_logical"] == logical_id
        ]
        keyboard_mouse = group_input_keys(
            native_records,
            lambda key: not key.startswith("Gamepad_") and not key.startswith("Mouse"),
            "keyboard",
        ) + group_input_keys(native_records, lambda key: key.startswith("Mouse"), "mouse")
        gamepad = group_input_keys(native_records, lambda key: key.startswith("Gamepad_"), "gamepad")

        ps4_native_bindings = []
        for row in native_records:
            ps4_info = ue_gamepad_key_ps4_info(row["key"], layout)
            if ps4_info is None:
                continue
            ps4_native_bindings.append(
                {
                    **ps4_info,
                    "context": row["context"],
                    "action": row["action"],
                    "key": row["key"],
                    "semantic": row["semantic"],
                    "modifier_classes": [mod["class"] for mod in row["modifiers"]],
                    "trigger_classes": [trig["class"] for trig in row["triggers"]],
                }
            )

        controls_order: list[str] = []
        controls_table: dict[str, dict] = {}

        def add_control(info: dict, seen_in: str):
            label = info["physical"]
            if label not in controls_table:
                controls_table[label] = {
                    "physical": label,
                    "sdk_button": info.get("sdk_button"),
                    "mask": info.get("mask"),
                    "layout_field": info.get("layout_field"),
                    "seen_in": [],
                }
                controls_order.append(label)
            entry = controls_table[label]
            if seen_in not in entry["seen_in"]:
                entry["seen_in"].append(seen_in)
            if entry["sdk_button"] is None and info.get("sdk_button") is not None:
                entry["sdk_button"] = info.get("sdk_button")
                entry["mask"] = info.get("mask")
                entry["layout_field"] = info.get("layout_field")

        for binding in vdf_ps4_bindings:
            add_control(binding, f"vdf:{binding['set']}/{binding['action']}")
        for binding in ps4_native_bindings:
            add_control(binding, f"native:{binding['context']}/{binding['action']}")
        controls = [controls_table[label] for label in controls_order]

        title_english = spec.get("title_english") or (first_info["title_english"] if first_info else logical_id)
        title_japanese = first_info["title_japanese"] if first_info else None

        evidence: list[str] = []
        for set_name, action_name in spec["steam_actions"]:
            evidence.append(f"Config/SteamInput/{MANIFEST_FILE}#actions/{set_name}/{action_name}")
        if spec["steam_actions"]:
            groups = sorted({str(row["group"]) for row in vdf_ps4_bindings if row["group"] is not None}, key=int)
            if groups:
                evidence.append(f"Config/SteamInput/{PS4_VDF_FILE}#group/{','.join(groups)}")
            evidence.append("Config/SteamInput/*_controller.vdf#canonical_bindings (identical across all 9 controller VDFs)")
        if emulated_entries:
            evidence.append("analysis/input/cooked_input_assets.json#Bacchus/Gameplay/Input/DA_SteamInputMappings_Player.uasset")
        for ctx_name, action_name in sorted({(row["context"], row["action"]) for row in native_records}, key=lambda pair: (CONTEXT_ORDER.index(pair[0]), pair[1])):
            ctx = context_by_name[ctx_name]
            rel = ctx["file"]
            evidence.append(f"analysis/input/cooked_input_assets.json#{rel}:{action_name}")

        logical_actions.append(
            {
                "id": logical_id,
                "title_english": title_english,
                "title_japanese": title_japanese,
                "category": spec["category"],
                "summary": spec["summary"],
                "steam_input": {
                    "actions": steam_actions_out,
                    "bridge_emulated_keys": emulated_keys,
                    "bridge_mappings": emulated_entries,
                },
                "native_enhanced_input": native_records,
                "keyboard_mouse": keyboard_mouse,
                "gamepad": gamepad,
                "ps4_dualshock4": {
                    "controls": controls,
                    "vdf_bindings": vdf_ps4_bindings,
                    "native_bindings": ps4_native_bindings,
                    "behavior": spec["ps4_behavior"],
                },
                "evidence": evidence,
            }
        )

    # Confirm arrow-key asymmetry in IMC_Common directly from the parsed data.
    common_ctx = context_by_name["IMC_Common"]
    keys_by_select_action: dict[str, list[str]] = {}
    for mapping in common_ctx["mappings"]:
        if mapping["action"].startswith("IA_Select_"):
            keys_by_select_action.setdefault(mapping["action"], []).append(mapping["key"])
    arrow_asymmetry = {
        "action": "IMC_Common/IA_Select_Up",
        "keys": keys_by_select_action.get("IA_Select_Up", []),
        "missing_arrow_key": "Up" if "Up" not in keys_by_select_action.get("IA_Select_Up", []) else None,
        "comparison": {
            action: keys_by_select_action.get(action, [])
            for action in ("IA_Select_Up", "IA_Select_Down", "IA_Select_Left", "IA_Select_Right")
        },
        "note": (
            "Up-arrow is absent from IA_Select_Up while Down/Left/Right arrows are bound to the other Select actions; "
            "quirk is confirmed from serialized cooked IMC_Common data and may affect keyboard Up navigation."
        ),
    }

    section = {
        "summary": {
            "logical_action_count": len(logical_actions),
            "core_vdf_logical_actions": sum(1 for spec in LOGICAL_SPECS if spec["steam_actions"]),
            "vdf_actions_covered": len(covered_vdf),
            "native_mapping_assignments": len(enriched),
            "native_mapping_assignment_counts": {
                spec["id"]: counts_by_logical.get(spec["id"], 0) for spec in LOGICAL_SPECS
            },
            "bridge_mapped_vdf_actions": len(mapped_bridge_actions),
            "vdf_actions_missing_from_bridge": sorted(set(vdf_action_names) - set(mapped_bridge_actions)),
            "keyboard_mouse_keys_used": sorted(
                {
                    row["key"]
                    for row in enriched
                    if not row["key"].startswith("Gamepad_")
                }
            ),
            "gamepad_keys_used": sorted({row["key"] for row in enriched if row["key"].startswith("Gamepad_")}),
        },
        "asymmetries": [
            arrow_asymmetry,
            {
                "issue": "GameControls has no Move action; left stick is digital D-pad only in GameControls",
                "evidence": "game_actions_4150720.vdf GameControls actions; ps4_controller.vdf preset 0 group 1 dpad(joystick); no IA_Move in IMC_MainGame",
            },
            {
                "issue": "SearchControls defines Search_Back, but IMC_Search has no native back/IA_MenuReturn mapping",
                "evidence": "ps4_controller.vdf SearchControls Search_Back (button_b); IMC_Search mappings list",
            },
            {
                "issue": "SearchControls bridge maps Search_Interact only from button_a (Cross), while native IMC_Search IA_Interact also binds E, SpaceBar and Enter",
                "evidence": "DA_SteamInputMappings_Player digital Search_Interact -> Gamepad_FaceButton_Bottom; IMC_Search IA_Interact rows",
            },
            {
                "issue": "Native IMC_MainGame has no keyboard/gamepad directional action; only camera/interact and UI select contexts",
                "evidence": "IMC_MainGame 6 mappings (camera + IA_Interact)",
            },
        ],
        "actions": logical_actions,
    }
    return section, enriched


# ---------------------------------------------------------------------------
# Camera / gyro / touchpad
# ---------------------------------------------------------------------------


def scan_lookup(vdf_scan: list[dict], pattern: str) -> dict:
    for row in vdf_scan:
        if row["quoted_pattern"].lower() == pattern.lower():
            return row
    raise ValueError(f"quoted VDF pattern {pattern!r} was not scanned")


def axis_entries_for(default_input: dict, names: list[str]) -> dict:
    wanted = set(names)
    added = [
        {"line": a["line"], "axis_key_name": a["axis_key_name"], "properties": a["properties"]}
        for a in default_input["axis_configs"]["added"]
        if a["axis_key_name"] in wanted
    ]
    removed = [
        {"line": a["line"], "axis_key_name": a["axis_key_name"], "properties": a["properties"]}
        for a in default_input["axis_configs"]["removed"]
        if a["axis_key_name"] in wanted
    ]
    return {"removed": removed, "added": added}


def build_camera_gyro_touchpad(
    native: dict,
    default_input: dict,
    vdf_scan: list[dict],
    layout: dict,
) -> dict:
    camera_rows: list[dict] = []
    for ctx in native["mapping_contexts"]:
        if ctx["name"] not in ("IMC_MainGame", "IMC_Search"):
            continue
        for mapping in ctx["mappings"]:
            if mapping["action"] not in ("IA_Look", "IA_LookGamepad"):
                continue
            if mapping["key"] not in ("Gamepad_Right2D", "Mouse2D", "MouseX", "MouseY"):
                continue
            modifiers = []
            for mod in mapping["modifiers"]:
                modifiers.append(
                    {
                        "class": mod["class"],
                        "subobject": mod["subobject"],
                        "serialized_properties": mod["serialized_properties"],
                        "effective": mod.get("effective"),
                        "effective_note": mod.get("effective_note"),
                        "effective_confidence": mod.get("effective_confidence"),
                    }
                )
            camera_rows.append(
                {
                    "context": ctx["name"],
                    "action": mapping["action"],
                    "action_package": mapping["action_package"],
                    "key": mapping["key"],
                    "mapping_index": mapping["index"],
                    "modifiers": modifiers,
                    "triggers": mapping["triggers"],
                    "evidence": f"analysis/input/cooked_input_assets.json#{ctx['file']}:{mapping['action']}",
                }
            )

    look_action = next(a for a in native["input_actions"] if a["name"] == "IA_LookGamepad")
    axis_names = [
        "Gamepad_RightX",
        "Gamepad_RightY",
        "Gamepad_LeftX",
        "Gamepad_LeftY",
        "MouseX",
        "MouseY",
        "Mouse2D",
    ]
    settings = default_input["settings"]
    gyro_scan = scan_lookup(vdf_scan, "gyro")
    touchpad_scan = scan_lookup(vdf_scan, "touchpad")
    touch_menu_scan = scan_lookup(vdf_scan, "touch_menu")
    return {
        "camera": {
            "ps4_control": "Right stick analog (DualShock 4 right_x/right_y) in both GameControls and SearchControls.",
            "steam_input_chain": {
                "vdf_actions": [
                    "GameControls/Camera (right_stick joystick_move, group 2)",
                    "SearchControls/Search_Camera (right_stick joystick_move, group 7)",
                ],
                "bridge_emulation": (
                    "DA_SteamInputMappings_Player analog mapping: Camera and Search_Camera -> "
                    "Gamepad_RightX/Gamepad_RightY, DeadZone=0.05, bInvertY=true"
                ),
                "confidence": "confirmed",
            },
            "native_chain": camera_rows,
            "action_asset_modifiers": [
                {
                    "action": look_action["name"],
                    "modifiers": look_action["modifiers"],
                    "evidence": f"analysis/input/cooked_input_assets.json#{look_action['file']}",
                }
            ],
            "legacy_axis_config": axis_entries_for(default_input, axis_names),
            "bEnableLegacyInputScales": settings.get("bEnableLegacyInputScales"),
            "bEnableFOVScaling": settings.get("bEnableFOVScaling"),
            "FOVScale": settings.get("FOVScale"),
            "legacy_axis_note": (
                "DefaultInput.ini replaces 7 base AxisConfig entries and adds 52. Gamepad_RightX/Y end with "
                "DeadZone=0.25, Sensitivity=1.0, Exponent=1.0, bInvert=False; MouseX/MouseY/Mouse2D use "
                "DeadZone=0, Sensitivity=0.07. These are legacy PlayerInput settings; Enhanced Input modifiers "
                "on the IMC mappings are the primary runtime camera path."
            ),
            "consumer_trace_b19": {
                "status": "narrowed",
                "summary": (
                    "IA_LookGamepad has zero consumers in cooked game assets; IA_Look is consumed by BP_Player_Search "
                    "for the search-mode camera. The main-game camera consumer is a native/engine path not present in "
                    "Blueprint assets."
                ),
                "details": [
                    (
                        "Cooked JSON scan (3,672 packages): IA_LookGamepad occurs only in IA_LookGamepad.uasset and "
                        "IMC_MainGame.uasset (plus its own imports); no Blueprint, ability, controller or camera asset "
                        "references it. The legacy 8,403-file raw substring scan agrees."
                    ),
                    (
                        "Cooked JSON scan: IA_Look is referenced by IA_Look.uasset, IA_LookGamepad.uasset, IMC_MainGame, "
                        "IMC_Search and BP_Player_Search. The legacy raw scan finds the same set."
                    ),
                    (
                        "BP_Player_Search Kismet: SetupCommon possesses self, adds IMC_Search at priority 1 with "
                        "bIgnoreAllPressedKeysUntilRelease=true, and EndSearch removes IMC_Search. The IA_Look handler "
                        "(InpActEvt_IA_Look) converts ActionValue to Axis2D, sets Yaw = X * CameraRotationSpeedRate and "
                        "Pitch = (-Y) * CameraRotationSpeedRate via AddControllerYawInput/AddControllerPitchInput."
                    ),
                    (
                        "BP_Drinker_Player Kismet: OnStartGamePhase_Event possesses pawn 0 and adds IMC_MainGame at "
                        "priority 0 with bIgnoreAllPressedKeysUntilRelease=true, then grants/activates the Start Game "
                        "ability. BP_Drinker_Player, BP_PlayerController_MainGame, BP_LookPlayerCamera, CA_PlayerCamera "
                        "and CDE_PlayerCamera contain no EnhancedInputAction handler for IA_Look or IA_LookGamepad."
                    ),
                    (
                        "BP_PlayerController_MainGame binds IA_Common_Next, IA_ToggleDebugMenu_Trigger, IA_Interact, "
                        "IA_Select_* and keys One..Four; it does not bind a look action. BP_PlayerController_Boot binds "
                        "only IA_ToggleDebugMenu_Trigger."
                    ),
                    (
                        "CDE_PlayerCamera search branch reads GetPlayerPawn(0)->GetControlRotation(); the main-game "
                        "branch uses CSV_PlayerCamera_MainGame fixed/offset variables and "
                        "BCS_GameplayCamerasPlayerCameraManager CameraRotationOffset/CameraPositionOffset. No input "
                        "action references appear in the camera graph."
                    ),
                    (
                        "InputModifierSmooth is native /Script/EnhancedInput.InputModifierSmooth with zero reflected "
                        "properties (b19 usmap); IA_LookGamepad's subobject serializes no parameters. There is nothing "
                        "tunable in cooked data. InputModifierSmoothDelta (SmoothingMethod/Speed/EasingExponent) exists "
                        "in reflection but is unused by shipped input assets."
                    ),
                ],
                "remaining_uncertainty": (
                    "The native/engine main-game camera consumer that turns controller/pawn rotation into the camera "
                    "path was not executed or disassembled, so its exact native binding to IA_Look (if any) is not "
                    "proven. No PS4 mapping change follows: the clean-room port already drives right-stick camera in "
                    "both action sets."
                ),
                "evidence": [
                    "analysis/input/cooked_input_assets.json#Bacchus/Gameplay/Input/IMC_MainGame.uasset",
                    "analysis/input/cooked_input_assets.json#Bacchus/Gameplay/Input/IMC_Search.uasset",
                    "analysis/input/cooked_input_assets.json#Bacchus/Gameplay/Input/IA_LookGamepad.uasset",
                    "BP_Player_Search.uasset (Kismet via tools/gameplay/state_probe)",
                    "BP_Drinker_Player.uasset (Kismet via tools/gameplay/state_probe)",
                    "CDE_PlayerCamera.uasset / CSV_PlayerCamera_MainGame.uasset (Kismet/variables via tools/gameplay/state_probe)",
                    "native_enhanced_input.reflection_schema",
                ],
            },
        },
        "gyro": {
            "ps4_control": "DualShock 4 gyro. Not bound by any shipped VDF or native IMC; no gyro handling in src/input.",
            "vdf_quoted_evidence": gyro_scan,
            "legacy_setting": {
                "key": "bEnableMotionControls",
                "value": settings.get("bEnableMotionControls"),
                "line": default_input["settings_lines"].get("bEnableMotionControls"),
                "confidence": "confirmed",
                "note": (
                    "DefaultInput.ini enables UE's legacy motion controls flag, but no motion/gyro action, axis, "
                    "or device mapping exists in the shipped VDFs, native IMC assets or DefaultInput axis list."
                ),
            },
            "native_evidence": "No gyro/motion keys appear in the 83 native IMC mappings (all keys are keyboard, Mouse*, or Gamepad_*).",
            "ps4_recommendation": (
                "Treat gyro as unbound in the faithful port. Optional aim/gyro assist would be a port-specific "
                "extension requiring new Ps4PadSample fields and conversion code (not present today)."
            ),
        },
        "touchpad": {
            "ps4_control": (
                "DualShock 4 touchpad click bit is defined in Ps4PadLayout (0x00100000) but ps4_pad_sample_to_gamepad "
                "does not emit a PadButton for it, and no VDF/native binding references touchpad."
            ),
            "vdf_quoted_evidence": {"touchpad": touchpad_scan, "touch_menu": touch_menu_scan},
            "native_evidence": "No touchpad/touch keys in the 83 native IMC mappings; bUseMouseForTouch=False, bAlwaysShowTouchInterface=False, DefaultTouchInterface=None in DefaultInput.ini.",
            "layout": {
                "mask": f"0x{layout['masks']['touchpad']:08X}",
                "layout_field": "touchpad",
                "sdk_button": PS4_SDK_BY_FIELD["touchpad"],
            },
            "extra_note": (
                "Only Steam Controller (2026) and Steam Deck VDFs bind the trackpad ('absolute_mouse' click with "
                "Soft_Press -> mouse_button LEFT in both presets); the DualShock 4 VDF has zero touchpad bindings."
            ),
            "ps4_recommendation": (
                "No touchpad gesture/click is required by the original control scheme. Do not add touchpad-as-pointer "
                "or touch-menu behaviour silently; if desired it is a port extension."
            ),
        },
        "unbound_summary": [
            "DualShock 4 Square / Triangle (button_x / button_y in VDF): unbound",
            "L3 / R3 stick clicks: unbound",
            "L2 / R2 analog triggers (and digital bits): unbound",
            "Touchpad click: unbound",
            "Gyro / motion: unbound",
            "DualShock 4 touchpad surface: unbound",
        ],
    }


# ---------------------------------------------------------------------------
# Steam input bridge plugin section
# ---------------------------------------------------------------------------


def build_bridge_section(
    configs: dict,
    manifest: dict,
    bridge_asset: dict,
    exe_scan: dict,
    script_objects: dict,
) -> dict:
    default_game = configs["default_game"]
    sib_settings = default_game["steam_input_bridge_settings"]
    uplugin = configs["steam_input_bridge_uplugin"]
    engine_evidence = configs["default_engine"]["evidence"]
    redirects = [
        e
        for e in engine_evidence
        if "BCS_Steam" in e["raw"] or "SteamInputBridge" in e["raw"]
    ]
    return {
        "plugin_uplugin": uplugin,
        "settings_ini": sib_settings,
        "default_game_evidence": default_game["evidence"],
        "engine_redirects_and_evidence": redirects,
        "default_action_mappings_asset": bridge_asset,
        "exe_string_evidence": exe_scan,
        "scriptobjects_evidence": script_objects,
        "confidence": "confirmed",
        "interpretation": [
            "SteamInputBridge is a Windows-only runtime plugin (SupportedTargetPlatforms=['Win64'], module PlatformAllowList=['Win64']) that wraps Steamworks ISteamInput (SteamInput006 / SteamInternal_FindOrCreateUserInterface) and bridges Steam Input action sets into Unreal.",
            "SIB_SteamInputSettings (DefaultGame.ini) selects the player mapping data asset, action set names and the action manifest path; the shipped values are InGameActionSetName=GameControls, MenuActionSetName=GameControls, SearchActionSetName=SearchControls.",
            "DA_SteamInputMappings_Player maps all 21 VDF action names (18 digital actions + 3 analog actions) to emulated gamepad FKeys. Those emulated keys are then consumed by the native Enhanced Input mapping contexts (see steam_vs_native.bridge_emulation_table).",
            "The shipping exe contains explicit fallback messages stating that if Steam DLLs are missing, Steam is not running, SteamInput() returns null or ISteamInput::Init fails, the bridge falls back to standard Enhanced Input (with retry).",
            "Method/class names come from Unreal reflection strings and ASCII/UTF-16 string literals; the plugin C++ source and Blueprint call sites are not present in the cache, so method bodies/semantics are inferred from names only.",
        ],
        "limitations": [
            "No SteamInputBridge plugin binaries or source shipped in the extracted cache; only staged .uplugin/.ini and cooked asset/reflection strings.",
            "Steamworks runtime behaviour (manifest acceptance, action set activation timing, menu layers) was not executed because no Steam client/game runtime test is available in this workspace.",
        ],
    }


# ---------------------------------------------------------------------------
# Steam Input section
# ---------------------------------------------------------------------------


def build_steam_input_section(
    manifest: dict,
    controllers_internal: list[dict],
    vdf_scan: list[dict],
    layout: dict,
) -> tuple[dict, dict]:
    public_controllers: list[dict] = []
    for entry in controllers_internal:
        public = dict(entry["public"])
        public["slot"] = entry.get("slot")
        public_controllers.append(public)
    ps4_entry = next(
        (e for e in controllers_internal if e["public"]["controller_type"] == "controller_ps4"),
        None,
    )
    if ps4_entry is None:
        raise ValueError("ps4_controller.vdf (controller_type=controller_ps4) not found")
    ps4_public = next(c for c in public_controllers if c["controller_type"] == "controller_ps4")

    # Validate every controller agrees on the canonical bindings and record uniformities.
    canonical0 = manifest["canonical_bindings"]
    canonical_same = all(
        vdf_extract.extract_bindings(e["parsed"])[0] == canonical0 for e in controllers_internal
    )
    if not canonical_same:
        raise ValueError("controller VDFs disagree on canonical bindings")
    if len(controllers_internal) != EXPECTED_CONTROLLER_COUNT:
        raise ValueError(f"expected {EXPECTED_CONTROLLER_COUNT} controller VDFs, got {len(controllers_internal)}")
    if len(canonical0) != EXPECTED_CANONICAL_BINDINGS:
        raise ValueError(f"expected {EXPECTED_CANONICAL_BINDINGS} canonical bindings, got {len(canonical0)}")

    for entry in controllers_internal:
        for extra in entry["extras"]:
            extra["ps4"] = vdf_binding_ps4_info(
                {
                    "source": extra["source"],
                    "kind": "button" if extra["source"] != "right_trackpad" else "trackpad",
                    "direction": "none",
                },
                layout,
            ) if extra["source"] != "right_trackpad" else {
                "physical": "Trackpad click",
                "sdk_button": None,
                "layout_field": None,
                "mask": None,
            }
            extra["confidence"] = "confirmed"

    # PS4 emissions with resolved physical info (active runtime bindings).
    ps4_emissions = []
    for emission in ps4_entry["emissions"]:
        row = dict(emission)
        row["ps4"] = vdf_binding_ps4_info(row, layout)
        row["confidence"] = "confirmed"
        ps4_emissions.append(row)

    # Controls in the pad layout that are never bound by the PS4 VDF or native IMCs.
    # (L2/R2 are carried as analog GamepadState triggers but have no action binding.)
    unbound_specs = [
        ("square", "No VDF/native mapping; converter emits ButtonX only."),
        ("triangle", "No VDF/native mapping; converter emits ButtonY only."),
        ("l2", "Analog l2 value carried to left_trigger; unbound in VDFs/native IMCs."),
        ("r2", "Analog r2 value carried to right_trigger; unbound in VDFs/native IMCs."),
        ("l3", "Unbound; converter emits LeftStickClick only."),
        ("r3", "Unbound; converter emits RightStickClick only."),
        ("touchpad", "Unbound; mask exists in Ps4PadLayout but converter ignores it."),
    ]
    unbound_fields = [
        {**ps4_field_info(field, layout), "note": note} for field, note in unbound_specs
    ]

    # Detailed per-group PS4 semantics.
    ps4_groups_detail = []
    for group in ps4_public["groups"]:
        group_actions = [
            f"{row['preset']}:{row['action']}"
            for row in ps4_emissions
            if row["group"] == group["id"]
        ]
        ps4_groups_detail.append(
            {
                "id": group["id"],
                "mode": group["mode"],
                "settings": group["settings"],
                "inputs": group["inputs"],
                "gameactions": group["gameactions"],
                "presets_using_group": sorted(
                    {
                        row["preset"]
                        for row in ps4_emissions
                        if row["group"] == group["id"]
                    }
                ),
                "emitted_actions": group_actions,
            }
        )

    ps4_section = {
        "file": ps4_public["file"],
        "slot": ps4_public.get("slot"),
        "controller_type": ps4_public["controller_type"],
        "title": ps4_public["title"],
        "description": ps4_public["description"],
        "version": ps4_public["version"],
        "revision": ps4_public["revision"],
        "bytes": ps4_public["bytes"],
        "sha256": ps4_public["sha256"],
        "presets": ps4_public["presets"],
        "groups": ps4_groups_detail,
        "bindings": ps4_emissions,
        "binding_count": len(ps4_emissions),
        "extra_bindings": ps4_public["extra_bindings"],
        "activator_names": ps4_public["activator_names"],
        "unbound_layout_controls": unbound_fields,
        "layout": layout,
        "notes": [
            "All 9 shipped controller VDFs share the same 25 canonical bindings and the same two presets, so the DualShock 4 mapping is semantically identical to Xbox/PlayStation/Switch/Steam layouts at the logical action level.",
            "In GameControls the left stick is configured as a digital D-pad (group 1 mode=dpad, source=joystick, settings.requires_click='0'); in SearchControls the same stick is an analog joystick_move to Move (group 6).",
            "Group 2 / 6 / 7 joystick_move groups have empty inputs{} and carry the analog action in gameactions (GameControls->Camera, SearchControls->Move, SearchControls->Search_Camera).",
            "The PS4 VDF has no layers, no gyro, no touchpad bindings and no extra trackpad bindings. Its only activator is Full_Press.",
        ],
    }

    summary = {
        "action_set_count": len(manifest["action_sets"]),
        "action_count": sum(len(s["actions"]) for s in manifest["action_sets"]),
        "action_sets": [
            {
                "name": s["name"],
                "title_key": s["title_key"],
                "title_english": s["title_english"],
                "title_japanese": s["title_japanese"],
                "action_count": len(s["actions"]),
                "action_names": [a["name"] for a in s["actions"]],
            }
            for s in manifest["action_sets"]
        ],
        "canonical_binding_count": len(canonical0),
        "controller_count": len(controllers_internal),
        "all_controllers_same_canonical_bindings": True,
        "controllers_with_extra_bindings": [
            {
                "file": c["public"]["file"],
                "controller_type": c["public"]["controller_type"],
                "extra_count": len(c["public"]["extra_bindings"]),
                "extras": c["public"]["extra_bindings"],
            }
            for c in controllers_internal
            if c["public"]["extra_bindings"]
        ],
    }

    steam_section = {
        "summary": summary,
        "manifest": {
            "source": manifest["source"],
            "schema": manifest["schema"],
            "action_sets": manifest["action_sets"],
            "localization": manifest["localization"],
            "canonical_bindings": manifest["canonical_bindings"],
            "configurations": manifest["configurations"],
            "data_confidence": "confirmed",
        },
        "controllers": public_controllers,
        "vdf_token_scan": vdf_scan,
        "vdf_token_scan_note": (
            "Case-insensitive counts of quoted VDF keys/values across all 10 files in Config/SteamInput "
            "(1 manifest + 9 controller VDFs). 'StickPadGyro' is the VDF schema section name that hosts "
            "joystick_move actions, not gyro hardware bindings; the quoted pattern 'gyro' has zero matches."
        ),
        "ps4_dualshock4": ps4_section,
    }
    ps4_meta = {
        "emissions": ps4_emissions,
        "entry": ps4_entry,
        "public": ps4_public,
    }
    return steam_section, ps4_meta


# ---------------------------------------------------------------------------
# Steam Input vs native Enhanced Input
# ---------------------------------------------------------------------------


def build_steam_vs_native(
    manifest: dict,
    controllers_internal: list[dict],
    native: dict,
    bridge_asset: dict,
    configs: dict,
    logical_section: dict,
    vdf_scan: list[dict],
    exe_scan: dict,
) -> dict:
    # --- bridge emulation consumer table ---------------------------------
    action_to_bridge: dict[str, list[dict]] = {}
    for row in bridge_asset["digital_mappings"]:
        action_to_bridge.setdefault(row["steam_action_name"], []).append(
            {"type": "digital", "keys": [row["emulated_key"]]}
        )
    for row in bridge_asset["analog_mappings"]:
        action_to_bridge.setdefault(row["steam_action_name"], []).append(
            {
                "type": "analog",
                "keys": [row["emulated_key_x"], row["emulated_key_y"]],
                "dead_zone": row["dead_zone"],
                "invert_y": row["invert_y"],
            }
        )

    def native_keys_for_bridge(key: str) -> list[str]:
        if key in ("Gamepad_RightX", "Gamepad_RightY"):
            return ["Gamepad_Right2D"]
        if key in ("Gamepad_LeftX", "Gamepad_LeftY"):
            return ["Gamepad_Left2D"]
        return [key]

    native_consumers: list[dict] = []
    for ctx in native["mapping_contexts"]:
        for mapping in ctx["mappings"]:
            native_consumers.append(
                {
                    "context": ctx["name"],
                    "domain": ctx["domain"],
                    "key": mapping["key"],
                    "action": mapping["action"],
                    "semantic": classify_native_mapping(ctx["name"], mapping)[1],
                }
            )

    bridge_emulation_table: list[dict] = []
    for set_name in ("GameControls", "SearchControls"):
        action_set = next(s for s in manifest["action_sets"] if s["name"] == set_name)
        for action in action_set["actions"]:
            mappings = action_to_bridge.get(action["name"], [])
            consumers_by_key: list[dict] = []
            by_native_key: dict[str, dict] = {}
            for entry in mappings:
                for key in entry["keys"]:
                    # Axes collapse to the paired stick key (Gamepad_RightX/Y -> Gamepad_Right2D).
                    native_key = native_keys_for_bridge(key)[0]
                    if native_key not in by_native_key:
                        item = {
                            "native_key": native_key,
                            "emulated_keys": [],
                            "consumers": [c for c in native_consumers if c["key"] == native_key],
                        }
                        by_native_key[native_key] = item
                        consumers_by_key.append(item)
                    if key not in by_native_key[native_key]["emulated_keys"]:
                        by_native_key[native_key]["emulated_keys"].append(key)
            bridge_emulation_table.append(
                {
                    "action_set": set_name,
                    "action": action["name"],
                    "kind": action["kind"],
                    "input_mode": action["input_mode"],
                    "bridge_mappings": mappings,
                    "native_consumers": consumers_by_key,
                }
            )

    # --- activators / layers ---------------------------------------------
    vdf_activator_counts: dict[str, int] = {}
    controller_activators: list[dict] = []
    for entry in controllers_internal:
        counts: dict[str, int] = {}
        for emission in entry["emissions"]:
            name = emission["activator"] or "(analog joystick_move)"
            counts[name] = counts.get(name, 0) + 1
        for extra in entry["extras"]:
            name = extra["activator"] or "(none)"
            counts[name] = counts.get(name, 0) + 1
        for name, count in counts.items():
            vdf_activator_counts[name] = vdf_activator_counts.get(name, 0) + count
        controller_activators.append(
            {
                "file": entry["public"]["file"],
                "controller_type": entry["public"]["controller_type"],
                "counts": {key: counts[key] for key in sorted(counts)},
            }
        )

    native_trigger_counts: dict[str, int] = {}
    native_trigger_uses: list[dict] = []
    for ctx in native["mapping_contexts"]:
        for mapping in ctx["mappings"]:
            for trigger in mapping["triggers"]:
                cls = trigger["class"]
                native_trigger_counts[cls] = native_trigger_counts.get(cls, 0) + 1
                native_trigger_uses.append(
                    {
                        "context": ctx["name"],
                        "action": mapping["action"],
                        "key": mapping["key"],
                        "trigger_class": cls,
                        "subobject": trigger["subobject"],
                        "serialized_properties": trigger["serialized_properties"],
                        "chord_action": trigger.get("chord_action"),
                    }
                )
            for mod in mapping["modifiers"]:
                pass

    native_action_trigger_counts: dict[str, int] = {}
    native_action_trigger_uses: list[dict] = []
    for action in native["input_actions"]:
        for trigger in action["triggers"]:
            cls = trigger["class"]
            native_action_trigger_counts[cls] = native_action_trigger_counts.get(cls, 0) + 1
            native_action_trigger_uses.append(
                {
                    "input_action": action["name"],
                    "domain": action["domain"],
                    "trigger_class": cls,
                    "subobject": trigger["subobject"],
                    "serialized_properties": trigger["serialized_properties"],
                }
            )

    vdf_layers = scan_lookup(vdf_scan, "layers")
    vdf_gyro = scan_lookup(vdf_scan, "gyro")
    vdf_touchpad = scan_lookup(vdf_scan, "touchpad")
    vdf_flick = scan_lookup(vdf_scan, "flickstick")
    vdf_radial = scan_lookup(vdf_scan, "radial_menu")
    vdf_abs_mouse = scan_lookup(vdf_scan, "absolute_mouse")

    sib_settings = configs["default_game"]["steam_input_bridge_settings"]
    layers_and_activators = {
        "vdf_layers_scan": vdf_layers,
        "vdf_other_steam_features_scan": {
            "gyro": vdf_gyro,
            "touchpad": vdf_touchpad,
            "flickstick": vdf_flick,
            "radial_menu": vdf_radial,
            "absolute_mouse": vdf_abs_mouse,
        },
        "vdf_activator_counts": {k: vdf_activator_counts[k] for k in sorted(vdf_activator_counts)},
        "vdf_controller_activators": controller_activators,
        "vdf_extra_bindings": [
            {
                "file": e["public"]["file"],
                "controller_type": e["public"]["controller_type"],
                "extras": e["public"]["extra_bindings"],
            }
            for e in controllers_internal
            if e["public"]["extra_bindings"]
        ],
        "native_trigger_counts": {k: native_trigger_counts[k] for k in sorted(native_trigger_counts)},
        "native_trigger_uses": native_trigger_uses,
        "native_action_asset_trigger_counts": {
            k: native_action_trigger_counts[k] for k in sorted(native_action_trigger_counts)
        },
        "native_action_asset_trigger_uses": native_action_trigger_uses,
        "action_set_selection": {
            "DefaultActionMappings": sib_settings["values"].get("DefaultActionMappings"),
            "InGameActionSetName": sib_settings["values"].get("InGameActionSetName"),
            "MenuActionSetName": sib_settings["values"].get("MenuActionSetName"),
            "SearchActionSetName": sib_settings["values"].get("SearchActionSetName"),
            "evidence": sib_settings["entries"],
        },
        "conclusion": [
            "No Steam Input action layers are authored in the shipped VDFs ('\"layers\"' appears 0 times in all 10 files). Only Full_Press activators (25 per controller) are used; Soft_Press appears only on the Steam Controller 2026 / Steam Deck extra trackpad click bindings.",
            "The SIB settings map both InGame and Menu to the GameControls action set and Search to SearchControls; SearchControls starts with Search_ prefix while GameControls has unprefixed actions.",
            "Native Enhanced Input triggers are richer than the VDFs: UINavigation and IA_Common_Next actions use InputTriggerDown, IMC_Debug uses InputTriggerPressed + InputTriggerChordAction(IA_ToggleDebugMenu_Hold) and InputTriggerHold (HoldTimeThreshold=0.0).",
            "SIB_SteamInputSubsystem exposes PushMenuLayer / PopMenuLayer / GetMenuLayerDepth in the exe; these are runtime API layers, not VDF action layers (no VDF layers exist).",
        ],
    }

    host_clean_room = {
        "source": [
            "src/input/mappings.cpp#default_keyboard_config",
            "src/input/ps4_pad_hook.hpp",
            "src/input/deadzone.hpp",
            "docs/input_architecture.md",
        ],
        "is_original_game_data": False,
        "note": (
            "The C++ host input library (d07, agent-14) implements a clean-room test policy driven by the 25 "
            "VDF canonical bindings plus a synthetic keyboard layout. It is NOT extracted from the original "
            "DefaultInput.ini. Differences below are intentional gaps to fix or supersede for the PS4 port."
        ),
        "host_keyboard_defaults": {
            "arrows": "arrow keys -> D-pad north/south/west/east",
            "wasd": "W/A/S/D -> left stick full deflection (GameControls stick-as-dpad; SearchControls analog Move)",
            "ijkl": "I/K/J/L -> right stick up/down/left/right",
            "confirm": "Enter/Space/E -> button_a (VDF Interact / Search_Interact)",
            "cancel": "Backspace/X -> button_b (VDF Back / Search_Back)",
            "menu": "Escape/M -> button_escape (VDF Menu / Search_Menu)",
            "tab_left": "Q/PageUp -> left_bumper",
            "tab_right": "R/PageDown -> right_bumper",
        },
        "diff_vs_extracted_native": [
            "Host Enter/Space/E all map to button_a in both action sets; native IMC_MainGame IA_Interact = Cross/Space/Enter (no E), IMC_Search IA_Interact = Cross/E/Space/Enter, and IMC_Common/IMC_Menu confirm uses Enter/Space/LMB/Cross.",
            "Host Backspace/X -> button_b only feeds Steam Back/Search_Back; native keyboard cancel/return is IMC_Menu/IC_UINav IA_MenuReturn = Escape/Tab; IMC_Search has no native back binding.",
            "Host Escape/M -> button_escape (Menu); native IMC_SettingMenu Escape/O/Gamepad_Special_Right -> IA_OpenSettingMenu and IMC_Menu Escape/Tab -> IA_MenuReturn; 'M' does not exist in native mappings.",
            "Host Q/PageUp -> left_bumper and R/PageDown -> right_bumper; native IMC_Menu/IC_UINav use Q -> IA_MenuPrevious, E -> IA_MenuNext (R/PageUp/PageDown absent natively).",
            "Host arrow keys feed D-pad in both action sets; native IMC_Common binds Down/Left/Right arrows to IA_Select_* (Up arrow is missing - a confirmed quirk) and IMC_Search binds arrows to IA_Move as an alternate movement scheme.",
            "Host W/A/S/D feed a virtual left stick, so in GameControls they act via stick-as-dpad; native IMC_Search maps W/A/S/D directly to IA_Move with SwizzleAxis/Negate modifiers and IMC_Menu maps W/A/S/D to IA_MenuUp/Left/Down/Right.",
            "Host gamepad processing uses radial deadzone 0.20/0.95 and stick-as-dpad threshold 0.50; native DefaultInput AxisConfig uses 0.25 deadzone for sticks and IMC_MainGame camera applies exponential curve ^2 and Scalar X=90/Y=70, plus Y negation.",
            "Host library models only GameControls/SearchControls neutral actions (11 LogicalAction values); native also has IMC_Common, IMC_Menu, IC_UINav, IMC_SettingMenu, IMC_Debug, IA_MouseMove, IA_Common_Next and IA_OpenSettingMenu, none of which are in the host state machine.",
            "Host right stick I/K/J/L is a synthetic keyboard camera; native mouse look is Mouse2D -> IA_Look (MouseX/MouseY sensitivity 0.07).",
        ],
    }

    return {
        "architecture": [
            "Two input layers exist in the original Windows build: (1) Steam Input action sets defined by Config/SteamInput/*.vdf, consumed by the Win64-only SteamInputBridge plugin; (2) Unreal Enhanced Input assets (InputActions + InputMappingContexts) that consume real devices and/or gamepad FKeys emulated by the bridge.",
            "The bridge does not replace Enhanced Input: it maps each VDF action to an emulated gamepad key/axis (DA_SteamInputMappings_Player, 18 digital + 3 analog = 21 actions) so the same native IMCs work with Steam Input controllers and without Steam (standard Enhanced Input fallback).",
            "On PS4, Steam Input is unavailable; the port must drive the native Enhanced Input semantics (or equivalent action sets/state machine) directly from DualShock 4 state.",
        ],
        "bridge_emulation_table": bridge_emulation_table,
        "layers_and_activators": layers_and_activators,
        "host_clean_room_policy": host_clean_room,
        "asymmetries_and_quirks": logical_section["asymmetries"],
        "fallback_messages_from_exe": collect_exe_messages(exe_scan),
    }


EXPECTED_EXE_MESSAGES = [
    "Steam DLLs are not loaded. Falling back to standard Enhanced Input.",
    "Steam is not running. Falling back to standard Enhanced Input while initialization is retried.",
    "SteamInput() returned null. OnlineSubsystemSteam may not be initialized yet.",
    "ISteamInput::Init failed.",
    "Steam Input rejected Action Manifest: %s. Initialization will be retried.",
    "Steam Input became unavailable. Initialization will be retried.",
    "DefaultActionMappings or ActionSetNames missing",
    "Requested gameplay/menu set is absent from ActionSetNames",
    "Action set activation pending",
]


def collect_exe_messages(exe_scan: dict) -> list[dict]:
    strings = exe_scan["reflected_region"]["strings"]
    out: list[dict] = []
    for expected in EXPECTED_EXE_MESSAGES:
        matches = [
            {"offset": s["offset"], "text": s["text"]}
            for s in strings
            if s["text"].startswith(expected)
        ]
        if not matches:
            raise ValueError(f"expected SteamInputBridge message not found in exe reflection region: {expected!r}")
        out.append({"expected": expected, "matches": matches})
    return out


# ---------------------------------------------------------------------------
# PS4 implementation plan (derived from extracted evidence only)
# ---------------------------------------------------------------------------


def build_ps4_implementation(
    logical_section: dict,
    native: dict,
    configs: dict,
    ps4_meta: dict,
    layout: dict,
) -> dict:
    ps4_emissions = ps4_meta["emissions"]
    contexts = native["mapping_contexts"]

    control_map = []
    for action in logical_section["actions"]:
        ps4 = action["ps4_dualshock4"]
        control_map.append(
            {
                "id": action["id"],
                "title_english": action["title_english"],
                "category": action["category"],
                "steam_actions": [
                    f"{s['action_set']}/{s['action']}" for s in action["steam_input"]["actions"]
                ],
                "bridge_emulated_keys": action["steam_input"]["bridge_emulated_keys"],
                "ps4_controls": ps4["controls"],
                "behavior": ps4["behavior"],
            }
        )

    # --- every physical DS4 layout field and its uses ---------------------
    vdf_uses_by_field: dict[str, list[dict]] = {}
    for emission in ps4_emissions:
        if emission["kind"] != "button":
            continue
        field = PS4_VDF_BUTTON_FIELDS.get(emission["source"])
        if field is None:
            continue
        vdf_uses_by_field.setdefault(field, []).append(
            {
                "preset": emission["preset"],
                "set": emission["set"],
                "action": emission["action"],
                "group": emission["group"],
                "group_source": emission["group_source"],
                "mode": emission["mode"],
                "activator": emission["activator"],
            }
        )
    native_uses_by_key: dict[str, list[dict]] = {}
    for ctx in contexts:
        for mapping in ctx["mappings"]:
            native_uses_by_key.setdefault(mapping["key"], []).append(
                {
                    "context": ctx["name"],
                    "action": mapping["action"],
                    "semantic": classify_native_mapping(ctx["name"], mapping)[1],
                    "modifier_classes": [mod["class"] for mod in mapping["modifiers"]],
                    "trigger_classes": [t["class"] for t in mapping["triggers"]],
                }
            )
    field_to_key = {field: key for key, field in PS4_UE_GAMEPAD_FIELDS.items()}
    field_notes = {
        "cross": "Confirm/Interact in every gameplay/UI context; also menu select and common-next.",
        "circle": "Back/return in menu; VDF Back/Search_Back has no native IMC_Search back mapping.",
        "square": "Unbound in shipped VDFs and in native IMCs; ButtonX is emitted by the converter with no consumer in extracted data.",
        "triangle": "Unbound in shipped VDFs and in native IMCs; ButtonY is emitted by the converter with no consumer in extracted data.",
        "l1": "Previous tab / IA_MenuPrevious.",
        "r1": "Next tab / IA_MenuNext.",
        "options": "Menu / open setting menu (Gamepad_Special_Right); note VDF Menu action unused for IA_MenuReturn except Settings.",
        "l2": "Only analog l2 0..255 copied to left_trigger; trigger is unbound in VDFs and native IMCs.",
        "r2": "Only analog r2 0..255 copied to right_trigger; trigger is unbound in VDFs and native IMCs.",
        "l3": "Unbound in VDFs/native mappings; converter emits LeftStickClick but no extracted consumer binds it.",
        "r3": "Unbound in VDFs/native mappings; converter emits RightStickClick but no extracted consumer binds it.",
        "touchpad": "Unbound; Ps4PadLayout defines mask but converter ignores it and no native/VDF binding uses touchpad.",
    }
    ds4_physical_disposition = []
    for field, label, sdk in PS4_LAYOUT_FIELDS:
        vdf_uses = vdf_uses_by_field.get(field, [])
        native_key = field_to_key.get(field)
        native_uses = native_uses_by_key.get(native_key, []) if native_key else []
        ds4_physical_disposition.append(
            {
                "layout_field": field,
                "physical": label,
                "openorbis_name": sdk,
                "mask": f"0x{layout['masks'][field]:08X}",
                "unreal_key": native_key,
                "vdf_bindings": vdf_uses,
                "native_bindings": native_uses,
                "status": "bound" if (vdf_uses or native_uses) else "unbound",
                "notes": field_notes.get(field, ""),
            }
        )

    left_digital = [
        e for e in ps4_emissions if e["kind"] == "stick_digital" and e["source"] == "left_stick"
    ]
    left_analog = [
        e for e in ps4_emissions if e["kind"] == "stick_analog" and e["source"] == "left_stick"
    ]
    right_analog = [
        e for e in ps4_emissions if e["kind"] == "stick_analog" and e["source"] == "right_stick"
    ]
    sticks = [
        {
            "physical": "Left Stick (analog + digital D-pad in GameControls)",
            "vdf_analog": [
                {"preset": e["preset"], "action": e["action"], "group": e["group"], "mode": e["mode"]}
                for e in left_analog
            ],
            "vdf_digital": [
                {
                    "preset": e["preset"],
                    "action": e["action"],
                    "direction": e["direction"],
                    "group": e["group"],
                    "mode": e["mode"],
                    "settings": e["settings"],
                }
                for e in left_digital
            ],
            "native_bindings": native_uses_by_key.get("Gamepad_Left2D", [])
            + native_uses_by_key.get("Gamepad_LeftStick_Up", [])
            + native_uses_by_key.get("Gamepad_LeftStick_Down", [])
            + native_uses_by_key.get("Gamepad_LeftStick_Left", [])
            + native_uses_by_key.get("Gamepad_LeftStick_Right", []),
            "note": (
                "GameControls: stick-in-D-pad (dpad group sourced from joystick, requires_click=0), producing digital "
                "Up/Down/Left/Right. SearchControls: analog Move. Native IMC_Common binds Gamepad_LeftStick_* to "
                "IA_Select_* and IMC_Search binds Gamepad_Left2D to IA_Move."
            ),
        },
        {
            "physical": "Right Stick (analog)",
            "vdf_analog": [
                {"preset": e["preset"], "action": e["action"], "group": e["group"], "mode": e["mode"]}
                for e in right_analog
            ],
            "native_bindings": native_uses_by_key.get("Gamepad_Right2D", []),
            "note": (
                "Camera / Search_Camera in VDFs (emulated as Gamepad_RightX/Y with deadzone 0.05, invert Y); native "
                "IMC_MainGame Gamepad_Right2D feeds IA_LookGamepad and IA_Look; IMC_Search Gamepad_Right2D feeds IA_Look "
                "with LookSettings(Gamepad). b19: IA_LookGamepad has zero consumer references in cooked assets and its "
                "InputModifierSmooth has zero reflected properties; IA_Look is consumed by BP_Player_Search for the "
                "search camera, while the main-game camera consumer remains a native/engine path."
            ),
        },
    ]

    sib = configs["default_game"]["steam_input_bridge_settings"]["values"]
    ui_nav = configs["default_ui_nav_settings"]["values"]
    state_machine = [
        {
            "context": "IMC_Common",
            "mapping_count": 20,
            "inferred_role": "Shared UI/confirm/select actions (IA_Common_Next, IA_Select_Up/Down/Left/Right, IA_MouseMove).",
            "activation_evidence": "No explicit context stack found in configs; mappings reference UI/common actions. Runtime activation timing is a hypothesis.",
            "confidence": "hypothesis",
        },
        {
            "context": "IMC_MainGame",
            "mapping_count": 6,
            "inferred_role": "Main gameplay camera + interact (IA_LookGamepad/IA_Look/IA_Interact).",
            "activation_evidence": (
                "BP_Drinker_Player OnStartGamePhase_Event (Kismet) adds IMC_MainGame at priority 0 with "
                "bIgnoreAllPressedKeysUntilRelease=true; cooked reference scan agrees (BP_Drinker_Player + self). "
                "b19: IA_LookGamepad mapping has no consumer in cooked assets."
            ),
            "confidence": "confirmed_kismet",
        },
        {
            "context": "IMC_Search",
            "mapping_count": 15,
            "inferred_role": "Search/exploration movement + camera + interact (IA_Move/IA_Look/IA_Interact).",
            "activation_evidence": (
                "BP_Player_Search SetupCommon (Kismet) adds IMC_Search at priority 1 with "
                "bIgnoreAllPressedKeysUntilRelease=true; EndSearch removes IMC_Search. Cooked reference scan agrees "
                "(BP_Player_Search + self)."
            ),
            "confidence": "confirmed_kismet",
        },
        {
            "context": "IMC_Menu",
            "mapping_count": 18,
            "inferred_role": "Menu navigation/select/return/next/previous.",
            "activation_evidence": (
                f"DefaultUINavSettings.ini EnhancedInputContext={ui_nav.get('EnhancedInputContext')}. "
                "b19: UINavSettings has a single EnhancedInputContext property and no game asset/config references "
                "IC_UINav, so IMC_Menu is the configured UI context."
            ),
            "confidence": "confirmed_config / inferred_runtime_use",
        },
        {
            "context": "IC_UINav",
            "mapping_count": 18,
            "inferred_role": "UINavigation copy of IMC_Menu mappings (identical action/key/modifier/trigger signature).",
            "activation_evidence": (
                "b19 resolved: not referenced by game config or any of 3,672 cooked game package JSONs. It exists in "
                "plugin content (AlwaysCook /UINavigation/Input) and exe reflection retains the plugin default path; "
                "DefaultUINavSettings.ini overrides EnhancedInputContext to IMC_Menu. Treated as an unused plugin "
                "default/fallback duplicate of IMC_Menu."
            ),
            "confidence": "confirmed_unused_plugin_default",
        },
        {
            "context": "IMC_SettingMenu",
            "mapping_count": 3,
            "inferred_role": "Open setting menu (IA_OpenSettingMenu = Escape / Gamepad_Special_Right / O).",
            "activation_evidence": (
                "DefaultGame.ini [BCS_DeveloperSettings_UserSettings]: "
                "OpenSettingMenuMappingContext=/Game/Bacchus/Gameplay/Input/IMC_SettingMenu.IMC_SettingMenu, "
                "OpenSettingMenuMappingPriority=-10, OpenSettingMenuAction=IA_OpenSettingMenu."
            ),
            "confidence": "confirmed",
        },
        {
            "context": "IMC_Debug",
            "mapping_count": 3,
            "inferred_role": "Debug menu chord: hold Shift + press Enter (IA_ToggleDebugMenu_Hold / IA_ToggleDebugMenu_Trigger).",
            "activation_evidence": (
                "DefaultGame.ini [BCS_DeveloperSettings_UserSettings]: DebugMappingContext=/Game/Bacchus/Gameplay/Input/IMC_Debug.IMC_Debug, "
                "DebugMappingPriority=100."
            ),
            "confidence": "confirmed",
        },
    ]

    implementation_steps = [
        {
            "step": 1,
            "title": "Obtain raw DualShock 4 state and reuse the host-tested converter",
            "detail": (
                "Compile the PS4 backend translation unit against the pinned OpenOrbis/ps4-kit pad header, fill "
                "dg::input::Ps4PadSample (buttons bitmask, left/right stick bytes, l2/r2, connected), and call "
                "ps4_pad_sample_to_gamepad(). The header, converter and masks already exist in src/input/ps4_pad_hook.*; "
                "the adapter sketch in docs/input_ps4_hookup.md is not yet compiled locally."
            ),
            "evidence": ["src/input/ps4_pad_hook.hpp", "docs/input_ps4_hookup.md"],
            "confidence": "host_tested_converter / sdk_unverified",
        },
        {
            "step": 2,
            "title": "Implement GameControls vs SearchControls directly (do not port SteamInputBridge)",
            "detail": (
                "SteamInputBridge is Win64-only and depends on Steamworks ISteamInput. On PS4 select action behaviour in "
                "port code: GameControls -> left stick acts as digital D-pad (4 directions) and right stick is camera; "
                "SearchControls -> left stick is analog Move and right stick is Search_Camera. Cross/Circle/Options/L1/R1 "
                "and D-pad keep the same actions in both sets."
            ),
            "evidence": [
                f"Config/SteamInput/{PS4_VDF_FILE}",
                "Config/SteamInput/game_actions_4150720.vdf",
                "analysis/input/cooked_input_assets.json#Bacchus/Gameplay/Input/DA_SteamInputMappings_Player.uasset",
                "Plugins/SteamInputBridge/SteamInputBridge.uplugin",
            ],
            "confidence": "confirmed",
        },
        {
            "step": 3,
            "title": "Apply camera processing consistent with native mappings",
            "detail": (
                "Right stick (y up from converter) drives camera: apply Y negation consistent with native Negate_0(bY default true) "
                "and bridge bInvertY=true; radial deadzone 0.25 from DefaultInput AxisConfig (IMC DeadZone modifiers omit "
                "thresholds; engine default 0.2 assumed). Native IMC_MainGame also carries IA_LookGamepad (exponential "
                "curve exponent 2.0 on X/Y, Scalar X=90/Y=70/Z=1, InputModifierSmooth), but b19 traced zero consumers for "
                "IA_LookGamepad in cooked assets and confirmed InputModifierSmooth is native with zero reflected "
                "properties (no tunable parameters). IA_Look is consumed by BP_Player_Search for the search camera "
                "(Axis2D X*CameraRotationSpeedRate -> AddControllerYawInput, -Y*CameraRotationSpeedRate -> "
                "AddControllerPitchInput); the main-game camera consumer is native/engine code outside cooked Blueprints. "
                "Keep the PS4 right-stick camera behavior as mapped; treat the IA_LookGamepad curve/scale values as "
                "reference only, not as an active shipped consumer path."
            ),
            "evidence": [
                "Config/DefaultInput.ini",
                "analysis/input/cooked_input_assets.json#Bacchus/Gameplay/Input/IMC_MainGame.uasset",
                "analysis/input/cooked_input_assets.json#Bacchus/Gameplay/Input/IMC_Search.uasset",
                "analysis/input/cooked_input_assets.json#Bacchus/Gameplay/Input/IA_LookGamepad.uasset",
                "analysis/input/input_map.json#camera_gyro_touchpad.camera.consumer_trace_b19",
            ],
            "confidence": "confirmed_bindings / engine_default_thresholds / main_game_native_consumer_unresolved",
        },
        {
            "step": 4,
            "title": "Implement movement/camera stick deadzones",
            "detail": (
                "DefaultInput.ini AxisConfig sets Gamepad_LeftX/LeftY/RightX/RightY DeadZone=0.25, Sensitivity=1.0, "
                "Exponent=1.0, bInvert=false. IMC_Search IA_Move uses Gamepad_Left2D with DeadZone_0 + Scalar_0 (no "
                "serialized thresholds/scalar; defaults assumed 0.2 and 1,1,1). GameControls left-stick digital D-pad "
                "uses a separate threshold not serialized in the cooked data; the host clean-room default is 0.5 "
                "post-deadzone (assumption, not extracted)."
            ),
            "evidence": [
                "Config/DefaultInput.ini",
                "analysis/input/cooked_input_assets.json#Bacchus/Gameplay/Input/IMC_Search.uasset",
                "src/input/mappings.cpp",
            ],
            "confidence": "confirmed_axis / engine_default_modifiers",
        },
        {
            "step": 5,
            "title": "Drive UI/menu actions natively",
            "detail": (
                "Menu/UI contexts: D-pad Up/Down/Left/Right navigate (configured IMC_Menu IA_MenuUp/Down/Left/Right; "
                "W/A/S/D also bound; IC_UINav is a mapping-identical plugin fallback not referenced by game config or "
                "assets); Cross confirms (IA_MenuSelect); Circle returns (IA_MenuReturn); R1 next tab (IA_MenuNext); "
                "L1 previous tab (IA_MenuPrevious). Options opens settings (IMC_SettingMenu IA_OpenSettingMenu, priority -10). "
                "Advance dialogue/prompts with Cross via IA_Common_Next (IMC_Common; also LMB/Enter/Space)."
            ),
            "evidence": [
                "analysis/input/cooked_input_assets.json#Plugins/UINavigation/Content/Input/IMC_Menu.uasset",
                "analysis/input/cooked_input_assets.json#Bacchus/Gameplay/Input/IMC_SettingMenu.uasset",
                "Config/DefaultUINavSettings.ini",
                "Config/DefaultGame.ini",
            ],
            "confidence": "confirmed",
        },
        {
            "step": 6,
            "title": "Force-disable or keep keyboard-only debug shortcut policy",
            "detail": (
                "IMC_Debug (priority 100) triggers IA_ToggleDebugMenu_Trigger on Enter with InputTriggerChordAction "
                "(IA_ToggleDebugMenu_Hold) + InputTriggerPressed, while LeftShift/RightShift map to "
                "IA_ToggleDebugMenu_Hold with InputTriggerHold(0.0). No gamepad/keyboard substitute exists for PS4; gate "
                "behind a dev-only build flag or map an explicit port-only debug chord."
            ),
            "evidence": [
                "analysis/input/cooked_input_assets.json#Bacchus/Gameplay/Input/IMC_Debug.uasset",
                "Config/DefaultGame.ini",
            ],
            "confidence": "confirmed",
        },
        {
            "step": 7,
            "title": "Keep unresolved controls unbound (gyro/touchpad/triggers/face X,Y/L3,R3)",
            "detail": (
                "Shipped VDFs and native IMCs leave Square, Triangle, L2/R2, L3/R3 and touchpad/gyro unbound. "
                "Do not silently invent mappings; if the port adds optional touchpad/gyro features, extend "
                "Ps4PadSample first (it currently has no touch/gyro fields) and document the port divergence."
            ),
            "evidence": [
                f"Config/SteamInput/{PS4_VDF_FILE}",
                "analysis/input/cooked_input_assets.json",
                "src/input/ps4_pad_hook.hpp",
            ],
            "confidence": "confirmed_unbound",
        },
        {
            "step": 8,
            "title": "Plan button glyph rendering separately",
            "detail": (
                "DefaultGame.ini references InputGuideWidgetClass=/Game/Bacchus/Art/UI/SeachMode/WB_InteractInputButton.WB_InteractInputButton_C "
                "and GlyphFont=/Game/Bacchus/Gameplay/Font/promptfont_Font.promptfont_Font. b19 located the font payload "
                "(promptfont.ufont, 255,836 bytes, sha256 c406acfe19d2a4f3cf802b3df1dadf12cf581274b6cd4cc5707e8cfe5bfe7117; "
                "SIL OFL 1.1; 1,339 mapped codepoints), confirmed the BCS_ButtonGuide* reflection schema (BCS_ButtonGuideGlyph "
                "TextBlock with Action/Menu..Back and DesignPreviewFamily Keyboard/Xbox/PlayStation/Switch; "
                "BCS_ButtonGuideGlyphs strings per family; BCS_DeveloperSettings_ButtonGuide GlyphFont + Glyphs map) and "
                "found 13 cooked UI packages referencing BCS_ButtonGuide*. Native glyph-selection logic and the default "
                "Glyphs map are not present in cooked packages (WB_Setting has no captured Kismet; operand widgets only "
                "SetText). PS4 prompt labels keep Cross/Circle/L1/R1/Options text/SVG glyphs; never commit original fonts."
            ),
            "evidence": [
                "Config/DefaultGame.ini",
                "Content/Bacchus/Gameplay/Font/promptfont/promptfont.ufont (parsed header/cmap; not committed)",
                "Content/Bacchus/Art/UI/OperateGuide/WB_Common_OperateGuideItem.uasset (Kismet/props via state_probe)",
                "Content/Bacchus/Art/UI/SeachMode/WB_InteractInputButton.uasset (Kismet/props via state_probe)",
                "scriptobjects.bin + shipping-exe usmap reflection (schema only)",
            ],
            "confidence": "confirmed_assets_and_schema / native_selection_unresolved",
        },
        {
            "step": 9,
            "title": "Verification expected once PS4 toolchain/CI exists",
            "detail": (
                "Compile the PS4 input backend translation unit against the pinned SDK, run the host input tests "
                "(python tools/input/run_tests.py), and verify on hardware/emulator that Cross/Circle/Options/D-pad/L1/R1, "
                "left-stick D-pad vs Move switching, right-stick camera and menu navigation behave as in this map. "
                "Local workspace has no PS4 compiler/SDK header or hardware, so none of those checks have run yet."
            ),
            "evidence": ["tools/input/run_tests.py", "docs/input_ps4_hookup.md"],
            "confidence": "not_run_blocker",
        },
    ]

    glyph_plan = {
        "default_game_input_guide_widget": "/Game/Bacchus/Art/UI/SeachMode/WB_InteractInputButton.WB_InteractInputButton_C",
        "default_game_glyph_font": "/Game/Bacchus/Gameplay/Font/promptfont_Font.promptfont_Font",
        "script_classes_seen": [
            "BCS_ButtonGuideLibrary",
            "BCS_ButtonGuideGlyph",
            "BCS_ButtonGuideGlyphs",
            "BCS_ButtonGuideAction",
            "BCS_ButtonGuideDeviceFamily",
            "BCS_DeveloperSettings_ButtonGuide",
            "BCS_InputGuideWidget",
        ],
        "reflection_schema": {
            "BCS_ButtonGuideGlyph": {
                "super": "TextBlock",
                "properties": [
                    {"name": "Action", "type": "EnumProperty", "enum": "EBCS_ButtonGuideAction"},
                    {"name": "DesignPreviewFamily", "type": "EnumProperty", "enum": "EBCS_ButtonGuideDeviceFamily"},
                ],
            },
            "BCS_ButtonGuideGlyphs": {
                "super": None,
                "properties": ["Keyboard", "Xbox", "PlayStation", "Switch"],
            },
            "BCS_DeveloperSettings_ButtonGuide": {
                "super": "DeveloperSettings",
                "properties": [
                    {"name": "GlyphFont", "type": "StructProperty<SoftObjectPath>"},
                    {"name": "Glyphs", "type": "MapProperty<EnumProperty,StructProperty>"},
                ],
            },
            "BCS_InputGuideWidget": {"super": "UserWidget", "properties": ["KeyGlyph"]},
            "BCS_ButtonGuideLibrary": {
                "super": "BlueprintFunctionLibrary",
                "properties": [],
                "methods_from_scriptobjects": [
                    "GetButtonGuideText",
                    "GetButtonGuideTextForFamily",
                    "GetCurrentDeviceFamily",
                    "MakeMoveKeysGlyphToDeviceFamily",
                ],
            },
            "enums": {
                "EBCS_ButtonGuideAction": {
                    "Menu": 0,
                    "Confirm": 1,
                    "Select": 2,
                    "Interact": 3,
                    "Move": 4,
                    "Back": 5,
                },
                "EBCS_ButtonGuideDeviceFamily": {
                    "Keyboard": 0,
                    "Xbox": 1,
                    "PlayStation": 2,
                    "Switch": 3,
                },
            },
        },
        "font_asset": {
            "asset": "/Game/Bacchus/Gameplay/Font/promptfont_Font.promptfont_Font",
            "font_face": "/Game/Bacchus/Gameplay/Font/promptfont/promptfont",
            "payload": "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Font/promptfont/promptfont.ufont",
            "bytes": 255836,
            "sha256": "c406acfe19d2a4f3cf802b3df1dadf12cf581274b6cd4cc5707e8cfe5bfe7117",
            "format": "4-byte length prefix + OpenType/TrueType font; PromptFont Regular, version 1.0",
            "license": "SIL Open Font License 1.1 (Copyright 2018-2026 Yukari Hafner; 2011-2016 Severin Meyer; shinmera.com/promptfont)",
            "mapped_codepoints": 1339,
            "note": "PromptFont covers controller/button icon codepoints. Original font payload is not committed; PS4 glyphs must be generated as new port assets or drawn as vector/text labels.",
        },
        "widget_references": {
            "count": 13,
            "packages": [
                "Bacchus/Art/UI/GameMenu/WB_GameMenu.uasset",
                "Bacchus/Art/UI/GameMenu/WB_GameMenu_OpenButton.uasset",
                "Bacchus/Art/UI/GameMenu/WB_TrickList.uasset",
                "Bacchus/Art/UI/MainGame/StatusCheck/WB_MainGame_HandCheck.uasset",
                "Bacchus/Art/UI/MainGame/StatusCheck/WB_MainGame_StatusCheck.uasset",
                "Bacchus/Art/UI/OperateGuide/WB_Common_OperateGuide.uasset",
                "Bacchus/Art/UI/OperateGuide/WB_Common_OperateGuideItem.uasset",
                "Bacchus/Art/UI/SeachMode/WB_InteractInputButton.uasset",
                "Bacchus/Art/UI/SeachMode/WB_SoulTrickResult.uasset",
                "Bacchus/Art/UI/Setting/WB_Setting.uasset",
                "Bacchus/Art/UI/Tips/WB_TipsList.uasset",
                "Bacchus/Art/UI/Title/WB_Credits.uasset",
                "Bacchus/Art/UI/Title/WB_DifficultySelect.uasset",
            ],
            "examples": [
                "WB_Common_OperateGuideItem.GlyphText: BCS_ButtonGuideGlyph Action=Select, Font=promptfont_Font Size=30; SetText copies In Text to TextBlock_54.",
                "WB_InteractInputButton.KeyGlyph: BCS_ButtonGuideGlyph Action=Interact, Font=promptfont_Font Size=30; Start(Action)/OnShowGuide(Text) only SetText TextBlock_55.",
                "WB_Setting.BackGuideGlyph: BCS_ButtonGuideGlyph Action=Back; WB_Common_OperateGuide spawns items with Action=Confirm and Action=Menu.",
            ],
            "note": "12 packages contain BCS_ButtonGuideGlyph subwidgets; WB_Common_OperateGuide references EBCS_ButtonGuideAction enum values via child items.",
        },
        "runtime_logic_status": (
            "Narrowed in b19: PromptFont payload, BCS_ButtonGuide* schema and 13 UI widget references are identified, but "
            "runtime glyph-selection logic and the default Glyphs map live in native C++/CDO data not present in cooked "
            "packages (scriptobjects.bin has only method names; WB_Setting has no captured Kismet). No cooked call sites "
            "for GetButtonGuideText/GetCurrentDeviceFamily/MakeMoveKeysGlyphToDeviceFamily were found."
        ),
        "ps4_glyph_labels": {
            "confirm": "Cross",
            "cancel": "Circle",
            "menu": "Options",
            "previous_tab": "L1",
            "next_tab": "R1",
            "directions": "D-pad",
            "camera_move": "L/R sticks",
            "note": "Use text/SVG glyphs created for the port; do not commit original font/image assets.",
        },
    }

    docs_supersession = [
        {
            "doc": "docs/input_architecture.md",
            "status": "updated_by_b19",
            "stale_claims_resolved_in_b19": [
                "Removed the claim that the loose cache has no DefaultInput.ini / DefaultGame.ini: section 1 now cites the extracted UE5 loose-pak configs (DefaultInput.ini, DefaultUINavSettings.ini, DefaultGame.ini, DefaultEngine.ini) and the 31 cooked native Enhanced Input assets.",
                "Corrected the three analog VDF action names from 'GameCamera', 'SearchMove', 'SearchCamera' to the actual 'Camera', 'Move', 'Search_Camera'.",
                "Section 3 now states that host keyboard defaults are clean-room test policy while original bindings live in native IMCs/DefaultInput.ini; section 7 lists the b07/b19 native input and glyph evidence and remaining assumptions; section 8 tabulates every b19 open-question outcome.",
            ],
            "authoritative_for": "Host C++ library API behaviour, deadzone defaults, auto-repeat and scripted backend tests.",
        },
        {
            "doc": "docs/input_ps4_hookup.md",
            "status": "still_valid_boundary_sketch",
            "notes": [
                "Adapter sketch, Ps4PadSample contract and mask table match src/input/ps4_pad_hook.hpp and this map.",
                "Mask constants and scePad* signatures remain unverified until the PS4 SDK toolchain task pins pad.h; layout is isolated in overrideable Ps4PadLayout.",
                "Adds no touchpad/gyro handling, matching the extracted original control scheme.",
            ],
        },
    ]

    return {
        "strategy": (
            "Implement the original control semantics directly on PS4 through the existing host-testable input library "
            "(Ps4PadSample -> GamepadState -> action mapping) plus a small native-style context state machine. "
            "Steam Input VDF/SteamInputBridge is a Windows distribution mechanism and must not be ported to PS4."
        ),
        "control_map": control_map,
        "ds4_physical_disposition": ds4_physical_disposition,
        "sticks": sticks,
        "native_context_state_machine": state_machine,
        "config_values": {
            "SIB_SteamInputSettings": sib,
            "DefaultUINavSettings": ui_nav,
            "CommonUISettings_section": configs["default_game"]["common_ui_settings"],
        },
        "implementation_steps": implementation_steps,
        "glyph_plan": glyph_plan,
        "docs_supersession": docs_supersession,
    }


# ---------------------------------------------------------------------------
# Cooked references, script classes, blockers, provenance, document build
# ---------------------------------------------------------------------------


def build_reflection_schema() -> dict:
    """b19: derived reflection schema dumped from the shipping exe via CUE4Parse usmap.
    Only schema facts are recorded; the generated usmap itself is not committed."""
    return {
        "source": (
            "CUE4Parse usmap reflection dump from the shipping Win64 exe during b19 "
            "(derived schema only; usmap not committed)."
        ),
        "note": (
            "Property names/types and enum ordering are confirmed from reflection. Default (CDO) values are not "
            "part of the usmap; fields omitted from cooked packages remain delta-serialization assumptions."
        ),
        "classes": {
            "InputModifier": {"super": "Object", "properties": []},
            "InputModifierSmooth": {
                "super": "InputModifier",
                "properties": [],
                "note": "Zero reflected properties; native C++ smoothing constants, no serialized parameters.",
            },
            "InputModifierSmoothDelta": {
                "super": "InputModifier",
                "properties": [
                    {"name": "SmoothingMethod", "type": "EnumProperty", "enum": "ENormalizeInputSmoothingType"},
                    {"name": "Speed", "type": "FloatProperty"},
                    {"name": "EasingExponent", "type": "FloatProperty"},
                ],
                "note": "Not used by any cooked input asset (0 references in cooked_input_assets.json).",
            },
            "InputModifierNegate": {
                "super": "InputModifier",
                "properties": [
                    {"name": "bX", "type": "BoolProperty"},
                    {"name": "bY", "type": "BoolProperty"},
                    {"name": "bZ", "type": "BoolProperty"},
                ],
            },
            "InputModifierSwizzleAxis": {
                "super": "InputModifier",
                "properties": [{"name": "Order", "type": "EnumProperty", "enum": "EInputAxisSwizzle"}],
            },
            "InputModifierDeadZone": {
                "super": "InputModifier",
                "properties": [
                    {"name": "LowerThreshold", "type": "FloatProperty"},
                    {"name": "UpperThreshold", "type": "FloatProperty"},
                    {"name": "Type", "type": "EnumProperty", "enum": "EDeadZoneType"},
                ],
            },
            "InputModifierScalar": {
                "super": "InputModifier",
                "properties": [{"name": "Scalar", "type": "StructProperty<Vector>"}],
            },
            "InputModifierResponseCurveExponential": {
                "super": "InputModifier",
                "properties": [{"name": "CurveExponent", "type": "StructProperty<Vector>"}],
            },
            "BCS_InputModifier_LookSettings": {
                "super": "InputModifier",
                "properties": [{"name": "Device", "type": "EnumProperty", "enum": "EBCS_LookInputDevice"}],
            },
            "InputAction": {
                "super": "DataAsset",
                "property_count": 11,
                "properties": [
                    "ActionDescription",
                    "bTriggerWhenPaused",
                    "bConsumeInput",
                    "bConsumesActionAndAxisMappings",
                    "bReserveAllMappings",
                    "TriggerEventsThatConsumeLegacyKeys",
                    "ValueType",
                    "AccumulationBehavior",
                    "Triggers",
                    "Modifiers",
                    "PlayerMappableKeySettings",
                ],
                "value_type_enum": "EInputActionValueType",
                "accumulation_behavior_enum": "EInputActionAccumulationBehavior",
            },
            "InputMappingContext": {
                "super": "DataAsset",
                "property_count": 7,
                "properties": [
                    "Mappings",
                    "DefaultKeyMappings",
                    "MappingProfileOverrides",
                    "InputModeFilterOptions",
                    "InputModeQueryOverride",
                    "RegistrationTrackingMode",
                    "ContextDescription",
                ],
            },
            "UINavSettings": {
                "super": "Object",
                "property_count": 24,
                "relevant_properties": [
                    {"name": "EnhancedInputContext", "type": "SoftObjectProperty"},
                    {"name": "EnhancedInputActions", "type": "SoftObjectProperty"},
                ],
                "note": "Exactly one EnhancedInputContext property; DefaultUINavSettings.ini overrides it to IMC_Menu.",
            },
            "SIB_SteamInputSettings": {
                "super": "DeveloperSettings",
                "property_count": 8,
                "properties": [
                    "bEnableSteamInput",
                    "ExplicitAppId",
                    "ActionManifestRelativePath",
                    "DefaultActionMappings",
                    "InGameActionSetName",
                    "MenuActionSetName",
                    "SearchActionSetName",
                    "KeyboardActivityWindowSeconds",
                ],
            },
            "SIB_SteamInputActionMappings": {
                "super": "PrimaryDataAsset",
                "properties": ["ActionSetNames", "DigitalMappings", "AnalogMappings"],
            },
            "BCS_InputConfig": {
                "super": "DataAsset",
                "properties": ["NativeInputActions", "AbilityInputActions"],
            },
            "BCS_AbilitySet": {
                "super": "PrimaryDataAsset",
                "properties": ["GrantedGameplayAbilities"],
            },
            "BCS_ButtonGuideGlyph": {
                "super": "TextBlock",
                "properties": [
                    {"name": "Action", "type": "EnumProperty", "enum": "EBCS_ButtonGuideAction"},
                    {"name": "DesignPreviewFamily", "type": "EnumProperty", "enum": "EBCS_ButtonGuideDeviceFamily"},
                ],
            },
            "BCS_ButtonGuideGlyphs": {
                "super": None,
                "properties": [
                    {"name": "Keyboard", "type": "StrProperty"},
                    {"name": "Xbox", "type": "StrProperty"},
                    {"name": "PlayStation", "type": "StrProperty"},
                    {"name": "Switch", "type": "StrProperty"},
                ],
            },
            "BCS_DeveloperSettings_ButtonGuide": {
                "super": "DeveloperSettings",
                "properties": [
                    {"name": "GlyphFont", "type": "StructProperty<SoftObjectPath>"},
                    {"name": "Glyphs", "type": "MapProperty<EnumProperty,StructProperty>"},
                ],
            },
            "BCS_InputGuideWidget": {
                "super": "UserWidget",
                "properties": [{"name": "KeyGlyph", "type": "ObjectProperty"}],
            },
            "BCS_ButtonGuideLibrary": {
                "super": "BlueprintFunctionLibrary",
                "properties": [],
                "methods_from_scriptobjects": [
                    "GetButtonGuideText",
                    "GetButtonGuideTextForFamily",
                    "GetCurrentDeviceFamily",
                    "MakeMoveKeysGlyphToDeviceFamily",
                ],
                "note": "BCS_ButtonGuideGlyph also exposes RefreshGlyph/SetAction in scriptobjects reflection.",
            },
        },
        "enums": {
            "EBCS_LookInputDevice": {"Mouse": 0, "Gamepad": 1, "EBCS_MAX": 2},
            "EInputAxisSwizzle": {
                "YXZ": 0,
                "ZYX": 1,
                "XZY": 2,
                "YZX": 3,
                "ZXY": 4,
                "EInputAxisSwizzle_MAX": 5,
            },
            "EDeadZoneType": {
                "Axial": 0,
                "Radial": 1,
                "UnscaledRadial": 2,
                "EDeadZoneType_MAX": 3,
            },
            "EInputActionValueType": {
                "Boolean": 0,
                "Axis1D": 1,
                "Axis2D": 2,
                "Axis3D": 3,
                "EInputActionValueType_MAX": 4,
            },
            "EInputActionAccumulationBehavior": {
                "TakeHighestAbsoluteValue": 0,
                "Cumulative": 1,
                "EInputActionAccumulationBehavior_MAX": 2,
            },
            "EPlayerMappableKeySettingBehaviors": {
                "InheritSettingsFromAction": 0,
                "OverrideSettings": 1,
                "IgnoreSettings": 2,
                "EPlayerMappableKeySettingBehaviors_MAX": 3,
            },
            "EBCS_ButtonGuideAction": {
                "Menu": 0,
                "Confirm": 1,
                "Select": 2,
                "Interact": 3,
                "Move": 4,
                "Back": 5,
                "EBCS_MAX": 6,
            },
            "EBCS_ButtonGuideDeviceFamily": {
                "Keyboard": 0,
                "Xbox": 1,
                "PlayStation": 2,
                "Switch": 3,
                "EBCS_MAX": 4,
            },
        },
    }


def build_script_classes_section(script_objects: dict, native: dict) -> dict:
    presence = {row["token"]: row["count"] for row in script_objects["tokens"]}
    absent = [token for token in SCRIPT_OBJECT_TOKENS if token not in presence]
    return {
        "scriptobjects_scan": script_objects,
        "absent_tokens": absent,
        "native_cooked_class_counts": native["summary"]["class_counts"],
        "note": (
            "scriptobjects.bin token counts are byte-substring counts of reflected class/method names in the cooked "
            "script object registry; they confirm class existence only, not behaviour or blueprints. Absent tokens "
            "may still exist in per-package .uasset/.uexp files or be stripped/inlined."
        ),
    }


def build_open_questions_blockers(
    native: dict,
    configs: dict,
    cooked_refs: dict,
    exe_scan: dict,
    layout: dict,
    script_classes: dict,
) -> dict:
    items = [
        {
            "id": "ps4_sdk_toolchain_hardware_absent",
            "status": "blocker",
            "confidence": "unverified",
            "summary": "No PS4 toolchain, OpenOrbis pad.h header or PS4 hardware is available in this workspace.",
            "detail": (
                "Ps4PadLayout masks in src/input/ps4_pad_hook.hpp come from public OpenOrbis pad.h values and could "
                "not be compiled/checked against the CI-pinned SDK. The PS4 backend adapter is still a documented sketch."
            ),
            "next_step": "When c01/c03/c07 provide the SDK/toolchain, compile the pad sampler, confirm ScePadButtonDataOffset values and ScePadData field names, then run on hardware.",
            "resolution": (
                "Not resolved by b19 (out of scope): no PS4 SDK/toolchain or console hardware exists in this workspace; "
                "the PS4 mapping itself did not change. Host compilation/tests against fake <orbis/Pad.h> only."
            ),
            "evidence": [
                "tools/input/run_tests.py (host C++/Python tests; no PS4 SDK or hardware execution)",
                "reports/tasks/s04.md (host cross-compile against OpenOrbis v0.5.4 sysroot; on-console run pending)",
            ],
        },
        {
            "id": "ue_engine_default_modifier_values",
            "status": "narrowed",
            "confidence": "engine_default",
            "summary": (
                "Modifier/action property schemas and enum values are confirmed from shipping-exe usmap reflection; "
                "omitted CDO values remain public-UE default assumptions."
            ),
            "detail": (
                "b19 CUE4Parse usmap dump of the shipping exe confirms property names/types/enums: "
                "InputModifierNegate {bX,bY,bZ BoolProperty}; InputModifierSwizzleAxis {Order : EInputAxisSwizzle "
                "(YXZ=0,ZYX=1,XZY=2,YZX=3,ZXY=4)}; InputModifierDeadZone {LowerThreshold,UpperThreshold FloatProperty, "
                "Type : EDeadZoneType (Axial=0,Radial=1,UnscaledRadial=2)}; InputModifierScalar {Scalar : Vector}; "
                "InputModifierResponseCurveExponential {CurveExponent : Vector}; InputAction {ValueType : "
                "EInputActionValueType (Boolean=0,Axis1D=1,Axis2D=2,Axis3D=3), AccumulationBehavior, Triggers, Modifiers, "
                "bTriggerWhenPaused, bConsumeInput, ...}. Cooked unversioned packages omit default-valued fields: "
                "Negate_0 serializes bX=false,bZ=false; DeadZone/SwizzleAxis subobjects serialize no properties; only "
                "axis InputActions serialize ValueType; ResponseCurveExponential(2,2,2) and Scalar(90,70,1) are "
                "serialized and confirmed. Engine BaseInput.ini/BaseEngine.ini had no modifier default values. No local "
                "UE engine source/build/CDO dump exists, so omitted defaults (Negate bY=true, SwizzleAxis YXZ, DeadZone "
                "0.2/1.0/Radial, Scalar 1,1,1, InputAction Boolean) remain public-UE assumptions."
            ),
            "next_step": (
                "No change needed for the PS4 clean-room mapping. If exact engine parity is later required, inspect a "
                "matching UE 5.8 editor build or run a PIE probe to read the modifier CDO defaults."
            ),
            "resolution": (
                "Narrowed: schema/type/enum questions resolved from shipping-exe reflection; omitted default values "
                "cannot be extracted from cooked assets and stay labelled engine_default assumptions."
            ),
            "evidence": [
                "native_enhanced_input.reflection_schema (CUE4Parse usmap dump from shipping exe; schema only)",
                "analysis/input/cooked_input_assets.json (serialized modifier props)",
                "Engine/Config/BaseInput.ini and BaseEngine.ini (no modifier CDO defaults)",
            ],
        },
        {
            "id": "bcs_looksettings_mouse_device_assumption",
            "status": "resolved",
            "confidence": "confirmed_schema / inferred_default",
            "summary": (
                "BCS_InputModifier_LookSettings.Device defaults to Mouse (enum 0); Mouse2D omits Device while "
                "Gamepad_Right2D serializes Gamepad."
            ),
            "detail": (
                "b19 shipping-exe usmap: BCS_InputModifier_LookSettings : InputModifier has exactly one reflected "
                "property Device : EBCS_LookInputDevice with values Mouse=0, Gamepad=1, EBCS_MAX=2. In IMC_Search, "
                "BCS_InputModifier_LookSettings_1 on Gamepad_Right2D serializes Device=EBCS_LookInputDevice::Gamepad; "
                "BCS_InputModifier_LookSettings_0 on Mouse2D serializes no properties. Unversioned cooked serialization "
                "omits default-valued fields, so the omitted Device on the Mouse2D mapping takes the class default Mouse. "
                "The native CDO is not stored in cooked packages, so this is inferred from the confirmed schema + delta "
                "serialization, but it is unambiguous: Gamepad would have been serialized as on the sibling subobject."
            ),
            "next_step": (
                "None for input mapping. The native modifier effect (device-specific look scaling) is native C++ and "
                "does not alter the clean-room PS4 mapping."
            ),
            "resolution": (
                "Resolved: LookSettings_0 on Mouse2D = EBCS_LookInputDevice::Mouse; LookSettings_1 on Gamepad_Right2D "
                "= EBCS_LookInputDevice::Gamepad. modifier effective output now records Mouse with inferred_default "
                "confidence."
            ),
            "evidence": [
                "native_enhanced_input.reflection_schema.classes.BCS_InputModifier_LookSettings",
                "native_enhanced_input.reflection_schema.enums.EBCS_LookInputDevice",
                "analysis/input/cooked_input_assets.json#Bacchus/Gameplay/Input/IMC_Search.uasset (subobjects LookSettings_0/_1)",
            ],
        },
        {
            "id": "camera_consumer_dual_mappings",
            "status": "narrowed",
            "confidence": "confirmed_bindings / asset_consumer_trace_confirmed / native_main_game_path_unresolved",
            "summary": (
                "IA_LookGamepad has zero consumers in cooked assets; IA_Look is consumed by BP_Player_Search for the "
                "search camera; InputModifierSmooth is native with zero reflected parameters."
            ),
            "detail": (
                "Cooked JSON scan (3,672 packages): IA_LookGamepad appears only in its own asset and IMC_MainGame (plus "
                "imports); legacy raw substring scan (8,403 files) agrees. IA_Look appears in IA_Look, IA_LookGamepad "
                "(string import), IMC_MainGame, IMC_Search and BP_Player_Search. BP_Player_Search Kismet: SetupCommon "
                "adds IMC_Search priority 1 with bIgnoreAllPressedKeysUntilRelease=true; EndSearch removes it; the "
                "IA_Look handler converts Axis2D -> Yaw = X * CameraRotationSpeedRate via AddControllerYawInput and "
                "Pitch = (-Y) * CameraRotationSpeedRate via AddControllerPitchInput. BP_Drinker_Player "
                "OnStartGamePhase_Event adds IMC_MainGame priority 0 with bIgnoreAllPressedKeysUntilRelease=true and "
                "grants the start ability, but neither BP_Drinker_Player nor BP_PlayerController_MainGame, "
                "BP_LookPlayerCamera, CA_PlayerCamera or CDE_PlayerCamera has an IA_Look/IA_LookGamepad handler. "
                "CDE_PlayerCamera search branch reads pawn GetControlRotation(); main-game branch uses "
                "CSV_PlayerCamera_MainGame fixed/offset variables plus BCS_GameplayCamerasPlayerCameraManager offsets. "
                "InputModifierSmooth is native /Script/EnhancedInput.InputModifierSmooth with zero reflected properties "
                "(usmap) and no serialized props on IA_LookGamepad, so it has no tunable parameters in cooked data; "
                "InputModifierSmoothDelta (SmoothingMethod/Speed/EasingExponent) is unused by shipped input assets. "
                "Remaining uncertainty: the native/engine main-game camera consumer was not executed or disassembled, "
                "so its exact binding (if any) to IA_Look is unproven."
            ),
            "next_step": (
                "Optional only if exact main-game camera parity is needed: disassemble or runtime-probe the Windows "
                "native camera path. No PS4 action: keep right-stick camera in both action sets as mapped."
            ),
            "resolution": (
                "Narrowed: dual-mapping consumer traced in all cooked assets/Kismet - IA_LookGamepad is orphaned and "
                "its Smooth modifier has no parameters; IA_Look is the active BP_Player_Search search-camera action. "
                "Main-game camera consumption occurs in native code not recoverable from cooked assets; no PS4 mapping "
                "change."
            ),
            "evidence": [
                "analysis/input/cooked_input_assets.json#Bacchus/Gameplay/Input/IMC_MainGame.uasset",
                "analysis/input/cooked_input_assets.json#Bacchus/Gameplay/Input/IA_LookGamepad.uasset",
                "camera_gyro_touchpad.camera.consumer_trace_b19",
                "BP_Player_Search.uasset / BP_Drinker_Player.uasset / CDE_PlayerCamera.uasset (Kismet via tools/gameplay/state_probe)",
                "3,672-package cooked JSON scan + 8,403-file legacy raw scan + shipping-exe usmap schema",
            ],
        },
        {
            "id": "ic_uinav_vs_imc_menu_runtime",
            "status": "resolved",
            "confidence": "confirmed_config_and_assets",
            "summary": (
                "UINavigation's configured EnhancedInputContext is IMC_Menu; IC_UINav is a mapping-identical plugin "
                "asset not referenced by game config or cooked game packages."
            ),
            "detail": (
                "DefaultUINavSettings.ini [/Script/UINavigation.UINavSettings] sets EnhancedInputContext="
                "/Game/Bacchus/Gameplay/Input/IMC_Menu.IMC_Menu (line 4); DefaultGame.ini lists DefaultUINavSettings.ini "
                "in AllowedConfigFiles and AlwaysCook /UINavigation/Input. Shipping-exe usmap confirms UINavSettings "
                "(24 props) has exactly one EnhancedInputContext SoftObjectProperty (plus EnhancedInputActions "
                "SoftObjectProperty). IC_UINav exists only in plugin content "
                "Plugins/UINavigation/Content/Input/IC_UINav.uasset with the same 18-mapping signature as IMC_Menu; "
                "zero references appear in 3,672 cooked game package JSONs. Exe reflection still contains the plugin "
                "default path /UINavigation/Input/IC_UINav.IC_UINav, consistent with an unconfigured plugin default/"
                "fallback. Therefore the push context selected at runtime is the configured IMC_Menu, not IC_UINav."
            ),
            "next_step": "None; keep IMC_Menu as the canonical UI mapping context (IC_UINav is mapping-equivalent).",
            "resolution": (
                "Resolved: UI runtime context = IMC_Menu via DefaultUINavSettings.ini; IC_UINav = unused plugin "
                "default/fallback duplicate (same 18 mappings)."
            ),
            "evidence": [
                "Config/DefaultUINavSettings.ini (line 4)",
                "Config/DefaultGame.ini (AllowedConfigFiles + AlwaysCook /UINavigation/Input)",
                "native_enhanced_input.reflection_schema.classes.UINavSettings",
                "Plugins/UINavigation/Content/Input/IC_UINav.uasset (mapping-identical to IMC_Menu)",
                "3,672 cooked JSON scan: zero IC_UINav references in game packages",
            ],
        },
        {
            "id": "steamworks_runtime_not_tested",
            "status": "blocker_for_windows_steam_path_only",
            "confidence": "confirmed_strings / untested_runtime",
            "summary": "SteamInputBridge runtime (manifest acceptance, action set activation, menu layers) was not executed.",
            "detail": (
                "No Steam client/game runtime test was run; the bridge's presence and behaviour are evidenced by "
                "uplugin/INI/cooked DA/reflection strings and exe fallback messages. This does not block PS4, which "
                "does not use Steam Input."
            ),
            "next_step": "Optional: run a Steam Input test on Windows with Steam running to observe SIB_SteamInputSubsystem logs (ActionSet/Digital/Analog) and PushMenuLayer/PopMenuLayer.",
            "resolution": (
                "Not resolved by b19 (out of scope): no Steam client/runtime execution was performed; only static "
                "config/asset/exe evidence exists. This blocks only the Windows Steam path, not PS4."
            ),
            "evidence": [
                "Config/DefaultGame.ini [SIB_SteamInputSettings]",
                "analysis/input/cooked_input_assets.json#Bacchus/Gameplay/Input/DA_SteamInputMappings_Player.uasset",
                "shipping-exe reflection/fallback strings (bridge_plugin in this JSON)",
            ],
        },
        {
            "id": "menu_action_set_and_layer_semantics",
            "status": "resolved",
            "confidence": "confirmed_config_and_data / native_layer_api_unused",
            "summary": (
                "Steam bridge binds both InGame and Menu to GameControls and Search to SearchControls; shipped VDFs and "
                "DA define no layers."
            ),
            "detail": (
                "DefaultGame.ini [SIB_SteamInputSettings] lines 440-443: DefaultActionMappings=DA_SteamInputMappings_Player, "
                "InGameActionSetName=GameControls, MenuActionSetName=GameControls, SearchActionSetName=SearchControls. "
                "Cooked DA_SteamInputMappings_Player serializes ActionSetNames=[GameControls, SearchControls] and all "
                "21 manifest actions (18 DigitalMappings + 3 AnalogMappings). All 9 controller VDFs and the manifest "
                "contain 0 'layers' blocks, so no layer can be activated by shipped config. Exe reflection exposes "
                "native SIB methods PushMenuLayer/PopMenuLayer/GetMenuLayerDepth, and scriptobjects contains those names "
                "once each, but no cooked asset/config references them; menu thus stays on GameControls with no layer "
                "stack defined in shipped data."
            ),
            "next_step": (
                "None for PS4 (native IMC_Menu/IMC_SettingMenu/IMC_Search states are used). Optional Windows runtime "
                "instrumentation only if bridge layer call logs are ever needed."
            ),
            "resolution": (
                "Resolved from shipped config/data: InGame=Menu=GameControls, Search=SearchControls, 0 VDF layers; "
                "native menu-layer methods exist in the binary but are not configured or referenced by shipped data."
            ),
            "evidence": [
                "Config/DefaultGame.ini (lines 440-443)",
                "Config/SteamInput/*.vdf (0 layers blocks across manifest + 9 controller VDFs)",
                "analysis/input/cooked_input_assets.json#Bacchus/Gameplay/Input/DA_SteamInputMappings_Player.uasset",
                "scriptobjects.bin / shipping-exe reflection strings (PushMenuLayer/PopMenuLayer/GetMenuLayerDepth)",
            ],
        },
        {
            "id": "input_config_ability_tag_binding",
            "status": "resolved",
            "confidence": "confirmed_asset_and_scan",
            "summary": (
                "Shipped player input config has no active ability-tag bindings: Data_InputConfig_Player serializes "
                "only AbilityInputActions {Bacchus: None} and Data_AbilitySet_Player is empty."
            ),
            "detail": (
                "Cooked Data_InputConfig_Player (BCS_InputConfig: NativeInputActions + AbilityInputActions map props) "
                "serializes only AbilityInputActions with one entry TagName 'Bacchus' -> None; NativeInputActions is "
                "omitted (default empty). Data_AbilitySet_Player (BCS_AbilitySet: GrantedGameplayAbilities array) "
                "serializes no properties. Data_Initialize_Player references AbilitySets=[Data_AbilitySet_Player], "
                "InputConfig=Data_InputConfig_Player, AlcoholMax=13. usmap confirms BCS_InputConfig and BCS_AbilitySet "
                "schema; scriptobjects has FindAbilityInputActionForTag and FindNativeInputActionForTag names, but "
                "3,672 cooked package JSONs contain 0 references/calls and the legacy raw scan finds both names only "
                "in scriptobjects.bin."
            ),
            "next_step": (
                "None; the shipped config requires no ability-tag input routing. If future port abilities need input "
                "tags, define them in port data rather than relying on the empty original asset."
            ),
            "resolution": (
                "Resolved: shipped AbilityInputActions maps only tag Bacchus -> None and the ability set grants "
                "nothing; no shipped asset uses FindAbilityInputActionForTag/FindNativeInputActionForTag. Ability-tag "
                "input binding is effectively empty and unused in the original build."
            ),
            "evidence": [
                "analysis/input/cooked_input_assets.json#Bacchus/Gameplay/Character/Player/Data_InputConfig_Player.uasset",
                "Cooked JSON: Data_AbilitySet_Player.uasset (no serialized props) and Data_Initialize_Player.uasset",
                "3,672-package cooked JSON scan + 8,403-file legacy raw scan (FindAbilityInputActionForTag/FindNativeInputActionForTag only in scriptobjects.bin)",
            ],
        },
        {
            "id": "glyph_assets_and_selection",
            "status": "narrowed",
            "confidence": "confirmed_assets_and_schema / native_selection_unresolved",
            "summary": (
                "PromptFont payload, BCS_ButtonGuide* reflection schema and 13 cooked UI widget references were located; "
                "native glyph-selection logic and the default Glyphs map remain unrecovered."
            ),
            "detail": (
                "DefaultGame.ini [BCS_DeveloperSettings_ButtonGuide] line 516 sets GlyphFont=/Game/Bacchus/Gameplay/Font/"
                "promptfont_Font.promptfont_Font and no Glyphs overrides; [BCS_ChobiSettings] names InputGuideWidgetClass="
                "/Game/Bacchus/Art/UI/SeachMode/WB_InteractInputButton.WB_InteractInputButton_C. The font payload lives at "
                "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Font/promptfont/promptfont.ufont (255,836 bytes, "
                "sha256 c406acfe19d2a4f3cf802b3df1dadf12cf581274b6cd4cc5707e8cfe5bfe7117) and parses as 4-byte length + "
                "TrueType/OpenType PromptFont Regular 1.0 (SIL OFL 1.1; 1,339 mapped codepoints). Shipping-exe usmap: "
                "BCS_ButtonGuideGlyph : TextBlock {Action : EBCS_ButtonGuideAction Menu=0..Back=5, DesignPreviewFamily : "
                "EBCS_ButtonGuideDeviceFamily Keyboard=0,Xbox=1,PlayStation=2,Switch=3}; BCS_ButtonGuideGlyphs "
                "{Keyboard/Xbox/PlayStation/Switch StrProperty}; BCS_DeveloperSettings_ButtonGuide {GlyphFont, Glyphs "
                "Map<enum,struct>}; BCS_InputGuideWidget {KeyGlyph}; BCS_ButtonGuideLibrary methods GetButtonGuideText/"
                "GetButtonGuideTextForFamily/GetCurrentDeviceFamily/MakeMoveKeysGlyphToDeviceFamily exist only in "
                "scriptobjects/exe strings. 13 cooked UI packages reference BCS_ButtonGuide* (12 contain "
                "BCS_ButtonGuideGlyph subwidgets; examples: WB_Common_OperateGuideItem.GlyphText Action=Select promptfont "
                "Size=30; WB_InteractInputButton.KeyGlyph Action=Interact promptfont Size=30; WB_Setting.BackGuideGlyph "
                "Action=Back; WB_Common_OperateGuide items Action=Confirm/Menu). No default Glyphs map entries or "
                "selection code appear in DefaultGame.ini, cooked assets or plain strings; WB_Setting has no captured "
                "Kismet and operand widgets only SetText, so runtime glyph selection remains native/CDO."
            ),
            "next_step": (
                "If pixel-identical glyphs are required, generate a small port glyph atlas from PromptFont's OFL "
                "codepoints in an external build step (never commit .ufont/.ttf) or draw equivalent vector icons; "
                "device-family selection logic is not recoverable from cooked data."
            ),
            "resolution": (
                "Narrowed: font payload, BCS_ButtonGuide* schema and 13 UI references located (PlayStation family "
                "exists); selection algorithm and default glyph strings are native/runtime data not present in cooked "
                "packages. PS4 keeps its own text/SVG labels and never commits the original font."
            ),
            "evidence": [
                "Config/DefaultGame.ini (lines 501 and 515-516)",
                "Content/Bacchus/Gameplay/Font/promptfont/promptfont.ufont (header/cmap/name table parsed; not committed)",
                "native_enhanced_input.reflection_schema.classes.BCS_ButtonGuideGlyph / BCS_ButtonGuideGlyphs / BCS_DeveloperSettings_ButtonGuide",
                "ps4_implementation.glyph_plan",
                "WB_Common_OperateGuideItem.uasset / WB_InteractInputButton.uasset / WB_Setting.uasset (props via state_probe)",
            ],
        },
        {
            "id": "docs_stale_input_architecture",
            "status": "resolved",
            "confidence": "confirmed",
            "summary": (
                "docs/input_architecture.md updated in b19 to fix stale config/analog-action claims and document "
                "native Enhanced Input/glyph evidence and b19 outcomes."
            ),
            "detail": (
                "The doc now cites the extracted DefaultInput.ini/DefaultUINavSettings.ini/DefaultGame.ini/"
                "DefaultEngine.ini and 31 cooked native Enhanced Input assets, uses the actual Camera/Move/Search_Camera "
                "VDF action names, clarifies that host keyboard defaults are clean-room policy, replaces the 'not yet "
                "verified in-engine bindings' bullet with confirmed native findings, and adds section 8 tabulating "
                "every b19 open_questions_blockers outcome. Host C++ API/deadzone/auto-repeat sections remain "
                "authoritative for src/input."
            ),
            "next_step": "None; keep analysis/input/input_map.json as the normative original-input reference.",
            "resolution": (
                "Resolved: docs/input_architecture.md updated consistently with analysis/input/input_map.json; "
                "ps4_implementation.docs_supersession records status updated_by_b19."
            ),
            "evidence": [
                "docs/input_architecture.md (sections 1, 3, 7, 8)",
                "ps4_implementation.docs_supersession",
            ],
        },
        {
            "id": "substring_reference_scan_limitations",
            "status": "limitation",
            "confidence": "confirmed_method",
            "summary": "Cooked reference counts and scriptobjects counts use raw byte-substring matching.",
            "detail": (
                f"Cooked reference scan covered {cooked_refs['scanned_files']} files ({cooked_refs['scanned_bytes']} bytes) "
                "of legacy-extracted .uasset/.uexp/.umap/.bin and counts package name occurrences including the asset's own "
                "package; it does not parse import tables. Exe scans count ASCII/UTF-16LE byte substrings in the shipped "
                "executable, not disassembly. b19 cross-checked the scan with 3,672 cooked package JSONs, CUE4Parse "
                "state_probe Kismet/export dumps for relevant Blueprints/UI assets and a shipping-exe usmap reflection "
                "schema; key absences (IA_LookGamepad consumer, IC_UINav game refs, FindAbilityInputActionForTag call "
                "sites) were corroborated across those independent views. Native function bodies, CDO defaults and "
                "disassembly remain outside scope."
            ),
            "next_step": "Use the listed package paths as pointers for deeper Blueprint/asset tracing rather than as proof of active runtime use.",
            "resolution": (
                "Accepted method limitation; b19 corroborated key absences with typed cooked JSON/Kismet/usmap probes. "
                "Not a blocker for the PS4 mapping."
            ),
            "evidence": [
                "cooked_references",
                "3,672 cooked package JSONs",
                "tools/gameplay/state_probe Kismet/export dumps",
                "shipping-exe usmap reflection schema",
            ],
        },
    ]
    return {
        "counts": {
            "total": len(items),
            "resolved": sum(1 for i in items if i["status"] == "resolved"),
            "narrowed": sum(1 for i in items if i["status"] == "narrowed"),
            "blocker": sum(1 for i in items if i["status"] == "blocker"),
            "blocker_for_windows_steam_path_only": sum(
                1 for i in items if i["status"] == "blocker_for_windows_steam_path_only"
            ),
            "limitation": sum(1 for i in items if i["status"] == "limitation"),
            "open_question": sum(1 for i in items if i["status"] == "open_question"),
        },
        "items": items,
    }


def build_document(steaminput_dir: Path, extracted_root: Path) -> dict:
    game_root = steaminput_dir.parents[1]
    exe_path = game_root / GAME_EXE_REL
    if not exe_path.is_file():
        raise FileNotFoundError(f"shipping exe not found: {exe_path}")
    loose_pak_dir = extracted_root / "loose" / "pak"
    legacy_dir = extracted_root / "legacy"
    if not loose_pak_dir.is_dir():
        raise FileNotFoundError(f"loose pak config dir not found: {loose_pak_dir}")
    if not legacy_dir.is_dir():
        raise FileNotFoundError(f"legacy cooked dir not found: {legacy_dir}")

    # --- read & parse every source ---------------------------------------
    manifest = vdf_extract.extract(steaminput_dir)
    configs = load_configs(loose_pak_dir)
    cooked = load_cooked_dump(REPO_ROOT / COOKED_ASSETS_REL)
    native = build_native_section(cooked, legacy_dir)
    layout = load_ps4_layout(REPO_ROOT / PS4_HEADER_REL)
    vdf_scan = scan_vdf_tokens(steaminput_dir)
    exe_scan = scan_exe(exe_path)
    script_objects = scan_scriptobjects(legacy_dir)
    cooked_refs = scan_cooked_references(legacy_dir)

    controllers_internal = []
    for cfg in manifest["configurations"]:
        entry = load_controller_entry(steaminput_dir, cfg, manifest["canonical_bindings"])
        entry["slot"] = cfg.get("slot")
        controllers_internal.append(entry)
    controllers_internal.sort(key=lambda e: e["public"]["file"])

    # --- derived sections -------------------------------------------------
    steam_section, ps4_meta = build_steam_input_section(
        manifest, controllers_internal, vdf_scan, layout
    )
    logical_section, _enriched = build_logical_section(
        manifest,
        native["bridge_action_mappings"],
        native["mapping_contexts"],
        ps4_meta["emissions"],
        layout,
    )
    bridge_section = build_bridge_section(
        configs, manifest, native["bridge_action_mappings"], exe_scan, script_objects
    )
    camera_section = build_camera_gyro_touchpad(native, configs["default_input"], vdf_scan, layout)
    steam_vs_native = build_steam_vs_native(
        manifest,
        controllers_internal,
        native,
        native["bridge_action_mappings"],
        configs,
        logical_section,
        vdf_scan,
        exe_scan,
    )
    ps4_impl = build_ps4_implementation(
        logical_section, native, configs, ps4_meta, layout
    )
    script_classes = build_script_classes_section(script_objects, native)
    open_q = build_open_questions_blockers(
        native, configs, cooked_refs, exe_scan, layout, script_classes
    )

    # --- provenance -------------------------------------------------------
    committed_manifest_path = REPO_ROOT / "data" / "input" / "steaminput_manifest.json"
    manifest_json_bytes, manifest_json_sha = sha256_file(committed_manifest_path)
    cooked_dump_bytes, cooked_dump_sha = sha256_file(REPO_ROOT / COOKED_ASSETS_REL)
    hook_bytes, hook_sha = sha256_file(REPO_ROOT / PS4_HEADER_REL)
    provenance = {
        "note": (
            "Host cache absolute paths are intentionally omitted from committed output. Original game bytes stay "
            "outside the repository; only sizes, SHA-256 hashes, relative names and parsed facts are recorded."
        ),
        "steaminput": {
            "directory": "PUKEY_GODDESS_SHOT_TRICK/Config/SteamInput",
            "manifest": {
                "file": manifest["source"]["manifest_file"],
                "bytes": manifest["source"]["manifest_bytes"],
                "sha256": manifest["source"]["manifest_sha256"],
            },
            "controller_vdfs": [
                {
                    "file": c["public"]["file"],
                    "slot": c.get("slot"),
                    "controller_type": c["public"]["controller_type"],
                    "bytes": c["public"]["bytes"],
                    "sha256": c["public"]["sha256"],
                }
                for c in controllers_internal
            ],
        },
        "shipping_exe": {
            "file": (Path("PUKEY_GODDESS_SHOT_TRICK") / GAME_EXE_REL).as_posix(),
            "bytes": exe_scan["bytes"],
            "sha256": exe_scan["sha256"],
        },
        "staged_configs": configs["files"],
        "cooked_scriptobjects": {
            "file": script_objects["file"],
            "bytes": script_objects["bytes"],
            "sha256": script_objects["sha256"],
        },
        "committed_derived_inputs": {
            "steaminput_manifest_json": {
                "file": "data/input/steaminput_manifest.json",
                "bytes": manifest_json_bytes,
                "sha256": manifest_json_sha,
            },
            "cooked_input_assets_json": {
                "file": COOKED_ASSETS_REL.as_posix(),
                "bytes": cooked_dump_bytes,
                "sha256": cooked_dump_sha,
            },
            "ps4_pad_hook_hpp": {
                "file": PS4_HEADER_REL.as_posix(),
                "bytes": hook_bytes,
                "sha256": hook_sha,
            },
        },
        "b19_probe_methods": {
            "note": (
                "b19 cross-check evidence derived during task b19; probe dumps/usmap are not committed. "
                "Only aggregate schema/facts are recorded in this JSON."
            ),
            "cooked_json_packages_scanned": 3672,
            "legacy_raw_files_scanned": 8403,
            "legacy_raw_bytes_scanned": 936735172,
            "state_probe_ui_assets": 244,
            "state_probe_camera_assets": 11,
            "usmap_generated_file": {
                "bytes": 1651197,
                "sha256": "d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de",
                "committed": False,
            },
        },
    }

    summary = {
        "steam_input_action_sets": steam_section["summary"]["action_set_count"],
        "steam_input_actions": steam_section["summary"]["action_count"],
        "steam_input_controllers": steam_section["summary"]["controller_count"],
        "steam_canonical_bindings_per_controller": steam_section["summary"]["canonical_binding_count"],
        "bridge_digital_mappings": native["summary"]["bridge_mappings"]["digital"],
        "bridge_analog_mappings": native["summary"]["bridge_mappings"]["analog"],
        "bridge_mapped_vdf_actions": native["summary"]["bridge_mappings"]["total"],
        "native_input_actions": native["summary"]["input_actions"]["total"],
        "native_input_mapping_contexts": native["summary"]["mapping_contexts"]["total"],
        "native_mappings": native["summary"]["mapping_contexts"]["mapping_total"],
        "logical_actions": logical_section["summary"]["logical_action_count"],
        "cooked_input_assets": native["summary"]["asset_count"],
        "ps4_layout_fields": len(PS4_LAYOUT_FIELDS),
        "open_questions_and_blockers": open_q["counts"],
    }

    return {
        "schema": SCHEMA,
        "task": TASK,
        "agent": AGENT,
        "updated_by": "b19 (agent-55): resolved/narrowed open_questions_blockers with shipping-exe usmap schema, cooked-package/Kismet probes and docs updates",
        "title": "Drunken Goddess Reflux - complete input action map (Steam Input VDF + native Enhanced Input + PS4 DualShock 4)",
        "generated_by": "tools/input/extract_input_map.py",
        "confidence_legend": {
            "confirmed": "Directly parsed from shipped VDFs, staged INI/uplugin, cooked assets or reflected exe/scriptobjects strings; reproducible via this script.",
            "engine_default": "Field omitted from the cooked asset (delta serialization); public Unreal Engine default assumed, schema confirmed by b19 usmap but value not verified by a local engine build.",
            "inferred_default": "Property omitted by delta serialization; value inferred from a confirmed reflection schema enum/order plus documented default (e.g. LookSettings.Device=Mouse=0); native CDO not dumped.",
            "confirmed_no_serialized_parameters": "Class/subobject confirmed to have zero reflected/serialized properties (e.g. native InputModifierSmooth); no tunable values exist in cooked data.",
            "hypothesis": "Inferred from naming/context or partial serialized data; not directly confirmed.",
            "unverified_blocker": "Cannot be verified in this workspace (missing PS4 SDK/toolchain/hardware or Steam runtime).",
        },
        "summary": summary,
        "provenance": provenance,
        "steam_input": steam_section,
        "bridge_plugin": bridge_section,
        "native_enhanced_input": {
            "summary": native["summary"],
            "default_input_ini": configs["default_input"],
            "default_ui_nav_settings_ini": configs["default_ui_nav_settings"],
            "default_engine_evidence": configs["default_engine"],
            "default_game_evidence": configs["default_game"],
            "input_actions": native["input_actions"],
            "mapping_contexts": native["mapping_contexts"],
            "uinav_enhanced_input_actions": native["uinav_enhanced_input_actions"],
            "data_input_config_player": native["input_config"],
            "reflection_schema": build_reflection_schema(),
            "engine_default_assumptions": [
                "InputAction ValueType defaults to Boolean when not serialized (schema: EInputActionValueType Boolean=0,Axis1D=1,Axis2D=2,Axis3D=3; only axis actions serialize ValueType).",
                "Negate: omitted axis booleans default true (bX=bY=bZ=true); serialized false values override (schema: bX/bY/bZ BoolProperty; CDO not dumped).",
                "SwizzleAxis: omitted Order defaults to YXZ (schema: EInputAxisSwizzle YXZ=0,ZYX=1,XZY=2,YZX=3,ZXY=4; used by IMC_Search WASD/arrow movement).",
                "DeadZone: omitted thresholds/type default to 0.2 / 1.0 / Radial (schema: LowerThreshold/UpperThreshold FloatProperty, EDeadZoneType Axial=0,Radial=1,UnscaledRadial=2; CDO not dumped).",
                "Scalar: omitted Scalar defaults to (1,1,1) (schema: Scalar : Vector).",
                "BCS_InputModifier_LookSettings: Device omitted on Mouse2D means default EBCS_LookInputDevice::Mouse (enum 0); sibling Gamepad_Right2D serializes Gamepad (enum 1).",
                "InputModifierSmooth: native /Script/EnhancedInput.InputModifierSmooth with zero reflected properties; no tunable parameters exist in cooked data (InputModifierSmoothDelta has SmoothingMethod/Speed/EasingExponent but is unused).",
                "InputTriggerHold HoldTimeThreshold serialized 0.0 in IMC_Debug.",
                "Cooked assets use EInputActionValueType / EPlayerMappableKeySettingBehaviors::InheritSettingsFromAction / EBCS_LookInputDevice::Gamepad enum strings.",
                "All schema facts above come from the b19 shipping-exe usmap reflection dump; omitted default values remain engine_default/inferred_default because no local UE engine build/CDO dump exists.",
            ],
            "asset_manifest": native["asset_manifest"],
        },
        "logical_actions": logical_section,
        "camera_gyro_touchpad": camera_section,
        "steam_vs_native": steam_vs_native,
        "ps4_implementation": ps4_impl,
        "cooked_references": {
            **cooked_refs,
            "source_legacy_root_relative": "PUKEY_GODDESS_SHOT_TRICK/... (see legacy_file entries in native_enhanced_input.asset_manifest)",
            "note": (
                "Byte-substring reference counts over legacy-extracted packages; each asset's own package contains "
                "its name, so count>=1 always includes self. Non-self referencing files are the actionable evidence."
            ),
        },
        "script_classes": script_classes,
        "open_questions_blockers": open_q,
    }


def render_json_bytes(document: dict) -> bytes:
    return (json.dumps(document, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def find_steaminput_dir(cache_arg: str | None) -> Path:
    candidates: list[Path] = []
    if cache_arg:
        candidates.append(Path(cache_arg))
    env = os.environ.get("DG_ORIGINAL_CACHE")
    if env:
        candidates.append(Path(env))
    candidates.extend(
        [
            Path(r"C:\dgps4-cache\original"),
            REPO_ROOT.parent / "dgps4-cache" / "original",
        ]
    )
    tried: list[str] = []
    for root in candidates:
        for sub in (
            root / vdf_extract.STEAMINPUT_SUBPATH,
            root / "Config" / "SteamInput",
            root,
        ):
            tried.append(str(sub))
            if (sub / MANIFEST_FILE).is_file():
                return sub
    raise FileNotFoundError(
        "Steam Input cache not found (tried: " + ", ".join(tried) + "). "
        "Pass --cache <original cache root> or set DG_ORIGINAL_CACHE."
    )


def find_extracted_root(arg: str | None) -> Path:
    candidates: list[Path] = []
    if arg:
        candidates.append(Path(arg))
    env = os.environ.get("DG_EXTRACTED_CACHE")
    if env:
        candidates.append(Path(env))
    candidates.extend(
        [
            Path(r"C:\dgps4-cache\extracted\ue5"),
            REPO_ROOT.parent / "dgps4-cache" / "extracted" / "ue5",
        ]
    )
    for root in candidates:
        if (root / "loose" / "pak").is_dir() and (root / "legacy").is_dir():
            return root
    raise FileNotFoundError(
        "Extracted UE5 cache not found (need loose/pak and legacy directories). "
        "Pass --extracted <cache>/extracted/ue5 or set DG_EXTRACTED_CACHE."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--cache",
        default=None,
        help="original cache root (default: env DG_ORIGINAL_CACHE or C:\\dgps4-cache\\original)",
    )
    parser.add_argument(
        "--extracted",
        default=None,
        help="extracted UE5 cache root containing loose/pak and legacy (default: env DG_EXTRACTED_CACHE or C:\\dgps4-cache\\extracted\\ue5)",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="output JSON path (default: analysis/input/input_map.json in the repo)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify the output JSON is byte-identical (LF-normalized) to a fresh build; do not write",
    )
    args = parser.parse_args(argv)

    try:
        steaminput_dir = find_steaminput_dir(args.cache)
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    try:
        extracted_root = find_extracted_root(args.extracted)
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    output = Path(args.output) if args.output else REPO_ROOT / DEFAULT_JSON_REL
    if not output.is_absolute():
        output = Path.cwd() / output

    try:
        document = build_document(steaminput_dir, extracted_root)
    except (ValueError, FileNotFoundError, KeyError, json.JSONDecodeError, vdf_extract.VdfError) as exc:
        print(f"ERROR: failed to build input map: {exc}", file=sys.stderr)
        return 1
    rendered = render_json_bytes(document)
    digest = hashlib.sha256(rendered).hexdigest()

    if args.check:
        if not output.is_file():
            print(f"ERROR: {output} does not exist; run tools/input/extract_input_map.py", file=sys.stderr)
            return 1
        existing = output.read_bytes().replace(b"\r\n", b"\n")
        if existing != rendered:
            print(
                f"ERROR: {output} is out of date ({len(existing)} bytes vs generated {len(rendered)} bytes, "
                f"generated sha256 {digest}); rerun python tools/input/extract_input_map.py",
                file=sys.stderr,
            )
            return 1
        print(f"OK: {output} is up to date ({len(rendered)} bytes, sha256 {digest})")
        return 0

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(rendered)
    summary = document["summary"]
    print(
        "Wrote {path} ({size} bytes, sha256 {sha})".format(
            path=output, size=len(rendered), sha=digest
        )
    )
    print(
        "Counts: vdf_sets={sets} vdf_actions={actions} controllers={controllers} canonical_bindings={bindings} "
        "bridge={bridge} native_contexts={contexts} native_mappings={mappings} logical_actions={logical} "
        "cooked_assets={assets}".format(
            sets=summary["steam_input_action_sets"],
            actions=summary["steam_input_actions"],
            controllers=summary["steam_input_controllers"],
            bindings=summary["steam_canonical_bindings_per_controller"],
            bridge=summary["bridge_mapped_vdf_actions"],
            contexts=summary["native_input_mapping_contexts"],
            mappings=summary["native_mappings"],
            logical=summary["logical_actions"],
            assets=summary["cooked_input_assets"],
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())



