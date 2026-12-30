#!/usr/bin/env python3
"""Unit tests for tools/ps4/p28/agent55/verify_runtime_engine.py (stdlib only)."""
from __future__ import annotations

import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("verify_runtime_engine", HERE / "verify_runtime_engine.py")
assert SPEC and SPEC.loader
v = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(v)

STATES = ["Boot", "Title", "Menu", "Bar", "Search", "Result", "Pause", "Settings", "SaveLoad"]


def make_valid_state_log() -> str:
    lines = []
    prev = "None"
    for index, state in enumerate(STATES):
        lines.append(
            f"2026-12-30T00:00:00Z [INFO ] telemetry: STATE seq={index + 1} "
            f"name={state.lower()} prev={prev.lower()} trigger=trigger_{index} "
            f"detail=detail_{index} frame={index} elapsed_ms={index * 16} "
            f"dwell_ms={index * 16} visits=1 coverage={index + 1}/9"
        )
        prev = state
    lines.append(
        "2026-12-30T00:00:01Z [INFO ] telemetry: STATE_SUMMARY transitions=9 "
        "coverage=9/9 missing=none current=save_load frame=9 elapsed_ms=144 "
        "visits=boot:1,title:1,menu:1,bar:1,search:1,result:1,pause:1,settings:1,save_load:1"
    )
    return "\n".join(lines) + "\n"


def make_valid_ctest_log(total: int = 164, failed: dict[str, str] | None = None) -> str:
    failed = failed or {}
    lines = []
    for i in range(1, total + 1):
        if i == 1:
            name = "dg_ps4_runtime_engine_tests"
        elif i == 2:
            name = "dg_ps4_runtime_real_flow_tests"
        else:
            name = f"some.other.test.{i}"
        status = failed.get(name, "Passed")
        lines.append(f"      Start {i}: {name}")
        lines.append(f" {i}/{total} Test #{i}: {name} ........   {status}    0.01 sec")
    failed_count = len(failed)
    percent = 100 if failed_count == 0 else int(round(100 * (total - failed_count) / total))
    lines.append(f"{percent}% tests passed, {failed_count} tests failed out of {total}")
    lines.append(f"Total Tests: {total}")
    return "\n".join(lines) + "\n"


def checks_by_name(checks):
    return {c["name"]: c for c in checks}


class StateAuditTests(unittest.TestCase):
    def test_valid_state_log_passes(self):
        checks = checks_by_name(v.audit_state_log(make_valid_state_log()))
        for name, check in checks.items():
            self.assertTrue(check["ok"], f"{name}: {check['detail']}")

    def test_missing_state_fails_coverage(self):
        log = make_valid_state_log().replace(" name=pause ", " name=result ")
        checks = checks_by_name(v.audit_state_log(log))
        self.assertFalse(checks["all_nine_states_covered"]["ok"])
        self.assertIn("Pause", checks["all_nine_states_covered"]["detail"])

    def test_duplicate_summary_fails(self):
        log = make_valid_state_log()
        summary_line = [l for l in log.splitlines() if "STATE_SUMMARY" in l][0]
        checks = checks_by_name(v.audit_state_log(log + summary_line + "\n"))
        self.assertFalse(checks["summary_present_once"]["ok"])

    def test_transitions_mismatch_fails(self):
        log = make_valid_state_log().replace("transitions=9", "transitions=8")
        checks = checks_by_name(v.audit_state_log(log))
        self.assertFalse(checks["summary_contract"]["ok"])
        self.assertIn("transitions=8", checks["summary_contract"]["detail"])

    def test_missing_not_none_fails(self):
        log = make_valid_state_log().replace("missing=none", "missing=save_load")
        checks = checks_by_name(v.audit_state_log(log))
        self.assertFalse(checks["summary_contract"]["ok"])

    def test_wrong_coverage_fails(self):
        log = make_valid_state_log().replace("coverage=9/9 missing", "coverage=8/9 missing")
        checks = checks_by_name(v.audit_state_log(log))
        self.assertFalse(checks["summary_contract"]["ok"])

    def test_broken_sequence_fails(self):
        log = make_valid_state_log().replace("STATE seq=3 ", "STATE seq=7 ", 1)
        checks = checks_by_name(v.audit_state_log(log))
        self.assertFalse(checks["state_sequence_ordered"]["ok"])

    def test_visits_missing_state_fails(self):
        log = make_valid_state_log().replace(",save_load:1", "")
        checks = checks_by_name(v.audit_state_log(log))
        self.assertFalse(checks["summary_contract"]["ok"])
        self.assertIn("save_load", checks["summary_contract"]["detail"])

    def test_empty_log_fails(self):
        checks = checks_by_name(v.audit_state_log(""))
        self.assertFalse(checks["state_records_present"]["ok"])
        self.assertFalse(checks["summary_present_once"]["ok"])


class CtestAuditTests(unittest.TestCase):
    REQUIRED = ["dg_ps4_runtime_engine_tests", "dg_ps4_runtime_real_flow_tests"]

    def test_valid_ctest_log_passes(self):
        checks = checks_by_name(v.audit_ctest_log(make_valid_ctest_log(), self.REQUIRED, 164))
        for name, check in checks.items():
            self.assertTrue(check["ok"], f"{name}: {check['detail']}")

    def test_failed_required_test_fails(self):
        log = make_valid_ctest_log(failed={"dg_ps4_runtime_engine_tests": "***Failed"})
        checks = checks_by_name(v.audit_ctest_log(log, self.REQUIRED, 164))
        self.assertFalse(checks["ctest_required_tests_passed"]["ok"])
        self.assertFalse(checks["ctest_no_failed_tests"]["ok"])
        self.assertFalse(checks["ctest_summary_green"]["ok"])

    def test_failed_other_test_fails(self):
        log = make_valid_ctest_log(failed={"some.other.test.5": "***Failed"})
        checks = checks_by_name(v.audit_ctest_log(log, self.REQUIRED, 164))
        self.assertTrue(checks["ctest_required_tests_passed"]["ok"])
        self.assertFalse(checks["ctest_no_failed_tests"]["ok"])
        self.assertFalse(checks["ctest_summary_green"]["ok"])

    def test_missing_required_test_fails(self):
        log = make_valid_ctest_log().replace("dg_ps4_runtime_real_flow_tests", "renamed_test")
        checks = checks_by_name(v.audit_ctest_log(log, self.REQUIRED, 164))
        self.assertFalse(checks["ctest_required_tests_passed"]["ok"])

    def test_total_below_min_fails(self):
        checks = checks_by_name(v.audit_ctest_log(make_valid_ctest_log(100), self.REQUIRED, 164))
        self.assertFalse(checks["ctest_total_matches"]["ok"])

    def test_missing_summary_fails(self):
        log = "\n".join(
            l for l in make_valid_ctest_log().splitlines() if "tests passed" not in l
        )
        checks = checks_by_name(v.audit_ctest_log(log, self.REQUIRED, 164))
        self.assertFalse(checks["ctest_summary_green"]["ok"])
        self.assertFalse(checks["ctest_total_matches"]["ok"])


class HelperTests(unittest.TestCase):
    def test_placeholder_scan_detects_markers(self):
        hits = v.scan_placeholder_markers("x.cpp", "int a; // TODO fix\n// stub path\n")
        self.assertEqual(len(hits), 2)
        self.assertTrue(any("TODO" in h for h in hits))

    def test_placeholder_scan_allows_negated_fallback_comment(self):
        text = "// host and PS4 and never falls back to synthetic drawing or fake data.\n"
        self.assertEqual(v.scan_placeholder_markers("x.cpp", text), [])

    def test_extract_includes(self):
        inc = v.extract_includes('#include "a/b.h"\n#include <cstdint>\n// #include "no.h"\n')
        self.assertEqual(inc, {"a/b.h", "cstdint"})

    def test_parse_state_events_fields(self):
        events = v.parse_state_events(make_valid_state_log())
        self.assertEqual(len(events), 9)
        self.assertEqual(events[0]["name"], "boot")
        self.assertEqual(events[0]["prev"], "none")
        self.assertEqual(events[-1]["coverage"], 9)

    def test_sha256_text_known(self):
        self.assertEqual(
            v.sha256_text("abc"),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        )

    def test_source_audit_empty_repo_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as td:
            result = v.audit_source(Path(td))
        self.assertFalse(result["passed"])
        by_name = checks_by_name(result["checks"])
        self.assertFalse(by_name["engine_files_present"]["ok"])
        self.assertFalse(by_name["real_module_groups_wired"]["ok"])
        # p91 check is optional and must not flip overall pass on its own.
        self.assertFalse(by_name["p91_entry_wired_optional"]["required"])

    def test_cli_state_audit_exit_codes(self):
        with tempfile.TemporaryDirectory() as td:
            good = Path(td) / "good.log"
            bad = Path(td) / "bad.log"
            good.write_text(make_valid_state_log(), encoding="utf-8")
            bad.write_text("nothing here\n", encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                rc = v.main(["state-audit", "--log", str(good), "--quiet"])
            self.assertEqual(rc, 0)
            with redirect_stdout(io.StringIO()):
                rc = v.main(["state-audit", "--log", str(bad), "--quiet"])
            self.assertEqual(rc, 2)

    def test_cli_all_writes_json(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            log = root / "telemetry.log"
            log.write_text(make_valid_state_log(), encoding="utf-8")
            out_json = root / "out.json"
            with redirect_stdout(io.StringIO()):
                rc = v.main(
                    ["all", "--repo-root", str(root), "--telemetry-log", str(log), "--out", str(out_json), "--quiet"]
                )
            self.assertEqual(rc, 2)  # empty repo fails source-audit
            data = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertIn("source-audit", data["sections"])
            self.assertTrue(data["sections"]["state-audit"]["passed"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
