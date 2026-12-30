#!/usr/bin/env python3
"""p20 host playthrough probe (helper agent-34).

Runs the built ``dg_runtime`` host executable over the committed parity replay
scenario scripts, reads the ``dg-parity-trace-v1`` JSONL trace emitted by
``--jsonl-trace`` and reports which canonical screens the host runtime actually
reaches.  This is a diagnostic probe for the p20 acceptance criterion:

    boot -> title -> menu -> bar round -> search -> result -> pause/settings
    -> save/load

It never fabricates values: every screen name, state name and counter comes
from the JSONL trace the host binary wrote.  Standard library only, so it runs
on Windows/Linux host CI without building extra Python packages.

Usage:
    python tools/qa/p20_host_playthrough_probe.py \
        --binary build/host/bin/dg_runtime.exe \
        --repo-root . \
        --out analysis/parity/p20_host_playthrough_probe.json

Exit codes:
    0  probe ran and wrote the report (missing screen coverage is reported in
       the JSON as ``coverage.complete=false``; pass ``--strict`` to fail)
    1  --strict and required screen coverage is incomplete
    2  usage / runtime / trace error
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Sequence

TOOL_ID = "p20-host-playthrough-probe"
TOOL_VERSION = 1
TRACE_SCHEMA = "dg-parity-trace-v1"

# Canonical screen ids from docs/parity.md (REQUIRED_COVERAGE_SCREENS) plus
# "pause", which is part of the p20 playthrough acceptance wording.
P20_REQUIRED_SCREENS: Sequence[str] = (
    "boot",
    "title",
    "menu",
    "bar_round",
    "search",
    "result",
    "pause",
    "settings",
    "save",
    "load",
)

# Fallback scenario definitions if tools/parity/scenarios.json is unavailable.
FALLBACK_SCENARIOS: List[Dict[str, Any]] = [
    {
        "name": "ds4_boot_to_settings",
        "script": "scenarios/ds4_boot_to_settings.script",
        "ticks": 220,
        "flags": [],
        "seed": 0,
        "rng_probe": 0,
        "width": 160,
        "height": 90,
        "backend": "software",
    },
    {
        "name": "keyboard_fast_flow",
        "script": "scenarios/keyboard_fast_flow.script",
        "ticks": 44,
        "flags": ["--skip-boot-flow", "--skip-splash"],
        "seed": 0,
        "rng_probe": 0,
        "width": 160,
        "height": 90,
        "backend": "software",
    },
]

# Map dg_runtime raw top-state names to canonical screens, mirroring
# tools/parity/runner.py::runtime_screen(runtime_screen).
_APP_SCREEN = {
    "title": "title",
    "gameplay": "gameplay",
    "pause": "pause",
    "settings": "settings",
}
_BOOT_SCREENS = {
    "boot_checks": "boot",
    "splash": "boot",
    "loading": "boot",
    "boot_notice": "boot",
    "boot_logo": "boot",
    "language_select": "boot",
    "error": "error",
}
_CANONICAL_SCREENS = frozenset(
    {
        "boot",
        "title",
        "menu",
        "bar_round",
        "gameplay",
        "search",
        "result",
        "save",
        "load",
        "settings",
        "pause",
        "cutscene",
        "video",
        "error",
        "other",
    }
)


def runtime_screen(state: str) -> str:
    if state in _APP_SCREEN:
        return _APP_SCREEN[state]
    if state in _BOOT_SCREENS:
        return _BOOT_SCREENS[state]
    if state in _CANONICAL_SCREENS:
        return state
    return "other"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_scenarios(repo_root: Path) -> tuple[List[Dict[str, Any]], str]:
    scenarios_json = repo_root / "tools" / "parity" / "scenarios.json"
    if scenarios_json.is_file():
        data = json.loads(scenarios_json.read_text(encoding="utf-8"))
        scenarios = data.get("scenarios")
        if isinstance(scenarios, list) and scenarios:
            return scenarios, "tools/parity/scenarios.json"
    return FALLBACK_SCENARIOS, "builtin-fallback"


def validate_with_parity_schema(
    records: List[Dict[str, Any]], repo_root: Path
) -> Dict[str, Any]:
    """Best-effort validation against the p14 dg-parity-trace-v1 schema."""
    schema_path = repo_root / "tools" / "parity" / "schema.py"
    if not schema_path.is_file():
        return {"available": False, "errors_count": None, "errors_sample": []}
    import importlib.util

    spec = importlib.util.spec_from_file_location("_p20_parity_schema", schema_path)
    if spec is None or spec.loader is None:
        return {"available": False, "errors_count": None, "errors_sample": []}
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
        errors = module.validate_trace(records)
    except Exception as exc:  # noqa: BLE001 - schema import/validation is diagnostics only
        return {
            "available": True,
            "errors_count": None,
            "errors_sample": [f"{type(exc).__name__}: {exc}"],
        }
    return {
        "available": True,
        "errors_count": len(errors),
        "errors_sample": [str(e) for e in errors[:5]],
    }


def run_scenario(
    binary: Path,
    repo_root: Path,
    scenario: Dict[str, Any],
    work_dir: Path,
) -> Dict[str, Any]:
    name = str(scenario["name"])
    script_rel = str(scenario["script"])
    script_path = repo_root / "tools" / "parity" / script_rel
    if not script_path.is_file():
        raise FileNotFoundError(f"scenario script missing: {script_path}")
    trace_path = work_dir / f"{name}.jsonl"
    ticks = int(scenario.get("ticks", 120))
    tick_rate = int(scenario.get("tick_rate", 60))
    width = int(scenario.get("width", 160))
    height = int(scenario.get("height", 90))
    backend = str(scenario.get("backend", "software"))
    cmd: List[str] = [
        str(binary),
        "--ticks",
        str(ticks),
        "--fixed-dt",
        repr(1.0 / float(tick_rate)),
        "--script",
        str(script_path),
        "--jsonl-trace",
        str(trace_path),
        "--scenario",
        name,
        "--no-telemetry",
        "--data-root",
        str(repo_root),
        "--width",
        str(width),
        "--height",
        str(height),
        "--backend",
        backend,
    ]
    for flag in scenario.get("flags", []) or []:
        cmd.append(str(flag))
    if int(scenario.get("seed", 0) or 0):
        cmd.extend(["--seed", str(int(scenario["seed"]))])
    if int(scenario.get("rng_probe", 0) or 0):
        cmd.extend(["--rng-probe", str(int(scenario["rng_probe"]))])
    proc = subprocess.run(
        cmd,
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        timeout=120,
    )
    result: Dict[str, Any] = {
        "name": name,
        "script": "tools/parity/" + script_rel,
        "ticks_requested": ticks,
        "exit_code": proc.returncode,
        "stderr_tail": proc.stderr.strip().splitlines()[-3:] if proc.stderr else [],
    }
    if proc.returncode != 0:
        result["ok"] = False
        result["error"] = f"dg_runtime exited {proc.returncode}"
        return result
    if not trace_path.is_file():
        result["ok"] = False
        result["error"] = "dg_runtime did not write --jsonl-trace output"
        return result
    raw = trace_path.read_bytes()
    records: List[Dict[str, Any]] = []
    parse_error: str | None = None
    for lineno, line in enumerate(raw.decode("utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            parse_error = f"line {lineno}: {exc}"
            break
        if not isinstance(obj, dict):
            parse_error = f"line {lineno}: record is not an object"
            break
        records.append(obj)
    if parse_error is not None:
        result["ok"] = False
        result["error"] = parse_error
        return result
    if not records or records[0].get("type") != "header":
        result["ok"] = False
        result["error"] = "trace does not start with a header record"
        return result
    if records[0].get("schema") != TRACE_SCHEMA:
        result["ok"] = False
        result["error"] = f"unexpected trace schema {records[0].get('schema')!r}"
        return result
    if records[-1].get("type") != "summary":
        result["ok"] = False
        result["error"] = "trace does not end with a summary record"
        return result

    header = records[0]
    summary = records[-1]
    screens_reached: List[str] = []
    raw_states: List[str] = []
    transitions: List[Dict[str, Any]] = []
    # ``dg_runtime --jsonl-trace`` emits raw top-state names in ``screen``
    # records and ``state_transition`` records; external traces may use the
    # canonical ``state`` records documented in docs/parity.md.  Accept both.
    for rec in records:
        kind = rec.get("type")
        if kind == "screen":
            state_name = rec.get("top") or rec.get("screen")
            if isinstance(state_name, str):
                if state_name not in raw_states:
                    raw_states.append(state_name)
                canonical = runtime_screen(state_name)
                if canonical not in screens_reached:
                    screens_reached.append(canonical)
                transitions.append(
                    {
                        "tick": rec.get("tick"),
                        "kind": "screen",
                        "raw": state_name,
                        "screen": canonical,
                    }
                )
        elif kind == "state_transition":
            top = rec.get("top")
            if isinstance(top, str):
                if top not in raw_states:
                    raw_states.append(top)
                canonical = runtime_screen(top)
                if canonical not in screens_reached:
                    screens_reached.append(canonical)
            transitions.append(
                {
                    "tick": rec.get("tick"),
                    "kind": str(rec.get("kind", "")),
                    "raw": top,
                    "screen": runtime_screen(top) if isinstance(top, str) else None,
                    "stack": rec.get("stack"),
                }
            )
        elif kind == "state":
            state_name = rec.get("raw") or rec.get("screen")
            if isinstance(state_name, str):
                if state_name not in raw_states:
                    raw_states.append(state_name)
                canonical = runtime_screen(state_name)
            else:
                canonical = None
            screen = rec.get("screen") or canonical
            if isinstance(screen, str) and screen not in screens_reached:
                screens_reached.append(screen)
            transitions.append(
                {
                    "tick": rec.get("tick"),
                    "kind": "state",
                    "raw": state_name,
                    "screen": screen,
                    "phase": rec.get("phase"),
                }
            )
    header_screens = header.get("screens")
    if isinstance(header_screens, list):
        for screen in header_screens:
            if isinstance(screen, str) and screen not in screens_reached:
                screens_reached.append(screen)
    final_screen = summary.get("final_screen")
    if isinstance(final_screen, str) and final_screen not in screens_reached:
        screens_reached.append(final_screen)
    if final_screen is None and isinstance(summary.get("final_state"), str):
        final_screen = runtime_screen(summary["final_state"])
    record_types: Dict[str, int] = {}
    for rec in records:
        kind = str(rec.get("type", "?"))
        record_types[kind] = record_types.get(kind, 0) + 1
    schema_check = validate_with_parity_schema(records, repo_root)
    result.update(
        {
            "ok": True,
            "parity_schema": schema_check,
            "producer": header.get("capture_tool"),
            "source": header.get("source"),
            "provenance": header.get("provenance"),
            "trace_records": len(records),
            "record_types": record_types,
            "state_transitions": len(transitions),
            "screens_reached": screens_reached,
            "raw_states_reached": raw_states,
            "final_screen": final_screen,
            "final_state": summary.get("final_state"),
            "result": summary.get("result"),
            "summary_counters": summary.get("counters", {}),
            "trace_sha256": hashlib.sha256(raw).hexdigest(),
            "trace_bytes": len(raw),
            "transitions": transitions,
        }
    )
    return result


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument(
        "--binary",
        default=None,
        help="path to built dg_runtime executable (required)",
    )
    parser.add_argument(
        "--repo-root",
        default=None,
        help="repository root containing tools/parity (default: script's parents[2])",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="write JSON report to this path (default: stdout)",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="exit 1 when the required p20 screen coverage is incomplete",
    )
    args = parser.parse_args(argv)

    if not args.binary:
        parser.error("--binary is required")
    binary = Path(args.binary).resolve()
    if not binary.is_file():
        print(f"error: host binary not found: {binary}", file=sys.stderr)
        return 2
    repo_root = (
        Path(args.repo_root).resolve()
        if args.repo_root
        else Path(__file__).resolve().parents[2]
    )
    scenarios, scenario_source = load_scenarios(repo_root)
    if not scenarios:
        print("error: no scenarios available", file=sys.stderr)
        return 2
    results: List[Dict[str, Any]] = []
    union_screens: List[str] = []
    union_raw_states: List[str] = []
    errors: List[str] = []
    with tempfile.TemporaryDirectory(prefix="p20-probe-") as tmp:
        work_dir = Path(tmp)
        for scenario in scenarios:
            try:
                res = run_scenario(binary, repo_root, scenario, work_dir)
            except Exception as exc:  # noqa: BLE001 - report every failure
                res = {
                    "name": str(scenario.get("name", "?")),
                    "ok": False,
                    "error": f"{type(exc).__name__}: {exc}",
                }
            if not res.get("ok"):
                errors.append(f"{res.get('name')}: {res.get('error')}")
            for screen in res.get("screens_reached", []) or []:
                if screen not in union_screens:
                    union_screens.append(screen)
            for state in res.get("raw_states_reached", []) or []:
                if state not in union_raw_states:
                    union_raw_states.append(state)
            results.append(res)

    missing = [s for s in P20_REQUIRED_SCREENS if s not in union_screens]
    report: Dict[str, Any] = {
        "schema": "dgps4.p20.host-playthrough-probe.v1",
        "tool": TOOL_ID,
        "tool_version": TOOL_VERSION,
        "host_binary": {
            "name": binary.name,
            "sha256": sha256_file(binary),
            "bytes": binary.stat().st_size,
        },
        "scenarios_source": scenario_source,
        "scenarios": results,
        "coverage": {
            "required": list(P20_REQUIRED_SCREENS),
            "reached_union": union_screens,
            "raw_states_union": union_raw_states,
            "missing": missing,
            "complete": not missing,
        },
        "errors": errors,
        "verdict": (
            "PASS" if (not errors and not missing) else ("ERROR" if errors else "INCOMPLETE")
        ),
    }
    text = json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8", newline="\n")
        print(
            f"{report['verdict']}: scenarios={len(results)} "
            f"reached={','.join(union_screens)} "
            f"missing={','.join(missing) if missing else '-'} -> {out_path}"
        )
    else:
        sys.stdout.write(text)
    if errors:
        return 2
    if args.strict and missing:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
