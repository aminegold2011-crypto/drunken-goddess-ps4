#!/usr/bin/env python3
"""Agent-17 P02-C differential probe: shipping exe emulation vs candidate port model.

Runs real shipping-exe function bodies under Unicorn (UE helper callees hooked,
documented in emu_lib.py) and compares to the candidate port reference model
(tools/gameplay/p07_scoring_model.py).  Also checks static descriptor/rodata
tables.  Emits a JSON evidence file (no original game bytes).
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from emu_lib import (  # noqa: E402
    Emu, PE, real_rows_from_candidate, f32_bits_to_double,
)

# tiered statuses
MATCH = "MATCH"
MISMATCH = "MISMATCH"
OBS = "EXE_EXTRA_EFFECT"


def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", x))[0]


class Probe:
    def __init__(self, candidate_root: Path):
        self.cand = candidate_root
        self.pe = PE()
        self.e = Emu(self.pe)
        self.rows = real_rows_from_candidate(candidate_root)
        sys.path.insert(0, str(candidate_root / "tools" / "gameplay"))
        import p07_scoring_model as M  # type: ignore
        self.M = M
        self.results = []

    def add(self, group, name, inputs, emu_val, port_val, status=None, note=""):
        match = emu_val == port_val
        if status is None:
            status = MATCH if match else MISMATCH
        self.results.append({
            "group": group, "name": name, "inputs": inputs,
            "exe_emulated": emu_val, "port_model": port_val,
            "equal": match, "status": status, "note": note,
        })
        return match

    def sync_rule(self, rule):
        if rule is None:
            return 0
        base = self.e.alloc(0x200)
        self.e.write_rule(
            base,
            xp_mult=rule.xp_multiplier,
            max_alcohol=rule.max_alcohol_max,
            game_levels=rule.game_level_count,
            max_level_override=rule.max_player_level_override,
        )
        return base

    def setup(self, *, rows=None, rule=None, table=True, level=1, total=0,
              lp=0, max_lp=0, alc=0, coin=300, cur=1, saved_diff=0, run=0,
              flag=0, f1ec=0, f1e8=0, f240=0, calc_ret=0):
        e = self.e
        st = e.setup_state()
        e.set_rows(rows if rows is not None else None)
        rule_ptr = self.sync_rule(rule)
        e.w64(st + 0x2D0, rule_ptr)
        e.w64(st + 0x2D8, e.table_ptr if table and rows is not None else 0)
        e.wi32(st + 0x24C, level)
        e.wi32(st + 0x250, total)
        e.wi32(st + 0x244, lp)
        e.wi32(st + 0x248, max_lp)
        e.wi32(st + 0x23C, alc)
        e.wi32(st + 0x238, coin)
        e.wi32(st + 0x19C, cur)
        e.wi32(st + 0x254, saved_diff)
        e.wi32(st + 0x258, run)
        e.uc.mem_write(st + 0x41A, bytes([flag]))
        e.uc.mem_write(st + 0x1EC, bytes([f1ec]))
        e.wi32(st + 0x1E8, f1e8)
        e.wi32(st + 0x240, f240)
        e.calc_cached_return = calc_ret
        e.cached_calc_calls.clear()
        return st, rule_ptr

    # ------------------------------------------------------------------
    def probe_static(self):
        pe = self.pe
        out = {}
        # PE identity
        out["exe"] = {"sha256": pe.sha256, "size": pe.size, "image_base": hex(pe.image_base)}
        # default modifiers rodata at 0x14874f600: 3 empty TArrays (0x30) + 7 floats
        floats = {}
        for off in range(0x30, 0x4C, 4):
            floats[hex(off)] = f32_bits_to_double(struct.unpack("<I", pe.read(0x14874F600 + off, 4))[0])
        out["default_modifiers_rodata_0x14874f600"] = floats
        # descriptor table
        t0 = 0x14793C9E0
        desc = []
        for i in range(4):
            q0, q1, off, pad = struct.unpack("<QQII", pe.read(t0 + i * 0x18, 0x18))
            def u16(p):
                b = pe.read(p, 160)
                return b.decode("utf-16le", "ignore").split("\x00")[0]
            desc.append({
                "index": i, "fallback_ptr": q0, "key_ptr": q1, "row_offset": off,
                "fallback": u16(q0), "key": u16(q1),
            })
        out["descriptor_table_0x14793c9e0"] = desc
        # compare with candidate json data
        data_inc = (self.cand / "src/gameplay/scoring_recovered_data.inc").read_text(encoding="utf-8")
        start = data_inc.index('kLevelParamDescriptorsJson = R"DGJSON(') + len('kLevelParamDescriptorsJson = R"DGJSON(')
        end = data_inc.index(')DGJSON"', start)
        port_desc = json.loads(data_inc[start:end])
        cmp_desc = []
        for i, (d, p) in enumerate(zip(desc, port_desc)):
            entry = {
                "index": i,
                "field": p["field"],
                "row_offset_eq": d["row_offset"] == p["row_offset"],
                "fallback_eq": d["fallback"] == p["fallback"],
                "key_eq": d["key"] == p["key"],
                "fallback_va_eq": d["fallback_ptr"] == p["fallback_va"],
                "key_va_eq": d["key_ptr"] == p["key_va"],
            }
            entry["all_eq"] = all(v for k, v in entry.items() if k.endswith("_eq"))
            cmp_desc.append(entry)
        out["descriptor_port_compare"] = cmp_desc
        out["descriptor_order_port"] = [p["field"] for p in port_desc]
        # DT keys contiguous 1..20
        dt = json.loads((self.cand / "analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json").read_text(encoding="utf-8"))
        keys = sorted(int(k) for k in dt["rows"].keys())
        out["dt_player_level_keys"] = keys
        out["dt_keys_contiguous_1_20"] = keys == list(range(1, 21))
        # kModifierFloatOffsets XPMultiplier check
        mi = data_inc.index('kModifierFloatOffsetsJson = R"DGJSON(') + len('kModifierFloatOffsetsJson = R"DGJSON(')
        mj = data_inc.index(')DGJSON"', mi)
        out["modifier_float_offsets"] = json.loads(data_inc[mi:mj])
        return out

    # ------------------------------------------------------------------
    def probe_effective(self):
        M = self.M
        cases = []
        inf = float("inf")
        nan = float("nan")
        # (difficulty, total, rule_overrides or None, label)
        overrides = [
            (0, 0, None, "normal_zero"),
            (0, 37, None, "normal_37"),
            (0, -5, None, "normal_neg5"),
            (0, 2147483647, None, "normal_intmax"),
            (1, 37, None, "hard_default_mult1"),
            (1, 39, {"modifiers": {"XPMultiplier": 1.5}}, "hard_1.5_39"),
            (1, 40, {"modifiers": {"XPMultiplier": 1.5}}, "hard_1.5_40"),
            (1, 37, {"modifiers": {"XPMultiplier": -2.0}}, "hard_neg2"),
            (1, 37, {"modifiers": {"XPMultiplier": float("nan")}}, "hard_nan"),
            (1, 37, {"modifiers": {"XPMultiplier": inf}}, "hard_posinf_37"),
            (1, 0, {"modifiers": {"XPMultiplier": inf}}, "hard_posinf_0"),
            (1, -5, {"modifiers": {"XPMultiplier": inf}}, "hard_posinf_neg5"),
            (1, 37, {"modifiers": {"XPMultiplier": float("-inf")}}, "hard_neginf"),
            (1, 37, {"modifiers": {"XPMultiplier": -0.0}}, "hard_negzero"),
            (1, 2147483647, {"modifiers": {"XPMultiplier": 2.0}}, "hard_2_intmax"),
            (1, 37, {"modifiers": {"XPMultiplier": 3.4e38}}, "hard_huge_float"),
            (7, 37, {"modifiers": {"XPMultiplier": 1.5}}, "invalid_enum_7"),
            (0x101, 37, {"modifiers": {"XPMultiplier": 1.5}}, "difficulty_0x101_lowbyte"),
            (0x100, 37, {"modifiers": {"XPMultiplier": 1.5}}, "difficulty_0x100_lowbyte0"),
        ]
        for diff, total, ov, label in overrides:
            rule = None if ov is None else M.Rule(ov)
            st, _ = self.setup(rows=self.rows, rule=rule, total=total)
            emu = self.e.call("effective_total_xp_impl", (st, diff)) & 0xFFFFFFFF
            port = M.effective_total_xp(total, diff, rule)
            cases.append((label, {"difficulty": diff, "total_xp": total, "rule": ov}, emu, port))
        for label, inputs, emu, port in cases:
            note = ""
            if label.startswith("hard_posinf"):
                note = ("exe: comiss xmm6,0; jae keeps +inf -> double(total)*inf -> "
                        "roundpd/min(max?) -> INT_MAX (NaN for total=0 clamped to INT_MAX by minsd); "
                        "port f32_finite_nonneg_or_one replaces +inf with 1.0")
            elif label.startswith("difficulty_0x"):
                note = "exe reads uint8 difficulty (dl / r8b); port compares full integer == 1"
            self.add("effective_total_xp", label, inputs, emu, port, note=note)

    def probe_calc_level(self):
        M = self.M
        cases = [
            ("normal_boundaries", 0, [0, 29, 30, 62, 63, 100, 1371, 1372, 100000], None),
            ("hard_boundaries", 1, [0, 32, 33, 70, 71, 115, 1933, 1934, 100000], None),
        ]
        for label, diff, xps, ov in cases:
            rule = None if ov is None else M.Rule(ov)
            for xp in xps:
                st, _ = self.setup(rows=self.rows, rule=rule)
                emu = self.e.call("calc_level_for_xp", (st, xp, diff)) & 0xFFFFFFFF
                port = M.calc_level_for_xp(xp, diff, self.rows, rule)
                self.add("calc_level_for_xp", f"{label}_xp{xp}", {"xp": xp, "difficulty": diff}, emu, port)
        # override / invalid enum / low byte
        for diff, xp, ov, label in [
            (0, 30, {"0x180": 5}, "override5_xp30"),
            (1, 30, {"0x180": 5}, "override5_hard_xp30"),
            (0, 100000, {"0x180": 5}, "override5_xpbig"),
            (7, 30, None, "invalid_enum7_xp30"),
            (0x101, 30, None, "difficulty_0x101_xp30"),
            (0x201, 33, None, "difficulty_0x201_xp33"),
        ]:
            rule = None if ov is None else M.Rule(ov)
            st, _ = self.setup(rows=self.rows, rule=rule)
            emu = self.e.call("calc_level_for_xp", (st, xp, diff)) & 0xFFFFFFFF
            port = M.calc_level_for_xp(xp, diff, self.rows, rule)
            note = "exe uses r8b (low byte) for difficulty; port uses full integer == 1" if diff > 1 else ""
            self.add("calc_level_for_xp", label, {"xp": xp, "difficulty": diff, "rule": ov}, emu, port, note=note)
        # rows null
        st, _ = self.setup(rows=None, table=False)
        self.add("calc_level_for_xp", "rows_null", {"rows": None},
                 self.e.call("calc_level_for_xp", (st, 100, 0)) & 0xFFFFFFFF,
                 M.calc_level_for_xp(100, 0, None, None))
        # synthetic hard negative fallback
        syn = [dict(r) for r in self.rows[:5]]
        syn[2] = dict(syn[2]); syn[2]["XPToThisLevelHard"] = -1
        st, _ = self.setup(rows=syn)
        for xp in (65, 70, 71):
            self.add("calc_level_for_xp", f"synthetic_hardneg_xp{xp}", {"xp": xp, "row3_hard": -1},
                     self.e.call("calc_level_for_xp", (st, xp, 1)) & 0xFFFFFFFF,
                     M.calc_level_for_xp(xp, 1, syn, None))

    def test_cumulative(self, rows, difficulty, rule, label):
        M = self.M
        e = self.e
        st, _ = self.setup(rows=rows, rule=rule)
        out = e.alloc(0x40)
        e.uc.mem_write(out, b"\x00" * 16)
        e.call("get_cumulative_xp_table", (st, out, difficulty))
        ptr = self.e.r64(out); cnt = self.e.r32(out + 8)
        emu = [self.e.ri32(ptr + 4 * i) for i in range(cnt)] if ptr and cnt else []
        port = M.get_cumulative_xp_table(rows, difficulty, rule)
        note = ""
        if difficulty > 1:
            note = "exe reads r8b (low byte) for difficulty; port compares full integer == 1"
        if rows is not None and rows and rows[0]["XPToThisLevel"] != 0:
            note = (note + " " if note else "") + "row1 XP nonzero: both emit row1 sum as first element (no hardcoded 0 prefix)"
        self.add("get_cumulative_xp_table", label, {"difficulty": difficulty, "row_count": None if rows is None else len(rows)}, emu, port, note=note)

    def probe_cumulative(self):
        M = self.M
        self.test_cumulative(self.rows, 0, None, "real_normal")
        self.test_cumulative(self.rows, 1, None, "real_hard")
        self.test_cumulative(self.rows, 7, None, "real_invalid7")
        self.test_cumulative(self.rows, 1, M.Rule({"0x180": 5}), "real_hard_override5")
        self.test_cumulative(self.rows, 0, M.Rule({"0x180": 99}), "real_override99")
        self.test_cumulative(self.rows, 0, M.Rule({"0x180": 0}), "real_override0")
        self.test_cumulative(None, 0, None, "rows_null")
        self.test_cumulative(self.rows, 0x101, None, "difficulty_0x101_hard_lowbyte")
        syn = [dict(r) for r in self.rows[:5]]
        syn[1] = dict(syn[1]); syn[1]["XPToThisLevelHard"] = -3
        self.test_cumulative(syn, 1, None, "synthetic_hardneg_row2")
        syn2 = [dict(r) for r in self.rows[:4]]
        syn2[0] = dict(syn2[0]); syn2[0]["XPToThisLevel"] = 7; syn2[0]["XPToThisLevelHard"] = 9
        self.test_cumulative(syn2, 0, None, "synthetic_row1_xp7")
        self.test_cumulative(syn2, 1, None, "synthetic_row1_xp9_hard")

    def probe_maxlevel_and_row(self):
        M = self.M
        e = self.e
        for rule_ov, rows, label in [
            (None, self.rows, "real20"),
            ({"0x180": 5}, self.rows, "override5"),
            ({"0x180": 99}, self.rows, "override99"),
            ({"0x180": 0}, self.rows, "override0"),
            ({"0x180": -3}, self.rows, "override_neg3"),
            (None, None, "rows_null"),
            ({"0x180": 5}, None, "rows_null_override5"),
            (None, [], "rows_empty"),
        ]:
            rule = None if rule_ov is None else M.Rule(rule_ov)
            st, _ = self.setup(rows=rows, rule=rule, table=rows is not None)
            if rows is None:
                e.w64(st + 0x2D8, 0)
            emu = e.call("get_max_player_level", (st,)) & 0xFFFFFFFF
            port = M.max_player_level(rows if rows is not None else None, rule)
            # Note: M.max_player_level(None) means null table -> 20; empty list means 0 rows -> 1
            self.add("get_max_player_level", label, {"rows": None if rows is None else len(rows), "rule": rule_ov}, emu, port)
        # GetLevelRow
        for lvl in (-1, 0, 1, 2, 20, 21):
            st, _ = self.setup(rows=self.rows)
            ptr = e.call("get_level_row", (st, lvl)) & 0xFFFFFFFFFFFFFFFF
            expected_ptr = e.rows.get(lvl, 0)
            emu = None if ptr == 0 else (ptr - (e.rows[1]))
            # normalize as row index+1 if pointer maps to a known row
            idx = None
            for k, p in e.rows.items():
                if p == ptr:
                    idx = k
            port_row = M.get_level_row(self.rows, lvl)
            port = None if port_row is None else self.rows.index(port_row) + 1 if port_row in self.rows else "?"
            self.add("get_level_row", f"level_{lvl}", {"level": lvl}, idx, port)
        # rows null
        st, _ = self.setup(rows=None, table=False)
        e.w64(st + 0x2D8, 0)
        ptr = e.call("get_level_row", (st, 1)) & 0xFFFFFFFFFFFFFFFF
        self.add("get_level_row", "rows_null", {"rows": None}, None if ptr == 0 else ptr, M.get_level_row(None, 1))

    def probe_difficulty(self):
        M = self.M
        e = self.e
        cases = [
            (5, 0, 5, "final_level_forced_hard"),
            (3, 0, 5, "not_final_saved_normal"),
            (3, 1, 5, "not_final_saved_hard"),
            (1, 0, 1, "rule_count1_no_force"),
            (1, 1, 1, "rule_count1_saved_hard"),
            (3, 0, 3, "rule_count3_cur3_force"),
            (5, 7, 5, "final_level_saved_invalid7_forced1"),
            (5, 1, 5, "final_level_saved_hard"),
        ]
        for cur, saved, count, label in cases:
            rule = M.Rule({"0x120": count})
            st, _ = self.setup(rows=self.rows, rule=rule, cur=cur, saved_diff=saved)
            emu = e.call("get_difficulty", (st,)) & 0xFF
            port = M.get_difficulty(M.PlayerState(current_game_level=cur, difficulty=saved), rule, False)
            self.add("get_difficulty", label, {"cur": cur, "saved": saved, "rule_0x120": count}, emu, port)
        # rule null
        st, _ = self.setup(rows=self.rows, rule=None, cur=5, saved_diff=1)
        e.w64(st + 0x2D0, 0)
        self.add("get_difficulty", "rule_null_saved_hard", {"rule": None},
                 e.call("get_difficulty", (st,)) & 0xFF,
                 M.get_difficulty(M.PlayerState(current_game_level=5, difficulty=1), None, False))
        # model demo_build=true: shipped exe ShippingDemoFlag is hardcoded 0 (xor al,al; ret)
        st, _ = self.setup(rows=self.rows, rule=M.Rule({"0x120": 5}), cur=1, saved_diff=0)
        self.add("get_difficulty", "demo_build_model_only", {"port_demo_build": True},
                 e.call("get_difficulty", (st,)) & 0xFF,
                 M.get_difficulty(M.PlayerState(current_game_level=1, difficulty=0), M.Rule({"0x120": 5}), True),
                 status="MODEL_ONLY_PARAM", note="shipped ShippingDemoFlag 0x144480680 is constant xor al,al;ret; port demo_build param tests unreachable demo branch")

    def probe_preview(self):
        M = self.M
        e = self.e
        cases = [
            ("start", 0, {"coin": 300, "level": 1, "total_xp": 0}, None, self.rows),
            ("xp100_lvl4", 0, {"coin": 123, "level": 1, "total_xp": 100}, None, self.rows),
            ("hard_xp33_lvl2", 1, {"coin": 50, "level": 1, "total_xp": 33}, None, self.rows),
            ("hard_xp32_lvl1", 1, {"coin": 50, "level": 1, "total_xp": 32}, None, self.rows),
            ("hard_mult1.5_xp22", 1, {"coin": 50, "level": 1, "total_xp": 22}, {"modifiers": {"XPMultiplier": 1.5}}, self.rows),
            ("invalid_enum9", 9, {"coin": 50, "level": 1, "total_xp": 30}, None, self.rows),
            ("override5", 0, {"coin": 50, "level": 1, "total_xp": 500}, {"0x180": 5}, self.rows),
            ("rows_null", 0, {"coin": 77, "level": 4, "total_xp": 30}, None, None),
            ("coin_neg", 0, {"coin": -5, "level": 1, "total_xp": 0}, None, self.rows),
            ("difficulty_0x101", 0x101, {"coin": 50, "level": 1, "total_xp": 30}, None, self.rows),
            ("posinf_mult", 1, {"coin": 50, "level": 1, "total_xp": 37}, {"modifiers": {"XPMultiplier": float("inf")}}, self.rows),
        ]
        # synthetic caps
        synth = [
            {"XPToThisLevel": 0, "XPToThisLevelHard": 0, "AlcoholMax": 10, "TrickCount": 0, "HandLimit": 2, "LP": 2, "SoulCapacity": 1, "SoulVariety": 1},
            {"XPToThisLevel": 10, "XPToThisLevelHard": 10, "AlcoholMax": 200, "TrickCount": 9, "HandLimit": 4, "LP": 5, "SoulCapacity": 1, "SoulVariety": 1},
            {"XPToThisLevel": 20, "XPToThisLevelHard": 20, "AlcoholMax": 15, "TrickCount": 2, "HandLimit": 1, "LP": 1, "SoulCapacity": 1, "SoulVariety": 1},
        ]
        cases.append(("synthetic_caps", 0, {"coin": 9, "level": 1, "total_xp": 25}, None, synth))
        for label, diff, state_d, ov, rows in cases:
            rule = None if ov is None else M.Rule(ov)
            st, _ = self.setup(rows=rows, rule=rule, table=rows is not None, level=state_d["level"],
                               total=state_d["total_xp"], coin=state_d["coin"])
            if rows is None:
                e.w64(st + 0x2D8, 0)
            out = e.alloc(0x40)
            e.uc.mem_write(out, b"\x00" * 0x30)
            e.call("get_difficulty_preview", (st, out, diff))
            emu = list(struct.unpack("<12i", e.uc.mem_read(out, 48)))
            ps = M.PlayerState(level=state_d["level"], total_xp=state_d["total_xp"], coin=state_d["coin"])
            port = M.get_difficulty_preview(ps, diff, rows, rule)
            note = ""
            if label == "difficulty_0x101":
                note = "exe truncates difficulty to r8b=sil (Hard); port compares full 0x101 and uses Normal"
            if label == "posinf_mult":
                note = "propagated +inf XPMultiplier mismatch"
            self.add("get_difficulty_preview", label, {"difficulty": diff, "state": state_d, "rule": ov}, emu, port, note=note)

    def probe_apply_level_row(self):
        M = self.M
        e = self.e
        row = self.rows[5]  # row 6: LP2, Trick1, Hand4, Alcohol20
        # Case 1: flag=0, f1ec=0, calc_ret=55, alcohol 10->20
        rule = M.Rule()
        st, rule_ptr = self.setup(rows=self.rows, rule=rule, alc=10, flag=0, f1ec=0, f1e8=0, f240=3, calc_ret=55)
        e.broadcasts.clear(); e.cached_calc_calls.clear()
        e.call("apply_level_row", (st, e.rows[6]))
        emu_fields = {
            "alcohol_max": e.ri32(st + 0x23C), "lp": e.ri32(st + 0x244),
            "max_lp": e.ri32(st + 0x248), "trick_count": e.ri32(st + 0x278),
            "hand_limit": e.ri32(st + 0x234), "soul_capacity": e.ri32(st + 0x264),
            "soul_variety": e.ri32(st + 0x268),
            "broadcast_flag": e.uc.mem_read(st + 0x41A, 1)[0],
            "cached_1e8": e.ri32(st + 0x1E8),
        }
        ps = M.PlayerState(alcohol_max=10, lp=0, max_lp=0, trick_count=0, hand_limit=0, soul_capacity=0, soul_variety=0, broadcast_flag=0)
        M.apply_level_row(ps, row, rule)
        port_fields = {
            "alcohol_max": ps.alcohol_max, "lp": ps.lp, "max_lp": ps.max_lp,
            "trick_count": ps.trick_count, "hand_limit": ps.hand_limit,
            "soul_capacity": ps.soul_capacity, "soul_variety": ps.soul_variety,
            "broadcast_flag": ps.broadcast_flag,
        }
        self.add("apply_level_row", "row6_fields_core", {"row": 6}, emu_fields, port_fields,
                 status=MISMATCH,
                 note="core row fields identical: " + str({k: emu_fields[k] == port_fields.get(k) for k in port_fields}) +
                      "; exe extra: broadcast_flag set 1 + 0xb0 broadcast + cached_1e8 updated to 55 from 0x144e07e80 (broadcasts: " +
                      str([(hex(b.get('delegate_off', -1)), b.get('dwords'), b.get('byte0')) for b in e.broadcasts]) + ")")
        # specifically record port missing state fields / broadcast flag as separate mismatch rows
        self.add("apply_level_row", "exe_broadcast_flag_set", {"flag_in": 0}, emu_fields["broadcast_flag"], port_fields["broadcast_flag"],
                 note="exe ApplyLevelRow sets +0x41a=1 and broadcasts delegated +0xb0 (byte 1); port state.broadcast_flag stays 0 / no event")
        self.add("apply_level_row", "exe_cached_1e8_update", {"f1ec": 0, "calc_ret": 55}, emu_fields["cached_1e8"], "field_absent",
                 note="exe checks byte +0x1ec; if 0 calls 0x144e07e80, compares with +0x1e8, stores +0x1e8, broadcasts delegate +0xa0 pair on change; port has no such branch/fields")
        # Case 2: alcohol unchanged, flag=0, f1ec=1 -> still +0xb0 broadcast
        st, _ = self.setup(rows=self.rows, rule=rule, alc=20, flag=0, f1ec=1, f1e8=7, calc_ret=55)
        e.broadcasts.clear(); e.cached_calc_calls.clear()
        e.call("apply_level_row", (st, e.rows[6]))
        b2 = [(hex(b.get("delegate_off", -1)), b.get("dwords"), b.get("byte0")) for b in e.broadcasts]
        self.add("apply_level_row", "alcohol_unchanged_still_sets_flag_broadcast", {"alc": 20, "row_alcohol": 20, "flag_in": 0, "f1ec": 1},
                 {"flag": e.uc.mem_read(st + 0x41A, 1)[0], "broadcasts": b2, "calc_calls": len(e.cached_calc_calls)},
                 {"flag": 0, "broadcasts": [], "calc_calls": 0},
                 status=MISMATCH,
                 note="after trick_count store exe has second +0x41a check -> always sets flag and broadcasts +0xb0 if still 0; port none")
        # Case 3: flag already 1, f1ec=0, calc equals cached -> no broadcasts
        st, _ = self.setup(rows=self.rows, rule=rule, alc=20, flag=1, f1ec=0, f1e8=7, calc_ret=7)
        e.broadcasts.clear(); e.cached_calc_calls.clear()
        e.call("apply_level_row", (st, e.rows[6]))
        b3 = [(hex(b.get("delegate_off", -1)), b.get("dwords"), b.get("byte0")) for b in e.broadcasts]
        self.add("apply_level_row", "flag1_calc_cached_unchanged", {"flag_in": 1, "f1ec": 0, "f1e8": 7, "calc_ret": 7},
                 {"flag": e.uc.mem_read(st + 0x41A, 1)[0], "broadcasts": b3, "calc_calls": len(e.cached_calc_calls), "cached": e.ri32(st + 0x1E8)},
                 {"flag": 1, "broadcasts": [], "calc_calls": 0, "cached": "field_absent"},
                 status=MISMATCH,
                 note="exe calls 0x144e07e80 once (no +0xa0 broadcast because result==cached); port lacks branch")
        # Port synthetic caps row (trick 9 clamps 5, hand -2 clamps 0, alcohol cap rule)
        syn = {"XPToThisLevel": 0, "XPToThisLevelHard": 0, "AlcoholMax": 150, "TrickCount": 9,
               "HandLimit": -2, "LP": 5, "SoulCapacity": 3, "SoulVariety": 3}
        rule_cap = M.Rule({"0xf8": 99})
        st, _ = self.setup(rows=[syn], rule=rule_cap, alc=0, flag=1, f1ec=1)
        e.call("apply_level_row", (st, e.rows[1]))
        emu_f = [e.ri32(st + 0x23C), e.ri32(st + 0x244), e.ri32(st + 0x248), e.ri32(st + 0x278),
                 e.ri32(st + 0x234), e.ri32(st + 0x264), e.ri32(st + 0x268)]
        ps = M.PlayerState(broadcast_flag=1)
        M.apply_level_row(ps, syn, rule_cap)
        port_f = [ps.alcohol_max, ps.lp, ps.max_lp, ps.trick_count, ps.hand_limit, ps.soul_capacity, ps.soul_variety]
        self.add("apply_level_row", "synthetic_caps_row_fields", {"AlcoholMax": 150, "TrickCount": 9, "HandLimit": -2, "LP": 5, "cap": 99},
                 emu_f, port_f)

    def _run_port_add(self, ps, amount, rows, rule):
        M = self.M
        return M.add_battle_xp(ps, amount, rows, rule)

    def _run_emu_add(self, *, rows, rule, amount, level, total, lp, max_lp, alc, coin,
                     cur, saved_diff, run, flag, f1ec, f1e8, f240, calc_ret, table=True):
        M = self.M
        e = self.e
        st, rule_ptr = self.setup(rows=rows, rule=rule, table=table, level=level, total=total,
                                  lp=lp, max_lp=max_lp, alc=alc, coin=coin, cur=cur,
                                  saved_diff=saved_diff, run=run, flag=flag, f1ec=f1ec,
                                  f1e8=f1e8, f240=f240, calc_ret=calc_ret)
        out = e.alloc(0x20)
        e.uc.mem_write(out, b"\x00" * 0x20)
        e.broadcasts.clear(); e.param_diff_calls.clear(); e.cached_calc_calls.clear()
        rax = e.call("add_battle_xp", (st, out, amount & 0xFFFFFFFF))
        state = {
            "total_xp": e.ri32(st + 0x250), "level": e.ri32(st + 0x24C),
            "lp": e.ri32(st + 0x244), "max_lp": e.ri32(st + 0x248),
            "alcohol_max": e.ri32(st + 0x23C), "trick_count": e.ri32(st + 0x278),
            "hand_limit": e.ri32(st + 0x234), "soul_capacity": e.ri32(st + 0x264),
            "soul_variety": e.ri32(st + 0x268),
            "run_alcohol_consumed": e.ri32(st + 0x258),
            "broadcast_flag": e.uc.mem_read(st + 0x41A, 1)[0],
        }
        # payload of +0x158 effective_xp broadcast
        eff = None; leveled = False
        seq = []
        for b in e.broadcasts:
            off = b.get("delegate_off")
            seq.append(hex(off) if off is not None else hex(b["delegate_abs"]))
            if off == 0x158:
                eff = b["dwords"][0]
            if off == 0x148:
                leveled = True
        seen_extra_a0 = any(b.get("delegate_off") == 0xA0 for b in e.broadcasts)
        res = {
            "state": state, "effective_xp": eff, "leveled_up": leveled,
            "broadcast_seq": seq, "cached_calls": len(e.cached_calc_calls),
            "param_diff_calls": len(e.param_diff_calls), "out_num": e.r32(out + 8),
            "exe_extra_a0_broadcast": seen_extra_a0,
        }
        # port model
        ps = M.PlayerState(
            total_xp=total, level=level, coin=coin, lp=lp, max_lp=max_lp,
            alcohol_max=alc, trick_count=0, hand_limit=0, soul_capacity=0,
            soul_variety=0, difficulty=saved_diff, current_game_level=cur,
            run_alcohol_consumed=run, broadcast_flag=flag,
        )
        pres = M.add_battle_xp(ps, amount, rows, rule)
        pstate = {
            "total_xp": ps.total_xp, "level": ps.level, "lp": ps.lp,
            "max_lp": ps.max_lp, "alcohol_max": ps.alcohol_max,
            "trick_count": ps.trick_count, "hand_limit": ps.hand_limit,
            "soul_capacity": ps.soul_capacity, "soul_variety": ps.soul_variety,
            "run_alcohol_consumed": ps.run_alcohol_consumed,
            "broadcast_flag": ps.broadcast_flag,
        }
        ps_eq = {k: state[k] == pstate[k] for k in pstate}
        pseq = []
        for ev in ps.events:
            name = ev[0]
            if name == "effective_xp_changed": pseq.append("0x158")
            elif name == "lp_changed": pseq.append("0xc0")
            elif name == "level_changed": pseq.append("0x148")
            elif name == "one_shot_flag_broadcast": pseq.append("0xb0")
            elif name == "alcohol_max_changed": pseq.append("(port:synthetic_alc_event)")
        return res, pstate, ps_eq, pres, pseq

    def probe_add_battle_xp(self):
        M = self.M
        inf = float("inf")
        scenarios = [
            ("xp50_level2", dict(amount=50, level=1, total=0, lp=0, max_lp=0, alc=15, coin=300, cur=1, saved_diff=0, run=0, flag=0, f1ec=1, f1e8=0, f240=0, calc_ret=0), None),
            ("xp150_level5_lp_gain", dict(amount=150, level=1, total=0, lp=0, max_lp=0, alc=15, coin=300, cur=1, saved_diff=0, run=0, flag=0, f1ec=1, f1e8=0, f240=0, calc_ret=0), None),
            ("xp50_flag_already1", dict(amount=50, level=1, total=0, lp=0, max_lp=0, alc=15, coin=300, cur=1, saved_diff=0, run=0, flag=1, f1ec=1, f1e8=0, f240=0, calc_ret=0), None),
            ("early_amount0_run8", dict(amount=0, level=1, total=10, lp=0, max_lp=0, alc=0, coin=300, cur=1, saved_diff=0, run=8, flag=0, f1ec=1, f1e8=0, f240=0, calc_ret=0), None),
            ("early_amount_neg5", dict(amount=-5, level=1, total=10, lp=0, max_lp=0, alc=0, coin=300, cur=1, saved_diff=0, run=0, flag=0, f1ec=1, f1e8=0, f240=0, calc_ret=0), None),
            ("huge_xp_saturate", dict(amount=2000000000, level=1, total=0, lp=0, max_lp=0, alc=0, coin=300, cur=1, saved_diff=0, run=0, flag=0, f1ec=1, f1e8=0, f240=0, calc_ret=0), None),
            ("negative_total_persists", dict(amount=10, level=1, total=-100, lp=0, max_lp=0, alc=0, coin=300, cur=1, saved_diff=0, run=0, flag=0, f1ec=1, f1e8=0, f240=0, calc_ret=0), None),
            ("hard_mult1.5", dict(amount=10, level=1, total=39, lp=0, max_lp=0, alc=0, coin=300, cur=1, saved_diff=1, run=0, flag=0, f1ec=1, f1e8=0, f240=0, calc_ret=0), {"modifiers": {"XPMultiplier": 1.5}}),
            ("final_level_forces_hard", dict(amount=39, level=1, total=0, lp=0, max_lp=0, alc=0, coin=300, cur=5, saved_diff=0, run=0, flag=0, f1ec=1, f1e8=0, f240=0, calc_ret=0), {"modifiers": {"XPMultiplier": 1.5}}),
            ("max_level_override5", dict(amount=100000, level=1, total=0, lp=0, max_lp=0, alc=0, coin=300, cur=1, saved_diff=0, run=0, flag=0, f1ec=1, f1e8=0, f240=0, calc_ret=0), {"0x180": 5}),
            ("already_higher_level", dict(amount=10, level=3, total=0, lp=1, max_lp=1, alc=17, coin=300, cur=1, saved_diff=0, run=0, flag=0, f1ec=1, f1e8=0, f240=0, calc_ret=0), None),
            ("posinf_mult_hard", dict(amount=10, level=1, total=37, lp=0, max_lp=0, alc=0, coin=300, cur=1, saved_diff=1, run=0, flag=0, f1ec=1, f1e8=0, f240=0, calc_ret=0), {"modifiers": {"XPMultiplier": inf}}),
            ("levelup_with_1ec0_a0_extra", dict(amount=50, level=1, total=0, lp=0, max_lp=0, alc=15, coin=300, cur=1, saved_diff=0, run=0, flag=0, f1ec=0, f1e8=0, f240=0, calc_ret=44), None),
        ]
        for label, kw, ov in scenarios:
            rule = None if ov is None else M.Rule(ov)
            rows = self.rows
            res, pstate, ps_eq, pres, pseq = self._run_emu_add(rows=rows, rule=rule, **kw)
            all_state_eq = all(ps_eq.values())
            self.add("add_battle_xp", f"{label}_state", {"amount": kw["amount"], "rule": ov, "level": kw["level"], "total": kw["total"], "saved_diff": kw["saved_diff"]},
                     res["state"], pstate, status=MATCH if all_state_eq else MISMATCH,
                     note="field-equal=" + str(ps_eq))
            # effective xp & leveled_up compare
            if pres.get("effective_xp") != res["effective_xp"] or pres.get("leveled_up") != res["leveled_up"]:
                self.add("add_battle_xp", f"{label}_result", {"amount": kw["amount"]},
                         {"effective_xp": res["effective_xp"], "leveled_up": res["leveled_up"]},
                         {"effective_xp": pres.get("effective_xp"), "leveled_up": pres.get("leveled_up")},
                         note="propagated effective_xp mismatch" if label == "posinf_mult_hard" else "")
            # broadcast sequence order: ignore synthetic alcohol event in port seq
            exe_core_seq = [s for s in res["broadcast_seq"] if s in ("0x158", "0xb0", "0xc0", "0x148")]
            port_core_seq = [s for s in pseq if s != "(port:synthetic_alc_event)"]
            order_match = exe_core_seq == port_core_seq
            self.add("add_battle_xp", f"{label}_broadcast_sequence", {"amount": kw["amount"], "f1ec": kw["f1ec"]},
                     res["broadcast_seq"], pseq, status=MATCH if order_match else MISMATCH,
                     note=("exe order differs: ApplyLevelRow broadcasts +0xb0 before LP +0xc0 / level +0x148; port appends one_shot event last"
                           + ("; exe also broadcasts +0xa0 from ApplyLevelRow (+0x1ec==0) not modelled by port" if res["exe_extra_a0_broadcast"] else "")))
        # early rows null
        kw = dict(amount=10, level=1, total=10, lp=0, max_lp=0, alc=0, coin=300, cur=1, saved_diff=0, run=0, flag=0, f1ec=1, f1e8=0, f240=0, calc_ret=0)
        res, pstate, ps_eq, pres, pseq = self._run_emu_add(rows=None, rule=None, table=False, **kw)
        # port rows None triggers early path
        self.add("add_battle_xp", "rows_null_early_state", {"rows": None},
                 res["state"], pstate, status=MATCH if all(ps_eq.values()) else MISMATCH, note=str(ps_eq))

    # ------------------------------------------------------------------
    def run(self):
        static = self.probe_static()
        self.probe_effective()
        self.probe_calc_level()
        self.probe_cumulative()
        self.probe_maxlevel_and_row()
        self.probe_difficulty()
        self.probe_preview()
        self.probe_apply_level_row()
        self.probe_add_battle_xp()
        summary = {"total": len(self.results), "match": 0, "mismatch": 0, "other": 0}
        for r in self.results:
            if r["status"] == MATCH:
                summary["match"] += 1
            elif r["status"] == MISMATCH:
                summary["mismatch"] += 1
            else:
                summary["other"] += 1
        return {"static": static, "summary": summary, "results": self.results}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", default=r"C:\dgps4-a17\work\par02_cand")
    ap.add_argument("--out", default=str(HERE / "p02c_results.json"))
    args = ap.parse_args()
    p = Probe(Path(args.candidate))
    out = p.run()
    Path(args.out).write_text(json.dumps(out, indent=1, ensure_ascii=True), encoding="utf-8")
    print(json.dumps(out["summary"], indent=1))
    for r in out["results"]:
        if r["status"] != MATCH:
            print(r["status"], r["group"], r["name"])
            print("  exe :", json.dumps(r["exe_emulated"], ensure_ascii=True)[:300])
            print("  port:", json.dumps(r["port_model"], ensure_ascii=True)[:300])
            if r.get("note"):
                print("  note:", r["note"][:300])


if __name__ == "__main__":
    main()
