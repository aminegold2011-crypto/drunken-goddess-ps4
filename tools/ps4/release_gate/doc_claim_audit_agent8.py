#!/usr/bin/env python3
"""Wave-5 p85 S5b documentation / claim audit (agent-8, helper).

Deterministic, stdlib-only audit of the release-gate documentation on a tree:

  * README.md, docs/project_status.md, docs/ps4/real_port_plan.md,
    docs/ps4/release_signoff.md, docs/ps4/packaging.md,
    docs/ps4/device_testing.md, docs/RELEASE_GAPS.md
  * analysis/release_gaps.json (machine-readable gap register)

What it checks (all evidence is derived from the audited tree + its git refs,
no network, no wall-clock timestamps in the output JSON):

  1. stale/overclaim wording (clean-room era text, outdated snapshots,
     "not yet built" statements contradicted by committed wave 1-4 artifacts,
     unchecked plan gates, missing wave-5 docs such as RELEASE_NOTES).
     docs/RELEASE_GAPS.md checks are archive-aware: the historical wave-4 q08
     appendix (delimited by ``<!-- historical-wave4-q08-audit:start/end -->``
     comment markers, the appendix heading, or the HISTORICAL WAVE-4 AUDIT
     blockquote) is excluded from current-claim hits, while the current
     wave-5 sections stay fully checked;
  2. every 64-hex SHA-256 cited in the audited docs, resolved against the
     actual file contents in the tree (hash index), classified as an
     external third-party pin (OpenOrbis/GoldHEN) that cannot be verified
     without the external cache, or classified as a historical/artifact hash
     recorded inside the q08 archive, in analysis/release_gaps_wave5.json, or
     in analysis/release_gate/final/*.{json,txt,md}; hashes with no such
     provenance stay unresolved;
  3. the 15 committed artifacts listed in docs/RELEASE_GAPS.md section 6.1
     and analysis/release_gaps.json artifacts[] (bytes + sha256 re-hashed);
  4. relative Markdown links in the audited docs (must resolve in-tree);
  5. release_signoff.md 12-gate table statuses vs analysis/release_gaps.json
     counts (all 12 must be PENDING; no PASS without console evidence);
  6. device_testing.md section 2.4 on-console status column (all PENDING);
  7. gap-register internal consistency (subsystem counts, placeholder/unknown
     counts by kind, artifact fingerprints, base commit distance to HEAD);
  8. wave-5 presence snapshot: p01-p85 board entries, origin/done/p* refs,
     p*.md reports and wave-5 docs/artifacts on the audited tree.

Exit status: 0 when the audit ran (report verdict is in the JSON / stdout),
1 on internal error, 2 if --strict is passed and the tree is not release-ready
or any hash/link/register check failed.

Usage:
  python tools/ps4/release_gate/doc_claim_audit_agent8.py \
      --out analysis/release_gate/doc_audit_agent8.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

AUDITED_DOCS = [
    "README.md",
    "docs/project_status.md",
    "docs/ps4/real_port_plan.md",
    "docs/ps4/release_signoff.md",
    "docs/ps4/packaging.md",
    "docs/ps4/device_testing.md",
    "docs/RELEASE_GAPS.md",
]
REGISTER_JSON = "analysis/release_gaps.json"
BOARD_JSON = "board/tasks.json"
HISTORICAL_ARCHIVE_DOC = "docs/RELEASE_GAPS.md"
WAVE5_GAPS_JSON = "analysis/release_gaps_wave5.json"
FINAL_EVIDENCE_DIR = "analysis/release_gate/final"
FINAL_EVIDENCE_EXTS = (".json", ".txt", ".md")

HEX64 = re.compile(r"\b[0-9a-f]{64}\b")
SHORT_HASH = re.compile(r"\b[0-9a-f]{8}\.\.\.")
GIT_SHA = re.compile(r"\b[0-9a-f]{7,40}\b")
MD_LINK = re.compile(r"\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")

# Historical wave-4 q08 appendix delimiters in docs/RELEASE_GAPS.md.
ARCHIVE_START_COMMENT = re.compile(r"<!--\s*historical-wave4-q08-audit:start\s*-->", re.IGNORECASE)
ARCHIVE_END_COMMENT = re.compile(r"<!--\s*historical-wave4-q08-audit:end\s*-->", re.IGNORECASE)
ARCHIVE_HEADING = re.compile(
    r"^#{1,6}\s+(?:(?:\d+(?:\.\d+)*\.?\s+)?Appendix\b"
    r"|.*historical\s+wave[- ]?4\s+q08\s+audit)",
    re.IGNORECASE,
)
ARCHIVE_HISTORICAL_BLOCKQUOTE = re.compile(
    r"^>\s*\*\*HISTORICAL\s+WAVE-4\s+AUDIT\b", re.IGNORECASE
)

# Explicit stale-claim rules. Each hit reports doc/line/excerpt + correction.
STALE_RULES = [
    {
        "id": "README-CLEANROOM",
        "doc": "README.md",
        "regex": r"Clean-room PS4 port",
        "category": "stale_wording",
        "severity": "high",
        "why": "Wave 5 supersedes the clean-room port (docs/ps4/real_port_plan.md line 4); README still defines the project as a clean-room port.",
        "correction": "README: replace the clean-room description with the wave-5 real reverse-engineered port definition and link docs/ps4/real_port_plan.md + final truthful status (p33).",
    },
    {
        "id": "README-NO-WAVE5-LINK",
        "doc": "README.md",
        "regex": None,  # absence rule evaluated in code
        "category": "stale_wording",
        "severity": "medium",
        "why": "README does not mention the wave-5 real port plan (docs/ps4/real_port_plan.md) at all.",
        "correction": "README: add wave-5 plan/status/release-evidence links (p33).",
    },
    {
        "id": "STATUS-SNAPSHOT",
        "doc": "docs/project_status.md",
        "regex": r"Status snapshot: 2026-12-29, based on `origin/main` at commit `5409753`",
        "category": "stale_snapshot",
        "severity": "high",
        "why": "Project status is pinned to an old snapshot commit; current main is far ahead and wave-5 branches are not reflected.",
        "correction": "docs/project_status.md: refresh snapshot to the audited wave-5 release commit and separate wave-4 baseline from wave-5 evidence (p33).",
    },
    {
        "id": "STATUS-REPORT-COUNT",
        "doc": "docs/project_status.md",
        "regex": r"28 task reports are present in `reports/tasks/` at commit `5409753`",
        "category": "stale_count",
        "severity": "high",
        "why": "Task report count is outdated (see live_count in this audit's summary).",
        "correction": "docs/project_status.md: update task report count / merged-work table to the final tree.",
    },
    {
        "id": "STATUS-ASSETS-NOT-BUILT-1",
        "doc": "docs/project_status.md",
        "regex": r"No full converted game-asset `\.dgpack` bundle exists yet",
        "category": "contradicted_by_tree",
        "severity": "medium",
        "why": "Waves 1-4 delivered the converted reference bundle (analysis/bundle/manifest.json, 2,633 entries) and PKG v1; leaving this line as current status contradicts analysis/bundle/*.",
        "correction": "docs/project_status.md: replace with current bundle/PKG v2 status and reference analysis/bundle/ + reports/tasks/x12.md.",
    },
    {
        "id": "STATUS-ASSETS-NOT-BUILT-2",
        "doc": "docs/project_status.md",
        "regex": r"Actual converted assets are not yet built",
        "category": "contradicted_by_tree",
        "severity": "medium",
        "why": "Contradicted by committed analysis/bundle/manifest.json + reports/tasks/x12.md (reference bundle converted).",
        "correction": "docs/project_status.md: rewrite open-blocker list to wave-5 open items / hardware-PENDING gates only.",
    },
    {
        "id": "STATUS-BOARD-NEXT-STALE",
        "doc": "docs/project_status.md",
        "regex": r"Board next work \(snapshot `2026-12-29T10:48Z`\)",
        "category": "stale_snapshot",
        "severity": "medium",
        "why": "Board totals (89 tasks) and open task list are from 2026-12-29T10:48Z and are all superseded; see board_next_work_check in this audit.",
        "correction": "docs/project_status.md: replace the stale board snapshot section with final board/wave-5 status (p33).",
    },
    {
        "id": "SIGNOFF-CLEANROOM",
        "doc": "docs/ps4/release_signoff.md",
        "regex": r"fresh clean-room PS4 port",
        "category": "stale_wording",
        "severity": "medium",
        "why": "Signoff table header still describes the superseded clean-room port.",
        "correction": "docs/ps4/release_signoff.md: change header to wave-5 real reverse-engineered PS4 port; keep all 12 rows PENDING unless real console evidence exists.",
    },
    {
        "id": "SIGNOFF-DATED-Q06",
        "doc": "docs/ps4/release_signoff.md",
        "regex": r"Current status \(as of 2026-12-29, task `q06`\)",
        "category": "stale_snapshot",
        "severity": "medium",
        "why": "Status block/change log only reference q06 (2026-12-29); no wave-5 p29/p31/p85 reconciliation yet.",
        "correction": "docs/ps4/release_signoff.md: add wave-5 reconciliation entry (p29/p31/p85) confirming 12/12 still PENDING with no console and stating the exact blocker.",
    },
    {
        "id": "PLAN-P84-ONLY",
        "doc": "docs/ps4/real_port_plan.md",
        "regex": r"Board wave 5 now spans `p01`-`p84`",
        "category": "stale_scope",
        "severity": "medium",
        "why": "board/tasks.json now contains p01-p85 (p85 = final wave-5 release gate); the plan text stops at p84 and lists no p85 row.",
        "correction": "docs/ps4/real_port_plan.md: update scope to p01-p85 and add the p85 final release gate row/stage.",
    },
    {
        "id": "GAPS-CLEANROOM-AUDIT",
        "doc": "docs/RELEASE_GAPS.md",
        "regex": r"final feature-by-feature gap audit of the clean-room PS4 port",
        "category": "stale_wording",
        "severity": "high",
        "why": "The gap register is the q08 clean-room audit at c8edad6; wave 5 supersedes both the port and the required zero-open-items bar (real_port_plan.md section 5).",
        "correction": "docs/RELEASE_GAPS.md: re-audit against wave-5 branches (p32) and state counts per subsystem + hardware-PENDING-only remainder; do not present q08 counts as final wave-5 status.",
    },
    {
        "id": "GAPS-BASE-COMMIT",
        "doc": "docs/RELEASE_GAPS.md",
        "regex": r"Base tree:\*\* `origin/main` @ `c8edad6d8d31fed35eca24fefcb8597af090f761`",
        "category": "stale_snapshot",
        "severity": "high",
        "why": "Register base commit is behind the audited HEAD (see register_consistency.base_commit_distance).",
        "correction": "docs/RELEASE_GAPS.md + analysis/release_gaps.json: rebase snapshot to the final release-gate tree.",
    },
    {
        "id": "PKG-CLEANROOM-PORT",
        "doc": "docs/ps4/packaging.md",
        "regex": r"for our clean-room port",
        "category": "stale_wording",
        "severity": "medium",
        "why": "Packaging doc still frames the pipeline around the clean-room port.",
        "correction": "docs/ps4/packaging.md: describe the wave-5 real runtime ELF + real asset bundle + full-mode fake PKG v2 pipeline (keep historical v1 hashes as history only).",
    },
    {
        "id": "PKG-CLEANROOM-ICON",
        "doc": "docs/ps4/packaging.md",
        "regex": r"clean-room (icon|art|procedural icon)|Final\s+clean-room art is an open supply item|Use `color type 2` / 8-bit RGB for our clean-room icon",
        "category": "wave5_blocker_wording",
        "severity": "medium",
        "why": "Wave-5 definition of done requires real original assets rather than procedural/clean-room art; icon0 is still generated procedurally by scripts/ps4/ci/make_ps4_icon.py unless --icon is supplied (see PKG-05).",
        "correction": "docs/ps4/packaging.md: state whether a real 512x512 RGB icon0 derived from original art is supplied in PKG v2, or record it explicitly as a documented PENDING gap (never claim final branding if procedural).",
    },
    {
        "id": "DEV-CLEANROOM-RUNTIME",
        "doc": "docs/ps4/device_testing.md",
        "regex": r"builds the clean-room runtime with OpenOrbis",
        "category": "stale_wording",
        "severity": "medium",
        "why": "Build description still says clean-room runtime.",
        "correction": "docs/ps4/device_testing.md: update to wave-5 real runtime ELF / GNM build description.",
    },
    {
        "id": "DEV-SKELETON-DRIFT",
        "doc": "docs/ps4/device_testing.md",
        "regex": r"currently runs the runtime skeleton \(`src/main\.cpp`\), not a game boot|`drunken_goddess` emits 3 milestones",
        "category": "known_doc_drift",
        "severity": "high",
        "why": "Matches RELEASE_GAPS TELE-04: the s12 PS4 ELF via src/ps4_app/runtime_facade.cpp emits all six startup milestones and initializes audio/input; device_testing.md still describes the old 3-milestone src/main.cpp skeleton.",
        "correction": "docs/ps4/device_testing.md sections 2.2/2.4/5.1: reconcile with src/ps4_app/runtime_facade.cpp + docs/ps4/runtime_entry.md (and wave-5 runtime_entry_v2.md).",
    },
]


def git(root: Path, *args: str) -> tuple[int, str]:
    try:
        p = subprocess.run(
            ["git", "-c", "core.quotepath=false", *args],
            cwd=str(root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        return p.returncode, (p.stdout or "").strip()
    except OSError as exc:  # pragma: no cover
        return 127, str(exc)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_text(path: Path) -> str:
    return path.read_bytes().decode("utf-8", errors="replace")


def doc_lines(text: str) -> list[str]:
    return text.splitlines()


def find_line(lines: list[str], regex: str) -> list[tuple[int, str]]:
    rx = re.compile(regex, re.IGNORECASE)
    out = []
    for i, line in enumerate(lines, 1):
        if rx.search(line):
            out.append((i, line.strip()))
    return out


def detect_historical_archive(text: str) -> dict:
    """Locate the historical wave-4 q08 appendix in docs/RELEASE_GAPS.md.

    Accepted delimiters (earliest start wins; the archive runs to the matching
    end comment when one follows the start, otherwise to end of file):

      * ``<!-- historical-wave4-q08-audit:start -->`` and
        ``<!-- historical-wave4-q08-audit:end -->`` HTML comment markers;
      * an appendix heading (``# Appendix ...`` or the planned
        ``## Appendix (historical wave-4 q08 audit, superseded)``);
      * the ``> **HISTORICAL WAVE-4 AUDIT ...**`` blockquote marker.

    Line numbers are 1-based and inclusive. ``detected`` is False when the
    document has no archive delimiter (nothing is treated as historical).
    """
    lines = doc_lines(text or "")
    start_comment = None
    end_comment = None
    heading_line = None
    heading_kind = None
    for i, line in enumerate(lines, 1):
        if start_comment is None and ARCHIVE_START_COMMENT.search(line):
            start_comment = i
        if end_comment is None and ARCHIVE_END_COMMENT.search(line):
            end_comment = i
        if heading_line is None:
            if ARCHIVE_HEADING.match(line):
                heading_line = i
                heading_kind = "appendix_heading"
            elif ARCHIVE_HISTORICAL_BLOCKQUOTE.match(line):
                heading_line = i
                heading_kind = "historical_blockquote"
    candidates = [x for x in (start_comment, heading_line) if x is not None]
    methods: list[str] = []
    if start_comment is not None:
        methods.append("html_comment_start")
    if heading_kind is not None:
        methods.append(heading_kind)
    if end_comment is not None:
        methods.append("html_comment_end")
    if not candidates:
        return {
            "detected": False,
            "start_line": None,
            "end_line": None,
            "start_comment_line": None,
            "end_comment_line": None,
            "heading_line": None,
            "heading_kind": None,
            "end": None,
            "methods": methods,
            "total_lines": len(lines),
        }
    start = min(candidates)
    if end_comment is not None and end_comment > start:
        end = end_comment
        end_kind = "html_comment"
        effective_end_comment = end_comment
    else:
        end = len(lines)
        end_kind = "eof"
        effective_end_comment = None
    return {
        "detected": True,
        "start_line": start,
        "end_line": end,
        "start_comment_line": start_comment,
        "end_comment_line": effective_end_comment,
        "heading_line": heading_line,
        "heading_kind": heading_kind,
        "end": end_kind,
        "methods": methods,
        "total_lines": len(lines),
    }


def in_historical_archive(archive: dict, lineno: int) -> bool:
    return bool(
        archive.get("detected")
        and archive.get("start_line") is not None
        and archive.get("end_line") is not None
        and archive["start_line"] <= lineno <= archive["end_line"]
    )


def git_tracked_files(root: Path) -> list[str]:
    rc, out = git(root, "ls-files", "-z")
    if rc != 0:
        return []
    # -z output: paths separated by NUL; .strip() above may remove a trailing NUL
    return [p for p in out.split("\0") if p]


def build_repo_hash_index(root: Path, tracked: list[str], skip_rel: str | None = None) -> tuple[dict[str, list[dict]], int]:
    index: dict[str, list[dict]] = {}
    total = 0
    for rel in tracked:
        if skip_rel and rel == skip_rel:
            continue
        p = root / rel
        if not p.is_file():
            continue
        data = p.read_bytes()
        total += len(data)
        h = sha256_bytes(data)
        index.setdefault(h, []).append({"path": rel, "bytes": len(data)})
    return index, total


def audit_docs(root: Path) -> dict:
    docs = {}
    texts = {}
    for rel in AUDITED_DOCS:
        p = root / rel
        if not p.is_file():
            docs[rel] = {"exists": False}
            continue
        data = p.read_bytes()
        text = data.decode("utf-8", errors="replace")
        texts[rel] = text
        docs[rel] = {
            "exists": True,
            "bytes": len(data),
            "sha256": sha256_bytes(data),
            "lines": len(text.splitlines()),
        }
    return {"files": docs, "texts": texts}


def audit_stale_claims(texts: dict[str, str], head_sha: str, report_count: int,
                       bundle_entries: int | None) -> dict:
    hits = []
    archived_hits = []
    archive = detect_historical_archive(texts.get(HISTORICAL_ARCHIVE_DOC, ""))

    def record_hit(rule: dict, doc: str, lineno: int, excerpt: str) -> None:
        entry = {
            "rule": rule["id"], "doc": doc, "line": lineno,
            "category": rule["category"], "severity": rule["severity"],
            "excerpt": excerpt[:240],
            "why": rule["why"], "correction": rule["correction"],
        }
        if doc == HISTORICAL_ARCHIVE_DOC and in_historical_archive(archive, lineno):
            entry["ignored_reason"] = "inside_historical_wave4_q08_archive_appendix"
            archived_hits.append(entry)
        else:
            hits.append(entry)

    for rule in STALE_RULES:
        doc = rule["doc"]
        text = texts.get(doc)
        if text is None:
            continue
        lines = doc_lines(text)
        if rule["regex"] is None:
            # absence rule (README only; not scoped to the historical archive)
            if rule["id"] == "README-NO-WAVE5-LINK":
                if "real_port_plan" not in text and "wave-5" not in text.lower() and "wave 5" not in text.lower():
                    hits.append({
                        "rule": rule["id"], "doc": doc, "line": 1,
                        "category": rule["category"], "severity": rule["severity"],
                        "excerpt": lines[0].strip() if lines else "",
                        "why": rule["why"], "correction": rule["correction"],
                    })
            continue
        for lineno, excerpt in find_line(lines, rule["regex"]):
            record_hit(rule, doc, lineno, excerpt)
    # dynamic: project_status report count claim
    status = texts.get("docs/project_status.md", "")
    for lineno, excerpt in find_line(doc_lines(status), r"28 task reports are present"):
        hits.append({
            "rule": "STATUS-REPORT-COUNT-DYNAMIC", "doc": "docs/project_status.md",
            "line": lineno, "category": "stale_count", "severity": "high",
            "excerpt": excerpt[:240],
            "why": f"Stated count is 28; live tree has {report_count} reports/tasks/*.md.",
            "correction": "Update docs/project_status.md task report count to the final audited tree.",
        })
    by_severity = {"high": 0, "medium": 0, "low": 0}
    for h in hits:
        by_severity[h["severity"]] = by_severity.get(h["severity"], 0) + 1
    archived_by_severity = {"high": 0, "medium": 0, "low": 0}
    for h in archived_hits:
        archived_by_severity[h["severity"]] = archived_by_severity.get(h["severity"], 0) + 1
    return {
        "total_hits": len(hits),
        "by_severity": by_severity,
        "hits": hits,
        "archived_hits_ignored_total": len(archived_hits),
        "archived_hits_by_severity": archived_by_severity,
        "archived_hits_ignored": archived_hits,
        "historical_archive": archive,
    }


def collect_historical_hash_corpus(root: Path, archive_text: str) -> tuple[dict[str, set[str]], dict]:
    """Collect 64-hex hashes recorded in historical archive and release evidence.

    Sources (all optional, deterministic sorted scan):
      * the historical wave-4 q08 appendix text inside docs/RELEASE_GAPS.md;
      * analysis/release_gaps_wave5.json;
      * analysis/release_gate/final/*.{json,txt,md}.
    """
    archive_hashes = set(HEX64.findall(archive_text or ""))

    wave5_hashes: set[str] = set()
    wave5_path = root / WAVE5_GAPS_JSON
    wave5_present = wave5_path.is_file()
    if wave5_present:
        wave5_hashes = set(HEX64.findall(read_text(wave5_path)))

    final_hashes: set[str] = set()
    final_files: list[str] = []
    final_dir = root / FINAL_EVIDENCE_DIR
    if final_dir.is_dir():
        for p in sorted(final_dir.iterdir(), key=lambda x: x.name):
            if p.is_file() and p.suffix.lower() in FINAL_EVIDENCE_EXTS:
                final_files.append(p.name)
                final_hashes.update(HEX64.findall(read_text(p)))

    combined = archive_hashes | wave5_hashes | final_hashes
    meta = {
        "archive": {"hashes_unique": len(archive_hashes)},
        "wave5_json": {
            "path": WAVE5_GAPS_JSON,
            "present": wave5_present,
            "hashes_unique": len(wave5_hashes),
        },
        "final_evidence": {
            "path": FINAL_EVIDENCE_DIR,
            "extensions": list(FINAL_EVIDENCE_EXTS),
            "files_scanned": len(final_files),
            "files": final_files,
            "hashes_unique": len(final_hashes),
        },
        "combined_unique_hashes": len(combined),
    }
    return {
        "archive": archive_hashes,
        "wave5": wave5_hashes,
        "final": final_hashes,
        "combined": combined,
    }, meta


def audit_hashes(root: Path, texts: dict[str, str], index: dict[str, list[dict]]) -> dict:
    # Hashes documented in packaging.md that are not repo files are external
    # third-party pins (OpenOrbis/GoldHEN/hello_world sample) or historical v1
    # build outputs; collect them first so project_status.md's OpenOrbis pin is
    # classified the same way.
    external_pins: set[str] = set()
    for rel in ("docs/ps4/packaging.md", "docs/project_status.md"):
        text = texts.get(rel)
        if not text:
            continue
        for h in HEX64.findall(text):
            if h not in index:
                external_pins.add(h)

    # Archive-aware historical hash provenance: only the q08 appendix region
    # of docs/RELEASE_GAPS.md counts as historical archive text.
    gaps_text = texts.get(HISTORICAL_ARCHIVE_DOC, "")
    archive = detect_historical_archive(gaps_text)
    gaps_lines = doc_lines(gaps_text)
    if archive["detected"]:
        archive_text = "\n".join(gaps_lines[archive["start_line"] - 1:archive["end_line"]])
    else:
        archive_text = ""
    corpus, corpus_meta = collect_historical_hash_corpus(root, archive_text)
    corpus_meta["archive"].update({
        "detected": archive["detected"],
        "start_line": archive["start_line"],
        "end_line": archive["end_line"],
        "end": archive["end"],
        "methods": archive["methods"],
    })

    occurrences = []
    unresolved = []
    for rel in AUDITED_DOCS:
        text = texts.get(rel)
        if text is None:
            continue
        for lineno, line in enumerate(doc_lines(text), 1):
            for m in HEX64.finditer(line):
                h = m.group(0)
                matches = index.get(h, [])
                line_in_archive = (
                    rel == HISTORICAL_ARCHIVE_DOC and in_historical_archive(archive, lineno)
                )
                sources = []
                if h in corpus["archive"]:
                    sources.append("historical_archive")
                if h in corpus["wave5"]:
                    sources.append(WAVE5_GAPS_JSON)
                if h in corpus["final"]:
                    sources.append(FINAL_EVIDENCE_DIR)
                if matches:
                    status = "matches_repo_file"
                elif h in external_pins:
                    status = "external_toolchain_or_build_pin_not_in_repo"
                elif rel == HISTORICAL_ARCHIVE_DOC and ("drift" in line.lower() or "records" in line.lower()):
                    status = "drift_note_historical_hash_not_in_tree"
                elif line_in_archive:
                    status = "historical_archive_hash"
                elif h in corpus["combined"]:
                    status = "historical_artifact_hash"
                else:
                    status = "unresolved_not_in_tree"
                    unresolved.append({"doc": rel, "line": lineno, "sha256": h,
                                       "excerpt": line.strip()[:200]})
                entry = {
                    "doc": rel, "line": lineno, "sha256": h,
                    "status": status,
                    "matches": [m["path"] for m in matches],
                    "excerpt": line.strip()[:200],
                }
                if status in ("historical_archive_hash", "historical_artifact_hash"):
                    entry["historical_sources"] = sources
                occurrences.append(entry)
    unique = sorted({o["sha256"] for o in occurrences})
    by_status: dict[str, int] = {}
    for o in occurrences:
        by_status[o["status"]] = by_status.get(o["status"], 0) + 1
    # abbreviated 8-hex refs (original game files / drift notes) -> informational
    short_refs = 0
    for rel in AUDITED_DOCS:
        text = texts.get(rel)
        if text:
            short_refs += len(SHORT_HASH.findall(text))
    return {
        "listed_doc_occurrences": len(occurrences),
        "unique_64hex_values": len(unique),
        "by_status": by_status,
        "unresolved_not_in_tree": unresolved,
        "abbreviated_8hex_refs_informational": short_refs,
        "historical_archive": archive,
        "historical_hash_corpus": corpus_meta,
        "occurrences": occurrences,
    }


def audit_artifacts(root: Path) -> dict:
    """Verify docs/RELEASE_GAPS.md section 6.1 + analysis/release_gaps.json artifacts[]."""
    reg_path = root / REGISTER_JSON
    out: dict = {"register_artifacts_checked": 0, "register_artifacts_ok": 0,
                 "mismatches": [], "md_table_rows": 0, "md_table_matches": 0}
    if not reg_path.is_file():
        out["error"] = "analysis/release_gaps.json missing"
        return out
    reg = json.loads(read_text(reg_path))
    for art in reg.get("artifacts", []):
        rel = art.get("path", "")
        p = root / rel
        out["register_artifacts_checked"] += 1
        if not p.is_file():
            out["mismatches"].append({"path": rel, "reason": "missing"})
            continue
        data = p.read_bytes()
        h = sha256_bytes(data)
        ok = (h == art.get("sha256") and len(data) == art.get("bytes"))
        if ok:
            out["register_artifacts_ok"] += 1
        else:
            out["mismatches"].append({
                "path": rel, "expected_sha256": art.get("sha256"), "actual_sha256": h,
                "expected_bytes": art.get("bytes"), "actual_bytes": len(data),
            })
    md = read_text(root / "docs/RELEASE_GAPS.md")
    in_s61 = False
    rx_row = re.compile(r"^\|\s*\[([^\]]+)\]\(([^)]+)\)\s*\|\s*([\d,]+)\s*\|\s*`([0-9a-f]{64})`\s*\|")
    for line in md.splitlines():
        if line.startswith("### 6.1"):
            in_s61 = True
            continue
        if in_s61 and line.startswith("### "):
            break
        if not in_s61:
            continue
        m = rx_row.match(line.strip())
        if not m:
            continue
        out["md_table_rows"] += 1
        link = m.group(2).strip()
        p = (root / "docs" / link).resolve()
        try:
            rel = p.relative_to(root.resolve()).as_posix()
        except ValueError:
            out["mismatches"].append({"path": link, "source": "docs/RELEASE_GAPS.md#6.1", "reason": "outside_repo"})
            continue
        claimed_bytes = int(m.group(3).replace(",", ""))
        claimed_hash = m.group(4)
        if p.is_file():
            data = p.read_bytes()
            if sha256_bytes(data) == claimed_hash and len(data) == claimed_bytes:
                out["md_table_matches"] += 1
            else:
                out["mismatches"].append({
                    "path": rel, "source": "docs/RELEASE_GAPS.md#6.1",
                    "expected_sha256": claimed_hash, "actual_sha256": sha256_bytes(data),
                    "expected_bytes": claimed_bytes, "actual_bytes": len(data),
                })
        else:
            out["mismatches"].append({"path": rel, "source": "docs/RELEASE_GAPS.md#6.1", "reason": "missing"})
    return out


def audit_links(root: Path, texts: dict[str, str]) -> dict:
    checked = 0
    missing = []
    per_doc = {}
    for rel in AUDITED_DOCS:
        text = texts.get(rel)
        if text is None:
            continue
        base = (root / rel).parent
        n = 0
        for lineno, line in enumerate(doc_lines(text), 1):
            for m in MD_LINK.finditer(line):
                target = m.group(1).strip()
                if not target or target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                if target.startswith("<") and target.endswith(">"):
                    continue  # template placeholder
                target = target.split("#", 1)[0]
                if not target or "<" in target or ">" in target:
                    continue
                n += 1
                checked += 1
                candidate = (base / target).resolve()
                try:
                    candidate.relative_to(root.resolve())
                except ValueError:
                    missing.append({"doc": rel, "line": lineno, "target": target, "reason": "outside_repo"})
                    continue
                if not candidate.exists():
                    missing.append({"doc": rel, "line": lineno, "target": target, "reason": "missing"})
        per_doc[rel] = n
    return {"checked": checked, "missing_count": len(missing), "per_doc": per_doc,
            "missing": missing}


def audit_signoff(root: Path, texts: dict[str, str]) -> dict:
    md = texts.get("docs/ps4/release_signoff.md", "")
    rows = []
    rx = re.compile(r"^\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*(PENDING|PASS|FAIL)\s*\|")
    for line in md.splitlines():
        m = rx.match(line.strip())
        if m:
            rows.append({"n": int(m.group(1)), "gate": m.group(2).strip(), "status": m.group(3)})
    statuses = {}
    for r in rows:
        statuses[r["status"]] = statuses.get(r["status"], 0) + 1
    reg_gate_counts = {}
    reg_path = root / REGISTER_JSON
    if reg_path.is_file():
        reg = json.loads(read_text(reg_path))
        c = reg.get("counts", {})
        reg_gate_counts = {
            "total": c.get("hardware_signoff_gates_total"),
            "pass": c.get("hardware_signoff_gates_pass"),
            "pending": c.get("hardware_signoff_gates_pending"),
        }
    parsed_gate_numbers = [r["n"] for r in rows]
    return {
        "table_rows": len(rows),
        "gate_numbers_1_to_12": parsed_gate_numbers == list(range(1, 13)),
        "by_status": statuses,
        "any_pass_without_console_evidence": statuses.get("PASS", 0) > 0,
        "register_counts": reg_gate_counts,
        "consistent_with_register": (
            len(rows) == 12
            and statuses.get("PENDING", 0) == 12
            and reg_gate_counts.get("pending") == 12
            and reg_gate_counts.get("pass") == 0
        ),
        "rows": rows,
    }


def audit_device_testing_table(texts: dict[str, str]) -> dict:
    md = texts.get("docs/ps4/device_testing.md", "")
    lines = doc_lines(md)
    in_table = False
    rows = 0
    non_pending = []
    for i, line in enumerate(lines, 1):
        if line.startswith("| Area | Repo status (offline) | On-console status |"):
            in_table = True
            continue
        if in_table:
            if not line.startswith("|"):
                break
            if set(line.replace("|", "").replace("-", "").strip()) == set():
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) < 3:
                continue
            rows += 1
            if not cells[2].startswith("**PENDING**"):
                non_pending.append({"line": i, "area": cells[0], "on_console": cells[2]})
    return {"section_2_4_rows": rows, "non_pending_on_console_rows": non_pending,
            "all_pending": rows > 0 and not non_pending}


def audit_register(root: Path) -> dict:
    reg_path = root / REGISTER_JSON
    if not reg_path.is_file():
        return {"error": "missing"}
    reg = json.loads(read_text(reg_path))
    counts = reg.get("counts", {})
    subs = reg.get("subsystems", [])
    items_total = sum(len(s.get("placeholders_unknowns", [])) for s in subs)
    kinds: dict[str, int] = {}
    status_counts: dict[str, int] = {}
    for s in subs:
        st = s.get("status")
        status_counts[st] = status_counts.get(st, 0) + 1
        for it in s.get("placeholders_unknowns", []):
            k = it.get("kind")
            kinds[k] = kinds.get(k, 0) + 1
    base = reg.get("snapshot", {}).get("base_commit", "")
    rc, _ = git(root, "cat-file", "-e", f"{base}^{{commit}}") if base else (1, "")
    base_exists = rc == 0
    dist = None
    if base_exists:
        rc2, out2 = git(root, "rev-list", "--count", f"{base}..HEAD")
        if rc2 == 0 and out2.isdigit():
            dist = int(out2)
    expected_by_status = {k: v for k, v in (counts.get("by_status") or {}).items() if v}
    checks = {
        "subsystems_len_eq_counts_total": len(subs) == counts.get("subsystems_total"),
        "subsystems_len_15": len(subs) == 15,
        "by_status_matches": status_counts == expected_by_status,
        "items_total_matches": items_total == counts.get("placeholder_unknowns_total"),
        "by_kind_matches": kinds == counts.get("placeholder_unknowns_by_kind"),
        "gates_12_pending": (
            counts.get("hardware_signoff_gates_total") == 12
            and counts.get("hardware_signoff_gates_pass") == 0
            and counts.get("hardware_signoff_gates_pending") == 12
        ),
        "base_commit_exists_in_repo": base_exists,
    }
    return {
        "schema": reg.get("schema"),
        "task": reg.get("task"),
        "generated_utc": reg.get("generated_utc"),
        "base_commit": base,
        "base_commit_distance_to_head": dist,
        "counts": counts,
        "computed": {"subsystems": len(subs), "placeholders_unknowns": items_total,
                     "by_status": status_counts, "by_kind": kinds},
        "checks": checks,
        "all_checks_pass": all(checks.values()),
    }


def audit_git_refs_and_wave5(root: Path, texts: dict[str, str], tracked: set[str]) -> dict:
    rc, head_sha = git(root, "rev-parse", "HEAD")
    _, head_subj = git(root, "log", "-1", "--format=%s")
    _, head_date = git(root, "log", "-1", "--format=%cI")
    board_path = root / BOARD_JSON
    board_ids = []
    if board_path.is_file():
        b = json.loads(read_text(board_path))
        tasks = b.get("tasks", [])
        board_ids = [str(t.get("id")) for t in tasks]
    p_ids = [i for i in board_ids if re.fullmatch(r"p\d{2}", i or "")]
    rc_d, done_out = git(root, "for-each-ref", "--format=%(refname:short)",
                         "refs/remotes/origin/done")
    done_refs = [ln.strip() for ln in done_out.splitlines() if ln.strip()]
    done_ids = {r.rsplit("done/", 1)[-1] for r in done_refs}
    p_done = sorted(i for i in p_ids if i in done_ids)
    p_not_done = sorted(i for i in p_ids if i not in done_ids)
    task_reports = sorted(p.name for p in (root / "reports/tasks").glob("*.md")) if (root / "reports/tasks").is_dir() else []
    p_reports = [n for n in task_reports if re.fullmatch(r"p\d+\.md", n)]
    tam_ids = [i for i in board_ids if re.fullmatch(r"tam\d+", i or "")]
    tam_not_done = sorted(i for i in tam_ids if i not in done_ids)

    # project_status "Board next work" ids now done on origin
    status_text = texts.get("docs/project_status.md", "")
    stale_open_ids = []
    capture = False
    for line in doc_lines(status_text):
        if line.startswith("### Board next work"):
            capture = True
            continue
        if capture and line.startswith("## "):
            break
        if capture:
            for m in re.finditer(r"\b([a-z]\d{2})\b", line):
                stale_open_ids.append(m.group(1))
    stale_open_ids = sorted(set(stale_open_ids))
    stale_open_now_done = [i for i in stale_open_ids if i in done_ids]

    expected_wave5_paths = [
        "reports/tasks/p28.md", "reports/tasks/p29.md", "reports/tasks/p30.md",
        "reports/tasks/p31.md", "reports/tasks/p32.md", "reports/tasks/p33.md",
        "reports/tasks/p34.md", "reports/tasks/p85.md",
        "docs/ps4/runtime_entry_v2.md", "RELEASE_NOTES.md",
    ]
    return {
        "head": {"sha": head_sha, "subject": head_subj, "date": head_date},
        "board": {
            "tasks_total": len(board_ids),
            "p_tasks_total": len(p_ids),
            "p_range": [p_ids[0], p_ids[-1]] if p_ids else [],
            "p85_present": "p85" in p_ids,
            "tam_tasks_total": len(tam_ids),
        },
        "origin_done_refs_total": len(done_refs),
        "origin_done_p_tasks": len(p_done),
        "origin_done_p_missing": p_not_done,
        "origin_done_tam_missing": tam_not_done,
        "task_reports_md_on_tree": len(task_reports),
        "p_task_reports_on_tree": p_reports,
        "project_status_board_next_ids": stale_open_ids,
        "project_status_board_next_ids_now_done": {
            "count": len(stale_open_now_done),
            "ids": stale_open_now_done,
        },
        "wave5_expected_paths_tracked_on_tree": {p: (p in tracked) for p in expected_wave5_paths},
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo-root", default=None, help="repository root (default: script's repo)")
    ap.add_argument("--out", default=None, help="JSON output path (default: <root>/analysis/release_gate/doc_audit_agent8.json)")
    ap.add_argument("--strict", action="store_true", help="exit 2 if not release-ready or any hard check fails")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    default_root = Path(__file__).resolve().parents[3]
    root = Path(args.repo_root).resolve() if args.repo_root else default_root
    if not (root / "docs").is_dir():
        print(f"error: {root} does not look like the repository root", file=sys.stderr)
        return 1
    out_path = Path(args.out).resolve() if args.out else (root / "analysis/release_gate/doc_audit_agent8.json")

    docs = audit_docs(root)
    texts = docs["texts"]
    reg = audit_register(root)
    # The audit's own outputs (JSON evidence + this helper's report) are excluded
    # from the indexed corpus so the JSON output is byte-identical across reruns
    # regardless of --out path and does not depend on the report text.
    self_outputs = {
        "analysis/release_gate/doc_audit_agent8.json",
        "reports/helpers/p85-agent-8.md",
        "reports/helpers/p94-agent-8.md",
    }
    tracked_all = git_tracked_files(root)
    tracked = [t for t in tracked_all if t not in self_outputs]
    index, indexed_bytes = build_repo_hash_index(root, tracked)

    report_count = len(list((root / "reports/tasks").glob("*.md"))) if (root / "reports/tasks").is_dir() else 0
    bundle_entries = None
    bm = root / "analysis/bundle/manifest.json"
    if bm.is_file():
        try:
            bundle_entries = len(json.loads(read_text(bm)).get("entries", []))
        except Exception:
            bundle_entries = None

    refs = audit_git_refs_and_wave5(root, texts, set(tracked))
    head_sha = refs["head"]["sha"]

    stale = audit_stale_claims(texts, head_sha, report_count, bundle_entries)
    hashes = audit_hashes(root, texts, index)
    artifacts = audit_artifacts(root)
    links = audit_links(root, texts)
    signoff = audit_signoff(root, texts)
    dev_table = audit_device_testing_table(texts)

    # severity roll-up
    stale_high = stale["by_severity"].get("high", 0)
    checks = {
        "all_audited_docs_present": all(v.get("exists") for v in docs["files"].values()),
        "no_unresolved_64hex_hashes": len(hashes["unresolved_not_in_tree"]) == 0,
        "register_artifacts_all_match": (
            artifacts["register_artifacts_checked"] > 0
            and artifacts["register_artifacts_ok"] == artifacts["register_artifacts_checked"]
            and artifacts["md_table_rows"] == artifacts["md_table_matches"]
        ),
        "all_markdown_links_resolve": links["missing_count"] == 0,
        "signoff_12_gates_all_pending_consistent": signoff["consistent_with_register"]
        and not signoff["any_pass_without_console_evidence"],
        "device_testing_on_console_all_pending": dev_table["all_pending"],
        "gap_register_internally_consistent": bool(reg.get("all_checks_pass")),
        "wave5_deliverables_merged_on_tree": len(refs["p_task_reports_on_tree"]) > 0
        and refs["wave5_expected_paths_tracked_on_tree"].get("RELEASE_NOTES.md", False),
    }

    # Truthful release verdict on the audited tree.
    blockers = []
    if not checks["wave5_deliverables_merged_on_tree"]:
        blockers.append(
            "WAVE5_NOT_ON_TREE: no p*.md wave-5 reports, docs/ps4/runtime_entry_v2.md, "
            "RELEASE_NOTES.md or wave-5 release-gate evidence are present on the audited tree "
            f"({head_sha[:7]}); wave-5 work lives on unmerged task branches. Final release signoff "
            "cannot be substantiated from main until the wave-5 integration merge lands."
        )
    if stale_high:
        blockers.append(f"STALE_HIGH_DOC_CLAIMS: {stale_high} high-severity stale/contradicted doc claims remain (see stale_claims.hits).")
    if reg.get("counts", {}).get("placeholder_unknowns_total", 0) > 0:
        blockers.append(
            "OPEN_GAPS_ON_MAIN: analysis/release_gaps.json registers "
            f"{reg.get('counts', {}).get('placeholder_unknowns_total')} placeholder/unknown items and "
            f"{reg.get('counts', {}).get('by_status', {}).get('partial', 0)} partial subsystems on the audited tree; "
            "wave-5 requires 0 open placeholders for ported paths or hardware-PENDING-only remainder."
        )
    blockers.append(
        "HARDWARE_PENDING: all 12 release_signoff.md gates are PENDING; no console evidence exists "
        "(expected: never PASS without real on-device evidence)."
    )
    if not checks["register_artifacts_all_match"]:
        blockers.append("ARTIFACT_HASH_MISMATCH: release_gaps artifact fingerprints do not match tree.")
    if not checks["no_unresolved_64hex_hashes"]:
        blockers.append(
            "UNRESOLVED_DOC_HASHES: documented 64-hex hashes not found in tree and not "
            "classified as external, historical archive, or release-evidence artifact hashes."
        )
    if not checks["all_markdown_links_resolve"]:
        blockers.append(f"BROKEN_DOC_LINKS: {links['missing_count']} links do not resolve.")

    release_ready = all(checks.values()) and not stale_high and reg.get("counts", {}).get("placeholder_unknowns_total", 1) == 0
    verdict = "RELEASE_READY_DOCS_CONSISTENT" if release_ready else "BLOCKED_NOT_RELEASE_READY"

    result = {
        "schema": "dgps4.p85.doc-audit.agent8/1",
        "task": "p85",
        "helper": "agent-8",
        "slice": "S5b docs/claims audit",
        "audited_tree": refs["head"],
        "audited_docs": docs["files"],
        "repo_index": {"tracked_files": len(tracked), "indexed_files": sum(len(v) for v in index.values()),
                       "total_bytes": indexed_bytes},
        "summary": {
            "verdict": verdict,
            "release_ready": release_ready,
            "stale_claim_hits": stale["total_hits"],
            "stale_claim_hits_by_severity": stale["by_severity"],
            "stale_claim_archived_hits_ignored": stale["archived_hits_ignored_total"],
            "release_gaps_historical_archive_detected": stale["historical_archive"]["detected"],
            "release_gaps_historical_archive_range": (
                [stale["historical_archive"]["start_line"], stale["historical_archive"]["end_line"]]
                if stale["historical_archive"]["detected"] else []
            ),
            "doc_64hex_occurrences": hashes["listed_doc_occurrences"],
            "doc_64hex_matched_repo": hashes["by_status"].get("matches_repo_file", 0),
            "doc_64hex_historical_archive": hashes["by_status"].get("historical_archive_hash", 0),
            "doc_64hex_historical_artifact": hashes["by_status"].get("historical_artifact_hash", 0),
            "doc_64hex_external_or_drift_note": (
                hashes["by_status"].get("external_toolchain_or_build_pin_not_in_repo", 0)
                + hashes["by_status"].get("drift_note_historical_hash_not_in_tree", 0)
            ),
            "doc_64hex_unresolved": len(hashes["unresolved_not_in_tree"]),
            "register_artifacts_ok": f"{artifacts['register_artifacts_ok']}/{artifacts['register_artifacts_checked']}",
            "release_gaps_md_table_matches": f"{artifacts['md_table_matches']}/{artifacts['md_table_rows']}",
            "markdown_links_checked": links["checked"],
            "markdown_links_missing": links["missing_count"],
            "signoff_table_rows": signoff["table_rows"],
            "signoff_by_status": signoff["by_status"],
            "device_testing_rows": dev_table["section_2_4_rows"],
            "device_testing_non_pending_rows": len(dev_table["non_pending_on_console_rows"]),
            "gap_register_all_checks_pass": bool(reg.get("all_checks_pass")),
            "gap_register_base_commit_distance": reg.get("base_commit_distance_to_head"),
            "p_task_reports_on_tree": len(refs["p_task_reports_on_tree"]),
            "checks": checks,
            "blockers": blockers,
        },
        "stale_claims": stale,
        "hash_audit": {k: v for k, v in hashes.items() if k != "occurrences"},
        "hash_occurrences": hashes["occurrences"],
        "artifact_hash_verification": artifacts,
        "link_audit": links,
        "signoff_table": signoff,
        "device_testing_table": dev_table,
        "register_consistency": reg,
        "tree_and_board_snapshot": refs,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_text = json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    out_path.write_text(out_text, encoding="utf-8", newline="\n")

    if not args.quiet:
        s = result["summary"]
        print(f"DOC CLAIM AUDIT (agent-8, p85 S5b) tree={head_sha[:7]} docs={len(AUDITED_DOCS)}")
        print(f"verdict={verdict} release_ready={release_ready}")
        print(f"stale_claims={s['stale_claim_hits']} by_severity={s['stale_claim_hits_by_severity']} archived_ignored={s['stale_claim_archived_hits_ignored']}")
        print(f"release_gaps_archive detected={s['release_gaps_historical_archive_detected']} range={s['release_gaps_historical_archive_range']}")
        print(
            f"doc_64hex occ={s['doc_64hex_occurrences']} matched_repo={s['doc_64hex_matched_repo']} "
            f"historical_archive={s['doc_64hex_historical_archive']} "
            f"historical_artifact={s['doc_64hex_historical_artifact']} "
            f"external_or_drift={s['doc_64hex_external_or_drift_note']} "
            f"unresolved={s['doc_64hex_unresolved']}"
        )
        print(f"register_artifacts_match={s['register_artifacts_ok']} release_gaps_md_table_match={s['release_gaps_md_table_matches']}")
        print(f"links checked={s['markdown_links_checked']} missing={s['markdown_links_missing']}")
        print(f"signoff rows={s['signoff_table_rows']} statuses={s['signoff_by_status']} device_testing_rows={s['device_testing_rows']} non_pending={s['device_testing_non_pending_rows']}")
        print(f"gap_register_checks={s['gap_register_all_checks_pass']} base_commit_distance={s['gap_register_base_commit_distance']}")
        print(f"p_task_reports_on_tree={s['p_task_reports_on_tree']} p_done_refs={refs['origin_done_p_tasks']}/{refs['board']['p_tasks_total']} missing={refs['origin_done_p_missing']}")
        print("checks: " + " ".join(f"{k}={'PASS' if v else 'FAIL'}" for k, v in s["checks"].items()))
        print("blockers:")
        for b in blockers:
            print(f"  - {b}")
        print(f"wrote {out_path} ({len(out_text.encode('utf-8'))} bytes sha256={sha256_bytes(out_text.encode('utf-8'))})")

    if args.strict:
        if not release_ready or not all(checks.values()):
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
