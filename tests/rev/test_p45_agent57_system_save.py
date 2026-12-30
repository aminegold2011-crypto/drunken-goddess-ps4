#!/usr/bin/env python3
"""Tests for p45 helper agent-57: BCS_SystemSaveGame / SystemData.sav and
BCS_UserSettingsSubsystem LastWindowTitle (GameUserSettings.ini section).

Stdlib-only unittest.  Exe anchor test skips cleanly when the original
shipping executable is absent from this machine; all codec/vector tests are
self-contained via tests/rev/p45_agent57_vectors/.
"""
from __future__ import annotations

import hashlib
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools" / "rev"))
import p45_agent57_probe as probe  # noqa: E402

VECTOR_DIR = REPO_ROOT / "tests" / "rev" / "p45_agent57_vectors"
TOOL_PATH = REPO_ROOT / "tools" / "rev" / "p45_agent57_probe.py"

EXPECTED_VECTORS = {
    "bcs_system_default.sav": (1769, "4bc2ebdeb2ec01d3b429e6a065b3fe0643d79061bf44d115fc489a2f55824b2a"),
    "bcs_system_culture_v3_enus.sav": (1869, "d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071"),
    "bcs_system_v3_utf16_ja.sav": (1871, "681964339fd55bec5e6384a3947780d6b4488f14259fd0cb9bcd98c8b47770a7"),
    "agent57_system_v1_enus.sav": (1869, "f0805f6774bda9a54a7b853774f8cffbd2d457ec023b80888c43976ca13e039b"),
    "agent57_system_v1_noculture.sav": (1818, "de2b5d5a0be1e47abcc2fb97b9678be21ec293e7b77a8f7bf01f4ab8151d8e4e"),
    "agent57_system_unknown_prop.sav": (1912, "2edf704b02a9d1ce62f3df0ef4151a8a3858a41cb2afaa9309d31e79ec73d2fd"),
    "agent57_system_v4_newer.sav": (1869, "ea38229a36f7a0632680d8fea54b466037b2c55866d159706d70933334d073b6"),
    "agent57_system_guid_trailer.sav": (1885, "3d53a5fbd7e817867a3ccf45ac62d193e73cc7f62a4da8f25e48d19fd4f91c74"),
    "agent57_ini_real_section.ini": (87, "b64347aad94ccb0e9e9aa08c3e6bfcfd4d81fdf0a3aa4fc67fb6adb73e893ba7"),
    "agent57_ini_section_no_key.ini": (63, "c48b5fe372147fb9507ff906980773a78a31e36f2d648eda4d0af9ff300305b9"),
    "agent57_ini_no_section.ini": (100, "e6b1ff1763cc7983222ec471bce8c0901f6ec64f31682bcc753e27d088b4d05e"),
    "agent57_ini_lf_section.ini": (83, "43b105d479f255ac865e97ce84014cdb48c717fb610acab3c7356bba4123a8ad"),
}


def read_vector(name: str) -> bytes:
    return (VECTOR_DIR / name).read_bytes()


class ExeAnchorTests(unittest.TestCase):
    @unittest.skipUnless(probe.DEFAULT_EXE.is_file(), "original shipping exe not present")
    def test_static_anchors_and_code_digests(self):
        result = probe.check_exe_anchors()
        self.assertNotEqual(result["status"], "exe_mismatch",
                            f"exe hash/size mismatch: {result.get('sha256')} {result.get('size')}")
        self.assertEqual(result["status"], "ok",
                         json.dumps({
                             "anchors_failed": result.get("anchors_failed", [])[:8],
                             "digests_failed": result.get("code_digests_failed", [])[:8],
                             "error": result.get("error"),
                         }, indent=2))
        self.assertGreaterEqual(result["anchors_total"], 250)
        self.assertEqual(result["code_digests_total"], 14)
        self.assertIn("config_globals_init", result["groups"])
        # mappings confirmed by the anchors
        self.assertEqual(result["pe_image_base"], "0x140000000")

    def test_cli_exe_missing_behavior_without_original_exe(self):
        missing = str(REPO_ROOT / "does-not-exist-shipping.exe")
        p = subprocess.run([sys.executable, str(TOOL_PATH), "--check", "--json", "--exe", missing],
                           capture_output=True, text=True, check=False)
        self.assertEqual(p.returncode, 0, p.stderr)
        doc = json.loads(p.stdout)
        self.assertEqual(doc["exe_check"]["status"], "exe_missing")
        p2 = subprocess.run([sys.executable, str(TOOL_PATH), "--check", "--require-exe", "--exe", missing],
                            capture_output=True, text=True, check=False)
        self.assertEqual(p2.returncode, 1)

    @unittest.skipUnless(probe.DEFAULT_EXE.is_file(), "original shipping exe not present")
    def test_cli_check_json_ok(self):
        p = subprocess.run([sys.executable, str(TOOL_PATH), "--check", "--json", "--require-exe"],
                           capture_output=True, text=True, check=False)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        doc = json.loads(p.stdout)
        self.assertEqual(doc["exe_check"]["status"], "ok")
        self.assertEqual(doc["exe_check"]["anchors_failed"], [])


class FStringAndHeaderTests(unittest.TestCase):
    def test_fstring_wire_forms(self):
        self.assertEqual(probe.encode_fstring(""), b"\x00\x00\x00\x00")
        self.assertEqual(probe.encode_fstring("en-US"), b"\x06\x00\x00\x00en-US\x00")
        raw = probe.encode_fstring("日本語")
        self.assertEqual(raw[:4], struct.pack("<i", -4))
        self.assertEqual(raw[4:], "日本語\x00".encode("utf-16-le"))
        fs, end = probe.decode_fstring_at(raw, 0)
        self.assertEqual((fs.text, fs.utf16, end), ("日本語", True, len(raw)))

    def test_default_header_layout_and_roundtrip(self):
        header = probe.default_header()
        data = probe.serialize_header(header)
        class_wire = probe.FString.from_text(probe.CLASS_SYSTEM_SAVEGAME).encode()
        self.assertEqual(len(data), 1755)
        self.assertEqual(len(data) - len(class_wire), 0x6B4)  # shared header prefix 1716 B
        self.assertEqual(len(probe.CUSTOM_VERSIONS), 83)
        self.assertEqual(header.class_name.text, "/Script/Bacchus.BCS_SystemSaveGame")
        doc = probe.parse_system_save(read_vector("bcs_system_default.sav"))
        self.assertEqual(doc.header.file_version, 3)
        self.assertEqual(doc.header.ue4_version, 522)
        self.assertEqual(doc.header.ue5_version, 1018)
        self.assertEqual((doc.header.engine_major, doc.header.engine_minor,
                          doc.header.engine_patch, doc.header.engine_changelist), (5, 8, 4, 58902052))
        self.assertEqual(doc.header.engine_branch.text, "++UE5+Release-5.8")
        self.assertEqual(doc.header.custom_versions, probe.CUSTOM_VERSIONS)
        self.assertEqual(doc.leading_byte, 0)
        self.assertEqual((doc.trailer_flag, doc.trailer_guid), (0, b""))

    def test_header_policy_refusals(self):
        base = read_vector("bcs_system_default.sav")
        with self.assertRaises(probe.CodecError) as cm:
            probe.parse_system_save(b"XXXX" + base[4:])
        self.assertEqual(cm.exception.code, "INVALID_ENVELOPE")
        with self.assertRaises(probe.CodecError) as cm:
            probe.parse_system_save(base[:4] + struct.pack("<i", 2) + base[8:])
        self.assertEqual(cm.exception.code, "UNSUPPORTED_VERSION")
        v4 = base[:4] + struct.pack("<i", 4) + base[8:]
        with self.assertRaises(probe.CodecError) as cm:
            probe.parse_system_save(v4)
        self.assertEqual(cm.exception.code, "UNSUPPORTED_VERSION")
        tolerant = probe.parse_system_save(v4, probe.ORIGINAL_TOLERANT_POLICY)
        self.assertEqual(tolerant.header.file_version, 4)
        self.assertEqual(tolerant.serialize(), v4)
        old_ue4 = base[:8] + struct.pack("<i", 521) + base[12:]
        with self.assertRaises(probe.CodecError) as cm:
            probe.parse_system_save(old_ue4)
        self.assertEqual(cm.exception.code, "UNSUPPORTED_VERSION")
        self.assertEqual(probe.parse_system_save(old_ue4, probe.ORIGINAL_TOLERANT_POLICY).header.ue4_version, 521)
        with self.assertRaises(probe.CodecError) as cm:
            probe.serialize_header(probe.GvasHeader(custom_version_format=2))
        self.assertEqual(cm.exception.code, "UNSUPPORTED_VERSION")


class SystemSaveCodecTests(unittest.TestCase):
    def test_all_vectors_hashes_and_roundtrip(self):
        for name, (size, digest) in EXPECTED_VECTORS.items():
            if not name.endswith(".sav"):
                continue
            data = read_vector(name)
            self.assertEqual(len(data), size, name)
            self.assertEqual(hashlib.sha256(data).hexdigest(), digest, name)
            doc = probe.parse_system_save(data)
            self.assertEqual(doc.serialize(), data, f"roundtrip mismatch: {name}")

    def test_known_vector_values(self):
        default = probe.parse_system_save(read_vector("bcs_system_default.sav"))
        self.assertEqual((default.save_data_version, default.culture_name.text, default.extra_properties),
                         (0, "", []))
        self.assertEqual(len(default.serialize()), 1769)

        enus = probe.parse_system_save(read_vector("bcs_system_culture_v3_enus.sav"))
        self.assertEqual((enus.save_data_version, enus.culture_name.text, enus.culture_name.utf16),
                         (3, "en-US", False))
        self.assertEqual(enus.culture_name.raw, b"en-US\x00")

        ja = probe.parse_system_save(read_vector("bcs_system_v3_utf16_ja.sav"))
        self.assertEqual((ja.save_data_version, ja.culture_name.text, ja.culture_name.utf16),
                         (3, "日本語", True))
        self.assertEqual(len(ja.culture_name.raw), 8)  # 3 chars + NUL in UTF-16LE

        v1 = probe.parse_system_save(read_vector("agent57_system_v1_enus.sav"))
        self.assertEqual((v1.save_data_version, v1.culture_name.text), (1, "en-US"))
        self.assertIn(b"SaveDataVersion", read_vector("agent57_system_v1_enus.sav"))

        noculture = probe.parse_system_save(read_vector("agent57_system_v1_noculture.sav"))
        self.assertEqual((noculture.save_data_version, noculture.culture_name.text), (1, ""))
        self.assertNotIn(b"CultureName", read_vector("agent57_system_v1_noculture.sav"))
        self.assertNotIn(b"SaveDataVersion", read_vector("bcs_system_default.sav"))

    def test_unknown_property_preserved_raw(self):
        data = read_vector("agent57_system_unknown_prop.sav")
        doc = probe.parse_system_save(data)
        self.assertEqual(len(doc.extra_properties), 1)
        prop = doc.extra_properties[0]
        self.assertEqual(prop.name.text, "ExtraFlag")
        self.assertEqual(prop.type_tree.name.text, "IntProperty")
        self.assertEqual(prop.payload, struct.pack("<i", 7))
        self.assertEqual(doc.serialize(), data)
        # omitting the extra property matches the v1 en-US vector
        doc.extra_properties.clear()
        self.assertEqual(doc.serialize(), read_vector("agent57_system_v1_enus.sav"))

    def test_save_data_version_host_policy(self):
        for version in (0, 1, 2, 3):
            doc = probe.load_system_save(probe.build_system_save(version, "en-US"))
            self.assertEqual(doc.save_data_version, version)
        newer = probe.parse_system_save(read_vector("agent57_system_v4_newer.sav"))
        self.assertEqual(newer.save_data_version, 4)  # raw parse is structural only
        with self.assertRaises(probe.CodecError) as cm:
            probe.validate_system_save(newer)
        self.assertEqual(cm.exception.code, "UNSUPPORTED_VERSION")
        with self.assertRaises(probe.CodecError) as cm:
            probe.load_system_save(read_vector("agent57_system_v4_newer.sav"))
        self.assertEqual(cm.exception.code, "UNSUPPORTED_VERSION")
        negative = probe.build_system_save(-1, "en-US")
        with self.assertRaises(probe.CodecError) as cm:
            probe.load_system_save(negative)
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")

    def test_guid_trailer_flag1(self):
        data = read_vector("agent57_system_guid_trailer.sav")
        doc = probe.parse_system_save(data)
        self.assertEqual(doc.trailer_flag, 1)
        self.assertEqual(doc.trailer_guid, probe.GUID_TRAILER_VECTOR)
        self.assertEqual(len(data), 1885)
        self.assertTrue(data.endswith(b"None\x00" + b"\x01\x00\x00\x00" + probe.GUID_TRAILER_VECTOR))
        self.assertEqual(doc.serialize(), data)
        # flag=1 requires a full 16-byte GUID and nothing else
        flag1_short = data[:-1]
        with self.assertRaises(probe.CodecError) as cm:
            probe.parse_system_save(flag1_short)
        self.assertEqual(cm.exception.code, "PARSE_ERROR")
        flag1_extra = data + b"\x00"
        with self.assertRaises(probe.CodecError) as cm:
            probe.parse_system_save(flag1_extra)
        self.assertEqual(cm.exception.code, "PARSE_ERROR")
        # writer emits only flag 0 or 1 (agent-11 serializing-path gate)
        bad = probe.SystemSaveDocument(trailer_flag=2)
        with self.assertRaises(probe.CodecError) as cm:
            bad.serialize()
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")
        with self.assertRaises(probe.CodecError) as cm:
            probe.parse_system_save(data[:-16] + b"\x02\x00\x00\x00" + data[-16:])
        self.assertEqual(cm.exception.code, "PARSE_ERROR")

    def test_structural_and_kind_errors(self):
        base = read_vector("bcs_system_default.sav")
        with self.assertRaises(probe.CodecError) as cm:
            probe.parse_system_save(base[:-1])
        self.assertEqual(cm.exception.code, "PARSE_ERROR")
        with self.assertRaises(probe.CodecError) as cm:
            probe.parse_system_save(base + b"\x00")
        self.assertEqual(cm.exception.code, "PARSE_ERROR")
        wrong_class = probe.SystemSaveDocument(
            header=probe.GvasHeader(class_name=probe.FString.from_text("/Script/Bacchus.BCS_SaveGame"))
        ).serialize()
        with self.assertRaises(probe.CodecError) as cm:
            probe.parse_system_save(wrong_class)
        self.assertEqual(cm.exception.code, "KIND_MISMATCH")
        with self.assertRaises(probe.CodecError) as cm:
            probe.encode_int_property("TooBig", 0x80000000)
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")
        # wrong type for a known property name is a KIND_MISMATCH
        bad_prop = probe.RawProperty(
            probe.FString.from_text("SaveDataVersion"),
            probe.TypeNode(probe.FString.from_text("StrProperty")),
            0,
            probe.encode_fstring("3"),
        )
        bad = probe.SystemSaveDocument(extra_properties=[bad_prop]).serialize()
        with self.assertRaises(probe.CodecError) as cm:
            probe.parse_system_save(bad)
        self.assertEqual(cm.exception.code, "KIND_MISMATCH")

    def test_generated_vectors_match_committed(self):
        generated = probe.build_vectors()
        self.assertEqual(set(generated), set(EXPECTED_VECTORS))
        for name, data in generated.items():
            size, digest = EXPECTED_VECTORS[name]
            self.assertEqual(len(data), size, name)
            self.assertEqual(hashlib.sha256(data).hexdigest(), digest, name)
            self.assertEqual(read_vector(name), data, name)


class IniLastWindowTitleTests(unittest.TestCase):
    def test_real_section_vector(self):
        data = read_vector("agent57_ini_real_section.ini")
        self.assertEqual(data, b"[/Script/Bacchus.BCS_UserSettingsSubsystem]\r\n"
                               b"LastWindowTitle=Drunken Goddess Reflux\r\n\r\n")
        self.assertEqual(probe.read_ini_title(data), "Drunken Goddess Reflux")
        self.assertEqual(probe.read_ini_title(read_vector("agent57_ini_lf_section.ini")),
                         "Drunken Goddess Reflux")

    def test_missing_key_or_section_returns_none(self):
        self.assertIsNone(probe.read_ini_title(read_vector("agent57_ini_section_no_key.ini")))
        no_section = read_vector("agent57_ini_no_section.ini")
        self.assertIsNone(probe.read_ini_title(no_section))
        self.assertIsNone(probe.read_ini_title(b""))

    def test_replace_preserves_crlf_and_surroundings(self):
        data = read_vector("agent57_ini_real_section.ini")
        new = probe.write_ini_title(data, "New Title")
        self.assertEqual(new, b"[/Script/Bacchus.BCS_UserSettingsSubsystem]\r\n"
                              b"LastWindowTitle=New Title\r\n\r\n")
        self.assertEqual(probe.read_ini_title(new), "New Title")
        lf = read_vector("agent57_ini_lf_section.ini")
        lf_new = probe.write_ini_title(lf, "LF Title")
        self.assertEqual(lf_new, b"[/Script/Bacchus.BCS_UserSettingsSubsystem]\n"
                                 b"LastWindowTitle=LF Title\n")

    def test_insert_into_existing_section(self):
        data = read_vector("agent57_ini_section_no_key.ini")
        new = probe.write_ini_title(data, "Added")
        self.assertEqual(new, b"[/Script/Bacchus.BCS_UserSettingsSubsystem]\r\n"
                              b"LastWindowTitle=Added\r\nSomeOtherKey=1\r\n\r\n")
        self.assertEqual(probe.read_ini_title(new), "Added")
        self.assertIn(b"SomeOtherKey=1", new)

    def test_create_section_when_absent(self):
        original = read_vector("agent57_ini_no_section.ini")
        new = probe.write_ini_title(original, "Drunken Goddess Reflux")
        self.assertTrue(new.startswith(original))
        self.assertTrue(new.endswith(b"\r\n[/Script/Bacchus.BCS_UserSettingsSubsystem]\r\n"
                                     b"LastWindowTitle=Drunken Goddess Reflux\r\n"))
        self.assertEqual(probe.read_ini_title(new), "Drunken Goddess Reflux")
        self.assertIn(b"[ScalabilityGroups]\r\nsg.ResolutionQuality=100\r\n", new)
        empty = probe.write_ini_title(b"", "T")
        self.assertEqual(empty, b"[/Script/Bacchus.BCS_UserSettingsSubsystem]\r\nLastWindowTitle=T\r\n")

    def test_utf8_title_and_line_injection_refusal(self):
        data = read_vector("agent57_ini_real_section.ini")
        title = "Drunken Goddess Reflux — 日本語"
        new = probe.write_ini_title(data, title)
        self.assertEqual(probe.read_ini_title(new), title)
        self.assertIn(title.encode("utf-8"), new)
        self.assertTrue(new.endswith(b"\r\n\r\n"))
        with self.assertRaises(probe.CodecError) as cm:
            probe.write_ini_title(data, "bad\r\nInjected=1")
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")
        with self.assertRaises(probe.CodecError) as cm:
            probe.read_ini_title(b"\xff\xfe")
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")

    def test_section_and_key_matching_case_insensitive(self):
        text = "[/script/bacchus.bcs_usersettingssubsystem]\r\nlastwindowtitle=Case Test\r\n"
        self.assertEqual(probe.get_last_window_title(text), "Case Test")
        updated = probe.set_last_window_title(text, "Changed")
        self.assertIn("lastwindowtitle=Changed\r\n", updated)


class VectorEmitCliTests(unittest.TestCase):
    def test_emit_vectors_cli_reproduces_committed_files(self):
        with tempfile.TemporaryDirectory() as td:
            p = subprocess.run([sys.executable, str(TOOL_PATH), "--emit-vectors", td, "--json"],
                               capture_output=True, text=True, check=False)
            self.assertEqual(p.returncode, 0, p.stderr)
            manifest = json.loads(p.stdout)["vectors"]
            self.assertEqual(set(manifest), set(EXPECTED_VECTORS))
            for name, (size, digest) in EXPECTED_VECTORS.items():
                self.assertEqual(manifest[name], {"size": size, "sha256": digest}, name)
                self.assertEqual((Path(td) / name).read_bytes(), read_vector(name), name)


if __name__ == "__main__":
    unittest.main()
