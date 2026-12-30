#!/usr/bin/env python3
"""Tests for tools/parity/p20_agent8_validate.py (new files only, p20 helper agent-8).

Run from the repository root::

    python -m unittest tests.parity.test_p20_agent8_validate -v

The tests use only committed derived manifests (story_bundle.json,
audio_cue_manifest.json) plus synthetic trace/save fixtures built in a temp
directory; they never read the owner's working tree or original game files.
"""
from __future__ import annotations

import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.parity import p20_agent8_validate as v  # noqa: E402

REQUIRED_12_SCREENS = [
    "boot", "title", "menu", "bar_round", "gameplay", "search",
    "result", "save", "load", "settings", "pause", "video",
]


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _build_table(derived_scripts):
    scripts = {}
    for script in sorted(derived_scripts):
        entries = []
        for e in derived_scripts[script]:
            row = {
                "action": e["action"],
                "asset": e["asset"],
                "category": e["category"],
                "channel": e["channel"],
                "command": e["command"],
                "cue": e["cue"],
                "export_index": e["export_index"],
                "order": e["order"],
            }
            if e.get("loop") is not None:
                row["loop"] = e["loop"]
            if e["command"] == "PlaySE":
                row["volume"] = e["volume"]
            if e.get("name"):
                row["name"] = e["name"]
            entries.append(row)
        scripts[script] = entries
    counts = {
        "entries": sum(len(x) for x in scripts.values()),
        "play_bgm": sum(1 for x in scripts.values() for e in x if e["command"] == "PlayBGM"),
        "play_se": sum(1 for x in scripts.values() for e in x if e["command"] == "PlaySE"),
        "scripts": len(scripts),
    }
    return {"schema": "dgps4.p20-av-cue-table/1", "counts": counts, "scripts": scripts}


def build_fixture(tmp: Path, *, save_magic: bytes = b"GVAS") -> dict:
    """Build a synthetic but internally consistent p20 trace/save/table fixture."""
    derived = v.derive_direct_av(REPO_ROOT)
    scripts = derived["scripts"]
    expected_session_hash, _ = v._extract_expected_session_hash(REPO_ROOT)
    if expected_session_hash is None:
        expected_session_hash = "18ab32864d7c9869"
    status_rows = 6 if expected_session_hash == "18ab32864d7c9869" else 4

    out = tmp / "trace.jsonl"
    save_dir = tmp / "save_state"
    save_dir.mkdir(parents=True, exist_ok=True)
    gamedata_bytes = save_magic + b"\x03\x00\x00\x00gamedata-fixture"
    systemdata_bytes = save_magic + b"\x03\x00\x00\x00systemdata-fixture"
    settings_bytes = (
        b"[/Script/Bacchus.BCS_GameUserSettings]\r\n"
        b"SoundVolumeMaster=100\r\n"
        b"SoundVolumeBGM=100\r\n"
    )
    (save_dir / "GameData.sav").write_bytes(gamedata_bytes)
    (save_dir / "SystemData.sav").write_bytes(systemdata_bytes)
    (save_dir / "GameUserSettings.ini").write_bytes(settings_bytes)
    gamedata_sha, gamedata_size = _sha(gamedata_bytes), len(gamedata_bytes)
    systemdata_sha, systemdata_size = _sha(systemdata_bytes), len(systemdata_bytes)
    settings_sha, settings_size = _sha(settings_bytes), len(settings_bytes)

    table = _build_table(scripts)
    table_path = tmp / "p20_av_cue_table.json"
    table_path.write_text(json.dumps(table, sort_keys=True, indent=1) + "\n", encoding="utf-8")
    table_sha = _sha(table_path.read_bytes())

    header = {
        "type": "header",
        "schema": "dg-parity-trace-v1",
        "source": "port",
        "tick_rate": 60,
        "screens": list(REQUIRED_12_SCREENS),
        "capture_tool": "synthetic fixture for p20_agent8_validate tests",
    }

    body = []

    def state(tick, screen, raw, phase="replace", **extra):
        body.append({"type": "state", "tick": tick, "screen": screen, "raw": raw, "phase": phase, **extra})

    def event(tick, name, detail="", data=None):
        rec = {"type": "event", "tick": tick, "name": name, "detail": detail}
        if data is not None:
            rec["data"] = data
        body.append(rec)

    # saves lifecycle (system load at tick 0)
    body.append({"type": "save", "tick": 0, "action": "load", "slot": "system", "result": "ok"})
    state(9, "boot", "boot", "enter", stack_depth=1)
    state(20, "video", "video", "replace", stack_depth=1)
    body.append({"type": "save", "tick": 25, "action": "save", "slot": "system", "result": "ok"})
    state(30, "title", "title", "replace", stack_depth=1)
    state(40, "gameplay", "gameplay", "replace", stack_depth=1)
    state(50, "pause", "pause", "push", stack_depth=2)
    state(60, "settings", "settings", "push", stack_depth=3)
    state(70, "pause", "pause", "pop", stack_depth=2)
    state(80, "gameplay", "gameplay", "pop", stack_depth=1)
    state(90, "title", "title", "replace", stack_depth=1)
    state(100, "menu", "menu", "replace", stack_depth=1)

    # bar_round session window: MapEntry replace at 2570, enter states at 2571/2601,
    # script events with data.seq at the derived dispatch ticks.
    state(2570, "bar_round", "MapEntry", "replace", stack_depth=1)
    state(2571, "bar_round", "Start", "enter", stack_depth=1)
    state(2601, "bar_round", "GameOver", "enter", stack_depth=1)
    cue_scripts = [
        ("CS_EVENT_000_00", 2571),
        ("CS_EVENT_010_00", 2590),
        ("CS_Battle_Win", 2590),
        ("CS_Battle_Lose", 2596),
        ("CS_EVENT_020_00", 2601),
    ]
    seq = 0
    for script, tick in cue_scripts:
        seq += 1
        event(tick, "script", f"{script} async", {"seq": seq, "state": "MapEntry"})
        for e in scripts[script]:
            payload = v.expected_trace_audio_fields(e)
            body.append({"type": "audio", "tick": tick, **payload})
        seq += 1
        event(tick, "script_completed", script, {"seq": seq, "state": "MapEntry"})
    event(2590, "victory_coin", "base=0 coins=0 resolved=true unresolved=",
          {"seq": seq + 1, "state": "BustBartender"})
    event(2590, "add_coin", "amount=0 coin=0->0",
          {"seq": seq + 2, "state": "BustBartender"})
    body.append({
        "type": "score", "tick": 2590, "target": "coins",
        "reason": "bust_bartender_victory_coin", "delta": 0, "value": 0,
    })
    state(2610, "search", "search", "replace", stack_depth=1)
    body.append({
        "type": "score", "tick": 2611, "target": "coins", "reason": "rabbit_reward",
        "delta": 50, "value": 50,
    })
    event(
        2612, "search_log_summary", "synthetic search log digest",
        {
            "coins": 50, "events": 8, "hash": "6851bd110e522968",
            "rabbit_coin_awarded": 50, "soul_acquisitions": 1, "remaining_search_count": 3,
        },
    )
    state(2630, "result", "result", "replace", stack_depth=1)
    state(2650, "save", "save_profile", "replace", stack_depth=1)
    body.append({
        "type": "save", "tick": 2651, "action": "save", "slot": "GameData",
        "result": "ok", "sha256": gamedata_sha, "size": gamedata_size,
    })
    body.append({
        "type": "save", "tick": 2652, "action": "save", "slot": "SystemData",
        "result": "ok", "sha256": systemdata_sha, "size": systemdata_size,
    })
    body.append({
        "type": "save", "tick": 2653, "action": "save", "slot": "settings",
        "result": "ok", "sha256": settings_sha, "size": settings_size,
    })
    state(2670, "load", "load_profile", "replace", stack_depth=1)
    body.append({
        "type": "save", "tick": 2671, "action": "load", "slot": "GameData",
        "result": "ok", "sha256": gamedata_sha, "size": gamedata_size,
    })
    body.append({
        "type": "save", "tick": 2672, "action": "load", "slot": "SystemData",
        "result": "ok", "sha256": systemdata_sha, "size": systemdata_size,
    })
    body.append({
        "type": "save", "tick": 2673, "action": "load", "slot": "settings",
        "result": "ok", "sha256": settings_sha, "size": settings_size,
    })
    event(
        2674,
        "save_load_verified",
        "synthetic save/load round-trip",
        {
            "format": "GVAS+INI",
            "profile_equal": True,
            "system_equal": True,
            "settings_equal": True,
            "save_data_version": 3,
            "coins": 50,
            "unlocked_drinks": 2,
            "acquired_souls": 1,
            "player_level": 1,
            "game_level": 1,
            "sound_volume_master": 100,
        },
    )

    # stable sort by tick keeps same-tick insertion order
    body.sort(key=lambda r: r["tick"])

    # derive summary counters from the same definitions documented in the validator
    seq_events = [r for r in body if r.get("type") == "event" and isinstance(r.get("data"), dict) and isinstance(r["data"].get("seq"), int)]
    enter_states = [r for r in body if r.get("type") == "state" and r.get("screen") == "bar_round" and r.get("phase") == "enter"]
    bar_states = [r for r in body if r.get("type") == "state" and r.get("screen") == "bar_round"]
    session_window = seq_events + enter_states
    tmin = min(r["tick"] for r in session_window)
    tmax = max(r["tick"] for r in session_window)
    prefix = [r for r in body if r["tick"] < 10]
    audio = [r for r in body if r.get("type") == "audio"]
    counters = {
        "records": len(body) + 2,
        "body_records": len(body),
        "final_tick": max(r["tick"] for r in body),
        "script_dispatches": sum(1 for r in body if r.get("type") == "event" and r.get("name") == "script"),
        "audio_cue_records": len(audio),
        "audio_cue_bgm": sum(1 for r in audio if r.get("action") == "play"),
        "audio_cue_one_shot": sum(1 for r in audio if r.get("action") == "one_shot"),
        "audio_cue_scripts": 5,
        "save_profile_bytes": gamedata_size,
        "save_system_bytes": systemdata_size,
        "save_settings_bytes": settings_size,
        "save_profile_sha256": gamedata_sha,
        "save_system_sha256": systemdata_sha,
        "save_settings_sha256": settings_sha,
        "session_entries": len(seq_events) + len(enter_states),
        "session_ticks": tmax - tmin + 1,
        "session_states": len({r["raw"] for r in bar_states}),
        "session_score_records": sum(1 for r in body if r.get("type") == "score" and tmin <= r["tick"] <= tmax),
        "boot_harness_ticks": 10,
        "boot_harness_records": len(prefix),
        "search_coins": 50,
        "search_events": 8,
        "search_rabbit_coin": 50,
        "search_log_hash": "6851bd110e522968",
        "search_log_hash_low32": int("6851bd110e522968", 16) & 0xFFFFFFFF,
        "session_trace_hash": expected_session_hash,
        "result_status_rows": status_rows,
        "av_cue_table_sha256": table_sha,
        "menu_bound": 27,
        "result_bound": 37,
    }
    summary = {
        "type": "summary",
        "tick": counters["final_tick"],
        "result": "ok",
        "final_screen": "load",
        "counters": counters,
    }
    records = [header] + body + [summary]
    trace_bytes = ("\n".join(json.dumps(r, sort_keys=True) for r in records) + "\n").encode("utf-8")
    out.write_bytes(trace_bytes)
    trace_sha = _sha(trace_bytes)
    omitted_string_counters = {
        "session_trace_hash",
        "search_log_hash",
        "av_cue_table_sha256",
        "save_profile_sha256",
        "save_system_sha256",
        "save_settings_sha256",
    }
    standalone = {
        "records": counters["records"],
        "body_records": counters["body_records"],
        "final_tick": counters["final_tick"],
        "final_screen": "load",
        "ok": True,
        "screens": list(REQUIRED_12_SCREENS),
        "sha256": trace_sha,
        "counters": {k: val for k, val in counters.items()
                     if k not in omitted_string_counters},
    }
    summary_path = tmp / "summary.json"
    summary_path.write_text(json.dumps(standalone, sort_keys=True) + "\n", encoding="utf-8")
    return {
        "trace": out,
        "summary": summary_path,
        "save_dir": save_dir,
        "table": table_path,
        "records": records,
        "trace_sha": trace_sha,
        "standalone": standalone,
        "gamedata_sha": gamedata_sha,
        "systemdata_sha": systemdata_sha,
        "settings_sha": settings_sha,
    }


def _run(fx: dict, **kwargs) -> dict:
    return v.validate(
        fx["trace"],
        repo_root=REPO_ROOT,
        summary_path=kwargs.pop("summary_path", fx["summary"]),
        save_dir=kwargs.pop("save_dir", fx["save_dir"]),
        av_table=kwargs.pop("av_table", fx["table"]),
        **kwargs,
    )


def _failed_ids(report: dict) -> set:
    return {c["id"] for c in report["failures"]}


class TestIndependentDerivation(unittest.TestCase):
    def test_story_bundle_direct_command_counts(self):
        derived = v.derive_direct_av(REPO_ROOT)
        c = derived["counts"]
        self.assertEqual(c["assets_checked"], 126)
        self.assertEqual(c["root_order_match"], 126)
        self.assertEqual(c["root_order_mismatch"], [])
        self.assertEqual(c["scripts_with_direct_cues"], 50)
        self.assertEqual(c["direct_entries"], 109)
        self.assertEqual(c["play_bgm"], 27)
        self.assertEqual(c["play_se"], 82)
        self.assertEqual(c["unknown_assets"], [])

    def test_five_dispatched_scripts_have_exact_14_direct_cues(self):
        derived = v.derive_direct_av(REPO_ROOT)
        scripts = derived["scripts"]
        expected = {
            "CS_EVENT_000_00": [
                ("bgm/bgm010", "bgm", "play", True, None),
                ("se/ArtNext", "se", "one_shot", False, 1.0),
                ("bgm/bgm070", "bgm", "play", True, None),
                ("se/CloseBarDoor", "se", "one_shot", False, 1.0),
                ("se/ArtNext", "se", "one_shot", False, 1.0),
                ("se/JustLocked", "se", "one_shot", False, 1.0),
            ],
            "CS_EVENT_010_00": [
                ("me/me002", "me", "one_shot", False, 1.0),
                ("bgm/bgm130", "bgm", "play", True, None),
            ],
            "CS_Battle_Win": [
                ("bgm/bgm130", "bgm", "play", True, None),
            ],
            "CS_Battle_Lose": [
                ("me/me004", "me", "one_shot", False, 1.0),
                ("se/Blackout", "se", "one_shot", False, 1.0),
            ],
            "CS_EVENT_020_00": [
                ("me/me004", "me", "one_shot", False, 1.0),
                ("se/Playerlimit", "se", "one_shot", False, 1.0),
                ("bgm/bgm200", "bgm", "play", True, None),
            ],
        }
        for script, rows in expected.items():
            got = [
                (e["cue"], e["channel"], e["action"], e["loop"], e.get("volume"))
                for e in scripts[script]
            ]
            self.assertEqual(got, rows, script)
        total = sum(len(scripts[s]) for s in expected)
        self.assertEqual(total, 14)

    def test_bgm_soundcue_resolves_via_cue_manifest(self):
        # CS_EVENT_END10_00 #30 PlayBGM points at the SoundCue asset
        # /Game/Bacchus/Audio/BGM/SC_bgm210_Once. It is not a wave asset
        # (manifest ``assets``); the recovered cue manifest ``cues`` entry
        # owns its identity/category/mode: SC_bgm210_Once, cat=bgm,
        # mode=once -> non-looping (src/audio cue_controller resolveLoop).
        derived = v.derive_direct_av(REPO_ROOT)
        entries = derived["scripts"]["CS_EVENT_END10_00"]
        sc = [e for e in entries if e["cue"] == "SC_bgm210_Once"]
        self.assertEqual(len(sc), 1)
        self.assertEqual(sc[0]["cue_kind"], "sound_cue")
        self.assertEqual(sc[0]["cue_mode"], "once")
        self.assertEqual(sc[0]["category"], "bgm")
        self.assertEqual(sc[0]["channel"], "bgm")
        self.assertIs(sc[0]["loop"], False)
        self.assertFalse(sc[0].get("manifest_missing", False))
        self.assertFalse(any(e["cue"] == "bgm/SC_bgm210_Once" for e in entries))
        self.assertEqual(derived["counts"]["sound_cue_entries"], 1)
        res = derived["sound_cue_resolutions"]
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["script"], "CS_EVENT_END10_00")
        self.assertEqual(res[0]["export_index"], 30)
        self.assertEqual(res[0]["order"], 60)
        self.assertEqual(res[0]["variants"], ["bgm/bgm210"])

    def test_committed_runtime_table_matches_independent_derivation(self):
        derived = v.derive_direct_av(REPO_ROOT)
        derived_scripts = derived["scripts"]
        table_path = REPO_ROOT / "analysis" / "parity" / "p20_av_cue_table.json"
        table = json.loads(table_path.read_text(encoding="utf-8"))
        table_scripts = table["scripts"]
        self.assertEqual(table["counts"],
                         {"entries": 109, "play_bgm": 27, "play_se": 82, "scripts": 50})
        self.assertEqual(set(derived_scripts), set(table_scripts))
        matched = 0
        fields = ("action", "category", "channel", "command", "cue", "export_index", "loop", "order", "asset")
        for script in sorted(derived_scripts):
            de, te = derived_scripts[script], table_scripts[script]
            self.assertEqual(len(de), len(te), script)
            for a, b in zip(de, te):
                for k in fields:
                    if k == "loop" and a["command"] == "PlayBGM":
                        self.assertEqual(bool(b.get("loop", False)), bool(a.get("loop", False)),
                                         f"{script}[{a['order']}].loop")
                        continue
                    self.assertEqual(a.get(k), b.get(k), f"{script}[{a['order']}].{k}")
                if a["command"] == "PlaySE":
                    self.assertEqual(float(a.get("volume", 1.0)), float(b.get("volume", 1.0)))
                matched += 1
        self.assertEqual(matched, 109)
        sc_row = table_scripts["CS_EVENT_END10_00"][1]
        self.assertEqual((sc_row["order"], sc_row["cue"], sc_row["category"], sc_row["channel"]),
                         (60, "SC_bgm210_Once", "bgm", "bgm"))
        self.assertNotIn("loop", sc_row)

    def test_expected_session_hash_from_repo_test(self):
        h, src = v._extract_expected_session_hash(REPO_ROOT)
        self.assertIsNotNone(h, src)
        self.assertRegex(h, r"^[0-9a-f]{16}$")


class TestValidator(unittest.TestCase):
    def test_positive_fixture_passes_all_checks(self):
        with tempfile.TemporaryDirectory() as td:
            fx = build_fixture(Path(td))
            rep = _run(fx, second_trace=fx["trace"])
            self.assertEqual(rep["result"], "PASS", rep["failures"])
            self.assertEqual(rep["failures"], [])
            self.assertEqual(rep["counts"]["failed"], 0)
            self.assertTrue(rep["determinism"]["byte_identical"])
            self.assertEqual(rep["trace"]["sha256"], fx["trace_sha"])
            ids = {c["id"] for c in rep["checks"] if c["status"] == "pass"}
            for required in (
                "audio.sequence_matches_p13_derivation",
                "audio.dispatch_windows",
                "audio.manifest_cues",
                "audio.bgm_loop_semantics",
                "av.table_dispatched_scripts",
                "av.table_full_crosscheck",
                "summary.scoring_profile",
                "save.roundtrip_GameData",
                "save.roundtrip_SystemData",
                "save.roundtrip_settings",
                "save.file_GameData",
                "save.file_SystemData",
                "save.file_settings",
                "save.container_GameData",
                "save.container_SystemData",
                "save.container_settings",
                "save.verified_event",
                "summary.counter_audio_cue_records",
                "summary.counter_session_entries",
                "summary.session_trace_hash",
                "summary.standalone_consistency",
            ):
                self.assertIn(required, ids)
            self.assertEqual(len(rep["audio"]["actual_sequence"]), 14)
            self.assertEqual(len(rep["audio"]["expected_sequence"]), 14)
            expected_hash, _ = v._extract_expected_session_hash(REPO_ROOT)
            warn_ids = {w["id"] for w in rep["warnings"]}
            if expected_hash == "18ab32864d7c9869":
                self.assertIn("summary.p86_merge_status", warn_ids)
            else:
                self.assertNotIn("summary.p86_merge_status", warn_ids)

    def test_audio_cue_mutation_detected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = build_fixture(Path(td))
            recs = copy.deepcopy(fx["records"])
            for r in recs:
                if r.get("type") == "audio" and r.get("cue") == "se/JustLocked":
                    r["cue"] = "se/JustLock"
                    break
            fx["trace"].write_text("\n".join(json.dumps(r, sort_keys=True) for r in recs) + "\n", encoding="utf-8")
            rep = _run(fx)
            self.assertEqual(rep["result"], "FAIL")
            self.assertTrue({"audio.sequence_matches_p13_derivation", "audio.dispatch_windows", "audio.manifest_cues"} & _failed_ids(rep))

    def test_audio_order_mutation_detected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = build_fixture(Path(td))
            recs = copy.deepcopy(fx["records"])
            idxs = [i for i, r in enumerate(recs) if r.get("type") == "audio" and r.get("tick") == 2571]
            recs[idxs[0]], recs[idxs[1]] = recs[idxs[1]], recs[idxs[0]]
            fx["trace"].write_text("\n".join(json.dumps(r, sort_keys=True) for r in recs) + "\n", encoding="utf-8")
            rep = _run(fx)
            self.assertEqual(rep["result"], "FAIL")
            self.assertIn("audio.sequence_matches_p13_derivation", _failed_ids(rep))

    def test_audio_tick_mutation_detected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = build_fixture(Path(td))
            recs = copy.deepcopy(fx["records"])
            for r in recs:
                if r.get("type") == "audio" and r.get("cue") == "bgm/bgm200":
                    r["tick"] = 2602
                    break
            body = sorted(recs[1:-1], key=lambda r: r["tick"])
            recs = [recs[0]] + body + [recs[-1]]
            fx["trace"].write_text("\n".join(json.dumps(r, sort_keys=True) for r in recs) + "\n", encoding="utf-8")
            rep = _run(fx)
            self.assertEqual(rep["result"], "FAIL")
            self.assertIn("audio.sequence_matches_p13_derivation", _failed_ids(rep))

    def test_audio_volume_mutation_detected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = build_fixture(Path(td))
            recs = copy.deepcopy(fx["records"])
            for r in recs:
                if r.get("type") == "audio" and r.get("cue") == "se/ArtNext":
                    r["volume"] = 0.5
                    break
            fx["trace"].write_text("\n".join(json.dumps(r, sort_keys=True) for r in recs) + "\n", encoding="utf-8")
            rep = _run(fx)
            self.assertEqual(rep["result"], "FAIL")
            self.assertIn("audio.sequence_matches_p13_derivation", _failed_ids(rep))

    def test_save_digest_and_file_tamper_detected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = build_fixture(Path(td))
            recs = copy.deepcopy(fx["records"])
            for r in recs:
                if r.get("type") == "save" and r.get("action") == "load" and r.get("slot") == "GameData":
                    r["sha256"] = "0" * 64
            fx["trace"].write_text("\n".join(json.dumps(r, sort_keys=True) for r in recs) + "\n", encoding="utf-8")
            rep = _run(fx)
            self.assertEqual(rep["result"], "FAIL")
            self.assertIn("save.roundtrip_GameData", _failed_ids(rep))

        with tempfile.TemporaryDirectory() as td:
            fx = build_fixture(Path(td))
            p = fx["save_dir"] / "GameData.sav"
            p.write_bytes(p.read_bytes() + b"tamper")
            rep = _run(fx)
            self.assertEqual(rep["result"], "FAIL")
            self.assertTrue({"save.file_GameData", "save.roundtrip_GameData"} & _failed_ids(rep))

    def test_gvas_and_ini_containers_pass(self):
        with tempfile.TemporaryDirectory() as td:
            fx = build_fixture(Path(td))
            rep = _run(fx)
            self.assertEqual(rep["result"], "PASS", rep["failures"])
            warn_ids = {w["id"] for w in rep["warnings"]}
            self.assertFalse(any(w.startswith("save.container_") for w in warn_ids))
            files = rep["save_load"]["files"]
            self.assertEqual(files["GameData"]["magic"], "GVAS")
            self.assertEqual(files["SystemData"]["magic"], "GVAS")
            self.assertEqual(files["settings"]["sha256"], fx["settings_sha"])

    def test_non_gvas_container_fails(self):
        with tempfile.TemporaryDirectory() as td:
            fx = build_fixture(Path(td), save_magic=b"DGRS")
            rep = _run(fx)
            self.assertEqual(rep["result"], "FAIL")
            self.assertIn("save.container_GameData", _failed_ids(rep))
            self.assertIn("save.container_SystemData", _failed_ids(rep))

    def test_determinism_mismatch_detected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = build_fixture(Path(td))
            second = Path(td) / "second.jsonl"
            second.write_bytes(fx["trace"].read_bytes() + b" ")
            rep = _run(fx, second_trace=second)
            self.assertEqual(rep["result"], "FAIL")
            self.assertIn("determinism.byte_identical", _failed_ids(rep))

    def test_summary_counter_tamper_detected(self):
        with tempfile.TemporaryDirectory() as td:
            fx = build_fixture(Path(td))
            recs = copy.deepcopy(fx["records"])
            recs[-1]["counters"]["audio_cue_records"] = 15
            recs[-1]["counters"]["session_states"] = 4
            fx["trace"].write_text("\n".join(json.dumps(r, sort_keys=True) for r in recs) + "\n", encoding="utf-8")
            rep = _run(fx, summary_path=None)
            self.assertEqual(rep["result"], "FAIL")
            self.assertIn("summary.counter_audio_cue_records", _failed_ids(rep))
            self.assertIn("summary.counter_session_states", _failed_ids(rep))

    def test_standalone_summary_omitted_string_counter_warning_and_drift(self):
        with tempfile.TemporaryDirectory() as td:
            fx = build_fixture(Path(td))
            rep = _run(fx)
            self.assertEqual(rep["result"], "PASS")
            warn_ids = {w["id"] for w in rep["warnings"]}
            self.assertIn("summary.standalone_string_counters", warn_ids)
            standalone = copy.deepcopy(fx["standalone"])
            standalone["records"] = 999
            fx["summary"].write_text(json.dumps(standalone), encoding="utf-8")
            rep2 = _run(fx)
            self.assertEqual(rep2["result"], "FAIL")
            self.assertIn("summary.standalone_consistency", _failed_ids(rep2))

    def test_missing_runtime_table_fails(self):
        with tempfile.TemporaryDirectory() as td:
            fx = build_fixture(Path(td))
            fx["table"].unlink()
            # point summary at the removed table? validator without av_table uses repo path
            rep = v.validate(
                fx["trace"], repo_root=REPO_ROOT, summary_path=None,
                save_dir=fx["save_dir"], av_table=Path(td) / "absent.json",
            )
            self.assertEqual(rep["result"], "FAIL")
            self.assertIn("av.table_present", _failed_ids(rep))

    def test_post_p86_coin_semantics_mutation_detected(self):
        expected_hash, _ = v._extract_expected_session_hash(REPO_ROOT)
        if expected_hash == "18ab32864d7c9869":
            self.skipTest("repository tree carries the pre-p86 scenario pin")
        with tempfile.TemporaryDirectory() as td:
            fx = build_fixture(Path(td))
            recs = copy.deepcopy(fx["records"])
            for r in recs:
                if r.get("type") == "event" and r.get("name") == "victory_coin":
                    r["detail"] = "base=0 coins=100 resolved=true unresolved="
            fx["trace"].write_text("\n".join(json.dumps(r, sort_keys=True) for r in recs) + "\n", encoding="utf-8")
            rep = _run(fx)
            self.assertEqual(rep["result"], "FAIL")
            self.assertIn("summary.scoring_profile", _failed_ids(rep))

    def test_table_mutation_detected_for_dispatched_scripts(self):
        with tempfile.TemporaryDirectory() as td:
            fx = build_fixture(Path(td))
            table = json.loads(fx["table"].read_text(encoding="utf-8"))
            table["scripts"]["CS_EVENT_020_00"][2]["loop"] = False
            fx["table"].write_text(json.dumps(table, sort_keys=True, indent=1) + "\n", encoding="utf-8")
            rep = _run(fx)
            self.assertEqual(rep["result"], "FAIL")
            self.assertIn("av.table_dispatched_scripts", _failed_ids(rep))
            self.assertIn("av.table_sha256", _failed_ids(rep))


if __name__ == "__main__":
    unittest.main(verbosity=2)
