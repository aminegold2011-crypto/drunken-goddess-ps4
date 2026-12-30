#!/usr/bin/env python3
"""p17 helper (agent-38): public EventScript contract golden + harness auditor.

New-files-only helper tooling.  It derives a compact, deterministic golden
snapshot from the checked-in p09 recovered contract, the decoded 126-script
corpus and the 481-vector manifest, then audits `dg_eventscript_harness` JSONL
traces against that golden through observable public-API output only.

Modes
-----
  --check                Regenerate the golden in memory and compare it with
                         analysis/gameplay/p17_agent38_contract_golden.json.
  --emit                 Write/refresh the golden file deterministically.
  --run-harness EXE      Run EXE in strict/default/shared mode over all 126
                         scripts and validate every JSONL record, digest,
                         summary invariant, per-script golden identity and
                         command event-kind/category contract.
  --validate-jsonl PATH  Validate an existing JSONL trace (mode label only
                         affects option checks).

Exit codes: 0 OK, 1 conformance/golden mismatch, 2 usage/tool error.

The tool is stdlib-only, does not import the Python reference VM, and does not
read original game binaries/media.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
RECOVERED_PATH = ROOT / "analysis/gameplay/eventscript_vm_recovered.json"
DECODED_PATH = ROOT / "analysis/gameplay/event_scripts_decoded.json"
VECTORS_PATH = ROOT / "tests/vectors/eventscript_vm_vectors.json"
BUNDLE_PATH = ROOT / "analysis/gameplay/story_bundle.json"
GOLDEN_PATH = ROOT / "analysis/gameplay/p17_agent38_contract_golden.json"

SCHEMA = "dgps4.p17_agent38_golden/1"
TRACE_SCHEMA = "dgps4.eventscript_trace/1"

# Exact FNV-1a 64 constant used by src/event_runtime/src/trace_harness.cpp
# (kFnvOffsetBasis = 1469598103934665603ULL, prime = 1099511628211ULL).
FNV_OFFSET_BASIS = 1469598103934665603
FNV_PRIME = 1099511628211

COMMAND_PREFIXES = ("BP_ChobiCommand_", "BCS_ChobiCommand_", "CBS_Command_")
CONDITION_PREFIXES = ("BCS_ChobiCondition_", "CBS_Condition_")
LIFECYCLE_KINDS = {
    "script_started",
    "script_finished",
    "choice_selected",
    "external_event",
    "external_resume",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def fnv1a_update(h: int, data: bytes) -> int:
    for byte in data:
        h ^= byte
        h = (h * FNV_PRIME) & 0xFFFFFFFFFFFFFFFF
    return h


def fnv1a_hex(data: bytes) -> str:
    return f"{fnv1a_update(FNV_OFFSET_BASIS, data):016x}"


def normalize_script_path(value: str) -> str:
    """Mirror story::normalize_script_path (strip trailing .ObjectName)."""
    trimmed = value.strip()
    slash = trimmed.rfind("/")
    dot = trimmed.rfind(".")
    if dot != -1 and (slash == -1 or dot > slash) and dot + 1 < len(trimmed):
        suffix = trimmed[dot + 1 :]
        basename = trimmed[:dot] if slash == -1 else trimmed[slash + 1 : dot]
        if basename == suffix:
            return trimmed[:dot]
    return trimmed


def script_basename(value: str) -> str:
    normalized = normalize_script_path(value)
    slash = normalized.rfind("/")
    return normalized if slash == -1 else normalized[slash + 1 :]


def run_script_target(export: dict[str, Any]) -> str:
    for prop in export.get("properties", []):
        if prop.get("name") != "Script":
            continue
        value = prop.get("value")
        if isinstance(value, str):
            return value
        if isinstance(value, dict):
            inst = value.get("instanced_struct")
            if isinstance(inst, dict):
                props = inst.get("properties")
                if isinstance(props, dict):
                    for key in ("Path", "Tag", "TagName", "Name"):
                        candidate = props.get(key)
                        if isinstance(candidate, str) and candidate:
                            return candidate
            for key in ("Path", "Tag", "TagName", "Name"):
                candidate = value.get(key)
                if isinstance(candidate, str) and candidate:
                    return candidate
    return ""


def build_golden() -> tuple[dict[str, Any], str, str]:
    """Returns (payload, pretty_bytes, content_sha256)."""
    recovered = load_json(RECOVERED_PATH)
    decoded = load_json(DECODED_PATH)
    vectors = load_json(VECTORS_PATH)
    bundle = load_json(BUNDLE_PATH)

    recovered_commands: dict[str, Any] = recovered["commands"]
    recovered_conditions: dict[str, Any] = recovered["conditions"]
    validation = recovered["validation_126_scripts"]
    validation_rows = {row["asset_path"]: row for row in validation["per_script"]}
    vector_scripts = {row["asset_path"]: row for row in vectors["script_vectors"]}
    vector_commands = {row["opcode"]: row for row in vectors["opcode_vectors"]["commands"]}
    vector_conditions = {row["opcode"]: row for row in vectors["opcode_vectors"]["conditions"]}
    assets: list[dict[str, Any]] = decoded["assets"]
    bundle_assets = bundle["assets"]

    if len(recovered_commands) != 173:
        raise SystemExit(f"expected 173 recovered commands, got {len(recovered_commands)}")
    if len(recovered_conditions) != 53:
        raise SystemExit(f"expected 53 recovered conditions, got {len(recovered_conditions)}")
    if len(assets) != 126 or len(validation_rows) != 126 or len(vector_scripts) != 126:
        raise SystemExit("expected 126 scripts in decoded/recovered/vectors")
    if len(bundle_assets) != 126:
        raise SystemExit(f"expected 126 story_bundle assets, got {len(bundle_assets)}")

    decoded_paths = [asset["asset_path"] for asset in assets]
    library_paths = [asset["asset_path"] for asset in bundle_assets]
    asset_path_set = set(decoded_paths)
    basename_set = {script_basename(path) for path in decoded_paths}
    if len(asset_path_set) != 126 or len(set(library_paths)) != 126:
        raise SystemExit("duplicate asset_path in decoded corpus or story_bundle")
    if asset_path_set != set(library_paths):
        raise SystemExit("story_bundle script set differs from decoded corpus")
    if [row["asset_path"] for row in validation["per_script"]] != decoded_paths:
        raise SystemExit("recovered validation per_script order differs from decoded corpus")
    if [row["asset_path"] for row in vectors["script_vectors"]] != decoded_paths:
        raise SystemExit("vector script order differs from decoded corpus")
    assets_by_path = {asset["asset_path"]: asset for asset in assets}

    command_export_counts: dict[str, int] = {}
    condition_export_counts: dict[str, int] = {}
    script_rows: list[dict[str, Any]] = []
    dangling: list[dict[str, Any]] = []
    total_exports = 0
    total_command_exports = 0
    total_condition_exports = 0
    total_run_script_exports = 0
    total_unresolved_run_script = 0
    total_bp_exports = 0

    # Golden script rows follow story_bundle.json library order, which is the
    # order run_trace_scripts() emits script_summary records in (it differs from
    # decoded asset order at Search/CS_Search_BarDrink_CheersVoice).
    for path in library_paths:
        asset = assets_by_path[path]
        exports = asset["exports"]
        command_count = 0
        condition_count = 0
        run_script_count = 0
        unresolved_count = 0
        bp_count = 0
        for export in exports:
            cls = export["class_name"]
            if cls.startswith(COMMAND_PREFIXES):
                command_count += 1
                command_export_counts[cls] = command_export_counts.get(cls, 0) + 1
                if cls.startswith("BP_ChobiCommand_"):
                    bp_count += 1
                if cls == "CBS_Command_RunScript":
                    run_script_count += 1
                    target = run_script_target(export)
                    normalized = normalize_script_path(target)
                    resolved = (
                        normalized in asset_path_set
                        or script_basename(normalized) in basename_set
                    )
                    if not resolved:
                        unresolved_count += 1
                        dangling.append(
                            {
                                "script": path,
                                "export_index": export["export_index"],
                                "target": target,
                            }
                        )
            elif cls.startswith(CONDITION_PREFIXES):
                condition_count += 1
                condition_export_counts[cls] = condition_export_counts.get(cls, 0) + 1

        total_exports += len(exports)
        total_command_exports += command_count
        total_condition_exports += condition_count
        total_run_script_exports += run_script_count
        total_unresolved_run_script += unresolved_count
        total_bp_exports += bp_count

        vrow = validation_rows[path]
        srow = vector_scripts[path]
        category = asset["event_script_category"]
        recomputed = {
            "exports": len(exports),
            "commands": command_count,
            "conditions": condition_count,
            "run_script_exports": run_script_count,
            "unresolved_run_script_exports": unresolved_count,
            "unknown_bp_command_exports": bp_count,
        }
        for key, value in recomputed.items():
            if vrow[key] != value:
                raise SystemExit(
                    f"{path}: recovered validation {key}={vrow[key]} != recomputed {value}"
                )
            if srow[key] != value:
                raise SystemExit(
                    f"{path}: script vector {key}={srow[key]} != recomputed {value}"
                )
        if vrow["category"] != category or srow["category"] != category:
            raise SystemExit(f"{path}: category mismatch across corpus")
        if srow["status"] != vrow["status"]:
            raise SystemExit(f"{path}: status mismatch vector/recovered")

        script_rows.append(
            {
                "path": path,
                "category": category,
                "status": vrow["status"],
                "exports": len(exports),
                "commands": command_count,
                "conditions": condition_count,
                "run_script_exports": run_script_count,
                "unresolved_run_script_exports": unresolved_count,
                "bp_command_exports": bp_count,
                "asset_sha256": srow["asset_sha256"],
            }
        )

    if len(command_export_counts) != 173:
        raise SystemExit(
            f"decoded corpus uses {len(command_export_counts)} command classes, expected 173"
        )
    if len(condition_export_counts) != 41:
        raise SystemExit(
            f"decoded corpus uses {len(condition_export_counts)} condition classes, expected 41"
        )
    if len(dangling) != 1:
        raise SystemExit(f"expected 1 dangling RunScript target, found {len(dangling)}")
    if dangling[0]["script"] != "/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch":
        raise SystemExit(f"unexpected dangling RunScript script: {dangling[0]['script']}")

    behavioral_ids = [row.get("id", "") for row in vectors.get("behavioral_vectors", [])]
    vector_counts = {
        "vm_core": len(vectors.get("vm_core_vectors", [])),
        "commands": len(vectors["opcode_vectors"]["commands"]),
        "conditions": len(vectors["opcode_vectors"]["conditions"]),
        "opcode_total": len(vectors["opcode_vectors"]["commands"])
        + len(vectors["opcode_vectors"]["conditions"]),
        "serialization": len(vectors.get("serialization_vectors", [])),
        "behavioral": len(vectors.get("behavioral_vectors", [])),
        "scripts": len(vectors.get("script_vectors", [])),
    }
    vector_counts["total"] = sum(
        value for key, value in vector_counts.items() if key != "opcode_total"
    )
    declared_vectors = vectors.get("counts", {})
    declared_map = {
        "vm_core": "vm_core_vectors",
        "commands": "command_vectors",
        "conditions": "condition_vectors",
        "opcode_total": "opcode_vectors_total",
        "serialization": "serialization_vectors",
        "behavioral": "behavioral_vectors",
        "scripts": "script_vectors",
        "total": "total_vectors",
    }
    for key, declared_key in declared_map.items():
        if declared_vectors.get(declared_key) != vector_counts[key]:
            raise SystemExit(
                f"vector manifest {declared_key}={declared_vectors.get(declared_key)} "
                f"!= observed {vector_counts[key]}"
            )
    if vector_counts["behavioral"] != 48 or vector_counts["total"] != 481:
        raise SystemExit(f"unexpected vector counts: {vector_counts}")
    if len(behavioral_ids) != len(set(behavioral_ids)) or any(
        not isinstance(item, str) or not item for item in behavioral_ids
    ):
        raise SystemExit("behavioral vector ids are not 48 unique non-empty strings")

    commands: list[dict[str, Any]] = []
    typed_count = silent_count = bp_count_total = 0
    for cls in sorted(recovered_commands):
        row = recovered_commands[cls]
        decoded_exports = command_export_counts.get(cls, 0)
        if row.get("decoded_exports") != decoded_exports:
            raise SystemExit(
                f"command {cls}: contract exports {row.get('decoded_exports')} != decoded {decoded_exports}"
            )
        vrow = vector_commands.get(cls)
        if vrow is None or vrow.get("id") != f"command:{cls}":
            raise SystemExit(f"command {cls}: missing vector row")
        event_kind = row.get("event_kind")
        if event_kind is None:
            dispatch = "silent_control"
            silent_count += 1
        elif cls.startswith("BP_ChobiCommand_"):
            dispatch = "bp_blueprint"
            bp_count_total += 1
        else:
            dispatch = "typed_event"
            typed_count += 1
        if not isinstance(row.get("category"), str) or not row["category"]:
            raise SystemExit(f"command {cls}: missing category")
        commands.append(
            {
                "class": cls,
                "dispatch": dispatch,
                "event_kind": event_kind,
                "category": row["category"],
                "family": row.get("family", ""),
                "decoded_exports": decoded_exports,
            }
        )

    conditions: list[dict[str, Any]] = []
    used_condition_count = 0
    for cls in sorted(recovered_conditions):
        row = recovered_conditions[cls]
        decoded_exports = condition_export_counts.get(cls, 0)
        if row.get("decoded_exports") != decoded_exports:
            raise SystemExit(
                f"condition {cls}: contract exports {row.get('decoded_exports')} != decoded {decoded_exports}"
            )
        vrow = vector_conditions.get(cls)
        if vrow is None or vrow.get("id") != f"condition:{cls}":
            raise SystemExit(f"condition {cls}: missing vector row")
        used = decoded_exports > 0
        if bool(vrow.get("used_in_scripts")) != used:
            raise SystemExit(f"condition {cls}: used_in_scripts mismatch with decoded corpus")
        if used:
            used_condition_count += 1
            dispatch = "runtime_bcs" if row.get("family") == "BCS" else "native_cbs"
        else:
            dispatch = "unused_no_schema"
        conditions.append(
            {
                "class": cls,
                "dispatch": dispatch,
                "family": row.get("family", ""),
                "used": used,
                "decoded_exports": decoded_exports,
            }
        )

    if (typed_count, silent_count, bp_count_total) != (165, 4, 4):
        raise SystemExit(
            f"unexpected dispatch split typed={typed_count} silent={silent_count} bp={bp_count_total}"
        )
    if used_condition_count != 41:
        raise SystemExit(f"expected 41 used conditions, got {used_condition_count}")

    expected_counts = {
        "scripts": 126,
        "exports_total": 6547,
        "command_exports": 6054,
        "condition_exports": 367,
        "run_script_exports": 153,
        "unresolved_run_script_exports": 1,
        "bp_command_exports": 17,
    }
    actual_counts = {
        "scripts": len(script_rows),
        "exports_total": total_exports,
        "command_exports": total_command_exports,
        "condition_exports": total_condition_exports,
        "run_script_exports": total_run_script_exports,
        "unresolved_run_script_exports": total_unresolved_run_script,
        "bp_command_exports": total_bp_exports,
    }
    if actual_counts != expected_counts:
        raise SystemExit(f"corpus counts mismatch: {actual_counts} != {expected_counts}")

    sources = {
        RECOVERED_PATH.name: sha256_file(RECOVERED_PATH),
        DECODED_PATH.name: sha256_file(DECODED_PATH),
        VECTORS_PATH.name: sha256_file(VECTORS_PATH),
        BUNDLE_PATH.name: sha256_file(BUNDLE_PATH),
    }

    payload: dict[str, Any] = {
        "schema": SCHEMA,
        "generator": "tools/gameplay/p17_agent38_conformance.py",
        "sources": sources,
        "counts": {
            "commands": len(commands),
            "typed_commands": typed_count,
            "silent_commands": silent_count,
            "bp_commands": bp_count_total,
            "conditions": len(conditions),
            "conditions_used": used_condition_count,
            "conditions_unused": len(conditions) - used_condition_count,
            "vectors_total": vector_counts["total"],
            "behavioral_vectors": vector_counts["behavioral"],
            **actual_counts,
        },
        "vector_counts": vector_counts,
        "behavioral_vector_ids": behavioral_ids,
        "dangling_run_script": dangling[0],
        "commands": commands,
        "conditions": conditions,
        "scripts": script_rows,
    }
    canonical = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    content_sha = sha256_bytes(canonical)
    payload["content_sha256"] = content_sha
    pretty = (json.dumps(payload, indent=1, ensure_ascii=False) + "\n").encode("utf-8")
    return payload, pretty, content_sha


def load_golden_file() -> dict[str, Any]:
    if not GOLDEN_PATH.exists():
        raise SystemExit(f"golden file missing: {GOLDEN_PATH}")
    return load_json(GOLDEN_PATH)


def check_golden(verbose: bool = True) -> tuple[bool, dict[str, Any], str]:
    payload, pretty, content_sha = build_golden()
    if not GOLDEN_PATH.exists():
        if verbose:
            print(
                f"p17_agent38_conformance: FAIL golden missing: {GOLDEN_PATH}; "
                f"regenerate with --emit (content_sha256={content_sha})"
            )
        return False, payload, content_sha
    committed = GOLDEN_PATH.read_bytes()
    if committed != pretty:
        committed_sha = sha256_bytes(committed)
        if verbose:
            print(
                "p17_agent38_conformance: FAIL golden stale/out-of-date: "
                f"file_sha256={committed_sha} expected_file_sha256={sha256_bytes(pretty)} "
                f"content_sha256={content_sha}"
            )
        return False, payload, content_sha
    if verbose:
        counts = payload["counts"]
        print(
            "p17_agent38_conformance: OK "
            f"golden_sha256={sha256_bytes(committed)} content_sha256={content_sha} "
            f"commands={counts['commands']} (typed={counts['typed_commands']} "
            f"silent={counts['silent_commands']} bp={counts['bp_commands']}) "
            f"conditions={counts['conditions']} (used={counts['conditions_used']} "
            f"unused={counts['conditions_unused']}) scripts={counts['scripts']} "
            f"exports={counts['exports_total']} run_scripts={counts['run_script_exports']} "
            f"dangling={counts['unresolved_run_script_exports']} bp_exports={counts['bp_command_exports']} "
            f"recovered_sha={payload['sources'][RECOVERED_PATH.name]} "
            f"decoded_sha={payload['sources'][DECODED_PATH.name]}"
        )
    return True, payload, content_sha


def add_violation(violations: dict[str, Any], category: str, message: str) -> None:
    bucket = violations["by_category"].setdefault(category, {"count": 0, "samples": []})
    bucket["count"] += 1
    if len(bucket["samples"]) < 8:
        bucket["samples"].append(message)
    violations["count"] += 1


def parse_trace_lines(raw: bytes) -> tuple[list[bytes], list[dict[str, Any]]]:
    lines = raw.split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    # Tolerate CRLF if a harness was run in text mode; JSON always uses LF.
    normalized = [line[:-1] if line.endswith(b"\r") else line for line in lines]
    records = []
    for index, line in enumerate(normalized):
        try:
            record = json.loads(line.decode("utf-8"))
        except Exception as exc:  # pragma: no cover - malformed trace path
            raise ValueError(f"line {index + 1}: invalid JSON: {exc}") from exc
        if not isinstance(record, dict):
            raise ValueError(f"line {index + 1}: record is not a JSON object")
        records.append(record)
    return normalized, records


def validate_trace_bytes(
    raw: bytes, golden: dict[str, Any], mode: str
) -> tuple[dict[str, Any], dict[str, Any]]:
    violations: dict[str, Any] = {"count": 0, "by_category": {}}
    result: dict[str, Any] = {"mode": mode, "ok": False}

    if b"\r\n" in raw:
        add_violation(
            violations,
            "trace_format",
            f"trace contains CRLF line endings; JSONL hashes require LF only",
        )
    try:
        lines, records = parse_trace_lines(raw)
    except ValueError as exc:
        add_violation(violations, "trace_format", str(exc))
        return result, violations
    if not records:
        add_violation(violations, "trace_format", "empty JSONL trace")
        return result, violations

    command_rows = {row["class"]: row for row in golden["commands"]}
    golden_scripts = golden["scripts"]
    golden_by_path = {row["path"]: row for row in golden_scripts}

    suite = records[-1]
    if suite.get("type") != "suite_summary":
        add_violation(
            violations, "trace_format", "last JSONL record is not suite_summary"
        )
        return result, violations
    record_lines = lines[:-1]
    record_records = records[:-1]

    suite_summary_fields = (
        "scripts",
        "finished",
        "faulted",
        "events",
        "diagnostics",
        "commands_executed",
        "unknown_commands",
        "conditions_handled",
        "conditions_unhandled",
        "records_sha256",
        "suite_trace_hash",
        "strict_unknown_commands",
        "isolated",
    )
    summary_view = {key: suite.get(key) for key in suite_summary_fields}
    result["summary"] = summary_view

    if suite.get("schema") != TRACE_SCHEMA:
        add_violation(
            violations,
            "trace_format",
            f"schema={suite.get('schema')!r} != {TRACE_SCHEMA!r}",
        )
    if record_records and any(r.get("type") == "suite_summary" for r in record_records):
        add_violation(violations, "trace_format", "multiple suite_summary records")

    # Exact record digest (all pre-suite JSONL lines, including script_summary)
    # and suite FNV hash (event + diagnostic lines only; trace_harness.cpp
    # appends script_summary lines via append_script_line without hashing them).
    records_text = b"".join(line + b"\n" for line in record_lines)
    computed_records_sha = sha256_bytes(records_text)
    if computed_records_sha != suite.get("records_sha256"):
        add_violation(
            violations,
            "digest",
            f"records_sha256={suite.get('records_sha256')!r} recomputed={computed_records_sha}",
        )
    hashed_text = b"".join(
        line + b"\n"
        for line, record in zip(record_lines, record_records)
        if record.get("type") in ("event", "diagnostic")
    )
    computed_suite_hash = fnv1a_hex(hashed_text)
    if computed_suite_hash != suite.get("suite_trace_hash"):
        add_violation(
            violations,
            "digest",
            f"suite_trace_hash={suite.get('suite_trace_hash')!r} recomputed={computed_suite_hash}",
        )

    if mode == "strict":
        expect_strict = True
        expect_isolated = True
    elif mode == "shared":
        expect_strict = False
        expect_isolated = False
    else:
        expect_strict = False
        expect_isolated = True
    if suite.get("strict_unknown_commands") is not expect_strict:
        add_violation(
            violations,
            "options",
            f"strict_unknown_commands={suite.get('strict_unknown_commands')!r} expected {expect_strict}",
        )
    if suite.get("isolated") is not expect_isolated:
        add_violation(
            violations,
            "options",
            f"isolated={suite.get('isolated')!r} expected {expect_isolated}",
        )
    if suite.get("max_steps") != 200000 or suite.get("default_choice") != 1:
        add_violation(
            violations,
            "options",
            f"unexpected default driver options max_steps={suite.get('max_steps')} default_choice={suite.get('default_choice')}",
        )

    # Walk records in emission order.  Harness emits for each script:
    # zero+ event records, zero+ diagnostic records, one script_summary.
    scripts_seen: list[str] = []
    summaries: list[dict[str, Any]] = []
    per_script_events: list[dict[str, Any]] = []
    per_script_diags: list[dict[str, Any]] = []
    current_script: str | None = None
    current_event_lines: list[bytes] = []
    current_diag_lines: list[bytes] = []

    def check_script_summary(
        summary: dict[str, Any],
        events: list[dict[str, Any]],
        diagnostics: list[dict[str, Any]],
        script_lines: list[bytes],
    ) -> None:
        script = summary.get("script", "")
        row = golden_by_path.get(script)
        if row is None:
            add_violation(violations, "script_identity", f"unknown script in summary: {script}")
            return
        if summary.get("category") != row["category"]:
            add_violation(
                violations,
                "script_identity",
                f"{script}: summary category={summary.get('category')!r} golden={row['category']!r}",
            )
        if summary.get("finished") is not True or summary.get("faulted") is not False:
            add_violation(
                violations,
                "script_status",
                f"{script}: status={summary.get('status')!r} finished={summary.get('finished')!r} "
                f"faulted={summary.get('faulted')!r} first_error={summary.get('first_error')!r}",
            )
        if summary.get("status") != "Finished":
            add_violation(
                violations,
                "script_status",
                f"{script}: final status={summary.get('status')!r} != Finished",
            )
        if summary.get("unknown_commands") != 0:
            add_violation(
                violations,
                "unknown_commands",
                f"{script}: unknown_commands={summary.get('unknown_commands')}",
            )
        if summary.get("unknown_classes"):
            add_violation(
                violations,
                "unknown_commands",
                f"{script}: unknown_classes={summary.get('unknown_classes')}",
            )
        if summary.get("events") != len(events):
            add_violation(
                violations,
                "summary_arithmetic",
                f"{script}: summary events={summary.get('events')} != records {len(events)}",
            )
        if summary.get("diagnostics") != len(diagnostics):
            add_violation(
                violations,
                "summary_arithmetic",
                f"{script}: summary diagnostics={summary.get('diagnostics')} != records {len(diagnostics)}",
            )
        expected_hash = fnv1a_hex(b"".join(line + b"\n" for line in script_lines))
        if summary.get("trace_hash") != expected_hash:
            add_violation(
                violations,
                "digest",
                f"{script}: trace_hash={summary.get('trace_hash')!r} recomputed={expected_hash}",
            )

        event_kind_counts: dict[str, int] = {}
        route_counts: dict[str, int] = {}
        for event in events:
            kind = event.get("kind", "")
            event_kind_counts[kind] = event_kind_counts.get(kind, 0) + 1
            route = event.get("category", "")
            route_counts[route] = route_counts.get(route, 0) + 1
            if event.get("script") != script:
                add_violation(
                    violations,
                    "trace_format",
                    f"{script}: event record script={event.get('script')!r}",
                )
                continue
            command_class = event.get("command_class", "")
            if command_class:
                cmd_row = command_rows.get(command_class)
                if cmd_row is None:
                    add_violation(
                        violations,
                        "command_contract",
                        f"{script}: event command_class {command_class!r} not in 173-class contract",
                    )
                    continue
                if cmd_row["dispatch"] == "silent_control":
                    add_violation(
                        violations,
                        "command_contract",
                        f"{script}: silent command {command_class} emitted event kind={kind!r}",
                    )
                    continue
                if kind != cmd_row["event_kind"]:
                    add_violation(
                        violations,
                        "command_contract",
                        f"{script}: {command_class} kind={kind!r} != recovered {cmd_row['event_kind']!r}",
                    )
                if route != cmd_row["category"]:
                    add_violation(
                        violations,
                        "route_contract",
                        f"{script}: {command_class} kind={kind!r} route={route!r} != recovered {cmd_row['category']!r}",
                    )
            elif kind == "command":
                add_violation(
                    violations,
                    "unknown_commands",
                    f"{script}: generic unknown command event class={event.get('payload', {}).get('class_name')!r}",
                )
            elif kind not in LIFECYCLE_KINDS:
                add_violation(
                    violations,
                    "trace_format",
                    f"{script}: non-lifecycle event kind={kind!r} has empty command_class",
                )
        if summary.get("event_kinds") != event_kind_counts:
            add_violation(
                violations,
                "summary_arithmetic",
                f"{script}: event_kinds mismatch",
            )
        if summary.get("route_categories") != route_counts:
            add_violation(
                violations,
                "summary_arithmetic",
                f"{script}: route_categories mismatch",
            )
        missing = []
        for event in events:
            if event.get("kind") in ("run_script", "jump"):
                payload = event.get("payload")
                if isinstance(payload, dict) and payload.get("resolved") is False:
                    if event.get("kind") == "run_script":
                        missing.append(f"run_script:{payload.get('script_path', '')}")
                    else:
                        missing.append(f"jump:{payload.get('label', '')}")
        if summary.get("missing_targets") != missing:
            add_violation(
                violations,
                "summary_arithmetic",
                f"{script}: missing_targets={summary.get('missing_targets')!r} recomputed={missing!r}",
            )
        if summary.get("conditions_unhandled") != 0:
            add_violation(
                violations,
                "conditions",
                f"{script}: conditions_unhandled={summary.get('conditions_unhandled')}",
            )

    for line, record in zip(record_lines, record_records):
        rtype = record.get("type")
        if rtype in ("event", "diagnostic"):
            script = record.get("script", "")
            if current_script is None:
                current_script = script
            if script != current_script:
                add_violation(
                    violations,
                    "trace_format",
                    f"{rtype} for {script!r} after current script {current_script!r}",
                )
            if rtype == "event":
                current_event_lines.append(line)
            else:
                current_diag_lines.append(line)
        elif rtype == "script_summary":
            script = record.get("script", "")
            if current_script is not None and script != current_script:
                add_violation(
                    violations,
                    "trace_format",
                    f"script_summary {script!r} != current script {current_script!r}",
                )
            script_lines = current_event_lines + current_diag_lines
            events = [json.loads(l.decode("utf-8")) for l in current_event_lines]
            diags = [json.loads(l.decode("utf-8")) for l in current_diag_lines]
            check_script_summary(record, events, diags, script_lines)
            scripts_seen.append(script)
            summaries.append(record)
            per_script_events.extend(events)
            per_script_diags.extend(diags)
            current_script = None
            current_event_lines = []
            current_diag_lines = []
        else:
            add_violation(
                violations, "trace_format", f"unexpected record type {rtype!r}"
            )

    if current_script is not None:
        add_violation(
            violations,
            "trace_format",
            f"script {current_script!r} has records but no script_summary",
        )

    expected_order = [row["path"] for row in golden_scripts]
    # In shared/non-isolated mode, a script may execute nested scripts without
    # emitting their summaries; the harness still emits all 126 root summaries
    # in library order.  Keep the strict order check for all modes.
    if scripts_seen != expected_order:
        if len(scripts_seen) != len(expected_order):
            add_violation(
                violations,
                "script_order",
                f"script_summary count={len(scripts_seen)} != 126",
            )
        else:
            first_diff = next(
                (
                    i
                    for i, (a, b) in enumerate(zip(scripts_seen, expected_order))
                    if a != b
                ),
                -1,
            )
            add_violation(
                violations,
                "script_order",
                f"script_summary order differs at index {first_diff}: "
                f"{scripts_seen[first_diff if first_diff >= 0 else 0]!r} != "
                f"{expected_order[first_diff if first_diff >= 0 else 0]!r}",
            )

    # Suite aggregate checks.
    if suite.get("scripts") != len(summaries) or suite.get("scripts") != 126:
        add_violation(
            violations,
            "suite_arithmetic",
            f"suite scripts={suite.get('scripts')} summaries={len(summaries)} expected 126",
        )
    expected_finished = sum(1 for s in summaries if s.get("finished") is True)
    expected_faulted = sum(1 for s in summaries if s.get("faulted") is True)
    if suite.get("finished") != expected_finished or suite.get("finished") != 126:
        add_violation(
            violations,
            "suite_arithmetic",
            f"suite finished={suite.get('finished')} expected={expected_finished}/126",
        )
    if suite.get("faulted") != expected_faulted or suite.get("faulted") != 0:
        add_violation(
            violations,
            "suite_arithmetic",
            f"suite faulted={suite.get('faulted')} expected={expected_faulted}/0",
        )
    if suite.get("events") != len(per_script_events):
        add_violation(
            violations,
            "suite_arithmetic",
            f"suite events={suite.get('events')} records={len(per_script_events)}",
        )
    if suite.get("diagnostics") != len(per_script_diags):
        add_violation(
            violations,
            "suite_arithmetic",
            f"suite diagnostics={suite.get('diagnostics')} records={len(per_script_diags)}",
        )
    if suite.get("unknown_commands") != 0 or suite.get("unknown_classes"):
        add_violation(
            violations,
            "unknown_commands",
            f"suite unknown_commands={suite.get('unknown_commands')} unknown_classes={suite.get('unknown_classes')}",
        )
    if suite.get("conditions_unhandled") != 0:
        add_violation(
            violations,
            "conditions",
            f"suite conditions_unhandled={suite.get('conditions_unhandled')}",
        )
    expected_handled = sum(int(s.get("conditions_handled", 0)) for s in summaries)
    if suite.get("conditions_handled") != expected_handled:
        add_violation(
            violations,
            "suite_arithmetic",
            f"suite conditions_handled={suite.get('conditions_handled')} sum={expected_handled}",
        )
    suite_event_kinds: dict[str, int] = {}
    suite_route_categories: dict[str, int] = {}
    for event in per_script_events:
        kind = event.get("kind", "")
        suite_event_kinds[kind] = suite_event_kinds.get(kind, 0) + 1
        route = event.get("category", "")
        suite_route_categories[route] = suite_route_categories.get(route, 0) + 1
    if suite.get("event_kinds") != suite_event_kinds:
        add_violation(
            violations,
            "suite_arithmetic",
            "suite event_kinds aggregate mismatch",
        )
    if suite.get("route_categories") != suite_route_categories:
        add_violation(
            violations,
            "suite_arithmetic",
            "suite route_categories aggregate mismatch",
        )
    expected_missing: list[str] = []
    for summary in summaries:
        expected_missing.extend(summary.get("missing_targets", []))
    if suite.get("missing_targets") != expected_missing:
        add_violation(
            violations,
            "suite_arithmetic",
            "suite missing_targets aggregate mismatch",
        )
    if suite.get("error"):
        add_violation(
            violations, "suite_error", f"suite error={suite.get('error')!r}"
        )

    result["ok"] = violations["count"] == 0
    result["summary"] = {
        **summary_view,
        "contract_events": len(per_script_events),
        "contract_diagnostics": len(per_script_diags),
    }
    return result, violations


def summarize_violations(violations: dict[str, Any]) -> dict[str, Any]:
    return {
        "count": violations["count"],
        "by_category": violations["by_category"],
    }


def run_harness_command(
    exe: str, mode: str, trace_out: str | None
) -> tuple[int, bytes, str]:
    cmd = [exe, "--bundle", str(BUNDLE_PATH)]
    if mode == "strict":
        cmd.append("--strict-unknown")
    elif mode == "shared":
        cmd.append("--shared-state")
    temp_dir: tempfile.TemporaryDirectory[str] | None = None
    if trace_out is not None:
        out_path = Path(trace_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
    else:
        temp_dir = tempfile.TemporaryDirectory(prefix="p17_agent38_trace_")
        out_path = Path(temp_dir.name) / "trace.jsonl"
    cmd.extend(["--out", str(out_path)])
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=600,
            check=False,
        )
        raw = out_path.read_bytes() if out_path.exists() else b""
        stderr_text = proc.stderr.decode("utf-8", errors="replace").strip()
        return proc.returncode, raw, stderr_text
    finally:
        if temp_dir is not None:
            temp_dir.cleanup()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify committed golden matches current sources (default)",
    )
    parser.add_argument(
        "--emit", action="store_true", help="write/refresh the golden file"
    )
    parser.add_argument(
        "--run-harness", metavar="EXE", help="run dg_eventscript_harness and audit it"
    )
    parser.add_argument(
        "--validate-jsonl", metavar="PATH", help="audit an existing JSONL trace"
    )
    parser.add_argument(
        "--mode",
        choices=("strict", "default", "shared"),
        default="strict",
        help="harness mode for --run-harness (default strict)",
    )
    parser.add_argument("--trace-out", help="keep harness JSONL at this path")
    parser.add_argument("--json-out", help="write machine-readable result JSON")
    args = parser.parse_args(argv)

    if args.emit:
        payload, pretty, content_sha = build_golden()
        GOLDEN_PATH.write_bytes(pretty)
        counts = payload["counts"]
        print(
            "p17_agent38_conformance: WROTE "
            f"{GOLDEN_PATH.relative_to(ROOT)} bytes={len(pretty)} "
            f"file_sha256={sha256_bytes(pretty)} content_sha256={content_sha} "
            f"commands={counts['commands']} conditions={counts['conditions']} "
            f"scripts={counts['scripts']}"
        )
        return 0

    ok_golden, golden, _content_sha = check_golden(verbose=True)
    if args.validate_jsonl is None and args.run_harness is None:
        return 0 if ok_golden else 1
    if not ok_golden:
        return 1

    if args.validate_jsonl is not None:
        path = Path(args.validate_jsonl)
        if not path.exists():
            print(f"p17_agent38_conformance: FAIL trace missing: {path}")
            return 2
        raw = path.read_bytes()
        result, violations = validate_trace_bytes(raw, golden, args.mode)
        result["trace"] = str(path)
        result["harness_exit_code"] = None
        result["harness_stderr"] = ""
    else:
        rc, raw, stderr_text = run_harness_command(
            args.run_harness, args.mode, args.trace_out
        )
        if not raw:
            result = {"mode": args.mode, "ok": False}
            violations = {"count": 1, "by_category": {}}
            add_violation(
                violations,
                "harness_execution",
                f"harness produced no trace (exit={rc}) stderr={stderr_text[:500]!r}",
            )
        else:
            result, violations = validate_trace_bytes(raw, golden, args.mode)
        result["harness_exit_code"] = rc
        result["harness_stderr"] = stderr_text
        if rc != 0:
            add_violation(
                violations,
                "harness_exit",
                f"harness exit code {rc}; stderr={stderr_text[:500]!r}",
            )
            result["ok"] = False

    result["violations"] = summarize_violations(violations)
    result["golden_content_sha256"] = golden.get("content_sha256")
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    summary = result.get("summary", {})
    print(
        "p17_agent38_conformance: "
        + ("OK " if result.get("ok") and violations["count"] == 0 else "FAIL ")
        + f"mode={args.mode} harness_exit={result.get('harness_exit_code')} "
        f"scripts={summary.get('scripts')} finished={summary.get('finished')} "
        f"faulted={summary.get('faulted')} events={summary.get('events')} "
        f"diagnostics={summary.get('diagnostics')} "
        f"unknown_commands={summary.get('unknown_commands')} "
        f"conditions_handled={summary.get('conditions_handled')} "
        f"conditions_unhandled={summary.get('conditions_unhandled')} "
        f"records_sha256={summary.get('records_sha256')} "
        f"suite_trace_hash={summary.get('suite_trace_hash')} "
        f"violations={violations['count']}"
    )
    for category, bucket in sorted(violations["by_category"].items()):
        sample = bucket["samples"][0] if bucket["samples"] else ""
        print(f"  [{category}] count={bucket['count']} sample={sample}")
    return 0 if result.get("ok") and violations["count"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
