#!/usr/bin/env python3
"""p33 truthful docs / release-notes / signoff reconciliation checker.

Deterministic, offline, standard-library only. It audits the final wave-5
documentation set for contradictions against the release evidence contract:

  * README.md, docs/project_status.md, docs/ps4/real_port_plan.md,
    docs/ps4/release_signoff.md, docs/RELEASE_GAPS.md and the release notes
    (RELEASE_NOTES.md, docs/RELEASE_NOTES.md or docs/ps4/RELEASE_NOTES.md);
  * the 12-gate signoff table (rows 1-12, all PENDING while no real console
    run exists; PASS rows require an actual console evidence run directory);
  * the hardware sign-off record (no fabricated run id, console, artifact or
    manifest SHA-256 while every gate is PENDING);
  * stale pre-wave-5 statements (clean-room definition, old snapshot commit,
    "28 task reports", "assets not built", stale board snapshot, p84-only
    plan scope, q08-only change log);
  * release notes: required sections, artifact paths/hashes or an explicit
    NOT PUBLISHED statement with the exact blocker, and reproduction commands;
  * every 64-hex SHA-256 in the release notes is the hash of a repo file, a
    hash recorded in committed machine-readable release evidence
    (analysis/release/*.json with schema + generated_utc), or is context-labelled
    as an external/branch/historical pin; unlabelled hashes fail;
  * relative Markdown links in the audited docs resolve inside the tree;
  * no document claims 12/12 gates or 10/10 subsystems PASS (unless a real
    console evidence run directory is supplied).

Truth rule: offline tests, emulator/fpPS4 output and synthetic fixtures are
NEVER console evidence. Without --console-run-dir pointing at a real run with
logs + captures + a verified evidence manifest, every hardware gate must stay
PENDING and the sign-off record must stay unfilled.

Exit codes: 0 = PASS, 1 = FAIL (violations), 2 = usage / IO error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "dgps4.p33.doc_truth.v1"
TASK = "p33"

RELEASE_NOTES_CANDIDATES = (
    "RELEASE_NOTES.md",
    "docs/RELEASE_NOTES.md",
    "docs/ps4/RELEASE_NOTES.md",
)

EXPECTED_GATES: List[Tuple[int, str, Tuple[str, ...]]] = [
    (1, "boot", ("boot",)),
    (2, "gnm_firstlight", ("gnm_firstlight", "gnm first-light", "first-light", "gnm")),
    (3, "ui_2d", ("ui_2d", "2d ui", "ui 2d")),
    (4, "audio", ("audio",)),
    (5, "video", ("video",)),
    (6, "pad", ("pad", "dualshock", "ds4")),
    (7, "saves", ("save",)),
    (8, "telemetry_fatal", ("telemetry_fatal", "telemetry", "fatal")),
    (9, "console_commands", ("console_commands", "console cli", "cli")),
    (10, "cleanup", ("cleanup",)),
    (11, "evidence_manifest", ("manifest",)),
    (12, "workflow_evaluation", ("evaluation", "workflow")),
]

SIGNOFF_ROW_RE = re.compile(
    r"^\|\s*(\d+)\s*\|\s*(.*?)\s*\|\s*\**\s*(PENDING|PASS|FAIL)\s*\**\s*\|",
    re.IGNORECASE,
)
HEX64_RE = re.compile(r"\b[0-9a-fA-F]{64}\b")
PLACEHOLDER_VALUE_RE = re.compile(r"<[^>]+>")
MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")

CLEANROOM_PORT_RE = re.compile(r"\bclean[- ]room\s+PS4\s+port\b", re.IGNORECASE)
ALLOW_CONTEXT = (
    "superseded",
    "historical",
    "history",
    "wave 1",
    "wave-1",
    "wave 4",
    "wave-4",
    "wave1",
    "wave4",
    "earlier",
    "no longer",
    "replaced",
    "rather than",
    "instead of",
    "not the",
    "former",
    "previous",
    "pre-wave5",
    "pre-wave-5",
    "baseline",
)

FALSE_PASS_PATTERNS = (
    re.compile(r"\b12\s*/\s*12\s+(?:hardware\s+)?(?:sign-?off\s+)?gates?\s*(?:PASS|passed)\b", re.IGNORECASE),
    re.compile(r"\b10\s*/\s*10\s+(?:device\s+)?subsystems?\s*(?:PASS|passed)\b", re.IGNORECASE),
    re.compile(r"\ball\s+12\s+(?:release\s+)?(?:sign-?off\s+)?gates?\s+(?:PASS|passed)\b", re.IGNORECASE),
)
PASS_NEGATIONS = (
    "not ",
    "never",
    "no ",
    "cannot",
    "can't",
    "without",
    "until",
    "unless",
    "would",
    "must not",
    "may not",
    "do not",
    "pending",
    "unproven",
    "claim",
    "fake",
    "1/12",
    "must exit",
    "must pass",
    "requires",
    "require",
    "expected",
    "criteria",
    "criterion",
    "acceptance",
    "target",
    "needs to",
    "should",
)

BOARD_DONE_CAVEATS = (
    "not playable",
    "did not",
    "does not",
    "non-playable",
    "not deliver",
    "not** deliver",
    "**not**",
    "not imply",
    "tasks",
    "implied",
    "claim",
    "≠",
    "!=",
    "historical",
    "superseded",
    "not the final",
)

STALE_PROJECT_STATUS = (
    "28 task reports are present",
    "based on `origin/main` at commit `5409753`",
    "No full converted game-asset `.dgpack` bundle exists yet",
    "Actual converted assets are not yet built",
    "Board next work (snapshot `2026-12-29T10:48Z`)",
)

RELEASE_NOTES_REQUIRED_STATUS_WORDS = (
    "not released",
    "not yet released",
    "unreleased",
    "in progress",
    "in-progress",
    "blocked",
    "pending",
    "not release-ready",
    "not publish",
    "not yet publish",
)

HISTORICAL_LABEL_TOKENS = (
    "historical",
    "history",
    "wave 1",
    "wave-1",
    "wave 4",
    "wave-4",
    "wave1",
    "wave4",
    "pre-wave5",
    "pre-wave-5",
    "superseded",
    "not the final",
    "not a wave-5",
    "not the wave-5",
    "predates",
    "previous",
    "prior",
    "old ",
    "retained for",
    "provenance",
    "published game artifacts are historical",
)

HISTORICAL_FRAMING_RE = re.compile(
    r"historical wave-4 artifacts|historical wave-4|historical pre-wave|"
    r"published game artifacts are.{0,8}historical|historical artifacts",
    re.IGNORECASE,
)

V1_DELIVERABLE_CLAIM_RE = re.compile(
    r"\b(?:is|are|as)\s+(?:our|the)\s+(?:(?:final|current|latest|main|wave[- ]?5)\s+)?"
    r"(?:deliverable|release|artifact|build|port)\b"
    r"|\b(?:final|current|latest)\s+(?:wave[- ]?5\s+)?(?:deliverable|release)\b",
    re.IGNORECASE,
)

HASH_CONTEXT_LABELS = (
    "external",
    "toolchain",
    "pin",
    "branch",
    "branch-only",
    "not merged",
    "verified on branch",
    "historical",
    "history",
    "pre-wave5",
    "pre-wave-5",
    "superseded",
    "outside git",
    "run dir",
    "ci run",
    "openorbis",
    "goldhen",
    "not in repo",
    "not committed",
    "attempt",
    "manifest sha-256",
    "evidence manifest",
    "projection",
    "fixture",
    "tooling validation",
    "explicitly not",
    "release asset",
    "github releases",
    "published release",
    "published game artifacts",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_text(path: Path) -> Optional[str]:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def excerpt(text: str, line_no: int, limit: int = 160) -> str:
    lines = text.splitlines()
    if 1 <= line_no <= len(lines):
        value = lines[line_no - 1].strip()
        return value if len(value) <= limit else value[: limit - 1] + "…"
    return ""


def has_allow_context(line: str) -> bool:
    low = line.lower()
    return any(token in low for token in ALLOW_CONTEXT)


def is_negated(line: str) -> bool:
    low = line.lower()
    return any(token in low for token in PASS_NEGATIONS)


def has_caveat_near(text: str, line_no: int, keywords: Tuple[str, ...], before: int = 1, after: int = 8) -> bool:
    lines = text.splitlines()
    start = max(0, line_no - 1 - before)
    end = min(len(lines), line_no + after)
    window = "\n".join(lines[start:end]).lower()
    return any(token in window for token in keywords)


def block_context(text: str, line_no: int) -> str:
    """Lowercased contiguous paragraph/list block containing line_no.

    Blank lines and Markdown headings end a block, so a label from an unrelated
    earlier paragraph cannot whitewash a hash further down the document.
    """
    lines = text.splitlines()
    idx = line_no - 1
    if idx < 0 or idx >= len(lines):
        return ""
    start = idx
    while start > 0 and lines[start - 1].strip() and not lines[start - 1].lstrip().startswith("#"):
        start -= 1
    end = idx
    while end + 1 < len(lines) and lines[end + 1].strip() and not lines[end + 1].lstrip().startswith("#"):
        end += 1
    return "\n".join(lines[start : end + 1]).lower()


def strip_code_fences(text: str) -> str:
    """Replace fenced code block lines with blank lines (keeps line numbers)."""
    out: List[str] = []
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            out.append("")
            continue
        out.append("" if in_fence else line)
    return "\n".join(out)


class Auditor:
    def __init__(self, root: Path, console_run_dir: Optional[Path] = None) -> None:
        self.root = root.resolve()
        self.console_run_dir = console_run_dir.resolve() if console_run_dir else None
        self.violations: List[Dict[str, Any]] = []
        self.warnings: List[Dict[str, Any]] = []
        self.checks: List[Dict[str, Any]] = []
        self.docs: Dict[str, Dict[str, Any]] = {}
        self.texts: Dict[str, str] = {}

    # -- recording -----------------------------------------------------
    def check(self, check_id: str, ok: bool, detail: str) -> bool:
        self.checks.append({"id": check_id, "ok": bool(ok), "detail": detail})
        return bool(ok)

    def violation(
        self,
        code: str,
        file: str,
        message: str,
        required_fix: str,
        line: Optional[int] = None,
        exc: str = "",
        severity: str = "high",
    ) -> None:
        entry = {
            "code": code,
            "severity": severity,
            "file": file,
            "line": line,
            "excerpt": exc,
            "message": message,
            "required_fix": required_fix,
        }
        if severity == "low":
            self.warnings.append(entry)
        else:
            self.violations.append(entry)

    def load_doc(self, rel: str) -> Optional[str]:
        path = self.root / rel
        text = read_text(path)
        info: Dict[str, Any] = {"exists": text is not None}
        if text is not None:
            info.update(
                {
                    "bytes": len(text.encode("utf-8")),
                    "lines": len(text.splitlines()),
                    "sha256": sha256_file(path),
                }
            )
            self.texts[rel] = text
        self.docs[rel] = info
        return text

    # -- console evidence ----------------------------------------------
    def console_evidence_status(self) -> Dict[str, Any]:
        """A console run dir counts only with manifest + logs + captures."""
        info: Dict[str, Any] = {
            "provided": self.console_run_dir is not None,
            "path": str(self.console_run_dir) if self.console_run_dir else None,
            "valid_console_evidence": False,
            "reasons": [],
        }
        if self.console_run_dir is None:
            info["reasons"].append("no --console-run-dir supplied")
            return info
        run = self.console_run_dir
        if not run.is_dir():
            info["reasons"].append("run dir does not exist")
            return info
        manifest = run / "evidence_manifest.json"
        if not manifest.is_file():
            info["reasons"].append("missing evidence_manifest.json")
        else:
            try:
                payload = json.loads(manifest.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                info["reasons"].append(f"evidence_manifest.json unreadable: {exc}")
                payload = None
            if isinstance(payload, dict):
                files = payload.get("files")
                if not isinstance(files, list) or not files:
                    info["reasons"].append("manifest has no files")
                else:
                    info["manifest_file_count"] = len(files)
                    info["manifest_sha256"] = sha256_file(manifest)
        logs = run / "logs"
        logs_ok = False
        if logs.is_dir():
            for name in ("telemetry.log", "klog.log", "klog.txt"):
                if (logs / name).is_file() and (logs / name).stat().st_size > 0:
                    logs_ok = True
            if not logs_ok:
                info["reasons"].append("logs/ has no non-empty telemetry.log or klog")
        else:
            info["reasons"].append("missing logs/")
        caps = run / "captures"
        caps_ok = False
        if caps.is_dir():
            for ext in ("png", "jpg", "jpeg"):
                if list(caps.glob(f"ui_2d.{ext}")) and list(caps.glob(f"gnm_firstlight.{ext}")):
                    caps_ok = True
            if not caps_ok:
                info["reasons"].append("captures/ lacks ui_2d.* and gnm_firstlight.*")
        else:
            info["reasons"].append("missing captures/")
        info["valid_console_evidence"] = not info["reasons"]
        return info

    # -- signoff -------------------------------------------------------
    def audit_signoff(self, console_valid: bool) -> Dict[str, Any]:
        rel = "docs/ps4/release_signoff.md"
        text = self.load_doc(rel)
        result: Dict[str, Any] = {"exists": text is not None, "rows": [], "counts": {}}
        if text is None:
            self.check("signoff_present", False, f"{rel} missing")
            self.violation(
                "missing_signoff_doc",
                rel,
                "release sign-off table is missing",
                "Restore docs/ps4/release_signoff.md with the 12-gate table.",
            )
            return result

        rows: Dict[int, Dict[str, Any]] = {}
        for idx, line in enumerate(text.splitlines(), start=1):
            m = SIGNOFF_ROW_RE.match(line)
            if not m:
                continue
            number = int(m.group(1))
            status = m.group(3).upper()
            if 1 <= number <= 12 and number not in rows:
                rows[number] = {"number": number, "gate": m.group(2).strip(), "status": status, "line": idx}

        missing = [n for n in range(1, 13) if n not in rows]
        extra = sorted(n for n in rows if not 1 <= n <= 12)
        self.check("signoff_12_rows", not missing and not extra,
                   f"rows={len(rows)} missing={missing} extra={extra}")
        if missing:
            self.violation(
                "signoff_missing_rows",
                rel,
                f"12-gate table is missing rows {missing}",
                "Restore one row per gate 1-12 matching the device_run.py contract.",
            )
        counts: Dict[str, int] = {"PENDING": 0, "PASS": 0, "FAIL": 0}
        for number in range(1, 13):
            row = rows.get(number)
            if row is None:
                continue
            counts[row["status"]] = counts.get(row["status"], 0) + 1
            token_set = EXPECTED_GATES[number - 1][2]
            gate_low = row["gate"].lower()
            if not any(tok in gate_low for tok in token_set):
                self.violation(
                    "signoff_gate_label_order",
                    rel,
                    f"row {number} label {row['gate']!r} does not match expected gate {EXPECTED_GATES[number - 1][1]}",
                    "Keep gate rows in the canonical device_run.py order: boot, gnm_firstlight, ui_2d, audio, video, pad, saves, telemetry_fatal, console_commands, cleanup, manifest, evaluation.",
                    line=row["line"],
                    exc=excerpt(text, row["line"]),
                    severity="medium",
                )
            if row["status"] == "PASS" and not console_valid:
                self.violation(
                    "false_pass_without_console_evidence",
                    rel,
                    f"gate {number} ({row['gate']}) is PASS without a real console evidence run directory",
                    "Set the row back to PENDING or supply --console-run-dir with logs/, captures/ and evidence_manifest.json from a real PS4 run.",
                    line=row["line"],
                    exc=excerpt(text, row["line"]),
                )
            if row["status"] == "FAIL":
                self.violation(
                    "signoff_gate_fail_unresolved",
                    rel,
                    f"gate {number} ({row['gate']}) is FAIL; a final release signoff cannot ship with FAIL gates",
                    "Fix the failing gate and record verified evidence, then rerun the evaluator.",
                    line=row["line"],
                    exc=excerpt(text, row["line"]),
                )
        result["rows"] = [rows[n] for n in sorted(rows)]
        result["counts"] = counts
        all_pending = len(rows) == 12 and counts.get("PENDING", 0) == 12 and counts.get("PASS", 0) == 0
        self.check("signoff_all_pending_without_console", all_pending or console_valid,
                   f"counts={counts} console_evidence={console_valid}")
        if not console_valid and not all_pending:
            self.violation(
                "signoff_not_truthfully_pending",
                rel,
                f"signoff counts are {counts} but no verified console evidence run exists",
                "All 12 gates must read PENDING until a real PS4 run with logs, captures and a verified evidence manifest exists.",
            )
        result["all_pending"] = all_pending

        # Hardware record: no fabricated values while all gates are PENDING.
        record: Dict[str, str] = {}
        in_record = False
        record_lines: Dict[str, int] = {}
        for idx, line in enumerate(text.splitlines(), start=1):
            low = line.lower()
            if "hardware release sign-off record" in low:
                in_record = True
                continue
            if in_record:
                if low.startswith("## "):
                    break
                m = re.match(r"^\|\s*(.+?)\s*\|\s*(.*?)\s*\|\s*$", line)
                if not m:
                    continue
                field = m.group(1).strip()
                value = m.group(2).strip()
                if field.lower() in ("field", "---") or set(field) <= {"-", ":", " "}:
                    continue
                record[field] = value
                record_lines[field] = idx
        result["record_fields"] = len(record)
        bad_fields: List[Dict[str, Any]] = []
        if not record:
            self.violation(
                "signoff_record_missing",
                rel,
                "hardware release sign-off record table is missing",
                "Keep the Hardware release sign-off record table with placeholder values until a console run is verified.",
                severity="medium",
            )
        elif not console_valid:
            for field, value in record.items():
                if HEX64_RE.search(value):
                    bad_fields.append({"field": field, "reason": "64-hex SHA-256 present while gates are PENDING"})
                    continue
                allowed_profile = "skeleton" in value.lower() and "full-startup" in value.lower()
                if allowed_profile:
                    continue
                if not PLACEHOLDER_VALUE_RE.search(value):
                    bad_fields.append({"field": field, "reason": "non-placeholder value while gates are PENDING"})
        self.check("signoff_record_placeholders_only", not bad_fields,
                   f"fields={len(record)} fabricated={len(bad_fields)}")
        for bad in bad_fields:
            self.violation(
                "signoff_record_fabricated_value",
                rel,
                f"record field {bad['field']!r}: {bad['reason']}",
                "Revert the field to a <placeholder>; a signed-off record is only valid with a verified console run.",
                line=record_lines.get(bad["field"]),
                exc=excerpt(text, record_lines.get(bad["field"], 1)),
            )
        result["fabricated_record_fields"] = bad_fields

        # Change log must mention the wave-5 reconciliation.
        change_log = ""
        if "## Change log" in text:
            change_log = text.split("## Change log", 1)[1]
        wave5_changelog = bool(re.search(r"wave[\s-]?5|p29|p31|p33|p85", change_log, re.IGNORECASE))
        self.check("signoff_wave5_changelog", wave5_changelog,
                   "change log mentions wave-5/p31/p33/p85" if wave5_changelog else "change log is pre-wave-5 only")
        if not wave5_changelog:
            self.violation(
                "signoff_missing_wave5_changelog",
                rel,
                "sign-off change log only records the q06 baseline and no wave-5 reconciliation entry",
                "Add a change-log row dated 2026-12-30 stating wave-5 p29/p31/p33/p85 reconciliation, 0 PASS / 12 PENDING and the p31 blocked-attempt manifest hash.",
                severity="medium",
            )

        # Clean-room current wording.
        for idx, line in enumerate(text.splitlines(), start=1):
            if CLEANROOM_PORT_RE.search(line) and not has_allow_context(line):
                self.violation(
                    "cleanroom_current_wording",
                    rel,
                    "sign-off doc still describes the target as a clean-room PS4 port",
                    "Describe the wave-5 reverse-engineered PS4 port (clean-room is superseded historical context only).",
                    line=idx,
                    exc=excerpt(text, idx),
                    severity="medium",
                )
        for pat in FALSE_PASS_PATTERNS:
            for m in pat.finditer(text):
                ln = line_of(text, m.start())
                line = text.splitlines()[ln - 1]
                if not is_negated(line):
                    self.violation(
                        "false_pass_claim",
                        rel,
                        f"text claims a console pass without console evidence: {m.group(0)!r}",
                        "State 0 PASS / 12 PENDING unless a real console evidence run exists.",
                        line=ln,
                        exc=excerpt(text, ln),
                    )
        return result

    # -- generic doc checks --------------------------------------------
    def audit_links(self, rel: str) -> int:
        text = self.texts.get(rel)
        if text is None:
            return 0
        cleaned = strip_code_fences(text)
        checked = 0
        base = (self.root / rel).parent
        for idx, line in enumerate(cleaned.splitlines(), start=1):
            for m in MD_LINK_RE.finditer(line):
                target = m.group(1).strip()
                if not target or target.startswith(("#", "http://", "https://", "mailto:", "ftp:")):
                    continue
                if any(ch in target for ch in ("<", ">", "*", "{", "}", "|")):
                    continue
                target = target.split("#", 1)[0].split("?", 1)[0].strip()
                if not target:
                    continue
                checked += 1
                path = (base / target).resolve() if not target.startswith("/") else (self.root / target.lstrip("/")).resolve()
                try:
                    path.relative_to(self.root)
                except ValueError:
                    self.violation(
                        "markdown_link_outside_repo",
                        rel,
                        f"relative link escapes the repository: {target}",
                        "Use a repository-relative link.",
                        line=idx,
                        exc=excerpt(cleaned, idx),
                        severity="medium",
                    )
                    continue
                if not path.exists():
                    self.violation(
                        "markdown_link_missing",
                        rel,
                        f"relative link target does not exist: {target}",
                        "Fix the link or restore the referenced file.",
                        line=idx,
                        exc=excerpt(cleaned, idx),
                        severity="medium",
                    )
        return checked

    def audit_readme(self) -> Dict[str, Any]:
        rel = "README.md"
        text = self.load_doc(rel)
        info: Dict[str, Any] = {"exists": text is not None}
        if text is None:
            self.check("readme_present", False, "README.md missing")
            self.violation("missing_readme", rel, "README.md is missing", "Restore README.md.")
            return info

        has_plan_link = "real_port_plan.md" in text
        has_wave5 = bool(re.search(r"wave[\s-]?5", text, re.IGNORECASE))
        has_truth_status = bool(
            re.search(
                r"in progress|in-progress|not release-ready|not yet|pending|blocked|unreleased|work in progress|status",
                text,
                re.IGNORECASE,
            )
        )
        has_status_link = "project_status.md" in text
        has_release_link = ("RELEASE_NOTES" in text) or ("release_signoff.md" in text)
        self.check("readme_wave5_definition", has_wave5 and has_plan_link,
                   f"wave5={has_wave5} plan_link={has_plan_link}")
        if not has_wave5:
            self.violation(
                "readme_no_wave5",
                rel,
                "README does not identify the wave-5 reverse-engineered real port",
                "State that wave 5 supersedes the clean-room prototype and link docs/ps4/real_port_plan.md.",
            )
        if not has_plan_link:
            self.violation(
                "readme_no_plan_link",
                rel,
                "README does not link docs/ps4/real_port_plan.md",
                "Add the wave-5 plan link near the top.",
                severity="medium",
            )
        if not has_truth_status:
            self.violation(
                "readme_no_truthful_status",
                rel,
                "README has no truthful status statement (in progress / not release-ready / PENDING / blocked)",
                "State the actual status: wave 5 in progress, hardware gates PENDING, v2 release not published.",
                severity="medium",
            )
        if not has_status_link:
            self.violation(
                "readme_no_status_link",
                rel,
                "README does not link docs/project_status.md",
                "Link the canonical project status document.",
                severity="medium",
            )
        if not has_release_link:
            self.violation(
                "readme_no_release_link",
                rel,
                "README does not link release notes or the sign-off table",
                "Link RELEASE_NOTES.md and docs/ps4/release_signoff.md.",
                severity="medium",
            )
        for idx, line in enumerate(text.splitlines(), start=1):
            if CLEANROOM_PORT_RE.search(line) and not has_allow_context(line):
                self.violation(
                    "cleanroom_current_wording",
                    rel,
                    "README still defines the project as a clean-room PS4 port",
                    "Rewrite the definition as the wave-5 reverse-engineered PS4 port using original assets/logic; keep clean-room only as superseded history.",
                    line=idx,
                    exc=excerpt(text, idx),
                )
            if re.search(r"\b14[12]\s*/\s*14[12]\b", line):
                caveat = has_caveat_near(text, idx, BOARD_DONE_CAVEATS)
                if not caveat:
                    self.violation(
                        "board_done_implies_playable",
                        rel,
                        "README cites 141/142 task completion without stating it does not imply playable",
                        "Explain that wave 1-4 board completion (141/141 or 142/142 tasks done) did not deliver a playable game on PS4.",
                        line=idx,
                        exc=excerpt(text, idx),
                    )
        info["links_checked"] = self.audit_links(rel)
        return info

    def audit_project_status(self) -> Dict[str, Any]:
        rel = "docs/project_status.md"
        text = self.load_doc(rel)
        info: Dict[str, Any] = {"exists": text is not None}
        if text is None:
            self.check("project_status_present", False, "docs/project_status.md missing")
            self.violation("missing_project_status", rel, "docs/project_status.md is missing", "Restore the canonical project status.")
            return info

        for phrase in STALE_PROJECT_STATUS:
            idx = text.find(phrase)
            if idx != -1:
                ln = line_of(text, idx)
                self.violation(
                    "project_status_stale_statement",
                    rel,
                    f"stale pre-wave-5 statement still present: {phrase!r}",
                    "Replace with the wave-5 evidence state (current snapshot commit, actual report count, real bundle v1/pending v2, live board state).",
                    line=ln,
                    exc=excerpt(text, ln),
                )
        has_wave5 = bool(re.search(r"wave[\s-]?5", text, re.IGNORECASE))
        mentions_pending = "PENDING" in text.upper()
        mentions_p31 = "p31" in text.lower()
        has_commands = ("```" in text) and bool(re.search(r"\b(python|powershell|cmake|ctest|dotnet)\b", text, re.IGNORECASE))
        self.check("project_status_wave5", has_wave5, "mentions wave 5" if has_wave5 else "no wave-5 content")
        if not has_wave5:
            self.violation(
                "project_status_no_wave5",
                rel,
                "project status has no wave-5 section",
                "Add the wave-5 status: what is proven, what is in progress, what is PENDING hardware, how to reproduce.",
            )
        if not mentions_pending:
            self.violation(
                "project_status_no_pending",
                rel,
                "project status does not state PENDING hardware gates",
                "State that all 12 hardware gates remain PENDING without a console run.",
                severity="medium",
            )
        if not mentions_p31:
            self.violation(
                "project_status_no_p31_evidence",
                rel,
                "project status does not cite the p31 blocked hardware validation attempt",
                "Cite p31 (branch agent-7/p31): console_reachable=false, 0 PASS / 12 PENDING, attempt manifest hash 8dc8e561….",
                severity="medium",
            )
        if not has_commands:
            self.violation(
                "project_status_no_reproduce_commands",
                rel,
                "project status has no runnable reproduction commands",
                "Add a reproduce section with the real host test, doc truth check and device signoff commands.",
                severity="medium",
            )
        for idx, line in enumerate(text.splitlines(), start=1):
            if CLEANROOM_PORT_RE.search(line) and not has_allow_context(line):
                self.violation(
                    "cleanroom_current_wording",
                    rel,
                    "project status still calls the target a clean-room PS4 port",
                    "Describe the wave-5 reverse-engineered port; keep clean-room only as superseded history.",
                    line=idx,
                    exc=excerpt(text, idx),
                    severity="medium",
                )
        info["links_checked"] = self.audit_links(rel)
        return info

    def audit_plan(self) -> Dict[str, Any]:
        rel = "docs/ps4/real_port_plan.md"
        text = self.load_doc(rel)
        info: Dict[str, Any] = {"exists": text is not None}
        if text is None:
            self.check("plan_present", False, "docs/ps4/real_port_plan.md missing")
            self.violation("missing_real_port_plan", rel, "real_port_plan.md is missing", "Restore the wave-5 plan.")
            return info
        has_p85 = bool(re.search(r"\bp85\b", text))
        has_status = bool(
            re.search(
                r"(?:reconciliation snapshot|reconciled[^\n]{0,80}2026-12-30|"
                r"(?:status (?:snapshot|update)|execution status|current status)[^\n]{0,80}2026-12-30|"
                r"2026-12-30[^\n]{0,80}(?:reconciliation snapshot|reconciled|execution status|status snapshot|status update))",
                text,
                re.IGNORECASE,
            )
        )
        self.check("plan_p85_scope", has_p85, "p85 present" if has_p85 else "p85 missing")
        if not has_p85:
            self.violation(
                "plan_scope_missing_p85",
                rel,
                "real port plan still says wave 5 spans p01-p84; p85 exists on the board",
                "Update the scope to p01-p85 and add the p85 final release gate row.",
                severity="medium",
            )
        if not has_status:
            self.violation(
                "plan_missing_status_update",
                rel,
                "real port plan has no execution-status / reconciliation update for 2026-12-30",
                "Add a concise status block: what wave-5 branches landed, what remains in progress, hardware gates PENDING, pointer to RELEASE_NOTES.md / release_signoff.md.",
                severity="medium",
            )
        info["links_checked"] = self.audit_links(rel)
        return info

    def audit_gaps(self) -> Dict[str, Any]:
        rel = "docs/RELEASE_GAPS.md"
        text = self.load_doc(rel)
        info: Dict[str, Any] = {"exists": text is not None}
        if text is None:
            self.violation("missing_release_gaps", rel, "docs/RELEASE_GAPS.md is missing", "Restore the gap register.", severity="medium")
            return info
        has_wave5 = bool(re.search(r"wave[\s-]?5|p32", text, re.IGNORECASE))
        self.check("release_gaps_wave5_update", has_wave5, "wave-5/p32 noted" if has_wave5 else "still only q08 clean-room audit")
        if not has_wave5:
            self.violation(
                "release_gaps_stale_wave4",
                rel,
                "RELEASE_GAPS.md still presents only the q08 clean-room audit with no wave-5/p32 reconciliation",
                "p32 must re-audit wave-5 branches and update RELEASE_GAPS.md + analysis/release_gaps_wave5.json counts with file:line evidence.",
                severity="medium",
            )
        for idx, line in enumerate(text.splitlines(), start=1):
            if "base tree" in line.lower() and "c8edad6" in line:
                labelled = has_allow_context(line) or has_caveat_near(
                    text, idx, HISTORICAL_LABEL_TOKENS, before=14, after=4
                )
                if not labelled:
                    self.violation(
                        "release_gaps_stale_base",
                        rel,
                        "RELEASE_GAPS.md still declares c8edad6 as its current base tree",
                        "Rebase the gap register to the wave-5 audit tree (or label c8edad6 explicitly as the historical wave-4 baseline).",
                        line=idx,
                        exc=excerpt(text, idx),
                        severity="medium",
                    )
        info["links_checked"] = self.audit_links(rel)
        return info

    # -- release notes -------------------------------------------------
    def find_release_notes(self) -> Optional[str]:
        for rel in RELEASE_NOTES_CANDIDATES:
            if (self.root / rel).is_file():
                return rel
        return None

    def repo_hash_index(self) -> Tuple[Dict[str, List[str]], int]:
        index: Dict[str, List[str]] = {}
        count = 0
        skip_dirs = {".git", "node_modules", "__pycache__"}
        for path in self.root.rglob("*"):
            if not path.is_file():
                continue
            if any(part in skip_dirs for part in path.parts):
                continue
            try:
                if path.stat().st_size > 25 * 1024 * 1024:
                    continue
                digest = sha256_file(path)
            except OSError:
                continue
            rel = path.relative_to(self.root).as_posix()
            index.setdefault(digest, []).append(rel)
            count += 1
        return index, count

    def evidence_hash_index(self) -> Tuple[Dict[str, List[str]], List[Dict[str, Any]]]:
        """Hashes recorded in committed machine-readable release evidence.

        Only JSON objects under analysis/release/ carrying both a string
        ``schema`` and a string ``generated_utc`` are accepted. External release
        asset hashes cannot be hashed from repo files (originals/large binaries
        are never committed), so committed API/inventory evidence is the
        offline substantiation for them.
        """
        index: Dict[str, List[str]] = {}
        sources: List[Dict[str, Any]] = []
        release_dir = self.root / "analysis" / "release"
        if not release_dir.is_dir():
            return index, sources
        for path in sorted(release_dir.rglob("*.json")):
            rel = path.relative_to(self.root).as_posix()
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                raw = path.read_text(encoding="utf-8").lower()
            except (OSError, UnicodeDecodeError, ValueError) as exc:
                sources.append({"file": rel, "accepted": False, "reason": f"unreadable: {exc}"})
                continue
            if not (
                isinstance(payload, dict)
                and isinstance(payload.get("schema"), str)
                and isinstance(payload.get("generated_utc"), str)
            ):
                sources.append({"file": rel, "accepted": False, "reason": "missing string schema/generated_utc"})
                continue
            hashes = sorted(set(re.findall(r"\b[0-9a-f]{64}\b", raw)))
            for digest in hashes:
                index.setdefault(digest, []).append(rel)
            sources.append(
                {
                    "file": rel,
                    "accepted": True,
                    "bytes": path.stat().st_size,
                    "sha256": sha256_file(path),
                    "hashes": len(hashes),
                }
            )
        return index, sources

    def detect_v2_release_artifacts(self) -> Dict[str, Any]:
        candidates: List[str] = []
        patterns = ("*ps4-fake-pkg-v2*", "*pkg-v2*", "*bundle*v2*", "*bundle_v2*", "*v2*SHA256SUMS*")
        for dirpath in (self.root, self.root / "analysis", self.root / "docs", self.root / "release", self.root / "artifacts"):
            if not dirpath.is_dir():
                continue
            for pat in patterns:
                for hit in dirpath.rglob(pat):
                    if hit.is_file():
                        rel = hit.relative_to(self.root).as_posix()
                        if rel not in candidates:
                            candidates.append(rel)
        # A v2 release manifest / package report is required to claim publication.
        manifests = [
            c for c in candidates
            if c.lower().endswith((".json", ".md", ".txt", "sha256sums", ".sha256"))
        ]
        return {
            "candidate_files": sorted(candidates),
            "published_v2_manifest_found": bool(manifests),
            "note": "v2 PKG/bundle publication is only substantiated by committed manifest/package-report/SHA256SUMS with hashes.",
        }

    def audit_release_notes(
        self,
        hash_index: Dict[str, List[str]],
        v2_artifacts: Dict[str, Any],
        evidence_index: Optional[Dict[str, List[str]]] = None,
    ) -> Dict[str, Any]:
        evidence_index = evidence_index or {}
        rel = self.find_release_notes()
        info: Dict[str, Any] = {"exists": rel is not None, "path": rel}
        if rel is None:
            self.check("release_notes_present", False, "no RELEASE_NOTES.md found")
            self.violation(
                "missing_release_notes",
                "RELEASE_NOTES.md",
                "no release notes file exists at RELEASE_NOTES.md, docs/RELEASE_NOTES.md or docs/ps4/RELEASE_NOTES.md",
                "Create RELEASE_NOTES.md with: status, what works, what is PENDING hardware, artifact paths/hashes (or NOT PUBLISHED + blocker), reproduction commands.",
            )
            return info
        text = self.load_doc(rel)
        assert text is not None
        low = text.lower()
        size = len(text.encode("utf-8"))
        self.check("release_notes_present", size >= 800, f"{rel} bytes={size}")
        if size < 800:
            self.violation(
                "release_notes_too_short",
                rel,
                f"release notes are only {size} bytes",
                "Release notes must cover status, what works, PENDING items, artifacts and reproduction commands (>= 800 bytes).",
            )
        has_status_word = any(w in low for w in RELEASE_NOTES_REQUIRED_STATUS_WORDS)
        if not has_status_word:
            self.violation(
                "release_notes_no_status",
                rel,
                "release notes do not state a truthful release status (not released / in progress / blocked / PENDING)",
                "Add an explicit status line: release not published; hardware gates PENDING; wave 5 in progress.",
            )
        # What works / pending / reproduce / artifacts sections.
        has_works = bool(re.search(r"what works|verified|working|proven", low))
        has_pending = bool(re.search(r"pending|not verified|in progress|blocked|unknown|not implemented", low))
        has_reproduce = bool(re.search(r"reproduc|how to run|commands", low)) and ("```" in text)
        has_artifacts = bool(re.search(r"artifact|hash|sha-?256|pkg|bundle", low))
        self.check("release_notes_sections", has_works and has_pending and has_reproduce and has_artifacts,
                   f"works={has_works} pending={has_pending} reproduce={has_reproduce} artifacts={has_artifacts}")
        for ok, code, msg, fix in (
            (has_works, "release_notes_no_what_works", "release notes do not state what works / is verified", "Add a 'What works (verified)' section with exact host-tested results and commands."),
            (has_pending, "release_notes_no_pending", "release notes do not state what is PENDING / not verified", "Add a 'PENDING / not verified' section: hardware gates, v2 PKG, console behavior, remaining gaps."),
            (has_reproduce, "release_notes_no_reproduce", "release notes lack reproduction commands", "Add a 'Reproduce' section with fenced shell commands for host tests, docs check and device signoff."),
            (has_artifacts, "release_notes_no_artifacts", "release notes do not list artifact paths/hashes or a NOT PUBLISHED statement", "List the final merged artifact paths + SHA-256, or state explicitly that v2 is NOT PUBLISHED with the exact blocker and historical artifact paths."),
        ):
            if not ok:
                self.violation(code, rel, msg, fix)

        # v2 publication claims must be substantiated.
        v2_claim_lines: List[int] = []
        for idx, line in enumerate(text.splitlines(), start=1):
            lowline = line.lower()
            if re.search(r"(?:ps4-fake-pkg-v2|bundle[-_ ]?v2|pkg v2)", lowline) and re.search(
                r"\b(published|released|available|delivered|ready for download)\b", lowline
            ):
                unnegated = not any(tok in lowline for tok in ("not ", "not yet", "unpublished", "pending", "blocked", "would be", "will be", "once ", "before ", "until "))
                if unnegated and not v2_artifacts["published_v2_manifest_found"]:
                    v2_claim_lines.append(idx)
                    self.violation(
                        "release_notes_v2_unsubstantiated",
                        rel,
                        "release notes claim PKG v2 / bundle v2 is published but no v2 manifest/SHA256SUMS exists in the tree",
                        "State v2 is NOT PUBLISHED (p30 pending) or commit the verified v2 manifest/SHA256SUMS first.",
                        line=idx,
                        exc=excerpt(text, idx),
                    )
        info["v2_unsubstantiated_claims"] = v2_claim_lines

        # 64-hex hashes in release notes: repo file hash, committed release
        # evidence hash, or context-labelled external/branch/historical hash.
        hex_total = 0
        unresolved: List[Dict[str, Any]] = []
        matched = 0
        evidence_matched = 0
        context_labelled = 0
        for idx, line in enumerate(text.splitlines(), start=1):
            for m in HEX64_RE.finditer(line):
                hex_total += 1
                value = m.group(0).lower()
                if value in hash_index:
                    matched += 1
                    continue
                if value in evidence_index:
                    evidence_matched += 1
                    continue
                block = block_context(text, idx)
                if any(tok in block for tok in HASH_CONTEXT_LABELS):
                    context_labelled += 1
                    continue
                unresolved.append({"line": idx, "sha256": value, "excerpt": excerpt(text, idx, limit=240)})
        info["hashes"] = {
            "total": hex_total,
            "repo_matched": matched,
            "evidence_matched": evidence_matched,
            "context_labelled": context_labelled,
            "unresolved": len(unresolved),
        }
        self.check(
            "release_notes_hashes_resolved",
            not unresolved,
            f"total={hex_total} repo_matched={matched} evidence_matched={evidence_matched} "
            f"context_labelled={context_labelled} unresolved={len(unresolved)}",
        )
        for item in unresolved:
            self.violation(
                "release_notes_unresolved_hash",
                rel,
                f"unresolved 64-hex hash {item['sha256'][:12]}… is neither in the repo, nor in committed analysis/release evidence, nor labelled external/historical/branch",
                "Verify the hash against the artifact/evidence, or label it (external toolchain pin / branch / run-dir evidence).",
                line=item["line"],
                exc=item["excerpt"],
            )

        # Historical v1 artifacts must not be presented as the final/current
        # deliverable when v2 is absent, and must be framed as historical.
        if not v2_artifacts["published_v2_manifest_found"]:
            doc_framed = bool(HISTORICAL_FRAMING_RE.search(text))
            for idx, line in enumerate(text.splitlines(), start=1):
                lowline = line.lower()
                if re.search(r"ps4-fake-pkg-v1|bundle-uniform720-v1", lowline):
                    claim = V1_DELIVERABLE_CLAIM_RE.search(line)
                    negated_claim = bool(claim) and any(
                        tok in lowline for tok in ("not ", "never", "isn't", "is not", "superseded", "instead of", "rather than")
                    )
                    labelled = (
                        doc_framed
                        or has_caveat_near(text, idx, HISTORICAL_LABEL_TOKENS, before=10, after=6)
                    )
                    if (claim and not negated_claim) or not labelled:
                        reason = (
                            "release notes present the pre-wave-5 v1 artifact as the final/current deliverable"
                            if claim and not negated_claim
                            else "release notes mention the pre-wave-5 v1 artifact without labelling it historical / not the final deliverable"
                        )
                        self.violation(
                            "release_notes_old_artifact_unlabelled",
                            rel,
                            reason,
                            "Label v1 artifacts as historical pre-wave-5 only; the final v2 release is not published yet.",
                            line=idx,
                            exc=excerpt(text, idx),
                            severity="medium",
                        )
        for idx, line in enumerate(text.splitlines(), start=1):
            if CLEANROOM_PORT_RE.search(line) and not has_allow_context(line):
                self.violation(
                    "cleanroom_current_wording",
                    rel,
                    "release notes still call the target a clean-room PS4 port",
                    "Use wave-5 reverse-engineered port wording; clean-room is superseded history.",
                    line=idx,
                    exc=excerpt(text, idx),
                    severity="medium",
                )
        info["links_checked"] = self.audit_links(rel)
        return info

    # -- cross-document checks -----------------------------------------
    def audit_cross_doc(self) -> Dict[str, Any]:
        result: Dict[str, Any] = {}
        for rel, text in self.texts.items():
            for pat in FALSE_PASS_PATTERNS:
                for m in pat.finditer(text):
                    ln = line_of(text, m.start())
                    line = text.splitlines()[ln - 1]
                    if not is_negated(line) and rel != "docs/ps4/release_signoff.md":
                        self.violation(
                            "false_pass_claim",
                            rel,
                            f"text claims a console pass without console evidence: {m.group(0)!r}",
                            "State 0 PASS / 12 PENDING unless a real console evidence run exists.",
                            line=ln,
                            exc=excerpt(text, ln),
                        )
            for idx, line in enumerate(text.splitlines(), start=1):
                if re.search(r"\b14[12]\s*/\s*14[12]\s+done\b", line, re.IGNORECASE):
                    caveat = has_caveat_near(text, idx, BOARD_DONE_CAVEATS)
                    if not caveat:
                        self.violation(
                            "board_done_implies_playable",
                            rel,
                            "text cites 141/142 tasks done without stating it does not imply playable",
                            "Explain that wave 1-4 board completion did not deliver a playable PS4 game.",
                            line=idx,
                            exc=excerpt(text, idx),
                        )
        # Gate count consistency: every doc that mentions the 12 gates should say PENDING unless console valid.
        pending_mentions = sum(1 for t in self.texts.values() if re.search(r"\b12\b", t) and "PENDING" in t)
        result["docs_mentioning_12_and_pending"] = pending_mentions
        self.check("cross_doc_pending_consistency", pending_mentions >= 3,
                   f"{pending_mentions} audited docs mention 12 + PENDING")
        if pending_mentions < 3:
            self.violation(
                "cross_doc_pending_consistency",
                "docs",
                "fewer than 3 audited docs state the 12-gate PENDING hardware status consistently",
                "Ensure README, project_status, release_signoff and release notes all state 0 PASS / 12 PENDING.",
                severity="medium",
            )
        return result

    # -- inventory -----------------------------------------------------
    def artifact_inventory(self) -> Dict[str, Any]:
        tracked_globs = (
            "analysis/bundle/manifest.json",
            "analysis/bundle/sha256_index.json",
            "analysis/bundle/SHA256SUMS",
            "analysis/bundle/budget_report.json",
            "analysis/bundle/bundle_lock.json",
            "analysis/ps4/p31/gate_status.json",
            "analysis/ps4/p31/evidence_manifest.json",
            "analysis/ps4/p31/console_reachability.json",
            "analysis/ps4/p31/signoff.md",
        )
        inventory: Dict[str, Any] = {}
        for rel in tracked_globs:
            path = self.root / rel
            if path.is_file():
                inventory[rel] = {"bytes": path.stat().st_size, "sha256": sha256_file(path)}
            else:
                inventory[rel] = {"present": False}
        return inventory

    # -- entry ---------------------------------------------------------
    def run(self) -> Dict[str, Any]:
        console = self.console_evidence_status()
        signoff = self.audit_signoff(console["valid_console_evidence"])
        readme = self.audit_readme()
        status = self.audit_project_status()
        plan = self.audit_plan()
        gaps = self.audit_gaps()
        hash_index, hashed_files = self.repo_hash_index()
        evidence_index, evidence_sources = self.evidence_hash_index()
        v2_artifacts = self.detect_v2_release_artifacts()
        notes = self.audit_release_notes(hash_index, v2_artifacts, evidence_index)
        cross = self.audit_cross_doc()
        inventory = self.artifact_inventory()

        failed_checks = [c for c in self.checks if not c["ok"]]
        verdict = "PASS" if not self.violations else "FAIL"
        report = {
            "schema": SCHEMA,
            "task": TASK,
            "tool": "tools/ps4/release_gate/p33_doc_truth_check.py",
            "verdict": verdict,
            "release_ready": bool(verdict == "PASS" and signoff.get("all_pending") and not console["valid_console_evidence"]) or bool(
                verdict == "PASS" and console["valid_console_evidence"]
            ),
            "console_evidence": console,
            "audited_docs": self.docs,
            "checks": self.checks,
            "check_summary": {"total": len(self.checks), "passed": len(self.checks) - len(failed_checks), "failed": len(failed_checks)},
            "violations": self.violations,
            "warnings": self.warnings,
            "violation_counts": {
                "total": len(self.violations),
                "high": sum(1 for v in self.violations if v["severity"] == "high"),
                "medium": sum(1 for v in self.violations if v["severity"] == "medium"),
                "warnings": len(self.warnings),
            },
            "signoff": signoff,
            "readme": readme,
            "project_status": status,
            "real_port_plan": plan,
            "release_gaps": gaps,
            "release_notes": notes,
            "cross_doc": cross,
            "v2_release_artifacts": v2_artifacts,
            "release_artifact_inventory": inventory,
            "repo_hash_index": {"files_hashed": hashed_files, "unique_hashes": len(hash_index)},
            "evidence_hash_sources": evidence_sources,
            "evidence_hash_index": {"unique_hashes": len(evidence_index)},
        }
        return report


def run_check(root: Path, console_run_dir: Optional[Path] = None) -> Dict[str, Any]:
    return Auditor(root, console_run_dir).run()


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="p33 truthful docs / release notes / signoff reconciliation checker")
    parser.add_argument("--root", default=".", help="repository root (default: .)")
    parser.add_argument("--out", help="write JSON report to this path")
    parser.add_argument("--console-run-dir", help="real PS4 console evidence run dir (manifest + logs + captures); without it all gates must be PENDING")
    parser.add_argument("--quiet", action="store_true", help="suppress the text summary")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"error: --root is not a directory: {root}", file=sys.stderr)
        return 2
    try:
        report = run_check(root, Path(args.console_run_dir) if args.console_run_dir else None)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    payload = json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload, encoding="utf-8", newline="\n")
    if not args.quiet:
        vc = report["violation_counts"]
        print(
            f"P33 DOC TRUTH: {report['verdict']} docs={len(report['audited_docs'])} "
            f"checks={report['check_summary']['passed']}/{report['check_summary']['total']} "
            f"violations={vc['total']} (high={vc['high']} medium={vc['medium']}) warnings={vc['warnings']}"
        )
        for v in report["violations"]:
            loc = f"{v['file']}:{v['line']}" if v.get("line") else v["file"]
            print(f"  [{v['severity']}] {v['code']} @ {loc}: {v['message']}")
        for w in report["warnings"]:
            loc = f"{w['file']}:{w['line']}" if w.get("line") else w["file"]
            print(f"  [warning] {w['code']} @ {loc}: {w['message']}")
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
