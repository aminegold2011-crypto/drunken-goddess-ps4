#!/usr/bin/env python3
"""fix12 / agent-40: tests for the original-exe IsFamOverkill player-busted gate probe.

Pins the committed derived evidence reports/evidence/fix12/agent-40/
isfamoverkill_exe_probe.json (original UE5.8 Shipping exe, sha256 9c657b78...)
and the invariants proving that:
  * IsFamOverkill 0x144df26b0 returns true only when Fam excess >=
    max(1, Rule.OverkillAlcoholMargin default 10) AND the Player DrinkerStatus
    byte[+0x120] is 0 (0x144df273c cmp byte ptr [rdx+0x120],0 -> dl=1 ->
    0x144df2763 test dl,dl; jne return false);
  * IsBusted 0x144cf8d30 reads the same byte[+0x120];
  * CalcVictoryCoinReward 0x144ded2b0 calls IsFamOverkill @0x144ded350 and only
    adds max(0, Rule[+0xf0] default 5) * excess to base when it returns true;
  * exactly four direct call sites of IsFamOverkill exist in .text.

When the original shipping exe is present (DG_ORIGINAL_EXE or the cache path)
the tool is re-run and its JSON must match the committed evidence byte-for-byte.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOL = os.path.join(ROOT, "tools", "parity", "fix12_agent40_isfamoverkill_exe_probe.py")
EVIDENCE = os.path.join(ROOT, "reports", "evidence", "fix12", "agent-40",
                        "isfamoverkill_exe_probe.json")
PIN_EVIDENCE_SHA256 = "325f3f21d4b888ac8b9d1c010fd7a88dda7cd19ad073dd011ef5829bf61ff885"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)


class IsFamOverkillProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = Path(EVIDENCE).read_bytes()
        cls.ev = json.loads(cls.raw.decode("utf-8"))

    def test_evidence_pin(self):
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(), PIN_EVIDENCE_SHA256)
        self.assertEqual(self.ev["schema"], "dgps4.fix12_agent40.isfamoverkill_exe_probe/1")

    def test_source_metadata(self):
        src = self.ev["source"]
        self.assertEqual(
            src["sha256"],
            "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082")
        self.assertEqual(src["size"], 151393064)
        self.assertEqual(src["image_base"], "0x140000000")
        self.assertTrue(src["sha256_ok"] and src["size_ok"] and src["image_base_ok"])

    def test_all_checks_pass(self):
        checks = self.ev["checks"]
        self.assertTrue(checks["all_ok"])
        self.assertEqual(checks["passed"], checks["total"])
        self.assertEqual(checks["total"], 32)
        failed = [c["id"] for c in checks["items"] if not c["ok"]]
        self.assertEqual(failed, [])

    def test_player_busted_gate_anchors(self):
        by_id = {a["id"]: a for a in self.ev["anchors"]}
        for aid in (
            "player_status_busted_byte_120",
            "busted_flag_dl_1",
            "excess_ge_margin",
            "busted_returns_false",
            "return_true_al_1",
            "is_busted_reads_byte_120",
        ):
            self.assertTrue(by_id[aid]["ok"], aid)
        self.assertEqual(by_id["player_status_busted_byte_120"]["va"], "0x144df273c")
        self.assertEqual(by_id["busted_returns_false"]["va"], "0x144df2763")
        self.assertEqual(by_id["is_busted_reads_byte_120"]["va"], "0x144cf8d45")

    def test_calc_victory_coin_reward_gate(self):
        by_id = {a["id"]: a for a in self.ev["anchors"]}
        self.assertTrue(by_id["coin_calls_is_fam_overkill"]["ok"])
        self.assertEqual(by_id["coin_calls_is_fam_overkill"]["va"], "0x144ded350")
        self.assertTrue(by_id["coin_skip_path_no_bonus"]["ok"])
        fn = self.ev["functions"]["calc_victory_coin_reward"]
        self.assertEqual(fn["va"], "0x144ded2b0")
        self.assertIn("0x144ded350: call 0x144df26b0", fn["disasm"])

    def test_four_call_sites(self):
        callers = self.ev["callers"]
        self.assertEqual(len(callers), 4)
        got = [(c["site"], c["func_start"], c["role"]) for c in callers]
        self.assertEqual(
            got,
            [
                ("0x144d2398e", "0x144d23970", "kismet_predicate_thunk"),
                ("0x144d9156e", "0x144d91550", "bool_wrapper"),
                ("0x144ded350", "0x144ded2b0", "calc_victory_coin_reward"),
                ("0x144df7f66", "0x144df7ef0", "composite_predicate"),
            ],
        )

    def test_recovered_semantics_wording(self):
        sem = self.ev["recovered_semantics"]
        self.assertIn("byte[+0x120] == 0", sem["is_fam_overkill"])
        self.assertIn("IsFamOverkill", sem["player_busted_gate"])

    def test_port_mapping_final_tree(self):
        m = self.ev["port_mapping"]
        self.assertEqual(
            m["parallel_review_fix_commit_a21"],
            "9480e9de66a362864a38d482985e098c8a453f2c")
        self.assertEqual(
            m["integrated_final_tree_fix_commit_a16"],
            "d899995c16333df7feeb72f615cb2808e8052c93")
        self.assertEqual(
            m["final_source_tree"],
            "168120a5f6b9ec46497091e4d248b481722fbfdc")
        self.assertIn("byte_0x120", m["superseded_owner_tree_af2ddd78_defect"])

    def test_live_exe_reproduces_evidence(self):
        exe = Path(os.environ.get("DG_ORIGINAL_EXE", str(DEFAULT_EXE)))
        if not exe.exists():
            self.skipTest("original shipping exe not present (set DG_ORIGINAL_EXE "
                          "or run bin/ps4-fetch.py ensure)")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "probe.json"
            proc = subprocess.run(
                [sys.executable, "-X", "utf8", TOOL, "--exe", str(exe), "--out", str(out)],
                capture_output=True, text=True, cwd=ROOT)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("32/32 checks passed", proc.stdout)
            self.assertEqual(out.read_bytes(), self.raw)


if __name__ == "__main__":
    unittest.main()
