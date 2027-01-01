#!/usr/bin/env python3
"""Tests for tools/parity/fix12_script_command_spec.py (stdlib unittest only).

Run from the repo root:
  python tests/parity/test_fix12_script_command_spec.py -v
  python -m unittest tests.parity.test_fix12_script_command_spec -v

The committed evidence JSON (reports/evidence/fix12/agent-49/
fix12_script_command_spec.json) was emitted against the original shipping exe
pinned at sha256 9c657b7870...aa082.  CI without the original cache runs the
script spec in --skip-exe mode and verifies source + scripts against the
committed evidence; when DG_ORIGINAL_EXE (or the default cache path) is present
the full exe-anchor comparison is exercised too.
"""

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "parity" / "fix12_script_command_spec.py"
EVIDENCE = REPO / "reports" / "evidence" / "fix12" / "agent-49" / "fix12_script_command_spec.json"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)


def run_tool(args):
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(TOOL), "--repo", str(REPO)] + args,
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )


class Fix12ScriptCommandSpecTests(unittest.TestCase):
    def test_evidence_exists_and_pins_source(self):
        self.assertTrue(EVIDENCE.exists(), f"missing evidence: {EVIDENCE}")
        ev = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        self.assertEqual(ev["schema"], "dgps4.fix12.script_command_spec/1")
        self.assertEqual(ev["source"]["event_scripts_decoded"]["sha256"],
                         "4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c")
        self.assertEqual(len(ev["scripts"]), 6)
        self.assertTrue(all(c["ok"] for c in ev["checks"]["script_checks"]))
        self.assertTrue(all(c["ok"] for c in ev["checks"]["exe_checks"]))
        self.assertEqual(len(ev["checks"]["script_checks"]), 81)
        self.assertEqual(len(ev["checks"]["exe_checks"]), 7)

    def test_skip_exe_check_matches_evidence(self):
        proc = run_tool(["--skip-exe", "--check", str(EVIDENCE), "--quiet"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("CHECK PASS", proc.stdout)
        self.assertIn("PASS: 81 script checks", proc.stdout)

    def test_generated_spec_is_deterministic(self):
        a = run_tool(["--skip-exe"])
        b = run_tool(["--skip-exe"])
        self.assertEqual(a.returncode, 0, a.stdout + a.stderr)
        self.assertEqual(b.returncode, 0, b.stdout + b.stderr)
        self.assertEqual(a.stdout, b.stdout)
        self.assertIn("script_checks=81/81 exe_checks=0/0", a.stdout)
        self.assertIn("exe: SKIPPED", a.stdout)
        ev = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        self.assertRegex(a.stdout, r"spec_canonical_sha256=[0-9a-f]{64}")
        self.assertRegex(ev["spec_canonical_sha256"], r"^[0-9a-f]{64}$")

    def test_key_fix12_script_facts(self):
        ev = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        draw = {(e["effect"], e["exec_index"]) for e in ev["scripts"]["CS_Battle_Draw"]["result_flow"]}
        self.assertIn(("AddCoinBattleWin", 26), draw)
        self.assertIn(("HideCoinUI", 30), draw)
        self.assertIn(("RestartMainGame", 45), draw)
        win = ev["scripts"]["CS_Battle_Win"]
        self.assertEqual([e["exec_index"] for e in win["result_flow"] if e["effect"] == "AddCoinBattleWin"], [26])
        self.assertEqual([e["exec_index"] for e in win["result_flow"] if e["effect"] == "StartSearchMode"],
                         [66, 79, 92])
        lose = ev["scripts"]["CS_Battle_Lose"]
        ssm = [e for e in lose["result_flow"] if e["effect"] == "StartSearchMode"]
        self.assertEqual([(e["exec_index"], e["params"]) for e in ssm], [(18, {"Win": False})])
        go = ev["scripts"]["CS_Battle_GameOver"]["result_flow"]
        ach = [e for e in go if e["effect"] == "AchieveEnding"]
        self.assertEqual([(e["exec_index"], e["params"]["EndingID"]) for e in ach], [(5, 1)])
        e020 = ev["scripts"]["CS_EVENT_020_00"]
        self.assertEqual(len(e020["dialogues"]), 7)
        self.assertTrue(all(r["target_in_decoded_assets"] for r in e020["run_scripts"]))

    def test_exe_anchors_when_original_available(self):
        exe = Path(os.environ.get("DG_ORIGINAL_EXE", str(DEFAULT_EXE)))
        if not exe.exists():
            self.skipTest("original shipping exe not present (set DG_ORIGINAL_EXE or run bin/ps4-fetch.py ensure)")
        proc = run_tool(["--exe", str(exe), "--check", str(EVIDENCE)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("CHECK PASS", proc.stdout)
        self.assertIn("PASS: 81 script checks, 7 exe checks", proc.stdout)
        ev = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        self.assertIn(f"spec_canonical_sha256={ev['spec_canonical_sha256']}", proc.stdout)
        self.assertIn("anchors_ok=23/23 classes_ok=57/57", proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
