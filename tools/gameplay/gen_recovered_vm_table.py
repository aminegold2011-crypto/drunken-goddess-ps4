#!/usr/bin/env python3
"""Generate the C++ event-script VM contract table from the p09 dossier.

Reads ``analysis/gameplay/eventscript_vm_recovered.json`` (schema
``dgps4.eventscript_vm_recovered/1``) and emits
``src/story/src/recovered_vm_table.inc`` with:

* 173 command contracts (family/kind/category/event_kind, recovered Execute VA,
  slot-84 VA, return-contract class, curated/schema flags, schema property
  counts, and the BP Kismet entry offset / step count / first latent resume pc),
* 53 condition contracts (family, Evaluate VA, slot-84 VA, return class,
  schema/decoded counts),
* 18 constructor-default classes / 37 fields recovered from shipping-exe
  constructors (used by the standalone C++ VM to materialise omitted defaults).

The generated table is deterministic and contains no original game data; it
only carries metadata already committed in the p09 dossier.

Usage:
  python tools/gameplay/gen_recovered_vm_table.py
  python tools/gameplay/gen_recovered_vm_table.py --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE = REPO_ROOT / "analysis" / "gameplay" / "eventscript_vm_recovered.json"
DEFAULT_OUTPUT = REPO_ROOT / "src" / "story" / "src" / "recovered_vm_table.inc"


def _cpp_string(value: str) -> str:
    out = ['"']
    for ch in value:
        code = ord(ch)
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
        elif code < 0x20 or code > 0x7E:
            out.append("\\%03o" % code)
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def _cpp_float(value: float) -> str:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"non-finite ctor default value: {value!r}")
    text = repr(number)
    if "." not in text and "e" not in text and "E" not in text:
        text += ".0"
    return text


def _command_rows(recovered: dict[str, Any]) -> list[dict[str, Any]]:
    bp_resolved = (recovered.get("bp_resolution") or {}).get("resolved") or {}
    rows: list[dict[str, Any]] = []
    for name in sorted(recovered.get("commands") or {}):
        entry = recovered["commands"][name]
        handler = entry.get("handler") or {}
        semantics = entry.get("semantics") or {}
        return_contract = semantics.get("return_contract") or {}
        schema = entry.get("schema") or {}
        properties = schema.get("properties") or []
        bp = bp_resolved.get(name) if entry.get("family") == "BP" else None
        bp = bp or {}
        latent_resume_pcs = [
            int(step["pc"])
            for step in (bp.get("steps") or [])
            if step.get("latent_resume") and isinstance(step.get("pc"), int)
        ]
        rows.append(
            {
                "name": name,
                "family": entry.get("family") or "",
                "kind": entry.get("kind") or "command",
                "category": entry.get("category") or "",
                "event_kind": entry.get("event_kind") or "",
                "execute_va": handler.get("execute_va") or "",
                "slot84_va": handler.get("slot84_va")
                or return_contract.get("slot84_thunk")
                or "",
                "return_class": return_contract.get("class") or "",
                "curated": bool(entry.get("curated_semantics")),
                "schema_mapped": bool(schema.get("mapped")),
                "schema_properties": len(properties),
                "own_properties": sum(1 for prop in properties if not prop.get("inherited")),
                "bp_entry_offset": int(bp.get("entry_offset", -1)) if bp else -1,
                "bp_steps": len(bp.get("steps") or []) if bp else 0,
                "bp_latent_resume_pc": latent_resume_pcs[0] if latent_resume_pcs else -1,
            }
        )
    return rows


def _condition_rows(recovered: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for name in sorted(recovered.get("conditions") or {}):
        entry = recovered["conditions"][name]
        handler = entry.get("handler") or {}
        semantics = entry.get("semantics") or {}
        return_contract = semantics.get("return_contract") or {}
        schema = entry.get("schema") or {}
        properties = schema.get("properties") or []
        rows.append(
            {
                "name": name,
                "family": entry.get("family") or "",
                "kind": entry.get("kind") or "condition",
                "evaluate_va": handler.get("evaluate_va")
                or handler.get("execute_va")
                or "",
                "slot84_va": handler.get("slot84_va") or "",
                "return_class": return_contract.get("class") or "boolean_condition",
                "curated": bool(entry.get("curated_semantics")),
                "schema_mapped": bool(schema.get("mapped")),
                "schema_properties": len(properties),
                "decoded_exports": int(entry.get("decoded_exports") or 0),
            }
        )
    return rows


def _ctor_default_rows(recovered: dict[str, Any]) -> list[dict[str, Any]]:
    defaults = (
        (recovered.get("serialization") or {})
        .get("defaults_and_omissions", {})
        .get("native_ctor_defaults")
        or []
    )
    rows: list[dict[str, Any]] = []
    for class_entry in sorted(defaults, key=lambda item: item.get("class", "")):
        class_name = class_entry.get("class") or ""
        for field in class_entry.get("fields") or []:
            value = field.get("value")
            kind = "Other"
            bool_value = False
            int_value = 0
            float_value = 0.0
            string_value = ""
            if isinstance(value, bool):
                kind = "Bool"
                bool_value = value
            elif isinstance(value, int):
                kind = "Int"
                int_value = value
            elif isinstance(value, float):
                kind = "Float"
                float_value = value
            elif isinstance(value, str):
                kind = "String"
                string_value = value
            elif value is None:
                kind = "Null"
            elif isinstance(value, list) and not value:
                kind = "EmptyArray"
            else:
                raise ValueError(
                    f"unsupported ctor default value for {class_name}.{field.get('property')}: {value!r}"
                )
            rows.append(
                {
                    "class_name": class_name,
                    "property": field.get("property") or "",
                    "offset": field.get("offset") or "",
                    "encoding": field.get("encoding") or "",
                    "kind": kind,
                    "bool_value": bool_value,
                    "int_value": int_value,
                    "float_value": float_value,
                    "string_value": string_value,
                }
            )
    return rows


def render_table(recovered: dict[str, Any], source_bytes: bytes) -> tuple[str, dict[str, int]]:
    commands = _command_rows(recovered)
    conditions = _condition_rows(recovered)
    defaults = _ctor_default_rows(recovered)
    source_sha = hashlib.sha256(source_bytes).hexdigest()

    lines: list[str] = [
        "// Generated by tools/gameplay/gen_recovered_vm_table.py; do not edit by hand.",
        "// Source: analysis/gameplay/eventscript_vm_recovered.json",
        f"// Source SHA-256: {source_sha}",
        f"// Counts: commands={len(commands)} conditions={len(conditions)} ctor_fields={len(defaults)}",
        "// Included inside namespace dg::story::recovered_vm.",
        "namespace table {",
        "",
        "const CommandContract kCommandContracts[] = {",
    ]
    for row in commands:
        lines.append(
            "  {"
            + ", ".join(
                [
                    _cpp_string(row["name"]),
                    _cpp_string(row["family"]),
                    _cpp_string(row["kind"]),
                    _cpp_string(row["category"]),
                    _cpp_string(row["event_kind"]),
                    _cpp_string(row["execute_va"]),
                    _cpp_string(row["slot84_va"]),
                    _cpp_string(row["return_class"]),
                    "true" if row["curated"] else "false",
                    "true" if row["schema_mapped"] else "false",
                    str(row["schema_properties"]),
                    str(row["own_properties"]),
                    str(row["bp_entry_offset"]),
                    str(row["bp_steps"]),
                    str(row["bp_latent_resume_pc"]),
                ]
            )
            + "},"
        )
    lines.extend(
        [
            "};",
            f"constexpr std::size_t kCommandContractCount = {len(commands)};",
            "",
            "const ConditionContract kConditionContracts[] = {",
        ]
    )
    for row in conditions:
        lines.append(
            "  {"
            + ", ".join(
                [
                    _cpp_string(row["name"]),
                    _cpp_string(row["family"]),
                    _cpp_string(row["kind"]),
                    _cpp_string(row["evaluate_va"]),
                    _cpp_string(row["slot84_va"]),
                    _cpp_string(row["return_class"]),
                    "true" if row["curated"] else "false",
                    "true" if row["schema_mapped"] else "false",
                    str(row["schema_properties"]),
                    str(row["decoded_exports"]),
                ]
            )
            + "},"
        )
    lines.extend(
        [
            "};",
            f"constexpr std::size_t kConditionContractCount = {len(conditions)};",
            "",
            "const CtorDefault kCtorDefaults[] = {",
        ]
    )
    for row in defaults:
        lines.append(
            "  {"
            + ", ".join(
                [
                    _cpp_string(row["class_name"]),
                    _cpp_string(row["property"]),
                    _cpp_string(row["offset"]),
                    _cpp_string(row["encoding"]),
                    f"DefaultKind::{row['kind']}",
                    "true" if row["bool_value"] else "false",
                    str(row["int_value"]),
                    _cpp_float(row["float_value"]),
                    _cpp_string(row["string_value"]),
                ]
            )
            + "},"
        )
    lines.extend(
        [
            "};",
            f"constexpr std::size_t kCtorDefaultCount = {len(defaults)};",
            "",
            "}  // namespace table",
            "",
        ]
    )
    stats = {
        "commands": len(commands),
        "conditions": len(conditions),
        "ctor_fields": len(defaults),
        "ctor_classes": len({row["class_name"] for row in defaults}),
    }
    return "\n".join(lines), stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify the committed table is byte-identical to regenerated output",
    )
    args = parser.parse_args(argv)

    source_bytes = args.source.read_bytes()
    recovered = json.loads(source_bytes.decode("utf-8"))
    text, stats = render_table(recovered, source_bytes)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()

    if args.check:
        if not args.out.exists():
            print(f"FAIL: missing generated table {args.out}")
            return 1
        current = args.out.read_text(encoding="utf-8")
        if current != text:
            print(f"FAIL: {args.out} is stale (expected sha256 {digest})")
            return 1
        print(
            "OK: recovered VM table up to date "
            f"(commands={stats['commands']} conditions={stats['conditions']} "
            f"ctor_classes={stats['ctor_classes']} ctor_fields={stats['ctor_fields']} "
            f"sha256={digest})"
        )
        return 0

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    print(
        f"wrote {args.out} "
        f"(commands={stats['commands']} conditions={stats['conditions']} "
        f"ctor_classes={stats['ctor_classes']} ctor_fields={stats['ctor_fields']} "
        f"sha256={digest})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
