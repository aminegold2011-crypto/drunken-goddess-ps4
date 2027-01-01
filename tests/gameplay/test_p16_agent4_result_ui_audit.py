#!/usr/bin/env python3
"""Deterministic unittest suite for the p16 agent-4 result-UI audit.

Runs with stdlib unittest or pytest:

    python -X utf8 -m unittest tests.gameplay.test_p16_agent4_result_ui_audit -v
    python -X utf8 -m pytest tests/gameplay/test_p16_agent4_result_ui_audit.py -q

The suite covers three layers:
1. the committed agent-4 oracle vectors are exactly reproducible and the
   crosscheck against p07's 440 vectors agrees exactly (0 diffs, 0 known
   deviations; the former Overkill Tick float ULP and LP fallback VA
   0x14793cae0 typo were fixed in p07 by owner/agent-47);
2. direct behavioural assertions on H8/U09, H9/U10, U12, U13, U16, U18 and the
   BCS_OverkillBonusWidget state machine, including NaN/zero duration edges;
3. the static exe/layout/dossier audit (362 checks when the original exe is
   present). Exe-dependent assertions skip with an explicit reason when the exe
   is absent; layout/dossier checks always run.
"""

from __future__ import annotations

import hashlib
import json
import math
import struct
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools" / "gameplay"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import p16_agent4_result_ui_oracle as oracle  # noqa: E402
import p16_agent4_static_audit as audit  # noqa: E402

VECTORS_PATH = REPO_ROOT / "analysis" / "gameplay" / "p16_agent4_result_ui_vectors.json"
SCORING_RECOVERED_PATH = REPO_ROOT / "analysis" / "gameplay" / "scoring_recovered.json"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestOracleVectors(unittest.TestCase):
    def test_committed_vectors_are_reproducible(self) -> None:
        self.assertEqual(oracle.check_vectors(REPO_ROOT), [])
        stored = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
        self.assertEqual(stored["schema"], "dgps4.p16_agent4.result-ui-vectors.v1")
        self.assertEqual(stored["task"], "p16")
        self.assertEqual(stored["agent"], "agent-4")
        self.assertEqual(stored["oracle_sha256"], sha256_file(TOOLS_DIR / "p16_agent4_result_ui_oracle.py"))
        self.assertEqual(len(stored["vectors"]), 159)
        self.assertEqual(stored["summary"]["total"], 159)
        self.assertEqual(
            stored["summary"]["by_unit"],
            {"H4": 7, "H8": 20, "H9": 39, "U04": 7, "U09": 20, "U10": 39, "U12": 18,
             "U13": 20, "U16": 43, "U18": 12},
        )
        self.assertEqual(
            stored["summary"]["by_runner"],
            {
                "alcohol_update_effect_duration": 12,
                "apply_game_over_growth": 4,
                "board_count_up_play_rate": 7,
                "board_play_rate_contract": 1,
                "calc_drink_deck_bonus": 19,
                "challenge_check": 5,
                "deck_bonus_display_contract": 1,
                "game_over_choice_contract": 1,
                "get_excess_alcohol": 5,
                "get_retry_open_level_options": 10,
                "is_fam_overkill": 11,
                "is_level_up_only": 5,
                "level_descriptors": 1,
                "make_level_params_from_row": 2,
                "make_level_up_param_diff": 4,
                "make_signed_number_text": 12,
                "notify_growth_finished": 2,
                "overkill_constructor_contract": 1,
                "overkill_widget_sequence": 18,
                "plan_show_overkill_bonus": 4,
                "resolve_retry_button_text": 6,
                "result_flow_contract": 1,
                "set_level_up_only": 4,
                "setup_challenge_game_over": 5,
                "wb_coin_is_lose": 3,
                "wb_coin_runtime_metadata": 1,
                "wb_coin_step": 8,
                "wb_coin_tick_sequence": 6,
            },
        )
        ids = [v["id"] for v in stored["vectors"]]
        self.assertEqual(len(ids), len(set(ids)))
        for vec in stored["vectors"]:
            self.assertEqual(set(vec), {"id", "units", "runner", "inputs", "expected"})
        # Recovered source hashes in the vectors file must match the committed files.
        expected_hashes = stored["recovered_source_sha256"]
        self.assertEqual(
            expected_hashes,
            {
                "analysis/gameplay/scoring_recovered.json": sha256_file(SCORING_RECOVERED_PATH),
                "analysis/gameplay/scoring_vectors.json": sha256_file(
                    REPO_ROOT / "analysis" / "gameplay" / "scoring_vectors.json"
                ),
            },
        )

    def test_vector_blockers_exist_in_dossier(self) -> None:
        stored = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
        self.assertEqual(
            stored["blockers"],
            [
                "B_OVERKILL_RUNTIME",
                "B_COIN_END_SEMANTIC",
                "B_RETRY_OPTION_BYTES",
            ],
        )
        dossier = json.loads(SCORING_RECOVERED_PATH.read_text(encoding="utf-8"))
        catalog = dossier["blocker_catalog"]
        for blocker in stored["blockers"]:
            self.assertIn(blocker, catalog)

    def test_p07_crosscheck_is_exactly_frozen(self) -> None:
        # Owner agent-60 fixed both p07 defects (Overkill Tick SSE order and
        # LP fallback VA).  The oracle and all overlapping p07 vectors must now
        # agree exactly; p07 has 440 vectors (including the 26 executable U13
        # getter/play-rate vectors added by fix06 agent-17).
        report = oracle.crosscheck_p07(REPO_ROOT)
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["checked"], 133)
        self.assertEqual(len(report["diffs"]), 0)
        self.assertEqual(len(report["known"]), 0)
        self.assertEqual(report["unexpected"], [])
        self.assertEqual(len(oracle.P07_KNOWN_DEVIATIONS), 0)
        # The oracle itself uses the exe table's LP fallback pointer.
        self.assertEqual(oracle.LEVEL_PARAM_DESCRIPTORS[3]["fallback_va"], 0x14793CAF0)
        self.assertEqual(oracle.LEVEL_PARAM_DESCRIPTORS[3]["fallback"], "残機（ロウソクの数）")


class TestOracleBehaviour(unittest.TestCase):
    def test_sse_helpers_follow_x86_semantics(self) -> None:
        self.assertEqual(oracle.f32(0.1), 0.10000000149011612)
        self.assertEqual(oracle._minss(float("nan"), 1.0), 1.0)
        self.assertEqual(oracle._maxss(float("nan"), 0.0), 0.0)
        self.assertTrue(math.isnan(oracle._minss(1.0, float("nan"))))
        self.assertEqual(oracle._divss(1.0, 0.0), float("inf"))
        self.assertEqual(oracle._divss(-1.0, 0.0), float("-inf"))
        self.assertTrue(math.isnan(oracle._divss(0.0, 0.0)))
        self.assertEqual(oracle._clamp01(-0.5), 0.0)
        self.assertEqual(oracle._clamp01(1.5), 1.0)
        self.assertEqual(oracle._floor_clamp_i32(float("nan")), 0)
        self.assertEqual(oracle._floor_clamp_i32(1e30), oracle.INT_MAX)
        self.assertEqual(oracle._trunc_i32_double(-1.9), -1)
        self.assertEqual(oracle._trunc_i32_double(float("nan")), oracle.INT_MIN)

    def test_overkill_constructor_contract(self) -> None:
        c = oracle.OVERKILL_CONSTRUCTOR_CONTRACT
        self.assertEqual(c["class"], "BCS_OverkillBonusWidget")
        self.assertEqual(c["vtable_va"], "0x147917ac0")
        self.assertEqual(c["ctor_va"], "0x144d0f480")
        self.assertEqual(c["native_children"], ["OverkillRoot", "OverkillBand", "OverkillBackground", "OverkillText"])
        self.assertTrue(c["native_tree_built_only_when_root_null"])
        self.assertTrue(c["extracted_widget_tree_empty_by_design"])
        d = c["defaults"]
        self.assertEqual(d["SlideInDuration"], oracle.f32(0.15))
        self.assertEqual(d["SlideInDuration_bits"], "0x3e19999a")
        self.assertEqual(d["SlideInDuration_offset"], "0x470")
        self.assertEqual(d["SlideInOffsetX"], -120.0)
        self.assertEqual(d["SlideInOffsetX_bits"], "0xc2f00000")
        self.assertEqual(d["SlideInOffsetX_offset"], "0x474")
        self.assertEqual(d["FadeOutDuration"], oracle.f32(0.2))
        self.assertEqual(d["FadeOutDuration_bits"], "0x3e4ccccd")
        self.assertEqual(d["FadeOutDuration_offset"], "0x478")
        self.assertEqual(d["BandPosition"], [24.0, 200.0])
        self.assertEqual(d["BandSize"], [300.0, 40.0])
        self.assertEqual(d["state_word_offset"], "0x4a0")
        self.assertEqual(d["state_word_initial"], 0)
        self.assertEqual(c["cdo_overrides"]["BandPosition"], [36.0, 290.0])
        self.assertEqual(c["cdo_overrides"]["BandSize"], [430.0, 34.0])
        self.assertEqual(c["cdo_overrides"]["text_key"], "SYS_05BTN_ING_070")

    def test_overkill_slide_and_fade_state_machine(self) -> None:
        w = oracle.OverkillWidget()
        self.assertEqual(w.slide_duration, oracle.f32(0.15))
        self.assertEqual(w.fade_duration, oracle.f32(0.2))
        self.assertEqual(w.slide_offset_x, -120.0)
        self.assertEqual((w.slide_active, w.fade_active, w.removed), (False, False, False))
        w.show_start()
        self.assertEqual(w.state_word, 1)
        self.assertTrue(w.slide_active)
        self.assertFalse(w.fade_active)
        self.assertEqual((w.opacity, w.x, w.y), (0.0, -120.0, 0.0))

        # Slide branch: elapsed=f32(0.1); alpha=f32(elapsed/dur); x=offset-offset*alpha.
        w.tick(0.1)
        self.assertEqual(w.elapsed, oracle.f32(0.1))
        alpha = oracle._maxss(oracle._minss(oracle._divss(w.elapsed, w.slide_duration), 1.0), 0.0)
        self.assertEqual(w.opacity, alpha)
        expected_x = oracle.f32(-120.0 - oracle.f32(-120.0 * alpha))
        self.assertEqual(w.x, expected_x)
        self.assertEqual(w.x, -40.00000762939453)
        self.assertTrue(w.slide_active)

        # Second 0.05 step reaches alpha>=1: x=0, slide byte cleared.
        w.tick(0.05)
        self.assertEqual(w.opacity, 1.0)
        self.assertEqual(w.x, 0.0)
        self.assertFalse(w.slide_active)
        self.assertEqual(w.state_word, 0)

        # Hide saves opacity + translation and enters fade.
        w.hide()
        self.assertEqual(w.state_word, 0x100)
        self.assertTrue(w.fade_active)
        self.assertEqual((w.elapsed, w.saved_opacity, w.saved_x, w.saved_y), (0.0, 1.0, 0.0, 0.0))
        self.assertFalse(w.removed)
        w.tick(0.1)
        f_alpha = oracle._maxss(oracle._minss(oracle._divss(oracle.f32(0.1), w.fade_duration), 1.0), 0.0)
        self.assertEqual(w.opacity, oracle.f32(1.0 - oracle.f32(1.0 * f_alpha)))
        self.assertEqual(w.x, (-120.0 * float(f_alpha)) + 0.0)  # double precision fade x
        self.assertEqual(w.y, 0.0)
        self.assertTrue(w.fade_active)
        self.assertFalse(w.removed)
        w.tick(0.2)
        self.assertEqual(w.opacity, 0.0)
        self.assertEqual((w.x, w.y), (-120.0, 0.0))
        self.assertFalse(w.fade_active)
        self.assertTrue(w.removed)
        self.assertEqual(w.state_word, 0)

        # Non-dyadic fade progress exposes the SSE operation order:
        # opacity = subss(saved, mulss(saved, alpha)) and double translation.
        w = oracle.OverkillWidget()
        w.show_start()
        w.tick(0.2)          # slide complete: saved_opacity=1, x=0
        w.hide()
        w.tick(0.07)
        self.assertEqual(w.opacity, 0.6499999761581421)
        self.assertEqual(w.x, -41.99999928474426)
        self.assertEqual(w.y, 0.0)

        # Hide mid-slide: saved opacity/x are float32 states from the slide;
        # fade then interpolates opacity in single and x in double precision.
        w = oracle.OverkillWidget()
        w.show_start()
        w.tick(0.05)
        saved_opacity, saved_x = w.opacity, w.x
        w.hide()
        w.tick(0.07)
        alpha = oracle.f32(0.07) / oracle.f32(0.2)
        alpha = oracle._maxss(oracle._minss(oracle.f32(alpha), 1.0), 0.0)
        self.assertEqual(w.opacity, oracle.f32(saved_opacity - oracle.f32(saved_opacity * alpha)))
        self.assertEqual(w.opacity, 0.21666665375232697)
        self.assertEqual(w.x, ((-120.0 - saved_x) * float(alpha)) + saved_x)
        self.assertEqual(w.x, -93.99999976158142)

    def test_overkill_zero_and_nan_durations(self) -> None:
        # Zero fade: hide removes immediately and clears the fade byte.
        w = oracle.OverkillWidget(fade_duration=0.0)
        w.show_start()
        w.tick(0.2)
        w.hide()
        self.assertTrue(w.removed)
        self.assertFalse(w.fade_active)
        self.assertEqual(w.state_word, 0)
        self.assertEqual(w.saved_opacity, 1.0)

        # NaN fade: comiss(0, NaN) sets CF=1 -> jb skips removal; tick's
        # minss(NaN, 1.0) returns src 1.0, so the next tick completes the fade.
        w = oracle.OverkillWidget(fade_duration=float("nan"))
        w.show_start()
        w.tick(0.2)
        w.hide()
        self.assertFalse(w.removed)
        self.assertTrue(w.fade_active)
        self.assertEqual(w.state_word, 0x100)
        w.tick(0.1)
        self.assertEqual(w.opacity, 0.0)
        self.assertEqual(w.x, -120.0)
        self.assertTrue(w.removed)
        self.assertFalse(w.fade_active)

        # Zero and NaN slide durations take the jbe -> alpha=1.0 path.
        for duration in (0.0, float("nan"), -1.0):
            w = oracle.OverkillWidget(slide_duration=duration)
            w.show_start()
            w.tick(0.016)
            self.assertEqual(w.opacity, 1.0)
            self.assertEqual(w.x, 0.0)
            self.assertFalse(w.slide_active)
            self.assertEqual(w.state_word, 0)

        # NaN dt: divss yields NaN, then SSE MINSS(dst=NaN, src=1.0) returns
        # src 1.0 and MAXSS(1.0, 0.0) stays 1.0, so the branch completes
        # instead of propagating NaN (p07/agent-36 clamp01 keeps NaN).
        w = oracle.OverkillWidget()
        w.show_start()
        w.tick(float("nan"))
        self.assertEqual(w.opacity, 1.0)
        self.assertEqual(w.x, 0.0)
        self.assertFalse(w.slide_active)
        self.assertEqual(w.state_word, 0)
        w = oracle.OverkillWidget()
        w.show_start()
        w.tick(0.2)
        w.hide()
        w.tick(float("nan"))
        self.assertEqual(w.opacity, 0.0)
        self.assertEqual(w.x, -120.0)
        self.assertTrue(w.removed)
        self.assertFalse(w.fade_active)
        self.assertEqual(w.state_word, 0)

    def test_overkill_set_text_and_show_plan(self) -> None:
        w = oracle.OverkillWidget(has_widget_text=False)
        self.assertFalse(w.set_text("+28"))
        self.assertIsNone(w.bonus_text)
        w = oracle.OverkillWidget(has_widget_text=True)
        self.assertTrue(w.set_text("+28"))
        self.assertEqual(w.bonus_text, "+28")
        self.assertEqual(
            oracle.plan_show_overkill_bonus(False, False),
            {"create_widget": True, "call_show": True, "restart_slide": True, "set_text": True},
        )
        self.assertEqual(
            oracle.plan_show_overkill_bonus(True, True),
            {"create_widget": False, "call_show": False, "restart_slide": True, "set_text": True},
        )
        self.assertEqual(
            oracle.plan_show_overkill_bonus(True, False),
            {"create_widget": False, "call_show": False, "restart_slide": False, "set_text": True},
        )

    def test_excess_alcohol_and_overkill_predicate(self) -> None:
        self.assertEqual(oracle.get_excess_alcohol(None), 0)
        self.assertEqual(oracle.get_excess_alcohol({"alcohol": 50, "alcohol_max": 30}), 20)
        self.assertEqual(oracle.get_excess_alcohol({"alcohol": 30, "alcohol_max": 30}), 0)
        self.assertEqual(oracle.get_excess_alcohol({"alcohol": 10, "alcohol_max": 30}), 0)
        self.assertEqual(oracle.get_excess_alcohol({"alcohol": 10, "alcohol_max": -5}), 15)
        # sub wraps to INT_MIN; cmovg does not fire because INT_MIN <= 0 -> 0.
        self.assertEqual(oracle.get_excess_alcohol({"alcohol": 0x7FFFFFFF, "alcohol_max": -1}), 0)
        fam = {"alcohol": 50, "alcohol_max": 40}  # excess 10
        status0 = {"byte_0x120": 0}
        self.assertTrue(oracle.is_fam_overkill(fam, status0, None))
        self.assertFalse(oracle.is_fam_overkill({"alcohol": 49, "alcohol_max": 40}, status0, None))
        self.assertFalse(oracle.is_fam_overkill({"alcohol": 60, "alcohol_max": 40}, {"byte_0x120": 1}, None))
        self.assertFalse(oracle.is_fam_overkill(None, status0, None))
        self.assertFalse(oracle.is_fam_overkill(fam, None, None))
        self.assertTrue(oracle.is_fam_overkill({"alcohol": 41, "alcohol_max": 40}, status0, {"0xec": 0}))
        self.assertTrue(oracle.is_fam_overkill({"alcohol": 41, "alcohol_max": 40}, status0, {"0xec": -5}))
        self.assertFalse(oracle.is_fam_overkill({"alcohol": 59, "alcohol_max": 40}, status0, {"0xec": 20}))
        self.assertTrue(oracle.is_fam_overkill({"alcohol": 60, "alcohol_max": 40}, {"byte_0x120": 256}, None))

    def test_deck_bonus_and_display(self) -> None:
        def calc(comps, a=1.0, b=1.0):
            return oracle.calc_drink_deck_bonus(comps, a, b)

        self.assertEqual(calc([]), {"sum_alcohol": 0, "special_count": 0, "same_alcohol_count": 0, "bonus": 0})
        self.assertEqual(calc([{"alcohol": 7}]), {"sum_alcohol": 7, "special_count": 0, "same_alcohol_count": 1, "bonus": 7})
        self.assertEqual(calc([{"alcohol": 3}, {"alcohol": 3}])["bonus"], 9)  # trunc(6*1.5)
        self.assertEqual(calc([{"alcohol": 3}] * 3)["bonus"], 18)  # double
        self.assertEqual(calc([{"alcohol": 3}] * 4)["bonus"], 12)  # quad -> no bonus
        self.assertEqual(calc([{"alcohol": 7, "is_special": 1}])["bonus"], 12)  # 7+5
        self.assertEqual(calc([{"alcohol": 3, "is_special": 1}, {"alcohol": 3, "is_special": 2}])["bonus"], 24)
        self.assertEqual(calc([None, {"alcohol": 4}, None])["bonus"], 4)
        self.assertEqual(calc([{"alcohol": 3}, {"alcohol": 3}], 1.5, 2.0)["bonus"], 27)
        self.assertEqual(calc([{"alcohol": 3}, {"alcohol": 3}], -1.0, 2.0)["bonus"], 18)
        self.assertEqual(calc([{"alcohol": 3}, {"alcohol": 3}], 0.9999, 1.0)["bonus"], 8)
        self.assertEqual(calc([{"alcohol": 4}], 0.0, 1.0)["bonus"], 0)
        self.assertEqual(calc([{"alcohol": 4}], 1.0e30, 1.0)["bonus"], oracle.INT_MAX)
        self.assertEqual(calc([{"alcohol": -5}])["bonus"], 0)
        # Negative alcohols: total=-6, special=2 -> base=-6+10=4, same=3 -> 4*2=8.
        self.assertEqual(calc([{"alcohol": -2, "is_special": 1}] * 2 + [{"alcohol": -2}])["bonus"], 8)
        self.assertEqual(calc([{"alcohol": -6, "is_special": 1}])["bonus"], 0)  # base=-1 -> clamped 0

        disp2 = oracle.deck_bonus_display({"sum_alcohol": 6, "special_count": 2, "same_alcohol_count": 2, "bonus": 9})
        self.assertEqual(disp2["base_score_text"], "6")
        self.assertEqual(disp2["house_special_text"], "10")
        self.assertEqual(disp2["type_bonus_text"], "x 1.5")
        self.assertEqual(disp2["coin_bonus_text"], "+9")
        self.assertFalse(disp2["challenge_bonus_se"])
        self.assertTrue(disp2["open_info_panel_se"])
        self.assertTrue(disp2["coin_bonus_row_visible"])
        disp3 = oracle.deck_bonus_display({"sum_alcohol": 9, "special_count": 0, "same_alcohol_count": 3, "bonus": 18})
        self.assertEqual((disp3["type_bonus_text"], disp3["coin_bonus_text"], disp3["challenge_bonus_se"]),
                         ("x 2", "+18", True))
        disp0 = oracle.deck_bonus_display({"sum_alcohol": 4, "special_count": 0, "same_alcohol_count": 0, "bonus": 4})
        self.assertEqual((disp0["type_bonus_text"], disp0["coin_bonus_text"], disp0["challenge_bonus_se"]),
                         ("0", "+4", False))
        disp1 = oracle.deck_bonus_display({"sum_alcohol": 4, "special_count": 0, "same_alcohol_count": 1, "bonus": 4})
        self.assertEqual(disp1["type_bonus_text"], "0")
        self.assertEqual(oracle.deck_bonus_display({"sum_alcohol": 0, "special_count": 0, "same_alcohol_count": 0, "bonus": 0})["coin_bonus_text"], "+0")

    def test_make_signed_number_text(self) -> None:
        # Exe-verified grouping (agent-45): default en/invariant culture
        # FNumberFormattingOptions::Default has UseGrouping=1 and the fallback
        # group separator is ',' with primary/secondary size 3, so |N| >= 1000
        # is comma-grouped (999/1000 boundary included).
        cases = [
            ((0, False), "+0"),
            ((0, True), "+ 0"),
            ((1, False), "+1"),
            ((28, False), "+28"),
            ((28, True), "+ 28"),
            ((-1, False), "-1"),
            ((-28, False), "-28"),
            ((-28, True), "- 28"),
            ((999, False), "+999"),
            ((999, True), "+ 999"),
            ((1000, False), "+1,000"),
            ((1000, True), "+ 1,000"),
            ((-999, False), "-999"),
            ((-1000, False), "-1,000"),
            ((oracle.INT_MIN, False), "-2,147,483,648"),
            ((oracle.INT_MAX, True), "+ 2,147,483,647"),
            ((1234, False), "+1,234"),
            ((-1234, True), "- 1,234"),
            ((999999, True), "+ 999,999"),
        ]
        for (value, space), expected in cases:
            with self.subTest(value=value, space=space):
                self.assertEqual(oracle.make_signed_number_text(value, space), expected)

    def test_coin_and_board_algebra(self) -> None:
        self.assertEqual(oracle.wb_coin_step(10, 10), 1)
        self.assertEqual(oracle.wb_coin_step(10, 11), 1)
        self.assertEqual(oracle.wb_coin_step(0, 25), 1)
        self.assertEqual(oracle.wb_coin_step(0, 26), 2)
        self.assertEqual(oracle.wb_coin_step(10, 60), 2)
        self.assertEqual(oracle.wb_coin_step(60, 10), 2)
        up = oracle.wb_coin_tick_sequence(10, 60, 40)
        self.assertTrue(up["reached"])
        self.assertEqual(up["final"], 60)
        self.assertEqual(up["step_from_start"], 2)
        self.assertEqual(up["trace"][:3], [12, 14, 16])
        self.assertEqual(up["trace"][-1], 60)
        down = oracle.wb_coin_tick_sequence(60, 10, 40)
        self.assertTrue(down["reached"])
        self.assertEqual(down["trace"][:3], [58, 56, 54])
        self.assertEqual(down["final"], 10)
        self.assertTrue(oracle.wb_coin_is_lose(60, 10))
        self.assertFalse(oracle.wb_coin_is_lose(10, 60))
        self.assertFalse(oracle.wb_coin_is_lose(10, 10))

        self.assertEqual(oracle.board_count_up_play_rate(10, 0.5, 2.5), 2.0)
        # Exact double UMG formula + guard: length 0/end 0/duration<=0 or NaN
        # all take the L1588 fallback 1.0.
        self.assertEqual(oracle.board_count_up_play_rate(0, 0.5, 2.0), 1.0)
        self.assertEqual(oracle.board_count_up_play_rate(5, 1.0, 0.0), 1.0)
        self.assertEqual(oracle.board_count_up_play_rate(5, 1.0, -1.0), 1.0)
        self.assertEqual(oracle.board_count_up_play_rate(10, 0.0, 2.5), 1.0)
        self.assertEqual(oracle.board_count_up_play_rate(-3, 0.5, 1.0), 1.0)
        self.assertEqual(oracle.board_count_up_play_rate(10, float("nan"), 2.5), 1.0)
        self.assertEqual(oracle.board_count_up_play_rate(10, 0.5, float("nan")), 1.0)
        self.assertEqual(oracle.board_count_up_play_rate(10, "nan", 2.5), 1.0)
        self.assertEqual(oracle.board_count_up_play_rate(3, 0.2, 0.3), 1.9999999503294648)
        # GetAlcoholUpdateEffectDuration 0x144de95d0 SSE lerp.
        self.assertEqual(
            [oracle.alcohol_update_effect_duration(n) for n in range(7)],
            [0.5, 0.5, 0.625, 0.75, 0.875, 1.0, 1.0],
        )
        self.assertEqual(oracle.alcohol_update_effect_duration(-5), 0.5)
        self.assertEqual(oracle.alcohol_update_effect_duration(3, 0.1, 0.7),
                         0.3999999761581421)
        self.assertEqual(oracle.alcohol_update_effect_duration(5, 0.5, 1.0, 5, 5), 1.0)
        self.assertEqual(oracle.alcohol_update_effect_duration(2, 0.5, 1.0, 5, 5), 0.5)
        self.assertEqual(oracle.alcohol_update_effect_duration(7, 0.5, 1.0, 10, 5),
                         0.800000011920929)

        self.assertIn("max(1, (abs(Goal - Current) + 24) / 25)", oracle.WB_COIN_RUNTIME_METADATA["step"])
        self.assertEqual(oracle.WB_COIN_RUNTIME_METADATA["timer_seconds"], 0.02)
        self.assertEqual(oracle.WB_COIN_RUNTIME_METADATA["se"], ["GainCoins", "LoseCoins"])
        self.assertEqual(oracle.BOARD_PLAY_RATE_CONTRACT["fallback"], 1.0)
        self.assertEqual(
            oracle.BOARD_PLAY_RATE_CONTRACT["formula"],
            "1.0 / ((double(Duration) / double(CountUpLength)) / double(EndTime))",
        )
        self.assertEqual(
            oracle.BOARD_PLAY_RATE_CONTRACT["duration_source"],
            "GetAlcoholUpdateEffectDuration(CountUpLength) 0x144de95d0",
        )
        self.assertEqual(oracle.BOARD_PLAY_RATE_CONTRACT["layout_animations"], ["Change_INST", "Change_OLD_INST"])

    def test_growth_helpers(self) -> None:
        self.assertEqual(oracle.resolve_retry_button_text(True, "Custom", "Default"), "")
        self.assertEqual(oracle.resolve_retry_button_text(True, None, ""), "")
        self.assertEqual(oracle.resolve_retry_button_text(False, "Custom", "Default"), "Custom")
        self.assertEqual(oracle.resolve_retry_button_text(False, "", "Default"), "Default")
        self.assertEqual(oracle.resolve_retry_button_text(False, None, "Default"), "Default")
        self.assertEqual(oracle.resolve_retry_button_text(False, "", ""), "")

        self.assertFalse(oracle.is_level_up_only(0))
        self.assertTrue(oracle.is_level_up_only(1))
        self.assertFalse(oracle.is_level_up_only(256))
        self.assertTrue(oracle.is_level_up_only(257))
        self.assertTrue(oracle.is_level_up_only(0x1234))
        self.assertEqual(oracle.set_level_up_only(0, True), 1)
        self.assertEqual(oracle.set_level_up_only(0x1234, False), 0x1200)
        # `mov byte ptr [rcx+0x328], dl` overwrites only the low byte.
        self.assertEqual(oracle.set_level_up_only(0x12FF, True), 0x1201)
        self.assertEqual(oracle.set_level_up_only(0x12FF, False), 0x1200)
        self.assertEqual(oracle.set_level_up_only(1, False), 0)

        self.assertTrue(oracle.challenge_check(True, 1, False))
        self.assertFalse(oracle.challenge_check(True, 0, False))
        self.assertFalse(oracle.challenge_check(True, 2, False))
        self.assertFalse(oracle.challenge_check(True, 1, True))
        self.assertFalse(oracle.challenge_check(False, 1, False))

        self.assertEqual(oracle.get_retry_open_level_options(), "From=NewGame?")
        self.assertEqual(oracle.get_retry_open_level_options(has_gi=False), "From=NewGame?")
        self.assertEqual(oracle.get_retry_open_level_options(has_subsystem=False), "From=NewGame?")
        self.assertEqual(oracle.get_retry_open_level_options(challenge_flag_3f0=1), "")
        self.assertEqual(oracle.get_retry_open_level_options(challenge_flag_3f0=1, continue_flag_1b7=1), "")
        self.assertEqual(oracle.get_retry_open_level_options(challenge_flag_3f0=1, demo_build=True), "From=NewGame?")
        self.assertEqual(oracle.get_retry_open_level_options(continue_flag_1b7=1), "From=Continue?")
        self.assertEqual(oracle.get_retry_open_level_options(continue_flag_1b7=1, flag_1d4=1), "From=Continue?")
        self.assertEqual(oracle.get_retry_open_level_options(flag_1d4=1), "")
        self.assertEqual(oracle.get_retry_open_level_options(flag_1b5=1), "")

        self.assertEqual(
            oracle.setup_challenge_game_over(has_gi=False),
            {"flag_after": False, "return": False, "post_action_invoked": False},
        )
        self.assertEqual(
            oracle.setup_challenge_game_over(challenge_flag_3f0=0, flag_0x341=True),
            {"flag_after": True, "return": False, "post_action_invoked": False},
        )
        self.assertEqual(
            oracle.setup_challenge_game_over(challenge_flag_3f0=1, post_action_returns=False),
            {"flag_after": True, "return": True, "post_action_invoked": False},
        )
        self.assertEqual(
            oracle.setup_challenge_game_over(challenge_flag_3f0=1, post_action_returns=True, demo_build=False),
            {"flag_after": True, "return": True, "post_action_invoked": True},
        )
        self.assertEqual(
            oracle.setup_challenge_game_over(challenge_flag_3f0=1, demo_build=True),
            {"flag_after": False, "return": False, "post_action_invoked": False},
        )

        self.assertEqual(
            oracle.notify_growth_finished(False, ["d1", None, "d2"]),
            {"notified": True, "invoked": ["d1", "d2"], "delegate_cleared": True, "array_cleared": True},
        )
        self.assertEqual(
            oracle.notify_growth_finished(True, ["d1", "d2"]),
            {"notified": True, "invoked": [], "delegate_cleared": False, "array_cleared": False},
        )
        self.assertEqual(
            oracle.apply_game_over_growth([True] * 5)["path"],
            "copy_0x100_from_1c8_plus_0x280_to_3d8_plus_0x280",
        )
        self.assertEqual(
            oracle.apply_game_over_growth([False, True, True, True, True])["path"],
            "reset_zero_0x100_at_3d8_plus_0x280",
        )
        self.assertEqual(oracle.apply_game_over_growth([True, True, True, True, False])["path"], "no_widget")
        self.assertEqual(oracle.apply_game_over_growth([])["path"], "no_widget")
        self.assertEqual(oracle.apply_game_over_growth([True] * 5)["status_0x2c"], 128)
        self.assertEqual(oracle.apply_game_over_growth([True] * 5)["status_0x30"], -1)

    def test_level_param_descriptors_and_diffs(self) -> None:
        descs = oracle.LEVEL_PARAM_DESCRIPTORS
        self.assertEqual([d["field"] for d in descs], ["AlcoholMax", "TrickCount", "HandLimit", "LP"])
        self.assertEqual([d["row_offset"] for d in descs], [0x10, 0x14, 0x18, 0x1C])
        self.assertEqual([d["key"] for d in descs], [
            "SYS_05BTN_MNU_020", "SYS_05BTN_MNU_022", "SYS_05BTN_MNU_023", "SYS_05BTN_MNU_021",
        ])
        self.assertEqual([d["key_va"] for d in descs], [0x14793CA50, 0x14793CA90, 0x14793CAC8, 0x14793CB08])
        self.assertEqual([d["fallback_va"] for d in descs], [0x14793CA40, 0x14793CA78, 0x14793CAB8, 0x14793CAF0])
        self.assertEqual([d["fallback"] for d in descs], [
            "酔い度上限", "初期トリック使用可能数", "手札上限", "残機（ロウソクの数）",
        ])
        row = {"AlcoholMax": 15, "TrickCount": 0, "HandLimit": 2, "LP": 0}
        params = oracle.make_level_params_from_row(row)
        self.assertEqual(len(params), 4)
        self.assertEqual([(p["field"], p["old_value"], p["new_value"]) for p in params], [
            ("AlcoholMax", 15, 15), ("TrickCount", 0, 0), ("HandLimit", 2, 2), ("LP", 0, 0),
        ])
        self.assertEqual(params[3]["parameter_name_va"], 0x14793CAF0)
        new_row = {"AlcoholMax": 17, "TrickCount": 0, "HandLimit": 3, "LP": 1}
        diff = oracle.make_level_up_param_diff(row, new_row)
        self.assertEqual([(p["field"], p["old_value"], p["new_value"]) for p in diff], [
            ("AlcoholMax", 15, 17), ("HandLimit", 2, 3), ("LP", 0, 1),
        ])
        self.assertEqual(oracle.make_level_up_param_diff(row, dict(row)), [])

    def test_result_flow_and_choice_contracts(self) -> None:
        self.assertFalse(oracle.GAME_OVER_CHOICE_CONTRACT["use_money"])
        self.assertEqual(oracle.GAME_OVER_CHOICE_CONTRACT["widget"], "WB_Choise")
        self.assertEqual(oracle.GAME_OVER_CHOICE_CONTRACT["title_key"], "SYS_05BTN_END_000")
        self.assertEqual(oracle.GAME_OVER_CHOICE_CONTRACT["retry_key"], "SYS_05BTN_TTL_000")
        self.assertEqual(oracle.GAME_OVER_CHOICE_CONTRACT["callbacks"], {"OnPressedLeftFast": "Title", "OnPressedRightFast": "Retry"})
        self.assertEqual(oracle.RESULT_FLOW_CONTRACT["CS_Battle_Win"]["exec_order"], [26, 53, 54, 60])
        self.assertEqual(
            oracle.RESULT_FLOW_CONTRACT["CS_Battle_Win"]["commands"],
            ["AddCoinBattleWin", "HideCoinUI", "HideOverkillBonus", "ShowLevelUp"],
        )
        self.assertEqual(oracle.RESULT_FLOW_CONTRACT["CS_Battle_Draw"]["exec_order"], [26, 30])
        self.assertEqual(oracle.RESULT_FLOW_CONTRACT["CS_Battle_Lose"], {"exec_order": [], "commands": []})
        self.assertEqual(oracle.RESULT_FLOW_CONTRACT["CS_EVENT_110_00"]["exec_order"], [39, 40])
        self.assertEqual(oracle.RESULT_FLOW_CONTRACT["CS_EVENT_110_00"]["commands"][0], "ShowOverkillBonus(Text=SYS_05BTN_ING_070)")
        self.assertEqual(oracle.DECK_DISPLAY_CONTRACT["type_bonus"], {"0": "0", "1": "0", "2": "x 1.5", "3": "x 2"})
        self.assertEqual(oracle.DECK_DISPLAY_CONTRACT["coin_bonus"], "TextBlock_CoinBonus = MakeSignedNumberText(OutBonusResult)")

    def test_json_diff_helpers(self) -> None:
        self.assertEqual(oracle._f32_ulp_distance(-40.00000762939453, -40.000003814697266), 1)
        self.assertEqual(oracle._f32_ulp_distance(1.0, 1.0), 0)
        self.assertEqual(oracle._f32_ulp_distance(0.0, -0.0), 0)
        self.assertEqual(oracle._diff_json(-0.0, 0.0), [])
        self.assertEqual(oracle._diff_json(1, 1.0), [])
        diff = oracle._diff_json({"a": [1, 2.0], "b": True}, {"a": [1, 3.0], "b": True})
        self.assertEqual(len(diff), 1)
        self.assertEqual(diff[0]["path"], "/a[1]")
        self.assertEqual(diff[0]["kind"], "float")
        self.assertEqual(diff[0]["ulp_f32"], 0x400000)  # float32(2.0) vs float32(3.0)
        diff_bool = oracle._diff_json(True, 1)
        self.assertEqual(diff_bool[0]["kind"], "bool")


class TestStaticAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.report = audit.run_audit()

    def test_repo_groups_layout_and_dossier(self) -> None:
        report = self.report
        self.assertEqual(report["failures"], [])
        groups = report["groups"]
        self.assertIn("layout", groups)
        self.assertIn("dossier", groups)
        self.assertGreaterEqual(groups["layout"]["ok"], 90)
        self.assertEqual(groups["layout"]["failed"], 0)
        self.assertGreaterEqual(groups["dossier"]["ok"], 75)
        self.assertEqual(groups["dossier"]["failed"], 0)
        # Specific high-value checks must exist and pass by id.
        by_id = {c["id"]: c for c in report["checks"]}
        for cid in (
            "overkill.counts.widgets",
            "overkill.cdo.bandposition",
            "overkill.cdo.bandsize",
            "overkill.cdo.bandbrush_resource",
            "overkill.cdo.font_object",
            "deck.counts.widgets",
            "deck.heading_key",
            "deck.coin_bonus_cdo_text",
            "coin.animation_names",
            "coin.ShowChangeValue_INST.bindings",
            "board.animation_names",
            "board.Change_OLD_INST.bindings",
            "board.oracle_contract_animations",
            "dossier.exe_sha256",
            "dossier.summary.vectors",
            "dossier.item.U16.blockers",
            "dossier.blocker.B_OVERKILL_RUNTIME",
            "dossier.p07_lp_fallback_va_recovered",
            "dossier.item.U18.recovered_grouping",
            "dossier.blocker.B_SIGNED_ASNUMBER_absent",
            "dossier.p07_U18_007_signed_1234_expected",
            "dossier.p07_U18_008_signed_intmin_expected",
            "dossier.p07_U18_009_signed_intmax_space_expected",
        ):
            self.assertIn(cid, by_id, cid)
            self.assertTrue(by_id[cid]["ok"], f"{cid}: {by_id[cid]['detail']}")

    def test_exe_dependent_checks(self) -> None:
        report = self.report
        if not report["exe_present"]:
            self.skipTest(f"exe-dependent checks skipped: {report['skipped_reason']}")
        self.assertEqual(report["exe"]["sha256"], audit.EXPECTED_EXE_SHA256)
        self.assertEqual(report["exe"]["size"], audit.EXPECTED_EXE_SIZE)
        self.assertEqual(report["exe"]["image_base"], audit.EXPECTED_IMAGE_BASE)
        groups = report["groups"]
        expected_counts = {
            "exe": 5,
            "functions": 33,
            "ctor": 20,
            "overkill": 75,
            "signed": 20,
            "level": 31,
        }
        for group, count in expected_counts.items():
            self.assertIn(group, groups)
            self.assertEqual(groups[group]["ok"], count, group)
            self.assertEqual(groups[group]["failed"], 0, group)
        self.assertEqual(sum(c["ok"] for c in report["checks"]), 362)
        by_id = {c["id"]: c for c in report["checks"]}
        for cid in (
            "exe.sha256",
            "BCS_OverkillBonusWidget_ctor",
            "Overkill_Tick",
            "MakeSignedNumberText",
            "ctor.state_word_0x4a0_zero",
            "ctor.vtable_first_slot",
            "tick.slide_x_order_movaps_mov_mulss_subss",
            "hide.fade_comiss_zero_order",
            "overkill.child_name_OverkillRoot",
            "overkill.child_name_OverkillText",
            "signed.literal_0x147120488_'{0}{1}{2}'",
            "level.table_hex",
            "level.entry3.fallback_va",
            "level.entry3.fallback",
            "level.p07_wrong_va_0x14793cae0_interior",
            "overkill.excess_ge_margin_cmp",
        ):
            self.assertTrue(cid in by_id, f"missing check id {cid}")
            self.assertTrue(by_id[cid]["ok"], f"{cid}: {by_id[cid]['detail']}")
        self.assertEqual(by_id["level.entry3.fallback_va"]["detail"], "")

    def test_pe_reader_independent_spot_checks(self) -> None:
        report = self.report
        if not report["exe_present"]:
            self.skipTest(f"exe-dependent checks skipped: {report['skipped_reason']}")
        pe = audit.PEImage(audit.DEFAULT_EXE.read_bytes())
        self.assertEqual(pe.read(0x144D0F480, 2).hex(), "4053")
        self.assertEqual(pe.u64(0x147917AC0), 0x144D17000)
        self.assertEqual(pe.utf16z(0x14793F550), "OverkillRoot")
        self.assertEqual(pe.utf16z(0x14793F570), "OverkillBand")
        self.assertEqual(pe.utf16z(0x14793F590), "OverkillBackground")
        self.assertEqual(pe.utf16z(0x14793F5B8), "OverkillText")
        # Descriptor 4 lives at table_va + 3*0x18 = 0x14793ca28.
        self.assertEqual(pe.u64(0x14793CA28), 0x14793CAF0)
        self.assertEqual(pe.utf16z(pe.u64(0x14793CA28)), "残機（ロウソクの数）")
        self.assertEqual(pe.u64(0x14793CA30), 0x14793CB08)
        self.assertEqual(pe.utf16z(0x14793CAE0), "U_023")  # p07 typo points inside "SYS_05BTN_MNU_023"

    def test_missing_exe_degrades_explicitly(self) -> None:
        missing = Path(r"C:\__dgps4_agent4_no_such_exe__\missing.exe")
        optional = audit.run_audit(missing, require_exe=False)
        self.assertFalse(optional["exe_present"])
        self.assertIn("not found", optional["skipped_reason"])
        self.assertEqual(optional["failures"], [])
        self.assertIn("layout", optional["groups"])
        self.assertIn("dossier", optional["groups"])
        required = audit.run_audit(missing, require_exe=True)
        self.assertFalse(required["exe_present"])
        self.assertTrue(any(f["id"] == "exe.present" for f in required["failures"]))


if __name__ == "__main__":
    unittest.main()
