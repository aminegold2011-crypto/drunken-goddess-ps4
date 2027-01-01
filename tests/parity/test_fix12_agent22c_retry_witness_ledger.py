#!/usr/bin/env python3
"""Regression tests for ``tools/parity/fix12_agent22c_retry_witness_ledger.py``.

Covers the standalone CLI contract observed during fix12c helper verification:

* a plain invocation (no ``--ctest-output``) reads the committed witness test
  output (``reports/evidence/fix12/agent22c/f6_witness_ctest.txt``) and passes;
* ``--ctest-output`` accepts raw test-executable output, ``ctest -V`` output
  (``"<test-number>: <line>"`` prefix) and paths outside the repository without
  crashing or using path separators that differ from the repository root;
* a missing witness line is reported as a FAIL (exit 1) instead of crashing.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = REPO_ROOT / "tools" / "parity" / "fix12_agent22c_retry_witness_ledger.py"
DEFAULT_CTEST_OUTPUT = "reports/evidence/fix12/agent22c/f6_witness_ctest.txt"
WITNESS_LINE = (
    "fix12c_f6_witness: base_rows=64 raw_rows=210 "
    "counts new=49 continue=4 empty=11"
)


def run_tool(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOL), *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=120,
    )


class RetryWitnessLedgerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="fix12c_ledger_")
        self.tmp = Path(self._tmp.name)
        self.out_json = self.tmp / "ledger.json"
        self.out_txt = self.tmp / "ledger.txt"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _write(self, text: str) -> Path:
        path = self.tmp / "ctest_output.txt"
        path.write_text(text, encoding="utf-8")
        return path

    def test_plain_invocation_uses_committed_ctest_output(self) -> None:
        proc = run_tool("--out", str(self.out_json), "--out-text", str(self.out_txt))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        doc = json.loads(self.out_json.read_text(encoding="utf-8"))
        self.assertEqual(doc["verdict"], "PASS")
        self.assertEqual(doc["problems"], [])
        cpp = doc["cpp_verification"]
        self.assertTrue(cpp["checked"])
        self.assertEqual(cpp["observed_line"], WITNESS_LINE)
        self.assertEqual(cpp["ctest_output"]["path"], DEFAULT_CTEST_OUTPUT)
        self.assertTrue(cpp["ctest_output"]["exists"])
        self.assertIn("wrote:", proc.stdout)
        self.assertTrue(self.out_txt.exists())

    def test_ctest_verbose_prefixed_output_outside_repo(self) -> None:
        ctest_style = (
            "UpdateCTestConfiguration  from :C:/build/DartConfiguration.tcl\n"
            "137: [ RUN      ] fix12c_f6_retry_open_level_witness_table\n"
            f"137: {WITNESS_LINE}\n"
            "137: [       OK ] fix12c_f6_retry_open_level_witness_table\n"
        )
        ctest_path = self._write(ctest_style)
        proc = run_tool(
            "--ctest-output", str(ctest_path),
            "--out", str(self.out_json), "--out-text", str(self.out_txt),
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        doc = json.loads(self.out_json.read_text(encoding="utf-8"))
        self.assertEqual(doc["verdict"], "PASS")
        cpp = doc["cpp_verification"]
        self.assertTrue(cpp["checked"])
        self.assertTrue(cpp["ctest_output"]["exists"])
        self.assertNotEqual(cpp["ctest_output"]["path"], DEFAULT_CTEST_OUTPUT)

    def test_raw_executable_output_accepted(self) -> None:
        raw_path = self._write(
            f"[ RUN  ] fix12c_f6_retry_open_level_witness_table\n{WITNESS_LINE}\n"
            "[  OK  ] fix12c_f6_retry_open_level_witness_table\n"
        )
        proc = run_tool(
            "--ctest-output", str(raw_path),
            "--out", str(self.out_json), "--out-text", str(self.out_txt),
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        doc = json.loads(self.out_json.read_text(encoding="utf-8"))
        self.assertEqual(doc["verdict"], "PASS")
        self.assertTrue(doc["cpp_verification"]["checked"])

    def test_missing_witness_line_fails_cleanly(self) -> None:
        bad_path = self._write("[ RUN  ] some_other_test\nSummary: 1/1 tests passed\n")
        proc = run_tool(
            "--ctest-output", str(bad_path),
            "--out", str(self.out_json), "--out-text", str(self.out_txt),
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        doc = json.loads(self.out_json.read_text(encoding="utf-8"))
        self.assertEqual(doc["verdict"], "FAIL")
        self.assertIn("C++ witness line not observed in ctest output", doc["problems"])
        self.assertFalse(doc["cpp_verification"]["checked"])
        self.assertTrue(self.out_txt.exists())


if __name__ == "__main__":
    unittest.main()
