#!/usr/bin/env python3
"""Tests for the p16 agent-51 independent search conformance tool.

Runs with stdlib unittest or pytest:
    python -m unittest tests/gameplay/test_p16_agent51_search_conformance.py -v
    python -m pytest tests/gameplay/test_p16_agent51_search_conformance.py -q

The C++ harness itself is exercised by ctest target
`gameplay.p16_agent51_search_conformance` once agent-1's native_* API exists;
these tests cover the Python audits, independent model, frozen/spec-derived
vector files, strict comparator and transcript replay (including negatives).
"""
from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_PATH = REPO_ROOT / "tools" / "gameplay" / "p16_agent51_search_conformance.py"


def load_tool():
    spec = importlib.util.spec_from_file_location("p16_agent51_tool", TOOL_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class SearchConformanceToolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tool = load_tool()

    def test_p06_corpus_audit_and_independent_cross_check(self) -> None:
        result = self.tool.audit_corpus(REPO_ROOT)
        self.assertTrue(result["ok"], result["failures"])
        stats = result["stats"]
        self.assertEqual(stats["sha256"], self.tool.P06_DISK_SHA256)
        self.assertEqual(stats["vector_count"], 267)
        self.assertEqual(stats["unique_ids"], 267)
        self.assertEqual(stats["rule_count"], 51)
        self.assertEqual(stats["unit_count"], 20)
        self.assertEqual(stats["oracle_re_derivation"], "canonical-match")
        self.assertGreaterEqual(stats["independent_cross_checked_vectors"], 81)
        self.assertEqual(stats["independent_cross_check_failures"], 0)

    def test_native_vectors_audit(self) -> None:
        result = self.tool.audit_native(REPO_ROOT)
        self.assertTrue(result["ok"], result["failures"])
        stats = result["stats"]
        self.assertEqual(stats["sha256"], self.tool.NATIVE_DISK_SHA256)
        self.assertEqual(stats["native_vectors"], 40)
        self.assertEqual(stats["independent_model_pass"], 40)
        self.assertEqual(stats["per_group"],
                         {"acquire": 17, "eligibility": 14, "draw": 7, "build": 2})
        self.assertTrue(stats["rng_reference_ok"])
        self.assertEqual(stats["divergence_cases"], 12)

    def test_extra_vectors_canonical_and_model(self) -> None:
        result = self.tool.check_extra_document(REPO_ROOT)
        self.assertTrue(result["ok"], result["failures"])
        stats = result["stats"]
        self.assertEqual(stats["vectors"], 160)
        self.assertEqual(stats["model_pass"], 160)
        self.assertGreaterEqual(stats["oracle_cross_checked"], 47)
        self.assertEqual(stats["oracle_cross_failures"], 0)
        self.assertEqual(stats["by_group"], {
            "required_coin": 19, "acquire": 28, "eligibility": 29, "draw": 30,
            "build": 8, "on_update_alcohol": 18, "reduce_search_count": 10,
            "clear_search_count": 8, "can_resume_from_save": 10,
        })

    def test_b01_challenge_gate_is_marked_blocker_only(self) -> None:
        doc = self.tool.load_json_file(REPO_ROOT / self.tool.EXTRA_VECTORS_REL)
        vec = next(v for v in doc["vectors"]
                   if v["id"] == "a51_eligibility_challenge_gate_b01_blocked")
        self.assertEqual(vec["expected"], {"challenge_gate_blocked": True})
        self.assertEqual(vec["blocker"], "B01")
        self.assertEqual(vec["confidence"], "blocker-B01")
        self.assertNotIn("return_al", vec["expected"])

    def test_comparator_strictness_negative_controls(self) -> None:
        cmp = self.tool.compare_values
        self.assertEqual(cmp({"a": 1, "b": [True, "x"]}, {"a": 1, "b": [True, "x"]}), [])
        self.assertEqual(cmp({"a": 1, "extra": 2}, {"a": 1}), [])
        self.assertTrue(cmp({"a": 1}, {"a": 2}))
        self.assertTrue(cmp({"a": True}, {"a": 1}))
        self.assertTrue(cmp({"a": 0}, {"a": False}))
        self.assertTrue(cmp({"a": [1, 2]}, {"a": [2, 1]}))
        self.assertTrue(cmp({"a": [1]}, {"a": [1, 2]}))
        self.assertTrue(cmp({"a": 1}, {"a": 1, "b": 2}))
        self.assertTrue(cmp({"a": "1"}, {"a": 1}))
        self.assertEqual(cmp({"a": 1.0}, {"a": 1}), [])

    def test_corrupted_native_vector_is_detected(self) -> None:
        vectors = self.tool.load_native_vector_list(REPO_ROOT)
        self.assertEqual(len(vectors), 40)
        first = vectors[0]
        good = self.tool.model_dispatch(first["group"], first["inputs"])
        self.assertEqual(self.tool.compare_values(good, first["expected"]), [])
        bad = dict(good)
        bad["coins_after"] = int(bad["coins_after"]) + 1
        self.assertTrue(self.tool.compare_values(bad, first["expected"]))

    def test_transcript_replay_positive_and_negative(self) -> None:
        tool = self.tool
        vectors = tool.load_native_vector_list(REPO_ROOT)[:2]
        good_lines = []
        for vec in vectors:
            output = tool.model_dispatch(vec["group"], vec["inputs"])
            good_lines.append(json.dumps(tool.to_wire({"id": vec["id"], "output": output})))
        passed = tool.evaluate_transcript(good_lines, vectors)
        self.assertTrue(passed["ok"], passed)
        self.assertEqual(passed["passed"], 2)
        bad_output = tool.model_dispatch(vectors[0]["group"], vectors[0]["inputs"])
        bad_output["coins_after"] = int(bad_output["coins_after"]) + 1
        bad_lines = [json.dumps(tool.to_wire({"id": vectors[0]["id"], "output": bad_output})),
                     good_lines[1]]
        failed = tool.evaluate_transcript(bad_lines, vectors)
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["failed"], 1)
        missing = tool.evaluate_transcript(good_lines[:1], vectors)
        self.assertFalse(missing["ok"])
        self.assertEqual(missing["failed"], 1)

    def test_selftest_and_lcg_pin(self) -> None:
        result = self.tool.run_selftest(REPO_ROOT)
        self.assertTrue(result["ok"], result["failures"])
        self.assertGreaterEqual(result["checks"], 28)
        rng = self.tool.NativeLcg(0x12345678)
        self.assertEqual([rng.index(100) for _ in range(5)], [58, 86, 47, 67, 30])
        self.assertEqual(rng.state, 0x4E837367)


if __name__ == "__main__":
    unittest.main()
