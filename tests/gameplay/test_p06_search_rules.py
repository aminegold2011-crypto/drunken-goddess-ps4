#!/usr/bin/env python3
"""Deterministic tests for p06 recovered search/collection rules (U01-U21).

Runs with stdlib unittest or pytest:

    python -m pytest tests/gameplay/test_p06_search_rules.py -q
    python -m unittest tests/gameplay/test_p06_search_rules.py -v

Covers:
- oracle evidence pins/facts and byte-exact determinism of the committed vectors;
- direct behavioral assertions for the recovered rules U01-U21;
- completeness/consistency of analysis/gameplay/search_rules_recovered.json and
  docs/gameplay/search_rules_recovered.md;
- optional raw-PE probe replay when the original shipping executable is present
  in C:\\dgps4-cache (skipped with a clear reason when absent; never committed).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import struct
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ORACLE_PATH = REPO_ROOT / "tools" / "gameplay" / "p06_search_rules_oracle.py"
VECTORS_PATH = REPO_ROOT / "analysis" / "gameplay" / "p06_search_rules_vectors.json"
RECOVERED_JSON_PATH = REPO_ROOT / "analysis" / "gameplay" / "search_rules_recovered.json"
RECOVERED_DOC_PATH = REPO_ROOT / "docs" / "gameplay" / "search_rules_recovered.md"
PROBE_PATH = REPO_ROOT / "tools" / "rev" / "p06_search_rules_probe.py"
PROBE_JSON_PATH = REPO_ROOT / "analysis" / "rev" / "p06_search_rules_probe.json"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

EXPECTED_BY_U = {
    "U01": 7, "U02": 32, "U03": 2, "U04": 21, "U05": 5, "U06": 4,
    "U07": 30, "U08": 24, "U09": 21, "U10": 26, "U11": 5, "U12": 5,
    "U13": 23, "U14": 7, "U15": 10, "U16": 10, "U17": 35, "U18": 16,
    "U19": 6, "U20": 9, "U21": 13,
}
ALL_U = [f"U{i:02d}" for i in range(1, 22)]
VECTORS_SHA256 = "bdecaa6420c4246b3f6e1e15183ec2ef7aa2405e1d28ef74513294cbae7c1a88"


def load_oracle():
    spec = importlib.util.spec_from_file_location("p06_search_rules_oracle", ORACLE_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load oracle module from {ORACLE_PATH}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


class TestOracleEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.oracle = load_oracle()
        cls.doc = cls.oracle.build_document(REPO_ROOT)

    def test_evidence_ok_and_pins(self):
        ev = self.doc["evidence"]
        self.assertTrue(ev["ok"], ev.get("errors"))
        self.assertEqual(ev["errors"], [])
        self.assertEqual(len(ev["pins"]), 14)
        self.assertEqual(len(ev["facts"]), 14)
        for rel, pin in ev["pins"].items():
            self.assertTrue(pin.get("ok"), rel)

    def test_vectors_count_and_distribution(self):
        self.assertEqual(self.doc["vector_count"], 311)
        self.assertEqual(self.doc["vectors_by_u"], EXPECTED_BY_U)
        self.assertEqual(self.doc["vectors_by_u"]["U07"], 30)
        self.assertEqual(sum(self.doc["vectors_by_u"].values()), 311)
        self.assertEqual(self.doc["schema"], "dgps4.gameplay.p06_search_rules_vectors/1")
        self.assertEqual(self.doc["generator"], "tools/gameplay/p06_search_rules_oracle.py")

    def test_committed_vectors_byte_exact(self):
        text = self.oracle.dumps(self.doc)
        self.assertEqual(hashlib.sha256(text.encode("utf-8")).hexdigest(), VECTORS_SHA256)
        self.assertEqual(VECTORS_PATH.read_text(encoding="utf-8"), text)

    def test_generation_is_deterministic(self):
        again = self.oracle.build_document(REPO_ROOT)
        self.assertEqual(self.oracle.dumps(again), self.oracle.dumps(self.doc))
        self.assertEqual(again["vectors"], self.doc["vectors"])

    def test_vector_record_shape_and_unique_ids(self):
        ids = set()
        rules_by_u = {}
        for v in self.doc["vectors"]:
            self.assertEqual(set(v.keys()), {"id", "u", "rule", "input", "expected"})
            self.assertIn(v["u"], ALL_U)
            self.assertNotIn(v["id"], ids)
            ids.add(v["id"])
            rules_by_u.setdefault(v["u"], set()).add(v["rule"])
        self.assertEqual(len(ids), 311)
        self.assertEqual(rules_by_u["U07"], {"input_modifier_chain", "input_action_sum"})
        u07 = [v for v in self.doc["vectors"] if v["u"] == "U07"]
        configured = sorted(v["id"] for v in u07 if v["input"].get("configured_test_only"))
        self.assertEqual(configured, [
            "U07_imc_rightstick_configured_testonly",
            "U07_look_mouse_configured_testonly",
        ])
        self.assertEqual(sum(len(r) for r in rules_by_u.values()) > 0, True)


class TestRuleSemantics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o = load_oracle()

    # U01
    def test_u01_resume_and_search_resumed(self):
        o = self.o
        self.assertFalse(o.can_resume_from_save(False, 99, 1))
        self.assertFalse(o.can_resume_from_save(True, 6, 1))
        self.assertFalse(o.can_resume_from_save(True, 7, 0))
        self.assertTrue(o.can_resume_from_save(True, 7, 1))
        self.assertTrue(o.can_resume_from_save(True, 19, 1))
        self.assertFalse(o.search_resumed(0))
        self.assertTrue(o.search_resumed(1))
        self.assertTrue(o.search_resumed(0x0101))

    # U02 / U03
    def test_u02_lcg_and_rng_index(self):
        o = self.o
        new, frac = o.lcg_next(0)
        self.assertEqual(new, 0x3619636B)
        self.assertGreaterEqual(frac, 0.0)
        self.assertLess(frac, 1.0)
        for seed in (0, 1, 0x13572468, 0xFFFFFFFF, 0x80000000):
            new, frac = o.lcg_next(seed)
            self.assertEqual(new, (seed * 0x0BB38435 + 0x3619636B) & 0xFFFFFFFF)
            bits = (new >> 9) | 0x3F800000
            raw = struct.pack("<I", bits)
            expect_frac = o.f32(struct.unpack("<f", raw)[0] - 1.0)
            self.assertEqual(frac, expect_frac)
            for n in (1, 2, 5, 100):
                s2, idx = o.rng_index(seed, n)
                self.assertEqual(s2, new)
                self.assertGreaterEqual(idx, 0)
                self.assertLess(idx, n)
        with self.assertRaises(ValueError):
            o.rng_index(1, 0)

    def test_u02_mode_accepts(self):
        o = self.o
        self.assertEqual([o.mode_accepts(False, m) for m in range(4)], [False, True, True, False])
        self.assertEqual([o.mode_accepts(True, m) for m in range(4)], [True, False, True, False])

    def test_u02_u03_pass1(self):
        o = self.o
        self.assertEqual(o.pass1_select_byte(7, []), {"seed": 7, "byte": None, "consumed": False})
        self.assertEqual(o.pass1_select_byte(7, [0, 5, 5]), {"seed": 7, "byte": 5, "consumed": False})
        res = o.pass1_select_byte(0x13572468, [9, 5, 9, 7, 5])
        self.assertTrue(res["consumed"])
        self.assertEqual(res["byte"], o.pass1_select_byte(0x13572468, [9, 5, 7])["byte"])
        self.assertEqual(res["seed"], o.lcg_next(0x13572468)[0])

    def test_u02_fisher_yates_draw_record_and_slots(self):
        o = self.o
        fy = o.fisher_yates_forward(0x13572468, ["A", "B", "C", "D"])
        self.assertEqual(sorted(fy["items"]), ["A", "B", "C", "D"])
        self.assertEqual(len(fy["steps"]), 3)
        self.assertEqual(o.fisher_yates_forward(0x13572468, ["A", "B", "C", "D"]), fy)
        self.assertEqual(
            o.draw_record_hex(5, 0x1122334455667788),
            "050000008877665544332211",
        )
        self.assertEqual(len(bytes.fromhex(o.draw_record_hex(1, 2))), 12)
        self.assertEqual(o.slot_choice(1, 100, True, True)["category"], "A")
        self.assertEqual(o.slot_choice(1, 0, True, True)["category"], "B")
        self.assertEqual(o.slot_choice(1, 50, False, True)["category"], "B")
        self.assertEqual(o.slot_choice(1, 50, True, False)["category"], "A")
        self.assertIsNone(o.slot_choice(1, 50, False, False)["category"])
        self.assertEqual(o.slot_choice(1, 999, True, True), o.slot_choice(1, 100, True, True))

    def test_u02_grouped_and_weighted_pick(self):
        o = self.o
        single = [{"id": "g1", "weight": 5, "group_key": 0}]
        res = o.pick_grouped(0x13572468, single)
        self.assertEqual(res["picked_id"], "g1")
        self.assertEqual(res["group_index"], 0)
        self.assertEqual(res["member_index"], 0)
        # even a one-member group consumes two LCG steps (group roll + member roll)
        s1 = o.lcg_next(0x13572468)[0]
        self.assertEqual(res["step1"], s1)
        self.assertEqual(res["seed"], o.lcg_next(s1)[0])
        cands = [
            {"id": "s1", "weight": 3, "group_key": 0},
            {"id": "s2", "weight": 1, "group_key": 77},
            {"id": "s3", "weight": 4, "group_key": 77},
            {"id": "s4", "weight": 2, "group_key": 0},
        ]
        g = o.pick_grouped(0x13572468, cands)
        self.assertIn(g["picked_id"], {"s1", "s2", "s3", "s4"})
        self.assertIn(g["group_index"], (0, 1, 2))
        # nonzero equal group_key merges members under the max weight (4, not 5)
        self.assertEqual(g["group_total"], 3 + 4 + 2)
        w = o.pick_weighted(0x13572468, [{"id": "w1", "weight": 10}, {"id": "w2", "weight": 20}, {"id": "w3", "weight": 5}])
        self.assertEqual(w["total"], 35)
        self.assertIn(w["picked_id"], {"w1", "w2", "w3"})
        with self.assertRaises(ValueError):
            o.pick_weighted(1, [{"id": "z", "weight": 0}])

    # U04
    def test_u04_required_coin(self):
        o = self.o
        self.assertEqual(o.required_coin(50, None), 50)
        self.assertEqual(o.required_coin(50, 1.5), 75)
        self.assertEqual(o.required_coin(33, 1.5), 49)       # floor(49.5)
        self.assertEqual(o.required_coin(100, 1.25), 125)
        self.assertEqual(o.required_coin(-5, 2.0), 0)        # max(0, base)
        self.assertEqual(o.required_coin(50, float("nan")), 50)   # fallback 1.0
        self.assertEqual(o.required_coin(50, float("inf")), 50)
        self.assertEqual(o.required_coin(50, -1.0), 50)
        self.assertEqual(o.required_coin(o.INT_MAX, 2.0), o.INT_MAX)  # clamp
        self.assertEqual(o.required_coin(1, 0.5), 0)

    def test_u04_eligibility_gates(self):
        o = self.o
        ctx = {"acquired": {}, "level": 2, "phase": 3}
        self.assertTrue(o.soul_eligibility({"id": "a", "enabled": True, "unique": False}, ctx))
        self.assertFalse(o.soul_eligibility({"id": "a", "enabled": False}, ctx))
        ctx_owned = {"acquired": {"a": 1}, "level": 2, "phase": 3}
        self.assertFalse(o.soul_eligibility({"id": "a", "unique": False}, ctx_owned))
        self.assertTrue(o.soul_eligibility({"id": "a", "unique": True}, ctx_owned))
        ctx_neg = {"acquired": {"a": -3}, "level": 2, "phase": 3}
        self.assertTrue(o.soul_eligibility({"id": "a", "unique": False}, ctx_neg))
        self.assertFalse(o.soul_eligibility({"id": "a", "unique": True, "min_level": 3}, ctx))
        self.assertFalse(o.soul_eligibility({"id": "a", "unique": True, "allowed_levels": [1, 3]}, ctx))
        self.assertTrue(o.soul_eligibility({"id": "a", "unique": True, "allowed_levels": [1, 2]}, ctx))
        self.assertFalse(o.soul_eligibility({"id": "a", "unique": True, "min_phase": 4}, ctx))
        self.assertFalse(o.soul_eligibility({"id": "a", "unique": True, "required_souls": ["r1"]}, ctx))
        self.assertTrue(o.soul_eligibility({"id": "a", "unique": True, "required_souls": ["r1"]}, {"acquired": {"r1": 1}, "level": 2, "phase": 3}))
        self.assertFalse(o.soul_eligibility({"id": "a", "unique": True, "required_flag": True}, ctx))
        self.assertTrue(o.soul_eligibility({"id": "a", "unique": True, "required_flag": True}, {**ctx, "final_flag": True}))
        self.assertFalse(o.soul_eligibility({"id": "a", "unique": True, "final_level_flag": 1}, {**ctx, "has_final_level_flag": True}))

    def test_u04_u02_acquire_soul(self):
        o = self.o
        state = {"acquired": {"other": 1}, "recent": [], "spawn": []}
        progress = {"coins": 100, "rate": 1.5}
        soul = {"id": "s1", "enabled": True, "unique": False, "base_coin": 50}
        res = o.acquire_soul(state, soul, progress)
        self.assertTrue(res["ok"])
        self.assertEqual(res["required"], 75)
        self.assertEqual(progress["coins"], 25)
        self.assertEqual(state["acquired"]["s1"], 1)
        self.assertEqual(state["recent"], ["s1"])
        self.assertEqual(state["spawn"], ["s1"])
        # non-unique owned rejected with no mutation
        s2 = {"acquired": {"s1": 2}, "recent": [], "spawn": []}
        p2 = {"coins": 100, "rate": 1.5}
        self.assertFalse(o.acquire_soul(s2, soul, p2)["ok"])
        self.assertEqual(p2["coins"], 100)
        self.assertEqual(s2, {"acquired": {"s1": 2}, "recent": [], "spawn": []})
        # insufficient coins rejected
        s3 = {"acquired": {}, "recent": [], "spawn": []}
        p3 = {"coins": 74, "rate": 1.5}
        self.assertEqual(o.acquire_soul(s3, soul, p3)["reason"], "insufficient_coin")
        self.assertEqual(p3["coins"], 74)
        self.assertEqual(s3["acquired"], {})
        # unique repeat increments, exact coins leaves 0, recent capped at 5
        su = {"id": "u1", "enabled": True, "unique": True, "base_coin": 10}
        s4 = {"acquired": {"u1": 2}, "recent": ["a", "b", "c", "d", "e"], "spawn": []}
        p4 = {"coins": 10, "rate": 1.0}
        r4 = o.acquire_soul(s4, su, p4)
        self.assertTrue(r4["ok"])
        self.assertEqual(p4["coins"], 0)
        self.assertEqual(s4["acquired"]["u1"], 3)
        self.assertEqual(s4["recent"], ["b", "c", "d", "e", "u1"])
        # negative count increments toward zero
        sn = {"id": "n1", "enabled": True, "unique": False, "base_coin": 1}
        s5 = {"acquired": {"n1": -3}, "recent": [], "spawn": []}
        self.assertTrue(o.acquire_soul(s5, sn, {"coins": 100, "rate": 1.0})["ok"])
        self.assertEqual(s5["acquired"]["n1"], -2)
        # spawn gate exactly 1.0 suppresses append; non-1.0 appends
        gate_on = {"f32": 1.0, "d4": 0, "d8": 0, "dc": 0, "d10": 0, "d30": 0}
        gate_off = {"f32": 1.5, "d4": 0, "d8": 0, "dc": 0, "d10": 0, "d30": 0}
        sg = {"id": "g1", "enabled": True, "unique": True, "base_coin": 0, "spawn_gate": gate_on}
        s6 = {"acquired": {}, "recent": [], "spawn": []}
        o.acquire_soul(s6, sg, {"coins": 0, "rate": 1.0})
        self.assertEqual(s6["spawn"], [])
        sg2 = dict(sg, spawn_gate=gate_off)
        s7 = {"acquired": {}, "recent": [], "spawn": []}
        o.acquire_soul(s7, sg2, {"coins": 0, "rate": 1.0})
        self.assertEqual(s7["spawn"], ["g1"])

    # U05
    def test_u05_rabbit(self):
        o = self.o
        r = o.rabbit_script_run(100, False, True, False)
        self.assertEqual(r["coin"], 150)
        self.assertTrue(r["show_memo"])
        self.assertEqual(r["events"], ["add_coin_50", "show_rabbit_memo"])
        r2 = o.rabbit_script_run(0, True, True, False)
        self.assertEqual(r2["coin"], 50)
        self.assertFalse(r2["show_memo"])
        self.assertEqual(r2["events"], ["add_coin_50"])
        # no once-per-rabbit guard: already_memoed still pays 50
        r3 = o.rabbit_script_run(250, False, False, True)
        self.assertEqual(r3["coin"], 300)
        self.assertFalse(r3["show_memo"])
        ent = [{"rabbit": 7, "flag_1c": 0, "value_4": 0x1234}, {"rabbit": 8, "flag_1c": 1, "value_4": 0x9999}]
        self.assertEqual(o.rabbit_has_memo(ent, 7), 0x1234)  # flag_1c == 0 accepted
        self.assertIsNone(o.rabbit_has_memo(ent, 8))        # flag_1c != 0 rejected
        self.assertIsNone(o.rabbit_has_memo(ent, 9))

    # U06
    def test_u06_room_flags(self):
        o = self.o
        self.assertFalse(o.propertyless_bool_default())
        self.assertEqual(o.set_fam_in_room(False, True), {"value": True, "broadcast": True, "mark_dirty": True})
        # 0x144e12aaa: prev == new returns before write, +0x41a mark, +0xb0 broadcast.
        self.assertEqual(o.set_fam_in_room(True, True), {"value": True, "broadcast": False, "mark_dirty": False})
        self.assertEqual(o.set_fam_in_room(True, False), {"value": False, "broadcast": True, "mark_dirty": True})
        self.assertEqual(o.set_player_in_fam_room(True), {"value": True})
        self.assertEqual(o.set_player_in_fam_room(False), {"value": False})

    # U07 (IMC_Search input modifiers; C01 closed, runtime TArray population unknown)
    def test_u07_input_modifiers(self):
        o = self.o
        sw0 = [{"kind": "SwizzleAxis", "order": 0}]
        neg_all = [{"kind": "Negate", "x": True, "y": True, "z": True}]
        neg_y = [{"kind": "Negate", "x": False, "y": True, "z": False}]
        dz = [{"kind": "DeadZone", "lower": 0.2, "upper": 1.0, "type": 1}]
        scalar1 = [{"kind": "Scalar", "x": 1.0, "y": 1.0, "z": 1.0}]
        look_mouse = [{"kind": "LookSettings", "device": 0}]
        look_pad = [{"kind": "LookSettings", "device": 1}]
        # W = SwizzleAxis YXZ: (1,0,0) -> (0,1,0), tag 2 keeps z masked.
        w = o.input_modifier_chain(sw0, (1.0, 0.0, 0.0, 2))
        self.assertEqual((w["x"], w["y"], w["z"], w["tag"]), (0.0, 1.0, 0.0, 2))
        # S = SwizzleAxis + Negate(all): (-0.0,-1.0,-0.0), tag forced to 3.
        s = o.input_modifier_chain(sw0 + neg_all, (1.0, 0.0, 0.25, 2))
        self.assertEqual((s["x"], s["y"], s["z"], s["tag"]), (-0.0, -1.0, -0.0, 3))
        self.assertEqual(s["bits"], ["0000000000000080", "000000000000f0bf", "0000000000000080"])
        # Left stick DeadZone(default 0.2..1.0 Radial) + Scalar(1,1,1).
        ls = o.input_modifier_chain(dz + scalar1, (0.5, -0.25, 0.0, 2))
        self.assertAlmostEqual(ls["x"], 0.4013932247544035, places=15)
        self.assertAlmostEqual(ls["y"], -0.20069661237720174, places=15)
        self.assertEqual(ls["tag"], 3)
        self.assertEqual(ls["bits"], ["35fe49356db0d93f", "35fe49356db0c9bf", "0000000000000000"])
        # Right stick: Negate_0 (Y only) -> DeadZone -> LookSettings(Gamepad); CDO
        # sensitivity arrays are empty => 1.0f, invert false.
        rs = o.input_modifier_chain(neg_y + dz + look_pad, (0.25, 0.5, 0.0, 2))
        self.assertAlmostEqual(rs["x"], 0.20069661237720174, places=15)
        self.assertAlmostEqual(rs["y"], -0.4013932247544035, places=15)
        self.assertEqual(rs["tag"], 3)
        self.assertEqual(rs["bits"], ["35fe49356db0c93f", "35fe49356db0d9bf", "0000000000000000"])
        # Mouse: LookSettings(Mouse) with empty arrays => unchanged x/y, tag 2 z=0.
        ms = o.input_modifier_chain(look_mouse, (3.0, -4.0, 0.5, 2))
        self.assertEqual((ms["x"], ms["y"], ms["z"], ms["tag"]), (3.0, -4.0, 0.0, 2))
        # Null LookSettings instance => 32-byte copy, no tag masking, no scaling.
        nl = o.input_modifier_chain(look_mouse, (1.25, -2.5, 3.75, 2), {"available": False})
        self.assertEqual((nl["x"], nl["y"], nl["z"], nl["tag"]), (1.25, -2.5, 3.75, 2))
        # Configured test-only table (NOT a recovered default): clamp index 1..10.
        table = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0]
        cfg = {"mouse_values": table, "gamepad_values": table, "mouse_index": 10,
               "gamepad_index": 0, "mouse_invert": True, "gamepad_invert": False}
        cm = o.input_modifier_chain(look_mouse, (2.0, -4.0, 6.0, 3), cfg)
        self.assertEqual((cm["x"], cm["y"], cm["z"], cm["tag"]), (10.0, 20.0, 6.0, 3))
        # Scalar tag 0 copies; Swizzle masks per tag; DeadZone type>2 passthrough.
        self.assertEqual(o.input_modifier_chain([{"kind": "Scalar", "x": 2.0}], (1.0, 2.0, 3.0, 0))["x"], 1.0)
        sw = o.input_modifier_chain([{"kind": "SwizzleAxis", "order": 2}], (1.0, 2.0, 3.0, 2))
        self.assertEqual((sw["x"], sw["y"], sw["z"], sw["tag"]), (1.0, 3.0, 0.0, 2))
        pz = o.input_modifier_chain([{"kind": "DeadZone", "type": 3}], (1.0, 2.0, 3.0, 2))
        self.assertEqual((pz["x"], pz["y"], pz["z"], pz["tag"]), (1.0, 2.0, 3.0, 3))
        # Action sums combine modified components.
        move = o.input_action_sum([
            {"chain": sw0, "raw": [1.0, 0.0, 0.0, 2]},
            {"chain": [], "raw": [1.0, 0.0, 0.0, 2]},
            {"chain": dz + scalar1, "raw": [0.5, -0.25, 0.0, 2]},
        ])
        self.assertEqual(move["bits"], ["8d7f524d1b6cf63f", "7380adb2e493e93f"])
        look = o.input_action_sum([
            {"chain": look_mouse, "raw": [3.0, -4.0, 0.5, 2]},
            {"chain": neg_y + dz + look_pad, "raw": [0.25, 0.5, 0.0, 2]},
        ])
        self.assertEqual(look["bits"], ["e39f54d3069b0940", "e39f54d3069b11c0"])

    # U08
    def test_u08_targeting_filters(self):
        o = self.o
        self.assertTrue(o.front_has_target(0, 0, (1, 0), disabled=False))
        self.assertTrue(o.front_has_target(1, 0, (1, 0)))
        self.assertFalse(o.front_has_target(-1, 0, (1, 0)))
        self.assertFalse(o.front_has_target(0, 1, (1, 0)))       # dot == 0 not > 0
        self.assertTrue(o.front_has_target(5e-5, -5e-5, (-1, 0)))  # deadzone
        self.assertFalse(o.front_has_target(1, 0, (0, 0)))       # zero forward
        self.assertTrue(o.front_has_target(-1, 0, (1, 0), disabled=True))
        self.assertFalse(o.actor_class_filter("Reward", ["Reward", "Rabbit"], []))
        self.assertTrue(o.actor_class_filter("Reward", ["Reward"], ["Reward"]))  # ignored wins
        self.assertTrue(o.actor_class_filter("Other", ["Reward"], []))
        self.assertFalse(o.actor_class_filter("Other", [], []))
        self.assertFalse(o.interact_side_filter(0, 0, True))
        self.assertTrue(o.interact_side_filter(1, 0, True))
        self.assertTrue(o.interact_side_filter(0, 0, False))
        self.assertFalse(o.occluded_filter(2, ["nonshape"], True)["filter"])
        self.assertFalse(o.occluded_filter(0, ["miss"], True)["filter"])
        self.assertTrue(o.occluded_filter(0, ["nonshape"], True)["filter"])
        self.assertFalse(o.occluded_filter(0, ["shape", "miss"], True)["filter"])
        self.assertTrue(o.occluded_filter(0, ["shape"], False)["filter"])
        ex = o.occluded_filter(0, ["shape"] * 33, True)
        self.assertFalse(ex["filter"])
        self.assertEqual(ex["iterations"], 32)
        self.assertEqual(o.sort_by_distance({"far": 100.0, "near": 25.0, "mid": 50.0}), ["near", "mid", "far"])
        self.assertEqual(o.sort_by_distance({"far": 100.0, "near": 25.0, "mid": 50.0}, -1.0), ["far", "mid", "near"])
        self.assertEqual(o.sort_by_distance({"a": 0.0, "b": 0.0}), ["a", "b"])

    # U09
    def test_u09_search_count(self):
        o = self.o
        self.assertEqual(o.on_update_alcohol(0, 5, 4, None), {"value": 1, "changed": False, "broadcasts": []})
        self.assertEqual(o.on_update_alcohol(5, 5, 4, None)["value"], 2)
        self.assertEqual(o.on_update_alcohol(14, 5, 4, None)["value"], 3)
        self.assertEqual(o.on_update_alcohol(15, 5, 4, None)["value"], 4)
        self.assertEqual(o.on_update_alcohol(20, 5, 4, None)["value"], 4)
        self.assertEqual(o.on_update_alcohol(-7, 5, 4, None)["value"], 1)  # signed idiv trunc toward 0
        ch = o.on_update_alcohol(14, 5, 4, 2)
        self.assertTrue(ch["changed"])
        self.assertEqual(ch["broadcasts"], ["+0x90", "+0x80"])
        self.assertFalse(o.on_update_alcohol(14, 5, 4, 3)["changed"])
        self.assertEqual(o.reduce_search_count(3, 0)["count"], 2)
        skip = o.reduce_search_count(3, 1)
        self.assertEqual((skip["count"], skip["skip_flag"], skip["broadcast"], skip["touched"]), (3, 0, False, False))
        self.assertEqual(o.reduce_search_count(0, 0)["count"], -1)  # no lower clamp
        self.assertTrue(o.is_can_search(1))
        self.assertFalse(o.is_can_search(0))
        self.assertFalse(o.is_can_search(-1))
        self.assertEqual(o.force_end_search(2), {"count": 0, "broadcasts": ["+0x80", "+0xa0"]})
        self.assertEqual(o.force_end_search(0), {"count": 0, "broadcasts": []})
        self.assertEqual([o.save_search_count_clamp(v) for v in (-3, 0, 2, 5, 9)], [0, 0, 2, 5, 5])

    # U10
    def test_u10_challenge(self):
        o = self.o
        l5 = {"max_level": 5, "records": {"5": {"enabled": True, "required_wins": 99}}}
        def can(coins, win, lvl, n):
            return o.can_advance_challenge({"coins": coins, "win_count": win, "level": lvl}, l5, n)
        self.assertTrue(can(400, 0, 5, 5))
        self.assertTrue(can(800, 0, 5, 10))
        self.assertFalse(can(399, 0, 5, 5))
        self.assertFalse(can(500, 94, 5, 5))
        self.assertTrue(can(500, 93, 5, 5))
        self.assertTrue(can(900, 88, 5, 10))
        self.assertFalse(can(900, 89, 5, 10))
        self.assertFalse(can(900, 0, 4, 5))   # not final level
        self.assertFalse(can(900, 0, 5, 7))   # unknown skip count
        self.assertFalse(can(900, 0, 5, 0))
        self.assertEqual(o.challenge_lookup_cost(l5, 5), 400)
        self.assertEqual(o.challenge_lookup_cost(l5, 10), 800)
        self.assertEqual(o.challenge_lookup_cost(l5, 7), -1)
        pl = {"coins": 1000, "win_count": 5, "level": 5}
        res = o.advance_challenge_rounds(pl, l5, 5, 400)
        self.assertTrue(res["ok"])
        self.assertEqual(pl["coins"], 600)
        self.assertEqual(pl["win_count"], 10)
        self.assertEqual(pl["cleared_1dc"], 0)
        self.assertEqual(pl["cleared_1e0"], 0)
        self.assertEqual(pl["touched_41a"], 1)
        pl2 = {"coins": 1000, "win_count": 5, "level": 5}
        bad = o.advance_challenge_rounds(pl2, l5, 5, 500)
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["reason"], "cost_mismatch")
        self.assertEqual(pl2["coins"], 1000)
        self.assertEqual(pl2["win_count"], 5)

        # 0x144e13590 inlines every CanAdvanceChallenge gate; each reject
        # leaves the player untouched and reports the first failed gate.
        def adv(player, data, n, cost_arg, reason):
            snapshot = dict(player)
            res = o.advance_challenge_rounds(player, data, n, cost_arg)
            self.assertFalse(res["ok"])
            self.assertEqual(res["reason"], reason)
            self.assertEqual(player, snapshot)
            self.assertNotIn("cleared_1dc", player)

        adv({"coins": 1000, "win_count": 5, "level": 5}, None, 5, 400, "no_data")
        adv({"coins": 1000, "win_count": 0, "level": 1},
            {"max_level": 1, "records": {"1": {"enabled": True, "required_wins": 99}}},
            5, 400, "max_level_le_1")
        adv({"coins": 1000, "win_count": 5, "level": 4}, l5, 5, 400, "not_max_level")
        adv({"coins": 1000, "win_count": 5, "level": 5},
            {"max_level": 5, "records": {}}, 5, 400, "record_missing")
        adv({"coins": 1000, "win_count": 5, "level": 5},
            {"max_level": 5, "records": {"5": {"enabled": False, "required_wins": 99}}},
            5, 400, "disabled")
        adv({"coins": 300, "win_count": 5, "level": 5}, l5, 5, 400, "insufficient_coins")
        adv({"coins": 1000, "win_count": 95, "level": 5}, l5, 5, 400, "exceeds_required_wins")
        adv({"coins": 1000, "win_count": -1, "level": 5}, l5, 5, 400, "win_plus_one_nonpositive")
        adv({"coins": 1000, "win_count": 5, "level": 5},
            {"max_level": 5, "records": {"5": {"enabled": True, "required_wins": 99,
                                               "skip_options": {"0": 0}}}},
            0, 0, "nonpositive_rounds")
        adv({"coins": 1000, "win_count": 5, "level": 5},
            {"max_level": 5, "records": {"5": {"enabled": True, "required_wins": 99,
                                               "skip_options": {"5": -5}}}},
            5, -5, "negative_cost")
        adv({"coins": 1000, "win_count": 5, "level": 5},
            {"max_level": 5, "records": {"5": {"enabled": True, "required_wins": 0}}},
            5, 400, "required_wins_nonpositive")
        # Missing skip entry returns -1, which equals cost_arg == -1, so the
        # cost gate passes and the later cost_arg >= 0 gate rejects.
        adv({"coins": 1000, "win_count": 5, "level": 5}, l5, 7, -1, "negative_cost")
        # 32-bit inc of win_count at player+0x274 wraps INT_MAX to INT_MIN < 1.
        adv({"coins": 1000, "win_count": 2147483647, "level": 5},
            {"max_level": 5, "records": {"5": {"enabled": True, "required_wins": 2147483647}}},
            5, 400, "win_plus_one_nonpositive")

        # Boundary: (93+1)+5 == 99 succeeds and advances coins/win_count only.
        okb = {"coins": 1000, "win_count": 93, "level": 5}
        resb = o.advance_challenge_rounds(okb, l5, 5, 400)
        self.assertTrue(resb["ok"])
        self.assertEqual((resb["coins"], resb["win_count"]), (600, 98))
        self.assertEqual(okb["win_count"], 98)
        self.assertEqual((okb["cleared_1dc"], okb["cleared_1e0"], okb["touched_41a"]), (0, 0, 1))

    # U11
    def test_u11_recall_escape(self):
        o = self.o
        self.assertTrue(o.soul_endures_recall(["KEY_SILVER", "KEY_GODDESS_FRAGMENT"]))
        self.assertFalse(o.soul_endures_recall(["KEY_SILVER", "KEY_GOLD"]))
        # 0x144d91a70 all-entry AND loop: every entry resolves, matches class
        # 0x144d063e0, carries one nonzero qword key at obj+0x34, and every
        # key passes IsSoulAcquired 0x144e2ea20 (count > 0).
        esc = [
            {"resolved": True, "class_ok": True, "soul_key_34": 101},
            {"resolved": True, "class_ok": True, "soul_key_34": 202},
            {"resolved": True, "class_ok": True, "soul_key_34": 303},
        ]
        acquired = {"101": 1, "202": 2, "303": 1}
        self.assertTrue(o.has_escape_special_soul(esc, acquired))
        self.assertTrue(o.has_escape_special_soul(esc[1:], {202: 1, 303: 1}))
        # Empty entry list and missing/zero/negative counts fail (AND, not OR).
        self.assertFalse(o.has_escape_special_soul([], {"101": 1}))
        self.assertFalse(o.has_escape_special_soul(esc, {"101": 1, "202": 2}))
        self.assertFalse(o.has_escape_special_soul(esc, {"101": 1, "202": 0, "303": 1}))
        self.assertFalse(o.has_escape_special_soul(esc, {"101": 1, "202": -2, "303": 1}))
        # One bad entry rejects the whole list (unresolved/class/key 0).
        for field, bad_value in (("resolved", False), ("class_ok", False), ("soul_key_34", 0)):
            bad = [dict(e) for e in esc]
            bad[1][field] = bad_value
            self.assertFalse(o.has_escape_special_soul(bad, acquired), field)
        # Missing explicit resolution/class fields are not assumed to pass.
        self.assertFalse(o.has_escape_special_soul([{"soul_key_34": 101}], {"101": 1}))

    # U12 / U18
    def test_u12_u18_reward_flow(self):
        o = self.o
        g = o.bp_reward_interaction([{"valid": True}], True, True)
        self.assertEqual(g["bound"], 1)
        self.assertTrue(g["granted_event"])
        self.assertTrue(g["broadcast_acquired"])
        self.assertTrue(g["reduce_search_count"])
        self.assertFalse(g["rejected_broadcast"])
        self.assertFalse(g["can_interact"])
        empty = o.bp_reward_interaction([], True, True)
        self.assertEqual(empty["bound"], 0)
        self.assertFalse(empty["granted_event"])
        self.assertFalse(empty["rejected_broadcast"])
        self.assertTrue(empty["can_interact"])
        rej = o.bp_reward_interaction([{"valid": True}], False, True)
        self.assertFalse(rej["granted_event"])
        self.assertTrue(rej["rejected_broadcast"])
        self.assertTrue(rej["can_interact"])
        self.assertTrue(rej["cleanup"])
        inv = o.bp_reward_interaction([{"valid": False}], True, True)
        self.assertFalse(inv["granted_event"])
        self.assertFalse(inv["rejected_broadcast"])
        self.assertTrue(inv["can_interact"])
        self.assertFalse(inv["cleanup"])
        pend = o.bp_reward_interaction([{"valid": True}], True, False)
        self.assertFalse(pend["granted_event"])
        self.assertFalse(pend["rejected_broadcast"])
        self.assertFalse(pend["cleanup"])
        self.assertEqual(o.native_reward_slot("AcquireSoul", 84), "0x144dcd070")
        self.assertEqual(o.native_reward_slot("AcquireSoul", 85), "0x144dcbe00")
        self.assertEqual(o.native_reward_slot("AddCoin", 85), "0x144dcc790")
        self.assertEqual(o.native_reward_slot("AddCoin", 87), "0x144d18f60")
        self.assertEqual(o.native_reward_slot("EventScript", 85), "0x144dcc8b0")
        self.assertEqual(o.native_reward_slot("InteractObjectReward", 112), "0x144dc8e60")
        self.assertEqual(o.native_reward_slot("InteractObjectReward", 159), "0x144dc9e30")
        self.assertEqual(o.native_reward_slot("Rabbit", 111), "0x144dcaf30")
        self.assertEqual(o.native_reward_slot("Rabbit", 112), "0x144dcaf80")
        self.assertEqual(o.native_reward_slot("Rabbit", 159), "0x144dcbab0")
        self.assertEqual(o.native_reward_slot("Unknown", 1), "unmapped")
        d = o.reward_effect_decision(1, True, True)
        self.assertEqual((d["bound"], d["granted"], d["rejected"], d["cleanup"], d["pending"]), (1, True, False, True, False))
        self.assertFalse(o.reward_effect_decision(0, True, True)["granted"])

    # U13
    def test_u13_speed_quantization_and_bits(self):
        o = self.o
        self.assertEqual([o.quantize_search_speed(v) for v in (-100, 50, 54, 55, 60, 105, 125, 130, 999)],
                         [50, 50, 50, 60, 60, 110, 130, 130, 130])
        self.assertEqual(o.quantize_search_speed(100), 100)
        self.assertEqual(o.search_speed(280.0, 100), {"value": 280.0, "bits": "438c0000"})
        self.assertEqual(o.search_speed(280.0, 60), {"value": 167.99998474121094, "bits": "4327ffff"})
        self.assertEqual(o.search_speed(280.0, 50)["value"], 140.0)
        self.assertEqual(o.search_speed(280.0, 130)["value"], 364.0)
        self.assertEqual(o.search_speed(150.0, 60)["bits"], "42b3ffff")

    # U14
    def test_u14_confirm_finish_search(self):
        o = self.o
        stool = o.confirm_finish_search(True, ["KEY_GOLD"], 3, False)
        self.assertEqual(stool["branch"], "stool")
        self.assertEqual(stool["text_key"], "SYS_BAR_FAMROOM_STOOL")
        self.assertIsNone(stool["target"])
        demo = o.confirm_finish_search(False, ["KEY_GOLD"], 1, True)
        self.assertEqual(demo["branch"], "switch_case_0")
        self.assertEqual(demo["target"], "CS_EVENT_060_00")
        self.assertFalse(demo["reachable_shipping"])
        self.assertEqual(o.confirm_finish_search(False, ["KEY_SILVER"], 1, False)["target"], "CS_EVENT_040_00")
        self.assertEqual(o.confirm_finish_search(False, ["KEY_GOLD"], 2, False)["target"], "CS_EVENT_070_00")
        self.assertEqual(o.confirm_finish_search(False, ["KEY_SILVER", "KEY_GOLD"], 3, False)["target"], "CS_EVENT_120_00")
        self.assertEqual(o.confirm_finish_search(False, ["KEY_GOLD"], 1, False)["target"], "CS_Search_FamTalk_Normal")
        self.assertEqual(o.confirm_finish_search(False, [], 1, False)["target"], "CS_Search_FamTalk_Normal")

    # U15
    def test_u15_level_advance(self):
        o = self.o
        self.assertEqual(o.round_start_add(0, 1), 1)
        self.assertEqual(o.round_start_add(1, 1), 0)
        rec = {"enabled": True, "require_script_approval": False, "required_wins": 2, "required_keys": []}
        self.assertTrue(o.advance_condition_met(rec, {"win_count": 1}, {"approved": False}, 1, []))
        self.assertFalse(o.advance_condition_met(rec, {"win_count": 1}, {"approved": False}, 0, []))
        rec_keys = {"enabled": True, "require_script_approval": False, "required_wins": 1,
                    "required_keys": [{"active": True, "resolved_id": "K1"}]}
        self.assertFalse(o.advance_condition_met(rec_keys, {"win_count": 1}, {"approved": False}, 0, []))
        self.assertTrue(o.advance_condition_met(rec_keys, {"win_count": 1}, {"approved": False}, 0, ["K1"]))
        self.assertFalse(o.advance_condition_met(rec_keys, {"win_count": 1}, {"approved": False}, 0, ["K1"], demo_build=True))
        rec_inactive = {"enabled": True, "require_script_approval": False, "required_wins": 1,
                        "required_keys": [{"active": False, "resolved_id": "K1"}]}
        self.assertTrue(o.advance_condition_met(rec_inactive, {"win_count": 1}, {"approved": False}, 0, []))
        rec_appr = {"enabled": True, "require_script_approval": True, "required_wins": 99, "required_keys": []}
        self.assertFalse(o.advance_condition_met(rec_appr, {"win_count": 0}, {"approved": False}, 1, []))
        self.assertTrue(o.advance_condition_met(rec_appr, {"win_count": 0}, {"approved": True}, 0, []))
        self.assertFalse(o.advance_condition_met({"enabled": False}, {"win_count": 99}, {"approved": True}, 1, []))

    def test_u15_try_advance(self):
        o = self.o
        levels = {
            1: {"enabled": True, "required_wins": 0, "required_keys": [], "lost_keys": []},
            2: {"enabled": True, "required_wins": 0, "required_keys": [], "lost_keys": ["KEY_SILVER", "KEY_GOLD"]},
            3: {"enabled": True, "required_wins": 0, "required_keys": [], "lost_keys": []},
        }
        player = {"level": 1, "win_count": 0}
        soul = {"approved": True}
        owned = ["KEY_SILVER", "KEY_GOLD", "OTHER"]
        res = o.try_advance_game_level(player, soul, levels, owned)
        self.assertTrue(res["ok"])
        self.assertEqual(res["level"], 2)
        self.assertEqual(player, {"level": 2, "win_count": 0})
        self.assertEqual(sorted(res["removed"]), ["KEY_GOLD", "KEY_SILVER"])
        self.assertEqual(owned, ["OTHER"])
        self.assertFalse(soul["approved"])  # cleared on both success/failure

        levels_gate = {
            1: {"enabled": True, "required_wins": 1, "required_keys": [], "lost_keys": []},
            2: {"enabled": True, "required_wins": 0, "required_keys": [], "lost_keys": []},
        }
        p2 = {"level": 1, "win_count": 0}
        s2 = {"approved": True}
        r2 = o.try_advance_game_level(p2, s2, levels_gate, [])
        self.assertFalse(r2["ok"])
        self.assertEqual(r2["reason"], "gate")
        self.assertEqual(p2, {"level": 1, "win_count": 0})
        self.assertFalse(s2["approved"])

        p3 = {"level": 2, "win_count": 0}
        s3 = {"approved": True}
        r3 = o.try_advance_game_level(p3, s3, levels_gate, [])
        self.assertFalse(r3["ok"])
        self.assertEqual(r3["reason"], "max_level")
        self.assertFalse(s3["approved"])

        p4 = {"level": 1, "win_count": 0}
        s4 = {"approved": True, "lock_319": True}
        r4 = o.try_advance_game_level(p4, s4, levels_gate, [])
        self.assertFalse(r4["ok"])
        self.assertEqual(r4["reason"], "locked")
        self.assertFalse(s4["approved"])

    # U16
    def test_u16_base_text_and_default_compare_facts(self):
        facts = self.o.build_document(REPO_ROOT)["evidence"]["facts"]
        scripts = facts["scripts"]
        self.assertEqual(scripts["base_text_count"], 1)
        self.assertEqual(
            scripts["base_texts"],
            [["CS_Search_BarDrink", 31, "BCS_ChobiCommand_SetGlassLabel", "Text",
              "c4ca4238a0b923820dcc509a6f75849b", "1"]],
        )
        prop = facts["propertyless_occurrences"]
        self.assertEqual(prop["GameLevel"], [31, 2])
        self.assertEqual(prop["RemainLife"], [6, 2])
        self.assertEqual(prop["ResultIndex"], [70, 19])
        self.assertEqual(prop["ChallengeBGMLevel"], [3, 0])

    # U17
    def test_u17_conditions(self):
        o = self.o
        self.assertEqual([o.compare_op(i, 1, 2) for i in range(7)],
                         [False, True, True, True, False, False, False])
        self.assertTrue(o.compare_op(0, 2, 2))
        self.assertTrue(o.compare_op(3, 2, 2))
        self.assertTrue(o.compare_op(5, 2, 2))
        self.assertFalse(o.compare_op(2, 2, 2))
        self.assertTrue(o.cond_default_compare(1))     # default Op=0, Value=1
        self.assertFalse(o.cond_default_compare(2))
        self.assertTrue(o.cond_default_compare(2, 0, 2))
        self.assertTrue(o.cond_game_level(1))
        self.assertFalse(o.cond_game_level(2))
        self.assertTrue(o.cond_game_level(2, 0, 2))
        self.assertTrue(o.cond_result_index(1))
        self.assertFalse(o.cond_result_index(2))
        self.assertTrue(o.cond_result_index(2, 0, 2))

    # U19
    def test_u19_key_grant_and_fam_defeat(self):
        o = self.o
        calls = []
        def grant(k):
            calls.append(k)
            return k != "KEY_GODDESS_FRAGMENT"  # first false, second true => OR true
        entries = [
            {"key": "KEY_GODDESS_FRAGMENT", "resolved_item_id": 9, "soft_flag_80": 1},
            {"key": "KEY_GOLD", "resolved_item_id": 9, "soft_flag_80": 0},       # destitute soft ptr skipped
            {"key": "KEY_SILVER", "resolved_item_id": 3, "soft_flag_80": 1},
            {"key": "KEY_DUP", "resolved_item_id": 9, "soft_flag_80": 1},
        ]
        res = o.notify_fam_defeated_by_skill_item(9, entries, grant)
        self.assertTrue(res["result"])
        self.assertEqual(calls, ["KEY_GODDESS_FRAGMENT", "KEY_DUP"])  # no short-circuit
        calls.clear()
        r0 = o.notify_fam_defeated_by_skill_item(0, entries, grant)
        self.assertFalse(r0["result"])
        self.assertEqual(calls, [])

        defs = {"KEY_GODDESS_FRAGMENT": {"callbacks": [{"active": True, "id": "drink_0120"}, {"active": False, "id": "inactive"}]},
                "KEY_SILVER": {"callbacks": []}}
        st = {"current": [], "ever": [], "has_helper": True}
        g = o.grant_key_item(st, "KEY_GODDESS_FRAGMENT", defs, {"challenge_mode": False})
        self.assertTrue(g["ok"])
        self.assertTrue(g["newly_current"])
        self.assertEqual(g["events"], ["special_notify:KEY_GODDESS_FRAGMENT", "callback:drink_0120", "broadcast_+0x58"])
        self.assertIn("KEY_GODDESS_FRAGMENT", st["current"])
        self.assertIn("KEY_GODDESS_FRAGMENT", st["ever"])
        dup = o.grant_key_item(st, "KEY_GODDESS_FRAGMENT", defs, {"challenge_mode": False})
        self.assertTrue(dup["ok"])
        self.assertFalse(dup["newly_current"])
        self.assertNotIn("broadcast_+0x58", dup["events"])
        blocked = o.grant_key_item({"current": [], "ever": [], "has_helper": True}, "KEY_SILVER", defs, {"challenge_mode": True})
        self.assertFalse(blocked["ok"])
        self.assertEqual(blocked["reason"], "challenge_gate")

    # U20
    def test_u20_key_return(self):
        o = self.o
        self.assertEqual(o.return_key_group_index(0, 1, 3), 4)
        self.assertEqual(o.return_key_group_index(1, 1, 3), 3)
        defs = {"KEY_SILVER": {"callbacks": []}}
        st = {"current": [], "ever": [], "has_helper": True}
        r = o.return_key_item_on_current_win(st, ["KEY_SILVER"], "KEY_SILVER", defs, {"challenge_mode": False}, {})
        self.assertEqual(r, {"code": 1, "granted": True, "queued": True})
        self.assertIn("KEY_SILVER", st["queued_e8"])
        self.assertTrue(o.key_items_return_on_win(st, ["KEY_SILVER"]))
        self.assertFalse(o.key_items_return_on_win({"current": [], "queued_e8": []}, ["KEY_SILVER"]))
        st2 = {"current": ["KEY_SILVER"], "ever": ["KEY_SILVER"], "has_helper": True}
        self.assertEqual(
            o.return_key_item_on_current_win(st2, ["KEY_SILVER"], "KEY_SILVER", defs, {"challenge_mode": False}, {}),
            {"code": 1, "granted": False, "queued": False},
        )
        st3 = {"current": [], "ever": [], "has_helper": True}
        self.assertEqual(
            o.return_key_item_on_current_win(st3, ["KEY_GOLD"], "KEY_SILVER", defs, {"challenge_mode": False}, {}),
            {"code": 0, "granted": False, "queued": False},
        )

    # U21
    def test_u21_bar_talk(self):
        o = self.o
        self.assertEqual(len(o.BAR_TALK_CASES), 12)
        self.assertEqual([c["case"] for c in o.BAR_TALK_CASES], list(range(12)))
        self.assertEqual([c["export"] for c in o.BAR_TALK_CASES],
                         [858, 859, 862, 863, 864, 865, 866, 867, 868, 869, 860, 861])
        facts = o.build_document(REPO_ROOT)["evidence"]["facts"]
        cases = facts["bar_drink_talk"]["cases"]
        self.assertEqual([c["candidates"] for c in cases], [13, 12, 27, 26, 19, 15, 14, 14, 13, 13, 12, 0])
        self.assertEqual([c["dialogue_refs"] for c in cases], [26, 24, 54, 52, 38, 30, 28, 28, 26, 26, 24, 0])
        self.assertEqual(facts["bar_talk_localization"]["entries"], 200)
        self.assertEqual(facts["bar_talk_localization"]["empty_cells"], 0)
        self.assertEqual(o.bar_talk_select({"challenge_mode": True, "fam_level": 4, "tips": ["LustSoul"]}), 0)
        self.assertEqual(o.bar_talk_select({"challenge_mode": True, "fam_level": 4, "tips": []}), 1)
        self.assertEqual(o.bar_talk_select({"challenge_mode": True, "fam_level": 2, "tips": []}), 2)
        self.assertEqual(o.bar_talk_select({"game_level": 1}), 3)
        self.assertEqual(o.bar_talk_select({"game_level": 2}), 4)
        self.assertEqual(o.bar_talk_select({"game_level": 3, "tips": ["Memo010"], "ever_keys": ["KEY_SILVER"]}), 5)
        self.assertEqual(o.bar_talk_select({"game_level": 3, "tips": [], "ever_keys": ["KEY_SILVER"]}), 6)
        self.assertEqual(o.bar_talk_select({"game_level": 3, "tips": ["Memo010"], "ever_keys": []}), 7)
        self.assertEqual(o.bar_talk_select({"game_level": 3, "tips": [], "ever_keys": []}), 8)
        self.assertEqual(o.bar_talk_select({"game_level": 4, "tips": ["LustSoul"]}), 9)
        self.assertEqual(o.bar_talk_select({"game_level": 4, "tips": []}), 10)
        self.assertEqual(o.bar_talk_select({}), 11)  # no level in state falls through to default case
        self.assertEqual(o.bar_talk_select({"game_level": 5}), 11)


class TestRecoveredArtifacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rec = load_json(RECOVERED_JSON_PATH)
        cls.doc = RECOVERED_DOC_PATH.read_text(encoding="utf-8")
        cls.vec = load_json(VECTORS_PATH)

    def test_json_rules_cover_u01_to_u21(self):
        rec = self.rec
        self.assertEqual(rec["schema"], "dgps4.gameplay.search_rules_recovered/1")
        self.assertEqual(rec["task"], "p06")
        self.assertEqual(rec["owner"], "agent-1")
        self.assertEqual(set(rec["rules"].keys()), set(ALL_U))
        for u in ALL_U:
            rule = rec["rules"][u]
            for key in ("title", "status", "confidence", "addresses", "rules", "data_chain",
                        "vector_rules", "vector_count", "caveats"):
                self.assertIn(key, rule, f"{u} missing {key}")
            self.assertGreaterEqual(len(rule["rules"]), 1, u)
            self.assertIsInstance(rule["vector_count"], int, u)
            if u == "U07":
                self.assertEqual(rule["status"], "recovered_with_caveats")
                self.assertEqual(rule["confidence"], "confirmed_static/exe + emulation; runtime TArray population unknown")
                self.assertEqual(rule["vector_count"], 30)
                self.assertEqual(rule["vector_rules"],
                                 ["input_modifier_chain", "input_action_sum"])
            elif u == "U16":
                self.assertEqual(rule["vector_rules"], ["cond_default_compare"])
                self.assertEqual(rule["vector_count"], 10)
            else:
                self.assertGreater(rule["vector_count"], 0, u)
                self.assertGreater(len(rule["vector_rules"]), 0, u)

    def test_json_missing_assets_and_blockers(self):
        rec = self.rec
        ma = rec["missing_assets"]
        self.assertEqual(ma["CS_EVENT_060_00"]["status"], "ABSENT_UNREACHABLE_AS_SHIPPED")
        self.assertEqual(ma["T_SRS_G_NoGradient"]["status"], "RESOLVED_PRESENT")
        self.assertIn("32 c0 c3 cc", ma["CS_EVENT_060_00"]["proof"]["demo_build_predicate"])
        self.assertIn("returns false", ma["CS_EVENT_060_00"]["proof"]["demo_build_predicate"])
        self.assertEqual(ma["T_SRS_G_NoGradient"]["proof"]["texture_inventory"].count("/textures/1122"), 1)
        ids = {b["id"] for b in rec["blockers_and_caveats"]}
        for expect in ("B01", "B02", "C01", "C02", "C03", "C04", "C05", "C06", "C07", "C08", "C09", "C10", "C11", "C12", "C14", "PS4"):
            self.assertIn(expect, ids)
        c01 = next(b for b in rec["blockers_and_caveats"] if b["id"] == "C01")
        self.assertEqual(c01["severity"], "resolved_with_caveats")
        self.assertEqual(c01["item"], "U07")
        self.assertIn("0x144dc2b30", c01["text"])
        self.assertIn("runtime TArray population", c01["text"])
        self.assertIn("console", rec["ps4_status"]["console_status"].lower())
        self.assertIn("pending", rec["ps4_status"]["console_status"].lower())

    def test_json_pinned_sources_match_files(self):
        pins = self.rec["pinned_sources"]
        self.assertEqual(len(pins), 14)
        for rel, meta in pins.items():
            path = REPO_ROOT / rel
            self.assertTrue(path.is_file(), rel)
            data = path.read_bytes()
            self.assertEqual(len(data), meta["size"], rel)
            self.assertEqual(hashlib.sha256(data).hexdigest(), meta["sha256"], rel)

    def test_json_corrections_cover_baseline(self):
        ids = [c["id"] for c in self.rec["corrections_to_baseline"]]
        self.assertEqual(ids, [f"K{i:02d}" for i in range(1, 19)])
        self.assertEqual(len(set(ids)), len(ids))

    def test_doc_has_all_sections(self):
        doc = self.doc
        self.assertIn("# Recovered search/collection rules (p06)", doc)
        for u in ALL_U:
            self.assertIn(f"### {u} —", doc, f"missing doc section {u}")
        for token in (
            "CS_EVENT_060_00", "CS_EVENT_060_01", "T_SRS_G_NoGradient",
            "0x144480680", "32 c0 c3 cc", "11d671d5",
            "console-PENDING", "PS4", "C01", "C03", "C07",
            "0x144e2a3f0", "0x144e2c9a8", "0x144e2c9bd",
            "0x144dc2b30", "0x144db78a0", "b2c3d5e00f7c7a63210d62373a61109925e949f77225ad90f3c465d9f009e775",
        ):
            self.assertIn(token, doc, f"missing token {token}")
        self.assertNotIn("- [ ]", doc)
        self.assertGreater(len(doc.encode("utf-8")), 20000)

    def test_doc_addresses_match_json(self):
        rec = self.rec
        for u in ALL_U:
            for va, _desc in rec["rules"][u]["addresses"]:
                if re.fullmatch(r"0x[0-9a-fA-F]+", str(va)):
                    self.assertIn(va.lower(), self.doc.lower(), f"{u} address {va} not in doc")

    def test_json_vector_rules_exist_in_vectors(self):
        rules_by_u = {}
        for v in self.vec["vectors"]:
            rules_by_u.setdefault(v["u"], set()).add(v["rule"])
        for u in ALL_U:
            expected = set(self.rec["rules"][u]["vector_rules"])
            self.assertEqual(expected, rules_by_u.get(u, set()), u)
            self.assertEqual(self.rec["rules"][u]["vector_count"],
                             len([v for v in self.vec["vectors"] if v["u"] == u]), u)

    def test_vectors_summary_matches_doc(self):
        self.assertEqual(self.vec["vector_count"], 311)
        self.assertEqual(self.vec["vectors_by_u"], EXPECTED_BY_U)
        self.assertTrue(self.vec["evidence"]["ok"])
        doc = self.doc
        for u, n in EXPECTED_BY_U.items():
            self.assertIn(f"**Vectors:** {n}", doc.replace("\n", " "), f"{u} vector count not stated")


class TestRawPEProbe(unittest.TestCase):
    def test_probe_json_all_ok(self):
        data = load_json(PROBE_JSON_PATH)
        self.assertEqual(data["schema"], "dgps4.p06.search_rules_probe.v1")
        checks = data["checks"]
        self.assertEqual(len(checks), 138)
        failed = [c["id"] for c in checks if not c.get("ok")]
        self.assertEqual(failed, [])
        self.assertEqual(data["exe"]["size"], 151393064)
        self.assertEqual(
            data["exe"]["sha256"],
            "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        )
        text = PROBE_JSON_PATH.read_text(encoding="utf-8")
        self.assertEqual(
            hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "c05dd225a7080e89512bb66ba6141f9edcf41a641072f10fbe3cf81ade303dd1",
        )
        # U11 HasEscapeSpecialSoul 0x144d91a70 anchors (exact pdata range
        # 0x144d91a70-0x144d91c61, 497 bytes): empty array false, loop 1
        # key nonzero, resolve/class rel32 calls, loop 2 IsSoulAcquired call,
        # success/fail returns and whole-function digest.
        by_id = {c["id"]: c for c in checks}
        for cid in (
            "u11_escape_entry", "u11_escape_empty_returns_false",
            "u11_escape_loop1_key_nonzero", "u11_escape_success_mov_al1",
            "u11_escape_fail_xor_al", "u11_escape_empty_je_target",
            "u11_escape_loop1_resolve_call", "u11_escape_loop1_class_call",
            "u11_escape_loop2_acquired_call", "fn:U11_HasEscapeSpecialSoul",
        ):
            self.assertIn(cid, by_id)
            self.assertTrue(by_id[cid]["ok"], cid)
        self.assertEqual(by_id["u11_escape_empty_je_target"]["actual_target"], "0x144d91c44")
        self.assertEqual(by_id["u11_escape_loop1_resolve_call"]["actual_target"], "0x1414ae5b0")
        self.assertEqual(by_id["u11_escape_loop1_class_call"]["actual_target"], "0x144d063e0")
        self.assertEqual(by_id["u11_escape_loop2_acquired_call"]["actual_target"], "0x144e2ea20")
        self.assertEqual(
            by_id["fn:U11_HasEscapeSpecialSoul"]["actual_sha256"],
            "a5225931f96ebbd10459cd77a9a995b2d64f5975ecff9cf669e0c479d8eb26ca",
        )

    def test_probe_replay_against_original_exe(self):
        if not DEFAULT_EXE.is_file():
            self.skipTest(f"original shipping executable not present at {DEFAULT_EXE}")
        proc = subprocess.run(
            [sys.executable, str(PROBE_PATH), "--check", "--expect-json", str(PROBE_JSON_PATH)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
        )
        combined = (proc.stdout or "") + (proc.stderr or "")
        self.assertEqual(proc.returncode, 0, combined[-2000:])
        self.assertIn("PASS", combined.upper())
        self.assertIn("138/138", combined)


if __name__ == "__main__":
    unittest.main()
