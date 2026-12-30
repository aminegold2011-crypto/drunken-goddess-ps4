#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline tests for the p15 agent-24 U08 residual helper slice.

Run from the repository root:

  python tests/gameplay/test_p15_agent24_u08.py -v
  python -m unittest tests.gameplay.test_p15_agent24_u08 -v

Only reads committed JSON and pure-stdlib Python; never touches the shipping
exe (the probe's --exe mode is exercised against real bytes by running
`python tools/gameplay/p15_agent24_u08_probe.py --check --exe <exe>`).
"""
from __future__ import annotations

import collections
import json
import math
import struct
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS = REPO_ROOT / "tools" / "gameplay"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import bar_rule_model as owner_model  # noqa: E402
import p15_agent24_draw_model as model  # noqa: E402
import p15_agent24_u08_probe as probe  # noqa: E402

ANALYSIS = REPO_ROOT / "analysis" / "gameplay"
VECTORS_PATH = ANALYSIS / "p15_agent24_u08_vectors.json"
EVIDENCE_PATH = ANALYSIS / "p15_agent24_u08_evidence.json"
BAR_VECTORS_PATH = ANALYSIS / "bar_rule_vectors.json"
DATA_DIR = ANALYSIS / "extracted" / "data"

VECTORS = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
EVIDENCE = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))

BASE_ENTRIES = [
    {"name": "skill1", "skill_item_id": 1, "weight": 70, "hand_count_decay": 1.0},
    {"name": "skill2", "skill_item_id": 2, "weight": 20, "hand_count_decay": 0.7},
    {"name": "skill3", "skill_item_id": 3, "weight": 10, "hand_count_decay": 0.7},
]


def slot(name, sid, flag=True, elig=True, rdr=70):
    return {
        "name": name, "skill_item_id": sid, "flag_a1": flag,
        "eligible": elig, "random_draw_rate": rdr,
    }


class VectorTests(unittest.TestCase):
    def test_vector_file_metadata(self):
        self.assertEqual(VECTORS["schema"], "p15-agent24-u08-vectors-v1")
        self.assertEqual(VECTORS["task"], "p15")
        self.assertEqual(VECTORS["agent"], 24)
        self.assertEqual(VECTORS["count"], 55)
        self.assertEqual(VECTORS["count"], len(VECTORS["cases"]))
        ids = [c["id"] for c in VECTORS["cases"]]
        self.assertEqual(len(ids), len(set(ids)))
        kinds = collections.Counter(c["kind"] for c in VECTORS["cases"])
        self.assertEqual(dict(kinds), {
            "draw_weight": 18,
            "select_additional_skill_random": 12,
            "weighted_hand_draw": 9,
            "replace_hand_slots": 5,
            "last_drink": 3,
            "doping_count": 1,
            "doping_liver_item_id": 1,
            "random_draw_rate_gate": 6,
        })

    def test_all_helper_vectors_pass(self):
        count, failures = probe.run_vector_checks()
        self.assertEqual(count, 55)
        self.assertEqual(failures, [])

    def test_cross_model_and_data_checks_pass(self):
        count, failures = probe.run_cross_model_checks()
        self.assertEqual(failures, [])
        self.assertEqual(count, 41)

    def test_expected_decay_vectors_present(self):
        by_id = {c["id"]: c for c in VECTORS["cases"]}
        self.assertEqual(by_id["dw_70_0.7_0"]["expect"], 70.0)
        self.assertEqual(by_id["dw_70_0.7_1"]["expect"], 49.0)
        self.assertEqual(by_id["dw_70_0.7_2"]["expect"], 34.3)
        self.assertEqual(by_id["dw_20_0.7_2"]["expect"], 9.8)
        self.assertEqual(by_id["dw_70_1.0_5"]["expect"], 70.0)
        self.assertEqual(by_id["dw_70_1.5_2"]["expect"], 70.0)
        self.assertEqual(by_id["dw_70_decay0_2"]["expect"], 0.007)
        self.assertEqual(by_id["dw_neg_base_0.7_2"]["expect"], 0.0)
        self.assertEqual(by_id["dw_zero_base_0.7_2"]["expect"], 0.0)

    def test_selection_vectors_present(self):
        by_id = {c["id"]: c for c in VECTORS["cases"]}
        self.assertEqual(by_id["sel_default_empty_rand0"]["expect"], "skill1")
        self.assertEqual(by_id["sel_default_empty_rand32767"]["expect"], "skill3")
        self.assertEqual(by_id["sel_default_empty_rand16383"]["expect"], "skill1")
        self.assertEqual(by_id["sel_default_copies_223"]["expect"], "skill1")
        self.assertEqual(by_id["sel_default_copies_223_high"]["expect"], "skill3")
        self.assertEqual(by_id["sel_null_skill_skipped"]["expect"], "skill2")
        self.assertIsNone(by_id["sel_all_null"]["expect"])
        self.assertEqual(by_id["sel_zero_total_uniform_mid"]["expect"], "b")
        self.assertEqual(by_id["sel_zero_total_uniform_max"]["expect"], "c")
        self.assertEqual(by_id["sel_negative_weight_becomes_zero"]["expect"], "b")

    def test_handgen_vectors_present(self):
        by_id = {c["id"]: c for c in VECTORS["cases"]}
        self.assertEqual(by_id["hg_n2_rand0_0"]["expect"]["hand"], [1, 1])
        self.assertEqual(by_id["hg_n2_rand0_0"]["expect"]["passes"], 2)
        self.assertEqual(by_id["hg_decay_two_picks"]["expect"]["hand"], [2, 2, 1])
        self.assertEqual(by_id["hg_decay_two_picks"]["expect"]["passes"], 3)
        self.assertEqual(by_id["hg_total_zero"]["expect"]["hand"], [])
        self.assertEqual(by_id["hg_total_zero"]["expect"]["passes"], 0)
        self.assertEqual(by_id["hg_total_zero"]["expect"]["events"],
                         ["delegate_0xb0", "delegate_0x178"])
        self.assertEqual(by_id["hg_n_clamp_5"]["expect"]["passes"], 5)
        self.assertEqual(by_id["hg_limit_2"]["expect"]["passes"], 2)
        self.assertEqual(by_id["hg_bonus_limit"]["expect"]["passes"], 4)
        self.assertEqual(by_id["hg_negative_limit"]["expect"]["passes"], 0)
        self.assertEqual(by_id["hg_create_none"]["expect"]["hand"], [])
        self.assertEqual(by_id["hg_create_none"]["expect"]["passes"], 2)

    def test_replace_vectors_present(self):
        by_id = {c["id"]: c for c in VECTORS["cases"]}
        basic = by_id["rh_basic"]["expect"]
        self.assertEqual(basic["candidates"], ["s1", "s2", "sp8"])
        self.assertEqual(basic["hand"], ["s1", "sp8", "h3", None])
        self.assertEqual(basic["replaced"], ["h1", "h2"])
        self.assertEqual(basic["events"],
                         ["delegate_0xb0", "delegate_0x178", "delegate_0x188"])
        self.assertTrue(basic["flag_41a"])
        none = by_id["rh_no_candidates"]["expect"]
        self.assertEqual(none["candidates"], [])
        self.assertEqual(none["hand"], ["h1"])
        self.assertEqual(none["replaced"], [])
        self.assertEqual(none["events"], [])
        self.assertFalse(none["flag_41a"])
        trim = by_id["rh_trim_history_64"]["expect"]
        self.assertEqual(len(trim["replaced"]), 64)
        self.assertEqual(trim["replaced"][0], "old06")
        self.assertEqual(trim["replaced"][-1], "old69")

    def test_lastdrink_and_doping_vectors_present(self):
        by_id = {c["id"]: c for c in VECTORS["cases"]}
        self.assertEqual(by_id["ld_append_two_calls"]["expect"],
                         {"get_7": [10, 20, 30], "get_8": []})
        self.assertEqual(by_id["ld_append_empty_and_reset"]["expect"],
                         {"seq": [[1, 2], [1, 2], [], [3]]})
        self.assertEqual(
            by_id["ld_scope_within_reset_window"]["expect"],
            {"seq": [[10, 20, 30, 40, 50], [60]]})
        self.assertEqual(by_id["doping_count"]["expect"], [0, 1, 2, 5])
        self.assertEqual(by_id["doping_liver_item"]["expect"],
                         [101, 101, 102, 103, 104, 104])

    def test_gate_vectors_present(self):
        by_id = {c["id"]: c for c in VECTORS["cases"]}
        self.assertTrue(by_id["gate_true"]["expect"])
        self.assertTrue(by_id["gate_rdr_1"]["expect"])
        self.assertFalse(by_id["gate_zero"]["expect"])
        self.assertFalse(by_id["gate_negative"]["expect"])
        self.assertFalse(by_id["gate_flag_false"]["expect"])
        self.assertFalse(by_id["gate_eligible_false"]["expect"])


class ModelTests(unittest.TestCase):
    def test_constants(self):
        self.assertEqual(len(model.EXE_SHA256), 64)
        self.assertEqual(model.EXE_SIZE, 151393064)
        self.assertEqual(model.RAND_MASK, 0x7FFF)
        self.assertEqual(model.MAX_HAND_GEN_COUNT, 5)
        self.assertEqual(model.REPLACED_HISTORY_CAP, 0x40)
        self.assertEqual(model.MIN_DECAY, struct.unpack("<f", bytes.fromhex("0ad7233c"))[0])
        self.assertEqual(model.INV_32767, struct.unpack("<f", bytes.fromhex("00010038"))[0])

    def test_f32_rounding(self):
        self.assertEqual(model.f32(1.0), 1.0)
        self.assertEqual(model.f32(0.7), struct.unpack("<f", struct.pack("<f", 0.7))[0])
        self.assertNotEqual(model.f32(0.7), 0.7)
        self.assertEqual(model.f32(model.INV_32767), model.INV_32767)

    def test_decay_helper_branches(self):
        # copies == 0 -> base weight untouched
        self.assertEqual(model.decayed_draw_weight(70, 0.7, 0), 70.0)
        # decay >= 1.0 -> base weight untouched even with copies
        self.assertEqual(model.decayed_draw_weight(70, 1.0, 5), 70.0)
        self.assertEqual(model.decayed_draw_weight(70, 1.5, 2), 70.0)
        self.assertEqual(model.decayed_draw_weight(70, float("inf"), 2), 70.0)
        # base <= 0 -> 0.0
        self.assertEqual(model.decayed_draw_weight(-5, 0.7, 2), 0.0)
        self.assertEqual(model.decayed_draw_weight(0, 0.7, 2), 0.0)
        # decay < 1 clamped up to 0.01 before powf
        self.assertAlmostEqual(model.decayed_draw_weight(70, 0.0, 2), 0.007, places=6)
        self.assertAlmostEqual(model.decayed_draw_weight(70, 0.001, 2), 0.007, places=6)
        self.assertAlmostEqual(model.decayed_draw_weight(70, -0.5, 3), 0.00007, places=7)
        # normal decay: base * decay^copies
        self.assertAlmostEqual(model.decayed_draw_weight(70, 0.7, 1), 49.0, places=4)
        self.assertAlmostEqual(model.decayed_draw_weight(70, 0.7, 2), 34.3, places=4)
        self.assertAlmostEqual(model.decayed_draw_weight(20, 0.7, 2), 9.8, places=4)
        self.assertAlmostEqual(model.decayed_draw_weight(10, 0.7, 4), 2.401, places=4)
        self.assertAlmostEqual(model.decayed_draw_weight(123, 0.5, 1), 61.5, places=4)

    def test_copies_in_hand_counts_nulls_skipped(self):
        self.assertEqual(model.copies_in_hand([], 2), 0)
        self.assertEqual(model.copies_in_hand([None, None], 2), 0)
        self.assertEqual(model.copies_in_hand([None, 1, 2, 2, 3, 2], 2), 3)
        self.assertEqual(model.copies_in_hand([2], 1), 0)

    def test_weighted_pick_boundaries(self):
        # strict roll < cumulative; zero-weight candidates are skipped
        self.assertEqual(model._weighted_pick(["a", "b", "c"], [0.0, 1.0, 0.0], 1.0, 0), "b")
        self.assertEqual(model._weighted_pick(["a", "b", "c"], [0.0, 1.0, 0.0], 1.0, 32767), "b")
        # roll == cumulative is not enough: falls through to last positive-weight item
        self.assertEqual(model._weighted_pick(["a", "b"], [1.0, 1.0], 2.0, 32767), "b")
        self.assertEqual(model._weighted_pick(["a", "b"], [1.0, 1.0], 2.0, 16383), "a")
        self.assertEqual(model._weighted_pick(["a", "b"], [1.0, 1.0], 2.0, 16384), "b")
        self.assertIsNone(model._weighted_pick(["a", "b"], [0.0, 0.0], 0.0, 0))

    def test_uniform_index_bounds(self):
        self.assertEqual(model._uniform_index(0, 3), 0)
        self.assertEqual(model._uniform_index(16384, 3), 1)
        self.assertEqual(model._uniform_index(32767, 3), 2)
        self.assertEqual(model._uniform_index(0xFFFF, 3), 2)  # masked to 0x7fff
        self.assertEqual(model._uniform_index(32767, 1), 0)
        self.assertEqual(model._uniform_index(0, 0), 0)

    def test_hand_gen_count_clamp(self):
        self.assertEqual(model.hand_gen_count(4, 4), 5)
        self.assertEqual(model.hand_gen_count(2, 3), 5)
        self.assertEqual(model.hand_gen_count(-3, -4), 0)
        self.assertEqual(model.hand_gen_count(-3, 1), 0)
        self.assertEqual(model.hand_gen_count(1, 1), 2)

    def test_select_decay_changes_pool_probabilities(self):
        # 4 copies of skill2: weight = 20 * 0.7^4 ~= 4.802, total = 84.802
        total = model.f32(70.0 + model.f32(20.0 * 0.7 ** 4) + 10.0)
        self.assertAlmostEqual(total, 84.802, places=3)
        # roll = (rand / 32767) * total; cumulatives are 70, 74.802, 84.802
        self.assertEqual(model.select_additional_skill_random(BASE_ENTRIES, [2, 2, 2, 2], 27000), "skill1")
        self.assertEqual(model.select_additional_skill_random(BASE_ENTRIES, [2, 2, 2, 2], 28000), "skill2")
        self.assertEqual(model.select_additional_skill_random(BASE_ENTRIES, [2, 2, 2, 2], 29500), "skill3")
        self.assertEqual(model.select_additional_skill_random(BASE_ENTRIES, [2, 2, 2, 2], 0), "skill1")
        self.assertEqual(model.select_additional_skill_random(BASE_ENTRIES, [2, 2, 2, 2], 32767), "skill3")

    def test_select_uniform_fallback_includes_zero_weight_entries(self):
        entries = [
            {"name": "a", "skill_item_id": 1, "weight": 0, "hand_count_decay": 1.0},
            {"name": "b", "skill_item_id": 2, "weight": -5, "hand_count_decay": 0.7},
            {"name": "c", "skill_item_id": 3, "weight": 0, "hand_count_decay": 1.0},
        ]
        got = [model.select_additional_skill_random(entries, [], r)
               for r in (0, 16384, 32767)]
        self.assertEqual(got, ["a", "b", "c"])

    def test_select_no_candidates_returns_none(self):
        self.assertIsNone(model.select_additional_skill_random([], [], 0))
        self.assertIsNone(model.select_additional_skill_random([None, None], [], 0))

    def test_get_additional_skills_unique_order(self):
        a, b, c = object(), object(), object()
        got = model.get_additional_skills([a, None, b, a], b)
        self.assertEqual(got, [a, b])
        got = model.get_additional_skills([None, None], c)
        self.assertEqual(got, [c])
        self.assertEqual(model.get_additional_skills([], None), [])

    def test_weighted_hand_draw_decay_sequence(self):
        res = model.weighted_hand_draw(BASE_ENTRIES, [], (0, 3), 5, [24575, 24575, 24575])
        self.assertEqual(res["hand"], [2, 2, 1])
        self.assertEqual(res["passes"], 3)
        self.assertEqual(len(res["weights_used"]), 3)
        first, second, third = res["weights_used"]
        self.assertEqual(first, [70.0, 20.0, 10.0])
        self.assertAlmostEqual(second[1], 14.0, places=4)
        self.assertEqual(second[0], 70.0)
        self.assertAlmostEqual(third[1], 9.8, places=4)
        self.assertEqual(res["events"], ["delegate_0xb0", "delegate_0x178"])
        self.assertTrue(res["flag_41a"])

    def test_weighted_hand_draw_zero_total_stops_without_rand(self):
        cands = [
            {"name": "z1", "skill_item_id": 1, "weight": 0, "hand_count_decay": 1.0},
            {"name": "z2", "skill_item_id": 2, "weight": -5, "hand_count_decay": 0.7},
        ]

        def rands():
            raise AssertionError("rand must not be consumed when total <= 0")
            yield 0  # pragma: no cover

        res = model.weighted_hand_draw(cands, [], (3, 0), 5, rands())
        self.assertEqual(res["hand"], [])
        self.assertEqual(res["passes"], 0)
        self.assertEqual(res["events"], ["delegate_0xb0", "delegate_0x178"])
        self.assertEqual(res["weights_used"], [[0.0, 0.0]])

    def test_weighted_hand_draw_limit_and_create_none(self):
        res = model.weighted_hand_draw(BASE_ENTRIES, [], (5, 0), 2, [0, 0, 0])
        self.assertEqual(res["passes"], 2)
        res = model.weighted_hand_draw(BASE_ENTRIES, [], (5, 0), 2, [0, 0, 0, 0], bonus_hand_limit=2)
        self.assertEqual(res["passes"], 4)
        res = model.weighted_hand_draw(BASE_ENTRIES, [], (2, 0), -1, [])
        self.assertEqual(res["passes"], 0)
        self.assertEqual(res["hand"], [])

        calls = []

        def create(cand):
            calls.append(cand["name"])
            return None

        res = model.weighted_hand_draw(BASE_ENTRIES, [], (2, 0), 5, [0, 0], create=create)
        self.assertEqual(calls, ["skill1", "skill1"])
        self.assertEqual(res["hand"], [])
        # exe 0x144e10583..0x144e105ac increments the loop counter even when
        # 0x144e0cbd0 returns null (0x144e10517 je skips only the append).
        self.assertEqual(res["passes"], 2)

    def test_weighted_hand_draw_existing_copies_decay(self):
        res = model.weighted_hand_draw(BASE_ENTRIES, [2, 2, 3], (1, 0), 5, [0])
        self.assertEqual(res["hand"], [2, 2, 3, 1])
        self.assertEqual(res["weights_used"][0][1], model.decayed_draw_weight(20, 0.7, 2))
        self.assertAlmostEqual(res["weights_used"][0][2], 7.0, places=4)  # one copy of skill3 (decay 0.7)
        self.assertEqual(res["weights_used"][0][0], 70.0)  # skill1 decay 1.0 -> unchanged

    def test_replace_uniform_pick_and_filters(self):
        skills = [
            slot("s1", 1, rdr=70),
            slot("s2", 2, rdr=20),
            slot("s3_rdr0", 3, rdr=0),
            slot("s1_dup", 1, rdr=50),
            slot("s4_inelig", 4, rdr=10, elig=False),
            slot("s5_noflag", 5, rdr=10, flag=False),
        ]
        drinks = [
            {"enabled_48": True, "flag_49": False,
             "special": {"name": "sp8", "skill_item_id": 8, "flag_a1": True, "eligible": True}},
            {"enabled_48": False, "flag_49": False,
             "special": {"name": "sp9", "skill_item_id": 9, "flag_a1": True, "eligible": True}},
            {"enabled_48": True, "flag_49": True,
             "special": {"name": "sp10", "skill_item_id": 10, "flag_a1": True, "eligible": True}},
            {"enabled_48": True, "flag_49": False,
             "special": {"name": "sp8_dup", "skill_item_id": 8, "flag_a1": True, "eligible": True}},
        ]
        hand = [
            {"name": "h1", "skill_item_id": 1, "flag_a1": True, "eligible": True},
            {"name": "h2", "skill_item_id": 2, "flag_a1": True, "eligible": True},
            {"name": "h3", "skill_item_id": 3, "flag_a1": True, "eligible": False},
            {"name": "h4", "skill_item_id": 4, "flag_a1": False, "eligible": True},
            None,
        ]
        res = model.replace_hand_slots(skills, drinks, hand, [0, 32767])
        self.assertEqual([c["name"] for c in res["candidates"]], ["s1", "s2", "sp8"])
        self.assertEqual([h["name"] if h else None for h in res["hand"]],
                         ["s1", "sp8", "h3", "h4", None])
        self.assertEqual([h["name"] for h in res["replaced"]], ["h1", "h2"])
        self.assertEqual(res["events"],
                         ["delegate_0xb0", "delegate_0x178", "delegate_0x188"])
        self.assertTrue(res["flag_41a"])

    def test_replace_create_none_keeps_slot(self):
        skills = [slot("s1", 1)]
        hand = [{"name": "h1", "skill_item_id": 9, "flag_a1": True, "eligible": True}]
        res = model.replace_hand_slots(skills, [], hand, [0], create=lambda chosen, old: None)
        self.assertEqual([h["name"] for h in res["hand"]], ["h1"])
        self.assertEqual(res["replaced"], [])
        # broadcasts still happen because candidate list was non-empty
        self.assertEqual(res["events"],
                         ["delegate_0xb0", "delegate_0x178", "delegate_0x188"])

    def test_replace_history_trimmed_to_64(self):
        skills = [slot("s1", 1)]
        hand = [{"name": "old%02d" % i, "skill_item_id": 1, "flag_a1": True, "eligible": True}
                for i in range(70)]
        res = model.replace_hand_slots(skills, [], hand, [0] * 70)
        self.assertEqual(len(res["replaced"]), 64)
        self.assertEqual(res["replaced"][0]["name"], "old06")
        self.assertEqual(res["replaced"][-1]["name"], "old69")
        self.assertEqual([h["name"] for h in res["hand"]], ["s1"] * 70)

    def test_random_draw_rate_gate(self):
        self.assertTrue(model.random_draw_rate_gate(1, True, True))
        self.assertTrue(model.random_draw_rate_gate(70, True, True))
        self.assertFalse(model.random_draw_rate_gate(0, True, True))
        self.assertFalse(model.random_draw_rate_gate(-1, True, True))
        self.assertFalse(model.random_draw_rate_gate(70, False, True))
        self.assertFalse(model.random_draw_rate_gate(70, True, False))

    def test_last_drink_append_get_reset(self):
        state = {}
        self.assertEqual(model.last_drink_get(state, 7), [])
        model.last_drink_append(state, 7, [10, 20])
        self.assertEqual(model.last_drink_get(state, 7), [10, 20])
        model.last_drink_append(state, 7, [30])
        self.assertEqual(model.last_drink_get(state, 7), [10, 20, 30])
        got = model.last_drink_get(state, 7)
        got.append(999)
        self.assertEqual(model.last_drink_get(state, 7), [10, 20, 30])  # copy semantics
        model.last_drink_append(state, 7, [])
        self.assertEqual(model.last_drink_get(state, 7), [10, 20, 30])
        self.assertEqual(model.last_drink_get(state, 8), [])
        model.last_drink_reset(state)
        self.assertEqual(model.last_drink_get(state, 7), [])
        model.last_drink_append(state, 7, [60])
        self.assertEqual(model.last_drink_get(state, 7), [60])

    def test_doping_count_and_liver_id_match_owner(self):
        for n in range(-3, 9):
            self.assertEqual(model.doping_draw_count(n), owner_model.doping_draw_count(n))
        for rank in range(-3, 9):
            self.assertEqual(model.doping_liver_item_id(rank), owner_model.doping_liver_item_id(rank))
        self.assertEqual(model.doping_liver_item_id(0), 101)
        self.assertEqual(model.doping_liver_item_id(3), 104)
        self.assertEqual(model.doping_liver_item_id(9), 104)
        self.assertEqual(model.doping_liver_item_id(-2), 101)
        self.assertEqual(model.doping_draw_count(0), 0)
        self.assertEqual(model.doping_draw_count(-1), 0)
        self.assertEqual(model.doping_draw_count(5), 5)


class CrossModelTests(unittest.TestCase):
    def test_existing_u08_owner_vectors_pass(self):
        data = json.loads(BAR_VECTORS_PATH.read_text(encoding="utf-8"))
        cases = [c for c in data["cases"] if c.get("unit") == "U08"]
        self.assertEqual(len(cases), 11)
        for case in cases:
            got = getattr(owner_model, case["fn"])(*case["args"])
            self.assertEqual(got, case["expect"],
                             "%s %s%r -> %r expected %r"
                             % (case["id"], case["fn"], case["args"], got, case["expect"]))

    def test_helper_model_matches_owner_u08_vectors(self):
        data = json.loads(BAR_VECTORS_PATH.read_text(encoding="utf-8"))
        cases = [c for c in data["cases"] if c.get("unit") == "U08"]
        self.assertEqual({c["fn"] for c in cases},
                         {"doping_liver_item_id", "doping_draw_count"})
        for case in cases:
            got = getattr(model, case["fn"])(*case["args"])
            self.assertEqual(got, case["expect"], case["id"])

    def test_extracted_skill_and_drink_data(self):
        skills = {a["name"]: a["properties"]
                  for a in json.loads((DATA_DIR / "skill_items.json").read_text(encoding="utf-8"))["assets"]}
        drinks = json.loads((DATA_DIR / "drinks.json").read_text(encoding="utf-8"))["assets"]
        self.assertEqual(skills["DA_SkillItemV2_0001"]["SkillItemID"], 1)
        self.assertEqual(skills["DA_SkillItemV2_0001"]["RandomDrawRate"], 70)
        self.assertNotIn("HandCountDrawDecay", skills["DA_SkillItemV2_0001"])
        for name, sid, rdr in (("DA_SkillItemV2_0002", 2, 20), ("DA_SkillItemV2_0003", 3, 10)):
            self.assertEqual(skills[name]["SkillItemID"], sid)
            self.assertEqual(skills[name]["RandomDrawRate"], rdr)
            self.assertAlmostEqual(skills[name]["HandCountDrawDecay"], 0.7, places=6)
        self.assertEqual(len(drinks), 12)
        special = 0
        for d in drinks:
            p = d["properties"]
            if p.get("AdditionalSpecialSkill"):
                special += 1
            pairs = [(x["Skill"]["asset"].split("/")[-1], x["Weight"])
                     for x in p.get("AdditionalSkills", [])]
            self.assertEqual(pairs, [
                ("DA_SkillItemV2_0001", 70),
                ("DA_SkillItemV2_0002", 20),
                ("DA_SkillItemV2_0003", 10),
            ], d["name"])
        self.assertEqual(special, 7)

    def test_data_driven_weight_totals(self):
        # with two copies of skill2 in hand: 70 + 20*0.7^2 + 10 = 89.8
        entries = [
            {"name": "s1", "skill_item_id": 1, "weight": 70, "hand_count_decay": 1.0},
            {"name": "s2", "skill_item_id": 2, "weight": 20, "hand_count_decay": 0.7},
            {"name": "s3", "skill_item_id": 3, "weight": 10, "hand_count_decay": 0.7},
        ]
        self.assertAlmostEqual(model.decayed_draw_weight(20, 0.7, 2), 9.8, places=4)
        total = model.f32(70.0 + model.decayed_draw_weight(20, 0.7, 2) + 10.0)
        self.assertAlmostEqual(total, 89.8, places=3)
        # cumulatives are 70 (s1), 79.8 (s2), 89.8 (s3)
        boundary_rand = int(79.8 / total * 32767)
        self.assertEqual(model.select_additional_skill_random(entries, [2, 2], boundary_rand - 20), "s2")
        self.assertEqual(model.select_additional_skill_random(entries, [2, 2], boundary_rand + 50), "s3")


class EvidenceTests(unittest.TestCase):
    def test_evidence_structure(self):
        probe.verify_evidence_structure(EVIDENCE)
        self.assertEqual(EVIDENCE["schema"], "p15-agent24-u08-evidence-v1")
        self.assertEqual(EVIDENCE["task"], "p15")
        self.assertEqual(EVIDENCE["agent"], 24)

    def test_exe_identity_recorded(self):
        binary = EVIDENCE["binary"]
        self.assertEqual(binary["sha256"], model.EXE_SHA256)
        self.assertEqual(binary["size"], model.EXE_SIZE)
        self.assertEqual(binary["image_base"], "0x140000000")
        self.assertEqual(binary["relative_path"], model.EXE_RELATIVE_PATH)

    def test_instruction_groups(self):
        groups = collections.Counter()
        for f in EVIDENCE["functions"]:
            for ins in f["instructions"]:
                groups[ins["group"]] += 1
        self.assertEqual(dict(groups), {
            "decay": 15,
            "getaddrandom": 21,
            "getaddskills": 9,
            "handgen": 23,
            "replace": 23,
            "getlast": 8,
            "drink": 6,
            "reset": 4,
            "helper": 4,
        })
        total = sum(groups.values())
        self.assertEqual(total, 113)
        self.assertEqual(total, len(probe.SPEC["instructions"]))
        for ins in probe.SPEC["instructions"]:
            self.assertEqual(len(bytes.fromhex(ins["hex"])), ins["size"], ins["va"])
            self.assertTrue(ins["disasm"], ins["va"])
        self.assertEqual(len(EVIDENCE["code_edges"]), 19)
        for edge in EVIDENCE["code_edges"]:
            self.assertEqual(len(bytes.fromhex(edge["hex"])), edge["size"], edge["va"])
            self.assertTrue(edge["edge"].startswith("0x144") or edge["edge"].startswith("0x141"))

    def test_reflection_tables_recorded(self):
        tables = EVIDENCE["reflection_tables"]
        self.assertEqual(set(tables), {"drink", "drinker"})
        drink = tables["drink"]
        self.assertEqual(drink["class"], "BCS_DrinkDataAsset")
        self.assertEqual(drink["table_va"], "0x1478beb10")
        self.assertEqual(drink["entry_count"], 6)
        self.assertEqual(drink["table_end_va"], drink["class_wide_string_va"])
        self.assertEqual(drink["class_wide_string_va"], "0x1478beb70")
        self.assertEqual([e["name"] for e in drink["entries"]], [
            "GetAdditionalSkillRandom", "GetAdditionalSkills", "GetBlessingMultiplier",
            "HasAdditionalSkill", "PlayEffects", "ResetToDefault",
        ])
        by_name = {e["name"]: e["thunk"] for e in drink["entries"]}
        self.assertEqual(by_name["GetAdditionalSkillRandom"], "0x144cf7650")
        self.assertEqual(by_name["GetAdditionalSkills"], "0x144cf76f0")
        drinker = tables["drinker"]
        self.assertEqual(drinker["class"], "BCS_DrinkerStatusComponent")
        self.assertEqual(drinker["table_va"], "0x1478c0ae0")
        self.assertEqual(drinker["entry_count"], 19)
        self.assertEqual(drinker["table_end_va"], drinker["class_wide_string_va"])
        self.assertEqual(drinker["class_wide_string_va"], "0x1478c0c10")
        by_name = {e["name"]: e["thunk"] for e in drinker["entries"]}
        self.assertEqual(by_name["Drink"], "0x144cf70e0")
        self.assertEqual(by_name["GetLastDrink"], "0x144cf80b0")
        self.assertEqual(by_name["Reset"], "0x144cf9f60")
        strings = {s["name"]: s for s in EVIDENCE["class_strings"]}
        self.assertEqual(strings["BCS_DrinkDataAsset"]["va"], "0x1478beb70")
        self.assertEqual(strings["BCS_DrinkerStatusComponent"]["va"], "0x1478c0c10")
        self.assertEqual(strings["BCS_SkillItemDataAsset"]["va"], "0x14791fc50")

    def test_constants_recorded(self):
        consts = {c["name"]: c for c in EVIDENCE["constants"]}
        self.assertEqual(consts["f32_one"]["hex"], "0000803f")
        self.assertEqual(consts["f32_one"]["va"], "0x146926338")
        self.assertEqual(consts["f32_min_decay"]["hex"], "0ad7233c")
        self.assertEqual(consts["f32_min_decay"]["va"], "0x1469262c8")
        self.assertEqual(consts["f32_inv_32767"]["hex"], "00010038")
        self.assertEqual(consts["f32_inv_32767"]["va"], "0x146952cb4")
        self.assertEqual(consts["iat_rand"]["va"], "0x1468f2e28")
        self.assertEqual(consts["iat_powf"]["va"], "0x1468f2980")
        self.assertEqual(struct.unpack("<f", bytes.fromhex(consts["f32_one"]["hex"]))[0], 1.0)
        self.assertAlmostEqual(
            struct.unpack("<f", bytes.fromhex(consts["f32_min_decay"]["hex"]))[0], 0.01, places=9)
        self.assertAlmostEqual(
            struct.unpack("<f", bytes.fromhex(consts["f32_inv_32767"]["hex"]))[0],
            1.0 / 32767.0, places=12)

    def test_findings_and_unresolved(self):
        findings = EVIDENCE["findings"]
        unresolved = EVIDENCE["unresolved"]
        self.assertEqual(len(findings), 9)
        self.assertEqual(len(unresolved), 6)
        self.assertTrue(all(f.startswith("CONFIRMED") for f in findings))
        joined = "\n".join(findings + unresolved)
        self.assertIn("0.01", joined)
        self.assertIn("powf", joined)
        self.assertIn("RandomDrawRate", joined)
        self.assertIn("strict roll < cumulative", joined)
        self.assertIn("LastDrink", joined)
        self.assertIn("Reset", joined)

    def test_vectors_count_in_evidence(self):
        vec = EVIDENCE["vectors"]
        self.assertEqual(vec["count"], len(VECTORS["cases"]))
        self.assertEqual(vec["count"], 55)
        self.assertEqual(vec["by_kind"],
                         dict(collections.Counter(c["kind"] for c in VECTORS["cases"])))

    def test_spec_constants_match_model(self):
        consts = {c["name"]: c for c in probe.SPEC["constants"]}
        self.assertEqual(struct.unpack("<f", bytes.fromhex(consts["f32_min_decay"]["hex"]))[0],
                         model.MIN_DECAY)
        self.assertEqual(struct.unpack("<f", bytes.fromhex(consts["f32_inv_32767"]["hex"]))[0],
                         model.INV_32767)
        self.assertEqual(struct.unpack("<f", bytes.fromhex(consts["f32_one"]["hex"]))[0],
                         model.F32_ONE)


if __name__ == "__main__":
    unittest.main()
