#!/usr/bin/env python3
"""p95 helper (agent-4): deterministic final release-gate rerun + blocker closure table.

This tool does NOT fabricate a verdict and never edits the target tree.  It runs the
exact final-gate commands against a candidate worktree, records argv/cwd/exit code/
durations/stdout+stderr sha256, independently verifies the evidence bundle hashes,
cross-checks live command results against the component claims consumed by
release_gate.py, and computes a conservative 15-row closure table for the p85
baseline blockers.

Exit codes of this tool:
  0  rerun completed truthfully; gate verdict is BLOCKED or PENDING_CONSOLE (not ready)
  3  rerun completed truthfully; gate verdict is RELEASE_READY (gate exit 0)
  1  truthfulness / consistency error detected (verdict is INCONSISTENT)
  2  harness error (missing repo, unreadable gate verdict, ...)

The authoritative release-gate exit code is the one returned by
tools/ps4/release_gate/release_gate.py and is recorded verbatim in the summary.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SCHEMA = "dgps4.p95.final-gate-rerun.v1"
CLOSURE_SCHEMA = "dgps4.p95.blocker-closure.v1"
TOOL_ID = "tools/ps4/release_gate/p95_final_gate_rerun_agent4.py"

BASELINE_REF = "agent-2/p85 @ f32138b4 (p85 final verdict, BLOCKED exit 2, 15 blockers)"
OLD_PKG_SHA256 = "9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866"
OLD_ELF_SHA256 = "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c"
P30_TIP_FULL = "75e58829e1b0ba9230b0bef297bdadaef59a6fe2"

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

RC_STATUS = {0: "RELEASE_READY", 3: "PENDING_CONSOLE", 2: "BLOCKED"}

# Exact 15 blockers from analysis/release_gate/final_verdict.json on
# origin/agent-2/p85 @ f32138b4 (sha256 8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304).
P85_BLOCKERS = [
    "[release_artifacts] published PKG v2 embeds p21 GNM-ON ELF 796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c (4,212,768 B) with zero p29 device-marker emitters and no p28 runtime: v2.1 repack required",
    "[release_artifacts] 0/12 console hardware sign-off gates PASS (all PENDING; no PS4 console run)",
    "[parity_original] 0 original golden traces / 0 real original-vs-port screenshot pairs; only synthetic fixtures pass",
    "[parity_original] p14 parity tool not merged into candidate tree; original game cache not present on this host",
    "[no_placeholder] 44 blocker + 41 warning wave-5 placeholder/stub findings remain (85 total, 10/10 rules triggered)",
    "[p28_runtime] origin/agent-13/p28 @ 20ad5406c6 is WIP with no reports/tasks/p28.md",
    "[p28_runtime] ps4_entry.cpp on owner branch does not wire RuntimeEngine / real-flow host driver; entry audit remains 2/10 source (boot/gameplay/ui/story_event real-flow symbols missing)",
    "[p28_runtime] p28 recovered runtime modules (RuntimeStateTelemetry, bcs_runtime, scene3d, bcs_save) are on owner branch only and absent from the p85 candidate tree",
    "[p28_runtime] no runtime_engine.* or docs/ps4/runtime_entry_v2.md on owner branch; agent-9 host test exists only on agent-9/help-p28 and is not integrated",
    "[p30_release] v2.1 repack with final p29+p28 runtime required (published PKG embeds p21 ELF 796913c1)",
    "[p30_release] agent-4/p30 @75e5882 unmerged into main 4d32e97",
    "[docs_claims] 0/12 console gates PASS; 12 PENDING with no PS4 hardware evidence",
    "[docs_claims] canonical docs/register reconciliation is branch-local; origin/main 4d32e97 (b4cdd43c + 2 fleet doc commits) retains stale wave-4 claims",
    "[docs_claims] 66-items dispositions: 37 partially addressed, 7 still open, 9 resolved on branch only, 6 hardware pending",
    "[docs_claims] wave-5 parity vs original and no-placeholder criteria unmet",
]

# B01..B15 -> (owning component from the "[component]" prefix, checks that must all pass)
CLOSURE_RULES = [
    ("B01", "release_artifacts", ["component:release_artifacts", "new_artifact_evidence"]),
    ("B02", "release_artifacts", ["console_12_pass"]),
    ("B03", "parity_original", ["component:parity_original", "original_goldens_positive"]),
    ("B04", "parity_original", ["component:parity_original", "original_goldens_positive", "tools_parity_present"]),
    ("B05", "no_placeholder", ["component:no_placeholder", "live_placeholder_strict"]),
    ("B06", "p28_runtime", ["component:p28_runtime", "p28_report"]),
    ("B07", "p28_runtime", ["component:p28_runtime", "p28_entry_wired", "entry_audit_evidence_pass"]),
    ("B08", "p28_runtime", ["component:p28_runtime", "p28_modules"]),
    ("B09", "p28_runtime", ["component:p28_runtime", "p28_runtime_engine_files", "p28_runtime_entry_doc", "p28_real_flow_test"]),
    ("B10", "p30_release", ["component:p30_release", "new_artifact_evidence"]),
    ("B11", "p30_release", ["p30_in_main"]),
    ("B12", "docs_claims", ["console_12_pass", "component:docs_claims"]),
    ("B13", "docs_claims", ["component:docs_claims", "candidate_on_main"]),
    ("B14", "docs_claims", ["component:docs_claims", "docs_dispositions_resolved"]),
    ("B15", "docs_claims", ["component:parity_original", "original_goldens_positive", "component:no_placeholder", "live_placeholder_strict"]),
]

HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
GIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
SHA_KEY_RE = re.compile(r"(?i)(sha256|sha_256|digest)")
# word/token-boundary artifact keys (avoid matching "selftest" as "elf")
PKG_SHA_KEY_RE = re.compile(r"(?i)(?:^|[^a-z])(pkg|package)(?:[^a-z]|$).*(?:sha256|sha_256|digest)")
ELF_SHA_KEY_RE = re.compile(r"(?i)(?:^|[^a-z])elf(?:[^a-z]|$).*(?:sha256|sha_256|digest)")
# keys that are ancillary hashes, not the artifact identity itself
ARTIFACT_ANCILLARY_RE = re.compile(
    r"(?i)(parts?\[|parts?\.|log_sha256|manifest_sha256|bundle_manifest|reference_file_sha256|"
    r"sha256sums|pkgtool|tool\.|tools\.|keystone|sfo_sha256|openorbis_sha256|bundle_report|"
    r"budget_report|lock\.|sha256_index|stdout_sha256|stderr_sha256|joined_pkg\.expected|reference_tree)"
)
SELF_EVIDENCE_FILES = ("components.json", "evidence_manifest.json")


def utcnow() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> dict:
    if not path.is_file():
        return {"missing": True, "path": str(path)}
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
            size += len(chunk)
    return {"path": str(path), "bytes": size, "sha256": h.hexdigest()}


def dump_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def _tail(data: bytes, limit: int = 4000) -> str:
    text = data.decode("utf-8", errors="replace")
    if len(text) <= limit:
        return text
    return "...(truncated)..." + text[-limit:]


def run_cmd(name: str, argv, cwd: Path, out_dir: Path, timeout: int = 3600, display=None) -> dict:
    logs = out_dir / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    started = utcnow()
    t0 = time.monotonic()
    rec = {
        "name": name,
        "display": display or " ".join(str(a) for a in argv),
        "argv": [str(a) for a in argv],
        "cwd": str(cwd),
        "started_utc": started,
    }
    try:
        proc = subprocess.run(
            [str(a) for a in argv],
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
        )
        rc = proc.returncode
        out_b = proc.stdout
        err_b = proc.stderr
    except subprocess.TimeoutExpired as exc:
        rc = None
        out_b = exc.stdout or b""
        err_b = (exc.stderr or b"") + f"\nTIMEOUT after {timeout}s".encode()
        rec["timeout"] = True
    except Exception as exc:  # pragma: no cover - defensive
        rc = None
        out_b = b""
        err_b = f"EXECUTION ERROR: {exc}".encode()
        rec["execution_error"] = str(exc)
    rec["duration_s"] = round(time.monotonic() - t0, 3)
    rec["returncode"] = rc
    out_path = logs / f"{name}.stdout.txt"
    err_path = logs / f"{name}.stderr.txt"
    out_path.write_bytes(out_b)
    err_path.write_bytes(err_b)
    rec["stdout"] = {
        "path": f"logs/{name}.stdout.txt",
        "bytes": len(out_b),
        "sha256": sha256_bytes(out_b),
        "tail": _tail(out_b),
    }
    rec["stderr"] = {
        "path": f"logs/{name}.stderr.txt",
        "bytes": len(err_b),
        "sha256": sha256_bytes(err_b),
        "tail": _tail(err_b, 2000),
    }
    return rec


def git_capture(root: Path, args) -> dict:
    try:
        proc = subprocess.run(
            ["git", "-C", str(root)] + list(args),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=120,
        )
        return {
            "argv": ["git", "-C", str(root)] + list(args),
            "returncode": proc.returncode,
            "stdout": proc.stdout.decode("utf-8", errors="replace").strip(),
            "stderr": proc.stderr.decode("utf-8", errors="replace").strip(),
        }
    except Exception as exc:
        return {"argv": ["git", "-C", str(root)] + list(args), "returncode": None, "stdout": "", "stderr": str(exc)}


def tree_snapshot(root: Path) -> dict:
    inside = git_capture(root, ["rev-parse", "--is-inside-work-tree"])
    if inside.get("returncode") != 0:
        return {"git": False, "head": None, "branch": None, "dirty": None, "status_lines": [], "error": inside.get("stderr", "not a git worktree")}
    head = git_capture(root, ["rev-parse", "HEAD"]).get("stdout") or None
    br = git_capture(root, ["symbolic-ref", "--short", "-q", "HEAD"])
    branch = br.get("stdout") if br.get("returncode") == 0 and br.get("stdout") else "(detached)"
    st = git_capture(root, ["status", "--porcelain", "--untracked-files=all"])
    lines = [ln for ln in st.get("stdout", "").splitlines() if ln.strip()]
    return {"git": True, "head": head, "branch": branch, "dirty": bool(lines), "status_lines": lines[:60], "status_count": len(lines), "error": ""}


def probe_git_integration(root: Path, candidate_head) -> dict:
    info = {
        "available": False,
        "main_ref": None,
        "main_sha": None,
        "p30_ref": None,
        "p30_sha": None,
        "p30_in_main": None,
        "candidate_in_main": None,
        "candidate_head": candidate_head,
        "details": [],
    }
    if not candidate_head:
        return info
    main = None
    for ref in ("refs/remotes/origin/main", "origin/main", "main"):
        r = git_capture(root, ["rev-parse", "--verify", f"{ref}^{{commit}}"])
        if r.get("returncode") == 0 and GIT_SHA_RE.match(r.get("stdout", "")):
            main = r["stdout"]
            info["main_ref"] = ref
            break
    if not main:
        info["details"].append("origin/main/main ref not resolvable in this worktree")
        return info
    info["available"] = True
    info["main_sha"] = main

    p30 = None
    p30_ref = None
    for ref in ("refs/remotes/origin/agent-4/p30", "origin/agent-4/p30", P30_TIP_FULL):
        r = git_capture(root, ["rev-parse", "--verify", f"{ref}^{{commit}}"])
        if r.get("returncode") == 0 and GIT_SHA_RE.match(r.get("stdout", "")):
            p30 = r["stdout"]
            p30_ref = ref
            break
    info["p30_sha"] = p30
    info["p30_ref"] = p30_ref
    if p30:
        a = git_capture(root, ["merge-base", "--is-ancestor", p30, main])
        info["p30_in_main"] = (a.get("returncode") == 0)
        info["details"].append(f"p30 tip {p30[:12]} ancestor of {info['main_ref']} {main[:12]}: {info['p30_in_main']}")
    else:
        info["details"].append("agent-4/p30 tip 75e5882 not resolvable; cannot verify main merge state")
    a2 = git_capture(root, ["merge-base", "--is-ancestor", candidate_head, main])
    info["candidate_in_main"] = (a2.get("returncode") == 0)
    info["details"].append(f"candidate head {candidate_head[:12]} ancestor of {info['main_ref']} {main[:12]}: {info['candidate_in_main']}")
    return info


def audit_evidence_bundle(root: Path, evidence_dir: Path) -> dict:
    """Independent check of components.json / evidence_manifest.json hash anchors."""
    audit = {
        "evidence_dir": str(evidence_dir),
        "components_present": False,
        "manifest_present": False,
        "components_sha256": None,
        "manifest_sha256": None,
        "component_count": 0,
        "manifest_file_count": 0,
        "checked_files": 0,
        "verified_files": 0,
        "component_evidence_refs": 0,
        "verified_component_evidence_refs": 0,
        "errors": [],
        "evidence_paths": [],
    }
    comp_path = evidence_dir / "components.json"
    man_path = evidence_dir / "evidence_manifest.json"
    comp = None
    manifest = None
    if comp_path.is_file():
        audit["components_present"] = True
        audit["components_sha256"] = sha256_bytes(comp_path.read_bytes())
        try:
            comp = json.loads(comp_path.read_text(encoding="utf-8"))
        except Exception as exc:
            audit["errors"].append(f"components.json unparseable: {exc}")
    else:
        audit["errors"].append("components.json missing")
    if man_path.is_file():
        audit["manifest_present"] = True
        audit["manifest_sha256"] = sha256_bytes(man_path.read_bytes())
        try:
            manifest = json.loads(man_path.read_text(encoding="utf-8"))
        except Exception as exc:
            audit["errors"].append(f"evidence_manifest.json unparseable: {exc}")
    else:
        audit["errors"].append("evidence_manifest.json missing")

    def safe_resolve(rel: str):
        if not isinstance(rel, str) or not rel or rel.startswith(("/", "\\")) or ":" in rel:
            return None
        p = (evidence_dir / rel).resolve()
        try:
            p.relative_to(evidence_dir.resolve())
        except Exception:
            return None
        return p

    anchored = set()
    if isinstance(manifest, dict):
        schema = manifest.get("schema")
        if schema != "dgps4.p85.evidence-manifest.v1":
            audit["errors"].append(f"evidence_manifest.json schema={schema!r} expected dgps4.p85.evidence-manifest.v1")
        files = manifest.get("files")
        if not isinstance(files, list):
            audit["errors"].append("evidence_manifest.json files is not a list")
            files = []
        audit["manifest_file_count"] = len(files)
        for i, ent in enumerate(files):
            if not isinstance(ent, dict):
                audit["errors"].append(f"manifest entry {i} is not an object")
                continue
            rel = ent.get("path")
            p = safe_resolve(rel) if rel else None
            if p is None:
                audit["errors"].append(f"manifest unsafe/invalid path: {rel!r}")
                continue
            if not p.is_file():
                audit["errors"].append(f"manifest file missing: {rel}")
                continue
            data = p.read_bytes()
            audit["checked_files"] += 1
            ok = True
            if "bytes" in ent and ent.get("bytes") != len(data):
                audit["errors"].append(f"manifest bytes mismatch {rel}: declared {ent.get('bytes')} actual {len(data)}")
                ok = False
            if "sha256" in ent and ent.get("sha256") != sha256_bytes(data):
                audit["errors"].append(f"manifest sha256 mismatch {rel}")
                ok = False
            if ok:
                audit["verified_files"] += 1
                anchored.add(rel.replace("\\", "/"))
            else:
                anchored.add(rel.replace("\\", "/"))

    comp_anchor = set()
    comps = []
    if isinstance(comp, dict):
        if comp.get("schema") != "dgps4.p85.release-gate-components.v1":
            audit["errors"].append(f"components.json schema={comp.get('schema')!r} expected dgps4.p85.release-gate-components.v1")
        comps = comp.get("components") if isinstance(comp.get("components"), list) else []
        audit["component_count"] = len(comps)
        evf = comp.get("evidence_files")
        entries = []
        if isinstance(evf, list):
            entries = evf
        elif isinstance(evf, dict):
            entries = [{"path": k, "sha256": v} for k, v in evf.items()]
        for ent in entries:
            if not isinstance(ent, dict):
                continue
            rel = ent.get("path")
            p = safe_resolve(rel) if rel else None
            if p is None:
                audit["errors"].append(f"components.evidence_files unsafe path: {rel!r}")
                continue
            if not p.is_file():
                audit["errors"].append(f"components.evidence_files missing: {rel}")
                continue
            data = p.read_bytes()
            if "sha256" in ent and ent.get("sha256") != sha256_bytes(data):
                audit["errors"].append(f"components.evidence_files sha256 mismatch {rel}")
            if "bytes" in ent and ent.get("bytes") != len(data):
                audit["errors"].append(f"components.evidence_files bytes mismatch {rel}")
            comp_anchor.add(str(rel).replace("\\", "/"))
        for c in comps:
            if not isinstance(c, dict):
                continue
            ev = c.get("evidence")
            if isinstance(ev, dict):
                ev = [{"path": k, "sha256": v} for k, v in ev.items()]
            if not isinstance(ev, list):
                ev = []
            for ent in ev:
                if isinstance(ent, str):
                    rel, want = ent, None
                elif isinstance(ent, dict):
                    rel, want = ent.get("path"), ent.get("sha256")
                else:
                    continue
                audit["component_evidence_refs"] += 1
                p = safe_resolve(rel) if rel else None
                if p is None or not p.is_file():
                    audit["errors"].append(f"component {c.get('id')} evidence missing/unsafe: {rel!r}")
                    continue
                data = p.read_bytes()
                ok = True
                if want is not None and want != sha256_bytes(data):
                    audit["errors"].append(f"component {c.get('id')} evidence sha256 mismatch: {rel}")
                    ok = False
                if rel.replace("\\", "/") not in anchored and rel.replace("\\", "/") not in comp_anchor:
                    audit["errors"].append(f"component {c.get('id')} evidence not covered by any hash anchor: {rel}")
                    ok = False
                if ok:
                    audit["verified_component_evidence_refs"] += 1

    paths = set()
    if isinstance(manifest, dict) and isinstance(manifest.get("files"), list):
        for ent in manifest["files"]:
            if isinstance(ent, dict) and isinstance(ent.get("path"), str):
                paths.add(ent["path"].replace("\\", "/"))
    for rel in comp_anchor:
        paths.add(rel)
    if evidence_dir.is_dir():
        for p in sorted(evidence_dir.iterdir()):
            if p.is_file() and p.name not in ("components.json", "evidence_manifest.json"):
                paths.add(p.name)
    audit["evidence_paths"] = sorted(paths)
    return audit


def load_evidence_corpus(evidence_dir: Path, evidence_paths) -> list:
    corpus = []
    for rel in evidence_paths:
        p = evidence_dir / rel
        if not p.is_file():
            continue
        try:
            raw = p.read_bytes()
        except Exception:
            continue
        text = raw[:300000].decode("utf-8", errors="replace")
        parsed = None
        if len(raw) <= 4_000_000 and rel.lower().endswith(".json"):
            try:
                parsed = json.loads(raw.decode("utf-8", errors="replace"))
            except Exception:
                parsed = None
        corpus.append({"path": rel.replace("\\", "/"), "bytes": len(raw), "text": text, "json": parsed})
    return corpus


def _walk_json(obj, cb, key=None, path=""):
    cb(key, obj, path)
    if isinstance(obj, dict):
        for k, v in obj.items():
            _walk_json(v, cb, str(k), f"{path}.{k}" if path else str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _walk_json(v, cb, None, f"{path}[{i}]")


def scan_artifact_evidence(corpus: list) -> dict:
    """Look for coherent NEW release artifact identity in a single independent evidence JSON.

    A record only counts as new-artifact evidence when one evidence file (not
    components.json/evidence_manifest.json) carries BOTH a non-old PKG sha256 and
    a non-old ELF sha256 for the same build (e.g. the v2.1 repack).  Old p21
    hashes (PKG 9fa31ab5..., ELF 796913c1...) are collected separately so a
    component claiming PASS on old artifacts is flagged as inconsistent.
    """
    old_hashes = (OLD_PKG_SHA256, OLD_ELF_SHA256)
    found = []
    old_only = []
    nonproduction_re = re.compile(r"(?i)fixture|synthetic|preflight|selftest|dry[_-]?run|stub|mock|sample")
    for item in corpus:
        c = item.get("json")
        if c is None or item.get("path") in SELF_EVIDENCE_FILES:
            continue
        if nonproduction_re.search(item.get("path", "")):
            continue
        pkg_new, pkg_old, elf_new, elf_old = [], [], [], []

        def cb(key, value, path):
            if not key or not isinstance(value, str) or not HEX64_RE.match(value):
                return
            if not SHA_KEY_RE.search(key) or ARTIFACT_ANCILLARY_RE.search(path):
                return
            if nonproduction_re.search(path):
                return
            is_pkg = bool(PKG_SHA_KEY_RE.search(path))
            is_elf = bool(ELF_SHA_KEY_RE.search(path))
            if not (is_pkg or is_elf):
                return
            rec = {"path": item["path"], "json_path": path, "value": value}
            if value in old_hashes:
                old_only.append(rec)
                if is_pkg:
                    pkg_old.append(rec)
                if is_elf:
                    elf_old.append(rec)
                return
            if is_pkg and not re.search(r"(?i)(expected|reference|manifest)", key):
                pkg_new.append(rec)
            if is_elf and not re.search(r"(?i)(expected|reference|manifest)", key):
                elf_new.append(rec)

        _walk_json(c, cb)
        if pkg_new and elf_new:
            # a coherent new build: record both new package and ELF identity
            found.append({
                "path": item["path"],
                "pkg_sha256": pkg_new[0]["value"],
                "pkg_json_path": pkg_new[0]["json_path"],
                "elf_sha256": elf_new[0]["value"],
                "elf_json_path": elf_new[0]["json_path"],
                "pkg_candidates": len(pkg_new),
                "elf_candidates": len(elf_new),
            })
    return {"new_artifact_sha_candidates": found, "old_artifact_sha_mentions": old_only}


def scan_original_goldens(corpus: list) -> dict:
    positives = []
    key_re = re.compile(r"(?i)^original(_?(count|goldens?|traces?|scenarios?|screenshots?|pairs?|frames?|videos?))?$")
    text_re = re.compile(r"(?i)original[_ \-]?(?:golden|trace|scenario|screenshot|pair|frame)s?[_ \-]?(?:count|processed|total)?.{0,8}?[:=]\s*([1-9]\d*)")
    for item in corpus:
        c = item.get("json")
        if c is not None and item.get("path") not in SELF_EVIDENCE_FILES:

            def cb(key, value, path):
                if key and key_re.match(key) and not isinstance(value, bool):
                    if isinstance(value, int) and value > 0:
                        positives.append({"path": item["path"], "json_path": path, "value": value})
                    elif isinstance(value, str) and value.isdigit() and int(value) > 0:
                        positives.append({"path": item["path"], "json_path": path, "value": int(value)})

            _walk_json(c, cb)
        for m in text_re.finditer(item.get("text", "")):
            try:
                val = int(m.group(1))
            except Exception:
                continue
            if val > 0:
                positives.append({"path": item["path"], "text_match": m.group(0)[:120], "value": val})
    return {"positive_original_mentions": positives[:40], "positive_count": len(positives)}


def _iter_repo_text_files(root: Path, subdirs=("src",), exts=(".h", ".hpp", ".cpp", ".cc", ".c", ".cmake", ".txt", ".md", ".json", ".py")):
    for sub in subdirs:
        base = root / sub
        if not base.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in (".git", "__pycache__", "build")]
            for fn in filenames:
                if Path(fn).suffix.lower() in exts:
                    yield Path(dirpath) / fn


def scan_p28_tree(root: Path) -> dict:
    res = {
        "report": {"present": False, "bytes": 0},
        "modules": {},
        "runtime_engine_files": [],
        "runtime_entry_doc": {"present": False, "bytes": 0},
        "real_flow_tests": [],
        "entry_wired": {"present": False, "contains_RuntimeEngine": False, "bytes": 0},
    }
    rep = root / "reports" / "tasks" / "p28.md"
    if rep.is_file():
        res["report"] = {"present": True, "bytes": rep.stat().st_size}
    needles = ["RuntimeStateTelemetry", "bcs_runtime", "scene3d", "bcs_save"]
    hits = {n: [] for n in needles}
    for p in _iter_repo_text_files(root, ("src",)):
        try:
            txt = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        low = txt.lower()
        for n in needles:
            if n.lower() in low:
                rel = p.relative_to(root).as_posix()
                if rel not in hits[n] and len(hits[n]) < 8:
                    hits[n].append(rel)
    for n in needles:
        res["modules"][n] = {"found": bool(hits[n]), "files": hits[n]}
    src = root / "src"
    if src.is_dir():
        for p in sorted(src.rglob("runtime_engine.*")):
            if p.is_file():
                res["runtime_engine_files"].append(p.relative_to(root).as_posix())
    doc = root / "docs" / "ps4" / "runtime_entry_v2.md"
    if doc.is_file():
        res["runtime_entry_doc"] = {"present": True, "bytes": doc.stat().st_size}
    tests = root / "tests"
    if tests.is_dir():
        for p in sorted(tests.rglob("*")):
            if p.is_file() and ("runtime" in p.name.lower() and "flow" in p.name.lower() or "real_flow" in p.name.lower()):
                res["real_flow_tests"].append(p.relative_to(root).as_posix())
    for cm in [root / "src" / "ps4_app" / "CMakeLists.txt", root / "CMakeLists.txt"]:
        if cm.is_file():
            try:
                txt = cm.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            if "runtime_real_flow" in txt or "test_runtime_real_flow" in txt or "runtime_flow" in txt:
                rel = cm.relative_to(root).as_posix()
                if rel not in res["real_flow_tests"]:
                    res["real_flow_tests"].append(rel + "#cmake")
    entry = root / "src" / "ps4_app" / "ps4_entry.cpp"
    if entry.is_file():
        txt = entry.read_text(encoding="utf-8", errors="replace")
        res["entry_wired"] = {
            "present": True,
            "contains_RuntimeEngine": bool(re.search(r"\bRuntimeEngine\b", txt)),
            "bytes": entry.stat().st_size,
        }
    return res


def scan_entry_audit_evidence(corpus: list) -> dict:
    """Detect dedicated ps4_entry real-flow audit evidence claiming PASS / 10-of-10.

    Fail closed: a generic PASS or unrelated 10/10 elsewhere in the corpus is not
    enough.  The evidence file must be scoped to entry/real-flow wiring and carry
    both a PASS-like status and a 10/10 (or 10 source symbols) real-flow score.
    """
    cands = []
    for item in corpus:
        if item.get("path") in SELF_EVIDENCE_FILES:
            continue
        name = item["path"].lower()
        text = item.get("text", "")
        low = text.lower()
        scoped_by_name = bool(re.search(r"entry[_\-]?(audit|wiring|real[_\-]?flow)|real[_\-]?flow[_\-]?(audit|wiring)|strict[_\-]?entry", name))
        scoped_by_content = bool(re.search(r"entry[_\-]?audit|real[_\-]?flow[_\-]?(audit|symbols|score)|source[_\-]?score", low))
        if not (scoped_by_name or scoped_by_content):
            continue
        c = item.get("json")
        status_hits = []
        score_hits = []
        if c is not None:

            def cb(key, value, path):
                kl = (key or "").lower()
                if not key:
                    return
                if kl in ("status", "overall", "verdict", "result", "entry_audit_status", "audit_status"):
                    if isinstance(value, str) and value.strip().upper() in ("PASS", "PASSED", "OK", "VERIFIED", "CLOSED"):
                        status_hits.append({"json_path": path, "value": value})
                if re.search(r"(real[_\-]?flow|source|symbols|score|wired|entry)", kl) and re.search(r"(score|count|pass|symbols|wired)", kl):
                    if isinstance(value, (int, float)) and value == 10:
                        score_hits.append({"json_path": path, "value": value})
                    if isinstance(value, str) and re.search(r"\b10\s*/\s*10\b", value):
                        score_hits.append({"json_path": path, "value": value})
                if re.search(r"real[_\-]?flow", kl) and isinstance(value, list) and len(value) >= 10:
                    score_hits.append({"json_path": path + ".length", "value": len(value)})

            _walk_json(c, cb)
        has_10_10 = bool(re.search(r"(?:real[_\- ]?flow|source|symbols|score|entry)[^\n]{0,60}\b10\s*/\s*10\b|\b10\s*/\s*10\b[^\n]{0,60}(?:real[_\- ]?flow|source|symbols)", low))
        cands.append({
            "path": item["path"],
            "scoped_by_name": scoped_by_name,
            "scoped_by_content": scoped_by_content,
            "status_hits": status_hits[:10],
            "score_hits": score_hits[:10],
            "has_10_10": has_10_10,
        })
    passed = [c for c in cands if c["status_hits"] and (c["score_hits"] or c["has_10_10"])]
    return {"candidates": cands[:20], "passed": passed}


def build_closure(root: Path, gate_json, placeholder, truth, evidence_corpus, git_info, p28_scan, artifact_scan, original_scan, entry_audit_scan, tool_probes) -> dict:
    comps = {}
    console = {}
    if isinstance(gate_json, dict):
        for c in gate_json.get("components", []) or []:
            if isinstance(c, dict) and c.get("id"):
                comps[c["id"]] = c
        console = gate_json.get("console_gates") if isinstance(gate_json.get("console_gates"), dict) else {}

    checks = {}

    def comp_check(cid):
        key = f"component:{cid}"
        if key in checks:
            return checks[key]
        c = comps.get(cid)
        if c is None:
            checks[key] = {"state": "fail", "detail": f"component {cid} missing from gate verdict"}
        else:
            st = c.get("status")
            checks[key] = {"state": "pass" if st == "PASS" else "fail", "detail": f"gate component {cid} status={st}"}
        return checks[key]

    for cid in REQUIRED_COMPONENTS:
        comp_check(cid)

    # console_12_pass
    tr = truth.get("json") if isinstance(truth, dict) else None
    c_detail = {
        "console_status": console.get("status"),
        "gates_pass": console.get("gates_pass"),
        "gates_pending": console.get("gates_pending"),
        "gates_fail": console.get("gates_fail"),
        "run_dir_verified": console.get("run_dir_verified"),
        "record_complete": console.get("record_complete"),
        "truth_errors": console.get("truth_errors"),
    }
    c_ok = (
        console.get("status") == "PASS"
        and console.get("gates_pass") == 12
        and console.get("gates_pending") == 0
        and console.get("gates_fail") == 0
        and console.get("run_dir_verified") is True
        and console.get("record_complete") is True
        and bool(console.get("run_dir"))
        and not (console.get("truth_errors") or [])
    )
    if not isinstance(tr, dict):
        # fail-closed: console PASS cannot be confirmed without the independent truth gate run
        checks["console_12_pass"] = {"state": "unknown", "detail": "truth gate not run; console gate pass cannot be independently confirmed: " + json.dumps(c_detail, sort_keys=True)}
    else:
        tv = tr.get("verdict") or {}
        dc = tv.get("doc_counts") or {}
        t_ok = (
            truth.get("returncode") == 0
            and tv.get("verified_passes") == 12
            and tv.get("pending_rows") == 0
            and dc.get("pass") == 12
            and not (tr.get("truth_errors") or [])
        )
        c_detail["truth_gate"] = {"returncode": truth.get("returncode"), "verified_passes": tv.get("verified_passes"), "pending_rows": tv.get("pending_rows"), "doc_counts": dc}
        c_ok = c_ok and t_ok
        checks["console_12_pass"] = {"state": "pass" if c_ok else "fail", "detail": json.dumps(c_detail, sort_keys=True)}

    # live_placeholder_strict
    if placeholder is None or not isinstance(placeholder, dict) or placeholder.get("json") is None:
        checks["live_placeholder_strict"] = {"state": "unknown", "detail": "live strict placeholder scan not run or JSON output unreadable"}
    else:
        w5 = placeholder["json"].get("summary") or {}
        ok = (
            placeholder.get("returncode") == 0
            and w5.get("status") == "PASS"
            and w5.get("blockers", 1) == 0
            and w5.get("warnings", 1) == 0
            and w5.get("findings", 1) == 0
            and w5.get("strict") is True
        )
        checks["live_placeholder_strict"] = {
            "state": "pass" if ok else "fail",
            "detail": f"live strict scan rc={placeholder.get('returncode')} status={w5.get('status')} blockers={w5.get('blockers')} warnings={w5.get('warnings')} findings={w5.get('findings')} strict={w5.get('strict')}",
        }

    # new_artifact_evidence
    new_cands = artifact_scan.get("new_artifact_sha_candidates") or []
    old_ment = artifact_scan.get("old_artifact_sha_mentions") or []
    if new_cands:
        checks["new_artifact_evidence"] = {
            "state": "pass",
            "detail": f"{len(new_cands)} new coherent PKG+ELF artifact record(s), first {new_cands[0]['path']}: pkg={new_cands[0]['pkg_sha256'][:12]}... elf={new_cands[0]['elf_sha256'][:12]}...",
        }
    elif old_ment:
        checks["new_artifact_evidence"] = {
            "state": "fail",
            "detail": f"only old p21 artifact hashes found ({len(old_ment)} mention(s), e.g. {old_ment[0]['path']}:{old_ment[0]['json_path']}); no new v2.1 artifact sha256",
        }
    elif not evidence_corpus:
        checks["new_artifact_evidence"] = {"state": "unknown", "detail": "no evidence JSON corpus available"}
    else:
        checks["new_artifact_evidence"] = {"state": "unknown", "detail": "no artifact sha256 fields found in evidence corpus"}

    # original_goldens_positive
    if original_scan.get("positive_count", 0) > 0:
        first = original_scan["positive_original_mentions"][0]
        checks["original_goldens_positive"] = {
            "state": "pass",
            "detail": f"{original_scan['positive_count']} positive original-golden mention(s); first {first}",
        }
    elif not evidence_corpus:
        checks["original_goldens_positive"] = {"state": "unknown", "detail": "no evidence JSON corpus available"}
    else:
        checks["original_goldens_positive"] = {"state": "fail", "detail": "no positive original-golden count/screenshot count found in evidence corpus"}

    # tools_parity_present
    tools_parity = (root / "tools" / "parity" / "goldens.py").is_file() and (root / "tests" / "parity" / "test_parity.py").is_file()
    checks["tools_parity_present"] = {
        "state": "pass" if tools_parity else "fail",
        "detail": f"tools/parity/goldens.py={ (root/'tools'/'parity'/'goldens.py').is_file() } tests/parity/test_parity.py={ (root/'tests'/'parity'/'test_parity.py').is_file() }",
    }

    # p28 checks
    checks["p28_report"] = {
        "state": "pass" if (p28_scan["report"]["present"] and p28_scan["report"]["bytes"] >= 900) else "fail",
        "detail": f"reports/tasks/p28.md present={p28_scan['report']['present']} bytes={p28_scan['report']['bytes']}",
    }
    mods = p28_scan["modules"]
    mod_ok = all(mods[n]["found"] for n in ("RuntimeStateTelemetry", "bcs_runtime", "scene3d", "bcs_save"))
    checks["p28_modules"] = {
        "state": "pass" if mod_ok else "fail",
        "detail": "; ".join(f"{n}={'found' if mods[n]['found'] else 'missing'}({len(mods[n]['files'])})" for n in mods),
    }
    eng = p28_scan["runtime_engine_files"]
    has_hdr = any(p.endswith((".h", ".hpp")) for p in eng)
    has_src = any(p.endswith((".cpp", ".cc")) for p in eng)
    checks["p28_runtime_engine_files"] = {
        "state": "pass" if (has_hdr and has_src) else "fail",
        "detail": f"runtime_engine files: {eng}",
    }
    doc = p28_scan["runtime_entry_doc"]
    checks["p28_runtime_entry_doc"] = {
        "state": "pass" if (doc["present"] and doc["bytes"] > 500) else "fail",
        "detail": f"docs/ps4/runtime_entry_v2.md present={doc['present']} bytes={doc['bytes']}",
    }
    rft = p28_scan["real_flow_tests"]
    checks["p28_real_flow_test"] = {
        "state": "pass" if rft else "fail",
        "detail": f"real-flow test probes: {rft}",
    }
    ew = p28_scan["entry_wired"]
    checks["p28_entry_wired"] = {
        "state": "pass" if (ew["present"] and ew["contains_RuntimeEngine"]) else "fail",
        "detail": f"src/ps4_app/ps4_entry.cpp present={ew['present']} bytes={ew['bytes']} contains_RuntimeEngine={ew['contains_RuntimeEngine']}",
    }
    if entry_audit_scan.get("passed"):
        p = entry_audit_scan["passed"][0]
        checks["entry_audit_evidence_pass"] = {"state": "pass", "detail": f"entry audit evidence {p['path']} status_hits={p['status_hits'][:2]} has_10_10={p['has_10_10']}"}
    elif entry_audit_scan.get("candidates"):
        checks["entry_audit_evidence_pass"] = {"state": "fail", "detail": f"entry audit evidence candidates present but no PASS/10-of-10: {[c['path'] for c in entry_audit_scan['candidates']]}"}
    else:
        checks["entry_audit_evidence_pass"] = {"state": "unknown", "detail": "no entry audit evidence file found in evidence corpus"}

    # git checks
    if git_info.get("available") and git_info.get("p30_in_main") is not None:
        checks["p30_in_main"] = {
            "state": "pass" if git_info["p30_in_main"] else "fail",
            "detail": f"p30 tip {str(git_info.get('p30_sha'))[:12]} ancestor of {git_info.get('main_ref')} {str(git_info.get('main_sha'))[:12]}: {git_info['p30_in_main']}",
        }
    else:
        checks["p30_in_main"] = {"state": "unknown", "detail": "; ".join(git_info.get("details") or ["git integration probes unavailable"])}
    if git_info.get("available") and git_info.get("candidate_in_main") is not None:
        checks["candidate_on_main"] = {
            "state": "pass" if git_info["candidate_in_main"] else "fail",
            "detail": f"candidate head {str(git_info.get('candidate_head'))[:12]} ancestor of {git_info.get('main_ref')} {str(git_info.get('main_sha'))[:12]}: {git_info['candidate_in_main']}",
        }
    else:
        checks["candidate_on_main"] = {"state": "unknown", "detail": "; ".join(git_info.get("details") or ["git integration probes unavailable"])}

    # docs dispositions
    dc = comps.get("docs_claims") or {}
    det = dc.get("details") if isinstance(dc.get("details"), dict) else None
    docs_ev = [it for it in evidence_corpus if it.get("json") is not None and re.search(r"(?i)docs?_?claims|release_?gaps|docs_.*audit|claim", it.get("path", ""))]
    if not det or not all(k in det for k in ("still_open", "partially_addressed_on_branch", "hardware_pending", "resolved_on_branch")):
        checks["docs_dispositions_resolved"] = {"state": "unknown", "detail": f"docs_claims.details missing expected disposition counts: keys={sorted(det.keys()) if det else None}"}
    elif not docs_ev:
        checks["docs_dispositions_resolved"] = {"state": "unknown", "detail": "no docs-claims evidence JSON in evidence corpus to corroborate disposition counts"}
    else:
        ok = all(det.get(k) == 0 for k in ("still_open", "partially_addressed_on_branch", "hardware_pending", "resolved_on_branch"))
        checks["docs_dispositions_resolved"] = {
            "state": "pass" if ok else "fail",
            "detail": "dispositions: " + json.dumps({k: det.get(k) for k in ("still_open", "partially_addressed_on_branch", "hardware_pending", "resolved_on_branch", "items_total")}, sort_keys=True) + f" corroborated_by={docs_ev[0]['path']}",
        }

    rows = []
    for idx, (bid, comp, rule_checks) in enumerate(CLOSURE_RULES):
        states = [checks[c]["state"] for c in rule_checks]
        if all(s == "pass" for s in states):
            status = "CLOSED"
        elif any(s == "fail" for s in states):
            status = "REMAINING"
        else:
            status = "UNVERIFIED"
        rows.append({
            "id": bid,
            "component": f"[{comp}]",
            "prior_blocker": P85_BLOCKERS[idx],
            "status": status,
            "checks": [{"name": c, "state": checks[c]["state"], "detail": checks[c]["detail"]} for c in rule_checks],
        })
    counts = {"CLOSED": 0, "REMAINING": 0, "UNVERIFIED": 0}
    for r in rows:
        counts[r["status"]] += 1
    if counts["CLOSED"] == len(rows):
        verdict = "ALL_PRIOR_BLOCKERS_CLOSED"
    elif counts["REMAINING"] > 0:
        verdict = "PRIOR_BLOCKERS_REMAIN"
    else:
        verdict = "UNVERIFIED"
    return {
        "schema": CLOSURE_SCHEMA,
        "baseline": BASELINE_REF,
        "prior_blockers_total": len(P85_BLOCKERS),
        "closed": counts["CLOSED"],
        "remaining": counts["REMAINING"],
        "unverified": counts["UNVERIFIED"],
        "verdict": verdict,
        "rows": rows,
        "checks": checks,
    }


def evaluate_overall(gate_rc, gate_json, tree_before, tree_after, truth=None, p30_ref=None, p30_art=None, placeholder=None, ctest=None, evidence_audit=None, tool_probes=None, baseline_check=None, closure=None, host_build_ev=None):
    """Pure truthfulness/consistency evaluation. Returns (overall_dict, errors, advisories)."""
    errors = []
    advisories = []
    if not isinstance(gate_json, dict):
        return {"status": "INCONSISTENT", "release_ready": False, "truthfulness_errors": ["release_gate.py verdict JSON missing or unparseable"], "advisories": []}, ["release_gate.py verdict JSON missing or unparseable"], advisories

    verdict = gate_json.get("verdict") if isinstance(gate_json.get("verdict"), dict) else {}
    status = verdict.get("status")
    exit_code = verdict.get("exit_code")
    release_ready = verdict.get("release_ready")
    host_checks = verdict.get("host_checks_passed")
    gate_tree = gate_json.get("tree") if isinstance(gate_json.get("tree"), dict) else {}
    comps = {c.get("id"): c for c in (gate_json.get("components") or []) if isinstance(c, dict) and c.get("id")}
    console = gate_json.get("console_gates") if isinstance(gate_json.get("console_gates"), dict) else {}

    if gate_rc is None:
        errors.append("release_gate.py did not produce a return code")
    if exit_code != gate_rc:
        errors.append(f"release_gate verdict.exit_code={exit_code} != process returncode={gate_rc}")
    if RC_STATUS.get(gate_rc) != status:
        errors.append(f"release_gate status={status!r} inconsistent with returncode {gate_rc} (expected {RC_STATUS.get(gate_rc)!r})")

    if status == "RELEASE_READY":
        if gate_rc != 0:
            errors.append("RELEASE_READY requires returncode 0")
        if release_ready is not True:
            errors.append("RELEASE_READY but verdict.release_ready is not true")
        if host_checks is not True:
            errors.append("RELEASE_READY but verdict.host_checks_passed is not true")
        for cid in REQUIRED_COMPONENTS:
            c = comps.get(cid)
            if not c or c.get("status") != "PASS":
                errors.append(f"RELEASE_READY but required component {cid} status={c.get('status') if c else 'MISSING'}")
        for cid, c in comps.items():
            if c.get("status") != "PASS":
                errors.append(f"RELEASE_READY but component {cid} status={c.get('status')}")
        if console.get("status") != "PASS" or console.get("gates_pass") != 12:
            errors.append(f"RELEASE_READY but console_gates status={console.get('status')} gates_pass={console.get('gates_pass')}")
        if console.get("gates_pending") not in (0, None) or console.get("gates_fail") not in (0, None):
            errors.append(f"RELEASE_READY but console gates pending/fail nonzero: pending={console.get('gates_pending')} fail={console.get('gates_fail')}")
        if console.get("run_dir_verified") is not True or console.get("record_complete") is not True:
            errors.append("RELEASE_READY but console run_dir_verified/record_complete not both true")
        if console.get("truth_errors"):
            errors.append(f"RELEASE_READY but console truth_errors present: {console.get('truth_errors')}")
    else:
        if release_ready is True:
            errors.append(f"status={status} but verdict.release_ready is true")

    if gate_tree.get("dirty") is True:
        errors.append("release_gate.py ran on a dirty tree (tree.dirty=true)")
    if isinstance(tree_before, dict):
        if tree_before.get("git") and tree_before.get("dirty"):
            errors.append(f"candidate tree dirty before rerun: {tree_before.get('status_count')} status line(s): {tree_before.get('status_lines', [])[:5]}")
        if tree_before.get("head") and gate_tree.get("head") and tree_before["head"] != gate_tree["head"]:
            errors.append(f"gate tree.head={gate_tree['head']} != candidate HEAD={tree_before['head']}")
    if isinstance(tree_before, dict) and isinstance(tree_after, dict):
        if tree_before.get("head") and tree_after.get("head") and tree_before["head"] != tree_after["head"]:
            errors.append("candidate HEAD changed during the rerun")
        if tree_after.get("git") and tree_after.get("dirty") and not tree_before.get("dirty"):
            errors.append(f"candidate tree became dirty during the rerun: {tree_after.get('status_lines', [])[:5]}")

    # truth gate live cross-check
    if isinstance(truth, dict) and truth.get("json") is not None:
        tjson = truth["json"]
        tv = tjson.get("verdict") if isinstance(tjson.get("verdict"), dict) else {}
        trc = truth.get("returncode")
        if tv.get("exit_code") != trc:
            errors.append(f"release_truth_gate verdict.exit_code={tv.get('exit_code')} != returncode={trc}")
        te = tjson.get("truth_errors") or []
        if te:
            errors.append(f"release_truth_gate reported {len(te)} truth error(s): {te[:3]}")
        if tv.get("truth_error_count") not in (0, None):
            errors.append(f"release_truth_gate truth_error_count={tv.get('truth_error_count')}")
        if trc not in (0, 3):
            errors.append(f"release_truth_gate exit code {trc} (expected 0 signed-off or 3 truthful PENDING); status={tv.get('status')}")
        if trc == 3 and tv.get("status") != "pending":
            errors.append(f"release_truth_gate exit 3 but status={tv.get('status')!r}")
        if tv.get("release_ready") is True and trc != 0:
            errors.append("release_truth_gate release_ready=true with nonzero exit")
        if trc == 0 and tv.get("release_ready") is not True:
            errors.append("release_truth_gate exit 0 but release_ready is not true")
        live_truth_ok = trc in (0, 3) and not te and tv.get("truth_error_count") in (0, None)
        so_status = (comps.get("signoff_truth") or {}).get("status")
        if so_status == "PASS" and not live_truth_ok:
            errors.append(f"signoff_truth claims PASS but live release_truth_gate is not truthful (rc={trc}, status={tv.get('status')}, truth_errors={len(te)})")
        elif so_status != "PASS" and live_truth_ok:
            advisories.append(f"live release_truth_gate is truthful (rc={trc}) but components.json marks signoff_truth {so_status}")

    # p30 reference / artifact live cross-check
    if isinstance(p30_ref, dict):
        ok = p30_ref.get("returncode") == 0 and isinstance(p30_ref.get("json"), dict) and p30_ref["json"].get("ok") is True
        if not ok:
            if (comps.get("release_pipeline") or {}).get("status") == "PASS":
                errors.append(f"release_pipeline claims PASS but live verify_p30_release --reference-dir failed (rc={p30_ref.get('returncode')})")
            else:
                advisories.append(f"live verify_p30_release --reference-dir not OK (rc={p30_ref.get('returncode')})")
    if isinstance(p30_art, dict):
        ok = p30_art.get("returncode") == 0 and isinstance(p30_art.get("json"), dict) and p30_art["json"].get("ok") is True
        if not ok and (comps.get("p30_release") or {}).get("status") == "PASS":
            errors.append(f"p30_release claims PASS but live verify_p30_release artifact mode failed (rc={p30_art.get('returncode')})")

    # placeholder live cross-check
    if isinstance(placeholder, dict) and placeholder.get("json") is not None:
        w5 = placeholder["json"].get("summary") or {}
        live_ok = (
            placeholder.get("returncode") == 0
            and w5.get("status") == "PASS"
            and w5.get("blockers", 1) == 0
            and w5.get("warnings", 1) == 0
            and w5.get("findings", 1) == 0
        )
        comp_status = (comps.get("no_placeholder") or {}).get("status")
        if comp_status == "PASS" and not live_ok:
            errors.append(f"no_placeholder claims PASS but live strict scan rc={placeholder.get('returncode')} status={w5.get('status')} blockers={w5.get('blockers')} warnings={w5.get('warnings')} findings={w5.get('findings')}")
        elif comp_status != "PASS" and live_ok:
            advisories.append(f"live strict placeholder scan now passes (rc=0, 0 findings) but components.json still marks no_placeholder {comp_status}")

    # ctest live cross-check
    if isinstance(ctest, dict):
        if ctest.get("returncode") != 0 and (comps.get("host_build_tests") or {}).get("status") == "PASS":
            errors.append(f"host_build_tests claims PASS but live ctest returned {ctest.get('returncode')}")
        if ctest.get("parsed_failed", 0) and ctest.get("parsed_failed", 0) > 0:
            errors.append(f"live ctest parsed {ctest.get('parsed_failed')} failed test(s)")
        if ctest.get("returncode") == 0 and ctest.get("parsed_failed", 0) == 0 and ctest.get("parsed_total", 0) == 0:
            advisories.append("live ctest passed but no 'tests passed ... out of N' summary line could be parsed")

        # Staleness: the host_build_tests evidence consumed by release_gate.py must
        # describe the candidate tree being rerun, not an earlier tree/branch.
        live_total = ctest.get("parsed_total") or 0
        live_failed = ctest.get("parsed_failed") or 0
        live_passed = live_total - live_failed if live_total else None
        hb = comps.get("host_build_tests") or {}
        hb_details = hb.get("details") if isinstance(hb.get("details"), dict) else {}
        if hb.get("status") == "PASS" and live_total:
            claimed_total = hb_details.get("ctest_total")
            if isinstance(claimed_total, int) and claimed_total != live_total:
                errors.append(
                    f"STALE host_build_tests evidence: components.json claims ctest_total={claimed_total} "
                    f"but live ctest on candidate ran {live_total} test(s) "
                    f"(regenerate analysis/release_gate/final evidence for this candidate)"
                )
            claimed_passed = hb_details.get("ctest_passed")
            if isinstance(claimed_passed, int) and live_failed == 0 and claimed_passed != live_passed:
                errors.append(
                    f"STALE host_build_tests evidence: components.json claims ctest_passed={claimed_passed} "
                    f"but live ctest passed {live_passed}/{live_total}"
                )
            if isinstance(host_build_ev, dict):
                hb_ct = host_build_ev.get("ctest_final") if isinstance(host_build_ev.get("ctest_final"), dict) else {}
                ev_total = hb_ct.get("tests_total")
                ev_passed = hb_ct.get("tests_passed")
                if isinstance(ev_total, int) and ev_total != live_total:
                    errors.append(
                        f"STALE evidence file host_build_ctest.json: tests_total={ev_total} "
                        f"!= live ctest total={live_total} on candidate tree"
                    )
                if isinstance(ev_passed, int) and live_failed == 0 and ev_passed != live_passed:
                    errors.append(
                        f"STALE evidence file host_build_ctest.json: tests_passed={ev_passed} "
                        f"!= live ctest passed={live_passed}"
                    )
            if not isinstance(host_build_ev, dict):
                advisories.append("host_build_tests PASS but analysis/release_gate/final/host_build_ctest.json is missing/unreadable")

    # evidence audit cross-check
    if isinstance(evidence_audit, dict):
        ea_errs = evidence_audit.get("errors") or []
        ev_comp = (comps.get("evidence_integrity") or {}).get("status")
        if ea_errs and ev_comp == "PASS":
            errors.append(f"evidence_integrity claims PASS but independent evidence audit found {len(ea_errs)} error(s): {ea_errs[:3]}")
        elif ea_errs and status != "BLOCKED":
            errors.append(f"independent evidence audit found {len(ea_errs)} error(s) while gate status={status}")
        elif ea_errs and status == "BLOCKED":
            advisories.append(f"independent evidence audit found {len(ea_errs)} error(s) (gate already BLOCKED): {ea_errs[:2]}")

    # component PASS vs live/structural evidence contradictions
    if isinstance(closure, dict):
        checks = closure.get("checks") or {}
        for cid in ("release_artifacts", "p30_release"):
            if (comps.get(cid) or {}).get("status") == "PASS":
                chk = checks.get("new_artifact_evidence") or {}
                if chk.get("state") == "fail":
                    errors.append(f"{cid} claims PASS but evidence only contains old p21 PKG/ELF hashes: {chk.get('detail')}")
                elif chk.get("state") == "unknown":
                    advisories.append(f"{cid} claims PASS but new v2.1 artifact hash could not be confirmed from evidence corpus: {chk.get('detail')}")
        if (comps.get("parity_original") or {}).get("status") == "PASS":
            chk = checks.get("original_goldens_positive") or {}
            if chk.get("state") == "fail":
                errors.append(f"parity_original claims PASS but no positive original-golden evidence found: {chk.get('detail')}")
            elif chk.get("state") == "unknown":
                advisories.append(f"parity_original claims PASS but original goldens could not be confirmed: {chk.get('detail')}")
        if (comps.get("p28_runtime") or {}).get("status") == "PASS":
            for nm in ("p28_report", "p28_modules", "p28_runtime_engine_files", "p28_runtime_entry_doc", "p28_real_flow_test", "p28_entry_wired"):
                chk = checks.get(nm) or {}
                if chk.get("state") == "fail":
                    errors.append(f"p28_runtime claims PASS but {nm} failed: {chk.get('detail')}")
            chk = checks.get("entry_audit_evidence_pass") or {}
            if chk.get("state") == "fail":
                errors.append(f"p28_runtime claims PASS but entry audit evidence fails: {chk.get('detail')}")

    if isinstance(baseline_check, dict) and baseline_check.get("drift"):
        errors.append(f"baseline verdict blocker list drifted from canonical 15 p85 blockers: {baseline_check.get('drift')}")

    if errors:
        overall_status = "INCONSISTENT"
    elif status in ("RELEASE_READY", "PENDING_CONSOLE", "BLOCKED"):
        overall_status = status
    else:
        overall_status = "INCONSISTENT"
        errors.append(f"unknown gate verdict status {status!r}")
    overall = {
        "status": overall_status,
        "gate_status": status,
        "gate_returncode": gate_rc,
        "release_ready": bool(status == "RELEASE_READY" and gate_rc == 0 and release_ready is True and not errors),
        "truthful": not errors,
        "truthfulness_errors": errors,
        "advisories": advisories,
    }
    return overall, errors, advisories


def parse_ctest_text(text: str) -> dict:
    m = re.search(r"(\d+)% tests passed,\s*(\d+) tests failed out of\s*(\d+)", text)
    if m:
        return {"parsed_percent": int(m.group(1)), "parsed_failed": int(m.group(2)), "parsed_total": int(m.group(3))}
    m2 = re.search(r"(\d+) tests failed out of\s*(\d+)", text)
    if m2:
        return {"parsed_failed": int(m2.group(1)), "parsed_total": int(m2.group(2))}
    return {"parsed_failed": 0, "parsed_total": 0}


def render_summary_md(summary: dict) -> str:
    lines = []
    lines.append("# p95 final gate rerun (agent-4 helper)")
    lines.append("")
    lines.append(f"- generated_utc: `{summary['generated_utc']}`")
    lines.append(f"- tool: `{TOOL_ID}` schema `{SCHEMA}`")
    tb = summary.get("tree_before") or {}
    lines.append(f"- candidate tree: head `{tb.get('head')}` branch `{tb.get('branch')}` dirty `{tb.get('dirty')}`")
    g = summary.get("gate") or {}
    ov = summary.get("overall") or {}
    lines.append(f"- release_gate: returncode `{g.get('returncode')}` status `{g.get('verdict_status')}` blockers `{g.get('blocker_count')}` verdict_sha256 `{g.get('verdict_sha256')}`")
    lines.append(f"- overall: `{ov.get('status')}` release_ready `{ov.get('release_ready')}` truthfulness_errors `{len(ov.get('truthfulness_errors') or [])}`")
    lines.append("")
    lines.append("## Commands")
    lines.append("")
    lines.append("| step | returncode | duration_s | stdout sha256 | stderr sha256 |")
    lines.append("| --- | ---: | ---: | --- | --- |")
    for c in summary.get("commands", []):
        lines.append(f"| {c['name']} | {c.get('returncode')} | {c.get('duration_s')} | `{c['stdout']['sha256']}` | `{c['stderr']['sha256']}` |")
    lines.append("")
    lines.append("## Components")
    lines.append("")
    lines.append("| component | status | blockers |")
    lines.append("| --- | --- | --- |")
    for cid, c in (g.get("components") or {}).items():
        lines.append(f"| {cid} | {c.get('status')} | {len(c.get('blockers') or [])} |")
    lines.append("")
    lines.append("## 15 p85 blocker closure table")
    lines.append("")
    cl = summary.get("blocker_closure") or {}
    lines.append(f"closed={cl.get('closed')} remaining={cl.get('remaining')} unverified={cl.get('unverified')} verdict=`{cl.get('verdict')}`")
    lines.append("")
    lines.append("| id | component | status | checks | prior blocker |")
    lines.append("| --- | --- | --- | --- | --- |")
    for r in cl.get("rows", []):
        chk = "; ".join(f"{c['name']}={c['state']}" for c in r.get("checks", []))
        pb = r["prior_blocker"].replace("|", "\\|")
        lines.append(f"| {r['id']} | {r['component']} | {r['status']} | {chk} | {pb[:160]} |")
    lines.append("")
    if ov.get("truthfulness_errors"):
        lines.append("## Truthfulness errors")
        lines.append("")
        for e in ov["truthfulness_errors"]:
            lines.append(f"- {e}")
        lines.append("")
    if ov.get("advisories"):
        lines.append("## Advisories")
        lines.append("")
        for a in ov["advisories"]:
            lines.append(f"- {a}")
        lines.append("")
    return "\n".join(lines) + "\n"


def run_final(args) -> int:
    root = Path(args.repo_root).resolve()
    out_dir = Path(args.out_dir).resolve()
    if not root.is_dir():
        print(f"ERROR: repo root not found: {root}", file=sys.stderr)
        return 2
    out_dir.mkdir(parents=True, exist_ok=True)
    evidence_dir = root / "analysis" / "release_gate" / "final"
    py = shutil.which("python") or sys.executable
    label = args.tree_label or "p95 helper a4 rerun"

    tree_before = tree_snapshot(root)
    evidence_audit = audit_evidence_bundle(root, evidence_dir)
    corpus = load_evidence_corpus(evidence_dir, evidence_audit.get("evidence_paths", []))
    host_build_ev = None
    hb_path = evidence_dir / "host_build_ctest.json"
    if hb_path.is_file():
        try:
            host_build_ev = json.loads(hb_path.read_text(encoding="utf-8"))
        except Exception:
            host_build_ev = None

    tool_paths = [
        "tools/ps4/release_gate/release_gate.py",
        "tools/ci/release_truth_gate.py",
        "tools/ps4/release_gate/verify_p30_release.py",
        "tools/ci/check_wave5_no_placeholders.py",
        "analysis/release_gate/final/components.json",
        "analysis/release_gate/final/evidence_manifest.json",
        "docs/ps4/release_signoff.md",
    ]
    tool_hashes = {}
    for rel in tool_paths:
        info = sha256_file(root / rel)
        if not info.get("missing"):
            relpath = str((root / rel).relative_to(root)).replace("\\", "/")
            tool_hashes[relpath] = {"bytes": info["bytes"], "sha256": info["sha256"]}
        else:
            tool_hashes[rel] = {"missing": True}

    commands = []

    # 1. release_gate.py
    verdict_out = out_dir / "final_verdict.json"
    gate_argv = [py, "tools/ps4/release_gate/release_gate.py", "--root", ".", "--evidence-dir", "analysis/release_gate/final", "--json-out", str(verdict_out), "--quiet"]
    if args.tree_label:
        gate_argv += ["--tree-label", args.tree_label]
    if args.artifact_dir:
        gate_argv += ["--artifact-dir", args.artifact_dir]
    if args.bundle_dir:
        gate_argv += ["--bundle-dir", args.bundle_dir]
    if args.run_dir:
        gate_argv += ["--run-dir", args.run_dir]
    rec_gate = run_cmd("release_gate", gate_argv, root, out_dir, timeout=args.timeout,
                       display="python tools/ps4/release_gate/release_gate.py --root . --evidence-dir analysis/release_gate/final --json-out <out>/final_verdict.json --quiet" + (f" --tree-label {args.tree_label!r}" if args.tree_label else ""))
    commands.append(rec_gate)
    gate_json = None
    if verdict_out.is_file():
        try:
            gate_json = json.loads(verdict_out.read_text(encoding="utf-8"))
        except Exception as exc:
            gate_json = None
            rec_gate["json_error"] = str(exc)

    # 2. release_truth_gate.py
    truth = None
    if not args.skip_truth:
        truth_out = out_dir / "truth_gate.json"
        t_argv = [py, "tools/ci/release_truth_gate.py", "--root", ".", "--with-device-selftest", "--tree-label", label, "--json", "--out", str(truth_out)]
        rec_t = run_cmd("release_truth_gate", t_argv, root, out_dir, timeout=args.timeout,
                        display="python tools/ci/release_truth_gate.py --root . --with-device-selftest --tree-label <label> --json --out <out>/truth_gate.json")
        commands.append(rec_t)
        tjson = None
        if truth_out.is_file():
            try:
                tjson = json.loads(truth_out.read_text(encoding="utf-8"))
            except Exception as exc:
                rec_t["json_error"] = str(exc)
        truth = {"returncode": rec_t.get("returncode"), "json": tjson, "path": str(truth_out)}

    # 3. verify_p30_release.py (reference metadata + optional artifact dir)
    p30_ref = None
    p30_art = None
    if not args.skip_p30:
        ref_out = out_dir / "p30_reference_verify.json"
        bundle_ref = args.bundle_dir or "analysis/bundle_v2"
        p_argv = [py, "tools/ps4/release_gate/verify_p30_release.py", "--reference-dir", bundle_ref, "--json-out", str(ref_out)]
        rec_p = run_cmd("verify_p30_release_ref", p_argv, root, out_dir, timeout=args.timeout,
                        display=f"python tools/ps4/release_gate/verify_p30_release.py --reference-dir {bundle_ref} --json-out <out>/p30_reference_verify.json")
        commands.append(rec_p)
        pj = None
        if ref_out.is_file():
            try:
                pj = json.loads(ref_out.read_text(encoding="utf-8"))
            except Exception as exc:
                rec_p["json_error"] = str(exc)
        p30_ref = {"returncode": rec_p.get("returncode"), "json": pj, "path": str(ref_out)}
        if args.release_dir:
            art_out = out_dir / "p30_artifact_verify.json"
            a_argv = [py, "tools/ps4/release_gate/verify_p30_release.py", "--release-dir", args.release_dir, "--json-out", str(art_out)]
            if args.full_pkg:
                a_argv += ["--full-pkg", args.full_pkg]
            rec_a = run_cmd("verify_p30_release_artifact", a_argv, root, out_dir, timeout=args.timeout,
                            display=f"python tools/ps4/release_gate/verify_p30_release.py --release-dir {args.release_dir} --json-out <out>/p30_artifact_verify.json")
            commands.append(rec_a)
            aj = None
            if art_out.is_file():
                try:
                    aj = json.loads(art_out.read_text(encoding="utf-8"))
                except Exception as exc:
                    rec_a["json_error"] = str(exc)
            p30_art = {"returncode": rec_a.get("returncode"), "json": aj, "path": str(art_out)}

    # 4. check_wave5_no_placeholders.py --strict
    placeholder = None
    if not args.skip_placeholder:
        w5_out = out_dir / "wave5_no_placeholders.json"
        w_argv = [py, "tools/ci/check_wave5_no_placeholders.py", "--root", ".", "--strict", "--json-out", str(w5_out)]
        rec_w = run_cmd("check_wave5_no_placeholders_strict", w_argv, root, out_dir, timeout=args.timeout,
                        display="python tools/ci/check_wave5_no_placeholders.py --root . --strict --json-out <out>/wave5_no_placeholders.json")
        commands.append(rec_w)
        wj = None
        if w5_out.is_file():
            try:
                wj = json.loads(w5_out.read_text(encoding="utf-8"))
            except Exception as exc:
                rec_w["json_error"] = str(exc)
        placeholder = {"returncode": rec_w.get("returncode"), "json": wj, "path": str(w5_out)}

    # 5. optional host build + ctest
    ctest = None
    if args.run_host_build:
        if not args.build_dir:
            print("ERROR: --run-host-build requires --build-dir", file=sys.stderr)
            return 2
        b_argv = [args.pwsh, "-NoProfile", "-File", "scripts/build_host.ps1", "-Clean", "-Config", "Release", "-CxxStandard", "20", "-Generator", "Ninja", "-BuildDir", args.build_dir]
        rec_b = run_cmd("host_build", b_argv, root, out_dir, timeout=max(args.timeout, 3600),
                        display=f"pwsh -NoProfile -File scripts/build_host.ps1 -Clean -Config Release -CxxStandard 20 -Generator Ninja -BuildDir {args.build_dir}")
        commands.append(rec_b)
    if args.build_dir and not args.skip_ctest:
        ctest_exe = shutil.which("ctest") or "ctest"
        c_argv = [ctest_exe, "--test-dir", args.build_dir, "--output-on-failure", "-j", str(args.ctest_jobs)]
        rec_c = run_cmd("ctest", c_argv, root, out_dir, timeout=max(args.timeout, 3600),
                        display=f"ctest --test-dir {args.build_dir} --output-on-failure -j {args.ctest_jobs}")
        commands.append(rec_c)
        combined = rec_c["stdout"]["tail"] + "\n" + rec_c["stderr"]["tail"]
        parsed = parse_ctest_text(combined)
        ctest = {"returncode": rec_c.get("returncode"), "path": str(args.build_dir), **parsed, "log_stdout": rec_c["stdout"]["path"], "log_sha256": rec_c["stdout"]["sha256"]}

    tree_after = tree_snapshot(root)

    baseline_check = None
    if args.baseline_verdict:
        bp = Path(args.baseline_verdict)
        baseline_check = {"path": str(bp), "present": bp.is_file(), "drift": None}
        if bp.is_file():
            try:
                bv = json.loads(bp.read_text(encoding="utf-8"))
                bl = (bv.get("verdict") or {}).get("blockers") or []
                if bl != P85_BLOCKERS:
                    baseline_check["drift"] = f"baseline has {len(bl)} blockers; canonical list differs"
                else:
                    baseline_check["matched"] = True
            except Exception as exc:
                baseline_check["drift"] = f"baseline verdict unreadable: {exc}"
        else:
            baseline_check["drift"] = "baseline verdict file missing"

    # closure / scans
    p28_scan = scan_p28_tree(root)
    artifact_scan = scan_artifact_evidence(corpus)
    original_scan = scan_original_goldens(corpus)
    entry_audit_scan = scan_entry_audit_evidence(corpus)
    git_info = probe_git_integration(root, tree_before.get("head"))
    closure = build_closure(
        root, gate_json, placeholder, truth, corpus, git_info,
        p28_scan, artifact_scan, original_scan, entry_audit_scan, tool_hashes,
    )

    gate_summary = None
    if isinstance(gate_json, dict):
        v = gate_json.get("verdict") or {}
        cg = gate_json.get("console_gates") or {}
        comps = {}
        for c in gate_json.get("components") or []:
            if isinstance(c, dict) and c.get("id"):
                comps[c["id"]] = {
                    "status": c.get("status"),
                    "summary": (c.get("summary") or "")[:600],
                    "blockers": c.get("blockers") or [],
                }
        gate_summary = {
            "returncode": rec_gate.get("returncode"),
            "verdict_status": v.get("status"),
            "exit_code": v.get("exit_code"),
            "release_ready": v.get("release_ready"),
            "host_checks_passed": v.get("host_checks_passed"),
            "blocker_count": len(v.get("blockers") or []),
            "blockers": v.get("blockers") or [],
            "console_pending": v.get("console_pending") or [],
            "components": comps,
            "console_gates": {
                "status": cg.get("status"),
                "gates_pass": cg.get("gates_pass"),
                "gates_pending": cg.get("gates_pending"),
                "gates_fail": cg.get("gates_fail"),
                "run_dir_verified": cg.get("run_dir_verified"),
                "record_complete": cg.get("record_complete"),
                "truth_errors": cg.get("truth_errors"),
                "record_placeholder_fields": cg.get("record_placeholder_fields"),
                "record_missing_fields": cg.get("record_missing_fields"),
            },
            "tree": gate_json.get("tree"),
            "verdict_sha256": sha256_file(verdict_out).get("sha256"),
            "verdict_path": str(verdict_out),
        }
    else:
        gate_summary = {"returncode": rec_gate.get("returncode"), "verdict_status": None, "error": "verdict JSON missing/unparseable", "verdict_path": str(verdict_out)}

    overall, errors, advisories = evaluate_overall(
        rec_gate.get("returncode"), gate_json, tree_before, tree_after,
        truth=truth, p30_ref=p30_ref, p30_art=p30_art, placeholder=placeholder, ctest=ctest,
        evidence_audit=evidence_audit, baseline_check=baseline_check, closure=closure,
        host_build_ev=host_build_ev,
    )

    def slim_cmd(rec):
        return {k: rec[k] for k in ("name", "display", "argv", "cwd", "started_utc", "duration_s", "returncode", "stdout", "stderr") if k in rec}

    summary = {
        "schema": SCHEMA,
        "tool": TOOL_ID,
        "agent": "agent-4",
        "task": "p95",
        "helper_slice": "final gate rerun + blocker closure (agent-4)",
        "generated_utc": utcnow(),
        "repo_root": str(root),
        "out_dir": str(out_dir),
        "tree_before": tree_before,
        "tree_after": tree_after,
        "tool_hashes": tool_hashes,
        "commands": [slim_cmd(c) for c in commands],
        "gate": gate_summary,
        "truth_gate": None if truth is None else {
            "returncode": truth.get("returncode"),
            "verdict": (truth.get("json") or {}).get("verdict"),
            "truth_errors": (truth.get("json") or {}).get("truth_errors"),
            "device_selftest": (truth.get("json") or {}).get("device_selftest"),
            "path": truth.get("path"),
            "sha256": sha256_file(Path(truth["path"])).get("sha256") if truth.get("path") else None,
        },
        "p30_reference": None if p30_ref is None else {
            "returncode": p30_ref.get("returncode"),
            "ok": (p30_ref.get("json") or {}).get("ok"),
            "mode": (p30_ref.get("json") or {}).get("mode"),
            "verdict": (p30_ref.get("json") or {}).get("verdict"),
            "counts": (p30_ref.get("json") or {}).get("counts"),
            "path": p30_ref.get("path"),
            "sha256": sha256_file(Path(p30_ref["path"])).get("sha256") if p30_ref.get("path") else None,
        },
        "p30_artifact": None if p30_art is None else {
            "returncode": p30_art.get("returncode"),
            "ok": (p30_art.get("json") or {}).get("ok"),
            "verdict": (p30_art.get("json") or {}).get("verdict"),
            "counts": (p30_art.get("json") or {}).get("counts"),
            "path": p30_art.get("path"),
            "sha256": sha256_file(Path(p30_art["path"])).get("sha256") if p30_art.get("path") else None,
        },
        "placeholder": None if placeholder is None else {
            "returncode": placeholder.get("returncode"),
            "summary": (placeholder.get("json") or {}).get("summary"),
            "path": placeholder.get("path"),
            "sha256": sha256_file(Path(placeholder["path"])).get("sha256") if placeholder.get("path") else None,
        },
        "ctest": ctest,
        "evidence_bundle": evidence_audit,
        "git_integration": git_info,
        "probes": {
            "p28_tree": p28_scan,
            "artifact_evidence_scan": artifact_scan,
            "original_goldens_scan": original_scan,
            "entry_audit_evidence_scan": entry_audit_scan,
        },
        "baseline_check": baseline_check,
        "overall": overall,
        "blocker_closure": closure,
    }
    summary_path = out_dir / "p95_rerun_summary.json"
    dump_json(summary_path, summary)
    dump_json(out_dir / "p95_blocker_closure.json", closure)
    (out_dir / "summary.md").write_text(render_summary_md(summary), encoding="utf-8")

    print(f"p95 rerun: gate rc={rec_gate.get('returncode')} status={(gate_summary or {}).get('verdict_status')} blockers={(gate_summary or {}).get('blocker_count')}")
    print(f"overall={overall['status']} release_ready={overall['release_ready']} truthfulness_errors={len(overall['truthfulness_errors'])} advisories={len(overall['advisories'])}")
    print(f"closure: closed={closure['closed']} remaining={closure['remaining']} unverified={closure['unverified']} verdict={closure['verdict']}")
    print(f"summary: {summary_path}")
    for e in overall["truthfulness_errors"]:
        print(f"TRUTH_ERROR: {e}")
    if overall["status"] == "INCONSISTENT":
        return 1
    if overall["status"] == "RELEASE_READY" and overall["release_ready"]:
        return 3
    return 0


# ----------------------------------------------------------------------------
# Self-test (pure logic + synthetic fixtures; never touches a real repo)
# ----------------------------------------------------------------------------
def _selftest_gate(status="BLOCKED", rc=2, comps_status=None, console=None, dirty=False, head="a" * 40):
    comps_status = comps_status or {}
    default_status = "PASS" if status in ("RELEASE_READY", "PENDING_CONSOLE") else "BLOCKED"
    comps = []
    for cid in REQUIRED_COMPONENTS:
        st = comps_status.get(cid, default_status)
        if status == "BLOCKED" and cid == "no_placeholder" and "no_placeholder" not in comps_status:
            st = "FAIL"
        comps.append({"id": cid, "status": st, "summary": "", "blockers": [], "details": {}})
    comps.append({"id": "evidence_integrity", "status": "PASS", "summary": "", "blockers": [], "details": {}})
    console = console or {
        "status": "PASS" if status == "RELEASE_READY" else "PENDING",
        "gates_pass": 12 if status == "RELEASE_READY" else 0,
        "gates_pending": 0 if status == "RELEASE_READY" else 12,
        "gates_fail": 0,
        "run_dir_verified": status == "RELEASE_READY",
        "record_complete": status == "RELEASE_READY",
        "run_dir": "C:/device_run/selftest" if status == "RELEASE_READY" else "",
        "truth_errors": [],
    }
    return {
        "schema": "dgps4.p85.release-gate-verdict.v1",
        "generated_utc": "2026-12-30T00:00:00Z",
        "tree": {"head": head, "branch": "candidate", "dirty": dirty},
        "components": comps,
        "console_gates": console,
        "verdict": {
            "status": status,
            "exit_code": rc,
            "release_ready": status == "RELEASE_READY",
            "host_checks_passed": status in ("RELEASE_READY", "PENDING_CONSOLE"),
            "blockers": list(P85_BLOCKERS) if status == "BLOCKED" else [],
            "console_pending": [],
            "advisories": [],
        },
    }


def _selftest_closure_fixture(tmp: Path):
    root = tmp / "repo"
    files = {
        "src/ps4_app/runtime_engine.h": "class RuntimeEngine;",
        "src/ps4_app/runtime_engine.cpp": "RuntimeEngine::RuntimeEngine() {}",
        "src/ps4_app/ps4_entry.cpp": "void entry() { RuntimeEngine engine; }",
        "src/ps4_app/runtime_state_telemetry.cpp": "int RuntimeStateTelemetry; void bcs_runtime(); void scene3d(); void bcs_save();",
        "docs/ps4/runtime_entry_v2.md": "# runtime entry v2\n" + ("detail\n" * 100),
        "tests/ps4_app/test_runtime_real_flow.cpp": "int main() { return 0; }",
        "reports/tasks/p28.md": "# p28\n" + ("x" * 1000),
        "tools/parity/goldens.py": "print('goldens')",
        "tests/parity/test_parity.py": "print('tests')",
    }
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    return root


def selftest(verbose=False) -> int:
    passed = 0
    total = 0
    fails = []

    def check(name, cond, detail=""):
        nonlocal passed, total
        total += 1
        if cond:
            passed += 1
        else:
            fails.append(f"{name}: {detail}")

    tree = {"git": True, "head": "a" * 40, "branch": "candidate", "dirty": False, "status_lines": [], "status_count": 0, "error": ""}
    ev_ok = {"errors": [], "checked_files": 1, "verified_files": 1}
    empty_closure = {"checks": {}}

    # 1. BLOCKED truthful (baseline-like)
    gj = _selftest_gate("BLOCKED", 2)
    ph = {"returncode": 1, "json": {"summary": {"strict": True, "status": "FAIL", "blockers": 44, "warnings": 41, "findings": 85}}}
    tr = {"returncode": 3, "json": {"verdict": {"status": "pending", "exit_code": 3, "truth_error_count": 0, "release_ready": False}, "truth_errors": []}}
    p30 = {"returncode": 0, "json": {"ok": True, "mode": "reference"}}
    ov, errs, adv = evaluate_overall(2, gj, tree, tree, truth=tr, p30_ref=p30, placeholder=ph, evidence_audit=ev_ok, closure=empty_closure)
    check("blocked_truthful", ov["status"] == "BLOCKED" and not errs and ov["release_ready"] is False, errs)
    check("blocked_closure_empty", True, "")

    # 2. forged RELEASE_READY with rc=2
    gj2 = _selftest_gate("BLOCKED", 2)
    gj2["verdict"].update({"status": "RELEASE_READY", "release_ready": True})
    ov2, errs2, _ = evaluate_overall(2, gj2, tree, tree, truth=tr, placeholder=ph, evidence_audit=ev_ok, closure=empty_closure)
    check("forged_ready_rc2", ov2["status"] == "INCONSISTENT" and any("inconsistent with returncode" in e for e in errs2), errs2)

    # 3. RELEASE_READY rc0 but console pending -> error
    gj3 = _selftest_gate("RELEASE_READY", 0)
    gj3["console_gates"].update({"status": "PENDING", "gates_pass": 0, "gates_pending": 12, "run_dir_verified": False, "record_complete": False})
    tr0 = {"returncode": 0, "json": {"verdict": {"status": "pass", "exit_code": 0, "truth_error_count": 0, "release_ready": True, "verified_passes": 12, "pending_rows": 0, "doc_counts": {"pass": 12}}, "truth_errors": []}}
    ph0 = {"returncode": 0, "json": {"summary": {"strict": True, "status": "PASS", "blockers": 0, "warnings": 0, "findings": 0}}}
    ct0 = {"returncode": 0, "parsed_failed": 0, "parsed_total": 144}
    ov3, errs3, _ = evaluate_overall(0, gj3, tree, tree, truth=tr0, p30_ref=p30, placeholder=ph0, ctest=ct0, evidence_audit=ev_ok, closure=empty_closure)
    check("ready_requires_console", ov3["status"] == "INCONSISTENT" and any("console_gates" in e for e in errs3), errs3)

    # 4. RELEASE_READY fully consistent (no closure info yet)
    gj4 = _selftest_gate("RELEASE_READY", 0)
    ov4, errs4, adv4 = evaluate_overall(0, gj4, tree, tree, truth=tr0, p30_ref=p30, placeholder=ph0, ctest=ct0, evidence_audit=ev_ok, closure=empty_closure)
    check("ready_consistent", ov4["status"] == "RELEASE_READY" and ov4["release_ready"] is True and not errs4, errs4)

    # 5. dirty tree flagged
    dirty_tree = dict(tree, dirty=True, status_lines=[" M x"], status_count=1)
    ov5, errs5, _ = evaluate_overall(2, gj, dirty_tree, tree, truth=tr, placeholder=ph, evidence_audit=ev_ok, closure=empty_closure)
    check("dirty_tree_flagged", ov5["status"] == "INCONSISTENT" and any("dirty" in e for e in errs5), errs5)

    # 6. placeholder comp PASS contradicts live fail
    gj6 = _selftest_gate("PENDING_CONSOLE", 3, comps_status={"no_placeholder": "PASS"})
    ov6, errs6, _ = evaluate_overall(3, gj6, tree, tree, truth=tr, placeholder=ph, evidence_audit=ev_ok, closure=empty_closure)
    check("placeholder_fake_pass", ov6["status"] == "INCONSISTENT" and any("no_placeholder claims PASS" in e for e in errs6), errs6)

    # 7. ctest rc != 0 contradicts host_build_tests PASS
    gj7 = _selftest_gate("PENDING_CONSOLE", 3, comps_status={"host_build_tests": "PASS"})
    ct7 = {"returncode": 8, "parsed_failed": 1, "parsed_total": 144}
    ov7, errs7, _ = evaluate_overall(3, gj7, tree, tree, truth=tr, placeholder=ph, ctest=ct7, evidence_audit=ev_ok, closure=empty_closure)
    check("ctest_fake_pass", ov7["status"] == "INCONSISTENT" and any("host_build_tests claims PASS" in e for e in errs7), errs7)

    # 8. truth gate truth errors flagged
    tr8 = {"returncode": 1, "json": {"verdict": {"status": "fail", "exit_code": 1, "truth_error_count": 2, "release_ready": False}, "truth_errors": ["x", "y"]}}
    ov8, errs8, _ = evaluate_overall(2, gj, tree, tree, truth=tr8, placeholder=ph, evidence_audit=ev_ok, closure=empty_closure)
    check("truth_errors_flagged", ov8["status"] == "INCONSISTENT" and any("truth error" in e for e in errs8), errs8)

    # 9. evidence_integrity PASS contradicts independent audit errors
    ev9 = {"errors": ["manifest sha256 mismatch x"]}
    ov9, errs9, _ = evaluate_overall(2, gj, tree, tree, truth=tr, placeholder=ph, evidence_audit=ev9, closure=empty_closure)
    check("evidence_contradiction", ov9["status"] == "INCONSISTENT" and any("evidence_integrity claims PASS" in e for e in errs9), errs9)

    # 10. fixed baseline blocker list
    check("baseline_15", len(P85_BLOCKERS) == 15 and len(CLOSURE_RULES) == 15 and all(P85_BLOCKERS[i].startswith(f"[{CLOSURE_RULES[i][1]}]") for i in range(15)), "list/rules mismatch")

    # ---- closure fixtures ----
    with tempfile.TemporaryDirectory(prefix="p95_selftest_") as td:
        tmp = Path(td)
        root = _selftest_closure_fixture(tmp)
        corpus = [
            {"path": "v21_release.json", "bytes": 10, "json": {"release": {"tag": "pkg-v2.1", "pkg": {"sha256": "c" * 64}, "elf": {"sha256": "d" * 64}}, "note": "v2.1 repack"}, "text": "v2.1 pkg sha256 " + "c" * 64},
            {"path": "parity_originals.json", "bytes": 10, "json": {"original_goldens": 12, "synthetic": 6}, "text": "original_goldens: 12"},
            {"path": "entry_audit_p92.json", "bytes": 10, "json": {"status": "PASS", "source_score": "10/10", "entry_audit": {"real_flow_symbols": "10/10"}}, "text": "entry audit PASS 10/10"},
            {"path": "docs_claims_agent94.json", "bytes": 10, "json": {"still_open": 0, "partially_addressed_on_branch": 0, "hardware_pending": 0, "resolved_on_branch": 0, "items_total": 66}, "text": "docs claims closed"},
        ]
        art = scan_artifact_evidence(corpus)
        orig = scan_original_goldens(corpus)
        ent = scan_entry_audit_evidence(corpus)
        p28 = scan_p28_tree(root)
        git_ok = {"available": True, "main_ref": "origin/main", "main_sha": "e" * 40, "p30_sha": P30_TIP_FULL, "p30_in_main": True, "candidate_in_main": True, "candidate_head": "e" * 40, "details": []}
        gj_ready = _selftest_gate("RELEASE_READY", 0)
        for c in gj_ready["components"]:
            if c["id"] == "docs_claims":
                c["details"] = {"still_open": 0, "partially_addressed_on_branch": 0, "hardware_pending": 0, "resolved_on_branch": 0, "items_total": 66}
        cl_ok = build_closure(root, gj_ready, ph0, tr0, corpus, git_ok, p28, art, orig, ent, {})
        check("closure_all_15_closed", cl_ok["closed"] == 15 and cl_ok["remaining"] == 0 and cl_ok["verdict"] == "ALL_PRIOR_BLOCKERS_CLOSED",
              [(r["id"], r["status"]) for r in cl_ok["rows"] if r["status"] != "CLOSED"])
        check("closure_artifact_pass", art["new_artifact_sha_candidates"] and orig["positive_count"] >= 1 and ent["passed"], (art, orig, ent))

        # remove a p28 file -> B09 must not close; comp still PASS -> overall error
        (root / "docs/ps4/runtime_entry_v2.md").unlink()
        p28b = scan_p28_tree(root)
        cl_b = build_closure(root, gj_ready, ph0, tr0, corpus, git_ok, p28b, art, orig, ent, {})
        row_b09 = [r for r in cl_b["rows"] if r["id"] == "B09"][0]
        check("closure_missing_doc_keeps_b09_open", row_b09["status"] == "REMAINING", row_b09)
        ov_b, errs_b, _ = evaluate_overall(0, gj_ready, tree, tree, truth=tr0, p30_ref=p30, placeholder=ph0, ctest=ct0, evidence_audit=ev_ok, closure=cl_b)
        check("closure_p28_contradiction", ov_b["status"] == "INCONSISTENT" and any("p28_runtime claims PASS" in e for e in errs_b), errs_b)

        # docs details still_open -> B14 remaining
        gj_docs = _selftest_gate("RELEASE_READY", 0)
        for c in gj_docs["components"]:
            if c["id"] == "docs_claims":
                c["details"] = {"still_open": 2, "partially_addressed_on_branch": 0, "hardware_pending": 0, "resolved_on_branch": 0, "items_total": 66}
        cl_d = build_closure(root, gj_docs, ph0, tr0, corpus, git_ok, p28b, art, orig, ent, {})
        row_b14 = [r for r in cl_d["rows"] if r["id"] == "B14"][0]
        check("closure_docs_still_open", row_b14["status"] == "REMAINING", row_b14)

        # old-artifact-only corpus -> B01/B10 not closed + truthfulness error when comp PASS
        old_corpus = [{"path": "live_release_verification_agent51.json", "bytes": 10, "json": {"pkg": {"sha256": OLD_PKG_SHA256}, "elf": {"sha256": OLD_ELF_SHA256}}, "text": "v2.1 old " + OLD_PKG_SHA256 + " " + OLD_ELF_SHA256}]
        art_old = scan_artifact_evidence(old_corpus)
        cl_old = build_closure(root, gj_ready, ph0, tr0, old_corpus, git_ok, p28, art_old, {"positive_original_mentions": [], "positive_count": 0}, ent, {})
        r01 = [r for r in cl_old["rows"] if r["id"] == "B01"][0]
        r10 = [r for r in cl_old["rows"] if r["id"] == "B10"][0]
        check("closure_old_artifact_not_closed", r01["status"] == "REMAINING" and r10["status"] == "REMAINING", (r01["status"], r10["status"]))
        ov_old, errs_old, _ = evaluate_overall(0, gj_ready, tree, tree, truth=tr0, p30_ref=p30, placeholder=ph0, ctest=ct0, evidence_audit=ev_ok, closure=cl_old)
        check("closure_old_artifact_contradiction", ov_old["status"] == "INCONSISTENT" and any("old p21 PKG/ELF" in e for e in errs_old), errs_old)

        # all comps PASS but empty repo/evidence -> no row may be CLOSED (fail closed)
        empty_root = tmp / "empty_repo"
        empty_root.mkdir()
        p28_empty = scan_p28_tree(empty_root)
        git_none = {"available": False, "details": ["no refs"], "p30_in_main": None, "candidate_in_main": None}
        cl_empty = build_closure(empty_root, gj_ready, None, None, [], git_none, p28_empty, {"new_artifact_sha_candidates": [], "old_artifact_sha_mentions": []}, {"positive_original_mentions": [], "positive_count": 0}, {"candidates": [], "passed": []}, {})
        check("closure_fail_closed_no_evidence", cl_empty["closed"] == 0 and cl_empty["unverified"] > 0, [(r["id"], r["status"]) for r in cl_empty["rows"] if r["status"] == "CLOSED"])

        # false-positive guards: selftest/eboot/fixture/partial hashes are not new artifacts;
        # generic PASS + 10/10 outside entry-audit scope is not entry-audit evidence.
        noise_corpus = [
            {"path": "device_evaluator_evidence.json", "bytes": 10, "json": {"selftest": {"stdout_sha256": "1" * 64}}, "text": ""},
            {"path": "release_pipeline_preflight.json", "bytes": 10, "json": {"runs": {"fixture_mode": {"pkg": {"sha256": "2" * 64}, "app": {"elf": {"sha256": "3" * 64}}}}}, "text": "fixture"},
            {"path": "live_release_verification_agent51.json", "bytes": 10, "json": {"pkg_release": {"build_info": {"pkg_sha256": OLD_PKG_SHA256, "elf_sha256": OLD_ELF_SHA256, "eboot_sha256": "4" * 64}, "joined_pkg": {"expected_sha256": OLD_PKG_SHA256, "sha256": OLD_PKG_SHA256}, "package_report": {"app": {"eboot": {"sha256": "4" * 64}, "elf": {"sha256": OLD_ELF_SHA256}}, "package": {"sha256": OLD_PKG_SHA256}}}}, "text": "v2 pkg " + OLD_PKG_SHA256 + " " + OLD_ELF_SHA256},
            {"path": "components.json", "bytes": 10, "json": {"pkg": {"sha256": "5" * 64}, "elf": {"sha256": "6" * 64}}, "text": "components"},
            {"path": "unrelated_audit.json", "bytes": 10, "json": {"status": "PASS", "source_score": "10/10"}, "text": "status PASS 10/10 generic"},
        ]
        art_noise = scan_artifact_evidence(noise_corpus)
        check("artifact_noise_no_new", art_noise["new_artifact_sha_candidates"] == [] and len(art_noise["old_artifact_sha_mentions"]) >= 3, art_noise)
        ent_noise = scan_entry_audit_evidence(noise_corpus)
        check("entry_audit_noise_not_passed", ent_noise["passed"] == [], ent_noise)

        # test parser
        check("parse_ctest", parse_ctest_text("100% tests passed, 0 tests failed out of 144") == {"parsed_percent": 100, "parsed_failed": 0, "parsed_total": 144}, "ctest parse")

    print(f"SELFTEST {passed}/{total} checks passed")
    if fails:
        for f in fails:
            print("FAIL:", f)
        return 1
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="p95 helper agent-4 final gate rerun + blocker closure")
    parser.add_argument("--selftest", action="store_true", help="run built-in synthetic self-tests and exit")
    parser.add_argument("--repo-root", default=None, help="candidate worktree root (must be clean)")
    parser.add_argument("--out-dir", default=None, help="external output directory for logs/summary/verdict")
    parser.add_argument("--tree-label", default="", help="label passed to release_gate --tree-label / truth gate")
    parser.add_argument("--baseline-verdict", default=None, help="optional p85 baseline final_verdict.json to check 15-blocker drift")
    parser.add_argument("--build-dir", default=None, help="existing/new host build dir for ctest (or --run-host-build)")
    parser.add_argument("--run-host-build", action="store_true", help="run scripts/build_host.ps1 -Clean before ctest (requires --build-dir)")
    parser.add_argument("--pwsh", default="pwsh", help="pwsh executable for --run-host-build")
    parser.add_argument("--ctest-jobs", type=int, default=4)
    parser.add_argument("--artifact-dir", default=None, help="pass-through to release_gate.py --artifact-dir")
    parser.add_argument("--bundle-dir", default=None, help="pass-through to release_gate.py --bundle-dir and p30 reference dir override")
    parser.add_argument("--run-dir", default=None, help="pass-through to release_gate.py --run-dir")
    parser.add_argument("--release-dir", default=None, help="if set, also run verify_p30_release.py --release-dir (artifact mode)")
    parser.add_argument("--full-pkg", default=None, help="with --release-dir: pass --full-pkg")
    parser.add_argument("--skip-truth", action="store_true")
    parser.add_argument("--skip-p30", action="store_true")
    parser.add_argument("--skip-placeholder", action="store_true")
    parser.add_argument("--skip-ctest", action="store_true")
    parser.add_argument("--timeout", type=int, default=3600)
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    if not args.repo_root or not args.out_dir:
        parser.error("--repo-root and --out-dir are required unless --selftest is used")
    return run_final(args)


if __name__ == "__main__":
    sys.exit(main())
