#!/usr/bin/env python3
"""Reconcile the wave-4 release-gap register against wave-5 deliverable evidence.

Task: p85 (final wave-5 release gate), helper slice S4 (agent-11).

The baseline ``analysis/release_gaps.json`` + ``docs/RELEASE_GAPS.md`` register is
the historical wave-4 (q08) audit of the clean-room prototype.  This tool maps
every one of its 15 subsystems / 66 placeholder-unknown items / 8 top blockers
to pinned wave-5 task-branch evidence, with conservative dispositions, and emits
deterministic, hash-pinned inputs for the final release gate (``docs_claims``
component) and for the canonical wave-5 register rewrite (p32).

Fail-closed rules:
  * Baseline register files are pinned by bytes + SHA-256; drift is an error.
  * Register coverage must be exact (15 subsystems, 66 items, 8 blockers, in
    register order; no missing/extra/duplicate ids).
  * Every cited evidence task must be one of the pinned wave-5 tasks (79
    board-done branch reports with bytes/SHA-256 + 6 claimed/in-progress tasks).
  * Hardware truth is enforced: the 12-gate sign-off table must be 12 PENDING /
    0 PASS / 0 FAIL and the evidence map must state no console is reachable.
    ``PENDING`` is never treated as a pass and nothing is marked release-ready.
  * No timestamps are generated at run time: snapshot time comes from the
    evidence map, so ``--write`` is byte-deterministic and ``--check`` is a pure
    verification.

Modes:
  (default)       validate and print a summary (no writes)
  --write         validate, then write the two JSON outputs + human doc
  --check         validate and verify on-disk outputs are byte-identical
  --verify-git    additionally verify branch/report/metadata pins against origin
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter, OrderedDict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

SCHEMA_EVIDENCE = "dgps4.p85.release-gaps-wave5-evidence.v1"
SCHEMA_RECON = "dgps4.p85.release-gaps-reconciliation.v1"
SCHEMA_COMPONENT = "dgps4.p85.docs-claims-component.v1"
SCHEMA_REGISTER = "dgps4.release-gaps/1"

REGISTER_REL = "analysis/release_gaps.json"
REGISTER_DOC_REL = "docs/RELEASE_GAPS.md"
SIGNOFF_DOC_REL = "docs/ps4/release_signoff.md"
REGISTER_VALIDATOR_REL = "tools/ci/check_release_gaps.py"
EVIDENCE_MAP_REL = "analysis/release_gate/release_gaps_wave5_evidence_agent11.json"
OUT_RECON_REL = "analysis/release_gate/release_gaps_wave5_agent11.json"
OUT_COMPONENT_REL = "analysis/release_gate/docs_claims_agent11.json"
OUT_DOC_REL = "docs/ps4/release_gaps_wave5_reconciliation.md"

BASELINE_FILES = (
    REGISTER_REL,
    REGISTER_DOC_REL,
    SIGNOFF_DOC_REL,
    REGISTER_VALIDATOR_REL,
)

DISP_ORDER = (
    "resolved_on_branch",
    "partially_addressed_on_branch",
    "verified_documented_limitation",
    "hardware_pending",
    "still_open",
)
DISP_MEANING = {
    "resolved_on_branch": (
        "Wave-5 task branch implements or recovers the mechanism that the wave-4 "
        "gap described; the branch is NOT merged to main and NOT console-verified."
    ),
    "partially_addressed_on_branch": (
        "Wave-5 branch work narrows or replaces part of the gap; explicit residual "
        "defects, unknowns or integration work remain."
    ),
    "verified_documented_limitation": (
        "Wave-5 evidence proves the property is a characteristic of the shipped "
        "original data/scope (dead ref, disabled placeholder, unused feature, "
        "intentional migration exclusion), so no port placeholder must be invented."
    ),
    "hardware_pending": (
        "Host/branch implementation or measurement exists, but acceptance requires "
        "a physical PS4 console run that has never happened; 12/12 gates PENDING."
    ),
    "still_open": (
        "No wave-5 branch closes the gap; the wave-4 defect remains on the tree "
        "(for example PS4 ELF entry wiring, whose p28 branch is still WIP)."
    ),
}

SHA1_RE = re.compile(r"^[0-9a-f]{40}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


class Errors:
    def __init__(self) -> None:
        self.items: List[str] = []

    def add(self, msg: str) -> None:
        self.items.append(msg)

    def require(self, cond: bool, msg: str) -> bool:
        if not cond:
            self.add(msg)
        return bool(cond)

    def __bool__(self) -> bool:
        return bool(self.items)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_bytes(path: Path) -> bytes:
    return path.read_bytes()


def read_json(path: Path, errors: Errors, label: str) -> Optional[Dict[str, Any]]:
    if not path.is_file():
        errors.add(f"{label}: missing file {path}")
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 - report any parse failure
        errors.add(f"{label}: invalid JSON: {exc}")
        return None
    if not isinstance(data, dict):
        errors.add(f"{label}: top-level JSON must be an object")
        return None
    return data


def dump_json(obj: Any) -> bytes:
    return (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def parse_signoff_rows(text: str) -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if len(cells) >= 5 and cells[0].isdigit():
            status = cells[2].strip("`* ").upper()
            rows.append({
                "number": cells[0],
                "gate": cells[1],
                "status": status,
            })
    return rows


def parse_signoff_record(text: str) -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    in_record = False
    for line in text.splitlines():
        if line.startswith("## Hardware release sign-off record"):
            in_record = True
            continue
        if in_record and line.startswith("## "):
            break
        if not in_record or not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 2 or cells[0] in ("Field", "---"):
            continue
        rows.append({"field": cells[0], "value": cells[1]})
    return rows


def validate_baseline(root: Path, ev: Dict[str, Any], errors: Errors) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    """Validate baseline pins + register/doc/signoff structure.

    Returns (baseline_verification, register, signoff_parse).
    """
    pins = ev.get("baseline_pins")
    if not isinstance(pins, dict):
        errors.add("evidence: baseline_pins must be an object")
        pins = {}
    expected_paths = set(BASELINE_FILES)
    errors.require(set(pins.keys()) == expected_paths,
                   f"evidence: baseline_pins keys must be exactly {sorted(expected_paths)}, got {sorted(pins.keys())}")

    files_out: Dict[str, Any] = {}
    for rel in BASELINE_FILES:
        path = root / rel
        pin = pins.get(rel)
        if not path.is_file():
            errors.add(f"baseline: pinned file missing: {rel}")
            continue
        data = read_bytes(path)
        actual_sha = sha256_bytes(data)
        actual_bytes = len(data)
        ok = True
        if not isinstance(pin, dict):
            errors.add(f"baseline: pin for {rel} must be an object")
            ok = False
        else:
            if pin.get("bytes") != actual_bytes:
                errors.add(f"baseline: {rel} bytes drift: pinned {pin.get('bytes')}, actual {actual_bytes}")
                ok = False
            if str(pin.get("sha256", "")).lower() != actual_sha:
                errors.add(f"baseline: {rel} sha256 drift: pinned {pin.get('sha256')}, actual {actual_sha}")
                ok = False
        files_out[rel] = {
            "pinned_bytes": pin.get("bytes") if isinstance(pin, dict) else None,
            "actual_bytes": actual_bytes,
            "pinned_sha256": pin.get("sha256") if isinstance(pin, dict) else None,
            "actual_sha256": actual_sha,
            "ok": ok,
        }
    baseline_out = {
        "pins_ok": all(v["ok"] for v in files_out.values()) and len(files_out) == len(BASELINE_FILES),
        "files": files_out,
    }

    register = read_json(root / REGISTER_REL, errors, "register") or {}
    register_doc = (root / REGISTER_DOC_REL).read_text(encoding="utf-8") if (root / REGISTER_DOC_REL).is_file() else ""
    signoff_doc = (root / SIGNOFF_DOC_REL).read_text(encoding="utf-8") if (root / SIGNOFF_DOC_REL).is_file() else ""

    errors.require(register.get("schema") == SCHEMA_REGISTER,
                   f"register: schema must be {SCHEMA_REGISTER}, got {register.get('schema')!r}")

    # --- sign-off table truth
    gate_rows = parse_signoff_rows(signoff_doc)
    gate_counts = Counter(r["status"] for r in gate_rows)
    signoff_parse = {
        "gates_total": len(gate_rows),
        "pass": gate_counts.get("PASS", 0),
        "pending": gate_counts.get("PENDING", 0),
        "fail": gate_counts.get("FAIL", 0),
        "all_pending": len(gate_rows) == 12 and gate_counts.get("PENDING", 0) == 12,
        "rows": gate_rows,
    }
    errors.require(len(gate_rows) == 12, f"signoff: expected 12 gate rows, parsed {len(gate_rows)}")
    errors.require([r["number"] for r in gate_rows] == [str(i) for i in range(1, 13)],
                   "signoff: gate row numbers must be 1..12 in order")
    errors.require(gate_counts.get("PASS", 0) == 0, f"signoff: {gate_counts.get('PASS', 0)} PASS rows found; no console evidence exists at this snapshot")
    errors.require(gate_counts.get("PENDING", 0) == 12, f"signoff: expected 12 PENDING gates, found {gate_counts.get('PENDING', 0)}")
    errors.require(gate_counts.get("FAIL", 0) == 0, f"signoff: expected 0 FAIL gates, found {gate_counts.get('FAIL', 0)}")
    record_rows = parse_signoff_record(signoff_doc)
    placeholders = sum(1 for r in record_rows if re.search(r"<[^>]+>", r["value"]))
    signoff_parse["record_rows"] = len(record_rows)
    signoff_parse["record_placeholder_rows"] = placeholders
    signoff_parse["record_complete"] = bool(record_rows) and placeholders == 0
    errors.require(len(record_rows) >= 5, "signoff: hardware sign-off record table not found")
    errors.require(not signoff_parse["record_complete"],
                   "signoff: record has no placeholder fields; refresh the evidence map before re-running")

    # --- register structure
    subsystems = register.get("subsystems")
    if not isinstance(subsystems, list):
        errors.add("register: subsystems must be a list")
        subsystems = []
    reg_sub_ids = [s.get("id") for s in subsystems if isinstance(s, dict)]
    errors.require(len(subsystems) == 15, f"register: expected 15 subsystems, got {len(subsystems)}")
    errors.require(len(set(reg_sub_ids)) == len(reg_sub_ids), "register: duplicate subsystem ids")
    item_ids: List[str] = []
    for sub in subsystems:
        if not isinstance(sub, dict):
            errors.add("register: subsystem entry is not an object")
            continue
        sid = sub.get("id", "?")
        items = sub.get("placeholders_unknowns")
        if not isinstance(items, list):
            errors.add(f"register: subsystem {sid} placeholders_unknowns must be a list")
            continue
        for item in items:
            if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                errors.add(f"register: subsystem {sid} has malformed placeholder item")
                continue
            item_ids.append(item["id"])
    errors.require(len(item_ids) == 66, f"register: expected 66 placeholder items, got {len(item_ids)}")
    errors.require(len(set(item_ids)) == len(item_ids), "register: duplicate placeholder item ids")
    blockers = register.get("top_blockers")
    if not isinstance(blockers, list):
        errors.add("register: top_blockers must be a list")
        blockers = []
    blocker_ids = [b.get("id") for b in blockers if isinstance(b, dict)]
    errors.require(len(blockers) == 8, f"register: expected 8 top blockers, got {len(blockers)}")
    errors.require(len(set(blocker_ids)) == len(blocker_ids), "register: duplicate blocker ids")

    counts = register.get("counts", {}) if isinstance(register.get("counts"), dict) else {}
    errors.require(counts.get("subsystems_total") == 15, f"register: counts.subsystems_total != 15 ({counts.get('subsystems_total')!r})")
    errors.require(counts.get("placeholder_unknowns_total") == 66,
                   f"register: counts.placeholder_unknowns_total != 66 ({counts.get('placeholder_unknowns_total')!r})")
    errors.require(counts.get("hardware_signoff_gates_total") == 12, "register: counts.hardware_signoff_gates_total != 12")
    errors.require(counts.get("hardware_signoff_gates_pending") == 12, "register: counts.hardware_signoff_gates_pending != 12")
    errors.require(counts.get("hardware_signoff_gates_pass") == 0, "register: counts.hardware_signoff_gates_pass != 0")

    checklist = register.get("hardware_acceptance_checklist", {}) if isinstance(register.get("hardware_acceptance_checklist"), dict) else {}
    errors.require(len(checklist.get("gates", []) or []) == 12,
                   f"register: hardware_acceptance_checklist.gates != 12 ({len(checklist.get('gates', []) or [])})")

    # --- register doc completeness (independent of check_release_gaps.py)
    errors.require(len(register_doc.encode("utf-8")) >= 5000, "register doc: unexpectedly small")
    for sid in reg_sub_ids:
        if isinstance(sid, str):
            errors.require(f"`{sid}`" in register_doc, f"register doc: subsystem id `{sid}` missing")
    for pid in item_ids:
        errors.require(f"`{pid}`" in register_doc, f"register doc: placeholder id `{pid}` missing")
    for bid in blocker_ids:
        if isinstance(bid, str):
            errors.require(f"`{bid}`" in register_doc, f"register doc: blocker id `{bid}` missing")

    return baseline_out, register, signoff_parse


def _validate_task_refs(
    refs: Any,
    label: str,
    done_tasks: Dict[str, Any],
    in_progress: Dict[str, Any],
    errors: Errors,
    *,
    allow_empty: bool = False,
) -> List[str]:
    if not isinstance(refs, list):
        errors.add(f"{label}: evidence_tasks must be a list")
        return []
    if not refs and not allow_empty:
        errors.add(f"{label}: evidence_tasks must not be empty")
    valid = set(done_tasks) | set(in_progress)
    seen = set()
    out: List[str] = []
    for ref in refs:
        if not isinstance(ref, str):
            errors.add(f"{label}: evidence task id must be a string, got {ref!r}")
            continue
        if ref not in valid:
            errors.add(f"{label}: unknown evidence task {ref!r}")
            continue
        if ref in seen:
            errors.add(f"{label}: duplicate evidence task {ref!r}")
            continue
        seen.add(ref)
        out.append(ref)
    return out


def validate_evidence_map(
    root: Path, ev: Dict[str, Any], register: Dict[str, Any], signoff_parse: Dict[str, Any], errors: Errors
) -> Dict[str, Any]:
    """Validate the evidence map against the register and truth invariants."""
    errors.require(ev.get("schema") == SCHEMA_EVIDENCE,
                   f"evidence: schema must be {SCHEMA_EVIDENCE}, got {ev.get('schema')!r}")
    snap = ev.get("snapshot_utc")
    errors.require(isinstance(snap, str) and bool(TS_RE.match(snap or "")),
                   f"evidence: snapshot_utc must be UTC YYYY-MM-DDTHH:MM:SSZ, got {snap!r}")
    prep = ev.get("prepared_by", {}) if isinstance(ev.get("prepared_by"), dict) else {}
    errors.require(prep.get("task") == "p85", "evidence: prepared_by.task must be p85")
    errors.require(prep.get("helper") == "agent-11", "evidence: prepared_by.helper must be agent-11")
    errors.require(prep.get("slice") == "S4 release-gap reconciliation",
                   "evidence: prepared_by.slice must be 'S4 release-gap reconciliation'")

    # --- tasks
    tasks = ev.get("tasks")
    if not isinstance(tasks, dict):
        errors.add("evidence: tasks must be an object")
        tasks = {}
    errors.require(len(tasks) == 79, f"evidence: expected 79 done task entries, got {len(tasks)}")
    for tid in sorted(tasks):
        t = tasks[tid]
        label = f"evidence.tasks.{tid}"
        if not isinstance(t, dict):
            errors.add(f"{label}: must be an object")
            continue
        errors.require(t.get("task") == tid, f"{label}: task field mismatch")
        errors.require(isinstance(t.get("title"), str) and bool(t.get("title")), f"{label}: missing title")
        errors.require(isinstance(t.get("branch"), str) and str(t.get("branch")).startswith("agent-"),
                       f"{label}: branch must start with agent-")
        errors.require(isinstance(t.get("head_sha"), str) and bool(SHA1_RE.match(t.get("head_sha", ""))),
                       f"{label}: head_sha must be 40 lowercase hex")
        errors.require(t.get("state") == "done_report_verified",
                       f"{label}: state must be done_report_verified, got {t.get('state')!r}")
        errors.require(t.get("report_path") == f"reports/tasks/{tid}.md",
                       f"{label}: report_path must be reports/tasks/{tid}.md, got {t.get('report_path')!r}")
        rb = t.get("report_bytes")
        errors.require(isinstance(rb, int) and rb >= 900,
                       f"{label}: report_bytes must be an int >= 900 (task report gate), got {rb!r}")
        errors.require(isinstance(t.get("report_sha256"), str) and bool(SHA256_RE.match(t.get("report_sha256", ""))),
                       f"{label}: report_sha256 must be 64 lowercase hex")

    in_progress = ev.get("in_progress_tasks")
    if not isinstance(in_progress, dict):
        errors.add("evidence: in_progress_tasks must be an object")
        in_progress = {}
    errors.require(len(in_progress) == 6, f"evidence: expected 6 claimed/in-progress entries, got {len(in_progress)}")
    for tid in sorted(in_progress):
        t = in_progress[tid]
        label = f"evidence.in_progress_tasks.{tid}"
        if not isinstance(t, dict):
            errors.add(f"{label}: must be an object")
            continue
        errors.require(t.get("task") == tid, f"{label}: task field mismatch")
        head = t.get("head_sha")
        branch = t.get("branch")
        if head is None:
            errors.require(branch is None, f"{label}: branch must be null when head_sha is null")
        else:
            errors.require(isinstance(branch, str) and branch.startswith("agent-"),
                           f"{label}: branch must start with agent-")
            errors.require(isinstance(head, str) and bool(SHA1_RE.match(head)),
                           f"{label}: head_sha must be 40 lowercase hex")
        errors.require(isinstance(t.get("state"), str) and bool(t.get("state")), f"{label}: missing state")
        errors.require(isinstance(t.get("note"), str) and len(t.get("note", "")) >= 40,
                       f"{label}: note must be a substantive string (>=40 chars)")

    errors.require(not (set(tasks) & set(in_progress)), "evidence: tasks and in_progress_tasks overlap")
    all_ids = set(tasks) | set(in_progress)
    expected_ids = {f"p{i:02d}" for i in range(1, 86)}
    errors.require(all_ids == expected_ids,
                   f"evidence: done+in-progress task ids must be exactly p01..p85; missing={sorted(expected_ids - all_ids)} extra={sorted(all_ids - expected_ids)}")

    cite_counts: Counter = Counter()

    def check_refs(refs: Any, label: str, allow_empty: bool = False) -> List[str]:
        out = _validate_task_refs(refs, label, tasks, in_progress, errors, allow_empty=allow_empty)
        cite_counts.update(out)
        return out

    # --- top blockers
    ev_blockers = ev.get("top_blockers")
    if not isinstance(ev_blockers, list):
        errors.add("evidence: top_blockers must be a list")
        ev_blockers = []
    reg_blocker_ids = [b.get("id") for b in register.get("top_blockers", []) if isinstance(b, dict)]
    ev_blocker_ids = [b.get("id") for b in ev_blockers if isinstance(b, dict)]
    errors.require(ev_blocker_ids == reg_blocker_ids,
                   f"evidence: top_blockers ids/order must match register {reg_blocker_ids}, got {ev_blocker_ids}")
    for b in ev_blockers:
        if not isinstance(b, dict):
            errors.add("evidence: top_blocker entry is not an object")
            continue
        bid = b.get("id", "?")
        label = f"evidence.top_blockers.{bid}"
        errors.require(b.get("disposition") in DISP_ORDER,
                       f"{label}: invalid disposition {b.get('disposition')!r}")
        errors.require(isinstance(b.get("rationale"), str) and len(b.get("rationale", "")) >= 30,
                       f"{label}: rationale must be substantive (>=30 chars)")
        check_refs(b.get("evidence_tasks"), label)

    # --- subsystems / items
    ev_subsystems = ev.get("subsystems")
    if not isinstance(ev_subsystems, list):
        errors.add("evidence: subsystems must be a list")
        ev_subsystems = []
    reg_subsystems = register.get("subsystems", []) if isinstance(register.get("subsystems"), list) else []
    errors.require([s.get("id") for s in ev_subsystems if isinstance(s, dict)] == [s.get("id") for s in reg_subsystems if isinstance(s, dict)],
                   "evidence: subsystem ids/order must match register")
    errors.require(len(ev_subsystems) == 15, f"evidence: expected 15 subsystems, got {len(ev_subsystems)}")

    for reg_sub, ev_sub in zip(reg_subsystems, ev_subsystems):
        if not isinstance(ev_sub, dict):
            errors.add("evidence: subsystem entry is not an object")
            continue
        sid = ev_sub.get("id", "?")
        label = f"evidence.subsystems.{sid}"
        errors.require(isinstance(ev_sub.get("wave5_summary"), str) and len(ev_sub.get("wave5_summary", "")) >= 40,
                       f"{label}: wave5_summary must be substantive (>=40 chars)")
        check_refs(ev_sub.get("evidence_tasks"), label + ".evidence_tasks")
        reg_items = reg_sub.get("placeholders_unknowns", []) if isinstance(reg_sub, dict) else []
        ev_items = ev_sub.get("items")
        if not isinstance(ev_items, list):
            errors.add(f"{label}.items must be a list")
            continue
        reg_item_ids = [i.get("id") for i in reg_items if isinstance(i, dict)]
        ev_item_ids = [i.get("id") for i in ev_items if isinstance(i, dict)]
        errors.require(ev_item_ids == reg_item_ids,
                       f"{label}: item ids/order must match register: expected {reg_item_ids}, got {ev_item_ids}")
        for item in ev_items:
            if not isinstance(item, dict):
                errors.add(f"{label}: item entry is not an object")
                continue
            iid = item.get("id", "?")
            ilabel = f"evidence.items.{iid}"
            disp = item.get("disposition")
            errors.require(disp in DISP_ORDER, f"{ilabel}: invalid disposition {disp!r}")
            errors.require(isinstance(item.get("rationale"), str) and len(item.get("rationale", "")) >= 40,
                           f"{ilabel}: rationale must be substantive (>=40 chars)")
            check_refs(item.get("evidence_tasks"), ilabel)

    # keep the set of keys of item objects exact (typo guard)
    for ev_sub in ev_subsystems:
        if not isinstance(ev_sub, dict):
            continue
        for item in ev_sub.get("items", []) or []:
            if not isinstance(item, dict):
                continue
            keys = set(item.keys())
            if keys != {"id", "disposition", "rationale", "evidence_tasks"}:
                errors.add(f"evidence.items.{item.get('id', '?')}: unexpected keys {sorted(keys)}")

    # --- hardware truth
    hw = ev.get("hardware")
    if not isinstance(hw, dict):
        errors.add("evidence: hardware must be an object")
        hw = {}
    errors.require(hw.get("console_reachable") is False, "evidence.hardware: console_reachable must be false at this snapshot")
    errors.require(hw.get("signoff_gates_total") == 12, "evidence.hardware: signoff_gates_total must be 12")
    errors.require(hw.get("signoff_gates_pass") == 0, "evidence.hardware: signoff_gates_pass must be 0 (no console evidence)")
    errors.require(hw.get("signoff_gates_pending") == 12, "evidence.hardware: signoff_gates_pending must be 12")
    errors.require(hw.get("signoff_gates_fail") == 0, "evidence.hardware: signoff_gates_fail must be 0")
    errors.require(hw.get("hardware_evidence_observed") is False,
                   "evidence.hardware: hardware_evidence_observed must be false")
    check_refs(hw.get("source_tasks"), "evidence.hardware.source_tasks")
    # Cross-check against the parsed sign-off table.
    errors.require(hw.get("signoff_gates_pass") == signoff_parse.get("pass"),
                   "evidence.hardware: gates_pass disagrees with docs/ps4/release_signoff.md")
    errors.require(hw.get("signoff_gates_pending") == signoff_parse.get("pending"),
                   "evidence.hardware: gates_pending disagrees with docs/ps4/release_signoff.md")
    errors.require(hw.get("signoff_gates_fail") == signoff_parse.get("fail"),
                   "evidence.hardware: gates_fail disagrees with docs/ps4/release_signoff.md")

    # --- release snapshot arithmetic / honesty
    rs = ev.get("release_snapshot")
    if not isinstance(rs, dict):
        errors.add("evidence: release_snapshot must be an object")
        rs = {}
    errors.require(isinstance(rs.get("observed_utc"), str) and bool(TS_RE.match(rs.get("observed_utc", ""))),
                   "evidence.release_snapshot: observed_utc missing/invalid")
    rels = rs.get("v2_releases")
    if not isinstance(rels, list):
        errors.add("evidence.release_snapshot.v2_releases must be a list")
        rels = []
    by_tag = {r.get("tag"): r for r in rels if isinstance(r, dict)}
    errors.require(set(by_tag) == {"ps4-fake-pkg-v2.0", "bundle-uniform720-v2"},
                   f"evidence.release_snapshot: v2 release tags mismatch: {sorted(by_tag)}")
    pkg_rel = by_tag.get("ps4-fake-pkg-v2.0", {})
    if pkg_rel:
        assets = pkg_rel.get("assets", [])
        errors.require(isinstance(assets, list) and len(assets) == pkg_rel.get("assets_uploaded_observed") == pkg_rel.get("assets_expected") == 7,
                       "evidence.release_snapshot: ps4-fake-pkg-v2.0 must list 7/7 assets")
        errors.require(pkg_rel.get("remote_hashes_verified_by_agent11") is False,
                       "evidence.release_snapshot: must not claim agent-11 verified remote pkg hashes")
    bundle_rel = by_tag.get("bundle-uniform720-v2", {})
    if bundle_rel:
        listed = bundle_rel.get("assets_uploaded_observed")
        expected = bundle_rel.get("assets_expected")
        missing = bundle_rel.get("missing_assets", [])
        errors.require(expected == 102, f"evidence.release_snapshot: bundle expected assets must be 102, got {expected!r}")
        errors.require(isinstance(listed, int) and isinstance(expected, int) and isinstance(missing, list),
                       "evidence.release_snapshot: bundle counts/missing_assets malformed")
        errors.require(isinstance(missing, list), "evidence.release_snapshot: missing_assets must be a list")
        if isinstance(listed, int) and isinstance(expected, int) and isinstance(missing, list):
            errors.require(listed >= 0 and listed <= expected and listed + len(missing) == expected,
                           f"evidence.release_snapshot: bundle listing must be listed + missing = {expected}, got {listed} + {len(missing)}")
            missing_bytes = sum(int(m.get("bytes", -1)) for m in missing if isinstance(m, dict))
            total = bundle_rel.get("expected_total_bytes_from_p30_reference_plus_metadata")
            observed = bundle_rel.get("total_bytes_listed_observed")
            errors.require(isinstance(total, int) and isinstance(observed, int) and observed + missing_bytes == total,
                           f"evidence.release_snapshot: bundle bytes arithmetic fails: listed {observed} + missing {missing_bytes} != expected {total}")
            errors.require(bundle_rel.get("bytes_arithmetic_ok") is True,
                           "evidence.release_snapshot: bytes_arithmetic_ok must be true")
            for m in missing:
                if isinstance(m, dict):
                    errors.require(isinstance(m.get("name"), str) and bool(m.get("name")),
                                   "evidence.release_snapshot: missing asset name required")
                    errors.require(isinstance(m.get("bytes"), int) and m.get("bytes", 0) > 0,
                                   "evidence.release_snapshot: missing asset bytes must be positive int")
                    errors.require(bool(SHA256_RE.match(str(m.get("sha256_from_p30_branch_lock", "")))),
                                   "evidence.release_snapshot: missing asset sha256 invalid")
        errors.require(bundle_rel.get("publication_complete_observed") is (len(missing) == 0),
                       "evidence.release_snapshot: publication_complete_observed must match whether missing_assets is empty")
        errors.require(bundle_rel.get("remote_hashes_verified_by_agent11") is False,
                       "evidence.release_snapshot: must not claim agent-11 verified remote bundle hashes")

    artifacts = rs.get("p30_local_final_artifacts_reported")
    if not isinstance(artifacts, dict):
        errors.add("evidence.release_snapshot: p30_local_final_artifacts_reported missing")
        artifacts = {}
    pkg = artifacts.get("pkg", {}) if isinstance(artifacts.get("pkg"), dict) else {}
    parts = artifacts.get("parts", []) if isinstance(artifacts.get("parts"), list) else []
    errors.require(len(parts) == 2, "evidence.release_snapshot: p30 local pkg must have 2 parts")
    if isinstance(pkg.get("bytes"), int) and parts:
        parts_sum = sum(int(p.get("bytes", 0)) for p in parts if isinstance(p, dict))
        errors.require(parts_sum == pkg.get("bytes"),
                       f"evidence.release_snapshot: p30 parts sum {parts_sum} != pkg bytes {pkg.get('bytes')}")
    errors.require(bool(SHA256_RE.match(str(pkg.get("sha256", "")))),
                   "evidence.release_snapshot: p30 pkg sha256 invalid")
    for p in parts:
        if isinstance(p, dict):
            errors.require(bool(SHA256_RE.match(str(p.get("sha256", "")))) and isinstance(p.get("bytes"), int) and p.get("bytes", 0) > 0,
                           "evidence.release_snapshot: p30 pkg part bytes/sha256 invalid")
    errors.require(artifacts.get("source_verified") is False and bool(artifacts.get("source_verification_note")),
                   "evidence.release_snapshot: local p30 hashes must be labelled as owner-reported / not independently source-verified")
    elf = artifacts.get("elf", {}) if isinstance(artifacts.get("elf"), dict) else {}
    errors.require(bool(SHA256_RE.match(str(elf.get("sha256", "")))) and isinstance(elf.get("bytes"), int),
                   "evidence.release_snapshot: p30 ELF bytes/sha256 invalid")
    checks = artifacts.get("checks", {}) if isinstance(artifacts.get("checks"), dict) else {}
    errors.require("161/161" in str(checks.get("verify_p30_release", "")),
                   "evidence.release_snapshot: p30 verifier check string missing")

    meta = rs.get("bundle_v2_metadata_on_p30_branch")
    if not isinstance(meta, dict):
        errors.add("evidence.release_snapshot: bundle_v2 metadata pins missing")
        meta = {}
    for name in ("reference.json", "manifest.json", "bundle_lock.json", "sha256_index.json", "SHA256SUMS"):
        m = meta.get(name)
        if not isinstance(m, dict):
            errors.add(f"evidence.release_snapshot.bundle_v2_metadata_on_p30_branch: missing {name}")
            continue
        errors.require(isinstance(m.get("bytes"), int) and m.get("bytes", 0) > 0,
                       f"evidence.release_snapshot metadata {name}: bytes invalid")
        errors.require(bool(SHA256_RE.match(str(m.get("sha256", "")))),
                       f"evidence.release_snapshot metadata {name}: sha256 invalid")

    # --- origin main claim
    om = ev.get("origin_main", {}) if isinstance(ev.get("origin_main"), dict) else {}
    errors.require(isinstance(om.get("head_sha"), str) and bool(SHA1_RE.match(om.get("head_sha", ""))),
                   "evidence.origin_main: head_sha invalid")
    errors.require(om.get("wave5_reports_merged") == 0 and om.get("wave5_merges_on_main") is False,
                   "evidence.origin_main: expects 0 wave-5 branches merged to main at snapshot")

    done_cited = sorted(set(cite_counts) & set(tasks))
    not_cited = sorted(set(tasks) - set(done_cited))
    return {
        "cite_counts": cite_counts,
        "done_tasks_cited": done_cited,
        "done_tasks_not_cited": not_cited,
    }


def compute_summary(ev: Dict[str, Any], register: Dict[str, Any], signoff_parse: Dict[str, Any], citation: Dict[str, Any]) -> Dict[str, Any]:
    sys_disp: Counter = Counter()
    blocker_disp: Counter = Counter()
    items_by_disp: Dict[str, List[str]] = {d: [] for d in DISP_ORDER}
    items_by_sub: Dict[str, Dict[str, int]] = OrderedDict()
    items_by_sub_lists: Dict[str, Dict[str, List[str]]] = OrderedDict()
    for sub in ev["subsystems"]:
        sid = sub["id"]
        sc: Counter = Counter()
        sl: Dict[str, List[str]] = {d: [] for d in DISP_ORDER}
        for item in sub["items"]:
            d = item["disposition"]
            sys_disp[d] += 1
            items_by_disp[d].append(item["id"])
            sc[d] += 1
            sl[d].append(item["id"])
        items_by_sub[sid] = {d: sc.get(d, 0) for d in DISP_ORDER}
        items_by_sub_lists[sid] = sl
    for b in ev["top_blockers"]:
        blocker_disp[b["disposition"]] += 1
    hw = ev["hardware"]
    return {
        "subsystems_total": 15,
        "items_total": 66,
        "top_blockers_total": 8,
        "items_by_disposition": {d: sys_disp.get(d, 0) for d in DISP_ORDER},
        "items_by_disposition_ids": items_by_disp,
        "blockers_by_disposition": {d: blocker_disp.get(d, 0) for d in DISP_ORDER},
        "items_by_subsystem": items_by_sub,
        "items_by_subsystem_ids": items_by_sub_lists,
        "done_tasks_evidence": len(ev["tasks"]),
        "claimed_tasks": len(ev["in_progress_tasks"]),
        "done_tasks_cited": len(citation["done_tasks_cited"]),
        "done_tasks_not_cited": citation["done_tasks_not_cited"],
        "hardware": {
            "console_reachable": hw["console_reachable"],
            "signoff_gates_total": hw["signoff_gates_total"],
            "signoff_gates_pass": hw["signoff_gates_pass"],
            "signoff_gates_pending": hw["signoff_gates_pending"],
            "signoff_gates_fail": hw["signoff_gates_fail"],
            "hardware_evidence_observed": hw["hardware_evidence_observed"],
            "signoff_record_complete": signoff_parse["record_complete"],
        },
    }


def build_outputs(
    root: Path,
    ev: Dict[str, Any],
    register: Dict[str, Any],
    signoff_parse: Dict[str, Any],
    baseline_out: Dict[str, Any],
    citation: Dict[str, Any],
    summary: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any], str]:
    ev_bytes = read_bytes(root / EVIDENCE_MAP_REL)
    reg_kind = {
        it["id"]: it.get("kind", "unknown")
        for sub in register.get("subsystems", []) if isinstance(sub, dict)
        for it in sub.get("placeholders_unknowns", []) if isinstance(it, dict)
    }
    reg_subsystem_names = {
        s["id"]: s.get("name", "") for s in register.get("subsystems", []) if isinstance(s, dict)
    }
    task_state = {tid: t.get("state") for tid, t in ev["tasks"].items()}
    task_state.update({tid: t.get("state") for tid, t in ev["in_progress_tasks"].items()})

    dispatches = summary["items_by_disposition"]
    blocker_dispatches = summary["blockers_by_disposition"]
    hw = summary["hardware"]

    rs = ev["release_snapshot"]
    pkg_rel = next((r for r in rs["v2_releases"] if r["tag"] == "ps4-fake-pkg-v2.0"), {})
    bundle_rel = next((r for r in rs["v2_releases"] if r["tag"] == "bundle-uniform720-v2"), {})
    missing_assets = bundle_rel.get("missing_assets", [])
    if missing_assets:
        miss_txt = ", ".join(f"{m.get('name')} {m.get('bytes')} B still missing" for m in missing_assets if isinstance(m, dict))
        pub_state = (
            f"bundle-uniform720-v2 lists {bundle_rel.get('assets_uploaded_observed')}/{bundle_rel.get('assets_expected')} "
            f"expected assets ({miss_txt})"
        )
    else:
        pub_state = (
            f"both GitHub v2 releases listed all expected assets at snapshot "
            f"(ps4-fake-pkg-v2.0 {pkg_rel.get('assets_uploaded_observed')}/{pkg_rel.get('assets_expected')} "
            f"assets, {pkg_rel.get('total_bytes_observed')} B; bundle-uniform720-v2 "
            f"{bundle_rel.get('assets_uploaded_observed')}/{bundle_rel.get('assets_expected')} assets, "
            f"{bundle_rel.get('total_bytes_listed_observed')} B, exact payload+metadata arithmetic)"
        )

    blockers = [
        f"0 wave-5 task branches are merged to origin/main @ {ev['origin_main']['head_sha']}; all {len(ev['tasks'])} done task branches and {len(ev['in_progress_tasks'])} claimed tasks cited here exist only on unmerged branches.",
        "Canonical wave-5 docs/register updates are not on main: p33 docs reconciliation (agent-30/p33 @ b1cedfce), p29 docs fix (agent-18/p29 @ 719e5cba) and the p32 register rewrite (claimed, no owner branch at snapshot) are unmerged; docs/RELEASE_GAPS.md + analysis/release_gaps.json remain the historical wave-4 q08 register and main docs retain stale claims (agent-8 audit: 19 stale claims).",
        f"Hardware truth: {hw['signoff_gates_pass']}/{hw['signoff_gates_total']} sign-off gates PASS, {hw['signoff_gates_pending']}/{hw['signoff_gates_total']} PENDING, {hw['signoff_gates_fail']} FAIL; console_reachable=false; no verified device run dir exists (p31: 32,744 connection attempts / 0 endpoints; p36 recheck 0).",
        f"66 register items reconcile to {dispatches['resolved_on_branch']} resolved_on_branch (branch-only), {dispatches['partially_addressed_on_branch']} partially_addressed_on_branch, {dispatches['verified_documented_limitation']} verified_documented_limitation, {dispatches['hardware_pending']} hardware_pending, {dispatches['still_open']} still_open; 8 top blockers: {blocker_dispatches['partially_addressed_on_branch']} partially addressed, {blocker_dispatches['hardware_pending']} hardware_pending, {blocker_dispatches['still_open']} still_open, 0 resolved.",
        f"p30 release is published at snapshot but not finalized in git: {pub_state}; p30 is still claimed/unmerged with no reports/tasks/p30.md on branch; remote asset hashes were not re-downloaded by agent-11; hosted build-ps4.yml jobs were not observed.",
    ]
    advisories = [
        "This component covers the p85 S4 gap-reconciliation slice only; owner agent-2 still has to assemble components.json + evidence_manifest.json for all 13 required components and enforce hash anchoring.",
        "Resolved_on_branch items are branch-level implementation/recovery claims verified from task reports and branch metadata, not from a merged tree, PS4 build, or console run; re-run this tool on the merged candidate tree before upgrading any status.",
        "Baseline files analysis/release_gaps.json and docs/RELEASE_GAPS.md are intentionally left unmodified by agent-11 to avoid colliding with p32 (canonical wave-5 register rewrite) and p33 (historical banner).",
    ]

    verdict_inputs = {
        "release_ready": False,
        "hardware_signed_off": False,
        "console_gates_pass": hw["signoff_gates_pass"],
        "console_gates_pending": hw["signoff_gates_pending"],
        "console_gates_fail": hw["signoff_gates_fail"],
        "docs_claims_component_status": "BLOCKED",
        "expected_release_gate_exit_code_if_assembled_truthfully": 2,
        "expected_release_gate_status": "BLOCKED",
        "why_not_pending_console": "PENDING_CONSOLE (exit 3) requires every required host-side component to be PASS with verified evidence hashes; docs_claims is BLOCKED because the wave-5 docs/register updates are unmerged and p30 is claimed/unmerged with no report on branch, so the fail-closed gate must return BLOCKED (exit 2).",
        "blockers": blockers,
        "advisories": advisories,
    }

    recon: Dict[str, Any] = {
        "schema": SCHEMA_RECON,
        "task": "p85",
        "slice": "S4 release-gap reconciliation",
        "agent": "agent-11",
        "snapshot_utc": ev["snapshot_utc"],
        "source_tree": {
            "prepared_branch": ev["prepared_by"].get("branch"),
            "base_main": ev["origin_main"].get("head_sha"),
            "wave5_reports_merged_to_main": ev["origin_main"].get("wave5_reports_merged"),
            "wave5_branches_merged_to_main": False,
            "note": ev["origin_main"].get("note"),
        },
        "inputs": {
            "register": {
                "path": REGISTER_REL,
                "schema": register.get("schema"),
                "bytes": baseline_out["files"][REGISTER_REL]["actual_bytes"],
                "sha256": baseline_out["files"][REGISTER_REL]["actual_sha256"],
                "historical_baseline_unmodified": True,
            },
            "register_doc": {
                "path": REGISTER_DOC_REL,
                "bytes": baseline_out["files"][REGISTER_DOC_REL]["actual_bytes"],
                "sha256": baseline_out["files"][REGISTER_DOC_REL]["actual_sha256"],
                "historical_baseline_unmodified": True,
            },
            "signoff_doc": {
                "path": SIGNOFF_DOC_REL,
                "bytes": baseline_out["files"][SIGNOFF_DOC_REL]["actual_bytes"],
                "sha256": baseline_out["files"][SIGNOFF_DOC_REL]["actual_sha256"],
            },
            "register_validator": {
                "path": REGISTER_VALIDATOR_REL,
                "bytes": baseline_out["files"][REGISTER_VALIDATOR_REL]["actual_bytes"],
                "sha256": baseline_out["files"][REGISTER_VALIDATOR_REL]["actual_sha256"],
            },
            "evidence_map": {
                "path": EVIDENCE_MAP_REL,
                "schema": ev.get("schema"),
                "bytes": len(ev_bytes),
                "sha256": sha256_bytes(ev_bytes),
            },
            "hardware_signoff_parse": {
                "gates_total": signoff_parse["gates_total"],
                "pass": signoff_parse["pass"],
                "pending": signoff_parse["pending"],
                "fail": signoff_parse["fail"],
                "all_pending": signoff_parse["all_pending"],
                "record_rows": signoff_parse["record_rows"],
                "record_placeholder_rows": signoff_parse["record_placeholder_rows"],
                "record_complete": signoff_parse["record_complete"],
            },
        },
        "baseline_verification": baseline_out,
        "coverage": {
            "subsystems_expected": 15,
            "subsystems_reconciled": len(ev["subsystems"]),
            "items_expected": 66,
            "items_reconciled": sum(len(s["items"]) for s in ev["subsystems"]),
            "blockers_expected": 8,
            "blockers_reconciled": len(ev["top_blockers"]),
            "done_tasks_evidence": len(ev["tasks"]),
            "claimed_tasks": len(ev["in_progress_tasks"]),
            "done_tasks_cited": summary["done_tasks_cited"],
            "done_tasks_not_cited": summary["done_tasks_not_cited"],
            "evidence_task_refs_valid": True,
        },
        "disposition_vocabulary": [
            {"id": d, "meaning": DISP_MEANING[d]} for d in DISP_ORDER
        ],
        "summary": summary,
        "hardware_truth": ev["hardware"],
        "release_publication_truth": ev["release_snapshot"],
        "origin_main": ev["origin_main"],
        "items_by_disposition": summary["items_by_disposition_ids"],
        "still_open_items": [
            {"id": it["id"], "subsystem": sub["id"], "rationale": it["rationale"], "evidence_tasks": it["evidence_tasks"]}
            for sub in ev["subsystems"] for it in sub["items"] if it["disposition"] == "still_open"
        ],
        "hardware_pending_items": [
            {"id": it["id"], "subsystem": sub["id"], "rationale": it["rationale"], "evidence_tasks": it["evidence_tasks"]}
            for sub in ev["subsystems"] for it in sub["items"] if it["disposition"] == "hardware_pending"
        ],
        "subsystems": [
            {
                "id": sub["id"],
                "name": reg_subsystem_names.get(sub["id"], ""),
                "wave5_summary": sub["wave5_summary"],
                "evidence_tasks": sub["evidence_tasks"],
                "counts_by_disposition": summary["items_by_subsystem"][sub["id"]],
                "items": [
                    {
                        "id": it["id"],
                        "register_kind": reg_kind.get(it["id"], "unknown"),
                        "disposition": it["disposition"],
                        "rationale": it["rationale"],
                        "evidence_tasks": it["evidence_tasks"],
                        "evidence_task_states": {t: task_state.get(t, "unknown") for t in it["evidence_tasks"]},
                    }
                    for it in sub["items"]
                ],
            }
            for sub in ev["subsystems"]
        ],
        "top_blockers": ev["top_blockers"],
        "verdict_inputs": verdict_inputs,
        "task_inventory": {
            "done": ev["tasks"],
            "claimed": ev["in_progress_tasks"],
        },
        "human_doc": OUT_DOC_REL,
        "tool": "tools/ps4/release_gate/reconcile_release_gaps_agent11.py",
    }

    recon_bytes = dump_json(recon)

    component: Dict[str, Any] = {
        "schema": SCHEMA_COMPONENT,
        "task": "p85",
        "helper": "agent-11",
        "generated_utc": ev["snapshot_utc"],
        "id": "docs_claims",
        "status": "BLOCKED",
        "summary": (
            "S4 gap reconciliation: all 15 wave-4 subsystems / 66 placeholder-unknown items / 8 top blockers "
            "mapped to pinned wave-5 task-branch evidence. 66 items = "
            f"{dispatches['resolved_on_branch']} resolved_on_branch (branch-only), "
            f"{dispatches['partially_addressed_on_branch']} partially_addressed_on_branch, "
            f"{dispatches['verified_documented_limitation']} verified_documented_limitation, "
            f"{dispatches['hardware_pending']} hardware_pending, {dispatches['still_open']} still_open. "
            "BLOCKED (not PASS): wave-5 docs/register fixes are unmerged, 0/12 console gates PASS "
            "(12 PENDING, 0 hardware), p30 still claimed/unmerged with no report on branch, 0 wave-5 "
            "branches merged to main."
        ),
        "blockers": blockers,
        "evidence": [
            {"path": "release_gaps_wave5_evidence_agent11.json", "sha256": sha256_bytes(ev_bytes)},
            {"path": "release_gaps_wave5_agent11.json", "sha256": sha256_bytes(recon_bytes)},
        ],
        "details": {
            "reconciliation_schema": SCHEMA_RECON,
            "reconciliation_path": OUT_RECON_REL,
            "human_doc": OUT_DOC_REL,
            "snapshot_utc": ev["snapshot_utc"],
            "items_total": 66,
            "items_by_disposition": dispatches,
            "blockers_by_disposition": blocker_dispatches,
            "resolved_on_branch_items": summary["items_by_disposition_ids"]["resolved_on_branch"],
            "still_open_items": summary["items_by_disposition_ids"]["still_open"],
            "hardware_pending_items": summary["items_by_disposition_ids"]["hardware_pending"],
            "documented_limitation_items": summary["items_by_disposition_ids"]["verified_documented_limitation"],
            "partial_items_count": dispatches["partially_addressed_on_branch"],
            "hardware_console_reachable": False,
            "console_gates": {
                "total": hw["signoff_gates_total"],
                "pass": hw["signoff_gates_pass"],
                "pending": hw["signoff_gates_pending"],
                "fail": hw["signoff_gates_fail"],
            },
            "hardware_claims": False,
            "release_ready": False,
            "baseline_register": {
                "path": REGISTER_REL,
                "sha256": baseline_out["files"][REGISTER_REL]["actual_sha256"],
                "historical_wave4_unmodified": True,
            },
            "owner_assembly_note": (
                "Copy id/status/summary/blockers/evidence/details from this object into an entry of "
                "analysis/release_gate/final/components.json (keeping the two evidence files and this file "
                "in the same evidence dir) and anchor exact bytes+sha256 for all three files in "
                "evidence_manifest.json and/or components.json.evidence_files. BLOCKED is the truthful status "
                "on the current tree: p33/p29 docs fixes and the p32 register rewrite are unmerged, main docs "
                "carry stale wave-4 claims, 0/12 console gates pass, and p30 remains claimed/unmerged with no "
                "report on branch. Do not upgrade to PASS without re-running this tool on a tree where those "
                "blockers are actually resolved."
            ),
        },
    }
    component_bytes = dump_json(component)

    doc = build_markdown(ev, register, baseline_out, summary, recon, component)
    return recon, component, doc


def md(text: Any) -> str:
    return str(text).replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def build_markdown(
    ev: Dict[str, Any],
    register: Dict[str, Any],
    baseline_out: Dict[str, Any],
    summary: Dict[str, Any],
    recon: Dict[str, Any],
    component: Dict[str, Any],
) -> str:
    counts = summary["items_by_disposition"]
    bcounts = summary["blockers_by_disposition"]
    hw = summary["hardware"]
    snap = ev["snapshot_utc"]
    L: List[str] = []
    L.append("# Wave-5 release-gap reconciliation (p85 S4, agent-11)")
    L.append("")
    L.append("> Generated deterministically by `tools/ps4/release_gate/reconcile_release_gaps_agent11.py`")
    L.append(f"> from `analysis/release_gaps.json`, `docs/RELEASE_GAPS.md`, `docs/ps4/release_signoff.md` and")
    L.append(f"> `analysis/release_gate/release_gaps_wave5_evidence_agent11.json` (snapshot `{snap}`).")
    L.append("> Do not edit by hand: update the evidence map and re-run the tool with `--write`.")
    L.append("")
    L.append("## 1. Scope, baseline and honesty rules")
    L.append("")
    L.append(f"- **Baseline:** the historical wave-4 (`q08`) register on `main` @ `{ev['origin_main']['head_sha']}`:")
    L.append("  15 subsystems, 66 placeholder/unknown items, 8 top blockers, 12 hardware sign-off gates all `PENDING`.")
    L.append("  `analysis/release_gaps.json` and `docs/RELEASE_GAPS.md` are **not modified** by this slice; the canonical")
    L.append("  wave-5 register rewrite belongs to p32 and the historical banner / docs reconciliation to p33.")
    L.append(f"- **Wave-5 evidence:** {len(ev['tasks'])} board-done task branches with pinned reports (bytes + SHA-256) and")
    L.append(f"  {len(ev['in_progress_tasks'])} claimed/in-progress tasks pinned at snapshot. **0 wave-5 branches are merged to `main`.**")
    L.append("- **Disposition rule:** `resolved_on_branch` means a task branch implements or recovers the mechanism; it does")
    L.append("  NOT mean merged, integrated into the PS4 ELF, built for PS4, or verified on console. `PENDING` is not a pass.")
    L.append("- **Verdict:** this reconciliation is an input to the final p85 release gate (`docs_claims` component) and to the")
    L.append("  p32 register rewrite. It is **not** a release sign-off: `release_ready=false`, 0/12 hardware gates PASS.")
    L.append("")
    L.append("## 2. Snapshot, baseline pins and hardware truth")
    L.append("")
    L.append(f"- Snapshot: `{snap}`; prepared on `{ev['prepared_by'].get('branch')}` from base main `{ev['origin_main']['head_sha']}`.")
    L.append(f"- Hardware: console reachable = `{str(hw['console_reachable']).lower()}`; sign-off gates = "
             f"**{hw['signoff_gates_pass']} PASS / {hw['signoff_gates_pending']} PENDING / {hw['signoff_gates_fail']} FAIL** of {hw['signoff_gates_total']}; "
             f"sign-off record complete = `{str(hw['signoff_record_complete']).lower()}`.")
    L.append("- Source for hardware truth: p31 (`agent-7/p31` @ `58e74e5`) 32,744 connection attempts / 0 endpoints; p36 recheck 0;")
    L.append("  p68 emulator attempts are host-only and never hardware evidence; p82 froze the 12-gate/48-marker contract.")
    L.append("")
    L.append("| Baseline file | Bytes | SHA-256 | Pin status |")
    L.append("| --- | ---: | --- | --- |")
    for path in BASELINE_FILES:
        f = baseline_out["files"].get(path, {})
        L.append(f"| `{path}` | {f.get('actual_bytes', '-')} | `{f.get('actual_sha256', '-')}` | "
                 f"{'match' if f.get('ok') else 'DRIFT'} |")
    L.append("")
    L.append("## 3. Disposition vocabulary and counts")
    L.append("")
    L.append("| Disposition | Meaning | Items | Top blockers |")
    L.append("| --- | --- | ---: | ---: |")
    for d in DISP_ORDER:
        L.append(f"| `{d}` | {md(DISP_MEANING[d])} | {counts.get(d, 0)} | {bcounts.get(d, 0)} |")
    L.append(f"| **total** | 15 subsystems / 66 items / 8 blockers | **{summary['items_total']}** | **{summary['top_blockers_total']}** |")
    L.append("")
    L.append("Items by disposition (IDs):")
    L.append("")
    for d in DISP_ORDER:
        ids = summary["items_by_disposition_ids"].get(d, [])
        L.append(f"- `{d}` ({len(ids)}): " + (", ".join(f"`{i}`" for i in ids) if ids else "none"))
    L.append("")
    L.append(f"Evidence task citations: {summary['done_tasks_cited']} of {summary['done_tasks_evidence']} done task reports are cited; "
             f"not cited ({len(summary['done_tasks_not_cited'])}): " +
             (", ".join(f"`{t}`" for t in summary["done_tasks_not_cited"]) if summary["done_tasks_not_cited"] else "none") + ".")
    L.append("")
    L.append("| Subsystem | Items | resolved_on_branch | partial | documented limitation | hardware_pending | still_open |")
    L.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for sub in ev["subsystems"]:
        c = summary["items_by_subsystem"][sub["id"]]
        L.append(f"| `{sub['id']}` | {len(sub['items'])} | {c['resolved_on_branch']} | "
                 f"{c['partially_addressed_on_branch']} | {c['verified_documented_limitation']} | "
                 f"{c['hardware_pending']} | {c['still_open']} |")
    L.append("")
    L.append("## 4. Release publication snapshot (p30) - not console evidence")
    L.append("")
    rs = ev["release_snapshot"]
    pkg_rel = next((r for r in rs["v2_releases"] if r["tag"] == "ps4-fake-pkg-v2.0"), {})
    bundle_rel = next((r for r in rs["v2_releases"] if r["tag"] == "bundle-uniform720-v2"), {})
    L.append(f"- GitHub release `ps4-fake-pkg-v2.0` (published `{pkg_rel.get('published_at')}`, target `{str(pkg_rel.get('target_commitish', ''))[:10]}`): "
             f"{pkg_rel.get('assets_uploaded_observed')}/{pkg_rel.get('assets_expected')} assets, {pkg_rel.get('total_bytes_observed')} B "
             f"(two PKG parts + five metadata files). Publication complete at snapshot: `{str(pkg_rel.get('publication_complete_observed')).lower()}`.")
    missing = bundle_rel.get("missing_assets", [])
    missing_txt = ", ".join(f"`{m['name']}` ({m['bytes']} B)" for m in missing if isinstance(m, dict))
    L.append(f"- GitHub release `bundle-uniform720-v2` (published `{bundle_rel.get('published_at')}`): "
             f"{bundle_rel.get('assets_uploaded_observed')}/{bundle_rel.get('assets_expected')} expected assets listed, "
             f"missing {missing_txt or 'none'}. Total bytes listed {bundle_rel.get('total_bytes_listed_observed')}; expected "
             f"{bundle_rel.get('expected_total_bytes_from_p30_reference_plus_metadata')} (payload + metadata). "
             f"Publication complete at snapshot: `{str(bundle_rel.get('publication_complete_observed')).lower()}`.")
    if bundle_rel.get("publication_history_observed_by_agent11"):
        L.append("- Bundle upload progression observed via the GitHub API: " + "; ".join(
            f"`{h['observed_utc']}` {h['assets_observed']} assets ({h['note']})"
            for h in bundle_rel["publication_history_observed_by_agent11"] if isinstance(h, dict)
        ) + ".")
    if bundle_rel.get("bytes_arithmetic_note"):
        L.append(f"- Arithmetic: {bundle_rel['bytes_arithmetic_note']}")
    L.append("- The GitHub release object's embedded `assets` array lagged/was capped at 100 entries during upload;")
    L.append("  authoritative asset enumeration used `assets_url` pagination (`per_page=100&page=1..2`).")
    art = rs["p30_local_final_artifacts_reported"]
    L.append(f"- p30 owner-reported local final full-mode PKG: `{art['pkg']['name']}` {art['pkg']['bytes']} B, sha256 `{art['pkg']['sha256']}`")
    L.append("  (2 parts: " + ", ".join(f"{p['name']} {p['bytes']} B `{p['sha256']}`" for p in art["parts"]) + ").")
    L.append(f"- Checks reported: {art['checks'].get('pkg_validate')}; extract {art['checks'].get('pkg_extract')}; "
             f"verify_p30_release {art['checks'].get('verify_p30_release')}. Source verified by agent-11: `false` - "
             "remote release assets were not re-downloaded/hash-verified here; local hashes are owner/branch-reported.")
    L.append("- Bundle-v2 metadata pins from `agent-4/p30` @ `744040a` (metadata totals: 2,681 entries, 10 packs, 85 loose entries;")
    L.append("  reference payload 2,563,189,791 B within 2,684,354,560 B budget):")
    L.append("")
    L.append("| Metadata file | Bytes | SHA-256 |")
    L.append("| --- | ---: | --- |")
    for name, m in sorted(rs["bundle_v2_metadata_on_p30_branch"].items()):
        L.append(f"| `analysis/bundle_v2/{name}` | {m['bytes']} | `{m['sha256']}` |")
    L.append("")
    L.append("## 5. Hardware truth and top blockers")
    L.append("")
    L.append("Top blockers from the wave-4 register with wave-5 dispositions:")
    L.append("")
    L.append("| Blocker | Disposition | Evidence tasks | Rationale |")
    L.append("| --- | --- | --- | --- |")
    for b in ev["top_blockers"]:
        L.append(f"| `{b['id']}` | `{b['disposition']}` | {', '.join('`' + t + '`' for t in b['evidence_tasks'])} | {md(b['rationale'])} |")
    L.append("")
    L.append("## 6. Still-open items (no wave-5 branch closes them)")
    L.append("")
    L.append("| ID | Subsystem | Evidence tasks | Rationale |")
    L.append("| --- | --- | --- | --- |")
    for sub in ev["subsystems"]:
        for it in sub["items"]:
            if it["disposition"] == "still_open":
                L.append(f"| `{it['id']}` | `{sub['id']}` | {', '.join('`' + t + '`' for t in it['evidence_tasks'])} | {md(it['rationale'])} |")
    L.append("")
    L.append("## 7. Hardware-pending items (host/branch work exists, console evidence required)")
    L.append("")
    L.append("| ID | Subsystem | Evidence tasks | Rationale |")
    L.append("| --- | --- | --- | --- |")
    for sub in ev["subsystems"]:
        for it in sub["items"]:
            if it["disposition"] == "hardware_pending":
                L.append(f"| `{it['id']}` | `{sub['id']}` | {', '.join('`' + t + '`' for t in it['evidence_tasks'])} | {md(it['rationale'])} |")
    L.append("")
    L.append("## 8. Per-subsystem reconciliation (all 66 items)")
    L.append("")
    reg_names = {s["id"]: s.get("name", "") for s in register.get("subsystems", []) if isinstance(s, dict)}
    for sub in ev["subsystems"]:
        c = summary["items_by_subsystem"][sub["id"]]
        L.append(f"### `{sub['id']}` - {reg_names.get(sub['id'], '')}")
        L.append("")
        L.append(sub["wave5_summary"])
        L.append("")
        L.append(f"Evidence tasks: {', '.join('`' + t + '`' for t in sub['evidence_tasks'])}. Counts: "
                 + ", ".join(f"`{d}`={c[d]}" for d in DISP_ORDER) + ".")
        L.append("")
        L.append("| ID | Register kind | Disposition | Wave-5 evidence | Rationale |")
        L.append("| --- | --- | --- | --- | --- |")
        kinds = {
            it["id"]: it.get("kind", "unknown")
            for s in register.get("subsystems", []) if isinstance(s, dict)
            for it in s.get("placeholders_unknowns", []) if isinstance(it, dict)
        }
        for it in sub["items"]:
            L.append(f"| `{it['id']}` | `{kinds.get(it['id'], 'unknown')}` | `{it['disposition']}` | "
                     f"{', '.join('`' + t + '`' for t in it['evidence_tasks'])} | {md(it['rationale'])} |")
        L.append("")
    L.append("## 9. Release-gate inputs (`docs_claims` component)")
    L.append("")
    L.append(f"- Component-shaped evidence: `{OUT_COMPONENT_REL}` (`schema {SCHEMA_COMPONENT}`).")
    L.append(f"- Recommended/honest component status: **`{component['status']}`**.")
    L.append(f"- `release_ready`: `false`; `hardware_signed_off`: `false`; console gates "
             f"{hw['signoff_gates_pass']} PASS / {hw['signoff_gates_pending']} PENDING / {hw['signoff_gates_fail']} FAIL.")
    L.append("- Expected `release_gate.py` result if the owner assembles `components.json` with this component unchanged:")
    L.append(f"  **`{recon['verdict_inputs']['expected_release_gate_status']}`** exit `{recon['verdict_inputs']['expected_release_gate_exit_code_if_assembled_truthfully']}`. "
             f"{recon['verdict_inputs']['why_not_pending_console']}")
    L.append("- Blockers attached to the component:")
    for b in component["blockers"]:
        L.append(f"  - {b}")
    L.append("- Component evidence hashes:")
    for e in component["evidence"]:
        L.append(f"  - `{e['path']}` sha256 `{e['sha256']}`")
    L.append("- Owner assembly: copy `id`/`status`/`summary`/`blockers`/`evidence`/`details` from")
    L.append(f"  `{OUT_COMPONENT_REL}` into `analysis/release_gate/final/components.json`, place the three JSON files")
    L.append("  (`release_gaps_wave5_evidence_agent11.json`, `release_gaps_wave5_agent11.json`, `docs_claims_agent11.json`)")
    L.append("  in the evidence dir and anchor their exact bytes + SHA-256 in `evidence_manifest.json` and/or")
    L.append("  `components.json.evidence_files`. Do not upgrade the status without re-running the tool on the merged tree.")
    L.append("")
    L.append("## 10. Reproduce / verify")
    L.append("")
    L.append("```powershell")
    L.append("python tools/ps4/release_gate/reconcile_release_gaps_agent11.py --check")
    L.append("python tools/ps4/release_gate/reconcile_release_gaps_agent11.py --verify-git --check")
    L.append("python tools/ps4/release_gate/test_reconcile_release_gaps_agent11.py")
    L.append("python tools/ci/check_release_gaps.py --root .")
    L.append("```")
    L.append("")
    L.append("Next steps: p32 folds these dispositions into `analysis/release_gaps_wave5.json` and the canonical")
    L.append("`docs/RELEASE_GAPS.md`; agent-2 assembles `analysis/release_gate/final/components.json`; after branches are")
    L.append("merged (and rebuilt/re-tested) refresh `release_gaps_wave5_evidence_agent11.json` (new snapshot, baseline pins")
    L.append("and task heads) and re-run `--write --check --verify-git`.")
    L.append("")
    return "\n".join(L)


def expected_outputs(root: Path, errors: Errors) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]], Optional[str], Optional[Dict[str, Any]]]:
    ev = read_json(root / EVIDENCE_MAP_REL, errors, "evidence")
    if ev is None:
        return None, None, None, None
    baseline_out, register, signoff_parse = validate_baseline(root, ev, errors)
    citation = validate_evidence_map(root, ev, register, signoff_parse, errors)
    if errors:
        return None, None, None, None
    summary = compute_summary(ev, register, signoff_parse, citation)
    recon, component, doc = build_outputs(root, ev, register, signoff_parse, baseline_out, citation, summary)
    return recon, component, doc, {"ev": ev, "summary": summary, "baseline": baseline_out}


def git_cmd(root: Path, args: List[str]) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root)] + args, capture_output=True)


def verify_git_pins(root: Path, out: Dict[str, Any], errors: Errors) -> Dict[str, Any]:
    """Verify task branch heads/report hashes and p30 metadata pins against origin."""
    ev = out["ev"]
    res: Dict[str, Any] = {}
    ls = git_cmd(root, ["ls-remote", "--heads", "origin"])
    if ls.returncode != 0:
        errors.add(f"git: ls-remote failed: {ls.stderr.decode('utf-8', 'replace').strip()[:200]}")
        return res
    remote: Dict[str, str] = {}
    for line in ls.stdout.decode("utf-8", "replace").splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].startswith("refs/heads/"):
            remote[parts[1][len("refs/heads/"):]] = parts[0]

    def object_exists(sha: str) -> bool:
        return git_cmd(root, ["cat-file", "-e", sha + "^{commit}"]).returncode == 0

    def ensure_branch(branch: str) -> bool:
        if branch in remote:
            sha = remote[branch]
            if not object_exists(sha):
                git_cmd(root, ["fetch", "-q", "--no-tags", "origin",
                               f"+refs/heads/{branch}:refs/remotes/origin/{branch}"])
            return object_exists(sha)
        return False

    def ancestor(anc: str, desc: str) -> bool:
        return git_cmd(root, ["merge-base", "--is-ancestor", anc, desc]).returncode == 0

    # --- done tasks
    done_stats = Counter()
    done_failures: List[Dict[str, str]] = []
    for tid in sorted(ev["tasks"]):
        t = ev["tasks"][tid]
        branch, pin, rpath = t["branch"], t["head_sha"], t["report_path"]
        if branch not in remote:
            done_failures.append({"task": tid, "error": f"branch {branch} missing on origin"})
            continue
        ensure_branch(branch)
        if not object_exists(pin):
            done_failures.append({"task": tid, "error": f"pinned commit {pin} not found locally/on origin"})
            continue
        rhead = remote[branch]
        if rhead == pin:
            rel = "at_pinned_head"
        elif ensure_branch(branch) and object_exists(rhead) and ancestor(pin, rhead):
            rel = "branch_advanced_pin_ancestor"
        else:
            done_failures.append({"task": tid, "error": f"pinned commit {pin} is not reachable from origin/{branch} head {rhead}"})
            continue
        r = git_cmd(root, ["cat-file", "-p", f"{pin}:{rpath}"])
        if r.returncode != 0:
            done_failures.append({"task": tid, "error": f"report {rpath} missing at pinned commit"})
            continue
        actual_bytes = len(r.stdout)
        actual_sha = sha256_bytes(r.stdout)
        if actual_bytes != t["report_bytes"] or actual_sha != t["report_sha256"]:
            done_failures.append({
                "task": tid,
                "error": f"report hash mismatch: pinned {t['report_bytes']}B/{t['report_sha256'][:16]}, actual {actual_bytes}B/{actual_sha[:16]}",
            })
            continue
        done_stats[rel] += 1
    for f in done_failures:
        errors.add(f"git: task {f['task']}: {f['error']}")
    res["done_tasks"] = {
        "pinned": len(ev["tasks"]),
        "verified": sum(done_stats.values()),
        "failed": len(done_failures),
        "at_pinned_head": done_stats.get("at_pinned_head", 0),
        "branch_advanced_pin_ancestor": done_stats.get("branch_advanced_pin_ancestor", 0),
        "failures": done_failures,
    }

    # --- in-progress tasks
    inprog_out: Dict[str, Any] = {}
    for tid in sorted(ev["in_progress_tasks"]):
        t = ev["in_progress_tasks"][tid]
        branch, pin = t.get("branch"), t.get("head_sha")
        if pin is None:
            entry: Dict[str, Any] = {"pinned": None, "remote_head": None, "relation": "not_pinned_no_owner_branch_at_snapshot"}
            if tid == "p32":
                owner_branch = remote.get("agent-51/p32")
                entry["agent-51/p32_present_on_origin"] = owner_branch is not None
                entry["agent-51/p32_head"] = owner_branch
                hel = remote.get("agent-30/help-p32")
                entry["agent-30/help-p32_head"] = hel
            inprog_out[tid] = entry
            continue
        if branch not in remote:
            errors.add(f"git: in-progress task {tid}: branch {branch} missing on origin")
            inprog_out[tid] = {"pinned": pin, "remote_head": None, "relation": "branch_missing"}
            continue
        rhead = remote[branch]
        if not object_exists(pin):
            git_cmd(root, ["fetch", "-q", "--no-tags", "origin",
                           f"+refs/heads/{branch}:refs/remotes/origin/{branch}"])
        if not object_exists(pin):
            errors.add(f"git: in-progress task {tid}: pinned commit {pin} not found on origin branch {branch}")
            inprog_out[tid] = {"pinned": pin, "remote_head": rhead, "relation": "pinned_commit_missing"}
            continue
        if rhead == pin:
            rel = "at_pinned_head"
        elif ensure_branch(branch) and object_exists(rhead) and ancestor(pin, rhead):
            rel = "branch_advanced_pin_ancestor"
        else:
            errors.add(f"git: in-progress task {tid}: pinned {pin} not reachable from origin/{branch} head {rhead}")
            rel = "pin_not_ancestor"
        inprog_out[tid] = {"pinned": pin, "remote_head": rhead, "relation": rel}
    res["in_progress_tasks"] = inprog_out

    # --- p30 bundle metadata pins
    p30_head = ev["in_progress_tasks"]["p30"].get("head_sha")
    meta = ev.get("release_snapshot", {}).get("bundle_v2_metadata_on_p30_branch", {})
    meta_out: Dict[str, Any] = {}
    if object_exists(str(p30_head)):
        for name, pin in sorted(meta.items()):
            r = git_cmd(root, ["cat-file", "-p", f"{p30_head}:analysis/bundle_v2/{name}"])
            if r.returncode != 0:
                errors.add(f"git: p30 metadata analysis/bundle_v2/{name} missing at {p30_head}")
                meta_out[name] = {"ok": False, "error": "missing"}
                continue
            ok = len(r.stdout) == pin.get("bytes") and sha256_bytes(r.stdout) == pin.get("sha256")
            if not ok:
                errors.add(f"git: p30 metadata analysis/bundle_v2/{name} bytes/sha mismatch at {p30_head}")
            meta_out[name] = {
                "ok": ok,
                "bytes": len(r.stdout),
                "sha256": sha256_bytes(r.stdout),
            }
    else:
        errors.add(f"git: p30 pinned commit {p30_head} not available locally; cannot verify bundle-v2 metadata")
    res["p30_bundle_v2_metadata"] = meta_out
    res["ok"] = not errors
    return res


def print_summary(mode: str, out: Dict[str, Any], git_res: Optional[Dict[str, Any]] = None) -> None:
    s = out["summary"]
    d = s["items_by_disposition"]
    print(f"reconcile_release_gaps_agent11: {mode} snapshot={out['ev']['snapshot_utc']} "
          f"items={s['items_total']} blockers={s['top_blockers_total']}")
    print("  items_by_disposition: " + ", ".join(f"{k}={d[k]}" for k in DISP_ORDER))
    bd = s["blockers_by_disposition"]
    print("  blockers_by_disposition: " + ", ".join(f"{k}={bd[k]}" for k in DISP_ORDER))
    hw = s["hardware"]
    print(f"  hardware: console_reachable={hw['console_reachable']} gates={hw['signoff_gates_pass']} PASS / "
          f"{hw['signoff_gates_pending']} PENDING / {hw['signoff_gates_fail']} FAIL record_complete={hw['signoff_record_complete']}")
    print(f"  evidence_tasks: done={s['done_tasks_evidence']} (cited={s['done_tasks_cited']}), "
          f"claimed={s['claimed_tasks']}")
    if git_res is not None:
        dt = git_res.get("done_tasks", {})
        print(f"  git: done_tasks verified={dt.get('verified')}/{dt.get('pinned')} "
              f"(at_head={dt.get('at_pinned_head')}, advanced_ancestor={dt.get('branch_advanced_pin_ancestor')}, "
              f"failed={dt.get('failed')}); in_progress=" +
              ", ".join(f"{k}:{v.get('relation')}" for k, v in sorted(git_res.get("in_progress_tasks", {}).items())))
        mo = git_res.get("p30_bundle_v2_metadata", {})
        print(f"  git: p30 bundle_v2 metadata verified={sum(1 for v in mo.values() if v.get('ok'))}/{len(mo)}")
    print(f"  verdict_inputs: release_ready=false docs_claims_status=BLOCKED "
          f"expected_release_gate=BLOCKED/exit2")


def find_root(arg_root: Optional[str]) -> Path:
    if arg_root:
        return Path(arg_root).resolve()
    return Path(__file__).resolve().parents[3]


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Reconcile wave-4 release gaps against wave-5 evidence (p85 S4, agent-11)")
    ap.add_argument("--root", default=None, help="repo root (default: derived from this script)")
    ap.add_argument("--write", action="store_true", help="validate then write JSON outputs + human doc")
    ap.add_argument("--check", action="store_true", help="verify on-disk outputs are byte-identical to recomputation")
    ap.add_argument("--verify-git", action="store_true", help="verify branch/report/metadata pins against origin")
    ap.add_argument("--json", action="store_true", help="print machine-readable summary JSON")
    args = ap.parse_args(argv)
    if args.write and args.check:
        ap.error("--write and --check are mutually exclusive")
    root = find_root(args.root)

    errors = Errors()
    recon, component, doc, out = expected_outputs(root, errors)
    if errors:
        print(f"reconcile_release_gaps_agent11: FAIL ({len(errors.items)} error(s))", file=sys.stderr)
        for e in errors.items:
            print("  ERROR: " + e, file=sys.stderr)
        return 1
    assert recon is not None and component is not None and doc is not None and out is not None

    if args.write:
        out_paths = {
            root / OUT_RECON_REL: dump_json(recon),
            root / OUT_COMPONENT_REL: dump_json(component),
            root / OUT_DOC_REL: doc.encode("utf-8"),
        }
        for path, data in out_paths.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            print(f"wrote {path.relative_to(root).as_posix()} bytes={len(data)} sha256={sha256_bytes(data)}")
        print_summary("WROTE", out)
        return 0

    git_res = None
    if args.verify_git:
        git_res = verify_git_pins(root, out, errors)
        if errors:
            print(f"reconcile_release_gaps_agent11: FAIL ({len(errors.items)} git pin error(s))", file=sys.stderr)
            for e in errors.items:
                print("  ERROR: " + e, file=sys.stderr)
            return 1

    if args.check:
        expected_files = {
            OUT_RECON_REL: dump_json(recon),
            OUT_COMPONENT_REL: dump_json(component),
            OUT_DOC_REL: doc.encode("utf-8"),
        }
        for rel, data in expected_files.items():
            path = root / rel
            if not path.is_file():
                errors.add(f"output missing: {rel}")
                continue
            actual = path.read_bytes()
            if actual != data:
                errors.add(f"output drift: {rel} bytes={len(actual)} expected={len(data)} "
                           f"sha256={sha256_bytes(actual)} expected_sha256={sha256_bytes(data)}")
        if errors:
            print(f"reconcile_release_gaps_agent11: FAIL ({len(errors.items)} error(s))", file=sys.stderr)
            for e in errors.items:
                print("  ERROR: " + e, file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps({
                "ok": True,
                "snapshot_utc": out["ev"]["snapshot_utc"],
                "summary": out["summary"],
                "outputs": {rel: {"bytes": len(data), "sha256": sha256_bytes(data)}
                            for rel, data in expected_files.items()},
                "git": git_res,
            }, indent=2, sort_keys=True))
        else:
            print_summary("OK", out, git_res)
        return 0

    if args.json:
        print(json.dumps({
            "ok": True,
            "snapshot_utc": out["ev"]["snapshot_utc"],
            "summary": out["summary"],
            "git": git_res,
        }, indent=2, sort_keys=True))
    else:
        print_summary("OK", out, git_res)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
