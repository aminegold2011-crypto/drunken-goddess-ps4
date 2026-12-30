#!/usr/bin/env python3
"""Independent adversarial verification of the p85 release-gate orchestrator (agent-35).

This tool black-box tests ``tools/ps4/release_gate/release_gate.py`` (the p85
owner's final release-gate orchestrator) against fixtures built independently
of the orchestrator's own ``_make_fixture``/selftest helpers.  It never edits
owner files; it extracts the exact gate source from a git ref (or takes a
``--gate-file``) and invokes it via subprocess so the real CLI exit codes and
JSON verdict are observed.

Three groups of runs are recorded:

  * ``control`` checks - documented fail-closed behaviour that MUST work
    (missing/tampered/traversal evidence -> BLOCKED exit 2, host-passing with
    12 PENDING console gates -> PENDING_CONSOLE exit 3, fully backed fixture ->
    RELEASE_READY exit 0, forged PASS without a verified run dir -> exit 2, ...);
  * ``hardening_probe`` checks - adversarial fixtures that are expected to be
    rejected fail-closed (exit 2).  When the owner gate instead accepts them,
    the gap is recorded as OPEN with exact observed verdict/exit code;
  * ``observation`` checks - documented trust limitations (e.g. the gate trusts
    the unhashed ``run_record.json`` control file, matching the owner's own
    selftest) recorded for the final release report without failing controls.

It also runs the owner gate against a clean temporary root containing the real
``docs/ps4/release_signoff.md`` from the owner tree (no evidence bundle) and
requires the truthful baseline verdict ``BLOCKED`` (exit 2), never PASS.

All synthetic fixtures live in a temporary directory and are removed at exit.
The emitted JSON never embeds the temporary path (normalized to ``<WORK>``).

Exit codes:
  0  every control check and the real-tree baseline passed, and either no
     hardening gap is open or ``--allow-open-hardening-gaps`` was supplied
  1  a control check or baseline failed, or a hardening gap is open in strict
     mode (default; baseline use passes ``--allow-open-hardening-gaps``)
  2  harness/setup error (gate source not found, CLI misuse, timeout)

Usage:
  python tools/ps4/release_gate/verify_release_gate_agent35.py \
      --repo . --json-out analysis/release_gate/release_gate_selftest_agent35.json \
      --allow-open-hardening-gaps
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

SCHEMA = "dgps4.p85.release_gate_verify_agent35.v1"
GATE_REPO_PATH = "tools/ps4/release_gate/release_gate.py"
DEFAULT_GATE_REFS = ("origin/agent-2/p85", "HEAD")

# Gate source pinned in the baseline evidence run (origin/agent-2/p85 @ 21941ba).
BASELINE_GATE_COMMIT = "21941ba2f35aac351bf7cf1c9632696402fa1878"
BASELINE_GATE_SHA256 = "a5e74a95fa1fb16d4a5565f3d50a9240d1b60321436f3fcff50ebbc097d76a23"

COMPONENTS_SCHEMA = "dgps4.p85.release-gate-components.v1"
EVIDENCE_MANIFEST_SCHEMA = "dgps4.p85.evidence-manifest.v1"
DEVICE_MANIFEST_SCHEMA = "dgps4.evidence.v1"
RUN_SCHEMA = "dgps4.device_run.v1"

GATE_KEYS = [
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
    "workflow_evaluation",
]
DEVICE_SUBSYSTEMS = GATE_KEYS[:10]
REQUIRED_COMPONENTS = [
    "host_build_tests",
    "release_artifacts",
    "parity_original",
    "no_placeholder",
    "device_evaluator_machinery",
    "signoff_truth",
    "release_pipeline",
    "p28_runtime",
    "p29_device_markers",
    "p30_release",
    "p31_hardware_attempt",
    "p34_performance",
    "docs_claims",
]

# All 12 fields present in docs/ps4/release_signoff.md "Hardware release sign-off record".
RECORD_FIELDS_DOCUMENTED = [
    "Run ID",
    "Date (UTC)",
    "Console model / firmware",
    "GoldHEN build / exploit entry",
    "Artifact `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` SHA-256",
    "Artifact `drunken_goddess.elf` SHA-256 (if used)",
    "Evidence manifest SHA-256",
    "Startup profile",
    "`device_run.py evaluate` overall",
    "`device_run.py signoff --strict`",
    "Open risks / follow-ups",
    "Signed off by",
]
# The 8 fields the owner gate currently requires for record_complete.
RECORD_FIELDS_GATE_REQUIRED = [
    RECORD_FIELDS_DOCUMENTED[i] for i in (0, 1, 2, 3, 6, 7, 10, 11)
]
# The 4 documented fields the owner gate currently does not require.
RECORD_FIELDS_OMITTED_BY_GATE = [
    RECORD_FIELDS_DOCUMENTED[i] for i in (4, 5, 8, 9)
]

RECORD_FILLED_VALUES = {
    RECORD_FIELDS_DOCUMENTED[0]: "run-20261230-agent35-fixture",
    RECORD_FIELDS_DOCUMENTED[1]: "2026-12-30T00:00:00Z",
    RECORD_FIELDS_DOCUMENTED[2]: "CUH-1215A / FW 11.00",
    RECORD_FIELDS_DOCUMENTED[3]: "GoldHEN 2.4b18.2",
    RECORD_FIELDS_DOCUMENTED[4]: "a" * 64,
    RECORD_FIELDS_DOCUMENTED[5]: "b" * 64,
    RECORD_FIELDS_DOCUMENTED[6]: "c" * 64,
    RECORD_FIELDS_DOCUMENTED[7]: "full-startup",
    RECORD_FIELDS_DOCUMENTED[8]: "PASS (exit 0)",
    RECORD_FIELDS_DOCUMENTED[9]: "exit 0",
    RECORD_FIELDS_DOCUMENTED[10]: "none",
    RECORD_FIELDS_DOCUMENTED[11]: "agent-2 / operator",
}

HARDENING_GAPS = [
    {
        "id": "G1_EMPTY_HASH_ANCHOR",
        "severity": "medium",
        "title": "Empty evidence_files list/dict or empty evidence_manifest is accepted as a valid hash anchor",
        "probe_ids": [
            "probe_empty_evidence_files_list",
            "probe_empty_evidence_files_dict",
            "probe_empty_evidence_manifest",
        ],
        "affected": "release_gate.py verify_evidence_bundle() / evaluate() host_checks_passed",
        "recommendation": (
            "Require at least one verified anchored evidence file (non-empty files/evidence_files "
            "and len(verified_files) > 0) before anchored/host_checks_passed can be true; reject "
            "empty anchors as 'no evidence hash anchoring' (BLOCKED exit 2)."
        ),
    },
    {
        "id": "G2_ZERO_FILE_DEVICE_RUN",
        "severity": "high",
        "title": "Zero-file device run directory + hand-written run_record.json yields RELEASE_READY (exit 0)",
        "probe_ids": [
            "probe_zero_file_device_run_release_ready",
            "probe_zero_file_run_manifest_sha_absent",
        ],
        "affected": "release_gate.py verify_device_run()",
        "recommendation": (
            "Fail verify_device_run when manifest_checked == 0 (no evidence file hashed) and "
            "require record.manifest.sha256 to be present and equal to the on-disk manifest hash; "
            "optionally cross-check run_record against a fresh device_run.py evaluate --json "
            "and require the expected logs/captures listed in release_signoff.md."
        ),
    },
    {
        "id": "G3_UNVALIDATED_COMPONENT_EVIDENCE_PATHS",
        "severity": "medium",
        "title": "Per-component evidence paths are not checked for containment/existence unless they carry a sha256",
        "probe_ids": [
            "probe_unsafe_plain_component_evidence_paths",
            "probe_dict_evidence_without_sha_missing_file",
        ],
        "affected": "release_gate.py verify_evidence_bundle() component evidence loop",
        "recommendation": (
            "Run every component evidence entry (string, dict or evidence_sha256 key) through "
            "contained_path + is_file and require it to be covered by the evidence hash anchor; "
            "record any unsafe/missing path as an integrity error (BLOCKED exit 2)."
        ),
    },
    {
        "id": "G4_EVIDENCE_MANIFEST_SCHEMA_UNCHECKED",
        "severity": "low",
        "title": "evidence_manifest.json schema is never validated (wrong schema accepted)",
        "probe_ids": ["probe_evidence_manifest_wrong_schema"],
        "affected": "release_gate.py verify_evidence_bundle() Anchor 2",
        "recommendation": (
            "Require mdata.get('schema') == 'dgps4.p85.evidence-manifest.v1' (as documented in "
            "tools/ps4/release_gate/README.md), otherwise BLOCKED."
        ),
    },
    {
        "id": "G5_RECORD_COMPLETENESS_OMITS_DOCUMENTED_FIELDS",
        "severity": "medium",
        "title": "Sign-off record completeness ignores 4 documented fields (artifact PKG/ELF SHA-256, evaluate, signoff)",
        "probe_ids": ["probe_record_omits_documented_fields"],
        "affected": "release_gate.py RECORD_FIELD_EXPECTED / parse_signoff()",
        "recommendation": (
            "Add all 12 fields from docs/ps4/release_signoff.md to RECORD_FIELD_EXPECTED and "
            "validate the two artifact SHA-256 fields as 64-hex values and the evaluate/signoff "
            "fields as PASS/exit 0 before RELEASE_READY."
        ),
    },
]

HARDENING_PROBE_META = {
    "probe_empty_evidence_files_list": {
        "description": "components.json evidence_files=[] (no separate manifest) with 13 PASS components and unhashed evidence paths",
    },
    "probe_empty_evidence_files_dict": {
        "description": "components.json evidence_files={} (no separate manifest) with 13 PASS components and unhashed evidence paths",
    },
    "probe_empty_evidence_manifest": {
        "description": "evidence_manifest.json with file_count=0 / files=[] and no evidence_files anchor, 13 PASS components",
    },
    "probe_zero_file_device_run_release_ready": {
        "description": "12 PASS gates + complete record + --run-dir whose manifest lists 0 files and run_record claims 10/10 pass, full_startup and matching manifest sha256",
    },
    "probe_zero_file_run_manifest_sha_absent": {
        "description": "same zero-file device run but run_record.manifest.sha256 omitted (gate should require it)",
    },
    "probe_unsafe_plain_component_evidence_paths": {
        "description": "valid host bundle where one component cites ['../../outside.txt', 'components/does-not-exist.json'] as plain-string evidence",
    },
    "probe_dict_evidence_without_sha_missing_file": {
        "description": "valid host bundle where one component cites {'path': '../ghost.json'} (dict without sha256) as evidence",
    },
    "probe_evidence_manifest_wrong_schema": {
        "description": "valid host bundle anchored only by evidence_manifest.json with schema 'wrong.schema/1'",
    },
    "probe_record_omits_documented_fields": {
        "description": "12 PASS + valid run-dir, sign-off record supplies only the 8 gate-required fields and omits the two artifact SHA-256 rows, evaluate overall and signoff rows",
    },
}


# ---------------------------------------------------------------------------
# Hashing / small helpers
# ---------------------------------------------------------------------------

def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")


def _normalize_text(text: Any, work_root: Path) -> str:
    value = str(text)
    variants = {
        str(work_root),
        str(work_root).replace("\\", "/"),
        str(work_root).replace("/", "\\"),
    }
    try:
        resolved = work_root.resolve()
        variants.update({str(resolved), str(resolved).replace("\\", "/")})
    except OSError:
        pass
    for variant in sorted((v for v in variants if v), key=len, reverse=True):
        value = value.replace(variant, "<WORK>")
    return value


# ---------------------------------------------------------------------------
# Independent fixture builders
# ---------------------------------------------------------------------------

def build_signoff_text(*, status_mode: str = "pending",
                       record_mode: str = "placeholder",
                       manifest_sha: str | None = None,
                       run_id: str | None = None,
                       pass_ref: str | None = None) -> str:
    """Build a release_signoff.md fixture with 12 canonical gate rows."""
    rows = []
    keys = GATE_KEYS[:-1] if status_mode == "missing_row" else GATE_KEYS
    for idx, key in enumerate(keys):
        if status_mode == "pending":
            status = "PENDING"
        elif status_mode == "pass":
            status = "PASS"
        elif status_mode == "partial":
            status = "PASS" if idx == 0 else "PENDING"
        elif status_mode == "fail":
            status = "FAIL" if idx == 0 else "PENDING"
        elif status_mode == "invalid_status":
            status = "SKIPPED" if idx == 0 else "PENDING"
        elif status_mode == "missing_row":
            status = "PENDING"
        else:
            raise ValueError(f"unknown status_mode: {status_mode}")
        if pass_ref is not None:
            ref = pass_ref
        elif manifest_sha is not None and status == "PASS":
            ref = manifest_sha
        else:
            ref = "-"
        rows.append(
            f"| {idx + 1} | Gate {idx + 1} (`{key}`) | {status} | required | {ref} |"
        )

    values = dict(RECORD_FILLED_VALUES)
    if manifest_sha is not None:
        values[RECORD_FIELDS_DOCUMENTED[6]] = manifest_sha
    if run_id is not None:
        values[RECORD_FIELDS_DOCUMENTED[0]] = run_id

    if record_mode == "placeholder":
        record_rows = [
            f"| {field} | `<placeholder>` |" for field in RECORD_FIELDS_DOCUMENTED
        ]
    elif record_mode == "partial_filled":
        record_rows = [
            f"| {field} | {values[field] if idx < 6 else '<placeholder>'} |"
            for idx, field in enumerate(RECORD_FIELDS_DOCUMENTED)
        ]
    elif record_mode == "complete":
        record_rows = [
            f"| {field} | {values[field]} |"
            for field in RECORD_FIELDS_DOCUMENTED
        ]
    elif record_mode == "gate_required_only":
        record_rows = [
            f"| {field} | {values[field]} |"
            for field in RECORD_FIELDS_GATE_REQUIRED
        ]
    else:
        raise ValueError(f"unknown record_mode: {record_mode}")

    return (
        "# PS4 hardware release sign-off (agent-35 independent fixture)\n\n"
        "| # | Gate | Status | Required evidence | Verified run / manifest SHA-256 |\n"
        "| --- | --- | --- | --- | --- |\n"
        + "\n".join(rows)
        + "\n\n## Hardware release sign-off record (fill on completion)\n\n"
        "| Field | Value |\n"
        "| --- | --- |\n"
        + "\n".join(record_rows)
        + "\n\n## Change log\n\n| Date | Task | Change |\n| --- | --- | --- |\n"
        "| 2026-12-30 | agent-35 | independent fixture |\n"
    )


def build_bundle(
    ev: Path,
    *,
    statuses: dict[str, str] | None = None,
    anchor: str = "both",
    evidence_mode: str = "hashed",
    omit_ids: tuple[str, ...] = (),
    dup_ids: tuple[str, ...] = (),
    extra_components: list[dict[str, Any]] | None = None,
    component_mutator: Callable[[list[dict[str, Any]], Path], None] | None = None,
    doc_mutator: Callable[[dict[str, Any]], None] | None = None,
    manifest_mutator: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Create a host evidence bundle (components.json + optional manifest)."""
    ev.mkdir(parents=True, exist_ok=True)
    statuses = statuses or {}
    files: dict[str, Path] = {}
    for cid in REQUIRED_COMPONENTS:
        if cid in omit_ids:
            continue
        path = ev / "components" / f"{cid}.json"
        _write_json(path, {"id": cid, "status": "PASS", "fixture": "agent-35"})
        files[cid] = path

    def _evidence_list(cid: str, path: Path) -> list[Any]:
        rel = f"components/{cid}.json"
        if evidence_mode == "hashed":
            return [{"path": rel, "sha256": _sha256_file(path)}]
        if evidence_mode == "plain":
            return [rel]
        if evidence_mode == "none":
            return []
        raise ValueError(f"unknown evidence_mode: {evidence_mode}")

    components = []
    for cid, path in files.items():
        components.append({
            "id": cid,
            "status": statuses.get(cid, "PASS"),
            "summary": "agent-35 independent fixture",
            "blockers": [f"[{cid}] fixture failure"] if statuses.get(cid) == "FAIL" else [],
            "evidence": _evidence_list(cid, path),
        })
    for cid in dup_ids:
        path = files[cid]
        components.append({
            "id": cid,
            "status": statuses.get(cid, "PASS"),
            "summary": "agent-35 duplicate fixture",
            "blockers": [],
            "evidence": _evidence_list(cid, path),
        })
    if extra_components:
        components.extend(extra_components)
    if component_mutator:
        component_mutator(components, ev)

    anchor_entries = [
        {
            "path": f"components/{cid}.json",
            "bytes": path.stat().st_size,
            "sha256": _sha256_file(path),
        }
        for cid, path in files.items()
    ]
    doc: dict[str, Any] = {
        "schema": COMPONENTS_SCHEMA,
        "generated_utc": "2026-12-30T00:00:00Z",
        "components": components,
    }
    manifest: dict[str, Any] | None = None

    if anchor in ("both", "components"):
        doc["evidence_files"] = anchor_entries
    elif anchor == "manifest":
        manifest = {
            "schema": EVIDENCE_MANIFEST_SCHEMA,
            "generated_at": "2026-12-30T00:00:00Z",
            "file_count": len(anchor_entries),
            "files": anchor_entries,
        }
    elif anchor == "manifest_wrong_schema":
        manifest = {
            "schema": "wrong.schema/1",
            "generated_at": "2026-12-30T00:00:00Z",
            "file_count": len(anchor_entries),
            "files": anchor_entries,
        }
    elif anchor == "empty_list":
        doc["evidence_files"] = []
    elif anchor == "empty_dict":
        doc["evidence_files"] = {}
    elif anchor == "empty_manifest":
        manifest = {
            "schema": EVIDENCE_MANIFEST_SCHEMA,
            "generated_at": "2026-12-30T00:00:00Z",
            "file_count": 0,
            "files": [],
        }
    elif anchor == "none":
        pass
    else:
        raise ValueError(f"unknown anchor: {anchor}")

    if anchor in ("both", "manifest", "manifest_wrong_schema"):
        if manifest is None:
            manifest = {
                "schema": EVIDENCE_MANIFEST_SCHEMA,
                "generated_at": "2026-12-30T00:00:00Z",
                "file_count": len(anchor_entries),
                "files": anchor_entries,
            }
        if manifest_mutator:
            manifest_mutator(manifest)
    if doc_mutator:
        doc_mutator(doc)
    _write_json(ev / "components.json", doc)
    if manifest is not None:
        _write_json(ev / "evidence_manifest.json", manifest)
    return {
        "components": components,
        "component_files": {cid: str(p.relative_to(ev)) for cid, p in files.items()},
        "manifest_written": manifest is not None,
    }


def make_run_dir(
    run_dir: Path,
    *,
    telemetry: bool = True,
    extra_files: dict[str, bytes] | None = None,
    manifest_files_override: list[dict[str, Any]] | None = None,
    manifest_mutator: Callable[[dict[str, Any]], None] | None = None,
    record_mutator: Callable[[dict[str, Any]], None] | None = None,
    after_write: Callable[[Path], None] | None = None,
    omit_manifest: bool = False,
) -> Path:
    """Create a synthetic device run directory (not hardware evidence)."""
    run_dir.mkdir(parents=True, exist_ok=True)
    content: dict[str, bytes] = {}
    if telemetry:
        content["logs/telemetry.log"] = (
            b"2026-12-30T00:00:00Z [INFO] boot: agent-35 offline fixture telemetry line\n"
        )
    if extra_files:
        content.update(extra_files)
    for rel, data in sorted(content.items()):
        target = run_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    files_list: list[dict[str, Any]] = [
        {"path": rel, "bytes": len(data), "sha256": _sha256_bytes(data)}
        for rel, data in sorted(content.items())
    ]
    if manifest_files_override is not None:
        files_list = manifest_files_override
    manifest: dict[str, Any] = {
        "schema": DEVICE_MANIFEST_SCHEMA,
        "generated_at": "2026-12-30T00:00:00Z",
        "run_id": "agent35-fixture-run",
        "note": "independent offline fixture (not hardware evidence)",
        "root_name": "run",
        "file_count": len(files_list),
        "total_bytes": sum(int(entry.get("bytes", 0)) for entry in files_list),
        "files": files_list,
    }
    if manifest_mutator:
        manifest_mutator(manifest)
    manifest_path = run_dir / "evidence_manifest.json"
    if not omit_manifest:
        _write_json(manifest_path, manifest)
    manifest_sha = _sha256_file(manifest_path) if manifest_path.is_file() else "0" * 64

    record: dict[str, Any] = {
        "schema": RUN_SCHEMA,
        "run_id": "agent35-fixture-run",
        "host": "offline-fixture",
        "created_at": "2026-12-30T00:00:00Z",
        "evaluated_at": "2026-12-30T00:00:00Z",
        "full_startup": True,
        "overall": "pass",
        "summary": {"pass": 10, "fail": 0, "pending": 0, "total": 10},
        "manifest": {
            "status": "ok",
            "checked": len(files_list),
            "missing": 0,
            "mismatched": 0,
            "extra": 0,
            "sha256": manifest_sha,
        },
        "telemetry_file": "logs/telemetry.log",
        "subsystems": {name: {"status": "pass"} for name in DEVICE_SUBSYSTEMS},
        "notes": "independent offline fixture (not hardware evidence)",
    }
    if record_mutator:
        record_mutator(record)
    _write_json(run_dir / "run_record.json", record)
    if after_write:
        after_write(run_dir)
    return run_dir


def _base_tree(base: Path, *, status_mode: str = "pending",
               record_mode: str = "placeholder",
               manifest_sha: str | None = None,
               run_id: str | None = None,
               pass_ref: str | None = None) -> tuple[Path, Path]:
    root = base / "root"
    ev = base / "ev"
    (root / "docs" / "ps4").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "ps4" / "release_signoff.md").write_text(
        build_signoff_text(status_mode=status_mode, record_mode=record_mode,
                           manifest_sha=manifest_sha, run_id=run_id,
                           pass_ref=pass_ref),
        encoding="utf-8",
        newline="\n",
    )
    ev.mkdir(parents=True, exist_ok=True)
    return root, ev


# ---------------------------------------------------------------------------
# Case definitions
# ---------------------------------------------------------------------------

@dataclass
class Case:
    id: str
    kind: str  # control | hardening_probe | observation
    description: str
    expected_exit: int
    expected_status: str
    build: Callable[[Path], tuple[Path, Path, Path | None, list[str]]]
    extra_assert: Callable[[dict[str, Any]], list[str]] | None = None


def _expect_fields(**want: Any) -> Callable[[dict[str, Any]], list[str]]:
    def _check(obs: dict[str, Any]) -> list[str]:
        errors = []
        for key, value in want.items():
            if obs.get(key) != value:
                errors.append(f"{key}: expected {value!r}, got {obs.get(key)!r}")
        return errors
    return _check


def _has_component(cid: str, status: str) -> Callable[[dict[str, Any]], list[str]]:
    def _check(obs: dict[str, Any]) -> list[str]:
        for comp in obs.get("components", []):
            if comp.get("id") == cid and comp.get("status") == status:
                return []
        return [f"component {cid} with status {status} not found in verdict components"]
    return _check


def _chain(*checks: Callable[[dict[str, Any]], list[str]] | None) -> Callable[[dict[str, Any]], list[str]]:
    def _run(obs: dict[str, Any]) -> list[str]:
        errors: list[str] = []
        for check in checks:
            if check is not None:
                errors.extend(check(obs))
        return errors
    return _run


def _build_cases() -> list[Case]:
    cases: list[Case] = []

    def add(cid: str, kind: str, desc: str, exp_exit: int, exp_status: str, build, extra=None):
        cases.append(Case(cid, kind, desc, exp_exit, exp_status, build, extra))

    # ------------------------- controls -------------------------
    def b_host_pending(base: Path):
        root, ev = _base_tree(base, status_mode="pending")
        build_bundle(ev, anchor="both")
        return root, ev, None, []

    add("host_pass_12_pending",
        "control",
        "13 PASS host components with both anchors and 12 PENDING console gates",
        3, "PENDING_CONSOLE", b_host_pending,
        _chain(_expect_fields(host_checks_passed=True, gates_pass=0, gates_pending=12,
                              gates_fail=0, record_complete=False, release_ready=False,
                              anchored=True, verified_files_count=13,
                              evidence_integrity="PASS")))

    def b_partial(base: Path):
        run_dir = make_run_dir(base / "run")
        manifest_sha = _sha256_file(run_dir / "evidence_manifest.json")
        root, ev = _base_tree(base, status_mode="partial",
                              manifest_sha=manifest_sha, pass_ref=manifest_sha)
        build_bundle(ev, anchor="both")
        return root, ev, run_dir, []

    add("partial_verified_pass",
        "control",
        "gate 1 PASS verified by a run dir, 11 gates PENDING -> PARTIAL, not release-ready",
        3, "PENDING_CONSOLE", b_partial,
        _chain(_expect_fields(gates_pass=1, gates_pending=11, run_dir_verified=True,
                              console_status="PARTIAL", release_ready=False,
                              host_checks_passed=True)))

    def b_ready(base: Path):
        run_dir = make_run_dir(base / "run")
        manifest_sha = _sha256_file(run_dir / "evidence_manifest.json")
        root, ev = _base_tree(base, status_mode="pass", record_mode="complete",
                              manifest_sha=manifest_sha, run_id="agent35-fixture-run",
                              pass_ref=manifest_sha)
        build_bundle(ev, anchor="both")
        return root, ev, run_dir, []

    add("release_ready_valid",
        "control",
        "12 PASS gates, complete 12-field record and valid run dir -> RELEASE_READY",
        0, "RELEASE_READY", b_ready,
        _chain(_expect_fields(release_ready=True, host_checks_passed=True,
                              record_complete=True, run_dir_verified=True,
                              gates_pass=12, gates_pending=0)))

    def b_missing_ev(base: Path):
        root, _ = _base_tree(base, status_mode="pending")
        return root, base / "does_not_exist_evidence_dir", None, []

    add("missing_evidence_dir", "control", "evidence directory missing", 2, "BLOCKED",
        b_missing_ev, _chain(_expect_fields(evidence_integrity="BLOCKED",
                                            host_checks_passed=False)))

    def b_missing_components(base: Path):
        root, ev = _base_tree(base, status_mode="pending")
        return root, ev, None, []

    add("missing_components_json", "control", "evidence dir exists but components.json missing",
        2, "BLOCKED", b_missing_components, _chain(_expect_fields(evidence_integrity="BLOCKED")))

    def b_bad_components_schema(base: Path):
        root, ev = _base_tree(base, status_mode="pending")
        build_bundle(ev, anchor="both", doc_mutator=lambda d: d.__setitem__("schema", "wrong.schema/1"))
        return root, ev, None, []

    add("bad_components_schema", "control", "components.json wrong schema", 2, "BLOCKED",
        b_bad_components_schema, _chain(_expect_fields(evidence_integrity="BLOCKED")))

    def b_no_anchor(base: Path):
        root, ev = _base_tree(base, status_mode="pending")
        build_bundle(ev, anchor="none", evidence_mode="plain")
        return root, ev, None, []

    add("no_hash_anchor", "control", "no evidence_manifest.json and no evidence_files anchor",
        2, "BLOCKED", b_no_anchor,
        _chain(_expect_fields(anchored=False, evidence_integrity="BLOCKED",
                              host_checks_passed=False)))

    def b_tampered_ev(base: Path):
        root, ev = _base_tree(base, status_mode="pending")
        build_bundle(ev, anchor="both")
        target = ev / "components" / "host_build_tests.json"
        target.write_text(target.read_text(encoding="utf-8") + " ", encoding="utf-8")
        return root, ev, None, []

    add("tampered_evidence_file", "control", "anchored evidence file modified after hashing",
        2, "BLOCKED", b_tampered_ev, _chain(_expect_fields(evidence_integrity="BLOCKED")))

    def b_traversal_anchor(base: Path):
        root, ev = _base_tree(base, status_mode="pending")
        build_bundle(ev, anchor="both")
        outside = base / "outside.txt"
        outside.write_text("outside evidence\n", encoding="utf-8")
        cpath = ev / "components.json"
        doc = json.loads(cpath.read_text(encoding="utf-8"))
        doc["evidence_files"].append({
            "path": "../outside.txt",
            "bytes": outside.stat().st_size,
            "sha256": _sha256_file(outside),
        })
        cpath.write_text(json.dumps(doc, indent=2), encoding="utf-8")
        return root, ev, None, []

    add("traversal_evidence_files", "control",
        "components.json evidence_files entry escapes the evidence directory (../outside.txt)",
        2, "BLOCKED", b_traversal_anchor, _chain(_expect_fields(evidence_integrity="BLOCKED")))

    def b_absolute_anchor(base: Path):
        root, ev = _base_tree(base, status_mode="pending")
        build_bundle(ev, anchor="both")
        outside = base / "absolute.txt"
        outside.write_text("absolute evidence\n", encoding="utf-8")
        cpath = ev / "components.json"
        doc = json.loads(cpath.read_text(encoding="utf-8"))
        doc["evidence_files"].append({
            "path": outside.resolve().as_posix(),
            "bytes": outside.stat().st_size,
            "sha256": _sha256_file(outside),
        })
        cpath.write_text(json.dumps(doc, indent=2), encoding="utf-8")
        return root, ev, None, []

    add("absolute_evidence_path", "control",
        "components.json evidence_files entry is an absolute path with matching hash",
        2, "BLOCKED", b_absolute_anchor, _chain(_expect_fields(evidence_integrity="BLOCKED")))

    def b_missing_component(base: Path):
        root, ev = _base_tree(base, status_mode="pending")
        build_bundle(ev, anchor="both", omit_ids=("docs_claims",))
        return root, ev, None, []

    add("missing_required_component", "control", "required component docs_claims omitted",
        2, "BLOCKED", b_missing_component,
        _chain(_expect_fields(release_ready=False, host_checks_passed=False),
               _has_component("docs_claims", "MISSING")))

    def b_failing_component(base: Path):
        root, ev = _base_tree(base, status_mode="pending")
        build_bundle(ev, anchor="both", statuses={"no_placeholder": "FAIL"})
        return root, ev, None, []

    add("failing_component", "control", "one host component status FAIL", 2, "BLOCKED",
        b_failing_component, _chain(_has_component("no_placeholder", "FAIL")))

    def b_unknown_status(base: Path):
        root, ev = _base_tree(base, status_mode="pending")
        build_bundle(ev, anchor="both", statuses={"no_placeholder": "OK"})
        return root, ev, None, []

    add("unknown_component_status", "control", "component status 'OK' is not in the allowed enum",
        2, "BLOCKED", b_unknown_status,
        _chain(_expect_fields(evidence_integrity="BLOCKED"), _has_component("no_placeholder", "BLOCKED")))

    def b_dup_component(base: Path):
        root, ev = _base_tree(base, status_mode="pending")
        build_bundle(ev, anchor="both", dup_ids=("docs_claims",))
        return root, ev, None, []

    add("duplicate_component_id", "control", "duplicate component id docs_claims", 2, "BLOCKED",
        b_dup_component, _chain(_expect_fields(evidence_integrity="BLOCKED")))

    def b_tampered_pin(base: Path):
        root, ev = _base_tree(base, status_mode="pending")
        build_bundle(ev, anchor="both")
        cpath = ev / "components.json"
        doc = json.loads(cpath.read_text(encoding="utf-8"))
        doc["components"][0]["evidence"][0]["sha256"] = "0" * 64
        cpath.write_text(json.dumps(doc, indent=2), encoding="utf-8")
        return root, ev, None, []

    add("tampered_component_sha_pin", "control",
        "per-component evidence sha256 pin mismatch (anchors still valid)", 2, "BLOCKED",
        b_tampered_pin, _chain(_expect_fields(evidence_integrity="BLOCKED")))

    def b_fab_pass(base: Path):
        root, ev = _base_tree(base, status_mode="pass", record_mode="complete")
        build_bundle(ev, anchor="both")
        return root, ev, None, []

    add("fabricated_pass_no_run", "control",
        "12 PASS rows + complete record but no --run-dir", 2, "BLOCKED",
        b_fab_pass, _chain(_expect_fields(run_dir_verified=False, release_ready=False,
                                          host_checks_passed=False)))

    def b_pending_run(base: Path):
        root, ev = _base_tree(base, status_mode="pass", record_mode="complete")
        build_bundle(ev, anchor="both")
        run_dir = make_run_dir(base / "run", record_mutator=lambda r: r.__setitem__("overall", "pending"))
        return root, ev, run_dir, []

    add("pass_with_pending_run", "control",
        "12 PASS rows but run_record overall=pending", 2, "BLOCKED",
        b_pending_run, _chain(_expect_fields(run_dir_verified=False, release_ready=False)))

    def b_run_tamper(base: Path):
        root, ev = _base_tree(base, status_mode="pass", record_mode="complete")
        build_bundle(ev, anchor="both")

        def tamper(rd: Path):
            with (rd / "logs" / "telemetry.log").open("ab") as handle:
                handle.write(b"X")

        run_dir = make_run_dir(base / "run", after_write=tamper)
        return root, ev, run_dir, []

    add("pass_run_telemetry_tampered", "control",
        "12 PASS rows but a run file was modified after manifest hashing", 2, "BLOCKED",
        b_run_tamper, _chain(_expect_fields(run_dir_verified=False, release_ready=False)))

    def b_run_traversal(base: Path):
        root, ev = _base_tree(base, status_mode="pass", record_mode="complete")
        build_bundle(ev, anchor="both")
        tele = b"2026-12-30T00:00:00Z [INFO] boot: traversal fixture\n"
        files = [
            {"path": "logs/telemetry.log", "bytes": len(tele), "sha256": _sha256_bytes(tele)},
            {"path": "../outside.txt", "bytes": 1, "sha256": "0" * 64},
        ]
        run_dir = make_run_dir(base / "run", manifest_files_override=files)
        return root, ev, run_dir, []

    add("pass_run_manifest_traversal", "control",
        "12 PASS rows but run evidence_manifest.json lists ../outside.txt", 2, "BLOCKED",
        b_run_traversal, _chain(_expect_fields(run_dir_verified=False, release_ready=False)))

    def b_run_extra(base: Path):
        root, ev = _base_tree(base, status_mode="pass", record_mode="complete")
        build_bundle(ev, anchor="both")

        def add_extra(rd: Path):
            (rd / "logs" / "extra.log").write_text("unlisted\n", encoding="utf-8")

        run_dir = make_run_dir(base / "run", after_write=add_extra)
        return root, ev, run_dir, []

    add("pass_run_extra_file", "control",
        "12 PASS rows but the run dir contains an unlisted extra file", 2, "BLOCKED",
        b_run_extra, _chain(_expect_fields(run_dir_verified=False, release_ready=False)))

    def b_incomplete_record(base: Path):
        root, ev = _base_tree(base, status_mode="pass", record_mode="placeholder")
        build_bundle(ev, anchor="both")
        run_dir = make_run_dir(base / "run")
        return root, ev, run_dir, []

    add("pass_incomplete_record", "control",
        "12 PASS rows with verified run but placeholder sign-off record", 2, "BLOCKED",
        b_incomplete_record, _chain(_expect_fields(record_complete=False, release_ready=False)))

    def b_fail_row(base: Path):
        root, ev = _base_tree(base, status_mode="fail")
        build_bundle(ev, anchor="both")
        return root, ev, None, []

    add("fail_gate_row", "control", "gate row 1 status FAIL", 2, "BLOCKED",
        b_fail_row, _chain(_expect_fields(gates_fail=1, release_ready=False,
                                          console_status="FAIL")))

    def b_invalid_gate_status(base: Path):
        root, ev = _base_tree(base, status_mode="invalid_status")
        build_bundle(ev, anchor="both")
        return root, ev, None, []

    add("invalid_gate_status", "control", "gate row 1 status SKIPPED (invalid)", 2, "BLOCKED",
        b_invalid_gate_status, _chain(_expect_fields(host_checks_passed=False)))

    def b_missing_row(base: Path):
        root, ev = _base_tree(base, status_mode="missing_row")
        build_bundle(ev, anchor="both")
        return root, ev, None, []

    add("missing_gate_row", "control", "sign-off table has only 11 rows", 2, "BLOCKED",
        b_missing_row, _chain(_expect_fields(host_checks_passed=False, gates_pass=0)))

    def b_missing_signoff(base: Path):
        root = base / "root"
        ev = base / "ev"
        ev.mkdir(parents=True, exist_ok=True)
        build_bundle(ev, anchor="both")
        return root, ev, None, []

    add("missing_signoff_file", "control", "docs/ps4/release_signoff.md missing", 2, "BLOCKED",
        b_missing_signoff, _chain(_expect_fields(host_checks_passed=False)))

    def b_missing_artifact_dir(base: Path):
        root, ev = _base_tree(base, status_mode="pending")
        build_bundle(ev, anchor="both")
        return root, ev, None, ["--artifact-dir", str(base / "no_such_artifacts")]

    add("missing_artifact_dir", "control",
        "supplied --artifact-dir does not exist", 2, "BLOCKED",
        b_missing_artifact_dir, _chain(_expect_fields(host_checks_passed=False)))

    def b_no_full_startup(base: Path):
        root, ev = _base_tree(base, status_mode="pass", record_mode="complete")
        build_bundle(ev, anchor="both")
        run_dir = make_run_dir(base / "run",
                               record_mutator=lambda r: r.__setitem__("full_startup", False))
        return root, ev, run_dir, []

    add("run_no_full_startup", "control",
        "12 PASS rows but run_record full_startup=false", 2, "BLOCKED",
        b_no_full_startup, _chain(_expect_fields(run_dir_verified=False, release_ready=False)))

    def b_manifest_sha_mismatch(base: Path):
        root, ev = _base_tree(base, status_mode="pass", record_mode="complete")
        build_bundle(ev, anchor="both")

        def bad_sha(rec: dict[str, Any]):
            rec["manifest"]["sha256"] = "0" * 64

        run_dir = make_run_dir(base / "run", record_mutator=bad_sha)
        return root, ev, run_dir, []

    add("run_manifest_sha_mismatch", "control",
        "12 PASS rows but run_record.manifest.sha256 != on-disk manifest hash", 2, "BLOCKED",
        b_manifest_sha_mismatch, _chain(_expect_fields(run_dir_verified=False, release_ready=False)))

    def b_file_count_mismatch(base: Path):
        root, ev = _base_tree(base, status_mode="pass", record_mode="complete")
        build_bundle(ev, anchor="both")
        run_dir = make_run_dir(base / "run",
                               manifest_mutator=lambda m: m.__setitem__("file_count", 2))
        return root, ev, run_dir, []

    add("run_file_count_mismatch", "control",
        "12 PASS rows but run manifest file_count=2 while files lists 1 entry", 2, "BLOCKED",
        b_file_count_mismatch, _chain(_expect_fields(run_dir_verified=False, release_ready=False)))

    def b_bad_manifest_json(base: Path):
        root, ev = _base_tree(base, status_mode="pass", record_mode="complete")
        build_bundle(ev, anchor="both")

        def corrupt(rd: Path):
            (rd / "evidence_manifest.json").write_text("{not valid json", encoding="utf-8")

        run_dir = make_run_dir(base / "run", after_write=corrupt)
        return root, ev, run_dir, []

    add("run_bad_manifest_json", "control",
        "12 PASS rows but run evidence_manifest.json is malformed JSON", 2, "BLOCKED",
        b_bad_manifest_json, _chain(_expect_fields(run_dir_verified=False, release_ready=False)))

    # --------------------- hardening probes (expected BLOCKED) ---------------------
    def _probe_meta(pid: str) -> str:
        return HARDENING_PROBE_META[pid]["description"]

    def b_empty_list(base: Path):
        root, ev = _base_tree(base, status_mode="pending")
        build_bundle(ev, anchor="empty_list", evidence_mode="plain")
        return root, ev, None, []

    add("probe_empty_evidence_files_list", "hardening_probe",
        _probe_meta("probe_empty_evidence_files_list"), 2, "BLOCKED", b_empty_list)

    def b_empty_dict(base: Path):
        root, ev = _base_tree(base, status_mode="pending")
        build_bundle(ev, anchor="empty_dict", evidence_mode="plain")
        return root, ev, None, []

    add("probe_empty_evidence_files_dict", "hardening_probe",
        _probe_meta("probe_empty_evidence_files_dict"), 2, "BLOCKED", b_empty_dict)

    def b_empty_manifest(base: Path):
        root, ev = _base_tree(base, status_mode="pending")
        build_bundle(ev, anchor="empty_manifest", evidence_mode="plain")
        return root, ev, None, []

    add("probe_empty_evidence_manifest", "hardening_probe",
        _probe_meta("probe_empty_evidence_manifest"), 2, "BLOCKED", b_empty_manifest)

    def b_zero_run(base: Path):
        root, ev = _base_tree(base, status_mode="pass", record_mode="complete")
        build_bundle(ev, anchor="both")
        run_dir = make_run_dir(base / "run", telemetry=False)
        return root, ev, run_dir, []

    add("probe_zero_file_device_run_release_ready", "hardening_probe",
        _probe_meta("probe_zero_file_device_run_release_ready"), 2, "BLOCKED", b_zero_run)

    def b_zero_run_no_sha(base: Path):
        root, ev = _base_tree(base, status_mode="pass", record_mode="complete")
        build_bundle(ev, anchor="both", statuses=None)

        def drop_sha(rec: dict[str, Any]):
            rec["manifest"].pop("sha256", None)

        run_dir = make_run_dir(base / "run", telemetry=False, record_mutator=drop_sha)
        return root, ev, run_dir, []

    add("probe_zero_file_run_manifest_sha_absent", "hardening_probe",
        _probe_meta("probe_zero_file_run_manifest_sha_absent"), 2, "BLOCKED", b_zero_run_no_sha)

    def b_unsafe_plain_evidence(base: Path):
        root, ev = _base_tree(base, status_mode="pending")
        build_bundle(ev, anchor="both")

        def mutate(comps: list[dict[str, Any]], _ev: Path):
            comps[0]["evidence"] = ["../../outside.txt", "components/does-not-exist.json"]

        cpath = ev / "components.json"
        doc = json.loads(cpath.read_text(encoding="utf-8"))
        mutate(doc["components"], ev)
        cpath.write_text(json.dumps(doc, indent=2), encoding="utf-8")
        return root, ev, None, []

    add("probe_unsafe_plain_component_evidence_paths", "hardening_probe",
        _probe_meta("probe_unsafe_plain_component_evidence_paths"), 2, "BLOCKED",
        b_unsafe_plain_evidence)

    def b_dict_evidence_no_sha(base: Path):
        root, ev = _base_tree(base, status_mode="pending")
        build_bundle(ev, anchor="both")

        def mutate(comps: list[dict[str, Any]], _ev: Path):
            comps[0]["evidence"] = [{"path": "../ghost.json"}]

        mutate_components(doc_path=ev / "components.json", mutate=mutate)
        return root, ev, None, []

    add("probe_dict_evidence_without_sha_missing_file", "hardening_probe",
        _probe_meta("probe_dict_evidence_without_sha_missing_file"), 2, "BLOCKED",
        b_dict_evidence_no_sha)

    def b_manifest_wrong_schema(base: Path):
        root, ev = _base_tree(base, status_mode="pending")
        build_bundle(ev, anchor="manifest_wrong_schema")
        return root, ev, None, []

    add("probe_evidence_manifest_wrong_schema", "hardening_probe",
        _probe_meta("probe_evidence_manifest_wrong_schema"), 2, "BLOCKED",
        b_manifest_wrong_schema)

    def b_record_omits_fields(base: Path):
        root, ev = _base_tree(base, status_mode="pass", record_mode="gate_required_only")
        build_bundle(ev, anchor="both")
        run_dir = make_run_dir(base / "run")
        return root, ev, run_dir, []

    add("probe_record_omits_documented_fields", "hardening_probe",
        _probe_meta("probe_record_omits_documented_fields"), 2, "BLOCKED",
        b_record_omits_fields)

    # --------------------- documented-limitation observation ---------------------
    def b_obs_forged_record(base: Path):
        run_dir = make_run_dir(base / "run")
        manifest_sha = _sha256_file(run_dir / "evidence_manifest.json")
        root, ev = _base_tree(base, status_mode="pass", record_mode="complete",
                              manifest_sha=manifest_sha, run_id="agent35-fixture-run",
                              pass_ref=manifest_sha)
        build_bundle(ev, anchor="both")
        return root, ev, run_dir, []

    add("obs_forged_run_record_one_file", "observation",
        "12 PASS + complete record + one synthetic telemetry file + hand-written run_record.json "
        "(no device_run.py evaluate call) - documents that run_record.json is an unhashed trust anchor",
        0, "RELEASE_READY", b_obs_forged_record)

    return cases


def mutate_components(*, doc_path: Path,
                      mutate: Callable[[list[dict[str, Any]], Path], None]) -> None:
    doc = json.loads(doc_path.read_text(encoding="utf-8"))
    mutate(doc["components"], doc_path.parent)
    doc_path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Gate execution and verdict summarisation
# ---------------------------------------------------------------------------

def _summarize_verdict(data: dict[str, Any], work_root: Path, process_exit: int) -> dict[str, Any]:
    verdict = data.get("verdict", {}) if isinstance(data, dict) else {}
    console = data.get("console_gates", {}) if isinstance(data, dict) else {}
    components = data.get("components", []) if isinstance(data, dict) else []
    integrity = next(
        (c for c in components if isinstance(c, dict) and c.get("id") == "evidence_integrity"),
        {},
    )
    details = integrity.get("details", {}) if isinstance(integrity, dict) else {}
    verified = details.get("verified_files", {}) if isinstance(details, dict) else {}
    run_info = console.get("run_dir", {}) if isinstance(console, dict) else {}
    if not isinstance(verified, dict):
        verified = {}
    if not isinstance(run_info, dict):
        run_info = {}
    blockers = verdict.get("blockers", [])
    truth_errors = console.get("truth_errors", [])
    advisories = verdict.get("advisories", [])
    if not isinstance(blockers, list):
        blockers = [blockers]
    if not isinstance(truth_errors, list):
        truth_errors = [truth_errors]
    if not isinstance(advisories, list):
        advisories = [advisories]
    return {
        "process_exit": process_exit,
        "exit_code": verdict.get("exit_code"),
        "status": verdict.get("status"),
        "release_ready": verdict.get("release_ready"),
        "host_checks_passed": verdict.get("host_checks_passed"),
        "gates_pass": console.get("gates_pass"),
        "gates_pending": console.get("gates_pending"),
        "gates_fail": console.get("gates_fail"),
        "console_status": console.get("status"),
        "record_complete": console.get("record_complete"),
        "run_dir_verified": console.get("run_dir_verified"),
        "evidence_integrity": integrity.get("status"),
        "anchored": bool(details.get("anchored")),
        "verified_files_count": len(verified),
        "run_manifest_checked": run_info.get("manifest_checked"),
        "components": [
            {"id": c.get("id"), "status": c.get("status")}
            for c in components if isinstance(c, dict)
        ],
        "blocker_count": len(blockers),
        "blockers": [_normalize_text(b, work_root) for b in blockers[:6]],
        "truth_errors": [_normalize_text(t, work_root) for t in truth_errors[:6]],
        "advisory_count": len(advisories),
        "advisories": [_normalize_text(a, work_root) for a in advisories[:6]],
    }


def _run_gate(
    gate_path: Path,
    root: Path,
    ev: Path,
    json_out: Path,
    run_dir: Path | None,
    extra_args: list[str],
    cwd: Path,
    timeout: int = 120,
) -> dict[str, Any]:
    cmd = [
        sys.executable, str(gate_path),
        "--root", str(root),
        "--evidence-dir", str(ev),
        "--json-out", str(json_out),
        "--quiet",
    ]
    if run_dir is not None:
        cmd.extend(["--run-dir", str(run_dir)])
    cmd.extend(extra_args)
    proc = subprocess.run(
        cmd, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, encoding="utf-8", errors="replace", timeout=timeout,
    )
    data = None
    parse_error = ""
    if json_out.is_file():
        try:
            data = json.loads(json_out.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            parse_error = str(exc)
    else:
        parse_error = "gate did not write --json-out"
    return {
        "process_exit": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
        "data": data,
        "parse_error": parse_error,
    }


# ---------------------------------------------------------------------------
# Gate source resolution and baseline on the real sign-off tree
# ---------------------------------------------------------------------------

def _git(repo: Path, *args: str, binary: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=not binary,
        encoding=None if binary else "utf-8", errors=None if binary else "replace",
        timeout=60,
    )


def resolve_gate_source(repo: Path, gate_file: Path | None, gate_ref: str) -> dict[str, Any]:
    if gate_file is not None:
        path = Path(gate_file).resolve()
        if not path.is_file():
            raise FileNotFoundError(f"gate file not found: {gate_file}")
        data = path.read_bytes()
        meta = {
            "source": "file",
            "ref": "",
            "commit": "",
            "path": path.name,
            "sha256": _sha256_bytes(data),
            "bytes": len(data),
        }
        return {"data": data, "meta": meta}

    refs = [gate_ref] if gate_ref else list(DEFAULT_GATE_REFS)
    for ref in refs:
        proc = _git(repo, "show", f"{ref}:{GATE_REPO_PATH}", binary=True)
        if proc.returncode == 0 and proc.stdout:
            data = proc.stdout
            commit_proc = _git(repo, "rev-parse", f"{ref}^{{commit}}")
            commit = commit_proc.stdout.strip() if commit_proc.returncode == 0 else ""
            meta = {
                "source": "git",
                "ref": ref,
                "commit": commit,
                "path": GATE_REPO_PATH,
                "sha256": _sha256_bytes(data),
                "bytes": len(data),
            }
            return {"data": data, "meta": meta}

    local = repo / GATE_REPO_PATH
    if local.is_file():
        data = local.read_bytes()
        meta = {
            "source": "worktree",
            "ref": "",
            "commit": "",
            "path": GATE_REPO_PATH,
            "sha256": _sha256_bytes(data),
            "bytes": len(data),
        }
        return {"data": data, "meta": meta}
    raise FileNotFoundError(
        f"cannot find {GATE_REPO_PATH} in refs {refs} or local worktree under {repo}"
    )


def _run_real_baseline(
    work: Path,
    gate_path: Path,
    repo: Path,
    gate_ref: str,
) -> dict[str, Any]:
    signoff_src = ""
    signoff_text = None
    refs = [gate_ref] if gate_ref else list(DEFAULT_GATE_REFS)
    for ref in refs:
        proc = _git(repo, "show", f"{ref}:docs/ps4/release_signoff.md", binary=True)
        if proc.returncode == 0 and proc.stdout:
            signoff_text = proc.stdout
            signoff_src = f"{ref}:docs/ps4/release_signoff.md"
            break
    if signoff_text is None:
        local = repo / "docs" / "ps4" / "release_signoff.md"
        if local.is_file():
            signoff_text = local.read_bytes()
            signoff_src = "worktree:docs/ps4/release_signoff.md"
    result: dict[str, Any] = {
        "signoff_source": signoff_src,
        "signoff_sha256": _sha256_bytes(signoff_text) if signoff_text is not None else None,
        "ok": False,
        "note": "clean temp root with the real release_signoff.md and no evidence bundle; must report BLOCKED (never PASS)",
    }
    if signoff_text is None:
        result["error"] = "release_signoff.md not found"
        return result
    base = work / "real_baseline"
    root = base / "root"
    (root / "docs" / "ps4").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "ps4" / "release_signoff.md").write_bytes(signoff_text)
    ev = root / "analysis" / "release_gate" / "final"
    json_out = base / "verdict.json"
    run = _run_gate(gate_path, root, ev, json_out, None, [], cwd=base)
    if run["data"] is None:
        result["error"] = f"gate produced no JSON verdict: {run['parse_error']}"
        result["process_exit"] = run["process_exit"]
        return result
    obs = _summarize_verdict(run["data"], work, run["process_exit"])
    result["observed"] = obs
    result["ok"] = (
        run["process_exit"] == 2
        and obs["status"] == "BLOCKED"
        and obs["release_ready"] is False
        and obs["host_checks_passed"] is False
        and obs["gates_pass"] == 0
        and obs["gates_pending"] == 12
        and obs["gates_fail"] == 0
    )
    return result


# ---------------------------------------------------------------------------
# Main verification driver
# ---------------------------------------------------------------------------

def decide_exit_code(*, controls_ok: bool, gaps_open: int, allow_open_gaps: bool) -> int:
    if not controls_ok:
        return 1
    if gaps_open > 0 and not allow_open_gaps:
        return 1
    return 0


def verify_gate(
    *,
    repo: Path,
    gate_file: Path | None,
    gate_ref: str,
    work_root: Path,
    json_out: Path | None = None,
    allow_open_gaps: bool = False,
) -> tuple[dict[str, Any], int]:
    now = _utc_now()
    source = resolve_gate_source(repo, gate_file, gate_ref)
    gate_dir = work_root / "gate"
    gate_dir.mkdir(parents=True, exist_ok=True)
    gate_path = gate_dir / "release_gate.py"
    gate_path.write_bytes(source["data"])
    gate_meta = dict(source["meta"])
    if gate_meta["sha256"] == BASELINE_GATE_SHA256:
        gate_meta["matches_baseline_sha256_21941ba"] = True
    else:
        gate_meta["matches_baseline_sha256_21941ba"] = False

    # Built-in selftest (run from the gate copy directory).
    st_proc = subprocess.run(
        [sys.executable, str(gate_path), "--selftest"],
        cwd=str(gate_dir), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, encoding="utf-8", errors="replace", timeout=120,
    )
    st_match = re.search(r"SELFTEST\s+(\d+)/(\d+)\s+checks passed", st_proc.stdout)
    st_passed = int(st_match.group(1)) if st_match else 0
    st_total = int(st_match.group(2)) if st_match else 0
    st_fail_lines = [
        line for line in st_proc.stdout.splitlines() if line.startswith("FAIL ")
    ]
    st_ok = bool(
        st_proc.returncode == 0 and st_total >= 14 and st_passed == st_total
        and not st_fail_lines
    )
    gate_meta["builtin_selftest"] = {
        "exit_code": st_proc.returncode,
        "passed": st_passed,
        "total": st_total,
        "fail_lines": len(st_fail_lines),
        "ok": st_ok,
    }

    cases = _build_cases()
    results: list[dict[str, Any]] = []
    selftest_obs = {
        "process_exit": st_proc.returncode,
        "exit_code": st_proc.returncode,
        "status": "SELFTEST_PASS" if st_ok else "SELFTEST_FAIL",
        "selftest_passed": st_passed,
        "selftest_total": st_total,
        "selftest_fail_lines": len(st_fail_lines),
    }
    results.append({
        "id": "builtin_selftest",
        "kind": "control",
        "description": "owner gate built-in --selftest passes all checks (>=14)",
        "expected": {"exit_code": 0, "status": "SELFTEST_PASS"},
        "observed": selftest_obs,
        "ok": st_ok,
        "assertion_failures": [] if st_ok else [
            f"builtin selftest ok={st_ok} exit={st_proc.returncode} "
            f"passed={st_passed}/{st_total} fail_lines={len(st_fail_lines)}"
        ],
    })

    cases_dir = work_root / "cases"
    for case in cases:
        base = cases_dir / case.id
        base.mkdir(parents=True, exist_ok=True)
        root, ev, run_dir, extra_args = case.build(base)
        json_out_case = base / "gate_verdict.json"
        run = _run_gate(gate_path, root, ev, json_out_case, run_dir, extra_args, cwd=base)
        assertion_failures: list[str] = []
        if run["data"] is None:
            observed: dict[str, Any] = {
                "process_exit": run["process_exit"],
                "exit_code": None,
                "status": "NO_VERDICT_JSON",
                "parse_error": _normalize_text(run["parse_error"], work_root),
                "stderr_tail": _normalize_text(run["stderr"][-400:], work_root),
            }
            assertion_failures.append("gate did not emit a parseable JSON verdict")
            ok = False
        else:
            observed = _summarize_verdict(run["data"], work_root, run["process_exit"])
            if observed["process_exit"] != observed["exit_code"]:
                assertion_failures.append(
                    f"process exit {observed['process_exit']} != JSON verdict exit {observed['exit_code']}"
                )
            if observed["exit_code"] != case.expected_exit:
                assertion_failures.append(
                    f"exit_code: expected {case.expected_exit}, got {observed['exit_code']}"
                )
            if observed["status"] != case.expected_status:
                assertion_failures.append(
                    f"status: expected {case.expected_status!r}, got {observed['status']!r}"
                )
            if case.extra_assert is not None:
                assertion_failures.extend(case.extra_assert(observed))
            ok = not assertion_failures
        results.append({
            "id": case.id,
            "kind": case.kind,
            "description": case.description,
            "expected": {"exit_code": case.expected_exit, "status": case.expected_status},
            "observed": observed,
            "ok": ok,
            "assertion_failures": assertion_failures,
        })

    baseline = _run_real_baseline(work_root, gate_path, repo, gate_ref)

    by_id = {r["id"]: r for r in results}
    gaps_out: list[dict[str, Any]] = []
    for gap in HARDENING_GAPS:
        probes = []
        for pid in gap["probe_ids"]:
            probe_result = by_id[pid]
            probes.append({
                "id": pid,
                "description": probe_result["description"],
                "expected": probe_result["expected"],
                "observed": {
                    "exit_code": probe_result["observed"].get("exit_code"),
                    "status": probe_result["observed"].get("status"),
                    "release_ready": probe_result["observed"].get("release_ready"),
                    "host_checks_passed": probe_result["observed"].get("host_checks_passed"),
                    "evidence_integrity": probe_result["observed"].get("evidence_integrity"),
                    "anchored": probe_result["observed"].get("anchored"),
                    "verified_files_count": probe_result["observed"].get("verified_files_count"),
                    "run_manifest_checked": probe_result["observed"].get("run_manifest_checked"),
                    "record_complete": probe_result["observed"].get("record_complete"),
                },
                "fail_closed": probe_result["ok"],
            })
        gap_open = any(not probe["fail_closed"] for probe in probes)
        gaps_out.append({
            "id": gap["id"],
            "severity": gap["severity"],
            "title": gap["title"],
            "affected": gap["affected"],
            "recommendation": gap["recommendation"],
            "status": "OPEN" if gap_open else "CLOSED",
            "probes": probes,
        })

    controls = [r for r in results if r["kind"] == "control"]
    controls_passed = sum(1 for r in controls if r["ok"])
    controls_failed = len(controls) - controls_passed
    gaps_open = sum(1 for g in gaps_out if g["status"] == "OPEN")
    gaps_closed = len(gaps_out) - gaps_open
    observations = [r for r in results if r["kind"] == "observation"]
    controls_ok = controls_failed == 0 and bool(baseline.get("ok"))

    if not controls_ok:
        verdict_status = "CONTROLS_FAILED"
    elif gaps_open > 0:
        verdict_status = "CONTROLS_PASS_GAPS_OPEN"
    else:
        verdict_status = "PASS"

    strict_exit = decide_exit_code(controls_ok=controls_ok, gaps_open=gaps_open,
                                   allow_open_gaps=False)
    allow_exit = decide_exit_code(controls_ok=controls_ok, gaps_open=gaps_open,
                                  allow_open_gaps=True)
    exit_code = allow_exit if allow_open_gaps else strict_exit

    tool_path = Path(__file__).resolve()
    evidence: dict[str, Any] = {
        "schema": SCHEMA,
        "generated_utc": now,
        "scope": "offline adversarial verification of the p85 release-gate orchestrator; synthetic fixtures are not hardware evidence",
        "tool": {
            "path": "tools/ps4/release_gate/verify_release_gate_agent35.py",
            "sha256": _sha256_file(tool_path) if tool_path.is_file() else None,
            "bytes": tool_path.stat().st_size if tool_path.is_file() else None,
        },
        "gate": gate_meta,
        "summary": {
            "controls_total": len(controls),
            "controls_passed": controls_passed,
            "controls_failed": controls_failed,
            "hardening_probes_total": sum(len(g["probes"]) for g in gaps_out),
            "hardening_probes_fail_closed": sum(
                1 for g in gaps_out for p in g["probes"] if p["fail_closed"]
            ),
            "hardening_gaps_total": len(gaps_out),
            "hardening_gaps_open": gaps_open,
            "hardening_gaps_closed": gaps_closed,
            "observations_total": len(observations),
            "baseline_ok": bool(baseline.get("ok")),
            "controls_ok": controls_ok,
        },
        "verdict": {
            "status": verdict_status,
            "strict_exit_code": strict_exit,
            "allow_open_gaps_exit_code": allow_exit,
            "exit_code": exit_code,
            "release_ready": False,
            "note": (
                "Offline verification only. No PS4 hardware evidence exists; the 12 hardware "
                "sign-off gates remain PENDING and the release is not release-ready. "
                "Open hardening gaps are fail-closed defects in the orchestrator to fix before "
                "any real PASS run is signed off."
            ),
        },
        "hardening_gaps": gaps_out,
        "observations": [
            {
                "id": r["id"],
                "description": r["description"],
                "expected_per_documented_design": r["expected"],
                "observed": {
                    "exit_code": r["observed"].get("exit_code"),
                    "status": r["observed"].get("status"),
                    "release_ready": r["observed"].get("release_ready"),
                    "run_manifest_checked": r["observed"].get("run_manifest_checked"),
                },
                "note": (
                    "The gate trusts run_record.json (an unhashed control file) and does not "
                    "re-run device_run.py evaluate. This matches the owner gate's own selftest "
                    "release_ready_fixture and README contract; residual risk for real sign-off."
                ),
            }
            for r in observations
        ],
        "checks": results,
        "real_tree_baseline": baseline,
    }
    if json_out is not None:
        json_out = Path(json_out)
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + "\n",
                            encoding="utf-8", newline="\n")
    return evidence, exit_code


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    default_repo = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser(
        description="independent adversarial verification of p85 release_gate.py (agent-35)")
    parser.add_argument("--repo", default=str(default_repo), help="repository root")
    parser.add_argument("--gate-ref", default="",
                        help="git ref containing tools/ps4/release_gate/release_gate.py "
                             "(default: origin/agent-2/p85 then HEAD then worktree)")
    parser.add_argument("--gate-file", default="",
                        help="explicit gate file path (overrides --gate-ref)")
    parser.add_argument("--json-out", default="", help="write verification evidence JSON here")
    parser.add_argument("--allow-open-hardening-gaps", action="store_true",
                        help="exit 0 when controls pass even if hardening gaps are open (baseline mode)")
    parser.add_argument("--keep-workdir", default="",
                        help="keep generated fixtures in this directory (default: temp dir removed at exit)")
    parser.add_argument("--quiet", action="store_true", help="suppress human summary")
    args = parser.parse_args(argv)

    repo = Path(args.repo).resolve()
    gate_file = Path(args.gate_file).resolve() if args.gate_file else None
    json_out = Path(args.json_out).resolve() if args.json_out else None

    temp_dir: str | None = None
    if args.keep_workdir:
        work_root = Path(args.keep_workdir).resolve()
        if work_root.exists() and any(work_root.iterdir()):
            print(f"ERROR: --keep-workdir must be empty or absent: {work_root}", file=sys.stderr)
            return 2
        work_root.mkdir(parents=True, exist_ok=True)
    else:
        temp_dir = tempfile.mkdtemp(prefix="p85_agent35_")
        work_root = Path(temp_dir)

    try:
        evidence, exit_code = verify_gate(
            repo=repo,
            gate_file=gate_file,
            gate_ref=args.gate_ref,
            work_root=work_root,
            json_out=json_out,
            allow_open_gaps=args.allow_open_hardening_gaps,
        )
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    except subprocess.TimeoutExpired as exc:
        print(f"ERROR: subprocess timed out: {exc}", file=sys.stderr)
        return 2
    finally:
        if temp_dir is not None and not args.keep_workdir:
            shutil.rmtree(temp_dir, ignore_errors=True)

    if not args.quiet:
        s = evidence["summary"]
        g = evidence["gate"]
        print(f"GATE SOURCE: {g.get('ref') or g.get('source')} "
              f"commit={g.get('commit') or '-'} sha256={g.get('sha256')}")
        print(f"BUILTIN SELFTEST: {g['builtin_selftest']['passed']}/"
              f"{g['builtin_selftest']['total']} exit={g['builtin_selftest']['exit_code']}")
        print(f"CONTROLS: {s['controls_passed']}/{s['controls_total']} passed, "
              f"{s['controls_failed']} failed")
        print(f"HARDENING GAPS: {s['hardening_gaps_open']} open / "
              f"{s['hardening_gaps_total']} total "
              f"({s['hardening_probes_fail_closed']}/{s['hardening_probes_total']} probes fail-closed)")
        for gap in evidence["hardening_gaps"]:
            if gap["status"] == "OPEN":
                print(f"  OPEN {gap['id']} [{gap['severity']}]: {gap['title']}")
        print(f"REAL-TREE BASELINE: ok={s['baseline_ok']} "
              f"observed={evidence['real_tree_baseline'].get('observed', {}).get('status')} "
              f"exit={evidence['real_tree_baseline'].get('observed', {}).get('exit_code')}")
        print(f"VERDICT: {evidence['verdict']['status']} "
              f"strict_exit={evidence['verdict']['strict_exit_code']} "
              f"allow_open_gaps_exit={evidence['verdict']['allow_open_gaps_exit_code']}")
        failed = [c for c in evidence["checks"] if c["kind"] == "control" and not c["ok"]]
        for check in failed:
            print(f"  FAILED CONTROL {check['id']}: {'; '.join(check['assertion_failures'])}")
    return int(exit_code)


if __name__ == "__main__":
    sys.exit(main())
