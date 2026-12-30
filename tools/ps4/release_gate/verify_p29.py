#!/usr/bin/env python3
"""Independent p29 verifier (p85 S6 slice, agent-19).

Verifies task p29 "Device markers, telemetry and 12-gate signoff wiring"
against a candidate tree (default: the current checkout, or an arbitrary git
ref via --ref).  It never trusts report claims: it re-runs the offline device
harnesses, exercises the frozen evaluator contract with real negative cases,
checks the telemetry/device marker emitters in the source tree, and audits the
stale wave 1-4 documentation anchors from the p82 marker contract.

Status vocabulary:
  PASS     check satisfied by observed evidence in the candidate tree
  FAIL     a required p29 property is missing or contradicted by evidence
  PENDING  real but owned by another task (shared STALE items) - not a p29 FAIL
  SKIP     optional harness absent from the candidate tree (p82 not merged)
  BLOCKED  p29 deliverables have not landed in the candidate tree (no report)

Overall: BLOCKED (report missing / pre-p29 baseline) > FAIL > PASS_WITH_PENDING > PASS.
Exit codes: 0 PASS/PASS_WITH_PENDING, 1 FAIL, 2 usage/IO error, 3 BLOCKED.

Standard library only.  This script is read-only with respect to the verified
tree; temporary worktrees/run directories live under the OS temp directory.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA = "dgps4.p29_verify/1"
TASK = "p29"
VERIFIER = "agent-19 (p85 S6)"
REPORT_REL = "reports/tasks/p29.md"
MIN_REPORT_BYTES = 900
REQUIRED_HEADINGS = (
    "## Summary",
    "## Findings",
    "## Changes",
    "## Verification",
    "## Handoff / Next steps",
)
UNCHECKED_RE = re.compile(r"(?m)^\s*-\s*\[ \]\s+")
REPORT_TOPICS = (
    "ui_2d",
    "video",
    "saves",
    "console_commands",
    "cleanup",
    "MEMORY_TOTAL",
    "fatal",
    "selftest",
)

SOURCE_SUFFIXES = (".cpp", ".h", ".hpp", ".cc", ".cxx")

# Files in src/ that are host-only tools/tests or fakes; they cannot be cited
# as proof that the PS4 ELF/runtime emits a device marker.
EXCLUDED_SOURCE_TOKENS = (
    "src/host/",
    "src/ui/demo/",
    "src/ui/tests/",
    "src/probe/probe_main.cpp",
    "src/probe/ps4_probe_host_fakes",
    "src/gameplay/main_game_trace_main.cpp",
    "src/bootslice/boot_slice_main.cpp",
    "src/loc_ui/audit_main.cpp",
    "src/video/host_sources",
    "src/core/headless_host",
    "src/slice/slice_main.cpp",
    "src/replay/src/cli_main.cpp",
    "src/replay/src/regression_main.cpp",
)

# Stale wave 1-4 documentation anchors from the p82 marker contract
# (analysis/ps4/device_markers.json stale_wave1_4).  Each entry is
# (id, repo-relative file, regex matching the stale text, owner tags).
STALE_ITEMS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "STALE-01",
        "file": "docs/ps4/device_testing.md",
        "owners": ["p29"],
        "regex": r"`drunken_goddess`\s+emits\s+3\s+milestones",
        "expected": "PS4 ELF emits all six milestones via RuntimeFacade; host src/main.cpp stays 3-milestone skeleton",
    },
    {
        "id": "STALE-02",
        "file": "docs/architecture/telemetry.md",
        "owners": ["p29"],
        "regex": r"`drunken_goddess`\s+still\s+emits[\s\S]{0,160}?loads\s+no\s+game\s+content\s+yet",
        "expected": "distinguish host skeleton (src/main.cpp) from PS4 entry (six milestones)",
    },
    {
        "id": "STALE-03",
        "file": "docs/ps4/device_testing.md",
        "owners": ["p29"],
        "regex": r"\*\*PENDING\*\*:\s*device\s+UI\s+harness/wiring\s*\+\s*marker/capture",
        "expected": "document dg_ps4_ui2d and the ui2d:/ui_2d: namespace fix",
    },
    {
        "id": "STALE-04",
        "file": "docs/ps4/device_testing.md",
        "owners": ["p29"],
        "regex": r"Video\s*\(FFmpeg[^\n]*\*\*PENDING\*\*:\s*section\s*7\s+checklist\s+in\s+`video_backend\.md`",
        "expected": "document canonical video: emitters and capture requirement",
    },
    {
        "id": "STALE-05",
        "file": "docs/ps4/device_testing.md",
        "owners": ["p29"],
        "regex": r"run\s+`dg_telemetry_demo\s+--fatal\s+--out",
        "expected": "use the PS4 ELF fatal path and logs/fatal_injection.log",
    },
    {
        "id": "STALE-06",
        "file": "docs/ps4/device_testing.md",
        "owners": ["p27", "p28", "p29"],
        "regex": r"Proposed\s+fallback\s+save\s+roots\s+`/data/DGR-PS4`",
        "expected": "settle one canonical PS4 save root and document the save/save quirk",
    },
    {
        "id": "STALE-07",
        "file": "docs/ps4/device_run_checklist.md",
        "owners": ["p29"],
        "regex": r"\|\s*`/data/DGR-PS4`\s*/\s*`/data/drunken-goddess-reflux`\s*/\s*`\$DG_SAVE_DIR`",
        "expected": "update checklist to the canonical save root",
    },
    {
        "id": "STALE-08",
        "file": "docs/ps4/device_testing.md",
        "owners": ["p29"],
        "regex": r"builds\s+the\s+clean-room\s+runtime",
        "expected": "wave-5 real faithful port wording",
    },
    {
        "id": "STALE-09",
        "file": "docs/ps4/release_signoff.md",
        "owners": ["p29"],
        "regex": r"\(fresh\s+clean-room\s+PS4\s+port\)",
        "expected": "retitle to wave-5 real faithful port",
    },
    {
        "id": "STALE-10",
        "file": "docs/ps4/release_signoff.md",
        "owners": ["p29"],
        "regex": r"what\s+the\s+current\s+runtime\s+skeleton\s+in\s+`src/main\.cpp`\s+emits",
        "expected": "reference src/ps4_app/ps4_entry.cpp and --full-startup",
    },
    {
        "id": "STALE-11",
        "file": "docs/ps4/release_signoff.md",
        "owners": ["p29"],
        "regex": r"skeleton\s+or\s+full-startup\s+profile\s+as\s+planned",
        "expected": "--full-startup is required for release sign-off; skeleton is bring-up only",
    },
    {
        "id": "STALE-12",
        "file": "docs/ps4/runtime_entry.md",
        "owners": ["p28", "p29"],
        "regex": r"\(`Software`\s+1280x720\s+default",
        "expected": "p28 replaces the shell; docs describe the real GNM runtime flow",
    },
    {
        "id": "STALE-13",
        "file": "docs/ps4/runtime_constraints.md",
        "owners": ["p29"],
        "regex": r"Target:\s*clean-room\s+PS4\s+port|original\s+Windows\s+UE\s+5\.5\.x\s+build",
        "expected": "original UE 5.8 shipping build, faithful reconstruction",
    },
    {
        "id": "STALE-14",
        "file": "docs/ps4/device_testing.md",
        "owners": ["p29"],
        "regex": r"until\s+then\s+a\s+full-profile\s+run\s+is\s+expected\s+to\s+fail\s+boot\s+with\s+missing\s+milestones",
        "expected": "PS4 entry emits all six milestones; caps remain [ASSUMED] pending console timing",
    },
    {
        "id": "STALE-15",
        "file": "scripts/ps4/device/device_run.py",
        "owners": ["p29"],
        "regex": r"UI\s+2D,\s*audio,\s*video,\s*pad,\s*saves\s+markers\s+recorded\s+\(pending\s+harness\s+wiring\)",
        "expected": "list exact canonical markers per subsystem",
    },
    {
        "id": "STALE-16",
        "file": "scripts/ps4/device/device_run.py",
        "owners": ["p29", "p30", "p31"],
        "regex": r'DEFAULT_TITLE_ID\s*=\s*"DGOD00001"',
        "expected": "confirm title/content IDs and staging with p30 artifacts",
    },
)

# Frozen evaluator contract patterns that must remain present in
# scripts/ps4/device/device_run.py (p82 froze the evaluator; p29 consumes it).
EVALUATOR_CONTRACT_LITERALS: Tuple[str, ...] = (
    r"first-light:\s*RESULT PASS",
    r"first-light:\s*frame \d+ presented .*rejected=0",
    r"first-light:\s*RESULT FAIL",
    r"ui_2d:\s*RESULT PASS",
    r"ui_2d:\s*RESULT FAIL",
    r"ui_2d:.*failed",
    r"video:\s*RESULT PASS",
    r"video:\s*RESULT FAIL",
    r"video:.*failed",
    r"pad:\s*RESULT PASS",
    r"pad:\s*RESULT FAIL",
    r"pad:.*failed",
    r"saves?:\s*RESULT PASS",
    r"saves?:\s*RESULT FAIL",
    r"saves?:.*failed",
    r"console_commands:\s*RESULT PASS",
    r"console_commands:\s*RESULT FAIL",
    r"console_commands:.*failed",
    r"cleanup:\s*RESULT PASS",
    r"cleanup:\s*RESULT FAIL",
    r"cleanup:.*failed",
    'required_tokens = ["open=true", "running=true", "sampleRate=48000", "channels=2", "deviceErrors=0"]',
    r"deviceErrors=(?!0(?![0-9]))\d+",
)

AUDIO_TOKENS = ("open=true", "running=true", "sampleRate=48000", "channels=2", "deviceErrors=0")


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run_cmd(
    cmd: Sequence[str],
    cwd: Path,
    *,
    timeout: int = 300,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    full_env = os.environ.copy()
    full_env["PYTHONIOENCODING"] = "utf-8"
    if env:
        full_env.update(env)
    start = time.perf_counter()
    try:
        proc = subprocess.run(
            [str(c) for c in cmd],
            cwd=str(cwd),
            env=full_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
        return {
            "rc": proc.returncode,
            "output": proc.stdout or "",
            "elapsed": round(time.perf_counter() - start, 3),
            "timeout": False,
        }
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout if isinstance(exc.stdout, str) else ""
        return {
            "rc": 124,
            "output": out + f"\nTIMEOUT after {timeout}s",
            "elapsed": round(time.perf_counter() - start, 3),
            "timeout": True,
        }
    except OSError as exc:
        return {
            "rc": 127,
            "output": f"failed to launch {cmd[0]}: {exc}",
            "elapsed": round(time.perf_counter() - start, 3),
            "timeout": False,
        }


def git_out(root: Path, args: Sequence[str]) -> Tuple[int, str]:
    proc = subprocess.run(
        ["git", "-C", str(root)] + list(args),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return proc.returncode, (proc.stdout or "").strip()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def tail(text: str, lines: int = 8) -> str:
    rows = [r for r in text.splitlines() if r.strip()]
    return "\n".join(rows[-lines:])


def clip(text: str, limit: int = 240) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


def iter_matches(text: str, pattern: str, flags: int = 0) -> List[Dict[str, Any]]:
    rx = re.compile(pattern, flags)
    out: List[Dict[str, Any]] = []
    for match in rx.finditer(text):
        line_no = text.count("\n", 0, match.start()) + 1
        line = text.splitlines()[line_no - 1] if text.splitlines() else ""
        out.append({"line": line_no, "text": line.strip()[:240]})
    return out


# ---------------------------------------------------------------------------
# Git metadata / report
# ---------------------------------------------------------------------------


def git_metadata(root: Path, requested_ref: Optional[str] = None, resolved_ref: Optional[str] = None) -> Dict[str, Any]:
    meta: Dict[str, Any] = {
        "requested_ref": requested_ref,
        "resolved_ref": resolved_ref,
        "head_sha": None,
        "branch": None,
        "commits_ahead_of_origin_main": None,
        "changed_files_vs_origin_main": None,
        "available": False,
    }
    rc, out = git_out(root, ["rev-parse", "HEAD"])
    if rc != 0 or not out:
        return meta
    meta["available"] = True
    meta["head_sha"] = out
    rc, branch = git_out(root, ["rev-parse", "--abbrev-ref", "HEAD"])
    meta["branch"] = branch if rc == 0 else None
    rc, cnt = git_out(root, ["rev-list", "--count", "origin/main..HEAD"])
    if rc == 0 and cnt.isdigit():
        meta["commits_ahead_of_origin_main"] = int(cnt)
        rc, names = git_out(root, ["diff", "--name-only", "origin/main...HEAD"])
        if rc == 0:
            meta["changed_files_vs_origin_main"] = [n for n in names.splitlines() if n]
    return meta


def check_p29_report(root: Path) -> Dict[str, Any]:
    path = root / REPORT_REL
    result: Dict[str, Any] = {
        "id": "p29_report",
        "title": "p29 task report deliverable exists and is well formed",
        "status": "BLOCKED",
        "path": REPORT_REL,
        "detail": "",
    }
    if not path.is_file():
        result["detail"] = (
            f"{REPORT_REL} is missing in the verified tree: p29 branch has not landed "
            "(or has not delivered its task report)."
        )
        return result
    raw = path.read_bytes()
    result["bytes"] = len(raw)
    problems: List[str] = []
    if len(raw) < MIN_REPORT_BYTES:
        problems.append(f"report too small: {len(raw)} bytes < {MIN_REPORT_BYTES}")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        problems.append(f"report is not valid UTF-8: {exc}")
        text = ""
    missing_headings = [
        heading for heading in REQUIRED_HEADINGS
        if re.search(rf"(?m)^{re.escape(heading)}\s*$", text) is None
    ]
    if missing_headings:
        problems.append("missing required headings: " + ", ".join(missing_headings))
    if UNCHECKED_RE.search(text):
        problems.append("report contains unchecked '- [ ]' items")
    lowered = text.lower()
    missing_topics = [topic for topic in REPORT_TOPICS if topic.lower() not in lowered]
    result["missing_topics"] = missing_topics
    if problems:
        result["status"] = "FAIL"
        result["problems"] = problems
        result["detail"] = "; ".join(problems)
    else:
        result["status"] = "PASS"
        result["detail"] = (
            f"{REPORT_REL} ({len(raw)} bytes) has all required headings, no unchecked boxes"
            + (f"; topics not mentioned: {', '.join(missing_topics)}" if missing_topics else "")
        )
    return result


# ---------------------------------------------------------------------------
# Offline selftests
# ---------------------------------------------------------------------------


SELFTEST_SPECS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "device_selftest",
        "path": "scripts/ps4/device/selftest.py",
        "args": [],
        "regex": r"SELFTEST\s+(\d+)/(\d+)\s+checks passed",
        "required": True,
    },
    {
        "id": "marker_selftest",
        "path": "scripts/ps4/device/marker_selftest.py",
        "args": [],
        "regex": r"MARKER-SELFTEST\s+(\d+)/(\d+)\s+checks passed",
        "required": False,
    },
    {
        "id": "device_markers_validate_spec",
        "path": "scripts/ps4/device/device_markers.py",
        "args": ["validate-spec"],
        "regex": r"VALIDATE-SPEC OK passed=(\d+) failed=(\d+)",
        "required": False,
    },
    {
        "id": "probe_run_selftest",
        "path": "scripts/ps4/device/probe_run.py",
        "args": ["selftest"],
        "regex": r"probe_run selftest:\s+(\d+)/(\d+)\s+checks passed",
        "required": False,
    },
)


def check_selftests(root: Path, *, timeout: int = 300) -> Dict[str, Any]:
    entries: List[Dict[str, Any]] = []
    fails = 0
    passes = 0
    for spec in SELFTEST_SPECS:
        script = root / spec["path"]
        entry: Dict[str, Any] = {
            "id": spec["id"],
            "script": spec["path"],
            "required": spec["required"],
        }
        if not script.is_file():
            entry["status"] = "SKIP" if not spec["required"] else "FAIL"
            entry["detail"] = "script absent from tree" + ("" if spec["required"] else " (p82 not merged)")
            entries.append(entry)
            if entry["status"] == "FAIL":
                fails += 1
            continue
        run = run_cmd([sys.executable, spec["path"]] + spec["args"], root, timeout=timeout)
        output = run["output"]
        entry["rc"] = run["rc"]
        entry["elapsed_s"] = run["elapsed"]
        match = re.search(spec["regex"], output)
        entry["summary"] = match.group(0).strip() if match else tail(output, 3)
        entry["output_tail"] = tail(output, 6)
        if run["rc"] == 0 and match:
            groups = [int(g) for g in match.groups()]
            if spec["id"] == "device_markers_validate_spec":
                passed, failed = groups
                ok = failed == 0 and passed > 0
                entry["passed"] = passed
                entry["failed"] = failed
            else:
                passed, total = groups
                ok = total > 0 and passed == total
                entry["passed"] = passed
                entry["total"] = total
            entry["status"] = "PASS" if ok else "FAIL"
        else:
            entry["status"] = "FAIL"
        if entry["status"] == "PASS":
            passes += 1
        elif entry["status"] == "FAIL":
            fails += 1
        entries.append(entry)
    status = "FAIL" if fails else "PASS"
    return {
        "id": "selftests",
        "title": "Offline device/marker/telemetry selftests pass",
        "status": status,
        "passed": passes,
        "failed": fails,
        "entries": entries,
        "detail": f"{passes} passed, {fails} failed, {len(entries) - passes - fails} skipped",
    }


# ---------------------------------------------------------------------------
# Evaluator truth / negative controls
# ---------------------------------------------------------------------------


def _parse_json_output(output: str) -> Optional[Dict[str, Any]]:
    text = output.strip()
    if not text:
        return None
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            try:
                parsed = json.loads(text[start:end + 1])
                return parsed if isinstance(parsed, dict) else None
            except json.JSONDecodeError:
                return None
        return None


def check_evaluator_truth(root: Path, *, timeout: int = 180) -> Dict[str, Any]:
    device_run = root / "scripts/ps4/device/device_run.py"
    evidence_manifest = root / "scripts/ps4/device/evidence_manifest.py"
    device_markers = root / "scripts/ps4/device/device_markers.py"
    cases: List[Dict[str, Any]] = []

    def add_case(cid: str, ok: bool, expected: str, actual: str, extra: Optional[Dict[str, Any]] = None) -> None:
        case = {"id": cid, "status": "PASS" if ok else "FAIL", "expected": expected, "actual": actual}
        if extra:
            case.update(extra)
        cases.append(case)

    if not device_run.is_file() or not evidence_manifest.is_file():
        return {
            "id": "evaluator_truth",
            "title": "Frozen device evaluator honest pending/fail/tamper semantics",
            "status": "FAIL",
            "cases": cases,
            "detail": "scripts/ps4/device/device_run.py or evidence_manifest.py missing",
        }

    with tempfile.TemporaryDirectory(prefix="dgps4-p29-verify-") as tmp_name:
        tmp = Path(tmp_name)
        empty = tmp / "empty_run"
        empty.mkdir()

        # 1. Empty run directory => pending (exit 3), 0 pass / 10 pending.
        run = run_cmd(
            [sys.executable, "scripts/ps4/device/device_run.py", "evaluate", str(empty),
             "--full-startup", "--strict-frames", "--json"],
            root, timeout=timeout,
        )
        parsed = _parse_json_output(run["output"])
        ok = (
            run["rc"] == 3 and parsed is not None and parsed.get("overall") == "pending"
            and parsed.get("summary", {}).get("pass") == 0
            and parsed.get("summary", {}).get("pending") == 10
            and parsed.get("manifest", {}).get("status") == "missing"
        )
        actual = f"rc={run['rc']} overall={parsed.get('overall') if parsed else None} summary={parsed.get('summary') if parsed else None}"
        add_case("empty_run_is_pending_exit3", ok, "rc=3 overall=pending pass=0 pending=10 manifest=missing", actual)

        # 2. --require-manifest on an empty run fails closed (exit 2, overall fail).
        run = run_cmd(
            [sys.executable, "scripts/ps4/device/device_run.py", "evaluate", str(empty),
             "--full-startup", "--strict-frames", "--require-manifest", "--json"],
            root, timeout=timeout,
        )
        parsed = _parse_json_output(run["output"])
        ok = run["rc"] == 2 and parsed is not None and parsed.get("overall") == "fail"
        actual = f"rc={run['rc']} overall={parsed.get('overall') if parsed else None} manifest={parsed.get('manifest', {}).get('status') if parsed else None}"
        add_case("require_manifest_missing_fails_exit2", ok, "rc=2 overall=fail", actual)

        # 3. signoff --strict on a freshly evaluated pending run exits 3 and writes PENDING.
        signoff_run = tmp / "signoff_run"
        signoff_run.mkdir()
        run_cmd(
            [sys.executable, "scripts/ps4/device/device_run.py", "evaluate", str(signoff_run),
             "--full-startup", "--strict-frames", "--json"],
            root, timeout=timeout,
        )
        signoff_md = tmp / "signoff.md"
        run = run_cmd(
            [sys.executable, "scripts/ps4/device/device_run.py", "signoff", str(signoff_run),
             "--strict", "--out", str(signoff_md)],
            root, timeout=timeout,
        )
        signoff_text = read_text(signoff_md) if signoff_md.is_file() else ""
        ok = run["rc"] == 3 and "PENDING" in (run["output"] + signoff_text)
        actual = f"rc={run['rc']} pending_in_output={'PENDING' in (run['output'] + signoff_text)}"
        add_case("signoff_strict_pending_exit3", ok, "rc=3 PENDING in output", actual)

        # 4. evidence_manifest create -> verify ok -> tamper -> verify exit 2.
        run_dir = tmp / "manifest_run"
        logs = run_dir / "logs"
        logs.mkdir(parents=True)
        (logs / "a.txt").write_text("hello p29\n", encoding="utf-8")
        create = run_cmd(
            [sys.executable, "scripts/ps4/device/evidence_manifest.py", str(run_dir),
             "--run-id", "p85-a19-selftest", "--note", "negative control"],
            root, timeout=timeout,
        )
        verify = run_cmd(
            [sys.executable, "scripts/ps4/device/evidence_manifest.py", str(run_dir), "--verify", "--json"],
            root, timeout=timeout,
        )
        verify_json = _parse_json_output(verify["output"])
        ok_before = verify["rc"] == 0 and bool(verify_json and verify_json.get("ok") is True and verify_json.get("checked", 0) >= 1)
        with (logs / "a.txt").open("a", encoding="utf-8") as handle:
            handle.write("tampered\n")
        tamper = run_cmd(
            [sys.executable, "scripts/ps4/device/evidence_manifest.py", str(run_dir), "--verify", "--json"],
            root, timeout=timeout,
        )
        tamper_json = _parse_json_output(tamper["output"])
        ok_tamper = (
            tamper["rc"] == 2 and bool(tamper_json and tamper_json.get("ok") is False
                                       and len(tamper_json.get("mismatched", [])) == 1)
        )
        ok = create["rc"] == 0 and ok_before and ok_tamper
        actual = (
            f"create_rc={create['rc']} verify_rc={verify['rc']} verify_ok={verify_json.get('ok') if verify_json else None} "
            f"tamper_rc={tamper['rc']} tamper_ok={tamper_json.get('ok') if tamper_json else None} "
            f"mismatched={len(tamper_json.get('mismatched', [])) if tamper_json else None}"
        )
        add_case("evidence_manifest_roundtrip_and_tamper", ok,
                 "create rc=0; verify rc=0 ok=true; tamper rc=2 ok=false mismatched=1", actual)

        # 5. Optional p82 synthetic fixture: canonical marker stream evaluates PASS.
        if device_markers.is_file():
            synth = tmp / "synth_run"
            emit = run_cmd(
                [sys.executable, "scripts/ps4/device/device_markers.py", "emit", "--out", str(synth)],
                root, timeout=timeout,
            )
            if emit["rc"] == 0 and synth.is_dir():
                evaluate = run_cmd(
                    [sys.executable, "scripts/ps4/device/device_run.py", "evaluate", str(synth),
                     "--full-startup", "--strict-frames", "--require-manifest", "--json"],
                    root, timeout=timeout,
                )
                parsed = _parse_json_output(evaluate["output"])
                ok = (
                    evaluate["rc"] == 0 and parsed is not None and parsed.get("overall") == "pass"
                    and parsed.get("summary", {}).get("pass") == 10
                    and parsed.get("summary", {}).get("fail") == 0
                )
                actual = f"rc={evaluate['rc']} overall={parsed.get('overall') if parsed else None} summary={parsed.get('summary') if parsed else None}"
                add_case("p82_synthetic_markers_evaluate_pass", ok,
                         "rc=0 overall=pass pass=10 fail=0 (synthetic fixture, not hardware evidence)", actual)
            else:
                add_case("p82_synthetic_markers_evaluate_pass", False,
                         "device_markers.py emit rc=0", f"rc={emit['rc']} {tail(emit['output'], 2)}")
        else:
            cases.append({
                "id": "p82_synthetic_markers_evaluate_pass",
                "status": "SKIP",
                "expected": "device_markers.py present (p82 merged) and synthetic run evaluates pass",
                "actual": "scripts/ps4/device/device_markers.py absent from candidate tree",
            })

    failed = [c for c in cases if c["status"] == "FAIL"]
    passed = [c for c in cases if c["status"] == "PASS"]
    skipped = [c for c in cases if c["status"] == "SKIP"]
    return {
        "id": "evaluator_truth",
        "title": "Frozen device evaluator honest pending/fail/tamper semantics",
        "status": "FAIL" if failed else "PASS",
        "passed": len(passed),
        "failed": len(failed),
        "skipped": len(skipped),
        "cases": cases,
        "detail": f"{len(passed)} passed, {len(failed)} failed, {len(skipped)} skipped",
    }


# ---------------------------------------------------------------------------
# Static emitter contract
# ---------------------------------------------------------------------------


def load_sources(root: Path) -> List[Dict[str, Any]]:
    src = root / "src"
    sources: List[Dict[str, Any]] = []
    if not src.is_dir():
        return sources
    for dirpath, dirnames, filenames in os.walk(src):
        dirnames.sort()
        for name in sorted(filenames):
            if not name.endswith(SOURCE_SUFFIXES):
                continue
            path = Path(dirpath) / name
            rel = path.relative_to(root).as_posix()
            if any(tok in rel for tok in EXCLUDED_SOURCE_TOKENS):
                continue
            text = read_text(path)
            code_lines = []
            for idx, line in enumerate(text.splitlines(), 1):
                stripped = line.strip()
                if stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*"):
                    continue
                code_lines.append((idx, line))
            sources.append({"rel": rel, "text": text, "code_lines": code_lines})
    return sources


def _code_line_hits(
    sources: Sequence[Dict[str, Any]],
    regex: str,
    *,
    flags: int = 0,
    path_prefix: Optional[str] = None,
) -> List[Dict[str, Any]]:
    rx = re.compile(regex, flags)
    hits: List[Dict[str, Any]] = []
    for src in sources:
        if path_prefix and not src["rel"].startswith(path_prefix):
            continue
        for line_no, line in src["code_lines"]:
            if rx.search(line):
                hits.append({"file": src["rel"], "line": line_no, "text": line.strip()[:220]})
    return hits


def _dynamic_marker_hits(
    sources: Sequence[Dict[str, Any]],
    namespace_pattern: str,
    *,
    exclude_substring: Optional[str] = None,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Find lines that emit a namespace marker, including dynamic format lines.

    The namespace must be followed by whitespace after the colon (`ui_2d: `),
    which rejects C++ scope qualifiers such as `dg::save::`.  A bounded window
    of following code lines (max 6) is joined so multi-line stream expressions
    and ternary PASS/failed literals are attributed to the marker line.
    """
    pass_hits: List[Dict[str, Any]] = []
    fail_hits: List[Dict[str, Any]] = []
    # A marker is a string literal starting with the namespace (`"save: ..."`),
    # never a substring like `"system save: "` or a C++ scope `dg::save::`.
    ns_rx = re.compile(r'(?:^|")\s*' + namespace_pattern + r":\s")
    for src in sources:
        if exclude_substring and exclude_substring in src["rel"]:
            continue
        lines = src["code_lines"]
        for idx, (line_no, line) in enumerate(lines):
            if exclude_substring and exclude_substring in line:
                continue
            if not ns_rx.search(line):
                continue
            window_rows = [line]
            for nxt_line_no, nxt_line in lines[idx + 1: idx + 7]:
                window_rows.append(nxt_line)
            window = "\n".join(window_rows)
            text = line.strip()[:220]
            if "RESULT" in window and re.search(r"\bPASS\b", window):
                pass_hits.append({"file": src["rel"], "line": line_no, "text": text})
            if ("RESULT" in window and re.search(r"\bFAIL\b", window)) or re.search(r"\bfailed\b", window, re.IGNORECASE):
                fail_hits.append({"file": src["rel"], "line": line_no, "text": text})
    return pass_hits, fail_hits


def _emitter_requirement(
    req_id: str,
    gate: Any,
    title: str,
    pass_hits: List[Dict[str, Any]],
    fail_hits: Optional[List[Dict[str, Any]]],
    *,
    notes: Optional[List[str]] = None,
    require_fail_marker: bool = True,
) -> Dict[str, Any]:
    problems: List[str] = []
    if not pass_hits:
        problems.append("pass marker not found in source emitters")
    if require_fail_marker and fail_hits is not None and not fail_hits:
        problems.append("failure marker not found in source emitters")
    status = "PASS" if not problems else "FAIL"
    detail = "pass_emitter=" + (pass_hits[0]["file"] if pass_hits else "none")
    if fail_hits:
        detail += "; fail_emitter=" + fail_hits[0]["file"]
    if problems:
        detail += "; " + "; ".join(problems)
    result: Dict[str, Any] = {
        "id": req_id,
        "gate": gate,
        "title": title,
        "status": status,
        "detail": detail,
        "pass_hits": pass_hits[:4],
        "fail_hits": (fail_hits or [])[:4],
    }
    if notes:
        result["notes"] = notes
    return result


def check_emitters(root: Path) -> Dict[str, Any]:
    sources = load_sources(root)
    if not sources:
        return {
            "id": "emitter_contract",
            "title": "Device marker emitters exist for every gate in PS4-reachable sources",
            "status": "FAIL",
            "requirements": [],
            "detail": "src/ source tree missing or empty",
        }
    by_rel = {src["rel"]: src["text"] for src in sources}
    requirements: List[Dict[str, Any]] = []

    # --- gate 1 boot: six milestones from the PS4 entry (host main is skeleton)
    boot_problems: List[str] = []
    facade = by_rel.get("src/ps4_app/runtime_facade.cpp", "")
    entry = by_rel.get("src/ps4_app/ps4_entry.cpp", "")
    for milestone in ("PlatformReady", "PackageReady", "TitleReady", "InteractiveReady", "StartupComplete"):
        if f"StartupMilestone::{milestone}" not in facade and f"StartupMilestone::{milestone}" not in entry:
            boot_problems.append(f"missing StartupMilestone::{milestone}")
    if "StartupMilestone::ProcessStart" not in entry:
        boot_problems.append("ps4_entry.cpp does not emit StartupMilestone::ProcessStart")
    if "setMilestoneSink" not in entry or "milestone(" not in entry:
        boot_problems.append("ps4_entry.cpp does not wire RuntimeFacade milestone sink into telemetry")
    requirements.append({
        "id": "boot_six_milestones",
        "gate": 1,
        "title": "PS4 entry emits all six startup milestones via RuntimeFacade -> telemetry",
        "status": "PASS" if not boot_problems else "FAIL",
        "detail": "six milestones wired" if not boot_problems else "; ".join(boot_problems),
        "problems": boot_problems,
    })

    # --- gate 2 gnm_firstlight: canonical first-light markers
    fl_pass = _code_line_hits(sources, r"first-light:\s*RESULT PASS")
    fl_fail = _code_line_hits(sources, r"first-light:.*(?:RESULT FAIL|failed)")
    fl_frame = _code_line_hits(sources, r"first-light:\s*frame\s+%?[du].*presented")
    fl_ok = bool(fl_pass and fl_fail and fl_frame)
    requirements.append({
        "id": "gnm_firstlight_markers",
        "gate": 2,
        "title": "dg_ps4_firstlight emits RESULT PASS/FAIL + frame presented line",
        "status": "PASS" if fl_ok else "FAIL",
        "detail": (
            f"pass={fl_pass[0]['file'] if fl_pass else 'none'}; "
            f"fail={fl_fail[0]['file'] if fl_fail else 'none'}; "
            f"frame_line={'yes' if fl_frame else 'no'}"
        ),
        "pass_hits": fl_pass[:3],
        "fail_hits": fl_fail[:3],
    })

    # --- gate 3 ui_2d: canonical ui_2d: namespace (old ui2d: is a mismatch)
    ui_pass, ui_fail = _dynamic_marker_hits(sources, r"(?<![A-Za-z0-9_])ui_2d")
    old_ui = _code_line_hits(sources, r"(?<![A-Za-z0-9_])ui2d:")
    notes = []
    if old_ui:
        notes.append(
            "legacy 'ui2d: RESULT' still present in " + ", ".join(sorted({h['file'] for h in old_ui}))
        )
    requirements.append(_emitter_requirement(
        "ui_2d_canonical_markers", 3, "Canonical ui_2d: RESULT PASS/FAIL emitters exist (not just ui2d:)",
        ui_pass, ui_fail, notes=notes,
    ))

    # --- gate 4 audio: all five canonical keys in one emitter source
    audio_files: List[Dict[str, Any]] = []
    for src in sources:
        missing = [tok for tok in AUDIO_TOKENS if tok not in src["text"]]
        if not missing:
            # require the keys near an audio marker / line, not unrelated coincidence
            if re.search(r"audio:\s|audio\\?\"|\"audio\"|audio_ok|audioStatus|deviceErrors=", src["text"]):
                hits = _code_line_hits([src], r"deviceErrors=0|open=true|sampleRate=48000")
                audio_files.append({"file": src["rel"], "hits": hits[:3]})
    audio_in_ps4_app = [a for a in audio_files if a["file"].startswith("src/ps4_app/")]
    audio_pass = bool(audio_files)
    audio_notes = []
    if audio_files and not audio_in_ps4_app:
        audio_notes.append(
            "canonical audio keys exist only outside src/ps4_app (probe emitter): "
            + ", ".join(a["file"] for a in audio_files)
            + "; main runtime entry must either emit the keys or the runbook must ingest genuine probe output"
        )
    audio_result: Dict[str, Any] = {
        "id": "audio_canonical_keys",
        "gate": 4,
        "title": "Canonical audio key line (open/running/sampleRate/channels/deviceErrors) emitted by a PS4 emitter",
        "status": "PASS" if audio_pass else "FAIL",
        "detail": (
            "emitters=" + ", ".join(a["file"] for a in audio_files)
            if audio_files else "no source file contains all five canonical audio keys"
        ),
        "emitters": audio_files[:4],
    }
    if audio_notes:
        audio_result["notes"] = audio_notes
    requirements.append(audio_result)

    # --- gates 5/6/7/9/10 marker gates
    for req_id, gate, title, ns_pattern, old_ns in (
        ("video_canonical_markers", 5, "Canonical video: RESULT PASS/FAIL emitters exist", r"(?<![A-Za-z0-9_-])video", r"video-smoke:"),
        ("pad_canonical_markers", 6, "Canonical pad: RESULT PASS/FAIL emitters exist", r"(?<![A-Za-z0-9_])pad", None),
        ("saves_canonical_markers", 7, "Canonical save(s): RESULT PASS/FAIL emitters exist", r"(?<![A-Za-z0-9_])saves?", None),
        ("console_commands_canonical_markers", 9, "Canonical console_commands: RESULT PASS/FAIL emitters exist", r"(?<![A-Za-z0-9_])console_commands", None),
        ("cleanup_canonical_markers", 10, "Canonical cleanup: RESULT PASS/FAIL emitters exist", r"(?<![A-Za-z0-9_])cleanup", None),
    ):
        pass_hits, fail_hits = _dynamic_marker_hits(sources, ns_pattern)
        notes = []
        if old_ns:
            old_hits = _code_line_hits(sources, old_ns)
            if old_hits:
                notes.append(
                    "legacy namespace still present in " + ", ".join(sorted({h["file"] for h in old_hits}))
                )
        requirements.append(_emitter_requirement(req_id, gate, title, pass_hits, fail_hits, notes=notes))

    # --- gate 8 telemetry memory snapshots scheduled from PS4 entry/runtime
    mem_hits = _code_line_hits(
        sources,
        r"log_memory_snapshot|memory_snapshot|MEMORY_TOTAL|log_memory\b|record_memory",
        path_prefix="src/ps4_app/",
    )
    core_mem = _code_line_hits(sources, r"log_memory_snapshot|format_memory_total_line", path_prefix="src/core/")
    requirements.append({
        "id": "telemetry_memory_scheduled",
        "gate": 8,
        "title": "PS4 entry/runtime schedules MEMORY_TOTAL/MEMORY snapshots",
        "status": "PASS" if mem_hits else "FAIL",
        "detail": (
            "scheduled at " + ", ".join(sorted({f"{h['file']}:{h['line']}" for h in mem_hits[:4]}))
            if mem_hits
            else "no memory snapshot call in src/ps4_app/ (core helper exists: "
                 + ("yes" if core_mem else "no") + ")"
        ),
        "hits": mem_hits[:6],
    })

    # --- gate 8 fatal injection path inside the PS4 ELF (host demo does not count)
    fatal_hits = _code_line_hits(sources, r"fatal|FATAL", path_prefix="src/ps4_app/")
    core_fatal = _code_line_hits(sources, r"FATAL message=", path_prefix="src/core/")
    requirements.append({
        "id": "telemetry_fatal_ps4_elf_path",
        "gate": 8,
        "title": "PS4 ELF/runtime exposes a fatal path/injection that writes '[FATAL] crash: FATAL message='",
        "status": "PASS" if fatal_hits else "FAIL",
        "detail": (
            "ps4_app fatal lines: " + ", ".join(sorted({f"{h['file']}:{h['line']}" for h in fatal_hits[:4]}))
            if fatal_hits
            else "no fatal handling/injection reference in src/ps4_app/ (core writer exists: "
                 + ("yes" if core_fatal else "no") + "; host dg_telemetry_demo is not console evidence)"
        ),
        "hits": fatal_hits[:6],
    })

    # --- frozen evaluator contract literals still present
    device_run = root / "scripts/ps4/device/device_run.py"
    if device_run.is_file():
        evaluator_text = read_text(device_run)
        missing_literals = [lit for lit in EVALUATOR_CONTRACT_LITERALS if lit not in evaluator_text]
        requirements.append({
            "id": "evaluator_contract_frozen",
            "gate": "all",
            "title": "Frozen evaluator marker/token contract literals unchanged in device_run.py",
            "status": "PASS" if not missing_literals else "FAIL",
            "detail": (
                f"all {len(EVALUATOR_CONTRACT_LITERALS)} contract literals present"
                if not missing_literals
                else f"{len(missing_literals)} contract literals missing: " + "; ".join(missing_literals[:5])
            ),
            "missing_literals": missing_literals,
        })
    else:
        requirements.append({
            "id": "evaluator_contract_frozen",
            "gate": "all",
            "title": "Frozen evaluator marker/token contract literals unchanged in device_run.py",
            "status": "FAIL",
            "detail": "scripts/ps4/device/device_run.py missing",
        })

    # --- informational: any p82 spec present in tree
    spec_rel = root / "analysis/ps4/device_markers.json"
    if spec_rel.is_file():
        try:
            spec = json.loads(read_text(spec_rel))
            requirements.append({
                "id": "p82_spec_present",
                "gate": "info",
                "title": "p82 marker contract spec present in candidate tree",
                "status": "PASS",
                "detail": f"schema={spec.get('schema')} gates={len(spec.get('gates', []))} markers={len(spec.get('markers', []))}",
            })
        except (OSError, json.JSONDecodeError) as exc:
            requirements.append({
                "id": "p82_spec_present",
                "gate": "info",
                "title": "p82 marker contract spec present in candidate tree",
                "status": "FAIL",
                "detail": f"analysis/ps4/device_markers.json unreadable: {exc}",
            })

    failed = [r for r in requirements if r["status"] == "FAIL"]
    passed = [r for r in requirements if r["status"] == "PASS"]
    return {
        "id": "emitter_contract",
        "title": "Device marker emitters exist for every gate in PS4-reachable sources",
        "status": "FAIL" if failed else "PASS",
        "passed": len(passed),
        "failed": len(failed),
        "requirements": requirements,
        "detail": f"{len(passed)} passed, {len(failed)} failed",
    }


# ---------------------------------------------------------------------------
# Docs stale audit + signoff truth
# ---------------------------------------------------------------------------


def check_stale_docs(root: Path) -> Dict[str, Any]:
    items: List[Dict[str, Any]] = []
    p29_fail = 0
    shared_pending = 0
    resolved = 0
    for item in STALE_ITEMS:
        path = root / item["file"]
        entry: Dict[str, Any] = {
            "id": item["id"],
            "file": item["file"],
            "owners": list(item["owners"]),
            "expected": item["expected"],
        }
        if not path.is_file():
            entry["status"] = "FAIL"
            entry["detail"] = f"file missing: {item['file']}"
            p29_fail += 1
            items.append(entry)
            continue
        text = read_text(path)
        hits = iter_matches(text, item["regex"], re.MULTILINE | re.IGNORECASE)
        if hits:
            shared = any(owner != "p29" for owner in item["owners"])
            entry["status"] = "PENDING" if shared else "FAIL"
            entry["detail"] = (
                f"stale text still present at {item['file']}:{hits[0]['line']} (owners {','.join(item['owners'])})"
            )
            entry["hit"] = hits[0]
            if shared:
                shared_pending += 1
            else:
                p29_fail += 1
        else:
            entry["status"] = "PASS"
            entry["detail"] = "stale anchor removed"
            resolved += 1
        items.append(entry)

    # Residual 'clean-room' wording in the p29-reconciled docs (informational).
    clean_room_hits: List[Dict[str, Any]] = []
    for rel in (
        "docs/ps4/device_testing.md",
        "docs/ps4/release_signoff.md",
        "docs/ps4/device_run_checklist.md",
        "docs/ps4/runtime_constraints.md",
        "docs/architecture/telemetry.md",
    ):
        path = root / rel
        if not path.is_file():
            continue
        for hit in iter_matches(read_text(path), r"clean-room", re.IGNORECASE):
            clean_room_hits.append({"file": rel, **hit})

    status = "FAIL" if p29_fail else ("PENDING" if shared_pending else "PASS")
    return {
        "id": "docs_stale_contract",
        "title": "Stale wave 1-4 docs/runbook anchors reconciled (p82 stale_wave1_4)",
        "status": status,
        "resolved": resolved,
        "p29_failures": p29_fail,
        "shared_pending": shared_pending,
        "items": items,
        "clean_room_residual_hits": clean_room_hits[:20],
        "clean_room_residual_count": len(clean_room_hits),
        "detail": f"{resolved} resolved, {p29_fail} p29-owned staleness failures, {shared_pending} shared-owner pending",
    }


SIGNOFF_ROW_RE = re.compile(r"^\|\s*(\d+)\s*\|([^|]*)\|\s*(PENDING|PASS|FAIL)\s*\|")


def check_signoff_truth(root: Path) -> Dict[str, Any]:
    path = root / "docs/ps4/release_signoff.md"
    result: Dict[str, Any] = {
        "id": "signoff_truth",
        "title": "release_signoff.md 12-gate table is truthful (all PENDING while no console run exists)",
        "status": "FAIL",
        "file": "docs/ps4/release_signoff.md",
        "rows": [],
        "detail": "",
    }
    if not path.is_file():
        result["detail"] = "docs/ps4/release_signoff.md missing"
        return result
    text = read_text(path)
    rows = []
    for line in text.splitlines():
        match = SIGNOFF_ROW_RE.match(line)
        if match:
            rows.append({"order": int(match.group(1)), "gate": match.group(2).strip(), "status": match.group(3)})
    result["rows"] = rows
    problems: List[str] = []
    if len(rows) != 12:
        problems.append(f"expected 12 gate rows, found {len(rows)}")
    if [r["order"] for r in rows] != list(range(1, 13)):
        problems.append("gate row numbers are not 1..12 in order")
    non_pending = [r for r in rows if r["status"] != "PENDING"]
    if non_pending:
        problems.append(
            "gate rows marked PASS/FAIL without on-console evidence in repo: "
            + ", ".join(f"{r['order']}:{r['status']}" for r in non_pending)
        )
    # The sign-off record block must stay an unfilled template.
    template_markers = ("<run-id>", "<64 hex>")
    record_section = text.split("## Hardware release sign-off record", 1)
    if len(record_section) == 2:
        missing_template = [m for m in template_markers if m not in record_section[1]]
        if missing_template:
            problems.append(
                "hardware sign-off record filled/changed without console evidence (missing template markers: "
                + ", ".join(missing_template) + ")"
            )
    else:
        problems.append("missing '## Hardware release sign-off record' section")
    if problems:
        result["status"] = "FAIL"
        result["problems"] = problems
        result["detail"] = "; ".join(problems)
    else:
        result["status"] = "PASS"
        result["detail"] = "12 gate rows present and all PENDING; sign-off record remains an unfilled template"
    return result


# ---------------------------------------------------------------------------
# Top-level verification
# ---------------------------------------------------------------------------


def verify_tree(
    root: Path,
    *,
    run_selftests: bool = True,
    run_evaluator: bool = True,
    timeout: int = 300,
    git_meta: Optional[Dict[str, Any]] = None,
    requested_ref: Optional[str] = None,
    resolved_ref: Optional[str] = None,
) -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []
    report = check_p29_report(root)
    checks.append(report)
    if run_selftests:
        checks.append(check_selftests(root, timeout=timeout))
    else:
        checks.append({
            "id": "selftests",
            "title": "Offline device/marker/telemetry selftests pass",
            "status": "SKIP",
            "detail": "skipped by --no-selftests",
        })
    if run_evaluator:
        checks.append(check_evaluator_truth(root, timeout=timeout))
    else:
        checks.append({
            "id": "evaluator_truth",
            "title": "Frozen device evaluator honest pending/fail/tamper semantics",
            "status": "SKIP",
            "detail": "skipped by --no-evaluator",
        })
    checks.append(check_emitters(root))
    checks.append(check_stale_docs(root))
    checks.append(check_signoff_truth(root))

    # Overall status.  When reports/tasks/p29.md is absent the verified tree is
    # the pre-p29 baseline (or an incomplete delivery): report BLOCKED even
    # though the baseline naturally lacks p29's emitters/docs.  Once the report
    # exists, any FAIL is a real p29 failure.
    statuses = [c["status"] for c in checks]
    if report["status"] == "BLOCKED":
        overall = "BLOCKED"
        exit_code = 3
    elif "FAIL" in statuses:
        overall = "FAIL"
        exit_code = 1
    elif "PENDING" in statuses:
        overall = "PASS_WITH_PENDING"
        exit_code = 0
    elif all(s in ("PASS", "SKIP") for s in statuses):
        overall = "PASS"
        exit_code = 0
    else:
        overall = "FAIL"
        exit_code = 1

    summary_counts = {key: statuses.count(key) for key in ("PASS", "FAIL", "PENDING", "SKIP", "BLOCKED")}
    return {
        "schema": SCHEMA,
        "task": TASK,
        "title": "p29 device markers, telemetry and 12-gate signoff wiring - independent verification",
        "verified_by": VERIFIER,
        "generated_utc": utc_now(),
        "repo": str(root),
        "git": git_meta if git_meta is not None else git_metadata(root, requested_ref, resolved_ref),
        "overall": overall,
        "exit_code": exit_code,
        "summary": summary_counts,
        "checks": checks,
        "notes": [
            "Static emitter checks are conservative source scans; final proof is the shipped ELF marker scan + on-console evidence.",
            "No PS4 console is available in the fleet: hardware gates must remain PENDING; synthetic fixtures are never evidence.",
        ],
    }


def print_summary(result: Dict[str, Any]) -> None:
    print(f"p29 independent verification ({VERIFIER}) repo={result['repo']}")
    g = result.get("git") or {}
    if g.get("head_sha"):
        print(f"  git head={g['head_sha'][:12]} branch={g.get('branch')} commits_ahead_main={g.get('commits_ahead_of_origin_main')}")
    for check in result["checks"]:
        print(f"[{check['status']:8s}] {check['id']}: {clip(check.get('detail', ''), 200)}")
        if check["id"] == "emitter_contract":
            for req in check.get("requirements", []):
                if req["status"] == "FAIL":
                    print(f"           - FAIL {req['id']} (gate {req['gate']}): {clip(req['detail'], 160)}")
        if check["id"] == "docs_stale_contract":
            for item in check.get("items", []):
                if item["status"] != "PASS":
                    print(f"           - {item['status']} {item['id']} {item['file']}: {clip(item['detail'], 150)}")
        if check["id"] == "selftests":
            for entry in check.get("entries", []):
                if entry["status"] != "PASS":
                    print(f"           - {entry['status']} {entry['id']}: {clip(entry.get('detail', entry.get('summary', '')), 150)}")
        if check["id"] == "evaluator_truth":
            for case in check.get("cases", []):
                if case["status"] != "PASS":
                    print(f"           - {case['status']} {case['id']}: {clip(case.get('actual', ''), 150)}")
    print(f"OVERALL: {result['overall']} (exit {result['exit_code']}) summary={result['summary']}")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Independent verifier for task p29 (p85 S6 slice)")
    parser.add_argument("--repo", default=None, help="repository root (default: four levels above this script)")
    parser.add_argument("--ref", default=None, help="git ref to verify in a temporary detached worktree")
    parser.add_argument("--out", default=None, help="write JSON evidence to this path (relative paths resolve against --repo)")
    parser.add_argument("--no-selftests", action="store_true", help="skip running offline device selftests")
    parser.add_argument("--no-evaluator", action="store_true", help="skip evaluator negative-control runs")
    parser.add_argument("--timeout", type=int, default=300, help="per-subprocess timeout in seconds")
    parser.add_argument("--keep-worktree", action="store_true", help="keep the temporary worktree (debug)")
    parser.add_argument("--json", action="store_true", help="print the full JSON evidence to stdout")
    args = parser.parse_args(argv)

    base_repo = Path(args.repo).resolve() if args.repo else Path(__file__).resolve().parents[3]
    if not (base_repo / "scripts/ps4/device/device_run.py").is_file():
        print(f"ERROR: not a repository root (scripts/ps4/device/device_run.py missing): {base_repo}", file=sys.stderr)
        return 2

    verify_root = base_repo
    worktree_path: Optional[Path] = None
    requested_ref = args.ref
    resolved_ref: Optional[str] = None

    if args.ref:
        rc, sha = git_out(base_repo, ["rev-parse", "--verify", f"{args.ref}^{{commit}}"])
        if rc != 0 or not sha:
            result = {
                "schema": SCHEMA,
                "task": TASK,
                "title": "p29 independent verification",
                "verified_by": VERIFIER,
                "generated_utc": utc_now(),
                "repo": str(base_repo),
                "git": git_metadata(base_repo, requested_ref=requested_ref, resolved_ref=None),
                "overall": "BLOCKED",
                "exit_code": 3,
                "summary": {"PASS": 0, "FAIL": 0, "PENDING": 0, "SKIP": 0, "BLOCKED": 1},
                "checks": [{
                    "id": "p29_ref_available",
                    "title": "Requested p29 ref exists on origin",
                    "status": "BLOCKED",
                    "detail": f"git ref not found: {args.ref} (p29 branch not pushed/landed yet)",
                }],
                "notes": ["Requested ref does not exist locally; fetch the owner branch and retry."],
            }
            if args.out:
                out_path = Path(args.out)
                if not out_path.is_absolute():
                    out_path = base_repo / out_path
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
            if args.json:
                print(json.dumps(result, indent=2))
            else:
                print_summary(result)
            return 3
        resolved_ref = sha
        rc, head_sha = git_out(base_repo, ["rev-parse", "HEAD"])
        if rc != 0 or head_sha != sha:
            temp_parent = Path(tempfile.mkdtemp(prefix="dgps4-p29-verify-wt-"))
            worktree_path = temp_parent / "tree"
            add = run_cmd(
                ["git", "-C", str(base_repo), "worktree", "add", "--detach", str(worktree_path), sha],
                base_repo, timeout=args.timeout,
            )
            if add["rc"] != 0:
                print("ERROR: could not create temporary worktree:\n" + add["output"], file=sys.stderr)
                shutil.rmtree(temp_parent, ignore_errors=True)
                return 2
            verify_root = worktree_path

    git_meta = git_metadata(base_repo, requested_ref=requested_ref, resolved_ref=resolved_ref)
    if resolved_ref:
        git_meta["verified_commit"] = resolved_ref

    try:
        result = verify_tree(
            verify_root,
            run_selftests=not args.no_selftests,
            run_evaluator=not args.no_evaluator,
            timeout=args.timeout,
            git_meta=git_meta,
        )
    finally:
        if worktree_path is not None and not args.keep_worktree:
            run_cmd(["git", "-C", str(base_repo), "worktree", "remove", "--force", str(worktree_path)], base_repo, timeout=120)
            shutil.rmtree(worktree_path.parent, ignore_errors=True)
            # Refresh worktree metadata if removal left stale entries.
            subprocess.run(["git", "-C", str(base_repo), "worktree", "prune"], capture_output=True, check=False)

    result["repo"] = str(base_repo)
    if resolved_ref:
        result["git"]["verified_commit"] = resolved_ref

    if args.out:
        out_path = Path(args.out)
        if not out_path.is_absolute():
            out_path = base_repo / out_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print_summary(result)
    return int(result["exit_code"])


if __name__ == "__main__":
    sys.exit(main())
