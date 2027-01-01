#!/usr/bin/env python3
"""Unit tests for tools/parity/fix12_agent38_retry_cpp_vs_exe.py.

Pure-Python checks (no original exe / build needed) covering the grid/vector
builders, harness output parsers, row comparison, the committed differential
evidence and its agreement with the round-1 exe-emulation evidence:
  python -m pytest tests/parity/test_fix12_agent38_retry_cpp_vs_exe.py -q
"""
from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "parity" / "fix12_agent38_retry_cpp_vs_exe.py"
EVIDENCE = (
    REPO / "reports" / "evidence" / "fix12" / "agent38" / "retry_cpp_vs_exe.json"
)
ROUND1 = (
    REPO
    / "reports"
    / "evidence"
    / "fix12"
    / "agent38"
    / "retry_open_level_options_emulation.json"
)
HARNESS_CPP = (
    REPO / "tests" / "scoring_ui" / "fix12_agent38_retry_ui_harness.cpp"
)
SCORING_UI_CMAKE = REPO / "tests" / "scoring_ui" / "CMakeLists.txt"

spec = importlib.util.spec_from_file_location("agent38_retry_cpp_vs_exe", TOOL)
mod = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(mod)

HEX64 = set("0123456789abcdef")


class GridTests(unittest.TestCase):
    def test_canonical_grid(self):
        entries = mod.canonical_entries()
        self.assertEqual(len(entries), 192)
        ids = [e["id"] for e in entries]
        self.assertEqual(len(set(ids)), 192)
        self.assertEqual(entries[0]["tuple"], (0, 0, 0, 0, 0, 0, 0))
        self.assertEqual(entries[-1]["tuple"], (1, 1, 1, 2, 1, 1, 1))
        # has_gi=1 canonical rows = 96 (second half of the enumeration).
        self.assertEqual(sum(1 for e in entries if e["tuple"][0] == 1), 96)
        self.assertTrue(all(e["grid"] == "canonical" for e in entries))

    def test_extended_grid(self):
        entries = mod.extended_entries()
        self.assertEqual(len(entries), 1600)
        ids = [e["id"] for e in entries]
        self.assertEqual(len(set(ids)), 1600)
        self.assertEqual(entries[0]["tuple"], (1, 0, 0, 0, 0, 0, 0))
        self.assertEqual(entries[-1]["tuple"], (1, 1, 1, 255, 255, 255, 255))
        self.assertTrue(all(e["tuple"][0] == 1 for e in entries))
        self.assertTrue(all(e["grid"] == "extended" for e in entries))

    def test_inputs_mapping_types(self):
        e = mod.canonical_entries()[-1]
        inp = e["inputs"]
        self.assertIs(type(inp["has_gi"]), bool)
        self.assertIs(type(inp["has_subsystem"]), bool)
        self.assertIs(type(inp["demo_build"]), bool)
        self.assertIs(inp["has_gi"], True)
        self.assertIs(inp["has_subsystem"], True)
        self.assertIs(inp["demo_build"], True)
        for key in ("challenge_flag_3f0", "continue_flag_1b7", "flag_1d4",
                    "flag_1b5"):
            self.assertIs(type(inp[key]), int)
        self.assertEqual(inp["challenge_flag_3f0"], 2)

    def test_vector_document(self):
        entries = mod.canonical_entries()[:3]
        doc = mod.build_vector_document(entries)
        self.assertEqual(doc["schema"], "dgps4.fix12.agent38.retry-grid.v1")
        self.assertEqual(len(doc["vectors"]), 3)
        for entry, vec in zip(entries, doc["vectors"]):
            self.assertEqual(vec["id"], entry["id"])
            self.assertEqual(vec["runner"], "get_retry_open_level_options")
            self.assertEqual(vec["inputs"], entry["inputs"])


class ParserTests(unittest.TestCase):
    def test_gameplay_stdout_ok_error_malformed(self):
        text = "\n".join([
            json.dumps({"id": "a", "runner": "r", "output": "From=NewGame?"}),
            json.dumps({"id": "b", "runner": "r", "output": ""}),
            json.dumps({"id": "c", "runner": "r", "error": "unknown runner"}),
            "not json",
            json.dumps({"runner": "r", "output": "x"}),
            json.dumps({"id": "a", "runner": "r", "output": "dup"}),
            json.dumps({"id": "d", "runner": "r"}),
        ])
        out, err, issues = mod.parse_gameplay_stdout(text)
        self.assertEqual(out, {"a": "From=NewGame?", "b": ""})
        self.assertEqual(err, {"c": "unknown runner",
                               "d": "record has neither output nor error"})
        self.assertEqual(len(issues), 3)
        self.assertIn("line 4", issues[0])
        self.assertIn("missing string id", issues[1])
        self.assertIn("duplicate id a", issues[2])

    def test_ui_stdout(self):
        text = "a\tFrom=NewGame?\nb\t\nc\tFrom=Continue?\nd\t\nbad line\na\tdup\n\tempty\n"
        out, err, issues = mod.parse_ui_stdout(text)
        self.assertEqual(out, {"a": "From=NewGame?", "b": "",
                               "c": "From=Continue?", "d": ""})
        self.assertEqual(err, {})
        self.assertEqual(len(issues), 3)


class EvaluateTests(unittest.TestCase):
    def _rows(self):
        return [
            {"id": "canon_0000", "grid": "canonical",
             "observed": "From=NewGame?", "expected": "From=NewGame?",
             "inputs": {}},
            {"id": "ext_0000", "grid": "extended",
             "observed": "", "expected": "", "inputs": {}},
        ]

    def test_all_match(self):
        gp = {"canon_0000": "From=NewGame?", "ext_0000": ""}
        ui = {"canon_0000": "From=NewGame?", "ext_0000": ""}
        res = mod.evaluate_rows(self._rows(), gp, {}, ui, {})
        t = res["totals"]
        self.assertEqual(t["rows"], 2)
        self.assertEqual(t["gameplay_mismatches"], 0)
        self.assertEqual(t["scoring_ui_mismatches"], 0)
        self.assertEqual(t["exe_vs_python_model_mismatches"], 0)
        self.assertEqual(t["rows_with_any_mismatch"], 0)
        self.assertEqual(res["mismatch_samples"], [])
        self.assertEqual(
            res["grids"]["canonical"]["counts_by_result"],
            {"From=NewGame?": 1})
        self.assertEqual(res["grids"]["extended"]["counts_by_result"], {"": 1})

    def test_detects_gameplay_and_ui_divergence(self):
        gp = {"canon_0000": "From=NewGame?", "ext_0000": "From=Continue?"}
        ui = {"canon_0000": "", "ext_0000": ""}
        res = mod.evaluate_rows(self._rows(), gp, {}, ui, {})
        t = res["totals"]
        self.assertEqual(t["gameplay_mismatches"], 1)
        self.assertEqual(t["scoring_ui_mismatches"], 1)
        self.assertEqual(t["rows_with_any_mismatch"], 2)
        self.assertEqual(len(res["mismatch_samples"]), 2)
        s0 = res["mismatch_samples"][0]
        self.assertEqual(s0["id"], "canon_0000")
        self.assertEqual(s0["gameplay_cpp"], "From=NewGame?")
        self.assertEqual(s0["scoring_ui_cpp"], "")

    def test_missing_or_errored_output_is_mismatch(self):
        rows = self._rows()
        gp = {"canon_0000": "From=NewGame?"}  # ext_0000 missing
        ui = {"ext_0000": ""}  # canon_0000 missing
        res = mod.evaluate_rows(rows, gp, {}, ui, {})
        self.assertEqual(res["totals"]["gameplay_mismatches"], 1)
        self.assertEqual(res["totals"]["scoring_ui_mismatches"], 1)
        res2 = mod.evaluate_rows(
            rows,
            {"canon_0000": "From=NewGame?"},
            {"ext_0000": "broken"},
            {"ext_0000": ""},
            {"canon_0000": "boom"},
        )
        self.assertEqual(res2["totals"]["gameplay_mismatches"], 1)
        self.assertEqual(res2["totals"]["scoring_ui_mismatches"], 1)
        self.assertEqual(res2["totals"]["exe_vs_python_model_mismatches"], 0)

    def test_python_model_mismatch_counted(self):
        rows = self._rows()
        rows[0]["expected"] = "From=Continue?"
        gp = {"canon_0000": "From=NewGame?", "ext_0000": ""}
        ui = dict(gp)
        res = mod.evaluate_rows(rows, gp, {}, ui, {})
        self.assertEqual(res["totals"]["exe_vs_python_model_mismatches"], 1)
        self.assertEqual(res["totals"]["gameplay_mismatches"], 0)
        self.assertEqual(res["totals"]["rows_with_any_mismatch"], 1)


class CommittedEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ev = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        cls.r1 = json.loads(ROUND1.read_text(encoding="utf-8"))

    def test_pins_and_verdict(self):
        ev = self.ev
        self.assertEqual(ev["probe"], "fix12_agent38_retry_cpp_vs_exe")
        self.assertEqual(ev["verdict"], "PASS")
        self.assertEqual(
            ev["exe"]["sha256"],
            "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        )
        self.assertEqual(ev["exe"]["size"], 151393064)
        self.assertIs(ev["exe"]["pin_ok"], True)
        self.assertEqual(ev["oracle"]["function_va"], "0x144e65a70")

    def test_grid_counts_and_zero_mismatches(self):
        ev = self.ev
        self.assertEqual(ev["grid_vectors"]["canonical_rows"], 192)
        self.assertEqual(ev["grid_vectors"]["extended_rows"], 1600)
        self.assertEqual(ev["grid_vectors"]["total_rows"], 1792)
        canon = ev["grids"]["canonical"]
        ext = ev["grids"]["extended"]
        self.assertEqual(canon["rows"], 192)
        self.assertEqual(ext["rows"], 1600)
        for g in (canon, ext):
            self.assertEqual(g["gameplay_mismatches"], 0)
            self.assertEqual(g["scoring_ui_mismatches"], 0)
            self.assertEqual(g["exe_vs_python_model_mismatches"], 0)
        self.assertEqual(
            canon["counts_by_result"],
            {"": 23, "From=Continue?": 20, "From=NewGame?": 149},
        )
        self.assertEqual(
            ext["counts_by_result"],
            {"": 215, "From=Continue?": 576, "From=NewGame?": 809},
        )
        totals = ev["totals"]
        self.assertEqual(totals["rows"], 1792)
        self.assertEqual(totals["gameplay_mismatches"], 0)
        self.assertEqual(totals["scoring_ui_mismatches"], 0)
        self.assertEqual(totals["exe_vs_python_model_mismatches"], 0)
        self.assertEqual(totals["rows_with_any_mismatch"], 0)
        self.assertEqual(ev["mismatch_samples"], [])

    def test_harness_records(self):
        ev = self.ev
        for name in ("gameplay", "scoring_ui"):
            h = ev["candidate_harnesses"][name]
            self.assertEqual(h["returncode"], 0)
            self.assertEqual(h["emitted"], 1792)
            self.assertEqual(h["parse_issues"], [])
            self.assertEqual(len(h["sha256"]), 64)
            self.assertTrue(set(h["sha256"]) <= HEX64)
        self.assertEqual(len(ev["grid_vectors"]["vectors_json_sha256"]), 64)
        checks = ev["checks"]
        self.assertEqual(checks["rows"], 1792)
        self.assertEqual(checks["gameplay_harness_emitted"], 1792)
        self.assertEqual(checks["scoring_ui_harness_emitted"], 1792)
        self.assertEqual(checks["oracle_row_errors"], 0)
        for key in ("pin_ok",):
            self.assertIs(checks[key], True)
        for key in ("gameplay_mismatches", "scoring_ui_mismatches",
                    "exe_vs_python_model_mismatches", "gameplay_parse_issues",
                    "scoring_ui_parse_issues", "gameplay_harness_rc",
                    "scoring_ui_harness_rc"):
            self.assertEqual(checks[key], 0)

    def test_agrees_with_round1_emulation_evidence(self):
        r1 = self.r1
        self.assertEqual(r1["verdict"], "PASS")
        self.assertEqual(
            r1["emulation"]["canonical_sweep"]["counts_by_result"],
            self.ev["grids"]["canonical"]["counts_by_result"],
        )
        self.assertEqual(
            r1["emulation"]["extended_sweep"]["counts_by_result"],
            self.ev["grids"]["extended"]["counts_by_result"],
        )
        self.assertEqual(
            r1["emulation"]["canonical_sweep"]["rows"],
            self.ev["grids"]["canonical"]["rows"],
        )
        self.assertEqual(
            r1["emulation"]["extended_sweep"]["rows"],
            self.ev["grids"]["extended"]["rows"],
        )

    def test_ui_harness_source_and_cmake_wired(self):
        src = HARNESS_CPP.read_text(encoding="utf-8")
        self.assertIn("scoring_ui/recovered_result_composition.h", src)
        self.assertIn(
            "dg::scoring_ui::recovered::get_retry_open_level_options", src)
        cmake = SCORING_UI_CMAKE.read_text(encoding="utf-8")
        self.assertIn("dg_fix12_agent38_retry_ui_harness", cmake)
        self.assertIn("fix12_agent38_retry_ui_harness.cpp", cmake)


if __name__ == "__main__":
    unittest.main()
