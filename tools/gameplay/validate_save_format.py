#!/usr/bin/env python3
"""Validate the p12 save-format analysis, schema and vector set.

Standard-library only (no jsonschema dependency): implements the JSON Schema
keywords used by schemas/gameplay/save_format_recovered.schema.json and
cross-checks analysis/gameplay/save_format_recovered.json against the codec,
the analysis builder and the pinned vector manifest.

Usage (from repo root)::

    python tools/gameplay/validate_save_format.py
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import bcs_save_codec as C  # noqa: E402
import build_save_format_analysis as B  # noqa: E402
import gen_save_vectors as G  # noqa: E402

REPO_ROOT = HERE.parent.parent
ANALYSIS_PATH = REPO_ROOT / "analysis" / "gameplay" / "save_format_recovered.json"
SCHEMA_PATH = REPO_ROOT / "schemas" / "gameplay" / "save_format_recovered.schema.json"
VECTORS_DIR = REPO_ROOT / "tests" / "gameplay" / "save_vectors"

_JSON_TYPES = {
    "object": dict,
    "array": list,
    "string": str,
    "boolean": bool,
    "integer": int,
    "number": (int, float),
    "null": type(None),
}


def _type_matches(value, expected: str) -> bool:
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "boolean":
        return isinstance(value, bool)
    py = _JSON_TYPES.get(expected)
    if py is None:
        return False
    return isinstance(value, py) and not (expected == "object" and isinstance(value, bool))


def _resolve_ref(root: dict, ref: str) -> dict:
    if not ref.startswith("#/"):
        raise ValueError(f"unsupported $ref {ref}")
    node = root
    for part in ref[2:].split("/"):
        node = node[part.replace("~1", "/").replace("~0", "~")]
    return node


def validate_schema(root: dict, schema: dict, value, path: str = "$") -> list[str]:
    """Validate *value* against the JSON-Schema subset used by our schema."""
    errors: list[str] = []
    if "$ref" in schema:
        errors.extend(validate_schema(root, _resolve_ref(root, schema["$ref"]), value, path))
        return errors
    if "oneOf" in schema:
        branches = schema["oneOf"]
        passing = [s for s in branches if not validate_schema(root, s, value, path)]
        if len(passing) != 1:
            errors.append(f"{path}: value matches {len(passing)} of {len(branches)} oneOf branches")
        # Still check remaining keywords (none combined with oneOf in our schema).
    if "const" in schema:
        if value != schema["const"] or type(value) is not type(schema["const"]):
            # Allow int/float equality only for identical JSON numbers; our consts are
            # strings, ints and booleans compared strictly by Python == after type check.
            if not (isinstance(value, (int, float)) and isinstance(schema["const"], (int, float))
                    and not isinstance(value, bool) and not isinstance(schema["const"], bool)
                    and value == schema["const"]):
                errors.append(f"{path}: expected const {schema['const']!r}, got {value!r}")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: {value!r} not in enum {schema['enum']!r}")
    if "type" in schema:
        allowed = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_type_matches(value, t) for t in allowed):
            errors.append(f"{path}: expected type {schema['type']}, got {type(value).__name__}")
            return errors  # avoid cascading type-specific failures

    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}: missing required property {key!r}")
        props = schema.get("properties", {})
        addl = schema.get("additionalProperties", True)
        for key, item in value.items():
            sub_path = f"{path}.{key}"
            if key in props:
                errors.extend(validate_schema(root, props[key], item, sub_path))
            elif addl is False:
                errors.append(f"{path}: unexpected property {key!r}")
            elif isinstance(addl, dict):
                errors.extend(validate_schema(root, addl, item, sub_path))
    elif isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append(f"{path}: {len(value)} items < minItems {schema['minItems']}")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append(f"{path}: {len(value)} items > maxItems {schema['maxItems']}")
        if schema.get("uniqueItems"):
            seen = []
            for item in value:
                if item in seen:
                    errors.append(f"{path}: duplicate item {item!r}")
                    break
                seen.append(item)
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for i, item in enumerate(value):
                errors.extend(validate_schema(root, item_schema, item, f"{path}[{i}]"))
    elif isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append(f"{path}: string shorter than minLength {schema['minLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{path}: {value!r} does not match pattern {schema['pattern']!r}")
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: {value} < minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: {value} > maximum {schema['maximum']}")
    return errors


def _check_vectors(manifest: dict) -> list[str]:
    failures: list[str] = []
    generated = G.build_vectors()
    for name, (sha, size) in G.PINNED_SPEC_HASHES.items():
        data = generated[name][0]
        if len(data) != size or hashlib.sha256(data).hexdigest() != sha:
            failures.append(f"pinned spec hash mismatch for {name}")
    expected_manifest = json.loads(G.manifest_bytes(G.build_manifest(generated)).decode("utf-8"))
    on_disk_manifest = json.loads((VECTORS_DIR / "manifest.json").read_text(encoding="utf-8"))
    if on_disk_manifest != expected_manifest:
        failures.append("tests/gameplay/save_vectors/manifest.json differs from generator")
    names = {f["name"] for f in on_disk_manifest["files"]}
    for entry in on_disk_manifest["files"]:
        p = VECTORS_DIR / entry["name"]
        if not p.is_file():
            failures.append(f"missing vector {entry['name']}")
            continue
        data = p.read_bytes()
        if len(data) != entry["bytes"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
            failures.append(f"vector {entry['name']} bytes/hash differ from manifest")
        if data != generated[entry["name"]][0]:
            failures.append(f"vector {entry['name']} differs from regenerated bytes")
    extra = {p.name for p in VECTORS_DIR.iterdir() if p.is_file()} - names - {"manifest.json"}
    if extra:
        failures.append(f"unexpected files in vector dir: {sorted(extra)}")
    if manifest.get("files") != on_disk_manifest["files"]:
        failures.append("analysis vectors.files differs from manifest.json")
    return failures


def main() -> int:
    errors: list[str] = []
    try:
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        analysis = json.loads(ANALYSIS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"FAIL load: {exc}")
        return 1

    errors.extend(validate_schema(schema, schema, analysis))

    # Regeneration check: analysis JSON must equal builder output byte-for-byte.
    regenerated = B.json_bytes(B.build_analysis())
    on_disk = ANALYSIS_PATH.read_bytes()
    if regenerated != on_disk:
        errors.append(
            f"analysis JSON differs from builder output (on-disk {len(on_disk)} B sha256 "
            f"{hashlib.sha256(on_disk).hexdigest()}, generated {len(regenerated)} B sha256 "
            f"{hashlib.sha256(regenerated).hexdigest()})"
        )

    manifest = json.loads((VECTORS_DIR / "manifest.json").read_text(encoding="utf-8"))
    errors.extend(_check_vectors(manifest))

    # Cross-check codec constants reflected in the analysis.
    if analysis["gvas_header"]["writer_defaults"]["custom_version_count"] != len(C.CUSTOM_VERSIONS):
        errors.append("custom version count mismatch with codec")
    if len(analysis["gvas_header"]["custom_versions"]) != len(C.CUSTOM_VERSIONS):
        errors.append("custom_versions table length mismatch with codec")
    if analysis["paths_and_slots"]["ps4_host_policy"]["save_root"] != C.PS4_SAVE_ROOT:
        errors.append("PS4 save root mismatch with codec")

    if errors:
        for e in errors[:40]:
            print(f"FAIL {e}")
        if len(errors) > 40:
            print(f"... and {len(errors) - 40} more")
        print(f"validation failed: {len(errors)} error(s)")
        return 1
    total_bytes = sum(f["bytes"] for f in manifest["files"])
    print(
        "OK analysis/gameplay/save_format_recovered.json matches schema + builder; "
        f"{len(manifest['files'])} vectors checked ({total_bytes} bytes), "
        f"pinned spec hashes {len(G.PINNED_SPEC_HASHES)}/{len(G.PINNED_SPEC_HASHES)} match; "
        f"analysis sha256 {hashlib.sha256(on_disk).hexdigest()}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
