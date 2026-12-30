#!/usr/bin/env python3
"""Validate the p54 EventScript catalog by independently re-decoding all 126 scripts.

Usage:
    python tools/gameplay/validate_eventscript_catalog.py [--repo-root PATH] [--json]

Exit codes:
    0  validation passed (documented anomalies/unknown commands are still flagged)
    1  one or more validation checks failed
    2  missing or malformed required artifact / command-line error

The validator reads only committed derived artifacts. It re-decodes every raw
export payload from ``analysis/gameplay/event_scripts.json`` with
``tools/gameplay/event_script_decoder.py`` and compares the result to
``event_scripts_decoded.json`` and to the committed catalog/Markdown. It does
not read original game binaries and does not call the catalog builder.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import event_script_decoder as decoder  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]

SCHEMA = "dgps4.eventscript_catalog/1"

PATHS = {
    "catalog": "analysis/gameplay/eventscript_catalog.json",
    "docs": "docs/gameplay/eventscript_catalog.md",
    "inventory": "analysis/gameplay/event_scripts.json",
    "decoded": "analysis/gameplay/event_scripts_decoded.json",
    "schema": "analysis/gameplay/event_command_schema.json",
    "handlers": "analysis/gameplay/event_command_handlers.json",
    "exe_links": "analysis/gameplay/eventscript_exe_links.json",
    "bp_bytecode": "analysis/gameplay/event_bp_command_bytecode.json",
    "classes": "analysis/gameplay/classes.json",
}

SOURCE_KEYS = ("inventory", "decoded", "schema", "handlers", "exe_links", "bp_bytecode", "classes")

# Independent oracle expectations for the 126-script shipping dataset.
EXPECTED = {
    "scripts": 126,
    "exports_total": 6547,
    "root_exports": 126,
    "non_root_exports": 6421,
    "properties_total": 6541,
    "top_level_nodes": 3057,
    "subobjects": 3364,
    "command_classes": 173,
    "command_exports": 6054,
    "condition_classes": 41,
    "condition_exports": 367,
    "schema_classes_total": 215,
    "schema_root_classes": 1,
    "schema_mapped_classes": 211,
    "schema_unmapped_classes": 4,
    "schema_structs": 10,
    "schema_enums": 14,
    "schema_properties": 1098,
    "schema_class_properties": 1074,
    "schema_struct_properties": 24,
    "unknown_command_classes": 4,
    "unknown_command_exports": 17,
    "unused_bp_packages": 2,
    "handler_classes_typed_event": 165,
    "handler_classes_silent_control": 4,
    "handler_classes_generic_unknown": 4,
    "handler_exports_typed_event": 3726,
    "handler_exports_silent_control": 2311,
    "handler_exports_generic_unknown": 17,
    "exe_linked_command_classes_observed": 169,
    "exe_linked_condition_classes_observed": 41,
    "object_reference_instances": 6421,
    "object_reference_resolved": 6421,
    "run_script_exports": 153,
    "run_script_resolved": 152,
    "run_script_unresolved": 1,
    "run_script_distinct_targets": 49,
    "run_script_distinct_resolved_targets": 48,
    "scripts_with_unknown_bp": 10,
    "scripts_with_unresolved_run_script": 1,
    "scripts_with_backward_jump": 1,
    "backward_jump_exports": 2,
    "switch_case_anomalies": 10,
    "text_occurrences": 1108,
    "text_string_table_entries": 1107,
    "text_base_entries": 1,
    "text_distinct_tables": 9,
    "text_distinct_table_key_pairs": 773,
    "text_empty_keys": 0,
    "ctor_classes": 18,
    "vm_core_entries": 13,
    "exe_checked_classes": 255,
    "p09_agree": 249,
    "p09_differ": 6,
    "bp_packages": 6,
    "bp_functions": 12,
    "bp_bytecode_expressions": 121,
    "decoded_exports": 6547,
    "decoded_properties": 6541,
    "decoded_trailing_bytes_stripped": 26188,
    "bp_used_classes": 4,
    "bp_unused_packages": 2,
    "case_studies": 11,
    "never_serialized_classes": 210,
}

UNKNOWN_BP_NAMES = [
    "BP_ChobiCommand_AddCoinBattleWin_C",
    "BP_ChobiCommand_HideCoinUI_C",
    "BP_ChobiCommand_HideSelectGlassGuide_C",
    "BP_ChobiCommand_ShowSelectGlassGuide_C",
]

SEMANTICS_NAMES = {
    "CBS_Command_CallFunction",
    "CBS_Command_Case",
    "CBS_Command_Comment",
    "CBS_Command_If",
    "CBS_Command_Jump",
    "CBS_Command_Label",
    "CBS_Command_Log",
    "CBS_Command_Random",
    "CBS_Command_RunScript",
    "CBS_Command_Switch",
    "CBS_Command_Wait",
    "CBS_Command_Weight",
    "CBS_Condition_ArgBool",
    "CBS_Condition_ArgInt",
    "CBS_Condition_ResultIndex",
}

CASE_STUDY_CLASSES = [
    "CBS_Command_Wait",
    "CBS_Command_Weight",
    "CBS_Command_Random",
    "CBS_Command_Jump",
    "CBS_Condition_ArgInt",
    "CBS_Condition_ResultIndex",
    "BCS_ChobiCommand_Dialogue",
    "BCS_ChobiCommand_FadeIn",
    "BCS_ChobiCommand_FadeOut",
    "BCS_ChobiCommand_HideComicBlackOut",
    "BCS_ChobiCommand_PlayBGM",
]

SWITCH_EVIDENCE_NOTE = (
    "Switch iterates Cases in authored order and invokes 0x14448e290 on each Case.Conditions; "
    "r02 inferred 'first matching case wins, empty condition list = default' and these are the "
    "concrete scripts that exercise mixed ResultIndex + BCS conditions, ResultIndex + default, "
    "or BCS-only multi-condition defaults. 0x14448e290 is not yet decompiled, so condition "
    "evaluation details remain inferred."
)


class ArtifactError(Exception):
    """Missing or malformed required artifact (CLI exit 2)."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canon(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def clip(text: str, limit: int = 150) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def shape_of(value: Any) -> str:
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float"
    if isinstance(value, str):
        return "enum" if "::" in value else "string"
    if isinstance(value, list):
        inner = sorted({shape_of(x) for x in value})
        return "array[" + ("|".join(inner) if inner else "empty") + "]"
    if isinstance(value, dict):
        keys = sorted(value.keys())
        if keys == ["name", "package_index"]:
            return "object_ref"
        if "history_type" in value:
            return "ftext:" + str(value.get("history_type"))
        if "instanced_struct" in value:
            props = value["instanced_struct"].get("properties", {})
            return "instanced_struct{" + ",".join(sorted(props.keys())) + "}"
        return "dict{" + ",".join(keys) + "}"
    return type(value).__name__


def walk_values(value: Any) -> Iterable[Any]:
    yield value
    if isinstance(value, dict):
        for v in value.values():
            yield from walk_values(v)
    elif isinstance(value, list):
        for v in value:
            yield from walk_values(v)


def iter_refs(value: Any) -> Iterable[dict]:
    for v in walk_values(value):
        if isinstance(v, dict) and sorted(v.keys()) == ["name", "package_index"]:
            yield v


def iter_ftexts(value: Any) -> Iterable[dict]:
    for v in walk_values(value):
        if isinstance(v, dict) and "history_type" in v:
            yield v


def sorted_counter(counter: Counter) -> Dict[str, int]:
    return {k: int(counter[k]) for k in sorted(counter)}


def brief(value: Any, limit: int = 220) -> str:
    text = json.dumps(value, ensure_ascii=True, sort_keys=True)
    return text if len(text) <= limit else text[: limit - 3] + "..."


def load_json_artifact(repo: Path, rel: str) -> Tuple[Any, bytes, str]:
    path = repo / rel
    try:
        raw = path.read_bytes()
    except OSError as ex:
        raise ArtifactError(f"missing/unreadable required artifact {rel}: {ex}") from ex
    try:
        text = raw.decode("utf-8")
        obj = json.loads(text)
    except (UnicodeDecodeError, json.JSONDecodeError) as ex:
        raise ArtifactError(f"malformed JSON artifact {rel}: {ex}") from ex
    if not isinstance(obj, dict):
        raise ArtifactError(f"malformed JSON artifact {rel}: top level is {type(obj).__name__}, expected object")
    return obj, raw, sha256_bytes(raw)


def load_text_artifact(repo: Path, rel: str) -> Tuple[str, bytes, str]:
    path = repo / rel
    try:
        raw = path.read_bytes()
    except OSError as ex:
        raise ArtifactError(f"missing/unreadable required artifact {rel}: {ex}") from ex
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as ex:
        raise ArtifactError(f"malformed UTF-8 artifact {rel}: {ex}") from ex
    return text, raw, sha256_bytes(raw)


def enrich_exe_link(entry: dict, kind: str, known_reg: Dict[str, str]) -> dict:
    out = {
        "status": "native_handler",
        "family": entry.get("family"),
        "parent": entry.get("parent"),
        "vtable": entry.get("vtable"),
        "slot84_va": entry.get("slot84_va"),
        "ctor_va": entry.get("ctor_va"),
        "registration_func_va": entry.get("registration_func_va"),
        "in_schema": bool(entry.get("in_schema")),
    }
    if kind == "command":
        out["execute_va"] = entry.get("execute_va")
        out["in_handlers"] = bool(entry.get("in_handlers"))
    else:
        out["evaluate_va"] = entry.get("evaluate_va")
    want = known_reg.get(entry["name"])
    if want is not None and entry.get("registration_func_va"):
        out["classes_json_registration_matches"] = int(want, 16) == int(entry["registration_func_va"], 16)
    else:
        out["classes_json_registration_matches"] = None
    return out


def summarize_bp_package(pkg: dict) -> dict:
    functions: List[dict] = []
    for exp in pkg.get("exports", []):
        if exp.get("type") != "Function":
            continue
        tokens: Counter = Counter()
        calls: List[str] = []
        local_virtuals: List[str] = []
        object_consts: List[str] = []
        float_consts: List[float] = []
        int_consts: List[int] = []
        local_vars: List[str] = []
        instance_vars: List[dict] = []
        entry_offset: Optional[int] = None
        for node in walk_values(exp.get("bytecode", [])):
            if not isinstance(node, dict):
                continue
            tok = node.get("Token")
            if not isinstance(tok, str):
                continue
            tokens[tok] += 1
            fn = node.get("Function")
            if isinstance(fn, dict):
                name = fn.get("ObjectName") or fn.get("ObjectPath")
                if name and tok in ("EX_FinalFunction", "EX_LocalFinalFunction", "EX_CallMath"):
                    calls.append(str(name))
                    if tok == "EX_LocalFinalFunction" and entry_offset is None:
                        for param in node.get("Parameters") or []:
                            if isinstance(param, dict) and param.get("Token") == "EX_IntConst":
                                val = param.get("Value")
                                if isinstance(val, int) and not isinstance(val, bool):
                                    entry_offset = val
            elif isinstance(fn, str) and tok in ("EX_LocalVirtualFunction", "EX_VirtualFunction"):
                local_virtuals.append(fn)
            if tok == "EX_ObjectConst":
                oc = node.get("Value") or {}
                if isinstance(oc, dict) and isinstance(oc.get("ObjectName"), str):
                    object_consts.append(oc["ObjectName"])
            if tok == "EX_FloatConst":
                v = node.get("Value")
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    float_consts.append(float(v))
            if tok == "EX_IntConst":
                v = node.get("Value")
                if isinstance(v, int) and not isinstance(v, bool):
                    int_consts.append(v)
            if tok == "EX_LocalVariable":
                var = node.get("Variable")
                if isinstance(var, dict):
                    prop = var.get("Property")
                    if isinstance(prop, dict) and isinstance(prop.get("Name"), str):
                        local_vars.append(prop["Name"])
            if tok == "EX_InstanceVariable":
                var = node.get("Variable")
                if isinstance(var, dict):
                    prop = var.get("Property") or {}
                    owner = var.get("Owner") or {}
                    if isinstance(prop, dict):
                        rec = {
                            "property": prop.get("Name"),
                            "owner": owner.get("ObjectName") if isinstance(owner, dict) else owner,
                            "property_class": (
                                (prop.get("PropertyClass") or {}).get("ObjectName")
                                if isinstance(prop.get("PropertyClass"), dict)
                                else prop.get("PropertyClass")
                            ),
                        }
                        if rec not in instance_vars:
                            instance_vars.append(rec)
        ff = exp.get("function_fields", {})
        children = ((ff.get("UStruct.ChildProperties") or {}).get("items") or [])
        functions.append({
            "name": exp.get("name"),
            "bytecode_count": exp.get("bytecode_count"),
            "tokens": sorted_counter(tokens),
            "calls": sorted(set(calls)),
            "local_virtual_calls": sorted(set(local_virtuals)),
            "object_constants": sorted(set(object_consts)),
            "float_constants": sorted(set(float_consts)),
            "int_constants": sorted(set(int_consts)),
            "execute_ubergraph_entry_offset": entry_offset,
            "instance_variable_refs": instance_vars,
            "local_variable_names": sorted(set(local_vars)),
            "child_properties": list(children),
            "function_flags": ff.get("UFunction.FunctionFlags"),
            "super_struct": ff.get("UStruct.SuperStruct"),
        })
    return {
        "file": pkg.get("file"),
        "functions": functions,
        "function_count": len(functions),
        "bytecode_expression_count": sum(int(f.get("bytecode_count") or 0) for f in functions),
    }


class Validator:
    def __init__(self, repo: Path, catalog_override: Optional[dict] = None,
                 markdown_override: Optional[str] = None):
        self.repo = repo
        self.catalog_override = catalog_override
        self.markdown_override = markdown_override
        self.failures: List[str] = []
        self.notes: List[str] = []
        self.raw: Dict[str, bytes] = {}
        self.sha: Dict[str, str] = {}
        self.loaded: Dict[str, dict] = {}
        self.script_reports: List[dict] = []
        self.facts: Dict[str, Any] = {}
        self.unknown_occurrences: List[dict] = []
        self.summary_counts: Dict[str, int] = {}

    def fail(self, message: str) -> None:
        self.failures.append(message)

    def check(self, condition: Any, message: str) -> bool:
        if not condition:
            self.fail(message)
            return False
        return True

    def equal(self, actual: Any, expected: Any, label: str) -> bool:
        if actual == expected:
            return True
        self.fail(f"{label}: expected {brief(expected)}, got {brief(actual)}")
        return False

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------
    def load(self) -> None:
        for key, rel in PATHS.items():
            if key == "docs":
                text, raw, digest = load_text_artifact(self.repo, rel)
                self.loaded["docs"] = text
            else:
                obj, raw, digest = load_json_artifact(self.repo, rel)
                self.loaded[key] = obj
            self.raw[key] = raw
            self.sha[key] = digest
        if self.catalog_override is not None:
            self.loaded["catalog"] = self.catalog_override
        if self.markdown_override is not None:
            self.loaded["docs"] = self.markdown_override

        self.catalog = self.loaded["catalog"]
        self.markdown = self.loaded["docs"]
        self.inventory = self.loaded["inventory"]
        self.oracle = self.loaded["decoded"]
        self.schema = self.loaded["schema"]
        self.handlers = self.loaded["handlers"]
        self.exe_links = self.loaded["exe_links"]
        self.bp = self.loaded["bp_bytecode"]
        self.classes = self.loaded["classes"]

    # ------------------------------------------------------------------
    # Source / provenance checks
    # ------------------------------------------------------------------
    def check_sources(self) -> None:
        cat = self.catalog
        self.equal(cat.get("schema"), SCHEMA, "catalog.schema")
        self.equal(cat.get("generator"), "tools/gameplay/build_eventscript_catalog.py", "catalog.generator")
        self.check(isinstance(cat.get("description"), str) and len(cat["description"]) > 20,
                   "catalog.description missing/empty")
        sources = cat.get("sources")
        if not isinstance(sources, dict):
            self.fail("catalog.sources missing or not an object")
            return
        self.equal(sorted(sources), sorted(SOURCE_KEYS), "catalog.sources keys")
        for key in SOURCE_KEYS:
            rel = PATHS[key]
            entry = sources.get(key)
            raw = self.raw[key]
            expected = {"path": rel, "bytes": len(raw), "sha256": self.sha[key]}
            schema_id = self.loaded[key].get("schema")
            if isinstance(schema_id, str):
                expected["schema"] = schema_id
            if not isinstance(entry, dict):
                self.fail(f"catalog.sources.{key} is not an object")
                continue
            for field in ("path", "bytes", "sha256", "schema"):
                if field in expected:
                    self.equal(entry.get(field), expected[field], f"catalog.sources.{key}.{field}")
                elif field in entry:
                    self.fail(f"catalog.sources.{key} has unexpected field {field}")
            extra = sorted(set(entry) - set(expected))
            if extra:
                self.fail(f"catalog.sources.{key} has unexpected fields {extra}")

    # ------------------------------------------------------------------
    # Independent re-decode + decoded oracle checks
    # ------------------------------------------------------------------
    def check_decode(self) -> None:
        inv_scripts = [a for a in self.inventory.get("assets", [])
                       if isinstance(a, dict) and a.get("kind") == "event_script"]
        self.equal(len(inv_scripts), EXPECTED["scripts"], "inventory event_script asset count")
        self.summary_counts["inventory_event_scripts"] = len(inv_scripts)
        self.inv_scripts_by_path = {a.get("asset_path"): a for a in inv_scripts}
        self.check(len(self.inv_scripts_by_path) == len(inv_scripts),
                   "inventory has duplicate event_script asset_path values")

        # Decode every raw payload independently with the committed schema.
        try:
            fresh = decoder.decode_inventory(self.inventory, self.schema)
        except Exception as ex:  # noqa: BLE001 - validation must report decoder crash as failure
            self.fail(f"independent decode raised {type(ex).__name__}: {ex}")
            self.fresh = {"assets": [], "counts": {}, "errors": [{"error": str(ex)}], "stats": {}}
            return
        self.fresh = fresh
        counts = fresh.get("counts", {})
        self.summary_counts["decoded_assets"] = int(counts.get("assets", 0))
        self.summary_counts["decoded_exports"] = int(counts.get("exports_decoded", 0))
        self.summary_counts["decoded_exports_failed"] = int(counts.get("exports_failed", 0))
        self.summary_counts["decoded_properties"] = int(counts.get("properties_decoded", 0))
        self.summary_counts["decoded_errors"] = len(fresh.get("errors", []))
        self.equal(counts.get("assets"), EXPECTED["scripts"], "fresh decode counts.assets")
        self.equal(counts.get("exports_total"), EXPECTED["exports_total"], "fresh decode counts.exports_total")
        self.equal(counts.get("exports_decoded"), EXPECTED["decoded_exports"], "fresh decode counts.exports_decoded")
        self.equal(counts.get("exports_failed"), 0, "fresh decode counts.exports_failed")
        self.equal(counts.get("properties_decoded"), EXPECTED["decoded_properties"],
                   "fresh decode counts.properties_decoded")
        self.equal(counts.get("trailing_4_zero_bytes_ok"), EXPECTED["decoded_exports"],
                   "fresh decode counts.trailing_4_zero_bytes_ok")
        self.equal(counts.get("trailing_bytes_stripped"), EXPECTED["decoded_trailing_bytes_stripped"],
                   "fresh decode counts.trailing_bytes_stripped")
        self.equal(counts.get("errors"), 0, "fresh decode counts.errors")
        errors = fresh.get("errors", [])
        if errors:
            for err in errors[:20]:
                self.fail(f"decode failure: {brief(err, 300)}")
            if len(errors) > 20:
                self.fail(f"decode failure: ... {len(errors) - 20} more errors")

        # Oracle metadata and provenance.
        self.equal(self.oracle.get("schema"), "dgps4.event_script_decoded/1", "decoded.schema")
        self.equal(self.oracle.get("decoder"), "tools/gameplay/event_script_decoder.py", "decoded.decoder")
        self.equal(self.oracle.get("source_inventory_sha256"), self.sha["inventory"],
                   "decoded.source_inventory_sha256")
        oracle_inv = self.oracle.get("source_inventory_sha256")
        if oracle_inv != self.sha["inventory"]:
            self.fail(f"decoded.source_inventory_sha256 != inventory {self.sha['inventory']}")
        oracle_schema = self.oracle.get("source_schema_sha256")
        if oracle_schema != self.sha["schema"]:
            lf_raw = self.raw["schema"].replace(b"\r\n", b"\n")
            crlf_raw = lf_raw.replace(b"\n", b"\r\n")
            if oracle_schema == sha256_bytes(crlf_raw):
                self.notes.append(
                    "decoded.source_schema_sha256 matches the CRLF form of the current LF schema "
                    "(wave-3 EOL normalization); fresh decode with the current LF schema is identical"
                )
            else:
                self.fail(
                    f"decoded.source_schema_sha256 {oracle_schema!r} matches neither current schema "
                    f"{self.sha['schema']} nor its CRLF form {sha256_bytes(crlf_raw)}"
                )
        self.equal(self.oracle.get("counts"), counts, "decoded.counts vs fresh decode")
        self.equal(self.oracle.get("stats"), fresh.get("stats", {}), "decoded.stats vs fresh decode")
        self.equal(self.oracle.get("errors"), [], "decoded.errors")

        fresh_assets = fresh.get("assets", [])
        oracle_assets = self.oracle.get("assets", [])
        self.equal(len(oracle_assets), EXPECTED["scripts"], "decoded.assets length")
        fresh_by_path = {a.get("asset_path"): a for a in fresh_assets}
        oracle_by_path = {a.get("asset_path"): a for a in oracle_assets}
        self.equal(len(fresh_by_path), len(fresh_assets), "fresh decode unique asset_path")
        self.equal(len(oracle_by_path), len(oracle_assets), "decoded oracle unique asset_path")
        self.equal(sorted(oracle_by_path), sorted(fresh_by_path), "decoded oracle asset_path set")

        mismatches = 0
        for ap in sorted(fresh_by_path):
            a = fresh_by_path[ap]
            b = oracle_by_path.get(ap)
            if b is None:
                mismatches += 1
                self.fail(f"decoded oracle missing asset {ap}")
                continue
            diff = decoder.values_equal(a, b, str(a.get("event_script_relative_path", ap)))
            if diff:
                mismatches += 1
                self.fail(f"script {a.get('event_script_relative_path')}: independent decode != oracle: {diff}")
        self.summary_counts["oracle_mismatches"] = mismatches
        self.assets = sorted(fresh_assets, key=lambda a: a.get("event_script_relative_path", ""))
        self.asset_paths = {a.get("asset_path") for a in self.assets}
        self.assets_by_path = {a.get("asset_path"): a for a in self.assets}
        rels = [a.get("event_script_relative_path") for a in self.assets]
        if len(set(rels)) != len(rels):
            self.fail("fresh decode has duplicate event_script_relative_path values")

    # ------------------------------------------------------------------
    # Independent per-script / aggregate recomputation
    # ------------------------------------------------------------------
    def compute_facts(self) -> None:
        schema_classes = self.schema.get("classes", {})
        schema_structs = self.schema.get("structs", {})
        schema_enums = self.schema.get("enums", {})
        self.schema_classes = schema_classes
        self.schema_structs = schema_structs
        self.schema_enums = schema_enums
        self.command_names = sorted(n for n in schema_classes if "Condition" not in n and n != "CBS_ScriptAsset")
        self.condition_names = sorted(n for n in schema_classes if "Condition" in n and n != "CBS_ScriptAsset")
        self.unknown_names = sorted(n for n, sc in schema_classes.items() if not sc.get("mapped"))
        self.equal(len(self.command_names), EXPECTED["command_classes"], "schema command class count")
        self.equal(len(self.condition_names), EXPECTED["condition_classes"], "schema condition class count")
        self.equal(len(schema_classes), EXPECTED["schema_classes_total"], "schema class count")
        self.equal(len(schema_structs), EXPECTED["schema_structs"], "schema struct count")
        self.equal(len(schema_enums), EXPECTED["schema_enums"], "schema enum count")
        self.equal(self.unknown_names, sorted(UNKNOWN_BP_NAMES), "schema unmapped (unknown BP) class names")
        mapped_count = sum(1 for sc in schema_classes.values() if sc.get("mapped"))
        unmapped_count = len(schema_classes) - mapped_count
        self.equal(mapped_count, EXPECTED["schema_mapped_classes"], "schema mapped class count")
        self.equal(unmapped_count, EXPECTED["schema_unmapped_classes"], "schema unmapped class count")
        self.equal(sum(len(sc.get("properties", [])) for sc in schema_classes.values()),
                   EXPECTED["schema_class_properties"], "schema class property count")
        self.equal(sum(len(st.get("properties", [])) for st in schema_structs.values()),
                   EXPECTED["schema_struct_properties"], "schema struct property count")
        self.equal(int(self.schema.get("counts", {}).get("properties", 0)),
                   EXPECTED["schema_properties"], "schema counts.properties")

        handler_classes = self.handlers.get("classes", {})
        self.equal(sorted(handler_classes), self.command_names, "handler class name set")
        handler_status_counts = Counter((handler_classes.get(n) or {}).get("status") for n in self.command_names)
        self.equal(handler_status_counts.get("typed_event"), EXPECTED["handler_classes_typed_event"],
                   "typed_event command class count")
        self.equal(handler_status_counts.get("silent_control"), EXPECTED["handler_classes_silent_control"],
                   "silent_control command class count")
        self.equal(handler_status_counts.get("generic_unknown"), EXPECTED["handler_classes_generic_unknown"],
                   "generic_unknown command class count")
        generic_names = sorted(n for n in self.command_names
                               if (handler_classes.get(n) or {}).get("status") == "generic_unknown")
        self.equal(generic_names, self.unknown_names, "generic_unknown vs unmapped BP class names")

        # Loader / counter state shared with class summaries and defaults.
        self.prop_obs: Dict[Tuple[str, str], Counter] = defaultdict(Counter)
        self.prop_shapes: Dict[Tuple[str, str], Counter] = defaultdict(Counter)
        self.prop_present: Dict[Tuple[str, str], int] = Counter()
        self.class_exports: Dict[str, List[Tuple[dict, dict]]] = defaultdict(list)
        self.class_scripts: Dict[str, set] = defaultdict(set)
        self.class_top_level: Counter = Counter()
        self.class_nested: Counter = Counter()
        self.class_example: Dict[str, dict] = {}
        self.class_unknown_props: Dict[str, Counter] = defaultdict(Counter)
        self.prop_refs: Dict[Tuple[str, str], dict] = defaultdict(
            lambda: {"count": 0, "resolved": 0, "target_classes": Counter()})
        self.global_ref_src_class: Counter = Counter()
        self.global_ref_target_class: Counter = Counter()
        self.global_ref_src_prop: Counter = Counter()
        self.global_ref_total = 0
        self.global_ref_resolved = 0
        self.unresolved_ref_examples: List[dict] = []
        self.prop_type_counts: Counter = Counter()
        self.value_shape_counts: Counter = Counter()
        self.text_histories: Counter = Counter()
        self.text_tables: Counter = Counter()
        self.text_keys: set = set()
        self.text_localized_nonempty = 0
        self.text_source_nonempty = 0
        self.text_empty_key = 0
        self.text_occurrences = 0
        self.explicit_zero_int = 0
        self.explicit_zero_float = 0
        self.explicit_false = 0
        self.explicit_empty_string = 0
        self.explicit_empty_list = 0
        self.nonroot_unreferenced = 0
        self.nonroot_referenced_more_than_once = 0
        self.nonroot_reference_counts_ok = True

        self.expected_scripts: List[dict] = []
        self.all_run_script_refs: List[dict] = []
        self.all_unknown_exports: List[dict] = []
        self.all_backward_jumps: List[dict] = []
        self.script_reports = []
        self.unknown_occurrences = []

        for asset in self.assets:
            rel = asset.get("event_script_relative_path")
            ap = asset.get("asset_path")
            report = {
                "relative_path": rel,
                "asset_path": ap,
                "decoded_ok": True,
                "errors": [],
                "unknown_occurrences": [],
                "unresolved_run_scripts": [],
                "backward_jumps": [],
                "flags": [],
            }
            inv = self.inv_scripts_by_path.get(ap)
            if inv is None:
                self.fail(f"script {rel}: decoded asset not found in inventory event_script assets")
                report["decoded_ok"] = False
                report["errors"].append("not in inventory")
                self.script_reports.append(report)
                continue
            inv_script = inv.get("script")
            if not isinstance(inv_script, dict):
                self.fail(f"script {rel}: inventory asset has no script payload/order metadata")
                report["decoded_ok"] = False
                report["errors"].append("inventory script metadata missing")
                self.script_reports.append(report)
                continue
            self.equal(inv.get("event_script_relative_path"), rel, f"{rel}: inventory relative_path")
            self.equal(asset.get("event_script_directory"), inv.get("event_script_directory"),
                       f"{rel}: directory vs inventory")
            self.equal(asset.get("event_script_category"), inv.get("event_script_category"),
                       f"{rel}: category vs inventory")
            self.equal(asset.get("execution_order_export_indices"),
                       inv_script.get("execution_order_export_indices"), f"{rel}: decode order vs inventory")
            self.equal(asset.get("execution_order_names"), inv_script.get("execution_order_names"),
                       f"{rel}: execution_order_names vs inventory")

            exports = asset.get("exports", [])
            exports_by_idx = {e.get("export_index"): e for e in exports}
            if len(exports_by_idx) != len(exports):
                self.fail(f"script {rel}: duplicate export_index in decoded exports")
            if [e.get("export_index") for e in exports] != sorted(exports_by_idx):
                self.fail(f"script {rel}: decoded exports are not sorted by export_index")
            root_idx = asset.get("root_export_index")
            order_indices = asset.get("execution_order_export_indices", [])
            roots = [e for e in exports if e.get("class_name") == "CBS_ScriptAsset"]
            if len(roots) != 1 or not roots[0].get("is_root") or roots[0].get("export_index") != root_idx:
                self.fail(f"script {rel}: expected one root CBS_ScriptAsset at root_export_index={root_idx}")
                report["decoded_ok"] = False
                report["errors"].append("root export missing/mismatched")
                self.script_reports.append(report)
                continue
            root_export = roots[0]
            order_records = []
            for pos, idx in enumerate(order_indices):
                e = exports_by_idx.get(idx)
                if e is None:
                    self.fail(f"{rel}: execution_order_position={pos} references missing export {idx}")
                    continue
                if e.get("top_level_order") != pos:
                    self.fail(f"{rel}: export {idx} top_level_order={e.get('top_level_order')} != position {pos}")
                order_records.append({
                    "position": pos, "export_index": idx,
                    "name": e.get("name"), "class_name": e.get("class_name"),
                })
            top_tagged = sorted((e for e in exports if e.get("top_level_order") is not None),
                                key=lambda e: (e.get("top_level_order"), e.get("export_index")))
            if [e.get("export_index") for e in top_tagged] != order_indices:
                self.fail(f"{rel}: exports tagged with top_level_order do not match execution order")
            if asset.get("execution_order_names") != [e.get("name") for e in top_tagged]:
                self.fail(f"{rel}: execution_order_names do not match export names")
            root_props = {p.get("name"): p for p in root_export.get("properties", [])}
            commands_val = (root_props.get("Commands") or {}).get("value")
            root_ref_indices = [r.get("package_index", 0) - 1 for r in (commands_val or [])
                                if isinstance(r, dict)] if isinstance(commands_val, list) else []
            if root_ref_indices != order_indices:
                self.fail(f"{rel}: root Commands refs {root_ref_indices} != execution order {order_indices}")
            if not order_indices:
                self.fail(f"{rel}: empty execution order")

            local_ref_counts: Counter = Counter()
            local_script_text_keys: set = set()
            local_text_occ = 0
            local_text_ste = 0
            local_text_base = 0
            local_text_tables: Counter = Counter()
            local_cmd_counts: Counter = Counter()
            local_cond_counts: Counter = Counter()
            local_unknown: List[dict] = []
            local_run_refs: List[dict] = []
            export_inventory = []

            for e in exports:
                idx = e.get("export_index")
                cls = e.get("class_name")
                props = e.get("properties", [])
                export_inventory.append({
                    "export_index": idx,
                    "name": e.get("name"),
                    "class_name": cls,
                    "outer_export_index": e.get("outer_export_index"),
                    "top_level_order": e.get("top_level_order"),
                    "property_count": len(props),
                })
                if cls == "CBS_ScriptAsset":
                    schema_props = {p["name"] for p in schema_classes.get(cls, {}).get("properties", [])}
                    for p in props:
                        pname = p.get("name")
                        ptype = p.get("type", "")
                        self.prop_type_counts[ptype] += 1
                        if pname not in schema_props:
                            self.class_unknown_props[cls][pname] += 1
                        self.prop_present[(cls, pname)] += 1
                        cval = canon(p.get("value"))
                        self.prop_obs[(cls, pname)][cval] += 1
                        self.value_shape_counts[shape_of(p.get("value"))] += 1
                        self.prop_shapes[(cls, pname)][shape_of(p.get("value"))] += 1
                        for ref in iter_refs(p.get("value")):
                            pidx = ref.get("package_index")
                            target = exports_by_idx.get(pidx - 1) if isinstance(pidx, int) else None
                            ok = target is not None and target.get("name") == ref.get("name")
                            self.prop_refs[(cls, pname)]["count"] += 1
                            self.global_ref_src_class[cls] += 1
                            self.global_ref_src_prop[f"{cls}.{pname}"] += 1
                            self.global_ref_total += 1
                            if ok:
                                self.prop_refs[(cls, pname)]["resolved"] += 1
                                self.global_ref_resolved += 1
                                self.prop_refs[(cls, pname)]["target_classes"][target["class_name"]] += 1
                                self.global_ref_target_class[target["class_name"]] += 1
                                local_ref_counts[target["export_index"]] += 1
                            else:
                                if len(self.unresolved_ref_examples) < 20:
                                    self.unresolved_ref_examples.append({
                                        "script": rel, "export_index": idx, "class": cls,
                                        "property": pname, "ref": ref,
                                    })
                                self.fail(
                                    f"{rel}: unresolved reference export={idx} class={cls} "
                                    f"property={pname} ref={brief(ref, 140)}"
                                )
                    continue

                if cls not in schema_classes:
                    self.fail(f"{rel}: export {idx} uses class {cls!r} absent from event_command_schema.json")
                if "Condition" in str(cls):
                    local_cond_counts[cls] += 1
                else:
                    local_cmd_counts[cls] += 1
                self.class_exports[cls].append((asset, e))
                self.class_scripts[cls].add(rel)
                if e.get("top_level_order") is not None:
                    self.class_top_level[cls] += 1
                else:
                    self.class_nested[cls] += 1
                if cls not in self.class_example:
                    self.class_example[cls] = {
                        "script": rel, "export_index": idx, "name": e.get("name"),
                        "outer_export_index": e.get("outer_export_index"),
                        "top_level_order": e.get("top_level_order"), "properties": props,
                    }
                schema_props = {p["name"] for p in schema_classes.get(cls, {}).get("properties", [])}
                for p in props:
                    pname = p.get("name")
                    ptype = p.get("type", "")
                    self.prop_type_counts[ptype] += 1
                    if pname not in schema_props:
                        self.class_unknown_props[cls][pname] += 1
                    self.prop_present[(cls, pname)] += 1
                    cval = canon(p.get("value"))
                    self.prop_obs[(cls, pname)][cval] += 1
                    sh = shape_of(p.get("value"))
                    self.value_shape_counts[sh] += 1
                    self.prop_shapes[(cls, pname)][sh] += 1
                    for ref in iter_refs(p.get("value")):
                        pidx = ref.get("package_index")
                        target = exports_by_idx.get(pidx - 1) if isinstance(pidx, int) else None
                        ok = target is not None and target.get("name") == ref.get("name")
                        self.prop_refs[(cls, pname)]["count"] += 1
                        self.global_ref_src_class[cls] += 1
                        self.global_ref_src_prop[f"{cls}.{pname}"] += 1
                        self.global_ref_total += 1
                        if ok:
                            self.prop_refs[(cls, pname)]["resolved"] += 1
                            self.global_ref_resolved += 1
                            self.prop_refs[(cls, pname)]["target_classes"][target["class_name"]] += 1
                            self.global_ref_target_class[target["class_name"]] += 1
                            local_ref_counts[target["export_index"]] += 1
                        else:
                            if len(self.unresolved_ref_examples) < 20:
                                self.unresolved_ref_examples.append({
                                    "script": rel, "export_index": idx, "class": cls,
                                    "property": pname, "ref": ref,
                                })
                            self.fail(
                                f"{rel}: unresolved reference export={idx} class={cls} "
                                f"property={pname} ref={brief(ref, 140)}"
                            )
                    val = p.get("value")
                    if isinstance(val, bool) and val is False:
                        self.explicit_false += 1
                    elif isinstance(val, (int, float)) and not isinstance(val, bool):
                        if val == 0 or val == 0.0:
                            if isinstance(val, float):
                                self.explicit_zero_float += 1
                            else:
                                self.explicit_zero_int += 1
                    elif isinstance(val, str) and val == "":
                        self.explicit_empty_string += 1
                    elif isinstance(val, list) and len(val) == 0:
                        self.explicit_empty_list += 1
                    for ft in iter_ftexts(val):
                        self.text_histories[str(ft.get("history_type"))] += 1
                        local_text_occ += 1
                        if ft.get("history_type") == "StringTableEntry":
                            local_text_ste += 1
                            table = str(ft.get("table_id"))
                            key = str(ft.get("key"))
                            local_text_tables[table] += 1
                            self.text_tables[table] += 1
                            self.text_keys.add((table, key))
                            local_script_text_keys.add((table, key))
                            if not key:
                                self.text_empty_key += 1
                            if ft.get("localized_string"):
                                self.text_localized_nonempty += 1
                            if ft.get("source_string"):
                                self.text_source_nonempty += 1
                        else:
                            local_text_base += 1
                        self.text_occurrences += 1

                if cls in self.unknown_names:
                    rec = {
                        "script": rel, "export_index": idx, "name": e.get("name"),
                        "outer_export_index": e.get("outer_export_index"),
                        "top_level_order": e.get("top_level_order"),
                        "serialized_properties": len(props),
                    }
                    local_unknown.append(rec)
                    self.all_unknown_exports.append(rec)
                    if len(props) != 0:
                        self.fail(f"{rel}: unknown BP export {idx} ({cls}) has {len(props)} serialized properties")
                    bp_stem = cls[:-2] if cls.endswith("_C") else cls
                    report["unknown_occurrences"].append({
                        "script": rel, "export_index": idx, "name": e.get("name"),
                        "class_name": cls, "outer_export_index": e.get("outer_export_index"),
                        "top_level_order": e.get("top_level_order"),
                        "serialized_properties": len(props),
                        "handler_status": "generic_unknown", "schema_mapped": False,
                        "native_handler": None,
                        "bp_package": f"PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/EventScript/Command/{bp_stem}.uasset",
                    })
                    self.unknown_occurrences.append(report["unknown_occurrences"][-1])

                if cls == "CBS_Command_RunScript":
                    props_map = {p.get("name"): p.get("value") for p in props}
                    target_path = None
                    script_val = props_map.get("Script")
                    if isinstance(script_val, dict):
                        target_path = ((script_val.get("instanced_struct") or {})
                                       .get("properties", {}).get("Path"))
                    target_asset_path = None
                    target_export_name = None
                    if isinstance(target_path, str) and "." in target_path:
                        target_asset_path, target_export_name = target_path.rsplit(".", 1)
                    resolved = target_asset_path in self.asset_paths
                    if resolved:
                        target_asset = self.assets_by_path.get(target_asset_path)
                        target_names = {x.get("name") for x in (target_asset or {}).get("exports", [])}
                        if target_export_name not in target_names:
                            self.fail(
                                f"{rel}: RunScript export {idx} target asset exists ({target_asset_path}) "
                                f"but export name {target_export_name!r} is absent"
                            )
                    rec = {
                        "script": rel, "export_index": idx, "name": e.get("name"),
                        "outer_export_index": e.get("outer_export_index"),
                        "top_level_order": e.get("top_level_order"),
                        "target_path": target_path,
                        "target_asset_path": target_asset_path,
                        "target_export_name": target_export_name,
                        "resolved": resolved,
                        "sub_commands_serialized": len(props_map.get("SubCommands", []))
                        if isinstance(props_map.get("SubCommands"), list) else 0,
                    }
                    local_run_refs.append(rec)
                    self.all_run_script_refs.append(rec)
                    if not resolved:
                        report["unresolved_run_scripts"].append(rec)

                if cls == "CBS_Command_Jump":
                    pm = {p.get("name"): p.get("value") for p in props}
                    if pm.get("bBackward") is True:
                        bj = {
                            "script": rel, "export_index": idx, "label": pm.get("Label"),
                            "target_path": pm.get("TargetPath"), "bBackward": True,
                        }
                        self.all_backward_jumps.append(bj)
                        report["backward_jumps"].append(bj)

            # Per-asset reference bijection check.
            nonroot_indices = {e.get("export_index") for e in exports if not e.get("is_root")}
            for idx in nonroot_indices:
                c = local_ref_counts.get(idx, 0)
                if c == 0:
                    self.nonroot_unreferenced += 1
                    self.nonroot_reference_counts_ok = False
                    self.fail(f"{rel}: non-root export {idx} is never referenced")
                elif c > 1:
                    self.nonroot_referenced_more_than_once += 1
                    self.nonroot_reference_counts_ok = False
                    self.fail(f"{rel}: non-root export {idx} is referenced {c} times")
            for idx in local_ref_counts:
                if idx not in nonroot_indices:
                    self.nonroot_reference_counts_ok = False
                    self.fail(f"{rel}: reference points to non-nonroot export {idx}")

            flags = []
            if local_unknown:
                flags.append("contains_unknown_bp_command")
            if any(not r["resolved"] for r in local_run_refs):
                flags.append("contains_unresolved_run_script")
            if report["backward_jumps"]:
                flags.append("contains_backward_jump")
            report["flags"] = flags

            loc_summary = {
                "text_occurrences": local_text_occ,
                "string_table_entries": local_text_ste,
                "base_entries": local_text_base,
                "tables": sorted_counter(local_text_tables),
                "distinct_keys": len(local_script_text_keys),
                "keys": sorted(f"{t}:{k}" for t, k in local_script_text_keys),
            }
            expected_script = {
                "asset_path": ap,
                "relative_path": rel,
                "directory": asset.get("event_script_directory"),
                "category": asset.get("event_script_category"),
                "package_size": inv.get("package_size"),
                "package_sha256": inv.get("package_sha256"),
                "root_export_index": root_idx,
                "export_count": len(exports),
                "non_root_export_count": len(exports) - 1,
                "property_count": sum(len(e.get("properties", [])) for e in exports),
                "top_level_node_count": len(order_indices),
                "subobject_count": len(exports) - 1 - len(order_indices),
                "command_export_count": sum(local_cmd_counts.values()),
                "condition_export_count": sum(local_cond_counts.values()),
                "command_class_count": len(local_cmd_counts),
                "condition_class_count": len(local_cond_counts),
                "command_classes": sorted_counter(local_cmd_counts),
                "condition_classes": sorted_counter(local_cond_counts),
                "execution_order": order_records,
                "exports": export_inventory,
                "run_script_references": local_run_refs,
                "unknown_command_exports": local_unknown,
                "localization": loc_summary,
                "flags": flags,
                "decoded_reference": {
                    "file": "analysis/gameplay/event_scripts_decoded.json",
                    "asset_path": ap,
                    "export_indices": "all export values are keyed by exports[].export_index",
                },
            }
            self.expected_scripts.append(expected_script)
            self.script_reports.append(report)

        self.check(len(self.expected_scripts) == EXPECTED["scripts"],
                   f"validated scripts count {len(self.expected_scripts)} != {EXPECTED['scripts']}")
        self.facts["scripts"] = self.expected_scripts

    def observed_for(self, cls: str, prop: str) -> dict:
        total = len(self.class_exports.get(cls, []))
        present = int(self.prop_present.get((cls, prop), 0))
        values = self.prop_obs.get((cls, prop), Counter())
        return {
            "present": present,
            "omitted": total - present,
            "export_count": total,
            "distinct": len(values),
            "top_values": [
                {"value": clip(c, 120), "count": int(n)}
                for c, n in sorted(values.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
            ],
        }

    def compute_class_facts(self) -> None:
        known_reg: Dict[str, str] = {}
        for section in ("chobiscript_classes", "native_classes"):
            for rec in self.classes.get(section, {}).get("classes", []):
                reg = (rec.get("reflection") or {}).get("registration_func_va")
                if reg:
                    known_reg[rec["name"]] = reg.lower()
        self.known_reg = known_reg
        self.cmd_links = {
            n: enrich_exe_link(e, "command", known_reg)
            for n, e in self.exe_links.get("commands", {}).items()
        }
        self.cond_links = {
            n: enrich_exe_link(e, "condition", known_reg)
            for n, e in self.exe_links.get("conditions", {}).items()
        }

        def class_entry(name: str, kind: str) -> dict:
            sc = self.schema_classes[name]
            is_cond = kind == "condition"
            linked = self.cond_links.get(name) if is_cond else self.cmd_links.get(name)
            hmeta = self.handlers.get("classes", {}).get(name) if not is_cond else None
            total = len(self.class_exports.get(name, []))
            own_count = sc.get("own_property_count", 0)
            props_out = []
            for index, p in enumerate(sc.get("properties", [])):
                pname = p["name"]
                ptype = p["type"]
                key = (name, pname)
                present = int(self.prop_present.get(key, 0))
                obs_counter = self.prop_obs.get(key, Counter())
                shapes = self.prop_shapes.get(key, Counter())
                top_values = sorted(obs_counter.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
                pa = self.prop_refs.get(key)
                prop_entry = {
                    "index": index,
                    "name": pname,
                    "type": ptype,
                    "inherited": index >= own_count,
                    "observed": {
                        "present": present,
                        "omitted": total - present,
                        "distinct_values": len(obs_counter),
                        "shapes": sorted_counter(shapes),
                        "top_values": [
                            {"value": clip(cval, 140), "count": int(c)}
                            for cval, c in top_values
                        ],
                        "references": None if not pa else {
                            "count": pa["count"],
                            "resolved": pa["resolved"],
                            "target_classes": sorted_counter(pa["target_classes"]),
                        },
                    },
                    "resolved_type": dict(ptype),
                }
                resolved = prop_entry["resolved_type"]
                if ptype.get("enum") and ptype["enum"] in self.schema_enums:
                    resolved["enum_entries"] = self.schema_enums[ptype["enum"]]["entries"]
                if ptype.get("struct") and ptype["struct"] in self.schema_structs:
                    resolved["struct_schema"] = self.schema_structs[ptype["struct"]]["properties"]
                props_out.append(prop_entry)
            never = [p["name"] for p in sc.get("properties", [])
                     if self.prop_present.get((name, p["name"]), 0) == 0]
            return {
                "name": name,
                "kind": kind,
                "family": name.split("_")[0],
                "mapped": bool(sc.get("mapped")),
                "super_type": sc.get("super_type"),
                "mapping_chain": sc.get("mapping_chain", []),
                "schema": {
                    "own_property_count": own_count,
                    "total_property_count": sc.get("total_property_count", len(props_out)),
                    "properties": props_out,
                },
                "handler": None if hmeta is None else {
                    "status": hmeta.get("status"),
                    "origin": hmeta.get("origin"),
                    "category": hmeta.get("category"),
                    "event_kind": hmeta.get("event_kind"),
                    "reason": hmeta.get("reason"),
                },
                "exe": linked if linked is not None else {
                    "status": "no_native_handler",
                    "note": "Cooked BlueprintGeneratedClass; no native vtable/string in shipping executable (p38 interim handler index).",
                },
                "observed": {
                    "export_count": total,
                    "script_count": len(self.class_scripts.get(name, set())),
                    "scripts": sorted(self.class_scripts.get(name, set())),
                    "top_level_export_count": int(self.class_top_level.get(name, 0)),
                    "nested_export_count": int(self.class_nested.get(name, 0)),
                    "never_serialized_properties": never,
                    "unknown_serialized_properties": sorted_counter(self.class_unknown_props.get(name, Counter())),
                    "example": self.class_example.get(name),
                },
            }

        self.expected_command_entries = [class_entry(n, "command") for n in self.command_names]
        self.expected_condition_entries = [class_entry(n, "condition") for n in self.condition_names]

    def check_classes(self) -> None:
        cat_cmds = self.catalog.get("command_classes")
        cat_conds = self.catalog.get("condition_classes")
        if not isinstance(cat_cmds, list) or not isinstance(cat_conds, list):
            self.fail("catalog command_classes/condition_classes missing or not arrays")
            return
        self.equal([c.get("name") for c in cat_cmds if isinstance(c, dict)], self.command_names,
                   "catalog command_classes names/order")
        self.equal([c.get("name") for c in cat_conds if isinstance(c, dict)], self.condition_names,
                   "catalog condition_classes names/order")
        cat_cmd_by_name = {c.get("name"): c for c in cat_cmds if isinstance(c, dict)}
        cat_cond_by_name = {c.get("name"): c for c in cat_conds if isinstance(c, dict)}

        for kind, expected_list, cat_map in (
            ("command_classes", self.expected_command_entries, cat_cmd_by_name),
            ("condition_classes", self.expected_condition_entries, cat_cond_by_name),
        ):
            for expected in expected_list:
                name = expected["name"]
                actual = cat_map.get(name)
                if not isinstance(actual, dict):
                    self.fail(f"{kind}[{name}] missing from catalog")
                    continue
                core_keys = ("name", "kind", "family", "mapped", "super_type", "mapping_chain",
                             "schema", "handler", "exe", "observed")
                for key in core_keys:
                    self.equal(actual.get(key), expected[key], f"{kind}[{name}].{key}")
                allowed = set(core_keys) | {"semantics"}
                extra = sorted(set(actual) - allowed)
                if extra:
                    self.fail(f"{kind}[{name}] unexpected fields {extra}")
                sem = actual.get("semantics")
                if name in SEMANTICS_NAMES:
                    if not isinstance(sem, dict):
                        self.fail(f"{kind}[{name}].semantics missing")
                    else:
                        for field in ("confidence", "evidence", "behavior"):
                            if not isinstance(sem.get(field), str) or not sem.get(field):
                                self.fail(f"{kind}[{name}].semantics.{field} missing/empty")
                elif sem is not None:
                    self.fail(f"{kind}[{name}].semantics unexpected")

        # Exe links must cover every observed native class with matching schema/registration flags.
        for name in self.command_names:
            if name in self.unknown_names:
                entry = self.cmd_links.get(name)
                self.check(entry is None, f"unknown BP command {name} unexpectedly has exe sidecar link")
                continue
            entry = self.cmd_links.get(name)
            if entry is None:
                self.fail(f"command class {name} has no exe sidecar link")
            else:
                self.equal(entry.get("in_schema"), True, f"exe_links.commands[{name}].in_schema")
                self.equal(entry.get("in_handlers"), True, f"exe_links.commands[{name}].in_handlers")
                self.equal(entry.get("parent"), self.schema_classes[name].get("super_type"),
                           f"exe_links.commands[{name}].parent vs schema super_type")
        for name in self.condition_names:
            entry = self.cond_links.get(name)
            if entry is None:
                self.fail(f"condition class {name} has no exe sidecar link")
            else:
                self.equal(entry.get("in_schema"), True, f"exe_links.conditions[{name}].in_schema")
                self.equal(entry.get("parent"), self.schema_classes[name].get("super_type"),
                           f"exe_links.conditions[{name}].parent vs schema super_type")

    def check_scripts_and_globals(self) -> None:
        cat_scripts = self.catalog.get("scripts")
        if not isinstance(cat_scripts, list):
            self.fail("catalog.scripts missing or not an array")
            return
        self.equal(len(cat_scripts), EXPECTED["scripts"], "catalog.scripts length")
        cat_by_rel = {s.get("relative_path"): s for s in cat_scripts if isinstance(s, dict)}
        self.equal(len(cat_by_rel), len(cat_scripts), "catalog.scripts unique relative_path")
        self.equal([s.get("relative_path") for s in cat_scripts if isinstance(s, dict)],
                   [s["relative_path"] for s in self.expected_scripts], "catalog.scripts order")
        for expected in self.expected_scripts:
            rel = expected["relative_path"]
            actual = cat_by_rel.get(rel)
            if not isinstance(actual, dict):
                self.fail(f"catalog.scripts missing {rel}")
                continue
            extra = sorted(set(actual) - set(expected))
            if extra:
                self.fail(f"script {rel}: unexpected fields {extra}")
            for key, value in expected.items():
                self.equal(actual.get(key), value, f"script {rel}.{key}")

        # execution_order_integrity
        total_top = sum(len(a.get("execution_order_export_indices", [])) for a in self.assets)
        total_exports = sum(len(a.get("exports", [])) for a in self.assets)
        total_props = sum(len(e.get("properties", [])) for a in self.assets for e in a.get("exports", []))
        root_ok = True
        for a in self.assets:
            root = next((e for e in a.get("exports", []) if e.get("is_root")), None)
            if root is None:
                root_ok = False
                continue
            cmd = next((p.get("value") for p in root.get("properties", []) if p.get("name") == "Commands"), [])
            if not isinstance(cmd, list) or [r.get("package_index", 0) - 1 for r in cmd] != a.get("execution_order_export_indices"):
                root_ok = False
        self.check(root_ok, "root Commands property refs do not equal execution order for every script")
        if total_top == 0:
            self.fail("some/all scripts have empty execution order")
        expected_exec = {
            "scripts": len(self.assets),
            "exports_total": total_exports,
            "root_exports": len(self.assets),
            "non_root_exports": total_exports - len(self.assets),
            "properties_total": total_props,
            "top_level_nodes": total_top,
            "subobjects": total_exports - len(self.assets) - total_top,
            "decoded_order_matches_inventory": True,
            "top_level_order_matches_execution_position": True,
            "execution_order_names_match_exports": True,
            "total_order_entries_checked": total_top,
            "empty_execution_orders": 0,
            "root_property_refs_equal_execution_order": True,
            "rule": (
                "CBS_ScriptAsset root export Commands array and each export's top_level_order encode the authored "
                "top-level order; execution_order is the 0-based sequence used by the script VM."
            ),
        }
        self.equal(self.catalog.get("execution_order_integrity"), expected_exec, "catalog.execution_order_integrity")

        # references
        top_targets = [
            {"class_name": k, "references": int(v)}
            for k, v in sorted(self.global_ref_target_class.items(), key=lambda kv: (-kv[1], kv[0]))[:20]
        ]
        random_candidates: Counter = Counter()
        for a in self.assets:
            by_idx = {e.get("export_index"): e for e in a.get("exports", [])}
            for e in a.get("exports", []):
                if e.get("class_name") != "CBS_Command_Random":
                    continue
                for p in e.get("properties", []):
                    if p.get("name") != "Candidates":
                        continue
                    for ref in iter_refs(p.get("value")):
                        target = by_idx.get(ref.get("package_index", 0) - 1)
                        if target is not None:
                            random_candidates[target.get("class_name")] += 1
        expected_refs = {
            "rule": "Object references are {package_index, name}; export_index = package_index - 1 in the same script's exports array.",
            "total_reference_instances": self.global_ref_total,
            "resolved_reference_instances": self.global_ref_resolved,
            "unresolved_reference_instances": self.global_ref_total - self.global_ref_resolved,
            "unresolved_examples": self.unresolved_ref_examples,
            "all_non_root_exports_referenced_exactly_once": bool(self.nonroot_reference_counts_ok),
            "unreferenced_non_root_exports": self.nonroot_unreferenced,
            "multiply_referenced_non_root_exports": self.nonroot_referenced_more_than_once,
            "by_source_class": sorted_counter(self.global_ref_src_class),
            "by_target_class": sorted_counter(self.global_ref_target_class),
            "by_source_property": sorted_counter(self.global_ref_src_prop),
            "top_targets": top_targets,
            "random_candidate_target_classes": sorted_counter(random_candidates),
        }
        self.equal(self.catalog.get("references"), expected_refs, "catalog.references")
        self.equal(self.global_ref_total, EXPECTED["object_reference_instances"], "reference instance count")
        self.equal(self.global_ref_resolved, EXPECTED["object_reference_resolved"], "resolved reference count")
        self.check(self.nonroot_reference_counts_ok, "non-root export reference bijection failed")

        # localization
        expected_loc = {
            "text_occurrences": self.text_occurrences,
            "history_types": sorted_counter(self.text_histories),
            "string_table_entries": self.text_histories.get("StringTableEntry", 0),
            "base_entries": self.text_histories.get("Base", 0),
            "distinct_tables": len(self.text_tables),
            "table_occurrences": sorted_counter(self.text_tables),
            "distinct_table_key_pairs": len(self.text_keys),
            "empty_keys": self.text_empty_key,
            "localized_string_nonempty": self.text_localized_nonempty,
            "source_string_nonempty": self.text_source_nonempty,
            "note": (
                "Cooked script exports store FText references (table_id/key) with empty source/localized strings; "
                "text is resolved through DA_LocalizeTextData_* tables (see analysis/gameplay/event_scripts.json localization)."
            ),
        }
        self.equal(self.catalog.get("localization"), expected_loc, "catalog.localization")
        self.equal(self.text_occurrences, EXPECTED["text_occurrences"], "localization text occurrences")
        self.equal(self.text_histories.get("StringTableEntry", 0), EXPECTED["text_string_table_entries"],
                   "localization StringTableEntry count")
        self.equal(self.text_histories.get("Base", 0), EXPECTED["text_base_entries"], "localization Base count")
        self.equal(len(self.text_tables), EXPECTED["text_distinct_tables"], "localization distinct tables")
        self.equal(len(self.text_keys), EXPECTED["text_distinct_table_key_pairs"],
                   "localization distinct table:key pairs")
        self.equal(self.text_empty_key, EXPECTED["text_empty_keys"], "localization empty keys")

        # property_type_system
        schema_kind_counts: Counter = Counter()
        for sc in self.schema_classes.values():
            for p in sc.get("properties", []):
                schema_kind_counts[p["type"]["kind"]] += 1
        detached_stats = self.oracle.get("stats", {})
        expected_type_system = {
            "schema_property_kind_counts": sorted_counter(schema_kind_counts),
            "observed_serialized_property_type_counts": sorted_counter(self.prop_type_counts),
            "observed_value_shape_counts": sorted_counter(self.value_shape_counts),
            "decoded_instanced_struct_stats": {
                k: v for k, v in sorted(detached_stats.items()) if k.startswith("instanced_type:")},
            "decoded_struct_fallback_stats": {
                k: v for k, v in sorted(detached_stats.items()) if k.startswith("struct_fallback:")},
            "text_history_stats": {
                k: v for k, v in sorted(detached_stats.items()) if k.startswith("text_history:")},
            "explicit_serialized_literal_counts": {
                "int_zero": self.explicit_zero_int,
                "float_zero": self.explicit_zero_float,
                "bool_false": self.explicit_false,
                "empty_string": self.explicit_empty_string,
                "empty_list": self.explicit_empty_list,
            },
        }
        self.equal(self.catalog.get("property_type_system"), expected_type_system, "catalog.property_type_system")

        # command_schema block copies the committed schema
        expected_schema = {
            "schema_id": self.schema.get("schema"),
            "source": self.schema.get("source"),
            "mappings": self.schema.get("mappings"),
            "counts": self.schema.get("counts"),
            "root_class": self.schema_classes.get("CBS_ScriptAsset"),
            "structs": self.schema_structs,
            "enums": self.schema_enums,
            "note": (
                "Command and condition class schemas (properties, inherited flags, resolved enum/struct types) are under "
                "command_classes[] and condition_classes[]; 215 = 1 root + 173 commands + 41 conditions and all 215 are "
                "mapped except the 4 BP commands."
            ),
        }
        self.equal(self.catalog.get("command_schema"), expected_schema, "catalog.command_schema")

    def check_bp_and_unknown(self) -> None:
        bp = self.bp
        packages = bp.get("packages", [])
        self.equal(bp.get("schema"), "dgps4.bp_command_bytecode/1", "bp_bytecode.schema")
        self.equal(bp.get("package_count"), len(packages), "bp_bytecode.package_count")
        self.equal(len(packages), EXPECTED["bp_packages"], "bp_bytecode packages length")
        bp_summaries: Dict[str, dict] = {}
        total_funcs = 0
        total_exprs = 0
        for pkg in packages:
            summary = summarize_bp_package(pkg)
            bp_summaries[str(pkg.get("file"))] = summary
            total_funcs += summary["function_count"]
            total_exprs += summary["bytecode_expression_count"]
        self.equal(total_funcs, EXPECTED["bp_functions"], "bp_bytecode total function count")
        self.equal(total_exprs, EXPECTED["bp_bytecode_expressions"], "bp_bytecode total bytecode_expression_count")
        self.equal(bp.get("function_count"), total_funcs, "bp_bytecode.function_count")
        self.equal(bp.get("bytecode_expression_count"), total_exprs, "bp_bytecode.bytecode_expression_count")
        self.equal(len(bp_summaries), EXPECTED["bp_packages"], "bp_bytecode unique package files")
        self.equal(len(set(bp_summaries)), EXPECTED["bp_packages"], "bp_bytecode file count")
        self.stem_to_summary = {}
        for file_path, summary in bp_summaries.items():
            stem = Path(file_path).stem
            self.stem_to_summary[stem] = summary
        self.equal(len(self.stem_to_summary), EXPECTED["bp_packages"], "bp_bytecode unique package stems")

        unknown_cat = self.catalog.get("unknown_command_classes")
        if not isinstance(unknown_cat, list):
            self.fail("catalog.unknown_command_classes missing or not an array")
            return
        self.equal(len(unknown_cat), EXPECTED["unknown_command_classes"],
                   "catalog unknown_command_classes length")
        self.equal([u.get("name") for u in unknown_cat if isinstance(u, dict)],
                   self.unknown_names, "catalog unknown_command_classes names/order")
        cat_by_name = {u.get("name"): u for u in unknown_cat if isinstance(u, dict)}
        total_unknown = 0
        for name in self.unknown_names:
            occurrences = sorted(
                [
                    {
                        "script": a.get("event_script_relative_path"),
                        "export_index": e.get("export_index"),
                        "name": e.get("name"),
                        "outer_export_index": e.get("outer_export_index"),
                        "top_level_order": e.get("top_level_order"),
                    }
                    for a in self.assets
                    for e in a.get("exports", [])
                    if e.get("class_name") == name
                ],
                key=lambda x: (x["script"], x["export_index"]),
            )
            total_unknown += len(occurrences)
            stem = name[:-2] if name.endswith("_C") else name
            expected = {
                "name": name,
                "family": "BP",
                "kind": "command",
                "schema_mapped": False,
                "handler_status": "generic_unknown",
                "observed_export_count": len(occurrences),
                "script_count": len({o["script"] for o in occurrences}),
                "serialized_property_count": 0,
                "occurrences": occurrences,
                "native_handler": None,
                "bp_package": self.stem_to_summary.get(stem),
            }
            actual = cat_by_name.get(name)
            if not isinstance(actual, dict):
                self.fail(f"unknown_command_classes missing {name}")
                continue
            for key, value in expected.items():
                self.equal(actual.get(key), value, f"unknown_command_classes[{name}].{key}")
            if not isinstance(actual.get("bytecode_behavior_summary"), str) or len(actual["bytecode_behavior_summary"]) < 30:
                self.fail(f"unknown_command_classes[{name}].bytecode_behavior_summary missing/short")
            self.equal(actual.get("confidence"), "bytecode_inspection_only",
                       f"unknown_command_classes[{name}].confidence")
            if not isinstance(actual.get("missing_evidence"), str) or len(actual["missing_evidence"]) < 20:
                self.fail(f"unknown_command_classes[{name}].missing_evidence missing/short")
        self.equal(total_unknown, EXPECTED["unknown_command_exports"], "unknown command export count")
        self.equal(len(self.all_unknown_exports), EXPECTED["unknown_command_exports"],
                   "recomputed unknown command export count")

        used_stems = {n[:-2] if n.endswith("_C") else n for n in self.unknown_names}
        unused_stems = sorted(stem for stem in self.stem_to_summary if stem not in used_stems)
        self.unused_stems = unused_stems
        self.equal(len(unused_stems), EXPECTED["unused_bp_packages"], "unused cooked BP package count")
        unused_cat = self.catalog.get("unused_cooked_bp_packages")
        if not isinstance(unused_cat, list):
            self.fail("catalog.unused_cooked_bp_packages missing or not an array")
            return
        self.equal(len(unused_cat), len(unused_stems), "catalog unused_cooked_bp_packages length")
        for stem, actual in zip(unused_stems, unused_cat):
            expected = {
                "package": stem + ".uasset",
                "class_name": stem + "_C",
                "observed_export_count": 0,
                "bp_package": self.stem_to_summary[stem],
            }
            for key, value in expected.items():
                self.equal(actual.get(key), value, f"unused_cooked_bp_packages[{stem}].{key}")
            if not isinstance(actual.get("bytecode_behavior_summary"), str) or len(actual["bytecode_behavior_summary"]) < 30:
                self.fail(f"unused_cooked_bp_packages[{stem}].bytecode_behavior_summary missing/short")
            self.equal(actual.get("confidence"), "bytecode_inspection_only",
                       f"unused_cooked_bp_packages[{stem}].confidence")
        self.equal(sorted(self.exe_links.get("bp_unknown_no_native_handler", [])), self.unknown_names,
                   "exe_links.bp_unknown_no_native_handler")

    def check_missing_and_anomalies(self) -> None:
        missing_refs = [r for r in self.all_run_script_refs if not r["resolved"]]
        missing_target_assets = missing_refs[-1]["target_asset_path"] if missing_refs else None
        similar_existing = sorted(
            ap for ap in self.asset_paths
            if missing_target_assets and Path(missing_target_assets).stem.rsplit("_", 1)[0] in ap
        )
        similar_ref_by = sorted({
            r["script"] for r in self.all_run_script_refs
            if r["target_asset_path"] and r["target_asset_path"].endswith("CS_EVENT_060_01")
        })
        expected_missing = {
            "run_script_export_count": len(self.all_run_script_refs),
            "resolved_count": len(self.all_run_script_refs) - len(missing_refs),
            "unresolved_count": len(missing_refs),
            "distinct_target_assets": len({r["target_asset_path"] for r in self.all_run_script_refs}),
            "distinct_resolved_target_assets": len({
                r["target_asset_path"] for r in self.all_run_script_refs if r["resolved"]}),
            "sub_commands_serialized_total": sum(r["sub_commands_serialized"] for r in self.all_run_script_refs),
            "unresolved": missing_refs,
            "native_missing_target_behavior": {
                "confidence": "confirmed_against_decompiled_handler",
                "evidence": "CBS_Command_RunScript_Execute 0x14448eb60 (p38 interim decompiled cmd_runscript.c)",
                "behavior": (
                    "Resolver call 0x144484390 returns null for an absent target; Execute logs the diagnostic literal "
                    "UNK_14756c310, does not push the nested script, and returns 0. It performs no fallback redirect or alias."
                ),
            },
            "non_aliasing_note": (
                "The similarly named CS_EVENT_060_01 does exist but the missing reference names CS_EVENT_060_00; "
                "aliasing it would invent behavior. The defect is preserved verbatim."
            ),
            "similar_existing_assets": similar_existing,
            "similar_existing_asset_referenced_by": similar_ref_by,
        }
        self.equal(self.catalog.get("missing_targets"), expected_missing, "catalog.missing_targets")
        self.equal(len(self.all_run_script_refs), EXPECTED["run_script_exports"], "RunScript export count")
        self.equal(len(self.all_run_script_refs) - len(missing_refs), EXPECTED["run_script_resolved"],
                   "RunScript resolved count")
        self.equal(len(missing_refs), EXPECTED["run_script_unresolved"], "RunScript unresolved count")
        self.equal(expected_missing["distinct_target_assets"], EXPECTED["run_script_distinct_targets"],
                   "RunScript distinct target assets")
        self.equal(expected_missing["distinct_resolved_target_assets"],
                   EXPECTED["run_script_distinct_resolved_targets"], "RunScript distinct resolved target assets")
        if missing_refs:
            self.equal(missing_refs[0].get("script"), "Search/CS_Serach_ConfirmFinishSearch",
                       "unresolved RunScript script")
            self.equal(missing_refs[0].get("export_index"), 44, "unresolved RunScript export index")
            self.equal(missing_refs[0].get("target_asset_path"),
                       "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00",
                       "unresolved RunScript target asset")

        # Switch/Case anomaly list reproduced independently.
        expected_switch = []
        for asset in self.assets:
            rel = asset.get("event_script_relative_path")
            by_idx = {e.get("export_index"): e for e in asset.get("exports", [])}
            for e in asset.get("exports", []):
                if e.get("class_name") != "CBS_Command_Switch":
                    continue
                pm = {p.get("name"): p.get("value") for p in e.get("properties", [])}
                cases_detail = []
                has_result = False
                has_other = False
                default_case_indices = []
                for ref in pm.get("Cases", []):
                    case_e = by_idx.get(ref.get("package_index", 0) - 1)
                    case_pm = {p.get("name"): p.get("value") for p in (case_e or {}).get("properties", [])}
                    conds = []
                    for cref in case_pm.get("Conditions", []):
                        ce = by_idx.get(cref.get("package_index", 0) - 1)
                        if ce is None:
                            self.fail(f"{rel}: switch {e.get('export_index')} case condition ref unresolved")
                            continue
                        conds.append({
                            "class_name": ce.get("class_name"),
                            "export_index": ce.get("export_index"),
                            "properties": {p.get("name"): p.get("value") for p in ce.get("properties", [])},
                        })
                    cd = {
                        "case_export_index": (case_e or {}).get("export_index"),
                        "conditions_present": "Conditions" in case_pm,
                        "condition_count": len(conds),
                        "conditions": conds,
                        "commands_present": "Commands" in case_pm,
                        "commands_count": len(case_pm.get("Commands", []))
                        if isinstance(case_pm.get("Commands"), list) else 0,
                    }
                    cases_detail.append(cd)
                    cls_names = [c["class_name"] for c in cd["conditions"]]
                    if any("ResultIndex" in str(c) for c in cls_names):
                        has_result = True
                    if any("ResultIndex" not in str(c) for c in cls_names):
                        has_other = True
                    if cd["condition_count"] == 0:
                        default_case_indices.append((case_e or {}).get("export_index"))
                mixes = has_result and has_other
                is_special = (
                    (str(rel).endswith("CS_EVENT_220_00") and e.get("export_index") == 70)
                    or (str(rel).endswith("CS_EVENT_230_00") and e.get("export_index") == 131)
                    or ("FamTalk" in str(rel) and e.get("export_index") in (263, 264, 265, 266, 267, 268, 269, 270))
                    or mixes
                )
                if is_special:
                    if has_result and has_other:
                        pattern = "mixed_result_index_and_other_conditions"
                    elif has_result and default_case_indices:
                        pattern = "result_index_with_default"
                    elif has_result:
                        pattern = "result_index_only"
                    elif has_other and default_case_indices:
                        pattern = "other_conditions_with_default"
                    else:
                        pattern = "other_conditions"
                    expected_switch.append({
                        "script": rel,
                        "switch_export_index": e.get("export_index"),
                        "top_level_order": e.get("top_level_order"),
                        "outer_export_index": e.get("outer_export_index"),
                        "case_count": len(cases_detail),
                        "has_result_index_condition": has_result,
                        "has_other_condition": has_other,
                        "has_default_case_without_conditions": bool(default_case_indices),
                        "default_case_export_indices": default_case_indices,
                        "mixes_result_index_with_other_conditions": mixes,
                        "pattern": pattern,
                        "cases": cases_detail,
                        "evidence_note": SWITCH_EVIDENCE_NOTE,
                    })
        self.equal(len(expected_switch), EXPECTED["switch_case_anomalies"], "switch anomaly count")
        self.equal(len(self.all_backward_jumps), EXPECTED["backward_jump_exports"], "backward jump count")

        expected_anomalies = {
            "switch_case_anomalies": expected_switch,
            "backward_jumps": self.all_backward_jumps,
            "missing_run_script_target": expected_missing,
            "unknown_bp_command_exports": len(self.all_unknown_exports),
            "unused_bp_packages": EXPECTED["unused_bp_packages"],
            "duplicate_export_names_note": (
                "Export names may repeat within a script (subobject instances); references always use {package_index,name}."
            ),
        }
        self.equal(self.catalog.get("anomalies"), expected_anomalies, "catalog.anomalies")

    def check_defaults(self) -> None:
        defaults = self.catalog.get("defaults_and_omissions")
        if not isinstance(defaults, dict):
            self.fail("catalog.defaults_and_omissions missing or not an object")
            return
        expected_keys = {
            "serialization_model", "native_ctor_defaults", "ctor_correction_note",
            "observed_literal_counts", "never_serialized_by_class",
            "never_serialized_property_frequency", "case_studies",
            "hide_comic_blackout_wait_true_exports", "backward_jump_exports",
        }
        self.equal(set(defaults), expected_keys, "catalog.defaults_and_omissions keys")
        self.equal(len(defaults.get("serialization_model", [])), 4, "serialization_model length")
        for item in defaults.get("serialization_model", []):
            if not isinstance(item, dict) or not all(isinstance(item.get(k), str) and item.get(k)
                                                     for k in ("claim", "confidence", "evidence")):
                self.fail(f"serialization_model entry malformed: {brief(item)}")

        def enum_ordinal(enum_name: str, value: Any) -> Optional[int]:
            entries = self.schema_enums.get(enum_name, {}).get("entries", [])
            by_name = {e["name"]: int(e["value"]) for e in entries}
            if isinstance(value, bool):
                return None
            if isinstance(value, int):
                return value
            if isinstance(value, str):
                text = value
                if "::" in text:
                    text = text.split("::", 1)[1]
                if text.endswith(")") and "(" in text:
                    name_part, _, num_part = text[:-1].partition("(")
                    if name_part in by_name:
                        return by_name[name_part]
                    try:
                        return int(num_part)
                    except ValueError:
                        return None
                return by_name.get(text)
            return None

        def value_equals_default(schema_prop: Optional[dict], default_val: Any, decoded_val: Any) -> bool:
            kind = (schema_prop or {}).get("type", {}).get("kind")
            if kind == "EnumProperty":
                enum_name = schema_prop["type"].get("enum")
                a = enum_ordinal(enum_name, default_val) if enum_name else None
                b = enum_ordinal(enum_name, decoded_val) if enum_name else None
                return a is not None and b is not None and a == b
            if kind == "BoolProperty":
                return isinstance(default_val, bool) and isinstance(decoded_val, bool) and default_val == decoded_val
            if kind == "FloatProperty":
                if isinstance(default_val, bool) or isinstance(decoded_val, bool):
                    return False
                if isinstance(default_val, (int, float)) and isinstance(decoded_val, (int, float)):
                    return abs(float(default_val) - float(decoded_val)) < 1e-6
                return False
            if kind == "IntProperty":
                if isinstance(default_val, bool) or isinstance(decoded_val, bool):
                    return False
                return isinstance(default_val, int) and isinstance(decoded_val, int) and default_val == decoded_val
            if kind == "ArrayProperty":
                return isinstance(default_val, list) and isinstance(decoded_val, list) and default_val == decoded_val
            if kind in ("NameProperty", "StrProperty"):
                return isinstance(default_val, str) and isinstance(decoded_val, str) and default_val == decoded_val
            if kind in ("StructProperty", "ObjectProperty"):
                return default_val is None and decoded_val is None
            return default_val == decoded_val

        ctor_expected = []
        for cdef in self.exe_links.get("ctor_defaults", []):
            cls_name = cdef["class"]
            schema_props = {p["name"]: p for p in self.schema_classes[cls_name]["properties"]}
            fields_out = []
            for f in cdef.get("fields", []):
                prop_name = f["property"]
                obs = self.observed_for(cls_name, prop_name)
                default_val = f.get("value")
                schema_prop = schema_props.get(prop_name)
                comparable = True
                if schema_prop is None:
                    comparable = False
                elif schema_prop.get("type", {}).get("kind") == "StructProperty" and default_val is not None:
                    # Raw struct dwords (e.g. Color 0xff000000) have no decoded
                    # comparison representation; only assert consistency when no
                    # explicit value was serialized.
                    comparable = False
                matches = 0
                if comparable:
                    for cval, n in self.prop_obs.get((cls_name, prop_name), Counter()).items():
                        try:
                            dv = json.loads(cval)
                        except Exception:
                            continue
                        if value_equals_default(schema_prop, default_val, dv):
                            matches += n
                else:
                    matches = None
                fld = dict(f)
                fld["observed"] = obs
                fld["default_comparison_supported"] = comparable
                fld["explicit_present_equals_default"] = matches
                if comparable:
                    fld["omission_consistent_with_ctor_default"] = (matches == 0)
                else:
                    fld["omission_consistent_with_ctor_default"] = (obs["present"] == 0)
                fields_out.append(fld)
            ctor_expected.append({
                "class": cls_name,
                "ctor_va": cdef.get("ctor_va"),
                "evidence": cdef.get("evidence"),
                "fields": fields_out,
            })
        self.equal(len(ctor_expected), EXPECTED["ctor_classes"], "ctor defaults class count")
        self.equal(defaults.get("native_ctor_defaults"), ctor_expected, "defaults.native_ctor_defaults")
        note = defaults.get("ctor_correction_note")
        if not isinstance(note, str) or not all(tok in note for tok in ("0x14448f210", "0x14448f1b0", "Weight", "Wait")):
            self.fail("defaults.ctor_correction_note missing Weight/Wait ctor correction evidence")

        literal_counts = {
            "int_zero": self.explicit_zero_int,
            "float_zero": self.explicit_zero_float,
            "bool_false": self.explicit_false,
            "empty_string": self.explicit_empty_string,
            "empty_list": self.explicit_empty_list,
        }
        self.equal(defaults.get("observed_literal_counts"), literal_counts,
                   "defaults.observed_literal_counts")

        never_by_class: Dict[str, List[str]] = {}
        never_totals: Counter = Counter()
        for name in self.command_names + self.condition_names:
            never = [p["name"] for p in self.schema_classes[name].get("properties", [])
                     if self.prop_present.get((name, p["name"]), 0) == 0]
            if never:
                never_by_class[name] = never
                for p in never:
                    never_totals[p] += 1
        self.equal(len(never_by_class), EXPECTED["never_serialized_classes"],
                   "never-serialized class count")
        self.equal(defaults.get("never_serialized_by_class"), never_by_class,
                   "defaults.never_serialized_by_class")
        self.equal(defaults.get("never_serialized_property_frequency"), sorted_counter(never_totals),
                   "defaults.never_serialized_property_frequency")

        case_studies = defaults.get("case_studies", [])
        self.equal(len(case_studies), EXPECTED["case_studies"], "defaults.case_studies length")
        self.equal([cs.get("class") for cs in case_studies if isinstance(cs, dict)],
                   CASE_STUDY_CLASSES, "defaults.case_studies classes/order")
        base_props = {"RequiredContextClass", "ActiveInstance", "TimerWorld"}
        for cs in case_studies:
            cls = cs.get("class") if isinstance(cs, dict) else None
            if cls not in self.schema_classes:
                self.fail(f"case study class {cls!r} not in schema")
                continue
            for field in ("title", "default", "confidence", "evidence", "behavior"):
                if not isinstance(cs.get(field), str) or not cs.get(field):
                    self.fail(f"case_study {cls}.{field} missing/empty")
            prop_names = [p["name"] for p in self.schema_classes[cls].get("properties", [])
                          if p["name"] not in base_props]
            expected_obs = {p: self.observed_for(cls, p) for p in prop_names}
            self.equal(cs.get("observed"), expected_obs, f"case_study {cls}.observed")

        wait_true = []
        for a in self.assets:
            for e in a.get("exports", []):
                if e.get("class_name") == "BCS_ChobiCommand_HideComicBlackOut":
                    pm = {p.get("name"): p.get("value") for p in e.get("properties", [])}
                    if pm.get("Wait") is True:
                        wait_true.append({
                            "script": a.get("event_script_relative_path"),
                            "export_index": e.get("export_index"),
                            "outer_export_index": e.get("outer_export_index"),
                            "top_level_order": e.get("top_level_order"),
                        })
        self.equal(defaults.get("hide_comic_blackout_wait_true_exports"), wait_true,
                   "defaults.hide_comic_blackout_wait_true_exports")
        self.equal(defaults.get("backward_jump_exports"), self.all_backward_jumps,
                   "defaults.backward_jump_exports")

    def check_exe_evidence(self) -> None:
        expected_sidecar = {
            "path": "analysis/gameplay/eventscript_exe_links.json",
            "schema": self.exe_links.get("schema"),
            "sources": self.exe_links.get("sources"),
            "validation": self.exe_links.get("validation"),
        }
        ee = self.catalog.get("exe_evidence")
        if not isinstance(ee, dict):
            self.fail("catalog.exe_evidence missing or not an object")
            return
        self.equal(ee.get("sidecar"), expected_sidecar, "exe_evidence.sidecar")
        self.equal(ee.get("vm_core"), self.exe_links.get("vm_core", []), "exe_evidence.vm_core")
        self.equal(len(self.exe_links.get("vm_core", [])), EXPECTED["vm_core_entries"],
                   "exe_links vm_core entry count")
        ctor_count = len(self.exe_links.get("ctor_defaults", []))
        cds = ee.get("constructor_defaults_summary")
        if not isinstance(cds, dict):
            self.fail("exe_evidence.constructor_defaults_summary missing")
        else:
            self.equal(cds.get("classes_with_ctor_defaults"), ctor_count,
                       "exe_evidence.constructor_defaults_summary.classes_with_ctor_defaults")
            if not isinstance(cds.get("source"), str) or not cds["source"]:
                self.fail("exe_evidence.constructor_defaults_summary.source missing/empty")
        cn = ee.get("condition_negation")
        if not isinstance(cn, dict) or cn.get("field") != "bNegate" or not cn.get("evidence"):
            self.fail("exe_evidence.condition_negation malformed")
        notes = ee.get("provenance_notes")
        if not isinstance(notes, list) or len(notes) != 4 or not all(isinstance(x, str) and x for x in notes):
            self.fail("exe_evidence.provenance_notes malformed (expected 4 non-empty strings)")
        elif not any("249/255" in x and "6" in x for x in notes):
            self.fail("exe_evidence.provenance_notes does not record 249/255 agreement and 6 differences")

        ex = self.exe_links
        self.equal(ex.get("schema"), "dgps4.eventscript_exe_links/1", "exe_links.schema")
        val = ex.get("validation", {})
        self.equal(val.get("slot84_offset"), "0x2a0", "exe_links.validation.slot84_offset")
        self.equal(val.get("slot84_checked"), EXPECTED["exe_checked_classes"], "exe_links slot84_checked")
        self.equal(val.get("slot84_matches_handler_index"), EXPECTED["exe_checked_classes"],
                   "exe_links slot84_matches_handler_index")
        self.equal(val.get("slot84_mismatches"), [], "exe_links slot84_mismatches")
        self.equal(val.get("ctor_vtable_lea_checked"), EXPECTED["exe_checked_classes"],
                   "exe_links ctor_vtable_lea_checked")
        self.equal(val.get("ctor_vtable_lea_matches"), EXPECTED["exe_checked_classes"],
                   "exe_links ctor_vtable_lea_matches")
        self.equal(val.get("ctor_vtable_lea_mismatches"), [], "exe_links ctor_vtable_lea_mismatches")
        self.equal(val.get("registration_checked_against_classes_json"), EXPECTED["exe_checked_classes"],
                   "exe_links registration_checked")
        self.equal(val.get("registration_matches_classes_json"), EXPECTED["exe_checked_classes"],
                   "exe_links registration_matches")
        self.equal(val.get("registration_mismatch_count"), 0, "exe_links registration_mismatch_count")
        self.equal(val.get("classes_not_in_classes_json"), [], "exe_links classes_not_in_classes_json")
        p09 = val.get("p09_interim_comparison", {})
        self.equal(p09.get("classes_in_both"), EXPECTED["exe_checked_classes"], "p09 classes_in_both")
        self.equal(p09.get("execute_va_agree"), EXPECTED["p09_agree"], "p09 execute_va_agree")
        self.equal(p09.get("execute_va_differ"), EXPECTED["p09_differ"], "p09 execute_va_differ")
        disagreements = p09.get("disagreements", [])
        self.equal(len(disagreements), EXPECTED["p09_differ"], "p09 disagreements length")
        all_links = {}
        all_links.update(ex.get("commands", {}))
        all_links.update(ex.get("conditions", {}))
        for d in disagreements:
            name = d.get("name")
            entry = all_links.get(name)
            if entry is None:
                self.fail(f"p09 disagreement references unknown class {name}")
                continue
            side_va = entry.get("execute_va") or entry.get("evaluate_va")
            self.equal(d.get("exe"), side_va, f"p09 disagreement {name} exe VA vs sidecar")
            self.check(d.get("p09") and d.get("p09") != d.get("exe"),
                       f"p09 disagreement {name} lacks differing p09 VA")

        cmds = ex.get("commands", {})
        conds = ex.get("conditions", {})
        self.equal(len(cmds), 202, "exe_links commands length")
        self.equal(len(conds), 53, "exe_links conditions length")
        self.equal(len(cmds) + len(conds), EXPECTED["exe_checked_classes"], "exe_links total linked classes")
        for kind, entries in (("commands", cmds), ("conditions", conds)):
            for name, entry in entries.items():
                known = self.known_reg.get(name)
                if not known:
                    self.fail(f"exe_links.{kind}[{name}] has no registration_func_va in classes.json")
                else:
                    try:
                        self.equal(int(entry.get("registration_func_va", "0"), 16), int(known, 16),
                                   f"exe_links.{kind}[{name}].registration_func_va vs classes.json")
                    except ValueError:
                        self.fail(f"exe_links.{kind}[{name}] has non-hex registration_func_va")
                self.equal(bool(entry.get("in_schema")), name in self.schema_classes,
                           f"exe_links.{kind}[{name}].in_schema vs schema")
                if kind == "commands":
                    self.equal(bool(entry.get("in_handlers")), name in self.handlers.get("classes", {}),
                               f"exe_links.commands[{name}].in_handlers vs handlers")
                    if not entry.get("execute_va"):
                        self.fail(f"exe_links.commands[{name}] missing execute_va")
                else:
                    if not entry.get("evaluate_va"):
                        self.fail(f"exe_links.conditions[{name}] missing evaluate_va")
                for field in ("vtable", "slot84_va", "ctor_va", "registration_func_va", "parent", "family"):
                    if not entry.get(field):
                        self.fail(f"exe_links.{kind}[{name}] missing {field}")

        sources = ex.get("sources", {})
        classes_json = sources.get("classes_json", {})
        self.equal(classes_json.get("path"), "analysis/gameplay/classes.json",
                   "exe_links.sources.classes_json.path")
        self.equal(classes_json.get("bytes"), len(self.raw["classes"]),
                   "exe_links.sources.classes_json.bytes")
        self.equal(classes_json.get("sha256"), self.sha["classes"],
                   "exe_links.sources.classes_json.sha256")
        executable = sources.get("executable", {})
        self.equal(executable.get("name"), "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
                   "exe_links.sources.executable.name")
        self.equal(executable.get("bytes"), 151393064, "exe_links.sources.executable.bytes")
        self.equal(executable.get("sha256"),
                   "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
                   "exe_links.sources.executable.sha256")
        for key in ("handler_index", "p09_vtables"):
            digest = (sources.get(key) or {}).get("sha256", "")
            if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
                self.fail(f"exe_links.sources.{key}.sha256 malformed")
        # Cross-check exe input provenance against committed classes.json.
        ship = ((self.classes.get("inputs") or {}).get("shipping_exe") or {})
        self.equal(ship.get("size_bytes"), 151393064, "classes.inputs.shipping_exe.size_bytes")
        self.equal(ship.get("sha256"),
                   "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
                   "classes.inputs.shipping_exe.sha256")

    def check_summary_and_validation(self) -> None:
        scripts = self.expected_scripts
        cmd_entries = self.expected_command_entries
        cond_entries = self.expected_condition_entries
        family_cmd: Counter = Counter()
        family_cmd_exports: Counter = Counter()
        family_cond: Counter = Counter()
        family_cond_exports: Counter = Counter()
        handler_status_classes: Counter = Counter()
        handler_status_exports: Counter = Counter()
        for entry in cmd_entries:
            fam = entry["family"]
            family_cmd[fam] += 1
            family_cmd_exports[fam] += entry["observed"]["export_count"]
            st = (entry.get("handler") or {}).get("status") or "none"
            handler_status_classes[st] += 1
            handler_status_exports[st] += entry["observed"]["export_count"]
        for entry in cond_entries:
            fam = entry["family"]
            family_cond[fam] += 1
            family_cond_exports[fam] += entry["observed"]["export_count"]

        def flags_count(flag: str) -> int:
            return sum(1 for s in scripts if flag in s["flags"])

        expected_summary = {
            "scripts": len(scripts),
            "exports_total": sum(s["export_count"] for s in scripts),
            "root_exports": len(scripts),
            "properties_total": sum(s["property_count"] for s in scripts),
            "top_level_nodes": sum(s["top_level_node_count"] for s in scripts),
            "subobjects": sum(s["subobject_count"] for s in scripts),
            "command_classes": len(cmd_entries),
            "command_exports": sum(e["observed"]["export_count"] for e in cmd_entries),
            "condition_classes": len(cond_entries),
            "condition_exports": sum(e["observed"]["export_count"] for e in cond_entries),
            "schema_classes_total": len(self.schema_classes),
            "schema_root_classes": 1,
            "schema_mapped_classes": sum(1 for c in self.schema_classes.values() if c.get("mapped")),
            "schema_unmapped_classes": sum(1 for c in self.schema_classes.values() if not c.get("mapped")),
            "schema_structs": len(self.schema_structs),
            "schema_enums": len(self.schema_enums),
            "schema_properties": int(self.schema.get("counts", {}).get("properties", 0)),
            "schema_class_properties": sum(len(c.get("properties", [])) for c in self.schema_classes.values()),
            "schema_struct_properties": sum(len(s.get("properties", [])) for s in self.schema_structs.values()),
            "command_families": {
                f: {"classes": family_cmd[f], "exports": family_cmd_exports[f]}
                for f in sorted(family_cmd)
            },
            "condition_families": {
                f: {"classes": family_cond[f], "exports": family_cond_exports[f]}
                for f in sorted(family_cond)
            },
            "handler_status_classes": sorted_counter(handler_status_classes),
            "handler_status_exports": sorted_counter(handler_status_exports),
            "unknown_command_classes": len(self.unknown_names),
            "unknown_command_exports": len(self.all_unknown_exports),
            "unused_bp_packages": len(self.unused_stems),
            "exe_linked_command_classes_observed": sum(
                1 for e in cmd_entries if (e.get("exe") or {}).get("status") == "native_handler"),
            "exe_linked_condition_classes_observed": sum(
                1 for e in cond_entries if (e.get("exe") or {}).get("status") == "native_handler"),
            "object_reference_instances": self.global_ref_total,
            "object_reference_resolved": self.global_ref_resolved,
            "run_script_exports": len(self.all_run_script_refs),
            "run_script_resolved": sum(1 for r in self.all_run_script_refs if r["resolved"]),
            "run_script_unresolved": sum(1 for r in self.all_run_script_refs if not r["resolved"]),
            "run_script_distinct_targets": len({r["target_asset_path"] for r in self.all_run_script_refs}),
            "text_occurrences": self.text_occurrences,
            "text_distinct_table_key_pairs": len(self.text_keys),
            "text_tables": len(self.text_tables),
            "scripts_with_unknown_bp": flags_count("contains_unknown_bp_command"),
            "scripts_with_unresolved_run_script": flags_count("contains_unresolved_run_script"),
            "scripts_with_backward_jump": flags_count("contains_backward_jump"),
        }
        self.equal(self.catalog.get("summary"), expected_summary, "catalog.summary")
        self.summary_counts["expected_summary"] = expected_summary
        # Cross-check headline expected counts against independently recomputed values.
        self.equal(expected_summary["command_classes"], EXPECTED["command_classes"], "summary command_classes")
        self.equal(expected_summary["command_exports"], EXPECTED["command_exports"], "summary command_exports")
        self.equal(expected_summary["condition_classes"], EXPECTED["condition_classes"],
                   "summary condition_classes")
        self.equal(expected_summary["condition_exports"], EXPECTED["condition_exports"],
                   "summary condition_exports")
        self.equal(expected_summary["handler_status_classes"].get("typed_event"),
                   EXPECTED["handler_classes_typed_event"], "summary typed_event classes")
        self.equal(expected_summary["handler_status_classes"].get("silent_control"),
                   EXPECTED["handler_classes_silent_control"], "summary silent_control classes")
        self.equal(expected_summary["handler_status_classes"].get("generic_unknown"),
                   EXPECTED["handler_classes_generic_unknown"], "summary generic_unknown classes")
        self.equal(expected_summary["handler_status_exports"].get("typed_event"),
                   EXPECTED["handler_exports_typed_event"], "summary typed_event exports")
        self.equal(expected_summary["handler_status_exports"].get("silent_control"),
                   EXPECTED["handler_exports_silent_control"], "summary silent_control exports")
        self.equal(expected_summary["handler_status_exports"].get("generic_unknown"),
                   EXPECTED["handler_exports_generic_unknown"], "summary generic_unknown exports")
        self.equal(expected_summary["scripts_with_unknown_bp"], EXPECTED["scripts_with_unknown_bp"],
                   "summary scripts_with_unknown_bp")
        self.equal(expected_summary["scripts_with_unresolved_run_script"],
                   EXPECTED["scripts_with_unresolved_run_script"], "summary scripts_with_unresolved_run_script")
        self.equal(expected_summary["scripts_with_backward_jump"], EXPECTED["scripts_with_backward_jump"],
                   "summary scripts_with_backward_jump")
        self.equal(expected_summary["exe_linked_command_classes_observed"],
                   EXPECTED["exe_linked_command_classes_observed"], "summary exe_linked_command_classes_observed")
        self.equal(expected_summary["exe_linked_condition_classes_observed"],
                   EXPECTED["exe_linked_condition_classes_observed"],
                   "summary exe_linked_condition_classes_observed")

        expected_validation = {
            "builder": "python tools/gameplay/build_eventscript_catalog.py [--check]",
            "validator": "python tools/gameplay/validate_eventscript_catalog.py",
            "unit_tests": "python -m unittest tests.gameplay.test_eventscript_catalog -v",
            "independent_decode": (
                "validator calls tools/gameplay/event_script_decoder.py decode_inventory on raw payload_hex from "
                "event_scripts.json and compares canonical values to event_scripts_decoded.json and this catalog."
            ),
            "expected": {
                "scripts": 126,
                "exports_total": 6547,
                "properties_total": 6541,
                "command_classes": 173,
                "condition_classes": 41,
                "unknown_command_classes": 4,
                "unknown_command_exports": 17,
                "object_references": 6421,
                "run_script_refs": 153,
                "run_script_unresolved": 1,
            },
        }
        self.equal(self.catalog.get("validation"), expected_validation, "catalog.validation")

    # ------------------------------------------------------------------
    # Markdown coverage
    # ------------------------------------------------------------------
    def _markdown_sections(self) -> Dict[str, List[str]]:
        sections: Dict[str, List[str]] = {}
        current = ""
        for line in self.markdown.splitlines():
            if line.startswith("## "):
                current = line[3:].strip()
                sections.setdefault(current, [])
            elif line.startswith("### ") and current:
                sections.setdefault(current + " / " + line[4:].strip(), [])
            if current:
                sections[current].append(line)
        return sections

    def check_markdown(self) -> None:
        md = self.markdown
        sections = self._markdown_sections()
        required_sections = [
            "Summary",
            "Source artifacts",
            "Decoded reference model",
            "Script table (126)",
            "Command classes (173)",
            "Condition classes (41)",
            "Full parameter schemas",
            "Native handler semantics (evidence-tagged)",
            "Unknown Blueprint command classes (4 classes / 17 exports)",
            "Missing RunScript target",
            "Defaults and omissions",
            "Anomalies",
            "Localization",
            "Executable evidence",
            "Validation",
        ]
        for name in required_sections:
            if name not in sections:
                self.fail(f"markdown missing section '## {name}'")
        if self.failures:
            # Continue when material is present; missing section already flags coverage failure.
            pass
        # Source artifacts table must carry every source path/bytes/sha.
        for key in SOURCE_KEYS:
            rel = PATHS[key]
            expected_line = (f"| `{key}` | `{rel}` | {len(self.raw[key]):,} | `{self.sha[key]}` |")
            if expected_line not in md:
                self.fail(f"markdown source row missing/mismatched for {key}: expected {expected_line}")

        # Script table: exact 126 rows in catalog order with all displayed fields.
        script_lines = sections.get("Script table (126)", [])
        script_rows = []
        for line in script_lines:
            if line.startswith("| ") and not line.startswith("|---") and "`" in line:
                parts = [p.strip() for p in line.strip("|").split("|")]
                if len(parts) == 12 and parts[0].isdigit():
                    script_rows.append(parts)
        self.equal(len(script_rows), len(self.expected_scripts), "markdown script table row count")
        for i, expected in enumerate(self.expected_scripts):
            if i >= len(script_rows):
                break
            parts = script_rows[i]
            want = [
                str(i + 1),
                f"`{expected['relative_path']}`",
                str(expected["category"]),
                str(expected["export_count"]),
                str(expected["property_count"]),
                str(expected["top_level_node_count"]),
                str(expected["command_export_count"]),
                str(expected["condition_export_count"]),
                str(expected["command_class_count"]),
                str(expected["condition_class_count"]),
                ", ".join(expected["flags"]) or "-",
                f"`{str(expected['package_sha256'])[:12]}`",
            ]
            if parts != want:
                self.fail(
                    f"markdown script row {i + 1} mismatch: expected {brief(want, 240)}, got {brief(parts, 240)}"
                )

        # Command class table: names/order and displayed key values.
        cmd_section = sections.get("Command classes (173)", [])
        cmd_rows = []
        for line in cmd_section:
            if line.startswith("| `"):
                parts = [p.strip() for p in line.strip("|").split("|")]
                if len(parts) == 6:
                    cmd_rows.append(parts)
        self.equal(len(cmd_rows), len(self.expected_command_entries), "markdown command class row count")
        for i, entry in enumerate(self.expected_command_entries):
            if i >= len(cmd_rows):
                break
            name = entry["name"]
            parts = cmd_rows[i]
            h = entry.get("handler") or {}
            status = h.get("status", "-")
            kind = h.get("event_kind") or "-"
            exe = entry.get("exe") or {}
            exe_txt = f"`{exe.get('execute_va')}`" if exe.get("status") == "native_handler" else str(exe.get("status", "-"))
            want_head = [
                f"`{name}`",
                f"{status} / {kind}",
                str(entry["observed"]["export_count"]),
                str(entry["observed"]["script_count"]),
            ]
            if parts[:4] != want_head:
                self.fail(
                    f"markdown command class row {name} head mismatch: expected {brief(want_head)}, got {brief(parts[:4])}"
                )
            if parts[5] != exe_txt:
                self.fail(f"markdown command class row {name} exe mismatch: expected {exe_txt}, got {parts[5]}")
            expected_own_bits = []
            for p in entry["schema"]["properties"]:
                if p["inherited"]:
                    continue
                o = p["observed"]
                kind_short = p["type"]["kind"].replace("Property", "")
                expected_own_bits.append(
                    f"`{p['name']}:{kind_short}` ({o['present']}/{o['present'] + o['omitted']})"
                )
            expected_props = ", ".join(expected_own_bits) if expected_own_bits else "\u2014"
            if parts[4] != expected_props:
                self.fail(
                    f"markdown command class row {name} props mismatch: "
                    f"expected {brief(expected_props, 220)}, got {brief(parts[4], 220)}"
                )

        # Condition class table.
        cond_section = sections.get("Condition classes (41)", [])
        cond_rows = []
        for line in cond_section:
            if line.startswith("| `"):
                parts = [p.strip() for p in line.strip("|").split("|")]
                if len(parts) == 5:
                    cond_rows.append(parts)
        self.equal(len(cond_rows), len(self.expected_condition_entries), "markdown condition class row count")
        for i, entry in enumerate(self.expected_condition_entries):
            if i >= len(cond_rows):
                break
            name = entry["name"]
            parts = cond_rows[i]
            exe = entry.get("exe") or {}
            exe_txt = f"`{exe.get('evaluate_va')}`" if exe.get("status") == "native_handler" else str(exe.get("status", "-"))
            want_head = [
                f"`{name}`",
                str(entry["observed"]["export_count"]),
                str(entry["observed"]["script_count"]),
            ]
            if parts[:3] != want_head:
                self.fail(
                    f"markdown condition class row {name} head mismatch: expected {brief(want_head)}, got {brief(parts[:3])}"
                )
            if parts[4] != exe_txt:
                self.fail(f"markdown condition class row {name} exe mismatch: expected {exe_txt}, got {parts[4]}")
            own = [p for p in entry["schema"]["properties"] if not p["inherited"]]
            bits = []
            for p in own:
                o = p["observed"]
                kind_short = p["type"]["kind"].replace("Property", "")
                bits.append(f"`{p['name']}:{kind_short}` ({o['present']}/{o['present'] + o['omitted']})")
            expected_props = ", ".join(bits) if bits else "\u2014 (inherited fields only)"
            if parts[3] != expected_props:
                self.fail(
                    f"markdown condition class row {name} props mismatch: "
                    f"expected {brief(expected_props, 220)}, got {brief(parts[3], 220)}"
                )

        # Full parameter schema tables: exact property lists including inherited markers.
        schema_tokens: Dict[str, str] = {}
        for line in md.splitlines():
            if line.startswith("| `") and " / " in line:
                parts = [p.strip() for p in line.strip("|").split("|")]
                if len(parts) == 3 and parts[0].startswith("`"):
                    cls_name = parts[0].strip("`")
                    schema_tokens.setdefault(cls_name, parts[2])
        for entry in self.expected_command_entries + self.expected_condition_entries:
            name = entry["name"]
            bits = []
            for p in entry["schema"]["properties"]:
                mark = "*" if p["inherited"] else ""
                bits.append(f"`{p['name']}:{p['type']['kind'].replace('Property', '')}{mark}`")
            expected_props = ", ".join(bits) if bits else "\u2014"
            if schema_tokens.get(name) != expected_props:
                self.fail(
                    f"markdown full schema row {name} mismatch: "
                    f"expected {brief(expected_props, 220)}, got {brief(schema_tokens.get(name), 220)}"
                )
                # Verify every class also appears with own/total counts.
            own_total = f"{entry['schema']['own_property_count']} / {entry['schema']['total_property_count']}"
            if f"| `{name}` | {own_total} |" not in md:
                self.fail(f"markdown full schema row {name} missing own/total count {own_total}")
        self.equal(len(schema_tokens), len(self.expected_command_entries) + len(self.expected_condition_entries),
                   "markdown full schema row count")

        # Native handler semantics: every documented semantics entry must be rendered.
        sem_section = "\n".join(sections.get("Native handler semantics (evidence-tagged)", []))
        for entry in self.expected_command_entries + self.expected_condition_entries:
            sem = entry.get("_semantics") if "_semantics" in entry else None
            name = entry["name"]
            if name in SEMANTICS_NAMES:
                if f"**`{name}`**" not in sem_section:
                    self.fail(f"markdown semantics entry missing for {name}")
        # Catalog semantics are checked by check_classes; docs need all 15 names.
        cat_sem_names = {c["name"] for c in self.catalog.get("command_classes", []) + self.catalog.get("condition_classes", [])
                         if isinstance(c, dict) and c.get("semantics")}
        self.equal(cat_sem_names, SEMANTICS_NAMES, "catalog semantics class set")
        for name in sorted(SEMANTICS_NAMES):
            if f"- **`{name}`**" not in sem_section:
                self.fail(f"markdown semantics bullet missing for {name}")

        # Unknown BP class sections.
        for u in self.catalog.get("unknown_command_classes", []):
            if not isinstance(u, dict):
                continue
            name = u["name"]
            if f"### `{name}`" not in md:
                self.fail(f"markdown unknown BP heading missing for {name}")
            expected_line = (
                f"- Observed exports: **{u['observed_export_count']}** across {u['script_count']} scripts; "
                "serialized properties: 0."
            )
            if expected_line not in md:
                self.fail(f"markdown unknown BP observed line missing/mismatched for {name}")
            for occ in u.get("occurrences", []):
                token = f"`{occ['script']}` export {occ['export_index']}"
                if token not in md:
                    self.fail(f"markdown unknown BP occurrence missing for {name}: {token}")
            bp_pkg = u.get("bp_package") or {}
            for fn in bp_pkg.get("functions", []):
                if f"{fn['name']} ({fn['bytecode_count']})" not in md:
                    self.fail(f"markdown unknown BP function missing for {name}: {fn['name']}")
        for u in self.catalog.get("unused_cooked_bp_packages", []):
            if not isinstance(u, dict):
                continue
            token = f"`{u['package']}` (`{u['class_name']}`): 0 script exports."
            if token not in md:
                self.fail(f"markdown unused BP package line missing for {u.get('package')}")

        # Missing-target section.
        mt = self.catalog.get("missing_targets") or {}
        missing_tokens = [
            f"RunScript exports: {mt.get('run_script_export_count')}; resolved: {mt.get('resolved_count')}; "
            f"unresolved: {mt.get('unresolved_count')}; distinct target assets: {mt.get('distinct_target_assets')}; "
            f"SubCommands serialized: {mt.get('sub_commands_serialized_total')}.",
        ]
        for r in mt.get("unresolved", []):
            missing_tokens.append(
                f"`{r['script']}` export {r['export_index']} (`{r['name']}`) -> `{r['target_path']}` "
                f"(`resolved={r['resolved']}`)."
            )
        if mt.get("native_missing_target_behavior"):
            missing_tokens.append(mt["native_missing_target_behavior"]["behavior"])
            missing_tokens.append(mt["native_missing_target_behavior"]["evidence"])
        if mt.get("non_aliasing_note"):
            missing_tokens.append(mt["non_aliasing_note"])
        for tok in missing_tokens:
            if tok and tok not in md:
                self.fail(f"markdown missing-target statement absent: {brief(tok, 160)}")

        # Defaults and omissions coverage.
        ds = self.catalog.get("defaults_and_omissions") or {}
        for item in ds.get("serialization_model", []):
            if item.get("claim") and item["claim"] not in md:
                self.fail(f"markdown serialization_model claim missing: {brief(item['claim'], 120)}")
        if ds.get("ctor_correction_note") and ds["ctor_correction_note"] not in md:
            self.fail("markdown ctor_correction_note missing")
        for cc in ds.get("native_ctor_defaults", []):
            for fld in cc.get("fields", []):
                obs = fld["observed"]
                expected_row_prefix = (
                    f"| `{cc['class']}` (`{cc['ctor_va']}`) | `{fld['property']}` | {fld['offset']} |"
                )
                if expected_row_prefix not in md:
                    self.fail(f"markdown ctor default row missing for {cc['class']}.{fld['property']}")
                match_txt = (
                    str(fld["explicit_present_equals_default"])
                    if fld.get("default_comparison_supported")
                    else "n/a (uncomparable; present=" + str(obs["present"]) + ")"
                )
                observed_txt = (
                    f"| {obs['present']}/{obs['export_count']} present, {obs['omitted']} omitted | "
                    f"{match_txt} |"
                )
                if observed_txt not in md:
                    self.fail(
                        f"markdown ctor default observed counts mismatched for {cc['class']}.{fld['property']}"
                    )
        for cs in ds.get("case_studies", []):
            if f"#### `{cs['class']}`" not in md:
                self.fail(f"markdown case study heading missing for {cs['class']}")
            for tok in (cs.get("default"), cs.get("behavior")):
                if tok and tok not in md:
                    self.fail(f"markdown case study {cs['class']} statement missing: {brief(tok, 120)}")
        never_rows = 0
        for cls_name, props in (ds.get("never_serialized_by_class") or {}).items():
            row = f"| `{cls_name}` | " + ", ".join(f"`{p}`" for p in props) + " |"
            if row not in md:
                self.fail(f"markdown never-serialized row missing/mismatched for {cls_name}")
            else:
                never_rows += 1
        self.equal(never_rows, len(ds.get("never_serialized_by_class") or {}),
                   "markdown never-serialized row count")
        for x in ds.get("hide_comic_blackout_wait_true_exports", []):
            tok = f"`{x['script']}` #{x['export_index']}"
            if tok not in md:
                self.fail(f"markdown HideComicBlackOut Wait=true token missing: {tok}")
        for x in ds.get("backward_jump_exports", []):
            prefix = f"- `{x['script']}` jump export {x['export_index']} label `{x['label']}`"
            if prefix not in md:
                self.fail(f"markdown backward jump line missing: {prefix}")

        # Anomalies + localization coverage.
        for sw in (self.catalog.get("anomalies") or {}).get("switch_case_anomalies", []):
            prefix = (
                f"- `{sw['script']}` Switch export {sw['switch_export_index']} "
                f"(top level position {sw['top_level_order']}, outer export {sw['outer_export_index']}), "
                f"pattern `{sw['pattern']}`, {sw['case_count']} cases; "
                f"result-index={sw['has_result_index_condition']}, other-condition={sw['has_other_condition']}, "
                f"default-without-conditions={sw['has_default_case_without_conditions']}, "
                f"mixed-result+other={sw['mixes_result_index_with_other_conditions']}."
            )
            if prefix not in md:
                self.fail(f"markdown switch anomaly line missing/mismatched: {brief(prefix, 160)}")
            for cd in sw.get("cases", []):
                if f"- Case export {cd['case_export_index']}:" not in md:
                    self.fail(
                        f"markdown switch case row missing for export {sw['switch_export_index']} "
                        f"case {cd['case_export_index']}"
                    )
        loc = self.catalog.get("localization") or {}
        loc_line = (
            f"FText occurrences: **{loc.get('text_occurrences')}** ({loc.get('string_table_entries')} StringTableEntry, "
            f"{loc.get('base_entries')} Base); distinct tables: {loc.get('distinct_tables')}; distinct table:key pairs: "
            f"{loc.get('distinct_table_key_pairs')}; empty keys: {loc.get('empty_keys')}; non-empty localized strings: "
            f"{loc.get('localized_string_nonempty')}."
        )
        if loc_line not in md:
            self.fail("markdown localization summary line missing/mismatched")
        for table, count in (loc.get("table_occurrences") or {}).items():
            if f"| `{table}` | {count} |" not in md:
                self.fail(f"markdown localization table row missing/mismatched: {table}")

        # Executable evidence and validation commands.
        val = ((self.catalog.get("exe_evidence") or {}).get("sidecar") or {}).get("validation") or {}
        exe_summary = (
            f"- Handler slot checks: {val.get('slot84_matches_handler_index')}/{val.get('slot84_checked')} match; "
            f"constructor vtable LEA checks: {val.get('ctor_vtable_lea_matches')}/{val.get('ctor_vtable_lea_checked')} match; "
            f"registration VA checks against classes.json: {val.get('registration_matches_classes_json')}/"
            f"{val.get('registration_checked_against_classes_json')} match."
        )
        if exe_summary not in md:
            self.fail("markdown exe evidence summary line missing/mismatched")
        p09 = val.get("p09_interim_comparison") or {}
        p09_prefix = (
            f"- p09 interim comparison: {p09.get('execute_va_agree')}/{p09.get('classes_in_both')} agree; "
            f"{p09.get('execute_va_differ')} differ"
        )
        if p09_prefix not in md:
            self.fail("markdown p09 comparison line missing/mismatched")
        for vm in (self.catalog.get("exe_evidence") or {}).get("vm_core", []):
            if f"`{vm.get('name')}` {vm.get('va') or 'n/a'}" not in md:
                self.fail(f"markdown vm_core entry missing: {vm.get('name')}")
        for cmd in (
            "python tools/gameplay/build_eventscript_catalog.py --check",
            "python tools/gameplay/validate_eventscript_catalog.py",
            "python -m unittest tests.gameplay.test_eventscript_catalog -v",
        ):
            if cmd not in md:
                self.fail(f"markdown validation command missing: {cmd}")

    # ------------------------------------------------------------------
    # Run / report
    # ------------------------------------------------------------------
    def run(self) -> None:
        self.load()
        self.check_sources()
        self.check_decode()
        self.compute_facts()
        self.compute_class_facts()
        self.check_classes()
        self.check_scripts_and_globals()
        self.check_bp_and_unknown()
        self.check_missing_and_anomalies()
        self.check_defaults()
        self.check_exe_evidence()
        self.check_summary_and_validation()
        self.check_markdown()

    def result(self) -> dict:
        return {
            "ok": not self.failures,
            "catalog_sha256": self.sha.get("catalog"),
            "docs_sha256": self.sha.get("docs"),
            "failures": list(self.failures),
            "notes": list(self.notes),
            "summary_counts": dict(self.summary_counts),
            "script_reports": self.script_reports,
            "unknown_occurrences": self.unknown_occurrences,
            "unresolved_run_scripts": [r for r in self.all_run_script_refs if not r["resolved"]],
            "backward_jumps": self.all_backward_jumps,
            "flagged_unknown_scripts": sorted({u["script"] for u in self.unknown_occurrences}),
        }

    def render_text(self) -> str:
        out: List[str] = []
        a = out.append
        status = "PASS" if not self.failures else "FAIL"
        a(f"{status} EventScript catalog validation")
        a(f"catalog: {PATHS['catalog']} sha256={self.sha.get('catalog')} bytes={len(self.raw.get('catalog', b''))}")
        a(f"docs: {PATHS['docs']} sha256={self.sha.get('docs')} bytes={len(self.raw.get('docs', b''))}")
        a(
            f"re-decode: scripts_detected={len(self.assets)} scripts_for_expected={len(self.expected_scripts)} "
            f"exports={self.summary_counts.get('decoded_exports', 0)} properties={self.summary_counts.get('decoded_properties', 0)} "
            f"exports_failed={self.summary_counts.get('decoded_exports_failed', 0)} "
            f"decode_errors={self.summary_counts.get('decoded_errors', 0)}"
        )
        a(
            f"oracle: mismatches={self.summary_counts.get('oracle_mismatches', 0)} "
            f"schema_sha256={self.sha.get('schema')}"
        )
        for note in self.notes:
            a(f"NOTE {note}")
        a(
            f"summary: scripts=126 command_classes={len(self.expected_command_entries)} "
            f"condition_classes={len(self.expected_condition_entries)} "
            f"unknown_bp_classes={len(self.unknown_names)} unknown_bp_exports={len(self.unknown_occurrences)} "
            f"unused_bp_packages={len(self.unused_stems)} references={self.global_ref_total} "
            f"run_script={len(self.all_run_script_refs)} unresolved_run_script={sum(1 for r in self.all_run_script_refs if not r['resolved'])}"
        )

        # Script-level pass/fail status. Failing scripts are those with decode errors or errors reported by checks.
        bad_scripts = {r["relative_path"]: list(r["errors"]) for r in self.script_reports if r["errors"]}
        for msg in self.failures:
            for r in self.script_reports:
                rel = r["relative_path"]
                if (msg.startswith(f"script {rel}:") or msg.startswith(f"script {rel}.")
                        or msg.startswith(f"{rel}:")):
                    bad_scripts.setdefault(rel, []).append(msg)
        if bad_scripts:
            a(f"FAILED scripts: {len(bad_scripts)}")
            for rel in sorted(bad_scripts):
                for detail in bad_scripts[rel][:10]:
                    a(f"FAIL script={rel} detail={detail.encode('ascii', 'backslashreplace').decode('ascii')}")
        else:
            a("FAILED scripts: none (126/126 independently re-decoded with zero decode errors)")
        a(
            f"FLAGGED unknown-command scripts: {len({u['script'] for u in self.unknown_occurrences})} "
            f"(occurrences={len(self.unknown_occurrences)})"
        )
        for u in sorted(self.unknown_occurrences, key=lambda x: (x["script"], x["export_index"])):
            a(
                "UNKNOWN "
                f"script={u['script']} export={u['export_index']} name={u['name']} "
                f"outer={u['outer_export_index']} top_level={u['top_level_order']} class={u['class_name']} "
                f"schema_mapped={str(u['schema_mapped']).lower()} handler={u['handler_status']} "
                f"serialized_props={u['serialized_properties']} native_handler=none bp_package={u['bp_package']}"
            )
        unresolved = [r for r in self.all_run_script_refs if not r["resolved"]]
        a(f"FLAGGED unresolved RunScript: {len(unresolved)}")
        for r in unresolved:
            a(
                "UNRESOLVED_RUNSCRIPT "
                f"script={r['script']} export={r['export_index']} name={r['name']} "
                f"outer={r['outer_export_index']} top_level={r['top_level_order']} "
                f"target={r['target_path']} resolved=false"
            )
        a(f"FLAGGED backward jumps: {len(self.all_backward_jumps)}")
        for b in self.all_backward_jumps:
            tp = json.dumps(b["target_path"], ensure_ascii=True, sort_keys=True)
            label = str(b["label"]).encode("ascii", "backslashreplace").decode("ascii")
            a(
                "BACKWARD_JUMP "
                f"script={b['script']} export={b['export_index']} label={label} target_path={tp} bBackward=true"
            )
        if self.failures:
            a(f"FAILURES ({len(self.failures)}):")
            for msg in self.failures[:200]:
                a("  - " + msg.encode("ascii", "backslashreplace").decode("ascii"))
            if len(self.failures) > 200:
                a(f"  - ... {len(self.failures) - 200} more failures")
        else:
            a("FAILURES: 0")
        return "\n".join(out)


def validate_repo(repo: Path, catalog_override: Optional[dict] = None,
                  markdown_override: Optional[str] = None) -> Validator:
    validator = Validator(repo, catalog_override=catalog_override, markdown_override=markdown_override)
    validator.run()
    return validator


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Validate the p54 EventScript catalog and all 126 scripts.")
    parser.add_argument("--repo", "--repo-root", dest="repo", default=str(REPO_ROOT),
                        help="repository root (default: parent of tools/)")
    parser.add_argument("--json", action="store_true", help="emit machine-readable result JSON")
    args = parser.parse_args(argv)
    repo = Path(args.repo).resolve()
    try:
        validator = validate_repo(repo)
    except ArtifactError as ex:
        if args.json:
            print(json.dumps({"ok": False, "artifact_error": str(ex)}, ensure_ascii=True, indent=2))
        else:
            print(f"ERROR {ex}")
        return 2
    except Exception as ex:  # noqa: BLE001 - report malformed artifact structures deterministically
        if args.json:
            print(json.dumps({"ok": False, "artifact_error": f"{type(ex).__name__}: {ex}"}, ensure_ascii=True, indent=2))
        else:
            print(f"ERROR malformed artifact: {type(ex).__name__}: {ex}")
        return 2
    if args.json:
        print(json.dumps(validator.result(), ensure_ascii=True, sort_keys=True, indent=2))
    else:
        print(validator.render_text())
    return 0 if not validator.failures else 1


if __name__ == "__main__":
    sys.exit(main())
