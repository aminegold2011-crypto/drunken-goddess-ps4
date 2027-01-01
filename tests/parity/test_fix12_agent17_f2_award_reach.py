#!/usr/bin/env python3
"""Tests for tools/parity/fix12_agent17_f2_award_reach.py (stdlib unittest only).

Run from the repo root:
  python tests/parity/test_fix12_agent17_f2_award_reach.py -v
  python -m unittest tests.parity.test_fix12_agent17_f2_award_reach -v
"""

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "parity" / "fix12_agent17_f2_award_reach.py"
EV_DIR = REPO / "reports" / "evidence" / "fix12" / "agent-17"
EVIDENCE = EV_DIR / "f2_award_reach.json"
EVIDENCE_MD = EV_DIR / "f2_award_reach.md"

PINNED = {
    "analysis/gameplay/story_bundle.json": "07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70",
    "reports/evidence/fix12/agent-17/state_probe_f2.json": "6b35090c188cdc9fd710a17f5c18d64da2eddaa8b84c303f75cf03074de32334",
    "reports/evidence/fix12/agent-17/scanrefs_f2_names.json": "127c474d0f8789f0447db2939e45523009a6f4baef7fe959ca73f20eba71a165",
    "reports/evidence/fix12/agent-17/exe_markfamwon_proof.json": "59b7ecbbf029dc4067c6fcd797b93fad6e7159814be2b50ef0285e406af5c519",
}


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run_tool(args, timeout=300):
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(TOOL), "--repo", str(REPO)] + args,
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
        timeout=timeout,
    )


def load_evidence():
    return json.loads(EVIDENCE.read_text(encoding="utf-8"))


def load_module():
    spec = importlib.util.spec_from_file_location("fix12_agent17_f2_award_reach", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Fix12Agent17F2AwardReachTests(unittest.TestCase):
    def test_evidence_exists_and_inputs_are_pinned(self):
        for rel, expected in PINNED.items():
            path = REPO / rel
            self.assertTrue(path.is_file(), f"missing pinned input {rel}")
            self.assertEqual(sha256_file(path), expected, rel)
        self.assertTrue(EVIDENCE.is_file())
        self.assertTrue(EVIDENCE_MD.is_file())
        ev = load_evidence()
        self.assertEqual(ev["schema"], "dgps4.fix12.agent17.f2_award_reach/1")
        for rel, expected in PINNED.items():
            self.assertEqual(ev["inputs"][
                {
                    "analysis/gameplay/story_bundle.json": "story_bundle",
                    "reports/evidence/fix12/agent-17/state_probe_f2.json": "state_probe",
                    "reports/evidence/fix12/agent-17/scanrefs_f2_names.json": "scanrefs",
                    "reports/evidence/fix12/agent-17/exe_markfamwon_proof.json": "exe_proof",
                }[rel]
            ]["sha256"], expected)

    def test_verdicts_and_honesty_labels(self):
        ev = load_evidence()
        v = ev["verdicts"]
        self.assertEqual(v["f2_static_single_award"], "CONFIRMED_STATIC")
        self.assertEqual(v["markfamwon_polarity"], "CONFIRMED")
        self.assertEqual(v["popcoin_dynamic_caller"], "UNRESOLVED_STATIC_BLOCKED_RUNTIME")
        self.assertEqual(v["runtime_capture"], "BLOCKED")
        self.assertEqual(v["checklists"], {
            "probe_all_checks_pass": True,
            "scanrefs_all_checks_pass": True,
            "exe_all_checks_pass": True,
            "story_entries_with_anomalies": [],
        })
        self.assertTrue(v["f2_static_single_award_detail"]["CS_Battle_Win_substitution"]["exact"])
        self.assertNotIn("PASS", v["runtime_capture"])

    def test_event_script_sweep_single_award(self):
        ev = load_evidence()
        entries = ev["event_script_sweep"]["entries"]
        self.assertEqual(sorted(entries), ["CS_Battle_Draw", "CS_Battle_Win", "CS_EVENT_010_00", "CS_EVENT_110_00"])

        draw = entries["CS_Battle_Draw"]
        self.assertEqual(draw["closure"], ["CS_Battle_Draw"])
        self.assertEqual(draw["environments_evaluated"], 2)
        self.assertEqual(draw["overall_min_awards"], 1)
        self.assertEqual(draw["overall_max_awards"], 1)
        self.assertEqual(draw["award_site_set_distribution"], {"CS_Battle_Draw#26": 2})
        self.assertEqual(draw["addcoin_sites_in_closure"], ["CS_Battle_Draw#26|pc=26"])
        self.assertEqual(draw["anomalies"], {})
        self.assertTrue(draw["site_set_vs_predicate"]["exact"])

        ev010 = entries["CS_EVENT_010_00"]
        self.assertEqual(ev010["closure"], ["CS_EVENT_010_00"])
        self.assertEqual(ev010["environments_evaluated"], 2)
        self.assertEqual(ev010["award_count_range_distribution"], {"1..1": 2})
        self.assertEqual(ev010["award_site_set_distribution"], {"CS_EVENT_010_00#34": 2})
        self.assertEqual(ev010["addcoin_sites_in_closure"], ["CS_EVENT_010_00#34|pc=8"])
        self.assertEqual(ev010["anomalies"], {})
        self.assertTrue(ev010["site_set_vs_predicate"]["exact"])

        ev110 = entries["CS_EVENT_110_00"]
        self.assertEqual(ev110["closure"], ["CS_EVENT_110_00"])
        self.assertEqual(ev110["environments_evaluated"], 2)
        self.assertEqual(ev110["award_count_range_distribution"], {"0..0": 1, "1..1": 1})
        self.assertEqual(ev110["award_site_set_distribution"], {"none": 1, "CS_EVENT_110_00#28": 1})
        self.assertEqual(ev110["site_set_vs_predicate"]["predicate"], "fam_overkill")
        self.assertEqual(ev110["site_set_vs_predicate"]["table"], {
            "CS_EVENT_110_00#28": {"True": 1, "False": 0},
            "none": {"True": 0, "False": 1},
        })
        self.assertTrue(ev110["site_set_vs_predicate"]["exact"])
        self.assertEqual(ev110["witness_environments"]["1..1|CS_EVENT_110_00#28"]["fam_overkill"], True)
        self.assertEqual(ev110["witness_environments"]["0..0|none"]["fam_overkill"], False)

        win = entries["CS_Battle_Win"]
        self.assertEqual(win["closure_size"], 12)
        self.assertIn("CS_EVENT_110_00", win["closure"])
        self.assertEqual(win["environments_evaluated"], 9216)
        self.assertEqual(win["award_count_range_distribution"], {"1..1": 9216})
        self.assertEqual(win["overall_min_awards"], 1)
        self.assertEqual(win["overall_max_awards"], 1)
        self.assertEqual(win["award_site_set_distribution"], {
            "CS_Battle_Win#125": 8640,
            "CS_EVENT_110_00#28": 576,
        })
        self.assertEqual(win["addcoin_sites_in_closure"], [
            "CS_Battle_Win#125|pc=26",
            "CS_EVENT_110_00#28|pc=40",
        ])
        sp = win["site_set_vs_predicate"]
        self.assertEqual(sp["predicate"], "game_level == 3 and key_items_return_on_win and fam_overkill")
        self.assertTrue(sp["exact"])
        self.assertEqual(sp["table"]["CS_EVENT_110_00#28"], {"True": 576, "False": 0})
        self.assertEqual(sp["table"]["CS_Battle_Win#125"], {"True": 0, "False": 8640})
        self.assertEqual(win["anomalies"], {})
        for name, e in entries.items():
            self.assertEqual(e["closure_validation"]["jump_label_mismatches"], 0, name)
            self.assertEqual(e["closure_validation"]["unresolved_runscripts"], 0, name)
            self.assertEqual(e["anomalies"], {}, name)

        # Non-productive external-input wait loop in CS_EVENT_230_00
        loop = win["event_loops"]["CS_EVENT_230_00@97->75"]
        self.assertEqual(loop["target_label"], "運命の選択")
        self.assertEqual(loop["target_class"], "CBS_Command_Label")
        self.assertFalse(loop["region_has_addcoin"])
        self.assertEqual(loop["region_provenance"], {"direct": [], "via_runscript": []})

        sens = ev["event_script_sweep"]["sensitivity_demo_build_true_false_CS_Battle_Win"]
        self.assertEqual(sens["environments_evaluated"], 18432)
        self.assertEqual(sens["overall_min_awards"], 1)
        self.assertEqual(sens["overall_max_awards"], 1)
        self.assertEqual(sens["award_count_range_distribution"], {"1..1": 18432})

    def test_global_structure_counts(self):
        ev = load_evidence()
        g = ev["event_script_sweep"]["global_structure"]
        self.assertEqual(g["scripts"], 126)
        self.assertEqual(g["jump_targets"], 65)
        self.assertEqual(g["jump_label_mismatches"], [])
        self.assertEqual(g["runscripts"], 153)
        self.assertEqual(g["resolved_runscripts"], 152)
        self.assertEqual(g["unresolved_runscripts"], [{
            "asset": "CS_Serach_ConfirmFinishSearch",
            "export_index": 44,
            "target": "CS_EVENT_060_00",
        }])

    def test_markfamwon_polarity_and_kismet_anchors(self):
        ev = load_evidence()
        kb = ev["bustbartender_kismet"]["bustbartender"]
        self.assertTrue(kb["all_checks_pass"])
        self.assertEqual(len(kb["checks"]), 13)
        for c in kb["checks"]:
            self.assertTrue(c["pass"], f"{c['name']}: {c['detail']}")
        by_name = {c["name"]: c for c in kb["checks"]}
        self.assertEqual(kb["markfamwon_selection"], {
            "markfamwon_true_selects": "CS_EVENT_010_00",
            "markfamwon_false_selects": "CS_Battle_Win",
        })
        self.assertEqual(kb["export_count"], 31)
        self.assertEqual(kb["function_count"], 29)
        self.assertEqual(kb["execute_ubergraph_statements"], 334)
        sw = by_name["runscriptasync_switch_4546"]["detail"]
        self.assertEqual(sw["offset"], 4546)
        self.assertEqual(sw["call"], "CBS_AsyncAction_RunScript:RunScriptAsync")
        self.assertEqual(sw["index_term"], "Temp_bool_Variable")
        self.assertEqual(sw["case_false_var"], "Temp_object_Variable_2")
        self.assertEqual(sw["case_true_var"], "Temp_object_Variable_1")
        self.assertEqual(kb["function_entries"]["PopCoin"], 8364)
        self.assertEqual(kb["function_entries"]["Start Select Reward Item"], 7302)
        self.assertEqual(kb["eventreceived_344672_entry"], 5625)
        pop = by_name["popcoin_localcall_only_5828"]["detail"]
        self.assertEqual(pop["localcall_offsets"], [5828])
        self.assertEqual(pop["owner_function_entry"], 5625)
        bind = by_name["eventreceived_344672_binding_7422"]["detail"]
        self.assertEqual(bind["bind_delegate_offsets"], [7422])
        self.assertEqual(bind["wait_event_offset"], 7332)
        self.assertEqual(bind["localcalls_to_start_select_reward_item"], [])
        self.assertEqual(by_name["popcoin_delay_resume_8518"]["detail"]["resume_offset"], 1536)
        add = ev["bustbartender_kismet"]["addcoinbattlewin"]
        self.assertEqual(add["export_count"], 4)
        self.assertEqual(add["function_count"], 2)
        self.assertEqual(add["ubergraph_export_index"], 3)
        self.assertEqual(add["statement_count"], 18)
        self.assertEqual(add["add_coin_offsets"], [136])

    def test_exe_markfamwon_impl_polarity(self):
        ev = load_evidence()
        exe = ev["exe_markfamwon"]
        self.assertTrue(exe["all_checks_pass"])
        for c in exe["checks"]:
            self.assertTrue(c["pass"], c["name"])
        self.assertEqual(exe["exe"], {
            "sha256": "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
            "size_bytes": 151393064,
            "image_base": "0x140000000",
        })
        impl = exe["markfamwon_impl"]
        self.assertEqual(impl["va"], "0x144e0d530")
        self.assertEqual(impl["name_va"], "0x1478e2c00")
        self.assertEqual(impl["first_win_flag_offset"], "0x1b8")
        self.assertEqual(impl["false_ret_branch_va"], "0x144e0d5db")
        self.assertEqual(impl["true_ret_branch_va"], "0x144e0d5e8")
        self.assertEqual(impl["true_return_va"], "0x144e0d61a")
        self.assertIn("first win", impl["polarity"]["true_means"])
        self.assertIn("already won", impl["polarity"]["false_means"])
        detail = {c["name"]: c["detail"] for c in exe["checks"]}["impl_body_and_key_instructions"]
        self.assertEqual(detail["instruction_count"], 64)
        self.assertEqual(detail["first_va"], "0x144e0d530")
        self.assertEqual(detail["last_va"], "0x144e0d621")
        self.assertTrue(all(detail["key_instructions"].values()), detail["key_instructions"])
        self.assertEqual(detail["writes_flag_0x1b8"], ["0x144e0d5e8"])
        self.assertEqual(detail["reads_flag_0x1b8"], ["0x144e0d5d2"])
        self.assertEqual(len(detail["conditional_branch_targets_in_body"]), 8)
        self.assertTrue(all(detail["conditional_branch_targets_in_body"].values()))

    def test_scanrefs_corroboration(self):
        ev = load_evidence()
        scan = ev["scanrefs_corroboration"]
        self.assertTrue(scan["all_checks_pass"])
        self.assertEqual(scan["packages_scanned"], 3672)
        self.assertEqual(scan["packages_failed"], 0)
        self.assertEqual(scan["matching_packages"], 3)
        self.assertEqual(len(scan["pattern"].split("|")), 9)
        files = {m["file"]: m for m in scan["matches"]}
        bust = files["Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset"]
        self.assertEqual(len(bust["matched_names"]), 9)
        self.assertEqual(bust["matched_imports"], [])
        others = [m for f, m in files.items() if "BustBartender" not in f]
        self.assertEqual(len(others), 2)
        for m in others:
            self.assertEqual(m["matched_names"], ["PopCoinUI"])
            self.assertEqual(m["matched_imports"], [])

    def test_helper_semantics(self):
        mod = load_module()
        self.assertEqual(mod._parse_op(None), "Equal")
        self.assertEqual(mod._cond_op_expected({}), ("Equal", 1))
        self.assertEqual(mod._cond_op_expected({"Op": 5, "Value": 4}), ("GreaterOrEqual", 4))
        for op, expect in ((0, "Equal"), (1, "NotEqual"), (2, "Less"), (3, "LessOrEqual"),
                           (4, "Greater"), (5, "GreaterOrEqual")):
            self.assertEqual(mod._parse_op(op), expect)
        dom = mod.representative_domain("x", {"kind": "int", "predicates": ["GreaterOrEqual:2", "GreaterOrEqual:4"]})
        self.assertEqual(dom, [0, 2, 4])
        dom2 = mod.representative_domain("x", {"kind": "int", "predicates": ["Equal:2", "Equal:30"]})
        self.assertEqual(dom2, [0, 2, 30])

    def test_check_mode_is_deterministic(self):
        proc = run_tool(["--check"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn(f"OK {EVIDENCE}", proc.stdout)
        self.assertIn(f"OK {EVIDENCE_MD}", proc.stdout)
        self.assertEqual(proc.stdout.count("OK "), 2)

    def test_regeneration_matches_committed_bytes(self):
        with tempfile.TemporaryDirectory(prefix="a17_f2_") as td:
            jpath = Path(td) / "out.json"
            mpath = Path(td) / "out.md"
            proc = run_tool(["--json-out", str(jpath), "--md-out", str(mpath)])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("verdicts: single_award=CONFIRMED_STATIC polarity=CONFIRMED", proc.stdout)
            self.assertEqual(jpath.read_bytes(), EVIDENCE.read_bytes())
            self.assertEqual(mpath.read_bytes(), EVIDENCE_MD.read_bytes())


if __name__ == "__main__":
    unittest.main()
