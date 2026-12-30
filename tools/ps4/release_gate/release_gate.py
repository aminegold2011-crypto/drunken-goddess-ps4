#!/usr/bin/env python3
"""p85 final wave-5 release gate orchestrator (fail-closed).

Reads a normalised host-side evidence bundle (``components.json`` plus a
SHA-256 evidence manifest) and the canonical 12-gate hardware sign-off table
(``docs/ps4/release_signoff.md``) and emits a single truthful release verdict.

Exit codes (mirrors the contract agreed in #p85):

  0  RELEASE_READY     all required host/artifact/compliance components PASS,
                       evidence hashes verify, all 12 console gates PASS with a
                       verified device run directory + complete sign-off record
  3  PENDING_CONSOLE   all host-side components PASS, 0 console gates PASS/FAIL
                       (12 PENDING) or a verified subset of gates PASS with the
                       remainder PENDING; **not** release-ready
  2  BLOCKED           any missing/tampered evidence, fabricated PASS row,
                       FAIL/PENDING/MISSING host component, failed console gate
                       or incomplete sign-off record while claiming PASS

Verdict JSON schema: ``dgps4.p85.release-gate-verdict.v1``.

Fail-closed rules implemented here (not delegated to the evidence):

* missing evidence directory, missing ``components.json`` or missing hash
  anchoring (``evidence_manifest.json`` / ``components.json.evidence_files``)
  -> BLOCKED;
* any manifest entry that is absolute, contains ``..`` or resolves outside the
  evidence directory/run directory, or whose bytes/SHA-256 differ -> BLOCKED;
* every canonical component id must be present and status ``PASS`` for the
  host side to pass (missing -> MISSING -> BLOCKED);
* a sign-off table ``PASS`` row is accepted only when a ``--run-dir`` is given
  and its ``evidence_manifest.json`` verifies (hardened, no extra/missing files)
  and its ``run_record.json`` shows overall pass, 10/10 subsystems pass,
  ``full_startup: true`` and manifest status ok;
* RELEASE_READY additionally requires a complete hardware sign-off record
  (no placeholder ``<...>`` fields).

Synthetic fixtures are for evaluator self-tests only; they are never hardware
evidence.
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

SCHEMA = "dgps4.p85.release-gate-verdict.v1"
COMPONENTS_SCHEMA = "dgps4.p85.release-gate-components.v1"
EVIDENCE_MANIFEST_SCHEMA = "dgps4.p85.evidence-manifest.v1"
DEVICE_MANIFEST_SCHEMA = "dgps4.evidence.v1"
RUN_SCHEMA = "dgps4.device_run.v1"

STATUS_PASS = "PASS"
STATUS_FAIL = "FAIL"
STATUS_BLOCKED = "BLOCKED"
STATUS_PENDING = "PENDING"
STATUS_MISSING = "MISSING"
ALLOWED_STATUSES = (STATUS_PASS, STATUS_FAIL, STATUS_BLOCKED, STATUS_PENDING, STATUS_MISSING)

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

REQUIRED_COMPONENT_IDS = [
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

# Device evidence control files: never hashed by evidence_manifest.py.
DEVICE_CONTROL_FILES = frozenset(
    {"evidence_manifest.json", "run_record.json", "checklist.md", "signoff.md"}
)

RECORD_FIELD_EXPECTED = [
    "Run ID",
    "Date (UTC)",
    "Console model / firmware",
    "GoldHEN build / exploit entry",
    "Evidence manifest SHA-256",
    "Startup profile",
    "Open risks / follow-ups",
    "Signed off by",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path):
    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle), None
    except FileNotFoundError:
        return None, f"not found: {path.name}"
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, f"cannot parse {path.name}: {exc}"


def safe_rel(rel: str) -> bool:
    """True only for a normalised relative path with no traversal/abs/drive."""
    if not isinstance(rel, str) or not rel:
        return False
    if rel.startswith(("/", "\\")) or "\x00" in rel:
        return False
    if re.match(r"^[A-Za-z]:", rel):
        return False
    parts = rel.replace("\\", "/").split("/")
    if any(part in ("", ".", "..") for part in parts):
        return False
    return True


def contained_path(root: Path, rel: str):
    """Resolve rel under root or return None if it escapes root."""
    if not safe_rel(rel):
        return None
    root_resolved = root.resolve()
    target = (root_resolved / rel.replace("\\", "/"))
    try:
        target_resolved = target.resolve()
    except OSError:
        return None
    try:
        target_resolved.relative_to(root_resolved)
    except ValueError:
        return None
    return target_resolved


def git_info(root: Path) -> dict:
    info = {"head": "", "branch": "", "dirty": None, "error": ""}
    try:
        def git(*args):
            proc = subprocess.run(
                ["git", "-C", str(root), *args],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, encoding="utf-8", errors="replace", timeout=30,
            )
            return proc.returncode, proc.stdout.strip(), proc.stderr.strip()

        rc, out, err = git("rev-parse", "HEAD")
        if rc != 0:
            info["error"] = err or "not a git repository"
            info["dirty"] = False
            return info
        info["head"] = out
        rc, out, _ = git("rev-parse", "--abbrev-ref", "HEAD")
        info["branch"] = out if rc == 0 else ""
        rc, out, _ = git("status", "--porcelain")
        info["dirty"] = bool(out) if rc == 0 else None
    except (OSError, subprocess.SubprocessError) as exc:
        info["error"] = str(exc)
        info["dirty"] = False
    return info


# ---------------------------------------------------------------------------
# Sign-off table parsing (intrinsic truth, independent of evidence JSON)
# ---------------------------------------------------------------------------

def _clean_cell(text: str) -> str:
    return text.strip()


def _strip_md(text: str) -> str:
    return text.replace("**", "").replace("`", "").strip()


def parse_signoff(path: Path):
    result = {
        "path": str(path),
        "exists": path.is_file(),
        "sha256": None,
        "rows": [],
        "truth_errors": [],
        "record_fields": {},
        "record_complete": False,
        "record_placeholder_fields": [],
    }
    errors = result["truth_errors"]
    if not path.is_file():
        errors.append(f"sign-off table missing: {path.name}")
        return result
    try:
        result["sha256"] = sha256_file(path)
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        errors.append(f"cannot read sign-off table: {exc}")
        return result

    lines = text.splitlines()
    # --- 12-gate table: locate header row containing '#', 'Gate' and 'Status'
    header_idx = None
    for idx, line in enumerate(lines):
        if not line.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        lowered = [c.lower() for c in cells]
        if len(cells) >= 4 and lowered[0] == "#" and lowered[1] == "gate" and lowered[2] == "status":
            header_idx = idx
            break
    rows = []
    if header_idx is None:
        errors.append("12-gate table header not found in release_signoff.md")
    else:
        idx = header_idx + 1
        # skip separator row
        if idx < len(lines) and re.match(r"^\s*\|[\s:\-|]+\|\s*$", lines[idx]):
            idx += 1
        while idx < len(lines):
            line = lines[idx]
            if not line.lstrip().startswith("|"):
                break
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 3 and re.match(r"^\d+$", cells[0]):
                number = int(cells[0])
                gate_cell = cells[1]
                status_raw = cells[2]
                status = _strip_md(status_raw).upper()
                key = ""
                m = re.search(r"\(([a-z0-9_]+)\)", gate_cell)
                if m:
                    key = m.group(1)
                else:
                    m = re.search(r"`([a-z0-9_]+)`", gate_cell)
                    if m:
                        key = m.group(1)
                if not key and 1 <= number <= len(GATE_KEYS):
                    key = GATE_KEYS[number - 1]
                rows.append({
                    "number": number,
                    "gate": _strip_md(gate_cell),
                    "key": key,
                    "status": status,
                    "line": idx + 1,
                })
            idx += 1
    result["rows"] = rows

    numbers = [r["number"] for r in rows]
    if sorted(numbers) != list(range(1, 13)):
        errors.append(f"12-gate table must contain numbered rows 1..12 exactly once (found {numbers})")
    keys = [r["key"] for r in rows]
    if len(rows) == 12 and keys != GATE_KEYS:
        errors.append(f"gate keys mismatch: expected {GATE_KEYS}, found {keys}")
    for row in rows:
        if row["status"] not in ("PASS", "PENDING", "FAIL"):
            errors.append(
                f"gate {row['number']} ({row['key']}) has invalid status {row['status']!r}"
            )

    # --- hardware release sign-off record table
    rec_start = None
    for idx, line in enumerate(lines):
        if line.strip().lower().startswith("## hardware release sign-off record"):
            rec_start = idx
            break
    if rec_start is None:
        errors.append("hardware sign-off record section not found")
    else:
        idx = rec_start + 1
        fields = {}
        while idx < len(lines):
            line = lines[idx]
            if line.startswith("## "):
                break
            if line.lstrip().startswith("|"):
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if len(cells) >= 2 and cells[0] and cells[0].lower() not in ("field", "---") \
                        and not re.match(r"^[\s:\-]+$", cells[0]):
                    fields[cells[0]] = cells[1]
            idx += 1
        placeholders = []
        for field, value in fields.items():
            clean = _strip_md(value).strip()
            if (not clean or clean == "-" or re.match(r"^<[^>]*>", clean)
                    or "<...>" in clean or clean.startswith("<")):
                placeholders.append(field)
        result["record_fields"] = fields
        result["record_placeholder_fields"] = placeholders
        missing_fields = [f for f in RECORD_FIELD_EXPECTED if f not in fields]
        result["record_complete"] = bool(fields) and not placeholders and not missing_fields
        if missing_fields:
            result["record_missing_fields"] = missing_fields
    return result


# ---------------------------------------------------------------------------
# Manifest verification (hardened, path-contained)
# ---------------------------------------------------------------------------

def verify_file_list(root: Path, files, *, reject_extra: bool, exclude=()):
    """Verify [{path, bytes?, sha256}] against files under root.

    Returns dict(ok, errors, checked, hashes) where hashes maps rel->sha256.
    """
    errors = []
    hashes = {}
    checked = 0
    listed = set()
    exclude_resolved = {p.resolve() for p in exclude}
    if not isinstance(files, list):
        return {"ok": False, "errors": ["manifest files list missing or invalid"],
                "checked": 0, "hashes": {}}
    for entry in files:
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            errors.append("malformed manifest entry")
            continue
        rel = entry["path"]
        target = contained_path(root, rel)
        if target is None:
            errors.append(f"unsafe manifest path rejected: {rel!r}")
            continue
        if rel in listed:
            errors.append(f"duplicate manifest entry: {rel}")
            continue
        listed.add(rel)
        if not target.is_file():
            errors.append(f"listed evidence file missing: {rel}")
            continue
        actual_size = target.stat().st_size
        actual_sha = sha256_file(target)
        expected_sha = entry.get("sha256")
        expected_bytes = entry.get("bytes")
        if not isinstance(expected_sha, str) or not re.match(r"^[0-9a-fA-F]{64}$", expected_sha):
            errors.append(f"manifest entry {rel} has invalid sha256")
        elif actual_sha != expected_sha.lower():
            errors.append(f"sha256 mismatch for {rel}: expected {expected_sha}, actual {actual_sha}")
        if expected_bytes is not None and expected_bytes != actual_size:
            errors.append(f"size mismatch for {rel}: expected {expected_bytes}, actual {actual_size}")
        checked += 1
        hashes[rel] = actual_sha

    if reject_extra and root.is_dir():
        actual = set()
        for path in sorted(p for p in root.rglob("*") if p.is_file()):
            if path.resolve() in exclude_resolved:
                continue
            rel = path.relative_to(root).as_posix()
            if rel in DEVICE_CONTROL_FILES:
                continue
            actual.add(rel)
        extra = sorted(actual - listed)
        if extra:
            errors.append("unlisted extra evidence file(s): " + ", ".join(extra))
    return {"ok": not errors, "errors": errors, "checked": checked, "hashes": hashes}


def verify_device_run(run_dir: Path):
    """Hardened device run-directory verification for console PASS claims."""
    res = {
        "run_dir": str(run_dir),
        "provided": run_dir is not None,
        "ok": False,
        "errors": [],
        "manifest_checked": 0,
        "manifest_sha256": None,
        "run_id": "",
        "overall": "",
        "summary": {},
        "record_complete": False,
        "hardening_notes": [],
    }
    if run_dir is None:
        res["errors"].append("no --run-dir supplied")
        return res
    if not run_dir.is_dir():
        res["errors"].append(f"run-dir not found: {run_dir}")
        return res
    manifest_path = run_dir / "evidence_manifest.json"
    manifest, err = load_json(manifest_path)
    if err:
        res["errors"].append(f"evidence manifest: {err}")
        return res
    if not isinstance(manifest, dict) or manifest.get("schema") != DEVICE_MANIFEST_SCHEMA:
        res["errors"].append("evidence manifest schema is not dgps4.evidence.v1")
        return res
    if manifest.get("file_count") != len(manifest.get("files", []) if isinstance(manifest.get("files"), list) else []):
        res["errors"].append("evidence manifest file_count does not match files list length")
    ver = verify_file_list(run_dir, manifest.get("files"), reject_extra=True,
                           exclude=(manifest_path,))
    res["manifest_checked"] = ver["checked"]
    res["errors"].extend(ver["errors"])
    res["manifest_sha256"] = sha256_file(manifest_path)

    record_path = run_dir / "run_record.json"
    record, err = load_json(record_path)
    if err:
        res["errors"].append(f"run_record: {err}")
        return res
    if not isinstance(record, dict) or record.get("schema") != RUN_SCHEMA:
        res["errors"].append("run_record schema is not dgps4.device_run.v1")
        return res
    res["run_id"] = str(record.get("run_id", ""))
    res["overall"] = str(record.get("overall", ""))
    summary = record.get("summary") if isinstance(record.get("summary"), dict) else {}
    res["summary"] = summary
    if record.get("overall") != "pass":
        res["errors"].append(f"run_record overall is {record.get('overall')!r}, not 'pass'")
    if summary.get("pass") != len(DEVICE_SUBSYSTEMS):
        res["errors"].append(f"run_record pass count is {summary.get('pass')!r}, expected {len(DEVICE_SUBSYSTEMS)}")
    if summary.get("fail") not in (0, None) or summary.get("pending") not in (0, None):
        res["errors"].append("run_record has failing or pending subsystems")
    if record.get("full_startup") is not True:
        res["errors"].append("run_record full_startup is not true")
    subsystems = record.get("subsystems") if isinstance(record.get("subsystems"), dict) else {}
    for name in DEVICE_SUBSYSTEMS:
        entry = subsystems.get(name)
        if not isinstance(entry, dict) or entry.get("status") != "pass":
            res["errors"].append(f"subsystem {name} is not pass in run_record")
    manifest_rec = record.get("manifest") if isinstance(record.get("manifest"), dict) else {}
    if manifest_rec.get("status") != "ok":
        res["errors"].append("run_record manifest status is not ok")
    rec_manifest_sha = manifest_rec.get("sha256")
    if rec_manifest_sha and rec_manifest_sha.lower() != (res["manifest_sha256"] or "").lower():
        res["errors"].append("run_record manifest sha256 does not match evidence_manifest.json")
    if not rec_manifest_sha:
        res["hardening_notes"].append("run_record.manifest.sha256 absent; compared by hash only against file on disk")
    res["ok"] = not res["errors"]
    return res


# ---------------------------------------------------------------------------
# Evidence bundle loading
# ---------------------------------------------------------------------------

def verify_evidence_bundle(evidence_dir: Path):
    """Load components.json and verify all hash anchoring.

    Returns dict(ok, errors, advisories, anchored, components, verified_files,
    components_sha256, manifest_sha256).
    """
    out = {
        "ok": False,
        "errors": [],
        "advisories": [],
        "anchored": False,
        "components": [],
        "verified_files": {},
        "components_sha256": None,
        "manifest_sha256": None,
    }
    errors = out["errors"]
    if not evidence_dir.is_dir():
        errors.append(f"evidence directory not found: {evidence_dir}")
        return out

    comp_path = evidence_dir / "components.json"
    comp_data, err = load_json(comp_path)
    if err:
        errors.append(f"components.json: {err}")
        return out
    out["components_sha256"] = sha256_file(comp_path)
    if not isinstance(comp_data, dict) or comp_data.get("schema") != COMPONENTS_SCHEMA:
        errors.append(f"components.json schema must be {COMPONENTS_SCHEMA}")
        return out
    comps = comp_data.get("components")
    if not isinstance(comps, list):
        errors.append("components.json components list missing")
        return out

    # Anchor 1: top-level evidence_files list in components.json
    ev_files = comp_data.get("evidence_files")
    if ev_files is not None:
        out["anchored"] = True
        entries = []
        if isinstance(ev_files, dict):
            for rel, sha in ev_files.items():
                entries.append({"path": rel, "sha256": sha})
        elif isinstance(ev_files, list):
            entries = ev_files
        else:
            errors.append("components.json evidence_files must be a list or mapping")
        if isinstance(ev_files, (list, dict)):
            ver = verify_file_list(evidence_dir, entries, reject_extra=False)
            out["verified_files"].update(ver["hashes"])
            for e in ver["errors"]:
                errors.append("evidence_files: " + e)

    # Anchor 2: separate evidence_manifest.json in evidence dir
    manifest_path = evidence_dir / "evidence_manifest.json"
    if manifest_path.is_file():
        out["anchored"] = True
        out["manifest_sha256"] = sha256_file(manifest_path)
        mdata, err = load_json(manifest_path)
        if err:
            errors.append(f"evidence_manifest.json: {err}")
        elif isinstance(mdata, dict):
            files = mdata.get("files")
            if isinstance(files, list):
                entries = files
            elif isinstance(files, dict):
                entries = [{"path": k, "sha256": v} for k, v in files.items()]
            else:
                entries = None
            if entries is None:
                errors.append("evidence_manifest.json has no files list/mapping")
            else:
                if mdata.get("file_count") is not None and mdata.get("file_count") != len(entries):
                    errors.append("evidence_manifest.json file_count mismatch")
                ver = verify_file_list(evidence_dir, entries, reject_extra=False,
                                       exclude=(manifest_path,))
                out["verified_files"].update(ver["hashes"])
                for e in ver["errors"]:
                    errors.append("evidence_manifest.json: " + e)
        else:
            errors.append("evidence_manifest.json must be a JSON object")

    if not out["anchored"]:
        errors.append(
            "no evidence hash anchoring found (need evidence_manifest.json or "
            "components.json evidence_files); fail-closed"
        )

    # Normalise components and verify optional per-component evidence sha256.
    norm = []
    for idx, comp in enumerate(comps):
        if not isinstance(comp, dict):
            errors.append(f"component #{idx} is not an object")
            continue
        cid = comp.get("id")
        status = comp.get("status")
        if not isinstance(cid, str) or not cid:
            errors.append(f"component #{idx} missing id")
            continue
        if status not in ALLOWED_STATUSES:
            errors.append(f"component {cid} has invalid status {status!r}")
            status = STATUS_BLOCKED
        ev = comp.get("evidence_paths", comp.get("evidence", []))
        if isinstance(ev, str):
            ev = [ev]
        if not isinstance(ev, list):
            ev = []
        paths = []
        for item in ev:
            if isinstance(item, str):
                paths.append(item)
            elif isinstance(item, dict) and isinstance(item.get("path"), str):
                paths.append(item["path"])
                if "sha256" in item:
                    target = contained_path(evidence_dir, item["path"])
                    if target is None or not target.is_file():
                        errors.append(f"component {cid} evidence missing/unsafe: {item['path']}")
                    else:
                        actual = sha256_file(target)
                        if actual != str(item["sha256"]).lower():
                            errors.append(
                                f"component {cid} evidence sha256 mismatch for {item['path']}: "
                                f"expected {item['sha256']}, actual {actual}")
        sha_map = comp.get("evidence_sha256")
        if isinstance(sha_map, dict):
            for rel, expected in sha_map.items():
                target = contained_path(evidence_dir, rel)
                if target is None or not target.is_file():
                    errors.append(f"component {cid} evidence missing/unsafe: {rel}")
                else:
                    actual = sha256_file(target)
                    if actual != str(expected).lower():
                        errors.append(
                            f"component {cid} evidence sha256 mismatch for {rel}: "
                            f"expected {expected}, actual {actual}")
        blockers = comp.get("blockers", [])
        if isinstance(blockers, str):
            blockers = [blockers]
        if not isinstance(blockers, list):
            blockers = [str(blockers)]
        norm.append({
            "id": cid,
            "status": status,
            "summary": str(comp.get("summary", "")),
            "blockers": [str(b) for b in blockers],
            "evidence_paths": paths,
            "details": comp.get("details", {}),
        })
    out["components"] = norm
    out["ok"] = not errors
    return out


# ---------------------------------------------------------------------------
# Main evaluation
# ---------------------------------------------------------------------------

def evaluate(root: Path, evidence_dir: Path, *, artifact_dir=None, bundle_dir=None,
             run_dir=None, tree_label: str = "") -> dict:
    root = Path(root)
    evidence_dir = Path(evidence_dir)
    generated = utc_now()
    tree = git_info(root)
    if tree_label:
        tree["label"] = tree_label

    blockers = []
    advisories = []
    truth_errors = []

    # --- sign-off table (intrinsic)
    signoff = parse_signoff(root / "docs" / "ps4" / "release_signoff.md")
    truth_errors.extend(signoff["truth_errors"])
    rows = signoff["rows"]
    gates_pass = sum(1 for r in rows if r["status"] == "PASS")
    gates_pending = sum(1 for r in rows if r["status"] == "PENDING")
    gates_fail = sum(1 for r in rows if r["status"] == "FAIL")

    # --- device run directory verification
    run_dir_path = Path(run_dir) if run_dir else None
    run_check = verify_device_run(run_dir_path)
    if run_dir_path is not None and not run_check["ok"]:
        # A supplied but failing attempt run dir is only a blocker when the
        # table claims PASS rows; otherwise record it as an advisory/attempt.
        if gates_pass > 0:
            truth_errors.append(
                "sign-off table has PASS row(s) but --run-dir verification failed: "
                + "; ".join(run_check["errors"][:5])
            )
        else:
            advisories.append(
                "supplied --run-dir did not verify as a passing run "
                f"(overall={run_check.get('overall')!r}, errors={len(run_check['errors'])})"
            )

    if gates_pass > 0:
        if run_check["ok"]:
            pass
        elif run_dir_path is None:
            truth_errors.append(
                f"fabricated/unverified PASS: {gates_pass} sign-off row(s) marked PASS "
                "but no --run-dir with verified evidence manifest was supplied"
            )
        # else error already appended above
    if gates_pass == 12 and run_check["ok"] and not signoff["record_complete"]:
        truth_errors.append(
            "all 12 gates PASS but hardware sign-off record is incomplete "
            f"(placeholder/missing fields: {signoff.get('record_placeholder_fields') or signoff.get('record_missing_fields')})"
        )
    if gates_pass == 12 and not run_check["ok"] and not truth_errors:
        truth_errors.append("all 12 gates PASS without a verified device run directory")
    if run_check["ok"] and gates_pending > 0:
        advisories.append(
            f"verified passing run-dir present but {gates_pending} sign-off row(s) remain PENDING"
        )

    # --- host evidence bundle
    bundle = verify_evidence_bundle(evidence_dir)
    components = []
    integrity_status = STATUS_PASS if bundle["ok"] else STATUS_BLOCKED
    integrity_blockers = list(bundle["errors"])
    components.append({
        "id": "evidence_integrity",
        "status": integrity_status,
        "summary": (
            f"evidence hashes verified ({len(bundle['verified_files'])} file(s), "
            f"anchored={bundle['anchored']})" if bundle["ok"]
            else "evidence missing/unverifiable"
        ),
        "blockers": integrity_blockers,
        "evidence_paths": ["components.json"] if bundle.get("components_sha256") else [],
        "details": {
            "anchored": bundle["anchored"],
            "components_sha256": bundle.get("components_sha256"),
            "manifest_sha256": bundle.get("manifest_sha256"),
            "verified_files": bundle["verified_files"],
        },
    })

    loaded_by_id = {}
    for comp in bundle["components"]:
        if comp["id"] in loaded_by_id:
            bundle["errors"].append(f"duplicate component id: {comp['id']}")
            comp["status"] = STATUS_BLOCKED
        loaded_by_id[comp["id"]] = comp
        components.append(comp)
    # Re-derive integrity if duplicate component discovered
    if bundle["errors"] and integrity_status == STATUS_PASS:
        integrity_status = STATUS_BLOCKED
        components[0]["status"] = STATUS_BLOCKED
        components[0]["blockers"] = list(dict.fromkeys(bundle["errors"]))
        components[0]["summary"] = "evidence missing/unverifiable"
    for cid in REQUIRED_COMPONENT_IDS:
        if cid not in loaded_by_id:
            missing = {
                "id": cid,
                "status": STATUS_MISSING,
                "summary": "required host-side evidence component not present in components.json",
                "blockers": [f"required component '{cid}' missing from evidence bundle"],
                "evidence_paths": [],
                "details": {},
            }
            components.append(missing)
            bundle["errors"].append(missing["blockers"][0])

    # --- optional artifact / bundle inputs
    inputs = {
        "root": str(root),
        "evidence_dir": str(evidence_dir),
        "artifact_dir": str(artifact_dir) if artifact_dir else None,
        "bundle_dir": str(bundle_dir) if bundle_dir else None,
        "run_dir": str(run_dir) if run_dir else None,
        "signoff_sha256": signoff.get("sha256"),
    }
    input_errors = []
    for label, value in (("artifact_dir", artifact_dir), ("bundle_dir", bundle_dir)):
        if value:
            p = Path(value)
            if not p.is_dir():
                input_errors.append(f"supplied --{label.replace('_', '-')} does not exist: {p}")
            else:
                inputs[label + "_file_count"] = sum(1 for x in p.rglob("*") if x.is_file())
    for e in input_errors:
        blockers.append(e)

    # --- aggregate host status
    for comp in components:
        if comp["status"] != STATUS_PASS:
            if not comp["blockers"]:
                comp["blockers"] = [f"component status {comp['status']}"]
            for b in comp["blockers"]:
                msg = b if b.startswith("[") else f"[{comp['id']}] {b}"
                if msg not in blockers:
                    blockers.append(msg)
    for e in truth_errors:
        msg = f"[signoff] {e}"
        if msg not in blockers:
            blockers.append(msg)

    all_components_pass = all(c["status"] == STATUS_PASS for c in components)
    host_checks_passed = bool(
        bundle["ok"] and all_components_pass and not truth_errors and not input_errors
    )

    # --- console status
    console_pending = [r["key"] for r in rows if r["status"] == "PENDING"]
    if truth_errors or gates_fail > 0:
        console_status = STATUS_BLOCKED if truth_errors else STATUS_FAIL
        if gates_fail > 0:
            blockers.append(f"[console] {gates_fail} sign-off gate(s) FAILED")
    elif gates_pass == 12 and run_check["ok"]:
        console_status = STATUS_PASS
    elif gates_pass == 0 and gates_pending == 12:
        console_status = STATUS_PENDING
    elif gates_pass > 0 and gates_pending > 0 and run_check["ok"]:
        console_status = "PARTIAL"
    else:
        console_status = STATUS_BLOCKED

    # --- final verdict
    if blockers or console_status in (STATUS_BLOCKED, STATUS_FAIL):
        status = "BLOCKED"
        exit_code = 2
    elif gates_pass == 12 and run_check["ok"] and signoff["record_complete"]:
        status = "RELEASE_READY"
        exit_code = 0
    elif gates_pending > 0 and console_status in (STATUS_PENDING, "PARTIAL"):
        status = "PENDING_CONSOLE"
        exit_code = 3
    else:
        status = "BLOCKED"
        exit_code = 2
        blockers.append("[gate] console gates not in a releasable state")

    console_gates = {
        "status": console_status,
        "gates_pass": gates_pass,
        "gates_pending": gates_pending,
        "gates_fail": gates_fail,
        "rows": [
            {"number": r["number"], "gate": r["gate"], "key": r["key"], "status": r["status"]}
            for r in rows
        ],
        "record_complete": signoff["record_complete"],
        "record_placeholder_fields": signoff.get("record_placeholder_fields", []),
        "record_missing_fields": signoff.get("record_missing_fields", []),
        "run_dir_verified": bool(run_check["ok"]),
        "run_dir": run_check,
        "truth_errors": truth_errors,
    }

    verdict_obj = {
        "schema": SCHEMA,
        "generated_utc": generated,
        "tree": tree,
        "evidence_dir": str(evidence_dir),
        "inputs": inputs,
        "components": components,
        "console_gates": console_gates,
        "verdict": {
            "status": status,
            "exit_code": exit_code,
            "release_ready": status == "RELEASE_READY",
            "host_checks_passed": host_checks_passed,
            "blockers": blockers,
            "console_pending": console_pending,
            "advisories": advisories,
        },
    }
    return verdict_obj


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    os.replace(tmp, path)


# ---------------------------------------------------------------------------
# Self-test (adversarial fixtures; synthetic, not release evidence)
# ---------------------------------------------------------------------------

_PENDING_TABLE = """# PS4 hardware release sign-off (selftest fixture)

| # | Gate | Status | Required evidence | Verified run / manifest SHA-256 |
| --- | --- | --- | --- | --- |
""" + "\n".join(
    f"| {i + 1} | Gate {i + 1} (`{key}`) | {('PENDING' if i < 10 else 'PENDING')} | x | - |"
    for i, key in enumerate(GATE_KEYS)
) + """

## Hardware release sign-off record (fill on completion)

| Field | Value |
| --- | --- |
""" + "\n".join(f"| {f} | `<placeholder>` |" for f in RECORD_FIELD_EXPECTED) + """

## Change log

| Date | Task | Change |
| --- | --- | --- |
| 2026-12-30 | p85 | selftest fixture |
"""

_COMPLETE_RECORD = """

## Hardware release sign-off record (fill on completion)

| Field | Value |
| --- | --- |
""" + "\n".join(
    f"| {f} | value-{i} |" for i, f in enumerate(RECORD_FIELD_EXPECTED)
) + """

## Change log

| Date | Task | Change |
| --- | --- | --- |
| 2026-12-30 | p85 | selftest fixture |
"""


def _make_fixture(base: Path, *, table_status: str = "PENDING",
                  complete_record: bool = False, with_anchor: bool = True,
                  failing_component: bool = False, omit_component: bool = False,
                  tamper_evidence: bool = False, pass_run: bool = False,
                  partial_pass: bool = False, bad_manifest_path: bool = False,
                  partial_progress: bool = False):
    root = base / "root"
    ev = base / "evidence"
    (root / "docs" / "ps4").mkdir(parents=True, exist_ok=True)
    ev.mkdir(parents=True, exist_ok=True)

    rows = []
    for i, key in enumerate(GATE_KEYS):
        if table_status == "PASS":
            st = "PASS"
        elif table_status == "FAIL" and i == 0:
            st = "FAIL"
        elif partial_pass and i == 0:
            st = "PASS"
        else:
            st = "PENDING"
        rows.append(f"| {i + 1} | Gate {i + 1} (`{key}`) | {st} | x | fixture |")
    record = _COMPLETE_RECORD if complete_record else """
## Hardware release sign-off record (fill on completion)

| Field | Value |
| --- | --- |
""" + "\n".join(f"| {f} | `<placeholder>` |" for f in RECORD_FIELD_EXPECTED) + """

## Change log

| Date | Task | Change |
| --- | --- | --- |
| 2026-12-30 | p85 | selftest fixture |
"""
    signoff = (
        "# PS4 hardware release sign-off (selftest fixture)\n\n"
        "| # | Gate | Status | Required evidence | Verified run / manifest SHA-256 |\n"
        "| --- | --- | --- | --- | --- |\n" + "\n".join(rows) + "\n" + record
    )
    (root / "docs" / "ps4" / "release_signoff.md").write_text(signoff, encoding="utf-8", newline="\n")

    # passing device run directory fixture (used when PASS rows claim evidence)
    run_dir = base / "run"
    if pass_run or partial_pass:
        (run_dir / "logs").mkdir(parents=True, exist_ok=True)
        telemetry = run_dir / "logs" / "telemetry.log"
        telemetry.write_text(
            "2026-12-30T00:00:00Z [INFO] boot: fixture line\n", encoding="utf-8", newline="\n")
        files = [{"path": "logs/telemetry.log", "bytes": telemetry.stat().st_size,
                  "sha256": sha256_file(telemetry)}]
        if bad_manifest_path:
            files.append({"path": "../outside.txt", "bytes": 1, "sha256": "0" * 64})
        manifest = {
            "schema": DEVICE_MANIFEST_SCHEMA,
            "generated_at": "2026-12-30T00:00:00Z",
            "run_id": "selftest-run",
            "note": "synthetic selftest fixture",
            "root_name": "run",
            "file_count": len(files),
            "total_bytes": sum(f["bytes"] for f in files),
            "files": files,
        }
        mpath = run_dir / "evidence_manifest.json"
        write_json(mpath, manifest)
        subsystems = {name: {"status": "pass"} for name in DEVICE_SUBSYSTEMS}
        record_json = {
            "schema": RUN_SCHEMA,
            "run_id": "selftest-run",
            "host": "fixture",
            "created_at": "2026-12-30T00:00:00Z",
            "evaluated_at": "2026-12-30T00:00:00Z",
            "full_startup": True,
            "overall": "pass",
            "summary": {"pass": 10, "fail": 0, "pending": 0, "total": 10},
            "manifest": {"status": "ok", "checked": len(files), "missing": 0,
                         "mismatched": 0, "extra": 0, "sha256": sha256_file(mpath)},
            "telemetry_file": "logs/telemetry.log",
            "subsystems": subsystems,
            "notes": "synthetic selftest fixture",
        }
        write_json(run_dir / "run_record.json", record_json)

    # evidence bundle
    evidence_files = []
    components = []
    for cid in REQUIRED_COMPONENT_IDS:
        if omit_component and cid == REQUIRED_COMPONENT_IDS[-1]:
            continue
        rel = f"components/{cid}.json"
        status = "FAIL" if (failing_component and cid == "no_placeholder") else "PASS"
        body = {"id": cid, "status": status, "summary": "selftest fixture",
                "blockers": [f"[{cid}] synthetic failure"] if status == "FAIL" else [],
                "evidence": [rel]}
        cpath = ev / rel
        cpath.parent.mkdir(parents=True, exist_ok=True)
        write_json(cpath, body)
        components.append({
            "id": cid, "status": status, "summary": "selftest fixture",
            "blockers": [f"[{cid}] synthetic failure"] if status == "FAIL" else [],
            "evidence": [{"path": rel, "sha256": sha256_file(cpath)}],
        })
        evidence_files.append({"path": rel, "bytes": cpath.stat().st_size,
                               "sha256": sha256_file(cpath)})
    comp_doc = {"schema": COMPONENTS_SCHEMA, "generated_utc": "2026-12-30T00:00:00Z",
                "components": components}
    if with_anchor:
        comp_doc["evidence_files"] = evidence_files
    write_json(ev / "components.json", comp_doc)
    if with_anchor:
        # separate manifest anchor (exercises evidence_manifest.json verification)
        m = {
            "schema": EVIDENCE_MANIFEST_SCHEMA,
            "generated_at": "2026-12-30T00:00:00Z",
            "file_count": len(evidence_files),
            "files": evidence_files,
        }
        write_json(ev / "evidence_manifest.json", m)
    if tamper_evidence:
        target = ev / "components" / REQUIRED_COMPONENT_IDS[0] / ".json"
        p = ev / "components" / f"{REQUIRED_COMPONENT_IDS[0]}.json"
        p.write_text(p.read_text(encoding="utf-8") + " ", encoding="utf-8")
    return root, ev, (run_dir if (pass_run or partial_pass) else None)


def selftest() -> int:
    checks = []
    with tempfile.TemporaryDirectory(prefix="p85_release_gate_selftest_") as td:
        base = Path(td)

        def run_case(name, fixture, expect_exit, expect_status, run_dir_override="auto",
                     evidence_override=None):
            root, ev, run_dir = fixture
            rd = run_dir if run_dir_override == "auto" else run_dir_override
            v = evaluate(root, evidence_override if evidence_override is not None else ev,
                         run_dir=rd)
            ok = v["verdict"]["exit_code"] == expect_exit and v["verdict"]["status"] == expect_status
            checks.append({"name": name, "ok": ok,
                           "got": f"{v['verdict']['status']}/{v['verdict']['exit_code']}",
                           "expected": f"{expect_status}/{expect_exit}"})
            return v

        # 1. missing evidence dir
        f = _make_fixture(base / "c1", with_anchor=False)
        root, _, _ = f
        run_case("missing_evidence_dir", f, 2, "BLOCKED",
                 evidence_override=base / "c1" / "does_not_exist")

        # 2. host-passing + 12 PENDING -> PENDING_CONSOLE exit 3
        run_case("host_pass_12_pending", _make_fixture(base / "c2"), 3, "PENDING_CONSOLE")

        # 3. tampered evidence file -> BLOCKED
        run_case("tampered_evidence_sha", _make_fixture(base / "c3", tamper_evidence=True), 2, "BLOCKED")

        # 4. fabricated PASS row without verified run dir -> BLOCKED
        run_case("fabricated_pass_no_run", _make_fixture(base / "c4", table_status="PASS",
                                                         complete_record=True), 2, "BLOCKED")

        # 5. 12 verified PASS + complete record -> RELEASE_READY exit 0
        v5 = run_case("release_ready_fixture",
                      _make_fixture(base / "c5", table_status="PASS", complete_record=True,
                                    pass_run=True), 0, "RELEASE_READY")

        # 6. 12 PASS with verified run but incomplete record -> BLOCKED
        run_case("pass_incomplete_record",
                 _make_fixture(base / "c6", table_status="PASS", complete_record=False,
                               pass_run=True), 2, "BLOCKED")

        # 7. manifest path traversal in run dir -> BLOCKED
        run_case("run_manifest_traversal",
                 _make_fixture(base / "c7", table_status="PASS", complete_record=True,
                               pass_run=True, bad_manifest_path=True), 2, "BLOCKED")

        # 8. missing required component -> BLOCKED
        run_case("missing_component", _make_fixture(base / "c8", omit_component=True), 2, "BLOCKED")

        # 9. failing host component -> BLOCKED
        run_case("failing_component", _make_fixture(base / "c9", failing_component=True), 2, "BLOCKED")

        # 10. no hash anchor -> BLOCKED (fail closed)
        run_case("no_hash_anchor", _make_fixture(base / "c10", with_anchor=False), 2, "BLOCKED")

        # 11. FAIL row -> BLOCKED
        run_case("fail_row", _make_fixture(base / "c11", table_status="FAIL"), 2, "BLOCKED")

        # 12. partial verified PASS + remaining PENDING -> PENDING_CONSOLE exit 3
        run_case("partial_pass_pending", _make_fixture(base / "c12", partial_pass=True), 3,
                 "PENDING_CONSOLE")

        # 13. tampered component evidence_sha256 (second anchor) inside components.json
        f13 = _make_fixture(base / "c13")
        cpath = f13[1] / "components.json"
        doc = json.loads(cpath.read_text(encoding="utf-8"))
        doc["components"][0]["evidence"][0]["sha256"] = "0" * 64
        cpath.write_text(json.dumps(doc, indent=2), encoding="utf-8")
        # manifest now also mismatch; still BLOCKED
        run_case("tampered_components_sha", f13, 2, "BLOCKED")

        # 14. evidence manifest extra file does not break host baseline (extras allowed)
        f14 = _make_fixture(base / "c14")
        (f14[1] / "README.txt").write_text("extra note", encoding="utf-8")
        run_case("extra_evidence_file_allowed", f14, 3, "PENDING_CONSOLE")

    passed = sum(1 for c in checks if c["ok"])
    for c in checks:
        print(f"{'PASS' if c['ok'] else 'FAIL'} {c['name']} got={c['got']} expected={c['expected']}")
    print(f"SELFTEST {passed}/{len(checks)} checks passed")
    return 0 if passed == len(checks) else 1


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv=None) -> int:
    default_root = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser(
        description="p85 final wave-5 release gate orchestrator (fail-closed)")
    parser.add_argument("--root", default=str(default_root),
                        help="repository root (default: two levels above tools/ps4/release_gate)")
    parser.add_argument("--evidence-dir", default=None,
                        help="host evidence bundle directory (default: <root>/analysis/release_gate/final)")
    parser.add_argument("--json-out", default=None, help="write verdict JSON to this path")
    parser.add_argument("--artifact-dir", default=None,
                        help="optional final p30 release artifacts directory to record/verify")
    parser.add_argument("--bundle-dir", default=None,
                        help="optional bundle-v2 reference metadata directory to record/verify")
    parser.add_argument("--run-dir", default=None,
                        help="device evidence run directory backing any PASS rows")
    parser.add_argument("--tree-label", default="", help="optional label recorded in tree.label")
    parser.add_argument("--selftest", action="store_true",
                        help="run built-in adversarial fixture selftests and exit")
    parser.add_argument("--quiet", action="store_true", help="suppress human summary")
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()

    root = Path(args.root)
    evidence_dir = Path(args.evidence_dir) if args.evidence_dir else root / "analysis" / "release_gate" / "final"
    verdict_obj = evaluate(
        root, evidence_dir,
        artifact_dir=args.artifact_dir, bundle_dir=args.bundle_dir,
        run_dir=args.run_dir, tree_label=args.tree_label,
    )
    if args.json_out:
        write_json(Path(args.json_out), verdict_obj)
    if not args.quiet:
        v = verdict_obj["verdict"]
        cg = verdict_obj["console_gates"]
        print(f"RELEASE GATE VERDICT: {v['status']} (exit {v['exit_code']})")
        print(f"  release_ready={v['release_ready']} host_checks_passed={v['host_checks_passed']}")
        print(f"  console gates: pass={cg['gates_pass']} pending={cg['gates_pending']} "
              f"fail={cg['gates_fail']} record_complete={cg['record_complete']} "
              f"run_dir_verified={cg['run_dir_verified']}")
        for comp in verdict_obj["components"]:
            print(f"  component {comp['id']}: {comp['status']} - {comp['summary']}")
        if v["blockers"]:
            print(f"  blockers ({len(v['blockers'])}):")
            for b in v["blockers"]:
                print(f"    - {b}")
        if v["console_pending"]:
            print(f"  console_pending: {', '.join(v['console_pending'])}")
        if v["advisories"]:
            print(f"  advisories ({len(v['advisories'])}):")
            for a in v["advisories"]:
                print(f"    - {a}")
    return int(verdict_obj["verdict"]["exit_code"])


if __name__ == "__main__":
    sys.exit(main())
