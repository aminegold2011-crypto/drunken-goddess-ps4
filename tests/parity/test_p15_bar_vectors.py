#!/usr/bin/env python3
"""Unit/integration tests for the p15 recovered bar-vector p14 parity corpus.

Run from the repository root::

    python -m unittest discover -s tests/parity -p "test_*.py" -v
    python -m unittest tests.parity.test_p15_bar_vectors -v

The corpus encodes the committed p04 bar-rule vectors (472 cases / 66 model
functions) and p05 state-machine trace vectors (46 vectors / 42 transitions)
as ``dg-parity-trace-v1`` JSONL under ``tools/parity/goldens/p15/``.  The
replay producer runs the committed Python recovered models (not the C++
runtime); these tests cover vector drift, p14 manifest/schema contracts, the
real gate pipeline (command producer -> schema parse -> diff) and negative
mismatch/tamper detection.  Standard library only; no original game files.
"""
from __future__ import annotations

import copy
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.gameplay import p15_bar_parity as bar_parity  # noqa: E402
from tools.parity import diff as parity_diff  # noqa: E402
from tools.parity import goldens as parity_goldens  # noqa: E402
from tools.parity import run_parity as parity_cli  # noqa: E402
from tools.parity import schema as parity_schema  # noqa: E402

CORPUS_DIR = REPO_ROOT / "tools" / "parity" / "goldens" / "p15"
MANIFEST_PATH = CORPUS_DIR / "manifest.json"


def _find_event(records, name):
    for index, record in enumerate(records):
        if record.get("type") == "event" and record.get("name") == name:
            return index, record
    raise AssertionError(f"event {name} not found")


def _bundles(golden, actual):
    return (
        {"records": golden, "sha256": parity_schema.trace_sha256(golden)},
        {"records": actual, "sha256": parity_schema.trace_sha256(actual)},
    )


class P15BarParityCorpusTests(unittest.TestCase):
    def test_generation_is_deterministic_and_matches_committed(self):
        files = bar_parity.build_corpus(REPO_ROOT)
        self.assertEqual(
            sorted(files),
            [
                "manifest.json",
                "p04_bar_rules.jsonl",
                "p05_state_machine.jsonl",
                "replays/p04_bar_rules.replay.json",
                "replays/p05_state_machine.replay.json",
            ],
        )
        self.assertEqual(bar_parity.build_corpus(REPO_ROOT), files)
        expected, drift = bar_parity.compare_corpus(REPO_ROOT)
        self.assertEqual(drift, [])
        self.assertEqual(expected, files)
        for rel, data in files.items():
            self.assertEqual((CORPUS_DIR / rel).read_bytes(), data, rel)
            if rel.endswith(".jsonl"):
                self.assertNotIn(b"\r", data, rel)
                self.assertTrue(data.endswith(b"\n"), rel)

    def test_manifest_contract_and_reference_coverage(self):
        manifest = parity_goldens.load_manifest(MANIFEST_PATH)
        self.assertEqual(manifest["schema"], "dg-parity-golden-index")
        self.assertEqual(manifest["version"], 1)
        entries = {entry["id"]: entry for entry in manifest["entries"]}
        self.assertEqual(
            sorted(entries), ["p15.p04_bar_rules", "p15.p05_state_machine"]
        )

        p04 = entries["p15.p04_bar_rules"]
        self.assertEqual(p04["scenario"], "p04_bar_rules")
        self.assertEqual(p04["source"], "synthetic")
        self.assertEqual(p04["provenance"], "synthetic-p04-recovered-vectors")
        self.assertEqual(p04["records"], 474)
        self.assertEqual(p04["bytes"], 63722)
        self.assertEqual(
            p04["sha256"],
            "e034c6b36d65046a59bdc53e09cd1452a3d2bf37c9b39d1d0e21b4025900e6b1",
        )
        self.assertEqual(p04["tolerance_profile"], "numeric")
        self.assertEqual(
            p04["tolerance"],
            {"profile": "numeric", "float_abs": 1e-6, "float_rel": 1e-6},
        )
        self.assertTrue(p04["gate"])
        self.assertEqual(p04["replay"], "replays/p04_bar_rules.replay.json")

        p05 = entries["p15.p05_state_machine"]
        self.assertEqual(p05["scenario"], "p05_bar_state_machine")
        self.assertEqual(p05["source"], "synthetic")
        self.assertEqual(p05["provenance"], "synthetic-p05-recovered-vectors")
        self.assertEqual(p05["records"], 48)
        self.assertEqual(p05["bytes"], 20496)
        self.assertEqual(
            p05["sha256"],
            "8c9542adde1c242646a0dbee55ee3ecc175f10e45f0db80cc74ff6be50c5268c",
        )
        self.assertEqual(p05["tolerance_profile"], "exact")
        self.assertTrue(p05["gate"])
        self.assertEqual(p05["replay"], "replays/p05_state_machine.replay.json")

        # Coverage gaps are expected for this rule-vector corpus (bar gameplay
        # envelope only); the dedicated manifest never replaces the p14 seed.
        gaps = parity_goldens.coverage_gaps(manifest)
        self.assertEqual(
            gaps, ["menu", "search", "result", "save", "load", "settings"]
        )

        p04_records = parity_schema.parse_trace_file(CORPUS_DIR / p04["path"])
        self.assertEqual(len(p04_records), 474)
        self.assertEqual(p04_records[0]["source"], "synthetic")
        self.assertEqual(p04_records[0]["provenance"], p04["provenance"])
        p04_events = [r for r in p04_records if r["type"] == "event"]
        self.assertEqual(len(p04_events), 472)
        self.assertEqual(len({r["data"]["fn"] for r in p04_events}), 66)
        self.assertEqual(p04_events[0]["name"], "p04.V001")
        self.assertEqual(p04_events[-1]["name"], "p04.W313")
        for event in p04_events:
            self.assertIn("fn", event["data"])
            self.assertIn("args_json", event["data"])
            self.assertLessEqual(len(event["data"]), 32)
        self.assertEqual(p04_records[-1]["counters"]["cases"], 472)
        self.assertEqual(p04_records[-1]["counters"]["functions"], 66)
        self.assertEqual(
            p04_records[-1]["counters"]["reference_sha256"],
            hashlib.sha256(
                (REPO_ROOT / "analysis" / "gameplay" / "bar_rule_vectors.json").read_bytes()
            ).hexdigest(),
        )

        p05_records = parity_schema.parse_trace_file(CORPUS_DIR / p05["path"])
        self.assertEqual(len(p05_records), 48)
        p05_events = [r for r in p05_records if r["type"] == "event"]
        self.assertEqual(len(p05_events), 46)
        transition_ids = set()
        for event in p05_events:
            data = event["data"]
            self.assertIn("state", data)
            self.assertIn("inputs_json", data)
            self.assertIn("next", data)
            for key, value in data.items():
                if key.startswith("transition."):
                    transition_ids.add(value)
        self.assertEqual(len(transition_ids), 42)
        _, blocked = _find_event(p05_records, "p05.V-T29")
        self.assertEqual(blocked["data"]["outcome"], "blocked")
        self.assertEqual(
            blocked["data"]["blocker_id"], "B-T29-BLUEPRINT-ENDING-TRIGGER"
        )
        _, resume = _find_event(p05_records, "p05.V-T27")
        self.assertEqual(resume["data"]["resume"], "Start")
        self.assertEqual(p05_records[-1]["counters"]["vectors"], 46)
        self.assertEqual(p05_records[-1]["counters"]["transitions"], 42)
        self.assertEqual(p05_records[-1]["counters"]["blocked"], 1)

    def test_p14_gate_replays_both_entries(self):
        result = bar_parity.run_check(REPO_ROOT)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["drift"], [])
        self.assertTrue(result["manifest_ok"])
        self.assertTrue(result["gate_pass"])
        self.assertEqual(result["entries"], 2)
        self.assertEqual(result["gate_entries_passed"], 2)
        self.assertEqual(result["compared_records"], 520)
        self.assertEqual(result["mismatches"], 0)
        report = result["gate"]
        self.assertTrue(report["pass"])
        self.assertEqual(report["loaded_by_source"], {"original": 0, "synthetic": 2})
        self.assertTrue(report["coverage_ok"])
        for entry in report["entries"]:
            self.assertEqual(entry["status"], "replayed")
            self.assertTrue(entry["pass"])
            self.assertEqual(entry["diff"]["counts"]["mismatches"], 0)
            self.assertTrue(entry["actual_sha256"])

    def test_direct_emit_diff_matches_golden_under_entry_policy(self):
        manifest = parity_goldens.load_manifest(MANIFEST_PATH)
        for entry in manifest["entries"]:
            kind = "p04" if entry["id"] == "p15.p04_bar_rules" else "p05"
            replay_path = CORPUS_DIR / entry["replay"]
            actual = bar_parity.emit_trace(kind, replay_path, REPO_ROOT)
            golden = parity_schema.parse_trace_file(CORPUS_DIR / entry["path"])
            # Actual (model replay) and golden (recovered reference vectors)
            # must stay distinct provenance labels.
            self.assertEqual(actual[0]["source"], "synthetic")
            self.assertEqual(actual[0]["provenance"], bar_parity.MODEL_PROVENANCE)
            self.assertNotEqual(actual[0]["provenance"], entry["provenance"])
            self.assertNotEqual(
                parity_schema.trace_sha256(actual), entry["sha256"]
            )
            policy = parity_goldens.policy_for_entry(entry)
            report = parity_diff.diff_traces(*_bundles(golden, actual), policy)
            self.assertTrue(
                report["pass"],
                f"{entry['id']} mismatches: {report['mismatches'][:3]}",
            )
            self.assertEqual(report["mismatches"], [])

    def test_p04_numeric_tolerance_and_exact_mismatch_detection(self):
        manifest = parity_goldens.load_manifest(MANIFEST_PATH)
        entry = next(
            e for e in manifest["entries"] if e["id"] == "p15.p04_bar_rules"
        )
        policy = parity_goldens.policy_for_entry(entry)
        golden = parity_schema.parse_trace_file(CORPUS_DIR / entry["path"])
        actual = bar_parity.build_p04_records(REPO_ROOT, model_replay=True)

        base = parity_diff.diff_traces(*_bundles(golden, actual), policy)
        self.assertTrue(base["pass"])
        self.assertEqual(base["mismatches"], [])
        # Confirms the numeric profile actually saw float comparisons (the two
        # display-rounded vectors V022/W061).
        self.assertGreater(base["counts"]["float_fields_compared"], 0)

        index, event = _find_event(actual, "p04.W061")
        self.assertIsInstance(event["data"]["result"], float)

        within = copy.deepcopy(actual)
        within[index]["data"]["result"] = event["data"]["result"] + 5e-7
        ok_report = parity_diff.diff_traces(*_bundles(golden, within), policy)
        self.assertTrue(ok_report["pass"], ok_report["mismatches"][:2])

        drifted = copy.deepcopy(actual)
        drifted[index]["data"]["result"] = event["data"]["result"] + 2e-5
        bad_report = parity_diff.diff_traces(*_bundles(golden, drifted), policy)
        self.assertFalse(bad_report["pass"])
        self.assertTrue(
            any(m["kind"] == "numeric_mismatch" for m in bad_report["mismatches"]),
            bad_report["mismatches"],
        )
        self.assertTrue(
            any("result" in m["path"] for m in bad_report["mismatches"]),
            bad_report["mismatches"],
        )

        # Booleans are never numeric: a bool flip must fail exact semantics.
        idx_bool, _ = _find_event(actual, "p04.V001")
        bool_bad = copy.deepcopy(actual)
        bool_bad[idx_bool]["data"]["result"] = False
        bool_report = parity_diff.diff_traces(*_bundles(golden, bool_bad), policy)
        self.assertFalse(bool_report["pass"])
        self.assertTrue(
            any(m["kind"] == "value_mismatch" for m in bool_report["mismatches"]),
            bool_report["mismatches"],
        )

    def test_p05_exact_profile_mismatch_detection(self):
        manifest = parity_goldens.load_manifest(MANIFEST_PATH)
        entry = next(
            e for e in manifest["entries"] if e["id"] == "p15.p05_state_machine"
        )
        policy = parity_goldens.policy_for_entry(entry)
        golden = parity_schema.parse_trace_file(CORPUS_DIR / entry["path"])
        actual = bar_parity.build_p05_records(REPO_ROOT, model_replay=True)

        base = parity_diff.diff_traces(*_bundles(golden, actual), policy)
        self.assertTrue(base["pass"])
        self.assertEqual(base["mismatches"], [])

        index, event = _find_event(actual, "p05.V-T27")
        next_bad = copy.deepcopy(actual)
        next_bad[index]["data"]["next"] = "WrongNextState"
        report = parity_diff.diff_traces(*_bundles(golden, next_bad), policy)
        self.assertFalse(report["pass"])
        self.assertEqual(
            [m["kind"] for m in report["mismatches"]], ["value_mismatch"]
        )
        self.assertIn("next", report["mismatches"][0]["path"])

        idx_trace, trace_event = _find_event(actual, "p05.V-T01")
        self.assertIn("trace.0", trace_event["data"])
        trace_bad = copy.deepcopy(actual)
        trace_bad[idx_trace]["data"]["trace.0"] = "MutatedFirstAction"
        report2 = parity_diff.diff_traces(*_bundles(golden, trace_bad), policy)
        self.assertFalse(report2["pass"])
        self.assertTrue(
            any("trace.0" in m["path"] for m in report2["mismatches"]),
            report2["mismatches"],
        )

        # Missing transition id must surface as a field mismatch, not silently
        # pass as an empty list.
        idx_trans, trans_event = _find_event(actual, "p05.V-T02")
        self.assertIn("transition.0", trans_event["data"])
        trans_bad = copy.deepcopy(actual)
        trans_bad[idx_trans]["data"]["transition.99"] = "T99"
        report3 = parity_diff.diff_traces(*_bundles(golden, trans_bad), policy)
        self.assertFalse(report3["pass"])
        self.assertTrue(
            any("transition.99" in m["path"] for m in report3["mismatches"]),
            report3["mismatches"],
        )

    def test_tampered_golden_rejected_by_manifest_and_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "p15"
            shutil.copytree(CORPUS_DIR, work)

            golden_path = work / "p04_bar_rules.jsonl"
            original_bytes = golden_path.read_bytes()
            tampered_bytes = original_bytes.replace(
                b'"p04.V001"', b'"p04.V999"', 1
            )
            self.assertNotEqual(tampered_bytes, original_bytes)
            self.assertEqual(len(tampered_bytes), len(original_bytes))
            golden_path.write_bytes(tampered_bytes)

            # 1) Unmodified manifest must reject the changed golden SHA.
            with self.assertRaises(parity_goldens.GoldenError) as ctx:
                parity_goldens.load_manifest(work / "manifest.json")
            self.assertIn("sha256 mismatch", str(ctx.exception))

            # 2) Re-sign the manifest (attacker/tamper simulation): the gate's
            # producer replay + diff must still catch the altered event name.
            manifest = json.loads((work / "manifest.json").read_text(encoding="utf-8"))
            for entry in manifest["entries"]:
                if entry["id"] == "p15.p04_bar_rules":
                    entry["sha256"] = hashlib.sha256(tampered_bytes).hexdigest()
                    entry["bytes"] = len(tampered_bytes)
            (work / "manifest.json").write_bytes(
                parity_goldens.canonical_manifest_text(manifest).encode("utf-8")
            )
            for replay_file in sorted((work / "replays").glob("*.replay.json")):
                spec = json.loads(replay_file.read_text(encoding="utf-8"))
                spec["argv"][0] = sys.executable
                replay_file.write_text(
                    json.dumps(spec, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8",
                )
            report = parity_cli._run_gate(
                work / "manifest.json", REPO_ROOT, allow_coverage_gaps=True
            )
            self.assertFalse(report["pass"])
            by_id = {e["id"]: e for e in report["entries"]}
            self.assertFalse(by_id["p15.p04_bar_rules"]["pass"])
            self.assertGreater(
                by_id["p15.p04_bar_rules"]["diff"]["counts"]["mismatches"], 0
            )
            self.assertTrue(by_id["p15.p05_state_machine"]["pass"])


if __name__ == "__main__":
    unittest.main()
