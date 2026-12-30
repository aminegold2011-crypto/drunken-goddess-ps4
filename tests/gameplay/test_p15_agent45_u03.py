#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline tests for the p15 agent-45 U03 residual helper slice.

Covers the helper probe ``tools/gameplay/p15_agent45_u03_probe.py`` and its
deterministic evidence artifact ``analysis/gameplay/p15_agent45_u03.json``:

* U03 DrinkTransformRules evidence/artifact contract (functions, constants,
  string literals, rule layouts, blockers, verification pointers);
* rate-roll / fallback-slot / weight-normalization / weighted-picker model;
* ApplyDrinkTransform reference model (modifier-first order, first match, no
  chaining, unlock gate + deck bypass, TemporarilyDrawableDrinks map,
  AllowedAlcohols blessed-target gate, rate<=0 skip);
* PoolBuilder reference model (strong/weak buckets, AllowedAlcohols,
  bDrawOnlyByTransform, TemporarilyDrawableDrawables second pass, min-rate /
  base-rate / special-weight normalization, InfernoSeven);
* deck sort comparator (Alcohol ascending, DrinkID descending);
* cooked-data crosschecks derived from the committed extracted JSON files;
* probe CLI drift/tamper/PE-helper behavior without touching the original exe.

Run from the repository root:

  python tests/gameplay/test_p15_agent45_u03.py -v
  python -m unittest tests.gameplay.test_p15_agent45_u03 -v

Pure stdlib, offline and deterministic. The shipping exe (never committed) is
only required for ``p15_agent45_u03_probe.py --check --exe <path>`` on a VM
that has ``C:\\dgps4-cache\\original`` populated.
"""
from __future__ import annotations

import copy
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS = REPO_ROOT / "tools" / "gameplay"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import p15_agent45_u03_probe as probe  # noqa: E402

EVIDENCE_PATH = REPO_ROOT / "analysis" / "gameplay" / "p15_agent45_u03.json"
EXTRACTED_DATA = REPO_ROOT / "analysis" / "gameplay" / "extracted" / "data"


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


EVIDENCE = _load(EVIDENCE_PATH)
ARTIFACT = probe.build_artifact()


def _drink(drink_id, alcohol, **kw):
    return probe._drink(drink_id, alcohol, **kw)


def _rule(**kw):
    rule = {
        "source_type": 0,
        "source_id": -1,
        "source_alcohol_type": 0,
        "target_id": 0,
        "target_present": True,
        "target_enabled": True,
        "target_base_alcohol": 5,
        "target_shift": 0,
        "rate": 100,
        "require_unlocked": False,
        "from_modifier": False,
    }
    rule.update(kw)
    return rule


class EvidenceMetadataTests(unittest.TestCase):
    def test_schema_and_identity(self):
        self.assertEqual(EVIDENCE["schema"], "dgps4.rev.p15_agent45_u03/1")
        self.assertEqual(EVIDENCE["task"], "p15")
        self.assertEqual(EVIDENCE["agent"], 45)
        self.assertEqual(EVIDENCE["slice"], "U03")
        self.assertIn("DrinkTransformRules", EVIDENCE["title"])
        self.assertEqual(EVIDENCE["base"]["owner_branch"], "agent-20/p15")
        self.assertEqual(
            EVIDENCE["base"]["owner_commit"],
            "8deae2f60de15b85e1628ba08687b407762c0c8a",
        )
        self.assertEqual(EVIDENCE["base"]["helper_branch"], "agent-45/help-p15")
        self.assertIn("helper-prefixed new files only", EVIDENCE["base"]["scope"])

    def test_source_provenance(self):
        src = EVIDENCE["source"]
        self.assertEqual(src["exe_name"], "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
        self.assertEqual(
            src["exe_sha256"],
            "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        )
        self.assertEqual(src["exe_size"], 151393064)
        self.assertEqual(src["image_base"], "0x140000000")
        self.assertIs(src["original_game_files_committed"], False)
        self.assertIs(src["ios_port_used"], False)

    def test_functions_table(self):
        fns = EVIDENCE["functions"]
        self.assertEqual(len(fns), 27)
        names = [f["name"] for f in fns]
        self.assertEqual(len(names), len(set(names)))
        vas = [f["va"] for f in fns]
        self.assertEqual(len(vas), len(set(vas)))
        for fn in fns:
            self.assertTrue(fn["va"].startswith("0x14"), fn["name"])
            self.assertEqual(len(fn["signature16"]), 32, fn["name"])
            bytes.fromhex(fn["signature16"])
            self.assertTrue(fn["role"])
            self.assertTrue(fn["confidence"])
        by_name = {f["name"]: f for f in fns}
        expected = {
            "AppendTransformRules": "0x144dea9a0",
            "RuntimeTransformRuleCtor": "0x144de9b70",
            "SetupDrinkDeck": "0x144df7710",
            "SortDeckDrinks": "0x144dea0f0",
            "SortDeckLeaf": "0x144de9f40",
            "ApplyDrinkTransform": "0x144deb6c0",
            "GetCandidateDrinkFromPool": "0x144def8c0",
            "BuildDrinkPool": "0x144dee180",
            "NormalizePoolWeights": "0x144de6440",
            "ComputeBaseThresholdRate": "0x144de6410",
            "PickWeightedSpecial": "0x144df3c80",
            "ApplyDrinkDrawModifier": "0x144df6de0",
            "CopyModifierStruct": "0x144dea630",
            "FindDrawableDrinkByID": "0x144df0630",
            "GetDrinkBlessingCount": "0x144df1060",
            "ApplyBartenderABV": "0x144deb320",
            "ResolveDrinkRuntimeCopy": "0x144df2a60",
            "InitDrinkDeckOption": "0x144df1ff0",
            "UnlockDrinkUFunctionThunk": "0x144d2ab70",
            "PlayerProgressUnlockDrink": "0x144e136c0",
            "PlayerProgressAddUnlockedDrink": "0x144e05b40",
            "PlayerProgressRebuildUnlockState": "0x144e0eb50",
            "PlayerProgressFindDrinkByID": "0x144e09f50",
            "RewardEffectUnlockDrinkApply": "0x144dccf90",
            "ItemGrantUnlockDrinksPath": "0x144e29524",
            "CreateStrongWeakDeckBucket": "0x144de9db0",
            "RandRangeInclusive": "0x141ea8830",
        }
        self.assertEqual(set(by_name), set(expected))
        for name, va in expected.items():
            self.assertEqual(by_name[name]["va"], va, name)

    def test_constants_match_float_bytes(self):
        consts = EVIDENCE["constants"]
        self.assertEqual(len(consts), 5)
        by_name = {c["name"]: c for c in consts}
        self.assertEqual(by_name["RateRollScale"]["va"], "0x146aa36e0")
        self.assertEqual(by_name["WeightedPickScale"]["va"], "0x146952cb4")
        self.assertEqual(by_name["FallbackSlotScale"]["va"], "0x146952cb8")
        self.assertEqual(by_name["OneFloat"]["va"], "0x146926338")
        self.assertEqual(by_name["HundredFloat"]["va"], "0x1469263f0")
        for c in consts:
            raw = bytes.fromhex(c["bytes"])
            self.assertEqual(len(raw), 4, c["name"])
            val = struct.unpack("<f", raw)[0]
            self.assertAlmostEqual(val, c["value_f32"], places=12, msg=c["name"])
            # probe module must use the same values for the RNG scales
        self.assertEqual(struct.unpack("<f", bytes.fromhex(by_name["RateRollScale"]["bytes"]))[0], probe.RATE_SCALE)
        self.assertEqual(struct.unpack("<f", bytes.fromhex(by_name["WeightedPickScale"]["bytes"]))[0], probe.PICK_SCALE)
        self.assertEqual(struct.unpack("<f", bytes.fromhex(by_name["FallbackSlotScale"]["bytes"]))[0], probe.SLOT_SCALE)

    def test_string_literals(self):
        lits = EVIDENCE["string_literals"]
        self.assertEqual(len(lits), 4)
        self.assertEqual(lits[0]["va"], "0x14793bea8")
        self.assertEqual(lits[0]["text"], " FamSkill")
        for lit in lits[1:]:
            self.assertEqual(lit["encoding"], "utf-16le")
            self.assertEqual(len(bytes.fromhex(lit["first8_bytes_hex"])), 8)

    def test_rule_layouts_and_recovered_logic_shape(self):
        self.assertEqual(EVIDENCE["runtime_rule_layout"]["struct_size"], 32)
        self.assertEqual(EVIDENCE["cooked_rule_layout"]["BCS_DrinkTransformRule"]["stride"], "0x68")
        logic = EVIDENCE["recovered_logic"]
        for key in (
            "append_transform_rules",
            "setup_drink_deck",
            "deck_sort",
            "apply_drink_transform",
            "modifier_struct",
            "apply_drink_draw_modifier",
            "pool_builder",
            "weight_normalization",
            "rate_helper",
            "weighted_picker",
            "get_candidate",
            "init_drink_deck_option",
            "find_drawable_drink_by_id",
            "blessing_count_map",
            "unlock_path",
        ):
            self.assertIn(key, logic)
        self.assertEqual(logic["apply_drink_transform"]["va"], "0x144deb6c0")
        self.assertIn("none", logic["apply_drink_transform"]["chaining"])
        self.assertEqual(
            logic["setup_drink_deck"]["rule_order"],
            [
                "MS+0x3b0 modifier rules (fromModifier=1)",
                "Rule+0x198 base rules (fromModifier=0)",
            ],
        )
        self.assertEqual(logic["setup_drink_deck"]["fallback"]["slots"], 3)
        self.assertEqual(len(logic["setup_drink_deck"]["fallback"]["slot_roll_site"]), 3)
        self.assertEqual(len(logic["setup_drink_deck"]["fallback"]["candidate_call_site"]), 3)
        self.assertEqual(logic["modifier_struct"]["location"], "MS+0x3a8, size 0x40")

    def test_blockers_and_verification_pointers(self):
        blockers = {b["id"]: b for b in EVIDENCE["blockers"]}
        self.assertEqual(set(blockers), {"U03-B1", "U03-B2"})
        self.assertEqual(blockers["U03-B1"]["status"], "unresolved")
        self.assertIn("0030", blockers["U03-B1"]["question"])
        self.assertIn("0040", blockers["U03-B1"]["question"])
        self.assertEqual(blockers["U03-B2"]["status"], "observed-guard; context semantics not named")
        ver = EVIDENCE["verification"]
        self.assertEqual(ver["probe_check"], "python tools/gameplay/p15_agent45_u03_probe.py --check")
        self.assertEqual(ver["unit_tests"], "python tests/gameplay/test_p15_agent45_u03.py -v")
        self.assertIn("--exe", ver["exe_signatures"])

    def test_corrections_list_retains_u03_and_u14_findings(self):
        joined = "\n".join(EVIDENCE["corrections_to_shared_artifacts"])
        self.assertIn("modifier-first then base", joined)
        self.assertIn("no chaining", joined)
        self.assertIn("Rate <=0 is explicitly skipped", joined)
        self.assertIn("THREE (3) unrolled", joined)
        self.assertIn("not four", joined)
        self.assertIn("0x144de6440", joined)


class RateAndWeightModelTests(unittest.TestCase):
    def test_f32_helper(self):
        self.assertEqual(probe.f32(1.0), 1.0)
        self.assertEqual(probe.f32(0.1), struct.unpack("<f", struct.pack("<f", 0.1))[0])
        self.assertNotEqual(probe.f32(0.1), 0.1)

    def test_rate_roll_samples_and_clamp(self):
        tr = EVIDENCE["reference_traces"]["T1_rate_roll"]
        self.assertEqual(tr["samples"], {"0": 0, "1": 0, "327": 0, "328": 1,
                                         "16384": 50, "32766": 99, "32767": 99})
        self.assertEqual(probe.rate_roll_value(0), 0)
        self.assertEqual(probe.rate_roll_value(327), 0)
        self.assertEqual(probe.rate_roll_value(328), 1)
        self.assertEqual(probe.rate_roll_value(9830), 29)
        self.assertEqual(probe.rate_roll_value(9831), 30)
        self.assertEqual(probe.rate_roll_value(16384), 50)
        self.assertEqual(probe.rate_roll_value(32767), 99)
        # high bits are masked with & 0x7fff
        self.assertEqual(probe.rate_roll_value(0x1_8000), 0)
        self.assertEqual(probe.rate_roll_value(-1), 99)

    def test_rate_roll_success_table(self):
        self.assertFalse(probe.rate_roll_succeeds(0, 0))
        self.assertFalse(probe.rate_roll_succeeds(32767, 0))
        self.assertFalse(probe.rate_roll_succeeds(0, -5))
        self.assertTrue(probe.rate_roll_succeeds(0, 1))
        self.assertTrue(probe.rate_roll_succeeds(327, 1))
        self.assertFalse(probe.rate_roll_succeeds(328, 1))
        self.assertFalse(probe.rate_roll_succeeds(32767, 1))
        self.assertTrue(probe.rate_roll_succeeds(9830, 30))
        self.assertFalse(probe.rate_roll_succeeds(9831, 30))
        # Rate >= 100 always wins because the roll is clamped to <= 99
        for n in (0, 1, 16384, 32767):
            self.assertTrue(probe.rate_roll_succeeds(n, 100))
        self.assertEqual(sum(probe.rate_roll_succeeds(n, 30) for n in range(32768)), 9831)
        self.assertEqual(sum(probe.rate_roll_succeeds(n, 100) for n in range(32768)), 32768)

    def test_fallback_slot_50_50(self):
        self.assertTrue(probe.fallback_slot_is_strong(0))
        self.assertTrue(probe.fallback_slot_is_strong(16383))
        self.assertFalse(probe.fallback_slot_is_strong(16384))
        self.assertFalse(probe.fallback_slot_is_strong(32767))
        self.assertEqual(sum(probe.fallback_slot_is_strong(n) for n in range(32768)), 16384)

    def test_compute_base_threshold_rate(self):
        self.assertEqual(probe.compute_base_threshold_rate(0, 10.0, 60.0), 100.0)
        self.assertEqual(probe.compute_base_threshold_rate(1, 10.0, 60.0), 90.0)
        self.assertEqual(probe.compute_base_threshold_rate(4, 10.0, 60.0), 60.0)
        self.assertEqual(probe.compute_base_threshold_rate(10, 10.0, 60.0), 60.0)
        self.assertEqual(probe.compute_base_threshold_rate(10, 10.0, 0.0), 0.0)
        self.assertEqual(probe.compute_base_threshold_rate(12, 10.0, 0.0), 0.0)
        self.assertEqual(probe.compute_base_threshold_rate(1, 10.0, 200.0), 100.0)
        self.assertEqual(probe.compute_base_threshold_rate(3, 25.0, 10.0), 25.0)

    def test_normalize_pool_weights_cases(self):
        tr = EVIDENCE["reference_traces"]["T6_weights_and_min_rate"]
        self.assertEqual(probe.normalize_pool_weights(True, 60.0, [50.0]), tr["case_base60_one_special50"])
        self.assertEqual(probe.normalize_pool_weights(True, 60.0, [50.0, 50.0, 50.0]),
                         tr["case_base60_three_special50"])
        self.assertEqual(probe.normalize_pool_weights(False, 0.0, [50.0, 50.0, 50.0]),
                         tr["case_no_normal_three_special"])
        self.assertEqual(probe.normalize_pool_weights(True, 60.0, [0.0, 0.0]),
                         tr["case_zero_specials_with_base"])
        self.assertEqual(probe.normalize_pool_weights(True, 0.0, [0.0, 0.0]),
                         tr["case_zero_base_and_zero_specials_with_base"])
        self.assertEqual(probe.normalize_pool_weights(False, 0.0, [0.0, 0.0, 0.0]),
                         tr["case_all_zero_no_base"])

    def test_normalize_pool_weights_details(self):
        n = probe.normalize_pool_weights(True, 60.0, [50.0])
        self.assertEqual(n["mode"], "normalized")
        self.assertAlmostEqual(n["threshold"], 54.54545211791992, places=12)
        self.assertAlmostEqual(n["weights"][0], 45.45454406738281, places=12)
        self.assertAlmostEqual(sum(n["weights"]) + n["threshold"], 100.0, places=4)
        zero_specials = probe.normalize_pool_weights(True, 60.0, [0.0, 0.0])
        self.assertEqual(zero_specials["mode"], "normalized")
        self.assertEqual(zero_specials["threshold"], 100.00000762939453)
        self.assertEqual(zero_specials["weights"], [0.0, 0.0])
        base_only = probe.normalize_pool_weights(True, 0.0, [0.0, 0.0])
        self.assertEqual(base_only, {"threshold": 100.0, "weights": [0.0, 0.0], "mode": "base_only"})
        uniform = probe.normalize_pool_weights(False, 0.0, [0.0, 0.0, 0.0])
        self.assertEqual(uniform["mode"], "uniform_no_base")
        self.assertEqual(uniform["threshold"], 0.0)
        self.assertEqual(uniform["weights"], [33.33333206176758] * 3)
        self.assertEqual(probe.normalize_pool_weights(False, 0.0, []),
                         {"threshold": 0.0, "weights": [], "mode": "empty"})
        # negative inputs are clamped to zero mass before normalization
        neg = probe.normalize_pool_weights(False, 0.0, [-5.0, 10.0])
        self.assertEqual(neg["weights"], [0.0, 100.0])
        self.assertEqual(neg["threshold"], 0.0)

    def test_weighted_pick_trace(self):
        wp = EVIDENCE["reference_traces"]["T8_get_candidate_branches"]["weighted_pick_two_specials"]
        self.assertEqual(wp["rand0"], {"index": 0, "path": "weighted", "threshold_value": 0.0})
        self.assertEqual(wp["rand19660"]["index"], 0)
        self.assertEqual(wp["rand19660"]["path"], "weighted")
        self.assertEqual(wp["rand26214"]["index"], 1)
        self.assertEqual(wp["rand26214"]["path"], "weighted")
        self.assertEqual(wp["rand32767"]["index"], 1)
        self.assertEqual(wp["rand32767"]["path"], "weighted_last_positive")
        self.assertEqual(probe.weighted_pick([60.0, 40.0], 0),
                         {"index": 0, "path": "weighted", "threshold_value": 0.0})
        self.assertEqual(probe.weighted_pick([60.0, 40.0], 32767)["index"], 1)
        self.assertEqual(probe.weighted_pick([60.0, 40.0], 32767)["path"], "weighted_last_positive")
        # zero/negative mass and empty inputs
        zero = probe.weighted_pick([0.0, 0.0], 100)
        self.assertEqual(zero, {"index": 0, "path": "uniform_fallback"})
        self.assertEqual(probe.weighted_pick([0.0, 0.0], 20000), {"index": 1, "path": "uniform_fallback"})
        self.assertEqual(probe.weighted_pick([-1.0, -2.0], 32767), {"index": 1, "path": "uniform_fallback"})
        self.assertEqual(probe.weighted_pick([], 0), {"index": None, "path": "empty"})
        # zero-weight entries are skipped during weighted iteration
        pick = probe.weighted_pick([0.0, 100.0], 0)
        self.assertEqual(pick["index"], 1)
        self.assertEqual(pick["path"], "weighted")

    def test_inferno_seven_trace(self):
        inf = EVIDENCE["reference_traces"]["T6_weights_and_min_rate"]["inferno_seven"]
        self.assertIs(inf["ignore_base_min_rate"], True)
        self.assertEqual(inf["special_multiplier"], 2.0)
        self.assertEqual(inf["rate_helper_n10"], 0.0)
        self.assertEqual(inf["weights_10_specials_50x2"], [100.0] * 10)
        self.assertEqual(inf["normalized_with_base"]["threshold"], 0.0)
        self.assertEqual(inf["normalized_with_base"]["weights"], [10.0] * 10)


class TransformModelTests(unittest.TestCase):
    def _ms(self, **kw):
        ms = {
            "buckets": {1: [_drink(20, 5)], 0: [_drink(10, 1)]},
            "temporarily_drawable": [],
            "allowed_alcohols": [],
            "blocked_ids": [],
        }
        ms.update(kw)
        return ms

    def test_null_and_empty_rules(self):
        source = _drink(10, 1)
        self.assertIsNone(probe.apply_transform_model(self._ms(), None, 0, [], 0))
        # empty rule array returns the source drink itself (assembly step 0)
        self.assertIs(probe.apply_transform_model(self._ms(), source, 0, [], 0), source)

    def test_target_id_matches_source_and_minus_one_skipped(self):
        source = _drink(20, 5)
        ms = self._ms()
        rules = [
            _rule(source_id=20, target_id=-1),
            _rule(source_id=20, target_id=20),
            _rule(source_id=20, target_id=40, target_base_alcohol=9),
        ]
        got = probe.apply_transform_model(ms, source, 1, rules, 0)
        self.assertEqual(got, {"target_id": 40, "returned": "target", "rule_index": 2})

    def test_blocked_target_skipped(self):
        source = _drink(10, 1)
        rules = [_rule(source_id=10, target_id=40, target_base_alcohol=9)]
        got = probe.apply_transform_model(self._ms(blocked_ids=[40]), source, 0, rules, 0)
        self.assertEqual(got["returned"], "source")
        self.assertIsNone(got["rule_index"])

    def test_rate_zero_or_negative_skipped(self):
        source = _drink(10, 1)
        for rate in (0, -1, -100):
            rules = [_rule(source_id=10, target_id=40, target_base_alcohol=9, rate=rate)]
            got = probe.apply_transform_model(self._ms(), source, 0, rules, 0)
            self.assertEqual(got["target_id"], 10, rate)

    def test_first_match_no_chaining(self):
        # Rule 0 transforms 10->30 and succeeds; rule 1 would transform 30->40
        # from the target, proving the returned target is not re-fed.
        source = _drink(10, 1)
        rules = [
            _rule(source_id=10, target_id=30, target_base_alcohol=-3, rate=100),
            _rule(source_id=30, target_id=40, target_base_alcohol=9, rate=100),
        ]
        got = probe.apply_transform_model(self._ms(), source, 0, rules, 0)
        self.assertEqual(got, {"target_id": 30, "returned": "target", "rule_index": 0})

    def test_rates_roll_and_fallthrough(self):
        source = _drink(10, 5)
        rules = [
            _rule(source_type=1, source_alcohol_type=1, target_id=40,
                  target_base_alcohol=9, rate=20),
            _rule(source_type=0, source_id=10, target_id=40,
                  target_base_alcohol=9, rate=100),
        ]
        # rand 6554 is the first failing roll for rate 20
        self.assertFalse(probe.rate_roll_succeeds(6554, 20))
        fail = probe.apply_transform_model(self._ms(), source, 1, rules, 6554)
        self.assertEqual(fail, {"target_id": 40, "returned": "target", "rule_index": 1})
        win = probe.apply_transform_model(self._ms(), source, 1, rules, 6553)
        self.assertEqual(win, {"target_id": 40, "returned": "target", "rule_index": 0})
        always = probe.apply_transform_model(self._ms(), source, 1, rules, 32767)
        self.assertEqual(always["rule_index"], 1)

    def test_source_match_types(self):
        ms = self._ms()
        weak = _drink(10, 1)
        strong = _drink(20, 5)

        def rule_from(src_type, src_id=-1, src_alc=0):
            return _rule(source_type=src_type, source_id=src_id, source_alcohol_type=src_alc,
                         target_id=40, target_base_alcohol=9)

        # type 0: specific source id must match and not be -1
        self.assertEqual(probe.apply_transform_model(ms, weak, 0, [rule_from(0, -1)], 0)["returned"], "source")
        self.assertEqual(probe.apply_transform_model(ms, weak, 0, [rule_from(0, 20)], 0)["returned"], "source")
        self.assertEqual(probe.apply_transform_model(ms, weak, 0, [rule_from(0, 10)], 0)["target_id"], 40)
        # type 1: weak=0 matches alcohol<4, strong=1 matches alcohol>=4
        self.assertEqual(probe.apply_transform_model(ms, weak, 0, [rule_from(1, src_alc=0)], 0)["target_id"], 40)
        self.assertEqual(probe.apply_transform_model(ms, weak, 0, [rule_from(1, src_alc=1)], 0)["returned"], "source")
        self.assertEqual(probe.apply_transform_model(ms, strong, 1, [rule_from(1, src_alc=1)], 0)["target_id"], 40)
        self.assertEqual(probe.apply_transform_model(ms, strong, 1, [rule_from(1, src_alc=0)], 0)["returned"], "source")
        # type 2: Any always matches
        self.assertEqual(probe.apply_transform_model(ms, weak, 0, [rule_from(2)], 0)["target_id"], 40)
        self.assertEqual(probe.apply_transform_model(ms, strong, 1, [rule_from(2)], 0)["target_id"], 40)
        # unknown type never matches
        self.assertEqual(probe.apply_transform_model(ms, weak, 0, [rule_from(3)], 0)["returned"], "source")

    def test_unlock_gate_and_deck_bypass(self):
        source = _drink(10, 1)
        locked = _rule(source_id=10, target_id=30, target_base_alcohol=-3, require_unlocked=True)

        # require_unlocked=true, target not in deck and not in temp list: reject
        ms_locked = self._ms()
        self.assertEqual(probe.apply_transform_model(ms_locked, source, 0, [locked], 0)["returned"], "source")

        # target present+enabled in drawable deck buckets: 0x144df0630 bypasses unlock gate
        ms_deck = self._ms(buckets={1: [_drink(20, 5)], 0: [_drink(10, 1), _drink(30, -3)]})
        got = probe.apply_transform_model(ms_deck, source, 0, [locked], 0)
        self.assertEqual(got, {"target_id": 30, "returned": "target", "rule_index": 0})

        # target in TemporarilyDrawableDrinks map (MS+0x408): passes require_unlocked=true
        ms_temp = self._ms(temporarily_drawable=[_drink(30, -3)])
        got = probe.apply_transform_model(ms_temp, source, 0, [locked], 0)
        self.assertEqual(got, {"target_id": 30, "returned": "target", "rule_index": 0})

        # require_unlocked=false needs target ptr present and enabled
        unlocked = _rule(source_id=10, target_id=30, target_base_alcohol=-3, require_unlocked=False)
        self.assertEqual(probe.apply_transform_model(ms_locked, source, 0, [unlocked], 0)["target_id"], 30)
        missing = _rule(source_id=10, target_id=30, target_base_alcohol=-3,
                        require_unlocked=False, target_present=False)
        self.assertEqual(probe.apply_transform_model(ms_locked, source, 0, [missing], 0)["returned"], "source")
        disabled = _rule(source_id=10, target_id=30, target_base_alcohol=-3,
                         require_unlocked=False, target_enabled=False)
        self.assertEqual(probe.apply_transform_model(ms_locked, source, 0, [disabled], 0)["returned"], "source")

    def test_allowed_alcohols_blessed_target_gate(self):
        source = _drink(10, 1)
        rule = _rule(source_id=10, target_id=40, target_base_alcohol=5, rate=100)
        # 5 shifted by 1 blessing = 10, which must be in AllowedAlcohols
        ms_pass = self._ms(allowed_alcohols=[10], blessing_counts={40: 1})
        self.assertEqual(probe.apply_transform_model(ms_pass, source, 0, [rule], 0)["target_id"], 40)
        ms_fail_list = self._ms(allowed_alcohols=[5], blessing_counts={40: 1})
        self.assertEqual(probe.apply_transform_model(ms_fail_list, source, 0, [rule], 0)["returned"], "source")
        # no allowed list: blessed gate is skipped
        ms_no_allowed = self._ms(blessing_counts={40: 1})
        self.assertEqual(probe.apply_transform_model(ms_no_allowed, source, 0, [rule], 0)["target_id"], 40)
        # target ptr absent: blessed gate is skipped, but a non-deck target still
        # fails target resolution (rule+0x10 must be non-null/enabled)
        ms_no_ptr = self._ms(allowed_alcohols=[5], blessing_counts={40: 1})
        rule_no_ptr = _rule(source_id=10, target_id=40, target_base_alcohol=5,
                            rate=100, target_present=False)
        self.assertEqual(probe.apply_transform_model(ms_no_ptr, source, 0, [rule_no_ptr], 0)["returned"], "source")
        # ...whereas a target already in the drawable deck resolves via 0x144df0630
        ms_deck_no_ptr = self._ms(
            buckets={1: [_drink(20, 5)], 0: [_drink(10, 1), _drink(40, 5)]},
            allowed_alcohols=[5], blessing_counts={40: 1},
        )
        self.assertEqual(probe.apply_transform_model(ms_deck_no_ptr, source, 0, [rule_no_ptr], 0)["target_id"], 40)

    def test_source_type_alcohol_type_uses_strong_flag_without_allowed_list(self):
        ms = self._ms()
        weak_source = _drink(10, 1)
        strong_source = _drink(20, 5)
        rule_strong = _rule(source_type=1, source_alcohol_type=1, target_id=40, target_base_alcohol=9)
        rule_weak = _rule(source_type=1, source_alcohol_type=0, target_id=30, target_base_alcohol=-3)
        # AllowedAlcohols empty: type-1 compares rule+8 against strongFlag (r8b)
        self.assertEqual(probe.apply_transform_model(ms, weak_source, 1, [rule_strong], 0)["target_id"], 40)
        self.assertEqual(probe.apply_transform_model(ms, strong_source, 0, [rule_strong], 0)["returned"], "source")
        self.assertEqual(probe.apply_transform_model(ms, strong_source, 0, [rule_weak], 0)["target_id"], 30)
        # AllowedAlcohols non-empty: type-1 compares rule+8 against (source Alcohol >= 4)
        ms_allowed = self._ms(allowed_alcohols=[5, 9, -3])
        self.assertEqual(probe.apply_transform_model(ms_allowed, strong_source, 0, [rule_strong], 0)["target_id"], 40)
        self.assertEqual(probe.apply_transform_model(ms_allowed, weak_source, 1, [rule_weak], 0)["target_id"], 30)

    def test_clamp_shift_and_shift_int(self):
        ms = {"blessing_counts": {40: 20}}
        self.assertEqual(probe.clamp_shift(40, ms, 0), 16)  # min(16, 20)
        self.assertEqual(probe.clamp_shift(40, ms, 4), 12)
        self.assertEqual(probe.clamp_shift(40, {"blessing_counts": {}}, 2), 0)
        self.assertEqual(probe.f32_shift_int(5, 0), 5)
        self.assertEqual(probe.f32_shift_int(5, 2), 20)
        self.assertEqual(probe.f32_shift_int(-3, 1), -6)
        self.assertEqual(probe.f32_shift_int(80, 2), 99)  # clamp [-99,99]
        self.assertEqual(probe.f32_shift_int(-80, 2), -99)
        # 32-bit wrap then clamp: 0x40000000 * 2 -> 0x80000000 -> -2147483648 -> -99
        self.assertEqual(probe.f32_shift_int(0x40000000, 1), -99)

    def test_t3_and_t4_traces_present(self):
        tr = EVIDENCE["reference_traces"]
        t3 = tr["T3_setup_order_and_first_match"]
        self.assertEqual(t3["armageddon_plus_base_weak_0010"],
                         {"target_id": 30, "returned": "target", "rule_index": 1})
        self.assertEqual(t3["armageddon_plus_base_strong_0020"],
                         {"target_id": 40, "returned": "target", "rule_index": 0})
        self.assertEqual(t3["base_only_weak_0010_0030_locked"],
                         {"target_id": 10, "returned": "source", "rule_index": None})
        self.assertEqual(t3["base_only_weak_0010_0030_unlocked_in_deck"],
                         {"target_id": 30, "returned": "target", "rule_index": 0})
        t4 = tr["T4_hellspiritus_continue_on_failed_roll"]
        self.assertEqual(t4["first_failing_rand_for_rate_20"], 6554)
        self.assertEqual(t4["strong_0010_with_rand_fail_rule1"],
                         {"target_id": 40, "returned": "target", "rule_index": 1})
        self.assertEqual(t4["strong_0010_with_rand_pass_rule1"],
                         {"target_id": 40, "returned": "target", "rule_index": 0})


class PoolModelTests(unittest.TestCase):
    def _ms(self, **kw):
        ms = {
            "buckets": {
                1: [_drink(20, 5), _drink(40, 9, draw_only_by_transform=True), _drink(80, 5, is_special=True)],
                0: [_drink(10, 1), _drink(30, -3, draw_only_by_transform=True), _drink(70, 1, is_special=True)],
            },
            "temporarily_drawable": [],
            "allowed_alcohols": [],
            "blocked_ids": [],
            "ignore_base_min_rate": False,
            "special_rate_multiplier": 1.0,
            "rule": {},
        }
        ms.update(kw)
        return ms

    def test_bucket_selection_without_allowed_alcohols(self):
        strong = probe.build_pool_model(self._ms(), 1)
        self.assertEqual(strong["normal"], [20])
        self.assertEqual(strong["special"], [80])
        self.assertEqual(strong["transform_only"], [40])
        weak = probe.build_pool_model(self._ms(), 0)
        self.assertEqual(weak["normal"], [10])
        self.assertEqual(weak["special"], [70])
        self.assertEqual(weak["transform_only"], [30])

    def test_disabled_and_missing_candidates_ignored(self):
        ms = self._ms(
            buckets={1: [_drink(20, 5, enabled=False), _drink(21, 5)], 0: []},
            allowed_alcohols=[],
        )
        pool = probe.build_pool_model(ms, 1)
        self.assertEqual(pool["normal"], [21])
        self.assertEqual(pool["special"], [])

    def test_special_dedupe_by_id(self):
        ms = self._ms(
            buckets={1: [_drink(80, 5, is_special=True), _drink(80, 5, is_special=True)], 0: []},
            allowed_alcohols=[],
        )
        pool = probe.build_pool_model(ms, 1)
        self.assertEqual(pool["special"], [80])
        self.assertEqual(len(pool["special"]), 1)

    def test_allowed_alcohols_and_temp_drawable_trace(self):
        tr = EVIDENCE["reference_traces"]["T5_allowed_alcohols_and_temporarily_drawable"]
        pool = tr["pool_strong"]
        self.assertEqual(pool["normal"], [20, 40])
        self.assertEqual(pool["special"], [80])
        self.assertEqual(pool["transform_only"], [])
        self.assertEqual(pool["min_rate"], 60.0)
        self.assertEqual(pool["base_rate"], 90.0)
        self.assertEqual(pool["special_weights"], [50.0])
        self.assertEqual(pool["threshold"], 64.28571319580078)
        self.assertEqual(pool["normalized_special_weights"], [35.71428680419922])
        self.assertEqual(pool["normalize_mode"], "normalized")

    def test_temporarily_drawable_pass(self):
        ms = self._ms(
            buckets={1: [_drink(20, 5)], 0: [_drink(10, 1)]},
            temporarily_drawable=[_drink(40, 9), _drink(30, -3), _drink(21, 5)],
            blocked_ids=[21],
            allowed_alcohols=[],
        )
        pool = probe.build_pool_model(ms, 1)
        # 40 matches strong flag and is appended to normal (was not in transform_only here)
        self.assertEqual(pool["normal"], [20, 40])
        # 30 (weak) filtered out for strong_flag=1; 21 blocked
        self.assertEqual(pool["special"], [])
        # temp drawable that is not findable (no matching bucket/temp enabled) is dropped;
        # here enabled temp entries are always findable by the fallback temp scan.
        ms2 = self._ms(
            buckets={1: [], 0: []},
            temporarily_drawable=[_drink(40, 9), _drink(41, 5, is_special=True)],
            allowed_alcohols=[],
        )
        pool2 = probe.build_pool_model(ms2, 1)
        self.assertEqual(pool2["normal"], [40])
        self.assertEqual(pool2["special"], [41])
        # temp drawable already present in normal is not duplicated
        ms3 = self._ms(
            buckets={1: [_drink(40, 9)], 0: []},
            temporarily_drawable=[_drink(40, 9)],
            allowed_alcohols=[],
        )
        self.assertEqual(probe.build_pool_model(ms3, 1)["normal"], [40])

    def test_transform_only_removed_when_admitted_from_temp(self):
        # SuddenDeath setup: transform-only 40 becomes normal via TemporarilyDrawableDrinks
        ms = self._ms(allowed_alcohols=[5, 9], temporarily_drawable=[_drink(40, 9, draw_only_by_transform=True)])
        pool = probe.build_pool_model(ms, 1)
        self.assertEqual(pool["normal"], [20, 40])
        self.assertEqual(pool["special"], [80])
        self.assertEqual(pool["transform_only"], [])
        # Without allowed list, a weak temp under strong_flag=1 is filtered out
        ms_strong = self._ms(allowed_alcohols=[], temporarily_drawable=[_drink(30, -3, draw_only_by_transform=True)])
        pool_strong = probe.build_pool_model(ms_strong, 1)
        self.assertEqual(pool_strong["transform_only"], [40])
        self.assertEqual(pool_strong["normal"], [20])
        # ... while strong_flag=0 admits the weak temp 30 and removes it from transform_only
        ms_weak = self._ms(allowed_alcohols=[], temporarily_drawable=[_drink(30, -3, draw_only_by_transform=True)])
        pool_weak = probe.build_pool_model(ms_weak, 0)
        self.assertEqual(pool_weak["normal"], [10, 30])
        self.assertEqual(pool_weak["transform_only"], [])

    def test_default_rate_constants_and_min_rate_override(self):
        pool = probe.build_pool_model(self._ms(), 1)
        self.assertEqual(pool["min_rate"], 60.0)
        self.assertEqual(pool["base_rate"], 90.0)  # 100 - 1 special * 10
        self.assertEqual(pool["special_weights"], [50.0])
        custom = probe.build_pool_model(
            self._ms(rule={"base_min_rate": 25.0, "special_rate_per_kind": 20.0,
                           "strong_special_weight": 30.0, "weak_special_weight": 40.0}),
            1,
        )
        self.assertEqual(custom["min_rate"], 25.0)
        self.assertEqual(custom["base_rate"], 80.0)
        self.assertEqual(custom["special_weights"], [30.0])
        ignored = probe.build_pool_model(self._ms(ignore_base_min_rate=True), 1)
        self.assertEqual(ignored["min_rate"], 0.0)

    def test_special_weight_multiplier_and_strong_weak_weights(self):
        ms = self._ms(
            buckets={
                1: [_drink(20, 5), _drink(90, 5, is_special=True)],
                0: [_drink(10, 1), _drink(80, 1, is_special=True)],
            },
            allowed_alcohols=[1, 5],
            special_rate_multiplier=2.0,
            rule={"strong_special_weight": 30.0, "weak_special_weight": 40.0},
        )
        pool = probe.build_pool_model(ms, 1)
        self.assertEqual(pool["special"], [80, 90])
        self.assertEqual(pool["special_weights"], [80.0, 60.0])

    def test_no_normal_pool_uniform_specials(self):
        ms = self._ms(
            buckets={1: [], 0: []},
            temporarily_drawable=[_drink(80, 5, is_special=True), _drink(90, 9, is_special=True)],
            allowed_alcohols=[5, 9],
        )
        pool = probe.build_pool_model(ms, 1)
        self.assertEqual(pool["normal"], [])
        self.assertEqual(pool["special"], [80, 90])
        self.assertEqual(pool["base_rate"], 0.0)
        self.assertEqual(pool["threshold"], 0.0)
        self.assertEqual(pool["normalize_mode"], "normalized")
        self.assertEqual(pool["normalized_special_weights"], [50.0, 50.0])

    def test_t6_trace_artifact_matches(self):
        tr = EVIDENCE["reference_traces"]["T6_weights_and_min_rate"]
        self.assertEqual(tr["case_base60_one_special50"],
                         probe.normalize_pool_weights(True, 60.0, [50.0]))
        self.assertEqual(tr["case_base60_three_special50"],
                         probe.normalize_pool_weights(True, 60.0, [50.0, 50.0, 50.0]))
        self.assertEqual(tr["case_no_normal_three_special"],
                         probe.normalize_pool_weights(False, 0.0, [50.0, 50.0, 50.0]))
        self.assertEqual(tr["case_all_zero_no_base"],
                         probe.normalize_pool_weights(False, 0.0, [0.0, 0.0, 0.0]))


class DeckSortTests(unittest.TestCase):
    def test_sort_comparator(self):
        deck = [(10, 1), (20, 5), (30, -3), (40, 9), (50, 1), (120, 1)]
        self.assertEqual(probe.sort_deck_model(deck), [30, 120, 50, 10, 20, 40])
        self.assertEqual(EVIDENCE["reference_traces"]["T9_deck_sort"]["sorted_ids"],
                         [30, 120, 50, 10, 20, 40])
        self.assertEqual(probe.sort_deck_model([]), [])
        self.assertEqual(probe.sort_deck_model([(1, 2), (2, 2)]), [2, 1])
        self.assertEqual(probe.sort_deck_model([(5, -1), (9, -1), (7, 0)]), [9, 5, 7])


class CookedDataCrosscheckTests(unittest.TestCase):
    def test_derived_data_matches_artifact(self):
        self.assertEqual(probe.derive_data_crosschecks(), EVIDENCE["data_crosschecks"])

    def test_main_game_rule_cooked_values(self):
        assets = _load(EXTRACTED_DATA / "main_game_rule.json")["assets"]
        rule = next(a for a in assets if a.get("name") == "DA_MainGameRule")["properties"]
        mgr = EVIDENCE["data_crosschecks"]["main_game_rule"]
        self.assertEqual([x["asset"].rsplit("/", 1)[-1] for x in rule["InitialUnlockedDrinks"]],
                         ["DA_Drink_0010", "DA_Drink_0020"])
        self.assertEqual(mgr["InitialUnlockedDrinks"], ["DA_Drink_0010", "DA_Drink_0020"])
        rules = mgr["DrinkTransformRules"]
        self.assertEqual(len(rules), 2)
        self.assertEqual(rules[0]["TargetDrink"], "DA_Drink_0030")
        self.assertEqual(rules[0]["Rate"], 30)
        self.assertIs(rules[0]["bRequireTargetUnlocked"], True)
        self.assertEqual(rules[1]["TargetDrink"], "DA_Drink_0040")
        self.assertEqual(rules[1]["Rate"], 100)
        self.assertIs(rules[1]["bRequireTargetUnlocked"], True)
        for r in rules:
            self.assertEqual(r["SourceDrink"], "DA_Drink_0010")
            self.assertEqual(r["SourceType"], "EBCS_DrinkTransformSourceType::SpecificDrink")
        patterns = mgr["DrinkDeckPatterns"]
        self.assertEqual(len(patterns), 4)
        self.assertEqual(sum(p["Weight"] for p in patterns), 100)
        self.assertEqual([(p["StrongDrinkCount"], p["WeakDrinkCount"], p["Weight"]) for p in patterns],
                         [(1, 2, 45), (2, 1, 45), (0, 3, 5), (3, 0, 5)])
        # serialized_fields_present documents that the four native-only rate
        # constants are not in the extracted property list
        self.assertEqual(mgr["serialized_fields_present"], [])

    def test_drinks_table_crosscheck(self):
        drinks = EVIDENCE["data_crosschecks"]["drinks"]
        self.assertEqual(len(drinks), 12)
        self.assertEqual(sorted(int(k) for k in drinks), [10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120])
        for did, expected in {
            "10": (1, False, False, False),
            "20": (5, False, False, False),
            "30": (-3, True, False, True),
            "40": (9, True, False, False),
            "50": (1, False, True, False),
            "80": (5, False, True, False),
            "120": (1, True, True, False),
        }.items():
            d = drinks[did]
            self.assertEqual(d["Alcohol"], expected[0], did)
            self.assertEqual(d["bDrawOnlyByTransform"], expected[1], did)
            self.assertEqual(d["bIsSpecial"], expected[2], did)
            self.assertEqual(d["bIgnorePerGlassAlcoholEffects"], expected[3], did)
        self.assertIs(drinks["120"]["bAlcoholFollowsBartender"], True)
        self.assertIs(drinks["120"]["bDrawOnlyByTransform"], True)
        # every extracted drink is represented
        raw = _load(EXTRACTED_DATA / "drinks.json")["assets"]
        self.assertEqual(len(raw), 12)
        for asset in raw:
            p = asset["properties"]
            self.assertIn(str(p["DrinkID"]), drinks)
            self.assertEqual(drinks[str(p["DrinkID"])]["asset"], asset["name"])

    def test_fam_modifier_cdos(self):
        fm = EVIDENCE["data_crosschecks"]["fam_modifier_cdos"]
        self.assertEqual(set(fm), {
            "GA_FamSkillEffect_Astakila", "GA_FamSkillEffect_Armageddon",
            "GA_FamSkillEffect_Chaser", "GA_FamSkillEffect_HellSpiritus",
            "GA_FamSkillEffect_InfernoSeven", "GA_FamSkillEffect_SuddenDeath",
        })
        self.assertEqual(fm["GA_FamSkillEffect_Astakila"]["AdditionalTransformRules"]["count"], 1)
        ast = fm["GA_FamSkillEffect_Astakila"]["AdditionalTransformRules"]["items"][0]
        self.assertEqual(ast["TargetDrink"], "DA_Drink_0120.DA_Drink_0120")
        self.assertEqual(ast["SourceDrink"], "DA_Drink_0020.DA_Drink_0020")
        self.assertIs(ast["bRequireTargetUnlocked"], False)
        arm = fm["GA_FamSkillEffect_Armageddon"]["AdditionalTransformRules"]
        self.assertEqual(arm["count"], 2)
        self.assertEqual([i["TargetDrink"] for i in arm["items"]],
                         ["DA_Drink_0040.DA_Drink_0040", "DA_Drink_0030.DA_Drink_0030"])
        chaser = fm["GA_FamSkillEffect_Chaser"]
        self.assertEqual(chaser["TemporarilyDrawableDrinks"]["items"], ["DA_Drink_0030.DA_Drink_0030"])
        self.assertEqual(chaser["AdditionalTransformRules"]["items"][0]["Rate"], 30)
        hell = fm["GA_FamSkillEffect_HellSpiritus"]["AdditionalTransformRules"]
        self.assertEqual([i["Rate"] for i in hell["items"]], [20, 100])
        self.assertEqual(fm["GA_FamSkillEffect_InfernoSeven"]["SpecialDrinkRateMultiplier"], 2.0)
        self.assertIs(fm["GA_FamSkillEffect_InfernoSeven"]["bIgnoreBaseDrinkMinRate"], True)
        self.assertEqual(fm["GA_FamSkillEffect_SuddenDeath"]["AllowedAlcohols"]["items"], [5, 9])
        self.assertEqual(fm["GA_FamSkillEffect_SuddenDeath"]["TemporarilyDrawableDrinks"]["items"],
                         ["DA_Drink_0040.DA_Drink_0040"])

    def test_unlock_lists_no_0030_or_0040(self):
        ul = EVIDENCE["data_crosschecks"]["unlock_lists"]
        self.assertEqual(ul["search_mode_json_list_count"], 8)
        self.assertEqual(ul["search_mode_json_targets"],
                         ["DA_Drink_0050", "DA_Drink_0060", "DA_Drink_0070", "DA_Drink_0080",
                          "DA_Drink_0090", "DA_Drink_0100", "DA_Drink_0110", "DA_Drink_0120"])
        self.assertNotIn("DA_Drink_0030", ul["search_mode_json_targets"])
        self.assertNotIn("DA_Drink_0040", ul["search_mode_json_targets"])
        self.assertEqual(ul["key_item_unlock_props"],
                         {"DA_KeyItem_GoddessFragment.UnlockDrinksOnFirstGrant": ["DA_Drink_0120"]})
        self.assertEqual(ul["fam_skill_unlock_props"], {})
        self.assertIs(ul["targets_0030_or_0040_found"], False)
        t10 = EVIDENCE["reference_traces"]["T10_unlock_audit"]
        self.assertIs(t10["targets_0030_or_0040_found"], False)
        self.assertEqual(t10["cooked_unlock_list_count"], 8)
        self.assertEqual(t10["initial_unlocked"], ["DA_Drink_0010", "DA_Drink_0020"])
        self.assertIn("UNRESOLVED on fresh save", t10["permanent_unlock_of_0030_0040"])

    def test_search_mode_extracted_file_has_expected_unlock_blocks(self):
        # independent read: the regex result in the probe corresponds to 7
        # UnlockDrinks + 1 UnlockDrinksOnFirstGrant blocks in search_mode.json
        text = (REPO_ROOT / "analysis" / "gameplay" / "search_mode.json").read_text(encoding="utf-8")
        self.assertEqual(text.count('"UnlockDrinks": ['), 7)
        self.assertEqual(text.count('"UnlockDrinksOnFirstGrant": ['), 1)
        self.assertNotIn('"UnlockDrinks": [\n          "DA_Drink_0030', text)
        self.assertNotIn('"UnlockDrinks": [\n          "DA_Drink_0040', text)


class ArtifactDriftAndCliTests(unittest.TestCase):
    def test_committed_artifact_equals_regenerated_text(self):
        self.assertEqual(probe.dumps_json(ARTIFACT), EVIDENCE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(EVIDENCE, ARTIFACT)

    def test_artifact_is_deterministic_across_builds(self):
        again = probe.build_artifact()
        self.assertEqual(probe.dumps_json(again), probe.dumps_json(ARTIFACT))
        self.assertEqual(again, ARTIFACT)

    def test_artifact_json_trailing_newline_and_sorted_false(self):
        raw = EVIDENCE_PATH.read_text(encoding="utf-8")
        self.assertTrue(raw.endswith("\n"))
        self.assertFalse(raw.endswith("\n\n"))
        # sorted_keys=False keeps the readable logical order (schema first)
        self.assertTrue(raw.startswith('{\n "schema": "dgps4.rev.p15_agent45_u03/1",'))

    def test_offline_inputs_accept_committed_artifact(self):
        probe.check_offline_inputs(copy.deepcopy(EVIDENCE))
        broken = copy.deepcopy(EVIDENCE)
        broken["data_crosschecks"]["main_game_rule"]["InitialUnlockedDrinks"] = ["DA_Drink_0030"]
        with self.assertRaises(AssertionError):
            probe.check_offline_inputs(broken)

    def test_cli_check_passes(self):
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = probe.main(["--check"])
        self.assertEqual(rc, 0)
        out = buf.getvalue()
        self.assertIn("p15 agent-45 U03 probe OK: functions=27 constants=5", out)
        self.assertIn("traces=9", out)

    def test_cli_detects_tampered_artifact(self):
        import io
        from contextlib import redirect_stdout
        original = probe.OUT_PATH
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td) / "artifact.json"
            text = probe.dumps_json(ARTIFACT)
            tmp.write_text(text.replace('"agent": 45', '"agent": 46', 1), encoding="utf-8")
            probe.OUT_PATH = tmp
            try:
                with self.assertRaises(RuntimeError) as ctx:
                    with redirect_stdout(io.StringIO()):
                        probe.main(["--check"])
                self.assertIn("artifact is stale", str(ctx.exception))
            finally:
                probe.OUT_PATH = original

    def test_cli_write_to_temp_output(self):
        import io
        from contextlib import redirect_stdout
        original = probe.OUT_PATH
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td) / "written.json"
            probe.OUT_PATH = tmp
            try:
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = probe.main(["--write"])
                self.assertEqual(rc, 0)
                self.assertTrue(tmp.exists())
                self.assertIn("wrote ", buf.getvalue())
                self.assertEqual(tmp.read_text(encoding="utf-8"), probe.dumps_json(ARTIFACT))
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(probe.main(["--check"]), 0)
            finally:
                probe.OUT_PATH = original

    def test_check_exe_rejects_wrong_file(self):
        with tempfile.TemporaryDirectory() as td:
            fake = Path(td) / "fake.exe"
            fake.write_bytes(b"MZ" + b"\0" * 100)
            with self.assertRaises(RuntimeError) as ctx:
                probe.check_exe(fake)
            self.assertIn("exe size mismatch", str(ctx.exception))
            with self.assertRaises(OSError):
                probe.check_exe(Path(td) / "missing.exe")

    def test_pe_va_to_offset_synthetic(self):
        # minimal PE32+ header with one mapped section: vaddr 0x1000, raw 0x400
        data = bytearray(0x1800)
        data[0:2] = b"MZ"
        struct.pack_into("<I", data, 0x3C, 0x80)
        data[0x80:0x84] = b"PE\0\0"
        struct.pack_into("<H", data, 0x80 + 6, 1)      # NumberOfSections
        struct.pack_into("<H", data, 0x80 + 20, 0xF0)  # SizeOfOptionalHeader
        opt = 0x80 + 24
        struct.pack_into("<H", data, opt, 0x20B)       # PE32+
        struct.pack_into("<Q", data, opt + 24, 0x140000000)
        sec = opt + 0xF0
        struct.pack_into("<IIII", data, sec + 8, 0x1000, 0x1000, 0x1000, 0x400)
        raw = bytes(data)
        self.assertEqual(probe.pe_va_to_offset(raw, 0x140000000, 0x140001234), 0x400 + 0x234)
        self.assertEqual(probe.pe_va_to_offset(raw, 0x140000000, 0x140001000), 0x400)
        with self.assertRaises(RuntimeError):
            probe.pe_va_to_offset(raw, 0x150000000, 0x140001000)
        with self.assertRaises(RuntimeError):
            probe.pe_va_to_offset(raw, 0x140000000, 0x140009000)
        with self.assertRaises(RuntimeError):
            probe.pe_va_to_offset(raw[:0x20], 0x140000000, 0x140001000)

    def test_summary_mentions_key_recoveries(self):
        summary = EVIDENCE["summary"]
        for token in ("first-match", "no chaining", "unlock gate", "3-slot 50/50 fallback",
                      "TemporarilyDrawableDrinks", "AllowedAlcohols", "U03-B1"):
            self.assertIn(token, summary)


if __name__ == "__main__":
    unittest.main(verbosity=2)
