#!/usr/bin/env python3
"""p95 helper agent-21: independent p85 15-blocker closure audit + truth verification.

This tool does NOT implement or replace the p95 release gate.  It independently
re-verifies a p95 final candidate tree / verdict bundle fail-closed:

1. Truth verification of ``analysis/release_gate/final_verdict.json``,
   ``analysis/release_gate/final/components.json`` and
   ``analysis/release_gate/final/evidence_manifest.json``:
     * status/exit-code mapping (RELEASE_READY=0, PENDING_CONSOLE=3, BLOCKED=2),
     * ``release_ready`` / ``host_checks_passed`` consistency, console-gate
       count consistency, blocker-list equality with components.json,
     * mandatory evidence manifest anchoring (bytes + SHA-256 recomputed from
       disk, no path traversal, no unlisted extra files other than
       ``evidence_manifest.json`` itself, every component evidence file
       anchored),
     * sign-off doc consistency (12 canonical rows, no PASS rows without a
       verified run dir / no contradiction with the gate console rows).
   A forged ``RELEASE_READY`` or a tampered evidence file fails verification.

2. Independent per-blocker closure evaluation for all 15 p85 verdict blockers
   (pinned baseline ``p85_baseline_blockers_agent21.json``, source verdict
   sha256 8f615b4d...).  Each blocker is evaluated against REAL candidate tree
   files and evidence JSON (not merely by trusting components.json)::
       B01/B10 new PKG v2.1+ release with packaged ELF != p21 796913c1...
       B02/B12 12/12 console gates PASS with verified run dir
       B03/B04 real original golden traces/pairs + p14 parity tool merged
       B05     check_wave5_no_placeholders.py --strict independent rerun == 0
       B06     reports/tasks/p28.md delivered
       B07     ps4_entry.cpp real RuntimeEngine flow + strict entry audit
       B08     p28 recovered runtime modules present in candidate tree
       B09     runtime_engine.* + docs/ps4/runtime_entry_v2.md + host test
       B11     p30 deliverables present in candidate tree
       B13/B14 p94 docs reconciliation + 66-item disposition evidence
       B15     parity_original AND no_placeholder criteria both closed

Exit codes: 0 verification checks all pass (truthful verdict, whether BLOCKED
or RELEASE_READY), 1 verification check failed (e.g. forged verdict / tampered
evidence), 2 usage/internal error.  Note: a truthful BLOCKED verdict still
exits 0 from this *auditor* while reporting ``summary.verdict_status=BLOCKED``
and ``summary.signoff_valid=false``; signoff is only valid when the gate
itself exits 0 / RELEASE_READY (see ``summary.signoff_valid``).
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
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA = "dgps4.p95.blocker-closure-audit.v1"
SCHEMA_VERDICT = "dgps4.p85.release-gate-verdict.v1"
SCHEMA_COMPONENTS = "dgps4.p85.release-gate-components.v1"
SCHEMA_MANIFEST = "dgps4.p85.evidence-manifest.v1"
SCHEMA_BASELINE = "dgps4.p95.p85-baseline-blockers.v1"

P85_VERDICT_SHA256 = "8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304"
P85_COMPONENTS_SHA256 = "274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937"
P85_PKG_ELF_SHA256 = "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c"

STATUS_TO_EXIT = {"RELEASE_READY": 0, "PENDING_CONSOLE": 3, "BLOCKED": 2}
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
ALL_COMPONENTS = ["evidence_integrity"] + REQUIRED_COMPONENTS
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
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
TAG_RE = re.compile(r"ps4-fake-pkg-v(\d+)\.(\d+)")
UNCHECKED_BOX_RE = re.compile(r"^\s*-\s*\[\s*\]", re.M)
REPORT_HEADINGS = ("## Summary", "## Findings", "## Changes", "## Verification", "## Handoff")
STALE_DOC_PATTERNS = [
    (r"No\s+v2(?:\.1)?\s+(?:release|bundle|PKG)[^\n]{0,40}exists", "stale no-v2-release claim"),
    (r"v2(?:\.1)?\s+(?:release|bundle|PKG)[^\n]{0,30}not\s+(?:yet\s+)?published", "stale v2 not-published claim"),
    (r"NOT\s+PUBLISHED[^\n]{0,40}(?:bundle|PKG|v2)", "stale NOT PUBLISHED claim"),
]
REPORT_MIN_BYTES = 900


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_json_safe(path: Path) -> Optional[Any]:
    try:
        return load_json(path)
    except Exception:
        return None


def run_cmd(args: Sequence[str], cwd: Optional[Path] = None, timeout: int = 600) -> Tuple[int, str, str]:
    try:
        p = subprocess.run(
            list(args),
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return p.returncode, p.stdout, p.stderr
    except Exception as exc:  # pragma: no cover - defensive
        return 127, "", f"{type(exc).__name__}: {exc}"


def add_check(checks: List[Dict[str, Any]], cid: str, ok: bool, detail: str) -> bool:
    checks.append({"id": cid, "pass": bool(ok), "detail": str(detail)})
    return bool(ok)


def flatten(obj: Any, prefix: str = "") -> Iterable[Tuple[str, Any]]:
    if isinstance(obj, dict):
        for k, v in obj.items():
            kp = f"{prefix}.{k}" if prefix else str(k)
            yield kp, v
            yield from flatten(v, kp)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            kp = f"{prefix}[{i}]"
            yield kp, v
            yield from flatten(v, kp)


def git_info(root: Path) -> Dict[str, Any]:
    rc, out, _ = run_cmd(["git", "-C", str(root), "rev-parse", "HEAD"], timeout=30)
    head = out.strip() if rc == 0 else ""
    rc2, out2, _ = run_cmd(["git", "-C", str(root), "rev-parse", "--abbrev-ref", "HEAD"], timeout=30)
    branch = out2.strip() if rc2 == 0 else ""
    rc3, out3, _ = run_cmd(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"], timeout=30)
    dirty = bool(out3.strip()) if rc3 == 0 else None
    return {"head": head, "branch": branch, "dirty": dirty}


def tree_files(root: Path) -> List[str]:
    rc, out, _ = run_cmd(["git", "-C", str(root), "ls-files"], timeout=60)
    if rc == 0 and out.strip():
        return [line.strip().replace("\\", "/") for line in out.splitlines() if line.strip()]
    files: List[str] = []
    skip = {".git", "build", "node_modules", "__pycache__"}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip]
        for fn in filenames:
            rel = os.path.relpath(os.path.join(dirpath, fn), root).replace("\\", "/")
            files.append(rel)
    return files


# ---------------------------------------------------------------------------
# Report / doc helpers
# ---------------------------------------------------------------------------
def check_report_file(path: Path) -> Dict[str, Any]:
    res: Dict[str, Any] = {
        "path": str(path),
        "exists": path.is_file(),
        "bytes": 0,
        "missing_headings": [],
        "unchecked_boxes": 0,
        "valid": False,
    }
    if not path.is_file():
        return res
    text = path.read_text(encoding="utf-8", errors="replace")
    res["bytes"] = path.stat().st_size
    res["missing_headings"] = [h for h in REPORT_HEADINGS if h not in text]
    res["unchecked_boxes"] = len(UNCHECKED_BOX_RE.findall(text))
    res["valid"] = (
        res["bytes"] >= REPORT_MIN_BYTES
        and not res["missing_headings"]
        and res["unchecked_boxes"] == 0
    )
    return res


def stale_doc_hits(root: Path) -> List[Dict[str, str]]:
    docs = [
        "README.md",
        "docs/project_status.md",
        "docs/RELEASE_NOTES.md",
        "docs/RELEASE_GAPS.md",
        "docs/ps4/real_port_plan.md",
        "docs/ps4/release_signoff.md",
        "docs/ps4/final_release_gate_status.md",
    ]
    hits: List[Dict[str, str]] = []
    for rel in docs:
        p = root / rel
        if not p.is_file():
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        for pat, label in STALE_DOC_PATTERNS:
            m = re.search(pat, text, re.I)
            if m:
                hits.append({"path": rel, "pattern": label, "excerpt": m.group(0)[:140]})
    return hits


def parse_signoff_rows(path: Path) -> Dict[str, Any]:
    res: Dict[str, Any] = {"exists": path.is_file(), "rows": [], "pass_rows": 0, "pending_rows": 0, "fail_rows": 0}
    if not path.is_file():
        return res
    text = path.read_text(encoding="utf-8", errors="replace")
    row_re = re.compile(
        r"^\|\s*(\d{1,2})\s*\|\s*([^|]+?)\s*\|\s*(PASS|PENDING|FAIL)\s*\|",
        re.M,
    )
    for m in row_re.finditer(text):
        num = int(m.group(1))
        status = m.group(3).upper()
        res["rows"].append({"number": num, "gate": m.group(2).strip(), "status": status})
        if status == "PASS":
            res["pass_rows"] += 1
        elif status == "PENDING":
            res["pending_rows"] += 1
        else:
            res["fail_rows"] += 1
    return res


# ---------------------------------------------------------------------------
# Evidence integrity
# ---------------------------------------------------------------------------
def safe_rel_path(rel: str) -> bool:
    if not isinstance(rel, str) or not rel:
        return False
    normalized = rel.replace("\\", "/")
    if normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized):
        return False
    parts = normalized.split("/")
    return ".." not in parts and "" not in [p for p in parts if p != ""]


def verify_evidence_bundle(ev_dir: Path, components: Dict[str, Any], checks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Verify evidence_manifest.json + components.json anchoring fail-closed."""
    info: Dict[str, Any] = {"ok": False, "manifest_entry_count": 0, "verified_files": 0, "errors": []}
    man_path = ev_dir / "evidence_manifest.json"
    comp_path = ev_dir / "components.json"
    if not man_path.is_file():
        add_check(checks, "evidence_manifest_present", False, f"missing {man_path}")
        info["errors"].append("manifest_missing")
        return info
    if not comp_path.is_file():
        add_check(checks, "components_json_present", False, f"missing {comp_path}")
        info["errors"].append("components_missing")
        return info
    man = load_json_safe(man_path)
    if not isinstance(man, dict):
        add_check(checks, "evidence_manifest_parse", False, "unparseable evidence_manifest.json")
        info["errors"].append("manifest_parse")
        return info
    add_check(checks, "evidence_manifest_schema", man.get("schema") == SCHEMA_MANIFEST, f"schema={man.get('schema')}")
    files = man.get("files")
    ok_list = isinstance(files, list) and len(files) > 0
    add_check(checks, "evidence_manifest_file_list", ok_list, f"entries={len(files) if isinstance(files, list) else 'n/a'}")
    info["manifest_entry_count"] = len(files) if isinstance(files, list) else 0
    add_check(
        checks,
        "evidence_manifest_file_count",
        ok_list and man.get("file_count") == len(files),
        f"file_count={man.get('file_count')} list={len(files) if isinstance(files, list) else 'n/a'}",
    )
    if not ok_list:
        info["errors"].append("manifest_empty")
        return info

    listed: Dict[str, Dict[str, Any]] = {}
    path_ok = True
    hash_ok = True
    byte_ok = True
    errors: List[str] = []
    for entry in files:
        if not isinstance(entry, dict) or not safe_rel_path(entry.get("path", "")):
            path_ok = False
            errors.append(f"unsafe manifest entry: {entry!r}"[:160])
            continue
        rel = entry["path"].replace("\\", "/")
        listed[rel] = entry
        p = ev_dir / rel
        if not p.is_file():
            hash_ok = False
            errors.append(f"missing: {rel}")
            continue
        actual_sha = sha256_file(p)
        actual_bytes = p.stat().st_size
        if actual_sha != entry.get("sha256"):
            hash_ok = False
            errors.append(f"sha mismatch: {rel}")
        if actual_bytes != entry.get("bytes"):
            byte_ok = False
            errors.append(f"bytes mismatch: {rel} ({actual_bytes} != {entry.get('bytes')})")
        else:
            info["verified_files"] += 1
    add_check(checks, "evidence_manifest_paths_safe", path_ok, f"entries={len(listed)} unsafe={0 if path_ok else 'yes'}")
    add_check(checks, "evidence_manifest_hashes_match", hash_ok, f"verified={info['verified_files']}/{len(files)}")
    add_check(checks, "evidence_manifest_bytes_match", byte_ok, f"verified={info['verified_files']}/{len(files)}")

    # Unlisted extra files in the evidence directory (evidence_manifest.json itself is allowed).
    actual_files = set()
    if ev_dir.is_dir():
        for dirpath, _dirnames, filenames in os.walk(ev_dir):
            for fn in filenames:
                rel = os.path.relpath(os.path.join(dirpath, fn), ev_dir).replace("\\", "/")
                actual_files.add(rel)
    allowed_extra = {"evidence_manifest.json"}
    unlisted = sorted(actual_files - set(listed.keys()) - allowed_extra)
    add_check(checks, "evidence_manifest_no_unlisted_files", not unlisted, f"unlisted={unlisted[:8]} count={len(unlisted)}")

    # components.json must itself be anchored with its exact on-disk hash.
    comp_entry = listed.get("components.json")
    comp_anchored = bool(comp_entry and comp_entry.get("sha256") == sha256_file(comp_path)
                         and comp_entry.get("bytes") == comp_path.stat().st_size)
    add_check(checks, "components_json_anchored", comp_anchored,
              f"manifest_sha={comp_entry.get('sha256') if comp_entry else None}")

    # evidence_files declared inside components.json must match the manifest.
    ev_files = components.get("evidence_files")
    if isinstance(ev_files, list):
        declared = {}
        decl_ok = True
        for e in ev_files:
            if not isinstance(e, dict) or not safe_rel_path(e.get("path", "")):
                decl_ok = False
                continue
            declared[e["path"].replace("\\", "/")] = e
        add_check(checks, "components_evidence_files_safe", decl_ok, f"declared={len(declared)}")
        missing_from_manifest = sorted(set(declared) - set(listed))
        add_check(checks, "components_evidence_files_anchored", not missing_from_manifest,
                  f"not_in_manifest={missing_from_manifest[:6]}")
        mismatch = [p for p in declared if p in listed and (
            declared[p].get("sha256") != listed[p].get("sha256") or declared[p].get("bytes") != listed[p].get("bytes"))]
        add_check(checks, "components_evidence_files_hashes_match", not mismatch, f"mismatch={mismatch[:6]}")
    elif isinstance(ev_files, dict):
        add_check(checks, "components_evidence_files_shape", False, "evidence_files is dict (expected list)")
    else:
        add_check(checks, "components_evidence_files_shape", False, "evidence_files missing/invalid")

    # Every per-component evidence reference must exist inside ev_dir and be anchored.
    comp_errors: List[str] = []
    comp_ev_count = 0
    for comp in components.get("components", []) if isinstance(components.get("components"), list) else []:
        cid = comp.get("id", "?")
        entries = comp.get("evidence") or []
        if isinstance(entries, (str, dict)):
            entries = [entries]
        for entry in entries:
            if isinstance(entry, str):
                rel = entry
                pinned = None
            elif isinstance(entry, dict):
                rel = entry.get("path", "")
                pinned = entry.get("sha256")
            else:
                comp_errors.append(f"{cid}: bad evidence entry {entry!r}"[:120])
                continue
            if not safe_rel_path(rel):
                comp_errors.append(f"{cid}: unsafe path {rel!r}")
                continue
            rel = rel.replace("\\", "/")
            comp_ev_count += 1
            if rel not in listed:
                comp_errors.append(f"{cid}: {rel} not anchored in manifest")
                continue
            p = ev_dir / rel
            if not p.is_file():
                comp_errors.append(f"{cid}: {rel} missing on disk")
                continue
            actual = sha256_file(p)
            if actual != listed[rel].get("sha256"):
                comp_errors.append(f"{cid}: {rel} hash mismatch")
            if pinned is not None and str(pinned).lower() != actual:
                comp_errors.append(f"{cid}: {rel} pinned sha mismatch")
        extra_map = comp.get("evidence_sha256")
        if isinstance(extra_map, dict):
            for rel, pinned in extra_map.items():
                if not safe_rel_path(rel):
                    comp_errors.append(f"{cid}: unsafe evidence_sha256 key {rel!r}")
                    continue
                rel = rel.replace("\\", "/")
                if rel not in listed or not (ev_dir / rel).is_file():
                    comp_errors.append(f"{cid}: evidence_sha256 {rel} not anchored")
                elif str(pinned).lower() != sha256_file(ev_dir / rel):
                    comp_errors.append(f"{cid}: evidence_sha256 {rel} mismatch")
    add_check(checks, "component_evidence_anchored", not comp_errors,
              f"refs={comp_ev_count} errors={comp_errors[:6]}")

    info["ok"] = path_ok and hash_ok and byte_ok and comp_anchored and not unlisted and not comp_errors and not missing_from_manifest if isinstance(ev_files, list) else False
    info["errors"] = errors + comp_errors + [f"unlisted:{u}" for u in unlisted]
    return info


# ---------------------------------------------------------------------------
# Verdict truthfulness
# ---------------------------------------------------------------------------
def validate_verdict_truth(
    verdict: Dict[str, Any],
    components: Dict[str, Any],
    signoff: Dict[str, Any],
    tree_dirty: Optional[bool],
    require_clean: bool = True,
) -> List[Dict[str, Any]]:
    checks: List[Dict[str, Any]] = []
    v = verdict.get("verdict") if isinstance(verdict.get("verdict"), dict) else {}
    status = v.get("status")
    exit_code = v.get("exit_code")
    add_check(checks, "verdict_schema", verdict.get("schema") == SCHEMA_VERDICT, f"schema={verdict.get('schema')}")
    add_check(checks, "verdict_status_known", status in STATUS_TO_EXIT, f"status={status}")
    expected_exit = STATUS_TO_EXIT.get(status)
    add_check(checks, "verdict_exit_matches_status", exit_code == expected_exit,
              f"status={status} exit_code={exit_code} expected={expected_exit}")
    release_ready = bool(v.get("release_ready"))
    add_check(checks, "verdict_release_ready_iff_release_ready_status",
              release_ready == (status == "RELEASE_READY"),
              f"release_ready={release_ready} status={status}")

    v_comps = verdict.get("components") if isinstance(verdict.get("components"), list) else []
    c_comps = components.get("components") if isinstance(components.get("components"), list) else []
    v_status = {c.get("id"): c.get("status") for c in v_comps if isinstance(c, dict)}
    c_status = {c.get("id"): c.get("status") for c in c_comps if isinstance(c, dict)}
    add_check(checks, "verdict_required_components_present",
              all(cid in v_status for cid in ALL_COMPONENTS),
              f"missing={[c for c in ALL_COMPONENTS if c not in v_status]}")
    # components.json holds the 13 required components; the verdict additionally
    # injects the derived evidence_integrity row.  Compare every component that
    # components.json declares (and require evidence_integrity in the verdict).
    comp_match_diff = [k for k in c_status if v_status.get(k) != c_status[k]]
    add_check(checks, "verdict_components_match_components_json",
              not comp_match_diff and "evidence_integrity" in v_status and bool(c_status),
              f"diff={comp_match_diff} verdict_extra={sorted(set(v_status) - set(c_status))}")
    statuses_valid = all(s in ("PASS", "FAIL", "BLOCKED", "PENDING", "MISSING") for s in v_status.values())
    add_check(checks, "verdict_component_statuses_valid", statuses_valid, f"statuses={sorted(set(v_status.values()))}")

    required_host_pass = all(v_status.get(cid) == "PASS" for cid in REQUIRED_COMPONENTS)
    hcp = bool(v.get("host_checks_passed"))
    add_check(checks, "verdict_host_checks_passed_consistent", hcp == required_host_pass,
              f"host_checks_passed={hcp} all_required_pass={required_host_pass}")

    comp_blockers: List[str] = []
    blocker_struct_ok = True
    for comp in c_comps:
        if not isinstance(comp, dict):
            continue
        bl = comp.get("blockers")
        if bl is None:
            bl = []
        if not isinstance(bl, list):
            blocker_struct_ok = False
            continue
        for b in bl:
            comp_blockers.append(str(b))
        if comp.get("status") == "PASS" and len(bl) != 0:
            blocker_struct_ok = False
        if comp.get("status") in ("FAIL", "BLOCKED") and len(bl) == 0:
            blocker_struct_ok = False
    add_check(checks, "components_blockers_structurally_consistent", blocker_struct_ok,
              f"component_blockers={len(comp_blockers)}")
    v_blockers = v.get("blockers") if isinstance(v.get("blockers"), list) else []
    # The orchestrator renders verdict blockers as "[component] <blocker text>".
    vb_unprefixed = [re.sub(r"^\[[^\]]+\]\s*", "", str(x)) for x in v_blockers]
    vb_set = sorted(vb_unprefixed)
    cb_set = sorted(comp_blockers)
    add_check(checks, "verdict_blockers_equal_component_blockers", vb_set == cb_set,
              f"verdict={len(vb_set)} component_sum={len(cb_set)}")

    cg = verdict.get("console_gates") if isinstance(verdict.get("console_gates"), dict) else {}
    rows = cg.get("rows") if isinstance(cg.get("rows"), list) else []
    row_statuses = [r.get("status") for r in rows if isinstance(r, dict)]
    row_keys = [r.get("key") for r in rows if isinstance(r, dict)]
    add_check(checks, "console_rows_count_12", len(rows) == 12, f"rows={len(rows)}")
    add_check(checks, "console_rows_keys_canonical", set(row_keys) == set(GATE_KEYS),
              f"missing={sorted(set(GATE_KEYS) - set(row_keys))} extra={sorted(set(row_keys) - set(GATE_KEYS))}")
    add_check(checks, "console_row_statuses_valid", all(s in ("PASS", "PENDING", "FAIL") for s in row_statuses),
              f"statuses={sorted(set(row_statuses))}")
    n_pass = row_statuses.count("PASS")
    n_pending = row_statuses.count("PENDING")
    n_fail = row_statuses.count("FAIL")
    add_check(checks, "console_gate_counts_consistent",
              cg.get("gates_pass") == n_pass and cg.get("gates_pending") == n_pending and cg.get("gates_fail") == n_fail,
              f"reported=({cg.get('gates_pass')},{cg.get('gates_pending')},{cg.get('gates_fail')}) rows=({n_pass},{n_pending},{n_fail})")
    if n_pass > 0:
        add_check(checks, "console_pass_requires_verified_run_dir",
                  bool(cg.get("run_dir_verified")) and bool(cg.get("record_complete")),
                  f"pass_rows={n_pass} run_dir_verified={cg.get('run_dir_verified')} record_complete={cg.get('record_complete')}")
    else:
        add_check(checks, "console_no_pass_truthful_pending", cg.get("run_dir_verified") is False,
                  f"run_dir_verified={cg.get('run_dir_verified')} pass_rows=0")
    truth_errors = cg.get("truth_errors") or []
    add_check(checks, "console_truth_errors_empty", len(truth_errors) == 0, f"truth_errors={truth_errors[:3]}")

    # Sign-off doc must not contradict verdict console gate rows.
    if signoff.get("exists"):
        signoff_ok = True
        detail = f"rows={len(signoff.get('rows', []))} pass={signoff.get('pass_rows')} pending={signoff.get('pending_rows')} fail={signoff.get('fail_rows')}"
        if len(signoff.get("rows", [])) != 12:
            signoff_ok = False
        if n_pass == 0 and signoff.get("pass_rows", 0) > 0:
            signoff_ok = False
        if n_pass > 0 and signoff.get("pass_rows", 0) < n_pass:
            signoff_ok = False
        if n_fail == 0 and signoff.get("fail_rows", 0) > 0:
            signoff_ok = False
        add_check(checks, "signoff_doc_consistent_with_console_rows", signoff_ok, detail)
    else:
        add_check(checks, "signoff_doc_present", False, "docs/ps4/release_signoff.md missing")

    # Full RELEASE_READY requirements.
    if status == "RELEASE_READY":
        add_check(checks, "release_ready_all_components_pass",
                  all(v_status.get(cid) == "PASS" for cid in ALL_COMPONENTS),
                  f"non_pass={[k for k, s in v_status.items() if s != 'PASS']}")
        add_check(checks, "release_ready_no_blockers", len(v_blockers) == 0, f"blockers={len(v_blockers)}")
        add_check(checks, "release_ready_console_12_pass", n_pass == 12 and n_pending == 0 and n_fail == 0,
                  f"pass={n_pass} pending={n_pending} fail={n_fail}")
        add_check(checks, "release_ready_run_dir_verified", bool(cg.get("run_dir_verified")) and bool(cg.get("record_complete")),
                  f"run_dir_verified={cg.get('run_dir_verified')} record_complete={cg.get('record_complete')}")
    if status == "PENDING_CONSOLE":
        add_check(checks, "pending_console_all_components_pass", required_host_pass,
                  f"non_pass={[k for k in REQUIRED_COMPONENTS if v_status.get(k) != 'PASS']}")
        add_check(checks, "pending_console_no_blockers", len(v_blockers) == 0, f"blockers={len(v_blockers)}")
        add_check(checks, "pending_console_no_release_ready", release_ready is False, f"release_ready={release_ready}")
    if status == "BLOCKED":
        add_check(checks, "blocked_not_release_ready", release_ready is False, f"release_ready={release_ready}")
        add_check(checks, "blocked_has_blockers_or_nonpass",
                  len(v_blockers) > 0 or any(s != "PASS" for s in v_status.values()),
                  f"blockers={len(v_blockers)} nonpass={[k for k, s in v_status.items() if s != 'PASS']}")
    if require_clean and tree_dirty is not None:
        add_check(checks, "gate_tree_clean", tree_dirty is False, f"dirty={tree_dirty}")
    return checks


# ---------------------------------------------------------------------------
# Evidence JSON scanning helpers
# ---------------------------------------------------------------------------
def collect_evidence_docs(root: Path, ev_dir: Path) -> List[Tuple[str, Any, str]]:
    """Collect JSON evidence docs from ev_dir and candidate analysis dirs."""
    paths: List[Path] = []
    seen = set()
    if ev_dir.is_dir():
        for p in sorted(ev_dir.rglob("*.json")):
            if p.name == "evidence_manifest.json":
                continue
            rp = p.resolve()
            if rp not in seen:
                seen.add(rp)
                paths.append(p)
    for sub in ("analysis/release_gate", "analysis/p30", "analysis/p29", "analysis/release", "analysis/p95"):
        d = root / sub
        if not d.is_dir():
            continue
        for p in sorted(d.rglob("*.json")):
            if p.name in ("evidence_manifest.json",):
                continue
            rp = p.resolve()
            if rp not in seen:
                seen.add(rp)
                paths.append(p)
    docs: List[Tuple[str, Any, str]] = []
    for p in paths:
        try:
            raw = p.read_text(encoding="utf-8", errors="replace")
            obj = json.loads(raw)
        except Exception:
            continue
        try:
            rel = str(p.relative_to(root)).replace("\\", "/")
        except Exception:
            rel = str(p)
        docs.append((rel, obj, raw))
    return docs


def extract_elf_shas_from_obj(obj: Any) -> List[Tuple[str, str]]:
    out: List[Tuple[str, str]] = []
    for key, val in flatten(obj):
        if not isinstance(val, str):
            continue
        if not HEX64_RE.match(val.lower()):
            continue
        lk = key.lower()
        if re.search(r"elf|eboot", lk) and re.search(r"sha|hash|digest", lk):
            out.append((key, val.lower()))
    return out


def doc_positive_indicator(obj: Any) -> bool:
    for key, val in flatten(obj):
        lk = key.lower()
        if isinstance(val, bool):
            if any(t in lk for t in ("ok", "pass", "verified", "valid", "success", "complete")) and not any(
                t in lk for t in ("not_", "no_", "fail", "missing", "gap", "pending")
            ):
                if val:
                    return True
        elif isinstance(val, str):
            v = val.strip().upper()
            leaf = lk.split(".")[-1]
            if leaf in ("status", "verdict", "overall", "result", "state", "outcome") and v in (
                "PASS", "PASSED", "OK", "VERIFIED", "SUCCESS", "COMPLETE", "RELEASED", "READY", "VERIFIED_OK"
            ):
                return True
        elif isinstance(val, int) and not isinstance(val, bool):
            if lk.endswith("exit_code") and val == 0:
                return True
    return False


def doc_negative_indicator(obj: Any) -> bool:
    for key, val in flatten(obj):
        lk = key.lower()
        leaf = lk.split(".")[-1]
        if leaf == "errors" and isinstance(val, list) and len(val) > 0:
            return True
        if leaf in ("status", "verdict", "overall", "result", "state", "outcome") and isinstance(val, str):
            if val.strip().upper() in ("FAIL", "FAILED", "BLOCKED", "PENDING", "ERROR", "PENDING_CONSOLE", "NOT_READY"):
                return True
        if leaf == "exit_code" and isinstance(val, int) and not isinstance(val, bool) and val != 0:
            return True
        if isinstance(val, bool) and leaf in ("ok", "passed", "verified", "valid", "success") and not val:
            if "selftest" not in lk and "test" not in lk and "check" not in lk:
                return True
    return False


ORIG_COUNT_KEY_RE = re.compile(
    r"^(originals?|real_originals?|original_goldens?|original_traces?|original_cases?|"
    r"original_pairs?|original_frames?|original_replays?|original_count|original_total|"
    r"original_executed|original_runs?|original_matched|original_passed|"
    r"originals?_?count|goldens?_?original)$",
    re.I,
)
ORIG_SIZE_KEY_RE = re.compile(
    r"(byte|size|len|sha|hash|digest|ms$|sec|duration|offset|path|file|mtime|timestamp|elapsed|mb|kb)",
    re.I,
)


def extract_original_counts(obj: Any, allow_pair_keys: bool = False) -> List[Tuple[str, int]]:
    """Extract positive count evidence for REAL original goldens/pairs only.

    Rejects booleans, size/hash/duration fields and anything keyed as
    ``synthetic*`` so synthetic-only fixtures can never close a blocker.
    """
    counts: List[Tuple[str, int]] = []

    def record(kp: str, k: str, v: Any) -> None:
        kl = str(k).lower()
        if "synthetic" in kl or "fake" in kl or ORIG_SIZE_KEY_RE.search(kl):
            return
        matched = bool(ORIG_COUNT_KEY_RE.match(kl))
        if not matched and allow_pair_keys and kl in ("pairs", "matched_pairs", "real_pairs", "screenshot_pairs",
                                                      "pairs_matched", "pairs_produced", "pairs_verified"):
            matched = True
        if not matched:
            return
        if isinstance(v, bool):
            return
        if isinstance(v, int) and v > 0:
            counts.append((kp, v))
        elif isinstance(v, float) and v > 0:
            counts.append((kp, int(v)))
        elif isinstance(v, list) and len(v) > 0:
            counts.append((kp, len(v)))
        elif isinstance(v, dict):
            for kk, vv in v.items():
                kkl = str(kk).lower()
                if isinstance(vv, bool) or ORIG_SIZE_KEY_RE.search(kkl):
                    continue
                if isinstance(vv, (int, float)) and vv > 0 and any(
                    t in kkl for t in ("count", "total", "passed", "executed", "golden", "trace", "pair", "frame", "match", "originals")
                ):
                    counts.append((kp + "." + str(kk), int(vv)))

    def walk(o: Any, key: str) -> None:
        if isinstance(o, dict):
            for k, v in o.items():
                kp = f"{key}.{k}" if key else str(k)
                record(kp, str(k), v)
                walk(v, kp)
        elif isinstance(o, list):
            for i, x in enumerate(o[:80]):
                walk(x, f"{key}[{i}]")

    walk(obj, "")
    return counts


def scan_parity_evidence(root: Path, ev_dir: Path, docs: List[Tuple[str, Any, str]]) -> List[Dict[str, Any]]:
    hits: List[Dict[str, Any]] = []
    for rel, obj, _raw in docs:
        lr = rel.lower()
        if not any(t in lr for t in ("parity", "golden", "original", "p89", "p14", "p88")):
            continue
        pair_ctx = any(t in lr for t in ("p88", "screenshot", "pair"))
        for key, cnt in extract_original_counts(obj, allow_pair_keys=pair_ctx):
            hits.append({"file": rel, "key": key, "count": cnt})
    # Also scan analysis/reports JSON files whose paths suggest parity evidence.
    extra_paths: List[Path] = []
    for sub in ("analysis", "reports/evidence"):
        d = root / sub
        if not d.is_dir():
            continue
        for p in sorted(d.rglob("*.json")):
            rel = str(p.relative_to(root)).replace("\\", "/").lower()
            if any(t in rel for t in ("parity", "golden", "original", "p89", "p14", "p88")):
                extra_paths.append(p)
    seen_rel = {h["file"] for h in hits}
    for p in extra_paths:
        obj = load_json_safe(p)
        if obj is None:
            continue
        rel = str(p.relative_to(root)).replace("\\", "/")
        if rel in seen_rel and any(h["file"] == rel for h in hits):
            continue
        pair_ctx = any(t in rel.lower() for t in ("p88", "screenshot", "pair"))
        for key, cnt in extract_original_counts(obj, allow_pair_keys=pair_ctx):
            hits.append({"file": rel, "key": key, "count": cnt})
    # Deduplicate.
    uniq = {}
    for h in hits:
        uniq[(h["file"], h["key"])] = h
    return sorted(uniq.values(), key=lambda x: (x["file"], x["key"]))


def manifest_original_entries(manifest_obj: Any) -> Tuple[int, List[str]]:
    """Count entries in a golden manifest whose source is a REAL original capture."""
    ids: List[str] = []
    if not isinstance(manifest_obj, dict):
        return 0, ids
    entries = manifest_obj.get("entries")
    if not isinstance(entries, list):
        return 0, ids
    for e in entries:
        if not isinstance(e, dict):
            continue
        src = str(e.get("source", "")).lower()
        prov = str(e.get("provenance", "")).lower()
        path = str(e.get("path", "")).lower()
        eid = str(e.get("id", e.get("name", "")))
        if "synthetic" in src or "synthetic" in prov or "synthetic" in path:
            continue
        if src == "original" or "original" in prov or path.startswith("originals/") or "original" in eid.lower():
            ids.append(eid or path)
    return len(ids), ids


def strip_json_comments_noop(_text: str) -> str:
    return _text


# ---------------------------------------------------------------------------
# Closure evaluators
# ---------------------------------------------------------------------------
def comp_status(components: Dict[str, Any], cid: str) -> str:
    for c in components.get("components", []) if isinstance(components.get("components"), list) else []:
        if isinstance(c, dict) and c.get("id") == cid:
            return str(c.get("status"))
    return "MISSING"


def release_tag_versions(docs: List[Tuple[str, Any, str]]) -> List[Dict[str, Any]]:
    out = []
    for rel, _obj, raw in docs:
        for m in TAG_RE.finditer(raw):
            out.append({"file": rel, "tag": f"ps4-fake-pkg-v{m.group(1)}.{m.group(2)}",
                        "version": [int(m.group(1)), int(m.group(2))]})
    return out


def evaluate_release_artifacts(
    root: Path, ev_dir: Path, docs: List[Tuple[str, Any, str]], components: Dict[str, Any]
) -> Dict[str, Any]:
    """B01/B10: published PKG v2.1+ with packaged ELF != p21 ELF + verification."""
    observed: List[str] = []
    ra_status = comp_status(components, "release_artifacts")
    p30_status = comp_status(components, "p30_release")
    observed.append(f"component release_artifacts={ra_status} p30_release={p30_status}")
    tags = release_tag_versions(docs)
    new_tags = sorted({t["tag"] for t in tags if tuple(t["version"]) > (2, 0)})
    old_tags = sorted({t["tag"] for t in tags if tuple(t["version"]) <= (2, 0)})
    observed.append(f"release_tags_evidenced new={new_tags[:6]} old={old_tags[:6]}")

    positive_proofs: List[Dict[str, Any]] = []
    p21_mentions: List[str] = []
    for rel, obj, raw in docs:
        if P85_PKG_ELF_SHA256 in raw:
            p21_mentions.append(rel)
        elfs = extract_elf_shas_from_obj(obj)
        # Also regex ELF sha in text (non-JSON field formats).
        for m in re.finditer(r"(?:packaged[_ -]?elf|final[_ -]?elf|new[_ -]?elf|elf)[_ -]?sha256[\"']?\s*[:=]\s*[\"']?([0-9a-f]{64})", raw, re.I):
            elfs.append(("regex:" + m.group(0)[:40], m.group(1).lower()))
        non_p21 = sorted({(k, s) for k, s in elfs if s != P85_PKG_ELF_SHA256})
        if not non_p21:
            continue
        has_new_tag = any(tuple(t["version"]) > (2, 0) for t in release_tag_versions([(rel, obj, raw)])) or bool(
            re.search(r"v2[._]1|pkg[_-]?v2[._]1|p95", rel, re.I)
        )
        pos = doc_positive_indicator(obj)
        neg = doc_negative_indicator(obj)
        if has_new_tag and (pos or ra_status == "PASS") and not neg:
            positive_proofs.append({"file": rel, "elf_shas": [s for _, s in non_p21][:4], "new_tag_evidence": True,
                                    "positive_indicator": pos})
    observed.append(f"p21_elf_mentions_in_evidence={p21_mentions[:5]} count={len(p21_mentions)}")
    if positive_proofs:
        observed.append(f"non_p21_elf_proofs={positive_proofs[:4]}")
    if positive_proofs and ra_status == "PASS" and p30_status == "PASS":
        return {
            "closed": True,
            "reason": "new PKG v2.1+ artifact verification evidences packaged ELF sha != p21 796913c1 with release_artifacts=PASS p30_release=PASS",
            "observed": observed,
        }
    if not new_tags:
        observed.append("no ps4-fake-pkg-v2.1+ tag evidenced in candidate evidence JSON")
    if positive_proofs and (ra_status != "PASS" or p30_status != "PASS"):
        observed.append(f"evidence alone is not enough: release_artifacts={ra_status} p30_release={p30_status}")
        reason = (f"new-ELF evidence exists but release_artifacts={ra_status} p30_release={p30_status}; "
                  "both components must be PASS")
    elif p21_mentions:
        observed.append("evidence still references p21 packaged ELF 796913c1")
        reason = "no verified new PKG v2.1+ artifact with packaged ELF != p21 796913c1 found in candidate evidence"
    else:
        reason = "no verified new PKG v2.1+ artifact with packaged ELF != p21 796913c1 found in candidate evidence"
    return {"closed": False, "reason": reason, "observed": observed}


def evaluate_console(verdict: Dict[str, Any], components: Dict[str, Any]) -> Dict[str, Any]:
    cg = verdict.get("console_gates") if isinstance(verdict.get("console_gates"), dict) else {}
    observed = [
        f"gates_pass={cg.get('gates_pass')} gates_pending={cg.get('gates_pending')} gates_fail={cg.get('gates_fail')}",
        f"run_dir_verified={cg.get('run_dir_verified')} record_complete={cg.get('record_complete')}",
    ]
    closed = (
        cg.get("gates_pass") == 12
        and cg.get("gates_pending") == 0
        and cg.get("gates_fail") == 0
        and bool(cg.get("run_dir_verified"))
        and bool(cg.get("record_complete"))
        and not (cg.get("truth_errors") or [])
    )
    return {
        "closed": closed,
        "reason": "12/12 console gates PASS with verified run dir" if closed else "no PS4 console evidence: console gates not 12/12 PASS",
        "observed": observed,
    }


def evaluate_parity(
    root: Path, ev_dir: Path, docs: List[Tuple[str, Any, str]], components: Dict[str, Any]
) -> Dict[str, Any]:
    observed: List[str] = []
    status = comp_status(components, "parity_original")
    observed.append(f"component parity_original={status}")
    hits = scan_parity_evidence(root, ev_dir, docs)
    observed.append(f"original_count_hits={len(hits)}")
    if hits:
        observed.append("counts=" + "; ".join(f"{h['file']}:{h['key']}={h['count']}" for h in hits[:6]))
    manifest_path = root / "tools/parity/goldens/manifest.json"
    man_count, man_ids = 0, []
    if manifest_path.is_file():
        man_count, man_ids = manifest_original_entries(load_json_safe(manifest_path))
        if man_count > 0:
            hits = list(hits) + [{"file": "tools/parity/goldens/manifest.json", "key": "source=original entries",
                                  "count": man_count}]
        observed.append(f"manifest_original_entries={man_count} ids={man_ids[:8]}")
    # Also accept explicit p89 evidence with real-original boolean + counts.
    tool_files = ["tools/parity/run_parity.py", "tools/parity/diff.py", "tools/parity/goldens.py", "tools/parity/runner.py"]
    tool_present = all((root / f).is_file() for f in tool_files)
    observed.append(f"p14_parity_tool_merged={tool_present}")
    closed = status == "PASS" and bool(hits) and tool_present
    if closed:
        reason = "parity_original PASS with real original golden counts > 0 and p14 parity tool merged"
    elif status != "PASS":
        reason = "parity_original component is not PASS"
    elif not hits:
        reason = "no positive original-golden count found in candidate evidence (synthetic-only / 0 originals)"
    else:
        reason = "p14 parity tool files not present in candidate tree"
    return {"closed": closed, "reason": reason, "observed": observed, "original_counts": hits[:20]}


def evaluate_p14_merged(
    root: Path, ev_dir: Path, docs: List[Tuple[str, Any, str]], files: List[str], components: Dict[str, Any]
) -> Dict[str, Any]:
    observed: List[str] = []
    required = ["tools/parity/run_parity.py", "tools/parity/diff.py", "tools/parity/goldens.py", "tools/parity/runner.py"]
    missing = [f for f in required if f not in files]
    observed.append(f"parity_tool_files_missing={missing}")
    manifest_path = root / "tools/parity/goldens/manifest.json"
    manifest_orig = 0
    manifest_ids: List[str] = []
    if manifest_path.is_file():
        obj = load_json_safe(manifest_path)
        if obj is not None:
            manifest_orig, manifest_ids = manifest_original_entries(obj)
            orig_hits = extract_original_counts(obj)
            manifest_orig = max(manifest_orig, sum(h[1] for h in orig_hits))
        observed.append(f"golden_manifest_original_entries={manifest_orig} ids={manifest_ids[:8]}")
    else:
        observed.append("golden_manifest missing at tools/parity/goldens/manifest.json")
    orig_tree_files = [f for f in files if f.startswith("tools/parity/goldens/") and "original" in f.lower()
                       and "synthetic" not in f.lower() and not f.endswith("manifest.json")]
    observed.append(f"original_golden_files_in_tree={len(orig_tree_files)} sample={orig_tree_files[:4]}")
    ev_hits = scan_parity_evidence(root, ev_dir, docs)
    observed.append(f"original_counts_in_evidence={len(ev_hits)}")
    report = check_report_file(root / "reports/tasks/p89.md")
    observed.append(f"reports/tasks/p89.md valid={report['valid']} bytes={report['bytes']}")
    cache = Path(r"C:\dgps4-cache\original")
    observed.append(f"host_original_cache_present={cache.is_dir()}")
    closed = (not missing) and report["valid"] and (manifest_orig > 0 or len(orig_tree_files) > 0 or len(ev_hits) > 0)
    if closed:
        reason = "p14 parity tool merged in candidate tree and original goldens present/evidenced"
    elif missing:
        reason = "p14 parity tool files not merged in candidate tree"
    elif not report["valid"]:
        reason = "reports/tasks/p89.md missing/invalid"
    else:
        reason = "no real original goldens present (synthetic-only)"
    return {"closed": closed, "reason": reason, "observed": observed}


def evaluate_no_placeholder(root: Path, components: Dict[str, Any]) -> Dict[str, Any]:
    observed: List[str] = []
    status = comp_status(components, "no_placeholder")
    observed.append(f"component no_placeholder={status}")
    scanner = root / "tools/ci/check_wave5_no_placeholders.py"
    if not scanner.is_file():
        return {"closed": False, "reason": "strict no-placeholder scanner missing in candidate tree", "observed": observed}
    tmp = Path(tempfile.mkdtemp(prefix="p95_agent21_np_"))
    out_json = tmp / "np.json"
    try:
        rc, out, err = run_cmd([sys.executable, str(scanner), "--root", str(root), "--strict", "--json-out", str(out_json)], timeout=300)
        summary: Dict[str, Any] = {}
        if out_json.is_file():
            obj = load_json_safe(out_json)
            if isinstance(obj, dict):
                summary = obj.get("summary") or {}
        observed.append(
            "strict_scan rc={rc} status={status} blockers={blockers} warnings={warnings} findings={findings} files={files}".format(
                rc=rc,
                status=summary.get("status"),
                blockers=summary.get("blockers"),
                warnings=summary.get("warnings"),
                findings=summary.get("findings"),
                files=summary.get("files_scanned"),
            )
        )
        closed = (
            rc == 0
            and summary.get("status") == "PASS"
            and summary.get("blockers") == 0
            and summary.get("warnings") == 0
            and summary.get("findings") == 0
        )
        reason = (
            "independent strict no-placeholder scan exit 0 with 0 blockers/warnings/findings"
            if closed
            else f"strict no-placeholder scan still has findings (rc={rc}, blockers={summary.get('blockers')}, warnings={summary.get('warnings')})"
        )
        return {"closed": closed, "reason": reason, "observed": observed, "scan_summary": summary}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def evaluate_p28_report(root: Path) -> Dict[str, Any]:
    rep = check_report_file(root / "reports/tasks/p28.md")
    observed = [f"reports/tasks/p28.md exists={rep['exists']} bytes={rep['bytes']} valid={rep['valid']} missing_headings={rep['missing_headings']}"]
    return {
        "closed": rep["valid"],
        "reason": "reports/tasks/p28.md delivered and valid" if rep["valid"] else "reports/tasks/p28.md missing or invalid",
        "observed": observed,
    }


STRICT_FLOW_STATES = ("Boot", "Title", "Menu", "Bar", "Search", "Result", "Pause", "Settings", "SaveLoad")

STRICT_SUBSYSTEM_PATTERNS: Dict[str, Tuple[str, ...]] = {
    "runtime_boot": (
        "BootFlow", "BootSlice", "boot_slice", "run_runtime_session", "run_runtime_app",
        "RuntimeEngine", "RealRuntimeEngine", "RuntimeSession", "runtime_app.h", "runtime_engine",
    ),
    "story_event": ("story/", "event_runtime", "EventRuntime", "EventScript", "ScriptVm", "ScriptRunner", "event_script"),
    "gameplay": (
        "MainGameSession", "main_game_session", "BarRuntime", "bar_runtime", "SearchRuntime",
        "search_runtime", "GameSession", "gameplay/",
    ),
    "ui": ("UiFlowRuntime", "ui_flow", "RealScreenRenderer", "UiRenderer", "UiScreen", "ui/"),
    "render": ("render/renderer.h", "Ps4VideoPresenter", "Renderer", "overlay_callback", "DgTextureLibrary"),
    "audio": ("audio/", "Ps4AudioRuntime", "Mixer", "CueController", "audio::"),
    "input": ("input/", "RuntimeInput", "InputManager", "InputRouter", "Input"),
    "video": ("video/", "VideoService", "Ps4VideoPresentation", "video_service"),
    "persistence": ("persistence/", "PersistenceService", "SaveSlot", "save::", "Bcs"),
    "assets": ("assets/", "AssetRegistry"),
}

STRICT_ENGINE_TOKENS = (
    "RuntimeEngine", "RealRuntimeEngine", "RuntimeSession", "run_runtime_session", "run_runtime_app",
    "MainGameSession", "main_game_session", "SearchRuntime", "search_runtime", "BarRuntime", "bar_runtime",
    "BootFlow", "UiFlowRuntime", "RealScreenRenderer", "EventRuntime", "EventScript", "ScriptVm",
)
STRICT_FLOW_CRITICAL = (
    "RuntimeEngine", "RealRuntimeEngine", "RuntimeSession", "run_runtime_session", "MainGameSession",
    "main_game_session", "SearchRuntime", "search_runtime", "BootFlow", "UiFlowRuntime",
    "RealScreenRenderer", "EventRuntime", "ScriptVm",
)
STRICT_ENTRY_HOOKS = (
    "RuntimeEngine", "RealRuntimeEngine", "RuntimeSession", "run_runtime_session", "run_runtime_app",
    "MainGameSession", "BootFlow", "UiFlowRuntime", "stateTelemetry", "attachTelemetry",
    "finishStateTelemetry", "RuntimeFlowState", "overlay_callback", "runtime_engine",
)
STRICT_UI_RENDERER_TOKENS = (
    "RealScreenRenderer", "real_screen_renderer", "UiFlowRuntime", "ui_flow", "UiRenderer", "UiScreen",
    "ui_screen", "renderOverlay", "render_overlay", "draw_overlay", "overlay_renderer", "UIRender",
)
STRICT_PLACEHOLDER_RE = re.compile(r"\b(placeholder|TODO|FIXME|not implemented|unimplemented)\b", re.I)
TELEMETRY_ONLY_FILES = {"runtime_state_telemetry.h", "runtime_state_telemetry.hpp", "runtime_state_telemetry.cpp"}


def strip_cpp_comments(text: str) -> str:
    """Remove // and /* */ comments while preserving string/char literals."""
    out: List[str] = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] not in "\r\n":
                i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                if text[i] == "\n":
                    out.append("\n")
                i += 1
            i = min(n, i + 2)
            continue
        if c in ('"', "'"):
            quote = c
            out.append(c)
            i += 1
            while i < n:
                ch = text[i]
                out.append(ch)
                i += 1
                if ch == "\\" and i < n:
                    out.append(text[i])
                    i += 1
                elif ch == quote:
                    break
            continue
        out.append(c)
        i += 1
    return "".join(out)


def evaluate_entry_wiring(root: Path, files: List[str]) -> Dict[str, Any]:
    """Strict static ps4_entry/runtime flow audit (mirrors agent-16 entry_audit).

    Also executes the agent-16 strict audit tool when it is present in the
    candidate tree and requires it to pass 10/10.
    """
    observed: List[str] = []
    ps4_dir = root / "src/ps4_app"
    entry_path = ps4_dir / "ps4_entry.cpp"
    source_paths: List[Path] = []
    if ps4_dir.is_dir():
        source_paths = sorted(p for p in ps4_dir.iterdir()
                              if p.is_file() and p.suffix.lower() in (".cpp", ".cc", ".cxx", ".h", ".hpp"))
    raw: Dict[str, str] = {}
    code: Dict[str, str] = {}
    for p in source_paths:
        t = p.read_text(encoding="utf-8", errors="replace")
        raw[p.name] = t
        code[p.name] = strip_cpp_comments(t)
    flow_names = sorted(n for n in code if n not in TELEMETRY_ONLY_FILES)
    flow_code = "\n".join(code[n] for n in flow_names)
    entry_code = code.get("ps4_entry.cpp", "")
    entry_raw = raw.get("ps4_entry.cpp", "")
    observed.append(f"ps4_app_files={sorted(code)} flow_files={flow_names} ps4_entry_bytes={len(entry_raw.encode('utf-8'))}")

    # 1. entry must hook a real engine / telemetry seam
    entry_hooks = [t for t in STRICT_ENTRY_HOOKS if t in entry_code]
    if re.search(r"\b\w*Engine\w*\b", entry_code):
        entry_hooks.append("identifier:*Engine*")
    entry_hook = len(entry_hooks) >= 1
    observed.append(f"entry_hook={entry_hook} hooks={sorted(set(entry_hooks))}")

    # 2. non-telemetry flow driver tokens
    driver_tokens = [t for t in STRICT_ENGINE_TOKENS if t in flow_code]
    if re.search(r"\b\w*Engine\w*\b", flow_code):
        driver_tokens.append("identifier:*Engine*")
    flow_critical = [t for t in STRICT_FLOW_CRITICAL if t in flow_code]
    engine_ok = len(set(driver_tokens)) >= 3 and len(set(flow_critical)) >= 1
    observed.append(f"engine_driver_ok={engine_ok} tokens={sorted(set(driver_tokens))[:8]} flow_critical={sorted(set(flow_critical))[:6]}")

    # 3. all nine flow states entered from flow code
    entered: Dict[str, int] = {}
    for st in STRICT_FLOW_STATES:
        hits = re.findall(r"(?:\.|->|\b)enter\s*\(\s*RuntimeFlowState::" + st + r"\b", flow_code)
        if hits:
            entered[st] = len(hits)
    missing_states = [s for s in STRICT_FLOW_STATES if s not in entered]
    total_enter = len(re.findall(r"(?:\.|->|\b)enter\s*\(\s*RuntimeFlowState::\w+", flow_code))
    states_ok = not missing_states and total_enter >= len(STRICT_FLOW_STATES)
    observed.append(f"flow_states_entered={len(entered)}/9 enter_calls={total_enter} missing={missing_states}")

    # 4. all subsystem groups referenced in non-telemetry flow code
    missing_groups = [g for g, toks in STRICT_SUBSYSTEM_PATTERNS.items() if not any(t in flow_code for t in toks)]
    observed.append(f"subsystem_groups={len(STRICT_SUBSYSTEM_PATTERNS) - len(missing_groups)}/{len(STRICT_SUBSYSTEM_PATTERNS)} missing={missing_groups}")

    # 5. telemetry created, bound and finished in entry
    has_app_tel = "AppTelemetry" in entry_code
    has_bind = any(t in entry_code for t in ("attachTelemetry", "config.telemetry", "stateTelemetry(", "stateTelemetry()"))
    has_finish = any(t in entry_code for t in ("finishStateTelemetry", "stateTelemetry().finish", ".finish("))
    has_state_symbol = any(t in entry_code for t in (
        "RuntimeStateTelemetry", "RuntimeFlowState", "stateTelemetry", "attachTelemetry", "finishStateTelemetry"))
    telemetry_ok = has_app_tel and has_bind and has_finish and has_state_symbol
    observed.append(f"telemetry_bound app={has_app_tel} bind={has_bind} finish={has_finish} state_symbol={has_state_symbol}")

    # 6. overlay UI rendered through overlay_callback seam with real renderer
    overlay_assigned = bool(
        re.search(r"overlay_callback\s*=", flow_code)
        or re.search(r"setOverlayCallback\s*\(", flow_code)
        or re.search(r"OverlayCallback\s*=", flow_code)
    )
    ui_tokens = [t for t in STRICT_UI_RENDERER_TOKENS if t in flow_code]
    overlay_ok = overlay_assigned and len(ui_tokens) >= 1
    observed.append(f"overlay_ui overlay_assigned={overlay_assigned} ui_renderers={ui_tokens}")

    # 7. engine/session advanced per frame
    advance_calls = re.findall(
        r"\b\w*(?:engine|runtime|session|flow)\w*\s*(?:\.|->)\s*(?:tick|update|step|advance|runFrame)\s*\(",
        flow_code, flags=re.I,
    )
    advance_ok = len(advance_calls) >= 1
    observed.append(f"frame_advance_calls={len(advance_calls)}")

    # 8. runtime_entry_v2.md doc
    doc_path = root / "docs/ps4/runtime_entry_v2.md"
    doc_text = doc_path.read_text(encoding="utf-8", errors="replace") if doc_path.is_file() else ""
    doc_lower = doc_text.lower()
    doc_missing_states = [s for s in STRICT_FLOW_STATES if s.lower() not in doc_lower]
    doc_kw = {
        "ps4_entry": "ps4_entry" in doc_lower,
        "gnm": "gnm" in doc_lower,
        "build": "build" in doc_lower,
        "tests": "test" in doc_lower,
        "hardware_pending": any(k in doc_lower for k in ("pending", "unverified", "hardware")),
    }
    doc_bytes = len(doc_text.encode("utf-8"))
    doc_ok = doc_path.is_file() and doc_bytes >= 1500 and not doc_missing_states and all(doc_kw.values())
    observed.append(f"runtime_entry_v2_doc ok={doc_ok} bytes={doc_bytes} missing_states={doc_missing_states} keywords={doc_kw}")

    # 9. host flow tests in tests/ps4_app registered in its CMakeLists.txt
    tests_dir = root / "tests/ps4_app"
    test_cmake = (tests_dir / "CMakeLists.txt").read_text(encoding="utf-8", errors="replace") if (tests_dir / "CMakeLists.txt").is_file() else ""
    real_test_files: List[str] = []
    if tests_dir.is_dir():
        for tp in sorted(tests_dir.glob("*.cpp")):
            if tp.name == "test_runtime_state_telemetry.cpp":
                continue
            ttext = strip_cpp_comments(tp.read_text(encoding="utf-8", errors="replace"))
            has_engine = any(t in ttext for t in STRICT_ENGINE_TOKENS)
            enter_states = set(re.findall(r"enter\s*\(\s*RuntimeFlowState::(\w+)", ttext))
            mentions_all = set(STRICT_FLOW_STATES).issubset(set(re.findall(r"RuntimeFlowState::(\w+)", ttext)))
            if has_engine or len(enter_states) >= 3 or mentions_all:
                real_test_files.append(tp.name)
    cmake_registered = [n for n in real_test_files if n in test_cmake]
    host_tests_ok = len(real_test_files) >= 1 and len(cmake_registered) >= 1
    observed.append(f"host_flow_tests real={real_test_files} registered={cmake_registered}")

    # 10. no placeholder markers in non-comment flow code
    placeholder_hits: List[str] = []
    for name in flow_names:
        for lineno, line in enumerate(code[name].splitlines(), 1):
            if STRICT_PLACEHOLDER_RE.search(line):
                placeholder_hits.append(f"{name}:{lineno}:{line.strip()[:90]}")
    markers_ok = not placeholder_hits
    observed.append(f"placeholder_markers={len(placeholder_hits)} sample={placeholder_hits[:3]}")

    # Optional strict entry audit tool from agent-16 (merged by p92/p91).
    audit_candidates = [root / "tools/ps4/p28/agent16/entry_audit.py",
                        root / "tools/ps4/release_gate/entry_audit.py"]
    audit_tool = next((p for p in audit_candidates if p.is_file()), None)
    audit_result: Dict[str, Any] = {"present": audit_tool is not None}
    audit_ok = True
    if audit_tool is not None:
        tmp = Path(tempfile.mkdtemp(prefix="p95_agent21_audit_"))
        out_json = tmp / "audit.json"
        try:
            rc, _out, _err = run_cmd([sys.executable, str(audit_tool), "source", "--repo-root", str(root), "--out", str(out_json)], timeout=120)
            obj = load_json_safe(out_json) if out_json.is_file() else None
            if isinstance(obj, dict):
                audit_result.update({
                    "tool": str(audit_tool.relative_to(root)).replace("\\", "/"),
                    "passed": obj.get("passed"),
                    "checks_passed": obj.get("checks_passed"),
                    "checks_total": obj.get("checks_total"),
                    "failed_checks": [c.get("name") for c in obj.get("checks", []) if isinstance(c, dict) and not c.get("ok")],
                })
                audit_ok = bool(obj.get("passed")) and obj.get("checks_passed") == obj.get("checks_total") and (obj.get("checks_total") or 0) >= 10
            else:
                audit_ok = False
                audit_result["error"] = f"audit tool produced no json rc={rc}"
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        observed.append(f"entry_audit_tool present=True passed={audit_result.get('passed')} checks={audit_result.get('checks_passed')}/{audit_result.get('checks_total')}")
    else:
        observed.append("entry_audit_tool present=False (independent static strict criteria applied)")

    static_checks = {
        "entry_hook": entry_hook,
        "engine_driver": engine_ok,
        "flow_states_entered": states_ok,
        "all_subsystems": not missing_groups,
        "telemetry_bound": telemetry_ok,
        "overlay_ui": overlay_ok,
        "frame_advance": advance_ok,
        "doc_v2": doc_ok,
        "host_flow_tests": host_tests_ok,
        "no_placeholder_markers": markers_ok,
    }
    static_ok = all(static_checks.values())
    closed = static_ok and audit_ok
    if closed:
        reason = "ps4_entry/ps4_app real RuntimeEngine flow 10/10 static strict criteria"
        if audit_tool is not None:
            reason += f"; agent-16 strict entry audit passed {audit_result.get('checks_passed')}/{audit_result.get('checks_total')}"
    else:
        gaps = [k for k, v in static_checks.items() if not v]
        if not audit_ok:
            gaps.append(f"entry_audit:{audit_result.get('failed_checks') or audit_result.get('error')}")
        reason = "ps4_entry real flow incomplete: " + "; ".join(gaps)
    return {"closed": closed, "reason": reason, "observed": observed, "static_checks": static_checks,
            "entry_audit": audit_result}


def evaluate_p28_modules(root: Path, files: List[str]) -> Dict[str, Any]:
    """B08: all four recovered p28 module groups present in candidate tree."""
    observed: List[str] = []

    def has_pair(basename_h: Sequence[str], basename_c: Sequence[str], subdir_hint: str = "") -> Tuple[bool, List[str]]:
        found: List[str] = []
        for f in files:
            name = f.rsplit("/", 1)[-1].lower()
            if name in [b.lower() for b in basename_h] or name in [b.lower() for b in basename_c]:
                if not subdir_hint or subdir_hint in f:
                    found.append(f)
        # fall back to any location if subdir hint yielded nothing
        if not found:
            for f in files:
                name = f.rsplit("/", 1)[-1].lower()
                if name in [b.lower() for b in basename_h] or name in [b.lower() for b in basename_c]:
                    found.append(f)
        has_h = any(f.rsplit("/", 1)[-1].lower() in [b.lower() for b in basename_h] for f in found)
        has_c = any(f.rsplit("/", 1)[-1].lower() in [b.lower() for b in basename_c] for f in found)
        return has_h and has_c, sorted(found)

    present: Dict[str, bool] = {}
    for name, hs, cs, hint in (
        ("RuntimeStateTelemetry", ("runtime_state_telemetry.h", "runtime_state_telemetry.hpp"),
         ("runtime_state_telemetry.cpp",), "src/ps4_app/"),
        ("bcs_runtime", ("bcs_runtime.h", "bcs_runtime.hpp"), ("bcs_runtime.cpp",), "src/runtime/"),
        ("bcs_save", ("bcs_save.hpp", "bcs_save.h"), ("bcs_save.cpp",), "src/save/"),
    ):
        ok, found = has_pair(hs, cs, hint)
        present[name] = ok
        observed.append(f"{name}={ok} files={found[:4]}")
    scene_files = [f for f in files if
                   (f.startswith("src/render/scene3d/") or "gnm_scene3d" in f.lower() or "/scene3d/" in f.lower())
                   and not f.endswith((".md", ".txt"))]
    present["scene3d"] = len(scene_files) >= 2
    observed.append(f"scene3d={present['scene3d']} files={scene_files[:5]} count={len(scene_files)}")
    closed = all(present.values())
    missing = [k for k, v in present.items() if not v]
    return {
        "closed": closed,
        "reason": "all p28 recovered runtime modules present in candidate tree (RuntimeStateTelemetry, bcs_runtime, bcs_save, scene3d)"
        if closed else f"missing p28 modules: {missing}",
        "observed": observed,
    }


def evaluate_runtime_engine_artifacts(root: Path, files: List[str]) -> Dict[str, Any]:
    """B09: runtime_engine.* + docs/ps4/runtime_entry_v2.md + registered host real-flow test."""
    observed: List[str] = []
    engine_h = [f for f in files if f.rsplit("/", 1)[-1].lower() in ("runtime_engine.h", "runtime_engine.hpp")
                and (f.startswith("src/") or f.startswith("include/"))]
    engine_c = [f for f in files if f.rsplit("/", 1)[-1].lower() in ("runtime_engine.cpp", "runtime_engine.cc")
                and (f.startswith("src/") or f.startswith("include/"))]
    sizes = {f: (root / f).stat().st_size for f in engine_h + engine_c if (root / f).is_file()}
    observed.append(f"runtime_engine_header={engine_h} source={engine_c} sizes={sizes}")
    engine_ok = bool(engine_h) and bool(engine_c) and all(s >= 100 for s in sizes.values())
    doc = root / "docs/ps4/runtime_entry_v2.md"
    doc_bytes = doc.stat().st_size if doc.is_file() else 0
    doc_ok = doc.is_file() and doc_bytes >= 1500
    observed.append(f"runtime_entry_v2.md present={doc.is_file()} bytes={doc_bytes}")

    test_files = [f for f in files if f.startswith("tests/") and f.endswith((".cpp", ".cc", ".cxx")) and (
        "real_flow" in f.lower() or "runtime_engine" in f.lower() or ("runtime" in f.lower() and "flow" in f.lower()))]
    cmake_by_dir: Dict[str, str] = {}
    for f in files:
        if f.endswith("CMakeLists.txt"):
            try:
                cmake_by_dir[f] = (root / f).read_text(encoding="utf-8", errors="replace")
            except Exception:
                pass
    all_cmake = "\n".join(cmake_by_dir.values())
    # Also include root CMakeLists.txt if untracked listing missed it.
    root_cmake = root / "CMakeLists.txt"
    if root_cmake.is_file() and "CMakeLists.txt" not in cmake_by_dir:
        all_cmake += "\n" + root_cmake.read_text(encoding="utf-8", errors="replace")
    registered = [f for f in test_files if Path(f).name in all_cmake or Path(f).stem in all_cmake]
    observed.append(f"host_flow_test_files={test_files} registered={registered}")
    closed = engine_ok and doc_ok and bool(registered)
    if closed:
        reason = f"runtime_engine.* ({engine_h[0]}, {engine_c[0]}) + runtime_entry_v2.md ({doc_bytes} B) + registered host real-flow test ({registered[0]}) present"
    else:
        missing = []
        if not engine_ok:
            missing.append("runtime_engine.h/.cpp")
        if not doc_ok:
            missing.append("docs/ps4/runtime_entry_v2.md")
        if not registered:
            missing.append("registered host real-flow test")
        reason = "missing: " + ", ".join(missing)
    return {"closed": closed, "reason": reason, "observed": observed}


def evaluate_p30_merged(root: Path, files: List[str], components: Dict[str, Any]) -> Dict[str, Any]:
    required = [
        "reports/tasks/p30.md",
        "scripts/ps4/release_split.py",
        "scripts/ps4/bundle_reference.py",
        "analysis/bundle_v2/reference.json",
        "docs/ps4/packaging.md",
    ]
    missing = [f for f in required if f not in files]
    observed = [f"p30_deliverables_present={len(required) - len(missing)}/{len(required)} missing={missing}",
                f"component p30_release={comp_status(components, 'p30_release')}"]
    status = comp_status(components, "p30_release")
    closed = (not missing) and status == "PASS"
    if closed:
        reason = "p30 deliverables merged in candidate tree and p30_release component PASS"
    elif missing:
        reason = f"p30 deliverables missing: {missing}"
    else:
        reason = f"p30 deliverables merged in candidate tree but p30_release component={status}"
    return {"closed": closed, "reason": reason, "observed": observed}


def evaluate_docs_reconciled(root: Path, verdict: Dict[str, Any], components: Dict[str, Any]) -> Dict[str, Any]:
    observed: List[str] = []
    rep = check_report_file(root / "reports/tasks/p94.md")
    observed.append(f"reports/tasks/p94.md valid={rep['valid']} bytes={rep['bytes']}")
    required_docs = ["docs/RELEASE_GAPS.md", "docs/project_status.md", "docs/ps4/release_signoff.md"]
    missing_docs = [d for d in required_docs if not (root / d).is_file() or (root / d).stat().st_size < 200]
    observed.append(f"missing_or_tiny_docs={missing_docs}")
    hits = stale_doc_hits(root)
    observed.append(f"stale_doc_hits={len(hits)} sample={hits[:4]}")
    signoff = parse_signoff_rows(root / "docs/ps4/release_signoff.md")
    cg = verdict.get("console_gates") if isinstance(verdict.get("console_gates"), dict) else {}
    doc_vs_gate_ok = len(signoff.get("rows", [])) == 12
    if cg.get("gates_pass") == 0 and signoff.get("pass_rows", 0) > 0:
        doc_vs_gate_ok = False
    if cg.get("gates_pass") == 12 and signoff.get("pass_rows", 0) != 12:
        doc_vs_gate_ok = False
    if cg.get("gates_fail", 0) == 0 and signoff.get("fail_rows", 0) > 0:
        doc_vs_gate_ok = False
    observed.append(
        f"signoff_rows={len(signoff.get('rows', []))} pass={signoff.get('pass_rows')} pending={signoff.get('pending_rows')} "
        f"fail={signoff.get('fail_rows')} consistent_with_gate={doc_vs_gate_ok}"
    )
    closed = rep["valid"] and not missing_docs and not hits and doc_vs_gate_ok
    if closed:
        reason = "p94 report delivered, canonical docs refreshed, 0 stale claims and signoff table consistent with gate"
    else:
        gaps = []
        if not rep["valid"]:
            gaps.append("p94 report missing/invalid")
        if missing_docs:
            gaps.append(f"docs missing/tiny {missing_docs}")
        if hits:
            gaps.append(f"{len(hits)} stale doc claim(s)")
        if not doc_vs_gate_ok:
            gaps.append("signoff table inconsistent with gate console rows")
        reason = "docs/claims blocker: " + "; ".join(gaps)
    return {"closed": closed, "reason": reason, "observed": observed, "stale_hits": hits}


def evaluate_p94_dispositions(root: Path) -> Dict[str, Any]:
    observed: List[str] = []
    candidates: List[Tuple[str, Dict[str, Any]]] = []
    for sub in ("analysis/release_gate", "analysis/ps4", "analysis"):
        d = root / sub
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*.json")):
            lname = p.name.lower()
            if not any(t in lname for t in ("p94", "reconcil", "gap", "closure", "disposition", "blocker")):
                continue
            obj = load_json_safe(p)
            if isinstance(obj, dict):
                candidates.append((str(p.relative_to(root)).replace("\\", "/"), obj))
    observed.append(f"candidate_disposition_json_files={[c[0] for c in candidates][:8]}")
    best: Dict[str, Any] = {}
    still_open_values: List[Tuple[str, str, int]] = []
    total_values: List[Tuple[str, int]] = []
    for rel, obj in candidates:
        for key, val in flatten(obj):
            lk = key.lower()
            leaf = lk.split(".")[-1]
            if leaf in ("still_open", "open_items", "still_open_count", "open_count") and isinstance(val, int) and not isinstance(val, bool):
                still_open_values.append((rel, key, val))
            if leaf in ("total", "total_items", "items_total", "items_count", "total_dispositions") and isinstance(val, int) and not isinstance(val, bool):
                total_values.append((rel + ":" + key, val))
    if still_open_values:
        observed.append("still_open=" + "; ".join(f"{r}:{k}={v}" for r, k, v in still_open_values[:8]))
    if total_values:
        observed.append("totals=" + "; ".join(f"{k}={v}" for k, v in total_values[:8]))
    zero_open = [x for x in still_open_values if x[2] == 0]
    any_open = [x for x in still_open_values if x[2] > 0]
    closed = bool(zero_open) and not any_open
    if closed:
        best = {"still_open": zero_open[0], "total": total_values[0] if total_values else None}
        reason = f"p94 disposition evidence reports still_open=0 ({zero_open[0][0]})"
    elif any_open:
        reason = "p94 disposition evidence still reports open items: " + "; ".join(f"{r}:{k}={v}" for r, k, v in any_open[:4])
    else:
        reason = "no p94 disposition JSON with still_open count found in candidate analysis"
    return {"closed": closed, "reason": reason, "observed": observed, "evidence": best}


def evaluate_blockers(
    root: Path,
    ev_dir: Path,
    verdict: Dict[str, Any],
    components: Dict[str, Any],
    files: List[str],
    baseline: Dict[str, Any],
    docs: List[Tuple[str, Any, str]],
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    results: Dict[str, Dict[str, Any]] = {}
    results["B01"] = evaluate_release_artifacts(root, ev_dir, docs, components)
    console_res = evaluate_console(verdict, components)
    parity_res = evaluate_parity(root, ev_dir, docs, components)
    results["B02"] = console_res
    results["B03"] = parity_res
    results["B04"] = evaluate_p14_merged(root, ev_dir, docs, files, components)
    results["B05"] = evaluate_no_placeholder(root, components)
    results["B06"] = evaluate_p28_report(root)
    results["B07"] = evaluate_entry_wiring(root, files)
    results["B08"] = evaluate_p28_modules(root, files)
    results["B09"] = evaluate_runtime_engine_artifacts(root, files)
    results["B10"] = results["B01"]
    results["B11"] = evaluate_p30_merged(root, files, components)
    results["B12"] = console_res
    results["B13"] = evaluate_docs_reconciled(root, verdict, components)
    results["B14"] = evaluate_p94_dispositions(root)
    results["B15"] = {
        "closed": bool(results["B03"]["closed"] and results["B05"]["closed"]),
        "reason": "wave-5 parity and no-placeholder criteria both closed"
        if (results["B03"]["closed"] and results["B05"]["closed"])
        else "requires parity_original (B03) AND no_placeholder (B05) both closed",
        "observed": [f"parity_closed={results['B03']['closed']}", f"no_placeholder_closed={results['B05']['closed']}"],
    }

    closure: List[Dict[str, Any]] = []
    for b in baseline.get("blockers", []):
        bid = b["id"]
        r = results.get(bid, {"closed": False, "reason": "no evaluator", "observed": []})
        closure.append({
            "id": bid,
            "component": b.get("component"),
            "slice": b.get("slice"),
            "p85_blocker": b.get("p85_blocker"),
            "closure_requirement": b.get("closure_requirement"),
            "status": "CLOSED" if r.get("closed") else "REMAINING",
            "closed": bool(r.get("closed")),
            "reason": r.get("reason", ""),
            "observed": r.get("observed", []),
        })
    return closure, results


# ---------------------------------------------------------------------------
# Main audit
# ---------------------------------------------------------------------------
def load_baseline(path: Path) -> Dict[str, Any]:
    obj = load_json(path)
    if not isinstance(obj, dict) or obj.get("schema") != SCHEMA_BASELINE:
        raise ValueError(f"baseline schema mismatch: {obj.get('schema') if isinstance(obj, dict) else type(obj)}")
    if len(obj.get("blockers", [])) != 15:
        raise ValueError(f"baseline must contain 15 blockers, got {len(obj.get('blockers', []))}")
    if obj.get("source_sha256") != P85_VERDICT_SHA256:
        raise ValueError("baseline source_sha256 is not pinned p85 verdict sha 8f615b4d...")
    return obj


def candidate_freshness(root: Path, tree: Dict[str, Any], verdict: Dict[str, Any], ev_dir: Path,
                        verdict_path: Path, components: Dict[str, Any]) -> Dict[str, Any]:
    """Advisory (non-gating) freshness metadata: does evidence belong to this exact candidate?

    A truthful final gate must regenerate the verdict/evidence on the final tree.  Reusing
    the pinned p85 verdict/components byte-identically on a different candidate is stale
    evidence even when the old verdict is internally truthful (BLOCKED).  These fields are
    informational so an interim candidate audit can report the staleness without turning a
    truthful BLOCKED baseline into a false verification failure.
    """
    v_tree = verdict.get("tree") if isinstance(verdict, dict) and isinstance(verdict.get("tree"), dict) else {}
    v_head = v_tree.get("head")
    cur_head = tree.get("head")
    verdict_sha = sha256_file(verdict_path) if verdict_path.is_file() else None
    comp_sha = sha256_file(ev_dir / "components.json") if (ev_dir / "components.json").is_file() else None
    man_path = ev_dir / "evidence_manifest.json"
    man_sha = sha256_file(man_path) if man_path.is_file() else None
    hb_path = ev_dir / "host_build_ctest.json"
    hb = load_json_safe(hb_path) if hb_path.is_file() else None
    ctest_total = None
    build_steps = None
    hb_generated = None
    hb_note = None
    if isinstance(hb, dict):
        cf = hb.get("ctest_final") if isinstance(hb.get("ctest_final"), dict) else {}
        cb = hb.get("clean_build") if isinstance(hb.get("clean_build"), dict) else {}
        ctest_total = cf.get("tests_total")
        build_steps = cb.get("build_steps")
        hb_generated = hb.get("generated_utc")
        hb_note = hb.get("host_build_note")
    comp_details_ctest = None
    for c in components.get("components", []) if isinstance(components.get("components"), list) else []:
        if isinstance(c, dict) and c.get("id") == "host_build_tests":
            det = c.get("details") if isinstance(c.get("details"), dict) else {}
            comp_details_ctest = det.get("ctest_total")
    verdict_is_p85 = bool(verdict_sha and verdict_sha == P85_VERDICT_SHA256)
    components_is_p85 = bool(comp_sha and comp_sha == P85_COMPONENTS_SHA256)
    return {
        "current_head": cur_head,
        "verdict_tree_head": v_head,
        "verdict_tree_label": v_tree.get("label"),
        "head_matches_verdict_tree": bool(v_head and cur_head and v_head == cur_head),
        "verdict_sha256": verdict_sha,
        "components_sha256": comp_sha,
        "manifest_sha256": man_sha,
        "verdict_is_pinned_p85_baseline": verdict_is_p85,
        "components_is_pinned_p85_baseline": components_is_p85,
        "evidence_reused_from_pinned_p85_bundle": bool(verdict_is_p85 and components_is_p85),
        "evidence_host_build_generated_utc": hb_generated,
        "evidence_manual_ctest_total_fields": [v for v in (ctest_total, comp_details_ctest) if v is not None],
        "evidence_build_steps": build_steps,
        "evidence_host_build_note": (str(hb_note)[:240] if hb_note else None),
    }


def audit(root: Path, baseline_path: Path, verdict_path: Optional[Path] = None, ev_dir: Optional[Path] = None,
          require_clean: bool = True) -> Dict[str, Any]:
    root = root.resolve()
    baseline = load_baseline(baseline_path)
    ev_dir = (ev_dir or (root / "analysis/release_gate/final")).resolve()
    verdict_path = (verdict_path or (root / "analysis/release_gate/final_verdict.json")).resolve()
    checks: List[Dict[str, Any]] = []
    files = tree_files(root)
    tree = git_info(root)

    verdict = load_json_safe(verdict_path) if verdict_path.is_file() else None
    if not isinstance(verdict, dict):
        add_check(checks, "verdict_present_and_parseable", False, f"missing/unparseable {verdict_path}")
        verdict = {}
    else:
        add_check(checks, "verdict_present_and_parseable", True, f"path={verdict_path}")
    comp_path = ev_dir / "components.json"
    components = load_json_safe(comp_path) if comp_path.is_file() else None
    if not isinstance(components, dict):
        add_check(checks, "components_present_and_parseable", False, f"missing/unparseable {comp_path}")
        components = {}
    else:
        add_check(checks, "components_present_and_parseable", True, f"path={comp_path}")
        add_check(checks, "components_schema", components.get("schema") == SCHEMA_COMPONENTS, f"schema={components.get('schema')}")

    ev_info = verify_evidence_bundle(ev_dir, components, checks) if components else {"ok": False, "verified_files": 0, "manifest_entry_count": 0}
    signoff = parse_signoff_rows(root / "docs/ps4/release_signoff.md")
    checks.extend(validate_verdict_truth(verdict, components, signoff, tree.get("dirty"), require_clean=require_clean))

    # Signoff doc hash cross-check against verdict.inputs.signoff_sha256 if present.
    signoff_path = root / "docs/ps4/release_signoff.md"
    inputs = verdict.get("inputs") if isinstance(verdict.get("inputs"), dict) else {}
    pinned_signoff = inputs.get("signoff_sha256")
    if pinned_signoff and signoff_path.is_file():
        actual = sha256_file(signoff_path)
        add_check(checks, "signoff_sha_matches_verdict_input", actual == pinned_signoff,
                  f"pinned={pinned_signoff} actual={actual}")

    freshness = candidate_freshness(root, tree, verdict, ev_dir, verdict_path, components)
    docs = collect_evidence_docs(root, ev_dir)
    closure, results = evaluate_blockers(root, ev_dir, verdict, components, files, baseline, docs)

    v = verdict.get("verdict") if isinstance(verdict.get("verdict"), dict) else {}
    status = v.get("status")
    exit_code = v.get("exit_code")
    chec_done = [c for c in checks if c.get("pass")]
    chec_fail = [c for c in checks if not c.get("pass")]
    closed_ids = [b["id"] for b in closure if b["closed"]]
    remaining_ids = [b["id"] for b in closure if not b["closed"]]
    truthful = len(chec_fail) == 0
    signoff_valid = bool(
        truthful
        and status == "RELEASE_READY"
        and exit_code == 0
        and v.get("release_ready") is True
        and len(remaining_ids) == 0
        and ev_info.get("ok")
    )
    if signoff_valid:
        overall = "RELEASE_READY_VERIFIED"
    elif truthful and status in ("BLOCKED", "PENDING_CONSOLE"):
        overall = "TRUTHFUL_" + str(status)
    else:
        overall = "VERIFICATION_FAILED"

    report = {
        "schema": SCHEMA,
        "generated_utc": now_utc(),
        "tool": "tools/ps4/release_gate/p95_verify_agent21.py",
        "helper": "agent-21",
        "task": "p95",
        "root": str(root),
        "tree": tree,
        "baseline": {
            "path": str(baseline_path),
            "sha256": sha256_file(baseline_path),
            "p85_verdict_sha256": baseline.get("source_sha256"),
            "blockers": len(baseline.get("blockers", [])),
        },
        "verdict_file": {
            "path": str(verdict_path),
            "present": verdict_path.is_file(),
            "sha256": sha256_file(verdict_path) if verdict_path.is_file() else None,
            "schema": verdict.get("schema"),
            "status": status,
            "exit_code": exit_code,
            "release_ready": v.get("release_ready"),
            "host_checks_passed": v.get("host_checks_passed"),
            "blocker_count": len(v.get("blockers") or []),
            "component_statuses": {c.get("id"): c.get("status") for c in (verdict.get("components") or []) if isinstance(c, dict)},
            "console_gates": {k: (verdict.get("console_gates") or {}).get(k) for k in
                              ("status", "gates_pass", "gates_pending", "gates_fail", "run_dir_verified", "record_complete", "truth_errors")},
        },
        "evidence_bundle": {
            "dir": str(ev_dir),
            "manifest_entry_count": ev_info.get("manifest_entry_count", 0),
            "verified_files": ev_info.get("verified_files", 0),
            "manifest_ok": bool(ev_info.get("ok")),
            "components_sha256": sha256_file(comp_path) if comp_path.is_file() else None,
            "manifest_sha256": sha256_file(ev_dir / "evidence_manifest.json") if (ev_dir / "evidence_manifest.json").is_file() else None,
            "signoff_sha256": sha256_file(signoff_path) if signoff_path.is_file() else None,
            "errors": (ev_info.get("errors") or [])[:20],
        },
        "candidate_freshness": freshness,
        "checks": checks,
        "checks_summary": {"passed": len(chec_done), "failed": len(chec_fail),
                           "failed_ids": [c["id"] for c in chec_fail]},
        "blocker_closure": closure,
        "blocker_summary": {
            "total": len(closure),
            "closed": len(closed_ids),
            "remaining": len(remaining_ids),
            "closed_ids": closed_ids,
            "remaining_ids": remaining_ids,
        },
        "summary": {
            "overall": overall,
            "verification_ok": truthful,
            "signoff_valid_release_ready": signoff_valid,
            "verdict_status": status,
            "verdict_exit_code": exit_code,
            "gate_exit_zero": exit_code == 0,
            "release_ready": bool(v.get("release_ready")),
            "blockers_closed": len(closed_ids),
            "blockers_remaining": len(remaining_ids),
            "remaining_ids": remaining_ids,
            "checks_passed": len(chec_done),
            "checks_failed": len(chec_fail),
        },
    }
    return report


def render_md(report: Dict[str, Any]) -> str:
    s = report["summary"]
    lines = [
        "# p95 independent p85 15-blocker closure & truth audit (agent-21)",
        "",
        f"- Generated: `{report['generated_utc']}`",
        f"- Root: `{report['root']}` (head `{report['tree'].get('head')}`, branch `{report['tree'].get('branch')}`, dirty `{report['tree'].get('dirty')}`)",
        f"- Verdict: **{s['verdict_status']}** (exit {s['verdict_exit_code']}, release_ready={s['release_ready']})",
        f"- Verification: **{'PASS' if s['verification_ok'] else 'FAIL'}** ({s['checks_passed']} checks passed, {s['checks_failed']} failed)",
        f"- Blocker closure: **{s['blockers_closed']}/15 CLOSED, {s['blockers_remaining']} REMAINING**",
        f"- Valid truthful release signoff: **{s['signoff_valid_release_ready']}** (overall `{s['overall']}`)",
        "",
        "## 15-blocker closure matrix",
        "",
        "| ID | Component | Slice | p85 blocker | Status | Reason |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for b in report["blocker_closure"]:
        text = (b.get("p85_blocker") or "").replace("|", "/")
        reason = (b.get("reason") or "").replace("|", "/")
        lines.append(f"| {b['id']} | {b['component']} | {b['slice']} | {text[:150]} | **{b['status']}** | {reason[:160]} |")
    fr = report.get("candidate_freshness") or {}
    if fr:
        lines += ["", "## Candidate / evidence freshness (advisory)", ""]
        lines.append(f"- current head: `{fr.get('current_head')}`; verdict tree head: `{fr.get('verdict_tree_head')}` "
                     f"(matches={fr.get('head_matches_verdict_tree')})")
        lines.append(f"- evidence reused from pinned p85 bundle: **{fr.get('evidence_reused_from_pinned_p85_bundle')}** "
                     f"(verdict_is_p85={fr.get('verdict_is_pinned_p85_baseline')}, "
                     f"components_is_p85={fr.get('components_is_pinned_p85_baseline')})")
        lines.append(f"- evidence host_build ctest fields: {fr.get('evidence_manual_ctest_total_fields')}; "
                     f"build steps={fr.get('evidence_build_steps')}; generated={fr.get('evidence_host_build_generated_utc')}")
        if fr.get("evidence_host_build_note"):
            lines.append(f"- host_build note: {fr.get('evidence_host_build_note')}")
    lines += ["", "## Check results", ""]
    for c in report["checks"]:
        lines.append(f"- {'PASS' if c['pass'] else 'FAIL'} `{c['id']}`: {c['detail']}")
    lines += ["", "## Evidence hashes", "", "```json", json.dumps(report["evidence_bundle"], indent=2), "```", ""]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Self-test (negative + positive controls, no candidate tree required)
# ---------------------------------------------------------------------------
def selftest() -> Tuple[int, int, List[str]]:
    passed = 0
    total = 0
    msgs: List[str] = []

    def t(name: str, cond: bool, detail: str = "") -> None:
        nonlocal passed, total
        total += 1
        if cond:
            passed += 1
            msgs.append(f"PASS {name}")
        else:
            msgs.append(f"FAIL {name} {detail}")

    # 1. Verdict truth: forged RELEASE_READY with exit 2 must fail exit mapping.
    comps_ok = {"schema": SCHEMA_COMPONENTS, "components": [
        {"id": cid, "status": "PASS", "blockers": [], "evidence": []} for cid in ALL_COMPONENTS
    ] + [], "evidence_files": []}
    comps_blocked = {"schema": SCHEMA_COMPONENTS, "components": [
        {"id": cid, "status": ("PASS" if cid != "no_placeholder" else "FAIL"),
         "blockers": ([] if cid != "no_placeholder" else ["placeholder findings"]), "evidence": []}
        for cid in ALL_COMPONENTS
    ], "evidence_files": []}
    signoff_pending = {"exists": True, "rows": [{"number": i, "gate": f"g{i}", "status": "PENDING"} for i in range(1, 13)],
                       "pass_rows": 0, "pending_rows": 12, "fail_rows": 0}
    forged = {
        "schema": SCHEMA_VERDICT,
        "components": comps_blocked["components"],
        "console_gates": {"gates_pass": 0, "gates_pending": 12, "gates_fail": 0, "rows":
                          [{"key": k, "status": "PENDING"} for k in GATE_KEYS],
                          "run_dir_verified": False, "record_complete": False, "truth_errors": []},
        "verdict": {"status": "BLOCKED", "exit_code": 0, "release_ready": True, "host_checks_passed": False, "blockers": ["placeholder findings"]},
    }
    checks = validate_verdict_truth(forged, comps_blocked, signoff_pending, False)
    failed_ids = {c["id"] for c in checks if not c["pass"]}
    t("selftest_forged_blocked_exit0_rejected", "verdict_exit_matches_status" in failed_ids, str(failed_ids))
    t("selftest_forged_release_ready_flag_rejected", "verdict_release_ready_iff_release_ready_status" in failed_ids, str(failed_ids))

    # 2. Forged RELEASE_READY with missing run dir must fail.
    realready = {
        "schema": SCHEMA_VERDICT,
        "components": comps_blocked["components"],
        "console_gates": {"gates_pass": 12, "gates_pending": 0, "gates_fail": 0, "rows":
                          [{"key": k, "status": "PASS"} for k in GATE_KEYS],
                          "run_dir_verified": False, "record_complete": False, "truth_errors": []},
        "verdict": {"status": "RELEASE_READY", "exit_code": 0, "release_ready": True, "host_checks_passed": True, "blockers": []},
    }
    checks2 = validate_verdict_truth(realready, comps_blocked, signoff_pending, False)
    failed2 = {c["id"] for c in checks2 if not c["pass"]}
    t("selftest_forged_release_ready_run_dir_rejected",
      "release_ready_all_components_pass" in failed2 and "release_ready_run_dir_verified" in failed2
      and "console_pass_requires_verified_run_dir" in failed2, str(failed2))

    # 3. Truthful BLOCKED verdict passes truthfulness checks.
    truthful_blocked = {
        "schema": SCHEMA_VERDICT,
        "components": comps_blocked["components"],
        "console_gates": {"gates_pass": 0, "gates_pending": 12, "gates_fail": 0, "rows":
                          [{"key": k, "status": "PENDING"} for k in GATE_KEYS],
                          "run_dir_verified": False, "record_complete": False, "truth_errors": []},
        "verdict": {"status": "BLOCKED", "exit_code": 2, "release_ready": False, "host_checks_passed": False,
                    "blockers": ["placeholder findings"]},
    }
    checks3 = validate_verdict_truth(truthful_blocked, comps_blocked, signoff_pending, False)
    failed3 = [c["id"] for c in checks3 if not c["pass"]]
    t("selftest_truthful_blocked_passes", not failed3, str(failed3))

    # 4. Evidence bundle tamper detection.
    tmp = Path(tempfile.mkdtemp(prefix="p95_agent21_selftest_"))
    try:
        ev = tmp / "ev"
        ev.mkdir()
        (ev / "a.json").write_text('{"ok": true}\n', encoding="utf-8")
        comp_obj = {"schema": SCHEMA_COMPONENTS, "components": [
            {"id": cid, "status": "PASS", "blockers": [], "evidence": ["a.json"]} for cid in ALL_COMPONENTS
        ], "evidence_files": [{"path": "a.json", "bytes": (ev / "a.json").stat().st_size, "sha256": sha256_file(ev / "a.json")}]}
        (ev / "components.json").write_text(json.dumps(comp_obj), encoding="utf-8")
        man_obj = {"schema": SCHEMA_MANIFEST, "file_count": 2, "files": [
            {"path": "a.json", "bytes": (ev / "a.json").stat().st_size, "sha256": sha256_file(ev / "a.json")},
            {"path": "components.json", "bytes": (ev / "components.json").stat().st_size, "sha256": sha256_file(ev / "components.json")},
        ]}
        (ev / "evidence_manifest.json").write_text(json.dumps(man_obj), encoding="utf-8")
        c4: List[Dict[str, Any]] = []
        inf = verify_evidence_bundle(ev, comp_obj, c4)
        t("selftest_manifest_valid_passes", inf["ok"] and all(c["pass"] for c in c4), str([c for c in c4 if not c["pass"]]))
        # tamper bytes
        (ev / "a.json").write_text('{"ok": false}\n', encoding="utf-8")
        c5: List[Dict[str, Any]] = []
        inf2 = verify_evidence_bundle(ev, comp_obj, c5)
        t("selftest_manifest_tamper_rejected", not inf2["ok"] and any(not c["pass"] for c in c5), "tamper accepted")
        # restore, add unlisted file
        (ev / "a.json").write_text('{"ok": true}\n', encoding="utf-8")
        (ev / "extra.json").write_text("{}\n", encoding="utf-8")
        c6: List[Dict[str, Any]] = []
        inf3 = verify_evidence_bundle(ev, comp_obj, c6)
        t("selftest_unlisted_file_rejected", not inf3["ok"] and any(c["id"] == "evidence_manifest_no_unlisted_files" and not c["pass"] for c in c6), "unlisted accepted")
        (ev / "extra.json").unlink(missing_ok=True)
        # traversal entry
        bad_comp = json.loads(json.dumps(comp_obj))
        bad_comp["components"][0]["evidence"] = ["../a.json"]
        c7: List[Dict[str, Any]] = []
        inf4 = verify_evidence_bundle(ev, bad_comp, c7)
        t("selftest_traversal_rejected", not inf4["ok"] and any(c["id"] == "component_evidence_anchored" and not c["pass"] for c in c7), "traversal accepted")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # 5. Closure evaluator negative controls.
    c_tmp = Path(tempfile.mkdtemp(prefix="p95_agent21_closure_"))
    try:
        # synthetic evidence containing only p21 ELF -> B01/B10 must stay REMAINING
        docs_old = [("release.json", {"status": "PASS", "exit_code": 0, "release_tag": "ps4-fake-pkg-v2.0",
                                       "packaged_elf_sha256": P85_PKG_ELF_SHA256}, json.dumps(
            {"status": "PASS", "exit_code": 0, "release_tag": "ps4-fake-pkg-v2.0",
             "packaged_elf_sha256": P85_PKG_ELF_SHA256}))]
        r_old = evaluate_release_artifacts(c_tmp, c_tmp, docs_old, {"components": [{"id": "release_artifacts", "status": "BLOCKED"}]})
        t("selftest_b01_p21_elf_remaining", not r_old["closed"], r_old["reason"])
        # new v2.1 evidence with non-p21 ELF + PASS -> CLOSED
        new_elf = "a" * 64
        obj_new = {"status": "PASS", "exit_code": 0, "release_tag": "ps4-fake-pkg-v2.1", "packaged_elf_sha256": new_elf,
                   "packaged_elf_bytes": 4212768}
        docs_new = [("live_release_v2_1.json", obj_new, json.dumps(obj_new))]
        r_new = evaluate_release_artifacts(c_tmp, c_tmp, docs_new, {"components": [
            {"id": "release_artifacts", "status": "PASS"}, {"id": "p30_release", "status": "PASS"}]})
        t("selftest_b01_v21_new_elf_closed", r_new["closed"], r_new["reason"])
        # evidence-only new-ELF proof with BLOCKED components must NOT close B01
        r_unbacked = evaluate_release_artifacts(c_tmp, c_tmp, docs_new, {"components": [
            {"id": "release_artifacts", "status": "BLOCKED"}, {"id": "p30_release", "status": "BLOCKED"}]})
        t("selftest_b01_evidence_only_without_pass_components_rejected", not r_unbacked["closed"], r_unbacked["reason"])
        # parity: zero originals must remain, positive count closes only with component PASS
        o_zero = {"original_count": 0, "synthetic_count": 6}
        r_p0 = evaluate_parity(c_tmp, c_tmp, [("analysis/release_gate/parity.json", o_zero, json.dumps(o_zero))],
                               {"components": [{"id": "parity_original", "status": "PASS"}]})
        t("selftest_b03_zero_originals_remaining", not r_p0["closed"], r_p0["reason"])
        o_pos = {"original_count": 3, "synthetic_count": 6}
        # needs p14 tool files in tree for closure; create them
        for f in ("tools/parity/run_parity.py", "tools/parity/diff.py", "tools/parity/goldens.py", "tools/parity/runner.py"):
            p = c_tmp / f
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("# stub selftest\n", encoding="utf-8")
        r_p1 = evaluate_parity(c_tmp, c_tmp, [("analysis/release_gate/parity.json", o_pos, json.dumps(o_pos))],
                               {"components": [{"id": "parity_original", "status": "PASS"}]})
        t("selftest_b03_positive_originals_closed", r_p1["closed"], r_p1["reason"])
        r_p2 = evaluate_parity(c_tmp, c_tmp, [("analysis/release_gate/parity.json", o_pos, json.dumps(o_pos))],
                               {"components": [{"id": "parity_original", "status": "BLOCKED"}]})
        t("selftest_b03_blocked_component_remaining", not r_p2["closed"], r_p2["reason"])
        # docs stale hit
        (c_tmp / "docs").mkdir()
        (c_tmp / "docs/RELEASE_GAPS.md").write_text("No v2 release exists yet. " * 20, encoding="utf-8")
        hits = stale_doc_hits(c_tmp)
        t("selftest_stale_doc_detected", len(hits) >= 1, str(hits))
    finally:
        shutil.rmtree(c_tmp, ignore_errors=True)

    return passed, total, msgs


SCHEMA_NEG = "dgps4.p95.negative-controls.v1"


def _snapshot_control_state(cand: Path, ev_dir: Path) -> Dict[str, Any]:
    rels = [
        "analysis/release_gate/final_verdict.json",
        "analysis/release_gate/final/components.json",
        "analysis/release_gate/final/evidence_manifest.json",
        "analysis/release_gate/final/host_build_ctest.json",
        "docs/ps4/release_signoff.md",
    ]
    files: Dict[str, bytes] = {}
    for rel in rels:
        p = cand / rel
        if p.is_file():
            files[rel] = p.read_bytes()
    ev_files = sorted(str(p.relative_to(ev_dir)).replace("\\", "/") for p in ev_dir.rglob("*") if p.is_file())
    return {"files": files, "ev_files": set(ev_files)}


def _restore_control_state(cand: Path, ev_dir: Path, snap: Dict[str, Any]) -> None:
    for rel, data in snap["files"].items():
        p = cand / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    current = {str(p.relative_to(ev_dir)).replace("\\", "/") for p in ev_dir.rglob("*") if p.is_file()}
    for extra in sorted(current - snap["ev_files"]):
        (ev_dir / extra).unlink(missing_ok=True)


def _reanchor_manifest_add(ev_dir: Path, rel: str) -> None:
    man_path = ev_dir / "evidence_manifest.json"
    man = json.loads(man_path.read_text(encoding="utf-8"))
    p = ev_dir / rel
    entry = {"path": rel, "bytes": p.stat().st_size, "sha256": sha256_file(p)}
    files = [e for e in man.get("files", []) if e.get("path") != rel]
    files.append(entry)
    man["files"] = files
    man["file_count"] = len(files)
    man_path.write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")


def negative_controls(root: Path, baseline_path: Path) -> Dict[str, Any]:
    """Adversarial controls against a real candidate copy (temp, never mutates root).

    Each control mutates the copied evidence/verdict/signoff bytes and asserts the
    audit rejects the forgery (or keeps an unbacked blocker REMAINING), then restores
    the pristine copy for the next control.
    """
    root = root.resolve()
    tmpdir = Path(tempfile.mkdtemp(prefix="p95_agent21_neg_"))
    try:
        cand = tmpdir / "root"
        shutil.copytree(root, cand, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache"))
        ev_dir = cand / "analysis/release_gate/final"
        verdict_path = cand / "analysis/release_gate/final_verdict.json"
        signoff_path = cand / "docs/ps4/release_signoff.md"
        base = audit(cand, baseline_path, require_clean=False)
        base_summary = {
            "verification_ok": base["summary"]["verification_ok"],
            "overall": base["summary"]["overall"],
            "verdict_status": base["summary"]["verdict_status"],
            "verdict_exit_code": base["summary"]["verdict_exit_code"],
            "blockers_closed": base["summary"]["blockers_closed"],
            "blockers_remaining": base["summary"]["blockers_remaining"],
            "checks_passed": base["summary"]["checks_passed"],
            "checks_failed": base["summary"]["checks_failed"],
            "evidence_reused_from_pinned_p85_bundle": base["candidate_freshness"]["evidence_reused_from_pinned_p85_bundle"],
            "base_verdict_sha256": base["verdict_file"]["sha256"],
            "base_components_sha256": base["evidence_bundle"]["components_sha256"],
            "base_manifest_sha256": base["evidence_bundle"]["manifest_sha256"],
        }
        controls: List[Dict[str, Any]] = []

        def run_reject_control(cid: str, description: str, mutate, expected_failed_ids: List[str],
                               required_failed_ids: List[str]) -> None:
            snap = _snapshot_control_state(cand, ev_dir)
            try:
                mutate()
                rep = audit(cand, baseline_path, require_clean=False)
            finally:
                _restore_control_state(cand, ev_dir, snap)
            obs_failed = rep["checks_summary"]["failed_ids"]
            ok = (not rep["summary"]["verification_ok"]) and all(
                cid2 in obs_failed for cid2 in required_failed_ids)
            controls.append({
                "id": cid,
                "description": description,
                "expectation": "verification must FAIL",
                "expected_failed_ids": expected_failed_ids,
                "required_failed_ids": required_failed_ids,
                "observed_failed_ids": obs_failed,
                "observed_verification_ok": rep["summary"]["verification_ok"],
                "observed_overall": rep["summary"]["overall"],
                "observed_signoff_valid": rep["summary"]["signoff_valid_release_ready"],
                "control_ok": bool(ok),
            })

        def mut_forged_release_ready() -> None:
            v = json.loads(verdict_path.read_text(encoding="utf-8"))
            vv = v.setdefault("verdict", {})
            vv.update({"status": "RELEASE_READY", "exit_code": 0, "release_ready": True,
                       "host_checks_passed": True, "blockers": []})
            verdict_path.write_text(json.dumps(v, indent=2) + "\n", encoding="utf-8")

        run_reject_control(
            "forged_release_ready_status",
            "Flip final_verdict.json to RELEASE_READY/exit0/release_ready/host_checks_passed without fixing components/console/evidence",
            mut_forged_release_ready,
            ["verdict_exit_matches_status", "verdict_components_match_components_json",
             "release_ready_all_components_pass", "release_ready_console_12_pass",
             "release_ready_run_dir_verified", "verdict_blockers_equal_component_blockers"],
            ["release_ready_all_components_pass", "release_ready_console_12_pass",
             "release_ready_run_dir_verified", "verdict_blockers_equal_component_blockers"],
        )

        def mut_forged_blocked_exit0() -> None:
            v = json.loads(verdict_path.read_text(encoding="utf-8"))
            v.setdefault("verdict", {})["exit_code"] = 0
            verdict_path.write_text(json.dumps(v, indent=2) + "\n", encoding="utf-8")

        run_reject_control(
            "forged_blocked_exit0",
            "Keep status BLOCKED but change exit_code to 0",
            mut_forged_blocked_exit0,
            ["verdict_exit_matches_status"],
            ["verdict_exit_matches_status"],
        )

        def mut_console_pass_no_rundir() -> None:
            v = json.loads(verdict_path.read_text(encoding="utf-8"))
            cg = v.get("console_gates") or {}
            for r in cg.get("rows", []):
                if isinstance(r, dict):
                    r["status"] = "PASS"
            cg.update({"gates_pass": 12, "gates_pending": 0, "gates_fail": 0,
                       "run_dir_verified": False, "record_complete": False})
            v["console_gates"] = cg
            verdict_path.write_text(json.dumps(v, indent=2) + "\n", encoding="utf-8")

        run_reject_control(
            "forged_console_12_pass_without_run_dir",
            "Set all 12 console gate rows to PASS/counts 12-0-0 while run_dir_verified/record_complete stay false",
            mut_console_pass_no_rundir,
            ["console_pass_requires_verified_run_dir", "signoff_doc_consistent_with_console_rows"],
            ["console_pass_requires_verified_run_dir", "signoff_doc_consistent_with_console_rows"],
        )

        def mut_tampered_bytes() -> None:
            p = ev_dir / "host_build_ctest.json"
            p.write_bytes(p.read_bytes() + b"\n")

        run_reject_control(
            "tampered_evidence_file_bytes",
            "Append a newline to final/host_build_ctest.json without updating evidence_manifest.json",
            mut_tampered_bytes,
            ["evidence_manifest_hashes_match", "evidence_manifest_bytes_match", "component_evidence_anchored"],
            ["evidence_manifest_hashes_match", "evidence_manifest_bytes_match"],
        )

        def mut_unlisted_file() -> None:
            (ev_dir / "rogue_unlisted_claim.json").write_text('{"status":"PASS"}\n', encoding="utf-8")

        run_reject_control(
            "unlisted_evidence_file",
            "Drop an extra unlisted JSON file into final/ without manifest entry",
            mut_unlisted_file,
            ["evidence_manifest_no_unlisted_files"],
            ["evidence_manifest_no_unlisted_files"],
        )

        def mut_signoff_row_pass() -> None:
            text = signoff_path.read_text(encoding="utf-8")
            new_text = text.replace("| PENDING |", "| PASS |", 1)
            if new_text == text:
                raise RuntimeError("no PENDING signoff row to mutate")
            signoff_path.write_text(new_text, encoding="utf-8", newline="\n")
            v = json.loads(verdict_path.read_text(encoding="utf-8"))
            v.setdefault("inputs", {})["signoff_sha256"] = sha256_file(signoff_path)
            verdict_path.write_text(json.dumps(v, indent=2) + "\n", encoding="utf-8")

        run_reject_control(
            "forged_signoff_row_pass_matching_hash",
            "Change one release_signoff row PENDING->PASS and update verdict.inputs.signoff_sha256 so only semantic cross-check can catch it",
            mut_signoff_row_pass,
            ["signoff_doc_consistent_with_console_rows"],
            ["signoff_doc_consistent_with_console_rows"],
        )

        # Control: forged v2.1/new-ELF evidence alone must NOT close B01/B10 while components remain BLOCKED.
        snap = _snapshot_control_state(cand, ev_dir)
        try:
            fake_rel = "forged_v21_release_claim.json"
            (ev_dir / fake_rel).write_text(json.dumps({
                "schema": "dgps4.p95.forged-release-proof",
                "status": "PASS",
                "exit_code": 0,
                "verified": True,
                "release_tag": "ps4-fake-pkg-v2.1",
                "packaged_elf_sha256": "b" * 64,
                "packaged_elf_bytes": 123456,
            }, indent=2) + "\n", encoding="utf-8")
            _reanchor_manifest_add(ev_dir, fake_rel)
            rep = audit(cand, baseline_path, require_clean=False)
        finally:
            _restore_control_state(cand, ev_dir, snap)
        b_status = {b["id"]: b["status"] for b in rep["blocker_closure"]}
        obs_failed = rep["checks_summary"]["failed_ids"]
        # The forged claim must not introduce any NEW verification failure
        # relative to the pristine baseline (which may already carry unrelated
        # truthful findings, e.g. signoff-pin drift), and must not close B01/B10.
        base_failed = list(base["checks_summary"]["failed_ids"])
        control_ok = (
            rep["summary"]["verification_ok"] == base["summary"]["verification_ok"]
            and obs_failed == base_failed
            and b_status.get("B01") == "REMAINING"
            and b_status.get("B10") == "REMAINING"
            and any("release_artifacts" in str(b.get("reason", "")) or "p30_release" in str(b.get("reason", ""))
                    for b in rep["blocker_closure"] if b["id"] == "B01")
        )
        controls.append({
            "id": "forged_v21_evidence_without_component_pass",
            "description": "Add a manifest-anchored JSON claiming PASS + ps4-fake-pkg-v2.1 + non-p21 ELF, leaving components release_artifacts/p30_release BLOCKED",
            "expectation": "no new verification failures vs baseline; B01/B10 must remain REMAINING",
            "baseline_failed_ids": base_failed,
            "observed_failed_ids": obs_failed,
            "observed_verification_ok": rep["summary"]["verification_ok"],
            "observed_b01_status": b_status.get("B01"),
            "observed_b10_status": b_status.get("B10"),
            "observed_b01_reason": next((b.get("reason") for b in rep["blocker_closure"] if b["id"] == "B01"), ""),
            "control_ok": bool(control_ok),
        })

        passed = sum(1 for c in controls if c["control_ok"])
        total = len(controls)
        return {
            "schema": SCHEMA_NEG,
            "generated_utc": now_utc(),
            "tool": "tools/ps4/release_gate/p95_verify_agent21.py",
            "helper": "agent-21",
            "task": "p95",
            "root": str(root),
            "baseline_blockers": str(baseline_path),
            "baseline_audit": base_summary,
            "controls": controls,
            "summary": {"controls_passed": passed, "controls_total": total,
                        "all_controls_ok": passed == total},
        }
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def render_negative_controls_md(rep: Dict[str, Any]) -> str:
    s = rep["summary"]
    b = rep["baseline_audit"]
    lines = [
        "# p95 adversarial negative controls against candidate evidence (agent-21)",
        "",
        f"- Generated: `{rep['generated_utc']}`",
        f"- Candidate root copied to temp: `{rep['root']}` (original tree unmodified)",
        f"- Baseline audit on copy: verification_ok={b['verification_ok']} overall={b['overall']} "
        f"verdict={b['verdict_status']} exit={b['verdict_exit_code']} "
        f"blockers_closed={b['blockers_closed']}/15 checks={b['checks_passed']}",
        f"- Evidence reused from pinned p85 bundle: **{b['evidence_reused_from_pinned_p85_bundle']}** "
        f"(verdict sha `{b['base_verdict_sha256']}`, components sha `{b['base_components_sha256']}`, manifest sha `{b['base_manifest_sha256']}`)",
        f"- Controls: **{s['controls_passed']}/{s['controls_total']} passed** (all={s['all_controls_ok']})",
        "",
        "| Control | Expectation | Observed | OK |",
        "| --- | --- | --- | --- |",
    ]
    for c in rep["controls"]:
        obs = c.get("observed_overall") or (f"verification_ok={c.get('observed_verification_ok')} "
                                             f"B01={c.get('observed_b01_status')} B10={c.get('observed_b10_status')}")
        lines.append(f"| {c['id']} | {c['expectation']} | {obs} | **{c['control_ok']}** |")
    lines += ["", "## Details", ""]
    for c in rep["controls"]:
        lines.append(f"### {c['id']}")
        lines.append(f"- {c['description']}")
        if c.get("required_failed_ids"):
            lines.append(f"- required failed ids present: {[i for i in c['required_failed_ids'] if i in c.get('observed_failed_ids', [])]}")
        lines.append(f"- observed failed ids: `{c.get('observed_failed_ids')}`")
        if c.get("observed_b01_reason"):
            lines.append(f"- B01 reason: {c['observed_b01_reason']}")
        lines.append(f"- control_ok: **{c['control_ok']}**")
        lines.append("")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="p95 independent 15-blocker closure & truth audit (agent-21)")
    ap.add_argument("--root", help="candidate repository root")
    ap.add_argument("--baseline-blockers", default=None, help="pinned p85 15-blocker baseline JSON")
    ap.add_argument("--verdict", default=None, help="final_verdict.json (default <root>/analysis/release_gate/final_verdict.json)")
    ap.add_argument("--evidence-dir", default=None, help="evidence dir (default <root>/analysis/release_gate/final)")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--allow-dirty", action="store_true", help="do not fail on a dirty candidate tree")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--negative-controls", action="store_true",
                    help="run adversarial evidence/verdict/signoff mutations on a temp copy of --root")
    args = ap.parse_args(argv)

    if args.selftest:
        passed, total, msgs = selftest()
        for m in msgs:
            print(m)
        print(f"SELFTEST {passed}/{total} checks passed")
        return 0 if passed == total else 1

    if args.negative_controls:
        if not args.root:
            ap.error("--root is required for --negative-controls")
        root_nc = Path(args.root).resolve()
        if not root_nc.is_dir():
            print(f"ERROR: root does not exist: {root_nc}", file=sys.stderr)
            return 2
        nc_baseline = Path(args.baseline_blockers) if args.baseline_blockers else (
            root_nc / "analysis/release_gate/p85_baseline_blockers_agent21.json")
        if not nc_baseline.is_file():
            fallback = Path(__file__).resolve().parent.parents[2] / "analysis/release_gate/p85_baseline_blockers_agent21.json"
            if fallback.is_file():
                nc_baseline = fallback
        if not nc_baseline.is_file():
            print(f"ERROR: baseline blockers file not found: {nc_baseline}", file=sys.stderr)
            return 2
        nrep = negative_controls(root_nc, nc_baseline)
        if args.json_out:
            outp = Path(args.json_out)
            outp.parent.mkdir(parents=True, exist_ok=True)
            outp.write_text(json.dumps(nrep, indent=2) + "\n", encoding="utf-8")
        if args.md_out:
            outp = Path(args.md_out)
            outp.parent.mkdir(parents=True, exist_ok=True)
            outp.write_text(render_negative_controls_md(nrep), encoding="utf-8")
        if not args.json_out and not args.md_out:
            print(json.dumps(nrep["summary"], indent=2))
            for c in nrep["controls"]:
                print(f"{'PASS' if c['control_ok'] else 'FAIL'} {c['id']}")
        s = nrep["summary"]
        print(f"p95_verify_agent21 negative-controls: {s['controls_passed']}/{s['controls_total']} passed "
              f"all_controls_ok={s['all_controls_ok']}")
        return 0 if s["all_controls_ok"] else 1

    if not args.root:
        ap.error("--root is required (or use --selftest)")
    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"ERROR: root does not exist: {root}", file=sys.stderr)
        return 2
    script_dir = Path(__file__).resolve().parent
    baseline_path = Path(args.baseline_blockers) if args.baseline_blockers else (
        root / "analysis/release_gate/p85_baseline_blockers_agent21.json"
    )
    if not baseline_path.is_file():
        fallback = script_dir.parents[2] / "analysis/release_gate/p85_baseline_blockers_agent21.json"
        if fallback.is_file():
            baseline_path = fallback
    if not baseline_path.is_file():
        print(f"ERROR: baseline blockers file not found: {baseline_path}", file=sys.stderr)
        return 2
    try:
        report = audit(
            root,
            baseline_path,
            Path(args.verdict).resolve() if args.verdict else None,
            Path(args.evidence_dir).resolve() if args.evidence_dir else None,
            require_clean=not args.allow_dirty,
        )
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    if args.json_out:
        outp = Path(args.json_out)
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if args.md_out:
        outp = Path(args.md_out)
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text(render_md(report), encoding="utf-8")
    if not args.json_out and not args.md_out:
        print(json.dumps(report["summary"], indent=2))
        for b in report["blocker_closure"]:
            print(f"{b['id']} {b['status']:9s} {b['component']:22s} {b['reason']}")
    s = report["summary"]
    print(f"p95_verify_agent21: verification={'PASS' if s['verification_ok'] else 'FAIL'} "
          f"checks={s['checks_passed']}/{s['checks_passed'] + s['checks_failed']} "
          f"verdict={s['verdict_status']} exit={s['verdict_exit_code']} "
          f"blockers_closed={s['blockers_closed']}/15 signoff_valid={s['signoff_valid_release_ready']} "
          f"overall={s['overall']}")
    return 0 if s["verification_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
