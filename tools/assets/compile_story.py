#!/usr/bin/env python3
"""compile_story.py - package r02's decoded EventScript corpus into a compact
runtime bundle loadable by dg::story::ScriptLibrary / ScriptVm.

Inputs (derived metadata only, no original game payloads):

  analysis/gameplay/event_scripts_decoded.json   dgps4.event_script_decoded/1
  analysis/gameplay/event_command_schema.json    dgps4.event_command_schema/1

Outputs (default paths relative to the repository root):

  analysis/gameplay/story_bundle.json    dgps4.story_bundle/1 (runtime bundle)
  analysis/gameplay/story_index.json     dgps4.story_index/1  (split index)
  analysis/gameplay/story_fragment.json  dg.asset-fragment/1  (manifest fragment)

`--split-dir DIR` additionally emits one runtime-loader-compatible entry per
script (`<script_id>.json`, root object with a single-element `assets` array)
plus `split_index.json`.

Schema and the 132 generic command classes are documented in
docs/gameplay/story_bundle.md.

Exit codes: 0 success / clean --check, 1 compile or validation failure,
2 CLI usage error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

TOOL_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOL_DIR.parents[1]

DEFAULT_DECODED = REPO_ROOT / "analysis" / "gameplay" / "event_scripts_decoded.json"
DEFAULT_SCHEMA = REPO_ROOT / "analysis" / "gameplay" / "event_command_schema.json"
DEFAULT_TEXT_DIR = REPO_ROOT / "analysis" / "gameplay" / "extracted" / "text"
DEFAULT_BUNDLE = REPO_ROOT / "analysis" / "gameplay" / "story_bundle.json"
DEFAULT_INDEX = REPO_ROOT / "analysis" / "gameplay" / "story_index.json"
DEFAULT_FRAGMENT = REPO_ROOT / "analysis" / "gameplay" / "story_fragment.json"

PRODUCER = "tools/assets/compile_story.py/1.0"
FRAGMENT_PRODUCER = "x06-story/1.0"

DECODED_SCHEMA = "dgps4.event_script_decoded/1"
COMMAND_SCHEMA = "dgps4.event_command_schema/1"
BUNDLE_SCHEMA = "dgps4.story_bundle/1"
INDEX_SCHEMA = "dgps4.story_index/1"
SPLIT_SCHEMA = "dgps4.story_script_entry/1"
SPLIT_INDEX_SCHEMA = "dgps4.story_split_index/1"
FRAGMENT_SCHEMA = "dg.asset-fragment/1"

ROOT_CLASS = "CBS_ScriptAsset"

# r02 VM (src/story/src/vm.cpp) silently handles these four control classes.
SILENT_COMMAND_CLASSES = frozenset(
    {
        "CBS_Command_Comment",
        "CBS_Command_Label",
        "CBS_Command_Case",
        "CBS_Command_Weight",
    }
)

# r02 VM typed event dispatch: 37 command classes -> OutputEvent.kind. The
# remaining command classes (132 observed) are dispatched by handle_generic()
# with OutputEvent.kind == "command". Must stay in sync with vm.cpp dispatch().
TYPED_EVENT_COMMAND_KINDS = {
    "CBS_Command_Wait": "wait",
    "CBS_Command_If": "if",
    "CBS_Command_Switch": "switch",
    "CBS_Command_Random": "random",
    "CBS_Command_RunScript": "run_script",
    "CBS_Command_Jump": "jump",
    "CBS_Command_Log": "log",
    "CBS_Command_CallFunction": "call_function",
    "BCS_ChobiCommand_Dialogue": "dialogue",
    "BCS_ChobiCommand_DialogueNoVoice": "dialogue",
    "BCS_ChobiCommand_AcceptDialogue": "dialogue",
    "BCS_ChobiCommand_ChoiceDialogue": "dialogue",
    "BCS_ChobiCommand_VoiceSyncDialogue": "dialogue",
    "BCS_ChobiCommand_WaitNext": "wait_next",
    "BCS_ChobiCommand_WaitConfirm": "wait_confirm",
    "BCS_ChobiCommand_WaitChoice": "wait_choice",
    "BCS_ChobiCommand_WaitChoiceWithHelp": "wait_choice",
    "BCS_ChobiCommand_WaitEvent": "wait_event",
    "BCS_ChobiCommand_WaitScriptTime": "wait_script_time",
    "BCS_ChobiCommand_WaitMovieTime": "wait_movie_time",
    "BCS_ChobiCommand_WaitPickKeyItems": "wait_pick_key_items",
    "BCS_ChobiCommand_WaitSelectGlass": "wait_select_glass",
    "BCS_ChobiCommand_WaitCameraFade": "wait_camera_fade",
    "BCS_ChobiCommand_WaitFullscreenMovie": "wait_fullscreen_movie",
    "BCS_ChobiCommand_PlaySE": "play_se",
    "BCS_ChobiCommand_StopSE": "stop_se",
    "BCS_ChobiCommand_PlayBGM": "play_bgm",
    "BCS_ChobiCommand_StopBGM": "stop_bgm",
    "BCS_ChobiCommand_SetBGMVolume": "set_bgm_volume",
    "BCS_ChobiCommand_PlayFamAnim": "play_fam_anim",
    "BCS_ChobiCommand_PlaySearchFamAnim": "play_fam_anim",
    "BCS_ChobiCommand_PlayFamAnimNoVoice": "play_fam_anim",
    "BCS_ChobiCommand_PlayFamAnimKeepCamera": "play_fam_anim",
    "BCS_ChobiCommand_FadeIn": "fade_in",
    "BCS_ChobiCommand_FadeOut": "fade_out",
    "BCS_ChobiCommand_StartMainGame": "start_main_game",
    "BCS_ChobiCommand_StartSearchMode": "start_search_mode",
}

SPECIALIZED_COMMAND_CLASSES = frozenset(SILENT_COMMAND_CLASSES) | frozenset(
    TYPED_EVENT_COMMAND_KINDS
)

# Reference-array properties observed in the decoded corpus and the target node
# role each must point to. Property names are validated at compile time.
REFERENCE_PROPERTY_ROLES = {
    "Commands": "command",
    "ThenCommands": "command",
    "ElseCommands": "command",
    "SubCommands": "command",
    "Conditions": "condition",
    "Cases": "case",
    "Candidates": "weight",
}

# Exact corpus invariants verified against r02's decoded oracle. Any drift is a
# hard compile failure (missing script, malformed node, truncated payload...).
EXPECTED_COUNTS = {
    "scripts": 126,
    "nodes": 6547,
    "roots": 126,
    "commands": 6054,
    "conditions": 367,
    "entry_nodes": 3057,
    "properties": 6541,
    "command_classes": 173,
    "specialized_command_classes": 41,
    "silent_command_classes": 4,
    "typed_event_command_classes": 37,
    "generic_command_classes": 132,
    "generic_command_exports": 741,
    "condition_classes": 41,
    "reference_count": 6421,
    "run_script_targets": 153,
    "run_script_targets_resolved": 152,
    "missing_run_script_targets": 1,
    "jump_targets": 65,
    "jump_targets_resolved": 65,
    "localization_refs": 1108,
    "localization_keys": 774,
    "localization_tables": 9,
    "localization_base_refs": 1,
}

SCRIPT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_]*$")


class CompileError(Exception):
    """Raised for any input, schema, invariant or artifact error."""


def fail(message: str) -> None:
    raise CompileError(message)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def compact_dumps(value: Any) -> str:
    """Deterministic compact JSON preserving the constructed key order."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def canonical_json(value: Any) -> str:
    """Key-sorted compact JSON used for per-script content hashes."""
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )


def canonical_sha256(value: Any) -> str:
    return sha256_text(canonical_json(value))


def encode_document(value: Any) -> bytes:
    return (compact_dumps(value) + "\n").encode("utf-8")


def normalize_script_path(path: str) -> str:
    """Mirror of dg::story::normalize_script_path (r02 script.cpp)."""
    trimmed = path.strip()
    slash = trimmed.rfind("/")
    dot = trimmed.rfind(".")
    if dot != -1 and (slash == -1 or dot > slash) and dot + 1 < len(trimmed):
        suffix = trimmed[dot + 1 :]
        basename = trimmed[:dot] if slash == -1 else trimmed[slash + 1 : dot]
        if basename == suffix:
            return trimmed[:dot]
    return trimmed


def script_basename(path: str) -> str:
    normalized = normalize_script_path(path)
    slash = normalized.rfind("/")
    return normalized if slash == -1 else normalized[slash + 1 :]


def instanced_path_summary(value: Any) -> str:
    """Mirror of dg::story::extract_summary for Path/Tag/Name values."""
    if isinstance(value, str):
        return value.strip()
    if not isinstance(value, dict):
        return ""
    instanced = value.get("instanced_struct")
    if isinstance(instanced, dict):
        props = instanced.get("properties")
        if isinstance(props, dict):
            for key in ("Path", "Tag", "TagName", "Name"):
                candidate = props.get(key)
                if isinstance(candidate, str) and candidate.strip():
                    return candidate.strip()
    for key in ("Path", "TagName", "Tag", "Name"):
        candidate = value.get(key)
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    return ""


def is_ftext(value: Any) -> bool:
    return (
        isinstance(value, dict)
        and value.get("history_type") in ("StringTableEntry", "Base")
        and isinstance(value.get("key"), str)
    )


def iter_references(value: Any, path: tuple[str, ...] = ()) -> Iterable[tuple[tuple[str, ...], dict[str, Any]]]:
    """Yield every {package_index, name} export reference in a decoded value."""
    if isinstance(value, dict):
        keys = set(value.keys())
        if keys == {"package_index", "name"}:
            package_index = value.get("package_index")
            name = value.get("name")
            if (
                isinstance(package_index, int)
                and not isinstance(package_index, bool)
                and isinstance(name, str)
            ):
                yield path, value
                return
            fail(f"malformed export reference at {'.'.join(path) or '<root>'}: {value!r}")
        if "package_index" in keys or "name" in keys:
            # Objects such as Choice entries or struct values never carry both
            # reference fields; flag partial reference shapes loudly.
            if "package_index" in keys:
                fail(
                    f"malformed export reference at {'.'.join(path) or '<root>'}: "
                    f"expected exactly package_index+name, got {sorted(keys)}"
                )
        for key in sorted(keys):
            yield from iter_references(value[key], path + (str(key),))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from iter_references(item, path + (f"[{index}]",))


def iter_text_refs(
    value: Any, path: str
) -> Iterable[tuple[str, dict[str, Any]]]:
    """Yield (property path, FText value) including nested choice texts."""
    if is_ftext(value):
        yield path, value
        return
    if isinstance(value, list):
        for index, item in enumerate(value):
            yield from iter_text_refs(item, f"{path}[{index}]")
    elif isinstance(value, dict):
        for key in sorted(value.keys()):
            yield from iter_text_refs(value[key], f"{path}.{key}")


def classify_export_class(class_name: str, schema_classes: dict[str, Any]) -> tuple[str, str, str | None]:
    """Return (role, dispatch, event_kind) for an export class name."""
    if class_name == ROOT_CLASS:
        return "root", "root", None
    if class_name not in schema_classes:
        fail(f"export class not present in event_command_schema.json: {class_name}")
    if "Condition" in class_name:
        return "condition", "condition", None
    if class_name in SILENT_COMMAND_CLASSES:
        return "command", "silent", None
    if class_name in TYPED_EVENT_COMMAND_KINDS:
        return "command", "typed", TYPED_EVENT_COMMAND_KINDS[class_name]
    if "Command" in class_name:
        return "command", "generic", "command"
    fail(f"unclassifiable export class: {class_name}")
    raise AssertionError("unreachable")


def schema_class_properties(schema_class: dict[str, Any]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for prop in schema_class.get("properties", []):
        if not isinstance(prop, dict) or not isinstance(prop.get("name"), str):
            fail(f"malformed schema class property in {schema_class.get('name')!r}")
        prop_type = prop.get("type")
        if not isinstance(prop_type, dict) or not isinstance(prop_type.get("kind"), str):
            fail(f"malformed schema property type for {schema_class.get('name')}.{prop.get('name')}")
        result[prop["name"]] = prop_type
    return result


def validate_decoded_header(decoded: dict[str, Any]) -> None:
    if decoded.get("schema") != DECODED_SCHEMA:
        fail(f"decoded JSON schema must be {DECODED_SCHEMA!r}, got {decoded.get('schema')!r}")
    if decoded.get("schema_ref") != COMMAND_SCHEMA:
        fail(f"decoded schema_ref must be {COMMAND_SCHEMA!r}, got {decoded.get('schema_ref')!r}")
    errors = decoded.get("errors")
    if not isinstance(errors, list) or errors:
        fail(f"decoded JSON reports errors: {errors!r}")
    verification = decoded.get("verification")
    if not isinstance(verification, dict) or verification.get("mismatch_count") != 0:
        fail(f"decoded JSON oracle verification is not clean: {verification!r}")
    counts = decoded.get("counts")
    if not isinstance(counts, dict):
        fail("decoded JSON is missing counts object")
    if counts.get("assets") != EXPECTED_COUNTS["scripts"]:
        fail(
            f"decoded asset count {counts.get('assets')} != expected {EXPECTED_COUNTS['scripts']}"
        )
    if counts.get("exports_total") != EXPECTED_COUNTS["nodes"]:
        fail(f"decoded exports_total {counts.get('exports_total')} != expected {EXPECTED_COUNTS['nodes']}")
    if counts.get("exports_decoded") != EXPECTED_COUNTS["nodes"]:
        fail(
            f"decoded exports_decoded {counts.get('exports_decoded')} != expected {EXPECTED_COUNTS['nodes']}"
        )
    if counts.get("exports_failed") != 0 or counts.get("errors") != 0:
        fail(f"decoded JSON reports failed exports/errors: {counts!r}")
    if counts.get("properties_decoded") != EXPECTED_COUNTS["properties"]:
        fail(
            f"decoded properties_decoded {counts.get('properties_decoded')} != expected "
            f"{EXPECTED_COUNTS['properties']}"
        )
    if not isinstance(decoded.get("assets"), list):
        fail("decoded JSON is missing assets array")


def validate_schema(schema: dict[str, Any]) -> dict[str, dict[str, Any]]:
    if schema.get("schema") != COMMAND_SCHEMA:
        fail(f"schema must be {COMMAND_SCHEMA!r}, got {schema.get('schema')!r}")
    classes = schema.get("classes")
    if not isinstance(classes, dict):
        fail("schema is missing classes object")
    if len(classes) != 215:
        fail(f"schema class count {len(classes)} != expected 215")
    if len(schema.get("structs", {})) != 10 or len(schema.get("enums", {})) != 14:
        fail("schema struct/enum count drift (expected 10 structs, 14 enums)")
    if len(schema.get("asset_imports", {})) != EXPECTED_COUNTS["scripts"]:
        fail("schema asset_imports count drift")
    return classes


def build_class_catalog(
    schema_classes: dict[str, dict[str, Any]], assets: list[dict[str, Any]]
) -> tuple[dict[str, Any], list[str], list[str]]:
    command_class_exports: Counter[str] = Counter()
    command_class_scripts: dict[str, set[str]] = defaultdict(set)
    observed_props: dict[str, set[str]] = defaultdict(set)
    condition_classes: set[str] = set()

    for asset in assets:
        script_key = str(asset.get("asset_path", ""))
        for export in asset.get("exports", []):
            class_name = export.get("class_name")
            if not isinstance(class_name, str):
                fail(f"export in {script_key} is missing class_name")
            role, _, _ = classify_export_class(class_name, schema_classes)
            if role == "condition":
                condition_classes.add(class_name)
            elif role == "command":
                command_class_exports[class_name] += 1
                command_class_scripts[class_name].add(script_key)
                for prop in export.get("properties", []):
                    if isinstance(prop, dict) and isinstance(prop.get("name"), str):
                        observed_props[class_name].add(prop["name"])

    command_classes = sorted(command_class_exports)
    if len(command_classes) != EXPECTED_COUNTS["command_classes"]:
        fail(
            f"observed command classes {len(command_classes)} != expected "
            f"{EXPECTED_COUNTS['command_classes']}"
        )
    if len(condition_classes) != EXPECTED_COUNTS["condition_classes"]:
        fail(
            f"observed condition classes {len(condition_classes)} != expected "
            f"{EXPECTED_COUNTS['condition_classes']}"
        )

    catalog: dict[str, Any] = {}
    generic: list[str] = []
    typed: list[str] = []
    silent: list[str] = []
    for class_name in command_classes:
        schema_class = schema_classes[class_name]
        role, dispatch, event_kind = classify_export_class(class_name, schema_classes)
        assert role == "command"
        is_generic = dispatch == "generic"
        if is_generic:
            generic.append(class_name)
        elif dispatch == "silent":
            silent.append(class_name)
        else:
            typed.append(class_name)
        schema_props = schema_class_properties(schema_class)
        schema_properties = [
            {"name": prop["name"], "type": prop["type"]}
            for prop in schema_class.get("properties", [])
        ]
        catalog[class_name] = {
            "super_type": schema_class.get("super_type"),
            "dispatch": dispatch,
            "event_kind": event_kind,
            "generic": is_generic,
            "export_count": command_class_exports[class_name],
            "script_count": len(command_class_scripts[class_name]),
            "observed_properties": sorted(observed_props[class_name]),
            "schema_properties": schema_properties,
        }
        # Keep the schema_props binding validated even if unused later.
        _ = schema_props

    if len(specialized := sorted(typed + silent)) != EXPECTED_COUNTS["specialized_command_classes"]:
        fail(f"specialized command classes {len(specialized)} != 41")
    if len(typed) != EXPECTED_COUNTS["typed_event_command_classes"]:
        fail(f"typed event command classes {len(typed)} != 37")
    if len(silent) != EXPECTED_COUNTS["silent_command_classes"]:
        fail(f"silent command classes {len(silent)} != 4")
    if len(generic) != EXPECTED_COUNTS["generic_command_classes"]:
        fail(f"generic command classes {len(generic)} != 132")
    generic_exports = sum(command_class_exports[name] for name in generic)
    if generic_exports != EXPECTED_COUNTS["generic_command_exports"]:
        fail(f"generic command exports {generic_exports} != 741")

    declared = set(schema_classes) - {ROOT_CLASS}
    command_declared = {c for c in declared if "Command" in c}
    condition_declared = {c for c in declared if "Condition" in c}
    if set(command_classes) != command_declared:
        fail("observed command classes differ from schema command classes")
    if condition_classes != condition_declared:
        fail("observed condition classes differ from schema condition classes")

    return catalog, sorted(generic), sorted(condition_classes)


def build_script_entry(
    asset: dict[str, Any],
    schema_classes: dict[str, dict[str, Any]],
    path_to_script_id: dict[str, str],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Normalize one decoded asset; returns (script entry, per-script stats)."""
    if not isinstance(asset, dict):
        fail("decoded asset entry is not an object")
    asset_path = asset.get("asset_path")
    if not isinstance(asset_path, str) or not asset_path:
        fail("decoded asset is missing asset_path")
    if not asset_path.startswith("/Game/Bacchus/EventScript/"):
        fail(f"unexpected asset_path root: {asset_path}")
    canonical_path = normalize_script_path(asset_path)
    if canonical_path != asset_path:
        # Source paths are already canonical; normalize for future safety.
        canonical_path = normalize_script_path(asset_path)
    basename = script_basename(asset_path)
    script_id = basename.lower()
    if not SCRIPT_ID_RE.match(script_id):
        fail(f"script basename cannot form canonical script_id: {asset_path!r} -> {script_id!r}")

    exports_in = asset.get("exports")
    if not isinstance(exports_in, list) or not exports_in:
        fail(f"{asset_path}: missing exports array")
    execution_order = asset.get("execution_order_export_indices")
    if not isinstance(execution_order, list) or not all(
        isinstance(index, int) and not isinstance(index, bool) for index in execution_order
    ):
        fail(f"{asset_path}: malformed execution_order_export_indices")
    if len(set(execution_order)) != len(execution_order):
        fail(f"{asset_path}: duplicate execution_order entries")
    root_index = asset.get("root_export_index")
    if not isinstance(root_index, int) or isinstance(root_index, bool):
        fail(f"{asset_path}: missing integer root_export_index")

    by_index: dict[int, dict[str, Any]] = {}
    for position, export in enumerate(exports_in):
        if not isinstance(export, dict):
            fail(f"{asset_path}: export[{position}] is not an object")
        export_index = export.get("export_index")
        if not isinstance(export_index, int) or isinstance(export_index, bool):
            fail(f"{asset_path}: export[{position}] missing integer export_index")
        if export_index in by_index:
            fail(f"{asset_path}: duplicate export_index {export_index}")
        by_index[export_index] = export
    if set(by_index) != set(range(len(exports_in))):
        fail(f"{asset_path}: export indices are not contiguous 0..{len(exports_in) - 1}")
    if root_index not in by_index:
        fail(f"{asset_path}: root_export_index {root_index} not present")
    if root_index != len(exports_in) - 1:
        fail(f"{asset_path}: root export is not the final export (got {root_index})")
    for index in execution_order:
        if index not in by_index:
            fail(f"{asset_path}: execution order references missing export {index}")
        if by_index[index].get("class_name") == ROOT_CLASS:
            fail(f"{asset_path}: root export appears in execution order")

    root_export = by_index[root_index]
    if root_export.get("class_name") != ROOT_CLASS:
        fail(f"{asset_path}: root export class is not {ROOT_CLASS}")
    root_props = {p.get("name"): p.get("value") for p in root_export.get("properties", []) if isinstance(p, dict)}
    root_commands = root_props.get("Commands")
    if not isinstance(root_commands, list):
        fail(f"{asset_path}: root export is missing Commands reference array")
    root_command_indices = [
        item.get("package_index", 0) - 1 if isinstance(item, dict) else None
        for item in root_commands
    ]
    if root_command_indices != execution_order:
        fail(f"{asset_path}: root Commands does not match execution order")

    source_order_names = asset.get("execution_order_names")
    computed_order_names = [
        by_index[index].get("name") for index in execution_order
    ]
    if source_order_names is not None and source_order_names != computed_order_names:
        fail(f"{asset_path}: execution_order_names drift")

    normalized_exports: list[dict[str, Any]] = []
    localization_refs: list[dict[str, Any]] = []
    role_counts = Counter()
    property_count = 0
    reference_count = 0

    for export in exports_in:
        export_index = export["export_index"]
        name = export.get("name")
        class_name = export.get("class_name")
        if not isinstance(name, str) or not name:
            fail(f"{asset_path}: export {export_index} missing name")
        if not isinstance(class_name, str) or not class_name:
            fail(f"{asset_path}: export {export_index} missing class_name")
        role, dispatch, event_kind = classify_export_class(class_name, schema_classes)
        if role == "root" and export_index != root_index:
            fail(f"{asset_path}: non-root export has {ROOT_CLASS}")
        role_counts[role] += 1
        outer_index = export.get("outer_export_index")
        if outer_index is not None:
            if not isinstance(outer_index, int) or isinstance(outer_index, bool):
                fail(f"{asset_path}: export {export_index} outer_export_index invalid")
            if outer_index not in by_index or outer_index == export_index:
                fail(f"{asset_path}: export {export_index} outer_export_index {outer_index} invalid")
        top_level_order = export.get("top_level_order")
        if top_level_order is not None:
            if (
                not isinstance(top_level_order, int)
                or isinstance(top_level_order, bool)
                or not (0 <= top_level_order < len(execution_order))
                or execution_order[top_level_order] != export_index
            ):
                fail(f"{asset_path}: export {export_index} top_level_order inconsistent")

        properties_in = export.get("properties")
        if not isinstance(properties_in, list):
            fail(f"{asset_path}: export {export_index} missing properties array")
        schema_props = schema_class_properties(schema_classes[class_name])
        seen_property_names: set[str] = set()
        properties_out: list[dict[str, Any]] = []
        references: dict[str, list[str]] = {}
        script_target: dict[str, Any] | None = None

        for prop in properties_in:
            if not isinstance(prop, dict):
                fail(f"{asset_path}: export {export_index} property is not an object")
            prop_name = prop.get("name")
            prop_type = prop.get("type")
            if not isinstance(prop_name, str) or not prop_name:
                fail(f"{asset_path}: export {export_index} property missing name")
            if prop_name in seen_property_names:
                fail(f"{asset_path}: export {export_index} duplicate property {prop_name}")
            seen_property_names.add(prop_name)
            if "value" not in prop:
                fail(f"{asset_path}: export {export_index}.{prop_name} missing value")
            if not isinstance(prop_type, str):
                fail(f"{asset_path}: export {export_index}.{prop_name} missing type")
            schema_type = schema_props.get(prop_name)
            if schema_type is None:
                fail(
                    f"{asset_path}: export {export_index} ({class_name}) property "
                    f"{prop_name!r} absent from command schema"
                )
            if schema_type.get("kind") != prop_type:
                fail(
                    f"{asset_path}: export {export_index}.{prop_name} type {prop_type} "
                    f"!= schema {schema_type.get('kind')}"
                )
            property_count += 1
            prop_value = prop["value"]

            if prop_name in REFERENCE_PROPERTY_ROLES:
                if not isinstance(prop_value, list):
                    fail(f"{asset_path}: export {export_index}.{prop_name} must be an array")
                targets: list[str] = []
                for item in prop_value:
                    if not isinstance(item, dict) or set(item.keys()) != {"package_index", "name"}:
                        fail(f"{asset_path}: export {export_index}.{prop_name} has malformed reference")
                    package_index = item.get("package_index")
                    if not isinstance(package_index, int) or isinstance(package_index, bool) or package_index <= 0:
                        fail(f"{asset_path}: export {export_index}.{prop_name} bad package_index")
                    target_index = package_index - 1
                    target_export = by_index.get(target_index)
                    if target_export is None:
                        fail(
                            f"{asset_path}: export {export_index}.{prop_name} references missing "
                            f"export {target_index}"
                        )
                    if target_export.get("name") != item.get("name"):
                        fail(
                            f"{asset_path}: export {export_index}.{prop_name} reference name "
                            f"{item.get('name')!r} != export {target_index} name "
                            f"{target_export.get('name')!r}"
                        )
                    target_class = target_export.get("class_name", "")
                    target_role, _, _ = classify_export_class(target_class, schema_classes)
                    expected_role = REFERENCE_PROPERTY_ROLES[prop_name]
                    if expected_role == "command" and target_role != "command":
                        fail(f"{asset_path}: export {export_index}.{prop_name} targets non-command {target_class}")
                    if expected_role == "condition" and target_role != "condition":
                        fail(f"{asset_path}: export {export_index}.{prop_name} targets non-condition {target_class}")
                    if expected_role == "case" and target_class != "CBS_Command_Case":
                        fail(f"{asset_path}: export {export_index}.{prop_name} targets non-Case {target_class}")
                    if expected_role == "weight" and target_class != "CBS_Command_Weight":
                        fail(f"{asset_path}: export {export_index}.{prop_name} targets non-Weight {target_class}")
                    targets.append(f"{script_id}#{target_index}")
                    reference_count += 1
                if targets:
                    references[prop_name] = targets

            # Any other nested reference shape is scanned and counted too.
            nested_refs = list(iter_references(prop_value))
            if prop_name not in REFERENCE_PROPERTY_ROLES:
                for ref_path, ref in nested_refs:
                    target_index = ref["package_index"] - 1
                    target_export = by_index.get(target_index)
                    if target_export is None or target_export.get("name") != ref["name"]:
                        fail(
                            f"{asset_path}: export {export_index}.{prop_name} nested reference "
                            f"{'.'.join(ref_path)} is invalid"
                        )
                    reference_count += 1
            elif len(nested_refs) != len(prop_value if isinstance(prop_value, list) else []):
                fail(f"{asset_path}: export {export_index}.{prop_name} contains unexpected nested references")

            for text_path, text_value in iter_text_refs(prop_value, prop_name):
                table_id = text_value.get("table_id")
                if table_id is not None and not isinstance(table_id, str):
                    fail(f"{asset_path}: export {export_index}.{text_path} malformed table_id")
                key = text_value.get("key")
                if not isinstance(key, str) or not key:
                    fail(f"{asset_path}: export {export_index}.{text_path} missing FText key")
                history_type = text_value.get("history_type")
                if history_type not in ("StringTableEntry", "Base"):
                    fail(f"{asset_path}: export {export_index}.{text_path} unsupported history_type")
                if history_type == "StringTableEntry" and not table_id:
                    fail(f"{asset_path}: export {export_index}.{text_path} StringTableEntry missing table_id")
                source_string = text_value.get("source_string", "")
                if not isinstance(source_string, str):
                    fail(f"{asset_path}: export {export_index}.{text_path} malformed source_string")
                localization_refs.append(
                    {
                        "export_index": export_index,
                        "node_id": f"{script_id}#{export_index}",
                        "property": text_path,
                        "history_type": history_type,
                        "table_id": table_id,
                        "key": key,
                        "source_string": source_string,
                    }
                )

            properties_out.append(
                {"name": prop_name, "type": prop_type, "value": prop_value}
            )

        if class_name == "CBS_Command_RunScript":
            raw_target = instanced_path_summary(export_property_value(properties_out, "Script"))
            if not raw_target:
                fail(f"{asset_path}: RunScript export {export_index} has no Script path")
            normalized_target = normalize_script_path(raw_target)
            target_script_id = path_to_script_id.get(normalized_target)
            script_target = {
                "raw": raw_target,
                "normalized": normalized_target,
                "target_script_id": target_script_id,
                "resolved": target_script_id is not None,
            }

        node: dict[str, Any] = {
            "export_index": export_index,
            "node_id": f"{script_id}#{export_index}",
            "name": name,
            "class_name": class_name,
            "role": role,
            "dispatch": dispatch,
        }
        if event_kind is not None:
            node["event_kind"] = event_kind
        node["outer_export_index"] = outer_index
        node["top_level_order"] = top_level_order
        node["is_root"] = bool(export.get("is_root", export_index == root_index))
        node["properties"] = properties_out
        if references:
            node["references"] = references
        if script_target is not None:
            node["script_target"] = script_target
        normalized_exports.append(node)

    entry_nodes = [f"{script_id}#{index}" for index in execution_order]
    script_counts = {
        "nodes": len(normalized_exports),
        "roots": role_counts["root"],
        "commands": role_counts["command"],
        "conditions": role_counts["condition"],
        "entry_nodes": len(entry_nodes),
        "properties": property_count,
        "references": reference_count,
        "localization_refs": len(localization_refs),
    }
    if script_counts["roots"] != 1:
        fail(f"{asset_path}: expected exactly one root export, got {script_counts['roots']}")

    category = asset.get("event_script_category")
    relative_path = asset.get("event_script_relative_path")
    if not isinstance(category, str):
        category = asset_path.split("/")[-2] if "/" in asset_path else ""
    if not isinstance(relative_path, str):
        relative_path = asset_path[len("/Game/Bacchus/EventScript/") :]

    # Keep the r02 loader-visible spellings (`event_script_category`,
    # `event_script_relative_path`) alongside the normalized aliases.
    entry: dict[str, Any] = {
        "script_id": script_id,
        "asset_path": asset_path,
        "canonical_path": canonical_path,
        "basename": basename,
        "relative_path": relative_path,
        "category": category,
        "event_script_category": category,
        "event_script_relative_path": relative_path,
        "root_export_index": root_index,
        "root_node": f"{script_id}#{root_index}",
        "execution_order_export_indices": execution_order,
        "entry_nodes": entry_nodes,
        "counts": script_counts,
        "exports": normalized_exports,
        "localization_refs": localization_refs,
    }
    entry["sha256"] = canonical_sha256(entry)
    return entry, {"reference_count": reference_count}


def export_property_value(properties: list[dict[str, Any]], name: str) -> Any:
    for prop in properties:
        if prop.get("name") == name:
            return prop.get("value")
    return None


def build_bundle_and_index(decoded: dict[str, Any], schema: dict[str, Any], *, decoded_sha256: str, schema_sha256: str) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Compile parsed decoded JSON + schema into (bundle, index, split entries)."""
    validate_decoded_header(decoded)
    schema_classes = validate_schema(schema)
    assets = decoded["assets"]
    if len(assets) != EXPECTED_COUNTS["scripts"]:
        fail(f"decoded assets {len(assets)} != expected {EXPECTED_COUNTS['scripts']}")

    # All scripts first: RunScript targets may reference any script in the
    # corpus, and canonical ids must be unique globally.
    path_to_script_id: dict[str, str] = {}
    seen_ids: set[str] = set()
    for asset in assets:
        if not isinstance(asset, dict) or not isinstance(asset.get("asset_path"), str):
            fail("decoded asset missing asset_path")
        raw_path = asset["asset_path"]
        normalized = normalize_script_path(raw_path)
        script_id = script_basename(raw_path).lower()
        if not SCRIPT_ID_RE.match(script_id):
            fail(f"invalid canonical script id {script_id!r} from {raw_path!r}")
        if script_id in seen_ids:
            fail(f"duplicate canonical script id {script_id!r}")
        if normalized in path_to_script_id:
            fail(f"duplicate normalized asset path {normalized!r}")
        seen_ids.add(script_id)
        path_to_script_id[normalized] = script_id
        if raw_path != normalized:
            fail(f"asset_path is not normalized: {raw_path!r} -> {normalized!r}")

    catalog, generic_classes, condition_classes = build_class_catalog(schema_classes, assets)
    if len(catalog) != EXPECTED_COUNTS["command_classes"]:
        fail("command class catalog size drift")

    entries: list[dict[str, Any]] = []
    mixed_reference_count = 0
    for asset in assets:
        entry, stats = build_script_entry(asset, schema_classes, path_to_script_id)
        entries.append(entry)
        mixed_reference_count += stats["reference_count"]
    entries.sort(key=lambda entry: entry["script_id"])
    if len({entry["script_id"] for entry in entries}) != len(entries):
        fail("script_id collision after normalizing corpus")

    # Global totals + invariants.
    totals = {
        "scripts": len(entries),
        "nodes": sum(entry["counts"]["nodes"] for entry in entries),
        "roots": sum(entry["counts"]["roots"] for entry in entries),
        "commands": sum(entry["counts"]["commands"] for entry in entries),
        "conditions": sum(entry["counts"]["conditions"] for entry in entries),
        "entry_nodes": sum(entry["counts"]["entry_nodes"] for entry in entries),
        "properties": sum(entry["counts"]["properties"] for entry in entries),
        "command_classes": len(catalog),
        "specialized_command_classes": len(SPECIALIZED_COMMAND_CLASSES & set(catalog)),
        "silent_command_classes": len(SILENT_COMMAND_CLASSES & set(catalog)),
        "typed_event_command_classes": len(set(TYPED_EVENT_COMMAND_KINDS.keys()) & set(catalog)),
        "generic_command_classes": len(generic_classes),
        "generic_command_exports": sum(catalog[name]["export_count"] for name in generic_classes),
        "condition_classes": len(condition_classes),
        "reference_count": mixed_reference_count,
        "run_script_targets": 0,
        "run_script_targets_resolved": 0,
        "missing_run_script_targets": 0,
        "jump_targets": 0,
        "jump_targets_resolved": 0,
        "localization_refs": sum(len(entry["localization_refs"]) for entry in entries),
        "localization_keys": 0,
        "localization_tables": 0,
        "localization_base_refs": 0,
    }

    entry_by_id = {entry["script_id"]: entry for entry in entries}
    missing_targets: list[tuple[str, int, str, str | None]] = []
    unresolved_jumps: list[tuple[str, int]] = []
    for entry in entries:
        script_id = entry["script_id"]
        order = entry["execution_order_export_indices"]
        labels = {
            node["name"]: position
            for position, node in enumerate(entry["exports"])
            if node["class_name"] == "CBS_Command_Label"
        }
        # Label lookup must be by execution-order position, not export index.
        label_positions: dict[str, int] = {}
        for position, export_index in enumerate(order):
            node = next((n for n in entry["exports"] if n["export_index"] == export_index), None)
            if node is not None and node["class_name"] == "CBS_Command_Label":
                # Name property is the label text.
                label_name = export_property_value(node["properties"], "Name")
                if isinstance(label_name, str):
                    label_positions[label_name] = position
        _ = labels
        for node in entry["exports"]:
            if node["class_name"] == "CBS_Command_RunScript":
                target = node.get("script_target")
                totals["run_script_targets"] += 1
                if target is None:
                    fail(f"{script_id}: RunScript node {node['export_index']} missing script_target")
                if target["resolved"]:
                    totals["run_script_targets_resolved"] += 1
                    if target["target_script_id"] not in entry_by_id:
                        fail(f"{script_id}: RunScript resolved target id not in library")
                else:
                    totals["missing_run_script_targets"] += 1
                    missing_targets.append(
                        (script_id, node["export_index"], target["normalized"], target["raw"])
                    )
            if node["class_name"] == "CBS_Command_Jump":
                totals["jump_targets"] += 1
                target_path = export_property_value(node["properties"], "TargetPath")
                label = export_property_value(node["properties"], "Label")
                resolved = False
                if isinstance(target_path, list) and target_path:
                    last = target_path[-1]
                    if isinstance(last, dict) and isinstance(last.get("Index"), int):
                        index = last["Index"]
                        if 0 <= index < len(order):
                            resolved = True
                if not resolved and isinstance(label, str) and label in label_positions:
                    resolved = True
                if resolved:
                    totals["jump_targets_resolved"] += 1
                else:
                    unresolved_jumps.append((script_id, node["export_index"]))

    if totals["missing_run_script_targets"] != EXPECTED_COUNTS["missing_run_script_targets"]:
        fail(
            f"missing RunScript targets {totals['missing_run_script_targets']} != expected "
            f"{EXPECTED_COUNTS['missing_run_script_targets']}; targets={missing_targets!r}"
        )
    # The single known missing target is documented by r02 and must stay exact.
    expected_missing = (
        "cs_serach_confirmfinishsearch",
        44,
        "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00",
    )
    actual_missing = (missing_targets[0][0], missing_targets[0][1], missing_targets[0][2])
    if actual_missing != expected_missing:
        fail(f"unexpected missing RunScript target: {missing_targets!r}")
    if unresolved_jumps:
        fail(f"unresolved Jump targets: {unresolved_jumps!r}")
    if len(missing_targets) != 1:
        fail("internal: missing target list size mismatch")

    # Localization key index: key -> table_id, ref count, script ids.
    key_tables: dict[str, str | None] = {}
    key_refcounts: Counter[str] = Counter()
    key_scripts: dict[str, set[str]] = defaultdict(set)
    table_refcounts: Counter[str] = Counter()
    table_keys: dict[str, set[str]] = defaultdict(set)
    base_refs = 0
    for entry in entries:
        for ref in entry["localization_refs"]:
            key = ref["key"]
            table_id = ref["table_id"]
            if table_id is None:
                base_refs += 1
            if ref["history_type"] == "StringTableEntry" and table_id is not None:
                table_refcounts[table_id] += 1
                table_keys[table_id].add(key)
            if key in key_tables and key_tables[key] != table_id:
                fail(f"localization key {key!r} appears in multiple tables")
            key_tables[key] = table_id
            key_refcounts[key] += 1
            key_scripts[key].add(entry["script_id"])
    totals["localization_keys"] = len(key_tables)
    totals["localization_tables"] = len(table_refcounts)
    totals["localization_base_refs"] = base_refs

    # Exact invariant check against r02 oracle counts.
    for name, expected in EXPECTED_COUNTS.items():
        actual = totals.get(name)
        if actual != expected:
            fail(f"oracle count mismatch for {name}: got {actual}, expected {expected}")
    if set(totals) != set(EXPECTED_COUNTS):
        fail("internal counts key drift")

    source = {
        "decoded_schema": decoded.get("schema"),
        "decoded_sha256": decoded_sha256,
        "decoder": decoded.get("decoder"),
        "command_schema": schema.get("schema"),
        "command_schema_sha256": schema_sha256,
        "source_inventory_sha256": decoded.get("source_inventory_sha256"),
        "source_schema_sha256": decoded.get("source_schema_sha256"),
        "oracle_checked_exports": decoded.get("verification", {}).get("checked_exports"),
        "oracle_checked_properties": decoded.get("verification", {}).get("checked_properties"),
        "oracle_mismatch_count": decoded.get("verification", {}).get("mismatch_count"),
    }

    bundle: dict[str, Any] = {
        "schema": BUNDLE_SCHEMA,
        "producer": PRODUCER,
        "source": source,
        "counts": totals,
        "command_classes": catalog,
        "generic_command_classes": generic_classes,
        "condition_classes": condition_classes,
        "assets": entries,
    }
    bundle_bytes = encode_document(bundle)
    bundle_sha = sha256_bytes(bundle_bytes)

    script_summaries: list[dict[str, Any]] = []
    for entry in entries:
        script_summaries.append(
            {
                "script_id": entry["script_id"],
                "asset_path": entry["asset_path"],
                "canonical_path": entry["canonical_path"],
                "basename": entry["basename"],
                "relative_path": entry["relative_path"],
                "category": entry["category"],
                "root_export_index": entry["root_export_index"],
                "root_node": entry["root_node"],
                "entry_nodes": entry["entry_nodes"],
                "entry_export_indices": entry["execution_order_export_indices"],
                "counts": entry["counts"],
                "sha256": entry["sha256"],
                "bytes": len(compact_dumps(entry).encode("utf-8")),
            }
        )

    tables_index = {
        table_id: {
            "ref_count": table_refcounts[table_id],
            "key_count": len(table_keys[table_id]),
        }
        for table_id in sorted(table_refcounts)
    }
    keys_index = {
        key: {
            "table_id": key_tables[key],
            "ref_count": key_refcounts[key],
            "script_ids": sorted(key_scripts[key]),
        }
        for key in sorted(key_tables)
    }
    specialized = sorted(SPECIALIZED_COMMAND_CLASSES & set(catalog))
    index: dict[str, Any] = {
        "schema": INDEX_SCHEMA,
        "producer": PRODUCER,
        "bundle": {
            "path": "story_bundle.json",
            "schema": BUNDLE_SCHEMA,
            "sha256": bundle_sha,
            "bytes": len(bundle_bytes),
        },
        "source": source,
        "counts": totals,
        "scripts": script_summaries,
        "command_classes": {
            "total": len(catalog),
            "specialized": len(specialized),
            "typed_event": len(set(TYPED_EVENT_COMMAND_KINDS.keys()) & set(catalog)),
            "silent": len(SILENT_COMMAND_CLASSES & set(catalog)),
            "generic": len(generic_classes),
            "specialized_classes": specialized,
            "typed_event_classes": sorted(set(TYPED_EVENT_COMMAND_KINDS.keys()) & set(catalog)),
            "silent_classes": sorted(SILENT_COMMAND_CLASSES & set(catalog)),
            "generic_classes": generic_classes,
        },
        "condition_classes": condition_classes,
        "localization": {
            "ref_count": totals["localization_refs"],
            "unique_keys": totals["localization_keys"],
            "named_table_count": len(tables_index),
            "base_ref_count": base_refs,
            "tables": tables_index,
            "keys": keys_index,
        },
    }

    split_entries: dict[str, dict[str, Any]] = {}
    for entry in entries:
        split_entries[f"{entry['script_id']}.json"] = {
            "schema": SPLIT_SCHEMA,
            "producer": PRODUCER,
            "script_id": entry["script_id"],
            "script_sha256": entry["sha256"],
            "assets": [entry],
        }
    return bundle, index, split_entries


@dataclass
class CompiledStory:
    bundle: dict[str, Any]
    index: dict[str, Any]
    bundle_bytes: bytes
    index_bytes: bytes
    split_entries: dict[str, dict[str, Any]] = field(default_factory=dict)
    summary: dict[str, Any] = field(default_factory=dict)


def compile_from_text(decoded_text: str, schema_text: str) -> CompiledStory:
    try:
        decoded = json.loads(decoded_text)
    except json.JSONDecodeError as exc:
        fail(f"decoded JSON parse error: {exc}")
    try:
        schema = json.loads(schema_text)
    except json.JSONDecodeError as exc:
        fail(f"command schema JSON parse error: {exc}")
    if not isinstance(decoded, dict):
        fail("decoded JSON root must be an object")
    if not isinstance(schema, dict):
        fail("command schema JSON root must be an object")
    bundle, index, split_entries = build_bundle_and_index(
        decoded,
        schema,
        decoded_sha256=sha256_text(decoded_text),
        schema_sha256=sha256_text(schema_text),
    )
    bundle_bytes = encode_document(bundle)
    index["bundle"]["sha256"] = sha256_bytes(bundle_bytes)
    index["bundle"]["bytes"] = len(bundle_bytes)
    index_bytes = encode_document(index)
    # Per-script hashes were computed before bundle serialization; re-check the
    # canonical content hash of every entry is stable across the round trip.
    for entry in bundle["assets"]:
        check = dict(entry)
        claimed = check.pop("sha256")
        if canonical_sha256(check) != claimed:
            fail(f"internal per-script hash mismatch for {entry['script_id']}")
    split_entries_out: dict[str, dict[str, Any]] = {}
    for entry in bundle["assets"]:
        split_entries_out[f"{entry['script_id']}.json"] = {
            "schema": SPLIT_SCHEMA,
            "producer": PRODUCER,
            "script_id": entry["script_id"],
            "script_sha256": entry["sha256"],
            "assets": [entry],
        }
    summary = {
        "ok": True,
        "schema": BUNDLE_SCHEMA,
        "scripts": bundle["counts"]["scripts"],
        "nodes": bundle["counts"]["nodes"],
        "commands": bundle["counts"]["commands"],
        "conditions": bundle["counts"]["conditions"],
        "roots": bundle["counts"]["roots"],
        "entry_nodes": bundle["counts"]["entry_nodes"],
        "properties": bundle["counts"]["properties"],
        "command_classes": bundle["counts"]["command_classes"],
        "specialized_command_classes": bundle["counts"]["specialized_command_classes"],
        "typed_event_command_classes": bundle["counts"]["typed_event_command_classes"],
        "silent_command_classes": bundle["counts"]["silent_command_classes"],
        "generic_command_classes": bundle["counts"]["generic_command_classes"],
        "generic_command_exports": bundle["counts"]["generic_command_exports"],
        "reference_count": bundle["counts"]["reference_count"],
        "missing_run_script_targets": bundle["counts"]["missing_run_script_targets"],
        "localization_refs": bundle["counts"]["localization_refs"],
        "localization_keys": bundle["counts"]["localization_keys"],
        "bundle_bytes": len(bundle_bytes),
        "bundle_sha256": sha256_bytes(bundle_bytes),
        "index_bytes": len(index_bytes),
        "index_sha256": sha256_bytes(index_bytes),
    }
    return CompiledStory(
        bundle=bundle,
        index=index,
        bundle_bytes=bundle_bytes,
        index_bytes=index_bytes,
        split_entries=split_entries_out,
        summary=summary,
    )


def build_fragment_doc(fragment_path: Path, bundle_path: Path, index_path: Path) -> dict[str, Any]:
    fragment_dir = fragment_path.resolve().parent
    try:
        bundle_rel = Path(os.path.relpath(bundle_path.resolve(), fragment_dir)).as_posix()
        index_rel = Path(os.path.relpath(index_path.resolve(), fragment_dir)).as_posix()
    except ValueError as exc:  # different Windows drives
        fail(f"cannot express output paths relative to fragment: {exc}")
    return {
        "schema": FRAGMENT_SCHEMA,
        "producer": FRAGMENT_PRODUCER,
        "notes": (
            "Derived clean-room EventScript runtime bundle (126 scripts, 6547 nodes) "
            "compiled from r02 decoded JSON; no original game payloads."
        ),
        "entries": [
            {
                "path": "data/story/scripts",
                "type": "data",
                "format": "json",
                "source": bundle_rel,
                "residency": "preload",
                "priority": 20,
                "meta": {
                    "dataset": "story_scripts",
                    "encoding": "utf-8",
                    "schema": BUNDLE_SCHEMA,
                },
            },
            {
                "path": "data/story/index",
                "type": "data",
                "format": "json",
                "source": index_rel,
                "residency": "preload",
                "priority": 21,
                "meta": {
                    "dataset": "story_index",
                    "encoding": "utf-8",
                    "schema": INDEX_SCHEMA,
                },
            },
        ],
    }


def build_split_index_doc(compiled: CompiledStory, split_files: dict[str, bytes]) -> dict[str, Any]:
    records = []
    for filename in sorted(split_files):
        payload = split_files[filename]
        records.append(
            {
                "script_id": filename[: -len(".json")],
                "file": filename,
                "sha256": sha256_bytes(payload),
                "bytes": len(payload),
            }
        )
    return {
        "schema": SPLIT_INDEX_SCHEMA,
        "producer": PRODUCER,
        "bundle_sha256": compiled.summary["bundle_sha256"],
        "scripts": records,
    }


def check_localization_against_text_dir(compiled: CompiledStory, text_dir: Path) -> int:
    """Cross-check all FText key refs against e08 extracted text tables.

    Returns number of checked keys. If the extracted text directory is absent
    (for example in a minimal checkout), this optional check is skipped.
    """
    if not text_dir.is_dir():
        return 0
    table_keys: dict[str, set[str]] = {}
    for path in sorted(text_dir.glob("DA_LocalizeTextData_*.json")):
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            fail(f"cannot read localization table {path}: {exc}")
        table_id = path.stem
        entries = doc.get("entries")
        keys: set[str] = set()
        if isinstance(entries, list):
            for item in entries:
                if isinstance(item, dict):
                    key = item.get("key") or item.get("Key") or item.get("name")
                    if isinstance(key, str) and key:
                        keys.add(key)
        elif isinstance(entries, dict):
            keys.update(str(k) for k in entries)
        table_keys[table_id] = keys
    checked = 0
    for entry in compiled.bundle["assets"]:
        for ref in entry["localization_refs"]:
            table_id = ref["table_id"]
            if table_id is None:
                continue
            checked += 1
            if table_id not in table_keys:
                fail(f"localization table {table_id!r} not found in {text_dir}")
            if ref["key"] not in table_keys[table_id]:
                fail(
                    f"localization key {ref['key']!r} (table {table_id}) from "
                    f"{entry['script_id']} code {ref['export_index']} is missing in extracted text"
                )
    return checked


def write_artifacts(
    compiled: CompiledStory,
    *,
    bundle_path: Path,
    index_path: Path,
    fragment_path: Path,
    split_dir: Path | None = None,
) -> dict[str, Any]:
    fragment = build_fragment_doc(fragment_path, bundle_path, index_path)
    fragment_bytes = encode_document(fragment)
    files: dict[Path, bytes] = {
        bundle_path: compiled.bundle_bytes,
        index_path: compiled.index_bytes,
        fragment_path: fragment_bytes,
    }
    split_files: dict[str, bytes] = {}
    if split_dir is not None:
        for filename, entry in sorted(compiled.split_entries.items()):
            payload = encode_document(entry)
            split_files[filename] = payload
            files[split_dir / filename] = payload
        split_index = build_split_index_doc(compiled, split_files)
        files[split_dir / "split_index.json"] = encode_document(split_index)

    written: list[dict[str, Any]] = []
    for path, payload in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        written.append(
            {"path": str(path), "bytes": len(payload), "sha256": sha256_bytes(payload)}
        )
    summary = dict(compiled.summary)
    summary["fragment_bytes"] = len(fragment_bytes)
    summary["fragment_sha256"] = sha256_bytes(fragment_bytes)
    summary["written_files"] = len(written)
    summary["bundle"] = {"path": str(bundle_path), **written[0]}
    summary["index"] = {"path": str(index_path), **written[1]}
    summary["fragment"] = {"path": str(fragment_path), **written[2]}
    if split_dir is not None:
        summary["split_dir"] = str(split_dir)
        summary["split_files"] = len(compiled.split_entries)
    return summary


def check_artifacts(
    compiled: CompiledStory,
    *,
    bundle_path: Path,
    index_path: Path,
    fragment_path: Path,
    split_dir: Path | None = None,
) -> tuple[bool, list[str]]:
    fragment = build_fragment_doc(fragment_path, bundle_path, index_path)
    expected: dict[Path, bytes] = {
        bundle_path: compiled.bundle_bytes,
        index_path: compiled.index_bytes,
        fragment_path: encode_document(fragment),
    }
    if split_dir is not None:
        split_files: dict[str, bytes] = {}
        for filename, entry in sorted(compiled.split_entries.items()):
            payload = encode_document(entry)
            split_files[filename] = payload
            expected[split_dir / filename] = payload
        expected[split_dir / "split_index.json"] = encode_document(
            build_split_index_doc(compiled, split_files)
        )
    mismatches: list[str] = []
    for path, payload in expected.items():
        if not path.is_file():
            mismatches.append(f"missing: {path}")
            continue
        actual = path.read_bytes()
        if actual != payload:
            mismatches.append(
                f"mismatch: {path} (expected {len(payload)} bytes {sha256_bytes(payload)}, "
                f"got {len(actual)} bytes {sha256_bytes(actual)})"
            )
    return (not mismatches), mismatches


def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="compile_story.py",
        description=(
            "Compile r02 decoded EventScript JSON into a runtime bundle, index and "
            "dg.asset-fragment/1 metadata."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ap.add_argument("--decoded", default=str(DEFAULT_DECODED), help="r02 decoded EventScript JSON")
    ap.add_argument("--schema", default=str(DEFAULT_SCHEMA), help="r02 command schema JSON")
    ap.add_argument("--text-dir", default=str(DEFAULT_TEXT_DIR), help="optional e08 localization text directory")
    ap.add_argument("--bundle", default=str(DEFAULT_BUNDLE), help="output runtime bundle JSON")
    ap.add_argument("--index", default=str(DEFAULT_INDEX), help="output story index JSON")
    ap.add_argument("--fragment", default=str(DEFAULT_FRAGMENT), help="output fragment JSON")
    ap.add_argument("--split-dir", default=None, help="optional directory for per-script runtime entries")
    ap.add_argument("--check", action="store_true", help="verify existing artifacts match regeneration without writing")
    ap.add_argument("--json", action="store_true", help="print machine-readable JSON summary")
    ap.add_argument("--quiet", action="store_true", help="suppress human-readable summary")
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_arg_parser()
    args = ap.parse_args(argv)
    try:
        decoded_path = Path(args.decoded)
        schema_path = Path(args.schema)
        if not decoded_path.is_file():
            fail(f"decoded input not found: {decoded_path}")
        if not schema_path.is_file():
            fail(f"schema input not found: {schema_path}")
        # Hash the exact committed file bytes (no newline translation) so the
        # artifact stays byte-identical on Windows and Linux checkouts, where
        # git may materialize CRLF or LF differently.
        decoded_text = decoded_path.read_bytes().decode("utf-8")
        schema_text = schema_path.read_bytes().decode("utf-8")
        compiled = compile_from_text(decoded_text, schema_text)
        checked_keys = check_localization_against_text_dir(compiled, Path(args.text_dir))
        compiled.summary["localization_text_keys_checked"] = checked_keys

        bundle_path = Path(args.bundle)
        index_path = Path(args.index)
        fragment_path = Path(args.fragment)
        split_dir = Path(args.split_dir) if args.split_dir else None
        if args.check:
            schema_sha256_worktree = sha256_text(schema_text)
            schema_eol_equivalent = False
            schema_eol_variant: str | None = None
            ok, mismatches = check_artifacts(
                compiled,
                bundle_path=bundle_path,
                index_path=index_path,
                fragment_path=fragment_path,
                split_dir=split_dir,
            )
            if not ok:
                # The committed story_bundle.json pins the SHA-256 of the raw
                # CRLF bytes of event_command_schema.json (553d6405...), which
                # is also what src/story/src/bundle.cpp (kCommandSchemaSha256)
                # enforces at runtime.  The repository stores that schema as an
                # LF-normalized blob (d53eb1ef..., see .gitattributes default
                # `text=auto eol=lf`), so a fresh checkout materializes LF bytes
                # and the raw compile hashes differ even though the parsed JSON
                # is identical.  Accept an alternate-EOL re-encoding of the
                # schema ONLY when the regenerated artifacts byte-match the
                # committed files; real metadata drift still fails below.
                if "\r\n" in schema_text:
                    alt_schema_text = schema_text.replace("\r\n", "\n")
                    variant = "crlf->lf"
                else:
                    alt_schema_text = schema_text.replace("\n", "\r\n")
                    variant = "lf->crlf"
                if alt_schema_text != schema_text:
                    alt_compiled = compile_from_text(decoded_text, alt_schema_text)
                    alt_compiled.summary["localization_text_keys_checked"] = checked_keys
                    alt_ok, alt_mismatches = check_artifacts(
                        alt_compiled,
                        bundle_path=bundle_path,
                        index_path=index_path,
                        fragment_path=fragment_path,
                        split_dir=split_dir,
                    )
                    if alt_ok:
                        ok = True
                        mismatches = []
                        compiled = alt_compiled
                        schema_eol_equivalent = True
                        schema_eol_variant = variant
                    else:
                        mismatches = mismatches + [
                            f"schema {variant} retry: {item}" for item in alt_mismatches
                        ]
            result = {
                "ok": ok,
                "checked": True,
                "scripts": compiled.summary["scripts"],
                "bundle_sha256": compiled.summary["bundle_sha256"],
                "index_sha256": compiled.summary["index_sha256"],
                "schema_sha256_worktree": schema_sha256_worktree,
                "schema_sha256_used": compiled.bundle["source"]["command_schema_sha256"],
                "schema_eol_equivalent": schema_eol_equivalent,
                "schema_eol_variant": schema_eol_variant,
                "mismatches": mismatches,
            }
            if args.json:
                print(compact_dumps(result))
            elif not args.quiet:
                if ok:
                    note = (
                        f" (schema EOL-equivalent via {schema_eol_variant}; "
                        "committed artifacts match byte-exact)"
                        if schema_eol_equivalent
                        else ""
                    )
                    print(
                        f"[compile_story] check OK: 126 scripts, bundle sha256="
                        f"{compiled.summary['bundle_sha256']}{note}"
                    )
                else:
                    for item in mismatches:
                        print(f"ERROR: {item}", file=sys.stderr)
            return 0 if ok else 1

        summary = write_artifacts(
            compiled,
            bundle_path=bundle_path,
            index_path=index_path,
            fragment_path=fragment_path,
            split_dir=split_dir,
        )
        if args.json:
            print(compact_dumps(summary))
        elif not args.quiet:
            print(
                "[compile_story] scripts={scripts} nodes={nodes} commands={commands} "
                "conditions={conditions} entry_nodes={entry_nodes} properties={properties} "
                "generic_classes={generic_command_classes} generic_exports={generic_command_exports} "
                "refs={reference_count} loc_refs={localization_refs} loc_keys={localization_keys}".format(
                    **summary
                )
            )
            print(
                f"[compile_story] bundle={summary['bundle_bytes']} bytes sha256="
                f"{summary['bundle_sha256']}"
            )
            print(
                f"[compile_story] index={summary['index_bytes']} bytes sha256="
                f"{summary['index_sha256']}"
            )
            print(
                f"[compile_story] fragment={summary['fragment_bytes']} bytes sha256="
                f"{summary['fragment_sha256']}"
            )
            if split_dir is not None:
                print(
                    f"[compile_story] split entries: {summary['split_files']} files under {split_dir}"
                )
        return 0
    except CompileError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"ERROR: I/O failure: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
