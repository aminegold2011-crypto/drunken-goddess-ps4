#!/usr/bin/env python3
"""Tests for the p20 original-capture golden ingestion (agent-1 helper).

Covers ``tools/parity/import_original_capture.py`` and the committed
``source: "original"`` goldens under ``tools/parity/goldens/originals/``:

* committed goldens parse and validate under ``dg-parity-trace-v1`` with the
  shipping executable SHA-256 pinned and the expected curated shot counts;
* goldens live under ``originals/<capture>/`` (never under an ignored or
  delivery-rejected ``original/`` directory);
* the printed ``run_parity.py add-golden`` commands are complete,
  reference-only (``--no-gate`` + ``--gate-reason``), and applying them to a
  temporary copy of the corpus is idempotent and makes the p14 gate pass with
  ``--require-original`` (original=3, synthetic=6, zero coverage gaps) without
  touching the committed manifest;
* re-running the converter on the committed capture evidence reproduces the
  committed golden bytes exactly (determinism / no drift);
* the p02 manifest trace pin is the raw CRLF trace; the committed LF trace
  reconstructs to that exact SHA-256 (documented normalization);
* unknown capture labels are rejected instead of silently mapped to ``other``.

Run from the repo root:
  python -m unittest tests.parity.test_import_original_capture -v
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.parity import goldens as parity_goldens  # noqa: E402
from tools.parity import import_original_capture as ingest  # noqa: E402
from tools.parity import run_parity  # noqa: E402
from tools.parity import schema as parity_schema  # noqa: E402

CAPTURES_ROOT = REPO / "analysis" / "rev" / "captures"
GOLDENS_ROOT = REPO / "tools" / "parity" / "goldens"
MANIFEST_PATH = GOLDENS_ROOT / "manifest.json"
EXPECTED_SHOTS = {
    "p02.full_flow": 32,
    "p49.boot_title": 13,
    "p49.late_flow": 21,
}
EXPECTED_RECORDS = {
    "p02.full_flow": 178,
    "p49.boot_title": 32,
    "p49.late_flow": 106,
}
EXPECTED_SUMMARY_RESULT = {
    "p02.full_flow": "quit",  # p02 raw trace ends with ctl_step exit + rc=1
    "p49.boot_title": "ok",  # p49 run_result.status == "ok"
    "p49.late_flow": "quit",  # p49 run_result.status == "interactive-ctl-exit"
}


def _captures_present() -> bool:
    return all(
        (CAPTURES_ROOT / spec.base_dir / spec.manifest_file).is_file()
        and (CAPTURES_ROOT / spec.base_dir / spec.trace_file).is_file()
        for spec in ingest.CAPTURE_SPECS
    )


def _golden_path(spec: ingest.CaptureSpec) -> Path:
    return ingest.golden_path(GOLDENS_ROOT, spec)


def _strip_our_entries(manifest_path: Path) -> None:
    """Remove our ids from a temp manifest without validating stale state."""
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    our_ids = {spec.entry_id for spec in ingest.CAPTURE_SPECS}
    raw["entries"] = [
        e for e in raw.get("entries", []) if e.get("id") not in our_ids
    ]
    manifest_path.write_bytes(
        parity_goldens.canonical_manifest_text(raw).encode("utf-8")
    )


class TestCommittedOriginalGoldens(unittest.TestCase):
    def test_goldens_validate_and_pin_provenance(self) -> None:
        for spec in ingest.CAPTURE_SPECS:
            with self.subTest(entry=spec.entry_id):
                path = _golden_path(spec)
                self.assertTrue(path.is_file(), f"missing golden {path}")
                records = parity_schema.parse_trace_file(path)
                header = records[0]
                self.assertEqual(header["type"], "header")
                self.assertEqual(header["schema"], parity_schema.TRACE_SCHEMA)
                self.assertEqual(header["source"], "original")
                self.assertEqual(header["scenario"], spec.scenario)
                self.assertEqual(header["provenance"], spec.provenance)
                self.assertEqual(
                    header["original_exe_sha256"],
                    parity_schema.SHIPPING_EXE_SHA256,
                )
                self.assertEqual(header["tick_rate"], ingest.TICK_RATE)
                self.assertEqual(len(records), EXPECTED_RECORDS[spec.entry_id])
                summary = records[-1]
                self.assertEqual(summary["type"], "summary")
                self.assertEqual(
                    summary["result"], EXPECTED_SUMMARY_RESULT[spec.entry_id]
                )
                self.assertEqual(
                    summary["counters"]["curated_shots"],
                    EXPECTED_SHOTS[spec.entry_id],
                )
                shots = [r for r in records if r["type"] == "screenshot"]
                self.assertEqual(len(shots), EXPECTED_SHOTS[spec.entry_id])
                # Screenshot ids are the curated capture tags (unique), and
                # every screenshot screen is declared in header.screens.
                self.assertEqual(len({s["id"] for s in shots}), len(shots))
                for shot in shots:
                    self.assertIn(shot["screen"], header["screens"])
                    self.assertRegex(shot["sha256"], parity_schema.SHA256_RE)
                # Summary final_screen matches the last screenshot's screen.
                self.assertEqual(summary["final_screen"], shots[-1]["screen"])
                # Ticks are the raw capture millisecond clock.
                ticks = [r["tick"] for r in records[1:]]
                self.assertEqual(ticks, sorted(ticks))
                self.assertEqual(summary["tick"], ticks[-1])

    def test_golden_paths_are_policy_compliant(self) -> None:
        # .gitignore ignores any ``original/`` directory and bin/ps4-git.py
        # rejects staged paths containing ``/original/``; goldens must avoid
        # both while staying grouped per capture.
        for spec in ingest.CAPTURE_SPECS:
            with self.subTest(entry=spec.entry_id):
                rel = _golden_path(spec).relative_to(REPO)
                self.assertEqual(rel.parts[0], "tools")
                self.assertIn("originals", rel.parts)
                self.assertNotIn("original", rel.parts)
                self.assertIn(spec.kind, rel.parts)
                self.assertEqual(
                    rel.as_posix(),
                    f"tools/parity/goldens/originals/{spec.kind}/{spec.entry_id}.jsonl",
                )
                self.assertEqual(
                    ingest.golden_subdir(spec), f"originals/{spec.kind}"
                )

    def test_add_golden_commands_are_complete_and_reference_only(self) -> None:
        before = MANIFEST_PATH.read_bytes()
        report = ingest.add_golden_commands(
            CAPTURES_ROOT, GOLDENS_ROOT, MANIFEST_PATH, repo_root=REPO
        )
        self.assertEqual(MANIFEST_PATH.read_bytes(), before, "manifest modified")
        self.assertFalse(report["manifest_modified"])
        self.assertTrue(report["pass"])
        self.assertEqual(report["manifest"], "tools/parity/goldens/manifest.json")
        self.assertEqual(len(report["commands"]), 3)
        by_id = {cmd["entry_id"]: cmd for cmd in report["commands"]}
        for spec in ingest.CAPTURE_SPECS:
            with self.subTest(entry=spec.entry_id):
                cmd = by_id[spec.entry_id]
                argv = cmd["argv"]
                self.assertEqual(argv[:3], ["python", "tools/parity/run_parity.py", "add-golden"])
                self.assertTrue(cmd["command"].startswith("python tools/parity/run_parity.py add-golden "))
                self.assertIn("--expect-source", argv)
                self.assertEqual(
                    argv[argv.index("--expect-source") + 1], "original"
                )
                self.assertIn("--no-gate", argv)
                self.assertNotIn("--gate", argv)
                self.assertEqual(
                    argv[argv.index("--gate-reason") + 1], ingest.GATE_REASON
                )
                self.assertEqual(argv[argv.index("--profile") + 1], "exact")
                self.assertEqual(argv[argv.index("--id") + 1], spec.entry_id)
                self.assertEqual(
                    argv[argv.index("--subdir") + 1], ingest.golden_subdir(spec)
                )
                self.assertEqual(
                    argv[argv.index("--trace") + 1],
                    f"tools/parity/goldens/{ingest.golden_subdir(spec)}/{spec.entry_id}.jsonl",
                )
                self.assertEqual(argv[argv.index("--manifest") + 1], "tools/parity/goldens/manifest.json")
                captures = [
                    argv[i + 1]
                    for i, value in enumerate(argv)
                    if value == "--capture"
                ]
                self.assertIn("exe_sha256=" + parity_schema.SHIPPING_EXE_SHA256, captures)
                self.assertIn("curated_shots=" + str(EXPECTED_SHOTS[spec.entry_id]), captures)
                self.assertIn("tick_rate=1000", captures)
                raw = _golden_path(spec).read_bytes()
                self.assertEqual(cmd["sha256"], hashlib.sha256(raw).hexdigest())
                self.assertEqual(cmd["bytes"], len(raw))

    def test_repo_manifest_is_valid_and_untouched_by_tool(self) -> None:
        before = MANIFEST_PATH.read_bytes()
        self.assertEqual(parity_goldens.validate_manifest(MANIFEST_PATH), [])
        ingest.write_goldens(CAPTURES_ROOT, GOLDENS_ROOT, repo_root=REPO, check=True)
        ingest.add_golden_commands(
            CAPTURES_ROOT, GOLDENS_ROOT, MANIFEST_PATH, repo_root=REPO
        )
        self.assertEqual(MANIFEST_PATH.read_bytes(), before)
        manifest = parity_goldens.load_manifest(MANIFEST_PATH)
        by_id = {entry["id"]: entry for entry in manifest["entries"]}
        # If an integrator later applies the commands, the entries must stay
        # reference-only and pinned to the shipping exe.
        for spec in ingest.CAPTURE_SPECS:
            entry = by_id.get(spec.entry_id)
            if entry is None:
                continue
            self.assertEqual(entry["source"], "original")
            self.assertFalse(entry["gate"])
            self.assertTrue(entry.get("gate_reason"))
            self.assertEqual(entry["tolerance_profile"], "exact")
            self.assertEqual(
                entry["capture"]["exe_sha256"], parity_schema.SHIPPING_EXE_SHA256
            )

    def test_apply_commands_on_temp_corpus_passes_gate_with_require_original(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            corpus = Path(tmp) / "goldens"
            shutil.copytree(GOLDENS_ROOT, corpus)
            temp_manifest = corpus / "manifest.json"
            # Simulate an untouched owner manifest: no pre-existing copies of
            # our three ids, and remove the committed golden files so the
            # add-golden commands have to copy them in.
            _strip_our_entries(temp_manifest)
            shutil.rmtree(corpus / "originals", ignore_errors=True)
            self.assertEqual(parity_goldens.validate_manifest(temp_manifest), [])

            commands = ingest.add_golden_commands(
                CAPTURES_ROOT, GOLDENS_ROOT, temp_manifest, repo_root=REPO
            )
            for cmd in commands["commands"]:
                argv = list(cmd["argv"])
                argv[0] = sys.executable
                proc = subprocess.run(
                    argv, cwd=REPO, capture_output=True, text=True, timeout=120
                )
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                self.assertIn("ADDED id=", proc.stdout)
                self.assertIn("source=original", proc.stdout)
                self.assertIn("gate=False", proc.stdout)
            first = temp_manifest.read_bytes()

            # Re-running the same commands is idempotent.
            for cmd in commands["commands"]:
                argv = list(cmd["argv"])
                argv[0] = sys.executable
                proc = subprocess.run(
                    argv, cwd=REPO, capture_output=True, text=True, timeout=120
                )
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(temp_manifest.read_bytes(), first)

            manifest = parity_goldens.load_manifest(temp_manifest)
            self.assertEqual(len(manifest["entries"]), 9)
            by_id = {entry["id"]: entry for entry in manifest["entries"]}
            for spec in ingest.CAPTURE_SPECS:
                entry = by_id[spec.entry_id]
                self.assertEqual(entry["source"], "original")
                self.assertEqual(entry["scenario"], spec.scenario)
                self.assertEqual(
                    entry["path"],
                    f"{ingest.golden_subdir(spec)}/{spec.entry_id}.jsonl",
                )
                self.assertFalse(entry["gate"])
                self.assertEqual(entry["gate_reason"], ingest.GATE_REASON)
                self.assertEqual(entry["tolerance_profile"], "exact")
                self.assertEqual(entry["records"], EXPECTED_RECORDS[spec.entry_id])
                raw = _golden_path(spec).read_bytes()
                self.assertEqual(entry["sha256"], hashlib.sha256(raw).hexdigest())
                self.assertEqual(entry["bytes"], len(raw))
                self.assertEqual(
                    entry["capture"]["exe_sha256"],
                    parity_schema.SHIPPING_EXE_SHA256,
                )

            report = run_parity._run_gate(
                temp_manifest,
                REPO,
                host_binary=None,
                host_smoke=False,
                allow_coverage_gaps=False,
                require_original=True,
            )
            self.assertTrue(report["pass"], report.get("coverage_gaps"))
            self.assertEqual(report["loaded_by_source"], {"original": 3, "synthetic": 6})
            self.assertEqual(report["coverage_gaps"], [])
            self.assertEqual(report["gate_entries_failed"], 0)
            self.assertEqual(report["gate_entries_passed"], 6)
            self.assertEqual(report["loaded_only"], 3)
            original_results = [
                e for e in report["entries"] if e["source"] == "original"
            ]
            self.assertEqual(len(original_results), 3)
            for result in original_results:
                self.assertEqual(result["status"], "loaded")
                self.assertFalse(result["gate"])


class TestCaptureRegeneration(unittest.TestCase):
    def test_converter_reproduces_committed_goldens(self) -> None:
        if not _captures_present():
            self.skipTest("original capture evidence not present in this tree")
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            report = ingest.write_goldens(
                CAPTURES_ROOT, out_dir, repo_root=REPO, check=False
            )
            self.assertTrue(report["pass"])
            for spec in ingest.CAPTURE_SPECS:
                committed = _golden_path(spec)
                generated = ingest.golden_path(out_dir, spec)
                self.assertTrue(generated.is_file(), f"missing {generated}")
                self.assertEqual(
                    generated.read_bytes(),
                    committed.read_bytes(),
                    f"{spec.entry_id} regeneration drifted from committed golden",
                )

    def test_check_mode_passes_on_committed_goldens(self) -> None:
        if not _captures_present():
            self.skipTest("original capture evidence not present in this tree")
        report = ingest.write_goldens(
            CAPTURES_ROOT, GOLDENS_ROOT, repo_root=REPO, check=True
        )
        self.assertTrue(report["pass"])

    def test_all_cli_json_does_not_touch_manifest(self) -> None:
        if not _captures_present():
            self.skipTest("original capture evidence not present in this tree")
        before = MANIFEST_PATH.read_bytes()
        proc = subprocess.run(
            [
                sys.executable,
                "tools/parity/import_original_capture.py",
                "all",
                "--json",
            ],
            cwd=REPO,
            capture_output=True,
            text=True,
            timeout=180,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertTrue(report["pass"])
        self.assertTrue(report["build"]["pass"])
        self.assertTrue(report["check"]["pass"])
        self.assertEqual(len(report["add_golden"]["commands"]), 3)
        self.assertFalse(report["add_golden"]["manifest_modified"])
        self.assertEqual(MANIFEST_PATH.read_bytes(), before)

    def test_p02_manifest_pins_raw_crlf_trace(self) -> None:
        if not _captures_present():
            self.skipTest("original capture evidence not present in this tree")
        manifest = json.loads(
            (CAPTURES_ROOT / "golden_manifest.json").read_text(encoding="utf-8")
        )
        lf = (CAPTURES_ROOT / "trace.jsonl").read_bytes()
        self.assertNotIn(b"\r\n", lf)
        crlf = lf.replace(b"\n", b"\r\n")
        self.assertEqual(len(crlf), manifest["trace"]["bytes"])
        self.assertEqual(
            hashlib.sha256(crlf).hexdigest(), manifest["trace"]["sha256"]
        )
        self.assertEqual(
            len(lf), manifest["trace"]["bytes"] - manifest["trace"]["record_count"]
        )

    def test_unknown_label_fails_closed(self) -> None:
        if not _captures_present():
            self.skipTest("original capture evidence not present in this tree")
        spec = ingest.CAPTURE_SPECS[0]
        broken = ingest.CaptureSpec(
            entry_id=spec.entry_id,
            scenario=spec.scenario,
            capture=spec.capture,
            kind=spec.kind,
            base_dir=spec.base_dir,
            manifest_file=spec.manifest_file,
            trace_file=spec.trace_file,
            provenance=spec.provenance,
            screen_map={k: v for k, v in spec.screen_map.items() if k != "probe_01"},
            label_field=spec.label_field,
            summary_result=spec.summary_result,
            capture_tool=spec.capture_tool,
            summary_note=spec.summary_note,
        )
        with self.assertRaises(ingest.CaptureError):
            ingest.build_trace(broken, captures_root=CAPTURES_ROOT, repo_root=REPO)

    def test_unused_mapping_label_fails_closed(self) -> None:
        if not _captures_present():
            self.skipTest("original capture evidence not present in this tree")
        spec = ingest.CAPTURE_SPECS[1]
        extended = dict(spec.screen_map)
        extended["not_in_capture"] = "other"
        broken = ingest.CaptureSpec(
            entry_id=spec.entry_id,
            scenario=spec.scenario,
            capture=spec.capture,
            kind=spec.kind,
            base_dir=spec.base_dir,
            manifest_file=spec.manifest_file,
            trace_file=spec.trace_file,
            provenance=spec.provenance,
            screen_map=extended,
            label_field=spec.label_field,
            summary_result=spec.summary_result,
            capture_tool=spec.capture_tool,
            summary_note=spec.summary_note,
        )
        with self.assertRaises(ingest.CaptureError):
            ingest.build_trace(broken, captures_root=CAPTURES_ROOT, repo_root=REPO)


if __name__ == "__main__":
    unittest.main()
