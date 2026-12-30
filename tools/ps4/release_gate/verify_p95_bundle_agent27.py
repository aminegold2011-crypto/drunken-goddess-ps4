#!/usr/bin/env python3
"""Independent p95 helper verification of the final release-gate verdict bundle.

Agent-27 slice (p95): this tool does NOT implement the release gate and does not
import ``release_gate.py``.  It independently re-checks a committed final-gate
candidate fail-closed:

* ``final_verdict.json``: schema, clean tree, status/exit/flag truth table, the
  13 canonical host components + ``evidence_integrity``, blockers covering every
  non-PASS component, and the 12 canonical console gates.
* ``analysis/release_gate/final/``: ``components.json`` and
  ``evidence_manifest.json`` schema, path hygiene (no absolute/drive/``..``/
  backslash entries and resolved containment), per-entry bytes + SHA-256,
  unlisted/missing files, component evidence anchoring, and the verdict's
  ``evidence_integrity`` bindings (components/manifest hashes + verified files).
* ``docs/ps4/release_signoff.md``: SHA-256 binding in verdict inputs, 12-row
  gate table matching the verdict, sign-off record placeholder/completeness
  consistency, and no PASS row without a verified on-disk device run directory
  and matching manifest SHA-256.
* ``--run-dir`` (or the path recorded in the verdict): independent hardened
  verification of a device evidence run directory (manifest hashes, no extra /
  missing files, ``run_record.json`` 10/10 subsystems, ``full_startup`` true,
  run/manifest binding) whenever any console gate is claimed PASS.
* Optional ``--fresh-verdict``: semantic equality between the committed verdict
  and a fresh gate rerun on a clean candidate checkout (ignores only dynamic
  ``generated_utc`` / tree label-branch fields).
* Optional ``--report``: helper/task report heading, size and unchecked-box
  checks.
* Optional ``--require-fresh-evidence``: candidate worktree cleanliness,
  verdict tree head ancestry + only evidence/report paths changed after it,
  optional ``--expect-head`` tip binding, AND git commit provenance of the
  evidence bundle (``components.json`` / ``evidence_manifest.json`` must be
  committed at or after the verdict tree head, closing the forged-tree.head
  bypass of the ancestry check).

Truthfulness rules are directional: a BLOCKED / PENDING_CONSOLE verdict is
never upgraded, and a RELEASE_READY verdict is accepted only when all 13 host
components PASS, all 12 gates PASS with a verified ``--run-dir``, and the
hardware sign-off record is complete and hash-bound.  Synthetic fixtures are
for selftests only and are never hardware evidence.

Exit codes: 0 verification passed, 1 verification failed, 2 usage/internal.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMA_VERDICT = "dgps4.p85.release-gate-verdict.v1"
SCHEMA_COMPONENTS = "dgps4.p85.release-gate-components.v1"
SCHEMA_MANIFEST = "dgps4.p85.evidence-manifest.v1"
SCHEMA_DEVICE_MANIFEST = "dgps4.evidence.v1"
SCHEMA_RUN_RECORD = "dgps4.device_run.v1"

HOST_COMPONENT_IDS = [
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
VERDICT_COMPONENT_IDS = ["evidence_integrity"] + HOST_COMPONENT_IDS
ALLOWED_COMPONENT_STATUSES = ("PASS", "FAIL", "BLOCKED", "PENDING", "MISSING")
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
ALLOWED_GATE_STATUSES = ("PASS", "PENDING", "FAIL")
STATUS_TO_EXIT = {"RELEASE_READY": 0, "PENDING_CONSOLE": 3, "BLOCKED": 2}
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
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
HEX40_RE = re.compile(r"^[0-9a-f]{40}$")


# ---------------------------------------------------------------------------
# basic helpers
# ---------------------------------------------------------------------------

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except FileNotFoundError:
        return None, f"not found: {path}"
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, f"cannot parse {path}: {exc}"


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def safe_rel(rel) -> bool:
    """Normalised relative POSIX path; no absolute/drive/traversal/backslash."""
    if not isinstance(rel, str) or not rel or rel != rel.strip():
        return False
    if "\x00" in rel or "\\" in rel:
        return False
    if rel.startswith("/"):
        return False
    if re.match(r"^[A-Za-z]:", rel):
        return False
    parts = rel.split("/")
    if any(p in ("", ".", "..") for p in parts):
        return False
    return True


def contained(base: Path, rel) -> Path | None:
    if not safe_rel(rel):
        return None
    try:
        base_res = base.resolve()
        cand = (base / Path(*rel.split("/"))).resolve()
        cand.relative_to(base_res)
        return cand
    except (ValueError, OSError):
        return None


def strip_md(text) -> str:
    return str(text).replace("**", "").replace("`", "").strip()


def is_placeholder_cell(value) -> bool:
    clean = strip_md(value)
    low = clean.lower()
    if not clean or clean in ("-", "–", "—", "--"):
        return True
    if clean.startswith("<") or "<...>" in clean:
        return True
    return low in ("pending", "todo", "tbd", "n/a", "na", "placeholder")


def is_sha256_text(value) -> bool:
    return re.match(r"^[0-9a-fA-F]{64}$", strip_md(value)) is not None


def norm_sha(value):
    if not isinstance(value, str):
        return None
    v = value.strip().lower()
    return v if HEX64_RE.match(v) else None


class Checks:
    def __init__(self):
        self.items = []

    def add(self, cid: str, ok: bool, detail: str = "") -> bool:
        self.items.append({"id": cid, "pass": bool(ok), "detail": str(detail)})
        return bool(ok)

    @property
    def failures(self):
        return [c for c in self.items if not c["pass"]]


# ---------------------------------------------------------------------------
# sign-off markdown parser (independent)
# ---------------------------------------------------------------------------

def parse_signoff(path: Path):
    info = {
        "path": str(path),
        "exists": path.is_file(),
        "sha256": None,
        "rows": [],
        "row_errors": [],
        "record_fields": {},
        "record_placeholder_fields": [],
        "record_missing_fields": [],
        "record_invalid_fields": [],
        "record_complete": False,
    }
    if not path.is_file():
        info["row_errors"].append("signoff document not found")
        return info
    data = path.read_bytes()
    info["sha256"] = sha256_bytes(data)
    text = data.decode("utf-8", errors="replace")
    lines = text.splitlines()

    header_idx = None
    for idx, line in enumerate(lines):
        if not line.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        lowered = [c.lower() for c in cells]
        if len(cells) >= 4 and lowered[0] == "#" and lowered[1] == "gate" and lowered[2] == "status":
            header_idx = idx
            break
    if header_idx is None:
        info["row_errors"].append("12-gate table header not found")
    else:
        idx = header_idx + 1
        if idx < len(lines) and re.match(r"^\s*\|[\s:\-|]+\|\s*$", lines[idx]):
            idx += 1
        while idx < len(lines):
            line = lines[idx]
            if not line.lstrip().startswith("|"):
                break
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            idx += 1
            if len(cells) < 3 or not re.match(r"^\d+$", cells[0]):
                continue
            number = int(cells[0])
            gate_cell = cells[1]
            status = strip_md(cells[2]).upper()
            verified_ref = strip_md(cells[4]) if len(cells) >= 5 else ""
            key = None
            m = re.search(r"\(([a-z0-9_]+)\)", gate_cell)
            if not m:
                m = re.search(r"`([a-z0-9_]+)`", gate_cell)
            if m:
                key = m.group(1)
            if not key and 1 <= number <= len(GATE_KEYS):
                key = GATE_KEYS[number - 1]
            info["rows"].append({
                "number": number,
                "gate": gate_cell,
                "key": key,
                "status": status,
                "verified_ref": verified_ref,
            })

    # hardware release sign-off record table
    rec_start = None
    for idx, line in enumerate(lines):
        if line.strip().lower().startswith("## hardware release sign-off record"):
            rec_start = idx
            break
    fields = {}
    if rec_start is None:
        info["row_errors"].append("hardware release sign-off record section not found")
    else:
        idx = rec_start + 1
        while idx < len(lines):
            line = lines[idx]
            if line.startswith("## "):
                break
            if line.lstrip().startswith("|"):
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                key = strip_md(cells[0]).strip() if cells else ""
                if len(cells) >= 2 and key and key.lower() not in ("field", "---") \
                        and not re.match(r"^[\s:\-]+$", key):
                    fields[key] = cells[1]
            idx += 1

    placeholders = [f for f, v in fields.items() if is_placeholder_cell(v)]
    missing = [f for f in RECORD_FIELD_EXPECTED if f not in fields]
    invalid = []
    for field in RECORD_FIELD_EXPECTED:
        if field not in fields or field in placeholders:
            continue
        value = strip_md(fields[field]).strip()
        if field == "Artifact IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg SHA-256":
            if not is_sha256_text(value):
                invalid.append(field)
        elif field == "Artifact drunken_goddess.elf SHA-256 (if used)":
            if not is_sha256_text(value) and not re.match(r"^(n/a|not used)\b", value, re.I):
                invalid.append(field)
        elif field == "Evidence manifest SHA-256":
            if not is_sha256_text(value):
                invalid.append(field)
        elif field == "Startup profile":
            if "full-startup" not in value.lower().replace("_", "-"):
                invalid.append(field)
        elif field == "device_run.py evaluate overall":
            if "pass" not in value.lower():
                invalid.append(field)
        elif field == "device_run.py signoff --strict":
            if not re.search(r"(exit\s*0\b|^0\b)", value, re.I):
                invalid.append(field)

    info["record_fields"] = fields
    info["record_placeholder_fields"] = placeholders
    info["record_missing_fields"] = missing
    info["record_invalid_fields"] = invalid
    info["record_complete"] = bool(fields) and not placeholders and not missing and not invalid
    return info


# ---------------------------------------------------------------------------
# independent device run directory verification
# ---------------------------------------------------------------------------

def verify_run_dir(run_dir: Path):
    result = {
        "provided": True,
        "path": str(run_dir),
        "ok": False,
        "errors": [],
        "manifest_sha256": None,
        "run_id": None,
        "files_checked": 0,
        "overall": None,
        "summary": {},
    }
    errors = result["errors"]
    if not run_dir.is_dir():
        errors.append(f"run directory not found: {run_dir}")
        return result
    man_path = run_dir / "evidence_manifest.json"
    rec_path = run_dir / "run_record.json"
    man, err = load_json(man_path)
    if err:
        errors.append(err)
        return result
    rec, err = load_json(rec_path)
    if err:
        errors.append(err)
        return result
    if not isinstance(man, dict) or not isinstance(rec, dict):
        errors.append("manifest/run_record must be JSON objects")
        return result
    result["manifest_sha256"] = sha256_file(man_path)
    result["run_id"] = man.get("run_id")
    if man.get("schema") != SCHEMA_DEVICE_MANIFEST:
        errors.append(f"manifest schema={man.get('schema')!r}")
    if not isinstance(man.get("run_id"), str) or not man.get("run_id"):
        errors.append("manifest run_id missing")
    files = man.get("files")
    if not isinstance(files, list) or not files:
        errors.append("manifest files missing/empty")
        files = []
    if man.get("file_count") != len(files):
        errors.append(f"manifest file_count={man.get('file_count')} != len={len(files)}")
    listed = set()
    checked = 0
    for i, entry in enumerate(files):
        if not isinstance(entry, dict):
            errors.append(f"files[{i}] not object")
            continue
        rel = entry.get("path")
        if not safe_rel(rel):
            errors.append(f"unsafe manifest path {rel!r}")
            continue
        if rel in listed:
            errors.append(f"duplicate manifest path {rel}")
            continue
        listed.add(rel)
        fp = contained(run_dir, rel)
        if fp is None or not fp.is_file():
            errors.append(f"missing manifest file {rel}")
            continue
        size = fp.stat().st_size
        if entry.get("bytes") != size:
            errors.append(f"bytes mismatch {rel}: {entry.get('bytes')}!={size}")
        actual = sha256_file(fp)
        if norm_sha(entry.get("sha256")) != actual:
            errors.append(f"sha mismatch {rel}")
        checked += 1
    actual_rels = set()
    for p in run_dir.rglob("*"):
        if p.is_file():
            actual_rels.add(p.relative_to(run_dir).as_posix())
    unlisted = sorted(actual_rels - listed - DEVICE_CONTROL_FILES)
    missing = sorted(listed - actual_rels)
    if unlisted:
        errors.append(f"unlisted files: {unlisted[:5]}")
    if missing:
        errors.append(f"missing files: {missing[:5]}")
    result["files_checked"] = checked

    run_id = rec.get("run_id")
    if run_id != man.get("run_id"):
        errors.append(f"run_record.run_id={run_id!r} != manifest.run_id={man.get('run_id')!r}")
    result["overall"] = rec.get("overall")
    if str(rec.get("overall", "")).lower() != "pass":
        errors.append(f"run_record.overall={rec.get('overall')!r}")
    if rec.get("full_startup") is not True:
        errors.append(f"full_startup={rec.get('full_startup')!r}")
    summary = rec.get("summary")
    result["summary"] = summary if isinstance(summary, dict) else {}
    if not isinstance(summary, dict):
        errors.append("run_record.summary missing/not object")
    else:
        expected_summary = {"pass": 10, "fail": 0, "pending": 0, "total": 10}
        for k, v in expected_summary.items():
            if summary.get(k) != v:
                errors.append(f"summary.{k}={summary.get(k)!r} expected {v}")
    subsystems = rec.get("subsystems")
    if not isinstance(subsystems, dict):
        errors.append("run_record.subsystems missing/not object")
    else:
        if set(subsystems.keys()) != set(DEVICE_SUBSYSTEMS):
            errors.append("subsystems ids mismatch")
        for key in DEVICE_SUBSYSTEMS:
            sub = subsystems.get(key)
            status = sub.get("status") if isinstance(sub, dict) else sub
            if str(status).lower() != "pass":
                errors.append(f"subsystem {key} status={status!r}")
    rman = rec.get("manifest")
    if not isinstance(rman, dict):
        errors.append("run_record.manifest missing/not object")
    else:
        if rman.get("status") != "ok":
            errors.append(f"manifest.status={rman.get('status')!r}")
        if norm_sha(rman.get("sha256")) != result["manifest_sha256"]:
            errors.append("manifest.sha256 does not match evidence_manifest.json")
        for key in ("missing", "mismatched", "extra"):
            if key in rman and rman.get(key) != 0:
                errors.append(f"manifest.{key}={rman.get(key)!r}")
        if "checked" in rman and rman.get("checked") != len(files):
            errors.append(f"manifest.checked={rman.get('checked')} != len(files)={len(files)}")
    result["ok"] = not errors
    return result


# ---------------------------------------------------------------------------
# core verification
# ---------------------------------------------------------------------------

def _git(root: Path, *args: str):
    """Run git in root; return (rc, stdout, stderr). Never raises."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=60,
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, "", f"{type(exc).__name__}: {exc}"


def evidence_allowed_after_verdict(rel: str) -> bool:
    """Paths that may legitimately be committed after evidence generation.

    The verdict tree head is the clean code tree the gate ran on.  Only the
    evidence bundle / verdict / sign-off / task reports may be committed after
    that point; any source, build, test, workflow or data change means the
    committed evidence predates real candidate code and is stale.
    """
    if not safe_rel(rel):
        return False
    return (
        rel.startswith("analysis/release_gate/")
        or rel.startswith("reports/")
        or rel == "docs/ps4/release_signoff.md"
    )


def check_evidence_freshness(root: Path, verdict_tree_head, expect_head=None):
    """Prove the committed evidence was generated from (or immediately before
    evidence/report-only commits on) the current candidate tree."""
    res = {
        "checked": True,
        "ok": False,
        "errors": [],
        "verdict_tree_head": verdict_tree_head,
        "current_head": None,
        "expected_head": expect_head,
        "is_ancestor": None,
        "changed_after_verdict": [],
        "disallowed_changes": [],
        "allowed_changes": [],
        "worktree_dirty": None,
    }
    errors = res["errors"]
    if not isinstance(verdict_tree_head, str) or HEX40_RE.match(verdict_tree_head.lower()) is None:
        errors.append(f"verdict tree.head invalid: {verdict_tree_head!r}")
        return res
    if expect_head is not None and (
        not isinstance(expect_head, str) or HEX40_RE.match(expect_head.lower()) is None
    ):
        errors.append(f"expect_head invalid: {expect_head!r}")
        return res
    vhead = verdict_tree_head.lower()
    rc, out, err = _git(root, "rev-parse", "HEAD")
    if rc != 0:
        errors.append(f"cannot derive candidate HEAD: {err or out}")
        return res
    current_head = out.lower()
    res["current_head"] = current_head
    rc, out, err = _git(root, "cat-file", "-e", vhead + "^{commit}")
    if rc != 0:
        errors.append(f"verdict tree.head {vhead} not a commit in candidate repo")
        return res
    rc, out, err = _git(root, "merge-base", "--is-ancestor", vhead, current_head)
    if rc != 0:
        res["is_ancestor"] = False
        errors.append(f"verdict tree.head {vhead} is not an ancestor of HEAD {current_head}")
        return res
    res["is_ancestor"] = True
    rc, out, err = _git(root, "diff", "--name-only", f"{vhead}..{current_head}")
    if rc != 0:
        errors.append(f"cannot diff verdict head..HEAD: {err or out}")
        return res
    changed = [line.strip() for line in out.splitlines() if line.strip()]
    res["changed_after_verdict"] = changed
    res["allowed_changes"] = [p for p in changed if evidence_allowed_after_verdict(p)]
    res["disallowed_changes"] = [p for p in changed if not evidence_allowed_after_verdict(p)]
    if res["disallowed_changes"]:
        errors.append(
            "evidence predates non-evidence changes after verdict tree head: "
            + ", ".join(res["disallowed_changes"][:10])
        )
    rc, status_out, err = _git(root, "status", "--porcelain", "--untracked-files=no")
    if rc != 0:
        errors.append(f"cannot check worktree cleanliness: {err or status_out}")
    else:
        dirty_lines = [line for line in status_out.splitlines() if line.strip()]
        res["worktree_dirty"] = bool(dirty_lines)
        if dirty_lines:
            errors.append(f"candidate worktree has tracked modifications: {dirty_lines[:5]}")
    if expect_head is not None and current_head != expect_head.lower():
        # The expected head is the *candidate* tip; evidence generated on an
        # ancestor is allowed only when the remaining commits are evidence/report
        # only (already checked above), but the tip itself must match.
        errors.append(f"candidate HEAD {current_head} != expected head {expect_head.lower()}")
    res["ok"] = not errors
    return res


def check_evidence_commit_provenance(root: Path, verdict_tree_head, evidence_dir, manifest_rel_paths):
    """Prove evidence anchors were committed at (or after) the verdict tree head.

    Closes a real bypass of :func:`check_evidence_freshness`: rewriting only the
    ``tree.head`` field of an old verdict to the current candidate tip makes the
    ancestor/diff check pass while every evidence file still predates the
    candidate code.  Editing one JSON field cannot rewrite git history:

    * every evidence file listed in the manifest plus ``components.json`` and
      ``evidence_manifest.json`` must be tracked in the candidate repository;
    * the two bundle anchor files (``components.json`` and
      ``evidence_manifest.json``) must have been last modified by a commit at
      or after the verdict tree head (i.e. the verdict head must be an ancestor
      of the file's last-touch commit), which is true for a genuine bundle
      committed together with (or in an evidence-only descendant commit after)
      the evidence-generation head, and false when a stale bundle from an older
      tree is reused with a forged verdict head;
    * manifest-listed leaf files last touched before the verdict head are
      reported in ``older_manifest_files`` (a regenerated file with identical
      bytes produces no new git commit, so this is informational unless the
      anchors themselves are stale).

    A truly sophisticated forger who fabricates fresh commit(s) touching the
    anchors and rewrites the manifest/verdict bindings is outside what git
    provenance alone can disprove; that requires recomputing the evidence from
    real commands on the candidate tree (see the p95 final rerun commands).
    """
    res = {
        "checked": True,
        "ok": False,
        "errors": [],
        "verdict_tree_head": verdict_tree_head,
        "current_head": None,
        "evidence_dir": None,
        "files_checked": 0,
        "ok_files": 0,
        "anchors": {},
        "stale_anchor_files": [],
        "untracked_files": [],
        "missing_files": [],
        "older_manifest_files": [],
    }
    errors = res["errors"]
    if not isinstance(verdict_tree_head, str) or HEX40_RE.match(verdict_tree_head.lower()) is None:
        errors.append(f"verdict tree.head invalid: {verdict_tree_head!r}")
        return res
    vhead = verdict_tree_head.lower()
    rc, out, err = _git(root, "rev-parse", "HEAD")
    if rc != 0:
        errors.append(f"cannot derive candidate HEAD: {err or out}")
        return res
    res["current_head"] = out.lower()
    rc, out, err = _git(root, "cat-file", "-e", vhead + "^{commit}")
    if rc != 0:
        errors.append(f"verdict tree.head {vhead} not a commit in candidate repo")
        return res
    root_res = Path(root).resolve()
    try:
        ev_rel = Path(evidence_dir).resolve().relative_to(root_res).as_posix()
    except (ValueError, OSError):
        errors.append(f"evidence dir {evidence_dir} is outside candidate root")
        return res
    res["evidence_dir"] = ev_rel
    if not safe_rel(ev_rel):
        errors.append(f"evidence dir rel invalid: {ev_rel!r}")
        return res

    anchor_names = {"components.json", "evidence_manifest.json"}
    rels = []
    for rel in manifest_rel_paths:
        if safe_rel(rel) and rel not in rels:
            rels.append(rel)
    for name in ("components.json", "evidence_manifest.json"):
        if name not in rels:
            rels.append(name)

    for rel in rels:
        repo_rel = f"{ev_rel}/{rel}"
        res["files_checked"] += 1
        fp = contained(Path(evidence_dir), rel)
        if fp is None or not fp.is_file():
            res["missing_files"].append(rel)
            errors.append(f"evidence file missing: {repo_rel}")
            continue
        rc, out, err = _git(root, "ls-files", "--error-unmatch", "--", repo_rel)
        if rc != 0:
            res["untracked_files"].append(rel)
            errors.append(f"evidence file not tracked in git: {repo_rel}")
            continue
        rc, out, err = _git(root, "log", "-1", "--format=%H", "--", repo_rel)
        last = out.lower() if rc == 0 else ""
        if HEX40_RE.match(last) is None:
            res["untracked_files"].append(rel)
            errors.append(f"no git history for evidence file: {repo_rel}")
            continue
        rc2, _, _ = _git(root, "merge-base", "--is-ancestor", vhead, last)
        entry = {"path": rel, "last_commit": last}
        if rc2 != 0:
            if rel in anchor_names:
                res["stale_anchor_files"].append(entry)
                errors.append(
                    f"evidence anchor {rel} last committed at {last[:12]} predates verdict tree head "
                    f"{vhead[:12]} (stale/forged verdict head or reused bundle)"
                )
            else:
                res["older_manifest_files"].append(entry)
        else:
            res["ok_files"] += 1
            if rel in anchor_names:
                res["anchors"][rel] = entry

    res["ok"] = not errors
    return res


def verify_root(
    root: Path,
    *,
    verdict_path: Path | None = None,
    evidence_dir: Path | None = None,
    signoff_path: Path | None = None,
    fresh_verdict_path: Path | None = None,
    run_dir: Path | None = None,
    expect_head: str | None = None,
    observed_exit_code: int | None = None,
    report_path: Path | None = None,
    min_report_bytes: int = 400,
    require_report_findings: bool = False,
    require_fresh_evidence: bool = False,
):
    root = Path(root)
    verdict_path = Path(verdict_path) if verdict_path else root / "analysis" / "release_gate" / "final_verdict.json"
    evidence_dir = Path(evidence_dir) if evidence_dir else root / "analysis" / "release_gate" / "final"
    signoff_path = Path(signoff_path) if signoff_path else root / "docs" / "ps4" / "release_signoff.md"
    fresh_verdict_path = Path(fresh_verdict_path) if fresh_verdict_path else None
    run_dir_arg = Path(run_dir) if run_dir else None
    report_path = Path(report_path) if report_path else None

    checks = Checks()
    summary = {}
    hashes = {
        "verdict_sha256": sha256_file(verdict_path) if verdict_path.is_file() else None,
        "components_sha256": None,
        "manifest_sha256": None,
        "signoff_sha256": None,
        "report_sha256": None,
        "fresh_verdict_sha256": None,
    }

    # ---- signoff markdown (independent parse) -----------------------------
    signoff = parse_signoff(signoff_path)
    hashes["signoff_sha256"] = signoff["sha256"]
    checks.add("signoff_present", signoff["exists"], str(signoff_path))
    checks.add(
        "signoff_record_section",
        not any("record section not found" in e for e in signoff["row_errors"]),
        "; ".join(signoff["row_errors"]) or "record section found",
    )

    rows = signoff["rows"]
    row_keys = [r["key"] for r in rows]
    row_statuses = [r["status"] for r in rows]
    checks.add(
        "signoff_table_12_canonical_rows",
        len(rows) == 12 and row_keys == GATE_KEYS and [r["number"] for r in rows] == list(range(1, 13)),
        f"len={len(rows)} keys={row_keys}",
    )
    bad_row_status = [(r["number"], r["status"]) for r in rows if r["status"] not in ALLOWED_GATE_STATUSES]
    checks.add("signoff_table_status_values", not bad_row_status, f"bad={bad_row_status}")

    # ---- verdict JSON ------------------------------------------------------
    verdict_obj, err = load_json(verdict_path)
    if err or not isinstance(verdict_obj, dict):
        checks.add("verdict_json_valid", False, err or "verdict is not a JSON object")
        return _finish(checks, summary, hashes, root, verdict_path, evidence_dir, fresh_verdict_path,
                       report_path, signoff, None)
    checks.add("verdict_json_valid", True, str(verdict_path))
    vroot = verdict_obj.get("verdict") if isinstance(verdict_obj.get("verdict"), dict) else {}
    vstatus = vroot.get("status")
    vexit = vroot.get("exit_code")
    summary.update({
        "verdict_status": vstatus,
        "exit_code": vexit,
        "release_ready": vroot.get("release_ready"),
        "host_checks_passed": vroot.get("host_checks_passed"),
        "blockers": len(vroot.get("blockers") or []) if isinstance(vroot.get("blockers"), list) else None,
    })

    checks.add("verdict_schema", verdict_obj.get("schema") == SCHEMA_VERDICT,
               f"schema={verdict_obj.get('schema')!r}")
    tree = verdict_obj.get("tree") if isinstance(verdict_obj.get("tree"), dict) else {}
    head = tree.get("head")
    checks.add(
        "verdict_tree_clean",
        tree.get("dirty") is False and isinstance(head, str) and HEX40_RE.match(head.lower()) is not None,
        f"dirty={tree.get('dirty')!r} head={head!r}",
    )
    summary["verdict_tree_head"] = head
    summary["verdict_tree_branch"] = tree.get("branch")

    if require_fresh_evidence:
        fresh_ev = check_evidence_freshness(root, head, expect_head=expect_head)
        summary["evidence_freshness"] = fresh_ev
        checks.add(
            "evidence_fresh_vs_current_tree",
            fresh_ev["ok"],
            "; ".join(fresh_ev["errors"]) if fresh_ev["errors"]
            else f"verdict_head={fresh_ev['verdict_tree_head']} head={fresh_ev['current_head']} "
                 f"allowed_after={len(fresh_ev['allowed_changes'])}",
        )

    # evidence_integrity binding of signoff
    inputs = verdict_obj.get("inputs") if isinstance(verdict_obj.get("inputs"), dict) else {}
    checks.add(
        "signoff_sha_matches_verdict_inputs",
        inputs.get("signoff_sha256") == hashes["signoff_sha256"]
        and hashes["signoff_sha256"] is not None,
        f"inputs={inputs.get('signoff_sha256')!r} actual={hashes['signoff_sha256']!r}",
    )

    # ---- components.json ---------------------------------------------------
    comp_path = evidence_dir / "components.json"
    comp_obj, err = load_json(comp_path)
    if err or not isinstance(comp_obj, dict):
        checks.add("components_json_valid", False, err or "components.json is not an object")
        comp_obj = {}
    else:
        checks.add("components_json_valid", True, str(comp_path))
        hashes["components_sha256"] = sha256_file(comp_path)
    checks.add("components_schema", comp_obj.get("schema") == SCHEMA_COMPONENTS,
               f"schema={comp_obj.get('schema')!r}")
    comp_list = comp_obj.get("components") if isinstance(comp_obj.get("components"), list) else []
    comp_ids = [c.get("id") for c in comp_list if isinstance(c, dict)]
    checks.add(
        "components_required_ids",
        comp_ids == HOST_COMPONENT_IDS,
        f"ids={comp_ids}",
    )
    bad_comp_status = [(c.get("id"), c.get("status")) for c in comp_list
                       if not isinstance(c, dict) or c.get("status") not in ALLOWED_COMPONENT_STATUSES]
    checks.add("components_statuses_valid", not bad_comp_status and len(comp_list) == 13,
               f"bad={bad_comp_status} n={len(comp_list)}")
    comp_status = {c.get("id"): c.get("status") for c in comp_list if isinstance(c, dict)}
    summary["components"] = comp_status
    summary["non_pass_components"] = [k for k in HOST_COMPONENT_IDS if comp_status.get(k) != "PASS"]

    # ---- evidence manifest -------------------------------------------------
    man_path = evidence_dir / "evidence_manifest.json"
    man, err = load_json(man_path)
    if err or not isinstance(man, dict):
        checks.add("manifest_json_valid", False, err or "manifest is not an object")
        man = {}
    else:
        checks.add("manifest_json_valid", True, str(man_path))
        hashes["manifest_sha256"] = sha256_file(man_path)
    checks.add("manifest_schema", man.get("schema") == SCHEMA_MANIFEST,
               f"schema={man.get('schema')!r}")
    man_files = man.get("files") if isinstance(man.get("files"), list) else []
    checks.add("manifest_file_count_consistent",
               len(man_files) > 0 and man.get("file_count") == len(man_files),
               f"file_count={man.get('file_count')!r} entries={len(man_files)}")

    listed = {}
    schemas_bad, dup, actual_bytes_bad, actual_sha_bad, missing_files, unsafe = [], [], [], [], [], []
    for i, entry in enumerate(man_files):
        if not isinstance(entry, dict):
            schemas_bad.append(f"entries[{i}] not object")
            continue
        rel = entry.get("path")
        if not safe_rel(rel):
            unsafe.append(rel)
            continue
        if rel in listed:
            dup.append(rel)
            continue
        sha = norm_sha(entry.get("sha256"))
        size = entry.get("bytes")
        if sha is None or not isinstance(size, int) or isinstance(size, bool) or size < 0:
            schemas_bad.append(rel)
            continue
        listed[rel] = {"path": rel, "bytes": size, "sha256": sha}
        fp = contained(evidence_dir, rel)
        if fp is None or not fp.is_file():
            missing_files.append(rel)
            continue
        if fp.stat().st_size != size:
            actual_bytes_bad.append(f"{rel}:{size}!={fp.stat().st_size}")
        if sha256_file(fp) != sha:
            actual_sha_bad.append(rel)
    checks.add("manifest_entries_schema", not schemas_bad and not unsafe and not dup,
               f"bad_schema={schemas_bad[:5]} unsafe={unsafe[:5]} dup={dup[:5]}")
    checks.add("manifest_files_exist", not missing_files, f"missing={missing_files[:5]}")
    checks.add("manifest_files_bytes_match", not actual_bytes_bad, f"mismatch={actual_bytes_bad[:5]}")
    checks.add("manifest_files_sha256_match", not actual_sha_bad, f"mismatch={actual_sha_bad[:5]}")

    actual_files = set()
    if evidence_dir.is_dir():
        for p in evidence_dir.rglob("*"):
            if p.is_file():
                actual_files.add(p.relative_to(evidence_dir).as_posix())
    manifest_names = set(listed.keys())
    unlisted = sorted(actual_files - manifest_names - {"evidence_manifest.json"})
    missing_from_disk = sorted((manifest_names - {"components.json"}) - actual_files)
    checks.add("manifest_covers_evidence_dir", not unlisted,
               f"unlisted={unlisted[:5]}")
    checks.add("manifest_listed_files_on_disk", not missing_from_disk,
               f"missing={missing_from_disk[:5]}")
    summary["evidence_files_in_manifest"] = len(listed)
    summary["evidence_dir_file_count"] = len(actual_files)

    if require_fresh_evidence:
        prov = check_evidence_commit_provenance(root, head, evidence_dir, list(listed.keys()))
        summary["evidence_provenance"] = prov
        checks.add(
            "evidence_committed_at_or_after_verdict_head",
            prov["ok"],
            "; ".join(prov["errors"][:3]) if prov["errors"]
            else f"files={prov['files_checked']} anchors={sorted(prov['anchors'])} "
                 f"older_manifest_files={len(prov['older_manifest_files'])}",
        )

    # components.json anchor list
    ev_files_obj = comp_obj.get("evidence_files")
    anchor_entries = []
    if isinstance(ev_files_obj, list):
        anchor_entries = ev_files_obj
    elif isinstance(ev_files_obj, dict):
        for rel, meta in ev_files_obj.items():
            if isinstance(meta, dict):
                item = dict(meta)
                item.setdefault("path", rel)
            else:
                item = {"path": rel, "sha256": meta}
            anchor_entries.append(item)
    elif ev_files_obj is not None:
        checks.add("components_evidence_files_valid", False,
                   f"evidence_files type={type(ev_files_obj).__name__}")
    ef_bad, ef_unsafe, ef_missing, ef_sha, ef_bytes = [], [], [], [], []
    ef_listed = {}
    for entry in anchor_entries:
        if not isinstance(entry, dict):
            ef_bad.append(repr(entry))
            continue
        rel = entry.get("path")
        if not safe_rel(rel):
            ef_unsafe.append(rel)
            continue
        if rel in ef_listed:
            ef_bad.append(f"dup:{rel}")
            continue
        fp = contained(evidence_dir, rel)
        if fp is None or not fp.is_file():
            ef_missing.append(rel)
            continue
        size = fp.stat().st_size
        actual_sha = sha256_file(fp)
        ef_listed[rel] = {"bytes": size, "sha256": actual_sha}
        if "bytes" in entry and entry.get("bytes") != size:
            ef_bytes.append(rel)
        if "sha256" in entry and norm_sha(entry.get("sha256")) != actual_sha:
            ef_sha.append(rel)
    checks.add("components_evidence_files_valid",
               not (ef_bad or ef_unsafe or ef_missing or ef_sha or ef_bytes),
               f"bad={ef_bad[:5]} unsafe={ef_unsafe[:5]} missing={ef_missing[:5]} "
               f"sha={ef_sha[:5]} bytes={ef_bytes[:5]}")
    # conflicts between the two anchors
    conflicts = []
    for rel, meta in ef_listed.items():
        if rel in listed and (listed[rel]["bytes"] != meta["bytes"] or listed[rel]["sha256"] != meta["sha256"]):
            conflicts.append(rel)
    checks.add("evidence_anchors_consistent", not conflicts,
               f"conflicts={conflicts[:5]}")
    anchors = dict(listed)
    for rel, meta in ef_listed.items():
        anchors.setdefault(rel, meta)
    checks.add("evidence_has_anchor", bool(anchors) and any(
        (evidence_dir / rel).is_file() for rel in anchors), f"anchors={len(anchors)}")

    # ---- components.json evidence paths -----------------------------------
    comp_ev_bad, comp_ev_unanchored = [], []
    comp_evidence_paths = {}
    for c in comp_list:
        if not isinstance(c, dict):
            continue
        cid = c.get("id")
        ev = c.get("evidence")
        paths = []
        if not isinstance(ev, list):
            comp_ev_bad.append(f"{cid}:evidence-not-list")
            ev = []
        for item in ev:
            if isinstance(item, str):
                rel, pinned = item, None
            elif isinstance(item, dict):
                rel, pinned = item.get("path"), item.get("sha256")
            else:
                comp_ev_bad.append(f"{cid}:bad-entry")
                continue
            paths.append(rel)
            fp = contained(evidence_dir, rel) if safe_rel(rel) else None
            if fp is None or not fp.is_file():
                comp_ev_bad.append(f"{cid}:{rel}")
                continue
            if rel not in anchors:
                comp_ev_unanchored.append(f"{cid}:{rel}")
            if pinned is not None and norm_sha(pinned) != sha256_file(fp):
                comp_ev_bad.append(f"{cid}:pinned-sha:{rel}")
        comp_evidence_paths[cid] = paths
    checks.add("components_evidence_paths_exist", not comp_ev_bad,
               f"issues={comp_ev_bad[:6]}")
    checks.add("components_evidence_anchored", not comp_ev_unanchored,
               f"unanchored={comp_ev_unanchored[:6]}")

    # ---- verdict components -----------------------------------------------
    vcomps_list = verdict_obj.get("components") if isinstance(verdict_obj.get("components"), list) else []
    vcomps = {}
    vcomp_order = []
    for c in vcomps_list:
        if not isinstance(c, dict) or not isinstance(c.get("id"), str):
            continue
        vcomp_order.append(c.get("id"))
        vcomps[c.get("id")] = c
    checks.add(
        "verdict_components_required",
        len(vcomps_list) == 14 and sorted(vcomp_order) == sorted(VERDICT_COMPONENT_IDS)
        and len(set(vcomp_order)) == 14,
        f"ids={vcomp_order}",
    )
    vcomp_status = {cid: c.get("status") for cid, c in vcomps.items() if cid != "evidence_integrity"}
    status_mismatch = {
        cid: (vcomp_status.get(cid), comp_status.get(cid))
        for cid in HOST_COMPONENT_IDS if vcomp_status.get(cid) != comp_status.get(cid)
    }
    checks.add("verdict_components_match_components_json", not status_mismatch and len(vcomp_status) == 13,
               f"mismatch={status_mismatch}")
    bad_vstatus = [(cid, c.get("status")) for cid, c in vcomps.items()
                   if c.get("status") not in ALLOWED_COMPONENT_STATUSES]
    checks.add("verdict_components_statuses_valid", not bad_vstatus, f"bad={bad_vstatus}")

    # evidence_integrity verdict binding
    ei = vcomps.get("evidence_integrity") if isinstance(vcomps.get("evidence_integrity"), dict) else {}
    ei_details = ei.get("details") if isinstance(ei.get("details"), dict) else {}
    ei_verified = ei_details.get("verified_files") if isinstance(ei_details.get("verified_files"), dict) else {}
    expected_verified = {rel: meta["sha256"] for rel, meta in listed.items()}
    ei_ok = (
        ei.get("status") == "PASS"
        and ei_details.get("anchored") is True
        and ei_details.get("components_sha256") == hashes["components_sha256"]
        and ei_details.get("manifest_sha256") == hashes["manifest_sha256"]
        and {k: norm_sha(v) for k, v in ei_verified.items()} == expected_verified
    )
    checks.add("verdict_evidence_integrity_binding", ei_ok,
               f"status={ei.get('status')!r} anchored={ei_details.get('anchored')!r} "
               f"components_sha_match={ei_details.get('components_sha256') == hashes['components_sha256']} "
               f"manifest_sha_match={ei_details.get('manifest_sha256') == hashes['manifest_sha256']} "
               f"verified_files={len(ei_verified)}/{len(expected_verified)}")

    # verdict component evidence_paths anchored & present
    v_ev_bad, v_ev_unanchored = [], []
    for cid in VERDICT_COMPONENT_IDS:
        c = vcomps.get(cid)
        if not isinstance(c, dict):
            continue
        paths = c.get("evidence_paths")
        if paths is None:
            continue
        if not isinstance(paths, list):
            v_ev_bad.append(f"{cid}:not-list")
            continue
        for rel in paths:
            fp = contained(evidence_dir, rel) if safe_rel(rel) else None
            if fp is None or not fp.is_file():
                v_ev_bad.append(f"{cid}:{rel}")
            if rel not in anchors:
                v_ev_unanchored.append(f"{cid}:{rel}")
    checks.add("verdict_component_evidence_paths_exist", not v_ev_bad,
               f"issues={v_ev_bad[:6]}")
    checks.add("verdict_component_evidence_paths_anchored", not v_ev_unanchored,
               f"unanchored={v_ev_unanchored[:6]}")

    # ---- verdict blockers & status/flag truth table -----------------------
    blockers = vroot.get("blockers") if isinstance(vroot.get("blockers"), list) else None
    blockers_ok = blockers is not None and all(isinstance(b, str) and b.strip() for b in blockers)
    checks.add("verdict_blockers_well_formed", blockers_ok,
               f"n={len(blockers) if blockers is not None else 'n/a'}")
    blocker_list = blockers or []

    all_host_pass = (
        all(comp_status.get(cid) == "PASS" for cid in HOST_COMPONENT_IDS)
        and all(vcomp_status.get(cid) == "PASS" for cid in HOST_COMPONENT_IDS)
        and ei.get("status") == "PASS"
    )
    status_matches_table = {
        cid: (comp_status.get(cid) != "PASS")
        for cid in HOST_COMPONENT_IDS
    }

    # ---- console gate rows -------------------------------------------------
    cg = verdict_obj.get("console_gates") if isinstance(verdict_obj.get("console_gates"), dict) else {}
    cg_rows = cg.get("rows") if isinstance(cg.get("rows"), list) else []
    cg_keys = [r.get("key") for r in cg_rows if isinstance(r, dict)]
    cg_statuses = [r.get("status") for r in cg_rows if isinstance(r, dict)]
    cg_numbers = [r.get("number") for r in cg_rows if isinstance(r, dict)]
    rows_shape_ok = (
        len(cg_rows) == 12 and cg_keys == GATE_KEYS and cg_numbers == list(range(1, 13))
        and all(s in ALLOWED_GATE_STATUSES for s in cg_statuses)
    )
    checks.add("verdict_console_gate_rows", rows_shape_ok,
               f"len={len(cg_rows)} keys={cg_keys} statuses={cg_statuses}")
    gates_pass = sum(1 for s in cg_statuses if s == "PASS")
    gates_pending = sum(1 for s in cg_statuses if s == "PENDING")
    gates_fail = sum(1 for s in cg_statuses if s == "FAIL")
    counts_ok = (
        cg.get("gates_pass") == gates_pass
        and cg.get("gates_pending") == gates_pending
        and cg.get("gates_fail") == gates_fail
        and gates_pass + gates_pending + gates_fail == 12
    )
    checks.add("verdict_console_gate_counts", counts_ok,
               f"declared=({cg.get('gates_pass')},{cg.get('gates_pending')},{cg.get('gates_fail')}) "
               f"rows=({gates_pass},{gates_pending},{gates_fail})")
    pending_keys = [k for k, s in zip(cg_keys, cg_statuses) if s == "PENDING"]
    checks.add("verdict_console_pending_list",
               vroot.get("console_pending") == pending_keys,
               f"verdict={vroot.get('console_pending')} rows={pending_keys}")
    truth_errors = cg.get("truth_errors") if isinstance(cg.get("truth_errors"), list) else []
    checks.add("verdict_console_truth_errors_shape",
               isinstance(cg.get("truth_errors"), list),
               f"truth_errors={truth_errors[:5]} n={len(truth_errors)}")

    # ---- independent run-dir verification when a PASS is claimed ----------
    run_path = None
    if run_dir_arg is not None:
        run_path = run_dir_arg if run_dir_arg.is_absolute() else (root / run_dir_arg)
    else:
        cand = None
        if isinstance(inputs.get("run_dir"), str) and inputs.get("run_dir") not in ("", "None", "none"):
            cand = inputs.get("run_dir")
        rmeta = cg.get("run_dir") if isinstance(cg.get("run_dir"), dict) else {}
        if not cand and isinstance(rmeta.get("run_dir"), str) and rmeta.get("run_dir") not in ("", "None", "none"):
            cand = rmeta.get("run_dir")
        if cand:
            p = Path(cand)
            run_path = p if p.is_absolute() else (root / p)
    if run_path is not None:
        run_indep = verify_run_dir(run_path)
    else:
        run_indep = {
            "provided": False, "path": None, "ok": False,
            "errors": ["no --run-dir supplied and none recorded in verdict"],
            "manifest_sha256": None, "run_id": None, "files_checked": 0,
        }
    summary["run_dir"] = {
        "path": run_indep.get("path"),
        "verified": run_indep["ok"],
        "manifest_sha256": run_indep.get("manifest_sha256"),
    }

    # sign-off doc row statuses must match verdict rows
    checks.add(
        "signoff_table_matches_verdict",
        row_keys == cg_keys and row_statuses == cg_statuses,
        f"doc={list(zip(row_keys, row_statuses))} verdict={list(zip(cg_keys, cg_statuses))}",
    )
    checks.add(
        "verdict_console_run_dir_verified_consistent",
        bool(cg.get("run_dir_verified")) == bool(run_indep["ok"]),
        f"verdict={cg.get('run_dir_verified')!r} independent={run_indep['ok']} errors={run_indep['errors'][:3]}",
    )
    # if PASS rows exist, run dir must verify and verified_ref must match manifest sha
    pass_row_issues = []
    if gates_pass > 0:
        if not run_indep["ok"]:
            pass_row_issues.append("PASS row(s) without verified run-dir")
        if not cg.get("run_dir_verified"):
            pass_row_issues.append("run_dir_verified is false")
        if truth_errors:
            pass_row_issues.append(f"truth_errors non-empty: {truth_errors[:2]}")
        for r in rows:
            if r["status"] == "PASS":
                ref = norm_sha(r["verified_ref"])
                if ref is None:
                    pass_row_issues.append(f"row {r['number']} PASS ref={r['verified_ref']!r}")
                elif run_indep["ok"] and ref != run_indep["manifest_sha256"]:
                    pass_row_issues.append(f"row {r['number']} ref != run manifest sha")
    checks.add("verdict_pass_rows_backed", not pass_row_issues,
               f"issues={pass_row_issues[:6]}")

    checks.add("verdict_truth_errors_block", not truth_errors or vstatus == "BLOCKED",
               f"truth_errors={len(truth_errors)} status={vstatus!r}")
    checks.add("verdict_pass_rows_no_truth_errors", gates_pass == 0 or not truth_errors,
               f"gates_pass={gates_pass} truth_errors={len(truth_errors)}")

    # ---- sign-off record consistency --------------------------------------
    rec_placeholders = signoff["record_placeholder_fields"]
    rec_missing = signoff["record_missing_fields"]
    rec_complete = signoff["record_complete"]
    ph_decl = cg.get("record_placeholder_fields")
    miss_decl = cg.get("record_missing_fields")
    checks.add(
        "signoff_record_placeholder_fields_match",
        isinstance(ph_decl, list) and sorted(ph_decl) == sorted(rec_placeholders),
        f"doc={rec_placeholders} verdict={ph_decl}",
    )
    checks.add(
        "signoff_record_missing_fields_match",
        (not isinstance(miss_decl, list) and not rec_missing) or (isinstance(miss_decl, list) and sorted(miss_decl) == sorted(rec_missing)),
        f"doc={rec_missing} verdict={miss_decl}",
    )
    checks.add(
        "signoff_record_complete_consistent",
        cg.get("record_complete") == rec_complete,
        f"doc={rec_complete} verdict={cg.get('record_complete')!r} invalid={signoff['record_invalid_fields']}",
    )
    # record values filled where present must bind to the verified run
    rec_fields = signoff["record_fields"]
    binding_issues = []
    if gates_pass > 0 and run_indep["ok"]:
        ev_man = strip_md(rec_fields.get("Evidence manifest SHA-256", ""))
        if ev_man and not is_placeholder_cell(ev_man) and ev_man.lower() != run_indep["manifest_sha256"]:
            binding_issues.append("record manifest sha != run manifest sha")
        run_id_field = strip_md(rec_fields.get("Run ID", ""))
        if run_id_field and not is_placeholder_cell(run_id_field) and run_id_field != (run_indep.get("run_id") or ""):
            binding_issues.append("record run id != run run_id")
    checks.add("signoff_record_run_binding", not binding_issues, f"issues={binding_issues}")
    checks.add(
        "signoff_record_not_premature",
        not rec_complete or (gates_pass == 12 and gates_pending == 0 and gates_fail == 0 and run_indep["ok"]),
        f"record_complete={rec_complete} gates=({gates_pass},{gates_pending},{gates_fail}) run_ok={run_indep['ok']}",
    )

    # ---- derived console status and overall verdict -----------------------
    if truth_errors or gates_fail > 0:
        exp_console = "BLOCKED" if truth_errors else "FAIL"
    elif gates_pass == 12 and run_indep["ok"]:
        exp_console = "PASS"
    elif gates_pass == 0 and gates_pending == 12:
        exp_console = "PENDING"
    elif gates_pass > 0 and gates_pending > 0 and run_indep["ok"]:
        exp_console = "PARTIAL"
    else:
        exp_console = "BLOCKED"
    checks.add("verdict_console_status_consistent", cg.get("status") == exp_console,
               f"verdict={cg.get('status')!r} derived={exp_console!r}")

    # blockers must cover non-PASS host components
    missing_blockers = []
    for cid in HOST_COMPONENT_IDS:
        if comp_status.get(cid) != "PASS":
            if not any(cid in b for b in blocker_list):
                missing_blockers.append(cid)
    checks.add("verdict_blockers_cover_nonpass_components", not missing_blockers,
               f"missing={missing_blockers}")

    # derive overall status per the documented gate contract
    if blocker_list or not all_host_pass or exp_console in ("BLOCKED", "FAIL"):
        exp_status, exp_exit = "BLOCKED", 2
    elif gates_pass == 12 and run_indep["ok"] and rec_complete:
        exp_status, exp_exit = "RELEASE_READY", 0
    elif gates_pending > 0 and exp_console in ("PENDING", "PARTIAL") and not pass_row_issues:
        exp_status, exp_exit = "PENDING_CONSOLE", 3
    else:
        exp_status, exp_exit = "BLOCKED", 2

    status_issues = []
    if vstatus not in STATUS_TO_EXIT:
        status_issues.append(f"unknown status {vstatus!r}")
    if vexit != STATUS_TO_EXIT.get(vstatus) or vexit != exp_exit:
        status_issues.append(f"exit={vexit!r} expected {STATUS_TO_EXIT.get(vstatus)} derived {exp_exit}")
    if vroot.get("release_ready") is not (vstatus == "RELEASE_READY"):
        status_issues.append(f"release_ready={vroot.get('release_ready')!r}")
    if vstatus in ("RELEASE_READY", "PENDING_CONSOLE") and blocker_list:
        status_issues.append("blockers must be empty for RELEASE_READY/PENDING_CONSOLE")
    if vstatus == "RELEASE_READY" and (
        not all_host_pass or gates_pass != 12 or gates_pending != 0 or gates_fail != 0
        or not run_indep["ok"] or not rec_complete or truth_errors
    ):
        status_issues.append("RELEASE_READY preconditions not met")
    if vstatus == "PENDING_CONSOLE" and (
        not all_host_pass or gates_fail != 0 or truth_errors or pass_row_issues
    ):
        status_issues.append("PENDING_CONSOLE preconditions not met")
    if vstatus == "BLOCKED" and exp_status != "BLOCKED":
        status_issues.append(f"derived status is {exp_status}")
    if vstatus in ("BLOCKED", "PENDING_CONSOLE") and vroot.get("release_ready") is not False:
        status_issues.append("not release_ready must be false")
    checks.add("verdict_status_exit_truthful", not status_issues,
               f"status={vstatus!r} exit={vexit!r} derived={exp_status}({exp_exit}) issues={status_issues}")

    hcp = vroot.get("host_checks_passed")
    hcp_issues = []
    if hcp is True and not (all_host_pass and not truth_errors):
        hcp_issues.append("host_checks_passed=true without all host components PASS / no truth errors")
    if hcp is False and all_host_pass and not truth_errors and not blocker_list:
        hcp_issues.append("host_checks_passed=false while all host components PASS and no blockers")
    if vstatus in ("RELEASE_READY", "PENDING_CONSOLE") and hcp is not True:
        hcp_issues.append("host_checks_passed must be true for host-passing verdict")
    if vstatus == "BLOCKED" and hcp is True and not all_host_pass:
        hcp_issues.append("host_checks_passed=true on BLOCKED with non-PASS host components")
    checks.add("verdict_host_checks_flag_consistent", not hcp_issues, f"issues={hcp_issues}")

    if observed_exit_code is not None:
        checks.add("verdict_observed_exit_code_matches", observed_exit_code == vexit,
                   f"observed={observed_exit_code} verdict={vexit}")

    # ---- signoff no unbacked PASS -----------------------------------------
    doc_pass = [r for r in rows if r["status"] == "PASS"]
    doc_pass_issues = []
    for r in doc_pass:
        if not run_indep["ok"]:
            doc_pass_issues.append(f"row {r['number']} PASS without verified run-dir")
        ref = norm_sha(r["verified_ref"])
        if ref is None:
            doc_pass_issues.append(f"row {r['number']} PASS missing manifest sha ref")
        elif run_indep["ok"] and ref != run_indep["manifest_sha256"]:
            doc_pass_issues.append(f"row {r['number']} ref != verified manifest sha")
        if not rec_complete:
            doc_pass_issues.append(f"row {r['number']} PASS with incomplete signoff record")
    checks.add("signoff_no_unbacked_pass", not doc_pass_issues,
               f"pass_rows={len(doc_pass)} issues={doc_pass_issues[:6]}")

    # ---- optional fresh verdict comparison --------------------------------
    if fresh_verdict_path is not None:
        fresh, ferr = load_json(fresh_verdict_path)
        if ferr or not isinstance(fresh, dict):
            checks.add("fresh_verdict_json_valid", False, ferr or "not an object")
        else:
            checks.add("fresh_verdict_json_valid", True, str(fresh_verdict_path))
            hashes["fresh_verdict_sha256"] = sha256_file(fresh_verdict_path)
            froot = fresh.get("verdict") if isinstance(fresh.get("verdict"), dict) else {}
            ftree = fresh.get("tree") if isinstance(fresh.get("tree"), dict) else {}
            fresh_issues = []
            if fresh.get("schema") != SCHEMA_VERDICT:
                fresh_issues.append(f"schema={fresh.get('schema')!r}")
            for key in ("status", "exit_code", "release_ready", "host_checks_passed",
                        "blockers", "console_pending"):
                if froot.get(key) != vroot.get(key):
                    fresh_issues.append(f"verdict.{key} differs")
            fcomps = {c.get("id"): c.get("status") for c in (fresh.get("components") or [])
                      if isinstance(c, dict)}
            if fcomps != {cid: vcomps.get(cid, {}).get("status") for cid in VERDICT_COMPONENT_IDS}:
                fresh_issues.append("component statuses differ")
            fcg = fresh.get("console_gates") if isinstance(fresh.get("console_gates"), dict) else {}
            frows = [(r.get("key"), r.get("status")) for r in (fcg.get("rows") or []) if isinstance(r, dict)]
            crows = [(r.get("key"), r.get("status")) for r in cg_rows if isinstance(r, dict)]
            if frows != crows:
                fresh_issues.append("console rows differ")
            for key in ("gates_pass", "gates_pending", "gates_fail", "status", "truth_errors",
                        "record_complete", "run_dir_verified"):
                if fcg.get(key) != cg.get(key):
                    fresh_issues.append(f"console_gates.{key} differs")
            if (fresh.get("inputs") or {}).get("signoff_sha256") != (inputs.get("signoff_sha256")):
                fresh_issues.append("inputs.signoff_sha256 differs")
            checks.add("fresh_verdict_matches_committed", not fresh_issues, f"issues={fresh_issues}")
            fresh_tree_issues = []
            if ftree.get("dirty") is not False:
                fresh_tree_issues.append(f"dirty={ftree.get('dirty')!r}")
            fhead = ftree.get("head")
            if not isinstance(fhead, str) or HEX40_RE.match(fhead.lower()) is None:
                fresh_tree_issues.append(f"head={fhead!r}")
            if expect_head and (not isinstance(fhead, str) or fhead.lower() != expect_head.lower()):
                fresh_tree_issues.append(f"head={fhead!r} != expect {expect_head!r}")
            checks.add("fresh_verdict_clean_tree", not fresh_tree_issues,
                       f"issues={fresh_tree_issues}")
        summary["fresh_verdict_path"] = str(fresh_verdict_path)
    summary["head_expected"] = expect_head

    # ---- optional report checks -------------------------------------------
    if report_path is not None:
        if not report_path.is_file():
            checks.add("report_present", False, f"not found: {report_path}")
        else:
            checks.add("report_present", True, str(report_path))
            hashes["report_sha256"] = sha256_file(report_path)
            data = report_path.read_bytes()
            text = data.decode("utf-8", errors="replace")
            headings = ["## Summary", "## Changes", "## Verification"]
            if require_report_findings:
                headings += ["## Findings", "## Handoff"]
            missing_headings = [h for h in headings if h.lower() not in text.lower()]
            checks.add("report_headings", not missing_headings,
                       f"missing={missing_headings}")
            checks.add("report_min_bytes", len(data) >= min_report_bytes,
                       f"bytes={len(data)} min={min_report_bytes}")
            unchecked = [i + 1 for i, line in enumerate(text.splitlines())
                         if re.match(r"^\s*-\s*\[\s*\]\s+", line)]
            checks.add("report_no_unchecked_boxes", not unchecked,
                       f"lines={unchecked[:5]}")

    return _finish(checks, summary, hashes, root, verdict_path, evidence_dir, fresh_verdict_path,
                   report_path, signoff, verdict_obj)


def _finish(checks, summary, hashes, root, verdict_path, evidence_dir, fresh_verdict_path,
            report_path, signoff, verdict_obj):
    failures = checks.failures
    result = {
        "schema": "dgps4.p95.bundle-verification.v1",
        "tool": "verify_p95_bundle_agent27.py",
        "root": str(root),
        "verdict_path": str(verdict_path),
        "evidence_dir": str(evidence_dir),
        "signoff_path": str(signoff["path"]),
        "fresh_verdict_path": str(fresh_verdict_path) if fresh_verdict_path else None,
        "report_path": str(report_path) if report_path else None,
        "overall_pass": not failures,
        "check_count": len(checks.items),
        "passed_count": len(checks.items) - len(failures),
        "failed_count": len(failures),
        "failures": failures,
        "checks": checks.items,
        "summary": summary,
        "hashes": hashes,
        "verdict_generated_utc": (verdict_obj or {}).get("generated_utc") if isinstance(verdict_obj, dict) else None,
    }
    return result


# ---------------------------------------------------------------------------
# synthetic selftest fixtures (machinery only; never hardware evidence)
# ---------------------------------------------------------------------------

def _mk_json_bytes(obj) -> bytes:
    return (json.dumps(obj, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _write_json(path: Path, obj) -> bytes:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = _mk_json_bytes(obj)
    path.write_bytes(data)
    return data


def _gate_name(index: int, key: str) -> str:
    return f"Selftest gate {index} ({key})"


def _signoff_text(gates_status, verified_refs, complete_record, manifest_sha, run_id="selftest-run"):
    lines = [
        "# PS4 hardware release sign-off (selftest fixture)",
        "",
        "| # | Gate | Status | Required evidence | Verified run / manifest SHA-256 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for i, (key, status) in enumerate(zip(GATE_KEYS, gates_status), start=1):
        ref = verified_refs.get(key, "-")
        lines.append(f"| {i} | {_gate_name(i, key)} | {status} | selftest fixture only | {ref} |")
    lines += [
        "",
        "## Hardware release sign-off record (selftest fixture)",
        "",
        "| Field | Value |",
        "| --- | --- |",
    ]
    if complete_record:
        values = {
            "Run ID": run_id,
            "Date (UTC)": "2026-12-30T00:00:00Z",
            "Console model / firmware": "selftest-console",
            "GoldHEN build / exploit entry": "selftest-build",
            "Artifact IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg SHA-256": "1" * 64,
            "Artifact drunken_goddess.elf SHA-256 (if used)": "2" * 64,
            "Evidence manifest SHA-256": manifest_sha or ("3" * 64),
            "Startup profile": "full-startup",
            "device_run.py evaluate overall": "PASS (exit 0)",
            "device_run.py signoff --strict": "exit 0",
            "Open risks / follow-ups": "none",
            "Signed off by": "selftest-operator",
        }
    else:
        values = {
            "Run ID": "`<run-id>`",
            "Date (UTC)": "`<YYYY-MM-DDTHH:MM:SSZ>`",
            "Console model / firmware": "`<CUH-xxxx / exact FW>`",
            "GoldHEN build / exploit entry": "`<version / entry>`",
            "Artifact IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg SHA-256": "`<64 hex>`",
            "Artifact drunken_goddess.elf SHA-256 (if used)": "`<64 hex>`",
            "Evidence manifest SHA-256": "`<64 hex>`",
            "Startup profile": "`full-startup` (release required)",
            "device_run.py evaluate overall": "`<PASS>` (exit 0)",
            "device_run.py signoff --strict": "`<exit 0>`",
            "Open risks / follow-ups": "`<list>`",
            "Signed off by": "`<operator / integrator>`",
        }
    for field in RECORD_FIELD_EXPECTED:
        lines.append(f"| {field} | {values[field]} |")
    lines += ["", "## Change log", "", "| Date | Task | Change |", "| --- | --- | --- |", ""]
    return "\n".join(lines)


def make_fixture(root: Path, mode: str = "blocked"):
    """Create a synthetic candidate tree for verify_root() selftests.

    Modes: ``blocked`` (parity_original BLOCKED, 12 PENDING gates),
    ``pending_console`` (all 13 host components PASS, 12 PENDING gates),
    ``release_ready`` (all PASS + synthetic verified run-dir + complete record).
    """
    if mode not in ("blocked", "pending_console", "release_ready"):
        raise ValueError(f"unknown fixture mode {mode!r}")
    root = Path(root)
    ev_dir = root / "analysis" / "release_gate" / "final"
    ev_dir.mkdir(parents=True, exist_ok=True)

    sample_bytes = b'{"fixture":"selftest-evidence"}\n'
    (ev_dir / "sample.json").write_bytes(sample_bytes)
    sample_sha = sha256_bytes(sample_bytes)

    parity_status = "BLOCKED" if mode == "blocked" else "PASS"
    comp_list = []
    for cid in HOST_COMPONENT_IDS:
        status = parity_status if cid == "parity_original" else "PASS"
        comp_list.append({
            "id": cid,
            "status": status,
            "summary": f"selftest {cid}",
            "blockers": ["selftest blocker"] if status != "PASS" else [],
            "evidence": [{"path": "sample.json", "sha256": sample_sha}],
            "details": {},
        })
    comp_obj = {
        "schema": SCHEMA_COMPONENTS,
        "generated_utc": "2026-12-30T00:00:00Z",
        "tree_label": f"selftest {mode}",
        "components": comp_list,
        "evidence_files": [{"path": "sample.json", "bytes": len(sample_bytes), "sha256": sample_sha}],
    }
    comp_bytes = _write_json(ev_dir / "components.json", comp_obj)
    comp_sha = sha256_bytes(comp_bytes)
    man_obj = {
        "schema": SCHEMA_MANIFEST,
        "generated_utc": "2026-12-30T00:00:00Z",
        "file_count": 2,
        "files": [
            {"path": "components.json", "bytes": len(comp_bytes), "sha256": comp_sha},
            {"path": "sample.json", "bytes": len(sample_bytes), "sha256": sample_sha},
        ],
    }
    _write_json(ev_dir / "evidence_manifest.json", man_obj)
    manifest_sha = sha256_file(ev_dir / "evidence_manifest.json")

    run_dir = None
    run_manifest_sha = None
    if mode == "release_ready":
        run_dir = root / "analysis" / "release_gate" / "selftest_run"
        run_dir.mkdir(parents=True, exist_ok=True)
        run_ev = b"selftest telemetry evidence\n"
        (run_dir / "telemetry.log").write_bytes(run_ev)
        run_ev_sha = sha256_bytes(run_ev)
        run_man = {
            "schema": SCHEMA_DEVICE_MANIFEST,
            "generated_at": "2026-12-30T00:00:00Z",
            "run_id": "selftest-run",
            "file_count": 1,
            "files": [{"path": "telemetry.log", "bytes": len(run_ev), "sha256": run_ev_sha}],
        }
        _write_json(run_dir / "evidence_manifest.json", run_man)
        run_manifest_sha = sha256_file(run_dir / "evidence_manifest.json")
        run_rec = {
            "schema": SCHEMA_RUN_RECORD,
            "run_id": "selftest-run",
            "host": "selftest",
            "created_at": "2026-12-30T00:00:00Z",
            "evaluated_at": "2026-12-30T00:00:00Z",
            "full_startup": True,
            "overall": "pass",
            "summary": {"pass": 10, "fail": 0, "pending": 0, "total": 10},
            "manifest": {"status": "ok", "checked": 1, "missing": 0, "mismatched": 0,
                         "extra": 0, "sha256": run_manifest_sha},
            "subsystems": {key: {"status": "pass"} for key in DEVICE_SUBSYSTEMS},
        }
        _write_json(run_dir / "run_record.json", run_rec)

    if mode == "release_ready":
        gates_status = ["PASS"] * 12
        verified_refs = {key: run_manifest_sha for key in GATE_KEYS}
        complete_record = True
    else:
        gates_status = ["PENDING"] * 12
        verified_refs = {}
        complete_record = False
    signoff_text = _signoff_text(gates_status, verified_refs, complete_record, run_manifest_sha)
    signoff_path = root / "docs" / "ps4" / "release_signoff.md"
    signoff_path.parent.mkdir(parents=True, exist_ok=True)
    signoff_path.write_text(signoff_text, encoding="utf-8")
    signoff_sha = sha256_file(signoff_path)

    if mode == "blocked":
        vstatus, vexit = "BLOCKED", 2
        ready, hcp = False, False
        blockers = ["[parity_original] selftest blocker"]
    elif mode == "pending_console":
        vstatus, vexit = "PENDING_CONSOLE", 3
        ready, hcp = False, True
        blockers = []
    else:
        vstatus, vexit = "RELEASE_READY", 0
        ready, hcp = True, True
        blockers = []

    signoff_parsed = parse_signoff(signoff_path)
    rows = [
        {"number": i, "gate": _gate_name(i, key), "key": key, "status": status}
        for i, (key, status) in enumerate(zip(GATE_KEYS, gates_status), start=1)
    ]
    gpass = gates_status.count("PASS")
    gpend = gates_status.count("PENDING")
    gfail = gates_status.count("FAIL")
    if mode == "release_ready":
        cg_status = "PASS"
        run_meta = {
            "run_dir": str(run_dir), "provided": True, "ok": True,
            "manifest_checked": 1, "manifest_sha256": run_manifest_sha,
            "run_id": "selftest-run", "overall": "pass",
            "summary": {"pass": 10, "fail": 0, "pending": 0, "total": 10},
            "record_complete": True, "errors": [], "hardening_notes": [],
        }
    else:
        cg_status = "PENDING"
        run_meta = {
            "run_dir": "None", "provided": False, "ok": False,
            "manifest_checked": 0, "manifest_sha256": None, "run_id": "",
            "overall": "", "summary": {}, "record_complete": False,
            "errors": ["no --run-dir supplied"], "hardening_notes": [],
        }
    vcomps = [{
        "id": "evidence_integrity",
        "status": "PASS",
        "summary": f"selftest verified {len(man_obj['files'])} file(s)",
        "blockers": [],
        "evidence_paths": ["components.json"],
        "details": {
            "anchored": True,
            "components_sha256": comp_sha,
            "manifest_sha256": manifest_sha,
            "verified_files": {e["path"]: e["sha256"] for e in man_obj["files"]},
        },
    }]
    for c in comp_list:
        vcomps.append({
            "id": c["id"],
            "status": c["status"],
            "summary": c["summary"],
            "blockers": c["blockers"],
            "evidence_paths": [e["path"] for e in c["evidence"]],
            "details": {},
        })
    verdict = {
        "schema": SCHEMA_VERDICT,
        "generated_utc": "2026-12-30T00:00:00Z",
        "tree": {
            "head": "a" * 40,
            "branch": f"selftest-{mode}",
            "dirty": False,
            "error": "",
            "label": f"selftest {mode}",
        },
        "evidence_dir": "analysis/release_gate/final",
        "inputs": {
            "root": ".",
            "evidence_dir": "analysis/release_gate/final",
            "artifact_dir": None,
            "bundle_dir": None,
            "run_dir": str(run_dir) if run_dir else None,
            "signoff_sha256": signoff_sha,
        },
        "components": vcomps,
        "console_gates": {
            "status": cg_status,
            "gates_pass": gpass,
            "gates_pending": gpend,
            "gates_fail": gfail,
            "rows": rows,
            "record_complete": complete_record,
            "record_placeholder_fields": signoff_parsed["record_placeholder_fields"],
            "record_missing_fields": signoff_parsed["record_missing_fields"],
            "run_dir_verified": bool(complete_record and mode == "release_ready"),
            "run_dir": run_meta,
            "truth_errors": [],
        },
        "verdict": {
            "status": vstatus,
            "exit_code": vexit,
            "release_ready": ready,
            "host_checks_passed": hcp,
            "blockers": blockers,
            "console_pending": [k for k, s in zip(GATE_KEYS, gates_status) if s == "PENDING"],
            "advisories": [],
        },
    }
    _write_json(root / "analysis" / "release_gate" / "final_verdict.json", verdict)
    return {
        "root": root,
        "evidence_dir": ev_dir,
        "verdict_path": root / "analysis" / "release_gate" / "final_verdict.json",
        "signoff_path": signoff_path,
        "run_dir": run_dir,
        "manifest_sha256": manifest_sha,
        "run_manifest_sha256": run_manifest_sha,
    }


def _fail_ids(result):
    return {f["id"] for f in result["failures"]}


def run_selftest(verbose: bool = True) -> int:
    cases = []

    def record(name, ok, detail=""):
        cases.append((name, bool(ok), detail))

    with tempfile.TemporaryDirectory(prefix="p95_verify_agent27_") as td:
        base = Path(td)

        # 1. valid BLOCKED fixture
        fx = make_fixture(base / "blocked", "blocked")
        res = verify_root(fx["root"])
        record("valid_blocked_fixture_passes", res["overall_pass"],
               f"failures={[f['id'] for f in res['failures']]}")

        # 2. valid PENDING_CONSOLE fixture
        fx = make_fixture(base / "pending", "pending_console")
        res = verify_root(fx["root"])
        record("valid_pending_console_fixture_passes", res["overall_pass"],
               f"failures={[f['id'] for f in res['failures']]}")

        # 3. valid RELEASE_READY fixture (synthetic verified run dir + complete record)
        fx = make_fixture(base / "ready", "release_ready")
        res = verify_root(fx["root"], expect_head="a" * 40)
        record("valid_ready_fixture_with_verified_run_dir_passes", res["overall_pass"],
               f"failures={[f['id'] for f in res['failures']]}")

        # 4. tampered evidence bytes
        fx = make_fixture(base / "tamper", "blocked")
        (fx["evidence_dir"] / "sample.json").write_bytes(b"tampered\n")
        res = verify_root(fx["root"])
        record("tampered_evidence_file_fails",
               not res["overall_pass"] and "manifest_files_sha256_match" in _fail_ids(res)
               and "manifest_files_bytes_match" in _fail_ids(res),
               f"failures={[f['id'] for f in res['failures']]}")

        # 5. extra unlisted evidence file
        fx = make_fixture(base / "unlisted", "blocked")
        (fx["evidence_dir"] / "extra.bin").write_bytes(b"x")
        res = verify_root(fx["root"])
        record("extra_unlisted_file_fails",
               not res["overall_pass"] and "manifest_covers_evidence_dir" in _fail_ids(res),
               f"failures={[f['id'] for f in res['failures']]}")

        # 6. path traversal in manifest
        fx = make_fixture(base / "traversal", "blocked")
        man_path = fx["evidence_dir"] / "evidence_manifest.json"
        man = json.loads(man_path.read_text(encoding="utf-8"))
        man["files"].append({"path": "../escape.json", "bytes": 0, "sha256": "0" * 64})
        man["file_count"] = len(man["files"])
        write_json(man_path, man)
        res = verify_root(fx["root"])
        record("manifest_path_traversal_fails",
               not res["overall_pass"] and "manifest_entries_schema" in _fail_ids(res),
               f"failures={[f['id'] for f in res['failures']]}")

        # 7. forged RELEASE_READY verdict on blocked evidence
        fx = make_fixture(base / "forged_ready", "blocked")
        vp = fx["verdict_path"]
        v = json.loads(vp.read_text(encoding="utf-8"))
        v["verdict"].update({"status": "RELEASE_READY", "exit_code": 0,
                             "release_ready": True, "host_checks_passed": True,
                             "blockers": [], "console_pending": []})
        for row in v["console_gates"]["rows"]:
            row["status"] = "PASS"
        v["console_gates"].update({"status": "PASS", "gates_pass": 12,
                                   "gates_pending": 0, "gates_fail": 0,
                                   "record_complete": True, "run_dir_verified": True})
        write_json(vp, v)
        res = verify_root(fx["root"])
        ids = _fail_ids(res)
        record("forged_ready_verdict_fails",
               not res["overall_pass"] and "verdict_status_exit_truthful" in ids
               and "verdict_pass_rows_backed" in ids
               and "signoff_table_matches_verdict" in ids,
               f"failures={sorted(ids)}")

        # 8. forged PASS row without verified run dir (rows/verdict/signoff all claim one PASS)
        fx = make_fixture(base / "forged_pass_row", "pending_console")
        vp = fx["verdict_path"]
        v = json.loads(vp.read_text(encoding="utf-8"))
        v["console_gates"]["rows"][0]["status"] = "PASS"
        v["console_gates"].update({"status": "BLOCKED", "gates_pass": 1, "gates_pending": 11,
                                   "gates_fail": 0, "truth_errors": []})
        v["verdict"].update({"status": "BLOCKED", "exit_code": 2, "release_ready": False,
                             "host_checks_passed": True,
                             "blockers": ["[console] PASS row without verified run"]})
        v["verdict"]["console_pending"] = [r["key"] for r in v["console_gates"]["rows"]
                                           if r["status"] == "PENDING"]
        write_json(vp, v)
        sp = fx["signoff_path"]
        sp.write_text(sp.read_text(encoding="utf-8").replace(
            f"| 1 | {_gate_name(1, 'boot')} | PENDING | selftest fixture only | - |",
            f"| 1 | {_gate_name(1, 'boot')} | PASS | selftest fixture only | {'f' * 64} |"),
            encoding="utf-8")
        v["inputs"]["signoff_sha256"] = sha256_file(sp)
        write_json(vp, v)
        res = verify_root(fx["root"])
        ids = _fail_ids(res)
        record("forged_pass_row_without_run_dir_fails",
               not res["overall_pass"] and "verdict_pass_rows_backed" in ids
               and "signoff_no_unbacked_pass" in ids,
               f"failures={sorted(ids)}")

        # 9. component status mismatch between verdict and components.json
        fx = make_fixture(base / "comp_mismatch", "blocked")
        v = json.loads(fx["verdict_path"].read_text(encoding="utf-8"))
        for c in v["components"]:
            if c["id"] == "parity_original":
                c["status"] = "PASS"
                c["blockers"] = []
        write_json(fx["verdict_path"], v)
        res = verify_root(fx["root"])
        record("component_status_mismatch_fails",
               not res["overall_pass"] and "verdict_components_match_components_json" in _fail_ids(res),
               f"failures={[f['id'] for f in res['failures']]}")

        # 10. blocker removed while component non-PASS
        fx = make_fixture(base / "blocker_missing", "blocked")
        v = json.loads(fx["verdict_path"].read_text(encoding="utf-8"))
        v["verdict"]["blockers"] = []
        write_json(fx["verdict_path"], v)
        res = verify_root(fx["root"])
        record("missing_blocker_for_nonpass_component_fails",
               not res["overall_pass"] and "verdict_blockers_cover_nonpass_components" in _fail_ids(res),
               f"failures={[f['id'] for f in res['failures']]}")

        # 11. dirty tree
        fx = make_fixture(base / "dirty", "blocked")
        v = json.loads(fx["verdict_path"].read_text(encoding="utf-8"))
        v["tree"]["dirty"] = True
        write_json(fx["verdict_path"], v)
        res = verify_root(fx["root"])
        record("dirty_tree_fails",
               not res["overall_pass"] and "verdict_tree_clean" in _fail_ids(res),
               f"failures={[f['id'] for f in res['failures']]}")

        # 12. fresh verdict mismatch + matching fresh verdict
        fx = make_fixture(base / "fresh", "blocked")
        res = verify_root(fx["root"], fresh_verdict_path=fx["verdict_path"], expect_head="a" * 40)
        record("matching_fresh_verdict_passes", res["overall_pass"],
               f"failures={[f['id'] for f in res['failures']]}")
        other = make_fixture(base / "fresh_other", "pending_console")
        res = verify_root(fx["root"], fresh_verdict_path=other["verdict_path"])
        record("mismatched_fresh_verdict_fails",
               not res["overall_pass"] and "fresh_verdict_matches_committed" in _fail_ids(res),
               f"failures={[f['id'] for f in res['failures']]}")

        # 13. signoff sha mismatch
        fx = make_fixture(base / "signoff_sha", "blocked")
        v = json.loads(fx["verdict_path"].read_text(encoding="utf-8"))
        v["inputs"]["signoff_sha256"] = "0" * 64
        write_json(fx["verdict_path"], v)
        res = verify_root(fx["root"])
        record("signoff_sha_mismatch_fails",
               not res["overall_pass"] and "signoff_sha_matches_verdict_inputs" in _fail_ids(res),
               f"failures={[f['id'] for f in res['failures']]}")

        # 14. observed exit code mismatch
        fx = make_fixture(base / "exit", "blocked")
        res = verify_root(fx["root"], observed_exit_code=0)
        record("observed_exit_code_mismatch_fails",
               not res["overall_pass"] and "verdict_observed_exit_code_matches" in _fail_ids(res),
               f"failures={[f['id'] for f in res['failures']]}")

        # 15. complete record without PASS gates is premature
        fx = make_fixture(base / "premature", "blocked")
        complete_text = _signoff_text(["PENDING"] * 12, {}, True, None)
        fx["signoff_path"].write_text(complete_text, encoding="utf-8")
        v = json.loads(fx["verdict_path"].read_text(encoding="utf-8"))
        v["inputs"]["signoff_sha256"] = sha256_file(fx["signoff_path"])
        write_json(fx["verdict_path"], v)
        res = verify_root(fx["root"])
        record("premature_complete_signoff_record_fails",
               not res["overall_pass"] and "signoff_record_not_premature" in _fail_ids(res),
               f"failures={[f['id'] for f in res['failures']]}")

        # 16. tampered ready run-dir manifest / extra file
        fx = make_fixture(base / "ready_tamper", "release_ready")
        (fx["run_dir"] / "extra.log").write_bytes(b"extra")
        res = verify_root(fx["root"])
        record("run_dir_extra_file_fails",
               not res["overall_pass"] and "verdict_console_run_dir_verified_consistent" in _fail_ids(res),
               f"failures={[f['id'] for f in res['failures']]}")

        # 17. ready fixture but row ref does not match manifest sha
        fx = make_fixture(base / "ready_bad_ref", "release_ready")
        sp = fx["signoff_path"]
        txt = sp.read_text(encoding="utf-8")
        # replace only the first verified_ref cell (row 1)
        old = f"| 1 | {_gate_name(1, 'boot')} | PASS | selftest fixture only | {fx['run_manifest_sha256']} |"
        new = f"| 1 | {_gate_name(1, 'boot')} | PASS | selftest fixture only | {'e' * 64} |"
        sp.write_text(txt.replace(old, new), encoding="utf-8")
        v = json.loads(fx["verdict_path"].read_text(encoding="utf-8"))
        v["inputs"]["signoff_sha256"] = sha256_file(sp)
        write_json(fx["verdict_path"], v)
        res = verify_root(fx["root"])
        record("ready_verified_ref_mismatch_fails",
               not res["overall_pass"] and "verdict_pass_rows_backed" in _fail_ids(res),
               f"failures={[f['id'] for f in res['failures']]}")

        # 18. manifest wrong schema
        fx = make_fixture(base / "bad_schema", "blocked")
        mp = fx["evidence_dir"] / "evidence_manifest.json"
        man = json.loads(mp.read_text(encoding="utf-8"))
        man["schema"] = "wrong.schema/1"
        write_json(mp, man)
        res = verify_root(fx["root"])
        record("manifest_wrong_schema_fails",
               not res["overall_pass"] and "manifest_schema" in _fail_ids(res),
               f"failures={[f['id'] for f in res['failures']]}")

    passed = sum(1 for _, ok, _ in cases if ok)
    if verbose:
        for name, ok, detail in cases:
            print(f"{'PASS' if ok else 'FAIL'} {name} {detail}")
        print(f"SELFTEST {passed}/{len(cases)} cases passed")
    return 0 if passed == len(cases) else 1


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv=None) -> int:
    default_root = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser(
        description="Independent p95 release-gate verdict/evidence bundle verifier (agent-27)")
    parser.add_argument("--root", default=str(default_root),
                        help="candidate repository root (default: repo containing this tool)")
    parser.add_argument("--verdict", default=None,
                        help="verdict JSON (default: <root>/analysis/release_gate/final_verdict.json)")
    parser.add_argument("--evidence-dir", default=None,
                        help="evidence bundle dir (default: <root>/analysis/release_gate/final)")
    parser.add_argument("--signoff", default=None,
                        help="sign-off markdown (default: <root>/docs/ps4/release_signoff.md)")
    parser.add_argument("--fresh-verdict", default=None,
                        help="fresh gate rerun verdict JSON for semantic comparison")
    parser.add_argument("--run-dir", default=None,
                        help="device evidence run directory to verify (fallback: path in verdict)")
    parser.add_argument("--expect-head", default=None,
                        help="expected 40-hex candidate commit (fresh verdict clean-tree check; "
                             "with --require-fresh-evidence also the candidate HEAD tip)")
    parser.add_argument("--require-fresh-evidence", action="store_true",
                        help="fail if the committed verdict tree.head is not an ancestor of the "
                             "candidate HEAD, if non-evidence/report files changed after it, or if "
                             "evidence anchors were committed before the verdict tree head "
                             "(stale/forged head)")
    parser.add_argument("--observed-exit", type=int, default=None,
                        help="exit code observed from the committed verdict's gate run")
    parser.add_argument("--report", default=None, help="optional task/helper report file to check")
    parser.add_argument("--min-report-bytes", type=int, default=400)
    parser.add_argument("--require-report-findings", action="store_true",
                        help="also require ## Findings and ## Handoff headings in report")
    parser.add_argument("--json-out", default=None, help="write verification JSON to this path")
    parser.add_argument("--quiet", action="store_true", help="suppress human summary")
    parser.add_argument("--selftest", action="store_true",
                        help="run synthetic positive/negative-control selftests and exit")
    args = parser.parse_args(argv)

    if args.selftest:
        return run_selftest(verbose=not args.quiet)

    result = verify_root(
        Path(args.root),
        verdict_path=Path(args.verdict) if args.verdict else None,
        evidence_dir=Path(args.evidence_dir) if args.evidence_dir else None,
        signoff_path=Path(args.signoff) if args.signoff else None,
        fresh_verdict_path=Path(args.fresh_verdict) if args.fresh_verdict else None,
        run_dir=Path(args.run_dir) if args.run_dir else None,
        expect_head=args.expect_head,
        observed_exit_code=args.observed_exit,
        report_path=Path(args.report) if args.report else None,
        min_report_bytes=args.min_report_bytes,
        require_report_findings=args.require_report_findings,
        require_fresh_evidence=args.require_fresh_evidence,
    )
    if args.json_out:
        write_json(Path(args.json_out), result)
    if not args.quiet:
        status = "PASS" if result["overall_pass"] else "FAIL"
        s = result["summary"]
        print(f"P95 BUNDLE VERIFY (agent-27): {status} "
              f"checks={result['passed_count']}/{result['check_count']} "
              f"failed={result['failed_count']}")
        if "verdict_status" in s:
            print(f"  verdict: {s.get('verdict_status')} (exit {s.get('exit_code')}), "
                  f"release_ready={s.get('release_ready')}, "
                  f"host_checks_passed={s.get('host_checks_passed')}, "
                  f"blockers={s.get('blockers')}")
            print(f"  non-PASS components: {s.get('non_pass_components')}")
        for f in result["failures"]:
            print(f"  FAIL {f['id']}: {f['detail']}")
    return 0 if result["overall_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
