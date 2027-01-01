#!/usr/bin/env python3
"""Unit test for tools/ps4/release_gate/device_evaluator_negatives_agent16.py.

Runs the negative-control harness on main 1a767a9 and asserts the recorded
evidence invariants (44/44 contract checks, deterministic output, the three
documented gate-hardening gaps observed). Offline only; ~10 s.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "device_evaluator_negatives_agent16.py"
EXPECTED_GAPS = {
    "signoff_stale_record_no_reverify",
    "manifest_verify_accepts_outside_root_paths",
    "capture_validation_magic_only",
}


def run_tool(out_path: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOL), "--out", str(out_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


class NegativeControlsTest(unittest.TestCase):
    def test_runs_clean_and_records_evidence(self) -> None:
        with tempfile.TemporaryDirectory(prefix="p85_a16_test_") as tmp:
            out = Path(tmp) / "evidence.json"
            proc = run_tool(out)
            self.assertEqual(proc.returncode, 0, msg=proc.stdout[-1500:] + proc.stderr[-1500:])
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(data["schema"], "dgps4.p85_agent16_device_evaluator_negatives.v1")
            self.assertTrue(data["synthetic_fixtures"])
            self.assertFalse(data["hardware_evidence_claimed"])
            self.assertGreaterEqual(data["checks_total"], 44)
            self.assertEqual(data["checks_passed"], data["checks_total"])
            self.assertTrue(data["ok"])
            failed = [c["id"] for c in data["checks"] if not c["ok"]]
            self.assertEqual(failed, [])
            gaps = {g["id"]: g for g in data["gaps"]}
            self.assertEqual(set(gaps), EXPECTED_GAPS)
            # p85 integrated p36 (HARDEN-1/2/3): all three original fail-open gaps
            # must now be observed as closed (found=False) on this tree.
            for gap in gaps.values():
                self.assertFalse(gap["found"], msg=f"gap still open after p36 hardening: {gap['id']}")
            inv = data["inventory"]
            self.assertEqual(inv["real_evidence_manifests_in_repo"], [])
            self.assertEqual(inv["real_run_records_in_repo"], [])
            self.assertEqual(inv["release_signoff_rows"], 12)
            self.assertEqual(inv["release_signoff_pending"], 12)
            self.assertEqual(inv["release_signoff_pass"], 0)

    def test_deterministic_output(self) -> None:
        with tempfile.TemporaryDirectory(prefix="p85_a16_det_") as tmp:
            first = Path(tmp) / "a.json"
            second = Path(tmp) / "b.json"
            self.assertEqual(run_tool(first).returncode, 0)
            self.assertEqual(run_tool(second).returncode, 0)
            a = first.read_bytes()
            b = second.read_bytes()
            self.assertEqual(hashlib.sha256(a).hexdigest(), hashlib.sha256(b).hexdigest())


if __name__ == "__main__":
    unittest.main(verbosity=2)
