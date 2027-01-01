#!/usr/bin/env python3
"""Unit tests for tools/ps4/p93/agent12/verify_final_v21_agent12.py (agent-12).

Run:
  python -m unittest discover -s tools/ps4/p93/agent12 -p "test_*.py" -v
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "verify_final_v21_agent12.py"

spec = importlib.util.spec_from_file_location("verify_final_v21_agent12", SCRIPT)
assert spec and spec.loader
v = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = v
spec.loader.exec_module(v)


def box(typ: str, payload: bytes) -> bytes:
    return struct.pack(">I", 8 + len(payload)) + typ.encode("latin1") + payload


def tkhd_payload(version: int, width: int, height: int) -> bytes:
    if version == 0:
        size = 84
        buf = bytearray(size)
        buf[0] = 0
        struct.pack_into(">I", buf, 76, width << 16)
        struct.pack_into(">I", buf, 80, height << 16)
    else:
        size = 96
        buf = bytearray(size)
        buf[0] = 1
        struct.pack_into(">I", buf, 88, width << 16)
        struct.pack_into(">I", buf, 92, height << 16)
    return bytes(buf)


class TestHelpers(unittest.TestCase):
    def test_sha256_bytes(self) -> None:
        self.assertEqual(
            v.sha256_bytes(b"abc"),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        )

    def test_is_forbidden(self) -> None:
        table = {"9fa31ab5": "v2.0", "6c411665": "interim"}
        self.assertEqual(v.is_forbidden("9fa31ab5" + "0" * 56, table), "v2.0")
        self.assertIsNone(v.is_forbidden("a720e9d5" + "0" * 56, table))

    def test_parse_kv(self) -> None:
        kv = v.parse_kv("# c\n\na=1\nb = x=y\nbadline\n")
        self.assertEqual(kv, {"a": "1", "b": "x=y"})

    def test_delivery_field_nested(self) -> None:
        raw = {
            "status": "ok",
            "data": {
                "package": {
                    "sha256": "ab" * 32,
                    "bytes": 123,
                    "filename": "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg",
                },
                "url": "https://gofile.io/d/XXXX",
            },
        }
        self.assertEqual(v.delivery_field(raw, "sha256"), "ab" * 32)
        self.assertEqual(v.delivery_field(raw, "bytes"), 123)
        self.assertEqual(v.delivery_field(raw, "filename"), "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg")
        self.assertEqual(v.delivery_field(raw, "url"), "https://gofile.io/d/XXXX")
        self.assertEqual(v.delivery_field(raw, "md5"), None)

    def test_norm_rel(self) -> None:
        self.assertEqual(v.norm_rel("\\movies\\movie_00.mp4"), "movies/movie_00.mp4")
        self.assertEqual(v.norm_rel("/a/b"), "a/b")


class TestMp4Tkhd(unittest.TestCase):
    def test_parse_tkhd_v0(self) -> None:
        self.assertEqual(v.parse_tkhd_dims(tkhd_payload(0, 1280, 720)), (1280, 720))

    def test_parse_tkhd_v1(self) -> None:
        self.assertEqual(v.parse_tkhd_dims(tkhd_payload(1, 1920, 1080)), (1920, 1080))

    def test_parse_tkhd_short(self) -> None:
        self.assertIsNone(v.parse_tkhd_dims(b"\x00" * 30))

    def test_mp4_dimensions_synthetic(self) -> None:
        tkhd = box("tkhd", tkhd_payload(0, 1280, 720))
        trak = box("trak", tkhd)
        moov = box("moov", trak)
        data = box("ftyp", b"isom" + b"\x00" * 12) + moov + box("mdat", b"\x00" * 16)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "x.mp4"
            p.write_bytes(data)
            self.assertEqual(v.mp4_dimensions(p), (1280, 720))

    def test_mp4_dimensions_picks_largest_video_track(self) -> None:
        # first trak (audio-like, small tkhd dims) then real 1280x720 video trak
        trak_small = box("trak", box("tkhd", tkhd_payload(0, 0, 0)))
        trak_video = box("trak", box("tkhd", tkhd_payload(0, 1280, 720)))
        moov = box("moov", trak_small + trak_video)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "x.mp4"
            p.write_bytes(box("ftyp", b"isom" + b"\x00" * 12) + moov)
            self.assertEqual(v.mp4_dimensions(p), (1280, 720))

    def test_mp4_dimensions_no_moov(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "x.mp4"
            p.write_bytes(b"\x00\x00\x00\x08ftyp")
            self.assertIsNone(v.mp4_dimensions(p))


class TestChecks(unittest.TestCase):
    def test_collector_summary_and_failures(self) -> None:
        c = v.Checks()
        c.add("g", "ok", True, "fine")
        c.eq("g", "bad", 1, 2)
        s = c.summary()
        self.assertEqual((s["total"], s["passed"], s["failed"]), (2, 1, 1))
        self.assertEqual([f["name"] for f in c.failures()], ["bad"])


class TestPins(unittest.TestCase):
    def test_expected_extras_shape(self) -> None:
        self.assertEqual(sum(v.EXTRAS_PREFIX_COUNTS.values()), v.EXPECTED_EXTRAS)
        self.assertEqual(v.EXPECTED_EXTRAS, 321)

    def test_boot_files_are_three_and_pinned(self) -> None:
        self.assertEqual(len(v.BOOT_FILES), 3)
        paths = {p for p, _, _ in v.BOOT_FILES}
        self.assertEqual(
            paths,
            {
                "analysis/gameplay/blueprint_probe.json",
                "analysis/gameplay/extracted/event_scripts/title.json",
                "analysis/video/video_inventory.json",
            },
        )

    def test_shaders_are_seven(self) -> None:
        self.assertEqual(len(v.SHADERS), 7)
        self.assertEqual(len({p for p, _, _ in v.SHADERS}), 7)

    def test_allowed_elfs(self) -> None:
        canonical = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
        self.assertIn(canonical, v.ALLOWED_FINAL_ELFS)
        self.assertEqual(v.ALLOWED_FINAL_ELFS[canonical][0], 8561560)
        # pre-fix / stale / unreviewed ELFs must not be default-allowed
        stale_clean = "f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208"
        self.assertNotIn(stale_clean, v.ALLOWED_FINAL_ELFS)
        self.assertNotIn("950c7ed01da72b40268826968eca36d7fdfcbfb4eff0fd9558c3f1b8835ca3f8", v.ALLOWED_FINAL_ELFS)
        self.assertNotIn("be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8", v.ALLOWED_FINAL_ELFS)
        self.assertNotIn("277b75e170ae039b78419cc4c40b9b083cd8cd45b801aef1e16086085fcaf478", v.ALLOWED_FINAL_ELFS)
        self.assertEqual(v.FORBIDDEN_ELF_PREFIXES.get("be81fbd2") is not None, True)
        self.assertEqual(v.FORBIDDEN_ELF_PREFIXES.get("277b75e1") is not None, True)

    def test_host_path_tokens_and_clean_shader_dir(self) -> None:
        self.assertIn(b"C:/", v.HOST_PATH_TOKENS)
        self.assertIn(b"Program Files", v.HOST_PATH_TOKENS)
        self.assertEqual(v.CLEAN_SHADER_DIR_TOKEN, b"/app0/assets/shaders")
        bad = b"x\x00C:/Program Files/Git/app0/assets/shaders\x00"
        self.assertTrue(any(t in bad for t in v.HOST_PATH_TOKENS))
        good = b"x\x00/app0/assets/shaders\x00"
        self.assertFalse(any(t in good for t in v.HOST_PATH_TOKENS))
        self.assertEqual(good.count(v.CLEAN_SHADER_DIR_TOKEN), 1)

    def test_forbidden_prefixes_cover_rejected_identities(self) -> None:
        for p in ("796913c1", "d6942f9a", "931aa31a"):
            self.assertIn(p, v.FORBIDDEN_ELF_PREFIXES)
        for p in ("b4efa12f", "7922a2a2", "d79edd0e"):
            self.assertIn(p, v.FORBIDDEN_EBOOT_PREFIXES)
        for p in ("9fa31ab5", "6c411665", "625189d9", "50899a05", "e68992e0"):
            self.assertIn(p, v.FORBIDDEN_PKG_PREFIXES)

    def test_stale_manifest_pin_not_a_final_manifest(self) -> None:
        self.assertNotEqual(v.STALE_MOVIE_MANIFEST_SHA, v.UNIFORM720_PACK_DIGEST)
        self.assertEqual(len(v.UNIFORM720_PACK_DIGEST), 64)


class TestFailClosedCli(unittest.TestCase):
    def test_missing_pkg_and_release_dir_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "evidence.json"
            rc = v.main(
                [
                    "--pkg",
                    str(Path(td) / "missing.pkg"),
                    "--release-dir",
                    str(Path(td) / "missing-release"),
                    "--work-dir",
                    str(Path(td) / "work"),
                    "--output",
                    str(out),
                    "--quiet",
                ]
            )
            self.assertEqual(rc, 1)
            ev = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(ev["verdict"], "FAIL")
            names = {f["name"] for f in ev["failures"]}
            self.assertIn("delivery.pkg.exists", names)

    def test_dummy_pkg_fails_closed_and_rejects_test_label(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            pkg = Path(td) / "TEST-INCOMPLETE-interim.pkg"
            pkg.write_bytes(b"XXXX" + b"\x00" * 60)
            rel = Path(td) / "release"
            rel.mkdir()
            out = Path(td) / "evidence.json"
            rc = v.main(
                [
                    "--pkg",
                    str(pkg),
                    "--release-dir",
                    str(rel),
                    "--work-dir",
                    str(Path(td) / "work"),
                    "--pkg-sha256",
                    "0" * 64,
                    "--pkg-bytes",
                    "64",
                    "--delivery-label",
                    "TEST-INCOMPLETE-NOT-RELEASE",
                    "--output",
                    str(out),
                    "--quiet",
                ]
            )
            self.assertEqual(rc, 1)
            ev = json.loads(out.read_text(encoding="utf-8"))
            names = {f["name"] for f in ev["failures"]}
            self.assertIn("delivery.pkg.sha256", names)
            self.assertIn("delivery.pkg.magic", names)
            self.assertIn("delivery.final_label.no_delivery_label", names)
            self.assertIn("metadata.package_report.exists", names)
            self.assertEqual(ev["verdict"], "FAIL")

    def test_clean_exit_code_2_on_bad_args(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT)],
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
