#!/usr/bin/env python3
"""p20 host full-playthrough trace tool (validate / golden / determinism / record).

Extends the p14 ``dg-parity-trace-v1`` schema
(:mod:`tools.parity.schema`) with the p20 split-1/4 acceptance profile for the
host full-playthrough trace:

* base schema validation (canonical LF JSONL, strict fields, monotonic ticks);
* canonical byte encoding check (compact, sorted keys, ASCII escapes, LF);
* ``header.source == "port"`` and ``summary.result == "ok"``;
* ``header.screens`` lists all p20 required screens and the trace actually
  enters each of them (``state`` records with a matching ``screen``);
* the first ``state`` record enters ``boot``;
* a real save/load roundtrip: at least one ``save`` action ``save`` result
  ``ok`` with ``sha256``/``size`` and at least one ``save`` action ``load``
  result ``ok`` whose ``slot``/``sha256``/``size`` match a saved record;
* cue coverage (unless ``--no-require-cues``): at least one record each of
  ``input``, ``event``, ``audio``, ``video``, ``ui`` and ``save``.

Partial / boot-only traces are expected to fail the screen and cue checks;
every check is reported individually so gaps are actionable.  Use
``--no-require-cues`` only for diagnosing the schema/screen portion of an
incomplete trace.

Subcommands (run from the repository root)::

    python tools/parity/p20_trace_tool.py validate --trace FILE [--json]
    python tools/parity/p20_trace_tool.py determinism --trace A --trace B
    python tools/parity/p20_trace_tool.py golden --trace FILE --out GOLDEN.json
    python tools/parity/p20_trace_tool.py check-golden --trace FILE --golden GOLDEN.json
    python tools/parity/p20_trace_tool.py record --output TRACE.jsonl \\
        --golden GOLDEN.json [--runs 2] -- <emitter argv with {out}/{repo}>

Exit codes: 0 = pass, 1 = validation/check failure, 2 = usage/IO error.
Reports are deterministic: no timestamps, host names or absolute paths are
embedded in golden files or ``--json`` reports.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.parity import schema as parity_schema  # noqa: E402

TOOL_VERSION = "p20-trace-tool-v1"
CHECK_SCHEMA = "dg-p20-trace-check-v1"
GOLDEN_SCHEMA = "dg-p20-trace-golden-v1"
GOLDEN_CHECK_SCHEMA = "dg-p20-trace-golden-check-v1"
DETERMINISM_SCHEMA = "dg-p20-trace-determinism-v1"
RECORD_SCHEMA = "dg-p20-trace-record-v1"

#: Canonical screens the p20 host full playthrough must traverse (split 1/4).
P20_REQUIRED_SCREENS: Tuple[str, ...] = (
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

#: Record types that must be present at least once (p20 cue coverage).
P20_REQUIRED_CUE_TYPES: Tuple[str, ...] = (
    "input",
    "event",
    "audio",
    "video",
    "ui",
    "save",
)

EXIT_OK = 0
EXIT_FAIL = 1
EXIT_USAGE = 2


class ToolError(Exception):
    """Usage / IO error (exit code 2)."""


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _dumps_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=True, indent=2, sort_keys=True, allow_nan=False) + "\n"


def default_label(path: Path) -> str:
    """Stable, host-independent label for a trace path."""
    try:
        resolved = Path(path).resolve()
        return resolved.relative_to(_REPO_ROOT).as_posix()
    except (OSError, ValueError):
        return Path(path).name


def _check(checks: List[Dict[str, Any]], check_id: str, ok: bool, detail: str = "") -> None:
    entry: Dict[str, Any] = {"id": check_id, "ok": bool(ok)}
    if detail:
        entry["detail"] = detail
    checks.append(entry)


def _ordered_unique(values: Sequence[str]) -> List[str]:
    seen = set()
    out: List[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            out.append(value)
    return out


def _ordered_schema_screens(values: Sequence[str]) -> List[str]:
    """Order screens by the canonical schema order when known."""
    order = {name: i for i, name in enumerate(parity_schema.SCREENS)}
    return sorted(_ordered_unique(values), key=lambda s: (order.get(s, len(order)), s))


def _empty_report(label: str, data: bytes, errors: Sequence[str]) -> Dict[str, Any]:
    return {
        "schema": CHECK_SCHEMA,
        "tool_version": TOOL_VERSION,
        "pass": False,
        "trace": label,
        "sha256": _sha256_bytes(data),
        "bytes": len(data),
        "records": 0,
        "source": "",
        "scenario": "",
        "tick_rate": 0,
        "header_screens": [],
        "state_screens": [],
        "required_screens": list(P20_REQUIRED_SCREENS),
        "required_cue_types": list(P20_REQUIRED_CUE_TYPES),
        "covered_screens": [],
        "missing_header_screens": list(P20_REQUIRED_SCREENS),
        "missing_state_screens": list(P20_REQUIRED_SCREENS),
        "first_state_screen": "",
        "record_counts": {},
        "cues": {name: 0 for name in P20_REQUIRED_CUE_TYPES},
        "save_load": {"saves": [], "loads": [], "matches": []},
        "canonical": False,
        "checks": [{"id": "schema", "ok": False, "detail": errors[0] if errors else "invalid"}],
        "errors": list(errors),
    }


def check_trace_bytes(
    data: bytes,
    *,
    label: str = "<bytes>",
    require_cues: bool = True,
    expect_sha256: Optional[str] = None,
    expect_bytes: Optional[int] = None,
) -> Dict[str, Any]:
    """Validate one trace byte buffer against the p20 acceptance profile."""
    sha256 = _sha256_bytes(data)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        return _empty_report(label, data, [f"{label}: trace is not valid UTF-8: {exc}"])
    try:
        records = parity_schema.parse_trace_text(text, origin=label)
    except parity_schema.TraceError as exc:
        return _empty_report(label, data, [str(exc)])

    header = records[0]
    summary = records[-1]
    body = records[1:-1]

    canonical_bytes = parity_schema.canonical_trace_text(records).encode("utf-8")
    canonical = data == canonical_bytes

    record_counts: Dict[str, int] = {}
    for record in records:
        rtype = record["type"]
        record_counts[rtype] = record_counts.get(rtype, 0) + 1

    state_records = [r for r in body if r["type"] == "state"]
    state_screen_list = [r["screen"] for r in state_records]
    state_screens = _ordered_schema_screens(state_screen_list)
    save_records = [r for r in body if r["type"] == "save"]
    ok_saves = [
        r for r in save_records if r["action"] == "save" and r["result"] == "ok"
    ]
    ok_loads = [
        r for r in save_records if r["action"] == "load" and r["result"] == "ok"
    ]

    covered: List[str] = []
    missing_state: List[str] = []
    for screen in P20_REQUIRED_SCREENS:
        if screen in state_screens:
            covered.append(screen)
        else:
            missing_state.append(screen)

    header_screens = list(header.get("screens", []))
    missing_header = [s for s in P20_REQUIRED_SCREENS if s not in header_screens]

    checks: List[Dict[str, Any]] = []
    errors: List[str] = []

    _check(checks, "schema", True, f"{len(records)} records validated against {parity_schema.TRACE_SCHEMA}")
    _check(
        checks,
        "canonical",
        canonical,
        "" if canonical else "trace bytes are not canonical compact sorted-key LF JSONL",
    )
    source = header.get("source", "")
    source_ok = source == "port"
    _check(checks, "source_port", source_ok, "" if source_ok else f"source is {source!r}, expected 'port'")
    result = summary.get("result", "")
    summary_ok = result == "ok"
    _check(checks, "summary_ok", summary_ok, "" if summary_ok else f"summary.result is {result!r}, expected 'ok'")

    header_ok = not missing_header
    _check(
        checks,
        "header_screens_coverage",
        header_ok,
        "" if header_ok else "missing header.screens: " + ",".join(missing_header),
    )
    state_ok = not missing_state
    _check(
        checks,
        "state_screen_coverage",
        state_ok,
        "" if state_ok else "missing visited screens: " + ",".join(missing_state),
    )
    first_state_screen = state_records[0]["screen"] if state_records else ""
    first_ok = first_state_screen == "boot"
    _check(
        checks,
        "boot_entry",
        first_ok,
        "" if first_ok else f"first state record screen is {first_state_screen!r}, expected 'boot'",
    )

    # Save/load roundtrip evidence.
    valid_saves = [
        r
        for r in ok_saves
        if isinstance(r.get("sha256"), str)
        and parity_schema.SHA256_RE.match(r["sha256"])
        and isinstance(r.get("size"), int)
        and r["size"] > 0
    ]
    valid_loads = [
        r
        for r in ok_loads
        if isinstance(r.get("sha256"), str)
        and parity_schema.SHA256_RE.match(r["sha256"])
        and isinstance(r.get("size"), int)
        and r["size"] > 0
    ]
    saves_summary = [
        {"slot": r["slot"], "sha256": r["sha256"], "size": r["size"]} for r in valid_saves
    ]
    loads_summary = [
        {"slot": r["slot"], "sha256": r["sha256"], "size": r["size"]} for r in valid_loads
    ]
    matches: List[Dict[str, Any]] = []
    unmatched_loads: List[Dict[str, Any]] = []
    for load in valid_loads:
        match = next(
            (
                save
                for save in valid_saves
                if save["slot"] == load["slot"]
                and save["sha256"] == load["sha256"]
                and save["size"] == load["size"]
            ),
            None,
        )
        entry = {"slot": load["slot"], "sha256": load["sha256"], "size": load["size"]}
        if match is not None:
            if entry not in matches:
                matches.append(entry)
        else:
            if entry not in unmatched_loads:
                unmatched_loads.append(entry)
    roundtrip_ok = bool(valid_saves) and bool(valid_loads) and not unmatched_loads
    if not roundtrip_ok:
        if not valid_saves:
            detail = "no ok save action with sha256+size"
        elif not valid_loads:
            detail = "no ok load action with sha256+size"
        else:
            detail = (
                "load record(s) do not match any saved slot/sha256/size: "
                + ",".join(f"{u['slot']}:{u['sha256'][:12]}" for u in unmatched_loads)
            )
    else:
        detail = ""
    _check(checks, "save_load_roundtrip", roundtrip_ok, detail)

    cues = {name: record_counts.get(name, 0) for name in P20_REQUIRED_CUE_TYPES}
    if require_cues:
        missing_cues = [name for name in P20_REQUIRED_CUE_TYPES if cues[name] < 1]
        cues_ok = not missing_cues
        _check(
            checks,
            "cue_coverage",
            cues_ok,
            "" if cues_ok else "missing record types: " + ",".join(missing_cues),
        )

    if expect_sha256 is not None:
        digest_ok = sha256 == expect_sha256.lower()
        _check(
            checks,
            "expect_sha256",
            digest_ok,
            "" if digest_ok else f"sha256 {sha256} != expected {expect_sha256.lower()}",
        )
    if expect_bytes is not None:
        size_ok = len(data) == expect_bytes
        _check(
            checks,
            "expect_bytes",
            size_ok,
            "" if size_ok else f"bytes {len(data)} != expected {expect_bytes}",
        )

    for item in checks:
        if not item["ok"] and item.get("detail"):
            errors.append(f"{item['id']}: {item['detail']}")

    return {
        "schema": CHECK_SCHEMA,
        "tool_version": TOOL_VERSION,
        "pass": all(item["ok"] for item in checks) and not errors,
        "trace": label,
        "sha256": sha256,
        "bytes": len(data),
        "records": len(records),
        "source": source,
        "scenario": header.get("scenario", ""),
        "tick_rate": header.get("tick_rate", 0),
        "header_screens": header_screens,
        "state_screens": state_screens,
        "required_screens": list(P20_REQUIRED_SCREENS),
        "required_cue_types": list(P20_REQUIRED_CUE_TYPES),
        "covered_screens": covered,
        "missing_header_screens": missing_header,
        "missing_state_screens": missing_state,
        "first_state_screen": first_state_screen,
        "record_counts": {k: record_counts[k] for k in sorted(record_counts)},
        "cues": cues,
        "save_load": {
            "saves": saves_summary,
            "loads": loads_summary,
            "matches": matches,
            "unmatched_loads": unmatched_loads,
        },
        "canonical": canonical,
        "checks": checks,
        "errors": errors,
    }


def _read_trace_file(path: Path) -> bytes:
    try:
        return Path(path).read_bytes()
    except OSError as exc:
        raise ToolError(f"cannot read trace {path}: {exc}") from exc


def validate_trace_file(
    path: Path,
    *,
    label: Optional[str] = None,
    require_cues: bool = True,
    expect_sha256: Optional[str] = None,
    expect_bytes: Optional[int] = None,
) -> Dict[str, Any]:
    data = _read_trace_file(path)
    return check_trace_bytes(
        data,
        label=label if label is not None else default_label(path),
        require_cues=require_cues,
        expect_sha256=expect_sha256,
        expect_bytes=expect_bytes,
    )


def _golden_from_report(report: Dict[str, Any], label: str) -> Dict[str, Any]:
    return {
        "schema": GOLDEN_SCHEMA,
        "tool_version": TOOL_VERSION,
        "label": label,
        "trace_sha256": report["sha256"],
        "trace_bytes": report["bytes"],
        "records": report["records"],
        "source": report["source"],
        "scenario": report["scenario"],
        "tick_rate": report["tick_rate"],
        "required_screens": report["required_screens"],
        "header_screens": report["header_screens"],
        "covered_screens": report["covered_screens"],
        "record_counts": report["record_counts"],
        "cues": report["cues"],
        "save_load": {
            "saves": report["save_load"]["saves"],
            "loads": report["save_load"]["loads"],
            "matches": report["save_load"]["matches"],
        },
    }


def check_golden_file(trace_path: Path, golden_path: Path) -> Dict[str, Any]:
    try:
        golden = json.loads(Path(golden_path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ToolError(f"cannot read golden {golden_path}: {exc}") from exc
    if not isinstance(golden, dict) or golden.get("schema") != GOLDEN_SCHEMA:
        raise ToolError(f"{golden_path}: not a {GOLDEN_SCHEMA} golden")
    report = validate_trace_file(trace_path)
    golden_label = golden.get("label", "")
    mismatches: List[str] = []
    fields = (
        ("trace_sha256", report["sha256"]),
        ("trace_bytes", report["bytes"]),
        ("records", report["records"]),
        ("source", report["source"]),
        ("scenario", report["scenario"]),
        ("tick_rate", report["tick_rate"]),
        ("header_screens", report["header_screens"]),
        ("covered_screens", report["covered_screens"]),
        ("record_counts", report["record_counts"]),
        ("cues", report["cues"]),
    )
    for key, actual in fields:
        expected = golden.get(key)
        if expected != actual:
            mismatches.append(f"{key}: golden={expected!r} actual={actual!r}")
    golden_save_load = golden.get("save_load", {})
    actual_save_load = {
        "saves": report["save_load"]["saves"],
        "loads": report["save_load"]["loads"],
        "matches": report["save_load"]["matches"],
    }
    if golden_save_load != actual_save_load:
        mismatches.append("save_load: digest/matches differ from golden")
    return {
        "schema": GOLDEN_CHECK_SCHEMA,
        "tool_version": TOOL_VERSION,
        "pass": report["pass"] and not mismatches,
        "golden": golden_label,
        "trace": report["trace"],
        "trace_sha256": report["sha256"],
        "trace_bytes": report["bytes"],
        "records": report["records"],
        "validation_pass": report["pass"],
        "golden_sha256": golden.get("trace_sha256", ""),
        "golden_bytes": golden.get("trace_bytes", 0),
        "identical_sha256": golden.get("trace_sha256") == report["sha256"],
        "identical_bytes": golden.get("trace_bytes") == report["bytes"],
        "mismatches": mismatches,
        "errors": list(report["errors"]) + mismatches,
    }


def check_determinism(trace_paths: Sequence[Path], *, require_cues: bool = True) -> Dict[str, Any]:
    if len(trace_paths) < 2:
        raise ToolError("determinism requires at least two --trace arguments")
    runs: List[Dict[str, Any]] = []
    raw_by_index: List[bytes] = []
    for path in trace_paths:
        data = _read_trace_file(path)
        raw_by_index.append(data)
        report = check_trace_bytes(
            data,
            label=default_label(path),
            require_cues=require_cues,
        )
        runs.append(
            {
                "trace": report["trace"],
                "sha256": report["sha256"],
                "bytes": report["bytes"],
                "records": report["records"],
                "pass": report["pass"],
                "errors": report["errors"],
            }
        )
    all_valid = all(run["pass"] for run in runs)
    identical = all(data == raw_by_index[0] for data in raw_by_index[1:])
    first = runs[0]
    return {
        "schema": DETERMINISM_SCHEMA,
        "tool_version": TOOL_VERSION,
        "pass": all_valid and identical,
        "identical": identical,
        "all_valid": all_valid,
        "runs": runs,
        "sha256": first["sha256"],
        "bytes": first["bytes"],
        "records": first["records"],
        "errors": [f"{run['trace']}: {err}" for run in runs for err in run["errors"]]
        + ([] if identical else ["traces differ byte-for-byte across runs"]),
    }


def record_runs(
    argv: Sequence[str],
    output_path: Path,
    golden_path: Path,
    *,
    runs: int = 2,
    timeout_s: float = 300.0,
    require_cues: bool = True,
    label: Optional[str] = None,
) -> Dict[str, Any]:
    if runs < 2:
        raise ToolError("record requires --runs >= 2 for determinism")
    if not argv:
        raise ToolError("record requires a command after --")
    uses_out = any("{out}" in arg for arg in argv)
    run_reports: List[Dict[str, Any]] = []
    raw_runs: List[bytes] = []
    sanitized_argv = [
        arg.replace("{repo}", "{repo}").replace("{out}", "{out}") for arg in argv
    ]
    env = os.environ.copy()
    env["DG_PARITY"] = "1"
    with tempfile.TemporaryDirectory(prefix="dg_p20_record_") as tmp_name:
        tmp_dir = Path(tmp_name)
        for index in range(runs):
            out_file = tmp_dir / f"run_{index}.jsonl"
            cmd = [
                arg.replace("{repo}", str(_REPO_ROOT)).replace("{out}", str(out_file))
                for arg in argv
            ]
            try:
                proc = subprocess.run(
                    cmd,
                    cwd=str(_REPO_ROOT),
                    env=env,
                    capture_output=True,
                    timeout=timeout_s,
                )
            except FileNotFoundError as exc:
                raise ToolError(f"record command not found: {cmd[0]}") from exc
            except subprocess.TimeoutExpired:
                run_reports.append(
                    {
                        "run": index,
                        "pass": False,
                        "exit_code": None,
                        "sha256": "",
                        "bytes": 0,
                        "records": 0,
                        "errors": [f"run {index}: timeout after {timeout_s}s"],
                    }
                )
                continue
            stderr_text = proc.stderr.decode("utf-8", errors="replace").replace(
                str(tmp_dir), "<tmp>"
            )
            if proc.returncode != 0:
                run_reports.append(
                    {
                        "run": index,
                        "pass": False,
                        "exit_code": proc.returncode,
                        "sha256": "",
                        "bytes": 0,
                        "records": 0,
                        "errors": [
                            f"run {index}: exit code {proc.returncode}"
                            + (f" ({stderr_text.strip()[:300]})" if stderr_text.strip() else "")
                        ],
                    }
                )
                continue
            try:
                data = out_file.read_bytes() if uses_out else proc.stdout
            except OSError as exc:
                run_reports.append(
                    {
                        "run": index,
                        "pass": False,
                        "exit_code": proc.returncode,
                        "sha256": "",
                        "bytes": 0,
                        "records": 0,
                        "errors": [f"run {index}: no trace output at {{out}}: {exc}"],
                    }
                )
                continue
            raw_runs.append(data)
            report = check_trace_bytes(
                data,
                label=f"run_{index}",
                require_cues=require_cues,
            )
            run_reports.append(
                {
                    "run": index,
                    "pass": report["pass"],
                    "exit_code": proc.returncode,
                    "sha256": report["sha256"],
                    "bytes": report["bytes"],
                    "records": report["records"],
                    "errors": report["errors"],
                }
            )
    ok_runs = len(raw_runs) == runs
    all_valid = ok_runs and all(run["pass"] for run in run_reports)
    identical = ok_runs and all(data == raw_runs[0] for data in raw_runs[1:])
    output_label = label if label is not None else default_label(output_path)
    golden_label = default_label(golden_path)
    result: Dict[str, Any] = {
        "schema": RECORD_SCHEMA,
        "tool_version": TOOL_VERSION,
        "pass": all_valid and identical,
        "runs_requested": runs,
        "runs_completed": len(raw_runs),
        "all_valid": all_valid,
        "identical": identical,
        "run_reports": run_reports,
        "output": output_label,
        "golden": golden_label,
        "sha256": run_reports[0]["sha256"] if run_reports else "",
        "bytes": run_reports[0]["bytes"] if run_reports else 0,
        "records": run_reports[0]["records"] if run_reports else 0,
        "command_sha256": _sha256_bytes(json.dumps(sanitized_argv).encode("utf-8")),
        "errors": [e for run in run_reports for e in run["errors"]]
        + ([] if identical or not all_valid else ["trace output differs between runs"]),
    }
    if result["pass"] and raw_runs:
        first_report = check_trace_bytes(
            raw_runs[0],
            label=output_label,
            require_cues=require_cues,
        )
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(raw_runs[0])
        golden = _golden_from_report(first_report, output_label)
        Path(golden_path).parent.mkdir(parents=True, exist_ok=True)
        Path(golden_path).write_bytes(_dumps_json(golden).encode("utf-8"))
        result["golden_written"] = True
    else:
        result["golden_written"] = False
    return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _emit(obj: Dict[str, Any], as_json: bool, out_path: Optional[str], human: str) -> None:
    if as_json:
        text = _dumps_json(obj)
        if out_path:
            Path(out_path).parent.mkdir(parents=True, exist_ok=True)
            Path(out_path).write_bytes(text.encode("utf-8"))
        else:
            sys.stdout.write(text)
    else:
        sys.stdout.write(human)
        if out_path:
            Path(out_path).parent.mkdir(parents=True, exist_ok=True)
            Path(out_path).write_bytes(_dumps_json(obj).encode("utf-8"))


def _human_validate(report: Dict[str, Any]) -> str:
    status = "PASS" if report["pass"] else "FAIL"
    lines = [
        f"{status} trace={report['trace']} sha256={report['sha256']} "
        f"bytes={report['bytes']} records={report['records']} "
        f"source={report['source']} scenario={report['scenario']} "
        f"covered={','.join(report['covered_screens']) or '-'}"
    ]
    if not report["pass"]:
        for error in report["errors"]:
            lines.append(f"  ERROR {error}")
    return "\n".join(lines) + "\n"


def cmd_validate(args: argparse.Namespace) -> int:
    report = validate_trace_file(
        Path(args.trace),
        label=args.label,
        require_cues=not args.no_require_cues,
        expect_sha256=args.expect_sha256,
        expect_bytes=args.expect_bytes,
    )
    _emit(report, args.json, args.out, _human_validate(report))
    return EXIT_OK if report["pass"] else EXIT_FAIL


def cmd_determinism(args: argparse.Namespace) -> int:
    report = check_determinism(
        [Path(p) for p in args.trace],
        require_cues=not args.no_require_cues,
    )
    human = (
        f"{'PASS' if report['pass'] else 'FAIL'} determinism runs={len(report['runs'])} "
        f"identical={str(report['identical']).lower()} sha256={report['sha256']} "
        f"bytes={report['bytes']} records={report['records']}\n"
    )
    if not report["pass"]:
        for error in report["errors"]:
            human += f"  ERROR {error}\n"
    _emit(report, args.json, args.out, human)
    return EXIT_OK if report["pass"] else EXIT_FAIL


def cmd_golden(args: argparse.Namespace) -> int:
    report = validate_trace_file(
        Path(args.trace),
        label=args.label,
        require_cues=not args.no_require_cues,
    )
    if not report["pass"]:
        _emit(report, args.json, args.out, _human_validate(report))
        return EXIT_FAIL
    label = args.label if args.label is not None else default_label(Path(args.trace))
    golden = _golden_from_report(report, label)
    Path(args.out_golden).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_golden).write_bytes(_dumps_json(golden).encode("utf-8"))
    summary = {
        "schema": GOLDEN_SCHEMA,
        "tool_version": TOOL_VERSION,
        "pass": True,
        "label": label,
        "golden": default_label(Path(args.out_golden)),
        "trace_sha256": report["sha256"],
        "trace_bytes": report["bytes"],
        "records": report["records"],
    }
    if args.json:
        text = _dumps_json(summary)
        if args.out:
            Path(args.out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.out).write_bytes(text.encode("utf-8"))
        else:
            sys.stdout.write(text)
    else:
        sys.stdout.write(
            f"GOLDEN label={label} sha256={report['sha256']} bytes={report['bytes']} "
            f"records={report['records']} path={default_label(Path(args.out_golden))}\n"
        )
        if args.out:
            Path(args.out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.out).write_bytes(_dumps_json(summary).encode("utf-8"))
    return EXIT_OK


def cmd_check_golden(args: argparse.Namespace) -> int:
    result = check_golden_file(Path(args.trace), Path(args.golden))
    human = (
        f"{'PASS' if result['pass'] else 'FAIL'} golden={result['golden']} "
        f"trace_sha256={result['trace_sha256']} bytes={result['trace_bytes']} records={result['records']}\n"
    )
    if not result["pass"]:
        for error in result["errors"]:
            human += f"  ERROR {error}\n"
    _emit(result, args.json, args.out, human)
    return EXIT_OK if result["pass"] else EXIT_FAIL


def cmd_record(args: argparse.Namespace) -> int:
    argv = list(args.command)
    if argv and argv[0] == "--":
        argv = argv[1:]
    result = record_runs(
        argv,
        Path(args.output),
        Path(args.golden),
        runs=args.runs,
        timeout_s=args.timeout,
        require_cues=not args.no_require_cues,
        label=args.label,
    )
    human = (
        f"{'PASS' if result['pass'] else 'FAIL'} record runs={result['runs_requested']} "
        f"completed={result['runs_completed']} identical={str(result['identical']).lower()} "
        f"sha256={result['sha256']} bytes={result['bytes']} records={result['records']} "
        f"golden_written={str(result['golden_written']).lower()}\n"
    )
    if not result["pass"]:
        for error in result["errors"]:
            human += f"  ERROR {error}\n"
    _emit(result, args.json, args.out, human)
    return EXIT_OK if result["pass"] else EXIT_FAIL


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="p20 host full-playthrough trace tool (dg-parity-trace-v1 profile)"
    )
    sub = parser.add_subparsers(dest="command_name", required=True)

    p_val = sub.add_parser("validate", help="validate a p20 host playthrough trace")
    p_val.add_argument("--trace", required=True)
    p_val.add_argument("--label", default=None)
    p_val.add_argument("--json", action="store_true")
    p_val.add_argument("--out", default=None)
    p_val.add_argument("--expect-sha256", default=None)
    p_val.add_argument("--expect-bytes", type=int, default=None)
    p_val.add_argument("--no-require-cues", action="store_true")
    p_val.set_defaults(fn=cmd_validate)

    p_det = sub.add_parser("determinism", help="compare >=2 traces byte-for-byte")
    p_det.add_argument("--trace", action="append", required=True)
    p_det.add_argument("--json", action="store_true")
    p_det.add_argument("--out", default=None)
    p_det.add_argument("--no-require-cues", action="store_true")
    p_det.set_defaults(fn=cmd_determinism)

    p_gold = sub.add_parser("golden", help="write a p20 golden summary for a passing trace")
    p_gold.add_argument("--trace", required=True)
    p_gold.add_argument("--out-golden", required=True)
    p_gold.add_argument("--label", default=None)
    p_gold.add_argument("--json", action="store_true")
    p_gold.add_argument("--out", default=None)
    p_gold.add_argument("--no-require-cues", action="store_true")
    p_gold.set_defaults(fn=cmd_golden)

    p_chk = sub.add_parser("check-golden", help="verify a trace against a p20 golden summary")
    p_chk.add_argument("--trace", required=True)
    p_chk.add_argument("--golden", required=True)
    p_chk.add_argument("--json", action="store_true")
    p_chk.add_argument("--out", default=None)
    p_chk.set_defaults(fn=cmd_check_golden)

    p_rec = sub.add_parser("record", help="run an emitter multiple times; require identical valid traces")
    p_rec.add_argument("--output", required=True)
    p_rec.add_argument("--golden", required=True)
    p_rec.add_argument("--runs", type=int, default=2)
    p_rec.add_argument("--timeout", type=float, default=300.0)
    p_rec.add_argument("--label", default=None)
    p_rec.add_argument("--json", action="store_true")
    p_rec.add_argument("--out", default=None)
    p_rec.add_argument("--no-require-cues", action="store_true")
    p_rec.add_argument("command", nargs=argparse.REMAINDER)
    p_rec.set_defaults(fn=cmd_record)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.fn(args))
    except ToolError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
