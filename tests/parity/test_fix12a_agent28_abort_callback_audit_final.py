#!/usr/bin/env python3
"""Unit tests for tools/gameplay/fix12a_agent28_abort_callback_audit.py on the
merged fix12 final tree (agent-6 helper).

The audit was written on the fix12a slice tree where GameOverState called
CS_Battle_GameOver with 5 args (complete=on_done, aborted=on_done, no
on_failed -> runner fallback).  After fix12b F5 merged (a21 OnFailed routing,
1ea063f7) the call has 6 args with explicit failed=on_done (distinct OnFailed
@384 -> @407 -> shared @508 completion).  These tests pin:

  * real tree: audit exits 0 with 45/45 checks and records the 6-arg GameOver
    call (complete=aborted=failed=on_done);
  * negative control: a wrong OnFailed handler (ScriptDone{}) fails the
    gameover_callbacks_shared_completion check and exits 1;
  * legacy control: the 5-arg fix12a-slice call shape is still accepted.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = REPO_ROOT / "tools" / "gameplay" / "fix12a_agent28_abort_callback_audit.py"
SRC = REPO_ROOT / "src" / "gameplay" / "main_game_session.cpp"
DECODED = REPO_ROOT / "analysis" / "gameplay" / "event_scripts_decoded.json"

GAMEOVER_CALL_RE = re.compile(
    r'ctx\.run_script\("CS_Battle_GameOver", true, on_done, ScriptRunArgs\{\}, on_done,\s*\n\s*on_done\);'
)


def _run_tool(work_root: Path, out_json: Path) -> subprocess.CompletedProcess:
    tool = work_root / "tools" / "gameplay" / TOOL.name
    return subprocess.run(
        [sys.executable, str(tool), "--json", str(out_json)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )


def _make_tree(tmp: Path) -> Path:
    root = tmp / "tree"
    (root / "tools" / "gameplay").mkdir(parents=True)
    (root / "src" / "gameplay").mkdir(parents=True)
    (root / "analysis" / "gameplay").mkdir(parents=True)
    shutil.copyfile(TOOL, root / "tools" / "gameplay" / TOOL.name)
    shutil.copyfile(SRC, root / "src" / "gameplay" / "main_game_session.cpp")
    shutil.copyfile(DECODED, root / "analysis" / "gameplay" / "event_scripts_decoded.json")
    return root


class FinalTreeAuditTests(unittest.TestCase):
    def test_real_final_tree_passes_45_of_45_with_six_arg_gameover(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "audit.json"
            proc = subprocess.run(
                [sys.executable, str(TOOL), "--json", str(out)],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("45/45 checks passed", proc.stdout)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(data["passed"], data["total"])
            self.assertEqual(data["total"], 45)
            by_name = {c["name"]: c for c in data["checks"]}
            go = by_name["gameover_callbacks_shared_completion"]
            self.assertTrue(go["ok"])
            self.assertIn("failed=on_done", go["detail"])
            self.assertIn("argc=6", go["detail"])
            sites = [s for s in data["callable_run_script_sites"]
                     if s["class"] == "GameOverState"
                     and s["script"] == '"CS_Battle_GameOver"']
            self.assertEqual(len(sites), 1)
            self.assertEqual(sites[0]["n_args"], 6)
            self.assertEqual(sites[0]["complete"], "on_done")
            self.assertEqual(sites[0]["aborted"], "on_done")
            self.assertEqual(sites[0]["failed"], "on_done")

    def test_wrong_on_failed_handler_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_tree(Path(tmp))
            src = root / "src" / "gameplay" / "main_game_session.cpp"
            text = src.read_text(encoding="utf-8")
            mutated, n = GAMEOVER_CALL_RE.subn(
                'ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, on_done,\n'
                '                       ScriptDone{});', text)
            self.assertEqual(n, 1, "expected exactly one 6-arg GameOver call")
            src.write_text(mutated, encoding="utf-8")
            out = Path(tmp) / "audit.json"
            proc = _run_tool(root, out)
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            data = json.loads(out.read_text(encoding="utf-8"))
            by_name = {c["name"]: c for c in data["checks"]}
            self.assertFalse(by_name["gameover_callbacks_shared_completion"]["ok"])
            self.assertEqual(data["passed"], data["total"] - 1)

    def test_legacy_five_arg_slice_shape_still_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_tree(Path(tmp))
            src = root / "src" / "gameplay" / "main_game_session.cpp"
            text = src.read_text(encoding="utf-8")
            mutated, n = GAMEOVER_CALL_RE.subn(
                'ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, on_done);',
                text)
            self.assertEqual(n, 1, "expected exactly one 6-arg GameOver call")
            src.write_text(mutated, encoding="utf-8")
            out = Path(tmp) / "audit.json"
            proc = _run_tool(root, out)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(out.read_text(encoding="utf-8"))
            by_name = {c["name"]: c for c in data["checks"]}
            go = by_name["gameover_callbacks_shared_completion"]
            self.assertTrue(go["ok"])
            self.assertIn("failed=<fallback>", go["detail"])
            self.assertIn("argc=5", go["detail"])


if __name__ == "__main__":
    unittest.main()
