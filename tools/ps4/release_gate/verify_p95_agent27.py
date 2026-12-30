#!/usr/bin/env python3
"""Independent post-run verifier for the p95 final release-gate bundle/verdict.

Agent-27 helper slice on p95 (final release-gate rerun & truthful signoff
refresh).  This tool is *additive* and never modifies the owner gate or its
evidence; it independently re-checks the final gate artefacts fail-closed:

* evidence bundle (``analysis/release_gate/final``): manifest schema,
  ``file_count``, every entry's bytes + SHA-256, path hygiene (relative, no
  ``..``, no drive/absolute paths), no unlisted files, ``components.json``
  schema, canonical 13 required component ids, evidence anchor coverage and
  pinned hashes.
* verdict JSON (``analysis/release_gate/final_verdict.json``): schema, tree
  clean-state and head ancestry, sign-off document SHA-256, component rows
  agree byte-for-byte (status/summary/blockers/evidence paths) with
  ``components.json``, ``evidence_integrity`` hashes match the real files,
  console gate rows agree with an independent parse of
  ``docs/ps4/release_signoff.md``, blockers equal the derived non-PASS
  component blockers, and the final status/exit code/release_ready/
  host_checks_passed fields are re-derived from the documented fail-closed
  rules.  ``RELEASE_READY`` (exit 0) is accepted *only* when every component
  passes, all 12 gates are PASS with a verified run directory, the sign-off
  record is complete, and there are zero blockers; otherwise the verdict must
  truthfully be ``PENDING_CONSOLE`` (exit 3) or ``BLOCKED`` (exit 2) with
  matching blockers.  No hardware PASS is ever inferred from offline data.
* optional ``--fresh-verdict``: a fresh gate rerun JSON must equal the
  committed verdict after removing only ``generated_utc`` and the
  rerun-dependent ``tree`` fields (head/branch/label).
* optional ``--require-blocker-closure``: fail if any of the 15 prior p85
  blockers is still present in the verdict (used only for a final
  release-ready claim; default report mode records the count instead).

Exit codes: 0 all checks pass, 1 verification failure, 2 usage/internal error.
``--selftest`` runs tests/ps4/test_verify_p95_agent27.py (positive fixtures
blocked/pending/ready plus tamper/forgery negative controls).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_MANIFEST = "dgps4.p85.evidence-manifest.v1"
SCHEMA_COMPONENTS = "dgps4.p85.release-gate-components.v1"
SCHEMA_VERDICT = "dgps4.p85.release-gate-verdict.v1"
SCHEMA_OUT = "dgps4.p95.verify-bundle-agent27.v1"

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
ALL_COMPONENT_IDS = ["evidence_integrity"] + REQUIRED_COMPONENT_IDS
COMPONENT_STATUSES = {"PASS", "FAIL", "BLOCKED", "PENDING", "MISSING"}
GATE_KEYS = [
    "boot", "gnm_firstlight", "ui_2d", "audio", "video", "pad", "saves",
    "telemetry_fatal", "console_commands", "cleanup", "evidence_manifest",
    "workflow_evaluation",
]
# docs/ps4/release_signoff.md uses the historical key "evaluation" for gate 12.
DOC_KEY_ALIASES = {"evaluation": "workflow_evaluation"}
RECORD_FIELDS = [
    "Run ID", "Date (UTC)", "Console model / firmware",
    "GoldHEN build / exploit entry",
    "Artifact IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg SHA-256",
    "Artifact drunken_goddess.elf SHA-256 (if used)",
    "Evidence manifest SHA-256", "Startup profile",
    "device_run.py evaluate overall", "device_run.py signoff --strict",
    "Open risks / follow-ups", "Signed off by",
]
HEX64 = re.compile(r"^[0-9a-f]{64}$")
GATE_ROW_RE = re.compile(
    r"^\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*(PASS|PENDING|FAIL|UNKNOWN)\s*\|([^|]*)\|([^|]*)\|\s*$"
)
KEY_RE = re.compile(r"\(`([^`]+)`\)")
RECORD_ROW_RE = re.compile(r"^\|\s*([^|]+?)\s*\|\s*([^|]*?)\s*\|\s*$")


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _is_hex64(value: Any) -> bool:
    return isinstance(value, str) and bool(HEX64.match(value))


def _is_placeholder(value: str) -> bool:
    v = value.strip().strip("`").strip()
    if not v:
        return True
    if v in {"-", "n/a", "<n/a>"}:
        return True
    if v.startswith("<") and v.endswith(">"):
        return True
    if "<" in v and ">" in v:
        return True
    return False


def _safe_rel(rel: Any) -> bool:
    """Relative, contained path with no traversal / absolute / drive prefix."""
    if not isinstance(rel, str) or not rel or rel != rel.strip():
        return False
    if rel.startswith(("/", "\\")):
        return False
    if ":" in rel:
        return False
    norm = rel.replace("\\", "/")
    parts = norm.split("/")
    if any(p in ("", ".", "..") for p in parts):
        return False
    return True


def _contained(base: Path, rel: str) -> Path | None:
    if not _safe_rel(rel):
        return None
    target = (base / rel.replace("\\", "/")).resolve()
    base_res = base.resolve()
    try:
        target.relative_to(base_res)
    except ValueError:
        return None
    return target


def _norm_rel(rel: str) -> str:
    return rel.replace("\\", "/")


def _parse_signoff_doc(text: str) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    truth_errors: list[str] = []
    for line in text.splitlines():
        m = GATE_ROW_RE.match(line.rstrip())
        if not m:
            continue
        number = int(m.group(1))
        label = m.group(2).strip()
        status = m.group(3)
        verified_cell = m.group(5).strip()
        km = KEY_RE.search(label)
        key = km.group(1).strip() if km else ""
        key = DOC_KEY_ALIASES.get(key, key)
        if not key and 1 <= number <= len(GATE_KEYS):
            # Gates 11/12 in the canonical table omit the backticked key.
            key = GATE_KEYS[number - 1]
        rows.append({
            "number": number, "gate": label, "key": key,
            "status": status, "verified_cell": verified_cell,
        })
    keys = [r["key"] for r in rows]
    if len(rows) != 12:
        truth_errors.append(f"expected 12 gate rows in sign-off doc, found {len(rows)}")
    if keys != GATE_KEYS:
        truth_errors.append(f"sign-off gate keys/order mismatch: {keys}")

    record_fields: dict[str, str] = {}
    for line in text.splitlines():
        m = RECORD_ROW_RE.match(line.rstrip())
        if not m:
            continue
        name = m.group(1).strip().strip("`")
        value = m.group(2).strip()
        if name and name not in ("Field",) and not set(name) <= {"-", " ", ":"}:
            record_fields[name] = value
    # Normalise markdown backticks around field names.
    norm_fields = {k.replace("`", ""): v for k, v in record_fields.items()}
    elf_field = RECORD_FIELDS[5]

    def _field_placeholder(field: str) -> bool:
        val = norm_fields.get(field, "").strip().strip("`").strip()
        if field == elf_field and val.lower() in ("n/a", "not used"):
            return False
        return _is_placeholder(val)

    placeholder_fields = [f for f in RECORD_FIELDS if _field_placeholder(f)]
    missing_fields = [f for f in RECORD_FIELDS if f not in norm_fields]
    rec_ok = not placeholder_fields and not missing_fields
    if rec_ok:
        pkg = norm_fields.get(RECORD_FIELDS[4], "").strip().strip("`").lower()
        elf = norm_fields.get(RECORD_FIELDS[5], "").strip().strip("`").lower()
        man = norm_fields.get(RECORD_FIELDS[6], "").strip().strip("`").lower()
        if not _is_hex64(pkg):
            truth_errors.append("record PKG SHA-256 is not 64 hex")
            rec_ok = False
        if not (elf in ("n/a", "not used") or _is_hex64(elf)):
            truth_errors.append("record ELF SHA-256 is not 64 hex or n/a/not used")
            rec_ok = False
        if not _is_hex64(man):
            truth_errors.append("record evidence manifest SHA-256 is not 64 hex")
            rec_ok = False
        if norm_fields.get("Startup profile", "").strip().strip("`") != "full-startup":
            truth_errors.append("record startup profile is not full-startup")
            rec_ok = False
        if "pass" not in norm_fields.get("device_run.py evaluate overall", "").lower():
            truth_errors.append("record evaluate overall is not PASS")
            rec_ok = False
        strict_val = norm_fields.get("device_run.py signoff --strict", "").lower()
        if not ("exit 0" in strict_val or "exit=0" in strict_val or "exit_code 0" in strict_val):
            truth_errors.append("record signoff --strict is not exit 0")
            rec_ok = False
    counts = {
        "pass": sum(1 for r in rows if r["status"] == "PASS"),
        "pending": sum(1 for r in rows if r["status"] == "PENDING"),
        "fail": sum(1 for r in rows if r["status"] == "FAIL"),
    }
    return {
        "rows": rows,
        "counts": counts,
        "record_fields": norm_fields,
        "record_placeholder_fields": placeholder_fields,
        "record_missing_fields": missing_fields,
        "record_complete": bool(rec_ok),
        "truth_errors": truth_errors,
    }


def _normalise_evidence(entry: Any) -> tuple[str | None, str | None, str]:
    """Return (path, pinned_sha_or_None, error)."""
    if isinstance(entry, str):
        return entry, None, ""
    if isinstance(entry, dict):
        path = entry.get("path")
        sha = entry.get("sha256")
        if not isinstance(path, str):
            return None, None, "evidence entry missing string path"
        if sha is not None and not _is_hex64(sha):
            return None, None, f"evidence entry sha256 not 64 hex: {path}"
        return path, sha, ""
    return None, None, f"unsupported evidence entry type: {type(entry).__name__}"


def verify_bundle(root: Path, evidence_dir_rel: str, checks: list[dict[str, Any]]) -> dict[str, Any]:
    def check(cid: str, ok: bool, detail: Any) -> bool:
        checks.append({"id": cid, "ok": bool(ok), "detail": str(detail)})
        return bool(ok)

    ev_dir = root / evidence_dir_rel
    out: dict[str, Any] = {"dir_exists": ev_dir.is_dir(), "manifest": None, "components": None}
    if not check("bundle_dir_exists", ev_dir.is_dir(), ev_dir):
        return out
    manifest_path = ev_dir / "evidence_manifest.json"
    components_path = ev_dir / "components.json"
    if not check("bundle_manifest_exists", manifest_path.is_file(), manifest_path):
        return out
    if not check("bundle_components_exists", components_path.is_file(), components_path):
        return out

    try:
        manifest = load_json(manifest_path)
    except Exception as exc:  # noqa: BLE001
        check("manifest_json_parse", False, exc)
        return out
    out["manifest"] = manifest
    check("manifest_schema", manifest.get("schema") == SCHEMA_MANIFEST, manifest.get("schema"))
    files = manifest.get("files")
    list_ok = isinstance(files, list) and len(files) > 0
    check("manifest_files_nonempty", list_ok, len(files) if list_ok else "missing/empty")
    if not list_ok:
        return out
    check("manifest_file_count", manifest.get("file_count") == len(files),
          f"file_count={manifest.get('file_count')} len={len(files)}")

    listed: dict[str, dict[str, Any]] = {}
    all_ok = True
    for entry in files:
        if not isinstance(entry, dict):
            all_ok = check("manifest_entry_type", False, entry) and all_ok
            continue
        rel = entry.get("path")
        if not check(f"manifest_path_safe[{rel}]", _safe_rel(rel), rel):
            all_ok = False
            continue
        key = _norm_rel(rel)
        if key in listed:
            all_ok = check(f"manifest_duplicate_path[{key}]", False, key) and all_ok
            continue
        listed[key] = entry
        target = _contained(ev_dir, rel)
        if target is None or not target.is_file():
            all_ok = check(f"manifest_file_exists[{key}]", False, rel) and all_ok
            continue
        size = target.stat().st_size
        digest = sha256_file(target)
        ok_bytes = entry.get("bytes") == size
        ok_sha = isinstance(entry.get("sha256"), str) and entry.get("sha256").lower() == digest
        all_ok = check(f"manifest_bytes[{key}]", ok_bytes,
                       f"manifest={entry.get('bytes')} disk={size}") and all_ok
        all_ok = check(f"manifest_sha256[{key}]", ok_sha,
                       f"manifest={entry.get('sha256')} disk={digest}") and all_ok

    # No unlisted files except evidence_manifest.json itself.
    disk_files = sorted(
        _norm_rel(str(p.relative_to(ev_dir)))
        for p in ev_dir.rglob("*") if p.is_file()
    )
    extras = [f for f in disk_files if f != "evidence_manifest.json" and f not in listed]
    all_ok = check("manifest_no_unlisted_files", not extras, extras[:10]) and all_ok
    check("manifest_lists_components_json", "components.json" in listed, "components.json" in listed)

    try:
        components = load_json(components_path)
    except Exception as exc:  # noqa: BLE001
        check("components_json_parse", False, exc)
        return out
    out["components"] = components
    check("components_schema", components.get("schema") == SCHEMA_COMPONENTS,
          components.get("schema"))
    comps = components.get("components")
    comps_ok = isinstance(comps, list)
    check("components_list", comps_ok, len(comps) if comps_ok else "missing")
    if not comps_ok:
        return out
    ids = [c.get("id") for c in comps if isinstance(c, dict)]
    check("components_no_duplicates", len(ids) == len(set(ids)), ids)
    check("components_required_ids", sorted(ids) == sorted(REQUIRED_COMPONENT_IDS),
          f"missing={sorted(set(REQUIRED_COMPONENT_IDS) - set(ids))} "
          f"extra={sorted(set(ids) - set(REQUIRED_COMPONENT_IDS))}")

    comps_by_id: dict[str, dict[str, Any]] = {}
    for comp in comps:
        if not isinstance(comp, dict):
            check("component_type", False, comp)
            continue
        cid = str(comp.get("id", ""))
        comps_by_id[cid] = comp
        check(f"component_status_valid[{cid}]",
              comp.get("status") in COMPONENT_STATUSES, comp.get("status"))
        ev = comp.get("evidence", [])
        check(f"component_evidence_list[{cid}]", isinstance(ev, list), type(ev).__name__)
        if not isinstance(ev, list):
            continue
        for item in ev:
            rel, pinned, err = _normalise_evidence(item)
            if err:
                check(f"component_evidence_form[{cid}]", False, err)
                continue
            key = _norm_rel(rel) if isinstance(rel, str) else ""
            target = _contained(ev_dir, rel) if isinstance(rel, str) else None
            ok_exists = target is not None and target.is_file()
            check(f"component_evidence_exists[{cid}:{key}]", ok_exists, rel)
            anchored = key in listed
            check(f"component_evidence_anchored[{cid}:{key}]", anchored, rel)
            if anchored and ok_exists:
                disk_sha = sha256_file(target)
                check(f"component_evidence_manifest_sha[{cid}:{key}]",
                      listed[key].get("sha256") == disk_sha,
                      f"manifest={listed[key].get('sha256')} disk={disk_sha}")
                if pinned:
                    check(f"component_evidence_pinned_sha[{cid}:{key}]",
                          pinned == disk_sha, f"pinned={pinned} disk={disk_sha}")

    # components.json evidence_files anchor (if present) must match manifest.
    ev_files = components.get("evidence_files", [])
    check("components_evidence_files_nonempty", isinstance(ev_files, list) and len(ev_files) > 0,
          len(ev_files) if isinstance(ev_files, list) else "missing")
    if isinstance(ev_files, list):
        seen_ev: set[str] = set()
        for item in ev_files:
            rel, pinned, err = _normalise_evidence(item)
            if err:
                check("components_evidence_files_form", False, err)
                continue
            key = _norm_rel(rel) if isinstance(rel, str) else ""
            if key in seen_ev:
                check(f"components_evidence_files_duplicate[{key}]", False, key)
            seen_ev.add(key)
            if key not in listed:
                check(f"components_evidence_files_anchored[{key}]", False, rel)
                continue
            if pinned and listed[key].get("sha256") != pinned:
                check(f"components_evidence_files_pinned[{key}]", False,
                      f"pinned={pinned} manifest={listed[key].get('sha256')}")
    out["listed"] = listed
    out["comps_by_id"] = comps_by_id
    out["all_listed_ok"] = all_ok
    return out


def _derive_blockers(components: list[dict[str, Any]], truth_errors: list[str]) -> list[str]:
    blockers: list[str] = []
    for comp in components:
        if comp.get("status") == "PASS":
            continue
        raw = comp.get("blockers") or [f"component status {comp.get('status')}"]
        for b in raw:
            msg = b if str(b).startswith("[") else f"[{comp.get('id')}] {b}"
            if msg not in blockers:
                blockers.append(msg)
    for err in truth_errors:
        msg = f"[signoff] {err}"
        if msg not in blockers:
            blockers.append(msg)
    return blockers


def verify_verdict(root: Path, evidence_dir_rel: str, verdict_path: Path,
                   checks: list[dict[str, Any]], bundle: dict[str, Any],
                   fresh_verdict_path: Path | None = None) -> dict[str, Any]:
    def check(cid: str, ok: bool, detail: Any) -> bool:
        checks.append({"id": cid, "ok": bool(ok), "detail": str(detail)})
        return bool(ok)

    out: dict[str, Any] = {"status": None, "exit_code": None, "blockers": [],
                           "closure": {}, "fresh_equal": None}
    if not check("verdict_exists", verdict_path.is_file(), verdict_path):
        return out
    try:
        verdict = load_json(verdict_path)
    except Exception as exc:  # noqa: BLE001
        check("verdict_json_parse", False, exc)
        return out
    out["verdict"] = verdict
    check("verdict_schema", verdict.get("schema") == SCHEMA_VERDICT, verdict.get("schema"))

    signoff_path = root / "docs" / "ps4" / "release_signoff.md"
    signoff = {"rows": [], "counts": {"pass": 0, "pending": 0, "fail": 0},
               "record_complete": False, "truth_errors": [], "record_fields": {},
               "record_placeholder_fields": RECORD_FIELDS[:], "record_missing_fields": []}
    signoff_sha = None
    if check("signoff_doc_exists", signoff_path.is_file(), signoff_path):
        raw = signoff_path.read_bytes()
        signoff_sha = sha256_bytes(raw)
        signoff = _parse_signoff_doc(raw.decode("utf-8"))
        check("signoff_doc_parses", not signoff["truth_errors"], signoff["truth_errors"])

    inputs = verdict.get("inputs") or {}
    check("inputs_signoff_sha256", inputs.get("signoff_sha256") == signoff_sha,
          f"verdict={inputs.get('signoff_sha256')} disk={signoff_sha}")

    ev_str = str(verdict.get("evidence_dir", ""))
    check("verdict_evidence_dir", _norm_rel(ev_str).strip("/") == _norm_rel(evidence_dir_rel).strip("/"),
          f"verdict={ev_str} expected={evidence_dir_rel}")

    # ---- tree state ------------------------------------------------------
    tree = verdict.get("tree") or {}
    head = str(tree.get("head", ""))
    check("tree_head_hex", bool(re.match(r"^[0-9a-f]{40}$", head)), head)
    check("tree_clean", tree.get("dirty") is False, tree.get("dirty"))
    if (root / ".git").exists() or (root.parent / ".git").exists():
        try:
            repo_head = subprocess.check_output(
                ["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
            check("tree_head_is_repo_head_or_ancestor",
                  repo_head == head or subprocess.run(
                      ["git", "-C", str(root), "merge-base", "--is-ancestor", head, repo_head],
                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0,
                  f"verdict={head} repo={repo_head}")
        except Exception as exc:  # noqa: BLE001
            check("tree_head_git", False, exc)

    # ---- components agree with components.json --------------------------
    comps = verdict.get("components")
    comps_ok = isinstance(comps, list)
    check("verdict_components_list", comps_ok, len(comps) if comps_ok else "missing")
    if not comps_ok:
        return out
    comp_ids = [c.get("id") for c in comps if isinstance(c, dict)]
    check("verdict_component_ids", sorted(comp_ids) == sorted(ALL_COMPONENT_IDS),
          f"missing={sorted(set(ALL_COMPONENT_IDS) - set(comp_ids))} "
          f"extra={sorted(set(comp_ids) - set(ALL_COMPONENT_IDS))}")
    check("verdict_no_duplicate_components", len(comp_ids) == len(set(comp_ids)), comp_ids)

    bundle_comps = bundle.get("comps_by_id") or {}
    for comp in comps:
        if not isinstance(comp, dict):
            continue
        cid = str(comp.get("id", ""))
        check(f"verdict_component_status_valid[{cid}]",
              comp.get("status") in COMPONENT_STATUSES, comp.get("status"))
        if cid == "evidence_integrity":
            continue
        src = bundle_comps.get(cid)
        if src is None:
            check(f"verdict_component_backed[{cid}]", False, "absent from components.json")
            continue
        check(f"verdict_component_status_match[{cid}]", comp.get("status") == src.get("status"),
              f"verdict={comp.get('status')} components={src.get('status')}")
        check(f"verdict_component_summary_match[{cid}]", comp.get("summary") == src.get("summary"),
              "summary differs")
        check(f"verdict_component_blockers_match[{cid}]",
              list(comp.get("blockers") or []) == list(src.get("blockers") or []),
              f"verdict={comp.get('blockers')} components={src.get('blockers')}")
        src_paths = []
        for item in src.get("evidence", []):
            rel, _pinned, _err = _normalise_evidence(item)
            if rel:
                src_paths.append(rel)
        check(f"verdict_component_evidence_paths_match[{cid}]",
              list(comp.get("evidence_paths") or []) == src_paths,
              f"verdict={comp.get('evidence_paths')} components={src_paths}")
        if isinstance(src.get("details"), dict) and src.get("details"):
            check(f"verdict_component_details_match[{cid}]",
                  comp.get("details") == src.get("details"), "details differ")

    # evidence_integrity must reflect the real bundle
    ev_int = next((c for c in comps if c.get("id") == "evidence_integrity"), None)
    if ev_int is None:
        check("verdict_evidence_integrity_present", False, "missing")
    else:
        details = ev_int.get("details") or {}
        anchored = bool(details.get("anchored"))
        check("evidence_integrity_anchored", anchored is True, anchored)
        bundle_ok = bool(bundle.get("all_listed_ok")) and bundle.get("manifest") is not None \
            and bundle.get("components") is not None
        expected_status = "PASS" if bundle_ok else "BLOCKED"
        check("evidence_integrity_status_truthful", ev_int.get("status") == expected_status,
              f"verdict={ev_int.get('status')} derived={expected_status}")
        ev_dir = root / evidence_dir_rel
        man_path = ev_dir / "evidence_manifest.json"
        comp_path = ev_dir / "components.json"
        if man_path.is_file():
            check("evidence_integrity_manifest_sha",
                  details.get("manifest_sha256") == sha256_file(man_path),
                  f"verdict={details.get('manifest_sha256')} disk={sha256_file(man_path)}")
        if comp_path.is_file():
            check("evidence_integrity_components_sha",
                  details.get("components_sha256") == sha256_file(comp_path),
                  f"verdict={details.get('components_sha256')} disk={sha256_file(comp_path)}")
        verified = details.get("verified_files") or {}
        expected_verified = None
        if bundle.get("listed") is not None and comp_path.is_file():
            expected_verified = {k: v.get("sha256") for k, v in bundle["listed"].items()}
            expected_verified["components.json"] = sha256_file(comp_path)
        if isinstance(verified, dict) and verified and expected_verified is not None:
            check("evidence_integrity_verified_files_match", verified == expected_verified,
                  f"verdict={len(verified)} manifest={len(expected_verified)}")

    # ---- console gates ---------------------------------------------------
    cg = verdict.get("console_gates") or {}
    rows = cg.get("rows") or []
    check("console_gates_12_rows", len(rows) == 12, len(rows))
    check("console_gates_row_keys", [r.get("key") for r in rows] == GATE_KEYS,
          [r.get("key") for r in rows])
    doc_rows = signoff["rows"]
    check("console_gates_match_signoff_rows",
          len(rows) == len(doc_rows) and all(
              r.get("number") == d.get("number") and r.get("key") == d.get("key")
              and r.get("status") == d.get("status")
              for r, d in zip(rows, doc_rows)),
          "verdict rows differ from docs/ps4/release_signoff.md")
    gates_pass = sum(1 for r in rows if r.get("status") == "PASS")
    gates_pending = sum(1 for r in rows if r.get("status") == "PENDING")
    gates_fail = sum(1 for r in rows if r.get("status") == "FAIL")
    check("console_gates_counts",
          cg.get("gates_pass") == gates_pass and cg.get("gates_pending") == gates_pending
          and cg.get("gates_fail") == gates_fail,
          f"verdict=({cg.get('gates_pass')},{cg.get('gates_pending')},{cg.get('gates_fail')}) "
          f"derived=({gates_pass},{gates_pending},{gates_fail})")
    check("console_pending_list",
          verdict.get("verdict", {}).get("console_pending")
          == [r.get("key") for r in rows if r.get("status") == "PENDING"],
          verdict.get("verdict", {}).get("console_pending"))
    truth_errors = list(cg.get("truth_errors") or [])
    run_dir = cg.get("run_dir") or {}
    run_verified = bool(cg.get("run_dir_verified"))
    check("run_dir_verified_consistency", run_verified in (False, True)
          and (not run_verified or run_dir.get("ok") is True),
          f"run_dir_verified={run_verified} run_dir.ok={run_dir.get('ok')}")
    check("no_pass_without_verified_run", gates_pass == 0 or run_verified,
          f"gates_pass={gates_pass} run_dir_verified={run_verified}")
    record_complete = bool(cg.get("record_complete"))
    if record_complete:
        check("record_complete_truthful", signoff["record_complete"] and not truth_errors
              and not signoff["truth_errors"],
              f"doc_record_complete={signoff['record_complete']} "
              f"placeholders={signoff['record_placeholder_fields']} "
              f"truth_errors={truth_errors}")
    check("record_placeholders_match_doc",
          list(cg.get("record_placeholder_fields") or [])
          == list(signoff["record_placeholder_fields"]),
          "placeholder fields differ from independent doc parse")
    if gates_fail > 0 or truth_errors:
        console_status = "BLOCKED" if truth_errors else "FAIL"
    elif gates_pass == 12 and run_verified:
        console_status = "PASS"
    elif gates_pass == 0 and gates_pending == 12:
        console_status = "PENDING"
    elif gates_pass > 0 and gates_pending > 0 and run_verified:
        console_status = "PARTIAL"
    else:
        console_status = "BLOCKED"
    check("console_status_derived", cg.get("status") == console_status,
          f"verdict={cg.get('status')} derived={console_status}")

    # ---- blockers + verdict fields re-derived ---------------------------
    blockers = list(verdict.get("verdict", {}).get("blockers") or [])
    derived_blockers = _derive_blockers(comps, truth_errors)
    if gates_fail > 0 and f"[console] {gates_fail} sign-off gate(s) FAILED" not in derived_blockers:
        derived_blockers.append(f"[console] {gates_fail} sign-off gate(s) FAILED")
    check("blockers_match_components", blockers == derived_blockers,
          f"verdict={len(blockers)} derived={len(derived_blockers)} "
          f"first_diff={next((i for i, (a, b) in enumerate(zip(blockers, derived_blockers)) if a != b), None)}")
    if cg.get("status") in ("BLOCKED", "FAIL"):
        check("blocked_console_has_blockers", bool(blockers), len(blockers))

    component_pass = all(c.get("status") == "PASS" for c in comps)
    host_checks_passed = bool(component_pass and not truth_errors
                              and ev_int is not None and ev_int.get("status") == "PASS")
    check("host_checks_passed_derived",
          verdict.get("verdict", {}).get("host_checks_passed") is host_checks_passed,
          f"verdict={verdict.get('verdict', {}).get('host_checks_passed')} "
          f"derived={host_checks_passed}")
    if blockers or console_status in ("BLOCKED", "FAIL"):
        status, exit_code = "BLOCKED", 2
    elif gates_pass == 12 and run_verified and record_complete and signoff["record_complete"]:
        status, exit_code = "RELEASE_READY", 0
    elif gates_pending > 0 and console_status in ("PENDING", "PARTIAL"):
        status, exit_code = "PENDING_CONSOLE", 3
    else:
        status, exit_code = "BLOCKED", 2
    v = verdict.get("verdict") or {}
    check("verdict_status_derived", v.get("status") == status and v.get("exit_code") == exit_code,
          f"verdict=({v.get('status')},{v.get('exit_code')}) derived=({status},{exit_code})")
    check("verdict_release_ready_derived", v.get("release_ready") is (status == "RELEASE_READY"),
          f"verdict={v.get('release_ready')} derived={status == 'RELEASE_READY'}")
    if v.get("status") == "RELEASE_READY":
        check("release_ready_requires_exit0", v.get("exit_code") == 0 and not blockers
              and gates_pass == 12 and run_verified and record_complete
              and signoff["record_complete"], "RELEASE_READY requirements not met")
    else:
        check("not_ready_marked_not_ready", v.get("release_ready") is False,
              v.get("release_ready"))

    out["status"] = v.get("status")
    out["exit_code"] = v.get("exit_code")
    out["blockers"] = blockers
    out["host_checks_passed"] = host_checks_passed
    out["console"] = {
        "status": cg.get("status"), "gates_pass": gates_pass,
        "gates_pending": gates_pending, "gates_fail": gates_fail,
        "record_complete": record_complete, "run_dir_verified": run_verified,
    }

    # ---- fresh rerun comparison -----------------------------------------
    if fresh_verdict_path is not None:
        if not check("fresh_verdict_exists", fresh_verdict_path.is_file(), fresh_verdict_path):
            return out
        try:
            fresh = load_json(fresh_verdict_path)
        except Exception as exc:  # noqa: BLE001
            check("fresh_verdict_parse", False, exc)
            return out

        def norm(obj: dict[str, Any]) -> dict[str, Any]:
            clone = json.loads(json.dumps(obj))
            clone.pop("generated_utc", None)
            tree_c = clone.get("tree") or {}
            for key in ("head", "branch", "label", "dirty", "error"):
                tree_c.pop(key, None)
            clone["tree"] = tree_c
            return clone

        equal = norm(verdict) == norm(fresh)
        out["fresh_equal"] = equal
        detail = "equal" if equal else "differs"
        if not equal:
            a = json.dumps(norm(verdict), sort_keys=True, indent=1).splitlines()
            b = json.dumps(norm(fresh), sort_keys=True, indent=1).splitlines()
            import difflib
            diff = [ln for ln in difflib.unified_diff(a, b, lineterm="")][:20]
            detail = "; ".join(diff)
        check("fresh_verdict_matches_committed", equal, detail)
    return out


def verify_all(root: Path, evidence_dir_rel: str = "analysis/release_gate/final",
               verdict_rel: str = "analysis/release_gate/final_verdict.json",
               fresh_verdict: Path | None = None,
               require_blocker_closure: bool = False) -> dict[str, Any]:
    root = Path(root)
    checks: list[dict[str, Any]] = []
    bundle = verify_bundle(root, evidence_dir_rel, checks)
    verdict_path = Path(verdict_rel)
    if not verdict_path.is_absolute():
        verdict_path = root / verdict_rel
    vinfo = verify_verdict(root, evidence_dir_rel, verdict_path, checks, bundle, fresh_verdict)

    if require_blocker_closure:
        blockers = vinfo.get("blockers") or []
        checks.append({
            "id": "blocker_closure_zero_remaining",
            "ok": len(blockers) == 0 and vinfo.get("status") == "RELEASE_READY",
            "detail": f"status={vinfo.get('status')} blockers={len(blockers)}",
        })

    passed = sum(1 for c in checks if c["ok"])
    failed = len(checks) - passed
    result = {
        "schema": SCHEMA_OUT,
        "generated_utc": utc_now(),
        "repo_root": str(root),
        "evidence_dir": evidence_dir_rel,
        "verdict_path": str(verdict_path),
        "summary": {
            "checks": len(checks), "passed": passed, "failed": failed,
            "verdict_status": vinfo.get("status"),
            "verdict_exit_code": vinfo.get("exit_code"),
            "release_ready": vinfo.get("status") == "RELEASE_READY",
            "host_checks_passed": vinfo.get("host_checks_passed"),
            "blockers": len(vinfo.get("blockers") or []),
            "console": vinfo.get("console", {}),
            "fresh_equal": vinfo.get("fresh_equal"),
        },
        "checks": checks,
    }
    return result


def _selftest() -> int:
    here = Path(__file__).resolve()
    repo_root = here.parents[3]
    test_file = repo_root / "tests" / "ps4" / "test_verify_p95_agent27.py"
    if not test_file.is_file():
        print(f"selftest FAIL: test file not found: {test_file}")
        return 2
    proc = subprocess.run([sys.executable, str(test_file)], capture_output=True, text=True)
    sys.stdout.write(proc.stdout)
    sys.stderr.write(proc.stderr)
    print(f"SELFTEST {'PASS' if proc.returncode == 0 else 'FAIL'} exit={proc.returncode}")
    return 0 if proc.returncode == 0 else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo-root", type=Path, help="candidate repo/worktree to verify")
    ap.add_argument("--evidence-dir", default="analysis/release_gate/final",
                    help="evidence bundle dir relative to repo root")
    ap.add_argument("--verdict", default="analysis/release_gate/final_verdict.json",
                    help="verdict JSON relative to repo root (or absolute)")
    ap.add_argument("--fresh-verdict", type=Path,
                    help="fresh gate rerun JSON to compare against committed verdict")
    ap.add_argument("--require-blocker-closure", action="store_true",
                    help="require RELEASE_READY with zero blockers (final signoff gate)")
    ap.add_argument("--json-out", type=Path, help="write verification JSON here")
    ap.add_argument("--selftest", action="store_true", help="run unit tests and exit")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()
    if args.repo_root is None:
        ap.error("--repo-root is required unless --selftest")
    result = verify_all(args.repo_root, args.evidence_dir, args.verdict,
                        args.fresh_verdict, args.require_blocker_closure)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if not args.quiet:
        for c in result["checks"]:
            if not c["ok"]:
                print(f"FAIL {c['id']}: {c['detail']}")
        s = result["summary"]
        print(f"SUMMARY checks={s['checks']} passed={s['passed']} failed={s['failed']} "
              f"verdict={s['verdict_status']} exit={s['verdict_exit_code']} "
              f"release_ready={s['release_ready']} blockers={s['blockers']}")
        if s.get("fresh_equal") is not None:
            print(f"FRESH_VERDICT_EQUAL={s['fresh_equal']}")
    return 0 if result["summary"]["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
