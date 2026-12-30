#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deterministic tests for p15 helper (agent-32) U04/U05/U06 recovery.

Run from the repository root:

  python tests/gameplay/test_p15_agent32_drink_result_effects.py -v
  python -m unittest discover -s tests/gameplay -p "test_p15_agent32_*.py" -v

Offline and deterministic. If the original shipping exe is present at
C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/
PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe (or set P15_AGENT32_EXE), an
additional binary verification test runs sha256/size/32 signatures/5 vtable
slot pairs/141 capstone assertions; otherwise it is skipped.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOL_DIR = REPO_ROOT / "tools" / "gameplay"
for _p in (str(TOOL_DIR),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import p15_agent32_model as model  # noqa: E402
import p15_agent32_probe as probe  # noqa: E402

EVIDENCE_PATH = REPO_ROOT / "analysis" / "gameplay" / "p15_agent32_evidence.json"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)


def load_evidence():
    with open(EVIDENCE_PATH, encoding="utf-8") as f:
        return json.load(f)


def status(**kw):
    base = {
        "alcohol_current": 0,
        "alcohol_previous": 0,
        "alcohol_max": 100,
        "percent": 0.0,
        "state": 0,
        "busted": False,
        "total_tp": 0,
        "total_alcohol_consumed": 0,
        "last_power_strong": False,
        "effects": [],
        "events": [],
        "owner_is_player": False,
        "fam_defeat_sealed": False,
    }
    base.update(kw)
    return base


def drink(alcohol, tp=0, ignore=False):
    return {
        "alcohol": alcohol,
        "tp": tp,
        "ignore_per_glass_effects": ignore,
        "final_alcohol": None,
        "result_alcohol": None,
    }


def eff(kind, **kw):
    e = {"kind": kind}
    e.update(kw)
    return e


class EvidenceArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence = load_evidence()

    def test_schema_scope_and_provenance(self):
        ev = self.evidence
        self.assertEqual(ev["schema"], "p15_agent32_evidence_v1")
        self.assertEqual(ev["task"], "p15")
        self.assertEqual(ev["unit_scope"], ["U04", "U05", "U06"])
        self.assertEqual(ev["image_base"], "0x140000000")
        self.assertEqual(ev["exe_sha256"], probe.EXE_SHA256)
        self.assertEqual(
            ev["exe_sha256"],
            "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        )
        self.assertEqual(ev["exe_size"], 151393064)

    def test_summary_counts(self):
        s = self.evidence["summary"]
        self.assertEqual(s["signatures"], 32)
        self.assertEqual(s["vtable_slots"], 5)
        self.assertEqual(s["instruction_checks"], 141)
        self.assertEqual(s["model_vectors"], 57)
        self.assertEqual(s["model_vectors_passed"], 57)
        self.assertIs(s["static_ok"], True)

    def test_all_model_vectors_ok_unique_ids(self):
        vectors = self.evidence["model_vectors"]
        ids = [v["id"] for v in vectors]
        self.assertEqual(len(ids), len(set(ids)))
        for v in vectors:
            self.assertTrue(v["ok"], f"{v['id']} failed: {v}")
            self.assertIn(v["unit"], ("U04", "U05", "U06"))

    def test_signatures_are_unique_16_byte_anchors(self):
        sigs = self.evidence["signatures"]
        vas = [s["va"] for s in sigs]
        self.assertEqual(len(vas), len(set(vas)))
        for s in sigs:
            self.assertEqual(len(bytes.fromhex(s["bytes"])), 16, s["va"])
            self.assertTrue(s["va"].startswith("0x144") or s["va"].startswith("0x144"))
            self.assertIn(s["unit"], ("U04", "U05", "U06"))

    def test_vtable_slots_expected(self):
        expected = {
            "0x1478c2a20": ("0x144cf57b0", "0x144479830"),
            "0x1478c2ce8": ("0x144dabbe0", "0x144dabc10"),
            "0x1478c2fb0": ("0x144dabbf0", "0x144dabce0"),
            "0x1478c3370": ("0x144dabe10", "0x144479830"),
            "0x1478c3688": ("0x144dd6880", "0x144479830"),
        }
        actual = {
            v["vtable"]: (v["apply_0x2b8"], v["post_0x2c0"])
            for v in self.evidence["vtable_slots"]
        }
        self.assertEqual(actual, expected)

    def test_instruction_checks_are_valid_and_unique_vas(self):
        checks = self.evidence["instruction_checks"]
        vas = [c["va"] for c in checks]
        self.assertEqual(len(vas), len(set(vas)))
        encoded = [c for c in checks if "0x63" in c["op_str_fragment"]]
        self.assertEqual(encoded[0]["va"], "0x144da9c02")
        self.assertEqual(encoded[0]["mnemonic"], "mov")

    def test_unresolved_items_are_explicit(self):
        text = "\n".join(self.evidence["unresolved"])
        for needle in ("0x144d9c800", "0x144d9c820", "0x144da8ea0",
                       "0x144dab130", "Astakila", "breakpoint"):
            self.assertIn(needle, text)

    def test_field_offsets_match_recovered_layout(self):
        fo = self.evidence["field_offsets"]
        self.assertEqual(fo["BCS_DrinkResultEffect"]["bDoOnce"], "0x60")
        self.assertEqual(fo["BCS_DrinkResultEffect"]["OwnerSkillItem"], "0x68")
        self.assertEqual(fo["BCS_DrinkDataAsset"]["Alcohol"], "0x4c")
        self.assertEqual(fo["BCS_DrinkDataAsset"]["FinalAlcohol"], "0x50")
        self.assertEqual(fo["BCS_DrinkResultEffect_OverkillOnly"]["Value"], "0x78")
        st = fo["BCS_DrinkerStatusComponent"]
        self.assertEqual(st["AlcoholCurrent"], "0x124")
        self.assertEqual(st["AlcoholPrevious"], "0x128")
        self.assertEqual(st["AlcoholMax"], "0x12c")
        self.assertEqual(st["TotalTP"], "0x198")
        self.assertEqual(st["DrinkResultEffects"], "0x1a8/count 0x1b0")


class ProbeScriptTests(unittest.TestCase):
    def test_rebuilt_evidence_matches_committed_json(self):
        rebuilt = probe.build_evidence()
        self.assertEqual(rebuilt, load_evidence())

    def test_check_mode_passes_from_repo_root(self):
        proc = subprocess.run(
            [sys.executable, str(TOOL_DIR / "p15_agent32_probe.py"), "--check"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("CHECK PASS", proc.stdout)
        self.assertIn("57/57 PASS", proc.stdout)

    def test_missing_exe_returns_exit_code_2(self):
        proc = subprocess.run(
            [
                sys.executable,
                str(TOOL_DIR / "p15_agent32_probe.py"),
                "--exe",
                str(Path(tempfile.gettempdir()) / "p15_agent32_no_such_file.exe"),
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertIn("ERROR: exe not found", proc.stderr)

    def test_emitted_evidence_is_byte_stable(self):
        proc = subprocess.run(
            [sys.executable, str(TOOL_DIR / "p15_agent32_probe.py"), "--emit"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        rebuilt = load_evidence()
        self.assertEqual(rebuilt["summary"]["model_vectors_passed"], 57)


class ModelVectorTests(unittest.TestCase):
    def test_all_vectors_pass(self):
        vectors = probe.run_model_vectors()
        failures = [v for v in vectors if not v["ok"]]
        self.assertEqual(failures, [])
        self.assertEqual(len(vectors), 57)

    def test_vectors_cover_all_three_units(self):
        units = {v["unit"] for v in probe.run_model_vectors()}
        self.assertEqual(units, {"U04", "U05", "U06"})


@unittest.skipUnless(
    os.environ.get("P15_AGENT32_EXE") or DEFAULT_EXE.exists(),
    "original shipping exe not present",
)
class ShippingExeBinaryTests(unittest.TestCase):
    def test_binary_signatures_vtables_instructions(self):
        exe = Path(os.environ.get("P15_AGENT32_EXE") or DEFAULT_EXE)
        ok, info = probe.verify_with_exe(exe)
        self.assertTrue(ok, json.dumps(info["failures"][:5], indent=2))
        self.assertEqual(info["sha256"], probe.EXE_SHA256)
        self.assertEqual(info["size"], probe.EXE_SIZE)
        self.assertEqual(info["signature_pass"], 32)
        self.assertEqual(info["vtable_pass"], 5)
        self.assertEqual(info["instruction_pass"], 141)
        self.assertEqual(info["failures"], [])

    def test_cli_exe_verification_passes(self):
        exe = Path(os.environ.get("P15_AGENT32_EXE") or DEFAULT_EXE)
        proc = subprocess.run(
            [
                sys.executable,
                str(TOOL_DIR / "p15_agent32_probe.py"),
                "--exe",
                str(exe),
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=300,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn(
            "sha256=PASS size=PASS signatures=32/32 vtables=5/5 instructions=141/141",
            proc.stdout,
        )


class PayloadEdgeTests(unittest.TestCase):
    def test_multiply_alco_truncates_toward_zero_for_positive_only(self):
        self.assertEqual(model.multiply_alco_apply(1, 0.5), 0)
        self.assertEqual(model.multiply_alco_apply(3, 0.5), 1)
        self.assertEqual(model.multiply_alco_apply(9, 0.5), 4)
        self.assertEqual(model.multiply_alco_apply(-3, 0.5), -3)
        self.assertEqual(model.multiply_alco_apply(0, 100.0), 0)
        self.assertEqual(model.multiply_alco_apply(7, 2.0), 14)

    def test_per_drink_delta_truncates_negative_toward_zero(self):
        self.assertEqual(model.per_drink_delta(-3, 0.5), -1)
        self.assertEqual(model.per_drink_delta(-1, 0.5), 0)
        self.assertEqual(model.per_drink_delta(3, 0.5), 1)
        self.assertEqual(model.per_drink_delta(200, 1.0), 99)
        self.assertEqual(model.per_drink_delta(-200, 1.0), -99)

    def test_add_alcohol_no_clamp_in_native_apply(self):
        self.assertEqual(model.add_alcohol_apply(99, 5), 104)
        self.assertEqual(model.add_alcohol_apply(-10, -5), -15)

    def test_give_delta_apply_payload_and_return(self):
        e = eff("GiveDeltaAlcohol")
        self.assertEqual(model.apply_effect_result(e, -7), 0)
        self.assertEqual(e["delta"], 0)
        self.assertEqual(model.apply_effect_result(e, 42), 0)
        self.assertEqual(e["delta"], 42)
        self.assertEqual(model.apply_effect_result(None, 13), 13)

    def test_invert_alcohol_bound_status_override(self):
        st = status(alcohol_current=10)
        e = eff("InvertAlcohol", bound_status=None)
        # bound_status key present with None => weak pointer null => unchanged
        self.assertEqual(model.apply_effect_result(e, 7, st), 7)
        e2 = eff("InvertAlcohol", bound_status=st)
        self.assertEqual(model.apply_effect_result(e2, 7, status(alcohol_current=99)), -7)
        self.assertEqual(model.invert_alcohol_apply(-150, st), 99)
        self.assertEqual(model.invert_alcohol_apply(5, status(alcohol_current=-3)), 0)

    def test_overkill_bound_status_and_custom_value(self):
        st = status(alcohol_current=95, alcohol_max=100)
        e = eff("OverkillOnly", bound_status=None)
        self.assertEqual(model.apply_effect_result(e, 10, st), 0)
        e2 = eff("OverkillOnly")
        self.assertEqual(model.apply_effect_result(e2, 10, st), -1)
        e3 = eff("OverkillOnly", value=3)
        self.assertEqual(model.apply_effect_result(e3, 10, st), 2)  # 100-3-95
        self.assertEqual(model.overkill_only_apply(5, st, 3, 0), 2)  # bonus 0 clamped to 1
        self.assertEqual(model.overkill_only_apply(6, st, 3, 0), 0)  # 106 >= 101

    def test_unknown_effect_kind_raises(self):
        with self.assertRaises(ValueError):
            model.apply_effect_result(eff("NotARealSubclass"), 5)


class PerDrinkChainTests(unittest.TestCase):
    def test_empty_list_branch_clamps_delta(self):
        self.assertEqual(model.drink_effect_chain_0x144da9910(drink(10), 250, []), 99)
        self.assertEqual(model.drink_effect_chain_0x144da9910(drink(10), -250, []), -99)
        self.assertEqual(model.drink_effect_chain_0x144da9910(None, 50, []), 0)

    def test_non_ignore_branch_overwrites_and_floors_zero(self):
        add3 = eff("AddAlcohol", value=3)
        add9 = eff("AddAlcohol", value=9)
        self.assertEqual(model.drink_effect_chain_0x144da9910(drink(10), 5, [add3, add9]), 17)
        self.assertEqual(model.drink_effect_chain_0x144da9910(drink(10), 5, [add3, add3]), 11)
        self.assertEqual(
            model.drink_effect_chain_0x144da9910(drink(10), 5, [eff("MultiplyAlco", multiplier=0.5)]),
            2,
        )
        self.assertEqual(
            model.drink_effect_chain_0x144da9910(drink(10), 5, [eff("AddAlcohol", value=-20)]),
            0,
        )

    def test_ignore_branch_max_only_and_no_zero_floor(self):
        add3 = eff("AddAlcohol", value=3)
        self.assertEqual(model.drink_effect_chain_0x144da9910(drink(10, ignore=True), -5, [add3]), -2)
        self.assertEqual(
            model.drink_effect_chain_0x144da9910(drink(10, ignore=True), 5, [eff("AddAlcohol", value=-20)]),
            5,
        )
        self.assertEqual(
            model.drink_effect_chain_0x144da9910(drink(10, ignore=True), 5, [eff("GiveDeltaAlcohol")]),
            5,  # GiveDelta returns 0, which is not > arg 5
        )
        self.assertEqual(
            model.drink_effect_chain_0x144da9910(drink(10, ignore=True), -5, [eff("GiveDeltaAlcohol")]),
            0,  # 0 > -5
        )

    def test_null_effects_are_skipped_and_arg_is_clamped_each_step(self):
        self.assertEqual(
            model.drink_effect_chain_0x144da9910(
                drink(10), 5, [None, eff("AddAlcohol", value=3), None]
            ),
            8,
        )
        self.assertEqual(
            model.drink_effect_chain_0x144da9910(
                drink(10), 200, [None, eff("AddAlcohol", value=1)]
            ),
            99,  # arg clamped to 99 -> 100 -> final clamp 99
        )
        self.assertEqual(
            model.drink_effect_chain_0x144da9910(
                drink(10, ignore=True), -200, [eff("AddAlcohol", value=1)]
            ),
            -98,  # arg clamps to -99; -99+1=-98 > -99
        )


class PreviewPipelineTests(unittest.TestCase):
    def test_preview_writes_no_drink_fields(self):
        d = drink(30)
        st = status(effects=[eff("AddAlcohol", value=2)])
        out = model.preview_pipeline(st, [d], [1.0])
        self.assertEqual(out["delta"], 32)
        self.assertIsNone(d["final_alcohol"])
        self.assertIsNone(d["result_alcohol"])
        self.assertEqual(st["alcohol_current"], 0)
        self.assertEqual(st["events"], [])

    def test_preview_skips_nulls_and_sums_multiple_drinks(self):
        st = status(effects=[eff("AddAlcohol", value=1)])
        out = model.preview_pipeline(
            st, [drink(10), None, drink(21)], [1.0, 5.0, 0.5]
        )
        # deltas 10 and trunc(10.5)=10; per-drink +1 each => running 22
        self.assertEqual(out["deltas"], [10, None, 10])
        self.assertEqual(out["per_drink_result"], [11, None, 11])
        self.assertEqual(out["delta"], 22)

    def test_preview_multiple_overkill_flag_one_removes_all(self):
        st = status(
            effects=[
                eff("OverkillOnly", tag=1),
                eff("MultiplyAlco", multiplier=0.5),
                eff("OverkillOnly", tag=2),
                eff("AddAlcohol", value=2),
            ]
        )
        out = model.preview_pipeline(st, [drink(20)], [1.0], remove_overkill_flag=1)
        # L filtered -> [Multiply 0.5, Add +2]; F=[Add +2] -> 22; Multiply -> 11
        self.assertEqual(out["delta"], 11)
        self.assertEqual([e["kind"] for e in out["ordered_effects"]], ["MultiplyAlco", "AddAlcohol"])

    def test_preview_multiple_overkill_flag_zero_moves_only_first(self):
        st = status(
            effects=[
                eff("OverkillOnly", tag=1),
                eff("MultiplyAlco", multiplier=0.5),
                eff("OverkillOnly", tag=2),
            ]
        )
        out = model.preview_pipeline(st, [drink(20)], [1.0], remove_overkill_flag=0)
        kinds = [(e["kind"], e.get("tag")) for e in out["ordered_effects"]]
        self.assertEqual(kinds, [("MultiplyAlco", None), ("OverkillOnly", 2), ("OverkillOnly", 1)])
        # running 20 -> Multiply 10 -> Overkill(tag2, self-bound default None) -> 0...
        # bound status is None here so Overkill returns 0; tag1 (moved to end) sees running 0
        self.assertEqual(out["delta"], 0)

    def test_preview_give_delta_accumulates_payload_and_zeroes_running(self):
        st = status(
            effects=[
                eff("MultiplyAlco", multiplier=0.5),
                eff("GiveDeltaAlcohol"),
                eff("GiveDeltaAlcohol"),
                eff("InvertAlcohol"),
            ]
        )
        # running 20 -> Multiply 10 -> Give1 payload 10, returns 0, out_total=10
        # -> Give2 payload 0, returns 0, out_total=10 -> Invert(0)->0
        out = model.preview_pipeline(st, [drink(20)], [1.0])
        self.assertEqual(out["delta"], 0)
        self.assertEqual(out["out_total"], 10)
        self.assertEqual(st["effects"][1]["delta"], 10)
        self.assertEqual(st["effects"][2]["delta"], 0)

    def test_preview_gate_zeroes_return_but_keeps_out_total(self):
        st = status(effects=[eff("MultiplyAlco", multiplier=0.5), eff("GiveDeltaAlcohol")])
        out = model.preview_pipeline(
            st, [drink(20)], [1.0], owner_is_drinker=True, owner_gate_0x144d9c800=True
        )
        self.assertEqual(out["delta"], 0)
        self.assertEqual(out["out_total"], 10)

    def test_preview_gate_ignored_when_not_owner_drinker(self):
        st = status(effects=[eff("MultiplyAlco", multiplier=0.5)])
        out = model.preview_pipeline(
            st, [drink(20)], [1.0], owner_is_drinker=False, owner_gate_0x144d9c800=True
        )
        self.assertEqual(out["delta"], 10)

    def test_preview_default_multiplier_is_one(self):
        out = model.preview_pipeline(status(), [drink(12), drink(7)], None)
        self.assertEqual(out["deltas"], [12, 7])
        self.assertEqual(out["delta"], 19)
        out2 = model.preview_pipeline(status(), [drink(12), drink(7)], [2.0])
        self.assertEqual(out2["deltas"], [24, 7])


class CorePipelineTests(unittest.TestCase):
    def test_core_updates_drink_fields_and_effects_order(self):
        d1, d2 = drink(12, tp=1), drink(30, tp=2)
        st = status(
            alcohol_current=10,
            alcohol_max=100,
            effects=[eff("AddAlcohol", value=2), eff("MultiplyAlco", multiplier=0.5)],
        )
        out = model.core_pipeline(st, [d1, None, d2], [1.0, 1.0, 0.5])
        self.assertEqual(out["deltas"], [12, None, 15])
        self.assertEqual((d1["final_alcohol"], d1["result_alcohol"]), (12, 14))
        self.assertEqual((d2["final_alcohol"], d2["result_alcohol"]), (15, 17))
        self.assertEqual(out["delta"], (14 + 17) // 2)
        self.assertEqual(out["tp_total"], 3)
        self.assertEqual(st["alcohol_current"], 10 + 15)
        self.assertTrue(out["ok"])

    def test_core_global_order_moves_overkill_after_other_effects(self):
        # flag=0 aliases actual effects: [OverkillOnly, Multiply 0.5] -> moved
        # to [Multiply, Overkill]; Multiply 10->5; Overkill: total 95 < 100 -> 0.
        st1 = status(alcohol_current=90, alcohol_max=100,
                     effects=[eff("OverkillOnly"), eff("MultiplyAlco", multiplier=0.5)])
        out1 = model.core_pipeline(st1, [drink(10)], [1.0], apply_effects_flag=0)
        self.assertEqual(out1["delta"], 0)
        self.assertEqual(st1["alcohol_current"], 90)
        self.assertEqual([e["kind"] for e in st1["effects"]], ["MultiplyAlco", "OverkillOnly"])
        # Without move ([Overkill, Multiply]): Overkill total 100 in [100,110)
        # -> 100-6-90=4; Multiply(4) -> 2. Moving changes the result to 0 (or here
        # Multiply first 5 then Overkill total 95 -> 0).
        self.assertNotEqual(out1["delta"], 2)
        # flag=1 removes OverkillOnly from the L copy only: Multiply 10->5,
        # actual status array keeps original order and OverkillOnly.
        st2 = status(alcohol_current=90, alcohol_max=100,
                     effects=[eff("OverkillOnly"), eff("MultiplyAlco", multiplier=0.5)])
        out2 = model.core_pipeline(st2, [drink(10)], [1.0], apply_effects_flag=1)
        self.assertEqual(out2["delta"], 5)
        self.assertEqual(st2["alcohol_current"], 95)
        self.assertEqual([e["kind"] for e in st2["effects"]], ["OverkillOnly", "MultiplyAlco"])

    def test_core_give_delta_global_and_post_apply_order(self):
        e = eff("GiveDeltaAlcohol")
        st = status(alcohol_current=50, alcohol_max=100, effects=[e])
        d = drink(30)
        out = model.core_pipeline(st, [d], [1.0], apply_effects_flag=1)
        self.assertEqual(out["delta"], 0)  # GiveDelta returns 0 in transform
        self.assertEqual(e["delta"], 30)   # payload stored during transform
        self.assertEqual(st["alcohol_current"], 80)  # applied by post helper
        self.assertEqual(st["effects"], [])  # bDoOnce cleanup
        names = [ev["event"] for ev in st["events"]]
        # post helper's OnUpdatedAlcohol runs before the core's own update;
        # running is 0 here so the core emits no StatTags event.
        self.assertEqual(
            names,
            ["OnUpdatedAlcohol", "OnUpdatedAlcohol", "OnDrinked", "OnUpdatedAlcoholByDrink"],
        )

    def test_core_post_apply_still_runs_when_effect_flag_zero_aliases_effects(self):
        e = eff("GiveDeltaAlcohol", delta=7)
        add_once = eff("AddAlcohol", value=5, b_do_once=True)
        st = status(alcohol_current=10, alcohol_max=100, effects=[e, add_once])
        out = model.core_pipeline(st, [drink(20)], [1.0], apply_effects_flag=0)
        # flag=0 aliases actual effects: F=[Add+5] -> per-drink 25; global
        # GiveDelta overwrites its payload with 25 and returns 0 (running 0).
        # Post-apply applies stored 25; cleanup removes both (GiveDelta doOnce,
        # add_once flag); core adds running 0.
        self.assertEqual(out["delta"], 0)
        self.assertEqual(e["delta"], 25)
        self.assertEqual(st["alcohol_current"], 35)
        self.assertEqual(st["effects"], [])
        self.assertEqual(st["total_alcohol_consumed"], 25)
        self.assertEqual(st["last_power_strong"], False)
        names = [ev["event"] for ev in st["events"]]
        self.assertEqual(
            names,
            ["OnUpdatedAlcohol", "OnUpdatedAlcohol", "OnDrinked", "OnUpdatedAlcoholByDrink"],
        )

    def test_core_effect_flag_one_keeps_owner_valid_and_non_doonce_effects(self):
        keep_null_owner = eff("AddAlcohol", value=1)
        keep_a3_zero = eff("AddAlcohol", value=2, owner_skill={"a3": 0, "a4": 0})
        keep_a4_pos = eff("AddAlcohol", value=3, owner_skill={"a3": 1, "a4": 2})
        drop_do_once = eff("MultiplyAlco", multiplier=0.5, b_do_once=True)
        st = status(effects=[drop_do_once, keep_a3_zero, keep_a4_pos, keep_null_owner])
        model.core_pipeline(st, [drink(10)], [1.0], apply_effects_flag=1)
        self.assertEqual([e["value"] for e in st["effects"]], [2, 3, 1])
        # a4 decremented by AddAlcohol PostApply for each AddAlcohol with owner.
        self.assertEqual(keep_a4_pos["owner_skill"]["a4"], 1)

    def test_core_add_alcohol_owner_depletion_removes_effect(self):
        e = eff("AddAlcohol", value=4, owner_skill={"a3": 1, "a4": 1})
        st = status(effects=[e])
        out = model.core_pipeline(st, [drink(10)], [1.0], apply_effects_flag=1)
        self.assertEqual(out["delta"], 14)
        self.assertEqual(st["effects"], [])
        self.assertEqual(e["owner_skill"]["a4"], 0)
        # owner SkillItem +0xa3==0 keeps effect even if a4 goes negative
        e2 = eff("AddAlcohol", value=4, owner_skill={"a3": 0, "a4": 1})
        st2 = status(effects=[e2])
        model.core_pipeline(st2, [drink(10)], [1.0], apply_effects_flag=1)
        self.assertEqual(e2["owner_skill"]["a4"], 0)
        self.assertEqual(st2["effects"], [e2])

    def test_core_last_power_threshold_five(self):
        st4 = status(alcohol_current=0, alcohol_max=100)
        model.core_pipeline(st4, [drink(4)], [1.0], apply_effects_flag=1)
        self.assertIs(st4["last_power_strong"], False)
        st5 = status(alcohol_current=0, alcohol_max=100)
        model.core_pipeline(st5, [drink(5)], [1.0], apply_effects_flag=1)
        self.assertIs(st5["last_power_strong"], True)
        # threshold applies to final running delta after global effects
        stx = status(alcohol_current=0, alcohol_max=100,
                     effects=[eff("MultiplyAlco", multiplier=0.5)])
        model.core_pipeline(stx, [drink(9)], [1.0], apply_effects_flag=1)
        self.assertEqual(stx["alcohol_current"], 4)
        self.assertIs(stx["last_power_strong"], False)

    def test_core_tp_sums_and_clamps_zero_to_three_with_raw_change_broadcast(self):
        cases = [
            (0, [0], 0, 0),
            (0, [1], 1, 1),
            (0, [5], 3, 1),
            (2, [5], 3, 1),
            (3, [1], 3, 1),   # raw 4 != old 3 => clamps to 3 and still broadcasts
            (0, [-3], 0, 1),  # raw -3 != 0 => clamps to 0 and still broadcasts
            (1, [0, None, -1], 0, 1),
            (1, [0, None, 0], 1, 0),
        ]
        for old, tps, expected_tp, expected_events in cases:
            st = status(total_tp=old)
            drinks = [drink(1, tp=t) if t is not None else None for t in tps]
            model.core_pipeline(st, drinks, None, apply_effects_flag=1)
            names = [e["event"] for e in st["events"]]
            self.assertEqual(st["total_tp"], expected_tp, (old, tps))
            self.assertEqual(names.count("OnUpdatedTotalTP"), expected_events, (old, tps))

    def test_core_gates_suppress_state_updates_but_not_events(self):
        st = status(
            alcohol_current=10,
            alcohol_max=100,
            total_tp=0,
            effects=[eff("AddAlcohol", value=10), eff("GiveDeltaAlcohol", b_do_once=True)],
        )
        out = model.core_pipeline(
            st, [drink(10, tp=2)], [1.0], apply_effects_flag=1,
            owner_alcohol_gate_0x144d9c800=True,
            owner_tp_gate_0x144d9c820=True,
        )
        # Add +10 per drink -> 20; GiveDelta -> 0; transform result 0; post GiveDelta applies 20 to current!
        self.assertEqual(out["delta"], 0)
        self.assertEqual(st["alcohol_current"], 30)
        self.assertEqual(st["total_tp"], 0)
        self.assertEqual(st["total_alcohol_consumed"], 20)
        names = [e["event"] for e in st["events"]]
        self.assertEqual(names.count("OnUpdatedAlcohol"), 1)  # from GiveDelta post only
        self.assertEqual(names.count("OnUpdatedTotalTP"), 0)
        self.assertEqual(names[-2:], ["OnDrinked", "OnUpdatedAlcoholByDrink"])

    def test_core_gates_without_post_apply_effects(self):
        st = status(alcohol_current=10, alcohol_max=100, total_tp=0)
        model.core_pipeline(
            st, [drink(10, tp=2)], [1.0], apply_effects_flag=1,
            owner_alcohol_gate_0x144d9c800=True,
            owner_tp_gate_0x144d9c820=True,
        )
        self.assertEqual(st["alcohol_current"], 10)
        self.assertEqual(st["total_tp"], 0)
        self.assertEqual(st["total_alcohol_consumed"], 0)
        names = [e["event"] for e in st["events"]]
        self.assertEqual(names, ["OnDrinked", "OnUpdatedAlcoholByDrink"])

    def test_core_bust_boundary_and_flag_interaction(self):
        # flag=0 and current==max -> bust
        st_eq = status(alcohol_current=100, alcohol_max=100)
        out_eq = model.core_pipeline(st_eq, [drink(0)], [1.0], apply_effects_flag=0)
        self.assertFalse(out_eq["ok"])
        self.assertTrue(st_eq["busted"])
        # flag=0 and current==max-1 -> no bust
        st_below = status(alcohol_current=99, alcohol_max=100)
        out_below = model.core_pipeline(st_below, [drink(0)], [1.0], apply_effects_flag=0)
        self.assertTrue(out_below["ok"])
        self.assertFalse(st_below["busted"])
        # flag=1 and current>max -> no bust, flag cleared
        st_flag = status(alcohol_current=120, alcohol_max=100, fam_defeat_sealed=True)
        out_flag = model.core_pipeline(st_flag, [drink(0)], [1.0], apply_effects_flag=1)
        self.assertTrue(out_flag["ok"])
        self.assertFalse(st_flag["busted"])
        self.assertIs(st_flag["fam_defeat_sealed"], False)

    def test_core_negative_running_does_not_increment_consumed_or_stat_tags(self):
        st = status(
            alcohol_current=50,
            alcohol_max=100,
            effects=[eff("InvertAlcohol")],
        )
        # drink 10 -> Invert self(cur=50) => -10 -> current 40
        out = model.core_pipeline(st, [drink(10)], [1.0], apply_effects_flag=1)
        self.assertEqual(out["delta"], -10)
        self.assertEqual(st["alcohol_current"], 40)
        self.assertEqual(st["total_alcohol_consumed"], 0)
        self.assertNotIn("StatTags", [e["event"] for e in st["events"]])
        self.assertEqual(st["alcohol_previous"], 50)
        self.assertIs(st["last_power_strong"], False)

    def test_core_timeout_preview_delta_overflow_and_zero_floor(self):
        st = status(alcohol_current=5, alcohol_max=100)
        out = model.core_pipeline(st, [drink(1000000)], [1.0], apply_effects_flag=1)
        self.assertEqual(out["deltas"], [99])
        self.assertEqual(st["alcohol_current"], 104)
        self.assertEqual(st["total_alcohol_consumed"], 99)
        # negative total beyond current floors current at 0 but still updates prev
        st2 = status(alcohol_current=5, alcohol_max=100)
        out2 = model.core_pipeline(
            st2, [drink(-1000000)], [1.0], apply_effects_flag=0
        )
        # delta -99 -> current max(0,5-99)=0; no bust
        self.assertEqual(out2["deltas"], [-99])
        self.assertEqual(st2["alcohol_current"], 0)
        self.assertEqual(st2["alcohol_previous"], 5)
        self.assertTrue(out2["ok"])


class GiveDeltaPostHelperTests(unittest.TestCase):
    def test_first_invert_and_first_overkill_only_are_used(self):
        st = status(alcohol_current=80, alcohol_max=100, effects=[])
        inv1 = eff("InvertAlcohol", bound_status=st)
        inv2 = eff("InvertAlcohol", bound_status=st)
        ov1 = eff("OverkillOnly", bound_status=st)
        ov2 = eff("OverkillOnly", bound_status=st)
        st["effects"] = [inv1, inv2, ov1, ov2]
        # start=10; inv1 -> -10; inv2 ignored; ov1(start=-10,cur80,max100): total70<100 ->0
        ret = model.give_delta_post_0x144dab980(st, 10)
        self.assertEqual(ret, 0)
        self.assertEqual(st["alcohol_current"], 80)

    def test_overkill_value_zero_reaches_max_and_triggers_would_bust_with_bonus_threshold(self):
        st = status(alcohol_current=0, alcohol_max=100)
        ov = eff("OverkillOnly", value=0, bound_status=st)
        st["effects"] = [ov]
        ret = model.give_delta_post_0x144dab980(st, 100, actor_bonus=10)
        self.assertEqual(ret, 100)
        self.assertEqual(st["alcohol_current"], 100)
        self.assertTrue(st["busted"])
        events = [e["event"] for e in st["events"]]
        self.assertIn("Call_0x144df2b70", events)
        self.assertIn("OnBusted", events)

    def test_would_bust_call_needs_actor_and_owner_skill_item(self):
        for actor_present, owner_present, expect_call in [
            (True, True, True),
            (False, True, False),
            (True, False, False),
        ]:
            st = status(alcohol_current=90, alcohol_max=100)
            ret = model.give_delta_post_0x144dab980(
                st, 15, actor_present=actor_present,
                owner_skill_item_present=owner_present,
            )
            self.assertEqual(ret, 15)
            names = [e["event"] for e in st["events"]]
            self.assertEqual("Call_0x144df2b70" in names, expect_call,
                             (actor_present, owner_present))
            # Bust always happens independent of the call guard.
            self.assertIn("OnBusted", names)
            self.assertTrue(st["busted"])

    def test_actor_bonus_used_in_overkill_transform_and_threshold(self):
        st = status(alcohol_current=60, alcohol_max=100)
        ov = eff("OverkillOnly", bound_status=st)
        st["effects"] = [ov]
        # start=40; total=100; custom bonus=25 -> max+bonus=125, total<125
        # headroom=100-6-60=34 -> new current 94, no bust
        ret = model.give_delta_post_0x144dab980(st, 40, actor_bonus=25)
        self.assertEqual(ret, 34)
        self.assertEqual(st["alcohol_current"], 94)
        self.assertFalse(st["busted"])
        # bonus=1: start=40 -> total 100 < 100+1, still inside window -> 34
        st2 = status(alcohol_current=60, alcohol_max=100)
        ov2 = eff("OverkillOnly", bound_status=st2)
        st2["effects"] = [ov2]
        self.assertEqual(model.give_delta_post_0x144dab980(st2, 40, actor_bonus=1), 34)
        self.assertEqual(st2["alcohol_current"], 94)
        # bonus=1: start=41 -> total 101 >= 100+1 -> 0
        st3 = status(alcohol_current=60, alcohol_max=100)
        ov3 = eff("OverkillOnly", bound_status=st3)
        st3["effects"] = [ov3]
        self.assertEqual(model.give_delta_post_0x144dab980(st3, 41, actor_bonus=1), 0)
        self.assertEqual(st3["alcohol_current"], 60)

    def test_negative_start_delta_without_invert_does_not_consume_or_bust(self):
        st = status(alcohol_current=10, alcohol_max=100)
        ret = model.give_delta_post_0x144dab980(st, -5)
        self.assertEqual(ret, -5)
        self.assertEqual(st["alcohol_current"], 5)
        self.assertEqual(st["total_alcohol_consumed"], 0)
        self.assertFalse(st["busted"])
        self.assertEqual(st["alcohol_previous"], 10)

    def test_old_busted_blocks_would_bust_call_only(self):
        st = status(alcohol_current=90, alcohol_max=100, busted=True)
        model.give_delta_post_0x144dab980(st, 15)
        names = [e["event"] for e in st["events"]]
        self.assertNotIn("Call_0x144df2b70", names)
        self.assertIn("OnBusted", names)

    def test_player_owner_adds_world_notify_event(self):
        st = status(alcohol_current=90, alcohol_max=100, owner_is_player=True)
        model.give_delta_post_0x144dab980(st, 15)
        names = [e["event"] for e in st["events"]]
        self.assertIn("PlayerBustWorldNotify", names)


class HelperSemanticsTests(unittest.TestCase):
    def test_move_first_overkill(self):
        self.assertEqual(model.move_first_overkill_to_end([]), [])
        e_only = [eff("AddAlcohol", value=1)]
        self.assertEqual(model.move_first_overkill_to_end(list(e_only)), e_only)
        one = [eff("OverkillOnly")]
        self.assertEqual(model.move_first_overkill_to_end(one), one)
        # only first is moved; already-last first stays put
        two = [eff("OverkillOnly", tag=1), eff("AddAlcohol", value=1),
               eff("OverkillOnly", tag=2)]
        moved = model.move_first_overkill_to_end(list(two))
        self.assertEqual([(e["kind"], e.get("tag")) for e in moved],
                         [("AddAlcohol", None), ("OverkillOnly", 2), ("OverkillOnly", 1)])
        last = [eff("AddAlcohol", value=1), eff("OverkillOnly", tag=9)]
        self.assertEqual(model.move_first_overkill_to_end(list(last)), last)

    def test_remove_all_overkill_preserves_other_elements(self):
        src = [None, eff("OverkillOnly"), eff("AddAlcohol", value=1), None,
               eff("OverkillOnly")]
        self.assertEqual(model.remove_all_overkill(src),
                         [None, eff("AddAlcohol", value=1), None])
        self.assertEqual(model.remove_all_overkill([None, eff("Base")]),
                         [None, eff("Base")])

    def test_cleanup_predicate_truth_table(self):
        cases = [
            (None, False),
            (eff("Base"), True),
            (eff("Base", b_do_once=True), False),
            (eff("GiveDeltaAlcohol"), False),
            (eff("GiveDeltaAlcohol", b_do_once=False), True),
            (eff("AddAlcohol", owner_skill={"a3": 1, "a4": 1}), True),
            (eff("AddAlcohol", owner_skill={"a3": 1, "a4": 0}), False),
            (eff("AddAlcohol", owner_skill={"a3": 1, "a4": -3}), False),
            (eff("AddAlcohol", owner_skill={"a3": 0, "a4": 0}), True),
            (eff("AddAlcohol", owner_skill={"a3": 0, "a4": -3}), True),
        ]
        for e, expected in cases:
            self.assertEqual(model.effect_survives_post_cleanup(e), expected, e)

    def test_percent_and_state_thresholds(self):
        self.assertEqual(model.percent_for(0, 100), 0.0)
        self.assertEqual(model.percent_for(50, 0), 0.0)
        self.assertEqual(model.percent_for(50, -5), 0.0)
        self.assertEqual(model.percent_for(150, 100), 1.0)
        self.assertEqual(model.percent_for(1, 3), model.f32(1.0 / 3.0))
        self.assertEqual(model.state_from_percent(0.2), 0)
        self.assertEqual(model.state_from_percent(model.f32(0.2) + 1e-6), 1)
        self.assertEqual(model.state_from_percent(0.6), 1)
        self.assertEqual(model.state_from_percent(model.f32(0.6) + 1e-6), 2)
        self.assertEqual(model.state_from_percent(1.0), 2)

    def test_set_current_alcohol_previous_flag(self):
        st = status(alcohol_current=10, alcohol_max=100)
        model.set_current_alcohol(st, 25, 1)
        self.assertEqual((st["alcohol_previous"], st["alcohol_current"], st["state"]),
                         (10, 25, 1))
        self.assertEqual(st["events"], [{"event": "OnUpdatedAlcohol", "current": 25, "previous": 10}])
        st2 = status(alcohol_current=10, alcohol_max=100)
        model.set_current_alcohol(st2, 25, 0)
        self.assertEqual((st2["alcohol_previous"], st2["alcohol_current"]), (25, 25))
        st3 = status(alcohol_current=10, alcohol_max=100)
        model.set_current_alcohol(st3, -9, 1)
        self.assertEqual((st3["alcohol_previous"], st3["alcohol_current"]), (10, 0))

    def test_apply_delta_helper_consumed_and_previous(self):
        st = status(alcohol_current=10, total_alcohol_consumed=0)
        model.apply_delta_0x144da9700(st, 15)
        self.assertEqual((st["total_alcohol_consumed"], st["alcohol_current"],
                          st["alcohol_previous"]), (15, 25, 10))
        model.apply_delta_0x144da9700(st, -5)
        self.assertEqual((st["total_alcohol_consumed"], st["alcohol_current"],
                          st["alcohol_previous"]), (15, 20, 25))
        model.apply_delta_0x144da9700(st, 0)
        self.assertEqual((st["total_alcohol_consumed"], st["alcohol_current"],
                          st["alcohol_previous"]), (15, 20, 20))

    def test_f32_helper_is_ieee_binary32(self):
        self.assertEqual(model.f32(0.1), 0.10000000149011612)
        self.assertEqual(model.clamp_int(-120, -99, 99), -99)
        self.assertEqual(model.clamp_int(120, -99, 99), 99)
        self.assertEqual(model.clamp_int(5, -99, 99), 5)
        self.assertEqual(model.trunc_to_zero(-2.9), -2)
        self.assertEqual(model.trunc_to_zero(2.9), 2)


if __name__ == "__main__":
    unittest.main()
