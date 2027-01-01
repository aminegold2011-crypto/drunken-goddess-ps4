#!/usr/bin/env python3
"""Tests for tools/parity/fix12_agent54_bust_player_cfg.py (stdlib unittest).

Run from the repo root:
  python tests/parity/test_fix12_agent54_bust_player_cfg.py -v

The committed probe JSON (reports/evidence/fix12/agent-54/
a54_bustplayer_stateprobe.json) was emitted by tools/gameplay/state_probe
(CUE4Parse) over the original shipping package
Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPlayer.uasset.  These
tests need neither the original cache nor the .NET probe: they re-run the
pure-stdlib CFG/witness tool over the committed derived listing and require
byte-identical output to the committed digest, then pin the branch results.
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
TOOL = REPO / "tools" / "parity" / "fix12_agent54_bust_player_cfg.py"
EV_DIR = REPO / "reports" / "evidence" / "fix12" / "agent-54"
PROBE = EV_DIR / "a54_bustplayer_stateprobe.json"
EVID = EV_DIR / "fix12_agent54_bust_player_cfg.json"
EVID_MD = EV_DIR / "fix12_agent54_bust_player_cfg.md"

PROBE_SHA = "efcee2833f12791831f58aa9ca63f28e9424f1fc1a195bdaf2373db67bdb34f7"
PROBE_BYTES = 122642
CFG_DIGEST = "791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c"
EVID_JSON_SHA = "13541e091ff4e42e1f68ca0094dcfa889d954a5476984890ada04b52e8e723fb"

EXPECTED_ENTRIES = {
    "Bust": 3704, "K2_ActivateAbility": 863, "Result": 3628,
    "Start CoinFlip": 3275, "OnPressed_Event": 2078,
    "OnPressed_Event_0": 4112, "OnPressed_Event_1": 4113,
    "OnFinish_37D1A22146FBFCF2625FB7B1BE50022B": 4114,
    "OnAborted_6F6C47534C391EF16726079CE92C9E31": 383,
    "OnAborted_8DE477744C469914F1D5CBAECEB8B11F": 61,
    "OnCompleted_6F6C47534C391EF16726079CE92C9E31": 403,
    "OnCompleted_8DE477744C469914F1D5CBAECEB8B11F": 305,
    "OnFailed_6F6C47534C391EF16726079CE92C9E31": 349,
    "OnFailed_8DE477744C469914F1D5CBAECEB8B11F": 41,
    "OnStarted_6F6C47534C391EF16726079CE92C9E31": 427,
    "OnStarted_8DE477744C469914F1D5CBAECEB8B11F": 329,
}


def canon(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))


def run_tool(args):
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run([sys.executable, str(TOOL)] + args,
                          cwd=str(REPO), env=env, capture_output=True,
                          text=True, encoding="utf-8", errors="replace")


class Fix12Agent54BustPlayerCfgTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ev = json.loads(EVID.read_text(encoding="utf-8"))
        cls.w = {x["id"]: x for x in cls.ev["witnesses"]}
        cls.stmts = {s["offset"]: s for s in cls.ev["ubergraph"]["statements"]}

    def test_probe_and_evidence_pins(self):
        raw = PROBE.read_bytes()
        self.assertEqual(len(raw), PROBE_BYTES)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), PROBE_SHA)
        self.assertEqual(hashlib.sha256(EVID.read_bytes()).hexdigest(), EVID_JSON_SHA)
        ev = self.ev
        self.assertEqual(ev["schema"], "dgps4.fix12_agent54.bust_player_cfg/1")
        self.assertEqual(ev["generator"], "tools/parity/fix12_agent54_bust_player_cfg.py")
        self.assertEqual(ev["probe"]["sha256"], PROBE_SHA)
        self.assertEqual(ev["probe"]["bytes"], PROBE_BYTES)
        self.assertEqual(ev["probe"]["loaded_count"], 1)
        self.assertEqual(ev["probe"]["failed_count"], 0)
        self.assertEqual(ev["probe"]["cue4parse_version"], "1.2.2.202612")
        self.assertEqual(ev["probe"]["engine"], {"egame": "GAME_UE5_8"})
        self.assertEqual(ev["counts"]["exports"], 19)
        self.assertEqual(ev["counts"]["functions"], 17)
        self.assertEqual(ev["counts"]["names"], 86)
        self.assertEqual(ev["counts"]["import_count"], 96)
        self.assertEqual(ev["counts"]["imports_materialized"], 0)
        self.assertEqual(ev["counts"]["ubergraph_statements"], 162)
        self.assertEqual(ev["counts"]["ubergraph_reachable"], 158)
        self.assertEqual(ev["counts"]["ubergraph_dead"], 4)
        self.assertEqual(ev["counts"]["wrappers"], 16)
        self.assertEqual(ev["counts"]["witnesses"], 27)
        self.assertEqual(ev["counts"]["witnesses_passing"], 27)
        self.assertEqual(ev["counts"]["invariants"], 20)
        self.assertEqual(ev["counts"]["invariants_ok"], 20)

    def test_digest_recomputes_from_canonical_json(self):
        ev = json.loads(json.dumps(self.ev, ensure_ascii=False))
        dig = ev.pop("digest")
        self.assertEqual(dig["algorithm"], "sha256")
        self.assertEqual(dig["value"], CFG_DIGEST)
        self.assertEqual(hashlib.sha256(canon(ev).encode("utf-8")).hexdigest(), CFG_DIGEST)

    def test_tool_rerun_is_byte_deterministic(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "cfg.json"
            md = Path(td) / "cfg.md"
            proc = run_tool(["--probe", str(PROBE), "--out", str(out), "--md", str(md)])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("ALL PASS witnesses=27 invariants=20 digest=" + CFG_DIGEST,
                          proc.stdout)
            self.assertEqual(out.read_bytes(), EVID.read_bytes())
            self.assertEqual(md.read_bytes(), EVID_MD.read_bytes())

    def test_cfg_structure_and_invariants(self):
        ev, st = self.ev, self.stmts
        self.assertTrue(all(x["ok"] for x in ev["invariants"]))
        self.assertEqual(len(ev["invariants"]), 20)
        self.assertEqual(ev["ubergraph"]["dead_statements"], [851, 862, 3661, 3672])
        self.assertEqual(ev["sites"]["wrapper_entries"], EXPECTED_ENTRIES)
        self.assertEqual(ev["sites"]["local_calls"], [
            {"offset": 26, "callee": "Result", "callee_entry": 3628, "resume": 40},
            {"offset": 3906, "callee": "Bust", "callee_entry": 3704, "resume": 3920},
        ])
        self.assertEqual(ev["sites"]["start_coinflip_refs_in_kismet"], [])
        self.assertEqual(ev["sites"]["skip_offset_constants"], [])
        # Prologue/epilogue.
        self.assertEqual(st[0]["succ"], [{"to": 5, "when": "push:4119"}])
        self.assertEqual(st[5]["opcode"], "EX_ComputedJump")
        self.assertEqual(st[4119]["succ"], [{"to": "return_from_frame", "when": "always"}])
        self.assertEqual(st[4121]["opcode"], "EX_EndOfScript")
        # DoOnce gates: Push -> JumpIfNot(init) -> init block -> PopIfNot(EX_False) -> ...
        self.assertEqual(st[567]["push_addr"], 587)
        self.assertEqual(st[572]["target"], 838)
        self.assertEqual(st[849]["succ"], [{"to": "pop", "when": "cond_false"}])
        self.assertEqual(st[3628]["push_addr"], 3673)
        self.assertEqual(st[3659]["succ"], [{"to": "pop", "when": "cond_false"}])
        # CoinFlip Result branch @3921: FALSE -> 3906 Bust, TRUE -> 3935.
        self.assertEqual(st[3921]["cond"]["var"], "CoinFlip Result")
        self.assertEqual(st[3921]["succ"], [
            {"to": 3906, "when": "cond_false"}, {"to": 3935, "when": "cond_true"}])
        self.assertEqual(st[3906]["local_call"], "Bust")
        self.assertEqual(st[3906]["succ"], [
            {"to": 3704, "when": "call"}, {"to": 3920, "when": "return"}])
        self.assertEqual(st[15]["opcode"], "EX_LetObj")
        self.assertEqual(ev["sites"]["widget_ref_cleared"], [
            {"offset": 15, "var": "WB CoinFlip", "assignment": "EX_NoObject()"}])
        self.assertEqual(st[26]["succ"], [
            {"to": 3628, "when": "call"}, {"to": 40, "when": "return"}])

    def test_callback_outcomes_8de_and_6f6c(self):
        w = self.w
        for name in ("callback_8de_onstarted_noop", "callback_8de_onfailed_noop"):
            tr = w[name]["trace"]
            self.assertNotIn(100, tr, name)   # no GameOver grant
            self.assertNotIn(80, tr, name)
            self.assertNotIn(290, tr, name)   # no K2_EndAbility
        for name, expect in (("callback_8de_onaborted_gameover", [61, 80, 100, 290, 304, 4119]),
                             ("callback_8de_oncompleted_gameover", [305, 324, 80, 100, 290, 304, 4119])):
            self.assertEqual(w[name]["trace"], expect)
        for name in ("callback_6f6c_onstarted_noop", "callback_6f6c_onaborted_noop"):
            tr = w[name]["trace"]
            self.assertNotIn(368, tr, name)
            self.assertNotIn(100, tr, name)
            self.assertNotIn(290, tr, name)
        for name, expect in (("callback_6f6c_oncompleted_endability", [403, 422, 368, 382, 4119]),
                             ("callback_6f6c_onfailed_endability", [349, 368, 382, 4119])):
            self.assertEqual(w[name]["trace"], expect)

    def test_activation_lp_gate_and_runscript_paths(self):
        w, s = self.w, self.ev["sites"]
        runs = s["run_script_async"]
        self.assertEqual([(r["offset"], r["script"], r["activate_offset"],
                            r["isvalid_offset"], r["isvalid_pop_guard"]) for r in runs],
                         [(1089, "CS_EVENT_020_00", 1425, 1130, 1159),
                          (1615, "CS_Battle_Lose", 1951, 1656, 1685)])
        self.assertEqual([[b["function"][:12] for b in r["binds"]] for r in runs],
                         [["OnStarted_8D", "OnCompleted_", "OnAborted_8D", "OnFailed_8DE"],
                          ["OnStarted_6F", "OnCompleted_", "OnAborted_6F", "OnFailed_6F6"]])
        tr = w["activate_lp0_runscript_cs_event_020_00"]["trace"]
        self.assertIn(1089, tr)
        self.assertNotIn(1462, tr)
        tr = w["activate_lp_nonzero_runscript_cs_battle_lose"]["trace"]
        self.assertIn(1542, tr)   # RemainLife map
        self.assertIn(1615, tr)
        self.assertNotIn(991, tr)
        self.assertNotIn(1089, tr)
        self.assertIn(4119, w["activate_lp0_runscript_invalid_pop"]["trace"])
        self.assertNotIn(1169, w["activate_lp0_runscript_invalid_pop"]["trace"])
        self.assertNotIn(1695, w["activate_lp_nonzero_runscript_invalid_pop"]["trace"])

    def test_start_coinflip_and_onpressed_and_result(self):
        w, s = self.w, self.ev["sites"]
        tr = w["start_coinflip_creates_wb_coinflip_widget"]["trace"]
        self.assertEqual(tr, [3275, 2003, 2008, 447, 500, 519, 566, 2013, 2036, 2077, 4119])
        self.assertEqual([(c["offset"], c["widget_class"]) for c in s["widget_creates"]],
                         [(447, "WB_CoinFlip_C"), (3325, "WB_CoinFlipResult_C")])
        self.assertEqual([r["target_var"] for r in s["remove_from_parent"]],
                         ["WB CoinFlip", "CallFunc_Create_ReturnValue_1"])
        self.assertEqual(s["remove_from_parent"][0]["offset"], 2078)
        self.assertEqual(s["remove_from_parent"][1]["offset"], 4071)
        self.assertEqual(s["random_bool"][0]["offset"], 3285)
        self.assertEqual(s["coinflip_result_assign"][0]["offset"], 3305)
        self.assertEqual(s["set_bool_property_by_name"], [{
            "offset": 3378, "call": "SetBoolPropertyByName",
            "target_var": "CallFunc_Create_ReturnValue_1",
            "prop": "IsFront", "value_var": "CoinFlip Result"}])
        self.assertEqual(s["wait_delay"], [{
            "offset": 3466, "call": "WaitDelay", "args_floats": [2.0],
            "return_var": "CallFunc_WaitDelay_ReturnValue"}])
        self.assertEqual(s["ready_for_activation"], [{
            "offset": 3595, "var": "CallFunc_WaitDelay_ReturnValue"}])
        w14 = w["onpressed_event_remove_then_result"]
        self.assertEqual(w14["call_events"], [{"at": 26, "callee": "Result", "entry": 3628}])
        tr14 = w14["trace"]
        for off in (2078, 2114, 15, 26, 3628, 3285, 3305, 3378, 3419, 3466, 3531,
                    3554, 3595, 3627, 4119, 40, 4119):
            self.assertIn(off, tr14)
        self.assertTrue(w14["final_state"]["CoinFlip Result"] is True)
        # DoOnce: second Result call is a no-op (no RandomBool/widget/WaitDelay).
        tr16 = w["result_second_call_is_noop"]["trace"]
        self.assertEqual(tr16, [3628, 3633, 3647, 3673, 3687, 4119])
        # WaitDelay invalid -> immediate pop to return, no bind/ready.
        tr17 = w["result_first_call_waitdelay_invalid_returns"]["trace"]
        self.assertEqual(tr17[-2:], [3521, 4119])
        self.assertNotIn(3531, tr17)
        self.assertNotIn(3595, tr17)

    def test_onfinish_and_bust_semantics(self):
        w, s = self.w, self.ev["sites"]
        self.assertEqual(s["coinflip_result_branch"],
                         {"jump_ifnot_offset": 3921, "false_target": 3906,
                          "true_fallthrough": 3935})
        self.assertEqual(s["glass_shuffle"][0]["offset"], 3965)
        self.assertEqual(s["glass_shuffle"][0]["ex_false_args"], 1)
        self.assertEqual(s["search_mode_start"][0]["offset"], 3867)
        self.assertEqual(s["search_mode_start"][0]["ex_false_args"], 2)
        self.assertEqual([(g["offset"], g["ability"]) for g in s["ability_grants"]],
                         [(100, "GA_MainGameState_GameOver_C"),
                          (633, "GA_MainGameState_GameOver_C"),
                          (3070, "GA_MainGameState_ChoiseSkillItem_C")])
        self.assertEqual(s["glass_restart"], [{
            "offset": 2504, "call": "Restart", "kind": "local_virtual",
            "target_var": "K2Node_DynamicCast_AsBP_Glass"}])
        # false -> Bust: LP==0 -> GameOver grant; LP!=0 -> SearchMode.Start + EndAbility.
        f0 = w["onfinish_false_bust_lp0_gameover"]
        self.assertEqual(f0["call_events"], [{"at": 3906, "callee": "Bust", "entry": 3704}])
        tr = f0["trace"]
        self.assertIn(633, tr)
        self.assertIn(823, tr)
        self.assertNotIn(3867, tr)
        self.assertNotIn(3070, tr)
        self.assertTrue(f0["final_state"]["Temp_bool_Has_Been_Initd_Variable"])
        self.assertTrue(f0["final_state"]["Temp_bool_IsClosed_Variable"])
        # Second Bust invocation (DoOnce closed) grants nothing.
        tr = w["onfinish_false_bust_lp0_second_call_noop"]["trace"]
        self.assertNotIn(633, tr)
        self.assertNotIn(823, tr)
        self.assertIn(586, tr)
        self.assertIn(601, tr)
        # LP!=0 Bust path.
        f1 = w["onfinish_false_bust_lp_nonzero_searchmode"]
        tr = f1["trace"]
        for off in (3906, 3704, 3784, 3818, 3837, 3867, 3901, 1988, 2002, 4119, 3920, 4119):
            self.assertIn(off, tr)
        self.assertNotIn(633, tr)
        self.assertNotIn(3965, tr)
        # true -> T25: Shuffle(false), loop, Turn.End, ChoiseSkillItem, K2_EndAbility.
        t0 = w["onfinish_true_win_zero_glasses_turn_end_choise"]
        tr = t0["trace"]
        for off in (3921, 3935, 3965, 4020, 4043, 4066, 2610, 2640, 2743, 2781,
                    2827, 2857, 3050, 3070, 3260, 3274, 4119):
            self.assertIn(off, tr)
        for off in (3906, 3704, 633, 3867, 2504):
            self.assertNotIn(off, tr)
        t1 = w["onfinish_true_win_glass_restart_loop_once"]
        self.assertIn(2504, t1["trace"])
        self.assertIn(2541, t1["trace"])   # counter increment
        self.assertEqual(t1["trace"].count(2781), 2)
        self.assertNotIn(2504, w["onfinish_true_win_glass_invalid_skips_restart"]["trace"])
        self.assertNotIn(2504, w["onfinish_true_win_glass_cast_fail_skips_restart"]["trace"])
        # Stub entries are single PopExecutionFlow no-ops.
        self.assertEqual(w["stub_onpressed_event_0_pops_sentinel"]["trace"], [4112, 4119])
        self.assertEqual(w["stub_onpressed_event_1_pops_sentinel"]["trace"], [4113, 4119])

    def test_evidence_is_small_derived_text(self):
        for p in (PROBE, EVID, EVID_MD):
            raw = p.read_bytes()
            self.assertLess(len(raw), 300000, str(p))
            raw.decode("utf-8")
            self.assertNotIn(b"\x00", raw, str(p))
        md = EVID_MD.read_text(encoding="utf-8")
        self.assertIn("witnesses=27/27 invariants=20/20", md)
        self.assertIn("ubergraph_stmts=162 reachable=158 dead=4", md)
        self.assertIn("Dead statements", md)
        for off in (851, 862, 3661, 3672):
            self.assertIn("`@%d`" % off, md)


if __name__ == "__main__":
    unittest.main(verbosity=2)
