#!/usr/bin/env python3
"""Verify Cpp2IL IL recovery output for the Taming decompile pipeline.

This guard replaces log-string greps that were invalid for Cpp2IL 1.0.9:
  * Cpp2IL 1.0.9's AsmResolverDllOutputFormatIlRecovery did not override
    BuildAssemblies(), so AssetRipper (which calls BuildAssemblies directly)
    never logged "Finding key function addresses..." nor the
    "N% of methods successfully decompiled" line (that line only lives in
    DoOutput(), which AssetRipper does not call).
  * Cpp2IL 1.0.11 overrides BuildAssemblies() and logs the KFA lines through
    Logger.InfoNewline (commit 366fc399).

The guard checks three independent evidence sources:
  1. Scripts under ExportedProject/Assets/Scripts (real vs Dummy class,
     static-const mis-resolution fingerprint, diagnostics).
  2. The recovered Assembly-CSharp.dll (UTF-16LE diagnostic literals emitted
     by Cpp2IL's IlGenerator).
  3. export.log (Cpp2IL 1.0.11 version + KFA lines + override telemetry, and
     ILSpy "Error decompiling" counts).

Exit codes: 0 = pass, 1 = recovery check failed, 2 = usage/input error.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "taming.cpp2il_recovery_guard/1"
EXPECTED_CPP2IL_VERSION = "1.0.11"
EXPECTED_CPP2IL_COMMIT = "9b2ca1a5a29acf20d1ac8581b887f643f64c9c58"

# Diagnostic literals emitted by Cpp2IL.Core/IlGenerator.cs (both 1.0.9 and 1.0.11).
# In the recovered DLL they live in the #US heap as UTF-16LE strings.
DLL_MARKERS = {
    "unmanaged_memory_load": ("Unmanaged memory load: ",),
    "method_not_found": ("Method not found @", "Unknown call target operand: "),
    "indirect_call": ("Indirect call: ", "Indirect jump: "),
    "constructor_not_found": ("Constructor not found for: ",),
    "warnings": ("Warning: ",),
    "not_implemented_instruction": ("Not implemented instruction: ",),
}

DIAGNOSTIC_SUMMARY_KEYS = (
    "assemblies",
    "methods",
    "methods_with_diagnostics",
    "methods_with_invalid_body",
    "unmanaged_memory_load",
    "method_not_found",
    "indirect_call",
    "constructor_not_found",
    "warnings",
    "other",
    "total",
)

KFA_START_RE = re.compile(r"Finding key function addresses\.\.\.")
KFA_DONE_RE = re.compile(r"Key function addresses found in ([0-9]+(?:\.[0-9]+)?)ms")
CPP2IL_ASSEMBLY_RE = re.compile(r"Cpp2IL\s*:\s*Cpp2IL\.Core assembly:\s*(.+)")
CPP2IL_FORMAT_RE = re.compile(r"Cpp2IL\s*:\s*Cpp2IL output format:\s*(.+)")
CPP2IL_DECOMPILE_LOG_RE = re.compile(r"Cpp2IL method decompile log:\s*warnings=(\d+)\s+errors=(\d+)")
DIAG_SUMMARY_RE = re.compile(r"Cpp2IL IL recovery diagnostics:\s*(.+)")
DECOMPILE_ERROR_RE = re.compile(r"Error decompiling\s+(@\S+\s+[^\s:]+|.+)")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def scan_scripts(scripts_root: Path) -> dict:
    cs_files = sorted(scripts_root.rglob("*.cs"))
    info = {
        "root": str(scripts_root),
        "total": len(cs_files),
        "dummy": 0,
        "empty": 0,
        "real": 0,
        "throw_null": 0,
        "il_warning_files": 0,
        "il_warning_lines": 0,
        "method_not_found_files": 0,
        "unmanaged_memory_load_files": 0,
        "constructor_not_found_files": 0,
        "dummy_samples": [],
        "empty_samples": [],
        "legacy_static_const_bug_files": [],
        "missing_required": [],
        "required_checked": [],
    }

    for path in cs_files:
        text = read_text(path)
        if "Dummy class" in text:
            info["dummy"] += 1
            if len(info["dummy_samples"]) < 12:
                info["dummy_samples"].append(path.name)
            continue
        if not text.strip():
            info["empty"] += 1
            if len(info["empty_samples"]) < 12:
                info["empty_samples"].append(path.name)
            continue

        if "throw null;" in text:
            info["throw_null"] += 1
        if "//IL_" in text:
            info["il_warning_files"] += 1
            info["il_warning_lines"] += text.count("//IL_")
        if "Method not found @" in text:
            info["method_not_found_files"] += 1
        if "Unmanaged memory load:" in text:
            info["unmanaged_memory_load_files"] += 1
        if "Constructor not found" in text:
            info["constructor_not_found_files"] += 1

        # Cpp2IL 1.0.9 MetadataResolver matched literal/const fields (offset 0)
        # as static field targets. Letterbox16x9.Boot() was the workflow sample.
        if re.search(r"TargetAspect\s*=\s*\(float\)", text) or re.search(
            r"\(Letterbox16x9\)\s*TargetAspect\)\.", text
        ):
            info["legacy_static_const_bug_files"].append(str(path.relative_to(scripts_root)))

    info["real"] = info["total"] - info["dummy"] - info["empty"]
    return info


def scan_dll_markers(assembly_path: Path) -> dict:
    raw = assembly_path.read_bytes()
    # Cpp2IL diagnostic strings are user strings in the metadata #US heap (UTF-16LE).
    # Each #US entry is preceded by a 1- or 2-byte compressed length prefix, so string
    # starts land at both even and odd file offsets. Decode both byte alignments and
    # sum: an ASCII UTF-16LE literal can only match in the alignment it starts in, so
    # occurrences are disjoint. (Even-only scanning undercounts by ~5%.)
    even = raw.decode("utf-16le", errors="ignore")
    odd = raw[1:].decode("utf-16le", errors="ignore")
    counts = {}
    for key, needles in DLL_MARKERS.items():
        counts[key] = sum(
            even.count(needle) + odd.count(needle) for needle in needles
        )
    counts["unique_marker_literals"] = sum(counts.values())
    return counts


def parse_export_log(export_log: Path) -> dict:
    text = read_text(export_log)
    lines = text.splitlines()
    signals = {
        "path": str(export_log),
        "line_count": len(lines),
        "kfa_start_count": sum(1 for line in lines if KFA_START_RE.search(line)),
        "kfa_done_ms": [],
        "cpp2il_assembly_line": None,
        "cpp2il_version_string": None,
        "cpp2il_version_ok": False,
        "cpp2il_commit_ok": False,
        "cpp2il_format_lines": [],
        "diagnostics_summary": None,
        "diagnostics_summary_line": None,
        "decompile_log": None,
        "ilspy_decompile_error_count": 0,
        "ilspy_decompile_error_lines": [],
    }
    for line in lines:
        if KFA_START_RE.search(line):
            signals["kfa_start_count"] = max(signals["kfa_start_count"], 1)
        match = KFA_DONE_RE.search(line)
        if match:
            signals["kfa_done_ms"].append(float(match.group(1)))
        match = CPP2IL_ASSEMBLY_RE.search(line)
        if match:
            value = match.group(1).strip()
            signals["cpp2il_assembly_line"] = value
            signals["cpp2il_version_string"] = value
            signals["cpp2il_version_ok"] = EXPECTED_CPP2IL_VERSION in value
            signals["cpp2il_commit_ok"] = EXPECTED_CPP2IL_COMMIT in value.lower()
        match = CPP2IL_FORMAT_RE.search(line)
        if match:
            signals["cpp2il_format_lines"].append(match.group(1).strip())
        match = CPP2IL_DECOMPILE_LOG_RE.search(line)
        if match:
            signals["decompile_log"] = {
                "warnings": int(match.group(1)),
                "errors": int(match.group(2)),
            }
        match = DIAG_SUMMARY_RE.search(line)
        if match:
            body = match.group(1).strip()
            parsed = {}
            for token in body.split():
                if "=" not in token:
                    continue
                name, value = token.split("=", 1)
                if name in DIAGNOSTIC_SUMMARY_KEYS:
                    try:
                        parsed[name] = int(value)
                    except ValueError:
                        pass
            if parsed:
                signals["diagnostics_summary"] = parsed
                signals["diagnostics_summary_line"] = line.strip()
        if "Error decompiling " in line:
            signals["ilspy_decompile_error_count"] += 1
            if len(signals["ilspy_decompile_error_lines"]) < 20:
                signals["ilspy_decompile_error_lines"].append(line.strip()[:300])
    # kfa_start_count was initialised from a boolean sum; keep a true count.
    signals["kfa_start_count"] = sum(1 for line in lines if KFA_START_RE.search(line))
    return signals


def add_check(checks: list, name: str, ok: bool, detail: str) -> None:
    checks.append({"name": name, "ok": bool(ok), "detail": detail})


def evaluate(args: argparse.Namespace) -> tuple[dict, int]:
    export_root = Path(args.export_root) if args.export_root else None
    scripts_root = (
        Path(args.scripts_root)
        if args.scripts_root
        else (export_root / "ExportedProject/Assets/Scripts" if export_root else None)
    )
    assembly_path = (
        Path(args.assembly)
        if args.assembly
        else (
            export_root / "AuxiliaryFiles/GameAssemblies/Assembly-CSharp.dll"
            if export_root
            and (export_root / "AuxiliaryFiles/GameAssemblies/Assembly-CSharp.dll").is_file()
            else export_root / "ExportedProject/Assets/Plugins/Assembly-CSharp.dll"
            if export_root
            else None
        )
    )
    export_log = Path(args.export_log) if args.export_log else Path("export.log")

    errors: list[str] = []
    if scripts_root is None:
        errors.append("no scripts root: pass --export-root or --scripts-root")
    elif not scripts_root.is_dir():
        errors.append(f"scripts root does not exist: {scripts_root}")
    if assembly_path is None:
        errors.append("no recovered assembly: pass --export-root or --assembly")
    elif not Path(assembly_path).is_file():
        errors.append(f"recovered assembly does not exist: {assembly_path}")
    log_available = export_log.is_file() or not args.require_export_log
    if not export_log.is_file() and args.require_export_log:
        errors.append(f"export log does not exist: {export_log}")
    if errors:
        return {"schema": SCHEMA, "verdict": "error", "errors": errors}, 2

    scripts = scan_scripts(Path(scripts_root))
    dll = scan_dll_markers(Path(assembly_path))
    log = parse_export_log(export_log) if export_log.is_file() else {
        "path": str(export_log),
        "line_count": 0,
        "kfa_start_count": 0,
        "kfa_done_ms": [],
        "cpp2il_assembly_line": None,
        "cpp2il_version_string": None,
        "cpp2il_version_ok": False,
        "cpp2il_commit_ok": False,
        "cpp2il_format_lines": [],
        "diagnostics_summary": None,
        "diagnostics_summary_line": None,
        "decompile_log": None,
        "ilspy_decompile_error_count": 0,
        "ilspy_decompile_error_lines": [],
    }

    checks: list[dict] = []
    failures: list[str] = []

    def check(name: str, ok: bool, detail: str) -> None:
        add_check(checks, name, ok, detail)
        if not ok:
            failures.append(f"{name}: {detail}")

    check(
        "scripts.total",
        scripts["total"] >= args.min_total_scripts,
        f"found {scripts['total']} .cs files, need >= {args.min_total_scripts}",
    )
    check(
        "scripts.dummy",
        scripts["dummy"] <= args.max_dummy,
        f"found {scripts['dummy']} Dummy class files, allowed <= {args.max_dummy}"
        + (f" (samples: {', '.join(scripts['dummy_samples'][:6])})" if scripts["dummy"] else ""),
    )
    check(
        "scripts.empty",
        scripts["empty"] <= args.max_empty,
        f"found {scripts['empty']} empty script files, allowed <= {args.max_empty}"
        + (f" (samples: {', '.join(scripts['empty_samples'][:6])})" if scripts["empty"] else ""),
    )
    check(
        "scripts.real",
        scripts["real"] >= args.min_real_scripts,
        f"found {scripts['real']} real script files (total={scripts['total']}, "
        f"dummy={scripts['dummy']}, empty={scripts['empty']}), need >= {args.min_real_scripts}",
    )
    check(
        "scripts.static_const_field_bug",
        not scripts["legacy_static_const_bug_files"],
        "Cpp2IL 1.0.9 literal/const field mis-resolution found in "
        + ", ".join(scripts["legacy_static_const_bug_files"][:6])
        if scripts["legacy_static_const_bug_files"]
        else "no Letterbox16x9 TargetAspect static-const mis-resolution fingerprint",
    )

    if args.require_script:
        missing = []
        for name in args.require_script:
            matches = [p for p in Path(scripts_root).rglob(name)]
            good = [p for p in matches if "Dummy class" not in read_text(p) and read_text(p).strip()]
            if not good:
                missing.append(name)
        check(
            "scripts.required_types",
            not missing,
            "missing real script(s): " + ", ".join(missing) if missing else "all required types present with bodies",
        )

    if args.require_export_log:
        kfa_ok = log["kfa_start_count"] > 0 and bool(log["kfa_done_ms"])
        if args.require_kfa_log:
            check(
                "log.cpp2il_1_0_11_kfa",
                kfa_ok,
                f"Finding key function addresses... count={log['kfa_start_count']}, "
                f"KFA timings={log['kfa_done_ms']}; missing lines mean Cpp2IL 1.0.9 "
                "or non-IL-recovery output format (1.0.9 never logs KFA from BuildAssemblies)",
            )

        if args.require_override_telemetry:
            check(
                "log.cpp2il_assembly_version",
                bool(log["cpp2il_assembly_line"]) and log["cpp2il_version_ok"] and log["cpp2il_commit_ok"],
                f"line={log['cpp2il_assembly_line']!r}; expected Cpp2IL.Core {EXPECTED_CPP2IL_VERSION} "
                f"referencing {EXPECTED_CPP2IL_COMMIT} (override checkout required)",
            )
            summary = log["diagnostics_summary"]
            check(
                "log.cpp2il_diagnostics_summary",
                summary is not None and "total" in summary,
                f"parsed={summary}" if summary is not None else "Cpp2IL IL recovery diagnostics summary missing",
            )
            format_ok = any("dll_il_recovery" in line for line in log["cpp2il_format_lines"])
            check(
                "log.cpp2il_output_format",
                format_ok,
                f"format lines={log['cpp2il_format_lines']!r}; expected dll_il_recovery",
            )
        if log["diagnostics_summary"] is not None and args.max_il_diagnostics is not None:
            total = log["diagnostics_summary"].get("total", 0)
            check(
                "log.cpp2il_diagnostics_budget",
                total <= args.max_il_diagnostics,
                f"IL diagnostic instructions total={total}, allowed <= {args.max_il_diagnostics}",
            )
        if log["decompile_log"] is not None and args.max_decompile_warnings is not None:
            warnings = log["decompile_log"]["warnings"]
            check(
                "log.cpp2il_warning_budget",
                warnings <= args.max_decompile_warnings,
                f"Cpp2IL skipped-method warnings={warnings}, allowed <= {args.max_decompile_warnings}",
            )
        if log["decompile_log"] is not None and args.max_decompile_errors is not None:
            errors_count = log["decompile_log"]["errors"]
            check(
                "log.cpp2il_error_budget",
                errors_count <= args.max_decompile_errors,
                f"Cpp2IL failed-method errors={errors_count}, allowed <= {args.max_decompile_errors}",
            )
        if args.max_ilspy_errors is not None:
            err_count = log["ilspy_decompile_error_count"]
            check(
                "log.ilspy_error_budget",
                err_count <= args.max_ilspy_errors,
                f"ILSpy Error decompiling lines={err_count}, allowed <= {args.max_ilspy_errors}",
            )

    if args.max_dll_marker_literals is not None:
        check(
            "dll.marker_literal_budget",
            dll["unique_marker_literals"] <= args.max_dll_marker_literals,
            f"unique UTF-16LE diagnostic literals in DLL={dll['unique_marker_literals']}, "
            f"allowed <= {args.max_dll_marker_literals}",
        )

    verdict = "pass" if not failures else "fail"
    report = {
        "schema": SCHEMA,
        "verdict": verdict,
        "expected": {
            "cpp2il_version": EXPECTED_CPP2IL_VERSION,
            "cpp2il_commit": EXPECTED_CPP2IL_COMMIT,
        },
        "inputs": {
            "export_root": str(export_root) if export_root else None,
            "scripts_root": str(scripts_root),
            "assembly": str(assembly_path),
            "export_log": str(export_log),
        },
        "scripts": scripts,
        "dll": {
            "path": str(assembly_path),
            "size_bytes": Path(assembly_path).stat().st_size,
            "marker_literals": dll,
        },
        "log": log,
        "checks": checks,
        "failures": failures,
    }
    return report, 0 if verdict == "pass" else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--export-root", help="AssetRipper output root (e.g. output/taming)")
    parser.add_argument("--scripts-root", help="Path to ExportedProject/Assets/Scripts")
    parser.add_argument("--assembly", help="Path to recovered Assembly-CSharp.dll")
    parser.add_argument("--export-log", default="export.log", help="Path to export.log")
    parser.add_argument("--json-out", help="Write JSON report to this path")
    parser.add_argument("--min-total-scripts", type=int, default=300)
    # Defaults match the hardened agent-36/tam03 guard (verify_recovered_scripts.py):
    # old run 52746669712 had 295 Dummy + 2 empty / 34 real, fixed local output has
    # 386 real / 0 Dummy / 0 empty.
    parser.add_argument("--min-real-scripts", type=int, default=300)
    parser.add_argument("--max-dummy", type=int, default=0)
    parser.add_argument("--max-empty", type=int, default=0)
    parser.add_argument("--require-script", action="append", default=[], help="Script filename that must exist with a real body")
    parser.add_argument("--require-export-log", dest="require_export_log", action="store_true", default=True)
    parser.add_argument("--no-require-export-log", dest="require_export_log", action="store_false")
    parser.add_argument("--require-kfa-log", dest="require_kfa_log", action="store_true", default=True)
    parser.add_argument("--no-require-kfa-log", dest="require_kfa_log", action="store_false")
    parser.add_argument(
        "--require-override-telemetry",
        dest="require_override_telemetry",
        action="store_true",
        default=True,
    )
    parser.add_argument(
        "--no-require-override-telemetry",
        dest="require_override_telemetry",
        action="store_false",
    )
    parser.add_argument("--max-il-diagnostics", type=int, default=None)
    parser.add_argument("--max-dll-marker-literals", type=int, default=None)
    parser.add_argument("--max-decompile-warnings", type=int, default=None)
    parser.add_argument("--max-decompile-errors", type=int, default=None)
    parser.add_argument("--max-ilspy-errors", type=int, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report, code = evaluate(args)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    if report.get("verdict") == "error":
        for err in report.get("errors", []):
            print(f"ERROR: {err}", file=sys.stderr)
        return code

    s = report["scripts"]
    d = report["dll"]["marker_literals"]
    lg = report["log"]
    print(
        f"Cpp2IL recovery guard: verdict={report['verdict']} scripts(total={s['total']} real={s['real']} "
        f"dummy={s['dummy']} empty={s['empty']} throw_null={s['throw_null']} il_warn_files={s['il_warning_files']} "
        f"method_missing_files={s['method_not_found_files']} unmanaged_files={s['unmanaged_memory_load_files']})"
    )
    print(
        f"DLL markers: literals={d['unique_marker_literals']} unmanaged_memory_load={d['unmanaged_memory_load']} "
        f"method_not_found={d['method_not_found']} indirect_call={d['indirect_call']} "
        f"constructor_not_found={d['constructor_not_found']} warnings={d['warnings']} "
        f"not_implemented_instruction={d['not_implemented_instruction']}"
    )
    print(
        f"Log signals: kfa_start={lg['kfa_start_count']} kfa_done_ms={lg['kfa_done_ms']} "
        f"cpp2il_assembly={lg['cpp2il_assembly_line']!r} diagnostics_summary={lg['diagnostics_summary']} "
        f"decompile_log={lg['decompile_log']} ilspy_errors={lg['ilspy_decompile_error_count']} "
        f"ilspy_error_samples={len(lg['ilspy_decompile_error_lines'])}"
    )
    for check in report["checks"]:
        mark = "PASS" if check["ok"] else "FAIL"
        print(f"[{mark}] {check['name']}: {check['detail']}")
    if report["failures"]:
        print("Recovery guard failures:", file=sys.stderr)
        for failure in report["failures"]:
            print(f"  - {failure}", file=sys.stderr)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
