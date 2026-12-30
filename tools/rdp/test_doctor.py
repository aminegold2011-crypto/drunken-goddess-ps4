#!/usr/bin/env python3
"""Offline/self-test harness for tools/rdp/doctor.ps1.

Runs doctor.ps1 under every available PowerShell host (Windows PowerShell 5.1
and PowerShell 7+ pwsh on Windows) and checks:
  * clean AST parse (0 parser errors)
  * JSON schema/fields, required tool names, missing-tool install hints
  * text output has FOUND/MISSING/SUMMARY sections
  * cross-host parity of found/version state
  * -Require success/missing/unknown exit codes
  * -OutputPath and -Format Both
  * no secret leakage: fake secret environment values never appear in output
  * committed sample report (if present) matches schema

Usage:
  python tools/rdp/test_doctor.py [-v]

Exit code 0 when all tests pass, 1 otherwise.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCTOR = ROOT / "tools" / "rdp" / "doctor.ps1"
SAMPLE = ROOT / "docs" / "rdp" / "samples" / "agent-44.json"
SCHEMA = "dgps4.rdp_tool_doctor.v1"

CORE_TOOLS = [
    "git", "python", "node", "npm", "java", "ghidra", "rea", "radare2",
    "llvm-objdump", "dotnet", "ffmpeg", "7zip", "cmake", "clang", "cl",
    "winget", "choco", "scoop",
]

FORBIDDEN_SOURCE_STRINGS = [
    "PROJECT_TOKEN", "GITHUB_TOKEN", "id_ed25519", "credential.helper",
    "git config --list", "PRIVATE KEY",
]

SECRET_SENTINELS = [
    "DGPS4_DOCTOR_SECRET_SENTINEL_8f3a1c9d",
    "ghp_FAKE0000000000000000000000000000000000",
    "sk-fake-doctor-secret-00000000000000000000",
]


class Results:
    def __init__(self, verbose: bool = False):
        self.passed = 0
        self.failed = 0
        self.verbose = verbose

    def check(self, cond: bool, label: str, detail: str = "") -> None:
        if cond:
            self.passed += 1
            if self.verbose:
                print(f"PASS  {label}")
        else:
            self.failed += 1
            print(f"FAIL  {label}" + (f" :: {detail}" if detail else ""))


def find_hosts() -> list[tuple[str, str]]:
    hosts: list[tuple[str, str]] = []
    if os.name == "nt":
        p = shutil.which("powershell") or shutil.which("powershell.exe")
        if not p:
            default = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
            if default.exists():
                p = str(default)
        if p:
            hosts.append(("ps51", p))
        p = shutil.which("pwsh") or shutil.which("pwsh.exe")
        if p:
            hosts.append(("pwsh", p))
    else:
        p = shutil.which("pwsh")
        if p:
            hosts.append(("pwsh", p))
    return hosts


def run_ps(host_exe: str, args: list[str], cwd: Path, env_extra: dict[str, str] | None = None, timeout: int = 180):
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    cmd = [host_exe, "-NoProfile"]
    if host_exe.lower().endswith("powershell.exe"):
        cmd += ["-ExecutionPolicy", "Bypass"]
    cmd += args
    proc = subprocess.run(cmd, cwd=str(cwd), env=env, capture_output=True, timeout=timeout)
    out = proc.stdout.decode("utf-8-sig", errors="replace")
    err = proc.stderr.decode("utf-8-sig", errors="replace")
    return proc.returncode, out, err


def parse_ast(host_exe: str, cwd: Path) -> tuple[int, str]:
    ps_path = str(DOCTOR).replace("'", "''")
    script = (
        "$errs=$null; $toks=$null; "
        f"[void][System.Management.Automation.Language.Parser]::ParseFile('{ps_path}',[ref]$toks,[ref]$errs); "
        "if ($errs.Count -gt 0) { $errs | ForEach-Object { Write-Output $_.Message }; exit 1 } "
        "Write-Output ('PARSE_OK tokens=' + $toks.Count); exit 0"
    )
    rc, out, err = run_ps(host_exe, ["-Command", script], cwd, timeout=60)
    return rc, (out + err).strip()


def validate_report(rep: dict, res: Results, tag: str) -> None:
    res.check(rep.get("schema") == SCHEMA, f"{tag}: schema == {SCHEMA}", str(rep.get("schema")))
    for key in ("generated_at_utc", "host", "agent", "platform", "summary", "warnings", "tools"):
        res.check(key in rep, f"{tag}: top-level key '{key}' present")
    plat = rep.get("platform", {})
    for key in ("os", "powershell", "powershell_edition", "is_windows"):
        res.check(key in plat, f"{tag}: platform.{key} present")
    tools = rep.get("tools", [])
    names = [t.get("name") for t in tools]
    res.check(len(tools) >= len(CORE_TOOLS), f"{tag}: tools count >= {len(CORE_TOOLS)}", str(len(tools)))
    for name in CORE_TOOLS:
        res.check(name in names, f"{tag}: core tool '{name}' listed")
    res.check(len(names) == len(set(names)), f"{tag}: tool names unique")
    allowed_sources = {"path", "search", "missing"}
    for t in tools:
        n = t.get("name", "?")
        for key in ("name", "category", "required", "found", "path", "version", "source"):
            res.check(key in t, f"{tag}: tool {n} has field '{key}'")
        res.check(isinstance(t.get("required"), bool), f"{tag}: tool {n} required is bool")
        res.check(t.get("source") in allowed_sources, f"{tag}: tool {n} source valid", str(t.get("source")))
        if t.get("found"):
            res.check(bool(t.get("path")), f"{tag}: found tool {n} has path")
            res.check(bool(t.get("version")), f"{tag}: found tool {n} has version")
            res.check("install_hint" not in t, f"{tag}: found tool {n} has no install_hint")
        else:
            res.check(t.get("path") is None and t.get("version") is None, f"{tag}: missing tool {n} has null path/version")
            hint = t.get("install_hint", "")
            res.check(isinstance(hint, str) and len(hint.strip()) >= 15, f"{tag}: missing tool {n} has install_hint", repr(hint))
            res.check(t.get("source") == "missing", f"{tag}: missing tool {n} source == missing")
    s = rep.get("summary", {})
    req = [t for t in tools if t.get("required")]
    opt = [t for t in tools if not t.get("required")]
    found = [t for t in tools if t.get("found")]
    missing_req = [t["name"] for t in req if not t.get("found")]
    res.check(s.get("required_total") == len(req), f"{tag}: summary.required_total matches", f"{s.get('required_total')} vs {len(req)}")
    res.check(s.get("required_found") == len(req) - len(missing_req), f"{tag}: summary.required_found matches")
    res.check(s.get("optional_total") == len(opt), f"{tag}: summary.optional_total matches")
    res.check(s.get("total") == len(tools), f"{tag}: summary.total matches")
    res.check(s.get("found") == len(found), f"{tag}: summary.found matches")
    res.check(s.get("missing") == len(tools) - len(found), f"{tag}: summary.missing matches")
    res.check(sorted(s.get("required_missing", [])) == sorted(missing_req), f"{tag}: summary.required_missing matches")
    res.check(isinstance(rep.get("warnings"), list), f"{tag}: warnings is list")


def required_names_missing(tools: list[dict]) -> list[str]:
    return [t["name"] for t in tools if t.get("required") and not t.get("found")]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()
    res = Results(args.verbose)

    res.check(DOCTOR.exists(), f"doctor script exists: {DOCTOR}")
    if not DOCTOR.exists():
        print("RESULT: FAIL (doctor script missing)")
        return 1
    src = DOCTOR.read_text(encoding="utf-8")
    for bad in FORBIDDEN_SOURCE_STRINGS:
        res.check(bad not in src, f"source does not reference sensitive token/secret pattern '{bad}'")
    res.check("RawOutput" not in src, "source never emits raw tool output field")

    hosts = find_hosts()
    res.check(len(hosts) >= 1, "at least one PowerShell host found", str(hosts))
    if not hosts:
        print("RESULT: FAIL (no PowerShell host)")
        return 1

    secret_env = {
        "PROJECT_TOKEN": SECRET_SENTINELS[0],
        "GITHUB_TOKEN": SECRET_SENTINELS[1],
        "DGPS4_DOCTOR_TEST_SECRET": SECRET_SENTINELS[2],
    }

    json_reports: dict[str, dict] = {}
    with tempfile.TemporaryDirectory(prefix="dgps4_doctor_test_") as td:
        tmp = Path(td)
        for tag, host_exe in hosts:
            rc, ast_out = parse_ast(host_exe, tmp)
            res.check(rc == 0 and "PARSE_OK" in ast_out, f"{tag}: AST parse clean", ast_out[:300])

            # JSON
            rc, out, err = run_ps(host_exe, ["-File", str(DOCTOR), "-Format", "Json"], tmp, secret_env)
            res.check(rc == 0, f"{tag}: JSON run exit 0", f"rc={rc} err={err[:200]}")
            rep = None
            try:
                rep = json.loads(out)
            except Exception as exc:  # noqa: BLE001
                res.check(False, f"{tag}: JSON parses", f"{exc}; head={out[:200]!r}")
            if rep is not None:
                json_reports[tag] = rep
                validate_report(rep, res, tag)
            for sentinel in SECRET_SENTINELS:
                res.check(sentinel not in out and sentinel not in err, f"{tag}: JSON output does not leak fake secret env value")

            # Text
            rc, out_t, err_t = run_ps(host_exe, ["-File", str(DOCTOR), "-Format", "Text"], tmp, secret_env)
            res.check(rc == 0, f"{tag}: text run exit 0", f"rc={rc}")
            for marker in ("DGPS4 RDP tool doctor", "FOUND:", "MISSING:", "SUMMARY:"):
                res.check(marker in out_t, f"{tag}: text output contains '{marker}'")
            res.check("[ok]" in out_t, f"{tag}: text shows found markers")
            for sentinel in SECRET_SENTINELS:
                res.check(sentinel not in out_t and sentinel not in err_t, f"{tag}: text output does not leak fake secret env value")

            # Both + OutputPath
            out_file = tmp / f"report_{tag}.txt"
            rc, out_b, err_b = run_ps(host_exe, ["-File", str(DOCTOR), "-Format", "Both", "-OutputPath", str(out_file)], tmp, secret_env)
            res.check(rc == 0, f"{tag}: Both/-OutputPath exit 0", f"rc={rc} err={err_b[:200]}")
            res.check(out_file.exists(), f"{tag}: OutputPath file written")
            if out_file.exists():
                ftxt = out_file.read_text(encoding="utf-8-sig")
                res.check("DGPS4 RDP tool doctor" in ftxt and "--- JSON ---" in ftxt, f"{tag}: Both file has text + JSON sections")
                try:
                    jpart = ftxt.split("--- JSON ---\n", 1)[1]
                    jrep = json.loads(jpart)
                    res.check(jrep.get("schema") == SCHEMA, f"{tag}: OutputPath JSON section valid")
                except Exception as exc:  # noqa: BLE001
                    res.check(False, f"{tag}: OutputPath JSON section parses", str(exc))

            # Require: git/python should exist (doctor + harness need them)
            rc, out_r, err_r = run_ps(host_exe, ["-File", str(DOCTOR), "-Format", "Json", "-Require", "git,python"], tmp, secret_env)
            res.check(rc == 0, f"{tag}: -Require git,python exit 0", f"rc={rc} err={err_r[:200]}")
            try:
                rrep = json.loads(out_r)
                res.check(rrep.get("require", {}).get("exit_code") == 0, f"{tag}: require exit_code 0 recorded")
            except Exception as exc:  # noqa: BLE001
                res.check(False, f"{tag}: -Require JSON parses", str(exc))

            # Require alias: 7z -> 7zip (present on these hosts)
            rc, out_a, err_a = run_ps(host_exe, ["-File", str(DOCTOR), "-Format", "Json", "-Require", "7z"], tmp, secret_env)
            res.check(rc == 0, f"{tag}: -Require alias 7z resolves to 7zip and exits 0", f"rc={rc} err={err_a[:200]}")

            # Require unknown -> exit 3
            rc, out_u, err_u = run_ps(host_exe, ["-File", str(DOCTOR), "-Format", "Json", "-Require", "definitely_not_a_real_tool_xyz"], tmp, secret_env)
            res.check(rc == 3, f"{tag}: -Require unknown exits 3", f"rc={rc}")
            res.check("unknown tool" in err_u.lower(), f"{tag}: unknown require message on stderr", err_u[:200])

            # Require missing -> exit 2 (pick first missing tool from this host's report)
            if rep is not None:
                miss = required_names_missing(rep["tools"]) or rep["summary"].get("optional_missing") or []
                if miss:
                    rc, out_m, err_m = run_ps(host_exe, ["-File", str(DOCTOR), "-Format", "Json", "-Require", miss[0]], tmp, secret_env)
                    res.check(rc == 2, f"{tag}: -Require missing tool '{miss[0]}' exits 2", f"rc={rc}")
                    res.check("missing" in err_m.lower(), f"{tag}: missing require message on stderr", err_m[:200])
                else:
                    res.check(True, f"{tag}: -Require missing check skipped (all tools present)")

        # Cross-host parity (pwsh vs ps51 on Windows)
        if len(json_reports) >= 2:
            keys = list(json_reports.keys())
            a, b = json_reports[keys[0]], json_reports[keys[1]]
            ma = {t["name"]: (t["found"], t.get("version")) for t in a["tools"]}
            mb = {t["name"]: (t["found"], t.get("version")) for t in b["tools"]}
            diffs = {k: (ma.get(k), mb.get(k)) for k in ma if ma.get(k) != mb.get(k)}
            res.check(not diffs, f"cross-host parity {keys[0]} vs {keys[1]} (found/version)", str(diffs))

    # Committed sample report
    if SAMPLE.exists():
        try:
            sample = json.loads(SAMPLE.read_text(encoding="utf-8-sig"))
            validate_report(sample, res, "sample")
            res.check(sample.get("agent") == "agent-44", "sample: agent == agent-44", str(sample.get("agent")))
        except Exception as exc:  # noqa: BLE001
            res.check(False, "sample: parses and validates", str(exc))
    else:
        print(f"NOTE  sample report not present yet: {SAMPLE}")

    print(f"RESULT: {res.passed} passed, {res.failed} failed")
    return 0 if res.failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
