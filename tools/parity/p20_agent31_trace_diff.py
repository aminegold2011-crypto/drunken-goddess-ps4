#!/usr/bin/env python3
"""p20 trace diff helper (agent-31): compare two dg-parity JSONL traces.

Deterministic, host-independent report used to diagnose golden drift between
the p20 owner branch (``agent-44/p20``) and integration candidates (for example
``agent-2/p95``) without guessing.  It reports raw-byte identity, record counts
by type, which record indices/tick/type differ, save/load digest pairs and
summary-counter differences.  Only the last path component of each input is
recorded so reports never embed host paths or timestamps.

Exit codes: 0 = traces are byte-identical, 1 = traces differ, 2 = usage/IO/parse
error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TOOL_VERSION = "p20-agent31-trace-diff-v1"
REPORT_SCHEMA = "dg-p20-trace-diff-v1"

EXIT_IDENTICAL = 0
EXIT_DIFFERENT = 1
EXIT_USAGE = 2

HEADER_TYPE = "header"
SUMMARY_TYPE = "summary"


class StoreError(Exception):
    """Usage or I/O error (exit code 2)."""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=True, indent=2, sort_keys=True, allow_nan=False) + "\n"


def _record_type(record: Dict[str, Any], index: int, last: int) -> str:
    value = record.get("type")
    if isinstance(value, str) and value:
        return value
    if index == 0 and "scenario" in record:
        return HEADER_TYPE
    if index == last and "counters" in record:
        return SUMMARY_TYPE
    return "unknown"


def _parse_trace(path: Path) -> Tuple[bytes, List[str], List[Dict[str, Any]]]:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise StoreError(f"cannot read trace {path.name}: {exc}") from exc
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise StoreError(f"trace {path.name} is not UTF-8: {exc}") from exc
    lines = text.splitlines()
    records: List[Dict[str, Any]] = []
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            raise StoreError(f"trace {path.name} line {number} is empty")
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise StoreError(f"trace {path.name} line {number} is not JSON: {exc}") from exc
        if not isinstance(record, dict):
            raise StoreError(f"trace {path.name} line {number} is not a JSON object")
        records.append(record)
    if not records:
        raise StoreError(f"trace {path.name} is empty")
    return raw, lines, records


def _counts(records: List[Dict[str, Any]]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    last = len(records) - 1
    for index, record in enumerate(records):
        kind = _record_type(record, index, last)
        counts[kind] = counts.get(kind, 0) + 1
    return dict(sorted(counts.items()))


def _save_pairs(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Match successful save records to a later load with same slot+sha+size."""
    pairs: List[Dict[str, Any]] = []
    missing: List[Dict[str, Any]] = []
    pending: List[Tuple[int, Dict[str, Any]]] = []
    for index, record in enumerate(records):
        if record.get("type") != "save":
            continue
        if record.get("result") != "ok":
            continue
        slot = record.get("slot")
        action = record.get("action")
        if action == "save":
            if isinstance(record.get("sha256"), str) and isinstance(record.get("size"), int):
                pending.append((index, record))
        elif action == "load":
            sha = record.get("sha256")
            size = record.get("size")
            match: Optional[Tuple[int, Dict[str, Any]]] = None
            for candidate in pending:
                saved = candidate[1]
                if saved.get("slot") == slot and saved.get("sha256") == sha and saved.get("size") == size:
                    match = candidate
                    break
            if match is None:
                missing.append(
                    {
                        "index": index,
                        "slot": slot if isinstance(slot, str) else "",
                        "sha256": sha if isinstance(sha, str) else None,
                        "size": size if isinstance(size, int) else None,
                        "tick": record.get("tick") if isinstance(record.get("tick"), int) else None,
                    }
                )
                continue
            pairs.append(
                {
                    "slot": slot,
                    "sha256": sha,
                    "size": size,
                    "save_index": match[0],
                    "load_index": index,
                    "save_tick": match[1].get("tick"),
                    "load_tick": record.get("tick"),
                }
            )
    return {"pairs": pairs, "unmatched_loads": missing}


def _summary_counters(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    last = records[-1]
    counters = last.get("counters") if isinstance(last, dict) else None
    if isinstance(counters, dict):
        return counters
    return {}


def _describe(label: str, raw: bytes, records: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "label": label,
        "sha256": _sha256(raw),
        "bytes": len(raw),
        "records": len(records),
        "record_counts": _counts(records),
    }


def diff_traces(
    path_a: Path,
    path_b: Path,
    max_diffs: int = 50,
) -> Dict[str, Any]:
    raw_a, lines_a, records_a = _parse_trace(path_a)
    raw_b, lines_b, records_b = _parse_trace(path_b)
    last_a = len(records_a) - 1
    last_b = len(records_b) - 1

    differing: List[Dict[str, Any]] = []
    by_type: Dict[str, int] = {}
    by_tick: Dict[str, int] = {}
    shared = min(len(records_a), len(records_b))
    for index in range(shared):
        if lines_a[index] == lines_b[index]:
            continue
        rec_a = records_a[index]
        rec_b = records_b[index]
        kind = _record_type(rec_a, index, last_a)
        kind_b = _record_type(rec_b, index, last_b)
        if kind_b != kind:
            kind = f"{kind}->{kind_b}"
        tick = rec_a.get("tick")
        tick_b = rec_b.get("tick")
        if tick_b != tick:
            tick_key = f"{tick}->{tick_b}"
        elif isinstance(tick, int):
            tick_key = str(tick)
        else:
            tick_key = "none"
        by_type[kind] = by_type.get(kind, 0) + 1
        by_tick[tick_key] = by_tick.get(tick_key, 0) + 1
        differing.append(
            {
                "index": index,
                "type": kind,
                "tick": tick if isinstance(tick, int) else None,
                "a": rec_a,
                "b": rec_b,
            }
        )

    length_delta = abs(len(records_a) - len(records_b))
    saves_a = _save_pairs(records_a)
    saves_b = _save_pairs(records_b)
    keys_a = [(p["slot"], p["sha256"], p["size"]) for p in saves_a["pairs"]]
    keys_b = [(p["slot"], p["sha256"], p["size"]) for p in saves_b["pairs"]]
    save_pairs_changed = keys_a != keys_b

    counters_a = _summary_counters(records_a)
    counters_b = _summary_counters(records_b)
    counter_diffs: List[Dict[str, Any]] = []
    for key in sorted(set(counters_a) | set(counters_b)):
        if counters_a.get(key) != counters_b.get(key):
            counter_diffs.append({"key": key, "a": counters_a.get(key), "b": counters_b.get(key)})

    identical = raw_a == raw_b
    report: Dict[str, Any] = {
        "schema": REPORT_SCHEMA,
        "tool_version": TOOL_VERSION,
        "identical": identical,
        "record_count_equal": len(records_a) == len(records_b),
        "record_count_delta": length_delta,
        "differing_records": len(differing) + length_delta,
        "first_differing_index": (differing[0]["index"] if differing else (shared if length_delta else None)),
        "diff_by_type": dict(sorted(by_type.items())),
        "diff_by_tick": dict(sorted(by_tick.items())),
        "a": _describe(path_a.name, raw_a, records_a),
        "b": _describe(path_b.name, raw_b, records_b),
        "save_pairs": {
            "a": saves_a["pairs"],
            "b": saves_b["pairs"],
            "changed": save_pairs_changed,
            "unmatched_loads_a": saves_a["unmatched_loads"],
            "unmatched_loads_b": saves_b["unmatched_loads"],
        },
        "summary_counter_diffs": counter_diffs,
        "max_diffs": max_diffs,
        "diffs_truncated": len(differing) > max_diffs,
        "diffs": differing[:max_diffs],
    }
    return report


def _format_text(report: Dict[str, Any]) -> str:
    a = report["a"]
    b = report["b"]
    out = [
        f"A {a['label']}: sha256={a['sha256']} bytes={a['bytes']} records={a['records']}",
        f"B {b['label']}: sha256={b['sha256']} bytes={b['bytes']} records={b['records']}",
        f"identical={report['identical']} differing_records={report['differing_records']} "
        f"first_differing_index={report['first_differing_index']}",
    ]
    if report["diff_by_type"]:
        out.append("diff_by_type=" + json.dumps(report["diff_by_type"], sort_keys=True))
        out.append("diff_by_tick=" + json.dumps(report["diff_by_tick"], sort_keys=True))
    if report["save_pairs"]["changed"]:
        out.append("save_pairs_changed=true")
        for key in ("a", "b"):
            for pair in report["save_pairs"][key]:
                out.append(
                    f"  {key} save/load slot={pair['slot']} size={pair['size']} sha256={pair['sha256']} "
                    f"save_index={pair['save_index']} load_index={pair['load_index']}"
                )
    for diff in report["summary_counter_diffs"]:
        out.append(f"summary counter {diff['key']}: a={diff['a']!r} b={diff['b']!r}")
    if report["diffs_truncated"]:
        out.append(f"diffs truncated at {report['max_diffs']}")
    return "\n".join(out)


def _cmd_diff(args: argparse.Namespace) -> int:
    if args.max_diffs < 0:
        raise StoreError("--max-diffs must be >= 0")
    report = diff_traces(Path(args.a), Path(args.b), max_diffs=args.max_diffs)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(_dumps(report).encode("utf-8"))
    if args.json:
        sys.stdout.write(_dumps(report))
    else:
        sys.stdout.write(_format_text(report) + "\n")
    return EXIT_IDENTICAL if report["identical"] else EXIT_DIFFERENT


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="p20_agent31_trace_diff.py",
        description="Deterministic diff of two dg-parity JSONL traces (p20 agent-31 helper).",
    )
    parser.add_argument("--a", required=True, help="first trace (reference/golden)")
    parser.add_argument("--b", required=True, help="second trace (candidate/fresh)")
    parser.add_argument("--out", help="write deterministic JSON report to this path")
    parser.add_argument("--json", action="store_true", help="print the JSON report")
    parser.add_argument("--max-diffs", type=int, default=50, help="maximum full record diffs to embed")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return _cmd_diff(args)
    except StoreError as exc:
        sys.stderr.write(f"error: {exc}\n")
        return EXIT_USAGE


if __name__ == "__main__":
    raise SystemExit(main())
