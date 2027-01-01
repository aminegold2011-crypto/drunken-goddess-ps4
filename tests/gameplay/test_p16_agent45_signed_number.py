#!/usr/bin/env python3
"""Tests for agent-45 p16 helper: U18 MakeSignedNumberText grouping resolution.

Resolves blocker B_SIGNED_ASNUMBER from the shipping exe:
  MakeSignedNumberText 0x144e57270 -> FText::AsNumber 0x1411f23c0 with
  Options=nullptr -> FNumberFormattingOptions::Default 0x1411e52f0
  (UseGrouping=1) -> NumberFormatter 0x1411cc9f0 -> NumberBuilder 0x1411ccb50,
  whose default en/invariant culture fallback separator is ',' every 3 digits.
  Therefore |N| >= 1000 is comma-grouped (+1234 -> "+1,234",
  INT_MIN -> "-2,147,483,648", INT_MAX with space -> "+ 2,147,483,647").

Runs with stdlib unittest or pytest:

    python -X utf8 -m unittest tests.gameplay.test_p16_agent45_signed_number -v
    python -X utf8 -m pytest tests/gameplay/test_p16_agent45_signed_number.py -q
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_GAMEPLAY = REPO_ROOT / "tools" / "gameplay"
if str(TOOLS_GAMEPLAY) not in sys.path:
    sys.path.insert(0, str(TOOLS_GAMEPLAY))

import p07_scoring_model as model  # noqa: E402
import p16_agent4_result_ui_oracle as oracle  # noqa: E402

PROBE_PATH = REPO_ROOT / "tools" / "rev" / "p16_agent45_signed_number_exe_probe.py"
EVIDENCE_PATH = REPO_ROOT / "analysis" / "gameplay" / "p16_agent45_signed_number_probe.json"
SCORING_RECOVERED_PATH = REPO_ROOT / "analysis" / "gameplay" / "scoring_recovered.json"
SCORING_VECTORS_PATH = REPO_ROOT / "analysis" / "gameplay" / "scoring_vectors.json"
RESULT_UI_VECTORS_PATH = (
    REPO_ROOT / "analysis" / "gameplay" / "p16_agent4_result_ui_vectors.json"
)
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_EXE_SIZE = 151393064


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class ProbeEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.report = load_json(EVIDENCE_PATH)

    def test_report_identity_and_checks(self) -> None:
        r = self.report
        self.assertEqual(r["tool"], "p16_agent45_signed_number_exe_probe")
        self.assertEqual(r["exe_sha256"], EXPECTED_EXE_SHA256)
        self.assertEqual(r["exe_size_bytes"], EXPECTED_EXE_SIZE)
        self.assertEqual(r["image_base"], "0x140000000")
        self.assertTrue(r["ok"])
        self.assertEqual(r["errors"], [])
        self.assertTrue(r["checks"]["static_ok"])
        self.assertTrue(r["checks"]["emulate_ok"])
        self.assertEqual(r["checks"]["static_errors"], [])
        self.assertEqual(r["checks"]["emulate_errors"], [])
        self.assertEqual((r["fingerprints"]["ok"], r["fingerprints"]["total"]), (7, 7))
        self.assertEqual((r["byte_anchors"]["ok"], r["byte_anchors"]["total"]), (54, 54))
        self.assertEqual((r["literals"]["ok"], r["literals"]["total"]), (5, 5))
        self.assertEqual((r["call_targets"]["ok"], r["call_targets"]["total"]), (7, 7))

    def test_options_and_formatter_emulation(self) -> None:
        u = self.report["unicorn"]
        self.assertTrue(u["available"])
        self.assertEqual(u["failed_ops"], 0)
        self.assertTrue(u["options_default"]["ok"])
        self.assertEqual(u["options_default"]["UseGrouping"], 1)
        self.assertEqual(u["options_default"]["MinIntegralDigits"], 1)
        self.assertEqual(u["options_default"]["MaxIntegralDigits"], 324)
        self.assertEqual(u["options_default"]["MaxFractionalDigits"], 3)
        self.assertTrue(u["formatter_ctor"]["ok"])
        self.assertTrue(u["formatter_ctor"]["embedded_equals_default"])
        self.assertEqual(u["formatter_ctor"]["min_grouping_byte_0x76"], 1)
        self.assertEqual(u["ops"], 15)

    def test_builder_grouping_scenarios(self) -> None:
        rows = self.report["unicorn"]["builder_scenarios"]
        self.assertEqual(len(rows), 13)
        for row in rows:
            self.assertTrue(row["ok"], row)
            self.assertTrue(row["nul_terminated"], row)
            self.assertEqual(row["return_len"], len(row["actual"]), row)
        by_key = {(r["value"], r["grouping"]): r["actual"] for r in rows}
        expected = {
            (0, 1): "0",
            (999, 1): "999",
            (1000, 1): "1,000",
            (1234, 1): "1,234",
            (9999, 1): "9,999",
            (10000, 1): "10,000",
            (1234567, 1): "1,234,567",
            (2147483647, 1): "2,147,483,647",
            (2147483648, 1): "2,147,483,648",
            (9223372036854775807, 1): "9,223,372,036,854,775,807",
            # negative control: UseGrouping=0 disables separators.
            (1234, 0): "1234",
        }
        for key, text in expected.items():
            self.assertEqual(by_key.get(key), text, key)
        # Default culture formatter separator is ',' (0x2c), group size 3/3.
        for row in rows:
            if row["grouping"] == 1:
                self.assertEqual(row["sep"], 0x2C)
                self.assertEqual((row["primary"], row["secondary"]), (3, 3))


class ModelAndVectorTests(unittest.TestCase):
    CASES = [
        (0, False, "+0"),
        (0, True, "+ 0"),
        (1, False, "+1"),
        (28, False, "+28"),
        (28, True, "+ 28"),
        (-28, False, "-28"),
        (-28, True, "- 28"),
        (999, False, "+999"),
        (999, True, "+ 999"),
        (1000, False, "+1,000"),
        (1000, True, "+ 1,000"),
        (-999, False, "-999"),
        (-1000, False, "-1,000"),
        (-1000, True, "- 1,000"),
        (1234, False, "+1,234"),
        (-1234, True, "- 1,234"),
        (999999, True, "+ 999,999"),
        (2147483647, True, "+ 2,147,483,647"),
        (-2147483648, False, "-2,147,483,648"),
        (-2147483648, True, "- 2,147,483,648"),
    ]

    def test_model_and_oracle_agree_on_grouping_boundaries(self) -> None:
        for value, leading_space, expected in self.CASES:
            with self.subTest(value=value, leading_space=leading_space):
                self.assertEqual(
                    model.make_signed_number_text(value, leading_space), expected
                )
                self.assertEqual(
                    oracle.make_signed_number_text(value, leading_space), expected
                )

    def test_scoring_vectors_u18_grouped(self) -> None:
        data = load_json(SCORING_VECTORS_PATH)
        u18 = [v for v in data["vectors"] if v["id"].startswith("U18_")]
        self.assertEqual(len(u18), 10)
        signed = [v for v in u18 if v["runner"] == "make_signed_number_text"]
        self.assertEqual(len(signed), 9)
        for v in signed:
            inputs = v["inputs"]
            expected = v["expected"]
            self.assertEqual(
                model.make_signed_number_text(
                    inputs["value"], inputs.get("leading_space", False)
                ),
                expected,
                v["id"],
            )
        by_id = {v["id"]: v["expected"] for v in u18}
        self.assertEqual(by_id["U18_007_signed_1234"], "+1,234")
        self.assertEqual(by_id["U18_008_signed_intmin"], "-2,147,483,648")
        self.assertEqual(by_id["U18_009_signed_intmax_space"], "+ 2,147,483,647")

    def test_result_ui_vectors_u18_grouped(self) -> None:
        data = load_json(RESULT_UI_VECTORS_PATH)
        u18 = [v for v in data["vectors"] if v["id"].startswith("P16A4_U18_")]
        self.assertEqual(len(u18), 12)
        self.assertTrue(all(v["runner"] == "make_signed_number_text" for v in u18))
        by_id = {v["id"]: v["expected"] for v in u18}
        self.assertEqual(
            by_id["P16A4_U18_011_pos1234_identity_signed_text"], "+1,234"
        )
        self.assertEqual(
            by_id["P16A4_U18_009_intmin_signed_text"], "-2,147,483,648"
        )
        self.assertEqual(
            by_id["P16A4_U18_010_intmax_space_signed_text"], "+ 2,147,483,647"
        )
        self.assertEqual(
            by_id["P16A4_U18_012_neg1234_space_identity_signed_text"], "- 1,234"
        )
        for v in u18:
            inputs = v["inputs"]
            self.assertEqual(
                oracle.make_signed_number_text(
                    inputs["value"], inputs.get("leading_space", False)
                ),
                v["expected"],
                v["id"],
            )

    def test_dossier_u18_resolved_grouping_evidence(self) -> None:
        dossier = load_json(SCORING_RECOVERED_PATH)
        u18 = dossier["items"]["U18"]
        self.assertEqual(u18["status"], "resolved")
        self.assertEqual(u18["confidence"], "high")
        self.assertEqual(u18["blockers"], [])
        self.assertNotIn("B_SIGNED_ASNUMBER", dossier["blocker_catalog"])
        self.assertNotIn("B_SIGNED_ASNUMBER", dossier["global_blockers"])
        # p87: refreshed after p16 owner commit b6fd9a2 resolved H5/U05
        # (B_LP_START), which moved summary counts to 18 resolved / 12 partial /
        # 15 blockers while keeping 30 items and 414 vectors.
        # fix03/par03: vectors refreshed 414 -> 474 -> 477 (H3_U03 + H8_U09
        # low-byte vectors; 18 resolved / 12 partial / 15 blockers unchanged).
        self.assertEqual(dossier["summary"]["resolved"], 18)
        self.assertEqual(dossier["summary"]["partial"], 12)
        self.assertEqual(dossier["summary"]["blockers"], 15)
        self.assertEqual(dossier["summary"]["vectors"], 477)
        text = u18["recovered"]
        for token in (
            "UseGrouping=1",
            "0x1411e52f0",
            "0x1411ccb50",
            "+1,234",
            "-2,147,483,648",
            "+ 2,147,483,647",
            "p16_agent45_signed_number_exe_probe.py",
        ):
            self.assertIn(token, text)


class ExeProbeRerunTests(unittest.TestCase):
    def test_probe_rerun_matches_committed_evidence(self) -> None:
        if not DEFAULT_EXE.exists():
            self.skipTest(f"original exe unavailable: {DEFAULT_EXE}")
        has_unicorn = importlib.util.find_spec("unicorn") is not None
        tmp = Path(tempfile.mkdtemp(prefix="p16_agent45_probe_"))
        try:
            out = tmp / "probe.json"
            cmd = [sys.executable, str(PROBE_PATH), "--json", str(out)]
            if has_unicorn:
                cmd.append("--emulate")
            proc = subprocess.run(
                cmd, cwd=REPO_ROOT, capture_output=True, text=True, timeout=180
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("PROBE PASS", proc.stdout)
            fresh = load_json(out)
            committed = load_json(EVIDENCE_PATH)
            self.assertTrue(fresh["ok"])
            self.assertEqual(fresh["errors"], [])
            self.assertEqual(fresh["exe_sha256"], committed["exe_sha256"])
            self.assertEqual(fresh["fingerprints"], committed["fingerprints"])
            self.assertEqual(fresh["byte_anchors"], committed["byte_anchors"])
            self.assertEqual(fresh["literals"], committed["literals"])
            self.assertEqual(fresh["call_targets"], committed["call_targets"])
            if has_unicorn:
                self.assertTrue(fresh["checks"]["emulate_ok"])
                self.assertEqual(
                    fresh["unicorn"]["builder_scenarios"],
                    committed["unicorn"]["builder_scenarios"],
                )
                self.assertEqual(fresh["unicorn"]["failed_ops"], 0)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
