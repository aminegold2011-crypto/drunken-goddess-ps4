#!/usr/bin/env python3
"""Tests for tools/parity/fix12_condition_default_probe.py (stdlib unittest only).

Run from the repo root:
  python tests/parity/test_fix12_condition_default_probe.py -v
  python -m unittest tests.parity.test_fix12_condition_default_probe -v

The committed evidence JSON (reports/evidence/fix12/agent-49/
fix12_condition_default_probe.json) was emitted against the original shipping
exe pinned at sha256 9c657b7870...aa082.  CI without the original cache runs
--check-offline to validate the decoded-data half against the committed
evidence; when the original exe is present the full 6-constructor byte check
is exercised too.
"""

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "parity" / "fix12_condition_default_probe.py"
EVIDENCE = REPO / "reports" / "evidence" / "fix12" / "agent-49" / "fix12_condition_default_probe.json"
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


class Fix12ConditionDefaultProbeTests(unittest.TestCase):
    def test_evidence_exists_and_pins_sources(self):
        self.assertTrue(EVIDENCE.exists(), f"missing evidence: {EVIDENCE}")
        ev = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        self.assertEqual(ev["schema"], "dgps4.fix12.condition_default_probe/1")
        src = ev["source"]
        self.assertEqual(src["event_scripts_decoded"]["sha256"],
                         "4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c")
        self.assertTrue(src["event_scripts_decoded"]["sha256_match"])
        self.assertEqual(src["exe"]["sha256"],
                         "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082")
        self.assertEqual(src["exe"]["bytes"], 151393064)
        self.assertTrue(src["exe"]["sha256_match"])
        self.assertEqual(len(ev["checks"]["offline_checks"]), 11)
        self.assertEqual(len(ev["checks"]["exe_checks"]), 7)
        self.assertTrue(all(c["ok"] for c in ev["checks"]["offline_checks"]))
        self.assertTrue(all(c["ok"] for c in ev["checks"]["exe_checks"]))
        self.assertRegex(ev["probe_canonical_sha256"], r"^[0-9a-f]{64}$")

    def test_constructors_encode_op0_value1(self):
        ev = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        ctors = ev["exe"]["constructors"]
        self.assertEqual(len(ctors), 6)
        by_class = {c["class_name"]: c for c in ctors}
        for cls in ("BCS_ChobiCondition_RemainLife", "BCS_ChobiCondition_GameLevel",
                    "BCS_ChobiCondition_ChallengeBGMLevel", "BCS_ChobiCondition_CurrentPhase",
                    "BCS_ChobiCondition_FamTableLevel", "CBS_Condition_ResultIndex"):
            c = by_class[cls]
            self.assertTrue(c["ok"], cls)
            self.assertEqual(c["pdata_size"], 55)
            self.assertEqual(c["section"], ".text")
            self.assertEqual(c["op_store"]["offset"], 32)
            self.assertEqual(c["op_store"]["bytes_hex"], "c6433800")
            self.assertEqual(c["op_store"]["value"], 0)
            self.assertEqual(c["op_store"]["enum"], "ECBS_CompareOp::Equal")
            self.assertEqual(c["value_store"]["offset"], 42)
            self.assertEqual(c["value_store"]["bytes_hex"], "c7433c01000000")
            self.assertEqual(c["value_store"]["value"], 1)
            self.assertIn("c6433800", c["full_bytes_hex"])
            self.assertIn("c7433c01000000", c["full_bytes_hex"])
        self.assertEqual(by_class["BCS_ChobiCondition_RemainLife"]["ctor_va"], "0x144d92740")
        self.assertEqual(by_class["CBS_Condition_ResultIndex"]["ctor_va"], "0x14448f6f0")

    def test_propertyless_usage_in_cs_battle_lose(self):
        ev = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        self.assertEqual(ev["offline"]["propertyless_total"], 10)
        lose = [r for r in ev["offline"]["propertyless"]
                if r["asset_path"].endswith("CS_Battle_Lose")]
        self.assertEqual(len(lose), 1)
        self.assertEqual(lose[0]["export_index"], 25)
        self.assertEqual(lose[0]["class_name"], "BCS_ChobiCondition_RemainLife")
        self.assertEqual(lose[0]["properties"], {})
        occ = ev["offline"]["occurrences"]
        self.assertEqual(occ["BCS_ChobiCondition_RemainLife"], {"total": 6, "propertyless": 2})
        self.assertEqual(occ["BCS_ChobiCondition_GameLevel"], {"total": 31, "propertyless": 2})
        self.assertEqual(occ["BCS_ChobiCondition_CurrentPhase"], {"total": 30, "propertyless": 5})
        self.assertEqual(occ["BCS_ChobiCondition_FamTableLevel"], {"total": 14, "propertyless": 0})

    def test_offline_check_without_exe(self):
        proc = run_tool(["--check-offline", str(EVIDENCE), "--quiet"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OFFLINE CHECK PASS", proc.stdout)
        self.assertIn("offline_checks=11/11", proc.stdout)

    def test_skip_exe_generation_is_deterministic(self):
        a = run_tool(["--skip-exe"])
        b = run_tool(["--skip-exe"])
        self.assertEqual(a.returncode, 0, a.stdout + a.stderr)
        self.assertEqual(b.returncode, 0, b.stdout + b.stderr)
        self.assertEqual(a.stdout, b.stdout)
        self.assertIn("PASS: 11/11 offline checks, 0/0 exe checks", a.stdout)
        self.assertIn("exe: SKIPPED", a.stdout)
        self.assertRegex(a.stdout, r"probe_canonical_sha256=[0-9a-f]{64}")

    def test_full_exe_check_when_original_available(self):
        exe = Path(os.environ.get("DG_ORIGINAL_EXE", str(DEFAULT_EXE)))
        if not exe.exists():
            self.skipTest("original shipping exe not present (set DG_ORIGINAL_EXE or run bin/ps4-fetch.py ensure)")
        proc = run_tool(["--exe", str(exe), "--check", str(EVIDENCE)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        ev = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        self.assertIn("CHECK PASS", proc.stdout)
        self.assertIn("PASS: 11/11 offline checks, 7/7 exe checks", proc.stdout)
        self.assertIn("constructors_ok=6/6", proc.stdout)
        self.assertIn(f"probe_canonical_sha256={ev['probe_canonical_sha256']}", proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
