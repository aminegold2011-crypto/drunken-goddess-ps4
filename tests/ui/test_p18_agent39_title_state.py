#!/usr/bin/env python3
"""Integrity/determinism tests for the p18 agent-39 WB_Title state spec.

Run from the repository root:

  python tests/ui/test_p18_agent39_title_state.py -v
  python -m unittest discover -s tests/ui -p "test_p18_agent39_title_state.py" -v

Reads only committed repository files (analysis/ui/** and
tools/ui/p18_agent39_title_state.py). The external p02 screenshots are optional:
set DG_P02_SHOTS_DIR to a directory containing 006_video_05.png and
139_title_after_save_b.png to re-run the pixel measurement parity test.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
SCRIPT = REPO_ROOT / "tools" / "ui" / "p18_agent39_title_state.py"
OUTPUT = REPO_ROOT / "analysis" / "ui" / "runtime" / "p18_agent39_title_state.json"

EXPECTED_SIZE = 42685
EXPECTED_SHA256 = "8618abfbc46c8d6ffcff2b9258ba69937261ce63839e279d0548e2ed71d494d5"
SCHEMA = "dgps4.ui_title_state_spec/1"

_cache = {}


def _module():
    if "mod" not in _cache:
        spec = importlib.util.spec_from_file_location("p18_agent39_title_state", SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _cache["mod"] = mod
    return _cache["mod"]


def _doc():
    if "doc" not in _cache:
        _cache["doc"] = json.loads(OUTPUT.read_text(encoding="utf-8"))
    return _cache["doc"]


class P18Agent39TitleStateTests(unittest.TestCase):
    def test_output_pinned(self):
        data = OUTPUT.read_bytes()
        self.assertEqual(len(data), EXPECTED_SIZE)
        self.assertEqual(hashlib.sha256(data).hexdigest(), EXPECTED_SHA256)
        self.assertTrue(data.endswith(b"\n"))
        self.assertNotIn(b"\r\n", data)

    def test_check_cli_passes(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--check"],
            cwd=str(REPO_ROOT), capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("18 checks passed", proc.stdout)

    def test_rebuild_is_byte_deterministic(self):
        mod = _module()
        rebuilt = mod.serialize(mod.build_spec())
        self.assertEqual(rebuilt, OUTPUT.read_bytes())

    def test_schema_provenance_and_hygiene(self):
        doc = _doc()
        self.assertEqual(doc["schema"], SCHEMA)
        self.assertTrue(doc["summary"]["all_checks_ok"])
        self.assertEqual(doc["summary"]["check_count"], 18)
        self.assertEqual(doc["summary"]["checks_passed"], 18)
        prov = doc["provenance"]
        for key in ("bytecode_lift", "layout", "bindings"):
            path = REPO_ROOT / prov[key]["path"]
            self.assertTrue(path.is_file(), prov[key]["path"])
            self.assertEqual(prov[key]["sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
        text = OUTPUT.read_text(encoding="utf-8")
        self.assertNotIn("dgps4-cache", text)
        self.assertIsNone(re.search(r"[A-Za-z]:[\\/]", text))
        self.assertIsNone(re.search(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", text))
        self.assertNotIn("C:\\", text)

    def test_continue_enabled_rule(self):
        rule = _doc()["rules"]["continue_enabled"]
        self.assertEqual(rule["status"], "confirmed")
        self.assertEqual(rule["widget"], "Button_Continue")
        self.assertEqual(rule["path"], "Root/VerticalBox_0/Button_Continue")
        self.assertEqual(rule["predicate"], "BCS_PlayerProgressSubsystem.DoesSaveDataExist()")
        calls = rule["calls"]
        self.assertEqual(len(calls), 2)
        by_fn = {c["function"]: c for c in calls}
        self.assertEqual(set(by_fn), {"ExecuteUbergraph_WB_Title", "Clear SaveData"})
        self.assertEqual(by_fn["ExecuteUbergraph_WB_Title"]["line_label"], "L7583")
        self.assertEqual(by_fn["ExecuteUbergraph_WB_Title"]["code"],
                         "Button_Continue.SetIsEnabled(CallFunc_DoesSaveDataExist_ReturnValue_1)")
        self.assertEqual(by_fn["Clear SaveData"]["code"],
                         "Button_Continue.SetIsEnabled(CallFunc_DoesSaveDataExist_ReturnValue)")
        for call in calls:
            self.assertIn("DoesSaveDataExist()", call["predicate_assignment"]["code"])
        self.assertTrue(any("ExecuteUbergraph_WB_Title(7348)" in l for l in by_fn["ExecuteUbergraph_WB_Title"]["reached_from"]))

    def test_refresh_challenge_button_rule(self):
        rule = _doc()["rules"]["refresh_challenge_button"]
        self.assertEqual(rule["status"], "confirmed")
        self.assertEqual(rule["predicates"], [
            "BCS_PlayerProgressSubsystem.IsChallengeUnlocked()",
            "BCS_PlayerProgressSubsystem.IsChallengeNew()",
        ])
        self.assertEqual(sorted(c["function"] for c in rule["callers"]),
                         ["Clear SaveData", "ExecuteUbergraph_WB_Title"])
        ops = [(o["widget"], o["value"], o["value_enum"]) for o in rule["visibility_ops"]]
        self.assertEqual(ops, [
            ("Button_Challenge", 4, "SelfHitTestInvisible"),
            ("ChallengeNewBadge", 3, "HitTestInvisible"),
            ("Button_Challenge", 1, "Collapsed"),
            ("ChallengeNewBadge", 1, "Collapsed"),
        ])
        branches = rule["branches"]
        self.assertTrue(branches[0]["when"]["value"])
        self.assertEqual(branches[0]["ops"][0]["value"], 4)
        self.assertEqual(branches[0]["ops"][1]["when"]["predicate"], "IsChallengeNew()")
        self.assertEqual(branches[0]["ops"][1]["ops"][0]["value"], 3)
        self.assertEqual(branches[0]["ops"][2]["ops"][0]["value"], 1)
        self.assertFalse(branches[1]["when"]["value"])
        self.assertEqual([o["value"] for o in branches[1]["ops"]], [1, 1])

    def test_visibility_enum(self):
        self.assertEqual(_doc()["visibility_enum"]["values"], {
            "Visible": 0, "Collapsed": 1, "Hidden": 2,
            "HitTestInvisible": 3, "SelfHitTestInvisible": 4,
        })

    def test_delete_save_enabled_not_recovered(self):
        rule = _doc()["rules"]["delete_save_button_enabled"]
        self.assertEqual(rule["status"], "not_recovered")
        self.assertEqual(rule["set_is_enabled_sites_in_wb_title"], 2)
        self.assertEqual(rule["sites_targeting_button_delete_save_game"], 0)
        self.assertFalse(_doc()["layout_facts"]["Button_DeleteSaveGame"]["has_disabled_brush"])
        self.assertEqual(
            _doc()["layout_facts"]["Button_DeleteSaveGame"]["foreground_states"]["DisabledForeground"]["stored_hex"],
            "C0C0C0",
        )
        self.assertTrue(_doc()["layout_facts"]["Button_Continue"]["has_disabled_brush"])

    def test_new_game_guard_and_clear_save_flow(self):
        guard = _doc()["rules"]["new_game_confirm_guard"]
        self.assertIn('Name("NewGame")', guard["when_true"])
        self.assertIn("OpenDifficultySelect", guard["when_false"])
        clear = _doc()["rules"]["clear_save_data"]
        self.assertEqual(clear["post_conditions"], [
            "BCS_PlayerProgressSubsystem.DeleteSaveData()",
            "Button_Continue.SetIsEnabled(DoesSaveDataExist())",
            "RefreshChallengeButton()",
        ])
        self.assertEqual(clear["evidence"]["function_body"][-1], "return ()")

    def test_layout_colors_and_linear_to_srgb(self):
        lf = _doc()["layout_facts"]
        cont = lf["Button_Continue"]
        self.assertEqual(cont["text_key"], "SYS_05BTN_TTL_010")
        self.assertEqual(cont["width_override"], 400.0)
        self.assertEqual(cont["height_override"], 70.0)
        default_color = cont["text_default_color"]
        self.assertEqual(default_color["stored_hex"], "FF005A")
        self.assertEqual(default_color["stored_rgba"], [1.0, 0.0, 0.1022, 1.0])
        self.assertEqual(default_color["linear_to_srgb8"], [255, 0, 90])
        disabled_fg = cont["foreground_states"]["DisabledForeground"]
        self.assertEqual(disabled_fg["stored_hex"], "C0C0C0")
        self.assertEqual(disabled_fg["linear_to_srgb8"], [192, 192, 192])
        disabled_brush = cont["button_style_states"]["Disabled"]
        self.assertEqual(disabled_brush["brush"], "Base_Button_Normal_")
        self.assertEqual(disabled_brush["tint"]["stored_hex"], "CC595959")
        self.assertEqual(disabled_brush["tint"]["linear_to_srgb8"], [89, 89, 89])
        self.assertEqual(lf["Button_Challenge"]["default_visibility"], "ESlateVisibility::Collapsed")
        self.assertEqual(lf["ChallengeNewBadge"]["default_visibility"], "ESlateVisibility::Collapsed")
        self.assertEqual(lf["ChallengeNewBadge"]["text_key"], "SYS_05BTN_MNU_030")
        self.assertEqual(lf["Button_DeleteSaveGame"]["default_visibility"], "ESlateVisibility::Visible")
        self.assertEqual(lf["Button_DeleteSaveGame"]["text_default_color"]["stored_hex"], "595959")
        self.assertEqual(lf["Button_DeleteSaveGame"]["text_default_color"]["linear_to_srgb8"], [89, 89, 89])

    def test_state_to_widget_projection(self):
        mod = _module()
        locked = mod._project_title_state(True, False, False)
        self.assertEqual([(o["op"], o["widget"], o.get("enabled", o.get("value"))) for o in locked], [
            ("set_enabled", "Button_Continue", True),
            ("set_visibility", "Button_Challenge", 1),
            ("set_visibility", "ChallengeNewBadge", 1),
        ])
        unlocked_new = mod._project_title_state(False, True, True)
        self.assertEqual([(o["op"], o["widget"], o.get("enabled", o.get("value"))) for o in unlocked_new], [
            ("set_enabled", "Button_Continue", False),
            ("set_visibility", "Button_Challenge", 4),
            ("set_visibility", "ChallengeNewBadge", 3),
        ])
        unlocked_old = mod._project_title_state(True, True, False)
        self.assertEqual([o.get("value") for o in unlocked_old[1:]], [4, 1])
        ops_by_state = _doc()["state_to_widget_projection"]["ops_by_state"]
        self.assertEqual(len(ops_by_state), 8)
        for key, ops in ops_by_state.items():
            has_save = "has_save=true" in key
            self.assertEqual(ops[0]["enabled"], has_save)
            self.assertEqual(ops[0]["widget"], "Button_Continue")

    def test_bindings_audit(self):
        audit = _doc()["bindings_audit"]
        self.assertEqual(audit["scenarios_setting_challenge_unlocked_true"], [])
        self.assertFalse(audit["challenge_new_state_present"])
        self.assertNotIn("set_enabled", audit["scenario_op_kinds"])
        by_id = {s["id"]: s for s in audit["title_state_scenarios"]}
        self.assertEqual(set(by_id), {"title_default", "title_has_save"})
        td, th = by_id["title_default"], by_id["title_has_save"]
        self.assertFalse(td["state"]["has_save"])
        self.assertTrue(th["state"]["has_save"])
        self.assertFalse(td["expected_ops"][0]["enabled"])
        self.assertTrue(th["expected_ops"][0]["enabled"])
        self.assertEqual(td["state_effect_ops_in_bindings"], [])
        self.assertEqual(th["state_effect_ops_in_bindings"], [])
        self.assertEqual(td["p02_shot"], "analysis/rev/captures/shots/006_video_05.png")
        self.assertEqual(th["p02_shot"], "analysis/rev/captures/shots/139_title_after_save_b.png")
        flow = _doc()["bindings_delete_save_flow"]
        self.assertEqual(flow["id"], "flow_09.delete_save")
        self.assertEqual(flow["guard"], "top == title and has_save")
        clear_rules = _doc()["bindings_clear_state_rules"]
        self.assertEqual([r["id"] for r in clear_rules], ["flow_09.yes"])
        self.assertIn({"op": "clear_state", "target": "has_save"}, clear_rules[0]["actions"])

    def test_p02_evidence_metrics(self):
        m = _doc()["p02_evidence"]["measurements"]
        no_save, has_save = m["title_no_save"], m["title_has_save"]
        self.assertEqual(no_save["file"], "006_video_05.png")
        self.assertEqual(has_save["file"], "139_title_after_save_b.png")
        self.assertEqual(no_save["sha256"], "7ceabb62d2ee56e62214db62eff50d7515ddabbdb45e85004c5c4d9d63f53dd3")
        self.assertEqual(has_save["sha256"], "85575c7d5d6b3427130bc15cd50bb8ead9fa2e292224f7a8c5371d666a51b002")
        self.assertEqual(no_save["peak_rgb"], [141, 24, 67])
        self.assertEqual(has_save["peak_rgb"], [255, 0, 90])
        self.assertLess(sum(no_save["peak_rgb"]), sum(has_save["peak_rgb"]))
        self.assertEqual(no_save["resolution"], [960, 540])
        self.assertEqual(has_save["resolution"], [960, 540])
        self.assertEqual(no_save["red_pixel_count"], 274)
        self.assertEqual(has_save["red_pixel_count"], 275)

    def test_optional_p02_remeasure(self):
        shots = os.environ.get("DG_P02_SHOTS_DIR")
        if not shots:
            self.skipTest("DG_P02_SHOTS_DIR not set")
        mod = _module()
        measured = mod.measure_p02(Path(shots))
        committed = _doc()["p02_evidence"]["measurements"]
        for key in ("title_no_save", "title_has_save"):
            for field in ("sha256", "resolution", "peak_rgb", "red_pixel_count", "peak_xy"):
                self.assertEqual(measured[key][field], committed[key][field], f"{key}.{field}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
