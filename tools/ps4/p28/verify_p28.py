#!/usr/bin/env python3
"""Deterministic verification harness for wave-5 task p28.

Task p28 replaces the s12 PS4 runtime service shell with the real game runtime
and requires:

  * a real PS4 ELF built with the OpenGNM/OpenOrbis GNM backend enabled
    (``DG_RENDER_PS4_GNM=ON``), importing the six OpenOrbis service stub
    libraries and pulling in the real GNM backend + presenter symbols;
  * host-runnable verification that the real-flow state telemetry covers the
    nine canonical states ``boot -> title -> menu -> bar -> search -> result ->
    pause / settings -> save_load``;
  * host tests (``dg_ps4_*`` + any p28 tests) passing.

This tool is deliberately new-only / non-invasive (helper slice A for p28): it
does not modify the application sources or the shared CI scripts.  It provides
five subcommands:

  elf-audit      audit an existing PS4 runtime ELF (headers, DT_NEEDED,
                 dynamic imports, real GNM/backend/presenter/telemetry symbols)
  build-ps4-gnm  configure + build ``drunken_goddess`` with
                 ``DG_RENDER_PS4_GNM=ON`` from OpenOrbis + OpenGNM (either a
                 prebuilt ``libopengnm.a`` or a pinned OpenGNM source checkout,
                 which is compiled with ``scripts/ps4/opengnm/build_opengnm_ps4.py``),
                 audit the ELF, run ``create-fself`` and write evidence JSON
  host-check     configure/build the host test targets and run the p28 ctest
                 subset; optionally analyze a runtime telemetry log
  state-audit    strictly validate ``STATE`` / ``STATE_SUMMARY`` telemetry lines
                 (sequence, prev/next, visits, coverage, 9/9 flow coverage)
  source-audit   objective acceptance checks on the p28 entry/ports sources
                 (real runtime modules wired, legacy black-frame shell removed,
                 state telemetry wired)

Exit codes: 0 all checks passed, 2 at least one check failed, 1 usage/IO error.
Only the Python standard library plus host ``readelf``/``nm``/``cmake`` are
required.  On Windows (Git Bash / PowerShell) ``readelf`` is resolved from
PATH, ``C:\\mingw64\\bin`` or ``C:\\msys64\\usr\\bin`` and the PS4 toolchain
scripts from the repository are used as-is.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Iterable

SCHEMA = "dg_p28_verify_v1"

# Canonical p28 real-flow states (must match RuntimeFlowState in
# src/ps4_app/runtime_state_telemetry.h).
FLOW_STATES = (
    "boot",
    "title",
    "menu",
    "bar",
    "search",
    "result",
    "pause",
    "settings",
    "save_load",
)
FLOW_STATE_SET = frozenset(FLOW_STATES)

BASE_PS4_IMPORTS = (
    "libkernel.so",
    "libSceAudioOut.so",
    "libScePad.so",
    "libSceUserService.so",
    "libSceVideoOut.so",
)
GNM_PS4_IMPORT = "libSceGnmDriver.so"
PS4_NEEDED_RE = re.compile(r"^lib(?:kernel|Sce)[A-Za-z0-9_]*\.so$")

# Dynamic/undefined SDK imports expected in a real PS4 runtime ELF.
BASE_UNDEFINED_MARKERS = (
    "sceAudioOutOpen",
    "sceAudioOutOutput",
    "scePadOpen",
    "scePadReadState",
    "sceUserServiceInitialize",
    "sceVideoOutOpen",
)
GNM_UNDEFINED_MARKERS = (
    "sceGnmSubmitAndFlipCommandBuffers",
    "sceGnmSubmitDone",
    "sceGnmFlushGarlic",
    "sceGnmDrawInitDefaultHardwareState350",
)

# C++ identifier substrings checked against defined symbols (raw mangled names
# already contain the identifier in Itanium ABI; demangled nm output is also
# searched when available).
GNM_DEFINED_MARKERS = (
    "createPs4GcmBackend",
    "Ps4GnmBackend",
    "Ps4GnmDevice",
)
PRESENTER_DEFINED_MARKERS = (
    "Ps4VideoPresenter",
    "Ps4VideoPresentation",
)
TELEMETRY_DEFINED_MARKERS = ("RuntimeStateTelemetry",)

PROFILES: dict[str, dict[str, tuple[str, ...]]] = {
    # GNM-ON runtime ELF baseline (e.g. before the p28 entry replacement):
    # proves the real OpenGNM GNM backend was linked, not the nullptr hook.
    "gnm-baseline": {
        "defined": GNM_DEFINED_MARKERS,
        "undefined": BASE_UNDEFINED_MARKERS + GNM_UNDEFINED_MARKERS,
    },
    # Full p28 acceptance profile: adds the unified presenter and the real-flow
    # state telemetry observer.
    "p28": {
        "defined": GNM_DEFINED_MARKERS
        + PRESENTER_DEFINED_MARKERS
        + TELEMETRY_DEFINED_MARKERS,
        "undefined": BASE_UNDEFINED_MARKERS + GNM_UNDEFINED_MARKERS,
    },
}

TOOLCHAIN_REQUIRED = (
    "link.x",
    "lib/crt1.o",
    "lib/libc.a",
    "lib/libc++.a",
    "lib/libkernel.so",
    "include/orbis/libkernel.h",
    "include/c++/v1/iostream",
)

READELF_SYMBOL_RE = re.compile(
    r"^\s*(\d+):\s+([0-9a-fA-F]+)\s+(\d+|0x[0-9a-fA-F]+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)(?:\s+(.*\S))?\s*$"
)
NEEDED_RE = re.compile(r"\(NEEDED\)\s+Shared library: \[([^\]]+)\]")
NM_DEFINED_RE = re.compile(r"^\s*[0-9a-fA-F]+\s+([A-Za-z?])\s+(.*\S)\s*$")
KV_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)=([^\s]+)")
STATE_LINE_RE = re.compile(r"(?:^|[\s:])STATE\s+(?P<body>\S.*)$")
STATE_SUMMARY_RE = re.compile(r"(?:^|[\s:])STATE_SUMMARY\s+(?P<body>\S.*)$")


class VerifyError(RuntimeError):
    """Fatal usage/IO/tool error (exit code 1)."""


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_executable(
    explicit: str | None,
    names: Iterable[str],
    *,
    extra_dirs: Iterable[str | Path] = (),
    label: str = "tool",
) -> str:
    if explicit:
        found = shutil.which(explicit)
        if found:
            return found
        candidate = Path(explicit)
        if candidate.is_file():
            return str(candidate)
        raise VerifyError(f"{label} not found: {explicit}")
    search_dirs = [Path(d) for d in extra_dirs]
    for name in names:
        found = shutil.which(name)
        if found:
            return found
        for base in search_dirs:
            candidate = base / name
            if candidate.is_file():
                return str(candidate)
    raise VerifyError(f"required {label} not found on PATH (tried: {', '.join(names)})")


def _win_tool_dirs() -> tuple[Path, ...]:
    if os.name != "nt":
        return ()
    return (
        Path(r"C:\Program Files\LLVM\bin"),
        Path(r"C:\mingw64\bin"),
        Path(r"C:\msys64\usr\bin"),
        Path(r"C:\Program Files\Git\usr\bin"),
    )


def find_readelf(explicit: str | None = None) -> str:
    return resolve_executable(
        explicit,
        ("readelf", "readelf.exe", "llvm-readelf", "llvm-readelf.exe"),
        extra_dirs=_win_tool_dirs(),
        label="readelf",
    )


def find_nm(explicit: str | None = None) -> str | None:
    try:
        return resolve_executable(
            explicit,
            ("llvm-nm", "llvm-nm.exe", "nm", "nm.exe"),
            extra_dirs=_win_tool_dirs(),
            label="nm",
        )
    except VerifyError:
        if explicit:
            raise
        return None


def run_cmd(
    cmd: list[str],
    *,
    cwd: str | Path | None = None,
    timeout: float | None = None,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            [str(part) for part in cmd],
            cwd=str(cwd) if cwd is not None else None,
            env=env,
            timeout=timeout,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as exc:
        raise VerifyError(f"failed to run {cmd[0]}: {exc}") from exc
    except subprocess.TimeoutExpired as exc:
        raise VerifyError(f"command timed out after {timeout}s: {' '.join(cmd[:3])} ...") from exc


def make_result(
    *,
    command: str,
    passed: bool,
    checks: list[dict[str, Any]],
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    failures = [c["name"] for c in checks if not c.get("ok")]
    result: dict[str, Any] = {
        "schema": SCHEMA,
        "generated_utc": utc_now(),
        "command": command,
        "passed": bool(passed and not failures),
        "failed_checks": failures,
        "checks": checks,
    }
    if details:
        result["details"] = details
    return result


def check(checks: list[dict[str, Any]], name: str, ok: bool, detail: str = "") -> bool:
    checks.append({"name": name, "ok": bool(ok), "detail": detail})
    return bool(ok)


def write_json(path: Path, result: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def print_summary(result: dict[str, Any], *, verbose: bool = False) -> None:
    status = "PASS" if result["passed"] else "FAIL"
    print(f"[{status}] {result['command']}: {len(result['checks'])} checks, "
          f"{len(result['failed_checks'])} failed")
    for item in result["checks"]:
        if verbose or not item["ok"]:
            mark = "ok" if item["ok"] else "FAIL"
            suffix = f" -- {item['detail']}" if item.get("detail") else ""
            print(f"  [{mark}] {item['name']}{suffix}")
    for name in result["failed_checks"]:
        item = next((c for c in result["checks"] if c["name"] == name), None)
        if item is not None:
            print(f"  FAILED: {name}: {item.get('detail', '')}")


# ---------------------------------------------------------------------------
# ELF parsing / audit (pure helpers are unit tested)
# ---------------------------------------------------------------------------


def parse_needed(readelf_dynamic: str) -> list[str]:
    return sorted(set(NEEDED_RE.findall(readelf_dynamic)))


def parse_readelf_symbols(readelf_symbols: str) -> dict[str, list[dict[str, str]]]:
    defined: list[dict[str, str]] = []
    undefined: list[dict[str, str]] = []
    for line in readelf_symbols.splitlines():
        match = READELF_SYMBOL_RE.match(line.rstrip())
        if not match:
            continue
        _num, value, size, sym_type, bind, vis, ndx, name = match.groups()
        if not name:
            continue
        entry = {
            "name": name.strip(),
            "value": value,
            "size": size,
            "type": sym_type,
            "bind": bind,
            "vis": vis,
            "ndx": ndx,
        }
        if ndx.upper() == "UND":
            undefined.append(entry)
        else:
            defined.append(entry)
    return {"defined": defined, "undefined": undefined}


def parse_nm_defined(nm_output: str) -> list[str]:
    names: list[str] = []
    for line in nm_output.splitlines():
        match = NM_DEFINED_RE.match(line.rstrip())
        if match:
            names.append(match.group(2).strip())
    return names


def _header_field(header_text: str, label: str) -> str:
    match = re.search(rf"^\s*{re.escape(label)}:\s*(.+?)\s*$", header_text, re.MULTILINE)
    return match.group(1) if match else ""


def audit_elf(
    elf_path: Path,
    *,
    profile: str = "p28",
    readelf: str | None = None,
    nm: str | None = None,
    require_symbols: Iterable[str] = (),
    timeout: float = 120.0,
) -> dict[str, Any]:
    """Audit a PS4 runtime ELF and return a structured evidence result."""
    if profile not in PROFILES:
        raise VerifyError(f"unknown profile: {profile}")
    elf = Path(elf_path)
    if not elf.is_file() or elf.stat().st_size == 0:
        raise VerifyError(f"ELF missing or empty: {elf}")
    readelf_bin = find_readelf(readelf)
    nm_bin = find_nm(nm)

    checks: list[dict[str, Any]] = []
    raw = elf.read_bytes()[:4]
    check(checks, "elf_magic", raw == b"\x7fELF", f"magic={raw.hex()}")
    size = elf.stat().st_size
    digest = sha256_file(elf)
    check(checks, "elf_nonempty", size > 0, f"bytes={size}")

    header = run_cmd([readelf_bin, "-hW", str(elf)], timeout=timeout)
    if check(checks, "readelf_header", header.returncode == 0, header.stderr.strip()):
        h = header.stdout
        elf_class = _header_field(h, "Class")
        machine = _header_field(h, "Machine")
        elf_type = _header_field(h, "Type")
        entry = _header_field(h, "Entry point address")
        check(checks, "elf64", "ELF64" in elf_class, elf_class)
        check(checks, "elf_x86_64", "X86-64" in machine or "x86-64" in machine, machine)
        check(checks, "elf_dyn", "DYN" in elf_type, elf_type)
        check(checks, "elf_entry", entry not in ("", "0x0", "0"), entry)

    dynamic = run_cmd([readelf_bin, "-dW", str(elf)], timeout=timeout)
    if check(checks, "readelf_dynamic", dynamic.returncode == 0, dynamic.stderr.strip()):
        needed = parse_needed(dynamic.stdout)
        required = list(BASE_PS4_IMPORTS)
        if profile in ("gnm-baseline", "p28"):
            required.append(GNM_PS4_IMPORT)
        for lib in required:
            check(checks, f"needed:{lib}", lib in needed, f"needed={','.join(needed)}")
        unwanted = [lib for lib in needed if not PS4_NEEDED_RE.match(lib)]
        check(checks, "needed_ps4_only", not unwanted, f"unexpected={','.join(unwanted) or 'none'}")
    else:
        needed = []

    symbols_text = run_cmd([readelf_bin, "-sW", str(elf)], timeout=timeout)
    if check(checks, "readelf_symbols", symbols_text.returncode == 0, symbols_text.stderr.strip()):
        symbol_table = parse_readelf_symbols(symbols_text.stdout)
    else:
        symbol_table = {"defined": [], "undefined": []}

    dynsym_text = run_cmd([readelf_bin, "--dyn-syms", "-W", str(elf)], timeout=timeout)
    if dynsym_text.returncode == 0:
        dynamic_symbols = parse_readelf_symbols(dynsym_text.stdout)
    else:
        dynamic_symbols = {"defined": [], "undefined": []}

    nm_defined: list[str] = []
    if nm_bin is not None:
        nm_result = run_cmd([nm_bin, "-C", "--defined-only", str(elf)], timeout=timeout)
        if nm_result.returncode == 0:
            nm_defined = parse_nm_defined(nm_result.stdout)

    defined_names = [s["name"] for s in symbol_table["defined"]]
    defined_search = "\n".join(defined_names + nm_defined)
    undefined_names = sorted(
        {s["name"] for s in symbol_table["undefined"]} | {s["name"] for s in dynamic_symbols["undefined"]}
    )
    undefined_set = set(undefined_names)

    main_ok = any(
        s["name"] == "main" and s["bind"] == "GLOBAL" and s["ndx"] != "UND"
        for s in symbol_table["defined"]
    )
    check(checks, "defines_main", main_ok, "GLOBAL main symbol defined" if main_ok else "main missing")

    requirements = PROFILES[profile]
    for marker in requirements["defined"]:
        present = marker in defined_search
        check(checks, f"symbol:{marker}", present, "defined symbol present" if present else "symbol not found in ELF")
    for marker in requirements["undefined"]:
        present = marker in undefined_set
        check(checks, f"import:{marker}", present, "undefined import present" if present else "import missing")
    for marker in require_symbols:
        present = marker in defined_search
        check(checks, f"required_symbol:{marker}", present, "defined symbol present" if present else "symbol not found in ELF")

    # Real GNM calls instead of a stub: require a healthy set of sceGnm*
    # dynamic imports.
    sce_gnm = sorted(name for name in undefined_names if name.startswith("sceGnm"))
    check(
        checks,
        "scegnm_imports",
        len(sce_gnm) >= 4,
        f"count={len(sce_gnm)} names={','.join(sce_gnm[:8])}{'...' if len(sce_gnm) > 8 else ''}",
    )

    details: dict[str, Any] = {
        "elf_path": str(elf),
        "bytes": size,
        "sha256": digest,
        "profile": profile,
        "needed": needed,
        "defined_symbol_count": len(symbol_table["defined"]),
        "nm_demangled_symbol_count": len(nm_defined),
        "undefined_symbol_count": len(undefined_names),
        "sce_gnm_import_count": len(sce_gnm),
        "markers_found": {
            "defined": [m for m in requirements["defined"] if m in defined_search],
            "undefined": [m for m in requirements["undefined"] if m in undefined_set],
        },
    }
    return make_result(
        command=f"elf-audit profile={profile}",
        passed=all(c["ok"] for c in checks),
        checks=checks,
        details=details,
    )


# ---------------------------------------------------------------------------
# STATE / STATE_SUMMARY telemetry audit (pure helper is unit tested)
# ---------------------------------------------------------------------------


def _parse_kvs(text: str) -> dict[str, str]:
    return {key: value for key, value in KV_RE.findall(text)}


def analyze_state_telemetry(text: str, *, require_full_flow: bool = True) -> dict[str, Any]:
    """Validate RuntimeStateTelemetry ``STATE`` / ``STATE_SUMMARY`` records."""
    errors: list[str] = []
    events: list[dict[str, Any]] = []
    summaries: list[dict[str, Any]] = []
    state_counts: dict[str, int] = {}
    seen_order: list[str] = []

    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.rstrip("\r\n")
        summary_match = STATE_SUMMARY_RE.search(line)
        if summary_match:
            fields = _parse_kvs(summary_match.group("body"))
            summaries.append({"line": line_no, "fields": fields})
            continue
        state_match = STATE_LINE_RE.search(line)
        if not state_match:
            continue
        fields = _parse_kvs(state_match.group("body"))
        missing = [
            key
            for key in ("seq", "name", "prev", "trigger", "detail", "frame", "elapsed_ms", "dwell_ms", "visits", "coverage")
            if key not in fields
        ]
        if missing:
            errors.append(f"line {line_no}: STATE missing fields {','.join(missing)}")
            continue
        name = fields["name"]
        if name not in FLOW_STATE_SET:
            errors.append(f"line {line_no}: unknown state name {name!r}")
            continue
        coverage_match = re.match(r"^(\d+)/(\d+)$", fields["coverage"])
        if not coverage_match or int(coverage_match.group(2)) != len(FLOW_STATES):
            errors.append(f"line {line_no}: invalid coverage field {fields['coverage']!r}")
            continue
        coverage = int(coverage_match.group(1))
        try:
            seq = int(fields["seq"])
            visits = int(fields["visits"])
            frame = int(fields["frame"])
            elapsed_ms = int(fields["elapsed_ms"])
            dwell_ms = int(fields["dwell_ms"])
        except ValueError:
            errors.append(f"line {line_no}: non-integer numeric field")
            continue
        expected_seq = len(events) + 1
        if seq != expected_seq:
            errors.append(f"line {line_no}: seq={seq} expected {expected_seq}")
        if seq == 1 and name != "boot":
            errors.append(f"line {line_no}: first state is {name!r}, expected 'boot'")
        prev_expected = events[-1]["name"] if events else "none"
        if fields["prev"] != prev_expected:
            errors.append(f"line {line_no}: prev={fields['prev']!r} expected {prev_expected!r}")
        if prev_expected != "none" and name == prev_expected:
            errors.append(f"line {line_no}: repeated state {name!r} (no-op transitions must not emit)")
        state_counts[name] = state_counts.get(name, 0) + 1
        if visits != state_counts[name]:
            errors.append(f"line {line_no}: visits={visits} expected {state_counts[name]} for {name}")
        if name not in seen_order:
            seen_order.append(name)
        if coverage != len(seen_order):
            errors.append(f"line {line_no}: coverage={coverage} expected {len(seen_order)}")
        events.append(
            {
                "line": line_no,
                "seq": seq,
                "name": name,
                "prev": fields["prev"],
                "trigger": fields.get("trigger"),
                "detail": fields.get("detail"),
                "frame": frame,
                "elapsed_ms": elapsed_ms,
                "dwell_ms": dwell_ms,
                "visits": visits,
                "coverage": coverage,
            }
        )

    flow_covered = [state for state in FLOW_STATES if state in state_counts]
    missing_states = [state for state in FLOW_STATES if state not in state_counts]

    if require_full_flow and not events:
        errors.append("no STATE records found")
    if len(summaries) == 0:
        errors.append("missing STATE_SUMMARY record")
    elif len(summaries) > 1:
        errors.append(f"expected exactly one STATE_SUMMARY record, found {len(summaries)}")
    summary_fields: dict[str, str] = summaries[-1]["fields"] if summaries else {}
    if summaries:
        summary = summaries[-1]["fields"]
        try:
            transitions = int(summary.get("transitions", ""))
        except ValueError:
            transitions = -1
            errors.append("STATE_SUMMARY: missing/invalid transitions")
        if transitions != len(events):
            errors.append(f"STATE_SUMMARY: transitions={transitions} expected {len(events)}")
        coverage_field = summary.get("coverage", "")
        expected_coverage = f"{len(flow_covered)}/{len(FLOW_STATES)}"
        if coverage_field != expected_coverage:
            errors.append(
                f"STATE_SUMMARY: coverage={coverage_field!r} expected {expected_coverage}"
            )
        if require_full_flow and coverage_field != f"{len(FLOW_STATES)}/{len(FLOW_STATES)}":
            errors.append(
                f"STATE_SUMMARY: incomplete flow coverage {coverage_field}, expected "
                f"{len(FLOW_STATES)}/{len(FLOW_STATES)}"
            )
        expected_missing = "none" if not missing_states else ",".join(missing_states)
        if summary.get("missing") != expected_missing:
            errors.append(
                f"STATE_SUMMARY: missing={summary.get('missing')!r} expected {expected_missing!r}"
            )
        if events and summary.get("current") != events[-1]["name"]:
            errors.append(
                f"STATE_SUMMARY: current={summary.get('current')!r} expected {events[-1]['name']!r}"
            )
        visits_field = summary.get("visits", "")
        expected_visits = "none" if not state_counts else ",".join(
            f"{state}:{state_counts[state]}" for state in FLOW_STATES if state in state_counts
        )
        if visits_field != expected_visits:
            errors.append(f"STATE_SUMMARY: visits={visits_field!r} expected {expected_visits!r}")
        if missing_states and require_full_flow:
            errors.append(f"missing flow states: {','.join(missing_states)}")

    checks = [
        {"name": "state_records_present", "ok": bool(events), "detail": f"events={len(events)}"},
        {
            "name": "flow_coverage_9_of_9",
            "ok": (not require_full_flow) or len(flow_covered) == len(FLOW_STATES),
            "detail": f"covered={len(flow_covered)}/{len(FLOW_STATES)} missing={','.join(missing_states) or 'none'}",
        },
        {
            "name": "state_summary_valid",
            "ok": bool(summaries) and not any(e.startswith("STATE_SUMMARY") for e in errors),
            "detail": f"summaries={len(summaries)} transitions={len(events)}",
        },
        {"name": "state_sequence_valid", "ok": not errors, "detail": f"errors={len(errors)}"},
    ]
    if errors:
        checks[3]["detail"] = "; ".join(errors[:8])
    return make_result(
        command="state-audit",
        passed=not errors,
        checks=checks,
        details={
            "events": events,
            "state_order": seen_order,
            "state_counts": {state: state_counts[state] for state in FLOW_STATES if state in state_counts},
            "missing_states": missing_states,
            "summary": summary_fields,
            "errors": errors,
        },
    )


# ---------------------------------------------------------------------------
# Source audit
# ---------------------------------------------------------------------------

# Required real-runtime include headers/identifiers expected to be wired by the
# p28 entry/ports.  This list is intentionally checked as "at least N of"
# distinct subsystem references in ps4_app sources plus specific hard markers,
# so legitimate refactors of the owner's engine do not produce false failures.
RUNTIME_SUBSYSTEM_PATTERNS: dict[str, tuple[str, ...]] = {
    "runtime_app": ("runtime/runtime_app.h", "run_runtime_session", "RuntimeSession", "RuntimeEngine"),
    "story_event": ("story/", "event_runtime", "EventRuntime", "EventScript"),
    "gameplay": ("gameplay/", "bar_runtime", "search_runtime", "BarRuntime", "SearchRuntime", "GameSession"),
    "ui": ("ui/", "UiScreen", "ui_screen", "UiRenderer", "Dialog"),
    "render": ("render/renderer.h", "render/ps4/ps4_video_presenter.h", "Renderer", "overlay_callback"),
    "audio": ("audio/", "Mixer", "Ps4AudioRuntime"),
    "input": ("input/", "RuntimeInput", "InputRouter", "Input"),
    "video": ("video/", "VideoService", "video_service"),
    "persistence": ("persistence/", "PersistenceService", "SaveSlot", "save::"),
    "assets": ("assets/", "AssetRegistry"),
}


def audit_source(repo_root: Path) -> dict[str, Any]:
    repo = Path(repo_root).resolve()
    entry = repo / "src/ps4_app/ps4_entry.cpp"
    ports_cpp = repo / "src/ps4_app/ps4_runtime_ports.cpp"
    ports_h = repo / "src/ps4_app/ps4_runtime_ports.h"
    facade_h = repo / "src/ps4_app/runtime_facade.h"
    telemetry_h = repo / "src/ps4_app/runtime_state_telemetry.h"
    checks: list[dict[str, Any]] = []

    files = {
        "entry": entry,
        "ports_cpp": ports_cpp,
        "ports_h": ports_h,
        "facade_h": facade_h,
        "state_telemetry_h": telemetry_h,
    }
    contents: dict[str, str] = {}
    for key, path in files.items():
        exists = path.is_file()
        check(checks, f"file:{key}", exists, str(path.relative_to(repo)) if exists else f"missing: {path}")
        if exists:
            contents[key] = path.read_text(encoding="utf-8", errors="replace")

    ps4_app_dir = repo / "src/ps4_app"
    all_sources: dict[str, str] = {}
    for path in sorted(ps4_app_dir.glob("*")):
        if path.suffix in (".cpp", ".h", ".hpp") and path.is_file():
            all_sources[str(path.relative_to(repo))] = path.read_text(encoding="utf-8", errors="replace")
    joined = "\n".join(all_sources.values())

    entry_text = contents.get("entry", "")
    ports_cpp_text = contents.get("ports_cpp", "")
    ports_h_text = contents.get("ports_h", "")

    # 1. Legacy s12 shell black-frame loop: ports must not be the old direct
    #    beginFrame(Color::black()) + endFrame() every frame without any real
    #    runtime/overlay path.  The old shell had `exitRequested() { return false; }`
    #    and no state telemetry / overlay callback; require those are gone.
    legacy_exit_false = re.search(
        r"bool\s+Ps4RuntimePorts::exitRequested\s*\(\s*\)\s*const\s*\{\s*return\s+false\s*;\s*\}",
        ports_cpp_text,
    )
    check(
        checks,
        "legacy_exit_requested_removed",
        legacy_exit_false is None,
        "still `return false`" if legacy_exit_false else "exitRequested no longer hardcoded false",
    )

    # 2. State telemetry must be wired in the app sources.
    telemetry_used = "RuntimeStateTelemetry" in joined and (
        "stateTelemetry" in joined or "RuntimeStateTelemetry::enter" in joined or ".enter(" in joined
    )
    check(
        checks,
        "state_telemetry_wired",
        telemetry_used,
        "RuntimeStateTelemetry/stateTelemetry referenced" if telemetry_used else "no state telemetry wiring found",
    )
    check(
        checks,
        "state_telemetry_compiled",
        telemetry_h.is_file() and (repo / "src/ps4_app/runtime_state_telemetry.cpp").is_file(),
        "runtime_state_telemetry.h/.cpp present"
        if (repo / "src/ps4_app/runtime_state_telemetry.cpp").is_file()
        else "runtime_state_telemetry.{h,cpp} missing",
    )

    # 3. Real runtime subsystem references across ps4_app sources.  The p28
    #    entry must drive the recovered runtime, not just platform/audio/video
    #    services.  Count distinct subsystem groups referenced by includes or
    #    identifiers.
    subsystem_hits: dict[str, list[str]] = {}
    for group, patterns in RUNTIME_SUBSYSTEM_PATTERNS.items():
        hits = [pat for pat in patterns if pat in joined]
        if hits:
            subsystem_hits[group] = hits
    required_groups = len(RUNTIME_SUBSYSTEM_PATTERNS) - 1  # allow one indirect/missing group
    check(
        checks,
        "real_runtime_subsystems_wired",
        len(subsystem_hits) >= required_groups,
        f"{len(subsystem_hits)}/{len(RUNTIME_SUBSYSTEM_PATTERNS)} groups: "
        + ",".join(sorted(subsystem_hits)),
    )

    # 4. The entry must actually invoke a real runtime/gameplay flow path, not
    #    just boot the RuntimeFacade service shell.  Detect either a real
    #    runtime engine/session call or flow-state transitions inside ps4_app.
    engine_patterns = (
        "run_runtime_session",
        "RuntimeSession",
        "RuntimeEngine",
        "GameSession",
        "BootFlow",
        "TitleScreen",
        "BarRuntime",
        "SearchRuntime",
        "EventRuntime",
        "RuntimeFlowState",
    )
    engine_hits = [pat for pat in engine_patterns if pat in joined]
    check(
        checks,
        "real_flow_driver_present",
        len(engine_hits) >= 2,
        f"hits={','.join(engine_hits) or 'none'}",
    )

    # 5. All nine canonical flow states must be reachable from the real flow
    #    (either RuntimeStateTelemetry enum names in the entry/engine or
    #    explicit enter(RuntimeFlowState::X) transitions).
    flow_enum = ("Boot", "Title", "Menu", "Bar", "Search", "Result", "Pause", "Settings", "SaveLoad")
    enum_hits = [name for name in flow_enum if f"RuntimeFlowState::{name}" in joined]
    check(
        checks,
        "all_nine_flow_states_referenced",
        len(enum_hits) == len(flow_enum),
        f"{len(enum_hits)}/{len(flow_enum)}: {','.join(enum_hits) or 'none'}",
    )

    # 6. GNM presenter / overlay seam wired in ports.
    has_overlay = "overlay_callback" in joined
    check(checks, "overlay_presenter_seam", has_overlay, "overlay_callback present" if has_overlay else "missing")

    # 7. No placeholder/stub wording introduced in ps4_entry/ports (excluding
    #    comments that explicitly describe a blocked/hardware-pending item is
    #    allowed; only flag obvious runtime stub markers).
    stub_markers = ("placeholder", "TODO(p28)", "FIXME(p28)", "fake runtime", "not implemented")
    hits: list[str] = []
    for name, text in (("ps4_entry.cpp", entry_text), ("ps4_runtime_ports.cpp", ports_cpp_text),
                       ("ps4_runtime_ports.h", ports_h_text)):
        lowered = text.lower()
        for marker in stub_markers:
            if marker.lower() in lowered:
                hits.append(f"{name}:{marker}")
    check(checks, "no_placeholder_stub_markers", not hits, ",".join(hits) or "none")

    details = {
        "repo_root": str(repo),
        "files_checked": sorted(all_sources),
        "subsystem_hits": subsystem_hits,
        "engine_hits": engine_hits,
        "flow_enum_hits": enum_hits,
    }
    return make_result(
        command="source-audit",
        passed=all(c["ok"] for c in checks),
        checks=checks,
        details=details,
    )


# ---------------------------------------------------------------------------
# PS4 GNM-ON build
# ---------------------------------------------------------------------------


def host_platform_tools() -> tuple[str, str]:
    """Return (OpenOrbis bin/<dir> name, executable suffix) for the host OS."""
    if os.name == "nt":
        return "windows", ".exe"
    if sys.platform == "darwin":
        return "macos", ""
    return "linux", ""


def build_ps4_gnm(
    repo_root: Path,
    *,
    toolchain: Path,
    opengnm_include: Path,
    opengnm_library: Path | None,
    opengnm_source: Path | None,
    build_dir: Path,
    out_dir: Path,
    profile: str = "p28",
    jobs: int = 4,
    cmake: str | None = None,
    clang: str | None = None,
    clangxx: str | None = None,
    ld: str | None = None,
    ar: str | None = None,
    ranlib: str | None = None,
    generator: str | None = None,
    ninja: str | None = None,
    timeout: float = 3600.0,
    run_fself: bool = True,
    require_symbols: Iterable[str] = (),
    export_dir: Path | None = None,
) -> dict[str, Any]:
    repo = Path(repo_root).resolve()
    toolchain = Path(toolchain).resolve()
    build_dir = Path(build_dir).resolve()
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    logs_dir = out_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    checks: list[dict[str, Any]] = []
    details: dict[str, Any] = {}

    cdir, exe_suffix = host_platform_tools()
    required_toolchain = list(TOOLCHAIN_REQUIRED) + [
        f"bin/{cdir}/create-fself{exe_suffix}",
    ]
    missing_tc = [rel for rel in required_toolchain if not (toolchain / rel).is_file()]
    if not check(checks, "toolchain_complete", not missing_tc, f"missing={','.join(missing_tc) or 'none'}"):
        return make_result(command="build-ps4-gnm", passed=False, checks=checks,
                           details={"repo_root": str(repo), "toolchain": str(toolchain)})

    cmake_bin = resolve_executable(cmake, ("cmake", "cmake.exe"), label="cmake")
    clang_bin = resolve_executable(clang, ("clang-18", "clang", "clang.exe"), extra_dirs=_win_tool_dirs(), label="clang")
    clangxx_bin = resolve_executable(clangxx, ("clang++-18", "clang++", "clang++.exe"), extra_dirs=_win_tool_dirs(), label="clang++")
    ld_bin = resolve_executable(ld, ("ld.lld-18", "ld.lld", "ld.lld.exe"), extra_dirs=_win_tool_dirs(), label="ld.lld")
    ar_bin = resolve_executable(ar, ("llvm-ar-18", "llvm-ar", "llvm-ar.exe"), extra_dirs=_win_tool_dirs(), label="llvm-ar")
    ranlib_bin = resolve_executable(
        ranlib, ("llvm-ranlib-18", "llvm-ranlib", "llvm-ranlib.exe"), extra_dirs=_win_tool_dirs(), label="llvm-ranlib"
    )

    libopengnm: Path | None = Path(opengnm_library).resolve() if opengnm_library else None
    if libopengnm is None:
        if opengnm_source is None:
            raise VerifyError("either --libopengnm or --opengnm-dir is required")
        opengnm_source = Path(opengnm_source).resolve()
        lib_out = build_dir / "opengnm-ps4"
        log_path = logs_dir / "opengnm-ps4-build.log"
        cmd = [
            sys.executable,
            str(repo / "scripts/ps4/opengnm/build_opengnm_ps4.py"),
            "--opengnm-dir",
            str(opengnm_source),
            "--toolchain",
            str(toolchain),
            "--out-dir",
            str(lib_out),
            "--cc",
            clang_bin,
            "--ar",
            ar_bin,
            "--jobs",
            str(jobs),
        ]
        result = run_cmd(cmd, cwd=repo, timeout=timeout)
        log_path.write_text(
            f"$ {' '.join(cmd)}\n[exit {result.returncode}]\n{result.stdout}\n{result.stderr}\n",
            encoding="utf-8",
        )
        if not check(checks, "libopengnm_build", result.returncode == 0 and (lib_out / "libopengnm.a").is_file(),
                     f"log={log_path}"):
            return make_result(command="build-ps4-gnm", passed=False, checks=checks,
                               details={"repo_root": str(repo), "opengnm_log": str(log_path)})
        libopengnm = lib_out / "libopengnm.a"
        details["opengnm_build_info"] = str(lib_out / "opengnm-ps4-build-info.txt")
    opengnm_include = Path(opengnm_include).resolve()
    opengnm_header = opengnm_include / "gnmdriver.h"
    if not check(checks, "opengnm_include_present", opengnm_header.is_file(),
                 str(opengnm_header) if opengnm_header.is_file() else f"missing {opengnm_header}"):
        return make_result(command="build-ps4-gnm", passed=False, checks=checks,
                           details={"repo_root": str(repo)})
    if not check(checks, "libopengnm_present", libopengnm is not None and libopengnm.is_file() and libopengnm.stat().st_size > 0,
                 f"{libopengnm} bytes={libopengnm.stat().st_size if libopengnm and libopengnm.is_file() else 0}"):
        return make_result(command="build-ps4-gnm", passed=False, checks=checks,
                           details={"repo_root": str(repo)})

    build_dir.mkdir(parents=True, exist_ok=True)
    gen_args: list[str] = []
    generator_label = generator or ""
    if not generator:
        ninja_bin = None
        try:
            ninja_bin = resolve_executable(ninja, ("ninja", "ninja.exe"), label="ninja")
        except VerifyError:
            ninja_bin = None
        if ninja_bin:
            gen_args = ["-G", "Ninja", f"-DCMAKE_MAKE_PROGRAM={ninja_bin}"]
            generator_label = "Ninja"
        elif os.name == "nt":
            gen_args = ["-G", "MinGW Makefiles"]
            generator_label = "MinGW Makefiles"
        else:
            gen_args = ["-G", "Unix Makefiles"]
            generator_label = "Unix Makefiles"
    else:
        gen_args = ["-G", generator]

    configure_cmd = [
        cmake_bin,
        "-S",
        str(repo),
        "-B",
        str(build_dir),
        *gen_args,
        f"-DCMAKE_TOOLCHAIN_FILE={repo / 'cmake/toolchains/ps4.cmake'}",
        f"-DPS4_TOOLCHAIN={toolchain}",
        "-DCMAKE_BUILD_TYPE=Release",
        "-DDG_BUILD_TESTS=OFF",
        "-DDG_RENDER_PS4_GNM=ON",
        f"-DDG_OPENGNM_INCLUDE_DIR={opengnm_include}",
        f"-DDG_OPENORBIS_INCLUDE_DIR={toolchain / 'include'}",
        f"-DDG_OPENGNM_LIBRARY={libopengnm}",
        "-DDG_PS4_SHADER_DIR=/app0/assets/shaders",
        f"-DPS4_CLANG={clang_bin}",
        f"-DPS4_CLANGXX={clangxx_bin}",
        f"-DPS4_LD={ld_bin}",
        f"-DPS4_AR={ar_bin}",
        f"-DPS4_RANLIB={ranlib_bin}",
    ]
    configure_log = logs_dir / "cmake-configure.log"
    configure = run_cmd(configure_cmd, cwd=repo, timeout=timeout)
    configure_log.write_text(
        f"$ {' '.join(configure_cmd)}\n[exit {configure.returncode}]\n{configure.stdout}\n{configure.stderr}\n",
        encoding="utf-8",
    )
    configure_ok = configure.returncode == 0
    configure_tail = (configure.stdout + configure.stderr).strip().splitlines()[-1:] or [""]
    if not check(checks, "cmake_configure_gnm_on", configure_ok, f"log={configure_log} tail={configure_tail[0]}") :
        return make_result(command="build-ps4-gnm", passed=False, checks=checks,
                           details={"repo_root": str(repo), "configure_log": str(configure_log)})

    build_cmd = [cmake_bin, "--build", str(build_dir), "--target", "drunken_goddess", "--parallel", str(jobs)]
    build_log = logs_dir / "cmake-build.log"
    build = run_cmd(build_cmd, cwd=repo, timeout=timeout)
    build_log.write_text(
        f"$ {' '.join(build_cmd)}\n[exit {build.returncode}]\n{build.stdout}\n{build.stderr}\n",
        encoding="utf-8",
    )
    built_elf = build_dir / "bin" / "drunken_goddess"
    build_ok = build.returncode == 0 and built_elf.is_file() and built_elf.stat().st_size > 0
    if not check(checks, "build_drunken_goddess", build_ok,
                 f"log={build_log} bytes={built_elf.stat().st_size if built_elf.is_file() else 0}"):
        return make_result(command="build-ps4-gnm", passed=False, checks=checks,
                           details={"repo_root": str(repo), "build_log": str(build_log)})

    elf_out = out_dir / "drunken_goddess.elf"
    shutil.copy2(built_elf, elf_out)
    elf_audit = audit_elf(
        elf_out,
        profile=profile,
        require_symbols=require_symbols,
    )
    for item in elf_audit["checks"]:
        check(checks, f"elf:{item['name']}", item["ok"], item.get("detail", ""))
    details["elf"] = elf_audit["details"]
    details["elf_audit"] = elf_audit

    # Real GNM-ON proof: the configured build must have compiled the OpenGNM
    # device translation unit with DG_PS4_GNM=1 and linked libopengnm.a (check
    # the compile command line in compile_commands/build.ninja or the linked
    # binary's GNM symbols already covered above).  Record tool/version info.
    details["tools"] = {
        "cmake": cmake_bin,
        "generator": generator_label,
        "clang": clang_bin,
        "clangxx": clangxx_bin,
        "ld": ld_bin,
        "ar": ar_bin,
        "ranlib": ranlib_bin,
        "libopengnm": str(libopengnm),
        "libopengnm_bytes": libopengnm.stat().st_size,
        "libopengnm_sha256": sha256_file(libopengnm),
        "toolchain": str(toolchain),
        "opengnm_include": str(opengnm_include),
        "configure_log": str(configure_log),
        "build_log": str(build_log),
        "build_dir": str(build_dir),
        "out_dir": str(out_dir),
    }

    if run_fself:
        create_fself = toolchain / "bin" / cdir / f"create-fself{exe_suffix}"
        oelf_out = out_dir / "drunken_goddess.oelf"
        eboot_out = out_dir / "drunken_goddess.eboot.bin"
        fself_cmd = [
            str(create_fself),
            f"-in={elf_out}",
            f"-out={oelf_out}",
            f"-eboot={eboot_out}",
            "--paid",
            "0x3800000000000011",
        ]
        fself_log = logs_dir / "create-fself.log"
        # create-fself.exe (OpenOrbis v0.5.4) resolves its lib/headers from
        # OO_PS4_TOOLCHAIN; export it just like build-ps4-gnm.sh does.
        fself_env = os.environ.copy()
        fself_env["OO_PS4_TOOLCHAIN"] = str(toolchain)
        fself = run_cmd(fself_cmd, cwd=repo, timeout=timeout, env=fself_env)
        fself_log.write_text(
            f"$ {' '.join(fself_cmd)}\n[exit {fself.returncode}]\n{fself.stdout}\n{fself.stderr}\n",
            encoding="utf-8",
        )
        oelf_ok = oelf_out.is_file() and oelf_out.read_bytes()[:4] == b"\x7fELF"
        eboot_ok = eboot_out.is_file() and eboot_out.read_bytes()[:4] == b"\x4f\x15\x3d\x1d"
        check(checks, "create_fself_oelf", fself.returncode == 0 and oelf_ok,
              f"bytes={oelf_out.stat().st_size if oelf_out.is_file() else 0} log={fself_log}")
        check(checks, "create_fself_eboot", fself.returncode == 0 and eboot_ok,
              f"bytes={eboot_out.stat().st_size if eboot_out.is_file() else 0} magic={eboot_out.read_bytes()[:4].hex() if eboot_out.is_file() else ''}")
        readoelf = toolchain / "bin" / cdir / f"readoelf{exe_suffix}"
        if readoelf.is_file() and oelf_ok:
            ro = run_cmd([str(readoelf), "-h", str(oelf_out)], cwd=repo, timeout=timeout, env=fself_env)
            ro_log = logs_dir / "readoelf-header.txt"
            ro_log.write_text(ro.stdout + ro.stderr, encoding="utf-8")
            ro_text = ro.stdout + ro.stderr
            check(checks, "oelf_header_parse", ro.returncode == 0, f"exit={ro.returncode} log={ro_log}")
            check(checks, "oelf_sce_executable", "SCE Executable" in ro_text, "readoelf header type")
            check(checks, "oelf_em_x86_64", "EM_X86_64" in ro_text, "readoelf machine")
        details["fself"] = {
            "oelf": str(oelf_out),
            "oelf_bytes": oelf_out.stat().st_size if oelf_out.is_file() else 0,
            "oelf_sha256": sha256_file(oelf_out) if oelf_out.is_file() else "",
            "eboot": str(eboot_out),
            "eboot_bytes": eboot_out.stat().st_size if eboot_out.is_file() else 0,
            "eboot_sha256": sha256_file(eboot_out) if eboot_out.is_file() else "",
        }

    if export_dir is not None:
        exp = Path(export_dir).resolve()
        exp.mkdir(parents=True, exist_ok=True)
        for name in ("drunken_goddess.elf", "drunken_goddess.oelf", "drunken_goddess.eboot.bin"):
            src_file = out_dir / name
            if src_file.is_file():
                shutil.copy2(src_file, exp / name)
        details["export_dir"] = str(exp)

    return make_result(
        command=f"build-ps4-gnm profile={profile}",
        passed=all(c["ok"] for c in checks),
        checks=checks,
        details=details,
    )


# ---------------------------------------------------------------------------
# Host build/test check
# ---------------------------------------------------------------------------

DEFAULT_HOST_TARGETS = (
    "dg_ps4_app_tests",
    "dg_ps4_state_telemetry_tests",
    "dg_runtime",
    "dg_runtime_app_tests",
)
# Only the p28-relevant host tests: every host test declared by
# tests/ps4_app/CMakeLists.txt (PS4 entry facade, real-flow state telemetry
# observer, plus any p28 runtime-entry tests the owner adds) and the runtime
# CLI replay golden.  A broad `dg_ps4_` regex would match unrelated PS4 test
# executables that this target list intentionally does not build.
DEFAULT_CTEST_TESTS = (
    "dg_ps4_app_tests",
    "dg_ps4_state_telemetry_tests",
    "dg_runtime_cli_replay_golden",
)
DEFAULT_CTEST_REGEX = "^(" + "|".join(DEFAULT_CTEST_TESTS) + ")$"


def discover_ps4_app_host_tests(repo_root: Path) -> tuple[list[str], list[str]]:
    """Return (executable targets, ctest names) declared in tests/ps4_app.

    This keeps ``host-check`` correct as p28 adds or renames host tests instead
    of hard-coding only the targets that existed before the owner's branch.
    """
    cmake = Path(repo_root) / "tests/ps4_app/CMakeLists.txt"
    targets: list[str] = []
    tests: list[str] = []
    if cmake.is_file():
        text = cmake.read_text(encoding="utf-8", errors="replace")
        for match in re.finditer(r"add_executable\(\s*([A-Za-z0-9_]+)", text):
            name = match.group(1)
            if name not in targets:
                targets.append(name)
        for match in re.finditer(r"add_test\(\s*NAME\s+([A-Za-z0-9_]+)", text):
            name = match.group(1)
            if name not in tests:
                tests.append(name)
    return targets, tests


def default_host_targets_and_regex(repo_root: Path) -> tuple[list[str], str]:
    discovered_targets, discovered_tests = discover_ps4_app_host_tests(repo_root)
    targets: list[str] = []
    for name in [*discovered_targets, *DEFAULT_HOST_TARGETS]:
        if name not in targets:
            targets.append(name)
    tests: list[str] = []
    for name in [*discovered_tests, *DEFAULT_CTEST_TESTS]:
        if name not in tests:
            tests.append(name)
    regex = "^(" + "|".join(re.escape(name) for name in tests) + ")$"
    return targets, regex


def _parse_ctest_targets(build_dir: Path, cmake_bin: str) -> set[str]:
    result = run_cmd([cmake_bin, "--build", str(build_dir), "--target", "help"], timeout=120.0)
    targets: set[str] = set()
    if result.returncode != 0:
        return targets
    for line in (result.stdout + "\n" + result.stderr).splitlines():
        text = line.strip()
        if not text or ":" not in text:
            continue
        left = text.split(":", 1)[0].strip()
        if left and " " not in left and not left.startswith("["):
            targets.add(left)
            # Generator output may prefix the output path (e.g. bin/target).
            base = left.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
            if base.endswith(".exe"):
                targets.add(base[:-4])
    return targets


def host_check(
    repo_root: Path,
    *,
    build_dir: Path,
    configure: bool = False,
    targets: Iterable[str] = (),
    ctest_regex: str | None = None,
    jobs: int = 4,
    generator: str | None = None,
    cc: str | None = None,
    cxx: str | None = None,
    timeout: float = 1800.0,
    telemetry_log: Path | None = None,
) -> dict[str, Any]:
    repo = Path(repo_root).resolve()
    build_dir = Path(build_dir).resolve()
    checks: list[dict[str, Any]] = []
    details: dict[str, Any] = {"repo_root": str(repo), "build_dir": str(build_dir)}
    cmake_bin = resolve_executable(None, ("cmake", "cmake.exe"), label="cmake")

    cache = build_dir / "CMakeCache.txt"
    if configure or not cache.is_file():
        gen_args: list[str] = []
        if generator:
            gen_args = ["-G", generator]
        elif os.name == "nt" and shutil.which("ninja"):
            gen_args = ["-G", "Ninja"]
        configure_cmd = [
            cmake_bin,
            "-S",
            str(repo),
            "-B",
            str(build_dir),
            *gen_args,
            "-DCMAKE_BUILD_TYPE=Release",
            "-DDG_BUILD_TESTS=ON",
        ]
        if cc:
            configure_cmd.append(f"-DCMAKE_C_COMPILER={cc}")
        if cxx:
            configure_cmd.append(f"-DCMAKE_CXX_COMPILER={cxx}")
        elif os.name == "nt" and not shutil.which("cl"):
            gxx = shutil.which("g++")
            gcc = shutil.which("gcc")
            if gxx and gcc:
                configure_cmd.extend([f"-DCMAKE_CXX_COMPILER={gxx}", f"-DCMAKE_C_COMPILER={gcc}"])
        cfg = run_cmd(configure_cmd, cwd=repo, timeout=timeout)
        (build_dir / "p28_host_configure.log").write_text(
            f"$ {' '.join(configure_cmd)}\n[exit {cfg.returncode}]\n{cfg.stdout}\n{cfg.stderr}\n",
            encoding="utf-8",
        )
        if not check(checks, "host_cmake_configure", cfg.returncode == 0,
                     f"log={build_dir / 'p28_host_configure.log'}"):
            return make_result(command="host-check", passed=False, checks=checks, details=details)

    default_targets, default_regex = default_host_targets_and_regex(repo)
    if ctest_regex is None:
        ctest_regex = default_regex
    available_targets = _parse_ctest_targets(build_dir, cmake_bin)
    requested = list(targets) if targets else default_targets
    existing = [t for t in requested if not available_targets or t in available_targets]
    # Targets that cannot be resolved from the help output are still attempted
    # (some generators do not list targets cleanly); build failures are caught.
    details["targets_requested"] = requested
    details["targets_built"] = []
    build_ok = True
    for target in existing:
        build_res = run_cmd(
            [cmake_bin, "--build", str(build_dir), "--target", target, "--parallel", str(jobs)],
            cwd=repo,
            timeout=timeout,
        )
        log_path = build_dir / f"p28_host_build_{target}.log"
        log_path.write_text(
            f"[exit {build_res.returncode}]\n{build_res.stdout}\n{build_res.stderr}\n", encoding="utf-8"
        )
        ok = build_res.returncode == 0
        check(checks, f"host_build:{target}", ok, f"log={log_path}")
        if ok:
            details["targets_built"].append(target)
        else:
            build_ok = False
    if not existing:
        check(checks, "host_targets_found", False, f"none of {requested} found")
        return make_result(command="host-check", passed=False, checks=checks, details=details)

    ctest_bin = shutil.which("ctest") or shutil.which("ctest.exe")
    if not ctest_bin:
        raise VerifyError("ctest not found on PATH")
    ctest_cmd = [ctest_bin, "--test-dir", str(build_dir), "-R", ctest_regex, "--output-on-failure"]
    ctest_res = run_cmd(ctest_cmd, cwd=repo, timeout=timeout)
    ctest_log = build_dir / "p28_host_ctest.log"
    ctest_log.write_text(
        f"$ {' '.join(ctest_cmd)}\n[exit {ctest_res.returncode}]\n{ctest_res.stdout}\n{ctest_res.stderr}\n",
        encoding="utf-8",
    )
    output = ctest_res.stdout + "\n" + ctest_res.stderr
    match = re.search(r"(\d+)% tests passed,\s*(\d+) tests failed out of\s*(\d+)", output)
    if match:
        percent, failed, total = int(match.group(1)), int(match.group(2)), int(match.group(3))
        ctest_ok = ctest_res.returncode == 0 and failed == 0 and total > 0
        detail = f"passed={total - failed}/{total} failed={failed} log={ctest_log}"
    else:
        ctest_ok = False
        percent = 0
        detail = f"no ctest summary parsed; exit={ctest_res.returncode} log={ctest_log}"
    check(checks, "host_ctest", ctest_ok, detail)
    details["ctest"] = {
        "regex": ctest_regex,
        "returncode": ctest_res.returncode,
        "summary_match": bool(match),
        "log": str(ctest_log),
    }

    if telemetry_log is not None:
        telemetry_path = Path(telemetry_log)
        if not telemetry_path.is_file():
            check(checks, "telemetry_log_exists", False, str(telemetry_path))
        else:
            telemetry_text = telemetry_path.read_text(encoding="utf-8", errors="replace")
            analysis = analyze_state_telemetry(telemetry_text)
            for item in analysis["checks"]:
                check(checks, f"telemetry:{item['name']}", item["ok"], item.get("detail", ""))
            details["telemetry_audit"] = analysis["details"]

    return make_result(command="host-check", passed=all(c["ok"] for c in checks), checks=checks, details=details)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _add_common_out(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--out", type=Path, help="write JSON evidence to this path")
    parser.add_argument("--verbose", action="store_true", help="print every check, not just failures")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_elf = sub.add_parser("elf-audit", help="audit an existing PS4 runtime ELF")
    p_elf.add_argument("--elf", required=True, type=Path)
    p_elf.add_argument("--profile", choices=sorted(PROFILES), default="p28")
    p_elf.add_argument("--readelf")
    p_elf.add_argument("--nm")
    p_elf.add_argument("--require-symbol", action="append", default=[])
    _add_common_out(p_elf)

    p_state = sub.add_parser("state-audit", help="validate STATE / STATE_SUMMARY telemetry")
    p_state.add_argument("--log", required=True, type=Path)
    p_state.add_argument("--allow-partial", action="store_true", help="do not require all 9 flow states")
    _add_common_out(p_state)

    p_source = sub.add_parser("source-audit", help="check p28 entry/ports sources")
    p_source.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[3])
    _add_common_out(p_source)

    p_build = sub.add_parser("build-ps4-gnm", help="build the runtime ELF with DG_RENDER_PS4_GNM=ON")
    p_build.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[3])
    p_build.add_argument("--toolchain", required=True, type=Path,
                         help="OpenOrbis toolchain root (contains include/, lib/, link.x, bin/)")
    p_build.add_argument("--opengnm-include", required=True, type=Path)
    p_build.add_argument("--libopengnm", type=Path, help="prebuilt Orbis libopengnm.a")
    p_build.add_argument("--opengnm-dir", type=Path, help="pinned OpenGNM source checkout (built if --libopengnm omitted)")
    p_build.add_argument("--build-dir", required=True, type=Path)
    p_build.add_argument("--out-dir", required=True, type=Path)
    p_build.add_argument("--export-dir", type=Path, help="copy ELF/OELF/eboot here after the build")
    p_build.add_argument("--profile", choices=sorted(PROFILES), default="p28")
    p_build.add_argument("--jobs", type=int, default=4)
    p_build.add_argument("--cmake")
    p_build.add_argument("--clang")
    p_build.add_argument("--clangxx")
    p_build.add_argument("--ld")
    p_build.add_argument("--ar")
    p_build.add_argument("--ranlib")
    p_build.add_argument("--generator")
    p_build.add_argument("--ninja")
    p_build.add_argument("--require-symbol", action="append", default=[])
    p_build.add_argument("--skip-fself", action="store_true")
    p_build.add_argument("--timeout", type=float, default=3600.0)
    _add_common_out(p_build)

    p_host = sub.add_parser("host-check", help="build host tests and run the p28 ctest subset")
    p_host.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[3])
    p_host.add_argument("--build-dir", required=True, type=Path)
    p_host.add_argument("--configure", action="store_true")
    p_host.add_argument("--target", action="append", dest="targets", default=[])
    p_host.add_argument("--ctest-regex", default=None,
                        help="override the default p28 ctest regex (tests/ps4_app tests + runtime golden)")
    p_host.add_argument("--jobs", type=int, default=4)
    p_host.add_argument("--generator")
    p_host.add_argument("--cc")
    p_host.add_argument("--cxx")
    p_host.add_argument("--telemetry-log", type=Path)
    p_host.add_argument("--timeout", type=float, default=1800.0)
    _add_common_out(p_host)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "elf-audit":
            result = audit_elf(
                args.elf,
                profile=args.profile,
                readelf=args.readelf,
                nm=args.nm,
                require_symbols=args.require_symbol,
            )
        elif args.command == "state-audit":
            text = Path(args.log).read_text(encoding="utf-8", errors="replace")
            result = analyze_state_telemetry(text, require_full_flow=not args.allow_partial)
        elif args.command == "source-audit":
            result = audit_source(args.repo_root)
        elif args.command == "build-ps4-gnm":
            result = build_ps4_gnm(
                args.repo_root,
                toolchain=args.toolchain,
                opengnm_include=args.opengnm_include,
                opengnm_library=args.libopengnm,
                opengnm_source=args.opengnm_dir,
                build_dir=args.build_dir,
                out_dir=args.out_dir,
                profile=args.profile,
                jobs=args.jobs,
                cmake=args.cmake,
                clang=args.clang,
                clangxx=args.clangxx,
                ld=args.ld,
                ar=args.ar,
                ranlib=args.ranlib,
                generator=args.generator,
                ninja=args.ninja,
                timeout=args.timeout,
                run_fself=not args.skip_fself,
                require_symbols=args.require_symbol,
                export_dir=args.export_dir,
            )
        elif args.command == "host-check":
            result = host_check(
                args.repo_root,
                build_dir=args.build_dir,
                configure=args.configure,
                targets=args.targets,
                ctest_regex=args.ctest_regex,
                jobs=args.jobs,
                generator=args.generator,
                cc=args.cc,
                cxx=args.cxx,
                timeout=args.timeout,
                telemetry_log=args.telemetry_log,
            )
        else:  # pragma: no cover - argparse enforces choices
            parser.error(f"unknown command {args.command}")
            return 1
    except VerifyError as exc:
        print(f"verify_p28: error: {exc}", file=sys.stderr)
        return 1
    if args.out:
        write_json(args.out, result)
        print(f"evidence: {args.out}")
    print_summary(result, verbose=args.verbose)
    return 0 if result["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
