#!/usr/bin/env python3
"""Tests for tools/parity/fix12_agent39_retry_emulation_witness.py.

The probe decodes the original Shipping exe bytes with Capstone and *emulates*
GetRetryOpenLevelOptions 0x144e65a70 / ChallengeCheck 0x144e0c370 /
ShippingDemoFlag 0x144480680 over the cross product of subsystem flag inputs,
then cross-checks the emulated witness table against the host model, agent-22's
probe table and the U16 vectors.

Offline tests validate the committed evidence + canonical hash.  When the
pinned original exe is present (sha256 9c657b78...5aa082) the live probe is
re-run and must reproduce the committed canonical hash byte-for-byte.

Run from the repo root:
  python tests/parity/test_fix12_agent39_retry_emulation_witness.py -v
  python -m unittest tests.parity.test_fix12_agent39_retry_emulation_witness -v
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "parity" / "fix12_agent39_retry_emulation_witness.py"
EVIDENCE = (REPO / "reports" / "evidence" / "fix12" / "agent-39"
            / "retry_emulation_witness.json")
EVIDENCE_TXT = (REPO / "reports" / "evidence" / "fix12" / "agent-39"
                / "retry_emulation_witness.txt")
EVIDENCE_STDOUT = (REPO / "reports" / "evidence" / "fix12" / "agent-39"
                   / "retry_emulation_witness_stdout.txt")
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
PIN_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
PIN_SIZE = 151393064


def load_tool():
    spec = importlib.util.spec_from_file_location("a39_witness", TOOL)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class Fix12Agent39WitnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = load_tool()
        cls.ev = json.loads(EVIDENCE.read_text(encoding="utf-8"))

    def test_evidence_schema_pins_and_totals(self):
        ev = self.ev
        self.assertEqual(ev["schema"], "dgps4.fix12.agent39.retry_emulation_witness/1")
        self.assertEqual(ev["task"], "fix12c")
        self.assertEqual(ev["agent"], 39)
        exe = ev["exe"]
        self.assertEqual(exe["size"], PIN_SIZE)
        self.assertEqual(exe["sha256"], PIN_SHA256)
        self.assertEqual(exe["image_base"], "0x140000000")
        self.assertTrue(exe["size_ok"] and exe["sha256_ok"] and exe["image_base_ok"])
        self.assertEqual(ev["verdict"], "PASS")
        self.assertEqual(ev["problems"], [])
        self.assertEqual((ev["anchors_passed"], ev["anchors_total"]), (19, 19))
        self.assertTrue(all(a["ok"] for a in ev["anchors"]))
        self.assertEqual((ev["related_anchors_passed"], ev["related_anchors_total"]),
                         (18, 18))
        self.assertTrue(all(a["ok"] for a in ev["related_anchors"]))
        self.assertEqual((ev["raw_argument_masking"]["mismatches"],
                          len(ev["raw_argument_masking"]["rows"])), (0, 24))
        self.assertTrue(all(r["match"] for r in ev["raw_argument_masking"]["rows"]))
        self.assertEqual((ev["challenge_check_passed"], ev["challenge_check_total"]),
                         (12, 12))
        self.assertTrue(all(r["match"] for r in ev["challenge_check_emulation"]))
        self.assertEqual(ev["pdata"]["impl"]["begin_va"], "0x144e65a70")
        self.assertEqual(ev["pdata"]["impl"]["end_va"], "0x144e65be6")
        self.assertEqual(ev["pdata"]["challenge_check"]["begin_va"], "0x144e0c370")
        self.assertEqual(ev["pdata"]["thunk"]["begin_va"], "0x144d208e0")
        self.assertIsNone(ev["pdata"]["demo_flag"])
        self.assertEqual(ev["shipping_demo_flag"]["bytes"], "32c0c3")
        self.assertEqual(ev["literals"]["0x14793e968"], "From=Continue?")
        self.assertEqual(ev["literals"]["0x14793e988"], "From=NewGame?")
        self.assertEqual(ev["agent22_crosscheck"]["rows_checked"], 32)
        self.assertEqual(ev["agent22_crosscheck"]["rows_matched"], 32)
        self.assertEqual(ev["agent22_crosscheck"]["emulated_vs_a22_rows_matched"], 32)
        self.assertEqual(ev["agent22_crosscheck"]["mismatches"], [])
        self.assertEqual(ev["u16_vector_crosscheck"]["checked"], 15)
        self.assertEqual(ev["u16_vector_crosscheck"]["matched"], 15)

    def test_canonical_sha_matches_committed_evidence(self):
        ev = self.ev
        self.assertRegex(ev["canonical_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(ev["canonical_sha256"],
                         "4da3f7a7f8ac6564ea3918e9ea4c78e6563643c03ff2967f3854a1f6324940f7")
        self.assertEqual(ev["canonical_sha256"], self.tool.canonical_sha(ev))

    def test_emulation_witness_table_and_precedence(self):
        w = self.ev["emulation_witness"]
        rows = w["rows"]
        self.assertEqual(len(rows), 384)
        self.assertEqual(w["mismatches"], 0)
        self.assertEqual(w["counts"], {"": 33, "From=Continue?": 56,
                                       "From=NewGame?": 295})
        self.assertTrue(all(r["match"] and r["emulated"] == r["model"] for r in rows))
        for r in rows:
            self.assertEqual(r["emulated"], self.tool.host_model(
                r["has_gi"], r["subsystem_present"], r["challenge_flag_3f0"],
                r["continue_flag_1b7"], r["flag_1d4"], r["flag_1b5"],
                r["demo_mode"] == "hook_true"))
            if not r["has_gi"] or not r["subsystem_present"]:
                self.assertEqual(r["emulated"], "From=NewGame?", r)
                continue
            if r["challenge_flag_3f0"] == 1 and r["demo_mode"] == "shipping_bytes":
                self.assertEqual(r["emulated"], "", r)
            if (r["challenge_flag_3f0"] == 2 and r["continue_flag_1b7"] == 1
                    and r["flag_1d4"] == 1 and r["flag_1b5"] == 1
                    and r["demo_mode"] == "shipping_bytes"):
                # Non-1 challenge byte is not challenge; continue wins over blocks.
                self.assertEqual(r["emulated"], "From=Continue?", r)
            if (r["challenge_flag_3f0"] != 1 and r["continue_flag_1b7"] == 0
                    and (r["flag_1d4"] or r["flag_1b5"])
                    and r["demo_mode"] == "shipping_bytes"):
                self.assertEqual(r["emulated"], "", r)
            if (r["challenge_flag_3f0"] == 1 and r["demo_mode"] == "hook_true"):
                # Demo build: ChallengeCheck returns false, then continue/blocks rule.
                expected = ("From=Continue?" if r["continue_flag_1b7"]
                            else ("" if (r["flag_1d4"] or r["flag_1b5"])
                                  else "From=NewGame?"))
                if r["has_gi"] and r["subsystem_present"]:
                    self.assertEqual(r["emulated"], expected, r)

    def test_related_anchors_pin_current_game_level_and_lp(self):
        by_name = {a["name"]: a for a in self.ev["related_anchors"]}
        expect = {
            "ctor_zero_rdi": ("0x144d11472", "33ff"),
            "ctor_current_game_level_1": ("0x144d11474", "c7839c01000001000000"),
            "ctor_lp_maxlp_zero": ("0x144d11683", "4889bb44020000"),
            "apply_level_row_load_lp": ("0x144e05efc", "8b471c"),
            "apply_level_row_store_maxlp": ("0x144e05f04", "898348020000"),
            "apply_level_row_store_lp": ("0x144e05f0d", "898344020000"),
            "reset_core_final_level_cmp": ("0x144e11198", "398f9c010000"),
            "sole_challenge_3f0_writer": ("0x144e134b7", "4088abf0030000"),
            "new_game_clear_block_1d4": ("0x144e133a5", "4088abd4010000"),
            "new_game_write_difficulty": ("0x144e133b8", "888b54020000"),
            "add_battle_xp_read_run_alcohol": ("0x144e0557a", "8b8158020000"),
            "add_battle_xp_zero_ebp": ("0x144e05580", "33ed"),
            "add_battle_xp_zero_run_alcohol": ("0x144e05585", "89a958020000"),
            "add_battle_xp_saturate_intmax": ("0x144e055d0", "0f4cc2"),
            "add_battle_xp_store_total_xp": ("0x144e055d3", "898150020000"),
            "add_battle_xp_apply_level_row_call": ("0x144e0567c", "e8cf070000"),
        }
        for name, (va, raw) in expect.items():
            a = by_name[name]
            self.assertEqual(a["va"], va, name)
            self.assertEqual(a["bytes"], raw, name)
            self.assertTrue(a["ok"], name)

    def test_evidence_text_artifacts_present(self):
        self.assertTrue(EVIDENCE_TXT.exists())
        txt = EVIDENCE_TXT.read_text(encoding="utf-8")
        self.assertIn("anchors=19/19", txt)
        self.assertIn("related_anchors=18/18", txt)
        self.assertIn("raw argument masking rows=24 mismatches=0", txt)
        self.assertTrue(EVIDENCE_STDOUT.exists())
        out = EVIDENCE_STDOUT.read_text(encoding="utf-8")
        self.assertIn("VERDICT: PASS", out)
        self.assertIn("emulation witness rows: 384 mismatches: 0", out)
        self.assertIn("raw argument masking rows: 24 mismatches: 0", out)

    @unittest.skipUnless(DEFAULT_EXE.exists(), "original shipping exe not present")
    def test_live_probe_reproduces_committed_evidence(self):
        with tempfile.TemporaryDirectory() as td:
            proc = subprocess.run(
                [sys.executable, "-X", "utf8", str(TOOL), "--exe", str(DEFAULT_EXE),
                 "--out", td],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                cwd=str(REPO),
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("VERDICT: PASS", proc.stdout)
            fresh = json.loads((Path(td) / "retry_emulation_witness.json")
                               .read_text(encoding="utf-8"))
            self.assertEqual(fresh["canonical_sha256"],
                             self.ev["canonical_sha256"])
            self.assertEqual(fresh["verdict"], "PASS")
            self.assertEqual(fresh["emulation_witness"]["rows"],
                             self.ev["emulation_witness"]["rows"])


if __name__ == "__main__":
    unittest.main()
