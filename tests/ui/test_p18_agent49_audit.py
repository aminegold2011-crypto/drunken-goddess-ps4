#!/usr/bin/env python3
"""Tests for the agent-49 p18 flow-binding audit tool.

Run from the repository root:

  python tests/ui/test_p18_agent49_audit.py -v
  python -m unittest discover -s tests/ui -p "test_p18_agent49_audit.py" -v

The expectations / r13-gap tests read only committed repository artifacts.
The owner-audit tests exercise the auditor against an in-memory synthetic
fixture built from the expectations (clearly labeled; it does NOT stand in for
the owner's ``p18_flow_bindings.json``) and assert that missing flows,
navigation edges, timers and animations are reported.
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_DIR = REPO_ROOT / "tools" / "ui"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import p18_agent49_audit as audit  # noqa: E402


def _flow_targets(flow: dict, screen_ids: list[str]) -> list[str]:
    targets = set(flow.get("trigger_screens", []))
    for sid in screen_ids:
        if re.search(r"\b" + re.escape(sid) + r"\b", str(flow.get("result", ""))):
            targets.add(sid)
    if re.search(r"\bconfirm\b", str(flow.get("result", ""))):
        targets.add("settings_confirm")
    return sorted(targets)


def _synthetic_bindings(expectations: dict) -> dict:
    """A fixture matching all independent expectations (for auditor self-tests)."""
    screen_ids = expectations["screens"]["ids"]
    flows = []
    for f in expectations["flows"]["items"]:
        flows.append({
            "id": f["id"],
            "trigger": f["trigger"],
            "trigger_screens": f["trigger_screens"],
            "target_screens": _flow_targets(f, screen_ids),
            "status": f["status"],
            "evidence": f["evidence"],
        })
    nav = []
    for u in expectations["navigation"]["unified_bindings"]:
        rec = {k: v for k, v in u.items() if v is not None}
        nav.append(rec)
    timers = []
    for t in expectations["timers"]["sites"]:
        timers.append({k: v for k, v in t.items() if v is not None})
    for op in expectations["timers"]["handle_ops"]:
        timers.append({"kind": "handle_op", **{k: v for k, v in op.items() if v is not None}})
    animations = [{"package": a["package"], "name": a["name"], "display_label": a["display_label"]}
                  for a in expectations["animations"]["named_animations"]]
    return {
        "schema": "synthetic-agent49-test-fixture",
        "note": "synthetic test fixture built from p10/p44/p53 expectations; NOT owner data",
        "screens": [{"id": sid} for sid in screen_ids],
        "flows": flows,
        "navigation": nav,
        "timers": timers,
        "animations": animations,
    }


class ExpectationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.expectations = audit.extract_expectations(REPO_ROOT)

    def test_self_check_all_ok(self):
        bad = [k for k, v in self.expectations["self_check"].items() if not v]
        self.assertEqual(bad, [])
        self.assertEqual(len(self.expectations["self_check"]), 13)

    def test_counts(self):
        e = self.expectations
        self.assertEqual(e["screens"]["count"], 18)
        self.assertEqual(e["flows"]["count"], 37)
        self.assertEqual(e["navigation"]["unified_unique_keys"], 26)
        self.assertEqual(len(e["navigation"]["unified_bindings"]), 27)
        self.assertEqual(len(e["navigation"]["rules"]), 14)
        self.assertEqual(len(e["navigation"]["explicit_edges"]), 18)
        self.assertEqual(len(e["navigation"]["runtime_overrides"]), 5)
        self.assertEqual(e["timers"]["counts"]["sites"], 5)
        self.assertEqual(e["timers"]["counts"]["handle_ops"], 14)
        self.assertEqual(e["timers"]["counts"]["packages"], 4)
        self.assertEqual(e["timers"]["counts"]["handle_ops_by_call"],
                         {"K2_ClearAndInvalidateTimerHandle": 10, "K2_IsValidTimerHandle": 4})
        self.assertEqual(e["timers"]["lift_cross_check"]["call_count"], 5)
        self.assertEqual(e["animations"]["counts"]["named_animations"], 77)
        self.assertEqual(e["animations"]["counts"]["packages_with_animations"], 33)
        self.assertEqual(e["animations"]["counts"]["bytecode_animation_calls"], 92)
        self.assertEqual(e["animations"]["counts"]["distinct_package_animation_pairs_in_bytecode"], 61)
        self.assertEqual(e["state_machine"]["state_count"], 22)
        self.assertEqual(e["state_machine"]["transition_count"], 42)

    def test_timer_sites_have_delegate_functions(self):
        for t in self.expectations["timers"]["sites"]:
            self.assertIsNotNone(t["delegate_function"], t)
        times = sorted(t["time"] for t in self.expectations["timers"]["sites"]
                       if isinstance(t["time"], (int, float)))
        self.assertEqual(times, [0.02, 0.041667, 0.05, 1.0])

    def test_deterministic_bytes(self):
        a = audit.extract_expectations(REPO_ROOT)
        b = audit.extract_expectations(REPO_ROOT)
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))

    def test_inputs_table_has_no_absolute_paths(self):
        for row in self.expectations["inputs"]:
            self.assertFalse(Path(row["path"]).is_absolute(), row["path"])
            self.assertTrue(row["present"], row["path"])
            self.assertEqual(len(row["sha256"]), 64)


class R13GapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.expectations = audit.extract_expectations(REPO_ROOT)
        cls.report = audit.r13_gap_audit(REPO_ROOT, cls.expectations)

    def test_parse_ui_bindings(self):
        parsed = audit.parse_ui_bindings_cpp(REPO_ROOT)
        self.assertEqual(len(parsed["screens"]), 18)
        self.assertEqual(len(parsed["known_unknown_items"]), 19)
        total = sum(len(s["controls"]) for s in parsed["screens"].values())
        self.assertEqual(total, 60)
        self.assertEqual(sum(len(s["dynamic_rows"]) for s in parsed["screens"].values()), 15)
        self.assertEqual(len(parsed["screens"]["settings"]["dynamic_rows"]), 15)

    def test_screens_and_controls_match_p10(self):
        screens = self.report["screens"]
        self.assertEqual(screens["p10_count"], 18)
        self.assertEqual(screens["r13_count"], 18)
        self.assertEqual(screens["p10_minus_r13"], [])
        self.assertEqual(screens["r13_minus_p10"], [])
        self.assertEqual(screens["kind_layer_mismatches"], [])
        controls = screens["controls"]
        self.assertTrue(controls["matches"])
        self.assertEqual(controls["p10_exact_controls"], 45)
        self.assertEqual(controls["p10_row_wildcard_total"], 15)
        self.assertEqual(controls["r13_static_controls"], 45)
        self.assertEqual(controls["r13_row_controls"], 15)
        self.assertEqual(controls["missing_in_r13"], [])
        self.assertEqual(controls["extra_in_r13"], [])

    def test_r13_registry_matches_p10(self):
        reg = self.report["r13_registry"]
        self.assertTrue(reg["screen_ids_equal_p10"])
        self.assertEqual(reg["functional_screens"], 18)
        self.assertEqual(reg["flows"], 37)
        self.assertEqual(reg["flow_field_mismatches"], [])

    def test_flows_trigger_classification(self):
        flows = self.report["flows"]
        self.assertEqual(flows["count"], 37)
        self.assertEqual(flows["with_unmatched_trigger_tokens"], [])
        self.assertEqual(flows["target_screens_missing_in_r13"], [])
        self.assertEqual(len(flows["with_r13_control_triggers"]), 26)
        self.assertEqual(len(flows["with_event_triggers"]), 12)
        self.assertEqual(flows["event_trigger_count"], 13)
        self.assertIn("flow_01", flows["with_event_triggers"])
        self.assertIn("flow_05", flows["with_r13_control_triggers"])
        self.assertIn("flow_12", flows["with_r13_control_triggers"])
        self.assertNotIn("flow_12", flows["with_event_triggers"])
        self.assertEqual(sorted(e["event"] for e in flows["event_triggers"]), [
            "boot_finished", "challenge_choice_requested", "choice_requested",
            "comic_finished", "comic_requested", "ending_finished",
            "ending_kari_finished", "ending_kari_requested", "ending_requested",
            "game_over_choice_ready", "game_over_triggered",
            "language_select_requested", "tip_requested"])

    def test_missing_in_r13_inventory(self):
        missing = self.report["missing_in_r13"]
        nav = missing["navigation"]
        self.assertTrue(nav["r13_rules_unknown_item"])
        self.assertEqual(nav["expected_unique_bindings"], 26)
        self.assertEqual(nav["expected_rule_directions"], 22)
        self.assertEqual(nav["expected_runtime_overrides"], 5)
        self.assertEqual(nav["expected_explicit_edges"], 18)
        self.assertEqual(len(nav["bindings"]), 27)
        timers = missing["timers"]
        self.assertFalse(timers["r13_has_timer_code"])
        self.assertEqual(timers["expected_sites"], 5)
        self.assertEqual(timers["expected_handle_ops"], 14)
        self.assertEqual(timers["expected_packages"], 4)
        anims = missing["animations"]
        self.assertFalse(anims["r13_has_animation_code"])
        self.assertEqual(anims["expected_named"], 77)
        self.assertEqual(anims["expected_packages"], 33)
        self.assertEqual(anims["expected_bytecode_calls"], 92)
        self.assertEqual(len(anims["named_animations"]), 77)

    def test_verdict(self):
        v = self.report["verdict"]
        self.assertTrue(v["controls_complete"])
        self.assertEqual(v["r13_missing_nav_bindings"], 26)
        self.assertEqual(v["r13_missing_timer_sites"], 5)
        self.assertEqual(v["r13_missing_timer_ops"], 14)
        self.assertEqual(v["r13_missing_named_animations"], 77)
        self.assertEqual(v["r13_missing_flows"], 37)


class OwnerAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.expectations = audit.extract_expectations(REPO_ROOT)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.tmpdir = Path(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _run(self, bindings: dict) -> dict:
        path = self.tmpdir / "p18_flow_bindings.json"
        path.write_text(json.dumps(bindings, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return audit.audit_bindings(REPO_ROOT, path, self.expectations)

    def test_synthetic_complete_fixture_passes(self):
        report = self._run(_synthetic_bindings(self.expectations))
        self.assertEqual(report["status"], "pass")
        self.assertEqual(sum(report["gap_counts"].values()), 0, report["gap_counts"])
        self.assertEqual(report["gaps"]["flows"]["matched"], 37)
        self.assertEqual(report["gaps"]["navigation"]["matched"], 27)
        self.assertEqual(report["gaps"]["timers"]["matched_sites"], 5)
        self.assertEqual(report["gaps"]["timers"]["matched_handle_op_keys"], 8)
        self.assertEqual(report["gaps"]["timers"]["missing_handle_ops"], [])
        self.assertEqual(report["gaps"]["animations"]["matched"], 77)
        self.assertEqual(report["gaps"]["screens"]["seen"], 18)

    def test_empty_bindings_reports_all_gaps(self):
        report = self._run({"schema": "empty-fixture", "flows": [], "navigation": [],
                            "timers": [], "animations": [], "screens": []})
        self.assertEqual(report["status"], "gaps")
        c = report["gap_counts"]
        self.assertEqual(c["flows_missing"], 37)
        self.assertEqual(c["screens_missing"], 18)
        self.assertEqual(c["navigation_missing"], 27)
        self.assertEqual(c["explicit_edges_missing"], 18)
        self.assertEqual(c["runtime_overrides_missing"], 5)
        self.assertEqual(c["timer_sites_missing"], 5)
        self.assertEqual(c["timer_handle_ops_missing"], 14)
        self.assertEqual(c["timer_handle_op_keys_missing"], 8)
        self.assertEqual(c["animations_missing"], 77)

    def test_missing_flow_nav_timer_animation_detected(self):
        bindings = _synthetic_bindings(self.expectations)
        bindings["flows"] = [f for f in bindings["flows"] if f["id"] != "flow_19"]
        # drop one serialized rule direction (WB_Title Button_DeleteSaveGame Left)
        bindings["navigation"] = [
            n for n in bindings["navigation"]
            if not (n.get("package") == "WB_Title" and n.get("direction") == "Left"
                    and n.get("owner") == "Button_DeleteSaveGame")
        ]
        # drop one timer site + one handle op with a unique key
        sites = [t for t in bindings["timers"] if "delegate_function" in t]
        ops = [t for t in bindings["timers"] if t.get("kind") == "handle_op"]
        dropped_site = sites[0]
        dropped_op = next(t for t in ops if t["package"] == "WB_GameOver_Gauge")
        bindings["timers"] = [t for t in bindings["timers"]
                              if t is not dropped_site and t is not dropped_op]
        # drop one animation
        bindings["animations"] = [a for a in bindings["animations"]
                                  if not (a["package"] == "WB_Boot" and a["name"] == "Start_INST")]
        report = self._run(bindings)
        self.assertEqual(report["status"], "gaps")
        c = report["gap_counts"]
        self.assertEqual(c["flows_missing"], 1)
        self.assertEqual(report["gaps"]["flows"]["missing"][0]["id"], "flow_19")
        self.assertGreaterEqual(c["navigation_missing"], 1)
        self.assertGreaterEqual(c["explicit_edges_missing"], 1)
        self.assertEqual(c["timer_sites_missing"], 1)
        self.assertEqual(report["gaps"]["timers"]["missing_sites"][0]["package"],
                         dropped_site["package"])
        self.assertEqual(c["timer_handle_ops_missing"], 1)
        self.assertEqual(c["timer_handle_op_keys_missing"], 1)
        self.assertEqual(report["gaps"]["timers"]["missing_handle_ops"][0]["package"],
                         dropped_op["package"])
        self.assertEqual(report["gaps"]["timers"]["missing_handle_ops"][0]["handle_var"],
                         dropped_op["handle_var"])
        self.assertEqual(c["animations_missing"], 1)
        self.assertEqual(report["gaps"]["animations"]["missing"][0],
                         {"package": "WB_Boot", "name": "Start_INST", "display_label": "Start"})

    def test_extra_flow_detected(self):
        bindings = _synthetic_bindings(self.expectations)
        bindings["flows"].append({"id": "flow_99", "trigger": "bogus_event",
                                  "result": "nothing"})
        report = self._run(bindings)
        self.assertEqual(report["gap_counts"]["flows_extra"], 1)
        self.assertEqual(report["gaps"]["flows"]["extra"][0]["record"]["id"], "flow_99")

    def test_deterministic_json(self):
        bindings = _synthetic_bindings(self.expectations)
        a = self._run(bindings)
        b = self._run(bindings)
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))

    def test_report_contains_owner_claim_reconciliation(self):
        report = self._run({"schema": "empty-fixture"})
        rec = report["summary_reconciliation"]
        self.assertEqual(rec["owner_claims"],
                         {"flows": 37, "navigation": 33, "timers": 16, "enter_animations": 12})
        counts = rec["independent_counts"]
        self.assertEqual(counts["flows"], 37)
        self.assertEqual(counts["navigation_unique_bindings"], 27)
        self.assertEqual(counts["navigation_rule_directions"], 22)
        self.assertEqual(counts["navigation_runtime_overrides"], 5)
        self.assertEqual(counts["timer_sites"], 5)
        self.assertEqual(counts["timer_handle_ops"], 14)
        self.assertEqual(counts["named_animations"], 77)


if __name__ == "__main__":
    unittest.main()
