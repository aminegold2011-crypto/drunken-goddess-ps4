#!/usr/bin/env python3
"""Tests for tools/parity/p20_agent21_reference_flow (stdlib unittest only).

Run from the repo root::

    python -X utf8 -m unittest tests.parity.test_p20_agent21_reference_flow -v

The suite needs a built host CMake tree (``dg_boot_harness_cli`` + static
libraries) and a C++20 compiler.  It looks for ``../build-p20`` next to the
repo, ``<repo>/build`` so the default layout works, or honours
``DG_P20_21_BUILD_DIR``.  If the build tree or the boot harness binary is not
available the integration tests are skipped with an explicit reason; the pure
schema/composition negative tests still run.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, List

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.parity import schema as parity_schema  # noqa: E402
from tools.parity.p20_agent21_reference_flow import run_reference_flow as rr  # noqa: E402


def _find_build_dir() -> Path | None:
    env = os.environ.get("DG_P20_21_BUILD_DIR")
    candidates = []
    if env:
        candidates.append(Path(env))
    candidates.append(REPO.parent / "build-p20")
    candidates.append(REPO / "build")
    for candidate in candidates:
        if (candidate / "bin").is_dir() and (candidate / "lib").is_dir():
            if rr.boot_harness_exe(candidate).is_file():
                return candidate.resolve()
    return None


class ReferenceFlowIntegrationTests(unittest.TestCase):
    maxDiff = None
    result: Dict[str, Any]
    records: List[Dict[str, Any]]
    work_dir: Path
    driver: Path
    build_dir: Path

    @classmethod
    def setUpClass(cls) -> None:
        build_dir = _find_build_dir()
        if build_dir is None:
            raise unittest.SkipTest(
                "host build tree (dg_boot_harness_cli + static libs) not found; "
                "set DG_P20_21_BUILD_DIR to run the integration tests"
            )
        cls.build_dir = build_dir
        cls.work_dir = Path(tempfile.mkdtemp(prefix="p20_21_test_"))
        try:
            suffix = ".exe" if os.name == "nt" else ""
            cls.driver = rr.build_driver(
                REPO, build_dir, cls.work_dir / f"reference_flow_driver{suffix}"
            )
            cls.result = rr.run_reference_flow(
                repo_root=REPO,
                build_dir=build_dir,
                work_dir=cls.work_dir / "pipeline",
                driver=cls.driver,
                seed=rr.SEED,
                runs=2,
            )
        except Exception:
            shutil.rmtree(cls.work_dir, ignore_errors=True)
            raise
        cls.records = cls.result["records"]

    @classmethod
    def tearDownClass(cls) -> None:
        work_dir = getattr(cls, "work_dir", None)
        if work_dir is not None:
            shutil.rmtree(work_dir, ignore_errors=True)

    # -- helpers -----------------------------------------------------------

    def body(self) -> List[Dict[str, Any]]:
        return self.records[1:-1]

    def events(self, name: str, **want: Any) -> List[Dict[str, Any]]:
        return rr._events(self.body(), name, **want)

    def one_event(self, name: str, **want: Any) -> Dict[str, Any]:
        found = self.events(name, **want)
        self.assertEqual(len(found), 1, f"event {name} {want}: {len(found)} matches")
        return found[0]["data"]

    # -- trace / schema / profile -----------------------------------------

    def test_schema_validation_and_canonical_bytes(self) -> None:
        records = self.records
        self.assertEqual(parity_schema.validate_trace(records), [])
        header = records[0]
        summary = records[-1]
        self.assertEqual(header["type"], "header")
        self.assertEqual(header["schema"], parity_schema.TRACE_SCHEMA)
        self.assertEqual(header["scenario"], rr.SCENARIO)
        self.assertEqual(header["source"], "port")
        self.assertEqual(header["tick_rate"], 60)
        self.assertEqual(summary["type"], "summary")
        self.assertEqual(summary["result"], "ok")
        self.assertEqual(summary["final_screen"], "title")
        text = parity_schema.canonical_trace_text(records)
        data = self.result["trace_bytes"]
        self.assertEqual(data, text.encode("utf-8"))
        self.assertNotIn(b"\r", data)
        self.assertTrue(data.endswith(b"\n"))
        self.assertEqual(hashlib.sha256(data).hexdigest(), self.result["trace_sha256"])
        self.assertEqual(self.result["record_counts"]["header"], 1)
        self.assertEqual(self.result["record_counts"]["summary"], 1)
        self.assertGreater(len(records), 700)

    def test_required_screens_and_cue_coverage(self) -> None:
        header = self.records[0]
        states = [r for r in self.body() if r["type"] == "state"]
        state_screens = {r["screen"] for r in states}
        for screen in rr.REQUIRED_SCREENS:
            self.assertIn(screen, header["screens"], screen)
            self.assertIn(screen, state_screens, screen)
        self.assertEqual(states[0]["screen"], "boot")
        self.assertEqual(states[0]["phase"], "enter")
        self.assertEqual(states[-1]["screen"], "title")
        self.assertEqual(states[-1]["phase"], "replace")
        self.assertEqual(states[-1].get("from"), "load")
        counts = self.result["metrics"]["body_type_counts"]
        for cue in rr.REQUIRED_CUE_TYPES:
            self.assertGreaterEqual(counts.get(cue, 0), 1, cue)

    def test_ticks_are_monotonic_and_offset_after_boot(self) -> None:
        body = self.body()
        ticks = [r["tick"] for r in body]
        self.assertEqual(ticks[0], 0)
        self.assertTrue(all(b >= a for a, b in zip(ticks, ticks[1:])))
        metrics = self.result["metrics"]
        offset = metrics["tick_offset"]
        self.assertEqual(offset, metrics["boot"]["last_tick"] + 1)
        self.assertEqual(offset, 2556)
        first_menu = [r for r in body if r["type"] == "state" and r["screen"] == "menu"]
        self.assertEqual(first_menu[0]["tick"], offset)
        self.assertEqual(self.records[-1]["tick"], metrics["driver"]["last_global_tick"])

    # -- deterministic fresh runs -----------------------------------------

    def test_two_fresh_runs_are_byte_identical(self) -> None:
        runs = self.result["runs"]
        self.assertEqual(len(runs), 2)
        self.assertTrue(self.result["deterministic"])
        self.assertEqual(runs[0]["sha256"], runs[1]["sha256"])
        self.assertEqual(runs[0]["sha256"], self.result["trace_sha256"])
        self.assertEqual(runs[0]["bytes"], runs[1]["bytes"])
        self.assertEqual(runs[0]["boot_trace_sha256"], runs[1]["boot_trace_sha256"])
        self.assertEqual(runs[0]["save_sha256"], runs[1]["save_sha256"])
        self.assertEqual(runs[0]["save_size"], runs[1]["save_size"])
        self.assertEqual(runs[0]["records"], runs[1]["records"])
        pipeline = self.work_dir / "pipeline"
        b1 = (pipeline / "run1" / "trace.jsonl").read_bytes()
        b2 = (pipeline / "run2" / "trace.jsonl").read_bytes()
        self.assertEqual(b1, b2)
        self.assertEqual(b1, self.result["trace_bytes"])

    # -- oracle & stage expectations --------------------------------------

    def test_oracle_passes_all_checks(self) -> None:
        checks = self.result["oracle_checks"]
        self.assertEqual(self.result["oracle_failures"], [])
        self.assertGreaterEqual(len(checks), 60)
        self.assertTrue(all(checks.values()), [k for k, v in checks.items() if not v])

    def test_menu_native_flow_actions(self) -> None:
        self.one_event(
            "menu.action.OpenLevel",
            level="/Game/Bacchus/Maps/Boot.Boot",
            options="From=Menu?",
            absolute=1,
        )
        self.one_event("menu.action.ExecuteConsoleCommand", command="quit")
        self.assertEqual(len(self.events("menu.action.ShowConfirmDialog", mode="Title")), 2)
        self.one_event("menu.action.ShowConfirmDialog", mode="Quit", text_key="SYS_05BTN_MNU_041")
        self.one_event("menu.action.PlayMenuCue", cue_key="Q")
        self.one_event("menu.action.PlayMenuCue", cue_key="C")
        self.one_event("menu.action.RequestClose", arg0=1, arg1=0)
        self.one_event("menu.action.RequestClose", arg0=0, arg1=0)
        self.one_event("menu.back_finished", started=1, closed=1, close_requested=1)
        # 2x ShowConfirmDialog(Title) + 1x ShowConfirmDialog(Quit),
        # 2x ScheduleDeferredConfirm, OpenLevel, PlayMenuCue Q/C,
        # CreateQuitTransitionWidget, RequestClose(1,0)/(0,0),
        # ExecuteConsoleCommand(quit), PlayExitAnimation = 13 actions.
        self.one_event("menu.back_finished", close_requested=1)
        self.assertEqual(self.result["metrics"]["driver_stage_events"]["menu_actions"], 13)

    def test_audio_cue_resolution_and_dispatch(self) -> None:
        self.one_event(
            "audio.cue_resolved",
            cue="CS_Menu_Exit",
            resolved_count=4,
            resolved_assets="me/me007,voice/SYS_EXIT_000,voice/SYS_EXIT_010,voice/SYS_EXIT_020",
            playback="lookup_only_cs_script_cue",
        )
        dispatched = self.one_event(
            "audio.cue_dispatched",
            cue="SC_MainGame_Board_Count_Down",
            status="Ok",
            ok=1,
            resolved_count=9,
            variant_index=5,
            provider_pcm="host_test_silence_1frame_no_converted_pcm_on_host",
        )
        self.assertTrue(dispatched["resolved_asset_id"].startswith("se/Baccuhs_NumberDown_"))
        audio = [r for r in self.body() if r["type"] == "audio"]
        self.assertEqual(len(audio), 1)
        self.assertEqual(audio[0]["action"], "play")
        self.assertEqual(audio[0]["cue"], "SC_MainGame_Board_Count_Down")
        self.assertEqual(audio[0]["channel"], "SFX")
        self.assertIs(audio[0]["loop"], False)

    def test_bar_round_and_search_stage_values(self) -> None:
        metrics = self.result["metrics"]
        self.assertEqual(
            metrics["bar_round"],
            {
                "entries": 598,
                "ticks": 153,
                "visited_states": 15,
                "trace_hash": "c187ff5fc44a2794",
            },
        )
        self.assertEqual(metrics["driver_stage_events"]["bar_round_steps"], 598)
        self.assertEqual(
            metrics["search"],
            {
                "events": 14,
                "event_log_hash": "ee348ba7ab83a6e8",
                "coins": 550,
                "rabbit_coin_awarded": 50,
            },
        )
        self.assertEqual(metrics["driver_stage_events"]["search_events"], 14)
        self.one_event(
            "search.soul_acquired",
            spot="WallMirror",
            soul="SOULS_SPECIAL_SILVER01",
            first_key_grant=1,
            key_items="KEY_SILVER",
        )
        self.one_event("search.rabbit_resolved", coin_awarded=50, coins_after=550, rabbit_spot_index=21)
        self.one_event("search.level_advance", ok=1, from_level=1, to_level=2, deny="None")
        self.one_event("search.progress", game_level=2, coins=550, wins_total=1, max_search_count=4)
        self.one_event("search.event_log", events=14, hash="ee348ba7ab83a6e8")
        rabbit_scores = [
            r for r in self.body()
            if r["type"] == "score" and r["target"] == "search.coins" and r.get("reason") == "resolve_rabbit"
        ]
        self.assertEqual(len(rabbit_scores), 1)
        self.assertEqual((rabbit_scores[0]["value"], rabbit_scores[0]["delta"]), (550, 50))

    def test_result_scoring_and_ui_text(self) -> None:
        self.one_event(
            "result.victory_reward",
            multiplier=3,
            alcohol_sum=30,
            base=90,
            overkill=0,
            pre_multiplier_reward=90,
            reward=90,
        )
        self.one_event(
            "result.drink_deck_bonus",
            sum_alcohol=19,
            special_count=2,
            same_alcohol_count=2,
            bonus=43,
        )
        self.one_event("result.overkill_predicate", overkill=0, overkill_margin=10)
        self.one_event("result.composed", reward=90, reward_text="+90", bonus=43, bonus_text="+ 43")
        ui = {
            r["widget"]: r
            for r in self.body()
            if r["type"] == "ui" and r["screen"] == "result"
        }
        self.assertEqual(ui["WB_Result/VictoryCoinReward"]["text"], "+90")
        self.assertEqual(ui["WB_Result/DrinkDeckBonus"]["text"], "+ 43")
        self.assertEqual(self.result["metrics"]["result"], {"victory_coin_reward": 90, "drink_deck_bonus": 43})

    def test_save_load_roundtrip_uses_real_slot_file(self) -> None:
        metrics = self.result["metrics"]
        slot_path = rr.locate_slot_file(self.work_dir / "pipeline" / "run1" / "save_root", 2)
        self.assertEqual(slot_path.name, "slot_2.sav")
        sha, size = rr.sha256_file(slot_path)
        self.assertEqual(sha, metrics["save_sha256"])
        self.assertEqual(size, metrics["save_size"])
        # p73 merged recovered GVAS BCS_SaveGame slot serializer (was 4250 B
        # DGRS payload before the p20/p73 merge).
        self.assertEqual(size, 3464)
        saves = [r for r in self.body() if r["type"] == "save" and r["action"] == "save" and r["slot"] == "2"]
        loads = [r for r in self.body() if r["type"] == "save" and r["action"] == "load" and r["slot"] == "2"]
        self.assertEqual(len(saves), 1)
        self.assertEqual(len(loads), 1)
        for record in (saves[0], loads[0]):
            self.assertEqual(record["result"], "ok")
            self.assertEqual(record["sha256"], sha)
            self.assertEqual(record["size"], size)
        # Local ticks +1 vs the previous 626/628 pins: the fix12 F1/F2 union
        # adds 8 bar_round step rows over the a57+a13+a60+a18 tree (589 -> 597
        # entries, 153 ticks; fix12c LP residual keeps the same row count to
        # a6ce4727d645f155) and the decoded second HideCoinUI occurrence in
        # CS_EVENT_010_00 completion (agent-44 r3) adds one script_command row
        # -> 598 entries / c187ff5fc44a2794, moving the slot 2 save/load ticks
        # by +1 (delta 627/629).
        self.assertEqual(saves[0]["tick"], metrics["tick_offset"] + 627)
        self.assertEqual(loads[0]["tick"], metrics["tick_offset"] + 629)
        self.one_event("save.slot_created", slot=2, coins=550, owned_key_items="KEY_SILVER")
        self.one_event("load.slot_verified", slot=2, usable=1, equal=1, coins=550)
        self.one_event("save.slot_created", slot=2, play_time_seconds=1234)
        system_loads = [r for r in self.body() if r["type"] == "save" and r["slot"] == "system" and r["action"] == "load"]
        system_saves = [r for r in self.body() if r["type"] == "save" and r["slot"] == "system" and r["action"] == "save"]
        self.assertEqual(len(system_loads), 1)
        self.assertEqual(len(system_saves), 1)
        self.assertEqual(system_loads[0]["sha256"], system_saves[0]["sha256"])
        self.assertEqual(system_loads[0]["size"], 172)

    def test_boot_video_logo_geometry(self) -> None:
        videos = [r for r in self.body() if r["type"] == "video"]
        self.assertEqual(len(videos), 2)
        self.assertEqual(videos[0]["action"], "play")
        self.assertEqual(videos[0]["asset"], "T_PRERENDER_OP_EN")
        self.assertEqual(videos[0]["duration_ticks"], 2433)
        self.assertIs(videos[0]["loop"], False)
        self.assertEqual(videos[1]["action"], "end")
        self.assertEqual(videos[1]["asset"], "T_PRERENDER_OP_EN")
        self.assertEqual(videos[1]["tick"] - videos[0]["tick"], 2433)

    # -- evidence json -----------------------------------------------------

    def test_evidence_json_is_small_deterministic_and_path_free(self) -> None:
        evidence = rr.build_evidence(self.result)
        self.assertEqual(evidence["schema"], rr.EVIDENCE_SCHEMA)
        self.assertEqual(evidence["oracle_all_passed"], True)
        self.assertEqual(evidence["oracle_check_count"], len(self.result["oracle_checks"]))
        self.assertEqual(evidence["trace"]["sha256"], self.result["trace_sha256"])
        self.assertEqual(evidence["trace"]["bytes"], self.result["trace_bytes_len"])
        self.assertEqual(evidence["trace"]["records"], len(self.records))
        self.assertEqual(evidence["trace"]["deterministic"], True)
        self.assertEqual(evidence["trace"]["screens"], self.records[0]["screens"])
        self.assertEqual(evidence["stages"]["save_sha256"], self.result["metrics"]["save_sha256"])
        text = json.dumps(evidence, indent=2, sort_keys=True, ensure_ascii=True)
        self.assertLess(len(text), 12000)
        self.assertNotIn(str(REPO), text)
        self.assertNotIn(str(REPO).replace("\\", "/"), text)
        self.assertNotIn("C:\\", text)
        self.assertNotIn("C:/", text)
        self.assertNotIn(str(self.work_dir), text)
        self.assertEqual(text, json.dumps(rr.build_evidence(self.result), indent=2, sort_keys=True, ensure_ascii=True))

    # -- CLI -----------------------------------------------------------------

    def test_cli_end_to_end_with_prebuilt_driver(self) -> None:
        out_dir = self.work_dir / "cli"
        out_dir.mkdir(parents=True, exist_ok=True)
        trace_path = out_dir / "trace.jsonl"
        evidence_path = out_dir / "evidence.json"
        script = REPO / "tools" / "parity" / "p20_agent21_reference_flow" / "run_reference_flow.py"
        cmd = [
            sys.executable,
            "-X",
            "utf8",
            str(script),
            "--repo-root",
            str(REPO),
            "--build-dir",
            str(self.build_dir),
            "--driver",
            str(self.driver),
            "--work-dir",
            str(out_dir / "work"),
            "--output",
            str(trace_path),
            "--evidence",
            str(evidence_path),
            "--runs",
            "1",
            "--quiet",
        ]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, timeout=600)
        self.assertEqual(
            proc.returncode,
            0,
            f"stdout={proc.stdout.decode('utf-8', 'replace')}\nstderr={proc.stderr.decode('utf-8', 'replace')}",
        )
        self.assertEqual(trace_path.read_bytes(), self.result["trace_bytes"])
        evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
        self.assertEqual(evidence["schema"], rr.EVIDENCE_SCHEMA)
        self.assertEqual(evidence["trace"]["sha256"], self.result["trace_sha256"])
        self.assertEqual(evidence["trace"]["records"], len(self.records))
        self.assertEqual(evidence["oracle_all_passed"], True)
        self.assertEqual(len(evidence["trace"]["runs"]), 1)
        self.assertEqual(evidence["trace"]["deterministic"], True)

    # -- negative tests -----------------------------------------------------

    def test_schema_rejects_mutated_traces(self) -> None:
        base = self.records
        self.assertEqual(parity_schema.validate_trace(base), [])

        missing_summary = base[:-1]
        self.assertTrue(parity_schema.validate_trace(missing_summary))

        missing_header = base[1:]
        self.assertTrue(parity_schema.validate_trace(missing_header))

        second_summary = base[:-1] + [copy.deepcopy(base[-1]), copy.deepcopy(base[-1])]
        self.assertTrue(parity_schema.validate_trace(second_summary))

        bad_record_type = copy.deepcopy(base)
        bad_record_type[1]["type"] = "bogus"
        self.assertTrue(parity_schema.validate_trace(bad_record_type))

        bad_save_sha = copy.deepcopy(base)
        for record in bad_save_sha[1:-1]:
            if record.get("type") == "save" and record.get("slot") == "2":
                record["sha256"] = "not-a-sha"
                break
        self.assertTrue(parity_schema.validate_trace(bad_save_sha))

        # Unknown screen value is rejected by the base schema; missing header
        # screen coverage is caught separately by the profile oracle.
        bad_screen2 = copy.deepcopy(base)
        for record in bad_screen2[1:-1]:
            if record.get("type") == "ui":
                record["screen"] = "nonsense"
                break
        self.assertTrue(parity_schema.validate_trace(bad_screen2))

        # Non-canonical text is rejected by the strict parser.
        text = parity_schema.canonical_trace_text(base).replace("\n", "\r\n")
        with self.assertRaises(parity_schema.TraceError):
            parity_schema.parse_trace_text(text, origin="crlf")
        with self.assertRaises(parity_schema.TraceError):
            parity_schema.parse_trace_text(parity_schema.canonical_trace_text(base).rstrip("\n"), origin="nonl")

    def test_oracle_rejects_mutated_semantics(self) -> None:
        metrics = self.result["metrics"]

        def run_oracle(records: List[Dict[str, Any]]):
            return rr.verify_oracle(records, metrics)

        # Wrong victory reward.
        mutated = copy.deepcopy(self.records)
        for record in mutated:
            if record.get("type") == "event" and record.get("name") == "result.victory_reward":
                record["data"]["reward"] = 91
                break
        checks, failures = run_oracle(mutated)
        self.assertFalse(checks["result.victory_reward"])
        self.assertTrue(any("result.victory_reward" in f for f in failures))

        # Load digest mismatch against the save record.
        mutated = copy.deepcopy(self.records)
        for record in mutated:
            if record.get("type") == "save" and record.get("action") == "load" and record.get("slot") == "2":
                record["sha256"] = "0" * 64
                break
        checks, failures = run_oracle(mutated)
        self.assertFalse(checks["save_load.digest_roundtrip"])
        self.assertTrue(any("save_load.digest_roundtrip" in f for f in failures))

        # Missing audio record fails cue coverage and audio records.
        mutated = [r for r in copy.deepcopy(self.records) if r.get("type") != "audio"]
        checks, failures = run_oracle(mutated)
        self.assertFalse(checks["cues.coverage"])
        self.assertFalse(checks["audio.trace_record"])

        # Header screens missing a required screen.
        mutated = copy.deepcopy(self.records)
        mutated[0]["screens"] = [s for s in mutated[0]["screens"] if s != "load"]
        checks, failures = run_oracle(mutated)
        self.assertFalse(checks["screens.header_coverage"])

        # Search event-log hash mismatch.
        mutated = copy.deepcopy(self.records)
        for record in mutated:
            if record.get("type") == "event" and record.get("name") == "search.event_log":
                record["data"]["hash"] = "ffffffffffffffff"
                break
        checks, failures = run_oracle(mutated)
        self.assertFalse(checks["search.event_log"])

        # Wrong save slot value in load record.
        mutated = copy.deepcopy(self.records)
        for record in mutated:
            if record.get("type") == "event" and record.get("name") == "load.slot_verified":
                record["data"]["equal"] = 0
                break
        checks, failures = run_oracle(mutated)
        self.assertFalse(checks["load.slot_verified"])

    def test_compose_rejects_inconsistent_inputs(self) -> None:
        work = self.work_dir / "negative"
        if work.exists():
            shutil.rmtree(work)
        work.mkdir(parents=True)
        boot_records, _, _ = rr.run_boot_harness(self.build_dir, REPO, work / "boot")
        save_root = work / "save_root"
        driver_records = rr.run_driver(self.driver, REPO, save_root, rr.SEED)
        slot_path = rr.locate_slot_file(save_root, 2)

        # Sanity: the unmodified pieces compose cleanly.
        records, _ = rr.compose_trace(boot_records, driver_records, slot_path, seed=rr.SEED)
        self.assertEqual(parity_schema.validate_trace(records), [])

        # Drop the driver load record -> rejected.
        without_load = [r for r in driver_records if not (r.get("type") == "save" and r.get("action") == "load")]
        with self.assertRaises(rr.ReferenceFlowError):
            rr.compose_trace(boot_records, without_load, slot_path, seed=rr.SEED)

        # Driver tick order violated -> rejected.
        reversed_driver = copy.deepcopy(driver_records)
        reversed_driver[1]["tick"] = 5  # next record still has tick 1
        with self.assertRaises(rr.ReferenceFlowError):
            rr.compose_trace(boot_records, reversed_driver, slot_path, seed=rr.SEED)

        # Boot trace without summary -> rejected.
        with self.assertRaises(rr.ReferenceFlowError):
            rr.compose_trace(boot_records[:-1], driver_records, slot_path, seed=rr.SEED)

        # Missing slot file -> rejected.
        with self.assertRaises(rr.ReferenceFlowError):
            rr.compose_trace(boot_records, driver_records, work / "missing.sav", seed=rr.SEED)

        # locate_slot_file without any save dir -> rejected.
        with self.assertRaises(rr.ReferenceFlowError):
            rr.locate_slot_file(work / "no-such-root", 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
