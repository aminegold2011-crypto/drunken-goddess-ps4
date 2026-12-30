#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deterministic trace tests for the p05 recovered bar-loop state machine.

Run from the repository root:

  python tests/gameplay/test_bar_state_machine.py -v
  python -m unittest discover -s tests/gameplay -p "test_bar_state_machine.py" -v

Offline and deterministic: reads only committed analysis JSON and the pure
standard-library simulator/validator under tools/gameplay/bar_state_machine/.
"""
from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOL_DIR = REPO_ROOT / "tools" / "gameplay" / "bar_state_machine"
for _p in (str(TOOL_DIR),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from bar_state_machine_model import (  # noqa: E402
    SCHEMA,
    RecoveredMachine,
    TWICEFAM_TRACE,
)
import validate_bar_state_machine as vbsm  # noqa: E402

RECOVERED_PATH = REPO_ROOT / "analysis" / "gameplay" / "bar_state_machine_recovered.json"
B16_PATH = REPO_ROOT / "analysis" / "gameplay" / "state_machine.json"
SCRIPTS_PATH = REPO_ROOT / "analysis" / "gameplay" / "event_scripts_decoded.json"


def load_json(path: Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


RECOVERED = load_json(RECOVERED_PATH)
B16 = load_json(B16_PATH)
MACHINE = RecoveredMachine(RECOVERED)
REC_BY_ID = {t["id"]: t for t in RECOVERED["transitions"]}
B16_BY_ID = {t["id"]: t for t in B16["transitions"]}


class RecoveredArtifactTests(unittest.TestCase):
    def test_schema_and_provenance(self):
        self.assertEqual(RECOVERED["schema"], SCHEMA)
        self.assertEqual(RECOVERED["task"], "p05")
        prov = RECOVERED["provenance"]
        self.assertIs(prov["ios_port_used"], False)
        self.assertIs(prov["original_game_files_committed"], False)
        exe = prov["shipping_exe"]
        self.assertEqual(exe["size"], 151393064)
        self.assertEqual(
            exe["sha256"],
            "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        )
        probe = prov["fresh_state_probe"]
        self.assertEqual(probe["requested_count"], 41)
        self.assertEqual(probe["loaded_count"], 41)
        self.assertEqual(probe["failed_count"], 0)
        self.assertEqual(probe["engine"], {"egame": "GAME_UE5_8"})
        scan = prov["scan_refs"]
        self.assertEqual(scan["packages_scanned"], 3672)
        self.assertEqual(scan["packages_failed"], 0)
        self.assertEqual(scan["matching_packages"], 8)
        self.assertEqual(len(scan["matching_files"]), 8)
        self.assertEqual(
            sum("DA_LevelLook_L4" in f for f in scan["matching_files"]), 1
        )

    def test_b16_hashes_and_counts(self):
        prov = RECOVERED["provenance"]
        self.assertEqual(
            prov["b16_state_machine"]["sha256"],
            vbsm.sha256_file(B16_PATH),
        )
        self.assertEqual(prov["b16_state_machine"]["states"], 22)
        self.assertEqual(prov["b16_state_machine"]["transitions"], 42)
        self.assertIs(prov["b16_state_machine"]["b16_file_modified_by_p05"], False)
        self.assertEqual(
            prov["event_scripts_decoded"]["sha256"],
            vbsm.sha256_file(SCRIPTS_PATH),
        )
        self.assertEqual(prov["event_scripts_decoded"]["assets"], 126)
        self.assertEqual(prov["event_scripts_decoded"]["exports"], 6547)

    def test_states_and_transitions_match_b16(self):
        self.assertEqual(len(RECOVERED["states"]), 22)
        self.assertEqual(
            [s["id"] for s in RECOVERED["states"]],
            [s["id"] for s in B16["states"]],
        )
        for s in RECOVERED["states"]:
            self.assertEqual(s, B16["states"][[x["id"] for x in B16["states"]].index(s["id"])])
        expected_ids = ["T%02d" % i for i in range(1, 30)] + [
            "G%02d" % i for i in range(1, 14)
        ]
        self.assertEqual(expected_ids, [t["id"] for t in RECOVERED["transitions"]])
        self.assertEqual(expected_ids, [t["id"] for t in B16["transitions"]])
        for tid in expected_ids:
            r = REC_BY_ID[tid]
            b = B16_BY_ID[tid]
            self.assertEqual(r["scope"], b["scope"], tid)
            self.assertEqual(r["from"], b["from"], tid)
            self.assertEqual(r["to"], b["to"], tid)
            self.assertEqual(r["legacy_confidence"], b["confidence"], tid)

    def test_legacy_b16_confidence_preserved(self):
        confirmed = mixed = hypothesized = 0
        for t in B16["transitions"]:
            c = t["confidence"]
            if c == "confirmed":
                confirmed += 1
            elif c == "hypothesized":
                hypothesized += 1
            elif "confirmed" in c and "hypothesized" in c:
                mixed += 1
            else:
                self.fail(f"unexpected legacy confidence {c!r} on {t['id']}")
        self.assertEqual((confirmed, mixed, hypothesized), (31, 5, 6))
        align = RECOVERED["b16_alignment"]
        self.assertEqual(
            align["legacy_confidence_distribution"],
            {"confirmed": 31, "mixed": 5, "hypothesized": 6},
        )
        self.assertIs(align["legacy_confidence_preserved_in_b16"], True)
        self.assertIs(RECOVERED["b16_compat"]["file_kept_unchanged"], True)

    def test_status_coverage_and_t29_blocker(self):
        statuses = {}
        for t in RECOVERED["transitions"]:
            statuses.setdefault(t["status"], []).append(t["id"])
        self.assertEqual(statuses.get("blocked_reclassified"), ["T29"])
        self.assertNotIn("confirmed_call_partial_guard", statuses)
        self.assertEqual(statuses.get("confirmed_dev_path"), ["G13"])
        self.assertEqual(len(statuses.get("confirmed", [])), 40)
        self.assertEqual(REC_BY_ID["T12"]["status"], "confirmed")
        self.assertEqual(REC_BY_ID["T13"]["status"], "confirmed")
        self.assertIn("IsFamRuleGaugeFull", REC_BY_ID["T12"]["guard"]["predicate"])
        self.assertIn("ForceSuggest", REC_BY_ID["T12"]["guard"]["predicate"])
        self.assertIn("FALSE", REC_BY_ID["T13"]["guard"]["predicate"])
        self.assertEqual(RECOVERED["confidence_summary"]["confirmed_dev_path"], ["G13"])
        t29 = REC_BY_ID["T29"]
        self.assertEqual(t29["blocker"]["id"], "B-T29-BLUEPRINT-ENDING-TRIGGER")
        self.assertIn("next_probe", t29["blocker"])
        self.assertIn("AchieveEnding", " ".join(t29["actions"]))
        self.assertEqual(sum(v.get("outcome") == "blocked" for v in RECOVERED["trace_vectors"]), 1)

    def test_questions_answers_and_corrections(self):
        qs = RECOVERED["questions"]
        self.assertEqual(list(qs.keys()), ["Q%d" % i for i in range(1, 9)])
        self.assertTrue(qs["Q3"]["status"].startswith("partially resolved"))
        self.assertIn("DA_LevelLook_L4", qs["Q3"]["answer"])
        self.assertIn("B-Q3-EXTERNAL-CALLERS", qs["Q3"]["remaining_unknown"])
        self.assertIn("NOT on the normal title path", qs["Q7"]["answer"])
        self.assertNotIn("%d", qs["Q8"]["answer"])
        self.assertIn("29 scripts, 774 commands total", qs["Q8"]["answer"])
        for qid, q in qs.items():
            self.assertGreater(len(q["answer"]), 200, qid)
            self.assertTrue(q["evidence"], qid)
            self.assertTrue(q["native_refs"], qid)
            self.assertTrue(q["status"], qid)
        ids = [b["id"] for b in RECOVERED["blockers"]]
        self.assertEqual(
            ids,
            [
                "B-Q3-EXTERNAL-CALLERS",
                "B-T29-BLUEPRINT-ENDING-TRIGGER",
                "B-UFS-STARTSEARCHMODE-COMMAND",
                "B-HELPER-SYMBOLS",
            ],
        )
        for b in RECOVERED["blockers"]:
            self.assertTrue(b["next_probe"], b["id"])

    def test_corrections_to_prior_work(self):
        corr = RECOVERED["b16_alignment"]["p05_corrections_to_prior_work"]
        self.assertEqual(len(corr), 2)
        topics = " ".join(c["topic"] for c in corr)
        self.assertIn("Boot.umap", topics)
        self.assertIn("1stCheers", topics)
        da = RECOVERED["provenance"]["level_look_probe"]
        self.assertEqual(da["export_class"], "BCS_LevelLookDataAsset")
        mosaic = da["mosaic_off_states"]
        self.assertEqual(mosaic["count"], 5)
        for name in ("1stCheers", "Cheer", "BustPlayer", "BustBartender", "BustBoth"):
            self.assertTrue(any(name in item for item in mosaic["items"]), name)

    def test_native_functions_and_citations(self):
        fns = RECOVERED["native_functions"]
        self.assertEqual(len(fns), 30)
        vas = [f["va"] for f in fns]
        self.assertEqual(len(set(vas)), 30)
        for f in fns:
            self.assertTrue(f["va"].startswith("0x"))
            self.assertEqual(len(f["prefix32_sha256"]), 64)
            self.assertEqual(len(f["first16_hex"]), 32)
        total = 0
        for t in RECOVERED["transitions"]:
            self.assertTrue(t["guard"]["predicate"], t["id"])
            self.assertTrue(t["actions"], t["id"])
            self.assertTrue(t["evidence"]["legacy_evidence"], t["id"])
            self.assertTrue(t["evidence"]["kismet_cites"], t["id"])
            self.assertTrue(t["evidence"]["native_refs"], t["id"])
            self.assertTrue(t["vectors"], t["id"])
            for c in t["evidence"]["kismet_cites"]:
                parts = [p.strip() for p in c.split("|", 3)]
                self.assertEqual(len(parts), 4, c)
                self.assertTrue(parts[2].startswith("@"), c)
                self.assertTrue(parts[3], c)
                total += 1
        self.assertEqual(total, 153)

    def test_event_script_summary(self):
        sm = RECOVERED["event_script_summary"]
        self.assertEqual(sm["script_count"], 29)
        self.assertEqual(len(sm["digest"]), 29)
        self.assertEqual(sm["command_count"], 774)
        self.assertEqual(sum(e["command_count"] for e in sm["digest"]), 774)
        key_scripts = {s["script"]: s for s in sm["key_flow_scripts"]}
        self.assertIn("Battle/CS_Battle_Draw", key_scripts)
        self.assertTrue(
            any("RestartMainGame" in c["class"]
                for c in key_scripts["Battle/CS_Battle_Draw"]["key_commands"])
        )
        self.assertIn("Battle/CS_Battle_Lose", key_scripts)
        self.assertIn("Battle/CS_Battle_Win", key_scripts)
        ending_ids = set()
        show_ending = 0
        for s in sm["key_flow_scripts"]:
            for c in s["key_commands"]:
                props = c.get("props") or {}
                if "AchieveEnding" in c["class"] and "EndingID" in props:
                    ending_ids.add(int(props["EndingID"]))
                if "ShowEnding" in c["class"]:
                    show_ending += 1
        self.assertEqual(ending_ids, set(range(1, 12)))
        self.assertEqual(show_ending, 11)
        # Nested EVENT_END02 AchieveEnding (inside If export 117) must be captured.
        end02 = key_scripts["Event/EVENT_END02/CS_EVENT_END02_00"]
        nested = [c for c in end02["key_commands"] if "AchieveEnding" in c["class"]]
        self.assertEqual(len(nested), 1)
        self.assertEqual(nested[0]["props"]["EndingID"], 3)
        self.assertEqual(nested[0]["export_index"], 0)
        self.assertIs(nested[0]["in_execution_order"], False)
        summary = RECOVERED["confidence_summary"]
        self.assertEqual(summary["transitions_total"], 42)
        self.assertEqual(summary["confirmed_or_resolved"], 41)
        self.assertEqual(summary["blocked_or_unobserved"], ["T29"])
        self.assertEqual(summary["native_functions"], 30)
        self.assertEqual(summary["trace_vectors"], 46)


class SimulatorVectorTests(unittest.TestCase):
    def test_all_vectors_pass(self):
        n, failures = MACHINE.run_all_vectors()
        self.assertEqual(n, 46)
        self.assertEqual(failures, [])

    def test_vector_ids_unique_and_cover_all_transitions(self):
        vectors = RECOVERED["trace_vectors"]
        ids = [v["id"] for v in vectors]
        self.assertEqual(len(ids), len(set(ids)))
        covered = set()
        for v in vectors:
            self.assertTrue(v["trace"], v["id"])
            for tid in v.get("transition_ids", []):
                covered.add(tid)
                t = REC_BY_ID[tid]
                self.assertIn(v["id"], t["vectors"])
                self.assertEqual(v["trace"], t["actions"], v["id"])
                if tid != "T29":
                    self.assertEqual(v["expected_next"], t["to"], v["id"])
        expected = ["T%02d" % i for i in range(1, 30)] + [
            "G%02d" % i for i in range(1, 14)
        ]
        self.assertEqual(sorted(covered), sorted(expected))

    def test_vector_lookup_helper(self):
        out = vbsm.validate(REPO_ROOT)
        self.assertEqual(out["failures"], [])
        self.assertEqual(out["transitions"], 42)
        self.assertEqual(out["vectors"], 46)
        self.assertEqual(out["vectors_ok"], 46)
        self.assertEqual(out["citations"], 153)
        self.assertEqual(out["native_anchors"], 30)
        self.assertEqual(out["event_scripts"], 29)
        self.assertEqual(out["event_commands"], 774)

    def test_multistep_main_loop_order(self):
        steps = [
            ("Start", {"ability_started": True, "run_script_completed": True}),
            ("PlayDrinkToBoard", {"drink_placement_or_selection_accepted": True}),
            ("ShuffleDrinksOnBoard", {"shuffle_complete": True}),
            ("SelectTrickCard", {"trick_card_phase_done": True}),
            ("SelectGlassPlayer", {"Skip.Player": True}),
            ("SelectGlassBartender", {"Twice.Fam": False, "Skip.Player": False,
                                       "IsSelectedByPlayerAndBartender": True}),
            ("SelectedGlassBoth", {"entry": True}),
            ("SelectedGlassBoth", {"Cheer_activated_and_ended": True,
                                    "Turn.End_received": True,
                                    "glass_return_timeline_finished": True}),
            ("DrawCard", {"draw_or_discard_finished": True}),
            ("SuggestChangeRules", {"fam_rule_gauge_full": True}),
        ]
        sim = MACHINE.simulate_sequence(steps)
        self.assertEqual(
            sim["transition_order"],
            ["T01", "T02", "T03", "T04", "T05", "T07", "T10", "T09", "T11", "T12"],
        )
        self.assertEqual(
            sim["nexts"],
            [
                "PlayDrinkToBoard",
                "ShuffleDrinksOnBoard",
                "SelectTrickCard",
                "SelectGlassPlayer",
                "SelectGlassBartender",
                "SelectedGlassBoth",
                "Cheer",
                "DrawCard",
                "SuggestChangeRules",
                "PlayDrinkToBoard",
            ],
        )
        # Cheer grant precedes DrawCard transition in flattened trace.
        flat = sim["trace"]
        self.assertLess(
            flat.index("GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_Cheer_C)@2961"),
            flat.index("TransitionToNextState(GA_MainGameState_DrawCard_C)@729"),
        )

    def test_selected_glass_both_cheer_before_drawcard_guards(self):
        # Entry arms Cheer first.
        entry = MACHINE.step("SelectedGlassBoth", {"entry": True})
        self.assertEqual(entry.transition_ids, ["T10"])
        self.assertEqual(entry.next, "Cheer")
        # DrawCard cannot fire until Cheer ended AND Turn.End AND glass return timeline.
        partial = MACHINE.step(
            "SelectedGlassBoth",
            {"Cheer_activated_and_ended": True, "Turn.End_received": True},
        )
        self.assertEqual(partial.transition_ids, [])
        partial2 = MACHINE.step(
            "SelectedGlassBoth",
            {"Cheer_activated_and_ended": True, "glass_return_timeline_finished": True},
        )
        self.assertEqual(partial2.transition_ids, [])
        done = MACHINE.step(
            "SelectedGlassBoth",
            {"Cheer_activated_and_ended": True, "Turn.End_received": True,
             "glass_return_timeline_finished": True},
        )
        self.assertEqual(done.transition_ids, ["T09"])
        self.assertEqual(done.next, "DrawCard")

    def test_select_glass_player_skip_vs_twice_vs_wait(self):
        skip = MACHINE.step("SelectGlassPlayer", {"Skip.Player": True})
        self.assertEqual((skip.transition_ids, skip.next), (["T05"], "SelectGlassBartender"))
        twice = MACHINE.step(
            "SelectGlassPlayer",
            {"Skip.Player": False, "glass_selected": True, "Twice.Player": True},
        )
        self.assertEqual(twice.transition_ids, ["T06"])
        self.assertEqual(twice.next, "SelectGlassPlayer")
        self.assertEqual(twice.level, 1)
        wait = MACHINE.step(
            "SelectGlassPlayer",
            {"Skip.Player": False, "glass_selected": True, "Twice.Player": False},
        )
        self.assertEqual(wait.transition_ids, ["T05"])
        self.assertEqual(wait.next, "SelectGlassBartender")
        idle = MACHINE.step("SelectGlassPlayer", {"Skip.Player": False})
        self.assertEqual((idle.transition_ids, idle.next), ([], "SelectGlassPlayer"))

    def test_select_glass_bartender_switch_and_twice_fam_loop(self):
        fam = MACHINE.step("SelectGlassBartender", {"Twice.Fam": True, "Skip.Player": True})
        self.assertEqual(fam.transition_ids, [])
        self.assertEqual(fam.next, "SelectGlassBartender (re-entry)")
        self.assertEqual(fam.trace, TWICEFAM_TRACE)
        skip_both = MACHINE.step(
            "SelectGlassBartender",
            {"Twice.Fam": False, "Skip.Player": True, "IsSelectedByPlayerAndBartender": False},
        )
        self.assertEqual((skip_both.transition_ids, skip_both.next), (["T07"], "SelectedGlassBoth"))
        both = MACHINE.step(
            "SelectGlassBartender",
            {"Twice.Fam": False, "Skip.Player": False, "IsSelectedByPlayerAndBartender": True},
        )
        self.assertEqual((both.transition_ids, both.next), (["T07"], "SelectedGlassBoth"))
        player = MACHINE.step(
            "SelectGlassBartender",
            {"Twice.Fam": False, "Skip.Player": False, "IsSelectedByPlayerAndBartender": False},
        )
        self.assertEqual((player.transition_ids, player.next), (["T08"], "SelectGlassPlayer"))

    def test_suggest_change_rules_or_predicate_and_idle_skip(self):
        # T12/T13 recovered predicate: BooleanOR(IsFamRuleGaugeFull, ForceSuggest).
        for inputs in (
            {"fam_rule_gauge_full": True, "force_suggest": False},
            {"fam_rule_gauge_full": True, "force_suggest": True},
            {"fam_rule_gauge_full": False, "force_suggest": True},
            {"fam_rule_gauge_full": True},
            {"force_suggest": True},
        ):
            r = MACHINE.step("SuggestChangeRules", inputs)
            self.assertEqual(r.transition_ids, ["T12"], inputs)
            self.assertEqual(r.next, "PlayDrinkToBoard", inputs)
            self.assertEqual(r.trace, REC_BY_ID["T12"]["actions"], inputs)
            self.assertIn("ResetFamRuleGauge@234", r.trace)
            self.assertIn("TransitionToNextState(GA_MainGameState_PlayDrinkToBoard_C)@266", r.trace)
        # Predicate FALSE with Idle skip completed -> T13 Idle skip path.
        r = MACHINE.step(
            "SuggestChangeRules",
            {"fam_rule_gauge_full": False, "force_suggest": False,
             "idle_skip_completed": True},
        )
        self.assertEqual(r.transition_ids, ["T13"])
        self.assertEqual(r.next, "PlayDrinkToBoard")
        self.assertEqual(r.trace, REC_BY_ID["T13"]["actions"])
        self.assertEqual(
            r.trace,
            [
                "PlayFamAnimation(Idle)@2641",
                "TransitionToNextState(GA_MainGameState_PlayDrinkToBoard_C)@2961",
                "AddCurrentTurn(1)@4941",
                "SendGameplayEventToAll(Bacchus.Event.CoolOff.Finish)@5008",
                "EndFamTrickSuggestGlow@5201",
            ],
        )
        self.assertNotIn("ResetFamRuleGauge@234", r.trace)
        # No predicate data / Idle not completed -> stay in state.
        for inputs in (
            {},
            {"fam_rule_gauge_full": False, "force_suggest": False},
            {"idle_skip_completed": True, "fam_rule_gauge_full": False,
             "force_suggest": True},
        ):
            if inputs.get("force_suggest"):
                r = MACHINE.step("SuggestChangeRules", inputs)
                self.assertEqual(r.transition_ids, ["T12"], inputs)
            else:
                r = MACHINE.step("SuggestChangeRules", inputs)
                self.assertEqual(r.transition_ids, [], inputs)
                self.assertEqual(r.next, "SuggestChangeRules", inputs)

    def test_coinflip_threshold(self):
        for result in ("RandResult>=4", "FixResult.Front"):
            r = MACHINE.step("CoinFlip", {"coinflip_result": result})
            self.assertEqual((r.transition_ids, r.next), (["T18"], "SelectGlassPlayer"))
        r = MACHINE.step("CoinFlip", {"coinflip_result": "RandResult<4"})
        self.assertEqual((r.transition_ids, r.next), (["T19"], "SelectGlassBartender"))
        r = MACHINE.step("CoinFlip", {"coinflip_result": "unknown"})
        self.assertEqual((r.transition_ids, r.next), ([], "CoinFlip"))

    def test_cheer_judge_selector(self):
        cases = [
            ({"IsBustedPlayer": True, "IsBustedBartender": False}, "T20", "BustPlayer"),
            ({"IsBustedPlayer": False, "IsBustedBartender": True}, "T21", "BustBartender"),
            ({"IsBustedPlayer": True, "IsBustedBartender": True}, "T22", "BustBoth"),
        ]
        for inputs, tid, nxt in cases:
            r = MACHINE.step("Cheer", inputs)
            self.assertEqual((r.transition_ids, r.next), ([tid], nxt))
        none = MACHINE.step("Cheer", {"IsBustedPlayer": False, "IsBustedBartender": False})
        self.assertEqual((none.transition_ids, none.next), ([], "Cheer"))

    def test_bustplayer_lp_and_coinflip_branches(self):
        cold = MACHINE.step("BustPlayer", {"LP": 0})
        self.assertEqual((cold.transition_ids, cold.next), (["T23"], "GameOver"))
        # LP==0 always GameOver even if a coinflip flag is present.
        cold2 = MACHINE.step("BustPlayer", {"LP": 0, "CoinFlip_result_true": True})
        self.assertEqual(cold2.transition_ids, ["T23"])
        lost = MACHINE.step("BustPlayer", {"LP": 4, "CoinFlip_result_false": True})
        self.assertEqual((lost.transition_ids, lost.next), (["T24"], "SearchMode (subsystem sub-loop)"))
        saved = MACHINE.step("BustPlayer", {"LP": 4, "CoinFlip_result_true": True})
        self.assertEqual((saved.transition_ids, saved.next), (["T25"], "ChoiseSkillItem"))
        idle = MACHINE.step("BustPlayer", {"LP": 4})
        self.assertEqual((idle.transition_ids, idle.next), ([], "BustPlayer"))

    def test_bustboth_resume_chain_to_start(self):
        r = MACHINE.step("BustBoth", {"both_busted": True})
        self.assertEqual(r.transition_ids, ["T27"])
        self.assertEqual(r.resume, "Start")
        self.assertEqual(REC_BY_ID["T27"]["resume_chain"],
                         ["BustBoth", "CS_Battle_Draw", "RestartMainGame", "StartGamePhase", "Start"])
        sim = MACHINE.simulate_sequence([
            ("Cheer", {"IsBustedPlayer": True, "IsBustedBartender": True}),
            ("BustBoth", {"both_busted": True}),
            ("Start", {"ability_started": True, "run_script_completed": True}),
        ])
        self.assertEqual(sim["transition_order"], ["T22", "T27", "T01"])
        self.assertEqual(sim["nexts"], ["BustBoth", "Terminal (CS_Battle_Draw)", "PlayDrinkToBoard"])

    def test_player_bust_to_gameover_terminal(self):
        sim = MACHINE.simulate_sequence([
            ("Cheer", {"IsBustedPlayer": True, "IsBustedBartender": False}),
            ("BustPlayer", {"LP": 0}),
            ("GameOver", {}),
        ])
        self.assertEqual(sim["transition_order"], ["T20", "T23"])
        self.assertEqual(sim["nexts"], ["BustPlayer", "GameOver", "GameOver"])

    def test_bartender_bust_win_flow(self):
        sim = MACHINE.simulate_sequence([
            ("Cheer", {"IsBustedPlayer": False, "IsBustedBartender": True}),
            ("BustBartender", {"bartender_busted": True}),
        ])
        self.assertEqual(sim["transition_order"], ["T21", "T26"])
        self.assertEqual(sim["nexts"], ["BustBartender", "ChoiseSkillItem"])

    def test_ending_flow_and_t29_blocked(self):
        r = MACHINE.step("Ending_01", {"ending_screen_choreography_done": True})
        self.assertEqual((r.transition_ids, r.next), (["T28"], "WB_GameOver (UI)"))
        blocked = MACHINE.step("EndingTrigger", {"AchieveEnding": "EndingID 1..11"})
        self.assertEqual(blocked.transition_ids, ["T29"])
        self.assertEqual(blocked.outcome, "blocked")
        self.assertEqual(blocked.blocker_id, "B-T29-BLUEPRINT-ENDING-TRIGGER")
        # Ending / Ending_02 / GameOver have no recovered Blueprint transitions.
        for state in ("Ending", "Ending_02", "GameOver"):
            sink = MACHINE.step(state, {})
            self.assertEqual((sink.transition_ids, sink.next), ([], state))

    def test_boot_normal_vs_dev_two_one_shot(self):
        normal = MACHINE.step(
            "Boot.umap",
            {"normal_startup": True, "DevBuild_Two": False, "Temp_bool_IsClosed": False},
        )
        self.assertEqual(normal.transition_ids, [])
        self.assertEqual(normal.next, "Title (WB_Title)")
        self.assertIn("LoadAsset(LV_Sandbox_MainGame)@216 preload", normal.trace)

        first = MACHINE.step(
            "Boot.umap", {"DevBuild_Two": True, "Temp_bool_IsClosed": False}
        )
        self.assertEqual((first.transition_ids, first.next), (["G13"], "LV_Sandbox_MainGame"))
        again = MACHINE.step(
            "Boot.umap", {"DevBuild_Two": True, "Temp_bool_IsClosed": True}
        )
        self.assertEqual(again.transition_ids, [])
        self.assertEqual(again.next, "Boot.umap (dev Two one-shot blocked)")

    def test_boot_and_title_ui_flows(self):
        g01 = MACHINE.step(
            "Boot.umap",
            {"BeginPlay": True, "language_select_done": True, "logo_finished_or_skipped": True},
        )
        self.assertEqual((g01.transition_ids, g01.next), (["G01"], "Title (WB_Title)"))
        new = MACHINE.step("WB_Title", {"NewGame": True, "difficulty_selected": True})
        self.assertEqual((new.transition_ids, new.next), (["G02"], "LV_Sandbox_MainGame"))
        dlg = MACHINE.step("WB_Title", {"NewGame": True})
        self.assertEqual((dlg.transition_ids, dlg.next), (["G12"], "WB_DifficultySelect / WB_Confirm"))
        cont = MACHINE.step("WB_Title", {"Continue": True, "save_exists": True})
        self.assertEqual((cont.transition_ids, cont.next), (["G03"], "LV_Sandbox_MainGame"))
        chal = MACHINE.step("WB_Title", {"ChallengeStart": True})
        self.assertEqual((chal.transition_ids, chal.next), (["G04"], "LV_Sandbox_MainGame"))
        exit_ = MACHINE.step("WB_Title", {"Exit": True, "confirmed": True})
        self.assertEqual((exit_.transition_ids, exit_.next), (["G05"], "Quit"))

    def test_main_map_from_option_dispatch(self):
        ng = MACHINE.step("LV_Sandbox_MainGame", {"From": "NewGame"})
        self.assertEqual((ng.transition_ids, ng.next), (["G06"], "CS_EVENT_000_00 (NewGame intro)"))
        cont = MACHINE.step("LV_Sandbox_MainGame", {"From": "Continue"})
        self.assertEqual((cont.transition_ids, cont.next),
                         (["G07"], "CS_Search_Continue (continue script)"))
        for value in ("", "Menu", "Retry"):
            other = MACHINE.step("LV_Sandbox_MainGame", {"From": value})
            self.assertEqual((other.transition_ids, other.next),
                             (["G08"], "BCS_MainGameSubsystem:StartGamePhase"))
        idle = MACHINE.step("LV_Sandbox_MainGame", {})
        self.assertEqual((idle.transition_ids, idle.next), ([], "LV_Sandbox_MainGame"))

    def test_start_game_phase_guard_and_level(self):
        base = {"bIsGamePhase": False, "guard_5d0": False, "obj110_is_4_or_null": True}
        lvl0 = MACHINE.step("BCS_MainGameSubsystem::StartGamePhase", dict(base, FinishedOpening=False))
        self.assertEqual((lvl0.transition_ids, lvl0.next), (["G09"], "GA_MainGameState_Start"))
        self.assertEqual(lvl0.level, 0)
        lvl1 = MACHINE.step("BCS_MainGameSubsystem::StartGamePhase", dict(base, FinishedOpening=True))
        self.assertEqual(lvl1.level, 1)
        for key, bad in (("bIsGamePhase", True), ("guard_5d0", True), ("obj110_is_4_or_null", False)):
            inputs = dict(base, FinishedOpening=True)
            inputs[key] = bad
            res = MACHINE.step("BCS_MainGameSubsystem::StartGamePhase", inputs)
            self.assertEqual(res.transition_ids, [], key)

    def test_gameover_retry_and_title(self):
        retry = MACHINE.step("WB_GameOver", {"Retry": True})
        self.assertEqual((retry.transition_ids, retry.next), (["G10"], "LV_Sandbox_MainGame (Retry)"))
        title = MACHINE.step("WB_GameOver", {"Title": True})
        self.assertEqual((title.transition_ids, title.next), (["G11"], "Boot.umap (Title)"))

    def test_all_states_step_without_error(self):
        flow_ids = [n["id"] for n in RECOVERED["flow_nodes"]]
        for state in [s["id"] for s in RECOVERED["states"]] + flow_ids:
            res = MACHINE.step(state, {})
            self.assertEqual(res.transition_ids, [], state)
        with self.assertRaises(KeyError):
            MACHINE.step("NoSuchState", {})

    def test_bad_schema_rejected(self):
        bad = copy.deepcopy(RECOVERED)
        bad["schema"] = "dgps4.gameplay.bar_state_machine_recovered/999"
        with self.assertRaises(ValueError):
            RecoveredMachine(bad)


class ValidatorDetectionTests(unittest.TestCase):
    def test_validator_reports_missing_analysis_files(self):
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            res = vbsm.validate(td)
            self.assertTrue(res["failures"])
            self.assertIn("missing", res["failures"][0])

    def test_probe_citation_checker_detects_mismatch(self):
        import tempfile

        fake_probe = {
            "assets": [
                {
                    "asset_path": "/Game/Test/GA_Test.uasset",
                    "exports": [
                        {
                            "name": "ExecuteUbergraph_GA_Test",
                            "kismet": ["EX_Jump<EX_Jump>@10 CodeOffset=20"],
                        }
                    ],
                }
            ]
        }
        rec = {
            "transitions": [
                {
                    "id": "T01",
                    "evidence": {
                        "kismet_cites": [
                            "GA_Test.uasset | ExecuteUbergraph_GA_Test | @10 | CodeOffset=20"
                        ]
                    },
                },
                {
                    "id": "T02",
                    "evidence": {
                        "kismet_cites": [
                            "GA_Test.uasset | ExecuteUbergraph_GA_Test | @10 | EX_Wrong"
                        ]
                    },
                },
            ]
        }
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "probe.json"
            p.write_text(json.dumps(fake_probe), encoding="utf-8")
            out = vbsm.verify_probe_citations(rec, p)
        self.assertEqual(out["checked"], 2)
        self.assertEqual(out["ok"], 1)
        self.assertEqual(len(out["failures"]), 1)
        self.assertIn("T02", out["failures"][0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
