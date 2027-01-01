#!/usr/bin/env python3
"""Tests for tools/parity/fix12_agent15_t26_award_paths.py (stdlib unittest only).

Run from the repo root:
  python -X utf8 tests/parity/test_fix12_agent15_t26_award_paths.py -v
  python -m unittest discover -s tests/parity -p "test_fix12_agent15_t26_award_paths.py" -v

The committed evidence (reports/evidence/fix12/agent15/t26_award_paths.json)
was emitted with the original shipping exe pinned at sha256
9c657b7870...aa082.  CI without the original cache still runs the offline
checks; the full exe byte/string check is exercised when the original exe is
present (or DG_ORIGINAL_EXE points at it).
"""

from __future__ import annotations

import copy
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
TOOL = REPO / "tools" / "parity" / "fix12_agent15_t26_award_paths.py"
EVIDENCE = REPO / "reports" / "evidence" / "fix12" / "agent15" / "t26_award_paths.json"
MARKDOWN = REPO / "reports" / "evidence" / "fix12" / "agent15" / "t26_award_paths.md"
PROBE = REPO / "reports" / "evidence" / "fix12" / "agent15" / "state_probe_t26_award_paths.json"
SCAN_REFS = REPO / "reports" / "evidence" / "fix12" / "agent15" / "scan_refs_t26_award_paths.json"
DECODED = REPO / "analysis" / "gameplay" / "event_scripts_decoded.json"
HANDLERS = REPO / "src" / "story" / "src" / "recovered_core_handlers.cpp"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"

PINNED_SOURCE_SHA256 = {
    "probe": "d61d3ba252085f37d2e95c53051c7c10e744280d72d75e002aad8613bd2255c6",
    "scan_refs": "edb440b2cf41c97e2e94da0fb8a57e5d91d9ab4b5bb39a394814d7f29928d0b2",
    "decoded": "4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c",
    "handlers": "f083d35af72a4ab77f677408a6903fe1310193e7471fe45b62b02f24493eb0d4",
}

OLD_SESSION_FIXTURE = r'''
static EventResult old_owner_both(SessionContext& ctx) {
    ctx.run_script("CS_EVENT_010_00", true);
    ctx.run_script("CS_Battle_Win", true);
    ctx.progress->add_coin(-charged);
    if (reward.coins != 0) {
        ctx.progress->add_coin(reward.coins);
    }
    return EventResult::Consumed;
}
'''

FIXED_SESSION_FIXTURE = r'''
// Historical old code (commented out, must not count):
// ctx.run_script("CS_EVENT_010_00", true);
// ctx.run_script("CS_Battle_Win", true);
/* ctx.progress->add_coin(reward.coins); */
int award_victory_coin(SessionContext& ctx, std::string_view state, std::uint64_t tick) {
    const scoring::VictoryCoinReward reward = evaluate_session_victory_coin(ctx);
    if (reward.coins != 0) {
        ctx.progress->add_coin(reward.coins);
    }
    return reward.coins;
}
static EventResult fixed_owner(SessionContext& ctx) {
    ctx.progress->add_coin(-charged);
    const bool mark_fam_won_result = ctx.progress->mark_fam_won();
    const std::string script_id =
        mark_fam_won_result ? "CS_EVENT_010_00" : "CS_Battle_Win";
    ctx.run_script(script_id, true);
    if (plan.runs_add_coin_battle_win) {
        award_victory_coin(ctx, "BustBartender", 0);
    }
    return EventResult::Consumed;
}
'''

REVERSED_SESSION_FIXTURE = r'''
static EventResult reversed_owner(SessionContext& ctx) {
    ctx.progress->add_coin(-charged);
    const std::string script_id =
        mark_fam_won_result ? "CS_Battle_Win" : "CS_EVENT_010_00";
    ctx.run_script(script_id, true);
    return EventResult::Consumed;
}
'''


def load_tool():
    spec = importlib.util.spec_from_file_location("fix12_agent15_t26_award_paths", TOOL)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def canonical_digest(ev):
    body = {k: v for k, v in ev.items() if k != "evidence_digest"}
    raw = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def run_tool(args, cwd=REPO):
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(TOOL)] + args,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )


def find_asset(probe, suffix):
    for asset in probe["assets"]:
        if str(asset.get("file", "")).endswith(suffix):
            return asset
    raise AssertionError(f"asset missing: {suffix}")


def ubergraph_export(asset):
    for exp in asset["exports"]:
        if exp.get("export_type") == "Function" and str(exp.get("name", "")).startswith("ExecuteUbergraph_"):
            return exp
    raise AssertionError("ubergraph export missing")


class Fix12Agent15T26AwardPathsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = load_tool()
        cls.ev = json.loads(EVIDENCE.read_text(encoding="utf-8"))

    # ---- committed evidence pins -------------------------------------------------

    def test_evidence_schema_digest_and_pins(self):
        ev = self.ev
        self.assertEqual(ev["schema"], "dgps4.fix12.agent15.t26_award_paths/1")
        self.assertEqual(ev["tool"], "tools/parity/fix12_agent15_t26_award_paths.py")
        self.assertRegex(ev["evidence_digest"], r"^[0-9a-f]{64}$")
        self.assertEqual(canonical_digest(ev), ev["evidence_digest"])
        self.assertTrue(ev["checks_pass"])
        self.assertEqual(ev["failed_verdicts"], [])
        for key, sha in PINNED_SOURCE_SHA256.items():
            self.assertEqual(ev["sources"][key]["sha256"], sha, key)
        exe = ev["exe"]
        self.assertTrue(exe["present"])
        self.assertEqual(exe["sha256"], EXE_SHA256)
        self.assertEqual(exe["size"], 151393064)
        self.assertTrue(exe["ok"])

    def test_verdicts_all_pass_except_runtime_blocked(self):
        verdicts = self.ev["verdicts"]
        expected = {
            "probe_integrity": "PASS",
            "bust_bartender_award_only_in_popcoin": "PASS",
            "popcoin_statically_orphaned": "PASS",
            "switchvalue_polarity_true_event010_false_battlewin": "PASS",
            "runscript_async_callbacks_noop": "PASS",
            "add_coin_battle_win_latent_award": "PASS",
            "add_coin_battle_win_unguarded_array_get": "PASS",
            "decoded_award_occurrences_4_root_direct": "PASS",
            "decoded_hide_coin_ui_occurrences_6": "PASS",
            "port_add_coin_battle_win_conformance": "PASS",
            "port_bp_award_no_progress_mutation": "PASS",
            "exe_markfamwon_and_strings": "PASS",
            "runtime_executed_path": "UNRESOLVED_STATIC_BLOCKED_RUNTIME",
        }
        self.assertEqual({k: v["status"] for k, v in verdicts.items()}, expected)

    def test_bust_bartender_kismet_pins(self):
        b = self.ev["original_bust_bartender"]
        self.assertEqual(b["ubergraph"]["stmt_count"], 334)
        self.assertEqual(b["ubergraph"]["script_expression_count"], 334)
        self.assertEqual(b["ubergraph"]["base_return_pc"], 8573)
        self.assertEqual(b["functions"]["entry_count"], 26)
        self.assertEqual(b["functions"]["direct_body_functions"], ["Add SpecialItems", "AddRewardByRandom"])
        self.assertEqual(b["award_sites"]["calc_victory_coin_reward_pcs"], [1596])
        self.assertEqual(b["award_sites"]["add_coin_pcs"], [1646])
        self.assertEqual(
            b["reachability_summary"]["functions_reaching_award_with_latent"],
            ["EventReceived_344672E54150CD98197E418DAF8970EC", "PopCoin"],
        )
        self.assertEqual(b["reachability_summary"]["functions_reaching_award_without_latent"], [])
        self.assertEqual(b["popcoin"]["entry_pc"], 8364)
        self.assertEqual(b["popcoin"]["call_sites_pc"], [5828])
        self.assertEqual(b["popcoin"]["delay"]["skip_offset"], 1536)
        self.assertEqual(b["popcoin"]["delay"]["uid"], -211763396)
        self.assertEqual(b["popcoin"]["delay3"]["skip_offset"], 1367)
        self.assertEqual(b["popcoin"]["delay3"]["seconds"], 3.0)
        self.assertEqual(b["popcoin"]["out_coin_ui_pc"], 1485)
        self.assertEqual(b["k2_activate_ability"]["recover_coin_flip_field"], "bIsRecoverCoinFlip")
        self.assertEqual(b["k2_activate_ability"]["recover_coin_flip_jump_code_offset"], 6168)
        self.assertEqual(b["k2_activate_ability"]["reaches_award_pcs_with_latent"], [])
        self.assertEqual(b["k2_activate_ability"]["reaches_award_pcs_without_latent"], [])
        self.assertEqual(b["k2_activate_ability"]["reaches_wb_coinflip_create_pc"], 4963)
        self.assertEqual(b["switch_value"]["create_wb_coinflip_pc"], 4963)
        evd = b["event_received_344672"]
        sel = evd["selected_wait_task"]
        self.assertEqual(sel["wait_gameplay_event_pc"], 7332)
        self.assertEqual(sel["tag"], "Bacchus.Event.SkillItem.Selected")
        self.assertEqual(sel["bind_delegate_pcs"], [7422])
        self.assertEqual(sel["entries_reaching_wait_creation_pc"], ["Start Select Reward Item", "Wait Item Select"])
        self.assertEqual(sel["entries_reaching_bind_pc"], ["Start Select Reward Item", "Wait Item Select"])
        for key in ("start_select_reward_item", "wait_item_select"):
            c = b["callers"][key]
            self.assertFalse(c["reaches_award"], key)
            self.assertTrue(c["reaches_selected_wait_creation_pc"], key)
            for field in ("virtual_call_pcs", "local_final_call_pcs", "bind_delegate_pcs", "raw_text_pcs"):
                self.assertEqual(c["refs"][field], [], f"{key}.{field}")

    def test_switchvalue_polarity_and_noop_callbacks(self):
        sw = self.ev["original_bust_bartender"]["switch_value"]
        self.assertEqual(sw["mark_fam_won"]["pc"], 4349)
        self.assertEqual(sw["temp_bool_copy_pcs"], [4391])
        self.assertEqual(sw["script_constants"]["cs_event_010_00"]["pcs"], [4410])
        self.assertEqual(sw["script_constants"]["cs_battle_win"]["pcs"], [4429])
        self.assertEqual(sw["run_script_async_pc"], 4546)
        self.assertEqual(sw["index_term_var"], "Temp_bool_Variable")
        self.assertEqual(sw["true_script"], "CS_EVENT_010_00")
        self.assertEqual(sw["false_script"], "CS_Battle_Win")
        self.assertTrue(sw["index_is_mark_fam_won_result"])
        self.assertTrue(sw["polarity_ok"])
        self.assertTrue(sw["callbacks_all_noop"])
        self.assertEqual(len(sw["callbacks"]), 4)
        self.assertEqual(sorted(sw["callback_bind_pcs"]), [4670, 4734, 4798, 4862])
        for name, cb in sw["callbacks"].items():
            self.assertEqual(cb["region_ops"], ["EX_LetObj", "EX_PopExecutionFlow"], name)
            self.assertEqual(cb["calls_or_coin_tokens"], [], name)
            self.assertTrue(cb["noop"], name)

    def test_add_coin_battle_win_kismet_and_port(self):
        a = self.ev["original_add_coin_battle_win"]
        self.assertEqual(a["entry_pc"], 182)
        self.assertEqual(a["ubergraph"]["stmt_count"], 18)
        self.assertEqual(a["sync_path"], [182, 192, 203, 255, 310, 346, 400, 401])
        self.assertEqual(a["latent_only_pcs"], [26, 56, 106, 136, 177, 15, 25])
        self.assertEqual(
            a["expected_step_order"],
            [182, 192, 203, 255, 310, 346, 400, 401, 26, 56, 106, 136, 177, 15, 25],
        )
        self.assertEqual(
            a["call_tokens_in_order"],
            ["Execute", "GetAllWidgetsOfClass", "Array_Get", "Pop Coin UI", "Delay",
             "CalcVictoryCoinReward", "AddCoin", "FinishExecute"],
        )
        self.assertEqual(a["delay"]["pc"], 346)
        self.assertEqual(a["delay"]["seconds"], 0.5)
        self.assertEqual(a["delay"]["skip_offset"], 26)
        self.assertEqual(a["delay"]["uid"], 1224517412)
        self.assertEqual(a["delay"]["execution_function"], "ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin")
        self.assertEqual(a["award_sites"]["calc_victory_coin_reward_pcs"], [56])
        self.assertEqual(a["award_sites"]["add_coin_pcs"], [136])
        self.assertFalse(a["award_sites"]["reachable_without_latent"])
        self.assertTrue(a["award_sites"]["reachable_with_latent"])
        self.assertEqual(a["widget"]["widget_class"], "WB_MainGame_C")
        self.assertEqual(a["widget"]["widget_action_enum"], "PopCoinUI")
        self.assertEqual(a["array_guard"]["array_get_pc"], 255)
        self.assertTrue(a["array_guard"]["unguarded_array_get"])
        self.assertFalse(a["array_guard"]["array_is_not_empty_guard"])
        port = self.ev["port"]["conformance"]
        self.assertTrue(port["ok"])
        self.assertEqual(port["fields_ok_count"], 19)
        self.assertEqual(port["fields_checked"], 19)
        self.assertEqual(port["mismatches"], [])
        self.assertTrue(port["steps"]["ok"])
        self.assertEqual(port["steps"]["port_count"], 15)
        self.assertTrue(port["call_sequence"]["ok"])
        self.assertTrue(port["execute_add_coin"]["ok"])
        vm = self.ev["vm_and_story"]
        self.assertTrue(vm["ok"])
        self.assertEqual(vm["execution_context_defaults"], {"main_game_widget_count": 0, "victory_coin_reward": 0})
        self.assertEqual(vm["story_src_add_coin_call_sites"], [])
        self.assertEqual(vm["vm_add_coin_call_sites"], [])

    def test_decoded_scripts_pins(self):
        d = self.ev["decoded_scripts"]
        self.assertEqual(d["schema"], "dgps4.event_script_decoded/1")
        self.assertEqual(d["asset_count"], 126)
        self.assertEqual(d["total_exports"], 6547)
        self.assertEqual(d["errors"], [])
        self.assertTrue(d["integrity"]["all_root_refs_resolve"])
        self.assertEqual(d["integrity"]["root_command_ref_issue_count"], 0)
        self.assertEqual(d["award_occurrences_total"], 4)
        self.assertEqual(d["award_command_exports_total"], 4)
        self.assertTrue(d["award_all_root_direct"])
        occ = {o["script"]: o for o in d["award_occurrences"]}
        self.assertEqual(
            {s: o["root_positions"] for s, o in occ.items()},
            {"CS_Battle_Draw": [26], "CS_Battle_Win": [26], "CS_EVENT_010_00": [8], "CS_EVENT_110_00": [40]},
        )
        self.assertEqual(
            {s: o["fingerprint_source_hash"] for s, o in occ.items()},
            {
                "CS_Battle_Draw": 13834586750715580883,
                "CS_Battle_Win": 15521337690423348558,
                "CS_EVENT_010_00": 9881880876859785340,
                "CS_EVENT_110_00": 12380971892116244736,
            },
        )
        self.assertTrue(occ["CS_Battle_Draw"]["root_reachable_from_0"])
        self.assertTrue(occ["CS_Battle_Win"]["root_reachable_from_0"])
        self.assertTrue(occ["CS_EVENT_010_00"]["root_reachable_from_0"])
        self.assertFalse(occ["CS_EVENT_110_00"]["root_reachable_from_0"])
        skips = occ["CS_EVENT_110_00"]["skipped_by_root_jump"]
        self.assertEqual([(j["root_pos"], j["target_index"]) for j in skips], [(22, 48)])
        for s in ("CS_Battle_Win", "CS_EVENT_010_00"):
            pi = occ[s]["preceding_if"]
            self.assertIn("BCS_ChobiCondition_FamOverkill", pi["conditions"])
            self.assertIn("BCS_ChobiCondition_FamOverkill_0", pi["condition_ref_names"])
            self.assertEqual(
                pi["then_commands"],
                ["BCS_ChobiCommand_TiltBoard_0", "BCS_ChobiCommand_ShowOverkillBonus_0"],
            )
            self.assertEqual(occ[s]["nested_refs"], [])
        self.assertEqual(d["hide_occurrences_total"], 6)
        self.assertTrue(d["hide_all_root_direct"])
        hide = {}
        for o in d["hide_occurrences"]:
            hide.setdefault(o["script"], []).extend(o["root_positions"])
        self.assertEqual(
            hide,
            {
                "CS_Battle_Draw": [30],
                "CS_Battle_Win": [53],
                "CS_EVENT_010_00": [20, 41],
                "CS_Search_GetKey_Gold": [10],
                "CS_Search_GetKey_Silver": [10],
            },
        )

    def test_scan_refs_and_exe_pins(self):
        s = self.ev["scan_refs"]
        self.assertEqual(s["schema"], "dgps4.scan_refs/1")
        self.assertEqual(s["packages_scanned"], 3672)
        self.assertEqual(s["packages_failed"], 0)
        self.assertEqual(s["matching_packages"], 19)
        self.assertEqual(s["errors"], [])
        self.assertTrue(s["token_files_ok"])
        self.assertEqual(
            s["token_files"]["Start Select Reward Item"],
            ["Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset"],
        )
        self.assertEqual(
            s["token_files"]["PopCoin"],
            ["Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset"],
        )
        self.assertEqual(
            s["token_files"]["Wait Item Select"],
            ["Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset"],
        )
        self.assertEqual(
            len(s["token_files"]["Bacchus.Event.SkillItem.Selected"]), 4
        )
        self.assertIn(
            "Bacchus/Gameplay/MainGame/State/GA_MainGameState_ChoiseSkillItem.uasset",
            s["token_files"]["Bacchus.Event.SkillItem.Selected"],
        )
        exe = self.ev["exe"]
        mark = exe["pe"]["mark_fam_won"]
        self.assertTrue(exe["pe"]["pe32plus"])
        self.assertEqual(exe["pe"]["image_base"], "0x140000000")
        self.assertEqual(mark["va"], "0x144e0d530")
        self.assertEqual(mark["section"], ".text")
        self.assertEqual(mark["file_offset"], 81840944)
        self.assertTrue(mark["prefix_matches"])
        self.assertTrue(all(mark["pattern_contains"].values()))
        self.assertTrue(exe["mark_fam_won_bytes_ok"])
        self.assertTrue(exe["strings_ok"])
        self.assertEqual(exe["string_counts"]["PopCoin"]["observed"], {"ascii": 0, "utf16": 0})
        self.assertEqual(exe["string_counts"]["Start Select Reward Item"]["observed"], {"ascii": 0, "utf16": 0})
        self.assertEqual(exe["string_counts"]["CalcVictoryCoinReward"]["observed"], {"ascii": 1, "utf16": 0})
        self.assertEqual(exe["string_counts"]["MarkFamWon"]["observed"], {"ascii": 1, "utf16": 0})

    def test_markdown_matches_evidence(self):
        md = MARKDOWN.read_text(encoding="utf-8")
        self.assertIn(self.ev["evidence_digest"], md)
        self.assertIn("Checks pass: `True` (failed: [])", md)
        self.assertIn("`runtime_executed_path` | **UNRESOLVED_STATIC_BLOCKED_RUNTIME**", md)
        self.assertIn("UNRESOLVED_STATIC_BLOCKED_RUNTIME", md)
        self.assertIn("3672 packages scanned", md)
        self.assertIn("Bacchus.Event.SkillItem.Selected", md)
        self.assertNotIn("TODO", md)
        self.assertNotIn("PLACEHOLDER", md)

    # ---- session source classifier ----------------------------------------------

    def test_session_source_classifier_fixtures(self):
        old = self.tool.analyze_session_source(OLD_SESSION_FIXTURE)
        self.assertEqual(old["classification"], "old_owner_both_scripts")
        self.assertFalse(old["polarity_fixed"])
        self.assertTrue(old["both_script_run_calls"])
        self.assertEqual(old["non_award_non_negative_sites"][0]["arg"], "reward.coins")
        fixed = self.tool.analyze_session_source(FIXED_SESSION_FIXTURE)
        self.assertEqual(fixed["classification"], "fixed_polarity_single_award_helper")
        self.assertTrue(fixed["polarity_fixed"])
        self.assertFalse(fixed["both_script_run_calls"])
        self.assertEqual(len(fixed["award_helper_add_coin_sites"]), 1)
        self.assertEqual(fixed["award_helper_add_coin_sites"][0]["arg"], "reward.coins")
        self.assertEqual([s["arg"] for s in fixed["negative_charge_sites"]], ["-charged"])
        self.assertEqual(fixed["non_award_non_negative_sites"], [])
        self.assertEqual(fixed["string_literal_counts"], {"CS_EVENT_010_00": 1, "CS_Battle_Win": 1})
        rev = self.tool.analyze_session_source(REVERSED_SESSION_FIXTURE)
        self.assertFalse(rev["polarity_fixed"])
        self.assertTrue(rev["polarity_ternary_true_battle_win"])
        self.assertNotEqual(rev["classification"], "fixed_polarity_single_award_helper")

    @unittest.skipUnless(
        Path(r"C:\dgps4-a15\work\a20_r2_session.cpp").exists(),
        "agent-20 round-2 snapshot not present on this machine",
    )
    def test_session_source_classifies_a20_snapshot(self):
        text = Path(r"C:\dgps4-a15\work\a20_r2_session.cpp").read_text(encoding="utf-8")
        res = self.tool.analyze_session_source(text)
        self.assertEqual(res["classification"], "fixed_polarity_single_award_helper")
        self.assertEqual(res["award_helper_add_coin_sites"], [{"line": 2024, "arg": "reward.coins"}])
        self.assertEqual([s["arg"] for s in res["negative_charge_sites"]], ["-charged"])

    # ---- deterministic regeneration ---------------------------------------------

    def test_offline_generation_is_deterministic(self):
        with tempfile.TemporaryDirectory() as td:
            a_json = Path(td) / "a.json"
            b_json = Path(td) / "b.json"
            a_md = Path(td) / "a.md"
            b_md = Path(td) / "b.md"
            pa = run_tool(["--skip-exe", "--out", str(a_json), "--markdown", str(a_md)])
            pb = run_tool(["--skip-exe", "--out", str(b_json), "--markdown", str(b_md)])
            self.assertEqual(pa.returncode, 0, pa.stdout + pa.stderr)
            self.assertEqual(pb.returncode, 0, pb.stdout + pb.stderr)
            self.assertEqual(pa.stdout, pb.stdout)
            a_bytes = a_json.read_bytes()
            b_bytes = b_json.read_bytes()
            a_md_text = a_md.read_text(encoding="utf-8")
            b_md_text = b_md.read_text(encoding="utf-8")
        self.assertEqual(a_bytes, b_bytes)
        self.assertEqual(a_md_text, b_md_text)
        self.assertIn("PASS", pa.stdout)
        self.assertIn("exe=skipped", pa.stdout)
        fresh = json.loads(a_bytes.decode("utf-8"))
        self.assertEqual(fresh["verdicts"]["exe_markfamwon_and_strings"]["status"], "SKIP")
        self.assertTrue(fresh["checks_pass"])

    def test_full_generation_matches_committed_when_sources_unchanged(self):
        exe = Path(os.environ.get("DG_ORIGINAL_EXE", str(DEFAULT_EXE)))
        if not exe.exists():
            self.skipTest("original shipping exe not present")
        with tempfile.TemporaryDirectory() as td:
            a_json = Path(td) / "a.json"
            b_json = Path(td) / "b.json"
            a_md = Path(td) / "a.md"
            b_md = Path(td) / "b.md"
            pa = run_tool(["--exe", str(exe), "--out", str(a_json), "--markdown", str(a_md)])
            pb = run_tool(["--exe", str(exe), "--out", str(b_json), "--markdown", str(b_md)])
            self.assertEqual(pa.returncode, 0, pa.stdout + pa.stderr)
            self.assertEqual(pb.returncode, 0, pb.stdout + pb.stderr)
            self.assertEqual(pa.stdout, pb.stdout)
            a_bytes = a_json.read_bytes()
            b_bytes = b_json.read_bytes()
            fresh_md = a_md.read_text(encoding="utf-8")
        self.assertEqual(a_bytes, b_bytes)
        fresh = json.loads(a_bytes.decode("utf-8"))
        if fresh["session_source"]["sha256"] == self.ev["session_source"]["sha256"]:
            self.assertEqual(fresh["evidence_digest"], self.ev["evidence_digest"])
            self.assertEqual(fresh_md, MARKDOWN.read_text(encoding="utf-8"))

    # ---- mutation tests ----------------------------------------------------------

    def test_mutation_switchvalue_case_swap_detected_end_to_end(self):
        probe = json.loads(PROBE.read_text(encoding="utf-8"))
        bust = find_asset(probe, "GA_MainGameState_BustBartender.uasset")
        ub = ubergraph_export(bust)
        hit = 0
        for i, stmt in enumerate(ub["kismet"]):
            if "EX_SwitchValue" in stmt:
                mutated = stmt.replace("CaseIndexValueTerm:EX_True()", "@@T@@").replace(
                    "CaseIndexValueTerm:EX_False()", "CaseIndexValueTerm:EX_True()"
                ).replace("@@T@@", "CaseIndexValueTerm:EX_False()")
                self.assertNotEqual(mutated, stmt)
                ub["kismet"][i] = mutated
                hit += 1
        self.assertEqual(hit, 1)
        parsed = self.tool.analyze_bust_bartender(bust)
        self.assertFalse(parsed["switch_value"]["polarity_ok"])
        self.assertEqual(parsed["switch_value"]["true_script"], "CS_Battle_Win")
        self.assertEqual(parsed["switch_value"]["false_script"], "CS_EVENT_010_00")
        with tempfile.TemporaryDirectory() as td:
            mprobe = Path(td) / "probe.json"
            mprobe.write_text(json.dumps(probe), encoding="utf-8")
            out = Path(td) / "out.json"
            md = Path(td) / "out.md"
            proc = run_tool([
                "--probe", str(mprobe), "--skip-exe", "--out", str(out), "--markdown", str(md),
            ])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            ev = json.loads(out.read_text(encoding="utf-8"))
        self.assertFalse(ev["checks_pass"])
        self.assertIn("switchvalue_polarity_true_event010_false_battlewin", ev["failed_verdicts"])
        self.assertNotIn("probe_integrity", ev["failed_verdicts"])

    def test_mutation_remove_delay_skip_offset_detected(self):
        probe = json.loads(PROBE.read_text(encoding="utf-8"))
        add = find_asset(probe, "BP_ChobiCommand_AddCoinBattleWin.uasset")
        ub = ubergraph_export(add)
        hit = 0
        for i, stmt in enumerate(ub["kismet"]):
            if "EX_SkipOffsetConst(Value=26)" in stmt:
                ub["kismet"][i] = stmt.replace("EX_SkipOffsetConst(Value=26)", "")
                hit += 1
        self.assertEqual(hit, 1)
        parsed = self.tool.analyze_add_coin_battle_win(add)
        self.assertIsNone(parsed["delay"]["skip_offset"])
        self.assertIsNone(parsed["latent_resume_pc"])
        self.assertFalse(parsed["award_sites"]["reachable_with_latent"])
        self.assertEqual(parsed["expected_step_order"], [182, 192, 203, 255, 310, 346, 400, 401])
        self.assertNotIn(26, parsed["latent_only_pcs"])
        self.assertNotIn(136, parsed["latent_only_pcs"])
        with tempfile.TemporaryDirectory() as td:
            mprobe = Path(td) / "probe.json"
            mprobe.write_text(json.dumps(probe), encoding="utf-8")
            out = Path(td) / "out.json"
            md = Path(td) / "out.md"
            proc = run_tool([
                "--probe", str(mprobe), "--skip-exe", "--out", str(out), "--markdown", str(md),
            ])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            ev = json.loads(out.read_text(encoding="utf-8"))
        self.assertIn("add_coin_battle_win_latent_award", ev["failed_verdicts"])

    def test_mutation_add_extra_addcoin_site_detected(self):
        probe = json.loads(PROBE.read_text(encoding="utf-8"))
        add = find_asset(probe, "BP_ChobiCommand_AddCoinBattleWin.uasset")
        ub = ubergraph_export(add)
        ub["kismet"].append(
            "EX_FinalFunction<Function'/Script/ChobiScript.BCS_PlayerProgressSubsystem:Extra'>@999 "
            "StackNode=Function'/Script/ChobiScript.BCS_PlayerProgressSubsystem:AddCoin'"
        )
        ub["script_expression_count"] = len(ub["kismet"])
        parsed = self.tool.analyze_add_coin_battle_win(add)
        self.assertEqual(parsed["award_sites"]["add_coin_pcs"], [136, 999])
        self.assertEqual(parsed["ubergraph"]["stmt_count"], 19)
        # Port conformance pins the original 18-statement original; extra site breaks the pin.
        handlers = HANDLERS.read_text(encoding="utf-8")
        port = self.tool.parse_port_handlers(handlers)
        conformance = self.tool.check_port_conformance(port, parsed)
        self.assertFalse(conformance["ok"])
        self.assertIn("ubergraph_expr_count", [m["field"] for m in conformance["mismatches"]])

    def test_mutation_port_step_pc_and_execute_add_coin_side_effect(self):
        text = HANDLERS.read_text(encoding="utf-8")
        old_step = '{346,\n       "KismetSystemLibrary:Delay(self, 0.5'
        self.assertEqual(text.count(old_step), 1)
        mutated = text.replace(old_step, '{347,\n       "KismetSystemLibrary:Delay(self, 0.5')
        with tempfile.TemporaryDirectory() as td:
            mh = Path(td) / "handlers.cpp"
            mh.write_text(mutated, encoding="utf-8")
            out = Path(td) / "out.json"
            md = Path(td) / "out.md"
            proc = run_tool([
                "--handlers", str(mh), "--skip-exe", "--out", str(out), "--markdown", str(md),
            ])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            ev = json.loads(out.read_text(encoding="utf-8"))
        self.assertIn("port_add_coin_battle_win_conformance", ev["failed_verdicts"])
        self.assertFalse(ev["port"]["conformance"]["steps"]["ok"])
        self.assertFalse(ev["port"]["conformance"]["steps"]["pc_order_ok"])
        probe_obj = json.loads(PROBE.read_text(encoding="utf-8"))
        add = self.tool.analyze_add_coin_battle_win(find_asset(probe_obj, "BP_ChobiCommand_AddCoinBattleWin.uasset"))
        port = self.tool.parse_port_handlers(text)
        mutation = "result.coin_balance_delta = result.reward;"
        self.assertEqual(port["execute_add_coin"]["coin_balance_delta_assign_from_reward"], True)
        bad = text.replace(mutation, mutation + "\n    ctx.progress->add_coin(result.reward);", 1)
        bad_port = self.tool.parse_port_handlers(bad)
        self.assertFalse(bad_port["execute_add_coin"]["no_progress_mutation"])
        self.assertEqual(len(bad_port["execute_add_coin"]["progress_add_coin_call_sites"]), 1)
        conf = self.tool.check_port_conformance(bad_port, add)
        self.assertFalse(conf["ok"])
        self.assertFalse(conf["execute_add_coin"]["ok"])
        # Field mismatch (widget class) is also caught.
        bad_field = text.replace('p.widget_class = "WB_MainGame_C";', 'p.widget_class = "WB_Other_C";', 1)
        self.assertNotEqual(bad_field, text)
        conf2 = self.tool.check_port_conformance(self.tool.parse_port_handlers(bad_field), add)
        self.assertFalse(conf2["ok"])
        self.assertIn("widget_class", [m["field"] for m in conf2["mismatches"]])

    def test_mutation_decoded_award_nested_inside_if_detected(self):
        decoded = json.loads(DECODED.read_text(encoding="utf-8"))
        asset = next(a for a in decoded["assets"] if a["asset_path"].endswith("CS_Battle_Win"))
        exports = asset["exports"]
        by_pkg = {int(e["export_index"]) + 1: e for e in exports}
        root = next(e for e in exports if e.get("is_root"))
        cmds_prop = next(p for p in root["properties"] if p["name"] == "Commands")
        cmds = cmds_prop["value"]
        self.assertEqual(cmds[26]["name"], "BP_ChobiCommand_AddCoinBattleWin_C_1")
        if_exp = by_pkg[cmds[25]["package_index"]]
        self.assertEqual(if_exp["class_name"], "CBS_Command_If")
        then_prop = next(p for p in if_exp["properties"] if p["name"] == "ThenCommands")
        moved = cmds.pop(26)
        then_prop["value"].append(moved)
        parsed = self.tool.analyze_decoded_scripts(decoded)
        win_occ = [o for o in parsed["award_occurrences"] if o["script"] == "CS_Battle_Win"]
        self.assertEqual(len(win_occ), 1)
        self.assertEqual(win_occ[0]["root_positions"], [])
        self.assertEqual(len(win_occ[0]["nested_refs"]), 1)
        self.assertEqual(win_occ[0]["nested_refs"][0]["holder_class"], "CBS_Command_If")
        self.assertFalse(parsed["award_all_root_direct"])
        self.assertEqual(parsed["award_occurrences_total"], 3)
        with tempfile.TemporaryDirectory() as td:
            mdec = Path(td) / "decoded.json"
            mdec.write_text(json.dumps(decoded), encoding="utf-8")
            out = Path(td) / "out.json"
            md = Path(td) / "out.md"
            proc = run_tool([
                "--decoded", str(mdec), "--skip-exe", "--out", str(out), "--markdown", str(md),
            ])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            ev = json.loads(out.read_text(encoding="utf-8"))
        self.assertIn("decoded_award_occurrences_4_root_direct", ev["failed_verdicts"])

    def test_mutation_remove_decoded_award_occurrence_detected(self):
        decoded = json.loads(DECODED.read_text(encoding="utf-8"))
        asset = next(a for a in decoded["assets"] if a["asset_path"].endswith("CS_EVENT_110_00"))
        root = next(e for e in asset["exports"] if e.get("is_root"))
        cmds = next(p for p in root["properties"] if p["name"] == "Commands")["value"]
        self.assertTrue(cmds[40]["name"].startswith("BP_ChobiCommand_AddCoinBattleWin_C"))
        del cmds[40]
        parsed = self.tool.analyze_decoded_scripts(decoded)
        self.assertEqual(parsed["award_occurrences_total"], 3)
        ev110 = [o for o in parsed["award_occurrences"] if o["script"] == "CS_EVENT_110_00"]
        self.assertEqual(len(ev110), 1)
        self.assertEqual(ev110[0]["root_positions"], [])
        # HideCoinUI has no occurrence in CS_EVENT_110_00; other scripts unaffected.
        self.assertEqual([o for o in parsed["hide_occurrences"] if o["script"] == "CS_EVENT_110_00"], [])
        self.assertEqual(parsed["hide_occurrences_total"], 6)

    def test_mutation_missing_skip_in_decoded_cs_event_110_jump_reachability(self):
        decoded = json.loads(DECODED.read_text(encoding="utf-8"))
        asset = next(a for a in decoded["assets"] if a["asset_path"].endswith("CS_EVENT_110_00"))
        exports = asset["exports"]
        by_pkg = {int(e["export_index"]) + 1: e for e in exports}
        root = next(e for e in exports if e.get("is_root"))
        cmds = next(p for p in root["properties"] if p["name"] == "Commands")["value"]
        jump_exp = by_pkg[cmds[22]["package_index"]]
        self.assertEqual(jump_exp["class_name"], "CBS_Command_Jump")
        target_prop = next(p for p in jump_exp["properties"] if p["name"] == "TargetPath")
        self.assertEqual(target_prop["value"][0]["Index"], 48)
        target_prop["value"] = [{"Section": "None", "Index": 40}]
        parsed = self.tool.analyze_decoded_scripts(decoded)
        occ = next(o for o in parsed["award_occurrences"] if o["script"] == "CS_EVENT_110_00")
        self.assertTrue(occ["root_reachable_from_0"])
        self.assertEqual(occ["skipped_by_root_jump"], [])

    def test_mutation_exe_missing_is_skip_not_fail(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out.json"
            md = Path(td) / "out.md"
            proc = run_tool([
                "--exe", str(Path(td) / "missing.exe"), "--out", str(out), "--markdown", str(md),
            ])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            ev = json.loads(out.read_text(encoding="utf-8"))
        self.assertFalse(ev["exe"]["present"])
        self.assertTrue(ev["exe"]["skipped"])
        self.assertEqual(ev["verdicts"]["exe_markfamwon_and_strings"]["status"], "SKIP")
        self.assertTrue(ev["checks_pass"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
