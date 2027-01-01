#!/usr/bin/env python3
"""Tests for the p16 agent-28 search U02/C09 static provenance probe.

Run directly (stdlib only):
  python tests/rev/test_p16_agent28_search_provenance_probe.py
or:
  python -m unittest discover -s tests/rev -p 'test_p16_agent28_*provenance*.py' -v

The committed evidence JSON is always validated.  When the original shipping
executable is present locally, the probe is also re-run with --expect-json to
prove the evidence is byte-for-byte reproducible from the exe.
"""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROBE = ROOT / "tools/rev/p16_agent28_search_provenance_probe.py"
EVIDENCE = ROOT / "analysis/rev/p16_agent28_search_provenance_probe.json"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)


class P16Agent28SearchProvenanceProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))

    def test_schema_exe_and_all_checks_pass(self) -> None:
        e = self.evidence
        self.assertEqual(e["schema"], "dgps4.p16.agent28.search_provenance.v1")
        self.assertEqual(e["generator"], "tools/rev/p16_agent28_search_provenance_probe.py")
        self.assertEqual(e["exe"]["size"], 151393064)
        self.assertEqual(
            e["exe"]["sha256"],
            "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        )
        self.assertEqual(e["exe"]["image_base"], "0x140000000")
        checks = e["checks"]
        self.assertEqual(len(checks), 81)
        self.assertTrue(all(c["ok"] for c in checks))
        self.assertEqual(e["result"], {
            "pass": True,
            "checks_total": 81,
            "checks_passed": 81,
            "failed": [],
        })
        self.assertEqual(
            {c["kind"] for c in checks},
            {"bytes", "exe", "import", "must_zero", "rel32", "rip_target", "string"},
        )

    def test_param3_is_biswon_chain_anchors(self) -> None:
        checks = {c["id"]: c for c in self.evidence["checks"]}
        # ByWin passes dl=1, ByLose passes edx=0 into 0x144e175b0.
        self.assertEqual(checks["win_mov_dl_one"]["actual"], "b201")
        self.assertEqual(checks["lose_xor_edx"]["actual"], "33d2")
        # OnResult forwards bIsWon through 0x144e2e4e0 into Build 0x144e2a3f0.
        self.assertEqual(checks["onresult_calls_finish"]["actual"], "0x144e2e4e0")
        self.assertEqual(checks["finish_calls_build"]["actual"], "0x144e2a3f0")
        self.assertEqual(checks["build_calls_draw"]["actual"], "0x144e2c080")
        self.assertEqual(checks["build_rand_import"]["actual"], "api-ms-win-crt-utility-l1-1-0.dll!rand")
        self.assertEqual(checks["build_rand_import"]["actual_slot"], "0x1468f2e28")
        # Resumed path never rebuilds; Blueprint thunks and ResumeFromSave mapped.
        self.assertEqual(checks["onresult_resumed_restore"]["actual"], "0x144e357c0")
        self.assertEqual(checks["bp_finish_calls_finish"]["actual"], "0x144e2e4e0")
        self.assertEqual(checks["resume_calls_start"]["actual"], "0x144e200f0")
        self.assertEqual(checks["bp_start_calls_start"]["actual"], "0x144e200f0")
        chain = self.evidence["chains"]["param3_provenance"]
        joined = "\n".join(chain["steps"])
        for token in ("ByWin", "ByLose", "bIsWon", "0x144e357c0", "ResumeFromSave"):
            self.assertIn(token, joined)
        self.assertIn("Win -> 1, Lose -> 0", chain["result"])

    def test_c09_fixed_branch_is_must_zero(self) -> None:
        e = self.evidence
        checks = {c["id"]: c for c in e["checks"]}
        self.assertEqual(checks["c09_srand_import"]["actual_slot"], "0x1468f2e40")
        self.assertEqual(checks["c09_srand_import"]["actual"],
                         "api-ms-win-crt-utility-l1-1-0.dll!srand")
        self.assertEqual(checks["c09_global_store_target"]["actual"], "0x14880857c")
        for cid in (
            "c09_r15_zero_at_fixed_branch",
            "c09_r15_zero_at_mov_edi",
            "c09_r15_zero_at_srand",
        ):
            self.assertTrue(checks[cid]["actual"])
        cfg = e["cfg"]
        self.assertEqual(cfg["must_zero_at_targets"], {
            "0x144468870": True,
            "0x144468873": True,
            "0x144468878": True,
        })
        self.assertEqual(cfg["function_start"], "0x1444679b0")
        self.assertEqual(cfg["reachable_instructions"], 2684)
        self.assertEqual(cfg["zero_nodes"], 1425)
        self.assertEqual(cfg["total_nodes"], 2684)
        self.assertEqual(
            cfg["in_r15_zero_sha256"],
            "2d1c60523efe80ce9404d8537749fe976eb4c6f7a89f29c93e6aa13adb29b54e",
        )
        self.assertEqual(checks["c09_string_fixedseed"]["actual"], "FixedSeed")
        self.assertEqual(checks["c09_string_deterministic"]["actual"], "Deterministic")
        self.assertEqual(checks["c09_string_usefixedtimestep"]["actual"], "UseFixedTimeStep")
        chain = "\n".join(e["chains"]["c09_fixed_seed"]["steps"])
        for token in ("srand", "0x14880857c", "0x144468826", "QueryPerformanceCounter", "r15d == 0"):
            self.assertIn(token, chain)

    def test_probe_evidence_is_reproducible(self) -> None:
        if not DEFAULT_EXE.is_file():
            self.skipTest(f"original exe not present at {DEFAULT_EXE}")
        proc = subprocess.run(
            [
                sys.executable,
                str(PROBE),
                "--expect-json",
                str(EVIDENCE),
                "--check",
                "--quiet",
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertIn("[PASS]", proc.stdout)

    def test_evidence_sha256_matches_docs(self) -> None:
        import hashlib

        raw = EVIDENCE.read_bytes()
        self.assertEqual(len(raw), 24249)
        self.assertEqual(
            hashlib.sha256(raw).hexdigest(),
            "600c5e0d13f55acf142a2ab020c7e1ec4621d629b69309fab53e25a09ef38f47",
        )
        doc = (ROOT / "docs/gameplay/search_rules_recovered.md").read_text(encoding="utf-8")
        self.assertIn("600c5e0d13f55acf142a2ab020c7e1ec4621d629b69309fab53e25a09ef38f47", doc)


if __name__ == "__main__":
    unittest.main(verbosity=2)
