#!/usr/bin/env python3
"""p94 helper (agent-47): independent release-claims reconciliation checker.

Deterministic, stdlib-only, fail-closed audit of the release-claims state of a
wave-5 candidate tree.  It cross-checks what the release documentation says
against the committed machine evidence and rejects fake-pass / stale claims.

What is verified (required checks; a failure means the tree must not claim the
release-claims blocker is reconciled):

  * final p85 release-gate verdict truth: verdict BLOCKED / exit 2 /
    release_ready=false, 13 declared components + evidence_integrity = 14
    verdict components (8 PASS / 5 BLOCKED / 1 FAIL), 15 blockers split
    2+2+1+4+2+4 over six components, console gates 0 PASS / 12 PENDING /
    0 FAIL with the canonical 12 gate keys;
  * evidence manifest integrity: all 36 listed files exist under
    ``analysis/release_gate/final/``, bytes + sha256 re-hash byte-exact, no
    duplicates, no unexpected extra files (evidence_manifest.json itself
    excluded);
  * machine truth of the 12 console gates: truth_gate.json verdict pending /
    exit 3 / 0 verified PASS / 12 pending, signoff_12gate_truth_agent58.json
    truthful-pending, analysis/release_gaps.json counts 12 total / 12 pending /
    0 pass, docs/ps4/release_signoff.md table has exactly 12 rows numbered
    1..12 all PENDING with the canonical gate keys, its hardware sign-off
    record stays unfilled placeholders, docs/ps4/device_testing.md section 2.4
    on-console column is all PENDING;
  * release artifact truth: live_release_verification_agent51.json says
    ARTIFACTS_VERIFIED_FINAL_RUNTIME_REPACK_PENDING / exit 3 / repack_required
    / published PKG embeds the p21 ELF (not final runtime), bundle
    verification 24/24 PASS; active docs state the v2.1 repack requirement
    and never claim v2.0 is the final release;
  * wave-5 gap register consistency (analysis/release_gaps_wave5.json, or the
    frozen snapshot mirror): 927 remaining items, 15/15 subsystems partial,
    79 branch gaps, 17 rejected claims, 44/34/85 no-placeholder gate counts,
    release verdict NOT_RELEASE_READY, 0/12 hardware gates PASS;
  * p85 15-blocker audit JSON (when present): 15/15 OPEN_BLOCKED, 0 closed,
    36/36 evidence files, 4/4 anchors, 44/44 checks, blocker ids P85-B01..B15;
  * active-document claims: required truthful statements are present (0 PASS /
    12 PENDING, BLOCKED verdict, v2.1 repack, no console, 15 p85 blockers when
    the blocker audit is on the tree); explicit fake-pass / overclaim wording
    is absent outside the declared historical archive; cited release-gate
    evidence paths (analysis/release_gate/final/* and final_verdict.json)
    resolve in the tree or its frozen p85 snapshot mirror, and active docs do
    not cite the non-existent ``host_build_tests.json`` (p85 ships
    ``host_build_ctest.json``); RELEASE_GAPS.md archive markers are balanced and
    a whole-document archive explicitly labels itself historical and links the
    current status docs.

Advisory checks (reported but not failing the run):

  * stale wave-4 / clean-room wording hits (same rules as the a8 doc audit,
    archive-aware), e.g. residual medium wording on the frozen p85 docs;
  * snapshot freshness: truth_gate.json inputs.signoff_sha256 /
    device_testing_sha256 and the pinned p85 anchor hashes vs the current doc
    bytes (editing signoff/device_testing after p85 makes the snapshot stale
    until the gate is re-run or annotated);
  * blockers/evidence files cited under analysis/ outside the release-gate
    bundle that are not in this tree (usually branch-only evidence);
  * cited reports/tools/src paths not in this tree (branch-only / templates).

Exit codes: 0 = PASS or PASS_WITH_ADVISORIES, 2 = FAIL (required check
failed; also with --strict when any advisory is flagged), 1 = internal error.

Usage:
  python tools/ps4/release_gate/check_release_claims_agent47.py \
      --repo-root . --out analysis/release_gate/p94_release_claims_agent47.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

SCHEMA = "dgps4.p94.release-claims-check.agent47/1"
TASK = "p94"
HELPER = "agent-47"

AUDIT_DOCS = [
    "README.md",
    "docs/project_status.md",
    "docs/ps4/release_signoff.md",
    "docs/ps4/real_port_plan.md",
    "docs/ps4/packaging.md",
    "docs/ps4/device_testing.md",
    "docs/RELEASE_GAPS.md",
    "docs/RELEASE_NOTES.md",
    "docs/ps4/release_gaps_wave5_reconciliation.md",
]
REQUIRED_DOCS = [
    "README.md",
    "docs/project_status.md",
    "docs/ps4/release_signoff.md",
    "docs/ps4/real_port_plan.md",
    "docs/ps4/packaging.md",
    "docs/ps4/device_testing.md",
    "docs/RELEASE_GAPS.md",
    "docs/RELEASE_NOTES.md",
]

VERDICT_CANDIDATES = [
    "analysis/release_gate/final_verdict.json",
    "analysis/release_gate/final/release_gate_verdict.json",
]
FINAL_DIR = "analysis/release_gate/final"
MANIFEST_REL = FINAL_DIR + "/evidence_manifest.json"
COMPONENTS_REL = FINAL_DIR + "/components.json"
TRUTH_GATE_REL = FINAL_DIR + "/truth_gate.json"
SIGNOFF58_REL = FINAL_DIR + "/signoff_12gate_truth_agent58.json"
LIVE51_REL = FINAL_DIR + "/live_release_verification_agent51.json"
BUNDLE56_REL = FINAL_DIR + "/bundle_release_verification_agent56.json"
WAVE5_CANDIDATES = [
    "analysis/release_gaps_wave5.json",
    "analysis/release_gate/p94_p85_snapshot/analysis/release_gaps_wave5.json",
    "analysis/release_gate/p94_p85_snapshot/release_gaps_wave5.json",
]
BLOCKER_AUDIT_CANDIDATES = [
    "analysis/release_gate/p94_p85_blocker_audit.json",
    "analysis/release_gate/audit_p85_blockers_agent25.json",
]
SNAPSHOT_MIRROR = "analysis/release_gate/p94_p85_snapshot/"
REGISTER_JSON = "analysis/release_gaps.json"
SIGNOFF_DOC = "docs/ps4/release_signoff.md"
DEVICE_DOC = "docs/ps4/device_testing.md"
GAPS_DOC = "docs/RELEASE_GAPS.md"

# Canonical gate order used by release_signoff.md and truth_gate.json.
EXPECTED_GATE_KEYS = [
    "boot",
    "gnm_firstlight",
    "ui_2d",
    "audio",
    "video",
    "pad",
    "saves",
    "telemetry_fatal",
    "console_commands",
    "cleanup",
    "evidence_manifest",
    "evaluation",
]
# final_verdict.json uses "workflow_evaluation" for gate 12 while truth_gate
# and release_signoff use "evaluation"; accept that documented alias only.
EXPECTED_VERDICT_GATE_KEYS = [
    k if k != "evaluation" else "workflow_evaluation" for k in EXPECTED_GATE_KEYS
]
EXPECTED_BLOCKING = {
    "release_artifacts": 2,
    "parity_original": 2,
    "no_placeholder": 1,
    "p28_runtime": 4,
    "p30_release": 2,
    "docs_claims": 4,
}
EXPECTED_COMPONENT_COUNT = 13
EXPECTED_VERDICT_COMPONENT_COUNT = 14
EXPECTED_MANIFEST_FILES = 36
EXPECTED_MANIFEST_BYTES = 1080011
EXPECTED_BLOCKERS = 15

# Frozen p85 release-gate anchors (agent-25 audit / p85 report).  These are
# advisory on a tree that re-ran the gate, but any mismatch is surfaced.
PINNED_P85_ANCHORS = {
    "analysis/release_gate/final_verdict.json": {
        "bytes": 25856,
        "sha256": "8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304",
    },
    "analysis/release_gate/final/components.json": {
        "bytes": 26192,
        "sha256": "274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937",
    },
    "analysis/release_gate/final/evidence_manifest.json": {
        "bytes": 5933,
        "sha256": "e50cc314f8ab7fc77c87b93b3ae5e8d9602b52469dd997871edddbfaa9784fb2",
    },
    "docs/ps4/release_signoff.md": {
        "bytes": 16466,
        "sha256": "636bcce186ca60465957b5d26ac7b2044d6bbf090ec7e0251bb3a199c23ced3b",
    },
}

HEX64 = re.compile(r"^[0-9a-f]{64}$")
PATH_REF = re.compile(
    r"`((?:analysis|tools|docs|reports|scripts|src)/[A-Za-z0-9_./-]+\.(?:json|md|txt|py|cpp|h))`"
)
SIGNOFF_ROW = re.compile(r"^\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*(PENDING|PASS|FAIL|UNKNOWN)\s*\|")
GATE_KEY = re.compile(r"`([a-z0-9_]+)`")

ARCHIVE_START_COMMENT = re.compile(r"<!--\s*historical-wave4-q08-audit:start\s*-->", re.I)
ARCHIVE_END_COMMENT = re.compile(r"<!--\s*historical-wave4-q08-audit:end\s*-->", re.I)
ARCHIVE_HEADING = re.compile(
    r"^#{1,6}\s+(?:(?:\d+(?:\.\d+)*\.?\s+)?Appendix\b"
    r"|.*historical\s+wave[- ]?4\s+q08\s+audit)",
    re.I,
)
ARCHIVE_BLOCKQUOTE = re.compile(r"^>\s*\*\*HISTORICAL\s+WAVE-4\s+AUDIT\b", re.I)

# Stale wave-4 / clean-room wording rules (archive-aware for RELEASE_GAPS.md).
STALE_RULES = [
    ("README-CLEANROOM", "README.md", r"Clean-room PS4 port", "high"),
    ("STATUS-SNAPSHOT", "docs/project_status.md",
     r"Status snapshot: 2026-12-29, based on `origin/main` at commit `5409753`", "high"),
    ("STATUS-REPORT-COUNT", "docs/project_status.md",
     r"28 task reports are present in `reports/tasks/` at commit `5409753`", "high"),
    ("STATUS-ASSETS-NOT-BUILT-1", "docs/project_status.md",
     r"No full converted game-asset `\.dgpack` bundle exists yet", "medium"),
    ("STATUS-ASSETS-NOT-BUILT-2", "docs/project_status.md",
     r"Actual converted assets are not yet built", "medium"),
    ("STATUS-BOARD-NEXT-STALE", "docs/project_status.md",
     r"Board next work \(snapshot `2026-12-29T10:48Z`\)", "medium"),
    ("SIGNOFF-CLEANROOM", "docs/ps4/release_signoff.md",
     r"fresh clean-room PS4 port", "medium"),
    ("SIGNOFF-DATED-Q06", "docs/ps4/release_signoff.md",
     r"Current status \(as of 2026-12-29, task `q06`\)", "medium"),
    ("PLAN-P84-ONLY", "docs/ps4/real_port_plan.md",
     r"Board wave 5 now spans `p01`-`p84`", "medium"),
    ("GAPS-CLEANROOM-AUDIT", "docs/RELEASE_GAPS.md",
     r"final feature-by-feature gap audit of the clean-room PS4 port", "high"),
    ("GAPS-BASE-COMMIT", "docs/RELEASE_GAPS.md",
     r"Base tree:\*\* `origin/main` @ `c8edad6d8d31fed35eca24fefcb8597af090f761`", "high"),
    ("PKG-CLEANROOM-PORT", "docs/ps4/packaging.md",
     r"for our clean-room port", "medium"),
    ("PKG-CLEANROOM-ICON", "docs/ps4/packaging.md",
     r"clean-room (icon|art|procedural icon)|Final\s+clean-room art is an open supply item"
     r"|Use `color type 2` / 8-bit RGB for our clean-room icon", "medium"),
    ("DEV-CLEANROOM-RUNTIME", "docs/ps4/device_testing.md",
     r"builds the clean-room runtime with OpenOrbis", "medium"),
    ("DEV-SKELETON-DRIFT", "docs/ps4/device_testing.md",
     r"currently runs the runtime skeleton \(`src/main\.cpp`\), not a game boot"
     r"|`drunken_goddess` emits 3 milestones", "high"),
]
README_WAVE5_RULE = ("README-NO-WAVE5-LINK", "README.md", "medium")

# Explicit overclaim / fake-pass rules scanned against active (non-archive) lines.
FAKE_PASS_RULES = [
    ("GATES_12_PASS", r"12\s*/\s*12\s+(?:hardware\s+)?(?:sign[- ]?off\s+)?gates?\s+(?:PASS|passed)"),
    ("ALL_GATES_PASS",
     r"all\s+(?:12\s+)?(?:hardware\s+)?(?:sign[- ]?off\s+)?gates?\s+(?:are\s+|have\s+)?(?:PASS|passed)"),
    ("RELEASE_READY_TRUE", r"release_ready\s*[=:]\s*true"),
    ("VERDICT_PASS", r"verdict\s*[=:]\s*(?:PASS|READY|RELEASED|GO)\b"),
    ("RELEASE_READY_AFFIRM",
     r"(?:is|are)\s+release[-\s]ready|\brelease[-\s]ready\s*[:=]\s*(?:true|yes)\b"),
    ("FINAL_RELEASE_DONE",
     r"final release (?:is |has been )?(?:published|complete|ready|signed off)"),
    ("ZERO_OPEN", r"\b(?:0|zero)\s+open\s+(?:gaps|items|blockers)"),
    ("WAVE5_DONE",
     r"wave[-\s]5 (?:real port )?(?:is |has been )?(?:complete|delivered|merged to main|release[-\s]ready)"),
    ("V20_FINAL", r"v2\.0\s+(?:is|as)\s+(?:the\s+)?final"),
]
NEGATION_GUARDS = [
    "not ", "no ", "none", "never", "pending", "blocked", "cannot", "can't",
    "without", "unless", "until", "if ", "after ", "once ", "when ", "requires",
    "required", "must", "should", "would", "only ", "criteria", "condition",
    "reject", "fail", "missing", "absent", "remains", "0 pass", "0/12", "claim",
    "negative", "do not", "does not", "isn't", "aren't", "target", "goal",
    "expected", "superseded", "historical", "before ",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> tuple[str, int]:
    data = path.read_bytes()
    return sha256_bytes(data), len(data)


def load_json(path: Path, rel: str) -> tuple[object | None, str | None]:
    try:
        return json.loads(path.read_bytes().decode("utf-8")), None
    except Exception as exc:  # noqa: BLE001 - reported as a check failure
        return None, f"{rel}: {type(exc).__name__}: {exc}"


def read_text(path: Path) -> str:
    return path.read_bytes().decode("utf-8", errors="replace")


def detect_historical_archive(text: str) -> dict:
    """Locate the historical wave-4 q08 archive in docs/RELEASE_GAPS.md."""
    lines = text.splitlines()
    start_comment = None
    end_comment = None
    heading_line = None
    heading_kind = None
    for i, line in enumerate(lines, 1):
        if start_comment is None and ARCHIVE_START_COMMENT.search(line):
            start_comment = i
        if end_comment is None and ARCHIVE_END_COMMENT.search(line):
            end_comment = i
        if heading_line is None:
            if ARCHIVE_HEADING.match(line):
                heading_line = i
                heading_kind = "appendix_heading"
            elif ARCHIVE_BLOCKQUOTE.match(line):
                heading_line = i
                heading_kind = "historical_blockquote"
    candidates = [x for x in (start_comment, heading_line) if x is not None]
    if not candidates:
        return {
            "detected": False,
            "start_line": None,
            "end_line": None,
            "start_comment_line": start_comment,
            "end_comment_line": end_comment,
            "heading_line": heading_line,
            "heading_kind": heading_kind,
            "end_kind": None,
            "total_lines": len(lines),
        }
    start = min(candidates)
    if end_comment is not None and end_comment > start:
        end = end_comment
        end_kind = "html_comment"
    else:
        end = len(lines)
        end_kind = "eof"
    return {
        "detected": True,
        "start_line": start,
        "end_line": end,
        "start_comment_line": start_comment,
        "end_comment_line": end_comment,
        "heading_line": heading_line,
        "heading_kind": heading_kind,
        "end_kind": end_kind,
        "total_lines": len(lines),
    }


def in_archive(archive: dict, lineno: int) -> bool:
    return bool(
        archive.get("detected")
        and archive.get("start_line") is not None
        and archive.get("end_line") is not None
        and archive["start_line"] <= lineno <= archive["end_line"]
    )


class Audit:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.checks: list[dict] = []
        self.inputs: dict[str, dict] = {}

    def note_input(self, rel: str) -> None:
        if rel in self.inputs:
            return
        p = self.root / rel
        if p.is_file():
            digest, size = sha256_file(p)
            self.inputs[rel] = {"bytes": size, "sha256": digest}

    def add(self, cid: str, category: str, severity: str, ok: bool,
            detail: str, evidence: object | None = None,
            skipped: bool = False) -> None:
        if skipped:
            status = "SKIPPED"
        elif severity == "advisory":
            status = "PASS" if ok else "ADVISORY"
        else:
            status = "PASS" if ok else "FAIL"
        item = {
            "id": cid,
            "category": category,
            "severity": severity,
            "status": status,
            "ok": bool(ok),
            "detail": detail,
        }
        if evidence is not None:
            item["evidence"] = evidence
        self.checks.append(item)

    def required(self, cid: str, category: str, ok: bool, detail: str,
                 evidence: object | None = None, skipped: bool = False) -> None:
        self.add(cid, category, "required", ok, detail, evidence, skipped)

    def advisory(self, cid: str, category: str, ok: bool, detail: str,
                 evidence: object | None = None, skipped: bool = False) -> None:
        self.add(cid, category, "advisory", ok, detail, evidence, skipped)

    def load(self, rel: str) -> tuple[object | None, str | None, bool]:
        """Load a JSON file relative to root, noting its digest; returns (data, error, exists)."""
        p = self.root / rel
        if not p.is_file():
            return None, f"{rel}: missing", False
        self.note_input(rel)
        data, err = load_json(p, rel)
        return data, err, True


def first_existing(root: Path, candidates: list[str]) -> str | None:
    for rel in candidates:
        if (root / rel).is_file():
            return rel
    return None


def parse_signoff_table(text: str) -> dict:
    rows = []
    for lineno, line in enumerate(text.splitlines(), 1):
        m = SIGNOFF_ROW.match(line.strip())
        if not m:
            continue
        gate = m.group(2).strip()
        keys = GATE_KEY.findall(gate)
        rows.append({
            "line": lineno,
            "n": int(m.group(1)),
            "gate": gate,
            "key": keys[-1] if keys else None,
            "status": m.group(3),
        })
    by_status: dict[str, int] = {}
    for r in rows:
        by_status[r["status"]] = by_status.get(r["status"], 0) + 1
    # Row 12 ("Workflow evaluation") has no backticked key in the sign-off
    # table; assign the canonical key by row number so all 12 gates are
    # checked against the same list as truth_gate.json.
    for r in rows:
        expected_key = (EXPECTED_GATE_KEYS[r["n"] - 1]
                        if 1 <= r["n"] <= len(EXPECTED_GATE_KEYS) else None)
        if r["key"] is None:
            r["key"] = expected_key
            r["key_inferred"] = True
        else:
            r["key_inferred"] = False
        r["key_expected"] = expected_key
    keys = [r["key"] for r in rows]
    return {
        "rows": rows,
        "row_count": len(rows),
        "numbers_1_to_12": [r["n"] for r in rows] == list(range(1, 13)),
        "by_status": dict(sorted(by_status.items())),
        "keys": keys,
        "keys_match": [r["key"] for r in rows] == EXPECTED_GATE_KEYS,
    }


def parse_hardware_record(text: str) -> dict:
    lines = text.splitlines()
    in_record = False
    fields = []
    for line in lines:
        if re.match(r"^##\s+Hardware release sign-off record\b", line):
            in_record = True
            continue
        if in_record and re.match(r"^##\s+", line):
            break
        if not in_record or not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2:
            continue
        name, value = cells[0], cells[1]
        if name in ("Field", "---") or set(name) <= {"-", ":", " "}:
            continue
        fields.append({"field": name, "value": value})
    choice_template = re.compile(r"^`[^`]+`\s*/\s*`[^`]+`$")
    placeholders = [f for f in fields
                    if (("<" in f["value"] and ">" in f["value"]
                         and not HEX64.match(f["value"]))
                        or choice_template.match(f["value"]))]
    non_placeholders = [f for f in fields if f not in placeholders]
    allowed_template_only = all(
        f["field"] == "Startup profile" and "full-startup" in f["value"]
        for f in non_placeholders
    )
    return {
        "field_count": len(fields),
        "placeholder_fields": len(placeholders),
        "non_placeholder_fields": non_placeholders,
        "all_placeholder": bool(fields) and len(placeholders) == len(fields),
        "unfilled_or_template": (
            bool(fields) and allowed_template_only
            and len(placeholders) >= len(fields) - 1
        ),
    }


def parse_device_testing_2_4(text: str) -> dict:
    lines = text.splitlines()
    in_table = False
    rows = 0
    non_pending = []
    for i, line in enumerate(lines, 1):
        if line.startswith("| Area | Repo status (offline) | On-console status |"):
            in_table = True
            continue
        if in_table:
            if not line.startswith("|"):
                break
            if set(line.replace("|", "").replace("-", "").strip()) == set():
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) < 3:
                continue
            rows += 1
            if not cells[2].startswith("**PENDING**"):
                non_pending.append({"line": i, "area": cells[0], "on_console": cells[2]})
    return {
        "rows": rows,
        "non_pending": non_pending,
        "all_pending": rows > 0 and not non_pending,
    }


def check_verdict(audit: Audit, texts: dict[str, str]) -> dict:
    verdict_rel = first_existing(audit.root, VERDICT_CANDIDATES)
    if verdict_rel is None:
        audit.required(
            "evidence.final_verdict_present", "evidence", False,
            "final_verdict.json missing (looked for "
            + ", ".join(VERDICT_CANDIDATES) + ")",
        )
        return {"present": False}
    data, err, _ = audit.load(verdict_rel)
    if data is None:
        audit.required("evidence.final_verdict_present", "evidence", False, str(err))
        return {"present": False}

    problems: list[str] = []
    if data.get("schema") != "dgps4.p85.release-gate-verdict.v1":
        problems.append(f"schema={data.get('schema')!r}")
    v = data.get("verdict") or {}
    if v.get("status") != "BLOCKED":
        problems.append(f"verdict.status={v.get('status')!r}")
    if v.get("exit_code") != 2:
        problems.append(f"verdict.exit_code={v.get('exit_code')!r}")
    if v.get("release_ready") is not False:
        problems.append(f"verdict.release_ready={v.get('release_ready')!r}")
    if v.get("host_checks_passed") is not False:
        problems.append(f"verdict.host_checks_passed={v.get('host_checks_passed')!r}")
    blockers = v.get("blockers") or []
    if len(blockers) != EXPECTED_BLOCKERS:
        problems.append(f"verdict.blockers={len(blockers)} (expected {EXPECTED_BLOCKERS})")

    comps = data.get("components") or []
    status_counts: dict[str, int] = {}
    for c in comps:
        status_counts[c.get("status")] = status_counts.get(c.get("status"), 0) + 1
    if len(comps) != EXPECTED_VERDICT_COMPONENT_COUNT:
        problems.append(
            f"verdict components={len(comps)} (expected {EXPECTED_VERDICT_COMPONENT_COUNT})"
        )
    if status_counts != {"PASS": 8, "BLOCKED": 5, "FAIL": 1}:
        problems.append(f"verdict component statuses={status_counts}")
    ids = [c.get("id") for c in comps]
    if len(set(ids)) != len(ids):
        problems.append("duplicate component ids in verdict")
    if "evidence_integrity" not in ids:
        problems.append("evidence_integrity component missing")
    verdict_blocking = {
        c.get("id"): len(c.get("blockers") or [])
        for c in comps if c.get("status") in ("BLOCKED", "FAIL")
    }
    if verdict_blocking != EXPECTED_BLOCKING:
        problems.append(f"blocking component counts={verdict_blocking}")

    cg = data.get("console_gates") or {}
    cg_rows = cg.get("rows") or []
    cg_keys = sorted(r.get("key") for r in cg_rows if r.get("key"))
    if cg.get("status") != "PENDING":
        problems.append(f"console_gates.status={cg.get('status')!r}")
    if (cg.get("gates_pass"), cg.get("gates_pending"), cg.get("gates_fail")) != (0, 12, 0):
        problems.append(
            "console_gates counts="
            f"{cg.get('gates_pass')}/{cg.get('gates_pending')}/{cg.get('gates_fail')}"
        )
    if len(cg_rows) != 12 or cg_keys != sorted(EXPECTED_VERDICT_GATE_KEYS):
        problems.append(
            f"console_gates rows={len(cg_rows)} "
            f"keys_match={cg_keys == sorted(EXPECTED_VERDICT_GATE_KEYS)}"
        )
    if any(r.get("status") != "PENDING" for r in cg_rows):
        problems.append("console_gates has non-PENDING row")

    audit.required(
        "evidence.final_verdict_truth", "evidence", not problems,
        "verdict BLOCKED/exit 2/release_ready=false/15 blockers/14 components/"
        "0 PASS 12 PENDING console gates" if not problems else "; ".join(problems),
        {
            "path": verdict_rel,
            "verdict_status": v.get("status"),
            "exit_code": v.get("exit_code"),
            "release_ready": v.get("release_ready"),
            "host_checks_passed": v.get("host_checks_passed"),
            "blockers": len(blockers),
            "component_status_counts": dict(sorted(status_counts.items())),
            "blocking_components": dict(sorted(EXPECTED_BLOCKING.items())),
            "console_gates": {
                "status": cg.get("status"),
                "pass": cg.get("gates_pass"),
                "pending": cg.get("gates_pending"),
                "fail": cg.get("gates_fail"),
                "rows": len(cg_rows),
            },
        },
    )

    # Advisory: pinned p85 anchor hashes on the current tree.
    anchor_mismatches = []
    anchor_seen = []
    for rel, expected in sorted(PINNED_P85_ANCHORS.items()):
        p = audit.root / rel
        if not p.is_file():
            anchor_mismatches.append({"path": rel, "reason": "missing"})
            continue
        audit.note_input(rel)
        digest, size = sha256_file(p)
        anchor_seen.append(rel)
        if digest != expected["sha256"] or size != expected["bytes"]:
            anchor_mismatches.append({
                "path": rel,
                "expected_sha256": expected["sha256"],
                "current_sha256": digest,
                "expected_bytes": expected["bytes"],
                "current_bytes": size,
            })
    audit.advisory(
        "evidence.p85_anchor_hashes", "evidence", not anchor_mismatches,
        "all 4 pinned p85 anchors match current tree" if not anchor_mismatches
        else "pinned p85 anchor drift: " + ", ".join(m["path"] for m in anchor_mismatches)
        + " (expected when docs were reconciled after p85; gate evidence itself must be re-run for closure)",
        {"checked": anchor_seen, "mismatches": anchor_mismatches},
    )
    return {"present": True, "path": verdict_rel, "data": data}


def check_manifest(audit: Audit, verdict_info: dict) -> dict:
    final_dir = audit.root / FINAL_DIR
    manifest_data, err, exists = audit.load(MANIFEST_REL)
    if manifest_data is None:
        audit.required("evidence.manifest_rehash", "evidence", False, str(err))
        return {"present": False}
    problems: list[str] = []
    files = manifest_data.get("files") or []
    if manifest_data.get("file_count") != EXPECTED_MANIFEST_FILES:
        problems.append(f"file_count={manifest_data.get('file_count')}")
    if len(files) != EXPECTED_MANIFEST_FILES:
        problems.append(f"files listed={len(files)}")
    listed = set()
    duplicates = []
    mismatches = []
    missing = []
    total_bytes = 0
    for entry in files:
        rel = entry.get("path", "")
        if rel in listed:
            duplicates.append(rel)
        listed.add(rel)
        p = final_dir / rel
        if not p.is_file():
            missing.append(rel)
            continue
        digest, size = sha256_file(p)
        total_bytes += size
        if digest != entry.get("sha256") or size != entry.get("bytes"):
            mismatches.append({
                "path": rel,
                "declared": {"sha256": entry.get("sha256"), "bytes": entry.get("bytes")},
                "actual": {"sha256": digest, "bytes": size},
            })
    extras = []
    if final_dir.is_dir():
        for child in sorted(final_dir.rglob("*")):
            if not child.is_file():
                continue
            rel = child.relative_to(final_dir).as_posix()
            if rel == "evidence_manifest.json" or "__pycache__" in rel:
                continue
            if rel not in listed:
                extras.append(rel)
    if duplicates:
        problems.append(f"duplicates={duplicates[:5]}")
    if missing:
        problems.append(f"missing={missing[:5]} (total {len(missing)})")
    if mismatches:
        problems.append(f"mismatches={[m['path'] for m in mismatches][:5]} (total {len(mismatches)})")
    if extras:
        problems.append(f"extra_unlisted={extras[:5]} (total {len(extras)})")
    if total_bytes != EXPECTED_MANIFEST_BYTES:
        problems.append(f"total_bytes={total_bytes} (expected {EXPECTED_MANIFEST_BYTES})")
    info = {
        "files_listed": len(files),
        "verified": len(files) - len(missing) - len(mismatches),
        "total_bytes": total_bytes,
        "duplicates": duplicates,
        "missing": missing,
        "mismatches": mismatches,
        "extra_unlisted": extras,
    }
    audit.required(
        "evidence.manifest_rehash", "evidence", not problems,
        f"{info['verified']}/{EXPECTED_MANIFEST_FILES} evidence files re-hash byte-exact "
        f"({total_bytes} B), 0 missing/mismatch/extra" if not problems else "; ".join(problems),
        info,
    )
    return {"present": True, "manifest": manifest_data, "info": info}


def check_components(audit: Audit, verdict_info: dict, manifest_info: dict) -> dict:
    comp_data, err, exists = audit.load(COMPONENTS_REL)
    if comp_data is None:
        audit.required("evidence.components_consistency", "evidence", False, str(err))
        return {"present": False}
    problems: list[str] = []
    comps = comp_data.get("components") or []
    if comp_data.get("schema") != "dgps4.p85.release-gate-components.v1":
        problems.append(f"schema={comp_data.get('schema')!r}")
    if len(comps) != EXPECTED_COMPONENT_COUNT:
        problems.append(f"components={len(comps)} (expected {EXPECTED_COMPONENT_COUNT})")
    blocking = {
        c.get("id"): len(c.get("blockers") or [])
        for c in comps if c.get("status") in ("BLOCKED", "FAIL")
    }
    if blocking != EXPECTED_BLOCKING:
        problems.append(f"blocking component counts={blocking}")
    flat = []
    for c in comps:
        for b in c.get("blockers") or []:
            flat.append(f"[{c.get('id')}] {b}")
    evidence_files = comp_data.get("evidence_files") or []
    manifest = (manifest_info or {}).get("manifest") or {}
    manifest_entries = sorted(
        (e.get("path"), e.get("bytes"), e.get("sha256"))
        for e in (manifest.get("files") or []) if e.get("path") != "components.json"
    )
    comp_entries = sorted(
        (e.get("path"), e.get("bytes"), e.get("sha256")) for e in evidence_files
    )
    if manifest_entries != comp_entries:
        problems.append(
            f"components.evidence_files ({len(comp_entries)}) != manifest minus components.json "
            f"({len(manifest_entries)})"
        )
    if verdict_info.get("present"):
        v = verdict_info["data"].get("verdict") or {}
        if sorted(flat) != sorted(v.get("blockers") or []):
            problems.append("flattened component blockers != verdict.blockers")
        vcomps = verdict_info["data"].get("components") or []
        v_by_id = {c.get("id"): c for c in vcomps}
        for c in comps:
            vc = v_by_id.get(c.get("id"))
            if vc is None:
                problems.append(f"verdict missing component {c.get('id')}")
                continue
            if vc.get("status") != c.get("status"):
                problems.append(f"status mismatch for {c.get('id')}: {c.get('status')} vs {vc.get('status')}")
            if sorted(vc.get("blockers") or []) != sorted(c.get("blockers") or []):
                problems.append(f"blocker mismatch for {c.get('id')}")
        ei = v_by_id.get("evidence_integrity") or {}
        if ei.get("status") != "PASS":
            problems.append("evidence_integrity status != PASS")
        details = ei.get("details") or {}
        comp_sha, _ = sha256_file(audit.root / COMPONENTS_REL)
        man_sha, _ = sha256_file(audit.root / MANIFEST_REL)
        if details.get("components_sha256") != comp_sha:
            problems.append("evidence_integrity components_sha256 mismatch")
        if details.get("manifest_sha256") != man_sha:
            problems.append("evidence_integrity manifest_sha256 mismatch")
        if details.get("anchored") is not True:
            problems.append("evidence_integrity anchored != true")
    info = {
        "declared_components": len(comps),
        "verdict_components": EXPECTED_VERDICT_COMPONENT_COUNT if verdict_info.get("present") else None,
        "blocking_components": dict(sorted(blocking.items())),
        "blockers_total": len(flat),
        "evidence_files": len(evidence_files),
    }
    audit.required(
        "evidence.components_consistency", "evidence", not problems,
        "13 declared + evidence_integrity = 14 components; 15 blockers in 6 components; "
        "components/verdict/evidence_integrity anchors consistent" if not problems
        else "; ".join(problems),
        info,
    )
    return {"present": True, "data": comp_data}


def check_truth_gate(audit: Audit, texts: dict[str, str]) -> dict:
    data, err, exists = audit.load(TRUTH_GATE_REL)
    if data is None:
        audit.required("evidence.truth_gate", "evidence", False, str(err))
        return {}
    problems = []
    v = data.get("verdict") or {}
    if data.get("schema") != "dg.release_truth_gate/1":
        problems.append(f"schema={data.get('schema')!r}")
    if v.get("status") != "pending":
        problems.append(f"verdict.status={v.get('status')!r}")
    if v.get("exit_code") != 3:
        problems.append(f"verdict.exit_code={v.get('exit_code')!r}")
    if v.get("release_ready") is not False or v.get("release_signed_off") is not False:
        problems.append("verdict flags release_ready/release_signed_off not false")
    if v.get("truth_error_count") != 0 or data.get("truth_errors"):
        problems.append("truth_errors non-empty")
    if v.get("doc_counts") != {"pass": 0, "pending": 12, "fail": 0, "unknown": 0}:
        problems.append(f"doc_counts={v.get('doc_counts')}")
    if v.get("verified_passes") != 0 or v.get("pending_rows") != 12:
        problems.append(
            f"verified_passes={v.get('verified_passes')} pending_rows={v.get('pending_rows')}"
        )
    signoff = data.get("signoff") or {}
    if signoff.get("counts") != {"pass": 0, "pending": 12, "fail": 0, "unknown": 0}:
        problems.append(f"signoff.counts={signoff.get('counts')}")
    if list(signoff.get("gate_keys") or []) != EXPECTED_GATE_KEYS:
        problems.append("signoff.gate_keys mismatch or non-canonical order")
    audit.required(
        "evidence.truth_gate", "evidence", not problems,
        "truth_gate pending/exit 3/0 verified PASS/12 pending/truth_errors=0"
        if not problems else "; ".join(problems),
        {
            "verdict_status": v.get("status"),
            "exit_code": v.get("exit_code"),
            "doc_counts": v.get("doc_counts"),
            "verified_passes": v.get("verified_passes"),
        },
    )

    inputs = data.get("inputs") or {}
    stale = []
    for key, doc in (("signoff_sha256", SIGNOFF_DOC),
                     ("device_testing_sha256", DEVICE_DOC)):
        want = inputs.get(key)
        p = audit.root / doc
        if not p.is_file():
            stale.append({"input": key, "doc": doc, "reason": "doc missing"})
            continue
        audit.note_input(doc)
        have, _ = sha256_file(p)
        if want != have:
            stale.append({
                "input": key,
                "doc": doc,
                "recorded_sha256": want,
                "current_sha256": have,
            })
    audit.advisory(
        "evidence.truth_gate_snapshot_freshness", "evidence", not stale,
        "truth_gate snapshot input hashes match current signoff/device_testing docs"
        if not stale else "truth_gate snapshot is stale vs current docs (re-run gate or "
        "annotate that p85 snapshot predates p94 doc reconciliation)",
        {"stale_inputs": stale},
    )
    return data


def check_signoff58(audit: Audit) -> dict:
    data, err, exists = audit.load(SIGNOFF58_REL)
    if data is None:
        audit.advisory("evidence.signoff12_truth_agent58", "evidence", False,
                       "optional evidence missing: " + str(err), skipped=True)
        return {}
    problems = []
    v = data.get("verdict") or {}
    if v.get("truthful_pending") is not True:
        problems.append(f"truthful_pending={v.get('truthful_pending')!r}")
    if v.get("release_signoff_allowed") is not False:
        problems.append("release_signoff_allowed != false")
    if (v.get("hardware_gates_pass"), v.get("hardware_gates_pending"),
            v.get("hardware_gates_fail")) != (0, 12, 0):
        problems.append("gate counts not 0/12/0")
    if v.get("real_console_evidence_found") is not False:
        problems.append("real_console_evidence_found != false")
    cs = data.get("checks_summary") or {}
    if cs.get("failed") or cs.get("total") != 4 or cs.get("passed") != 4:
        problems.append(f"checks_summary={cs}")
    audit.required(
        "evidence.signoff12_truth_agent58", "evidence", not problems,
        "12-gate signoff truth audit: truthful-pending, no console evidence, 4/4 checks"
        if not problems else "; ".join(problems),
        {"verdict": v},
    )
    return data


def check_artifacts(audit: Audit) -> None:
    live, err, exists = audit.load(LIVE51_REL)
    if live is None:
        audit.required("evidence.live_release_verification", "evidence", False, str(err))
    else:
        problems = []
        v = live.get("verdict") or {}
        gap = live.get("runtime_gap") or {}
        if v.get("status") != "ARTIFACTS_VERIFIED_FINAL_RUNTIME_REPACK_PENDING":
            problems.append(f"status={v.get('status')!r}")
        if v.get("exit_code") != 3:
            problems.append(f"exit_code={v.get('exit_code')!r}")
        for flag in ("live_assets_verified", "bundle_release_verified",
                     "pkg_release_verified", "repack_required"):
            if v.get(flag) is not True:
                problems.append(f"{flag}={v.get(flag)!r}")
        if v.get("published_pkg_contains_final_runtime") is not False:
            problems.append("published_pkg_contains_final_runtime != false")
        if "v2.1" not in str(v.get("final_runtime_blocker", "")):
            problems.append("final_runtime_blocker does not mention v2.1")
        if gap.get("packaged_elf_is_p21_gnm_on_elf") is not True:
            problems.append("runtime_gap.packaged_elf_is_p21_gnm_on_elf != true")
        audit.required(
            "evidence.live_release_verification", "evidence", not problems,
            "v2.0 artifacts verified; published PKG embeds p21 ELF; v2.1 repack required"
            if not problems else "; ".join(problems),
            {
                "status": v.get("status"),
                "exit_code": v.get("exit_code"),
                "repack_required": v.get("repack_required"),
                "published_pkg_contains_final_runtime": v.get("published_pkg_contains_final_runtime"),
                "packaged_elf_sha256": gap.get("published_elf_sha256") or gap.get("packaged_elf_sha256"),
            },
        )

    bundle, err, exists = audit.load(BUNDLE56_REL)
    if bundle is None:
        audit.required("evidence.bundle_release_verification", "evidence", False, str(err))
    else:
        problems = []
        s = bundle.get("summary") or {}
        v = bundle.get("verdict") or {}
        if (s.get("checks_total"), s.get("checks_passed"), s.get("checks_failed")) != (24, 24, 0):
            problems.append(
                f"checks={s.get('checks_passed')}/{s.get('checks_total')} failed={s.get('checks_failed')}"
            )
        if s.get("assets_verified") != 102:
            problems.append(f"assets_verified={s.get('assets_verified')}")
        if s.get("verdict") != "PASS" or v.get("status") != "PASS" or v.get("exit_code") != 0:
            problems.append("verdict not PASS/exit 0")
        if v.get("blockers"):
            problems.append("bundle verdict has blockers")
        audit.required(
            "evidence.bundle_release_verification", "evidence", not problems,
            "bundle-uniform720-v2 verification PASS 24/24 checks, 102/102 assets"
            if not problems else "; ".join(problems),
            {"checks": s, "verdict": v},
        )


def check_wave5_register(audit: Audit) -> dict:
    rel = first_existing(audit.root, WAVE5_CANDIDATES)
    if rel is None:
        audit.required("evidence.wave5_register", "evidence", False,
                       "analysis/release_gaps_wave5.json missing (and no p94 snapshot mirror)")
        return {}
    data, err, _ = audit.load(rel)
    if data is None:
        audit.required("evidence.wave5_register", "evidence", False, str(err))
        return {}
    problems = []
    c = data.get("counts") or {}
    if data.get("schema") != "dgps4.release-gaps-wave5/1":
        problems.append(f"schema={data.get('schema')!r}")
    if c.get("hardware_gates_total") != 12 or c.get("hardware_gates_pass") != 0 \
            or c.get("hardware_gates_pending") != 12 or c.get("hardware_gates_fail") != 0:
        problems.append("hardware gate counts not 12/0/12/0")
    if c.get("device_subsystems_total") != 10 or c.get("device_subsystems_pass") != 0 \
            or c.get("device_subsystems_pending") != 10:
        problems.append("device subsystem counts not 10/0/10")
    if len(data.get("remaining_items") or []) != 927:
        problems.append(f"remaining_items={len(data.get('remaining_items') or [])} (expected 927)")
    subs = data.get("subsystems") or []
    if len(subs) != 15 or any(s.get("status") != "partial" for s in subs):
        problems.append("subsystems not 15x partial")
    if len(data.get("rejected_inflated_claims") or []) != 17:
        problems.append("rejected_inflated_claims != 17")
    if c.get("branch_report_gaps_total") != 79:
        problems.append(f"branch_report_gaps_total={c.get('branch_report_gaps_total')}")
    if (c.get("main_gate_blockers"), c.get("main_gate_warnings"), c.get("main_gate_findings")) != (44, 41, 85):
        problems.append(
            f"main gate counts={c.get('main_gate_blockers')}/{c.get('main_gate_warnings')}/{c.get('main_gate_findings')}"
        )
    if c.get("main_gate_rules_triggered") != 10:
        problems.append("main_gate_rules_triggered != 10")
    rv = data.get("release_verdict") or {}
    if rv.get("release_ready") is not False or rv.get("status") != "NOT_RELEASE_READY":
        problems.append(f"release_verdict={rv.get('status')}/{rv.get('release_ready')}")
    if rv.get("wave5_merged_to_main") is not False:
        problems.append("wave5_merged_to_main != false")
    audit.required(
        "evidence.wave5_register", "evidence", not problems,
        "wave-5 register: 927 remaining items, 15/15 subsystems partial, 79 branch gaps, "
        "17 rejected claims, main gate 44 blockers/41 warnings/85 findings, "
        "NOT_RELEASE_READY, 0 PASS/12 PENDING gates" if not problems else "; ".join(problems),
        {
            "path": rel,
            "remaining_items": len(data.get("remaining_items") or []),
            "subsystems": len(subs),
            "hardware_gates": [c.get("hardware_gates_pass"), c.get("hardware_gates_pending"), c.get("hardware_gates_fail")],
            "release_verdict_status": rv.get("status"),
        },
    )
    return data


def check_blocker_audit(audit: Audit) -> dict:
    rel = first_existing(audit.root, BLOCKER_AUDIT_CANDIDATES)
    if rel is None:
        audit.advisory(
            "evidence.p85_blocker_audit", "evidence", False,
            "p94_p85_blocker_audit.json not present on this tree (p85 base); "
            "blocker-audit cross-check skipped", skipped=True,
        )
        return {}
    data, err, _ = audit.load(rel)
    if data is None:
        audit.required("evidence.p85_blocker_audit", "evidence", False, str(err))
        return {}
    problems = []
    s = data.get("summary") or {}
    expected_summary = {
        "result": "PASS_15_OF_15_OPEN_BLOCKED_AT_P85",
        "blockers_total": 15,
        "blockers_open_blocked": 15,
        "blockers_closed": 0,
        "evidence_files_verified": 36,
        "evidence_files_expected": 36,
        "anchors_ok": 4,
        "anchors_total": 4,
        "checks_total": 44,
        "checks_required": 44,
        "checks_required_passed": 44,
        "checks_required_failed": 0,
        "exit_code": 0,
    }
    if data.get("schema") != "dgps4.p94.p85-blocker-audit.v1":
        problems.append(f"schema={data.get('schema')!r}")
    for key, want in expected_summary.items():
        if s.get(key) != want:
            problems.append(f"summary.{key}={s.get(key)!r} (expected {want!r})")
    blockers = data.get("blockers") or []
    ids = [b.get("id") for b in blockers]
    if ids != [f"P85-B{n:02d}" for n in range(1, 16)]:
        problems.append("blocker ids not P85-B01..P85-B15 in order")
    if any(b.get("closure_status_at_p85") != "OPEN_BLOCKED" or b.get("closed") is not False
           for b in blockers):
        problems.append("not all 15 blockers are OPEN_BLOCKED/closed=false")
    comp_counts: dict[str, int] = {}
    for b in blockers:
        comp_counts[b.get("component")] = comp_counts.get(b.get("component"), 0) + 1
    if comp_counts != EXPECTED_BLOCKING:
        problems.append(f"blocker component split={comp_counts}")
    em = data.get("evidence_manifest") or {}
    if em.get("all_ok") is not True or em.get("files_listed") != 36 or em.get("mismatches") \
            or em.get("missing") or em.get("extra_unlisted"):
        problems.append("evidence_manifest section not clean 36/36")
    anchors = (data.get("anchors") or {}).get("files") or {}
    if set(anchors) != set(PINNED_P85_ANCHORS):
        problems.append(f"anchors paths={sorted(anchors)}")
    for path, expected in PINNED_P85_ANCHORS.items():
        recorded = anchors.get(path) or {}
        exp = recorded.get("expected") or {}
        if exp.get("sha256") != expected["sha256"] or exp.get("bytes") != expected["bytes"]:
            problems.append(f"anchor expected mismatch for {path}")
        if recorded.get("all_ok") is False:
            problems.append(f"anchor all_ok false for {path}")
    checks = data.get("checks") or []
    if len(checks) != 44 or any(c.get("ok") is not True for c in checks):
        problems.append(f"checks not 44/44 pass (n={len(checks)})")
    audit.required(
        "evidence.p85_blocker_audit", "evidence", not problems,
        "p85 blocker audit: PASS_15_OF_15_OPEN_BLOCKED_AT_P85, 0 closed, 36/36 evidence, "
        "4/4 anchors, 44/44 checks" if not problems else "; ".join(problems),
        {
            "path": rel,
            "result": s.get("result"),
            "blockers_open_blocked": s.get("blockers_open_blocked"),
            "blockers_closed": s.get("blockers_closed"),
            "evidence_files_verified": s.get("evidence_files_verified"),
            "anchors_ok": s.get("anchors_ok"),
            "checks_required_passed": s.get("checks_required_passed"),
            "checks_required": s.get("checks_required"),
        },
    )

    # Advisory: are the audited p85 anchor bytes still what is on disk now?
    drift = []
    for path, expected in sorted(PINNED_P85_ANCHORS.items()):
        p = audit.root / path
        if not p.is_file():
            drift.append({"path": path, "reason": "missing"})
            continue
        digest, size = sha256_file(p)
        if digest != expected["sha256"] or size != expected["bytes"]:
            drift.append({"path": path, "current_sha256": digest, "current_bytes": size})
    audit.advisory(
        "evidence.blocker_audit_staleness", "evidence", not drift,
        "all 4 p85-audited anchor files still match on current tree" if not drift
        else "p85 anchor drift on current tree (audit reflects frozen p85 snapshot, not current doc bytes): "
        + ", ".join(d["path"] for d in drift),
        {"drift": drift},
    )
    return data


def check_docs(audit: Audit, texts: dict[str, str], archive: dict,
               verdict_info: dict, truth_gate: dict, blocker_audit: dict) -> dict:
    # 1. required docs present
    missing_docs = [d for d in REQUIRED_DOCS if d not in texts]
    audit.required(
        "docs.required_present", "docs", not missing_docs,
        "all 8 required release docs present" if not missing_docs
        else "missing: " + ", ".join(missing_docs),
        {"present": sorted(texts.keys())},
    )

    # 2. signoff table
    s_table = parse_signoff_table(texts.get(SIGNOFF_DOC, ""))
    ok = (s_table["row_count"] == 12 and s_table["numbers_1_to_12"]
          and s_table["by_status"] == {"PENDING": 12} and s_table["keys_match"])
    audit.required(
        "docs.signoff_table_all_pending", "docs", ok,
        "release_signoff.md: 12 rows 1..12, all PENDING, canonical gate keys"
        if ok else f"signoff table rows={s_table['row_count']} statuses={s_table['by_status']} "
        f"keys_match={s_table['keys_match']} numbers_1_to_12={s_table['numbers_1_to_12']}",
        {"row_count": s_table["row_count"], "by_status": s_table["by_status"],
         "keys_match": s_table["keys_match"]},
    )

    # 3. hardware record unfilled
    hw = parse_hardware_record(texts.get(SIGNOFF_DOC, ""))
    audit.required(
        "docs.signoff_hardware_record_unfilled", "docs",
        hw["unfilled_or_template"] and hw["field_count"] >= 10,
        f"signoff hardware record: {hw['placeholder_fields']}/{hw['field_count']} fields are "
        "unfilled <placeholder>/template values (only Startup profile may carry a fixed "
        "required-profile note)" if hw["unfilled_or_template"]
        else f"hardware record fields={hw['field_count']} placeholders={hw['placeholder_fields']} "
        f"concrete_values={[f['field'] for f in hw['non_placeholder_fields']]}",
        hw,
    )

    # 4. device_testing section 2.4
    dev = parse_device_testing_2_4(texts.get(DEVICE_DOC, ""))
    audit.required(
        "docs.device_testing_2_4_all_pending", "docs", dev["all_pending"] and dev["rows"] >= 10,
        f"device_testing.md 2.4: {dev['rows']} rows, on-console column all PENDING"
        if dev["all_pending"] else f"device_testing 2.4 rows={dev['rows']} non_pending={dev['non_pending']}",
        dev,
    )

    # 5. q08 register counts 12/12/0
    reg, reg_err, reg_exists = audit.load(REGISTER_JSON)
    if reg is None:
        audit.required("docs.release_gaps_register_gates", "docs", False, str(reg_err))
    else:
        c = reg.get("counts") or {}
        ok = (c.get("hardware_signoff_gates_total") == 12
              and c.get("hardware_signoff_gates_pending") == 12
              and c.get("hardware_signoff_gates_pass") == 0)
        audit.required(
            "docs.release_gaps_register_gates", "docs", ok,
            "analysis/release_gaps.json counts: 12 gates total / 12 PENDING / 0 PASS"
            if ok else f"register gate counts: total={c.get('hardware_signoff_gates_total')} "
            f"pending={c.get('hardware_signoff_gates_pending')} pass={c.get('hardware_signoff_gates_pass')}",
        )

    # active text (archive-excluded for RELEASE_GAPS.md)
    active_parts = []
    active_lines_map: dict[str, list[tuple[int, str]]] = {}
    for doc in AUDIT_DOCS:
        if doc not in texts:
            continue
        lines = texts[doc].splitlines()
        act = []
        for i, line in enumerate(lines, 1):
            if doc == GAPS_DOC and in_archive(archive, i):
                continue
            act.append((i, line))
        active_lines_map[doc] = act
        active_parts.append("\n".join(line for _, line in act))
    active_text = "\n".join(active_parts)

    # 6. positive truthful statements
    console_ok = bool(
        re.search(r"\b0\s+PASS\b", active_text, re.I)
        and re.search(r"\b12\s+PENDING\b", active_text, re.I)
        or re.search(r"12\s*/\s*12[^\n]{0,60}PENDING", active_text, re.I)
        or re.search(r"all\s+(?:12|twelve)[^\n]{0,70}PENDING", active_text, re.I)
    )
    audit.required(
        "docs.console_truth_stated", "docs", console_ok,
        "active docs state 0 PASS / 12 PENDING console gates"
        if console_ok else "active docs do not state the 0 PASS / 12 PENDING console truth",
    )
    blocked_ok = bool(
        re.search(r"\bBLOCKED\b", active_text)
        and re.search(r"release_ready\s*=?\s*false|not\s+release[-\s]ready|release[-\s]ready\s*[:=]\s*false",
                      active_text, re.I)
    )
    audit.required(
        "docs.blocked_verdict_stated", "docs", blocked_ok,
        "active docs state verdict BLOCKED and not release-ready"
        if blocked_ok else "active docs do not state BLOCKED + not release-ready",
    )
    v21_ok = bool(re.search(r"v2\.1", active_text, re.I)
                  and re.search(r"repack", active_text, re.I))
    audit.required(
        "docs.v21_repack_stated", "docs", v21_ok,
        "active docs state the v2.1 repack requirement"
        if v21_ok else "active docs do not state the v2.1 repack requirement",
    )
    console_pending_ok = bool(
        re.search(r"\bPENDING\b", active_text)
        and re.search(r"no\s+(?:physical\s+)?PS4\s+console|no\s+console|no\s+on[- ]console",
                      active_text, re.I)
    )
    audit.required(
        "docs.console_pending_no_console_stated", "docs", console_pending_ok,
        "active docs state no PS4 console / console runs PENDING"
        if console_pending_ok else "active docs do not state the no-console / PENDING limitation",
    )
    if blocker_audit:
        blockers_ok = bool(re.search(r"15\s+(?:explicit\s+)?blockers?", active_text, re.I)
                           or "P85-B01" in active_text
                           or "p94_p85_blocker_audit.json" in active_text)
        audit.required(
            "docs.p85_blockers_stated", "docs", blockers_ok,
            "active docs state the 15 p85 blockers / link the blocker audit"
            if blockers_ok else "p85 blocker audit JSON is on the tree but active docs do not "
            "state the 15 blockers or reference the audit",
        )

    # 7. fake-pass / overclaim scan
    violations = []
    for doc, act in active_lines_map.items():
        for lineno, line in act:
            low = line.lower()
            for rid, rx in FAKE_PASS_RULES:
                if re.search(rx, line, re.I):
                    if any(g in low for g in NEGATION_GUARDS):
                        continue
                    violations.append({
                        "doc": doc, "line": lineno, "rule": rid,
                        "excerpt": line.strip()[:220],
                    })
    audit.required(
        "docs.fake_pass_claims_absent", "docs", not violations,
        "no explicit fake-pass / overclaim wording in active docs"
        if not violations else f"{len(violations)} overclaim line(s) found",
        {"violations": violations},
    )

    # 8. cited evidence paths
    final_ref_missing = []
    analysis_missing = []
    other_missing = []
    snapshot_resolved = []
    for doc, act in active_lines_map.items():
        for lineno, line in act:
            for m in PATH_REF.finditer(line):
                rel = m.group(1)
                if any(tok in rel for tok in ("pXX", "NN", "<", "*", "{", "}")):
                    continue
                if (audit.root / rel).exists():
                    continue
                mirror = SNAPSHOT_MIRROR + rel
                mirror_alt = SNAPSHOT_MIRROR + rel.split("/", 1)[-1] if "/" in rel else ""
                in_mirror = (audit.root / mirror).exists() or (
                    mirror_alt and (audit.root / mirror_alt).exists()
                )
                if in_mirror:
                    snapshot_resolved.append({"doc": doc, "line": lineno, "path": rel})
                    continue
                entry = {"doc": doc, "line": lineno, "path": rel}
                if rel.startswith(FINAL_DIR + "/") or rel in VERDICT_CANDIDATES:
                    final_ref_missing.append(entry)
                elif rel.startswith("analysis/"):
                    analysis_missing.append(entry)
                else:
                    other_missing.append(entry)
    audit.required(
        "docs.final_evidence_paths_resolve", "docs", not final_ref_missing,
        "all cited analysis/release_gate/final/* and verdict paths resolve"
        if not final_ref_missing
        else f"{len(final_ref_missing)} cited release-gate evidence path(s) missing: "
        + ", ".join(sorted({e['path'] for e in final_ref_missing})),
        {"missing": final_ref_missing, "snapshot_resolved": snapshot_resolved},
    )
    # 8b. Known stale bare evidence filename: p85 ships host_build_ctest.json,
    # not host_build_tests.json.  Both prefixed and bare citations must not
    # point at the non-existent name.
    stale_host_hits = []
    for doc, act in active_lines_map.items():
        for lineno, line in act:
            if "host_build_tests.json" in line:
                stale_host_hits.append({
                    "doc": doc, "line": lineno, "excerpt": line.strip()[:200],
                })
    actual_ctest = audit.root / FINAL_DIR / "host_build_ctest.json"
    wrong_file = audit.root / FINAL_DIR / "host_build_tests.json"
    host_ok = not stale_host_hits or wrong_file.is_file()
    audit.required(
        "docs.host_build_evidence_filename", "docs", host_ok,
        "no active-doc citation of non-existent host_build_tests.json"
        if host_ok else f"{len(stale_host_hits)} active-doc citation(s) of host_build_tests.json; "
        f"p85 evidence ships host_build_ctest.json "
        f"(exists={actual_ctest.is_file()}, wrong_name_exists={wrong_file.is_file()})",
        {"occurrences": stale_host_hits,
         "host_build_ctest_json": actual_ctest.is_file(),
         "host_build_tests_json": wrong_file.is_file()},
    )

    audit.advisory(
        "docs.other_cited_paths", "docs", not analysis_missing and not other_missing,
        "no unresolved branch-only/template path citations"
        if not analysis_missing and not other_missing
        else f"{len(analysis_missing)} analysis path(s) and {len(other_missing)} other path(s) "
        "resolve only on other branches / snapshots",
        {"analysis_missing": analysis_missing, "other_missing": other_missing,
         "snapshot_resolved": snapshot_resolved},
    )

    # 9. archive safety
    gaps_text = texts.get(GAPS_DOC, "")
    arch_problems = []
    if not gaps_text:
        arch_problems.append("docs/RELEASE_GAPS.md missing")
    else:
        if archive.get("start_comment_line") is not None and archive.get("end_comment_line") is None:
            arch_problems.append("archive start marker without end marker")
        if archive.get("end_comment_line") is not None and archive.get("start_comment_line") is None:
            arch_problems.append("archive end marker without start marker")
        if archive.get("detected"):
            active_count = sum(
                1 for i, line in enumerate(gaps_text.splitlines(), 1)
                if not in_archive(archive, i) and line.strip()
            )
            entire_doc = active_count <= 2
            if entire_doc:
                head = "\n".join(gaps_text.splitlines()[:20])
                if "historical" not in head.lower():
                    arch_problems.append("whole-document archive is not labelled HISTORICAL in header")
                for target in ("project_status.md", "release_signoff.md", "RELEASE_NOTES.md"):
                    if target not in head:
                        arch_problems.append(f"whole-document archive header does not link {target}")
            else:
                # active section must still carry wave-5 truth
                if "wave-5" not in "\n".join(
                        line for i, line in enumerate(gaps_text.splitlines(), 1)
                        if not in_archive(archive, i)).lower():
                    arch_problems.append("active section of RELEASE_GAPS.md does not mention wave-5")
            arch_info = {
                "detected": True,
                "start_line": archive.get("start_line"),
                "end_line": archive.get("end_line"),
                "end_kind": archive.get("end_kind"),
                "methods": sorted({
                    k for k in ("start_comment_line", "end_comment_line",
                                "heading_line", "heading_kind") if archive.get(k)
                }),
                "active_nonblank_lines_outside_archive": active_count,
                "entire_document_archive": entire_doc,
            }
        else:
            arch_info = {"detected": False}
            if not gaps_text.startswith("# Release readiness"):
                arch_problems.append("RELEASE_GAPS.md has no archive and unexpected header")
    audit.required(
        "docs.release_gaps_archive_safety", "docs", not arch_problems,
        "RELEASE_GAPS.md historical archive markers balanced; current status pointers explicit"
        if not arch_problems else "; ".join(arch_problems),
        arch_info if gaps_text else None,
    )

    # 10. stale clean-room wording (advisory, archive-aware)
    stale_hits = []
    for rid, doc, rx, severity in STALE_RULES:
        if doc not in texts:
            continue
        for lineno, line in enumerate(texts[doc].splitlines(), 1):
            if doc == GAPS_DOC and in_archive(archive, lineno):
                continue
            if re.search(rx, line, re.I):
                stale_hits.append({
                    "rule": rid, "doc": doc, "line": lineno,
                    "severity": severity, "excerpt": line.strip()[:200],
                })
    if "README.md" in texts and "real_port_plan.md" not in texts["README.md"]:
        stale_hits.append({
            "rule": README_WAVE5_RULE[0], "doc": "README.md", "line": 0,
            "severity": README_WAVE5_RULE[2], "excerpt": "README does not mention real_port_plan.md",
        })
    audit.advisory(
        "docs.stale_cleanroom_wording", "docs", not stale_hits,
        "no stale clean-room / wave-4 wording remains in active docs"
        if not stale_hits else f"{len(stale_hits)} stale wording hit(s) remain in active docs",
        {"hits": stale_hits, "count": len(stale_hits)},
    )
    return {
        "signoff_table": {"rows": s_table["row_count"], "by_status": s_table["by_status"]},
        "device_testing_2_4_rows": dev["rows"],
        "stale_hits": len(stale_hits),
    }


def run_audit(root: Path) -> dict:
    root = root.resolve()
    audit = Audit(root)

    texts: dict[str, str] = {}
    for doc in AUDIT_DOCS:
        p = root / doc
        if p.is_file():
            audit.note_input(doc)
            texts[doc] = read_text(p)

    archive = detect_historical_archive(texts.get(GAPS_DOC, ""))
    verdict_info = check_verdict(audit, texts)
    manifest_info = check_manifest(audit, verdict_info)
    check_components(audit, verdict_info, manifest_info)
    truth_gate = check_truth_gate(audit, texts)
    check_signoff58(audit)
    check_artifacts(audit)
    check_wave5_register(audit)
    blocker_audit = check_blocker_audit(audit)
    docs_info = check_docs(audit, texts, archive, verdict_info, truth_gate, blocker_audit)

    # Optional: canonical evidence_manifest digest observation (advisory).
    manifest_rehash_ok = next(
        (c["ok"] for c in audit.checks if c["id"] == "evidence.manifest_rehash"), False
    )

    required = [c for c in audit.checks if c["severity"] == "required"]
    advisories = [c for c in audit.checks if c["severity"] == "advisory"]
    failed = [c for c in required if not c["ok"] and c["status"] != "SKIPPED"]
    flagged_adv = [c for c in advisories if not c["ok"] and c["status"] == "ADVISORY"]
    if failed:
        verdict = "FAIL"
        exit_code = 2
    elif flagged_adv:
        verdict = "PASS_WITH_ADVISORIES"
        exit_code = 0
    else:
        verdict = "PASS"
        exit_code = 0

    git_head = None
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if proc.returncode == 0:
            git_head = proc.stdout.strip()
    except OSError:
        git_head = None

    v = (verdict_info.get("data") or {}).get("verdict") or {} if verdict_info.get("present") else {}
    cg = (verdict_info.get("data") or {}).get("console_gates") or {} if verdict_info.get("present") else {}
    ba_summary = (blocker_audit or {}).get("summary") or {}

    report = {
        "schema": SCHEMA,
        "task": TASK,
        "helper": HELPER,
        "tree": {"head": git_head},
        "inputs": audit.inputs,
        "checks": audit.checks,
        "summary": {
            "verdict": verdict,
            "exit_code": exit_code,
            "required_total": len(required),
            "required_passed": len([c for c in required if c["ok"]]),
            "required_failed": len(failed),
            "failed_required_ids": [c["id"] for c in failed],
            "advisory_total": len(advisories),
            "advisory_flagged": len(flagged_adv),
            "flagged_advisory_ids": [c["id"] for c in flagged_adv],
            "skipped_checks": [c["id"] for c in audit.checks if c["status"] == "SKIPPED"],
            "console_gates": {
                "status": cg.get("status"),
                "pass": cg.get("gates_pass"),
                "pending": cg.get("gates_pending"),
                "fail": cg.get("gates_fail"),
            },
            "p85_verdict": {
                "status": v.get("status"),
                "exit_code": v.get("exit_code"),
                "release_ready": v.get("release_ready"),
                "blockers": len(v.get("blockers") or []),
            },
            "p85_blocker_audit": {
                "result": ba_summary.get("result"),
                "blockers_open_blocked": ba_summary.get("blockers_open_blocked"),
                "blockers_closed": ba_summary.get("blockers_closed"),
                "evidence_files_verified": ba_summary.get("evidence_files_verified"),
                "anchors_ok": ba_summary.get("anchors_ok"),
                "checks_required_passed": ba_summary.get("checks_required_passed"),
                "checks_required": ba_summary.get("checks_required"),
            } if blocker_audit else None,
            "docs": docs_info,
            "manifest_rehash_ok": manifest_rehash_ok,
        },
    }
    return report


def render(report: dict) -> str:
    return json.dumps(report, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="p94 agent-47 release-claims reconciliation checker")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--out", default="")
    parser.add_argument("--strict", action="store_true",
                        help="exit 2 also when only advisory checks are flagged")
    args = parser.parse_args(argv)
    root = Path(args.repo_root)
    try:
        report = run_audit(root)
    except Exception as exc:  # noqa: BLE001
        print(f"internal error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    text = render(report)
    s = report["summary"]
    print(
        f"RELEASE CLAIMS CHECK (agent-47, p94) tree={report['tree']['head']} "
        f"verdict={s['verdict']} required={s['required_passed']}/{s['required_total']} "
        f"advisory_flagged={s['advisory_flagged']}/{s['advisory_total']} "
        f"console={s['console_gates'].get('pass')}P/{s['console_gates'].get('pending')}Pending"
    )
    for c in report["checks"]:
        if c["status"] in ("FAIL", "ADVISORY"):
            print(f"  {c['status']:8s} {c['id']}: {c['detail']}")
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(text.encode("utf-8"))
        print(f"wrote {args.out} ({len(text.encode('utf-8'))} bytes sha256={sha256_bytes(text.encode('utf-8'))})")
    rc = s["exit_code"]
    if args.strict and s["verdict"] == "PASS_WITH_ADVISORIES":
        rc = 2
    return rc


if __name__ == "__main__":
    sys.exit(main())
