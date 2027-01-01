#!/usr/bin/env python3
"""Tests for tools/parity/fix12_agent46_bust_bartender_cfg.py (stdlib unittest only).

Run from the repo root:
  python tests/parity/test_fix12_agent46_bust_bartender_cfg.py -v
  python -m unittest tests.parity.test_fix12_agent46_bust_bartender_cfg -v

The committed evidence JSON under reports/evidence/fix12/agent-46/ is a derived
Kismet control-flow digest of the original UE 5.8 cooked Blueprint
GA_MainGameState_BustBartender (and BP_ChobiCommand_AddCoinBattleWin) produced
by tools/gameplay/state_probe (CUE4Parse). No original package bytes are stored.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "parity" / "fix12_agent46_bust_bartender_cfg.py"
EVID = REPO / "reports" / "evidence" / "fix12" / "agent-46"
PROBE = EVID / "state_probe_bust_bartender.json"
DIGEST = EVID / "bust_bartender_cfg_digest.json"
ADDCOIN = EVID / "addcoinbattlewin_cfg_digest.json"
SCAN = EVID / "scan_reward_item_refs.json"
EXE_SEARCH = EVID / "exe_string_search.json"

# SHA-256 of the committed LF-normalized probe blob (250,855 B). Agent-46's
# report pins d61d3ba2... (253,265 B), which is the pre-commit CRLF generation
# bytes; .gitattributes (* text=auto eol=lf) normalizes the committed file, so
# digests are regenerated from this LF blob and the tool now writes LF bytes on
# every platform (agent-22 integration review fix).
PROBE_SHA256 = "6b35090c188cdc9fd710a17f5c18d64da2eddaa8b84c303f75cf03074de32334"


def run_tool(args):
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(TOOL)] + args,
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def root(digest, name):
    for r in digest["roots"]:
        if r["root_name"] == name:
            return r
    raise AssertionError("root not found: " + name)


def ms(report, name):
    hit = report["milestones"][name]
    if hit is None:
        raise AssertionError("milestone not reached: " + name)
    return hit


class Fix12Agent46BustBartenderCfgTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.probe = load(PROBE)
        cls.digest = load(DIGEST)
        cls.addcoin = load(ADDCOIN)
        cls.scan = load(SCAN)
        cls.exe_search = load(EXE_SEARCH)
        assets = {a["file"]: a for a in cls.probe["assets"]}
        bb = assets["Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset"]
        ub = [e for e in bb["exports"] if e["name"].startswith("ExecuteUbergraph_")][0]
        cls.raw = {}
        import re
        for line in ub["kismet"]:
            m = re.match(r"^(EX_\w+)<EX_\w+>@(\d+)", line)
            if m:
                cls.raw[int(m.group(2))] = line

    def test_probe_and_digest_pins(self):
        self.assertEqual(hashlib.sha256(PROBE.read_bytes()).hexdigest(), PROBE_SHA256)
        self.assertEqual(self.digest["probe_sha256"], PROBE_SHA256)
        self.assertEqual(self.digest["schema"], "dgps4.fix12_agent46.bust_bartender_cfg/2")
        self.assertEqual(self.digest["ubergraph_statements"], 334)
        self.assertEqual(len(self.digest["function_entries"]), 26)
        self.assertEqual(
            sorted(self.digest["functions_without_ubergraph_entry"]),
            ["Add SpecialItems", "AddRewardByRandom"],
        )
        self.assertEqual(self.probe["tool"], "tools/gameplay/state_probe")
        self.assertEqual(self.probe["loaded_count"], 2)
        self.assertEqual(self.probe["failed_count"], 0)

    def test_digest_regenerates_byte_identical(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "d.json"
            md = Path(td) / "d.md"
            p = run_tool(["--probe", str(PROBE), "--out", str(out), "--md", str(md)])
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(out.read_bytes(), DIGEST.read_bytes())
            self.assertEqual(md.read_bytes(), (EVID / "bust_bartender_cfg_digest.md").read_bytes())
        p = run_tool(["--probe", str(PROBE), "--asset", "BP_ChobiCommand_AddCoinBattleWin",
                      "--roots", "Execute", "--out", os.devnull])
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_activation_gate_and_bust_pop_semantics(self):
        k2 = root(self.digest, "K2_ActivateAbility")
        self.assertEqual(ms(k2, "bIsRecoverCoinFlip_branch")["offset"], 6117)
        self.assertEqual(ms(k2, "localcall_Start_CoinFlip")["offset"], 6153)
        self.assertEqual(ms(k2, "localcall_Bust")["offset"], 6168)
        # WB_CoinFlip is NOT created on the direct Bust path: @4962 PopExecutionFlow
        # ends Bust before @4963; only Start CoinFlip (push 7170 -> jump 4963, reached
        # from K2_ActivateAbility when bIsRecoverCoinFlip is true) creates it.
        k2_wb = ms(k2, "WB_CoinFlip_create")
        self.assertEqual(k2_wb["offset"], 4963)
        self.assertIn("localcall Start CoinFlip", k2_wb["witness"])
        self.assertIn("jump->4963", k2_wb["witness"])
        self.assertIn("ifnot bIsRecoverCoinFlip -> 6168", k2_wb["witness"])
        self.assertEqual(ms(root(self.digest, "Start CoinFlip"), "WB_CoinFlip_create")["offset"], 4963)
        self.assertEqual(ms(root(self.digest, "Start CoinFlip"), "bind_OnPressed_Event")["offset"], 7170)
        bust = root(self.digest, "Bust")
        self.assertEqual(bust["root"], 6909)
        self.assertEqual(ms(bust, "MarkFamWon")["offset"], 4349)
        self.assertEqual(ms(bust, "RunScriptAsync")["offset"], 4546)
        self.assertEqual(ms(bust, "Select_CS_EVENT_010_00")["offset"], 4410)
        self.assertEqual(ms(bust, "Select_CS_Battle_Win")["offset"], 4429)
        for name in ("WB_CoinFlip_create", "Shuffle_false", "Turn_End_event",
                     "ChoiseSkillItem_GiveAbility", "localcall_Start_Select_Reward_Item"):
            self.assertIsNone(bust["milestones"][name], name)
        self.assertTrue(self.raw[4962].startswith("EX_PopExecutionFlow"))
        self.assertIn("WB_CoinFlip_C", self.raw[4963])
        self.assertTrue(self.raw[7160].startswith("EX_PushExecutionFlow"))
        self.assertIn("PushingAddress=7170", self.raw[7160])
        self.assertIn("CodeOffset=4963", self.raw[7165])
        # SwitchValue: false -> Temp_object_variable_2 (CS_Battle_Win), true -> _1 (CS_EVENT_010_00)
        self.assertIn("EX_SwitchValue", self.raw[4546])
        self.assertIn("CaseIndexValueTerm:EX_False() CaseTerm:EX_LocalVariable(Variable={New:{Path:[Temp_object_Variable_2]",
                      self.raw[4546])
        self.assertIn("CaseIndexValueTerm:EX_True() CaseTerm:EX_LocalVariable(Variable={New:{Path:[Temp_object_Variable_1]",
                      self.raw[4546])
        self.assertIn("CS_Battle_Win", self.raw[4429])
        self.assertIn("CS_EVENT_010_00", self.raw[4410])
        self.assertLess(ms(bust, "MarkFamWon")["offset"], ms(bust, "RunScriptAsync")["offset"])
        # Add SpecialItems is a non-ubergraph stub (body = EX_Return only).
        self.assertEqual(self.digest["functions_without_ubergraph_entry"]["Add SpecialItems"]["statements"], 2)

    def test_result_branch_and_latent_resume(self):
        res = root(self.digest, "Result")
        self.assertEqual(res["root"], 7155)
        self.assertEqual(ms(res, "CoinFlip_Result_RandomBool")["offset"], 6919)
        self.assertEqual(ms(res, "WB_CoinFlipResult_create")["offset"], 6959)
        self.assertEqual(ms(res, "Shuffle_false")["offset"], 95)
        self.assertEqual(ms(res, "Glass_Restart_objcall")["offset"], 793)
        self.assertEqual(ms(res, "Turn_End_event")["offset"], 875)
        self.assertEqual(ms(res, "ChoiseSkillItem_GiveAbility")["offset"], 1088)
        self.assertEqual(ms(res, "K2_EndAbility_vcall")["offset"], 1278)
        self.assertEqual(ms(res, "localcall_Bust")["offset"], 830)
        self.assertIn((7100, 15), [(l["offset"], l["resume"]) for l in res["latent_resumes"]])
        self.assertIn("JumpIfNot", self.raw[51])
        self.assertIn("Path:[CoinFlip Result]", self.raw[51])
        self.assertIn("CodeOffset=830", self.raw[51])
        self.assertIn("SetBoolPropertyByName", self.raw[7012])
        self.assertIn("EX_NameConst(Value=IsFront)", self.raw[7012])
        self.assertIn("Delay", self.raw[7100])
        self.assertIn("SkipOffsetConst(Value=15)", self.raw[7100])

    def test_reward_select_spawn_and_dead_entry(self):
        r = root(self.digest, "Start Select Reward Item")
        self.assertEqual(r["root"], 7302)
        self.assertEqual(ms(r, "SkillItem_Hovered_event")["offset"], 6188)
        self.assertEqual(ms(r, "SkillItem_Selected_event")["offset"], 7332)
        self.assertEqual(ms(r, "BP_SkillItem_spawn")["offset"], 3328)
        self.assertEqual(ms(r, "spawn_IsReady_true")["offset"], 3372)
        self.assertEqual(ms(r, "spawn_SkillItemData")["offset"], 3405)
        self.assertEqual(ms(r, "FinishSpawningActor")["offset"], 3650)
        self.assertEqual(ms(r, "TimelineFloat_WinItemDrop")["offset"], 3758)
        never = self.digest["static"]["local_functions_never_called_internally"]
        for name in ("Start Select Reward Item", "Wait Item Select", "OnPressed_Event",
                     "EventReceived_344672E54150CD98197E418DAF8970EC"):
            self.assertIn(name, never)
        self.assertEqual(root(self.digest, "Wait Item Select")["root"], 8344)
        self.assertIn("CurveFloat_WinItemDrop", self.raw[3758])
        self.assertIn("TimelineFloat", self.raw[3758])

    def test_selected_special_vs_popcoin_and_coin_chain(self):
        sel = root(self.digest, "EventReceived_344672E54150CD98197E418DAF8970EC")
        self.assertEqual(sel["root"], 5625)
        self.assertEqual(ms(sel, "bIsSpecial_branch")["offset"], 5755)
        self.assertEqual(ms(sel, "localcall_Choise_Get_Special_Item")["offset"], 5813)
        self.assertEqual(ms(sel, "localcall_PopCoin")["offset"], 5828)
        self.assertEqual(ms(sel, "WB_Choise_create")["offset"], 7795)
        self.assertEqual(ms(sel, "CalcVictoryCoinReward")["offset"], 1596)
        self.assertEqual(ms(sel, "AddCoin_call")["offset"], 1646)
        self.assertEqual(ms(sel, "Delay_3s")["offset"], 1687)
        self.assertEqual(ms(sel, "objcall_Out_Coin_UI")["offset"], 1485)
        self.assertEqual(ms(sel, "localcall_OnPressedAccept")["offset"], 1521)
        self.assertEqual(ms(sel, "Delay_2s")["offset"], 5982)
        self.assertEqual(ms(sel, "K2_EndAbility_vcall")["offset"], 2423)
        self.assertIn("resume@1536", ms(sel, "CalcVictoryCoinReward")["via"])
        self.assertIn("resume@1367", ms(sel, "objcall_Out_Coin_UI")["via"])
        self.assertIn("resume@1742", ms(sel, "K2_EndAbility_vcall")["via"])
        pc = root(self.digest, "PopCoin")
        self.assertEqual(pc["root"], 8364)
        self.assertEqual(ms(pc, "WB_MainGame_const")["offset"], 8375)
        self.assertEqual(ms(pc, "objcall_Pop_Coin_UI")["offset"], 8482)
        self.assertEqual(ms(pc, "PopCoin_Delay_0_5")["offset"], 8518)
        lat = {(l["offset"], l["resume"]) for l in pc["latent_resumes"]}
        self.assertTrue({(8518, 1536), (1687, 1367), (5982, 1742)} <= lat, lat)
        self.assertIn("JumpIfNot", self.raw[5755])
        self.assertIn("Path:[bIsSpecial]", self.raw[5755])
        self.assertIn("CodeOffset=5828", self.raw[5755])
        # OnPressedAccept @6828 -> camera fade @5895 + Delay(2s) @5982 -> resume @1742 loop
        # destroying Reward Skill Item Actors -> SearchMode.Subsystem.Start -> K2_EndAbility.
        self.assertIn("StartCameraFade", self.raw[5895])
        self.assertIn("BCS_SearchModeSubsystem", self.raw[2359])
        self.assertIn("K2_EndAbility", self.raw[2423])

    def test_scan_refs_and_exe_string_search_evidence(self):
        self.assertEqual(self.scan["schema"], "dgps4.scan_refs/1")
        self.assertEqual(self.scan["packages_scanned"], 3672)
        self.assertEqual(self.scan["packages_failed"], 0)
        self.assertEqual(self.scan["matching_packages"], 1)
        m = self.scan["matches"][0]
        self.assertEqual(m["file"], "Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset")
        self.assertEqual(m["matched_names"], ["Start Select Reward Item", "Wait Item Select"])
        self.assertEqual(m["matched_imports"], [])
        self.assertEqual(
            self.exe_search["exe_sha256"],
            "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        )
        terms = self.exe_search["terms"]
        for present in ("bIsRecoverCoinFlip", "CalcVictoryCoinReward", "bIsSpecial", "MarkFamWon"):
            self.assertEqual(terms[present]["ascii"], 1, present)
        for absent in ("Start Select Reward Item", "Wait Item Select", "PopCoin",
                       "AddCoinBattleWin", "Pop Coin UI", "Out Coin UI", "CoinFlip Result"):
            self.assertEqual(terms[absent]["ascii"], 0, absent)
            self.assertEqual(terms[absent]["utf16le"], 0, absent)

    def test_addcoinbattlewin_digest(self):
        r = root(self.addcoin, "Execute")
        self.assertEqual(r["root"], 182)
        self.assertEqual(ms(r, "WB_MainGame_const")["offset"], 203)
        self.assertEqual(ms(r, "objcall_Pop_Coin_UI")["offset"], 310)
        self.assertEqual(ms(r, "PopCoin_Delay_0_5")["offset"], 346)
        self.assertEqual(ms(r, "CalcVictoryCoinReward")["offset"], 56)
        self.assertEqual(ms(r, "AddCoin_call")["offset"], 136)
        self.assertIn("resume@26", ms(r, "CalcVictoryCoinReward")["via"])
        self.assertEqual([(l["offset"], l["resume"]) for l in r["latent_resumes"]], [(346, 26)])


if __name__ == "__main__":
    unittest.main()
