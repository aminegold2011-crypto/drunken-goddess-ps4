#!/usr/bin/env python3
"""Minimal ps4debug liveness probe (version query + optional screen notification).

Wire protocol based on the public jogolden/ps4debug source:
  * Server port: TCP 744 (override with --port)
  * Request header: 12 bytes little-endian: magic 0xFFAABBCC, cmd, datalen
  * CMD_VERSION (0xBD000001): reply is uint32 length + version string
  * CMD_CONSOLE_NOTIFY (0xBDDD0004): 8-byte {messageType, textLen} + UTF-8
    text, reply is uint32 status (0x80000000 == CMD_SUCCESS)

ps4debug is a separate payload (not part of GoldHEN itself); if port 744 is
closed, load ps4debug on the console first.

Exit codes:
  0  version query (and optional notification) succeeded
  2  connection/protocol error
  3  console returned a non-success status for --notify
  1  usage error
"""
from __future__ import annotations

import argparse
import json
import socket
import struct
import sys

DEFAULT_PORT = 744
PACKET_MAGIC = 0xFFAABBCC
CMD_VERSION = 0xBD000001
CMD_CONSOLE_NOTIFY = 0xBDDD0004
CMD_SUCCESS = 0x80000000
MAX_VERSION_BYTES = 4096


def recv_exact(sock: socket.socket, count: int) -> bytes:
    chunks = bytearray()
    while len(chunks) < count:
        chunk = sock.recv(count - len(chunks))
        if not chunk:
            raise ConnectionError(f"connection closed after {len(chunks)} of {count} bytes")
        chunks.extend(chunk)
    return bytes(chunks)


def probe(host: str, port: int, timeout: float, notify: str | None, notify_type: int) -> dict:
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.settimeout(timeout)
        sock.sendall(struct.pack("<III", PACKET_MAGIC, CMD_VERSION, 0))
        (length,) = struct.unpack("<I", recv_exact(sock, 4))
        if not 1 <= length <= MAX_VERSION_BYTES:
            raise ValueError(f"unexpected version length from ps4debug: {length}")
        version = recv_exact(sock, length).decode("utf-8", "replace")
        result: dict = {"host": host, "port": port, "version": version}
        if notify is not None:
            text = notify.encode("utf-8")
            if len(text) > 1024:
                raise ValueError("--notify text must be <= 1024 UTF-8 bytes")
            header = struct.pack("<III", PACKET_MAGIC, CMD_CONSOLE_NOTIFY, 8)
            body = struct.pack("<II", notify_type, len(text)) + text
            sock.sendall(header + body)
            (status,) = struct.unpack("<I", recv_exact(sock, 4))
            result["notify_status"] = f"0x{status:08X}"
            result["notify_ok"] = status == CMD_SUCCESS
        return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Probe a ps4debug server (TCP 744 by default).")
    parser.add_argument("host", help="console IP address or hostname")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"ps4debug TCP port (default: {DEFAULT_PORT})")
    parser.add_argument("--timeout", type=float, default=5.0, help="connect/read timeout in seconds (default: 5)")
    parser.add_argument("--notify", metavar="TEXT", help="also show a system notification with TEXT (test marker)")
    parser.add_argument("--notify-type", type=int, default=222, help="notification message type (default: 222)")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    args = parser.parse_args(argv)

    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    try:
        result = probe(args.host, args.port, args.timeout, args.notify, args.notify_type)
    except (OSError, ValueError, struct.error) as exc:
        print(f"ERROR: ps4debug probe failed for {args.host}:{args.port}: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"PS4DEBUG {args.host}:{args.port} version={result['version']!r}")
        if "notify_status" in result:
            print(f"NOTIFY status={result['notify_status']} ok={result['notify_ok']}")
    if "notify_ok" in result and not result["notify_ok"]:
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
