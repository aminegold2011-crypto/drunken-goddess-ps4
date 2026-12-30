#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline tests for the p15 agent-25 U19 residual helper slice.

Run from the repository root:

  python tests/gameplay/test_p15_agent25_u19.py -v
  python -m unittest tests.gameplay.test_p15_agent25_u19 -v

Only reads committed JSON/JSON-adjacent evidence and pure-stdlib Python; never
touches the shipping exe (the probe's --exe mode is tested with real bytes by
running `python tools/gameplay/p15_agent25_u19_probe.py --check --exe <exe>`).
"""
from __future__ import annotations

import copy
import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS = REPO_ROOT / "tools" / "gameplay"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import bar_rule_model as owner_model  # noqa: E402
import p15_agent25_u19_model as model  # noqa: E402
import p15_agent25_u19_probe as probe  # noqa: E402

VECTORS_PATH = TOOLS / "p15_agent25_u19_vectors.json"
EVIDENCE_PATH = REPO_ROOT / "analysis" / "gameplay" / "p15_agent25_u19_evidence.json"
BAR_VECTORS_PATH = REPO_ROOT / "analysis" / "gameplay" / "bar_rule_vectors.json"


def load_json(path: Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


VECTORS = load_json(VECTORS_PATH)
EVIDENCE = load_json(EVIDENCE_PATH)
VECTOR_FNS = {
    "fill_rank_required_alcohol": model.fill_rank_required_alcohol,
    "rank_need": model.rank_need,
    "rank_offset": model.rank_offset,
    "opened_glass_packed": model.opened_glass_packed,
    "reason8_fires": model.reason8_fires,
    "get_trick_use_coin_cost": model.get_trick_use_coin_cost,
    "restriction_scenario": model.restriction_scenario,
    "can_use_trick": model.can_use_trick,
}


class VectorTests(unittest.TestCase):
    def test_vector_file_metadata(self):
        self.assertEqual(VECTORS["schema"], "p15-agent25-u19-vectors-v1")
        self.assertEqual(VECTORS["task"], "p15")
        self.assertEqual(VECTORS["agent"], 25)
        self.assertEqual(VECTORS["count"], len(VECTORS["cases"]))
        self.assertEqual(len(VECTORS["cases"]), 116)
        ids = [c["id"] for c in VECTORS["cases"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_all_helper_vectors_pass(self):
        counts = {}
        for case in VECTORS["cases"]:
            fn = VECTOR_FNS[case["fn"]]
            got = fn(**case["args"])
            counts[case["fn"]] = counts.get(case["fn"], 0) + 1
            self.assertTrue(
                probe.values_equal(got, case["expect"]),
                "%s %s(%r) -> %r, expected %r"
                % (case["id"], case["fn"], case["args"], got, case["expect"]),
            )
        self.assertEqual(counts, {
            "fill_rank_required_alcohol": 19,
            "rank_need": 12,
            "rank_offset": 9,
            "opened_glass_packed": 6,
            "reason8_fires": 6,
            "get_trick_use_coin_cost": 5,
            "restriction_scenario": 14,
            "can_use_trick": 45,
        })

    def test_reason8_exact_predicate_vectors_exist(self):
        by_id = {c["id"]: c for c in VECTORS["cases"]}
        self.assertEqual(by_id["H047"]["expect"], False)  # no glass -> pass
        self.assertEqual(by_id["H048"]["expect"], True)   # all opened -> deny
        self.assertEqual(by_id["H050"]["expect"], False)  # one unopened -> pass
        self.assertEqual(by_id["H094"]["expect"], [False, 8])
        self.assertEqual(by_id["H095"]["expect"], [True, 0])
        self.assertEqual(by_id["H096"]["expect"], [True, 0])
        self.assertEqual(by_id["H124"]["expect"], [False, 8])  # reason 8 before rank

    def test_coin_cost_and_restriction_vectors_exist(self):
        by_id = {c["id"]: c for c in VECTORS["cases"]}
        self.assertEqual(by_id["H067"]["expect"], 4)  # 3.5 ties-even -> 4
        self.assertEqual(by_id["H068"]["expect"], 2)  # 2.5 ties-even -> 2
        self.assertEqual(by_id["H071"]["expect"]["final"]["restriction"]["RequiredAlcoholAddition"], 20)
        self.assertEqual(by_id["H072"]["expect"]["final"]["restriction"]["TrickUseCoinCost"], 100)
        self.assertEqual(by_id["H083"]["expect"]["results"][0]["applied"], False)
        self.assertEqual(by_id["H083"]["expect"]["results"][1]["applied"], True)

    def test_extreme_float_inputs(self):
        # cvtss2si out-of-range returns 0x80000000 (integer indefinite):
        out = model.fill_rank_required_alcohol([], 2147483647, True, False, 2147483647)
        # x = f32(f32(0.02 * 2147483647) * 2147483647) ~= 9.22e16 (finite f32,
        # outside int32 range) -> cvtss2si(-0.5 - x) = 0x80000000 -> sar 1 =
        # 0xc0000000 -> neg = 0x40000000.
        self.assertEqual(out, [0x40000000] * 4)
        # NaN weight in rank_need -> e = 0x80000000 >> 1 = 0xc0000000; subtraction wraps
        need = model.rank_need(10, float("nan"), 0, 0)
        self.assertIsInstance(need, int)

    def test_values_equal(self):
        self.assertTrue(probe.values_equal(1, 1))
        self.assertTrue(probe.values_equal(1.0, 1))
        self.assertFalse(probe.values_equal(True, 1))
        self.assertFalse(probe.values_equal(1, True))
        self.assertTrue(probe.values_equal([1.0, [2.0]], [1, [2]]))
        self.assertFalse(probe.values_equal([1], [1, 2]))
        self.assertFalse(probe.values_equal({"a": 1}, {"a": 1, "b": 2}))


class ModelBasicsTests(unittest.TestCase):
    def test_constants(self):
        self.assertEqual(model.EXE_SIZE, 151393064)
        self.assertEqual(len(model.EXE_SHA256), 64)
        self.assertEqual(model.F32_ONE, 1.0)
        self.assertEqual(model.F32_NEG_HALF, -0.5)
        self.assertAlmostEqual(model.F32_0_02, 0.02, places=7)
        self.assertEqual(model.default_restriction(), {
            "bRequirePlayerAlcoholAtLeastBartender": False,
            "RequiredAlcoholMultiplier": 1.0,
            "bLockToFirstUsedSkillItemID": False,
            "TrickUseCoinCost": 0,
            "RequiredAlcoholAddition": 0,
        })

    def test_restriction_normalization_roundtrip(self):
        r = model.normalize_restriction({
            "bRequirePlayerAlcoholAtLeastBartender": 1,
            "RequiredAlcoholMultiplier": 0.5,
            "TrickUseCoinCost": 0xFFFFFFFF,
        })
        self.assertIs(r["bRequirePlayerAlcoholAtLeastBartender"], True)
        self.assertEqual(r["RequiredAlcoholMultiplier"], 0.5)
        self.assertEqual(r["TrickUseCoinCost"], -1)
        self.assertEqual(r["bLockToFirstUsedSkillItemID"], False)

    def test_can_use_trick_reason_order_matrix(self):
        base_skill = {
            "a1": True, "a2": False, "sealed_130": False, "skill_id_34": 9,
            "rank_list_90": [], "required_alcohol_84": 40, "is_percent_88": False,
            "offset_mode_a0": False, "is_fam_skill_item_asset": False,
        }
        base_ms = {
            "glasses": [True], "player_status": {"cur_124": 0, "max_12c": 100},
            "fam_status": {"cur_124": 60}, "soul_entry_2bc": None,
            "restriction": {
                "bRequirePlayerAlcoholAtLeastBartender": True,
                "bLockToFirstUsedSkillItemID": True,
                "TrickUseCoinCost": 100,
            },
            "locked_id_48c": 5, "coin_spent_568": 0,
            "progress": {"coins_238": 0, "row_float_3c": 1.0}, "mult_39c": 1.0,
        }
        # 7 beats 8 beats 3 beats 4 beats 5 beats 6 beats allow
        ms = copy.deepcopy(base_ms)
        sk = dict(base_skill, sealed_130=True, a2=True)
        self.assertEqual(model.can_use_trick(ms, sk), [False, 7])
        sk["sealed_130"] = False
        self.assertEqual(model.can_use_trick(ms, sk), [False, 8])
        sk["a2"] = False
        self.assertEqual(model.can_use_trick(ms, sk), [False, 3])
        ms["player_status"]["cur_124"] = 40   # passes rank need 40, 40 < fam 60
        self.assertEqual(model.can_use_trick(ms, sk), [False, 4])
        ms["player_status"]["cur_124"] = 60   # fam ok, lock 5 != skill 9
        self.assertEqual(model.can_use_trick(ms, sk), [False, 5])
        ms["locked_id_48c"] = 9               # lock ok, coins 0 < cost 100
        self.assertEqual(model.can_use_trick(ms, sk), [False, 6])
        ms["progress"]["coins_238"] = 100
        self.assertEqual(model.can_use_trick(ms, sk), [True, 0])


class CrossModelTests(unittest.TestCase):
    def test_existing_u19_vectors_pass_in_owner_model(self):
        data = load_json(BAR_VECTORS_PATH)
        cases = [c for c in data["cases"] if c.get("unit") == "U19"]
        self.assertEqual(len(cases), 26)
        for case in cases:
            got = getattr(owner_model, case["fn"])(*case["args"])
            self.assertTrue(
                probe.values_equal(got, case["expect"]),
                "%s %s%r -> %r expected %r"
                % (case["id"], case["fn"], case["args"], got, case["expect"]),
            )

    def test_can_use_trick_matches_owner_gate_for_all_vectors(self):
        checked = 0
        for case in VECTORS["cases"]:
            if case["fn"] != "can_use_trick":
                continue
            raw = model.can_use_trick(**case["args"])
            abstract = model.to_abstract_gate_inputs(case["args"]["ms"], case["args"]["skill"])
            other = owner_model.trick_gate_reason(abstract)
            self.assertEqual(raw, other, case["id"])
            checked += 1
        self.assertEqual(checked, 45)

    def test_cross_model_deterministic_grid(self):
        skills = [
            None,
            {"a1": False}, {"a1": True, "sealed_130": True},
            {"a1": True, "a2": True}, {"a1": True, "required_alcohol_84": 12},
            {"a1": True, "required_alcohol_84": 60, "is_percent_88": True},
            {"a1": True, "rank_list_90": [10, 25], "required_alcohol_84": 3},
            {"a1": True, "rank_list_90": [10, 25], "offset_mode_a0": True},
            {"a1": True, "skill_id_34": 77},
        ]
        glasses_opts = [[], [True], [True, True], [False], [True, False], [False, False]]
        cur_opts = [0, 5, 19, 20, 25, 50, 90]
        fam_opts = [None, {"cur_124": 0}, {"cur_124": 20}]
        prog_opts = [None, {"coins_238": 0, "row_float_3c": 1.0},
                     {"coins_238": 49, "row_float_3c": 1.0},
                     {"coins_238": 50, "row_float_3c": 1.0},
                     {"coins_238": 99, "row_float_3c": 1.0},
                     {"coins_238": 100, "row_float_3c": 0.5},
                     {"coins_238": 250, "row_float_3c": 1.5}]
        restr_opts = [
            {},
            {"RequiredAlcoholAddition": 20},
            {"RequiredAlcoholMultiplier": 0.5},
            {"bRequirePlayerAlcoholAtLeastBartender": True},
            {"bLockToFirstUsedSkillItemID": True},
            {"TrickUseCoinCost": 100},
            {"bRequirePlayerAlcoholAtLeastBartender": True,
             "bLockToFirstUsedSkillItemID": True, "TrickUseCoinCost": 100},
        ]
        n = 0
        for sk in skills:
            for g in glasses_opts:
                for cur in cur_opts:
                    for fam in fam_opts:
                        for prog in prog_opts:
                            for restr in restr_opts:
                                ms = {
                                    "glasses": g,
                                    "player_status": {"cur_124": cur, "max_12c": 100},
                                    "fam_status": fam,
                                    "soul_entry_2bc": 5,
                                    "restriction": restr,
                                    "locked_id_48c": 77 if (cur % 2) else -1,
                                    "coin_spent_568": 10 if (cur % 3 == 0) else 0,
                                    "progress": prog,
                                    "mult_39c": 1.0,
                                }
                                raw = model.can_use_trick(ms, sk)
                                abstract = model.to_abstract_gate_inputs(ms, sk)
                                other = owner_model.trick_gate_reason(abstract)
                                self.assertEqual(raw, other, (sk, ms))
                                n += 1
        self.assertGreater(n, 5000)

    def test_fill_matches_owner_rank_table_grid(self):
        rank_lists = [[], [7], [12, 25], [15, 5, -3, 20], [-50, 5, -200, 50],
                      [10, 20, 30, 40], [1000, 2000, 3000, 4000]]
        reqs = [-7, 0, 7, 35, 53]
        maxes = [-10, 0, 1, 33, 100]
        n = 0
        for rl in rank_lists:
            for req in reqs:
                for pct in (False, True):
                    for mode in ("", "OffsetFromAlcoholMax"):
                        for mx in maxes:
                            got = model.fill_rank_required_alcohol(
                                rl, req, pct, mode == "OffsetFromAlcoholMax", mx)
                            want = owner_model.rank_table(rl, mode, req, pct, mx)
                            self.assertEqual(got, want, (rl, req, pct, mode, mx))
                            n += 1
        self.assertGreater(n, 600)

    def test_owner_rank_table_overflow_gap_documented(self):
        # Exe 0x144dcfd10: lea eax,[r8+r10]; test eax,eax; cmovs r8d,r9d(0)
        # -> 2147483640 + 33 wraps to negative int32 and clamps to 0.
        rl = [2147483640, 5, 5, 5]
        got = model.fill_rank_required_alcohol(rl, 0, False, True, 33)
        self.assertEqual(got, [0, 38, 38, 38])
        owner = owner_model.rank_table(rl, "OffsetFromAlcoholMax", 0, False, 33)
        # Known divergence in the owner model (no int32 wrap on v + mx); the
        # helper model follows the exe and the report flags the owner patch.
        self.assertEqual(owner, [2147483673, 2147483673, 2147483673, 2147483673])

    def test_rank_need_matches_owner_grid(self):
        weights = [0.0, 0.25, 0.3, 0.5, 1.0, 1.5, 2.0]
        n = 0
        for t in (0, 1, 7, 14, 15, 53, 99):
            for w in weights:
                for base_i in (-20, 0, 5, 100):
                    for off in (-25, -1, 0, 1, 3, 100):
                        got = model.rank_need(t, w, base_i, off)
                        want = owner_model._rank_need(base_i, w, t, off)
                        self.assertEqual(got, want, (t, w, base_i, off))
                        n += 1
        self.assertGreater(n, 1000)

    def test_coin_cost_matches_owner_grid(self):
        n = 0
        for count in (-5, 0, 1, 2, 5, 7, 10, 33, 100):
            for mult in ("bad", 0.0, 0.33, 0.5, 1.0, 1.5, -2.0, float("nan")):
                for row in (0.0, 0.5, 1.0, 1.25, 1.5, -1.0):
                    got = model.get_trick_use_coin_cost(count, mult, row)
                    want = owner_model.coin_cost(count, mult, row)
                    self.assertEqual(got, want, (count, mult, row))
                    n += 1
        self.assertGreater(n, 400)


class EvidenceTests(unittest.TestCase):
    def test_evidence_structure(self):
        probe.verify_evidence_structure(EVIDENCE)
        self.assertEqual(EVIDENCE["schema"], "p15-agent25-u19-evidence-v1")
        self.assertEqual(EVIDENCE["task"], "p15")
        self.assertEqual(EVIDENCE["agent"], 25)

    def test_exe_identity_recorded(self):
        exe = EVIDENCE["exe"]
        self.assertEqual(exe["sha256"], model.EXE_SHA256)
        self.assertEqual(exe["size"], model.EXE_SIZE)
        self.assertEqual(exe["image_base"], "0x140000000")
        self.assertEqual(exe["relative_path"],
                         "Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
        self.assertEqual(len(exe["pe_sections"]), 8)

    def test_instruction_counts_and_groups(self):
        groups = {}
        for e in EVIDENCE["instructions"]:
            groups[e["group"]] = groups.get(e["group"], 0) + 1
        self.assertEqual(len(EVIDENCE["instructions"]), 199)
        self.assertEqual(groups, {
            "can_use_trick": 49,
            "opened_glass": 39,
            "rank_fill": 24,
            "rank_need": 7,
            "rank_offset": 21,
            "coin_cost": 15,
            "restriction_set": 11,
            "restriction_clear": 10,
            "try_use_lock": 9,
            "class_registration": 8,
            "property": 6,
        })
        lea_entries = [e for e in EVIDENCE["instructions"] if "target_va" in e]
        self.assertEqual(len(lea_entries), 8)

    def test_constants_bytes(self):
        consts = {c["va"]: c for c in EVIDENCE["constants"]}
        self.assertEqual(set(consts), {"0x146926430", "0x146a81350", "0x146926338"})
        self.assertEqual(consts["0x146926430"]["bytes"], "000000bf")
        self.assertEqual(consts["0x146a81350"]["bytes"], "0ad7a33c")
        self.assertEqual(consts["0x146926338"]["bytes"], "0000803f")
        self.assertEqual(consts["0x146926338"]["float"], 1.0)

    def test_class_wide_strings(self):
        classes = {c["name"]: c for c in EVIDENCE["classes"]}
        self.assertEqual(set(classes), {
            "BCS_Glass", "BCS_FamSkillItemDataAsset", "BCS_SoulSubsystem",
            "BCS_PlayerProgressSubsystem", "BCS_MainGameStateAbility",
            "/Script/Bacchus",
        })
        self.assertEqual(classes["BCS_Glass"]["name_va"], "0x1479077f0")
        self.assertEqual(classes["/Script/Bacchus"]["name_va"], "0x1478458c0")
        raw = bytes.fromhex(classes["BCS_MainGameStateAbility"]["utf16_hex"])
        self.assertEqual(raw, "BCS_MainGameStateAbility\x00".encode("utf-16le"))

    def test_ufunction_table_entries(self):
        entries = {e["name"]: e for e in EVIDENCE["ufunction_table"]["entries"]}
        self.assertEqual(entries["CanUseTrick"]["exec_thunk_va"], "0x144d1ceb0")
        self.assertEqual(entries["CanUseTrick"]["table_va"], "0x1479158b0")
        self.assertEqual(entries["SetTrickUseRestriction"]["exec_thunk_va"], "0x144d29b90")
        self.assertEqual(entries["ClearTrickUseRestriction"]["exec_thunk_va"], "0x144d1d610")
        self.assertEqual(entries["GetTrickUseCoinCost"]["exec_thunk_va"], "0x144d21c80")
        self.assertEqual(EVIDENCE["ufunction_table"]["owner_class"],
                         "BCS_MainGameStateAbility")

    def test_property_records(self):
        props = {(p["struct"], p["field"]): p for p in EVIDENCE["property_records"]}
        self.assertEqual(len(props), 9)
        self.assertEqual(props[("BCS_Glass", "bIsOpenedToPlayer")]["offset"], "0x2ed")
        self.assertEqual(props[("BCS_Glass", "bIsOpenedToPlayer")]["setter_thunk_va"],
                         "0x144d0c580")
        self.assertEqual(props[("BCS_Glass", "bSelectableByScript")]["offset"], "0x2b0")
        self.assertEqual(props[("BCS_Glass", "bIsFocusing")]["offset"], "0x2ec")
        self.assertEqual(props[("BCS_Glass", "bIsKnownToPlayer")]["offset"], "0x2ee")
        self.assertEqual(props[("BCS_TrickUseRestriction",
                                 "bRequirePlayerAlcoholAtLeastBartender")]["setter_thunk_va"],
                         "0x144479ea0")
        self.assertEqual(props[("BCS_TrickUseRestriction",
                                 "bLockToFirstUsedSkillItemID")]["setter_thunk_va"],
                         "0x144478e90")
        self.assertEqual(props[("BCS_TrickUseRestriction", "RequiredAlcoholAddition")]["offset"],
                         "0x10")
        self.assertEqual(props[("BCS_TrickUseRestriction", "TrickUseCoinCost")]["offset"],
                         "0xc")

    def test_cdo_restrictions(self):
        cdo = EVIDENCE["cdo_restrictions"]
        self.assertEqual(set(cdo), {
            "GA_FamSkillEffect_BrainFog", "GA_FamSkillEffect_DevilEdict",
            "GA_FamSkillEffect_Restriction", "GA_FamSkillEffect_TrickTax",
        })
        self.assertEqual(cdo["GA_FamSkillEffect_BrainFog"]["Restriction"],
                         {"RequiredAlcoholAddition": 20})
        self.assertEqual(cdo["GA_FamSkillEffect_TrickTax"]["Restriction"],
                         {"TrickUseCoinCost": 100})
        self.assertEqual(cdo["GA_FamSkillEffect_DevilEdict"]["Restriction"],
                         {"bRequirePlayerAlcoholAtLeastBartender": True})
        self.assertEqual(cdo["GA_FamSkillEffect_Restriction"]["Restriction"],
                         {"bLockToFirstUsedSkillItemID": True})
        for name, entry in cdo.items():
            self.assertEqual(entry["functions"], [], name)

    def test_fam_item_mapping(self):
        fam = EVIDENCE["fam_item_reference"]
        items = fam["items"]
        self.assertEqual(items["BrainFog"]["asset"], "DA_FamSkillItem_0009")
        self.assertEqual(items["BrainFog"]["blueprint_names"],
                         ["GA_FamSkillEffect_BrainFog_C"])
        self.assertIn("20", items["BrainFog"]["localized_text_en"])
        self.assertEqual(items["TrickTax"]["asset"], "DA_FamSkillItem_0019")
        self.assertEqual(items["TrickTax"]["blueprint_names"],
                         ["GA_FamSkillEffect_TrickTax_C"])
        self.assertIn("coin", items["TrickTax"]["localized_text_en"].lower())
        self.assertEqual(fam["unreferenced_effect_classes"],
                         ["GA_FamSkillEffect_DevilEdict", "GA_FamSkillEffect_Restriction"])

    def test_semantics_section_present(self):
        sem = EVIDENCE["semantics"]
        for key in (
            "opened_glass_helper_0x144deed80",
            "coin_cost_0x144df1b70_and_scale_round_0x144decd20",
            "rank_offset_0x144dce9d0",
            "rank_fill_0x144dcfc10",
            "rank_need_0x144df1890",
            "can_use_trick_rank_gate",
            "restriction_struct",
            "set_trick_use_restriction",
            "clear_trick_use_restriction",
            "try_use_and_lock",
            "blueprint_restriction_wiring",
        ):
            self.assertIn(key, sem)
            self.assertIn("confirmed", sem[key])
        self.assertIn("reason8_predicate", sem["opened_glass_helper_0x144deed80"])
        self.assertIn("unresolved", sem["rank_offset_0x144dce9d0"])
        self.assertIn("unresolved", sem["try_use_and_lock"])
        self.assertIn("unresolved", sem["blueprint_restriction_wiring"])
        self.assertEqual(len(EVIDENCE["unresolved"]), 5)


class ProbeCliTests(unittest.TestCase):
    def test_probe_check_offline_passes(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = probe.main(["--check"])
        out = buf.getvalue()
        self.assertEqual(rc, 0, out)
        self.assertIn("[ok] helper vectors (p15_agent25_u19_model): 116/116 passed", out)
        self.assertIn("[ok] existing U19 vectors (bar_rule_model): 26/26 passed", out)
        self.assertIn("[ok] can_use_trick vs bar_rule_model.trick_gate_reason: 45/45 passed", out)
        self.assertIn("[ok] evidence structure + Blueprint CDO + fam item cross-checks", out)
        self.assertTrue(out.strip().endswith("PASS"))

    def test_lea_target_helper(self):
        # 48 8d 15 00 00 00 00 = lea rdx,[rip+0] at 0x1000 -> target 0x1007
        raw = bytes.fromhex("488d1500000000")
        self.assertEqual(probe._lea_target(0x1000, raw), 0x1007)
        with self.assertRaises(ValueError):
            probe._lea_target(0x1000, bytes.fromhex("90"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
