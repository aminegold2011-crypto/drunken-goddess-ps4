#!/usr/bin/env python3
"""Unit tests for p95_blocker_closure_agent27.py (agent-27 p95 helper slice)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p95_blocker_closure_agent27 as b  # noqa: E402


class BlockerClosureAgent27Tests(unittest.TestCase):
    def test_parse_baseline_blockers_extracts_component_and_text(self):
        doc = {"verdict": {"blockers": [
            "[release_artifacts] published PKG v2 embeds p21 ELF: v2.1 repack required",
            "[p28_runtime] origin/agent-13/p28 @ 20ad5406c6 is WIP with no reports/tasks/p28.md",
            "no component prefix",
        ]}}
        rows = b.parse_baseline_blockers(doc)
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0][0], "release_artifacts")
        self.assertIn("v2.1 repack required", rows[0][1])
        self.assertEqual(rows[1][0], "p28_runtime")
        self.assertEqual(rows[1][1], "origin/agent-13/p28 @ 20ad5406c6 is WIP with no reports/tasks/p28.md")
        self.assertEqual(rows[2], ("unknown", "no component prefix", "no component prefix"))

    def test_parse_scan_summary(self):
        line = ("Summary: status=FAIL blockers=44 warnings=36 findings=80 "
                "rules_triggered=9/10 files_scanned=279 strict=True")
        parsed = b.parse_scan_summary(line)
        self.assertEqual(parsed, {
            "status": "FAIL", "blockers": 44, "warnings": 36, "findings": 80,
            "rules_triggered": 9, "rules_total": 10, "files_scanned": 279,
        })
        self.assertIsNone(b.parse_scan_summary("RESULT: FAIL (no summary)"))

    def test_parse_signoff_table_counts_only_numbered_gate_rows(self):
        text = "\n".join([
            "| Item | Snapshot status | Evidence |",
            "| --- | --- | --- |",
            "| `p28` runtime | WIP branch | gate branch has p28 wiring |",
            "| # | Gate | Status | Required evidence | Verified run / manifest SHA-256 |",
            "| --- | --- | --- | --- | --- |",
            "| 1 | Boot / startup milestones (`boot`) | PENDING | logs/telemetry.log | - |",
            "| 2 | GNM first-light (`gnm_firstlight`) | PASS | logs/firstlight.log | abc |",
            "| 3 | 2D UI first render (`ui_2d`) | FAIL | capture | - |",
        ])
        parsed = b.parse_signoff_table(text)
        self.assertEqual(parsed["counts"], {"PASS": 1, "PENDING": 1, "FAIL": 1})
        self.assertEqual([r["n"] for r in parsed["rows"]], [1, 2, 3])
        self.assertEqual(parsed["rows"][0]["status"], "PENDING")

    def test_parse_signoff_table_ignores_status_words_in_prose_table(self):
        text = (
            "| Item | Snapshot status | Evidence / limitation |\n"
            "| --- | --- | --- |\n"
            "| `p31` hardware | PASS | 12 PENDING rows, no PASS hardware evidence |\n"
            "| # | Gate | Status | Required evidence |\n"
            "| --- | --- | --- | --- |\n"
            "| 4 | Audio output (`audio`) | PENDING | checks |\n"
        )
        parsed = b.parse_signoff_table(text)
        self.assertEqual(parsed["counts"], {"PASS": 0, "PENDING": 1, "FAIL": 0})
        self.assertEqual(len(parsed["rows"]), 1)

    def test_git_ref_exists_returns_false_for_missing_object(self):
        # Non-existent sha must return False, never raise.
        self.assertFalse(b.git_ref_exists(Path(__file__).resolve().parents[3], "0" * 40))


if __name__ == "__main__":
    unittest.main()
