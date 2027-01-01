#!/usr/bin/env python3
"""Tests for tools/parity/fix12_agent6_coin_flow_order_audit.py (stdlib unittest).

Run from the repo root:
  python tests/parity/test_fix12_agent6_coin_flow_order_audit.py -v
  python -m unittest tests.parity.test_fix12_agent6_coin_flow_order_audit -v
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "parity" / "fix12_agent6_coin_flow_order_audit.py"
DECODED_SHA = "4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c"


def load_tool():
    spec = importlib.util.spec_from_file_location("fix12_agent6_audit", TOOL)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class Fix12Agent6CoinFlowOrderAuditTests(unittest.TestCase):
    def test_tool_passes_on_repo(self):
        proc = subprocess.run([sys.executable, str(TOOL), "--repo", str(REPO), "--quiet"],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("PASS: 93/93 checks", proc.stdout)
        self.assertIn(DECODED_SHA, proc.stdout)

    def test_audit_facts_from_original_decoded_scripts(self):
        mod = load_tool()
        result = mod.audit(REPO)
        self.assertEqual(result["source"]["event_scripts_decoded_sha256"], DECODED_SHA)
        self.assertTrue(result["summary"]["ok"], result["summary"])
        self.assertEqual(result["summary"]["total"], 93)
        ev = result["decoded"]["CS_EVENT_010_00"]
        self.assertEqual(ev["hide_coin_ui"], [20, 41])
        self.assertEqual(ev["hide_coin_ui_exports"], [35, 36])
        self.assertEqual(ev["hide_after_overkill"], 1)
        self.assertEqual(ev["order"], [
            "ShowOverkillBonus@7", "AddCoinBattleWin@8", "HideCoinUI@20",
            "HideOverkillBonus@21", "HideCoinUI@41", "ShowLevelUp@44",
            "StartSearchMode@46",
        ])
        win = result["decoded"]["CS_Battle_Win"]
        self.assertEqual(win["hide_coin_ui"], [53])
        self.assertEqual(win["hide_after_overkill"], 0)
        self.assertTrue(win["nested_show_overkill"])
        draw = result["decoded"]["CS_Battle_Draw"]
        self.assertEqual(draw["hide_coin_ui"], [30])
        self.assertEqual(draw["order"],
                         ["AddCoinBattleWin@26", "HideCoinUI@30", "RestartMainGame@45"])
        self.assertEqual(result["decoded"]["CS_Battle_Lose"]["hide_coin_ui"], [])
        self.assertEqual(result["port_plans"]["CS_EVENT_010_00"]["hide_coin_ui_count"], 2)
        self.assertEqual(
            result["port_plans"]["CS_EVENT_010_00"]["hide_coin_ui_after_overkill_count"], 1)

    def test_deterministic_json(self):
        with tempfile.TemporaryDirectory() as td:
            a = Path(td) / "a.json"
            b = Path(td) / "b.json"
            for out in (a, b):
                proc = subprocess.run(
                    [sys.executable, str(TOOL), "--repo", str(REPO), "--json", str(out), "--quiet"],
                    capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(a.read_bytes(), b.read_bytes())

    def test_detects_wrong_count_and_wrong_placement(self):
        mod = load_tool()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "analysis" / "gameplay").mkdir(parents=True)
            (root / "src" / "gameplay").mkdir(parents=True)
            shutil.copy2(REPO / "analysis" / "gameplay" / "event_scripts_decoded.json",
                         root / "analysis" / "gameplay" / "event_scripts_decoded.json")
            scoring = (REPO / "src" / "gameplay" / "scoring.cpp").read_text(encoding="utf-8")
            session = (REPO / "src" / "gameplay" / "main_game_session.cpp").read_text(
                encoding="utf-8")
            # Break 1: CS_EVENT_010_00 count 2 -> 1 (pre-a44 state).
            broken_scoring = scoring.replace(
                "out.hide_coin_ui_count = 2; // HideCoinUI export 35 @exec 20 + export 36 @exec 41",
                "out.hide_coin_ui_count = 1; // regressed", 1).replace(
                "out.hide_coin_ui_after_overkill_count = 1;",
                "out.hide_coin_ui_after_overkill_count = 0; // regressed", 1)
            # Break 2: emit the after-overkill HideCoinUI before HideOverkillBonus
            # (a44 loop placement, no split).
            broken_session = session.replace(
                "    for (int i = 0; i < hide_coin_ui_after; ++i) {\n        emit_hide_coin_ui();\n    }\n",
                "", 1).replace(
                "    for (int i = 0; i < hide_coin_ui_before; ++i) {\n        emit_hide_coin_ui();\n    }\n",
                "    for (int i = 0; i < hide_coin_ui_total; ++i) {\n        emit_hide_coin_ui();\n    }\n",
                1)
            self.assertNotEqual(scoring, broken_scoring)
            self.assertNotEqual(session, broken_session)
            (root / "src" / "gameplay" / "scoring.cpp").write_text(broken_scoring, encoding="utf-8")
            (root / "src" / "gameplay" / "main_game_session.cpp").write_text(
                broken_session, encoding="utf-8")
            bad = mod.audit(root)
            failed = {c["id"] for c in bad["checks"] if not c["ok"]}
            self.assertIn("port.CS_EVENT_010_00.hide_coin_ui_count", failed)
            self.assertIn("port.CS_EVENT_010_00.hide_coin_ui_after_overkill_count", failed)
            self.assertIn("port.session.hide_coin_after_overkill", failed)


if __name__ == "__main__":
    unittest.main()
