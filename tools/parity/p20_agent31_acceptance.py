#!/usr/bin/env python3
"""p20 edge-flow acceptance and regression verifier (agent-31 helper slice).

This tool is the independent regression counterpart to the p20 full-playthrough
trace contract.  It does NOT emit a trace: it verifies a host playthrough trace
(or a runner that produces one) against the p20 split-1/4 acceptance profile and
records a compact, deterministic regression baseline.

Acceptance profile
------------------
* canonical ``dg-parity-trace-v1`` JSONL (base schema: :mod:`tools.parity.schema`);
* raw bytes are the canonical compact, sorted-key, ASCII, LF encoding;
* ``header.source == "port"`` and ``summary.result == "ok"``;
* all ten canonical p20 screens are listed in ``header.screens`` and each is
  actually entered by a ``state`` record (phase enter/push/replace/stay):
  boot, title, menu, bar_round, search, result, pause, settings, save, load;
* the first ``state`` record enters ``boot``;
* cue coverage (unless ``--no-require-cues``): at least one record each of
  input, event, audio, video, ui and save;
* a real save/load roundtrip: at least one successful ``save`` action ``save``
  (with ``sha256`` and ``size``) is later matched by a successful ``save``
  action ``load`` in the same slot with identical ``sha256`` and ``size``.

Subcommands (run from the repository root)::

    python tools/parity/p20_agent31_acceptance.py check --trace FILE
    python tools/parity/p20_agent31_acceptance.py golden --trace FILE --out GOLDEN.json
    python tools/parity/p20_agent31_acceptance.py check-golden --trace FILE --golden GOLDEN.json
    python tools/parity/p20_agent31_acceptance.py run --runner-cmd SPEC \\
        [--runs 2] [--golden GOLDEN.json] [--record-golden GOLDEN.json] \\
        [--save-traces DIR] [--out REPORT.json]

``--runner-cmd`` is either a JSON argv list (``'["exe", "--flag", "{out}"]'``)
or a shell-style quoted command line.  ``{out}`` and ``{repo}`` are replaced
per run; each run gets a fresh empty output directory under the system temp
directory.  The produced trace is ``{out}/trace.jsonl`` when present, otherwise
the unique ``*.jsonl`` trace under ``{out}`` (``--trace-name`` overrides).

Exit codes: 0 = pass, 1 = check/acceptance failure, 2 = usage or IO error.
Reports are deterministic (no timestamps, host names or absolute paths).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.parity import schema as parity_schema  # noqa: E402

TOOL_VERSION = "p20-agent31-acceptance-v1"
CHECK_SCHEMA = "dg-p20-acceptance-check-v1"
GOLDEN_SCHEMA = "dg-p20-acceptance-golden-v1"
GOLDEN_CHECK_SCHEMA = "dg-p20-acceptance-golden-check-v1"
RUN_SCHEMA = "dg-p20-acceptance-run-v1"

#: Canonical screens the p20 split-1/4 host playthrough must traverse.
REQUIRED_SCREENS: Tuple[str, ...] = (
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

#: Record types that must appear at least once (p20 cue coverage).
REQUIRED_CUES: Tuple[str, ...] = (
    "input",
    "event",
    "audio",
    "video",
    "ui",
    "save",
)

#: State phases that count as "entering" a screen.  ``exit``/``pop`` do not.
ENTRY_PHASES: Tuple[str, ...] = ("enter", "push", "replace", "stay")

EXIT_OK = 0
EXIT_FAIL = 1
EXIT_USAGE = 2


class ToolError(Exception):
    """Usage or I/O error (exit code 2)."""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _dumps_json(obj: Any) -> str:
    return (
        json.dumps(obj, ensure_ascii=True, indent=2, sort_keys=True, allow_nan=False)
        + "\n"
    )


def _write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_dumps_json(obj).encode("utf-8"))


def _label_for(path: Path) -> str:
    """Stable, host-independent label for a trace path."""
    try:
        return Path(path).resolve().relative_to(_REPO_ROOT).as_posix()
    except (OSError, ValueError):
        return Path(path).name


def _empty_check(checks: List[Dict[str, Any]], check_id: str, ok: bool, detail: str = "") -> None:
    entry: Dict[str, Any] = {"id": check_id, "ok": bool(ok)}
    if detail:
        entry["detail"] = detail
    checks.append(entry)


def _parse_failed_report(label: str, data: bytes, message: str) -> Dict[str, Any]:
    return {
        "schema": CHECK_SCHEMA,
        "tool_version": TOOL_VERSION,
        "label": label,
        "pass": False,
        "sha256": _sha256(data),
        "bytes": len(data),
        "canonical": False,
        "record_count": 0,
        "record_counts": {},
        "ticks": {"first": None, "last": None},
        "screens_required": list(REQUIRED_SCREENS),
        "screens_entered": [],
        "screens_missing": list(REQUIRED_SCREENS),
        "screens_missing_header": list(REQUIRED_SCREENS),
        "screens_missing_state": list(REQUIRED_SCREENS),
        "first_state": None,
        "cues_required": list(REQUIRED_CUES),
        "cues_present": {cue: 0 for cue in REQUIRED_CUES},
        "cues_missing": list(REQUIRED_CUES),
        "save_records_ok": 0,
        "load_records_ok": 0,
        "save_load_pairs": [],
        "checks": [{"id": "schema", "ok": False, "detail": message}],
        "errors": [message],
    }


def evaluate_trace_bytes(
    data: bytes,
    label: str = "trace",
    require_cues: bool = True,
) -> Dict[str, Any]:
    """Evaluate raw trace bytes against the p20 acceptance profile.

    Returns a deterministic report dict.  Never raises for malformed trace
    content (those become failed checks); callers handle I/O errors.
    """
    data = bytes(data)
    raw_sha = _sha256(data)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        return _parse_failed_report(label, data, f"trace is not valid UTF-8: {exc}")
    try:
        records = parity_schema.parse_trace_text(text, origin=label)
    except parity_schema.TraceError as exc:
        return _parse_failed_report(label, data, str(exc))

    checks: List[Dict[str, Any]] = []
    _empty_check(checks, "schema", True)

    canonical_text = parity_schema.canonical_trace_text(records)
    canonical = text == canonical_text
    _empty_check(
        checks,
        "canonical_bytes",
        canonical,
        "" if canonical else "trace bytes are not compact sorted-key ASCII LF JSONL",
    )

    header = records[0]
    summary = records[-1]

    source = header.get("source")
    _empty_check(checks, "source_port", source == "port", f"source={source!r}")

    result = summary.get("result")
    _empty_check(checks, "summary_ok", result == "ok", f"result={result!r}")

    header_screens = [s for s in header.get("screens", []) if isinstance(s, str)]
    header_missing = [s for s in REQUIRED_SCREENS if s not in header_screens]
    _empty_check(
        checks,
        "header_screens_all",
        not header_missing,
        "" if not header_missing else "missing header screens: " + ", ".join(header_missing),
    )

    entered: List[str] = []
    first_state: Optional[Dict[str, Any]] = None
    record_counts: Dict[str, int] = {}
    first_tick: Optional[int] = None
    last_tick: Optional[int] = None
    save_candidates: List[Dict[str, Any]] = []
    load_candidates: List[Dict[str, Any]] = []

    for index, record in enumerate(records):
        rtype = record.get("type")
        if isinstance(rtype, str):
            record_counts[rtype] = record_counts.get(rtype, 0) + 1
        tick = record.get("tick")
        if index > 0 and isinstance(tick, int) and not isinstance(tick, bool):
            if first_tick is None:
                first_tick = tick
            last_tick = tick
        if rtype == "state":
            screen = record.get("screen")
            phase = record.get("phase")
            if first_state is None:
                first_state = {"screen": screen, "phase": phase, "raw": record.get("raw")}
            if (
                isinstance(screen, str)
                and screen in REQUIRED_SCREENS
                and phase in ENTRY_PHASES
                and screen not in entered
            ):
                entered.append(screen)
        elif rtype == "save":
            action = record.get("action")
            if (
                action == "save"
                and record.get("result") == "ok"
                and isinstance(record.get("sha256"), str)
                and isinstance(record.get("size"), int)
                and not isinstance(record.get("size"), bool)
                and isinstance(record.get("slot"), str)
            ):
                save_candidates.append(
                    {
                        "index": index,
                        "slot": record["slot"],
                        "sha256": record["sha256"],
                        "size": record["size"],
                    }
                )
            elif action == "load" and record.get("result") == "ok":
                load_candidates.append(
                    {
                        "index": index,
                        "slot": record.get("slot"),
                        "sha256": record.get("sha256"),
                        "size": record.get("size"),
                    }
                )

    state_missing = [s for s in REQUIRED_SCREENS if s not in entered]
    _empty_check(
        checks,
        "state_screens_all",
        not state_missing,
        "" if not state_missing else "no state-entry record for: " + ", ".join(state_missing),
    )

    first_state_ok = bool(
        first_state is not None
        and first_state.get("screen") == "boot"
        and first_state.get("phase") in ENTRY_PHASES
    )
    if first_state is None:
        detail = "no state records"
    elif first_state_ok:
        detail = ""
    else:
        detail = (
            f"first state is screen={first_state.get('screen')!r} "
            f"phase={first_state.get('phase')!r}, expected screen='boot'"
        )
    _empty_check(checks, "first_state_boot", first_state_ok, detail)

    cues_present = {cue: record_counts.get(cue, 0) for cue in REQUIRED_CUES}
    cues_missing = [cue for cue in REQUIRED_CUES if cues_present[cue] == 0]
    if require_cues:
        _empty_check(
            checks,
            "cues_all",
            not cues_missing,
            "" if not cues_missing else "missing cue record types: " + ", ".join(cues_missing),
        )

    pairs: List[Dict[str, Any]] = []
    seen_pairs = set()
    unmatched_loads: List[Dict[str, Any]] = []
    for load in load_candidates:
        matched = False
        for save in save_candidates:
            if save["index"] >= load["index"]:
                continue
            if (
                save["slot"] == load["slot"]
                and save["sha256"] == load["sha256"]
                and save["size"] == load["size"]
            ):
                matched = True
                key = (save["slot"], save["sha256"], save["size"])
                if key not in seen_pairs:
                    seen_pairs.add(key)
                    pairs.append(
                        {"slot": save["slot"], "sha256": save["sha256"], "size": save["size"]}
                    )
                break
        if not matched:
            unmatched_loads.append(
                {
                    "slot": load["slot"],
                    "sha256": load["sha256"],
                    "size": load["size"],
                }
            )
    save_load_ok = bool(save_candidates) and bool(pairs)
    if not save_candidates and not load_candidates:
        sl_detail = "no save/load records with result=ok found"
    elif not save_candidates:
        sl_detail = "no successful save action 'save' with sha256/size"
    elif not load_candidates:
        sl_detail = (
            f"saves={len(save_candidates)} but no successful save action 'load'"
        )
    elif not pairs:
        sl_detail = (
            f"saves={len(save_candidates)} loads={len(load_candidates)} "
            "but no load matches an earlier save on slot+sha256+size"
        )
    else:
        sl_detail = ""
        if unmatched_loads:
            sl_detail = f"unmatched_loads={len(unmatched_loads)}"
    _empty_check(checks, "save_load_roundtrip", save_load_ok, sl_detail)

    passed = all(check["ok"] for check in checks)
    report: Dict[str, Any] = {
        "schema": CHECK_SCHEMA,
        "tool_version": TOOL_VERSION,
        "label": label,
        "pass": passed,
        "sha256": raw_sha,
        "bytes": len(data),
        "canonical": canonical,
        "record_count": len(records),
        "record_counts": {k: record_counts[k] for k in sorted(record_counts)},
        "ticks": {"first": first_tick, "last": last_tick},
        "screens_required": list(REQUIRED_SCREENS),
        "screens_entered": entered,
        "screens_missing": [
            s for s in REQUIRED_SCREENS if s not in header_screens or s not in entered
        ],
        "screens_missing_header": header_missing,
        "screens_missing_state": state_missing,
        "first_state": first_state,
        "cues_required": list(REQUIRED_CUES),
        "cues_present": cues_present,
        "cues_missing": cues_missing,
        "save_records_ok": len(save_candidates),
        "load_records_ok": len(load_candidates),
        "save_load_pairs": pairs,
        "checks": checks,
        "errors": [],
    }
    if unmatched_loads:
        report["unmatched_loads"] = unmatched_loads
    return report


def evaluate_trace_file(
    path: Path,
    require_cues: bool = True,
    label: Optional[str] = None,
) -> Dict[str, Any]:
    try:
        data = Path(path).read_bytes()
    except OSError as exc:
        raise ToolError(f"cannot read trace: {exc}") from exc
    return evaluate_trace_bytes(
        data,
        label=label if label is not None else _label_for(path),
        require_cues=require_cues,
    )


def golden_from_report(report: Dict[str, Any]) -> Dict[str, Any]:
    """Compactly capture a passing trace report as a deterministic baseline."""
    if not report.get("pass"):
        raise ToolError("refusing to record a golden baseline from a failing trace")
    return {
        "schema": GOLDEN_SCHEMA,
        "tool_version": TOOL_VERSION,
        "profile": {
            "required_screens": list(REQUIRED_SCREENS),
            "required_cues": list(REQUIRED_CUES),
        },
        "trace": {
            "sha256": report["sha256"],
            "bytes": report["bytes"],
            "canonical": report["canonical"],
            "record_count": report["record_count"],
            "record_counts": report["record_counts"],
            "first_tick": report["ticks"]["first"],
            "last_tick": report["ticks"]["last"],
        },
        "screens_entered": report["screens_entered"],
        "cues_present": report["cues_present"],
        "save_load_pairs": report["save_load_pairs"],
    }


def validate_golden(golden: Any) -> List[str]:
    errors: List[str] = []
    if not isinstance(golden, dict):
        return ["golden must be a JSON object"]
    if golden.get("schema") != GOLDEN_SCHEMA:
        errors.append(
            f"golden schema must be {GOLDEN_SCHEMA!r} (got {golden.get('schema')!r})"
        )
    trace = golden.get("trace")
    if not isinstance(trace, dict):
        errors.append("golden.trace must be an object")
    else:
        sha = trace.get("sha256")
        if not isinstance(sha, str) or len(sha) != 64:
            errors.append("golden.trace.sha256 must be 64 hex characters")
        if not isinstance(trace.get("bytes"), int):
            errors.append("golden.trace.bytes must be an integer")
        if not isinstance(trace.get("record_counts"), dict):
            errors.append("golden.trace.record_counts must be an object")
    if not isinstance(golden.get("screens_entered"), list):
        errors.append("golden.screens_entered must be a list")
    if not isinstance(golden.get("cues_present"), dict):
        errors.append("golden.cues_present must be an object")
    if not isinstance(golden.get("save_load_pairs"), list):
        errors.append("golden.save_load_pairs must be a list")
    return errors


def _dict_changes(expected: Dict[str, Any], actual: Dict[str, Any]) -> str:
    added = sorted(k for k in actual if k not in expected)
    removed = sorted(k for k in expected if k not in actual)
    changed = sorted(
        k for k in expected if k in actual and expected[k] != actual[k]
    )
    parts: List[str] = []
    if added:
        parts.append("added=" + ",".join(added))
    if removed:
        parts.append("removed=" + ",".join(removed))
    if changed:
        parts.append("changed=" + ",".join(changed))
    return "; ".join(parts)


def compare_golden(
    report: Dict[str, Any], golden: Dict[str, Any]
) -> Dict[str, Any]:
    """Compare a trace report against a recorded golden baseline."""
    golden_errors = validate_golden(golden)
    checks: List[Dict[str, Any]] = []

    _empty_check(checks, "current_trace_pass", bool(report.get("pass")))
    if golden_errors:
        _empty_check(checks, "golden_schema", False, "; ".join(golden_errors))
        return {
            "schema": GOLDEN_CHECK_SCHEMA,
            "tool_version": TOOL_VERSION,
            "pass": False,
            "checks": checks,
            "errors": golden_errors,
        }

    _empty_check(checks, "golden_schema", True)
    expected_trace = golden["trace"]

    expected_sha = expected_trace["sha256"]
    _empty_check(
        checks,
        "trace_sha256",
        report["sha256"] == expected_sha,
        "" if report["sha256"] == expected_sha else f"expected {expected_sha} got {report['sha256']}",
    )
    _empty_check(
        checks,
        "trace_bytes",
        report["bytes"] == expected_trace["bytes"],
        ""
        if report["bytes"] == expected_trace["bytes"]
        else f"expected {expected_trace['bytes']} got {report['bytes']}",
    )
    _empty_check(
        checks,
        "record_count",
        report["record_count"] == expected_trace["record_count"],
        ""
        if report["record_count"] == expected_trace["record_count"]
        else f"expected {expected_trace['record_count']} got {report['record_count']}",
    )

    count_detail = _dict_changes(expected_trace["record_counts"], report["record_counts"])
    _empty_check(checks, "record_counts", not count_detail, count_detail)

    screens = sorted(set(report["screens_entered"]) ^ set(golden["screens_entered"]))
    _empty_check(
        checks,
        "screens_entered",
        report["screens_entered"] == golden["screens_entered"],
        "" if not screens else "diff=" + ",".join(screens),
    )

    cue_detail = _dict_changes(golden["cues_present"], report["cues_present"])
    _empty_check(checks, "cues_present", not cue_detail, cue_detail)

    pairs_match = report["save_load_pairs"] == golden["save_load_pairs"]
    _empty_check(
        checks,
        "save_load_pairs",
        pairs_match,
        ""
        if pairs_match
        else "save/load digest pairs changed "
        f"(expected {len(golden['save_load_pairs'])}, got {len(report['save_load_pairs'])})",
    )

    passed = all(check["ok"] for check in checks)
    return {
        "schema": GOLDEN_CHECK_SCHEMA,
        "tool_version": TOOL_VERSION,
        "pass": passed,
        "checks": checks,
        "errors": [],
        "expected_trace_sha256": expected_sha,
        "actual_trace_sha256": report["sha256"],
    }


def parse_command(spec: str) -> List[str]:
    """Parse --runner-cmd: JSON argv list or quoted shell-style command line."""
    text = spec.strip()
    if not text:
        raise ToolError("--runner-cmd is empty")
    if text.startswith("["):
        try:
            value = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ToolError(f"--runner-cmd JSON argv is invalid: {exc}") from exc
        if (
            not isinstance(value, list)
            or not value
            or not all(isinstance(item, str) and item for item in value)
        ):
            raise ToolError("--runner-cmd JSON must be a non-empty list of strings")
        return value
    tokens = shlex.split(text, posix=False)
    argv: List[str] = []
    for token in tokens:
        if len(token) >= 2 and token[0] == token[-1] and token[0] in "\"'":
            token = token[1:-1]
        argv.append(token)
    if not argv or not argv[0]:
        raise ToolError("--runner-cmd has no executable")
    return argv


def _find_trace(out_dir: Path, trace_name: Optional[str]) -> Tuple[Optional[Path], Optional[str]]:
    """Locate the produced trace under out_dir; returns (path, relative POSIX)."""
    if trace_name:
        candidate = out_dir / trace_name
        if candidate.is_file():
            return candidate, trace_name.replace("\\", "/")
        return None, None
    direct = out_dir / "trace.jsonl"
    if direct.is_file():
        return direct, "trace.jsonl"
    candidates = sorted(p for p in out_dir.rglob("*.jsonl") if p.is_file())
    valid: List[Path] = []
    for path in candidates:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if '"type":"header"' in text.split("\n", 1)[0] or '"type": "header"' in text.split("\n", 1)[0]:
            valid.append(path)
    chosen = valid or candidates
    if not chosen:
        return None, None
    path = chosen[0]
    return path, path.relative_to(out_dir).as_posix()


def run_runner(
    runner_cmd: Sequence[str],
    runs: int = 2,
    timeout: float = 300.0,
    require_cues: bool = True,
    golden: Optional[Dict[str, Any]] = None,
    trace_name: Optional[str] = None,
    save_traces_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Run an emitter command ``runs`` times; check determinism + profile."""
    if runs < 1:
        raise ToolError("--runs must be >= 1")
    repo_str = str(_REPO_ROOT)
    run_reports: List[Dict[str, Any]] = []
    artifacts: List[Optional[bytes]] = []
    first_rel: Optional[str] = None

    for run_index in range(1, runs + 1):
        out_dir = Path(tempfile.mkdtemp(prefix=f"dg_p20_a31_run{run_index}_"))
        try:
            argv = [
                token.replace("{out}", str(out_dir)).replace("{repo}", repo_str)
                for token in runner_cmd
            ]
            exit_code: Optional[int] = None
            runner_error = ""
            output = b""
            timed_out = False
            try:
                proc = subprocess.run(
                    argv,
                    cwd=repo_str,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    timeout=timeout,
                    check=False,
                )
                exit_code = proc.returncode
                output = proc.stdout or b""
            except subprocess.TimeoutExpired as exc:
                timed_out = True
                runner_error = f"runner timed out after {timeout:g}s"
                output = exc.stdout or b""
            except OSError as exc:
                runner_error = f"runner launch failed: {exc}"

            entry: Dict[str, Any] = {
                "run": run_index,
                "exit_code": exit_code,
                "timed_out": timed_out,
                "runner_error": runner_error,
                "output_sha256": _sha256(output),
                "output_bytes": len(output),
            }
            trace_path, rel = _find_trace(out_dir, trace_name)
            if trace_path is None:
                entry.update(
                    {
                        "found": False,
                        "trace_rel": None,
                        "trace_sha256": None,
                        "trace_bytes": None,
                        "report": None,
                    }
                )
                artifacts.append(None)
            else:
                raw = trace_path.read_bytes()
                if first_rel is None:
                    first_rel = rel
                report = evaluate_trace_bytes(
                    raw, label=f"run{run_index}/{rel}", require_cues=require_cues
                )
                entry.update(
                    {
                        "found": True,
                        "trace_rel": rel,
                        "trace_sha256": _sha256(raw),
                        "trace_bytes": len(raw),
                        "report": report,
                    }
                )
                artifacts.append(raw)
                if save_traces_dir is not None:
                    save_traces_dir.mkdir(parents=True, exist_ok=True)
                    (save_traces_dir / f"trace.run{run_index}.jsonl").write_bytes(raw)
            run_reports.append(entry)
        finally:
            shutil.rmtree(out_dir, ignore_errors=True)

    checks: List[Dict[str, Any]] = []
    runs_completed = all(
        entry["exit_code"] == 0 and entry["found"] for entry in run_reports
    )
    bad_runs = [
        f"run{entry['run']}:exit={entry['exit_code']},found={entry['found']}"
        for entry in run_reports
        if entry["exit_code"] != 0 or not entry["found"]
    ]
    _empty_check(
        checks,
        "runs_completed",
        runs_completed,
        "" if runs_completed else "incomplete runs: " + "; ".join(bad_runs),
    )

    digests = [entry["trace_sha256"] for entry in run_reports]
    sizes = [entry["trace_bytes"] for entry in run_reports]
    found_all = all(entry["found"] for entry in run_reports)
    identical = bool(found_all and len(set(digests)) == 1 and len(set(sizes)) == 1)
    if runs < 2:
        determinism_detail = "at least 2 runs are required to prove determinism"
        determinism_ok = False
    elif not found_all:
        determinism_detail = "missing trace in at least one run"
        determinism_ok = False
    elif not identical:
        determinism_detail = "raw trace bytes differ across runs: " + ",".join(
            f"{d[:12] if d else 'none'}:{s}" for d, s in zip(digests, sizes)
        )
        determinism_ok = False
    else:
        determinism_detail = ""
        determinism_ok = True
    _empty_check(checks, "determinism", determinism_ok, determinism_detail)

    failing_runs = [
        entry["run"]
        for entry in run_reports
        if not entry["found"] or not (entry["report"] and entry["report"]["pass"])
    ]
    _empty_check(
        checks,
        "acceptance_all_runs",
        not failing_runs,
        ""
        if not failing_runs
        else "acceptance profile failed for run(s): "
        + ", ".join(str(i) for i in failing_runs),
    )

    golden_check: Optional[Dict[str, Any]] = None
    if golden is not None:
        first_report = run_reports[0]["report"] if run_reports else None
        if first_report is None:
            golden_check = {
                "schema": GOLDEN_CHECK_SCHEMA,
                "tool_version": TOOL_VERSION,
                "pass": False,
                "checks": [{"id": "current_trace_pass", "ok": False, "detail": "no trace"}],
                "errors": ["no trace produced"],
            }
        else:
            golden_check = compare_golden(first_report, golden)
        _empty_check(checks, "golden", bool(golden_check["pass"]))

    passed = all(check["ok"] for check in checks)
    report: Dict[str, Any] = {
        "schema": RUN_SCHEMA,
        "tool_version": TOOL_VERSION,
        "runs_requested": runs,
        "pass": passed,
        "checks": checks,
        "runs": run_reports,
        "determinism": {
            "runs": runs,
            "all_found": found_all,
            "identical": identical,
            "sha256": digests,
            "bytes": sizes,
        },
        "golden_check": golden_check,
    }
    if passed and golden is None:
        # Deterministic baseline summary for the passing trace (first run).
        report["baseline"] = golden_from_report(run_reports[0]["report"])
    return report


def _emit(obj: Dict[str, Any], out_path: Optional[str], as_json: bool) -> None:
    text = _dumps_json(obj)
    if out_path:
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        Path(out_path).write_bytes(text.encode("utf-8"))
    if as_json:
        sys.stdout.write(text)
    else:
        verdict = "PASS" if obj.get("pass") else "FAIL"
        sys.stdout.write(f"{verdict} ({obj.get('schema', 'report')})\n")
        for check in obj.get("checks", []):
            mark = "ok" if check.get("ok") else "FAIL"
            detail = check.get("detail", "")
            suffix = f" [{detail}]" if detail and not check.get("ok") else ""
            sys.stdout.write(f"  {mark}: {check.get('id')}{suffix}\n")


def _load_golden(path: str) -> Dict[str, Any]:
    try:
        raw = Path(path).read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ToolError(f"cannot read golden: {exc}") from exc
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ToolError(f"golden is not valid JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise ToolError("golden must be a JSON object")
    return value


def cmd_check(args: argparse.Namespace) -> int:
    report = evaluate_trace_file(
        Path(args.trace), require_cues=not args.no_require_cues
    )
    if args.out:
        _write_json(Path(args.out), report)
    _emit(report, None, args.json)
    return EXIT_OK if report["pass"] else EXIT_FAIL


def cmd_golden(args: argparse.Namespace) -> int:
    report = evaluate_trace_file(
        Path(args.trace), require_cues=not args.no_require_cues
    )
    if not report["pass"]:
        _emit(report, None, args.json)
        sys.stderr.write("refusing to record golden from a failing trace\n")
        return EXIT_FAIL
    golden = golden_from_report(report)
    _write_json(Path(args.out), golden)
    if args.json:
        sys.stdout.write(_dumps_json(golden))
    else:
        sys.stdout.write(
            f"golden written: sha256={golden['trace']['sha256']} "
            f"bytes={golden['trace']['bytes']} records={golden['trace']['record_count']}\n"
        )
    return EXIT_OK


def cmd_check_golden(args: argparse.Namespace) -> int:
    report = evaluate_trace_file(
        Path(args.trace), require_cues=not args.no_require_cues
    )
    golden = _load_golden(args.golden)
    comparison = compare_golden(report, golden)
    combined: Dict[str, Any] = {
        "schema": GOLDEN_CHECK_SCHEMA,
        "tool_version": TOOL_VERSION,
        "pass": bool(report["pass"] and comparison["pass"]),
        "trace": {
            "label": report["label"],
            "sha256": report["sha256"],
            "bytes": report["bytes"],
            "pass": report["pass"],
        },
        "acceptance_checks": report["checks"],
        "comparison": comparison,
        "checks": comparison.get("checks", []),
        "errors": comparison.get("errors", []),
    }
    if args.out:
        _write_json(Path(args.out), combined)
    _emit(combined, None, args.json)
    return EXIT_OK if combined["pass"] else EXIT_FAIL


def cmd_run(args: argparse.Namespace) -> int:
    if args.runs < 1:
        raise ToolError("--runs must be >= 1")
    argv = parse_command(args.runner_cmd)
    golden = _load_golden(args.golden) if args.golden else None
    report = run_runner(
        argv,
        runs=args.runs,
        timeout=args.timeout,
        require_cues=not args.no_require_cues,
        golden=golden,
        trace_name=args.trace_name,
        save_traces_dir=Path(args.save_traces) if args.save_traces else None,
    )
    if args.record_golden:
        if report["pass"]:
            baseline = report.get("baseline") or golden_from_report(
                report["runs"][0]["report"]
            )
            _write_json(Path(args.record_golden), baseline)
        else:
            sys.stderr.write(
                "not recording golden: run did not pass (see report)\n"
            )
    if args.out:
        _write_json(Path(args.out), report)
    if args.json:
        sys.stdout.write(_dumps_json(report))
    else:
        verdict = "PASS" if report["pass"] else "FAIL"
        sys.stdout.write(f"{verdict} (p20 acceptance run, {args.runs} runs)\n")
        for check in report["checks"]:
            mark = "ok" if check["ok"] else "FAIL"
            detail = f" [{check['detail']}]" if check.get("detail") else ""
            sys.stdout.write(f"  {mark}: {check['id']}{detail}\n")
        det = report["determinism"]
        sys.stdout.write(
            f"  traces: identical={det['identical']} sha256={det['sha256']} bytes={det['bytes']}\n"
        )
        for entry in report["runs"]:
            rep = entry.get("report")
            if rep is not None and not rep["pass"]:
                missing_screens = ",".join(rep["screens_missing"]) or "-"
                missing_cues = ",".join(rep["cues_missing"]) or "-"
                sys.stdout.write(
                    f"  run{entry['run']} profile gaps: screens_missing={missing_screens} "
                    f"cues_missing={missing_cues}\n"
                )
    if args.record_golden and not report["pass"]:
        return EXIT_FAIL
    return EXIT_OK if report["pass"] else EXIT_FAIL


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="p20 agent-31 acceptance and regression verifier"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="validate one trace against the p20 profile")
    p_check.add_argument("--trace", required=True)
    p_check.add_argument("--no-require-cues", action="store_true")
    p_check.add_argument("--json", action="store_true")
    p_check.add_argument("--out")
    p_check.set_defaults(func=cmd_check)

    p_golden = sub.add_parser("golden", help="record a passing trace as a regression golden")
    p_golden.add_argument("--trace", required=True)
    p_golden.add_argument("--out", required=True)
    p_golden.add_argument("--no-require-cues", action="store_true")
    p_golden.add_argument("--json", action="store_true")
    p_golden.set_defaults(func=cmd_golden)

    p_cg = sub.add_parser("check-golden", help="validate a trace and compare it to a golden")
    p_cg.add_argument("--trace", required=True)
    p_cg.add_argument("--golden", required=True)
    p_cg.add_argument("--no-require-cues", action="store_true")
    p_cg.add_argument("--json", action="store_true")
    p_cg.add_argument("--out")
    p_cg.set_defaults(func=cmd_check_golden)

    p_run = sub.add_parser("run", help="run an emitter twice, validate and baseline it")
    p_run.add_argument("--runner-cmd", required=True)
    p_run.add_argument("--runs", type=int, default=2)
    p_run.add_argument("--timeout", type=float, default=300.0)
    p_run.add_argument("--no-require-cues", action="store_true")
    p_run.add_argument("--golden")
    p_run.add_argument("--record-golden")
    p_run.add_argument("--trace-name")
    p_run.add_argument("--save-traces")
    p_run.add_argument("--json", action="store_true")
    p_run.add_argument("--out")
    p_run.set_defaults(func=cmd_run)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else EXIT_USAGE
    try:
        return int(args.func(args))
    except ToolError as exc:
        sys.stderr.write(f"error: {exc}\n")
        return EXIT_USAGE


if __name__ == "__main__":
    raise SystemExit(main())
