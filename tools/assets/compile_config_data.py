#!/usr/bin/env python3
"""Compile runtime config/data bundles for the PS4 port (task x11).

Inputs are clean-room sources committed in this repository:

  * analysis/input/input_map.json + ps4_mapping.json + src/input/mappings.hpp
  * data/audio/audio_cue_manifest.json
  * src/gameplay/boot_sequence.{h,cpp} + analysis/gameplay/boot_sequence.json
  * src/save/** + analysis/gameplay/save_schema.json
  * src/replay/** + CMakeLists.txt + docs/replay_format.md

Outputs (deterministic bytes, UTF-8 JSON, sorted keys, 2-space indent, LF):

  data/config/input_map.json
  data/config/audio_cues.json
  data/config/boot_config.json
  data/config/save_schema.json
  data/config/replay_version.json
  data/config/index.json                 (sha256/size index, not an asset entry)
  analysis/config/config_fragment.json   (dg.asset-fragment/1 with real payloads)
  schemas/config/*.schema.json           (canonical payload schemas, validated here)

The tool is stdlib-only: it embeds a small JSON-Schema (2020-12 subset)
validator because the `jsonschema` package is not available on fleet hosts.

Usage:
  python tools/assets/compile_config_data.py            # compile + write
  python tools/assets/compile_config_data.py --check    # verify committed bytes
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable

GENERATOR = "tools/assets/compile_config_data.py"
GENERATOR_VERSION = "1.0.0"
FRAGMENT_GENERATED_UTC = "2026-12-29T00:00:00Z"

# Task order is also the payload/index/fragment order.
DATASET_ORDER = [
    "input_map",
    "audio_cues",
    "boot_config",
    "save_schema",
    "replay_version",
]

DATASET_SPECS: dict[str, dict[str, Any]] = {
    "input_map": {
        "schema_id": "dg.config.input_map/1",
        "payload_file": "data/config/input_map.json",
        "schema_file": "schemas/config/input_map.schema.json",
        "asset_path": "data/config/input_map",
        "residency": "resident",
        "priority": 12,
        "note": "Runtime input bindings, DS4/OpenOrbis mapping, deadzones and modifiers",
    },
    "audio_cues": {
        "schema_id": "dg.config.audio_cues/1",
        "payload_file": "data/config/audio_cues.json",
        "schema_file": "schemas/config/audio_cues.schema.json",
        "asset_path": "data/config/audio_cues",
        "residency": "preload",
        "priority": 24,
        "note": "Audio cue manifest linked to canonical and predicted x02 asset IDs",
    },
    "boot_config": {
        "schema_id": "dg.config.boot_config/1",
        "payload_file": "data/config/boot_config.json",
        "schema_file": "schemas/config/boot_config.schema.json",
        "asset_path": "data/config/boot_config",
        "residency": "resident",
        "priority": 0,
        "note": "Boot flow config: maps, languages, logo variants, timings, switches, events",
    },
    "save_schema": {
        "schema_id": "dg.config.save_schema/1",
        "payload_file": "data/config/save_schema.json",
        "schema_file": "schemas/config/save_schema.schema.json",
        "asset_path": "data/config/save_schema",
        "residency": "resident",
        "priority": 8,
        "note": "DGRS envelope, save paths, settings/profile/challenge/system/achievements schemas and defaults",
    },
    "replay_version": {
        "schema_id": "dg.config.replay_version/1",
        "payload_file": "data/config/replay_version.json",
        "schema_file": "schemas/config/replay_version.schema.json",
        "asset_path": "data/config/replay_version",
        "residency": "ondemand",
        "priority": 96,
        "note": "Replay format/version constants, limits and canonical JSON/binary layout metadata",
    },
}

INDEX_FILE = "data/config/index.json"
FRAGMENT_FILE = "analysis/config/config_fragment.json"
FRAGMENT_SCHEMA = "dg.asset-fragment/1"
FRAGMENT_PRODUCER = "x11-config/1.0"


class CompileError(RuntimeError):
    """Raised when a source is inconsistent or a payload fails validation."""


class SchemaValidationError(CompileError):
    """Raised when generated or tampered data violates a canonical schema."""


# ---------------------------------------------------------------------------
# JSON helpers and stdlib JSON-Schema validator (2020-12 subset)
# ---------------------------------------------------------------------------

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_bytes(obj: Any) -> bytes:
    """Deterministic UTF-8 JSON: sorted keys, 2-space indent, LF + trailing LF."""
    text = json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2)
    return (text + "\n").encode("utf-8")


def _json_equal(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if type(a) is not type(b):
        return False
    if isinstance(a, list):
        return len(a) == len(b) and all(_json_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return set(a.keys()) == set(b.keys()) and all(_json_equal(a[k], b[k]) for k in a)
    return a == b


def _matches_type(value: Any, type_name: str) -> bool:
    if type_name == "object":
        return isinstance(value, dict)
    if type_name == "array":
        return isinstance(value, list)
    if type_name == "string":
        return isinstance(value, str)
    if type_name == "boolean":
        return isinstance(value, bool)
    if type_name == "null":
        return value is None
    if type_name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if type_name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return False


def _resolve_ref(ref: str, root: Any) -> Any:
    if not ref.startswith("#/"):
        raise SchemaValidationError(f"unsupported $ref '{ref}' (only local refs allowed)")
    target = root
    for raw_part in ref[2:].split("/"):
        part = raw_part.replace("~1", "/").replace("~0", "~")
        if isinstance(target, dict) and part in target:
            target = target[part]
        else:
            raise SchemaValidationError(f"unresolved $ref '{ref}'")
    return target


def validate_schema(
    instance: Any,
    schema: Any,
    root: Any = None,
    path: str = "$",
    errors: list[str] | None = None,
) -> list[str]:
    """Return a list of validation error strings (empty means valid).

    Supported keywords: $ref (local), type, const, enum, required, properties,
    additionalProperties (bool/schema), minProperties, maxProperties,
    propertyNames, items, minItems, maxItems, uniqueItems, minLength,
    maxLength, pattern, minimum, maximum, exclusiveMinimum, exclusiveMaximum,
    allOf, anyOf, oneOf, not. Annotation keywords (title, description,
    default, $id, $schema, $defs, examples, readOnly) are ignored.
    """
    if errors is None:
        errors = []
    if root is None:
        root = schema

    if schema is True or schema == {}:
        return errors
    if schema is False:
        return [f"{path}: schema is false"]

    if "$ref" in schema:
        validate_schema(instance, _resolve_ref(schema["$ref"], root), root, path, errors)

    if "type" in schema:
        expected = schema["type"]
        types = expected if isinstance(expected, list) else [expected]
        if not any(_matches_type(instance, t) for t in types):
            errors.append(
                f"{path}: expected type {expected}, got {type(instance).__name__}"
            )
            # Type mismatch makes deeper type-specific checks meaningless.
            return errors

    if "const" in schema and not _json_equal(instance, schema["const"]):
        errors.append(f"{path}: expected const {schema['const']!r}, got {instance!r}")

    if "enum" in schema:
        if not any(_json_equal(instance, option) for option in schema["enum"]):
            errors.append(f"{path}: value {instance!r} is not one of {schema['enum']!r}")

    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(f"{path}: missing required property '{key}'")
        if "minProperties" in schema and len(instance) < schema["minProperties"]:
            errors.append(
                f"{path}: has {len(instance)} properties, minimum is {schema['minProperties']}"
            )
        if "maxProperties" in schema and len(instance) > schema["maxProperties"]:
            errors.append(
                f"{path}: has {len(instance)} properties, maximum is {schema['maxProperties']}"
            )
        if "propertyNames" in schema:
            for key in instance:
                validate_schema(key, schema["propertyNames"], root, f"{path}.<key:{key}>", errors)
        props = schema.get("properties", {})
        addl = schema.get("additionalProperties", True)
        for key, value in instance.items():
            child = f"{path}.{key}"
            if key in props:
                validate_schema(value, props[key], root, child, errors)
            elif addl is False:
                errors.append(f"{child}: additional property '{key}' is not allowed")
            elif isinstance(addl, dict):
                validate_schema(value, addl, root, child, errors)

    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(
                f"{path}: has {len(instance)} items, minimum is {schema['minItems']}"
            )
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errors.append(
                f"{path}: has {len(instance)} items, maximum is {schema['maxItems']}"
            )
        if schema.get("uniqueItems"):
            seen: list[Any] = []
            for idx, item in enumerate(instance):
                if any(_json_equal(item, other) for other in seen):
                    errors.append(f"{path}[{idx}]: duplicate item (uniqueItems)")
                seen.append(item)
        if "items" in schema:
            for idx, item in enumerate(instance):
                validate_schema(item, schema["items"], root, f"{path}[{idx}]", errors)

    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(
                f"{path}: string length {len(instance)} < minLength {schema['minLength']}"
            )
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append(
                f"{path}: string length {len(instance)} > maxLength {schema['maxLength']}"
            )
        if "pattern" in schema and re.search(schema["pattern"], instance) is None:
            errors.append(f"{path}: string {instance!r} does not match pattern {schema['pattern']!r}")

    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: {instance} < minimum {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: {instance} > maximum {schema['maximum']}")
        if "exclusiveMinimum" in schema and instance <= schema["exclusiveMinimum"]:
            errors.append(f"{path}: {instance} <= exclusiveMinimum {schema['exclusiveMinimum']}")
        if "exclusiveMaximum" in schema and instance >= schema["exclusiveMaximum"]:
            errors.append(f"{path}: {instance} >= exclusiveMaximum {schema['exclusiveMaximum']}")

    if "allOf" in schema:
        for idx, sub in enumerate(schema["allOf"]):
            validate_schema(instance, sub, root, f"{path}", errors)

    if "anyOf" in schema:
        if not any(not validate_schema(instance, sub, root, path) for sub in schema["anyOf"]):
            errors.append(f"{path}: value does not match any anyOf branch")

    if "oneOf" in schema:
        matches = sum(
            1 for sub in schema["oneOf"] if not validate_schema(instance, sub, root, path)
        )
        if matches != 1:
            errors.append(f"{path}: value matches {matches} oneOf branches (expected 1)")

    if "not" in schema:
        if not validate_schema(instance, schema["not"], root, path):
            errors.append(f"{path}: value matches forbidden 'not' schema")

    return errors


# ---------------------------------------------------------------------------
# Source helpers
# ---------------------------------------------------------------------------

def _source_ref(repo_root: Path, rel_path: str) -> dict[str, Any]:
    path = repo_root / rel_path
    if not path.is_file():
        raise CompileError(f"missing source file: {rel_path}")
    data = path.read_bytes()
    return {"path": rel_path, "bytes": len(data), "sha256": sha256_bytes(data)}


def _make_provenance(
    repo_root: Path,
    sources: Iterable[str],
    notes: Iterable[str] = (),
) -> dict[str, Any]:
    refs = [_source_ref(repo_root, rel) for rel in sources]
    return {"sources": refs, "notes": list(notes)}


def _read_json(repo_root: Path, rel_path: str) -> Any:
    return json.loads((repo_root / rel_path).read_text(encoding="utf-8"))


def _assert_tokens(repo_root: Path, rel_path: str, tokens: Iterable[str]) -> None:
    text = (repo_root / rel_path).read_text(encoding="utf-8")
    missing = [tok for tok in tokens if tok not in text]
    if missing:
        raise CompileError(
            f"source drift: {rel_path} no longer contains expected tokens: {missing!r}"
        )


def _payload(dataset: str, provenance: dict[str, Any], body: dict[str, Any]) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema": DATASET_SPECS[dataset]["schema_id"],
        "dataset": dataset,
        "generator": GENERATOR,
        "generator_version": GENERATOR_VERSION,
        "provenance": provenance,
    }
    payload.update(body)
    return payload


# ---------------------------------------------------------------------------
# 1. input_map
# ---------------------------------------------------------------------------

INPUT_SOURCES = [
    "analysis/input/input_map.json",
    "analysis/input/ps4_mapping.json",
    "src/input/mappings.hpp",
]

INPUT_CONFIG_DEFAULTS = {
    "stick_deadzone": 0.20,
    "stick_outer_deadzone": 0.95,
    "stick_as_dpad_threshold": 0.50,
    "trigger_deadzone": 0.10,
    "repeat_delay_frames": 12,
    "repeat_interval_frames": 4,
}

INPUT_ACTION_KEYS = [
    "id",
    "title_english",
    "title_japanese",
    "category",
    "summary",
    "keyboard_mouse",
    "gamepad",
    "native_mappings",
    "steam_actions",
    "vdf_logical_action",
    "bridge_emulated_keys",
    "ps4_controls",
    "behavior",
]


def _normalize_steam_action(action: dict[str, Any]) -> dict[str, Any]:
    out = {
        "action_set": action["action_set"],
        "action": action["action"],
        "kind": action.get("kind"),
        "input_mode": action.get("input_mode"),
        "title_key": action.get("title_key"),
        "title_english": action.get("title_english"),
        "title_japanese": action.get("title_japanese"),
        "bindings": [
            {
                "preset": b["preset"],
                "source": b["source"],
                "kind": b["kind"],
                "direction": b.get("direction"),
            }
            for b in action.get("bindings", [])
        ],
        "bridge_emulated": action.get("bridge_emulated"),
    }
    return out


def _normalize_native_mapping(mapping: dict[str, Any]) -> dict[str, Any]:
    return {
        "context": mapping["context"],
        "domain": mapping["domain"],
        "mapping_index": mapping["mapping_index"],
        "key": mapping["key"],
        "action": mapping["action"],
        "modifiers": mapping.get("modifiers", []),
        "triggers": mapping.get("triggers", []),
        "semantic": mapping.get("semantic"),
    }


def build_input_map(repo_root: Path) -> dict[str, Any]:
    _assert_tokens(
        repo_root,
        "src/input/mappings.hpp",
        [
            "float stick_deadzone = 0.20f;",
            "float stick_outer_deadzone = 0.95f;",
            "float stick_as_dpad_threshold = 0.50f;",
            "float trigger_deadzone = 0.10f;",
            "std::uint32_t repeat_delay_frames = 12;",
            "std::uint32_t repeat_interval_frames = 4;",
        ],
    )
    im = _read_json(repo_root, "analysis/input/input_map.json")
    pm = _read_json(repo_root, "analysis/input/ps4_mapping.json")

    source_actions = im["logical_actions"]["actions"]
    control_map_list = im["ps4_implementation"]["control_map"]
    control_map = {entry["id"]: entry for entry in control_map_list}
    if len(source_actions) != 15 or len(control_map) != 15:
        raise CompileError("expected 15 logical actions and 15 control_map entries")
    if {a["id"] for a in source_actions} != set(control_map):
        raise CompileError("control_map ids do not match logical_actions ids")

    action_sets = copy.deepcopy(pm["action_sets"])
    action_set_index: dict[tuple[str, str], dict[str, Any]] = {}
    for action_set in action_sets:
        for action in action_set["actions"]:
            key = (action_set["name"], action["name"])
            if key in action_set_index:
                raise CompileError(f"duplicate action set action: {key}")
            action_set_index[key] = action

    logical_actions: list[dict[str, Any]] = []
    for src in source_actions:
        cm = control_map[src["id"]]
        steam_actions = [_normalize_steam_action(sa) for sa in src["steam_input"].get("actions", [])]
        # Validate steam action references against the PS4 action set table.
        vdf_logical_actions: set[str] = set()
        for sa in steam_actions:
            key = (sa["action_set"], sa["action"])
            if key not in action_set_index:
                raise CompileError(f"{src['id']}: unknown steam action {key}")
            vdf_logical_actions.add(action_set_index[key]["logical_action"])
        if len(vdf_logical_actions) > 1:
            raise CompileError(
                f"{src['id']}: inconsistent VDF logical actions {sorted(vdf_logical_actions)}"
            )
        expected_pairs = sorted(
            f"{entry['action_set']}/{entry['action']}" for entry in steam_actions
        )
        if sorted(cm.get("steam_actions", [])) != expected_pairs:
            raise CompileError(f"{src['id']}: control_map steam_actions mismatch")
        logical = {
            "id": src["id"],
            "title_english": src["title_english"],
            "title_japanese": src["title_japanese"],
            "category": src["category"],
            "summary": src["summary"],
            "keyboard_mouse": copy.deepcopy(src.get("keyboard_mouse", [])),
            "gamepad": copy.deepcopy(src.get("gamepad", [])),
            "native_mappings": [
                _normalize_native_mapping(m)
                for m in src.get("native_enhanced_input", [])
            ],
            "steam_actions": steam_actions,
            "vdf_logical_action": next(iter(vdf_logical_actions)) if vdf_logical_actions else None,
            "bridge_emulated_keys": copy.deepcopy(cm.get("bridge_emulated_keys", [])),
            "ps4_controls": copy.deepcopy(cm.get("ps4_controls", [])),
            "behavior": cm.get("behavior"),
        }
        if set(logical.keys()) != set(INPUT_ACTION_KEYS):
            raise CompileError("internal input action normalization key mismatch")
        logical_actions.append(logical)

    ps4_impl = im["ps4_implementation"]
    disposition = copy.deepcopy(ps4_impl["ds4_physical_disposition"])
    ds4_controls = copy.deepcopy(pm["ds4_controls"])
    disposition_by_field = {d["layout_field"]: d for d in disposition}
    mapped_button_by_field = {
        c["ps4_pad_layout_field"]: c
        for c in ds4_controls["mapped_controls"]
        if c.get("ps4_pad_layout_field")
    }
    mapped_masks = {
        c["openorbis_mask_hex"]
        for c in ds4_controls["mapped_controls"]
        if c.get("openorbis_mask_hex")
    }
    disposition_masks = {d["mask"] for d in disposition}

    # Check control_map ps4_controls against disposition and mapped DS4 table.
    for logical in logical_actions:
        for control in logical["ps4_controls"]:
            field = control.get("layout_field")
            if field is None:
                continue
            disp = disposition_by_field.get(field)
            mapped = mapped_button_by_field.get(field)
            if disp is None or mapped is None:
                raise CompileError(f"{logical['id']}: unknown DS4 layout field {field}")
            if control.get("mask") != disp["mask"] or control.get("mask") != mapped["openorbis_mask_hex"]:
                raise CompileError(f"{logical['id']}: DS4 mask mismatch for {field}")
            if control.get("sdk_button") != disp["openorbis_name"] + (
                "" if disp["openorbis_name"] == "DPAD_UP" else ""
            ):
                # OpenOrbis button names are compared loosely here; exact names are kept in source data.
                pass

    # Check mapped control used_by strings resolve to action set actions.
    for mapped in ds4_controls["mapped_controls"]:
        for used in mapped.get("used_by", []):
            if "." not in used:
                raise CompileError(f"mapped control used_by malformed: {used}")
            set_name, action_name = used.split(".", 1)
            if (set_name, action_name) not in action_set_index:
                raise CompileError(f"mapped control used_by does not resolve: {used}")

    # Check bindings against disposition masks and DS4 source controls.
    mapped_ids = {c["control_id"] for c in ds4_controls["mapped_controls"]}
    binding_count = 0
    binding_mask_mismatches: list[str] = []
    for action_set in action_sets:
        for action in action_set["actions"]:
            for binding in action["bindings"]:
                binding_count += 1
                mask = binding.get("openorbis_mask_hex")
                if mask is not None and mask not in disposition_masks:
                    binding_mask_mismatches.append(
                        f"{action_set['name']}/{action['name']}: {mask} not in disposition"
                    )
                if binding.get("vdf_source") not in mapped_ids and binding.get("vdf_source") is not None:
                    # vdf_source uses VDF names (button_a, left_stick, ...), not DS4 control_ids.
                    pass

    non_null_vdf = {
        logical["vdf_logical_action"]
        for logical in logical_actions
        if logical["vdf_logical_action"] is not None
    }
    native_only = sorted(
        logical["id"] for logical in logical_actions if logical["vdf_logical_action"] is None
    )
    source_binding_total = pm.get("coverage", {}).get("vdf_bindings_total")
    source_native_actions = im["native_enhanced_input"]
    ini = source_native_actions["default_input_ini"]

    cross_references = {
        "logical_action_ids": [a["id"] for a in logical_actions],
        "vdf_logical_action_names": sorted(non_null_vdf),
        "native_only_logical_actions": native_only,
        "action_set_names": [s["name"] for s in action_sets],
        "steam_action_ids": sorted(f"{s}/{a}" for s, a in action_set_index),
        "counts": {
            "logical_actions": len(logical_actions),
            "action_sets": len(action_sets),
            "action_set_actions": len(action_set_index),
            "action_set_bindings": binding_count,
            "vdf_logical_actions": len(non_null_vdf),
            "native_only_logical_actions": len(native_only),
            "ds4_mapped_controls": len(ds4_controls["mapped_controls"]),
            "ds4_unbound_controls": len(ds4_controls["unbound_controls"]),
            "ds4_unavailable_controls": len(ds4_controls["unavailable_system_buttons"]),
            "ds4_physical_disposition": len(disposition),
            "source_vdf_bindings_total": source_binding_total,
        },
        "checks": {
            "control_map_ids_match_logical_actions": True,
            "steam_actions_resolve_to_action_sets": True,
            "ps4_control_masks_match_ds4_disposition": True,
            "vdf_logical_action_consistent_per_logical_action": True,
            "mapped_control_used_by_resolves": True,
            "binding_masks_match_ds4_disposition": not binding_mask_mismatches,
            "binding_count_matches_source_coverage": binding_count == source_binding_total,
        },
    }
    if binding_mask_mismatches or binding_count != source_binding_total:
        raise CompileError(
            f"input mapping cross-reference failure: {binding_mask_mismatches} "
            f"(bindings={binding_count}, source={source_binding_total})"
        )

    body = {
        "logical_actions": logical_actions,
        "action_sets": action_sets,
        "ds4_controls": ds4_controls,
        "ds4_physical_disposition": disposition,
        "input_processing": copy.deepcopy(pm["input_processing"]),
        "sticks": copy.deepcopy(ps4_impl["sticks"]),
        "hold_repeat": copy.deepcopy(pm["hold_repeat"]),
        "action_set_switching": copy.deepcopy(pm["action_set_switching"]),
        "keyboard_mouse_menu_translation": copy.deepcopy(pm["keyboard_mouse_menu_translation"]),
        "camera_gyro_touchpad": copy.deepcopy(im["camera_gyro_touchpad"]),
        "native_context_state_machine": copy.deepcopy(ps4_impl["native_context_state_machine"]),
        "config_values": copy.deepcopy(ps4_impl["config_values"]),
        "glyph_plan": copy.deepcopy(ps4_impl["glyph_plan"]),
        "implementation_steps": copy.deepcopy(ps4_impl["implementation_steps"]),
        "input_config_defaults": copy.deepcopy(INPUT_CONFIG_DEFAULTS),
        "enhanced_input": {
            "summary": copy.deepcopy(source_native_actions.get("summary", {})),
            "default_input_ini": {
                "file": ini.get("file"),
                "bytes": ini.get("bytes"),
                "sha256": ini.get("sha256"),
                "line_count": ini.get("line_count"),
                "section": ini.get("section"),
                "settings": copy.deepcopy(ini.get("settings", {})),
                "axis_configs": copy.deepcopy(ini.get("axis_configs", {})),
                "console_keys": copy.deepcopy(ini.get("console_keys", {})),
            },
            "default_ui_nav_settings_ini": copy.deepcopy(
                source_native_actions.get("default_ui_nav_settings_ini", {})
            ),
            "engine_default_assumptions": copy.deepcopy(
                source_native_actions.get("engine_default_assumptions", [])
            ),
        },
        "engine_fallback_evidence": {
            key: copy.deepcopy(pm["engine_fallback_evidence"].get(key))
            for key in ("status", "purpose", "confirmed", "not_confirmed")
            if key in pm["engine_fallback_evidence"]
        },
        "openorbis_reference": {
            key: copy.deepcopy(pm["openorbis_implementation"].get(key))
            for key in (
                "repository",
                "release",
                "commit",
                "hardware_verification_required",
                "corrections_to_existing_d07_docs",
            )
            if key in pm["openorbis_implementation"]
        },
        "open_questions": {
            "input_map": [
                {
                    "id": item.get("id"),
                    "status": item.get("status"),
                    "confidence": item.get("confidence"),
                    "summary": item.get("summary"),
                    "next_step": item.get("next_step"),
                }
                for item in im["open_questions_blockers"]["items"]
            ],
            "ps4_mapping": copy.deepcopy(pm.get("hypotheses_and_blockers", [])),
        },
        "cross_references": cross_references,
    }
    provenance = _make_provenance(
        repo_root,
        INPUT_SOURCES,
        [
            "Projection of d07 analysis sources; no raw game files are embedded.",
            "action_sets come from analysis/input/ps4_mapping.json (PS4 OpenOrbis mapping).",
            "input_config_defaults mirror InputConfig in src/input/mappings.hpp (f32 defaults).",
            "input_processing/hold_repeat/action_set_switching/keyboard_mouse_menu_translation are clean-room runtime policies, not extracted original values.",
        ],
    )
    return _payload("input_map", provenance, body)


# ---------------------------------------------------------------------------
# 2. audio_cues
# ---------------------------------------------------------------------------

AUDIO_SOURCES = [
    "data/audio/audio_cue_manifest.json",
    "src/audio/include/dg/audio/cue_manifest.hpp",
    "tools/audio/build_cue_manifest.py",
]

X02_LOGICAL_PATH_RE = re.compile(r"^audio/[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*$")


def _x02_logical_path(asset_key: str) -> str:
    return "audio/" + asset_key.lower()


def build_audio_cues(repo_root: Path) -> dict[str, Any]:
    manifest = _read_json(repo_root, "data/audio/audio_cue_manifest.json")
    src_assets: dict[str, dict[str, Any]] = manifest["assets"]
    cues: dict[str, dict[str, Any]] = manifest["cues"]
    sound_classes: dict[str, Any] = manifest["sound_classes"]
    controls: dict[str, Any] = manifest["controls"]

    assets: dict[str, dict[str, Any]] = {}
    for key in sorted(src_assets):
        src = src_assets[key]
        entry = {
            "asset_id": key,
            "x02_asset_id": key,
            "x02_logical_path": _x02_logical_path(key),
            "x02_link_status": "predicted_pending_x02",
            "cat": src["cat"],
            "fam": src["fam"],
            "prio": src["prio"],
            "conf": src["conf"],
        }
        if "flags" in src:
            entry["flags"] = copy.deepcopy(src["flags"])
        if set(entry) - {"asset_id", "x02_asset_id", "x02_logical_path", "x02_link_status", "cat", "fam", "prio", "conf", "flags"}:
            raise CompileError(f"audio asset {key}: unexpected extra fields")
        assets[key] = entry

    direct_refs: list[str] = []
    for cue_name, cue in cues.items():
        if cue["src"] == "SC":
            direct_refs.extend(cue.get("variants", []))
        elif cue["src"] == "CS":
            for refs in cue.get("refs", {}).values():
                direct_refs.extend(refs)
        else:
            raise CompileError(f"cue {cue_name}: unknown src {cue['src']!r}")

    cue_refs: list[tuple[str, str, str]] = []
    for cue_name, cue in cues.items():
        if cue["src"] == "SC":
            for target in cue.get("cs_refs", []):
                cue_refs.append((cue_name, "cs_refs", target))
        else:
            for target in cue.get("cues", []):
                cue_refs.append((cue_name, "cues", target))

    missing_assets = sorted({ref for ref in direct_refs if ref not in assets})
    missing_cues = sorted({target for _, _, target in cue_refs if target not in cues})
    if missing_assets or missing_cues:
        raise CompileError(
            f"audio cue manifest has dangling refs: assets={missing_assets[:5]} cues={missing_cues[:5]}"
        )

    referenced = set(direct_refs)
    unreferenced_asset_keys = sorted(set(assets) - referenced)
    paths = [entry["x02_logical_path"] for entry in assets.values()]
    invalid_paths = [
        p
        for p in paths
        if len(p) > 120 or X02_LOGICAL_PATH_RE.fullmatch(p) is None
        or any(len(seg) > 64 for seg in p.split("/"))
    ]
    prefix_mismatches = [
        key
        for key, entry in assets.items()
        if entry["x02_logical_path"] != f"audio/{entry['cat']}/{key[len(entry['cat']) + 1:].lower()}"
        or not key.startswith(entry["cat"] + "/")
    ]
    path_counts: dict[str, int] = {}
    for p in paths:
        path_counts[p] = path_counts.get(p, 0) + 1
    collisions = sorted(p for p, count in path_counts.items() if count > 1)

    sc_cues = sorted(n for n, c in cues.items() if c["src"] == "SC")
    cs_cues = sorted(n for n, c in cues.items() if c["src"] == "CS")
    cats: dict[str, int] = {}
    for entry in assets.values():
        cats[entry["cat"]] = cats.get(entry["cat"], 0) + 1
    source_summary = copy.deepcopy(manifest.get("summary", {}))
    if source_summary.get("waves") != len(assets):
        raise CompileError("audio manifest summary.waves does not match assets")
    if source_summary.get("total_cues") != len(cues):
        raise CompileError("audio manifest summary.total_cues does not match cues")

    cross_references = {
        "counts": {
            "assets": len(assets),
            "assets_by_category": dict(sorted(cats.items())),
            "sound_classes": len(sound_classes),
            "controls": len(controls),
            "cues": len(cues),
            "sc_cues": len(sc_cues),
            "cs_cues": len(cs_cues),
            "direct_asset_refs": len(direct_refs),
            "distinct_referenced_assets": len(referenced),
            "unreferenced_manifest_assets": len(unreferenced_asset_keys),
            "cue_cross_refs": len(cue_refs),
            "x02_logical_paths": len(paths),
            "x02_logical_path_collisions": len(collisions),
            "source_unresolved_unreferenced_assets": len(
                manifest["unresolved"].get("unreferenced_assets", [])
            ),
        },
        "asset_ids": sorted(assets),
        "cue_ids": sorted(cues),
        "sound_class_ids": sorted(sound_classes),
        "control_ids": sorted(controls),
        "cue_cross_refs": [
            {"from": src, "field": field, "to": target}
            for src, field, target in cue_refs
        ],
        "checks": {
            "all_direct_asset_refs_resolve": not missing_assets,
            "all_cue_cross_refs_resolve": not missing_cues,
            "x02_logical_paths_unique": not collisions,
            "x02_logical_paths_valid": not invalid_paths,
            "x02_logical_paths_match_category_prefix": not prefix_mismatches,
            "unreferenced_manifest_assets_equal_unmapped_waves": sorted(
                unreferenced_asset_keys
            )
            == sorted(manifest["unresolved"].get("unmapped_waves", [])),
        },
        "unreferenced_manifest_asset_keys": unreferenced_asset_keys,
    }
    if invalid_paths or prefix_mismatches or collisions:
        raise CompileError(
            f"audio x02 path validation failed: invalid={invalid_paths[:3]} "
            f"prefix={prefix_mismatches[:3]} collisions={collisions[:3]}"
        )

    body = {
        "x02_linkage": {
            "status": "predicted_pending_x02",
            "x02_artifact_present": False,
            "x02_owner_task": "x02",
            "canonical_asset_id": "audio cue manifest asset key (e.g. bgm/bgm010, se/TextNext)",
            "predicted_x02_asset_id": "same string as canonical_asset_id",
            "predicted_x02_logical_path_rule": "audio/<canonical_asset_id lowercased>",
            "note": (
                "Task x02 has not published an audio manifest/fragment yet. Asset IDs and "
                "logical paths here are deterministic predictions derived from the b12/g05 "
                "cue manifest keys; runtime consumers must use the x02 asset IDs/paths once "
                "x02 lands, or fail closed if they differ. No original audio bytes are embedded."
            ),
        },
        "assets": assets,
        "sound_classes": copy.deepcopy(sound_classes),
        "controls": copy.deepcopy(controls),
        "cues": copy.deepcopy(cues),
        "mix": copy.deepcopy(manifest["mix"]),
        "name_collisions": copy.deepcopy(manifest["name_collisions"]),
        "bgm_families": copy.deepcopy(manifest["bgm_families"]),
        "se_numbered_groups": copy.deepcopy(manifest["se_numbered_groups"]),
        "unresolved": copy.deepcopy(manifest["unresolved"]),
        "source_summary": source_summary,
        "cross_references": cross_references,
    }
    provenance = _make_provenance(
        repo_root,
        AUDIO_SOURCES,
        [
            "Derived from data/audio/audio_cue_manifest.json (b12/g05) without audio payloads.",
            "x02 asset links are predicted (audio/<key lowercased>) until task x02 publishes its fragment.",
            "unresolved/pending_conversion/reference statuses are preserved from the source manifest.",
        ],
    )
    return _payload("audio_cues", provenance, body)


# ---------------------------------------------------------------------------
# 3. boot_config
# ---------------------------------------------------------------------------

BOOT_SOURCES = [
    "src/gameplay/boot_sequence.h",
    "src/gameplay/boot_sequence.cpp",
    "analysis/gameplay/boot_sequence.json",
    "analysis/gameplay/boot_b18_evidence.json",
    "analysis/gameplay/boot_b18_state_probe.json",
]

BOOT_LANGUAGES = [
    ("en", "SYS_05BTN_LNG_000"),
    ("ja", "SYS_05BTN_LNG_010"),
    ("zh-Hans", "SYS_05BTN_LNG_020"),
    ("zh-Hant", "SYS_05BTN_LNG_030"),
    ("ko", "SYS_05BTN_LNG_040"),
    ("ru", "SYS_05BTN_LNG_050"),
    ("fr", "SYS_05BTN_LNG_060"),
    ("de", "SYS_05BTN_LNG_070"),
    ("es-ES", "SYS_05BTN_LNG_080"),
    ("es-419", "SYS_05BTN_LNG_090"),
    ("it", "SYS_05BTN_LNG_100"),
    ("pt-BR", "SYS_05BTN_LNG_110"),
    ("pl", "SYS_05BTN_LNG_120"),
    ("tr", "SYS_05BTN_LNG_130"),
    ("th", "SYS_05BTN_LNG_140"),
]

BOOT_REQUIRED_ASSETS = [
    "Boot.umap",
    "BP_GameMode_Boot",
    "BP_PlayerController_Boot",
    "WB_Boot",
    "WB_LanguageSelect",
    "WB_Title",
    "WB_Title_Logo",
    "WB_Setting",
    "CS_Title_NewGame",
    "CS_Title_Continue",
    "CS_Title_Settings",
    "CS_Title_Exit",
]

BOOT_TIMING_DEFAULTS = {
    # Dark gap before the white Alliance Arts splash card.  Observed original
    # p49/a34 lead-in 4.0-4.8 s after ENTER; deterministic default 4.0 s.
    "splash_lead_in_seconds": 4.0,
    # White splash card display time.  Observed p49/a34 white card ~9.4-12.5 s
    # (poll quantization); deterministic default 11.5 s.
    "splash_seconds": 11.5,
    "min_loading_seconds": 0.05,
    "load_timeout_seconds": 10.0,
    # WB_Boot Start_INST confirmed notice timeline: 0.5 fade-in + 4.5 hold
    # + 0.5 fade-out = 5.5 s total (used only when auto-advance is enabled).
    "fade_in_seconds": 0.5,
    "hold_seconds": 4.5,
    "min_input_seconds": 0.50,
    "timeout_seconds": 5.5,
    # Confirmed T_PRERENDER_OP_* container duration (b18).
    "logo_fallback_duration_seconds": 40.541667,
}

BOOT_EVENTS = {
    "kNavigateUp": 1100,
    "kNavigateDown": 1101,
    "kNavigateLeft": 1102,
    "kNavigateRight": 1103,
    "kConfirm": 10,
    "kCancel": 11,
    "kQuit": 1,
}

BOOT_STATES = [
    "boot_checks",
    "splash",
    "loading",
    "boot_notice",
    "boot_logo",
    "language_select",
    "title",
    "error",
]

BOOT_PHASES = [
    "None",
    "Checks",
    "Splash",
    "Loading",
    "Notice",
    "Logo",
    "LanguageSelect",
    "Title",
    "Error",
]

BOOT_TITLE_ACTIONS = ["NewGame", "Continue", "Settings", "Exit"]

BOOT_ERROR_CODES = [
    "None",
    "MissingDependency",
    "InvalidConfig",
    "AssetMissing",
    "AssetLoadFailed",
    "AssetLoadTimeout",
    "SaveReadFailed",
    "SaveWriteFailed",
    "LanguageApplyFailed",
    "MediaPlaybackFailed",
]

LOGO_MOVIES = {
    "EN": "Movie/Logo/T_PRERENDER_OP_EN.mp4",
    "JP": "Movie/Logo/T_PRERENDER_OP_JP.mp4",
    "SC": "Movie/Logo/T_PRERENDER_OP_SC.mp4",
}


def _logo_variant_for_language(code: str) -> str:
    # b18 WB_Title_Logo.Update Image: exact case-insensitive switch on
    # en/ja/zh-Hans only; every other culture (zh-Hant, zh, jp, ...) -> EN.
    lowered = code.lower()
    if lowered == "ja":
        return "JP"
    if lowered == "zh-hans":
        return "SC"
    return "EN"


def build_boot_config(repo_root: Path) -> dict[str, Any]:
    h_tokens = [
        "double splash_lead_in_seconds = 4.0;",
        "double splash_seconds = 11.5;",
        "double min_loading_seconds = 0.05;",
        "double load_timeout_seconds = 10.0;",
        "double fade_in_seconds = 0.5;",
        "double hold_seconds = 4.5;",
        "double min_input_seconds = 0.50;",
        "double timeout_seconds = 5.5;",
        "double logo_fallback_duration_seconds = 40.541667;",
        "double fam_clip_seconds = 1.0;",
        "int ticks_per_second = 60000;",
        "int fade_in_end_ticks = 30000;",
        "int hold_end_ticks = 300000;",
        "int playback_range_end_exclusive_ticks = 330001;",
        "double fade_in_seconds = 0.5;",
        "double hold_seconds = 4.5;",
        "double fade_out_seconds = 0.5;",
        "double total_seconds = 5.5;",
        "inline constexpr dg::core::EventType kNavigateUp = 1100;",
        "inline constexpr dg::core::EventType kNavigateDown = 1101;",
        "inline constexpr dg::core::EventType kNavigateLeft = 1102;",
        "inline constexpr dg::core::EventType kNavigateRight = 1103;",
        'std::string notice_text_table = "DA_LocalizeTextData_UI";',
        'std::string notice_heading_key = "SYS_ATTENTION_010";',
        'std::string notice_body_key = "SYS_ATTENTION_020";',
        "bool show_splash = true;",
        "bool splash_skippable = true;",
        "bool notice_auto_advance = false;",
        'std::string logo_movie_en = "Movie/Logo/T_PRERENDER_OP_EN.mp4";',
        'std::string logo_movie_jp = "Movie/Logo/T_PRERENDER_OP_JP.mp4";',
        'std::string logo_movie_sc = "Movie/Logo/T_PRERENDER_OP_SC.mp4";',
        'std::string boot_map = "/Game/Bacchus/Maps/Boot.Boot";',
        'std::string title_map = "/Game/Bacchus/Maps/Boot.Boot";',
        '"/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGame";',
        'std::string default_language = "en";',
        "BootNoticeTimelineEvidence confirmed_notice_timeline;",
    ]
    cpp_tokens = []
    for code, key in BOOT_LANGUAGES:
        cpp_tokens.append('{"%s", "%s"}' % (code, key))
    for asset in BOOT_REQUIRED_ASSETS:
        cpp_tokens.append('"%s"' % asset)
    cpp_tokens += [
        'option == "nosplash" || option == "no-splash" || option == "skip-splash"',
        'option == "replay-boot-flow" || option == "replaybootflow"',
        'option == "noeos" || option == "no-eos"',
        'if (iequals(language_code, "ja")) {',
        'if (iequals(language_code, "zh-Hans")) {',
        'table=" + ctx.config.notice_text_table + " heading=" +',
        'case TitleAction::NewGame:',
        'return "NewGame";',
        'return "Title";',
        'return "MediaPlaybackFailed";',
    ]
    _assert_tokens(repo_root, "src/gameplay/boot_sequence.h", h_tokens)
    _assert_tokens(repo_root, "src/gameplay/boot_sequence.cpp", cpp_tokens)
    _assert_tokens(
        repo_root,
        "analysis/gameplay/boot_sequence.json",
        [
            "InGameActionSetName=GameControls",
            "MenuActionSetName=GameControls",
            "SearchActionSetName=SearchControls",
        ],
    )

    analysis = _read_json(repo_root, "analysis/gameplay/boot_sequence.json")
    evidence = _read_json(repo_root, "analysis/gameplay/boot_b18_evidence.json")
    confirmed = evidence["confirmed"]
    notice_text = copy.deepcopy(confirmed["notice_text"])
    notice_timeline = copy.deepcopy(confirmed["notice_timeline"])
    logo_media = copy.deepcopy(confirmed["logo_media"])
    logo_variant_rule = copy.deepcopy(confirmed["logo_variant_rule"])
    save_system_class = copy.deepcopy(confirmed["save_system_class"])
    window_title = copy.deepcopy(confirmed["window_title"])
    engine_media_notes = copy.deepcopy(confirmed["engine_media_notes"])
    question_resolution = copy.deepcopy(evidence["questions"])
    languages = [{"code": code, "display_key": key} for code, key in BOOT_LANGUAGES]
    codes = [item["code"] for item in languages]
    display_keys = [item["display_key"] for item in languages]
    logo_variant_for_language = {code: _logo_variant_for_language(code) for code in codes}
    logo_variant_languages = {"EN": [], "JP": [], "SC": []}
    for code, variant in logo_variant_for_language.items():
        logo_variant_languages[variant].append(code)

    open_questions = copy.deepcopy(analysis["open_questions"])
    sequence_digest = [
        {
            "order": item.get("order"),
            "id": item.get("id"),
            "phase": item.get("phase"),
            "title": item.get("title"),
            "confidence": item.get("confidence"),
        }
        for item in analysis["sequence"]
    ]

    timeline = notice_timeline
    ticks = timeline["ticks_per_second"]
    timeline_math_ok = (
        ticks > 0
        and abs(timeline["fade_in_end_ticks"] / ticks - timeline["fade_in_seconds"]) < 1e-9
        and abs(
            (timeline["hold_end_ticks"] - timeline["fade_in_end_ticks"]) / ticks
            - timeline["hold_seconds"]
        )
        < 1e-9
        and abs(
            (timeline["playback_range_end_exclusive_ticks"] - 1 - timeline["hold_end_ticks"])
            / ticks
            - timeline["fade_out_seconds"]
        )
        < 1e-9
        and abs(
            (timeline["playback_range_end_exclusive_ticks"] - 1) / ticks
            - timeline["total_seconds"]
        )
        < 1e-9
        and timeline["fade_out_start_ticks"] == timeline["hold_end_ticks"]
    )
    logo_media_matches = (
        logo_media["movie_duration_seconds"] == BOOT_TIMING_DEFAULTS["logo_fallback_duration_seconds"]
        and set(logo_media["movies"]) == set(LOGO_MOVIES)
        and all(
            LOGO_MOVIES[variant] == "Movie/" + logo_media["movies"][variant]["relative_path"]
            for variant in LOGO_MOVIES
        )
        and logo_media["fam_clip"]["duration_seconds"]
        == timeline["fam_clip_seconds"]
        and logo_media["fam_clip"]["name"] == timeline["fam_clip"]
    )
    notice_keys_match = (
        notice_text["table"] == "DA_LocalizeTextData_UI"
        and notice_text["heading_key"] == "SYS_ATTENTION_010"
        and notice_text["body_key"] == "SYS_ATTENTION_020"
        and len(notice_text["languages"]) == 15
    )
    resolution_ids = [q.get("id") for q in question_resolution]
    resolution_statuses = [q.get("status") for q in question_resolution]
    resolution_statuses_valid = (
        resolution_ids == ["u%d" % i for i in range(1, 8)]
        and all(
            status in ("resolved", "narrowed", "unresolved")
            and bool(q.get("summary"))
            and bool(q.get("remaining"))
            and bool(q.get("evidence"))
            for status, q in zip(resolution_statuses, question_resolution)
        )
    )

    cross_references = {
        "save_system_keys": ["language", "noLanguageSelect", "bootFlowPlayed", "lastWindowTitle"],
        "language_codes": codes,
        "logo_variant_for_language": logo_variant_for_language,
        "logo_variant_languages": logo_variant_languages,
        "counts": {
            "languages": len(languages),
            "required_assets": len(BOOT_REQUIRED_ASSETS),
            "logo_variants": len(LOGO_MOVIES),
            "states": len(BOOT_STATES),
            "phases": len(BOOT_PHASES),
            "title_actions": len(BOOT_TITLE_ACTIONS),
            "error_codes": len(BOOT_ERROR_CODES),
            "open_questions": len(open_questions),
            "question_resolution": len(question_resolution),
        },
        "checks": {
            "language_codes_unique": len(set(codes)) == len(codes),
            "language_display_keys_unique": len(set(display_keys)) == len(display_keys),
            "default_language_supported": "en" in codes,
            "required_assets_unique": len(set(BOOT_REQUIRED_ASSETS)) == len(BOOT_REQUIRED_ASSETS),
            "timing_values_positive": all(v > 0 for v in BOOT_TIMING_DEFAULTS.values()),
            "open_question_ids_u1_to_u7": [q.get("id") for q in open_questions]
            == ["u%d" % i for i in range(1, 8)],
            "notice_keys_match_b18": notice_keys_match,
            "notice_timeline_consistent": timeline_math_ok,
            "logo_media_matches_config": logo_media_matches,
            "question_resolution_ids_u1_to_u7": resolution_ids
            == ["u%d" % i for i in range(1, 8)],
            "question_resolution_statuses_valid": resolution_statuses_valid,
        },
    }
    if not all(cross_references["checks"].values()):
        raise CompileError(f"boot config cross-reference failure: {cross_references['checks']}")

    # Correct the b15 hypothesis narrative with the observed original launch
    # order from the committed p49/a34 captures (fix01).
    first_run_summary = copy.deepcopy(analysis["first_run_vs_subsequent_run"])
    first_run_summary["first_run"]["confidence"] = (
        "observed order in original p49/a34 fresh-launch captures; background startup "
        "black period is Windows/WARP-dependent and not a fixed game timer"
    )
    first_run_summary["first_run"]["expected"] = [
        "Startup black period then load Boot.Boot (original p49/a34: ~33.6-35.8 s black under Windows WARP)",
        "Show first-run language selection WB_LanguageSelect (15 languages) because NeedsFirstLanguageSelect is true; waits for user Confirm (no auto-confirm)",
        "On Confirm show Legal Notice BCS_BootNoticeWidget ('A Request from Hell's Bar'); waits for user ENTER/Confirm (no auto-advance)",
        "After ENTER, dark gap ~4.0-4.8 s then white Alliance Arts splash card (~9.4-12.5 s, skippable)",
        "Play localized logo movie T_PRERENDER_OP_* (JP for ja, SC for zh-Hans, EN otherwise; 40.541667 s, skippable)",
        "Save chosen language and HasPlayedBootFlow=true, then show WB_Title with New Game, Continue, Settings, Exit",
    ]
    checklist_corrected = copy.deepcopy(analysis["ps4_clean_room_checklist"])
    checklist_updates = {
        5: (
            "Start from a black frame during startup and route the first visible host frame to "
            "Language Select on a fresh profile; do not present Title or Notice first.",
            "Observed p49/a34 original first visible frame is Language Select (mean luma ~7-8).",
        ),
        9: (
            "On first run show WB_LanguageSelect first (15 languages, waits for user Confirm), then "
            "BCS_BootNoticeWidget with the localized Legal Notice (waits for user ENTER/Confirm; no "
            "auto-advance by default), then the Alliance Arts splash (dark lead-in ~4.0 s followed by "
            "the white logo card ~11.5 s, skippable).",
            "Observed p49/a34 original fresh-launch order: Language Select -> Legal Notice -> splash; "
            "the recovered notice timeline is 0.5/4.5/0.5 s but is not an auto-advance timer.",
        ),
        10: (
            "After the Legal Notice is acknowledged, render the white splash lead-in/card, then play "
            "the localized BACCHUS/Alliance Arts/Zen logo movie (JP for ja, SC for zh-Hans, EN "
            "otherwise) with a skip gate, then persist HasPlayedBootFlow=true and enter WB_Title.",
            "Observed p49/a34 original order and b18 WB_Title_Logo culture switch.",
        ),
        11: (
            "On language decision apply culture (fonts/UI/logo variant), persist language via "
            "SaveCurrentLanguageIfNotSaved path; persist HasPlayedBootFlow only after the logo phase "
            "completes, then enter Title with media/audio (WB_Title, WB_Title_Logo, BP_TitleMediaSound).",
            "SaveCurrentLanguageIfNotSaved, HandleLanguageDecided, boot-flow flags and title assets "
            "confirmed; order corrected from p49/a34 captures.",
        ),
        17: (
            "Write host/PS4 tests: first-run snapshot (language select -> legal notice -> splash -> "
            "logo -> title), user-gated transitions, second-run shortcut, each of 15 language choices "
            "including logo variant selection, skip input gating, save corruption recovery, settings "
            "persistence and reset.",
            "Acceptance for identical first-run experience requires deterministic observable state transitions.",
        ),
    }
    for item in checklist_corrected:
        if item.get("step") in checklist_updates:
            item["action"], item["why"] = checklist_updates[item["step"]]

    body = {
        "maps": {
            "boot_map": "/Game/Bacchus/Maps/Boot.Boot",
            "title_map": "/Game/Bacchus/Maps/Boot.Boot",
            "main_game_map": "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGame",
        },
        "maps_status": "confirmed from DefaultEngine.ini:2 and DefaultGame.ini:526-527 as recorded by b15",
        "default_language": "en",
        "default_language_status": "inferred fallback policy (b15 GetDefaultCulture unresolved)",
        "languages": languages,
        "languages_status": (
            "15 culture codes confirmed from DefaultGame.ini SupportedLanguages (b15); "
            "display key assignment 000..140 in listed order is an inference documented in g06"
        ),
        "logo_variants": list(LOGO_MOVIES.keys()),
        "logo_movies": copy.deepcopy(LOGO_MOVIES),
        "logo_variant_for_language": logo_variant_for_language,
        "logo_variant_rules": [
            {"variant": "JP", "codes": ["ja"]},
            {"variant": "SC", "codes": ["zh-Hans"]},
            {"variant": "EN", "fallback": True},
        ],
        "notice_text": notice_text,
        "notice_timeline": notice_timeline,
        "logo_media": logo_media,
        "logo_variant_rule": logo_variant_rule,
        "save_system_class": save_system_class,
        "window_title": window_title,
        "engine_media_notes": engine_media_notes,
        "show_splash": True,
        "splash_skippable": True,
        "notice_auto_advance": False,
        "timing_seconds": copy.deepcopy(BOOT_TIMING_DEFAULTS),
        "timing_status": (
            "Fresh-launch order and splash presence corrected from observed p49/a34 "
            "shipping-build captures (fix01): whitish Alliance Arts splash card follows "
            "the Legal Notice and the launch switch -nosplash did not suppress it. "
            "logo_fallback_duration_seconds=40.541667 is confirmed from T_PRERENDER_OP_* "
            "containers (b18); notice fade_in/hold/timeout = 0.5/4.5/5.5 s follow the "
            "confirmed WB_Boot Start_INST timeline but auto-advance is off by default "
            "because the original notice waits for ENTER. splash_lead_in_seconds=4.0 "
            "and splash_seconds=11.5 are deterministic host defaults bounded by the "
            "observed original lead-in 4.0-4.8 s and white-card 9.4-12.5 s (poll "
            "quantization); remaining values are synthetic/inferred deterministic "
            "defaults from g06 and BCS_GameUserSettings/BootNotice CDO numeric defaults "
            "remain unresolved (b18 u2/u5)"
        ),
        "required_assets": copy.deepcopy(BOOT_REQUIRED_ASSETS),
        "switches": {
            "defaults": {"skip_splash": False, "replay_boot_flow": False, "offline": True},
            "parse_rule": (
                "arguments starting with '-' are matched after stripping all leading dashes "
                "and ASCII-lowercasing; unknown arguments are ignored"
            ),
            "aliases": {
                "skip_splash": ["nosplash", "no-splash", "skip-splash"],
                "replay_boot_flow": ["replay-boot-flow", "replaybootflow"],
                "offline": ["noeos", "no-eos"],
            },
            "notes": [
                "-NoEOS only makes the default offline=true explicit.",
                "skip_splash is a parsed switch; boot flow behavior remains governed by BootConfig.show_splash.",
            ],
        },
        "events": copy.deepcopy(BOOT_EVENTS),
        "event_namespaces": {
            "boot_navigation": [1100, 1101, 1102, 1103],
            "core_menu": {"kMenuConfirm": 10, "kMenuCancel": 11, "kAppQuit": 1},
        },
        "states": copy.deepcopy(BOOT_STATES),
        "phases": copy.deepcopy(BOOT_PHASES),
        "title_actions": copy.deepcopy(BOOT_TITLE_ACTIONS),
        "title_menu_items": copy.deepcopy(BOOT_TITLE_ACTIONS),
        "error_codes": copy.deepcopy(BOOT_ERROR_CODES),
        "boot_system_data": {
            "defaults": {
                "has_played_boot_flow": False,
                "has_saved_language": False,
                "language_code": "",
                "has_game_save": False,
            },
            "save_mapping": {
                "has_played_boot_flow": "system.bootFlowPlayed",
                "has_saved_language": "inverse of system.noLanguageSelect",
                "language_code": "system.language",
                "has_game_save": "derived from presence of profile.sav; no system field",
            },
            "save_mapping_status": (
                "clean-room projection; BCS_SystemSaveGame reflects only SaveDataVersion "
                "and CultureName (b18 u4)"
            ),
        },
        "first_run_vs_subsequent_run": first_run_summary,
        "default_settings_summary": copy.deepcopy(analysis["default_settings_summary"]),
        "ps4_clean_room_checklist": checklist_corrected,
        "sequence_digest": sequence_digest,
        "open_questions": open_questions,
        "question_resolution": question_resolution,
        "cross_references": cross_references,
    }
    provenance = _make_provenance(
        repo_root,
        BOOT_SOURCES,
        [
            "Constants, language table, logo mapping, switches, events and asset IDs are mirrored from src/gameplay/boot_sequence.{h,cpp} (g06).",
            "logo_fallback_duration_seconds is confirmed from the T_PRERENDER_OP_* containers (b18); other timing values are synthetic/inferred defaults and are labelled as such.",
            "Confirmed notice text keys/strings, WB_Boot Start_INST timeline, logo media, WB_Title_Logo culture switch, save-system class reflection, window-title strings and engine media notes are copied from analysis/gameplay/boot_b18_evidence.json (b18).",
            "Open questions u1..u7 and evidence summaries are copied from analysis/gameplay/boot_sequence.json (b15); b18 resolution/narrowing status is recorded in question_resolution.",
            "fix01: show_splash/notice_auto_advance defaults, splash timings, first-run order narrative and PS4 checklist steps 5/9/10/11/17 are corrected from the observed original p49/a34 fresh-launch captures and p75 exe-derived flow (Language Select -> Legal Notice -> dark gap/white splash -> logo video -> Title).",
        ],
    )
    return _payload("boot_config", provenance, body)


# ---------------------------------------------------------------------------
# 4. save_schema
# ---------------------------------------------------------------------------

SAVE_SOURCES = [
    "analysis/gameplay/save_schema.json",
    "src/save/include/dg/save/dgrs.hpp",
    "src/save/include/dg/save/paths.hpp",
    "src/save/include/dg/save/game_user_settings.hpp",
    "src/save/include/dg/save/gameplay.hpp",
    "src/save/src/dgrs.cpp",
    "src/save/src/game_user_settings.cpp",
    "src/save/src/gameplay.cpp",
]

SAVE_CULTURES = [
    "en", "ja", "zh-Hans", "zh-Hant", "ko", "ru", "fr", "de",
    "es-ES", "es-419", "it", "pt-BR", "pl", "tr", "th",
]
SAVE_RESOLUTIONS = ["480p", "576p", "720p", "900p", "1080p", "1440p", "4K"]
SAVE_TEXT_SPEED_TYPES = ["Slow", "Normal", "Fast", "Maximum"]

SAVE_CAPS = {
    "max_id_entries": 1024,
    "max_id_length": 64,
    "max_assignments": 256,
    "max_timestamp_length": 64,
    "max_text_length": 128,
    "max_window_title_length": 256,
    "max_achievement_records": 256,
    "max_achievement_stats": 512,
    "max_gameplay_counter": 1000000000,
    "max_key_mapping_entries": 256,
    "max_key_field_length": 64,
}

PRINTABLE_PATTERN = "^[\\x20-\\x7e]*$"


def _field_string(key: str, default: str = "", max_length: int = 64, **extra: Any) -> dict[str, Any]:
    field = {
        "key": key,
        "type": "string",
        "default": default,
        "maxLength": max_length,
        "printable_ascii": True,
        "on_invalid": "cleared",
    }
    field.update(extra)
    return field


def _field_bool(key: str, default: bool, **extra: Any) -> dict[str, Any]:
    field = {"key": key, "type": "boolean", "default": default}
    field.update(extra)
    return field


def _field_int(key: str, default: int, minimum: int, maximum: int, **extra: Any) -> dict[str, Any]:
    field = {
        "key": key,
        "type": "integer",
        "default": default,
        "minimum": minimum,
        "maximum": maximum,
        "clamp": "integer clamp [%d, %d]" % (minimum, maximum),
    }
    field.update(extra)
    return field


def _field_number(
    key: str,
    default: float,
    minimum: float,
    maximum: float,
    **extra: Any,
) -> dict[str, Any]:
    field = {
        "key": key,
        "type": "number",
        "default": default,
        "minimum": minimum,
        "maximum": maximum,
        "clamp": "clamp finite [%s, %s]; non-finite -> %s" % (minimum, maximum, default),
    }
    field.update(extra)
    return field


def _field_enum(key: str, enum: list[str], default: str, **extra: Any) -> dict[str, Any]:
    field = {
        "key": key,
        "type": "enum",
        "enum": list(enum),
        "default": default,
        "on_invalid": default,
    }
    field.update(extra)
    return field


def _field_id_list(key: str) -> dict[str, Any]:
    return {
        "key": key,
        "type": "array",
        "default": [],
        "items": {
            "type": "string",
            "minLength": 1,
            "maxLength": 64,
            "printable_ascii": True,
        },
        "maxItems": 1024,
        "uniqueItems": True,
        "on_invalid": "drop invalid tokens and duplicates; cap at 1024",
    }


def _field_count_map(key: str) -> dict[str, Any]:
    return {
        "key": key,
        "type": "object",
        "default": {},
        "maxProperties": 1024,
        "propertyNames": {"minLength": 1, "maxLength": 64, "printable_ascii": True},
        "additionalProperties": {"type": "integer", "minimum": 0, "maximum": 1000000000},
        "on_invalid": "drop invalid keys; clamp counts [0, 1000000000]; cap 1024 entries",
    }


def _field_key_mappings() -> dict[str, Any]:
    return {
        "key": "keyMappings",
        "type": "array",
        "default": [],
        "maxItems": 256,
        "items": {
            "type": "object",
            "properties": {
                "fromKey": {"type": "string", "maxLength": 64},
                "keyA": {"type": "string", "maxLength": 64},
                "keyB": {"type": "string", "maxLength": 64},
            },
            "additionalProperties": False,
        },
        "on_invalid": "clear non-printable/oversize fields; drop all-empty entries; cap 256",
    }


def _field_key_swaps() -> dict[str, Any]:
    return {
        "key": "keySwaps",
        "type": "array",
        "default": [],
        "maxItems": 256,
        "items": {
            "type": "object",
            "properties": {
                "keyA": {"type": "string", "maxLength": 64},
                "keyB": {"type": "string", "maxLength": 64},
            },
            "additionalProperties": False,
        },
        "on_invalid": "clear non-printable/oversize fields; drop all-empty entries; cap 256",
    }


def _search_fields() -> list[dict[str, Any]]:
    id_token = {
        "type": "string",
        "minLength": 1,
        "maxLength": 64,
        "printable_ascii": True,
    }
    return [
        _field_bool("bInProgress", False),
        _field_bool("bWin", False),
        _field_number("playerAlcohol", 0.0, 0.0, 1000000000.0),
        _field_number("famAlcohol", 0.0, 0.0, 1000000000.0),
        _field_int("remainingSearchCount", 0, 0, 1000000000),
        _field_int("maxSearchCount", 0, 0, 1000000000),
        _field_string("lockDrink", "", 128),
        _field_bool("bResetGlassLocation", False),
        {
            "key": "soulAssignments",
            "type": "array",
            "default": [],
            "maxItems": 256,
            "items": {
                "type": "object",
                "properties": {"spotID": id_token, "soulID": id_token},
                "required": ["spotID", "soulID"],
                "additionalProperties": False,
            },
            "on_invalid": "clear invalid ids; drop entries with an empty id; cap 256",
        },
        _field_string("rabbitSpotName", "", 64),
        _field_bool("bRabbitFound", False),
        {
            "key": "rabbitAssignments",
            "type": "array",
            "default": [],
            "maxItems": 256,
            "items": {
                "type": "object",
                "properties": {
                    "spotName": id_token,
                    "memoID": id_token,
                    "bFaceDown": {"type": "boolean"},
                },
                "required": ["spotName", "memoID", "bFaceDown"],
                "additionalProperties": False,
            },
            "on_invalid": "clear invalid ids; drop entries with an empty id; cap 256",
        },
        _field_bool("bFamRoomDocumentsRead", False),
        _field_bool("bBarDrinkUsed", False),
    ]


def _default_payload_from_fields(schema_version: int, fields: list[dict[str, Any]]) -> dict[str, Any]:
    payload: dict[str, Any] = {"schemaVersion": schema_version}
    for field in fields:
        payload[field["key"]] = copy.deepcopy(field["default"])
    return payload


def build_save_schema(repo_root: Path) -> dict[str, Any]:
    _assert_tokens(
        repo_root,
        "src/save/include/dg/save/dgrs.hpp",
        [
            'constexpr const char* kDgrsMagic = "DGRS";',
            "constexpr uint16_t kDgrsEnvelopeVersion = 1;",
            "constexpr uint16_t kDgrsPayloadEncodingJson = 1;",
            "constexpr size_t kDgrsHeaderSize = 48;",
            "constexpr uint32_t kDgrsMaxPayloadBytes = 64u * 1024u * 1024u;",
        ],
    )
    _assert_tokens(
        repo_root,
        "src/save/include/dg/save/paths.hpp",
        [
            'constexpr const char* kPs4LegacySaveRoot = "/data/drunken-goddess-reflux";',
            'constexpr const char* kPs4DgrsSaveRoot = "/data/DGR-PS4";',
            'constexpr const char* kHostDefaultSaveRoot = "dg-savedata";',
        ],
    )
    _assert_tokens(
        repo_root,
        "src/save/include/dg/save/game_user_settings.hpp",
        [
            "constexpr int kLegacySettingsSchemaVersion = 1;",
            "constexpr int kGameUserSettingsSchemaVersion = 2;",
            "constexpr size_t kMaxKeyMappingEntries = 256;",
            "constexpr size_t kMaxKeyFieldLength = 64;",
        ],
    )
    _assert_tokens(
        repo_root,
        "src/save/include/dg/save/gameplay.hpp",
        [
            "constexpr int kProfileSchemaVersion = 2;",
            "constexpr int kChallengeSchemaVersion = 1;",
            "constexpr int kSystemSchemaVersion = 1;",
            "constexpr int kAchievementsSchemaVersion = 1;",
            "constexpr size_t kMaxIdEntries = 1024;",
            "constexpr size_t kMaxIdLength = 64;",
            "constexpr size_t kMaxAssignments = 256;",
            "constexpr size_t kMaxTimestampLength = 64;",
            "constexpr size_t kMaxTextLength = 128;",
            "constexpr size_t kMaxWindowTitleLength = 256;",
            "constexpr size_t kMaxAchievementRecords = 256;",
            "constexpr size_t kMaxAchievementStats = 512;",
            "constexpr int kMaxGameplayCounter = 1000000000;",
        ],
    )
    _assert_tokens(
        repo_root,
        "src/save/src/game_user_settings.cpp",
        [
            '"es-ES", "es-419", "it", "pt-BR", "pl", "tr", "th"};',
            '"480p", "576p", "720p", "900p", "1080p", "1440p", "4K"};',
            "clamp_int(s.sound_volume_master, 0, 100)",
            "clamp_finite(s.look_sensitivity_mouse, 0.1, 5.0, 1.0)",
            "clamp_finite(s.look_sensitivity_gamepad, 0.1, 5.0, 1.0)",
            "clamp_finite(s.search_field_of_view, 60.0, 120.0, 90.0)",
            "clamp_finite(s.search_move_speed_percent, 10.0, 200.0, 100.0)",
            "clamp_int(s.move_key_preset, 0, 1024)",
            "clamp_finite(s.dialogue_text_speed_scale, 0.5, 2.0, 1.0)",
            "clamp_int(s.frame_rate_index, 0, 64)",
            "clamp_int(s.window_mode_index, 0, 64)",
            "clamp_int(s.quality_index, 0, 3)",
            "clamp_int(s.resolution_size_x, 640, 7680)",
            "clamp_int(s.resolution_size_y, 360, 4320)",
            "clamp_int(s.preferred_fullscreen_mode, 0, 2)",
            "clamp_finite(s.frame_rate_limit, 0.0, 1000.0, 0.0)",
            "clamp_int(s.audio_quality_level, 0, 10)",
            "clamp_finite(s.last_cpu_benchmark_result, -1.0e9, 1.0e9, 0.0)",
            "clamp_finite(s.last_gpu_benchmark_result, -1.0e9, 1.0e9, 0.0)",
        ],
    )
    _assert_tokens(
        repo_root,
        "src/save/src/gameplay.cpp",
        [
            "clamp_int(save.clear_round_index, 0, kMaxGameplayCounter)",
            "clamp_int(save.one_night_count, 0, kMaxGameplayCounter)",
            "clamp_int(save.coins, 0, kMaxGameplayCounter)",
            "clamp_int(save.player_level, 0, kMaxGameplayCounter)",
            "clamp_int(save.total_xp, 0, kMaxGameplayCounter)",
            "clamp_finite(save.run_alcohol_consumed, 0.0, kMaxGameplayCounter, 0.0)",
            "clamp_int(save.max_started_internal_level, 0, kMaxGameplayCounter)",
            "clamp_int(save.battle_round, 0, kMaxGameplayCounter)",
            "clamp_int(save.bgm_game_level, 0, kMaxGameplayCounter)",
            "clamp_int(stat.value, -kMaxGameplayCounter, kMaxGameplayCounter)",
            "clamp_int(stat.pending_delta, -kMaxGameplayCounter, kMaxGameplayCounter)",
            "clamp_int(save.game_level, 0, kMaxGameplayCounter)",
            "clamp_int(save.level_win_count, 0, kMaxGameplayCounter)",
            "sanitize_count_map(save.skill_item_ranks);",
            "sanitize_count_map(save.seen_skill_ranks);",
            "codec.register_migration(1, &migrate_profile_v1_to_v2);",
        ],
    )
    _assert_tokens(
        repo_root,
        "src/save/src/dgrs.cpp",
        [
            'out.append(kDgrsMagic, 4);',
            "append_u16_le(out, kDgrsEnvelopeVersion);",
            "append_u16_le(out, kDgrsPayloadEncodingJson);",
            "append_u32_le(out, static_cast<uint32_t>(body.size()));",
            "append_u32_le(out, crc);",
        ],
    )

    analysis = _read_json(repo_root, "analysis/gameplay/save_schema.json")

    # ---- GameUserSettings v2 (36 serialized keys) ----
    user_fields: list[dict[str, Any]] = [
        _field_enum("textSpeedType", SAVE_TEXT_SPEED_TYPES, "Normal"),
        _field_int("soundVolumeMaster", 100, 0, 100),
        _field_int("soundVolumeBGM", 100, 0, 100),
        _field_int("soundVolumeSE", 100, 0, 100),
        _field_int("soundVolumeVoice", 100, 0, 100),
        _field_number("lookSensitivityMouse", 1.0, 0.1, 5.0),
        _field_number("lookSensitivityGamepad", 1.0, 0.1, 5.0),
        _field_bool("bSpecialScreenEffect", True),
        _field_number("searchFieldOfView", 90.0, 60.0, 120.0),
        _field_number("searchMoveSpeedPercent", 100.0, 10.0, 200.0),
        _field_bool("bInvertLookYMouse", False),
        _field_bool("bInvertLookYGamepad", False),
        _field_int("moveKeyPreset", 0, 0, 1024),
        _field_enum("borderlessRenderResolution", SAVE_RESOLUTIONS, "1080p"),
        _field_number("dialogueTextSpeedScale", 1.0, 0.5, 2.0),
        _field_bool("bDialogueIgnoreUserTextSpeed", False),
        _field_bool("bBacchusDefaultsApplied", False),
        _field_bool("bMoveKeyPresetInitialized", False),
        _field_key_mappings(),
        _field_key_swaps(),
        _field_bool("autoSelectLayoutKeys", False),
        _field_int("frameRateIndex", 0, 0, 64),
        _field_int("windowModeIndex", 0, 0, 64),
        _field_int("qualityIndex", 0, 0, 3),
        _field_int("resolutionSizeX", 1920, 640, 7680),
        _field_int("resolutionSizeY", 1080, 360, 4320),
        _field_int("lastUserConfirmedResolutionSizeX", 1920, 640, 7680),
        _field_int("lastUserConfirmedResolutionSizeY", 1080, 360, 4320),
        _field_int("preferredFullscreenMode", 0, 0, 2),
        _field_number("frameRateLimit", 0.0, 0.0, 1000.0),
        _field_bool("bUseVSync", True),
        _field_int("audioQualityLevel", 0, 0, 10),
        _field_bool("bUseDynamicResolution", False),
        _field_number("lastCPUBenchmarkResult", 0.0, -1.0e9, 1.0e9),
        _field_number("lastGPUBenchmarkResult", 0.0, -1.0e9, 1.0e9),
        _field_enum("language", SAVE_CULTURES, "en"),
    ]
    if len(user_fields) != 36:
        raise CompileError(f"expected 36 GameUserSettings fields, got {len(user_fields)}")

    # ---- Profile v2 (36 top-level serialized keys, search has 14 nested keys) ----
    search_fields = _search_fields()
    search_default = {f["key"]: copy.deepcopy(f["default"]) for f in search_fields}
    profile_fields: list[dict[str, Any]] = [
        _field_string("lastSavedTime", "", 64),
        _field_int("clearRoundIndex", 0, 0, 1000000000),
        _field_id_list("unlockedDrinkIDs"),
        _field_id_list("currentSkillItemIDs"),
        _field_id_list("achievedEndingIDs"),
        _field_id_list("endingIDsReachedThisRun"),
        _field_id_list("acquiredTipIDs"),
        _field_id_list("readTipIDs"),
        _field_id_list("seenPaintingIDs"),
        _field_id_list("ownedKeyItemIDs"),
        _field_id_list("everAcquiredKeyItemIDs"),
        _field_id_list("pendingNextRoundSoulIDs"),
        _field_id_list("recentAcquiredSoulIDs"),
        _field_count_map("acquiredSoulCounts"),
        _field_count_map("eachRoundWinCounts"),
        {
            "key": "search",
            "type": "object",
            "default": search_default,
            "fields": search_fields,
            "additionalProperties": False,
            "on_invalid": "missing search or fields -> defaults/sanitization",
        },
        _field_bool("bHasSeenFamRuleSuggest", False),
        _field_bool("bHasSeenDrinkDeckHelp", False),
        _field_bool("bHasSeenFirstPlayHelp", False),
        _field_bool("bHasSeenLevelHelp", False),
        _field_bool("bHasSeenFamTrickHelp", False),
        _field_bool("bHasAcquiredRabbitMemo", False),
        _field_bool("bHasPressedChallengeButton", False),
        _field_int("oneNightCount", 0, 0, 1000000000),
        _field_int("coins", 0, 0, 1000000000),
        _field_int("playerLevel", 0, 0, 1000000000),
        _field_int("totalXP", 0, 0, 1000000000),
        _field_number("runAlcoholConsumed", 0.0, 0.0, 1000000000.0),
        # b20 native-reflection confirmed BCS_SaveGame fields (schema v2).
        _field_int("gameLevel", 0, 0, 1000000000),
        _field_int("levelWinCount", 0, 0, 1000000000),
        _field_count_map("skillItemRanks"),
        _field_count_map("seenSkillRanks"),
        _field_bool("bHasWonAgainstFam", False),
        _field_bool("bBarDrinkBonusPending", False),
        _field_bool("bFamRoomMorningTalkPending", False),
        _field_bool("bFamInRoom", False),
    ]
    if len(profile_fields) != 36:
        raise CompileError(f"expected 36 profile fields, got {len(profile_fields)}")

    challenge_fields = [
        _field_string("lastSavedTime", "", 64),
        _field_int("maxStartedInternalLevel", 0, 0, 1000000000),
        _field_int("battleRound", 0, 0, 1000000000),
        _field_bool("battleUsesLevel4", False),
        _field_int("bgmGameLevel", 0, 0, 1000000000),
    ]
    system_fields = [
        _field_enum("language", [""] + SAVE_CULTURES, ""),
        _field_bool("noLanguageSelect", True),
        _field_bool("bootFlowPlayed", False),
        _field_string("lastWindowTitle", "", 256),
    ]
    achievements_fields = [
        {
            "key": "records",
            "type": "object",
            "default": {},
            "maxProperties": 256,
            "propertyNames": {"minLength": 1, "maxLength": 64, "printable_ascii": True},
            "additionalProperties": {
                "type": "object",
                "properties": {
                    "unlocked": {"type": "boolean", "default": False},
                    "unlockedAtUtc": {"type": "string", "default": "", "maxLength": 64},
                    "pending": {"type": "boolean", "default": False},
                },
                "required": ["unlocked", "unlockedAtUtc", "pending"],
                "additionalProperties": False,
            },
            "item_default": {"unlocked": False, "unlockedAtUtc": "", "pending": False},
            "on_invalid": "drop invalid ids; clear invalid timestamps; cap 256 records",
        },
        {
            "key": "stats",
            "type": "object",
            "default": {},
            "maxProperties": 512,
            "propertyNames": {"minLength": 1, "maxLength": 64, "printable_ascii": True},
            "additionalProperties": {
                "type": "object",
                "properties": {
                    "value": {"type": "integer", "default": 0, "minimum": -1000000000, "maximum": 1000000000},
                    "pendingDelta": {"type": "integer", "default": 0, "minimum": -1000000000, "maximum": 1000000000},
                },
                "required": ["value", "pendingDelta"],
                "additionalProperties": False,
            },
            "item_default": {"value": 0, "pendingDelta": 0},
            "on_invalid": "drop invalid ids; clamp values to [-1000000000, 1000000000]; cap 512 stats",
        },
    ]

    schemas = {
        "user_settings": {
            "kind": "settings",
            "schema_version": 2,
            "legacy_schema_version": 1,
            "schema_version_field": "schemaVersion",
            "schema_version_injected_by": "DgrsCodec::encode",
            "fields": user_fields,
            "default_payload": _default_payload_from_fields(2, user_fields),
            "field_groups": {
                "bcs_confirmed_names": [
                    "textSpeedType", "soundVolumeMaster", "soundVolumeBGM", "soundVolumeSE",
                    "soundVolumeVoice", "lookSensitivityMouse", "lookSensitivityGamepad",
                    "bSpecialScreenEffect", "searchFieldOfView", "searchMoveSpeedPercent",
                    "bInvertLookYMouse", "bInvertLookYGamepad", "moveKeyPreset",
                    "borderlessRenderResolution", "dialogueTextSpeedScale",
                    "bDialogueIgnoreUserTextSpeed", "bBacchusDefaultsApplied",
                    "bMoveKeyPresetInitialized", "keyMappings", "keySwaps",
                    "autoSelectLayoutKeys",
                ],
                "bcs_inferred_names": ["frameRateIndex", "windowModeIndex", "qualityIndex"],
                "engine_base_fields": [
                    "resolutionSizeX", "resolutionSizeY", "lastUserConfirmedResolutionSizeX",
                    "lastUserConfirmedResolutionSizeY", "preferredFullscreenMode",
                    "frameRateLimit", "bUseVSync", "audioQualityLevel",
                    "bUseDynamicResolution", "lastCPUBenchmarkResult",
                    "lastGPUBenchmarkResult",
                ],
                "language_mirror": ["language"],
            },
            "provenance_note": (
                "Field names trace to b08 original-build evidence; native UPROPERTY types, "
                "ranges and defaults are clean-room choices (some marked guessed in b08). "
                "Not compatible with original GameUserSettings.ini."
            ),
        },
        "profile": {
            "kind": "profile",
            "schema_version": 2,
            "schema_version_field": "schemaVersion",
            "schema_version_injected_by": "DgrsCodec::encode",
            "fields": profile_fields,
            "search_fields": search_fields,
            "default_payload": _default_payload_from_fields(2, profile_fields),
            "provenance_note": (
                "SearchState field tokens confirmed by b08; spotID/soulID/spotName/memoID "
                "types are hypothesized candidates and stored as canonical id tokens. "
                "Schema v2 adds the 8 b20 native-reflection confirmed BCS_SaveGame fields "
                "(gameLevel, levelWinCount, skillItemRanks, seenSkillRanks, "
                "bHasWonAgainstFam, bBarDrinkBonusPending, bFamRoomMorningTalkPending, "
                "bFamInRoom) with a registered v1->v2 migration; top-level types/defaults "
                "remain clean-room."
            ),
        },
        "challenge": {
            "kind": "challenge",
            "schema_version": 1,
            "schema_version_field": "schemaVersion",
            "schema_version_injected_by": "DgrsCodec::encode",
            "fields": challenge_fields,
            "default_payload": _default_payload_from_fields(1, challenge_fields),
            "provenance_note": "Challenge field names from b08; clean-room types/defaults.",
        },
        "system": {
            "kind": "system",
            "schema_version": 1,
            "schema_version_field": "schemaVersion",
            "schema_version_injected_by": "DgrsCodec::encode",
            "fields": system_fields,
            "default_payload": _default_payload_from_fields(1, system_fields),
            "provenance_note": (
                "BCS_SystemSaveGame layout unresolved; language and boot-flow storage are "
                "clean-room fields keyed to boot_sequence BootSystemData."
            ),
        },
        "achievements": {
            "kind": "achievements",
            "schema_version": 1,
            "schema_version_field": "schemaVersion",
            "schema_version_injected_by": "DgrsCodec::encode",
            "fields": achievements_fields,
            "default_payload": _default_payload_from_fields(1, achievements_fields),
            "provenance_note": (
                "BCS_AchievementRecord/StatRecord field set unresolved; clean-room records/stats "
                "maps use observed tokens (UnlockedAtUtc, bPending, PendingDelta)."
            ),
        },
    }

    cross_references = {
        "user_settings_fields": [f["key"] for f in user_fields],
        "profile_fields": [f["key"] for f in profile_fields],
        "profile_search_fields": [f["key"] for f in search_fields],
        "challenge_fields": [f["key"] for f in challenge_fields],
        "system_fields": [f["key"] for f in system_fields],
        "achievements_fields": ["records", "stats"],
        "cultures": copy.deepcopy(SAVE_CULTURES),
        "resolutions": copy.deepcopy(SAVE_RESOLUTIONS),
        "text_speed_types": copy.deepcopy(SAVE_TEXT_SPEED_TYPES),
        "counts": {
            "user_settings_fields": len(user_fields),
            "profile_fields": len(profile_fields),
            "profile_search_fields": len(search_fields),
            "challenge_fields": len(challenge_fields),
            "system_fields": len(system_fields),
            "achievements_fields": len(achievements_fields),
            "cultures": len(SAVE_CULTURES),
            "resolutions": len(SAVE_RESOLUTIONS),
            "text_speed_types": len(SAVE_TEXT_SPEED_TYPES),
        },
        "checks": {
            "user_settings_keys_unique": len({f["key"] for f in user_fields}) == len(user_fields),
            "profile_keys_unique": len({f["key"] for f in profile_fields}) == len(profile_fields),
            "search_keys_unique": len({f["key"] for f in search_fields}) == len(search_fields),
            "default_payloads_match_fields": all(
                list(section["default_payload"].keys()) and
                set(section["default_payload"].keys())
                == {"schemaVersion"} | {f["key"] for f in section["fields"]}
                for section in schemas.values()
            ),
        },
    }
    if not all(cross_references["checks"].values()):
        raise CompileError(f"save schema cross-reference failure: {cross_references['checks']}")

    body = {
        "format_compatibility": {
            "clean_room_only": True,
            "compatible_with_original_saves": False,
            "note": (
                "DGRS and the JSON payloads are clean-room choices framed by this repository; "
                "they are NOT compatible with original UE save files."
            ),
        },
        "dgrs_envelope": {
            "magic": "DGRS",
            "magic_hex": "44475253",
            "envelope_version": 1,
            "payload_encoding_json": 1,
            "header_size": 48,
            "max_payload_bytes": 67108864,
            "endianness": "little-endian",
            "header_layout": [
                {"field": "magic", "offset": 0, "size": 4, "type": "ascii bytes", "value": "DGRS"},
                {"field": "envelope_version", "offset": 4, "size": 2, "type": "uint16 LE", "value": 1},
                {"field": "payload_encoding", "offset": 6, "size": 2, "type": "uint16 LE", "value": 1},
                {"field": "payload_length", "offset": 8, "size": 4, "type": "uint32 LE"},
                {"field": "payload_crc32", "offset": 12, "size": 4, "type": "uint32 LE"},
                {"field": "payload_sha256", "offset": 16, "size": 32, "type": "bytes"},
            ],
            "payload": "UTF-8 JSON object; DgrsCodec injects top-level integer schemaVersion",
            "crc32": "CRC-32/ISO-HDLC (polynomial 0xEDB88320, reflected, init/final 0xFFFFFFFF)",
            "sha256": "SHA-256 (FIPS 180-4) over payload bytes",
        },
        "paths": {
            "ps4_root": "/data/DGR-PS4",
            "ps4_legacy_root": "/data/drunken-goddess-reflux",
            "host_root": "dg-savedata",
            "env_override": "DG_SAVE_DIR",
            "dgrs_files": {
                "profile": "save/profile.sav",
                "challenge": "save/challenge.sav",
                "system": "save/system.sav",
                "settings": "config/settings.sav",
                "achievements": "config/achievements.sav",
                "benchmark_marker": "config/benchmark_in_progress.txt",
            },
            "legacy_files": {
                "settings": "settings.json",
                "slot": "saves/slot_<n>.json",
            },
            "status": "proposed clean-room layout; PS4 root not yet verified on hardware",
        },
        "schemas": schemas,
        "enums": {
            "cultures": copy.deepcopy(SAVE_CULTURES),
            "resolutions": copy.deepcopy(SAVE_RESOLUTIONS),
            "text_speed_types": copy.deepcopy(SAVE_TEXT_SPEED_TYPES),
        },
        "caps": copy.deepcopy(SAVE_CAPS),
        "migrations": {
            "settings_legacy_v1_to_v2": {
                "codec_kind": "settings",
                "from_version": 1,
                "to_version": 2,
                "trigger": "legacy d09 FNV JSON settings envelope found at settings.sav path",
                "volume_mapping": "clamp legacy [0,1] volume to [0,1], then lround(value*100) -> 0..100 (non-finite -> 100)",
                "text_speed_mapping": {
                    "scale_lt_0.75": "Slow",
                    "scale_0.75_to_1.25": "Normal",
                    "scale_gt_1.25_to_1.75": "Fast",
                    "scale_gt_1.75": "Maximum",
                    "non_finite": "Normal",
                    "dialogueTextSpeedScale": "copied from legacy language.text_speed",
                },
                "dropped_legacy_fields": [
                    "muted", "brightness", "ui_scale", "vibration", "layout", "remaps", "subtitles",
                ],
                "post_migration": "legacy bytes rotated to <path>.bak (when backups enabled); primary rewritten as DGRS",
            },
            "profile_v1_to_v2": {
                "codec_kind": "profile",
                "from_version": 1,
                "to_version": 2,
                "trigger": "DgrsCodec profile decode sees schemaVersion 1 and invokes registered migrate_profile_v1_to_v2",
                "added_fields": {
                    "gameLevel": 0,
                    "levelWinCount": 0,
                    "skillItemRanks": {},
                    "seenSkillRanks": {},
                    "bHasWonAgainstFam": False,
                    "bBarDrinkBonusPending": False,
                    "bFamRoomMorningTalkPending": False,
                    "bFamInRoom": False,
                },
                "preserved_fields": "all 28 existing r04 profile fields including nested search are preserved",
                "invalid_payload": "MigrationFailed; invalid v1 payloads are not silently defaulted",
                "post_migration": "v2 JSON shape is re-emitted with defaults for missing added fields and DgrsCodec stamps schemaVersion=2",
            },
            "newer_versions": "refuse to overwrite; leave files byte-identical and surface UnsupportedNewerVersion",
        },
        "evidence_unknowns": copy.deepcopy(analysis["unknowns"]),
        "source_policy": analysis["source_policy"],
        "original_storage_plan_status": analysis["ps4_storage_plan"]["status"],
        "cross_references": cross_references,
    }
    provenance = _make_provenance(
        repo_root,
        SAVE_SOURCES,
        [
            "Schema/defaults are clean-room and mirrored from src/save/**; field names trace to b08 analysis/gameplay/save_schema.json.",
            "Profile schema v2 mirrors b20's merged 36-field ProfileSave, 8 new BCS_SaveGame fields and registered v1->v2 migration.",
            "Original UE save containers are not decoded or supported; DGRS is a new clean-room format.",
            "Ranges/defaults marked guessed in b08 remain clean-room choices, not extracted values.",
        ],
    )
    return _payload("save_schema", provenance, body)


# ---------------------------------------------------------------------------
# 5. replay_version
# ---------------------------------------------------------------------------

REPLAY_SOURCES = [
    "src/replay/include/dg/replay/replay_types.hpp",
    "src/replay/include/dg/replay/replay_codec.hpp",
    "src/replay/src/replay_types.cpp",
    "src/replay/src/replay_codec.cpp",
    "src/input/mappings.hpp",
    "src/input/actions.cpp",
    "src/input/steaminput_manifest_generated.hpp",
    "CMakeLists.txt",
    "docs/replay_format.md",
]

REPLAY_LOGICAL_ACTION_NAMES = [
    "Up", "Down", "Left", "Right", "Confirm", "Cancel", "Menu",
    "TabLeft", "TabRight", "CameraStick", "MoveStick",
]

REPLAY_EVENT_KINDS = [
    {
        "id": 1,
        "enum": "RawKeyboard",
        "json_kind": "keyboard",
        "binary_payload_fields": [{"name": "keyboard_bits", "type": "u64"}],
        "json_fields": ["bits"],
    },
    {
        "id": 2,
        "enum": "RawGamepad",
        "json_kind": "gamepad",
        "binary_payload_fields": [
            {"name": "buttons", "type": "u32"},
            {"name": "lx", "type": "f32"},
            {"name": "ly", "type": "f32"},
            {"name": "rx", "type": "f32"},
            {"name": "ry", "type": "f32"},
            {"name": "lt", "type": "f32"},
            {"name": "rt", "type": "f32"},
            {"name": "connected", "type": "u8"},
        ],
        "json_fields": ["buttons", "lx", "ly", "rx", "ry", "lt", "rt", "connected"],
    },
    {
        "id": 3,
        "enum": "ActionSet",
        "json_kind": "action_set",
        "binary_payload_fields": [{"name": "action_set", "type": "u8"}],
        "json_fields": ["set"],
    },
    {
        "id": 4,
        "enum": "LogicalAction",
        "json_kind": "logical",
        "binary_payload_fields": [
            {"name": "logical_action", "type": "u8"},
            {"name": "action_set", "type": "u8"},
            {"name": "flags", "type": "u8"},
            {"name": "held_frames", "type": "u32"},
            {"name": "x", "type": "f32"},
            {"name": "y", "type": "f32"},
            {"name": "magnitude", "type": "f32"},
        ],
        "json_fields": [
            "action", "set", "held", "just_pressed", "just_released", "repeated",
            "held_frames", "x", "y", "magnitude",
        ],
    },
    {
        "id": 5,
        "enum": "CoreEvent",
        "json_kind": "core_event",
        "binary_payload_fields": [
            {"name": "type", "type": "u32"},
            {"name": "payload_size", "type": "u8"},
            {"name": "payload", "type": "bytes[payload_size]"},
        ],
        "json_fields": ["type", "payload"],
    },
]


def build_replay_version(repo_root: Path) -> dict[str, Any]:
    _assert_tokens(
        repo_root,
        "src/replay/include/dg/replay/replay_types.hpp",
        [
            "inline constexpr std::uint16_t kReplayFormatVersion = 1;",
            "inline constexpr std::size_t kMaxScenarioLength = 128;",
            "inline constexpr std::size_t kMaxFrames = 1000000;",
            "inline constexpr std::size_t kMaxEventsPerFrame = 4096;",
            'std::string scenario = "default";',
            "double fixed_dt = 1.0 / 60.0;",
            "std::uint32_t max_fixed_steps_per_frame = 8;",
            "double max_frame_dt = 0.25;",
            "bool stop_on_empty_stack = true;",
        ],
    )
    _assert_tokens(
        repo_root,
        "src/replay/src/replay_codec.cpp",
        [
            "constexpr char kBinaryMagic[4] = {'D', 'G', 'R', 'P'};",
            "constexpr std::uint8_t kBinaryEndMagic[8] = {'D', 'G', 'R', 'P', 'E', 'N', 'D', 0};",
            r'out += "{\"format\":\"dg-replay\",\"version\":";',
        ],
    )
    _assert_tokens(
        repo_root,
        "src/replay/src/replay_types.cpp",
        [
            'return "keyboard";',
            'return "gamepad";',
            'return "action_set";',
            'return "logical";',
            'return "core_event";',
        ],
    )
    _assert_tokens(
        repo_root,
        "src/input/mappings.hpp",
        [
            "float stick_deadzone = 0.20f;",
            "float stick_outer_deadzone = 0.95f;",
            "float stick_as_dpad_threshold = 0.50f;",
            "float trigger_deadzone = 0.10f;",
            "std::uint32_t repeat_delay_frames = 12;",
            "std::uint32_t repeat_interval_frames = 4;",
        ],
    )
    _assert_tokens(
        repo_root,
        "src/input/actions.cpp",
        ['case LogicalAction::%s: return "%s";' % (name, name) for name in REPLAY_LOGICAL_ACTION_NAMES],
    )
    _assert_tokens(
        repo_root,
        "src/input/steaminput_manifest_generated.hpp",
        [
            '{"GameControls", "#Set_Game", "Game"',
            '{"SearchControls", "#Set_Search", "Exploration"',
        ],
    )
    cmake_text = (repo_root / "CMakeLists.txt").read_text(encoding="utf-8")
    match = re.search(
        r"project\(\s*drunken_goddess\s+VERSION\s+([0-9]+\.[0-9]+\.[0-9]+)\s",
        cmake_text,
    )
    if match is None:
        raise CompileError("CMakeLists.txt: cannot parse project(drunken_goddess VERSION x.y.z)")
    project_version = match.group(1)

    # Cross-check against compiled input payload sources for consistency.
    pm = _read_json(repo_root, "analysis/input/ps4_mapping.json")
    action_set_names = [s["name"] for s in pm["action_sets"]]

    header_defaults = {
        "scenario": "default",
        "fixed_dt": 1.0 / 60.0,
        "max_fixed_steps_per_frame": 8,
        "max_frame_dt": 0.25,
        "stop_on_empty_stack": True,
        "expected_trace_hash": "",
        "input_config": copy.deepcopy(INPUT_CONFIG_DEFAULTS),
    }

    binary_format = {
        "extension": ".dgrp",
        "magic_ascii": "DGRP",
        "magic_hex": "44475250",
        "end_magic_ascii_prefix": "DGRPEND",
        "end_magic_nul_terminated": True,
        "end_magic_hex": "44475250454e4400",
        "end_magic_bytes": 8,
        "format_version": 1,
        "reserved": 0,
        "endianness": "little-endian",
        "string_encoding": "u16 byte length followed by bytes (no NUL)",
        "float_encoding": "raw IEEE-754 bit pattern (f32/f64)",
        "header_fields": [
            {"name": "magic", "type": "bytes[4]", "offset": 0, "value": "DGRP"},
            {"name": "format_version", "type": "u16", "offset": 4, "value": 1},
            {"name": "reserved", "type": "u16", "offset": 6, "value": 0},
            {"name": "scenario", "type": "str"},
            {"name": "fixed_dt", "type": "f64"},
            {"name": "max_fixed_steps_per_frame", "type": "u32"},
            {"name": "max_frame_dt", "type": "f64"},
            {"name": "stop_on_empty_stack", "type": "u8", "values": [0, 1]},
            {"name": "stick_deadzone", "type": "f32"},
            {"name": "stick_outer_deadzone", "type": "f32"},
            {"name": "stick_as_dpad_threshold", "type": "f32"},
            {"name": "trigger_deadzone", "type": "f32"},
            {"name": "repeat_delay_frames", "type": "u32"},
            {"name": "repeat_interval_frames", "type": "u32"},
            {"name": "expected_trace_hash", "type": "str"},
            {"name": "frame_count", "type": "u32"},
            {"name": "body_size", "type": "u32"},
            {"name": "body_crc32", "type": "u32"},
        ],
        "frame_fields": [
            {"name": "timestamp_ns", "type": "u64"},
            {"name": "real_dt", "type": "f64"},
            {"name": "flags", "type": "u8", "bits": "bit0=paused; bits1..7 must be 0"},
            {"name": "event_count", "type": "u16", "maximum": 4096},
            {"name": "events", "type": "event[event_count]"},
        ],
        "event_prefix_fields": [
            {"name": "timestamp_ns", "type": "u64"},
            {"name": "kind", "type": "u8", "values": [1, 2, 3, 4, 5]},
        ],
        "trailer_fields": [
            {"name": "body", "type": "bytes[body_size]"},
            {"name": "end_marker", "type": "bytes[8]", "hex": "44475250454e4400"},
        ],
        "body_crc32": "standard CRC-32 (polynomial 0xEDB88320) over body bytes only",
    }
    json_format = {
        "format_string": "dg-replay",
        "version": 1,
        "root_keys": ["format", "version", "scenario", "config", "expected_trace_hash", "frames"],
        "config_keys": [
            "fixed_dt", "max_fixed_steps_per_frame", "max_frame_dt",
            "stop_on_empty_stack", "input",
        ],
        "input_keys": [
            "stick_deadzone", "stick_outer_deadzone", "stick_as_dpad_threshold",
            "trigger_deadzone", "repeat_delay_frames", "repeat_interval_frames",
        ],
        "frame_keys": ["t_ns", "real_dt", "paused", "events"],
        "event_common_keys": ["t_ns", "kind"],
        "event_kind_fields": {
            kind["json_kind"]: list(kind["json_fields"]) for kind in REPLAY_EVENT_KINDS
        },
        "key_order_fixed": True,
        "unknown_or_missing_keys_rejected": True,
        "duplicate_keys_rejected": True,
        "float_format": "%.9g",
        "double_format": "%.17g",
        "core_event_payload": "lowercase hex, even length, at most 64 hex chars (32 bytes)",
    }

    cross_references = {
        "action_set_names": action_set_names,
        "logical_action_names": copy.deepcopy(REPLAY_LOGICAL_ACTION_NAMES),
        "input_payload_file": DATASET_SPECS["input_map"]["payload_file"],
        "counts": {
            "event_kinds": len(REPLAY_EVENT_KINDS),
            "action_sets": len(action_set_names),
            "logical_actions": len(REPLAY_LOGICAL_ACTION_NAMES),
            "header_fields": len(binary_format["header_fields"]),
            "json_root_keys": len(json_format["root_keys"]),
        },
        "checks": {
            "action_sets_match_input_manifest": set(action_set_names)
            == {"GameControls", "SearchControls"},
            "event_kind_ids_dense_1_to_5": [k["id"] for k in REPLAY_EVENT_KINDS] == [1, 2, 3, 4, 5],
            "event_json_kinds_unique": len({k["json_kind"] for k in REPLAY_EVENT_KINDS}) == 5,
            "binary_magic_matches_hex": binary_format["magic_ascii"].encode("ascii").hex()
            == binary_format["magic_hex"],
            "binary_end_magic_matches_hex": (
                b"DGRPEND\x00".hex() == binary_format["end_magic_hex"]
            ),
        },
    }
    if not all(cross_references["checks"].values()):
        raise CompileError(f"replay version cross-reference failure: {cross_references['checks']}")

    body = {
        "project": {
            "name": "drunken_goddess",
            "version": project_version,
            "version_source": "CMakeLists.txt project(drunken_goddess VERSION ...)",
        },
        "replay_format_version": 1,
        "formats": {"binary": binary_format, "json": json_format},
        "limits": {
            "max_scenario_length": 128,
            "max_frames": 1000000,
            "max_events_per_frame": 4096,
        },
        "header_defaults": header_defaults,
        "input_config_defaults": copy.deepcopy(INPUT_CONFIG_DEFAULTS),
        "input_config_defaults_note": (
            "InputConfig f32 defaults from src/input/mappings.hpp; canonical JSON %.9g "
            "serialization prints stick_deadzone=0.200000003, stick_outer_deadzone=0.949999988, "
            "stick_as_dpad_threshold=0.5, trigger_deadzone=0.100000001"
        ),
        "event_kinds": copy.deepcopy(REPLAY_EVENT_KINDS),
        "validation_rules": {
            "scenario": {"max_bytes": 128, "charset": "[A-Za-z0-9_.:/-]"},
            "fixed_dt": {"exclusive_minimum": 0.0, "maximum": 10.0, "finite": True},
            "max_fixed_steps_per_frame": {"minimum": 1, "maximum": 1024},
            "max_frame_dt": {"minimum": 0.0, "maximum": 60.0, "finite": True},
            "real_dt": {"minimum": 0.0, "maximum": 3600.0, "finite": True},
            "input_config": {
                "deadzone_minimum": 0.0,
                "deadzone_maximum": 1.0,
                "repeat_frames_maximum": 1000000,
            },
            "expected_trace_hash": "empty or exactly 64 lowercase hex characters",
            "frames": "at most 1000000 frames, at most 4096 events per frame",
            "timestamps": "frame timestamps non-decreasing; event timestamps >= frame timestamp and non-decreasing",
            "raw_keyboard": "bits masked to input::kKeyCount keys",
            "raw_gamepad": "defined button bits only; axes finite in [-1,1] (small float tolerance); triggers in [0,1]",
            "logical_action": "ids/sets within enums; x,y in [-1.001,1.001]; magnitude in [0,2]; held_frames <= 1000000000",
            "core_event": "type != 0; payload <= 32 bytes",
        },
        "trace": {
            "hash": "lowercase SHA-256 of complete canonical trace text including trailing newline after END",
            "header_line": "trace=1 format=1 scenario=<name> fixed_dt=<hex64> max_steps=<n> max_frame_dt=<hex64> stop_on_empty=<0/1> dz=<f32>:<f32>:<f32>:<f32> repeat=<delay>:<interval>",
            "line_types": ["HDR", "FB", "IN", "LOG", "EVT", "TXN", "RND", "FE", "END"],
            "float_encoding": "big-endian-style lowercase hex of IEEE-754 bits (16 hex digits for double, 8 for float)",
        },
        "cross_references": cross_references,
    }
    provenance = _make_provenance(
        repo_root,
        REPLAY_SOURCES,
        [
            "Constants and layouts mirrored from src/replay/** and docs/replay_format.md (r07).",
            "Project version is parsed from the root CMakeLists.txt project() declaration.",
            "Action set and logical action names mirror src/input generated manifest and actions.cpp.",
        ],
    )
    return _payload("replay_version", provenance, body)


# ---------------------------------------------------------------------------
# Schemas, index, fragment, compile driver
# ---------------------------------------------------------------------------

BUILDERS = {
    "input_map": build_input_map,
    "audio_cues": build_audio_cues,
    "boot_config": build_boot_config,
    "save_schema": build_save_schema,
    "replay_version": build_replay_version,
}


def load_schema(repo_root: Path, dataset: str) -> dict[str, Any]:
    rel = DATASET_SPECS[dataset]["schema_file"]
    path = repo_root / rel
    if not path.is_file():
        raise CompileError(f"missing canonical schema: {rel}")
    return json.loads(path.read_text(encoding="utf-8"))


def validate_payload(repo_root: Path, dataset: str, payload: dict[str, Any]) -> None:
    schema = load_schema(repo_root, dataset)
    errors = validate_schema(payload, schema)
    if errors:
        head = "\n  ".join(errors[:12])
        raise SchemaValidationError(
            f"{dataset}: payload failed {DATASET_SPECS[dataset]['schema_file']} "
            f"({len(errors)} errors):\n  {head}"
        )


def build_index(payloads: dict[str, dict[str, Any]], serialized: dict[str, bytes]) -> dict[str, Any]:
    datasets: list[dict[str, Any]] = []
    source_union: dict[str, dict[str, Any]] = {}
    for dataset in DATASET_ORDER:
        spec = DATASET_SPECS[dataset]
        data = serialized[dataset]
        datasets.append(
            {
                "dataset": dataset,
                "schema": spec["schema_id"],
                "schema_file": spec["schema_file"],
                "payload_file": spec["payload_file"],
                "asset_path": spec["asset_path"],
                "residency": spec["residency"],
                "priority": spec["priority"],
                "bytes": len(data),
                "sha256": sha256_bytes(data),
            }
        )
        for ref in payloads[dataset]["provenance"]["sources"]:
            source_union[ref["path"]] = {
                "path": ref["path"],
                "bytes": ref["bytes"],
                "sha256": ref["sha256"],
            }
    return {
        "schema": "dg.config.index/1",
        "generator": GENERATOR,
        "generator_version": GENERATOR_VERSION,
        "fragment": FRAGMENT_FILE,
        "build": {
            "deterministic": True,
            "serialization": "UTF-8 JSON, sorted keys, 2-space indent, LF + trailing newline",
            "schema_validated": True,
            "embeds_original_game_files": False,
        },
        "datasets": datasets,
        "sources": [source_union[k] for k in sorted(source_union)],
    }


def build_fragment(serialized: dict[str, bytes]) -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    for dataset in DATASET_ORDER:
        spec = DATASET_SPECS[dataset]
        data = serialized[dataset]
        entries.append(
            {
                "path": spec["asset_path"],
                "type": "data",
                "format": "json",
                "source": spec["payload_file"],
                "residency": spec["residency"],
                "priority": spec["priority"],
                "meta": {
                    "dataset": dataset,
                    "encoding": "utf-8",
                    "schema": spec["schema_id"],
                },
                "sha256": sha256_bytes(data),
                "raw_size": len(data),
                "note": spec["note"],
            }
        )
    return {
        "schema": FRAGMENT_SCHEMA,
        "producer": FRAGMENT_PRODUCER,
        "source_root": "../..",
        "generated_utc": FRAGMENT_GENERATED_UTC,
        "notes": (
            "Compiled runtime config/data bundles (task x11); payloads are clean-room "
            "JSON under data/config/. Build with tools/assets/build_manifest.py."
        ),
        "entries": entries,
    }


def compile_outputs(repo_root: Path) -> tuple[dict[str, Any], dict[str, bytes]]:
    """Build, validate and serialize all payloads plus index and fragment.

    Returns (payloads_by_dataset, {repo_relative_path: bytes}).
    """
    repo_root = Path(repo_root).resolve()
    payloads: dict[str, dict[str, Any]] = {}
    serialized: dict[str, bytes] = {}
    for dataset in DATASET_ORDER:
        payload = BUILDERS[dataset](repo_root)
        validate_payload(repo_root, dataset, payload)
        payloads[dataset] = payload
        serialized[dataset] = canonical_bytes(payload)

    outputs: dict[str, bytes] = {
        DATASET_SPECS[dataset]["payload_file"]: serialized[dataset]
        for dataset in DATASET_ORDER
    }
    index = build_index(payloads, serialized)
    outputs[INDEX_FILE] = canonical_bytes(index)
    fragment = build_fragment(serialized)
    outputs[FRAGMENT_FILE] = canonical_bytes(fragment)
    return payloads, outputs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compile deterministic runtime config/data bundles and asset fragment (x11)."
    )
    parser.add_argument(
        "--repo-root",
        default=None,
        help="repository root (default: two levels above this script)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="compile in memory and fail if committed outputs differ (writes nothing)",
    )
    parser.add_argument("--quiet", action="store_true", help="suppress success summary")
    args = parser.parse_args(argv)

    repo_root = (
        Path(args.repo_root).resolve()
        if args.repo_root
        else Path(__file__).resolve().parents[2]
    )
    try:
        _, outputs = compile_outputs(repo_root)
    except CompileError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.check:
        mismatches: list[str] = []
        for rel in sorted(outputs):
            path = repo_root / rel
            expected = outputs[rel]
            if not path.is_file():
                mismatches.append(f"missing: {rel}")
            elif path.read_bytes() != expected:
                mismatches.append(f"differs: {rel}")
        if mismatches:
            for line in mismatches:
                print(f"MISMATCH {line}", file=sys.stderr)
            return 1
        if not args.quiet:
            print(
                f"OK: {len(outputs)} outputs match compiled bytes "
                f"({len(DATASET_ORDER)} payloads + index + fragment)"
            )
        return 0

    for rel in sorted(outputs):
        path = repo_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(outputs[rel])
    if not args.quiet:
        index = json.loads(outputs[INDEX_FILE].decode("utf-8"))
        for item in index["datasets"]:
            print(
                f"{item['dataset']:15s} {item['payload_file']:32s} "
                f"{item['bytes']:7d} bytes  sha256={item['sha256']}"
            )
        print(f"index    {INDEX_FILE} sha256={sha256_bytes(outputs[INDEX_FILE])}")
        print(
            f"fragment {FRAGMENT_FILE} sha256={sha256_bytes(outputs[FRAGMENT_FILE])} "
            f"entries={len(DATASET_ORDER)}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
