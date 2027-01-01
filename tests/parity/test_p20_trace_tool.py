#!/usr/bin/env python3
"""Unit and CLI tests for ``tools/parity/p20_trace_tool.py``.

The fixtures are hand-authored synthetic unit vectors (never game logic and
never original captures).  They exercise the p20 acceptance profile layered on
top of the authoritative ``dg-parity-trace-v1`` schema: required screens,
canonical encoding, source/summary checks, save/load roundtrip evidence, cue
coverage, golden metadata and byte-for-byte determinism.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools" / "parity"
TOOL_PATH = TOOLS_DIR / "p20_trace_tool.py"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import p20_trace_tool as tool  # noqa: E402
import schema as parity_schema  # noqa: E402

SAVE_SHA = hashlib.sha256(b"p20-test-profile-save").hexdigest()
SAVE_SIZE = 1234


def base_records(header_screens=None, records=None):
    """Build a complete, schema-valid p20 synthetic fixture record list."""
    if header_screens is None:
        header_screens = list(tool.P20_REQUIRED_SCREENS)
    header = {
        "type": "header",
        "schema": parity_schema.TRACE_SCHEMA,
        "scenario": "host_full_playthrough",
        "source": "port",
        "provenance": "p20_trace_tool unit-test synthetic fixture (not original capture)",
        "screens": header_screens,
        "tick_rate": 60,
        "capture_tool": "p20_trace_tool tests",
    }
    if records is None:
        records = [
            {"type": "state", "tick": 0, "screen": "boot", "phase": "enter"},
            {"type": "input", "tick": 1, "device": "script", "state": "press", "action": "Confirm"},
            {"type": "event", "tick": 1, "name": "boot_to_title", "data": {"stage": "boot"}},
            {"type": "state", "tick": 2, "screen": "title", "phase": "replace", "from": "boot"},
            {"type": "state", "tick": 3, "screen": "menu", "phase": "push", "from": "title"},
            {"type": "state", "tick": 4, "screen": "bar_round", "phase": "replace", "from": "menu"},
            {"type": "state", "tick": 5, "screen": "search", "phase": "push", "from": "bar_round"},
            {"type": "state", "tick": 6, "screen": "result", "phase": "replace", "from": "search"},
            {"type": "state", "tick": 7, "screen": "pause", "phase": "push", "from": "result"},
            {"type": "state", "tick": 8, "screen": "settings", "phase": "push", "from": "pause"},
            {"type": "state", "tick": 9, "screen": "save", "phase": "replace", "from": "settings"},
            {
                "type": "save",
                "tick": 9,
                "action": "save",
                "slot": "profile",
                "result": "ok",
                "sha256": SAVE_SHA,
                "size": SAVE_SIZE,
            },
            {"type": "state", "tick": 10, "screen": "load", "phase": "replace", "from": "save"},
            {
                "type": "save",
                "tick": 10,
                "action": "load",
                "slot": "profile",
                "result": "ok",
                "sha256": SAVE_SHA,
                "size": SAVE_SIZE,
            },
            {
                "type": "ui",
                "tick": 11,
                "screen": "load",
                "widget": "Root/Status",
                "visible": True,
                "focus": True,
            },
            {
                "type": "audio",
                "tick": 11,
                "action": "play",
                "cue": "SYS_CUE_001",
                "channel": "sfx",
                "volume": 0.5,
                "loop": False,
            },
            {
                "type": "video",
                "tick": 11,
                "action": "play",
                "asset": "T_PRERENDER_OP_EN",
                "duration_ticks": 2433,
                "loop": False,
            },
        ]
    summary = {
        "type": "summary",
        "tick": 12,
        "result": "ok",
        "final_screen": "load",
        "counters": {"states": 10, "saves": 1, "loads": 1, "ticks": 13},
    }
    return [header] + list(records) + [summary]


def trace_bytes(records):
    text = "".join(parity_schema.dumps_record(record) + "\n" for record in records)
    return text.encode("utf-8")


def base_trace_bytes():
    return trace_bytes(base_records())


def run_cli(*args):
    proc = subprocess.run(
        [sys.executable, str(TOOL_PATH), *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )
    return proc.returncode, proc.stdout, proc.stderr


class P20ProfileTests(unittest.TestCase):
    def test_required_screens_contract(self):
        expected = (
            "boot",
            "title",
            "menu",
            "bar_round",
            "search",
            "result",
            "pause",
            "settings",
            "save",
            "load",
        )
        self.assertEqual(tool.P20_REQUIRED_SCREENS, expected)
        for screen in parity_schema.REQUIRED_COVERAGE_SCREENS:
            self.assertIn(screen, tool.P20_REQUIRED_SCREENS)
        self.assertIn("pause", tool.P20_REQUIRED_SCREENS)
        for screen in tool.P20_REQUIRED_SCREENS:
            self.assertIn(screen, parity_schema.SCREENS)

    def test_required_cue_types_contract(self):
        self.assertEqual(
            tool.P20_REQUIRED_CUE_TYPES,
            ("input", "event", "audio", "video", "ui", "save"),
        )


class CheckTraceTests(unittest.TestCase):
    def test_valid_trace_passes_all_checks(self):
        data = base_trace_bytes()
        report = tool.check_trace_bytes(data, label="trace.jsonl")
        self.assertTrue(report["pass"], report["errors"])
        self.assertEqual(report["schema"], tool.CHECK_SCHEMA)
        self.assertEqual(report["trace"], "trace.jsonl")
        self.assertEqual(report["sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(report["bytes"], len(data))
        self.assertEqual(report["records"], 19)
        self.assertEqual(report["source"], "port")
        self.assertEqual(report["scenario"], "host_full_playthrough")
        self.assertEqual(report["tick_rate"], 60)
        self.assertTrue(report["canonical"])
        self.assertEqual(report["covered_screens"], list(tool.P20_REQUIRED_SCREENS))
        self.assertEqual(report["missing_header_screens"], [])
        self.assertEqual(report["missing_state_screens"], [])
        self.assertEqual(report["first_state_screen"], "boot")
        self.assertEqual(report["errors"], [])
        self.assertTrue(all(item["ok"] for item in report["checks"]))
        self.assertEqual(report["save_load"]["matches"], [
            {"slot": "profile", "sha256": SAVE_SHA, "size": SAVE_SIZE}
        ])
        self.assertEqual(report["save_load"]["unmatched_loads"], [])
        self.assertEqual(report["cues"]["audio"], 1)
        self.assertEqual(report["cues"]["video"], 1)
        self.assertEqual(report["cues"]["save"], 2)

    def test_report_is_deterministic(self):
        data = base_trace_bytes()
        first = tool.check_trace_bytes(data, label="trace.jsonl")
        second = tool.check_trace_bytes(data, label="trace.jsonl")
        self.assertEqual(tool._dumps_json(first), tool._dumps_json(second))
        self.assertNotIn("C:", tool._dumps_json(first))

    def test_missing_state_screen_fails(self):
        all_records = base_records()
        body = [r for r in all_records[1:-1] if not (r["type"] == "state" and r["screen"] == "search")]
        data = trace_bytes(base_records(records=body))
        report = tool.check_trace_bytes(data, label="missing_search.jsonl")
        self.assertFalse(report["pass"])
        self.assertEqual(report["missing_header_screens"], [])
        self.assertEqual(report["missing_state_screens"], ["search"])
        joined = " ".join(report["errors"])
        self.assertIn("state_screen_coverage", joined)
        self.assertIn("search", joined)

    def test_missing_header_screen_fails(self):
        all_records = base_records()
        screens = [s for s in all_records[0]["screens"] if s != "menu"]
        body = []
        for record in all_records[1:-1]:
            if record["type"] == "state" and record["screen"] == "menu":
                continue
            if record["type"] == "state" and record["screen"] == "bar_round":
                record = dict(record)
                record["from"] = "title"
            body.append(record)
        data = trace_bytes(base_records(header_screens=screens, records=body))
        report = tool.check_trace_bytes(data, label="missing_menu.jsonl")
        self.assertFalse(report["pass"])
        self.assertIn("menu", report["missing_header_screens"])
        self.assertIn("menu", report["missing_state_screens"])
        self.assertTrue(any("header_screens_coverage" in e for e in report["errors"]))

    def test_save_state_required_even_with_save_record(self):
        all_records = base_records()
        body = [r for r in all_records[1:-1] if not (r["type"] == "state" and r["screen"] == "save")]
        data = trace_bytes(base_records(records=body))
        report = tool.check_trace_bytes(data, label="save_record_only.jsonl")
        self.assertFalse(report["pass"])
        self.assertEqual(report["missing_state_screens"], ["save"])
        self.assertEqual(report["covered_screens"].count("save"), 0)
        self.assertTrue(report["save_load"]["matches"])

    def test_load_state_required_even_with_load_record(self):
        all_records = base_records()
        body = [r for r in all_records[1:-1] if not (r["type"] == "state" and r["screen"] == "load")]
        data = trace_bytes(base_records(records=body))
        report = tool.check_trace_bytes(data, label="load_record_only.jsonl")
        self.assertFalse(report["pass"])
        self.assertEqual(report["missing_state_screens"], ["load"])
        self.assertIn("state_screen_coverage", " ".join(report["errors"]))

    def test_first_state_must_be_boot(self):
        all_records = base_records()
        body = [dict(r) for r in all_records[1:-1]]
        # Keep boot coverage but move it after title, leaving title first.
        for record in body:
            if record["type"] == "state" and record["screen"] == "boot":
                record["screen"] = "title"
                record["phase"] = "enter"
                record.pop("from", None)
                break
        # The existing title transition now duplicates title; turn it into boot.
        for record in body:
            if record["type"] == "state" and record["screen"] == "title" and record["phase"] == "replace":
                record["screen"] = "boot"
                record["from"] = "title"
                break
        data = trace_bytes(base_records(records=body))
        report = tool.check_trace_bytes(data, label="late_boot.jsonl")
        self.assertFalse(report["pass"])
        self.assertEqual(report["first_state_screen"], "title")
        self.assertTrue(any("boot_entry" in e for e in report["errors"]))
        self.assertEqual(report["missing_state_screens"], [])

    def test_source_must_be_port(self):
        all_records = base_records()
        header = dict(all_records[0])
        header["source"] = "synthetic"
        data = trace_bytes([header] + all_records[1:])
        report = tool.check_trace_bytes(data, label="synthetic.jsonl")
        self.assertFalse(report["pass"])
        self.assertEqual(report["source"], "synthetic")
        self.assertTrue(any("source_port" in e for e in report["errors"]))

    def test_summary_result_must_be_ok(self):
        all_records = base_records()
        summary = dict(all_records[-1])
        summary["result"] = "quit"
        data = trace_bytes(all_records[:-1] + [summary])
        report = tool.check_trace_bytes(data, label="quit.jsonl")
        self.assertFalse(report["pass"])
        self.assertTrue(any("summary_ok" in e for e in report["errors"]))

    def test_missing_audio_cue_fails(self):
        all_records = base_records()
        body = [r for r in all_records[1:-1] if r["type"] != "audio"]
        data = trace_bytes(base_records(records=body))
        report = tool.check_trace_bytes(data, label="no_audio.jsonl")
        self.assertFalse(report["pass"])
        self.assertEqual(report["cues"]["audio"], 0)
        self.assertTrue(any("audio" in e and "cue_coverage" in e for e in report["errors"]))

    def test_no_require_cues_allows_missing_audio(self):
        all_records = base_records()
        body = [r for r in all_records[1:-1] if r["type"] != "audio"]
        data = trace_bytes(base_records(records=body))
        report = tool.check_trace_bytes(data, label="no_audio.jsonl", require_cues=False)
        self.assertTrue(report["pass"], report["errors"])
        self.assertFalse(any(item["id"] == "cue_coverage" for item in report["checks"]))

    def test_save_load_roundtrip_requires_ok_save(self):
        all_records = base_records()
        body = [
            r
            for r in all_records[1:-1]
            if not (r["type"] == "save" and r["action"] == "save")
        ]
        data = trace_bytes(base_records(records=body))
        report = tool.check_trace_bytes(data, label="no_save_action.jsonl")
        self.assertFalse(report["pass"])
        self.assertTrue(any("save_load_roundtrip" in e for e in report["errors"]))

    def test_save_load_roundtrip_detects_mismatched_digest(self):
        all_records = base_records()
        body = [dict(r) for r in all_records[1:-1]]
        for record in body:
            if record["type"] == "save" and record["action"] == "load":
                record["sha256"] = "b" * 64
        data = trace_bytes(base_records(records=body))
        report = tool.check_trace_bytes(data, label="digest_mismatch.jsonl")
        self.assertFalse(report["pass"])
        self.assertEqual(len(report["save_load"]["unmatched_loads"]), 1)
        self.assertTrue(any("save_load_roundtrip" in e for e in report["errors"]))

    def test_save_load_roundtrip_requires_ok_load(self):
        all_records = base_records()
        body = [
            r
            for r in all_records[1:-1]
            if not (r["type"] == "save" and r["action"] == "load")
        ]
        data = trace_bytes(base_records(records=body))
        report = tool.check_trace_bytes(data, label="no_load_action.jsonl")
        self.assertFalse(report["pass"])
        self.assertTrue(any("save_load_roundtrip" in e for e in report["errors"]))

    def test_noncanonical_json_fails_canonical_check(self):
        all_records = base_records()
        text = "".join(
            json.dumps(record, sort_keys=False, separators=(", ", ": ")) + "\n"
            for record in all_records
        )
        report = tool.check_trace_bytes(text.encode("utf-8"), label="noncanonical.jsonl")
        self.assertFalse(report["pass"])
        self.assertFalse(report["canonical"])
        self.assertTrue(any("canonical" in e for e in report["errors"]))

    def test_crlf_bytes_rejected(self):
        data = base_trace_bytes().replace(b"\n", b"\r\n")
        report = tool.check_trace_bytes(data, label="crlf.jsonl")
        self.assertFalse(report["pass"])
        self.assertEqual(report["records"], 0)
        self.assertTrue(any("CR" in e for e in report["errors"]))

    def test_blank_line_rejected(self):
        data = base_trace_bytes().replace(b"\n", b"\n\n", 1)
        report = tool.check_trace_bytes(data, label="blank.jsonl")
        self.assertFalse(report["pass"])
        self.assertTrue(any("blank line" in e for e in report["errors"]))

    def test_duplicate_json_key_rejected(self):
        lines = base_trace_bytes().decode("utf-8").split("\n")
        lines[1] = lines[1][:-1] + ',"tick":0}'
        data = ("\n".join(lines)).encode("utf-8")
        report = tool.check_trace_bytes(data, label="dupkey.jsonl")
        self.assertFalse(report["pass"])
        self.assertTrue(any("duplicate" in e for e in report["errors"]))

    def test_unknown_record_field_rejected(self):
        all_records = base_records()
        header = dict(all_records[0])
        header["unexpected"] = "nope"
        data = trace_bytes([header] + all_records[1:])
        report = tool.check_trace_bytes(data, label="unknown_field.jsonl")
        self.assertFalse(report["pass"])
        self.assertEqual(report["records"], 0)

    def test_tick_order_enforced_by_schema(self):
        all_records = base_records()
        body = [dict(r) for r in all_records[1:-1]]
        # Lower the title state below the preceding event tick to force a decrease.
        for record in body:
            if record["type"] == "state" and record["screen"] == "title":
                record["tick"] = 0
                break
        data = trace_bytes(base_records(records=body))
        report = tool.check_trace_bytes(data, label="ticks.jsonl")
        self.assertFalse(report["pass"])
        self.assertTrue(any("lower than previous" in e for e in report["errors"]))

    def test_invalid_utf8_rejected(self):
        report = tool.check_trace_bytes(b"\xff\xfe\x00", label="bad_utf8.jsonl")
        self.assertFalse(report["pass"])
        self.assertTrue(any("not valid UTF-8" in e for e in report["errors"]))

    def test_empty_bytes_rejected(self):
        report = tool.check_trace_bytes(b"", label="empty.jsonl")
        self.assertFalse(report["pass"])
        self.assertEqual(report["bytes"], 0)
        self.assertTrue(report["errors"])

    def test_expect_sha256_and_bytes(self):
        data = base_trace_bytes()
        digest = hashlib.sha256(data).hexdigest()
        ok = tool.check_trace_bytes(
            data,
            label="trace.jsonl",
            expect_sha256=digest,
            expect_bytes=len(data),
        )
        self.assertTrue(ok["pass"], ok["errors"])
        bad = tool.check_trace_bytes(
            data,
            label="trace.jsonl",
            expect_sha256="0" * 64,
            expect_bytes=len(data) + 1,
        )
        self.assertFalse(bad["pass"])
        self.assertTrue(any("expect_sha256" in e for e in bad["errors"]))
        self.assertTrue(any("expect_bytes" in e for e in bad["errors"]))


class GoldenTests(unittest.TestCase):
    def test_golden_creation_is_deterministic_and_verifies(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trace = root / "trace.jsonl"
            trace.write_bytes(base_trace_bytes())
            golden_a = root / "golden_a.json"
            golden_b = root / "golden_b.json"

            code_a, out_a, err_a = run_cli(
                "golden", "--trace", str(trace), "--out-golden", str(golden_a)
            )
            self.assertEqual(code_a, 0, err_a)
            self.assertIn("GOLDEN", out_a)
            code_b, out_b, err_b = run_cli(
                "golden", "--trace", str(trace), "--out-golden", str(golden_b)
            )
            self.assertEqual(code_b, 0, err_b)
            self.assertTrue(out_b.startswith("GOLDEN "))
            self.assertEqual(golden_a.read_bytes(), golden_b.read_bytes())

            golden = json.loads(golden_a.read_text(encoding="utf-8"))
            self.assertEqual(golden["schema"], tool.GOLDEN_SCHEMA)
            self.assertEqual(golden["label"], "trace.jsonl")
            self.assertEqual(golden["trace_sha256"], hashlib.sha256(base_trace_bytes()).hexdigest())
            self.assertEqual(golden["trace_bytes"], len(base_trace_bytes()))
            self.assertEqual(golden["required_screens"], list(tool.P20_REQUIRED_SCREENS))
            self.assertNotIn(tmp, golden_a.read_text(encoding="utf-8"))

            code, out, err = run_cli(
                "check-golden",
                "--trace",
                str(trace),
                "--golden",
                str(golden_a),
                "--json",
            )
            self.assertEqual(code, 0, err)
            report = json.loads(out)
            self.assertTrue(report["pass"])
            self.assertTrue(report["identical_sha256"])
            self.assertTrue(report["identical_bytes"])
            self.assertEqual(report["mismatches"], [])
            self.assertEqual(report["errors"], [])

    def test_check_golden_detects_tampered_trace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trace = root / "trace.jsonl"
            trace.write_bytes(base_trace_bytes())
            golden = root / "golden.json"
            code, _, err = run_cli("golden", "--trace", str(trace), "--out-golden", str(golden))
            self.assertEqual(code, 0, err)

            tampered = root / "tampered.jsonl"
            tampered.write_bytes(base_trace_bytes().replace(b"SYS_CUE_001", b"SYS_CUE_999"))
            result = tool.check_golden_file(tampered, golden)
            self.assertFalse(result["pass"])
            self.assertFalse(result["identical_sha256"])
            self.assertTrue(any("trace_sha256" in m for m in result["mismatches"]))

    def test_check_golden_detects_tampered_golden(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trace = root / "trace.jsonl"
            trace.write_bytes(base_trace_bytes())
            golden = root / "golden.json"
            code, _, err = run_cli("golden", "--trace", str(trace), "--out-golden", str(golden))
            self.assertEqual(code, 0, err)
            payload = json.loads(golden.read_text(encoding="utf-8"))
            payload["trace_sha256"] = "0" * 64
            golden.write_text(tool._dumps_json(payload), encoding="utf-8")
            result = tool.check_golden_file(trace, golden)
            self.assertFalse(result["pass"])
            self.assertTrue(any("trace_sha256" in m for m in result["mismatches"]))

    def test_golden_rejects_invalid_trace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            all_records = base_records()
            body = [r for r in all_records[1:-1] if r["type"] != "audio"]
            trace = root / "bad.jsonl"
            trace.write_bytes(trace_bytes(base_records(records=body)))
            golden = root / "golden.json"
            code, out, _ = run_cli(
                "golden", "--trace", str(trace), "--out-golden", str(golden), "--json"
            )
            self.assertEqual(code, 1)
            self.assertFalse(golden.exists())
            report = json.loads(out)
            self.assertFalse(report["pass"])

    def test_check_golden_rejects_wrong_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trace = root / "trace.jsonl"
            trace.write_bytes(base_trace_bytes())
            golden = root / "golden.json"
            golden.write_text('{"schema":"not-a-p20-golden"}\n', encoding="utf-8")
            with self.assertRaises(tool.ToolError):
                tool.check_golden_file(trace, golden)

    def test_golden_json_flag_with_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trace = root / "trace.jsonl"
            trace.write_bytes(base_trace_bytes())
            golden = root / "golden.json"
            out = root / "summary.json"
            code, stdout, err = run_cli(
                "golden",
                "--trace",
                str(trace),
                "--out-golden",
                str(golden),
                "--json",
                "--out",
                str(out),
            )
            self.assertEqual(code, 0, err)
            self.assertEqual(stdout, "")
            summary = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(summary["schema"], tool.GOLDEN_SCHEMA)
            self.assertTrue(summary["pass"])
            self.assertTrue(golden.exists())


class DeterminismTests(unittest.TestCase):
    def _write_pair(self, root, second_bytes):
        first = root / "run_a.jsonl"
        second = root / "run_b.jsonl"
        first.write_bytes(base_trace_bytes())
        second.write_bytes(second_bytes)
        return first, second

    def test_identical_traces_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first, second = self._write_pair(root, base_trace_bytes())
            report = tool.check_determinism([first, second])
            self.assertTrue(report["pass"], report["errors"])
            self.assertTrue(report["identical"])
            self.assertTrue(report["all_valid"])
            self.assertEqual(len(report["runs"]), 2)
            self.assertEqual(report["sha256"], hashlib.sha256(base_trace_bytes()).hexdigest())
            self.assertEqual(report["errors"], [])

    def test_different_valid_traces_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            other = base_trace_bytes().replace(b"SYS_CUE_001", b"SYS_CUE_999")
            first, second = self._write_pair(root, other)
            report = tool.check_determinism([first, second])
            self.assertFalse(report["pass"])
            self.assertFalse(report["identical"])
            self.assertTrue(report["all_valid"])
            self.assertIn("traces differ byte-for-byte across runs", report["errors"])

    def test_invalid_trace_fails_even_if_identical(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            all_records = base_records()
            body = [r for r in all_records[1:-1] if r["type"] != "audio"]
            bad = trace_bytes(base_records(records=body))
            first, second = self._write_pair(root, bad)
            first.write_bytes(bad)
            report = tool.check_determinism([first, second])
            self.assertFalse(report["pass"])
            self.assertTrue(report["identical"])
            self.assertFalse(report["all_valid"])
            self.assertTrue(any("cue_coverage" in e for e in report["errors"]))

    def test_requires_at_least_two_traces(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / "only.jsonl"
            first.write_bytes(base_trace_bytes())
            with self.assertRaises(tool.ToolError):
                tool.check_determinism([first])
            code, _out, err = run_cli("determinism", "--trace", str(first))
            self.assertEqual(code, 2)
            self.assertIn("at least two", err)


class RecordTests(unittest.TestCase):
    def _write_emitter(self, root, body):
        script = root / "emitter.py"
        script.write_text(body, encoding="utf-8")
        return script

    def test_record_runs_deterministic_emitter(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "valid.jsonl"
            data = base_trace_bytes()
            source.write_bytes(data)
            emitter = self._write_emitter(
                root,
                "import pathlib, sys\n"
                "pathlib.Path(sys.argv[2]).write_bytes(pathlib.Path(sys.argv[1]).read_bytes())\n",
            )
            output = root / "out.jsonl"
            golden = root / "golden.json"
            argv = [sys.executable, str(emitter), str(source), "{out}"]
            report = tool.record_runs(argv, output, golden, runs=2)
            self.assertTrue(report["pass"], report["errors"])
            self.assertTrue(report["identical"])
            self.assertTrue(report["all_valid"])
            self.assertEqual(report["runs_requested"], 2)
            self.assertEqual(report["runs_completed"], 2)
            self.assertEqual(report["records"], 19)
            self.assertEqual(report["sha256"], hashlib.sha256(data).hexdigest())
            self.assertEqual(report["bytes"], len(data))
            self.assertTrue(report["golden_written"])
            self.assertEqual(output.read_bytes(), data)
            self.assertEqual(sorted(p.name for p in root.iterdir()),
                             ["emitter.py", "golden.json", "out.jsonl", "valid.jsonl"])
            self.assertNotIn(tmp, golden.read_text(encoding="utf-8"))
            golden_report = tool.check_golden_file(output, golden)
            self.assertTrue(golden_report["pass"], golden_report["errors"])

    def test_record_report_is_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "valid.jsonl"
            source.write_bytes(base_trace_bytes())
            emitter = self._write_emitter(
                root,
                "import pathlib, sys\n"
                "pathlib.Path(sys.argv[2]).write_bytes(pathlib.Path(sys.argv[1]).read_bytes())\n",
            )
            output = root / "out.jsonl"
            golden = root / "golden.json"
            argv = [sys.executable, str(emitter), str(source), "{out}"]
            first = tool.record_runs(argv, output, golden, runs=2)
            second = tool.record_runs(argv, output, golden, runs=2)
            self.assertTrue(first["pass"], first["errors"])
            self.assertEqual(tool._dumps_json(first), tool._dumps_json(second))

    def test_record_and_cli_detect_nondeterministic_emitter(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "valid.jsonl"
            source.write_bytes(base_trace_bytes())
            emitter = self._write_emitter(
                root,
                "import pathlib, sys\n"
                "data = pathlib.Path(sys.argv[1]).read_bytes()\n"
                "tag = b'0' if 'run_0' in sys.argv[2] else b'1'\n"
                "pathlib.Path(sys.argv[2]).write_bytes(data.replace(b'SYS_CUE_001', b'SYS_CUE_00' + tag))\n",
            )
            output = root / "out.jsonl"
            golden = root / "golden.json"
            argv = [sys.executable, str(emitter), str(source), "{out}"]
            report = tool.record_runs(argv, output, golden, runs=2)
            self.assertFalse(report["pass"])
            self.assertFalse(report["identical"])
            self.assertTrue(report["all_valid"])
            self.assertFalse(report["golden_written"])
            self.assertFalse(output.exists())
            self.assertFalse(golden.exists())
            self.assertIn("trace output differs between runs", report["errors"])

            code, out, _err = run_cli(
                "record",
                "--output",
                str(output),
                "--golden",
                str(golden),
                "--runs",
                "2",
                "--json",
                "--",
                sys.executable,
                str(emitter),
                str(source),
                "{out}",
            )
            self.assertEqual(code, 1)
            cli_report = json.loads(out)
            self.assertFalse(cli_report["pass"])
            self.assertFalse(cli_report["identical"])

    def test_cli_record_runs_deterministic_emitter(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "valid.jsonl"
            source.write_bytes(base_trace_bytes())
            emitter = self._write_emitter(
                root,
                "import pathlib, sys\n"
                "pathlib.Path(sys.argv[2]).write_bytes(pathlib.Path(sys.argv[1]).read_bytes())\n",
            )
            output = root / "out.jsonl"
            golden = root / "golden.json"
            code, out, err = run_cli(
                "record",
                "--output",
                str(output),
                "--golden",
                str(golden),
                "--runs",
                "2",
                "--json",
                "--",
                sys.executable,
                str(emitter),
                str(source),
                "{out}",
            )
            self.assertEqual(code, 0, err)
            report = json.loads(out)
            self.assertTrue(report["pass"], report["errors"])
            self.assertTrue(report["identical"])
            self.assertEqual(report["runs_completed"], 2)
            self.assertTrue(report["golden_written"])
            self.assertTrue(output.exists())
            self.assertTrue(golden.exists())

    def test_record_emitter_exit_code_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            emitter = self._write_emitter(root, "raise SystemExit(3)\n")
            output = root / "out.jsonl"
            golden = root / "golden.json"
            report = tool.record_runs(
                [sys.executable, str(emitter), "{out}"], output, golden, runs=2
            )
            self.assertFalse(report["pass"])
            self.assertFalse(report["golden_written"])
            self.assertEqual(report["runs_completed"], 0)
            self.assertTrue(any("exit code 3" in e for e in report["errors"]))
            self.assertFalse(output.exists())

    def test_record_emitter_missing_out_file_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            emitter = self._write_emitter(root, "pass\n")
            report = tool.record_runs(
                [sys.executable, str(emitter), "{out}"],
                root / "out.jsonl",
                root / "golden.json",
                runs=2,
            )
            self.assertFalse(report["pass"])
            self.assertEqual(report["runs_completed"], 0)
            self.assertTrue(any("no trace output" in e for e in report["errors"]))

    def test_record_validation_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(tool.ToolError):
                tool.record_runs([sys.executable, "-c", "pass"], root / "o", root / "g", runs=1)
            with self.assertRaises(tool.ToolError):
                tool.record_runs([], root / "o", root / "g", runs=2)

    def test_record_missing_command_reports_usage(self):
        code, _out, err = run_cli(
            "record", "--output", "o.jsonl", "--golden", "g.json", "--json"
        )
        self.assertEqual(code, 2)
        self.assertIn("requires a command", err)


class CliTests(unittest.TestCase):
    def test_validate_json_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trace = root / "trace.jsonl"
            trace.write_bytes(base_trace_bytes())
            code, out, err = run_cli("validate", "--trace", str(trace), "--json")
            self.assertEqual(code, 0, err)
            report = json.loads(out)
            self.assertTrue(report["pass"])
            self.assertEqual(report["schema"], tool.CHECK_SCHEMA)
            self.assertEqual(report["trace"], "trace.jsonl")
            digest = hashlib.sha256(base_trace_bytes()).hexdigest()
            self.assertEqual(report["sha256"], digest)
            self.assertEqual(report["bytes"], len(base_trace_bytes()))
            self.assertNotIn(tmp, out)

    def test_validate_json_fail_exit_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trace = root / "missing_search.jsonl"
            all_records = base_records()
            body = [r for r in all_records[1:-1]
                    if not (r["type"] == "state" and r["screen"] == "search")]
            trace.write_bytes(trace_bytes(base_records(records=body)))
            code, out, _err = run_cli("validate", "--trace", str(trace), "--json")
            self.assertEqual(code, 1)
            report = json.loads(out)
            self.assertFalse(report["pass"])
            self.assertEqual(report["missing_state_screens"], ["search"])
            self.assertEqual(report["errors"][0].split(":")[0], "state_screen_coverage")

    def test_validate_human_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trace = root / "trace.jsonl"
            trace.write_bytes(base_trace_bytes())
            code, out, err = run_cli("validate", "--trace", str(trace))
            self.assertEqual(code, 0, err)
            self.assertTrue(out.startswith("PASS "))
            self.assertIn("covered=", out)
            self.assertIn("sha256=", out)

    def test_validate_out_writes_deterministic_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trace = root / "trace.jsonl"
            trace.write_bytes(base_trace_bytes())
            report_path = root / "report.json"
            code, stdout, err = run_cli(
                "validate", "--trace", str(trace), "--json", "--out", str(report_path)
            )
            self.assertEqual(code, 0, err)
            self.assertEqual(stdout, "")
            first = report_path.read_bytes()
            code2, _, err2 = run_cli(
                "validate", "--trace", str(trace), "--json", "--out", str(report_path)
            )
            self.assertEqual(code2, 0, err2)
            self.assertEqual(first, report_path.read_bytes())
            self.assertTrue(json.loads(first.decode("utf-8"))["pass"])

    def test_validate_label_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trace = root / "trace.jsonl"
            trace.write_bytes(base_trace_bytes())
            code, out, err = run_cli(
                "validate", "--trace", str(trace), "--json", "--label", "custom-label"
            )
            self.assertEqual(code, 0, err)
            self.assertEqual(json.loads(out)["trace"], "custom-label")

    def test_validate_expect_sha_and_bytes_cli(self):
        data = base_trace_bytes()
        digest = hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trace = root / "trace.jsonl"
            trace.write_bytes(data)
            code, out, err = run_cli(
                "validate",
                "--trace",
                str(trace),
                "--expect-sha256",
                digest,
                "--expect-bytes",
                str(len(data)),
                "--json",
            )
            self.assertEqual(code, 0, err)
            self.assertTrue(json.loads(out)["pass"])
            code_bad, out_bad, _ = run_cli(
                "validate", "--trace", str(trace), "--expect-sha256", "0" * 64, "--json"
            )
            self.assertEqual(code_bad, 1)
            report_bad = json.loads(out_bad)
            self.assertFalse(report_bad["pass"])
            self.assertTrue(any("expect_sha256" in e for e in report_bad["errors"]))

    def test_validate_missing_file_exit_two(self):
        code, out, err = run_cli("validate", "--trace", "definitely-not-here-12345.jsonl")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("ERROR:", err)

    def test_golden_check_cli_tampered_exit_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trace = root / "trace.jsonl"
            trace.write_bytes(base_trace_bytes())
            golden = root / "golden.json"
            code, _, err = run_cli("golden", "--trace", str(trace), "--out-golden", str(golden))
            self.assertEqual(code, 0, err)
            tampered = root / "tampered.jsonl"
            tampered.write_bytes(base_trace_bytes().replace(b"SYS_CUE_001", b"SYS_CUE_999"))
            code, out, _ = run_cli(
                "check-golden",
                "--trace",
                str(tampered),
                "--golden",
                str(golden),
                "--json",
            )
            self.assertEqual(code, 1)
            report = json.loads(out)
            self.assertFalse(report["pass"])
            self.assertTrue(report["mismatches"])

    def test_determinism_cli_pass_and_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / "a.jsonl"
            second = root / "b.jsonl"
            first.write_bytes(base_trace_bytes())
            second.write_bytes(base_trace_bytes())
            code, out, err = run_cli(
                "determinism", "--trace", str(first), "--trace", str(second), "--json"
            )
            self.assertEqual(code, 0, err)
            self.assertTrue(json.loads(out)["pass"])
            second.write_bytes(base_trace_bytes().replace(b"SYS_CUE_001", b"SYS_CUE_999"))
            code_bad, out_bad, _ = run_cli(
                "determinism", "--trace", str(first), "--trace", str(second), "--json"
            )
            self.assertEqual(code_bad, 1)
            report_bad = json.loads(out_bad)
            self.assertFalse(report_bad["pass"])
            self.assertFalse(report_bad["identical"])
            self.assertIn("traces differ byte-for-byte across runs", report_bad["errors"])

    def test_usage_error_exit_two(self):
        code, _out, err = run_cli("validate")
        self.assertEqual(code, 2)
        self.assertTrue(err)


class HelperTests(unittest.TestCase):
    def test_dumps_json_is_sorted_ascii_lf(self):
        text = tool._dumps_json({"b": 1, "a": "caf\u00e9"})
        self.assertEqual(text, '{\n  "a": "caf\\u00e9",\n  "b": 1\n}\n')
        self.assertNotIn("\r", text)

    def test_default_label_relative_and_external(self):
        inside = REPO_ROOT / "tools" / "parity" / "fake_trace.jsonl"
        self.assertEqual(tool.default_label(inside), "tools/parity/fake_trace.jsonl")
        self.assertEqual(tool.default_label(Path("C:/outside/place/trace.jsonl")), "trace.jsonl")

    def test_ordered_unique_schema_screens(self):
        self.assertEqual(
            tool._ordered_schema_screens(["load", "boot", "load", "title"]),
            ["boot", "title", "load"],
        )

    def test_tool_version_constants(self):
        self.assertEqual(tool.TOOL_VERSION, "p20-trace-tool-v1")
        self.assertEqual(tool.CHECK_SCHEMA, "dg-p20-trace-check-v1")
        self.assertEqual(tool.GOLDEN_SCHEMA, "dg-p20-trace-golden-v1")
        self.assertEqual(tool.GOLDEN_CHECK_SCHEMA, "dg-p20-trace-golden-check-v1")
        self.assertEqual(tool.DETERMINISM_SCHEMA, "dg-p20-trace-determinism-v1")
        self.assertEqual(tool.RECORD_SCHEMA, "dg-p20-trace-record-v1")


if __name__ == "__main__":
    unittest.main()
