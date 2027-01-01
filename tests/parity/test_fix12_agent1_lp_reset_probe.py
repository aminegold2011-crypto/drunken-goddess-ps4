#!/usr/bin/env python3
"""Offline tests for tools/parity/fix12_agent1_lp_reset_probe.py.

Run from the repo root:
  python tests/parity/test_fix12_agent1_lp_reset_probe.py -v
  python -m unittest tests.parity.test_fix12_agent1_lp_reset_probe -v

These tests do not need the original exe: they exercise the recovered reset/LP
model over the committed DT_PlayerLevelStatus rows, the offline tool run
(model + DT pin + host source checks) and the call-target decoder.
"""
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "parity" / "fix12_agent1_lp_reset_probe.py"
DT_PATH = REPO / "analysis" / "gameplay" / "extracted" / "data" / "tables" / "DT_PlayerLevelStatus.json"


def load_tool():
    spec = importlib.util.spec_from_file_location("fix12_agent1_lp_reset_probe", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Fix12Agent1LpResetProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_tool()
        cls.dt = json.loads(DT_PATH.read_text(encoding="utf-8"))
        cls.mod.DT_ROWS.clear()
        cls.mod.DT_ROWS.update(cls.dt["rows"])

    def test_model_vectors_all_pass(self):
        results, problems = self.mod.run_model_vectors()
        self.assertEqual(problems, [])
        self.assertEqual(len(results), len(self.mod.MODEL_VECTORS))
        self.assertTrue(all(r["ok"] for r in results))

    def test_ctor_default_lp_zero_not_initial_lp_three(self):
        out = self.mod.model_reset_lp(1, 0, 0, 5, 1)
        self.assertEqual(out, {"difficulty": 0, "effective_xp": 0, "level": 1,
                               "lp": 0, "max_lp": 0})

    def test_reset_recomputes_lp_from_level_row(self):
        # Saved level 1 but saved XP 63 recomputes level 3 -> LP 1 (not saved LP,
        # not a constant initial_lp=3).
        out = self.mod.model_reset_lp(1, 63, 0, 5, 1)
        self.assertEqual((out["level"], out["lp"], out["max_lp"]), (3, 1, 1))
        # Saved level 1, XP 523, final game level 5 forces Hard thresholds.
        out = self.mod.model_reset_lp(1, 523, 0, 5, 5)
        self.assertEqual((out["difficulty"], out["level"], out["lp"]), (1, 10, 3))

    def test_dt_lp_bands_match_pinned_table(self):
        self.assertEqual(
            self.mod.DT_SHA256,
            "f8f6cfe566181998aec867b567b68f6215801937254f43831a9ef7ce2b0a2ccf")
        lp = {i: self.dt["rows"][str(i)]["LP"] for i in range(1, 21)}
        self.assertEqual(lp, self.mod.DT_LP_BANDS)
        self.assertEqual(lp[1], 0)
        self.assertEqual(lp[2], 0)
        self.assertEqual(lp[3], 1)
        self.assertEqual(lp[10], 3)
        self.assertEqual(lp[20], 3)

    def test_difficulty_override_and_demo_flag(self):
        self.assertEqual(self.mod.model_effective_difficulty(0, 5, 5), 1)
        self.assertEqual(self.mod.model_effective_difficulty(0, 5, 4), 0)
        self.assertEqual(self.mod.model_effective_difficulty(0, 5, 5, demo=True), 0)
        self.assertEqual(self.mod.model_effective_difficulty(1, 1, 1), 1)

    def test_effective_xp_floor_clamp_f32(self):
        self.assertEqual(self.mod.model_effective_total_xp(100, 1, 1.5), 150)
        self.assertEqual(self.mod.model_effective_total_xp(101, 1, 1.5), 151)
        self.assertEqual(self.mod.model_effective_total_xp(100, 0, 1.5), 100)
        self.assertEqual(self.mod.model_effective_total_xp(-5, 0), 0)
        self.assertEqual(self.mod.model_effective_total_xp(10**12, 0), 2147483647)

    def test_rel32_call_target_decoder(self):
        raw = bytes.fromhex("e8ed920e00")
        self.assertEqual(self.mod.rel32_target(0x144d273fe, raw), 0x144e106f0)
        self.assertIsNone(self.mod.rel32_target(0x144d273fe, b"\x90"))

    def test_offline_cli_passes(self):
        proc = subprocess.run(
            [sys.executable, str(TOOL), "--repo", str(REPO), "--offline", "--stdout-only"],
            cwd=str(REPO), capture_output=True, text=True, timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("verdict: PASS", proc.stdout)
        self.assertIn("model vectors: 23/23 passed", proc.stdout)
        self.assertIn("lp_bands=OK", proc.stdout)
        self.assertIn("exe: SKIPPED (offline mode: offline)", proc.stdout)

    def test_anchor_table_shape(self):
        anchors = self.mod.ALL_ANCHORS
        self.assertEqual(len(anchors), 95)
        names = [a[0] for a in anchors]
        self.assertEqual(len(names), len(set(names)))
        calls = [a for a in anchors if a[5] is not None]
        self.assertEqual(len(calls), 17)
        # Every call anchor must carry 5 raw bytes starting with E8.
        for name, _va, raw_hex, _dis, _grp, target in calls:
            self.assertTrue(raw_hex.startswith("e8"), name)
            self.assertEqual(len(raw_hex), 10, name)
            self.assertIsInstance(target, int)


if __name__ == "__main__":
    unittest.main()
