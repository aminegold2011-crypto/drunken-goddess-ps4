"""Regression tests for the fix12a agent-28 abort/fail callback audit tool.

Final-tree context: fix12a's audit (`tools/gameplay/fix12a_agent28_abort_callback_audit.py`)
was written against the 5-argument `ctx.run_script` call shape. fix12b (a21
distinct OnFailed routing) changed GameOver's `CS_Battle_GameOver` call to the
6-argument shape `(script, async, on_done, args, on_done, on_done)` so on the
final merged fix12 tree the audit reported 44/45 with
`gameover_callbacks_shared_completion` FAIL even though the port matches the
original Kismet callbacks (OnCompleted @256/@279, OnAborted @320/@343,
OnFailed @384/@407 all enter the shared completion block @508).

These tests pin the corrected acceptance predicate: 5-arg (fallback) and
6-arg shared `on_done` are accepted; any distinct or empty-lambda OnFailed
handler is rejected.
"""
from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "gameplay" / "fix12a_agent28_abort_callback_audit.py"


def _load_tool():
    spec = importlib.util.spec_from_file_location(
        "fix12a_agent28_abort_callback_audit", TOOL)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class GameOverCallbackContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = _load_tool()

    def test_final_tree_six_arg_shared_on_done_passes(self):
        args = ["\"CS_Battle_GameOver\"", "true", "on_done",
                "ScriptRunArgs{}", "on_done", "on_done"]
        self.assertTrue(self.tool.gameover_callbacks_shared_completion_ok(args))

    def test_legacy_five_arg_fallback_passes(self):
        args = ["\"CS_Battle_GameOver\"", "true", "on_done",
                "ScriptRunArgs{}", "on_done"]
        self.assertTrue(self.tool.gameover_callbacks_shared_completion_ok(args))

    def test_distinct_on_failed_handler_fails(self):
        args = ["\"CS_Battle_GameOver\"", "true", "on_done",
                "ScriptRunArgs{}", "on_done", "on_script_aborted"]
        self.assertFalse(self.tool.gameover_callbacks_shared_completion_ok(args))

    def test_empty_lambda_on_failed_fails(self):
        # An explicit empty lambda would swallow OnFailed instead of running
        # the shared @508 completion block.
        args = ["\"CS_Battle_GameOver\"", "true", "on_done",
                "ScriptRunArgs{}", "on_done", "[]() {}"]
        self.assertFalse(self.tool.gameover_callbacks_shared_completion_ok(args))

    def test_distinct_on_aborted_handler_fails(self):
        args = ["\"CS_Battle_GameOver\"", "true", "on_done",
                "ScriptRunArgs{}", "on_script_aborted", "on_done"]
        self.assertFalse(self.tool.gameover_callbacks_shared_completion_ok(args))

    def test_wrong_completion_handler_fails(self):
        args = ["\"CS_Battle_GameOver\"", "true", "on_script_completed",
                "ScriptRunArgs{}", "on_done", "on_done"]
        self.assertFalse(self.tool.gameover_callbacks_shared_completion_ok(args))

    def test_wrong_arity_fails(self):
        self.assertFalse(self.tool.gameover_callbacks_shared_completion_ok(
            ["\"CS_Battle_GameOver\"", "true", "on_done", "ScriptRunArgs{}"]))
        self.assertFalse(self.tool.gameover_callbacks_shared_completion_ok(
            ["\"CS_Battle_GameOver\"", "true", "on_done",
             "ScriptRunArgs{}", "on_done", "on_done", "extra"]))

    def test_parser_reads_six_arg_gameover_call(self):
        source = (
            "void f() {\n"
            "  ctx.run_script(\"CS_Battle_GameOver\", true, on_done, "
            "ScriptRunArgs{}, on_done,\n"
            "                 on_done);\n"
            "}\n"
        )
        calls = self.tool.parse_ctx_run_script_calls(source)
        self.assertEqual(len(calls), 1)
        self.assertEqual(len(calls[0]["args"]), 6)
        self.assertTrue(self.tool.gameover_callbacks_shared_completion_ok(
            calls[0]["args"]))


if __name__ == "__main__":
    unittest.main()
