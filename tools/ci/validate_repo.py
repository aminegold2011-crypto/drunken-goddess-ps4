#!/usr/bin/env python3
"""Unified host verification runner and CI quality gate for this repository.

Runs every committed checker/test that works without original game files:

  * static checks: py_compile on all repository Python files, JSON/JSONL
    parsing, Markdown report gate (required sections / minimum length / no
    unchecked boxes) and workflow validation;
  * Python checkers and self-tests under tools/ and scripts/;
  * native C++ host test suites (CMake/CTest) for all wave2/wave3 runtime
    modules (core/boot, platform, dgpack/assets, render, audio, video, save,
    input, text, story, gameplay, replay, avsync, ui and slice/runtime) under
    both C++17 and C++20 when a C++ toolchain is available, including a CTest
    module inventory check, plus the standalone module compatibility suites;
  * original-cache-dependent verifiers when the cache is present, otherwise
    each one is reported as SKIP with the exact missing prerequisite.

Usage (from anywhere):
  python tools/ci/validate_repo.py            # full host verification
  python tools/ci/validate_repo.py --quick    # skip native C++ build/test suites
  python tools/ci/validate_repo.py --list     # list checks and exit
  python tools/ci/validate_repo.py --json-out build/verify-repo/report.json

Exit status: 0 when no check FAILed (SKIP is not a failure), 1 otherwise.
Standard library only; PyYAML is optional and only enables the workflow
invariant validator.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import py_compile
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

EXCLUDED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".agent",
    "build",
    "out",
    "dist",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".idea",
    ".vs",
    ".venv",
    "venv",
    "node_modules",
}

TASK_REPORT_MIN_BYTES = 900
HELPER_REPORT_MIN_BYTES = 400
TASK_REQUIRED_HEADINGS = (
    "## Summary",
    "## Findings",
    "## Changes",
    "## Verification",
    "## Handoff / Next steps",
)
HELPER_REQUIRED_HEADINGS = ("## Summary", "## Verification")
UNCHECKED_RE = re.compile(r"(?m)^\s*-\s*\[ \]\s+")
HEADING_RE = re.compile(r"(?m)^#{1,3}\s+\S")
FAILURE_LINE_RE = re.compile(
    r"\[\s*FAIL\s*\]|"
    r"^\s*(?:FAIL|FAILED)\b|"
    r":\s*(?:fatal\s+)?error\b|"
    r"\bFAILED:|"
    r"undefined reference|"
    r"CMake Error|"
    r"ninja: build stopped|"
    r"The following tests FAILED|"
    r"Traceback \(most recent call last\)|"
    r"AssertionError|"
    r"missing required",
    re.IGNORECASE | re.MULTILINE,
)


@dataclass
class CheckResult:
    status: str  # PASS, FAIL or SKIP
    detail: str
    elapsed: float = 0.0
    output: str = ""


@dataclass
class Context:
    root: Path
    python: str
    build_root: Path
    quick: bool
    clean: bool
    verbose: bool


@dataclass
class Check:
    id: str
    category: str
    description: str
    fn: Callable[[Context], CheckResult]


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def _clip(text: str, limit: int = 180) -> str:
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    return text[: limit - 3] + "..."


def _last_line(output: str) -> str:
    for line in reversed(output.splitlines()):
        stripped = line.strip()
        if stripped:
            return stripped
    return ""


def _run_cmd(
    cmd: Sequence[object],
    cwd: Path,
    *,
    env: Optional[Dict[str, str]] = None,
    timeout: int = 900,
) -> Tuple[int, str, float]:
    start = time.perf_counter()
    full_env = os.environ.copy()
    if env:
        full_env.update(env)
    printable = " ".join(str(c) for c in cmd)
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
        return proc.returncode, proc.stdout or "", time.perf_counter() - start
    except FileNotFoundError as exc:
        return 127, f"command not found: {cmd[0]}\n{exc}\n", time.perf_counter() - start
    except subprocess.TimeoutExpired as exc:
        partial = ""
        if isinstance(exc.stdout, str):
            partial = exc.stdout
        elif isinstance(exc.stdout, bytes):
            partial = exc.stdout.decode("utf-8", "replace")
        return (
            124,
            partial + f"\nTIMEOUT after {timeout}s: {printable}\n",
            time.perf_counter() - start,
        )


def _iter_repo_files(root: Path, suffixes: Sequence[str]) -> List[Path]:
    found: List[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames if d not in EXCLUDED_DIRS and not d.startswith(".git")
        )
        for name in sorted(filenames):
            if any(name.endswith(suffix) for suffix in suffixes):
                found.append(Path(dirpath) / name)
    return found


def _cmd_check(
    ctx: Context,
    args: Sequence[object],
    *,
    cwd: Optional[Path] = None,
    timeout: int = 900,
    detail_fn: Optional[Callable[[str], str]] = None,
) -> CheckResult:
    cmd = [ctx.python] + [str(a) for a in args]
    rc, out, elapsed = _run_cmd(cmd, cwd or ctx.root, timeout=timeout)
    if rc != 0:
        return CheckResult("FAIL", f"exit {rc}", elapsed, out)
    detail = detail_fn(out) if detail_fn else (_clip(_last_line(out)) or "exit 0")
    return CheckResult("PASS", detail, elapsed, out)


# ---------------------------------------------------------------------------
# Detail parsers
# ---------------------------------------------------------------------------


def detail_unittest(output: str) -> str:
    ran = re.search(r"Ran (\d+) tests?", output)
    skipped = re.search(r"OK \(skipped=(\d+)\)", output)
    parts: List[str] = []
    if ran:
        parts.append(f"{ran.group(1)} tests")
    parts.append("OK")
    if skipped:
        parts.append(f"({skipped.group(1)} skipped)")
    return " ".join(parts)


def detail_asset_manifest_selftest(output: str) -> str:
    passes = len(re.findall(r"(?m)^PASS\s", output))
    last = _last_line(output)
    if "ALL PASS" in last:
        return f"{passes} checks: {last}"
    return _clip(last) or f"{passes} checks passed"


def detail_asset_manifest_example(output: str) -> str:
    m = re.search(
        r"schema=(\S+) packs=(\d+) entries=(\d+) pack_bytes=(\d+) validator=(\S+)",
        output,
    )
    if m:
        return (
            f"schema={m.group(1)}, {m.group(2)} packs, {m.group(3)} entries, "
            f"{m.group(4)} bytes, validator={m.group(5)}"
        )
    return _clip(_last_line(output)) or "manifest valid"


def detail_audio_nid(output: str) -> str:
    m = re.search(
        r"PASS: (\d+) curated symbols verified.*?(\d+)/(\d+) shadPS4 "
        r"audioout RegisterLib exports matched; (\d+)/(\d+) required symbols match fpPS4",
        output,
        re.S,
    )
    if m:
        return (
            f"{m.group(1)} curated, {m.group(2)}/{m.group(3)} shadPS4, "
            f"{m.group(4)}/{m.group(5)} fpPS4 NIDs matched"
        )
    return _clip(_last_line(output)) or "NIDs verified"


def detail_device_selftest(output: str) -> str:
    m = re.search(r"SELFTEST (\d+)/(\d+) checks passed", output)
    if m:
        return f"{m.group(1)}/{m.group(2)} checks passed"
    return _clip(_last_line(output)) or "device selftest OK"


def detail_save_tests(output: str) -> str:
    m = re.search(
        r"Tests: (\d+), Checks: (\d+), Failed tests: (\d+), Failed checks: (\d+)",
        output,
    )
    if m:
        return (
            f"{m.group(1)} tests, {m.group(2)} checks, "
            f"{m.group(3)} failed tests, {m.group(4)} failed checks"
        )
    return _clip(_last_line(output)) or "save tests OK"


def detail_input_tests(output: str) -> str:
    m = re.search(
        r"tests=(\d+) failed=(\d+) checks=(\d+) assertion_failures=(\d+)", output
    )
    if m:
        return (
            f"{m.group(1)} tests, {m.group(3)} checks, "
            f"{m.group(2)} failed tests, {m.group(4)} assertion failures"
        )
    if "== RESULT == PASS" in output:
        return "input C++ tests PASS"
    return _clip(_last_line(output)) or "input tests OK"


def detail_ui_recovery(output: str) -> str:
    m = re.search(r"SELFTEST (\d+)/(\d+) checks passed", output)
    if m:
        return f"{m.group(1)}/{m.group(2)} checks passed"
    return _clip(_last_line(output)) or "ui recovery OK"


def detail_pak_parser(output: str) -> str:
    m = re.search(r"validation: ok=(\w+).*?local_headers=(\d+)/(\d+)", output)
    if m:
        return (
            f"validation ok={m.group(1)}, local_headers={m.group(2)}/{m.group(3)}"
        )
    return _clip(_last_line(output)) or "pak validation OK"


def detail_ctest(output: str) -> str:
    m = re.search(r"(\d+)% tests passed,\s*(\d+) tests failed out of (\d+)", output)
    if m:
        total = int(m.group(3))
        failed = int(m.group(2))
        return f"{total - failed}/{total} ctest passed"
    return _clip(_last_line(output)) or "ctest OK"


def detail_asset_pipeline_gate(output: str) -> str:
    m = re.search(
        r"ASSET-PIPELINE-GATE: (PASS|FAIL) subchecks=(\d+) failed=(\d+) skipped=(\d+)",
        output,
    )
    if m:
        return f"{m.group(2)} subchecks, {m.group(3)} failed, {m.group(4)} skipped"
    return _clip(_last_line(output), 160) or "asset pipeline gate checked"


def detail_bar_state_machine_validate(output: str) -> str:
    m = re.search(
        r"bar-state-machine validate: checks=(\d+) failures=(\d+) transitions=(\d+) "
        r"vectors=(\d+)/(\d+) cites=(\d+) anchors=(\d+) scripts=(\S+) commands=(\S+)",
        output,
    )
    if m:
        return (
            f"checks={m.group(1)} failures={m.group(2)} "
            f"vectors={m.group(4)}/{m.group(5)} cites={m.group(6)} "
            f"anchors={m.group(7)} scripts={m.group(8)} commands={m.group(9)}"
        )
    return _clip(_last_line(output), 160) or "bar state machine validated"


def detail_powershell(script_count: Optional[int] = None) -> Callable[[str], str]:
    def _inner(output: str) -> str:
        scripts = len(re.findall(r"(?m)^OK \[", output))
        board = re.search(r"board tasks: (\d+)", output)
        parts = [f"{scripts} scripts parsed"]
        if "agent-kit helpers compile" in output:
            parts.append("agent-kit compiles")
        if board:
            parts.append(f"board tasks: {board.group(1)}")
        return ", ".join(parts)

    return _inner


# ---------------------------------------------------------------------------
# Static checks
# ---------------------------------------------------------------------------


def check_py_compile(ctx: Context) -> CheckResult:
    start = time.perf_counter()
    files = _iter_repo_files(ctx.root, [".py"])
    errors: List[str] = []
    with tempfile.TemporaryDirectory(prefix="dgps4-pycompile-") as tmp:
        tmp_path = Path(tmp)
        for index, path in enumerate(files):
            rel = path.relative_to(ctx.root).as_posix()
            cfile = tmp_path / f"mod_{index}.pyc"
            try:
                py_compile.compile(
                    str(path), cfile=str(cfile), dfile=rel, doraise=True
                )
            except py_compile.PyCompileError as exc:
                errors.append(f"{rel}: {exc}")
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{rel}: {type(exc).__name__}: {exc}")
    elapsed = time.perf_counter() - start
    if errors:
        return CheckResult(
            "FAIL",
            f"{len(errors)} of {len(files)} Python files failed py_compile",
            elapsed,
            "\n".join(errors),
        )
    if not files:
        return CheckResult("FAIL", "no Python files found", elapsed)
    return CheckResult("PASS", f"{len(files)} Python files compiled", elapsed)


def check_json_files(ctx: Context) -> CheckResult:
    start = time.perf_counter()
    json_files = _iter_repo_files(ctx.root, [".json"])
    jsonl_files = _iter_repo_files(ctx.root, [".jsonl"])
    errors: List[str] = []
    records = 0
    for path in json_files:
        rel = path.relative_to(ctx.root).as_posix()
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{rel}: {type(exc).__name__}: {exc}")
    for path in jsonl_files:
        rel = path.relative_to(ctx.root).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{rel}: {type(exc).__name__}: {exc}")
            continue
        bad = False
        for lineno, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            try:
                json.loads(line)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{rel}:{lineno}: {type(exc).__name__}: {exc}")
                bad = True
                if len(errors) >= 25:
                    break
            else:
                records += 1
        if bad:
            continue
    elapsed = time.perf_counter() - start
    if errors:
        return CheckResult(
            "FAIL", f"{len(errors)} JSON/JSONL error(s)", elapsed, "\n".join(errors)
        )
    detail = (
        f"{len(json_files)} JSON + {len(jsonl_files)} JSONL "
        f"({records} JSONL records) valid"
    )
    return CheckResult("PASS", detail, elapsed)


def _report_errors(
    path: Path, rel: str, *, helper: bool
) -> List[str]:
    errors: List[str] = []
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        return [f"{rel}: not valid UTF-8 ({exc})"]
    min_bytes = HELPER_REPORT_MIN_BYTES if helper else TASK_REPORT_MIN_BYTES
    if len(raw) < min_bytes:
        errors.append(f"{rel}: too short ({len(raw)} bytes, need >= {min_bytes})")
    if UNCHECKED_RE.search(text):
        errors.append(f"{rel}: contains unchecked '- [ ]' checklist items")
    if len(HEADING_RE.findall(text)) < 2:
        errors.append(f"{rel}: needs Markdown section headings (at least 2)")
    required = HELPER_REQUIRED_HEADINGS if helper else TASK_REQUIRED_HEADINGS
    for heading in required:
        if heading not in text:
            errors.append(f"{rel}: missing required heading '{heading}'")
    return errors


def check_markdown_reports(ctx: Context) -> CheckResult:
    start = time.perf_counter()
    tasks_dir = ctx.root / "reports" / "tasks"
    helpers_dir = ctx.root / "reports" / "helpers"
    task_reports = sorted(tasks_dir.glob("*.md")) if tasks_dir.is_dir() else []
    helper_reports = sorted(helpers_dir.glob("*.md")) if helpers_dir.is_dir() else []
    errors: List[str] = []
    for path in task_reports:
        errors.extend(
            _report_errors(path, path.relative_to(ctx.root).as_posix(), helper=False)
        )
    for path in helper_reports:
        errors.extend(
            _report_errors(path, path.relative_to(ctx.root).as_posix(), helper=True)
        )
    elapsed = time.perf_counter() - start
    if errors:
        return CheckResult(
            "FAIL", f"{len(errors)} report gate error(s)", elapsed, "\n".join(errors)
        )
    detail = (
        f"{len(task_reports)} task reports + {len(helper_reports)} helper reports "
        f"passed gate (>= {TASK_REPORT_MIN_BYTES}/{HELPER_REPORT_MIN_BYTES} B, "
        f"required headings, no unchecked boxes)"
    )
    return CheckResult("PASS", detail, elapsed)


def check_workflow_validator(ctx: Context) -> CheckResult:
    if importlib.util.find_spec("yaml") is None:
        return CheckResult(
            "SKIP",
            "PyYAML not installed (pip install pyyaml to enable "
            "scripts/ps4/ci/validate-workflow.py)",
        )
    return _cmd_check(
        ctx,
        ["scripts/ps4/ci/validate-workflow.py", "--root", str(ctx.root)],
        detail_fn=lambda out: _clip(_last_line(out)) or "workflow valid",
    )


def _find_powershell(version: str) -> Optional[str]:
    if version == "pwsh":
        return shutil.which("pwsh")
    if os.name != "nt":
        return None
    exe = shutil.which("powershell")
    if exe:
        return exe
    system_root = os.environ.get("SystemRoot", r"C:\Windows")
    candidate = (
        Path(system_root)
        / "System32"
        / "WindowsPowerShell"
        / "v1.0"
        / "powershell.exe"
    )
    return str(candidate) if candidate.is_file() else None


def check_ps_pwsh(ctx: Context) -> CheckResult:
    exe = _find_powershell("pwsh")
    if not exe:
        return CheckResult("SKIP", "pwsh (PowerShell 7+) not found on PATH")
    script = ctx.root / "scripts" / "windows-rdp" / "validate-scripts.ps1"
    cmd = [
        exe,
        "-NoProfile",
        "-File",
        str(script),
        "-Root",
        str(ctx.root),
    ]
    rc, out, elapsed = _run_cmd(cmd, ctx.root, timeout=180)
    if rc != 0:
        return CheckResult("FAIL", f"exit {rc}", elapsed, out)
    return CheckResult("PASS", detail_powershell()(out), elapsed, out)


def check_ps_winps51(ctx: Context) -> CheckResult:
    exe = _find_powershell("winps51")
    if not exe:
        return CheckResult(
            "SKIP", "Windows PowerShell 5.1 not available (Windows-only check)"
        )
    script = ctx.root / "scripts" / "windows-rdp" / "validate-scripts.ps1"
    cmd = [
        exe,
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(script),
        "-Root",
        str(ctx.root),
        "-SkipPython",
    ]
    rc, out, elapsed = _run_cmd(cmd, ctx.root, timeout=180)
    if rc != 0:
        return CheckResult("FAIL", f"exit {rc}", elapsed, out)
    return CheckResult("PASS", detail_powershell()(out), elapsed, out)


# ---------------------------------------------------------------------------
# Python checkers / self-tests (no originals required)
# ---------------------------------------------------------------------------


def check_dgpack_unittest(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        [
            "tools/assets/test_dgpack.py",
            "--fixture-dir",
            "tests/fixtures/dgpack",
        ],
        detail_fn=detail_unittest,
    )


def check_asset_pipeline_gate(ctx: Context) -> CheckResult:
    args: List[object] = ["tools/assets/check_asset_pipeline.py"]
    if ctx.quick:
        args.append("--no-cpp")
    else:
        args += ["--cpp-build-dir", str(ctx.build_root / "asset-gate-cpp")]
    return _cmd_check(
        ctx,
        args,
        detail_fn=detail_asset_pipeline_gate,
        timeout=900,
    )


def check_build_manifest_unittest(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        ["tests/assets/test_build_manifest.py", "-v"],
        detail_fn=detail_unittest,
        timeout=900,
    )


def check_build_game_bundle_unittest(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        ["tests/assets/test_build_game_bundle.py", "-v"],
        detail_fn=detail_unittest,
        timeout=900,
    )


def check_asset_pipeline_unittest(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        ["tests/assets/test_check_asset_pipeline.py", "-v"],
        detail_fn=detail_unittest,
    )


def check_release_split_unittest(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        ["tests/ps4/test_release_split.py", "-v"],
        detail_fn=detail_unittest,
        timeout=600,
    )


def check_bundle_reference_unittest(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        ["tests/ps4/test_bundle_reference.py", "-v"],
        detail_fn=detail_unittest,
        timeout=600,
    )


def check_bar_state_machine_validate(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        ["tools/gameplay/bar_state_machine/validate_bar_state_machine.py"],
        detail_fn=detail_bar_state_machine_validate,
    )


def check_bar_state_machine_unittest(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        ["tests/gameplay/test_bar_state_machine.py", "-v"],
        detail_fn=detail_unittest,
    )


def check_dgpack_fixture(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        ["tools/assets/make_fixture.py", "--check", "tests/fixtures/dgpack"],
        detail_fn=lambda out: _clip(_last_line(out)) or "fixture OK",
    )


def check_dgpack_verify(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        [
            "tools/assets/dgpack.py",
            "verify",
            "tests/fixtures/dgpack/sample.dgpack",
        ],
        detail_fn=lambda out: _clip(_last_line(out), 140) or "pack verified",
    )


def check_asset_manifest_selftest(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        ["tools/ps4/selftest_validate_asset_manifest.py"],
        detail_fn=detail_asset_manifest_selftest,
    )


def check_asset_manifest_example(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        [
            "tools/ps4/validate_asset_manifest.py",
            "docs/ps4/examples/asset_manifest.example.json",
        ],
        detail_fn=detail_asset_manifest_example,
    )


def check_audio_nid(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        ["tools/audio/verify_ps4_audio_nids.py"],
        detail_fn=detail_audio_nid,
    )


def check_iostore_utoc_selftest(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        ["tools/iostore/utoc_parser.py", "selftest"],
        detail_fn=lambda out: _clip(_last_line(out)) or "utoc selftest OK",
    )


def check_decompress_probe_selftest(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        ["tools/ue5/decompress_probe.py", "self-test"],
        detail_fn=lambda out: _clip(_last_line(out)) or "decompress probe selftest OK",
    )


def check_input_manifest_unittest(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        ["tools/input/test_extract_manifest.py"],
        detail_fn=detail_unittest,
    )


def check_parity_trace_unittest(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        ["tests/parity/test_trace_contract.py", "-v"],
        detail_fn=detail_unittest,
    )


def check_device_selftest(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        ["scripts/ps4/device/selftest.py"],
        detail_fn=detail_device_selftest,
        timeout=300,
    )


def detail_parity_gate(output: str) -> str:
    status = "FAIL"
    entries = None
    coverage = None
    for line in output.splitlines():
        stripped = line.strip()
        if stripped.startswith("PARITY GATE "):
            status = stripped[len("PARITY GATE ") :].strip() or "FAIL"
        elif stripped.startswith("entries: "):
            entries = stripped[len("entries: ") :]
        elif stripped.startswith("coverage_ok="):
            coverage = stripped
    if status == "PASS" and entries:
        detail = f"PASS {_clip(entries)}"
        if coverage and "coverage_ok=True" in coverage:
            detail += ", coverage_ok=True"
        return detail
    return _clip(_last_line(output)) or f"parity gate {status}"


def check_parity_harness_tests(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        [
            "-m",
            "unittest",
            "discover",
            "-s",
            "tests/parity",
            "-p",
            "test_*.py",
            "-v",
        ],
        detail_fn=detail_unittest,
        timeout=600,
    )


def check_parity_gate(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        [
            "tools/parity/run_parity.py",
            "gate",
            "--manifest",
            "tools/parity/goldens/manifest.json",
        ],
        detail_fn=detail_parity_gate,
        timeout=300,
    )


def detail_placeholder_gate(output: str) -> str:
    current = re.search(
        r"(?m)^\s*current:\s+(\d+) findings across (\d+) files", output
    )
    new_count = re.search(r"(?m)^\s*new:\s+(\d+)", output)
    stale_count = re.search(r"(?m)^\s*stale:\s+(\d+)", output)
    parts: List[str] = []
    if current:
        parts.append(f"{current.group(1)} baselined findings")
    if new_count:
        parts.append(f"{new_count.group(1)} new")
    if stale_count:
        parts.append(f"{stale_count.group(1)} stale")
    if "config:   matched" in output:
        parts.append("config matched")
    return ", ".join(parts) or _clip(_last_line(output)) or "gate passed"


def check_placeholder_scan_tests(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        ["tools/qa/test_placeholder_scan.py"],
        detail_fn=detail_unittest,
        timeout=300,
    )


def check_placeholder_gate(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        [
            "tools/qa/placeholder_scan.py",
            "--gate",
            "--strict-stale",
            "--baseline",
            "analysis/placeholder_scan.json",
        ],
        detail_fn=detail_placeholder_gate,
        timeout=300,
    )


def detail_manifest_builder_fixtures(output: str) -> str:
    last = _last_line(output)
    if last.startswith("MANIFEST BUILDER FIXTURES OK "):
        return last[len("MANIFEST BUILDER FIXTURES OK ") :]
    return _clip(last) or "fixtures OK"


def check_manifest_builder_fixtures(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        ["tools/assets/check_manifest_builder_fixtures.py", "--check"],
        detail_fn=detail_manifest_builder_fixtures,
    )


def check_repo_hygiene_tests(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        ["tools/ci/test_audit_repo.py"],
        detail_fn=detail_unittest,
        timeout=600,
    )


def detail_hygiene_audit(output: str) -> str:
    try:
        payload = json.loads(output)
    except json.JSONDecodeError:
        return _clip(_last_line(output)) or "hygiene audit passed"
    tree = payload.get("tree", {})
    history = payload.get("history", {})
    parts = [
        f"tree {tree.get('files', 0)} files/{tree.get('bytes', 0)} B",
        f"{len(tree.get('allowlisted_fixtures', []))} allowlisted",
        f"{tree.get('ios_references_checked', 0)} text files porting-policy scanned",
        f"board {tree.get('board_tasks', 0)} tasks",
        f"{tree.get('task_reports_checked', 0)} task reports",
    ]
    if not history.get("skipped"):
        parts.append(
            f"history {history.get('commits', 0)} commits/"
            f"{history.get('blobs', 0)} blobs"
        )
        parts.append(
            f"{len(history.get('secret_warnings', []))} advisory historical secret warnings"
        )
    parts.append("0 violations")
    return ", ".join(parts)


def check_repo_hygiene_audit(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        ["tools/ci/audit_repo.py", "--json"],
        detail_fn=detail_hygiene_audit,
        timeout=600,
    )


# ---------------------------------------------------------------------------
# Original-cache-dependent verifiers (skip cleanly when prerequisites absent)
# ---------------------------------------------------------------------------

ORIGINALS_HINT = (
    "set DG_ORIGINAL_CACHE or extract C:\\dgps4-cache\\original "
    "(python bin/ps4-fetch.py ensure)"
)


def _original_cache_candidates(root: Path) -> List[Path]:
    candidates: List[Path] = []
    env = os.environ.get("DG_ORIGINAL_CACHE")
    if env:
        candidates.append(Path(env))
    candidates.extend(
        [
            Path(r"C:\dgps4-cache\original"),
            Path("/opt/dgps4-cache/original"),
            root.parent / "dgps4-cache" / "original",
            root.parent / "original",
        ]
    )
    unique: List[Path] = []
    seen = set()
    for candidate in candidates:
        try:
            key = str(candidate.resolve()).lower() if os.name == "nt" else str(candidate.resolve())
        except OSError:
            key = str(candidate)
        if key not in seen:
            seen.add(key)
            unique.append(candidate)
    return unique


def find_paks_dir(root: Path) -> Optional[Path]:
    for base in _original_cache_candidates(root):
        paks = base / "PUKEY_GODDESS_SHOT_TRICK" / "Content" / "Paks"
        if (
            (paks / "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc").is_file()
            and (paks / "PUKEY_GODDESS_SHOT_TRICK-Windows.ucas").is_file()
            and (paks / "global.utoc").is_file()
            and (paks / "global.ucas").is_file()
        ):
            return paks
    return None


def find_pak_file(root: Path) -> Optional[Path]:
    paks = find_paks_dir(root)
    if paks is not None:
        pak = paks / "PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
        if pak.is_file():
            return pak
    for base in _original_cache_candidates(root):
        pak = (
            base
            / "PUKEY_GODDESS_SHOT_TRICK"
            / "Content"
            / "Paks"
            / "PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
        )
        if pak.is_file():
            return pak
    return None


def find_steaminput_dir(root: Path) -> Optional[Path]:
    for base in _original_cache_candidates(root):
        for sub in (
            base / "PUKEY_GODDESS_SHOT_TRICK" / "Config" / "SteamInput",
            base / "Config" / "SteamInput",
            base,
        ):
            if (sub / "game_actions_4150720.vdf").is_file():
                return sub
    return None


def find_video_out_dir(root: Path) -> Optional[Path]:
    candidates: List[Path] = []
    dgps_cache = os.environ.get("DGPS4_CACHE")
    if dgps_cache:
        candidates.append(Path(dgps_cache) / "analysis" / "video")
    orig = os.environ.get("DG_ORIGINAL_CACHE")
    if orig:
        candidates.append(Path(orig).parent / "analysis" / "video")
    candidates.append(Path(r"C:\dgps4-cache\analysis\video"))
    for base in _original_cache_candidates(root):
        candidates.append(base.parent / "analysis" / "video")
    for candidate in candidates:
        if candidate.is_absolute() and candidate.is_dir():
            return candidate
    return None


def find_opengnm_cache(root: Path) -> Optional[Path]:
    candidates: List[Path] = []
    env = os.environ.get("DG_THIRD_PARTY_DIR") or os.environ.get("OPENGNM_CACHE_DIR")
    if env:
        candidates.append(Path(env))
    candidates.extend(
        [
            Path(r"C:\dgps4-cache\third_party"),
            Path.home() / "dgps4-cache" / "third_party",
            root / "third_party",
            Path("/opt/dgps4-cache/third_party"),
        ]
    )
    for candidate in candidates:
        if (candidate / "opengnm").exists():
            return candidate
    return None


def check_steaminput_manifest(ctx: Context) -> CheckResult:
    steaminput_dir = find_steaminput_dir(ctx.root)
    if steaminput_dir is None:
        return CheckResult(
            "SKIP",
            "requires originals: Config/SteamInput/game_actions_4150720.vdf "
            f"not found ({ORIGINALS_HINT})",
        )
    return _cmd_check(
        ctx,
        [
            "tools/input/extract_steaminput_manifest.py",
            "--steaminput-dir",
            str(steaminput_dir),
            "--check",
        ],
        detail_fn=lambda out: _clip(_last_line(out)) or "manifest up to date",
    )


def check_iostore_verify_package_index(ctx: Context) -> CheckResult:
    paks = find_paks_dir(ctx.root)
    if paks is None:
        return CheckResult(
            "SKIP",
            "requires originals: PUKEY_GODDESS_SHOT_TRICK/Content/Paks/*.utoc/.ucas "
            f"not found ({ORIGINALS_HINT})",
        )
    return _cmd_check(
        ctx,
        [
            "tools/iostore/verify_package_index.py",
            "--paks-dir",
            str(paks),
        ],
        detail_fn=lambda out: _clip(_last_line(out)) or "package index verified",
        timeout=300,
    )


def check_pak_legacy_parse(ctx: Context) -> CheckResult:
    pak = find_pak_file(ctx.root)
    if pak is None:
        return CheckResult(
            "SKIP",
            "requires originals: "
            "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/"
            f"PUKEY_GODDESS_SHOT_TRICK-Windows.pak not found ({ORIGINALS_HINT})",
        )
    return _cmd_check(
        ctx,
        ["tools/ue5/pak_legacy_parser.py", "--pak", str(pak), "--no-write"],
        detail_fn=detail_pak_parser,
        timeout=300,
    )


def check_video_extract_verify(ctx: Context) -> CheckResult:
    video_dir = find_video_out_dir(ctx.root)
    if video_dir is None:
        return CheckResult(
            "SKIP",
            "requires originals: extracted video cache "
            r"(C:\dgps4-cache\analysis\video or $DGPS4_CACHE/analysis/video) not found",
        )
    return _cmd_check(
        ctx,
        [
            "tools/video/extract_videos.py",
            "--verify-only",
            "--no-decode-check",
            "--out-dir",
            str(video_dir),
        ],
        detail_fn=lambda out: _clip(_last_line(out)) or "video manifest verified",
        timeout=600,
    )


def check_video_repak_crosscheck(ctx: Context) -> CheckResult:
    if importlib.util.find_spec("repak") is None:
        return CheckResult("SKIP", "repak module not installed (pip install repak)")
    pak = find_pak_file(ctx.root)
    if pak is None:
        return CheckResult(
            "SKIP",
            "requires originals: PUKEY_GODDESS_SHOT_TRICK-Windows.pak "
            f"not found ({ORIGINALS_HINT})",
        )
    return _cmd_check(
        ctx,
        ["tools/video/verify_with_repak.py", "--pak", str(pak)],
        detail_fn=lambda out: _clip(_last_line(out)) or "repak cross-check OK",
        timeout=600,
    )


def check_opengnm_evaluate(ctx: Context) -> CheckResult:
    cache = find_opengnm_cache(ctx.root)
    if cache is None:
        return CheckResult(
            "SKIP",
            "third-party OpenGNM clones not found (set DG_THIRD_PARTY_DIR or "
            r"clone into C:\dgps4-cache\third_party)",
        )
    return _cmd_check(
        ctx,
        ["scripts/ps4/opengnm/evaluate_opengnm.py", "--cache-dir", str(cache)],
        detail_fn=lambda out: "OpenGNM evaluation report generated",
        timeout=300,
    )


# ---------------------------------------------------------------------------
# Native C++ host test suites
# ---------------------------------------------------------------------------


def _find_cmake() -> Tuple[Optional[str], Optional[str], Optional[str]]:
    return shutil.which("cmake"), shutil.which("ctest"), shutil.which("ninja")


def _find_cxx_compiler(include_msvc: bool = True) -> Optional[str]:
    env_cxx = os.environ.get("CXX")
    if env_cxx and shutil.which(env_cxx):
        return env_cxx
    names = ["g++", "clang++", "c++"]
    if include_msvc:
        names.extend(["clang-cl", "cl"])
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    return None


def _load_host_test_inventory():
    path = Path(__file__).resolve().parent / "host_test_inventory.py"
    spec = importlib.util.spec_from_file_location("dg_host_test_inventory", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load host test inventory helper: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _cmake_suite(
    ctx: Context,
    suite: str,
    source_dir: Path,
    timeout: int = 900,
    *,
    cxx_standard: Optional[int] = None,
    verify_inventory: bool = False,
) -> CheckResult:
    cmake, ctest, ninja = _find_cmake()
    if not cmake or not ctest:
        return CheckResult(
            "SKIP",
            f"cmake/ctest not found on PATH (cmake={cmake}, ctest={ctest})",
        )
    compiler = _find_cxx_compiler(include_msvc=True)
    if not compiler:
        return CheckResult(
            "SKIP",
            "no C++ compiler found on PATH (tried CXX, g++, clang++, c++, clang-cl, cl)",
        )
    build_dir = ctx.build_root / suite
    configure_cmd = [
        cmake,
        "-S",
        str(source_dir),
        "-B",
        str(build_dir),
        "-DCMAKE_BUILD_TYPE=Release",
    ]
    if cxx_standard is not None:
        configure_cmd.append(f"-DDG_CXX_STANDARD={cxx_standard}")
    if verify_inventory:
        configure_cmd.append("-DDG_BUILD_TESTS=ON")
    if ninja:
        configure_cmd.extend(["-G", "Ninja"])
    start = time.perf_counter()
    outputs: List[str] = []

    rc, out, _ = _run_cmd(configure_cmd, ctx.root, timeout=timeout)
    outputs.append("=== configure ===\n" + out)
    if rc != 0:
        return CheckResult(
            "FAIL",
            f"cmake configure failed (exit {rc})",
            time.perf_counter() - start,
            "\n".join(outputs),
        )

    if verify_inventory and cxx_standard is not None:
        inventory = _load_host_test_inventory()
        cache = inventory.read_cmake_cache(build_dir)
        configured_standard = cache.get("DG_CXX_STANDARD")
        if configured_standard != str(cxx_standard):
            outputs.append(
                "=== inventory ===\n"
                f"expected DG_CXX_STANDARD={cxx_standard}, "
                f"CMakeCache has {configured_standard!r}"
            )
            return CheckResult(
                "FAIL",
                f"configured C++ standard mismatch (got {configured_standard!r})",
                time.perf_counter() - start,
                "\n".join(outputs),
            )

    build_cmd = [
        cmake,
        "--build",
        str(build_dir),
        "--config",
        "Release",
        "--parallel",
    ]
    rc, out, _ = _run_cmd(build_cmd, ctx.root, timeout=timeout)
    outputs.append("=== build ===\n" + out)
    if rc != 0:
        return CheckResult(
            "FAIL",
            f"cmake build failed (exit {rc})",
            time.perf_counter() - start,
            "\n".join(outputs),
        )

    ctest_cmd = [
        ctest,
        "--test-dir",
        str(build_dir),
        "-C",
        "Release",
        "--output-on-failure",
    ]
    rc, out, _ = _run_cmd(ctest_cmd, ctx.root, timeout=timeout)
    outputs.append("=== ctest ===\n" + out)
    if rc != 0:
        return CheckResult(
            "FAIL",
            f"ctest failed (exit {rc})",
            time.perf_counter() - start,
            "\n".join(outputs),
        )
    elapsed = time.perf_counter() - start
    if verify_inventory:
        if cxx_standard is None:
            return CheckResult(
                "FAIL",
                "inventory check requires cxx_standard",
                time.perf_counter() - start,
                "\n".join(outputs),
            )
        inventory = _load_host_test_inventory()
        list_cmd = [
            ctest,
            "--test-dir",
            str(build_dir),
            "-C",
            "Release",
            "-N",
        ]
        rc_list, list_out, _ = _run_cmd(list_cmd, ctx.root, timeout=120)
        outputs.append("=== inventory ===\n" + list_out)
        if rc_list != 0:
            return CheckResult(
                "FAIL",
                f"ctest -N failed (exit {rc_list})",
                time.perf_counter() - start,
                "\n".join(outputs),
            )
        names = inventory.parse_ctest_names(list_out)
        missing = inventory.missing_required_tests(names)
        if missing:
            missing_modules = ", ".join(inventory.missing_modules(names)) or "unknown"
            outputs.append("missing required CTest(s): " + ", ".join(missing))
            return CheckResult(
                "FAIL",
                f"missing {len(missing)} required CTest(s) (modules: {missing_modules})",
                time.perf_counter() - start,
                "\n".join(outputs),
            )
        detail = (
            f"{detail_ctest(out)} "
            f"[C++{cxx_standard}, {len(inventory.REQUIRED_MODULE_TESTS)} modules, "
            f"{len(names)} registered]"
        )
        return CheckResult(
            "PASS", detail, time.perf_counter() - start, "\n".join(outputs)
        )
    return CheckResult("PASS", detail_ctest(out), elapsed, "\n".join(outputs))


def check_cpp_top_level(ctx: Context) -> CheckResult:
    return _cmake_suite(
        ctx,
        "top",
        ctx.root,
        cxx_standard=20,
        verify_inventory=True,
    )


def check_cpp_top_level_cxx17(ctx: Context) -> CheckResult:
    return _cmake_suite(
        ctx,
        "top-cxx17",
        ctx.root,
        cxx_standard=17,
        verify_inventory=True,
    )


def check_cpp_audio(ctx: Context) -> CheckResult:
    return _cmake_suite(ctx, "audio", ctx.root / "src" / "audio")


def check_cpp_video(ctx: Context) -> CheckResult:
    return _cmake_suite(ctx, "video", ctx.root / "tests" / "video")


def check_cpp_save(ctx: Context) -> CheckResult:
    cmake, ctest, _ninja = _find_cmake()
    if not cmake or not ctest:
        return CheckResult(
            "SKIP",
            f"cmake/ctest not found on PATH (cmake={cmake}, ctest={ctest})",
        )
    if not _find_cxx_compiler(include_msvc=True):
        return CheckResult(
            "SKIP",
            "no C++ compiler found on PATH (tried CXX, g++, clang++, c++, clang-cl, cl)",
        )
    return _cmd_check(
        ctx,
        [
            "tools/save/run_host_tests.py",
            "--build-dir",
            str(ctx.build_root / "save"),
            "--config",
            "Release",
        ],
        detail_fn=detail_save_tests,
        timeout=900,
    )


def check_cpp_input(ctx: Context) -> CheckResult:
    if not _find_cxx_compiler(include_msvc=False):
        return CheckResult(
            "SKIP",
            "no g++/clang++/c++ compiler found on PATH "
            "(tools/input/run_tests.py requires one of these)",
        )
    return _cmd_check(
        ctx,
        ["tools/input/run_tests.py", "--skip-python"],
        detail_fn=detail_input_tests,
        timeout=900,
    )


def check_ui_recovery(ctx: Context) -> CheckResult:
    return _cmd_check(
        ctx,
        ["tools/ui/validate_ui_recovery.py"],
        detail_fn=detail_ui_recovery,
        timeout=300,
    )


# ---------------------------------------------------------------------------
# Registry / CLI
# ---------------------------------------------------------------------------


def build_checks() -> List[Check]:
    return [
        # Static / repository-wide gates
        Check("py-compile", "static", "py_compile all repository Python files", check_py_compile),
        Check("json-files", "static", "Parse committed JSON and JSONL files", check_json_files),
        Check("markdown-reports", "static", "Markdown report gate (headings, bytes, unchecked boxes)", check_markdown_reports),
        Check("workflow-validator", "static", "Validate build-ps4.yml workflow invariants", check_workflow_validator),
        Check("ps-scripts-pwsh", "windows", "Parse fleet PowerShell scripts with pwsh 7 + agent-kit/board checks", check_ps_pwsh),
        Check("ps-scripts-winps51", "windows", "Parse fleet PowerShell scripts with Windows PowerShell 5.1", check_ps_winps51),
        # Python checkers / self-tests
        Check("asset-pipeline-gate", "python", "tools/assets/check_asset_pipeline.py metadata + determinism + reader gate", check_asset_pipeline_gate),
        Check("asset-pipeline-unittest", "python", "tests/assets/test_check_asset_pipeline.py gate metadata checks", check_asset_pipeline_unittest),
        Check("bar-state-machine-validate", "python", "tools/gameplay/bar_state_machine/validate_bar_state_machine.py recovered JSON + 46 trace vectors", check_bar_state_machine_validate),
        Check("bar-state-machine-unittest", "python", "tests/gameplay/test_bar_state_machine.py deterministic simulator trace tests", check_bar_state_machine_unittest),
        Check("build-manifest-unittest", "python", "tests/assets/test_build_manifest.py synthetic builder tests", check_build_manifest_unittest),
        Check("build-game-bundle-unittest", "python", "tests/assets/test_build_game_bundle.py orchestrator tests", check_build_game_bundle_unittest),
        Check("release-split-unittest", "python", "tests/ps4/test_release_split.py <2 GiB split/verify/join tests", check_release_split_unittest),
        Check("bundle-reference-unittest", "python", "tests/ps4/test_bundle_reference.py reference + extra staging + reproduce tests", check_bundle_reference_unittest),
        Check("dgpack-unittest", "python", "tools/assets/test_dgpack.py unit + fixture tests", check_dgpack_unittest),
        Check("dgpack-fixture-check", "python", "tools/assets/make_fixture.py --check", check_dgpack_fixture),
        Check("dgpack-verify-fixture", "python", "tools/assets/dgpack.py verify committed sample", check_dgpack_verify),
        Check("manifest-builder-fixtures", "python", "tools/assets/check_manifest_builder_fixtures.py deterministic e11 fixtures", check_manifest_builder_fixtures),
        Check("repo-hygiene-tests", "python", "tools/ci/test_audit_repo.py audit unit + injected integration tests", check_repo_hygiene_tests),
        Check("repo-hygiene-audit", "python", "tools/ci/audit_repo.py tree + history hygiene audit", check_repo_hygiene_audit),
        Check("asset-manifest-selftest", "python", "tools/ps4/selftest_validate_asset_manifest.py (20 checks)", check_asset_manifest_selftest),
        Check("asset-manifest-example", "python", "tools/ps4/validate_asset_manifest.py example manifest", check_asset_manifest_example),
        Check("audio-nid-verify", "python", "tools/audio/verify_ps4_audio_nids.py NID vectors", check_audio_nid),
        Check("iostore-utoc-selftest", "python", "tools/iostore/utoc_parser.py selftest (BLAKE3)", check_iostore_utoc_selftest),
        Check("decompress-probe-selftest", "python", "tools/ue5/decompress_probe.py self-test", check_decompress_probe_selftest),
        Check("input-manifest-unittest", "python", "tools/input/test_extract_manifest.py unittest", check_input_manifest_unittest),
        Check("ui-recovery-validate", "python", "tools/ui/validate_ui_recovery.py schema + coverage + determinism gate", check_ui_recovery),
        Check("parity-trace-unittest", "python", "tests/parity/test_trace_contract.py contract/samples/schema tests", check_parity_trace_unittest),
        Check("device-helper-selftest", "python", "scripts/ps4/device/selftest.py loopback integration", check_device_selftest),
        Check("parity-harness-tests", "python", "tests/parity p14 schema/diff/golden/runner unit tests", check_parity_harness_tests),
        Check("parity-gate", "python", "tools/parity/run_parity.py gate synthetic seed corpus + manifest", check_parity_gate),
        Check("placeholder-scan-tests", "python", "tools/qa/test_placeholder_scan.py rule/allowlist/gate tests", check_placeholder_scan_tests),
        Check("placeholder-gate", "python", "tools/qa/placeholder_scan.py --gate --strict-stale against analysis/placeholder_scan.json", check_placeholder_gate),
        # Original-cache-dependent verifiers
        Check("steaminput-manifest-check", "original", "extract_steaminput_manifest.py --check (needs originals)", check_steaminput_manifest),
        Check("iostore-package-index-verify", "original", "verify_package_index.py against source TOCs (needs originals)", check_iostore_verify_package_index),
        Check("pak-legacy-parse", "original", "pak_legacy_parser.py hash validation (needs originals)", check_pak_legacy_parse),
        Check("video-extract-verify", "original", "extract_videos.py --verify-only (needs extracted video cache)", check_video_extract_verify),
        Check("video-repak-crosscheck", "original", "verify_with_repak.py (needs repak + originals)", check_video_repak_crosscheck),
        Check("opengnm-evaluate", "original", "evaluate_opengnm.py static evaluation (needs third-party clones)", check_opengnm_evaluate),
        # Native C++ host suites
        Check("cpp-top-level-tests", "native", "CMake/CTest root all modules (C++20, inventory verified)", check_cpp_top_level),
        Check("cpp-top-level-tests-cxx17", "native", "CMake/CTest root all modules (C++17, inventory verified)", check_cpp_top_level_cxx17),
        Check("cpp-audio-tests", "native", "CMake/CTest src/audio mixer + WAV tests", check_cpp_audio),
        Check("cpp-video-tests", "native", "CMake/CTest tests/video DGFV codec tests", check_cpp_video),
        Check("cpp-save-tests", "native", "tools/save/run_host_tests.py persistence tests", check_cpp_save),
        Check("cpp-input-tests", "native", "tools/input/run_tests.py --skip-python C++ input tests", check_cpp_input),
    ]


def _print_output_block(output: str, max_lines: int = 30, indent: str = "    ") -> None:
    lines = [line.rstrip() for line in output.splitlines()]
    while lines and not lines[-1]:
        lines.pop()
    if len(lines) > max_lines:
        print(f"{indent}... ({len(lines) - max_lines} earlier line(s) omitted)")
        lines = lines[-max_lines:]
    for line in lines:
        print(f"{indent}| {line[:300]}")


def _print_failure_excerpt(output: str, indent: str = "    ", max_lines: int = 80) -> None:
    """Print failing test/assertion blocks plus the tail of captured output."""
    lines = [line.rstrip() for line in output.splitlines()]
    while lines and not lines[-1]:
        lines.pop()
    if not lines:
        print(f"{indent}| (no captured output)")
        return
    interesting: set[int] = set()
    for i, line in enumerate(lines):
        if FAILURE_LINE_RE.search(line):
            interesting.update(range(max(0, i - 1), min(len(lines), i + 4)))
        if "The following tests FAILED" in line:
            interesting.update(range(i, min(len(lines), i + 10)))
        if line.startswith("===") and line.endswith("==="):
            # Keep stage banners visible when a failed check concatenated output.
            interesting.add(i)
    tail = range(max(0, len(lines) - 25), len(lines))
    chosen = sorted(interesting | set(tail))[-max_lines:]
    omitted = 0
    prev = -2
    for idx in chosen:
        if idx != prev + 1:
            if omitted:
                print(f"{indent}...")
            omitted = 0
        print(f"{indent}| {lines[idx][:300]}")
        prev = idx


def _validate_build_root(root: Path, build_root: Path, clean: bool) -> None:
    try:
        br = build_root.resolve()
        rt = root.resolve()
    except OSError:
        return
    if br == rt or br in rt.parents:
        raise SystemExit(
            f"refusing to use build dir {build_root}: it contains the repository root"
        )
    if clean and build_root.exists():
        shutil.rmtree(build_root)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--root",
        default=None,
        help="repository root (default: two levels above this script)",
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="skip native C++ CMake/CTest suites (static + Python checks only)",
    )
    parser.add_argument(
        "--build-dir",
        default=None,
        help="build directory for native suites (default: <root>/build/verify-repo)",
    )
    parser.add_argument(
        "--clean",
        action="store_true",
        help="remove the build directory before running native suites",
    )
    parser.add_argument(
        "--json-out",
        default=None,
        help="write machine-readable results to this JSON file",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="print captured output for passing checks too (last 40 lines)",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="list check ids/categories/descriptions and exit",
    )
    args = parser.parse_args(argv)

    root = (
        Path(args.root).resolve()
        if args.root
        else Path(__file__).resolve().parents[2]
    )
    if not (root / "tools").is_dir():
        print(f"error: {root} does not look like the repository root", file=sys.stderr)
        return 2

    build_root = (
        Path(args.build_dir).resolve()
        if args.build_dir
        else root / "build" / "verify-repo"
    )

    checks = build_checks()
    if args.list:
        width = max(len(c.id) for c in checks) + 2
        for check in checks:
            print(f"{check.id:<{width}} [{check.category}] {check.description}")
        return 0

    _validate_build_root(root, build_root, args.clean)
    ctx = Context(
        root=root,
        python=sys.executable,
        build_root=build_root,
        quick=args.quick,
        clean=args.clean,
        verbose=args.verbose,
    )

    mode = "quick" if ctx.quick else "full"
    print(
        f"validate_repo: root={root} python={platform.python_version()} mode={mode} "
        f"checks={len(checks)}"
    )
    if not ctx.quick:
        print(f"native build dir: {build_root}")
    print()

    id_width = max(len(c.id) for c in checks) + 2
    results: List[Tuple[Check, CheckResult]] = []
    run_start = time.perf_counter()

    for check in checks:
        if ctx.quick and check.category == "native":
            result = CheckResult("SKIP", "skipped (--quick)", 0.0)
        else:
            check_start = time.perf_counter()
            try:
                result = check.fn(ctx)
            except Exception as exc:  # noqa: BLE001
                result = CheckResult(
                    "FAIL",
                    f"internal error: {type(exc).__name__}: {exc}",
                    time.perf_counter() - check_start,
                    traceback.format_exc(),
                )
            if result.elapsed <= 0.0:
                result.elapsed = time.perf_counter() - check_start
        results.append((check, result))
        print(
            f"[{result.status}] {check.id:<{id_width}} {result.detail} "
            f"({result.elapsed:.2f}s)",
            flush=True,
        )
        if result.status == "FAIL":
            if result.output.strip():
                _print_failure_excerpt(result.output)
            else:
                print("    | (no captured output)")
        elif ctx.verbose and result.output.strip():
            _print_output_block(result.output, max_lines=20)

    total_elapsed = time.perf_counter() - run_start
    passed = sum(1 for _c, r in results if r.status == "PASS")
    failed = sum(1 for _c, r in results if r.status == "FAIL")
    skipped = sum(1 for _c, r in results if r.status == "SKIP")
    total = len(results)

    print()
    print(
        f"Summary: {passed} passed, {failed} failed, {skipped} skipped "
        f"({total} checks, {total_elapsed:.1f}s)"
    )

    if args.json_out:
        payload = {
            "schema": "dgps4.validate-repo.v1",
            "root": str(root),
            "python": platform.python_version(),
            "mode": mode,
            "summary": {
                "total": total,
                "passed": passed,
                "failed": failed,
                "skipped": skipped,
                "elapsed_s": round(total_elapsed, 3),
            },
            "checks": [
                {
                    "id": check.id,
                    "category": check.category,
                    "description": check.description,
                    "status": result.status,
                    "detail": result.detail,
                    "elapsed_s": round(result.elapsed, 3),
                }
                for check, result in results
            ],
        }
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=True) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"JSON report: {out_path}")

    print(f"RESULT: {'PASS' if failed == 0 else 'FAIL'}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
