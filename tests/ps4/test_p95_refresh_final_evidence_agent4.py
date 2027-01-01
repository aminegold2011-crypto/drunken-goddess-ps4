#!/usr/bin/env python3
"""Tests for the p95 helper agent-4 evidence refresh generator."""

from __future__ import annotations

import argparse
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOL_PATH = REPO_ROOT / "tools" / "ps4" / "release_gate" / "p95_refresh_final_evidence_agent4.py"


def _load_tool():
    spec = importlib.util.spec_from_file_location("p95_refresh_final_evidence_agent4", TOOL_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class ParseHelperTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tool = _load_tool()

    def test_parse_ctest_counts(self) -> None:
        out = "100% tests passed, 0 tests failed out of 195\n"
        self.assertEqual(self.tool.parse_ctest(out, 0),
                         {"total": 195, "passed": 195, "failed": 0, "rc": 0})
        out2 = "98% tests passed, 3 tests failed out of 195\n"
        self.assertEqual(self.tool.parse_ctest(out2, 8)["failed"], 3)

    def test_parse_unittest_counts(self) -> None:
        out = "Ran 47 tests in 0.3s\n\nFAILED (failures=1, errors=0)\n"
        parsed = self.tool.parse_unittest(out, 1)
        self.assertEqual(parsed["ran"], 47)
        self.assertEqual(parsed["failures"], 1)
        self.assertEqual(parsed["passed"], 46)
        self.assertFalse(parsed["ok"])

    def test_parse_build_steps(self) -> None:
        out = "[1/12] Building A\n[7/12] Linking B\n[12/12] Linking C\n"
        self.assertEqual(self.tool.parse_build_steps(out), 12)

    def test_sanitize_replaces_root_path(self) -> None:
        root = Path(r"C:\agent\repo")
        self.assertEqual(self.tool.sanitize("built in C:\\agent\\repo\\build", root),
                         "built in .\\build")


class BuildComponentsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tool = _load_tool()

    def _base_data(self):
        return {
            "host_build": {
                "build": {"rc": 0, "steps": 467},
                "ctest": {"rc": 0, "total": 195, "passed": 195, "failed": 0},
                "python_tests": {
                    "p34_python_tests": {"ran": 47, "passed": 47, "failures": 0, "errors": 0, "ok": True},
                    "agent51_live_release_tests": {"ran": 17, "passed": 17, "ok": True},
                    "agent56_bundle_tests": {"ran": 11, "passed": 11, "ok": True},
                },
                "validate_repo_quick": {"passed": 22, "failed": 2, "total": 37,
                                        "failed_ids": ["repo-hygiene-tests", "repo-hygiene-audit"]},
            },
            "p34_compare": {"rc": 0, "hash_match": True, "generated_sha256": "a" * 64,
                            "committed_sha256": "a" * 64, "generated": True},
            "truth": {"rc": 3, "status": "pending", "exit_code": 3, "gates_pass": 0,
                      "gates_pending": 12, "gates_fail": 0, "truth_errors": [],
                      "static_marker_all_full": True, "static_marker_all_covered": True},
            "agent58": {"rc": 1, "checks_passed": 44, "checks_total": 46,
                        "failed_check_ids": ["signoff_record_section_unfilled_placeholders"],
                        "truth_verdict": {}, "truth_checks": {"total": 4, "passed": 2}},
            "no_placeholder": {"rc": 1, "status": "FAIL", "findings": 81, "blockers": 45,
                               "warnings": 36, "rules_triggered": 10, "files_scanned": 273},
            "p30_reference": {"rc": 0, "ok": True, "checks_passed": 37, "checks_total": 37},
            "device_evaluator": {
                "selftest": {"rc": 0, "passed": 116, "total": 116},
                "agent26": {"rc": 2, "checks_passed": 37, "checks_total": 39,
                            "failed_ids": ["packaged_entry_missing_console_gate_markers"],
                            "hardening_gaps_open": []},
                "agent16": {"rc": 0, "ok": True, "checks_passed": 44, "checks_total": 44,
                            "gaps_found": 0},
                "release_gate_selftest": {"rc": 0},
                "agent41": {"rc": 0, "summary": {"result": "CONTRACT_OK"}},
                "agent35": {"rc": 0},
            },
            "p29": {"rc": 0, "overall": "PASS_WITH_PENDING", "exit_code": 0, "summary": {}},
            "p31": {"rc": 0, "verdict": "VERIFIED_TRUTHFUL", "errors": [], "warnings": [],
                    "gates_found_in_report": 12, "gate_counts": {"PENDING": 12},
                    "hardware_status": "PENDING_NO_CONSOLE_EVIDENCE", "skip_tests": True},
            "parity": {"parity_tool_present": True, "manifest_present": True,
                       "entries_total": 6, "original_entries": 0, "synthetic_entries": 6,
                       "gate": {"rc": 1, "pass": False}, "port_vs_original_reports": [],
                       "blockers": ["0 original golden traces on candidate tree"], "status": "BLOCKED"},
            "p28": {"checks": [{"id": "runtime_engine_sources", "ok": False, "detail": "absent"}],
                    "blockers": ["runtime_engine_sources: absent"], "status": "BLOCKED"},
            "docs": {"status": "BLOCKED", "blockers": ["0/12 console gates PASS"],
                     "tool_rc": {"doc_audit_agent8": 0}, "console_gates": {"pass": 0, "pending": 12, "fail": 0},
                     "doc_audit_agent8_summary": {"checks": {}},
                     "reconcile_agent11": {"rc": 1, "json_parsed": False}},
            "pipeline": {"status": "PASS", "blockers": [], "tool_sha256": {"a": "b"},
                         "bundle_reference_verify": {"rc": 0, "ok": True}, "tests": {}},
            "release_artifacts": {"status": "BLOCKED", "blockers": ["console pending"]},
        }

    def _args(self, stage: Path):
        ns = argparse.Namespace(skip_host_build=False, _stage=str(stage))
        return ns

    def test_fail_closed_component_statuses(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            stage = Path(td)
            comps = self.tool.build_components(REPO_ROOT, self._args(stage), self._base_data())
            status = {k: v["status"] for k, v in comps.items()}
            self.assertEqual(status["host_build_tests"], "PASS")
            self.assertEqual(status["release_artifacts"], "BLOCKED")
            self.assertEqual(status["p30_release"], "BLOCKED")
            self.assertEqual(status["parity_original"], "BLOCKED")
            self.assertEqual(status["no_placeholder"], "FAIL")
            self.assertEqual(status["p34_performance"], "PASS")
            self.assertEqual(status["signoff_truth"], "PASS")
            self.assertEqual(status["p31_hardware_attempt"], "PASS")
            self.assertEqual(status["device_evaluator_machinery"], "PASS")
            self.assertEqual(status["docs_claims"], "BLOCKED")

    def test_truth_errors_fail_signoff_truth(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            data = self._base_data()
            data["truth"]["truth_errors"] = ["fabricated PASS gate"]
            comps = self.tool.build_components(REPO_ROOT, self._args(Path(td)), data)
            self.assertEqual(comps["signoff_truth"]["status"], "FAIL")

    def test_unexpected_validate_repo_failure_fails_host_build(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            data = self._base_data()
            data["host_build"]["validate_repo_quick"]["failed_ids"] = ["some-new-check"]
            comps = self.tool.build_components(REPO_ROOT, self._args(Path(td)), data)
            self.assertEqual(comps["host_build_tests"]["status"], "FAIL")

    def test_p34_hash_mismatch_fails_both_components(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            data = self._base_data()
            data["p34_compare"]["hash_match"] = False
            comps = self.tool.build_components(REPO_ROOT, self._args(Path(td)), data)
            self.assertEqual(comps["p34_performance"]["status"], "FAIL")
            self.assertEqual(comps["host_build_tests"]["status"], "FAIL")

    def test_p28_advisory_surfaced_without_failing_status(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            data = self._base_data()
            data["p28"] = {
                "checks": [{"id": "runtime_engine_sources", "ok": True, "detail": "present"}],
                "blockers": [], "status": "PASS",
                "advisories": ["flow driver advances automatically without input tokens"],
                "entry_audit_agent16": None,
            }
            comps = self.tool.build_components(REPO_ROOT, self._args(Path(td)), data)
            self.assertEqual(comps["p28_runtime"]["status"], "PASS")
            self.assertIn("Advisories:", comps["p28_runtime"]["summary"])
            self.assertEqual(comps["p28_runtime"]["details"]["advisories"],
                             ["flow driver advances automatically without input tokens"])

    def test_component_evidence_hashes_are_attached(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            stage = Path(td)
            (stage / "parity_audit_agent4.json").write_text(
                json.dumps({"status": "BLOCKED"}), encoding="utf-8")
            data = self._base_data()
            comps = self.tool.build_components(REPO_ROOT, self._args(stage), data)
            # parity has a file present; its evidence entry gets sha256 once stage hash map is set
            # (full attachment happens in main; here we verify base structure).
            self.assertIn("parity_audit_agent4.json", comps["parity_original"]["evidence"])


if __name__ == "__main__":
    unittest.main()
