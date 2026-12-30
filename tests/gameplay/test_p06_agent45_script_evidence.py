#!/usr/bin/env python3
"""Deterministic checks for the p06 agent-45 decoded EventScript evidence.

Run from the repository root:

  python tests/gameplay/test_p06_agent45_script_evidence.py -v
  python -m unittest discover -s tests/gameplay -p "test_p06_agent45_script_evidence.py" -v

The tests are stdlib-only and read committed derived artifacts:
analysis/gameplay/p06_agent45_script_evidence.json and
docs/gameplay/p06_agent45_decoded_script_evidence.md.  When the shipping
executable is present in the local cache, the test module also re-runs the
generator with --verify to confirm byte-identical regeneration and exe checks.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOL_DIR = REPO_ROOT / "tools" / "gameplay"
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import p06_agent45_scripts as tool  # noqa: E402

EVIDENCE_PATH = REPO_ROOT / "analysis" / "gameplay" / "p06_agent45_script_evidence.json"
DOC_PATH = REPO_ROOT / "docs" / "gameplay" / "p06_agent45_decoded_script_evidence.md"


def find_nodes(nodes, cls):
    out = []
    tool.walk_nodes(nodes, lambda n: out.append(n) if n["c"] == cls else None)
    return out


def cond_keys(conds):
    return [c["c"] for c in conds]


def tree_of(ev, name):
    return ev["scripts"][name]["tree"]


def prop(node, name, default=None):
    return node.get("props", {}).get(name, default)


def leaf_name(value):
    """Asset reference leaf (last path/dot component) from a cleaned prop value."""
    if isinstance(value, dict) and "asset" in value:
        value = value["asset"]
    return str(value).split("/")[-1].split(".")[-1]


class P06Agent45EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ev = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))

    def test_schema_inputs_and_self_checks(self):
        ev = self.ev
        self.assertEqual(ev["schema"], "dgps4.p06_agent45_script_evidence/1")
        self.assertEqual(ev["generator"], "tools/gameplay/p06_agent45_scripts.py")
        for rel_key in ("decoded_scripts", "search_mode"):
            item = ev["inputs"][rel_key]
            data = (REPO_ROOT / item["path"]).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), item["sha256"], rel_key)
        self.assertEqual(ev["inputs"]["decoded_scripts"]["counts"]["assets"], 126)
        self.assertEqual(ev["inputs"]["decoded_scripts"]["verification"]["mismatch_count"], 0)
        self.assertEqual(ev["ref_integrity"]["export_order_mismatches"], 0)
        self.assertEqual(ev["ref_integrity"]["ref_mismatches"], 0)
        self.assertGreater(ev["ref_integrity"]["refs_checked"], 6000)
        self.assertTrue(all(c["ok"] for c in ev["self_checks"]))
        self.assertEqual(len(ev["self_checks"]), 22)
        self.assertIn("decoded EventScript evidence for search rules", DOC_PATH.read_text(encoding="utf-8"))
        self.assertTrue(ev["exe_byte_checks"]["available"])
        self.assertTrue(ev["exe_byte_checks"]["all_match"])
        self.assertEqual(len(ev["exe_byte_checks"]["checks"]), 24)
        self.assertEqual(len(ev["exe_byte_checks"]["pattern_facts"]), 20)

    def test_confirm_finish_search_cases(self):
        c = self.ev["confirm_finish_search"]
        self.assertEqual(c["root_export"], 43)
        self.assertEqual(c["root_condition"], ["FamInRoom()"])
        self.assertEqual(c["stool_black_belt_text_key"], "SYS_BAR_FAMROOM_STOOL")
        self.assertEqual(len(c["cases"]), 5)
        self.assertEqual([x["case_export"] for x in c["cases"]], [20, 21, 22, 23, 24])
        self.assertEqual([x["run_script"] for x in c["cases"]],
                         ["CS_EVENT_060_00", "CS_EVENT_040_00", "CS_EVENT_070_00",
                          "CS_EVENT_120_00", "CS_Search_FamTalk_Normal"])
        first = c["cases"][0]
        self.assertEqual(cond_keys(first["conditions"]), ["DemoBuild", "HasKey"])
        self.assertEqual(first["conditions"][1]["props"]["KeyItemID"], "KEY_GOLD")
        self.assertFalse(first["reachable"])
        self.assertTrue(first["target_missing"])
        self.assertEqual(c["missing_targets"], ["CS_EVENT_060_00"])
        second = c["cases"][1]
        self.assertEqual([x["c"] for x in second["conditions"]], ["HasKey", "GameLevel"])
        self.assertEqual(second["conditions"][1]["props"], {})
        self.assertIn("GameLevel==1", second["effective_condition_text"])
        self.assertEqual(cond_keys(c["cases"][2]["conditions"]), ["HasKey", "GameLevel"])
        self.assertEqual(c["cases"][2]["conditions"][1]["props"], {"Value": 2})
        self.assertEqual(cond_keys(c["cases"][3]["conditions"]), ["GameLevel", "HasKey", "HasKey"])
        self.assertTrue(all(x["reachable"] for x in c["cases"][1:]))
        self.assertEqual(c["cases"][4]["conditions"], [])
        self.assertEqual(c["cases"][4]["effective_condition_text"], "<default>")

    def test_fam_talk_normal_branches_and_menus(self):
        f = self.ev["fam_talk_normal"]
        branches = f["main_switch"]["branches"]
        self.assertEqual(len(branches), 5)
        self.assertEqual([b["case_export"] for b in branches], [161, 169, 176, 183, 189])
        self.assertEqual(
            [b["condition_text"] for b in branches],
            ["ChallengeMode() AND ChallengeCanAdvance5() AND ChallengeCanAdvance10()",
             "ChallengeMode() AND ChallengeCanAdvance5()",
             "ChallengeMode() AND ChallengeCanAdvance10()",
             "ChallengeMode()", "<default>"])
        expected_then = [
            ["SYS_DIALOGUE_99inHELL_CHOICE01", "SYS_DIALOGUE_99inHELL_CHOICE02",
             "SYS_DIALOGUE_99inHELL_CHOICE03", "SYS_05BTN_CHO_010", "SYS_05BTN_CHO_99"],
            ["SYS_DIALOGUE_99inHELL_CHOICE01", "SYS_DIALOGUE_99inHELL_CHOICE02",
             "SYS_05BTN_CHO_010", "SYS_05BTN_CHO_99"],
            ["SYS_DIALOGUE_99inHELL_CHOICE01", "SYS_DIALOGUE_99inHELL_CHOICE03",
             "SYS_05BTN_CHO_010", "SYS_05BTN_CHO_99"],
            ["SYS_DIALOGUE_99inHELL_CHOICE01", "SYS_05BTN_CHO_010", "SYS_05BTN_CHO_99"],
            ["SYS_05BTN_CHO_000", "SYS_05BTN_CHO_010"],
        ]
        expected_else = [
            ["SYS_DIALOGUE_99inHELL_CHOICE01", "SYS_DIALOGUE_99inHELL_CHOICE02",
             "SYS_DIALOGUE_99inHELL_CHOICE03", "SYS_05BTN_CHO_010", "SYS_05BTN_CHO_020",
             "SYS_05BTN_CHO_99"],
            ["SYS_DIALOGUE_99inHELL_CHOICE01", "SYS_DIALOGUE_99inHELL_CHOICE02",
             "SYS_05BTN_CHO_010", "SYS_05BTN_CHO_020", "SYS_05BTN_CHO_99"],
            ["SYS_DIALOGUE_99inHELL_CHOICE01", "SYS_DIALOGUE_99inHELL_CHOICE03",
             "SYS_05BTN_CHO_010", "SYS_05BTN_CHO_020", "SYS_05BTN_CHO_99"],
            ["SYS_DIALOGUE_99inHELL_CHOICE01", "SYS_05BTN_CHO_010", "SYS_05BTN_CHO_020",
             "SYS_05BTN_CHO_99"],
            ["SYS_05BTN_CHO_000", "SYS_05BTN_CHO_010", "SYS_05BTN_CHO_020"],
        ]
        self.assertEqual([c["choices"] for b in branches for c in b["choice_guard_if"]["then"]], expected_then)
        self.assertEqual([c["choices"] for b in branches for c in b["choice_guard_if"]["else"]], expected_else)
        for b in branches:
            g = b["choice_guard_if"]
            self.assertEqual(g["condition_text"], "BarDrinkUsed()")
            self.assertEqual([c["class"] for c in g["then"]], ["WaitChoice"])
            self.assertEqual([c["class"] for c in g["else"]], ["WaitChoiceWithHelp"])
            self.assertEqual([c["help_bar_drink_index"] for c in g["else"]], [g["else"][0]["help_bar_drink_index"]])
            for c in g["else"]:
                self.assertEqual(c["choices"][c["help_bar_drink_index"]], "SYS_05BTN_CHO_020")
        self.assertEqual([c["help_bar_drink_index"] for b in branches
                          for c in b["choice_guard_if"]["else"]], [4, 3, 3, 2, 2])
        self.assertEqual([len(b["result_switch"]["cases"]) for b in branches], [7, 6, 6, 5, 3])

    def test_fam_talk_result_actions_and_advance_defaults(self):
        f = self.ev["fam_talk_normal"]
        branches = f["main_switch"]["branches"]
        # Branch 0: result 1 -> StartMainGame, result 2 -> omitted Count, result 3 -> Count=10,
        # result 5 with BarDrinkUsed jumps to mood, result 5 without -> CS_Search_BarDrink, result 6 -> jump.
        b0 = branches[0]["result_switch"]["cases"]
        self.assertEqual([c["condition_text"] for c in b0[:3]],
                         ["ResultIndex()", "ResultIndex({Value=2})", "ResultIndex({Value=3})"])
        self.assertIn("StartMainGame", [a["class"] for a in b0[0]["actions"]])
        adv2 = next(a for a in b0[1]["actions"] if a["class"] == "AdvanceChallengeRounds")
        self.assertEqual(adv2["props"], {})
        adv3 = next(a for a in b0[2]["actions"] if a["class"] == "AdvanceChallengeRounds")
        self.assertEqual(adv3["props"], {"Count": 10})
        self.assertIn("BarDrinkUsed()", b0[4]["condition_text"])
        self.assertEqual([a["class"] for a in b0[4]["actions"]], ["Jump"])
        self.assertEqual([a["class"] for a in b0[5]["actions"]][-1], "RunScript")
        self.assertEqual(b0[5]["actions"][-1]["script"], "CS_Search_BarDrink")
        self.assertEqual(b0[6]["condition_text"], "ResultIndex({Value=6})")
        self.assertEqual([a["class"] for a in b0[6]["actions"]], ["Jump"])
        # Branch 1 result 2 -> omitted Count; branch 2 result 2 -> Count=10.
        b1 = branches[1]["result_switch"]["cases"]
        adv = next(a for a in b1[1]["actions"] if a["class"] == "AdvanceChallengeRounds")
        self.assertEqual(adv["props"], {})
        b2 = branches[2]["result_switch"]["cases"]
        adv = next(a for a in b2[1]["actions"] if a["class"] == "AdvanceChallengeRounds")
        self.assertEqual(adv["props"], {"Count": 10})
        # Default branch: result 1 challenge, result 2 explore, result 3 bar drink.
        b4 = branches[4]["result_switch"]["cases"]
        self.assertEqual(len(b4), 3)
        self.assertIn("StartMainGame", [a["class"] for a in b4[0]["actions"]])
        self.assertIn("HideSearchFam", [a["class"] for a in b4[1]["actions"]])
        self.assertEqual(b4[2]["actions"][-1]["script"], "CS_Search_BarDrink")
        # Raw script occurrence props (two omitted Counts and two Count=10).
        self.assertEqual([a["props"].get("Count") for a in f["advance_challenge_rounds"]],
                         [None, 10, None, 10])
        self.assertEqual([a["export"] for a in f["advance_challenge_rounds"]], [0, 1, 2, 3])
        # BGM switch, random pool, mood flow.
        self.assertEqual(len(f["bgm_switch"]["cases"]), 5)
        self.assertEqual([c["case_export"] for c in f["bgm_switch"]["cases"]],
                         [156, 157, 158, 159, 160])
        self.assertEqual(f["random_line_pool"]["weight_count"], 10)
        self.assertEqual(f["random_line_pool"]["dialogue_count"], 10)
        self.assertEqual(f["random_line_pool"]["dialogue_keys"],
                         [f"BAR_F_NEXTBATTLE_PHASE000_{i:03d}" for i in range(0, 100, 10)])
        mood = f["mood_flow"]
        self.assertEqual(mood["wait_choice"]["choices"],
                         [f"SYS_05BTN_CHO_99_LEVEL{i}" for i in range(1, 6)])
        levels = [[a["props"]["Level"] for a in c["actions"] if a["class"] == "SetChallengeBGMLevel"]
                  for c in mood["level_switch"]["cases"]]
        self.assertEqual(levels, [[1], [2], [3], [4], [5]])
        self.assertEqual([l["export"] for l in mood["labels"]], [255, 256])
        self.assertEqual(len(mood["jumps"]), 9)
        self.assertTrue(all(j["target_path"] == [{"Section": "None", "Index": 20}] for j in mood["jumps"][:-1]))
        self.assertEqual(mood["jumps"][-1]["target_path"], [{"Section": "None", "Index": 33}])

    def test_bar_drink_talk(self):
        b = self.ev["bar_drink_talk"]
        self.assertEqual(b["switch_export"], 890)
        self.assertEqual(b["case_count"], 12)
        self.assertEqual([c["case_export"] for c in b["cases"]],
                         [858, 859, 862, 863, 864, 865, 866, 867, 868, 869, 860, 861])
        self.assertEqual([c["dialogue_key_count"] for c in b["cases"]],
                         [26, 24, 54, 52, 38, 30, 28, 28, 26, 26, 24, 0])
        self.assertEqual(b["dialogue_ref_total"], 356)
        self.assertEqual(b["dialogue_key_unique"], 200)
        self.assertEqual(b["dialogue_unique_localized"], 200)
        self.assertEqual(b["dialogue_unique_unresolved"], [])
        self.assertEqual(len(b["dialogue_unique_keys"]), 200)
        self.assertEqual(b["cases"][3]["omitted_value_conditions"], ["GameLevel"])
        self.assertIn("GameLevel==1", b["cases"][3]["condition_text"])
        self.assertEqual([c["c"] for c in b["cases"][0]["conditions"]],
                         ["ChallengeMode", "FamTableLevel", "TipAcquired"])
        self.assertEqual([c["c"] for c in b["cases"][5]["conditions"]],
                         ["GameLevel", "TipAcquired", "EverAcquiredKey"])
        self.assertEqual([a["class"] for a in b["cases"][11]["extra_commands"]],
                         ["PlaySearchFamAnim", "Wait", "FadeIn"])
        self.assertEqual(sum(b["dialogue_prefix_counts"].values()), 356)
        self.assertIn("BAR_TALK_CHALLENGE", " ".join(b["dialogue_prefix_counts"]))

    def test_rabbit_script(self):
        tree = tree_of(self.ev, "CS_Search_Rabbit")
        self.assertEqual(self.ev["scripts"]["CS_Search_Rabbit"]["top_level_noncomment"], 10)
        add = find_nodes(tree, "AddCoin")
        self.assertEqual(len(add), 1)
        self.assertEqual(prop(add[0], "Amount"), 50)
        self.assertEqual(tree[6]["c"], "AddCoin")
        ifs = find_nodes(tree, "If")
        self.assertEqual(len(ifs), 1)
        self.assertEqual(cond_keys(ifs[0]["conditions"]), ["ChallengeMode", "RabbitHasMemo"])
        self.assertTrue(prop(ifs[0]["conditions"][0], "bNegate"))
        self.assertEqual([n["c"] for n in ifs[0]["then"]],
                         ["ShowBlackBelt", "Wait", "PlaySE", "ShowRabbitMemo"])
        self.assertEqual(prop(ifs[0]["then"][0], "Text")["text_key"], "SYS_BAR_DISCOVERYUSAGI")
        self.assertEqual(prop(ifs[0]["then"][1], "Seconds"), 2)
        self.assertEqual(leaf_name(prop(ifs[0]["then"][2], "Sound")), "Memo_Open")
        functions = [prop(n, "FunctionName") for n in find_nodes(tree, "CallFunction")]
        self.assertEqual(functions, ["PlayVanish", "ShowCoinPanel", "HideCoinPanel"])
        self.assertEqual(find_nodes(tree, "Dialogue"), [])

    def test_interact_and_acquire_soul(self):
        tree = tree_of(self.ev, "CS_Search_InteractSoul")
        self.assertEqual([n["c"] for n in tree], ["ChoiceDialogue", "CallFunction", "CallFunction"])
        self.assertEqual(tree[0]["props"]["Voice"]["asset"],
                         "/Game/Bacchus/Audio/SE/TextType_SOUL.TextType_SOUL")
        self.assertEqual([prop(n, "FunctionName") for n in tree[1:]],
                         ["ShowDialogueForSearch", "ShowChoiseWidget"])
        self.assertNotIn("SYS_05BTN_DRK_SOUL_000", json.dumps(tree))
        loc = self.ev["localization"]["keys"]
        self.assertEqual(loc["SYS_05BTN_DRK_SOUL_000"]["en"], "Swallow")
        self.assertEqual(loc["SYS_05BTN_DRK_SOUL_010"]["en"], "Don't swallow")
        self.assertTrue(loc["SYS_05BTN_DRK_SOUL_000"]["ja"])
        acq = tree_of(self.ev, "CS_Search_AcquireSoul")
        self.assertEqual([n["c"] for n in acq],
                         ["CallFunction", "Dialogue", "PlaySE", "PlaySkillMovie", "CallFunction",
                          "PlayPlayerAnim", "AcceptDialogue", "Dialogue", "PlayPlayerAnim", "Wait",
                          "PlaySE", "Wait", "PlaySE", "ShowSoulResult"])
        self.assertEqual(acq[0]["props"]["FunctionName"], "HideDialogueForSearch")
        self.assertEqual(leaf_name(acq[2]["props"]["Sound"]), "Soul_Confess")
        self.assertEqual(leaf_name(acq[3]["props"]["Movie"]), "T_PLAYER_PRAY_SOUL_A")
        self.assertEqual(acq[4]["props"]["FunctionName"], "HideSoul")
        self.assertEqual(acq[5]["props"]["MaxFrame"], 1)
        self.assertFalse(acq[5]["props"]["AutoRemove"])
        self.assertEqual(acq[6]["props"]["Voice"]["asset"].split(".")[-1], "TextType_SOUL")
        self.assertEqual(acq[8]["props"]["MaxFrame"], 35)
        self.assertEqual([acq[9]["props"]["Seconds"], leaf_name(acq[10]["props"]["Sound"]),
                          acq[11]["props"]["Seconds"], leaf_name(acq[12]["props"]["Sound"])],
                         [0.22, "Drinking", 1.5, "Soul_Gain"])
        self.assertEqual(acq[13]["c"], "ShowSoulResult")

    def test_continue_loss_win_and_door_flows(self):
        cont = tree_of(self.ev, "CS_Search_Continue")
        self.assertEqual(len(cont), 1)
        self.assertEqual(cond_keys(cont[0]["conditions"]), ["CanResumeSearch"])
        self_inner = cont[0]["then"][3]
        self.assertEqual(self_inner["c"], "If")
        self.assertEqual(cond_keys(self_inner["conditions"]), ["FamInRoom"])
        self.assertEqual([n["c"] for n in self_inner["then"]], ["HideSubLevel"])
        self.assertEqual(cont[0]["else"][0]["c"], "StartMainGame")
        lose = tree_of(self.ev, "CS_Search_StartFromLose")
        self.assertEqual([n["c"] for n in lose[:4]],
                         ["Dialogue", "WarpPlayer", "ResetCameraOffset", "ResetDepthOfField"])
        self.assertEqual(cond_keys(lose[4]["conditions"]), ["SearchResumed"])
        self.assertTrue(prop(lose[4]["conditions"][0], "bNegate"))
        self.assertEqual(cond_keys(lose[6]["conditions"]), ["SearchResumed"])
        self.assertEqual([n["c"] for n in tree_of(self.ev, "CS_Search_StartFromWin")],
                         ["ResetDepthOfField"])
        door = tree_of(self.ev, "CS_Search_FamRoomDoor")
        self.assertEqual(cond_keys(door[0]["conditions"]), ["FamInRoom"])
        self.assertTrue(prop(door[0]["conditions"][0], "bNegate"))
        self.assertEqual(prop(door[0]["then"][1], "Text")["text_key"], "SYS_BAR_FAMROOM_DOOR")
        dsw = find_nodes(door[0]["else"], "Switch")[0]
        self.assertEqual([len(c["commands"]) for c in dsw["cases"]], [8, 2, 2])
        self.assertEqual([c["commands"][0]["c"] for c in dsw["cases"]][1:], ["Dialogue", "Dialogue"])
        self.assertEqual(dsw["cases"][2]["commands"][-1]["c"], "RunScript")
        self.assertIn("SetFamInRoom", [n["c"] for n in dsw["cases"][0]["commands"]])
        exit_ = tree_of(self.ev, "CS_Search_FamRoomExit")
        self.assertEqual(exit_[0]["c"], "WaitChoice")
        self.assertEqual([c["text_key"] for c in exit_[0]["props"]["Choices"]],
                         ["EVE_090_033", "EVE_090_036"])
        self.assertEqual(cond_keys(exit_[1]["conditions"]), ["ResultIndex"])
        self.assertEqual(exit_[1]["conditions"][0]["props"], {})
        self.assertIn("SetPlayerInFamRoom", [n["c"] for n in exit_[1]["then"]])
        self.assertEqual(exit_[1]["then"][-1]["c"], "If")
        self.assertEqual(cond_keys(exit_[1]["then"][-1]["conditions"]), ["FamRoomMorningTalk"])

    def test_get_key_paintings_key_items_tips_documents_memo(self):
        gold = tree_of(self.ev, "CS_Search_GetKey_Gold")
        gif = find_nodes(gold, "If")[0]
        self.assertEqual(cond_keys(gif["conditions"]), ["DemoBuild"])
        crime = [leaf_name(prop(n, "Movie")) for n in find_nodes(gif["then"], "PlayFullscreenMovie")]
        punish = [leaf_name(prop(n, "Movie")) for n in find_nodes(gif["else"], "PlayFullscreenMovie")]
        self.assertEqual(crime, ["T_PRERENDER_CRIME"])
        self.assertEqual(punish, ["T_PRERENDER_PUNISHMENT"])
        self.assertEqual(find_nodes(tree_of(self.ev, "CS_Search_GetKey_Silver"), "If"), [])
        movies = [leaf_name(prop(n, "Movie")) for n in find_nodes(tree_of(self.ev, "CS_Search_GetKey_Silver"),
                                                                  "PlayFullscreenMovie")]
        self.assertEqual(movies, ["T_PRERENDER_CRIME", "T_PLAYER_BLOODVOMIT_A"])
        gitems = [n for n in find_nodes(gold, "ShowItemGet")]
        self.assertEqual(len(gitems), 1)
        self.assertEqual(prop(gitems[0], "Title")["text_key"], "SYS_00KEY_02_00")
        self.assertEqual(prop(gitems[0], "Text")["text_key"], "SYS_00KEY_02_01")
        self.assertTrue(any(n["c"] == "RunScript" for n in gold))
        frag = tree_of(self.ev, "CS_Search_KeyItem_GoddessFragment")
        fitem = find_nodes(frag, "ShowItemGet")[0]
        self.assertEqual(prop(fitem, "Title")["text_key"], "SYS_00KEY_03_00")
        self.assertEqual(prop(fitem, "Text")["text_key"], "SYS_00KEY_03_01")
        self.assertEqual(leaf_name(prop(fitem, "Image")), "T_KEY_I_02_GoddessKey")
        bar_p = tree_of(self.ev, "CS_Search_Painting_Bar")
        tips = [prop(n, "ID") for n in find_nodes(bar_p, "MarkTipAcquired")]
        self.assertEqual(tips, ["PaintingMemo03"])
        self.assertTrue(find_nodes(bar_p, "ShowTutorial"))
        fam_p = tree_of(self.ev, "CS_Search_Painting_FamRoom")
        self.assertEqual([prop(n, "ID") for n in find_nodes(fam_p, "MarkTipAcquired")],
                         ["PaintingMemo01"])
        toilet_p = tree_of(self.ev, "CS_Search_Painting_Toilet")
        self.assertEqual([prop(n, "ID") for n in find_nodes(toilet_p, "MarkTipAcquired")],
                         ["PaintingMemo02"])
        tips_script = tree_of(self.ev, "CS_Search_Tips")
        self.assertEqual([n["c"] for n in tips_script], ["PlaySE", "ShowTipsList"])
        docs = tree_of(self.ev, "CS_Search_FamRoomDocuments")
        self.assertEqual(leaf_name(prop(docs[1]["then"][0], "Script")), "CS_EVENT_END07_00")
        memo = tree_of(self.ev, "CS_Search_FamRoomMemo")
        self.assertEqual(memo[0]["props"]["Title"]["text_key"], "SYS_MEMO_130_TITLE")
        self.assertEqual(memo[0]["props"]["Text"]["text_key"], "SYS_MEMO_130_TEXT")
        door = tree_of(self.ev, "CS_Search_DoorToToilet")
        self.assertEqual(door[0]["props"]["Text"]["text_key"], "SYS_BAR_TOILET_DOOR")

    def test_propertyless_audit_runscript_and_string_refs(self):
        rows = {r["class"]: r for r in self.ev["propertyless_audit"]["rows"]}
        self.assertEqual((rows["BCS_ChobiCondition_GameLevel"]["total"],
                          rows["BCS_ChobiCondition_GameLevel"]["empty_property_count"]), (31, 2))
        self.assertEqual([(o["asset"], o["export_index"])
                          for o in rows["BCS_ChobiCondition_GameLevel"]["empty_occurrences"]],
                         [("CS_Search_BarDrinkTalk", 843), ("CS_Serach_ConfirmFinishSearch", 12)])
        self.assertEqual((rows["BCS_ChobiCondition_RemainLife"]["total"],
                          rows["BCS_ChobiCondition_RemainLife"]["empty_property_count"]), (6, 2))
        self.assertEqual(sorted((o["asset"], o["export_index"])
                                for o in rows["BCS_ChobiCondition_RemainLife"]["empty_occurrences"]),
                         [("CS_Battle_Lose", 25), ("CS_Search_DoorToBar", 44)])
        self.assertEqual((rows["BCS_ChobiCommand_SetFamInRoom"]["total"],
                          rows["BCS_ChobiCommand_SetFamInRoom"]["empty_property_count"]), (5, 3))
        self.assertEqual((rows["BCS_ChobiCommand_SetPlayerInFamRoom"]["total"],
                          rows["BCS_ChobiCommand_SetPlayerInFamRoom"]["empty_property_count"]), (3, 2))
        self.assertEqual((rows["BCS_ChobiCommand_AdvanceChallengeRounds"]["total"],
                          rows["BCS_ChobiCommand_AdvanceChallengeRounds"]["empty_property_count"]), (4, 2))
        self.assertEqual((rows["BCS_ChobiCommand_AddCoin"]["total"],
                          rows["BCS_ChobiCommand_AddCoin"]["empty_property_count"]), (1, 0))
        self.assertEqual(rows["BCS_ChobiCommand_ApproveLevelAdvance"]["empty_occurrences"],
                         [{"asset": "CS_EVENT_220_00", "export_index": 0}])
        self.assertEqual((rows["CBS_Condition_ResultIndex"]["total"],
                          rows["CBS_Condition_ResultIndex"]["empty_property_count"]), (70, 19))
        self.assertEqual((rows["BCS_ChobiCondition_ChallengeMode"]["total"],
                          rows["BCS_ChobiCondition_ChallengeMode"]["empty_property_count"]), (23, 13))
        ra = self.ev["run_script_audit"]
        self.assertEqual(ra["distinct_targets"], 49)
        self.assertEqual(ra["total_references"], 153)
        self.assertEqual([m["target"] for m in ra["missing_targets"]], ["CS_EVENT_060_00"])
        self.assertEqual([(r["asset"], r["export_index"]) for r in ra["missing_targets"][0]["refs"]],
                         [("CS_Serach_ConfirmFinishSearch", 44)])
        self.assertEqual(ra["targets"]["CS_Search_FamTalk_Normal"]["count"], 1)
        self.assertEqual(ra["targets"]["CS_Search_BarDrink"]["count"], 8)
        sr = self.ev["string_ref_audit"]
        self.assertEqual(sr["string_table_refs"], 1107)
        self.assertEqual(sr["unique_string_table_keys"], 773)
        self.assertEqual(sr["base_text_count"], 1)
        self.assertEqual(sr["base_texts"][0]["key"], "c4ca4238a0b923820dcc509a6f75849b")
        self.assertEqual(sr["base_texts"][0]["export_index"], 31)

    def test_localization_and_u_matrix(self):
        loc = self.ev["localization"]["keys"]
        self.assertEqual(loc["SYS_BAR_FAMROOM_STOOL"]["en"], "Femme is resting in the back room.")
        self.assertEqual(loc["SYS_DIALOGUE_99inHELL_CHOICE02"]["en"],
                         "Challenge 5 Rounds Ahead (400 coins)")
        self.assertEqual(loc["SYS_DIALOGUE_99inHELL_CHOICE03"]["en"],
                         "Challenge 10 Rounds Ahead (800 coins)")
        self.assertEqual(loc["SYS_05BTN_CHO_000"]["en"], "Challenge Femme")
        self.assertEqual(loc["SYS_05BTN_CHO_010"]["en"], "Continue Exploring")
        self.assertEqual(loc["SYS_05BTN_CHO_020"]["en"], "One Drink, One Chat")
        self.assertEqual(loc["SYS_05BTN_CHO_99"]["en"], "Change the Mood")
        self.assertEqual(loc["SYS_00KEY_02_00"]["en"], "Golden Key")
        self.assertEqual(loc["SYS_00KEY_01_00"]["en"], "Silver Key")
        self.assertIn("Goddess", loc["SYS_00KEY_03_00"]["en"])
        self.assertEqual(loc["EVE_090_033"]["en"], "Go back to the bar")
        self.assertEqual(loc["EVE_090_036"]["en"], "Stay here a little longer")
        for key in ("SYS_DIALOGUE_FEMMEART_01_TITLE", "SYS_DIALOGUE_FEMMEART_02_TITLE",
                    "SYS_DIALOGUE_FEMMEART_03_TITLE"):
            self.assertTrue(loc[key]["en"])
        u = self.ev["u01_u21_crosscheck"]
        self.assertEqual([x["id"] for x in u], [f"U{i:02d}" for i in range(1, 22)])
        by_id = {x["id"]: x for x in u}
        self.assertIn("propertyless means false", by_id["U06"]["confidence"])
        self.assertIn("Count default 5", " ".join(by_id["U10"]["exe"]))
        self.assertIn("unreachable", " ".join(by_id["U14"]["exe"]).lower())
        self.assertIn("Value=1", " ".join(by_id["U17"]["exe"]))
        self.assertIn("all 200 unique keys resolve", " ".join(by_id["U21"]["decoded"]))
        self.assertIn("0x144479600", by_id["U17"]["residual"])

    def test_exe_byte_checks_against_local_shipping_exe(self):
        self.assertEqual([c["id"] for c in self.ev["exe_byte_checks"]["checks"]][:2],
                         ["demo_build_stub", "cond_DemoBuild_eval_jmp"])
        self.assertEqual(self.ev["exe_byte_checks"]["checks"][0]["observed_hex"], "32c0c3cc")
        jmp = self.ev["exe_byte_checks"]["checks"][1]
        self.assertEqual(jmp["rel32_target"], "0x144480680")
        if not tool.DEFAULT_EXE.exists():
            self.skipTest("shipping executable not present in local cache")
        res = tool.check_exe(tool.DEFAULT_EXE)
        self.assertTrue(res["available"])
        self.assertTrue(res["all_match"])
        self.assertEqual([c["observed_hex"] for c in res["checks"]],
                         [c["observed_hex"] for c in self.ev["exe_byte_checks"]["checks"]])
        self.assertEqual([f["verified"] for f in res["pattern_facts"]],
                         [True] * len(res["pattern_facts"]))
        p = subprocess.run(
            [sys.executable, str(TOOL_DIR / "p06_agent45_scripts.py"), "--verify"],
            cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=180)
        self.assertEqual(p.returncode, 0, p.stdout + "\n" + p.stderr)
        self.assertIn("OK", p.stdout)
        self.assertEqual(p.stdout.count("OK "), 2)


if __name__ == "__main__":
    unittest.main()
