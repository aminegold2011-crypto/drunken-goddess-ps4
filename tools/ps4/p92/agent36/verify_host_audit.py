#!/usr/bin/env python3
"""p92 helper (agent-36): host build + CTest + strict entry audit evidence runner.

Deterministic, stdlib-only verification driver for task p92 (GNM-ON PS4 ELF
build, build-path tests & strict entry audit).  It does not modify the
application tree: it checks out/uses a candidate worktree, runs a clean host
MSVC + Ninja Release configure/build, the full CTest suite, the p28 helper
harnesses' own unit tests, the p28 source audit (`verify_p28.py source-audit`)
and the agent-16 strict entry audit (`entry_audit.py source`), plus optional
ELF / telemetry-log strict audits and the p91 helper verifier when a final
ELF or telemetry log is provided.  Everything is written to a single JSON
summary + Markdown report so the evidence can be committed.

Usage (Windows host, from any directory):

  python tools/ps4/p92/agent36/verify_host_audit.py run \
    --repo-root C:\\work\\wt-candidate --label candidate-sha \
    --out-dir C:\\work\\evidence \\
    --vcvars "C:\\Program Files\\Microsoft Visual Studio\\2022\\Enterprise\\VC\\Auxiliary\\Build\\vcvars64.bat" \
    --entry-audit C:\\work\\wt-a16\\tools\\ps4\\p28\\agent16\\entry_audit.py \
    [--elf C:\\work\\ps4-out\\drunken_goddess.elf] \
    [--telemetry-log C:\\work\\telemetry.log] \
    [--verify-p91 C:\\work\\wt-p91\\tools\\ps4\\p91\\verify_p91_entry.py] \
    [--toolchain-dir C:\\dgps4-a36\\toolchain] \
    [--report-only]

Exit codes: 0 all gated checks passed (or --report-only), 2 a gated check
failed, 1 usage/IO error.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Iterable

SCHEMA = "dg_p92_agent36_host_audit_v1"

DEFAULT_VCVARS = r"C:\Program Files\Microsoft Visual Studio\2022\Enterprise\VC\Auxiliary\Build\vcvars64.bat"
DEFAULT_LLVM_CLANG = r"C:\Program Files\LLVM\bin\clang.exe"

RE_CTEST_SUMMARY = re.compile(
    r"(\d+)% tests passed,\s+(\d+) tests failed out of (\d+)"
)
RE_CTEST_FAILED = re.compile(r"^\s*\d+\s*-\s*(\S.*?)\s+\(([^)]*)\)\s*$")
RE_CTEST_FAILED_VERBOSE = re.compile(
    r"^\s*\d+/\d+\s+Test\s+#\d+:\s+(\S+)\s+\.+\s*\*\*\*(?:Failed|Timeout|Exception|Not Run)"
)
RE_CTEST_TOTAL_TIME = re.compile(r"Total Test time \(real\)\s*=\s*([\d.]+)\s*sec")
RE_BUILD_STEP = re.compile(r"\[(\d+)/(\d+)\]")
RE_UNITTEST_RAN = re.compile(r"^Ran (\d+) tests? in ([\d.]+)s", re.MULTILINE)
RE_UNITTEST_FAILED = re.compile(r"^FAILED \((.*)\)", re.MULTILINE)


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def tail(text: str, limit: int = 4000) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    return "...(truncated)...\n" + text[-limit:]


def run_command(
    argv: list[str],
    log_path: Path | None = None,
    cwd: Path | None = None,
    timeout: int | None = None,
) -> dict[str, Any]:
    """Run argv (no shell), capture combined stdout/stderr, optionally tee to log."""
    started = time.time()
    try:
        proc = subprocess.run(
            argv,
            cwd=str(cwd) if cwd else None,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
        )
        rc = proc.returncode
        out = proc.stdout.decode("utf-8", errors="replace")
    except subprocess.TimeoutExpired as exc:
        rc = -9
        raw = exc.stdout or b""
        if isinstance(raw, str):
            raw = raw.encode("utf-8", errors="replace")
        out = raw.decode("utf-8", errors="replace") + f"\n[TIMEOUT after {timeout}s]\n"
    except OSError as exc:
        rc = -1
        out = f"[OSError: {exc}]\n"
    duration = round(time.time() - started, 3)
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(out, encoding="utf-8", errors="replace")
    return {
        "argv": argv,
        "rc": rc,
        "duration_s": duration,
        "log": str(log_path) if log_path is not None else None,
        "output": out,
        "tail": tail(out),
    }


def strip_output(record: dict[str, Any]) -> dict[str, Any]:
    """Copy a run record without the full captured output (for JSON summary)."""
    return {k: v for k, v in record.items() if k != "output"}


def write_vcvars_batch(scratch_dir: Path, name: str, vcvars: str, command: str) -> Path:
    """Write a tiny .cmd that initialises vcvars64 then runs `command`.

    Using a batch file avoids the Windows `subprocess` list-quoting quirk with
    `cmd /c call "path with spaces" && ...` (which silently exits with rc=1).
    """
    scratch_dir.mkdir(parents=True, exist_ok=True)
    batch = scratch_dir / name
    text = (
        "@echo off\r\n"
        f'call "{vcvars}" >nul 2>nul\r\n'
        "if errorlevel 1 exit /b 97\r\n"
        f"{command}\r\n"
        "exit /b %ERRORLEVEL%\r\n"
    )
    batch.write_text(text, encoding="ascii", errors="replace")
    return batch


def run_with_vcvars(
    vcvars: str,
    command: str,
    scratch_dir: Path,
    name: str,
    log_path: Path | None = None,
    timeout: int | None = None,
) -> dict[str, Any]:
    batch = write_vcvars_batch(scratch_dir, name, vcvars, command)
    return run_command(["cmd", "/c", str(batch)], log_path=log_path, timeout=timeout)


def quote(path: str | Path) -> str:
    s = str(path)
    if " " in s or "&" in s or "(" in s:
        return f'"{s}"'
    return s


# ---------------------------------------------------------------------------
# Log parsers
# ---------------------------------------------------------------------------

def parse_ctest(output: str) -> dict[str, Any]:
    """Parse the human CTest summary from `ctest --output-on-failure`."""
    summary = None
    for m in RE_CTEST_SUMMARY.finditer(output):
        summary = m
    result: dict[str, Any] = {
        "tests_total": None,
        "tests_failed": None,
        "percent_passed": None,
        "passed": False,
        "failed_names": [],
        "total_time_s": None,
    }
    if summary:
        result["percent_passed"] = int(summary.group(1))
        result["tests_failed"] = int(summary.group(2))
        result["tests_total"] = int(summary.group(3))
        result["passed"] = int(summary.group(2)) == 0 and int(summary.group(3)) > 0
    tm = RE_CTEST_TOTAL_TIME.search(output)
    if tm:
        result["total_time_s"] = float(tm.group(1))
    for line in output.splitlines():
        m = RE_CTEST_FAILED.match(line)
        if m:
            result["failed_names"].append(m.group(1).strip())
            continue
        m = RE_CTEST_FAILED_VERBOSE.match(line)
        if m:
            result["failed_names"].append(m.group(1).strip())
    return result


def parse_build_steps(output: str) -> dict[str, Any]:
    """Count ninja/make build steps and detect explicit build failures."""
    steps_done = 0
    steps_total = 0
    for m in RE_BUILD_STEP.finditer(output):
        done, total = int(m.group(1)), int(m.group(2))
        steps_total = max(steps_total, total)
        steps_done = max(steps_done, done)
    failed_lines = [
        line.strip()
        for line in output.splitlines()
        if line.startswith("FAILED:") or "ninja: build stopped" in line
    ]
    return {
        "steps_done": steps_done,
        "steps_total": steps_total,
        "failed_markers": failed_lines[:20],
        "failed_marker_count": len(failed_lines),
    }


def parse_unittest(output: str) -> dict[str, Any]:
    """Parse Python unittest stderr (`Ran N tests ... OK/FAILED`)."""
    ran = RE_UNITTEST_RAN.search(output)
    failed = RE_UNITTEST_FAILED.search(output)
    result = {
        "tests_run": int(ran.group(1)) if ran else None,
        "duration_s": float(ran.group(2)) if ran else None,
        "passed": bool(ran and not failed and "OK" in output),
        "failed_detail": failed.group(1).strip() if failed else None,
    }
    return result


def summarize_audit_json(data: Any) -> dict[str, Any]:
    """Normalize a verify_p28 / entry_audit / p91 verifier JSON result."""
    out: dict[str, Any] = {
        "passed": None,
        "checks_passed": 0,
        "checks_total": 0,
        "failed_checks": [],
        "checks": [],
    }
    if not isinstance(data, dict):
        return out
    checks = data.get("checks")
    if isinstance(checks, list):
        norm_checks = []
        for c in checks:
            if not isinstance(c, dict):
                continue
            item = {
                "name": str(c.get("name", "")),
                "ok": bool(c.get("ok", c.get("passed", False))),
                "detail": str(c.get("detail", "")),
            }
            norm_checks.append(item)
            if not item["ok"]:
                out["failed_checks"].append({"name": item["name"], "detail": item["detail"]})
        out["checks"] = norm_checks
        out["checks_total"] = len(norm_checks)
        out["checks_passed"] = sum(1 for c in norm_checks if c["ok"])
    else:
        if isinstance(data.get("checks_passed"), int):
            out["checks_passed"] = data["checks_passed"]
        if isinstance(data.get("checks_total"), int):
            out["checks_total"] = data["checks_total"]
        if isinstance(data.get("failed_checks"), list):
            for fc in data["failed_checks"]:
                if isinstance(fc, dict):
                    out["failed_checks"].append(
                        {"name": str(fc.get("name", "")), "detail": str(fc.get("detail", ""))}
                    )
                else:
                    out["failed_checks"].append({"name": str(fc), "detail": ""})
    if isinstance(data.get("passed"), bool):
        out["passed"] = data["passed"]
    elif out["checks_total"]:
        out["passed"] = out["checks_passed"] == out["checks_total"]
    if isinstance(data.get("schema"), str):
        out["schema"] = data["schema"]
    for key in ("command", "generated_utc"):
        if isinstance(data.get(key), str):
            out[key] = data[key]
    return out


def parse_build_info(path: Path) -> dict[str, str]:
    """Parse a `key=value` build-info.txt emitted by build-ps4-runtime.sh."""
    result: dict[str, str] = {}
    if not path.is_file():
        return result
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if "=" in line:
            k, _, v = line.partition("=")
            result[k.strip()] = v.strip()
    return result


# ---------------------------------------------------------------------------
# Audit runners
# ---------------------------------------------------------------------------

def run_json_audit(
    script: Path,
    args: list[str],
    out_json: Path,
    log_path: Path,
    timeout: int = 300,
) -> dict[str, Any]:
    """Run an audit script that writes JSON evidence, then normalize the JSON."""
    out_json.parent.mkdir(parents=True, exist_ok=True)
    if out_json.exists():
        out_json.unlink()
    rec = run_command([sys.executable, str(script), *args], log_path=log_path, timeout=timeout)
    entry: dict[str, Any] = {
        "script": str(script),
        "script_sha256": sha256_file(script) if script.is_file() else None,
        "rc": rec["rc"],
        "duration_s": rec["duration_s"],
        "log": rec["log"],
        "output_tail": rec["tail"],
        "json_path": str(out_json) if out_json.is_file() else None,
    }
    if out_json.is_file():
        try:
            data = json.loads(out_json.read_text(encoding="utf-8", errors="replace"))
            summary = summarize_audit_json(data)
            entry.update(summary)
            entry["json_sha256"] = sha256_file(out_json)
        except (OSError, json.JSONDecodeError) as exc:
            entry["passed"] = False
            entry["parse_error"] = str(exc)
    else:
        entry["passed"] = False
        entry["parse_error"] = "audit JSON output was not written"
    # Exit code 0/2 are the documented audit conventions; anything else is an error.
    entry["ok"] = bool(entry.get("passed")) and rec["rc"] == 0
    return entry


def tool_versions(vcvars: str, env: dict[str, str] | None = None) -> dict[str, str]:
    """Collect the versions of the tools used for this verification run."""
    versions: dict[str, str] = {
        "host_os": platform.platform(),
        "python": platform.python_version(),
    }
    scratch = Path(os.environ.get("TEMP", ".")) / "dg_p92_agent36"
    rec = run_with_vcvars(vcvars, "cl 2>&1", scratch, "probe_cl.cmd", timeout=60)
    m = re.search(r"Version ([\d.]+)", rec["output"])
    versions["msvc_cl"] = m.group(1) if m else "unavailable"
    for name, argv in (
        ("cmake", ["cmake", "--version"]),
        ("ninja", ["ninja", "--version"]),
        ("git", ["git", "--version"]),
    ):
        r = run_command(argv, timeout=30)
        first = r["output"].strip().splitlines()
        versions[name] = first[0].strip() if first and r["rc"] == 0 else "unavailable"
    clang = Path(DEFAULT_LLVM_CLANG)
    if clang.is_file():
        r = run_command([str(clang), "--version"], timeout=30)
        first = r["output"].strip().splitlines()
        versions["llvm_clang"] = first[0].strip() if first else "unavailable"
    return versions


def artifact_info(path: Path) -> dict[str, Any]:
    return {
        "path": str(path),
        "exists": path.is_file(),
        "bytes": path.stat().st_size if path.is_file() else None,
        "sha256": sha256_file(path) if path.is_file() else None,
    }


def toolchain_info(toolchain_dir: Path) -> dict[str, Any]:
    """Hash the key pinned toolchain files (for reproducibility evidence)."""
    markers = {
        "opengnm_psbc": toolchain_dir / "psbc-dist" / "opengnm-psbc.exe",
        "glslang": toolchain_dir / "glslang" / "bin" / "glslang.exe",
        "ps4_link_x": toolchain_dir / "OpenOrbis" / "PS4Toolchain" / "link.x",
        "ps4_crt1": toolchain_dir / "OpenOrbis" / "PS4Toolchain" / "lib" / "crt1.o",
        "psbc_openorbis_compat": toolchain_dir / "psbc-work" / "opengnm" / "include" / "gnmdriver.h",
    }
    out: dict[str, Any] = {}
    for name, path in markers.items():
        if path.is_file():
            out[name] = {
                "path": str(path),
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
        else:
            out[name] = {"path": str(path), "missing": True}
    info_txt = toolchain_dir / "psbc-dist" / "psbc-build-info.txt"
    if info_txt.is_file():
        out["psbc_build_info_sha256"] = sha256_file(info_txt)
    return out


# ---------------------------------------------------------------------------
# Main run flow
# ---------------------------------------------------------------------------

def repo_head(repo_root: Path) -> dict[str, Any]:
    rec = run_command(["git", "-C", str(repo_root), "rev-parse", "HEAD"], timeout=30)
    sha = rec["output"].strip() if rec["rc"] == 0 else None
    rec2 = run_command(["git", "-C", str(repo_root), "status", "--porcelain"], timeout=30)
    dirty = [l for l in rec2["output"].splitlines() if l.strip()]
    return {"sha": sha, "dirty_files": dirty[:20], "dirty_count": len(dirty)}


def build_section(
    args: argparse.Namespace, repo_root: Path, logs_dir: Path
) -> dict[str, Any]:
    build_dir = Path(args.build_dir).resolve()
    vcvars = args.vcvars
    jobs = args.jobs
    section: dict[str, Any] = {
        "build_dir": str(build_dir),
        "vcvars": vcvars,
        "jobs": jobs,
        "configure": None,
        "build": None,
        "ctest": None,
    }
    if not args.skip_configure:
        if build_dir.exists():
            shutil.rmtree(build_dir, ignore_errors=True)
        cmd = (
            f"cmake -S {quote(repo_root)} -B {quote(build_dir)} -G Ninja "
            f"-DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON"
        )
        rec = run_with_vcvars(
            vcvars, cmd, logs_dir, "step-configure.cmd",
            log_path=logs_dir / "host-configure.log", timeout=600,
        )
        section["configure"] = {
            **strip_output(rec),
            "ok": rec["rc"] == 0,
        }
    if not args.skip_build:
        cmd = f"cmake --build {quote(build_dir)} --parallel {jobs}"
        rec = run_with_vcvars(
            vcvars, cmd, logs_dir, "step-build.cmd",
            log_path=logs_dir / "host-build.log", timeout=3600,
        )
        parsed = parse_build_steps(rec["output"])
        section["build"] = {
            **strip_output(rec),
            **parsed,
            "ok": rec["rc"] == 0 and parsed["failed_marker_count"] == 0,
        }
    if not args.skip_ctest:
        cmd = (
            f"ctest --test-dir {quote(build_dir)} --output-on-failure "
            f"--timeout {args.ctest_timeout}"
        )
        rec = run_with_vcvars(
            vcvars, cmd, logs_dir, "step-ctest.cmd",
            log_path=logs_dir / "host-ctest.log", timeout=7200,
        )
        parsed = parse_ctest(rec["output"])
        section["ctest"] = {
            **strip_output(rec),
            **parsed,
            "ok": rec["rc"] == 0 and bool(parsed["passed"]),
        }
    return section


def unittest_section(
    name: str, script: Path | None, logs_dir: Path, timeout: int = 300
) -> dict[str, Any]:
    if script is None or not script.is_file():
        return {"name": name, "script": str(script) if script else None, "ok": False,
                "error": "unit test script not found"}
    rec = run_command(
        [sys.executable, str(script)], log_path=logs_dir / f"unit-{name}.log", timeout=timeout
    )
    parsed = parse_unittest(rec["output"])
    return {
        "name": name,
        "script": str(script),
        "rc": rec["rc"],
        "duration_s": rec["duration_s"],
        "log": rec["log"],
        **parsed,
        "ok": rec["rc"] == 0 and bool(parsed["passed"]),
    }


def run(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo_root).resolve()
    if not (repo_root / "CMakeLists.txt").is_file():
        print(f"error: --repo-root {repo_root} does not contain CMakeLists.txt", file=sys.stderr)
        return 1
    out_dir = Path(args.out_dir).resolve()
    logs_dir = out_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    out_json = Path(args.out_json).resolve() if args.out_json else out_dir / "host_audit.json"
    out_md = Path(args.out_md).resolve() if args.out_md else out_dir / "host_audit.md"

    head = repo_head(repo_root)
    started_utc = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    summary: dict[str, Any] = {
        "schema": SCHEMA,
        "label": args.label or (head["sha"] or "unknown")[:12],
        "generated_utc": started_utc,
        "repo_root": str(repo_root),
        "repo": head,
        "versions": tool_versions(args.vcvars),
        "host": build_section(args, repo_root, logs_dir),
        "unit_tests": [],
        "source_audits": {},
        "elf_audits": {},
        "state_audits": {},
        "artifacts": {},
        "gates": {},
    }

    # --- harness unit tests -------------------------------------------------
    vp28 = (
        Path(args.verify_p28).resolve()
        if args.verify_p28
        else repo_root / "tools" / "ps4" / "p28" / "verify_p28.py"
    )
    entry_audit = Path(args.entry_audit).resolve() if args.entry_audit else None
    if entry_audit is None:
        cand = repo_root / "tools" / "ps4" / "p28" / "agent16" / "entry_audit.py"
        if cand.is_file():
            entry_audit = cand

    vp28_tests = vp28.parent / "test_verify_p28.py"
    if vp28_tests.is_file():
        summary["unit_tests"].append(
            unittest_section("verify_p28_tests", vp28_tests, logs_dir)
        )
    if entry_audit is not None:
        ea_tests = entry_audit.parent / "test_entry_audit.py"
        if ea_tests.is_file():
            summary["unit_tests"].append(
                unittest_section("entry_audit_tests", ea_tests, logs_dir)
            )
    p91_verifier = Path(args.verify_p91).resolve() if args.verify_p91 else None
    if p91_verifier is not None and p91_verifier.is_file():
        p91_tests = p91_verifier.parent / "test_verify_p91_entry.py"
        if p91_tests.is_file():
            summary["unit_tests"].append(
                unittest_section("verify_p91_tests", p91_tests, logs_dir)
            )

    # --- source audits ------------------------------------------------------
    if vp28.is_file():
        summary["source_audits"]["verify_p28"] = run_json_audit(
            vp28,
            ["source-audit", "--repo-root", str(repo_root), "--out", str(logs_dir / "source_verify_p28.json")],
            logs_dir / "source_verify_p28.json",
            logs_dir / "source_verify_p28.log",
        )
    else:
        summary["source_audits"]["verify_p28"] = {
            "ok": False, "error": f"verify_p28.py not found: {vp28}"
        }
    if entry_audit is not None and entry_audit.is_file():
        summary["source_audits"]["entry_audit"] = run_json_audit(
            entry_audit,
            ["source", "--repo-root", str(repo_root), "--out", str(logs_dir / "source_entry_audit.json")],
            logs_dir / "source_entry_audit.json",
            logs_dir / "source_entry_audit.log",
        )
    else:
        summary["source_audits"]["entry_audit"] = {
            "ok": False, "error": "--entry-audit (agent-16 entry_audit.py) not provided/found"
        }

    # --- optional ELF audits ------------------------------------------------
    if args.elf:
        elf_path = Path(args.elf).resolve()
        summary["artifacts"]["elf"] = artifact_info(elf_path)
        build_info_path = None
        if args.build_info:
            build_info_path = Path(args.build_info).resolve()
        else:
            cand = elf_path.parent / "build-info.txt"
            if cand.is_file():
                build_info_path = cand
        if build_info_path is not None and build_info_path.is_file():
            bi = parse_build_info(build_info_path)
            summary["artifacts"]["build_info"] = {
                "path": str(build_info_path),
                "sha256": sha256_file(build_info_path),
                "values": bi,
            }
            elf = summary["artifacts"]["elf"]
            summary["artifacts"]["build_info_matches_elf"] = {
                "sha256_match": bi.get("elf_sha256") == elf["sha256"],
                "bytes_match": bi.get("elf_bytes") == str(elf["bytes"]),
            }
        if elf_path.is_file():
            summary["elf_audits"]["verify_p28"] = run_json_audit(
                vp28,
                ["elf-audit", "--elf", str(elf_path), "--profile", "p28",
                 "--out", str(logs_dir / "elf_verify_p28.json")],
                logs_dir / "elf_verify_p28.json",
                logs_dir / "elf_verify_p28.log",
            )
            if entry_audit is not None and entry_audit.is_file():
                summary["elf_audits"]["entry_audit"] = run_json_audit(
                    entry_audit,
                    ["elf", "--elf", str(elf_path), "--out", str(logs_dir / "elf_entry_audit.json")],
                    logs_dir / "elf_entry_audit.json",
                    logs_dir / "elf_entry_audit.log",
                )
        else:
            summary["elf_audits"]["error"] = f"ELF not found: {elf_path}"

    # --- optional telemetry state audits ------------------------------------
    if args.telemetry_log:
        log = Path(args.telemetry_log).resolve()
        summary["artifacts"]["telemetry_log"] = artifact_info(log)
        if log.is_file():
            summary["state_audits"]["verify_p28"] = run_json_audit(
                vp28,
                ["state-audit", "--log", str(log), "--out", str(logs_dir / "state_verify_p28.json")],
                logs_dir / "state_verify_p28.json",
                logs_dir / "state_verify_p28.log",
            )
            if entry_audit is not None and entry_audit.is_file():
                summary["state_audits"]["entry_audit"] = run_json_audit(
                    entry_audit,
                    ["state", "--log", str(log), "--out", str(logs_dir / "state_entry_audit.json")],
                    logs_dir / "state_entry_audit.json",
                    logs_dir / "state_entry_audit.log",
                )
        else:
            summary["state_audits"]["error"] = f"telemetry log not found: {log}"

    # --- optional p91 verifier ---------------------------------------------
    if p91_verifier is not None:
        if p91_verifier.is_file():
            p91_args = ["verify", "--repo-root", str(repo_root)]
            if args.telemetry_log and Path(args.telemetry_log).is_file():
                p91_args += ["--log", str(Path(args.telemetry_log).resolve())]
            if args.elf and Path(args.elf).is_file():
                p91_args += ["--elf", str(Path(args.elf).resolve())]
            p91_args += ["--out", str(logs_dir / "verify_p91.json")]
            if entry_audit is not None and entry_audit.is_file():
                p91_args += [
                    "--strict-script", str(entry_audit),
                    "--strict-out", str(logs_dir / "verify_p91_strict.json"),
                ]
            summary["p91_verifier"] = run_json_audit(
                p91_verifier, p91_args, logs_dir / "verify_p91.json", logs_dir / "verify_p91.log"
            )
        else:
            summary["p91_verifier"] = {"ok": False, "error": f"not found: {p91_verifier}"}

    if args.toolchain_dir:
        summary["toolchain"] = toolchain_info(Path(args.toolchain_dir).resolve())

    # --- gates --------------------------------------------------------------
    gates: dict[str, bool] = {}
    host = summary["host"]
    if host.get("configure") is not None:
        gates["host_configure"] = bool(host["configure"]["ok"])
    if host.get("build") is not None:
        gates["host_build"] = bool(host["build"]["ok"])
    if host.get("ctest") is not None:
        gates["host_ctest"] = bool(host["ctest"]["ok"])
    for ut in summary["unit_tests"]:
        gates[f"unit:{ut['name']}"] = bool(ut.get("ok"))
    for name, audit in summary["source_audits"].items():
        gates[f"source:{name}"] = bool(audit.get("ok"))
    for name, audit in summary["elf_audits"].items():
        if isinstance(audit, dict):
            gates[f"elf:{name}"] = bool(audit.get("ok"))
    for name, audit in summary["state_audits"].items():
        if isinstance(audit, dict):
            gates[f"state:{name}"] = bool(audit.get("ok"))
    if isinstance(summary.get("p91_verifier"), dict):
        gates["p91_verifier"] = bool(summary["p91_verifier"].get("ok"))
    if "build_info_matches_elf" in summary["artifacts"]:
        m = summary["artifacts"]["build_info_matches_elf"]
        gates["elf_build_info_match"] = bool(m["sha256_match"] and m["bytes_match"])
    summary["gates"] = gates
    summary["overall_pass"] = all(gates.values()) and bool(gates)
    summary["failed_gates"] = [k for k, v in gates.items() if not v]

    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    out_md.write_text(render_markdown(summary), encoding="utf-8")

    print(f"repo: {head['sha']} dirty={head['dirty_count']}")
    for k, v in gates.items():
        print(f"  [{'PASS' if v else 'FAIL'}] {k}")
    print(f"overall_pass={summary['overall_pass']} json={out_json}")
    if args.report_only:
        return 0
    return 0 if summary["overall_pass"] else 2


def render_markdown(s: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append(f"# p92 agent-36 host/build/audit evidence — {s['label']}")
    lines.append("")
    lines.append(f"- Generated: {s['generated_utc']}")
    lines.append(f"- Repo: `{s['repo_root']}` @ `{s['repo'].get('sha')}` "
                 f"(dirty files: {s['repo'].get('dirty_count')})")
    lines.append(f"- Overall pass: **{s['overall_pass']}**")
    if s.get("failed_gates"):
        lines.append(f"- Failed gates: {', '.join(s['failed_gates'])}")
    lines.append("")
    lines.append("## Tool versions")
    lines.append("")
    for k, v in s.get("versions", {}).items():
        lines.append(f"- {k}: {v}")
    lines.append("")
    host = s.get("host", {})
    lines.append("## Host build + CTest")
    lines.append("")
    if host.get("configure"):
        c = host["configure"]
        lines.append(f"- Configure: rc={c['rc']} duration={c['duration_s']}s")
    if host.get("build"):
        b = host["build"]
        lines.append(f"- Build: rc={b['rc']} steps={b['steps_done']}/{b['steps_total']} "
                     f"failed_markers={b['failed_marker_count']} duration={b['duration_s']}s")
    if host.get("ctest"):
        t = host["ctest"]
        lines.append(f"- CTest: rc={t['rc']} {t['percent_passed']}% passed, "
                     f"{t['tests_failed']} failed out of {t['tests_total']} "
                     f"(total {t['total_time_s']}s)")
        if t["failed_names"]:
            lines.append(f"- Failed tests: {', '.join(t['failed_names'])}")
    lines.append("")
    if s.get("unit_tests"):
        lines.append("## Harness unit tests")
        lines.append("")
        for ut in s["unit_tests"]:
            lines.append(f"- {ut['name']}: {'PASS' if ut.get('ok') else 'FAIL'} "
                         f"tests={ut.get('tests_run')} duration={ut.get('duration_s')}s")
        lines.append("")
    lines.append("## Source audits")
    lines.append("")
    for name, audit in s.get("source_audits", {}).items():
        lines.append(f"- {name}: {'PASS' if audit.get('ok') else 'FAIL'} "
                     f"{audit.get('checks_passed')}/{audit.get('checks_total')} rc={audit.get('rc')}")
        for fc in audit.get("failed_checks", []):
            lines.append(f"  - FAIL `{fc['name']}`: {fc['detail']}")
    lines.append("")
    if s.get("elf_audits"):
        lines.append("## ELF audits")
        lines.append("")
        for name, audit in s["elf_audits"].items():
            if not isinstance(audit, dict):
                continue
            lines.append(f"- {name}: {'PASS' if audit.get('ok') else 'FAIL'} "
                         f"{audit.get('checks_passed')}/{audit.get('checks_total')} rc={audit.get('rc')}")
            for fc in audit.get("failed_checks", []):
                lines.append(f"  - FAIL `{fc['name']}`: {fc['detail']}")
        lines.append("")
    if s.get("state_audits"):
        lines.append("## Telemetry state audits")
        lines.append("")
        for name, audit in s["state_audits"].items():
            if not isinstance(audit, dict):
                continue
            lines.append(f"- {name}: {'PASS' if audit.get('ok') else 'FAIL'} "
                         f"{audit.get('checks_passed')}/{audit.get('checks_total')} rc={audit.get('rc')}")
            for fc in audit.get("failed_checks", []):
                lines.append(f"  - FAIL `{fc['name']}`: {fc['detail']}")
        lines.append("")
    if s.get("p91_verifier"):
        p = s["p91_verifier"]
        lines.append("## p91 verifier")
        lines.append("")
        lines.append(f"- {'PASS' if p.get('ok') else 'FAIL'} "
                     f"{p.get('checks_passed')}/{p.get('checks_total')} rc={p.get('rc')}")
        for fc in p.get("failed_checks", []):
            lines.append(f"  - FAIL `{fc['name']}`: {fc['detail']}")
        lines.append("")
    if s.get("artifacts"):
        lines.append("## Artifacts")
        lines.append("")
        for name, art in s["artifacts"].items():
            if isinstance(art, dict) and "sha256" in art:
                lines.append(f"- {name}: {art.get('bytes')} bytes sha256 `{art.get('sha256')}` "
                             f"({art.get('path')})")
            elif isinstance(art, dict) and "values" in art:
                lines.append(f"- {name}: sha256 `{art.get('sha256')}` ({art.get('path')})")
            elif isinstance(art, dict) and "sha256_match" in art:
                lines.append(f"- build-info match: sha256={art['sha256_match']} bytes={art['bytes_match']}")
        lines.append("")
    if s.get("toolchain"):
        lines.append("## Toolchain hashes")
        lines.append("")
        for name, info in s["toolchain"].items():
            if isinstance(info, dict) and "sha256" in info:
                lines.append(f"- {name}: {info['bytes']} bytes sha256 `{info['sha256']}`")
            elif isinstance(info, dict) and info.get("missing"):
                lines.append(f"- {name}: MISSING ({info['path']})")
        lines.append("")
    lines.append("## Gates")
    lines.append("")
    for k, v in s.get("gates", {}).items():
        lines.append(f"- {'PASS' if v else 'FAIL'} `{k}`")
    lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    r = sub.add_parser("run", help="run host build + tests + audits for one candidate tree")
    r.add_argument("--repo-root", required=True)
    r.add_argument("--label", default=None)
    r.add_argument("--out-dir", required=True)
    r.add_argument("--build-dir", default=None)
    r.add_argument("--out-json", default=None)
    r.add_argument("--out-md", default=None)
    r.add_argument("--vcvars", default=DEFAULT_VCVARS)
    r.add_argument("--jobs", type=int, default=4)
    r.add_argument("--ctest-timeout", type=int, default=300)
    r.add_argument("--skip-configure", action="store_true")
    r.add_argument("--skip-build", action="store_true")
    r.add_argument("--skip-ctest", action="store_true")
    r.add_argument("--verify-p28", default=None)
    r.add_argument("--entry-audit", default=None)
    r.add_argument("--verify-p91", default=None)
    r.add_argument("--elf", default=None)
    r.add_argument("--build-info", default=None)
    r.add_argument("--telemetry-log", default=None)
    r.add_argument("--toolchain-dir", default=None)
    r.add_argument("--report-only", action="store_true",
                   help="always exit 0 after writing evidence (for baseline runs)")
    r.set_defaults(func=run)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if getattr(args, "build_dir", "x") is None:
        args.build_dir = str(Path(args.out_dir).resolve() / "host-build")
    rc = args.func(args)
    return rc


if __name__ == "__main__":
    sys.exit(main())
