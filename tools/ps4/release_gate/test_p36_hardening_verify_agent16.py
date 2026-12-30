#!/usr/bin/env python3
"""Unit tests for p36 helper HARDEN-1/2/3 verifier (agent-16).

Run: python -m unittest tools.ps4.release_gate.test_p36_hardening_verify_agent16 -v
from the repository root.  Offline, stdlib-only, synthetic fixtures in a temp dir.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "tools" / "ps4" / "release_gate" / "p36_hardening_verify_agent16.py"

EXPECTED_PROBE_IDS = {
    "H1-A_append_log_then_signoff",
    "H1-B_replace_capture_then_signoff",
    "H1-C_delete_file_then_signoff",
    "H1-D_add_extra_then_signoff",
    "H1-E_rehashed_fail_marker_signoff",
    "H1-F_rehashed_deleted_log_signoff",
    "H2-A_dotdot_parent",
    "H2-B_dotdot_nested",
    "H2-C_absolute_posix",
    "H2-D_absolute_native",
    "H2-E_backslash_traversal",
    "H2-F_duplicate_entry",
    "H3-A_png_9byte_ui2d",
    "H3-B_png_truncated_ihdr_ui2d",
    "H3-C_png_signature_only_ui2d",
    "H3-F_jpeg_truncated_ui2d",
    "H3-H_mp4_ftyp_only_video",
    "H3-I_mp4_truncated_box_video",
    "H3-D_png_no_idat_ext",
    "H3-E_png_bad_ihdr_crc_ext",
    "H3-G_jpeg_soi_eoi_only_ext",
    "H3-J_webm_ebml_header_only_ext",
    "H3-K_invalid_mp4_next_to_valid_png_ext",
    "H3-L_png_9byte_firstlight",
}

EXPECTED_CONTROL_IDS = {
    "C0_selftest",
    "C1_probe_run_selftest",
    "C2_full_pass_pipeline",
    "C3_valid_jpeg_capture_accepted",
    "C4_valid_mp4_capture_accepted",
    "C5_tamper_reevaluate_then_signoff_fails",
}


def run_verifier(out_path: Path) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--out", str(out_path)],
        cwd=str(REPO),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    data = json.loads(out_path.read_text(encoding="utf-8")) if out_path.is_file() else {}
    return proc.returncode, data


class P36HardeningVerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory(prefix="p36_a16_test_")
        cls.tmp = Path(cls._tmp.name)
        cls.out1 = cls.tmp / "run1.json"
        cls.rc1, cls.report1 = run_verifier(cls.out1)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def test_schema_and_verdict(self) -> None:
        report = self.report1
        self.assertEqual(report.get("schema"), "dgps4.p36.hardening_verify.v1")
        summary = report["summary"]
        self.assertIn(summary["verdict"], {"FIXED", "GAPS_OPEN", "CONTROLS_FAILED"})
        self.assertEqual(summary["core_total"], 18)
        self.assertEqual(summary["extended_total"], 6)
        self.assertEqual(summary["controls_total"], 6)
        self.assertEqual(summary["controls_passed"], 6, "positive controls must pass on any tree")
        expected_rc = 0 if summary["verdict"] == "FIXED" else 2
        self.assertEqual(self.rc1, expected_rc)
        # verdict must be consistent with the core probe results
        if summary["core_gap_open"] > 0:
            self.assertEqual(summary["verdict"], "GAPS_OPEN")
        else:
            self.assertEqual(summary["verdict"], "FIXED")

    def test_probe_and_control_ids(self) -> None:
        report = self.report1
        self.assertEqual({p["id"] for p in report["probes"]}, EXPECTED_PROBE_IDS)
        self.assertEqual({c["id"] for c in report["controls"]}, EXPECTED_CONTROL_IDS)
        for probe in report["probes"]:
            self.assertIn(probe["group"], {"HARDEN-1", "HARDEN-2", "HARDEN-3"})
            self.assertIn(probe["severity"], {"core", "extended"})
            # fixed_ok and gap_open are opposites for negative probes
            self.assertNotEqual(probe["fixed_ok"], probe["gap_open"], probe["id"])
        core = [p for p in report["probes"] if p["severity"] == "core"]
        self.assertEqual(len(core), 18)
        self.assertEqual(
            sum(1 for p in core if p["gap_open"]),
            report["summary"]["core_gap_open"],
        )

    def test_deterministic_output(self) -> None:
        out2 = self.tmp / "run2.json"
        rc2, report2 = run_verifier(out2)
        self.assertEqual(rc2, self.rc1)
        self.assertEqual(
            self.out1.read_bytes(),
            out2.read_bytes(),
            "two verifier runs must produce byte-identical JSON (no temp paths/timestamps)",
        )

    def test_no_absolute_workdir_leak(self) -> None:
        text = self.out1.read_text(encoding="utf-8")
        self.assertNotIn(str(self.tmp), text)
        self.assertNotIn("dgps4_p36_a16_", text)


if __name__ == "__main__":
    unittest.main()
