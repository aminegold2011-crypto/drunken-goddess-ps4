#!/usr/bin/env python3
"""Unit tests for tools/parity/p20_agent31_trace_diff.py (p20 helper agent-31).

Standard library only; synthetic JSONL traces in temp dirs, no game files.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.parity import p20_agent31_trace_diff as tdiff  # noqa: E402


def _trace(records):
    return "".join(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n" for r in records)


def _base_records(game_sha="a" * 64, game_size=10, save_value=7):
    return [
        {
            "type": "header",
            "schema": "dg-parity-trace-v1",
            "scenario": "unit",
            "source": "port",
            "provenance": "synthetic",
            "screens": ["save", "load"],
            "tick_rate": 60,
        },
        {"type": "state", "tick": 1, "screen": "save", "phase": "enter", "raw": "save"},
        {
            "type": "save",
            "tick": 2,
            "action": "save",
            "slot": "GameData",
            "result": "ok",
            "size": game_size,
            "sha256": game_sha,
        },
        {"type": "save", "tick": 3, "action": "save", "slot": "system", "result": "ok"},
        {"type": "save", "tick": 4, "action": "load", "slot": "system", "result": "ok"},
        {
            "type": "save",
            "tick": 5,
            "action": "load",
            "slot": "GameData",
            "result": "ok",
            "size": game_size,
            "sha256": game_sha,
        },
        {
            "counters": {"records": 6, "save_profile_bytes": game_size, "value": save_value},
            "final_screen": "load",
            "result": "ok",
            "tick": 5,
            "type": "summary",
        },
    ]


class TraceDiffTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="p20_trace_diff_")
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _write(self, name, records):
        path = self.tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_trace(records), encoding="utf-8", newline="\n")
        return path

    def test_identical_traces_report_identical(self):
        a = self._write("a/trace.jsonl", _base_records())
        b = self._write("b/other.jsonl", _base_records())
        report = tdiff.diff_traces(a, b)
        self.assertTrue(report["identical"])
        self.assertEqual(report["differing_records"], 0)
        self.assertIsNone(report["first_differing_index"])
        self.assertEqual(report["diff_by_type"], {})
        self.assertEqual(report["diff_by_tick"], {})
        self.assertFalse(report["save_pairs"]["changed"])
        self.assertEqual(report["summary_counter_diffs"], [])
        self.assertEqual(report["a"]["label"], "trace.jsonl")
        self.assertEqual(report["b"]["label"], "other.jsonl")
        self.assertEqual(report["a"]["record_counts"]["save"], 4)
        self.assertEqual(tdiff.main(["--a", str(a), "--b", str(b)]), 0)

    def test_save_digest_change_is_localized(self):
        a = self._write("a.jsonl", _base_records())
        b = self._write("b.jsonl", _base_records(game_sha="b" * 64, game_size=4, save_value=4))
        report = tdiff.diff_traces(a, b)
        self.assertFalse(report["identical"])
        # save tick2 + load tick5 + summary record
        self.assertEqual(report["differing_records"], 3)
        self.assertEqual(report["first_differing_index"], 2)
        self.assertEqual(report["diff_by_type"], {"save": 2, "summary": 1})
        self.assertEqual(report["diff_by_tick"], {"2": 1, "5": 2})
        self.assertTrue(report["save_pairs"]["changed"])
        self.assertEqual(report["save_pairs"]["a"][0]["size"], 10)
        self.assertEqual(report["save_pairs"]["b"][0]["size"], 4)
        self.assertEqual(report["save_pairs"]["b"][0]["save_index"], 2)
        self.assertEqual(report["save_pairs"]["b"][0]["load_index"], 5)
        counter_keys = [d["key"] for d in report["summary_counter_diffs"]]
        self.assertEqual(counter_keys, ["save_profile_bytes", "value"])
        self.assertEqual(tdiff.main(["--a", str(a), "--b", str(b)]), 1)

    def test_length_difference_and_truncation(self):
        recs_a = _base_records()
        recs_b = _base_records()
        recs_b.insert(1, {"type": "state", "tick": 1, "screen": "save", "phase": "stay", "raw": "save"})
        a = self._write("a.jsonl", recs_a)
        b = self._write("b.jsonl", recs_b)
        report = tdiff.diff_traces(a, b, max_diffs=1)
        self.assertFalse(report["record_count_equal"])
        self.assertEqual(report["record_count_delta"], 1)
        self.assertGreaterEqual(report["differing_records"], 1)
        self.assertTrue(report["diffs_truncated"])
        self.assertEqual(len(report["diffs"]), 1)

    def test_header_and_summary_without_type_field(self):
        header = {"schema": "dg-parity-trace-v1", "scenario": "unit", "source": "port"}
        body = {"type": "event", "tick": 1, "name": "x", "data": {}}
        summary = {"counters": {"records": 1}, "final_screen": "load", "result": "ok", "tick": 1}
        a = self._write("a.jsonl", [header, body, summary])
        summary_b = {"counters": {"records": 2}, "final_screen": "load", "result": "ok", "tick": 1}
        b = self._write("b.jsonl", [header, body, summary_b])
        report = tdiff.diff_traces(a, b)
        self.assertEqual(report["a"]["record_counts"], {"event": 1, "header": 1, "summary": 1})
        self.assertEqual(report["diff_by_type"], {"summary": 1})
        self.assertEqual(report["summary_counter_diffs"], [{"key": "records", "a": 1, "b": 2}])
        self.assertEqual(report["diffs"][0]["tick"], 1)

    def test_cli_report_is_deterministic_and_json(self):
        a = self._write("dir/ref.jsonl", _base_records())
        b = self._write("other/cand.jsonl", _base_records(game_sha="c" * 64, save_value=9))
        out1 = self.tmp / "r1.json"
        out2 = self.tmp / "r2.json"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc1 = tdiff.main(["--a", str(a), "--b", str(b), "--out", str(out1), "--json"])
        with contextlib.redirect_stdout(io.StringIO()):
            rc2 = tdiff.main(["--a", str(a), "--b", str(b), "--out", str(out2)])
        self.assertEqual((rc1, rc2), (1, 1))
        self.assertEqual(out1.read_bytes(), out2.read_bytes())
        text = out1.read_text(encoding="utf-8")
        self.assertNotIn("dir/ref.jsonl", text)
        self.assertNotIn("other/cand.jsonl", text)
        parsed = json.loads(text)
        self.assertEqual(parsed["schema"], "dg-p20-trace-diff-v1")
        self.assertEqual(parsed["a"]["label"], "ref.jsonl")
        self.assertEqual(parsed["b"]["label"], "cand.jsonl")
        cli_stdout = json.loads(buf.getvalue())
        self.assertEqual(cli_stdout, parsed)

    def test_bad_inputs_exit_two(self):
        good = self._write("good.jsonl", _base_records())
        bad = self.tmp / "bad.jsonl"
        bad.write_text("{not-json}\n", encoding="utf-8")
        empty = self.tmp / "empty.jsonl"
        empty.write_text("", encoding="utf-8")
        for args in (
            ["--a", str(good), "--b", str(self.tmp / "missing.jsonl")],
            ["--a", str(good), "--b", str(bad)],
            ["--a", str(good), "--b", str(empty)],
            ["--a", str(good), "--b", str(good), "--max-diffs", "-1"],
        ):
            err = io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                rc = tdiff.main(args)
            self.assertEqual(rc, 2, args)
            self.assertIn("error:", err.getvalue())


if __name__ == "__main__":
    unittest.main()
