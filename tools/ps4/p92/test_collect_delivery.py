#!/usr/bin/env python3
"""Unit tests for tools/ps4/p92/collect_delivery.py (stdlib only)."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect_delivery as cd  # noqa: E402


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def make_artifacts(root: Path) -> dict[str, Path]:
    art = root / "artifacts"
    (art / "app0" / "assets" / "shaders").mkdir(parents=True)
    blobs = {
        "drunken_goddess.elf": b"\x7fELF-elf",
        "drunken_goddess.oelf": b"oelf",
        "drunken_goddess.eboot.bin": b"eboot",
        "IV0000-X.pkg": b"pkg",
    }
    info = {
        "render_ps4_gnm": "ON",
        "gnm_backend": "opengnm",
        "packaging": "ok",
        "pkg_validate_ok_checks": "28",
        "compiler": "clang version 20.1.8",
    }
    for name, data in blobs.items():
        (art / name).write_bytes(data)
        info["elf_sha256" if name.endswith(".elf") else
             "oelf_sha256" if name.endswith(".oelf") else
             "eboot_sha256" if name.endswith(".eboot.bin") else "pkg_sha256"] = sha(data)
        info["elf_bytes" if name.endswith(".elf") else
             "oelf_bytes" if name.endswith(".oelf") else
             "eboot_bytes" if name.endswith(".eboot.bin") else "pkg_bytes"] = str(len(data))
    (art / "build-info.txt").write_text(
        "\n".join(f"{k}={v}" for k, v in info.items()) + "\n", encoding="utf-8"
    )
    (art / "drunken_goddess.pkg-build.txt").write_text(
        "\n".join(f"[OK]    (Hash) check {i}" for i in range(28)) + "\n", encoding="utf-8"
    )
    shaders = []
    for i in range(5):
        name = f"s{i}.vert.sb"
        data = f"sb-{i}".encode()
        (art / "app0" / "assets" / "shaders" / name).write_bytes(data)
        shaders.append({"file": name, "size": len(data), "sha256": sha(data)})
    (art / "shader-manifest.json").write_text(
        json.dumps({"schema": 1, "shaders": shaders}), encoding="utf-8"
    )
    lines = []
    for p in sorted(art.rglob("*")):
        if p.is_file() and p.name != "SHA256SUMS.txt":
            rel = p.relative_to(art).as_posix()
            lines.append(f"{sha(p.read_bytes())} *{rel}")
    (art / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    host = root / "host.log"
    host.write_text(
        "[1/2] Building\n100% tests passed, 0 tests failed out of 7\nHOST_RC=0\n",
        encoding="utf-8",
    )
    gnm = root / "gnm.log"
    gnm.write_text(
        "[ps4-runtime] GNM renderer enabled (DG_RENDER_PS4_GNM=ON)\n"
        "shader-manifest.json\n"
        "[ps4-runtime] runtime ELF/OELF/eboot + fake PKG complete (28 pkg_validate checks OK)\n",
        encoding="utf-8",
    )
    audit = root / "source_audit.json"
    audit.write_text(json.dumps({
        "command": "source", "passed": True, "checks_passed": 10, "checks_total": 10,
        "checks": [{"name": "x", "ok": True}],
    }), encoding="utf-8")
    return {"art": art, "host": host, "gnm": gnm, "audit": audit}


class CollectDeliveryTests(unittest.TestCase):
    def run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = cd.main(argv)
        return rc, out.getvalue(), err.getvalue()

    def test_positive_collects_all_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            f = make_artifacts(Path(tmp))
            out_json = Path(tmp) / "out" / "delivery.json"
            out_md = Path(tmp) / "out" / "delivery.md"
            rc, stdout, _ = self.run_cli([
                "--artifacts", str(f["art"]),
                "--host-log", str(f["host"]),
                "--gnm-log", str(f["gnm"]),
                "--audit-json", str(f["audit"]),
                "--label", "unit",
                "--out-json", str(out_json),
                "--out-md", str(out_md),
            ])
            self.assertEqual(rc, 0, stdout)
            data = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertTrue(data["summary"]["ok"])
            self.assertEqual(data["summary"]["passed"], data["summary"]["total"])
            self.assertEqual(data["host"]["ctest_total"], 7)
            self.assertEqual(data["package"]["ok_lines"], 28)
            self.assertEqual(data["shaders"]["manifest_entries"], 5)
            self.assertIn("**Checks:", out_md.read_text(encoding="utf-8"))

    def test_tampered_elf_fails_integrity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            f = make_artifacts(Path(tmp))
            (f["art"] / "drunken_goddess.elf").write_bytes(b"tampered")
            out_json = Path(tmp) / "delivery.json"
            rc, stdout, _ = self.run_cli([
                "--artifacts", str(f["art"]), "--out-json", str(out_json),
            ])
            self.assertEqual(rc, 2)
            data = json.loads(out_json.read_text(encoding="utf-8"))
            by_name = {c["name"]: c for c in data["checks"]}
            self.assertFalse(by_name["sha256sums_integrity"]["ok"])
            self.assertFalse(by_name["build_info_matches_artifacts"]["ok"])

    def test_missing_shader_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            f = make_artifacts(Path(tmp))
            (f["art"] / "app0" / "assets" / "shaders" / "s0.vert.sb").unlink()
            rc, _, _ = self.run_cli(["--artifacts", str(f["art"])])
            self.assertEqual(rc, 2)

    def test_failed_audit_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            f = make_artifacts(Path(tmp))
            f["audit"].write_text(json.dumps({
                "command": "source", "passed": False, "checks_passed": 9, "checks_total": 10,
                "checks": [{"name": "host_flow_tests", "ok": False}],
            }), encoding="utf-8")
            out_json = Path(tmp) / "delivery.json"
            rc, _, _ = self.run_cli([
                "--artifacts", str(f["art"]), "--audit-json", str(f["audit"]),
                "--out-json", str(out_json),
            ])
            self.assertEqual(rc, 2)
            data = json.loads(out_json.read_text(encoding="utf-8"))
            audits = data["audits"][0]
            self.assertEqual(audits["failed_checks"], ["host_flow_tests"])

    def test_usage_error_returns_nonzero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rc, _, err = self.run_cli(["--artifacts", str(Path(tmp) / "nope")])
            self.assertEqual(rc, 1)
            self.assertIn("not found", err)


if __name__ == "__main__":
    unittest.main()
