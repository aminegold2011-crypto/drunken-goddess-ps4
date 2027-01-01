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
import subprocess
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


class SaveLoadTests(unittest.TestCase):
    def _write(self, root: Path, magic: bytes):
        save_root = root / "save_state"
        save_root.mkdir(parents=True)
        gamedata = save_root / "GameData.sav"
        system = save_root / "SystemData.sav"
        settings = save_root / "GameUserSettings.ini"
        gd = magic + b"payload-gamedata"
        sy = magic + b"payload-systemdata"
        ini = b"[/Script/Bacchus.BCS_GameUserSettings]\nSoundVolumeMaster=100\n"
        gamedata.write_bytes(gd)
        system.write_bytes(sy)
        settings.write_bytes(ini)
        fixture = root / "src/save/tests/fixtures/bcs_savegame_default.sav"
        fixture.parent.mkdir(parents=True)
        fixture.write_bytes(b"GVAS" + b"fixture")
        return (
            ("GameData", _sha(gd), len(gd)),
            ("SystemData", _sha(sy), len(sy)),
            ("settings", _sha(ini), len(ini)),
        )

    def _records(self, *slots, fields=True):
        body = []
        for tick, (slot, sha, size) in enumerate(slots, start=1):
            body.append({"type": "save", "tick": tick * 10, "slot": slot, "action": "save",
                         "sha256": sha if fields else "0" * 64, "size": size})
            body.append({"type": "save", "tick": tick * 10 + 1, "slot": slot, "action": "load",
                         "sha256": sha if fields else "0" * 64, "size": size})
        body.append({"type": "event", "tick": 100, "name": "save_load_verified",
                     "data": {"profile_equal": True, "system_equal": True,
                              "settings_equal": True}})
        return [_header(), *body, _summary()]

    def test_gvas_files_pass_without_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            slots = self._write(root, b"GVAS")
            res = chk.check_save_load(self._records(*slots), root, root)
        self.assertTrue(res["pass"], res["errors"])
        self.assertTrue(res["recovered_gvas_format"])
        self.assertIsNone(res["gap"])
        self.assertEqual(res["recovered_fixture_magic"], "GVAS")
        self.assertEqual(sorted(res["files"]), ["GameData", "SystemData", "settings"])

    def test_clean_room_magic_passes_integrity_but_records_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            slots = self._write(root, b"DGRS")
            res = chk.check_save_load(self._records(*slots), root, root)
        self.assertTrue(res["pass"], res["errors"])
        self.assertFalse(res["recovered_gvas_format"])
        self.assertIn("DGRS", res["gap"])
        self.assertIn("GVAS", res["gap"])

    def test_digest_mismatch_and_missing_verified_event_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            slots = self._write(root, b"GVAS")
            recs = self._records(*slots, fields=False)
            recs = [r for r in recs if r.get("name") != "save_load_verified"]
            res = chk.check_save_load(recs, root, root)
        self.assertFalse(res["pass"])
        joined = " ".join(res["errors"])
        self.assertIn("save record digest/size != file", joined)
        self.assertIn("missing save_load_verified", joined)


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


class PortableEvidenceTests(unittest.TestCase):
    def test_sanitize_replaces_paths_and_normalizes_separators(self):
        tokens = sorted(
            [
                (r"C:\work\repo", "<repo>"),
                (r"C:\work", "<work>"),
                (r"C:\work\repo\build\bin\dg_playthrough.exe", "<playthrough_exe>"),
            ],
            key=lambda kv: len(kv[0]),
            reverse=True,
        )
        obj = {
            "repo": r"c:\WORK\repo",
            "runs": [
                {
                    "dir": r"C:\work\run1",
                    "stdout": "ok=1 trace=C:\\work\\run1\\trace.jsonl\n",
                    "exe": r"C:\work\repo\build\bin\dg_playthrough.exe",
                }
            ],
            "cmd": ["C:\\work\\repo\\build\\bin\\dg_playthrough.exe", "--repo-root", "C:\\work\\repo"],
            "n": 3,
        }
        out = chk.sanitize_evidence(obj, tokens)
        self.assertEqual(out["repo"], "<repo>")
        self.assertEqual(out["runs"][0]["dir"], "<work>/run1")
        self.assertEqual(out["runs"][0]["stdout"], "ok=1 trace=<work>/run1/trace.jsonl\n")
        self.assertEqual(out["runs"][0]["exe"], "<playthrough_exe>")
        self.assertEqual(out["cmd"][0], "<playthrough_exe>")
        self.assertEqual(out["cmd"][2], "<repo>")
        self.assertEqual(out["n"], 3)

    def test_find_host_path_leaks(self):
        clean = {"a": "<repo>/tools/x.py", "b": "ok=1 records=741", "c": "class=/Script/Bacchus.BCS_SaveGame"}
        self.assertEqual(chk.find_host_path_leaks(json.dumps(clean)), [])
        self.assertTrue(chk.find_host_path_leaks('"C:\\\\dgps4-a9\\\\work"'))
        self.assertTrue(chk.find_host_path_leaks("/home/agent/repo"))
        self.assertTrue(chk.find_host_path_leaks("/Users/rdp/work"))

    def test_finalize_evidence_is_path_free_and_sets_pass(self):
        evidence = {"checks": {"determinism": {"pass": True}}}
        ev = chk.finalize_evidence(evidence, [])
        self.assertTrue(ev["pass"])
        self.assertTrue(ev["checks"]["portable_evidence"]["pass"])
        self.assertTrue(ev["portability"]["path_free"])
        dirty = {"checks": {"x": {"pass": True, "p": r"C:\leak\path"}}}
        ev2 = chk.finalize_evidence(dirty, [])
        self.assertFalse(ev2["pass"])
        self.assertFalse(ev2["checks"]["portable_evidence"]["pass"])


class SourceStateTests(unittest.TestCase):
    def test_source_state_excludes_own_output_and_normalizes_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            git = ["git", "-C", tmp]
            subprocess.run(git + ["init", "-q"], check=True)
            subprocess.run(git + ["config", "user.email", "t@t"], check=True)
            subprocess.run(git + ["config", "user.name", "t"], check=True)
            (root / "a.txt").write_text("a\n", encoding="utf-8")
            (root / "out.json").write_text("{}\n", encoding="utf-8")
            subprocess.run(git + ["add", "."], check=True)
            subprocess.run(git + ["commit", "-q", "-m", "init"], check=True)
            (root / "a.txt").write_text("b\n", encoding="utf-8")
            (root / "out.json").write_text('{"x": 1}\n', encoding="utf-8")
            st = chk.source_state(root, ("out.json",))
        self.assertEqual(len(st["head"] or ""), 40)
        self.assertEqual(st["dirty"], [" M a.txt"])

    def test_exclude_paths_for_inside_and_outside_repo(self):
        class A:
            pass
        args = A()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "analysis").mkdir()
            args.out = str(root / "analysis" / "x.json")
            self.assertEqual(chk.exclude_paths_for(args, root), ("analysis/x.json",))
            args.out = str(root.parent / "elsewhere.json")
            self.assertEqual(chk.exclude_paths_for(args, root), ())
            args.out = None
            self.assertEqual(chk.exclude_paths_for(args, root), ())


class SaveCodecTests(unittest.TestCase):
    def _fixture_save_dir(self, root: Path):
        fixtures = REPO_ROOT / "src" / "save" / "tests" / "fixtures"
        save_root = root / "save_state"
        save_root.mkdir(parents=True, exist_ok=True)
        (save_root / "GameData.sav").write_bytes(
            (fixtures / "bcs_savegame_default.sav").read_bytes()
        )
        (save_root / "SystemData.sav").write_bytes(
            (fixtures / "bcs_system_default.sav").read_bytes()
        )
        (save_root / "GameUserSettings.ini").write_bytes(
            (fixtures / "game_user_settings.ini").read_bytes()
        )
        g = json.loads(
            chk.run_cmd(
                [sys.executable, str(REPO_ROOT / "tools" / "gameplay" / "bcs_save_codec.py"),
                 "validate", str(save_root / "GameData.sav")],
                cwd=REPO_ROOT,
            )["stdout"]
        )["values"]
        sys_values = json.loads(
            chk.run_cmd(
                [sys.executable, str(REPO_ROOT / "tools" / "gameplay" / "bcs_save_codec.py"),
                 "validate", str(save_root / "SystemData.sav")],
                cwd=REPO_ROOT,
            )["stdout"]
        )["values"]
        expected = {
            "save_data_version": g["SaveDataVersion"],
            "coins": g["Coins"],
            "game_level": g["GameLevel"],
            "player_level": g["PlayerLevel"],
            "unlocked_drinks": len(g["UnlockedDrinkIDs"]),
            "acquired_souls": len(g["AcquiredSoulCounts"]),
            "has_acquired_rabbit_memo": g["bHasAcquiredRabbitMemo"],
            "culture_name": sys_values["CultureName"],
            "sound_volume_master": 80,
        }
        records = [
            _header(),
            {"type": "event", "tick": 10, "name": "save_load_verified", "data": expected},
            _summary(),
        ]
        return save_root.parent, records, expected

    def test_codec_roundtrip_and_values_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, records, _ = self._fixture_save_dir(Path(tmp))
            res = chk.check_save_codec(root, records, REPO_ROOT)
        self.assertIs(res["pass"], True, res["errors"])
        self.assertEqual(res["files"]["GameData"]["coins"], 0)
        self.assertTrue(res["files"]["GameData"]["roundtrip_ok"])

    def test_codec_value_mismatch_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, records, expected = self._fixture_save_dir(Path(tmp))
            records[1]["data"]["coins"] = 999
            res = chk.check_save_codec(root, records, REPO_ROOT)
        self.assertFalse(res["pass"])
        self.assertTrue(any("Coins=" in e for e in res["errors"]))

    def test_missing_codec_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = chk.check_save_codec(Path(tmp), [], Path(tmp))
        self.assertIsNone(res["pass"])
        self.assertTrue(res["skipped"])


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
