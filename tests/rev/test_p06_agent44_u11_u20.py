#!/usr/bin/env python3
"""Tests for p06 agent-44 slice: U11 + U20 reference model, exe probe, JSON facts."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOLS_REV = os.path.join(REPO, "tools", "rev")
if TOOLS_REV not in sys.path:
    sys.path.insert(0, TOOLS_REV)

import p06_agent44_model as model  # noqa: E402
import p06_agent44_probe as probe  # noqa: E402

ANALYSIS_JSON = os.path.join(REPO, "analysis", "rev", "p06_agent44_u11_u20.json")


class TestModelVectors(unittest.TestCase):
    def test_all_embedded_vectors_pass(self):
        vs = model.generate_vectors()
        self.assertEqual(len(vs), 67)
        failed = [v["id"] for v in vs if not v["pass"]]
        self.assertEqual(failed, [])
        summary = model.vector_summary(vs)
        self.assertEqual(summary["total"], 67)
        self.assertEqual(summary["passed"], 67)
        self.assertEqual(summary["failed"], 0)
        self.assertEqual(len(summary["groups"]), 11)

    def test_escape_special_souls_requires_all_entries(self):
        e1 = {"resolved": True, "class_ok": True, "soul_id": "S1"}
        e2 = {"resolved": True, "class_ok": True, "soul_id": "S2"}
        rule = {"escape_special_souls": [e1, e2]}
        self.assertTrue(model.has_escape_special_soul(rule, {"acquired_soul_counts": {"S1": 1, "S2": 2}}))
        self.assertFalse(model.has_escape_special_soul(rule, {"acquired_soul_counts": {"S1": 1}}))
        self.assertFalse(model.has_escape_special_soul(rule, {"acquired_soul_counts": {"S1": 1, "S2": 0}}))
        self.assertFalse(model.has_escape_special_soul({"escape_special_souls": []}, {"acquired_soul_counts": {}}))

    def test_check_skill_item_reroll_weights(self):
        cands = [{"id": 2, "byte130": 0, "helper_true": True},
                 {"id": 3, "byte130": 0, "helper_true": True}]
        # threshold 0.5, draw 16383/32768 < 0.5 -> reroll
        out = model.check_skill_item_consumer_a(
            cands, rule_check_id=3, reroll_threshold=0.5,
            rng=model.ScriptedRng(rand_int=[1, 0], rand15=[16383]))
        self.assertEqual(out["selected"], 2)
        # threshold 0.5, draw 16384/32768 == 0.5 -> not < 0.5 -> keep
        out = model.check_skill_item_consumer_a(
            cands, rule_check_id=3, reroll_threshold=0.5,
            rng=model.ScriptedRng(rand_int=[1], rand15=[16384]))
        self.assertEqual(out["selected"], 3)
        # effective ID differs from picked -> no rand15 draw is consumed
        rng = model.ScriptedRng(rand_int=[0])
        out = model.check_skill_item_consumer_a(cands, rule_check_id=99, reroll_threshold=1.0, rng=rng)
        self.assertEqual(out["selected"], 2)
        self.assertEqual(rng.calls, [["rand_int", 0, 1, 0]])

    def test_gather_return_keys_target_formula(self):
        sched = [{"round": 3, "entries": [{"raw_ptr": True, "weak_resolves": True,
                                            "class_ok": True, "key_id": "K3"}]}]
        rule = {"levels": [{"return_schedule": sched}]}
        p = {"current_level": 1, "cleared_round": 2, "current_round": 3,
             "current_level_win_count": 2}
        self.assertEqual(model.gather_return_keys(p, {}, rule), ["K3"])
        p2 = dict(p, cleared_round=3)
        self.assertEqual(model.gather_return_keys(p2, {}, rule), [])

    def test_return_key_and_cond_timing(self):
        sched = [{"round": 1, "entries": [{"raw_ptr": True, "weak_resolves": True,
                                            "class_ok": True, "key_id": "KEY_GOLD"}]}]
        rule = {"levels": [{}, {"flag_90": True, "return_schedule": sched},
                           {"flag_90": True}]}
        p = {"current_level": 2, "cleared_round": 1, "current_round": 2,
             "current_level_win_count": 1}  # bonus 1 -> target 2
        sched[0]["round"] = 2
        s = {"key_items": {"KEY_GOLD": {"exists": True}}}
        self.assertTrue(model.return_key_item_on_current_win(p, s, "KEY_GOLD", rule))
        self.assertEqual(s["owned_keys"], ["KEY_GOLD"])
        self.assertEqual(s["returned_this_win"], ["KEY_GOLD"])
        self.assertTrue(model.key_items_return_on_win(p, s, rule))
        self.assertFalse(model.key_items_return_on_win(
            p, {"owned_keys": ["KEY_GOLD"], "returned_this_win": []}, rule))

    def test_try_advance_strips_new_level_keys_and_clears_approval(self):
        strip = [{"raw_ptr": True, "weak_resolves": True, "class_ok": True, "key_id": "A"}]
        rule = {"levels": [{"flag_90": True}, {"strip_keys": strip}, {}]}
        p = {"current_level": 1, "current_level_win_count": 4, "flag_41a": True}
        s = {"owned_keys": ["A", "B", "A"], "approval_flag_31a": True}
        self.assertTrue(model.try_advance_game_level_on_round_start(p, s, rule))
        self.assertEqual(p["current_level"], 2)
        self.assertEqual(p["current_level_win_count"], 0)
        self.assertEqual(s["owned_keys"], ["B"])
        self.assertFalse(s["approval_flag_31a"])
        self.assertEqual(s["broadcasts"], ["soul+0x58"])

    def test_max_level_table_override(self):
        p = {"current_level": 2, "max_level_table": 2, "has_rule": True}
        self.assertEqual(model.max_level(p, {"levels": [{}, {}, {}, {}]}), 2)
        self.assertTrue(model.has_final_level_flag(p, {"levels": [{}, {}, {}, {}]}))
        self.assertFalse(model.grant_key_item(
            p, {"key_items": {"K": {"exists": True}}}, "K", {"levels": [{}, {}, {}, {}]}))

    def test_spit_impl_boundary(self):
        self.assertTrue(model.key_item_spit_on_win_impl({"spit_this_win": ["K"]}))
        self.assertFalse(model.key_item_spit_on_win_impl({"spit_this_win": []}, 0))
        self.assertTrue(model.key_item_spit_on_win_impl({"spit_this_win": []}, 1))
        with self.assertRaises(NotImplementedError):
            model.key_item_spit_on_win_impl({"spit_this_win": []})


class TestAnalysisJson(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(ANALYSIS_JSON, encoding="utf-8") as f:
            cls.doc = json.load(f)

    def test_schema_and_facts(self):
        d = self.doc
        self.assertEqual(d["schema"], "p06_agent44_u11_u20_v1")
        self.assertEqual(d["source_exe"]["sha256"], probe.EXPECTED_SHA256)
        self.assertEqual(d["source_exe"]["size"], probe.EXPECTED_SIZE)
        self.assertEqual(len(d["functions"]), 21)
        self.assertEqual(len(d["descriptors"]), 7)
        self.assertEqual(len(d["class_strings"]), 6)
        self.assertEqual(len(d["ascii_anchors"]), 3)
        self.assertEqual(d["probe_summary"]["functions_ok"], 21)
        self.assertEqual(d["probe_summary"]["descriptors_ok"], 7)

    def test_vectors_match_model(self):
        live = {v["id"]: v for v in model.generate_vectors()}
        stored = {v["id"]: v for v in self.doc["model_vectors"]}
        self.assertEqual(set(live), set(stored))
        for vid, v in stored.items():
            self.assertTrue(v["pass"], vid)
            self.assertEqual(v["expected"], live[vid]["expected"], vid)
            self.assertEqual(v["actual"], live[vid]["actual"], vid)
        self.assertEqual(self.doc["model_summary"]["total"], 67)
        self.assertEqual(self.doc["model_summary"]["failed"], 0)

    def test_field_offsets_and_unresolved_self_destruct(self):
        desc = {x["name"]: x for x in self.doc["descriptors"]}
        for name, off in [("CheckSkillItem", "0x1d0"), ("EscapeSpecialSouls", "0x238"),
                          ("SelfDestructTrick", "0x258"), ("SelfDestructUseCount", "0x280"),
                          ("GameLevelDatas", "0x118")]:
            self.assertEqual(desc[name]["offset"], off)
            self.assertTrue(desc[name]["ok"])
        sd = self.doc["u11"]["self_destruct"]
        self.assertEqual(sd["status"], "UNRESOLVED native consumer")
        self.assertEqual(sd["rule_field_offsets"]["SelfDestructTrick"], "0x258")
        self.assertEqual(sd["rule_field_offsets"]["SelfDestructUseCount"], "0x280")
        self.assertEqual(sd["cooked_values"]["SelfDestructUseCount"], 3)
        self.assertIn("DA_SkillItemV2_0003", sd["cooked_values"]["SelfDestructTrick"])

    def test_function_facts_match_probe_source(self):
        by_name = {x["name"]: x for x in self.doc["functions"]}
        for name, va, end, size, sha, head in probe.FUNCTIONS:
            x = by_name[name]
            self.assertEqual(x["va"], hex(va))
            self.assertEqual(x["end"], hex(end))
            self.assertEqual(x["size"], size)
            self.assertEqual(x["sha256"], sha)
            self.assertEqual(x["head16"], head)


@unittest.skipUnless(os.path.isfile(probe.DEFAULT_EXE), "original exe not present on this host")
class TestExeProbe(unittest.TestCase):
    def test_probe_check_passes_against_original_exe(self):
        rep = probe.run_probe(probe.DEFAULT_EXE)
        self.assertTrue(rep["exe_ok"])
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["summary"], {
            "functions_total": 21, "functions_ok": 21,
            "descriptors_total": 7, "descriptors_ok": 7,
            "class_strings_total": 6, "class_strings_ok": 6,
            "ascii_anchors_total": 3, "ascii_anchors_ok": 3,
        })

    def test_probe_cli_check_exit_zero(self):
        proc = subprocess.run(
            [sys.executable, os.path.join(TOOLS_REV, "p06_agent44_probe.py"), "--check"],
            capture_output=True, text=True, cwd=REPO)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("RESULT PASS", proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
