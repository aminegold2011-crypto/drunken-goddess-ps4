#!/usr/bin/env python3
"""Tests for the p16 agent-29 real-exe search conformance tool.

Run with stdlib unittest or pytest:
    python -m unittest tests/gameplay/test_p16_agent29_search_conformance.py -v
    python -m pytest tests/gameplay/test_p16_agent29_search_conformance.py -q

The provenance/translation/evaluation tests always run. The end-to-end
compile+emulate test runs only when a source tree exposing the recovered
``native_soul_eligibility`` API is available, either in this repo or via
``DG_P16_AGENT29_SRC_ROOT`` (e.g. a checkout of ``origin/agent-1/help-p16``).
"""
from __future__ import annotations

import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_PATH = REPO_ROOT / "tools" / "gameplay" / "p16_agent29_search_conformance.py"
HEADER_PATH = REPO_ROOT / "src" / "gameplay" / "search_collection.h"


def load_tool():
    spec = importlib.util.spec_from_file_location("p16_agent29_tool", TOOL_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def source_root_with_native_api() -> Path | None:
    candidates = []
    env = os.environ.get("DG_P16_AGENT29_SRC_ROOT")
    if env:
        candidates.append(Path(env))
    candidates.append(REPO_ROOT)
    for root in candidates:
        header = root / "src" / "gameplay" / "search_collection.h"
        cpp = root / "src" / "gameplay" / "search_collection.cpp"
        if header.exists() and cpp.exists():
            if "native_soul_eligibility" in header.read_text(encoding="utf-8", errors="replace"):
                return root
    return None


class SearchConformanceToolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tool = load_tool()
        cls.document = cls.tool.load_vectors()
        cls.requests, cls.metas, cls.skipped = cls.tool.build_requests(cls.document)
        cls.meta_by_id = {m["id"]: m for m in cls.metas}

    def test_provenance_audit_ok(self) -> None:
        audit = self.tool.audit_provenance()
        self.assertTrue(audit["ok"], audit["failures"])
        self.assertEqual(audit["vectors_sha256"], self.tool.VECTORS_SHA256)
        self.assertEqual(audit["probe_sha256"], self.tool.PROBE_SHA256)
        self.assertEqual(audit["stats"]["total_vectors"], 88)
        self.assertEqual(audit["stats"]["vectors_passed"], 88)
        self.assertEqual(audit["stats"]["anchors_ok"], 40)
        self.assertEqual(audit["stats"]["anchors_total"], 40)
        self.assertEqual(audit["stats"]["p06_oracle_matches"], 65)
        self.assertEqual(audit["stats"]["p06_oracle_divergences"], 8)

    def test_translation_counts(self) -> None:
        self.assertEqual(len(self.document["vectors"]), 88)
        self.assertEqual(len(self.requests), 88)
        self.assertEqual(len(self.skipped), 0)
        self.assertEqual(len({r["id"] for r in self.requests}), 88)
        self.assertEqual({r["group"] for r in self.requests},
                         {"required_coin", "eligibility",
                          "count_unlocked_special_drinks"})
        groups = {}
        for meta in self.metas:
            groups[meta["group"]] = groups.get(meta["group"], 0) + 1
        self.assertEqual(groups, {"required_coin": 24, "soul_eligibility": 49,
                                  "count_unlocked_special_drinks": 15})

    def test_count_special_drinks_translation(self) -> None:
        req_by_id = {r["id"]: r for r in self.requests}
        # Duplicate low-dword keys collide; id_hi is dropped.
        low_only = req_by_id["count_11_key_uses_low_dword_only"]["inputs"]["entries"]
        self.assertEqual([e["drink_id"] for e in low_only],
                         ["0x00000007", "0x00000007", "0x00000007"])
        self.assertTrue(all(e["present"] and e["enabled"] and e["special"]
                            for e in low_only))
        self.assertTrue(all(not e["draw_only"] for e in low_only))
        # Nulls become present=false; 0xffffffff stays exact 32-bit hex.
        mixed = req_by_id["count_12_null_interleaved"]["inputs"]["entries"]
        self.assertEqual([e["present"] for e in mixed],
                         [False, True, False, True, True])
        boundary = req_by_id["count_13_zero_and_max_dword_keys"]["inputs"]["entries"]
        self.assertEqual([e["drink_id"] for e in boundary],
                         ["0x00000000", "0xffffffff"])
        # Flag overrides (0x0 false, any nonzero byte true) survive translation.
        flags = req_by_id["count_10_nonzero_byte_values"]["inputs"]["entries"]
        self.assertEqual([e["enabled"] for e in flags], [True, True, True, True])
        self.assertEqual([e["special"] for e in flags], [True, True, True, True])
        self.assertEqual([e["draw_only"] for e in flags], [False, False, True, False])
        disabled = req_by_id["count_07_disabled_excluded"]["inputs"]["entries"]
        self.assertEqual([e["enabled"] for e in disabled], [False, True])
        non_special = req_by_id["count_08_non_special_excluded"]["inputs"]["entries"]
        self.assertEqual([e["special"] for e in non_special], [False, True])
        draw_only = req_by_id["count_09_draw_only_excluded"]["inputs"]["entries"]
        self.assertEqual([e["draw_only"] for e in draw_only], [True, False])
        hi_bits = req_by_id["count_15_draw_only_zero_and_hi_bits"]["inputs"]["entries"]
        self.assertEqual([e["drink_id"] for e in hi_bits],
                         ["0x0000dead", "0x0000beef"])
        for meta in self.metas:
            if meta["group"] == "count_unlocked_special_drinks":
                self.assertEqual(meta["expected_key"], "return_eax")

    def test_coin_translation_keeps_exact_f32_bits(self) -> None:
        req_by_id = {r["id"]: r for r in self.requests}
        nan = req_by_id["coin_11_nan_fallback_one"]["inputs"]
        self.assertEqual(nan["multiplier_bits"], "0x7fc00000")
        self.assertEqual(nan["required_coin_field"], 100)
        self.assertTrue(nan["soul_present"])
        self.assertTrue(nan["progress_present"])
        null_soul = req_by_id["coin_21_null_soul_returns_zero"]["inputs"]
        self.assertFalse(null_soul["soul_present"])
        prog_null = req_by_id["coin_22_progress_null_uses_static_one"]["inputs"]
        self.assertFalse(prog_null["progress_present"])
        float_ref = req_by_id["coin_23_float32_precision_reference"]["inputs"]
        self.assertEqual(float_ref["multiplier_bits"], "0x3f933333")

    def test_eligibility_translation_gates_and_final_flag(self) -> None:
        req_by_id = {r["id"]: r for r in self.requests}
        g = req_by_id["elig_17_gate_four_distinct_pass"]["inputs"]
        self.assertTrue(g["object"]["challenge_gate"])
        self.assertEqual(g["object"]["required_unlocked_special_drink_count"], 4)
        self.assertEqual(g["object"]["min_level"], 0)
        self.assertTrue(g["progress_present"])
        self.assertEqual(len(g["unlocked_drinks"]), 4)
        self.assertTrue(all(d["present"] and d["special"] and d["enabled"]
                            for d in g["unlocked_drinks"]))
        mixed = req_by_id["elig_20_gate_two_mixed_flags_pass"]["inputs"]["unlocked_drinks"]
        self.assertEqual([d["special"] for d in mixed], [True, False, True, True, True])
        self.assertEqual([d["draw_only"] for d in mixed], [False, False, True, False, False])
        self.assertEqual([d["enabled"] for d in mixed], [True, True, True, False, True])
        nulls = req_by_id["elig_22_gate_two_null_entries_ignored_pass"]["inputs"]["unlocked_drinks"]
        self.assertEqual([d["present"] for d in nulls], [False, True, False, True])
        # Final-level flag: gm+0x120 > 1 && progress+0x19c == gm+0x120.
        self.assertTrue(req_by_id["elig_38_final_flag_skips_min_level_stage_phase_challenge"]
                        ["inputs"]["final_level_flag"])
        self.assertFalse(req_by_id["elig_44_final_flag_boundary_current_one_is_false"]
                         ["inputs"]["final_level_flag"])
        self.assertFalse(req_by_id["elig_46_final_flag_index_mismatch_is_false"]
                         ["inputs"]["final_level_flag"])
        self.assertFalse(req_by_id["elig_47_final_flag_progress_null_falls_back_to_normal_fail"]
                         ["inputs"]["final_level_flag"])
        self.assertFalse(req_by_id["elig_49_final_flag_gm_null_is_false"]
                         ["inputs"]["final_level_flag"])
        self.assertTrue(req_by_id["elig_34_flag_present_pass"]["inputs"]["flag_satisfied"])
        self.assertFalse(req_by_id["elig_35_flag_absent_fail"]["inputs"]["flag_satisfied"])
        self.assertTrue(req_by_id["elig_37_flag_signed_negative_key_pass"]
                        ["inputs"]["flag_satisfied"])
        self.assertFalse(req_by_id["elig_36_flag_progress_null_fail"]
                         ["inputs"]["flag_satisfied"])
        counts = req_by_id["elig_30_required_soul_all_present_pass"]["inputs"]["required_soul_counts"]
        self.assertTrue(counts)
        for key, value in counts.items():
            self.assertEqual(key, str(int(key)))
            self.assertIsInstance(value, int)

    def _matched_transcript(self) -> list[str]:
        lines = []
        for meta in self.metas:
            out = {meta["expected_key"]: meta["expected"]}
            if meta["group"] == "soul_eligibility":
                out["challenge_gate_blocked"] = False
                out["deny"] = ""
            lines.append(json.dumps({"id": meta["id"], "output": out}))
        return lines

    def test_all_matching_transcript_strict_passes(self) -> None:
        ev = self.tool.evaluate_transcript(self._matched_transcript(), self.metas)
        self.assertEqual(ev["compared"], 88)
        self.assertEqual(ev["matched"], 88)
        self.assertEqual(ev["known_open"], 0)
        self.assertEqual(ev["unexpected"], 0)
        self.assertEqual(ev["matched_via_stub_coincidence"], 0)
        self.assertTrue(ev["ok_strict"])
        self.assertTrue(ev["ok_allow_known_open"])

    def test_tampered_value_is_unexpected_negative_control(self) -> None:
        lines = self._matched_transcript()
        index = next(i for i, line in enumerate(lines)
                     if json.loads(line)["id"] == "elig_01_baseline_pass")
        tampered = json.loads(lines[index])
        self.assertEqual(tampered["id"], "elig_01_baseline_pass")
        tampered["output"]["return_al"] = 0
        lines[index] = json.dumps(tampered)
        ev = self.tool.evaluate_transcript(lines, self.metas)
        self.assertEqual(ev["unexpected"], 1)
        self.assertEqual(ev["known_open"], 0)
        self.assertFalse(ev["ok_strict"])
        self.assertFalse(ev["ok_allow_known_open"])
        bad = [r for r in ev["results"] if r["status"] == "unexpected"]
        self.assertEqual([r["id"] for r in bad], ["elig_01_baseline_pass"])

    def test_known_open_classification(self) -> None:
        # Agent-46 closed all former divergences; strict mode has no known-open.
        self.assertEqual(self.tool.KNOWN_OPEN, {})
        expected = {
            "elig_17_gate_four_distinct_pass",
            "elig_20_gate_two_mixed_flags_pass",
            "elig_22_gate_two_null_entries_ignored_pass",
            "elig_26_gate_one_distinct_pass",
            "elig_38_final_flag_skips_min_level_stage_phase_challenge",
            "elig_39_final_flag_skips_required_flag_lookup",
            "elig_45_final_flag_boundary_current_two_is_true",
        }
        lines = []
        for meta in self.metas:
            out = {meta["expected_key"]: meta["expected"]}
            if meta["id"] in expected:
                out["return_al"] = 0
            lines.append(json.dumps({"id": meta["id"], "output": out}))
        # The classification mechanism still detects divergences when a caller
        # supplies a non-empty known-open table.
        synthetic = {vid: "synthetic_known_open" for vid in expected}
        ev = self.tool.evaluate_transcript(lines, self.metas, synthetic)
        self.assertEqual(ev["known_open"], 7)
        self.assertEqual(ev["unexpected"], 0)
        self.assertEqual(ev["matched"], 81)
        self.assertFalse(ev["ok_strict"])
        self.assertTrue(ev["ok_allow_known_open"])

    def test_stub_coincidence_is_flagged(self) -> None:
        lines = self._matched_transcript()
        for i, meta in enumerate(self.metas):
            if meta["id"] == "elig_18_gate_four_three_distinct_fail":
                rec = json.loads(lines[i])
                rec["output"]["challenge_gate_blocked"] = True
                rec["output"]["deny"] = "challenge_gate_blocked"
                lines[i] = json.dumps(rec)
        ev = self.tool.evaluate_transcript(lines, self.metas)
        self.assertEqual(ev["unexpected"], 0)
        self.assertEqual(ev["matched_via_stub_coincidence"], 1)
        flagged = [r for r in ev["results"] if r.get("stub_coincidence")]
        self.assertEqual([r["id"] for r in flagged], ["elig_18_gate_four_three_distinct_fail"])

    def test_missing_error_and_extra_outputs(self) -> None:
        lines = self._matched_transcript()
        ids = [json.loads(line)["id"] for line in lines]
        # missing output for elig_01_baseline_pass
        lines.pop(ids.index("elig_01_baseline_pass"))
        ids = [json.loads(line)["id"] for line in lines]
        error_line = json.dumps({"id": "elig_02_disabled_fail", "error": "boom"})
        # now elig_02_disabled_fail reports a harness error
        lines[ids.index("elig_02_disabled_fail")] = error_line
        extra = json.dumps({"id": "not_a_vector", "output": {"return_eax": 0}})
        lines.append(extra)
        ev = self.tool.evaluate_transcript(lines, self.metas)
        self.assertEqual(ev["unexpected"], 2)
        self.assertFalse(ev["ok_strict"])
        self.assertFalse(ev["ok_allow_known_open"])
        self.assertTrue(any("unexpected output id: not_a_vector" in e
                            for e in ev["parse_errors"]))
        self.assertEqual(len(ev["parse_errors"]), 1)

    def test_e2e_compile_and_run_against_native_api(self) -> None:
        src_root = source_root_with_native_api()
        if src_root is None:
            self.skipTest("native_soul_eligibility API not present in this tree; "
                          "set DG_P16_AGENT29_SRC_ROOT to a branch containing it")
        with tempfile.TemporaryDirectory(prefix="p16_agent29_test_") as tmp:
            out_dir = Path(tmp)
            harness = self.tool.compile_harness(src_root, out_dir)
            lines = self.tool.run_harness(harness, self.requests)
            ev = self.tool.evaluate_transcript(lines, self.metas, self.tool.KNOWN_OPEN)
            self.assertEqual(ev["compared"], 88)
            self.assertEqual(ev["matched"], 88)
            self.assertEqual(ev["known_open"], 0)
            self.assertEqual(ev["unexpected"], 0, [r for r in ev["results"]
                                                  if r["status"] == "unexpected"])
            self.assertEqual(ev["parse_errors"], [])
            self.assertTrue(ev["ok_strict"])
            # Negative control on the real compiled adapter: asking the harness
            # for a vector whose expected output we flip must be detected.
            bad_metas = [dict(self.metas[0])]
            bad_metas[0]["expected"] = int(bad_metas[0]["expected"]) + 1
            bad_ev = self.tool.evaluate_transcript(lines, bad_metas, {})
            self.assertEqual(bad_ev["unexpected"], 1)
            self.assertFalse(bad_ev["ok_strict"])
            # Negative control specifically on a routed count vector.
            count_meta = next(m for m in self.metas
                              if m["id"] == "count_05_distinct_three")
            count_line = next(line for line in lines
                              if json.loads(line)["id"] == count_meta["id"])
            self.assertEqual(json.loads(count_line)["output"]["return_eax"], 3)
            bad_count = dict(count_meta)
            bad_count["expected"] = 4
            bad_count_ev = self.tool.evaluate_transcript(lines, [bad_count], {})
            self.assertEqual(bad_count_ev["unexpected"], 1)
            self.assertFalse(bad_count_ev["ok_strict"])


if __name__ == "__main__":
    unittest.main()
