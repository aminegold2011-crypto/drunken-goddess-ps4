#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Invariant tests for the p15 agent-34 B-T29 ending-trigger static closure.

Run from the repository root:

  python tests/gameplay/test_p15_agent34_ending_closure.py -v
  python -m unittest discover -s tests/gameplay -p "test_p15_agent34_ending_closure.py" -v

Offline and deterministic: reads only the committed derived evidence JSON,
committed repo inputs and the pure standard-library tool module (no pefile /
capstone / original exe needed; ``--check --verify-exe`` is the optional deep
exe re-scan mode).
"""
from __future__ import annotations

import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOL_PATH = REPO_ROOT / "tools" / "gameplay" / "p15_agent34_ending_closure.py"
EVIDENCE_PATH = REPO_ROOT / "analysis" / "gameplay" / "p15_agent34_ending_closure.json"

E01_FILE = "Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending_01.uasset"
E02_FILE = "Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending_02.uasset"
EBASE_FILE = "Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending.uasset"
BUST_FILE = "Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset"
WBK_FILE = "Bacchus/Gameplay/MainGame/State/ED/WB_Ending_Kari.uasset"
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064


def load_module():
    spec = importlib.util.spec_from_file_location("p15_agent34_ending_closure", TOOL_PATH)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_json(path: Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


MOD = load_module()
EVIDENCE = load_json(EVIDENCE_PATH)


class EvidenceCoreTests(unittest.TestCase):
    def test_offline_check_passes(self):
        self.assertEqual(MOD.check_evidence(EVIDENCE), [])

    def test_cli_offline_check_passes(self):
        proc = subprocess.run(
            [sys.executable, str(TOOL_PATH), "--check"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=120,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("[p15-a34] check OK", proc.stdout)
        self.assertNotIn("--verify-exe", proc.stdout)

    def test_schema_and_self_digest(self):
        self.assertEqual(EVIDENCE["schema"], MOD.SCHEMA)
        self.assertEqual(EVIDENCE["task"], "p15")
        self.assertEqual(EVIDENCE["helper"], "agent-34")
        self.assertEqual(EVIDENCE["slice"], "B-T29-BLUEPRINT-ENDING-TRIGGER")
        self.assertEqual(EVIDENCE["self_digest"], MOD.compute_self_digest(EVIDENCE))
        self.assertTrue(EVIDENCE["self_digest"].startswith("sha256:"))

    def test_self_digest_detects_tampering(self):
        for mutate in (
            lambda d: d["classification"].__setitem__("verdict", "tampered"),
            lambda d: d["state_graph"]["next_state_links"].__setitem__("Start", "Ending_01"),
            lambda d: d["package_scan"].__setitem__("import_match_count", 53),
            lambda d: d["inputs"]["state_probe"].__setitem__("loaded_count", 30),
        ):
            bad = copy.deepcopy(EVIDENCE)
            mutate(bad)
            errs = MOD.check_evidence(bad)
            self.assertTrue(any("self_digest mismatch" in e for e in errs), errs)

    def test_input_provenance(self):
        sp = EVIDENCE["inputs"]["state_probe"]
        self.assertEqual((sp["requested_count"], sp["loaded_count"], sp["failed_count"]), (31, 31, 0))
        self.assertEqual(sp["schema"], "dgps4.state_probe/1")
        self.assertEqual(sp["engine"], {"egame": "GAME_UE5_8"})
        self.assertEqual(sp["sha256"], "c73b378f6928b13abe7468fc776ab9692ecf78eef485d88d5aaad5cbb4a3eb26")
        self.assertEqual(sp["size"], 2540213)
        self.assertEqual(len(sp["asset_files"]), 31)
        im = EVIDENCE["inputs"]["import_scan"]
        self.assertEqual(im["schema"], "dgps4.agent34_import_scan/1")
        self.assertEqual(im["pattern"], "GA_MainGameState_|WB_Ending")
        self.assertEqual((im["packages_scanned"], im["packages_failed"]), (4201, 0))
        self.assertEqual((im["import_match_count"], im["name_match_count"]), (54, 28))
        self.assertEqual(im["sha256"], "546e0273c49f338f49c9e865e94d0962d00a9d7b147815be825a65d8bac9f300")
        self.assertEqual(im["size"], 43423)
        exe = EVIDENCE["inputs"]["shipping_exe"]
        self.assertEqual(exe["label"], "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
        self.assertEqual((exe["sha256"], exe["size"]), (EXE_SHA256, EXE_SIZE))
        self.assertEqual(exe["image_base"], "0x140000000")

    def test_committed_repo_inputs_unchanged(self):
        for rel, meta in EVIDENCE["inputs"]["repo_inputs"].items():
            path = REPO_ROOT / rel
            self.assertTrue(path.exists(), rel)
            data = path.read_bytes()
            self.assertEqual(len(data), meta["size"], rel)
            self.assertEqual(MOD.sha256_bytes(data), meta["sha256"], rel)


class PackageAndIostoreTests(unittest.TestCase):
    def test_iostore_inventory(self):
        inv = EVIDENCE["iostore_inventory"]
        self.assertEqual(inv["total_packages"], 4201)
        self.assertEqual(inv["type_counts"], {"uasset": 4179, "umap": 22})
        self.assertEqual(inv["thumbnail_count"], 11)
        self.assertEqual(
            inv["thumbnail_names"], [f"T_ENDING_{n:03d}" for n in range(0, 110, 10)]
        )
        self.assertEqual(inv["ending_related_count"], 16)
        self.assertEqual(len(inv["ending_related_packages"]), 16)
        self.assertIn("/Game/Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending_01", inv["ending_related_packages"])
        self.assertIn("/Game/Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending_02", inv["ending_related_packages"])
        self.assertIn("/Game/Bacchus/Gameplay/MainGame/State/ED/WB_Ending_Kari", inv["ending_related_packages"])

    def test_exhaustive_import_scan(self):
        ps = EVIDENCE["package_scan"]
        self.assertEqual((ps["packages_scanned"], ps["packages_failed"]), (4201, 0))
        self.assertEqual((ps["import_match_count"], ps["name_match_count"]), (54, 28))
        self.assertEqual(len(ps["imports"]), 54)
        self.assertEqual(len(ps["name_matches"]), 28)
        self.assertEqual(ps["importers_count"], 19)
        self.assertEqual(sum(ps["importers"].values()), 54)
        self.assertEqual(ps["importers"][E01_FILE], 4)
        self.assertEqual(ps["importers"][E02_FILE], 2)
        self.assertEqual(ps["importers"][BUST_FILE], 4)

    def test_dead_ending_prefab_zero_external_importers(self):
        ps = EVIDENCE["package_scan"]
        ti = ps["ending_target_imports"]
        for label, self_file in (("Ending_01", E01_FILE), ("Ending_02", E02_FILE)):
            entry = ti[label]
            self.assertEqual(entry["class_importers"], [], label)
            self.assertEqual(entry["cdo_importers"], [], label)
            self.assertEqual(entry["all_importers"], [], label)
            self.assertEqual(entry["external_importers"], [], label)
        for row in ps["imports"]:
            full = str(row.get("full") or row.get("path") or row.get("name") or "")
            self.assertNotIn("GA_MainGameState_Ending_01", full)
            self.assertNotIn("GA_MainGameState_Ending_02", full)
        self.assertEqual(ps["ending_01_02_name_hits_outside_self"], [])
        hits = [m for m in ps["name_matches"] if "GA_MainGameState_Ending_01" in " ".join(m["names"])]
        self.assertEqual([m["file"] for m in hits], [E01_FILE])
        hits2 = [m for m in ps["name_matches"] if "GA_MainGameState_Ending_02" in " ".join(m["names"])]
        self.assertEqual([m["file"] for m in hits2], [E02_FILE])

    def test_base_ending_and_wb_kari_importers(self):
        ti = EVIDENCE["package_scan"]["ending_target_imports"]
        self.assertEqual(ti["Ending"]["class_importers"], [E01_FILE, E02_FILE])
        self.assertEqual(ti["Ending"]["cdo_importers"], [E01_FILE, E02_FILE])
        self.assertEqual(ti["Ending"]["external_importers"], [E01_FILE, E02_FILE])
        self.assertEqual(ti["WB_Ending_Kari"]["class_importers"], [E01_FILE, BUST_FILE])
        self.assertEqual(ti["WB_Ending_Kari"]["cdo_importers"], [E01_FILE, BUST_FILE])
        self.assertEqual(ti["WB_Ending_Kari"]["external_importers"], [E01_FILE, BUST_FILE])

    def test_non_state_name_matches(self):
        self.assertEqual(
            EVIDENCE["package_scan"]["non_state_name_match_files"],
            sorted(
                [
                    "Bacchus/Art/PostProcess/LevelLook/DA_LevelLook_L4.uasset",
                    "Bacchus/Art/UI/Ending/WB_Ending.uasset",
                    "Bacchus/EventScript/Search/CS_Search_DoorToBar.uasset",
                    "Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch.uasset",
                    "Bacchus/Gameplay/Character/Player/BP_Drinker_Player.uasset",
                    "Bacchus/Gameplay/MainGame/State/ED/WB_Ending_Kari.uasset",
                ]
            ),
        )


class StateGraphTests(unittest.TestCase):
    def test_22_states_and_10_next_state_links(self):
        sg = EVIDENCE["state_graph"]
        self.assertEqual(sg["state_count"], 22)
        self.assertEqual(sg["next_state_link_count"], 10)
        self.assertEqual(
            sg["next_state_links"],
            {
                "Start": "PlayDrinkToBoard",
                "PlayDrinkToBoard": "ShuffleDrinksOnBoard",
                "ShuffleDrinksOnBoard": "SelectTrickCard",
                "SelectTrickCard": "SelectGlassPlayer",
                "SelectedGlassBoth": "DrawCard",
                "DrawCard": "SuggestChangeRules",
                "SuggestChangeRules": "PlayDrinkToBoard",
                "ChoiseSkillItem": "SuggestChangeRules",
                "ReduceAlcohol": "PlayDrinkToBoard",
                "CustomDeck": "1stCheers",
            },
        )
        self.assertTrue(all(sg["import_scan_matches_outbound_links"].values()))
        self.assertEqual(len(sg["import_scan_matches_outbound_links"]), 22)
        self.assertEqual(
            sorted(sg["states_without_outbound_links"]),
            ["BustBoth", "Ending", "Ending_01", "Ending_02", "GameOver"],
        )

    def test_object_const_links(self):
        self.assertEqual(
            EVIDENCE["state_graph"]["object_const_links"],
            {
                "1stCheers": ["SelectGlassBartender"],
                "BustBartender": ["ChoiseSkillItem"],
                "BustPlayer": ["ChoiseSkillItem", "GameOver"],
                "Cheer": ["BustBartender", "BustBoth", "BustPlayer"],
                "CoinFlip": ["SelectGlassBartender", "SelectGlassPlayer"],
                "SelectGlassBartender": ["SelectGlassPlayer", "SelectedGlassBoth"],
                "SelectGlassPlayer": ["SelectGlassBartender"],
                "SelectedGlassBoth": ["Cheer"],
                "ShuffleDrinksOnBoard": ["SelectTrickCard"],
            },
        )

    def test_ending_states_have_no_inbound_or_outbound_links(self):
        sg = EVIDENCE["state_graph"]
        for sid in ("Ending", "Ending_01", "Ending_02"):
            self.assertEqual(sg["ending_state_inbound_links"][sid], [], sid)
            self.assertEqual(
                sg["ending_state_outbound_links"][sid], {"next": None, "object_const": []}, sid
            )
        for s in sg["states"]:
            if s["id"] in ("Ending", "Ending_01", "Ending_02"):
                self.assertIsNone(s["next_state_ability_class_raw"], s["id"])
                self.assertIsNone(s["next_state_target"], s["id"])
                self.assertEqual(s["outbound_targets"], [], s["id"])
                expected_imports = ["Ending"] if s["id"] in ("Ending_01", "Ending_02") else []
                self.assertEqual(s["imported_state_targets"], expected_imports, s["id"])

    def test_ending_cdo_fields_and_counts(self):
        states = {s["id"]: s for s in EVIDENCE["state_graph"]["states"]}
        self.assertEqual((states["Ending"]["ending_id"], states["Ending"]["ending_name"]), (-1, None))
        self.assertEqual((states["Ending_01"]["ending_id"], states["Ending_01"]["ending_name"]), (1, "敗北"))
        self.assertEqual((states["Ending_02"]["ending_id"], states["Ending_02"]["ending_name"]), (2, "通常勝利"))
        self.assertEqual(
            (states["Ending"]["export_count"], states["Ending"]["function_count"], states["Ending"]["script_expressions"]),
            (3, 1, 21),
        )
        self.assertEqual(
            (states["Ending_01"]["export_count"], states["Ending_01"]["function_count"], states["Ending_01"]["script_expressions"]),
            (4, 2, 14),
        )
        self.assertEqual(
            (states["Ending_02"]["export_count"], states["Ending_02"]["function_count"], states["Ending_02"]["script_expressions"]),
            (2, 0, 0),
        )
        for sid in ("Ending", "Ending_01", "Ending_02"):
            self.assertTrue(states[sid]["is_ending_state"])

    def test_inheritance_importers_only_ending_children(self):
        self.assertEqual(
            EVIDENCE["state_graph"]["ending_base_class_importers_from_inheritance"],
            [E01_FILE, E02_FILE],
        )


class BlueprintEndingTests(unittest.TestCase):
    def test_blueprint_parents(self):
        bea = EVIDENCE["blueprint_ending_assets"]
        self.assertEqual(bea["Ending"]["parent"], "BCS_MainGameStateAbility")
        self.assertEqual(bea["Ending_01"]["parent"], "GA_MainGameState_Ending_C")
        self.assertEqual(bea["Ending_02"]["parent"], "GA_MainGameState_Ending_C")
        self.assertEqual(EVIDENCE["wb_ending_kari"]["parent"], "UserWidget")
        self.assertEqual(EVIDENCE["probe_aux_assets"]["WB_Ending"]["parent"], "BCS_EndingWidget")

    def test_ending_get_display_text(self):
        end = EVIDENCE["blueprint_ending_assets"]["Ending"]
        self.assertEqual(end["ending_id"], -1)
        self.assertIsNone(end["ending_name"])
        gdt = end["get_display_text"]
        self.assertEqual(gdt["format_key"], "976ECF63436FBECE0BE87BA4FB1E4DC1")
        self.assertEqual(gdt["format_source"], "ED:{ID}-{Name}")
        self.assertEqual(gdt["format_arguments_ordered"], ["Name", "ID"])
        self.assertEqual(gdt["script_expression_count"], 21)
        self.assertEqual(gdt["kismet_count"], 21)

    def test_ending_01_dead_blueprint_flow(self):
        e01 = EVIDENCE["blueprint_ending_assets"]["Ending_01"]
        self.assertEqual((e01["ending_id"], e01["ending_name"]), (1, "敗北"))
        self.assertEqual((e01["export_count"], e01["function_count"], e01["script_expressions"]), (4, 2, 14))
        ug = e01["ubergraph"]
        self.assertEqual(ug["kismet_count"], 11)
        self.assertEqual(ug["create_wb_ending_kari"]["count"], 1)
        self.assertEqual(ug["create_wb_ending_kari"]["kismet_indices"], [1])
        self.assertIn("WB_Ending_Kari.WB_Ending_Kari_C", ug["create_wb_ending_kari"]["target_object_const"])
        self.assertEqual(ug["set_ending_id"]["count"], 1)
        self.assertEqual(ug["set_ending_id"]["kismet_indices"], [2])
        self.assertIn("self.Ending ID", ug["set_ending_id"]["value_source"])
        self.assertEqual(ug["message_text_key"], "D7C4F3C04187C6B2839848BE2A35306E")
        self.assertTrue(ug["message_source_string"].startswith("アハハハハ"))
        self.assertEqual(ug["set_message_count"], 1)
        self.assertEqual(ug["add_to_player_screen_count"], 1)
        self.assertEqual(ug["calls_parent_k2_activate_ability_count"], 1)
        self.assertIn("ExecuteUbergraph_GA_MainGameState_Ending_01", e01["k2_activate_ability"]["calls"][0])

    def test_ending_02_is_empty_blueprint(self):
        e02 = EVIDENCE["blueprint_ending_assets"]["Ending_02"]
        self.assertEqual((e02["ending_id"], e02["ending_name"]), (2, "通常勝利"))
        self.assertEqual((e02["export_count"], e02["function_count"], e02["script_expressions"]), (2, 0, 0))
        self.assertEqual(e02["functions"], [])
        self.assertEqual(e02["export_names"], ["GA_MainGameState_Ending_02_C", "Default__GA_MainGameState_Ending_02_C"])
        self.assertIs(e02["has_functions"], False)

    def test_wb_ending_kari_flow(self):
        wb = EVIDENCE["wb_ending_kari"]
        self.assertEqual(wb["class_name"], "WB_Ending_Kari_C")
        self.assertEqual((wb["export_count"], wb["function_count"]), (17, 3))
        self.assertEqual(wb["textblock_widgets"], ["TextBlock_EndingID", "TextBlock_EndingMessage"])
        self.assertTrue(wb["has_end_id_textblock"])
        self.assertTrue(wb["has_end_message_textblock"])
        self.assertEqual([f["name"] for f in wb["functions"]], ["Construct", "ExecuteUbergraph_WB_Ending_Kari", "To GameOver"])
        flow = wb["flow"]
        self.assertTrue(flow["creates_wb_game_over"])
        self.assertEqual(flow["run_script_relative"], "Battle/CS_Battle_GameOver")
        self.assertEqual(flow["format_text_key"], "A277EB524F4944BE08AEC28EB59328A1")
        self.assertEqual(flow["format_text_source"], "Ending ID {ID}")
        self.assertEqual(flow["format_arg_name"], "ID")
        self.assertEqual(flow["set_text_targets_ordered"], ["TextBlock_EndingID", "TextBlock_EndingMessage"])
        self.assertEqual(flow["delay_seconds"], 5.0)
        self.assertTrue(flow["achieve_ending_call"])
        self.assertEqual(flow["subsystem_class"], "BCS_PlayerProgressSubsystem")
        self.assertEqual(flow["virtual_functions"], ["RemoveFromParent", "To GameOver", "SetText"])

    def test_bust_bartender_direct_ending_presentation(self):
        bust = EVIDENCE["bust_bartender_direct_ending"]
        self.assertEqual(bust["ending_ids_created"], [5, 6])
        self.assertEqual(
            [
                (c["create_kismet_index"], c["set_ending_id_kismet_index"], c["add_to_player_screen_kismet_index"], c["ending_id"])
                for c in bust["wb_ending_kari_creations"]
            ],
            [(290, 291, 292, 5), (294, 295, 296, 6)],
        )
        self.assertEqual(bust["followup_widget_create"]["kismet_index"], 298)
        self.assertTrue(bust["followup_widget_create"]["target"].endswith("WB_Choise.WB_Choise_C"))
        self.assertIs(bust["direct_presentation_bypasses_ending_01_02"], True)
        self.assertEqual((bust["kismet_count"], bust["script_expression_count"]), (334, 334))

    def test_aux_probe_assets(self):
        aux = EVIDENCE["probe_aux_assets"]
        self.assertEqual((aux["WB_Ending"]["export_count"], aux["WB_Ending"]["function_count"]), (26, 0))
        self.assertEqual(aux["DA_MainGameRule"]["ending_named_properties"], [])
        self.assertEqual(len(aux["DA_MainGameRule"]["cdo_property_names"]), 21)
        self.assertEqual(aux["CS_Battle_GameOver"]["export_count"], 20)
        self.assertEqual(aux["CS_Battle_GameOver"]["first_export_name"], "BCS_ChobiCommand_AchieveEnding_0")
        self.assertEqual(aux["T_ENDING_000"]["first_export_type"], "Texture2D")
        self.assertEqual(aux["DA_StaffRoll_Ending"]["first_export_type"], "BCS_StaffRollDataAsset")
        self.assertEqual(aux["DT_StaffRoll_Ending"]["first_export_type"], "DataTable")


class EventScriptEndingTests(unittest.TestCase):
    def setUp(self):
        self.ev = EVIDENCE["event_script_ending"]
        self.scripts = {s["ending_id"]: s for s in self.ev["scripts"]}

    def test_eleven_ending_scripts_ids_one_to_eleven(self):
        self.assertEqual(self.ev["scripts_with_ending_commands"], 11)
        self.assertEqual(self.ev["ending_ids"], list(range(1, 12)))
        self.assertEqual(
            self.ev["command_counts"],
            {
                "BCS_ChobiCommand_AchieveEnding": 11,
                "BCS_ChobiCommand_ShowEnding": 11,
                "BCS_ChobiCommand_HideEnding": 11,
            },
        )
        self.assertEqual(self.ev["scripts"][0]["script"], "Battle/CS_Battle_GameOver")
        self.assertEqual(self.ev["scripts"][0]["ending_id"], 1)

    def test_thumbnail_and_text_key_mapping(self):
        for eid, s in self.scripts.items():
            n = (eid - 1) * 10
            thumb = f"T_ENDING_{n:03d}"
            key = f"END_{n:03d}"
            self.assertEqual(s["show"]["thumbnail_name"], thumb)
            self.assertTrue(s["show"]["thumbnail"].endswith(f"/{thumb}.{thumb}"))
            self.assertEqual(s["show"]["name"]["key"], key)
            self.assertEqual(s["show"]["voice"]["key"], key + "_VOICE")
            self.assertEqual(s["show"]["name"]["table_id"], "DA_LocalizeTextData_EndingCall")
            self.assertIn(s["show"]["heading"]["key"], MOD.ENDING_HEADING_KEYS)
            self.assertEqual(s["show"]["heading"]["table_id"], "DA_LocalizeTextData_EndingCall")
            self.assertEqual(self.ev["ending_id_to_thumbnail"][str(eid)], thumb)
            self.assertEqual(self.ev["ending_id_to_keys"][str(eid)]["name"], key)

    def test_ending_02_is_nested_in_if_else_branch(self):
        s = self.scripts[3]
        self.assertEqual(s["script"], "Event/EVENT_END02/CS_EVENT_END02_00")
        self.assertEqual(s["exec_positions"], {"AchieveEnding": None, "ShowEnding": None, "HideEnding": None})
        for cls in ("AchieveEnding", "ShowEnding", "HideEnding"):
            ctx = s["exec_contexts"][cls]
            self.assertEqual(ctx["kind"], "nested")
            self.assertEqual(ctx["top_level_parent_exec_position"], 32)
            self.assertEqual(ctx["top_level_parent"]["class_name"], "CBS_Command_If")
            self.assertEqual(ctx["top_level_parent"]["name"], "CBS_Command_If_1")
            self.assertEqual(len(ctx["branch_path"]), 1)
            self.assertEqual(ctx["branch_path"][0]["branch_property"], "ElseCommands")
        self.assertEqual(
            [s["exec_contexts"][c]["branch_path"][0]["branch_index"] for c in ("AchieveEnding", "ShowEnding", "HideEnding")],
            [107, 108, 112],
        )

    def test_other_scripts_have_top_level_ordered_commands(self):
        for eid, s in self.scripts.items():
            if eid == 3:
                continue
            pos = s["exec_positions"]
            self.assertIsInstance(pos["AchieveEnding"], int, eid)
            self.assertIsInstance(pos["ShowEnding"], int, eid)
            self.assertIsInstance(pos["HideEnding"], int, eid)
            self.assertLess(pos["AchieveEnding"], pos["ShowEnding"], eid)
            self.assertLess(pos["ShowEnding"], pos["HideEnding"], eid)
            for cls in ("AchieveEnding", "ShowEnding", "HideEnding"):
                self.assertEqual(s["exec_contexts"][cls]["kind"], "top_level", (eid, cls))

    def test_event_conditions(self):
        self.assertEqual(
            self.ev["condition_counts"],
            {
                "BCS_ChobiCondition_EndingReachedThisRun": 8,
                "BCS_ChobiCondition_EndingAchieved": 6,
                "BCS_ChobiCondition_OneNightEnding": 1,
            },
        )
        self.assertEqual(len(self.ev["conditions"]), 15)

    def test_no_blueprint_ending_references_in_event_scripts(self):
        terms = self.ev["term_occurrences_in_decoded_json"]
        for term in (
            "GA_MainGameState_Ending",
            "GA_MainGameState_Ending_01",
            "GA_MainGameState_Ending_02",
            "WB_Ending_Kari",
            "WB_Ending",
        ):
            self.assertEqual(terms[term], 0, term)
        self.assertEqual(terms["GA_MainGameState_"], 4)
        self.assertEqual(self.ev["ending_blueprint_ref_strings"], [])
        refs = self.ev["non_ending_state_ref_strings"]
        self.assertEqual(len(refs), 1)
        self.assertIn("GA_MainGameState_Start", refs[0])

    def test_localization_table(self):
        loc = self.ev["localization"]
        self.assertEqual(loc["key_count"], 26)
        self.assertEqual(loc["keys"], MOD.EXPECTED_ENDING_KEYS)
        self.assertEqual(loc["language_count"], 15)
        self.assertEqual(
            loc["languages"],
            ["ja", "en", "zh-hans", "zh-hant", "ko", "fr", "de", "pl", "ru", "pt-br", "es", "es-419", "it", "tr", "th"],
        )
        self.assertTrue(loc["all_keys_have_language_count"])
        self.assertEqual(self.ev["script_keys_missing_from_localization"], [])
        self.assertEqual(
            loc["heading_samples_first_two_languages"]["END_HEADING_BAD"],
            ["BAD END", "BAD END"],
        )
        self.assertEqual(
            loc["heading_samples_first_two_languages"]["END_HEADING_TRUE_Q"],
            ["TRUE END?", "TRUE END?"],
        )

    def test_cs_battle_gameover_fresh_probe_crosscheck(self):
        cc = self.ev["cs_battle_gameover_probe_crosscheck"]
        self.assertIs(cc["matched"], True)
        self.assertEqual(len(cc["fresh_state_probe_commands"]), 3)
        self.assertEqual(
            [c["class_name"] for c in cc["fresh_state_probe_commands"]],
            [
                "BCS_ChobiCommand_AchieveEnding",
                "BCS_ChobiCommand_HideEnding",
                "BCS_ChobiCommand_ShowEnding",
            ],
        )
        self.assertEqual(cc["fresh_state_probe_commands"][0]["numeric_values"], {"EndingID": 1})


class ExeStaticTests(unittest.TestCase):
    def setUp(self):
        self.exe = EVIDENCE["exe_analysis"]

    def test_exe_absent_blueprint_ending_strings(self):
        self.assertEqual(len(self.exe["absent_strings"]), len(MOD.ABSENT_STRING_PROBES))
        for row in self.exe["absent_strings"]:
            self.assertEqual((row["ascii_count"], row["utf16_count"]), (0, 0), row["probe"])
        self.assertEqual(EVIDENCE["classification"]["evidence_summary"]["exe_blueprint_ending_string_hits"], 0)

    def test_exe_present_native_ending_strings(self):
        self.assertEqual(
            self.exe["present_strings"],
            {
                "AchieveEnding": {"ascii": ["0x1478d1270"], "utf16": ["0x147840b34", "0x14785e5d2"]},
                "ShowEnding": {"ascii": [], "utf16": ["0x147867694", "0x147881b62", "0x1479393e8"]},
                "HideEnding": {"ascii": [], "utf16": ["0x14784a2c4", "0x1478662ca", "0x147938fa0"]},
                "NextStateAbilityClass": {"ascii": ["0x1478d3960"], "utf16": []},
                "TransitionToNextState": {"ascii": ["0x1478d2d38"], "utf16": []},
                "GetDisplayText": {
                    "ascii": ["0x147579b70", "0x147579bf8"],
                    "utf16": ["0x147579b10", "0x147579b80"],
                },
            },
        )
        cmds = self.exe["ending_command_class_strings"]
        self.assertEqual(
            {k: len(v["utf16"]) for k, v in cmds.items()},
            {
                "BCS_ChobiCommand_AchieveEnding": 2,
                "BCS_ChobiCommand_ShowEnding": 2,
                "BCS_ChobiCommand_HideEnding": 2,
            },
        )
        self.assertTrue(all(v["ascii"] == [] for v in cmds.values()))

    def test_exe_anchors_and_e8_callers(self):
        self.assertEqual(
            self.exe["anchors"],
            {
                "transition_to_next_state": "0x144e03940",
                "transition_resolver": "0x144d38f20",
                "resolver_exec_thunk": "0x144ccea50",
                "achieve_ending_impl": "0x144e051a0",
                "achieve_ending_exec_thunk": "0x144d1ab70",
                "achieve_ending_command_wrapper": "0x144d72190",
                "show_ending": "0x144d86610",
                "hide_ending": "0x144d7f010",
            },
        )
        e8 = self.exe["e8_callers"]
        self.assertEqual(e8["transition_resolver_0x144d38f20"], ["0x144ccec85", "0x144e03a45"])
        self.assertEqual(e8["achieve_ending_impl_0x144e051a0"], ["0x144d1abde", "0x144d72391"])
        for key in (
            "transition_to_next_state_0x144e03940",
            "resolver_exec_thunk_0x144ccea50",
            "achieve_ending_exec_thunk_0x144d1ab70",
            "achieve_ending_command_wrapper_0x144d72190",
            "show_ending_0x144d86610",
            "hide_ending_0x144d7f010",
        ):
            self.assertEqual(e8[key], [], key)

    def test_exe_qword_vtable_refs(self):
        qw = self.exe["qword_refs"]
        self.assertEqual(qw["show_ending_0x144d86610"], ["0x147881af8"])
        self.assertEqual(qw["hide_ending_0x144d7f010"], ["0x147866260"])
        self.assertEqual(qw["achieve_ending_exec_thunk_0x144d1ab70"], ["0x147919318"])
        self.assertEqual(qw["achieve_ending_command_wrapper_0x144d72190"], ["0x14785e568"])
        self.assertEqual(qw["resolver_exec_thunk_0x144ccea50"], ["0x147852228"])
        self.assertEqual(qw["achieve_ending_impl_0x144e051a0"], [])
        self.assertEqual(qw["transition_to_next_state_0x144e03940"], [])
        self.assertEqual(qw["transition_resolver_0x144d38f20"], [])

    def test_exe_show_hide_rip_string_refs(self):
        srr = self.exe["string_rip_refs"]
        self.assertEqual(srr["show_ending"]["rip_string_ref_count"], 4)
        self.assertEqual(srr["show_ending"]["target_string_vas"], ["0x1479393e8"])
        self.assertEqual(srr["hide_ending"]["rip_string_ref_count"], 2)
        self.assertEqual(srr["hide_ending"]["target_string_vas"], ["0x147938fa0"])

    def test_resolver_and_transition_disasm_facts(self):
        facts = self.exe["disassembly_facts"]
        rf = facts["transition_resolver"]
        self.assertEqual(rf["virtual_lookup"]["vtable_slot_offset"], "0x790")
        self.assertEqual(rf["result_index_check"]["index_global"], "0x14891bb08")
        self.assertEqual(rf["result_flags_check"]["flags_table_global"], "0x14891bb00")
        self.assertEqual(rf["result_flags_check"]["mask"], "0x10200000")
        self.assertEqual(rf["valid_result_call"]["target"], "0x1448dee70")
        self.assertEqual(rf["null_obj_check"]["minus_one_value"], -1)
        self.assertEqual(rf["invalid_result_sets_out_minus_one_at"], "0x144d3900e")
        tf = facts["transition_to_next_state"]
        self.assertEqual(tf["source_state_field"]["offset"], "0x490")
        self.assertEqual(tf["resolver_context_class_global"], "0x1476a4fb0")
        self.assertEqual(tf["resolver_context_class_lea_at"], "0x144e039b0")
        self.assertEqual(tf["resolver_call_at"], "0x144e03a45")
        self.assertEqual(tf["resolver_call_target"], "0x144d38f20")
        self.assertEqual(tf["manager_flag_guard"]["byte_offset"], "0x18d")
        self.assertEqual(tf["manager_flag_guard"]["mask"], 8)
        self.assertEqual(tf["resolver_args"]["stack_arg5_value"], 0)
        self.assertEqual(tf["resolver_args"]["stack_arg6_value"], -1)
        self.assertEqual(tf["tail_jump_vtable_offset"], "0x430")

    def test_thunk_and_achieve_ending_disasm_facts(self):
        facts = self.exe["disassembly_facts"]
        xf = facts["resolver_exec_thunk"]
        self.assertEqual(xf["context_class_global"], "0x1476a4fb0")
        self.assertEqual(xf["context_class_lea_at"], "0x144cceb12")
        self.assertEqual(xf["resolver_call_at"], "0x144ccec85")
        self.assertEqual(xf["resolver_call_target"], "0x144d38f20")
        af = facts["achieve_ending"]
        self.assertEqual(af["exec_thunk"]["call_at"], "0x144d1abde")
        self.assertEqual(af["exec_thunk"]["call_target"], "0x144e051a0")
        self.assertEqual(af["impl_head"]["zero_guard_test_at"], "0x144e051a0")
        self.assertEqual(af["impl_head"]["zero_guard_target"], "0x144e05387")
        wf = af["command_wrapper"]
        self.assertEqual(
            (wf["ending_id_offset"], wf["entry_size"], wf["entry_byte_offset"], wf["entry_id_offset"]),
            ("0x98", "0x38", "0x18", "0x20"),
        )
        self.assertEqual(wf["ending_id_read_at"], "0x144d722b1")
        self.assertEqual(wf["achieve_call_at"], "0x144d72391")
        self.assertEqual(wf["achieve_call_target"], "0x144e051a0")
        self.assertIs(wf["calls_achieve_only_when_entry_found"], True)


class ClassificationTests(unittest.TestCase):
    def test_classification_and_pending_runtime_probe(self):
        cl = EVIDENCE["classification"]
        self.assertEqual(cl["blocker"], "B-T29-BLUEPRINT-ENDING-TRIGGER")
        self.assertEqual(cl["verdict"], "blueprint_ending_abilities_unreachable_dead_assets_in_shipped_build")
        self.assertIs(cl["static_closure"], True)
        self.assertEqual(cl["confidence"], "high_static_runtime_breakpoint_confirmation_pending")
        self.assertEqual(len(cl["shipped_ending_paths"]), 4)
        rp = cl["runtime_pending_probe"]
        self.assertIn("runtime confirmation not performed", rp["status"])
        self.assertEqual(rp["blocker_reference"]["p05_blocker_id"], "B-T29-BLUEPRINT-ENDING-TRIGGER")
        self.assertIn("0x144e051a0", rp["blocker_reference"]["p05_next_probe"])
        joined = " ".join(rp["breakpoints"])
        for addr in ("0x144e051a0", "0x144d86610", "0x144d7f010", "0x144d38f20", "0x144e03940"):
            self.assertIn(addr, joined)
        self.assertTrue(any("Static evidence only" in x for x in cl["limitations"]))

    def test_t29_still_open_in_p05_blocker_source(self):
        p05 = load_json(REPO_ROOT / "analysis" / "gameplay" / "bar_state_machine_recovered.json")
        b = next(x for x in p05["blockers"] if x["id"] == "B-T29-BLUEPRINT-ENDING-TRIGGER")
        self.assertIn("0x144e051a0", b["next_probe"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
