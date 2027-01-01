#!/usr/bin/env python3
"""Independent acceptance gate for task p17 (EventScript VM handlers).

Task p17 helper deliverable (agent-53).  This script audits a repo checkout
(and, when a built ``dg_eventscript_harness`` is available, its actual JSONL
traces) against the p17 acceptance criteria:

  * p09 recovered contract + vector artifacts are intact;
  * all 173 recovered command classes and 53 condition classes are routed by
    non-comment C++ source in ``src/story``;
  * the 4 formerly unknown ``BP_ChobiCommand_*_C`` classes are handled by a
    real BP program module and dispatched before the generic table lookup;
  * ``CBS_Command_Wait`` reads ``Seconds`` only (never ``MaxWaitSeconds``);
  * ``CBS_Command_RunScript`` carries the exact p09 missing/not-compiled/
    recursion diagnostic literals (no invented alias);
  * all 126 decoded scripts finish deterministically in isolated, strict
    unknown, and shared-state modes with zero unknown commands/faults;
  * trace checksums (per-script FNV, suite FNV, records SHA-256), summary
    totals, and record schema are internally consistent;
  * the C++ test binaries pass (and optional integrated helper artifacts are
    validated when present).

The gate never modifies the target checkout.  It writes traces to a work
directory (a fresh temp dir by default, or ``--work-dir``) and only reads
source/analysis/test files.

Exit codes: 0 = no FAIL, 1 = at least one FAIL, 2 = usage/internal error.
Stdlib only; Python 3.9+.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

GATE_SCHEMA = "dgps4.p17_acceptance_gate/1"
GATE_ID = "p17-agent53-gate"

TRACE_SCHEMA = "dgps4.eventscript_trace/1"
P09_RECOVERED_SCHEMA = "dgps4.eventscript_vm_recovered/1"
P09_VECTORS_SCHEMA = "dgps4.eventscript_vm_vectors/1"
CONTRACT_SCHEMA = "dgps4.eventscript_handler_contract/1"
ORACLE_SCHEMA = "dgps4.recovered_oracle_vectors/1"

EXPECTED_SCRIPTS = 126
EXPECTED_VECTORS_TOTAL = 481
EXPECTED_VECTOR_COUNTS = {
    "vm_core_vectors": 39,
    "command_vectors": 173,
    "condition_vectors": 53,
    "opcode_vectors_total": 226,
    "serialization_vectors": 42,
    "behavioral_vectors": 48,
    "script_vectors": 126,
    "total_vectors": 481,
}

P09_SHA256 = {
    "analysis/gameplay/eventscript_vm_recovered.json":
        "c12451a6f23266ac68e058e393e118b43916abac222693e89b5c2d08f0d66642",
    "docs/gameplay/eventscript_vm_recovered.md":
        "945049fc4657b0328aa052e67d2285d5ed5a16bd1b170e287855f6b03b799362",
    "tests/vectors/eventscript_vm_vectors.json":
        "9d7793311fce4c665160cfc376263a9719bbf4a8e1fa7a9a5dad431202b91837",
}

BP_CLASSES = (
    "BP_ChobiCommand_AddCoinBattleWin_C",
    "BP_ChobiCommand_HideCoinUI_C",
    "BP_ChobiCommand_HideSelectGlassGuide_C",
    "BP_ChobiCommand_ShowSelectGlassGuide_C",
)

MISSING_RUN_SCRIPT_TARGET = (
    "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00"
)

RUN_SCRIPT_DIAGNOSTIC_LITERALS = (
    "the script asset could not be resolved",
    "the target script is not compiled: ",
    "the target script is already running further up the call chain",
    "the target script is the one that started this run",
)
LEGACY_RUN_SCRIPT_DIAGNOSTIC = "RunScript target not found"

FNV_OFFSET = 1469598103934665603
FNV_PRIME = 1099511628211
MASK64 = 0xFFFFFFFFFFFFFFFF

CPP_EXTS = {".cpp", ".cc", ".cxx", ".hpp", ".hh", ".h"}
FORBIDDEN_DIAGNOSTIC_PATTERNS = (
    "unknown condition class",
    "command class not in decoded handler catalog",
    "unknown command class",
    "not implemented",
    "unimplemented",
    "placeholder",
    "stub command",
)

CBS_COMMAND_COUNTS = {"BCS": 157, "BP": 4, "CBS": 12}
CBS_CONDITION_COUNTS = {"BCS": 46, "CBS": 7}


@dataclass
class CheckResult:
    id: str
    status: str  # PASS | FAIL | SKIP | WARN
    summary: str
    evidence: Dict[str, Any] = field(default_factory=dict)
    optional: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "status": self.status,
            "summary": self.summary,
            "evidence": self.evidence,
            "optional": self.optional,
        }


class GateUsageError(Exception):
    pass


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fnv1a64_lines(lines: Sequence[bytes]) -> str:
    """p70/p09 host trace hash: offset 1469598103934665603, prime 2^40+435."""
    value = FNV_OFFSET
    for line in lines:
        for byte in line:
            value ^= byte
            value = (value * FNV_PRIME) & MASK64
    return f"{value:016x}"


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def unescape_cpp(raw: str) -> str:
    out: List[str] = []
    i = 0
    while i < len(raw):
        ch = raw[i]
        if ch != "\\" or i + 1 >= len(raw):
            out.append(ch)
            i += 1
            continue
        nxt = raw[i + 1]
        mapping = {"n": "\n", "t": "\t", "r": "\r", "0": "\0", "\\": "\\",
                   '"': '"', "'": "'"}
        if nxt in mapping:
            out.append(mapping[nxt])
            i += 2
        elif nxt == "x" and i + 3 < len(raw):
            try:
                out.append(chr(int(raw[i + 2:i + 4], 16)))
                i += 4
            except ValueError:
                out.append(nxt)
                i += 2
        else:
            out.append(nxt)
            i += 2
    return "".join(out)


def scan_cpp(text: str) -> Tuple[str, List[str]]:
    """Return a length-preserving masked copy and all string literals.

    Comments and the interiors of string/char literals (including simple raw
    strings) are replaced with spaces so brace matching and regex searches see
    code only.  Newlines are preserved so offsets remain aligned with ``text``.
    """
    masked = list(text)
    literals: List[str] = []
    i = 0
    n = len(text)

    def blank(index: int) -> None:
        if text[index] not in "\r\n":
            masked[index] = " "

    while i < n:
        ch = text[i]
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            j = i
            while j < n and text[j] not in "\r\n":
                blank(j)
                j += 1
            i = j
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            blank(i)
            blank(i + 1)
            j = i + 2
            while j < n and not (text[j] == "*" and j + 1 < n and
                                 text[j + 1] == "/"):
                blank(j)
                j += 1
            if j < n:
                blank(j)
                if j + 1 < n:
                    blank(j + 1)
                j += 2
            i = j
            continue
        raw_match = None
        if ch == "R" and i + 1 < n and text[i + 1] == '"':
            prefix_ok = i == 0 or not (text[i - 1].isalnum() or
                                       text[i - 1] == "_")
            if prefix_ok:
                paren = text.find("(", i + 2)
                if paren >= 0:
                    delim = text[i + 2:paren]
                    if len(delim) <= 16 and not any(
                            c in delim for c in ' ()\\\t\n"'):
                        raw_match = (i, paren, delim)
        if raw_match is not None:
            start, paren, delim = raw_match
            close_token = ")" + delim + '"'
            close = text.find(close_token, paren + 1)
            if close >= 0:
                literals.append(text[paren + 1:close])
                for k in range(start, close + len(close_token)):
                    blank(k)
                i = close + len(close_token)
                continue
        if ch == '"':
            j = i + 1
            buf: List[str] = []
            blank(i)
            while j < n:
                cur = text[j]
                if cur == "\\" and j + 1 < n:
                    buf.append(cur)
                    buf.append(text[j + 1])
                    blank(j)
                    blank(j + 1)
                    j += 2
                    continue
                if cur == '"':
                    blank(j)
                    j += 1
                    break
                buf.append(cur)
                blank(j)
                j += 1
            literals.append(unescape_cpp("".join(buf)))
            i = j
            continue
        if ch == "'":
            j = i + 1
            blank(i)
            while j < n:
                cur = text[j]
                if cur == "\\" and j + 1 < n:
                    blank(j)
                    blank(j + 1)
                    j += 2
                    continue
                blank(j)
                j += 1
                if cur == "'":
                    break
            i = j
            continue
        i += 1
    return "".join(masked), literals


def find_function_body(original: str, masked: str,
                       definition_regex: str) -> Optional[Dict[str, Any]]:
    """Locate a function definition and extract its brace-balanced body."""
    match = re.search(definition_regex, masked)
    if match is None:
        return None
    brace = -1
    for idx in range(match.end(), len(masked)):
        ch = masked[idx]
        if ch == ";":
            return None
        if ch == "{":
            brace = idx
            break
    if brace < 0:
        return None
    depth = 0
    end = -1
    for idx in range(brace, len(masked)):
        ch = masked[idx]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end = idx
                break
    if end < 0:
        return None
    body_original = original[brace:end + 1]
    body_masked = masked[brace:end + 1]
    _, body_literals = scan_cpp(body_original)
    return {
        "start": brace,
        "end": end,
        "text": body_original,
        "masked": body_masked,
        "literals": body_literals,
    }


def load_story_sources(repo: Path) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    root = repo / "src" / "story"
    if not root.is_dir():
        return records
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in CPP_EXTS:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        masked, literals = scan_cpp(text)
        records.append({
            "path": path,
            "rel": path.relative_to(repo).as_posix(),
            "text": text,
            "masked": masked,
            "literals": literals,
        })
    return records


def audit_class_coverage(literals: Iterable[str], commands: Iterable[str],
                         conditions: Iterable[str]) -> Dict[str, Any]:
    literal_set = set(literals)
    command_list = sorted(commands)
    condition_list = sorted(conditions)
    missing_commands = [name for name in command_list
                        if name not in literal_set]
    missing_conditions: List[str] = []
    condition_full = 0
    condition_short = 0
    condition_short_matches: List[str] = []
    prefix = "BCS_ChobiCondition_"
    for name in condition_list:
        if name in literal_set:
            condition_full += 1
            continue
        if name.startswith(prefix) and name[len(prefix):] in literal_set:
            condition_short += 1
            condition_short_matches.append(name)
            continue
        missing_conditions.append(name)
    return {
        "literal_count": len(literal_set),
        "commands_total": len(command_list),
        "commands_present": len(command_list) - len(missing_commands),
        "missing_commands": missing_commands,
        "conditions_total": len(condition_list),
        "conditions_present": len(condition_list) - len(missing_conditions),
        "conditions_full_matches": condition_full,
        "conditions_short_matches": condition_short,
        "condition_short_matches": condition_short_matches,
        "missing_conditions": missing_conditions,
    }


def audit_wait_sources(records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Audit that the CBS_Command_Wait path reads Seconds, not MaxWaitSeconds."""
    errors: List[str] = []
    handler = None
    handler_rel = ""
    exec_wait = None
    exec_rel = ""
    handle_re = r"ScriptVm::Flow\s+ScriptVm::handle_wait_seconds\s*\("
    exec_re = r"\bWaitExecution\s+execute_wait\s*\("
    for rec in records:
        if handler is None:
            body = find_function_body(rec["text"], rec["masked"], handle_re)
            if body is not None:
                handler = body
                handler_rel = rec["rel"]
        if exec_wait is None:
            body = find_function_body(rec["text"], rec["masked"], exec_re)
            if body is not None:
                exec_wait = body
                exec_rel = rec["rel"]

    if handler is not None:
        handler_lits = set(handler["literals"])
        if "MaxWaitSeconds" in handler_lits:
            errors.append(
                f"{handler_rel}: handle_wait_seconds reads MaxWaitSeconds")
        if "Seconds" not in handler_lits and "execute_wait" not in handler["masked"]:
            errors.append(
                f"{handler_rel}: handle_wait_seconds does not read Seconds "
                "or call execute_wait")
        if "execute_wait" in handler["masked"] and exec_wait is not None:
            if "MaxWaitSeconds" in set(exec_wait["literals"]):
                errors.append(
                    f"{exec_rel}: execute_wait reads MaxWaitSeconds")
    if exec_wait is not None:
        exec_lits = set(exec_wait["literals"])
        if "MaxWaitSeconds" in exec_lits:
            message = f"{exec_rel}: execute_wait reads MaxWaitSeconds"
            if message not in errors:
                errors.append(message)
        if "Seconds" not in exec_lits:
            errors.append(f"{exec_rel}: execute_wait does not read Seconds")
    if handler is None:
        vm = next((r for r in records
                   if r["rel"].endswith("src/story/src/vm.cpp")), None)
        if vm is not None and "execute_wait" in vm["masked"]:
            if exec_wait is None:
                errors.append(
                    "vm.cpp references execute_wait but no clean definition "
                    "was found")
        else:
            errors.append(
                "no handle_wait_seconds definition or execute_wait dispatch "
                "found")

    return {
        "ok": not errors,
        "errors": errors,
        "handler_file": handler_rel,
        "handler_reads_seconds":
            bool(handler and ("Seconds" in handler["literals"] or
                              "execute_wait" in handler["masked"])),
        "handler_reads_max_wait_seconds":
            bool(handler and "MaxWaitSeconds" in handler["literals"]),
        "execute_wait_file": exec_rel,
        "execute_wait_clean":
            bool(exec_wait is not None and
                 "MaxWaitSeconds" not in exec_wait["literals"] and
                 "Seconds" in exec_wait["literals"]),
    }


def audit_bp_sources(records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Audit static BP dispatch wiring and BP program module presence."""
    errors: List[str] = []
    module_files: List[str] = []
    for rec in records:
        if ("find_bp_program" in rec["masked"] and
                all(name in rec["literals"] for name in BP_CLASSES)):
            module_files.append(rec["rel"])
    if not module_files:
        errors.append(
            "no source file combines find_bp_program with all 4 BP classes")

    vm = next((r for r in records
               if r["rel"].endswith("src/story/src/vm.cpp")), None)
    bp_call_offset = -1
    table_call_offset = -1
    if vm is None:
        errors.append("src/story/src/vm.cpp not found")
    else:
        call_match = re.search(
            r"\b(?:find_bp_program|execute_bp_program)\b", vm["masked"])
        table_match = re.search(r"\bfind_command_handler\b", vm["masked"])
        if call_match is None:
            errors.append(
                "vm.cpp does not call find_bp_program/execute_bp_program")
        else:
            bp_call_offset = call_match.start()
            if table_match is not None:
                table_call_offset = table_match.start()
                if bp_call_offset > table_call_offset:
                    errors.append(
                        "vm.cpp consults find_command_handler before BP "
                        "dispatch")
        if vm is not None and "find_bp_program" not in vm["masked"] and \
                "execute_bp_program" not in vm["masked"]:
            errors.append("vm.cpp has no BP dispatch reference")

    table = next((r for r in records
                  if r["rel"].endswith("src/story/src/command_table.cpp")),
                 None)
    stale_generic_bp_entries = 0
    if table is not None:
        stale_generic_bp_entries = len(re.findall(
            r'\{\s*"BP_ChobiCommand_[A-Za-z0-9_]+"\s*,\s*"command"\s*,\s*'
            r'"unknown"\s*,\s*false', table["text"]))
    return {
        "ok": not errors,
        "errors": errors,
        "module_files": module_files,
        "bp_call_offset": bp_call_offset,
        "table_call_offset": table_call_offset,
        "stale_generic_bp_table_entries": stale_generic_bp_entries,
    }


def audit_run_script_literals(records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    all_literals = set()
    for rec in records:
        all_literals.update(rec["literals"])
    missing = [lit for lit in RUN_SCRIPT_DIAGNOSTIC_LITERALS
               if lit not in all_literals]
    legacy_count = sum(1 for rec in records for lit in rec["literals"]
                       if lit.startswith(LEGACY_RUN_SCRIPT_DIAGNOSTIC))
    return {
        "ok": not missing,
        "missing": missing,
        "present": [lit for lit in RUN_SCRIPT_DIAGNOSTIC_LITERALS
                    if lit in all_literals],
        "legacy_literal_count": legacy_count,
    }


def parse_test_summary(output: str) -> Optional[Dict[str, int]]:
    matches = re.findall(
        r"\[=+\]\s+(\d+)\s+test\(s\) run,\s+(\d+)\s+failed", output)
    if not matches:
        return None
    run_count, failed = matches[-1]
    return {"tests": int(run_count), "failed": int(failed)}


def format_counter_top(counter: Dict[str, int], limit: int = 8) -> Dict[str, int]:
    return dict(Counter(counter).most_common(limit))


def validate_trace_jsonl(
    data: bytes,
    expected_scripts: int = EXPECTED_SCRIPTS,
    expect_isolated: Optional[bool] = None,
    expect_strict: Optional[bool] = None,
    require_zero_unknown: bool = True,
    require_all_finished: bool = True,
    expected_bundle_sha256: Optional[str] = None,
) -> Dict[str, Any]:
    """Validate one p70/p17 JSONL trace stream and its summary invariants."""
    errors: List[str] = []
    policy_errors: List[str] = []
    metrics: Dict[str, Any] = {}
    if not data:
        return {"errors": ["empty trace"], "policy_errors": [],
                "metrics": metrics}
    raw_lines = data.splitlines(keepends=True)
    if not data.endswith(b"\n"):
        errors.append("trace does not end with LF")
    records: List[Dict[str, Any]] = []
    for line_no, raw in enumerate(raw_lines, 1):
        try:
            obj = json.loads(raw.decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            errors.append(f"line {line_no}: invalid JSON ({exc})")
            continue
        if not isinstance(obj, dict):
            errors.append(f"line {line_no}: record is not a JSON object")
            continue
        records.append(obj)
    if not records:
        errors.append("no JSON records")
        return {"errors": errors, "policy_errors": policy_errors,
                "metrics": metrics}
    suite = records[-1]
    if suite.get("type") != "suite_summary":
        errors.append("last record is not suite_summary")
        return {"errors": errors, "policy_errors": policy_errors,
                "metrics": metrics}
    body = records[:-1]
    body_lines = raw_lines[:-1]
    if len(body_lines) != len(body):
        errors.append("line parse count mismatch; cannot verify checksums")
        return {"errors": errors, "policy_errors": policy_errors,
                "metrics": metrics}

    # Records SHA-256 over every pre-suite line (as emitted, with LF).
    actual_records_sha = sha256_bytes(b"".join(body_lines))
    metrics["records_sha256"] = actual_records_sha
    if suite.get("records_sha256") != actual_records_sha:
        errors.append(
            "records_sha256 mismatch: suite="
            f"{suite.get('records_sha256')} recomputed={actual_records_sha}")

    # Suite FNV over all event + diagnostic lines.
    ev_diag_lines: List[bytes] = []
    for raw, obj in zip(body_lines, body):
        if obj.get("type") in ("event", "diagnostic"):
            ev_diag_lines.append(raw)
    actual_suite_fnv = fnv1a64_lines(ev_diag_lines)
    metrics["suite_trace_hash"] = actual_suite_fnv
    if suite.get("suite_trace_hash") != actual_suite_fnv:
        errors.append(
            "suite_trace_hash mismatch: suite="
            f"{suite.get('suite_trace_hash')} recomputed={actual_suite_fnv}")

    script_events: Dict[str, List[Dict[str, Any]]] = {}
    script_diags: Dict[str, List[Dict[str, Any]]] = {}
    script_lines: Dict[str, List[bytes]] = {}
    script_summaries: Dict[str, Dict[str, Any]] = {}
    event_kinds: Counter = Counter()
    route_categories: Counter = Counter()
    unknown_classes: Counter = Counter()
    missing_targets: List[str] = []
    forbidden_diags: List[Dict[str, str]] = []
    diag_prefixes: Counter = Counter()
    bp_event_counts: Counter = Counter()
    bp_kinds: Counter = Counter()
    bp_bad_payloads: List[Dict[str, Any]] = []
    event_count = 0
    diag_count = 0
    lifecycle_kinds = {"script_started", "script_finished", "choice_selected",
                       "external_event", "external_resume"}
    event_keys = {"type", "script", "sequence", "kind", "command_class",
                  "command_name", "export_index", "category", "payload"}
    diag_keys = {"type", "script", "index", "message"}
    plan_warnings = 0
    for idx, obj in enumerate(body):
        rtype = obj.get("type")
        script = obj.get("script")
        if not isinstance(script, str) or not script:
            errors.append(f"body record {idx}: missing script string")
            continue
        if rtype == "event":
            event_count += 1
            if not event_keys.issubset(obj.keys()):
                errors.append(
                    f"body record {idx}: event missing keys "
                    f"{sorted(event_keys - set(obj.keys()))}")
                continue
            kind = obj.get("kind")
            if not isinstance(kind, str) or not kind:
                errors.append(f"body record {idx}: event kind invalid")
                continue
            seq = obj.get("sequence")
            if not isinstance(seq, int) or isinstance(seq, bool) or seq < 1:
                errors.append(f"body record {idx}: sequence invalid")
            export_index = obj.get("export_index")
            class_name = obj.get("command_class")
            if kind in lifecycle_kinds:
                if export_index != -1 or class_name != "":
                    errors.append(
                        f"body record {idx}: lifecycle event has command fields")
            else:
                if (not isinstance(export_index, int) or
                        export_index < 0 or not isinstance(class_name, str) or
                        not class_name):
                    errors.append(
                        f"body record {idx}: command event missing class/index")
            category = obj.get("category")
            if not isinstance(category, str) or not category:
                errors.append(f"body record {idx}: category invalid")
                category = "?"
            payload = obj.get("payload")
            if not isinstance(payload, dict):
                errors.append(f"body record {idx}: payload is not an object")
                payload = {}
            event_kinds[kind] += 1
            route_categories[category] += 1
            script_events.setdefault(script, []).append(obj)
            script_lines.setdefault(script, []).append(body_lines[idx])
            if isinstance(class_name, str) and class_name.startswith("BP_"):
                bp_event_counts[class_name] += 1
                bp_kinds[kind] += 1
                bad = ("unknown_reason" in payload or
                       payload.get("schema_mapped") is False or not payload)
                if bad:
                    bp_bad_payloads.append({
                        "script": script,
                        "export_index": export_index,
                        "command_class": class_name,
                        "kind": kind,
                        "category": category,
                    })
        elif rtype == "diagnostic":
            diag_count += 1
            if not diag_keys.issubset(obj.keys()):
                errors.append(
                    f"body record {idx}: diagnostic missing keys "
                    f"{sorted(diag_keys - set(obj.keys()))}")
                continue
            message = obj.get("message")
            if not isinstance(message, str):
                errors.append(f"body record {idx}: diagnostic message invalid")
                continue
            if not isinstance(obj.get("index"), int):
                errors.append(f"body record {idx}: diagnostic index invalid")
            script_diags.setdefault(script, []).append(obj)
            script_lines.setdefault(script, []).append(body_lines[idx])
            head = message.split(":", 1)[0][:96]
            diag_prefixes[head] += 1
            lower = message.lower()
            for pattern in FORBIDDEN_DIAGNOSTIC_PATTERNS:
                if pattern in lower:
                    forbidden_diags.append(
                        {"script": script, "message": message[:240]})
                    break
        elif rtype == "script_summary":
            if script in script_summaries:
                errors.append(f"duplicate script_summary for {script}")
            script_summaries[script] = obj
            for key in ("event_kinds", "route_categories"):
                if not isinstance(obj.get(key), dict):
                    errors.append(
                        f"script_summary {script}: {key} is not an object")
            unknown = obj.get("unknown_classes")
            if not isinstance(unknown, dict):
                errors.append(f"script_summary {script}: unknown_classes bad")
            else:
                for cls_name, count in unknown.items():
                    unknown_classes[cls_name] += int(count)
            targets = obj.get("missing_targets")
            if not isinstance(targets, list):
                errors.append(f"script_summary {script}: missing_targets bad")
            else:
                missing_targets.extend(str(t) for t in targets)
        else:
            errors.append(f"body record {idx}: unknown type {rtype!r}")

    # Per-script summary invariants.
    for script, summary in script_summaries.items():
        events_for_script = script_events.get(script, [])
        diags_for_script = script_diags.get(script, [])
        if summary.get("events") != len(events_for_script):
            errors.append(
                f"{script}: summary events={summary.get('events')} "
                f"actual={len(events_for_script)}")
        if summary.get("diagnostics") != len(diags_for_script):
            errors.append(
                f"{script}: summary diagnostics={summary.get('diagnostics')} "
                f"actual={len(diags_for_script)}")
        expected_hash = fnv1a64_lines(script_lines.get(script, []))
        if summary.get("trace_hash") != expected_hash:
            errors.append(
                f"{script}: trace_hash={summary.get('trace_hash')} "
                f"actual={expected_hash}")
        rec_kinds = Counter(ev.get("kind") for ev in events_for_script)
        if summary.get("event_kinds") != dict(rec_kinds):
            errors.append(f"{script}: event_kinds mismatch")
        rec_cats = Counter(ev.get("category") for ev in events_for_script)
        if summary.get("route_categories") != dict(rec_cats):
            errors.append(f"{script}: route_categories mismatch")
        if rec_kinds.get("script_started", 0) < 1 or \
                rec_kinds.get("script_finished", 0) < 1:
            policy_errors.append(
                f"{script}: missing script_started/script_finished lifecycle")
        if require_all_finished:
            if (summary.get("finished") is not True or
                    summary.get("faulted") is not False or
                    summary.get("status") != "Finished" or
                    summary.get("first_error") != ""):
                policy_errors.append(
                    f"{script}: not clean Finished "
                    f"(status={summary.get('status')} "
                    f"finished={summary.get('finished')} "
                    f"faulted={summary.get('faulted')} "
                    f"first_error={str(summary.get('first_error'))[:120]!r})")
        if require_zero_unknown and (
                summary.get("unknown_commands") != 0 or
                summary.get("unknown_classes")):
            policy_errors.append(
                f"{script}: unknown commands "
                f"({summary.get('unknown_commands')}) "
                f"{summary.get('unknown_classes')}")

    # Suite-level totals vs recomputed values.
    if len(script_summaries) != expected_scripts:
        errors.append(
            f"suite script_summary count={len(script_summaries)} "
            f"expected={expected_scripts}")
    if suite.get("schema") != TRACE_SCHEMA:
        errors.append(
            f"suite schema={suite.get('schema')!r} expected={TRACE_SCHEMA!r}")
    sum_finished = sum(1 for s in script_summaries.values()
                       if s.get("finished") is True)
    sum_faulted = sum(1 for s in script_summaries.values()
                      if s.get("faulted") is True)
    sum_commands = sum(int(s.get("commands_executed", 0) or 0)
                       for s in script_summaries.values())
    sum_unknown = sum(int(s.get("unknown_commands", 0) or 0)
                      for s in script_summaries.values())
    sum_cond_handled = sum(int(s.get("conditions_handled", 0) or 0)
                           for s in script_summaries.values())
    sum_cond_unhandled = sum(int(s.get("conditions_unhandled", 0) or 0)
                             for s in script_summaries.values())
    total_known_events = event_count - sum(bp_event_counts.values())
    suite_expectations = {
        "scripts": len(script_summaries),
        "finished": sum_finished,
        "faulted": sum_faulted,
        "events": event_count,
        "diagnostics": diag_count,
        "commands_executed": sum_commands,
        "unknown_commands": sum_unknown,
        "conditions_handled": sum_cond_handled,
        "conditions_unhandled": sum_cond_unhandled,
        "event_kinds": dict(event_kinds),
        "route_categories": dict(route_categories),
        "unknown_classes": dict(unknown_classes),
        "missing_targets": missing_targets,
    }
    for key, expected in suite_expectations.items():
        actual = suite.get(key)
        if key == "missing_targets":
            if sorted(str(x) for x in actual or []) != sorted(expected):
                errors.append(f"suite {key}={actual!r} expected={expected!r}")
        elif key in ("event_kinds", "route_categories", "unknown_classes"):
            if actual != expected:
                errors.append(f"suite {key} mismatch")
        elif actual != expected:
            errors.append(f"suite {key}={actual!r} expected={expected!r}")
    expected_ok = (len(script_summaries) > 0 and
                   sum_finished == len(script_summaries) and
                   sum_faulted == 0)
    if suite.get("ok") is not expected_ok:
        errors.append(f"suite ok={suite.get('ok')!r} expected={expected_ok}")

    # Configuration flags and policy.
    flags = {
        "isolated": suite.get("isolated"),
        "strict_unknown_commands": suite.get("strict_unknown_commands"),
        "stop_on_missing_script": suite.get("stop_on_missing_script"),
    }
    if expect_isolated is not None and flags["isolated"] is not expect_isolated:
        policy_errors.append(
            f"suite isolated={flags['isolated']!r} expected={expect_isolated}")
    if expect_strict is not None and \
            flags["strict_unknown_commands"] is not expect_strict:
        policy_errors.append(
            "suite strict_unknown_commands="
            f"{flags['strict_unknown_commands']!r} expected={expect_strict}")
    if expected_bundle_sha256 is not None and \
            suite.get("bundle_sha256") != expected_bundle_sha256:
        policy_errors.append(
            "suite bundle_sha256 does not match target repo story_bundle.json: "
            f"{suite.get('bundle_sha256')} != {expected_bundle_sha256}")
    if require_all_finished:
        if not expected_ok or suite.get("error") not in ("", None):
            policy_errors.append(
                f"suite not ok (ok={suite.get('ok')} error="
                f"{suite.get('error')!r})")
    if require_zero_unknown and (suite.get("unknown_commands") != 0 or
                                 suite.get("unknown_classes")):
        policy_errors.append(
            f"suite unknown_commands={suite.get('unknown_commands')} "
            f"unknown_classes={suite.get('unknown_classes')}")
    for target in missing_targets:
        if "CS_EVENT_060_00" not in target:
            policy_errors.append(f"unexpected missing target: {target}")
    if forbidden_diags:
        policy_errors.append(
            f"forbidden diagnostics present ({len(forbidden_diags)}), first: "
            f"{forbidden_diags[0]['message']!r}")
    if bp_bad_payloads:
        policy_errors.append(
            f"BP command events with generic/empty payload "
            f"({len(bp_bad_payloads)}), first={bp_bad_payloads[0]}")

    metrics.update({
        "bytes": len(data),
        "lines": len(raw_lines),
        "records": len(body),
        "events": event_count,
        "diagnostics": diag_count,
        "scripts": len(script_summaries),
        "finished": sum_finished,
        "faulted": sum_faulted,
        "commands_executed": sum_commands,
        "unknown_commands": sum_unknown,
        "conditions_handled": sum_cond_handled,
        "conditions_unhandled": sum_cond_unhandled,
        "missing_targets": missing_targets,
        "unknown_classes": dict(unknown_classes),
        "event_kinds": len(event_kinds),
        "route_categories": dict(route_categories),
        "isolated": flags["isolated"],
        "strict_unknown_commands": flags["strict_unknown_commands"],
        "diagnostic_prefixes": format_counter_top(diag_prefixes),
        "forbidden_diagnostics": forbidden_diags[:5],
        "bp_event_counts": dict(bp_event_counts),
        "bp_kinds": dict(bp_kinds),
        "bp_bad_payload_count": len(bp_bad_payloads),
        "bp_bad_payload_examples": bp_bad_payloads[:3],
        "script_statuses": dict(Counter(
            str(s.get("status")) for s in script_summaries.values())),
        "faulted_scripts": sorted(
            s for s, summary in script_summaries.items()
            if summary.get("faulted") is True)[:10],
        "first_fault_errors": [
            {"script": s, "first_error": str(summary.get("first_error"))[:200]}
            for s, summary in script_summaries.items()
            if summary.get("faulted") is True][:3],
    })
    return {"errors": errors, "policy_errors": policy_errors,
            "metrics": metrics}

class Gate:
    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.repo = Path(args.repo).resolve()
        self.timeout = float(args.timeout)
        self.results: List[CheckResult] = []
        self.sources: List[Dict[str, Any]] = []
        self.p09: Optional[Dict[str, Any]] = None
        self.vectors: Optional[Dict[str, Any]] = None
        self.harness: Optional[Path] = None
        self.build_dir: Optional[Path] = None
        self.harness_sha256 = ""
        self.work_dir: Optional[Path] = None
        self.bundle_sha256: Optional[str] = None
        self.traces: Dict[str, Dict[str, Any]] = {}

    def add(self, result: CheckResult) -> None:
        self.results.append(result)

    def run_cmd(self, cmd: Sequence[str], cwd: Optional[Path] = None,
                timeout: Optional[float] = None) -> Dict[str, Any]:
        started = time.time()
        try:
            proc = subprocess.run(
                [str(x) for x in cmd], cwd=str(cwd or self.repo),
                capture_output=True, text=True, timeout=timeout or self.timeout)
            return {
                "cmd": [str(x) for x in cmd],
                "returncode": proc.returncode,
                "stdout": proc.stdout or "",
                "stderr": proc.stderr or "",
                "duration_s": round(time.time() - started, 3),
                "timeout": False,
            }
        except subprocess.TimeoutExpired as exc:
            return {
                "cmd": [str(x) for x in cmd],
                "returncode": None,
                "stdout": (exc.stdout or "") if isinstance(exc.stdout, str) else "",
                "stderr": (exc.stderr or "") if isinstance(exc.stderr, str) else "",
                "duration_s": round(time.time() - started, 3),
                "timeout": True,
            }
        except OSError as exc:
            return {
                "cmd": [str(x) for x in cmd],
                "returncode": None,
                "stdout": "",
                "stderr": str(exc),
                "duration_s": round(time.time() - started, 3),
                "timeout": False,
                "os_error": True,
            }

    @staticmethod
    def tail(text: str, lines: int = 6, limit: int = 1600) -> str:
        rows = [row for row in text.strip().splitlines() if row.strip()]
        return "\n".join(rows[-lines:])[-limit:]

    # ------------------------------------------------------------------
    # p09 artifacts
    # ------------------------------------------------------------------
    def check_p09_contract_shape(self) -> None:
        errors: List[str] = []
        evidence: Dict[str, Any] = {}
        hashes: Dict[str, str] = {}
        for rel, expected in P09_SHA256.items():
            path = self.repo / rel
            if not path.is_file():
                errors.append(f"missing {rel}")
                continue
            actual = sha256_file(path)
            hashes[rel] = actual
            if actual != expected:
                errors.append(f"sha256 mismatch {rel}: {actual} != {expected}")
        evidence["sha256"] = hashes
        p09_path = self.repo / "analysis/gameplay/eventscript_vm_recovered.json"
        vec_path = self.repo / "tests/vectors/eventscript_vm_vectors.json"
        if p09_path.is_file():
            try:
                self.p09 = load_json(p09_path)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"cannot load p09 contract: {exc}")
        if vec_path.is_file():
            try:
                self.vectors = load_json(vec_path)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"cannot load p09 vectors: {exc}")
        if self.p09 is not None:
            p09 = self.p09
            commands = p09.get("commands")
            conditions = p09.get("conditions")
            if p09.get("schema") != P09_RECOVERED_SCHEMA:
                errors.append(f"p09 schema={p09.get('schema')!r}")
            if not isinstance(commands, dict) or len(commands) != 173:
                errors.append(
                    f"p09 commands={len(commands) if isinstance(commands, dict) else 'bad'}"
                    " expected=173")
            if not isinstance(conditions, dict) or len(conditions) != 53:
                errors.append(
                    f"p09 conditions={len(conditions) if isinstance(conditions, dict) else 'bad'}"
                    " expected=53")
            if isinstance(commands, dict) and isinstance(conditions, dict):
                family = Counter(v.get("family") for v in commands.values())
                cond_family = Counter(v.get("family") for v in conditions.values())
                if dict(family) != CBS_COMMAND_COUNTS:
                    errors.append(f"p09 command families={dict(family)}")
                if dict(cond_family) != CBS_CONDITION_COUNTS:
                    errors.append(f"p09 condition families={dict(cond_family)}")
                summary = p09.get("summary", {})
                expected_summary = {
                    "command_classes_total": 173,
                    "command_classes_native": 169,
                    "command_classes_bp_resolved": 4,
                    "condition_classes_total": 53,
                    "condition_classes_used_in_scripts": 41,
                    "condition_classes_unused": 12,
                }
                for key, expected in expected_summary.items():
                    if summary.get(key) != expected:
                        errors.append(
                            f"p09 summary.{key}={summary.get(key)!r} "
                            f"expected={expected}")
                bp_resolution = p09.get("bp_resolution", {})
                resolved = bp_resolution.get("resolved", {})
                used = bp_resolution.get("used_classes", {})
                missing_resolved = [n for n in BP_CLASSES if n not in resolved]
                if missing_resolved:
                    errors.append(
                        "p09 bp_resolution.resolved missing: " +
                        ", ".join(missing_resolved))
                if sorted(used) != sorted(BP_CLASSES):
                    errors.append(f"p09 bp_resolution.used_classes={sorted(used)}")
                for name in BP_CLASSES:
                    if name not in commands:
                        errors.append(f"BP class missing from p09: {name}")
                        continue
                    info = resolved.get(name, {})
                    if not info.get("steps"):
                        errors.append(f"p09 BP {name} has no steps")
                    decoded = commands[name].get("decoded_exports")
                    if decoded != used.get(name):
                        errors.append(
                            f"p09 BP {name} decoded_exports={decoded} "
                            f"used_classes={used.get(name)}")
                validation = p09.get("validation_126_scripts", {})
                counts = validation.get("counts", {})
                if counts.get("assets") not in (126, None) and \
                        counts.get("scripts") not in (126, None):
                    errors.append(f"p09 validation counts={counts}")
                evidence["p09"] = {
                    "commands": len(commands),
                    "conditions": len(conditions),
                    "command_families": dict(family),
                    "condition_families": dict(cond_family),
                    "bp_used_classes": sorted(used),
                    "bp_resolved_classes": sorted(resolved),
                    "unknowns_recorded": len(
                        p09.get("unknowns_and_blockers", [])),
                }
        if self.vectors is not None:
            vectors = self.vectors
            if vectors.get("schema") != P09_VECTORS_SCHEMA:
                errors.append(f"vectors schema={vectors.get('schema')!r}")
            counts = vectors.get("counts", {})
            actual_counts = {
                "vm_core_vectors": len(vectors.get("vm_core_vectors", [])),
                "command_vectors": len(
                    vectors.get("opcode_vectors", {}).get("commands", [])),
                "condition_vectors": len(
                    vectors.get("opcode_vectors", {}).get("conditions", [])),
                "serialization_vectors": len(
                    vectors.get("serialization_vectors", [])),
                "behavioral_vectors": len(
                    vectors.get("behavioral_vectors", [])),
                "script_vectors": len(vectors.get("script_vectors", [])),
            }
            actual_counts["opcode_vectors_total"] = (
                actual_counts["command_vectors"] +
                actual_counts["condition_vectors"])
            actual_counts["total_vectors"] = sum(
                actual_counts[k] for k in (
                    "vm_core_vectors", "command_vectors", "condition_vectors",
                    "serialization_vectors", "behavioral_vectors",
                    "script_vectors"))
            for key, expected in EXPECTED_VECTOR_COUNTS.items():
                if counts.get(key) != expected or actual_counts[key] != expected:
                    errors.append(
                        f"vectors {key}: counts={counts.get(key)!r} "
                        f"actual={actual_counts[key]} expected={expected}")
            if self.p09 is not None:
                opcode = vectors.get("opcode_vectors", {})
                command_ids = {
                    row.get("opcode") for row in opcode.get("commands", [])
                    if isinstance(row, dict)}
                condition_ids = {
                    row.get("opcode") for row in opcode.get("conditions", [])
                    if isinstance(row, dict)}
                if command_ids != set(self.p09.get("commands", {})):
                    errors.append("vector command opcodes != p09 commands")
                if condition_ids != set(self.p09.get("conditions", {})):
                    errors.append("vector condition opcodes != p09 conditions")
            script_vectors = vectors.get("script_vectors", [])
            status_counts = Counter(str(row.get("status"))
                                    for row in script_vectors)
            bad_status = [row.get("asset_path") for row in script_vectors
                          if not str(row.get("status", "")).startswith("valid")]
            if bad_status:
                errors.append(f"invalid script vectors: {bad_status[:5]}")
            expected_statuses = {
                "valid": 115,
                "valid_with_resolved_bp_command": 10,
                "valid_with_dangling_run_script_target": 1,
            }
            if dict(status_counts) != expected_statuses:
                errors.append(
                    f"script vector statuses={dict(status_counts)} "
                    f"expected={expected_statuses}")
            bp_exports = sum(int(row.get("unknown_bp_command_exports", 0) or 0)
                             for row in script_vectors)
            unresolved = sum(int(row.get("unresolved_run_script_exports", 0) or 0)
                             for row in script_vectors)
            if bp_exports != 17:
                errors.append(
                    f"script vectors unknown_bp_command_exports={bp_exports} "
                    "expected=17")
            if unresolved != 1:
                errors.append(
                    f"script vectors unresolved_run_script_exports="
                    f"{unresolved} expected=1")
            decoded = self.repo / "analysis/gameplay/event_scripts_decoded.json"
            declared_decoded = (vectors.get("decoded_source") or {}).get("sha256")
            actual_decoded = sha256_file(decoded) if decoded.is_file() else None
            if declared_decoded and actual_decoded and \
                    declared_decoded != actual_decoded:
                errors.append(
                    "decoded_source sha256 does not match "
                    "analysis/gameplay/event_scripts_decoded.json")
            evidence["vectors"] = {
                "counts": actual_counts,
                "script_vectors": len(script_vectors),
                "script_statuses": dict(status_counts),
                "unknown_bp_command_exports": bp_exports,
                "unresolved_run_script_exports": unresolved,
                "decoded_source_sha256_match":
                    bool(declared_decoded and
                         declared_decoded == actual_decoded),
            }
        status = "PASS" if not errors else "FAIL"
        summary = (
            "p09 contract/vector artifacts intact (173 commands, 53 conditions, "
            "481 vectors, 4 BP classes)" if not errors else
            f"{len(errors)} p09 artifact error(s): {errors[0]}")
        self.add(CheckResult("p09.contract_shape", status, summary, {
            "errors": errors[:20], **evidence}))

    def check_p09_verifier(self) -> None:
        script = self.repo / "tools/gameplay/verify_eventscript_vm_recovered.py"
        if not script.is_file():
            self.add(CheckResult("p09.verifier_script", "FAIL",
                                 f"missing {script.relative_to(self.repo)}"))
            return
        run = self.run_cmd([sys.executable, script], timeout=120)
        output = (run["stdout"] or "") + "\n" + (run["stderr"] or "")
        match = re.search(r"VERIFY PASS:\s*(\d+)/(\d+)\s+checks passed", output)
        ok = (run["returncode"] == 0 and match is not None and
              match.group(1) == match.group(2))
        checks = f"{match.group(1)}/{match.group(2)}" if match else "missing"
        self.add(CheckResult(
            "p09.verifier_script", "PASS" if ok else "FAIL",
            f"verify_eventscript_vm_recovered.py exit={run['returncode']} "
            f"checks={checks}",
            {"exit": run["returncode"], "checks": checks,
             "tail": self.tail(output), "duration_s": run["duration_s"]}))

    def check_p09_unit_tests(self) -> None:
        test = self.repo / "tests/gameplay/test_eventscript_vm_recovered.py"
        if not test.is_file():
            self.add(CheckResult("p09.unit_tests", "FAIL",
                                 f"missing {test.relative_to(self.repo)}"))
            return
        run = self.run_cmd([sys.executable, test], timeout=120)
        output = (run["stdout"] or "") + "\n" + (run["stderr"] or "")
        ran = re.search(r"Ran\s+(\d+)\s+tests?", output)
        has_ok = bool(re.search(r"(?m)^OK\s*$", output))
        ok = run["returncode"] == 0 and ran is not None and has_ok
        self.add(CheckResult(
            "p09.unit_tests", "PASS" if ok else "FAIL",
            f"test_eventscript_vm_recovered.py exit={run['returncode']} "
            f"tests={ran.group(1) if ran else '?'} ok={has_ok}",
            {"exit": run["returncode"],
             "tests": int(ran.group(1)) if ran else None,
             "tail": self.tail(output), "duration_s": run["duration_s"]}))

    def check_contract_tables(self) -> None:
        rels = [
            "analysis/gameplay/eventscript_handler_contract.json",
            "tools/gameplay/gen_eventscript_handler_contract.py",
            "tests/gameplay/test_eventscript_handler_contract.py",
        ]
        missing = [rel for rel in rels if not (self.repo / rel).is_file()]
        if missing:
            self.add(CheckResult(
                "helper.contract_tables", "SKIP",
                "agent-48 handler contract slice not present: " +
                ", ".join(missing),
                {"missing": missing}, optional=True))
            return
        errors: List[str] = []
        evidence: Dict[str, Any] = {}
        contract_path = self.repo / rels[0]
        try:
            contract = load_json(contract_path)
        except Exception as exc:  # noqa: BLE001
            self.add(CheckResult("helper.contract_tables", "FAIL",
                                 f"cannot load contract JSON: {exc}",
                                 optional=True))
            return
        evidence["sha256"] = sha256_file(contract_path)
        if contract.get("schema") != CONTRACT_SCHEMA:
            errors.append(f"contract schema={contract.get('schema')!r}")
        commands = contract.get("commands", {})
        conditions = contract.get("conditions", {})
        if len(commands) != 173:
            errors.append(f"contract commands={len(commands)} expected=173")
        if len(conditions) != 53:
            errors.append(f"contract conditions={len(conditions)} expected=53")
        if self.p09 is not None:
            p09_commands = self.p09.get("commands", {})
            p09_conditions = self.p09.get("conditions", {})
            if set(commands) != set(p09_commands):
                errors.append("contract command keys != p09 commands")
            if set(conditions) != set(p09_conditions):
                errors.append("contract condition keys != p09 conditions")
            for name, info in p09_commands.items():
                if name not in commands:
                    continue
                expected_handler = info.get("handler") or {}
                actual_handler = (commands[name] or {}).get("handler") or {}
                expected_va = expected_handler.get("execute_va")
                if expected_va:
                    if actual_handler.get("execute_va") != expected_va:
                        errors.append(
                            f"contract {name} execute_va mismatch: "
                            f"{actual_handler.get('execute_va')} != {expected_va}")
                else:
                    if not (commands[name] or {}).get("bp_resolution"):
                        errors.append(f"contract BP {name} lacks bp_resolution")
            for name, info in p09_conditions.items():
                if name not in conditions:
                    continue
                expected_va = (info.get("handler") or {}).get("evaluate_va")
                actual_va = (((conditions[name] or {}).get("handler") or {})
                             .get("evaluate_va"))
                if expected_va and actual_va != expected_va:
                    errors.append(
                        f"contract condition {name} evaluate_va mismatch: "
                        f"{actual_va} != {expected_va}")
        bp_block = contract.get("bp_command_resolution") or {}
        resolved = bp_block.get("resolved", {})
        bp_used = bp_block.get("used_classes", {})
        missing_bp_resolved = [n for n in BP_CLASSES if n not in resolved]
        if missing_bp_resolved:
            errors.append(
                "contract bp resolved missing: " +
                ", ".join(missing_bp_resolved))
        if sorted(bp_used) != sorted(BP_CLASSES):
            errors.append(
                f"contract bp used_classes={sorted(bp_used)} expected 4 BP "
                "classes")
        for name in BP_CLASSES:
            info = resolved.get(name) or {}
            if not info.get("steps"):
                errors.append(f"contract BP {name} has no steps")
        missing_contract = contract.get("missing_target_contract") or {}
        target = missing_contract.get("search_target_export") or {}
        if target.get("target_asset_path") != MISSING_RUN_SCRIPT_TARGET:
            errors.append(
                "contract missing_target_contract target="
                f"{target.get('target_asset_path')!r}")
        if target.get("export_index") != 44 or \
                target.get("script") != "Search/CS_Serach_ConfirmFinishSearch":
            errors.append(
                "contract missing target script/export mismatch: "
                f"{target.get('script')!r}#{target.get('export_index')}")
        if missing_contract.get("run_script_export_count") != 153 or \
                missing_contract.get("resolved_count") != 152:
            errors.append(
                "contract missing target counts mismatch: "
                f"{missing_contract.get('run_script_export_count')}/"
                f"{missing_contract.get('resolved_count')}")
        cross = contract.get("decoded_cross_check") or {}
        if cross.get("all_class_export_counts_match_p09") is not True:
            errors.append("contract decoded_cross_check not true")
        evidence["contract"] = {
            "commands": len(commands),
            "conditions": len(conditions),
            "bp_resolved": sorted(resolved),
            "missing_target": target.get("target_asset_path"),
        }
        run = self.run_cmd(
            [sys.executable, self.repo / rels[2]], timeout=120)
        output = (run["stdout"] or "") + "\n" + (run["stderr"] or "")
        ran = re.search(r"Ran\s+(\d+)\s+tests?", output)
        has_ok = bool(re.search(r"(?m)^OK\s*$", output))
        if run["returncode"] != 0 or ran is None or not has_ok:
            errors.append(
                f"contract unit tests failed: exit={run['returncode']} "
                f"tests={ran.group(1) if ran else '?'} ok={has_ok}")
        evidence["tests"] = {
            "exit": run["returncode"],
            "tests": int(ran.group(1)) if ran else None,
            "ok": has_ok,
            "tail": self.tail(output),
        }
        status = "PASS" if not errors else "FAIL"
        summary = (
            f"agent-48 contract tables 173/53 + "
            f"{evidence['tests']['tests']} tests pass" if not errors else
            f"contract errors: {errors[0]}")
        self.add(CheckResult("helper.contract_tables", status, summary,
                             {"errors": errors[:20], **evidence},
                             optional=True))

    # ------------------------------------------------------------------
    # Static source audits
    # ------------------------------------------------------------------
    def run_source_checks(self) -> None:
        self.sources = load_story_sources(self.repo)
        all_literals: List[str] = []
        for rec in self.sources:
            all_literals.extend(rec["literals"])
        if self.p09 is None:
            self.add(CheckResult("source.command_classes", "FAIL",
                                 "p09 contract unavailable"))
            self.add(CheckResult("source.condition_classes", "FAIL",
                                 "p09 contract unavailable"))
        else:
            coverage = audit_class_coverage(
                all_literals, self.p09.get("commands", {}),
                self.p09.get("conditions", {}))
            cmd_missing = coverage["missing_commands"]
            self.add(CheckResult(
                "source.command_classes",
                "PASS" if not cmd_missing else "FAIL",
                f"{coverage['commands_present']}/{coverage['commands_total']} "
                "p09 command classes referenced in src/story source" +
                ("" if not cmd_missing else
                 f"; missing={len(cmd_missing)}: {cmd_missing[:5]}"),
                {"source_files": len(self.sources),
                 "literals": coverage["literal_count"],
                 "present": coverage["commands_present"],
                 "total": coverage["commands_total"],
                 "missing": cmd_missing[:50]}))
            cond_missing = coverage["missing_conditions"]
            self.add(CheckResult(
                "source.condition_classes",
                "PASS" if not cond_missing else "FAIL",
                f"{coverage['conditions_present']}/"
                f"{coverage['conditions_total']} p09 condition classes "
                f"referenced (full={coverage['conditions_full_matches']}, "
                f"short={coverage['conditions_short_matches']})" +
                ("" if not cond_missing else
                 f"; missing={len(cond_missing)}: {cond_missing[:5]}"),
                {"present": coverage["conditions_present"],
                 "total": coverage["conditions_total"],
                 "full_matches": coverage["conditions_full_matches"],
                 "short_matches": coverage["conditions_short_matches"],
                 "short_match_names": coverage["condition_short_matches"],
                 "missing": cond_missing[:50]}))

        wait = audit_wait_sources(self.sources)
        self.add(CheckResult(
            "source.wait_seconds",
            "PASS" if wait["ok"] else "FAIL",
            "CBS_Command_Wait path reads Seconds only (no MaxWaitSeconds)" if
            wait["ok"] else "Wait seconds audit: " + "; ".join(wait["errors"]),
            wait))

        bp = audit_bp_sources(self.sources)
        self.add(CheckResult(
            "source.bp_handlers",
            "PASS" if bp["ok"] else "FAIL",
            "4 BP classes have a program module and VM dispatch precedence" if
            bp["ok"] else "BP dispatch audit: " + "; ".join(bp["errors"]),
            bp))
        stale = bp["stale_generic_bp_table_entries"]
        self.add(CheckResult(
            "source.bp_table_cleanup",
            "WARN" if stale else "PASS",
            (f"{stale} stale generic BP entries remain in command_table.cpp "
             "(dead if BP dispatch precedes table lookup)") if stale else
            "command_table.cpp has no stale generic BP entries",
            {"stale_entries": stale, "module_files": bp["module_files"]}))

        run_script = audit_run_script_literals(self.sources)
        self.add(CheckResult(
            "source.run_script_diagnostics",
            "PASS" if run_script["ok"] else "FAIL",
            "p09 RunScript diagnostic literals present" if
            run_script["ok"] else
            "missing RunScript p09 diagnostic literals: " +
            ", ".join(repr(x) for x in run_script["missing"]),
            run_script))
        legacy = run_script["legacy_literal_count"]
        self.add(CheckResult(
            "source.run_script_legacy_diagnostic",
            "WARN" if legacy else "PASS",
            (f"legacy diagnostic literal {LEGACY_RUN_SCRIPT_DIAGNOSTIC!r} "
             f"still present ({legacy}x)") if legacy else
            "no legacy RunScript target-not-found literal in source",
            {"legacy_literal_count": legacy}))

    # ------------------------------------------------------------------
    # Harness + runtime traces
    # ------------------------------------------------------------------
    def _find_binary(self, stem: str) -> Optional[Path]:
        names = [stem + ".exe", stem] if os.name == "nt" else [stem, stem + ".exe"]
        dirs: List[Path] = []
        if self.build_dir is not None:
            dirs.extend([
                self.build_dir / "bin",
                self.build_dir / "bin" / "Release",
                self.build_dir / "bin" / "Debug",
            ])
        if self.harness is not None:
            dirs.append(self.harness.parent)
        dirs.append(self.repo / "build" / "bin")
        seen = set()
        for directory in dirs:
            key = str(directory).lower()
            if key in seen:
                continue
            seen.add(key)
            for name in names:
                candidate = directory / name
                if candidate.is_file():
                    return candidate
        return None

    def discover_harness(self) -> bool:
        if self.args.harness:
            harness = Path(self.args.harness)
            if not harness.is_file():
                raise GateUsageError(f"--harness not found: {harness}")
            self.harness = harness.resolve()
        else:
            env_harness = os.environ.get("DG_EVENTSCRIPT_HARNESS")
            if env_harness and Path(env_harness).is_file():
                self.harness = Path(env_harness).resolve()
            else:
                candidates: List[Path] = []
                names = (["dg_eventscript_harness.exe", "dg_eventscript_harness"]
                         if os.name == "nt" else
                         ["dg_eventscript_harness", "dg_eventscript_harness.exe"])
                search_roots: List[Path] = []
                if self.args.build_dir:
                    search_roots.append(Path(self.args.build_dir))
                search_roots.append(self.repo / "build")
                search_roots.extend(sorted(
                    p for p in self.repo.glob("build*") if p.is_dir() and
                    p != self.repo / "build"))
                for root in search_roots:
                    for sub in ("bin", "bin/Release", "bin/Debug", "Release", "Debug"):
                        for name in names:
                            candidate = root / sub / name
                            if candidate.is_file():
                                candidates.append(candidate)
                if candidates:
                    self.harness = candidates[0].resolve()
        if self.harness is None:
            self.add(CheckResult(
                "harness.discovery", "FAIL",
                "dg_eventscript_harness binary not found; build targets "
                "dg_eventscript_harness dg_event_runtime_tests dg_story_tests "
                "or pass --harness/--build-dir"))
            return False
        self.harness_sha256 = sha256_file(self.harness)
        if self.args.build_dir:
            self.build_dir = Path(self.args.build_dir).resolve()
        else:
            parent = self.harness.parent
            if parent.name.lower() in ("release", "debug") and \
                    parent.parent.name.lower() == "bin":
                self.build_dir = parent.parent.parent
            elif parent.name.lower() == "bin":
                self.build_dir = parent.parent
        self.add(CheckResult(
            "harness.discovery", "PASS",
            f"harness {self.harness} sha256={self.harness_sha256[:16]}...",
            {"path": str(self.harness), "sha256": self.harness_sha256,
             "bytes": self.harness.stat().st_size,
             "build_dir": str(self.build_dir) if self.build_dir else None}))
        return True

    def check_harness_freshness(self) -> None:
        artifacts: List[Path] = []
        if self.harness is not None:
            artifacts.append(self.harness)
        for stem in ("dg_event_runtime_tests", "dg_story_tests"):
            binary = self._find_binary(stem)
            if binary is not None:
                artifacts.append(binary)
        sources: List[Path] = []
        for root_rel in ("src/story", "src/event_runtime"):
            root = self.repo / root_rel
            if not root.is_dir():
                continue
            for path in root.rglob("*"):
                if path.is_file() and (path.suffix.lower() in CPP_EXTS or
                                       path.name == "CMakeLists.txt"):
                    sources.append(path)
        bundle = self.repo / "analysis/gameplay/story_bundle.json"
        if bundle.is_file():
            sources.append(bundle)
        if not sources:
            self.add(CheckResult("harness.freshness", "FAIL",
                                 "no source files found to check freshness"))
            return
        newest = max(sources, key=lambda p: p.stat().st_mtime)
        newest_mtime = newest.stat().st_mtime
        stale = []
        artifact_info = []
        for artifact in artifacts:
            mtime = artifact.stat().st_mtime
            artifact_info.append({
                "path": str(artifact),
                "mtime": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                       time.gmtime(mtime)),
            })
            if mtime < newest_mtime:
                stale.append(artifact.name)
        ok = not stale
        self.add(CheckResult(
            "harness.freshness", "PASS" if ok else "FAIL",
            ("harness/test binaries are newer than the newest src/story, "
             "src/event_runtime and bundle input") if ok else
            ("stale build artifacts older than "
             f"{newest.relative_to(self.repo).as_posix()}: " +
             ", ".join(stale) + "; rebuild before trusting traces"),
            {"newest_source": newest.relative_to(self.repo).as_posix(),
             "newest_source_mtime": time.strftime(
                 "%Y-%m-%dT%H:%M:%SZ", time.gmtime(newest_mtime)),
             "artifacts": artifact_info}))

    def _run_harness_once(self, mode: str, suffix: str,
                          flags: Sequence[str]) -> Dict[str, Any]:
        assert self.work_dir is not None
        out_path = self.work_dir / f"{mode}_{suffix}.jsonl"
        run = self.run_cmd(
            [self.harness, "--out", out_path, *flags], timeout=self.timeout)
        data = out_path.read_bytes() if out_path.is_file() else b""
        return {
            "returncode": run["returncode"],
            "timeout": run["timeout"],
            "os_error": bool(run.get("os_error")),
            "duration_s": run["duration_s"],
            "stderr_tail": self.tail(run["stderr"], 1),
            "stdout_tail": self.tail(run["stdout"], 1),
            "out_path": str(out_path),
            "bytes": len(data),
            "sha256": sha256_bytes(data),
            "data": data,
        }

    @staticmethod
    def _trace_evidence(parsed: Dict[str, Any]) -> Dict[str, Any]:
        keep = (
            "bytes", "lines", "records", "events", "diagnostics", "scripts",
            "finished", "faulted", "commands_executed", "unknown_commands",
            "conditions_handled", "conditions_unhandled", "missing_targets",
            "unknown_classes", "event_kinds", "route_categories", "isolated",
            "strict_unknown_commands", "records_sha256", "suite_trace_hash",
            "diagnostic_prefixes", "forbidden_diagnostics",
            "script_statuses", "faulted_scripts", "first_fault_errors",
        )
        metrics = {k: parsed["metrics"].get(k) for k in keep
                   if k in parsed["metrics"]}
        return {
            "errors": parsed["errors"][:12],
            "policy_errors": parsed["policy_errors"][:12],
            "metrics": metrics,
        }

    def run_runtime_checks(self) -> None:
        assert self.work_dir is not None
        modes = [
            ("isolated", [], True, False),
            ("strict", ["--strict-unknown"], True, True),
            ("shared", ["--shared-state"], False, False),
        ]
        for mode, flags, expect_isolated, expect_strict in modes:
            runs = [self._run_harness_once(mode, "a", flags),
                    self._run_harness_once(mode, "b", flags)]
            parsed = validate_trace_jsonl(
                runs[0]["data"], expected_scripts=EXPECTED_SCRIPTS,
                expect_isolated=expect_isolated,
                expect_strict=expect_strict,
                require_zero_unknown=True, require_all_finished=True,
                expected_bundle_sha256=self.bundle_sha256)
            self.traces[mode] = {
                "flags": flags,
                "runs": runs,
                "parsed": parsed,
            }

        iso = self.traces["isolated"]
        iso_runs = iso["runs"]
        iso_parsed = iso["parsed"]
        run_ev = [{
            "returncode": r["returncode"], "timeout": r["timeout"],
            "duration_s": r["duration_s"], "bytes": r["bytes"],
            "sha256": r["sha256"], "stderr_tail": r["stderr_tail"],
        } for r in iso_runs]
        if not iso_parsed["errors"]:
            self.add(CheckResult(
                "runtime.trace_integrity", "PASS",
                "isolated trace schema/checksums/totals verified "
                f"({iso_parsed['metrics'].get('events')} events, "
                f"{iso_parsed['metrics'].get('diagnostics')} diagnostics)",
                {"runs": run_ev,
                 "records_sha256": iso_parsed["metrics"].get("records_sha256"),
                 "suite_trace_hash":
                     iso_parsed["metrics"].get("suite_trace_hash")}))
        else:
            self.add(CheckResult(
                "runtime.trace_integrity", "FAIL",
                "trace integrity errors: " +
                "; ".join(iso_parsed["errors"][:3]),
                {"runs": run_ev, "errors": iso_parsed["errors"][:12]}))

        # Isolated suite: determinism + policy.
        iso_errors: List[str] = []
        for idx, run in enumerate(iso_runs):
            if run["timeout"]:
                iso_errors.append(f"run {idx} timed out")
            elif run["os_error"]:
                iso_errors.append(f"run {idx} failed to launch")
            elif run["returncode"] != 0:
                iso_errors.append(f"run {idx} exit={run['returncode']}")
        if iso_runs[0]["sha256"] != iso_runs[1]["sha256"]:
            iso_errors.append(
                f"non-deterministic trace bytes: {iso_runs[0]['sha256']} != "
                f"{iso_runs[1]['sha256']}")
        iso_errors.extend(iso_parsed["policy_errors"])
        iso_m = iso_parsed["metrics"]
        self.add(CheckResult(
            "runtime.isolated_suite", "PASS" if not iso_errors else "FAIL",
            (f"isolated 126/126 finished, 0 faulted, 0 unknown, deterministic "
             f"sha256={iso_runs[0]['sha256'][:16]}...") if not iso_errors else
            (f"isolated suite failed: scripts={iso_m.get('scripts')} "
             f"finished={iso_m.get('finished')} faulted={iso_m.get('faulted')} "
             f"unknown={iso_m.get('unknown_commands')}; first: {iso_errors[0]}"),
            {"errors": iso_errors[:12], "runs": run_ev,
             **self._trace_evidence(iso_parsed)}))

        # Strict unknown mode.
        strict = self.traces["strict"]
        strict_runs = strict["runs"]
        strict_parsed = strict["parsed"]
        strict_errors: List[str] = []
        for idx, run in enumerate(strict_runs):
            if run["timeout"]:
                strict_errors.append(f"run {idx} timed out")
            elif run["returncode"] != 0:
                strict_errors.append(f"run {idx} exit={run['returncode']}")
        if strict_runs[0]["sha256"] != strict_runs[1]["sha256"]:
            strict_errors.append("non-deterministic strict trace bytes")
        strict_errors.extend(strict_parsed["errors"])
        strict_errors.extend(strict_parsed["policy_errors"])
        strict_m = strict_parsed["metrics"]
        self.add(CheckResult(
            "runtime.strict_unknown", "PASS" if not strict_errors else "FAIL",
            (f"strict-unknown 126/126 finished, 0 faulted, 0 unknown, "
             f"deterministic sha256={strict_runs[0]['sha256'][:16]}...")
            if not strict_errors else
            (f"strict-unknown failed: exit={strict_runs[0]['returncode']} "
             f"finished={strict_m.get('finished')} "
             f"faulted={strict_m.get('faulted')} "
             f"unknown={strict_m.get('unknown_commands')}; "
             f"first: {strict_errors[0]}"),
            {"errors": strict_errors[:12],
             "runs": [{"returncode": r["returncode"], "sha256": r["sha256"],
                       "bytes": r["bytes"], "stderr_tail": r["stderr_tail"]}
                      for r in strict_runs],
             **self._trace_evidence(strict_parsed)}))

        # Shared-state mode.
        shared = self.traces["shared"]
        shared_runs = shared["runs"]
        shared_parsed = shared["parsed"]
        shared_errors: List[str] = []
        for idx, run in enumerate(shared_runs):
            if run["timeout"]:
                shared_errors.append(f"run {idx} timed out")
            elif run["returncode"] != 0:
                shared_errors.append(f"run {idx} exit={run['returncode']}")
        if shared_runs[0]["sha256"] != shared_runs[1]["sha256"]:
            shared_errors.append("non-deterministic shared trace bytes")
        shared_errors.extend(shared_parsed["errors"])
        shared_errors.extend(shared_parsed["policy_errors"])
        shared_m = shared_parsed["metrics"]
        self.add(CheckResult(
            "runtime.shared_state", "PASS" if not shared_errors else "FAIL",
            (f"shared-state 126/126 finished, 0 faulted, 0 unknown, "
             f"deterministic sha256={shared_runs[0]['sha256'][:16]}...")
            if not shared_errors else
            (f"shared-state failed: exit={shared_runs[0]['returncode']} "
             f"finished={shared_m.get('finished')} "
             f"faulted={shared_m.get('faulted')} "
             f"unknown={shared_m.get('unknown_commands')}; "
             f"first: {shared_errors[0]}"),
            {"errors": shared_errors[:12],
             "runs": [{"returncode": r["returncode"], "sha256": r["sha256"],
                       "bytes": r["bytes"], "stderr_tail": r["stderr_tail"]}
                      for r in shared_runs],
             **self._trace_evidence(shared_parsed)}))

        # BP runtime checks from isolated trace.
        bp_counts = iso_m.get("bp_event_counts", {})
        bp_bad = iso_m.get("bp_bad_payload_count", 0)
        bp_bad_examples = iso_m.get("bp_bad_payload_examples", [])
        missing_bp = [name for name in BP_CLASSES if not bp_counts.get(name)]
        bp_ok = not missing_bp and bp_bad == 0 and sum(bp_counts.values()) > 0
        self.add(CheckResult(
            "runtime.bp_commands", "PASS" if bp_ok else "FAIL",
            ("all 4 formerly unknown BP classes executed with typed, non-empty "
             "payloads: " + ", ".join(
                 f"{name}={bp_counts.get(name, 0)}" for name in BP_CLASSES))
            if bp_ok else
            (f"BP runtime check failed: missing={missing_bp} "
             f"generic_or_empty_payloads={bp_bad} "
             f"counts={bp_counts}"),
            {"bp_event_counts": bp_counts, "bp_kinds": iso_m.get("bp_kinds", {}),
             "bp_bad_payload_count": bp_bad,
             "bp_bad_payload_examples": bp_bad_examples,
             "missing_classes": missing_bp}))

        # Condition runtime checks.
        cond_errors: List[str] = []
        if iso_m.get("conditions_unhandled", 0) != 0:
            cond_errors.append(
                f"conditions_unhandled={iso_m.get('conditions_unhandled')}")
        bad_cond_diags = [
            d for d in iso_m.get("forbidden_diagnostics", [])
            if "condition" in str(d.get("message", "")).lower()]
        if bad_cond_diags:
            cond_errors.append(
                f"forbidden condition diagnostics: {bad_cond_diags[:2]}")
        if iso_m.get("conditions_handled", 0) < 1:
            cond_errors.append("no conditions handled in trace")
        self.add(CheckResult(
            "runtime.conditions", "PASS" if not cond_errors else "FAIL",
            (f"conditions handled={iso_m.get('conditions_handled')} "
             f"unhandled={iso_m.get('conditions_unhandled')}; only expected "
             "missing-input diagnostics present") if not cond_errors else
            "condition runtime check failed: " + "; ".join(cond_errors),
            {"conditions_handled": iso_m.get("conditions_handled"),
             "conditions_unhandled": iso_m.get("conditions_unhandled"),
             "diagnostic_prefixes": iso_m.get("diagnostic_prefixes", {}),
             "forbidden_diagnostics": iso_m.get("forbidden_diagnostics", [])}))

    # ------------------------------------------------------------------
    # Binary tests + optional oracle
    # ------------------------------------------------------------------
    def check_existing_tests(self) -> None:
        missing: List[str] = []
        binaries: Dict[str, Path] = {}
        for stem in ("dg_event_runtime_tests", "dg_story_tests"):
            binary = self._find_binary(stem)
            if binary is None:
                missing.append(stem)
            else:
                binaries[stem] = binary
        if missing:
            self.add(CheckResult(
                "tests.existing_binaries", "FAIL",
                "missing C++ test binaries: " + ", ".join(missing) +
                " (build targets dg_event_runtime_tests dg_story_tests; "
                f"build_dir={self.build_dir})",
                {"missing": missing,
                 "build_dir": str(self.build_dir) if self.build_dir else None}))
            return
        evidence: Dict[str, Any] = {}
        errors: List[str] = []
        for stem, binary in binaries.items():
            run = self.run_cmd([binary], timeout=self.timeout)
            output = (run["stdout"] or "") + "\n" + (run["stderr"] or "")
            parsed = parse_test_summary(output)
            ok = (run["returncode"] == 0 and parsed is not None and
                  parsed["failed"] == 0 and parsed["tests"] > 0)
            if not ok:
                errors.append(
                    f"{stem}: exit={run['returncode']} summary={parsed}")
            evidence[stem] = {
                "path": str(binary), "exit": run["returncode"],
                "summary": parsed, "duration_s": run["duration_s"],
                "tail": self.tail(output, 4),
            }
        total_tests = sum((v["summary"] or {}).get("tests", 0)
                          for v in evidence.values())
        self.add(CheckResult(
            "tests.existing_binaries", "PASS" if not errors else "FAIL",
            (f"dg_event_runtime_tests + dg_story_tests pass "
             f"({total_tests} tests, 0 failed)") if not errors else
            "C++ test failures: " + "; ".join(errors),
            {"binaries": evidence, "total_tests": total_tests}))

    def check_oracle(self) -> None:
        oracle = self.repo / "tools/gameplay/recovered_oracle.py"
        if not oracle.is_file():
            self.add(CheckResult(
                "helper.oracle_vectors", "SKIP",
                "agent-58 recovered_oracle.py not present in this checkout",
                optional=True))
            return
        run = self.run_cmd([sys.executable, oracle, "--vectors"], timeout=180)
        output = run["stdout"] or ""
        data = None
        try:
            data = json.loads(output)
        except Exception:  # noqa: BLE001
            data = None
        errors: List[str] = []
        if run["returncode"] != 0:
            errors.append(f"exit={run['returncode']}")
        if not isinstance(data, dict):
            errors.append("stdout is not a JSON vector report")
        else:
            if data.get("schema") != ORACLE_SCHEMA:
                errors.append(f"schema={data.get('schema')!r}")
            if data.get("ok") is not True:
                errors.append(f"ok={data.get('ok')!r}")
            if data.get("total") != EXPECTED_VECTORS_TOTAL or \
                    data.get("passed") != EXPECTED_VECTORS_TOTAL or \
                    data.get("failed") != 0:
                errors.append(
                    f"totals total={data.get('total')} passed="
                    f"{data.get('passed')} failed={data.get('failed')}")
            categories = data.get("categories", {})
            for key, expected in (
                    ("vm_core", 39), ("commands", 173), ("conditions", 53),
                    ("serialization", 42), ("behavioral", 48),
                    ("scripts", 126)):
                cat = categories.get(key, {})
                if cat.get("passed") != expected or \
                        cat.get("total") != expected:
                    errors.append(f"category {key}={cat}")
            source_checks = data.get("source_checks", {})
            if source_checks.get("passed") != 21 or \
                    source_checks.get("total") != 21:
                errors.append(f"source_checks={source_checks}")
        self.add(CheckResult(
            "helper.oracle_vectors", "PASS" if not errors else "FAIL",
            ("agent-58 oracle recomputes 481/481 p09 vectors + 21/21 source "
             "checks") if not errors else
            "oracle vector check failed: " + "; ".join(errors[:3]),
            {"exit": run["returncode"], "duration_s": run["duration_s"],
             "errors": errors[:12],
             "stdout_tail": self.tail(output, 6)},
            optional=True))

    # ------------------------------------------------------------------
    def run(self) -> None:
        self.check_p09_contract_shape()
        self.check_p09_verifier()
        self.check_p09_unit_tests()
        self.check_contract_tables()
        self.run_source_checks()
        self.check_oracle()
        if self.args.skip_harness:
            self.add(CheckResult(
                "harness.discovery", "SKIP",
                "--skip-harness requested; runtime and binary-test checks "
                "not run", optional=True))
            return
        bundle = self.repo / "analysis/gameplay/story_bundle.json"
        if bundle.is_file():
            self.bundle_sha256 = sha256_file(bundle)
        if not self.discover_harness():
            return
        self.check_harness_freshness()
        if self.args.work_dir:
            self.work_dir = Path(self.args.work_dir).resolve()
            self.work_dir.mkdir(parents=True, exist_ok=True)
        else:
            self.work_dir = Path(tempfile.mkdtemp(prefix="p17_agent53_gate_"))
        self.run_runtime_checks()
        self.check_existing_tests()


def build_parser() -> argparse.ArgumentParser:
    default_repo = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(
        prog="p17_agent53_gate.py",
        description="Independent acceptance gate for task p17 EventScript VM")
    parser.add_argument("--repo", default=str(default_repo),
                        help="target repo checkout (default: %(default)s)")
    parser.add_argument("--harness",
                        help="path to dg_eventscript_harness(.exe)")
    parser.add_argument("--build-dir",
                        help="CMake build dir containing bin/dg_eventscript_harness "
                             "and bin/dg_*_tests")
    parser.add_argument("--work-dir",
                        help="directory for JSONL traces (default: fresh temp dir)")
    parser.add_argument("--skip-harness", action="store_true",
                        help="run static/contract checks only (no runtime traces)")
    parser.add_argument("--strict", action="store_true",
                        help="treat required SKIP checks as FAIL")
    parser.add_argument("--timeout", type=float, default=300.0,
                        help="per-subprocess timeout seconds (default: 300)")
    parser.add_argument("--json", dest="json_out",
                        help="write the structured gate report to this path")
    parser.add_argument("--verbose", action="store_true",
                        help="print check evidence JSON")
    return parser


def summary_counts(results: Sequence[CheckResult]) -> Dict[str, int]:
    counts = Counter(r.status for r in results)
    return {status: counts.get(status, 0) for status in
            ("PASS", "FAIL", "SKIP", "WARN")}


def write_report(path: Path, gate: Gate, exit_code: int) -> None:
    payload = {
        "schema": GATE_SCHEMA,
        "gate": GATE_ID,
        "repo": str(gate.repo),
        "harness": str(gate.harness) if gate.harness else None,
        "harness_sha256": gate.harness_sha256 or None,
        "build_dir": str(gate.build_dir) if gate.build_dir else None,
        "work_dir": str(gate.work_dir) if gate.work_dir else None,
        "checks": [r.to_dict() for r in gate.results],
        "summary": {
            **summary_counts(gate.results),
            "exit_code": exit_code,
        },
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    repo = Path(args.repo)
    if not repo.is_dir():
        print(f"p17 gate: --repo not found: {repo}", file=sys.stderr)
        return 2
    gate = Gate(args)
    try:
        gate.run()
    except GateUsageError as exc:
        print(f"p17 gate: {exc}", file=sys.stderr)
        return 2
    if args.strict:
        for result in gate.results:
            if result.status == "SKIP" and not result.optional:
                result.status = "FAIL"
                result.summary = "required check was SKIP in --strict mode: " + \
                    result.summary
    counts = summary_counts(gate.results)
    exit_code = 1 if counts["FAIL"] else 0
    print(f"== p17 EventScript VM acceptance gate ({GATE_ID}) ==")
    print(f"repo: {gate.repo}")
    print(f"harness: {gate.harness or '-'}"
          + (f" sha256={gate.harness_sha256}" if gate.harness_sha256 else ""))
    if gate.work_dir:
        print(f"traces: {gate.work_dir}")
    for result in gate.results:
        line = f"[{result.status:4s}] {result.id}: {result.summary}"
        print(line)
        if args.verbose or result.status == "FAIL":
            if result.evidence:
                snippet = json.dumps(result.evidence, sort_keys=True)
                if len(snippet) > 4000:
                    snippet = snippet[:4000] + "...(truncated)"
                print(f"       evidence: {snippet}")
    if args.json_out:
        write_report(Path(args.json_out), gate, exit_code)
        print(f"json: {Path(args.json_out).resolve()}")
    print(
        f"RESULT: {len(gate.results)} checks: {counts['PASS']} PASS, "
        f"{counts['FAIL']} FAIL, {counts['SKIP']} SKIP, {counts['WARN']} WARN "
        f"-> {'FAIL' if exit_code else 'PASS'} (exit {exit_code})")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())



