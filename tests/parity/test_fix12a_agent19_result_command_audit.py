#!/usr/bin/env python3
"""Tests for tools/parity/fix12a_agent19_result_command_audit.py (stdlib unittest only).

Run from the repo root:
  python tests/parity/test_fix12a_agent19_result_command_audit.py -v
  python -m unittest tests.parity.test_fix12a_agent19_result_command_audit -v
"""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "parity" / "fix12a_agent19_result_command_audit.py"
SCRIPTS_JSON = REPO / "analysis" / "gameplay" / "event_scripts_decoded.json"
EVIDENCE_DIR = REPO / "reports" / "evidence" / "fix12a" / "agent-19"

# Current session trace shape on a20/fix12 head: the decoded script commands
# record after script_completed (a34 slice moves them before; the audit
# reports that ordering as observational info, not a failure).
GOOD_010_ROWS = [
    "1|1|overkill|Cheer|player=2/14 fam=118/6 excess=112 margin=10 overkill=true alcohol_score=120",
    "2|20|script|BustBartender|CS_EVENT_010_00 async",
    "3|20|script_completed|BustBartender|CS_EVENT_010_00",
    "4|20|script_command|BustBartender|ShowOverkillBonus",
    "5|20|script_command|BustBartender|AddCoinBattleWin PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin",
    "6|20|script_command|BustBartender|HideCoinUI",
    "7|20|script_command|BustBartender|HideOverkillBonus",
    "8|20|script_command|BustBartender|HideCoinUI",
    "9|20|script_command|BustBartender|ShowLevelUp",
    "10|20|script_command|BustBartender|StartSearchMode win=true",
    "11|20|transition|BustBartender|to=ChoiseSkillItem T26",
]

BAD_010_ROWS = [
    "1|1|overkill|Cheer|player=2/14 fam=118/6 excess=112 margin=10 overkill=true alcohol_score=120",
    "2|20|script|BustBartender|CS_EVENT_010_00 async",
    "3|20|script_completed|BustBartender|CS_EVENT_010_00",
    "4|20|script_command|BustBartender|ShowOverkillBonus",
    "5|20|script_command|BustBartender|AddCoinBattleWin PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin",
    "6|20|script_command|BustBartender|HideCoinUI",
    "7|20|script_command|BustBartender|HideCoinUI",
    "8|20|script_command|BustBartender|HideOverkillBonus",
    "9|20|script_command|BustBartender|ShowLevelUp",
    "10|20|script_command|BustBartender|StartSearchMode win=true",
    "11|20|transition|BustBartender|to=ChoiseSkillItem T26",
]


def with_script_completed_after_commands(rows):
    completed = [r for r in rows if "|script_completed|" in r]
    rest = [r for r in rows if "|script_completed|" not in r]
    last_cmd = max(i for i, r in enumerate(rest) if "|script_command|" in r)
    return rest[:last_cmd + 1] + completed + rest[last_cmd + 1:]


def load_tool_module():
    spec = importlib.util.spec_from_file_location("fix12a_agent19_audit", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_trace(directory: Path, rows) -> Path:
    path = directory / "trace.txt"
    path.write_text(
        "scenario=full_round\n" + "\n".join(rows) +
        "\nticks=20\nstates=BustBartender,BustBoth\nhash=synthetic\n",
        encoding="utf-8",
    )
    return path


def run_tool(rows):
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        trace = write_trace(tmp_path, rows)
        out = tmp_path / "out.json"
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", str(TOOL), "--repo", str(REPO),
             "--trace", str(trace), "--json-out", str(out)],
            capture_output=True, text=True, encoding="utf-8", errors="replace")
        evidence = json.loads(out.read_text(encoding="utf-8")) if out.exists() else None
        return proc, evidence


class Fix12aAgent19ResultCommandAuditTests(unittest.TestCase):
    def test_decoded_oracle_sequences(self):
        tool = load_tool_module()
        doc = json.loads(SCRIPTS_JSON.read_text(encoding="utf-8"))
        expected_true = {
            "CS_EVENT_010_00": ["ShowOverkillBonus", "AddCoinBattleWin", "HideCoinUI",
                                "HideOverkillBonus", "HideCoinUI", "ShowLevelUp",
                                "StartSearchMode"],
            "CS_Battle_Win": ["ShowOverkillBonus", "AddCoinBattleWin", "HideCoinUI",
                              "HideOverkillBonus", "ShowLevelUp", "StartSearchMode"],
            "CS_Battle_Draw": ["AddCoinBattleWin", "HideCoinUI", "RestartMainGame"],
        }
        expected_false = {
            "CS_EVENT_010_00": ["AddCoinBattleWin", "HideCoinUI", "HideOverkillBonus",
                                "HideCoinUI", "ShowLevelUp", "StartSearchMode"],
            "CS_Battle_Win": ["AddCoinBattleWin", "HideCoinUI", "HideOverkillBonus",
                              "ShowLevelUp", "StartSearchMode"],
            "CS_Battle_Draw": ["AddCoinBattleWin", "HideCoinUI", "RestartMainGame"],
        }
        for name in expected_true:
            asset = tool.find_asset(doc, name)
            true_flow = tool.decode_expected_flow(asset, True)
            false_flow = tool.decode_expected_flow(asset, False)
            self.assertEqual(true_flow["tokens"], expected_true[name], name)
            self.assertEqual(false_flow["tokens"], expected_false[name], name)
            self.assertEqual(true_flow["unmodeled_conditionals"], [], name)
            self.assertEqual(false_flow["unmodeled_conditionals"], [], name)

    def test_good_cs_event_010_00_order_passes(self):
        proc, evidence = run_tool(GOOD_010_ROWS)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("PASS: 1 result-script run(s)", proc.stdout)
        self.assertTrue(evidence["passed"])
        self.assertEqual(evidence["summary"]["checks_failed"], 0)
        run = evidence["runs"][0]
        self.assertTrue(run["ok"])
        self.assertEqual(run["observed_tokens"], run["expected_tokens"])
        self.assertFalse(run["commands_before_script_completed"])

    def test_old_loop_order_fails_with_exact_mismatch(self):
        proc, evidence = run_tool(BAD_010_ROWS)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertFalse(evidence["passed"])
        self.assertEqual(evidence["summary"]["runs_failed"], 1)
        run = evidence["runs"][0]
        self.assertFalse(run["ok"])
        self.assertEqual(run["expected_tokens"], [
            "ShowOverkillBonus", "AddCoinBattleWin", "HideCoinUI",
            "HideOverkillBonus", "HideCoinUI", "ShowLevelUp", "StartSearchMode"])
        self.assertEqual(run["observed_tokens"], [
            "ShowOverkillBonus", "AddCoinBattleWin", "HideCoinUI",
            "HideCoinUI", "HideOverkillBonus", "ShowLevelUp", "StartSearchMode"])
        self.assertIn("order mismatch CS_EVENT_010_00", proc.stdout)

    def test_commands_before_script_completed_is_accepted_and_reported(self):
        rows = with_script_completed_after_commands(GOOD_010_ROWS)
        proc, evidence = run_tool(rows)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertTrue(evidence["runs"][0]["commands_before_script_completed"])

    def test_win_and_draw_scripts_observed(self):
        rows = [
            "1|1|overkill|Cheer|player=2/14 fam=118/6 excess=112 margin=10 overkill=true alcohol_score=120",
            "2|20|script|BustBartender|CS_Battle_Win async",
            "3|20|script_command|BustBartender|ShowOverkillBonus",
            "4|20|script_command|BustBartender|AddCoinBattleWin PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin",
            "5|20|script_command|BustBartender|HideCoinUI",
            "6|20|script_command|BustBartender|HideOverkillBonus",
            "7|20|script_command|BustBartender|ShowLevelUp",
            "8|20|script_command|BustBartender|StartSearchMode win=true",
            "9|20|script_completed|BustBartender|CS_Battle_Win",
            "10|20|transition|BustBartender|to=ChoiseSkillItem T26",
            "11|30|script|BustBoth|CS_Battle_Draw async",
            "12|30|script_command|BustBoth|AddCoinBattleWin PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin",
            "13|30|script_command|BustBoth|HideCoinUI",
            "14|30|script_command|BustBoth|RestartMainGame",
            "15|30|script_completed|BustBoth|CS_Battle_Draw",
            "16|30|transition|BustBoth|to=Start T27",
        ]
        proc, evidence = run_tool(rows)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(evidence["trace_summary"]["observed_scripts"],
                         ["CS_Battle_Draw", "CS_Battle_Win"])
        self.assertTrue(all(r["ok"] for r in evidence["runs"]))

    def test_committed_evidence_pins_runs(self):
        prefix = json.loads((EVIDENCE_DIR / "result_command_audit_prefix_baseline.json")
                            .read_text(encoding="utf-8"))
        postfix = json.loads((EVIDENCE_DIR / "result_command_audit_postfix.json")
                             .read_text(encoding="utf-8"))
        self.assertFalse(prefix["passed"])
        self.assertEqual(prefix["summary"]["runs_failed"], 1)
        self.assertTrue(postfix["passed"])
        self.assertEqual(postfix["summary"]["runs_failed"], 0)
        self.assertEqual(postfix["trace_summary"]["hash"], "4ad6ae2c8637439e")
        self.assertEqual(postfix["runs"][0]["observed_tokens"], [
            "ShowOverkillBonus", "AddCoinBattleWin", "HideCoinUI",
            "HideOverkillBonus", "HideCoinUI", "ShowLevelUp", "StartSearchMode"])


if __name__ == "__main__":
    unittest.main()
