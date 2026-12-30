#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""p15 / agent-10 helper tests: recovered U02 + U10 rules.

Covers the two p04 blocked rules resolved by this helper slice:

* U02 ``BCS_FamSkillItemDataAsset::RequiredFamAlcoholPercent`` consumer
  (``0x144dcda50`` + unlocked gate ``0x144dce0f0``), the EventScript conditions
  ``BCS_ChobiCondition_FamAlcoholPercent::Evaluate`` (``0x144d91310``) /
  ``BCS_ChobiCondition_FamAlcoholState::Evaluate`` (``0x144d913f0``) and the
  shared ``ECBS_CompareOp`` comparator (``0x144d61630``).
* U10 ``BCS_DrinkDataAsset::bAlcoholFollowsBartender`` consumer
  (``0x144deb320``): Bartender ``DrinkerStatus[+0x340]`` base, Halve-ability
  snapshot (``ctx+0x3e8`` / ``ctx+0x3f0`` written by ``0x144dd2790`` via
  ``0x144df6d40``, cleared by ``0x144dd2910`` via ``0x144dedad0``), the
  ``1 << clamp(AppliedBlessingCount, 0, 16)`` multiplier, ``[-99, 99]`` clamp,
  and the ``0x144df2a60`` runtime-copy Blessing doubling pre-step.

Run from the repository root:

  python tests/gameplay/test_p15_agent10_u02_u10.py -v
  python -m unittest discover -s tests/gameplay -p "test_p15_agent10_u02_u10.py" -v
  python tools/gameplay/p15_agent10_probe.py --self-test
  python tools/gameplay/p15_agent10_probe.py --check-evidence

Offline and deterministic by default.  The shipping-exe byte-anchor test runs
only when the original exe is present (``DG_ORIGINAL_EXE`` or the standard
cache path) and is otherwise skipped cleanly; the exe is never committed.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
PROBE_PATH = REPO_ROOT / "tools" / "gameplay" / "p15_agent10_probe.py"
EVIDENCE_PATH = REPO_ROOT / "analysis" / "gameplay" / "p15_agent10_u02_u10_evidence.json"
DRINKS_PATH = REPO_ROOT / "analysis" / "gameplay" / "extracted" / "data" / "drinks.json"
FAM_SKILLS_PATH = REPO_ROOT / "analysis" / "gameplay" / "extracted" / "data" / "fam_skills.json"


def _load_probe():
    spec = importlib.util.spec_from_file_location("p15_agent10_probe", PROBE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # Register before exec so dataclasses can resolve __module__ lookups.
    sys.modules["p15_agent10_probe"] = module
    spec.loader.exec_module(module)
    return module


probe = _load_probe()


def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _asset_props(path: Path, name: str):
    data = _load_json(path)
    for asset in data.get("assets", []):
        if asset.get("name") == name:
            return asset.get("properties", {})
    raise AssertionError(f"asset {name} not found in {path.name}")


class EvidenceTests(unittest.TestCase):
    """Committed evidence is complete, internally consistent and replayable."""

    @classmethod
    def setUpClass(cls):
        cls.ev = _load_json(EVIDENCE_PATH)

    def test_schema_identity(self):
        ev = self.ev
        self.assertEqual(ev["schema"], "p15_agent10_u02_u10_evidence_v1")
        self.assertEqual(ev["task"], "p15")
        self.assertEqual(ev["helper"], "agent-10")
        self.assertEqual(ev["base_branch"], "agent-20/p15")
        self.assertEqual(ev["source_exe"]["sha256"], probe.EXE_SHA256)
        self.assertEqual(ev["source_exe"]["size"], probe.EXE_SIZE)
        self.assertEqual(ev["source_exe"]["image_base"], "0x140000000")

    def test_units_resolved(self):
        for unit in ("U02", "U10"):
            rec = self.ev["units"][unit]
            self.assertEqual(rec["old_status"], "blocked")
            self.assertEqual(rec["new_status"], "resolved")
            self.assertTrue(rec["confidence"].startswith("high"))
            self.assertTrue(rec["unresolved_or_out_of_scope"])

    def test_u02_evidence_cites_exact_functions(self):
        u02 = self.ev["units"]["U02"]
        va_by_name = {c["name"]: c for c in u02["consumers"]}
        gate = va_by_name["BCS_FamSkillItemDataAsset eligibility gate"]
        self.assertEqual(gate["va"], "0x144dcda50")
        self.assertEqual(gate["unlocked_gate"]["va"], "0x144dce0f0")
        self.assertEqual(
            gate["callers"],
            ["0x144df37d2", "0x144df384c", "0x144df64ba", "0x144df6765"],
        )
        pct = va_by_name["BCS_ChobiCondition_FamAlcoholPercent::Evaluate"]
        self.assertEqual(pct["va"], "0x144d91310")
        self.assertEqual(pct["vtable"], "0x147896fd8")
        self.assertEqual(pct["slot"], 84)
        state = va_by_name["BCS_ChobiCondition_FamAlcoholState::Evaluate"]
        self.assertEqual(state["va"], "0x144d913f0")
        self.assertEqual(state["vtable"], "0x1478972e0")
        self.assertEqual(u02["comparator"]["va"], "0x144d61630")
        self.assertEqual(u02["comparator"]["jump_table"], "0x144d6167c")
        self.assertEqual(u02["fam_state_setter"]["va"], "0x144dab010")
        for fn in ("0x144d91310", "0x144d913f0", "0x144dcda50", "0x144dce0f0", "0x144d61630"):
            self.assertTrue(
                any(fn in check["name"] or fn in check["detail"] for check in self.ev["verification"]["checks"]),
                f"missing anchor for {fn}",
            )

    def test_u10_evidence_cites_exact_functions(self):
        u10 = self.ev["units"]["U10"]
        self.assertEqual(u10["writer"]["va"], "0x144dd2790")
        self.assertEqual(u10["writer"]["vtable"], "0x1478c9528")
        self.assertEqual(u10["writer"]["slot"], 148)
        self.assertEqual(u10["clearer"]["va"], "0x144dd2910")
        self.assertEqual(u10["clearer"]["slot"], 150)
        self.assertEqual(u10["consumer"]["va"], "0x144deb320")
        self.assertEqual(len(u10["consumer"]["callers"]), 7)
        self.assertEqual(u10["runtime_copy_prestep"]["name"], "DuplicateRuntimeDrink 0x144df2a60")
        scan = self.ev["consumer_scan_plus0x60"]
        self.assertEqual(scan["hits"], 92)
        self.assertIn(
            "0x144deb320",
            scan["distinct_reading_functions"],
        )
        confirmed = [r for r in scan["rows"] if r["role"].startswith("confirmed")]
        self.assertEqual([r["function"] for r in confirmed], ["0x144deb320"])

    def test_verification_checks_all_ok(self):
        ver = self.ev["verification"]
        self.assertEqual(ver["exe_checks_failed"], 0)
        self.assertEqual(ver["exe_checks_total"], ver["exe_checks_passed"])
        self.assertGreaterEqual(ver["exe_checks_total"], 80)
        checks = ver["checks"]
        self.assertTrue(all(c["ok"] is True for c in checks))
        anchor_names = {c["name"] for c in checks if c["group"] == "anchor"}
        self.assertEqual(anchor_names, {a["name"] for a in probe.ANCHORS})
        groups = {g: sum(1 for c in checks if c["group"] == g) for g in ver["groups"]}
        self.assertEqual(groups["anchor"], len(probe.ANCHORS))
        self.assertEqual(groups["jump_table"], 7)
        self.assertEqual(groups["float_constant"], 6)
        self.assertEqual(groups["vtable_slot"], len(probe.VTABLE_SLOT_CHECKS))
        self.assertEqual(groups["class_name"], len(probe.CLASS_NAME_CHECKS))

    def test_model_vectors_stored_match_offline_rerun(self):
        stored = self.ev["model"]
        rerun = probe.run_model_vectors()
        self.assertEqual(rerun["failed"], 0)
        self.assertGreaterEqual(rerun["total"], 100)
        self.assertEqual(stored["vectors_total"], rerun["total"])
        self.assertEqual(stored["vectors_passed"], rerun["passed"])
        self.assertEqual(stored["vectors_failed"], 0)
        self.assertEqual(len(stored["vectors"]), len(rerun["vectors"]))
        for s, o in zip(stored["vectors"], rerun["vectors"]):
            # Stored vectors went through JSON (int dict keys become strings),
            # so compare against the JSON-normalized offline rerun.
            o_json = json.loads(json.dumps(o))
            self.assertEqual(s["id"], o_json["id"])
            self.assertEqual(s["unit"], o_json["unit"])
            self.assertEqual(s["inputs"], o_json["inputs"])
            self.assertEqual(s["expected"], o_json["expected"])
            self.assertEqual(s["actual"], o_json["actual"])
            self.assertTrue(s["ok"])

    def test_check_evidence_cli(self):
        rc = probe.check_evidence_file(EVIDENCE_PATH)
        self.assertEqual(rc, 0)


class ComparatorTests(unittest.TestCase):
    """0x144d61630 ECBS_CompareOp dispatch (jump table 0x144d6167c)."""

    def test_all_six_signed_ops(self):
        cmp = probe.compare_op
        self.assertTrue(cmp(0, 7, 7))
        self.assertFalse(cmp(0, 7, 8))
        self.assertTrue(cmp(1, 7, 8))
        self.assertFalse(cmp(1, 7, 7))
        self.assertTrue(cmp(2, -2, -1))
        self.assertFalse(cmp(2, -1, -1))
        self.assertTrue(cmp(3, -1, -1))
        self.assertFalse(cmp(3, 0, -1))
        self.assertTrue(cmp(4, 1, 0))
        self.assertFalse(cmp(4, 0, 0))
        self.assertTrue(cmp(5, 0, 0))
        self.assertFalse(cmp(5, -1, 0))

    def test_out_of_range_ops_return_false(self):
        for op in (6, 7, 15, 127, 128, 255):
            self.assertFalse(probe.compare_op(op, 5, 5), f"op {op}")
            self.assertFalse(probe.compare_op(op, 0, 1), f"op {op}")

    def test_signed_64bit_comparison(self):
        cmp = probe.compare_op
        self.assertTrue(cmp(2, -0x80000000, 0))
        self.assertTrue(cmp(4, 0, -0x80000000))
        self.assertTrue(cmp(0, (1 << 63) - 1, (1 << 63) - 1))
        self.assertTrue(cmp(4, (1 << 63) - 1, 0))


class U02ConditionTests(unittest.TestCase):
    """FamAlcoholPercent 0x144d91310 and FamAlcoholState 0x144d913f0."""

    def test_percent_truncates_quotion_toward_zero(self):
        pct = probe.alcohol_percent_int
        self.assertEqual(pct(1, 3), 33)
        self.assertEqual(pct(2, 3), 66)
        self.assertEqual(pct(49, 100), 49)
        self.assertEqual(pct(50, 100), 50)
        self.assertEqual(pct(99, 100), 99)
        self.assertEqual(pct(100, 100), 100)
        self.assertEqual(pct(101, 100), 101)

    def test_percent_negative_cur_is_clamped_to_zero(self):
        pct = probe.alcohol_percent_int
        self.assertEqual(pct(-1, 100), 0)
        self.assertEqual(pct(-500, 100), 0)
        self.assertEqual(pct(-0x80000000, 100), 0)

    def test_percent_nonpositive_max_is_zero_not_error(self):
        pct = probe.alcohol_percent_int
        self.assertEqual(pct(50, 0), 0)
        self.assertEqual(pct(50, -100), 0)
        self.assertEqual(pct(-50, -100), 0)
        self.assertEqual(pct(0, 0), 0)

    def test_percent_condition_default_ge_50(self):
        ev = probe.fam_alcohol_percent_condition
        # ctor defaults: Op=5 (GreaterOrEqual), Value=50
        self.assertFalse(ev(5, 50, 49, 100))
        self.assertTrue(ev(5, 50, 50, 100))
        self.assertTrue(ev(5, 50, 51, 100))
        # 49.9% truncates to 49 -> GE 50 false (no rounding up)
        self.assertFalse(ev(5, 50, 499, 1000))
        # 50.1% truncates to 50 -> GE 50 true
        self.assertTrue(ev(5, 50, 501, 1000))

    def test_percent_condition_all_compare_ops(self):
        ev = probe.fam_alcohol_percent_condition
        self.assertTrue(ev(0, 50, 50, 100))
        self.assertFalse(ev(0, 50, 51, 100))
        self.assertTrue(ev(1, 50, 51, 100))
        self.assertFalse(ev(1, 50, 50, 100))
        self.assertTrue(ev(2, 50, 49, 100))
        self.assertFalse(ev(2, 50, 50, 100))
        self.assertTrue(ev(3, 50, 50, 100))
        self.assertFalse(ev(3, 50, 51, 100))
        self.assertTrue(ev(4, 50, 51, 100))
        self.assertFalse(ev(4, 50, 50, 100))
        self.assertFalse(ev(6, 50, 50, 100))
        self.assertFalse(ev(255, 50, 50, 100))

    def test_percent_condition_zero_max(self):
        ev = probe.fam_alcohol_percent_condition
        # percent is 0 when max <= 0, so GE 0 is true and GE 1 is false.
        self.assertTrue(ev(5, 0, 100, 0))
        self.assertFalse(ev(5, 1, 100, 0))
        self.assertTrue(ev(0, 0, 100, 0))

    def test_state_condition_byte_operands(self):
        ev = probe.fam_alcohol_state_condition
        # ctor defaults: Op=0 (Equal), Value=0
        self.assertTrue(ev(0, 0, 0))
        self.assertFalse(ev(0, 0, 1))
        self.assertTrue(ev(0, 2, 2))
        self.assertTrue(ev(5, 1, 2))
        self.assertFalse(ev(5, 2, 1))
        self.assertTrue(ev(2, 2, 1))
        self.assertTrue(ev(4, 1, 2))
        self.assertFalse(ev(6, 2, 2))
        # Operands are compared as unsigned bytes (movzx).
        self.assertTrue(ev(4, 1, 2))
        self.assertTrue(ev(0, 255, 255))


class U02GateTests(unittest.TestCase):
    """0x144dcda50 Fam-skill gate + 0x144dce0f0 unlocked gate."""

    @staticmethod
    def drink(drink_id, **kw):
        base = dict(
            drink_id=drink_id,
            is_enabled=True,
            is_special=True,
            draw_only_by_transform=False,
        )
        base.update(kw)
        return probe.ProbeDrink(**base)

    def test_gate_cross_multiply_equality_boundaries(self):
        gate = probe.fam_skill_gate
        rule = probe.ProbeFamRule(0, 50, [])
        self.assertFalse(gate(rule, [], 59, 120, False))
        self.assertTrue(gate(rule, [], 60, 120, False))  # 60*100 == 50*120
        self.assertFalse(gate(rule, [], 49, 100, False))
        self.assertTrue(gate(rule, [], 50, 100, False))
        self.assertTrue(gate(rule, [], 200, 100, False))
        self.assertFalse(gate(rule, [], -1, 100, False))

    def test_gate_reference_truth_table(self):
        gate = probe.fam_skill_gate
        rule = probe.ProbeFamRule(0, 50, [])
        cases = [
            (50, 100, False, True),
            (49, 100, False, False),
            (100, 100, False, True),
            (200, 100, False, True),
        ]
        for cur, mx, bypass, expected in cases:
            self.assertEqual(gate(rule, [], cur, mx, bypass), expected, f"cur={cur} max={mx}")
        self.assertFalse(gate(rule, [], 0, 0, False))
        self.assertFalse(gate(rule, [], 100, 0, False))
        self.assertFalse(gate(rule, [], 50, -100, False))

    def test_gate_pct_nonpositive_passes(self):
        gate = probe.fam_skill_gate
        self.assertTrue(gate(probe.ProbeFamRule(0, 0, []), [], 0, 0, False))
        self.assertTrue(gate(probe.ProbeFamRule(0, 0, []), [], 5, 100, False))
        self.assertTrue(gate(probe.ProbeFamRule(0, -5, []), [], 0, 0, False))
        self.assertTrue(gate(probe.ProbeFamRule(0, -1, []), [], 0, -100, False))

    def test_gate_bypass_skips_only_percent_check(self):
        gate = probe.fam_skill_gate
        # arg5 true bypasses the percent check even with pct>0 and max=0.
        self.assertTrue(gate(probe.ProbeFamRule(0, 100, []), [], 0, 100, True))
        self.assertTrue(gate(probe.ProbeFamRule(0, 100, []), [], 0, 0, True))
        # ... but the unlocked gate runs first and still fails.
        rule = probe.ProbeFamRule(0, 100, [120])
        self.assertFalse(gate(rule, [], 0, 100, True))
        self.assertFalse(gate(rule, [], 100, 100, True))

    def test_gate_64bit_product_no_overflow(self):
        # (int64)cur*100 must not wrap at 2^31: 20,000,000*100 = 2e9 fits,
        # use 30,000,000 (3e9 > INT32_MAX) to prove 64-bit math is required.
        gate = probe.fam_skill_gate
        rule = probe.ProbeFamRule(0, 50, [])
        self.assertTrue(gate(rule, [], 30_000_000, 60_000_000, False))
        self.assertTrue(gate(rule, [], 0x7FFFFFFF, 0x7FFFFFFF, False))

    def test_unlocked_gate_empty_passes(self):
        self.assertTrue(probe.unlocked_gate(probe.ProbeFamRule(), []))
        self.assertTrue(probe.unlocked_gate(probe.ProbeFamRule(0, 50, []), [None]))

    def test_unlocked_special_count_rules(self):
        ug = probe.unlocked_gate
        rule1 = probe.ProbeFamRule(1, 50, [])
        # draw-only special does not count
        self.assertFalse(ug(rule1, [self.drink(120, draw_only_by_transform=True)]))
        # non-special does not count
        self.assertFalse(ug(rule1, [self.drink(120, is_special=False)]))
        # disabled does not count
        self.assertFalse(ug(rule1, [self.drink(120, is_enabled=False)]))
        # null slot ignored
        self.assertFalse(ug(rule1, [None, self.drink(120, is_special=False)]))
        self.assertTrue(ug(rule1, [self.drink(120)]))
        # count is distinct by DrinkID (TSet insert)
        rule2 = probe.ProbeFamRule(2, 50, [])
        self.assertFalse(ug(rule2, [self.drink(120), self.drink(120)]))
        self.assertTrue(ug(rule2, [self.drink(120), self.drink(121)]))
        # special flag off on one entry but duplicate ID counted once
        self.assertFalse(
            ug(rule2, [self.drink(120), self.drink(120, is_special=False), self.drink(121, draw_only_by_transform=True)])
        )

    def test_unlocked_required_drinks_rules(self):
        ug = probe.unlocked_gate
        rule = probe.ProbeFamRule(0, 50, [120])
        # Enabled/special/draw-only flags do NOT matter for RequiredUnlockedDrinks:
        # the scan matches only DrinkID (+0x34) in the unlocked array.
        self.assertTrue(ug(rule, [self.drink(120, is_enabled=False, is_special=False, draw_only_by_transform=True)]))
        self.assertTrue(ug(rule, [self.drink(20), self.drink(120)]))
        self.assertFalse(ug(rule, [self.drink(20)]))
        self.assertFalse(ug(rule, []))
        # Unresolved required entries (null soft ref) fail.
        self.assertFalse(ug(probe.ProbeFamRule(0, 50, [None]), [self.drink(120)]))
        # Multiple required entries all must be present; order independent.
        rule2 = probe.ProbeFamRule(0, 50, [120, 121])
        self.assertFalse(ug(rule2, [self.drink(120)]))
        self.assertFalse(ug(rule2, [self.drink(121)]))
        self.assertTrue(ug(rule2, [self.drink(121), self.drink(120)]))

    def test_both_unlocked_conditions_must_pass(self):
        ug = probe.unlocked_gate
        rule = probe.ProbeFamRule(1, 50, [120])
        # special count 1 satisfied by 120 itself (non-draw-only) and ID present.
        self.assertTrue(ug(rule, [self.drink(120)]))
        # 120 is present but draw-only -> special count fails.
        self.assertFalse(ug(rule, [self.drink(120, draw_only_by_transform=True)]))
        # 120 absent but another special present -> required drink fails.
        self.assertFalse(ug(rule, [self.drink(121)]))

    def test_cooked_rule_0006_exact_behavior(self):
        props = _asset_props(FAM_SKILLS_PATH, "DA_FamSkillItem_0006")
        self.assertEqual(props["RequiredFamAlcoholPercent"], 50)
        self.assertEqual(
            [r["asset"].rsplit("/", 1)[-1] for r in props["RequiredUnlockedDrinks"]],
            ["DA_Drink_0120"],
        )
        self.assertEqual(props.get("RequiredUnlockedSpecialDrinkCount", 0), 0)
        rule = probe.ProbeFamRule(0, 50, [120])
        test_drink = self.drink(120, draw_only_by_transform=True)
        gate = probe.fam_skill_gate
        self.assertFalse(gate(rule, [test_drink], 59, 120, False))
        self.assertTrue(gate(rule, [test_drink], 60, 120, False))  # exactly 50%
        self.assertTrue(gate(rule, [test_drink], 120, 120, False))
        # Without 0120 unlocked the rule fails even at 100%.
        self.assertFalse(gate(rule, [self.drink(20)], 120, 120, False))
        # With 0120 unlocked, the arg5 membership bypass skips the percent
        # requirement entirely (even at 0%).
        self.assertTrue(gate(rule, [test_drink], 0, 120, True))


class FamStateSetterTests(unittest.TestCase):
    """0x144dab010 SetCurrentAlcoholInternal (used by Halve activate)."""

    def test_thresholds_strict_greater_than(self):
        for cur, mx, state in [
            (0, 100, 0),
            (20, 100, 0),  # 0.2f -> not > 0.2f
            (21, 100, 1),
            (60, 100, 1),  # 0.6f -> not > 0.6f
            (61, 100, 2),
            (100, 100, 2),
            (150, 100, 2),
        ]:
            fam = probe.ProbeFamState(alcohol_max=mx)
            probe.fam_state_set(fam, cur, keep_prev=False)
            self.assertEqual(fam.alcohol_current, cur)
            self.assertEqual(fam.state, state, f"cur={cur} max={mx}")

    def test_ratio_capped_at_one_and_clamped_cur(self):
        fam = probe.ProbeFamState(alcohol_max=100)
        probe.fam_state_set(fam, 150, keep_prev=False)
        self.assertEqual(fam.ratio, 1.0)
        self.assertEqual(fam.state, 2)
        probe.fam_state_set(fam, -7, keep_prev=False)
        self.assertEqual(fam.alcohol_current, 0)
        self.assertEqual(fam.ratio, 0.0)
        self.assertEqual(fam.state, 0)

    def test_nonpositive_max_gives_zero_ratio_state(self):
        fam = probe.ProbeFamState(alcohol_max=0)
        probe.fam_state_set(fam, 50, keep_prev=False)
        self.assertEqual(fam.alcohol_current, 50)
        self.assertEqual(fam.ratio, 0.0)
        self.assertEqual(fam.state, 0)
        fam.alcohol_max = -100
        probe.fam_state_set(fam, 50, keep_prev=False)
        self.assertEqual(fam.ratio, 0.0)
        self.assertEqual(fam.state, 0)

    def test_keep_prev_semantics(self):
        # keepPrev=0 copies new cur into prev; keepPrev=1 preserves old cur.
        fam = probe.ProbeFamState(alcohol_current=80, alcohol_max=100)
        probe.fam_state_set(fam, 30, keep_prev=False)
        self.assertEqual((fam.alcohol_current, fam.alcohol_prev), (30, 30))
        fam = probe.ProbeFamState(alcohol_current=80, alcohol_max=100)
        probe.fam_state_set(fam, 30, keep_prev=True)
        self.assertEqual((fam.alcohol_current, fam.alcohol_prev), (30, 80))
        # Even if clamped to 0, keepPrev=1 keeps the pre-clamp old cur.
        fam = probe.ProbeFamState(alcohol_current=-3, alcohol_max=100)
        probe.fam_state_set(fam, -3, keep_prev=True)
        self.assertEqual((fam.alcohol_current, fam.alcohol_prev, fam.state), (0, -3, 0))


class HalveSnapshotTests(unittest.TestCase):
    """0x144dd2790 activate / 0x144dd2910 deactivate / snapshot lifecycle."""

    @staticmethod
    def ctx(cur=80, mx=100):
        return probe.ProbeCtx(
            bartender=probe.ProbeBartender(
                drinker_status=probe.ProbeFamState(alcohol_current=cur, alcohol_max=mx)
            )
        )

    def test_trunc_div2_toward_zero(self):
        self.assertEqual(probe.trunc_div2_i32(5), 2)
        self.assertEqual(probe.trunc_div2_i32(1), 0)
        self.assertEqual(probe.trunc_div2_i32(0), 0)
        self.assertEqual(probe.trunc_div2_i32(-1), 0)
        self.assertEqual(probe.trunc_div2_i32(-3), -1)
        self.assertEqual(probe.trunc_div2_i32(-4), -2)
        self.assertEqual(probe.trunc_div2_i32(51), 25)

    def test_activate_halves_keeps_prev_and_snapshots_post_halve(self):
        c = self.ctx(51, 100)
        probe.halve_ability_activate(c, "halve#1")
        fam = c.bartender.drinker_status
        self.assertEqual(fam.alcohol_current, 25)
        self.assertEqual(fam.alcohol_prev, 51)
        self.assertEqual(fam.state, 1)
        self.assertTrue(c.snapshot_valid)
        self.assertEqual(c.snapshot_value, 25)
        self.assertEqual(c.snapshot_key, "halve#1")

    def test_activate_1_and_negative(self):
        c = self.ctx(1, 100)
        probe.halve_ability_activate(c, "k")
        self.assertEqual(c.bartender.drinker_status.alcohol_current, 0)
        self.assertEqual(c.snapshot_value, 0)
        c = self.ctx(-3, 100)
        probe.halve_ability_activate(c, "k")
        self.assertEqual(c.bartender.drinker_status.alcohol_current, 0)
        self.assertEqual(c.bartender.drinker_status.alcohol_prev, -3)
        self.assertEqual(c.snapshot_value, 0)

    def test_activate_requires_ctx_bartender_and_drinker_status(self):
        c = self.ctx(50, 100)
        c.bartender = None
        probe.halve_ability_activate(c, "k")
        self.assertFalse(c.snapshot_valid)
        c = self.ctx(50, 100)
        c.bartender.drinker_status = None
        probe.halve_ability_activate(c, "k")
        self.assertFalse(c.snapshot_valid)

    def test_snapshot_overrides_live_cur_until_deactivate(self):
        c = self.ctx(50, 100)
        probe.halve_ability_activate(c, "halve#1")  # snapshot 25
        drink = probe.ProbeDrink(
            drink_id=120,
            alcohol=1,
            applied_blessing_count=0,
            b_alcohol_follows_bartender=True,
            outer=c,
        )
        # Live Fam current changes after activation; snapshot still wins.
        probe.fam_state_set(c.bartender.drinker_status, 80, keep_prev=False)
        self.assertTrue(probe.follows_bartender_alcohol(c, drink))
        self.assertEqual(drink.alcohol, 25)
        # Deactivate with a different key must NOT clear the snapshot.
        probe.halve_ability_deactivate(c, "other#2")
        self.assertTrue(c.snapshot_valid)
        self.assertEqual(c.snapshot_value, 25)
        probe.follows_bartender_alcohol(c, drink)
        self.assertEqual(drink.alcohol, 25)
        # Deactivate with the matching key clears; consumer falls back to live.
        probe.halve_ability_deactivate(c, "halve#1")
        self.assertFalse(c.snapshot_valid)
        self.assertEqual(c.snapshot_value, 0)
        probe.follows_bartender_alcohol(c, drink)
        self.assertEqual(drink.alcohol, 80)

    def test_clearer_clears_invalid_weakptr_regardless_of_key(self):
        c = self.ctx(40, 100)
        probe.halve_ability_activate(c, "halve#1")
        probe.snapshot_set_stale(c)
        # Weakptr invalid: clearer zeroes both fields even for another key.
        probe.snapshot_clear(c, "other#2")
        self.assertFalse(c.snapshot_valid)
        self.assertEqual(c.snapshot_value, 0)
        # Consumer also treats invalid weakptr as absent and uses live cur
        # (Halve already moved live cur 40 -> 20 at activation).
        drink = probe.ProbeDrink(
            drink_id=120,
            applied_blessing_count=0,
            b_alcohol_follows_bartender=True,
            outer=c,
        )
        probe.follows_bartender_alcohol(c, drink)
        self.assertEqual(drink.alcohol, 20)

    def test_reactivation_with_new_key_old_deactivate_does_not_clear(self):
        c = self.ctx(40, 100)
        probe.halve_ability_activate(c, "halve#1")  # cur 20 snapshot 20
        probe.fam_state_set(c.bartender.drinker_status, 63, keep_prev=False)
        probe.halve_ability_activate(c, "halve#2")  # cur 31 snapshot 31
        probe.halve_ability_deactivate(c, "halve#1")
        self.assertTrue(c.snapshot_valid)
        self.assertEqual(c.snapshot_key, "halve#2")
        self.assertEqual(c.snapshot_value, 31)

    def test_snapshot_setter_clamps_value_nonnegative(self):
        c = probe.ProbeCtx()
        probe.snapshot_set(c, "k", -5)
        self.assertEqual(c.snapshot_value, 0)
        probe.snapshot_set(c, "k", 42)
        self.assertEqual(c.snapshot_value, 42)


class U10FollowsBartenderTests(unittest.TestCase):
    """0x144deb320 bAlcoholFollowsBartender consumer formula."""

    @staticmethod
    def ctx(cur=37, mx=200, snapshot=None):
        c = probe.ProbeCtx(
            bartender=probe.ProbeBartender(
                drinker_status=probe.ProbeFamState(alcohol_current=cur, alcohol_max=mx)
            )
        )
        if snapshot is not None:
            probe.snapshot_set(c, "halve#1", snapshot)
        return c

    @staticmethod
    def drink(ctx, alcohol=1, count=0, follows=True, outer=None):
        return probe.ProbeDrink(
            drink_id=120,
            alcohol=alcohol,
            applied_blessing_count=count,
            b_alcohol_follows_bartender=follows,
            outer=ctx if outer is None else outer,
        )

    def test_blessing_multiplier_and_clamp(self):
        for base, count, expected in [
            (37, 0, 37),
            (37, 1, 74),
            (37, 2, 99),
            (10, 3, 80),
            (10, 4, 99),
            (1, 16, 99),
            (1, 17, 99),  # min(count,16) saturation
            (1, 100, 99),
            (0, 5, 0),
            (-5, 0, -5),
            (-25, 2, -99),
            (-1, 7, -99),
        ]:
            c = self.ctx(base, 200)
            d = self.drink(c, count=count)
            self.assertEqual(d.alcohol, 1)  # initial template alcohol
            self.assertTrue(probe.follows_bartender_alcohol(c, d))
            self.assertEqual(d.alcohol, expected, f"base={base} count={count}")

    def test_negative_count_treated_as_zero_shift(self):
        c = self.ctx(10, 200)
        d = self.drink(c, count=-3)
        probe.follows_bartender_alcohol(c, d)
        self.assertEqual(d.alcohol, 10)
        d = self.drink(c, count=0x80000000 - (1 << 32))  # -2147483648
        probe.follows_bartender_alcohol(c, d)
        self.assertEqual(d.alcohol, 10)

    def test_snapshot_base_used_when_valid(self):
        c = self.ctx(cur=80, snapshot=25)
        d = self.drink(c, count=0)
        probe.follows_bartender_alcohol(c, d)
        self.assertEqual(d.alcohol, 25)
        d = self.drink(c, count=1)
        probe.follows_bartender_alcohol(c, d)
        self.assertEqual(d.alcohol, 50)

    def test_guards_skip_write_and_leave_alcohol_untouched(self):
        # flag false
        c = self.ctx(20)
        d = self.drink(c, alcohol=7, count=2, follows=False)
        self.assertFalse(probe.follows_bartender_alcohol(c, d))
        self.assertEqual(d.alcohol, 7)
        # outer != ctx
        c = self.ctx(20)
        d = self.drink(c, alcohol=7, count=2, outer=object())
        self.assertFalse(probe.follows_bartender_alcohol(c, d))
        self.assertEqual(d.alcohol, 7)
        # no bartender
        c = self.ctx(20)
        c.bartender = None
        d = self.drink(c, alcohol=7, count=2)
        self.assertFalse(probe.follows_bartender_alcohol(c, d))
        self.assertEqual(d.alcohol, 7)
        # no DrinkerStatus
        c = self.ctx(20)
        c.bartender.drinker_status = None
        d = self.drink(c, alcohol=7, count=2)
        self.assertFalse(probe.follows_bartender_alcohol(c, d))
        self.assertEqual(d.alcohol, 7)
        # null drink
        self.assertFalse(probe.follows_bartender_alcohol(self.ctx(20), None))

    def test_snapshot_ignored_when_bartender_missing(self):
        c = self.ctx(20, snapshot=10)
        c.bartender = None
        d = self.drink(c, alcohol=7)
        self.assertFalse(probe.follows_bartender_alcohol(c, d))
        self.assertEqual(d.alcohol, 7)


class RuntimeCopyTests(unittest.TestCase):
    """0x144df2a60 DuplicateRuntimeDrink + Blessing doubling pre-step."""

    @staticmethod
    def ctx(blessings=None):
        c = probe.ProbeCtx(
            bartender=probe.ProbeBartender(
                drinker_status=probe.ProbeFamState(alcohol_current=50, alcohol_max=100)
            ),
            blessing_counts=dict(blessings or {}),
            next_internal_id=0,
        )
        return c

    def test_null_template(self):
        c = self.ctx()
        self.assertIsNone(probe.duplicate_runtime_drink(c, None))
        self.assertEqual(c.next_internal_id, 0)

    def test_copy_ids_increment_and_template_untouched(self):
        c = self.ctx({10: 2})
        tmpl = probe.ProbeDrink(drink_id=10, alcohol=1, applied_blessing_count=0)
        c1 = probe.duplicate_runtime_drink(c, tmpl)
        c2 = probe.duplicate_runtime_drink(c, tmpl)
        self.assertEqual((c1.internal_id, c2.internal_id), (0, 1))
        self.assertEqual(c.next_internal_id, 2)
        self.assertEqual(c1.alcohol, 4)
        self.assertEqual(c1.applied_blessing_count, 2)
        self.assertEqual(tmpl.alcohol, 1)
        self.assertEqual(tmpl.applied_blessing_count, 0)
        self.assertIs(c1.outer, c)

    def test_missing_blessing_key_means_zero(self):
        c = self.ctx()
        tmpl = probe.ProbeDrink(drink_id=10, alcohol=3, applied_blessing_count=0)
        cp = probe.duplicate_runtime_drink(c, tmpl)
        self.assertEqual((cp.alcohol, cp.applied_blessing_count), (3, 0))

    def test_doubling_stops_at_map_count_and_clamps_per_step(self):
        cases = [
            ({10: 2}, 10, 1, 0, 4, 2),
            ({10: 2}, 10, 5, 1, 10, 2),
            ({10: 20}, 10, 1, 0, 99, 16),
            ({10: 2}, 10, -10, 0, -40, 2),
            ({10: 2}, 10, -60, 0, -99, 2),
            ({10: 5}, 10, 30, 2, 99, 5),
            ({10: 3}, 10, 7, 4, 7, 4),  # template count above target
            ({10: -1}, 10, 7, 1, 7, 1),  # negative map count -> target negative
            ({10: 0}, 10, 7, 0, 7, 0),
            ({10: 16}, 10, 1, 0, 99, 16),
        ]
        for bmap, did, alc, cnt, exp_alc, exp_cnt in cases:
            c = self.ctx(bmap)
            tmpl = probe.ProbeDrink(drink_id=did, alcohol=alc, applied_blessing_count=cnt)
            cp = probe.duplicate_runtime_drink(c, tmpl)
            self.assertEqual(cp.alcohol, exp_alc, f"map={bmap} alc={alc} cnt={cnt}")
            self.assertEqual(cp.applied_blessing_count, exp_cnt, f"map={bmap} alc={alc} cnt={cnt}")
            self.assertEqual((tmpl.alcohol, tmpl.applied_blessing_count), (alc, cnt))

    def test_combined_0120_flow(self):
        """Cooked DA_Drink_0120 + DA_FamSkillItem_0006 with Halve active."""
        drink_props = _asset_props(DRINKS_PATH, "DA_Drink_0120")
        skill_props = _asset_props(FAM_SKILLS_PATH, "DA_FamSkillItem_0006")
        self.assertEqual(drink_props["DrinkID"], 120)
        self.assertEqual(drink_props["Alcohol"], 1)
        self.assertIs(drink_props["bAlcoholFollowsBartender"], True)
        self.assertIs(drink_props["bIsSpecial"], True)
        self.assertIs(drink_props["bDrawOnlyByTransform"], True)
        self.assertEqual(drink_props.get("AppliedBlessingCount", 0), 0)
        self.assertEqual(skill_props["RequiredFamAlcoholPercent"], 50)

        c = self.ctx({120: 2})
        # Halve 50 -> 25 post-halve snapshot.
        probe.halve_ability_activate(c, "halve#1")
        self.assertEqual(c.snapshot_value, 25)
        tmpl = probe.ProbeDrink(
            drink_id=drink_props["DrinkID"],
            alcohol=drink_props["Alcohol"],
            applied_blessing_count=drink_props.get("AppliedBlessingCount", 0),
            b_alcohol_follows_bartender=drink_props["bAlcoholFollowsBartender"],
        )
        cp = probe.duplicate_runtime_drink(c, tmpl)
        # Pre-step: template Alcohol 1 doubled twice -> 4, count 2.
        self.assertEqual((cp.alcohol, cp.applied_blessing_count), (4, 2))
        # Then consumer: clamp((1<<2) * snapshot 25) = 100 -> 99.
        self.assertTrue(probe.follows_bartender_alcohol(c, cp))
        self.assertEqual(cp.alcohol, 99)
        # Without snapshot and live cur 50: same 99 via 4*50=200 clamp.
        c2 = self.ctx({120: 2})
        cp2 = probe.duplicate_runtime_drink(c2, tmpl)
        probe.follows_bartender_alcohol(c2, cp2)
        self.assertEqual(cp2.alcohol, 99)
        # Live cur 10: pre-step keeps 4, consumer gives 4*10=40.
        c3 = probe.ProbeCtx(
            bartender=probe.ProbeBartender(
                drinker_status=probe.ProbeFamState(alcohol_current=10, alcohol_max=100)
            ),
            blessing_counts={120: 2},
        )
        cp3 = probe.duplicate_runtime_drink(c3, tmpl)
        self.assertEqual(cp3.alcohol, 4)
        probe.follows_bartender_alcohol(c3, cp3)
        self.assertEqual(cp3.alcohol, 40)
        # Rule 0006 gate at cur 50/max 100: 50*100 >= 50*100 -> true.
        rule = probe.ProbeFamRule(0, 50, [120])
        self.assertTrue(probe.fam_skill_gate(rule, [self._drink120()], 50, 100, False))
        self.assertFalse(probe.fam_skill_gate(rule, [self._drink120()], 49, 100, False))

    @staticmethod
    def _drink120():
        return probe.ProbeDrink(
            drink_id=120, is_enabled=True, is_special=True, draw_only_by_transform=True
        )

    def test_duplicate_outer_is_ctx_by_construction(self):
        # 0x144df2a60 passes outer=ctx to 0x1414efa90, so copy[+0x20]==ctx always
        # in this path; the doubling branch is therefore always entered.
        c = self.ctx({7: 1})
        cp = probe.duplicate_runtime_drink(c, probe.ProbeDrink(drink_id=7, alcohol=2))
        self.assertIs(cp.outer, c)
        self.assertEqual(cp.alcohol, 4)


class ShippingExeAnchorTests(unittest.TestCase):
    """Optional live check against the original shipping exe (never committed)."""

    @classmethod
    def setUpClass(cls):
        exe = os.environ.get("DG_ORIGINAL_EXE")
        cls.exe = Path(exe) if exe else probe.DEFAULT_EXE

    @unittest.skipUnless(
        (os.environ.get("DG_ORIGINAL_EXE") and Path(os.environ["DG_ORIGINAL_EXE"]).exists())
        or probe.DEFAULT_EXE.exists(),
        "original shipping exe not present (offline mode); static evidence tested above",
    )
    def test_exe_anchors_all_pass(self):
        verify = probe.verify_exe(self.exe)
        self.assertEqual(verify["sha256"], probe.EXE_SHA256)
        self.assertEqual(verify["size"], probe.EXE_SIZE)
        self.assertEqual(verify["checks_failed"], 0)
        self.assertEqual(verify["checks_total"], verify["checks_passed"])
        self.assertGreaterEqual(verify["checks_total"], 80)


if __name__ == "__main__":
    unittest.main(verbosity=2)
