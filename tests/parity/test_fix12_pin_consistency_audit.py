#!/usr/bin/env python3
"""Unit tests for tools/parity/fix12_pin_consistency_audit.py (stdlib unittest)."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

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
        self.file.write_bytes(
            b"CHECK_A(576);\n"
            b"CHECK_B(32ULL);\n"
            b'CHECK_HASH("3a80607ffc002bcb");\n'
            b"CHECK_C(576, 32);\n"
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

        self.assertNotIn(b"\r", self.file.read_bytes())
        changed = audit.refresh_pins(self.root, self.actual)
        self.assertEqual(changed, ["tests/pins.cpp"])
        # Refresh must preserve the file's LF line endings on Windows.
        self.assertNotIn(b"\r", self.file.read_bytes())
        self.assertEqual(self.file.read_bytes().count(b"\n"), 4)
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


class ReferenceFlowRefreshTests(unittest.TestCase):
    def setUp(self) -> None:
        self._saved_pins = audit.REFERENCE_FLOW_PINS
        self._saved_evidence = audit.A21_EVIDENCE
        self._saved_tool = audit.A21_TOOL
        self._tmp = tempfile.TemporaryDirectory(prefix="fix12_refpin_test_")
        self.root = Path(self._tmp.name)
        (self.root / "tests").mkdir()
        (self.root / "tools").mkdir()
        self.test_file = self.root / "tests" / "test_ref.py"
        self.test_file.write_bytes(
            b'METRICS = {\n'
            b'    "bar_round": {\n'
            b'        "entries": 597,\n'
            b'        "trace_hash": "a6ce4727d645f155",\n'
            b'    },\n'
            b'}\n'
        )
        self.tool_file = self.root / "tools" / "run_ref.py"
        self.tool_file.write_bytes(
            b'assert bar_done[0]["data"].get("entries") == 597\n'
            b'assert bar_done[0]["data"].get("trace_hash") == "a6ce4727d645f155"\n'
            b'assert len(bar_steps) == 597\n'
        )
        audit.REFERENCE_FLOW_PINS = (
            ("tests/test_ref.py", r'"entries": (\d+),', "r15.entries"),
            ("tests/test_ref.py", r'"trace_hash": "([0-9a-f]{16})",', "r15.hash"),
            ("tools/run_ref.py",
             r'bar_done\[0\]\["data"\]\.get\("entries"\) == (\d+)',
             "r15.entries"),
            ("tools/run_ref.py",
             r'bar_done\[0\]\["data"\]\.get\("trace_hash"\) == "([0-9a-f]{16})"',
             "r15.hash"),
            ("tools/run_ref.py", r"len\(bar_steps\) == (\d+)", "r15.entries"),
        )
        audit.A21_EVIDENCE = "analysis/ref_evidence.json"
        audit.A21_TOOL = "tools/run_ref.py"
        self.actual = {"r15.entries": 598, "r15.ticks": 153,
                       "r15.hash": "c187ff5fc44a2794"}

    def tearDown(self) -> None:
        audit.REFERENCE_FLOW_PINS = self._saved_pins
        audit.A21_EVIDENCE = self._saved_evidence
        audit.A21_TOOL = self._saved_tool
        self._tmp.cleanup()

    def test_refresh_reference_flow_pins_rewrites_all_five_literals(self) -> None:
        before = audit.reference_flow_pin_check(self.root, self.actual)
        self.assertEqual(len(before), 5)
        self.assertEqual(sum(1 for p in before if not p["ok"]), 5)
        changed = audit.refresh_reference_flow_pins(self.root, self.actual)
        self.assertEqual(changed, ["tests/test_ref.py", "tools/run_ref.py"])
        text = self.test_file.read_text(encoding="utf-8")
        self.assertIn('"entries": 598,', text)
        self.assertIn('"trace_hash": "c187ff5fc44a2794",', text)
        tool_text = self.tool_file.read_text(encoding="utf-8")
        self.assertIn('get("entries") == 598', tool_text)
        self.assertIn('== "c187ff5fc44a2794"', tool_text)
        self.assertIn("len(bar_steps) == 598", tool_text)
        # LF line endings stay LF on Windows.
        self.assertNotIn(b"\r", self.test_file.read_bytes())
        self.assertNotIn(b"\r", self.tool_file.read_bytes())
        after = audit.reference_flow_pin_check(self.root, self.actual)
        self.assertEqual(after, [p for p in after if p["ok"]])
        self.assertEqual(sum(1 for p in after if not p["ok"]), 0)
        # Idempotent: a second refresh has nothing left to rewrite.
        self.assertEqual(audit.refresh_reference_flow_pins(self.root, self.actual), [])

    def _write_evidence(self, *, entries: int = 598, ticks: int = 153,
                        trace_hash: str = "c187ff5fc44a2794",
                        oracle_ok: bool = True,
                        deterministic: bool = True) -> None:
        path = self.root / audit.A21_EVIDENCE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({
            "stages": {"bar_round": {"entries": entries, "ticks": ticks,
                                      "trace_hash": trace_hash},
                       "save_tick_delta": 627, "load_tick_delta": 629},
            "oracle_all_passed": oracle_ok,
            "trace": {"deterministic": deterministic},
        }), encoding="utf-8")

    def test_verify_reference_flow_evidence_matches_fresh_r15(self) -> None:
        missing = audit.verify_reference_flow_evidence(self.root, self.actual)
        self.assertFalse(missing["ok"])
        self.assertEqual(missing["problems"], ["missing"])
        self._write_evidence()
        ok = audit.verify_reference_flow_evidence(self.root, self.actual)
        self.assertTrue(ok["ok"], ok)
        self.assertEqual(ok["problems"], [])
        self._write_evidence(entries=597)
        stale = audit.verify_reference_flow_evidence(self.root, self.actual)
        self.assertFalse(stale["ok"])
        self.assertTrue(any("bar_round.entries" in p for p in stale["problems"]))
        self._write_evidence(ticks=154, trace_hash="a6ce4727d645f155",
                             oracle_ok=False, deterministic=False)
        bad = audit.verify_reference_flow_evidence(self.root, self.actual)
        self.assertFalse(bad["ok"])
        joined = " ".join(bad["problems"])
        self.assertIn("bar_round.ticks", joined)
        self.assertIn("bar_round.trace_hash", joined)
        self.assertIn("oracle_all_passed", joined)
        self.assertIn("deterministic", joined)

    def test_build_ready_requires_mingw_archive_and_boot_harness(self) -> None:
        build = self.root / "build"
        (build / "lib").mkdir(parents=True)
        (build / "bin").mkdir(parents=True)
        self.assertFalse(audit.reference_flow_build_ready(self.root, build))
        exe = build / "bin" / ("dg_boot_harness_cli.exe" if audit.os.name == "nt"
                               else "dg_boot_harness_cli")
        exe.write_bytes(b"")
        # Boot harness without a MinGW archive (e.g. MSVC dg_*.lib tree).
        (build / "lib" / "dg_gameplay_session.lib").write_bytes(b"")
        self.assertFalse(audit.reference_flow_build_ready(self.root, build))
        (build / "lib" / "libdg_gameplay_session.a").write_bytes(b"")
        self.assertTrue(audit.reference_flow_build_ready(self.root, build))
        audit.A21_TOOL = "tools/missing_tool.py"
        self.assertFalse(audit.reference_flow_build_ready(self.root, build))

    def test_refresh_prepatches_tool_oracle_pins_before_running_it(self) -> None:
        # A fresh stale checkout cannot run the reference-flow tool until the
        # tool's own oracle literals match the fresh r15 metrics.  Simulate the
        # tool asserting its own pins are already updated when invoked.
        captured = {}

        def fake_run(cmd, **kwargs):
            captured["tool_text"] = self.tool_file.read_text(encoding="utf-8")
            evidence_path = Path(cmd[cmd.index("--evidence") + 1])
            evidence_path.write_text(json.dumps({
                "stages": {"bar_round": {"entries": 598, "ticks": 153,
                                          "trace_hash": "c187ff5fc44a2794"},
                           "save_tick_delta": 627, "load_tick_delta": 629},
                "oracle_all_passed": True,
                "trace": {"deterministic": True},
                "oracle_check_count": 63,
            }), encoding="utf-8")
            return subprocess.CompletedProcess(cmd, 0, "", "")

        with mock.patch.object(audit.subprocess, "run", side_effect=fake_run):
            info = audit.refresh_reference_flow(
                self.root, self.root / "build", self.actual)
        self.assertTrue(info["ok"], info)
        self.assertIn('get("entries") == 598', captured["tool_text"])
        self.assertIn('== "c187ff5fc44a2794"', captured["tool_text"])
        self.assertIn("len(bar_steps) == 598", captured["tool_text"])
        self.assertIn("tools/run_ref.py", info["updated_pins"])
        self.assertIn("tests/test_ref.py", info["updated_pins"])
        self.assertIn('"entries": 598,',
                      self.test_file.read_text(encoding="utf-8"))
        self.assertTrue((self.root / audit.A21_EVIDENCE).is_file())
        self.assertNotIn(b"\r", self.tool_file.read_bytes())

    def test_refresh_failure_restores_prepatched_tool(self) -> None:
        before = self.tool_file.read_bytes()
        with mock.patch.object(
                audit.subprocess, "run",
                return_value=subprocess.CompletedProcess([], 1, "", "boom")):
            info = audit.refresh_reference_flow(
                self.root, self.root / "build", self.actual)
        self.assertFalse(info["ok"])
        self.assertIn("boom", info["error"])
        self.assertEqual(self.tool_file.read_bytes(), before)
        self.assertFalse((self.root / audit.A21_EVIDENCE).is_file())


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

    def test_registry_covers_a9_saved_progress_bridge_and_audit(self) -> None:
        # fix12 helper a29 r3: a9/a17 saved-progress bridge test + audit tool
        # literals (fresh 598/84d8b725fc947348, seeded e8295db5d337a882,
        # playthrough sha256/records, script executions/commands) are registered
        # so check/refresh keep them in sync with the derived r15/p20 values.
        a9_files = {
            "tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp",
            "tools/parity/fix12_agent9_save_load_f2_f7_audit.py",
        }
        registered = [rel for rel, _p, _k, _f in audit.PINS if rel in a9_files]
        self.assertEqual(set(registered), a9_files)
        self.assertGreaterEqual(len(registered), 10)
        files = {rel for rel, _p, _k, _f in audit.PINS}
        for rel in a9_files:
            self.assertIn(rel, files)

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
        keys = set()
        for rel, pattern, key in audit.REFERENCE_FLOW_PINS:
            self.assertEqual(re.compile(pattern).groups, 1, rel)
            self.assertTrue(key.startswith(("r15.", "p20.", "ref.")))
            keys.add(key)
        self.assertTrue({"r15.entries", "r15.ticks", "r15.hash",
                         "ref.save_tick_delta",
                         "ref.load_tick_delta"}.issubset(keys))

    def test_reference_flow_patterns_match_repository_files(self) -> None:
        if not (REPO / "docs" / "ps4").is_dir():
            self.skipTest("not a repository checkout")
        for rel, pattern, key in audit.REFERENCE_FLOW_PINS:
            path = REPO / rel
            self.assertTrue(path.is_file(), f"missing pin file: {rel}")
            text = path.read_text(encoding="utf-8")
            self.assertTrue(list(re.finditer(pattern, text)),
                            f"pattern not found in {rel}: {pattern} ({key})")


if __name__ == "__main__":
    unittest.main()
