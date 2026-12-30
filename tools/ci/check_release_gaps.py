#!/usr/bin/env python3
"""Validate the q08 release gap register, docs and acceptance checklist.

Checks (standard library only, offline):

  * analysis/release_gaps.json parses and has the expected snapshot schema
    (`dgps4.release-gaps/1`), all 15 required subsystem IDs, valid statuses,
    honest status counts, placeholder/unknown counts by kind, and unique IDs;
  * artifact byte sizes and SHA-256 hashes, bundle arithmetic, and every
    evidence path referenced by the JSON exist in the repository tree;
  * the hardware acceptance checklist has the 4 preconditions and the 12
    ordered gates matching docs/ps4/release_signoff.md, all PENDING;
  * docs/RELEASE_GAPS.md exists, covers every subsystem and placeholder ID,
    mentions every gate/precondition ID, and every relative Markdown link
    resolves in the tree;
  * reports/tasks/q08.md exists, is at least 900 bytes, contains the required
    headings and has no unchecked `- [ ]` items.

The checker is a consistency/evidence-integrity check only: it cannot and does
not certify console behaviour. Exit 0 on PASS, 1 on FAIL, 2 on usage error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

SCHEMA = "dgps4.release-gaps/1"
TASK = "q08"

EXPECTED_SUBSYSTEMS = [
    "boot_title",
    "localization_fonts",
    "audio",
    "video",
    "ui_screens",
    "gameplay_rules",
    "search",
    "scoring_result",
    "fam_tricks",
    "eventscript_flows",
    "saves_settings",
    "input",
    "renderer",
    "packaging",
    "telemetry",
]
EXPECTED_STATUSES = [
    "implemented+host-tested",
    "implemented+pending hardware",
    "partial",
    "missing",
]
EXPECTED_KINDS = [
    "placeholder",
    "unknown",
    "assumption",
    "unwired",
    "limitation",
    "missing",
    "drift",
]
EXPECTED_GATES = [
    ("boot", "boot"),
    ("gnm_firstlight", "gnm_firstlight"),
    ("ui_2d", "ui_2d"),
    ("audio", "audio"),
    ("video", "video"),
    ("pad", "pad"),
    ("saves", "saves"),
    ("telemetry_fatal", "telemetry_fatal"),
    ("console_commands", "console_commands"),
    ("cleanup", "cleanup"),
    ("evidence_manifest", None),
    ("workflow_evaluation", None),
]
REQUIRED_REPORT_HEADINGS = [
    "## Summary",
    "## Findings",
    "## Changes",
    "## Verification",
    "## Handoff / Next steps",
]
UNCHECKED_RE = re.compile(r"(?m)^\s*-\s*\[ \]\s+")
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
SIGNOFF_ROW_RE = re.compile(
    r"^\|\s*(\d+)\s*\|\s*(.*?)\s*\|\s*(PENDING|PASS|FAIL)\s*\|"
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


class Checker:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.errors: List[str] = []
        self.passed = 0
        self.failed = 0
        self.stats: Dict[str, int] = {}

    def begin(self, name: str) -> None:
        self._current = name
        self._current_errors: List[str] = []

    def fail(self, message: str) -> None:
        self._current_errors.append(message)
        self.errors.append(f"{self._current}: {message}")

    def end(self) -> None:
        if self._current_errors:
            self.failed += 1
            print(f"[FAIL] {self._current}")
            for message in self._current_errors:
                print(f"       - {message}")
        else:
            self.passed += 1
            print(f"[OK]   {self._current}")

    def require(self, condition: bool, message: str) -> bool:
        if not condition:
            self.fail(message)
        return condition

    def path_exists(self, rel: str) -> bool:
        if not nonempty_str(rel):
            self.fail("empty evidence path")
            return False
        if "\\" in rel or rel.startswith("/") or ".." in Path(rel).parts:
            self.fail(f"evidence path must be a clean repo-relative path: {rel!r}")
            return False
        target = self.root / rel
        if not target.exists():
            self.fail(f"evidence path missing: {rel}")
            return False
        return True


def check_json(c: Checker, data: Dict[str, Any]) -> None:
    c.begin("json-schema-and-subsystems")
    c.require(isinstance(data, dict), "root must be an object")
    if not isinstance(data, dict):
        c.end()
        return
    c.require(data.get("schema") == SCHEMA, f"schema must be {SCHEMA!r}")
    c.require(data.get("task") == TASK, f"task must be {TASK!r}")
    c.require(nonempty_str(data.get("generated_utc")), "generated_utc missing")
    snapshot = data.get("snapshot")
    c.require(isinstance(snapshot, dict), "snapshot missing")
    if isinstance(snapshot, dict):
        for key in ("audit_date", "base_commit", "base_branch", "deliverable_branch",
                    "original_build", "notes"):
            c.require(key in snapshot, f"snapshot.{key} missing")
        c.require(nonempty_str(snapshot.get("base_commit")), "snapshot.base_commit empty")
        board = snapshot.get("board")
        if c.require(isinstance(board, dict), "snapshot.board missing"):
            assert isinstance(board, dict)
            total = board.get("total")
            done = board.get("done")
            claimed = board.get("claimed")
            open_count = board.get("open")
            c.require(all(is_int(x) for x in (total, done, claimed, open_count)),
                      "board counts must be integers")
            if all(is_int(x) for x in (total, done, claimed, open_count)):
                c.require(total == done + claimed + open_count,
                          f"board totals inconsistent: {done}+{claimed}+{open_count} != {total}")
            claimed_tasks = board.get("claimed_tasks")
            c.require(isinstance(claimed_tasks, list) and len(claimed_tasks) == claimed,
                      "board.claimed_tasks length must equal claimed count")
        for key in ("task_reports_on_main", "task_reports_after_q08",
                    "committed_asset_fragments"):
            c.require(is_int(snapshot.get(key)) and snapshot[key] >= 0,
                      f"snapshot.{key} must be a non-negative integer")
        c.require(isinstance(snapshot.get("notes"), list) and snapshot.get("notes"),
                  "snapshot.notes must be a non-empty list")

    vocabulary = data.get("status_vocabulary")
    if c.require(isinstance(vocabulary, dict), "status_vocabulary missing"):
        assert isinstance(vocabulary, dict)
        c.require(list(vocabulary.keys()) == EXPECTED_STATUSES,
                  f"status_vocabulary keys must be {EXPECTED_STATUSES}")
        for key in EXPECTED_STATUSES:
            c.require(nonempty_str(vocabulary.get(key)), f"status_vocabulary.{key} empty")

    backend = data.get("bundle_snapshot")
    if c.require(isinstance(backend, dict), "bundle_snapshot missing"):
        assert isinstance(backend, dict)
        numbers = {}
        for key in ("payload_bytes", "budget_bytes", "headroom_bytes", "pack_bytes",
                    "loose_bytes", "largest_pack", "action_variant"):
            c.require(key in backend, f"bundle_snapshot.{key} missing")
        for key in ("payload_bytes", "budget_bytes", "headroom_bytes", "pack_bytes",
                    "loose_bytes"):
            if is_int(backend.get(key)):
                numbers[key] = backend[key]
            else:
                c.fail(f"bundle_snapshot.{key} must be an integer")
        if len(numbers) == 5:
            c.require(numbers["pack_bytes"] + numbers["loose_bytes"] == numbers["payload_bytes"],
                      "bundle_snapshot pack_bytes + loose_bytes != payload_bytes")
            c.require(numbers["budget_bytes"] - numbers["payload_bytes"] == numbers["headroom_bytes"],
                      "bundle_snapshot budget_bytes - payload_bytes != headroom_bytes")
        action = backend.get("action_variant")
        if isinstance(action, dict):
            for key in ("raw_video_bytes", "projected_total_bytes", "over_budget_bytes"):
                c.require(is_int(action.get(key)), f"bundle_snapshot.action_variant.{key} invalid")
            if all(is_int(action.get(k)) for k in ("projected_total_bytes", "over_budget_bytes")):
                c.require(action["projected_total_bytes"] - numbers.get("budget_bytes", 0)
                          == action["over_budget_bytes"],
                          "action_variant over_budget_bytes arithmetic mismatch")
        else:
            c.fail("bundle_snapshot.action_variant must be an object")
        largest = backend.get("largest_pack")
        c.require(isinstance(largest, dict) and nonempty_str(largest.get("name"))
                  and is_int(largest.get("bytes")), "bundle_snapshot.largest_pack invalid")
        refs = backend.get("references")
        if c.require(isinstance(refs, list) and refs, "bundle_snapshot.references empty"):
            for ref in refs:
                c.path_exists(ref)

    subsystems = data.get("subsystems")
    if not c.require(isinstance(subsystems, list), "subsystems missing"):
        c.end()
        return
    ids = [s.get("id") for s in subsystems if isinstance(s, dict)]
    c.require(len(subsystems) == len(EXPECTED_SUBSYSTEMS),
              f"expected {len(EXPECTED_SUBSYSTEMS)} subsystems, found {len(subsystems)}")
    c.require(ids == EXPECTED_SUBSYSTEMS,
              f"subsystem IDs/order mismatch: {ids}")
    actual_status = {s: 0 for s in EXPECTED_STATUSES}
    actual_kind = {k: 0 for k in EXPECTED_KINDS}
    ph_ids: List[str] = []
    for sub in subsystems:
        if not isinstance(sub, dict):
            c.fail("subsystem entry is not an object")
            continue
        sid = sub.get("id", "?")
        c.require(nonempty_str(sub.get("name")), f"{sid}: name missing")
        status = sub.get("status")
        if status in actual_status:
            actual_status[status] += 1
        else:
            c.fail(f"{sid}: invalid status {status!r}")
        c.require(nonempty_str(sub.get("summary")), f"{sid}: summary missing")
        for key in ("evidence", "host_verified", "remaining_acceptance_checks",
                    "placeholders_unknowns"):
            c.require(isinstance(sub.get(key), list) and len(sub[key]) > 0,
                      f"{sid}: {key} must be a non-empty list")
        evidence = sub.get("evidence") if isinstance(sub.get("evidence"), list) else []
        for rel in evidence:
            c.path_exists(rel)
        for entry in sub.get("host_verified", []) if isinstance(sub.get("host_verified"), list) else []:
            c.require(nonempty_str(entry), f"{sid}: empty host_verified entry")
        for entry in sub.get("remaining_acceptance_checks", []) \
                if isinstance(sub.get("remaining_acceptance_checks"), list) else []:
            c.require(nonempty_str(entry), f"{sid}: empty remaining acceptance check")
        phs = sub.get("placeholders_unknowns")
        if not c.require(isinstance(phs, list), f"{sid}: placeholders_unknowns not a list"):
            continue
        local_ids: List[str] = []
        for ph in phs:
            if not isinstance(ph, dict):
                c.fail(f"{sid}: placeholder entry is not an object")
                continue
            pid = ph.get("id")
            kind = ph.get("kind")
            c.require(nonempty_str(pid), f"{sid}: placeholder id missing")
            if nonempty_str(pid):
                local_ids.append(pid)
                ph_ids.append(pid)
            if kind in actual_kind:
                actual_kind[kind] += 1
            else:
                c.fail(f"{sid}: invalid placeholder kind {kind!r}")
            c.require(nonempty_str(ph.get("item")), f"{sid}: placeholder item missing")
            c.path_exists(ph.get("evidence"))
        c.require(len(local_ids) == len(set(local_ids)),
                  f"{sid}: duplicate placeholder IDs within subsystem")
    c.require(len(ph_ids) == len(set(ph_ids)), "placeholder IDs must be globally unique")
    c.require(len(ph_ids) == 66, f"expected 66 placeholder/unknown records, found {len(ph_ids)}")

    counts = data.get("counts")
    if c.require(isinstance(counts, dict), "counts missing"):
        assert isinstance(counts, dict)
        c.require(counts.get("subsystems_total") == len(EXPECTED_SUBSYSTEMS),
                  "counts.subsystems_total != 15")
        by_status = counts.get("by_status")
        if c.require(isinstance(by_status, dict), "counts.by_status missing"):
            assert isinstance(by_status, dict)
            c.require(list(by_status.keys()) == EXPECTED_STATUSES,
                      "counts.by_status keys mismatch")
            for key in EXPECTED_STATUSES:
                c.require(by_status.get(key) == actual_status[key],
                          f"counts.by_status.{key}: declared {by_status.get(key)}, actual {actual_status[key]}")
        c.require(counts.get("placeholder_unknowns_total") == len(ph_ids),
                  f"counts.placeholder_unknowns_total != {len(ph_ids)}")
        kind_counts = counts.get("placeholder_unknowns_by_kind")
        if c.require(isinstance(kind_counts, dict), "counts.placeholder_unknowns_by_kind missing"):
            assert isinstance(kind_counts, dict)
            c.require(set(kind_counts.keys()) == set(EXPECTED_KINDS),
                      "placeholder_unknowns_by_kind keys mismatch")
            for kind in EXPECTED_KINDS:
                c.require(kind_counts.get(kind) == actual_kind[kind],
                          f"kind count {kind}: declared {kind_counts.get(kind)}, actual {actual_kind[kind]}")
            c.require(sum(kind_counts.values()) == len(ph_ids),
                      "placeholder_unknowns_by_kind sum != total")
        c.require(counts.get("hardware_signoff_gates_total") == 12,
                  "counts.hardware_signoff_gates_total != 12")
        c.require(counts.get("hardware_signoff_gates_pass") == 0,
                  "counts.hardware_signoff_gates_pass must be 0 (no hardware run)")
        c.require(counts.get("hardware_signoff_gates_pending") == 12,
                  "counts.hardware_signoff_gates_pending != 12")
        c.require(counts.get("device_evaluator_subsystems_total") == 10,
                  "counts.device_evaluator_subsystems_total != 10")
        c.require(counts.get("device_evaluator_subsystems_pass") == 0,
                  "counts.device_evaluator_subsystems_pass must be 0")
        c.require(counts.get("device_evaluator_subsystems_pending") == 10,
                  "counts.device_evaluator_subsystems_pending != 10")

    blockers = data.get("top_blockers")
    if c.require(isinstance(blockers, list) and blockers, "top_blockers must be non-empty"):
        seen_blockers = set()
        for index, blocker in enumerate(blockers, 1):
            if not isinstance(blocker, dict):
                c.fail("top_blockers entry is not an object")
                continue
            bid = blocker.get("id")
            c.require(nonempty_str(bid) and bid not in seen_blockers,
                      f"blocker id missing/duplicate: {bid!r}")
            if nonempty_str(bid):
                seen_blockers.add(bid)
            c.require(blocker.get("rank") == index,
                      f"blocker {bid}: rank should be {index}")
            for key in ("summary", "impact", "unblock"):
                c.require(nonempty_str(blocker.get(key)), f"blocker {bid}: {key} missing")
            ev = blocker.get("evidence")
            if c.require(isinstance(ev, list) and ev, f"blocker {bid}: evidence empty"):
                for rel in ev:
                    c.path_exists(rel)

    c.stats = {
        "subsystems": len(subsystems),
        "gates": counts.get("hardware_signoff_gates_total", 0) if isinstance(counts, dict) else 0,
        "placeholders_unknowns": len(ph_ids),
        "artifacts": len(data.get("artifacts", [])) if isinstance(data.get("artifacts"), list) else 0,
        "blockers": len(blockers) if isinstance(blockers, list) else 0,
    }
    c.end()


def check_artifacts(c: Checker, data: Dict[str, Any]) -> None:
    c.begin("artifacts-and-hashes")
    artifacts = data.get("artifacts")
    if not c.require(isinstance(artifacts, list) and artifacts, "artifacts missing"):
        c.end()
        return
    seen = set()
    for art in artifacts:
        if not isinstance(art, dict):
            c.fail("artifact entry is not an object")
            continue
        rel = art.get("path")
        if not c.path_exists(rel):
            continue
        if rel in seen:
            c.fail(f"duplicate artifact path: {rel}")
        seen.add(rel)
        if not c.require(is_int(art.get("bytes")), f"{rel}: bytes invalid"):
            continue
        size = (c.root / rel).stat().st_size
        c.require(size == art["bytes"],
                  f"{rel}: size {size} != declared {art['bytes']}")
        digest = sha256_file(c.root / rel)
        c.require(digest == art.get("sha256"),
                  f"{rel}: sha256 {digest} != declared {art.get('sha256')}")
    c.end()


def check_checklist(c: Checker, data: Dict[str, Any]) -> None:
    c.begin("hardware-acceptance-checklist")
    cl = data.get("hardware_acceptance_checklist")
    if not c.require(isinstance(cl, dict), "hardware_acceptance_checklist missing"):
        c.end()
        return
    for key in ("reference", "runbook", "checklist_template"):
        c.path_exists(cl.get(key))
    c.path_exists("scripts/ps4/device/device_run.py")

    preconditions = cl.get("preconditions")
    if c.require(isinstance(preconditions, list) and len(preconditions) == 4,
                 "expected 4 preconditions"):
        seen = set()
        for pre in preconditions:
            if not isinstance(pre, dict):
                c.fail("precondition entry is not an object")
                continue
            pid = pre.get("id")
            c.require(nonempty_str(pid) and pid not in seen,
                      f"precondition id missing/duplicate: {pid!r}")
            if nonempty_str(pid):
                seen.add(pid)
            c.require(pre.get("status") == "PENDING", f"{pid}: status must be PENDING")
            for key in ("item", "command", "pass_criteria"):
                c.require(nonempty_str(pre.get(key)), f"{pid}: {key} missing")

    gates = cl.get("gates")
    if not c.require(isinstance(gates, list) and len(gates) == len(EXPECTED_GATES),
                     f"expected {len(EXPECTED_GATES)} gates"):
        c.end()
        return
    for index, (gate, expected) in enumerate(zip(gates, EXPECTED_GATES), 1):
        if not isinstance(gate, dict):
            c.fail(f"gate {index}: not an object")
            continue
        exp_id, exp_subsystem = expected
        c.require(gate.get("order") == index, f"gate {index}: order mismatch")
        c.require(gate.get("id") == exp_id, f"gate {index}: expected id {exp_id!r}, got {gate.get('id')!r}")
        c.require(gate.get("status") == "PENDING",
                  f"gate {exp_id}: snapshot status must be PENDING")
        c.require(gate.get("device_subsystem") == exp_subsystem,
                  f"gate {exp_id}: device_subsystem must be {exp_subsystem!r}")
        for key in ("gate", "required_evidence", "pass_criteria"):
            c.require(nonempty_str(gate.get(key)), f"gate {exp_id}: {key} missing")
        commands = gate.get("commands")
        c.require(isinstance(commands, list) and commands
                  and all(nonempty_str(cmd) for cmd in commands),
                  f"gate {exp_id}: commands must be a non-empty list of strings")

    signoff_path = c.root / "docs/ps4/release_signoff.md"
    if c.require(signoff_path.exists(), "docs/ps4/release_signoff.md missing"):
        rows: List[Tuple[int, str, str]] = []
        for line in signoff_path.read_text(encoding="utf-8").splitlines():
            match = SIGNOFF_ROW_RE.match(line)
            if match:
                rows.append((int(match.group(1)), match.group(2), match.group(3)))
        c.require(len(rows) == 12, f"release_signoff.md: expected 12 gate rows, found {len(rows)}")
        c.require([r[0] for r in rows] == list(range(1, 13)),
                  "release_signoff.md: gate row numbers must be 1..12")
        for gate, (order, gate_col, status) in zip(gates, rows):
            c.require(status == "PENDING",
                      f"release_signoff.md row {order}: expected PENDING, found {status}")
            c.require(gate["gate"] in gate_col,
                      f"release_signoff.md row {order}: gate name {gate['gate']!r} not found")
            if gate["device_subsystem"]:
                c.require(f"`{gate['id']}`" in gate_col,
                          f"release_signoff.md row {order}: missing `{gate['id']}`")
    c.end()


def check_docs(c: Checker, data: Dict[str, Any]) -> None:
    c.begin("docs-release-gaps")
    docs_path = c.root / "docs/RELEASE_GAPS.md"
    if not c.require(docs_path.exists(), "docs/RELEASE_GAPS.md missing"):
        c.end()
        return
    text = docs_path.read_text(encoding="utf-8")
    c.require(len(text.encode("utf-8")) >= 5000,
              "docs/RELEASE_GAPS.md unexpectedly small")
    for sid in EXPECTED_SUBSYSTEMS:
        c.require(f"`{sid}`" in text, f"subsystem ID `{sid}` not covered")
    for status in EXPECTED_STATUSES:
        c.require(f"`{status}`" in text, f"status `{status}` not documented")
    ph_count = 0
    for sub in data.get("subsystems", []):
        for ph in sub.get("placeholders_unknowns", []):
            pid = ph["id"]
            ph_count += 1
            c.require(f"`{pid}`" in text, f"placeholder/unknown ID `{pid}` not listed")
    c.require(ph_count == 66, f"expected 66 placeholder IDs to cover, saw {ph_count}")
    cl = data.get("hardware_acceptance_checklist", {})
    for pre in cl.get("preconditions", []):
        c.require(f"`{pre['id']}`" in text, f"precondition ID `{pre['id']}` not covered")
    for gate in cl.get("gates", []):
        c.require(f"`{gate['id']}`" in text, f"gate ID `{gate['id']}` not covered")
        c.require(f"Gate {gate['order']} — `{gate['id']}`" in text,
                  f"gate {gate['order']} `{gate['id']}` heading not found")
    for label in ("66", "12", "15", "PENDING"):
        c.require(label in text, f"docs missing expected count/status token {label!r}")

    links = MD_LINK_RE.findall(text)
    c.require(bool(links), "docs/RELEASE_GAPS.md contains no Markdown links")
    checked_links = 0
    for raw in links:
        target = raw.strip()
        if target.startswith("<") and target.endswith(">"):
            target = target[1:-1].strip()
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        target_path = target.split("#", 1)[0]
        if not target_path:
            continue
        checked_links += 1
        if target_path.startswith("/"):
            c.fail(f"absolute Markdown link not allowed: {raw!r}")
            continue
        resolved = (docs_path.parent / target_path).resolve()
        try:
            resolved.relative_to(c.root.resolve())
        except ValueError:
            c.fail(f"Markdown link escapes repository root: {raw!r}")
            continue
        c.require(resolved.exists(), f"broken Markdown link: {raw!r}")
    c.require(checked_links > 0, "no relative Markdown links checked")
    c.stats["docs_links_checked"] = checked_links
    c.end()


def check_report(c: Checker) -> None:
    c.begin("report-q08")
    report_path = c.root / "reports/tasks/q08.md"
    if not c.require(report_path.exists(), "reports/tasks/q08.md missing"):
        c.end()
        return
    raw = report_path.read_bytes()
    c.require(len(raw) >= 900, f"report too small: {len(raw)} bytes (< 900)")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        c.fail(f"report is not valid UTF-8: {exc}")
        c.end()
        return
    for heading in REQUIRED_REPORT_HEADINGS:
        c.require(re.search(rf"(?m)^{re.escape(heading)}\s*$", text) is not None,
                  f"missing required heading: {heading}")
    c.require(UNCHECKED_RE.search(text) is None, "report contains unchecked `- [ ]` items")
    c.stats["report_bytes"] = len(raw)
    c.end()


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=None, help="repository root (default: two levels above script)")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parents[2]
    if not (root / "analysis").is_dir():
        print(f"ERROR: not a repository root (missing analysis/): {root}", file=sys.stderr)
        return 2

    checker = Checker(root)
    json_path = root / "analysis/release_gaps.json"
    checker.begin("json-load")
    data: Dict[str, Any] = {}
    if not checker.require(json_path.exists(), "analysis/release_gaps.json missing"):
        checker.end()
        data = {}
    else:
        try:
            loaded = json.loads(json_path.read_text(encoding="utf-8"))
            if checker.require(isinstance(loaded, dict), "JSON root must be an object"):
                data = loaded
        except (OSError, json.JSONDecodeError) as exc:
            checker.fail(f"failed to parse JSON: {exc}")
        checker.end()

    if data:
        check_json(checker, data)
        check_artifacts(checker, data)
        check_checklist(checker, data)
        check_docs(checker, data)
    else:
        checker.begin("json-dependent-checks")
        checker.fail("skipped because JSON did not load")
        checker.end()
    check_report(checker)

    stats = ", ".join(f"{key}={value}" for key, value in checker.stats.items())
    print(f"Summary: {checker.passed} passed, {checker.failed} failed ({stats})")
    if checker.failed:
        print("RESULT: FAIL")
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
