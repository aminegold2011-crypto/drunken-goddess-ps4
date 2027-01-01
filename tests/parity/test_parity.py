#!/usr/bin/env python3
"""Unit and integration tests for the p14 golden trace parity harness.

Run from the repository root::

    python -m unittest discover -s tests/parity -p "test_*.py" -v

Standard library only (no pytest).  Tests never require original game files;
the synthetic corpus is the committed, clearly labelled unit-vector seed.
The host-runtime adapter test runs only when a built ``dg_runtime`` binary is
present and is skipped otherwise.
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.parity import diff as parity_diff  # noqa: E402
from tools.parity import goldens as parity_goldens  # noqa: E402
from tools.parity import runner as parity_runner  # noqa: E402
from tools.parity import run_parity  # noqa: E402
from tools.parity import schema as parity_schema  # noqa: E402

CORPUS_DIR = REPO_ROOT / "tools" / "parity" / "goldens"
MANIFEST_PATH = CORPUS_DIR / "manifest.json"
SETTINGS_GOLDEN = CORPUS_DIR / "synthetic" / "synthetic.settings.jsonl"
SETTINGS_REPLAY = CORPUS_DIR / "replays" / "synthetic.settings.replay.json"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def base_records() -> list:
    """A small valid synthetic trace used as a diff/schema test fixture."""
    return [
        {
            "type": "header",
            "schema": parity_schema.TRACE_SCHEMA,
            "scenario": "unit_fixture",
            "source": "synthetic",
            "provenance": "synthetic-unit-test",
            "screens": ["boot", "title"],
            "tick_rate": 60,
        },
        {"type": "state", "tick": 0, "screen": "boot", "phase": "enter", "raw": "boot_checks"},
        {
            "type": "event",
            "tick": 1,
            "name": "unit.event",
            "data": {"value": 1.0, "note": "alpha", "count": 1000000000},
        },
        {"type": "input", "tick": 1, "device": "keyboard", "key": "Enter", "state": "press"},
        {"type": "ui", "tick": 2, "screen": "title", "widget": "Widget", "visible": True, "value": 0.5},
        {
            "type": "summary",
            "tick": 3,
            "result": "ok",
            "final_screen": "title",
            "counters": {"ticks": 4},
        },
    ]


def call_cli(args: list) -> tuple:
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = run_parity.main([str(a) for a in args])
    return rc, out.getvalue(), err.getvalue()


def copy_corpus(dst: Path) -> Path:
    """Copy the synthetic gate corpus into ``dst``.

    The committed manifest also indexes reference-only original captures
    (``source=original``, ``gate=false``).  Gate-mechanics unit tests operate
    on the replayable synthetic subset so they do not depend on the presence
    or absence of the original reference corpus.
    """
    shutil.copytree(CORPUS_DIR, dst)
    manifest_path = dst / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["entries"] = [
        e for e in manifest["entries"] if e.get("source") == "synthetic"
    ]
    manifest_path.write_bytes(
        parity_goldens.canonical_manifest_text(manifest).encode("utf-8")
    )
    return manifest_path


def trace_text(records: list) -> str:
    return parity_schema.canonical_trace_text(records)


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------


class SchemaTests(unittest.TestCase):
    def test_base_records_validate(self) -> None:
        self.assertEqual(parity_schema.validate_trace(base_records()), [])

    def test_goldens_are_canonical_jsonl(self) -> None:
        manifest = parity_goldens.load_manifest(MANIFEST_PATH)
        self.assertEqual(manifest["schema"], "dg-parity-golden-index")
        self.assertEqual(manifest["version"], 1)
        sources: dict = {}
        for entry in manifest["entries"]:
            sources[entry["source"]] = sources.get(entry["source"], 0) + 1
            path = CORPUS_DIR / entry["path"]
            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.endswith("\n"))
            self.assertNotIn("\r", text)
            records = parity_schema.parse_trace_text(text, origin=str(path))
            self.assertEqual(len(records), entry["records"])
            self.assertEqual(records[0]["type"], "header")
            self.assertEqual(records[0]["source"], entry["source"])
            if entry["source"] == "synthetic":
                self.assertTrue(records[0]["provenance"].startswith("synthetic"))
            elif entry["source"] == "original":
                self.assertEqual(
                    records[0]["original_exe_sha256"],
                    parity_schema.SHIPPING_EXE_SHA256,
                )
            self.assertEqual(records[-1]["type"], "summary")
            for line, record in zip(text.splitlines(), records):
                # Canonical encoding: sorted keys, compact, round-trips exactly.
                self.assertEqual(line, parity_schema.dumps_record(record))
                self.assertEqual(list(record.keys()), sorted(record.keys()))
        self.assertEqual(sources.get("synthetic"), 6)
        self.assertGreaterEqual(sources.get("original", 0), 3)

    def test_parse_rejects_crlf_missing_newline_blank_line(self) -> None:
        good = trace_text(base_records())
        for bad, needle in (
            (good.replace("\n", "\r\n"), "CR characters"),
            (good.rstrip("\n"), "must end with a newline"),
            (good.replace("\n", "\n\n", 1), "blank line"),
            ("", "empty trace"),
        ):
            with self.subTest(needle=needle):
                with self.assertRaises(parity_schema.TraceError) as ctx:
                    parity_schema.parse_trace_text(bad)
                self.assertIn(needle, str(ctx.exception))

    def test_parse_rejects_duplicate_keys_and_non_finite_numbers(self) -> None:
        header = parity_schema.dumps_record(base_records()[0])
        dup = (
            '{"type":"event","type":"event","tick":1,"name":"unit.event"}\n'
        )
        with self.assertRaises(parity_schema.TraceError) as ctx:
            parity_schema.parse_trace_text(header + "\n" + dup + header + "\n")
        self.assertIn("duplicate JSON object key", str(ctx.exception))
        for literal in ("NaN", "Infinity", "-Infinity"):
            line = (
                '{"type":"score","tick":1,"target":"score","value":%s}\n' % literal
            )
            text = header + "\n" + line + header + "\n"
            with self.subTest(literal=literal):
                with self.assertRaises(parity_schema.TraceError) as ctx:
                    parity_schema.parse_trace_text(text)
                self.assertIn("non-finite", str(ctx.exception))

    def test_validate_rejects_unknown_and_missing_fields(self) -> None:
        records = base_records()
        records[2]["unexpected"] = 1
        errors = parity_schema.validate_trace(records)
        self.assertTrue(any("unknown field 'unexpected'" in e for e in errors))
        records = base_records()
        del records[2]["name"]
        errors = parity_schema.validate_trace(records)
        self.assertTrue(any("missing required field 'name'" in e for e in errors))

    def test_validate_rejects_tick_order_and_summary_position(self) -> None:
        records = base_records()
        records[3]["tick"] = 0  # input at tick 0 after event at tick 1
        errors = parity_schema.validate_trace(records)
        self.assertTrue(any("lower than previous tick" in e for e in errors))

        records = base_records()
        summary = records.pop()
        records.insert(2, summary)
        errors = parity_schema.validate_trace(records)
        self.assertTrue(any("summary must be the last record" in e for e in errors))
        self.assertTrue(any("last record must be type 'summary'" in e for e in errors))

        records = base_records()
        records.insert(1, copy.deepcopy(records[0]))
        errors = parity_schema.validate_trace(records)
        self.assertTrue(any("header is only allowed as the first record" in e for e in errors))

    def test_validate_rejects_screen_not_in_header(self) -> None:
        records = base_records()
        records[-1]["final_screen"] = "menu"
        errors = parity_schema.validate_trace(records)
        self.assertTrue(any("not listed in header.screens" in e for e in errors))

    def test_validate_rejects_bad_enums_and_types(self) -> None:
        records = base_records()
        records[2]["name"] = "bad name!"
        self.assertTrue(
            any("field 'name'" in e for e in parity_schema.validate_trace(records))
        )
        records = base_records()
        records[1]["phase"] = "bogus"
        self.assertTrue(
            any("field 'phase'" in e for e in parity_schema.validate_trace(records))
        )
        records = base_records()
        records[-1]["result"] = "maybe"
        self.assertTrue(
            any("field 'result'" in e for e in parity_schema.validate_trace(records))
        )
        records = base_records()
        records[2]["data"]["bad key!"] = 1
        self.assertTrue(
            any("invalid key" in e for e in parity_schema.validate_trace(records))
        )
        records = base_records()
        records[1]["screen"] = "not_a_screen"
        self.assertTrue(
            any("field 'screen'" in e for e in parity_schema.validate_trace(records))
        )

    def test_original_source_requires_shipping_exe_hash(self) -> None:
        records = base_records()
        records[0]["source"] = "original"
        errors = parity_schema.validate_trace(records)
        self.assertTrue(any("original_exe_sha256" in e for e in errors))

        records[0]["original_exe_sha256"] = "0" * 64
        errors = parity_schema.validate_trace(records)
        self.assertTrue(any("must equal the shipping exe hash" in e for e in errors))

        records[0]["original_exe_sha256"] = parity_schema.SHIPPING_EXE_SHA256
        self.assertEqual(parity_schema.validate_trace(records), [])

        records[0]["original_exe_sha256"] = parity_schema.SHIPPING_EXE_SHA256.upper()
        self.assertTrue(parity_schema.validate_trace(records))

    def test_original_trace_requires_nonempty_provenance(self) -> None:
        records = base_records()
        records[0]["provenance"] = "   "
        self.assertTrue(
            any("provenance" in e for e in parity_schema.validate_trace(records))
        )

    def test_write_trace_file_roundtrip(self) -> None:
        records = base_records()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "unit.jsonl"
            digest = parity_schema.write_trace_file(path, records)
            expected = hashlib.sha256(trace_text(records).encode("utf-8")).hexdigest()
            self.assertEqual(digest, expected)
            self.assertEqual(parity_schema.trace_sha256(records), expected)
            self.assertEqual(parity_schema.parse_trace_file(path), records)
            bad = base_records()
            bad[1]["tick"] = -1
            with self.assertRaises(parity_schema.TraceError):
                parity_schema.write_trace_file(Path(tmp) / "bad.jsonl", bad)

    def test_describe_schema_constants(self) -> None:
        described = parity_schema.describe_schema()
        self.assertEqual(described["schema"], "dg-parity-trace-v1")
        self.assertEqual(
            set(described["required_coverage_screens"]),
            {"boot", "title", "menu", "bar_round", "search", "result", "save", "load", "settings"},
        )
        self.assertEqual(described["shipping_exe_sha256"], parity_schema.SHIPPING_EXE_SHA256)


# ---------------------------------------------------------------------------
# Diff
# ---------------------------------------------------------------------------


class DiffTests(unittest.TestCase):
    def test_identical_passes_exact(self) -> None:
        report = parity_diff.diff_traces(base_records(), base_records())
        self.assertTrue(report["pass"])
        self.assertEqual(report["schema"], "dg-parity-diff-v1")
        self.assertEqual(report["mismatches"], [])
        self.assertEqual(report["policy"]["profile"], "exact")
        # state, event, input, ui + summary are body records compared 1:1.
        self.assertEqual(report["counts"]["compared_record_pairs"], 5)
        self.assertEqual(report["counts"]["mismatches"], 0)
        self.assertEqual(report["max_float_delta"], 0.0)

    def test_header_provenance_ignored_normative_fields_compared(self) -> None:
        golden = base_records()
        actual = base_records()
        actual[0].update(
            {
                "source": "port",
                "provenance": "port replay",
                "session": "session-xyz",
                "description": "different description",
                "evidence": "different evidence",
                "capture_tool": "other-tool",
            }
        )
        report = parity_diff.diff_traces(golden, actual)
        self.assertTrue(report["pass"], report["mismatches"])

        for field, value in (
            ("scenario", "other_scenario"),
            ("tick_rate", 30),
            ("screens", ["title", "boot"]),
        ):
            actual = base_records()
            actual[0][field] = value
            report = parity_diff.diff_traces(golden, actual)
            self.assertFalse(report["pass"])
            paths = [m["path"] for m in report["mismatches"]]
            self.assertIn(f"header.{field}", paths)
            self.assertTrue(all(m["kind"] == "header_mismatch" for m in report["mismatches"]))

    def test_exact_profile_rejects_float_drift(self) -> None:
        golden = base_records()
        actual = base_records()
        actual[4]["value"] = 0.5 + 1e-9
        report = parity_diff.diff_traces(golden, actual)
        self.assertFalse(report["pass"])
        mismatch = report["mismatches"][0]
        self.assertEqual(mismatch["path"], "ui.value")
        self.assertEqual(mismatch["kind"], "value_mismatch")
        self.assertEqual(mismatch["record_index"], 4)
        self.assertEqual(mismatch["tick"], 2)

    def test_numeric_profile_accepts_and_rejects(self) -> None:
        golden = base_records()
        within = base_records()
        within[4]["value"] = 0.5 + 5e-7
        report = parity_diff.diff_traces(golden, within, parity_diff.make_policy("numeric"))
        self.assertTrue(report["pass"])

        beyond = base_records()
        beyond[4]["value"] = 0.5 + 4e-6
        report = parity_diff.diff_traces(golden, beyond, parity_diff.make_policy("numeric"))
        self.assertFalse(report["pass"])
        mismatch = report["mismatches"][0]
        self.assertEqual(mismatch["kind"], "numeric_mismatch")
        self.assertIn("abs_delta", mismatch)
        self.assertIn("allowed_delta", mismatch)
        self.assertGreater(mismatch["abs_delta"], mismatch["allowed_delta"])

    def test_tolerance_formula_is_inclusive_and_scale_symmetric(self) -> None:
        # abs(a-b) <= float_abs + float_rel * max(|a|,|b|)
        golden = base_records()
        golden[4]["value"] = 1.0
        actual = base_records()
        actual[4]["value"] = 1.5
        policy = parity_diff.make_policy("exact", float_abs=0.5, float_rel=0.0)
        self.assertTrue(parity_diff.diff_traces(golden, actual, policy)["pass"])
        actual[4]["value"] = 1.5000001
        self.assertFalse(parity_diff.diff_traces(golden, actual, policy)["pass"])

        golden[4]["value"] = 100.0
        policy = parity_diff.make_policy("exact", float_abs=0.0, float_rel=1e-3)
        actual[4]["value"] = 100.1  # allowed = 0.001 * max(100.0, 100.1) = 0.1001
        self.assertTrue(parity_diff.diff_traces(golden, actual, policy)["pass"])
        actual[4]["value"] = 100.2
        self.assertFalse(parity_diff.diff_traces(golden, actual, policy)["pass"])

        # Negative values use magnitudes identically.
        golden[4]["value"] = -100.0
        actual[4]["value"] = -100.1
        self.assertTrue(parity_diff.diff_traces(golden, actual, policy)["pass"])
        actual[4]["value"] = -100.2
        self.assertFalse(parity_diff.diff_traces(golden, actual, policy)["pass"])

    def test_integers_are_exact_even_with_tolerance(self) -> None:
        golden = base_records()
        actual = base_records()
        actual[2]["data"]["count"] = 1000000001
        # Even a large relative tolerance must not excuse an integer drift.
        policy = parity_diff.make_policy("exact", float_abs=1.0, float_rel=1e-3)
        report = parity_diff.diff_traces(golden, actual, policy)
        self.assertFalse(report["pass"])
        self.assertEqual(report["mismatches"][0]["path"], "event.data.count")
        self.assertEqual(report["mismatches"][0]["kind"], "value_mismatch")
        self.assertEqual(report["mismatches"][0]["rule"], "integer equality (exact)")

        # Mixed int/float is a numeric (float) comparison under the tolerance rule.
        golden = base_records()
        actual = base_records()
        golden[4]["value"] = 1000000000
        actual[4]["value"] = 1000000001.0
        report = parity_diff.diff_traces(
            golden, actual, parity_diff.make_policy("numeric")
        )
        self.assertTrue(report["pass"])
        report = parity_diff.diff_traces(golden, actual)
        self.assertFalse(report["pass"])

    def test_ignore_fields_and_record_types(self) -> None:
        golden = base_records()
        actual = base_records()
        actual[2]["data"]["note"] = "beta"
        actual[4]["widget"] = "OtherWidget"
        report = parity_diff.diff_traces(golden, actual)
        self.assertEqual(
            sorted(m["path"] for m in report["mismatches"]),
            ["event.data.note", "ui.widget"],
        )
        report = parity_diff.diff_traces(
            golden,
            actual,
            parity_diff.make_policy("exact", ignore_fields=["event.data.note"]),
        )
        self.assertFalse(report["pass"])
        self.assertEqual([m["path"] for m in report["mismatches"]], ["ui.widget"])

        report = parity_diff.diff_traces(
            golden,
            actual,
            parity_diff.make_policy(
                "exact", ignore_fields=["event.data.note", "ui.widget"]
            ),
        )
        self.assertTrue(report["pass"])
        self.assertEqual(report["policy"]["ignore_fields"], ["event.data.note", "ui.widget"])

        # Ignoring a parent path ignores the whole subtree.
        actual = base_records()
        actual[2]["data"]["note"] = "gamma"
        report = parity_diff.diff_traces(
            golden,
            actual,
            parity_diff.make_policy("exact", ignore_fields=["event.data"]),
        )
        self.assertTrue(report["pass"])

        # Ignore a whole record type (e.g. host-only screenshot path records).
        actual = base_records()
        actual.insert(4, {
            "type": "screenshot",
            "tick": 2,
            "id": "title",
            "sha256": "a" * 64,
            "width": 1920,
            "height": 1080,
            "path": "shots/title.png",
        })
        report = parity_diff.diff_traces(golden, actual)
        self.assertFalse(report["pass"])
        self.assertTrue(any(m["kind"] == "extra_record" for m in report["mismatches"]))
        report = parity_diff.diff_traces(
            golden,
            actual,
            parity_diff.make_policy("exact", ignore_record_types=["screenshot"]),
        )
        self.assertTrue(report["pass"])
        self.assertEqual(report["counts"]["ignored_records_actual"], 1)
        self.assertEqual(report["counts"]["ignored_records_golden"], 0)

    def test_runtime_profile_ignores_screenshot_path_only(self) -> None:
        golden = base_records()
        golden.insert(4, {
            "type": "screenshot", "tick": 2, "id": "x", "sha256": "b" * 64,
            "width": 640, "height": 360, "path": "shots/golden.png",
        })
        actual = copy.deepcopy(golden)
        actual[4]["path"] = "shots/port.png"
        self.assertFalse(parity_diff.diff_traces(golden, actual)["pass"])
        self.assertTrue(
            parity_diff.diff_traces(golden, actual, parity_diff.PROFILES["runtime"])["pass"]
        )
        # Non-ignored screenshot fields still compare in the runtime profile.
        actual[4]["sha256"] = "c" * 64
        report = parity_diff.diff_traces(golden, actual, parity_diff.PROFILES["runtime"])
        self.assertFalse(report["pass"])
        self.assertEqual(report["mismatches"][0]["path"], "screenshot.sha256")

    def test_policy_validation_errors(self) -> None:
        with self.assertRaises(parity_diff.PolicyError):
            parity_diff.make_policy("no_such_profile")
        with self.assertRaises(parity_diff.PolicyError):
            parity_diff.make_policy("exact", float_abs=-1.0)
        with self.assertRaises(parity_diff.PolicyError):
            parity_diff.make_policy("exact", float_rel=float("nan"))
        with self.assertRaises(parity_diff.PolicyError):
            parity_diff.make_policy("exact", ignore_fields=["tick"])
        with self.assertRaises(parity_diff.PolicyError):
            parity_diff.make_policy("exact", ignore_fields=["type"])
        with self.assertRaises(parity_diff.PolicyError):
            parity_diff.make_policy("exact", ignore_fields=["bad path"])
        with self.assertRaises(parity_diff.PolicyError):
            parity_diff.make_policy("exact", ignore_record_types=["header"])
        with self.assertRaises(parity_diff.PolicyError):
            parity_diff.make_policy("exact", ignore_record_types=["summary"])
        with self.assertRaises(parity_diff.PolicyError):
            parity_diff.policy_from_spec({"profile": "exact", "bogus": 1})
        policy = parity_diff.policy_from_spec(
            {"profile": "runtime", "float_abs": 0.25, "ignore_fields": ["ui.value"]}
        )
        self.assertEqual(policy.float_abs, 0.25)
        self.assertEqual(policy.float_rel, 1e-4)
        self.assertEqual(policy.ignore_fields, ("ui.value",))
        self.assertEqual(policy.ignore_record_types, ())

    def test_missing_and_extra_records(self) -> None:
        golden = base_records()
        actual = base_records()
        del actual[3]  # drop the input record
        report = parity_diff.diff_traces(golden, actual)
        self.assertFalse(report["pass"])
        self.assertEqual(report["counts"]["missing_records"], 1)
        mismatch = report["mismatches"][0]
        self.assertEqual(mismatch["kind"], "missing_record")
        self.assertEqual(mismatch["path"], "input")
        self.assertEqual(mismatch["golden"]["tick"], 1)

        actual = base_records()
        actual.insert(4, {"type": "event", "tick": 2, "name": "extra.event"})
        report = parity_diff.diff_traces(golden, actual)
        self.assertFalse(report["pass"])
        self.assertEqual(report["counts"]["extra_records"], 1)
        self.assertEqual(report["mismatches"][0]["kind"], "extra_record")

        # Missing + extra on the same tick collapse into record-level errors.
        actual = base_records()
        actual[3] = {"type": "ui", "tick": 1, "screen": "title", "widget": "Widget"}
        report = parity_diff.diff_traces(golden, actual)
        self.assertFalse(report["pass"])
        kinds = {m["kind"] for m in report["mismatches"]}
        self.assertIn("extra_record", kinds)

    def test_field_missing_extra_and_type_mismatch(self) -> None:
        golden = base_records()
        actual = base_records()
        actual[2]["data"]["extra"] = 1
        del actual[2]["data"]["note"]
        actual[2]["data"]["count"] = True  # bool vs int (both valid scalars)
        actual[4]["value"] = "0.5"  # string vs number (both valid ui values)
        report = parity_diff.diff_traces(golden, actual)
        self.assertFalse(report["pass"])
        by_kind = {}
        for m in report["mismatches"]:
            by_kind.setdefault(m["kind"], []).append(m["path"])
        self.assertIn("field_missing", by_kind)
        self.assertIn("event.data.note", by_kind["field_missing"])
        self.assertIn("field_extra", by_kind)
        self.assertIn("event.data.extra", by_kind["field_extra"])
        self.assertIn("type_mismatch", by_kind)
        self.assertIn("event.data.count", by_kind["type_mismatch"])
        self.assertIn("ui.value", by_kind["type_mismatch"])

    def test_header_screens_list_change(self) -> None:
        golden = base_records()
        actual = base_records()
        actual[0]["screens"] = ["boot", "title", "menu"]
        report = parity_diff.diff_traces(golden, actual)
        self.assertFalse(report["pass"])
        self.assertEqual(report["mismatches"][0]["path"], "header.screens")
        self.assertEqual(report["mismatches"][0]["kind"], "header_mismatch")

    def test_diff_report_deterministic_and_text(self) -> None:
        golden = base_records()
        actual = base_records()
        actual[4]["value"] = 9.5
        first = parity_diff.diff_traces(golden, actual)
        second = parity_diff.diff_traces(golden, actual)
        self.assertEqual(
            json.dumps(first, sort_keys=True), json.dumps(second, sort_keys=True)
        )
        text = parity_diff.format_report_text(first)
        self.assertIn("PARITY DIFF FAIL", text)
        self.assertIn("ui.value", text)
        self.assertIn("mismatches=1", text)

    def test_diff_rejects_invalid_traces(self) -> None:
        bad = base_records()
        bad[4]["value"] = True  # schema rejects booleans for numeric value? bool is scalar
        # Bool is a valid scalar in ui.value, but an invalid tick is not:
        bad = base_records()
        bad[1]["tick"] = -1
        with self.assertRaises(ValueError):
            parity_diff.diff_traces(bad, base_records())
        with self.assertRaises(ValueError):
            parity_diff.diff_traces(base_records(), bad)
        with self.assertRaises(TypeError):
            parity_diff.diff_traces(base_records(), base_records(), {"profile": "exact"})  # type: ignore[arg-type]

    def test_diff_accepts_bundle_metadata(self) -> None:
        golden = {"records": base_records(), "path": "g.jsonl", "sha256": "1" * 64}
        actual = {"records": base_records(), "path": "a.jsonl", "sha256": "2" * 64}
        report = parity_diff.diff_traces(golden, actual)
        self.assertTrue(report["pass"])
        self.assertEqual(report["golden"]["sha256"], "1" * 64)
        self.assertEqual(report["actual"]["path"], "a.jsonl")


# ---------------------------------------------------------------------------
# Golden corpus manifest
# ---------------------------------------------------------------------------


class GoldenTests(unittest.TestCase):
    def test_manifest_valid_and_full_coverage(self) -> None:
        manifest = parity_goldens.load_manifest(MANIFEST_PATH)
        entries = manifest["entries"]
        self.assertEqual([e["id"] for e in entries], sorted(e["id"] for e in entries))
        self.assertEqual(
            len({e["scenario"] for e in entries}), len(entries),
            "scenario ids must be unique across synthetic and original entries",
        )
        self.assertEqual(parity_goldens.coverage_gaps(manifest), [])
        synthetic = [e for e in entries if e["source"] == "synthetic"]
        original = [e for e in entries if e["source"] == "original"]
        self.assertEqual(len(synthetic), 6)
        self.assertGreaterEqual(len(original), 3)
        self.assertEqual(len(synthetic) + len(original), len(entries))
        # Synthetic fixture corpus: replayable, gated, exact profile.
        self.assertTrue(all(e["gate"] for e in synthetic))
        self.assertTrue(all(e["tolerance_profile"] == "exact" for e in synthetic))
        self.assertEqual(sum(e["records"] for e in synthetic), 130)
        matrix = parity_goldens.coverage(entries)
        for screen in parity_schema.REQUIRED_COVERAGE_SCREENS:
            self.assertTrue(matrix[screen]["gate"], f"no gated coverage for {screen}")
        # Every synthetic entry declares a replay spec that exists and is valid.
        for entry in synthetic:
            self.assertIn("replay", entry)
            spec_path = CORPUS_DIR / entry["replay"]
            spec = parity_runner.load_replay_spec(spec_path)
            self.assertEqual(spec["id"], entry["id"])
            self.assertEqual(spec["producer"], "synthetic-vector")
            self.assertEqual(spec["scenario"], entry["scenario"])
        # Original capture corpus: reference-only until port emitters exist,
        # pinned to the shipping executable, never synthetic provenance.
        for entry in original:
            self.assertFalse(entry["gate"], entry["id"])
            self.assertTrue(entry.get("gate_reason"), entry["id"])
            self.assertNotIn("replay", entry, entry["id"])
            self.assertTrue(entry["provenance"].startswith("original-"))
            self.assertNotIn("synthetic", entry["provenance"])
            self.assertFalse(entry["description"].upper().startswith("SYNTHETIC"))
            records = parity_schema.parse_trace_file(CORPUS_DIR / entry["path"])
            self.assertEqual(records[0]["source"], "original")
            self.assertEqual(
                records[0]["original_exe_sha256"],
                parity_schema.SHIPPING_EXE_SHA256,
            )

    def test_manifest_sha_bytes_records_match_files(self) -> None:
        manifest = parity_goldens.load_manifest(MANIFEST_PATH)
        for entry in manifest["entries"]:
            raw = (CORPUS_DIR / entry["path"]).read_bytes()
            self.assertEqual(entry["bytes"], len(raw))
            self.assertEqual(entry["sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(entry["records"], len(raw.decode("utf-8").splitlines()))
        policy = parity_goldens.policy_for_entry(manifest["entries"][0])
        self.assertEqual(policy.profile, "exact")

    def test_tampered_golden_bytes_fail_manifest_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manifest_path = copy_corpus(Path(tmp) / "goldens")
            target = manifest_path.parent / "synthetic" / "synthetic.settings.jsonl"
            raw = target.read_bytes()
            self.assertIn(b'"value":0.75', raw)
            target.write_bytes(raw.replace(b'"value":0.75', b'"value":0.76'))
            errors = parity_goldens.validate_manifest(manifest_path)
            self.assertTrue(
                any("sha256 mismatch" in e for e in errors), errors
            )
            with self.assertRaises(parity_goldens.GoldenError):
                parity_goldens.load_manifest(manifest_path)

    def test_manifest_structural_errors(self) -> None:
        manifest = load_json(MANIFEST_PATH)
        base_dir = MANIFEST_PATH.parent
        self.assertEqual(parity_goldens.validate_manifest_data(manifest, base_dir), [])

        dup = copy.deepcopy(manifest)
        dup["entries"].append(copy.deepcopy(dup["entries"][0]))
        errors = parity_goldens.validate_manifest_data(dup, base_dir)
        self.assertTrue(any("duplicate id" in e for e in errors))

        unknown = copy.deepcopy(manifest)
        unknown["extra"] = 1
        self.assertTrue(
            any("unknown top-level field" in e for e in parity_goldens.validate_manifest_data(unknown, base_dir))
        )

        bad_profile = copy.deepcopy(manifest)
        bad_profile["entries"][0]["tolerance_profile"] = "bogus"
        self.assertTrue(
            any("tolerance_profile" in e for e in parity_goldens.validate_manifest_data(bad_profile, base_dir))
        )

        bad_replay = copy.deepcopy(manifest)
        bad_replay["entries"][0]["replay"] = "replays/missing.replay.json"
        self.assertTrue(
            any("replay spec file missing" in e for e in parity_goldens.validate_manifest_data(bad_replay, base_dir))
        )

        escape = copy.deepcopy(manifest)
        escape["entries"][0]["path"] = "../outside.jsonl"
        self.assertTrue(parity_goldens.validate_manifest_data(escape, base_dir))

        gate_false = copy.deepcopy(manifest)
        gate_false["entries"][0]["gate"] = False
        gate_false["entries"][0].pop("gate_reason", None)
        self.assertTrue(
            any("gate_reason" in e for e in parity_goldens.validate_manifest_data(gate_false, base_dir))
        )
        gate_false["entries"][0]["gate_reason"] = "disabled for test"
        self.assertEqual(parity_goldens.validate_manifest_data(gate_false, base_dir), [])

        bad_count = copy.deepcopy(manifest)
        bad_count["entries"][0]["records"] += 1
        self.assertTrue(
            any("record count mismatch" in e for e in parity_goldens.validate_manifest_data(bad_count, base_dir))
        )

        bad_source = copy.deepcopy(manifest)
        bad_source["entries"][0]["source"] = "port"
        errors = parity_goldens.validate_manifest_data(bad_source, base_dir)
        self.assertTrue(any("field 'source'" in e for e in errors))

        bad_tolerance = copy.deepcopy(manifest)
        bad_tolerance["entries"][0]["tolerance"] = {"float_abs": -1}
        self.assertTrue(
            any("invalid tolerance" in e for e in parity_goldens.validate_manifest_data(bad_tolerance, base_dir))
        )

        conflict = copy.deepcopy(manifest)
        conflict["entries"][0]["tolerance"] = {"profile": "numeric"}
        self.assertTrue(
            any("conflicts with tolerance_profile" in e for e in parity_goldens.validate_manifest_data(conflict, base_dir))
        )

    def test_original_golden_ingestion_requires_shipping_hash_and_gate_replay(self) -> None:
        original = base_records()
        original[0]["source"] = "original"
        original[0]["provenance"] = "p02 capture (unit test simulation)"
        original[0]["original_exe_sha256"] = parity_schema.SHIPPING_EXE_SHA256
        self.assertEqual(parity_schema.validate_trace(original), [])
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest_path = tmp_path / "goldens" / "manifest.json"
            trace_path = tmp_path / "captured.jsonl"
            parity_schema.write_trace_file(trace_path, original)
            entry = parity_goldens.add_golden(
                manifest_path,
                trace_path,
                "p02.unit_capture",
                tolerance_profile="exact",
                added_by="unit-test",
            )
            self.assertEqual(entry["source"], "original")
            self.assertEqual(entry["path"], "p02/p02.unit_capture.jsonl")
            self.assertFalse(entry["gate"])
            self.assertIn("port parity replay wiring pending", entry["gate_reason"])
            self.assertEqual(parity_goldens.load_manifest(manifest_path)["entries"], [entry])

            # gate=true original requires a replay spec.
            with self.assertRaises(parity_goldens.GoldenError):
                parity_goldens.add_golden(
                    manifest_path,
                    trace_path,
                    "p02.gated_without_replay",
                    gate=True,
                    replace=True,
                )
            replay_rel = "replays/p02.unit_capture.replay.json"
            replay_path = manifest_path.parent / replay_rel
            replay_path.parent.mkdir(parents=True, exist_ok=True)
            replay_path.write_text(
                json.dumps({"schema": "dg-parity-replay-v1"}), encoding="utf-8"
            )
            entry = parity_goldens.add_golden(
                manifest_path,
                trace_path,
                "p02.gated_capture",
                replay=replay_rel,
                gate=True,
                added_by="unit-test",
            )
            self.assertTrue(entry["gate"])
            self.assertEqual(entry["replay"], replay_rel)
            # Original traces without the shipping executable hash never parse.
            wrong = copy.deepcopy(original)
            wrong[0]["original_exe_sha256"] = "f" * 64
            parity_goldens.remove_golden(manifest_path, "p02.gated_capture")
            with self.assertRaises(parity_schema.TraceError):
                parity_schema.write_trace_file(trace_path, wrong)

    def test_add_golden_hash_duplicates_replace_and_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest_path = tmp_path / "goldens" / "manifest.json"
            trace_path = tmp_path / "fixture.jsonl"
            records = base_records()
            parity_schema.write_trace_file(trace_path, records)

            # Dry run must not create the destination file or the manifest.
            dry = parity_goldens.add_golden(
                manifest_path,
                trace_path,
                "synthetic.dry",
                subdir="synthetic",
                gate=True,
                write=False,
                added_by="unit-test",
            )
            self.assertEqual(dry["records"], len(records))
            self.assertFalse(manifest_path.exists())
            self.assertFalse((manifest_path.parent / dry["path"]).exists())

            entry = parity_goldens.add_golden(
                manifest_path,
                trace_path,
                "synthetic.unit",
                subdir="synthetic",
                gate=True,
                added_by="unit-test",
                description="unit fixture",
            )
            raw = trace_path.read_bytes()
            self.assertEqual(entry["sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(entry["bytes"], len(raw))
            self.assertEqual(entry["records"], len(records))
            self.assertTrue((manifest_path.parent / entry["path"]).is_file())
            loaded = parity_goldens.load_manifest(manifest_path)
            self.assertEqual(len(loaded["entries"]), 1)

            with self.assertRaises(parity_goldens.GoldenError) as ctx:
                parity_goldens.add_golden(
                    manifest_path, trace_path, "synthetic.unit", subdir="synthetic"
                )
            self.assertIn("already exists", str(ctx.exception))

            changed = base_records()
            changed[4]["value"] = 0.75
            parity_schema.write_trace_file(trace_path, changed)
            entry2 = parity_goldens.add_golden(
                manifest_path,
                trace_path,
                "synthetic.unit",
                subdir="synthetic",
                gate=True,
                replace=True,
            )
            self.assertNotEqual(entry["sha256"], entry2["sha256"])
            self.assertEqual(entry2["sha256"], parity_schema.trace_sha256(changed))
            loaded = parity_goldens.load_manifest(manifest_path)
            self.assertEqual(loaded["entries"][0]["sha256"], entry2["sha256"])

            # A port-source trace can never become a golden.
            port_trace = base_records()
            port_trace[0]["source"] = "port"
            port_path = tmp_path / "port.jsonl"
            parity_schema.write_trace_file(port_path, port_trace)
            with self.assertRaises(parity_goldens.GoldenError):
                parity_goldens.add_golden(
                    manifest_path, port_path, "port.trace", subdir="synthetic"
                )

    def test_coverage_gaps_for_empty_manifest(self) -> None:
        manifest = parity_goldens.empty_manifest()
        self.assertEqual(
            parity_goldens.coverage_gaps(manifest),
            list(parity_schema.REQUIRED_COVERAGE_SCREENS),
        )


# ---------------------------------------------------------------------------
# Runner / producers
# ---------------------------------------------------------------------------


RUNTIME_TRACE_MINIMAL = """\
dg_runtime_trace_v1
config ticks=4 dt=0.016666667 backend=null width=160 height=90 windowed=0 script_frames=2 data=memory assets=none save=memory boot_flow=1 skip_boot_flow=1 system_language=- strict_assets=0 video_manifest=none framebuffer=off
tick=000001 state=loading stack=loading phase=Loading input=- pushes=0 events=0 transitions=2 score=0 action=- audio_frames=800 audio_nz=0 audio_blocks=1 draws=38 tris=76 rects=7 textq=31
tick=000002 state=loading stack=loading phase=Loading input=Enter pushes=1 events=1 transitions=0 score=0 action=- audio_frames=800 audio_nz=1 audio_blocks=2 draws=38 tris=76 rects=7 textq=31
tick=000003 state=title stack=title phase=Title input=- pushes=0 events=1 transitions=1 score=0 action=- audio_frames=800 audio_nz=1 audio_blocks=3 draws=63 tris=126 rects=5 textq=58
tick=000004 state=gameplay stack=gameplay phase=Title input=Enter+Down pushes=1 events=1 transitions=1 score=150 action=NewGame audio_frames=800 audio_nz=1 audio_blocks=4 draws=45 tris=90 rects=5 textq=40
boot 1|1|enter|boot_checks
boot 2|1|exit|boot_checks|ok
assets status=none
summary ticks_run=4 ticks_requested=4 quit=0 final_state=gameplay final_stack=gameplay score=150
summary_audio blocks=4 nonzero_blocks=4 frames=3200
"""


class RunnerTests(unittest.TestCase):
    def test_synthetic_replays_reproduce_committed_goldens(self) -> None:
        manifest = parity_goldens.load_manifest(MANIFEST_PATH)
        for entry in manifest["entries"]:
            if "replay" not in entry:
                # Reference-only original capture entries have no port replay
                # spec yet (gate=false); see tests/parity/test_import_original_capture.py.
                self.assertEqual(entry["source"], "original")
                continue
            with self.subTest(entry=entry["id"]):
                replay_path = CORPUS_DIR / entry["replay"]
                records, meta = parity_runner.execute_replay(replay_path, repo_root=REPO_ROOT)
                self.assertEqual(meta["producer"], "synthetic-vector")
                self.assertEqual(meta["replay"], replay_path.name)
                self.assertEqual(parity_schema.trace_sha256(records), entry["sha256"])
                golden_records = parity_schema.parse_trace_file(CORPUS_DIR / entry["path"])
                report = parity_diff.diff_traces(
                    golden_records, records, parity_goldens.policy_for_entry(entry)
                )
                self.assertTrue(report["pass"], report["mismatches"])
                # Replays are deterministic across repeated executions.
                records_again, _ = parity_runner.execute_replay(
                    replay_path, repo_root=REPO_ROOT
                )
                self.assertEqual(
                    parity_schema.canonical_trace_text(records),
                    parity_schema.canonical_trace_text(records_again),
                )

    def test_replay_spec_validation_errors(self) -> None:
        spec = load_json(SETTINGS_REPLAY)
        self.assertEqual(parity_runner.validate_replay_spec(spec), [])

        bad = copy.deepcopy(spec)
        bad["unknown"] = 1
        self.assertTrue(any("unknown replay spec field" in e for e in parity_runner.validate_replay_spec(bad)))

        bad = copy.deepcopy(spec)
        bad["producer"] = "nope"
        self.assertTrue(any("'producer'" in e for e in parity_runner.validate_replay_spec(bad)))

        bad = copy.deepcopy(spec)
        bad["provenance"] = "genuine"
        self.assertTrue(any("synthetic" in e for e in parity_runner.validate_replay_spec(bad)))

        bad = copy.deepcopy(spec)
        bad["tick_rate"] = 0
        self.assertTrue(any("tick_rate" in e for e in parity_runner.validate_replay_spec(bad)))

        bad = copy.deepcopy(spec)
        bad["screens"] = ["bogus"]
        self.assertTrue(any("unknown screen" in e for e in parity_runner.validate_replay_spec(bad)))

        bad = copy.deepcopy(spec)
        bad["vector"] = []
        self.assertTrue(any("vector" in e for e in parity_runner.validate_replay_spec(bad)))

        bad = copy.deepcopy(spec)
        bad["summary"] = {"type": "state", "tick": 1}
        self.assertTrue(any("summary" in e for e in parity_runner.validate_replay_spec(bad)))

        bad = {
            "schema": parity_schema.REPLAY_SCHEMA,
            "id": "x",
            "scenario": "x",
            "producer": "dg-runtime",
            "tick_rate": 60,
            "ticks": 10,
            "screens": ["boot"],
            "script_lines": ["idle"],
            "width": 160,
            "height": 90,
            "extra_args": ["--data-root=/tmp/evil"],
        }
        self.assertTrue(any("unsupported host extra arg" in e for e in parity_runner.validate_replay_spec(bad)))

        bad_cmd = {
            "schema": parity_schema.REPLAY_SCHEMA,
            "id": "cmd",
            "scenario": "cmd",
            "producer": "command",
            "tick_rate": 60,
            "ticks": 10,
            "screens": ["boot"],
            "argv": [],
        }
        self.assertTrue(any("argv" in e for e in parity_runner.validate_replay_spec(bad_cmd)))

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.replay.json"
            path.write_text("{not json", encoding="utf-8")
            with self.assertRaises(parity_runner.RunnerError):
                parity_runner.load_replay_spec(path)
            path.write_text(json.dumps(bad_cmd), encoding="utf-8")
            with self.assertRaises(parity_runner.RunnerError):
                parity_runner.load_replay_spec(path)

    def test_runtime_trace_conversion(self) -> None:
        records = parity_runner.runtime_trace_to_records(
            RUNTIME_TRACE_MINIMAL,
            scenario="runtime_unit",
            tick_rate=60,
            replay_id="runtime_unit_replay",
        )
        self.assertEqual(parity_schema.validate_trace(records), [])
        header = records[0]
        self.assertEqual(header["source"], "port")
        self.assertEqual(header["scenario"], "runtime_unit")
        self.assertEqual(header["screens"], ["boot", "title", "gameplay"])
        self.assertEqual(header["capture_tool"], "dg_runtime")
        body = records[1:-1]
        ticks = [r["tick"] for r in records if "tick" in r]
        self.assertEqual(ticks, sorted(ticks))
        states = [r for r in body if r["type"] == "state"]
        self.assertEqual(
            [(r["tick"], r["screen"], r.get("from")) for r in states],
            [(1, "boot", None), (3, "title", "boot"), (4, "gameplay", "title")],
        )
        inputs = [r for r in body if r["type"] == "input"]
        self.assertEqual(
            [(r["tick"], r["key"]) for r in inputs],
            [(2, "Enter"), (4, "Enter"), (4, "Down")],
        )
        scores = [r for r in body if r["type"] == "score"]
        self.assertEqual([(r["tick"], r["value"], r.get("delta")) for r in scores], [(1, 0, None), (4, 150, 150)])
        actions = [r for r in body if r["type"] == "event" and r["name"] == "title.action"]
        self.assertEqual(actions[0]["data"], {"action": "NewGame"})
        boot_events = [
            r for r in body if r["type"] == "event" and r["name"].startswith("boot.")
        ]
        self.assertEqual([e["name"] for e in boot_events], ["boot.enter", "boot.exit"])
        self.assertEqual(boot_events[1]["detail"], "ok")
        summary = records[-1]
        self.assertEqual(summary["final_screen"], "gameplay")
        self.assertEqual(summary["result"], "ok")
        self.assertEqual(summary["counters"]["ticks_run"], 4)
        self.assertEqual(summary["counters"]["config_ticks"], 4)
        self.assertEqual(summary["counters"]["audio_blocks"], 4)
        self.assertEqual(summary["counters"]["assets_status"], "none")
        # Deterministic conversion.
        again = parity_runner.runtime_trace_to_records(
            RUNTIME_TRACE_MINIMAL,
            scenario="runtime_unit",
            tick_rate=60,
            replay_id="runtime_unit_replay",
        )
        self.assertEqual(
            parity_schema.trace_sha256(records), parity_schema.trace_sha256(again)
        )

    def test_runtime_trace_conversion_rejects_malformed_input(self) -> None:
        for text in (
            "not_a_runtime_trace\n",
            "dg_runtime_trace_v1\nconfig ticks=1\n",
            "dg_runtime_trace_v1\ntick=abc state=x\n",
        ):
            with self.subTest(text=text[:30]):
                with self.assertRaises(parity_runner.RunnerError):
                    parity_runner.runtime_trace_to_records(
                        text, scenario="x", tick_rate=60, replay_id="x"
                    )

    def test_runtime_trace_quit_summary_and_unknown_state(self) -> None:
        text = RUNTIME_TRACE_MINIMAL.replace(
            "quit=0 final_state=gameplay", "quit=1 final_state=mystery_state"
        )
        records = parity_runner.runtime_trace_to_records(
            text, scenario="runtime_unit", tick_rate=60, replay_id="runtime_unit_replay"
        )
        summary = records[-1]
        self.assertEqual(summary["result"], "quit")
        self.assertEqual(summary["final_screen"], "other")
        self.assertIn("other", records[0]["screens"])

    def test_command_producer_with_out_file_and_stdout(self) -> None:
        golden_text = SETTINGS_GOLDEN.read_text(encoding="utf-8")
        write_code = (
            "import pathlib, sys\n"
            "src = pathlib.Path(sys.argv[1]).read_text(encoding='utf-8')\n"
            "pathlib.Path(sys.argv[2]).write_text(src, encoding='utf-8', newline='\\n')\n"
        )
        echo_code = (
            "import pathlib, sys\n"
            "sys.stdout.write(pathlib.Path(sys.argv[1]).read_text(encoding='utf-8'))\n"
        )
        base_spec = {
            "schema": parity_schema.REPLAY_SCHEMA,
            "id": "cmd_echo",
            "scenario": "settings",
            "producer": "command",
            "tick_rate": 60,
            "ticks": 100,
            "screens": ["boot", "title", "menu", "settings"],
        }
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            out_spec = dict(base_spec)
            out_spec["argv"] = [
                sys.executable,
                "-c",
                write_code,
                str(SETTINGS_GOLDEN),
                "{out}",
            ]
            replay_path = tmp_path / "out.replay.json"
            replay_path.write_text(json.dumps(out_spec), encoding="utf-8", newline="\n")
            records, meta = parity_runner.execute_replay(replay_path, repo_root=REPO_ROOT)
            self.assertEqual(meta["producer"], "command")
            self.assertEqual(parity_schema.trace_sha256(records), parity_schema.trace_sha256(
                parity_schema.parse_trace_text(golden_text)
            ))

            stdout_spec = dict(base_spec)
            stdout_spec["argv"] = [sys.executable, "-c", echo_code, str(SETTINGS_GOLDEN)]
            replay_path.write_text(json.dumps(stdout_spec), encoding="utf-8", newline="\n")
            records, _ = parity_runner.execute_replay(replay_path, repo_root=REPO_ROOT)
            self.assertEqual(parity_schema.canonical_trace_text(records), golden_text)

            failing_spec = dict(base_spec)
            failing_spec["argv"] = [sys.executable, "-c", "import sys; sys.exit(7)"]
            replay_path.write_text(json.dumps(failing_spec), encoding="utf-8", newline="\n")
            with self.assertRaises(parity_runner.RunnerError) as ctx:
                parity_runner.execute_replay(replay_path, repo_root=REPO_ROOT)
            self.assertIn("exited 7", str(ctx.exception))

            missing_spec = dict(base_spec)
            missing_spec["producer"] = "dg-runtime"
            missing_spec["script_lines"] = ["idle"]
            missing_spec["width"] = 160
            missing_spec["height"] = 90
            missing_spec["argv"] = None
            missing_spec.pop("argv")
            replay_path.write_text(json.dumps(missing_spec), encoding="utf-8", newline="\n")
            with self.assertRaises(parity_runner.RunnerError) as ctx:
                parity_runner.execute_replay(
                    replay_path,
                    host_binary="definitely-not-a-real-dg-runtime-binary",
                    repo_root=REPO_ROOT,
                )
            self.assertIn("host binary not found", str(ctx.exception))

    def test_resolve_host_binary_missing_explicit(self) -> None:
        self.assertIsNone(
            parity_runner.resolve_host_binary(
                "definitely-missing-dg-runtime", REPO_ROOT
            )
        )

    def test_host_smoke_when_dg_runtime_built(self) -> None:
        binary = parity_runner.resolve_host_binary(None, REPO_ROOT)
        if binary is None:
            self.skipTest("dg_runtime host binary not built in this workspace")
        result = run_parity.run_host_smoke(None, REPO_ROOT, ticks=24)
        self.assertTrue(result["pass"], result)
        self.assertTrue(result["deterministic"], result)
        self.assertEqual(result["mismatches"], 0)
        self.assertGreaterEqual(result["records"], 10)
        self.assertIn("boot", result["screens"])
        self.assertIn("title", result["screens"])
        self.assertIn("gameplay", result["screens"])
        self.assertEqual(result["final_screen"], "gameplay")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


class CliTests(unittest.TestCase):
    def test_schema_and_validate_cli(self) -> None:
        rc, out, _ = call_cli(["schema"])
        self.assertEqual(rc, 0)
        payload = json.loads(out)
        self.assertEqual(payload["schema"], "dg-parity-trace-v1")
        self.assertEqual(payload["profiles"]["runtime"]["ignore_fields"], ["screenshot.path"])

        rc, out, _ = call_cli(["validate", "--trace", SETTINGS_GOLDEN, "--json"])
        self.assertEqual(rc, 0)
        payload = json.loads(out)
        self.assertTrue(payload["pass"])
        self.assertEqual(payload["source"], "synthetic")
        self.assertEqual(payload["records"], 23)

        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.jsonl"
            bad.write_bytes(b'{"type":"header"}\n')
            rc, _, err = call_cli(["validate", "--trace", bad])
            self.assertEqual(rc, 1)
            self.assertIn("INVALID", err)

    def test_validate_manifest_cli(self) -> None:
        rc, out, _ = call_cli(["validate-manifest", "--manifest", MANIFEST_PATH, "--json"])
        self.assertEqual(rc, 0)
        payload = json.loads(out)
        self.assertTrue(payload["pass"])
        self.assertEqual(payload["entries"], 9)
        self.assertEqual(payload["coverage_gaps"], [])
        self.assertEqual(payload["sources"], {"original": 3, "synthetic": 6})

    def test_diff_cli_exit_codes_and_overrides(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            golden = base_records()
            golden_path = tmp_path / "golden.jsonl"
            parity_schema.write_trace_file(golden_path, golden)

            actual = base_records()
            actual[0].update({"source": "port", "provenance": "port replay"})
            actual[4]["value"] = 0.5 + 5e-7
            actual_path = tmp_path / "actual.jsonl"
            parity_schema.write_trace_file(actual_path, actual)

            rc, out, _ = call_cli(["diff", "--golden", golden_path, "--actual", actual_path])
            self.assertEqual(rc, 1)
            self.assertIn("PARITY DIFF FAIL", out)
            self.assertIn("ui.value", out)

            rc, out, _ = call_cli([
                "diff", "--golden", golden_path, "--actual", actual_path,
                "--profile", "numeric", "--json",
            ])
            self.assertEqual(rc, 0)
            report = json.loads(out)
            self.assertTrue(report["pass"])
            self.assertEqual(report["policy"]["profile"], "numeric")

            rc, out, _ = call_cli([
                "diff", "--golden", golden_path, "--actual", actual_path,
                "--profile", "exact", "--ignore-field", "ui.value", "--json-out",
                tmp_path / "report.json",
            ])
            self.assertEqual(rc, 0)
            written = load_json(tmp_path / "report.json")
            self.assertTrue(written["pass"])
            self.assertEqual(written["policy"]["ignore_fields"], ["ui.value"])

            rc, _, err = call_cli(["diff", "--golden", golden_path, "--actual", tmp_path / "missing.jsonl"])
            self.assertEqual(rc, 2)
            self.assertIn("INVALID TRACE", err)

            rc, _, err = call_cli(["diff", "--golden", golden_path, "--actual", actual_path, "--profile", "nope"])
            self.assertEqual(rc, 2)
            self.assertIn("invalid choice", err)

    def test_replay_cli_writes_canonical_trace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "settings.jsonl"
            rc, out, _ = call_cli(["replay", "--replay", SETTINGS_REPLAY, "--out", out_path])
            self.assertEqual(rc, 0)
            self.assertIn("producer=synthetic-vector", out)
            self.assertEqual(out_path.read_bytes(), SETTINGS_GOLDEN.read_bytes())

            rc, _, err = call_cli(["replay", "--replay", SETTINGS_REPLAY, "--out", out_path])
            self.assertEqual(rc, 2)
            self.assertIn("refusing to overwrite", err)

            rc, _, _ = call_cli(["replay", "--replay", SETTINGS_REPLAY, "--out", out_path, "--force"])
            self.assertEqual(rc, 0)

            rc, out, _ = call_cli(["replay", "--replay", SETTINGS_REPLAY])
            self.assertEqual(rc, 0)
            self.assertEqual(out, SETTINGS_GOLDEN.read_text(encoding="utf-8"))

    def test_gate_cli_is_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            report_a = Path(tmp) / "a.json"
            report_b = Path(tmp) / "b.json"
            rc_a, out_a, _ = call_cli([
                "gate", "--manifest", MANIFEST_PATH, "--report", report_a
            ])
            rc_b, out_b, _ = call_cli([
                "gate", "--manifest", MANIFEST_PATH, "--report", report_b
            ])
            self.assertEqual(rc_a, 0)
            self.assertEqual(rc_b, 0)
            self.assertEqual(out_a, out_b)
            self.assertEqual(report_a.read_bytes(), report_b.read_bytes())
            report = load_json(report_a)
            self.assertTrue(report["pass"])
            self.assertEqual(report["entries_total"], 9)
            self.assertEqual(report["gate_entries_passed"], 6)
            self.assertEqual(report["gate_entries_failed"], 0)
            self.assertEqual(report["coverage_gaps"], [])
            self.assertEqual(report["loaded_by_source"], {"original": 3, "synthetic": 6})
            self.assertIsNone(report["host_smoke"])
            self.assertIn("PARITY GATE PASS", out_a)
            self.assertNotIn(str(REPO_ROOT), report_a.read_text(encoding="utf-8"))

            # The committed corpus carries real original captures, so the
            # require-original gate passes on it.
            rc, out, _ = call_cli([
                "gate", "--manifest", MANIFEST_PATH, "--require-original",
                "--report", report_a,
            ])
            self.assertEqual(rc, 0)
            report = load_json(report_a)
            self.assertTrue(report["pass"])
            self.assertTrue(report["require_original"])
            self.assertEqual(report["loaded_by_source"], {"original": 3, "synthetic": 6})
            self.assertEqual(report["loaded_only"], 3)
            self.assertEqual(report["coverage_ok"], True)

            # require-original must still fail honestly on a synthetic-only corpus.
            with tempfile.TemporaryDirectory() as tmp:
                synthetic_manifest = copy_corpus(Path(tmp) / "goldens")
                rc, _, _ = call_cli([
                    "gate", "--manifest", synthetic_manifest, "--require-original",
                    "--report", report_a,
                ])
                self.assertEqual(rc, 1)
                report = load_json(report_a)
                self.assertFalse(report["pass"])
                self.assertTrue(report["require_original"])
                self.assertEqual(report["loaded_by_source"], {"original": 0, "synthetic": 6})
                self.assertEqual(report["coverage_ok"], True)

    def test_gate_fails_on_tampered_replay(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manifest_path = copy_corpus(Path(tmp) / "goldens")
            replay_path = manifest_path.parent / "replays" / "synthetic.settings.replay.json"
            spec = load_json(replay_path)
            spec["summary"]["counters"]["ticks"] = 999
            replay_path.write_text(
                json.dumps(spec, sort_keys=True, indent=2) + "\n", encoding="utf-8", newline="\n"
            )
            report_path = Path(tmp) / "report.json"
            rc, out, _ = call_cli([
                "gate", "--manifest", manifest_path, "--report", report_path
            ])
            self.assertEqual(rc, 1)
            self.assertIn("PARITY GATE FAIL", out)
            report = load_json(report_path)
            self.assertFalse(report["pass"])
            self.assertEqual(report["gate_entries_failed"], 1)
            failed = [e for e in report["entries"] if not e["pass"]]
            self.assertEqual([e["id"] for e in failed], ["synthetic.settings"])
            self.assertEqual(failed[0]["status"], "replayed")
            self.assertGreater(failed[0]["diff"]["counts"]["mismatches"], 0)
            self.assertTrue(
                any(m["path"].endswith("counters.ticks") for m in failed[0]["diff"]["first_mismatches"])
            )

    def test_gate_fails_on_tampered_golden_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manifest_path = copy_corpus(Path(tmp) / "goldens")
            target = manifest_path.parent / "synthetic" / "synthetic.settings.jsonl"
            raw = target.read_bytes()
            target.write_bytes(raw.replace(b'"value":0.75', b'"value":0.76'))
            rc, out, err = call_cli(["gate", "--manifest", manifest_path])
            self.assertEqual(rc, 2)
            self.assertIn("GATE ERROR", err)
            self.assertIn("sha256 mismatch", err)
            self.assertEqual(out, "")

    def test_add_golden_and_validate_manifest_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest_path = tmp_path / "goldens" / "manifest.json"
            rc, out, _ = call_cli([
                "add-golden", "--manifest", manifest_path,
                "--trace", SETTINGS_GOLDEN, "--id", "synthetic.extra",
                "--expect-source", "synthetic", "--dry-run", "--json",
            ])
            self.assertEqual(rc, 0)
            result = json.loads(out)
            self.assertTrue(result["dry_run"])
            self.assertEqual(result["entry"]["id"], "synthetic.extra")
            self.assertEqual(result["entry"]["source"], "synthetic")
            self.assertFalse(manifest_path.exists())
            self.assertFalse((manifest_path.parent / "synthetic" / "synthetic.extra.jsonl").exists())

            rc, out, _ = call_cli([
                "add-golden", "--manifest", manifest_path,
                "--trace", SETTINGS_GOLDEN, "--id", "synthetic.extra",
                "--profile", "numeric", "--added-by", "unit-test", "--json",
            ])
            self.assertEqual(rc, 0)
            entry = json.loads(out)["entry"]
            self.assertEqual(entry["path"], "synthetic/synthetic.extra.jsonl")
            self.assertEqual(entry["sha256"], hashlib.sha256(SETTINGS_GOLDEN.read_bytes()).hexdigest())
            self.assertTrue(entry["gate"])

            rc, _, err = call_cli([
                "add-golden", "--manifest", manifest_path,
                "--trace", SETTINGS_GOLDEN, "--id", "synthetic.extra",
            ])
            self.assertEqual(rc, 1)
            self.assertIn("already exists", err)

            rc, _, err = call_cli([
                "add-golden", "--manifest", manifest_path,
                "--trace", SETTINGS_GOLDEN, "--id", "wrong.source",
                "--expect-source", "original",
            ])
            self.assertEqual(rc, 1)
            self.assertIn("does not match --expect-source", err)

            rc, _, _ = call_cli(["validate-manifest", "--manifest", manifest_path])
            self.assertEqual(rc, 1)  # coverage gaps (only settings)
            rc, out, _ = call_cli(["validate-manifest", "--manifest", manifest_path, "--allow-gaps", "--json"])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(out)["entries"], 1)

    def test_host_smoke_cli_missing_binary(self) -> None:
        rc, _, err = call_cli(["host-smoke", "--host-binary", "definitely-not-a-real-binary"])
        self.assertEqual(rc, 1)
        self.assertIn("HOST SMOKE FAIL", err)

    def test_script_entrypoint_runs_as_file(self) -> None:
        import subprocess

        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "tools" / "parity" / "run_parity.py"), "schema"],
            cwd=str(REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["schema"], "dg-parity-trace-v1")


class SyntheticGeneratorTests(unittest.TestCase):
    def test_generator_specs_are_valid_and_complete(self) -> None:
        import importlib.util

        spec_path = REPO_ROOT / "tools" / "parity" / "make_synthetic_goldens.py"
        module_spec = importlib.util.spec_from_file_location("make_synthetic_goldens", spec_path)
        module = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(module)
        specs = module.build_specs()
        self.assertEqual(len(specs), 6)
        screens = set()
        for spec in specs:
            self.assertEqual(parity_runner.validate_replay_spec(spec), [], spec["id"])
            screens.update(spec["screens"])
        self.assertTrue(
            set(parity_schema.REQUIRED_COVERAGE_SCREENS).issubset(screens), screens
        )

    def test_committed_manifest_is_canonical(self) -> None:
        manifest = parity_goldens.load_manifest(MANIFEST_PATH)
        self.assertEqual(
            MANIFEST_PATH.read_text(encoding="utf-8"),
            parity_goldens.canonical_manifest_text(manifest),
        )

    def test_generator_preserves_original_reference_entries(self) -> None:
        import importlib.util

        spec_path = REPO_ROOT / "tools" / "parity" / "make_synthetic_goldens.py"
        module_spec = importlib.util.spec_from_file_location(
            "make_synthetic_goldens_preserve_test", spec_path
        )
        module = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(module)
        before = parity_goldens.load_manifest(MANIFEST_PATH)
        originals_before = [
            e for e in before["entries"] if e.get("source") == "original"
        ]
        self.assertGreaterEqual(len(originals_before), 3)
        with tempfile.TemporaryDirectory(prefix="parity-gen-") as tmp:
            root = Path(tmp)
            goldens_dir = root / "goldens"
            shutil.copytree(CORPUS_DIR, goldens_dir)
            old = (module.REPO_ROOT, module.GOLDENS_DIR, module.MANIFEST_PATH)
            module.REPO_ROOT = root
            module.GOLDENS_DIR = goldens_dir
            module.MANIFEST_PATH = goldens_dir / "manifest.json"
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(module.main(), 0)
                regenerated = parity_goldens.load_manifest(module.MANIFEST_PATH)
            finally:
                module.REPO_ROOT, module.GOLDENS_DIR, module.MANIFEST_PATH = old
            self.assertEqual(
                (goldens_dir / "manifest.json").read_text(encoding="utf-8"),
                MANIFEST_PATH.read_text(encoding="utf-8"),
            )
            self.assertEqual(
                [e for e in regenerated["entries"] if e.get("source") == "original"],
                originals_before,
            )
            self.assertEqual(
                len([e for e in regenerated["entries"] if e.get("source") == "synthetic"]),
                6,
            )


if __name__ == "__main__":
    unittest.main()
