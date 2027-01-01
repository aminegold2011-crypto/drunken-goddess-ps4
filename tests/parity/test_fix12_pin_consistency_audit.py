#!/usr/bin/env python3
"""Unit tests for tools/parity/fix12_pin_consistency_audit.py (stdlib unittest)."""
from __future__ import annotations

import hashlib
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.parity import fix12_pin_consistency_audit as audit  # noqa: E402


class ParseR15Tests(unittest.TestCase):
    def test_parse_full_round_output(self) -> None:
        text = (
            "scenario=full_round\n"
            "1|1|map_enter|MapEntry|options=From=NewGame?\n"
            "2|1|begin_play|MapEntry|Start\n"
            "3|2|transition|GameOver|to=LV_Sandbox_MainGame\n"
            "ticks=2\n"
            "states=MapEntry,Start,GameOver\n"
            "hash=0123456789abcdef\n"
        )
        raw = text.encode("utf-8")
        parsed = audit.parse_r15_output(raw)
        self.assertEqual(parsed["scenario"], "full_round")
        self.assertEqual(parsed["entries"], 3)
        self.assertEqual(parsed["ticks"], 2)
        self.assertEqual(parsed["hash"], "0123456789abcdef")
        self.assertEqual(parsed["bytes"], len(raw))
        self.assertEqual(parsed["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertFalse(parsed["has_cr"])

    def test_rejects_wrong_scenario_or_missing_tail(self) -> None:
        with self.assertRaises(audit.AuditError):
            audit.parse_r15_output(b"scenario=other\nticks=2\nhash=0123456789abcdef\n")
        with self.assertRaises(audit.AuditError):
            audit.parse_r15_output(b"scenario=full_round\n1|1|x|y|z\n")


class ParseP20Tests(unittest.TestCase):
    def test_parse_summary_counters(self) -> None:
        header = {"type": "header", "schema": "dg-parity-trace-v1"}
        body = {"type": "state", "screen": "boot", "tick": 1}
        summary = {
            "type": "summary", "tick": 9, "final_screen": "load",
            "counters": {"session_entries": 597, "session_ticks": 153,
                         "session_trace_hash": "d4693f732f73531a",
                         "records": 3, "body_records": 1},
        }
        raw = ((json.dumps(header) + "\n" + json.dumps(body) + "\n"
                + json.dumps(summary) + "\n").encode("utf-8"))
        parsed = audit.parse_p20_trace(raw)
        self.assertEqual(parsed["records"], 3)
        self.assertEqual(parsed["body_records"], 1)
        self.assertEqual(parsed["bytes"], len(raw))
        self.assertEqual(parsed["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(parsed["final_tick"], 9)
        self.assertEqual(parsed["final_screen"], "load")
        self.assertEqual(parsed["summary_counters"]["session_entries"], 597)

    def test_rejects_non_summary_tail(self) -> None:
        raw = b'{"type": "header"}\n{"type": "state"}\n'
        with self.assertRaises(audit.AuditError):
            audit.parse_p20_trace(raw)


class PinRefreshTests(unittest.TestCase):
    def setUp(self) -> None:
        self._saved_pins = audit.PINS
        self._tmp = tempfile.TemporaryDirectory(prefix="fix12_pin_test_")
        self.root = Path(self._tmp.name)
        (self.root / "tests").mkdir()
        self.file = self.root / "tests" / "pins.cpp"
        self.file.write_text(
            "CHECK_A(576);\n"
            "CHECK_B(32ULL);\n"
            'CHECK_HASH("3a80607ffc002bcb");\n'
            "CHECK_C(576, 32);\n",
            encoding="utf-8",
        )
        audit.PINS = (
            ("tests/pins.cpp", r"CHECK_A\((\d+)\)", ["r15.entries"], 0),
            ("tests/pins.cpp", r"CHECK_B\((\d+)ULL\)", ["r15.ticks"], 0),
            ("tests/pins.cpp", r'CHECK_HASH\("([0-9a-f]{16})"\)', ["r15.hash"], 0),
            ("tests/pins.cpp", r"CHECK_C\((\d+), (\d+)\)",
             ["r15.entries", "r15.ticks"], 0),
        )
        self.actual = {
            "r15.entries": 597, "r15.ticks": 153,
            "r15.hash": "d4693f732f73531a",
        }

    def tearDown(self) -> None:
        audit.PINS = self._saved_pins
        self._tmp.cleanup()

    def test_stale_pins_reported_then_refreshed(self) -> None:
        mismatches, total = audit.check_pins(self.root, self.actual)
        self.assertEqual(total, 5)
        self.assertEqual(len(mismatches), 5)
        stale = {(m["file"], m["line"], m["captured"], m["expected"])
                 for m in mismatches}
        self.assertIn(("tests/pins.cpp", 1, "576", "597"), stale)
        self.assertIn(("tests/pins.cpp", 2, "32", "153"), stale)
        self.assertIn(("tests/pins.cpp", 3, "3a80607ffc002bcb",
                       "d4693f732f73531a"), stale)
        self.assertIn(("tests/pins.cpp", 4, "576", "597"), stale)
        self.assertIn(("tests/pins.cpp", 4, "32", "153"), stale)

        changed = audit.refresh_pins(self.root, self.actual)
        self.assertEqual(changed, ["tests/pins.cpp"])
        text = self.file.read_text(encoding="utf-8")
        self.assertIn("CHECK_A(597);", text)
        self.assertIn("CHECK_B(153ULL);", text)
        self.assertIn('CHECK_HASH("d4693f732f73531a");', text)
        self.assertIn("CHECK_C(597, 153);", text)

        mismatches, total = audit.check_pins(self.root, self.actual)
        self.assertEqual(total, 5)
        self.assertEqual(mismatches, [])

    def test_missing_pattern_and_missing_file_reported(self) -> None:
        audit.PINS = (
            ("tests/pins.cpp", r"NOT_THERE\((\d+)\)", ["r15.entries"], 0),
            ("tests/nope.cpp", r"X\((\d+)\)", ["r15.entries"], 0),
        )
        mismatches, total = audit.check_pins(self.root, self.actual)
        self.assertEqual(total, 0)
        kinds = sorted(m["mismatch"] for m in mismatches)
        self.assertEqual(kinds, ["missing-file", "pattern-not-found"])


class RegistryTests(unittest.TestCase):
    def test_registry_patterns_compile_and_group_counts_match(self) -> None:
        files = set()
        for rel, pattern, keys, flags in audit.PINS:
            regex = re.compile(pattern, flags)
            self.assertEqual(regex.groups, len(keys),
                             f"group count mismatch in {rel}: {pattern}")
            self.assertGreaterEqual(len(keys), 1)
            files.add(rel)
        self.assertGreaterEqual(len(files), 8)

    def test_registry_matches_repository_files(self) -> None:
        if not (REPO / "docs" / "ps4").is_dir():
            self.skipTest("not a repository checkout")
        for rel, pattern, keys, flags in audit.PINS:
            path = REPO / rel
            if not path.is_file():
                self.fail(f"registered pin file missing: {rel}")
            text = path.read_text(encoding="utf-8")
            matches = list(re.finditer(pattern, text, flags))
            self.assertTrue(matches, f"pattern not found in {rel}: {pattern}")

    def test_reference_flow_patterns_compile(self) -> None:
        for rel, pattern, key in audit.REFERENCE_FLOW_PINS:
            self.assertEqual(re.compile(pattern).groups, 1, rel)
            self.assertTrue(key.startswith(("r15.", "p20.")))


if __name__ == "__main__":
    unittest.main()
