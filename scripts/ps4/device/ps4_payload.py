#!/usr/bin/env python3
"""Send one payload file to a PS4 loader, or query its HTTP status endpoint.

Public defaults (verify on your console / GoldHEN build):
  * GoldHEN PayLoader / BinLoader listens on TCP 9090.
  * Common payload senders stream the raw file bytes over TCP.
  * Some loaders/tools prefix the payload with a 4-byte length (--framing be32).
  * GoldHEN 2.4b18.x also exposes HTTP POST /status and POST / on port 9090.

This helper takes host/port on the command line, never stores credentials, and
never retries after a TCP connection is established (a retry could deliver a
second copy of a partially executed payload). With --dry-run it validates the
request and prints what would be sent (including the payload SHA-256) without
opening any socket.

Exit codes:
  0  status returned OK / payload bytes sent (or --dry-run)
  2  connection or transfer failure
  3  HTTP status endpoint reported a non-ready state or error status
  1  usage error
"""
from __future__ import annotations

import argparse
import hashlib
import json
import socket
import struct
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_PORT = 9090
USER_AGENT = "dgps4-device-helper/1"
READY_STATES = {"ready", "ok", "idle", "waiting"}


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


def http_base(host: str, port: int) -> str:
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    return f"http://{host}:{port}"


def post_http(url: str, body: bytes, timeout: float, content_type: str | None = None) -> tuple[int, bytes]:
    headers = {"User-Agent": USER_AGENT}
    if content_type:
        headers["Content-Type"] = content_type
    req = urllib.request.Request(url, data=body, method="POST", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read(65536)
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(65536)
    except urllib.error.URLError as exc:
        raise OSError(f"HTTP request to {url} failed: {exc.reason}") from exc


def query_status(host: str, port: int, timeout: float) -> tuple[int, dict]:
    status_code, body = post_http(f"{http_base(host, port)}/status", b"", timeout)
    text = body.decode("utf-8", "replace").strip()
    parsed: dict = {"http_status": status_code, "raw_body": text[:512]}
    try:
        data = json.loads(text) if text else {}
        if isinstance(data, dict):
            parsed.update(data)
    except json.JSONDecodeError:
        pass
    return status_code, parsed


def send_http(host: str, port: int, blob: bytes, timeout: float) -> dict:
    status_code, body = post_http(
        f"{http_base(host, port)}/", blob, timeout, content_type="application/octet-stream"
    )
    text = body.decode("utf-8", "replace").strip()
    return {"mode": "http", "http_status": status_code, "response": text[:512], "sent_bytes": len(blob)}


def send_tcp(host: str, port: int, blob: bytes, framing: str, timeout: float) -> dict:
    if framing == "be32":
        wire = struct.pack(">I", len(blob)) + blob
    elif framing == "le32":
        wire = struct.pack("<I", len(blob)) + blob
    else:
        wire = blob
    # Connect first; after this point a failure is reported without retrying.
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.settimeout(max(timeout, 10.0))
        sock.sendall(wire)
    return {"mode": "tcp", "framing": framing, "sent_bytes": len(blob), "wire_bytes": len(wire)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Send a payload to a PS4 loader (or query its status endpoint).")
    parser.add_argument("host", help="console IP address or hostname")
    parser.add_argument("file", nargs="?", help="payload file to send (.bin payload, ELF, etc.)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"loader TCP/HTTP port (default: {DEFAULT_PORT})")
    parser.add_argument("--mode", choices=("tcp", "http"), default="tcp", help="transport (default: tcp)")
    parser.add_argument(
        "--framing",
        choices=("raw", "be32", "le32"),
        default="raw",
        help="TCP framing: raw bytes (default), 4-byte big-endian length prefix, or little-endian prefix",
    )
    parser.add_argument("--status", action="store_true", help="POST /status and exit without sending a file")
    parser.add_argument("--timeout", type=float, default=8.0, help="connect/HTTP timeout in seconds (default: 8)")
    parser.add_argument("--dry-run", action="store_true", help="validate the request and print the plan; send nothing")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    args = parser.parse_args(argv)

    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    try:
        host = validate_host(args.host)
    except ValueError as exc:
        parser.error(str(exc))
    if args.status and args.file:
        parser.error("--status does not take a payload file")
    if not args.status and not args.file:
        parser.error("provide a payload FILE, or use --status")

    if args.status:
        if args.dry_run:
            info = {
                "dry_run": True,
                "connect_attempted": False,
                "host": host,
                "port": args.port,
                "mode": "status",
                "url": f"{http_base(host, args.port)}/status",
                "timeout": args.timeout,
            }
            if args.json:
                print(json.dumps(info, indent=2))
            else:
                print(
                    f"DRY-RUN: would POST {info['url']} (timeout {args.timeout}s); no connection attempted"
                )
            return 0
        try:
            status_code, info = query_status(host, args.port, args.timeout)
        except OSError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
        state = str(info.get("status", "")).lower()
        if args.json:
            print(json.dumps({"host": host, "port": args.port, "mode": "status", **info}, indent=2))
        else:
            print(f"HTTP {status_code} {http_base(host, args.port)}/status -> {info.get('raw_body', '')}")
        if status_code != 200:
            return 3
        if state and state not in READY_STATES:
            return 3
        return 0

    path = Path(args.file)
    if not path.is_file():
        print(f"ERROR: payload file not found: {path}", file=sys.stderr)
        return 1
    blob = path.read_bytes()
    if not blob:
        print(f"ERROR: payload file is empty: {path}", file=sys.stderr)
        return 1
    digest = hashlib.sha256(blob).hexdigest()

    if args.dry_run:
        record = {
            "dry_run": True,
            "connect_attempted": False,
            "host": host,
            "port": args.port,
            "file": str(path),
            "sha256": digest,
            "bytes": len(blob),
            "mode": args.mode,
        }
        if args.mode == "tcp":
            record["framing"] = args.framing
            record["wire_bytes"] = len(blob) + (4 if args.framing in ("be32", "le32") else 0)
        else:
            record["url"] = f"{http_base(host, args.port)}/"
        if args.json:
            print(json.dumps(record, indent=2))
        else:
            if args.mode == "tcp":
                where = f"tcp/{args.framing}, {record['wire_bytes']} wire bytes"
            else:
                where = f"http POST {record['url']}"
            print(
                f"DRY-RUN: would send {len(blob)} bytes ({where}) to {host}:{args.port} "
                f"sha256={digest}; no connection attempted"
            )
        return 0

    try:
        if args.mode == "http":
            result = send_http(host, args.port, blob, args.timeout)
        else:
            result = send_tcp(host, args.port, blob, args.framing, args.timeout)
    except OSError as exc:
        print(
            f"ERROR: could not deliver payload to {host}:{args.port} ({exc}). "
            "If a connection was already established, reload the loader on the console before retrying.",
            file=sys.stderr,
        )
        return 2

    record = {
        "host": host,
        "port": args.port,
        "file": str(path),
        "sha256": digest,
        "bytes": len(blob),
        **result,
    }
    if args.json:
        print(json.dumps(record, indent=2))
    else:
        print(
            f"SENT {record['bytes']} bytes ({record['mode']}"
            + (f"/{record.get('framing')}" if record["mode"] == "tcp" else f" HTTP {record.get('http_status')}")
            + f") to {host}:{args.port} sha256={digest}"
        )
        if record.get("http_status") not in (None, 200):
            print(f"WARNING: loader returned HTTP {record['http_status']}", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
