#!/usr/bin/env python3
"""Regression tests for the p41 / agent-11 SearchMode/Soul outer glue evidence.

Validates the committed artifacts produced by the deterministic tools in
``tools/rev`` and reproduces them against the original shipping exe when it is
present on the host:

* ``analysis/rev/p41_agent11_bytefacts.json`` - raw PE/.pdata + Capstone probe
  (``tools/rev/p41_agent11_probe.py``): 20 functions, 95 instruction anchors,
  58 direct call/jmp edges, 2 RIP-relative targets, 6 raw-byte checks.
* ``analysis/rev/p41_agent11_vectors.json`` - Unicorn execution of the real
  shipping-exe function bodies (``tools/rev/p41_agent11_emu.py``): 58 vectors
  across 9 groups.

Run from the repository root:

    python tests/rev/test_p41_agent11_outer_glue.py -v

The reproduction tests skip cleanly when the original exe or the
``pefile``/``capstone``/``unicorn`` packages are unavailable; artifact checks
always run.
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
REPO_ROOT = HERE.parents[1]
BYTEFACTS = REPO_ROOT / "analysis" / "rev" / "p41_agent11_bytefacts.json"
VECTORS = REPO_ROOT / "analysis" / "rev" / "p41_agent11_vectors.json"
EMU_TOOL = REPO_ROOT / "tools" / "rev" / "p41_agent11_emu.py"
PROBE_TOOL = REPO_ROOT / "tools" / "rev" / "p41_agent11_probe.py"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064

CORE_FUNCTIONS = {
    "searchmode_HandleSoulAcquired_impl": (0x144E1A700, 45),
    "searchmode_HandleSoulAcquired_wrapper": (0x144D22950, 34),
    "searchmode_RefreshSoulInteractPoints_impl": (0x144E1CF00, 116),
    "searchmode_RefreshSoulInteractPoints_wrapper": (0x144D26590, 7),
    "soul_HandleSearchStarted_impl": (0x144E2E4E0, 169),
    "soul_HandleSearchStarted_wrapper": (0x144D22860, 35),
    "soul_GetSearchAssignments_impl": (0x144E2DE00, 182),
    "soul_GetSearchAssignments_wrapper": (0x144D20BB0, 35),
    "soul_ClearSearchAssignments_thunk": (0x144E2A9B0, 1),
    "soul_ClearSearchAssignments_body": (0x144E2A9C0, 470),
    "soul_ClearSearchAssignments_wrapper": (0x144D1D5D0, 7),
    "soul_FindSoulByID_impl": (0x144E2D440, 27),
    "soul_FindSoulByID_wrapper": (0x144D1E090, 38),
    "helper_RebuildSoulDataMaps": (0x144E29DA0, 411),
    "helper_get_soul_subsystem": (0x144E1A3C0, 49),
    "helper_get_progress_144e1a2a0": (0x144E1A2A0, 49),
    "helper_SoulAvailableGate": (0x144E2A800, 33),
    "helper_EraseAssignedSoul": (0x144E343C0, 65),
    "helper_MakeInteractPointData": (0x144E2EE00, 247),
    "helper_DemoBuild_stub": (0x144480680, 2),
}

GROUP_EXPECTED = {
    "helper_SoulAvailableGate": (8, 8),
    "helper_EraseAssignedSoul": (5, 5),
    "searchmode_HandleSoulAcquired": (8, 8),
    "searchmode_RefreshSoulInteractPoints": (10, 10),
    "soul_GetSearchAssignments": (5, 5),
    "soul_HandleSearchStarted": (9, 9),
    "soul_ClearSearchAssignments": (4, 4),
    "soul_FindSoulByID": (6, 6),
    "helper_RebuildSoulData": (3, 3),
}


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


class TestBytefacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bf = _load(BYTEFACTS)

    def test_schema_and_source_of_truth(self):
        bf = self.bf
        self.assertEqual(bf["schema"], "p41_agent11_bytefacts/v1")
        self.assertEqual(bf["task"], "p41")
        self.assertEqual(bf["agent"], "agent-11")
        self.assertEqual(bf["branch"], "agent-11/help-p41")
        sot = bf["source_of_truth"]
        self.assertEqual(sot["exe_sha256"], EXE_SHA256)
        self.assertEqual(sot["exe_size"], EXE_SIZE)
        self.assertEqual(sot["image_base"], "0x140000000")

    def test_counts_and_checks(self):
        bf = self.bf
        counts = bf["counts"]
        self.assertEqual(counts["functions"], 20)
        self.assertEqual(counts["anchors"], 95)
        self.assertEqual(counts["edges"], 58)
        self.assertEqual(counts["rip_targets"], 2)
        self.assertEqual(counts["checks"], 6)
        self.assertEqual(counts["checks_passed"], 6)
        self.assertEqual(counts["checks_failed"], 0)
        self.assertEqual(len(bf["functions"]), 20)
        self.assertEqual(len(bf["anchors"]), 95)
        self.assertEqual(len(bf["edges"]), 58)
        self.assertEqual(len(bf["rip_targets"]), 2)
        self.assertTrue(bf["all_checks_passed"])
        self.assertTrue(all(c["ok"] for c in bf["checks"]))
        self.assertEqual(
            {c["name"] for c in bf["checks"]},
            {
                "exe_size",
                "exe_sha256",
                "anchor_instructions",
                "direct_edges",
                "rip_targets",
                "demobuild_stub_bytes",
            },
        )

    def test_core_functions_present(self):
        funcs = self.bf["functions"]
        for name, (va, insns) in CORE_FUNCTIONS.items():
            self.assertIn(name, funcs)
            f = funcs[name]
            self.assertEqual(f["va"], va, name)
            self.assertEqual(f["instruction_count"], insns, name)
            self.assertEqual(len(f["entry_sha256_32"]), 64, name)

    def test_out_of_scope_functions_absent(self):
        # This slice intentionally excludes peer-owned bodies.
        excluded = {
            "searchmode_HandleInteractPointRewardRejected_impl",
            "searchmode_RefreshKeyItemDisplays_impl",
            "helper_HasKeyItem",
            "helper_FindWeakEntry",
            "helper_RewardRejectedCallback",
        }
        self.assertTrue(excluded.isdisjoint(self.bf["functions"]))

    def test_key_anchors_and_edges(self):
        anchors = {a["name"]: a for a in self.bf["anchors"]}
        self.assertEqual(anchors["HSA_tail_refresh"]["normalized"], "jmp 0x144e1cf00")
        self.assertEqual(anchors["HSA_tail_refresh"]["bytes"], "e954270000")
        self.assertEqual(anchors["DEMO_stub"]["normalized"], "xor al, al")
        self.assertEqual(anchors["DEMO_stub"]["bytes"], "32c0")
        self.assertEqual(anchors["GSA_count_calc"]["normalized"], "mov r8d, dword ptr [rcx+0x148]")
        self.assertEqual(anchors["GSA_holes_sub"]["normalized"], "sub r8d, dword ptr [rcx+0x174]")
        self.assertEqual(anchors["CSA_thunk"]["normalized"], "jmp 0x144e2a9c0")
        self.assertEqual(anchors["LOOKUP_flag3c0"]["bytes"], "80b9c003000000")
        self.assertEqual(anchors["LOOKUP_demobuild"]["normalized"], "call 0x144480680")
        self.assertEqual(anchors["LOOKUP_rebuild_call"]["normalized"], "call 0x144e29da0")
        self.assertEqual(anchors["LOOKUP_map_base"]["normalized"], "lea rcx, [rsi+0x320]")
        self.assertEqual(anchors["REBUILD_set_c3c0"]["bytes"], "c681c003000001")
        self.assertEqual(anchors["REBUILD_map1_base"]["normalized"], "lea rdi, [rsi+0x320]")
        self.assertEqual(anchors["REBUILD_map2_base"]["normalized"], "add rsi, 0x370")
        self.assertEqual(anchors["REBUILD_insert_soul_call"]["normalized"], "call 0x144e27c80")
        self.assertEqual(anchors["REBUILD_insert_key_call"]["normalized"], "call 0x144e27c80")
        self.assertEqual(anchors["REBUILD_ret"]["normalized"], "ret")
        self.assertTrue(all(a["ok"] for a in self.bf["anchors"]))

        edges = {e["name"]: e for e in self.bf["edges"]}
        self.assertEqual(edges["HSA_tail_refresh"]["expected_target"], 0x144E1CF00)
        self.assertEqual(edges["HSA_tail_refresh"]["expected_mnemonic"], "jmp")
        self.assertEqual(edges["HSS_build"]["expected_target"], 0x144E2A3F0)
        self.assertEqual(edges["CSA_tail"]["expected_target"], 0x1414D0A20)
        self.assertEqual(edges["LOOKUP_rebuild"]["expected_target"], 0x144E29DA0)
        self.assertEqual(edges["LOOKUP_map_find"]["expected_target"], 0x144C67FE0)
        self.assertEqual(edges["REBUILD_add_soul"]["expected_target"], 0x144E27C80)
        self.assertEqual(edges["REBUILD_add_key"]["expected_target"], 0x144E27C80)
        self.assertEqual(edges["WRAP_HSA->impl"]["expected_target"], 0x144E1A700)
        self.assertEqual(edges["WRAP_RSIP->impl"]["expected_target"], 0x144E1CF00)
        self.assertEqual(edges["WRAP_FINDSOUL->impl"]["expected_target"], 0x144E2D440)
        self.assertEqual(edges["WRAP_CSA->thunk"]["expected_target"], 0x144E2A9B0)
        self.assertEqual(edges["THUNK_CSA->body"]["expected_target"], 0x144E2A9C0)
        self.assertTrue(all(e["ok"] for e in self.bf["edges"]))

        rips = {r["name"]: r for r in self.bf["rip_targets"]}
        for name in ("REBUILD_gc_global_soul_map", "REBUILD_gc_global_key_map"):
            self.assertTrue(rips[name]["ok"], name)
            self.assertEqual(rips[name]["actual_target"], 0x1489189C0)

    def test_tools_present(self):
        self.assertTrue(PROBE_TOOL.is_file())
        self.assertTrue(EMU_TOOL.is_file())


class TestVectors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vec = _load(VECTORS)
        cls.bf = _load(BYTEFACTS)
        cls.by_id = {v["id"]: v for v in cls.vec["vectors"]}

    def test_schema_and_summary(self):
        vec = self.vec
        self.assertEqual(vec["schema"], "p41_agent11_vectors/v1")
        self.assertEqual(vec["task"], "p41")
        self.assertEqual(vec["agent"], "agent-11")
        self.assertEqual(vec["branch"], "agent-11/help-p41")
        self.assertEqual(vec["source_of_truth"]["exe_sha256"], EXE_SHA256)
        self.assertEqual(vec["source_of_truth"]["exe_size"], EXE_SIZE)
        self.assertEqual(vec["emulator"]["name"], "unicorn")
        s = vec["summary"]
        self.assertTrue(vec["all_passed"])
        self.assertEqual(s["vectors"], 58)
        self.assertEqual(s["passed"], 58)
        self.assertEqual(s["failed"], 0)
        self.assertEqual(set(s["groups"]), set(GROUP_EXPECTED))
        for g, (total, passed) in GROUP_EXPECTED.items():
            self.assertEqual(s["groups"][g]["vectors"], total, g)
            self.assertEqual(s["groups"][g]["passed"], passed, g)

    def test_unique_ids_and_all_checks_pass(self):
        ids = [v["id"] for v in self.vec["vectors"]]
        self.assertEqual(len(ids), 58)
        self.assertEqual(len(set(ids)), 58)
        for v in self.vec["vectors"]:
            self.assertTrue(v["passed"], v["id"])
            self.assertTrue(v["checks"], v["id"])
            self.assertTrue(all(c["ok"] for c in v["checks"]), v["id"])
            self.assertGreater(v["insns_executed"], 0, v["id"])
            for k, exp_v in v["expected"].items():
                if isinstance(exp_v, str) and exp_v.startswith("<"):
                    continue
                if k in v["actual"]:
                    self.assertEqual(v["actual"][k], exp_v, "%s.%s" % (v["id"], k))

    def test_function_vas_exist_in_bytefacts(self):
        bf_vas = {f["va"] for f in self.bf["functions"].values()}
        for v in self.vec["vectors"]:
            self.assertIn(int(v["function_va"], 16), bf_vas, v["id"])

    def test_handle_soul_acquired_vectors(self):
        v2 = self.by_id["HSA_2_match_erases_slot"]
        self.assertEqual(v2["hook_call_counts"].get("0x141210590"), 1)
        self.assertEqual(v2["hook_call_counts"].get("0x144e1cf00"), 1)
        checks = {c["name"]: c for c in v2["checks"]}
        self.assertEqual(checks["assignment_bucket_unlinked"]["actual"], 0xFFFFFFFF)
        v8 = self.by_id["HSA_8_tail_refresh_end_to_end"]
        self.assertEqual(v8["hook_call_counts"]["0x144e1a3c0"], 2)
        self.assertEqual(v8["hook_call_counts"]["0x141504aa0"], 3)
        self.assertEqual(v8["hook_call_counts"]["0x141210590"], 1)
        self.assertEqual(v8["hook_call_counts"]["0x144e2d440"], 1)
        self.assertEqual(v8["hook_call_counts"]["0x1418274d0"], 1)
        self.assertNotIn("0x144e1cf00", v8["hook_call_counts"])

    def test_refresh_soul_interact_points_vectors(self):
        v5 = self.by_id["RSIP_5_gate_false_negative_cap_frees"]
        self.assertEqual(v5["actual"]["free_clear_calls"], "0x1")
        self.assertEqual(v5["actual"]["display_cap"], -1)
        v7 = self.by_id["RSIP_7_single_existing_valid_kept"]
        self.assertEqual(v7["actual"]["src_lookup_calls"], "0x1")
        self.assertEqual(v7["actual"]["make_data_calls"], "0x0")
        self.assertEqual(v7["actual"]["free_old_calls"], "0x0")
        v10 = self.by_id["RSIP_10_replace_source_null_keeps_array"]
        self.assertEqual(v10["actual"]["src_lookup_calls"], "0x2")
        self.assertEqual(v10["hook_call_counts"], {"0x144e1a3c0": 1, "0x141504aa0": 1, "0x144e2d440": 2})

    def test_gate_and_erase_vectors(self):
        self.assertEqual(self.by_id["GATE_3_repeatable_true"]["actual"]["al"], "0x1")
        self.assertNotIn("0x1418274d0", self.by_id["GATE_3_repeatable_true"]["hook_call_counts"])
        self.assertEqual(self.by_id["GATE_7_count_two_false"]["actual"]["al"], "0x0")
        self.assertEqual(self.by_id["GATE_1_source_null"]["hook_call_counts"], {"0x144e2d440": 1})
        self.assertEqual(self.by_id["ERASE_1_match_unlinks_bucket"]["actual"]["remove_calls"], "0x1")
        self.assertEqual(self.by_id["ERASE_2_id_mismatch_noop"]["actual"]["remove_calls"], "0x0")
        self.assertEqual(self.by_id["ERASE_4_count_equals_free_count_noop"]["actual"]["remove_calls"], "0x0")

    def test_get_search_assignments_vectors(self):
        v3 = self.by_id["GSA_3_one_live_entry_copied"]
        self.assertEqual(v3["hook_call_counts"], {"0x1411400d0": 1})
        v4 = self.by_id["GSA_4_two_live_entries_in_index_order"]
        self.assertEqual(v4["hook_call_counts"], {"0x1411400d0": 1})
        self.assertEqual(
            v4["actual"]["entries"],
            [{"key": "0x1", "value": "0xaaaa"}, {"key": "0x9", "value": "0xbbbb"}],
        )
        checks = {c["name"]: c for c in v4["checks"]}
        self.assertEqual(checks["reserve_elem_size"]["actual"], 12)
        self.assertEqual(checks["reserve_count_equals_available"]["actual"], 2)
        self.assertEqual(checks["reserve_arg5_zero"]["actual"], 0)
        self.assertEqual(self.by_id["GSA_1_empty_map_zeroes_output"]["actual"]["count"], "0x0")
        self.assertEqual(self.by_id["GSA_5_external_bitset_buffer"]["actual"]["count"], "0x1")

    def test_handle_search_started_vectors(self):
        v6 = self.by_id["HSS_6_missing_key_item_granted"]
        self.assertEqual(v6["actual"]["grant_calls"], "0x1")
        checks = {c["name"]: c for c in v6["checks"]}
        self.assertEqual(checks["grant_args"]["actual"], [checks["grant_args"]["expected"][0], 0x7777])
        v8 = self.by_id["HSS_8_two_subentries_duplicate_id_granted_once"]
        self.assertEqual(v8["actual"]["grant_calls"], "0x1")
        self.assertEqual(v8["actual"]["resolve_calls"], "0x2")
        v1 = self.by_id["HSS_1_start_false_clears_and_builds"]
        self.assertEqual(v1["actual"]["build_param2"], "0x0")
        v9 = self.by_id["HSS_9_build_output_pointer_freed"]
        self.assertEqual(v9["actual"]["free_1411c4430_calls"], "0x2")
        self.assertEqual(self.by_id["HSS_2_progress_null_skips_level_scan"]["actual"]["asset_calls"], "0x0")

    def test_clear_search_assignments_vectors(self):
        c2 = self.by_id["CLR_2_hash_nonempty_cap_nonzero_repair"]
        self.assertEqual(c2["hook_call_counts"], {"0x1411400d0": 1, "0x144e32f80": 1})
        self.assertEqual(c2["actual"]["map_hashsize"], "0x1")
        c1 = self.by_id["CLR_1_default_reset_returns"]
        self.assertEqual(c1["hook_call_counts"], {"0x144c6a610": 1})
        c3 = self.by_id["CLR_3_maxbits_above_0x80_clamped"]
        self.assertEqual(c3["hook_call_counts"], {"0x144c6a610": 1, "0x141151160": 1})
        self.assertEqual(c3["actual"]["map_maxbits"], "0x80")
        c4 = self.by_id["CLR_4_maxbits_negative_clamped"]
        self.assertEqual(c4["actual"]["map_maxbits"], "0x80")

    def test_lookup_soul_data_vectors(self):
        v1 = self.by_id["LOOKUP_1_valid_cache_hit_no_rebuild"]
        self.assertEqual(v1["hook_call_counts"], {"0x144c67fe0": 1})
        self.assertEqual(v1["actual"]["rax"], "0x1122334455667788")
        v2 = self.by_id["LOOKUP_2_valid_cache_miss_returns_zero"]
        self.assertEqual(v2["actual"]["rax"], "0x0")
        v4 = self.by_id["LOOKUP_4_uninitialized_flag_rebuilds_then_hits"]
        self.assertEqual(v4["hook_call_counts"], {"0x144e29da0": 1, "0x144c67fe0": 1})
        self.assertEqual(v4["actual"]["rax"], "0xcafebabe")
        v5 = self.by_id["LOOKUP_5_demo_flag_mismatch_rebuilds"]
        self.assertEqual(v5["hook_call_counts"], {"0x144e29da0": 1, "0x144c67fe0": 1})
        v6 = self.by_id["LOOKUP_6_rebuild_then_miss"]
        self.assertEqual(v6["actual"]["rax"], "0x0")
        self.assertEqual(v6["hook_call_counts"], {"0x144e29da0": 1, "0x144c67fe0": 1})

    def test_rebuild_soul_data_vectors(self):
        r1 = self.by_id["REBUILD_1_two_maps_valid_entries_added"]
        self.assertEqual(r1["actual"]["flag_3c0"], "0x1")
        self.assertEqual(r1["actual"]["flag_3c1"], "0x0")
        self.assertEqual(
            [x[1:] for x in r1["actual"]["add_calls"]],
            [["0x1111", r1["actual"]["add_calls"][0][2]], ["0x3333", r1["actual"]["add_calls"][1][2]]],
        )
        add_checks = {c["name"]: c for c in r1["checks"]}
        self.assertTrue(add_checks["add_key_struct"]["ok"])
        self.assertEqual(r1["actual"]["c6a820_calls"], "0x2")
        self.assertEqual(r1["actual"]["cast_calls"], "0x4")
        self.assertEqual(r1["hook_call_counts"]["0x144d063e0"], 3)
        self.assertEqual(r1["hook_call_counts"]["0x144d053b0"], 3)
        self.assertEqual(r1["hook_call_counts"]["0x144e27c80"], 2)

        r2 = self.by_id["REBUILD_2_repair_branches_empty_enum"]
        self.assertEqual(r2["actual"]["map1"]["maxbits"], "0x80")
        self.assertEqual(r2["actual"]["map1"]["firstfree"], -1)
        self.assertEqual(r2["actual"]["map1"]["hash_size"], "0x1")
        self.assertEqual(r2["actual"]["map2"]["firstfree"], -1)
        self.assertEqual(r2["actual"]["map2"]["hash_size"], "0x1")
        self.assertEqual(r2["hook_call_counts"]["0x1411400d0"], 1)
        self.assertEqual(r2["hook_call_counts"]["0x141151160"], 1)
        self.assertEqual(r2["hook_call_counts"]["0x144c6a820"], 1)

        r3 = self.by_id["REBUILD_3_validation_paths"]
        self.assertEqual(r3["actual"]["cast_calls"], "0x6")
        self.assertEqual(len(r3["actual"]["add_calls"]), 2)
        self.assertEqual(r3["actual"]["add_calls"][1][1], "0x4444")
        self.assertEqual(r3["hook_call_counts"]["0x1411e4930"], 6)
        self.assertEqual(r3["hook_call_counts"]["0x142205a50"], 6)
        self.assertEqual(r3["hook_call_counts"]["0x144e27c80"], 2)


class TestReproduction(unittest.TestCase):
    def test_probe_reproduces_committed_bytefacts(self):
        if not DEFAULT_EXE.is_file():
            self.skipTest("original exe not present on this host")
        try:
            import pefile  # noqa: F401
            import capstone  # noqa: F401
        except Exception as exc:  # pragma: no cover
            self.skipTest("pefile/capstone unavailable: %s" % exc)
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "bytefacts.json"
            proc = subprocess.run(
                [sys.executable, str(PROBE_TOOL), "--emit", str(out), "--check"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("all_checks_passed=True checks=6 passed=6 failed=0", proc.stdout)
            self.assertEqual(_load(out), _load(BYTEFACTS))

    def test_emulator_reproduces_committed_vectors(self):
        if not DEFAULT_EXE.is_file():
            self.skipTest("original exe not present on this host")
        try:
            import pefile  # noqa: F401
            import unicorn  # noqa: F401
        except Exception as exc:  # pragma: no cover
            self.skipTest("pefile/unicorn unavailable: %s" % exc)
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "vectors.json"
            proc = subprocess.run(
                [sys.executable, str(EMU_TOOL), "--emit", str(out), "--check"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                timeout=300,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("all_passed=True vectors=58 passed=58 failed=0", proc.stdout)
            self.assertEqual(_load(out), _load(VECTORS))

    def test_committed_exe_hash_if_present(self):
        if not DEFAULT_EXE.is_file():
            self.skipTest("original exe not present on this host")
        h = hashlib.sha256()
        with DEFAULT_EXE.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        self.assertEqual(h.hexdigest(), EXE_SHA256)
        self.assertEqual(DEFAULT_EXE.stat().st_size, EXE_SIZE)


if __name__ == "__main__":
    unittest.main(verbosity=2)
