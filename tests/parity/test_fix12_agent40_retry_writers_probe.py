#!/usr/bin/env python3
"""Tests for tools/parity/fix12_agent40_retry_writers_probe.py (stdlib unittest only).

Run from the repo root:
  python tests/parity/test_fix12_agent40_retry_writers_probe.py -v
  python -m unittest tests.parity.test_fix12_agent40_retry_writers_probe -v

The committed evidence JSON (reports/evidence/fix12/agent-40/
retry_writers_probe.json) was emitted against the original shipping exe pinned
at sha256 9c657b78...5aa082 (151,393,064 bytes, image base 0x140000000).  CI
without the original cache runs --check-offline to validate the committed
evidence pins, check totals and the static post-reset outcome model; when the
original exe is present the full byte/xref/Capstone check is exercised too.
"""

import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "parity" / "fix12_agent40_retry_writers_probe.py"
EVIDENCE = REPO / "reports" / "evidence" / "fix12" / "agent-40" / "retry_writers_probe.json"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
PIN_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"


def run_tool(args):
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(TOOL), "--repo", str(REPO)] + args,
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )


def load_evidence():
    return json.loads(EVIDENCE.read_text(encoding="utf-8"))


class Fix12RetryWritersProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ev = load_evidence()

    def test_evidence_schema_pins_and_check_totals(self):
        ev = self.ev
        self.assertEqual(ev["schema"], "dgps4.fix12.retry_writers_probe/1")
        self.assertEqual(ev["task"], "fix12")
        self.assertEqual(ev["agent"], 40)
        src = ev["source"]
        self.assertEqual(src["status"], "CHECKED")
        self.assertEqual(src["size"], 151393064)
        self.assertEqual(src["sha256"], PIN_SHA256)
        self.assertEqual(src["image_base"], "0x140000000")
        self.assertTrue(src["size_ok"] and src["sha256_ok"] and src["image_base_ok"])
        self.assertTrue(ev["checks"]["source_pin_ok"])
        self.assertTrue(ev["checks"]["all_ok"])
        self.assertEqual(ev["problems"], [])
        g = ev["checks"]["groups"]
        self.assertEqual((g["named_entries"]["passed"], g["named_entries"]["total"]), (7, 7))
        self.assertEqual((g["byte_anchors"]["passed"], g["byte_anchors"]["total"]), (115, 115))
        self.assertEqual((g["call_checks"]["passed"], g["call_checks"]["total"]), (19, 19))
        self.assertEqual((g["pdata_chunks"]["passed"], g["pdata_chunks"]["total"]), (9, 9))
        self.assertEqual((g["xrefs"]["passed"], g["xrefs"]["total"]), (10, 10))
        for name, grp in g.items():
            self.assertTrue(grp["ok"], name)
            self.assertTrue(all(r["ok"] for r in grp["rows"]), name)
        scan = ev["checks"]["writer_scan"]
        self.assertEqual(scan["status"], "CHECKED")
        self.assertTrue(scan["ok"])
        self.assertEqual(len(scan["functions"]), 10)
        self.assertTrue(all(f["ok"] for f in scan["functions"]))
        self.assertEqual(sum(f["write_count"] for f in scan["functions"]), 50)
        self.assertEqual(sum(f["read_count"] for f in scan["functions"]), 66)
        self.assertRegex(ev["probe_canonical_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(ev["probe_canonical_sha256"],
                         "bf93827b978bdce753f385891ccabf839c34c194dc2bb692143ea198e2d9e2e9")

    def test_named_rdata_entries_and_thunks(self):
        rows = {r["name"]: r for r in self.ev["checks"]["groups"]["named_entries"]["rows"]}
        expected = {
            "AsyncSaveData": ("0x1479193d0", "0x144d1c540", "0x144d1c55e", "0x144e06500"),
            "DeleteSaveData": ("0x147919430", "0x144d1d8a0", "0x144d1d8be", "0x144e09660"),
            "PrepareChallengeContinueFromTitle": ("0x1479199d0", "0x144d26330", "0x144d2634e", "0x144e0df20"),
            "PrepareChallengeNewGameFromTitle": ("0x1479199e0", "0x144d26360", "0x144d2637e", "0x144e0e010"),
            "StartChallengeFromTitle": ("0x147919b90", "0x144d26360", "0x144d2637e", "0x144e0e010"),
            "PrepareNormalContinueFromTitle": ("0x1479199f0", "0x144d26390", "0x144d263ae", "0x144e0e300"),
            "ResetProgressForNewGame": ("0x147919aa0", "0x144d273e0", "0x144d273fe", "0x144e106f0"),
        }
        self.assertEqual(set(rows), set(expected))
        for name, (entry, thunk, call_va, target) in expected.items():
            r = rows[name]
            self.assertEqual(r["entry_va"], entry, name)
            self.assertEqual(r["thunk_va"], thunk, name)
            self.assertEqual(r["call_va"], call_va, name)
            self.assertEqual(r["call_target"], target, name)
            self.assertEqual(r["expected_target"], target, name)
            self.assertEqual(r["name_str"], name, name)
            self.assertEqual(r["thunk_first8_hex"], "40534883ec20488b", name)
        self.assertEqual(rows["StartChallengeFromTitle"]["thunk_va"],
                         rows["PrepareChallengeNewGameFromTitle"]["thunk_va"])

    def test_writer_sites_3f0_only_writer_and_decoys(self):
        model = self.ev["model"]
        writers = {w["va"]: w for w in model["writer_sites"]}
        self.assertEqual(len(model["writer_sites"]), 35)
        self.assertEqual(len(writers), 35)
        # The only pinned writer touching +0x3f0 is 0x144e134b7 (byte=bpl).
        plus3f0 = [w for w in model["writer_sites"] if "3f0" in w["f6_inputs"]]
        self.assertEqual(len(plus3f0), 1)
        w3f0 = plus3f0[0]
        self.assertEqual(w3f0["va"], "0x144e134b7")
        self.assertEqual(w3f0["bytes_hex"], "4088abf0030000")
        self.assertEqual(w3f0["offset"], "0x3f0")
        self.assertEqual(w3f0["action"], "byte=bpl")
        # Key F6 input writers pinned with exact bytes.
        self.assertEqual(writers["0x144e107f5"]["bytes_hex"], "66c787b60100000001")
        self.assertEqual(writers["0x144e107f5"]["offset"], "0x1b6")
        self.assertEqual(writers["0x144e107f5"]["action"], "word=0x0100")
        self.assertEqual(writers["0x144e10866"]["bytes_hex"], "66c787b40100000001")
        self.assertEqual(writers["0x144e10866"]["action"], "word=0x0100")
        self.assertEqual(writers["0x144e0e2a7"]["bytes_hex"], "c683d401000001")
        self.assertEqual(writers["0x144e0eaf5"]["bytes_hex"], "c683d401000001")
        self.assertEqual(writers["0x144e08b02"]["bytes_hex"], "4c89b9b0010000")
        self.assertEqual(writers["0x144e08b02"]["width"], 8)
        self.assertEqual(writers["0x144e10d17"]["bytes_hex"], "6689b7b5010000")
        # Decoy progress-object writes are recorded separately, not as subsystem flags.
        decoys = {d["va"]: d for d in model["decoy_writes"]}
        self.assertEqual(len(model["decoy_writes"]), 15)
        for va, obj in [
            ("0x144e10b63", "[subsystem+0x3d8]+0x1d4"),
            ("0x144e10b8a", "[subsystem+0x3d8]+0x1b4"),
            ("0x144e10975", "[subsystem+0x3d8]+0x1c8"),
            ("0x144e1147b", "[subsystem+0x3d8]+0x1b0"),
            ("0x144e0ea8a", "[subsystem+0x3d8]+0x1b8"),
            ("0x144e066b1", "[subsystem+0x3d8]+0x1c0"),
            ("0x144e0687d", "[subsystem+0x3d8]+0x1d4"),
            ("0x144e06789", "[0x144e09c70()]+0x1b4"),
        ]:
            self.assertIn(va, decoys, va)
            self.assertEqual(decoys[va]["object"], obj, va)
            self.assertNotIn(va, writers, va)
        no_writer = {r["function"] for r in model["no_writer_functions"]}
        self.assertEqual(no_writer, {
            "PrepareChallengeContinue_144e0df20",
            "PrepareChallengeNewGame_144e0e010",
            "PrepareNormalContinue_144e0e300",
            "AsyncSaveData_144e06510",
        })

    def test_byte_anchors_present_for_all_writer_sites(self):
        rows = {r["va"]: r for r in self.ev["checks"]["groups"]["byte_anchors"]["rows"]}
        for w in self.ev["model"]["writer_sites"]:
            self.assertIn(w["va"], rows, w["va"])
            self.assertEqual(rows[w["va"]]["bytes_hex"], w["bytes_hex"], w["va"])
            self.assertTrue(rows[w["va"]]["ok"], w["va"])
        for d in self.ev["model"]["decoy_writes"]:
            self.assertIn(d["va"], rows, d["va"])
            self.assertEqual(rows[d["va"]]["bytes_hex"], d["bytes_hex"], d["va"])
        self.assertEqual(rows["0x144e10727"]["bytes_hex"], "e944e2ffff")
        self.assertEqual(rows["0x144e1152d"]["bytes_hex"], "32c0")
        self.assertEqual(rows["0x144e065af"]["bytes_hex"], "4038abf0030000")
        self.assertEqual(rows["0x144e1356a"]["bytes_hex"], "8b80b4010000")

    def test_xrefs_and_pdata_chunks(self):
        xrefs = {r["target"]: r for r in self.ev["checks"]["groups"]["xrefs"]["rows"]}
        r = xrefs["0x144e13420"]
        self.assertEqual(r["mode"], "exact")
        self.assertEqual(
            [(x["site_va"], x["kind"]) for x in r["found"]],
            [("0x144e0dfe8", "call"), ("0x144e0e049", "call"), ("0x144e0e3c5", "jmp")],
        )
        self.assertEqual(
            [(x["site_va"], x["kind"]) for x in xrefs["0x144e0e970"]["found"]],
            [("0x144e0e055", "call"), ("0x144e10727", "jmp")],
        )
        self.assertEqual(
            [(x["site_va"], x["kind"]) for x in xrefs["0x144e0df20"]["found"]],
            [("0x144d2634e", "call")],
        )
        self.assertEqual(
            [(x["site_va"], x["kind"]) for x in xrefs["0x144e0e010"]["found"]],
            [("0x144d2637e", "call")],
        )
        targets_found = {x["site_va"] for x in xrefs["0x144e106f0"]["found"]}
        self.assertTrue({"0x144d273fe", "0x144e133c1", "0x144e6600d"}.issubset(targets_found))
        targets_found = {x["site_va"] for x in xrefs["0x144e0e300"]["found"]}
        self.assertTrue({"0x144d263ae", "0x144e096b5", "0x144e13383"}.issubset(targets_found))
        targets_found = {x["site_va"] for x in xrefs["0x144e06500"]["found"]}
        self.assertIn("0x144d1c55e", targets_found)
        pdata = {r["function"]: r for r in self.ev["checks"]["groups"]["pdata_chunks"]["rows"]}
        reset = pdata["ResetProgressForNewGame"]
        self.assertTrue(reset["ok"])
        self.assertEqual(len(reset["chunks"]), 9)
        self.assertEqual(reset["chunks"][0]["begin"], "0x144e106f0")
        self.assertEqual(reset["chunks"][-1]["end"], "0x144e1153a")
        delete = pdata["DeleteSaveData_144e09660"]
        self.assertEqual(len(delete["chunks"]), 4)
        self.assertEqual(delete["chunks"][-1]["end"], "0x144e09776")
        set3f0 = pdata["set_challenge_flag_144e13420"]
        self.assertEqual(len(set3f0["chunks"]), 4)
        self.assertTrue(set3f0["chunks"][0]["begin"] == "0x144e13420" and
                        set3f0["chunks"][-1]["end"] == "0x144e13587")

    def test_capstone_writer_audit_write_lists(self):
        scan = {f["function"]: f for f in self.ev["checks"]["writer_scan"]["functions"]}
        self.assertEqual([w["va"] for w in scan["set_challenge_flag_144e13420"]["writes"]],
                         ["0x144e134b7"])
        self.assertEqual(scan["PrepareChallengeContinue_144e0df20"]["write_count"], 0)
        self.assertEqual(scan["PrepareChallengeNewGame_144e0e010"]["write_count"], 0)
        self.assertEqual(scan["PrepareNormalContinue_144e0e300"]["write_count"], 0)
        self.assertEqual(scan["clear_flags_144e08ae0"]["write_count"], 6)
        self.assertEqual(scan["DeleteSaveData_144e09660"]["write_count"], 5)
        self.assertEqual(scan["helper_144e0e090"]["write_count"], 5)
        self.assertEqual(scan["challenge_reset_144e0e970"]["write_count"], 3)
        self.assertEqual([w["va"] for w in scan["challenge_reset_144e0e970"]["writes"]],
                         ["0x144e0ea8a", "0x144e0eaf5", "0x144e0eb0c"])
        reset_writes = {w["va"] for w in scan["ResetProgressForNewGame"]["writes"]}
        self.assertEqual(len(reset_writes), 24)
        self.assertIn("0x144e10c98", reset_writes)
        self.assertIn("0x144e10d17", reset_writes)
        self.assertIn("0x144e10b63", reset_writes)  # decoy progress write audited
        async_writes = [w["va"] for w in scan["AsyncSaveData_144e06510"]["writes"]]
        self.assertEqual(async_writes, ["0x144e066b1", "0x144e066d7", "0x144e0675c",
                                        "0x144e06770", "0x144e06789", "0x144e0687d"])
        self.assertEqual(scan["AsyncSaveData_144e06510"]["expected_write_vas"], async_writes)

    def test_post_reset_outcome_table(self):
        model = self.ev["model"]
        self.assertEqual(model["outcome_counts"],
                         {"": 8, "From=NewGame?": 6, "From=Continue?": 2})
        rows = {r["case"]: r for r in model["outcome_table"]}
        self.assertEqual(len(rows), 16)

        r = rows["challenge_reset_clears_and_sets_1d4"]
        self.assertTrue(r["reset_returned"])
        self.assertEqual(r["reset_path"], "challenge_reset_0x144e0e970")
        self.assertEqual(r["f6_result"], "")
        for k, v in {"3f0": 1, "1b4": 0, "1b5": 0, "1b6": 0, "1b7": 0,
                     "1b8": 0, "1c0": 0, "1c8": 0, "1d4": 1, "41c": 0, "41a": 1}.items():
            self.assertEqual(r["flags_after"][k], v, k)

        r = rows["challenge_reset_progress_null_guard"]
        self.assertFalse(r["reset_returned"])
        self.assertEqual(r["reset_path"], "challenge_reset_guard_fail_0x144e0eb34")
        self.assertEqual(r["f6_result"], "")

        r = rows["early_exit_418"]
        self.assertFalse(r["reset_returned"])
        self.assertEqual(r["reset_path"], "early_exit_0x144e1152d")
        self.assertEqual(r["f6_result"], "From=NewGame?")

        r = rows["early_exit_418_prior_continue"]
        self.assertEqual(r["f6_result"], "From=Continue?")
        self.assertEqual(r["reset_path"], "early_exit_0x144e1152d")

        r = rows["early_exit_419_prior_1d4"]
        self.assertEqual(r["f6_result"], "")

        r = rows["save_1b0_bounds_ok"]
        self.assertEqual(r["reset_path"], "save_state_1b0_e090_ok")
        self.assertEqual(r["f6_result"], "")
        self.assertEqual((r["flags_after"]["1d4"], r["flags_after"]["41c"],
                          r["flags_after"]["41a"]), (1, 1, 1))
        self.assertEqual((r["flags_after"]["1b6"], r["flags_after"]["1b7"]), (0, 0))

        r = rows["save_1b0_bounds_fail"]
        self.assertEqual(r["reset_path"], "save_state_1b0_e090_bounds_fail")
        self.assertEqual(r["f6_result"], "From=NewGame?")
        self.assertEqual((r["flags_after"]["1d4"], r["flags_after"]["1b5"]), (0, 0))
        self.assertEqual(r["e090_applied"], False)

        self.assertEqual(rows["save_1b0_bounds_fail_prior_1b5"]["f6_result"], "")
        self.assertEqual(rows["save_1b0_bounds_fail_prior_1d4"]["f6_result"], "")

        r = rows["continue_accept_tag_clear"]
        self.assertEqual(r["reset_path"], "continue_accept_0x144e107e0")
        self.assertEqual(r["f6_result"], "From=Continue?")
        self.assertEqual((r["flags_after"]["1b6"], r["flags_after"]["1b7"],
                          r["flags_after"]["1d4"], r["flags_after"]["1b5"],
                          r["flags_after"]["1b8"], r["flags_after"]["1c8"]),
                         (0, 1, 0, 0, 0, 0))

        for name in ("continue_tag_10200000_blocked", "continue_tag_00200000_blocked",
                     "continue_skipped_1c8_null", "chunkB_1b4_zero_clears_1b5_1b6"):
            r = rows[name]
            self.assertEqual(r["reset_path"], "chunkB_1b4_zero", name)
            self.assertEqual(r["f6_result"], "From=NewGame?", name)

        r = rows["chunkB_1b4_nonzero_sets_1b5"]
        self.assertEqual(r["reset_path"], "chunkB_1b4_nonzero")
        self.assertEqual(r["f6_result"], "")
        self.assertEqual((r["flags_after"]["1b4"], r["flags_after"]["1b5"],
                          r["flags_after"]["1b7"], r["flags_after"]["1d4"],
                          r["flags_after"]["41c"]), (0, 1, 0, 0, 1))
        # +0x3f0 is never written by ResetProgressForNewGame.
        for r in model["outcome_table"]:
            init = r["inputs"]["flags"].get("3f0", 0)
            self.assertEqual(r["flags_after"]["3f0"], init)
            if init:
                self.assertEqual(r["flags_after"]["3f0"], init)
                self.assertEqual(r["f6_result"], "")
            else:
                self.assertEqual(r["flags_after"]["3f0"], 0)

    def test_offline_check_without_exe(self):
        proc = run_tool(["--check-offline", str(EVIDENCE), "--quiet"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OFFLINE CHECK PASS", proc.stdout)
        self.assertIn("named_entries=7/7 byte_anchors=115/115 call_checks=19/19 "
                      "pdata_chunks=9/9 xrefs=10/10 outcome_rows=16", proc.stdout)

    def test_skip_exe_generation_is_deterministic(self):
        a = run_tool(["--skip-exe"])
        b = run_tool(["--skip-exe"])
        self.assertEqual(a.returncode, 0, a.stdout + a.stderr)
        self.assertEqual(b.returncode, 0, b.stdout + b.stderr)
        self.assertEqual(a.stdout, b.stdout)
        self.assertIn("exe: SKIPPED", a.stdout)
        self.assertIn("writer_sites=35 decoy_writes=15 outcome_rows=16", a.stdout)

    def test_full_exe_check_when_original_available(self):
        exe = Path(os.environ.get("DG_ORIGINAL_EXE", str(DEFAULT_EXE)))
        if not exe.exists():
            self.skipTest("original shipping exe not present (set DG_ORIGINAL_EXE "
                          "or run bin/ps4-fetch.py ensure)")
        proc = run_tool(["--exe", str(exe), "--check", str(EVIDENCE)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("CHECK PASS", proc.stdout)
        self.assertIn("named_entries=7/7 byte_anchors=115/115 call_checks=19/19 "
                      "pdata_chunks=9/9 xrefs=10/10", proc.stdout)
        self.assertIn("writer_scan=CHECKED(10/10)", proc.stdout)
        self.assertIn(f"probe_canonical_sha256={self.ev['probe_canonical_sha256']}", proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
