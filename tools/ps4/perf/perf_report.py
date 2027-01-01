#!/usr/bin/env python3
"""Analyze and validate dg_perf PERF_* telemetry records (task p81).

Consumes telemetry logs produced by:
  * dg_perf_harness (host workload driver: render-2d-batch / audio-mix /
    asset-load / all), and
  * dg_runtime --perf (runtime session emitting PERF_* alongside normal
    telemetry records).

Grammar (category `perf`, one record per line, space-separated key=value):
  PERF_SESSION, PERF_FRAME, PERF_FRAME_SUMMARY, PERF_STAGE,
  PERF_DRAW_SUMMARY, PERF_MEMORY, PERF_MEMORY_TOTAL, PERF_RESOURCE,
  PERF_LOAD, PERF_LOAD_SUMMARY, PERF_BUDGET.
See src/perf/include/dg/perf/perf_harness.hpp for the authoritative record
field list and docs/ps4/performance_baselines.md for the workflow.

Usage:
  perf_report.py LOG [LOG ...] [--json-out PATH] [--md-out PATH]
                  [--title TITLE] [--strict-warnings]

Exit codes:
  0  all sessions structurally valid and within budget (warnings allowed
     unless --strict-warnings / value is non-zero? see below)
  1  structural/budget failure in at least one session
  2  usage error, unreadable file, or no PERF_* records found
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA = "dg.perf.report/1"

EXPECTED_STAGES = (
    "input",
    "update",
    "ui",
    "render_record",
    "present",
    "audio",
    "streaming",
)

EXPECTED_MEMORY_CATEGORIES = (
    "executable",
    "runtime",
    "gpu_driver",
    "render_targets",
    "textures",
    "geometry",
    "audio",
    "video",
    "gameplay",
    "streaming",
    "file_cache",
)

KNOWN_RECORDS = {
    "SESSION",
    "FRAME",
    "FRAME_SUMMARY",
    "STAGE",
    "DRAW_SUMMARY",
    "MEMORY",
    "MEMORY_TOTAL",
    "RESOURCE",
    "LOAD",
    "LOAD_SUMMARY",
    "BUDGET",
}

REQUIRED_RECORDS = ("SESSION", "FRAME_SUMMARY", "DRAW_SUMMARY", "MEMORY_TOTAL", "BUDGET")

LINE_RE = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)\s+"
    r"\[(?P<level>[A-Z ]+)\]\s+(?P<category>[A-Za-z0-9_]+):\s+(?P<message>.*)$"
)
RECORD_RE = re.compile(r"\bPERF_([A-Z_]+)\b(?P<rest>.*)$")
FIELD_RE = re.compile(r"([A-Za-z0-9_]+)=([^\s]+)")
INT_RE = re.compile(r"^-?\d+$")
FLOAT_RE = re.compile(r"^-?\d+\.\d+$")


def _convert_value(raw: str) -> Any:
    if INT_RE.match(raw):
        return int(raw)
    if FLOAT_RE.match(raw):
        return float(raw)
    return raw


def parse_fields(rest: str) -> dict[str, Any]:
    """Parse `key=value` pairs from the remainder of a PERF_* record."""
    fields: dict[str, Any] = {}
    for match in FIELD_RE.finditer(rest):
        fields[match.group(1)] = _convert_value(match.group(2))
    return fields


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _new_session(record_fields: dict[str, Any], line_number: int) -> dict[str, Any]:
    return {
        "line": line_number,
        "session": record_fields,
        "frames": [],
        "frame_summary": None,
        "stages": {},
        "stage_duplicates": [],
        "draw_summary": None,
        "memory": [],
        "memory_total": None,
        "resources": [],
        "loads": [],
        "load_summary": [],
        "budget": None,
        "duplicates": [],
        "unknown_records": [],
        "errors": [],
        "warnings": [],
    }


def _parse_session_records(
    records: list[tuple[int, str, dict[str, Any]]],
) -> dict[str, Any]:
    session: dict[str, Any] | None = None
    orphan_records: list[dict[str, Any]] = []
    sessions: list[dict[str, Any]] = []

    for line_number, kind, fields in records:
        if kind not in KNOWN_RECORDS:
            if session is None:
                orphan_records.append({"line": line_number, "record": kind, "fields": fields})
            else:
                session["unknown_records"].append(kind)
            continue
        if kind == "SESSION":
            session = _new_session(fields, line_number)
            sessions.append(session)
            continue
        if session is None:
            orphan_records.append({"line": line_number, "record": kind, "fields": fields})
            continue

        if kind == "FRAME":
            session["frames"].append(fields)
        elif kind == "FRAME_SUMMARY":
            if session["frame_summary"] is not None:
                session["duplicates"].append("FRAME_SUMMARY")
            session["frame_summary"] = fields
        elif kind == "STAGE":
            stage_name = str(fields.get("stage", ""))
            if stage_name in session["stages"]:
                session["stage_duplicates"].append(stage_name)
            session["stages"][stage_name] = fields
        elif kind == "DRAW_SUMMARY":
            if session["draw_summary"] is not None:
                session["duplicates"].append("DRAW_SUMMARY")
            session["draw_summary"] = fields
        elif kind == "MEMORY":
            session["memory"].append(fields)
        elif kind == "MEMORY_TOTAL":
            if session["memory_total"] is not None:
                session["duplicates"].append("MEMORY_TOTAL")
            session["memory_total"] = fields
        elif kind == "RESOURCE":
            session["resources"].append(fields)
        elif kind == "LOAD":
            session["loads"].append(fields)
        elif kind == "LOAD_SUMMARY":
            session["load_summary"].append(fields)
        elif kind == "BUDGET":
            if session["budget"] is not None:
                session["duplicates"].append("BUDGET")
            session["budget"] = fields

    for item in sessions:
        _validate_session(item)
    return {"sessions": sessions, "orphans": orphan_records}


def _validate_session(session: dict[str, Any]) -> None:
    errors: list[str] = session["errors"]
    warnings: list[str] = session["warnings"]

    for required in REQUIRED_RECORDS:
        key = required.lower()
        if key == "session":
            continue  # SESSION is present by construction
        if session[key] is None:
            errors.append(f"missing PERF_{required} record")
    if session["duplicates"]:
        errors.append("duplicate records: " + ",".join(sorted(session["duplicates"])))
    if session["stage_duplicates"]:
        errors.append("duplicate PERF_STAGE: " + ",".join(sorted(session["stage_duplicates"])))
    if session["unknown_records"]:
        warnings.append("unknown PERF_* record types: " + ",".join(sorted(set(session["unknown_records"]))))

    schema = session["session"].get("schema")
    if schema != "dg.perf.session/1":
        errors.append(f"unexpected session schema: {schema!r}")

    summary = session["frame_summary"]
    if summary is not None:
        declared_frames = summary.get("frames")
        if not isinstance(declared_frames, int) or declared_frames < 0:
            errors.append("PERF_FRAME_SUMMARY frames missing or negative")
        else:
            if declared_frames > 0 and len(session["frames"]) == 0:
                # Allowed: --no-frame-lines / emit_frames=false.
                pass
            if session["frames"]:
                if len(session["frames"]) != declared_frames:
                    errors.append(
                        f"frame record count {len(session['frames'])} != summary frames {declared_frames}"
                    )
                indices = [f.get("frame") for f in session["frames"]]
                expected_indices = list(range(1, declared_frames + 1))
                if indices != expected_indices:
                    errors.append("PERF_FRAME indices are not sequential 1..frames")

    stages = session["stages"]
    if stages:
        missing = [s for s in EXPECTED_STAGES if s not in stages]
        extra = [s for s in stages if s not in EXPECTED_STAGES]
        if missing:
            errors.append("missing PERF_STAGE records: " + ",".join(missing))
        if extra:
            errors.append("unexpected PERF_STAGE names: " + ",".join(sorted(extra)))
        declared_frames = summary.get("frames") if summary else None
        for name, stage in stages.items():
            samples = stage.get("samples")
            if not isinstance(samples, int):
                errors.append(f"stage {name}: samples missing")
            elif isinstance(declared_frames, int) and samples > declared_frames:
                errors.append(f"stage {name}: samples {samples} > frames {declared_frames}")
    else:
        errors.append("no PERF_STAGE records found")

    memory = session["memory"]
    if memory:
        categories = [str(m.get("category", "")) for m in memory]
        missing_mem = [c for c in EXPECTED_MEMORY_CATEGORIES if c not in categories]
        extra_mem = [c for c in categories if c not in EXPECTED_MEMORY_CATEGORIES]
        if missing_mem:
            errors.append("missing PERF_MEMORY categories: " + ",".join(missing_mem))
        if extra_mem:
            errors.append("unexpected PERF_MEMORY categories: " + ",".join(sorted(set(extra_mem))))
        if len(categories) != len(set(categories)):
            errors.append("duplicate PERF_MEMORY category records")

    memory_total = session["memory_total"]
    if memory_total is not None:
        if memory_total.get("video_active") not in (0, 1):
            errors.append("PERF_MEMORY_TOTAL video_active missing or not 0/1")
        for key in ("over_target", "over_cap"):
            if memory_total.get(key) not in (0, 1):
                errors.append(f"PERF_MEMORY_TOTAL {key} missing or not 0/1")
        if "profile" not in memory_total:
            errors.append("PERF_MEMORY_TOTAL profile missing")

    draw = session["draw_summary"]
    if draw is not None:
        for key in ("frames", "draw_calls_total", "draw_calls_max", "draw_cap", "draw_target"):
            if not isinstance(draw.get(key), int):
                errors.append(f"PERF_DRAW_SUMMARY {key} missing or not integer")

    budget = session["budget"]
    if budget is not None:
        if budget.get("ok") not in (0, 1):
            errors.append("PERF_BUDGET ok missing or not 0/1")
        failures = budget.get("failures")
        warnings_count = budget.get("warnings")
        if not isinstance(failures, int) or not isinstance(warnings_count, int):
            errors.append("PERF_BUDGET warnings/failures missing or not integer")
        elif budget.get("ok") == 1 and failures > 0:
            errors.append("PERF_BUDGET ok=1 with failures>0 (inconsistent)")
        elif budget.get("ok") == 0 and failures == 0:
            warnings.append("PERF_BUDGET ok=0 without failure counters")
        if failures:
            errors.append(f"budget failures: {failures}")
        # Enumerate which budget gates failed for fast triage.
        gate_fields = [
            "frame_over_budget",
            "frame_over_hard_cap",
            "stage_over_target",
            "stage_over_cap",
            "draw_over_target",
            "draw_over_cap",
            "tex_switch_over_target",
            "tex_switch_over_cap",
            "mem_over_target",
            "mem_over_cap",
            "load_over_target",
            "load_over_cap",
        ]
        exceeded = [k for k in gate_fields if isinstance(budget.get(k), int) and budget[k] > 0]
        if exceeded:
            warnings.append("budget counters exceeded: " + ",".join(exceeded))

    if session["frames"]:
        for frame in session["frames"]:
            declared = frame.get("frame")
            total = frame.get("total_ms")
            if not isinstance(declared, int) or not isinstance(total, (int, float)):
                errors.append("PERF_FRAME missing frame/total_ms")
                break
            if total < 0 or not math.isfinite(float(total)):
                errors.append("PERF_FRAME total_ms negative or non-finite")
                break

    # Separate structural validity from budget verdicts: a budget failure is a
    # measurement result (host software rasterizer over a PS4 CPU stage cap),
    # while structural_errors mean the record stream itself is malformed.
    session["structural_errors"] = [
        e for e in errors if not e.startswith("budget failures")
    ]
    session["budget_failed"] = bool(budget and budget.get("ok") == 0)

    if any(e.startswith("budget failures") for e in errors) or any(
        e.startswith("missing ") for e in errors
    ):
        session["status"] = "fail"
    elif errors:
        session["status"] = "fail"
    elif warnings:
        session["status"] = "warn"
    else:
        session["status"] = "ok"


def _session_to_json(session: dict[str, Any]) -> dict[str, Any]:
    summary = session["frame_summary"] or {}
    budget = session["budget"] or {}
    memory_total = session["memory_total"] or {}
    return {
        "status": session["status"],
        "line": session["line"],
        "session": session["session"],
        "frame_summary": summary,
        "frames_recorded": len(session["frames"]),
        "frame_records": session["frames"],
        "stages": session["stages"],
        "draw_summary": session["draw_summary"] or {},
        "memory": {str(m.get("category")): m for m in session["memory"]},
        "memory_total": memory_total,
        "resources": session["resources"],
        "loads": session["loads"],
        "load_summary": session["load_summary"],
        "budget": budget,
        "errors": session["errors"],
        "structural_errors": session["structural_errors"],
        "budget_failed": session["budget_failed"],
        "warnings": session["warnings"],
    }


def analyze_text(text: str, source: str = "<memory>") -> dict[str, Any]:
    records: list[tuple[int, str, dict[str, Any]]] = []
    non_perf_lines = 0
    for line_number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if "PERF_" not in stripped:
            non_perf_lines += 1
            continue
        line_match = LINE_RE.match(stripped)
        payload = line_match.group("message") if line_match else stripped
        record_match = RECORD_RE.search(payload)
        if not record_match:
            non_perf_lines += 1
            continue
        kind = record_match.group(1)
        fields = parse_fields(record_match.group("rest"))
        records.append((line_number, kind, fields))

    structural_errors: list[str] = []
    budget_errors: list[str] = []
    result: dict[str, Any] = {
        "schema": SCHEMA,
        "source": source,
        "perf_record_count": len(records),
        "non_perf_line_count": non_perf_lines,
        "sessions": [],
        "orphans": [],
        "structural_errors": [],
        "budget_errors": [],
        "errors": [],
        "warnings": [],
        "ok": False,
    }
    if not records:
        result["errors"].append("no PERF_* records found")
        result["structural_errors"].append("no PERF_* records found")
        return result

    parsed = _parse_session_records(records)
    result["orphans"] = parsed["orphans"]
    if parsed["orphans"]:
        structural_errors.append(
            f"{len(parsed['orphans'])} PERF_* records appeared before the first PERF_SESSION"
        )
    sessions_json = [_session_to_json(s) for s in parsed["sessions"]]
    result["sessions"] = sessions_json
    if not sessions_json:
        structural_errors.append("no PERF_SESSION records found")
    for session in sessions_json:
        if session["structural_errors"]:
            structural_errors.append(
                f"session at line {session['line']}: " + "; ".join(session["structural_errors"])
            )
        if session.get("budget_failed"):
            budget = session.get("budget") or {}
            budget_errors.append(
                f"session at line {session['line']} (workload={session['session'].get('workload')}): "
                f"budget failures={budget.get('failures')} warnings={budget.get('warnings')} "
                f"ok={budget.get('ok')}"
            )
        if session["status"] == "warn":
            result["warnings"].append(
                f"session at line {session['line']} warning: " + "; ".join(session["warnings"])
            )
    result["structural_errors"] = structural_errors
    result["budget_errors"] = budget_errors
    result["errors"] = structural_errors + budget_errors
    result["ok"] = not result["errors"]
    return result


def analyze_file(path: Path) -> dict[str, Any]:
    report = analyze_text(path.read_text(encoding="utf-8", errors="replace"), source=str(path))
    report["source"] = path.name
    report["source_sha256"] = file_sha256(path)
    report["source_bytes"] = path.stat().st_size
    return report


def _aggregate_reports(reports: list[dict[str, Any]]) -> dict[str, Any]:
    sessions = [s for r in reports for s in r["sessions"]]
    return {
        "schema": SCHEMA,
        "reports": reports,
        "ok": all(r["ok"] for r in reports),
        "totals": {
            "files": len(reports),
            "sessions": len(sessions),
            "frames": sum(int(s["frame_summary"].get("frames", 0)) for s in sessions),
            "failed_sessions": sum(1 for s in sessions if s["status"] == "fail"),
        },
    }


def _fmt(value: Any, digits: int = 3) -> str:
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def _mib(num: Any) -> str:
    try:
        return f"{int(num) / (1024 * 1024):.2f}"
    except (TypeError, ValueError):
        return "-"


def session_markdown(session: dict[str, Any], heading: str = "Session") -> str:
    lines: list[str] = []
    info = session["session"]
    summary = session["frame_summary"]
    budget = session["budget"]
    lines.append(f"### {heading}")
    lines.append("")
    lines.append(
        f"- workload: `{info.get('workload')}`  target: `{info.get('target')}`  "
        f"backend: `{info.get('backend')}`  size: `{info.get('width')}x{info.get('height')}`"
    )
    lines.append(
        f"- profile: `{info.get('profile')}`  schema: `{info.get('schema')}`  "
        f"status: **{session['status']}**"
    )
    lines.append(
        f"- budget verdict: ok={budget.get('ok')} warnings={budget.get('warnings')} "
        f"failures={budget.get('failures')} (frame_over_budget={budget.get('frame_over_budget')}, "
        f"over_hard_cap={budget.get('frame_over_hard_cap')}, stage_over_target={budget.get('stage_over_target')}, "
        f"stage_over_cap={budget.get('stage_over_cap')}, mem_over_cap={budget.get('mem_over_cap')})"
    )
    if session["errors"]:
        lines.append("- errors: " + "; ".join(session["errors"]))
    if session["warnings"]:
        lines.append("- warnings: " + "; ".join(session["warnings"]))
    lines.append("")

    lines.append(
        "| frames | mean ms | min ms | p50 ms | p95 ms | p99 ms | max ms | fps | "
        "budget ms | hard cap ms | over budget | over hard cap |"
    )
    lines.append("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    lines.append(
        f"| {summary.get('frames')} | {_fmt(summary.get('mean_ms'))} | {_fmt(summary.get('min_ms'))} | "
        f"{_fmt(summary.get('p50_ms'))} | {_fmt(summary.get('p95_ms'))} | {_fmt(summary.get('p99_ms'))} | "
        f"{_fmt(summary.get('max_ms'))} | {_fmt(summary.get('fps'), 2)} | {_fmt(summary.get('budget_ms'))} | "
        f"{_fmt(summary.get('hard_cap_ms'))} | {summary.get('over_budget')} | {summary.get('over_hard_cap')} |"
    )
    lines.append("")

    if session["stages"]:
        lines.append("| stage | samples | mean ms | p50 ms | p95 ms | p99 ms | max ms | target ms | cap ms | over target | over cap |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for name in EXPECTED_STAGES:
            stage = session["stages"].get(name)
            if not stage:
                continue
            lines.append(
                f"| {name} | {stage.get('samples')} | {_fmt(stage.get('mean_ms'))} | {_fmt(stage.get('p50_ms'))} | "
                f"{_fmt(stage.get('p95_ms'))} | {_fmt(stage.get('p99_ms'))} | {_fmt(stage.get('max_ms'))} | "
                f"{_fmt(stage.get('target_ms'))} | {_fmt(stage.get('cap_ms'))} | {stage.get('over_target')} | {stage.get('over_cap')} |"
            )
        lines.append("")

    draw = session["draw_summary"]
    if draw:
        lines.append("| draws total | draws mean | draws max | tris total | tex binds | tex switches | pipe switches | rt switches | over draw target | over draw cap | over tex switch target | over tex switch cap |")
        lines.append("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        lines.append(
            f"| {draw.get('draw_calls_total')} | {_fmt(draw.get('draw_calls_mean'))} | {draw.get('draw_calls_max')} | "
            f"{draw.get('tris_total')} | {draw.get('tex_binds_total')} | {draw.get('tex_switches_total')} | "
            f"{draw.get('pipe_switches_total')} | {draw.get('rt_switches_total')} | {draw.get('over_draw_target')} | "
            f"{draw.get('over_draw_cap')} | {draw.get('over_tex_switch_target')} | {draw.get('over_tex_switch_cap')} |"
        )
        lines.append("")

    if session["memory"]:
        lines.append("| memory category | current MiB | peak MiB | target MiB | cap MiB | over target | over cap |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|")
        for name in session["memory"]:
            mem = session["memory"][name]
            lines.append(
                f"| {name} | {_mib(mem.get('current_bytes'))} | {_mib(mem.get('peak_bytes'))} | "
                f"{_mib(mem.get('target_bytes'))} | {_mib(mem.get('cap_bytes'))} | {mem.get('over_target')} | {mem.get('over_cap')} |"
            )
        lines.append("")

    mem_total = session["memory_total"]
    if mem_total:
        lines.append(
            f"- memory total: current={_mib(mem_total.get('current_bytes'))} MiB, "
            f"peak={_mib(mem_total.get('peak_bytes'))} MiB, target={_mib(mem_total.get('target_bytes'))} MiB, "
            f"cap={_mib(mem_total.get('cap_bytes'))} MiB, video_active={mem_total.get('video_active')}, "
            f"over_target={mem_total.get('over_target')}, over_cap={mem_total.get('over_cap')}, "
            f"process_rss_peak={_mib(mem_total.get('process_rss_peak_bytes'))} MiB "
            f"(available={mem_total.get('process_rss_available')})"
        )
        lines.append("")

    if session["resources"]:
        lines.append("| resource kind | items | MiB | target MiB | cap MiB | over target | over cap |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|")
        for res in session["resources"]:
            lines.append(
                f"| {res.get('kind')} | {res.get('items')} | {_mib(res.get('bytes'))} | {_mib(res.get('target_bytes'))} | "
                f"{_mib(res.get('cap_bytes'))} | {res.get('over_target')} | {res.get('over_cap')} |"
            )
        lines.append("")

    if session["load_summary"]:
        lines.append("| load kind | events | bytes | total ms | mean ms | p50 ms | p95 ms | p99 ms | max ms | mean MiB/s | aggregate MiB/s | over target | over cap |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for ls in session["load_summary"]:
            lines.append(
                f"| {ls.get('kind')} | {ls.get('events')} | {ls.get('bytes')} | {_fmt(ls.get('total_ms'))} | "
                f"{_fmt(ls.get('mean_ms'))} | {_fmt(ls.get('p50_ms'))} | {_fmt(ls.get('p95_ms'))} | "
                f"{_fmt(ls.get('p99_ms'))} | {_fmt(ls.get('max_ms'))} | {_fmt(ls.get('mean_mib_per_s'), 2)} | "
                f"{_fmt(ls.get('aggregate_mib_per_s'), 2)} | {ls.get('over_target')} | {ls.get('over_cap')} |"
            )
        lines.append("")

    if session["loads"]:
        # Individual load events can be numerous (e.g. asset-load workload);
        # render them as a compact table only when reasonably small.
        if len(session["loads"]) <= 70:
            lines.append("| load name | kind | bytes | ms | MiB/s | target ms | cap ms | over target | over cap |")
            lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
            for load in session["loads"]:
                lines.append(
                    f"| `{load.get('name')}` | {load.get('kind')} | {load.get('bytes')} | {_fmt(load.get('ms'))} | "
                    f"{_fmt(load.get('mib_per_s'), 2)} | {_fmt(load.get('target_ms'))} | {_fmt(load.get('cap_ms'))} | "
                    f"{load.get('over_target')} | {load.get('over_cap')} |"
                )
            lines.append("")
        else:
            lines.append(f"({len(session['loads'])} individual PERF_LOAD events; see JSON report)")
            lines.append("")
    return "\n".join(lines)


def render_markdown(aggregate: dict[str, Any], title: str = "Performance report") -> str:
    lines: list[str] = [f"# {title}", ""]
    lines.append(f"- schema: `{aggregate['schema']}`")
    lines.append(f"- overall: **{'PASS' if aggregate['ok'] else 'FAIL'}**")
    lines.append(
        f"- files: {aggregate['totals']['files']}  sessions: {aggregate['totals']['sessions']}  "
        f"frames: {aggregate['totals']['frames']}  failed sessions: {aggregate['totals']['failed_sessions']}"
    )
    lines.append("")
    for report in aggregate["reports"]:
        lines.append(f"## `{report['source']}` ({'PASS' if report['ok'] else 'FAIL'})")
        lines.append("")
        lines.append(
            f"- sha256: `{report.get('source_sha256', '-')}`  bytes: {report.get('source_bytes', '-')}  "
            f"PERF records: {report['perf_record_count']}  non-PERF lines ignored: {report['non_perf_line_count']}"
        )
        if report["errors"]:
            lines.append("- report errors: " + "; ".join(report["errors"]))
        if report["warnings"]:
            lines.append("- report warnings: " + "; ".join(report["warnings"]))
        lines.append("")
        for index, session in enumerate(report["sessions"], start=1):
            workload = session["session"].get("workload", "session")
            lines.append(session_markdown(session, heading=f"Session {index}: {workload}"))
    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Analyze/validate dg_perf PERF_* telemetry logs.")
    parser.add_argument("logs", nargs="+", help="telemetry log file(s) containing PERF_* records")
    parser.add_argument("--json-out", help="write deterministic JSON report to this path")
    parser.add_argument("--md-out", help="write Markdown report to this path")
    parser.add_argument("--title", default="Performance report", help="Markdown title")
    parser.add_argument(
        "--strict-warnings",
        action="store_true",
        help="treat session warnings (e.g. exceeded budget targets) as failure",
    )
    args = parser.parse_args(argv)

    reports = []
    for raw_path in args.logs:
        path = Path(raw_path)
        if not path.is_file():
            print(f"perf_report: file not found: {path}", file=sys.stderr)
            return 2
        report = analyze_file(path)
        if report["perf_record_count"] == 0:
            print(f"perf_report: no PERF_* records in {path}", file=sys.stderr)
            return 2
        reports.append(report)

    aggregate = _aggregate_reports(reports)
    if args.strict_warnings:
        for report in aggregate["reports"]:
            for session in report["sessions"]:
                if session["status"] == "warn":
                    session["status"] = "fail"
            if any(s["status"] == "fail" for s in report["sessions"]):
                report["ok"] = False
        aggregate["ok"] = all(r["ok"] for r in aggregate["reports"])

    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(aggregate, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    markdown = render_markdown(aggregate, title=args.title)
    if args.md_out:
        out = Path(args.md_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(markdown, encoding="utf-8", newline="\n")
    else:
        print(markdown, end="")

    for report in aggregate["reports"]:
        for index, session in enumerate(report["sessions"], start=1):
            info = session["session"]
            summary = session["frame_summary"]
            budget = session["budget"]
            print(
                f"{report['source']} [{index}] workload={info.get('workload')} "
                f"backend={info.get('backend')} status={session['status']} "
                f"frames={summary.get('frames')} mean_ms={summary.get('mean_ms')} "
                f"p95_ms={summary.get('p95_ms')} max_ms={summary.get('max_ms')} "
                f"budget_ok={budget.get('ok')} warnings={budget.get('warnings')} failures={budget.get('failures')}",
                file=sys.stderr,
            )
    return 0 if aggregate["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
