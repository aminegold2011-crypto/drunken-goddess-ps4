#!/usr/bin/env python3
"""Unittest wrapper for the recovered UINav chain-repeat fixtures/verifier."""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))

import verify_uinav_repeat as ver  # noqa: E402

FIXTURE = REPO_ROOT / "tests" / "input" / "fixtures" / "uinav_repeat_vectors.json"


class UinavRepeatVectorsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))

    def test_threshold_bits_are_recovered_cdo_values(self) -> None:
        self.assertEqual(ver.f32_hex(ver.bits_to_f32(0x3F000000)), "0x3f000000")
        self.assertEqual(ver.bits_to_f32(0x3F000000), 0.5)
        self.assertEqual(ver.f32_hex(ver.bits_to_f32(0x3E19999A)), "0x3e19999a")
        self.assertEqual(ver.bits_to_f32(0x3E19999A), 0.15000000596046448)
        self.assertEqual(
            self.fixture["thresholds_hex"],
            {
                "InputHeldWaitTime": "0x3f000000",
                "NavigationChainFrequency": "0x3e19999a",
            },
        )

    def test_fixture_matches_independent_float32_model(self) -> None:
        summary = ver.verify_fixture(self.fixture)
        self.assertEqual(summary, {"cases": 7, "fires": 103})

    def test_generated_header_is_current(self) -> None:
        ver.verify_header_current()

    def test_bchain_navigation_gate_disables_fires(self) -> None:
        gated = ver.simulate_repeat(0.016666666666666666, 120, chain_navigation=False)
        self.assertEqual(gated["fire_count"], 0)
        self.assertEqual(gated["final_state"], 1)
        self.assertEqual(gated["final_timer_hex"], "0x00000000")

    def test_idle_state_is_noop(self) -> None:
        idle = ver.simulate_repeat(0.5, 10, start_state=0)
        self.assertEqual(idle["fire_count"], 0)
        self.assertEqual(idle["final_state"], 0)
        self.assertEqual(idle["final_timer_hex"], "0x00000000")

    def test_provenance_matches_p46_blob_when_available(self) -> None:
        try:
            blob = subprocess.check_output(
                [
                    "git",
                    "-C",
                    str(REPO_ROOT),
                    "show",
                    "origin/agent-47/p46:analysis/rev/input_vectors.json",
                ],
                stderr=subprocess.DEVNULL,
            )
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("origin/agent-47/p46 not available in this clone")
        prov = self.fixture["provenance"]
        self.assertEqual(ver.hashlib.sha256(blob).hexdigest(), prov["source_artifact_sha256"])
        self.assertEqual(len(blob), prov["source_artifact_size"])
        doc = json.loads(blob)
        self.assertEqual(doc["repeat_fixtures"]["cases"], self.fixture["cases"])
        self.assertEqual(doc["repeat_fixtures"]["thresholds_hex"], self.fixture["thresholds_hex"])


if __name__ == "__main__":
    unittest.main()
