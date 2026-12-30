#!/usr/bin/env python3
"""Tests for p07 helper (agent-27) artifacts: U13 / B3 / U20.

These tests are self-contained (no original executable required). They verify:
  * the pure float32/SSE models against committed deterministic vectors;
  * the committed analysis/rev/p07_agent27_verify.json artifact structure and
    all pass flags (generated against the original shipping exe + StateProbe);
  * that tools/rev/p07_agent27_probe.py still passes with --skip-exe using only
    repo artifacts and the pure models;
  * U13/B3/U20 static assertions (play-rate algebra, LeftOnly retry resolver,
    gauge static ordering recorded in the vectors artifact).

Run from the repo root:
    python -m unittest tests.rev.test_p07_agent27 -v
(also works via: python tests/rev/test_p07_agent27.py -v)
"""

from __future__ import annotations

import importlib.util
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PROBE_PATH = REPO / "tools" / "rev" / "p07_agent27_probe.py"
VERIFY_PATH = REPO / "analysis" / "rev" / "p07_agent27_verify.json"
VECTORS_PATH = REPO / "analysis" / "rev" / "p07_agent27_vectors.json"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


PROBE = load_module("p07_agent27_probe_under_test", PROBE_PATH)


class U13ModelTests(unittest.TestCase):
    def test_get_end_time_shipped_change_animation(self):
        end_time = PROBE.get_end_time(30001, 60000, 1)
        self.assertEqual(end_time, 0.5000166893005371)
        self.assertEqual(PROBE.f32_bits(end_time), 0x3F000118)
        self.assertEqual(PROBE.get_start_time(0, 60000, 1), 0.0)
        self.assertEqual(PROBE.f32_bits(PROBE.get_start_time(0, 60000, 1)), 0)

    def test_get_end_time_not_display_rate(self):
        # DisplayRate is 20/1, but GetEndTime uses TickResolution 60000/1.
        self.assertNotEqual(
            PROBE.get_end_time(30001, 60000, 1),
            PROBE.f32(30001 / 20.0),
        )

    def test_sse_min_max_nan_and_zero_division(self):
        nan = math.nan
        # MINSS dst, src: NaN -> src (second operand)
        self.assertEqual(PROBE.sse_minss(nan, PROBE.f32(1.0)), 1.0)
        self.assertEqual(PROBE.sse_minss(PROBE.f32(2.0), PROBE.f32(1.0)), 1.0)
        self.assertEqual(PROBE.sse_minss(PROBE.f32(-2.0), PROBE.f32(1.0)), -2.0)
        # MAXSS dst, src: NaN -> src (second operand)
        self.assertEqual(PROBE.sse_maxss(nan, PROBE.f32(0.0)), 0.0)
        self.assertEqual(PROBE.sse_maxss(PROBE.f32(-1.0), PROBE.f32(0.0)), 0.0)
        self.assertEqual(PROBE.sse_maxss(PROBE.f32(0.5), PROBE.f32(0.0)), 0.5)
        # DIVSS
        self.assertTrue(math.isnan(PROBE.sse_divss(0.0, 0.0)))
        self.assertEqual(PROBE.sse_divss(3.0, 0.0), math.inf)
        self.assertEqual(PROBE.sse_divss(-3.0, 0.0), -math.inf)
        self.assertEqual(PROBE.sse_divss(6.0, 2.0), 3.0)

    def test_alcohol_update_effect_duration_shipped_defaults(self):
        expected = {
            0: 0.5,
            1: 0.5,
            2: 0.625,
            3: 0.75,
            4: 0.875,
            5: 1.0,
            6: 1.0,
            10: 1.0,
            35: 1.0,
            100: 1.0,
            -7: 0.5,
            1000: 1.0,
        }
        for count, exp in expected.items():
            with self.subTest(count=count):
                self.assertEqual(PROBE.alcohol_update_effect_duration(count), exp)
        self.assertEqual(PROBE.f32_bits(PROBE.alcohol_update_effect_duration(2)), 0x3F200000)
        self.assertEqual(PROBE.f32_bits(PROBE.alcohol_update_effect_duration(3)), 0x3F400000)
        self.assertEqual(PROBE.f32_bits(PROBE.alcohol_update_effect_duration(4)), 0x3F600000)

    def test_alcohol_update_effect_duration_degenerate_range(self):
        # range_max == range_min -> division by zero in DIVSS.
        # 0/0 = NaN -> MINSS gives 1.0f -> duration_max.
        self.assertEqual(
            PROBE.alcohol_update_effect_duration(5, 0.5, 1.0, 5, 5), 1.0
        )
        # +inf -> MINSS 1.0 -> duration_max
        self.assertEqual(
            PROBE.alcohol_update_effect_duration(6, 0.5, 1.0, 5, 5), 1.0
        )
        # -inf -> MINSS -inf -> MAXSS 0.0 -> duration_min
        self.assertEqual(
            PROBE.alcohol_update_effect_duration(4, 0.5, 1.0, 5, 5), 0.5
        )

    def test_alcohol_update_effect_duration_float32_steps(self):
        # Verify binary32 rounding is applied after each SSE operation:
        # c=2: 0.25f * (1.0f-0.5f) + 0.5f = 0.625 exactly
        # Non-dyadic range: (count - 0)/(3) for range [0,3] gives f32(1/3)
        got = PROBE.alcohol_update_effect_duration(1, 0.0, 1.0, 0, 3)
        self.assertEqual(got, PROBE.f32(1.0 / 3.0))
        self.assertEqual(PROBE.f32_bits(got), 0x3EAAAAAB)

    def test_count_up_play_rate_shipped_vectors(self):
        end_time = PROBE.get_end_time(30001, 60000, 1)
        expected = {
            0: ("fallback_1.0", 1.0, 0x3F800000),
            1: ("computed", 1.0000333786010742, 0x3F800118),
            2: ("computed", 1.6000534296035767, 0x3FCCCE8D),
            3: ("computed", 2.0000667572021484, 0x40000118),
            4: ("computed", 2.2857906818389893, 0x40124A65),
            5: ("computed", 2.5000834465026855, 0x4020015E),
            6: ("computed", 3.0001001358032227, 0x404001A4),
            10: ("computed", 5.000166893005371, 0x40A0015E),
            35: ("computed", 17.50058364868164, 0x418C0132),
            100: ("computed", 50.001670837402344, 0x424801B6),
        }
        for count, (branch, speed, bits) in expected.items():
            with self.subTest(count=count):
                dur = PROBE.alcohol_update_effect_duration(count)
                rate = PROBE.count_up_play_rate(count, end_time, dur)
                self.assertEqual(rate["branch"], branch)
                self.assertEqual(rate["playback_speed_float32"], speed)
                self.assertEqual(rate["playback_speed_bits"], bits)

    def test_count_up_play_rate_condition_and_fallback(self):
        end_time = PROBE.get_end_time(30001, 60000, 1)
        # Computed only when endTime > 0 AND CountUpLength > 0 AND duration > 0.
        self.assertEqual(
            PROBE.count_up_play_rate(0, end_time, 1.0)["playback_speed_float32"], 1.0
        )
        self.assertEqual(
            PROBE.count_up_play_rate(-1, end_time, 1.0)["playback_speed_float32"], 1.0
        )
        self.assertEqual(
            PROBE.count_up_play_rate(3, 0.0, 0.75)["playback_speed_float32"], 1.0
        )
        self.assertEqual(
            PROBE.count_up_play_rate(3, end_time, 0.0)["playback_speed_float32"], 1.0
        )
        self.assertFalse(PROBE.count_up_play_rate(0, end_time, 1.0)["count_up_called"])
        self.assertTrue(PROBE.count_up_play_rate(1, end_time, 0.5)["count_up_called"])

    def test_total_playback_time_equals_duration(self):
        end_time = PROBE.get_end_time(30001, 60000, 1)
        for count in (1, 2, 3, 4, 5, 6, 10, 35, 100):
            with self.subTest(count=count):
                dur = PROBE.alcohol_update_effect_duration(count)
                rate = PROBE.count_up_play_rate(count, end_time, dur)
                total = rate["total_seconds_for_count_steps"]
                self.assertIsNotNone(total)
                self.assertLess(abs(total - dur), 1e-6 * max(1.0, dur))
                # Single step duration is endTime / float32(PlayRate).
                self.assertAlmostEqual(
                    rate["per_step_seconds_at_playback_speed"],
                    end_time / rate["playback_speed_float32"],
                    places=15,
                )

    def test_play_rate_double_division_order_matches_kismet(self):
        # Kismet @1393: duration / CountUpLength; @1468: / endTime; @1514: 1.0 / that.
        end_time = PROBE.get_end_time(30001, 60000, 1)
        dur = PROBE.f32(0.875)
        count = 4
        expected_double = 1.0 / ((dur / float(count)) / end_time)
        rate = PROBE.count_up_play_rate(count, end_time, dur)
        self.assertEqual(rate["play_rate_double"], expected_double)
        self.assertEqual(rate["playback_speed_float32"], PROBE.f32(expected_double))


class B3ResolverModelTests(unittest.TestCase):
    def test_retry_button_text_truth_table(self):
        cases = [
            (False, "SYS_05BTN_END_020", "SYS_05BTN_TTL_000", "override_widget_0x330", "SYS_05BTN_END_020"),
            (False, "", "SYS_05BTN_TTL_000", "fallback_argument", "SYS_05BTN_TTL_000"),
            (True, "", "SYS_05BTN_TTL_000", "static_empty_ftext", ""),
            (True, "SYS_05BTN_END_020", "SYS_05BTN_TTL_000", "static_empty_ftext", ""),
        ]
        for hide, override, fallback, source, text in cases:
            with self.subTest(hide=hide, override=override):
                got = PROBE.resolve_retry_button_text(hide, override, fallback)
                self.assertEqual(got["source"], source)
                self.assertEqual(got["text"], text)
                if source == "static_empty_ftext":
                    self.assertEqual(got["static_ftext_va"], "0x1488121d0")


class CommittedArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
        cls.verify = json.loads(VERIFY_PATH.read_text(encoding="utf-8"))

    def test_vectors_schema_and_reproducibility(self):
        self.assertEqual(self.vectors["schema"], "dgps4.p07_agent27_vectors/1")
        self.assertEqual(self.vectors["task"], "p07")
        self.assertEqual(self.vectors["agent"], 27)
        self.assertEqual(self.vectors["scope"], ["U13", "B3", "U20"])
        self.assertEqual(
            self.vectors["u13"],
            PROBE.build_u13_vectors()["u13"],
        )
        self.assertEqual(
            self.vectors["b3"],
            PROBE.build_u13_vectors()["b3"],
        )

    def test_committed_vectors_u13_examples(self):
        u13 = self.vectors["u13"]
        self.assertEqual(u13["get_end_time"]["result_bits_hex"], "0x3f000118")
        shipped = {v["count_up_length"]: v for v in u13["count_up_play_rate"]["shipped_vectors"]}
        self.assertEqual(shipped[1]["playback_speed_bits"], 0x3F800118)
        self.assertEqual(shipped[2]["playback_speed_bits"], 0x3FCCCE8D)
        self.assertEqual(shipped[5]["duration_float32"], 1.0)
        self.assertEqual(shipped[5]["playback_speed_bits"], 0x4020015E)
        self.assertEqual(shipped[0]["branch"], "fallback_1.0")
        self.assertFalse(shipped[0]["count_up_called"])
        edges = {
            e["label"]: e["duration_float32"]
            for e in u13["count_up_play_rate"]["sse_edge_vectors"]
        }
        self.assertEqual(edges["0/0 range degenerate, count=5"], 1.0)
        self.assertEqual(edges["positive/0 range degenerate, count=6"], 1.0)
        self.assertEqual(edges["negative/0 range degenerate, count=4"], 0.5)

    def test_verify_schema_and_overall_pass(self):
        v = self.verify
        self.assertEqual(v["schema"], "dgps4.p07_agent27_verify/1")
        self.assertEqual(v["task"], "p07")
        self.assertEqual(v["agent"], 27)
        self.assertEqual(v["scope"], ["U13", "B3", "U20"])
        self.assertTrue(v["all_checks_passed"])
        self.assertEqual(v["failures"], [])
        self.assertTrue(v["checks"]["exe_checks_performed"])
        self.assertTrue(v["checks"]["state_probe"]["provided"])

    def test_verify_exe_identity_and_anchors(self):
        exe = self.verify["checks"]["exe"]
        self.assertEqual(exe["size"], 151393064)
        self.assertEqual(
            exe["sha256"],
            "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        )
        self.assertEqual(exe["image_base"], "0x140000000")
        self.assertEqual(len(exe["anchors"]), len(PROBE.ANCHORS))
        for anchor in exe["anchors"]:
            with self.subTest(anchor=anchor["label"]):
                self.assertTrue(anchor["ok"])
                self.assertEqual(anchor["observed_prefix_hex"], anchor["expected_prefix_hex"])
                self.assertEqual(len(anchor["window32_sha256"]), 64)

    def test_verify_property_blocks(self):
        blocks = self.verify["checks"]["exe"]["property_blocks"]
        self.assertEqual(len(blocks), len(PROBE.PROPERTY_BLOCKS))
        by_label = {b["label"]: b for b in blocks}
        for b in blocks:
            self.assertTrue(b["ok"], b)
        self.assertEqual(
            by_label["BCS_MainGameRuleDataAsset.AlcoholUpdateEffectDuration"]["decoded_offset"],
            "0x1b8",
        )
        self.assertEqual(
            by_label["BCS_MainGameRuleDataAsset.AlcoholUpdateEffectChangeAmountRange"]["decoded_offset"],
            "0x1fc",
        )
        self.assertEqual(by_label["UMG MovieScene.TickResolution"]["decoded_offset"], "0x1d0")
        self.assertEqual(
            by_label["BCS_GrowthScreenWidget.RetryButtonTextOverride"]["decoded_offset"],
            "0x330",
        )
        self.assertEqual(by_label["BCS_GrowthScreenWidget.bLevelUpOnly"]["q30_hex"], "0x3b000010001")
        self.assertEqual(by_label["BCS_GrowthScreenWidget.bHideRetryButton"]["q30_hex"], "0x3b000010001")

    def test_verify_vtable_diff_and_registration_records(self):
        exe = self.verify["checks"]["exe"]
        vt = exe["vtable_diff"]
        self.assertTrue(vt["ok"])
        self.assertEqual(vt["slot_offset"], "0x2e8")
        self.assertEqual(vt["parent_slot_va"], "0x144479830")
        self.assertEqual(vt["left_slot_va"], "0x144d872c0")
        self.assertEqual(vt["differing_qwords_below_slot"], [])
        self.assertEqual(vt["compared_qwords"], 0x2E8 // 8)
        recs = exe["registration_records"]
        self.assertEqual(len(recs), len(PROBE.REGISTRATION_RECORDS))
        self.assertEqual(len(recs), 3)
        for r in recs:
            self.assertTrue(r["ok"], r)
        self.assertEqual(recs[0]["q2_slot_va"], "0x148afc210")
        self.assertEqual(recs[1]["q2_slot_va"], "0x148afb910")
        self.assertEqual(
            recs[1]["q1_name_utf16"], "UBCS_ChobiCommand_ShowGrowthScreenLeftOnly"
        )
        self.assertEqual(recs[2]["q2_slot_va"], "0x148afded8")
        self.assertEqual(recs[2]["q1_name_utf16"], "UBCS_MainGameRuleDataAsset")
        self.assertEqual(recs[2]["q0_wrapper_va"], "0x144d040b0")

    def test_verify_ufunction_records_and_table(self):
        exe = self.verify["checks"]["exe"]
        self.assertEqual(len(exe["ufunction_records"]), 1)
        rec = exe["ufunction_records"][0]
        self.assertTrue(rec["ok"], rec)
        self.assertEqual(rec["name"], "GetAlcoholUpdateEffectDuration")
        self.assertEqual(rec["exec_thunk_va"], "0x144d1e290")
        self.assertEqual(rec["record_va"], "0x147915170")
        entries = {e["label"]: e for e in exe["ufunction_table_entries"]}
        self.assertEqual(len(entries), 2)
        for e in entries.values():
            self.assertTrue(e["ok"], e)
        get_end = entries["UWidgetAnimation::GetEndTime"]
        self.assertEqual(get_end["slot_va"], "0x14737c520")
        self.assertEqual(get_end["name_ptr"], "0x14736a498")
        self.assertEqual(get_end["exec_thunk_va"], "0x143d50e00")
        get_start = entries["UWidgetAnimation::GetStartTime"]
        self.assertEqual(get_start["slot_va"], "0x14737c530")
        self.assertEqual(get_start["name_ptr"], "0x14736a6e8")
        self.assertEqual(get_start["exec_thunk_va"], "0x143d51ce0")

    def test_verify_cdo_immediates(self):
        cdo = self.verify["checks"]["exe"]["cdo_immediates"]
        self.assertEqual(cdo["AlcoholUpdateEffectDuration_min_float32"], 0.5)
        self.assertEqual(cdo["AlcoholUpdateEffectDuration_max_float32"], 1.0)
        self.assertEqual(cdo["AlcoholUpdateEffectChangeAmountRange_min_i32"], 1)
        self.assertEqual(cdo["AlcoholUpdateEffectChangeAmountRange_max_i32"], 5)

    def test_verify_kismet_checks(self):
        sp = self.verify["checks"]["state_probe"]
        self.assertEqual(sp["assets_loaded"], 3)
        self.assertEqual(sp["asset_errors"], [])
        for group in ("Board", "Gauge", "GameOver"):
            with self.subTest(group=group):
                chk = sp["kismet_checks"][group]
                self.assertTrue(chk["ok"], group)
                self.assertEqual(chk["checks_passed"], chk["checks_total"])
                self.assertGreater(chk["checks_total"], 0)
        self.assertEqual(sp["kismet_checks"]["Board"]["statement_count"], 98)
        self.assertEqual(sp["kismet_checks"]["Gauge"]["statement_count"], 134)
        self.assertEqual(sp["kismet_checks"]["GameOver"]["statement_count"], 149)
        for group, entries in sp["function_entry_checks"].items():
            self.assertGreater(len(entries), 0)
            for item in entries:
                with self.subTest(group=group, item=item.get("function")):
                    self.assertTrue(item["ok"], item)
        self.assertIn("SkipGrowth", sp["skip_growth_checks"])
        for fname, item in sp["skip_growth_checks"].items():
            with self.subTest(function=fname):
                self.assertTrue(item["ok"], item)
                self.assertEqual(item["tokens"], ["SkipToEnd", "SetSkipAvailable"])

    def test_verify_repo_artifacts_and_layout(self):
        ra = self.verify["checks"]["repo_artifacts"]
        board = ra["layouts"]["WB_MainGame_Board_Score"]
        self.assertEqual(set(board), {"Change_INST", "Change_OLD_INST"})
        change = board["Change_INST"]
        self.assertEqual(change["display_label"], "Change")
        self.assertEqual(change["playback_range"]["start_frame"], 0)
        self.assertEqual(change["playback_range"]["end_frame"], 30001)
        self.assertEqual(change["display_rate"], {"numerator": 20, "denominator": 1})
        self.assertEqual(change["tick_resolution"], {"numerator": 60000, "denominator": 1})
        self.assertEqual(len(change["tracks"]), 2)
        self.assertIn(["TextBlock_Score", "RenderOpacity", "MovieSceneFloatTrack"], change["tracks"])
        self.assertIn(
            ["TextBlock_Score", "RenderTransform", "MovieScene2DTransformTrack"],
            change["tracks"],
        )
        self.assertTrue(ra["scoring"]["both_duration_properties_unserialized"])
        self.assertEqual(
            ra["scoring"]["fam_rule_gauge_group"],
            [
                "FamRuleGaugeMax",
                "AlcoholUpdateEffectDuration",
                "AlcoholUpdateEffectChangeAmountRange",
            ],
        )

    def test_verify_b3_usages_and_flow(self):
        ra = self.verify["checks"]["repo_artifacts"]
        es = ra["event_scripts"]
        self.assertEqual(es["parent_count"], 8)
        self.assertEqual(es["left_only_count"], 2)
        self.assertEqual(
            es["schema_classes"]["left_super_type"],
            "BCS_ChobiCommand_ShowGrowthScreen",
        )
        self.assertEqual(es["schema_classes"]["left_own_property_count"], 0)
        self.assertEqual(es["schema_classes"]["left_total_property_count"], 5)
        parent_keys = {
            u["asset_path"]: u["retry_text_key"]
            for u in es["usages"]
            if u["class_name"] == "BCS_ChobiCommand_ShowGrowthScreen"
        }
        self.assertEqual(set(parent_keys.values()), {"SYS_05BTN_END_020"})
        self.assertEqual(
            set(parent_keys),
            {
                "/Game/Bacchus/EventScript/Event/EVENT_100/CS_EVENT_100_00",
                "/Game/Bacchus/EventScript/Event/EVENT_END02/CS_EVENT_END02_00",
                "/Game/Bacchus/EventScript/Event/EVENT_END03/CS_EVENT_END03_00",
                "/Game/Bacchus/EventScript/Event/EVENT_END05/CS_EVENT_END05_00",
                "/Game/Bacchus/EventScript/Event/EVENT_END06/CS_EVENT_END06_00",
                "/Game/Bacchus/EventScript/Event/EVENT_END07/CS_EVENT_END07_01",
                "/Game/Bacchus/EventScript/Event/EVENT_END08/CS_EVENT_END08_00",
                "/Game/Bacchus/EventScript/Event/EVENT_END09/CS_EVENT_END09_00",
            },
        )
        left_keys = {
            u["asset_path"]: u["retry_text_key"]
            for u in es["usages"]
            if u["class_name"] == "BCS_ChobiCommand_ShowGrowthScreenLeftOnly"
        }
        self.assertEqual(
            set(left_keys),
            {
                "/Game/Bacchus/EventScript/Event/EVENT_CHALLENGE_100/CS_EVENT_CHALLENGE_100_00",
                "/Game/Bacchus/EventScript/Event/EVENT_END10/CS_EVENT_END10_00",
            },
        )
        self.assertEqual(set(left_keys.values()), {None})
        b3 = self.verify["b3"]
        self.assertEqual(b3["classes"]["parent"]["vfunc_2e8_va"], "0x144479830")
        self.assertEqual(b3["classes"]["left_only"]["vfunc_2e8_va"], "0x144d872c0")
        self.assertIn("ret 0", b3["classes"]["parent"]["vfunc_2e8"])
        self.assertEqual(b3["classes"]["left_only"]["class_record_va"], "0x147882330")
        self.assertEqual(b3["classes"]["parent"]["class_record_va"], "0x147889dd8")

    def test_static_u13_b3_u20_records_in_verify(self):
        v = self.verify
        self.assertEqual(
            v["u13"]["static"]["get_end_time_reads"]["native_thunk_va"], "0x143d50e00"
        )
        self.assertEqual(
            v["u13"]["static"]["get_end_time_reads"]["start_time_thunk_va"], "0x143d51ce0"
        )
        self.assertIn("@747", v["u13"]["static"]["kismet_offsets"]["condition"])
        anchor_labels = {a["label"] for a in v["checks"]["exe"]["anchors"]}
        self.assertIn(
            "BCS_MainGameRuleDataAsset::GetAlcoholUpdateEffectDuration impl",
            anchor_labels,
        )
        u20 = v["u20"]
        self.assertEqual(u20["status"], "STATIC_ONLY_RUNTIME_PENDING")
        self.assertEqual(u20["gauge_entries"]["SkipToEnd"], 4088)
        self.assertEqual(u20["gauge_entries"]["Update"], 463)
        finish = "\n".join(u20["tick_update_false_finish_branch"])
        self.assertIn("OnFinishUpdate", finish)
        self.assertIn("K2_ClearAndInvalidateTimerHandle", finish)
        self.assertIn("StopManagedSEOfOwner(ProgressBar)", finish)
        self.assertIn("PlayManagedSE(ExpGauge_Stop", finish)
        self.assertIn("PopExecutionFlow", finish)
        self.assertIn("does NOT fall through", finish)
        skip = "\n".join(u20["skip_to_end"])
        self.assertIn("does NOT clear the 0.05s timer", skip)
        self.assertIn("does NOT stop ExpGauge_Loop", skip)
        self.assertIn("does NOT broadcast OnFinishUpdate", skip)
        self.assertLess(skip.index("PlayManagedSE(LevelUp)"), skip.index("PlayManagedSE(LevelCountUp)"))
        disc = "\n".join(u20["discrepancies_vs_docs_gameplay_scoring_md"])
        self.assertIn("UseMoney=false", disc)
        self.assertIn("line 109", disc)
        self.assertIn("line 86", disc)
        self.assertIn("runtime-PENDING", u20["runtime_blocker"])
        self.assertTrue(v["blockers"])
        self.assertTrue(any("runtime-PENDING" in b for b in v["blockers"]))

    def test_vectors_b3_and_u20_static(self):
        b3 = self.vectors["b3"]
        left = [r for r in b3["retry_button_text_resolver_vectors"] if r["command_class"].endswith("LeftOnly")][0]
        self.assertEqual(left["resolved"]["source"], "static_empty_ftext")
        self.assertEqual(left["resolved"]["text"], "")
        parent_nonempty = [
            r
            for r in b3["retry_button_text_resolver_vectors"]
            if r["command_class"] == "BCS_ChobiCommand_ShowGrowthScreen"
            and r["override_text_after_command"]
        ][0]
        self.assertEqual(parent_nonempty["resolved"]["source"], "override_widget_0x330")
        self.assertEqual(parent_nonempty["resolved"]["text"], "SYS_05BTN_END_020")
        parent_empty = [
            r
            for r in b3["retry_button_text_resolver_vectors"]
            if r["command_class"] == "BCS_ChobiCommand_ShowGrowthScreen"
            and not r["override_text_after_command"]
        ][0]
        self.assertEqual(parent_empty["resolved"]["source"], "fallback_argument")
        self.assertEqual(parent_empty["resolved"]["text"], "SYS_05BTN_TTL_000")
        self.assertFalse(b3["wb_gameover_choise"]["UseMoney_set"])
        u20 = self.vectors["u20_static_order"]
        self.assertEqual(u20["status"], "STATIC_ONLY_RUNTIME_PENDING")
        fin = u20["normal_finish_tick_order"]
        self.assertLess(fin.index("OnFinishUpdate multicast"), fin.index("K2_ClearAndInvalidateTimerHandle"))
        self.assertLess(fin.index("K2_ClearAndInvalidateTimerHandle"), fin.index("StopManagedSEOfOwner(ProgressBar) [stops ExpGauge_Loop]"))
        self.assertLess(fin.index("StopManagedSEOfOwner(ProgressBar) [stops ExpGauge_Loop]"), fin.index("PlayManagedSE(ExpGauge_Stop)"))
        lvl = u20["normal_level_up_order"]
        self.assertLess(lvl.index("PlayManagedSE(LevelUp)"), lvl.index("PlayManagedSE(LevelCountUp)"))


class ProbeCliTests(unittest.TestCase):
    def test_probe_skip_exe_passes_and_is_deterministic(self):
        with tempfile.TemporaryDirectory() as td:
            out_v = Path(td) / "verify.json"
            out_vec = Path(td) / "vectors.json"
            cmd = [
                sys.executable,
                "-X",
                "utf8",
                str(PROBE_PATH),
                "--skip-exe",
                "--repo",
                str(REPO),
                "--emit-verify",
                str(out_v),
                "--emit-vectors",
                str(out_vec),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("all_checks_passed=True failures=0", proc.stdout)
            doc = json.loads(out_v.read_text(encoding="utf-8"))
            self.assertTrue(doc["all_checks_passed"])
            self.assertEqual(doc["failures"], [])
            self.assertFalse(doc["checks"]["exe_checks_performed"])
            self.assertEqual(
                json.loads(out_vec.read_text(encoding="utf-8")),
                json.loads(VECTORS_PATH.read_text(encoding="utf-8")),
            )

    def test_probe_version_and_constants(self):
        self.assertEqual(PROBE.EXPECTED_EXE_SIZE, 151393064)
        self.assertEqual(
            PROBE.EXPECTED_EXE_SHA256,
            "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        )
        self.assertEqual(PROBE.EXPECTED_IMAGE_BASE, 0x140000000)
        self.assertEqual(PROBE.get_end_time(30001, 60000, 1), 0.5000166893005371)


if __name__ == "__main__":
    unittest.main(verbosity=2)
