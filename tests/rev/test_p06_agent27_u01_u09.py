#!/usr/bin/env python3
"""Tests for p06 helper (agent-27) evidence: U01/U09 search-mode state machine.

Validates the committed derived evidence:
  analysis/rev/p06_agent27_u01_u09.json
produced by tools/rev/p06_agent27_probe.py from the original Windows shipping
exe (151,393,064 bytes, sha256 9c657b78...5aa082).

The tests are split into two layers:
  1. JSON-only checks (no exe, pefile, capstone or unicorn required): schema,
     static decode facts/property offsets, vector/assertion totals, and
     independent pure-Python models of the U09 formulas and U01 predicates
     cross-checked against the Unicorn vector outputs.
  2. Optional live re-execution of the probe's static `--check` mode when the
     original exe and probe dependencies are present on this machine.

Run from the repository root:
    python -m unittest tests.rev.test_p06_agent27_u01_u09 -v
or:
    python tests/rev/test_p06_agent27_u01_u09.py
"""
from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
EVIDENCE_JSON = REPO_ROOT / "analysis" / "rev" / "p06_agent27_u01_u09.json"
PROBE_PY = REPO_ROOT / "tools" / "rev" / "p06_agent27_probe.py"
DEFAULT_EXE = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"

F32 = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
F32_BITS = lambda x: struct.unpack("<I", struct.pack("<f", x))[0]


def trunc_div(a: int, b: int) -> int:
    """x86 IDIV semantics (truncate toward zero)."""
    q = abs(a) // abs(b)
    return -q if (a < 0) != (b < 0) else q


def model_on_update_alcohol(alc: int, cap: int, denom: int):
    """Independent model of OnUpdateAlcohol 0x144e20da0 formula.

    0x144e20e3e: eax = s32[status+0x124]; 0x144e20e44 cdq/idiv [asset+0x208]
    0x144e20e4b inc eax; 0x144e20e56 cmp eax, [asset+0x204]; cmovl
    0x144e20e5b mov eax,1; cmp ecx,eax; cmovg -> result = max(1,min(q,cap)).
    """
    q = trunc_div(alc, denom) + 1
    capped = cap if cap <= q else q  # cmovl: if q < cap, ecx = q
    val = capped if capped > 1 else 1
    return val


def model_update_alcohol_status(prev_current: int, prev_previous: int,
                                max_value: int, edx: int, r8b: int):
    """Independent model of UpdateAlcoholStatus 0x144dab010."""
    current = edx if edx > 0 else 0  # cmovg
    # 0x144dab016..0x144dab03d: previous is first set to the OLD current;
    # when r8b==0 it is then overwritten with the new clamped current.
    previous = prev_current if r8b else current
    if max_value > 0:
        ratio = F32(F32(float(current)) / F32(float(max_value)))
        if ratio > 1.0:  # minss with 1.0
            ratio = 1.0
        if ratio > F32(0.6):
            state = 2
        elif ratio > F32(0.2):
            state = 1
        else:
            state = 0
    else:
        ratio = 0.0
        state = 0
    return current, previous, ratio, state


class EvidenceJsonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with EVIDENCE_JSON.open("r", encoding="utf-8") as fh:
            cls.doc = json.load(fh)
        cls.vectors = cls.doc["vectors"]
        cls.by_id = {v["id"]: v for v in cls.vectors}
        cls.by_group = {}
        for v in cls.vectors:
            cls.by_group.setdefault(v["group"], []).append(v)

    def checks(self, vid):
        v = self.by_id[vid]
        self.assertTrue(v["passed"], f"vector {vid} failed: {v['failures']}")
        return {c["name"]: c["actual"] for c in v["checks"]}

    def test_schema_and_source_binary_identity(self):
        doc = self.doc
        self.assertEqual(doc["schema"], "p06_agent27_u01_u09_v1")
        self.assertIn("agent-27", doc["producer"])
        self.assertEqual(doc["scope"]["task"], "p06")
        facts = doc["static"]["facts"]
        sb = facts["source_binary"]
        self.assertEqual(sb["size"], EXE_SIZE)
        self.assertEqual(sb["sha256"], EXE_SHA256)
        self.assertEqual(sb["image_base"], "0x140000000")
        self.assertEqual(sb["entry_point"], "0x1467cb628")
        self.assertEqual([s["name"] for s in sb["sections"]][:3],
                         [".text", ".rdata", ".data"])
        self.assertIn("unicorn", facts["tool_versions"])
        self.assertIn("capstone", facts["tool_versions"])
        self.assertIn("pefile", facts["tool_versions"])

    def test_static_checks_all_passed(self):
        static = self.doc["static"]
        self.assertEqual(static["checks_total"], 99)
        self.assertEqual(static["checks_passed"], 99)
        self.assertEqual(len(static["checks"]), 99)
        for chk in static["checks"]:
            self.assertTrue(chk["passed"], chk)

    def test_key_instruction_byte_anchors(self):
        anchors = self.doc["static"]["facts"]["key_instruction_bytes"]
        self.assertEqual(len(anchors), 39)
        by_name = {a["name"]: a for a in anchors}
        for a in anchors:
            self.assertEqual(a["hex"], a["expected_hex"], a["name"])
            self.assertEqual(a["first_insn"]["va"], a["va"], a["name"])
            self.assertTrue(a["hex"].startswith(a["first_insn"]["bytes"]), a["name"])
        expected = {
            "Start f1f1 guard": (0x144E200FA, "80b9f101000000"),
            "Start f1f0 clear": (0x144E20111, "c681f001000000"),
            "Resume flags word": (0x144E1E22B, "66c787f00100000101"),
            "Resume clear f1_1": (0x144E1E30D, "4088b7f1010000"),
            "OnUpdate idiv": (0x144E20E45, "f7b908020000"),
            "Status state2": (0x144DAB072, "c683a001000002"),
            "Status state1": (0x144DAB084, "c683a001000001"),
        }
        for name, (va, hexbytes) in expected.items():
            self.assertEqual(by_name[name]["va"], hex(va), name)
            self.assertEqual(by_name[name]["hex"], hexbytes, name)

    def test_reflection_descriptor_counts_and_sources(self):
        refl = self.doc["static"]["facts"]["reflection_descriptors"]
        expected = {
            "BCS_SearchModeSubsystem": (20, 15,
                "0x1478faf90", "0x144d061c0"),
            "BCS_MainGameSubsystem": (62, 50,
                "0x1478e77d0", "0x144d01be0"),
            "BCS_MainGameRuleDataAsset": (60, 38,
                "0x1478e7960", "0x144d040b0"),
            "BCS_DrinkerStatusComponent": (31, 24,
                "0x1478a5250", "0x144ce8a90"),
            "BCS_Drinker": (4, 4, "0x1478aa500", "0x144ce7a90"),
            "BCS_Drinker_Player": (1, 1, "0x1478b4f50", "0x144ceb590"),
            "BCS_PlayerProgressSubsystem": (74, 63,
                "0x1478f6f40", "0x144cfba40"),
        }
        self.assertEqual(set(refl), set(expected))
        for name, (raw_slots, parsed, record_va, reg_va) in expected.items():
            d = refl[name]
            self.assertEqual(d["raw_property_slots_scanned"], raw_slots, name)
            self.assertEqual(d["offset_bearing_property_records"], parsed, name)
            self.assertEqual(len(d["properties"]), parsed, name)
            self.assertEqual(d["registration_record_va"], record_va, name)
            self.assertEqual(d["class_registration_func_va"], reg_va, name)

    def test_expected_function_addresses_and_hashes(self):
        funcs = self.doc["static"]["facts"]["functions"]
        expected = {
            "CanResumeFromSave": ("0x144e181a0", "0x144d1cd00"),
            "ResumeFromSave": ("0x144e1e040", "0x144d27630"),
            "Start": ("0x144e200f0", "0x144d2a550"),
            "ForceEndSearch": ("0x144e1a020", "0x144d1e130"),
            "SkipNextSearchCostReduction": ("0x144e200e0", "0x144d2a470"),
            "IsCanSearch": ("0x144d23670", None),
            "IsSkipping": ("0x144d240f0", None),
            "SetKeyItemDisplaysForceHidden": ("0x144e20080", "0x144d28ab0"),
            "SetPlayerInFamRoom": ("0x144e200d0", None),
            "SearchResumed": ("0x144d92880", None),
            "LoseSearch": ("0x144d92470", None),
            "CanResumeSearch": ("0x144d909e0", None),
            "OnUpdateAlcohol": ("0x144e20da0", None),
            "UpdateAlcoholStatus": ("0x144dab010", None),
            "ResolveGameRuleAsset": ("0x144e03a70", None),
            "ProgressSubsystem": ("0x144e1a2a0", None),
        }
        for name, (impl_va, wrapper_va) in expected.items():
            self.assertIn(name, funcs)
            self.assertEqual(funcs[name]["impl_va"], impl_va, name)
            self.assertEqual(funcs[name]["wrapper_va"], wrapper_va, name)
            self.assertTrue(funcs[name]["in_text"], name)
            self.assertEqual(len(funcs[name]["entry32_hex"]), 64, name)
            self.assertEqual(len(funcs[name]["entry32_sha256"]), 64, name)
        # Skip body is the exact 7-byte store; ForceEnd wrapper is a 5-byte jmp.
        consts = self.doc["static"]["facts"]["constants"]
        self.assertEqual(consts["func_0x144E200E0_skip"]["hex"], "c6815901000001c3")
        self.assertEqual(consts["func_0x144D909E0_canrem"]["hex"], "4883ec28e8975dfc")
        self.assertEqual(consts["demo_build_0x144480680"]["hex"], "32c0c3cc")

    def test_reflection_descriptor_offsets(self):
        refl = self.doc["static"]["facts"]["reflection_descriptors"]
        want = {
            "BCS_SearchModeSubsystem": {
                "MainGamePlayer": "0x68",
                "MaxSearchCount": "0x74",
                "CurrentCanSearchCount": "0x78",
                "OnSearchCountChanged": "0x80",
                "OnMaxSearchCountChanged": "0x90",
                "OnSearchExhausted": "0xa0",
            },
            "BCS_MainGameSubsystem": {
                "Player": "0xb0",
                "Bartender": "0xb8",
                "Board": "0x2a8",
                "MainGameRule": "0x2d0",
            },
            "BCS_MainGameRuleDataAsset": {
                "MaxSearchAvailableCount": "0x204",
                "SearchAvailableCountDenominator": "0x208",
            },
            "BCS_DrinkerStatusComponent": {
                "OnUpdatedAlcohol": "0xd0",
                "AlcoholCurrent": "0x124",
                "AlcoholPrevious": "0x128",
                "AlcoholMax": "0x12c",
                "AlcoholCurrentPercent": "0x130",
                "AlcoholState": "0x1a0",
            },
            "BCS_Drinker": {"DrinkerStatus": "0x340"},
            "BCS_PlayerProgressSubsystem": {
                "CurrentRound": "0x26c",
                "CurrentLevelWinCount": "0x274",
                "SaveData": "0x3d8",
            },
        }
        for cls_name, props in want.items():
            self.assertIn(cls_name, refl)
            prop_map = {p["name"]: p for p in refl[cls_name]["properties"]}
            for prop_name, off in props.items():
                self.assertIn(prop_name, prop_map, f"{cls_name}.{prop_name}")
                self.assertEqual(prop_map[prop_name]["offset"], off,
                                 f"{cls_name}.{prop_name}")
        self.assertIn("bIsWon", {p["name"] for p in refl["BCS_SearchModeSubsystem"]["properties"]})

    def test_constants_and_ftext_strings(self):
        facts = self.doc["static"]["facts"]
        consts = facts["constants"]
        self.assertEqual(consts["ratio_min_1_0"]["va"], "0x146926338")
        self.assertEqual(consts["ratio_min_1_0"]["f32"], 1.0)
        self.assertAlmostEqual(consts["alcohol_state_high_0_6"]["f32"], 0.6, places=6)
        self.assertAlmostEqual(consts["alcohol_state_low_0_2"]["f32"], 0.2, places=6)
        self.assertEqual(consts["alcohol_state_high_0_6"]["va"], "0x146A129CC")
        self.assertEqual(consts["alcohol_state_low_0_2"]["va"], "0x1469698A0")
        self.assertEqual(consts["ftext_SEARCH_COUNT"]["text"], "SEARCH_COUNT")
        self.assertEqual(consts["ftext_TOILET_SEARCH"]["text"], "TOILET_SEARCH")
        self.assertEqual(consts["fname_OnUpdateAlcohol"]["text"], "OnUpdateAlcohol")
        self.assertTrue(all(facts["string_and_constant_checks"].values()))

    def test_vector_and_assertion_totals(self):
        summary = self.doc["summary"]
        self.assertEqual(summary["vectors"], 85)
        self.assertEqual(summary["vectors_passed"], 85)
        self.assertEqual(summary["assertions"], 555)
        self.assertEqual(summary["assertions_passed"], 555)
        self.assertEqual(len(self.vectors), 85)
        total_checks = 0
        for vid, v in self.by_id.items():
            self.assertTrue(v["passed"], f"{vid} failed: {v['failures']}")
            self.assertEqual(v["failures"], [], vid)
            self.assertTrue(v["checks"], vid)
            for c in v["checks"]:
                self.assertTrue(c["passed"], f"{vid}.{c['name']}")
                self.assertEqual(c["actual"], c["expected"], f"{vid}.{c['name']}")
            total_checks += len(v["checks"])
        self.assertEqual(total_checks, 555)
        # Per-group counts must equal both the JSON summary and recomputation.
        groups = summary["groups"]
        self.assertEqual(set(groups), set(self.by_group))
        for gname, vecs in self.by_group.items():
            self.assertEqual(groups[gname]["vectors"], len(vecs), gname)
            self.assertEqual(groups[gname]["checks"], sum(len(v["checks"]) for v in vecs), gname)
            self.assertEqual(groups[gname]["passed"], groups[gname]["checks"], gname)
        # Every vector's stub boundaries are declared in the summary boundary set.
        declared = set(summary["stub_boundaries"])
        self.assertEqual(len(declared), summary["stub_boundary_count"])
        for v in self.vectors:
            for stub in v["stub_boundaries"]:
                self.assertIn(stub, declared, v["id"])
            self.assertEqual(v["stub_call_count"], len(v["calls"]), v["id"])

    # ---- U09 OnUpdateAlcohol model ----
    def test_onupdate_formula_vectors_against_model(self):
        seen = 0
        for v in self.by_group.get("U09_onupdate", []):
            if not v["id"].startswith("onupdate_formula_"):
                continue
            seen += 1
            inp = v["inputs"]
            self.assertEqual(v["entry_va"], "0x144e20da0")
            exp = model_on_update_alcohol(
                inp["alcohol_current"], inp["asset_204_max"], inp["asset_208_denominator"])
            ck = self.checks(v["id"])
            self.assertEqual(ck["sm74_final"], exp, v["id"])
            self.assertEqual(ck["sm78_final"], exp, v["id"])
            # Both 0x74 and 0x78 are overwritten with the same value.
            self.assertEqual(ck["sm74_final"], ck["sm78_final"], v["id"])
            # Broadcast ordering: +0x90 (max) first when old74 changed, then
            # +0x80 (current) when old78 changed.
            old74, old78 = inp["old74"], inp["old78"]
            expected_bcasts = []
            if old74 != exp:
                expected_bcasts.append((536871056, old74, exp))
            if old78 != exp:
                expected_bcasts.append((536871040, old78, exp))
            self.assertEqual(ck["broadcasts"], [list(x) for x in expected_bcasts], v["id"])
        self.assertEqual(seen, 9)

    def test_onupdate_guards_short_circuit(self):
        for v in self.by_group.get("U09_onupdate", []):
            if not (v["id"].startswith("onupdate_guard_") or
                    v["id"] in ("onupdate_weak_invalid", "onupdate_cfg_null", "onupdate_asset_null")):
                continue
            ck = self.checks(v["id"])
            # No formula writes / delegate broadcasts on any guard path.
            self.assertEqual(ck["sm74_final"], 9, v["id"])
            self.assertEqual(ck["sm78_final"], 9, v["id"])
            self.assertEqual(ck["broadcast_count"], 0, v["id"])
        # The two byte-guard paths (sm+0x1f2 / sm+0x213) return before any
        # weak-pointer service call.
        self.assertEqual(len(self.by_id["onupdate_guard_f1_2"]["calls"]), 0)
        self.assertEqual(len(self.by_id["onupdate_guard_213"]["calls"]), 0)

    # ---- U09 UpdateAlcoholStatus model ----
    def test_status_vectors_against_model(self):
        seen = 0
        for v in self.by_group.get("U09_status", []):
            seen += 1
            inp = v["inputs"]
            self.assertEqual(v["entry_va"], "0x144dab010")
            cur, prev, ratio, state = model_update_alcohol_status(
                inp["alcohol_current_before"], inp["alcohol_previous_before"],
                inp["alcohol_max"], inp["edx"], inp["r8b"])
            ck = self.checks(v["id"])
            self.assertEqual(ck["current"], cur, v["id"])
            self.assertEqual(ck["previous"], prev, v["id"])
            self.assertEqual(ck["percent_f32_bits"], F32_BITS(ratio), v["id"])
            self.assertEqual(ck["state"], state, v["id"])
            self.assertEqual(ck["broadcast_calls"], 1, v["id"])
            self.assertEqual(ck["weak_resolve_rcx"], 536871368, v["id"])
            self.assertEqual(ck["broadcast_owner"], inp["owner_pointer"], v["id"])
            self.assertEqual(ck["broadcast_delegate"], 536871120, v["id"])
        self.assertEqual(seen, 11)

    def test_status_threshold_boundaries(self):
        # Exact 1.0f thresholds and strict '>' comparisons as encoded by
        # comiss/jbe in the shipping body at 0x144dab061/0x144dab07b.
        cases = [
            (20, 100, 0), (21, 100, 1), (60, 100, 1), (61, 100, 2),
            (100, 100, 2), (150, 100, 2), (0, 100, 0),
        ]
        for edx, mx, exp_state in cases:
            _, _, _, got = model_update_alcohol_status(0, 0, mx, edx, 0)
            self.assertEqual(got, exp_state, (edx, mx))
        # max<=0 forces percent 0 and state 0 regardless of edx; r8b=1 keeps
        # the old current as previous rather than overwriting it.
        cur, prev, ratio, state = model_update_alcohol_status(10, 7, 0, 5, 1)
        self.assertEqual((cur, prev, ratio, state), (5, 10, 0.0, 0))

    # ---- U01 CanResumeFromSave / ResumeFromSave / Start / ForceEnd ----
    def test_canresume_model(self):
        for v in self.by_group.get("U01_canresume", []):
            if v["id"] == "canresume_wrapper_forward":
                continue
            inp = v["inputs"]
            expected = 1 if (inp["progress_present"] and inp["save_present"] and
                             inp["save_version"] >= 7 and inp["save_bInProgress"] != 0) else 0
            ck = self.checks(v["id"])
            self.assertEqual(ck["rax_bool"], expected, v["id"])
            # Body never consults vtable/flags beyond progress->save guard.
            self.assertEqual(ck["progress_calls"], 1, v["id"])

    def test_resume_round_and_rollback_contract(self):
        # Owner JSON correction: CurrentRound is always written as
        # progress->round + (save+0x281 == 0 ? 1 : 0); it is not conditional on
        # the old CurrentRound being zero.
        for vid in ("resume_happy_full", "resume_happy_not_won_level_inc",
                    "resume_happy_zero_arrays_no_broadcast"):
            inp = self.by_id[vid]["inputs"]
            ck = self.checks(vid)
            self.assertEqual(ck["progress_round_final"],
                             inp["round_value"] + (0 if inp["save_bWin"] else 1), vid)
            self.assertEqual(ck["progress_41c"], 0, vid)
            self.assertEqual(ck["progress_1b7"], 0, vid)
            # Second virtual sees f1f0=1 (set before Start), f1f1=0 (cleared
            # after Start returns), f1f2=1 (in-progress marker reset on success).
            self.assertEqual(ck["vtable_2e8_calls"], 2, vid)
            self.assertEqual(ck["vtable_call2_state"], [1, 1], vid)
            self.assertEqual(ck["final_f1"], 1, vid)
            self.assertEqual(ck["final_f1_1"], 0, vid)
            self.assertEqual(ck["final_f1_2"], 0, vid)
            self.assertEqual(len(ck["status_calls"]), 4, vid)
            self.assertEqual(ck["start_param3_r8b"], 0, vid)
            self.assertEqual(ck["start_param2_dl"], inp["save_bWin"], vid)
            self.assertEqual(ck["board_calls"], 1, vid)
            # Start is invoked with save+0x281; bartender level uses win_count.
            if inp["win_count"] and ck.get("bart_level_final") is not None:
                exp_level = max(1, inp["win_count"]) if inp["save_bWin"] else max(0, inp["win_count"]) + 1
                self.assertEqual(ck["bart_level_final"], exp_level, vid)
        no_players = self.checks("resume_happy_no_players")
        self.assertEqual(no_players["status_calls"], [])
        self.assertEqual(no_players["bart_helper_not_called"], 0)
        self.assertEqual(no_players["bart_setter_not_called"], 0)
        self.assertEqual(no_players["board_calls"], 1)
        self.assertEqual(no_players["board_args_nulls"], [0, 0, 0])
        rollback = self.checks("resume_vtable_second_busy_rollback")
        self.assertEqual(rollback["rax_bool"], 0)
        self.assertEqual(rollback["vtable_2e8_calls"], 2)
        self.assertEqual(rollback["sm74_restored"], 11)
        self.assertEqual(rollback["sm78_restored"], 22)
        self.assertEqual(rollback["f1_cleared"], 0)
        self.assertEqual(rollback["f1_1_cleared"], 0)
        self.assertEqual(rollback["f1_2_cleared"], 0)
        self.assertEqual(rollback["prestart_status_calls"],
                         [[536878848, 161, 0], [536880128, 178, 0]])
        self.assertEqual(rollback["post_board_status_not_called"], 2)
        self.assertEqual(rollback["broadcast_not_called"], 0)
        self.assertEqual(rollback["board_not_called"], 0)
        self.assertEqual(rollback["free_calls"], 2)
        # Start body is NOT what clears sm+0x1f1: Resume tilts it down after Start,
        # and on the second-virtual failure Start's earlier f1f0 clear is rolled back.
        first_virtual_guard = self.checks("resume_guard_vtable_busy")
        self.assertEqual(first_virtual_guard["vtable_2e8_calls"], 1)
        self.assertEqual(first_virtual_guard["array_alloc_calls"], 0)

    def test_resume_guard_vectors_make_no_mutations(self):
        for vid in ("resume_guard_progress_null", "resume_guard_save_null",
                    "resume_guard_version_6", "resume_guard_inprogress_0",
                    "resume_guard_vtable_busy"):
            ck = self.checks(vid)
            self.assertEqual(ck["rax_bool"], 0, vid)
            self.assertEqual(ck["array_alloc_calls"], 0, vid)
            self.assertEqual(ck["memcpy_calls"], 0, vid)
            self.assertEqual(ck["free_calls"], 0, vid)
            self.assertEqual(ck["start_not_called"], 0, vid)

    def test_start_contract(self):
        # When f1f1==0, Start clears f1f0 even if Param3!=0, stores Param3 in c8,
        # sets count=1 and returns via vtable+0x2f0 before world/OnUpdateAlcohol.
        ck = self.checks("start_f1f0_param3_true")
        self.assertEqual(ck["f1f0_cleared"], 0)
        self.assertEqual(ck["c8"], 1)
        self.assertEqual(ck["count78"], 1)
        self.assertEqual(ck["progress_not_called"], 0)
        self.assertEqual(ck["onupdate_not_called"], 0)
        # f1f1!=0 guard reads f1f0 unchanged and writes c8/count from Param3.
        guard = self.checks("start_guard_f1f1_param3_true")
        self.assertEqual(guard["f1f0_unchanged"], 5)
        self.assertEqual(guard["c8"], 1)
        self.assertEqual(guard["count78"], 1)
        self.assertEqual(guard["progress_not_called"], 0)
        self.assertEqual(guard["world_not_called"], 0)
        self.assertEqual(guard["onupdate_not_called"], 0)
        # Text selection: TOILET_SEARCH only when Param2==0; SEARCH_COUNT always
        # when text manager exists.
        tfalse = self.checks("start_happy_param2_false_texts_and_status")
        self.assertEqual(tfalse["text_literals"], ["SEARCH_COUNT", "TOILET_SEARCH"])
        self.assertEqual(tfalse["display_calls"], 2)
        self.assertEqual(tfalse["status_calls"], [[536876704, 0, 0]])
        ttrue = self.checks("start_happy_param2_true_only_search_count")
        self.assertEqual(ttrue["text_literals"], ["SEARCH_COUNT"])
        self.assertEqual(ttrue["display_calls"], 1)
        self.assertEqual(ttrue["status_not_called"], 0)
        # Delegate array cleanup: removes resolve==sm / null validity / keep==0
        # backwards, compacts with memmove + shrink, then broadcasts once.
        cleanup = self.checks("start_cleanup_remove_loop")
        self.assertEqual(cleanup["count_final"], 2)
        self.assertEqual(cleanup["entry0_kept"], [0x7000, 0x111])
        # Swap-with-tail removal: original tail entry (index 4) lands in slot 1.
        self.assertEqual(cleanup["entry1_kept_moved_from_index4"], [0x7004, 0x444])
        self.assertEqual(cleanup["shrink_new_counts"], [4, 3, 2])
        self.assertEqual(cleanup["memmove_calls"], 3)
        self.assertEqual(cleanup["final_delegate_broadcast"], 1)
        memmoves = [c for c in self.by_id["start_cleanup_remove_loop"]["calls"]
                    if c["stub"] == "memmove_0x1467d653b"]
        self.assertEqual([m["len"] for m in memmoves], [16, 16, 16])

    def test_forceend_contract(self):
        zero = self.checks("forceend_count_zero")
        self.assertEqual(zero["sm78_final"], 0)
        self.assertEqual(zero["broadcast_calls"], [])
        self.assertEqual(zero["tail_calls"], 0)
        neg = self.checks("forceend_count_negative")
        self.assertEqual(neg["sm78_final"], -3)
        self.assertEqual(neg["broadcast_calls"], [])
        self.assertEqual(neg["tail_calls"], 0)
        nullp = self.checks("forceend_positive_progress_null")
        self.assertEqual(nullp["sm78_final"], 0)
        self.assertEqual(len(nullp["broadcast_calls"]), 2)
        self.assertEqual(nullp["progress_getter_calls"], 1)
        self.assertEqual(nullp["tail_calls"], 0)
        tail = self.checks("forceend_positive_progress_tail")
        self.assertEqual(tail["sm78_final"], 0)
        self.assertEqual(tail["broadcast_calls"],
                         [[536871040, 5, 0], [536871072, 5, 0]])
        self.assertEqual(tail["progress_getter_calls"], 1)
        self.assertEqual(tail["tail_calls"], 1)

    def test_chobi_query_and_simple_predicates(self):
        self.assertEqual(self.checks("skip_body_sets_flag")["byte159_after"], 1)
        self.assertEqual(self.checks("iscansearch_positive")["result_byte"], 1)
        self.assertEqual(self.checks("iscansearch_zero")["result_byte"], 0)
        self.assertEqual(self.checks("isskipping_true")["result_byte"], 1)
        self.assertEqual(self.checks("isskipping_false")["result_byte"], 0)
        # SearchResumed reads sm+0x1f0; LoseSearch = (c8==0 && bIsWon==0);
        # CanResumeSearch = CanResumeFromSave(sm) (ChobiContext holder -> weak sm).
        self.assertEqual(self.checks("search_resumed_true")["rax_bool"], 1)
        self.assertEqual(self.checks("search_resumed_false")["rax_bool"], 0)
        self.assertEqual(self.checks("search_resumed_weak_null")["rax_bool"], 0)
        self.assertEqual(self.checks("lose_search_true")["rax_bool"], 1)
        self.assertEqual(self.checks("lose_search_c8_true")["rax_bool"], 0)
        self.assertEqual(self.checks("lose_search_won_true")["rax_bool"], 0)
        self.assertEqual(self.checks("lose_search_holder_null")["rax_bool"], 0)
        self.assertEqual(self.checks("can_resume_search_true")["rax_bool"], 1)
        self.assertEqual(self.checks("can_resume_search_guard_false")["rax_bool"], 0)
        self.assertEqual(self.checks("can_resume_search_holder_null")["rax_bool"], 0)
        self.assertEqual(self.checks("can_resume_search_weak_null")["rax_bool"], 0)
        # SetKeyItemDisplaysForceHidden: only refreshes when world exists and
        # world+0x18d bit 0x8 is clear.
        sk = self.checks("setkey_world_refresh")
        self.assertEqual(sk["refresh_calls"], 1)
        self.assertEqual(sk["byte15a_final"], 1)
        sk2 = self.checks("setkey_world_flag_bit8_set")
        self.assertEqual(sk2["refresh_calls"], 0)
        self.assertEqual(self.checks("setkey_world_null")["refresh_calls"], 0)
        self.assertEqual(self.checks("setkey_dl_zero_clears")["byte15a_final"], 0)


class ProbeStaticCheckTests(unittest.TestCase):
    """Optional live check: rerun the probe's static assertions if deps exist."""

    def test_probe_static_check_if_available(self):
        if not DEFAULT_EXE.exists():
            self.skipTest("original exe not present on this machine")
        for mod in ("pefile", "capstone", "unicorn"):
            try:
                __import__(mod)
            except Exception as exc:  # pragma: no cover - environment dependent
                self.skipTest(f"probe dependency {mod} unavailable: {exc}")
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        proc = subprocess.run(
            [sys.executable, str(PROBE_PY), "--check"],
            cwd=str(REPO_ROOT), env=env, capture_output=True, text=True, timeout=180)
        self.assertEqual(proc.returncode, 0, proc.stdout + "\n" + proc.stderr)
        self.assertIn("STATIC: 99/99", proc.stdout)
        self.assertIn("PASS exe_sha256 " + EXE_SHA256, proc.stdout)


if __name__ == "__main__":
    unittest.main()
