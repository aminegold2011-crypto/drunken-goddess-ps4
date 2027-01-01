#!/usr/bin/env python3
"""Unit tests for tools/parity/p20_agent31_acceptance.py (p20 helper agent-31).

Standard library only.  All traces are synthetic ``dg-parity-trace-v1`` vectors
generated in memory/temp dirs; no original game files are read.
"""
from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.parity import p20_agent31_acceptance as a31  # noqa: E402
from tools.parity import schema as parity_schema  # noqa: E402

SAVE_SHA = "a" * 64


def make_p20_records():
    """A minimal schema-valid synthetic trace covering the full p20 profile."""
    screens = [
        "boot",
        "title",
        "menu",
        "bar_round",
        "gameplay",
        "search",
        "result",
        "pause",
        "settings",
        "save",
        "load",
    ]
    header = {
        "type": "header",
        "schema": "dg-parity-trace-v1",
        "scenario": "p20_agent31_synthetic",
        "source": "port",
        "provenance": "synthetic unit-test vector for agent-31 acceptance tool",
        "screens": screens,
        "tick_rate": 60,
    }
    body = [
        {"type": "state", "tick": 0, "screen": "boot", "phase": "enter", "raw": "boot"},
        {"type": "input", "tick": 1, "device": "keyboard", "state": "press", "key": "Enter"},
        {"type": "state", "tick": 2, "screen": "title", "phase": "enter", "raw": "title"},
        {"type": "state", "tick": 3, "screen": "menu", "phase": "enter", "raw": "menu"},
        {
            "type": "state",
            "tick": 4,
            "screen": "bar_round",
            "phase": "enter",
            "raw": "bar_round",
        },
        {"type": "event", "tick": 5, "name": "bar.round.started", "data": {"seed": 1}},
        {"type": "score", "tick": 6, "target": "coins", "value": 10, "delta": 10},
        {"type": "input", "tick": 7, "device": "action", "state": "press", "action": "Accept"},
        {"type": "state", "tick": 8, "screen": "search", "phase": "enter", "raw": "search"},
        {"type": "event", "tick": 9, "name": "search.started"},
        {"type": "state", "tick": 10, "screen": "result", "phase": "enter", "raw": "result"},
        {"type": "state", "tick": 11, "screen": "pause", "phase": "enter", "raw": "pause"},
        {"type": "input", "tick": 12, "device": "keyboard", "state": "press", "key": "Escape"},
        {"type": "state", "tick": 13, "screen": "settings", "phase": "enter", "raw": "settings"},
        {
            "type": "ui",
            "tick": 14,
            "screen": "settings",
            "widget": "text_speed",
            "visible": True,
            "value": "fast",
        },
        {"type": "audio", "tick": 15, "action": "play", "cue": "ui_confirm", "channel": "ui"},
        {
            "type": "video",
            "tick": 16,
            "action": "play",
            "asset": "Movie/Logo/T_PRERENDER_OP_EN.mp4",
        },
        {"type": "state", "tick": 17, "screen": "save", "phase": "enter", "raw": "save"},
        {
            "type": "save",
            "tick": 18,
            "action": "save",
            "slot": "0",
            "result": "ok",
            "sha256": SAVE_SHA,
            "size": 1024,
        },
        {"type": "state", "tick": 19, "screen": "load", "phase": "enter", "raw": "load"},
        {
            "type": "save",
            "tick": 20,
            "action": "load",
            "slot": "0",
            "result": "ok",
            "sha256": SAVE_SHA,
            "size": 1024,
        },
        {"type": "state", "tick": 21, "screen": "title", "phase": "enter", "raw": "title"},
    ]
    summary = {
        "type": "summary",
        "tick": 21,
        "result": "ok",
        "final_screen": "title",
        "counters": {"records": len(body) + 2},
    }
    return [header] + body + [summary]


def canonical_bytes(records):
    return parity_schema.canonical_trace_text(records).encode("utf-8")


def evaluate(records, require_cues=True):
    return a31.evaluate_trace_bytes(
        canonical_bytes(records), label="unit/synthetic.jsonl", require_cues=require_cues
    )


def find_check(report, check_id):
    for check in report["checks"]:
        if check["id"] == check_id:
            return check
    raise AssertionError(f"missing check {check_id}: {[c['id'] for c in report['checks']]}")


def body_index(records, predicate):
    for index, record in enumerate(records):
        if predicate(record):
            return index
    raise AssertionError("no matching record")


class TempDirMixin:
    def make_temp_dir(self, tag="p20a31"):
        path = Path(tempfile.mkdtemp(prefix=f"dg_{tag}_"))
        self.addCleanup(lambda: shutil.rmtree(path, ignore_errors=True))
        return path


class AcceptanceProfilePassTests(unittest.TestCase, TempDirMixin):
    def test_valid_p20_trace_passes_all_checks(self):
        report = evaluate(make_p20_records())
        self.assertTrue(report["pass"], report["checks"])
        self.assertEqual(report["schema"], a31.CHECK_SCHEMA)
        self.assertTrue(report["canonical"])
        self.assertEqual(
            report["screens_entered"], list(a31.REQUIRED_SCREENS)
        )
        self.assertEqual(report["screens_missing"], [])
        self.assertEqual(report["cues_missing"], [])
        self.assertEqual(
            [p["slot"] for p in report["save_load_pairs"]], ["0"]
        )
        self.assertEqual(report["save_load_pairs"][0]["sha256"], SAVE_SHA)
        self.assertTrue(all(check["ok"] for check in report["checks"]))
        self.assertEqual(report["ticks"], {"first": 0, "last": 21})
        self.assertEqual(report["record_count"], len(make_p20_records()))

    def test_report_is_deterministic_and_contains_no_paths(self):
        records = make_p20_records()
        first = evaluate(records)
        second = evaluate(records)
        self.assertEqual(first, second)
        text = a31._dumps_json(first)
        self.assertNotIn("\\", text)
        self.assertNotIn("C:", text)

    def test_non_canonical_serialization_fails_canonical_check(self):
        records = make_p20_records()
        pretty = "".join(
            json.dumps(record, sort_keys=True) + "\n" for record in records
        ).encode("utf-8")
        report = a31.evaluate_trace_bytes(pretty, label="unit/pretty.jsonl")
        self.assertFalse(report["pass"])
        self.assertTrue(find_check(report, "schema")["ok"])
        self.assertFalse(find_check(report, "canonical_bytes")["ok"])
        self.assertFalse(report["canonical"])

    def test_no_require_cues_allows_missing_cue_types(self):
        records = make_p20_records()
        trimmed = [
            r
            for r in records
            if r["type"] not in ("audio", "video", "ui")
        ]
        strict = evaluate(trimmed, require_cues=True)
        self.assertFalse(strict["pass"])
        self.assertEqual(strict["cues_missing"], ["audio", "video", "ui"])
        relaxed = evaluate(trimmed, require_cues=False)
        self.assertTrue(relaxed["pass"], relaxed["checks"])
        self.assertNotIn("cues_all", [c["id"] for c in relaxed["checks"]])

    def test_phase_push_replace_stay_count_as_entering(self):
        records = make_p20_records()
        idx = body_index(
            records,
            lambda r: r.get("type") == "state" and r.get("screen") == "result",
        )
        records[idx]["phase"] = "push"
        report = evaluate(records)
        self.assertTrue(report["pass"], report["checks"])

    def test_multiple_save_load_roundtrips_match_by_digest(self):
        records = make_p20_records()
        summary = records.pop()
        other_sha = "b" * 64
        save_idx = len(records)
        records.append(
            {
                "type": "save",
                "tick": 22,
                "action": "save",
                "slot": "1",
                "result": "ok",
                "sha256": other_sha,
                "size": 2048,
            }
        )
        records.append(
            {
                "type": "save",
                "tick": 23,
                "action": "load",
                "slot": "1",
                "result": "ok",
                "sha256": other_sha,
                "size": 2048,
            }
        )
        summary["tick"] = 23
        records.append(summary)
        self.assertGreater(save_idx, 0)
        report = evaluate(records)
        self.assertTrue(report["pass"], report["checks"])
        self.assertEqual(len(report["save_load_pairs"]), 2)
        self.assertEqual(
            [p["slot"] for p in report["save_load_pairs"]], ["0", "1"]
        )

    def test_cli_check_passes_and_writes_lf_json(self):
        tmp = self.make_temp_dir()
        trace_path = tmp / "trace.jsonl"
        trace_path.write_bytes(canonical_bytes(make_p20_records()))
        out_path = tmp / "report.json"
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = a31.main(
                ["check", "--trace", str(trace_path), "--json", "--out", str(out_path)]
            )
        self.assertEqual(code, 0)
        raw = out_path.read_bytes()
        self.assertNotIn(b"\r", raw)
        payload = json.loads(raw.decode("utf-8"))
        self.assertTrue(payload["pass"])
        self.assertEqual(json.loads(stdout.getvalue()), payload)


class AcceptanceProfileFailureTests(unittest.TestCase):
    def assert_check_fails(self, report, check_id, detail_contains=None):
        self.assertFalse(report["pass"])
        check = find_check(report, check_id)
        self.assertFalse(check["ok"], check)
        if detail_contains is not None:
            self.assertIn(detail_contains, check.get("detail", ""))

    def test_each_missing_header_screen_fails(self):
        for screen in a31.REQUIRED_SCREENS:
            with self.subTest(screen=screen):
                records = make_p20_records()
                records[0]["screens"] = [
                    s for s in records[0]["screens"] if s != screen
                ]
                # Drop screen references too so the base schema stays valid.
                records = [
                    r
                    for r in records
                    if not (r.get("type") == "state" and r.get("screen") == screen)
                    and r.get("screen") != screen
                ]
                if records[-1].get("final_screen") == screen:
                    records[-1]["final_screen"] = "boot"
                report = evaluate(records)
                self.assertTrue(find_check(report, "schema")["ok"], report)
                self.assert_check_fails(report, "header_screens_all", screen)

    def test_each_missing_state_screen_fails(self):
        for screen in a31.REQUIRED_SCREENS:
            with self.subTest(screen=screen):
                records = make_p20_records()
                records = [
                    r
                    for r in records
                    if not (r.get("type") == "state" and r.get("screen") == screen)
                ]
                report = evaluate(records)
                self.assert_check_fails(report, "state_screens_all", screen)

    def test_exit_and_pop_phases_do_not_count_as_entered(self):
        for phase in ("exit", "pop"):
            with self.subTest(phase=phase):
                records = make_p20_records()
                idx = body_index(
                    records,
                    lambda r: r.get("type") == "state"
                    and r.get("screen") == "pause",
                )
                records[idx]["phase"] = phase
                report = evaluate(records)
                self.assert_check_fails(report, "state_screens_all", "pause")

    def test_first_state_must_enter_boot(self):
        records = make_p20_records()
        idx = body_index(
            records,
            lambda r: r.get("type") == "state" and r.get("screen") == "boot",
        )
        del records[idx]
        report = evaluate(records)
        self.assert_check_fails(report, "first_state_boot")
        self.assert_check_fails(report, "state_screens_all", "boot")

    def test_first_state_pop_boot_is_not_an_entry(self):
        records = make_p20_records()
        idx = body_index(
            records,
            lambda r: r.get("type") == "state" and r.get("screen") == "boot",
        )
        records[idx]["phase"] = "pop"
        report = evaluate(records)
        self.assert_check_fails(report, "first_state_boot", "pop")
        self.assert_check_fails(report, "state_screens_all", "boot")

    def test_source_must_be_port(self):
        records = make_p20_records()
        records[0]["source"] = "synthetic"
        report = evaluate(records)
        self.assert_check_fails(report, "source_port", "synthetic")

    def test_summary_must_be_ok(self):
        for result in ("quit", "error", "timeout"):
            with self.subTest(result=result):
                records = make_p20_records()
                records[-1]["result"] = result
                report = evaluate(records)
                self.assert_check_fails(report, "summary_ok", result)

    def test_each_missing_cue_type_fails(self):
        for cue in a31.REQUIRED_CUES:
            with self.subTest(cue=cue):
                records = make_p20_records()
                records = [r for r in records if r["type"] != cue]
                if cue == "save":
                    # Removing save records also removes the load pair.
                    pass
                report = evaluate(records)
                self.assert_check_fails(report, "cues_all", cue)
                self.assertIn(cue, report["cues_missing"])

    def test_save_load_digest_mismatch_fails_roundtrip(self):
        records = make_p20_records()
        idx = body_index(
            records,
            lambda r: r.get("type") == "save" and r.get("action") == "load",
        )
        records[idx]["sha256"] = "c" * 64
        report = evaluate(records)
        self.assert_check_fails(report, "save_load_roundtrip", "sha256")
        self.assertEqual(report["save_load_pairs"], [])
        self.assertEqual(len(report["unmatched_loads"]), 1)

    def test_save_load_size_mismatch_fails_roundtrip(self):
        records = make_p20_records()
        idx = body_index(
            records,
            lambda r: r.get("type") == "save" and r.get("action") == "load",
        )
        records[idx]["size"] = 1025
        report = evaluate(records)
        self.assert_check_fails(report, "save_load_roundtrip")
        self.assertEqual(report["save_load_pairs"], [])

    def test_save_load_slot_mismatch_fails_roundtrip(self):
        records = make_p20_records()
        idx = body_index(
            records,
            lambda r: r.get("type") == "save" and r.get("action") == "load",
        )
        records[idx]["slot"] = "1"
        report = evaluate(records)
        self.assert_check_fails(report, "save_load_roundtrip")
        self.assertEqual(report["save_load_pairs"], [])

    def test_load_before_save_fails_roundtrip(self):
        records = make_p20_records()
        save_idx = body_index(
            records,
            lambda r: r.get("type") == "save" and r.get("action") == "save",
        )
        load_idx = body_index(
            records,
            lambda r: r.get("type") == "save" and r.get("action") == "load",
        )
        save_tick = records[save_idx]["tick"]
        load_tick = records[load_idx]["tick"]
        records[save_idx], records[load_idx] = records[load_idx], records[save_idx]
        records[save_idx]["tick"] = save_tick
        records[load_idx]["tick"] = load_tick
        report = evaluate(records)
        self.assertTrue(find_check(report, "schema")["ok"], report)
        self.assert_check_fails(report, "save_load_roundtrip")
        self.assertEqual(report["save_load_pairs"], [])

    def test_failed_load_result_fails_roundtrip(self):
        records = make_p20_records()
        idx = body_index(
            records,
            lambda r: r.get("type") == "save" and r.get("action") == "load",
        )
        records[idx]["result"] = "corrupt"
        report = evaluate(records)
        self.assert_check_fails(report, "save_load_roundtrip", "no successful")
        self.assertEqual(report["load_records_ok"], 0)

    def test_save_without_digest_fails_roundtrip(self):
        records = make_p20_records()
        idx = body_index(
            records,
            lambda r: r.get("type") == "save" and r.get("action") == "save",
        )
        del records[idx]["sha256"]
        report = evaluate(records)
        self.assert_check_fails(report, "save_load_roundtrip", "no successful save")
        self.assertEqual(report["save_records_ok"], 0)

    def test_invalid_schema_traces_fail_cleanly(self):
        valid = canonical_bytes(make_p20_records())
        cases = {
            "empty": b"",
            "truncated": valid[: len(valid) // 2],
            "crlf": valid.replace(b"\n", b"\r\n"),
            "blank_line": valid + b"\n",
            "invalid_utf8": b"\xff\xfe\n",
            "not_object": b"[1,2,3]\n",
        }
        for name, data in cases.items():
            with self.subTest(case=name):
                report = a31.evaluate_trace_bytes(data, label=f"unit/{name}")
                self.assertFalse(report["pass"])
                check = find_check(report, "schema")
                self.assertFalse(check["ok"])
                self.assertTrue(check.get("detail"))

    def test_schema_valid_but_missing_summary_or_bad_phase_fails_schema(self):
        records = make_p20_records()
        no_summary = records[:-1]
        report = a31.evaluate_trace_bytes(
            canonical_bytes(no_summary), label="unit/no_summary.jsonl"
        )
        self.assertFalse(report["pass"])
        self.assertFalse(find_check(report, "schema")["ok"])

        records = make_p20_records()
        idx = body_index(
            records,
            lambda r: r.get("type") == "state" and r.get("screen") == "menu",
        )
        records[idx]["phase"] = "bogus"
        report = a31.evaluate_trace_bytes(
            canonical_bytes(records), label="unit/bad_phase.jsonl"
        )
        self.assertFalse(report["pass"])
        self.assertFalse(find_check(report, "schema")["ok"])

    def test_evaluate_trace_file_missing_raises_tool_error(self):
        with self.assertRaises(a31.ToolError):
            a31.evaluate_trace_file(Path("Z:/definitely/not/here/trace.jsonl"))


class GoldenBaselineTests(unittest.TestCase, TempDirMixin):
    def test_golden_roundtrip_and_regressions(self):
        records = make_p20_records()
        report = evaluate(records)
        golden = a31.golden_from_report(report)
        self.assertEqual(golden["schema"], a31.GOLDEN_SCHEMA)
        comparison = a31.compare_golden(report, golden)
        self.assertTrue(comparison["pass"], comparison["checks"])

        # Trace content change (same profile) is a regression.
        changed = copy.deepcopy(records)
        idx = body_index(
            changed,
            lambda r: r.get("type") == "ui" and r.get("widget") == "text_speed",
        )
        changed[idx]["value"] = "slow"
        changed_report = evaluate(changed)
        self.assertTrue(changed_report["pass"])
        diff = a31.compare_golden(changed_report, golden)
        self.assertFalse(diff["pass"])
        self.assertFalse(find_check(diff, "trace_sha256")["ok"])
        self.assertTrue(find_check(diff, "screens_entered")["ok"])

        # Cue count regression is reported with the affected cue.
        fewer = [
            r
            for r in records
            if not (r.get("type") == "event" and r.get("name") == "search.started")
        ]
        fewer_report = evaluate(fewer)
        self.assertTrue(fewer_report["pass"])
        diff = a31.compare_golden(fewer_report, golden)
        self.assertFalse(diff["pass"])
        check = find_check(diff, "cues_present")
        self.assertFalse(check["ok"])
        self.assertIn("event", check["detail"])
        self.assertFalse(find_check(diff, "record_counts")["ok"])

    def test_compare_reports_each_changed_aspect(self):
        report = evaluate(make_p20_records())
        golden = a31.golden_from_report(report)

        tampered = copy.deepcopy(report)
        tampered["bytes"] += 1
        tampered["record_count"] += 1
        tampered["record_counts"]["ui"] = 0
        tampered["screens_entered"] = ["boot", "title"]
        tampered["cues_present"]["video"] = 0
        tampered["save_load_pairs"] = []
        diff = a31.compare_golden(tampered, golden)
        failed = {c["id"] for c in diff["checks"] if not c["ok"]}
        self.assertFalse(diff["pass"])
        self.assertEqual(
            failed,
            {
                "trace_bytes",
                "record_count",
                "record_counts",
                "screens_entered",
                "cues_present",
                "save_load_pairs",
            },
        )

    def test_invalid_golden_schema_fails(self):
        report = evaluate(make_p20_records())
        for bad in (
            None,
            [],
            {},
            {"schema": "wrong-schema", "trace": {"sha256": "x", "bytes": 0, "record_counts": {}}},
        ):
            with self.subTest(golden=bad):
                diff = a31.compare_golden(report, bad)
                self.assertFalse(diff["pass"])
                self.assertFalse(find_check(diff, "golden_schema")["ok"])
        # A current failing trace also fails the comparison.
        failing = evaluate(
            [r for r in make_p20_records() if r.get("type") != "audio"]
        )
        diff = a31.compare_golden(failing, a31.golden_from_report(report))
        self.assertFalse(find_check(diff, "current_trace_pass")["ok"])

    def test_cli_golden_and_check_golden(self):
        tmp = self.make_temp_dir()
        trace = tmp / "trace.jsonl"
        trace.write_bytes(canonical_bytes(make_p20_records()))
        golden_path = tmp / "golden.json"
        out_path = tmp / "report.json"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(
                a31.main(
                    ["golden", "--trace", str(trace), "--out", str(golden_path), "--json"]
                ),
                0,
            )
        self.assertTrue(golden_path.is_file())
        self.assertNotIn(b"\r", golden_path.read_bytes())

        with contextlib.redirect_stdout(io.StringIO()):
            code = a31.main(
                [
                    "check-golden",
                    "--trace",
                    str(trace),
                    "--golden",
                    str(golden_path),
                    "--out",
                    str(out_path),
                ]
            )
        self.assertEqual(code, 0)
        payload = json.loads(out_path.read_text(encoding="utf-8"))
        self.assertTrue(payload["pass"])
        self.assertEqual(payload["schema"], a31.GOLDEN_CHECK_SCHEMA)

        # A trace that fails the acceptance profile is refused as a golden.
        failing = tmp / "failing.jsonl"
        failing.write_bytes(
            canonical_bytes(
                [r for r in make_p20_records() if r.get("type") != "audio"]
            )
        )
        refused = tmp / "refused.json"
        stderr = io.StringIO()
        stdout = io.StringIO()
        with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(stdout):
            code = a31.main(
                ["golden", "--trace", str(failing), "--out", str(refused), "--json"]
            )
        self.assertEqual(code, 1)
        self.assertFalse(refused.exists())
        self.assertIn("refusing to record golden", stderr.getvalue())

        # Tampered trace fails check-golden with exit 1.
        tampered = make_p20_records()
        idx = body_index(
            tampered,
            lambda r: r.get("type") == "ui" and r.get("widget") == "text_speed",
        )
        tampered[idx]["value"] = "slow"
        tampered_path = tmp / "tampered.jsonl"
        tampered_path.write_bytes(canonical_bytes(tampered))
        with contextlib.redirect_stdout(io.StringIO()):
            code = a31.main(
                [
                    "check-golden",
                    "--trace",
                    str(tampered_path),
                    "--golden",
                    str(golden_path),
                ]
            )
        self.assertEqual(code, 1)


FAKE_RUNNER = r'''
import pathlib
import sys

out = pathlib.Path(sys.argv[1])
mode = sys.argv[2]
src = pathlib.Path(sys.argv[3])
marker = pathlib.Path(sys.argv[4])
out.mkdir(parents=True, exist_ok=True)
data = src.read_bytes()

if mode == "copy":
    (out / "trace.jsonl").write_bytes(data)
elif mode == "nested":
    (out / "sub").mkdir(parents=True, exist_ok=True)
    (out / "sub" / "trace.jsonl").write_bytes(data)
elif mode == "nondeterministic":
    count = int(marker.read_text()) if marker.exists() else 0
    marker.write_text(str(count + 1))
    # Change the header description whitespace? Keep JSON canonical by
    # changing a harmless six-digit value in the description string.
    token = json.loads(data.split(b"\n", 1)[0].decode("utf-8"))
    if "description" not in token:
        token["description"] = "fake-runner run 0"
    token["description"] = "fake-runner run " + str(count + 1)
    first = json.dumps(token, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    rest = data.split(b"\n", 1)[1]
    (out / "trace.jsonl").write_bytes(first.encode("utf-8") + b"\n" + rest)
elif mode == "none":
    pass
elif mode == "exit1":
    (out / "trace.jsonl").write_bytes(data)
    sys.exit(1)
elif mode == "partial":
    lines = data.splitlines(keepends=True)
    kept = [line for line in lines if b'"screen":"result"' not in line]
    (out / "trace.jsonl").write_bytes(b"".join(kept))
else:
    sys.exit(3)
'''.replace("import pathlib", "import json\nimport pathlib", 1)


class RunnerTests(unittest.TestCase, TempDirMixin):
    def setUp(self):
        self.tmp = self.make_temp_dir("p20a31run")
        self.trace_src = self.tmp / "source_trace.jsonl"
        self.trace_src.write_bytes(canonical_bytes(make_p20_records()))
        self.runner = self.tmp / "fake_runner.py"
        self.runner.write_text(FAKE_RUNNER, encoding="utf-8")
        self.marker = self.tmp / "marker.txt"

    def runner_cmd(self, mode):
        return [
            sys.executable,
            str(self.runner),
            "{out}",
            mode,
            str(self.trace_src),
            str(self.marker),
        ]

    def test_run_copy_mode_passes_and_is_deterministic(self):
        save_dir = self.tmp / "traces"
        report = a31.run_runner(
            self.runner_cmd("copy"), runs=2, timeout=30, save_traces_dir=save_dir
        )
        self.assertTrue(report["pass"], report["checks"])
        self.assertEqual(report["schema"], a31.RUN_SCHEMA)
        self.assertTrue(report["determinism"]["identical"])
        self.assertTrue(all(c["ok"] for c in report["checks"]))
        self.assertEqual(len(report["determinism"]["sha256"]), 2)
        self.assertEqual(
            report["baseline"]["schema"], a31.GOLDEN_SCHEMA
        )
        self.assertEqual(
            sorted(p.name for p in save_dir.iterdir()),
            ["trace.run1.jsonl", "trace.run2.jsonl"],
        )
        self.assertNotIn(str(self.tmp), a31._dumps_json(report))

    def test_run_discovers_nested_trace(self):
        report = a31.run_runner(self.runner_cmd("nested"), runs=2, timeout=30)
        self.assertTrue(report["pass"], report["checks"])
        self.assertEqual(report["runs"][0]["trace_rel"], "sub/trace.jsonl")

    def test_run_detects_nondeterministic_traces(self):
        report = a31.run_runner(
            self.runner_cmd("nondeterministic"), runs=2, timeout=30
        )
        self.assertFalse(report["pass"])
        self.assertFalse(report["determinism"]["identical"])
        check = find_check(report, "determinism")
        self.assertFalse(check["ok"])
        self.assertIn("differ", check["detail"])
        # Each run still satisfies the p20 acceptance profile.
        self.assertTrue(check_ok(report, "acceptance_all_runs"))

    def test_run_missing_output_fails(self):
        report = a31.run_runner(self.runner_cmd("none"), runs=2, timeout=30)
        self.assertFalse(report["pass"])
        self.assertFalse(report["determinism"]["all_found"])
        self.assertFalse(find_check(report, "runs_completed")["ok"])
        self.assertIsNone(report["runs"][0]["trace_sha256"])
        self.assertIsNone(report["runs"][0]["report"])

    def test_run_nonzero_exit_fails_even_with_valid_trace(self):
        report = a31.run_runner(self.runner_cmd("exit1"), runs=2, timeout=30)
        self.assertFalse(report["pass"])
        self.assertFalse(find_check(report, "runs_completed")["ok"])
        self.assertEqual(report["runs"][0]["exit_code"], 1)
        self.assertTrue(report["runs"][0]["report"]["pass"])

    def test_run_partial_trace_reports_missing_screen(self):
        report = a31.run_runner(self.runner_cmd("partial"), runs=2, timeout=30)
        self.assertFalse(report["pass"])
        self.assertTrue(report["determinism"]["identical"])
        run_report = report["runs"][0]["report"]
        self.assertFalse(run_report["pass"])
        self.assertIn("result", run_report["screens_missing"])
        self.assertFalse(find_check(report, "acceptance_all_runs")["ok"])

    def test_single_run_cannot_prove_determinism(self):
        report = a31.run_runner(self.runner_cmd("copy"), runs=1, timeout=30)
        self.assertFalse(report["pass"])
        check = find_check(report, "determinism")
        self.assertFalse(check["ok"])
        self.assertIn("2 runs", check["detail"])

    def test_run_with_golden_detects_regression(self):
        golden_report = a31.run_runner(
            self.runner_cmd("copy"), runs=2, timeout=30
        )
        golden = golden_report["baseline"]
        ok = a31.run_runner(
            self.runner_cmd("copy"), runs=2, timeout=30, golden=golden
        )
        self.assertTrue(ok["pass"], ok["checks"])

        changed = make_p20_records()
        idx = body_index(
            changed,
            lambda r: r.get("type") == "ui" and r.get("widget") == "text_speed",
        )
        changed[idx]["value"] = "slow"
        self.trace_src.write_bytes(canonical_bytes(changed))
        regressed = a31.run_runner(
            self.runner_cmd("copy"), runs=2, timeout=30, golden=golden
        )
        self.assertFalse(regressed["pass"])
        self.assertFalse(regressed["golden_check"]["pass"])
        self.assertFalse(find_check(regressed, "golden")["ok"])
        self.assertFalse(
            find_check(regressed["golden_check"], "trace_sha256")["ok"]
        )

    def test_parse_command_forms(self):
        self.assertEqual(
            a31.parse_command('["exe", "--flag", "{out}"]'),
            ["exe", "--flag", "{out}"],
        )
        tokens = a31.parse_command('"C:\\Program Files\\x\\app.exe" --out "{out}"')
        self.assertEqual(tokens[0], "C:\\Program Files\\x\\app.exe")
        self.assertEqual(tokens[1:], ["--out", "{out}"])
        for bad in ("", "   ", "[]", "[1, 2]", '["a",]'):
            with self.subTest(spec=bad):
                with self.assertRaises(a31.ToolError):
                    a31.parse_command(bad)

    def test_cli_run_records_golden_and_reports(self):
        report_path = self.tmp / "run_report.json"
        golden_path = self.tmp / "run_golden.json"
        cmd = json.dumps(self.runner_cmd("copy"))
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = a31.main(
                [
                    "run",
                    "--runner-cmd",
                    cmd,
                    "--runs",
                    "2",
                    "--timeout",
                    "30",
                    "--out",
                    str(report_path),
                    "--record-golden",
                    str(golden_path),
                ]
            )
        self.assertEqual(code, 0, stdout.getvalue())
        self.assertIn("PASS", stdout.getvalue())
        payload = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertTrue(payload["pass"])
        self.assertTrue(golden_path.is_file())
        self.assertNotIn(b"\r", report_path.read_bytes())

    def test_cli_usage_errors_return_exit_2(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code = a31.main(
                ["check", "--trace", str(self.tmp / "missing.jsonl")]
            )
        self.assertEqual(code, 2)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
            io.StringIO()
        ):
            self.assertEqual(
                a31.main(["check-golden", "--trace", str(self.trace_src), "--golden", str(self.tmp / "nope.json")]),
                2,
            )
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
            io.StringIO()
        ):
            self.assertEqual(
                a31.main(
                    [
                        "run",
                        "--runner-cmd",
                        json.dumps(self.runner_cmd("copy")),
                        "--runs",
                        "0",
                    ]
                ),
                2,
            )


def check_ok(report, check_id):
    return find_check(report, check_id)["ok"]


class RealHarnessIntegrationTests(unittest.TestCase):
    """Optional live check against a built boot harness CLI (skipped by default).

    Enable with DG_P20_RUN_ACCEPTANCE_LIVE=1 after building the host tree.
    This proves the tool's determinism path on a real host trace while
    documenting that the pre-playthrough boot harness alone does not satisfy
    the p20 full-playthrough profile.
    """

    def setUp(self):
        if os.environ.get("DG_P20_RUN_ACCEPTANCE_LIVE") != "1":
            self.skipTest("set DG_P20_RUN_ACCEPTANCE_LIVE=1 to run the live harness check")
        candidates = [
            os.environ.get("DG_BOOT_HARNESS_CLI", ""),
            str(REPO_ROOT / "build" / "bin" / "dg_boot_harness_cli.exe"),
            str(REPO_ROOT / "build" / "bin" / "dg_boot_harness_cli"),
            str(REPO_ROOT / "build-host" / "bin" / "dg_boot_harness_cli"),
            str(REPO_ROOT.parent / "build" / "bin" / "dg_boot_harness_cli.exe"),
            str(REPO_ROOT.parent / "build" / "bin" / "dg_boot_harness_cli"),
        ]
        self.binary = next((c for c in candidates if c and Path(c).is_file()), None)
        if not self.binary:
            self.skipTest("dg_boot_harness_cli binary not built")

    def test_boot_harness_replay_is_deterministic_but_not_full_p20(self):
        cmd = [
            self.binary,
            "--repo-root",
            "{repo}",
            "--scenario",
            "replay_boot_flow",
            "--fresh",
            "--persistence-boot-save",
            "--output-dir",
            "{out}",
        ]
        report = a31.run_runner(cmd, runs=2, timeout=240)
        self.assertTrue(report["determinism"]["identical"], report["checks"])
        self.assertTrue(check_ok(report, "runs_completed"))
        self.assertTrue(check_ok(report, "determinism"))
        first = report["runs"][0]["report"]
        self.assertIsNotNone(first)
        self.assertFalse(first["pass"], "boot harness alone must not pass p20 profile")
        self.assertFalse(check_ok(report, "acceptance_all_runs"))
        for screen in ("menu", "bar_round", "search", "result", "save", "load"):
            self.assertIn(screen, first["screens_missing"])
        self.assertIn("audio", first["cues_missing"])
        self.assertTrue(check_ok(first, "schema"))
        self.assertTrue(check_ok(first, "canonical_bytes"))


if __name__ == "__main__":
    unittest.main()
