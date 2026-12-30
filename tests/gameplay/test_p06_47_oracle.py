#!/usr/bin/env python3
"""Tests for the p06 / agent-47 recovered-rule oracle and evidence validator.

Run from the repository root with Python 3.12+ (stdlib only):

  python tests/gameplay/test_p06_47_oracle.py -v
  python -m unittest discover -s tests/gameplay -p "test_p06_47_oracle.py" -v

The tests read committed extract JSON under analysis/ plus the emitted
analysis/rev/p06_47_bytefacts.json.  They do NOT read original game files and
do NOT claim runtime/console verification.
"""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS = REPO_ROOT / "tools" / "gameplay"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import p06_47_oracle as oracle  # noqa: E402


class EvidencePinTests(unittest.TestCase):
    def test_committed_evidence_hashes_match_pins(self):
        pins = oracle.verify_evidence_pins(oracle.Evidence(REPO_ROOT))
        self.assertEqual(len(pins), 8)
        for rel, info in pins.items():
            self.assertGreater(info["bytes"], 0, rel)
            self.assertEqual(len(info["sha256"]), 64, rel)

    def test_bytefacts_u19_summary_is_full_pass(self):
        bf = oracle.Evidence(REPO_ROOT).json(oracle.BYTEFACTS)
        self.assertEqual(bf["exe"]["sha256"], oracle.EXE_SHA256)
        self.assertEqual(bf["u19_native"]["summary"]["total"], 77)
        self.assertEqual(bf["u19_native"]["summary"]["passed"], 77)
        self.assertEqual(bf["u19_native"]["summary"]["failed"], [])
        self.assertEqual(bf["p41_dossier_check"]["errors"], [])
        self.assertTrue(bf["result"]["pass"])


class U14Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ev = oracle.Evidence(REPO_ROOT)
        cls.data = oracle.validate_u14_data(cls.ev)

    def test_demo_build_is_constant_false(self):
        self.assertFalse(oracle.demo_build())
        # Stool branch condition DemoBuild() AND HasKey(KEY_GOLD).
        self.assertFalse(oracle.u14_stool_branch_reachable(False))
        self.assertFalse(oracle.u14_stool_branch_reachable(True))

    def test_confirm_finish_search_structure(self):
        d = self.data
        self.assertEqual(d["confirm_root_export"], 50)
        self.assertEqual(d["confirm_if_export"], 43)
        self.assertEqual(d["confirm_switch_export"], 49)
        self.assertEqual(d["confirm_case_exports"], [20, 21, 22, 23, 24])
        self.assertEqual(d["stool_text_key"], "SYS_BAR_FAMROOM_STOOL")
        self.assertEqual(d["case0_conditions"], ["BCS_ChobiCondition_DemoBuild", "BCS_ChobiCondition_HasKey"])
        self.assertEqual(d["case0_target"], "CS_EVENT_060_00")
        self.assertFalse(d["case0_reachable"])

    def test_missing_event_and_reachable_sibling(self):
        d = self.data
        self.assertEqual(d["missing_runscript_targets"], ["CS_EVENT_060_00"])
        self.assertFalse(d["cs_event_060_00_present"])
        self.assertFalse(d["cs_event_060_00_iostore_present"])
        self.assertTrue(d["cs_event_060_01_present"])
        self.assertEqual(d["cs_event_060_01_manifest_size"], 5900)
        self.assertIn("CS_EVENT_060_01", d["cs_event_070_00_run_targets"])
        self.assertIn("CS_Search_BarDrink", d["cs_event_070_00_run_targets"])

    def test_no_gradient_texture_present_despite_stale_missing_flag(self):
        ng = self.data["no_gradient"]
        self.assertTrue(ng["iostore_package_present"])
        self.assertEqual(ng["extraction_manifest_uasset"]["size"], 1490)
        self.assertEqual(
            ng["extraction_manifest_uasset"]["sha256"],
            "6941dab1e6bea17940c1d95e6aa17bd7ce5e6ca612519d583a15a49057728bc0",
        )
        self.assertEqual(ng["extraction_manifest_ubulk"]["size"], 3584)
        self.assertEqual(
            ng["extraction_manifest_ubulk"]["sha256"],
            "92feb2e31d43ffb2ce5935a4a58559c35aa422cf7e6f829ddaa5aef1a69190c9",
        )
        self.assertEqual(ng["texture_inventory_status"], "extracted")
        self.assertEqual((ng["width"], ng["height"]), (512, 1))
        self.assertEqual(ng["container_format"], "PF_B8G8R8A8")
        self.assertEqual(ng["converted_bytes"], 99)
        self.assertEqual(ng["sha256"], oracle.NO_GRADIENT_PNG_SHA256)
        self.assertEqual(
            ng["material_refs"],
            {"MI_PP_SRSOutline_Search": {"texture_parameters": 14, "no_gradient_refs": 14}},
        )
        self.assertTrue(ng["search_mode_missing_flag"])
        self.assertTrue(ng["search_mode_missing_flag_is_stale"])

    def test_native_bytefacts_crosscheck(self):
        nb = self.data["native_bytefacts_crosscheck"]
        self.assertEqual(nb["stub_bytes"], "32c0c3cc")
        self.assertEqual(nb["stub_disasm"], "xor al, al; ret; int3")
        self.assertTrue(nb["u14_stub_wrapper_direct"])
        self.assertEqual(nb["u19_checks"], {"total": 77, "passed": 77, "failed": []})

    def test_bytefacts_detail_fields(self):
        bf = self.ev.json(oracle.BYTEFACTS)
        u14 = bf["u14_demobuild"]
        self.assertEqual(u14["demo_build_stub"]["va"], 0x144480680)
        self.assertEqual(u14["cond_DemoBuild_wrapper"]["va"], 0x144D90F80)
        self.assertFalse(u14["cond_DemoBuild_wrapper"]["has_pdata"])
        self.assertTrue(u14["cond_DemoBuild_wrapper"]["is_jmp_thunk_to_stub"])
        self.assertEqual(u14["cond_DemoBuild_wrapper"]["instructions"][0]["bytes"], "e9fbf66eff")
        self.assertEqual(
            u14["cond_DemoBuild_wrapper"]["instructions"][0]["op_str"], "0x144480680"
        )
        approve = u14["cmd_ApproveLevelAdvance"]
        self.assertEqual(approve["va"], 0x144D72660)
        self.assertFalse(approve["calls_demo_build_stub_directly"])
        self.assertFalse(approve["calls_advance_prereq_directly"])
        self.assertFalse(approve["returns_bool_from_callee"])
        self.assertTrue(approve["always_returns_false"])
        self.assertTrue(all(c["ok"] for c in approve["checks"]))
        chain = u14["cond_AdvanceConditionMetOnWin_chain"]
        self.assertEqual(chain["va"], 0x144D90820)
        self.assertFalse(chain["direct_demo_build_call"])
        self.assertTrue(chain["indirect_via_0x144e35e40_to_0x144e2e820"])
        self.assertEqual(chain["prereq_demo_build_call_sites"], [0x144E2E8E3])
        self.assertTrue(all(c["ok"] for c in chain["checks"]))
        self.assertEqual(u14["genuine_direct_callers_of_stub"]["count"], 99)


class U19Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ev = oracle.Evidence(REPO_ROOT)
        cls.data = oracle.validate_u19_data(cls.ev)

    def test_key_item_data(self):
        ki = self.data["key_items"]
        self.assertEqual(ki["count"], 3)
        self.assertEqual(ki["ids"], ["KEY_GODDESS_FRAGMENT", "KEY_GOLD", "KEY_SILVER"])
        self.assertEqual(ki["goddess_grant_on_fam_defeated_by"], oracle.GODDESS_SKILL_TARGET)
        self.assertEqual(ki["goddess_unlock_drinks"], ["/Game/Bacchus/Gameplay/MainGame/Drink/DA_Drink_0120"])
        self.assertTrue(ki["goddess_display_spot"].endswith("::SpecialPoint00"))

    def test_skill_item_target(self):
        sk = self.data["skill_target"]
        self.assertEqual(sk["asset"], "DA_SkillItemV2_0009")
        self.assertEqual(sk["item_id"], 9)
        self.assertEqual(sk["category"], "active_skill")
        self.assertEqual(sk["name"], {"en": "Pukey Kiss", "ja": "ピューキーキス"})
        self.assertEqual(sk["script"], "CS_Battle_Trick_PukeyKiss_AfterCheer")
        self.assertEqual(
            sk["effects"],
            ["BP_SkillEffect_ClearCards_C", "BP_SkillEffect_GiveDeltaAlcohol_C"],
        )
        self.assertEqual(sk["payload_size"], 384)
        self.assertEqual(sk["payload_sha256"], oracle.GODDESS_SKILL_PAYLOAD_SHA256)
        self.assertEqual(sk["payload_byte7_item_id"], 9)
        self.assertEqual(sk["not_fam_skill_0009"], "Brain Fog")

    def test_data_validation_rejects_forged_payload(self):
        ev = oracle.Evidence(REPO_ROOT)
        original = ev.json(oracle.SKILL_ITEMS_DATA)
        cloned = json.loads(json.dumps(original))
        sk = [x for x in cloned["skill_items_v2"] if x["asset"] == "DA_SkillItemV2_0009"][0]
        sk["payload_sha256"] = "0" * 64
        ev._json[oracle.SKILL_ITEMS_DATA] = cloned
        with self.assertRaises(oracle.OracleError):
            oracle.validate_u19_data(ev)
        ev._json[oracle.SKILL_ITEMS_DATA] = original

    def test_all_native_vectors_pass(self):
        vectors = oracle._run_u19_vectors(self.ev)
        names = [v["name"] for v in vectors]
        self.assertIn("goddess_skill9_grants_key", names)
        self.assertIn("null_item_false", names)
        self.assertIn("zero_id_false", names)
        self.assertIn("challenge_mode_blocks_grant", names)
        self.assertIn("duplicate_grant_returns_true_no_broadcast", names)
        self.assertIn("multi_match_or_aggregates", names)
        self.assertTrue(all(v["ok"] for v in vectors))
        self.assertEqual(len(vectors), 15)

    def test_notify_does_not_short_circuit_and_ignores_non_matching_entries(self):
        skill9 = oracle.SkillItemAsset("DA_SkillItemV2_0009", 9)
        entries = [
            oracle.SourceMapEntry("A_MATCH", oracle.KeyItemAsset("A_MATCH", grant_on_fam_defeated_by=skill9)),
            oracle.SourceMapEntry("B_SOFT_ZERO", oracle.KeyItemAsset("B_SOFT_ZERO", grant_on_fam_defeated_by=skill9, soft_ptr_field80_nonzero=False)),
            oracle.SourceMapEntry("C_CLASS_BAD", oracle.KeyItemAsset("C_CLASS_BAD", grant_on_fam_defeated_by=oracle.SkillItemAsset("X", 9, is_skill_item_data_asset=False))),
            oracle.SourceMapEntry("D_NO_TARGET", oracle.KeyItemAsset("D_NO_TARGET", grant_on_fam_defeated_by=None)),
            oracle.SourceMapEntry("E_MATCH", oracle.KeyItemAsset("E_MATCH", grant_on_fam_defeated_by=skill9)),
        ]
        model = oracle.SoulSubsystemModel(entries, map_refreshed=True)
        self.assertTrue(model.notify_fam_defeated_by_skill_item(skill9))
        self.assertEqual(model.grant_calls, ["A_MATCH", "E_MATCH"])
        self.assertEqual(model.current_keys, ["A_MATCH", "E_MATCH"])
        self.assertEqual(model.ever_keys, ["A_MATCH", "E_MATCH"])
        self.assertEqual(model.broadcasts, ["A_MATCH", "E_MATCH"])

    def test_null_progress_skips_challenge_gate_and_callbacks(self):
        target = oracle.SkillItemAsset("DA_SkillItemV2_0009", 9)
        entry = oracle.SourceMapEntry(
            "KEY_GODDESS_FRAGMENT",
            oracle.KeyItemAsset("KEY_GODDESS_FRAGMENT", grant_on_fam_defeated_by=target, callbacks=[oracle.CallbackEntry(True, "x")]),
        )
        model = oracle.SoulSubsystemModel([entry], progress=None, map_refreshed=True)
        self.assertTrue(model.notify_fam_defeated_by_skill_item(target))
        self.assertEqual(model.current_keys, ["KEY_GODDESS_FRAGMENT"])
        self.assertEqual(model.callbacks_invoked, [])

    def test_progress_challenge_gate_blocks_without_mutation(self):
        target = oracle.SkillItemAsset("DA_SkillItemV2_0009", 9)
        entry = oracle.SourceMapEntry("K", oracle.KeyItemAsset("K", grant_on_fam_defeated_by=target))
        model = oracle.SoulSubsystemModel(
            [entry], progress=oracle.PlayerProgress(challenge_mode=True), map_refreshed=True
        )
        self.assertFalse(model.notify_fam_defeated_by_skill_item(target))
        self.assertEqual(model.grant_calls, ["K"])
        self.assertEqual(model.current_keys, [])
        self.assertEqual(model.broadcasts, [])

    def test_special_key_notification_only_for_three_fnames(self):
        entries = [
            oracle.SourceMapEntry(k, oracle.KeyItemAsset(k))
            for k in ("KEY_SILVER", "KEY_GOLD", "KEY_GODDESS_FRAGMENT", "OTHER_KEY")
        ]
        model = oracle.SoulSubsystemModel(entries, map_refreshed=True, special_notify_helper=True)
        for key in ("KEY_SILVER", "KEY_GOLD", "KEY_GODDESS_FRAGMENT", "OTHER_KEY"):
            self.assertTrue(model.grant_key_item(key))
        self.assertEqual(
            model.special_notifications,
            [("KEY_SILVER", 1), ("KEY_GOLD", 1), ("KEY_GODDESS_FRAGMENT", 1)],
        )

    def test_callback_filters_and_iterates_all_entries(self):
        callbacks = [
            oracle.CallbackEntry(True, "objA"),
            oracle.CallbackEntry(False, "objB"),
            oracle.CallbackEntry(True, None),
            oracle.CallbackEntry(True, "objC"),
        ]
        entry = oracle.SourceMapEntry("K", oracle.KeyItemAsset("K", callbacks=callbacks))
        model = oracle.SoulSubsystemModel([entry], map_refreshed=True)
        self.assertTrue(model.grant_key_item("K"))
        self.assertEqual([obj for _, obj in model.callbacks_invoked], ["objA", "objC"])

    def test_broadcast_rules_for_partial_membership(self):
        entry = oracle.SourceMapEntry("K", oracle.KeyItemAsset("K"))
        only_ever = oracle.SoulSubsystemModel([entry], map_refreshed=True)
        only_ever.ever_keys.append("K")
        self.assertTrue(only_ever.grant_key_item("K"))
        self.assertEqual(only_ever.broadcasts, ["K"])
        only_current = oracle.SoulSubsystemModel([entry], map_refreshed=True)
        only_current.current_keys.append("K")
        self.assertTrue(only_current.grant_key_item("K"))
        self.assertEqual(only_current.broadcasts, ["K"])
        both = oracle.SoulSubsystemModel([entry], map_refreshed=True)
        both.current_keys.append("K")
        both.ever_keys.append("K")
        self.assertTrue(both.grant_key_item("K"))
        self.assertEqual(both.broadcasts, [])

    def test_unknown_key_and_stale_refresh(self):
        entry = oracle.SourceMapEntry("K", oracle.KeyItemAsset("K"))
        model = oracle.SoulSubsystemModel([entry], map_refreshed=False)
        self.assertFalse(model.find_key_item_def("MISSING") is not None)
        self.assertEqual(model.refresh_count, 1)
        self.assertFalse(model.grant_key_item("MISSING"))
        self.assertEqual(model.refresh_count, 1)
        self.assertEqual(model.current_keys, [])


class U21Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ev = oracle.Evidence(REPO_ROOT)
        cls.bar = oracle.BarDrinkTalkOracle(cls.ev)
        cls.summary = cls.bar.validate_and_summarize()

    def test_summary_counts(self):
        s = self.summary
        self.assertEqual(s["asset"], "/Game/Bacchus/EventScript/Search/CS_Search_BarDrinkTalk")
        self.assertEqual(s["root_export"], 1248)
        self.assertEqual(s["switch_export"], 890)
        self.assertEqual(s["case_count"], 12)
        self.assertEqual(s["case_exports"], oracle.U21_EXPECTED_CASE_EXPORTS)
        self.assertEqual(s["candidate_counts"], oracle.U21_EXPECTED_CANDIDATE_COUNTS)
        self.assertEqual(s["dialogue_ref_counts"], oracle.U21_EXPECTED_DIALOGUE_REFS)
        self.assertEqual(s["total_dialogue_refs"], 356)
        self.assertEqual(s["unique_dialogue_keys"], 200)
        self.assertEqual(s["localization_entries"], 200)
        self.assertEqual(s["localization_empty_cells"], 0)

    def test_case_condition_text(self):
        texts = [c["conditions_text"] for c in self.bar.cases]
        self.assertEqual(
            texts,
            [
                "ChallengeMode() AND FamTableLevel(Op=GreaterOrEqual, Value=4) AND TipAcquired(ID=LustSoul)",
                "ChallengeMode() AND FamTableLevel(Op=GreaterOrEqual, Value=4) AND NOT TipAcquired(ID=LustSoul)",
                "ChallengeMode()",
                "GameLevel Equal 1 (Value omitted->1)",
                "GameLevel Equal 2",
                "GameLevel Equal 3 AND TipAcquired(ID=Memo010) AND EverAcquiredKey(KeyItemID=KEY_SILVER)",
                "GameLevel Equal 3 AND NOT TipAcquired(ID=Memo010) AND EverAcquiredKey(KeyItemID=KEY_SILVER)",
                "GameLevel Equal 3 AND TipAcquired(ID=Memo010) AND NOT EverAcquiredKey(KeyItemID=KEY_SILVER)",
                "GameLevel Equal 3 AND NOT TipAcquired(ID=Memo010) AND NOT EverAcquiredKey(KeyItemID=KEY_SILVER)",
                "GameLevel Equal 4 AND TipAcquired(ID=LustSoul)",
                "GameLevel Equal 4 AND NOT TipAcquired(ID=LustSoul)",
                "DEFAULT",
            ],
        )

    def test_switch_vectors_cover_every_case(self):
        vectors = [
            ({"challenge_mode": True, "fam_table_level": 9, "tips": {"LustSoul"}, "game_level": 9}, 0),
            ({"challenge_mode": True, "fam_table_level": 4, "tips": set(), "game_level": 9}, 1),
            ({"challenge_mode": True, "fam_table_level": 0, "tips": set(), "game_level": 0}, 2),
            ({"challenge_mode": False, "game_level": 1}, 3),
            ({"challenge_mode": False, "game_level": 2}, 4),
            ({"challenge_mode": False, "game_level": 3, "tips": {"Memo010"}, "ever_keys": {"KEY_SILVER"}}, 5),
            ({"challenge_mode": False, "game_level": 3, "tips": set(), "ever_keys": {"KEY_SILVER"}}, 6),
            ({"challenge_mode": False, "game_level": 3, "tips": {"Memo010"}, "ever_keys": set()}, 7),
            ({"challenge_mode": False, "game_level": 3, "tips": set(), "ever_keys": set()}, 8),
            ({"challenge_mode": False, "game_level": 4, "tips": {"LustSoul"}, "ever_keys": set()}, 9),
            ({"challenge_mode": False, "game_level": 4, "tips": set(), "ever_keys": set()}, 10),
            ({"challenge_mode": False, "game_level": 5, "tips": {"Memo010"}, "ever_keys": {"KEY_SILVER"}}, 11),
        ]
        seen = set()
        for state, expected in vectors:
            case = self.bar.select_case(state)
            self.assertEqual(case, expected, state)
            seen.add(case)
        self.assertEqual(seen, set(range(12)))

    def test_case_priority_challenge_mode_wins_over_level(self):
        state = {"challenge_mode": True, "fam_table_level": 2, "tips": set(), "game_level": 1}
        self.assertEqual(self.bar.select_case(state), 2)
        state = {"challenge_mode": True, "fam_table_level": 4, "tips": {"Other"}, "game_level": 4}
        self.assertEqual(self.bar.select_case(state), 1)
        state = {"challenge_mode": True, "fam_table_level": 5, "tips": {"LustSoul"}, "game_level": 4}
        self.assertEqual(self.bar.select_case(state), 0)

    def test_each_weight_candidate_has_two_dialogue_commands(self):
        for case in self.bar.cases[:-1]:
            self.assertEqual(len(case["random_exports"]), 1)
            self.assertEqual(len(case["candidates"]), len(case["candidates"]))
            for cand in case["candidates"]:
                self.assertEqual(cand["command_classes"].count("BCS_ChobiCommand_Dialogue"), 2)
                self.assertEqual(len(cand["dialogue_keys"]), 2)
            picked = self.bar.choose_candidate(case["order"], 0)
            self.assertIsNotNone(picked)
            self.assertEqual(len(picked["dialogue_keys"]), 2)
            self.assertEqual(len(set(picked["dialogue_keys"])), 2)

    def test_default_case_has_no_dialogue_pool(self):
        default = self.bar.cases[-1]
        self.assertTrue(default["is_default"])
        self.assertEqual(default["candidates"], [])
        self.assertEqual(default["dialogue_keys"], [])
        self.assertEqual(self.bar.choose_candidate(11, 0), None)
        self.assertEqual(
            [e["class"] for e in default["extra_commands"]],
            ["BCS_ChobiCommand_PlaySearchFamAnim", "CBS_Command_Wait", "BCS_ChobiCommand_FadeIn"],
        )

    def test_localization_covers_all_keys_in_all_languages(self):
        loc = self.ev.json(oracle.BAR_TALK_LOC)
        langs = loc["languages"]
        self.assertEqual(len(langs), 15)
        self.assertEqual(
            langs,
            ["ja", "en", "zh-hans", "zh-hant", "ko", "fr", "de", "pl", "ru", "pt-br", "es", "es-419", "it", "tr", "th"],
        )
        entries = {e["key"]: e["texts"] for e in loc["entries"]}
        keys = {k for case in self.bar.cases for k in case["dialogue_keys"]}
        self.assertEqual(set(entries), keys)
        for key, texts in entries.items():
            for lang in langs:
                self.assertTrue(str(texts.get(lang, "")).strip(), "%s/%s empty" % (key, lang))

    def test_compare_ops(self):
        self.assertTrue(oracle.compare_op("GreaterOrEqual", 4, 4))
        self.assertFalse(oracle.compare_op("GreaterOrEqual", 3, 4))
        self.assertTrue(oracle.compare_op("ECBS_CompareOp::Equal", 2, 2))
        self.assertTrue(oracle.compare_op(None, 1, 1))
        self.assertFalse(oracle.compare_op("Less", 2, 2))
        with self.assertRaises(oracle.OracleError):
            oracle.compare_op("Bogus", 1, 1)


class SimpleRuleTests(unittest.TestCase):
    def test_u01_can_resume_vectors(self):
        cases = [
            (oracle.SaveGate(False, 99, True), False),
            (oracle.SaveGate(True, 6, True), False),
            (oracle.SaveGate(True, 7, False), False),
            (oracle.SaveGate(True, 7, True), True),
            (oracle.SaveGate(True, 100, True), True),
        ]
        for gate, expected in cases:
            self.assertEqual(oracle.can_resume_from_save(gate), expected, gate)
        self.assertFalse(oracle.search_resumed(False))
        self.assertTrue(oracle.search_resumed(True))

    def test_u04_vectors(self):
        self.assertTrue(oracle.required_souls_satisfied([], {}))
        self.assertFalse(oracle.required_souls_satisfied(["a"], {"a": 0}))
        self.assertTrue(oracle.required_souls_satisfied(["a", "b"], {"a": 1, "b": 9}))
        soul = {"enabled": True, "acquired_count": 0, "allow_duplicate": False, "base_required_coin": 120}
        self.assertFalse(oracle.can_acquire_soul_gate(None, 999))
        self.assertFalse(oracle.can_acquire_soul_gate({**soul, "enabled": False}, 999))
        self.assertFalse(oracle.can_acquire_soul_gate(soul, 119))
        self.assertTrue(oracle.can_acquire_soul_gate(soul, 120))
        self.assertTrue(oracle.can_acquire_soul_gate(soul, 90, 0.75))
        self.assertFalse(oracle.can_acquire_soul_gate({**soul, "acquired_count": 1}, 999))
        self.assertTrue(oracle.can_acquire_soul_gate({**soul, "acquired_count": 1, "allow_duplicate": True}, 999))
        self.assertTrue(oracle.can_acquire_soul_gate({**soul, "base_required_coin": -5}, 0))

    def test_u06_vectors_and_script_counts(self):
        ev = oracle.Evidence(REPO_ROOT)
        data = oracle.validate_u06_data(ev)
        self.assertEqual(data["SetFamInRoom"]["instances"], 5)
        self.assertEqual(data["SetFamInRoom"]["propertyless_default_false"], 3)
        self.assertEqual(data["SetFamInRoom"]["bInRoom_true"], 2)
        self.assertEqual(data["SetPlayerInFamRoom"]["instances"], 3)
        self.assertEqual(data["SetPlayerInFamRoom"]["propertyless_default_false"], 2)
        self.assertEqual(data["SetPlayerInFamRoom"]["bInRoom_true"], 1)
        state = oracle.RoomState()
        oracle.set_fam_in_room(state, oracle.effective_room_command_flag({"bInRoom": True}))
        self.assertTrue(oracle.cond_fam_in_room(state))
        oracle.set_fam_in_room(state, oracle.effective_room_command_flag({}))
        self.assertFalse(oracle.cond_fam_in_room(state))
        oracle.set_player_in_fam_room(state, True)
        self.assertTrue(state.player_in_fam_room)
        self.assertFalse(state.fam_in_room)

    def test_u09_vectors(self):
        s = oracle.SearchCountState(widget_124=6, stat_204=5, stat_208=3)
        self.assertTrue(oracle.update_search_display(s))
        self.assertEqual((s.count_74, s.count_78), (3, 3))
        self.assertEqual(oracle.clamp_int(-1, 1, 5), 1)
        s2 = oracle.SearchCountState(widget_124=0, stat_204=0, stat_208=1)
        oracle.update_search_display(s2)
        self.assertEqual(s2.count_74, 1)
        s2.skip_next_159 = True
        self.assertFalse(oracle.reduce_search_count(s2))
        self.assertFalse(s2.skip_next_159)
        self.assertEqual(s2.count_78, 1)
        self.assertTrue(oracle.reduce_search_count(s2))
        self.assertEqual(s2.count_78, 0)
        self.assertFalse(oracle.is_can_search(s2))
        self.assertFalse(oracle.force_end_search(s2))
        s3 = oracle.SearchCountState(count_78=2)
        self.assertTrue(oracle.force_end_search(s3))
        self.assertEqual(s3.count_78, 0)
        self.assertEqual(s3.broadcasts, ["sm+0x80", "sm+0xa0"])
        self.assertEqual(oracle.save_1cc_clamp(7, -3), 4)
        self.assertEqual(oracle.save_1cc_clamp(-5, 2), 0)
        self.assertEqual(oracle.save_1cc_clamp(3, 4), 5)

    def test_u20_vectors(self):
        state = oracle.KeyReturnState(return_list_ids={"KEY_SILVER", "KEY_GOLD"})
        self.assertFalse(oracle.return_key_item_on_current_win(state, "KEY_OTHER"))
        self.assertTrue(oracle.return_key_item_on_current_win(state, "KEY_SILVER"))
        self.assertEqual(state.grant_calls, ["KEY_SILVER"])
        self.assertEqual(state.queued_returns, ["KEY_SILVER"])
        self.assertTrue(oracle.return_key_item_on_current_win(state, "KEY_SILVER"))
        self.assertEqual(len(state.grant_calls), 1)
        self.assertTrue(oracle.key_items_return_on_win(state))
        empty = oracle.KeyReturnState(return_list_ids={"KEY_GOLD"})
        self.assertFalse(oracle.key_items_return_on_win(empty))


class CliTests(unittest.TestCase):
    def test_cli_reports_pass(self):
        proc = subprocess.run(
            [sys.executable, str(TOOLS / "p06_47_oracle.py"), "--root", str(REPO_ROOT)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("RESULT: PASS", proc.stdout)
        self.assertIn("vectors total: 40", proc.stdout)

    def test_run_all_vectors_total(self):
        result = oracle.run_all(REPO_ROOT)
        self.assertTrue(result["result"]["pass"])
        self.assertEqual(result["result"]["vectors_total"], 40)


if __name__ == "__main__":
    unittest.main(verbosity=2)
