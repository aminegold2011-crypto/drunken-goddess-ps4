#!/usr/bin/env python3
"""Unit tests for tools/parity/p20_agent9_host_integration_check.py (p20 helper).

Pure standard library: exercises the pure checking helpers on synthetic
dg-parity-trace-v1 records, manifests and temp trees. No compiled binaries are
required; the end-to-end run of the tool is recorded in
analysis/parity/p20_agent9_host_integration.json and
reports/helpers/p20-agent-9.md.
"""
from __future__ import annotations

import hashlib
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools" / "parity"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import p20_agent9_host_integration_check as chk  # noqa: E402

SCREENS = list(chk.REQUIRED_SCREENS)


def _header(screens=None):
    return {
        "type": "header",
        "schema": "dg-parity-trace-v1",
        "source": "port",
        "screens": list(screens if screens is not None else SCREENS),
    }


def _summary(**counters):
    out = {"type": "summary", "result": "ok", "counters": dict(counters)}
    return out


def _valid_body():
    body = []
    for i, screen in enumerate(SCREENS):
        body.append({"type": "state", "tick": i, "screen": screen, "state": "x"})
    for i, cue in enumerate(chk.REQUIRED_CUE_TYPES):
        if cue == "save":
            continue
        body.append({"type": cue, "tick": 10 + i, "screen": "boot"})
    body.append({
        "type": "save", "tick": 100, "slot": "profile", "action": "save",
        "sha256": "a" * 64, "size": 10, "result": "ok",
    })
    body.append({
        "type": "save", "tick": 120, "slot": "profile", "action": "load",
        "sha256": "a" * 64, "size": 10, "result": "ok",
    })
    body.sort(key=lambda r: r["tick"])
    return body


def _trace(body, summary=None):
    return [_header(), *body, summary or _summary()]


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class P20ProfileTests(unittest.TestCase):
    def test_valid_trace_passes(self):
        res = chk.check_p20_profile(_trace(_valid_body()))
        self.assertTrue(res["pass"], res["errors"])
        self.assertEqual(res["body_records"], len(_valid_body()))
        self.assertEqual(res["save_digest_pairs"], ["profile"])
        self.assertEqual(res["state_screens"], sorted(SCREENS))

    def test_missing_screen_and_save_pair_flagged(self):
        body = [r for r in _valid_body() if r.get("screen") != "search" or r["type"] != "state"]
        body = [r for r in body if r.get("type") != "save"]
        res = chk.check_p20_profile(_trace(body))
        self.assertFalse(res["pass"])
        joined = " ".join(res["errors"])
        self.assertIn("search", joined)
        self.assertIn("no save record", joined)

    def test_bad_result_and_header_source_flagged(self):
        body = _valid_body()
        recs = _trace(body, _summary())
        recs[0]["source"] = "original"
        recs[-1]["result"] = "error"
        res = chk.check_p20_profile(recs)
        self.assertFalse(res["pass"])
        joined = " ".join(res["errors"])
        self.assertIn("header.source", joined)
        self.assertIn("summary.result", joined)

    def test_missing_header_and_summary_flagged(self):
        res = chk.check_p20_profile([])
        self.assertFalse(res["pass"])
        self.assertIn("missing header", res["errors"])
        self.assertIn("missing summary", res["errors"])


class BootPrefixTests(unittest.TestCase):
    def _bh(self):
        body = [
            {"type": "event", "tick": 1, "name": "boot_started"},
            {"type": "ui", "tick": 2500, "screen": "pause", "widget": "SomeButton", "focus": True},
            {"type": "event", "tick": 2549, "name": "title_entered"},
            {"type": "event", "tick": 2600, "name": "quit_requested"},
        ]
        return [_header(), *body, _summary()]

    def _pt(self):
        body = [
            {"type": "event", "tick": 1, "name": "boot_started"},
            {"type": "ui", "tick": 2500, "screen": "pause", "widget": "SomeButton", "focus": True},
            {
                "type": "ui", "tick": 2500, "screen": "pause",
                "widget": chk.TRICK_LIST_FOCUS, "focus": True, "visible": True,
            },
            {"type": "event", "tick": 2549, "name": "title_entered"},
            {"type": "event", "tick": 2700, "name": "menu_entered"},
        ]
        return [_header(), *body, _summary()]

    def test_known_focus_delta_passes(self):
        res = chk.check_boot_prefix(self._pt(), self._bh())
        self.assertTrue(res["pass"], res["errors"])
        self.assertEqual(res["prefix_last_tick"], 2549)
        self.assertEqual(res["matched_records"], 3)
        self.assertEqual(res["playthrough_prefix_records"], 4)
        self.assertEqual(len(res["known_emit_snapshots_delta"]), 1)

    def test_unexpected_delta_fails(self):
        pt = self._pt()
        pt[2]["widget"] = "OtherButton"  # type: ignore[index]
        res = chk.check_boot_prefix(pt, self._bh())
        self.assertFalse(res["pass"])
        self.assertTrue(any("unexpected prefix delta" in e for e in res["errors"]))

    def test_no_title_entered_in_harness(self):
        bh = [{"type": "header"}, {"type": "event", "tick": 1, "name": "x"}, {"type": "summary"}]
        res = chk.check_boot_prefix(self._pt(), bh)
        self.assertFalse(res["pass"])
        self.assertIn("no title_entered", res["errors"][0])


class AudioProvenanceTests(unittest.TestCase):
    def _fixtures(self):
        table = {
            "counts": {"scripts": 1, "entries": 2},
            "scripts": {
                "CS_EVENT_000_00": [
                    {"action": "play", "cue": "BGM/CS_000", "channel": "bgm", "volume": 100, "loop": True},
                    {"action": "oneshot", "cue": "SE/ClickButton", "channel": "se", "volume": 80},
                ]
            },
        }
        manifest = {"assets": {"BGM/CS_000": {}, "SE/ClickButton": {}}}
        extracted = {
            "assets": [
                {"category": "bgm", "output_name": "CS_000.wav", "in_game_audio": True},
                {"category": "se", "output_name": "ClickButton.wav", "in_game_audio": True},
            ]
        }
        body = [
            {"type": "event", "tick": 50, "name": "script", "detail": "CS_EVENT_000_00 dispatch"},
            {"type": "audio", "tick": 50, "action": "play", "cue": "BGM/CS_000",
             "channel": "bgm", "volume": 100, "loop": True},
            {"type": "audio", "tick": 50, "action": "oneshot", "cue": "SE/ClickButton",
             "channel": "se", "volume": 80},
        ]
        summary = _summary(audio_cue_records=2, audio_cue_scripts=1)
        return table, manifest, extracted, [_header(), *body, summary]

    def test_projection_matches_table_and_manifests(self):
        table, manifest, extracted, records = self._fixtures()
        res = chk.check_audio_provenance(records, table, manifest, extracted)
        self.assertTrue(res["pass"], res["errors"])
        self.assertEqual(res["audio_records"], 2)
        self.assertEqual(res["bgm_records"], 1)
        self.assertEqual(res["one_shot_records"], 1)
        self.assertEqual(res["scripts"], ["CS_EVENT_000_00"])
        self.assertEqual(res["distinct_cues"], ["BGM/CS_000", "SE/ClickButton"])

    def test_audio_without_script_tick_fails(self):
        table, manifest, extracted, records = self._fixtures()
        records[2]["tick"] = 51  # type: ignore[index]
        res = chk.check_audio_provenance(records, table, manifest, extracted)
        self.assertFalse(res["pass"])
        joined = " ".join(res["errors"])
        self.assertIn("without a script dispatch", joined)
        self.assertIn("!= table projection", joined)

    def test_unresolved_cue_and_counter_drift_fail(self):
        table, manifest, extracted, records = self._fixtures()
        records[2]["cue"] = "SE/Missing"  # type: ignore[index]
        records[-1]["counters"]["audio_cue_records"] = 99
        manifest["assets"]["SE/ClickButton"] = {}
        res = chk.check_audio_provenance(records, table, manifest, extracted)
        self.assertFalse(res["pass"])
        joined = " ".join(res["errors"])
        self.assertIn("audio_cue_records", joined)

    def test_non_ingame_decoded_asset_fails(self):
        table, manifest, extracted, records = self._fixtures()
        extracted["assets"][0]["in_game_audio"] = False
        res = chk.check_audio_provenance(records, table, manifest, extracted)
        self.assertFalse(res["pass"])
        self.assertTrue(any("not in_game_audio" in e for e in res["errors"]))


class VideoProvenanceTests(unittest.TestCase):
    def _inventory(self):
        return {"movies": [{"name": "T_PRERENDER_OP_EN"}, {"name": "other"}]}

    def test_duration_timeline_passes(self):
        body = [
            {"type": "video", "tick": 0, "action": "play", "asset": "T_PRERENDER_OP_EN", "duration_ticks": 60},
            {"type": "video", "tick": 60, "action": "end", "asset": "T_PRERENDER_OP_EN", "duration_ticks": 60},
        ]
        res = chk.check_video_provenance([_header(), *body, _summary()], self._inventory())
        self.assertTrue(res["pass"], res["errors"])
        self.assertEqual(res["assets"], ["T_PRERENDER_OP_EN"])
        self.assertEqual(res["durations"], {"T_PRERENDER_OP_EN": 60})

    def test_unknown_asset_and_bad_end_tick_fail(self):
        body = [
            {"type": "video", "tick": 0, "action": "play", "asset": "T_MISSING", "duration_ticks": 60},
            {"type": "video", "tick": 59, "action": "end", "asset": "T_MISSING", "duration_ticks": 60},
        ]
        res = chk.check_video_provenance([_header(), *body, _summary()], self._inventory())
        self.assertFalse(res["pass"])
        joined = " ".join(res["errors"])
        self.assertIn("missing from analysis/video/video_inventory.json", joined)
        self.assertIn("end.tick-play.tick=59 != 60", joined)


class LayoutResolutionTests(unittest.TestCase):
    def setUp(self):
        self.by_asset = {
            "WB_Title": {"Root/VerticalBox_0/Button_Continue"},
            "WB_UINavButton_UseImage": {"SizeBox_0/NavButton"},
            "WB_DifficultyCard": {"SizeBox_Root/Overlay_Root/NavButton"},
        }
        self.by_path = {}
        self.names_by_asset = {}
        for asset, paths in self.by_asset.items():
            names = set()
            for p in paths:
                self.by_path.setdefault(p, set()).add(asset)
                names.add(p.rsplit("/", 1)[-1])
            self.names_by_asset[asset] = names

    def test_exact_path(self):
        asset, mode, err = chk.resolve_layout_path(
            "Root/VerticalBox_0/Button_Continue", self.by_asset, self.by_path,
            self.names_by_asset, {"WB_Title"},
        )
        self.assertEqual((asset, mode, err), ("WB_Title", "exact", None))

    def test_leaf_name_fallback(self):
        asset, mode, err = chk.resolve_layout_path(
            "Button_Continue", self.by_asset, self.by_path, self.names_by_asset, {"WB_Title"},
        )
        self.assertEqual((asset, mode, err), ("WB_Title", "leaf-name", None))

    def test_mounted_child_fallback(self):
        asset, mode, err = chk.resolve_layout_path(
            "Root/PanelOverlay/Content/Body/RightPanel/Card_Normal/Overlay_Root/NavButton",
            self.by_asset, self.by_path, self.names_by_asset, {"WB_DifficultyCard"},
        )
        self.assertEqual((asset, mode, err), ("WB_DifficultyCard", "mounted-child", None))

    def test_missing_path_rejected(self):
        asset, mode, err = chk.resolve_layout_path(
            "Root/Nope/Button", self.by_asset, self.by_path, self.names_by_asset, {"WB_Title"},
        )
        self.assertIsNone(asset)
        self.assertIsNone(mode)
        self.assertIsNotNone(err)

    def test_wrong_asset_rejected(self):
        _, _, err = chk.resolve_layout_path(
            "SizeBox_0/NavButton", self.by_asset, self.by_path, self.names_by_asset,
            {"WB_DifficultyCard"},
        )
        self.assertIsNotNone(err)

    def test_settings_ui_screen_paths_and_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            header = root / "src/settings_ui/include/dg/settings_ui/settings_ui_screens.hpp"
            header.parent.mkdir(parents=True)
            header.write_text(
                'constexpr const char* kPauseTrick = "PauseRoot/MainContent/MenuButtons/TrickListButton";\n'
                'constexpr const char* kPauseSettings = "PauseRoot/MainContent/MenuButtons/SettingsButton";\n',
                encoding="utf-8",
            )
            paths, sources = chk.load_settings_ui_screen_paths(root)
        self.assertEqual(len(paths), 2)
        self.assertIn("PauseRoot/MainContent/MenuButtons/TrickListButton", paths)
        self.assertEqual(sources, ["src/settings_ui/include/dg/settings_ui/settings_ui_screens.hpp"])
        self.assertTrue(chk.SETTINGS_ROW_PATH_RE.match("SettingsRoot/MainContent/SoundPage/Row_volume_master/Prev"))
        self.assertTrue(chk.SETTINGS_ROW_PATH_RE.match("SettingsRoot/MainContent/GeneralPage/Row_x/Toggle/Label"))
        self.assertFalse(chk.SETTINGS_ROW_PATH_RE.match("SettingsRoot/MainContent/SoundPage/Nope/Prev"))


def _fstr(text: str) -> bytes:
    raw = text.encode("latin-1") + b"\x00"
    return struct.pack("<i", len(raw)) + raw


def _type_tree(type_name: str, children=()) -> bytes:
    out = _fstr(type_name) + struct.pack("<i", len(children))
    for child in children:
        out += _type_tree(*child)
    return out


def _prop(name: str, type_name: str, payload: bytes, tag: int = 0, children=()) -> bytes:
    return (
        _fstr(name)
        + _type_tree(type_name, children)
        + struct.pack("<i", len(payload))
        + bytes([tag])
        + payload
    )


def _gvas_document(class_name: str, props: list[bytes], schema: dict) -> bytes:
    header = schema["gvas_header"]
    defaults = header["writer_defaults"]
    out = bytearray(b"GVAS")
    out += struct.pack(
        "<iii", defaults["file_version"], defaults["ue4_version"], defaults["ue5_version"]
    )
    out += struct.pack(
        "<HHH",
        defaults["engine_major"],
        defaults["engine_minor"],
        defaults["engine_patch"],
    )
    out += struct.pack("<I", defaults["engine_changelist"])
    out += _fstr("++UE5+Release-5.8")
    out += struct.pack("<i", defaults["custom_version_format"])
    custom = header["custom_versions"]
    out += struct.pack("<i", len(custom))
    for entry in custom:
        out += bytes.fromhex(entry["guid"])
        out += struct.pack("<i", entry["version"])
    out += _fstr(class_name)
    out += b"\x00"
    for prop in props:
        out += prop
    out += _fstr("None")
    out += b"\x00\x00\x00\x00"
    return bytes(out)


def _gamedata_bytes(schema: dict, coins: int = 50, reverse_order: bool = False) -> bytes:
    props = [
        _prop("SaveDataVersion", "IntProperty", struct.pack("<i", 3)),
        _prop(
            "UnlockedDrinkIDs",
            "ArrayProperty",
            struct.pack("<iii", 2, 10, 20),
            children=[("IntProperty", ())],
        ),
        _prop("Coins", "IntProperty", struct.pack("<i", coins)),
        _prop(
            "AcquiredSoulCounts",
            "MapProperty",
            struct.pack("<ii", 0, 1) + b"\x01\x02\x03",
            children=[("NameProperty", ()), ("IntProperty", ())],
        ),
        _prop(
            "SearchState",
            "StructProperty",
            b"\x00\x00\x00\x00",
            children=[("BCS_SearchSaveState", (("/Script/Bacchus", ()),))],
        ),
    ]
    if reverse_order:
        props = list(reversed(props))
    return _gvas_document(chk.GAME_DATA_CLASS, props, schema)


def _system_bytes(schema: dict, culture: str = "en-US") -> bytes:
    props = [
        _prop("SaveDataVersion", "IntProperty", struct.pack("<i", 3)),
        _prop("CultureName", "StrProperty", _fstr(culture)),
    ]
    return _gvas_document(chk.SYSTEM_DATA_CLASS, props, schema)


def _ini_bytes() -> bytes:
    values = [
        ("TextSpeedType", "EBCS_TextSpeedType_Normal"),
        ("SoundVolumeMaster", "100"),
        ("SoundVolumeBGM", "100"),
        ("SoundVolumeSE", "100"),
        ("SoundVolumeVoice", "100"),
        ("LookSensitivityMouse", "3"),
        ("LookSensitivityGamepad", "3"),
        ("bSpecialScreenEffect", "True"),
        ("SearchFieldOfView", "80"),
        ("SearchMoveSpeedPercent", "100"),
        ("bInvertLookYMouse", "False"),
        ("bInvertLookYGamepad", "False"),
        ("MoveKeyPreset", "WASD"),
        ("BorderlessRenderResolution", "(X=0,Y=0)"),
        ("bBacchusDefaultsApplied", "True"),
        ("bMoveKeyPresetInitialized", "True"),
    ]
    lines = [chk.INI_SECTION_LINE] + [f"{k}={v}" for k, v in values]
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


class SaveLoadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads(
            (REPO_ROOT / "analysis/gameplay/save_format_recovered.json").read_text(encoding="utf-8")
        )
        cls.system_fixture = (REPO_ROOT / chk.GVAS_SYSTEM_FIXTURE).read_bytes()

    def _write(self, run_dir: Path, gamedata: bytes, system: bytes, ini: bytes):
        root = run_dir / "save_state"
        root.mkdir(parents=True, exist_ok=True)
        files = {
            "GameData": root / "GameData.sav",
            "SystemData": root / "SystemData.sav",
            "settings": root / "GameUserSettings.ini",
        }
        payloads = {"GameData": gamedata, "SystemData": system, "settings": ini}
        out = {}
        for slot, path in files.items():
            path.write_bytes(payloads[slot])
            out[slot] = (_sha(payloads[slot]), len(payloads[slot]))
        return out

    def _records(self, stats, fields=True, verified=True, counters=True):
        body = []
        for i, slot in enumerate(("GameData", "SystemData", "settings")):
            sha, size = stats[slot]
            use_sha = sha if fields else "0" * 64
            body.append({"type": "save", "tick": 10 + i, "slot": slot, "action": "save",
                         "sha256": use_sha, "size": size})
            body.append({"type": "save", "tick": 30 + i, "slot": slot, "action": "load",
                         "sha256": use_sha, "size": size})
        if verified:
            body.append({
                "type": "event", "tick": 100, "name": "save_load_verified",
                "data": {
                    "format": "GVAS+INI",
                    "profile_equal": True,
                    "system_equal": True,
                    "settings_equal": True,
                    "save_data_version": 3,
                    "coins": 50,
                    "game_level": 1,
                    "player_level": 1,
                    "unlocked_drinks": 2,
                    "acquired_souls": 1,
                    "has_acquired_rabbit_memo": False,
                    "culture_name": "en-US",
                    "sound_volume_master": 100,
                },
            })
        summary_counters = {}
        if counters:
            names = {
                "GameData": "save_profile",
                "SystemData": "save_system",
                "settings": "save_settings",
            }
            for slot, prefix in names.items():
                if slot in stats:
                    summary_counters[f"{prefix}_sha256"] = stats[slot][0]
                    summary_counters[f"{prefix}_bytes"] = stats[slot][1]
        return [_header(), *body, _summary(**summary_counters)]

    def test_recovered_gvas_ini_pass_without_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            stats = self._write(
                run_dir,
                _gamedata_bytes(self.schema),
                self.system_fixture,
                _ini_bytes(),
            )
            res = chk.check_save_load(self._records(stats), run_dir, REPO_ROOT)
        self.assertTrue(res["pass"], res["errors"])
        self.assertTrue(res["recovered_gvas_format"])
        self.assertIsNone(res["gap"])
        self.assertTrue(res["files"]["GameData"]["gvas_ok"])
        self.assertEqual(res["files"]["GameData"]["class_name"], chk.GAME_DATA_CLASS)
        self.assertEqual(res["files"]["GameData"]["properties"],
                         ["SaveDataVersion", "UnlockedDrinkIDs", "Coins",
                          "AcquiredSoulCounts", "SearchState"])
        self.assertTrue(res["files"]["SystemData"]["gvas_ok"])
        self.assertTrue(res["system_data_matches_fixture"])
        self.assertTrue(res["files"]["settings"]["ini_ok"])
        self.assertEqual(res["recovered_fixture_magic"], "GVAS")

    def test_gvas_structure_tamper_and_property_order_fail(self):
        good = _gamedata_bytes(self.schema)
        bad_order = _gamedata_bytes(self.schema, reverse_order=True)
        bad_coins = _gamedata_bytes(self.schema, coins=49)
        bad_version = good[:4] + struct.pack("<i", 4) + good[8:]
        for label, data, needle in (
            ("order", bad_order, "property order"),
            ("coins", bad_coins, "Coins=49 != 50"),
            ("version", bad_version, "file_version=4"),
        ):
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                run_dir = Path(tmp) / "run"
                stats = self._write(run_dir, data, self.system_fixture, _ini_bytes())
                res = chk.check_save_load(self._records(stats), run_dir, REPO_ROOT)
                self.assertFalse(res["pass"])
                self.assertIn(needle, " ".join(res["errors"]))
                if label == "coins":
                    # Valid GVAS envelope/properties; only the decoded value is wrong.
                    self.assertIsNone(res["gap"])
                else:
                    self.assertIsNotNone(res["gap"])

    def test_truncated_gvas_parser_fails_cleanly(self):
        parsed = chk.parse_gvas(_gamedata_bytes(self.schema)[:40])
        self.assertFalse(parsed["ok"])
        self.assertTrue(parsed["errors"])
        res = chk.check_gvas_bytes(b"\x00" * 8, self.schema, chk.GAME_DATA_CLASS)
        self.assertFalse(res["ok"])
        self.assertTrue(res["errors"])

    def test_clean_room_dgrs_fails_and_records_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            root = run_dir / "save_state"
            legacy = root / "save/profile.sav"
            legacy.parent.mkdir(parents=True)
            legacy.write_bytes(b"DGRS legacy")
            stats = self._write(
                run_dir, b"DGRS" + b"p" * 48, b"DGRS" + b"s" * 48, b"DGRS" + b"i" * 48
            )
            res = chk.check_save_load(self._records(stats), run_dir, REPO_ROOT)
        self.assertFalse(res["pass"])
        self.assertFalse(res["recovered_gvas_format"])
        self.assertIsNotNone(res["gap"])
        self.assertIn("GVAS", res["gap"])
        joined = " ".join(res["errors"])
        self.assertIn("legacy clean-room DGRS file still written", joined)

    def test_system_data_must_match_recovered_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            other_system = _system_bytes(self.schema, culture="ja-JP")
            stats = self._write(
                run_dir, _gamedata_bytes(self.schema), other_system, _ini_bytes()
            )
            res = chk.check_save_load(self._records(stats), run_dir, REPO_ROOT)
        self.assertFalse(res["pass"])
        self.assertFalse(res["system_data_matches_fixture"])
        joined = " ".join(res["errors"])
        self.assertIn("CultureName='ja-JP' != 'en-US'", joined)
        self.assertIn("not byte-identical to recovered fixture", joined)

    def test_ini_validation_rules(self):
        good = _ini_bytes()
        self.assertTrue(chk.check_settings_ini(good)["ok"])
        bad_cases = {
            "lf": ("\n".join(good.decode("utf-8").splitlines()) + "\n").encode("utf-8"),
            "bom": b"\xef\xbb\xbf" + good,
            "missing_key": good.replace(b"bMoveKeyPresetInitialized=True\r\n", b""),
            "volume": good.replace(b"SoundVolumeMaster=100", b"SoundVolumeMaster=99"),
        }
        for name, data in bad_cases.items():
            with self.subTest(name=name):
                res = chk.check_settings_ini(data)
                self.assertFalse(res["ok"])
                self.assertTrue(res["errors"])

    def test_digest_mismatch_and_missing_verified_event_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            stats = self._write(
                run_dir, _gamedata_bytes(self.schema), self.system_fixture, _ini_bytes()
            )
            recs = self._records(stats, fields=False, verified=False)
            res = chk.check_save_load(recs, run_dir, REPO_ROOT)
        self.assertFalse(res["pass"])
        joined = " ".join(res["errors"])
        self.assertIn("save record digest/size != file", joined)
        self.assertIn("missing save_load_verified", joined)

    def test_verified_event_bad_format_and_values_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            stats = self._write(
                run_dir, _gamedata_bytes(self.schema), self.system_fixture, _ini_bytes()
            )
            recs = self._records(stats)
            event = next(r for r in recs if r.get("name") == "save_load_verified")
            event["data"]["format"] = "DGRS"
            event["data"]["coins"] = 0
            res = chk.check_save_load(recs, run_dir, REPO_ROOT)
        self.assertFalse(res["pass"])
        joined = " ".join(res["errors"])
        self.assertIn("format='DGRS' != 'GVAS+INI'", joined)
        self.assertIn("coins=0 != 50", joined)


class ScoringP86Tests(unittest.TestCase):
    def _records(self, **overrides):
        summary = dict(
            session_trace_hash="f142f4eacaa64e57",
            session_entries=559,
            result_status_rows=4,
            result_bound=37,
        )
        body = [
            {"type": "event", "tick": 2590, "name": "victory_coin",
             "detail": "base=0 coins=0 resolved=true unresolved="},
            {"type": "event", "tick": 2590, "name": "add_coin",
             "detail": "amount=0 coin=0->0"},
            {"type": "score", "tick": 2590, "target": "coins",
             "reason": "bust_bartender_victory_coin", "delta": 0, "value": 0},
            {"type": "score", "tick": 2631, "target": "xp.total", "delta": 0, "value": 0},
            {"type": "score", "tick": 2631, "target": "player.level", "delta": 0, "value": 1},
            {"type": "event", "tick": 2601, "name": "choice_dialog",
             "data": {"state": "GameOver"},
             "detail": "left=SYS_05BTN_END_000 right=SYS_05BTN_TTL_000 use_money=false retry_text_resolved=true"},
            {"type": "event", "tick": 2630, "name": "choice_dialog",
             "data": {"left_key": "SYS_05BTN_END_000", "right_key": "SYS_05BTN_TTL_000",
                      "use_money": False, "retry_text_resolved": True, "hide_retry_button": False},
             "detail": "WB_GameOver choice dialog bound onto WB_Choise"},
        ]
        if "victory_detail" in overrides:
            body[0]["detail"] = overrides["victory_detail"]
        if "coin_delta" in overrides:
            body[2]["delta"] = overrides["coin_delta"]
            body[2]["value"] = overrides["coin_delta"]
        if overrides.get("drop_result_dialog"):
            body = [r for r in body if not (r.get("name") == "choice_dialog" and "left_key" in (r.get("data") or {}))]
        summary.update({k: v for k, v in overrides.items() if k in summary})
        return [_header(), *body, _summary(**summary)]

    def test_post_p86_values_pass(self):
        res = chk.check_scoring_p86(self._records())
        self.assertTrue(res["pass"], res["errors"])
        self.assertEqual(res["scoring_state"], "post_p86")
        self.assertEqual(res["observed"]["result_status_rows"], 4)
        self.assertEqual(res["observed"]["result_bound"], 37)
        self.assertEqual(res["observed"]["session_trace_hash"], "f142f4eacaa64e57")
        self.assertEqual(res["observed"]["victory_coin_details"],
                         ["base=0 coins=0 resolved=true unresolved="])

    def test_pre_p86_values_reported_honestly(self):
        recs = self._records(
            victory_detail="base=100 coins=200 resolved=true unresolved=U08",
            coin_delta=200,
            session_trace_hash="18ab32864d7c9869",
            session_entries=559,
            result_status_rows=6,
            result_bound=47,
        )
        res = chk.check_scoring_p86(recs)
        self.assertFalse(res["pass"])
        self.assertEqual(res["scoring_state"], "pre_p86")
        joined = " ".join(res["errors"])
        self.assertIn("victory_coin detail", joined)
        self.assertIn("session_trace_hash", joined)
        self.assertIn("result_status_rows", joined)
        self.assertIn("result_bound", joined)

    def test_post_p86_mismatches_are_flagged(self):
        recs = self._records(
            victory_detail="base=0 coins=0 resolved=false unresolved=",
            coin_delta=50,
            session_trace_hash="0000000000000000",
            drop_result_dialog=True,
        )
        res = chk.check_scoring_p86(recs)
        self.assertFalse(res["pass"])
        self.assertEqual(res["scoring_state"], "post_p86_mismatch")
        joined = " ".join(res["errors"])
        self.assertIn("victory_coin detail", joined)
        self.assertIn("coin score delta/value=50/50", joined)
        self.assertIn("session_trace_hash='0000000000000000'", joined)
        self.assertIn("no result-stage choice_dialog event", joined)


class DocsConsistencyTests(unittest.TestCase):
    def _records(self):
        saves = [
            {"type": "save", "tick": 10, "slot": "GameData", "action": "save",
             "sha256": "1" * 64, "size": 5752},
            {"type": "save", "tick": 11, "slot": "SystemData", "action": "save",
             "sha256": "2" * 64, "size": 1869},
            {"type": "save", "tick": 12, "slot": "settings", "action": "save",
             "sha256": "3" * 64, "size": 464},
        ]
        return [_header(), *saves, _summary(result_status_rows=4)]

    def _doc(self, **extra):
        lines = [
            "# Parity Playthrough",
            "Status: host playthrough implemented with recovered GVAS/INI save.",
            "Total records: 5, body records: 3, final_tick 2674, final_screen load.",
            "Trace sha256: abcdef0123456789.",
            "Save artifacts: GameData.sav (5752 bytes, sha 11111111), "
            "SystemData.sav (1869 bytes, sha 22222222), "
            "GameUserSettings.ini (464 bytes, sha 33333333) under save_state/.",
            "ctest regex: records=5 body_records=3 final_screen=load.",
            "GVAS header and BCS_SaveGame/BCS_SystemSaveGame properties verified.",
        ]
        lines.extend(["filler line for size " + "x" * 80] * 25)
        if extra.get("stale"):
            lines.append("Current save stage uses DGRS save/profile.sav and "
                         "config/settings.sav via PersistenceService with trace sha "
                         "e5c546ee and records=730.")
        if extra.get("history"):
            lines.append(
                "The earlier clean-room DGRS save format (save/profile.sav, "
                "config/settings.sav) is no longer used; the stage now writes the "
                "recovered p73 GVAS/INI files. The old trace had records=730 and "
                "final_tick 2673."
            )
        return "\n".join(lines) + "\n"

    def _repo(self, root: Path, doc_text: str | None):
        if doc_text is not None:
            p = root / "docs" / "parity_playthrough.md"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(doc_text, encoding="utf-8")
        return root

    def test_current_doc_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._repo(Path(tmp), self._doc())
            res = chk.check_docs_consistency(
                self._records(), repo, "abcdef0123456789" + "0" * 48
            )
        self.assertTrue(res["pass"], res["errors"])
        self.assertEqual(res["missing"], [])
        self.assertEqual(res["stale_claims"], [])

    def test_stale_pre_gvas_doc_is_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._repo(Path(tmp), self._doc(stale=True))
            res = chk.check_docs_consistency(
                self._records(), repo, "abcdef0123456789" + "0" * 48
            )
        self.assertFalse(res["pass"])
        self.assertIn("DGRS", res["stale_claims"])
        self.assertIn("profile.sav", res["stale_claims"])
        self.assertIn("pre-GVAS trace sha e5c546ee", res["stale_claims"])
        self.assertIn("pre-GVAS record count 730", res["stale_claims"])

    def test_historical_negated_legacy_mentions_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._repo(Path(tmp), self._doc(history=True))
            res = chk.check_docs_consistency(
                self._records(), repo, "abcdef0123456789" + "0" * 48
            )
        self.assertTrue(res["pass"], res["errors"])
        self.assertEqual(res["stale_claims"], [])

    def test_missing_doc_and_missing_tokens_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._repo(Path(tmp), None)
            res = chk.check_docs_consistency(self._records(), repo, "f" * 64)
        self.assertFalse(res["pass"])
        self.assertIn("missing", res["errors"][0])
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._repo(Path(tmp), "short doc\n")
            res = chk.check_docs_consistency(self._records(), repo, None)
        self.assertFalse(res["pass"])
        self.assertTrue(any("too short" in e for e in res["errors"]))


class LinkageTests(unittest.TestCase):
    def _build(self, root: Path, libs, exe_bytes=b"no-symbol-here"):
        libs_txt = " ".join(f"lib/{x}" for x in libs)
        (root / "build.ninja").write_text(
            f"build bin/dg_playthrough.exe: CXX_EXECUTABLE_LINKER foo.obj | {libs_txt}\n"
            "  LINK_LIBRARIES = x\n"
            "build other: phony\n",
            encoding="utf-8",
        )
        exe = root / "dg_playthrough.exe"
        exe.write_bytes(exe_bytes)
        return exe

    def test_required_libs_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = self._build(root, chk.REQUIRED_LIBS)
            res = chk.check_linkage(root, exe)
        self.assertTrue(res["pass"], res["errors"])
        self.assertTrue(res["required_present"])
        self.assertTrue(res["forbidden_absent"])
        self.assertFalse(res["exe_contains_app_scene"])

    def test_missing_required_and_forbidden_lib_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            libs = list(chk.REQUIRED_LIBS[1:]) + ["libdg_runtime.a"]
            exe = self._build(root, libs)
            res = chk.check_linkage(root, exe)
        self.assertFalse(res["pass"])
        joined = " ".join(res["errors"])
        self.assertIn("required recovered library not linked", joined)
        self.assertIn("clean-room runtime library linked", joined)

    def test_app_scene_symbol_in_exe_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = self._build(root, chk.REQUIRED_LIBS, exe_bytes=b"xx app_scene yy")
            res = chk.check_linkage(root, exe)
        self.assertFalse(res["pass"])
        self.assertTrue(res["exe_contains_app_scene"])
        self.assertTrue(any("app_scene" in e for e in res["errors"]))


class CanonicalAndHelpersTests(unittest.TestCase):
    def test_canonical_matches_json_dumps(self):
        rec = {"type": "state", "tick": 1, "z": [1, 2], "a": "é"}
        self.assertEqual(
            chk.canonical(rec),
            json.dumps(rec, sort_keys=True, separators=(",", ":"), ensure_ascii=True),
        )

    def test_body_records_excludes_header_and_summary(self):
        recs = [_header(), {"type": "state"}, _summary()]
        self.assertEqual(chk.body_records(recs), [{"type": "state"}])

    def test_load_jsonl_and_load_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "t.jsonl"
            p.write_text('{"a":1}\n{"b":2}\n', encoding="utf-8")
            self.assertEqual(chk.load_jsonl(p), [{"a": 1}, {"b": 2}])
            j = Path(tmp) / "t.json"
            j.write_text('{"x": [1]}', encoding="utf-8")
            self.assertEqual(chk.load_json(j), {"x": [1]})


if __name__ == "__main__":
    unittest.main()
