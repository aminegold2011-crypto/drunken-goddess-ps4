#!/usr/bin/env python3
"""Verification suite for the p12 recovered save-format codec (agent-52).

Covers the GVAS container, tagged property grammar, typed BCS_SaveGame /
BCS_SystemSaveGame / BCS_GameUserSettings schemas, corrupt/newer-save refusal,
byte-exact round-trips of all committed vectors, the lossless
GameUserSettings.ini model, and recovered save paths/slots.

Run from repo root::

    python -m unittest discover -s tests/gameplay -p "test_bcs_save_codec.py" -v
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import math
import struct
import sys
import unittest
from pathlib import Path

VECTORS = Path(__file__).resolve().parent / "save_vectors"
REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS = REPO_ROOT / "tools" / "gameplay"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import bcs_save_codec as C  # noqa: E402
import gen_save_vectors as G  # noqa: E402


def vec(name: str) -> bytes:
    return (VECTORS / name).read_bytes()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def default_save_doc() -> C.GvasDocument:
    return C.parse_gvas(vec("bcs_savegame_default.sav"), C.ORIGINAL_TOLERANT_POLICY)


# ---------------------------------------------------------------------------
# Vectors / manifest
# ---------------------------------------------------------------------------


class VectorTests(unittest.TestCase):
    def test_manifest_matches_files_and_generator(self):
        manifest = json.loads((VECTORS / "manifest.json").read_text(encoding="utf-8"))
        generated = G.build_vectors()
        self.assertEqual(manifest, json.loads(G.manifest_bytes(G.build_manifest(generated)).decode("utf-8")))
        names = {f["name"] for f in manifest["files"]}
        self.assertEqual(names, set(generated))
        on_disk = {p.name for p in VECTORS.iterdir() if p.is_file()}
        self.assertEqual(on_disk, names | {"manifest.json"})
        for entry in manifest["files"]:
            data = (VECTORS / entry["name"]).read_bytes()
            self.assertEqual(len(data), entry["bytes"], entry["name"])
            self.assertEqual(sha256(data), entry["sha256"], entry["name"])
            self.assertEqual(data, generated[entry["name"]][0], entry["name"])
            self.assertIn(entry["provenance"], ("capture-identical", "synthetic"))
            self.assertTrue(entry["description"])

    def test_pinned_spec_hashes(self):
        for name, (sha, size) in G.PINNED_SPEC_HASHES.items():
            data = vec(name)
            self.assertEqual(len(data), size, name)
            self.assertEqual(sha256(data), sha, name)

    def test_provenance_counts(self):
        manifest = json.loads((VECTORS / "manifest.json").read_text(encoding="utf-8"))
        prov = {f["name"]: f["provenance"] for f in manifest["files"]}
        # 8 original-capture-identical saves + 3 synthetic spec variants.
        capture_sav = [n for n, p in prov.items() if n.endswith(".sav") and p == "capture-identical"]
        self.assertEqual(len(capture_sav), 8)
        self.assertEqual(sum(1 for n, p in prov.items() if n.endswith(".sav") and p == "synthetic"), 8)
        self.assertEqual(sum(1 for n in prov if n.endswith(".ini")), 4)


# ---------------------------------------------------------------------------
# Constants and header bytes
# ---------------------------------------------------------------------------


class HeaderBytesTests(unittest.TestCase):
    def test_shipping_constants(self):
        self.assertEqual(C.GVAS_MAGIC, b"GVAS")
        self.assertEqual(C.SAVE_FILE_VERSION, 3)
        self.assertEqual(C.UE4_VERSION, 522)
        self.assertEqual(C.UE5_VERSION, 1018)
        self.assertEqual((C.ENGINE_MAJOR, C.ENGINE_MINOR, C.ENGINE_PATCH), (5, 8, 4))
        self.assertEqual(C.ENGINE_CHANGELIST, 58902052)
        self.assertEqual(C.ENGINE_BRANCH, "++UE5+Release-5.8")
        self.assertEqual(C.CUSTOM_VERSION_FORMAT, 3)
        self.assertEqual(len(C.CUSTOM_VERSIONS), 83)
        self.assertEqual(len({g for g, _ in C.CUSTOM_VERSIONS}), 83)
        self.assertEqual(C.CUSTOM_VERSIONS[0], ("22d5549cbe4f26a846072194d082b461", 44))
        self.assertEqual(C.CUSTOM_VERSIONS[-1], ("cdb08acbde4b8ce7931362a862efe914", 0))

    def test_default_fixture_exact_offsets(self):
        b = vec("bcs_savegame_default.sav")
        self.assertEqual(len(b), 1763)
        self.assertEqual(b[0:4], b"GVAS")
        self.assertEqual(struct.unpack_from("<i", b, 4)[0], 3)
        self.assertEqual(struct.unpack_from("<ii", b, 8), (522, 1018))
        self.assertEqual(struct.unpack_from("<HHHI", b, 0x10), (5, 8, 4, 58902052))
        # EngineBranch FString at 0x1a: len 18 (17 chars + NUL) -> ends at 0x30.
        self.assertEqual(struct.unpack_from("<i", b, 0x1A)[0], 18)
        self.assertEqual(b[0x1E:0x30], b"++UE5+Release-5.8\x00")
        self.assertEqual(struct.unpack_from("<i", b, 0x30)[0], 3)
        self.assertEqual(struct.unpack_from("<i", b, 0x34)[0], 83)
        table = b[0x38:0x6B4]
        self.assertEqual(len(table), 83 * 20)
        entries = [(table[i * 20:i * 20 + 16].hex(), struct.unpack_from("<i", table, i * 20 + 16)[0])
                   for i in range(83)]
        self.assertEqual(entries, list(C.CUSTOM_VERSIONS))
        # SaveGameClassName FString at 0x6b4: len 29 (28 chars + NUL) -> 33 bytes.
        self.assertEqual(struct.unpack_from("<i", b, 0x6B4)[0], 29)
        self.assertEqual(b[0x6B8:0x6D5], b"/Script/Bacchus.BCS_SaveGame\x00")
        self.assertEqual(b[0x6D5], 0)  # post-class leading byte
        self.assertEqual(b[0x6D6:0x6DF], b"\x05\x00\x00\x00None\x00")
        self.assertEqual(b[0x6DF:0x6E3], b"\x00\x00\x00\x00")
        self.assertEqual(len(b), 0x6E3)

    def test_system_class_offset(self):
        b = vec("bcs_system_default.sav")
        self.assertEqual(len(b), 1769)
        self.assertEqual(struct.unpack_from("<i", b, 0x6B4)[0], 35)
        self.assertEqual(b[0x6B8:0x6DB], b"/Script/Bacchus.BCS_SystemSaveGame\x00")
        self.assertEqual(len(b"/Script/Bacchus.BCS_SystemSaveGame\x00"), 35)
        self.assertEqual(b[0x6DB], 0)  # post-class leading byte
        self.assertEqual(b[0x6DC:0x6E5], b"\x05\x00\x00\x00None\x00")
        self.assertEqual(b[0x6E5:0x6E9], b"\x00\x00\x00\x00")
        self.assertEqual(len(b), 0x6E9)

    def test_header_roundtrip_generic(self):
        h = C.default_header()
        raw = C.serialize_header(h)
        self.assertEqual(len(raw), 0x6B4 + 33)
        r = C._Reader(raw, "test")
        parsed = C.parse_header(r, C.DEFAULT_POLICY)
        self.assertEqual(r.remaining(), 0)
        self.assertEqual(parsed, h)
        self.assertEqual(C.serialize_header(parsed), raw)

    def test_header_field_validation_on_write(self):
        h = C.default_header()
        h.magic = b"GVAX"
        with self.assertRaises(C.CodecError) as cm:
            C.serialize_header(h)
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")

        h = C.default_header()
        h.file_version = 2
        with self.assertRaises(C.CodecError) as cm:
            C.serialize_header(h)
        self.assertEqual(cm.exception.code, "UNSUPPORTED_VERSION")

        h = C.default_header()
        h.custom_version_format = 2
        with self.assertRaises(C.CodecError) as cm:
            C.serialize_header(h)
        self.assertEqual(cm.exception.code, "UNSUPPORTED_VERSION")

        h = C.default_header()
        h.custom_versions = [("zz", 1)]
        with self.assertRaises(C.CodecError) as cm:
            C.serialize_header(h)
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")

        h = C.default_header()
        h.engine_major = 70000
        with self.assertRaises(C.CodecError) as cm:
            C.serialize_header(h)
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")


# ---------------------------------------------------------------------------
# FString wire form
# ---------------------------------------------------------------------------


class FStringTests(unittest.TestCase):
    def test_ascii_roundtrip(self):
        s = C.FString.from_text("None")
        self.assertEqual(s.encode(), b"\x05\x00\x00\x00None\x00")
        val, pos = C.parse_fstring_at(s.encode(), 0)
        self.assertEqual(pos, 9)
        self.assertEqual(val.text, "None")
        self.assertFalse(val.utf16)
        self.assertEqual(val.encode(), s.encode())

    def test_empty(self):
        s = C.FString.from_text("")
        self.assertEqual(s.encode(), b"\x00\x00\x00\x00")
        val, pos = C.parse_fstring_at(s.encode(), 0)
        self.assertEqual((val.text, pos, val.encode()), ("", 4, s.encode()))

    def test_utf16_negative_length(self):
        s = C.FString.from_text("日本語")
        self.assertTrue(s.utf16)
        raw = s.encode()
        self.assertEqual(struct.unpack_from("<i", raw, 0)[0], -4)  # 3 chars + NUL
        self.assertEqual(raw[4:], "日本語\x00".encode("utf-16-le"))
        val, pos = C.parse_fstring_at(raw, 0)
        self.assertEqual(pos, len(raw))
        self.assertEqual(val.text, "日本語")
        self.assertTrue(val.utf16)
        self.assertEqual(val.encode(), raw)
        ham = C.encode_fstring("café")
        self.assertEqual(struct.unpack_from("<i", ham, 0)[0], -5)
        self.assertEqual(C.parse_fstring_at(ham, 0)[0].text, "café")

    def test_fstring_errors(self):
        with self.assertRaises(C.CodecError) as cm:
            C.parse_fstring_at(b"\x01\x00", 0)
        self.assertEqual(cm.exception.code, "PARSE_ERROR")
        with self.assertRaises(C.CodecError) as cm:
            C.parse_fstring_at(struct.pack("<i", 10) + b"abc", 0)
        self.assertEqual(cm.exception.code, "PARSE_ERROR")
        with self.assertRaises(C.CodecError) as cm:
            C.parse_fstring_at(struct.pack("<i", -1) + b"a", 0)  # odd UTF-16 byte count
        self.assertEqual(cm.exception.code, "PARSE_ERROR")
        with self.assertRaises(C.CodecError) as cm:
            C.parse_fstring_at(struct.pack("<i", -3) + b"abcd", 0)  # truncated UTF-16
        self.assertEqual(cm.exception.code, "PARSE_ERROR")


# ---------------------------------------------------------------------------
# Generic + typed round-trips of the vectors
# ---------------------------------------------------------------------------


class VectorRoundTripTests(unittest.TestCase):
    SAVIDS_ALL = (
        "bcs_savegame_default.sav",
        "bcs_savegame_scalars.sav",
        "bcs_savegame_search_state.sav",
        "bcs_savegame_soul_array.sav",
        "bcs_savegame_map_int_int.sav",
        "bcs_savegame_map_name_int.sav",
        "bcs_savegame_unknown_field.sav",
        "bcs_savegame_future_data_version.sav",
        "bcs_savegame_file_version4.sav",
        "bcs_system_default.sav",
        "bcs_system_culture.sav",
        "p12_savegame_search_populated.sav",
        "p12_system_utf16.sav",
        "p12_settings_gvas_nondefault.sav",
        "p12_savegame_forward_props.sav",
    )
    STRICT_VALID = tuple(n for n in SAVIDS_ALL if n != "bcs_savegame_file_version4.sav")

    def test_generic_roundtrip_all_vectors_tolerant(self):
        for name in self.SAVIDS_ALL:
            with self.subTest(name=name):
                data = vec(name)
                doc = C.parse_gvas(data, C.ORIGINAL_TOLERANT_POLICY)
                self.assertEqual(C.serialize_gvas(doc), data)

    def test_typed_roundtrip_all_valid_vectors_tolerant(self):
        for name in self.SAVIDS_ALL:
            with self.subTest(name=name):
                data = vec(name)
                tf = C.load_typed(data, C.ORIGINAL_TOLERANT_POLICY)
                self.assertEqual(C.save_typed(tf), data)

    def test_strict_policy_roundtrip(self):
        for name in self.STRICT_VALID:
            with self.subTest(name=name):
                data = vec(name)
                tf = C.load_typed(data, C.DEFAULT_POLICY)
                self.assertEqual(C.save_typed(tf), data)

    def test_file_version4_policy(self):
        data = vec("bcs_savegame_file_version4.sav")
        self.assertEqual(data[4:8], struct.pack("<i", 4))
        with self.assertRaises(C.CodecError) as cm:
            C.parse_gvas(data, C.DEFAULT_POLICY)
        self.assertEqual(cm.exception.code, "UNSUPPORTED_VERSION")
        with self.assertRaises(C.CodecError) as cm:
            C.load_typed(data, C.DEFAULT_POLICY)
        self.assertEqual(cm.exception.code, "UNSUPPORTED_VERSION")
        doc = C.parse_gvas(data, C.ORIGINAL_TOLERANT_POLICY)
        self.assertEqual(doc.header.file_version, 4)
        self.assertEqual(C.serialize_gvas(doc), data)
        tf = C.load_typed(data, C.ORIGINAL_TOLERANT_POLICY)
        self.assertEqual(tf.header.file_version, 4)
        self.assertEqual(C.save_typed(tf), data)

    def test_future_data_version_policy(self):
        # No artificial cap: the live original writer emits GameData v19 and
        # SystemData v1, and the original loader has no upper bound.  The v4
        # vector loads under both header policies and re-saves byte-exact.
        data = vec("bcs_savegame_future_data_version.sav")
        for policy in (C.DEFAULT_POLICY, C.ORIGINAL_TOLERANT_POLICY):
            with self.subTest(policy=policy):
                doc = C.parse_gvas(data, policy)
                self.assertEqual(C.serialize_gvas(doc), data)
                self.assertEqual(len(doc.properties), 1)
                tf = C.load_typed(data, policy)
                self.assertEqual(tf.values["SaveDataVersion"], 4)
                self.assertEqual(tf.unknown_properties, [])
                self.assertEqual(C.save_typed(tf), data)

    def test_legacy_file_version2_refused(self):
        data = vec("p12_file_version2.sav")
        for policy in (C.DEFAULT_POLICY, C.ORIGINAL_TOLERANT_POLICY):
            with self.assertRaises(C.CodecError) as cm:
                C.parse_gvas(data, policy)
            self.assertEqual(cm.exception.code, "UNSUPPORTED_VERSION")


# ---------------------------------------------------------------------------
# Typed schema values and serialization rules
# ---------------------------------------------------------------------------


class TypedSchemaTests(unittest.TestCase):
    def test_default_files(self):
        tf = C.load_typed(vec("bcs_savegame_default.sav"))
        self.assertEqual(tf.class_name, C.CLASS_SAVEGAME)
        self.assertEqual(tf.schema.fields[0][0], "SaveDataVersion")
        self.assertEqual(len(tf.schema.fields), 46)
        self.assertEqual(tf.values["GameLevel"], 1)
        self.assertEqual(tf.values["ChallengeMaxStartedInternalLevel"], 1)
        self.assertEqual(tf.values["PlayerLevel"], 1)
        self.assertEqual(tf.values["Difficulty"], "Normal")
        self.assertIs(tf.values["bChallengeBattleUsesLevel4"], False)  # probe33 CDO
        self.assertIs(tf.values["SearchState"].values["bWin"], True)
        self.assertEqual(tf.values["SearchState"].values["RabbitSpotName"], "None")
        settings_defaults = C.new_typed_file(C.CLASS_GAME_USER_SETTINGS).values
        self.assertIs(settings_defaults["bSpecialScreenEffect"], True)
        self.assertIs(settings_defaults["bBacchusDefaultsApplied"], True)
        self.assertIs(settings_defaults["bMoveKeyPresetInitialized"], True)
        self.assertIs(settings_defaults["bDialogueIgnoreUserTextSpeed"], False)
        # Default typed file writes zero properties.
        self.assertEqual(C.save_typed(tf), vec("bcs_savegame_default.sav"))
        self.assertEqual(C.save_typed(C.new_typed_file(C.CLASS_SAVEGAME)), vec("bcs_savegame_default.sav"))
        # The CDO default stays 0 (omitted); fresh-save values are separate.
        self.assertEqual(tf.values["SaveDataVersion"], 0)
        self.assertEqual(C.new_typed_file(C.CLASS_SYSTEM_SAVEGAME).values["CultureName"], "")

    def test_fresh_save_writer_values(self):
        # Live original writer captures: GameData SaveDataVersion=19;
        # SystemData SaveDataVersion=1 CultureName="en".
        game = C.new_fresh_save_file(C.CLASS_SAVEGAME)
        self.assertEqual(game.values["SaveDataVersion"], 19)
        game_raw = C.save_typed(game)
        # 1763-byte zero-property default + 49-byte SaveDataVersion tag.
        self.assertEqual(len(game_raw), 1812)
        self.assertEqual(game_raw.count(b"SaveDataVersion\x00"), 1)
        for policy in (C.DEFAULT_POLICY, C.ORIGINAL_TOLERANT_POLICY):
            loaded = C.load_typed(game_raw, policy)
            self.assertEqual(loaded.values["SaveDataVersion"], 19)
            self.assertEqual(C.save_typed(loaded), game_raw)
        system = C.new_fresh_save_file(C.CLASS_SYSTEM_SAVEGAME)
        self.assertEqual(system.values["SaveDataVersion"], 1)
        self.assertEqual(system.values["CultureName"], "en")
        sys_raw = C.save_typed(system)
        # Byte-identical to the live original SystemData.sav capture
        # (agent-39 par06; re-verified by fix10 agents 33/43).
        self.assertEqual(len(sys_raw), 1866)
        self.assertEqual(
            sha256(sys_raw),
            "7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0",
        )
        loaded_sys = C.load_typed(sys_raw, C.DEFAULT_POLICY)
        self.assertEqual(loaded_sys.values, system.values)
        self.assertEqual(C.save_typed(loaded_sys), sys_raw)
        with self.assertRaises(C.CodecError) as cm:
            C.new_fresh_save_file(C.CLASS_GAME_USER_SETTINGS)
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")

    def test_scalars_fixture_values(self):
        tf = C.load_typed(vec("bcs_savegame_scalars.sav"))
        v = tf.values
        self.assertEqual(v["SaveDataVersion"], 3)
        self.assertEqual(v["ClearRoundIndex"], 7)
        self.assertEqual(v["GameLevel"], 4)
        self.assertEqual(v["LevelWinCount"], 9)
        self.assertIs(v["bChallengeBattleUsesLevel4"], True)
        self.assertEqual(v["UnlockedDrinkIDs"], [1, 2, 3])
        self.assertEqual(v["Difficulty"], "Hard")
        self.assertEqual(v["LastSavedTime"], 0x0123456789ABCDEF)
        self.assertEqual(v["Coins"], 0)
        self.assertEqual(v["EachRoundWinCounts"], {})
        self.assertEqual(v["SearchState"].values["bInProgress"], False)
        self.assertEqual(tf.unknown_paths(), [])

    def test_search_state_fixture_values(self):
        tf = C.load_typed(vec("bcs_savegame_search_state.sav"))
        v = tf.values
        self.assertEqual(v["ClearRoundIndex"], 7)
        self.assertIs(v["bChallengeBattleUsesLevel4"], True)
        self.assertIs(v["bHasAcquiredRabbitMemo"], True)
        state = v["SearchState"]
        self.assertIs(state.values["bInProgress"], True)
        self.assertEqual(state.values["PlayerAlcohol"], 15)
        self.assertEqual(state.values["FamAlcohol"], 20)
        self.assertEqual(state.values["RemainingSearchCount"], 0)
        self.assertEqual(state.values["MaxSearchCount"], 5)
        self.assertIs(state.values["bWin"], True)  # default, omitted on wire
        self.assertEqual(state.values["SoulAssignments"], [])
        self.assertEqual(state.unknown, [])

    def test_soul_array_element_emits_all_fields(self):
        data = vec("bcs_savegame_soul_array.sav")
        tf = C.load_typed(data)
        souls = tf.values["SearchState"].values["SoulAssignments"]
        self.assertEqual(len(souls), 1)
        self.assertEqual(souls[0].values, {"SpotName": "None", "SoulID": "None"})
        payload = tf.values["SearchState"].values
        self.assertEqual(payload["RabbitSpotName"], "None")
        # Element bytes contain both defaults (explicit all-fields emission).
        el = C.encode_struct_element("BCS_SearchSavedSoulAssignment", souls[0], "t")
        self.assertIn(b"SpotName", el)
        self.assertIn(b"SoulID", el)
        # Generic properties expose the same structure.
        doc = C.parse_gvas(data)
        self.assertEqual([p.name.text for p in doc.properties], ["SearchState"])

    def test_map_fixtures(self):
        tf = C.load_typed(vec("bcs_savegame_map_int_int.sav"))
        self.assertEqual(tf.values["ClearRoundIndex"], 42)
        self.assertEqual(list(tf.values["EachRoundWinCounts"].items()), [(1, 10), (2, 20)])
        tf = C.load_typed(vec("bcs_savegame_map_name_int.sav"))
        self.assertEqual(tf.values["AcquiredSoulCounts"], {"SoulABC": 3})

    def test_map_insertion_order_preserved(self):
        tf = C.new_typed_file(C.CLASS_SAVEGAME)
        tf.values["EachRoundWinCounts"] = {2: 20, 1: 10}
        data = C.save_typed(tf)
        loaded = C.load_typed(data)
        self.assertEqual(list(loaded.values["EachRoundWinCounts"].items()), [(2, 20), (1, 10)])
        tf2 = C.new_typed_file(C.CLASS_SAVEGAME)
        tf2.values["EachRoundWinCounts"] = {1: 10, 2: 20}
        self.assertNotEqual(C.save_typed(tf2), data)

    def test_unknown_field_fixture(self):
        tf = C.load_typed(vec("bcs_savegame_unknown_field.sav"))
        self.assertEqual(len(tf.unknown_properties), 1)
        p = tf.unknown_properties[0]
        self.assertEqual((p.name.text, p.type_tree.name.text, p.tag, p.size, p.payload),
                         ("FutureFlag", "BoolProperty", 0x10, 0, b""))
        self.assertEqual(tf.unknown_paths(), ["BCS_SaveGame.FutureFlag (BoolProperty)"])
        self.assertEqual(C.save_typed(tf), vec("bcs_savegame_unknown_field.sav"))

    def test_forward_props_vector(self):
        data = vec("p12_savegame_forward_props.sav")
        tf = C.load_typed(data)
        self.assertEqual(tf.values["Coins"], 123)
        self.assertIs(tf.values["SearchState"].values["bInProgress"], True)
        self.assertEqual(
            tf.unknown_paths(),
            [
                "BCS_SaveGame.FutureByte (Int8Property)",
                "BCS_SaveGame.FutureStruct (StructProperty)",
                "BCS_SaveGame.SearchState.FutureNested (IntProperty)",
            ],
        )
        self.assertEqual(tf.unknown_properties[0].payload, b"\x7f")
        self.assertEqual(tf.unknown_properties[1].payload, bytes(range(16)))
        self.assertEqual(tf.unknown_properties[1].type_tree.children[0].name.text, "Guid")
        self.assertEqual(C.save_typed(tf), data)
        # Editing a known field keeps unknown properties and round-trips.
        tf.values["Coins"] = 999
        out = C.save_typed(tf)
        tf2 = C.load_typed(out)
        self.assertEqual(tf2.values["Coins"], 999)
        self.assertEqual(tf2.unknown_paths(), tf.unknown_paths())
        self.assertEqual(C.save_typed(tf2), out)

    def test_populated_search_state_vector(self):
        data = vec("p12_savegame_search_populated.sav")
        tf = C.load_typed(data)
        st = tf.values["SearchState"].values
        self.assertIs(st["bInProgress"], True)
        self.assertIs(st["bWin"], False)  # non-default (default true), emitted with tag 0x00
        self.assertEqual((st["PlayerAlcohol"], st["FamAlcohol"]), (7, 3))
        self.assertEqual((st["RemainingSearchCount"], st["MaxSearchCount"]), (2, 3))
        self.assertEqual(st["SoulAssignments"][0].values, {"SpotName": "Spot0", "SoulID": "SoulA"})
        self.assertEqual(st["SoulAssignments"][1].values, {"SpotName": "None", "SoulID": "None"})
        self.assertEqual(st["RabbitSpotName"], "Spot1")
        self.assertIs(st["bRabbitFound"], True)
        self.assertEqual(st["RabbitAssignments"][0].values,
                         {"SpotName": "Spot0", "MemoID": "MemoA", "bFound": True})
        self.assertEqual(st["RabbitAssignments"][1].values,
                         {"SpotName": "None", "MemoID": "None", "bFound": False})
        self.assertIs(st["bFamRoomDocumentsRead"], True)
        self.assertIs(st["bBarDrinkUsed"], True)
        # All fields of every element are emitted, including defaults.
        raw = C.encode_value((C.STRUCT_SCHEMAS["BCS_SaveGame"].field_map["SearchState"][1]),
                             tf.values["SearchState"], "t")[1]
        # FString-prefixed names: 2 soul elements + 2 rabbit elements.
        self.assertEqual(raw.count(b"\x09\x00\x00\x00SpotName\x00"), 4)
        self.assertEqual(raw.count(b"\x07\x00\x00\x00bFound\x00"), 2)
        self.assertEqual(raw.count(b"\x07\x00\x00\x00SoulID\x00"), 2)
        self.assertEqual(raw.count(b"\x07\x00\x00\x00MemoID\x00"), 2)
        # RabbitSpotName also ends in "SpotName" (not a struct-element field).
        self.assertEqual(raw.count(b"SpotName\x00"), 5)
        self.assertEqual(C.save_typed(tf), data)

    def test_system_class(self):
        tf = C.load_typed(vec("bcs_system_default.sav"))
        self.assertEqual(tf.class_name, C.CLASS_SYSTEM_SAVEGAME)
        self.assertEqual(tf.values, {"SaveDataVersion": 0, "CultureName": ""})
        self.assertEqual(C.save_typed(tf), vec("bcs_system_default.sav"))
        tf = C.load_typed(vec("bcs_system_culture.sav"))
        self.assertEqual(tf.values, {"SaveDataVersion": 3, "CultureName": "en-US"})
        tf2 = C.load_typed(vec("p12_system_utf16.sav"))
        self.assertEqual(tf2.values, {"SaveDataVersion": 3, "CultureName": "日本語"})
        # Wire form of the utf16 vector: negative FString length (-4 code units).
        self.assertIn(struct.pack("<i", -4), vec("p12_system_utf16.sav"))

    def test_settings_gvas_vector(self):
        data = vec("p12_settings_gvas_nondefault.sav")
        tf = C.load_typed(data)
        self.assertEqual(tf.class_name, C.CLASS_GAME_USER_SETTINGS)
        v = tf.values
        self.assertEqual(v["TextSpeedType"], "Maximum")
        self.assertEqual(v["SoundVolumeMaster"], 80)
        self.assertEqual(v["SoundVolumeBGM"], 100)
        self.assertIs(v["bSpecialScreenEffect"], False)
        self.assertEqual(v["SearchFieldOfView"], 95)
        self.assertIs(v["bInvertLookYMouse"], True)
        self.assertIs(v["bInvertLookYGamepad"], False)
        self.assertEqual(v["MoveKeyPreset"], "IJKL")
        self.assertEqual(v["BorderlessRenderResolution"], (1280, 720))
        self.assertEqual(v["DialogueTextSpeedScale"], 1.25)
        self.assertIs(v["bDialogueIgnoreUserTextSpeed"], True)
        self.assertIs(v["bBacchusDefaultsApplied"], True)
        self.assertIs(v["bMoveKeyPresetInitialized"], False)
        self.assertEqual(C.save_typed(tf), data)
        doc = C.parse_gvas(data)
        tags = {p.name.text: p.tag for p in doc.properties}
        self.assertEqual(tags["BorderlessRenderResolution"], 0x08)
        self.assertEqual(tags["bSpecialScreenEffect"], 0x00)
        self.assertEqual(tags["bInvertLookYMouse"], 0x10)
        self.assertEqual([p.name.text for p in doc.properties][:3],
                         ["TextSpeedType", "SoundVolumeMaster", "bSpecialScreenEffect"])

    def test_settings_default_gvas_has_no_properties(self):
        tf = C.new_typed_file(C.CLASS_GAME_USER_SETTINGS)
        data = C.save_typed(tf)
        doc = C.parse_gvas(data)
        self.assertEqual(doc.properties, [])
        loaded = C.load_typed(data)
        self.assertEqual(loaded.values["TextSpeedType"], "Normal")
        self.assertEqual(loaded.values["MoveKeyPreset"], "WASD")
        self.assertEqual(C.save_typed(loaded), data)
        self.assertEqual(hashlib.sha256(data).hexdigest(),
                         "026bf8f71a170a94a8fb48dc2d9371b2cf7e6c1a560210c8255a725c36ac6e52")

    def test_canonical_emission_order_and_omission(self):
        tf = C.new_typed_file(C.CLASS_SAVEGAME)
        tf.values["RecentAcquiredSoulIDs"] = ["SoulZ"]   # field 44
        tf.values["Coins"] = 5                           # field 31
        tf.values["GameLevel"] = 1                       # default -> omitted
        tf.values["Difficulty"] = "Normal"               # default -> omitted
        data = C.save_typed(tf)
        doc = C.parse_gvas(data)
        self.assertEqual([p.name.text for p in doc.properties], ["Coins", "RecentAcquiredSoulIDs"])

    def test_default_true_bool_emits_false_tag_zero(self):
        tf = C.new_typed_file(C.CLASS_SAVEGAME)
        tf.values["SearchState"].values["bWin"] = False
        data = C.save_typed(tf)
        doc = C.parse_gvas(data)
        self.assertEqual(len(doc.properties), 1)
        state_prop = doc.properties[0]
        self.assertEqual(state_prop.name.text, "SearchState")
        r = C._Reader(state_prop.payload, "state")
        inner = C.parse_property_list(r)
        self.assertEqual(r.remaining(), 0)
        self.assertEqual([(p.name.text, p.tag, p.size) for p in inner], [("bWin", 0x00, 0)])
        loaded = C.load_typed(data)
        self.assertIs(loaded.values["SearchState"].values["bWin"], False)

    def test_default_struct_omitted_when_only_defaults_set(self):
        tf = C.new_typed_file(C.CLASS_SAVEGAME)
        tf.values["SearchState"].values["bWin"] = True  # already the default
        data = C.save_typed(tf)
        self.assertEqual(C.parse_gvas(data).properties, [])
        self.assertEqual(data, vec("bcs_savegame_default.sav"))

    def test_schema_shape_counts(self):
        self.assertEqual(len(C.SCHEMA_SAVEGAME.fields), 46)
        self.assertEqual(len(C.SCHEMA_SEARCH_STATE.fields), 12)
        self.assertEqual(len(C.STRUCT_SCHEMAS["BCS_SearchSavedSoulAssignment"].fields), 2)
        self.assertEqual(len(C.STRUCT_SCHEMAS["BCS_SearchSavedRabbitAssignment"].fields), 3)
        self.assertEqual(len(C.SCHEMA_SYSTEM.fields), 2)
        self.assertEqual(len(C.SCHEMA_SETTINGS.fields), 18)
        self.assertEqual(C.ENUMS["EBCS_Difficulty"]["values"],
                         {"Normal": 0, "Hard": 1, "EBCS_MAX": 2})
        self.assertEqual(C.ENUMS["EBCS_TextSpeedType"]["values"],
                         {"Slow": 0, "Normal": 1, "Fast": 2, "Maximum": 3, "EBCS_MAX": 4})


# ---------------------------------------------------------------------------
# Corrupt / hostile stream handling
# ---------------------------------------------------------------------------


class CorruptionTests(unittest.TestCase):
    def _expect(self, data, code, policy=None):
        with self.assertRaises(C.CodecError) as cm:
            C.parse_gvas(data, policy or C.DEFAULT_POLICY)
        self.assertEqual(cm.exception.code, code, cm.exception.message)

    def test_short_inputs(self):
        for n in range(4):
            self._expect(b"GVAS"[:n], "INVALID_ENVELOPE")
        self._expect(b"GVAX" + b"\x00" * 64, "INVALID_ENVELOPE")
        self._expect(b"gvas" + b"\x00" * 64, "INVALID_ENVELOPE")

    def test_truncation_every_byte_of_default_fixture(self):
        data = vec("bcs_savegame_default.sav")
        seen_codes = set()
        for cut in range(len(data)):
            with self.assertRaises(C.CodecError, msg=f"cut={cut}") as cm:
                C.parse_gvas(data[:cut], C.DEFAULT_POLICY)
            self.assertIn(cm.exception.code, ("INVALID_ENVELOPE", "PARSE_ERROR", "UNSUPPORTED_VERSION"))
            seen_codes.add(cm.exception.code)
        self.assertIn("INVALID_ENVELOPE", seen_codes)
        self.assertIn("PARSE_ERROR", seen_codes)

    def test_truncation_selected_points_of_large_fixture(self):
        data = vec("bcs_savegame_scalars.sav")
        cuts = list(range(0, 300, 17)) + list(range(300, len(data), 61)) + [len(data) - 1]
        for cut in cuts:
            with self.assertRaises(C.CodecError, msg=f"cut={cut}"):
                C.load_typed(data[:cut], C.DEFAULT_POLICY)

    def test_trailing_and_short_trailer(self):
        data = vec("bcs_savegame_default.sav")
        self._expect(data + b"\x00", "PARSE_ERROR")
        self._expect(data + b"\x01\x02\x03", "PARSE_ERROR")
        self._expect(data[:-1], "PARSE_ERROR")
        self._expect(data[:-2], "PARSE_ERROR")

    def test_trailer_and_leading_byte_preserved_verbatim(self):
        data = bytearray(vec("bcs_savegame_default.sav"))
        data[0x6DF:0x6E3] = b"\x01\x02\x03\x04"
        data[0x6D5] = 0x7F
        mutated = bytes(data)
        doc = C.parse_gvas(mutated)
        self.assertEqual(doc.class_leading_byte, 0x7F)
        self.assertEqual(doc.trailer, b"\x01\x02\x03\x04")
        self.assertEqual(C.serialize_gvas(doc), mutated)
        tf = C.load_typed(mutated)
        self.assertEqual(C.save_typed(tf), mutated)

    def test_file_version_bounds(self):
        data = bytearray(vec("bcs_savegame_default.sav"))
        for fv in (0, 1, 2, -1, -2147483648):
            b = bytearray(data)
            struct.pack_into("<i", b, 4, fv)
            for policy in (C.DEFAULT_POLICY, C.ORIGINAL_TOLERANT_POLICY):
                self._expect(bytes(b), "UNSUPPORTED_VERSION", policy)
        # Strict: only 3 accepted (plus sanity bound on explicit custom policy).
        for fv in (4, 5, 1000):
            b = bytearray(data)
            struct.pack_into("<i", b, 4, fv)
            self._expect(bytes(b), "UNSUPPORTED_VERSION")
            # Tolerant mirrors the original loader's unbounded FileVersion >= 3 path.
            doc = C.parse_gvas(bytes(b), C.ORIGINAL_TOLERANT_POLICY)
            self.assertEqual(doc.header.file_version, fv)
            self.assertEqual(C.serialize_gvas(doc), bytes(b))
        bounded = C.LoadPolicy(strict=False, max_file_version=64)
        b = bytearray(data)
        struct.pack_into("<i", b, 4, 65)
        self._expect(bytes(b), "UNSUPPORTED_VERSION", bounded)

    def test_package_version_floor_strict_only(self):
        data = vec("bcs_savegame_default.sav")
        for off, val in ((8, 521), (12, 1017), (8, 0), (12, 0)):
            b = bytearray(data)
            struct.pack_into("<i", b, off, val)
            with self.assertRaises(C.CodecError) as cm:
                C.parse_gvas(bytes(b), C.DEFAULT_POLICY)
            self.assertEqual(cm.exception.code, "UNSUPPORTED_VERSION")
            # Tolerant policy does not floor-check package versions.
            C.parse_gvas(bytes(b), C.ORIGINAL_TOLERANT_POLICY)
        # Probe31 observed values are accepted under strict.
        for off, val in ((8, 523), (12, 1019), (8, 600), (12, 2000)):
            b = bytearray(data)
            struct.pack_into("<i", b, off, val)
            doc = C.parse_gvas(bytes(b), C.DEFAULT_POLICY)
            self.assertEqual(C.serialize_gvas(doc), bytes(b))

    def test_custom_version_format_and_table_bounds(self):
        data = bytearray(vec("bcs_savegame_default.sav"))
        for fmt in (0, 1, 2, 4, -1):
            b = bytearray(data)
            struct.pack_into("<i", b, 0x30, fmt)
            self._expect(bytes(b), "UNSUPPORTED_VERSION")
        for count in (0x7FFFFFFF, -1, -2147483648, 84, 4096):
            # 84 would exceed remaining bytes for the 83-entry file (bounded read).
            b = bytearray(data)
            struct.pack_into("<i", b, 0x34, count)
            if count == 84:
                # Mutating only the count reads the class-name bytes as an extra
                # 20-byte entry and then fails to find a valid class string; it
                # must not crash and must fail cleanly.
                with self.assertRaises(C.CodecError):
                    C.parse_gvas(bytes(b))
            elif count == 4096:
                with self.assertRaises(C.CodecError) as cm:
                    C.parse_gvas(bytes(b))
                self.assertIn(cm.exception.code, ("PARSE_ERROR", "UNSUPPORTED_VERSION"))
            else:
                self._expect(bytes(b), "PARSE_ERROR")
        # Custom version list can be shorter/empty with format 3.
        h = C.default_header()
        h.custom_versions = []
        raw = C.serialize_header(h) + b"\x00" + b"\x05\x00\x00\x00None\x00" + b"\x00" * 4
        doc = C.parse_gvas(raw)
        self.assertEqual(doc.header.custom_versions, [])
        self.assertEqual(C.serialize_gvas(doc), raw)
        with self.assertRaises(C.CodecError) as cm:
            C.serialize_header(C.GvasHeader(custom_versions=[("00" * 16, 1)] * 4097))
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")

    def test_property_size_and_type_tree_bounds(self):
        doc = default_save_doc()
        # Build raw property bytes with huge declared size.
        prop_prefix = C.FString.from_text("Coins").encode() + C.encode_type_node(
            C.TypeNode.from_sig(C.desc_sig(C.DESC_INT))) + struct.pack("<i", 0x7FFFFFFF) + b"\x00"
        raw = C.serialize_header(doc.header) + b"\x00" + prop_prefix + b"\x00" * 8
        self._expect(raw, "PARSE_ERROR")
        # Negative declared size.
        prop_prefix = C.FString.from_text("Coins").encode() + C.encode_type_node(
            C.TypeNode.from_sig(C.desc_sig(C.DESC_INT))) + struct.pack("<i", -4) + b"\x00"
        raw = C.serialize_header(doc.header) + b"\x00" + prop_prefix + b"\x00" * 8
        self._expect(raw, "PARSE_ERROR")
        # Type tree child count negative / huge.
        for count in (-1, 0x7FFFFFFF, 300):
            bad_tree = C.FString.from_text("StructProperty").encode() + struct.pack("<i", count)
            raw = (C.serialize_header(doc.header) + b"\x00" + C.FString.from_text("X").encode()
                   + bad_tree + struct.pack("<i", 0) + b"\x00")
            self._expect(raw, "PARSE_ERROR")

    def test_duplicate_property_rejected(self):
        doc = default_save_doc()
        prop = C.GvasProperty.make("Coins", C.DESC_INT, 0x00, struct.pack("<i", 1))
        doc.properties = [prop, prop]
        raw = C.serialize_gvas(doc)
        self._expect(raw, "PARSE_ERROR")
        with self.assertRaises(C.CodecError) as cm:
            C.load_typed(raw)
        self.assertEqual(cm.exception.code, "PARSE_ERROR")

    def test_wrong_property_type_is_kind_mismatch(self):
        data = vec("bcs_savegame_scalars.sav")
        self.assertIn(b"IntProperty", data)
        mutated = data.replace(b"IntProperty", b"StrProperty", 1)
        self.assertNotEqual(mutated, data)
        # Generic parser accepts the swapped TypeTree; typed loader rejects.
        C.parse_gvas(mutated)
        with self.assertRaises(C.CodecError) as cm:
            C.load_typed(mutated)
        self.assertEqual(cm.exception.code, "KIND_MISMATCH")

    def test_unknown_class_and_mismatched_header(self):
        doc = default_save_doc()
        doc.header.class_name = C.FString.from_text("/Script/Other.NotASave")
        raw = C.serialize_gvas(doc)
        with self.assertRaises(C.CodecError) as cm:
            C.load_typed(raw)
        self.assertEqual(cm.exception.code, "KIND_MISMATCH")
        tf = C.new_typed_file(C.CLASS_SAVEGAME)
        tf.header.class_name = C.FString.from_text(C.CLASS_SYSTEM_SAVEGAME)
        with self.assertRaises(C.CodecError) as cm:
            C.save_typed(tf)
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")

    def test_save_data_version_validation(self):
        # No upper cap: original loader has no upper bound and the live writer
        # emits GameData 19 / SystemData 1.  Any int32 >= 0 is accepted on save
        # and load and preserved verbatim; negative/non-int stay rejected.
        for cls in (C.CLASS_SAVEGAME, C.CLASS_SYSTEM_SAVEGAME):
            for value in (0, 1, 2, 3, 4, 5, 19, 2147483647):
                tf = C.new_typed_file(cls)
                tf.values["SaveDataVersion"] = value
                raw = C.save_typed(tf)
                for policy in (C.DEFAULT_POLICY, C.ORIGINAL_TOLERANT_POLICY):
                    loaded = C.load_typed(raw, policy)
                    self.assertEqual(loaded.values["SaveDataVersion"], value, (cls, value))
                    self.assertEqual(C.save_typed(loaded), raw, (cls, value))
            for bad in (-1, -2147483648, 2147483648, True, 1.0, "3", None):
                tf = C.new_typed_file(cls)
                tf.values["SaveDataVersion"] = bad
                with self.assertRaises(C.CodecError) as cm:
                    C.save_typed(tf)
                self.assertEqual(cm.exception.code, "VALIDATION_FAILED", (cls, bad))
        # Load path: mutate encoded SaveDataVersion to 4/19/INT_MAX and -1.
        tf = C.new_typed_file(C.CLASS_SAVEGAME)
        tf.values["SaveDataVersion"] = 3
        base = C.save_typed(tf)
        idx = base.find(struct.pack("<i", 3), 0x6D5)
        self.assertGreater(idx, 0)
        for value in (4, 19, 2147483647):
            raw = bytearray(base)
            struct.pack_into("<i", raw, idx, value)
            for policy in (C.DEFAULT_POLICY, C.ORIGINAL_TOLERANT_POLICY):
                loaded = C.load_typed(bytes(raw), policy)
                self.assertEqual(loaded.values["SaveDataVersion"], value)
                self.assertEqual(C.save_typed(loaded), bytes(raw))
        raw = bytearray(base)
        struct.pack_into("<i", raw, idx, -1)
        for policy in (C.DEFAULT_POLICY, C.ORIGINAL_TOLERANT_POLICY):
            with self.assertRaises(C.CodecError) as cm:
                C.load_typed(bytes(raw), policy)
            self.assertEqual(cm.exception.code, "VALIDATION_FAILED")

    def test_enum_validation(self):
        for bad in ("Nightmare", "EBCS_MAX", "EBCS_Difficulty::Hard", "hard", "", None):
            tf = C.new_typed_file(C.CLASS_SAVEGAME)
            tf.values["Difficulty"] = bad
            with self.assertRaises(C.CodecError) as cm:
                C.save_typed(tf)
            self.assertEqual(cm.exception.code, "VALIDATION_FAILED", repr(bad))
        tf = C.new_typed_file(C.CLASS_SAVEGAME)
        tf.values["Difficulty"] = "Hard"
        raw = C.save_typed(tf)
        idx = raw.find(b"EBCS_Difficulty::Hard")
        self.assertGreater(idx, 0)
        mutated = raw[:idx] + b"EBCS_Difficulty::Night" + raw[idx + len(b"EBCS_Difficulty::Hard"):]
        # Length mismatch in FString is fine for finding the value but must fail decoding.
        with self.assertRaises(C.CodecError) as cm:
            C.load_typed(mutated)
        self.assertIn(cm.exception.code, ("PARSE_ERROR", "VALIDATION_FAILED"))
        # Same-length unknown member -> ValidationFailed.
        mutated2 = raw.replace(b"EBCS_Difficulty::Hard\x00", b"EBCS_Difficulty::Nite\x00")
        self.assertNotEqual(mutated2, raw)
        with self.assertRaises(C.CodecError) as cm:
            C.load_typed(mutated2)
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")

    def test_array_and_map_hostile_payloads(self):
        tf = C.new_typed_file(C.CLASS_SAVEGAME)
        tf.values["UnlockedDrinkIDs"] = [1]
        raw = bytearray(C.save_typed(tf))
        # Locate the single UnlockedDrinkIDs payload count (1) and inflate it.
        idx = raw.find(b"UnlockedDrinkIDs\x00")
        self.assertGreater(idx, 0)
        # Skip name, type tree (ArrayProperty + IntProperty), size, tag.
        payload_start = idx + len(b"UnlockedDrinkIDs\x00")
        payload_start += len(b"\x0e\x00\x00\x00ArrayProperty\x00\x01\x00\x00\x00")  # type + child count
        payload_start += len(b"\x0b\x00\x00\x00IntProperty\x00\x00\x00\x00\x00")   # child
        payload_start += 4 + 1  # size + tag
        self.assertEqual(struct.unpack_from("<i", raw, payload_start)[0], 1)
        for bad in (0x7FFFFFFF, -1):
            mutated = bytearray(raw)
            struct.pack_into("<i", mutated, payload_start, bad)
            with self.assertRaises(C.CodecError) as cm:
                C.load_typed(bytes(mutated))
            self.assertEqual(cm.exception.code, "PARSE_ERROR")
        # Map removed-count non-zero / negative count / duplicate keys via raw payload.
        cases = [
            struct.pack("<iiii", 1, 0, 0, 0),      # removed != 0
            struct.pack("<ii", 0, -1),             # negative count
            struct.pack("<ii", 0, 0x7FFFFFFF),     # huge count
            struct.pack("<iiiiii", 0, 2, 1, 10, 1, 20),  # duplicate key
        ]
        for payload in cases:
            doc = default_save_doc()
            doc.properties = [C.GvasProperty.make("EachRoundWinCounts", C.DESC_MAP_INT_INT, 0x00, payload)]
            with self.assertRaises(C.CodecError) as cm:
                C.load_typed(C.serialize_gvas(doc))
            self.assertEqual(cm.exception.code, "PARSE_ERROR")

    def test_tag_and_size_validation(self):
        def doc_with(prop):
            doc = default_save_doc()
            doc.properties = [prop]
            return C.serialize_gvas(doc)
        # Bool with payload bytes.
        raw = doc_with(C.GvasProperty.make("bHasWonAgainstFam", C.DESC_BOOL, 0x10, b"\x00"))
        with self.assertRaises(C.CodecError) as cm:
            C.load_typed(raw)
        self.assertEqual(cm.exception.code, "PARSE_ERROR")
        # Bool tag other than 0x00/0x10.
        raw = doc_with(C.GvasProperty.make("bHasWonAgainstFam", C.DESC_BOOL, 0x01, b""))
        with self.assertRaises(C.CodecError) as cm:
            C.load_typed(raw)
        self.assertEqual(cm.exception.code, "PARSE_ERROR")
        # Int tag 0x08 instead of 0x00.
        raw = doc_with(C.GvasProperty.make("Coins", C.DESC_INT, 0x08, struct.pack("<i", 1)))
        with self.assertRaises(C.CodecError) as cm:
            C.load_typed(raw)
        self.assertEqual(cm.exception.code, "PARSE_ERROR")
        # DateTime requires tag 0x08.
        raw = doc_with(C.GvasProperty.make("LastSavedTime", C.DESC_DATETIME, 0x00, struct.pack("<Q", 1)))
        with self.assertRaises(C.CodecError) as cm:
            C.load_typed(raw)
        self.assertEqual(cm.exception.code, "PARSE_ERROR")
        # Wrong payload size for Int (8 bytes).
        raw = doc_with(C.GvasProperty.make("Coins", C.DESC_INT, 0x00, struct.pack("<q", 1)))
        with self.assertRaises(C.CodecError) as cm:
            C.load_typed(raw)
        self.assertEqual(cm.exception.code, "PARSE_ERROR")
        # Struct payload missing "None" terminator.
        raw = doc_with(C.GvasProperty.make(
            "SearchState", (C.STRUCT_SCHEMAS["BCS_SaveGame"].field_map["SearchState"][1]), 0x00,
            compile_payload := C.encode_property(
                C.GvasProperty.make("bInProgress", C.DESC_BOOL, 0x10, b""))))
        with self.assertRaises(C.CodecError) as cm:
            C.load_typed(raw)
        self.assertEqual(cm.exception.code, "PARSE_ERROR")
        # Array with trailing byte after elements.
        bad_array = C.GvasProperty.make("UnlockedDrinkIDs", C.DESC_ARRAY_INT, 0x00,
                                        struct.pack("<ii", 1, 7) + b"\x00")
        with self.assertRaises(C.CodecError) as cm:
            C.load_typed(doc_with(bad_array))
        self.assertEqual(cm.exception.code, "PARSE_ERROR")

    def test_float_and_value_validation(self):
        tf = C.new_typed_file(C.CLASS_GAME_USER_SETTINGS)
        for bad in (float("nan"), float("inf"), float("-inf")):
            tf.values["DialogueTextSpeedScale"] = bad
            with self.assertRaises(C.CodecError) as cm:
                C.save_typed(tf)
            self.assertEqual(cm.exception.code, "VALIDATION_FAILED")
        tf.values["DialogueTextSpeedScale"] = True
        with self.assertRaises(C.CodecError) as cm:
            C.save_typed(tf)
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")
        tf.values["DialogueTextSpeedScale"] = 1.0
        tf.values["LookSensitivityMouse"] = True  # bool is not int
        with self.assertRaises(C.CodecError) as cm:
            C.save_typed(tf)
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")
        tf.values["LookSensitivityMouse"] = 0x80000000
        with self.assertRaises(C.CodecError) as cm:
            C.save_typed(tf)
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")
        # NaN in a file payload -> ValidationFailed on decode.
        doc = default_save_doc()
        doc.properties = [C.GvasProperty.make(
            "LastSavedTime", C.DESC_DATETIME, 0x08, struct.pack("<Q", 0))]
        raw = C.serialize_gvas(doc)
        self.assertEqual(C.load_typed(raw).values["LastSavedTime"], 0)
        # Float NaN via settings payload.
        payload = struct.pack("<f", float("nan"))
        sdoc = default_save_doc()
        sdoc.header.class_name = C.FString.from_text(C.CLASS_GAME_USER_SETTINGS)
        sdoc.properties = [C.GvasProperty.make("DialogueTextSpeedScale", C.DESC_FLOAT, 0x00, payload)]
        with self.assertRaises(C.CodecError) as cm:
            C.load_typed(C.serialize_gvas(sdoc))
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")

    def test_nonfinite_and_utf16_element_cases(self):
        # Direct encode_value float overflow and non-finite.
        for bad in (1e40, float("inf"), float("nan")):
            with self.assertRaises(C.CodecError) as cm:
                C.encode_value(C.DESC_FLOAT, bad, "t")
            self.assertIn(cm.exception.code, ("VALIDATION_FAILED",))
        # Non-default-bool arrays rejected (not part of recovered schema).
        with self.assertRaises(C.CodecError) as cm:
            C.encode_value(("array", C.DESC_BOOL), [True], "t")
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")


# ---------------------------------------------------------------------------
# GameUserSettings.ini
# ---------------------------------------------------------------------------


class IniTests(unittest.TestCase):
    def test_lossless_roundtrip(self):
        for name in ("p12_settings_full.ini", "p12_settings_gvas_keys.ini", "p12_settings_minimal.ini"):
            with self.subTest(name=name):
                data = vec(name)
                doc = C.IniDocument.parse(data)
                self.assertEqual(doc.serialize(), data)

    def test_full_document_structure(self):
        data = vec("p12_settings_full.ini")
        doc = C.IniDocument.parse(data)
        self.assertEqual(doc.section_names(),
                         ["ScalabilityGroups", "/Script/Bacchus.BCS_GameUserSettings",
                          "/Script/Engine.GameUserSettings", "/Script/Bacchus.BCS_UserSettingsSubsystem"])
        kinds = [line.kind for line in doc.lines[:3]]
        self.assertEqual(kinds, ["comment", "comment", "section"])
        self.assertEqual(doc.lines[1].text[0], "#")
        self.assertEqual(doc.newline(), "\r\n")
        self.assertEqual(doc.get("ScalabilityGroups", "sg.ResolutionQuality"), "100")
        self.assertEqual(doc.get("/Script/Bacchus.BCS_UserSettingsSubsystem", "LastWindowTitle"),
                         "Drunken Goddess Reflux")
        self.assertEqual(len(doc.lines), 32)
        self.assertEqual(len(doc.keys(C.INI_SETTINGS_SECTION_NAME)), 19)
        self.assertEqual([k for k in doc.keys(C.INI_SETTINGS_SECTION_NAME) if k not in C.INI_OBSERVED_KEYS],
                         ["bUseVSync", "ResolutionSizeX", "FullscreenMode"])

    def test_malformed_document_rejected_with_line(self):
        data = vec("p12_settings_malformed.ini")
        with self.assertRaises(C.CodecError) as cm:
            C.IniDocument.parse(data)
        self.assertEqual(cm.exception.code, "PARSE_ERROR")
        self.assertIn("line 3", cm.exception.message)
        for bad, needle in ((b"[]\n", "empty section"), (b"=1\n", "empty key"),
                            (b"  [Unclosed\n", "malformed line"), (b"\xef\xbb\xbf[a]\n", "BOM")):
            with self.assertRaises(C.CodecError) as cm:
                C.IniDocument.parse(bad)
            self.assertEqual(cm.exception.code, "PARSE_ERROR", needle)

    def test_last_line_without_eol_preserved(self):
        data = b"[A]\nk=v"
        doc = C.IniDocument.parse(data)
        self.assertEqual(doc.serialize(), data)
        self.assertEqual(doc.lines[-1].eol, "")

    def test_settings_from_full_ini(self):
        doc = C.IniDocument.parse(vec("p12_settings_full.ini"))
        values, unknown = C.settings_from_ini(doc)
        self.assertEqual(unknown, ["bUseVSync", "ResolutionSizeX", "FullscreenMode"])
        self.assertEqual(values["TextSpeedType"], "Maximum")
        self.assertEqual(values["SoundVolumeMaster"], 80)
        self.assertEqual(values["SoundVolumeBGM"], 70)
        self.assertEqual(values["SoundVolumeSE"], 60)
        self.assertEqual(values["SoundVolumeVoice"], 90)
        self.assertEqual(values["LookSensitivityMouse"], 4)
        self.assertEqual(values["LookSensitivityGamepad"], 5)
        self.assertIs(values["bSpecialScreenEffect"], False)
        self.assertEqual(values["SearchFieldOfView"], 95)
        self.assertEqual(values["SearchMoveSpeedPercent"], 120)
        self.assertIs(values["bInvertLookYMouse"], True)
        self.assertIs(values["bInvertLookYGamepad"], True)
        self.assertEqual(values["MoveKeyPreset"], "IJKL")
        self.assertEqual(values["BorderlessRenderResolution"], (1280, 720))
        self.assertIs(values["bBacchusDefaultsApplied"], True)
        self.assertIs(values["bMoveKeyPresetInitialized"], True)
        # GVAS-only keys default when absent from the INI.
        self.assertEqual(values["DialogueTextSpeedScale"], 1.0)
        self.assertIs(values["bDialogueIgnoreUserTextSpeed"], False)

    def test_settings_from_minimal_and_gvas_keys(self):
        values, unknown = C.settings_from_ini(C.IniDocument.parse(vec("p12_settings_minimal.ini")))
        self.assertEqual(unknown, [])
        self.assertEqual(values["TextSpeedType"], "Slow")
        self.assertEqual(values["SoundVolumeMaster"], 55)
        self.assertIs(values["bSpecialScreenEffect"], True)
        self.assertEqual(values["SoundVolumeBGM"], 100)
        self.assertEqual(values["LookSensitivityMouse"], 3)
        self.assertEqual(values["MoveKeyPreset"], "WASD")
        self.assertEqual(values["BorderlessRenderResolution"], (0, 0))
        self.assertEqual(values["DialogueTextSpeedScale"], 1.0)

        values, unknown = C.settings_from_ini(C.IniDocument.parse(vec("p12_settings_gvas_keys.ini")))
        self.assertEqual(unknown, [])
        self.assertEqual(values["TextSpeedType"], "Fast")
        self.assertEqual(values["DialogueTextSpeedScale"], 0.75)
        self.assertIs(values["bDialogueIgnoreUserTextSpeed"], True)
        self.assertEqual(values["SoundVolumeMaster"], 100)

    def test_absent_section_returns_defaults(self):
        doc = C.IniDocument.parse(b"[Other]\nk=v\n")
        values, unknown = C.settings_from_ini(doc)
        self.assertEqual(unknown, [])
        self.assertEqual(values["TextSpeedType"], "Normal")
        self.assertEqual(values["MoveKeyPreset"], "WASD")
        self.assertIs(values["bSpecialScreenEffect"], True)
        self.assertEqual(values["DialogueTextSpeedScale"], 1.0)

    def test_enum_spellings_and_bad_values(self):
        base = "[/Script/Bacchus.BCS_GameUserSettings]\n"
        for raw, expected in (
            ("EBCS_TextSpeedType_Slow", "Slow"),
            ("EBCS_TextSpeedType_Normal", "Normal"),
            ("EBCS_TextSpeedType_Fast", "Fast"),
            ("EBCS_TextSpeedType_Maximum", "Maximum"),
            ("EBCS_TextSpeedType::Fast", "Fast"),
            ("Fast", "Fast"),
        ):
            values, _ = C.settings_from_ini(C.IniDocument.parse((base + f"TextSpeedType={raw}\n").encode()))
            self.assertEqual(values["TextSpeedType"], expected, raw)
        cases = {
            "TextSpeedType=EBCS_TextSpeedType_Bogus": "TextSpeedType",
            "TextSpeedType=EBCS_TextSpeedType_EBCS_MAX": "TextSpeedType",
            "TextSpeedType=EBCS_TextSpeedType_": "TextSpeedType",
            "SoundVolumeMaster=abc": "SoundVolumeMaster",
            "SoundVolumeMaster=1.5": "SoundVolumeMaster",
            "bSpecialScreenEffect=maybe": "bSpecialScreenEffect",
            "BorderlessRenderResolution=(X=1)": "BorderlessRenderResolution",
            "BorderlessRenderResolution=(X=1,Y=2, Z=3)": "BorderlessRenderResolution",
            "BorderlessRenderResolution=1280x720": "BorderlessRenderResolution",
            "DialogueTextSpeedScale=nan": "DialogueTextSpeedScale",
            "DialogueTextSpeedScale=inf": "DialogueTextSpeedScale",
            "DialogueTextSpeedScale=abc": "DialogueTextSpeedScale",
            "MoveKeyPreset=": "MoveKeyPreset",
        }
        for line, key in cases.items():
            with self.subTest(line=line):
                doc = C.IniDocument.parse((base + line + "\n").encode())
                with self.assertRaises(C.CodecError) as cm:
                    C.settings_from_ini(doc)
                self.assertEqual(cm.exception.code, "VALIDATION_FAILED")
                self.assertIn(key, cm.exception.message)

    def test_apply_settings_updates_only_bcs_keys(self):
        original = vec("p12_settings_full.ini")
        doc = C.IniDocument.parse(original)
        values, _ = C.settings_from_ini(doc)
        values["TextSpeedType"] = "Fast"
        values["SoundVolumeMaster"] = 65
        values["bSpecialScreenEffect"] = True
        values["BorderlessRenderResolution"] = (1920, 1080)
        values["DialogueTextSpeedScale"] = 0.5
        C.apply_settings_to_ini(doc, values)
        out = doc.serialize()
        self.assertNotEqual(out, original)
        before = original.decode().split("\r\n")
        after = out.decode().split("\r\n")
        changed = [(b, a) for b, a in zip(before, after) if b != a]
        self.assertEqual(
            changed,
            [
                ("TextSpeedType=EBCS_TextSpeedType_Maximum", "TextSpeedType=EBCS_TextSpeedType_Fast"),
                ("SoundVolumeMaster=80", "SoundVolumeMaster=65"),
                ("bSpecialScreenEffect=False", "bSpecialScreenEffect=True"),
                ("BorderlessRenderResolution=(X=1280,Y=720)", "BorderlessRenderResolution=(X=1920,Y=1080)"),
            ],
        )
        self.assertEqual(len(before), len(after))
        # GVAS-only keys are not inserted into a doc that did not have them.
        self.assertNotIn("DialogueTextSpeedScale", out.decode())
        self.assertNotIn("bDialogueIgnoreUserTextSpeed", out.decode())
        # Unknown inherited keys untouched.
        self.assertIn("bUseVSync=True", out.decode())
        self.assertIn("ResolutionSizeX=1280", out.decode())
        # Re-reading yields the updated typed values.
        values2, _ = C.settings_from_ini(doc)
        self.assertEqual(values2["TextSpeedType"], "Fast")
        self.assertEqual(values2["SoundVolumeMaster"], 65)
        self.assertIs(values2["bSpecialScreenEffect"], True)
        self.assertEqual(values2["BorderlessRenderResolution"], (1920, 1080))
        self.assertEqual(values2["DialogueTextSpeedScale"], 1.0)

    def test_apply_updates_gvas_keys_when_present(self):
        doc = C.IniDocument.parse(vec("p12_settings_gvas_keys.ini"))
        values, _ = C.settings_from_ini(doc)
        values["DialogueTextSpeedScale"] = 0.5
        values["bDialogueIgnoreUserTextSpeed"] = False
        values["TextSpeedType"] = "Slow"
        # Minimal doc lacks the 13 other observed keys: they are added.
        C.apply_settings_to_ini(doc, values)
        out_bytes = doc.serialize()
        out = out_bytes.decode("utf-8")
        self.assertIn("DialogueTextSpeedScale=0.500000\n", out)
        self.assertIn("bDialogueIgnoreUserTextSpeed=False\n", out)
        self.assertIn("TextSpeedType=EBCS_TextSpeedType_Slow\n", out)
        values2, unknown = C.settings_from_ini(C.IniDocument.parse(out.encode()))
        self.assertEqual(unknown, [])
        self.assertEqual(values2["DialogueTextSpeedScale"], 0.5)
        self.assertIs(values2["bDialogueIgnoreUserTextSpeed"], False)
        self.assertEqual(values2["TextSpeedType"], "Slow")
        keys = doc.keys(C.INI_SETTINGS_SECTION_NAME)
        # Missing canonical keys are inserted after the last present canonical
        # key (here TextSpeedType); the two pre-existing GVAS-only keys stay.
        self.assertEqual(keys[:len(C.INI_OBSERVED_KEYS)], list(C.INI_OBSERVED_KEYS))
        self.assertEqual(keys[len(C.INI_OBSERVED_KEYS):],
                         ["DialogueTextSpeedScale", "bDialogueIgnoreUserTextSpeed"])
        self.assertEqual(len(keys), len(set(keys)))
        # Second apply is byte-idempotent.
        C.apply_settings_to_ini(doc, values2)
        self.assertEqual(doc.serialize(), out_bytes)

    def test_apply_adds_missing_keys_in_canonical_order(self):
        doc = C.IniDocument.parse(
            b"[Other]\nx=1\n\n[/Script/Bacchus.BCS_GameUserSettings]\nSoundVolumeSE=10\n\n[Z]\ny=2\n")
        values, _ = C.settings_from_ini(doc)
        values["Coins"] = 1  # ignored: not a settings field
        values["SearchFieldOfView"] = 90
        C.apply_settings_to_ini(doc, values)
        keys = doc.keys(C.INI_SETTINGS_SECTION_NAME)
        self.assertEqual(keys[:len(C.INI_OBSERVED_KEYS)], list(C.INI_OBSERVED_KEYS))
        out = doc.serialize().decode()
        self.assertTrue(out.startswith("[Other]\nx=1\n\n"))
        self.assertTrue(out.endswith("[Z]\ny=2\n"))
        values2, _ = C.settings_from_ini(C.IniDocument.parse(out.encode()))
        self.assertEqual(values2["SearchFieldOfView"], 90)
        self.assertEqual(values2["SoundVolumeSE"], 10)

    def test_apply_creates_section_when_absent(self):
        original = b"[ScalabilityGroups]\nsg.ResolutionQuality=100"  # no trailing newline
        doc = C.IniDocument.parse(original)
        values, _ = C.settings_from_ini(doc)
        values["SoundVolumeMaster"] = 55
        C.apply_settings_to_ini(doc, values)
        out = doc.serialize()
        parsed = C.IniDocument.parse(out)  # must remain parseable
        self.assertEqual(parsed.section_names(), ["ScalabilityGroups", C.INI_SETTINGS_SECTION_NAME])
        text = out.decode()
        # LF is auto-detected from the document's existing line ending.
        self.assertIn("sg.ResolutionQuality=100\n", text)
        self.assertTrue(text.startswith("[ScalabilityGroups]\nsg.ResolutionQuality=100\n\n"))
        self.assertIn("[" + C.INI_SETTINGS_SECTION_NAME + "]\n", text)
        section_keys = parsed.keys(C.INI_SETTINGS_SECTION_NAME)
        self.assertEqual(section_keys, list(C.INI_OBSERVED_KEYS))
        self.assertNotIn("DialogueTextSpeedScale", section_keys)
        self.assertNotIn("bDialogueIgnoreUserTextSpeed", section_keys)
        values2, _ = C.settings_from_ini(parsed)
        self.assertEqual(values2["SoundVolumeMaster"], 55)
        self.assertEqual(values2["TextSpeedType"], "Normal")
        # create_if_missing=False: document untouched.
        doc2 = C.IniDocument.parse(original)
        C.apply_settings_to_ini(doc2, values, create_if_missing=False)
        self.assertEqual(doc2.serialize(), original)
        # Idempotent after creation.
        snap = doc.serialize()
        C.apply_settings_to_ini(doc, values2)
        self.assertEqual(doc.serialize(), snap)

    def test_newline_selection_and_value_injection_guard(self):
        doc = C.IniDocument.parse(b"[A]\r\nk=v\r\n")
        self.assertEqual(doc.newline(), "\r\n")
        doc.ensure_section("B", [("x", "1")])
        self.assertEqual(doc.serialize(), b"[A]\r\nk=v\r\n\r\n[B]\r\nx=1\r\n")
        with self.assertRaises(C.CodecError) as cm:
            doc.set("A", "k", "a\nb")
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")
        with self.assertRaises(C.CodecError) as cm:
            doc.add_key("A", "new", "a\rb")
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")
        self.assertFalse(doc.set("A", "missing", "1"))
        self.assertFalse(doc.add_key("Missing", "k", "1"))
        self.assertEqual(doc.add_key("A", "k", "2"), True)
        self.assertEqual(doc.get("A", "k"), "2")

    def test_ini_float_and_enum_format(self):
        self.assertEqual(C._settings_ini_format_value(C.DESC_FLOAT, 0.5, "f"), "0.500000")
        self.assertEqual(C._settings_ini_format_value(("enum", "EBCS_TextSpeedType"), "Fast", "e"),
                         "EBCS_TextSpeedType_Fast")
        self.assertEqual(C._settings_ini_format_value(C.DESC_INTPOINT, (-1, 2), "p"), "(X=-1,Y=2)")
        with self.assertRaises(C.CodecError) as cm:
            C._settings_ini_format_value(("enum", "EBCS_TextSpeedType"), "EBCS_MAX", "e")
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")


# Observed live-original boot1 values for the BCS section (identical in the
# three live Windows captures boot1/boot2/boot3).
CAPTURED_FRESH_VALUES = {
    "TextSpeedType": "Normal",
    "SoundVolumeMaster": 100,
    "SoundVolumeBGM": 100,
    "SoundVolumeSE": 100,
    "SoundVolumeVoice": 100,
    "LookSensitivityMouse": 3,
    "LookSensitivityGamepad": 3,
    "bSpecialScreenEffect": True,
    "SearchFieldOfView": 80,
    "SearchMoveSpeedPercent": 100,
    "bInvertLookYMouse": False,
    "bInvertLookYGamepad": False,
    "MoveKeyPreset": "WASD",
    "BorderlessRenderResolution": (960, 720),
    "bBacchusDefaultsApplied": True,
    "bMoveKeyPresetInitialized": True,
}

# Machine/run-derived values observed identically in the three live captures
# except the 11 benchmark lines (overridden per capture below).
CAPTURED_FRESH_RUNTIME = dict(
    sg_resolution_quality=93.75,
    sg_effects_quality=3,
    fullscreen_mode=1,
    last_confirmed_fullscreen_mode=1,
    preferred_fullscreen_mode=1,
    resolution_size_x=960,
    resolution_size_y=540,
    last_user_confirmed_resolution_size_x=960,
    last_user_confirmed_resolution_size_y=540,
    frame_rate_limit=30.0,
    desired_screen_width=1280,
    desired_screen_height=720,
    last_user_confirmed_desired_screen_width=1280,
    last_user_confirmed_desired_screen_height=720,
)

# name -> (expected byte length, sha256, benchmark overrides)
LIVE_CAPTURE_FRESH_INI = {
    "boot1_first_launch": (
        2232,
        "270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d",
        dict(
            last_cpu_benchmark_result=163.497223,
            last_gpu_benchmark_result=3.637414,
            last_cpu_benchmark_steps=(166.659622, 161.388962),
            last_gpu_benchmark_steps=(1.632271, 1.485639, 1.126598, 2.019072,
                                      10.963841, 6.744454, 10.038966),
        ),
    ),
    "boot2_after_lang_select": (
        2232,
        "5065f73111b54faec7013aed752316384ece6a7df82901fdc1427ee2b1ddd880",
        dict(
            last_cpu_benchmark_result=159.260788,
            last_gpu_benchmark_result=3.614159,
            last_cpu_benchmark_steps=(159.419937, 159.154678),
            last_gpu_benchmark_steps=(1.606061, 1.484330, 1.111508, 2.000011,
                                      10.927946, 6.702205, 10.025738),
        ),
    ),
    "boot3_after_new_game_flow": (
        2231,
        "b81a52d14c50e6522c9b6306cb38aae427f4ed06bbe24c5a00b3982704bddfbe",
        dict(
            last_cpu_benchmark_result=162.091415,
            last_gpu_benchmark_result=3.591397,
            last_cpu_benchmark_steps=(165.323944, 159.936386),
            last_gpu_benchmark_steps=(1.581805, 1.472386, 1.104262, 1.976104,
                                      10.907482, 6.633897, 9.947315),
        ),
    ),
}


class FreshSettingsIniWriterTests(unittest.TestCase):
    def test_fresh_document_structure_neutral_defaults(self):
        values = {name: C.clone_default(default) for name, _, default in C.SCHEMA_SETTINGS.fields}
        data = C.fresh_settings_ini_bytes(values)
        doc = C.IniDocument.parse(data)
        self.assertEqual(doc.section_names(), [
            "ScalabilityGroups", "/Script/Bacchus.BCS_GameUserSettings",
            "/Script/Engine.GameUserSettings", "/Script/Bacchus.BCS_UserSettingsSubsystem"])
        self.assertTrue(data.startswith(b";METADATA=(Diff=true, UseCommands=true)\r\n"))
        self.assertTrue(data.endswith(b"\r\n\r\n"))
        lines = data.decode("utf-8").split("\r\n")
        self.assertEqual(len(lines), 82)  # 81 CRLF lines + empty tail after final CRLF
        self.assertTrue(all(line.eol == "\r\n" for line in doc.lines))
        self.assertEqual(len(doc.lines), 81)
        keys = [line for line in doc.lines if line.kind == "key"]
        self.assertEqual(len(keys), 72)
        self.assertEqual(len(doc.keys("ScalabilityGroups")), 12)
        # 16 observed + 42 inherited key lines (51 distinct names: benchmark
        # step keys repeat, 2x CPU steps and 7x GPU steps).
        self.assertEqual(len(doc.keys(C.INI_SETTINGS_SECTION_NAME)), 51)
        self.assertEqual(doc.keys("/Script/Engine.GameUserSettings"),
                         ["bUseDesiredScreenHeight"])
        self.assertEqual(doc.keys("/Script/Bacchus.BCS_UserSettingsSubsystem"),
                         ["LastWindowTitle"])
        # Neutral runtime defaults (no captured benchmark/display data).
        self.assertEqual(doc.get("ScalabilityGroups", "sg.ResolutionQuality"), "0")
        self.assertEqual(doc.get(C.INI_SETTINGS_SECTION_NAME, "ResolutionSizeX"), "0")
        self.assertEqual(doc.get(C.INI_SETTINGS_SECTION_NAME, "FullscreenMode"), "0")
        self.assertEqual(doc.get(C.INI_SETTINGS_SECTION_NAME, "FrameRateLimit"), "0.000000")
        self.assertEqual(doc.get(C.INI_SETTINGS_SECTION_NAME, "Version"), "5")
        self.assertEqual(doc.get(C.INI_SETTINGS_SECTION_NAME, "AudioQualityLevel"), "0")
        self.assertEqual(doc.get(C.INI_SETTINGS_SECTION_NAME, "LastCPUBenchmarkSteps"),
                         "0.000000")
        repeated = [line.key for line in keys
                    if line.key in ("LastCPUBenchmarkSteps", "LastGPUBenchmarkSteps")]
        self.assertEqual(repeated, ["LastCPUBenchmarkSteps"] * 2 +
                         ["LastGPUBenchmarkSteps"] * 7)
        # Typed round-trip: class defaults preserved, including (0,0).
        values2, unknown = C.settings_from_ini(doc)
        self.assertEqual(values2, values)
        self.assertEqual(unknown.count("LastCPUBenchmarkSteps"), 2)
        self.assertEqual(unknown.count("LastGPUBenchmarkSteps"), 7)
        self.assertEqual(len(unknown), 42)

    def test_empty_document_apply_emits_fresh_original_layout(self):
        values = {name: C.clone_default(default) for name, _, default in C.SCHEMA_SETTINGS.fields}
        doc = C.IniDocument([])
        C.apply_settings_to_ini(doc, values)
        out = doc.serialize()
        self.assertEqual(len([line for line in doc.lines if line.kind == "key"]), 72)
        self.assertEqual(len(doc.section_names()), 4)
        self.assertTrue(out.startswith(b";METADATA="))
        self.assertEqual(out, C.fresh_settings_ini_bytes(values))
        # create_if_missing=False leaves an empty document untouched.
        empty = C.IniDocument([])
        C.apply_settings_to_ini(empty, values, create_if_missing=False)
        self.assertEqual(empty.serialize(), b"")
        # Explicit fresh writer refuses a non-empty document.
        nonempty = C.IniDocument.parse(b"[A]\r\nk=v\r\n")
        with self.assertRaises(C.CodecError) as cm:
            C.write_fresh_settings_ini(nonempty, values)
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")

    def test_live_captures_reproduced_byte_exact(self):
        for name, (size, expected_sha, bench) in LIVE_CAPTURE_FRESH_INI.items():
            with self.subTest(capture=name):
                runtime = C.FreshSettingsIniRuntime(**CAPTURED_FRESH_RUNTIME, **bench)
                data = C.fresh_settings_ini_bytes(CAPTURED_FRESH_VALUES, runtime)
                self.assertEqual(len(data), size)
                self.assertEqual(hashlib.sha256(data).hexdigest(), expected_sha)
                parsed = C.IniDocument.parse(data)
                self.assertEqual(parsed.serialize(), data)
                self.assertTrue(data.startswith(b";METADATA=(Diff=true, UseCommands=true)\r\n"))
                self.assertEqual(len(parsed.lines), 81)
                self.assertEqual(len(parsed.section_names()), 4)
                self.assertEqual(sum(1 for line in parsed.lines if line.kind == "key"), 72)
                self.assertEqual(parsed.get(C.INI_SETTINGS_SECTION_NAME,
                                            "BorderlessRenderResolution"), "(X=960,Y=720)")

    def test_captures_differ_only_in_benchmark_values(self):
        def body(bench):
            rt = C.FreshSettingsIniRuntime(**CAPTURED_FRESH_RUNTIME, **bench)
            return C.fresh_settings_ini_bytes(CAPTURED_FRESH_VALUES, rt)
        a = body(LIVE_CAPTURE_FRESH_INI["boot1_first_launch"][2])
        b = body(LIVE_CAPTURE_FRESH_INI["boot2_after_lang_select"][2])
        diff = [(x, y) for x, y in zip(a.split(b"\r\n"), b.split(b"\r\n")) if x != y]
        self.assertTrue(diff)
        self.assertTrue(all(x.split(b"=", 1)[0] == y.split(b"=", 1)[0] for x, y in diff))
        keys = {x.split(b"=", 1)[0].decode() for x, _ in diff}
        self.assertLessEqual(keys, {
            "LastCPUBenchmarkResult", "LastGPUBenchmarkResult",
            "LastCPUBenchmarkSteps", "LastGPUBenchmarkSteps"})

    def test_runtime_values_flow_into_fresh_document(self):
        values = {name: C.clone_default(default) for name, _, default in C.SCHEMA_SETTINGS.fields}
        values["SoundVolumeMaster"] = 65
        values["BorderlessRenderResolution"] = (1920, 1080)
        rt = C.FreshSettingsIniRuntime(
            sg_resolution_quality=75.5, sg_effects_quality=2, resolution_size_x=1920,
            resolution_size_y=1080, fullscreen_mode=1, last_confirmed_fullscreen_mode=1,
            preferred_fullscreen_mode=1, frame_rate_limit=60.0, display_id="Disp0",
            display_index=0, use_vsync=True, last_window_title="<TITLE>")
        data = C.fresh_settings_ini_bytes(values, rt)
        doc = C.IniDocument.parse(data)
        self.assertEqual(doc.get("ScalabilityGroups", "sg.ResolutionQuality"), "75.5")
        self.assertEqual(doc.get("ScalabilityGroups", "sg.EffectsQuality"), "2")
        self.assertEqual(doc.get(C.INI_SETTINGS_SECTION_NAME, "SoundVolumeMaster"), "65")
        self.assertEqual(doc.get(C.INI_SETTINGS_SECTION_NAME, "BorderlessRenderResolution"),
                         "(X=1920,Y=1080)")
        self.assertEqual(doc.get(C.INI_SETTINGS_SECTION_NAME, "ResolutionSizeX"), "1920")
        self.assertEqual(doc.get(C.INI_SETTINGS_SECTION_NAME, "FrameRateLimit"), "60.000000")
        self.assertEqual(doc.get(C.INI_SETTINGS_SECTION_NAME, "DisplayID"), "Disp0")
        self.assertEqual(doc.get(C.INI_SETTINGS_SECTION_NAME, "bUseVSync"), "True")
        self.assertEqual(doc.get("/Script/Bacchus.BCS_UserSettingsSubsystem",
                                 "LastWindowTitle"), "<TITLE>")
        # Changing only the runtime changes the bytes.
        rt2 = C.FreshSettingsIniRuntime(frame_rate_limit=120.0)
        self.assertNotEqual(C.fresh_settings_ini_bytes(values, rt),
                            C.fresh_settings_ini_bytes(values, rt2))
        # Invalid inputs are refused before mutating the document.
        doc2 = C.IniDocument([])
        bad_values = dict(values)
        bad_values["TextSpeedType"] = "EBCS_TextSpeedType_Bogus"
        with self.assertRaises(C.CodecError) as cm:
            C.apply_settings_to_ini(doc2, bad_values)
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")
        self.assertEqual(doc2.serialize(), b"")
        with self.assertRaises(C.CodecError) as cm:
            C.fresh_settings_ini_bytes(values, C.FreshSettingsIniRuntime(
                frame_rate_limit=float("nan")))
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")
        with self.assertRaises(C.CodecError) as cm:
            C.fresh_settings_ini_bytes(values, C.FreshSettingsIniRuntime(
                last_window_title="a\r\nb"))
        self.assertEqual(cm.exception.code, "VALIDATION_FAILED")
        # Missing BCS values fall back to schema defaults in the fresh writer.
        fresh = C.build_fresh_settings_ini_document({"SoundVolumeSE": 42})
        out = fresh.serialize()
        parsed = C.IniDocument.parse(out)
        self.assertEqual(parsed.get(C.INI_SETTINGS_SECTION_NAME, "SoundVolumeSE"), "42")
        self.assertEqual(parsed.get(C.INI_SETTINGS_SECTION_NAME, "SoundVolumeMaster"), "100")
        self.assertEqual(len([l for l in parsed.lines if l.kind == "key"]), 72)


# ---------------------------------------------------------------------------
# Paths / slots
# ---------------------------------------------------------------------------


class PathTests(unittest.TestCase):
    LOCAL = r"C:\Users\alice\AppData\Local"

    def test_windows_roots(self):
        self.assertEqual(
            C.windows_save_root(self.LOCAL),
            "C:/Users/alice/AppData/LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK",
        )
        self.assertEqual(
            C.windows_legacy_save_root(self.LOCAL),
            "C:/Users/alice/AppData/LocalLow/AllianceArts/DrunkenGoddessReflux",
        )
        self.assertEqual(
            C.windows_settings_path(self.LOCAL),
            "C:/Users/alice/AppData/Local/PUKEY_GODDESS_SHOT_TRICK/Saved/Config/Windows/GameUserSettings.ini",
        )

    def test_slot_paths(self):
        root = C.windows_save_root(self.LOCAL)
        self.assertEqual(C.SLOT_NAMES, ("GameData", "ChallengeData", "SystemData"))
        self.assertEqual(C.slot_path(root, "GameData"),
                         "C:/Users/alice/AppData/LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK/GameData.sav")
        self.assertEqual(C.slot_path(root, "ChallengeData"), root + "/ChallengeData.sav")
        self.assertEqual(C.slot_path(root, "SystemData"), root + "/SystemData.sav")
        for bad in ("", ".", "..", "a/b", "a\\b", "C:evil", "x\x00y", "trail.", "trail ", None):
            self.assertEqual(C.slot_path(root, bad), "", repr(bad))
        self.assertEqual(C.slot_path("", "GameData"), "")
        self.assertEqual(C.slot_path(None, "GameData"), "")

    def test_legacy_candidates(self):
        cands = C.legacy_save_candidates(self.LOCAL, "GameData")
        self.assertEqual(
            cands,
            [
                "C:/Users/alice/AppData/LocalLow/AllianceArts/DrunkenGoddessReflux/GameData.sav",
                "C:/Users/alice/AppData/LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK/GameData.sav",
            ],
        )
        self.assertEqual(C.legacy_save_candidates(self.LOCAL, "../x"), [])

    def test_ps4_host_policy_paths(self):
        self.assertEqual(C.PS4_SAVE_ROOT, "/data/DrunkenGoddessReflux")
        self.assertEqual(C.ps4_settings_path(), "/data/DrunkenGoddessReflux/GameUserSettings.ini")
        self.assertEqual(C.ps4_settings_path("/tmp/x"), "/tmp/x/GameUserSettings.ini")
        self.assertEqual(C.slot_path(C.PS4_SAVE_ROOT, "SystemData"),
                         "/data/DrunkenGoddessReflux/SystemData.sav")

    def test_root_arguments_required(self):
        for fn in (C.windows_save_root, C.windows_legacy_save_root, C.windows_settings_path):
            for bad in ("", None, 5):
                with self.assertRaises(C.CodecError) as cm:
                    fn(bad)
                self.assertEqual(cm.exception.code, "VALIDATION_FAILED")


# ---------------------------------------------------------------------------
# CLI smoke tests
# ---------------------------------------------------------------------------


class CliTests(unittest.TestCase):
    def _run(self, argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = C.main(argv)
        return rc, buf.getvalue()

    def test_cli_roundtrip_and_info(self):
        rc, out = self._run(["roundtrip", str(VECTORS / "bcs_savegame_default.sav")])
        self.assertEqual(rc, 0)
        self.assertIn("ROUNDTRIP_OK", out)
        self.assertIn("TYPED_ROUNDTRIP_OK", out)
        rc, out = self._run(["roundtrip", str(VECTORS / "bcs_savegame_file_version4.sav")])
        self.assertEqual(rc, 0)
        self.assertIn("TYPED_ROUNDTRIP_OK", out)
        rc, out = self._run(["roundtrip", str(VECTORS / "bcs_savegame_future_data_version.sav")])
        self.assertEqual(rc, 0)
        self.assertIn("TYPED_ROUNDTRIP_OK", out)
        rc, out = self._run(["info", str(VECTORS / "bcs_savegame_future_data_version.sav")])
        self.assertEqual(rc, 0)
        summary = json.loads(out)
        self.assertEqual(summary["typed"]["values"]["SaveDataVersion"], 4)
        self.assertNotIn("typed_error", summary)
        rc, out = self._run(["info", "--tolerant", str(VECTORS / "bcs_savegame_scalars.sav")])
        self.assertEqual(rc, 0)
        summary = json.loads(out)
        self.assertEqual(summary["typed"]["values"]["Difficulty"], "Hard")
        self.assertEqual(summary["typed"]["unknown_fields"], [])
        rc, out = self._run(["info", str(VECTORS / "bcs_savegame_file_version4.sav")])
        self.assertEqual(rc, 0)
        summary = json.loads(out)
        self.assertEqual(summary["generic_error"]["code"], "UNSUPPORTED_VERSION")
        self.assertEqual(summary["typed_error"]["code"], "UNSUPPORTED_VERSION")
        rc, out = self._run(["info", "--tolerant", str(VECTORS / "bcs_savegame_file_version4.sav")])
        self.assertEqual(rc, 0)
        summary = json.loads(out)
        self.assertEqual(summary["generic"]["file_version"], 4)
        self.assertNotIn("typed_error", summary)

    def test_cli_paths_and_failure_exit(self):
        rc, out = self._run(["paths", "--local-appdata", r"C:\Users\bob\AppData\Local"])
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertEqual(data["slots"]["GameData"],
                         "C:/Users/bob/AppData/LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK/GameData.sav")
        self.assertEqual(data["ps4_settings_path"], "/data/DrunkenGoddessReflux/GameUserSettings.ini")
        rc, out = self._run(["roundtrip", str(VECTORS / "p12_file_version2.sav")])
        self.assertEqual(rc, 1)
        self.assertIn("UNSUPPORTED_VERSION", out)


if __name__ == "__main__":
    unittest.main()
