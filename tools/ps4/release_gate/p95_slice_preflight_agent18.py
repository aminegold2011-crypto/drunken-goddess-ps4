#!/usr/bin/env python3
"""p95 helper (agent-18): final release-gate rerun PREFLIGHT audit.

This tool is NOT a release signoff and never emits RELEASE_READY on its own.
It performs two independent, fail-closed preflight checks for the p95 merged
candidate and the 13 wave-5 slice deliverables (p16/p86/p87, p20/p88/p89/p90,
p28/p91/p92/p93/p94, p95):

A. Slice deliverable preflight per slice:
   - owner branch(es) on origin, head sha/date/subject, commits ahead of the
     candidate base, whether already merged into the base;
   - non-destructive mergeability check against the base using
     ``git merge-tree --write-tree`` and exact conflict list;
   - owner task report in the branch tree: size, required headings, unchecked
     ``- [ ]`` boxes, repo paths cited in the report that are missing in the
     branch tree (warnings);
   - slice-specific acceptance contract checks on real branch tree contents
     (paths, file content, golden manifest counts, report hashes);
   - board done marker presence (``done/<task>``) with FLEET JSON parse;
   - forbidden raw-asset suffixes and oversized added files in the branch diff.

B. Candidate evidence + p85 15-blocker closure preflight (read-only):
   - re-hash every file in ``analysis/release_gate/final`` and verify
     evidence_manifest.json, components.json evidence_files and per-component
     evidence references (path traversal / missing / byte / sha mismatch);
   - verify committed verdict vs components.json and vs fresh live runs of the
     exact final commands when ``--run-gates`` is passed (release_gate.py,
     release_truth_gate.py, check_wave5_no_placeholders.py --strict,
     verify_p30_release.py);
   - freshness: verdict tree head vs candidate HEAD (equal / evidence-only
     delta parent / stale), p85 bundle reuse detection, live strict-scan and
     truth-gate and ctest mismatch detection;
   - conservative 15-row closure table for the p85 baseline blockers. A
     blocker is CLOSED only when the candidate verdict component is PASS, the
     evidence bundle is fresh/verified, and concrete artifact/source/live
     checks pass; otherwise REMAINING with explicit reasons.

Exit codes of this audit:
  0  preflight clean: all 13 slices READY (done marker, valid report, mergeable
     or already in base) and closure table consistent (closed==15 or fresh
     gate verdict is BLOCKED/PENDING_CONSOLE with truthful closure count)
  2  preflight gaps found (slices PENDING/CONFLICT/INCOMPLETE or evidence stale
     or closure/verdict inconsistent)
  1  tool/usage error
  3  --selftest ok (mirrors a4/a27 style selftests)

The authoritative release decision remains the exit code of
tools/ps4/release_gate/release_gate.py (0 = RELEASE_READY, 3 = PENDING_CONSOLE,
2 = BLOCKED); this preflight only verifies whether that decision is consistent
with slice deliverables and real evidence.
"""
from __future__ import annotations

import argparse
import datetime
import fnmatch
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMA = "dgps4.p95.slice-preflight.v1"
TOOL_ID = "tools/ps4/release_gate/p95_slice_preflight_agent18.py"
DEFAULT_BASE_REF = "origin/agent-4/help-p95"
DEFAULT_EVIDENCE_REL = "analysis/release_gate/final"
DEFAULT_VERDICT_REL = "analysis/release_gate/final_verdict.json"

P85_COMPONENTS_SHA256 = "274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937"
P85_MANIFEST_SHA256 = "e50cc314f8ab7fc77c87b93b3ae5e8d9602b52469dd997871edddbfaa9784fb2"
P85_VERDICT_SHA256 = "8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304"
P85_VERDICT_TREE_HEAD = "df88f5dd0d5d06f03e421d0278679261cf76d727"
OLD_PKG_SHA256 = "9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866"
OLD_ELF_SHA256 = "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c"

REQUIRED_COMPONENTS = [
    "host_build_tests", "release_artifacts", "parity_original", "no_placeholder",
    "device_evaluator_machinery", "signoff_truth", "release_pipeline",
    "p28_runtime", "p29_device_markers", "p30_release", "p31_hardware_attempt",
    "p34_performance", "docs_claims",
]

# Exact 15 blockers from origin/agent-2/p85 @ f32138b4 final_verdict.json
# (sha256 8f615b4d...). Used as baseline when --baseline-verdict is omitted.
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

# 15 closure rules: (B-id, component, checks). See compute_closure().
CLOSURE_RULES = [
    ("B01", "release_artifacts", ["component_pass", "new_artifact_evidence"]),
    ("B02", "release_artifacts", ["console_12_pass"]),
    ("B03", "parity_original", ["component_pass", "original_goldens_positive"]),
    ("B04", "parity_original", ["component_pass", "original_goldens_positive", "parity_tool_present"]),
    ("B05", "no_placeholder", ["component_pass", "strict_live_ok"]),
    ("B06", "p28_runtime", ["component_pass", "p28_report"]),
    ("B07", "p28_runtime", ["component_pass", "p28_entry_wired", "p28_entry_audit_evidence"]),
    ("B08", "p28_runtime", ["component_pass", "p28_modules"]),
    ("B09", "p28_runtime", ["component_pass", "p28_modules", "p28_runtime_entry_doc", "p28_real_flow_test"]),
    ("B10", "p30_release", ["component_pass", "new_artifact_evidence"]),
    ("B11", "p30_release", ["p30_in_main"]),
    ("B12", "docs_claims", ["component_pass", "console_12_pass"]),
    ("B13", "docs_claims", ["component_pass", "candidate_on_main"]),
    ("B14", "docs_claims", ["component_pass", "docs_reconciled"]),
    ("B15", "docs_claims", ["component_pass:parity_original", "original_goldens_positive", "component_pass:no_placeholder", "strict_live_ok"]),
]

# Slice acceptance contract (declared from board task briefs/acceptance text).
# Types: path, any_path, content_regex, report_regex, report_hex_not_old,
#        json_original_goldens.
SLICES = [
    {"id": "p16", "title": "Search recovered logic conformance & closure", "owner_hint": "agent-60", "report": "reports/tasks/p16.md",
     "contract": [
         {"type": "any_path", "pattern": "src/gameplay/search_runtime*", "label": "recovered search runtime source"},
         {"type": "report_regex", "regex": r"(?i)search", "label": "report documents search scope"},
     ]},
    {"id": "p86", "title": "Scoring, result & session-controller conformance", "owner_hint": "agent-5", "report": "reports/tasks/p86.md",
     "contract": [
         {"type": "path", "path": "src/gameplay/scoring.cpp", "label": "scoring implementation present"},
         {"type": "any_path", "pattern": "tests/scoring_ui/*", "label": "scoring UI tests present"},
         {"type": "report_regex", "regex": r"(?i)scoring", "label": "report documents scoring scope"},
     ]},
    {"id": "p87", "title": "Fam/skill runtime & level-data conformance", "owner_hint": "agent-50", "report": "reports/tasks/p87.md",
     "contract": [
         {"type": "any_path", "pattern": "tests/*fam*", "label": "fam skill runtime tests present"},
         {"type": "report_regex", "regex": r"(?i)fam", "label": "report documents Fam scope"},
     ]},
    {"id": "p20", "title": "Host full-playthrough core flow & deterministic trace", "owner_hint": "agent-44", "report": "reports/tasks/p20.md",
     "contract": [
         {"type": "path", "path": "docs/parity_playthrough.md", "label": "playthrough parity doc committed"},
         {"type": "report_regex", "regex": r"(?i)trace", "label": "report documents deterministic trace"},
     ]},
    {"id": "p88", "title": "Host UI & real original screenshot parity", "owner_hint": "agent-33", "report": "reports/tasks/p88.md",
     "contract": [
         {"type": "report_regex", "regex": r"(?i)screenshot", "label": "report documents screenshot parity"},
         {"type": "report_regex", "regex": r"\b[0-9a-f]{64}\b", "label": "report records evidence hashes"},
     ]},
    {"id": "p89", "title": "Original-golden parity harness (p14) integration & proof", "owner_hint": "agent-34", "report": "reports/tasks/p89.md",
     "contract": [
         {"type": "path", "path": "tools/parity/run_parity.py", "label": "p14 parity tool merged"},
         {"type": "json_original_goldens", "path": "tools/parity/goldens/manifest.json", "min_original": 1, "label": "golden manifest has >=1 original entry"},
         {"type": "report_regex", "regex": r"(?i)parity", "label": "report documents parity result/deltas"},
     ]},
    {"id": "p90", "title": "Strict wave-5 no-placeholder cleanup", "owner_hint": "agent-12", "report": "reports/tasks/p90.md",
     "contract": [
         {"type": "report_regex", "regex": r"(?i)(strict|no[_-]?placeholder)", "label": "report documents strict scan"},
         {"type": "report_regex", "regex": r"(?i)(before|after|findings)", "label": "report documents before/after findings"},
     ]},
    {"id": "p28", "title": "RuntimeEngine core & host real-flow integration", "owner_hint": "agent-13", "report": "reports/tasks/p28.md",
     "contract": [
         {"type": "path", "path": "src/ps4_app/runtime_engine.h", "label": "runtime_engine.h exists"},
         {"type": "path", "path": "src/ps4_app/runtime_engine.cpp", "label": "runtime_engine.cpp exists"},
         {"type": "path", "path": "tests/ps4_app/test_runtime_real_flow.cpp", "label": "real-flow host test integrated"},
     ]},
    {"id": "p91", "title": "PS4 entry real-flow wiring & runtime_entry_v2.md", "owner_hint": "agent-23", "report": "reports/tasks/p91.md",
     "contract": [
         {"type": "path", "path": "docs/ps4/runtime_entry_v2.md", "label": "runtime_entry_v2.md committed"},
         {"type": "content_regex", "path": "src/ps4_app/ps4_entry.cpp", "regex": r"RuntimeEngine", "label": "ps4_entry.cpp wires RuntimeEngine"},
         {"type": "report_regex", "regex": r"(?i)RuntimeEngine", "label": "report documents RuntimeEngine wiring"},
     ]},
    {"id": "p92", "title": "GNM-ON PS4 ELF build, build-path tests & strict entry audit", "owner_hint": "agent-48", "report": "reports/tasks/p92.md",
     "contract": [
         {"type": "report_regex", "regex": r"\b[0-9a-f]{64}\b", "label": "report records ELF sha256"},
         {"type": "report_regex", "regex": r"(?i)gnm", "label": "report documents GNM-ON build"},
         {"type": "report_regex", "regex": r"(?i)audit", "label": "report documents strict entry audit"},
     ]},
    {"id": "p93", "title": "PKG v2.1 repack with final runtime & release verifier", "owner_hint": "agent-51", "report": "reports/tasks/p93.md",
     "contract": [
         {"type": "report_regex", "regex": r"(?i)v2\.1", "label": "report documents PKG v2.1"},
         {"type": "report_hex_not_old", "label": "report contains a new artifact sha256 (not v2.0 pkg/p21 elf)"},
     ]},
    {"id": "p94", "title": "Docs/claims reconciliation & release evidence audit", "owner_hint": "agent-35", "report": "reports/tasks/p94.md",
     "contract": [
         {"type": "path", "path": "analysis/release_gate/p94_p85_blocker_audit.json", "label": "p85 blocker audit evidence committed"},
         {"type": "path", "path": "docs/RELEASE_GAPS.md", "label": "RELEASE_GAPS.md present"},
         {"type": "path", "path": "docs/ps4/release_signoff.md", "label": "release_signoff.md present"},
     ]},
    {"id": "p95", "title": "Final release-gate rerun & truthful signoff refresh", "owner_hint": "agent-2", "report": "reports/tasks/p95.md",
     "contract": [
         {"type": "path", "path": "analysis/release_gate/final_verdict.json", "label": "final verdict JSON committed"},
         {"type": "report_regex", "regex": r"(?i)(BLOCKED|RELEASE_READY|PENDING)", "label": "report states truthful gate verdict"},
     ]},
]

FORBIDDEN_ASSET_SUFFIXES = (
    ".ucas", ".utoc", ".pak", ".rar", ".zip", ".7z", ".tar", ".gz",
    ".exe", ".dll", ".pdb", ".wem", ".bnk", ".mp4", ".bk2", ".usm",
    ".ttf", ".otf", ".ufont", ".wav", ".ogg", ".mp3", ".flac",
)
IMAGE_SUFFIXES = (
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".tga", ".bmp", ".dds",
)
ENCODED_IMAGE_RE = re.compile(r"\.(png|jpg|jpeg|webp|gif|tga|bmp|dds)\.b64$", re.I)
EVIDENCE_CAPTURE_PREFIX = "analysis/rev/captures/"
MAX_DELIVERY_BYTES = 20 * 1024 * 1024
HEX64_RE = re.compile(r"\b[0-9a-f]{64}\b")
REPORT_PATH_RE = re.compile(
    r"(?<![\w/.-])((?:tools|analysis|tests|src|docs|scripts|reports|data|schemas|cmake|board|agent-kit)/[A-Za-z0-9_./-]+)"
)


def utcnow() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run(argv, cwd=None, timeout=300):
    """Run argv; return dict with rc/stdout/stderr (text, utf-8 replace)."""
    try:
        proc = subprocess.run(
            [str(a) for a in argv], cwd=str(cwd) if cwd else None,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout,
        )
        return {
            "rc": proc.returncode,
            "stdout": proc.stdout.decode("utf-8", errors="replace"),
            "stderr": proc.stderr.decode("utf-8", errors="replace"),
            "stdout_sha256": sha256_bytes(proc.stdout),
            "stderr_sha256": sha256_bytes(proc.stderr),
        }
    except subprocess.TimeoutExpired as exc:
        return {"rc": None, "stdout": (exc.stdout or b"").decode("utf-8", "replace"),
                "stderr": ((exc.stderr or b"") + f"\nTIMEOUT {timeout}s".encode()).decode("utf-8", "replace"),
                "timeout": True, "stdout_sha256": "", "stderr_sha256": ""}
    except Exception as exc:  # pragma: no cover - defensive
        return {"rc": None, "stdout": "", "stderr": f"EXEC_ERROR: {exc}",
                "stdout_sha256": "", "stderr_sha256": ""}


class Git:
    def __init__(self, repo: Path):
        self.repo = Path(repo)

    def raw(self, args, timeout=120):
        return run(["git", "-C", str(self.repo)] + list(args), timeout=timeout)

    def text(self, args, timeout=120):
        r = self.raw(args, timeout)
        return r["rc"], r["stdout"].strip(), r["stderr"].strip()

    def ok(self, args):
        return self.raw(args).get("rc") == 0

    def rev(self, ref):
        rc, out, _ = self.text(["rev-parse", "--verify", "-q", f"{ref}^{{commit}}"])
        return out if rc == 0 and out else None

    def show_text(self, ref, path):
        r = self.raw(["show", f"{ref}:{path}"])
        if r["rc"] != 0:
            return None
        return r["stdout"]

    def tree(self, ref):
        """Return {path: (size, sha)} for all blobs in ref tree."""
        r = self.raw(["ls-tree", "-r", "-l", ref])
        out = {}
        if r["rc"] != 0:
            return out
        for line in r["stdout"].splitlines():
            if "\t" not in line:
                continue
            meta, path = line.split("\t", 1)
            parts = meta.split()
            if len(parts) < 4 or parts[1] != "blob":
                continue
            try:
                size = int(parts[3])
            except ValueError:
                size = -1
            out[path] = (size, parts[2])
        return out

    def refs(self):
        r = self.raw(["for-each-ref",
                      "--format=%(refname)%09%(objectname)%09%(committerdate:iso-strict)%09%(subject)",
                      "refs/remotes/origin"])
        refs = {}
        if r["rc"] != 0:
            return refs
        for line in r["stdout"].splitlines():
            parts = line.split("\t", 3)
            if len(parts) == 4:
                refs[parts[0]] = {"sha": parts[1], "date": parts[2], "subject": parts[3]}
        return refs


def validate_report(text, min_bytes=900):
    data = text.encode("utf-8")
    low = text
    req = ["Summary", "Findings", "Changes", "Verification"]
    headings = {}
    for name in req:
        headings[name] = bool(re.search(rf"(?im)^##\s+.*\b{re.escape(name)}\b", low))
    headings["Handoff/Next steps"] = bool(re.search(r"(?im)^##\s+.*(Handoff|Next\s+steps)", low))
    missing_headings = [k for k, v in headings.items() if not v]
    unchecked = [ln.strip() for ln in text.splitlines() if re.match(r"^\s*[-*]\s+\[\s\]", ln)]
    result = {
        "bytes": len(data),
        "sha256": sha256_bytes(data),
        "min_bytes": min_bytes,
        "size_ok": len(data) >= min_bytes,
        "headings": headings,
        "missing_headings": missing_headings,
        "unchecked_boxes": len(unchecked),
        "valid": len(data) >= min_bytes and not missing_headings and not unchecked,
    }
    return result


def extract_claimed_paths(report_text):
    paths = set()
    for m in REPORT_PATH_RE.finditer(report_text or ""):
        tok = m.group(1).rstrip(".,;:)]}'\"`")
        if not tok or tok.endswith("/"):
            continue
        if any(ch in tok for ch in "*<>{}"):
            continue
        if "..." in tok or "//" in tok:
            continue
        if tok.startswith(("http", "C:", "c:")):
            continue
        paths.add(tok)
    return sorted(paths)


def check_contract(git: Git, branch, slice_def, report_text, tree_paths):
    results = []
    for item in slice_def.get("contract", []):
        t = item["type"]
        label = item.get("label", t)
        ok = False
        detail = ""
        if t == "path":
            ok = item["path"] in tree_paths
            detail = item["path"]
        elif t == "any_path":
            matches = [p for p in tree_paths if fnmatch.fnmatchcase(p, item["pattern"])]
            ok = bool(matches)
            detail = f"matches={matches[:3]}"
        elif t == "content_regex":
            body = git.show_text(branch, item["path"])
            ok = bool(body is not None and re.search(item["regex"], body))
            detail = f"{item['path']} regex={item['regex']!r} present={body is not None}"
        elif t == "report_regex":
            ok = bool(report_text and re.search(item["regex"], report_text))
            detail = f"regex={item['regex']!r}"
        elif t == "report_hex_not_old":
            hexes = set(HEX64_RE.findall(report_text or ""))
            fresh = sorted(h for h in hexes if h not in (OLD_PKG_SHA256, OLD_ELF_SHA256))
            ok = bool(fresh)
            detail = f"new_sha256_found={len(fresh)}"
        elif t == "json_original_goldens":
            body = git.show_text(branch, item["path"])
            count = None
            if body is not None:
                try:
                    doc = json.loads(body)
                    entries = doc.get("entries", doc.get("goldens", doc)) if isinstance(doc, dict) else doc
                    if isinstance(entries, dict):
                        entries = list(entries.values())
                    if isinstance(entries, list):
                        count = sum(1 for e in entries if isinstance(e, dict) and str(e.get("source", "")).lower() == "original")
                except Exception:
                    count = None
            ok = count is not None and count >= int(item.get("min_original", 1))
            detail = f"{item['path']} original_entries={count}"
        else:
            detail = f"unknown contract type {t}"
        results.append({"type": t, "label": label, "ok": bool(ok), "detail": detail})
    return results


def diff_forbidden_and_large(git: Git, base, branch, branch_tree):
    """Inspect diff of merge-base(base, branch)..branch for forbidden/large files.

    Hard-forbidden suffixes (binaries, packages, audio/video, fonts) always flag.
    Image payloads under analysis/rev/captures/ (runtime capture evidence) are
    classified as media evidence warnings with total bytes for policy review;
    images elsewhere are treated as forbidden raw assets.
    """
    rc, mb, _ = git.text(["merge-base", base, branch])
    mb = mb if rc == 0 and mb else base
    r = git.raw(["diff", "--name-status", mb, branch])
    forbidden, large, media, changed = [], [], [], 0
    if r["rc"] != 0:
        return {"error": r["stderr"].strip(), "changed_files": 0, "forbidden_assets": [],
                "large_added_files": [], "media_evidence": [], "media_evidence_count": 0,
                "media_evidence_bytes": 0, "ok": False}
    for line in r["stdout"].splitlines():
        if "\t" not in line:
            continue
        parts = line.split("\t")
        status = parts[0]
        path = parts[-1]
        changed += 1
        low = path.lower()
        size = branch_tree.get(path, (0, ""))[0]
        if low.endswith(FORBIDDEN_ASSET_SUFFIXES):
            forbidden.append({"status": status, "path": path, "bytes": size})
        elif low.endswith(IMAGE_SUFFIXES) or ENCODED_IMAGE_RE.search(path):
            rec = {"status": status, "path": path, "bytes": size}
            if path.startswith(EVIDENCE_CAPTURE_PREFIX):
                media.append(rec)
            else:
                forbidden.append(rec)
        if status.startswith("A") and path in branch_tree and branch_tree[path][0] >= MAX_DELIVERY_BYTES:
            large.append({"path": path, "bytes": branch_tree[path][0]})
    media_bytes = sum(x.get("bytes") or 0 for x in media)
    return {"changed_files": changed, "forbidden_assets": forbidden, "large_added_files": large,
            "media_evidence": media, "media_evidence_count": len(media),
            "media_evidence_bytes": media_bytes,
            "merge_base": mb, "ok": not forbidden and not large}


def audit_slice(git: Git, refs, slice_def, base_sha, expect_marker=True):
    sid = slice_def["id"]
    out = {
        "id": sid, "title": slice_def["title"], "owner_hint": slice_def.get("owner_hint", ""),
        "report_path": slice_def["report"],
        "owner_branches": [], "helper_branches": [], "done_marker": {"present": False, "sha": None, "fleet": None, "error": ""},
        "branch": None, "head": None, "commit_date": None, "subject": None,
        "ahead_of_base": None, "already_in_base": None,
        "merge": {"checked": False, "clean": None, "rc": None, "conflicts": [], "error": ""},
        "report": None, "contract": [], "contract_ok": None,
        "forbidden": None, "claimed_paths": {"checked": 0, "missing": []},
        "status": "MISSING", "issues": [],
    }
    owner_re = re.compile(rf"^refs/remotes/origin/agent-(\d+)/{re.escape(sid)}$")
    helper_re1 = re.compile(rf"^refs/remotes/origin/agent-(\d+)/help-{re.escape(sid)}$")
    helper_re2 = re.compile(rf"^refs/remotes/origin/helpers/{re.escape(sid)}/agent-(\d+)$")
    for ref, info in refs.items():
        if owner_re.match(ref):
            out["owner_branches"].append({"ref": ref, "sha": info["sha"], "date": info["date"], "subject": info["subject"]})
        elif helper_re1.match(ref) or helper_re2.match(ref):
            out["helper_branches"].append({"ref": ref, "sha": info["sha"], "date": info["date"]})
    out["owner_branches"].sort(key=lambda x: x["date"])
    out["helper_branches"].sort(key=lambda x: x["date"])

    done_ref = f"refs/remotes/origin/done/{sid}"
    if done_ref in refs:
        dm = out["done_marker"]
        dm["present"] = True
        dm["sha"] = refs[done_ref]["sha"]
        raw = git.raw(["log", "-1", "--format=%B", refs[done_ref]["sha"]])
        body = raw["stdout"].strip()
        dm["message"] = body[:600]
        m = re.search(r"FLEET\s*(\{.*\})", body, re.S)
        if m:
            try:
                dm["fleet"] = json.loads(m.group(1))
            except Exception as exc:
                dm["error"] = f"FLEET json parse error: {exc}"
        else:
            dm["error"] = "no FLEET JSON in done marker message"

    if not out["owner_branches"]:
        out["status"] = "MISSING"
        out["issues"].append("no owner branch agent-N/%s on origin" % sid)
        if out["done_marker"]["present"]:
            out["issues"].append("done marker present without owner branch")
        return out

    owner = out["owner_branches"][-1]
    branch = owner["ref"]
    out["branch"] = branch
    out["head"] = owner["sha"]
    out["commit_date"] = owner["date"]
    out["subject"] = owner["subject"]

    rc, cnt, _ = git.text(["rev-list", "--count", f"{base_sha}..{branch}"])
    out["ahead_of_base"] = int(cnt) if rc == 0 and cnt.isdigit() else None
    out["already_in_base"] = git.ok(["merge-base", "--is-ancestor", branch, base_sha])
    if git.ok(["merge-base", "--is-ancestor", base_sha, branch]) and out["ahead_of_base"] == 0:
        out["merge"] = {"checked": True, "clean": True, "rc": 0, "conflicts": [], "error": ""}
    else:
        mt = git.raw(["merge-tree", "--write-tree", "--messages", base_sha, branch], timeout=180)
        conflicts = []
        for line in (mt["stdout"] + "\n" + mt["stderr"]).splitlines():
            m = re.search(r"CONFLICT \([^)]*\): Merge conflict in (.+?)\s*$", line)
            if m:
                conflicts.append(m.group(1).strip())
                continue
            m = re.search(r"CONFLICT \([^)]*\): (.+?) (?:deleted|modified|added) in ", line)
            if m:
                conflicts.append(m.group(1).strip())
        clean = mt["rc"] == 0
        out["merge"] = {"checked": True, "clean": clean, "rc": mt["rc"],
                        "conflicts": sorted(set(conflicts)), "error": "" if mt["rc"] in (0, 1) else mt["stderr"].strip()[:500]}
        if not clean:
            out["issues"].append(f"merge conflict with base ({len(set(conflicts))} paths)")

    tree = git.tree(branch)
    tree_paths = set(tree.keys())

    report_text = git.show_text(branch, slice_def["report"])
    if report_text is None:
        out["report"] = {"present": False, "valid": False}
        out["issues"].append(f"owner report {slice_def['report']} missing on branch")
    else:
        rv = validate_report(report_text, min_bytes=900)
        rv["present"] = True
        out["report"] = rv
        if not rv["valid"]:
            if not rv["size_ok"]:
                out["issues"].append(f"report too small ({rv['bytes']} < {rv['min_bytes']} B)")
            if rv["missing_headings"]:
                out["issues"].append("report missing headings: " + ", ".join(rv["missing_headings"]))
            if rv["unchecked_boxes"]:
                out["issues"].append(f"report has {rv['unchecked_boxes']} unchecked - [ ] boxes")

    contract = check_contract(git, branch, slice_def, report_text or "", tree_paths)
    out["contract"] = contract
    failed = [c for c in contract if not c["ok"]]
    out["contract_ok"] = not failed
    for c in failed:
        out["issues"].append(f"contract check failed: {c['label']} ({c['detail']})")

    claimed = extract_claimed_paths(report_text or "")
    tree_dirs = set()
    for tp in tree_paths:
        parts = tp.split("/")
        for i in range(1, len(parts)):
            tree_dirs.add("/".join(parts[:i]))
    missing = [p for p in claimed if p not in tree_paths and p not in tree_dirs]
    out["claimed_paths"] = {"checked": len(claimed), "missing": missing[:60], "missing_count": len(missing)}

    forb = diff_forbidden_and_large(git, base_sha, branch, tree)
    out["forbidden"] = forb
    if forb.get("forbidden_assets"):
        out["issues"].append(f"{len(forb['forbidden_assets'])} forbidden raw-asset file(s) in branch diff")
    if forb.get("large_added_files"):
        out["issues"].append(f"{len(forb['large_added_files'])} added file(s) >= 20 MiB")
    if forb.get("media_evidence"):
        out["issues"].append(
            f"{forb['media_evidence_count']} captured-image evidence file(s) under {EVIDENCE_CAPTURE_PREFIX} "
            f"({forb['media_evidence_bytes']} B total) - policy review: keep only if accepted as small derived evidence")

    report_valid = bool(out["report"] and out["report"].get("valid"))
    forb_ok = bool(forb.get("ok"))
    if not out["merge"].get("clean"):
        out["status"] = "CONFLICT"
    elif not report_valid or not out["contract_ok"] or not forb_ok:
        out["status"] = "INCOMPLETE"
    elif not out["done_marker"]["present"]:
        out["status"] = "READY_CLAIMED"
    else:
        out["status"] = "READY_DONE"
    return out


def safe_rel(rel):
    if not isinstance(rel, str) or not rel:
        return None
    if rel.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", rel):
        return None
    parts = rel.replace("\\", "/").split("/")
    if any(p in ("", ".", "..") for p in parts):
        return None
    return rel.replace("\\", "/")


def audit_evidence_bundle(candidate_root: Path, evidence_rel: str):
    ev_dir = candidate_root / evidence_rel
    res = {
        "evidence_dir": str(ev_dir), "exists": ev_dir.is_dir(),
        "errors": [], "warnings": [],
        "components_present": False, "manifest_present": False,
        "components_sha256": None, "manifest_sha256": None,
        "manifest_entries": 0, "manifest_verified": 0,
        "component_evidence_refs": 0, "component_evidence_verified": 0,
        "evidence_files_refs": 0, "evidence_files_verified": 0,
        "actual_files": [], "unlisted_files": [],
        "components": [], "component_status": {}, "component_ids": [],
        "manifest_components_sha256": None,
    }
    if not ev_dir.is_dir():
        res["errors"].append(f"evidence dir missing: {ev_dir}")
        res["integrity_ok"] = False
        return res
    actual = sorted(p.name for p in ev_dir.iterdir() if p.is_file())
    res["actual_files"] = actual
    comp_path = ev_dir / "components.json"
    man_path = ev_dir / "evidence_manifest.json"
    comp = None
    manifest = None
    if comp_path.is_file():
        res["components_present"] = True
        res["components_sha256"] = sha256_file(comp_path)
        try:
            comp = json.loads(comp_path.read_text(encoding="utf-8"))
        except Exception as exc:
            res["errors"].append(f"components.json unparseable: {exc}")
    else:
        res["errors"].append("components.json missing")
    if man_path.is_file():
        res["manifest_present"] = True
        res["manifest_sha256"] = sha256_file(man_path)
        try:
            manifest = json.loads(man_path.read_text(encoding="utf-8"))
        except Exception as exc:
            res["errors"].append(f"evidence_manifest.json unparseable: {exc}")
    else:
        res["errors"].append("evidence_manifest.json missing")

    listed = set()
    if isinstance(manifest, dict):
        if manifest.get("schema") != "dgps4.p85.evidence-manifest.v1":
            res["errors"].append(f"manifest schema={manifest.get('schema')!r}")
        files = manifest.get("files") if isinstance(manifest.get("files"), list) else []
        res["manifest_entries"] = len(files)
        for ent in files:
            rel = safe_rel(ent.get("path")) if isinstance(ent, dict) else None
            if not rel:
                res["errors"].append(f"manifest invalid path: {ent!r}")
                continue
            listed.add(rel)
            p = ev_dir / rel
            if not p.is_file():
                res["errors"].append(f"manifest file missing: {rel}")
                continue
            data = p.read_bytes()
            ok = True
            if ent.get("bytes") is not None and ent.get("bytes") != len(data):
                res["errors"].append(f"manifest bytes mismatch {rel}: {ent.get('bytes')} != {len(data)}")
                ok = False
            if ent.get("sha256") is not None and ent.get("sha256") != sha256_bytes(data):
                res["errors"].append(f"manifest sha256 mismatch {rel}")
                ok = False
            if ok:
                res["manifest_verified"] += 1
            if rel == "components.json":
                res["manifest_components_sha256"] = ent.get("sha256")
    elif res["manifest_present"]:
        res["errors"].append("manifest files is not a list")

    if isinstance(comp, dict):
        if comp.get("schema") != "dgps4.p85.release-gate-components.v1":
            res["errors"].append(f"components schema={comp.get('schema')!r}")
        comps = comp.get("components") if isinstance(comp.get("components"), list) else []
        res["components"] = [
            {"id": c.get("id"), "status": c.get("status"), "blocker_count": len(c.get("blockers") or [])}
            for c in comps if isinstance(c, dict)
        ]
        res["component_ids"] = [c["id"] for c in res["components"]]
        res["component_status"] = {c["id"]: c["status"] for c in res["components"]}
        for cid in REQUIRED_COMPONENTS:
            if cid not in res["component_status"]:
                res["errors"].append(f"required component missing: {cid}")
        evf = comp.get("evidence_files")
        entries = evf if isinstance(evf, list) else []
        if isinstance(evf, dict):
            entries = [{"path": k, "sha256": v} for k, v in evf.items()]
        for ent in entries:
            if not isinstance(ent, dict):
                continue
            rel = safe_rel(ent.get("path"))
            if not rel:
                res["errors"].append(f"components.evidence_files invalid path: {ent!r}")
                continue
            listed.add(rel)
            p = ev_dir / rel
            if not p.is_file():
                res["errors"].append(f"components.evidence_files missing: {rel}")
                continue
            data = p.read_bytes()
            res["evidence_files_refs"] += 1
            ok = True
            if ent.get("sha256") is not None and ent.get("sha256") != sha256_bytes(data):
                res["errors"].append(f"components.evidence_files sha mismatch: {rel}")
                ok = False
            if ent.get("bytes") is not None and ent.get("bytes") != len(data):
                res["errors"].append(f"components.evidence_files bytes mismatch: {rel}")
                ok = False
            if ok:
                res["evidence_files_verified"] += 1
        for c in comps:
            if not isinstance(c, dict):
                continue
            ev = c.get("evidence") or []
            if isinstance(ev, dict):
                ev = [{"path": k, "sha256": v} for k, v in ev.items()]
            for ent in ev:
                if isinstance(ent, str):
                    rel, want = ent, None
                elif isinstance(ent, dict):
                    rel, want = ent.get("path"), ent.get("sha256")
                else:
                    continue
                rel = safe_rel(rel)
                if not rel:
                    res["errors"].append(f"component {c.get('id')} invalid evidence ref")
                    continue
                listed.add(rel)
                p = ev_dir / rel
                res["component_evidence_refs"] += 1
                if not p.is_file():
                    res["errors"].append(f"component {c.get('id')} evidence missing: {rel}")
                    continue
                if want is not None and want != sha256_file(p):
                    res["errors"].append(f"component {c.get('id')} evidence sha mismatch: {rel}")
                    continue
                res["component_evidence_verified"] += 1
    unlisted = [f for f in actual if f != "evidence_manifest.json" and f not in listed]
    res["unlisted_files"] = unlisted
    if unlisted:
        res["warnings"].append(f"{len(unlisted)} unlisted file(s) in evidence dir: {unlisted[:8]}")
    res["integrity_ok"] = not res["errors"] and res["manifest_verified"] == res["manifest_entries"] and \
        (not res["manifest_entries"] or res["manifest_components_sha256"] == res["components_sha256"])
    return res


def read_verdict(candidate_root: Path, verdict_rel: str):
    p = candidate_root / verdict_rel
    if not p.is_file():
        return None, f"verdict missing: {p}"
    try:
        return json.loads(p.read_text(encoding="utf-8")), None
    except Exception as exc:
        return None, f"verdict unparseable: {exc}"


def run_live_gates(candidate_root: Path, evidence_rel: str):
    """Run the exact final gate commands read-only (outputs to a temp dir)."""
    tmp = Path(tempfile.mkdtemp(prefix="p95_a18_preflight_"))
    res = {"tmp_dir": str(tmp), "commands": {}, "errors": []}
    py = sys.executable

    def one(name, argv, timeout, json_path=None):
        r = run(argv, cwd=candidate_root, timeout=timeout)
        rec = {"argv": argv, "rc": r["rc"], "timeout": bool(r.get("timeout")),
               "stdout_sha256": r["stdout_sha256"], "stderr_sha256": r["stderr_sha256"],
               "stdout_tail": r["stdout"][-1500:], "stderr_tail": r["stderr"][-1500:]}
        if json_path and json_path.is_file():
            try:
                rec["json"] = json.loads(json_path.read_text(encoding="utf-8"))
            except Exception as exc:
                rec["json_error"] = str(exc)
        res["commands"][name] = rec
        return rec

    strict_json = tmp / "strict.json"
    if (candidate_root / "tools/ci/check_wave5_no_placeholders.py").is_file():
        one("strict_placeholders",
            [py, "tools/ci/check_wave5_no_placeholders.py", "--root", ".", "--strict", "--json-out", str(strict_json)],
            300, strict_json)
    else:
        res["errors"].append("check_wave5_no_placeholders.py missing on candidate")

    gate_json = tmp / "verdict.json"
    if (candidate_root / "tools/ps4/release_gate/release_gate.py").is_file():
        one("release_gate",
            [py, "tools/ps4/release_gate/release_gate.py", "--root", ".", "--evidence-dir", evidence_rel,
             "--json-out", str(gate_json), "--quiet"], 300, gate_json)
    else:
        res["errors"].append("release_gate.py missing on candidate")

    truth_json = tmp / "truth.json"
    if (candidate_root / "tools/ci/release_truth_gate.py").is_file():
        one("release_truth_gate",
            [py, "tools/ci/release_truth_gate.py", "--root", ".", "--with-device-selftest",
             "--out", str(truth_json), "--quiet"], 600, truth_json)
    else:
        res["errors"].append("release_truth_gate.py missing on candidate")

    p30_json = tmp / "p30.json"
    if (candidate_root / "tools/ps4/release_gate/verify_p30_release.py").is_file():
        args = [py, "tools/ps4/release_gate/verify_p30_release.py", "--json-out", str(p30_json)]
        if (candidate_root / "analysis/bundle_v2").is_dir():
            args += ["--reference-dir", "analysis/bundle_v2"]
        one("verify_p30_release", args, 300, p30_json)
    else:
        res["errors"].append("verify_p30_release.py missing on candidate")
    return res


def live_summary(live):
    out = {"strict": None, "release_gate": None, "truth": None, "p30": None}
    if not live:
        return out
    cmds = live.get("commands", {})
    if "strict_placeholders" in cmds:
        j = cmds["strict_placeholders"].get("json") or {}
        s = j.get("summary") if isinstance(j, dict) else None
        out["strict"] = {"rc": cmds["strict_placeholders"]["rc"], "summary": s}
    if "release_gate" in cmds:
        c = cmds["release_gate"]
        j = c.get("json") or {}
        v = j.get("verdict") if isinstance(j, dict) else None
        out["release_gate"] = {"rc": c["rc"], "status": (v or {}).get("status"),
                              "blockers": len((v or {}).get("blockers") or []),
                              "exit_code_in_json": (v or {}).get("exit_code")}
    if "release_truth_gate" in cmds:
        j = cmds["release_truth_gate"].get("json") or {}
        out["truth"] = {"rc": cmds["release_truth_gate"]["rc"], "json_keys": sorted(j.keys())[:20] if isinstance(j, dict) else []}
    if "verify_p30_release" in cmds:
        c = cmds["verify_p30_release"]
        j = c.get("json") or {}
        out["p30"] = {"rc": c["rc"], "keys": sorted(j.keys())[:15] if isinstance(j, dict) else []}
    return out


def _truth_rc_evidence(ev_dir: Path):
    p = ev_dir / "truth_gate.json"
    if not p.is_file():
        return None
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None
    for key in ("exit_code", "exit", "returncode", "rc"):
        if isinstance(doc, dict) and isinstance(doc.get(key), int):
            return doc[key]
    for sub in ("summary", "verdict", "result"):
        s = doc.get(sub) if isinstance(doc, dict) else None
        if isinstance(s, dict):
            for key in ("exit_code", "exit", "returncode", "rc"):
                if isinstance(s.get(key), int):
                    return s[key]
    return None


def evaluate_freshness(git_cand, candidate_root: Path, ev, verdict, live, live_ctest_total=None):
    f = {
        "candidate_head": None, "verdict_tree_head": None, "verdict_branch": None,
        "verdict_dirty": None, "head_relation": "unknown", "delta_paths": [],
        "delta_paths_total": 0, "delta_evidence_only": None,
        "reused_p85_bundle": False, "reused_flags": [],
        "live_mismatches": [], "ctest_evidence_total": None, "ctest_live_total": live_ctest_total,
        "ctest_stale": None, "strict_evidence": None, "strict_live": None, "strict_stale": None,
        "truth_evidence_rc": None, "truth_live_rc": None, "truth_stale": None,
        "gate_live_rc": None, "gate_verdict_rc": None,
        "evidence_integrity_ok": bool(ev.get("integrity_ok")),
        "evidence_fresh_ok": False, "advisories": [],
    }
    if git_cand:
        r = git_cand.text(["rev-parse", "HEAD"])
        f["candidate_head"] = r[1] if r[0] == 0 else None
    if isinstance(verdict, dict):
        tree = verdict.get("tree") or {}
        f["verdict_tree_head"] = tree.get("head")
        f["verdict_branch"] = tree.get("branch")
        f["verdict_dirty"] = tree.get("dirty")
    vh, ch = f["verdict_tree_head"], f["candidate_head"]
    if vh and ch:
        if vh == ch:
            f["head_relation"] = "equal"
        elif git_cand:
            rc, _, _ = git_cand.text(["merge-base", "--is-ancestor", vh, ch])
            if rc == 0:
                dr = git_cand.raw(["diff", "--name-only", f"{vh}..{ch}"])
                paths = [p for p in dr["stdout"].splitlines() if p.strip()]
                f["delta_paths"] = paths[:40]
                f["delta_paths_total"] = len(paths)
                only_ev = all(p.startswith("analysis/release_gate/") for p in paths)
                f["delta_evidence_only"] = only_ev
                f["head_relation"] = "evidence_only_delta" if only_ev else "stale_code_delta"
            else:
                f["head_relation"] = "unrelated"
    if ev.get("components_sha256") == P85_COMPONENTS_SHA256:
        f["reused_flags"].append("components.json sha256 == p85 pinned bundle")
    if ev.get("manifest_sha256") == P85_MANIFEST_SHA256:
        f["reused_flags"].append("evidence_manifest.json sha256 == p85 pinned bundle")
    if vh == P85_VERDICT_TREE_HEAD:
        f["reused_flags"].append("verdict tree head == p85 tree df88f5dd")
    f["reused_p85_bundle"] = bool(f["reused_flags"])

    # verdict vs live gate
    if isinstance(verdict, dict):
        f["gate_verdict_rc"] = (verdict.get("verdict") or {}).get("exit_code")
    ls = live_summary(live)
    if ls["release_gate"] is not None:
        f["gate_live_rc"] = ls["release_gate"]["rc"]
        if f["gate_verdict_rc"] is not None and ls["release_gate"]["rc"] != f["gate_verdict_rc"]:
            f["live_mismatches"].append(f"live release_gate rc={ls['release_gate']['rc']} != verdict exit_code={f['gate_verdict_rc']}")
        vst = ((verdict or {}).get("verdict") or {}).get("status")
        if ls["release_gate"]["status"] is not None and vst and ls["release_gate"]["status"] != vst:
            f["live_mismatches"].append(f"live release_gate status={ls['release_gate']['status']} != verdict status={vst}")

    # strict placeholder evidence vs live scan
    w5 = None
    w5p = Path(ev.get("evidence_dir", "")) / "wave5_no_placeholders.json"
    if w5p.is_file():
        try:
            w5 = json.loads(w5p.read_text(encoding="utf-8"))
        except Exception:
            w5 = None
    if isinstance(w5, dict):
        s = w5.get("summary") or {}
        f["strict_evidence"] = {"blockers": s.get("blockers"), "warnings": s.get("warnings"),
                                "findings": s.get("findings"), "files_scanned": s.get("files_scanned"),
                                "status": s.get("status")}
    if ls["strict"] is not None:
        s = (ls["strict"].get("summary") or {})
        f["strict_live"] = {"rc": ls["strict"]["rc"], "blockers": s.get("blockers"),
                            "warnings": s.get("warnings"), "findings": s.get("findings"),
                            "files_scanned": s.get("files_scanned"), "status": s.get("status")}
        if f["strict_evidence"]:
            for k in ("blockers", "warnings", "findings"):
                if f["strict_evidence"].get(k) != f["strict_live"].get(k):
                    f["strict_stale"] = True
                    f["live_mismatches"].append(
                        f"strict scan evidence {k}={f['strict_evidence'].get(k)} != live {f['strict_live'].get(k)}")
        else:
            f["strict_stale"] = True
            f["live_mismatches"].append("strict scan evidence wave5_no_placeholders.json missing")

    # truth gate evidence vs live
    f["truth_evidence_rc"] = _truth_rc_evidence(Path(ev.get("evidence_dir", "")))
    if ls["truth"] is not None:
        f["truth_live_rc"] = ls["truth"]["rc"]
        if f["truth_evidence_rc"] is not None and f["truth_evidence_rc"] != f["truth_live_rc"]:
            f["truth_stale"] = True
            f["live_mismatches"].append(f"truth gate evidence rc={f['truth_evidence_rc']} != live rc={f['truth_live_rc']}")

    # host_build_ctest vs live ctest total
    hb = Path(ev.get("evidence_dir", "")) / "host_build_ctest.json"
    if hb.is_file():
        try:
            h = json.loads(hb.read_text(encoding="utf-8"))
            d = h.get("details", h)
            total = d.get("ctest_total", h.get("ctest_total"))
            if total is None and isinstance(h.get("ctest_final"), dict):
                total = h["ctest_final"].get("tests_total")
            if total is None and isinstance(d.get("ctest_final"), dict):
                total = d["ctest_final"].get("tests_total")
            f["ctest_evidence_total"] = total
        except Exception:
            pass
    if live_ctest_total is not None:
        if f["ctest_evidence_total"] != live_ctest_total:
            f["ctest_stale"] = True
            f["live_mismatches"].append(
                f"host_build_ctest ctest_total={f['ctest_evidence_total']} != live ctest total={live_ctest_total}")
        else:
            f["ctest_stale"] = False

    # verdict components vs components.json statuses
    if isinstance(verdict, dict) and ev.get("component_status"):
        vmap = {}
        for c in verdict.get("components") or []:
            if isinstance(c, dict) and c.get("id"):
                vmap[c["id"]] = c.get("status")
        for cid, st in ev["component_status"].items():
            if cid in vmap and vmap[cid] != st:
                f["live_mismatches"].append(f"verdict component {cid}={vmap[cid]} != components.json {st}")
        if "evidence_integrity" in vmap and vmap["evidence_integrity"] != "PASS":
            f["advisories"].append("verdict evidence_integrity is not PASS")

    if f["verdict_dirty"] is True:
        f["advisories"].append("verdict recorded dirty tree")
    if f["head_relation"] == "stale_code_delta":
        f["advisories"].append(f"code changed after verdict was generated ({f['delta_paths_total']} paths)")

    acceptable_rel = f["head_relation"] in ("equal", "evidence_only_delta")
    f["evidence_fresh_ok"] = bool(
        f["evidence_integrity_ok"] and acceptable_rel and not f["reused_p85_bundle"] and not f["live_mismatches"]
    )
    return f


def _find_any(candidate_root: Path, patterns):
    hits = []
    for pat in patterns:
        hits.extend(str(p.relative_to(candidate_root)).replace("\\", "/") for p in candidate_root.glob(pat) if p.is_file())
    return sorted(set(hits))


def compute_closure(base_blockers, verdict, ev, candidate_root: Path, git_cand, git_repo, fresh, live):
    ev_dir = Path(ev.get("evidence_dir", ""))
    ls = live_summary(live)
    vcomps = {}
    if isinstance(verdict, dict):
        for c in verdict.get("components") or []:
            if isinstance(c, dict) and c.get("id"):
                vcomps[c["id"]] = c
    fresh_ok = bool(fresh.get("evidence_fresh_ok"))

    def cand_text(rel):
        p = candidate_root / rel
        try:
            return p.read_text(encoding="utf-8", errors="replace") if p.is_file() else None
        except Exception:
            return None

    def cand_exists(rel):
        return (candidate_root / rel).is_file()

    def comp_pass(cid):
        c = vcomps.get(cid)
        if not c:
            return False, f"component {cid} missing in verdict"
        st = c.get("status")
        if st != "PASS":
            return False, f"component {cid} status={st}"
        if not fresh_ok:
            return False, f"component {cid} PASS not backed by fresh evidence bundle"
        return True, f"component {cid}=PASS fresh"

    def original_goldens_count():
        p = candidate_root / "tools/parity/goldens/manifest.json"
        if p.is_file():
            try:
                doc = json.loads(p.read_text(encoding="utf-8"))
                entries = doc.get("entries", doc.get("goldens", doc)) if isinstance(doc, dict) else doc
                if isinstance(entries, dict):
                    entries = list(entries.values())
                if isinstance(entries, list):
                    return sum(1 for e in entries if isinstance(e, dict) and str(e.get("source", "")).lower() == "original"), "tools/parity/goldens/manifest.json"
            except Exception as exc:
                return 0, f"manifest parse error: {exc}"
        return 0, "tools/parity/goldens/manifest.json missing"

    def strict_live_ok():
        if ls["strict"] is not None:
            s = ls["strict"].get("summary") or {}
            ok = ls["strict"]["rc"] == 0 and s.get("blockers") == 0 and s.get("findings") == 0
            return ok, f"live strict rc={ls['strict']['rc']} blockers={s.get('blockers')} findings={s.get('findings')}"
        w5p = ev_dir / "wave5_no_placeholders.json"
        if w5p.is_file():
            try:
                s = (json.loads(w5p.read_text(encoding="utf-8")).get("summary") or {})
                ok = s.get("blockers") == 0 and s.get("findings") == 0 and str(s.get("status", "")).upper() == "PASS"
                return ok, f"evidence strict blockers={s.get('blockers')} findings={s.get('findings')} status={s.get('status')} (live scan not run)"
            except Exception as exc:
                return False, f"wave5 evidence parse error: {exc}"
        return False, "no strict placeholder scan result"

    def console_12_pass():
        cg = (verdict or {}).get("console_gates") or {}
        ok = (cg.get("gates_pass") == 12 and cg.get("gates_fail") == 0 and cg.get("gates_pending") == 0
              and cg.get("run_dir_verified") is True and cg.get("record_complete") is True
              and not (cg.get("record_placeholder_fields") or []))
        detail = (f"console gates pass={cg.get('gates_pass')} pending={cg.get('gates_pending')} "
                  f"fail={cg.get('gates_fail')} run_dir_verified={cg.get('run_dir_verified')} "
                  f"record_complete={cg.get('record_complete')}")
        return ok, detail

    def new_artifact_evidence():
        reasons = []
        comps = [vcomps.get("release_artifacts"), vcomps.get("p30_release")]
        details = [c.get("details") or {} for c in comps if isinstance(c, dict)]
        if not details:
            return False, "release_artifacts/p30_release details missing"
        pkg_sha = None
        elf_vals = []
        packaged = False
        for d in details:
            pkg = d.get("pkg") if isinstance(d.get("pkg"), dict) else {}
            if isinstance(pkg.get("sha256"), str):
                pkg_sha = pkg_sha or pkg["sha256"]
            if d.get("final_runtime_packaged") is True:
                packaged = True
            def walk(obj, key=""):
                nonlocal packaged
                if isinstance(obj, dict):
                    for k, v in obj.items():
                        walk(v, k)
                elif isinstance(obj, list):
                    for v in obj:
                        walk(v, key)
                elif isinstance(obj, str) and HEX64_RE.fullmatch(obj):
                    if "elf" in key.lower():
                        elf_vals.append(obj)
            walk(d)
        ok = True
        if not packaged:
            ok = False; reasons.append("final_runtime_packaged is not true in evidence details")
        if not pkg_sha or pkg_sha == OLD_PKG_SHA256:
            ok = False; reasons.append(f"pkg sha256 missing or still old v2.0 ({str(pkg_sha)[:12]})")
        if not elf_vals:
            ok = False; reasons.append("no elf sha256 recorded in evidence details")
        elif any(e == OLD_ELF_SHA256 for e in elf_vals) and not any(e != OLD_ELF_SHA256 for e in elf_vals):
            ok = False; reasons.append("elf sha256 still old p21 ELF 796913c1")
        if ls["p30"] is not None and ls["p30"]["rc"] != 0:
            ok = False; reasons.append(f"live verify_p30_release rc={ls['p30']['rc']}")
        if ok:
            reasons.append(f"new pkg sha={pkg_sha[:12]}... final_runtime_packaged=true new elf={sorted(set(e[:12] for e in elf_vals))}")
        return ok, "; ".join(reasons)

    def p28_report():
        ok = cand_exists("reports/tasks/p28.md")
        return ok, "reports/tasks/p28.md exists" if ok else "reports/tasks/p28.md missing on candidate"

    def p28_modules():
        missing = [p for p in ("src/ps4_app/runtime_engine.h", "src/ps4_app/runtime_engine.cpp") if not cand_exists(p)]
        return (not missing), ("runtime_engine.h/.cpp present" if not missing else "missing: " + ", ".join(missing))

    def p28_entry_wired():
        txt = cand_text("src/ps4_app/ps4_entry.cpp")
        if txt is None:
            return False, "src/ps4_app/ps4_entry.cpp missing on candidate"
        ok = "RuntimeEngine" in txt
        return ok, "ps4_entry.cpp references RuntimeEngine" if ok else "ps4_entry.cpp does not reference RuntimeEngine"

    def p28_runtime_entry_doc():
        ok = cand_exists("docs/ps4/runtime_entry_v2.md")
        return ok, "docs/ps4/runtime_entry_v2.md exists" if ok else "docs/ps4/runtime_entry_v2.md missing"

    def p28_real_flow_test():
        ok = cand_exists("tests/ps4_app/test_runtime_real_flow.cpp")
        return ok, "test_runtime_real_flow.cpp exists" if ok else "test_runtime_real_flow.cpp missing"

    def p28_entry_audit_evidence():
        if not ev_dir.is_dir():
            return False, "evidence dir missing"
        for p in sorted(ev_dir.iterdir()):
            if not p.is_file() or p.suffix.lower() != ".json":
                continue
            low = p.name.lower()
            if not any(k in low for k in ("entry", "p92", "strict")):
                continue
            try:
                txt = p.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            if re.search(r'"(status|result|overall|verdict)"\s*:\s*"PASS"|"pass(ed)?"\s*:\s*true|"verified"\s*:\s*true', txt, re.I):
                return True, f"entry audit evidence {p.name} reports PASS/verified"
        return False, "no entry/p92/strict audit evidence JSON reporting PASS in evidence bundle"

    def parity_tool_present():
        ok = cand_exists("tools/parity/run_parity.py") and cand_exists("tools/parity/goldens/manifest.json")
        return ok, "tools/parity/run_parity.py + goldens manifest present" if ok else "p14 parity tooling incomplete on candidate"

    def p30_in_main():
        if git_repo is None:
            return False, "git repo unavailable"
        p30 = git_repo.rev("refs/remotes/origin/agent-4/p30") or git_repo.rev("refs/remotes/origin/done/p30")
        main = git_repo.rev("refs/remotes/origin/main")
        if not p30 or not main:
            return False, f"p30 ref={bool(p30)} main ref={bool(main)}"
        ok = git_repo.ok(["merge-base", "--is-ancestor", p30, main])
        return ok, f"p30 tip {p30[:10]} ancestor of origin/main {main[:10]}: {ok}"

    def candidate_on_main():
        ch = fresh.get("candidate_head")
        main = git_repo.rev("refs/remotes/origin/main") if git_repo else None
        if not ch or not main:
            return False, f"candidate_head={bool(ch)} main={bool(main)}"
        ok = git_repo.ok(["merge-base", "--is-ancestor", ch, main])
        return ok, f"candidate head {ch[:10]} ancestor of origin/main {main[:10]}: {ok}"

    def docs_reconciled():
        missing = [p for p in ("analysis/release_gate/p94_p85_blocker_audit.json", "docs/RELEASE_GAPS.md",
                               "docs/ps4/release_signoff.md", "reports/tasks/p94.md") if not cand_exists(p)]
        if missing:
            return False, "missing docs/p94 evidence on candidate: " + ", ".join(missing)
        st = vcomps.get("signoff_truth") or {}
        te = (st.get("details") or {}).get("truth_errors")
        if te not in (0, None):
            return False, f"signoff_truth truth_errors={te}"
        return True, "p94 audit+docs present and signoff_truth truth_errors=0"

    checks_fns = {
        "new_artifact_evidence": new_artifact_evidence,
        "console_12_pass": console_12_pass,
        "original_goldens_positive": lambda: (lambda c: (c[0] >= 1, f"original_goldens={c[0]} ({c[1]})"))(original_goldens_count()),
        "parity_tool_present": parity_tool_present,
        "strict_live_ok": strict_live_ok,
        "p28_report": p28_report,
        "p28_entry_wired": p28_entry_wired,
        "p28_entry_audit_evidence": p28_entry_audit_evidence,
        "p28_modules": p28_modules,
        "p28_runtime_entry_doc": p28_runtime_entry_doc,
        "p28_real_flow_test": p28_real_flow_test,
        "p30_in_main": p30_in_main,
        "candidate_on_main": candidate_on_main,
        "docs_reconciled": docs_reconciled,
    }

    rows = []
    closed = 0
    for idx, (bid, comp, rules) in enumerate(CLOSURE_RULES):
        base_text = base_blockers[idx] if idx < len(base_blockers) else ""
        row = {"id": bid, "component": comp, "baseline_blocker": base_text,
               "checks": [], "status": "REMAINING", "reasons": []}
        row["checks"].append({"rule": "fresh_evidence_bundle", "ok": fresh_ok,
                              "detail": "fresh verified evidence bundle" if fresh_ok
                                        else "evidence bundle stale/unverified: closure cannot be claimed"})
        for rule in rules:
            if rule == "component_pass":
                ok, detail = comp_pass(comp)
                row["checks"].append({"rule": f"component_pass:{comp}", "ok": ok, "detail": detail})
            elif rule.startswith("component_pass:"):
                cid = rule.split(":", 1)[1]
                ok, detail = comp_pass(cid)
                row["checks"].append({"rule": rule, "ok": ok, "detail": detail})
            else:
                fn = checks_fns.get(rule)
                ok, detail = fn() if fn else (False, f"unknown rule {rule}")
                row["checks"].append({"rule": rule, "ok": bool(ok), "detail": detail})
        failed = [c for c in row["checks"] if not c["ok"]]
        if not failed:
            row["status"] = "CLOSED"
            closed += 1
        else:
            row["reasons"] = [f"{c['rule']}: {c['detail']}" for c in failed]
        rows.append(row)
    return {"total": len(rows), "closed": closed, "remaining": len(rows) - closed,
            "rows": rows, "fresh_evidence_required": True, "fresh_ok": fresh_ok}


def render_markdown(result):
    lines = []
    lines.append("# p95 slice-deliverable + blocker-closure preflight (agent-18)")
    lines.append("")
    lines.append(f"- Generated: {result['generated_utc']}")
    lines.append(f"- Mode: PREFLIGHT AUDIT (not a release signoff)")
    lines.append(f"- Base: `{result['base_ref']}` @ `{(result['base_sha'] or '')[:12]}`")
    lines.append(f"- Candidate: `{result['candidate_root']}` HEAD `{(result['candidate_head'] or '')[:12]}`")
    lines.append(f"- Preflight clean: **{result['preflight_clean']}** (tool exit {result['tool_exit_code']})")
    lines.append("")
    ss = result["slice_summary"]
    lines.append("## Slice deliverables")
    lines.append("")
    lines.append(f"Summary: {ss['total']} slices = {ss['READY_DONE']} READY_DONE, {ss['READY_CLAIMED']} READY_CLAIMED, "
                 f"{ss['CONFLICT']} CONFLICT, {ss['INCOMPLETE']} INCOMPLETE, {ss['MISSING']} MISSING")
    lines.append("")
    lines.append("| slice | status | owner branch | head | ahead | merge vs base | report | done | issues |")
    lines.append("| --- | --- | --- | --- | ---: | --- | --- | --- | --- |")
    for s in result["slices"]:
        rep = "missing"
        if s.get("report") and s["report"].get("present"):
            rep = f"{s['report'].get('bytes')}B {'OK' if s['report'].get('valid') else 'INVALID'}"
        mg = "n/a"
        if s["merge"].get("checked"):
            mg = "clean" if s["merge"].get("clean") else f"CONFLICT({len(s['merge'].get('conflicts') or [])})"
        issues = "; ".join(s.get("issues") or []) or "-"
        lines.append(f"| {s['id']} | {s['status']} | `{s.get('branch') or '-'}` | `{(s.get('head') or '-')[:8]}` | "
                     f"{s.get('ahead_of_base')} | {mg} | {rep} | {'yes' if s['done_marker']['present'] else 'no'} | {issues} |")
    lines.append("")
    for s in result["slices"]:
        me = (s.get("forbidden") or {}).get("media_evidence") or []
        if me:
            lines.append(f"- `{s['id']}` adds {len(me)} captured-image evidence file(s) under {EVIDENCE_CAPTURE_PREFIX} "
                         f"({(s.get('forbidden') or {}).get('media_evidence_bytes')} B total) - policy review item")
        if s["merge"].get("conflicts"):
            lines.append(f"- `{s['id']}` merge conflicts vs base ({len(s['merge']['conflicts'])}): "
                         + ", ".join(f"`{c}`" for c in s["merge"]["conflicts"][:20]))
        if s.get("claimed_paths", {}).get("missing_count"):
            lines.append(f"- `{s['id']}` report cites {s['claimed_paths']['missing_count']} path(s) absent on branch "
                         f"(warning): " + ", ".join(f"`{p}`" for p in s["claimed_paths"]["missing"][:8]))
        if s.get("contract"):
            failed = [c for c in s["contract"] if not c["ok"]]
            if failed:
                lines.append(f"- `{s['id']}` contract gaps: " + "; ".join(f"{c['label']} ({c['detail']})" for c in failed))
    lines.append("")
    ev = result["evidence"]
    lines.append("## Candidate evidence bundle")
    lines.append("")
    lines.append(f"- Integrity OK: **{ev.get('integrity_ok')}**; manifest {ev.get('manifest_verified')}/{ev.get('manifest_entries')} verified; "
                 f"component evidence {ev.get('component_evidence_verified')}/{ev.get('component_evidence_refs')}; "
                 f"components.json sha `{ev.get('components_sha256')}`; manifest sha `{ev.get('manifest_sha256')}`")
    if ev.get("errors"):
        lines.append(f"- Errors ({len(ev['errors'])}):")
        for e in ev["errors"][:25]:
            lines.append(f"  - {e}")
    if ev.get("warnings"):
        for w in ev["warnings"][:10]:
            lines.append(f"- Warning: {w}")
    fr = result["freshness"]
    lines.append("")
    lines.append("## Freshness")
    lines.append("")
    lines.append(f"- Candidate HEAD `{fr.get('candidate_head')}` vs verdict tree head `{fr.get('verdict_tree_head')}` -> relation **{fr.get('head_relation')}**")
    lines.append(f"- Reused p85 bundle: **{fr.get('reused_p85_bundle')}** ({'; '.join(fr.get('reused_flags') or []) or 'none'})")
    lines.append(f"- Live mismatches: {len(fr.get('live_mismatches') or [])}")
    for m in fr.get("live_mismatches") or []:
        lines.append(f"  - {m}")
    lines.append(f"- Evidence fresh OK: **{fr.get('evidence_fresh_ok')}**")
    lines.append("")
    cl = result["closure"]
    lines.append("## p85 15-blocker closure preflight")
    lines.append("")
    lines.append(f"Closed: **{cl['closed']}/{cl['total']}**, remaining: {cl['remaining']} (fresh bundle required)")
    lines.append("")
    lines.append("| id | component | status | failed checks / reasons |")
    lines.append("| --- | --- | --- | --- |")
    for row in cl["rows"]:
        reason = "<br>".join(row["reasons"]) if row["reasons"] else "all checks passed"
        lines.append(f"| {row['id']} | {row['component']} | {row['status']} | {reason} |")
    lines.append("")
    so = result["signoff"]
    lines.append("## Verdict consistency (truthfulness only)")
    lines.append("")
    lines.append(f"- Committed verdict: status `{so.get('verdict_status')}` exit `{so.get('verdict_exit_code')}` blockers `{so.get('verdict_blockers')}`")
    lines.append(f"- Live gate exit: `{so.get('live_gate_rc')}`; exit consistent: `{so.get('exit_consistent')}`")
    lines.append(f"- Host components all PASS: `{so.get('host_all_pass')}`; console 12 PASS: `{so.get('console_12_pass')}`")
    lines.append(f"- Signoff recommendation: **{so.get('recommendation')}** (RELEASE_READY only when real gate exit 0)")
    if so.get("issues"):
        lines.append("- Consistency issues:")
        for i in so["issues"]:
            lines.append(f"  - {i}")
    gl = result.get("live_gates")
    if gl and gl.get("commands"):
        lines.append("")
        lines.append("## Live re-run commands (recorded)")
        lines.append("")
        for name, rec in gl["commands"].items():
            lines.append(f"- `{name}` rc=`{rec.get('rc')}` argv=`{' '.join(rec.get('argv') or [])}`")
    lines.append("")
    return "\n".join(lines)


def build_result(args):
    repo = Path(args.repo).resolve()
    git = Git(repo)
    base_ref = args.base_ref
    base_sha = git.rev(base_ref)
    if not base_sha:
        if re.fullmatch(r"[0-9a-f]{40}", base_ref or ""):
            base_sha = base_ref
        else:
            raise RuntimeError(f"base ref not resolvable: {base_ref}")
    refs = git.refs()
    slices = [audit_slice(git, refs, sd, base_sha) for sd in SLICES]
    slice_summary = {k: 0 for k in ("READY_DONE", "READY_CLAIMED", "CONFLICT", "INCOMPLETE", "MISSING")}
    for s in slices:
        slice_summary[s["status"]] = slice_summary.get(s["status"], 0) + 1
    slice_summary["total"] = len(slices)

    candidate_root = Path(args.candidate_root).resolve() if args.candidate_root else repo
    ev = audit_evidence_bundle(candidate_root, args.evidence_rel)
    verdict, verr = read_verdict(candidate_root, args.verdict_rel)
    if args.baseline_verdict:
        bv = json.loads(Path(args.baseline_verdict).read_text(encoding="utf-8"))
        base_blockers = ((bv.get("verdict") or {}).get("blockers")) or []
        baseline_source = str(args.baseline_verdict)
    else:
        base_blockers = list(P85_BLOCKERS)
        baseline_source = "embedded p85 f32138b4 / final_verdict.json 8f615b4d (15 blockers)"

    git_cand = Git(candidate_root)
    live = {}
    if args.run_gates:
        live = run_live_gates(candidate_root, args.evidence_rel)
    fresh = evaluate_freshness(git_cand, candidate_root, ev, verdict, live, args.live_ctest_total)
    closure = compute_closure(base_blockers, verdict, ev, candidate_root, git_cand, git, fresh, live)

    ls = live_summary(live)
    gate_rc = ls["release_gate"]["rc"] if ls["release_gate"] is not None else fresh.get("gate_verdict_rc")
    if gate_rc is None and isinstance(verdict, dict):
        gate_rc = (verdict.get("verdict") or {}).get("exit_code")
    verdict_status = ((verdict or {}).get("verdict") or {}).get("status")
    verdict_blockers = len(((verdict or {}).get("verdict") or {}).get("blockers") or [])
    exit_consistent = True
    issues = []
    if verr:
        issues.append(verr)
        exit_consistent = False
    if ls["release_gate"] is not None and fresh.get("gate_verdict_rc") is not None and ls["release_gate"]["rc"] != fresh.get("gate_verdict_rc"):
        exit_consistent = False
        issues.append(f"live gate rc {ls['release_gate']['rc']} != committed verdict exit {fresh.get('gate_verdict_rc')}")
    expected_status = {0: "RELEASE_READY", 3: "PENDING_CONSOLE", 2: "BLOCKED"}.get(gate_rc)
    status_consistent = True
    if isinstance(verdict, dict) and expected_status and verdict_status != expected_status:
        status_consistent = False
        issues.append(f"verdict status {verdict_status} inconsistent with exit {gate_rc} ({expected_status})")
    host_all_pass = bool(ev.get("component_status")) and all(
        ev["component_status"].get(cid) == "PASS" for cid in REQUIRED_COMPONENTS)
    if isinstance(verdict, dict):
        vstat = {c.get("id"): c.get("status") for c in verdict.get("components") or [] if isinstance(c, dict)}
        host_all_pass = host_all_pass and all(vstat.get(cid) == "PASS" for cid in REQUIRED_COMPONENTS)
    cg = (verdict or {}).get("console_gates") or {}
    console_12 = (cg.get("gates_pass") == 12 and cg.get("gates_pending") == 0 and cg.get("gates_fail") == 0
                  and cg.get("run_dir_verified") is True and cg.get("record_complete") is True)
    release_ready_valid = bool(
        gate_rc == 0 and exit_consistent and status_consistent and host_all_pass and console_12
        and closure["closed"] == closure["total"] and fresh["evidence_fresh_ok"]
    )
    recommendation = "RELEASE_READY" if release_ready_valid else "BLOCKED"
    if gate_rc == 3 and not release_ready_valid:
        recommendation = "BLOCKED"  # only exit 0 RELEASE_READY is valid signoff
    signoff = {
        "verdict_status": verdict_status, "verdict_exit_code": fresh.get("gate_verdict_rc"),
        "verdict_blockers": verdict_blockers, "live_gate_rc": (ls["release_gate"] or {}).get("rc"),
        "expected_status_from_exit": expected_status, "exit_consistent": exit_consistent,
        "status_consistent": status_consistent, "host_all_pass": host_all_pass,
        "console_12_pass": console_12, "closure_closed": closure["closed"], "closure_total": closure["total"],
        "recommendation": recommendation, "issues": issues,
        "note": "Only an actual release_gate.py exit code 0 yields RELEASE_READY; otherwise truthful BLOCKED.",
    }
    candidate_head = fresh.get("candidate_head")
    derive_ok = ev.get("integrity_ok") and bool(verdict) and not verr
    fresh_ok = bool(fresh.get("evidence_fresh_ok"))
    slices_all_done = all(s["status"] == "READY_DONE" for s in slices)
    closure_consistent = (gate_rc != 0) or (closure["closed"] == closure["total"])
    preflight_clean = bool(
        slices_all_done and ev.get("integrity_ok") and fresh_ok and exit_consistent and status_consistent
        and (recommendation == ("RELEASE_READY" if gate_rc == 0 else "BLOCKED")) and closure_consistent
    )
    result = {
        "schema": SCHEMA, "tool": TOOL_ID, "mode": "preflight-audit-not-release-signoff",
        "generated_utc": utcnow(), "repo": str(repo), "base_ref": base_ref, "base_sha": base_sha,
        "baseline_source": baseline_source, "baseline_blockers": len(base_blockers),
        "candidate_root": str(candidate_root), "candidate_head": candidate_head,
        "evidence_rel": args.evidence_rel, "verdict_rel": args.verdict_rel,
        "slices": slices, "slice_summary": slice_summary,
        "evidence": {k: v for k, v in ev.items() if k != "components"},
        "verdict_read_error": verr,
        "freshness": fresh, "closure": closure, "signoff": signoff,
        "live_gates": live, "live_summary": ls,
        "preflight_clean": preflight_clean, "tool_exit_code": 0 if preflight_clean else 2,
        "derive_ok": derive_ok,
    }
    return result


def selftest():
    """Minimal deterministic selftest of pure helpers (no git required)."""
    checks = []
    rep = ("# p1 — x\n\n## Summary\n\n" + "a" * 950 + "\n## Findings\n\nx\n## Changes\n\nx\n"
           "## Verification\n\nx\n## Handoff / Next steps\n\nx\n")
    rv = validate_report(rep, 900)
    checks.append(("report_valid_headings", rv["valid"] and rv["unchecked_boxes"] == 0))
    bad = rep + "\n- [ ] todo\n"
    checks.append(("report_unchecked_box", validate_report(bad, 900)["unchecked_boxes"] == 1))
    rv2 = validate_report("# x\n## Summary\n", 900)
    checks.append(("report_missing_headings", not rv2["valid"] and "Findings" in rv2["missing_headings"]))
    cp = extract_claimed_paths("see `tools/ci/a.py` and analysis/x.json; src/gameplay/*.cpp ignored `docs/a.md`")
    checks.append(("claimed_paths", cp == ["analysis/x.json", "docs/a.md", "tools/ci/a.py"]))
    checks.append(("safe_rel", safe_rel("../x") is None and safe_rel("a/b.json") == "a/b.json" and safe_rel("/abs") is None))
    base = list(P85_BLOCKERS)
    fake_verdict = {"verdict": {"status": "BLOCKED", "exit_code": 2, "blockers": base},
                    "components": [{"id": cid, "status": "PASS"} for cid in REQUIRED_COMPONENTS],
                    "console_gates": {"gates_pass": 0, "gates_pending": 12, "gates_fail": 0,
                                      "run_dir_verified": False, "record_complete": False}}
    fake_ev = {"evidence_dir": str(Path(tempfile.gettempdir()) / "nonexistent_p95_selftest"), "integrity_ok": True,
               "component_status": {cid: "PASS" for cid in REQUIRED_COMPONENTS}}
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        fresh = {"evidence_fresh_ok": False, "candidate_head": "a" * 40}
        cl = compute_closure(base, fake_verdict, fake_ev, tdp, None, None, fresh, {})
        checks.append(("closure_stale_all_remaining", cl["closed"] == 0 and cl["remaining"] == 15))
        fresh2 = {"evidence_fresh_ok": True, "candidate_head": "a" * 40}
        cl2 = compute_closure(base, fake_verdict, fake_ev, tdp, None, None, fresh2, {})
        checks.append(("closure_pass_no_artifacts_remaining", cl2["closed"] == 0))
        evres = audit_evidence_bundle(tdp, "analysis/release_gate/final")
        checks.append(("bundle_missing_error", evres["integrity_ok"] is False and evres["errors"]))
    failed = [n for n, ok in checks if not ok]
    print(f"SELFTEST {len(checks) - len(failed)}/{len(checks)} PASS")
    for n in failed:
        print(f"FAIL {n}")
    return 0 if not failed else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="p95 agent-18 slice-deliverable + blocker-closure preflight audit")
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[3]), help="git repo with origin refs")
    ap.add_argument("--base-ref", default=DEFAULT_BASE_REF, help="candidate base ref (commit or remote ref)")
    ap.add_argument("--candidate-root", default=None, help="candidate worktree to audit (default --repo)")
    ap.add_argument("--evidence-rel", default=DEFAULT_EVIDENCE_REL)
    ap.add_argument("--verdict-rel", default=DEFAULT_VERDICT_REL)
    ap.add_argument("--baseline-verdict", default=None, help="optional p85 baseline verdict JSON (default embedded 15)")
    ap.add_argument("--run-gates", action="store_true", help="run exact final gate commands on candidate")
    ap.add_argument("--live-ctest-total", type=int, default=None, help="live ctest total observed by caller")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    try:
        result = build_result(args)
    except Exception as exc:
        print(f"PREFLIGHT ERROR: {exc}", file=sys.stderr)
        return 1
    md = render_markdown(result)
    if args.json_out:
        p = Path(args.json_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(result, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    if args.md_out:
        p = Path(args.md_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(md + "\n", encoding="utf-8")
    if not args.quiet:
        print(md)
    return result["tool_exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())




