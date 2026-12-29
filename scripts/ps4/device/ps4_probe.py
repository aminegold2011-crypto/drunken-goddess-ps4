#!/usr/bin/env python3
"""Minimal TCP reachability probe for a PS4 test console.

Takes the console IP/host and ports on the command line. It only performs TCP
connects (no login, no payload upload, no credentials) so it is safe to run as
a pre-flight check before any deployment step. With --dry-run no socket is
opened and the planned probe list is printed instead.

Exit codes:
  0  at least one requested port accepted a TCP connection (or --dry-run)
  2  no requested port accepted a connection
  1  usage or argument error
"""
from __future__ import annotations

import argparse
import json
import socket
import sys
import time

# Publicly documented default service ports. Override with --ports.
DEFAULT_PORTS = "2121,9090,3232,744"
PORT_LABELS = {
    2121: "GoldHEN FTP (public default)",
    1337: "alt FTP payload (public default)",
    9090: "GoldHEN PayLoader/BinLoader (public default)",
    3232: "GoldHEN Klog (public default)",
    744: "ps4debug server (separate payload)",
}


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


def parse_ports(raw: str) -> list[int]:
    ports: list[int] = []
    for item in raw.replace(" ", ",").split(","):
        item = item.strip()
        if not item:
            continue
        try:
            port = int(item)
        except ValueError as exc:
            raise argparse.ArgumentTypeError(f"invalid port: {item!r}") from exc
        if not 1 <= port <= 65535:
            raise argparse.ArgumentTypeError(f"port out of range: {port}")
        if port not in ports:
            ports.append(port)
    if not ports:
        raise argparse.ArgumentTypeError("at least one port is required")
    return ports


def probe(host: str, port: int, timeout: float) -> dict:
    started = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            state = "open"
            detail = ""
    except socket.timeout:
        state = "timeout"
        detail = "connection timed out"
    except ConnectionRefusedError:
        state = "closed"
        detail = "connection refused"
    except OSError as exc:
        state = "closed"
        detail = str(exc)
    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
    return {
        "host": host,
        "port": port,
        "state": state,
        "elapsed_ms": elapsed_ms,
        "service_hint": PORT_LABELS.get(port, "custom/unknown"),
        "detail": detail,
    }


def planned(host: str, port: int, timeout: float) -> dict:
    return {
        "host": host,
        "port": port,
        "state": "planned",
        "elapsed_ms": 0.0,
        "service_hint": PORT_LABELS.get(port, "custom/unknown"),
        "detail": f"dry-run: no TCP connection attempted (timeout would be {timeout}s)",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="TCP connect probe for a PS4 test console (no credentials, no payloads)."
    )
    parser.add_argument("host", help="console IP address or hostname (required; never guessed)")
    parser.add_argument(
        "--ports",
        default=DEFAULT_PORTS,
        help=f"comma-separated TCP ports to probe (default: {DEFAULT_PORTS})",
    )
    parser.add_argument(
        "--timeout", type=float, default=1.5, help="per-port connect timeout in seconds (default: 1.5)"
    )
    parser.add_argument("--dry-run", action="store_true", help="validate arguments and print the plan; open no sockets")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    args = parser.parse_args(argv)

    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    try:
        host = validate_host(args.host)
    except ValueError as exc:
        parser.error(str(exc))
    try:
        ports = parse_ports(args.ports)
    except argparse.ArgumentTypeError as exc:
        parser.error(str(exc))

    if args.dry_run:
        results = [planned(host, port, args.timeout) for port in ports]
        if args.json:
            print(
                json.dumps(
                    {
                        "dry_run": True,
                        "connect_attempted": False,
                        "host": host,
                        "ports": results,
                    },
                    indent=2,
                )
            )
        else:
            for r in results:
                print(f"PLANNED {r['host']}:{r['port']} ({r['service_hint']}) - {r['detail']}")
            print(f"DRY-RUN: would probe {len(results)} port(s); no connection attempted")
        return 0

    results = [probe(host, port, args.timeout) for port in ports]
    any_open = any(r["state"] == "open" for r in results)

    if args.json:
        print(
            json.dumps(
                {"dry_run": False, "host": host, "ports": results, "any_open": any_open},
                indent=2,
            )
        )
    else:
        for r in results:
            line = f"{r['state'].upper():7s} {r['host']}:{r['port']} ({r['service_hint']}) {r['elapsed_ms']} ms"
            if r["detail"]:
                line += f" - {r['detail']}"
            print(line)
        print(f"RESULT: {'reachable' if any_open else 'no open ports'} ({sum(1 for r in results if r['state']=='open')}/{len(results)} open)")
    return 0 if any_open else 2


if __name__ == "__main__":
    sys.exit(main())
