#!/usr/bin/env python3
"""CLI for the golden trace parity harness (p14).

Subcommands (run from the repository root)::

    python tools/parity/run_parity.py schema
    python tools/parity/run_parity.py validate --trace FILE
    python tools/parity/run_parity.py validate-manifest --manifest tools/parity/goldens/manifest.json
    python tools/parity/run_parity.py add-golden --manifest M --trace T --id ID [...]
    python tools/parity/run_parity.py diff --golden G --actual A [--profile runtime] [...]
    python tools/parity/run_parity.py replay --replay SPEC [--out FILE]
    python tools/parity/run_parity.py host-smoke [--host-binary PATH]
    python tools/parity/run_parity.py gate --manifest M [--report FILE] [--host-smoke]

Exit codes: 0 = pass, 1 = parity/validation failure, 2 = usage or harness error.
All reports are deterministic (no timestamps, absolute paths or host data).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.parity import diff as parity_diff  # noqa: E402
from tools.parity import goldens as parity_goldens  # noqa: E402
from tools.parity import runner as parity_runner  # noqa: E402
from tools.parity import schema as parity_schema  # noqa: E402

GATE_REPORT_SCHEMA = "dg-parity-gate-v1"
EXIT_OK = 0
EXIT_FAIL = 1
EXIT_ERROR = 2


class _UsageError(Exception):
    pass


def _dumps_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=True, indent=2, sort_keys=True, allow_nan=False) + "\n"


def _rel_posix(path: Path, root: Path) -> str:
    resolved = Path(path).resolve()
    try:
        return resolved.relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return Path(path).as_posix()


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _emit_json(obj: Any, out_path: Optional[str]) -> None:
    text = _dumps_json(obj)
    if out_path:
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        Path(out_path).write_bytes(text.encode("utf-8"))
    else:
        sys.stdout.write(text)


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


def cmd_schema(args: argparse.Namespace) -> int:
    payload = parity_schema.describe_schema()
    payload["replay_schema"] = parity_schema.REPLAY_SCHEMA
    payload["golden_index_schema"] = parity_schema.GOLDEN_INDEX_SCHEMA
    payload["diff_schema"] = parity_schema.DIFF_SCHEMA
    payload["producers"] = list(parity_runner.PRODUCERS)
    payload["profiles"] = {
        name: policy.as_dict() for name, policy in sorted(parity_diff.PROFILES.items())
    }
    _emit_json(payload, args.out)
    return EXIT_OK


def cmd_validate_trace(args: argparse.Namespace) -> int:
    try:
        records = parity_schema.parse_trace_file(Path(args.trace))
    except parity_schema.TraceError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return EXIT_FAIL
    header = records[0]
    summary = records[-1]
    result = {
        "schema": "dg-parity-validate-v1",
        "pass": True,
        "trace": args.trace,
        "sha256": _sha256_file(Path(args.trace)),
        "records": len(records),
        "source": header["source"],
        "scenario": header["scenario"],
        "screens": header["screens"],
        "final_screen": summary["final_screen"],
        "summary_result": summary["result"],
    }
    if args.json:
        _emit_json(result, args.out)
    else:
        print(
            f"VALID trace={args.trace} records={len(records)} source={header['source']} "
            f"scenario={header['scenario']} screens={','.join(header['screens'])} "
            f"sha256={result['sha256']}"
        )
    return EXIT_OK


def cmd_validate_manifest(args: argparse.Namespace) -> int:
    manifest_path = Path(args.manifest)
    try:
        manifest = parity_goldens.load_manifest(manifest_path)
    except parity_goldens.GoldenError as exc:
        print(f"INVALID MANIFEST: {exc}", file=sys.stderr)
        return EXIT_FAIL
    gaps = parity_goldens.coverage_gaps(manifest)
    matrix = parity_goldens.coverage(manifest["entries"])
    sources: Dict[str, int] = {}
    gate_count = 0
    for entry in manifest["entries"]:
        sources[entry["source"]] = sources.get(entry["source"], 0) + 1
        if entry["gate"]:
            gate_count += 1
    result = {
        "schema": "dg-parity-manifest-check-v1",
        "pass": not gaps,
        "manifest": args.manifest,
        "sha256": _sha256_file(manifest_path),
        "entries": len(manifest["entries"]),
        "gate_entries": gate_count,
        "sources": sources,
        "records_total": sum(entry["records"] for entry in manifest["entries"]),
        "coverage": matrix,
        "coverage_gaps": gaps,
    }
    if args.json:
        _emit_json(result, args.out)
    else:
        print(
            f"VALID manifest={args.manifest} entries={result['entries']} "
            f"gate={gate_count} sources={sources} records={result['records_total']} "
            f"coverage_gaps={gaps}"
        )
    return EXIT_OK if not gaps or args.allow_gaps else EXIT_FAIL


def cmd_add_golden(args: argparse.Namespace) -> int:
    manifest_path = Path(args.manifest)
    capture: Dict[str, Any] = {}
    for item in args.capture or []:
        if "=" not in item:
            raise _UsageError(f"--capture expects KEY=VALUE (got {item!r})")
        key, value = item.split("=", 1)
        capture[key] = value
    tolerance = None
    if args.tolerance_json:
        try:
            tolerance = json.loads(args.tolerance_json)
        except Exception as exc:  # noqa: BLE001
            raise _UsageError(f"--tolerance-json is invalid JSON: {exc}") from exc
    gate_flag: Optional[bool]
    if args.gate and args.no_gate:
        raise _UsageError("--gate and --no-gate are mutually exclusive")
    if args.gate:
        gate_flag = True
    elif args.no_gate:
        gate_flag = False
    else:
        gate_flag = None
    if args.expect_source:
        try:
            records = parity_schema.parse_trace_file(Path(args.trace))
        except parity_schema.TraceError as exc:
            print(f"INVALID: {exc}", file=sys.stderr)
            return EXIT_FAIL
        actual_source = records[0]["source"]
        if actual_source != args.expect_source:
            print(
                f"INVALID: trace source {actual_source!r} does not match "
                f"--expect-source {args.expect_source!r}",
                file=sys.stderr,
            )
            return EXIT_FAIL
    try:
        entry = parity_goldens.add_golden(
            manifest_path,
            Path(args.trace),
            args.id,
            replay=args.replay,
            gate=gate_flag,
            gate_reason=args.gate_reason,
            tolerance_profile=args.profile,
            tolerance=tolerance,
            description=args.description,
            added_by=args.added_by,
            capture=capture or None,
            subdir=args.subdir,
            replace=args.replace,
            write=not args.dry_run,
        )
    except (parity_goldens.GoldenError, parity_schema.TraceError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return EXIT_FAIL
    result = {
        "schema": "dg-parity-golden-add-v1",
        "manifest": args.manifest,
        "dry_run": bool(args.dry_run),
        "entry": entry,
    }
    if args.json:
        _emit_json(result, args.out)
    else:
        print(
            f"ADDED id={entry['id']} source={entry['source']} path={entry['path']} "
            f"records={entry['records']} bytes={entry['bytes']} sha256={entry['sha256']} "
            f"gate={entry['gate']} replay={entry.get('replay')}"
        )
    return EXIT_OK


def _build_policy_from_args(args: argparse.Namespace) -> parity_diff.TolerancePolicy:
    try:
        return parity_diff.make_policy(
            args.profile,
            float_abs=args.float_abs,
            float_rel=args.float_rel,
            ignore_fields=tuple(args.ignore_field or ()),
            ignore_record_types=tuple(args.ignore_record_type or ()),
        )
    except parity_diff.PolicyError as exc:
        raise _UsageError(str(exc)) from exc


def _load_bundle(path: Path) -> Dict[str, Any]:
    records = parity_schema.parse_trace_file(path)
    return {
        "records": records,
        "path": path.name,
        "sha256": _sha256_file(path),
        "source": records[0]["source"],
        "scenario": records[0]["scenario"],
        "provenance": records[0]["provenance"],
    }


def cmd_diff(args: argparse.Namespace) -> int:
    policy = _build_policy_from_args(args)
    try:
        golden = _load_bundle(Path(args.golden))
        actual = _load_bundle(Path(args.actual))
    except parity_schema.TraceError as exc:
        print(f"INVALID TRACE: {exc}", file=sys.stderr)
        return EXIT_ERROR
    try:
        report = parity_diff.diff_traces(golden, actual, policy)
    except ValueError as exc:
        print(f"DIFF ERROR: {exc}", file=sys.stderr)
        return EXIT_ERROR
    report["golden"]["path"] = args.golden
    report["actual"]["path"] = args.actual
    if args.json or args.json_out:
        text = _dumps_json(report)
        if args.json_out:
            Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.json_out).write_bytes(text.encode("utf-8"))
        if args.json:
            sys.stdout.write(text)
        else:
            print(parity_diff.format_report_text(report))
    else:
        print(parity_diff.format_report_text(report))
    return EXIT_OK if report["pass"] else EXIT_FAIL


def cmd_replay(args: argparse.Namespace) -> int:
    replay_path = Path(args.replay)
    if args.out and Path(args.out).exists() and not args.force:
        print(f"refusing to overwrite {args.out} without --force", file=sys.stderr)
        return EXIT_ERROR
    try:
        records, meta = parity_runner.execute_replay(
            replay_path,
            host_binary=args.host_binary,
            repo_root=Path(args.repo_root) if args.repo_root else _REPO_ROOT,
        )
    except (parity_runner.RunnerError, parity_schema.TraceError) as exc:
        print(f"REPLAY ERROR: {exc}", file=sys.stderr)
        return EXIT_ERROR
    # Never leak absolute host paths into a produced trace.
    header = records[0]
    if args.session:
        header["session"] = args.session
    if args.out:
        out_path = Path(args.out)
        digest = parity_schema.write_trace_file(out_path, records)
        print(
            f"REPLAYED replay={args.replay} producer={meta['producer']} "
            f"records={len(records)} sha256={digest} out={args.out}"
        )
    else:
        digest = parity_schema.trace_sha256(records)
        print(
            f"REPLAYED replay={args.replay} producer={meta['producer']} "
            f"records={len(records)} sha256={digest}",
            file=sys.stderr,
        )
        sys.stdout.write(parity_schema.canonical_trace_text(records))
    return EXIT_OK


# ---------------------------------------------------------------------------
# host-smoke: exercise the real port host runtime adapter
# ---------------------------------------------------------------------------

#: Predetermined input script for the reference headless runtime smoke.  Keys
#: are the documented ``dg_runtime`` script keys (``Enter`` = confirm/menu
#: confirm, ``Down`` = menu navigation).  No expected game values are asserted
#: beyond the runtime trace being internally consistent and deterministic.
HOST_SMOKE_SCRIPT: List[str] = [
    "idle",
    "idle",
    "press Enter",
    "idle",
    "press Enter",
    "idle",
    "press Down",
    "idle",
    "press Enter",
    "idle",
    "idle",
    "idle",
]


def _host_smoke_spec(ticks: int, tick_rate: int = 60) -> Dict[str, Any]:
    return {
        "schema": parity_schema.REPLAY_SCHEMA,
        "id": "host_smoke_reference",
        "scenario": "host_smoke_reference",
        "producer": "dg-runtime",
        "tick_rate": tick_rate,
        "ticks": ticks,
        "screens": list(parity_schema.SCREENS),
        "description": "Reference predetermined input script run on the port dg_runtime host shell.",
        "script_lines": list(HOST_SMOKE_SCRIPT),
        "extra_args": ["--skip-boot-flow", "--skip-splash", "--backend=null"],
        "width": 160,
        "height": 90,
    }


def run_host_smoke(
    host_binary: Optional[str], repo_root: Path, ticks: int = 24
) -> Dict[str, Any]:
    """Execute the runtime replay twice and verify deterministic self-parity."""
    spec = _host_smoke_spec(ticks)
    binary = parity_runner.resolve_host_binary(host_binary, repo_root)
    if binary is None:
        return {
            "name": "host-smoke",
            "pass": False,
            "error": "dg_runtime host binary not found",
            "ticks": ticks,
        }
    with tempfile.TemporaryDirectory(prefix="dg-parity-smoke-") as tmp:
        replay_path = Path(tmp) / "host_smoke.replay.json"
        replay_path.write_text(_dumps_json(spec), encoding="utf-8", newline="\n")
        try:
            first, _meta1 = parity_runner.execute_replay(
                replay_path,
                host_binary=str(binary),
                repo_root=repo_root,
                work_dir=Path(tmp) / "run1",
            )
            second, _meta2 = parity_runner.execute_replay(
                replay_path,
                host_binary=str(binary),
                repo_root=repo_root,
                work_dir=Path(tmp) / "run2",
            )
        except parity_runner.RunnerError as exc:
            return {
                "name": "host-smoke",
                "pass": False,
                "error": str(exc),
                "ticks": ticks,
            }
    sha_first = parity_schema.trace_sha256(first)
    sha_second = parity_schema.trace_sha256(second)
    report = parity_diff.diff_traces(
        {"records": first, "sha256": sha_first, "path": "run1.jsonl"},
        {"records": second, "sha256": sha_second, "path": "run2.jsonl"},
        parity_diff.PROFILES["runtime"],
    )
    header = first[0]
    summary = first[-1]
    return {
        "name": "host-smoke",
        "pass": bool(report["pass"]) and sha_first == sha_second,
        "ticks": ticks,
        "records": len(first),
        "sha256": sha_first,
        "deterministic": sha_first == sha_second,
        "screens": header["screens"],
        "final_screen": summary["final_screen"],
        "summary_counters": summary.get("counters", {}),
        "mismatches": report["counts"]["mismatches"],
        "error": None,
    }


def cmd_host_smoke(args: argparse.Namespace) -> int:
    result = run_host_smoke(
        args.host_binary,
        Path(args.repo_root) if args.repo_root else _REPO_ROOT,
        ticks=args.ticks,
    )
    if args.json:
        _emit_json(result, args.out)
    elif result["pass"]:
        print(
            f"HOST SMOKE PASS ticks={result['ticks']} records={result['records']} "
            f"sha256={result['sha256']} screens={','.join(result['screens'])} "
            f"final={result['final_screen']}"
        )
    else:
        print(f"HOST SMOKE FAIL: {result.get('error')}", file=sys.stderr)
        if result.get("mismatches"):
            print(f"  mismatches={result['mismatches']}", file=sys.stderr)
    return EXIT_OK if result["pass"] else EXIT_FAIL


# ---------------------------------------------------------------------------
# gate
# ---------------------------------------------------------------------------


def _run_gate(
    manifest_path: Path,
    repo_root: Path,
    *,
    host_binary: Optional[str] = None,
    host_smoke: bool = False,
    allow_coverage_gaps: bool = False,
    require_original: bool = False,
) -> Dict[str, Any]:
    manifest = parity_goldens.load_manifest(manifest_path)
    base_dir = manifest_path.parent
    manifest_sha = _sha256_file(manifest_path)
    coverage = parity_goldens.coverage(manifest["entries"])
    gaps = parity_goldens.coverage_gaps(manifest)
    entry_results: List[Dict[str, Any]] = []
    gate_passed = 0
    gate_failed = 0
    loaded_only = 0
    original_loaded = 0
    synthetic_loaded = 0
    for entry in manifest["entries"]:
        result: Dict[str, Any] = {
            "id": entry["id"],
            "scenario": entry["scenario"],
            "source": entry["source"],
            "path": entry["path"],
            "sha256": entry["sha256"],
            "records": entry["records"],
            "gate": bool(entry["gate"]),
            "status": "loaded",
            "pass": True,
            "error": None,
            "diff": None,
        }
        if entry["source"] == "original":
            original_loaded += 1
        else:
            synthetic_loaded += 1
        if not entry["gate"]:
            if entry.get("gate_reason"):
                result["gate_reason"] = entry["gate_reason"]
            loaded_only += 1
            entry_results.append(result)
            continue
        replay_rel = entry.get("replay")
        if replay_rel is None:
            if entry["source"] == "synthetic":
                # Synthetic gated entry without replay spec: self-diff the
                # golden against itself so loader + diff are still exercised.
                try:
                    records = parity_schema.parse_trace_file(
                        parity_goldens._resolve_under(base_dir, entry["path"])
                    )
                    report = parity_diff.diff_traces(
                        {"records": records, "sha256": entry["sha256"]},
                        {"records": records, "sha256": entry["sha256"]},
                        parity_goldens.policy_for_entry(entry),
                    )
                    result["pass"] = bool(report["pass"])
                    result["status"] = "self-checked"
                    result["diff"] = {
                        "pass": report["pass"],
                        "counts": report["counts"],
                    }
                except Exception as exc:  # noqa: BLE001
                    result["pass"] = False
                    result["status"] = "error"
                    result["error"] = str(exc)
            else:
                result["pass"] = False
                result["status"] = "error"
                result["error"] = "gate=true original entry has no replay spec"
        else:
            replay_path = parity_goldens._resolve_under(base_dir, replay_rel)
            try:
                records, _meta = parity_runner.execute_replay(
                    replay_path,
                    host_binary=host_binary,
                    repo_root=repo_root,
                )
                actual_sha = parity_schema.trace_sha256(records)
                golden_records = parity_schema.parse_trace_file(
                    parity_goldens._resolve_under(base_dir, entry["path"])
                )
                policy = parity_goldens.policy_for_entry(entry)
                report = parity_diff.diff_traces(
                    {
                        "records": golden_records,
                        "sha256": entry["sha256"],
                        "path": entry["path"],
                    },
                    {
                        "records": records,
                        "sha256": actual_sha,
                        "path": f"produced:{replay_rel}",
                    },
                    policy,
                )
                result["actual_sha256"] = actual_sha
                result["diff"] = {
                    "pass": report["pass"],
                    "counts": report["counts"],
                    "max_float_delta": report["max_float_delta"],
                    "first_mismatches": report["mismatches"][:5],
                }
                result["pass"] = bool(report["pass"])
                result["status"] = "replayed"
            except Exception as exc:  # noqa: BLE001
                result["pass"] = False
                result["status"] = "error"
                result["error"] = str(exc)
        if result["pass"]:
            gate_passed += 1
        else:
            gate_failed += 1
        entry_results.append(result)
    smoke_result: Optional[Dict[str, Any]] = None
    smoke_ok = True
    if host_smoke:
        smoke_result = run_host_smoke(host_binary, repo_root)
        smoke_ok = bool(smoke_result["pass"])
    coverage_ok = not gaps or allow_coverage_gaps
    original_ok = original_loaded > 0 or not require_original
    overall = gate_failed == 0 and coverage_ok and smoke_ok and original_ok
    return {
        "schema": GATE_REPORT_SCHEMA,
        "pass": overall,
        "manifest": _rel_posix(manifest_path, repo_root),
        "manifest_sha256": manifest_sha,
        "entries_total": len(entry_results),
        "gate_entries_passed": gate_passed,
        "gate_entries_failed": gate_failed,
        "loaded_only": loaded_only,
        "loaded_by_source": {
            "original": original_loaded,
            "synthetic": synthetic_loaded,
        },
        "require_original": bool(require_original),
        "coverage": coverage,
        "coverage_gaps": gaps,
        "coverage_ok": coverage_ok,
        "entries": entry_results,
        "host_smoke": smoke_result,
        "host_smoke_ok": smoke_ok,
        "notes": [
            "synthetic entries are clearly labelled harness unit vectors, not game evidence"
        ],
    }


def format_gate_text(report: Dict[str, Any]) -> str:
    status = "PASS" if report["pass"] else "FAIL"
    lines = [
        f"PARITY GATE {status}",
        f"  manifest: {report['manifest']} sha256={report['manifest_sha256']}",
        f"  entries: total={report['entries_total']} gate_passed={report['gate_entries_passed']} "
        f"gate_failed={report['gate_entries_failed']} loaded_only={report['loaded_only']} "
        f"sources={report['loaded_by_source']}",
        f"  coverage_ok={report['coverage_ok']} coverage_gaps={report['coverage_gaps']}",
    ]
    if report.get("require_original"):
        lines.append(
            f"  require_original={report['require_original']} "
            f"original_loaded={report['loaded_by_source']['original']}"
        )
    for entry in report["entries"]:
        tag = "PASS" if entry["pass"] else "FAIL"
        detail = ""
        if entry.get("error"):
            detail = f" error={entry['error']}"
        elif entry.get("diff"):
            counts = entry["diff"]["counts"]
            detail = (
                f" compared={counts['compared_record_pairs']} "
                f"mismatches={counts['mismatches']}"
            )
        lines.append(
            f"  [{tag}] {entry['id']} source={entry['source']} status={entry['status']} "
            f"records={entry['records']}{detail}"
        )
    if report.get("host_smoke") is not None:
        smoke = report["host_smoke"]
        lines.append(
            f"  host-smoke: {'PASS' if smoke['pass'] else 'FAIL'} "
            f"ticks={smoke.get('ticks')} records={smoke.get('records')} "
            f"sha256={smoke.get('sha256')} deterministic={smoke.get('deterministic')}"
        )
    return "\n".join(lines)


def cmd_gate(args: argparse.Namespace) -> int:
    manifest_path = Path(args.manifest)
    repo_root = Path(args.repo_root).resolve() if args.repo_root else _REPO_ROOT
    try:
        report = _run_gate(
            manifest_path,
            repo_root,
            host_binary=args.host_binary,
            host_smoke=args.host_smoke,
            allow_coverage_gaps=args.allow_coverage_gaps,
            require_original=args.require_original,
        )
    except parity_goldens.GoldenError as exc:
        print(f"GATE ERROR: {exc}", file=sys.stderr)
        return EXIT_ERROR
    if args.report:
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_bytes(_dumps_json(report).encode("utf-8"))
    if args.json:
        sys.stdout.write(_dumps_json(report))
    else:
        print(format_gate_text(report))
    return EXIT_OK if report["pass"] else EXIT_FAIL


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run_parity.py",
        description="Golden trace parity harness (dg-parity-trace-v1)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_schema = sub.add_parser("schema", help="print the canonical schema summary")
    p_schema.add_argument("--out", help="write JSON to file instead of stdout")
    p_schema.set_defaults(func=cmd_schema)

    p_val = sub.add_parser("validate", help="validate one JSONL trace file")
    p_val.add_argument("--trace", required=True)
    p_val.add_argument("--json", action="store_true")
    p_val.add_argument("--out")
    p_val.set_defaults(func=cmd_validate_trace)

    p_man = sub.add_parser("validate-manifest", help="validate the golden corpus")
    p_man.add_argument("--manifest", default="tools/parity/goldens/manifest.json")
    p_man.add_argument("--json", action="store_true")
    p_man.add_argument("--out")
    p_man.add_argument("--allow-gaps", action="store_true")
    p_man.set_defaults(func=cmd_validate_manifest)

    p_add = sub.add_parser("add-golden", help="validate + ingest a golden trace")
    p_add.add_argument("--manifest", default="tools/parity/goldens/manifest.json")
    p_add.add_argument("--trace", required=True, help="trace file to ingest")
    p_add.add_argument("--id", required=True, help="unique golden entry id")
    p_add.add_argument("--replay", help="replay spec path relative to manifest dir")
    p_add.add_argument("--gate", action="store_true")
    p_add.add_argument("--no-gate", action="store_true")
    p_add.add_argument("--gate-reason")
    p_add.add_argument("--profile", default=None, help="tolerance profile (exact/numeric/runtime)")
    p_add.add_argument("--tolerance-json", help="per-entry tolerance override JSON object")
    p_add.add_argument("--description")
    p_add.add_argument("--added-by")
    p_add.add_argument("--subdir", help="override subdirectory under manifest dir")
    p_add.add_argument("--expect-source", choices=("original", "synthetic"))
    p_add.add_argument("--capture", action="append", metavar="KEY=VALUE")
    p_add.add_argument("--replace", action="store_true")
    p_add.add_argument("--dry-run", action="store_true")
    p_add.add_argument("--json", action="store_true")
    p_add.add_argument("--out")
    p_add.set_defaults(func=cmd_add_golden)

    p_diff = sub.add_parser("diff", help="diff two JSONL traces")
    p_diff.add_argument("--golden", required=True)
    p_diff.add_argument("--actual", required=True)
    p_diff.add_argument("--profile", default="exact", choices=sorted(parity_diff.PROFILES))
    p_diff.add_argument("--float-abs", type=float, default=None)
    p_diff.add_argument("--float-rel", type=float, default=None)
    p_diff.add_argument("--ignore-field", action="append", metavar="DOTTED_PATH")
    p_diff.add_argument("--ignore-record-type", action="append", metavar="TYPE")
    p_diff.add_argument("--json", action="store_true")
    p_diff.add_argument("--json-out")
    p_diff.set_defaults(func=cmd_diff)

    p_rep = sub.add_parser("replay", help="execute a replay spec to a JSONL trace")
    p_rep.add_argument("--replay", required=True)
    p_rep.add_argument("--out")
    p_rep.add_argument("--force", action="store_true")
    p_rep.add_argument("--session", help="override header.session")
    p_rep.add_argument("--host-binary")
    p_rep.add_argument("--repo-root")
    p_rep.set_defaults(func=cmd_replay)

    p_smoke = sub.add_parser("host-smoke", help="run the port dg_runtime adapter twice")
    p_smoke.add_argument("--host-binary")
    p_smoke.add_argument("--repo-root")
    p_smoke.add_argument("--ticks", type=int, default=24)
    p_smoke.add_argument("--json", action="store_true")
    p_smoke.add_argument("--out")
    p_smoke.set_defaults(func=cmd_host_smoke)

    p_gate = sub.add_parser("gate", help="validate corpus + replay/diff gated entries")
    p_gate.add_argument("--manifest", default="tools/parity/goldens/manifest.json")
    p_gate.add_argument("--repo-root")
    p_gate.add_argument("--host-binary")
    p_gate.add_argument("--host-smoke", action="store_true")
    p_gate.add_argument("--allow-coverage-gaps", action="store_true")
    p_gate.add_argument("--require-original", action="store_true")
    p_gate.add_argument("--report", help="write JSON gate report to file")
    p_gate.add_argument("--json", action="store_true")
    p_gate.set_defaults(func=cmd_gate)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:  # argparse usage error -> exit 2
        code = exc.code if isinstance(exc.code, int) else EXIT_ERROR
        return EXIT_ERROR if code != 0 else EXIT_OK
    try:
        return int(args.func(args))
    except _UsageError as exc:
        print(f"USAGE ERROR: {exc}", file=sys.stderr)
        return EXIT_ERROR
    except BrokenPipeError:  # pragma: no cover
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
