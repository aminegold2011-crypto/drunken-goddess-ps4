#!/usr/bin/env python3
"""Stdlib-only tests for p07 agent-4 artifacts and probe.

Run from the repo root:
    python tests/rev/test_p07_agent4.py
    python -m unittest discover -s tests/rev -p "test_p07_agent4.py" -v

Tests that need the original shipping exe or the uncommitted BpDump raw dumps
are skipped when those local inputs are absent.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools" / "rev"
ANALYSIS_DIR = REPO_ROOT / "analysis" / "rev"
EVENT_DIR = REPO_ROOT / "analysis" / "gameplay" / "extracted" / "event_scripts"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
LOCAL_RAW_DIR = REPO_ROOT.parent / "work" / "p07"

sys.path.insert(0, str(TOOLS_DIR))
import p07_agent4_derive as derive  # noqa: E402
import p07_agent4_probe as probe  # noqa: E402


def load_artifact(name: str):
    return json.loads((ANALYSIS_DIR / name).read_text(encoding="utf-8"))


class TestP07Agent4Artifacts(unittest.TestCase):
    def test_event_flow_metadata_and_hash(self):
        art = load_artifact("p07_agent4_event_flow.json")
        self.assertEqual(art["schema"], "dgps4.p07_agent4_event_flow/1")
        self.assertEqual(art["derived_by"], "tools/rev/p07_agent4_derive.py")
        self.assertEqual(art["source_dir"],
                         "analysis/gameplay/extracted/event_scripts")
        self.assertEqual(art["counts"], {
            "source_files": 9, "assets": 127,
            "detail_scripts": 24, "result_classes": 29,
        })
        meta_keys = {"schema", "title", "source_dir", "derived_by",
                     "event_data_sha256"}
        data = {k: v for k, v in art.items() if k not in meta_keys}
        self.assertEqual(art["event_data_sha256"], probe.canon_hash(data))
        self.assertEqual(art["event_data_sha256"],
                         "b007ff9d3b27e6217b02c1693d4532137df67f2930beff398ff198c53aa55424")

    def test_event_flow_matches_committed_derive(self):
        art = load_artifact("p07_agent4_event_flow.json")
        derived = derive.build_event_flow(EVENT_DIR)
        self.assertEqual(derived, art)

    def test_event_flow_matches_probe_rederivation(self):
        art = load_artifact("p07_agent4_event_flow.json")
        meta_keys = {"schema", "title", "source_dir", "derived_by",
                     "event_data_sha256"}
        data = {k: v for k, v in art.items() if k not in meta_keys}
        self.assertEqual(probe.build_event_data(EVENT_DIR), data)

    def test_event_flow_result_commands(self):
        art = load_artifact("p07_agent4_event_flow.json")
        detail = art["detail_scripts"]
        win = [c["cls"] for c in detail["CS_Battle_Win"]["commands"]]
        self.assertEqual(len(win), 103)
        self.assertEqual(win[26], "BP_ChobiCommand_AddCoinBattleWin_C")
        self.assertEqual(win[53], "BP_ChobiCommand_HideCoinUI_C")
        self.assertEqual(win[54], "BCS_ChobiCommand_HideOverkillBonus")
        self.assertEqual(win[60], "BCS_ChobiCommand_ShowLevelUp")
        overkill = detail["CS_Battle_Win"]["commands"][25]
        self.assertEqual(overkill["cls"], "CBS_Command_If")
        self.assertEqual([c["cls"] for c in overkill["then"]],
                         ["BCS_ChobiCommand_TiltBoard",
                          "BCS_ChobiCommand_ShowOverkillBonus"])
        self.assertEqual(overkill["then"][1]["props"]["Text"]["key"],
                         "SYS_05BTN_ING_070")

        draw = [c["cls"] for c in detail["CS_Battle_Draw"]["commands"]]
        self.assertEqual(len(draw), 48)
        self.assertIn("BP_ChobiCommand_AddCoinBattleWin_C", draw)
        self.assertIn("BP_ChobiCommand_HideCoinUI_C", draw)

        lose = detail["CS_Battle_Lose"]
        lose_classes = [c["cls"] for c in probe._walk_cmds(lose["commands"])]
        for cls in ("BP_ChobiCommand_AddCoinBattleWin_C",
                    "BP_ChobiCommand_HideCoinUI_C",
                    "BCS_ChobiCommand_ShowGrowthScreen",
                    "BCS_ChobiCommand_ShowGrowthScreenLeftOnly"):
            self.assertNotIn(cls, lose_classes)

        go = [c["cls"] for c in detail["CS_Battle_GameOver"]["commands"]]
        self.assertEqual(len(go), 19)
        self.assertEqual(go[7], "BCS_ChobiCommand_ShowEnding")
        self.assertEqual(
            detail["CS_Battle_GameOver"]["commands"][7]["props"]["Image"]["Path"]["asset"],
            "T_ENDING_000")

        ev100 = [c["cls"] for c in detail["CS_EVENT_100_00"]["commands"]]
        self.assertEqual(len(ev100), 41)
        self.assertEqual(ev100[40], "BCS_ChobiCommand_ShowGrowthScreen")
        self.assertEqual(
            detail["CS_EVENT_100_00"]["commands"][40]["props"]["RetryText"]["key"],
            "SYS_05BTN_END_020")

        self.assertEqual(art["command_usage"]["BP_ChobiCommand_AddCoinBattleWin_C"], {
            "count": 4,
            "assets": ["CS_Battle_Draw", "CS_Battle_Win",
                       "CS_EVENT_010_00", "CS_EVENT_110_00"],
        })
        self.assertEqual(art["command_usage"]["BP_ChobiCommand_HideCoinUI_C"], {
            "count": 6,
            "assets": ["CS_Battle_Draw", "CS_Battle_Win", "CS_EVENT_010_00",
                       "CS_Search_GetKey_Gold", "CS_Search_GetKey_Silver"],
        })
        self.assertIn("CS_EVENT_END03_00",
                      detail["CS_EVENT_END02_00"]["script_refs"])
        self.assertIn("CS_EVENT_CHALLENGE_100_00",
                      detail["CS_Battle_Win"]["script_refs"])

    def test_bp_flow_metadata_and_hash(self):
        art = load_artifact("p07_agent4_bp_flow.json")
        self.assertEqual(art["schema"], "dgps4.p07_agent4_bp_flow/1")
        self.assertEqual(art["counts"], {
            "packages": 16, "detail_packages": 7,
            "summary_packages": 9, "statements": 875,
        })
        data = {"packages": art["packages"], "counts": art["counts"]}
        self.assertEqual(art["bp_data_sha256"], probe.canon_hash(data))
        self.assertEqual(art["bp_data_sha256"],
                         "70139fddc607ba70d7232bc7223aca8875294de1382bce648cdcc6d6bdff7fb0")
        src = art["source"]
        self.assertEqual(src["exe_sha256"], probe.EXE_SHA256)
        self.assertEqual(src["raw_dump_sources"], probe.RAW_DUMP_SOURCES)
        self.assertEqual(src["derived_by"], "tools/rev/p07_agent4_derive.py")
        self.assertIn("tools/rev/p07_agent4_bpdump/", src["method"])
        self.assertIn("tools/rev/p07_agent4_derive.py", src["method"])

    def test_bp_flow_result_command_statements(self):
        art = load_artifact("p07_agent4_bp_flow.json")
        pkgs = art["packages"]

        pkg = "BP_ChobiCommand_AddCoinBattleWin.uasset"
        fn = "ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin"
        self.assertEqual(pkgs[pkg]["entries"], {
            "ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin": [
                {"wrapper": "Execute", "entry": 182}
            ]
        })
        stmts = pkgs[pkg]["functions"][fn]["statements"]
        self.assertEqual(len(stmts), 18)
        self.assertEqual(stmts[9]["off"], 182)
        self.assertEqual(stmts[9]["op"], "CALL CBS_Command.Execute()")
        self.assertIn("CalcVictoryCoinReward()", stmts[5]["op"])
        self.assertIn("AddCoin(CallFunc_CalcVictoryCoinReward_ReturnValue)",
                      stmts[7]["op"])
        self.assertIn("CALL Pop Coin UI()", stmts[13]["op"])
        self.assertIn("FloatConst(0.5)", stmts[14]["op"])
        self.assertIn("SkipOffset=26", stmts[14]["op"])
        self.assertEqual(stmts[17]["op"], "END")

        pkg = "BP_ChobiCommand_HideCoinUI.uasset"
        fn = "ExecuteUbergraph_BP_ChobiCommand_HideCoinUI"
        self.assertEqual(pkgs[pkg]["entries"][fn],
                         [{"wrapper": "Execute", "entry": 279}])
        stmts = pkgs[pkg]["functions"][fn]["statements"]
        self.assertEqual(len(stmts), 17)
        self.assertEqual(stmts[12]["off"], 264)
        self.assertEqual(stmts[12]["op"], "CALL CBS_Command.Execute()")
        self.assertIn("CALL Out Coin UI()", stmts[8]["op"])

        pkg = "WB_MainGame.uasset"
        fn = "ExecuteUbergraph_WB_MainGame"
        entries = {(x["wrapper"], x["entry"])
                   for x in pkgs[pkg]["entries"][fn]}
        self.assertEqual(entries, {
            ("Out Coin UI", 15), ("Construct", 52),
            ("PreConstruct", 54), ("Initialize", 55), ("Pop Coin UI", 60),
        })
        stmts = pkgs[pkg]["functions"][fn]["statements"]
        self.assertEqual(len(stmts), 12)
        self.assertEqual(stmts[2]["op"], "CTX[WB_Coin]: CALL End()")
        self.assertEqual(stmts[8]["op"], "CTX[WB_Coin]: CALL Start()")

    def test_bp_flow_bust_and_gameover_statements(self):
        art = load_artifact("p07_agent4_bp_flow.json")
        pkgs = art["packages"]

        pkg = "GA_MainGameState_BustPlayer.uasset"
        fn = "ExecuteUbergraph_GA_MainGameState_BustPlayer"
        stmts = pkgs[pkg]["functions"][fn]["statements"]
        self.assertEqual(len(stmts), 162)
        self.assertEqual(len(pkgs[pkg]["entries"][fn]), 16)
        by_i = {s["i"]: s for s in stmts}
        self.assertEqual(by_i[115]["off"], 3285)
        self.assertIn("KismetMathLibrary.RandomBool()", by_i[115]["op"])
        self.assertEqual(by_i[116]["op"],
                         "CoinFlip Result = CallFunc_RandomBool_ReturnValue")
        self.assertIn("WB_CoinFlipResult_C", by_i[118]["op"])
        self.assertIn("NameConst(IsFront), CoinFlip Result", by_i[119]["op"])
        self.assertIn("FloatConst(2.0)", by_i[121]["op"])
        self.assertIn("OnFinish_37D1A22146FBFCF2625FB7B1BE50022B", by_i[124]["op"])
        self.assertEqual(by_i[142]["op"],
                         "JumpIfNot @3837 if !(CallFunc_EqualEqual_IntInt_ReturnValue_1)")
        self.assertEqual(by_i[143]["op"], "Jump @567")
        self.assertIn("SearchModeSubsystem.Start(False, False)", by_i[145]["op"])
        self.assertEqual(by_i[147]["op"], "CALL Bust()")
        self.assertEqual(by_i[149]["op"], "JumpIfNot @3906 if !(CoinFlip Result)")
        self.assertIn("Shuffle(False)", by_i[151]["op"])
        self.assertEqual(by_i[156]["op"], "Jump @3921")

        pkg = "GA_MainGameState_GameOver.uasset"
        fn = "ExecuteUbergraph_GA_MainGameState_GameOver"
        stmts = pkgs[pkg]["functions"][fn]["statements"]
        self.assertEqual(len(stmts), 32)
        by_i = {s["i"]: s for s in stmts}
        self.assertIn("CS_Battle_GameOver", by_i[2]["op"])
        self.assertIn("WB_GameOver_C", by_i[16]["op"])
        self.assertIn("CALL BCS_GrowthScreenWidget.SetupChallengeGameOver()",
                      by_i[17]["op"])
        self.assertEqual(by_i[18]["op"], "bPlayFadeIn = False")

        pkg = "WB_Choise.uasset"
        fn = "ExecuteUbergraph_WB_Choise"
        self.assertEqual(len(pkgs[pkg]["functions"]), 34)
        stmts = pkgs[pkg]["functions"][fn]["statements"]
        self.assertEqual(len(stmts), 214)
        ops = "\n".join(s["op"] for f in pkgs[pkg]["functions"].values()
                        for s in f.get("statements", []))
        for forbidden in ("AddCoin", "SubCoin", "SetCoin", "SpendCoin"):
            self.assertNotIn(forbidden, ops)

        pkg = "WB_GameOver.uasset"
        fn = "ExecuteUbergraph_WB_GameOver"
        self.assertEqual(len(pkgs[pkg]["functions"]), 15)
        self.assertEqual(len(pkgs[pkg]["entries"][fn]), 11)
        self.assertEqual(len(pkgs[pkg]["functions"][fn]["statements"]), 149)
        self.assertEqual(pkgs["WB_OverkillBonus.uasset"]["functions"], {})
        self.assertEqual(pkgs["WB_MainGame_HandCheckButton.uasset"]["functions"], {})
        self.assertEqual(pkgs["WB_ChoiseSimple.uasset"]["functions"], {})

    def test_native_anchors_metadata(self):
        art = load_artifact("p07_agent4_native_anchors.json")
        self.assertEqual(art["schema"], "dgps4.p07_agent4_native_anchors/1")
        self.assertEqual(art["exe"], {
            "sha256": probe.EXE_SHA256, "bytes": probe.EXE_BYTES,
            "image_base": probe.EXE_IMAGE_BASE,
            "image_size": probe.EXE_IMAGE_SIZE,
        })
        funcs = art["functions"]
        self.assertEqual(len(funcs), 23)
        self.assertEqual([(f["name"], f["va"]) for f in funcs],
                         probe.EXPECTED_FUNCS)
        pdata = [f for f in funcs if f["pdata"]]
        non_pdata = [f for f in funcs if not f["pdata"]]
        self.assertEqual(len(pdata), 19)
        self.assertEqual(len(non_pdata), 4)
        self.assertEqual(sum(len(f["pdata_ranges"]) for f in pdata), 22)
        self.assertEqual({f["name"] for f in non_pdata}, {
            "GrowthScreenWidget_parent_slot_2e8",
            "GrowthScreenWidget_SetIsLevelUpOnly",
            "IsLevelUpOnly_exec",
            "SetCoin_wrapper",
        })
        hc = next(f for f in funcs
                  if f["name"] == "StatusCheckButton_HandleClicked")
        self.assertEqual(hc["size"], 167)
        self.assertEqual(hc["pdata_ranges"], probe.HANDLE_CLICKED_RANGES)
        self.assertEqual([c["target"] for c in hc["call_sites"]],
                         [0x144DC3F20, 0x14141A2A0, 0x144E8D6A0,
                          0x14141A2A0, 0x144E8E1B0])
        for name in ("StatusCheckButton_OpenHandCheck",
                     "StatusCheckButton_OpenStatusCheck",
                     "StatusCheckButton_IsHandCheckAvailable"):
            f = next(x for x in funcs if x["name"] == name)
            self.assertEqual([(c["va"], c["target"]) for c in f["call_sites"]],
                             probe.EXPECTED_CALL_TARGETS[name])
        vt = {v["name"]: v for v in art["vtables"]}
        self.assertEqual(len(vt), 2)
        for name, exp in probe.EXPECTED_VTABLES.items():
            self.assertEqual(vt[name]["vtable_va"], exp["vtable_va"])
            self.assertEqual(vt[name]["slot_2e8"], exp["slot_2e8"])
            self.assertEqual(vt[name]["slots_below_2e8"], 93)
            self.assertEqual(vt[name]["slots_below_2e8_sha256"],
                             probe.VTABLE_LOW_SHA256)

    def test_artifacts_contain_no_host_paths(self):
        for name in ("p07_agent4_bp_flow.json",
                     "p07_agent4_event_flow.json",
                     "p07_agent4_native_anchors.json",
                     "p07_agent4_verify.json"):
            raw = (ANALYSIS_DIR / name).read_text(encoding="utf-8")
            for needle in ("C:\\", "dgps4-cache", "dgps4-a4", "AppData",
                           "/tmp/", "TEMP"):
                self.assertNotIn(needle, raw, f"{name} contains {needle!r}")


class TestP07Agent4Probe(unittest.TestCase):
    def test_self_test_helper(self):
        self.assertEqual(probe.self_test(), 0)

    def test_probe_skip_exe(self):
        report = probe.run_probe(REPO_ROOT, DEFAULT_EXE, skip_exe=True)
        self.assertTrue(report["ok"], json.dumps(report, indent=1))
        self.assertFalse(report["exe_checked"])
        self.assertEqual(report["totals"],
                         {"checks": 3, "failed": 0, "skipped": 1})
        names = {c["name"]: c for c in report["checks"]}
        self.assertTrue(names["event_flow_rederive"]["ok"])
        self.assertTrue(names["bp_flow_artifact"]["ok"])
        self.assertTrue(names["native_anchors"]["skipped"])
        self.assertEqual(names["event_flow_rederive"]["info"]["event_data_sha256"],
                         "b007ff9d3b27e6217b02c1693d4532137df67f2930beff398ff198c53aa55424")
        self.assertEqual(names["bp_flow_artifact"]["info"]["bp_data_sha256"],
                         "70139fddc607ba70d7232bc7223aca8875294de1382bce648cdcc6d6bdff7fb0")

    def test_probe_cli_skip_exe(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "report.json"
            proc = subprocess.run(
                [sys.executable, str(TOOLS_DIR / "p07_agent4_probe.py"),
                 "--repo-root", str(REPO_ROOT), "--skip-exe", "--out", str(out)],
                capture_output=True, text=True, encoding="utf-8", check=False)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("[SKIP] native_anchors", proc.stdout)
            self.assertIn("exe_checked=no", proc.stdout)
            report = json.loads(out.read_text(encoding="utf-8"))
            self.assertTrue(report["ok"])
            self.assertEqual(report["totals"],
                             {"checks": 3, "failed": 0, "skipped": 1})

    def test_probe_cli_self_test(self):
        proc = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "p07_agent4_probe.py"),
             "--self-test"],
            capture_output=True, text=True, encoding="utf-8", check=False)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("SELF-TEST PASS", proc.stdout)

    def test_committed_verify_report(self):
        verify = load_artifact("p07_agent4_verify.json")
        self.assertEqual(verify["schema"], "dgps4.p07_agent4_probe/1")
        self.assertTrue(verify["ok"])
        self.assertTrue(verify["exe_checked"])
        self.assertEqual(verify["totals"],
                         {"checks": 4, "failed": 0, "skipped": 0})
        by_name = {c["name"]: c for c in verify["checks"]}
        self.assertEqual(set(by_name), {
            "bp_flow_artifact", "bp_raw_dumps",
            "event_flow_rederive", "native_anchors",
        })
        self.assertEqual(by_name["native_anchors"]["info"], {
            "functions": 23, "pdata_functions": 19, "pdata_ranges": 22,
            "call_sites": 106, "landmarks": 50, "strings": 4,
            "vtables": 2, "exception_entries": 458625,
            "exe_sha256": probe.EXE_SHA256,
        })
        self.assertEqual(by_name["bp_raw_dumps"]["info"],
                         {e["file"]: {"bytes": e["bytes"], "sha256": e["sha256"]}
                          for e in probe.RAW_DUMP_SOURCES})

    @unittest.skipUnless(DEFAULT_EXE.is_file(),
                         "original shipping exe not present on this host")
    def test_probe_against_original_exe(self):
        report = probe.run_probe(REPO_ROOT, DEFAULT_EXE, skip_exe=False)
        self.assertTrue(report["ok"], json.dumps(report, indent=1))
        self.assertTrue(report["exe_checked"])
        self.assertEqual(report["totals"],
                         {"checks": 3, "failed": 0, "skipped": 0})
        native = next(c for c in report["checks"]
                      if c["name"] == "native_anchors")
        self.assertTrue(native["ok"])
        self.assertEqual(native["failures"], [])
        self.assertEqual(native["info"]["exe_sha256"], probe.EXE_SHA256)
        self.assertEqual(native["info"]["pdata_ranges"], 22)
        self.assertEqual(native["info"]["call_sites"], 106)


class TestP07Agent4Derive(unittest.TestCase):
    def test_derive_cli_event_only_matches_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            proc = subprocess.run(
                [sys.executable, str(TOOLS_DIR / "p07_agent4_derive.py"),
                 "--event-only", "--event-dir", str(EVENT_DIR),
                 "--out-dir", str(out_dir)],
                capture_output=True, text=True, encoding="utf-8", check=False)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            produced = (out_dir / "p07_agent4_event_flow.json").read_text(
                encoding="utf-8")
            committed = (ANALYSIS_DIR / "p07_agent4_event_flow.json").read_text(
                encoding="utf-8")
            self.assertEqual(produced, committed)

    def test_derive_cli_raw_bp_matches_artifacts(self):
        raw_dir = LOCAL_RAW_DIR
        if not (raw_dir / "bpdump_all.json").is_file():
            self.skipTest("local BpDump raw dumps not present")
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            proc = subprocess.run(
                [sys.executable, str(TOOLS_DIR / "p07_agent4_derive.py"),
                 "--raw-bp-dir", str(raw_dir), "--event-dir", str(EVENT_DIR),
                 "--out-dir", str(out_dir)],
                capture_output=True, text=True, encoding="utf-8", check=False)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            for name in ("p07_agent4_bp_flow.json",
                         "p07_agent4_event_flow.json"):
                produced = (out_dir / name).read_text(encoding="utf-8")
                committed = (ANALYSIS_DIR / name).read_text(encoding="utf-8")
                self.assertEqual(produced, committed, name)

    def test_probe_cli_raw_dump_dir(self):
        raw_dir = LOCAL_RAW_DIR
        if not (raw_dir / "bpdump_all.json").is_file():
            self.skipTest("local BpDump raw dumps not present")
        report = probe.run_probe(REPO_ROOT, DEFAULT_EXE, skip_exe=True,
                                 raw_dump_dir=raw_dir)
        self.assertTrue(report["ok"], json.dumps(report, indent=1))
        self.assertEqual(report["totals"],
                         {"checks": 4, "failed": 0, "skipped": 1})
        raw = next(c for c in report["checks"]
                   if c["name"] == "bp_raw_dumps")
        self.assertTrue(raw["ok"])
        self.assertEqual(raw["info"], {
            e["file"]: {"bytes": e["bytes"], "sha256": e["sha256"]}
            for e in probe.RAW_DUMP_SOURCES
        })


if __name__ == "__main__":
    unittest.main(verbosity=2)
