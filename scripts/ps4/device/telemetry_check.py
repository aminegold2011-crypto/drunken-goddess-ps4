#!/usr/bin/env python3
"""Offline checker for PS4 runtime telemetry logs and Klog captures.

Parses the plain-text record grammar from docs/architecture/telemetry.md:
  <YYYY-MM-DDTHH:MM:SSZ> [<LEVEL>] <category>: <message>
and validates MILESTONE, FRAME_STATS, MEMORY_TOTAL/MEMORY and FATAL records
against the planning budgets in docs/ps4/runtime_constraints.md.

The checker is read-only and deterministic. Non-telemetry Klog lines are
ignored. Because telemetry.log is append-only, multiple launches may be
concatenated; the last session (starting at the last `MILESTONE
name=process_start` or seq=1 record) is evaluated, and `sessions` reports how
many launch sessions were seen.

Exit codes:
  0  checks passed
  2  at least one check failed (missing milestone, fatal, budget, parse error)
  1  usage or I/O error
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

RECORD_RE = re.compile(
    r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z) \[([A-Z]+)\s*\] ([^:\s]+): (.*)$"
)
KV_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)=([^\s]+)")

SKELETON_MILESTONES = ["process_start", "platform_ready", "startup_complete"]
FULL_STARTUP_MILESTONES = [
    "process_start",
    "platform_ready",
    "package_ready",
    "title_ready",
    "interactive_ready",
    "startup_complete",
]
BUILTIN_ORDER = FULL_STARTUP_MILESTONES
# name -> (field, hard cap ms) from docs/architecture/telemetry.md section 2
MILESTONE_CAPS_MS = {
    "platform_ready": ("delta_ms", 400),
    "package_ready": ("delta_ms", 250),
    "title_ready": ("delta_ms", 1500),
    "interactive_ready": ("delta_ms", 700),
    "startup_complete": ("t_ms", 3000),
}
MIB = 1024 * 1024
DEFAULT_MEMORY_CAP_MIB = 2496  # total with video active, runtime_constraints.md section 3
MEMORY_CATEGORY_CAPS_MIB = {
    "executable": 160,
    "runtime": 96,
    "gpu_driver": 256,
    "render_targets": 64,
    "textures": 1024,
    "geometry": 256,
    "audio": 64,
    "video": 128,
    "gameplay": 256,
    "streaming": 128,
    "file_cache": 64,
}


def _parse_fields(message: str) -> dict[str, str]:
    return {key: value for key, value in KV_RE.findall(message)}


def _to_int(fields: dict[str, str], key: str, errors: list[str], label: str) -> int | None:
    raw = fields.get(key)
    if raw is None:
        errors.append(f"{label}: missing field {key}")
        return None
    try:
        return int(raw)
    except ValueError:
        errors.append(f"{label}: non-integer field {key}={raw!r}")
        return None


def analyze_text(
    text: str,
    *,
    full_startup: bool = False,
    extra_milestones: list[str] | None = None,
    strict_frames: bool = False,
    memory_cap_mib: float = DEFAULT_MEMORY_CAP_MIB,
) -> dict:
    errors: list[str] = []
    budget_violations: list[str] = []
    fatal_entries: list[tuple[int, str]] = []
    milestones: list[dict] = []
    frame_stats: list[dict] = []
    memory_totals: list[dict] = []
    memory_category_lines: list[tuple[int, str, int]] = []
    records = 0
    telemetry_records = 0
    bad_lines: list[int] = []

    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.rstrip("\r")
        match = RECORD_RE.search(line)
        if not match:
            if " telemetry: " in line or "crash: FATAL" in line or "[FATAL]" in line:
                bad_lines.append(line_no)
            continue
        _timestamp, level, category, message = match.groups()
        records += 1
        if category in ("telemetry", "crash"):
            telemetry_records += 1
        if level == "FATAL" or message.startswith("FATAL message="):
            fatal_entries.append((line_no, message[:240]))
            continue
        if category != "telemetry":
            continue
        if message.startswith("MILESTONE "):
            fields = _parse_fields(message[len("MILESTONE "):])
            label = f"line {line_no} MILESTONE"
            entry = {
                "line": line_no,
                "timestamp": _timestamp,
                "level": level,
                "name": fields.get("name", ""),
                "seq": _to_int(fields, "seq", errors, label),
                "t_ms": _to_int(fields, "t_ms", errors, label),
                "delta_ms": _to_int(fields, "delta_ms", errors, label),
                "frames": _to_int(fields, "frames", errors, label),
                "mem_total_bytes": _to_int(fields, "mem_total_bytes", errors, label),
                "over_budget": _to_int(fields, "over_budget", errors, label),
            }
            if not entry["name"]:
                errors.append(f"{label}: missing field name")
            milestones.append(entry)
        elif message.startswith("FRAME_STATS "):
            fields = _parse_fields(message[len("FRAME_STATS "):])
            label = f"line {line_no} FRAME_STATS"
            entry = {
                "line": line_no,
                "frames": _to_int(fields, "frames", errors, label),
                "mean_ms": fields.get("mean_ms"),
                "p50_ms": fields.get("p50_ms"),
                "p95_ms": fields.get("p95_ms"),
                "p99_ms": fields.get("p99_ms"),
                "max_ms": fields.get("max_ms"),
                "fps": fields.get("fps"),
                "budget_ms": fields.get("budget_ms"),
                "over_budget": _to_int(fields, "over_budget", errors, label),
            }
            frame_stats.append(entry)
        elif message.startswith("MEMORY_TOTAL "):
            fields = _parse_fields(message[len("MEMORY_TOTAL "):])
            label = f"line {line_no} MEMORY_TOTAL"
            memory_totals.append(
                {
                    "line": line_no,
                    "current_bytes": _to_int(fields, "current_bytes", errors, label),
                    "peak_bytes": _to_int(fields, "peak_bytes", errors, label),
                }
            )
        elif message.startswith("MEMORY "):
            fields = _parse_fields(message[len("MEMORY "):])
            label = f"line {line_no} MEMORY"
            category = fields.get("category", "")
            peak = _to_int(fields, "peak_bytes", errors, label)
            if category and peak is not None:
                memory_category_lines.append((line_no, category, peak))

    # Session selection: last session starts at the last process_start milestone.
    sessions: list[list[dict]] = []
    current: list[dict] = []
    for item in milestones:
        if item["name"] == "process_start":
            if current:
                sessions.append(current)
            current = [item]
        else:
            current.append(item)
    if current:
        sessions.append(current)
    session = sessions[-1] if sessions else []
    session_start_line = session[0]["line"] if session else 0

    # Ignore records that belong to earlier appended sessions.
    fatal_messages = [msg for line_no, msg in fatal_entries if line_no >= session_start_line]
    frame_stats = [item for item in frame_stats if item["line"] >= session_start_line]
    memory_totals = [item for item in memory_totals if item["line"] >= session_start_line]
    memory_categories: dict[str, int] = {}
    for line_no, category, peak in memory_category_lines:
        if line_no >= session_start_line:
            memory_categories[category] = max(memory_categories.get(category, 0), peak)

    order_ok = True
    seq_ok = True
    delta_ok = True
    previous: dict | None = None
    last_stage_index = -1
    for index, item in enumerate(session):
        expected_seq = index + 1
        if item["seq"] is not None and item["seq"] != expected_seq:
            seq_ok = False
            errors.append(f"milestone {item['name']}: seq={item['seq']} expected {expected_seq}")
        name = item["name"]
        if name in BUILTIN_ORDER:
            stage_index = BUILTIN_ORDER.index(name)
            if stage_index <= last_stage_index:
                order_ok = False
                errors.append(f"milestone {name}: out of order")
            last_stage_index = max(last_stage_index, stage_index)
        if item["t_ms"] is not None and item["delta_ms"] is not None:
            prev_t = previous["t_ms"] if previous is not None and previous["t_ms"] is not None else 0
            if item["t_ms"] < prev_t:
                delta_ok = False
                errors.append(f"milestone {name}: t_ms went backwards ({item['t_ms']} < {prev_t})")
            if item["delta_ms"] != item["t_ms"] - prev_t:
                delta_ok = False
                errors.append(
                    f"milestone {name}: delta_ms={item['delta_ms']} != t_ms-prev_t_ms={item['t_ms'] - prev_t}"
                )
        if item["over_budget"] not in (0, None) or item["level"] == "WARN":
            budget_violations.append(f"milestone {name}: over_budget flag set (level={item['level']})")
        if name in MILESTONE_CAPS_MS:
            field, cap = MILESTONE_CAPS_MS[name]
            value = item.get(field)
            if value is not None and value > cap:
                budget_violations.append(f"milestone {name}: {field}={value} exceeds hard cap {cap}")
        previous = item

    required = list(FULL_STARTUP_MILESTONES if full_startup else SKELETON_MILESTONES)
    for extra in extra_milestones or []:
        if extra not in required:
            required.append(extra)
    present = {item["name"] for item in session}
    missing = [name for name in required if name not in present]

    # Frame stats summary
    frame_summary = {
        "count": len(frame_stats),
        "last_fps": frame_stats[-1]["fps"] if frame_stats else None,
        "max_p99_ms": None,
        "max_over_budget": 0,
        "budget_violation": False,
    }
    p99_values = []
    for item in frame_stats:
        if item["p99_ms"] is not None:
            try:
                p99_values.append(float(item["p99_ms"]))
            except ValueError:
                errors.append(f"line {item['line']} FRAME_STATS: non-numeric p99_ms={item['p99_ms']!r}")
        if item["over_budget"] is not None:
            frame_summary["max_over_budget"] = max(frame_summary["max_over_budget"], item["over_budget"])
    if p99_values:
        frame_summary["max_p99_ms"] = max(p99_values)
    if strict_frames and frame_summary["max_over_budget"] > 0:
        frame_summary["budget_violation"] = True
        budget_violations.append(
            f"frame stats: max over_budget={frame_summary['max_over_budget']} with --strict-frames"
        )

    # Memory summary
    cap_bytes = int(memory_cap_mib * MIB)
    total_peak = max((item["peak_bytes"] or 0 for item in memory_totals), default=0)
    memory_violations: list[str] = []
    if total_peak > cap_bytes:
        memory_violations.append(f"MEMORY_TOTAL peak_bytes={total_peak} exceeds cap {cap_bytes}")
    category_report: dict[str, dict] = {}
    for name, peak in sorted(memory_categories.items()):
        cap_mib = MEMORY_CATEGORY_CAPS_MIB.get(name)
        cap_value = cap_mib * MIB if cap_mib is not None else None
        over = cap_value is not None and peak > cap_value
        category_report[name] = {"peak_bytes": peak, "cap_bytes": cap_value, "over": over}
        if over:
            memory_violations.append(f"MEMORY category={name} peak_bytes={peak} exceeds cap {cap_value}")

    bad_telemetry_lines = len(bad_lines)
    if bad_telemetry_lines:
        errors.append(f"{bad_telemetry_lines} unparseable telemetry/fatal line(s): {bad_lines[:5]}")

    ok = not (
        errors
        or missing
        or budget_violations
        or fatal_messages
        or memory_violations
    )
    return {
        "schema": "dgps4.telemetry_check.v1",
        "ok": ok,
        "profile": "full-startup" if full_startup else "skeleton",
        "lines_total": len(text.splitlines()),
        "records": records,
        "telemetry_records": telemetry_records,
        "sessions": len(sessions),
        "milestones": [
            {
                "name": item["name"],
                "seq": item["seq"],
                "t_ms": item["t_ms"],
                "delta_ms": item["delta_ms"],
                "frames": item["frames"],
                "mem_total_bytes": item["mem_total_bytes"],
                "over_budget": item["over_budget"],
            }
            for item in session
        ],
        "required_milestones": required,
        "missing_milestones": missing,
        "order_ok": order_ok,
        "seq_ok": seq_ok,
        "delta_consistent": delta_ok,
        "fatal_count": len(fatal_messages),
        "fatal_messages": fatal_messages,
        "frame_stats": frame_summary,
        "memory": {
            "total_peak_bytes": total_peak,
            "total_cap_bytes": cap_bytes,
            "categories": category_report,
            "violations": memory_violations,
        },
        "budget_violations": budget_violations,
        "errors": errors,
    }


def analyze_file(
    path: Path,
    *,
    full_startup: bool = False,
    extra_milestones: list[str] | None = None,
    strict_frames: bool = False,
    memory_cap_mib: float = DEFAULT_MEMORY_CAP_MIB,
) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    result = analyze_text(
        text,
        full_startup=full_startup,
        extra_milestones=extra_milestones,
        strict_frames=strict_frames,
        memory_cap_mib=memory_cap_mib,
    )
    result["file"] = str(path)
    return result


def format_text(result: dict) -> str:
    lines = []
    status = "OK" if result["ok"] else "FAIL"
    lines.append(
        f"TELEMETRY {status} file={result.get('file', '<text>')} profile={result['profile']} "
        f"records={result['telemetry_records']} sessions={result['sessions']} "
        f"milestones={len(result['milestones'])} fatal={result['fatal_count']}"
    )
    for item in result["milestones"]:
        lines.append(
            f"  MILESTONE name={item['name']} seq={item['seq']} t_ms={item['t_ms']} "
            f"delta_ms={item['delta_ms']} over_budget={item['over_budget']}"
        )
    if result["missing_milestones"]:
        lines.append("  MISSING_MILESTONES " + ",".join(result["missing_milestones"]))
    for item in result["fatal_messages"]:
        lines.append(f"  FATAL {item}")
    for item in result["budget_violations"]:
        lines.append(f"  BUDGET {item}")
    for item in result["memory"]["violations"]:
        lines.append(f"  MEMORY {item}")
    for item in result["errors"]:
        lines.append(f"  ERROR {item}")
    lines.append(
        f"  FRAME_STATS count={result['frame_stats']['count']} "
        f"last_fps={result['frame_stats']['last_fps']} "
        f"max_over_budget={result['frame_stats']['max_over_budget']} "
        f"max_p99_ms={result['frame_stats']['max_p99_ms']}"
    )
    lines.append(
        f"  MEMORY_TOTAL peak_bytes={result['memory']['total_peak_bytes']} "
        f"cap_bytes={result['memory']['total_cap_bytes']}"
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate PS4 telemetry/Klog logs offline.")
    parser.add_argument("file", help="telemetry.log or Klog capture file to analyze")
    parser.add_argument("--full-startup", action="store_true", help="require all six built-in startup milestones")
    parser.add_argument(
        "--require-milestone",
        action="append",
        default=[],
        metavar="NAME",
        help="additional required milestone name (repeatable)",
    )
    parser.add_argument("--strict-frames", action="store_true", help="treat FRAME_STATS over_budget > 0 as a failure")
    parser.add_argument(
        "--memory-cap-mib",
        type=float,
        default=DEFAULT_MEMORY_CAP_MIB,
        help=f"MEMORY_TOTAL peak hard cap in MiB (default: {DEFAULT_MEMORY_CAP_MIB})",
    )
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    args = parser.parse_args(argv)

    if args.memory_cap_mib <= 0:
        parser.error("--memory-cap-mib must be positive")
    path = Path(args.file)
    if not path.is_file():
        print(f"ERROR: file not found: {path}", file=sys.stderr)
        return 1
    try:
        result = analyze_file(
            path,
            full_startup=args.full_startup,
            extra_milestones=args.require_milestone,
            strict_frames=args.strict_frames,
            memory_cap_mib=args.memory_cap_mib,
        )
    except OSError as exc:
        print(f"ERROR: cannot read {path}: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(format_text(result))
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
