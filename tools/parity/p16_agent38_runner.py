#!/usr/bin/env python3
"""p16 agent-38 host-hook runner for the separate p16 parity corpus.

The p16_agent38 emitter produces clearly labelled synthetic recovered-model
reference traces for the recovered p06 search, p07 scoring and p08 Fam rules.
This runner drives a host runtime hook that emits a ``source: "port"`` trace
through the small process contract documented in
``tools/parity/p16_agent38_host_hook.h``::

    <host> --p16-contract-version
    <host> --p16-list-scenarios
    <host> --p16-emit <scenario> --out <path> [--repo <root>]

Subcommands (run from the repository root)::

    python tools/parity/p16_agent38_runner.py list [--json]
    python tools/parity/p16_agent38_runner.py probe --host-binary PATH [--json]
    python tools/parity/p16_agent38_runner.py run --scenario S --host-binary PATH [...]
    python tools/parity/p16_agent38_runner.py run-all --host-binary PATH [...]

``--host-binary`` must be given explicitly (no implicit build directory is
searched); ``--host-command`` accepts a quoted command line for fixture or
wrapper hosts instead.

Exit codes: 0 = pass, 1 = parity/validation failure, 2 = usage or harness
error, 3 = blocked (host binary missing, contract unsupported, scenario
unavailable, or runtime binding reported unavailable with exit code 3).

Reports are deterministic: no timestamps or absolute host paths are embedded.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.parity import diff as parity_diff  # noqa: E402
from tools.parity import goldens as parity_goldens  # noqa: E402
from tools.parity import schema as parity_schema  # noqa: E402

RUN_REPORT_SCHEMA = "dg-parity-p16-agent38-run-v1"
RUN_ALL_REPORT_SCHEMA = "dg-parity-p16-agent38-run-all-v1"
PROBE_REPORT_SCHEMA = "dg-parity-p16-agent38-probe-v1"
LIST_REPORT_SCHEMA = "dg-parity-p16-agent38-list-v1"
DEFAULT_MANIFEST = "tools/parity/p16_agent38_manifest.json"
CONTRACT_VERSION = "1"
CONTRACT_VERSION_FLAG = "--p16-contract-version"
LIST_SCENARIOS_FLAG = "--p16-list-scenarios"
EMIT_FLAG = "--p16-emit"
MAX_MISMATCHES_REPORTED = 25
EXIT_OK = 0
EXIT_FAIL = 1
EXIT_ERROR = 2
EXIT_BLOCKED = 3


class UsageError(ValueError):
    """Raised for invalid CLI arguments or manifest configuration."""


def _dumps_json(obj: Any) -> str:
    return (
        json.dumps(obj, ensure_ascii=True, indent=2, sort_keys=True, allow_nan=False)
        + "\n"
    )


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _display_path(path: Path, repo_root: Path) -> str:
    try:
        return Path(path).resolve().relative_to(Path(repo_root).resolve()).as_posix()
    except ValueError:
        return Path(path).name


def _one_line(text: Optional[str], limit: int = 400) -> str:
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    if not lines:
        return ""
    message = " | ".join(lines[:3])
    if len(message) > limit:
        message = message[: limit - 3] + "..."
    return message


# ---------------------------------------------------------------------------
# Manifest / scenario registry
# ---------------------------------------------------------------------------


def resolve_manifest_path(manifest: Optional[str], repo_root: Path) -> Path:
    if manifest is None:
        return Path(repo_root) / DEFAULT_MANIFEST
    path = Path(manifest)
    if not path.is_absolute() and not path.exists():
        candidate = Path(repo_root) / path
        if candidate.exists():
            return candidate
    return path


def load_registry(manifest_path: Path) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Load and validate the p16_agent38 manifest; return (manifest, entries)."""
    path = Path(manifest_path)
    try:
        manifest = parity_goldens.load_manifest(path)
    except parity_goldens.GoldenError as exc:
        raise UsageError(f"p16 manifest invalid: {exc}") from exc
    base_dir = path.parent
    entries: List[Dict[str, Any]] = []
    for raw in manifest["entries"]:
        replay_rel = raw.get("replay")
        entries.append(
            {
                "id": raw["id"],
                "scenario": raw["scenario"],
                "source": raw["source"],
                "tolerance_profile": raw["tolerance_profile"],
                "gate": bool(raw["gate"]),
                "golden_rel": raw["path"],
                "golden_path": base_dir / raw["path"],
                "replay_rel": replay_rel,
                "replay_path": (base_dir / replay_rel) if replay_rel else None,
                "sha256": raw["sha256"],
                "records": raw["records"],
                "screens": list(raw.get("screens", [])),
            }
        )
    entries.sort(key=lambda item: (item["scenario"], item["id"]))
    return manifest, entries


def find_entry(entries: Sequence[Dict[str, Any]], key: str) -> Dict[str, Any]:
    for entry in entries:
        if entry["scenario"] == key or entry["id"] == key:
            return entry
    known = ", ".join(entry["scenario"] for entry in entries) or "<none>"
    raise UsageError(f"unknown scenario {key!r}; known scenarios: {known}")


# ---------------------------------------------------------------------------
# Host process handling
# ---------------------------------------------------------------------------


def resolve_host_command(
    host_binary: Optional[str],
    host_command: Optional[str],
    repo_root: Path,
) -> Tuple[Optional[List[str]], str, Optional[str]]:
    """Return (argv_prefix, host_kind, error_message).

    ``argv_prefix`` is None when the host binary is missing.  Raises
    UsageError for malformed command configuration.
    """
    if host_command and host_binary:
        raise UsageError("--host-binary and --host-command are mutually exclusive")
    if host_command is not None:
        try:
            parts = shlex.split(host_command, posix=True)
        except ValueError as exc:
            raise UsageError(f"invalid --host-command: {exc}") from exc
        if not parts:
            raise UsageError("--host-command must not be empty")
        return parts, "command", None
    if host_binary:
        raw = Path(host_binary)
        candidates = [raw]
        if not raw.is_absolute():
            candidates.append(Path(repo_root) / raw)
        for candidate in candidates:
            if candidate.is_file():
                return [str(candidate.resolve())], "binary", None
        return None, "binary", f"host binary not found: {raw.name or host_binary}"
    raise UsageError("one of --host-binary or --host-command is required")


def _run_host_process(
    argv: Sequence[str], repo_root: Path, timeout_s: float
) -> Dict[str, Any]:
    env = os.environ.copy()
    env["DG_PARITY"] = "1"
    try:
        proc = subprocess.run(
            list(argv),
            cwd=str(repo_root),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "exit_code": None,
            "stdout": "",
            "stderr": "",
            "timed_out": True,
            "spawn_error": None,
        }
    except OSError as exc:
        return {
            "exit_code": None,
            "stdout": "",
            "stderr": "",
            "timed_out": False,
            "spawn_error": str(exc),
        }
    return {
        "exit_code": proc.returncode,
        "stdout": proc.stdout or "",
        "stderr": proc.stderr or "",
        "timed_out": False,
        "spawn_error": None,
    }


def probe_contract(
    prefix: Sequence[str], repo_root: Path, timeout_s: float = 15.0
) -> Dict[str, Any]:
    """Probe contract version and scenario list; deterministic result dict."""
    base: Dict[str, Any] = {
        "contract_version": None,
        "scenarios": [],
        "exit_code": None,
        "list_exit_code": None,
    }
    version_proc = _run_host_process(
        list(prefix) + [CONTRACT_VERSION_FLAG], repo_root, timeout_s
    )
    if version_proc["timed_out"]:
        return {
            **base,
            "pass": False,
            "status": "blocked",
            "reason": "host_probe_timeout",
            "message": f"contract probe timed out after {timeout_s}s",
        }
    if version_proc["spawn_error"]:
        return {
            **base,
            "pass": False,
            "status": "blocked",
            "reason": "host_spawn_failed",
            "message": _one_line(version_proc["spawn_error"]),
        }
    version_text = version_proc["stdout"].strip()
    if version_proc["exit_code"] != 0 or version_text != CONTRACT_VERSION:
        message = (
            f"expected contract version {CONTRACT_VERSION!r}; got exit="
            f"{version_proc['exit_code']} stdout={version_text!r}"
        )
        stderr = _one_line(version_proc["stderr"])
        if stderr:
            message += f" stderr={stderr}"
        return {
            **base,
            "contract_version": version_text or None,
            "exit_code": version_proc["exit_code"],
            "pass": False,
            "status": "blocked",
            "reason": "host_contract_unsupported",
            "message": message,
        }

    list_proc = _run_host_process(
        list(prefix) + [LIST_SCENARIOS_FLAG], repo_root, timeout_s
    )
    if list_proc["timed_out"]:
        return {
            **base,
            "contract_version": version_text,
            "exit_code": version_proc["exit_code"],
            "pass": False,
            "status": "failed",
            "reason": "host_list_timeout",
            "message": f"scenario list timed out after {timeout_s}s",
        }
    if list_proc["spawn_error"]:
        return {
            **base,
            "contract_version": version_text,
            "exit_code": version_proc["exit_code"],
            "pass": False,
            "status": "failed",
            "reason": "host_spawn_failed",
            "message": _one_line(list_proc["spawn_error"]),
        }
    if list_proc["exit_code"] != 0:
        return {
            **base,
            "contract_version": version_text,
            "exit_code": version_proc["exit_code"],
            "list_exit_code": list_proc["exit_code"],
            "pass": False,
            "status": "failed",
            "reason": "host_list_failed",
            "message": (
                f"scenario list exited {list_proc['exit_code']}: "
                f"{_one_line(list_proc['stderr'])}"
            ),
        }

    scenarios: List[Dict[str, Any]] = []
    seen: set = set()
    for raw_line in list_proc["stdout"].splitlines():
        if not raw_line.strip():
            continue
        parts = raw_line.split("\t")
        if len(parts) < 2 or parts[1] not in ("available", "unavailable"):
            return {
                **base,
                "contract_version": version_text,
                "exit_code": version_proc["exit_code"],
                "list_exit_code": list_proc["exit_code"],
                "pass": False,
                "status": "failed",
                "reason": "host_list_malformed",
                "message": f"malformed scenario line: {_one_line(raw_line, 200)}",
            }
        name = parts[0].strip()
        if not name or name in seen:
            return {
                **base,
                "contract_version": version_text,
                "exit_code": version_proc["exit_code"],
                "list_exit_code": list_proc["exit_code"],
                "pass": False,
                "status": "failed",
                "reason": "host_list_malformed",
                "message": f"empty or duplicate scenario name: {_one_line(raw_line, 200)}",
            }
        seen.add(name)
        scenarios.append(
            {
                "scenario": name,
                "available": parts[1] == "available",
                "detail": parts[2].strip() if len(parts) > 2 else "",
            }
        )
    scenarios.sort(key=lambda item: item["scenario"])
    return {
        "contract_version": version_text,
        "exit_code": version_proc["exit_code"],
        "list_exit_code": list_proc["exit_code"],
        "scenarios": scenarios,
        "pass": True,
        "status": "ok",
        "reason": None,
        "message": None,
    }


# ---------------------------------------------------------------------------
# Scenario execution
# ---------------------------------------------------------------------------


def _policy_for(
    entry: Dict[str, Any],
    profile: Optional[str],
    float_abs: Optional[float],
    float_rel: Optional[float],
) -> parity_diff.TolerancePolicy:
    chosen = profile or entry["tolerance_profile"]
    try:
        return parity_diff.make_policy(
            chosen, float_abs=float_abs, float_rel=float_rel
        )
    except parity_diff.PolicyError as exc:
        raise UsageError(str(exc)) from exc


def _capped_diff(report: Dict[str, Any]) -> Dict[str, Any]:
    mismatches = report.get("mismatches", [])
    return {
        "schema": report.get("schema"),
        "pass": bool(report.get("pass")),
        "counts": report.get("counts", {}),
        "max_float_delta": report.get("max_float_delta"),
        "mismatches_total": len(mismatches),
        "mismatches": mismatches[:MAX_MISMATCHES_REPORTED],
    }


def run_scenario(
    entry: Dict[str, Any],
    *,
    prefix: Optional[Sequence[str]],
    host_kind: str,
    host_error: Optional[str],
    repo_root: Path,
    profile: Optional[str] = None,
    float_abs: Optional[float] = None,
    float_rel: Optional[float] = None,
    out_path: Optional[str] = None,
    timeout_s: float = 60.0,
) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]]]:
    """Run one scenario through the host contract.

    Returns ``(result_report, full_diff_report_or_None)``.
    """
    policy = _policy_for(entry, profile, float_abs, float_rel)
    report: Dict[str, Any] = {
        "schema": RUN_REPORT_SCHEMA,
        "scenario": entry["scenario"],
        "id": entry["id"],
        "pass": False,
        "status": "failed",
        "reason": None,
        "message": None,
        "profile": policy.profile,
        "policy": policy.as_dict(),
        "golden": {
            "path": entry["golden_rel"],
            "source": entry["source"],
            "sha256": entry["sha256"],
            "records": entry["records"],
        },
        "actual": None,
        "host": {"kind": host_kind},
        "diff": None,
        "notes": [
            "host output must declare source='port'; it is compared against a "
            "synthetic recovered-model reference trace (source='synthetic')"
        ],
    }

    try:
        golden_records = parity_schema.parse_trace_file(entry["golden_path"])
    except parity_schema.TraceError as exc:
        report["reason"] = "golden_invalid"
        report["message"] = str(exc).replace(str(entry["golden_path"]), entry["golden_rel"])
        return report, None
    report["golden"]["records"] = len(golden_records)
    golden_header = golden_records[0]
    if entry["source"] == "original":
        report["notes"].append(
            "golden is an original executable capture; host output is still port runtime"
        )

    if prefix is None:
        report["status"] = "blocked"
        report["reason"] = "host_binary_missing"
        report["message"] = host_error or "host binary not found"
        return report, None

    probe = probe_contract(prefix, repo_root, timeout_s=min(float(timeout_s), 15.0))
    if not probe["pass"]:
        report["host"]["probe_exit_code"] = probe.get("exit_code")
        report["status"] = "blocked" if probe["status"] == "blocked" else "failed"
        report["reason"] = probe["reason"]
        report["message"] = probe["message"]
        return report, None

    listed = next(
        (item for item in probe["scenarios"] if item["scenario"] == entry["scenario"]),
        None,
    )
    if listed is None:
        report["status"] = "blocked"
        report["reason"] = "host_scenario_not_listed"
        report["message"] = (
            f"host does not list scenario {entry['scenario']!r} in "
            f"{LIST_SCENARIOS_FLAG} output"
        )
        return report, None
    if not listed["available"]:
        report["status"] = "blocked"
        report["reason"] = "host_scenario_unavailable"
        report["message"] = listed["detail"] or (
            f"host reports scenario {entry['scenario']!r} unavailable"
        )
        return report, None

    temp_ctx: Optional[tempfile.TemporaryDirectory] = None
    explicit_out = out_path is not None
    if explicit_out:
        target = Path(out_path)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise UsageError(f"cannot create --out directory: {exc}") from exc
    else:
        temp_ctx = tempfile.TemporaryDirectory(prefix="dg-p16-a38-")
        target = Path(temp_ctx.name) / (entry["scenario"] + ".port.jsonl")

    try:
        argv = list(prefix) + [
            EMIT_FLAG,
            entry["scenario"],
            "--out",
            str(target),
            "--repo",
            str(Path(repo_root).resolve()),
        ]
        proc = _run_host_process(argv, repo_root, timeout_s)
        report["host"]["emit_exit_code"] = proc["exit_code"]
        report["host"]["timed_out"] = bool(proc["timed_out"])
        if proc["timed_out"]:
            report["reason"] = "host_timeout"
            report["message"] = f"host emit timed out after {timeout_s}s"
            return report, None
        if proc["spawn_error"]:
            report["status"] = "blocked"
            report["reason"] = "host_spawn_failed"
            report["message"] = _one_line(proc["spawn_error"])
            return report, None
        if proc["exit_code"] == EXIT_BLOCKED:
            report["status"] = "blocked"
            report["reason"] = "host_unavailable"
            report["message"] = _one_line(proc["stderr"]) or "host reported unavailable (exit 3)"
            return report, None
        if proc["exit_code"] != 0:
            detail = _one_line(proc["stderr"]) or _one_line(proc["stdout"])
            report["reason"] = "host_error"
            report["message"] = f"host exited {proc['exit_code']}" + (
                f": {detail}" if detail else ""
            )
            return report, None
        if not target.is_file():
            report["reason"] = "missing_output"
            report["message"] = "host exited 0 but did not write the --out trace file"
            return report, None
        try:
            raw_bytes = target.read_bytes()
        except OSError as exc:
            report["reason"] = "output_unreadable"
            report["message"] = _one_line(str(exc))
            return report, None
        try:
            raw_text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            report["reason"] = "invalid_trace"
            report["message"] = f"host trace is not valid UTF-8: {exc}"
            return report, None
        try:
            actual_records = parity_schema.parse_trace_text(raw_text, origin="<host>")
        except parity_schema.TraceError as exc:
            report["reason"] = "invalid_trace"
            report["message"] = str(exc)
            return report, None
        actual_header = actual_records[0]
        canonical_sha = parity_schema.trace_sha256(actual_records)
        report["actual"] = {
            "source": actual_header.get("source"),
            "scenario": actual_header.get("scenario"),
            "provenance": actual_header.get("provenance"),
            "sha256": canonical_sha,
            "file_sha256": _sha256_bytes(raw_bytes),
            "records": len(actual_records),
        }
        if explicit_out:
            report["actual"]["out"] = _display_path(target, repo_root)
        if actual_header.get("source") != "port":
            report["reason"] = "port_source_required"
            report["message"] = (
                "host trace header.source must be 'port' "
                f"(got {actual_header.get('source')!r})"
            )
            return report, None

        actual_path = report["actual"].get("out", "<host>")
        diff_report = parity_diff.diff_traces(
            {
                "records": golden_records,
                "sha256": entry["sha256"],
                "path": entry["golden_rel"],
                "source": golden_header.get("source"),
                "scenario": golden_header.get("scenario"),
                "provenance": golden_header.get("provenance"),
            },
            {
                "records": actual_records,
                "sha256": canonical_sha,
                "path": actual_path,
                "source": actual_header.get("source"),
                "scenario": actual_header.get("scenario"),
                "provenance": actual_header.get("provenance"),
            },
            policy,
        )
        report["diff"] = _capped_diff(diff_report)
        if diff_report["pass"]:
            report["pass"] = True
            report["status"] = "passed"
            return report, diff_report
        kinds = sorted(
            {
                str(item.get("kind"))
                for item in diff_report.get("mismatches", [])
                if isinstance(item, dict)
            }
        )
        report["reason"] = "header_mismatch" if "header_mismatch" in kinds else "diff_mismatch"
        report["message"] = (
            f"{diff_report['counts']['mismatches']} mismatch(es) under profile "
            f"{policy.profile!r}: {', '.join(kinds) or 'unknown'}"
        )
        return report, diff_report
    finally:
        if temp_ctx is not None:
            temp_ctx.cleanup()


def run_all(
    entries: Sequence[Dict[str, Any]],
    *,
    prefix: Optional[Sequence[str]],
    host_kind: str,
    host_error: Optional[str],
    repo_root: Path,
    manifest_path: Path,
    profile: Optional[str] = None,
    float_abs: Optional[float] = None,
    float_rel: Optional[float] = None,
    out_dir: Optional[str] = None,
    timeout_s: float = 60.0,
) -> Tuple[Dict[str, Any], Dict[str, Dict[str, Any]]]:
    results: List[Dict[str, Any]] = []
    full_diffs: Dict[str, Dict[str, Any]] = {}
    counts = {"passed": 0, "failed": 0, "blocked": 0}
    for entry in entries:
        scenario_out: Optional[str] = None
        if out_dir is not None:
            scenario_out = str(Path(out_dir) / (entry["scenario"] + ".port.jsonl"))
        result, diff_report = run_scenario(
            entry,
            prefix=prefix,
            host_kind=host_kind,
            host_error=host_error,
            repo_root=repo_root,
            profile=profile,
            float_abs=float_abs,
            float_rel=float_rel,
            out_path=scenario_out,
            timeout_s=timeout_s,
        )
        results.append(result)
        if diff_report is not None:
            full_diffs[entry["scenario"]] = diff_report
        if result["status"] == "passed":
            counts["passed"] += 1
        elif result["status"] == "blocked":
            counts["blocked"] += 1
        else:
            counts["failed"] += 1
    if counts["failed"]:
        status = "failed"
    elif counts["blocked"]:
        status = "blocked"
    else:
        status = "passed"
    manifest_sha = _sha256_bytes(Path(manifest_path).read_bytes())
    report = {
        "schema": RUN_ALL_REPORT_SCHEMA,
        "pass": status == "passed",
        "status": status,
        "manifest": _display_path(manifest_path, repo_root),
        "manifest_sha256": manifest_sha,
        "host": {"kind": host_kind},
        "counts": counts,
        "results": results,
    }
    return report, full_diffs


# ---------------------------------------------------------------------------
# Formatting / CLI
# ---------------------------------------------------------------------------


def format_run_text(result: Dict[str, Any], diff_report: Optional[Dict[str, Any]]) -> str:
    status = str(result.get("status", "failed")).upper()
    prefix = f"PARITY P16 {status} scenario={result.get('scenario')} profile={result.get('profile')}"
    if result["pass"]:
        diff = result.get("diff") or {}
        counts = diff.get("counts", {})
        return (
            f"{prefix} paired={counts.get('compared_record_pairs')} "
            f"mismatches={counts.get('mismatches')} "
            f"golden_sha256={result['golden']['sha256']} "
            f"actual_sha256={result['actual']['sha256']}"
        )
    lines = [f"{prefix} reason={result.get('reason')}"]
    if result.get("message"):
        lines.append(f"  message: {result['message']}")
    if diff_report is not None and not diff_report.get("pass"):
        full_text = parity_diff.format_report_text(
            diff_report, max_mismatches=MAX_MISMATCHES_REPORTED
        )
        lines.extend("  " + line for line in full_text.splitlines())
    return "\n".join(lines)


def format_probe_text(probe: Dict[str, Any]) -> str:
    status = "OK" if probe["pass"] else str(probe.get("status", "failed")).upper()
    lines = [
        f"PARITY P16 PROBE {status} contract_version={probe.get('contract_version')} "
        f"reason={probe.get('reason')}"
    ]
    if probe.get("message"):
        lines.append(f"  message: {probe['message']}")
    for item in probe.get("scenarios", []):
        state = "available" if item["available"] else "unavailable"
        detail = f" detail={item['detail']}" if item.get("detail") else ""
        lines.append(f"  ['{state}'] {item['scenario']}{detail}")
    return "\n".join(lines)


def _write_json_out(path: Optional[str], obj: Any) -> None:
    if not path:
        return
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(_dumps_json(obj).encode("utf-8"))


def cmd_list(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo_root).resolve() if args.repo_root else _REPO_ROOT
    manifest_path = resolve_manifest_path(args.manifest, repo_root)
    manifest, entries = load_registry(manifest_path)
    payload = {
        "schema": LIST_REPORT_SCHEMA,
        "manifest": _display_path(manifest_path, repo_root),
        "manifest_sha256": _sha256_bytes(manifest_path.read_bytes()),
        "description": manifest.get("description"),
        "scenarios": [
            {
                "id": entry["id"],
                "scenario": entry["scenario"],
                "source": entry["source"],
                "tolerance_profile": entry["tolerance_profile"],
                "gate": entry["gate"],
                "records": entry["records"],
                "screens": entry["screens"],
                "sha256": entry["sha256"],
                "path": entry["golden_rel"],
                "replay": entry["replay_rel"],
            }
            for entry in entries
        ],
    }
    if args.json:
        sys.stdout.write(_dumps_json(payload))
        return EXIT_OK
    print(
        f"p16 agent-38 scenarios manifest={payload['manifest']} "
        f"sha256={payload['manifest_sha256']} count={len(entries)}"
    )
    for entry in entries:
        print(
            f"  {entry['scenario']}\tsource={entry['source']}\tprofile={entry['tolerance_profile']}\t"
            f"records={entry['records']}\tscreens={','.join(entry['screens'])}\t"
            f"golden={entry['golden_rel']}\treplay={entry['replay_rel']}"
        )
    return EXIT_OK


def cmd_probe(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo_root).resolve() if args.repo_root else _REPO_ROOT
    prefix, host_kind, host_error = resolve_host_command(
        args.host_binary, args.host_command, repo_root
    )
    if prefix is None:
        payload: Dict[str, Any] = {
            "schema": PROBE_REPORT_SCHEMA,
            "pass": False,
            "status": "blocked",
            "reason": "host_binary_missing",
            "message": host_error,
            "contract_version": None,
            "host": {"kind": host_kind},
            "scenarios": [],
        }
        rc = EXIT_BLOCKED
    else:
        probe = probe_contract(prefix, repo_root, timeout_s=args.timeout)
        payload = {
            "schema": PROBE_REPORT_SCHEMA,
            "host": {"kind": host_kind},
            **probe,
        }
        if probe["pass"]:
            rc = EXIT_OK
        elif probe["status"] == "blocked":
            rc = EXIT_BLOCKED
        else:
            rc = EXIT_FAIL
    _write_json_out(args.out, payload)
    if args.json:
        sys.stdout.write(_dumps_json(payload))
    else:
        print(format_probe_text(payload))
    return rc


def cmd_run(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo_root).resolve() if args.repo_root else _REPO_ROOT
    manifest_path = resolve_manifest_path(args.manifest, repo_root)
    _manifest, entries = load_registry(manifest_path)
    entry = find_entry(entries, args.scenario)
    prefix, host_kind, host_error = resolve_host_command(
        args.host_binary, args.host_command, repo_root
    )
    result, diff_report = run_scenario(
        entry,
        prefix=prefix,
        host_kind=host_kind,
        host_error=host_error,
        repo_root=repo_root,
        profile=args.profile,
        float_abs=args.float_abs,
        float_rel=args.float_rel,
        out_path=args.out,
        timeout_s=args.timeout,
    )
    _write_json_out(args.json_out, result)
    if args.json:
        sys.stdout.write(_dumps_json(result))
    else:
        print(format_run_text(result, diff_report))
    if result["pass"]:
        return EXIT_OK
    return EXIT_BLOCKED if result["status"] == "blocked" else EXIT_FAIL


def cmd_run_all(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo_root).resolve() if args.repo_root else _REPO_ROOT
    manifest_path = resolve_manifest_path(args.manifest, repo_root)
    _manifest, entries = load_registry(manifest_path)
    prefix, host_kind, host_error = resolve_host_command(
        args.host_binary, args.host_command, repo_root
    )
    report, full_diffs = run_all(
        entries,
        prefix=prefix,
        host_kind=host_kind,
        host_error=host_error,
        repo_root=repo_root,
        manifest_path=manifest_path,
        profile=args.profile,
        float_abs=args.float_abs,
        float_rel=args.float_rel,
        out_dir=args.out_dir,
        timeout_s=args.timeout,
    )
    _write_json_out(args.json_out, report)
    if args.json:
        sys.stdout.write(_dumps_json(report))
    else:
        print(
            f"PARITY P16 RUN-ALL {report['status'].upper()} "
            f"passed={report['counts']['passed']} failed={report['counts']['failed']} "
            f"blocked={report['counts']['blocked']}"
        )
        for result in report["results"]:
            print(
                "  "
                + format_run_text(
                    result, full_diffs.get(result["scenario"])
                ).replace("\n", "\n  ")
            )
    if report["status"] == "passed":
        return EXIT_OK
    return EXIT_BLOCKED if report["status"] == "blocked" else EXIT_FAIL


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="p16_agent38_runner.py",
        description="p16 agent-38 host-hook parity runner (separate p16 corpus)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common_host(parser_obj: argparse.ArgumentParser) -> None:
        group = parser_obj.add_mutually_exclusive_group(required=True)
        group.add_argument(
            "--host-binary",
            help="explicit host executable implementing the --p16-* contract",
        )
        group.add_argument(
            "--host-command",
            help="quoted command line for a fixture/wrapper host (shlex split)",
        )
        parser_obj.add_argument(
            "--repo-root",
            default=None,
            help=f"repository root (default: {_REPO_ROOT})",
        )

    p_list = sub.add_parser("list", help="list scenarios in the p16_agent38 manifest")
    p_list.add_argument("--manifest", default=None)
    p_list.add_argument("--repo-root", default=None)
    p_list.add_argument("--json", action="store_true")
    p_list.set_defaults(func=cmd_list)

    p_probe = sub.add_parser("probe", help="probe the host --p16-* contract")
    add_common_host(p_probe)
    p_probe.add_argument("--timeout", type=float, default=15.0)
    p_probe.add_argument("--json", action="store_true")
    p_probe.add_argument("--out", help="write JSON probe report")
    p_probe.set_defaults(func=cmd_probe)

    p_run = sub.add_parser("run", help="run one scenario through the host hook")
    p_run.add_argument("--scenario", required=True)
    add_common_host(p_run)
    p_run.add_argument("--manifest", default=None)
    p_run.add_argument("--profile", default=None, help="override tolerance profile")
    p_run.add_argument("--float-abs", type=float, default=None)
    p_run.add_argument("--float-rel", type=float, default=None)
    p_run.add_argument("--out", help="keep the host port trace at this path")
    p_run.add_argument("--timeout", type=float, default=60.0)
    p_run.add_argument("--json", action="store_true")
    p_run.add_argument("--json-out", help="write JSON run report")
    p_run.set_defaults(func=cmd_run)

    p_all = sub.add_parser("run-all", help="run every manifest scenario")
    add_common_host(p_all)
    p_all.add_argument("--manifest", default=None)
    p_all.add_argument("--profile", default=None, help="override tolerance profile")
    p_all.add_argument("--float-abs", type=float, default=None)
    p_all.add_argument("--float-rel", type=float, default=None)
    p_all.add_argument("--out-dir", help="keep host port traces in this directory")
    p_all.add_argument("--timeout", type=float, default=60.0)
    p_all.add_argument("--json", action="store_true")
    p_all.add_argument("--json-out", help="write JSON run-all report")
    p_all.set_defaults(func=cmd_run_all)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else EXIT_ERROR
        return EXIT_ERROR if code != 0 else EXIT_OK
    try:
        return int(args.func(args))
    except UsageError as exc:
        print(f"USAGE ERROR: {exc}", file=sys.stderr)
        return EXIT_ERROR
    except BrokenPipeError:  # pragma: no cover
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
