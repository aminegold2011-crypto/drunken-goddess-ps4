#!/usr/bin/env python3
"""Tests for p06 helper (agent-13) evidence:
  tools/rev/p06_agent13_emu.py -> analysis/rev/p06_agent13_emu_vectors.json
  tools/rev/p06_agent13_nogradient_check.py -> analysis/rev/p06_agent13_nogradient.json

The emulator vectors were produced by executing the shipping Windows exe bytes
under Unicorn; these tests validate the committed derived JSON and cross-check
the Draw/Build vectors against an independent pure-Python model of the recovered
rules.  They do NOT need the original exe to run.

Run from the repository root:
    python -m unittest tests.rev.test_p06_agent13_soul_award_draw -v
or:
    python tests/rev/test_p06_agent13_soul_award_draw.py
"""
from __future__ import annotations

import json
import math
import struct
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
EMU_JSON = REPO_ROOT / "analysis" / "rev" / "p06_agent13_emu_vectors.json"
NOGRAD_JSON = REPO_ROOT / "analysis" / "rev" / "p06_agent13_nogradient.json"
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064

MASK32 = 0xFFFFFFFF


def lcg_step(state: int) -> int:
    return (state * 0xBB38435 + 0x3619636B) & MASK32


def lcg_index(state: int, n: int) -> int:
    frac = struct.unpack("<f", struct.pack("<I", (state >> 9) | 0x3F800000))[0] - 1.0
    return int(math.floor(frac * n))


def pick_weighted_b(items, step):
    total = sum(max(0, sp.get("weight", 0)) for sp in items)
    if total <= 0:
        return None, items
    roll = step(total)
    chosen_i = None
    for i, sp in enumerate(items):
        w = max(0, sp.get("weight", 0))
        if roll < w:
            chosen_i = i
            break
        roll -= w
    if chosen_i is None:
        chosen_i = len(items) - 1
    return items[chosen_i], items[:chosen_i] + items[chosen_i + 1:]


def pick_grouped(items, step):
    groups = []
    for idx, sp in enumerate(items):
        key = sp.get("group_key", 0)
        grp = None
        if key != 0:
            for g in groups:
                if g["key"] == key:
                    grp = g
                    break
        if grp is None:
            grp = {"key": key, "members": [], "weight": 0}
            groups.append(grp)
        grp["members"].append(idx)
        w = max(0, sp.get("weight", 0))
        if w > grp["weight"]:
            grp["weight"] = w
    total = sum(g["weight"] for g in groups)
    if total <= 0:
        return None, items
    roll = step(total)
    chosen_g = None
    for g in groups:
        if roll < g["weight"]:
            chosen_g = g
            break
        roll -= g["weight"]
    if chosen_g is None:
        return None, items
    mi = step(len(chosen_g["members"])) if chosen_g["members"] else 0
    ai = chosen_g["members"][mi]
    return items[ai], items[:ai] + items[ai + 1:]


def model_draw(param3, seed, spots, level_bytes, limit, weight_cap, level, phase):
    """Independent oracle of DrawSearchAssignments 0x144e2c080."""
    state = seed
    recs = []
    assigned = set()

    def step(n):
        nonlocal state
        state = lcg_step(state)
        return lcg_index(state, n)

    for sp in spots:
        if not sp.get("enabled", 1):
            continue
        if sp.get("appearon_flag", 0) == 0 or not sp.get("appearon"):
            continue
        mode = sp.get("mode", 0)
        if mode == 0:
            ok = param3 != 0
        elif mode == 1:
            ok = (param3 ^ 1) != 0
        elif mode == 2:
            ok = True
        else:
            ok = False
        if not ok:
            continue
        if level < sp.get("min_level", 1) or phase < sp.get("min_phase", 1):
            continue
        if sp.get("stage_list") and level not in sp["stage_list"]:
            continue
        distinct = []
        for b in sp["appearon"]:
            if b != 0 and b not in distinct:
                distinct.append(b)
        if not distinct:
            continue
        idx = 0 if len(distinct) < 2 else step(len(distinct))
        recs.append({"byte": distinct[idx], "id": sp.get("obj_id", sp.get("id"))})
        assigned.add(distinct[idx])

    if param3 == 0:
        return recs, state

    lvl_bytes = []
    for b in level_bytes:
        if b != 0 and b not in assigned and b not in lvl_bytes:
            lvl_bytes.append(b)
    n = len(lvl_bytes)
    i = 0
    rem = n
    while i < n - 1:
        j = i + step(rem)
        lvl_bytes[i], lvl_bytes[j] = lvl_bytes[j], lvl_bytes[i]
        i += 1
        rem -= 1

    lim = max(0, min(limit, n))
    cap = max(0, min(weight_cap, 100))
    A, B = [], []
    for sp in spots:
        if not sp.get("enabled", 1):
            continue
        if sp.get("weight", 0) <= 0:
            continue
        if sp.get("appearon_flag", 0) != 0 or sp.get("appearon"):
            continue
        if sp.get("mode") not in (0, 2):
            continue
        if level < sp.get("min_level", 1) or phase < sp.get("min_phase", 1):
            continue
        if sp.get("stage_list") and level not in sp["stage_list"]:
            continue
        if sp.get("category", 0) == 0:
            A.append(sp)
        elif sp.get("category", 0) == 1:
            B.append(sp)

    for i in range(lim):
        if not A and not B:
            break
        roll = step(100)
        chosen = None
        if roll < cap:
            if A:
                chosen, A = pick_grouped(A, step)
            else:
                chosen, B = pick_weighted_b(B, step)
        else:
            if B:
                chosen, B = pick_weighted_b(B, step)
            elif A:
                chosen, A = pick_grouped(A, step)
        if chosen is None:
            break
        recs.append({"byte": lvl_bytes[i],
                     "id": chosen.get("obj_id", chosen.get("id"))})
    return recs, state


class TestEmuEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(EMU_JSON.read_text(encoding="utf-8"))
        cls.facts = cls.data["static_facts"]
        cls.vectors = cls.data["vectors"]

    def test_schema_identity_and_environment(self):
        self.assertEqual(self.data["schema"], "dgps4.rev.p06_agent13_emu_vectors/1")
        self.assertEqual(self.data["task"], "p06")
        self.assertEqual(self.facts["exe"]["sha256"], EXE_SHA256)
        self.assertEqual(self.facts["exe"]["size"], EXE_SIZE)
        self.assertTrue(self.facts["identity_ok"])
        self.assertIn("unicorn", self.data["environment"])
        for v in self.vectors["acquire_soul_vectors"]:
            self.assertEqual(v["entry"], "0x144e293e0")
        for v in self.vectors["eligibility_vectors"]:
            self.assertEqual(v["entry"], "0x144e2f600")
        for v in self.vectors["draw_assignment_vectors"]:
            self.assertEqual(v["entry"], "0x144e2c080")
        for v in self.vectors["build_search_vectors"]:
            self.assertEqual(v["entry"], "0x144e2a3f0")

    def test_acquire_success_rules(self):
        by_id = {v["id"]: v for v in self.vectors["acquire_soul_vectors"]}
        self.assertEqual(len(by_id), 17)

        v = by_id["acquire_01_success_round_and_broadcast"]
        o = v["outputs"]
        self.assertEqual(o["effective_required_coin_decision"], 125)  # 100 * 1.25
        self.assertEqual(o["coins_after"], 75)
        self.assertEqual(o["acquired_map_increment"], 1)
        self.assertEqual(o["recent_ids_after"], [0x1001])
        self.assertEqual(o["spawn_ids_after"], [0x1001])
        self.assertEqual(o["snapshot_take_calls"], 2)
        self.assertEqual(o["snapshot_diff_calls"], 1)
        self.assertEqual(len(o["broadcast_calls"]), 1)
        self.assertNotEqual(o["broadcast_calls"][0]["soul_ptr"], "NULL")
        self.assertEqual(len(o["set_coin_calls"]), 1)

        v = by_id["acquire_02_success_floor_33x1p5"]
        self.assertEqual(v["outputs"]["effective_required_coin_decision"], 49)
        self.assertEqual(v["outputs"]["coins_after"], 51)

        v = by_id["acquire_03_success_negative_rate_fallback"]
        self.assertEqual(v["outputs"]["effective_required_coin_decision"], 40)
        self.assertEqual(v["outputs"]["coins_after"], 60)

        v = by_id["acquire_16_infinite_rate_fallback"]
        self.assertEqual(v["outputs"]["effective_required_coin_decision"], 60)
        self.assertEqual(v["outputs"]["coins_after"], 40)

        v = by_id["acquire_15_huge_required_clamps_intmax"]
        self.assertEqual(v["outputs"]["effective_required_coin_decision"], 0x7FFFFFFF)
        self.assertEqual(v["outputs"]["coins_after"], 0)

        v = by_id["acquire_13_exact_coins_boundary"]
        self.assertEqual(v["outputs"]["coins_after"], 0)
        self.assertEqual(len(v["outputs"]["set_coin_calls"]), 1)

        v = by_id["acquire_14_zero_required_skips_setcoin"]
        # negative base clamps to 0; no SetCoin call so no decision recorded
        self.assertIsNone(v["outputs"]["effective_required_coin_decision"])
        self.assertEqual(v["outputs"]["coins_after"], 10)
        self.assertEqual(v["outputs"]["set_coin_calls"], [])
        self.assertEqual(v["outputs"]["acquired_map_increment"], 1)

        v = by_id["acquire_07_unique_ignores_acquired_map"]
        self.assertEqual(v["outputs"]["coins_after"], 40)
        self.assertEqual(v["outputs"]["acquired_map_increment"], 2)

        v = by_id["acquire_17_negative_acquired_count_not_rejected"]
        self.assertEqual(v["outputs"]["coins_after"], 40)
        self.assertEqual(v["outputs"]["acquired_map_increment"], -2)

        v = by_id["acquire_09_recent_cap_five"]
        self.assertEqual(v["outputs"]["recent_ids_after"], [1, 2, 3, 0x1008])
        v = by_id["acquire_10_recent_cap_truncates"]
        self.assertEqual(v["outputs"]["recent_ids_after"], [2, 3, 4, 5, 0x1009])

        v = by_id["acquire_11_spawn_gate_true_skips_append"]
        self.assertEqual(v["outputs"]["spawn_ids_after"], [])
        v = by_id["acquire_12_spawn_gate_false_appends_append"]
        self.assertEqual(v["outputs"]["spawn_ids_after"], [0x100B])

    def test_acquire_rejections_leave_state_untouched(self):
        by_id = {v["id"]: v for v in self.vectors["acquire_soul_vectors"]}
        for vid in ("acquire_04_reject_missing_soul",
                    "acquire_05_reject_disabled_soul",
                    "acquire_06_reject_already_acquired_nonunique",
                    "acquire_08_reject_insufficient_coins"):
            o = by_id[vid]["outputs"]
            self.assertEqual(o["set_coin_calls"], [], vid)
            self.assertEqual(o["coins_after"], by_id[vid]["inputs"]["coins_before"], vid)
            self.assertEqual(o["broadcast_calls"], [], vid)
            self.assertEqual(o["recent_ids_after"], [], vid)
            self.assertIsNone(o["acquired_map_increment"], vid)
            self.assertEqual(o["snapshot_take_calls"], 0, vid)
            self.assertIsNone(o["effective_required_coin_decision"], vid)

    def test_eligibility_vectors(self):
        vecs = self.vectors["eligibility_vectors"]
        self.assertEqual(len(vecs), 14)
        for v in vecs:
            self.assertEqual(v["observed_return_al"], v["expected_return_al"], v["id"])
            self.assertEqual(v["assertions"], "passed", v["id"])
        by_id = {v["id"]: v for v in vecs}
        self.assertEqual(by_id["elig_01_normal_pass"]["observed_return_al"], 1)
        self.assertEqual(by_id["elig_07_acquired_nonunique"]["observed_return_al"], 0)
        self.assertEqual(by_id["elig_08_acquired_unique_ignored"]["observed_return_al"], 1)
        self.assertEqual(by_id["elig_09_required_soul_missing"]["observed_return_al"], 0)
        self.assertEqual(by_id["elig_10_required_soul_present"]["observed_return_al"], 1)
        self.assertEqual(by_id["elig_14_final_level_flag_gate_nonzero"]["observed_return_al"], 0)

    def test_constants_and_lcg_sites(self):
        c = self.facts["constants"]
        self.assertAlmostEqual(c["default_multiplier_1f"]["value"], 1.0, places=6)
        self.assertEqual(c["default_multiplier_1f"]["raw"], "0000803f")
        self.assertAlmostEqual(c["max_required_double"]["value"], 2147483647.0)
        self.assertEqual(c["max_required_double"]["raw"], "0000c0ffffffdf41")
        self.assertAlmostEqual(c["hundred_f32"]["value"], 100.0)
        self.assertEqual(c["hundred_f32"]["raw"], "0000c842")
        self.assertEqual(self.facts["lcg_constants"]["mul"], "0xbb38435")
        self.assertEqual(self.facts["lcg_constants"]["add"], "0x3619636b")
        draw_sites = self.facts["draw_lcg_disassembly_sites"]
        pick_sites = self.facts["pick_lcg_disassembly_sites"]
        self.assertGreaterEqual(len(draw_sites), 8)
        self.assertGreaterEqual(len(pick_sites), 4)
        self.assertTrue(any("0x144e2c47a" in s for s in draw_sites))
        self.assertTrue(any("0x144e2c6a9" in s for s in draw_sites))
        self.assertTrue(any("0x144e2c9a8" in s for s in draw_sites))
        self.assertTrue(any("0x144e2ca38" in s for s in draw_sites))
        self.assertTrue(any("0x144e2fee6" in s for s in pick_sites))
        self.assertTrue(any("0x144e2ff4b" in s for s in pick_sites))

    def test_draw_vectors_match_independent_model(self):
        vecs = self.vectors["draw_assignment_vectors"]
        self.assertEqual(len(vecs), 7)
        for v in vecs:
            inp = v["inputs"]
            recs, state = model_draw(
                inp["param3_byte"], inp["seed_state"], inp["spots"],
                inp["level_data"]["bytes"], inp["level_data"]["limit"],
                inp["level_data"]["weight_cap"], inp["level"], inp["phase"])
            got = [(r["byte"], r["id"]) for r in v["output_records"]]
            exp = [(r["byte"], r["id"]) for r in recs]
            self.assertEqual(got, exp, v["id"])
            self.assertEqual(v["final_state"], state, v["id"])
            self.assertEqual(v["final_state_hex"], f"0x{state:08x}", v["id"])
            self.assertEqual(len(v["output_records"][0]["raw_hex"]), 24, v["id"])

    def test_draw_specific_rule_vectors(self):
        by_id = {v["id"]: v for v in self.vectors["draw_assignment_vectors"]}
        # mode matrix at param3=0: mode 1/2 accepted; mode 0/3 rejected
        got = [(r["byte"], r["id"]) for r in
               by_id["draw_01_mode_matrix_param3_zero"]["output_records"]]
        self.assertEqual(got, [(3, 0x11), (4, 0x13)])
        # weighted B only (weightCap 0, A empty)
        got = [(r["byte"], r["id"]) for r in
               by_id["draw_03_B_weighted_only"]["output_records"]]
        self.assertEqual(got, [(4, 0x31), (8, 0x32)])
        # B then A fallback at weightCap 0
        got = [(r["byte"], r["id"]) for r in
               by_id["draw_04_B_then_A_fallback"]["output_records"]]
        self.assertEqual(got, [(13, 0x43), (11, 0x41), (12, 0x42)])
        # clamps + eligibility filter: only 1 eligible A -> 1 record
        got = [(r["byte"], r["id"]) for r in
               by_id["draw_05_clamps_and_eligibility_filter"]["output_records"]]
        self.assertEqual(got, [(23, 0x51)])
        # grouped pick shared keys: group 7 max(10,30)=30, group 9=20
        got = [(r["byte"], r["id"]) for r in
               by_id["draw_07_grouped_pick_shared_keys"]["output_records"]]
        self.assertEqual(got, [(1, 0x72), (3, 0x73)])
        self.assertEqual(
            by_id["draw_07_grouped_pick_shared_keys"]["final_state"], 0x734B3F29)

    def test_build_static_facts(self):
        bi = self.facts["build_search_rand_import"]
        self.assertEqual(bi["call_site"], "0x144e2a418")
        self.assertEqual(bi["call_bytes"], "ff150a8aac01")
        self.assertEqual(bi["computed_iat_target"], "0x1468f2e28")
        self.assertTrue(bi["iat_slot_matches_import"])
        self.assertIsNotNone(bi["import"])
        self.assertEqual(bi["import"]["dll"], "api-ms-win-crt-utility-l1-1-0.dll")
        self.assertEqual(bi["import"]["symbol"], "rand")
        self.assertEqual(bi["import"]["iat_va"], "0x1468f2e28")
        self.assertEqual(bi["seed_pair_stack_offsets"], ["[rsp+0x90]", "[rsp+0x94]"])
        joined = "\n".join(bi["seed_copy_disassembly_144e2a418"])
        self.assertIn("mov dword ptr [rsp + 0x90], eax", joined)
        self.assertIn("mov dword ptr [rsp + 0x94], eax", joined)
        self.assertIn("call 0x144e2c080", joined)
        self.assertIn("lea r9, [rsp + 0x90]", joined)

        struct_facts = self.facts["build_search_structure"]
        self.assertEqual(struct_facts["out_record_stride_bytes"], 12)
        og = struct_facts["optional_init_global"]
        self.assertEqual(og["va"], "0x1489189c0")
        self.assertEqual(og["section"], ".data")
        self.assertTrue(og["zero_initialized_bss"])
        self.assertFalse(og["in_file_backed_raw"])
        self.assertIsNone(og["file_bytes_hex"])

        graph = {c["site"]: c for c in self.facts["build_search_call_graph"]}
        self.assertEqual(len(graph), 18)
        self.assertEqual(graph["0x144e2a418"]["target"], "IAT@0x1468f2e28")
        self.assertEqual(graph["0x144e2a43e"]["target"], "0x144e2c080")
        self.assertEqual(graph["0x144e2a486"]["target"], "0x144e291f0")
        self.assertEqual(graph["0x144e2a571"]["target"], "0x144e27e50")
        self.assertEqual(graph["0x144e2a5e0"]["target"], "0x144c67fe0")
        self.assertEqual(graph["0x144e2a643"]["target"], "0x144e30f80")
        self.assertEqual(graph["0x144e2a66d"]["target"], "0x144e33a40")
        self.assertEqual(len(self.facts["build_search_disassembly_144e2a3f0"]), 170)

    def test_rand_srand_seeding_chain(self):
        s = self.facts["rand_srand_seeding_chain"]
        self.assertEqual(s["rand_import"]["symbol"], "rand")
        self.assertEqual(s["rand_import"]["dll"], "api-ms-win-crt-utility-l1-1-0.dll")
        self.assertEqual(s["srand_import"]["symbol"], "srand")
        self.assertEqual(s["srand_import"]["iat_va"], "0x1468f2e40")
        self.assertEqual(s["qpc_import"]["symbol"], "QueryPerformanceCounter")
        self.assertEqual(s["qpc_import"]["dll"], "KERNEL32.dll")
        self.assertEqual(s["qpc_import"]["iat_va"], "0x1468f1b40")
        self.assertEqual(len(s["rand_iat_call_xrefs"]), 251)
        self.assertIn("0x144e2a418", s["rand_iat_call_xrefs"])
        self.assertEqual(s["srand_iat_call_xrefs"],
                         ["0x14132d52e", "0x144468878"])
        self.assertEqual(s["game_srand_call_site"], "0x144468878")
        self.assertEqual(s["fixed_seed_string"],
                         {"va": "0x147553c98", "text": "FixedSeed"})
        joined = "\n".join(s["seeding_disassembly_144468847"])
        self.assertIn("mov ebx, dword ptr [rbp - 0x78]", joined)
        self.assertIn("mov edi, dword ptr [rbp - 0x78]", joined)
        self.assertIn("mov ecx, ebx", joined)
        self.assertIn("call 0x1411a40c0", joined)
        self.assertIn("0x144468878", joined)

    def test_build_vectors(self):
        builts = {v["id"]: v for v in self.vectors["build_search_vectors"]}
        self.assertEqual(len(builts), 2)

        b1 = builts["build_01_wrapper_lifecycle_and_draw_seed"]
        self.assertEqual(b1["assertions"], "passed")
        o = b1["outputs"]
        self.assertTrue(o["return_is_out"])
        self.assertEqual(o["rand_calls"], 1)
        self.assertEqual(o["draw_capture_calls"], 1)
        self.assertEqual(o["draw_seed_pair_hex"], ["0x13572468", "0x13572468"])
        self.assertTrue(o["draw_seed_ptr_is_stack"])
        self.assertEqual(o["draw_args"],
                         {"rcx_is_this": True, "rdx_is_out": True, "r8_byte": 1})
        self.assertTrue(o["assignment_replaced"])
        self.assertNotEqual(o["prev_assignment_before"], "0x0")
        self.assertEqual(o["assignment_after"], o["finalize"]["assign"])
        self.assertEqual(o["finalize"]["count"], 3)
        self.assertEqual(o["finalize"]["values"],
                         ["0xabcd0081", "0xabcd0082", "0xabcd0083"])
        self.assertEqual(o["reapply"][0]["prev"], o["prev_assignment_before"])
        self.assertEqual(o["ref_add"], [o["prev_assignment_before"]])
        self.assertEqual(o["ref_release"], [o["prev_assignment_before"]])
        self.assertEqual(len(o["entry_inserts"]), 3)
        self.assertEqual([e["id"] for e in o["entry_inserts"]],
                         ["0x81", "0x82", "0x83"])
        self.assertEqual([m["key"] for m in o["map_lookups"]], [0x81, 0x82, 0x83])
        self.assertEqual(o["refresh_sources_calls"], 0)
        self.assertEqual(o["construct_calls"][0]["r8"], 0x40)

        b2 = builts["build_02_no_prev_demo_mismatch_null_map_values"]
        self.assertEqual(b2["assertions"], "passed")
        o = b2["outputs"]
        self.assertTrue(o["return_is_out"])
        self.assertEqual(o["rand_calls"], 1)
        self.assertEqual(o["draw_seed_pair_hex"], ["0x22222222", "0x22222222"])
        self.assertEqual(o["prev_assignment_before"], "0x0")
        self.assertEqual(o["ref_add"], [])
        self.assertEqual(o["reapply"], [])
        self.assertEqual(o["ref_release"], [])
        self.assertEqual(o["refresh_sources_calls"], 4)  # Draw entry + 3 loop records
        self.assertEqual(o["finalize"]["count"], 1)
        self.assertEqual(o["finalize"]["values"], ["0xabcd0091"])
        lookups = {m["key"]: m for m in o["map_lookups"]}
        self.assertEqual(lookups[0x91]["value"], "0xabcd0091")
        self.assertEqual(lookups[0x92]["value"], "0x0")
        self.assertIsNone(lookups[0x93]["value"])

    def test_build_vectors_records_match_model(self):
        for v in self.vectors["build_search_vectors"]:
            inp = v["inputs"]
            recs, _state = model_draw(
                inp["param3_byte"], inp["rand_value"], inp["spots"],
                inp["level_data"]["bytes"], inp["level_data"]["limit"],
                inp["level_data"]["weight_cap"], inp["level"], inp["phase"])
            got = [(r["byte"], r["id"]) for r in v["outputs"]["records"]]
            exp = [(r["byte"], r["id"]) for r in recs]
            self.assertEqual(got, exp, v["id"])

    def test_stub_boundaries_documented(self):
        joined = "\n".join(self.data["stub_boundaries"])
        self.assertIn("0x1411d0190", joined)
        self.assertIn("rand IAT 0x1468f2e28", joined)
        self.assertIn("0x144e291f0", joined)


class TestNoGradientEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(NOGRAD_JSON.read_text(encoding="utf-8"))

    def test_png_decode(self):
        d = self.data
        self.assertEqual(d["schema"], "dgps4.rev.p06_agent13_nogradient/1")
        png = d["png_decode"]
        self.assertEqual(png["file"]["bytes"], 99)
        self.assertEqual(
            png["file"]["sha256"],
            "11d671d5d086cae69529b514cf18059b3986ce21e9cc0e1b23d977989b2d424e")
        self.assertEqual(png["ihdr"]["width"], 512)
        self.assertEqual(png["ihdr"]["height"], 1)
        self.assertEqual(png["ihdr"]["bit_depth"], 8)
        self.assertEqual(png["ihdr"]["color_type_name"], "RGBA")
        self.assertEqual(png["sbit"], [8, 8, 8, 8])
        self.assertEqual(png["scanline_filter_types"], [1])
        self.assertTrue(png["opaque_white_all_pixels"])
        self.assertEqual(png["pixel_count"], 512)
        self.assertEqual(png["distinct_rgba_values"], [[255, 255, 255, 255]])
        self.assertEqual(png["crc_failures"], [])

    def test_inventory_and_cooked_package(self):
        d = self.data
        inv = d["texture_inventory"]
        self.assertEqual(inv["inventory_entry"]["export_class"], "UTexture2D")
        self.assertEqual(inv["inventory_entry"]["width"], 512)
        self.assertEqual(inv["inventory_entry"]["height"], 1)
        self.assertEqual(inv["inventory_entry"]["mip_count"], 10)
        self.assertEqual(inv["semantics_entry"]["pixel_format"], "PF_B8G8R8A8")
        self.assertTrue(inv["semantics_entry"]["srgb"])
        pkg = d["cooked_package"]["iostore_package"]
        self.assertEqual(pkg["package_id"], "ac42cb88106d1c54")
        self.assertTrue(pkg["chunks"])

    def test_material_bindings_and_exe_scan(self):
        d = self.data
        mb = d["material_bindings"]
        self.assertIn("MI_PP_SRSOutline", mb["materials_binding_nogradient"])
        self.assertIn("MI_PP_SRSOutline_Search", mb["materials_binding_nogradient"])
        for name in ("MI_PP_SRSOutline", "MI_PP_SRSOutline_Search"):
            b = mb["bindings"][name]
            self.assertEqual(b["texture_binding_count"], 16)
            self.assertIn("T_SRS_G_NoGradient", b["binding_names"])
            self.assertTrue(b["all_target_nogradient"])
        scan = d["exe_string_scan"]
        self.assertEqual(scan["sha256"], EXE_SHA256)
        self.assertTrue(all(v == 0 for v in scan["needle_occurrence_counts"].values()))

    def test_gap_audit_and_conclusion(self):
        d = self.data
        self.assertTrue(d["missing_gap_audit"]["search_mode_json_lists_nogradient_missing"])
        self.assertTrue(d["conclusion"]["original_asset_present_in_cooked_data"])
        self.assertTrue(d["conclusion"]["status"].startswith("RESOLVED"))
        self.assertEqual(len(d["conclusion"]["asset_facts_confirmed"]), 5)


if __name__ == "__main__":
    unittest.main()
