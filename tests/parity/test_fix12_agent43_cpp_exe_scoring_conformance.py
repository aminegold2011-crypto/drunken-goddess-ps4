#!/usr/bin/env python3
"""Unit tests for tools/parity/fix12_agent43_cpp_exe_scoring_conformance.py.

Pure-Python normalization/comparison checks (no exe, no build needed):
  python -m unittest tests.parity.test_fix12_agent43_cpp_exe_scoring_conformance -v
"""
from __future__ import annotations

import importlib.util
import json
import math
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "parity" / "fix12_agent43_cpp_exe_scoring_conformance.py"

spec = importlib.util.spec_from_file_location("agent43_cpp_exe", TOOL)
mod = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(mod)


class SanitizeAndEqualityTests(unittest.TestCase):
    def test_sanitize_non_finite(self):
        self.assertEqual(mod.sanitize_json(float("inf")), "inf")
        self.assertEqual(mod.sanitize_json(float("-inf")), "-inf")
        self.assertEqual(mod.sanitize_json(float("nan")), "nan")
        self.assertEqual(
            mod.sanitize_json({"a": [1.5, float("inf")], "b": True}),
            {"a": [1.5, "inf"], "b": True},
        )
        self.assertEqual(mod.sanitize_json([-0.0]), [-0.0])

    def test_sanitize_rejects_unknown(self):
        with self.assertRaises(TypeError):
            mod.sanitize_json(object())

    def test_strict_equal_bool_vs_int(self):
        self.assertTrue(mod.strict_equal(True, True))
        self.assertFalse(mod.strict_equal(True, 1))
        self.assertFalse(mod.strict_equal(0, False))
        self.assertTrue(mod.strict_equal(2, 2.0))
        self.assertFalse(mod.strict_equal([1, 2], [1, 2, 3]))
        self.assertTrue(mod.strict_equal({"a": [1]}, {"a": [1]}))
        self.assertFalse(mod.strict_equal({"a": 1}, {"a": 1, "b": 2}))


class EventMappingTests(unittest.TestCase):
    def test_coin_sequence_mapping(self):
        events = [
            ["coin_changed_0x40", [300, 0]],
            ["COIN_ZERO", {"fname_va": 0x14793CBD8, "value": 1}],
            ["one_shot_flag_broadcast", True],
        ]
        self.assertEqual(
            mod.coin_sequence_from_events(events),
            [
                ["broadcast", "0x40", [300, 0]],
                ["stat", "COIN_ZERO", 1],
                ["broadcast", "0xb0", 1],
            ],
        )
        events2 = [
            ["coin_changed_0x40", [0, 50]],
            ["COIN_EARNED", {"amount": 50}],
            ["one_shot_flag_broadcast", True],
        ]
        self.assertEqual(
            mod.coin_sequence_from_events(events2),
            [
                ["broadcast", "0x40", [0, 50]],
                ["stat", "COIN_EARNED", 50],
                ["broadcast", "0xb0", 1],
            ],
        )

    def test_level_canon_mapping(self):
        events = [
            ["one_shot_flag_broadcast", True],
            ["cached_alcohol_changed", [7, 55]],
        ]
        self.assertEqual(
            mod.level_canon_from_events(events),
            [["0xb0", 1], ["0xa0", 7, 55]],
        )

    def test_xp_sequence_mapping(self):
        events = [
            ["effective_xp_changed", 50],
            ["one_shot_flag_broadcast", True],
            ["level_changed", [1, 2]],
            ["lp_changed", [0, 0]],
        ]
        self.assertEqual(
            mod.xp_sequence_from_events(events),
            ["0x158", "0xb0", "0x148", "0xc0"],
        )
        self.assertEqual(
            mod.xp_sequence_from_events([["alcohol_max_changed", [0, 1]]]), []
        )


class CompareGroupTests(unittest.TestCase):
    def test_scalar_groups(self):
        ok, detail = mod.compare_group("effective_total_xp", 55, 55)
        self.assertTrue(ok, detail)
        ok, _ = mod.compare_group("effective_total_xp", 55, 54)
        self.assertFalse(ok)
        ok, _ = mod.compare_group("is_fam_overkill", True, 1)
        self.assertFalse(ok)

    def test_calc_victory_coin_reward_and_deck(self):
        ok, _ = mod.compare_group(
            "calc_victory_coin_reward", 60, {"reward": 60, "base": 60}
        )
        self.assertTrue(ok)
        ok, _ = mod.compare_group(
            "calc_victory_coin_reward", 60, {"reward": 61, "base": 61}
        )
        self.assertFalse(ok)
        ok, _ = mod.compare_group(
            "calc_drink_deck_bonus",
            [20, 0, 2, 30],
            {
                "sum_alcohol": 20,
                "special_count": 0,
                "same_alcohol_count": 2,
                "bonus": 30,
            },
        )
        self.assertTrue(ok)
        ok, _ = mod.compare_group(
            "calc_drink_deck_bonus",
            [20, 0, 2, 30],
            {
                "sum_alcohol": 20,
                "special_count": 0,
                "same_alcohol_count": 3,
                "bonus": 30,
            },
        )
        self.assertFalse(ok)

    def test_apply_level_row(self):
        exe = {
            "alcohol_max": 20,
            "lp": 2,
            "max_lp": 2,
            "trick_count": 1,
            "hand_limit": 4,
            "soul_capacity": 4,
            "soul_variety": 7,
            "broadcast_flag": 1,
            "cached_1e8": 55,
            "broadcast_canon": [["0xb0", 1], ["0xa0", 7, 55]],
        }
        cpp = {
            "state": {
                "alcohol_max": 20,
                "lp": 2,
                "max_lp": 2,
                "trick_count": 1,
                "hand_limit": 4,
                "soul_capacity": 4,
                "soul_variety": 7,
                "broadcast_flag": 1,
                "cached_alcohol": 55,
            },
            "events": [
                ["one_shot_flag_broadcast", True],
                ["cached_alcohol_changed", [7, 55]],
            ],
        }
        ok, detail = mod.compare_group("apply_level_row", exe, cpp)
        self.assertTrue(ok, detail)
        cpp_bad = json.loads(json.dumps(cpp))
        cpp_bad["events"] = [["one_shot_flag_broadcast", True]]
        ok, detail = mod.compare_group("apply_level_row", exe, cpp_bad)
        self.assertFalse(ok)
        self.assertIn("broadcast_canon", detail)
        # Pre-fix03 adapters omit cached_alcohol from PlayerState JSON: report
        # a concrete missing-field mismatch instead of raising KeyError.
        cpp_missing = json.loads(json.dumps(cpp))
        del cpp_missing["state"]["cached_alcohol"]
        ok, detail = mod.compare_group("apply_level_row", exe, cpp_missing)
        self.assertFalse(ok)
        self.assertIn("cached_1e8", detail)
        self.assertIn("<missing>", detail)
        # Same for add_battle_xp state/result fields.
        exe_xp = {
            "total_xp": 50,
            "level": 2,
            "lp": 0,
            "max_lp": 0,
            "alcohol_max": 16,
            "trick_count": 0,
            "hand_limit": 3,
            "soul_capacity": 3,
            "soul_variety": 7,
            "run_alcohol_consumed": 0,
            "broadcast_flag": 1,
            "effective_xp": 50,
            "cached_1e8": 0,
            "broadcast_seq": ["0x158", "0xb0", "0x148"],
        }
        cpp_xp_missing = {
            "state": {
                "total_xp": 50,
                "level": 2,
                "lp": 0,
                "max_lp": 0,
                "alcohol_max": 16,
                "trick_count": 0,
                "hand_limit": 3,
                "soul_capacity": 3,
                "soul_variety": 7,
                "run_alcohol_consumed": 0,
                "broadcast_flag": 1,
            },
            "events": [
                ["effective_xp_changed", 50],
                ["one_shot_flag_broadcast", True],
                ["level_changed", [1, 2]],
            ],
            "result": {"total_xp": 50, "level": 2, "effective_xp": 50},
        }
        ok, detail = mod.compare_group("add_battle_xp", exe_xp, cpp_xp_missing)
        self.assertFalse(ok)
        self.assertIn("cached_1e8", detail)
        self.assertIn("<missing>", detail)

    def test_add_battle_xp(self):
        exe = {
            "total_xp": 50,
            "level": 2,
            "lp": 0,
            "max_lp": 0,
            "alcohol_max": 16,
            "trick_count": 0,
            "hand_limit": 3,
            "soul_capacity": 3,
            "soul_variety": 7,
            "run_alcohol_consumed": 0,
            "broadcast_flag": 1,
            "effective_xp": 50,
            "cached_1e8": 0,
            "broadcast_seq": ["0x158", "0xb0", "0x148"],
        }
        cpp = {
            "state": {
                "total_xp": 50,
                "level": 2,
                "lp": 0,
                "max_lp": 0,
                "alcohol_max": 16,
                "trick_count": 0,
                "hand_limit": 3,
                "soul_capacity": 3,
                "soul_variety": 7,
                "run_alcohol_consumed": 0,
                "broadcast_flag": 1,
                "cached_alcohol": 0,
            },
            "events": [
                ["effective_xp_changed", 50],
                ["one_shot_flag_broadcast", True],
                ["level_changed", [1, 2]],
            ],
            "result": {"total_xp": 50, "level": 2, "effective_xp": 50},
        }
        ok, detail = mod.compare_group("add_battle_xp", exe, cpp)
        self.assertTrue(ok, detail)
        cpp_bad = json.loads(json.dumps(cpp))
        cpp_bad["result"]["effective_xp"] = 49
        ok, detail = mod.compare_group("add_battle_xp", exe, cpp_bad)
        self.assertFalse(ok)
        self.assertIn("effective_xp", detail)

    def test_add_coin_helper_and_set_coin(self):
        exe = {
            "coin": 0,
            "flag": 1,
            "sequence": [
                ["broadcast", "0x40", [300, 0]],
                ["stat", "COIN_ZERO", 1],
                ["broadcast", "0xb0", 1],
            ],
            "early_return": None,
        }
        cpp = {
            "return": 0,
            "state": {"coin": 0, "broadcast_flag": 1},
            "events": [
                ["coin_changed_0x40", [300, 0]],
                ["COIN_ZERO", {"value": 1}],
                ["one_shot_flag_broadcast", True],
            ],
        }
        ok, detail = mod.compare_group("add_coin_helper", exe, cpp)
        self.assertTrue(ok, detail)
        exe_noop = {
            "coin": 50,
            "flag": 0,
            "sequence": [],
            "early_return": 50,
        }
        cpp_noop = {
            "return": 50,
            "state": {"coin": 50, "broadcast_flag": 0},
            "events": [],
        }
        ok, detail = mod.compare_group("add_coin_helper", exe_noop, cpp_noop)
        self.assertTrue(ok, detail)
        # Early-out rax is a non-contractual register residual on the exe side
        # (probe return_value_mismatches); it is reported, not failed, while the
        # coin/flag/sequence contract stays strict.
        cpp_noop_bad = dict(cpp_noop)
        cpp_noop_bad["return"] = 51
        ok, detail = mod.compare_group("add_coin_helper", exe_noop, cpp_noop_bad)
        self.assertTrue(ok, detail)
        self.assertIn("register_residual", detail)
        cpp_noop_state_bad = json.loads(json.dumps(cpp_noop))
        cpp_noop_state_bad["state"]["coin"] = 51
        ok, detail = mod.compare_group("add_coin_helper", exe_noop, cpp_noop_state_bad)
        self.assertFalse(ok)
        self.assertIn("coin:", detail)
        exe_set = {"coin": 50, "flag": 1, "sequence": [["broadcast", "0x40", [10, 50]], ["broadcast", "0xb0", 1]]}
        cpp_set = {
            "return": 50,
            "state": {"coin": 50, "broadcast_flag": 1},
            "events": [
                ["coin_changed_0x40", [10, 50]],
                ["one_shot_flag_broadcast", True],
            ],
        }
        ok, detail = mod.compare_group("set_coin_wrapper", exe_set, cpp_set)
        self.assertTrue(ok, detail)


if __name__ == "__main__":
    unittest.main()
