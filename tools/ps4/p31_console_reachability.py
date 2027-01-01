#!/usr/bin/env python3
"""p31 console reachability probe: bounded connect-only scan for GoldHEN ports.

Scans the local IPv4 subnets derived from this workstation's interfaces (or
explicit --cidr values) for the public GoldHEN/ps4debug TCP services used by
docs/ps4/device_testing.md:

    2121  GoldHEN FTP
    9090  GoldHEN PayLoader / BinLoader
    3232  GoldHEN Klog
    744   ps4debug payload (optional)

It is a connect-only probe (no payload, no login, no bytes sent) used to record
whether any PS4 test kit is reachable from this RDP workstation before a
hardware validation run. It never contacts anything outside the supplied or
derived local subnets and ignores Tailscale /32 host routes.

Exit codes: 0 scan completed with no open endpoint found, 2 scan completed and
at least one endpoint accepted a TCP connection, 1 usage/IO error.
"""
from __future__ import annotations

import argparse
import asyncio
import ipaddress
import json
import re
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_PORTS = [2121, 9090, 3232, 744]


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _local_ipv4_interfaces() -> list[tuple[str, str]]:
    """Return [(ip, netmask)] for local non-loopback IPv4 interfaces."""
    found: list[tuple[str, str]] = []
    try:
        import psutil  # type: ignore

        for name, addrs in psutil.net_if_addrs().items():
            for addr in addrs:
                if addr.family == socket.AF_INET and addr.address and addr.netmask:
                    found.append((addr.address, addr.netmask))
        if found:
            return found
    except Exception:
        pass
    if sys.platform == "win32":
        try:
            out = subprocess.run(
                ["ipconfig"], capture_output=True, text=True, errors="replace", timeout=20
            ).stdout
        except Exception:
            out = ""
        ip_re = re.compile(r"IPv4 Address[^:]*:\s*([0-9.]+)")
        mask_re = re.compile(r"Subnet Mask[^:]*:\s*([0-9.]+)")
        current_ip = None
        for line in out.splitlines():
            m = ip_re.search(line)
            if m:
                current_ip = m.group(1)
                continue
            m = mask_re.search(line)
            if m and current_ip:
                found.append((current_ip, m.group(1)))
                current_ip = None
        if found:
            return found
    try:
        out = subprocess.run(
            ["ip", "-o", "-4", "addr", "show"], capture_output=True, text=True, timeout=20
        ).stdout
        for line in out.splitlines():
            m = re.search(r"inet ([0-9.]+)/([0-9]+)", line)
            if m:
                net = ipaddress.ip_network(f"{m.group(1)}/{m.group(2)}", strict=False)
                found.append((m.group(1), str(net.netmask)))
    except Exception:
        pass
    return found


def derive_cidrs(max_prefix: int = 20) -> tuple[list[str], list[str], list[str]]:
    """Derive scannable subnets from local interfaces.

    Returns (cidrs, local_ips, skipped). Skips loopback, link-local, /32 host
    routes, multicast and networks wider than max_prefix (e.g. /8).
    """
    cidrs: list[str] = []
    local_ips: list[str] = []
    skipped: list[str] = []
    for ip_text, mask_text in _local_ipv4_interfaces():
        try:
            iface = ipaddress.ip_interface(f"{ip_text}/{mask_text}")
        except ValueError:
            continue
        ip = iface.ip
        net = iface.network
        local_ips.append(str(ip))
        if ip.is_loopback or ip.is_link_local or ip.is_multicast:
            skipped.append(f"{iface} (special)")
            continue
        if net.prefixlen >= 32:
            skipped.append(f"{iface} (host route)")
            continue
        if net.prefixlen < max_prefix:
            skipped.append(f"{iface} (wider than /{max_prefix})")
            continue
        text = str(net)
        if text not in cidrs:
            cidrs.append(text)
    return cidrs, sorted(set(local_ips)), skipped


async def _probe(ip: str, port: int, timeout: float, sem: asyncio.Semaphore) -> bool:
    async with sem:
        try:
            fut = asyncio.open_connection(ip, port)
            reader, writer = await asyncio.wait_for(fut, timeout=timeout)
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass
            return True
        except Exception:
            return False


async def _scan(cidrs: list[str], ports: list[int], timeout: float, concurrency: int,
                exclude: set[str]) -> tuple[int, list[dict]]:
    sem = asyncio.Semaphore(concurrency)
    tasks = []
    hosts = 0
    for cidr in cidrs:
        net = ipaddress.ip_network(cidr, strict=False)
        for host in net.hosts():
            ip = str(host)
            if ip in exclude:
                continue
            hosts += 1
            for port in ports:
                tasks.append(asyncio.ensure_future(_probe(ip, port, timeout, sem)))
    open_eps: list[dict] = []
    if tasks:
        results = await asyncio.gather(*tasks)
        idx = 0
        for cidr in cidrs:
            net = ipaddress.ip_network(cidr, strict=False)
            for host in net.hosts():
                ip = str(host)
                if ip in exclude:
                    continue
                for port in ports:
                    if results[idx]:
                        open_eps.append({"ip": ip, "port": port})
                    idx += 1
    return hosts, open_eps


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="p31 bounded console reachability probe (connect-only)")
    ap.add_argument("--cidr", action="append", default=[], help="CIDR to scan (repeatable); default: local subnets")
    ap.add_argument("--ports", default=",".join(str(p) for p in DEFAULT_PORTS), help="comma-separated TCP ports")
    ap.add_argument("--timeout", type=float, default=0.35, help="per-connection timeout seconds (default 0.35)")
    ap.add_argument("--concurrency", type=int, default=512, help="max concurrent connects (default 512)")
    ap.add_argument("--max-prefix", type=int, default=20, help="skip derived subnets wider than /N (default 20)")
    ap.add_argument("--out", help="write JSON result to this path")
    ap.add_argument("--json", action="store_true", help="print JSON to stdout")
    args = ap.parse_args(argv)

    if args.timeout <= 0 or args.concurrency <= 0:
        print("ERROR: --timeout and --concurrency must be positive", file=sys.stderr)
        return 1
    try:
        ports = [int(p) for p in args.ports.split(",") if p.strip()]
        cidrs = [str(ipaddress.ip_network(c, strict=False)) for c in args.cidr]
    except ValueError as exc:
        print(f"ERROR: bad --ports/--cidr value: {exc}", file=sys.stderr)
        return 1
    if not ports or any(p < 1 or p > 65535 for p in ports):
        print("ERROR: ports must be in 1..65535", file=sys.stderr)
        return 1

    if cidrs:
        _, local_ips, skipped = derive_cidrs(args.max_prefix)
    else:
        cidrs, local_ips, skipped = derive_cidrs(args.max_prefix)
    if not cidrs:
        print("ERROR: no scannable subnets derived; pass --cidr", file=sys.stderr)
        return 1

    started = utc_now()
    t0 = time.time()
    # Never skip loopback targets: a local test listener on 127.0.0.1 is a
    # legitimate probe target (and is used by the unit tests).
    exclude = {ip for ip in local_ips if not ipaddress.ip_address(ip).is_loopback}
    hosts, open_eps = asyncio.run(
        _scan(cidrs, ports, args.timeout, args.concurrency, exclude)
    )
    duration = time.time() - t0
    result = {
        "schema": "dgps4.p31_console_reachability.v1",
        "started_at": started,
        "finished_at": utc_now(),
        "duration_s": round(duration, 2),
        "cidrs": cidrs,
        "ports": ports,
        "local_ips": local_ips,
        "skipped_interfaces": skipped,
        "hosts_scanned": hosts,
        "connect_attempts": hosts * len(ports),
        "timeout_s": args.timeout,
        "concurrency": args.concurrency,
        "method": "TCP connect-only; no bytes sent; no authentication attempted",
        "open_endpoints": open_eps,
        "console_reachable": bool(open_eps),
    }
    text = json.dumps(result, indent=2) + "\n"
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
    if args.json:
        sys.stdout.write(text)
    else:
        print(
            f"SCAN cidrs={','.join(cidrs)} ports={','.join(str(p) for p in ports)} "
            f"hosts={hosts} attempts={hosts * len(ports)} open={len(open_eps)} duration={duration:.2f}s"
        )
        for ep in open_eps:
            print(f"OPEN {ep['ip']}:{ep['port']}")
    return 2 if open_eps else 0


if __name__ == "__main__":
    raise SystemExit(main())
