#!/usr/bin/env python3
"""Standalone tests for the agent-39 p06 helper slice (C02 + C06/ResultIndex).

These tests do NOT depend on the owner p06 branch: they validate the committed
emulation vectors, the committed owner cross-check artifact, the probe's
reference models, and (when the original shipping exe and unicorn are present)
re-run the raw-PE + Unicorn probe byte-for-byte.

Run:
    python -m pytest tests/rev/test_p06_agent39.py -q
    python -m unittest tests/rev/test_p06_agent39.py -v

Optional owner cross-check replay:
    set P06_OWNER_ROOT=<path to origin/agent-1/p06 worktree>
    python -m pytest tests/rev/test_p06_agent39.py -q
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PROBE_PATH = REPO_ROOT / "tools" / "rev" / "p06_agent39_probe.py"
XCHECK_PATH = REPO_ROOT / "tools" / "rev" / "p06_agent39_owner_crosscheck.py"
VECTORS_PATH = REPO_ROOT / "analysis" / "rev" / "p06_agent39_vectors.json"
XCHECK_JSON_PATH = REPO_ROOT / "analysis" / "rev" / "p06_agent39_owner_crosscheck.json"
DOC_PATH = REPO_ROOT / "docs" / "rev" / "p06_agent39_closing_u04_resultindex.md"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

VECTORS_SHA256 = "61fee3f9db3bb07391f037634e627f6f2b6ffe1029f45650896c900266f10507"
XCHECK_SHA256 = "dc4062410d7311a0394af40ce3473dfaa350e348d7ed875a4cbab70214117a43"
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064

DISAGREEMENT_IDS = {
    "c02_required_drinks_no_progress",
    "c02_required_drinks_progress_empty",
    "final_level_skips_min_level",
    "final_level_skips_phase",
    "final_level_skips_allowed_levels",
    "final_level_skips_required_flag",
}


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load module from {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class TestCommittedArtifacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = VECTORS_PATH.read_bytes()
        cls.doc = json.loads(cls.raw.decode("utf-8"))
        cls.by_id = {v["id"]: v for v in cls.doc["vectors"]}
        cls.xraw = XCHECK_JSON_PATH.read_bytes()
        cls.xdoc = json.loads(cls.xraw.decode("utf-8"))

    # --- probe vectors -----------------------------------------------------
    def test_vectors_byte_snapshot(self):
        self.assertEqual(len(self.raw), 86622)
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(), VECTORS_SHA256)

    def test_vectors_summary(self):
        doc = self.doc
        self.assertEqual(doc["schema"], "p06-agent39-emulation-v1")
        self.assertEqual(doc["generator"], "tools/rev/p06_agent39_probe.py")
        ex = doc["exe"]
        self.assertEqual(ex["size"], EXE_SIZE)
        self.assertEqual(ex["sha256"], EXE_SHA256)
        self.assertTrue(ex["size_ok"])
        self.assertTrue(ex["sha256_ok"])
        sm = doc["summary"]
        self.assertEqual(sm["vector_count"], 163)
        self.assertEqual(sm["passed"], 163)
        self.assertEqual(sm["failed"], 0)
        expected_by_rule = {
            "compare_op": 64,
            "cond_result_index": 32,
            "cond_result_index_after_ctor": 2,
            "resultindex_ctor": 1,
            "soul_eligibility": 64,
        }
        self.assertEqual(sm["by_rule"], expected_by_rule)
        self.assertEqual(sm["passed_by_rule"], expected_by_rule)

    def test_vectors_all_pass_and_unique(self):
        ids = set()
        for v in self.doc["vectors"]:
            self.assertIn(v["rule"], {
                "soul_eligibility", "compare_op", "cond_result_index",
                "cond_result_index_after_ctor", "resultindex_ctor",
            })
            self.assertNotIn(v["id"], ids)
            ids.add(v["id"])
            self.assertTrue(v["pass"], v["id"])
            self.assertEqual(v["actual"], v["expected"], v["id"])
        self.assertEqual(len(ids), 163)

    def test_anchors(self):
        ev = self.doc["evidence"]
        self.assertTrue(ev["ok"])
        self.assertEqual(ev["errors"], [])
        self.assertEqual(ev["anchor_count"], 24)
        self.assertEqual(ev["anchors_ok"], 24)
        anchors = {a["id"]: a for a in ev["anchors"]}
        for a in ev["anchors"]:
            self.assertTrue(a["ok"], a["id"])
            self.assertEqual(a["bytes"], a["actual"], a["id"])
        self.assertEqual(anchors["resultindex_ctor"]["va"], "0x14448f6f0")
        self.assertEqual(anchors["bogus_c06_address"]["va"], "0x144479600")
        self.assertEqual(anchors["elig_c02_branch"]["va"], "0x144e2f6e4")
        self.assertEqual(anchors["helper_entry"]["va"], "0x144dcdac0")
        self.assertEqual(anchors["resultindex_ctor_tail"]["va"], "0x14448f709")

    def test_c02_vectors_and_aux(self):
        b = self.by_id
        # requirement <= 0 skips C02 entirely; no progress required.
        for vid in ("elig_c02_req_zero_no_progress", "elig_c02_req_negative_no_progress"):
            v = b[vid]
            self.assertTrue(v["actual"], vid)
            self.assertEqual(v["aux"]["alloc_count"], 0)
            self.assertNotIn("helper", v["aux"]["counts"])
            self.assertEqual(v["aux"]["counts"]["get_progress"], 1)
        # requirement > 0 requires progress.
        v = b["elig_c02_progress_null_reject"]
        self.assertFalse(v["actual"])
        self.assertEqual(v["aux"]["counts"]["get_progress"], 2)
        self.assertEqual(v["aux"]["alloc_count"], 0)
        # progress present, zero unlocked drinks -> helper 0 < req 1, no alloc.
        v = b["elig_c02_req1_count0"]
        self.assertFalse(v["actual"])
        self.assertEqual(v["aux"]["alloc_count"], 0)
        self.assertEqual(v["aux"]["tset_unique"], 0)
        self.assertEqual(v["aux"]["counts"]["helper"], 1)
        self.assertEqual(v["aux"]["counts"]["get_progress"], 2)
        # count 3/4/5 vs required 4.
        self.assertFalse(b["elig_c02_req4_count3"]["actual"])
        self.assertTrue(b["elig_c02_req4_count4"]["actual"])
        self.assertTrue(b["elig_c02_req4_count5"]["actual"])
        for vid, size, unique in (
            ("elig_c02_req4_count3", 24, 3),
            ("elig_c02_req4_count4", 32, 4),
            ("elig_c02_req4_count5", 40, 5),
        ):
            aux = b[vid]["aux"]
            self.assertEqual(aux["alloc_sizes"], [size], vid)
            self.assertEqual(aux["tset_unique"], unique, vid)
            self.assertEqual(aux["alloc_count"], 1, vid)
            self.assertEqual(aux["free_count"], 1, vid)
            self.assertTrue(aux["all_freed"], vid)
            self.assertEqual(aux["counts"]["memcpy"], 1, vid)
            self.assertEqual(aux["counts"]["alloc"], 1, vid)
            self.assertEqual(aux["counts"]["free"], 1, vid)

    def test_c02_dedup_and_filter_vectors(self):
        b = self.by_id
        # duplicate IDs [10,10,20,20] dedupe to 2 unique keys.
        v = b["elig_c02_dup_ids_req4_fail"]
        self.assertFalse(v["actual"])
        self.assertEqual(v["aux"]["tset_unique"], 2)
        self.assertEqual(v["aux"]["counts"]["tset_insert"], 4)
        v = b["elig_c02_dup_ids_req2_pass"]
        self.assertTrue(v["actual"])
        self.assertEqual(v["aux"]["tset_unique"], 2)
        # null / disabled / non-special / draw-only are all filtered out.
        for vid in ("elig_c02_filter_disabled", "elig_c02_filter_non_special",
                    "elig_c02_filter_draw_only", "elig_c02_filter_null_only_req1_fail"):
            self.assertFalse(b[vid]["actual"], vid)
            self.assertEqual(b[vid]["aux"]["tset_unique"], 0, vid)
        # mixed array yields exactly one unique valid drink (ID 40 twice).
        for vid, expected in (("elig_c02_filter_mixed_req1_pass", True),
                              ("elig_c02_filter_mixed_req2_fail", False)):
            v = b[vid]
            self.assertEqual(v["actual"], expected, vid)
            self.assertEqual(v["aux"]["tset_unique"], 1, vid)
            self.assertEqual(v["aux"]["counts"]["tset_insert"], 2, vid)
        # any nonzero byte passes enabled/special; nonzero draw_only rejects.
        self.assertTrue(b["elig_c02_nonzero_byte_values_pass"]["actual"])
        self.assertFalse(b["elig_c02_draw_only_byte2_reject"]["actual"])

    def test_final_level_mode_and_flag_vectors(self):
        b = self.by_id
        for vid in ("elig_final_skips_min_level_and_flag",
                    "elig_final_skips_allowed_levels",
                    "elig_final_skips_phase",
                    "elig_final_skips_c02",
                    "elig_final_required_souls_present_pass"):
            self.assertTrue(b[vid]["actual"], vid)
        v = b["elig_final_skips_c02"]
        self.assertEqual(v["aux"]["counts"].get("helper", 0), 0)
        self.assertNotIn("flag_lookup", v["aux"]["counts"])
        self.assertEqual(v["aux"]["alloc_count"], 0)
        v = b["elig_final_skips_min_level_and_flag"]
        self.assertNotIn("flag_lookup", v["aux"]["counts"])
        # final-level mode rejects nonzero soul+0x198 count.
        for vid in ("elig_final_rejects_grant_key_items",
                    "elig_final_rejects_grant_with_req_soul_missing",
                    "elig_final_disabled_still_rejected",
                    "elig_final_nonunique_owned_still_rejected",
                    "elig_final_still_checks_required_souls_missing"):
            self.assertFalse(b[vid]["actual"], vid)
        # normal mode ignores soul+0x198 and checks soul+0x138 via keyed lookup.
        self.assertTrue(b["elig_nonfinal_grant_items_ignored"]["actual"])
        self.assertTrue(b["elig_progress_null_grant_items_ignored"]["actual"])
        self.assertFalse(b["elig_flag_set_progress_null"]["actual"])
        self.assertTrue(b["elig_flag_present_satisfied"]["actual"])
        self.assertEqual(
            b["elig_flag_present_satisfied"]["aux"]["counts"]["flag_lookup"], 1)
        self.assertEqual(
            b["elig_flag_present_satisfied"]["aux"]["counts"]["get_progress"], 2)
        self.assertFalse(b["elig_flag_present_unsatisfied"]["actual"])
        self.assertFalse(b["elig_flag_present_other_key_only"]["actual"])

    def test_required_souls_and_basic_gates(self):
        b = self.by_id
        self.assertFalse(b["elig_null_soul"]["actual"])
        self.assertTrue(b["elig_baseline_pass"]["actual"])
        self.assertFalse(b["elig_disabled"]["actual"])
        self.assertFalse(b["elig_nonunique_owned_positive"]["actual"])
        self.assertTrue(b["elig_nonunique_owned_zero"]["actual"])
        self.assertTrue(b["elig_nonunique_owned_negative"]["actual"])
        self.assertTrue(b["elig_unique_owned_ok"]["actual"])
        self.assertFalse(b["elig_category2_owned_reject"]["actual"])
        self.assertTrue(b["elig_category2_not_owned_ok"]["actual"])
        self.assertFalse(b["elig_min_level_fail"]["actual"])
        self.assertTrue(b["elig_min_level_equal"]["actual"])
        self.assertTrue(b["elig_allowed_levels_contains"]["actual"])
        self.assertFalse(b["elig_allowed_levels_missing"]["actual"])
        self.assertFalse(b["elig_phase_fail"]["actual"])
        self.assertTrue(b["elig_phase_equal"]["actual"])
        self.assertFalse(b["elig_req_souls_missing"]["actual"])
        self.assertFalse(b["elig_req_souls_zero"]["actual"])
        self.assertFalse(b["elig_req_souls_negative"]["actual"])
        self.assertTrue(b["elig_req_souls_present"]["actual"])
        self.assertFalse(b["elig_req_souls_multi_one_missing"]["actual"])
        self.assertTrue(b["elig_req_souls_multi_all_present"]["actual"])

    def test_combined_c02_paths(self):
        b = self.by_id
        v = b["elig_c02_and_req_souls_pass"]
        self.assertTrue(v["actual"])
        self.assertEqual(v["aux"]["counts"]["helper"], 1)
        self.assertEqual(v["aux"]["counts"]["get_progress"], 2)
        self.assertEqual(v["aux"]["tset_unique"], 4)
        self.assertTrue(v["aux"]["all_freed"])
        v = b["elig_c02_pass_but_req_soul_missing"]
        self.assertFalse(v["actual"])
        self.assertEqual(v["aux"]["counts"]["helper"], 1)
        self.assertEqual(v["aux"]["counts"]["map_lookup"], 1)
        v = b["elig_c02_then_flag_satisfied"]
        self.assertTrue(v["actual"])
        self.assertEqual(v["aux"]["counts"]["helper"], 1)
        self.assertEqual(v["aux"]["counts"]["flag_lookup"], 1)
        # initial lookup + C02 branch + +0x138 flag branch each call the getter.
        self.assertEqual(v["aux"]["counts"]["get_progress"], 3)
        v = b["elig_flag_check_after_req_souls_pass"]
        self.assertTrue(v["actual"])
        self.assertEqual(v["aux"]["counts"]["flag_lookup"], 1)
        self.assertEqual(v["aux"]["counts"]["map_lookup"], 1)

    def test_resultindex_ctor_and_eval_vectors(self):
        v = self.by_id["resultindex_ctor_from_0xcc"]
        exp = {
            "rax": "0x2001a000",
            "diff": [
                {"offset": 0, "hex": "8861564701000000"},
                {"offset": 40, "hex": "00"},
                {"offset": 44, "hex": "0000000000000000"},
                {"offset": 56, "hex": "00"},
                {"offset": 60, "hex": "01000000"},
            ],
        }
        self.assertEqual(v["expected"], exp)
        self.assertEqual(v["actual"], exp)
        # vtable pointer 0x147566188 is little-endian 88 61 56 47 01 00 00 00;
        # 0x147566428 is the eval function-pointer slot, not the vtable pointer.
        vtable_le = bytes.fromhex(v["actual"]["diff"][0]["hex"])
        self.assertEqual(int.from_bytes(vtable_le, "little"), 0x147566188)
        self.assertNotEqual(int.from_bytes(vtable_le, "little"), 0x147566428)
        aux = v["aux"]["counts"]
        self.assertEqual(aux, {"base2": 1, "base_ctor": 1, "pre_ctor": 1})
        self.assertTrue(self.by_id["resultindex_defaults_after_ctor_idx1_true"]["actual"])
        self.assertFalse(self.by_id["resultindex_defaults_after_ctor_idx2_false"]["actual"])

    def test_compare_and_eval_vectors(self):
        b = self.by_id
        self.assertTrue(b["compare_op0_a5_b5"]["actual"])
        self.assertFalse(b["compare_op0_a3_b5"]["actual"])
        self.assertTrue(b["compare_op1_a3_b5"]["actual"])
        self.assertTrue(b["compare_op2_a3_b5"]["actual"])
        self.assertTrue(b["compare_op2_a-1_b0"]["actual"])
        self.assertFalse(b["compare_op2_a5_b3"]["actual"])
        self.assertTrue(b["compare_op3_a5_b5"]["actual"])
        self.assertTrue(b["compare_op4_a5_b3"]["actual"])
        self.assertFalse(b["compare_op4_a-1_b0"]["actual"])
        self.assertTrue(b["compare_op5_a5_b5"]["actual"])
        self.assertFalse(b["compare_op5_a3_b5"]["actual"])
        for op in (6, 255):
            for a, c in ((5, 5), (3, 5), (5, 3)):
                self.assertFalse(b[f"compare_op{op}_a{a}_b{c}"]["actual"])
        self.assertFalse(b["eval_null_ctx_false"]["actual"])
        self.assertTrue(b["eval_default_eq1_idx1_true"]["actual"])
        self.assertFalse(b["eval_default_eq1_idx2_false"]["actual"])
        self.assertFalse(b["eval_op6_invalid_false"]["actual"])
        self.assertFalse(b["eval_op255_invalid_false"]["actual"])
        self.assertTrue(b["eval_op2_lt_neg1_0_true"]["actual"])
        self.assertFalse(b["eval_op4_gt_neg1_0_false"]["actual"])
        self.assertTrue(b["eval_op4_gt_1_neg1_true"]["actual"])

    # --- owner cross-check artifact ----------------------------------------
    def test_crosscheck_artifact_snapshot_and_summary(self):
        self.assertEqual(len(self.xraw), 21395)
        self.assertEqual(hashlib.sha256(self.xraw).hexdigest(), XCHECK_SHA256)
        doc = self.xdoc
        self.assertEqual(doc["schema"], "p06-agent39-owner-crosscheck-v1")
        self.assertEqual(doc["generator"], "tools/rev/p06_agent39_owner_crosscheck.py")
        self.assertTrue(doc["ok"], doc["errors"])
        self.assertEqual(doc["errors"], [])
        self.assertEqual(doc["exe"]["size"], EXE_SIZE)
        self.assertEqual(doc["exe"]["sha256"], EXE_SHA256)
        self.assertTrue(doc["exe"]["size_ok"])
        self.assertTrue(doc["exe"]["sha256_ok"])

    def test_crosscheck_owner_deliverables(self):
        doc = self.xdoc
        ov = doc["owner_vectors"]
        self.assertEqual(ov["size"], 91870)
        self.assertEqual(ov["sha256"],
                         "e5abadb98f273a4c76db14ff39f97098d4cb7145640f2ec7d02a3bdec40d3ea4")
        self.assertTrue(ov["size_ok"])
        self.assertTrue(ov["sha256_ok"])
        self.assertEqual(ov["vector_count"], 267)
        self.assertEqual(sum(ov["by_u"].values()), 267)
        self.assertEqual(ov["by_u"]["U04"], 21)
        self.assertEqual(ov["by_u"]["U17"], 35)
        self.assertEqual(ov["soul_eligibility_vector_count"], 11)
        self.assertEqual(ov["compare_op_vector_count"], 28)
        self.assertEqual(ov["cond_result_index_vector_count"], 4)
        self.assertTrue(doc["owner_oracle_check"]["ok"])
        self.assertEqual(doc["owner_oracle_check"]["returncode"], 0)
        pc = doc["owner_probe_check"]
        self.assertTrue(pc["ok"])
        self.assertEqual(pc["returncode"], 0)
        self.assertEqual((pc["checks_passed"], pc["checks_total"], pc["checks_failed"]),
                         (128, 128, 0))

    def test_crosscheck_owner_eligibility_replay(self):
        rep = self.xdoc["owner_eligibility_replay"]
        self.assertEqual(rep["vector_count"], 11)
        self.assertEqual(rep["agree"], 11)
        self.assertEqual(rep["mismatches"], [])
        for row in rep["vectors"]:
            self.assertTrue(row["agree"], row["id"])
            self.assertEqual(row["native_actual"], row["owner_expected"], row["id"])
            self.assertEqual(row["owner_oracle_value"], row["owner_expected"], row["id"])
        self.assertEqual(set(self.xdoc["oracle_vs_native_disagreement_ids"]),
                         DISAGREEMENT_IDS)

    def test_crosscheck_oracle_vs_native_cases(self):
        cases = {c["id"]: c for c in self.xdoc["oracle_vs_native_cases"]}
        self.assertEqual(set(cases), DISAGREEMENT_IDS | {
            "c02_required_drinks_met_control",
            "c02_required_zero_control",
            "final_level_required_souls_still_checked",
            "final_level_grant_items_reject_control",
            "ordinary_flag_satisfied_control",
            "ordinary_flag_unsatisfied_control",
        })
        for cid, c in cases.items():
            self.assertEqual(c["disagree"], cid in DISAGREEMENT_IDS, cid)
        self.assertEqual(cases["c02_required_drinks_no_progress"]["owner_oracle_value"], True)
        self.assertEqual(cases["c02_required_drinks_no_progress"]["native_value"], False)
        self.assertEqual(cases["c02_required_drinks_progress_empty"]["owner_oracle_value"], True)
        self.assertEqual(cases["c02_required_drinks_progress_empty"]["native_value"], False)
        self.assertEqual(cases["c02_required_drinks_met_control"]["native_value"], True)
        self.assertEqual(cases["c02_required_zero_control"]["native_value"], True)
        self.assertEqual(cases["final_level_skips_min_level"]["owner_oracle_value"], False)
        self.assertEqual(cases["final_level_skips_min_level"]["native_value"], True)
        self.assertEqual(cases["final_level_skips_phase"]["native_value"], True)
        self.assertEqual(cases["final_level_skips_allowed_levels"]["native_value"], True)
        self.assertEqual(cases["final_level_skips_required_flag"]["native_value"], True)
        self.assertEqual(cases["final_level_required_souls_still_checked"]["native_value"], False)
        self.assertEqual(cases["final_level_grant_items_reject_control"]["native_value"], False)
        self.assertEqual(cases["ordinary_flag_satisfied_control"]["native_value"], True)
        self.assertEqual(cases["ordinary_flag_unsatisfied_control"]["native_value"], False)

    def test_crosscheck_c06_audit_and_source_audit(self):
        doc = self.xdoc
        ca = doc["c06_address_audit"]
        self.assertEqual(ca["correct_ctor_va"], "0x14448f6f0")
        self.assertEqual(ca["cited_caveat_va"], "0x144479600")
        self.assertTrue(ca["correct_ctor_bytes_ok"])
        self.assertTrue(ca["cited_caveat_bytes_ok"])
        self.assertTrue(ca["cited_caveat_bytes"].startswith("4c8bdc4883ec7884c9"))
        self.assertTrue(ca["correct_ctor_bytes"].startswith("40534883ec20488bd9"))
        self.assertTrue(ca["probe_uses_correct_ctor_address"])
        self.assertFalse(ca["probe_uses_cited_address"])
        self.assertTrue(ca["docs_still_cite_wrong_address"])
        self.assertEqual(ca["cited_mentions_by_file"]["tools/rev/p06_search_rules_probe.py"], 0)
        self.assertGreater(ca["correct_mentions_by_file"]["tools/rev/p06_search_rules_probe.py"], 0)
        sa = doc["source_audit"]
        self.assertFalse(sa["owner_oracle_mentions_required_special_drinks"])
        # "0x124" appears in the owner oracle only in a docstring stating the
        # branch is excluded/unproven; there is no model of it.
        self.assertTrue(sa["owner_oracle_mentions_0x124"])
        self.assertTrue(sa["owner_oracle_soul_eligibility_has_final_level_check"])
        self.assertTrue(sa["owner_probe_mentions_correct_14448f6f0"])
        self.assertFalse(sa["owner_probe_mentions_c02_helper_144dcdac0"])

    def test_deliverable_files_exist(self):
        for p in (PROBE_PATH, XCHECK_PATH, DOC_PATH):
            self.assertTrue(p.is_file(), str(p))
        doc_text = DOC_PATH.read_text(encoding="utf-8")
        self.assertIn("0x144e2f600", doc_text)
        self.assertIn("0x14448f6f0", doc_text)
        self.assertIn("0x144dcdac0", doc_text)
        self.assertIn("0x144479600", doc_text)


class TestReferenceModels(unittest.TestCase):
    """The Python reference branches must agree with the committed expectations."""

    @classmethod
    def setUpClass(cls):
        cls.probe = load_module(PROBE_PATH, "p06_agent39_probe_test")
        cls.doc = load_json(VECTORS_PATH)

    def test_compare_reference(self):
        p = self.probe
        for v in self.doc["vectors"]:
            if v["rule"] != "compare_op":
                continue
            i = v["input"]
            self.assertEqual(p.ref_compare(i["op"], i["a"], i["b"]),
                             v["expected"], v["id"])

    def test_eval_reference(self):
        p = self.probe
        for v in self.doc["vectors"]:
            if v["rule"] != "cond_result_index":
                continue
            i = v["input"]
            expected = bool(i["ctx_present"]) and p.ref_compare(i["op"], i["idx"], i["value"])
            self.assertEqual(expected, v["expected"], v["id"])

    def test_eligibility_reference(self):
        p = self.probe
        for v in self.doc["vectors"]:
            if v["rule"] != "soul_eligibility":
                continue
            self.assertEqual(p.ref_elig(v["input"]), v["expected"], v["id"])

    def test_ctor_reference_diff(self):
        # From disassembly: [obj]=0x147566188, [obj+0x28]=0, [obj+0x2c..0x33]=0,
        # [obj+0x38]=0, [obj+0x3c]=1.
        exp = {
            "rax": "0x2001a000",
            "diff": [
                {"offset": 0, "hex": "8861564701000000"},
                {"offset": 40, "hex": "00"},
                {"offset": 44, "hex": "0000000000000000"},
                {"offset": 56, "hex": "00"},
                {"offset": 60, "hex": "01000000"},
            ],
        }
        v = next(x for x in self.doc["vectors"] if x["rule"] == "resultindex_ctor")
        self.assertEqual(v["expected"], exp)


@unittest.skipUnless(DEFAULT_EXE.is_file(), "original shipping exe not present")
@unittest.skipUnless(importlib.util.find_spec("unicorn") is not None,
                     "unicorn package not installed")
class TestLiveProbeReplay(unittest.TestCase):
    def test_probe_check_matches_committed_json(self):
        cp = subprocess.run(
            [sys.executable, str(PROBE_PATH), "--exe", str(DEFAULT_EXE),
             "--check", "--expect-json", str(VECTORS_PATH)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=600,
        )
        out = cp.stdout + cp.stderr
        self.assertEqual(cp.returncode, 0, out)
        self.assertIn("CHECK OK", out)
        self.assertIn("anchors 24/24 passed", out)
        self.assertIn("vectors 163/163 passed", out)
        self.assertIn("RESULT: PASS", out)

    def test_reference_model_rejects_wrong_expectation(self):
        # sanity: ref_elig C02 boundary and final-level skip.
        p = load_module(PROBE_PATH, "p06_agent39_probe_ref")
        base = p._soul(required_special_drinks=4)
        inp = {
            "soul": base, "progress": p._prog(True), "level": 1, "phase": 0,
            "acquired": {}, "unlocked_drinks": p._valid_drinks(3),
        }
        self.assertFalse(p.ref_elig(inp))
        inp["unlocked_drinks"] = p._valid_drinks(4)
        self.assertTrue(p.ref_elig(inp))
        inp["progress"] = p._prog(False)
        self.assertFalse(p.ref_elig(inp))
        inp["soul"] = p._soul(min_level=5, min_phase=5, required_flag_key=777)
        inp["progress"] = p._prog(True, final_level=True)
        inp["level"] = 0
        inp["phase"] = 0
        self.assertTrue(p.ref_elig(inp))


class TestOptionalOwnerCrosscheckReplay(unittest.TestCase):
    def test_crosscheck_against_owner_worktree(self):
        owner_root = os.environ.get("P06_OWNER_ROOT")
        if not owner_root or not Path(owner_root).is_dir():
            self.skipTest("set P06_OWNER_ROOT to an origin/agent-1/p06 worktree")
        cp = subprocess.run(
            [sys.executable, str(XCHECK_PATH), "--owner-root", owner_root,
             "--exe", str(DEFAULT_EXE), "--check", "--expect-json", str(XCHECK_JSON_PATH)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=600,
        )
        out = cp.stdout + cp.stderr
        self.assertEqual(cp.returncode, 0, out)
        self.assertIn("RESULT: PASS", out)
        self.assertIn("owner eligibility replay: 11/11 agree", out)


if __name__ == "__main__":
    unittest.main()
