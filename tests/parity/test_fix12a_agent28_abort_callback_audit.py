#!/usr/bin/env python3
"""Tests for tools/gameplay/fix12a_agent28_abort_callback_audit.py (stdlib unittest).

Run from the repo root:
  python tests/parity/test_fix12a_agent28_abort_callback_audit.py -v
  python -m unittest tests.parity.test_fix12a_agent28_abort_callback_audit -v
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL_REL = Path("tools/gameplay/fix12a_agent28_abort_callback_audit.py")
COPIED = [
    "src/gameplay/main_game_session.cpp",
    "src/gameplay/scoring.cpp",
    "src/gameplay/scoring.h",
    "analysis/gameplay/event_scripts_decoded.json",
]


def make_temp_repo() -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="fix12a_a28_audit_"))
    for rel in COPIED + [str(TOOL_REL)]:
        dst = tmp / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / rel, dst)
    return tmp


def run_tool(root: Path, out_json: Path | None = None) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(root / TOOL_REL)]
    if out_json is not None:
        cmd += ["--json", str(out_json)]
    return subprocess.run(cmd, capture_output=True, text=True)


class Fix12aAgent28AbortAuditTests(unittest.TestCase):
    def tearDown(self):
        for attr in ("tmp",):
            root = getattr(self, attr, None)
            if root is not None and Path(root).exists():
                shutil.rmtree(root, ignore_errors=True)

    def _load_json(self, proc):
        data = json.loads((Path(self.tmp) / "out.json").read_text(encoding="utf-8"))
        return data, {c["name"]: c for c in data["checks"]}

    def test_tool_passes_on_repo(self):
        proc = run_tool(REPO)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("57/57 checks passed", proc.stdout)

    def test_ctrl_abort_reuses_completion_handler_fails(self):
        self.tmp = make_temp_repo()
        p = Path(self.tmp) / "src/gameplay/main_game_session.cpp"
        text = p.read_text(encoding="utf-8")
        old = ("ctx.run_script(\"CS_Battle_Draw\", true, on_script_completed, ScriptRunArgs{},\n"
               "                       on_script_aborted, {}, execute_script_body);")
        new = ("ctx.run_script(\"CS_Battle_Draw\", true, on_script_completed, ScriptRunArgs{},\n"
               "                       on_script_completed, {}, execute_script_body);")
        self.assertIn(old, text)
        p.write_text(text.replace(old, new, 1), encoding="utf-8")
        proc = run_tool(Path(self.tmp), Path(self.tmp) / "out.json")
        self.assertNotEqual(proc.returncode, 0)
        data, checks = self._load_json(proc)
        self.assertFalse(checks["BustBothState_abort_handler_distinct"]["ok"])
        self.assertFalse(checks["BustBothState_split_7arg_call"]["ok"])
        self.assertLess(data["passed"], data["total"])

    def test_ctrl_body_after_script_completed_fails(self):
        self.tmp = make_temp_repo()
        p = Path(self.tmp) / "src/gameplay/main_game_session.cpp"
        text = p.read_text(encoding="utf-8")
        old = ("        if (body) {\n"
               "            body();\n"
               "        }\n"
               "        if (running_scripts > 0) {\n"
               "            --running_scripts;\n"
               "        }\n"
               "        last_script_completed = script_copy;\n"
               "        record(\"script_completed\", active_trace_name(*this), current_tick, script_copy);\n")
        new = ("        if (running_scripts > 0) {\n"
               "            --running_scripts;\n"
               "        }\n"
               "        last_script_completed = script_copy;\n"
               "        record(\"script_completed\", active_trace_name(*this), current_tick, script_copy);\n"
               "        if (body) {\n"
               "            body();\n"
               "        }\n")
        self.assertIn(old, text)
        p.write_text(text.replace(old, new, 1), encoding="utf-8")
        proc = run_tool(Path(self.tmp), Path(self.tmp) / "out.json")
        self.assertNotEqual(proc.returncode, 0)
        _, checks = self._load_json(proc)
        self.assertFalse(checks["run_script_body_before_script_completed"]["ok"])

    def test_ctrl_abort_lambda_calls_body_fails(self):
        self.tmp = make_temp_repo()
        p = Path(self.tmp) / "src/gameplay/main_game_session.cpp"
        text = p.read_text(encoding="utf-8")
        old = ('            c.record("script_abort_handler", "BustBoth", machine->tick_index(),\n'
               '                     "CS_Battle_Draw OnAborted @532/OnFailed @508 -> "\n'
               '                     "K2_EndAbility @10 (no script commands)");\n')
        new = old + "            SessionContext& cc = *self;\n            apply_battle_result_script_commands(cc, \"BustBoth\", 0, \"CS_Battle_Draw\", scoring::BattleCoinFlowPlan{});\n"
        self.assertIn(old, text)
        p.write_text(text.replace(old, new, 1), encoding="utf-8")
        proc = run_tool(Path(self.tmp), Path(self.tmp) / "out.json")
        self.assertNotEqual(proc.returncode, 0)
        _, checks = self._load_json(proc)
        self.assertFalse(checks["BustBothState_abort_lambda_no_continuation"]["ok"])

    def test_ctrl_hide_coin_ui_after_overkill_reverted_fails(self):
        self.tmp = make_temp_repo()
        p = Path(self.tmp) / "src/gameplay/scoring.cpp"
        text = p.read_text(encoding="utf-8")
        old = "out.hide_coin_ui_after_overkill_count = 1;"
        self.assertIn(old, text)
        p.write_text(text.replace(old, "out.hide_coin_ui_after_overkill_count = 0;", 1), encoding="utf-8")
        proc = run_tool(Path(self.tmp), Path(self.tmp) / "out.json")
        self.assertNotEqual(proc.returncode, 0)
        _, checks = self._load_json(proc)
        self.assertFalse(checks["plan_event010_hide_coin_ui_after_overkill_is_1"]["ok"])


if __name__ == "__main__":
    unittest.main()
