#!/usr/bin/env python3
"""Regression tests for the p45 agent-11 independent GVAS core probe.

Run from the repo root:
    python -m unittest tests.rev.test_p45_agent11_gvas_probe -v
or directly:
    python tests/rev/test_p45_agent11_gvas_probe.py
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROBE_PATH = ROOT / "tools" / "rev" / "p45_agent11_gvas_probe.py"
VECTORS_DIR = ROOT / "tests" / "rev" / "p45_agent11_vectors"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)


def _load_probe():
    spec = importlib.util.spec_from_file_location("p45_agent11_gvas_probe", PROBE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules["p45_agent11_gvas_probe"] = module
    spec.loader.exec_module(module)
    return module


probe = _load_probe()


class P45Agent11GvasProbeTests(unittest.TestCase):
    def test_selfcheck_passes(self) -> None:
        result = probe.selfcheck()
        self.assertEqual(result["status"], "pass", result["failures"])
        self.assertEqual(result["vectors_total"], 30)
        self.assertEqual(result["ok_vectors"], 12)
        self.assertEqual(result["error_vectors"], 18)
        self.assertEqual(result["byte_roundtrip_ok"], 12)
        self.assertEqual(result["strict_divergence_ok"], 3)
        self.assertEqual(result["failures"], [])

    def test_pinned_default_hashes(self) -> None:
        manifest = json.loads((VECTORS_DIR / "manifest.json").read_text(encoding="utf-8"))
        hashes = {e["name"]: e["sha256"] for e in manifest["files"]}
        self.assertEqual(
            hashes["default_BCS_SaveGame_83.sav"],
            "f447f99c8a5871bb38bd039d4cbe1739dd5390f5cfc137536fefaa62086a5fb2",
        )
        self.assertEqual(
            hashes["default_BCS_GameUserSettings_83.sav"],
            "026bf8f71a170a94a8fb48dc2d9371b2cf7e6c1a560210c8255a725c36ac6e52",
        )

    def test_committed_vectors_check_pass(self) -> None:
        result = probe.check_vectors(VECTORS_DIR)
        self.assertEqual(result["status"], "pass", result["failures"])
        self.assertEqual(result["files"], 30)
        self.assertEqual(result["ok_vectors"], 12)
        self.assertEqual(result["error_vectors"], 18)
        self.assertEqual(result["byte_roundtrip_ok"], 12)

    def test_vectors_and_manifest_regenerate_byte_exact(self) -> None:
        with tempfile.TemporaryDirectory(prefix="p45_agent11_vec_") as tmp:
            out = Path(tmp)
            probe.write_vectors(out)
            manifest_name = "manifest.json"
            self.assertTrue((out / manifest_name).exists())
            committed_files = sorted(p.name for p in VECTORS_DIR.iterdir() if p.is_file())
            regenerated_files = sorted(p.name for p in out.iterdir() if p.is_file())
            self.assertEqual(committed_files, regenerated_files)
            for name in committed_files:
                self.assertEqual(
                    (out / name).read_bytes(),
                    (VECTORS_DIR / name).read_bytes(),
                    f"regenerated {name} differs from committed vector",
                )

    def test_default_container_layout_offsets(self) -> None:
        data = (VECTORS_DIR / "default_BCS_SaveGame_83.sav").read_bytes()
        self.assertEqual(len(data), 1763)
        self.assertEqual(data[0:4], b"GVAS")
        self.assertEqual(int.from_bytes(data[4:8], "little", signed=True), 3)
        self.assertEqual(int.from_bytes(data[8:12], "little", signed=True), 522)
        self.assertEqual(int.from_bytes(data[12:16], "little", signed=True), 1018)
        self.assertEqual(int.from_bytes(data[0x30:0x34], "little", signed=True), 3)
        self.assertEqual(int.from_bytes(data[0x34:0x38], "little", signed=True), 83)
        self.assertEqual(data[0x6B4:0x6B8], b"\x1d\x00\x00\x00")
        self.assertEqual(data[0x6B8 : 0x6B8 + 29], b"/Script/Bacchus.BCS_SaveGame\x00")
        self.assertEqual(data[0x6D5], 0x00)  # post-class leading byte
        self.assertEqual(data[0x6D6:0x6DF], b"\x05\x00\x00\x00None\x00")
        self.assertEqual(data[0x6DF:0x6E3], b"\x00\x00\x00\x00")  # GUID flag 0
        # The parser and serializer reproduce the exact container.
        doc = probe.parse_document(data, probe.ParseOptions())
        self.assertEqual(probe.serialize_document(doc), data)

    def test_trailer_is_guid_presence_flag(self) -> None:
        data = (VECTORS_DIR / "leading_ff_trailer_flag_1_guid.sav").read_bytes()
        doc = probe.parse_document(data, probe.ParseOptions())
        self.assertEqual(doc.leading_byte, 0xFF)
        self.assertEqual(doc.guid_flag, 1)
        self.assertIsNotNone(doc.guid)
        self.assertEqual(len(doc.guid), 16)
        summary = probe.document_summary(doc)
        self.assertEqual(summary["trailer_flag"], 1)
        self.assertEqual(len(summary["trailer_hex"]), 40)  # 4-byte flag + 16-byte GUID
        self.assertEqual(probe.serialize_document(doc), data)
        # A GUID-bearing document needs exactly 16 bytes after flag=1.
        with self.assertRaises(probe.GvasError) as ctx:
            probe.parse_document((VECTORS_DIR / "truncated_guid.sav").read_bytes())
        self.assertEqual(ctx.exception.code, "truncated_guid")
        # Serializer refuses flag=1 without a GUID and flag=0 with GUID bytes.
        bad = probe.default_document()
        bad.guid_flag = 1
        with self.assertRaises(probe.GvasError) as ctx:
            probe.serialize_document(bad)
        self.assertEqual(ctx.exception.code, "invalid_guid")
        bad = probe.default_document()
        bad.guid = bytes(16)
        with self.assertRaises(probe.GvasError) as ctx:
            probe.serialize_document(bad)
        self.assertEqual(ctx.exception.code, "invalid_guid")
        # Flag values > 1 are rejected by the helper parser.
        with self.assertRaises(probe.GvasError) as ctx:
            probe.parse_document((VECTORS_DIR / "invalid_guid_flag.sav").read_bytes())
        self.assertEqual(ctx.exception.code, "invalid_guid_flag")

    def test_header_version_policy(self) -> None:
        for name in ("fileversion_4_83.sav", "fileversion_65_83.sav"):
            data = (VECTORS_DIR / name).read_bytes()
            doc = probe.parse_document(data, probe.ParseOptions())
            self.assertIn("file_version_not_3", doc.warnings)
            self.assertEqual(probe.serialize_document(doc), data)
            with self.assertRaises(probe.GvasError) as ctx:
                probe.parse_document(data, probe.ParseOptions(strict=True))
            self.assertEqual(ctx.exception.code, "unsupported_file_version")
        data = (VECTORS_DIR / "custom_format_4.sav").read_bytes()
        doc = probe.parse_document(data, probe.ParseOptions())
        self.assertIn("custom_version_format_not_3", doc.warnings)
        self.assertEqual(probe.serialize_document(doc), data)
        with self.assertRaises(probe.GvasError) as ctx:
            probe.parse_document(data, probe.ParseOptions(strict=True))
        self.assertEqual(ctx.exception.code, "unsupported_custom_version_format")
        with self.assertRaises(probe.GvasError) as ctx:
            probe.parse_document((VECTORS_DIR / "fileversion_2_legacy.sav").read_bytes())
        self.assertEqual(ctx.exception.code, "legacy_file_version")
        with self.assertRaises(probe.GvasError) as ctx:
            probe.parse_document((VECTORS_DIR / "bad_magic.sav").read_bytes())
        self.assertEqual(ctx.exception.code, "bad_magic")

    def test_property_stream_typed_and_opaque(self) -> None:
        scalars = probe.parse_document((VECTORS_DIR / "props_all_scalars.sav").read_bytes())
        self.assertEqual(
            [p.name.text for p in scalars.properties],
            [
                "Score", "HighScore", "BigSigned", "BigUnsigned", "Speed", "Ratio",
                "bFlagOn", "bFlagOff", "PlayerName", "MapName", "Mode", "SavedAt",
                "Cursor", "Location", "Nested", "Blob",
            ],
        )
        typed = {p.name.text: p for p in scalars.properties if p.typed}
        self.assertEqual(typed["Score"].value, -123456)
        self.assertEqual(typed["HighScore"].value, 4000000000)
        self.assertEqual(typed["BigSigned"].value, -9007199254740993)
        self.assertEqual(typed["BigUnsigned"].value, 12345678901234567890)
        self.assertAlmostEqual(typed["Speed"].value, 1.5, places=6)
        self.assertAlmostEqual(typed["Ratio"].value, 2.25, places=12)
        self.assertIs(typed["bFlagOn"].value, True)
        self.assertEqual(typed["bFlagOn"].tag, 0x10)
        self.assertIs(typed["bFlagOff"].value, False)
        self.assertEqual(typed["bFlagOff"].tag, 0x00)
        self.assertEqual(typed["PlayerName"].value.text, "hello GVAS")
        self.assertEqual(typed["MapName"].value.text, "Player_01")
        self.assertEqual(typed["Mode"].value.text, "E_TestType::Alpha")
        self.assertEqual(typed["SavedAt"].tag, 0x08)
        self.assertEqual(typed["SavedAt"].value, 638000000000000000)
        self.assertEqual(typed["Cursor"].value, (-7, 42))
        self.assertEqual(len(typed["Location"].value), 12)
        self.assertEqual(
            [(q.name.text, q.value) for q in typed["Nested"].value],
            [("Value", 77), ("Label", probe.FStringVal.from_text("nested"))],
        )
        self.assertFalse(scalars.properties[-1].typed)
        self.assertEqual(scalars.properties[-1].name.text, "Blob")
        self.assertEqual(probe.serialize_document(scalars), (VECTORS_DIR / "props_all_scalars.sav").read_bytes())

        cols = probe.parse_document((VECTORS_DIR / "props_collections.sav").read_bytes())
        self.assertEqual([p.name.text for p in cols.properties], ["Ints", "Names", "Entries", "Counters", "NamedCounts"])
        self.assertTrue(all(p.typed for p in cols.properties))

        uni = probe.parse_document((VECTORS_DIR / "props_unicode_strings.sav").read_bytes())
        self.assertEqual([p.name.text for p in uni.properties], ["Greeting", "Empty", "ZeroLenName"])
        self.assertTrue(uni.properties[0].value.utf16)
        self.assertEqual(uni.properties[0].value.text, "Gr\u00fc\u00dfe \u4e16\u754c")
        self.assertEqual(uni.properties[1].value.text, "")
        self.assertEqual(uni.properties[1].value.utf16, False)
        self.assertEqual(uni.properties[2].value.text, "")

        opaque = probe.parse_document((VECTORS_DIR / "props_unknown_struct_raw.sav").read_bytes())
        self.assertEqual(len(opaque.properties), 1)
        self.assertFalse(opaque.properties[0].typed)
        self.assertEqual(probe.serialize_document(opaque), (VECTORS_DIR / "props_unknown_struct_raw.sav").read_bytes())

    def test_malformed_property_vectors_error_codes(self) -> None:
        manifest = json.loads((VECTORS_DIR / "manifest.json").read_text(encoding="utf-8"))
        checked = 0
        for entry in manifest["files"]:
            exp = entry["expect"]
            if exp["parse"] != "error":
                continue
            data = (VECTORS_DIR / entry["name"]).read_bytes()
            with self.assertRaises(probe.GvasError, msg=entry["name"]) as ctx:
                probe.parse_document(data, probe.ParseOptions())
            self.assertEqual(ctx.exception.code, exp["error"], entry["name"])
            checked += 1
        self.assertEqual(checked, 18)

    def test_exe_anchors_when_original_available(self) -> None:
        exe = Path(os.environ.get("DG_P45_EXE", str(DEFAULT_EXE)))
        if not exe.exists():
            self.skipTest(f"original shipping exe not present at {exe}")
        anchors = probe.verify_exe_anchors(exe)
        self.assertEqual(anchors["status"], "pass", anchors["failures"])
        self.assertTrue(anchors["exe_sha256_matches_pinned"])
        self.assertEqual(anchors["code_anchors"], {"checked": 35, "passed": 35})
        self.assertEqual(anchors["call_anchors"], {"checked": 11, "passed": 11})
        self.assertEqual(anchors["qword_anchors"], {"checked": 4, "passed": 4})


if __name__ == "__main__":
    unittest.main(verbosity=2)
