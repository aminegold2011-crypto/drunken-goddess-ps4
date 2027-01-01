#!/usr/bin/env python3
"""Tests for tools/parity/fix12_agent46_bust_both_flow.py (stdlib unittest only).

Run from the repo root:
  python tests/parity/test_fix12_agent46_bust_both_flow.py -v
  python -m unittest tests.parity.test_fix12_agent46_bust_both_flow -v

The committed evidence under reports/evidence/fix12/agent-46/ is a derived
Kismet flow digest of the original UE 5.8 cooked Blueprint
GA_MainGameState_BustBoth (T27 / fix12 F1) produced by tools/gameplay/state_probe
(CUE4Parse), combined with the committed decoded top-level command sequence of
/Game/Bacchus/EventScript/Battle/CS_Battle_Draw. No original package bytes are
stored.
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
TOOL = REPO / "tools" / "parity" / "fix12_agent46_bust_both_flow.py"
EVID = REPO / "reports" / "evidence" / "fix12" / "agent-46"
PROBE = EVID / "state_probe_bust_both.json"
DIGEST = EVID / "bust_both_flow_digest.json"
DIGEST_MD = EVID / "bust_both_flow_digest.md"
EVENTS = REPO / "analysis" / "gameplay" / "event_scripts_decoded.json"

PROBE_SHA256 = "8072d2cdfa8dd15b1189ec1d1ce14fcc6de3a39800968a3033a37587856491b1"
PROBE_BYTES = 27898
DRAW_CS = "CS_Battle_Draw"


def run_tool(args):
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(TOOL)] + args,
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


class Fix12Agent46BustBothFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.probe = load(PROBE)
        cls.digest = load(DIGEST)
        cls.draw = cls.digest["cs_battle_draw"]

    def test_probe_and_digest_pins(self):
        raw = PROBE.read_bytes()
        self.assertNotIn(b"\r\n", raw)
        self.assertEqual(len(raw), PROBE_BYTES)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), PROBE_SHA256)
        self.assertEqual(self.digest["schema"], "dgps4.fix12_agent46.bust_both_flow/1")
        self.assertEqual(self.digest["probe_sha256"], PROBE_SHA256)
        self.assertEqual(self.digest["probe_sha256_raw"], PROBE_SHA256)
        self.assertEqual(self.digest["probe_bytes"], PROBE_BYTES)
        self.assertEqual(self.digest["asset"],
                         "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBoth.uasset")
        self.assertEqual(self.digest["ubergraph_statements"], 28)
        self.assertEqual(self.digest["return_sentinel"], 609)
        self.assertEqual(self.digest["k2_end_ability_offset"], 10)
        self.assertEqual(self.probe["tool"], "tools/gameplay/state_probe")
        self.assertEqual(self.probe["requested_count"], 1)
        self.assertEqual(self.probe["loaded_count"], 1)
        self.assertEqual(self.probe["failed_count"], 0)
        self.assertEqual(self.probe["mappings"]["source"], "generated_from_shipping_executable")
        self.assertEqual(
            self.probe["mappings"]["usmap_sha256"],
            "d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de")

    def test_digest_regenerates_byte_identical(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "d.json"
            md = Path(td) / "d.md"
            p = run_tool(["--probe", str(PROBE), "--out", str(out), "--md", str(md)])
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertIn("ok: 42/42 invariants pass", p.stdout)
            self.assertEqual(out.read_bytes(), DIGEST.read_bytes())
            self.assertEqual(md.read_bytes(), DIGEST_MD.read_bytes())

    def test_entry_points_and_activate_flow(self):
        self.assertEqual(self.digest["function_entries"], {
            "OnFailed_01403D9A4A349D33227A68B66A3057ED": 508,
            "OnAborted_01403D9A4A349D33227A68B66A3057ED": 532,
            "OnCompleted_01403D9A4A349D33227A68B66A3057ED": 556,
            "OnStarted_01403D9A4A349D33227A68B66A3057ED": 580,
            "K2_ActivateAbility": 604,
        })
        a = self.digest["k2_activate_ability"]
        self.assertEqual(a["entry_offset"], 604)
        self.assertEqual(a["first_jump_target"], 29)
        self.assertEqual(a["path_offsets"], [29, 127, 168, 197, 211, 234, 275, 298,
                                             339, 362, 403, 426, 467, 503])
        self.assertTrue(a["empty_script_args"])
        self.assertEqual(a["empty_script_args_offset"], 29)
        self.assertEqual(a["run_script_async_offset"], 127)
        self.assertEqual(a["script_assets"], [
            "CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_Draw.CS_Battle_Draw'"])
        self.assertTrue(a["args_local_read"])
        self.assertEqual(a["is_valid_offset"], 168)
        self.assertEqual(a["jump_if_not_offset"], 197)
        self.assertEqual(a["jump_if_not_target"], 609)
        self.assertTrue(a["is_valid_guarded"])
        self.assertEqual(a["activate_offset"], 467)
        self.assertTrue(a["activate_on_run_script_async_return"])
        self.assertEqual(a["final_jump_offset"], 503)
        self.assertEqual(a["final_jump_target"], 609)
        self.assertEqual(a["native_calls"], {"IsValid": [168], "RunScriptAsync": [127]})
        self.assertEqual(a["virtual_calls"], [
            {"offset": 10, "virtual_function": "K2_EndAbility"},
            {"offset": 467, "virtual_function": "Activate"},
        ])
        self.assertEqual(len(a["all_object_consts"]), 1)
        self.assertEqual(a["all_object_consts"][0]["offset"], 127)
        self.assertIn("/Game/Bacchus/EventScript/Battle/CS_Battle_Draw", a["all_object_consts"][0]["value"])
        self.assertEqual(
            [(b["callback_prefix"], b["bind_offset"], b["add_offset"], b["delegate_property"])
             for b in a["bindings"]],
            [("OnStarted", 211, 234, "OnStarted"),
             ("OnCompleted", 275, 298, "OnCompleted"),
             ("OnAborted", 339, 362, "OnAborted"),
             ("OnFailed", 403, 426, "OnFailed")])
        self.assertTrue(all(b["object_term_self"] and b["on_run_script_async_return"]
                            for b in a["bindings"]))

    def test_callback_bodies(self):
        rows = {c["callback"]: c for c in self.digest["callbacks"]}
        self.assertEqual(sorted(rows), ["OnAborted", "OnCompleted", "OnFailed", "OnStarted"])
        started = rows["OnStarted"]
        self.assertEqual(started["entry_offset"], 580)
        self.assertEqual(started["body_offsets"], [580, 599])
        self.assertEqual(started["jump_target"], 609)
        self.assertFalse(started["reaches_k2_end_ability"])
        self.assertTrue(started["reaches_return_sentinel"])
        for name, entry, body in (("OnCompleted", 556, [556, 575]),
                                  ("OnAborted", 532, [532, 551]),
                                  ("OnFailed", 508, [508, 527])):
            row = rows[name]
            self.assertEqual(row["entry_offset"], entry, name)
            self.assertEqual(row["body_offsets"], body, name)
            self.assertEqual(row["jump_target"], 10, name)
            self.assertTrue(row["reaches_k2_end_ability"], name)
            self.assertFalse(row["reaches_return_sentinel"], name)
            self.assertIn("K2_EndAbility", row["jump_target_statement"], name)

    def test_ubergraph_has_no_other_result_logic(self):
        self.assertEqual(self.digest["forbidden_tokens"], {
            "MarkFamWon": False,
            "WB_Ending_Kari": False,
            "WB_GameOver": False,
            "CS_Battle_GameOver": False,
            "CS_Battle_Win": False,
            "CS_EVENT_prefix": False,
            "TransitionToNextState": False,
            "Delay": False,
        })
        ids = [i["id"] for i in self.digest["invariants"]]
        self.assertIn("ubergraph.local_function_calls", ids)
        self.assertIn("ubergraph.functions_without_ubergraph_entry", ids)
        self.assertEqual(self.digest["invariants_failed"], [])
        self.assertEqual(self.digest["invariants_passed"], 42)
        self.assertEqual(self.digest["invariants_total"], 42)

    def test_cs_battle_draw_result_commands(self):
        self.assertEqual(self.draw["asset_path"], "/Game/Bacchus/EventScript/Battle/CS_Battle_Draw")
        self.assertEqual(self.draw["root_export_index"], 63)
        self.assertEqual(self.draw["top_level_count"], 48)
        self.assertEqual(len(self.draw["sequence"]), 48)
        keys = self.draw["key_commands"]
        self.assertEqual({k: v["order"] for k, v in keys.items()},
                         {"AddCoinBattleWin": 26, "HideCoinUI": 30, "RestartMainGame": 45})
        self.assertEqual({k: v["class"] for k, v in keys.items()}, {
            "AddCoinBattleWin": "BP_ChobiCommand_AddCoinBattleWin_C",
            "HideCoinUI": "BP_ChobiCommand_HideCoinUI_C",
            "RestartMainGame": "BCS_ChobiCommand_RestartMainGame",
        })
        self.assertTrue(all(v["present"] and v["properties"] == [] for v in keys.values()))
        self.assertEqual(keys["AddCoinBattleWin"]["export_index"], 26)
        self.assertEqual(keys["HideCoinUI"]["export_index"], 27)
        self.assertEqual(keys["RestartMainGame"]["export_index"], 18)
        self.assertEqual(self.draw["forbidden_classes_present"], [])
        # The only branches are cosmetic: FamTableLevel>=2 firefly switch and the
        # 5-way dialogue random.
        sw = self.draw["switch"]
        self.assertEqual(sw["node"], "CBS_Command_Switch_1")
        self.assertEqual(sw["order"], 24)
        self.assertEqual([(c["case"], c["conditions"],
                           [x["class"] for x in c["commands"]]) for c in sw["cases"]],
                         [("CBS_Command_Case_0", ["BCS_ChobiCondition_FamTableLevel_0"],
                           ["BCS_ChobiCommand_SpawnEffect"]),
                          ("CBS_Command_Case_1", [],
                           ["BCS_ChobiCommand_SpawnEffect"])])
        cond = sw["cases"][0]["condition_properties"]["BCS_ChobiCondition_FamTableLevel_0"]
        self.assertIn({"name": "Op", "type": "EnumProperty",
                       "value": "ECBS_CompareOp::GreaterOrEqual"}, cond)
        self.assertIn({"name": "Value", "type": "IntProperty", "value": 2}, cond)
        rnd = self.draw["random"]
        self.assertEqual(rnd["node"], "CBS_Command_Random_1")
        self.assertEqual(rnd["order"], 37)
        self.assertEqual(rnd["candidate_count"], 5)
        for cand in rnd["candidates"]:
            self.assertEqual([x["class"] for x in cand["commands"]],
                             ["BCS_ChobiCommand_Dialogue"], cand["weight"])
        # Waits are 0.96 / 2.0 / 0.5 / 1.0 / 0.5 seconds.
        self.assertEqual([round(w["seconds"], 2) for w in self.draw["waits"]],
                         [0.96, 2.0, 0.5, 1.0, 0.5])

    def test_tampered_draw_events_fail(self):
        text = EVENTS.read_text(encoding="utf-8")
        tampered_text = text.replace(
            '"class_name": "BCS_ChobiCommand_RestartMainGame"',
            '"class_name": "BCS_ChobiCommand_StartSearchMode"', 1)
        self.assertNotEqual(text, tampered_text)
        with tempfile.TemporaryDirectory() as td:
            ev = Path(td) / "events.json"
            ev.write_text(tampered_text, encoding="utf-8", newline="\n")
            out = Path(td) / "d.json"
            p = run_tool(["--probe", str(PROBE), "--events", str(ev), "--out", str(out)])
            self.assertEqual(p.returncode, 1, p.stdout)
            self.assertIn("draw.forbidden_classes_present", p.stdout)
            d = load(out)
            self.assertIn("draw.key_order", d["invariants_failed"])
            self.assertIn("draw.forbidden_classes_present", d["invariants_failed"])
            self.assertNotIn("draw.top_level_count", d["invariants_failed"])

    def test_tampered_probe_callbacks_fail(self):
        text = PROBE.read_text(encoding="utf-8")
        tampered_text = text.replace("CodeOffset=10 ObjectName", "CodeOffset=609 ObjectName")
        self.assertNotEqual(text, tampered_text)
        with tempfile.TemporaryDirectory() as td:
            probe = Path(td) / "probe.json"
            probe.write_text(tampered_text, encoding="utf-8", newline="\n")
            out = Path(td) / "d.json"
            p = run_tool(["--probe", str(probe), "--out", str(out)])
            self.assertEqual(p.returncode, 1, p.stdout)
            self.assertIn("callback.oncompleted", p.stdout)
            self.assertIn("callback.onaborted", p.stdout)
            self.assertIn("callback.onfailed", p.stdout)
            d = load(out)
            self.assertIn("callback.oncompleted", d["invariants_failed"])
            self.assertIn("callback.on_started", [i["id"] for i in d["invariants"] if i["ok"]])


if __name__ == "__main__":
    unittest.main()
