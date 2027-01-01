#!/usr/bin/env python3
"""Unit tests for the p06 / agent-50 native-vs-host conformance harness.

Run directly (stdlib only, no pytest required):
  python tests/rev/test_p06_agent50_conformance.py
or:
  python -m unittest discover -s tests/rev -p 'test_p06_agent50*.py'
"""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/gameplay"))

import p06_agent50_conformance as conf  # noqa: E402


class P06Agent50ConformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.vectors = conf.json.loads(conf.DEFAULT_VECTORS.read_text(encoding="utf-8"))
        cls.host = conf.json.loads(conf.DEFAULT_HOST.read_text(encoding="utf-8"))

    def test_vectors_schema_and_counts(self) -> None:
        vectors = self.vectors
        self.assertEqual(vectors["schema"], "dgps4.p06_agent50_conformance_vectors/1")
        self.assertEqual(vectors["task"], "p06")
        self.assertEqual(vectors["counts"]["acquire"], 17)
        self.assertEqual(vectors["counts"]["eligibility"], 14)
        self.assertEqual(vectors["counts"]["draw"], 7)
        self.assertEqual(vectors["counts"]["build"], 2)
        self.assertEqual(vectors["counts"]["total"], 40)
        self.assertEqual(vectors["counts"]["divergence_cases"], 12)
        self.assertEqual(len(vectors["divergence_cases"]), 12)
        ids = []
        for group in ("acquire", "eligibility", "draw", "build"):
            for vector in vectors["native_vectors"][group]:
                ids.append(vector["id"])
                self.assertIn("inputs", vector)
                self.assertIn("expected", vector)
        self.assertEqual(len(ids), 40)
        self.assertEqual(len(set(ids)), 40)
        div_ids = [case["id"] for case in vectors["divergence_cases"]]
        self.assertEqual(len(set(div_ids)), 12)
        for case in vectors["divergence_cases"]:
            for key in ("id", "severity", "confidence", "title", "native_rule", "host_rule",
                        "native_evidence", "host_evidence"):
                self.assertIn(key, case)

    def test_host_observations_schema(self) -> None:
        host = self.host
        self.assertEqual(host["schema"], "dgps4.p06_agent50_host_observations/2")
        self.assertEqual(host["probe"], "tools/gameplay/p06_agent50_host_probe.cpp")
        self.assertTrue(host["host_checks_ok"])
        self.assertEqual(host["default_catalog"]["souls"], 54)
        self.assertEqual(host["default_catalog"]["rabbit_spots"], 8)

    def test_native_vectors_match_shipping_exe_observations(self) -> None:
        passed, total, failures = conf.check_native_vectors(self.vectors, verbose=False)
        self.assertEqual(failures, [])
        self.assertEqual(passed, 40)
        self.assertEqual(total, 40)

    def test_rng_comparison_native_lcg_vs_host_native_lcg(self) -> None:
        ok, detail = conf.check_rng(self.vectors, self.host)
        self.assertTrue(ok, detail)
        self.assertIn("native_lcg=[58, 86, 47, 67, 30]", detail)
        self.assertIn("host_native_lcg=[58, 86, 47, 67, 30]", detail)
        self.assertIn("base_splitmix=[35, 67, 99, 69, 4]", detail)

    def test_host_conformance_matches_native_model(self) -> None:
        ok, messages, checks = conf.check_host_conformance(self.vectors, self.host)
        self.assertTrue(ok, "\n".join(messages))
        self.assertEqual(checks, 10)

    def test_historical_divergence_cases_preserved(self) -> None:
        # The vectors file keeps the 12 base-host divergence cases as history;
        # the base SplitMix64 stream must still differ from the native LCG.
        cfg = self.vectors["rng_comparison"]
        self.assertNotEqual(cfg["host_splitmix_sequence"], cfg["native_lcg_sequence"])
        severities = {case["id"]: case["severity"] for case in self.vectors["divergence_cases"]}
        self.assertEqual(len(severities), 12)
        self.assertEqual(severities["D01_assignment_draw_rng"], "critical")

    def test_host_source_anchors(self) -> None:
        ok, count, failures = conf.check_host_source_anchors(verbose=False)
        self.assertTrue(ok, "\n".join(failures))
        self.assertEqual(count, 12)

    def test_recovered_acquire_cost_rules(self) -> None:
        base_input = {
            "soul_id": 7,
            "soul_present": True,
            "soul_enabled": 1,
            "soul_category": 0,
            "required_coin_field": 33,
            "multiplier": 1.5,
            "coins_before": 100,
            "acquired_count_before": 0,
            "recent_before": [],
            "gate_bytes_hex": "0000803f" + "00" * 48,
        }
        result = conf.native_acquire_soul(base_input)
        self.assertTrue(result["ok"])
        self.assertEqual(result["required_coin"], 49)
        self.assertEqual(result["coins_after"], 51)
        # Clamp to INT_MAX and non-finite rate fallback.
        huge = dict(base_input, required_coin_field=2147483647, multiplier=2.0,
                    coins_before=2147483647)
        self.assertEqual(conf.native_acquire_soul(huge)["required_coin"], 2147483647)
        infinite = dict(base_input, required_coin_field=60, multiplier=float("inf"))
        self.assertEqual(conf.native_acquire_soul(infinite)["required_coin"], 60)
        negative = dict(base_input, required_coin_field=40, multiplier=-2.0)
        self.assertEqual(conf.native_acquire_soul(negative)["required_coin"], 40)

    def test_cli_check_exits_zero(self) -> None:
        completed = subprocess.run(
            [sys.executable, str(ROOT / "tools/gameplay/p06_agent50_conformance.py"), "--check"],
            cwd=str(ROOT), capture_output=True, text=True, check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertIn("[native-vectors] PASS 40/40", completed.stdout)
        self.assertIn("failures=0", completed.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
