#!/usr/bin/env python3
"""p94 helper (agent-11): candidate docs/claims truth + p85 evidence audit.

This is an additive, read-only reconciliation audit.  It does NOT edit the
audited tree, re-run heavy builds, or grant release approval.  It checks that
the committed p85 release-gate evidence bundle is internally consistent and
that the current release-status documentation does not contradict that
evidence (for example, stale "no v2 release"/"p30 metadata only" claims, the
wrong verdict JSON path, or mismatched placeholder counts).

The audit is deterministic: no wall-clock time or host-specific path is
written to the JSON output.  Running it twice on the same tree produces
byte-identical output.

Exit codes:
  0  all evidence invariants hold and docs are consistent with the evidence
     (this means "documented truthfully", NOT release-ready)
  1  audit completed and found evidence inconsistencies and/or doc drift
  2  harness/input error (missing repository or required evidence files)

Target tree used for the committed evidence JSON:
  origin/agent-4/help-p95 @ 4440179280568a1768b338911d043c0b0d7c4d22
  (p85 evidence bundle + p20/p87/p16/etc. integration candidate)

Usage:
  python tools/ps4/release_gate/audit_p94_candidate_agent11.py \\
      --repo-root <candidate-worktree> --out <audit.json>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

SCHEMA = "dgps4.p94.candidate-truth-audit.v1"
TOOL = "tools/ps4/release_gate/audit_p94_candidate_agent11.py"
TASK = "p94"
HELPER = "agent-11"
SLICE = "candidate docs/claims truth + p85 evidence reconciliation audit"

VERDICT_PATH = "analysis/release_gate/final_verdict.json"
FINAL_DIR = "analysis/release_gate/final"
COMPONENTS_PATH = f"{FINAL_DIR}/components.json"
MANIFEST_PATH = f"{FINAL_DIR}/evidence_manifest.json"
TRUTH_GATE_PATH = f"{FINAL_DIR}/truth_gate.json"
LIVE_RELEASE_PATH = f"{FINAL_DIR}/live_release_verification_agent51.json"
BUNDLE_RELEASE_PATH = f"{FINAL_DIR}/bundle_release_verification_agent56.json"
P30_REFERENCE_PATH = f"{FINAL_DIR}/p30_reference_verify.json"
PLACEHOLDER_PATH = f"{FINAL_DIR}/wave5_no_placeholders.json"
HOST_BUILD_PATH = f"{FINAL_DIR}/host_build_ctest.json"
P28_AUDIT_PATH = f"{FINAL_DIR}/p28_runtime_audit.json"
DOC_AUDIT_PATH = f"{FINAL_DIR}/doc_audit_agent8.json"
WAVE5_REGISTER_PATH = "analysis/release_gaps_wave5.json"
# On the reconciled p94 branch the wave-5 gap register is frozen under the
# p85 snapshot overlay rather than kept at its pre-p94 analysis path.
WAVE5_REGISTER_CANDIDATES = (
    "analysis/release_gaps_wave5.json",
    "analysis/release_gate/p94_p85_snapshot/analysis/release_gaps_wave5.json",
    "analysis/release_gate/p94_p85_snapshot/release_gaps_wave5.json",
)

REQUIRED_EVIDENCE = [
    VERDICT_PATH,
    COMPONENTS_PATH,
    MANIFEST_PATH,
    TRUTH_GATE_PATH,
    LIVE_RELEASE_PATH,
    BUNDLE_RELEASE_PATH,
    P30_REFERENCE_PATH,
    PLACEHOLDER_PATH,
    HOST_BUILD_PATH,
    P28_AUDIT_PATH,
    DOC_AUDIT_PATH,
    WAVE5_REGISTER_PATH,
]

AUDITED_DOCS = [
    "README.md",
    "docs/project_status.md",
    "docs/RELEASE_GAPS.md",
    "docs/RELEASE_NOTES.md",
    "docs/ps4/real_port_plan.md",
    "docs/ps4/release_signoff.md",
    "docs/ps4/packaging.md",
    "docs/ps4/device_testing.md",
]

CANONICAL_STATUS_DOCS = [
    "README.md",
    "docs/project_status.md",
    "docs/RELEASE_GAPS.md",
    "docs/RELEASE_NOTES.md",
    "docs/ps4/real_port_plan.md",
    "docs/ps4/release_signoff.md",
]

VERDICT_PATH_DOCS = ["docs/RELEASE_GAPS.md", "docs/ps4/release_signoff.md"]

WRONG_VERDICT_PATH_RE = re.compile(
    r"analysis[\\/]+release_gate[\\/]+final[\\/]+release_gate_verdict\.json"
)
ACTUAL_VERDICT_PATH = "analysis/release_gate/final_verdict.json"
ARCHIVE_MARKER_START = "<!-- historical-wave4-q08-audit:start -->"
ARCHIVE_MARKER_END = "<!-- historical-wave4-q08-audit:end -->"
APPENDIX_HEADING_RE = re.compile(r"^#{1,6}\s+Appendix\b", re.IGNORECASE)

# "No final release exists" is TRUE while p85 is BLOCKED (only v2.0
# prereleases are published).  Flag only claims that the v2.0 artifacts
# themselves do not exist / are unpublished planning names.
NO_V2_PATTERNS = [
    re.compile(r"\bno\s+v2(?!\.\d)\b[^\n]{0,100}", re.IGNORECASE),
    re.compile(
        r"\bno\s+[`'\"]?(?:bundle-uniform720-v2|ps4-fake-pkg-v2\.0)[`'\"]?",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:bundle-uniform720-v2|ps4-fake-pkg-v2\.0)[^\n]{0,70}\bNOT PUBLISHED\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bWave-5 final release:\s*NOT PUBLISHED\b", re.IGNORECASE),
    re.compile(r"\bno such tag, asset\b", re.IGNORECASE),
    re.compile(r"\bplanning names only\b[^\n]{0,80}\bno such\b", re.IGNORECASE),
]

P30_STALE_PATTERNS = [
    re.compile(r"\bmetadata(?:/manifest)?\s+only\b", re.IGNORECASE),
    re.compile(r"\bmetadata-only\b", re.IGNORECASE),
    re.compile(r"\bno owner report\b", re.IGNORECASE),
    re.compile(r"\bp30\b[^\n]{0,80}\bno report\b", re.IGNORECASE),
    re.compile(r"\bno pushed (?:owner )?branch\b", re.IGNORECASE),
    re.compile(r"\bno payload(?:/release)?\b", re.IGNORECASE),
    re.compile(r"\bno v2 release\b", re.IGNORECASE),
    re.compile(r"\bnot delivered\b", re.IGNORECASE),
    re.compile(r"\bPLAN_ONLY\b", re.IGNORECASE),
]

P85_STALE_PATTERNS = [
    re.compile(
        r"\bp85\b[^\n]{0,80}\b(?:no (?:pushed |delivered )?owner branch|"
        r"has not delivered|no owner report|no report|no final signoff|"
        r"progress 0|0%|not delivered)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bno final gate\b[^\n]{0,50}\bp85\b", re.IGNORECASE),
    re.compile(
        r"\bfinal gate[^\n]{0,25}\bp85\b[^\n]{0,70}\b(?:not delivered|not complete|"
        r"no[^\n]{0,25}branch)\b",
        re.IGNORECASE,
    ),
]

# Dated changelog rows explicitly marked as superseded/historical describe the
# old snapshot on purpose and are not current-status claims.
SUPERSEDED_LINE_RE = re.compile(
    r"\bsuperseded\b|\bhistorical snapshot\b|\bretained as provenance\b",
    re.IGNORECASE,
)


class AuditHarnessError(RuntimeError):
    """Raised when the audit cannot run against the supplied tree."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(root: Path, rel: str) -> Any:
    path = root / rel
    if not path.is_file():
        raise AuditHarnessError(f"required evidence file missing: {rel}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 - report exact parsing failure
        raise AuditHarnessError(f"required evidence file is not valid JSON: {rel}: {exc}") from exc


def anchor_record(root: Path, rel: str) -> dict[str, Any]:
    path = root / rel
    if not path.is_file():
        return {"exists": False, "bytes": None, "sha256": None}
    data = path.read_bytes()
    return {"exists": True, "bytes": len(data), "sha256": sha256_bytes(data)}


def git_snapshot(root: Path) -> dict[str, Any]:
    def run_git(*args: str) -> str | None:
        try:
            proc = subprocess.run(
                ["git", *args],
                cwd=str(root),
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        if proc.returncode != 0:
            return None
        return proc.stdout.strip()

    head = run_git("rev-parse", "HEAD")
    if not head:
        return {"head": None, "branch": None, "commit_utc": None, "dirty": None}
    branch = run_git("rev-parse", "--abbrev-ref", "HEAD")
    commit_utc = run_git("log", "-1", "--format=%cI")
    status_text = run_git("status", "--porcelain")
    return {
        "head": head,
        "branch": branch,
        "commit_utc": commit_utc,
        "dirty": bool(status_text) if status_text is not None else None,
    }


def active_doc_lines(lines: list[str]) -> list[tuple[int, str, bool]]:
    """Return (1-based line number, text, archived) for every line.

    The wave-4 q08 appendix in docs/RELEASE_GAPS.md is historical material and
    is excluded from current-status claim checks.  Both HTML comment markers
    and an Appendix heading are recognized; the appendix heading extends to
    end-of-file, matching the p32/p94 archive convention.
    """
    out: list[tuple[int, str, bool]] = []
    in_marker = False
    appendix_to_eof = False
    for idx, line in enumerate(lines, 1):
        if ARCHIVE_MARKER_START in line:
            in_marker = True
        if not appendix_to_eof and APPENDIX_HEADING_RE.match(line):
            appendix_to_eof = True
        archived = in_marker or appendix_to_eof
        out.append((idx, line, archived))
        if ARCHIVE_MARKER_END in line:
            in_marker = False
    return out


def extract_placeholder_line_counts(line: str) -> dict[str, int] | None:
    # Two textual forms exist in the docs:
    #   "44 blockers + 41 warnings = 85 findings, 213 files"
    #   "files_scanned=213 blockers=44 warnings=41 findings=85"
    # The first has one "=" that is a sum separator ("warnings = 85 findings"),
    # so only switch to label=value parsing when at least two metric
    # assignments are present.
    assignment_hits = re.findall(
        r"\b(?:blockers?|warnings?|findings?)\s*[=:]\s*\d+", line, re.IGNORECASE
    )
    use_assignments = len(assignment_hits) >= 2

    def count(label: str) -> int | None:
        if use_assignments:
            pat = rf"\b{label}s?\s*[=:]\s*(\d+)"
        else:
            pat = rf"(\d+)\s+{label}s?\b"
        m = re.search(pat, line, re.IGNORECASE)
        return int(m.group(1)) if m else None

    files_scanned = None
    if use_assignments:
        m = re.search(r"\bfiles(?:_scanned)?\s*[=:]\s*(\d+)", line, re.IGNORECASE)
    else:
        m = re.search(r"(\d+)\s+files\b", line, re.IGNORECASE)
    if m:
        files_scanned = int(m.group(1))
    blockers = count("blocker")
    warnings = count("warning")
    findings = count("finding")
    if None in (blockers, warnings, findings, files_scanned):
        return None
    return {
        "blockers": blockers,  # type: ignore[dict-item]
        "warnings": warnings,  # type: ignore[dict-item]
        "findings": findings,  # type: ignore[dict-item]
        "files_scanned": files_scanned,  # type: ignore[dict-item]
    }


def matches_p30_stale(line: str) -> bool:
    for m in re.finditer(r"\bp30\b", line, re.IGNORECASE):
        tail = line[m.start() :]
        window = tail[:200]
        # Ignore a stale phrase that belongs to a different task id that
        # appears between p30 and the phrase (e.g. "p30 ... p28 branch has no
        # report").
        first_other = re.search(r"\bp(?!30)\d{2}\b", window[len("p30") :])
        for pat in P30_STALE_PATTERNS:
            pm = pat.search(window)
            if pm and (first_other is None or pm.start() <= len("p30") + first_other.start()):
                return True
    return False


def matches_p85_stale(line: str) -> bool:
    if P85_STALE_PATTERNS[0].search(line):
        return True
    return any(pat.search(line) for pat in P85_STALE_PATTERNS[1:])


def is_provenance_only(annotated: list[tuple[int, str, bool]]) -> bool:
    """True when a doc is only a title/blank wrapper around archived history."""
    active_nonempty = [line for _, line, archived in annotated if not archived and line.strip()]
    archived_nonempty = [line for _, line, archived in annotated if archived and line.strip()]
    return len(active_nonempty) <= 2 and bool(archived_nonempty)


def finding(
    rule_id: str,
    doc: str,
    line: int | None,
    excerpt: str,
    message: str,
    correction: str,
) -> dict[str, Any]:
    return {
        "id": rule_id,
        "severity": "error",
        "doc": doc,
        "line": line,
        "excerpt": excerpt.strip()[:280],
        "message": message,
        "correction": correction,
    }


def evaluate(root: Path) -> dict[str, Any]:
    if not root.is_dir():
        raise AuditHarnessError(f"repository root does not exist: {root}")

    # Load required evidence first; absence is a harness error (exit 2).
    vdoc = read_json(root, VERDICT_PATH)
    comps_doc = read_json(root, COMPONENTS_PATH)
    manifest_doc = read_json(root, MANIFEST_PATH)
    truth_doc = read_json(root, TRUTH_GATE_PATH)
    live_doc = read_json(root, LIVE_RELEASE_PATH)
    bundle_doc = read_json(root, BUNDLE_RELEASE_PATH)
    p30_doc = read_json(root, P30_REFERENCE_PATH)
    placeholder_doc = read_json(root, PLACEHOLDER_PATH)
    host_doc = read_json(root, HOST_BUILD_PATH)
    p28_doc = read_json(root, P28_AUDIT_PATH)
    doc_audit_doc = read_json(root, DOC_AUDIT_PATH)
    register_path = next(
        (rel for rel in WAVE5_REGISTER_CANDIDATES if (root / rel).is_file()),
        WAVE5_REGISTER_PATH,
    )
    register_doc = read_json(root, register_path)

    git = git_snapshot(root)
    required_paths = [
        rel for rel in REQUIRED_EVIDENCE if rel != WAVE5_REGISTER_PATH
    ] + [register_path]
    anchors = {
        rel: anchor_record(root, rel)
        for rel in sorted(set(required_paths + AUDITED_DOCS))
    }

    verdict = vdoc.get("verdict", {})
    v_components = vdoc.get("components", [])
    console = vdoc.get("console_gates", {})
    c_components = comps_doc.get("components", [])
    c_by_id = {c.get("id"): c for c in c_components}
    v_by_id = {c.get("id"): c for c in v_components}

    verdict_blockers = verdict.get("blockers", [])
    blocker_prefixes = Counter()
    for b in verdict_blockers:
        m = re.match(r"^\[([^\]]+)\]", b)
        blocker_prefixes[m.group(1) if m else "unprefixed"] += 1

    live_verdict = live_doc.get("verdict", {})
    pkg_info = (live_doc.get("pkg_release") or {}).get("build_info", {})
    runtime_gap = live_doc.get("runtime_gap", {})
    live_elf_sha = pkg_info.get("elf_sha256")
    gap_elf_sha = runtime_gap.get("published_elf_sha256")

    placeholder_summary = placeholder_doc.get("summary", {})
    host_ctest = host_doc.get("ctest_final", {})
    truth_verdict = truth_doc.get("verdict", {})
    p30_verdict = p30_doc.get("verdict")
    p30_counts = p30_doc.get("counts", {})
    bundle_verdict = bundle_doc.get("verdict", {})
    bundle_summary = bundle_doc.get("summary", {})
    p28_status = p28_doc.get("status")
    register_counts = register_doc.get("counts", {})

    # ------------------------------------------------------------------
    # Evidence facts summary (compact, machine-readable)
    # ------------------------------------------------------------------
    facts: dict[str, Any] = {
        "verdict": {
            "path": VERDICT_PATH,
            "schema": vdoc.get("schema"),
            "generated_utc": vdoc.get("generated_utc"),
            "tree": vdoc.get("tree", {}),
            "status": verdict.get("status"),
            "exit_code": verdict.get("exit_code"),
            "release_ready": verdict.get("release_ready"),
            "host_checks_passed": verdict.get("host_checks_passed"),
            "blocker_count": len(verdict_blockers),
            "blockers_by_component": dict(sorted(blocker_prefixes.items())),
            "components": {
                "count": len(v_components),
                "by_status": dict(sorted(Counter(c.get("status") for c in v_components).items())),
            },
            "console_gates": {
                "status": console.get("status"),
                "pass": console.get("gates_pass"),
                "pending": console.get("gates_pending"),
                "fail": console.get("gates_fail"),
                "row_count": len(console.get("rows", [])),
                "console_pending_keys": len(verdict.get("console_pending", [])),
            },
        },
        "components_bundle": {
            "schema": comps_doc.get("schema"),
            "generated_utc": comps_doc.get("generated_utc"),
            "tree_label": comps_doc.get("tree_label"),
            "count": len(c_components),
            "by_status": dict(sorted(Counter(c.get("status") for c in c_components).items())),
            "blocker_total": sum(len(c.get("blockers", [])) for c in c_components),
            "evidence_file_entries": len(comps_doc.get("evidence_files", [])),
        },
        "evidence_manifest": {
            "schema": manifest_doc.get("schema"),
            "generated_utc": manifest_doc.get("generated_utc"),
            "declared_file_count": manifest_doc.get("file_count"),
            "entry_count": len(manifest_doc.get("files", [])),
        },
        "truth_gate": {
            "schema": truth_doc.get("schema"),
            "generated_utc": truth_doc.get("generated_utc"),
            "status": truth_verdict.get("status"),
            "exit_code": truth_verdict.get("exit_code"),
            "truth_error_count": truth_verdict.get("truth_error_count"),
            "doc_counts": truth_verdict.get("doc_counts"),
            "verified_passes": truth_verdict.get("verified_passes"),
            "pending_rows": truth_verdict.get("pending_rows"),
        },
        "host_build_evidence": {
            "generated_utc": host_doc.get("generated_utc"),
            "tests_passed": host_ctest.get("tests_passed"),
            "tests_failed": host_ctest.get("tests_failed"),
            "tests_total": host_ctest.get("tests_total"),
            "exit_code": host_ctest.get("exit_code"),
            "host_build_note": host_doc.get("host_build_note"),
        },
        "no_placeholder_evidence": {
            "summary": {
                "status": placeholder_summary.get("status"),
                "rules": placeholder_summary.get("rules"),
                "rules_triggered": placeholder_summary.get("rules_triggered"),
                "blockers": placeholder_summary.get("blockers"),
                "warnings": placeholder_summary.get("warnings"),
                "findings": placeholder_summary.get("findings"),
                "files_scanned": placeholder_summary.get("files_scanned"),
            }
        },
        "release_artifacts": {
            "live_status": live_verdict.get("status"),
            "live_exit_code": live_verdict.get("exit_code"),
            "bundle_release_verified": live_verdict.get("bundle_release_verified"),
            "pkg_release_verified": live_verdict.get("pkg_release_verified"),
            "live_assets_verified": live_verdict.get("live_assets_verified"),
            "published_pkg_contains_final_runtime": live_verdict.get(
                "published_pkg_contains_final_runtime"
            ),
            "repack_required": live_verdict.get("repack_required"),
            "published_elf_sha256": live_elf_sha,
            "published_elf_bytes": pkg_info.get("elf_bytes"),
            "published_eboot_sha256": pkg_info.get("eboot_sha256"),
            "published_pkg_sha256": pkg_info.get("pkg_sha256"),
            "published_pkg_bytes": pkg_info.get("pkg_bytes"),
            "runtime_gap_elf_sha256": gap_elf_sha,
            "bundle_release_verification": {
                "status": bundle_verdict.get("status"),
                "checks_passed": bundle_summary.get("checks_passed"),
                "checks_total": bundle_summary.get("checks_total"),
                "assets_verified": bundle_summary.get("assets_verified"),
            },
            "p30_reference_verify": {
                "verdict": p30_verdict,
                "counts": p30_counts,
            },
        },
        "p28_runtime_audit": {
            "status": p28_status,
            "branch": p28_doc.get("branch"),
            "tip": p28_doc.get("tip"),
            "report_present": p28_doc.get("report_present"),
            "candidate_tree_has_p28_modules": p28_doc.get("candidate_tree_has_p28_modules"),
            "blocker_count": len(p28_doc.get("blockers", [])),
        },
        "wave5_register": {
            "path": register_path,
            "schema": register_doc.get("schema"),
            "generated_utc": register_doc.get("generated_utc"),
            "subsystems_total": register_counts.get("subsystems_total"),
            "remaining_items_total": register_counts.get("remaining_items_total"),
            "branch_report_gaps_total": register_counts.get("branch_report_gaps_total"),
            "rejected_inflated_claims_total": register_counts.get(
                "rejected_inflated_claims_total"
            ),
            "hardware_gates_pass": register_counts.get("hardware_gates_pass"),
            "hardware_gates_pending": register_counts.get("hardware_gates_pending"),
            "hardware_gates_fail": register_counts.get("hardware_gates_fail"),
            "release_ready": (register_doc.get("release_verdict") or {}).get("release_ready"),
        },
        "historical_doc_audit_evidence": {
            "generated_utc": doc_audit_doc.get("generated_utc"),
            "audited_tree": doc_audit_doc.get("audited_tree"),
            "stale_claim_hits": doc_audit_doc.get("summary", {}).get("stale_claim_hits"),
            "note": "historical p85 snapshot evidence; not a live audit of the target tree",
        },
    }

    # ------------------------------------------------------------------
    # Evidence invariant checks (independent of docs)
    # ------------------------------------------------------------------
    checks: list[dict[str, Any]] = []

    def add_check(check_id: str, ok: bool, detail: str, **extra: Any) -> None:
        record: dict[str, Any] = {"id": check_id, "ok": bool(ok), "detail": detail}
        record.update(extra)
        checks.append(record)

    # 1. Manifest integrity
    manifest_entries = manifest_doc.get("files", [])
    manifest_mismatches: list[dict[str, Any]] = []
    listed_names: set[str] = set()
    for entry in manifest_entries:
        rel = entry.get("path")
        if not isinstance(rel, str):
            manifest_mismatches.append({"path": rel, "reason": "invalid_entry"})
            continue
        listed_names.add(rel)
        p = root / FINAL_DIR / rel
        if not p.is_file():
            manifest_mismatches.append({"path": rel, "reason": "missing"})
            continue
        size = p.stat().st_size
        digest = sha256_file(p)
        if size != entry.get("bytes") or digest != entry.get("sha256"):
            manifest_mismatches.append(
                {
                    "path": rel,
                    "reason": "hash_or_size_mismatch",
                    "expected_bytes": entry.get("bytes"),
                    "actual_bytes": size,
                    "expected_sha256": entry.get("sha256"),
                    "actual_sha256": digest,
                }
            )
    final_dir = root / FINAL_DIR
    on_disk = sorted(p.name for p in final_dir.iterdir() if p.is_file()) if final_dir.is_dir() else []
    unlisted = sorted(name for name in on_disk if name not in listed_names)
    manifest_ok = (
        len(manifest_entries) == manifest_doc.get("file_count")
        and len(manifest_entries) > 0
        and not manifest_mismatches
    )
    add_check(
        "evidence_manifest_integrity",
        manifest_ok,
        (
            f"{len(manifest_entries)} manifest entries checked, "
            f"{len(manifest_mismatches)} mismatch(es), {len(unlisted)} unlisted file(s)"
        ),
        files_checked=len(manifest_entries),
        mismatches=manifest_mismatches,
        unlisted_files=unlisted,
    )

    # 2. Verdict components vs components.json (13 declared + evidence_integrity)
    component_mismatches: list[str] = []
    for cid, comp in c_by_id.items():
        vc = v_by_id.get(cid)
        if vc is None:
            component_mismatches.append(f"{cid}: missing from final_verdict.json components")
            continue
        if vc.get("status") != comp.get("status"):
            component_mismatches.append(
                f"{cid}: status {comp.get('status')} vs verdict {vc.get('status')}"
            )
        if vc.get("blockers", []) != comp.get("blockers", []):
            component_mismatches.append(f"{cid}: blocker list differs between files")
    expected_verdict_blockers = [
        f"[{comp.get('id')}] {b}"
        for comp in c_components
        for b in comp.get("blockers", [])
    ]
    if expected_verdict_blockers != verdict_blockers:
        component_mismatches.append(
            "final_verdict.json blocker list does not equal the prefixed component blockers"
        )
    ev_int = v_by_id.get("evidence_integrity")
    if ev_int is None or ev_int.get("status") != "PASS" or ev_int.get("blockers"):
        component_mismatches.append("evidence_integrity component is missing/PASS condition unmet")
    if len(v_components) != len(c_components) + 1:
        component_mismatches.append(
            f"verdict components={len(v_components)} expected components.json count + 1"
        )
    add_check(
        "verdict_components_match_components_json",
        not component_mismatches,
        (
            f"{len(c_components)} declared components + evidence_integrity; "
            f"{len(verdict_blockers)} prefixed blockers; "
            f"{len(component_mismatches)} mismatch(es)"
        ),
        mismatches=component_mismatches,
    )

    # 3. Console gate rows/counts/keys
    rows = console.get("rows", [])
    row_status = Counter(r.get("status") for r in rows if isinstance(r, dict))
    row_keys = [r.get("key") for r in rows if isinstance(r, dict) and r.get("status") == "PENDING"]
    row_numbers = sorted(r.get("number") for r in rows if isinstance(r, dict))
    console_errors: list[str] = []
    if len(rows) != 12:
        console_errors.append(f"expected 12 console gate rows, got {len(rows)}")
    if row_numbers != list(range(1, len(rows) + 1)):
        console_errors.append(f"gate row numbers not consecutive from 1: {row_numbers}")
    if console.get("gates_pass") != row_status.get("PASS", 0):
        console_errors.append("gates_pass does not match PASS rows")
    if console.get("gates_pending") != row_status.get("PENDING", 0):
        console_errors.append("gates_pending does not match PENDING rows")
    if console.get("gates_fail") != row_status.get("FAIL", 0):
        console_errors.append("gates_fail does not match FAIL rows")
    if verdict.get("console_pending", []) != row_keys:
        console_errors.append("console_pending key list does not match PENDING rows")
    add_check(
        "verdict_console_gates_consistent",
        not console_errors,
        (
            f"{len(rows)} rows; pass={console.get('gates_pass')} "
            f"pending={console.get('gates_pending')} fail={console.get('gates_fail')}"
        ),
        errors=console_errors,
    )

    # 4. Truth gate vs verdict
    truth_errors: list[str] = []
    doc_counts = truth_verdict.get("doc_counts", {})
    expected_doc_counts = {
        "pass": console.get("gates_pass"),
        "pending": console.get("gates_pending"),
        "fail": console.get("gates_fail"),
    }
    for key, expected_value in expected_doc_counts.items():
        if doc_counts.get(key) != expected_value:
            truth_errors.append(
                f"truth doc_counts[{key!r}]={doc_counts.get(key)} != verdict {expected_value}"
            )
    if doc_counts.get("unknown", 0) != 0:
        truth_errors.append(f"truth doc_counts has unknown rows: {doc_counts.get('unknown')}")
    if truth_verdict.get("truth_error_count") != 0 or truth_doc.get("truth_errors"):
        truth_errors.append("truth gate reports truth_error_count/truth_errors")
    if truth_verdict.get("verified_passes") != console.get("gates_pass"):
        truth_errors.append("truth gate verified_passes differs from verdict gates_pass")
    if str(truth_verdict.get("status", "")).lower() != str(console.get("status", "")).lower():
        truth_errors.append(
            f"truth gate status {truth_verdict.get('status')} != console status {console.get('status')}"
        )
    add_check(
        "truth_gate_matches_verdict",
        not truth_errors,
        (
            f"truth status={truth_verdict.get('status')} doc_counts={doc_counts} "
            f"truth_errors={truth_verdict.get('truth_error_count')}"
        ),
        errors=truth_errors,
    )

    # 5. Placeholder evidence vs no_placeholder component summary
    placeholder_errors: list[str] = []
    pcomp = c_by_id.get("no_placeholder", {})
    psummary = pcomp.get("summary", "")
    if placeholder_summary.get("blockers") is None:
        placeholder_errors.append("wave5_no_placeholders.json summary missing counts")
    else:
        expected_phrase = (
            f"{placeholder_summary.get('blockers')} blockers + "
            f"{placeholder_summary.get('warnings')} warnings = "
            f"{placeholder_summary.get('findings')} findings"
        )
        if expected_phrase not in psummary:
            placeholder_errors.append(
                f"components.json no_placeholder summary lacks '{expected_phrase}'"
            )
        files_phrase = f"{placeholder_summary.get('files_scanned')} files"
        if files_phrase not in psummary:
            placeholder_errors.append(
                f"components.json no_placeholder summary lacks '{files_phrase}'"
            )
        expected_component_status = (
            "FAIL" if placeholder_summary.get("status") == "FAIL" else "PASS"
        )
        if pcomp.get("status") != expected_component_status:
            placeholder_errors.append(
                f"component status {pcomp.get('status')} != expected {expected_component_status}"
            )
    add_check(
        "placeholder_evidence_matches_component",
        not placeholder_errors,
        (
            f"strict scan status={placeholder_summary.get('status')} "
            f"findings={placeholder_summary.get('findings')} "
            f"files={placeholder_summary.get('files_scanned')}"
        ),
        errors=placeholder_errors,
    )

    # 6. Host build evidence vs host_build_tests component summary
    host_errors: list[str] = []
    hcomp = c_by_id.get("host_build_tests", {})
    hsummary = hcomp.get("summary", "")
    passed = host_ctest.get("tests_passed")
    total = host_ctest.get("tests_total")
    failed = host_ctest.get("tests_failed")
    if None in (passed, total, failed):
        host_errors.append("host_build_ctest.json ctest_final counts missing")
    else:
        if passed + failed != total:
            host_errors.append(f"ctest counts inconsistent: {passed}+{failed} != {total}")
        expected_ctest = f"ctest {passed}/{total} PASSED"
        if expected_ctest not in hsummary:
            host_errors.append(f"host_build_tests summary lacks '{expected_ctest}'")
        if hcomp.get("status") == "PASS" and (failed != 0 or host_ctest.get("exit_code") != 0):
            host_errors.append("host_build_tests claims PASS but ctest exit/counts are not pass")
    add_check(
        "host_build_evidence_matches_component",
        not host_errors,
        f"ctest {passed}/{total} passed, {failed} failed (committed evidence)",
        errors=host_errors,
    )

    # 7. Release/repack cross-artifact consistency
    rel_errors: list[str] = []
    if live_verdict.get("repack_required"):
        if live_verdict.get("published_pkg_contains_final_runtime") is not False:
            rel_errors.append("repack_required=true but published_pkg_contains_final_runtime is not false")
        if c_by_id.get("release_artifacts", {}).get("status") != "BLOCKED":
            rel_errors.append("repack_required=true but release_artifacts component is not BLOCKED")
        if live_elf_sha:
            if gap_elf_sha != live_elf_sha:
                rel_errors.append("runtime_gap published_elf_sha256 differs from pkg build_info elf_sha256")
            if live_elf_sha not in json.dumps(verdict):
                rel_errors.append("published packaged ELF sha256 is absent from final_verdict.json")
        if not re.search(r"repack|v2\.1", json.dumps(verdict), re.IGNORECASE):
            rel_errors.append("final_verdict.json has no repack/v2.1 blocker")
    if live_verdict.get("bundle_release_verified") and bundle_verdict.get("status") != "PASS":
        rel_errors.append("live bundle_release_verified=true but bundle release verification is not PASS")
    if live_verdict.get("pkg_release_verified") and p30_verdict != "PASS":
        rel_errors.append("live pkg_release_verified=true but p30 reference verify is not PASS")
    add_check(
        "release_evidence_consistent",
        not rel_errors,
        (
            f"live={live_verdict.get('status')} repack_required={live_verdict.get('repack_required')} "
            f"pkg_elf={live_elf_sha}"
        ),
        errors=rel_errors,
    )

    # 8. p28 runtime audit vs p28_runtime component
    p28_errors: list[str] = []
    p28_comp = c_by_id.get("p28_runtime", {})
    if p28_comp.get("status") != p28_status:
        p28_errors.append(f"component status {p28_comp.get('status')} != audit status {p28_status}")
    if p28_comp.get("blockers", []) != p28_doc.get("blockers", []):
        p28_errors.append("component blockers differ from p28_runtime_audit.json blockers")
    add_check(
        "p28_audit_matches_component",
        not p28_errors,
        f"p28 audit status={p28_status} blockers={len(p28_doc.get('blockers', []))}",
        errors=p28_errors,
    )

    # ------------------------------------------------------------------
    # Documentation reconciliation checks
    # ------------------------------------------------------------------
    findings: list[dict[str, Any]] = []
    doc_texts: dict[str, list[tuple[int, str, bool]]] = {}
    doc_full_text: dict[str, str] = {}
    doc_active_text: dict[str, str] = {}

    for doc in AUDITED_DOCS:
        path = root / doc
        if not path.is_file():
            findings.append(
                finding(
                    "DOC_REQUIRED_MISSING",
                    doc,
                    None,
                    "",
                    "required release-status document is missing",
                    "restore the document or update the audited-doc list deliberately",
                )
            )
            doc_texts[doc] = []
            doc_full_text[doc] = ""
            doc_active_text[doc] = ""
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        doc_full_text[doc] = text
        annotated = active_doc_lines(lines)
        doc_texts[doc] = annotated
        doc_active_text[doc] = "\n".join(line for _, line, archived in annotated if not archived)

    live_assets_published = bool(
        live_verdict.get("pkg_release_verified") or live_verdict.get("bundle_release_verified")
    )
    repack_required = bool(live_verdict.get("repack_required"))
    published_elf_sha = live_elf_sha or "unknown"

    # Wrong verdict path / missing canonical actual verdict path
    for doc in AUDITED_DOCS:
        for lineno, line, archived in doc_texts.get(doc, []):
            if archived:
                continue
            if WRONG_VERDICT_PATH_RE.search(line):
                findings.append(
                    finding(
                        "DOC_VERDICT_PATH_WRONG",
                        doc,
                        lineno,
                        line,
                        "references nonexistent analysis/release_gate/final/release_gate_verdict.json; "
                        "the committed verdict is at analysis/release_gate/final_verdict.json",
                        "replace the path with analysis/release_gate/final_verdict.json",
                    )
                )

    provenance_only_docs = {
        doc
        for doc in AUDITED_DOCS
        if doc_texts.get(doc) is not None and is_provenance_only(doc_texts.get(doc, []))
    }

    for doc in VERDICT_PATH_DOCS:
        active = doc_active_text.get(doc, "")
        if doc in provenance_only_docs:
            continue
        if doc_full_text.get(doc, "") and ACTUAL_VERDICT_PATH not in active:
            findings.append(
                finding(
                    "DOC_VERDICT_PATH_MISSING",
                    doc,
                    None,
                    "",
                    f"does not cite the actual committed verdict path {ACTUAL_VERDICT_PATH}",
                    f"cite {ACTUAL_VERDICT_PATH} (the file is absent from final/)",
                )
            )

    # Stale release-published / p30 / p85 claims, per active line.
    for doc in AUDITED_DOCS:
        for lineno, line, archived in doc_texts.get(doc, []):
            if archived or SUPERSEDED_LINE_RE.search(line):
                continue
            if live_assets_published and any(pat.search(line) for pat in NO_V2_PATTERNS):
                findings.append(
                    finding(
                        "DOC_STALE_NO_V2_RELEASE",
                        doc,
                        lineno,
                        line,
                        "claims there is no v2 release/published v2 artifact, but committed "
                        "live release evidence verifies published v2.0 artifacts "
                        f"({live_verdict.get('status')})",
                        "record published ps4-fake-pkg-v2.0 / bundle-uniform720-v2 v2.0 artifacts "
                        "as verified (published package embeds p21 ELF "
                        f"{published_elf_sha[:8]}..., v2.1 repack pending)",
                    )
                )
            if live_assets_published and matches_p30_stale(line):
                findings.append(
                    finding(
                        "DOC_STALE_P30_INCOMPLETE",
                        doc,
                        lineno,
                        line,
                        "describes p30 as metadata-only / no report / no pushed branch while "
                        "p30 is integrated in the candidate and its v2.0 releases are live-verified",
                        "update p30 to merged/integrated with v2.0 published verified artifacts "
                        "and v2.1 runtime repack still pending",
                    )
                )
            if matches_p85_stale(line):
                findings.append(
                    finding(
                        "DOC_STALE_P85_INCOMPLETE",
                        doc,
                        lineno,
                        line,
                        "claims p85 has no branch/report/final gate, but final_verdict.json and "
                        "reports/tasks/p85.md are present on the candidate",
                        "update p85 status to delivered gate evidence: verdict "
                        f"{verdict.get('status')} (exit {verdict.get('exit_code')}), "
                        f"{len(verdict_blockers)} blockers, console gates "
                        f"{console.get('gates_pending')} PENDING",
                    )
                )

    # Placeholder counts claimed in docs vs committed wave5_no_placeholders.json
    expected_placeholder = {
        "blockers": placeholder_summary.get("blockers"),
        "warnings": placeholder_summary.get("warnings"),
        "findings": placeholder_summary.get("findings"),
        "files_scanned": placeholder_summary.get("files_scanned"),
    }
    if all(v is not None for v in expected_placeholder.values()):
        for doc in AUDITED_DOCS:
            for lineno, line, archived in doc_texts.get(doc, []):
                if archived or SUPERSEDED_LINE_RE.search(line):
                    continue
                # Only compare current/candidate claims, not frozen snapshots or
                # other task branches (main b4cdd43=211 files, p35/p18/etc.).
                if re.search(r"\borigin/|\bmain\b", line, re.IGNORECASE):
                    continue
                claimed = extract_placeholder_line_counts(line)
                if claimed is None:
                    continue
                diffs = {
                    k: {"doc": claimed[k], "evidence": expected_placeholder[k]}
                    for k in ("blockers", "warnings", "findings", "files_scanned")
                    if claimed[k] != expected_placeholder[k]
                }
                if diffs:
                    diffs_text = ", ".join(
                        f"{k} doc={v['doc']} evidence={v['evidence']}" for k, v in diffs.items()
                    )
                    findings.append(
                        finding(
                            "DOC_PLACEHOLDER_COUNT_MISMATCH",
                            doc,
                            lineno,
                            line,
                            "wave-5 no-placeholder gate counts disagree with committed "
                            f"wave5_no_placeholders.json ({diffs_text})",
                            "match committed wave5_no_placeholders.json or regenerate the "
                            "evidence bundle and update all counts together",
                        )
                    )

    # Canonical status docs must state the current evidence facts.
    status_word = str(verdict.get("status", ""))
    blocker_count = len(verdict_blockers)
    gates_pending = int(console.get("gates_pending") or 0)
    gates_pass = int(console.get("gates_pass") or 0)
    for doc in CANONICAL_STATUS_DOCS:
        if doc in provenance_only_docs:
            continue
        active = doc_active_text.get(doc, "")
        if not active:
            continue
        if status_word and not re.search(rf"\b{re.escape(status_word)}\b", active, re.IGNORECASE):
            findings.append(
                finding(
                    "DOC_CANONICAL_VERDICT_STATUS_MISSING",
                    doc,
                    None,
                    "",
                    f"does not state the current release-gate verdict status {status_word}",
                    f"state verdict {status_word} from {VERDICT_PATH}",
                )
            )
        if blocker_count:
            pat = re.compile(
                rf"\b{blocker_count}\b[^\n]{{0,50}}\bblockers?\b|"
                rf"\bblockers?\b[^\n]{{0,30}}\b{blocker_count}\b",
                re.IGNORECASE,
            )
            if not pat.search(active):
                findings.append(
                    finding(
                        "DOC_CANONICAL_BLOCKER_COUNT_MISSING",
                        doc,
                        None,
                        "",
                        f"does not state the current {blocker_count} release-gate blocker(s)",
                        f"state {blocker_count} explicit blockers from {VERDICT_PATH}",
                    )
                )
        if gates_pending:
            pat = re.compile(
                rf"\b{gates_pending}\b[^\n]{{0,50}}\bPENDING\b|"
                rf"\bPENDING\b[^\n]{{0,30}}\b{gates_pending}\b",
                re.IGNORECASE,
            )
            if not pat.search(active):
                findings.append(
                    finding(
                        "DOC_CANONICAL_CONSOLE_PENDING_MISSING",
                        doc,
                        None,
                        "",
                        f"does not state the current {gates_pending} PENDING console hardware gates",
                        f"state {gates_pass} PASS / {gates_pending} PENDING / "
                        f"{console.get('gates_fail')} FAIL and that no console evidence exists",
                    )
                )
        if repack_required and not re.search(r"\b(?:v2\.1|repack)\b", active, re.IGNORECASE):
            findings.append(
                finding(
                    "DOC_CANONICAL_REPACK_STATUS_MISSING",
                    doc,
                    None,
                    "",
                    "does not state that published v2.0 artifacts still require a v2.1 "
                    f"runtime repack (packaged ELF {published_elf_sha[:8]}...)",
                    "state v2.0 published/verified but v2.1 runtime repack pending",
                )
            )
        if live_assets_published and not re.search(
            r"ps4-fake-pkg-v2\.0|bundle-uniform720-v2|v2\.0", active, re.IGNORECASE
        ):
            findings.append(
                finding(
                    "DOC_CANONICAL_PUBLISHED_V2_MISSING",
                    doc,
                    None,
                    "",
                    "does not mention the published v2.0 release artifacts verified by "
                    "live_release_verification_agent51.json",
                    "name published ps4-fake-pkg-v2.0 and bundle-uniform720-v2 (v2.0) "
                    "with their verified status and v2.1 repack pending",
                )
            )

    # Sign-off table must match evidence console gate counts.
    signoff_doc = "docs/ps4/release_signoff.md"
    table_rows: list[dict[str, Any]] = []
    for lineno, line, archived in doc_texts.get(signoff_doc, []):
        if archived:
            continue
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if len(cells) >= 5 and cells[0].isdigit() and cells[2] in {"PASS", "PENDING", "FAIL"}:
            table_rows.append(
                {"line": lineno, "number": int(cells[0]), "status": cells[2]}
            )
    table_status = Counter(r["status"] for r in table_rows)
    expected_table_status = Counter(
        {
            "PASS": int(console.get("gates_pass") or 0),
            "PENDING": int(console.get("gates_pending") or 0),
            "FAIL": int(console.get("gates_fail") or 0),
        }
    )
    table_numbers = sorted(r["number"] for r in table_rows)
    signoff_errors: list[str] = []
    if len(table_rows) != len(rows):
        signoff_errors.append(f"table has {len(table_rows)} rows, evidence has {len(rows)} gates")
    if table_numbers != list(range(1, len(rows) + 1)):
        signoff_errors.append(f"table gate numbers not 1..{len(rows)}: {table_numbers}")
    if table_status != expected_table_status:
        signoff_errors.append(
            f"table statuses {dict(table_status)} != evidence {dict(expected_table_status)}"
        )
    if signoff_errors:
        findings.append(
            finding(
                "DOC_SIGNOFF_TABLE_MISMATCH",
                signoff_doc,
                None,
                "",
                "; ".join(signoff_errors),
                "keep all 12 gate rows PENDING (or update only with verified on-console "
                "evidence counts) matching release_signoff/gate evidence",
            )
        )

    # ------------------------------------------------------------------
    # Summaries
    # ------------------------------------------------------------------
    by_rule = Counter(f["id"] for f in findings)
    by_doc = Counter(f["doc"] for f in findings)
    failed_checks = [c["id"] for c in checks if not c["ok"]]
    evidence_inconsistent = bool(failed_checks)
    docs_drift = bool(findings)

    if evidence_inconsistent:
        audit_verdict = "EVIDENCE_INCONSISTENT"
        exit_code = 1
    elif docs_drift:
        audit_verdict = "DOCS_DRIFT_DETECTED"
        exit_code = 1
    else:
        audit_verdict = "DOCS_CONSISTENT_WITH_EVIDENCE"
        exit_code = 0

    result: dict[str, Any] = {
        "schema": SCHEMA,
        "tool": TOOL,
        "task": TASK,
        "helper": HELPER,
        "slice": SLICE,
        "audit_scope_note": (
            "Exit 0 / DOCS_CONSISTENT_WITH_EVIDENCE means the docs match committed "
            "evidence; it does NOT mean release-ready or hardware-signed-off."
        ),
        "target": {
            "git": git,
            "evidence_bundle_tree_head": (vdoc.get("tree") or {}).get("head"),
            "components_tree_label": comps_doc.get("tree_label"),
            "verdict_generated_utc": vdoc.get("generated_utc"),
        },
        "audit_verdict": audit_verdict,
        "exit_code": exit_code,
        "release_evidence": {
            "status": verdict.get("status"),
            "exit_code": verdict.get("exit_code"),
            "release_ready": verdict.get("release_ready"),
            "host_checks_passed": verdict.get("host_checks_passed"),
            "blocker_count": len(verdict_blockers),
            "console_gates": {
                "status": console.get("status"),
                "pass": console.get("gates_pass"),
                "pending": console.get("gates_pending"),
                "fail": console.get("gates_fail"),
            },
        },
        "summary": {
            "checks_total": len(checks),
            "checks_passed": len(checks) - len(failed_checks),
            "checks_failed": len(failed_checks),
            "failed_checks": failed_checks,
            "findings_total": len(findings),
            "findings_by_rule": dict(sorted(by_rule.items())),
            "findings_by_doc": dict(sorted(by_doc.items())),
            "anchored_files": sum(1 for a in anchors.values() if a["exists"]),
        },
        "checks": checks,
        "findings": findings,
        "facts": facts,
        "anchors": anchors,
    }
    return result


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--repo-root",
        default=str(Path(__file__).resolve().parents[3]),
        help="target repository/worktree root (default: repo containing this tool)",
    )
    parser.add_argument("--out", help="write deterministic JSON to this path")
    parser.add_argument("--quiet", action="store_true", help="suppress the text summary")
    args = parser.parse_args(list(argv) if argv is not None else None)

    root = Path(args.repo_root).resolve()
    try:
        result = evaluate(root)
    except AuditHarnessError as exc:
        error_result = {
            "schema": SCHEMA,
            "tool": TOOL,
            "task": TASK,
            "helper": HELPER,
            "audit_verdict": "HARNESS_ERROR",
            "exit_code": 2,
            "errors": [str(exc)],
        }
        if args.out:
            out_path = Path(args.out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(
                json.dumps(error_result, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
                newline="\n",
            )
        if not args.quiet:
            print(f"P94 AUDIT HARNESS_ERROR: {exc}")
        return 2

    payload = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload, encoding="utf-8", newline="\n")

    if not args.quiet:
        s = result["summary"]
        re_ = result["release_evidence"]
        print(
            "P94 CANDIDATE AUDIT: "
            f"verdict={result['audit_verdict']} exit={result['exit_code']} "
            f"evidence={re_['status']} blockers={re_['blocker_count']} "
            f"console={re_['console_gates']['pass']}/{re_['console_gates']['pending']} pending "
            f"checks={s['checks_passed']}/{s['checks_total']} "
            f"findings={s['findings_total']}"
        )
        if s["findings_by_rule"]:
            print("findings by rule: " + json.dumps(s["findings_by_rule"], sort_keys=True))
        if s["findings_by_doc"]:
            print("findings by doc: " + json.dumps(s["findings_by_doc"], sort_keys=True))
        if s["failed_checks"]:
            print("failed checks: " + ", ".join(s["failed_checks"]))
        print(f"out_sha256={sha256_bytes(payload.encode('utf-8'))}")
    return int(result["exit_code"])


if __name__ == "__main__":
    sys.exit(main())
