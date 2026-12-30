#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for the p15 helper agent-46 slice: residual unit U24
(BCS_FamSkillAbility_LockRandomTrickType).

Run from the repository root:

  python tests/gameplay/test_p15_agent46_u24.py -v
  python -m unittest discover -s tests/gameplay -p "test_p15_agent46_u24.py" -v

Offline and deterministic: reads only committed analysis JSON/scripts and the
helper probe tool tools/gameplay/p15_agent46_u24_probe.py.  An optional
``--exe`` style check against the original shipping executable runs only when
the file is present locally (env DGPS4_ORIGINAL_EXE or the agent-46 cache
path); otherwise that test is skipped and never downloads anything.
"""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS = REPO_ROOT / "tools" / "gameplay"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import p15_agent46_u24_probe as probe  # noqa: E402

ARTIFACT_PATH = REPO_ROOT / "analysis" / "gameplay" / "p15_agent46_u24.json"


def load_json(path: Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


ARTIFACT = load_json(ARTIFACT_PATH)
ARTIFACT_TEXT = ARTIFACT_PATH.read_text(encoding="utf-8")


class ArtifactSchemaTests(unittest.TestCase):
    def test_schema_and_provenance(self):
        self.assertEqual(ARTIFACT["schema"], probe.SCHEMA)
        self.assertEqual(ARTIFACT["task"], "p15")
        self.assertEqual(ARTIFACT["agent"], 46)
        self.assertEqual(ARTIFACT["slice"], "U24")
        src = ARTIFACT["source"]
        self.assertEqual(src["exe_size"], 151393064)
        self.assertEqual(
            src["exe_sha256"],
            "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        )
        self.assertIs(src["original_game_files_committed"], False)
        self.assertIs(src["ios_port_used"], False)

    def test_base_points_at_owner_branch(self):
        base = ARTIFACT["base"]
        self.assertEqual(base["owner_branch"], "agent-20/p15")
        self.assertEqual(len(base["owner_commit"]), 40)
        self.assertEqual(base["helper_branch"], "agent-46/help-p15")

    def test_corrections_document_old_claim_errors(self):
        text = "\n".join(ARTIFACT["corrections_to_owner_u24"])
        self.assertIn("fields of the BCS_FamSkillAbility_LockRandomTrickType instance", text)
        self.assertIn("matching item stays unsealed and is not in +0x518", text)
        self.assertIn("only seals/appends those", text)
        self.assertIn("NO dedup", text)

    def test_all_function_signatures_are_16_bytes_and_unique(self):
        vas = [fn["va"] for fn in probe.FUNCTIONS]
        self.assertEqual(len(vas), len(set(vas)))
        self.assertEqual(len(probe.FUNCTIONS), 27)
        for fn in probe.FUNCTIONS:
            raw = bytes.fromhex(fn["signature16"])
            self.assertEqual(len(raw), 16, fn["va"])
            self.assertTrue(fn["role"])

    def test_key_functions_present(self):
        by_va = {fn["va"]: fn for fn in probe.FUNCTIONS}
        for va in (
            "0x144dd2990", "0x144cf83a0", "0x144dd2a20", "0x144dd2e50",
            "0x144dd3800", "0x144dd39c0", "0x1448810c0", "0x144dd00d0",
            "0x144e0a9e0", "0x144ded680", "0x144df74b0", "0x144c97f10",
        ):
            self.assertIn(va, by_va)
        self.assertIn("LockRandomTrickType constructor", by_va["0x144dd2990"]["role"])
        self.assertIn("HandleCurrentSkillItemsChanged", by_va["0x144dd2a20"]["role"])
        self.assertIn("current skill item filter helper", by_va["0x144e0a9e0"]["role"])

    def test_artifact_is_byte_identical_to_generated(self):
        self.assertEqual(ARTIFACT_TEXT, probe.dumps_json(probe.build_artifact()))

    def test_offline_checks_pass(self):
        probe.check_offline_inputs(ARTIFACT)

    def test_ability_fields_not_state_fields(self):
        fields = ARTIFACT["ability_fields"]
        for key in (
            "this+0x4e8", "this+0x4f0", "this+0x510", "this+0x518",
            "this+0x520", "this+0x528", "this+0x52c",
        ):
            self.assertIn(key, fields)
        self.assertEqual(fields["this+0x528"]["ctor"], "-1")
        self.assertIn("Never stores the selected item pointer", fields["this+0x52c"]["role"])
        self.assertEqual(
            fields["this+0x510"]["ctor"],
            "0x3eaaaaab (0.3333333432674408f = 1/3f)",
        )

    def test_picker_handler_clear_steps_recorded(self):
        self.assertEqual(len(ARTIFACT["picker_0x144dd2e50"]["steps"]), 15)
        self.assertEqual(len(ARTIFACT["handler_0x144dd2a20"]["steps"]), 8)
        self.assertEqual(len(ARTIFACT["clear_0x144dd3800"]["steps"]), 7)
        picker = "\n".join(ARTIFACT["picker_0x144dd2e50"]["steps"])
        self.assertIn("not from choices", picker)
        self.assertIn("NO dedup", picker)
        handler = "\n".join(ARTIFACT["handler_0x144dd2a20"]["steps"])
        self.assertIn("NOT added to this+0x518", handler)
        self.assertIn("left unsealed", handler)
        self.assertIn("dedup", handler)
        clear = "\n".join(ARTIFACT["clear_0x144dd3800"]["steps"])
        self.assertIn("unseals", clear)

    def test_gate_and_predicate_pseudocode_present(self):
        gate = "\n".join(ARTIFACT["gate_0x1448810c0"]["pseudocode"])
        self.assertIn("0x148aea858", gate)
        self.assertIn("this+0xcf", gate)
        self.assertIn("this+0x388", gate)
        self.assertIn("0x10200000", gate)
        pred = "\n".join(ARTIFACT["predicate_0x144dd00d0"]["pseudocode"])
        self.assertIn("item+0xb0", pred)
        self.assertIn("item+0xdc", pred)
        self.assertIn("0xa8", pred)
        self.assertIn("0xa0", pred)
        self.assertEqual(len(ARTIFACT["predicate_0x144dd00d0"]["call_sites"]), 11)
        self.assertEqual(
            len(set(ARTIFACT["predicate_0x144dd00d0"]["call_sites"])), 11
        )

    def test_unresolved_clearly_labelled_hypothesis(self):
        unresolved = "\n".join(ARTIFACT["unresolved"])
        self.assertIn("HYPOTHESIS only", unresolved)
        self.assertIn("0x1448810c0", unresolved)
        self.assertIn("0x144dd00d0", unresolved)
        resolved = "\n".join(ARTIFACT["resolved"])
        self.assertIn("Old p04 claim", resolved)


class DataCrosscheckTests(unittest.TestCase):
    def test_fam_skill_item_0012_links_lock_random_ability(self):
        item = ARTIFACT["data_crosscheck"]["fam_skill_item"]
        self.assertEqual(item["name"], "DA_FamSkillItem_0012")
        self.assertEqual(item["SkillItemID"], 12)
        self.assertEqual(item["CutInCategory"], "EBCS_FamTrickCategory::Card")
        self.assertEqual(item["ItemName_key"], "SYS_01RUL_12_00")
        self.assertEqual(item["FamAbilityClass"], "BCS_FamSkillAbility_LockRandomTrickType")
        self.assertEqual(item["FamAbilityClass_nativeModule"], "/Script/Bacchus")
        self.assertEqual(
            item["rank0_effect_class"], "BCS_SkillEffect_ActivateDirectorAbility_Fam"
        )
        self.assertEqual(
            ARTIFACT["data_crosscheck"]["ability_class"]["name"],
            "BCS_FamSkillAbility_LockRandomTrickType",
        )

    def test_localization_matches_recovered_meaning(self):
        loc = ARTIFACT["data_crosscheck"]["localization"]
        self.assertEqual(loc["SYS_01RUL_12_00_en"], "Limit")
        self.assertEqual(
            loc["SYS_01RUL_12_01_en"],
            "You will only be able to use one random type of Drunken Deception card this turn.",
        )
        self.assertEqual(loc["language_count"], 15)

    def test_ability_class_metadata(self):
        cls = ARTIFACT["data_crosscheck"]["ability_class"]
        self.assertEqual(cls["name"], "BCS_FamSkillAbility_LockRandomTrickType")
        self.assertEqual(cls["parent"], "BCS_FamSkillGameplayAbility")
        self.assertEqual(cls["registration_func_va"], "0x144cec960")

    def test_reflection_tokens_for_progress_and_main_state(self):
        refl = ARTIFACT["data_crosscheck"]["reflection_tokens"]
        self.assertIs(refl["OnCurrentSkillItemsChanged"], True)
        self.assertEqual(refl["OnCurrentSkillItemsChanged_type"], "MulticastDelegateProperty")
        self.assertEqual(refl["CurrentSkillItems_type"], "ArrayProperty inner=ObjectProperty")
        self.assertIs(refl["b18_mapping_has_OnCurrentSkillItemsChanged"], True)
        self.assertIs(refl["BCS_MainGameSubsystem_TrickUseRestriction"], True)

    def test_crosscheck_matches_live_inputs(self):
        self.assertEqual(ARTIFACT["data_crosscheck"], probe.derive_crosschecks())


class GateModelTests(unittest.TestCase):
    def test_full_truth_table(self):
        for global_flag in (0, 1, 2):
            for cf in (0, 1,2):
                for byte_388 in (0, 1):
                    for valid in (0, 1):
                        if cf == 1:
                            expected = bool(byte_388)
                        elif global_flag == 0 and cf == 0:
                            expected = bool(byte_388)
                        else:
                            expected = bool(valid)
                        got = probe.gate_0x1448810c0(global_flag, cf, byte_388, valid)
                        self.assertEqual(
                            got, expected,
                            "global=%d cf=%d b388=%d valid=%d" % (global_flag, cf, byte_388, valid),
                        )

    def test_global_nonzero_cf0_uses_validity_not_byte388(self):
        self.assertTrue(probe.gate_0x1448810c0(1, 0, 0, True))
        self.assertFalse(probe.gate_0x1448810c0(1, 0, 1, False))

    def test_cf1_overrides_global_and_validity(self):
        self.assertTrue(probe.gate_0x1448810c0(1, 1, 1, False))
        self.assertFalse(probe.gate_0x1448810c0(0, 1, 0, True))


class PredicateModelTests(unittest.TestCase):
    ENTRIES = [
        {"byte": 1, "next": 1},
        {"byte": 0, "next": 2},
        {"byte": 2, "next": -1},
    ]

    def item(self, **overrides):
        base = {
            "b0": 1, "dc": 2, "entries": self.ENTRIES,
            "inline_keys": [0, -1], "override_keys": None, "count": 2,
        }
        base.update(overrides)
        return base

    def test_b0_equals_dc_short_circuits_false(self):
        self.assertFalse(probe.predicate_0x144dd00d0(self.item(b0=7, dc=7)))

    def test_list1_seeks_byte0(self):
        self.assertTrue(probe.predicate_0x144dd00d0(self.item(inline_keys=[0, -1])))
        self.assertFalse(probe.predicate_0x144dd00d0(self.item(inline_keys=[2, -1])))

    def test_list2_key_uses_count_minus_one_parity(self):
        # count=2 -> index 1; inline key 1=-1 so list2 not walked
        self.assertFalse(probe.predicate_0x144dd00d0(self.item(inline_keys=[-1, -1], override_keys=None)))
        # count=1 -> index 0; key 0 -> entry 2 has byte 2, list2 wants byte 1 -> false
        self.assertFalse(probe.predicate_0x144dd00d0(self.item(inline_keys=[2, -1], count=1)))
        entries = [{"byte": 1, "next": 1}, {"byte": 2, "next": -1}]
        # count=1 -> key[0]; entry0 byte==1 -> true
        self.assertTrue(probe.predicate_0x144dd00d0(
            self.item(entries=entries, inline_keys=[0, -1], count=1, b0=1, dc=2)
        ))

    def test_override_key_array_replaces_inline(self):
        self.assertFalse(probe.predicate_0x144dd00d0(
            self.item(inline_keys=[1, 0], override_keys=[-1, -1])
        ))
        entries = [{"byte": 1, "next": 1}, {"byte": 1, "next": -1}]
        self.assertTrue(probe.predicate_0x144dd00d0(
            self.item(entries=entries, inline_keys=[-1, -1], override_keys=[0, 0], count=2)
        ))

    def test_missing_keys_false(self):
        self.assertFalse(probe.predicate_0x144dd00d0(self.item(inline_keys=[-1, -1])))


class FilterAndSealModelTests(unittest.TestCase):
    def test_filter_keeps_nonnull_a1_nonzero_and_predicate(self):
        a = probe.SkillItem(oid=1, skill_id=10)
        b = probe.SkillItem(oid=2, skill_id=20, a1=0)
        c = probe.SkillItem(oid=3, skill_id=30, pred=False)
        d = probe.SkillItem(oid=4, skill_id=40)
        progress = probe.ProgressObject()
        progress.items = [a, None, b, c, d]
        self.assertEqual(
            [it.oid for it in probe.filter_current_items_0x144e0a9e0(progress)],
            [1, 4],
        )

    def test_filter_does_not_skip_sealed(self):
        # 0x144e0a9e0 does not test +0x130; sealed filtering happens in picker/handler.
        s = probe.SkillItem(oid=1, skill_id=10, sealed=1)
        progress = probe.ProgressObject()
        progress.items = [s]
        self.assertEqual(len(probe.filter_current_items_0x144e0a9e0(progress)), 1)

    def test_set_sealed_returns_changed_count_and_skips_same_value(self):
        state = probe.StateObject()
        a = probe.SkillItem(oid=1, skill_id=10, sealed=0)
        b = probe.SkillItem(oid=2, skill_id=20, sealed=1)
        self.assertEqual(probe.set_skill_items_sealed_0x144df74b0(state, [None, a, b], 1), 1)
        self.assertEqual((a.sealed, b.sealed), (1, 1))
        self.assertEqual(probe.set_skill_items_sealed_0x144df74b0(state, [a, b], 0), 2)
        self.assertEqual((a.sealed, b.sealed), (0, 0))


class PickerModelTests(unittest.TestCase):
    def _run(self, ability, progress, state, idx, u32, specs):
        it_idx = iter(idx)
        it_u32 = iter(u32)
        progress.items = [probe.SkillItem(**s) for s in specs]
        res = probe.picker_0x144dd2e50(
            ability, progress, state, lambda lo, hi: next(it_idx), lambda: next(it_u32)
        )
        return res

    def test_others_built_from_filtered_not_choices(self):
        ab = probe.AbilityObject(gate=True, prob=0.5, preferred_id=-1)
        pr = probe.ProgressObject()
        st = probe.StateObject()
        specs = [
            {"oid": 1, "skill_id": 10, "can_use": True},
            {"oid": 2, "skill_id": 20, "can_use": False},
            {"oid": 3, "skill_id": 30, "can_use": True},
        ]
        res = self._run(ab, pr, st, [0], [], specs)
        self.assertFalse(res["fallback"])
        self.assertEqual(res["selected_id"], 10)
        self.assertEqual(ab.locked_id, 10)
        # item2 is CanUseTrick-false but still in filtered -> sealed as "others"
        self.assertEqual([it.oid for it in ab.sealed_weak], [2, 3])
        self.assertEqual([it.sealed for it in pr.items], [0, 1, 1])
        self.assertTrue(any(e[0] == probe.CHANGE_EVENT_NAME and e[1] is ab for e in pr.delegates))
        self.assertIs(ab.bound_state, pr)

    def test_preferred_pick_probability_rules(self):
        specs = [
            {"oid": 11, "skill_id": 5},
            {"oid": 12, "skill_id": 6},
        ]
        # prob >= 1.0 always rerolls
        ab = probe.AbilityObject(prob=1.0, preferred_id=5)
        self._run(ab, probe.ProgressObject(), probe.StateObject(), [0, 1], [], specs)
        self.assertEqual(ab.locked_id, 6)
        # prob <= 0.0 never rerolls even if roll would be 0
        ab = probe.AbilityObject(prob=0.0, preferred_id=5)
        self._run(ab, probe.ProgressObject(), probe.StateObject(), [0], [0], specs)
        self.assertEqual(ab.locked_id, 5)
        # 0 < prob < 1 low roll rerolls
        ab = probe.AbilityObject(prob=0.5, preferred_id=5)
        self._run(ab, probe.ProgressObject(), probe.StateObject(), [0, 1], [16383], specs)
        self.assertEqual(ab.locked_id, 6)
        # boundary roll == prob does not reroll (strict <)
        ab = probe.AbilityObject(prob=0.5, preferred_id=5)
        self._run(ab, probe.ProgressObject(), probe.StateObject(), [0], [16384], specs)
        self.assertEqual(ab.locked_id, 5)
        # preferred not picked -> no rng unit draw consumed; stays on initial pick
        ab = probe.AbilityObject(prob=0.5, preferred_id=6)
        self._run(ab, probe.ProgressObject(), probe.StateObject(), [0], [], specs)
        self.assertEqual(ab.locked_id, 5)

    def test_dedup_by_skill_id_keeps_first_occurrence(self):
        ab = probe.AbilityObject(prob=0.0, preferred_id=-1)
        pr = probe.ProgressObject()
        specs = [
            {"oid": 1, "skill_id": 10},
            {"oid": 2, "skill_id": 20},
            {"oid": 3, "skill_id": 10},
        ]
        # rng index 1 -> unique ids [10,20] -> id 20, item 2
        res = self._run(ab, pr, probe.StateObject(), [1], [], specs)
        self.assertEqual(res["selected_id"], 20)
        self.assertEqual(res["selected_item"], 2)
        # others built from filtered excluding selected id: item1 and item3 both (id 10)
        self.assertEqual([it.oid for it in ab.sealed_weak], [1, 3])

    def test_fallback_when_no_filtered_items(self):
        ab = probe.AbilityObject(prob=1.0 / 3.0, preferred_id=-1)
        pr = probe.ProgressObject()
        specs = [{"oid": 1, "skill_id": 10, "pred": False}]
        res = self._run(ab, pr, probe.StateObject(), [], [], specs)
        self.assertTrue(res["fallback"])
        self.assertEqual(len(ab.fallback_calls), 1)
        self.assertEqual(ab.fallback_calls[0], {"stack_flag_0x20": 1, "stack_flag_0x28": 0})
        self.assertEqual(ab.locked_id, -1)
        self.assertEqual(ab.sealed_weak, [])
        self.assertEqual(pr.delegates, [])
        self.assertIsNone(ab.bound_state)

    def test_fallback_when_all_items_sealed(self):
        ab = probe.AbilityObject()
        pr = probe.ProgressObject()
        specs = [{"oid": 1, "skill_id": 10, "sealed": 1}]
        res = self._run(ab, pr, probe.StateObject(), [], [], specs)
        self.assertTrue(res["fallback"])

    def test_fallback_when_invalid_state_or_progress(self):
        ab = probe.AbilityObject()
        pr = probe.ProgressObject()
        specs = [{"oid": 1, "skill_id": 10}]
        res = self._run(ab, pr, probe.StateObject(valid=False), [], [], specs)
        self.assertTrue(res["fallback"])
        ab2 = probe.AbilityObject()
        res2 = self._run(ab2, probe.ProgressObject(valid=False), probe.StateObject(), [], [], specs)
        self.assertTrue(res2["fallback"])

    def test_picker_clears_previous_state_and_unsubscribes_first(self):
        ab = probe.AbilityObject(prob=0.0, preferred_id=-1)
        pr = probe.ProgressObject()
        specs = [{"oid": 1, "skill_id": 10}, {"oid": 2, "skill_id": 20}]
        pr.items = [probe.SkillItem(**s) for s in specs]
        old_item = probe.SkillItem(oid=99, skill_id=90)
        ab.sealed_weak = [old_item]
        ab.locked_id = 90
        pr.delegates.append((probe.CHANGE_EVENT_NAME, ab))
        ab.bound_state = pr
        res = probe.picker_0x144dd2e50(ab, pr, probe.StateObject(), lambda lo, hi: 0, lambda: 0)
        self.assertFalse(res["fallback"])
        self.assertEqual(ab.locked_id, 10)
        # old weak list replaced by freshly sealed others only
        self.assertEqual([it.oid for it in ab.sealed_weak], [2])
        # old delegate entry removed then fresh one bound (no duplicate)
        self.assertEqual(sum(1 for e in pr.delegates if e[1] is ab), 1)

    def test_picker_always_binds_even_with_single_item(self):
        ab = probe.AbilityObject(prob=0.0, preferred_id=-1)
        pr = probe.ProgressObject()
        specs = [{"oid": 1, "skill_id": 10}]
        res = self._run(ab, pr, probe.StateObject(), [0], [], specs)
        self.assertFalse(res["fallback"])
        self.assertEqual(ab.sealed_weak, [])
        self.assertEqual(ab.locked_id, 10)
        self.assertIs(ab.bound_state, pr)
        self.assertEqual(len(pr.delegates), 1)


class HandlerModelTests(unittest.TestCase):
    def test_skips_matching_id_and_seals_nonmatching(self):
        ab = probe.AbilityObject(gate=True)
        ab.locked_id = 10
        pr = probe.ProgressObject()
        pr.items = [
            probe.SkillItem(oid=1, skill_id=10, sealed=0),
            probe.SkillItem(oid=2, skill_id=20, sealed=0),
            probe.SkillItem(oid=3, skill_id=30, sealed=0),
            probe.SkillItem(oid=4, skill_id=40, sealed=1),
            probe.SkillItem(oid=5, skill_id=50, sealed=0, pred=False),
            probe.SkillItem(oid=6, skill_id=60, sealed=0, a1=0),
        ]
        res = probe.handler_0x144dd2a20(ab, pr, probe.StateObject())
        self.assertEqual(res, {"ran": True, "sealed_now": [2, 3]})
        self.assertEqual([it.sealed for it in pr.items], [0, 1, 1, 1, 0, 0])
        # matching item left unsealed and NOT appended
        self.assertEqual([it.oid for it in ab.sealed_weak], [2, 3])

    def test_collects_previous_sealed_items_when_unsealed_externally_then_dedups(self):
        ab = probe.AbilityObject(gate=True)
        ab.locked_id = 10
        pr = probe.ProgressObject()
        pr.items = [
            probe.SkillItem(oid=1, skill_id=10, sealed=0),
            probe.SkillItem(oid=2, skill_id=20, sealed=0),
        ]
        probe.handler_0x144dd2a20(ab, pr, probe.StateObject())
        self.assertEqual([it.oid for it in ab.sealed_weak], [2])
        # externally unseal item 2; handler re-seals but must not append a duplicate weakptr
        pr.items[1].sealed = 0
        res = probe.handler_0x144dd2a20(ab, pr, probe.StateObject())
        self.assertEqual(res["sealed_now"], [2])
        self.assertEqual(pr.items[1].sealed, 1)
        self.assertEqual([it.oid for it in ab.sealed_weak], [2])

    def test_gate_false_and_locked_minus_one_noop(self):
        ab = probe.AbilityObject(gate=False)
        ab.locked_id = 10
        pr = probe.ProgressObject()
        pr.items = [probe.SkillItem(oid=1, skill_id=20, sealed=0)]
        self.assertEqual(probe.handler_0x144dd2a20(ab, pr, probe.StateObject())["reason"], "gate")
        self.assertEqual(pr.items[0].sealed, 0)
        ab2 = probe.AbilityObject(gate=True)
        ab2.locked_id = -1
        res = probe.handler_0x144dd2a20(ab2, pr, probe.StateObject())
        self.assertEqual(res["reason"], "locked_id_-1")
        self.assertEqual(pr.items[0].sealed, 0)

    def test_invalid_objects_noop(self):
        ab = probe.AbilityObject(gate=True)
        ab.locked_id = 10
        pr = probe.ProgressObject(valid=False)
        pr.items = [probe.SkillItem(oid=1, skill_id=20, sealed=0)]
        self.assertEqual(
            probe.handler_0x144dd2a20(ab, pr, probe.StateObject())["reason"],
            "invalid_object",
        )
        self.assertEqual(pr.items[0].sealed, 0)


class ClearModelTests(unittest.TestCase):
    def test_clear_unsubscribes_resets_and_unseals_resolved(self):
        ab = probe.AbilityObject(gate=True)
        ab.locked_id = 10
        pr = probe.ProgressObject()
        st = probe.StateObject()
        pr.items = [
            probe.SkillItem(oid=1, skill_id=10, sealed=0),
            probe.SkillItem(oid=2, skill_id=20, sealed=1),
            probe.SkillItem(oid=3, skill_id=30, sealed=1),
        ]
        pr.delegates.append((probe.CHANGE_EVENT_NAME, ab))
        ab.bound_state = pr
        ab.sealed_weak = [pr.items[1], None, pr.items[2]]
        res = probe.clear_0x144dd3800(ab, st)
        self.assertEqual(res, {"ran": True, "unsealed": 2})
        self.assertEqual(ab.locked_id, -1)
        self.assertEqual(ab.sealed_weak, [])
        self.assertEqual([it.sealed for it in pr.items], [0, 0, 0])
        self.assertEqual(pr.delegates, [])
        self.assertIsNone(ab.bound_state)

    def test_clear_with_invalid_state_still_resets(self):
        ab = probe.AbilityObject()
        ab.locked_id = 10
        pr = probe.ProgressObject()
        pr.delegates.append((probe.CHANGE_EVENT_NAME, ab))
        ab.bound_state = pr
        it = probe.SkillItem(oid=2, skill_id=20, sealed=1)
        ab.sealed_weak = [it]
        res = probe.clear_0x144dd3800(ab, probe.StateObject(valid=False))
        self.assertEqual(res, {"ran": False})
        self.assertEqual(ab.locked_id, -1)
        self.assertEqual(it.sealed, 1)


class ReferenceTraceTests(unittest.TestCase):
    def test_committed_traces_equal_fresh_reference(self):
        fresh = probe.run_reference_traces()
        self.assertEqual(ARTIFACT["reference_traces"], fresh)
        self.assertEqual(len(fresh), 8)

    def test_specific_trace_expectations(self):
        t = ARTIFACT["reference_traces"]
        t1 = t["T1_picker_others_from_filtered_includes_can_use_false_item"]
        self.assertEqual(t1["locked_id"], 10)
        self.assertEqual(t1["sealed_weak_oids"], [2, 3])
        self.assertEqual(t1["sealed_flags_after"]["item02"], 1)
        self.assertEqual(t1["sealed_flags_after"]["item04"], 0)
        self.assertEqual(t1["sealed_flags_after"]["item05"], 1)
        t2 = t["T2_picker_preferred_reroll_probability_1"]
        self.assertEqual(t2["locked_id"], 6)
        self.assertEqual(t2["sealed_weak_oids"], [11])
        t4 = t["T4_picker_fallback_on_empty_filtered"]
        self.assertTrue(t4["result"]["fallback"])
        self.assertEqual(t4["fallback_calls"], 1)
        t5 = t["T5_handler_seal_dedup_matching_skipped_gate"]
        self.assertEqual(t5["first_call"]["sealed_now"], [42, 43])
        self.assertEqual(t5["after_first"]["sealed_flags"]["item41"], 0)
        self.assertEqual(t5["after_first"]["sealed_weak_oids"], [42, 43])
        self.assertEqual(t5["second_call_after_external_unseal_of_item42"]["sealed_now"], [42])
        self.assertEqual(t5["after_second"]["sealed_weak_oids"], [42, 43])
        self.assertEqual(t5["gate_false_call"]["reason"], "gate")
        t6 = t["T6_clear_unsubscribe_unseal"]
        self.assertEqual(t6["result"], {"ran": True, "unsealed": 2})
        self.assertEqual(t6["locked_id"], -1)
        self.assertEqual(t6["sealed_flags"], {"item51": 0, "item52": 0, "item53": 0})
        self.assertEqual(t6["delegate_remaining"], 0)
        self.assertIs(t6["bound_state_is_none"], True)


class CliTests(unittest.TestCase):
    def test_check_mode_passes(self):
        self.assertEqual(probe.main(["--check"]), 0)

    def test_write_and_check_roundtrip(self):
        generated = probe.dumps_json(probe.build_artifact())
        self.assertEqual(generated, ARTIFACT_TEXT)
        self.assertEqual(probe.main(["--check"]), 0)


def _local_exe_path():
    env = os.environ.get("DGPS4_ORIGINAL_EXE")
    if env and Path(env).is_file():
        return Path(env)
    default = Path(r"C:\dgps4-cache\agent46\exe.bin")
    if default.is_file():
        return default
    return None


LOCAL_EXE = _local_exe_path()


class ExeVerificationTests(unittest.TestCase):
    @unittest.skipUnless(LOCAL_EXE is not None, "original shipping exe not present locally")
    def test_exe_sha256_and_all_signatures(self):
        res = probe.check_exe(LOCAL_EXE)
        self.assertEqual(res["exe_size"], 151393064)
        self.assertEqual(
            res["exe_sha256"],
            "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        )
        self.assertEqual(res["matched"], len(probe.FUNCTIONS))
        self.assertEqual(res["signatures_checked"], len(probe.FUNCTIONS))


if __name__ == "__main__":
    unittest.main(verbosity=2)
