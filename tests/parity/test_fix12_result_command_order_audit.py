#!/usr/bin/env python3
"""Unit tests for tools/parity/fix12_result_command_order_audit.py (stdlib unittest).

Run:
  python tests/parity/test_fix12_result_command_order_audit.py -v
  python -m unittest tests.parity.test_fix12_result_command_order_audit -v
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.parity import fix12_result_command_order_audit as audit  # noqa: E402


def _write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


class ExpectedOrderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.spec = audit._load_spec(REPO, None)
        cls.expected = audit.expected_orders(cls.spec)

    def test_event010_decoded_order_matches_cooked_script(self) -> None:
        # Event/EVENT_010/CS_EVENT_010_00 top-level export order:
        # If FamOverkill{ShowOverkillBonus}, AddCoinBattleWin, HideCoinUI,
        # HideOverkillBonus, HideCoinUI, ShowLevelUp, StartSearchMode.
        eff = self.expected["CS_EVENT_010_00"]["effects"]
        self.assertEqual(
            [e["effect"] for e in eff],
            ["ShowOverkillBonus", "AddCoinBattleWin", "HideCoinUI",
             "HideOverkillBonus", "HideCoinUI", "ShowLevelUp",
             "StartSearchMode"],
        )
        self.assertTrue(eff[0]["conditional"])
        self.assertEqual(eff[0]["export_index"], 27)
        self.assertEqual(eff[1]["export_index"], 34)
        self.assertEqual(eff[2]["export_index"], 35)
        self.assertEqual(eff[3]["export_index"], 14)
        self.assertEqual(eff[4]["export_index"], 36)
        self.assertEqual(eff[5]["export_index"], 26)
        self.assertEqual(eff[6]["export_index"], 28)

    def test_draw_and_lose_decoded_orders(self) -> None:
        self.assertEqual(
            [e["effect"] for e in self.expected["CS_Battle_Draw"]["effects"]],
            ["AddCoinBattleWin", "HideCoinUI", "RestartMainGame"],
        )
        self.assertEqual(
            [e["effect"] for e in self.expected["CS_Battle_Lose"]["effects"]],
            ["StartSearchMode"],
        )


class TraceAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.expected = audit.expected_orders(audit._load_spec(REPO, None))

    def _audit(self, name: str, text: str) -> dict:
        with tempfile.TemporaryDirectory() as td:
            path = _write(Path(td) / name, text)
            return audit.audit_trace(path, self.expected)

    def test_correct_r15_block_passes(self) -> None:
        text = (
            "scenario=full_round\n"
            "1|1|enter|BustBartender\n"                 # 4-field row (no detail)
            "2|1|script|BustBartender|CS_EVENT_010_00 async\n"
            "3|1|script_completed|BustBartender|CS_EVENT_010_00\n"
            "4|1|script_command|BustBartender|ShowOverkillBonus\n"
            "5|1|script_command|BustBartender|AddCoinBattleWin PopCoinUI -> Delay(0.5)\n"
            "6|1|victory_coin|BustBartender|base=800 coins=1600\n"
            "7|1|add_coin|BustBartender|amount=1600 coin=0->1600\n"
            "8|1|script_command|BustBartender|HideCoinUI\n"
            "9|1|script_command|BustBartender|HideOverkillBonus\n"
            "10|1|script_command|BustBartender|HideCoinUI\n"
            "11|1|script_command|BustBartender|ShowLevelUp\n"
            "12|1|script_command|BustBartender|StartSearchMode win=true\n"
            "13|1|search_mode_start|BustBartender|SearchModeService::start(true, false)\n"
            "ticks=1\nhash=0123456789abcdef\n"
        )
        tr = self._audit("ok.txt", text)
        self.assertEqual(tr["rows"], 13)
        self.assertEqual(len(tr["blocks"]), 1)
        b = tr["blocks"][0]
        self.assertEqual(b["script"], "CS_EVENT_010_00")
        self.assertEqual(b["completion_ordering"], "completion_before_commands")
        self.assertEqual(b["status"], "MATCH", b["mismatches"])
        self.assertEqual(b["seq_range"], [4, 12])
        self.assertEqual(tr["mismatched_blocks"], 0)
        self.assertIn("CS_Battle_Win", tr["uncovered_targets"])

    def test_duplicate_hide_coin_ui_before_hide_overkill_fails(self) -> None:
        # Reproduces the pre-fix port ordering on owner head bab0a457:
        # HideCoinUI x2 consecutively before HideOverkillBonus.
        text = (
            "scenario=full_round\n"
            "1|1|script|BustBartender|CS_EVENT_010_00 async\n"
            "2|1|script_completed|BustBartender|CS_EVENT_010_00\n"
            "3|1|script_command|BustBartender|ShowOverkillBonus\n"
            "4|1|script_command|BustBartender|AddCoinBattleWin\n"
            "5|1|victory_coin|BustBartender|base=800 coins=1600\n"
            "6|1|script_command|BustBartender|HideCoinUI\n"
            "7|1|script_command|BustBartender|HideCoinUI\n"
            "8|1|script_command|BustBartender|HideOverkillBonus\n"
            "9|1|script_command|BustBartender|ShowLevelUp\n"
            "10|1|script_command|BustBartender|StartSearchMode win=true\n"
            "11|1|send_event|BustBartender|Turn.End\n"
        )
        tr = self._audit("bug.txt", text)
        self.assertEqual(len(tr["blocks"]), 1)
        b = tr["blocks"][0]
        self.assertEqual(b["status"], "MISMATCH")
        self.assertEqual(
            b["observed_order"],
            ["ShowOverkillBonus", "AddCoinBattleWin", "HideCoinUI", "HideCoinUI",
             "HideOverkillBonus", "ShowLevelUp", "StartSearchMode"],
        )
        kinds = [m["kind"] for m in b["mismatches"]]
        self.assertEqual(kinds.count("order_mismatch"), 2)
        self.assertNotIn("count_mismatch", kinds)

    def test_missing_second_hide_coin_ui_reports_count_mismatch(self) -> None:
        text = (
            "scenario=full_round\n"
            "1|1|script_completed|BustBartender|CS_EVENT_010_00\n"
            "2|1|script_command|BustBartender|ShowOverkillBonus\n"
            "3|1|script_command|BustBartender|AddCoinBattleWin\n"
            "4|1|script_command|BustBartender|HideCoinUI\n"
            "5|1|script_command|BustBartender|HideOverkillBonus\n"
            "6|1|script_command|BustBartender|ShowLevelUp\n"
            "7|1|script_command|BustBartender|StartSearchMode win=true\n"
        )
        tr = self._audit("missing.txt", text)
        b = tr["blocks"][0]
        self.assertEqual(b["status"], "MISMATCH")
        count = [m for m in b["mismatches"] if m["kind"] == "count_mismatch"]
        self.assertEqual(len(count), 1)
        self.assertEqual(count[0]["effect"], "HideCoinUI")
        self.assertEqual(count[0]["expected_count"], 2)
        self.assertEqual(count[0]["actual_count"], 1)

    def test_p20_jsonl_draw_block_passes(self) -> None:
        rows = [
            {"type": "event", "tick": 10, "name": "script",
             "data": {"seq": 1, "state": "BustBoth"}, "detail": "CS_Battle_Draw async"},
            {"type": "event", "tick": 10, "name": "script_completed",
             "data": {"seq": 2, "state": "BustBoth"}, "detail": "CS_Battle_Draw"},
            {"type": "event", "tick": 10, "name": "script_command",
             "data": {"seq": 3, "state": "BustBoth"}, "detail": "AddCoinBattleWin"},
            {"type": "event", "tick": 10, "name": "add_coin",
             "data": {"seq": 4, "state": "BustBoth"}, "detail": "amount=200"},
            {"type": "event", "tick": 10, "name": "script_command",
             "data": {"seq": 5, "state": "BustBoth"}, "detail": "HideCoinUI"},
            {"type": "event", "tick": 11, "name": "script_command",
             "data": {"seq": 6, "state": "BustBoth"}, "detail": "RestartMainGame"},
            {"type": "event", "tick": 11, "name": "transition",
             "data": {"seq": 7, "state": "BustBoth"}, "detail": "to=PlayDrinkToBoard"},
        ]
        text = "".join(json.dumps(r) + "\n" for r in rows)
        tr = self._audit("draw.jsonl", text)
        self.assertEqual(tr["format"], "p20_jsonl")
        self.assertEqual(tr["rows"], 7)
        b = tr["blocks"][0]
        self.assertEqual(b["script"], "CS_Battle_Draw")
        self.assertEqual(b["status"], "MATCH", b["mismatches"])
        self.assertEqual(b["observed_order"],
                         ["AddCoinBattleWin", "HideCoinUI", "RestartMainGame"])

    def test_script_row_barrier_splits_blocks(self) -> None:
        text = (
            "1|1|script|BustBartender|CS_EVENT_010_00\n"
            "2|1|script_command|BustBartender|AddCoinBattleWin\n"
            "3|1|script|BustBoth|CS_Battle_Draw\n"
            "4|1|script_completed|BustBoth|CS_Battle_Draw\n"
            "5|1|script_command|BustBoth|AddCoinBattleWin\n"
            "6|1|script_command|BustBoth|HideCoinUI\n"
            "7|1|script_command|BustBoth|RestartMainGame\n"
        )
        tr = self._audit("split.txt", text)
        self.assertEqual(len(tr["blocks"]), 2)
        self.assertEqual(tr["blocks"][0]["script"], "CS_EVENT_010_00")
        self.assertEqual(tr["blocks"][1]["script"], "CS_Battle_Draw")
        self.assertEqual(tr["blocks"][1]["status"], "MATCH", tr["blocks"][1]["mismatches"])


if __name__ == "__main__":
    unittest.main()
