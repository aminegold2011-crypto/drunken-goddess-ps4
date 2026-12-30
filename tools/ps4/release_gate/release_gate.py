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
    "Artifact IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg SHA-256",
    "Artifact drunken_goddess.elf SHA-256 (if used)",
    "Evidence manifest SHA-256",
    "Startup profile",
    "device_run.py evaluate overall",
    "device_run.py signoff --strict",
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


def _is_placeholder_cell(value: str) -> bool:
    clean = _strip_md(str(value)).strip()
    low = clean.lower()
    if not clean or clean in ("-", "—", "–", "--"):
        return True
    if clean.startswith("<") or "<...>" in clean:
        return True
    return low in ("pending", "todo", "tbd", "n/a", "na", "placeholder")


def _is_sha256_text(value: str) -> bool:
    return re.match(r"^[0-9a-fA-F]{64}$", _strip_md(str(value)).strip()) is not None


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
        "record_invalid_fields": [],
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
                    "verified_ref": cells[4].strip() if len(cells) >= 5 else "",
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
        if row["status"] == "PASS" and _is_placeholder_cell(row.get("verified_ref", "")):
            errors.append(
                f"gate {row['number']} ({row['key']}) is PASS but its "
                "'Verified run / manifest SHA-256' column is empty/placeholder"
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
                key = _strip_md(cells[0]).strip() if cells else ""
                if len(cells) >= 2 and key and key.lower() not in ("field", "---") \
                        and not re.match(r"^[\s:\-]+$", key):
                    fields[key] = cells[1]
            idx += 1
        placeholders = []
        for field, value in fields.items():
            if _is_placeholder_cell(value):
                placeholders.append(field)
        invalid_fields = []
        for field in RECORD_FIELD_EXPECTED:
            if field not in fields or field in placeholders:
                continue
            value = _strip_md(fields[field]).strip()
            if field == "Artifact IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg SHA-256":
                if not _is_sha256_text(value):
                    invalid_fields.append(field)
            elif field == "Artifact drunken_goddess.elf SHA-256 (if used)":
                if not _is_sha256_text(value) and not re.match(r"^(n/a|not used)\b", value, re.I):
                    invalid_fields.append(field)
            elif field == "Evidence manifest SHA-256":
                if not _is_sha256_text(value):
                    invalid_fields.append(field)
            elif field == "Startup profile":
                if "full-startup" not in value.lower().replace("_", "-"):
                    invalid_fields.append(field)
            elif field == "device_run.py evaluate overall":
                if "pass" not in value.lower():
                    invalid_fields.append(field)
            elif field == "device_run.py signoff --strict":
                if not re.search(r"(exit\s*0\b|^0\b)", value, re.I):
                    invalid_fields.append(field)
        result["record_fields"] = fields
        result["record_placeholder_fields"] = placeholders
        result["record_invalid_fields"] = invalid_fields
        missing_fields = [f for f in RECORD_FIELD_EXPECTED if f not in fields]
        result["record_complete"] = (
            bool(fields) and not placeholders and not missing_fields and not invalid_fields
        )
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
    if ver["checked"] <= 0:
        res["errors"].append("evidence manifest lists no verifiable evidence files (0 checked)")
    manifest_run_id = str(manifest.get("run_id") or "")
    if not manifest_run_id:
        res["errors"].append("evidence manifest run_id is missing")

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
    if not res["run_id"]:
        res["errors"].append("run_record run_id is missing")
    if manifest_run_id and res["run_id"] and manifest_run_id != res["run_id"]:
        res["errors"].append(
            f"manifest run_id {manifest_run_id!r} != run_record run_id {res['run_id']!r}"
        )
    summary = record.get("summary") if isinstance(record.get("summary"), dict) else {}
    res["summary"] = summary
    if record.get("overall") != "pass":
        res["errors"].append(f"run_record overall is {record.get('overall')!r}, not 'pass'")
    expected_total = len(DEVICE_SUBSYSTEMS)
    if summary.get("pass") != expected_total:
        res["errors"].append(f"run_record pass count is {summary.get('pass')!r}, expected {expected_total}")
    if summary.get("fail") != 0 or summary.get("pending") != 0:
        res["errors"].append("run_record has failing or pending subsystems")
    if summary.get("total") != expected_total:
        res["errors"].append(
            f"run_record summary total is {summary.get('total')!r}, expected {expected_total}"
        )
    if record.get("full_startup") is not True:
        res["errors"].append("run_record full_startup is not true")
    subsystems = record.get("subsystems") if isinstance(record.get("subsystems"), dict) else {}
    extra_subsystems = sorted(set(subsystems) - set(DEVICE_SUBSYSTEMS))
    if extra_subsystems:
        res["errors"].append("run_record has unexpected subsystem(s): " + ", ".join(extra_subsystems))
    for name in DEVICE_SUBSYSTEMS:
        entry = subsystems.get(name)
        if not isinstance(entry, dict) or entry.get("status") != "pass":
            res["errors"].append(f"subsystem {name} is not pass in run_record")
    manifest_rec = record.get("manifest") if isinstance(record.get("manifest"), dict) else {}
    if manifest_rec.get("status") != "ok":
        res["errors"].append("run_record manifest status is not ok")
    rec_manifest_sha = manifest_rec.get("sha256")
    if not isinstance(rec_manifest_sha, str) or not re.match(r"^[0-9a-fA-F]{64}$", rec_manifest_sha):
        res["errors"].append("run_record manifest sha256 is missing or not a 64-hex SHA-256")
    elif rec_manifest_sha.lower() != (res["manifest_sha256"] or "").lower():
        res["errors"].append("run_record manifest sha256 does not match evidence_manifest.json")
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
        entries = []
        if isinstance(ev_files, dict):
            for rel, sha in ev_files.items():
                entries.append({"path": rel, "sha256": sha})
        elif isinstance(ev_files, list):
            entries = ev_files
        else:
            errors.append("components.json evidence_files must be a list or mapping")
        if isinstance(ev_files, (list, dict)):
            if not entries:
                errors.append("components.json evidence_files is empty (no hashed files)")
            else:
                out["anchored"] = True
                ver = verify_file_list(evidence_dir, entries, reject_extra=False)
                out["verified_files"].update(ver["hashes"])
                for e in ver["errors"]:
                    errors.append("evidence_files: " + e)

    # Anchor 2: separate evidence_manifest.json in evidence dir
    manifest_path = evidence_dir / "evidence_manifest.json"
    if manifest_path.is_file():
        out["manifest_sha256"] = sha256_file(manifest_path)
        mdata, err = load_json(manifest_path)
        if err:
            errors.append(f"evidence_manifest.json: {err}")
        elif isinstance(mdata, dict):
            schema_ok = mdata.get("schema") == EVIDENCE_MANIFEST_SCHEMA
            if not schema_ok:
                errors.append(
                    f"evidence_manifest.json schema must be {EVIDENCE_MANIFEST_SCHEMA}"
                )
            files = mdata.get("files")
            if isinstance(files, list):
                entries = files
            elif isinstance(files, dict):
                entries = [{"path": k, "sha256": v} for k, v in files.items()]
            else:
                entries = None
            if entries is None:
                errors.append("evidence_manifest.json has no files list/mapping")
            elif not entries:
                errors.append("evidence_manifest.json has no files (empty hash anchor)")
            else:
                if schema_ok:
                    out["anchored"] = True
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
    elif not out["verified_files"]:
        errors.append("hash anchor verified zero files; fail-closed")

    # Normalise components and validate every evidence path + optional sha256.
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
            sha_expected = None
            if isinstance(item, str):
                rel = item
            elif isinstance(item, dict) and isinstance(item.get("path"), str):
                rel = item["path"]
                sha_expected = item.get("sha256")
            else:
                errors.append(f"component {cid} has malformed evidence entry")
                continue
            paths.append(rel)
            target = contained_path(evidence_dir, rel)
            if target is None or not target.is_file():
                errors.append(f"component {cid} evidence missing/unsafe: {rel}")
                continue
            actual = sha256_file(target)
            if sha_expected is not None:
                if not isinstance(sha_expected, str) or actual != sha_expected.lower():
                    errors.append(
                        f"component {cid} evidence sha256 mismatch for {rel}: "
                        f"expected {sha_expected}, actual {actual}")
            if rel not in out["verified_files"]:
                errors.append(f"component {cid} evidence path not covered by hash anchor: {rel}")
        sha_map = comp.get("evidence_sha256")
        if isinstance(sha_map, dict):
            for rel, expected in sha_map.items():
                target = contained_path(evidence_dir, rel)
                if target is None or not target.is_file():
                    errors.append(f"component {cid} evidence missing/unsafe: {rel}")
                else:
                    actual = sha256_file(target)
                    if not isinstance(expected, str) or actual != expected.lower():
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
            f"(placeholder/missing/invalid fields: {signoff.get('record_placeholder_fields') or signoff.get('record_missing_fields') or signoff.get('record_invalid_fields')})"
        )
    if gates_pass == 12 and not run_check["ok"] and not truth_errors:
        truth_errors.append("all 12 gates PASS without a verified device run directory")
    if run_check["ok"] and gates_pending > 0:
        advisories.append(
            f"verified passing run-dir present but {gates_pending} sign-off row(s) remain PENDING"
        )

    # --- cross-check PASS claims against the verified run directory
    if gates_pass > 0 and run_check["ok"]:
        verified_manifest_sha = (run_check.get("manifest_sha256") or "").lower()
        verified_run_id = str(run_check.get("run_id") or "")
        rec_fields = signoff.get("record_fields") or {}
        if verified_manifest_sha:
            for row in rows:
                if row["status"] != "PASS":
                    continue
                ref_raw = row.get("verified_ref", "")
                ref_clean = _strip_md(ref_raw).strip()
                if _is_placeholder_cell(ref_clean) or verified_manifest_sha not in ref_clean.lower():
                    truth_errors.append(
                        f"gate {row['number']} ({row['key']}) is PASS but its "
                        "'Verified run / manifest SHA-256' column does not contain the "
                        f"verified manifest SHA-256 {verified_manifest_sha}"
                    )
        rec_manifest = _strip_md(rec_fields.get("Evidence manifest SHA-256", "")).strip()
        if rec_manifest and not _is_placeholder_cell(rec_manifest):
            if verified_manifest_sha and rec_manifest.lower() != verified_manifest_sha:
                truth_errors.append(
                    "sign-off record 'Evidence manifest SHA-256' does not match the "
                    f"verified run evidence_manifest.json SHA-256 ({verified_manifest_sha})"
                )
        rec_run_id = _strip_md(rec_fields.get("Run ID", "")).strip()
        if rec_run_id and not _is_placeholder_cell(rec_run_id):
            if verified_run_id and rec_run_id != verified_run_id:
                truth_errors.append(
                    "sign-off record 'Run ID' does not match the verified run_record.json "
                    f"run_id ({verified_run_id})"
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

    # passing device run directory fixture (used when PASS rows claim evidence)
    run_dir = base / "run"
    manifest_sha = "c" * 64
    run_id = "selftest-run"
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
            "run_id": run_id,
            "note": "synthetic selftest fixture",
            "root_name": "run",
            "file_count": len(files),
            "total_bytes": sum(f["bytes"] for f in files),
            "files": files,
        }
        mpath = run_dir / "evidence_manifest.json"
        write_json(mpath, manifest)
        manifest_sha = sha256_file(mpath)
        subsystems = {name: {"status": "pass"} for name in DEVICE_SUBSYSTEMS}
        record_json = {
            "schema": RUN_SCHEMA,
            "run_id": run_id,
            "host": "fixture",
            "created_at": "2026-12-30T00:00:00Z",
            "evaluated_at": "2026-12-30T00:00:00Z",
            "full_startup": True,
            "overall": "pass",
            "summary": {"pass": 10, "fail": 0, "pending": 0, "total": 10},
            "manifest": {"status": "ok", "checked": len(files), "missing": 0,
                         "mismatched": 0, "extra": 0, "sha256": manifest_sha},
            "telemetry_file": "logs/telemetry.log",
            "subsystems": subsystems,
            "notes": "synthetic selftest fixture",
        }
        write_json(run_dir / "run_record.json", record_json)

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
        verified_ref = manifest_sha if st == "PASS" else "-"
        rows.append(f"| {i + 1} | Gate {i + 1} (`{key}`) | {st} | x | {verified_ref} |")
    if complete_record:
        complete_values = {
            "Run ID": run_id,
            "Date (UTC)": "2026-12-30T00:00:00Z",
            "Console model / firmware": "CUH-1215A / FW 11.00",
            "GoldHEN build / exploit entry": "GoldHEN 2.4b18.2",
            "Artifact IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg SHA-256": "a" * 64,
            "Artifact drunken_goddess.elf SHA-256 (if used)": "b" * 64,
            "Evidence manifest SHA-256": manifest_sha,
            "Startup profile": "full-startup",
            "device_run.py evaluate overall": "PASS (exit 0)",
            "device_run.py signoff --strict": "exit 0",
            "Open risks / follow-ups": "none",
            "Signed off by": "selftest operator",
        }
        record = """
## Hardware release sign-off record (fill on completion)

| Field | Value |
| --- | --- |
""" + "\n".join(f"| {f} | {complete_values[f]} |" for f in RECORD_FIELD_EXPECTED) + """

## Change log

| Date | Task | Change |
| --- | --- | --- |
| 2026-12-30 | p85 | selftest fixture |
"""
    else:
        record = """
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

        def _rewrite_signoff(fixture, transform):
            root = fixture[0]
            p = root / "docs" / "ps4" / "release_signoff.md"
            p.write_text(transform(p.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")

        def _replace_record_field(text, field, value):
            out = []
            for line in text.splitlines():
                if line.startswith(f"| {field} | "):
                    out.append(f"| {field} | {value} |")
                else:
                    out.append(line)
            return "\n".join(out) + "\n"

        # 15. empty components.json evidence_files anchor -> BLOCKED
        f15 = _make_fixture(base / "c15")
        doc = json.loads((f15[1] / "components.json").read_text(encoding="utf-8"))
        doc["evidence_files"] = []
        write_json(f15[1] / "components.json", doc)
        (f15[1] / "evidence_manifest.json").unlink()
        run_case("empty_components_evidence_files", f15, 2, "BLOCKED")

        # 16. empty evidence_manifest.json anchor -> BLOCKED
        f16 = _make_fixture(base / "c16")
        doc = json.loads((f16[1] / "components.json").read_text(encoding="utf-8"))
        doc.pop("evidence_files", None)
        write_json(f16[1] / "components.json", doc)
        write_json(f16[1] / "evidence_manifest.json", {
            "schema": EVIDENCE_MANIFEST_SCHEMA,
            "generated_at": "2026-12-30T00:00:00Z",
            "file_count": 0,
            "files": [],
        })
        run_case("empty_evidence_manifest_anchor", f16, 2, "BLOCKED")

        # 17. zero-file device run dir with matching hand-written record -> BLOCKED
        f17 = _make_fixture(base / "c17", table_status="PASS", complete_record=True,
                            pass_run=False)
        root17, ev17, _ = f17
        zero_run = base / "c17" / "zero_run"
        zero_run.mkdir(parents=True, exist_ok=True)
        zero_manifest = {
            "schema": DEVICE_MANIFEST_SCHEMA,
            "generated_at": "2026-12-30T00:00:00Z",
            "run_id": "selftest-run",
            "note": "zero-file fixture",
            "root_name": "zero_run",
            "file_count": 0,
            "total_bytes": 0,
            "files": [],
        }
        write_json(zero_run / "evidence_manifest.json", zero_manifest)
        zero_sha = sha256_file(zero_run / "evidence_manifest.json")
        write_json(zero_run / "run_record.json", {
            "schema": RUN_SCHEMA,
            "run_id": "selftest-run",
            "host": "fixture",
            "created_at": "2026-12-30T00:00:00Z",
            "evaluated_at": "2026-12-30T00:00:00Z",
            "full_startup": True,
            "overall": "pass",
            "summary": {"pass": 10, "fail": 0, "pending": 0, "total": 10},
            "manifest": {"status": "ok", "checked": 0, "missing": 0,
                         "mismatched": 0, "extra": 0, "sha256": zero_sha},
            "subsystems": {name: {"status": "pass"} for name in DEVICE_SUBSYSTEMS},
        })
        _rewrite_signoff(f17, lambda t: t.replace("c" * 64, zero_sha))
        v17 = run_case("zero_file_device_run", f17, 2, "BLOCKED",
                       run_dir_override=zero_run)
        checks.append({
            "name": "zero_file_device_run_run_dir_unverified",
            "ok": v17["console_gates"]["run_dir_verified"] is False,
            "got": str(v17["console_gates"]["run_dir_verified"]),
            "expected": "False",
        })

        # 18. complete record missing the 4 canonical pkg/elf/evaluate/signoff fields -> BLOCKED
        f18 = _make_fixture(base / "c18", table_status="PASS", complete_record=True,
                            pass_run=True)
        drop_fields = (
            "Artifact IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg SHA-256",
            "Artifact drunken_goddess.elf SHA-256 (if used)",
            "device_run.py evaluate overall",
            "device_run.py signoff --strict",
        )
        _rewrite_signoff(
            f18,
            lambda t: "\n".join(
                line for line in t.splitlines()
                if not any(line.startswith(f"| {field} | ") for field in drop_fields)
            ) + "\n",
        )
        run_case("record_missing_canonical_fields", f18, 2, "BLOCKED")

        # 19. record Evidence manifest SHA-256 mismatch -> BLOCKED
        f19 = _make_fixture(base / "c19", table_status="PASS", complete_record=True,
                            pass_run=True)
        _rewrite_signoff(f19, lambda t: _replace_record_field(
            t, "Evidence manifest SHA-256", "f" * 64))
        run_case("record_manifest_sha_mismatch", f19, 2, "BLOCKED")

        # 20. record Run ID mismatch -> BLOCKED
        f20 = _make_fixture(base / "c20", table_status="PASS", complete_record=True,
                            pass_run=True)
        _rewrite_signoff(f20, lambda t: _replace_record_field(t, "Run ID", "other-run"))
        run_case("record_run_id_mismatch", f20, 2, "BLOCKED")

        # 21. PASS row with '-' in verified run/manifest SHA column -> BLOCKED
        f21 = _make_fixture(base / "c21", table_status="PASS", complete_record=True,
                            pass_run=True)

        def _clear_first_row_ref(text):
            lines = text.splitlines()
            for i, line in enumerate(lines):
                if line.startswith("| 1 | "):
                    cells = line.strip().strip("|").split("|")
                    cells[-1] = " - "
                    lines[i] = "|" + "|".join(cells) + "|"
                    break
            return "\n".join(lines) + "\n"

        _rewrite_signoff(f21, _clear_first_row_ref)
        run_case("pass_row_without_manifest_sha", f21, 2, "BLOCKED")

        # 22. extra non-canonical subsystem in run_record -> BLOCKED
        f22 = _make_fixture(base / "c22", table_status="PASS", complete_record=True,
                            pass_run=True)
        run_dir22 = f22[2]
        rec22 = json.loads((run_dir22 / "run_record.json").read_text(encoding="utf-8"))
        rec22["subsystems"]["rogue_gate"] = {"status": "fail"}
        write_json(run_dir22 / "run_record.json", rec22)
        run_case("run_record_extra_subsystem", f22, 2, "BLOCKED")

        # 23. run_record summary.total mismatch -> BLOCKED
        f23 = _make_fixture(base / "c23", table_status="PASS", complete_record=True,
                            pass_run=True)
        run_dir23 = f23[2]
        rec23 = json.loads((run_dir23 / "run_record.json").read_text(encoding="utf-8"))
        rec23["summary"]["total"] = 99
        write_json(run_dir23 / "run_record.json", rec23)
        run_case("run_record_summary_total_mismatch", f23, 2, "BLOCKED")

        # 24. manifest.run_id != run_record.run_id with otherwise matching hashes -> BLOCKED
        f24 = _make_fixture(base / "c24", table_status="PASS", complete_record=True,
                            pass_run=True)
        run_dir24 = f24[2]
        old_sha = sha256_file(run_dir24 / "evidence_manifest.json")
        man24 = json.loads((run_dir24 / "evidence_manifest.json").read_text(encoding="utf-8"))
        man24["run_id"] = "other-manifest-run"
        write_json(run_dir24 / "evidence_manifest.json", man24)
        new_sha = sha256_file(run_dir24 / "evidence_manifest.json")
        rec24 = json.loads((run_dir24 / "run_record.json").read_text(encoding="utf-8"))
        rec24["manifest"]["sha256"] = new_sha
        write_json(run_dir24 / "run_record.json", rec24)
        _rewrite_signoff(f24, lambda t: t.replace(old_sha, new_sha))
        run_case("manifest_run_id_mismatch", f24, 2, "BLOCKED")

        # 25. component evidence ghost path not covered by anchor -> BLOCKED
        f25 = _make_fixture(base / "c25")
        doc = json.loads((f25[1] / "components.json").read_text(encoding="utf-8"))
        doc["components"][0]["evidence"] = ["components/ghost.json"]
        write_json(f25[1] / "components.json", doc)
        run_case("component_evidence_ghost_path", f25, 2, "BLOCKED")

        # 26. evidence_manifest wrong schema -> BLOCKED
        f26 = _make_fixture(base / "c26")
        man26 = json.loads((f26[1] / "evidence_manifest.json").read_text(encoding="utf-8"))
        man26["schema"] = "wrong.schema/1"
        write_json(f26[1] / "evidence_manifest.json", man26)
        run_case("evidence_manifest_wrong_schema", f26, 2, "BLOCKED")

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
