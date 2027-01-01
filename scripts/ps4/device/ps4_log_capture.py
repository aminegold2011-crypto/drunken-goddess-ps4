#!/usr/bin/env python3
"""Capture a TCP text log stream from a PS4 (e.g. GoldHEN Klog on TCP 3232).

The output is written raw (byte-for-byte) to the --out file so it can be
attached as evidence and hashed. Stop conditions: remote EOF, --seconds
duration, --idle-timeout without data, --max-bytes, or Ctrl+C. With --dry-run
the arguments are validated and the capture plan is printed without opening a
socket or creating the output file.

Exit codes:
  0  capture finished (EOF, limit, or Ctrl+C) or --dry-run
  2  connection or I/O failure
  1  usage error
"""
from __future__ import annotations

import argparse
import hashlib
import json
import socket
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_PORT = 3232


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


def default_output(host: str, port: int) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    safe_host = "".join(ch if ch.isalnum() or ch in ".-" else "_" for ch in host)
    return Path("logs") / "ps4" / f"klog-{safe_host}-{port}-{stamp}.log"


def capture(args: argparse.Namespace) -> dict:
    out_path: Path = Path(args.out) if args.out else default_output(args.host, args.port)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    started_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    started = time.monotonic()
    last_data = started
    total = 0
    lines = 0
    reason = "max_bytes"
    with socket.create_connection((args.host, args.port), timeout=args.connect_timeout) as sock:
        sock.settimeout(0.5)
        with out_path.open("wb") as handle:
            try:
                while True:
                    now = time.monotonic()
                    if args.seconds > 0 and now - started >= args.seconds:
                        reason = "duration"
                        break
                    if args.idle_timeout > 0 and now - last_data >= args.idle_timeout:
                        reason = "idle_timeout"
                        break
                    if args.max_bytes > 0 and total >= args.max_bytes:
                        reason = "max_bytes"
                        break
                    try:
                        chunk = sock.recv(65536)
                    except socket.timeout:
                        continue
                    if not chunk:
                        reason = "eof"
                        break
                    remaining = args.max_bytes - total if args.max_bytes > 0 else len(chunk)
                    if len(chunk) > remaining:
                        chunk = chunk[:remaining]
                        reason = "max_bytes"
                    handle.write(chunk)
                    handle.flush()
                    total += len(chunk)
                    lines += chunk.count(b"\n")
                    last_data = time.monotonic()
                    if args.max_bytes > 0 and total >= args.max_bytes:
                        break
            except KeyboardInterrupt:
                reason = "interrupted"
            except OSError as exc:
                if total == 0:
                    raise
                reason = f"socket_error: {exc}"
    duration = round(time.monotonic() - started, 2)
    hasher = hashlib.sha256()
    with out_path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(block)
    digest = hasher.hexdigest()
    return {
        "host": args.host,
        "port": args.port,
        "out": str(out_path),
        "bytes": total,
        "newline_count": lines,
        "sha256": digest,
        "duration_s": duration,
        "stop_reason": reason,
        "started_utc": started_iso,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Capture a PS4 TCP log stream (e.g. GoldHEN Klog) to a file.")
    parser.add_argument("host", help="console IP address or hostname")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"TCP log port (default: {DEFAULT_PORT})")
    parser.add_argument("--out", help="output file path (default: logs/ps4/klog-<host>-<port>-<utc>.log)")
    parser.add_argument("--seconds", type=float, default=0.0, help="stop after N seconds (0 = no duration limit)")
    parser.add_argument("--idle-timeout", type=float, default=0.0, help="stop after N seconds without data (0 = disabled)")
    parser.add_argument("--max-bytes", type=int, default=0, help="stop after N bytes (0 = unlimited)")
    parser.add_argument("--connect-timeout", type=float, default=5.0, help="TCP connect timeout in seconds (default: 5)")
    parser.add_argument("--dry-run", action="store_true", help="validate arguments and print the plan; open no socket")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON summary")
    args = parser.parse_args(argv)

    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    for name in ("seconds", "idle_timeout", "connect_timeout"):
        if getattr(args, name) < 0 or (name == "connect_timeout" and getattr(args, name) == 0):
            parser.error(f"--{name.replace('_', '-')} has an invalid value")
    if args.max_bytes < 0:
        parser.error("--max-bytes must be >= 0")
    try:
        host = validate_host(args.host)
    except ValueError as exc:
        parser.error(str(exc))

    if args.dry_run:
        out_path = args.out if args.out else str(default_output(host, args.port))
        plan = {
            "dry_run": True,
            "connect_attempted": False,
            "host": host,
            "port": args.port,
            "out": out_path,
            "seconds": args.seconds,
            "idle_timeout": args.idle_timeout,
            "max_bytes": args.max_bytes,
            "connect_timeout": args.connect_timeout,
        }
        if args.json:
            print(json.dumps(plan, indent=2))
        else:
            print(
                f"DRY-RUN: would capture TCP stream {host}:{args.port} -> {out_path} "
                f"(seconds={args.seconds}, idle_timeout={args.idle_timeout}, max_bytes={args.max_bytes}); "
                "no connection attempted, no file created"
            )
        return 0

    try:
        args.host = host
        summary = capture(args)
    except OSError as exc:
        print(f"ERROR: log capture failed for {host}:{args.port}: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(
            f"CAPTURED {summary['bytes']} bytes, {summary['newline_count']} newlines, "
            f"reason={summary['stop_reason']}, duration={summary['duration_s']}s -> {summary['out']} "
            f"sha256={summary['sha256']}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
