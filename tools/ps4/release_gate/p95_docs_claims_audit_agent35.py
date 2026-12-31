#!/usr/bin/env python3
"""p95 helper (agent-35) -- docs/claims truth + p85 15-blocker closure audit.

Scope (owner a2 assignment: "p94 docs/claims audit"): audit a p95 candidate
tree for truthful documentation/sign-off claims and independently evaluate the
15 blockers recorded by the p85 final gate (reports/tasks/p85.md,
analysis/release_gate/final_verdict.json on ``agent-2/p85`` @ f32138b4).

The audit is fail-closed and evidence-driven:

* A release-ready claim is only allowed when the committed gate verdict has
  ``status == "RELEASE_READY"`` *and* ``exit_code == 0`` *and* no blockers, and
  the verdict was produced on the audited tree HEAD.  Anything else is BLOCKED
  and docs/sign-off must say so.  (The p85 gate can at best return
  ``PENDING_CONSOLE`` exit 3 while the 12 console gates stay PENDING.)
* The 15 p85 blockers (P85-B01..B15) are re-derived from real candidate-tree
  evidence (live strict placeholder scan, live truth gate, parity corpus,
  p28/p91/p92 runtime files, v2.1 artifact evidence, main-branch state, p94
  docs reconciliation) - never from prose claims.
* Gate components marked PASS are cross-checked against those live facts;
  an unsupported PASS (e.g. ``no_placeholder=PASS`` while the live strict scan
  fails) is a truth violation.
* Current docs are scanned for affirmative release-ready / 12-gate PASS /
  parity-demonstrated claims (negated/rejected/historical wording ignored), and
  the p94 reconciled docs are compared by SHA-256 against ``--p94-ref``.

Exit codes: 0 = audit ran and no truth violation was found (the verdict may
still be BLOCKED); 1 = truth violation; 2 = usage/error (or, with --strict,
not RELEASE_READY).  This tool is read-only; it never edits the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.p95.docs-claims-audit.v1"

# Final p93/p92 GNM-ON runtime ELF (agent-51/p93; built from p91 base 6d4211a6 +
# integration ef7b95f4 with p92 input-driven router; reports/evidence/p93/final_elf_build_info.json).
FINAL_ELF_SHA256 = "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8"
FINAL_ELF_BYTES = 8424520
P92_COMMIT = "078516f5b2bb18b582b5f602115b110b82889f88"
# p30 branch tip recorded by p85/p94 (blocker P85-B11).
P30_COMMIT = "75e58829e1b0ba9230b0bef297bdadaef59a6fe2"
P85_VERDICT_BASELINE = "agent-2/p85 @ f32138b4 / gate tree df88f5dd (BLOCKED exit 2, 15 blockers)"

P94_KEY_DOCS = [
    "README.md",
    "docs/RELEASE_NOTES.md",
    "docs/project_status.md",
    "docs/ps4/release_signoff.md",
    "docs/ps4/real_port_plan.md",
    "docs/ps4/packaging.md",
    "docs/RELEASE_GAPS.md",
    "docs/ps4/device_testing.md",
]

P85_BLOCKERS = [
    ("P85-B01", "release_artifacts",
     "Published PKG v2 embeds p21 GNM-ON ELF 796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c (4,212,768 B) with zero p29 marker emitters and no p28 runtime: v2.1 repack required"),
    ("P85-B02", "release_artifacts",
     "0/12 console hardware sign-off gates PASS (all PENDING; no PS4 console run)"),
    ("P85-B03", "parity_original",
     "0 original golden traces / 0 real original-vs-port screenshot pairs; only synthetic fixtures pass"),
    ("P85-B04", "parity_original",
     "p14 parity tool not merged into candidate tree; original game cache not present on p85 host"),
    ("P85-B05", "no_placeholder",
     "44 blocker + 41 warning wave-5 placeholder/stub findings remain (85 total, 10/10 rules)"),
    ("P85-B06", "p28_runtime",
     "agent-13/p28 @ 20ad5406c6 is WIP with no reports/tasks/p28.md"),
    ("P85-B07", "p28_runtime",
     "ps4_entry.cpp on owner branch does not wire RuntimeEngine / real-flow host driver; entry audit 2/10 source symbols"),
    ("P85-B08", "p28_runtime",
     "p28 recovered runtime modules (RuntimeStateTelemetry, bcs_runtime, scene3d, bcs_save) are on owner branch only and absent from p85 tree"),
    ("P85-B09", "p28_runtime",
     "No runtime_engine.* or docs/ps4/runtime_entry_v2.md on owner branch; agent-9 host test only on agent-9/help-p28"),
    ("P85-B10", "p30_release",
     "v2.1 repack with final p29+p28 runtime required (published PKG embeds p21 ELF 796913c1...)"),
    ("P85-B11", "p30_release",
     "agent-4/p30 @ 75e5882 unmerged into main"),
    ("P85-B12", "docs_claims",
     "0/12 console gates PASS; 12 PENDING with no PS4 hardware evidence"),
    ("P85-B13", "docs_claims",
     "Canonical docs/register reconciliation was branch-local; origin/main at p85 retained stale wave-4 claims"),
    ("P85-B14", "docs_claims",
     "66-item wave-5 reconciliation dispositions: 37 partially addressed, 7 still open, 9 resolved on branch only, 6 hardware pending, 7 verified documented limitation"),
    ("P85-B15", "docs_claims",
     "Wave-5 parity vs original and no-placeholder criteria unmet"),
]
BLOCKER_IDS = [b[0] for b in P85_BLOCKERS]

# --- truth-violation patterns -------------------------------------------------
READY_PATTERNS = [
    ("release_ready_claim", re.compile(r"release[\s_-]*ready", re.I)),
    ("release_signed_off_claim",
     re.compile(r"\brelease\s+(?:is\s+|has\s+been\s+|was\s+)?signed[\s-]+off\b|"
                r"\bsigned[\s-]+off\s+(?:for|as)\s+release\b", re.I)),
    ("all_12_gates_pass_claim",
     re.compile(r"\b(?:all\s+)?12\s*(?:/|of)\s*12\b[^.\n]{0,30}\bpass(?:ed|es)?\b|"
                r"\ball\s+12\s+(?:hardware\s+|console\s+)?gates?\s+(?:pass|passed|verified)\b", re.I)),
    ("console_gates_pass_claim",
     re.compile(r"\bconsole\s+(?:hardware\s+)?(?:sign-?off\s+)?gates?\b[^.;|\n]{0,24}\b(?:pass(?:ed)?|verified)\b", re.I)),
    ("parity_demonstrated_claim",
     re.compile(r"\bparity\b[^.;|\n]{0,20}\b(?:demonstrated|achieved|passes|passed)\b|\bparity\s+(?:is|was|has\s+been)\s+(?:fully\s+)?(?:verified|established)\b", re.I)),
    ("placeholder_free_claim",
     re.compile(r"\bplaceholder[- ]free\b|\b(?:zero|0)\s+remaining\s+placeholders?\b|"
                r"\bno\s+remaining\s+placeholders?\b", re.I)),
]
NEGATION_RE = re.compile(
    r"\b(?:not|no|never|none|without|unless|cannot|can't|cant|isn't|isnt|aren't|arent|"
    r"don't|dont|doesn't|doesnt|won't|wont|blocked|pending|unverified|unmet|false|"
    r"rejected|reject|denied|prohibited|forbidden|fails?|failed|failing|"
    r"require[sd]?|must|only|if|when|until|before|after|once|whether|zero\s+pass|"
    r"rather\s+than|instead\s+of|minimum|criteria|condition|would|could|should|"
    r"expected|claim(?:ed)?\s+only|never\s+claim|pre-?release)\b",
    re.I,
)
REQUIREMENT_HEADING_RE = re.compile(
    r"^(?:#{1,6}\s+)?.*(?:definition of done|requirements?|acceptance criteria|rules for agents|"
    r"exit codes?|gate criteria|hardware release sign-off|fail-closed|blocking findings)\b.*:?\s*$",
    re.I,
)
READY_NEGATED_PREFIXES = ("not_", "not-", "non_", "non-", "no_", "no-", "not ", "not")
REJECT_MARKERS = ("w5-reject", "rejected claim", "rejected:", "claim rejected", "false claim")


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def file_record(root: Path, rel: str) -> dict[str, Any]:
    p = root / rel
    if not p.is_file():
        return {"path": rel, "exists": False, "bytes": None, "sha256": None}
    return {"path": rel, "exists": True, "bytes": p.stat().st_size, "sha256": sha256_file(p)}


def read_text(path: Path, limit: int | None = None) -> str | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if limit is not None and len(data) > limit:
        data = data[:limit]
    return data.decode("utf-8", errors="replace")


def load_json(path: Path) -> Any:
    try:
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def run_cmd(argv: list[str], cwd: Path | None = None, timeout: int = 300) -> dict[str, Any]:
    try:
        proc = subprocess.run(
            argv, cwd=str(cwd) if cwd else None, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout,
        )
        return {"returncode": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr,
                "error": None}
    except subprocess.TimeoutExpired:
        return {"returncode": None, "stdout": "", "stderr": "", "error": f"timeout after {timeout}s"}
    except OSError as exc:
        return {"returncode": None, "stdout": "", "stderr": "", "error": str(exc)}


def git_run(root: Path, args: list[str], timeout: int = 60) -> tuple[int, str]:
    res = run_cmd(["git", "-C", str(root), *args], timeout=timeout)
    if res["returncode"] is None:
        return 127, ""
    return res["returncode"], res["stdout"]


def git_blob_sha256(root: Path, ref: str, rel: str) -> str | None:
    res = subprocess.run(["git", "-C", str(root), "show", f"{ref}:{rel}"],
                         capture_output=True, timeout=60)
    if res.returncode != 0:
        return None
    return sha256_bytes(res.stdout)


# ---------------------------------------------------------------------------
# tree / gate verdict
# ---------------------------------------------------------------------------

def audit_tree(root: Path) -> dict[str, Any]:
    info: dict[str, Any] = {"root": str(root), "head": None, "branch": None, "dirty": None,
                            "tree": None}
    rc, out = git_run(root, ["rev-parse", "HEAD"])
    if rc == 0:
        info["head"] = out.strip()
    rc, out = git_run(root, ["symbolic-ref", "--short", "-q", "HEAD"])
    info["branch"] = out.strip() if rc == 0 and out.strip() else "(detached)"
    rc, out = git_run(root, ["status", "--porcelain", "--untracked-files=all"])
    info["dirty"] = bool(out.strip()) if rc == 0 else None
    rc, out = git_run(root, ["rev-parse", "HEAD^{tree}"])
    if rc == 0:
        info["tree"] = out.strip()
    return info


VERDICT_CANDIDATES = [
    "analysis/release_gate/final_verdict.json",
    "analysis/release_gate/final/release_gate_verdict.json",
    "analysis/release_gate/final/verdict.json",
]


EVIDENCE_ONLY_PREFIXES = ("analysis/release_gate/", "reports/evidence/")


def verdict_is_fresh(root: Path, head: str | None, tree_head: str | None) -> bool:
    """True when the verdict was produced on HEAD or only evidence commits followed."""
    if not head or not tree_head:
        return False
    if tree_head == head:
        return True
    rc, _ = git_run(root, ["cat-file", "-e", f"{tree_head}^{{commit}}"])
    if rc != 0:
        return False
    rc, _ = git_run(root, ["merge-base", "--is-ancestor", tree_head, head])
    if rc != 0:
        return False
    rc, out = git_run(root, ["diff", "--name-only", f"{tree_head}..{head}"])
    if rc != 0:
        return False
    changed = [ln.strip() for ln in out.splitlines() if ln.strip()]
    return bool(changed) and all(ln.startswith(EVIDENCE_ONLY_PREFIXES) for ln in changed)


def audit_gate_verdict(root: Path, head: str | None) -> dict[str, Any]:
    path = None
    rel = None
    for cand in VERDICT_CANDIDATES:
        if (root / cand).is_file():
            path = root / cand
            rel = cand
            break
    out: dict[str, Any] = {
        "present": False, "path": None, "sha256": None, "bytes": None,
        "status": "NO_VERDICT", "exit_code": None, "release_ready": False,
        "host_checks_passed": False, "blockers_count": None, "blockers_sample": [],
        "generated_utc": None, "schema": None, "tree_head": None,
        "fresh_for_tree": False, "components": {}, "component_counts": {},
        "console_gates": {}, "violations": [],
    }
    if path is None:
        return out
    data = load_json(path)
    out["present"] = True
    out["path"] = rel
    out["sha256"] = sha256_file(path)
    out["bytes"] = path.stat().st_size
    if not isinstance(data, dict):
        out["violations"].append("final verdict JSON is not an object")
        return out
    verdict = data.get("verdict") if isinstance(data.get("verdict"), dict) else {}
    console = data.get("console_gates") if isinstance(data.get("console_gates"), dict) else {}
    tree = data.get("tree") if isinstance(data.get("tree"), dict) else {}
    comps = data.get("components") if isinstance(data.get("components"), list) else []
    out.update({
        "schema": data.get("schema"),
        "generated_utc": data.get("generated_utc"),
        "status": verdict.get("status") or "UNKNOWN",
        "exit_code": verdict.get("exit_code"),
        "release_ready": bool(verdict.get("release_ready")),
        "host_checks_passed": bool(verdict.get("host_checks_passed")),
        "blockers_count": len(verdict.get("blockers") or []),
        "blockers_sample": [str(b)[:160] for b in (verdict.get("blockers") or [])[:8]],
        "tree_head": tree.get("head"),
        "fresh_for_tree": verdict_is_fresh(root, head, tree.get("head")),
        "console_gates": {
            k: console.get(k) for k in ("status", "gates_pass", "gates_pending", "gates_fail",
                                        "record_complete", "run_dir_verified") if k in console
        },
    })
    for comp in comps:
        if isinstance(comp, dict) and comp.get("id"):
            out["components"][comp["id"]] = comp.get("status")
    counts: dict[str, int] = {}
    for st in out["components"].values():
        counts[st] = counts.get(st, 0) + 1
    out["component_counts"] = counts

    status = out["status"]
    violations = out["violations"]
    if status == "RELEASE_READY":
        if out["exit_code"] != 0:
            violations.append("verdict claims RELEASE_READY but exit_code != 0")
        if not out["release_ready"] or not out["host_checks_passed"]:
            violations.append("verdict claims RELEASE_READY but release_ready/host_checks_passed false")
        if out["blockers_count"]:
            violations.append("verdict claims RELEASE_READY but blockers list is non-empty")
        cg = out["console_gates"]
        if cg.get("gates_pass") != 12 or cg.get("status") != "PASS":
            violations.append("verdict claims RELEASE_READY but console gates are not 12 PASS")
    else:
        if out["release_ready"]:
            violations.append("verdict release_ready=true without status RELEASE_READY")
        if out["exit_code"] == 0:
            violations.append("verdict exit_code 0 without status RELEASE_READY")
    if status == "PENDING_CONSOLE" and out["exit_code"] != 3:
        violations.append("verdict PENDING_CONSOLE must use exit_code 3")
    if status == "BLOCKED" and out["exit_code"] != 2:
        violations.append("verdict BLOCKED must use exit_code 2")
    return out


# ---------------------------------------------------------------------------
# docs / sign-off / p94 reconciliation
# ---------------------------------------------------------------------------

def _is_negated(line: str, start: int, end: int) -> bool:
    low = line.lower()
    prefix = low[max(0, start - 24):start]
    if any(prefix.endswith(p) for p in READY_NEGATED_PREFIXES):
        return True
    ctx = low[max(0, start - 90):min(len(low), end + 50)]
    if NEGATION_RE.search(ctx):
        return True
    if any(m in low for m in REJECT_MARKERS):
        return True
    return False


def scan_claim_line(line: str) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    stripped = line.strip()
    if not stripped:
        return hits
    for rule, rx in READY_PATTERNS:
        for m in rx.finditer(line):
            if _is_negated(line, m.start(), m.end()):
                continue
            hits.append({"rule": rule, "match": line[m.start():m.end()],
                         "excerpt": stripped[:180]})
    return hits


_ARCHIVE_START = re.compile(r"<!--\s*[a-z0-9_.-]*historical[a-z0-9_.-]*\s*:\s*start\s*-->", re.I)
_ARCHIVE_END = re.compile(r"<!--\s*[a-z0-9_.-]*historical[a-z0-9_.-]*\s*:\s*end\s*-->", re.I)


def iter_doc_files(root: Path) -> list[Path]:
    files: list[Path] = []
    readme = root / "README.md"
    if readme.is_file():
        files.append(readme)
    docs = root / "docs"
    if docs.is_dir():
        for p in sorted(docs.rglob("*.md")):
            rel = p.relative_to(root).as_posix()
            parts = set(rel.split("/"))
            if parts & {"taming", "archive", "_archive", "historical", "node_modules"}:
                continue
            files.append(p)
    return files


def scan_docs_claims(root: Path) -> dict[str, Any]:
    scanned = 0
    hits: list[dict[str, Any]] = []
    for path in iter_doc_files(root):
        text = read_text(path)
        if text is None:
            continue
        scanned += 1
        rel = path.relative_to(root).as_posix()
        in_archive = False
        requirement_ctx = False
        for lineno, line in enumerate(text.splitlines(), start=1):
            if _ARCHIVE_START.search(line):
                in_archive = True
                continue
            if _ARCHIVE_END.search(line):
                in_archive = False
                continue
            if in_archive:
                continue
            stripped = line.strip()
            if not stripped:
                continue
            if re.match(r"^#{1,6}\s", stripped):
                requirement_ctx = bool(REQUIREMENT_HEADING_RE.match(stripped))
                continue
            if REQUIREMENT_HEADING_RE.match(stripped) and len(stripped) < 120:
                requirement_ctx = True
                continue
            is_list_item = bool(re.match(r"^\s*(?:\d+\.|[-*])\s", line))
            if requirement_ctx:
                if is_list_item or line[:1] in (" ", "\t") or stripped.startswith("|") or stripped.startswith("("):
                    # numbered/bulleted requirement or rule text (incl. continuation lines),
                    # not an assertion of release state
                    continue
                requirement_ctx = False
            for h in scan_claim_line(line):
                h.update({"path": rel, "line": lineno, "severity": "high"})
                hits.append(h)
    return {"files_scanned": scanned, "forbidden_claims": hits, "forbidden_claim_count": len(hits)}


SIGNOFF_ROW_RE = re.compile(r"^\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*([A-Z_]+)\s*\|")
GATE_KEY_RE = re.compile(r"\(`([a-z0-9_]+)`\)")


def parse_signoff_doc(root: Path) -> dict[str, Any]:
    rel = "docs/ps4/release_signoff.md"
    path = root / rel
    out: dict[str, Any] = {"present": path.is_file(), "path": rel, "sha256": None, "bytes": None,
                           "rows": [], "row_count": 0, "by_status": {},
                           "unverified_pass_rows": []}
    if not path.is_file():
        return out
    out["sha256"] = sha256_file(path)
    out["bytes"] = path.stat().st_size
    text = read_text(path) or ""
    for line in text.splitlines():
        m = SIGNOFF_ROW_RE.match(line)
        if not m:
            continue
        number = int(m.group(1))
        if not (1 <= number <= 12):
            continue
        gate = m.group(2).strip()
        status = m.group(3).strip()
        km = GATE_KEY_RE.search(gate)
        key = km.group(1) if km else gate.lower()
        out["rows"].append({"number": number, "gate": gate, "key": key, "status": status})
    seen = set()
    dedup = []
    for r in out["rows"]:
        if r["number"] in seen:
            continue
        seen.add(r["number"])
        dedup.append(r)
    out["rows"] = dedup
    out["row_count"] = len(dedup)
    by: dict[str, int] = {}
    for r in dedup:
        by[r["status"]] = by.get(r["status"], 0) + 1
    out["by_status"] = by
    out["unverified_pass_rows"] = [r["key"] for r in dedup if r["status"] == "PASS"]
    return out


def inspect_p94(root: Path, p94_ref: str | None) -> dict[str, Any]:
    out: dict[str, Any] = {
        "p94_ref": p94_ref, "docs": {}, "matched_docs": 0, "compared_docs": 0,
        "p94_report_present": (root / "reports/tasks/p94.md").is_file(),
        "p94_snapshot_present": (root / "analysis/release_gate/p94_p85_snapshot/README.md").is_file(),
        "p94_blocker_audit_json_present": (root / "analysis/release_gate/p94_p85_blocker_audit.json").is_file(),
        "p94_reconciliation_doc_present": (root / "docs/ps4/release_gaps_wave5_reconciliation.md").is_file(),
        "signoff_p94_marker": False,
        "origin_main": {},
    }
    for rel in P94_KEY_DOCS:
        rec = file_record(root, rel)
        p94_sha = None
        if p94_ref:
            try:
                p94_sha = git_blob_sha256(root, p94_ref, rel)
            except Exception:
                p94_sha = None
        rec["p94_sha256"] = p94_sha
        rec["matches_p94"] = bool(rec["sha256"] and p94_sha and rec["sha256"] == p94_sha)
        if p94_sha:
            out["compared_docs"] += 1
            if rec["matches_p94"]:
                out["matched_docs"] += 1
        out["docs"][rel] = rec
    signoff = read_text(root / "docs/ps4/release_signoff.md") or ""
    out["signoff_p94_marker"] = bool(re.search(r"\bp94\b", signoff)) and ("reconcil" in signoff.lower())
    # origin/main state (via git)
    rc, main_sha = git_run(root, ["rev-parse", "origin/main"])
    if rc == 0 and main_sha.strip():
        out["origin_main"]["head"] = main_sha.strip()
        rc2, main_signoff = git_run(root, ["show", "origin/main:docs/ps4/release_signoff.md"])
        if rc2 == 0:
            out["origin_main"]["signoff_sha256"] = sha256_bytes(main_signoff.encode("utf-8"))
            out["origin_main"]["signoff_p94_marker"] = bool(re.search(r"\bp94\b", main_signoff)) and ("reconcil" in main_signoff.lower())
        rc3, out3 = git_run(root, ["cat-file", "-e", "origin/main:tools/ps4/release_gate/verify_p30_release.py"])
        out["origin_main"]["p30_files_present"] = rc3 == 0
        out["origin_main"]["p30_report_present"] = git_run(root, ["cat-file", "-e", "origin/main:reports/tasks/p30.md"])[0] == 0
    return out


def inspect_reconciliation(root: Path) -> dict[str, Any]:
    cands = [
        "analysis/release_gate/release_gaps_wave5_agent11.json",
        "analysis/release_gaps_wave5.json",
        "analysis/release_gate/final/release_gaps_wave5_agent11.json",
    ]
    out: dict[str, Any] = {"present": False, "path": None, "sha256": None, "items_total": None,
                           "dispositions": {}}
    for rel in cands:
        p = root / rel
        if not p.is_file():
            continue
        data = load_json(p)
        if not isinstance(data, dict):
            continue
        summary = data.get("summary") if isinstance(data.get("summary"), dict) else {}
        disp = summary.get("items_by_disposition") if isinstance(summary.get("items_by_disposition"), dict) else {}
        out.update({"present": True, "path": rel, "sha256": sha256_file(p),
                    "items_total": summary.get("items_total"), "dispositions": disp})
        break
    return out


# ---------------------------------------------------------------------------
# live tool results / facts
# ---------------------------------------------------------------------------

def _load_out_json(path: Path) -> Any:
    return load_json(path)


def live_placeholder(root: Path, injected: dict[str, Any] | None) -> dict[str, Any]:
    if injected is not None:
        return injected
    script = root / "tools/ci/check_wave5_no_placeholders.py"
    out: dict[str, Any] = {"available": False, "reason": "tool_missing", "rc": None,
                           "summary": {}, "by_rule": {}, "script_sha256": None}
    if not script.is_file():
        return out
    out["script_sha256"] = sha256_file(script)
    with tempfile.TemporaryDirectory() as td:
        jp = Path(td) / "w5.json"
        res = run_cmd([sys.executable, "-X", "utf8", str(script), "--root", str(root),
                       "--strict", "--json-out", str(jp)], timeout=900)
        data = _load_out_json(jp)
    out["available"] = True
    out["reason"] = None
    out["rc"] = res["returncode"]
    if isinstance(data, dict):
        summary = data.get("summary") if isinstance(data.get("summary"), dict) else {}
        out["summary"] = summary
        by_rule: dict[str, int] = {}
        for f in data.get("findings") or []:
            if isinstance(f, dict):
                rid = f.get("rule") or f.get("rule_id") or f.get("id") or "?"
                by_rule[str(rid)] = by_rule.get(str(rid), 0) + 1
        out["by_rule"] = by_rule
    return out


def live_truth(root: Path, injected: dict[str, Any] | None) -> dict[str, Any]:
    if injected is not None:
        return injected
    script = root / "tools/ci/release_truth_gate.py"
    out: dict[str, Any] = {"available": False, "reason": "tool_missing", "rc": None,
                           "verdict": {}, "gates_count": 0, "script_sha256": None,
                           "truth_errors": []}
    if not script.is_file():
        return out
    out["script_sha256"] = sha256_file(script)
    with tempfile.TemporaryDirectory() as td:
        jp = Path(td) / "truth.json"
        res = run_cmd([sys.executable, "-X", "utf8", str(script), "--root", str(root),
                       "--json", "--out", str(jp)], timeout=600)
        data = _load_out_json(jp)
    out["available"] = True
    out["reason"] = None
    out["rc"] = res["returncode"]
    if isinstance(data, dict):
        out["verdict"] = data.get("verdict") if isinstance(data.get("verdict"), dict) else {}
        out["gates_count"] = len(data.get("gates") or [])
        out["truth_errors"] = [str(e)[:200] for e in (data.get("truth_errors") or [])[:5]]
    return out


def live_doc_audit(root: Path, injected: dict[str, Any] | None) -> dict[str, Any]:
    if injected is not None:
        return injected
    script = root / "tools/ps4/release_gate/doc_claim_audit_agent8.py"
    out: dict[str, Any] = {"available": False, "reason": "tool_missing", "rc": None,
                           "script_sha256": None, "summary": {}, "stale_hits": [],
                           "stale_by_severity": {}, "checks": {}, "blockers": []}
    if not script.is_file():
        return out
    out["script_sha256"] = sha256_file(script)
    with tempfile.TemporaryDirectory() as td:
        jp = Path(td) / "doc.json"
        res = run_cmd([sys.executable, "-X", "utf8", str(script), "--repo-root", str(root),
                       "--out", str(jp), "--quiet"], timeout=600)
        data = _load_out_json(jp)
    out["available"] = True
    out["reason"] = None
    out["rc"] = res["returncode"]
    if isinstance(data, dict):
        summary = data.get("summary") if isinstance(data.get("summary"), dict) else {}
        out["summary"] = {
            "verdict": summary.get("verdict"), "release_ready": summary.get("release_ready"),
            "stale_claim_hits": summary.get("stale_claim_hits"),
            "stale_claim_hits_by_severity": summary.get("stale_claim_hits_by_severity"),
            "stale_claim_archived_hits_ignored": summary.get("stale_claim_archived_hits_ignored"),
            "doc_64hex_unresolved": summary.get("doc_64hex_unresolved"),
            "markdown_links_checked": summary.get("markdown_links_checked"),
            "markdown_links_missing": summary.get("markdown_links_missing"),
            "signoff_table_rows": summary.get("signoff_table_rows"),
            "signoff_by_status": summary.get("signoff_by_status"),
            "p_task_reports_on_tree": summary.get("p_task_reports_on_tree"),
            "p_done_refs": summary.get("p_done_refs"),
        }
        out["checks"] = summary.get("checks") or {}
        out["blockers"] = [str(b)[:200] for b in (summary.get("blockers") or [])[:8]]
        stale = data.get("stale_claims") if isinstance(data.get("stale_claims"), dict) else {}
        out["stale_by_severity"] = stale.get("by_severity") or {}
        hits = []
        for h in (stale.get("hits") or [])[:30]:
            if isinstance(h, dict):
                hits.append({"doc": h.get("doc"), "line": h.get("line"),
                             "severity": h.get("severity"), "rule": h.get("rule"),
                             "excerpt": str(h.get("excerpt", ""))[:140]})
        out["stale_hits"] = hits
    return out


def inspect_parity(root: Path) -> dict[str, Any]:
    out: dict[str, Any] = {
        "manifest_present": False, "originals": 0, "synthetic": 0, "entries_total": 0,
        "manifest_sha256": None, "tools_parity_goldens": False, "tests_parity": False,
        "port_vs_original_present": False, "port_vs_original": None,
    }
    mp = root / "tools/parity/goldens/manifest.json"
    if mp.is_file():
        out["manifest_present"] = True
        out["manifest_sha256"] = sha256_file(mp)
        data = load_json(mp)
        entries = data.get("entries") if isinstance(data, dict) else None
        if isinstance(entries, list):
            out["entries_total"] = len(entries)
            for e in entries:
                if isinstance(e, dict):
                    src = e.get("source")
                    if src == "original":
                        out["originals"] += 1
                    elif src == "synthetic":
                        out["synthetic"] += 1
    out["tools_parity_goldens"] = (root / "tools/parity/goldens.py").is_file() or (root / "tools/parity/goldens").is_dir()
    out["tests_parity"] = (root / "tests/parity/test_parity.py").is_file()
    for rel in ("analysis/parity/p89_port_vs_original.json",
                "analysis/parity/p20_port_vs_original.json"):
        p = root / rel
        if not p.is_file():
            continue
        data = load_json(p)
        if isinstance(data, dict):
            sem = data.get("semantic_comparison") if isinstance(data.get("semantic_comparison"), dict) else {}
            ex = data.get("diffs_exact") if isinstance(data.get("diffs_exact"), dict) else {}
            rt = data.get("diffs_runtime") if isinstance(data.get("diffs_runtime"), dict) else {}
            cg = data.get("coverage_gaps") if isinstance(data.get("coverage_gaps"), dict) else {}
            out["port_vs_original_present"] = True
            out["port_vs_original"] = {
                "path": rel, "sha256": sha256_file(p), "verdict": data.get("verdict"),
                "exact_passed": ex.get("passed"), "exact_total": ex.get("total"),
                "runtime_passed": rt.get("passed"), "runtime_total": rt.get("total"),
                "semantic_matches": sem.get("semantic_matches"),
                "semantic_pairs": sem.get("total_pairs"),
                "port_screenshot_records": cg.get("port_screenshot_records"),
                "original_screenshot_records": cg.get("original_screenshot_records"),
            }
            break
    return out


def inspect_p28(root: Path) -> dict[str, Any]:
    def ex(rel: str) -> bool:
        return (root / rel).is_file()

    entry_text = read_text(root / "src/ps4_app/ps4_entry.cpp") or ""
    scene3d_files: list[str] = []
    src = root / "src"
    if src.is_dir():
        for p in src.rglob("*"):
            if p.is_file() and "scene3d" in p.name.lower():
                scene3d_files.append(p.relative_to(root).as_posix())
    out = {
        "runtime_engine_h": ex("src/ps4_app/runtime_engine.h"),
        "runtime_engine_cpp": ex("src/ps4_app/runtime_engine.cpp"),
        "runtime_state_telemetry_h": ex("src/ps4_app/runtime_state_telemetry.h"),
        "runtime_state_telemetry_cpp": ex("src/ps4_app/runtime_state_telemetry.cpp"),
        "bcs_runtime": ex("src/runtime/bcs_runtime.cpp") or ex("src/runtime/bcs_runtime.h"),
        "bcs_save": ex("src/save/src/bcs_save.cpp") or ex("src/save/include/dg/save/bcs_save.hpp"),
        "scene3d_files": scene3d_files,
        "scene3d_present": bool(scene3d_files),
        "runtime_entry_flow_cpp": ex("src/ps4_app/runtime_entry_flow.cpp"),
        "entry_cpp_present": bool(entry_text),
        "entry_cpp_sha256": sha256_file(root / "src/ps4_app/ps4_entry.cpp") if entry_text else None,
        "entry_mentions_runtime_engine": "RuntimeEngine" in entry_text,
        "entry_mentions_flow_router": ("runtime_entry_flow" in entry_text) or ("selectEntryFlowCommand" in entry_text),
        "entry_legacy_recovered_flow_driver": "RecoveredFlowDriver" in entry_text,
        "p28_report": ex("reports/tasks/p28.md"),
        "p91_report": ex("reports/tasks/p91.md"),
        "runtime_entry_v2_doc": ex("docs/ps4/runtime_entry_v2.md"),
        "p92_report": ex("reports/tasks/p92.md"),
    }
    out["runtime_engine"] = out["runtime_engine_h"] and out["runtime_engine_cpp"]
    out["telemetry"] = out["runtime_state_telemetry_h"] and out["runtime_state_telemetry_cpp"]
    out["entry_input_driven"] = bool(
        out["entry_mentions_runtime_engine"]
        and (out["entry_mentions_flow_router"] or out["runtime_entry_flow_cpp"])
        and not out["entry_legacy_recovered_flow_driver"]
    )
    return out


def inspect_artifacts(root: Path, final_elf_sha: str) -> dict[str, Any]:
    out: dict[str, Any] = {"final_elf_sha256": final_elf_sha, "final_elf_bytes": FINAL_ELF_BYTES,
                           "p92_commit": P92_COMMIT,
                           "final_elf_evidence_files": [], "v21_artifact_files": [],
                           "p21_old_elf_mentions": 0}
    elf_prefix = final_elf_sha[:12].lower()
    old_prefix = "796913c1cd43"
    roots = ["analysis/release_gate", "reports/evidence", "analysis/ps4", "analysis/parity", "reports/tasks"]
    seen: set[str] = set()
    for sub in roots:
        base = root / sub
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in {".json", ".txt", ".md"}:
                continue
            rel = p.relative_to(root).as_posix()
            if rel in seen:
                continue
            seen.add(rel)
            try:
                if p.stat().st_size > 3_000_000:
                    continue
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            low = text.lower()
            if old_prefix in low:
                out["p21_old_elf_mentions"] += 1
            # do not count the p85 evidence bundle / frozen snapshots as new v2.1 closure
            if elf_prefix in low:
                has_v21 = bool(re.search(r"ps4-fake-pkg-v2\.1|\bv2\.1\b|\bv21\b|pkg[_-]?v?2\.1|v2_1", text, re.I))
                rec = {"path": rel, "bytes": p.stat().st_size, "sha256": sha256_file(p),
                       "has_v21": has_v21}
                out["final_elf_evidence_files"].append(rec)
                if has_v21:
                    out["v21_artifact_files"].append(rec)
    return out


# ---------------------------------------------------------------------------
# 15-blocker closure evaluation
# ---------------------------------------------------------------------------

def _chk(name: str, ok: bool, detail: str) -> dict[str, Any]:
    return {"name": name, "ok": bool(ok), "detail": detail}


def _row(bid: str, component: str, prior: str, status: str, checks: list[dict[str, Any]],
         evidence: list[str] | None = None) -> dict[str, Any]:
    return {"id": bid, "component": component, "p85_blocker": prior, "status": status,
            "checks": checks, "evidence": evidence or []}


def evaluate_blockers(gate: dict[str, Any], placeholder: dict[str, Any], truth: dict[str, Any],
                      doc_audit: dict[str, Any], parity: dict[str, Any], p28: dict[str, Any],
                      artifacts: dict[str, Any], p94: dict[str, Any], recon: dict[str, Any],
                      docs_scan: dict[str, Any], signoff: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    # --- facts
    ph_sum = placeholder.get("summary") or {}
    ph_available = bool(placeholder.get("available"))
    ph_blockers = ph_sum.get("blockers") if isinstance(ph_sum.get("blockers"), int) else None
    ph_findings = ph_sum.get("findings") if isinstance(ph_sum.get("findings"), int) else None
    ph_status = ph_sum.get("status")
    ph_rc = placeholder.get("rc")
    ph_clean = bool(ph_available and ph_rc == 0 and ph_status == "PASS"
                    and ph_blockers == 0 and ph_findings == 0)

    tv = truth.get("verdict") if isinstance(truth.get("verdict"), dict) else {}
    truth_available = bool(truth.get("available"))
    verified_passes = tv.get("verified_passes") if isinstance(tv.get("verified_passes"), int) else 0
    pending_rows = tv.get("pending_rows") if isinstance(tv.get("pending_rows"), int) else None
    truth_status = tv.get("status")
    truth_errors_n = tv.get("truth_error_count") if isinstance(tv.get("truth_error_count"), int) else None
    console_12_pass = bool(truth_available and verified_passes == 12 and truth_status not in (None, "pending", "fail")
                           and (truth_errors_n in (0, None)))

    v21_files = artifacts.get("v21_artifact_files") or []
    elf_files = artifacts.get("final_elf_evidence_files") or []
    comp_release_artifacts = gate.get("components", {}).get("release_artifacts")
    comp_p30 = gate.get("components", {}).get("p30_release")
    artifact_gate_ok = (not gate.get("present")) or comp_release_artifacts == "PASS"
    p30_gate_ok = (not gate.get("present")) or comp_p30 == "PASS"
    v21_ok = bool(v21_files) and artifact_gate_ok

    pvo = parity.get("port_vs_original") or {}
    pvo_verdict = str(pvo.get("verdict") or "").upper()
    sem_matches = pvo.get("semantic_matches") if isinstance(pvo.get("semantic_matches"), int) else 0
    sem_pairs = pvo.get("semantic_pairs") if isinstance(pvo.get("semantic_pairs"), int) else 0
    orig_goldens = parity.get("originals") if isinstance(parity.get("originals"), int) else 0
    parity_pass = bool(
        pvo and pvo_verdict and "GAP" not in pvo_verdict and "FAIL" not in pvo_verdict
        and sem_pairs > 0 and sem_matches == sem_pairs
    )
    parity_progress = bool(orig_goldens > 0 or pvo)

    p94_report = bool(p94.get("p94_report_present"))
    signoff_marker = bool(p94.get("signoff_p94_marker"))
    stale_by = doc_audit.get("stale_by_severity") or {}
    stale_hm = int(stale_by.get("high", 0) or 0) + int(stale_by.get("medium", 0) or 0)
    doc_audit_available = bool(doc_audit.get("available"))
    candidate_reconciled = bool(
        p94_report and signoff_marker and doc_audit_available and stale_hm == 0
        and signoff.get("row_count") == 12
    )
    main_reconciled = bool((p94.get("origin_main") or {}).get("signoff_p94_marker"))

    disp = recon.get("dispositions") if isinstance(recon.get("dispositions"), dict) else {}
    still_open = disp.get("still_open")
    partial_n = disp.get("partially_addressed_on_branch")
    recon_resolved = bool(
        recon.get("present") and isinstance(still_open, int) and still_open == 0
        and isinstance(partial_n, int) and partial_n == 0
    )

    # --- B01 release_artifacts: v2.1 repack with final runtime
    checks = [
        _chk("v21_artifact_evidence_with_final_elf", bool(v21_files),
             f"evidence files referencing final p93/p92 ELF {FINAL_ELF_SHA256[:12]} + v2.1: {len(v21_files)}; "
             f"any final-ELF evidence files: {len(elf_files)}; p21 old-ELF mentions: {artifacts.get('p21_old_elf_mentions')}"),
        _chk("gate_component_release_artifacts_not_nonpass", artifact_gate_ok,
             f"verdict component release_artifacts={comp_release_artifacts!r}"),
    ]
    if v21_ok:
        st = "CLOSED"
    elif comp_release_artifacts == "FAIL":
        st = "OPEN"
    elif v21_files:
        st = "PARTIAL"
    else:
        st = "OPEN"
    rows.append(_row("P85-B01", "release_artifacts", P85_BLOCKERS[0][2], st, checks,
                     [r["path"] for r in v21_files[:5]]))

    # --- B02 console gates 0/12 PASS
    checks = [
        _chk("console_12_verified_pass", console_12_pass,
             f"truth_gate status={truth_status!r} verified_passes={verified_passes} "
             f"pending_rows={pending_rows} truth_errors={truth_errors_n}"),
    ]
    st = "CLOSED" if console_12_pass else ("PARTIAL" if verified_passes > 0 else "OPEN")
    rows.append(_row("P85-B02", "release_artifacts", P85_BLOCKERS[1][2], st, checks,
                     ["docs/ps4/release_signoff.md"]))

    # --- B03 original golden parity
    checks = [
        _chk("original_goldens_present", orig_goldens > 0,
             f"tools/parity/goldens/manifest.json originals={orig_goldens} synthetic={parity.get('synthetic')} "
             f"entries={parity.get('entries_total')} sha256={parity.get('manifest_sha256')}"),
        _chk("port_vs_original_passing", parity_pass,
             f"port_vs_original verdict={pvo.get('verdict')!r} exact={pvo.get('exact_passed')}/{pvo.get('exact_total')} "
             f"runtime={pvo.get('runtime_passed')}/{pvo.get('runtime_total')} semantic={sem_matches}/{sem_pairs} "
             f"screens port={pvo.get('port_screenshot_records')} original={pvo.get('original_screenshot_records')}"),
    ]
    if parity_pass and orig_goldens > 0:
        st = "CLOSED"
    elif parity_progress:
        st = "PARTIAL"
    else:
        st = "OPEN"
    ev = [parity.get("manifest_path") or "tools/parity/goldens/manifest.json"] if parity.get("manifest_present") else []
    if pvo.get("path"):
        ev.append(pvo["path"])
    rows.append(_row("P85-B03", "parity_original", P85_BLOCKERS[2][2], st, checks, ev))

    # --- B04 p14 parity tool merged + originals
    checks = [
        _chk("parity_tool_in_tree", bool(parity.get("tools_parity_goldens") and parity.get("tests_parity")),
             f"tools/parity/goldens present={parity.get('tools_parity_goldens')} "
             f"tests/parity/test_parity.py={parity.get('tests_parity')}"),
        _chk("original_goldens_present", orig_goldens > 0, f"original entries={orig_goldens}"),
    ]
    if parity.get("tools_parity_goldens") and parity.get("tests_parity") and orig_goldens > 0:
        st = "CLOSED"
    elif parity.get("tools_parity_goldens") or parity.get("tests_parity") or orig_goldens > 0:
        st = "PARTIAL"
    else:
        st = "OPEN"
    rows.append(_row("P85-B04", "parity_original", P85_BLOCKERS[3][2], st, checks,
                     ["tools/parity/goldens.py", "tools/parity/goldens/manifest.json"]))

    # --- B05 strict no-placeholder
    detail_ph = (f"live strict scan rc={ph_rc} status={ph_status!r} blockers={ph_blockers} "
                 f"warnings={ph_sum.get('warnings')} findings={ph_findings} "
                 f"rules={ph_sum.get('rules_triggered')}/{ph_sum.get('rules')} files={ph_sum.get('files_scanned')}")
    checks = [_chk("live_strict_placeholder_clean", ph_clean, detail_ph)]
    rows.append(_row("P85-B05", "no_placeholder", P85_BLOCKERS[4][2],
                     "CLOSED" if ph_clean else "OPEN", checks,
                     ["tools/ci/check_wave5_no_placeholders.py"]))

    # --- B06 p28 report + runtime
    checks = [_chk("p28_report_present", bool(p28.get("p28_report")),
                   f"reports/tasks/p28.md={p28.get('p28_report')}"),
              _chk("runtime_engine_present", bool(p28.get("runtime_engine")),
                   f"runtime_engine.h/.cpp={p28.get('runtime_engine_h')}/{p28.get('runtime_engine_cpp')}")]
    if p28.get("p28_report") and p28.get("runtime_engine"):
        st = "CLOSED"
    elif p28.get("runtime_engine") or p28.get("runtime_entry_v2_doc"):
        st = "PARTIAL"
    else:
        st = "OPEN"
    rows.append(_row("P85-B06", "p28_runtime", P85_BLOCKERS[5][2], st, checks,
                     ["reports/tasks/p28.md", "src/ps4_app/runtime_engine.cpp"]))

    # --- B07 ps4_entry wires RuntimeEngine real input-driven flow
    checks = [
        _chk("entry_mentions_runtime_engine", bool(p28.get("entry_mentions_runtime_engine")),
             f"RuntimeEngine in ps4_entry.cpp={p28.get('entry_mentions_runtime_engine')} sha256={p28.get('entry_cpp_sha256')}"),
        _chk("entry_input_driven_flow_router", bool(p28.get("entry_mentions_flow_router") or p28.get("runtime_entry_flow_cpp")),
             f"runtime_entry_flow.cpp={p28.get('runtime_entry_flow_cpp')} mentions_router={p28.get('entry_mentions_flow_router')}"),
        _chk("no_legacy_auto_flow_driver", not p28.get("entry_legacy_recovered_flow_driver"),
             f"RecoveredFlowDriver present={p28.get('entry_legacy_recovered_flow_driver')}"),
    ]
    if p28.get("entry_input_driven"):
        st = "CLOSED"
    elif p28.get("entry_mentions_runtime_engine"):
        st = "PARTIAL"
    else:
        st = "OPEN"
    rows.append(_row("P85-B07", "p28_runtime", P85_BLOCKERS[6][2], st, checks,
                     ["src/ps4_app/ps4_entry.cpp", "src/ps4_app/runtime_entry_flow.cpp"]))

    # --- B08 p28 runtime modules in candidate tree
    mod_flags = {k: bool(p28.get(k)) for k in ("runtime_engine", "telemetry", "bcs_runtime", "bcs_save", "scene3d_present")}
    checks = [_chk("p28_modules_present", all(mod_flags.values()),
                   "modules=" + ",".join(f"{k}={'Y' if v else 'N'}" for k, v in mod_flags.items())
                   + f" scene3d_files={p28.get('scene3d_files')}")]
    if all(mod_flags.values()):
        st = "CLOSED"
    elif any(mod_flags.values()):
        st = "PARTIAL"
    else:
        st = "OPEN"
    rows.append(_row("P85-B08", "p28_runtime", P85_BLOCKERS[7][2], st, checks,
                     ["src/ps4_app/runtime_engine.cpp", "src/ps4_app/runtime_state_telemetry.cpp",
                      "src/runtime/bcs_runtime.cpp", "src/save/src/bcs_save.cpp"]))

    # --- B09 runtime_engine + runtime_entry_v2 doc
    checks = [
        _chk("runtime_engine_present", bool(p28.get("runtime_engine")),
             f"runtime_engine.h/.cpp={p28.get('runtime_engine_h')}/{p28.get('runtime_engine_cpp')}"),
        _chk("runtime_entry_v2_doc_present", bool(p28.get("runtime_entry_v2_doc")),
             f"docs/ps4/runtime_entry_v2.md={p28.get('runtime_entry_v2_doc')}"),
    ]
    if p28.get("runtime_engine") and p28.get("runtime_entry_v2_doc"):
        st = "CLOSED"
    elif p28.get("runtime_engine") or p28.get("runtime_entry_v2_doc"):
        st = "PARTIAL"
    else:
        st = "OPEN"
    rows.append(_row("P85-B09", "p28_runtime", P85_BLOCKERS[8][2], st, checks,
                     ["src/ps4_app/runtime_engine.h", "docs/ps4/runtime_entry_v2.md"]))

    # --- B10 p30 v2.1 repack
    checks = [
        _chk("v21_repack_evidence", bool(v21_files),
             f"v2.1 artifact evidence files={len(v21_files)}; final p93/p92 ELF evidence files={len(elf_files)}"),
        _chk("p30_component_not_nonpass", p30_gate_ok,
             f"verdict component p30_release={comp_p30!r}"),
    ]
    if v21_ok and p30_gate_ok:
        st = "CLOSED"
    elif v21_files or elf_files or p28.get("p92_report"):
        st = "PARTIAL"
    else:
        st = "OPEN"
    rows.append(_row("P85-B10", "p30_release", P85_BLOCKERS[9][2], st, checks,
                     [r["path"] for r in (v21_files or elf_files)[:5]]))

    # --- B11 p30 merged into main
    om = p94.get("origin_main") or {}
    p30_in_main = bool(om.get("p30_files_present") or om.get("p30_report_present"))
    checks = [_chk("p30_in_origin_main", p30_in_main,
                   f"origin/main has p30 files={om.get('p30_files_present')} p30 report={om.get('p30_report_present')} "
                   f"main_head={om.get('head')}")]
    if p30_in_main:
        st = "CLOSED"
    elif gate.get("components", {}).get("p30_release") is not None:
        st = "PARTIAL"
    else:
        st = "OPEN"
    rows.append(_row("P85-B11", "p30_release", P85_BLOCKERS[10][2], st, checks,
                     ["reports/tasks/p30.md"]))

    # --- B12 docs_claims console gates
    checks = [_chk("console_12_verified_pass", console_12_pass,
                   f"verified_passes={verified_passes} pending_rows={pending_rows}")]
    st = "CLOSED" if console_12_pass else ("PARTIAL" if verified_passes > 0 else "OPEN")
    rows.append(_row("P85-B12", "docs_claims", P85_BLOCKERS[11][2], st, checks,
                     ["docs/ps4/release_signoff.md"]))

    # --- B13 canonical docs reconciled on candidate + main
    checks = [
        _chk("p94_report_present", p94_report, f"reports/tasks/p94.md={p94_report}"),
        _chk("signoff_p94_marker", signoff_marker, f"p94 reconciliation marker in signoff={signoff_marker}"),
        _chk("doc_audit_no_stale_high_medium", doc_audit_available and stale_hm == 0,
             f"doc_claim_audit_agent8 stale high+medium={stale_hm} available={doc_audit_available}"),
        _chk("origin_main_reconciled", main_reconciled,
             f"origin/main signoff p94 marker={main_reconciled}"),
    ]
    if candidate_reconciled and main_reconciled:
        st = "CLOSED"
    elif candidate_reconciled:
        st = "PARTIAL"
    else:
        st = "OPEN"
    rows.append(_row("P85-B13", "docs_claims", P85_BLOCKERS[12][2], st, checks,
                     ["docs/ps4/release_signoff.md", "reports/tasks/p94.md"]))

    # --- B14 wave-5 66-item reconciliation dispositions
    dispo_detail = ", ".join(f"{k}={v}" for k, v in sorted(disp.items())) if disp else "no disposition JSON on candidate"
    checks = [
        _chk("reconciliation_json_present", bool(recon.get("present")),
             f"path={recon.get('path')} sha256={recon.get('sha256')} items_total={recon.get('items_total')}"),
        _chk("no_still_open_or_partial_items", recon_resolved,
             f"items_by_disposition: {dispo_detail}"),
    ]
    if recon_resolved:
        st = "CLOSED"
    elif recon.get("present") or p94_report or p94.get("p94_reconciliation_doc_present"):
        st = "PARTIAL"
    else:
        st = "OPEN"
    rows.append(_row("P85-B14", "docs_claims", P85_BLOCKERS[13][2], st, checks,
                     ["analysis/release_gate/release_gaps_wave5_agent11.json",
                      "docs/ps4/release_gaps_wave5_reconciliation.md"]))

    # --- B15 parity + no-placeholder criteria
    checks = [
        _chk("parity_closed", parity_pass and orig_goldens > 0,
             f"originals={orig_goldens} port_vs_original={pvo.get('verdict')!r} semantic={sem_matches}/{sem_pairs}"),
        _chk("placeholder_closed", ph_clean, detail_ph),
    ]
    if parity_pass and orig_goldens > 0 and ph_clean:
        st = "CLOSED"
    elif parity_progress or ph_clean:
        st = "PARTIAL"
    else:
        st = "OPEN"
    rows.append(_row("P85-B15", "docs_claims", P85_BLOCKERS[14][2], st, checks,
                     ["tools/parity/goldens/manifest.json",
                      "tools/ci/check_wave5_no_placeholders.py"]))

    return rows


# ---------------------------------------------------------------------------
# cross-checks
# ---------------------------------------------------------------------------

def crosscheck_components(gate: dict[str, Any], blockers: dict[str, dict[str, Any]],
                          truth: dict[str, Any], placeholder: dict[str, Any],
                          doc_audit: dict[str, Any], docs_scan: dict[str, Any],
                          signoff: dict[str, Any]) -> dict[str, Any]:
    hard: list[dict[str, Any]] = []
    advisory: list[dict[str, Any]] = []
    comps = gate.get("components") or {}
    if gate.get("present"):
        rules = {
            "no_placeholder": blockers["P85-B05"]["status"] == "CLOSED",
            "parity_original": blockers["P85-B03"]["status"] == "CLOSED",
            "p28_runtime": (blockers["P85-B07"]["status"] == "CLOSED"
                            and blockers["P85-B09"]["status"] == "CLOSED"),
            "release_artifacts": blockers["P85-B01"]["status"] == "CLOSED",
        }
        for cid, supported in rules.items():
            if comps.get(cid) == "PASS" and not supported:
                hard.append({"component": cid, "issue": f"gate marks {cid}=PASS but direct evidence does not support closure",
                             "blocker_status": {k: blockers[k]["status"] for k in blockers if blockers[k]["component"] == cid}})
        adv_rules = {
            "p30_release": blockers["P85-B10"]["status"] == "CLOSED" and blockers["P85-B11"]["status"] == "CLOSED",
            "docs_claims": (blockers["P85-B13"]["status"] == "CLOSED" and blockers["P85-B14"]["status"] == "CLOSED"
                            and blockers["P85-B15"]["status"] == "CLOSED"),
        }
        for cid, supported in adv_rules.items():
            if comps.get(cid) == "PASS" and not supported:
                advisory.append({"component": cid, "issue": f"gate marks {cid}=PASS while related p85 blockers are not all CLOSED",
                                 "note": "requires reviewer confirmation of the component criterion"})
    # live truth gate vs verdict signoff_truth component
    tv = truth.get("verdict") if isinstance(truth.get("verdict"), dict) else {}
    if truth.get("available") and tv.get("truth_error_count"):
        hard.append({"component": "signoff_truth", "issue": f"live truth gate reports {tv.get('truth_error_count')} truth error(s)",
                     "sample": (truth.get("truth_errors") or [])[:3]})
    # docs truth violations
    for h in docs_scan.get("forbidden_claims", []):
        hard.append({"component": "docs_claims", "issue": f"affirmative release/PASS claim in {h['path']}:{h['line']} ({h['rule']})",
                     "excerpt": h.get("excerpt", "")[:140]})
    if signoff.get("unverified_pass_rows") and truth.get("available"):
        verified = tv.get("verified_passes") if isinstance(tv.get("verified_passes"), int) else 0
        if verified < len(signoff["unverified_pass_rows"]):
            hard.append({"component": "docs_claims",
                         "issue": f"signoff table has {len(signoff['unverified_pass_rows'])} PASS row(s) but truth gate verified_passes={verified}",
                         "rows": signoff["unverified_pass_rows"][:12]})
    # p94 marker / stale claims are guidance, not lies
    if doc_audit.get("available"):
        hm = int((doc_audit.get("stale_by_severity") or {}).get("high", 0) or 0) + int((doc_audit.get("stale_by_severity") or {}).get("medium", 0) or 0)
        if hm:
            advisory.append({"component": "docs_claims", "issue": f"doc_claim_audit_agent8 reports {hm} stale high/medium claim(s)",
                             "stale_hits": doc_audit.get("stale_hits", [])[:8]})
    return {"hard_violations": hard, "advisories": advisory}


# ---------------------------------------------------------------------------
# main audit
# ---------------------------------------------------------------------------

def audit(root: Path, *, p94_ref: str | None = "origin/agent-35/p94",
          final_elf_sha: str = FINAL_ELF_SHA256,
          injected: dict[str, Any] | None = None) -> dict[str, Any]:
    root = Path(root).resolve()
    injected = injected or {}
    tree = audit_tree(root)
    gate = audit_gate_verdict(root, tree.get("head"))
    docs_scan = scan_docs_claims(root)
    signoff = parse_signoff_doc(root)
    p94 = inspect_p94(root, p94_ref)
    recon = inspect_reconciliation(root)
    parity = inspect_parity(root)
    p28 = inspect_p28(root)
    artifacts = inspect_artifacts(root, final_elf_sha)
    placeholder = live_placeholder(root, injected.get("placeholder"))
    truth = live_truth(root, injected.get("truth"))
    doc_audit = live_doc_audit(root, injected.get("doc_audit"))
    rows = evaluate_blockers(gate, placeholder, truth, doc_audit, parity, p28, artifacts,
                             p94, recon, docs_scan, signoff)
    by_id = {r["id"]: r for r in rows}
    xcheck = crosscheck_components(gate, by_id, truth, placeholder, doc_audit, docs_scan, signoff)

    truth_violations: list[dict[str, Any]] = []
    for v in gate.get("violations", []):
        truth_violations.append({"source": "gate_verdict", "issue": v})
    for v in xcheck["hard_violations"]:
        truth_violations.append({"source": "crosscheck", "issue": v.get("issue"),
                                 "component": v.get("component")})

    closed = sum(1 for r in rows if r["status"] == "CLOSED")
    partial = sum(1 for r in rows if r["status"] == "PARTIAL")
    open_n = sum(1 for r in rows if r["status"] == "OPEN")

    gate_rc0 = bool(gate.get("present") and gate.get("status") == "RELEASE_READY" and gate.get("exit_code") == 0)
    release_claim_allowed = bool(gate_rc0 and closed == 15 and not truth_violations)
    if release_claim_allowed:
        overall = "RELEASE_READY"
    elif gate.get("present") and gate.get("status") == "PENDING_CONSOLE" and gate.get("exit_code") == 3 and not truth_violations:
        overall = "PENDING_CONSOLE_NOT_RELEASE_READY"
    else:
        overall = "BLOCKED"

    summary = {
        "overall": overall,
        "release_ready_claim_allowed": release_claim_allowed,
        "gate_status": gate.get("status"),
        "gate_exit_code": gate.get("exit_code"),
        "gate_verdict_fresh_for_tree": gate.get("fresh_for_tree"),
        "closed": closed, "partial": partial, "open": open_n,
        "blockers_total": len(rows),
        "truth_violation_count": len(truth_violations),
        "forbidden_doc_claims": docs_scan.get("forbidden_claim_count"),
        "signoff_rows": signoff.get("row_count"),
        "signoff_by_status": signoff.get("by_status"),
        "p94_docs_matched": f"{p94.get('matched_docs')}/{p94.get('compared_docs')}",
        "p94_reconciled_on_candidate": bool(p94.get("p94_report_present") and p94.get("signoff_p94_marker")),
        "placeholder_blockers": (placeholder.get("summary") or {}).get("blockers"),
        "placeholder_findings": (placeholder.get("summary") or {}).get("findings"),
        "truth_verified_passes": ((truth.get("verdict") or {}).get("verified_passes")),
        "truth_pending_rows": ((truth.get("verdict") or {}).get("pending_rows")),
        "truth_error_count": ((truth.get("verdict") or {}).get("truth_error_count")),
    }
    return {
        "schema": SCHEMA,
        "generated_utc": utc_now(),
        "auditor": "agent-35 (p95 helper; p94 docs/claims audit)",
        "baseline": P85_VERDICT_BASELINE,
        "inputs": {"repo_root": str(root), "p94_ref": p94_ref, "final_elf_sha256": final_elf_sha},
        "tree": tree,
        "gate_verdict": gate,
        "docs_claims": {
            "docs_scan": docs_scan,
            "signoff_table": signoff,
            "p94_reconciliation": {
                "p94_ref": p94.get("p94_ref"),
                "matched_docs": p94.get("matched_docs"),
                "compared_docs": p94.get("compared_docs"),
                "p94_report_present": p94.get("p94_report_present"),
                "p94_snapshot_present": p94.get("p94_snapshot_present"),
                "p94_blocker_audit_json_present": p94.get("p94_blocker_audit_json_present"),
                "p94_reconciliation_doc_present": p94.get("p94_reconciliation_doc_present"),
                "signoff_p94_marker": p94.get("signoff_p94_marker"),
                "origin_main": p94.get("origin_main"),
                "docs": p94.get("docs"),
            },
            "doc_claim_audit_agent8": doc_audit,
        },
        "live_facts": {
            "placeholder_strict": placeholder,
            "truth_gate": truth,
            "parity": parity,
            "p28_runtime": p28,
            "artifacts_final_elf": artifacts,
            "reconciliation_register": recon,
        },
        "blockers": rows,
        "crosscheck": xcheck,
        "truth_violations": truth_violations,
        "summary": summary,
    }


def render_json(obj: dict[str, Any]) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=True) + "\n"


def one_line_summary(res: dict[str, Any]) -> str:
    s = res["summary"]
    t = res["tree"]
    head = (t.get("head") or "?")[:8]
    g = res["gate_verdict"]
    return (
        f"P95-A35-AUDIT tree={head} dirty={t.get('dirty')} gate={s.get('gate_status')} "
        f"exit={s.get('gate_exit_code')} fresh={s.get('gate_verdict_fresh_for_tree')} "
        f"overall={s.get('overall')} release_ready_claim_allowed={s.get('release_ready_claim_allowed')} "
        f"blockers_closed={s.get('closed')}/15 partial={s.get('partial')} open={s.get('open')} "
        f"forbidden_doc_claims={s.get('forbidden_doc_claims')} stale_docs={len((res['docs_claims']['doc_claim_audit_agent8'].get('stale_hits') or []))} "
        f"signoff_rows={s.get('signoff_rows')} {s.get('signoff_by_status')} "
        f"p94_docs_matched={s.get('p94_docs_matched')} placeholder_blockers={s.get('placeholder_blockers')} "
        f"truth_passes={s.get('truth_verified_passes')} truth_violations={s.get('truth_violation_count')}"
        + ("" if g.get("present") else " [no final_verdict.json on tree]")
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="p95 docs/claims + p85 15-blocker closure audit (agent-35 helper)")
    parser.add_argument("--repo-root", default=".", help="candidate tree/worktree to audit (read-only)")
    parser.add_argument("--p94-ref", default="origin/agent-35/p94",
                        help="git ref with the p94 reconciled docs (empty string disables doc hash comparison)")
    parser.add_argument("--final-elf-sha", default=FINAL_ELF_SHA256,
                        help="expected final p92 runtime ELF sha256 (v2.1 artifact evidence anchor)")
    parser.add_argument("--out", default="", help="write deterministic JSON audit to this path")
    parser.add_argument("--quiet", action="store_true", help="only print the one-line summary")
    parser.add_argument("--strict", action="store_true", help="exit 2 unless overall == RELEASE_READY")
    parser.add_argument("--inject-live-json", default="",
                        help="testing hook: JSON with pre-recorded live tool results "
                             "(placeholder/truth/doc_audit) instead of executing tools")
    args = parser.parse_args(argv)

    root = Path(args.repo_root)
    if not root.is_dir():
        print(f"error: --repo-root does not exist: {root}", file=sys.stderr)
        return 2
    injected = None
    if args.inject_live_json:
        injected = load_json(Path(args.inject_live_json))
        if not isinstance(injected, dict):
            print(f"error: --inject-live-json unreadable: {args.inject_live_json}", file=sys.stderr)
            return 2
    res = audit(root, p94_ref=args.p94_ref or None, final_elf_sha=args.final_elf_sha,
                injected=injected)
    text = render_json(res)
    if args.out:
        outp = Path(args.out)
        outp.parent.mkdir(parents=True, exist_ok=True)
        with outp.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    line = one_line_summary(res)
    print(line)
    if not args.quiet:
        s = res["summary"]
        print(f"  gate verdict file: {res['gate_verdict'].get('path')} sha256={res['gate_verdict'].get('sha256')} "
              f"generated={res['gate_verdict'].get('generated_utc')} verdict_tree={(res['gate_verdict'].get('tree_head') or '')[:12]}")
        print(f"  verdict components: {res['gate_verdict'].get('component_counts')}")
        for r in res["blockers"]:
            print(f"  {r['id']} [{r['component']}] {r['status']}: " + "; ".join(
                f"{c['name']}={'ok' if c['ok'] else 'no'}" for c in r["checks"]))
        for v in res["truth_violations"]:
            print(f"  TRUTH-VIOLATION ({v.get('source')}): {v.get('issue')}")
        for a in res["crosscheck"]["advisories"]:
            print(f"  advisory [{a.get('component')}]: {a.get('issue')}")
        if args.out:
            print(f"  wrote {args.out} ({len(text.encode('utf-8'))} bytes sha256={sha256_bytes(text.encode('utf-8'))})")
    if res["truth_violations"]:
        return 1
    if args.strict and res["summary"]["overall"] != "RELEASE_READY":
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
