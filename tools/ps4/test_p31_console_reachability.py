#!/usr/bin/env python3
"""Unit tests for tools/ps4/p31_console_reachability.py (p31 reachability probe)."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
MODULE_PATH = HERE / "p31_console_reachability.py"
SPEC = importlib.util.spec_from_file_location("p31_console_reachability", MODULE_PATH)
reach = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
sys.modules[SPEC.name] = reach
SPEC.loader.exec_module(reach)


class ReachabilityProbeTests(unittest.TestCase):
    def test_scan_finds_listening_localhost_port(self) -> None:
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.bind(("127.0.0.1", 0))
        srv.listen(4)
        port = srv.getsockname()[1]
        try:
            with tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / "scan.json"
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = reach.main(
                        [
                            "--cidr", "127.0.0.1/32",
                            "--ports", str(port),
                            "--timeout", "1.0",
                            "--concurrency", "4",
                            "--out", str(out),
                            "--json",
                        ]
                    )
                self.assertEqual(rc, 2)
                data = json.loads(buf.getvalue())
                self.assertTrue(data["console_reachable"])
                self.assertEqual(data["open_endpoints"], [{"ip": "127.0.0.1", "port": port}])
                self.assertEqual(data["method"], "TCP connect-only; no bytes sent; no authentication attempted")
                self.assertEqual(json.loads(out.read_text(encoding="utf-8")), data)
        finally:
            srv.close()

    def test_scan_closed_localhost_port_reports_no_endpoint(self) -> None:
        probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
        probe.close()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = reach.main(
                [
                    "--cidr", "127.0.0.1/32",
                    "--ports", str(port),
                    "--timeout", "0.3",
                    "--concurrency", "4",
                    "--json",
                ]
            )
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertFalse(data["console_reachable"])
        self.assertEqual(data["open_endpoints"], [])
        self.assertEqual(data["hosts_scanned"], 1)
        self.assertEqual(data["connect_attempts"], 1)

    def test_invalid_port_returns_usage_error(self) -> None:
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            rc = reach.main(["--cidr", "127.0.0.1/32", "--ports", "70000"])
        self.assertEqual(rc, 1)
        self.assertIn("ports must be in 1..65535", err.getvalue())

    def test_derive_cidrs_skips_host_routes_specials_and_wide_networks(self) -> None:
        fake = [
            ("10.1.0.34", "255.255.240.0"),
            ("172.20.0.1", "255.255.240.0"),
            ("100.85.213.44", "255.255.255.255"),
            ("169.254.1.2", "255.255.0.0"),
            ("127.0.0.1", "255.0.0.0"),
            ("10.2.3.4", "255.0.0.0"),
        ]
        with mock.patch.object(reach, "_local_ipv4_interfaces", return_value=fake):
            cidrs, local_ips, skipped = reach.derive_cidrs(20)
        self.assertEqual(cidrs, ["10.1.0.0/20", "172.20.0.0/20"])
        self.assertIn("10.1.0.34", local_ips)
        self.assertTrue(any("host route" in s for s in skipped))
        self.assertTrue(any("special" in s for s in skipped))
        self.assertTrue(any("wider than /20" in s for s in skipped))


if __name__ == "__main__":
    unittest.main()
