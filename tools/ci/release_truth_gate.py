#!/usr/bin/env python3
"""Independent truthfulness gate for the wave-5 PS4 release sign-off.

This tool does NOT hash release artifacts (ELF / bundle / PKG); that is the
artifact gate. It audits the *hardware sign-off claims* and the offline
workflow that backs them so a release cannot be declared signed off with
missing, stale or fabricated evidence:

1. Parses the 12-gate table in docs/ps4/release_signoff.md and requires every
   gate 1..12 exactly once with a status in {PASS, PENDING, FAIL}.
2. For any PASS row, requires a real evidence run directory (either --run-dir,
   or a path referenced in the row's "Verified run / manifest SHA-256" cell)
   and verifies it with the repository's own tools:
     * scripts/ps4/device/evidence_manifest.py <run-dir> --verify --json
     * scripts/ps4/device/device_run.py evaluate <run-dir> --json --require-manifest
     * scripts/ps4/device/device_run.py signoff <run-dir> --out <tmp> --strict
   The subsystem (or manifest / overall evaluation for gates 11 and 12) must
   actually be PASS in the re-evaluated run, the manifest SHA-256 recorded in
   the doc (if present) must match evidence_manifest.json, and the row must
   reference the run id, run dir name/path, evidence_manifest.json or the
   manifest hash. PASS claims that cannot be verified are FAIL.
3. Cross-checks PENDING / FAIL rows against the verified run: a row that is
   PENDING while evidence actually passes (or FAIL while evidence passes) is
   reported as a stale/incorrect sign-off claim.
4. When all 12 gates are PASS, requires the "Hardware release sign-off record"
   table to be completely filled with non-placeholder values that agree with
   the verified run (manifest hash, run id, startup profile, evaluate PASS,
   signoff exit 0, 64-hex artifact hashes).
5. Static marker coverage: scans real runtime sources (src/, excluding tests)
   for the device markers required by device_run.py (six startup milestones,
   first-light, ui_2d, audio keys, video, pad, saves, console_commands,
   cleanup). This is a static wiring check, never hardware evidence.
6. Optionally runs scripts/ps4/device/selftest.py (expected 90/90).

Verdict / exit codes (same convention as device_run.py signoff --strict):
  0  all 12 gates PASS with verified evidence + complete hardware record
  3  truthfully PENDING (no false claims; release not signed off)
  2  FAIL (malformed table, false/stale PASS claim, tampered evidence,
     contradictory FAIL row, incomplete hardware record on an all-PASS doc)
  1  usage or internal error

No network access; stdlib only. Raw evidence stays outside git.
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
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = "dg.release_truth_gate/1"

# (number, key, evaluator mapping)
GATES: list[tuple[int, str]] = [
    (1, "boot"),
    (2, "gnm_firstlight"),
    (3, "ui_2d"),
    (4, "audio"),
    (5, "video"),
    (6, "pad"),
    (7, "saves"),
    (8, "telemetry_fatal"),
    (9, "console_commands"),
    (10, "cleanup"),
    (11, "evidence_manifest"),
    (12, "evaluation"),
]
GATE_KEYS = [key for _, key in GATES]

HEX64_RE = re.compile(r"\b[0-9a-fA-F]{64}\b")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")

# ---------------------------------------------------------------------------
# Static marker requirements (device_run.py evaluator contract)
# ---------------------------------------------------------------------------
# Each entry: (name, full_regex, prefix_regex_or_None, description)
MARKER_REQUIREMENTS: list[tuple[str, str, str | None, str]] = [
    ("milestone.process_start", r"\bprocess_start\b", None, "full-startup milestone process_start"),
    ("milestone.platform_ready", r"\bplatform_ready\b", None, "startup milestone platform_ready"),
    ("milestone.package_ready", r"\bpackage_ready\b", None, "full-startup milestone package_ready"),
    ("milestone.title_ready", r"\btitle_ready\b", None, "full-startup milestone title_ready"),
    ("milestone.interactive_ready", r"\binteractive_ready\b", None, "full-startup milestone interactive_ready"),
    ("milestone.startup_complete", r"\bstartup_complete\b", None, "startup milestone startup_complete"),
    ("firstlight.pass", r"first-light:\s*RESULT PASS", r"first-light:", "first-light: RESULT PASS"),
    ("firstlight.frame", r"first-light:\s*frame\b", r"first-light:", "first-light: frame N presented"),
    ("firstlight.rejected", r"rejected=(0|%|\{)", r"(?:first-light:[^\n]*rejected=|rejected=(?:%[a-z]+|\{))", "rejected=0 frame field"),
    ("ui_2d.pass", r"ui_2d:\s*RESULT PASS", r"ui_2d:", "ui_2d: RESULT PASS"),
    ("audio.open", r"open=true", r"(?:audio:[^\n]*open=|open=(?:%[sd]|\{))", "audio open=true"),
    ("audio.running", r"running=true", r"(?:audio:[^\n]*running=|running=(?:%[sd]|\{))", "audio running=true"),
    ("audio.sampleRate", r"sampleRate=48000", r"(?:audio:[^\n]*sampleRate=|sampleRate=(?:%[du]|\{))", "audio sampleRate=48000"),
    ("audio.channels", r"channels=2", r"(?:audio:[^\n]*channels=|channels=(?:%[du]|\{))", "audio channels=2"),
    ("audio.deviceErrors", r"deviceErrors=0", r"(?:audio:[^\n]*deviceErrors=|deviceErrors=(?:%[du]|\{))", "audio deviceErrors=0"),
    ("video.pass", r"video:\s*RESULT PASS", r"video:\s*RESULT", "video: RESULT PASS"),
    ("pad.pass", r"pad:\s*RESULT PASS", r"pad:\s*RESULT", "pad: RESULT PASS"),
    ("saves.pass", r"saves?:\s*RESULT PASS", r"saves?:\s*RESULT", "saves: RESULT PASS"),
    ("console_commands.pass", r"console_commands:\s*RESULT PASS", r"console_commands:", "console_commands: RESULT PASS"),
    ("cleanup.pass", r"cleanup:\s*RESULT PASS", r"cleanup:", "cleanup: RESULT PASS"),
]

SOURCE_EXTS = {".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp", ".hxx", ".inc", ".s", ".S"}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def split_md_row(line: str) -> list[str]:
    """Split a markdown table row on unescaped pipes; strip outer cells."""
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|") and not text.endswith("\\|"):
        text = text[:-1]
    cells: list[str] = []
    current: list[str] = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text) and text[i + 1] == "|":
            current.append("|")
            i += 2
            continue
        if ch == "|":
            cells.append("".join(current).strip())
            current = []
            i += 1
            continue
        current.append(ch)
        i += 1
    cells.append("".join(current).strip())
    return cells


def is_separator_row(cells: list[str]) -> bool:
    return bool(cells) and all(re.fullmatch(r":?-{2,}:?", c.strip() or "") for c in cells)


def strip_md(value: str) -> str:
    return value.replace("**", "").replace("`", "").strip()


def norm_status(cell: str) -> tuple[str, str]:
    """Return (normalized_status, note). Normalized is PASS/PENDING/FAIL/UNKNOWN."""
    text = strip_md(cell)
    match = re.match(r"^\s*([A-Za-z]+)\s*(.*)$", text)
    if not match:
        return "UNKNOWN", text
    token = match.group(1).upper()
    note = match.group(2).strip()
    if token in ("PASS", "PASSED", "OK"):
        return "PASS", note
    if token in ("PENDING", "TODO", "OPEN"):
        return "PENDING", note
    if token in ("FAIL", "FAILED", "BLOCKED"):
        return "FAIL", note
    return "UNKNOWN", text


def norm_key(label: str) -> str:
    text = strip_md(label).lower()
    text = re.sub(r"[^a-z0-9]+", "_", text)
    return text.strip("_")


def find_tables(lines: list[str]) -> list[dict[str, Any]]:
    """Find markdown tables as blocks of consecutive '|' lines with positions."""
    tables: list[dict[str, Any]] = []
    i = 0
    while i < len(lines):
        if lines[i].lstrip().startswith("|"):
            start = i
            block: list[str] = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                block.append(lines[i])
                i += 1
            if len(block) >= 2:
                header = split_md_row(block[0])
                if is_separator_row(split_md_row(block[1])):
                    rows = [split_md_row(line) for line in block[2:]]
                    tables.append({"line": start + 1, "header": header, "rows": rows})
            continue
        i += 1
    return tables


# ---------------------------------------------------------------------------
# Sign-off document parsing
# ---------------------------------------------------------------------------
def parse_signoff_doc(text: str) -> dict[str, Any]:
    lines = text.splitlines()
    tables = find_tables(lines)
    errors: list[str] = []
    warnings: list[str] = []

    gate_table = None
    for table in tables:
        header_l = [strip_md(h).lower() for h in table["header"]]
        if header_l and header_l[0] == "#" and any("gate" in h for h in header_l) and any(
            "status" in h for h in header_l
        ):
            gate_table = table
            break
    rows_by_num: dict[int, dict[str, Any]] = {}
    if gate_table is None:
        errors.append("gate table not found (expected markdown header '# | Gate | Status | ...')")
    else:
        header = [strip_md(h).lower() for h in gate_table["header"]]
        idx_status = next((i for i, h in enumerate(header) if "status" in h), None)
        idx_gate = next((i for i, h in enumerate(header) if "gate" in h), None)
        idx_required = next((i for i, h in enumerate(header) if "required" in h), None)
        idx_verified = next(
            (i for i, h in enumerate(header) if "verified" in h or "manifest" in h), len(header) - 1
        )
        for cells in gate_table["rows"]:
            if len(cells) < 3:
                errors.append(f"malformed gate row (too few cells): {cells!r}")
                continue
            num_raw = strip_md(cells[0])
            if not re.fullmatch(r"\d+", num_raw):
                errors.append(f"malformed gate number: {cells[0]!r}")
                continue
            num = int(num_raw)
            if num < 1 or num > 12:
                errors.append(f"unexpected gate number: {num}")
                continue
            if num in rows_by_num:
                errors.append(f"duplicate gate row: {num}")
                continue

            def cell_at(index: int | None) -> str:
                if index is None or index >= len(cells):
                    return ""
                return cells[index]

            gate_label = cell_at(idx_gate) if idx_gate is not None else cells[1]
            status_cell = cell_at(idx_status) if idx_status is not None else cells[2]
            required = cell_at(idx_required) if idx_required is not None else ""
            verified = cell_at(idx_verified) if idx_verified is not None else cells[-1]
            status, status_note = norm_status(status_cell)
            expected_key = GATES[num - 1][1]
            label_key = norm_key(gate_label)
            if expected_key not in label_key:
                errors.append(
                    f"gate {num} label {gate_label!r} does not match expected key '{expected_key}'"
                )
            if status == "UNKNOWN":
                errors.append(f"gate {num} has invalid status {status_cell!r} (allowed: PASS, PENDING, FAIL)")
            rows_by_num[num] = {
                "gate": num,
                "key": expected_key,
                "label": gate_label,
                "status": status,
                "status_note": status_note,
                "required_evidence": required,
                "verified_cell": verified,
            }
    missing_gates = [n for n, _ in GATES if n not in rows_by_num]
    if gate_table is not None and missing_gates:
        errors.append("missing gate rows: " + ", ".join(str(n) for n in missing_gates))

    # Hardware release sign-off record table (Field | Value)
    hw_record: dict[str, str] = {}
    hw_section_seen = False
    for table in tables:
        header_l = [strip_md(h).lower() for h in table["header"]]
        if header_l[:2] == ["field", "value"]:
            # Identify the hardware record table: rows carry the sign-off fields.
            candidate = {
                strip_md(r[0]): r[1].strip() for r in table["rows"] if len(r) >= 2
            }
            keys_joined = " ".join(candidate.keys()).lower()
            if "run id" in keys_joined and "signed off by" in keys_joined:
                hw_record = candidate
                hw_section_seen = True
                break
    if not hw_section_seen:
        warnings.append("hardware release sign-off record table (Field | Value) not found")

    counts = {"pass": 0, "pending": 0, "fail": 0, "unknown": 0}
    for row in rows_by_num.values():
        counts[row["status"].lower()] += 1
    return {
        "rows_by_num": rows_by_num,
        "rows": [rows_by_num[n] for n in sorted(rows_by_num)],
        "counts": counts,
        "hardware_record": hw_record,
        "errors": errors,
        "warnings": warnings,
        "gate_table_line": gate_table["line"] if gate_table else None,
    }


# ---------------------------------------------------------------------------
# Evidence run verification (delegates to the repository's own tools)
# ---------------------------------------------------------------------------
def _run_cmd(cmd: list[str], cwd: Path, timeout: int = 180) -> dict[str, Any]:
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
        )
        return {
            "cmd": cmd,
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }
    except subprocess.TimeoutExpired:
        return {"cmd": cmd, "returncode": 124, "stdout": "", "stderr": "timeout"}
    except OSError as exc:
        return {"cmd": cmd, "returncode": 125, "stdout": "", "stderr": str(exc)}


def _json_or_none(text: str) -> Any:
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


def inspect_run_dir(run_dir: Path, root: Path, python: str) -> dict[str, Any]:
    """Verify an evidence run directory using evidence_manifest + device_run."""
    run_dir = run_dir.resolve()
    device_dir = root / "scripts" / "ps4" / "device"
    manifest_path = run_dir / "evidence_manifest.json"
    record_path = run_dir / "run_record.json"
    info: dict[str, Any] = {
        "path": str(run_dir),
        "exists": run_dir.is_dir(),
        "run_id": "",
        "full_startup": False,
        "manifest_present": manifest_path.is_file(),
        "manifest_sha256": "",
        "manifest_verify": None,
        "manifest_verify_after_evaluate": None,
        "evaluate": None,
        "signoff_strict": None,
        "commands": [],
        "errors": [],
    }
    if not run_dir.is_dir():
        info["errors"].append(f"run directory not found: {run_dir}")
        return info
    if manifest_path.is_file():
        info["manifest_sha256"] = sha256_file(manifest_path)
    if record_path.is_file():
        existing = _json_or_none(record_path.read_text(encoding="utf-8", errors="replace"))
        if isinstance(existing, dict):
            info["run_id"] = str(existing.get("run_id") or "")
            info["full_startup"] = bool(existing.get("full_startup"))
    if info["manifest_present"]:
        manifest_doc = _json_or_none(manifest_path.read_text(encoding="utf-8", errors="replace"))
        if isinstance(manifest_doc, dict) and not info["run_id"]:
            info["run_id"] = str(manifest_doc.get("run_id") or "")

    # 1. evidence_manifest.py --verify --json
    manifest_tool = device_dir / "evidence_manifest.py"
    if manifest_tool.is_file():
        res = _run_cmd([python, str(manifest_tool), str(run_dir), "--verify", "--json"], cwd=root)
        info["commands"].append(res)
        payload = _json_or_none(res["stdout"])
        info["manifest_verify"] = {
            "returncode": res["returncode"],
            "ok": bool(isinstance(payload, dict) and payload.get("ok") and res["returncode"] == 0),
            "checked": payload.get("checked") if isinstance(payload, dict) else None,
            "missing": payload.get("missing") if isinstance(payload, dict) else None,
            "mismatched": payload.get("mismatched") if isinstance(payload, dict) else None,
            "extra": payload.get("extra") if isinstance(payload, dict) else None,
            "errors": payload.get("errors") if isinstance(payload, dict) else None,
            "stderr": res["stderr"].strip(),
        }
    else:
        info["errors"].append(f"missing tool: {manifest_tool}")

    # 2. device_run.py evaluate --json --no-write --require-manifest (uses recorded profile).
    # --no-write keeps the audited evidence tree untouched; the fresh evaluation is
    # authoritative over any run_record.json already present.
    device_run = device_dir / "device_run.py"
    if device_run.is_file():
        eval_cmd = [
            python,
            str(device_run),
            "evaluate",
            str(run_dir),
            "--json",
            "--no-write",
            "--require-manifest",
        ]
        if info["full_startup"]:
            eval_cmd.append("--full-startup")
        res = _run_cmd(eval_cmd, cwd=root)
        info["commands"].append(res)
        payload = _json_or_none(res["stdout"])
        if isinstance(payload, dict):
            info["evaluate"] = {
                "returncode": res["returncode"],
                "overall": str(payload.get("overall") or ""),
                "summary": payload.get("summary") or {},
                "manifest": payload.get("manifest") or {},
                "subsystems": {
                    str(k): {
                        "status": str((v or {}).get("status") or ""),
                        "reasons": (v or {}).get("reasons") or [],
                    }
                    for k, v in (payload.get("subsystems") or {}).items()
                },
                "run_id": str(payload.get("run_id") or ""),
                "full_startup": bool(payload.get("full_startup")),
                "evaluated_at": str(payload.get("evaluated_at") or ""),
            }
            if not info["run_id"]:
                info["run_id"] = info["evaluate"]["run_id"]
        else:
            payload = None
            info["evaluate"] = {
                "returncode": res["returncode"],
                "overall": "",
                "summary": {},
                "manifest": {},
                "subsystems": {},
                "run_id": "",
                "full_startup": info["full_startup"],
                "evaluated_at": "",
                "parse_error": (res["stderr"] or res["stdout"])[:500],
            }
        # The audit made no write, so the manifest result is unchanged.
        info["manifest_verify_after_evaluate"] = info.get("manifest_verify")
        # 3. device_run.py signoff --strict on a temp run_record built from the fresh
        # evaluation; validates signoff exit-code contract without mutating the tree.
        with tempfile.TemporaryDirectory(prefix="dg_truth_gate_") as tmp:
            tmp_dir = Path(tmp)
            out_path = tmp_dir / "signoff.md"
            # Hardened p36 signoff re-evaluates the run directory in place and
            # writes only --out (temp), so point it at the full evidence tree.
            # If no run_record.json exists yet, mirror the evidence tree into a
            # temp dir and pair it with the fresh evaluation payload; a
            # run_record-only copy would fail p36 fresh re-verification.
            rec_path = run_dir / "run_record.json"
            use_direct = False
            if rec_path.is_file() and isinstance(payload, dict):
                try:
                    existing = json.loads(rec_path.read_text(encoding="utf-8", errors="replace"))
                except (OSError, json.JSONDecodeError):
                    existing = None
                if isinstance(existing, dict):
                    old_status = {
                        str(k): str((v or {}).get("status", ""))
                        for k, v in (existing.get("subsystems") or {}).items()
                    }
                    new_status = {
                        str(k): str((v or {}).get("status", ""))
                        for k, v in (payload.get("subsystems") or {}).items()
                    }
                    use_direct = (
                        str(existing.get("overall", "")).lower()
                        == str(payload.get("overall", "")).lower()
                        and existing.get("summary") == payload.get("summary")
                        and (existing.get("manifest") or {}).get("sha256")
                        == (payload.get("manifest") or {}).get("sha256")
                        and old_status == new_status
                    )
            if use_direct:
                signoff_target = str(run_dir)
            elif isinstance(payload, dict):
                rec_dir = tmp_dir / "run"
                shutil.copytree(run_dir, rec_dir)
                (rec_dir / "run_record.json").write_text(
                    json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n"
                )
                signoff_target = str(rec_dir)
            else:
                signoff_target = str(run_dir)
            res3 = _run_cmd(
                [
                    python,
                    str(device_run),
                    "signoff",
                    signoff_target,
                    "--out",
                    str(out_path),
                    "--strict",
                ],
                cwd=root,
            )
            info["commands"].append(res3)
            overall = (info["evaluate"] or {}).get("overall", "")
            expected_rc = {"pass": 0, "pending": 3, "fail": 2}.get(overall)
            info["signoff_strict"] = {
                "returncode": res3["returncode"],
                "expected_returncode": expected_rc,
                "stderr": res3["stderr"].strip(),
            }
            if isinstance(payload, dict) and expected_rc is not None and res3["returncode"] != expected_rc:
                info["errors"].append(
                    f"device_run.py signoff --strict returned {res3['returncode']} but evaluate "
                    f"overall={overall} requires {expected_rc}"
                )
    else:
        info["errors"].append(f"missing tool: {device_run}")

    if not info["manifest_present"]:
        info["errors"].append("evidence_manifest.json not found in run directory")
    return info


def gate_evidence_status(row: dict[str, Any], run: dict[str, Any] | None) -> tuple[str, str]:
    """Return (status, detail): status in pass/fail/pending/unverified."""
    if run is None or not run.get("exists"):
        return "unverified", "no verified run directory"
    manifest_ok = bool(
        run.get("manifest_verify")
        and run["manifest_verify"].get("ok")
        and run.get("manifest_verify_after_evaluate")
        and run["manifest_verify_after_evaluate"].get("ok")
    )
    evaluation = run.get("evaluate") or {}
    key = row["key"]
    if key in ("evidence_manifest", "evaluation"):
        if key == "evidence_manifest":
            if manifest_ok:
                return "pass", "evidence_manifest.py --verify exit 0 (before and after evaluate)"
            if not run.get("manifest_present"):
                return "pending", "evidence_manifest.json missing"
            return "fail", "evidence_manifest.py --verify failed (tampered/missing/extra evidence)"
        # evaluation gate: overall pass AND manifest ok
        overall = evaluation.get("overall", "")
        summary = evaluation.get("summary") or {}
        if overall == "pass" and evaluation.get("returncode") == 0 and manifest_ok and summary.get("pass") == 10:
            return "pass", "evaluate exit 0, overall=pass, 10/10 subsystems pass, manifest ok"
        if overall == "fail" or evaluation.get("returncode") == 2:
            return "fail", f"evaluate exit {evaluation.get('returncode')}, overall={overall or 'unknown'}"
        if overall:
            return "pending", f"evaluate overall={overall}, summary={summary}"
        return "fail", "evaluate produced no parseable JSON"
    subsystem = (evaluation.get("subsystems") or {}).get(key)
    if not subsystem:
        return "fail", f"evaluator has no subsystem '{key}'"
    status = str(subsystem.get("status") or "").lower()
    reasons = subsystem.get("reasons") or []
    detail = f"evaluator subsystem={status}" + (f" ({'; '.join(str(r) for r in reasons[:2])})" if reasons else "")
    if status == "pass":
        if not manifest_ok:
            return "fail", detail + "; but evidence manifest verification failed"
        return "pass", detail
    if status == "fail":
        return "fail", detail
    if status == "pending":
        return "pending", detail
    return "fail", f"unknown evaluator status '{status}'"


def resolve_row_run_dir(row: dict[str, Any], root: Path) -> Path | None:
    """Try to resolve an existing run dir referenced in the evidence cell."""
    cell = row.get("verified_cell") or ""
    raw_tokens: list[str] = []
    # Prefer backtick/quote-delimited spans so paths containing spaces resolve.
    raw_tokens.extend(re.findall(r"`([^`]+)`", cell))
    raw_tokens.extend(re.findall(r'"([^"]+)"', cell))
    raw_tokens.extend(re.split(r"[\s;,()<>`\"']+", cell))
    for token in raw_tokens:
        token = token.strip()
        if not token or token in ("-", "run:", "manifest:") or len(token) > 500:
            continue
        if token.lower().startswith("run:"):
            token = token[4:].strip()
        if token.lower() in ("sha256", "sha-256", "manifest", "evidence_manifest.json"):
            continue
        try:
            candidate = Path(token)
        except (OSError, ValueError):
            continue
        candidates: list[Path] = []
        if candidate.is_absolute():
            candidates.append(candidate)
        else:
            candidates.extend([root / candidate, Path.cwd() / candidate])
        for cand in candidates:
            try:
                if cand.is_file() and cand.name == "evidence_manifest.json":
                    return cand.parent.resolve()
                if cand.is_dir() and (cand / "evidence_manifest.json").is_file():
                    return cand.resolve()
            except OSError:
                continue
    return None


def cell_reference_ok(
    row: dict[str, Any], run: dict[str, Any], run_dir: Path | None
) -> tuple[bool, str]:
    cell = row.get("verified_cell") or ""
    stripped = cell.strip()
    if not stripped or stripped == "-":
        return False, "evidence cell is empty/'-'"
    manifest_sha = run.get("manifest_sha256") or ""
    hexes = [h.lower() for h in HEX64_RE.findall(cell)]
    if hexes:
        if manifest_sha.lower() in hexes:
            return True, f"manifest SHA-256 matches {manifest_sha[:12]}..."
        return False, (
            "recorded SHA-256 "
            + ", ".join(h[:12] + "..." for h in hexes)
            + f" does not match evidence_manifest.json {manifest_sha[:12]}..."
        )
    tokens = []
    if run.get("run_id"):
        tokens.append(str(run["run_id"]))
    if run_dir is not None:
        tokens.extend([run_dir.name, str(run_dir), str(run_dir).replace("\\", "/")])
    tokens.append("evidence_manifest.json")
    for token in tokens:
        if token and len(token) >= 3 and token in cell:
            return True, f"cell references '{token}'"
    return False, (
        "cell has no manifest SHA-256 and does not reference run id/run dir/evidence_manifest.json"
    )


# ---------------------------------------------------------------------------
# Static marker coverage scan
# ---------------------------------------------------------------------------
def _source_contents(
    src_dir: Path, root: Path, *, include_probe: bool
) -> list[tuple[str, str]]:
    contents: list[tuple[str, str]] = []
    for path in sorted(src_dir.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in SOURCE_EXTS:
            continue
        rel_parts = [p.lower() for p in path.relative_to(src_dir).parts]
        is_probe = bool(rel_parts) and rel_parts[0] == "probe"
        if is_probe and not include_probe:
            continue
        # Exclude tests, fakes and fixtures: marker emitters must be real runtime code.
        if any(part in ("test", "tests", "testing", "fakes", "fixtures") for part in rel_parts[:-1]):
            continue
        if not is_probe and (rel_parts[-1].startswith("test_") or "fake" in rel_parts[-1]):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        contents.append((_rel_to(root, path), text))
    return contents


def _locate_marker(contents: list[tuple[str, str]], regex: str, limit: int = 5) -> list[str]:
    pattern = re.compile(regex)
    hits: list[str] = []
    for rel, text in contents:
        for lineno, line in enumerate(text.splitlines(), 1):
            if pattern.search(line):
                hits.append(f"{rel}:{lineno}")
                if len(hits) >= limit:
                    return hits
    return hits


def scan_markers(root: Path, src_dir: Path | None = None) -> dict[str, Any]:
    """Static scan of runtime sources for evaluator-required marker strings.

    This is a wiring heuristic, NOT hardware evidence. The standalone
    `src/probe/` payload (dg_ps4_probe) is scanned separately because its
    audio/pad/video/cleanup markers do not belong to the game runtime ELF.
    """
    src_dir = (src_dir or (root / "src")).resolve()
    result: dict[str, Any] = {
        "src_dir": _rel_to(root, src_dir),
        "files_scanned": 0,
        "files_scanned_probe": 0,
        "requirements": [],
        "probe_emits": {},
        "all_full": False,
        "all_covered": False,
        "missing_full": [],
        "missing_prefix": [],
    }
    if not src_dir.is_dir():
        result["error"] = f"src directory not found: {src_dir}"
        return result
    contents = _source_contents(src_dir, root, include_probe=False)
    probe_contents = _source_contents(src_dir, root, include_probe=True)
    probe_contents = [item for item in probe_contents if "/probe/" in "/" + item[0]]
    result["files_scanned"] = len(contents)
    result["files_scanned_probe"] = len(probe_contents)

    for name, full_regex, prefix_regex, description in MARKER_REQUIREMENTS:
        full_hits = _locate_marker(contents, full_regex)
        prefix_hits = _locate_marker(contents, prefix_regex) if (prefix_regex and not full_hits) else []
        if full_hits:
            coverage = "full"
            locations = full_hits
        elif prefix_hits:
            coverage = "prefix"
            locations = prefix_hits
            result["missing_full"].append(name)
        else:
            coverage = "missing"
            locations = []
            result["missing_full"].append(name)
            result["missing_prefix"].append(name)
        result["requirements"].append(
            {
                "name": name,
                "description": description,
                "coverage": coverage,
                "locations": locations,
            }
        )
        probe_full = _locate_marker(probe_contents, full_regex)
        if probe_full:
            result["probe_emits"][name] = "full"
        elif prefix_regex and _locate_marker(probe_contents, prefix_regex):
            result["probe_emits"][name] = "prefix"
    result["all_covered"] = not result["missing_prefix"]
    result["all_full"] = not result["missing_full"]
    return result


# ---------------------------------------------------------------------------
# Hardware record checks (only when all 12 gates claim PASS)
# ---------------------------------------------------------------------------
def _hw_get(hw: dict[str, str], *needles: str) -> tuple[str, str]:
    for field, value in hw.items():
        low = field.lower()
        if all(n in low for n in needles):
            return field, value
    return "", ""


def _is_placeholder(value: str) -> bool:
    stripped = strip_md(value)
    if not stripped or stripped in ("-", "--"):
        return True
    if re.search(r"<[^>]+>", value):
        return True
    return False


def check_hardware_record(
    hw: dict[str, str], run_info: dict[str, Any] | None, run_dir: Path | None
) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    errors: list[str] = []

    def add(name: str, field: str, value: str, ok: bool, reason: str) -> None:
        checks.append({"check": name, "field": field, "value": value, "ok": bool(ok), "reason": reason})
        if not ok:
            errors.append(f"hardware record: {name}: {reason}")

    if not hw:
        add("record_present", "", "", False, "hardware release sign-off record table missing")
        return {"checked": True, "ok": False, "checks": checks, "errors": errors}

    def fetch(name: str, *needles: str) -> tuple[str, str]:
        field, value = _hw_get(hw, *needles)
        if not field:
            add(name, "", "", False, f"field not found (needles={needles})")
        elif _is_placeholder(value):
            add(name, field, value, False, "value is empty or still a <placeholder>")
        return field, value

    field, value = fetch("run_id", "run id")
    if field and not _is_placeholder(value):
        want = (run_info or {}).get("run_id") or ""
        ok = (not want) or (want in strip_md(value)) or (strip_md(value) in want)
        add("run_id_matches_run", field, value, ok, f"recorded={strip_md(value)!r} verified_run={want!r}")

    field, value = fetch("date_utc", "date")
    if field and not _is_placeholder(value):
        add("date_format", field, value, bool(DATE_RE.search(value)), "expected YYYY-MM-DDTHH:MM:SSZ")

    field, value = fetch("console_model_firmware", "console model")
    if field and not _is_placeholder(value):
        add("console_recorded", field, value, True, "console model/firmware recorded")

    field, value = fetch("goldhen_exploit", "goldhen")
    if field and not _is_placeholder(value):
        add("goldhen_recorded", field, value, True, "GoldHEN/exploit entry recorded")

    field, value = fetch("pkg_sha256", "pkg")
    if field and not _is_placeholder(value):
        match = HEX64_RE.search(value)
        add("pkg_sha256_hex", field, value, bool(match), "expected 64-hex SHA-256")

    field, value = fetch("elf_sha256", "elf")
    if field and not _is_placeholder(value):
        low = strip_md(value).lower()
        match = HEX64_RE.search(value)
        exempt = "not used" in low or "n/a" in low
        add("elf_sha256_hex", field, value, bool(match) or exempt, "expected 64-hex SHA-256 or 'not used'")

    field, value = fetch("manifest_sha256", "evidence manifest")
    if field and not _is_placeholder(value):
        match = HEX64_RE.search(value)
        actual = (run_info or {}).get("manifest_sha256") or ""
        if not match:
            add("manifest_sha256_hex", field, value, False, "expected 64-hex SHA-256")
        else:
            ok = bool(actual) and match.group(0).lower() == actual.lower()
            add(
                "manifest_sha256_matches_run",
                field,
                value,
                ok,
                f"recorded={match.group(0)[:12]}... verified={actual[:12] + '...' if actual else 'n/a'}",
            )

    field, value = fetch("startup_profile", "startup profile")
    if field and not _is_placeholder(value):
        profiles = set(re.findall(r"\b(skeleton|full-startup)\b", value))
        ok = len(profiles) == 1
        if ok and run_info is not None:
            expected = "full-startup" if run_info.get("full_startup") else "skeleton"
            ok = profiles == {expected}
            reason = f"recorded={sorted(profiles)} verified_run_profile={expected}"
        elif ok:
            reason = f"recorded={sorted(profiles)} (no run profile to compare)"
        else:
            reason = "must name exactly one of skeleton / full-startup"
        add("startup_profile", field, value, ok, reason)

    field, value = fetch("evaluate_overall", "evaluate")
    if field and not _is_placeholder(value):
        upper = strip_md(value).upper()
        actual = str(((run_info or {}).get("evaluate") or {}).get("overall") or "").lower()
        ok = bool(re.search(r"\bPASS\b", upper)) and not re.search(r"\b(PENDING|FAIL)\b", upper)
        if ok and actual:
            ok = actual == "pass"
        add("evaluate_overall_pass", field, value, ok, f"recorded={strip_md(value)!r} verified_overall={actual or 'n/a'}")

    field, value = fetch("signoff_strict", "signoff")
    if field and not _is_placeholder(value):
        text = strip_md(value).lower()
        ok = bool(re.search(r"(exit\s*[=:]?\s*0\b|\b0\b)", text)) and not re.search(r"(exit\s*[=:]?\s*[23]\b)", text)
        if ok and run_info is not None:
            rc = ((run_info.get("signoff_strict") or {}).get("returncode"))
            ok = rc == 0
        add("signoff_strict_exit0", field, value, ok, f"recorded={strip_md(value)!r}")

    field, value = fetch("signed_off_by", "signed off by")
    if field and not _is_placeholder(value):
        add("signed_off_by", field, value, True, "operator recorded")

    # Open risks is allowed to be "None"/"none"; still must not be a placeholder.
    field, value = _hw_get(hw, "open risks")
    if field:
        ok = not _is_placeholder(value)
        add("open_risks_recorded", field, value, ok, "must state risks/follow-ups or 'None'")
    else:
        add("open_risks_recorded", "", "", False, "field not found")

    return {"checked": True, "ok": not errors, "checks": checks, "errors": errors}


# ---------------------------------------------------------------------------
# Doc consistency / stale-text checks
# ---------------------------------------------------------------------------
def doc_consistency_checks(
    signoff_text: str,
    device_text: str,
    rows: list[dict[str, Any]],
    marker_scan: dict[str, Any],
) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    advisories: list[str] = []
    any_pass = any(r["status"] == "PASS" for r in rows)
    if any_pass:
        if re.search(r"No physical PS4 hardware run has been executed yet", signoff_text):
            errors.append(
                "release_signoff.md still says 'No physical PS4 hardware run has been executed yet' while gates claim PASS"
            )
        if re.search(r"Every row below is therefore\s+\*{0,2}PENDING", signoff_text):
            errors.append("release_signoff.md still says every row is PENDING while gates claim PASS")
    if marker_scan.get("all_full") and device_text:
        if re.search(r"not yet wired|not emitted by the PS4 ELF|harness wiring pending|wiring PENDING", device_text):
            advisories.append(
                "device_testing.md still contains stale 'not yet wired / not emitted' wording although static marker scan found all markers in src/"
            )
    combined = signoff_text + "\n" + device_text
    if re.search(r"clean-room PS4 port|clean-room port of|called clean-room port", combined, re.I):
        advisories.append("sign-off/device docs still describe a 'clean-room' port (wave 5 is a faithful reverse-engineered port)")
    if device_text and re.search(r"The runtime `drunken_goddess` ELF\s*\n?currently runs the runtime skeleton", device_text):
        advisories.append("device_testing.md still describes the runtime ELF as a runtime skeleton")
    return errors, advisories


# ---------------------------------------------------------------------------
# Main evaluation
# ---------------------------------------------------------------------------
def _rel_to(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except (ValueError, OSError):
        return str(path)


def _git_head(root: Path) -> dict[str, Any]:
    info = {"head": "", "dirty": None}
    try:
        res = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=20,
        )
        if res.returncode == 0:
            info["head"] = res.stdout.strip()
            res2 = subprocess.run(
                ["git", "-C", str(root), "status", "--porcelain"],
                capture_output=True,
                text=True,
                timeout=20,
            )
            if res2.returncode == 0:
                info["dirty"] = bool(res2.stdout.strip())
    except (OSError, subprocess.TimeoutExpired):
        pass
    return info


def run_device_selftest(root: Path, python: str) -> dict[str, Any]:
    script = root / "scripts" / "ps4" / "device" / "selftest.py"
    out: dict[str, Any] = {"script": _rel_to(root, script), "present": script.is_file(), "returncode": None,
                           "passed": 0, "total": 0, "ok": False, "tail": ""}
    if not script.is_file():
        return out
    res = _run_cmd([python, str(script)], cwd=root, timeout=300)
    out["returncode"] = res["returncode"]
    out["commands"] = [res]
    lines = [line for line in res["stdout"].splitlines() if line.strip()]
    out["tail"] = "\n".join(lines[-3:])
    joined = res["stdout"] + "\n" + res["stderr"]
    match = re.search(r"SELFTEST\s+(\d+)/(\d+)\s+checks passed", joined)
    if match:
        out["passed"] = int(match.group(1))
        out["total"] = int(match.group(2))
        out["ok"] = res["returncode"] == 0 and out["passed"] == out["total"] and out["total"] >= 90
    return out


def evaluate_gate(
    root: Path,
    *,
    signoff_path: Path | None = None,
    device_testing_path: Path | None = None,
    run_dir: Path | None = None,
    src_dir: Path | None = None,
    skip_marker_scan: bool = False,
    with_device_selftest: bool = False,
    require_markers: bool = False,
    python: str | None = None,
    generated_utc: str | None = None,
    tree_label: str | None = None,
) -> dict[str, Any]:
    root = Path(root).resolve()
    python = python or sys.executable
    signoff_path = Path(signoff_path) if signoff_path else root / "docs" / "ps4" / "release_signoff.md"
    device_testing_path = (
        Path(device_testing_path) if device_testing_path else root / "docs" / "ps4" / "device_testing.md"
    )
    truth_errors: list[str] = []
    warnings: list[str] = []

    report: dict[str, Any] = {
        "schema": SCHEMA,
        "generated_utc": generated_utc or utc_now(),
        "tree": {"root": tree_label or str(root), **_git_head(root)},
        "inputs": {
            "signoff": _rel_to(root, signoff_path),
            "device_testing": _rel_to(root, device_testing_path),
            "run_dir": str(run_dir) if run_dir else "",
            "src_dir": _rel_to(root, src_dir or (root / "src")),
            "with_device_selftest": bool(with_device_selftest),
        },
        "truth_errors": truth_errors,
        "warnings": warnings,
        "verdict": {},
    }

    signoff_text = ""
    if signoff_path.is_file():
        signoff_text = signoff_path.read_text(encoding="utf-8", errors="replace")
        report["inputs"]["signoff_sha256"] = sha256_file(signoff_path)
    else:
        truth_errors.append(f"signoff doc not found: {signoff_path}")
    device_text = ""
    if device_testing_path.is_file():
        device_text = device_testing_path.read_text(encoding="utf-8", errors="replace")
        report["inputs"]["device_testing_sha256"] = sha256_file(device_testing_path)

    parsed = parse_signoff_doc(signoff_text) if signoff_text else {
        "rows": [], "rows_by_num": {}, "counts": {}, "hardware_record": {}, "errors": ["no signoff doc"],
        "warnings": [], "gate_table_line": None,
    }
    report["signoff"] = {
        "counts": parsed["counts"],
        "gate_table_line": parsed["gate_table_line"],
        "gate_keys": [r["key"] for r in parsed["rows"]],
        "hardware_record_keys": list(parsed["hardware_record"].keys()),
    }
    truth_errors.extend(parsed["errors"])
    warnings.extend(parsed["warnings"])
    rows: list[dict[str, Any]] = parsed["rows"]

    # Verify run directory(s).
    run_cache: dict[str, dict[str, Any]] = {}
    default_run_info: dict[str, Any] | None = None
    default_run_path: Path | None = None
    if run_dir is not None:
        default_run_path = Path(run_dir).resolve()
        info = inspect_run_dir(default_run_path, root, python)
        run_cache[str(default_run_path)] = info
        default_run_info = info
        report["run_dir"] = info
        if not info["exists"]:
            truth_errors.append(f"--run-dir does not exist: {default_run_path}")
        elif not info["manifest_present"]:
            truth_errors.append(f"run directory has no evidence_manifest.json: {default_run_path}")

    def run_summary(info: dict[str, Any] | None) -> dict[str, Any] | None:
        if info is None:
            return None
        ev = info.get("evaluate") or {}
        return {
            "path": info.get("path"),
            "exists": info.get("exists"),
            "run_id": info.get("run_id"),
            "full_startup": info.get("full_startup"),
            "manifest_present": info.get("manifest_present"),
            "manifest_sha256": info.get("manifest_sha256"),
            "manifest_verify_ok": bool((info.get("manifest_verify") or {}).get("ok")),
            "manifest_verify_after_evaluate_ok": bool(
                (info.get("manifest_verify_after_evaluate") or {}).get("ok")
            ),
            "evaluate_returncode": ev.get("returncode"),
            "evaluate_overall": ev.get("overall"),
            "evaluate_summary": ev.get("summary"),
            "signoff_strict_returncode": (info.get("signoff_strict") or {}).get("returncode"),
            "errors": info.get("errors") or [],
        }

    gate_checks: list[dict[str, Any]] = []
    run_infos: list[dict[str, Any]] = []
    for row in rows:
        # Resolve per-row run dir (cell path first, then --run-dir default).
        row_run_path: Path | None = None
        row_run_info: dict[str, Any] | None = None
        doc_status = row["status"]
        if doc_status == "PASS":
            candidate = resolve_row_run_dir(row, root)
            if candidate is not None:
                key = str(candidate)
                if key not in run_cache:
                    run_cache[key] = inspect_run_dir(candidate, root, python)
                row_run_path = candidate
                row_run_info = run_cache[key]
            elif default_run_info is not None:
                row_run_path = default_run_path
                row_run_info = default_run_info
            if row_run_info is not None and row_run_info not in run_infos:
                run_infos.append(row_run_info)
        elif default_run_info is not None:
            row_run_path = default_run_path
            row_run_info = default_run_info

        evidence_status, evidence_detail = gate_evidence_status(row, row_run_info)
        reasons: list[str] = []
        result = ""
        if doc_status == "PASS":
            if row_run_info is None:
                result = "pass-claim-unverified"
                reasons.append(
                    "PASS claim has no verified evidence run (supply --run-dir or reference the run in the evidence cell)"
                )
            else:
                if row_run_info.get("errors"):
                    reasons.extend(row_run_info["errors"])
                status_ok = evidence_status == "pass"
                if not status_ok:
                    reasons.append(f"claim PASS but verified evidence is {evidence_status}: {evidence_detail}")
                ref_ok, ref_reason = cell_reference_ok(row, row_run_info, row_run_path)
                if not ref_ok:
                    reasons.append(ref_reason)
                if status_ok and ref_ok and not row_run_info.get("errors"):
                    result = "verified-pass"
                else:
                    result = "pass-claim-mismatch"
        elif doc_status == "PENDING":
            if row_run_info is None:
                result = "ok-pending"
                reasons.append("documented PENDING; no hardware run supplied")
            elif evidence_status == "pass":
                result = "pending-but-evidence-passes"
                reasons.append(f"doc says PENDING but verified evidence passes: {evidence_detail}")
            elif evidence_status == "fail":
                result = "pending-but-evidence-fails"
                reasons.append(f"doc says PENDING but verified evidence fails: {evidence_detail}")
            else:
                result = "ok-pending"
                reasons.append(evidence_detail)
        elif doc_status == "FAIL":
            cell = (row.get("verified_cell") or "").strip()
            documented = bool(cell and cell != "-")
            if row_run_info is not None and evidence_status == "pass":
                result = "fail-claim-contradicts-evidence"
                reasons.append(f"doc says FAIL but verified evidence passes: {evidence_detail}")
            elif documented:
                result = "fail-documented"
                reasons.append(f"documented FAIL: {strip_md(cell)[:160]}")
            else:
                result = "fail-undocumented"
                reasons.append("FAIL row has no reason in the evidence cell")
        else:
            result = "invalid-status"
            reasons.append(f"invalid status {row.get('status_note')!r}")

        is_truth_error = result in (
            "pass-claim-unverified",
            "pass-claim-mismatch",
            "pending-but-evidence-passes",
            "pending-but-evidence-fails",
            "fail-claim-contradicts-evidence",
            "fail-undocumented",
            "invalid-status",
        )
        if is_truth_error:
            truth_errors.append(f"gate {row['gate']} ({row['key']}): " + "; ".join(reasons))
        gate_check = {
            "gate": row["gate"],
            "key": row["key"],
            "doc_status": doc_status,
            "evidence_status": evidence_status,
            "evidence_detail": evidence_detail,
            "result": result,
            "is_truth_error": is_truth_error,
            "reasons": reasons,
            "verified_cell": row.get("verified_cell", ""),
            "run_dir": str(row_run_path) if row_run_path else "",
        }
        gate_checks.append(gate_check)
        row["_check"] = gate_check

    report["gates"] = gate_checks
    report["run_dirs"] = [run_summary(info) for info in ([default_run_info] if default_run_info else []) + [
        info for info in run_infos if info is not default_run_info
    ]]

    # Hardware record check when all 12 rows claim PASS.
    all_pass_claims = len(rows) == 12 and all(r["status"] == "PASS" for r in rows)
    hw_result: dict[str, Any] = {"checked": False, "ok": None, "reason": "not required until all 12 gates claim PASS"}
    if all_pass_claims:
        hw_run_info = default_run_info or (run_infos[0] if run_infos else None)
        hw_run_path = default_run_path if default_run_info is not None else (
            Path(hw_run_info["path"]) if hw_run_info and hw_run_info.get("path") else None
        )
        hw_result = check_hardware_record(parsed["hardware_record"], hw_run_info, hw_run_path)
        truth_errors.extend(hw_result["errors"])
    report["hardware_record"] = hw_result

    # Static marker coverage scan (never hardware evidence).
    if skip_marker_scan:
        marker_scan: dict[str, Any] = {"skipped": True}
    else:
        marker_scan = scan_markers(root, src_dir)
        report["marker_scan"] = {"skipped": False, "summary": {
            "files_scanned": marker_scan.get("files_scanned", 0),
            "files_scanned_probe": marker_scan.get("files_scanned_probe", 0),
            "all_full": marker_scan.get("all_full", False),
            "all_covered": marker_scan.get("all_covered", False),
            "missing_full": marker_scan.get("missing_full", []),
            "missing_prefix": marker_scan.get("missing_prefix", []),
            "probe_emits": marker_scan.get("probe_emits", {}),
            "error": marker_scan.get("error", ""),
        }}
        report["marker_requirements"] = marker_scan.get("requirements", [])
        if all_pass_claims and not marker_scan.get("all_covered"):
            truth_errors.append(
                "all 12 gates claim PASS but static runtime marker scan found no emitter for: "
                + ", ".join(marker_scan.get("missing_prefix") or [])
            )
        if require_markers and not marker_scan.get("all_covered"):
            truth_errors.append(
                "--require-markers: static runtime marker scan incomplete; missing: "
                + ", ".join(marker_scan.get("missing_prefix") or [])
            )

    # Doc consistency / stale text.
    doc_errors, advisories = doc_consistency_checks(signoff_text, device_text, rows, marker_scan)
    truth_errors.extend(doc_errors)
    report["advisories"] = advisories

    # Optional offline device selftest.
    if with_device_selftest:
        st = run_device_selftest(root, python)
        report["device_selftest"] = {
            "returncode": st["returncode"],
            "passed": st["passed"],
            "total": st["total"],
            "ok": st["ok"],
            "tail": st["tail"],
        }
        if not st["ok"]:
            truth_errors.append(
                f"scripts/ps4/device/selftest.py failed (rc={st['returncode']}, {st['passed']}/{st['total']} checks)"
            )
    else:
        report["device_selftest"] = {"skipped": True}

    # Verdict.
    doc_fail_rows = [r for r in rows if r["status"] == "FAIL"]
    verified_passes = sum(1 for g in gate_checks if g["result"] == "verified-pass")
    pending_rows = sum(1 for r in rows if r["status"] == "PENDING")
    if truth_errors:
        status, exit_code = "fail", 2
        summary = f"FAIL: {len(truth_errors)} truthfulness/verification error(s); release not signed off"
    elif doc_fail_rows:
        status, exit_code = "fail", 2
        summary = f"FAIL: {len(doc_fail_rows)} documented gate failure(s); release not signed off"
    elif all_pass_claims and verified_passes == 12:
        status, exit_code = "pass", 0
        summary = "PASS: all 12 gates verified PASS against evidence manifest + evaluator; hardware record complete"
    elif len(rows) == 12 and pending_rows > 0:
        status, exit_code = "pending", 3
        summary = (
            f"PENDING: {pending_rows} gate(s) documented PENDING, {verified_passes} verified PASS; "
            "truthful, not release-signed-off"
        )
    else:
        status, exit_code = "fail", 2
        summary = "FAIL: gate table incomplete or not all gates verified"
    if not truth_errors and not doc_fail_rows and pending_rows and not all_pass_claims:
        extra = []
        if marker_scan.get("skipped"):
            extra.append("static marker scan skipped")
        elif not marker_scan.get("all_covered"):
            extra.append(
                f"static marker scan missing {len(marker_scan.get('missing_prefix') or [])} runtime emitter(s): "
                + ", ".join(marker_scan.get("missing_prefix") or [])
            )
        if extra:
            summary += " [" + "; ".join(extra) + "]"

    report["verdict"] = {
        "status": status,
        "exit_code": exit_code,
        "release_ready": status == "pass",
        "release_signed_off": status == "pass",
        "summary": summary,
        "truth_error_count": len(truth_errors),
        "doc_counts": parsed["counts"],
        "verified_passes": verified_passes,
        "pending_rows": pending_rows,
        "doc_fail_rows": len(doc_fail_rows),
        "static_marker_all_full": bool(marker_scan.get("all_full")) if not marker_scan.get("skipped") else None,
        "static_marker_all_covered": bool(marker_scan.get("all_covered")) if not marker_scan.get("skipped") else None,
        "static_marker_missing": list(marker_scan.get("missing_prefix") or []) if not marker_scan.get("skipped") else [],
    }
    return report


# ---------------------------------------------------------------------------
# Markdown rendering
# ---------------------------------------------------------------------------
def render_markdown(report: dict[str, Any]) -> str:
    v = report["verdict"]
    lines = [
        "# Wave-5 PS4 release truth gate report",
        "",
        f"- Generated (UTC): {report['generated_utc']}",
        f"- Tree: `{report['tree'].get('head') or '(unknown)'}`"
        + (" (dirty working tree)" if report["tree"].get("dirty") else ""),
        f"- Sign-off doc: `{report['inputs']['signoff']}` (sha256 `{report['inputs'].get('signoff_sha256', '-')}`)",
        f"- Verdict: **{v['status'].upper()}** (exit {v['exit_code']}) - {v['summary']}",
        f"- Release ready: {'yes' if v['release_ready'] else 'no'} | verified PASS gates: {v['verified_passes']}/12 | "
        f"truth errors: {v['truth_error_count']}",
        "",
        "## 12-gate sign-off truth check",
        "",
        "| # | Gate | Doc status | Verified evidence | Result | Reasons |",
        "| ---: | --- | --- | --- | --- | --- |",
    ]
    for gate in report.get("gates", []):
        reasons = "; ".join(gate["reasons"]).replace("|", "\\|")
        lines.append(
            f"| {gate['gate']} | `{gate['key']}` | {gate['doc_status']} | {gate['evidence_status']} | "
            f"{gate['result']} | {reasons or '-'} |"
        )
    lines += ["", "## Verified run directory(s)", ""]
    run_dirs = report.get("run_dirs") or []
    if not run_dirs:
        lines.append("No evidence run directory supplied (truthfully PENDING; hardware evidence not verified).")
    else:
        lines += [
            "| Run dir | Run id | Manifest SHA-256 | Manifest verify | Evaluate | Signoff strict |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for rd in run_dirs:
            lines.append(
                f"| `{rd.get('path')}` | `{rd.get('run_id') or '-'}` | "
                f"`{rd.get('manifest_sha256') or '-'}` | "
                f"{'OK' if rd.get('manifest_verify_ok') and rd.get('manifest_verify_after_evaluate_ok') else 'FAILED/MISSING'} | "
                f"{str(rd.get('evaluate_overall') or '-').upper()} (rc {rd.get('evaluate_returncode')}) | "
                f"rc {rd.get('signoff_strict_returncode')} |"
            )
    hw = report.get("hardware_record") or {}
    if hw.get("checked"):
        lines += ["", "## Hardware release sign-off record", "", f"- OK: {'yes' if hw.get('ok') else 'no'}"]
        for chk in hw.get("checks", []):
            lines.append(f"- [{'x' if chk['ok'] else ' '}] {chk['check']}: {chk['reason']}")
    else:
        lines += ["", "## Hardware release sign-off record", "", f"Skipped: {hw.get('reason', 'not required')}."]
    ms = report.get("marker_scan") or {}
    lines += ["", "## Static device-marker coverage (source scan, NOT hardware evidence)", ""]
    if ms.get("skipped"):
        lines.append("Skipped.")
    else:
        summ = ms.get("summary") or {}
        lines.append(
            f"- runtime files scanned: {summ.get('files_scanned')} | probe files scanned: "
            f"{summ.get('files_scanned_probe')} | all full literals: {summ.get('all_full')} | "
            f"all covered: {summ.get('all_covered')}"
        )
        if summ.get("error"):
            lines.append(f"- error: {summ['error']}")
        if summ.get("missing_prefix"):
            lines.append("- no runtime emitter found: " + ", ".join(summ["missing_prefix"]))
        if summ.get("missing_full"):
            lines.append("- missing/partial full literals: " + ", ".join(summ["missing_full"]))
        probe_emits = summ.get("probe_emits") or {}
        if probe_emits:
            lines.append(
                "- standalone `dg_ps4_probe` emits (not the release runtime ELF): "
                + ", ".join(f"{k}={v}" for k, v in sorted(probe_emits.items()))
            )
        lines += ["", "| Requirement | Coverage | Locations |", "| --- | --- | --- |"]
        for req in report.get("marker_requirements", []):
            locs = ", ".join(f"`{loc}`" for loc in req.get("locations", [])[:3]) or "-"
            lines.append(f"| {req['name']} | {req['coverage']} | {locs} |")
    st = report.get("device_selftest") or {}
    lines += ["", "## Offline device workflow selftest", ""]
    if st.get("skipped"):
        lines.append("Skipped (use --with-device-selftest).")
    else:
        lines.append(
            f"- rc={st.get('returncode')} checks={st.get('passed')}/{st.get('total')} ok={st.get('ok')}"
        )
    lines += ["", "## Truthfulness errors", ""]
    if report.get("truth_errors"):
        lines += [f"- {e}" for e in report["truth_errors"]]
    else:
        lines.append("None.")
    lines += ["", "## Advisories", ""]
    if report.get("advisories"):
        lines += [f"- {a}" for a in report["advisories"]]
    else:
        lines.append("None.")
    warnings = report.get("warnings") or []
    if warnings:
        lines += ["", "## Warnings", ""] + [f"- {w}" for w in warnings]
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    default_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(
        description="Audit the 12-gate wave-5 PS4 release sign-off against verified device evidence."
    )
    parser.add_argument("--root", default=str(default_root), help="repository root")
    parser.add_argument(
        "--tree-label",
        help="optional label recorded as tree.root instead of the absolute --root path",
    )
    parser.add_argument("--signoff", help="release_signoff.md path (default docs/ps4/release_signoff.md)")
    parser.add_argument(
        "--device-testing", help="device_testing.md path (default docs/ps4/device_testing.md)"
    )
    parser.add_argument("--run-dir", help="verified evidence run directory (outside git) backing PASS rows")
    parser.add_argument("--src-dir", help="runtime source directory for the static marker scan (default src/)")
    parser.add_argument("--skip-marker-scan", action="store_true", help="skip the static src/ marker scan")
    parser.add_argument(
        "--require-markers",
        action="store_true",
        help="treat incomplete static marker coverage as a truth error",
    )
    parser.add_argument(
        "--with-device-selftest",
        action="store_true",
        help="also run scripts/ps4/device/selftest.py (expected 90/90)",
    )
    parser.add_argument("--json", action="store_true", help="print JSON report to stdout")
    parser.add_argument("--out", help="write JSON report to this path")
    parser.add_argument("--md", help="write markdown summary to this path")
    parser.add_argument("--quiet", action="store_true", help="suppress human summary on stdout")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"ERROR: root not found: {root}", file=sys.stderr)
        return 1
    try:
        report = evaluate_gate(
            root,
            signoff_path=Path(args.signoff) if args.signoff else None,
            device_testing_path=Path(args.device_testing) if args.device_testing else None,
            run_dir=Path(args.run_dir) if args.run_dir else None,
            src_dir=Path(args.src_dir) if args.src_dir else None,
            skip_marker_scan=args.skip_marker_scan,
            with_device_selftest=args.with_device_selftest,
            require_markers=args.require_markers,
            tree_label=args.tree_label,
        )
    except Exception as exc:  # pragma: no cover - defensive CLI guard
        print(f"ERROR: release truth gate failed internally: {exc}", file=sys.stderr)
        return 1
    payload = json.dumps(report, indent=2, sort_keys=False) + "\n"
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload, encoding="utf-8", newline="\n")
    if args.md:
        md_path = Path(args.md)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(render_markdown(report), encoding="utf-8", newline="\n")
    if args.json:
        print(payload, end="")
    elif not args.quiet:
        v = report["verdict"]
        print(f"RELEASE_TRUTH_GATE {v['status'].upper()} exit={v['exit_code']} {v['summary']}")
        for gate in report["gates"]:
            print(
                f"  gate {gate['gate']:>2} {gate['key']:<17} doc={gate['doc_status']:<7} "
                f"evidence={gate['evidence_status']:<10} result={gate['result']}"
            )
        for err in report["truth_errors"]:
            print(f"  ERROR: {err}")
        for adv in report["advisories"]:
            print(f"  ADVISORY: {adv}")
    return int(report["verdict"]["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
