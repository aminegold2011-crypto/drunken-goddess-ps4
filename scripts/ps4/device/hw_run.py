#!/usr/bin/env python3
"""GoldHEN hardware-validation workflow wrapper around the device helpers.

Subcommands:
  preflight   Initialize a device run directory and probe GoldHEN services
              (TCP probe + optional loader HTTP status); writes preflight/.
  stage-pkg   Upload a fake PKG to the console over FTP (--makedirs), with
              SHA-256 of the local file and an optional run-dir staging record.
  mark        Send a ps4debug notification marker (and optionally append it to
              <run-dir>/markers.jsonl).
  capture     Stream GoldHEN Klog for a bounded window (ps4debug marker can be
              sent while it runs), then pull the latest FTP screenshot/video.
  finalize    Create + verify evidence_manifest.json, run device_run.py
              evaluate --require-manifest, render signoff.md and optionally
              write a deterministic zip archive of the whole run directory.
  goldhen     One-command workflow: preflight -> optional stage-pkg -> capture
              -> finalize (with optional archive).  During capture the user
              launches the app on the console and takes a screenshot; the
              script sends any requested marker and then pulls the capture.
  selftest    Offline self-test (delegates to harness_selftest.py).

All subcommands support --dry-run (validate arguments, print the plan, open no
socket and write no files).  Exit codes follow the helper conventions:
  0 success / gate pass (finalize/goldhen also 0 when --allow-pending and the
    only gate state is pending)
  2 failure or gate fail (evaluate exit 2 also returned on finalize)
  3 finalize/goldhen gate pending (unless --allow-pending)
  1 usage/validation error

No password is ever accepted on the command line: FTP auth is anonymous or a
named user whose password comes from an environment variable (default
PS4_FTP_PASS) via ps4_ftp.py.  Nothing here fabricates console pass markers:
evidence is only classified by device_run.py from files actually captured from
the console.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PYTHON = sys.executable or "python"

SCHEMA_PREFLIGHT = "dgps4.hw_preflight.v1"
SCHEMA_STAGE = "dgps4.hw_stage_pkg.v1"
SCHEMA_MARK = "dgps4.hw_marker.v1"
SCHEMA_CAPTURE = "dgps4.hw_capture.v1"
SCHEMA_FINALIZE = "dgps4.hw_finalize.v1"
SCHEMA_WORKFLOW = "dgps4.hw_goldhen.v1"
SCHEMA_SELFTEST = "dgps4.hw_selftest.v1"

DEFAULT_PORTS = "2121,9090,3232,744"
FIXED_ZIP_TIME = (1980, 1, 1, 0, 0, 0)
SHA256_RE = re.compile(r"\bsha256=([0-9a-fA-F]{64})\b")
OVERALL_RE = re.compile(r"\boverall=([A-Za-z]+)\b")
SAFE_RUN_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def validate_host(host: str) -> str:
    host = host.strip()
    if (
        not host
        or any(ch.isspace() for ch in host)
        or "://" in host
        or "/" in host
        or "\\" in host
    ):
        raise ValueError("host must be a bare IP address or hostname (no scheme, spaces, or path)")
    return host


def validate_port(port: int, name: str) -> int:
    if not 1 <= port <= 65535:
        raise ValueError(f"{name} must be between 1 and 65535")
    return port


def validate_run_id(run_id: str) -> str:
    if not run_id or not SAFE_RUN_ID_RE.match(run_id):
        raise ValueError("run-id must match [A-Za-z0-9._-]+")
    return run_id


def parse_ports(value: str) -> str:
    ports: list[str] = []
    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            port = int(part)
        except ValueError:
            raise ValueError(f"invalid port in --probe-ports: {part!r}")
        validate_port(port, "probe port")
        ports.append(str(port))
    if not ports:
        raise ValueError("--probe-ports must contain at least one port")
    return ",".join(ports)


def sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def helper_cmd(script: str, *args: object) -> list[str]:
    return [PYTHON, str(HERE / script)] + [str(a) for a in args]


def parse_json_text(text: str) -> Any | None:
    text = text.strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def tail_text(text: str, limit: int = 600) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[-limit:]


def run_command(argv: list[str], timeout: float | None = None) -> dict[str, Any]:
    started = time.monotonic()
    try:
        proc = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            stdin=subprocess.DEVNULL,
        )
        return {
            "argv": argv,
            "exit_code": proc.returncode,
            "duration_s": round(time.monotonic() - started, 2),
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "timed_out": False,
        }
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout or ""
        err = exc.stderr or ""
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        if isinstance(err, bytes):
            err = err.decode("utf-8", "replace")
        return {
            "argv": argv,
            "exit_code": None,
            "duration_s": round(time.monotonic() - started, 2),
            "stdout": out,
            "stderr": err,
            "timed_out": True,
        }
    except OSError as exc:
        return {
            "argv": argv,
            "exit_code": None,
            "duration_s": round(time.monotonic() - started, 2),
            "stdout": "",
            "stderr": str(exc),
            "timed_out": False,
            "launch_error": str(exc),
        }


def step_summary(proc: dict[str, Any]) -> dict[str, Any]:
    data = parse_json_text(proc.get("stdout", ""))
    out: dict[str, Any] = {
        "argv": proc.get("argv", []),
        "exit_code": proc.get("exit_code"),
        "duration_s": proc.get("duration_s"),
        "timed_out": proc.get("timed_out", False),
        "json": data,
        "stderr_tail": tail_text(proc.get("stderr", "")),
    }
    if proc.get("launch_error"):
        out["launch_error"] = proc["launch_error"]
    if data is None:
        out["stdout_tail"] = tail_text(proc.get("stdout", ""))
    return out


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def emit(data: dict[str, Any], as_json: bool, lines: list[str]) -> None:
    if as_json:
        print(json.dumps(data, indent=2))
    else:
        for line in lines:
            print(line)


def add_auth_args(parser: argparse.ArgumentParser) -> None:
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--anonymous", action="store_true", help="use anonymous FTP login")
    group.add_argument("--user", default="", help="FTP username (password via --password-env)")
    parser.add_argument(
        "--password-env",
        default="PS4_FTP_PASS",
        help="environment variable holding the FTP password (default PS4_FTP_PASS)",
    )


def auth_flags(args: argparse.Namespace) -> list[str]:
    if getattr(args, "anonymous", False):
        return ["--anonymous"]
    user = getattr(args, "user", "")
    if user:
        return ["--user", user, "--password-env", args.password_env]
    return []


# --------------------------------------------------------------------- preflight
def _preflight_plan(args: argparse.Namespace) -> list[dict[str, Any]]:
    host = validate_host(args.host)
    run_id = validate_run_id(args.run_id)
    ports = parse_ports(args.probe_ports)
    validate_port(args.loader_port, "loader-port")
    if args.timeout <= 0 or args.loader_timeout <= 0:
        raise ValueError("--timeout and --loader-timeout must be positive")
    run_dir = Path(args.run_dir)
    init_cmd = helper_cmd(
        "device_run.py",
        "init-run",
        run_dir,
        "--run-id",
        run_id,
        "--host",
        host,
        "--json",
        "--dry-run",
    )
    if args.full_startup:
        init_cmd.append("--full-startup")
    probe_cmd = helper_cmd(
        "ps4_probe.py",
        host,
        "--ports",
        ports,
        "--timeout",
        str(args.timeout),
        "--json",
        "--dry-run",
    )
    steps: list[dict[str, Any]] = [
        {"name": "init-run", "when": "run_record.json missing", "argv": init_cmd},
        {"name": "tcp-probe", "argv": probe_cmd},
    ]
    if not args.skip_loader_status:
        loader_cmd = helper_cmd(
            "ps4_payload.py",
            host,
            "--port",
            str(args.loader_port),
            "--mode",
            "http",
            "--status",
            "--timeout",
            str(args.loader_timeout),
            "--json",
            "--dry-run",
        )
        steps.append({"name": "loader-status", "argv": loader_cmd})
    return steps


def _run_preflight(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    host = validate_host(args.host)
    run_id = validate_run_id(args.run_id)
    ports = parse_ports(args.probe_ports)
    validate_port(args.loader_port, "loader-port")
    if args.timeout <= 0 or args.loader_timeout <= 0:
        raise ValueError("--timeout and --loader-timeout must be positive")
    run_dir = Path(args.run_dir)
    if args.dry_run:
        plan = {
            "dry_run": True,
            "execute": False,
            "step": "preflight",
            "host": host,
            "run_id": run_id,
            "run_dir": str(run_dir),
            "steps": _preflight_plan(args),
        }
        return 0, plan

    record_path = run_dir / "run_record.json"
    init_step: dict[str, Any]
    if record_path.is_file():
        try:
            existing_record = json.loads(record_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            summary = {
                "schema": SCHEMA_PREFLIGHT,
                "host": host,
                "run_id": run_id,
                "run_dir": str(run_dir),
                "utc": utc_now(),
                "ok": False,
                "error": f"existing run_record.json is unreadable: {exc}",
            }
            return 2, summary
        if not isinstance(existing_record, dict):
            summary = {
                "schema": SCHEMA_PREFLIGHT,
                "host": host,
                "run_id": run_id,
                "run_dir": str(run_dir),
                "utc": utc_now(),
                "ok": False,
                "error": "existing run_record.json is not a JSON object",
            }
            return 2, summary
        existing_id = str(existing_record.get("run_id", ""))
        existing_host = str(existing_record.get("host", ""))
        existing_full = bool(existing_record.get("full_startup", False))
        if existing_id and existing_id != run_id:
            summary = {
                "schema": SCHEMA_PREFLIGHT,
                "host": host,
                "run_id": run_id,
                "run_dir": str(run_dir),
                "utc": utc_now(),
                "ok": False,
                "error": f"run-dir belongs to run_id {existing_id!r}, not {run_id!r}",
            }
            return 2, summary
        if existing_host and existing_host != host:
            summary = {
                "schema": SCHEMA_PREFLIGHT,
                "host": host,
                "run_id": run_id,
                "run_dir": str(run_dir),
                "utc": utc_now(),
                "ok": False,
                "error": f"run-dir host is {existing_host!r}, not {host!r}",
            }
            return 2, summary
        if existing_full != bool(args.full_startup):
            summary = {
                "schema": SCHEMA_PREFLIGHT,
                "host": host,
                "run_id": run_id,
                "run_dir": str(run_dir),
                "utc": utc_now(),
                "ok": False,
                "error": (
                    "run-dir startup profile is "
                    f"{'full-startup' if existing_full else 'skeleton'}; "
                    f"requested {'full-startup' if args.full_startup else 'skeleton'}"
                ),
            }
            return 2, summary
        init_step = {
            "status": "existing",
            "run_record": str(record_path),
            "run_id": existing_id,
            "host": existing_host,
        }
    else:
        init_cmd = helper_cmd(
            "device_run.py",
            "init-run",
            run_dir,
            "--run-id",
            run_id,
            "--host",
            host,
            "--json",
        )
        if args.full_startup:
            init_cmd.append("--full-startup")
        proc = run_command(init_cmd, timeout=60)
        init_step = step_summary(proc)
        if proc["exit_code"] != 0 or not record_path.is_file():
            summary = {
                "schema": SCHEMA_PREFLIGHT,
                "host": host,
                "run_id": run_id,
                "run_dir": str(run_dir),
                "utc": utc_now(),
                "ok": False,
                "error": "device_run.py init-run failed",
                "init_run": init_step,
            }
            return 2, summary
        init_step["status"] = "created"

    preflight_dir = run_dir / "preflight"
    preflight_dir.mkdir(parents=True, exist_ok=True)
    probe_cmd = helper_cmd(
        "ps4_probe.py",
        host,
        "--ports",
        ports,
        "--timeout",
        str(args.timeout),
        "--json",
    )
    probe_proc = run_command(probe_cmd, timeout=max(30.0, args.timeout * len(ports.split(",")) + 10))
    probe_json = parse_json_text(probe_proc.get("stdout", ""))
    if probe_json is not None:
        write_json(preflight_dir / "probe.json", probe_json)
    else:
        (preflight_dir / "probe.stdout.txt").write_text(probe_proc.get("stdout", ""), encoding="utf-8")
        if probe_proc.get("stderr"):
            (preflight_dir / "probe.stderr.txt").write_text(probe_proc["stderr"], encoding="utf-8")
    reachable: list[int] = []
    if isinstance(probe_json, dict):
        for port_entry in probe_json.get("ports", []):
            if isinstance(port_entry, dict) and port_entry.get("state") == "open":
                try:
                    reachable.append(int(port_entry.get("port")))
                except (TypeError, ValueError):
                    pass

    loader_step: dict[str, Any] = {"skipped": True}
    if not args.skip_loader_status:
        loader_cmd = helper_cmd(
            "ps4_payload.py",
            host,
            "--port",
            str(args.loader_port),
            "--mode",
            "http",
            "--status",
            "--timeout",
            str(args.loader_timeout),
            "--json",
        )
        loader_proc = run_command(loader_cmd, timeout=args.loader_timeout + 20)
        loader_step = step_summary(loader_proc)
        loader_step["skipped"] = False
        loader_json = loader_step.get("json")
        if loader_json is not None:
            write_json(preflight_dir / "loader_status.json", loader_json)
        elif loader_proc.get("stdout"):
            (preflight_dir / "loader_status.stdout.txt").write_text(
                loader_proc["stdout"], encoding="utf-8"
            )
        loader_step["ok"] = loader_proc["exit_code"] == 0

    summary: dict[str, Any] = {
        "schema": SCHEMA_PREFLIGHT,
        "host": host,
        "run_id": run_id,
        "run_dir": str(run_dir),
        "utc": utc_now(),
        "init_run": init_step,
        "probe": {
            "exit_code": probe_proc["exit_code"],
            "timed_out": probe_proc["timed_out"],
            "duration_s": probe_proc["duration_s"],
            "reachable_ports": reachable,
            "ports": probe_json.get("ports", []) if isinstance(probe_json, dict) else [],
            "stderr_tail": tail_text(probe_proc.get("stderr", "")),
        },
        "loader_status": loader_step,
        "ok": bool(reachable),
    }
    write_json(preflight_dir / "preflight.json", summary)
    return (0 if reachable else 2), summary


def cmd_preflight(args: argparse.Namespace) -> int:
    try:
        code, summary = _run_preflight(args)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    lines = []
    if summary.get("dry_run"):
        lines.append(f"DRY-RUN: preflight {summary['host']} run_id={summary['run_id']}")
        for step in summary["steps"]:
            lines.append(f"  {step['name']}: {' '.join(step['argv'])}")
    else:
        reachable = summary.get("probe", {}).get("reachable_ports", [])
        lines.append(
            f"PREFLIGHT {summary.get('host')} ok={summary.get('ok')} reachable_ports={reachable}"
        )
        if summary.get("error"):
            lines.append(f"ERROR: {summary['error']}")
        loader = summary.get("loader_status", {})
        if not loader.get("skipped"):
            lines.append(f"LOADER_STATUS exit={loader.get('exit_code')} ok={loader.get('ok')}")
        lines.append(f"RUN_DIR {summary.get('run_dir')}")
    emit(summary, args.json, lines)
    return code


# --------------------------------------------------------------------- stage-pkg
def _stage_plan(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    host = validate_host(args.host)
    validate_port(args.ftp_port, "ftp-port")
    if args.timeout <= 0:
        raise ValueError("--timeout must be positive")
    remote = args.remote_path
    if not remote.startswith("/") or remote.endswith("/") or "\n" in remote or "\r" in remote:
        raise ValueError("--remote-path must be an absolute file path (no trailing slash)")
    local = Path(args.pkg)
    if not local.is_file():
        raise ValueError(f"local package not found: {local}")
    size = local.stat().st_size
    if size == 0:
        raise ValueError(f"refusing to upload empty package: {local}")
    digest = sha256_file(local)
    cmd = helper_cmd(
        "ps4_ftp.py",
        "put",
        host,
        local.resolve(),
        remote,
        "--port",
        str(args.ftp_port),
        "--timeout",
        str(args.timeout),
        "--makedirs",
        "--json",
    ) + auth_flags(args)
    base = {
        "host": host,
        "pkg": str(local.resolve()),
        "remote": remote,
        "bytes": size,
        "sha256": digest,
        "ftp_port": args.ftp_port,
    }
    if args.dry_run:
        plan = {
            "dry_run": True,
            "execute": False,
            "step": "stage-pkg",
            **base,
            "steps": [{"name": "ftp-put", "argv": cmd + ["--dry-run"]}],
        }
        return 0, plan
    proc = run_command(cmd, timeout=args.timeout + 3600)
    step = step_summary(proc)
    ok = proc["exit_code"] == 0
    summary: dict[str, Any] = {
        "schema": SCHEMA_STAGE,
        "utc": utc_now(),
        "ok": ok,
        **base,
        "ftp_put": step,
    }
    if ok and args.run_dir:
        run_dir = Path(args.run_dir)
        if not (run_dir / "run_record.json").is_file():
            summary["ok"] = False
            summary["error"] = "run-dir is not initialized (run preflight first)"
            return 2, summary
        write_json(run_dir / "staging" / "stage_pkg.json", summary)
        summary["staging_record"] = str(run_dir / "staging" / "stage_pkg.json")
    if not ok:
        summary["error"] = "ps4_ftp.py put failed"
    return (0 if ok else 2), summary


def cmd_stage_pkg(args: argparse.Namespace) -> int:
    try:
        code, summary = _stage_plan(args)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    lines = []
    if summary.get("dry_run"):
        lines.append(
            f"DRY-RUN: stage-pkg {summary['host']} {summary['pkg']} ({summary['bytes']} bytes, "
            f"sha256={summary['sha256']}) -> {summary['remote']}"
        )
        for step in summary["steps"]:
            lines.append(f"  {step['name']}: {' '.join(step['argv'])}")
    else:
        lines.append(
            f"STAGE_PKG ok={summary.get('ok')} host={summary.get('host')} remote={summary.get('remote')} "
            f"bytes={summary.get('bytes')} sha256={summary.get('sha256')}"
        )
        if summary.get("staging_record"):
            lines.append(f"STAGING_RECORD {summary['staging_record']}")
        if summary.get("error"):
            lines.append(f"ERROR: {summary['error']}")
    emit(summary, args.json, lines)
    return code


# ------------------------------------------------------------------------- mark
def _send_marker(
    host: str,
    port: int,
    timeout: float,
    text: str,
    notify_type: int,
    run_dir: Path | None = None,
    dry_run: bool = False,
) -> tuple[int, dict[str, Any]]:
    host = validate_host(host)
    validate_port(port, "ps4debug-port")
    if timeout <= 0:
        raise ValueError("--timeout must be positive")
    if not text:
        raise ValueError("--text must not be empty")
    if len(text.encode("utf-8")) > 1024:
        raise ValueError("marker text must be <= 1024 UTF-8 bytes")
    cmd = helper_cmd(
        "ps4debug_probe.py",
        host,
        "--port",
        str(port),
        "--timeout",
        str(timeout),
        "--notify",
        text,
        "--notify-type",
        str(notify_type),
        "--json",
    )
    if dry_run:
        plan = {
            "schema": SCHEMA_MARK,
            "dry_run": True,
            "execute": False,
            "step": "mark",
            "host": host,
            "port": port,
            "text": text,
            "notify_type": notify_type,
            "steps": [{"name": "ps4debug-notify", "argv": cmd + ["--dry-run"]}],
        }
        return 0, plan
    proc = run_command(cmd, timeout=timeout + 20)
    step = step_summary(proc)
    ok = proc["exit_code"] == 0
    summary: dict[str, Any] = {
        "schema": SCHEMA_MARK,
        "utc": utc_now(),
        "host": host,
        "port": port,
        "text": text,
        "notify_type": notify_type,
        "ok": ok,
        "ps4debug": step,
    }
    if not ok:
        summary["error"] = "ps4debug probe/notify failed"
    if run_dir is not None:
        if not run_dir.is_dir():
            summary["ok"] = False
            summary["error"] = f"run-dir does not exist: {run_dir}"
            return 2, summary
        record = {
            "utc": summary["utc"],
            "host": host,
            "port": port,
            "text": text,
            "notify_type": notify_type,
            "ok": ok,
            "result": step.get("json"),
            "exit_code": proc["exit_code"],
        }
        markers_file = run_dir / "markers.jsonl"
        with markers_file.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True) + "\n")
        summary["markers_file"] = str(markers_file)
    return (0 if ok else 2), summary


def cmd_mark(args: argparse.Namespace) -> int:
    try:
        run_dir = Path(args.run_dir) if args.run_dir else None
        code, summary = _send_marker(
            args.host,
            args.port,
            args.timeout,
            args.text,
            args.notify_type,
            run_dir=run_dir,
            dry_run=args.dry_run,
        )
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    lines = []
    if summary.get("dry_run"):
        lines.append(f"DRY-RUN: mark {summary['host']}:{summary['port']} text={summary['text']!r}")
        for step in summary["steps"]:
            lines.append(f"  {step['name']}: {' '.join(step['argv'])}")
    else:
        lines.append(
            f"MARK ok={summary.get('ok')} host={summary.get('host')} port={summary.get('port')} "
            f"text={summary.get('text')!r}"
        )
        if summary.get("markers_file"):
            lines.append(f"MARKERS_FILE {summary['markers_file']}")
    emit(summary, args.json, lines)
    return code


# ---------------------------------------------------------------------- capture
def add_capture_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--klog-port", type=int, default=3232, help="GoldHEN Klog TCP port (default 3232)")
    parser.add_argument("--seconds", type=float, default=90.0, help="Klog capture duration in seconds (default 90)")
    parser.add_argument("--idle-timeout", type=float, default=0.0, help="stop after N idle seconds (0 disabled)")
    parser.add_argument("--max-bytes", type=int, default=0, help="stop after N Klog bytes (0 unlimited)")
    parser.add_argument("--connect-timeout", type=float, default=5.0, help="Klog connect timeout (default 5s)")
    parser.add_argument("--skip-klog", action="store_true", help="do not capture Klog")
    parser.add_argument(
        "--media",
        choices=("none", "photo", "video", "any"),
        default="photo",
        help="pull newest FTP capture kind after Klog (default photo)",
    )
    parser.add_argument("--ftp-port", type=int, default=2121, help="GoldHEN FTP port (default 2121)")
    parser.add_argument("--ftp-timeout", type=float, default=10.0, help="FTP socket timeout (default 10s)")
    parser.add_argument("--root", default="/user/av_contents", help="FTP capture root (default /user/av_contents)")
    parser.add_argument("--canonical-name", default="", help="rename pulled capture to this basename in captures/")
    parser.add_argument("--notify-marker", default="", help="optional ps4debug notification text sent during capture")
    parser.add_argument("--notify-type", type=int, default=222, help="ps4debug notification type (default 222)")
    parser.add_argument("--ps4debug-port", type=int, default=744, help="ps4debug TCP port (default 744)")
    parser.add_argument("--ps4debug-timeout", type=float, default=5.0, help="ps4debug timeout (default 5s)")
    add_auth_args(parser)


def build_capture_plan(args: argparse.Namespace, host: str, run_dir: Path, run_id: str) -> dict[str, Any]:
    validate_port(args.klog_port, "klog-port")
    validate_port(args.ftp_port, "ftp-port")
    validate_port(args.ps4debug_port, "ps4debug-port")
    validate_run_id(run_id)
    if args.seconds < 0 or args.idle_timeout < 0 or args.max_bytes < 0 or args.connect_timeout <= 0:
        raise ValueError("capture timings must be non-negative (connect-timeout positive)")
    if args.ftp_timeout <= 0 or args.ps4debug_timeout <= 0:
        raise ValueError("FTP/ps4debug timeouts must be positive")
    if not args.skip_klog and args.seconds == 0 and args.idle_timeout == 0 and args.max_bytes == 0:
        raise ValueError("bounded capture required: set --seconds, --idle-timeout, or --max-bytes")
    if args.canonical_name:
        if args.media == "none":
            raise ValueError("--canonical-name requires --media other than none")
        if "/" in args.canonical_name or "\\" in args.canonical_name or args.canonical_name in (".", ".."):
            raise ValueError("--canonical-name must be a plain basename (no path separators)")
    steps: list[dict[str, Any]] = []
    if not args.skip_klog:
        kcmd = helper_cmd(
            "ps4_log_capture.py",
            host,
            "--port",
            str(args.klog_port),
            "--out",
            run_dir / "logs" / "klog.log",
            "--seconds",
            str(args.seconds),
            "--idle-timeout",
            str(args.idle_timeout),
            "--max-bytes",
            str(args.max_bytes),
            "--connect-timeout",
            str(args.connect_timeout),
            "--json",
            "--dry-run",
        )
        steps.append({"name": "klog-capture", "argv": kcmd})
    if args.notify_marker:
        ncmd = helper_cmd(
            "ps4debug_probe.py",
            host,
            "--port",
            str(args.ps4debug_port),
            "--timeout",
            str(args.ps4debug_timeout),
            "--notify",
            args.notify_marker,
            "--notify-type",
            str(args.notify_type),
            "--json",
            "--dry-run",
        )
        steps.append({"name": "notify-marker", "argv": ncmd})
    if args.media != "none":
        mcmd = helper_cmd(
            "ps4_ftp.py",
            "pull-latest",
            host,
            "--port",
            str(args.ftp_port),
            "--timeout",
            str(args.ftp_timeout),
            "--dest",
            run_dir / "captures",
            "--kind",
            args.media,
            "--root",
            args.root,
            "--json",
            "--dry-run",
        ) + auth_flags(args)
        steps.append({"name": "pull-latest-media", "argv": mcmd})
    return {
        "dry_run": True,
        "execute": False,
        "step": "capture",
        "host": host,
        "run_id": run_id,
        "run_dir": str(run_dir),
        "steps": steps,
    }


def _capture_wait_timeout(args: argparse.Namespace) -> float | None:
    if args.seconds > 0:
        return args.seconds + args.connect_timeout + 30
    if args.idle_timeout > 0:
        return args.idle_timeout + 60
    if args.max_bytes > 0:
        return 600
    return None


def _start_klog(args: argparse.Namespace, host: str, run_dir: Path) -> subprocess.Popen[str]:
    cmd = helper_cmd(
        "ps4_log_capture.py",
        host,
        "--port",
        str(args.klog_port),
        "--out",
        run_dir / "logs" / "klog.log",
        "--seconds",
        str(args.seconds),
        "--idle-timeout",
        str(args.idle_timeout),
        "--max-bytes",
        str(args.max_bytes),
        "--connect-timeout",
        str(args.connect_timeout),
        "--json",
    )
    return subprocess.Popen(
        cmd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def _finish_klog(
    proc: subprocess.Popen[str], args: argparse.Namespace, started: float
) -> dict[str, Any]:
    wait_timeout = _capture_wait_timeout(args)
    timed_out = False
    try:
        stdout, stderr = proc.communicate(timeout=wait_timeout)
        exit_code: int | None = proc.returncode
    except subprocess.TimeoutExpired:
        timed_out = True
        proc.kill()
        stdout, stderr = proc.communicate()
        exit_code = None
    data = parse_json_text(stdout)
    return {
        "skipped": False,
        "argv": [
            "ps4_log_capture.py",
            args.host,
            "--port",
            str(args.klog_port),
            "--out",
            str(Path(args.run_dir) / "logs" / "klog.log"),
            "--seconds",
            str(args.seconds),
            "--idle-timeout",
            str(args.idle_timeout),
            "--max-bytes",
            str(args.max_bytes),
        ],
        "exit_code": exit_code,
        "timed_out": timed_out,
        "duration_s": round(time.monotonic() - started, 2),
        "json": data,
        "stdout_tail": tail_text(stdout) if data is None else "",
        "stderr_tail": tail_text(stderr),
        "ok": (exit_code == 0) and not timed_out,
    }


def _run_capture(args: argparse.Namespace, host: str, run_dir: Path, run_id: str) -> tuple[int, dict[str, Any]]:
    if args.dry_run:
        return 0, build_capture_plan(args, host, run_dir, run_id)
    if not (run_dir / "run_record.json").is_file():
        return 2, {
            "schema": SCHEMA_CAPTURE,
            "dry_run": False,
            "ok": False,
            "host": host,
            "run_id": run_id,
            "run_dir": str(run_dir),
            "error": "run-dir is not initialized (run preflight first)",
        }
    (run_dir / "logs").mkdir(parents=True, exist_ok=True)
    (run_dir / "captures").mkdir(parents=True, exist_ok=True)

    klog_proc: subprocess.Popen[str] | None = None
    klog_started = time.monotonic()
    klog_launch_error = ""
    if not args.skip_klog:
        try:
            klog_proc = _start_klog(args, host, run_dir)
        except OSError as exc:
            klog_launch_error = str(exc)

    notify_summary: dict[str, Any] = {"skipped": True}
    if args.notify_marker:
        _code, notify_summary = _send_marker(
            host,
            args.ps4debug_port,
            args.ps4debug_timeout,
            args.notify_marker,
            args.notify_type,
            run_dir=run_dir,
            dry_run=False,
        )
        notify_summary["skipped"] = False

    if args.skip_klog:
        klog_summary: dict[str, Any] = {"skipped": True, "ok": True}
    elif klog_launch_error:
        klog_summary = {
            "skipped": False,
            "ok": False,
            "exit_code": None,
            "timed_out": False,
            "duration_s": 0.0,
            "json": None,
            "stderr_tail": klog_launch_error,
        }
    else:
        assert klog_proc is not None
        klog_summary = _finish_klog(klog_proc, args, klog_started)

    media_summary: dict[str, Any] = {"skipped": True, "ok": True}
    if args.media != "none":
        mcmd = helper_cmd(
            "ps4_ftp.py",
            "pull-latest",
            host,
            "--port",
            str(args.ftp_port),
            "--timeout",
            str(args.ftp_timeout),
            "--dest",
            run_dir / "captures",
            "--kind",
            args.media,
            "--root",
            args.root,
            "--json",
        ) + auth_flags(args)
        proc = run_command(mcmd, timeout=args.ftp_timeout + 180)
        step = step_summary(proc)
        found = proc["exit_code"] == 0 and isinstance(step.get("json"), dict)
        no_capture = proc["exit_code"] == 3
        media_summary = {
            "skipped": False,
            "requested_kind": args.media,
            "root": args.root,
            "found": found,
            "no_capture": no_capture,
            "ok": bool(found or no_capture),
            "exit_code": proc["exit_code"],
            "timed_out": proc["timed_out"],
            "duration_s": proc["duration_s"],
            "json": step.get("json"),
            "stdout_tail": step.get("stdout_tail", ""),
            "stderr_tail": step.get("stderr_tail", ""),
        }
        if found and args.canonical_name:
            local_name = step["json"].get("local")
            if local_name:
                source = Path(local_name)
                target = run_dir / "captures" / args.canonical_name
                try:
                    if source.resolve() != target.resolve():
                        source.replace(target)
                    media_summary["canonical_path"] = str(target)
                    media_summary["canonical_name"] = args.canonical_name
                    media_summary["json"]["local"] = str(target)
                except OSError as exc:
                    media_summary["ok"] = False
                    media_summary["canonical_error"] = str(exc)

    klog_ok = bool(klog_summary.get("ok", False))
    media_ok = bool(media_summary.get("ok", False))
    notify_ok = bool(notify_summary.get("skipped", True)) or bool(notify_summary.get("ok", False))
    ok = klog_ok and media_ok and notify_ok
    summary: dict[str, Any] = {
        "schema": SCHEMA_CAPTURE,
        "utc": utc_now(),
        "host": host,
        "run_id": run_id,
        "run_dir": str(run_dir),
        "ok": ok,
        "klog": klog_summary,
        "media": media_summary,
        "notify": notify_summary,
    }
    if not klog_ok:
        summary["error"] = "Klog capture failed"
    elif not media_ok:
        summary["error"] = "media pull failed"
    elif not notify_ok:
        summary["error"] = "notify marker failed"
    write_json(run_dir / "capture_summary.json", summary)
    return (0 if ok else 2), summary


def cmd_capture(args: argparse.Namespace) -> int:
    try:
        host = validate_host(args.host)
        run_dir = Path(args.run_dir)
        run_id = validate_run_id(args.run_id)
        # Validate capture arguments for both dry-run and live execution.
        build_capture_plan(args, host, run_dir, run_id)
        code, summary = _run_capture(args, host, run_dir, run_id)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    lines = []
    if summary.get("dry_run"):
        lines.append(f"DRY-RUN: capture {summary['host']} run_id={summary['run_id']} run_dir={summary['run_dir']}")
        for step in summary["steps"]:
            lines.append(f"  {step['name']}: {' '.join(step['argv'])}")
    else:
        lines.append(
            f"CAPTURE ok={summary.get('ok')} host={summary.get('host')} "
            f"klog_ok={summary.get('klog', {}).get('ok')} media_ok={summary.get('media', {}).get('ok')}"
        )
        if not summary.get("ok"):
            lines.append(f"ERROR: {summary.get('error', 'capture failed')}")
    emit(summary, args.json, lines)
    return code


# --------------------------------------------------------------------- finalize
def deterministic_zip(src_dir: Path, out_zip: Path) -> dict[str, Any]:
    """Create a reproducible zip of all regular files under src_dir.

    Entries are sorted by POSIX relative path and carry fixed metadata
    (1980-01-01 00:00:00, mode 0644, no extra fields, deflate level 9).
    """
    src = src_dir.resolve()
    out = out_zip.resolve()
    if src == out or src in out.parents:
        raise ValueError("archive path must be outside the run directory")
    files = sorted(
        (p for p in src.rglob("*") if p.is_file() and p.resolve() != out),
        key=lambda p: p.relative_to(src).as_posix(),
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    try:
        with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for path in files:
                rel = path.relative_to(src).as_posix()
                info = zipfile.ZipInfo(filename=rel, date_time=FIXED_ZIP_TIME)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 3
                info.external_attr = (0o100644 & 0xFFFF) << 16
                info.flag_bits = 0
                data = path.read_bytes()
                zf.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        os.replace(tmp, out)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
    return {
        "path": str(out),
        "bytes": out.stat().st_size,
        "sha256": sha256_file(out),
        "entries": len(files),
    }


def _finalize_plan(run_dir: Path, run_id: str, note: str, archive: Path | None) -> list[dict[str, Any]]:
    steps: list[dict[str, Any]] = [
        {
            "name": "evidence-manifest",
            "argv": helper_cmd(
                "evidence_manifest.py",
                run_dir,
                "--run-id",
                run_id,
                *(["--note", note] if note else []),
            ),
        },
        {
            "name": "evidence-verify",
            "argv": helper_cmd("evidence_manifest.py", run_dir, "--verify", "--json"),
        },
        {
            "name": "evaluate",
            "argv": helper_cmd(
                "device_run.py", "evaluate", run_dir, "--require-manifest", "--json"
            ),
        },
        {
            "name": "signoff",
            "argv": helper_cmd("device_run.py", "signoff", run_dir, "--out", run_dir / "signoff.md"),
        },
    ]
    if archive is not None:
        steps.append({"name": "archive", "path": str(archive), "method": "deterministic-zip"})
    return steps


def _run_finalize(
    run_dir: Path,
    run_id: str,
    note: str = "",
    archive: Path | None = None,
    allow_pending: bool = False,
    strict_frames: bool = False,
    dry_run: bool = False,
) -> tuple[int, dict[str, Any]]:
    validate_run_id(run_id)
    if archive is not None:
        if run_dir.resolve() == archive.resolve() or run_dir.resolve() in archive.resolve().parents:
            raise ValueError("archive path must be outside the run directory")
    if dry_run:
        return 0, {
            "dry_run": True,
            "execute": False,
            "step": "finalize",
            "run_dir": str(run_dir),
            "run_id": run_id,
            "steps": _finalize_plan(run_dir, run_id, note, archive),
        }
    if not (run_dir / "run_record.json").is_file():
        return 2, {
            "schema": SCHEMA_FINALIZE,
            "dry_run": False,
            "ok": False,
            "run_dir": str(run_dir),
            "run_id": run_id,
            "error": "run-dir is not initialized (run_record.json missing)",
        }

    manifest_cmd = helper_cmd(
        "evidence_manifest.py",
        run_dir,
        "--run-id",
        run_id,
        *(["--note", note] if note else []),
    )
    manifest_proc = run_command(manifest_cmd, timeout=180)
    manifest_match = SHA256_RE.search(manifest_proc.get("stdout", ""))
    manifest_summary: dict[str, Any] = {
        "exit_code": manifest_proc["exit_code"],
        "sha256": manifest_match.group(1).lower() if manifest_match else "",
        "stdout_tail": tail_text(manifest_proc.get("stdout", "")),
        "stderr_tail": tail_text(manifest_proc.get("stderr", "")),
    }
    if manifest_proc["exit_code"] != 0 or not (run_dir / "evidence_manifest.json").is_file():
        summary = {
            "schema": SCHEMA_FINALIZE,
            "utc": utc_now(),
            "run_dir": str(run_dir),
            "run_id": run_id,
            "ok": False,
            "error": "evidence_manifest.py failed",
            "manifest": manifest_summary,
        }
        return 2, summary

    verify_cmd = helper_cmd("evidence_manifest.py", run_dir, "--verify", "--json")
    verify_proc = run_command(verify_cmd, timeout=180)
    verify_json = parse_json_text(verify_proc.get("stdout", ""))
    verify_ok = (
        verify_proc["exit_code"] == 0
        and isinstance(verify_json, dict)
        and verify_json.get("ok") is True
    )
    verify_summary = {
        "exit_code": verify_proc["exit_code"],
        "ok": verify_ok,
        "json": verify_json,
        "stderr_tail": tail_text(verify_proc.get("stderr", "")),
    }
    if not verify_ok:
        summary = {
            "schema": SCHEMA_FINALIZE,
            "utc": utc_now(),
            "run_dir": str(run_dir),
            "run_id": run_id,
            "ok": False,
            "error": "evidence manifest verification failed",
            "manifest": manifest_summary,
            "verify": verify_summary,
        }
        return 2, summary

    eval_cmd = helper_cmd(
        "device_run.py", "evaluate", run_dir, "--require-manifest", "--json"
    )
    if strict_frames:
        eval_cmd.append("--strict-frames")
    eval_proc = run_command(eval_cmd, timeout=180)
    eval_json = parse_json_text(eval_proc.get("stdout", ""))
    if not isinstance(eval_json, dict):
        summary = {
            "schema": SCHEMA_FINALIZE,
            "utc": utc_now(),
            "run_dir": str(run_dir),
            "run_id": run_id,
            "ok": False,
            "error": "device_run.py evaluate did not return JSON",
            "manifest": manifest_summary,
            "verify": verify_summary,
            "evaluate": {
                "exit_code": eval_proc["exit_code"],
                "stdout_tail": tail_text(eval_proc.get("stdout", "")),
                "stderr_tail": tail_text(eval_proc.get("stderr", "")),
            },
        }
        return 2, summary
    gate_exit = eval_proc["exit_code"]
    if gate_exit not in (0, 2, 3):
        summary = {
            "schema": SCHEMA_FINALIZE,
            "utc": utc_now(),
            "run_dir": str(run_dir),
            "run_id": run_id,
            "ok": False,
            "error": f"unexpected evaluate exit code: {gate_exit}",
            "manifest": manifest_summary,
            "verify": verify_summary,
        }
        return 2, summary

    signoff_path = run_dir / "signoff.md"
    signoff_cmd = helper_cmd("device_run.py", "signoff", run_dir, "--out", signoff_path)
    signoff_proc = run_command(signoff_cmd, timeout=120)
    overall_match = OVERALL_RE.search(signoff_proc.get("stdout", ""))
    signoff_summary = {
        "exit_code": signoff_proc["exit_code"],
        "path": str(signoff_path),
        "overall": overall_match.group(1) if overall_match else "",
        "stderr_tail": tail_text(signoff_proc.get("stderr", "")),
    }

    archive_summary: dict[str, Any] = {"enabled": False}
    if archive is not None:
        archive_summary = {"enabled": True}
        archive_summary.update(deterministic_zip(run_dir, archive))

    ok = signoff_proc["exit_code"] == 0 and signoff_path.is_file()
    summary = {
        "schema": SCHEMA_FINALIZE,
        "utc": utc_now(),
        "run_dir": str(run_dir),
        "run_id": run_id,
        "ok": ok,
        "overall": eval_json.get("overall", ""),
        "summary": eval_json.get("summary", {}),
        "gate_exit": gate_exit,
        "manifest": manifest_summary,
        "verify": verify_summary,
        "evaluate": {
            "exit_code": gate_exit,
            "overall": eval_json.get("overall", ""),
            "summary": eval_json.get("summary", {}),
            "manifest": eval_json.get("manifest", {}),
            "subsystems": {
                name: {"status": info.get("status"), "reasons": info.get("reasons", [])}
                for name, info in (eval_json.get("subsystems") or {}).items()
                if isinstance(info, dict)
            },
        },
        "signoff": signoff_summary,
        "archive": archive_summary,
    }
    if not ok:
        summary["error"] = "device_run.py signoff failed"
        return 2, summary
    if allow_pending and gate_exit == 3:
        return 0, summary
    return gate_exit, summary


def cmd_finalize(args: argparse.Namespace) -> int:
    try:
        code, summary = _run_finalize(
            Path(args.run_dir),
            args.run_id,
            note=args.note,
            archive=Path(args.archive) if args.archive else None,
            allow_pending=args.allow_pending,
            strict_frames=args.strict_frames,
            dry_run=args.dry_run,
        )
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    lines = []
    if summary.get("dry_run"):
        lines.append(f"DRY-RUN: finalize {summary['run_dir']} run_id={summary['run_id']}")
        for step in summary["steps"]:
            if "argv" in step:
                lines.append(f"  {step['name']}: {' '.join(step['argv'])}")
            else:
                lines.append(f"  {step['name']}: {step.get('method', '')} -> {step.get('path', '')}")
    else:
        lines.append(
            f"FINALIZE ok={summary.get('ok')} overall={summary.get('overall')} "
            f"gate_exit={summary.get('gate_exit')}"
        )
        if summary.get("error"):
            lines.append(f"ERROR: {summary['error']}")
        archive = summary.get("archive", {})
        if archive.get("enabled"):
            lines.append(
                f"ARCHIVE {archive.get('path')} entries={archive.get('entries')} "
                f"bytes={archive.get('bytes')} sha256={archive.get('sha256')}"
            )
    emit(summary, args.json, lines)
    return code


# ---------------------------------------------------------------------- goldhen
def _goldhen_plan(args: argparse.Namespace) -> dict[str, Any]:
    host = validate_host(args.host)
    run_id = validate_run_id(args.run_id)
    run_dir = Path(args.run_dir)
    steps: list[dict[str, Any]] = []
    try:
        pre_steps = _preflight_plan(args)
    except ValueError as exc:
        raise ValueError(f"preflight: {exc}")
    steps.extend({"phase": "preflight", **step} for step in pre_steps)
    if args.pkg:
        remote = args.remote_path or f"/data/pkg/{Path(args.pkg).name}"
        stage_args = argparse.Namespace(
            host=host,
            pkg=args.pkg,
            remote_path=remote,
            ftp_port=args.ftp_port,
            timeout=args.ftp_timeout,
            run_dir=str(run_dir),
            anonymous=args.anonymous,
            user=args.user,
            password_env=args.password_env,
            dry_run=True,
        )
        _code, stage_plan = _stage_plan(stage_args)
        steps.extend({"phase": "stage-pkg", **step} for step in stage_plan["steps"])
    capture_plan = build_capture_plan(args, host, run_dir, run_id)
    steps.extend({"phase": "capture", **step} for step in capture_plan["steps"])
    archive = Path(args.archive) if args.archive else None
    final_steps = _finalize_plan(run_dir, run_id, args.note, archive)
    steps.extend({"phase": "finalize", **step} for step in final_steps)
    return {
        "dry_run": True,
        "execute": False,
        "step": "goldhen",
        "host": host,
        "run_id": run_id,
        "run_dir": str(run_dir),
        "steps": steps,
    }


def cmd_goldhen(args: argparse.Namespace) -> int:
    try:
        if args.remote_path and not args.pkg:
            raise ValueError("--remote-path requires --pkg")
        if args.pkg:
            if not args.remote_path:
                args.remote_path = f"/data/pkg/{Path(args.pkg).name}"
        if args.dry_run:
            plan = _goldhen_plan(args)
            emit(
                plan,
                args.json,
                [f"DRY-RUN: goldhen {plan['host']} run_id={plan['run_id']}"]
                + [
                    f"  [{s.get('phase')}] {s['name']}: "
                    + (" ".join(s["argv"]) if "argv" in s else f"{s.get('method')} -> {s.get('path')}")
                    for s in plan["steps"]
                ],
            )
            return 0
        host = validate_host(args.host)
        run_id = validate_run_id(args.run_id)
        run_dir = Path(args.run_dir)
        # Dry-run-incompatible validations early.
        build_capture_plan(args, host, run_dir, run_id)
        archive = Path(args.archive) if args.archive else None
        if archive is not None and (
            run_dir.resolve() == archive.resolve() or run_dir.resolve() in archive.resolve().parents
        ):
            raise ValueError("archive path must be outside the run directory")
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    def workflow_summary(**parts: Any) -> dict[str, Any]:
        base = {
            "schema": SCHEMA_WORKFLOW,
            "utc": utc_now(),
            "host": host,
            "run_id": run_id,
            "run_dir": str(run_dir),
            "ok": False,
        }
        base.update(parts)
        return base

    pre_code, pre_summary = _run_preflight(args)
    if pre_code != 0:
        summary = workflow_summary(
            error="preflight failed (no console services reachable or init-run failed)",
            preflight=pre_summary,
        )
        emit(summary, args.json, [f"GOLDHEN ok=False step=preflight", f"ERROR: {summary['error']}"])
        return 2

    stage_summary: dict[str, Any] = {"skipped": True}
    if args.pkg:
        stage_code, stage_summary = _stage_plan(args)
        if stage_code != 0:
            summary = workflow_summary(
                error="stage-pkg failed",
                preflight=pre_summary,
                stage=stage_summary,
            )
            emit(summary, args.json, ["GOLDHEN ok=False step=stage-pkg", "ERROR: stage-pkg failed"])
            return 2

    print(
        f"Capture window starting ({'Klog disabled' if args.skip_klog else f'up to {args.seconds:g}s Klog'}); "
        "launch the app on the console and take a screenshot now.",
        file=sys.stderr,
        flush=True,
    )
    cap_code, cap_summary = _run_capture(args, host, run_dir, run_id)
    if cap_code != 0:
        summary = workflow_summary(
            error="capture failed",
            preflight=pre_summary,
            stage=stage_summary,
            capture=cap_summary,
        )
        emit(summary, args.json, ["GOLDHEN ok=False step=capture", f"ERROR: {summary.get('error')}"])
        return 2

    fin_code, fin_summary = _run_finalize(
        run_dir,
        run_id,
        note=args.note,
        archive=archive,
        allow_pending=args.allow_pending,
        strict_frames=args.strict_frames,
        dry_run=False,
    )
    summary = workflow_summary(
        ok=bool(fin_summary.get("ok")),
        overall=fin_summary.get("overall", ""),
        gate_exit=fin_summary.get("gate_exit"),
        preflight={
            "reachable_ports": pre_summary.get("probe", {}).get("reachable_ports", []),
            "loader_status_ok": pre_summary.get("loader_status", {}).get("ok"),
            "record": str(run_dir / "preflight" / "preflight.json"),
        },
        stage={
            "skipped": stage_summary.get("skipped", False),
            "ok": stage_summary.get("ok", False),
            "remote": stage_summary.get("remote", ""),
            "sha256": stage_summary.get("sha256", ""),
        },
        capture={
            "klog": cap_summary.get("klog"),
            "media": cap_summary.get("media"),
            "notify": cap_summary.get("notify"),
            "record": str(run_dir / "capture_summary.json"),
        },
        finalize=fin_summary,
        archive=fin_summary.get("archive", {"enabled": False}),
    )
    if fin_code == 2 and not fin_summary.get("ok"):
        summary["error"] = fin_summary.get("error", "finalize failed")
    lines = [
        f"GOLDHEN ok={summary['ok']} overall={summary.get('overall')} gate_exit={summary.get('gate_exit')}",
        f"PREFLIGHT reachable_ports={summary['preflight']['reachable_ports']}",
        f"CAPTURE klog_ok={cap_summary.get('klog', {}).get('ok')} media_ok={cap_summary.get('media', {}).get('ok')}",
        f"FINALIZE {fin_summary.get('run_dir')} overall={fin_summary.get('overall')} gate_exit={fin_summary.get('gate_exit')}",
    ]
    if summary.get("archive", {}).get("enabled"):
        arch = summary["archive"]
        lines.append(
            f"ARCHIVE {arch.get('path')} entries={arch.get('entries')} bytes={arch.get('bytes')} sha256={arch.get('sha256')}"
        )
    if summary.get("error"):
        lines.append(f"ERROR: {summary['error']}")
    emit(summary, args.json, lines)
    return fin_code


# ---------------------------------------------------------------------- selftest
def cmd_selftest(args: argparse.Namespace) -> int:
    script = HERE / "harness_selftest.py"
    cmd = [PYTHON, str(script)]
    if args.json:
        cmd.append("--json")
    proc = subprocess.run(cmd)
    return proc.returncode


# ------------------------------------------------------------------------- CLI
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="GoldHEN hardware-validation workflow wrapper around the device helpers."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_pre = sub.add_parser("preflight", help="init run dir + probe GoldHEN services")
    p_pre.add_argument("host", help="console IP address or hostname")
    p_pre.add_argument("--run-dir", required=True, help="device run directory (e.g. runs/run1)")
    p_pre.add_argument("--run-id", required=True, help="run identifier")
    p_pre.add_argument("--probe-ports", default=DEFAULT_PORTS, help=f"comma-separated probe ports (default {DEFAULT_PORTS})")
    p_pre.add_argument("--timeout", type=float, default=1.5, help="per-port TCP probe timeout (default 1.5s)")
    p_pre.add_argument("--loader-port", type=int, default=9090, help="loader HTTP status port (default 9090)")
    p_pre.add_argument("--loader-timeout", type=float, default=5.0, help="loader status timeout (default 5s)")
    p_pre.add_argument("--skip-loader-status", action="store_true", help="skip POST /status check")
    p_pre.add_argument("--full-startup", action="store_true", help="mark run as full-startup profile")
    p_pre.add_argument("--dry-run", action="store_true", help="print plan; open no socket, write no files")
    p_pre.add_argument("--json", action="store_true", help="emit JSON")
    p_pre.set_defaults(func=cmd_preflight)

    p_stage = sub.add_parser("stage-pkg", help="upload a fake PKG over FTP")
    p_stage.add_argument("host", help="console IP address or hostname")
    p_stage.add_argument("pkg", help="local PKG file path")
    p_stage.add_argument("--remote-path", required=True, help="absolute remote destination path")
    p_stage.add_argument("--run-dir", default="", help="optional initialized run directory for staging record")
    p_stage.add_argument("--ftp-port", type=int, default=2121, help="FTP port (default 2121)")
    p_stage.add_argument("--timeout", type=float, default=10.0, help="FTP timeout (default 10s)")
    add_auth_args(p_stage)
    p_stage.add_argument("--dry-run", action="store_true", help="print plan; open no socket, write no files")
    p_stage.add_argument("--json", action="store_true", help="emit JSON")
    p_stage.set_defaults(func=cmd_stage_pkg)

    p_mark = sub.add_parser("mark", help="send a ps4debug notification marker")
    p_mark.add_argument("host", help="console IP address or hostname")
    p_mark.add_argument("--text", required=True, help="notification text (<= 1024 UTF-8 bytes)")
    p_mark.add_argument("--run-dir", default="", help="optional run directory for markers.jsonl")
    p_mark.add_argument("--port", type=int, default=744, help="ps4debug port (default 744)")
    p_mark.add_argument("--notify-type", type=int, default=222, help="notification type (default 222)")
    p_mark.add_argument("--timeout", type=float, default=5.0, help="ps4debug timeout (default 5s)")
    p_mark.add_argument("--dry-run", action="store_true", help="print plan; open no socket, write no files")
    p_mark.add_argument("--json", action="store_true", help="emit JSON")
    p_mark.set_defaults(func=cmd_mark)

    p_cap = sub.add_parser("capture", help="capture Klog + optional marker + pull latest media")
    p_cap.add_argument("host", help="console IP address or hostname")
    p_cap.add_argument("--run-dir", required=True, help="initialized run directory")
    p_cap.add_argument("--run-id", required=True, help="run identifier")
    add_capture_flags(p_cap)
    p_cap.add_argument("--dry-run", action="store_true", help="print plan; open no socket, write no files")
    p_cap.add_argument("--json", action="store_true", help="emit JSON")
    p_cap.set_defaults(func=cmd_capture)

    p_fin = sub.add_parser("finalize", help="manifest + verify + evaluate + signoff + archive")
    p_fin.add_argument("run_dir", help="run directory")
    p_fin.add_argument("--run-id", required=True, help="run identifier")
    p_fin.add_argument("--note", default="", help="manifest note")
    p_fin.add_argument("--archive", default="", help="deterministic zip path (must be outside run_dir)")
    p_fin.add_argument("--allow-pending", action="store_true", help="exit 0 when the only gate state is pending")
    p_fin.add_argument("--strict-frames", action="store_true", help="pass --strict-frames to evaluate")
    p_fin.add_argument("--dry-run", action="store_true", help="print plan; run nothing, write nothing")
    p_fin.add_argument("--json", action="store_true", help="emit JSON")
    p_fin.set_defaults(func=cmd_finalize)

    p_gh = sub.add_parser("goldhen", help="one-command preflight -> stage-pkg -> capture -> finalize")
    p_gh.add_argument("host", help="console IP address or hostname")
    p_gh.add_argument("--run-dir", required=True, help="device run directory (e.g. runs/run1)")
    p_gh.add_argument("--run-id", required=True, help="run identifier")
    p_gh.add_argument("--probe-ports", default=DEFAULT_PORTS, help=f"comma-separated probe ports (default {DEFAULT_PORTS})")
    p_gh.add_argument("--timeout", type=float, default=1.5, help="per-port TCP probe timeout (default 1.5s)")
    p_gh.add_argument("--loader-port", type=int, default=9090, help="loader HTTP status port (default 9090)")
    p_gh.add_argument("--loader-timeout", type=float, default=5.0, help="loader status timeout (default 5s)")
    p_gh.add_argument("--skip-loader-status", action="store_true", help="skip POST /status check")
    p_gh.add_argument("--full-startup", action="store_true", help="mark run as full-startup profile")
    p_gh.add_argument("--pkg", default="", help="optional local PKG to stage before capture")
    p_gh.add_argument("--remote-path", default="", help="remote PKG path (default /data/pkg/<pkg name>)")
    add_capture_flags(p_gh)
    p_gh.add_argument("--note", default="", help="manifest note")
    p_gh.add_argument("--archive", default="", help="deterministic zip path (must be outside run_dir)")
    p_gh.add_argument("--allow-pending", action="store_true", help="exit 0 when the only gate state is pending")
    p_gh.add_argument("--strict-frames", action="store_true", help="pass --strict-frames to evaluate")
    p_gh.add_argument("--dry-run", action="store_true", help="print plan; open no socket, write no files")
    p_gh.add_argument("--json", action="store_true", help="emit JSON")
    p_gh.set_defaults(func=cmd_goldhen)

    p_self = sub.add_parser("selftest", help="offline self-test (runs harness_selftest.py)")
    p_self.add_argument("--json", action="store_true", help="emit JSON summary")
    p_self.set_defaults(func=cmd_selftest)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
