#!/usr/bin/env python3
"""fix12 / agent-40: tests for the bIsRecoverCoinFlip writer/gate probe.

Pins the committed derived state_probe evidence (original UE5.8 cooked Blueprints)
and the digest invariants proving that:
  * only GA_MainGameState_BustBartender (reader @6117) and
    GA_SkillEffect_RecoverByCoinFlip (writer) mention bIsRecoverCoinFlip in
    3,672 scanned packages (0 failed);
  * BP_SkillEffect_RecoverByCoinFlip grants/activates the GA once through
    MainGameDirector.AbilitySystem @69;
  * GA K2_ActivateAbility @27 sets bIsRecoverCoinFlip = true @69 after
    PreloadCoinFlipAssets @27; K2_OnEndAbility @107 sets false @137 then
    jumps to ReleaseCoinFlipAssets @10.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOL = os.path.join(ROOT, "tools", "parity", "fix12_agent40_recover_coinflip_probe.py")
EVIDENCE = os.path.join(ROOT, "reports", "evidence", "fix12", "agent-40")


def load_tool():
    spec = importlib.util.spec_from_file_location("fix12_agent40_recover_coinflip_probe", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class RecoverCoinFlipProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = load_tool()
        cls.digest = cls.tool.build_digest(EVIDENCE)

    def test_file_pins_match_committed_evidence(self):
        files = self.digest["files"]
        self.assertEqual(
            files["ga_probe"]["sha256"],
            "5d657060d70efadf9b8d4848710da2c10eb356609154bbc48edeccdff7c29316",
        )
        self.assertEqual(
            files["bp_probe"]["sha256"],
            "03fb5daae676bf663606eaee9ec950564d89299beeeac093c251c67822a4c31c",
        )
        self.assertEqual(
            files["scan"]["sha256"],
            "49710105d5bf2d2cc83e0aca6a4049f99db11dbd31f87dc9e0051009623c5ef5",
        )
        for key, info in files.items():
            self.assertTrue(info["pin_ok"], key)
            self.assertEqual(info["sha256"], self.tool.PINS[key])

    def test_all_invariants_pass(self):
        s = self.digest["summary"]
        self.assertEqual(s["failed"], 0, [c for c in self.digest["checks"] if not c["ok"]])
        self.assertEqual(s["passed"], s["checks"])
        self.assertGreaterEqual(s["checks"], 20)

    def test_scan_only_mentions_reader_and_writer(self):
        facts = self.digest["facts"]["scan"]
        self.assertEqual(facts["packages_scanned"], 3672)
        self.assertEqual(facts["packages_failed"], 0)
        self.assertEqual(facts["matching_packages"], 2)
        self.assertEqual(len(facts["files"]), 2)
        self.assertTrue(any(f.endswith("GA_SkillEffect_RecoverByCoinFlip.uasset") for f in facts["files"]))
        self.assertTrue(any(f.endswith("GA_MainGameState_BustBartender.uasset") for f in facts["files"]))

    def test_ga_sets_flag_true_on_activate_and_false_on_end_ability(self):
        ga = self.digest["facts"]["ga"]
        self.assertEqual(ga["functions"]["K2_ActivateAbility"]["entry_point"], 27)
        self.assertEqual(ga["functions"]["K2_OnEndAbility"]["entry_point"], 107)
        self.assertEqual(ga["flag_write_offsets"], [69, 137])
        self.assertTrue(ga["flag_true"]["sets_true"])
        self.assertTrue(ga["flag_true"]["targets_flag"])
        self.assertTrue(ga["flag_true"]["object_is_getworldsubsystem_1"])
        self.assertTrue(ga["flag_false"]["sets_false"])
        self.assertTrue(ga["flag_false"]["targets_flag"])
        self.assertTrue(ga["flag_false"]["object_is_getworldsubsystem"])
        self.assertEqual(ga["preload_assets_offset"], 27)
        self.assertEqual(ga["release_assets_offset"], 10)
        self.assertEqual(ga["get_subsystem_offsets"], [39, 107])

    def test_bp_grants_recover_ga_once_through_ability_system(self):
        bp = self.digest["facts"]["bp"]
        self.assertEqual(bp["activate_entry"], 29)
        self.assertEqual(bp["grant_offset"], 69)
        self.assertEqual(bp["grant_ability"], "GA_SkillEffect_RecoverByCoinFlip_C")
        self.assertEqual(bp["grant_function"], "K2_GiveAbilityAndActivateOnce")
        self.assertTrue(bp["grant_ability_system_owner"])
        self.assertEqual(bp["calls_on_end_offset"], 10)

    def test_digest_is_deterministic(self):
        again = self.tool.build_digest(EVIDENCE)
        self.assertEqual(json.dumps(self.digest, sort_keys=True), json.dumps(again, sort_keys=True))

    def test_cli_writes_digest_and_returns_zero(self):
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "digest.json")
            proc = subprocess.run(
                [sys.executable, TOOL, "--evidence-dir", EVIDENCE, "--out", out],
                cwd=ROOT,
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("checks=", proc.stdout)
            with open(out, encoding="utf-8") as fh:
                written = json.load(fh)
            self.assertEqual(written["schema"], self.tool.SCHEMA)
            self.assertEqual(written["summary"]["failed"], 0)
            self.assertEqual(written["facts"]["ga"]["flag_write_offsets"], [69, 137])

    def test_tampered_evidence_fails_pin(self):
        with tempfile.TemporaryDirectory() as td:
            for name in self.tool.FILES.values():
                src = os.path.join(EVIDENCE, name)
                with open(src, "rb") as fh:
                    data = fh.read()
                if name == self.tool.FILES["scan"]:
                    data = data.replace(b'"packages_scanned": 3672', b'"packages_scanned": 3671')
                with open(os.path.join(td, name), "wb") as fh:
                    fh.write(data)
            digest = self.tool.build_digest(td)
            self.assertFalse(digest["files"]["scan"]["pin_ok"])
            failed = {c["id"] for c in digest["checks"] if not c["ok"]}
            self.assertIn("pin_scan", failed)
            self.assertIn("scan_3672_packages_zero_failed", failed)


if __name__ == "__main__":
    unittest.main(verbosity=2)
