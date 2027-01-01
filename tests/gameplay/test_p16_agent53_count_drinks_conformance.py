#!/usr/bin/env python3
"""Tests for the p16 agent-53 count-drinks conformance tool.

Run with stdlib unittest or pytest:
    python -m unittest tests/gameplay/test_p16_agent53_count_drinks_conformance.py -v
    python -m pytest tests/gameplay/test_p16_agent53_count_drinks_conformance.py -q

The provenance/translation/evaluation tests always run. The end-to-end
compile+run test runs when a source tree exposing
``native_count_unique_special_drinks`` is available (this repo on owner head, or
``DG_P16_AGENT53_SRC_ROOT``).
"""
from __future__ import annotations

import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_PATH = REPO_ROOT / "tools" / "gameplay" / "p16_agent53_count_drinks_conformance.py"


def load_tool():
    spec = importlib.util.spec_from_file_location("p16_agent53_tool", TOOL_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def source_root_with_native_api() -> Path | None:
    candidates = []
    env = os.environ.get("DG_P16_AGENT53_SRC_ROOT")
    if env:
        candidates.append(Path(env))
    candidates.append(REPO_ROOT)
    for root in candidates:
        header = root / "src" / "gameplay" / "search_collection.h"
        cpp = root / "src" / "gameplay" / "search_collection.cpp"
        if header.exists() and cpp.exists():
            if "native_count_unique_special_drinks" in header.read_text(
                    encoding="utf-8", errors="replace"):
                return root
    return None


class CountDrinksConformanceToolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tool = load_tool()
        cls.document = cls.tool.load_vectors()
        cls.requests, cls.metas, cls.non_target = cls.tool.build_requests(cls.document)
        cls.meta_by_id = {m["id"]: m for m in cls.metas}

    def test_provenance_audit_ok(self) -> None:
        audit = self.tool.audit_provenance()
        self.assertTrue(audit["ok"], audit["failures"])
        self.assertEqual(audit["vectors_sha256"], self.tool.VECTORS_SHA256)
        self.assertEqual(audit["probe_sha256"], self.tool.PROBE_SHA256)
        self.assertEqual(audit["stats"]["source_total_vectors"], 88)
        self.assertEqual(audit["stats"]["source_vectors_passed"], 88)
        self.assertEqual(audit["stats"]["target_vectors"], 15)
        self.assertEqual(audit["stats"]["non_target_vectors"], 73)

    def test_selection_counts(self) -> None:
        self.assertEqual(len(self.document["vectors"]), 88)
        self.assertEqual(len(self.requests), 15)
        self.assertEqual(self.non_target, 73)
        self.assertEqual([r["id"] for r in self.requests], list(self.tool.EXPECTED_IDS))
        self.assertEqual(len({r["id"] for r in self.requests}), 15)
        for req in self.requests:
            self.assertEqual(req["group"], "count_unlocked_special_drinks")
            self.assertEqual(req["inputs"]["array_count"],
                             len(req["inputs"]["entries"]))

    def test_vector_translation_fields(self) -> None:
        req = {r["id"]: r for r in self.requests}

        self.assertEqual(req["count_01_empty_array"]["inputs"],
                         {"array_count": 0, "entries": []})
        self.assertEqual(req["count_02_all_null_entries"]["inputs"],
                         {"array_count": 3, "entries": [None, None, None]})
        self.assertEqual(req["count_03_single_special"]["inputs"]["entries"], [{
            "present": True, "drink_id": 0x65, "enabled": True, "is_special": True,
            "draw_only_by_transform": False,
        }])
        self.assertEqual(
            [e["enabled"] for e in req["count_07_disabled_excluded"]["inputs"]["entries"]],
            [False, True])
        self.assertEqual(
            [e["is_special"] for e in req["count_08_non_special_excluded"]["inputs"]["entries"]],
            [False, True])
        self.assertEqual(
            [e["draw_only_by_transform"]
             for e in req["count_09_draw_only_excluded"]["inputs"]["entries"]],
            [True, False])
        # count_10: nonzero byte values behave as true; draw_only 0x0 counts.
        entries10 = req["count_10_nonzero_byte_values"]["inputs"]["entries"]
        self.assertEqual([e["enabled"] for e in entries10], [True, True, True, True])
        self.assertEqual([e["is_special"] for e in entries10], [True, True, True, True])
        self.assertEqual([e["draw_only_by_transform"] for e in entries10],
                         [False, False, True, False])
        # count_11: id_hi is dropped by the 32-bit native key; all drink_ids are 7.
        entries11 = req["count_11_key_uses_low_dword_only"]["inputs"]["entries"]
        self.assertEqual([e["drink_id"] for e in entries11], [7, 7, 7])
        self.assertTrue(self.meta_by_id["count_11_key_uses_low_dword_only"]["has_id_hi"])
        # count_12: interleaved nulls preserved.
        entries12 = req["count_12_null_interleaved"]["inputs"]["entries"]
        self.assertEqual(len(entries12), 5)
        self.assertIsNone(entries12[0])
        self.assertIsNone(entries12[2])
        self.assertEqual([e["drink_id"] for e in entries12 if e is not None], [5, 5, 6])
        # count_13: 0 and 0xffffffff are distinct dword keys.
        self.assertEqual(
            [e["drink_id"] for e in req["count_13_zero_and_max_dword_keys"]["inputs"]["entries"]],
            [0, 0xFFFFFFFF])
        # count_15: id_hi ignored; low keys distinct.
        entries15 = req["count_15_draw_only_zero_and_hi_bits"]["inputs"]["entries"]
        self.assertEqual([e["drink_id"] for e in entries15], [0xDEAD, 0xBEEF])
        self.assertTrue(all(e["draw_only_by_transform"] is False for e in entries15))
        # Expected returns are pinned from the observed exe vectors.
        expected = {m["id"]: m["expected"] for m in self.metas}
        self.assertEqual(expected["count_01_empty_array"], 0)
        self.assertEqual(expected["count_05_distinct_three"], 3)
        self.assertEqual(expected["count_06_duplicate_mixed_order"], 3)
        self.assertEqual(expected["count_10_nonzero_byte_values"], 3)
        self.assertEqual(expected["count_11_key_uses_low_dword_only"], 1)
        self.assertEqual(expected["count_14_four_special_drinks"], 4)
        self.assertEqual(expected["count_15_draw_only_zero_and_hi_bits"], 2)

    def test_defaults_and_byte_semantics(self) -> None:
        synthetic = {
            "id": "synthetic_defaults",
            "group": "count_unlocked_special_drinks",
            "function_va": "0x144dcdac0",
            "inputs": {"array_count": "0x4", "entries": [
                {}, {"enabled": "0x0"}, {"special": "0x0"}, {"draw_only": "0x100"},
            ]},
            "expected": {"return_eax": "0x2"},
        }
        req, meta = self.tool.translate_vector(synthetic)
        entries = req["inputs"]["entries"]
        self.assertEqual(entries[0], {
            "present": True, "drink_id": 0, "enabled": True, "is_special": True,
            "draw_only_by_transform": False,
        })
        self.assertFalse(entries[1]["enabled"])
        self.assertFalse(entries[2]["is_special"])
        # draw_only is read as a byte (+0x49): 0x100 & 0xff == 0 -> counts.
        self.assertFalse(entries[3]["draw_only_by_transform"])
        self.assertEqual(meta["expected"], 2)

    def _matched_transcript(self) -> list[str]:
        lines = []
        for meta in self.metas:
            lines.append(json.dumps({"id": meta["id"],
                                     "output": {meta["expected_key"]: meta["expected"]}}))
        return lines

    def test_all_matching_transcript_passes(self) -> None:
        ev = self.tool.evaluate_transcript(self._matched_transcript(), self.metas)
        self.assertEqual(ev["compared"], 15)
        self.assertEqual(ev["matched"], 15)
        self.assertEqual(ev["unexpected"], 0)
        self.assertEqual(ev["parse_errors"], [])
        self.assertTrue(ev["ok"])

    def test_tampered_value_is_unexpected_negative_control(self) -> None:
        lines = self._matched_transcript()
        tampered = json.loads(lines[0])
        self.assertEqual(tampered["id"], "count_01_empty_array")
        tampered["output"]["return_eax"] = 1
        lines[0] = json.dumps(tampered)
        ev = self.tool.evaluate_transcript(lines, self.metas)
        self.assertEqual(ev["matched"], 14)
        self.assertEqual(ev["unexpected"], 1)
        self.assertFalse(ev["ok"])
        bad = [r for r in ev["results"] if r["status"] == "unexpected"]
        self.assertEqual([r["id"] for r in bad], ["count_01_empty_array"])
        self.assertEqual(bad[0]["reason"], "return_value_mismatch")

    def test_missing_error_and_extra_outputs(self) -> None:
        lines = self._matched_transcript()
        lines.pop(0)  # missing output for count_01_empty_array
        lines[0] = json.dumps({"id": "count_02_all_null_entries", "error": "boom"})
        lines.append(json.dumps({"id": "not_a_vector", "output": {"return_eax": 0}}))
        lines.append(json.dumps({"id": "count_03_single_special",
                                 "output": {"return_eax": 2}}))  # duplicate id
        ev = self.tool.evaluate_transcript(lines, self.metas)
        self.assertEqual(ev["unexpected"], 2)
        self.assertFalse(ev["ok"])
        self.assertTrue(any("unexpected output id: not_a_vector" in e
                            for e in ev["parse_errors"]))
        self.assertTrue(any("duplicate id count_03_single_special" in e
                            for e in ev["parse_errors"]))
        reasons = {r["id"]: r["reason"] for r in ev["results"]
                   if r["status"] == "unexpected"}
        self.assertEqual(reasons["count_01_empty_array"], "missing_output")
        self.assertTrue(reasons["count_02_all_null_entries"].startswith("harness_error"))

    def test_e2e_compile_and_run_against_native_api(self) -> None:
        src_root = source_root_with_native_api()
        if src_root is None:
            self.skipTest("native_count_unique_special_drinks API not present in this tree; "
                          "set DG_P16_AGENT53_SRC_ROOT to a branch containing it")
        with tempfile.TemporaryDirectory(prefix="p16_agent53_test_") as tmp:
            out_dir = Path(tmp)
            harness = self.tool.compile_harness(src_root, out_dir)
            lines = self.tool.run_harness(harness, self.requests)
            ev = self.tool.evaluate_transcript(lines, self.metas)
            self.assertEqual(ev["compared"], 15)
            self.assertEqual(ev["matched"], 15)
            self.assertEqual(ev["unexpected"], 0,
                             [r for r in ev["results"] if r["status"] == "unexpected"])
            self.assertEqual(ev["parse_errors"], [])
            self.assertTrue(ev["ok"])
            # Negative control on the real compiled adapter: flipping one
            # expected value must be detected.
            bad_metas = [dict(m) for m in self.metas]
            bad_metas[0]["expected"] = int(bad_metas[0]["expected"]) + 1
            bad_ev = self.tool.evaluate_transcript(lines, bad_metas)
            self.assertEqual(bad_ev["unexpected"], 1)
            self.assertFalse(bad_ev["ok"])


if __name__ == "__main__":
    unittest.main()
