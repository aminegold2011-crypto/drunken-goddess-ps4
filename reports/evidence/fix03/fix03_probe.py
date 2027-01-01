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
        e.progress_calls.clear()
        e.progress_ptr = 0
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
            (0x201, 37, {"modifiers": {"XPMultiplier": 1.5}}, "difficulty_0x201_lowbyte1"),
            (0x1FF, 37, {"modifiers": {"XPMultiplier": 1.5}}, "difficulty_0x1ff_lowbyte255"),
            (1, 0, {"modifiers": {"XPMultiplier": float("nan")}}, "hard_nan_0"),
            (1, 0, {"modifiers": {"XPMultiplier": float("-inf")}}, "hard_neginf_0"),
            (1, -5, {"modifiers": {"XPMultiplier": float("-inf")}}, "hard_neginf_neg5"),
            (1, 37, {"modifiers": {"XPMultiplier": -0.0}}, "hard_negzero_37"),
            (1, 37, None, "hard_rulenull_total37"),
            (1, -5, {"modifiers": {"XPMultiplier": float("nan")}}, "hard_nan_neg5"),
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
                note = ("exe 0x144e07f57 call qword [rip+0x1aea9b3] -> IAT 0x1468f2910 "
                        "_finite: _finite(+inf)=0 -> je 0x144e07f69 loads 1.0f at 0x146926338; "
                        "port f32_finite_nonneg_or_one also replaces +inf with 1.0f")
            elif label.startswith("hard_nan") or label.startswith("hard_neginf"):
                note = ("exe _finite(NaN/-inf)=0 -> fallback 1.0f; port f32_finite_nonneg_or_one -> 1.0f")
            elif label.startswith("hard_negzero"):
                note = ("exe _finite(-0.0)=1 then comiss/jae keeps -0.0; product floors to 0; "
                        "port isfinite && >=0 keeps -0.0")
            elif label.startswith("difficulty_0x"):
                note = "exe reads uint8 difficulty (dl / r8b); port masks & 0xFF"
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
            (0x1FF, 30, None, "difficulty_0x1ff_xp30"),
            (0x100, 30, None, "difficulty_0x100_xp30"),
            (0x301, 33, None, "difficulty_0x301_xp33"),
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
        self.test_cumulative(self.rows, 0x100, None, "difficulty_0x100_normal_lowbyte0")
        self.test_cumulative(self.rows, 0x201, None, "difficulty_0x201_hard_lowbyte1")
        self.test_cumulative(self.rows, 0x1FF, None, "difficulty_0x1ff_normal_lowbyte255")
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
            ("posinf_mult_zero", 1, {"coin": 50, "level": 1, "total_xp": 0}, {"modifiers": {"XPMultiplier": float("inf")}}, self.rows),
            ("posinf_mult_normal_ignored", 0, {"coin": 50, "level": 1, "total_xp": 37}, {"modifiers": {"XPMultiplier": float("inf")}}, self.rows),
            ("difficulty_0x201_mult1.5", 0x201, {"coin": 50, "level": 1, "total_xp": 22}, {"modifiers": {"XPMultiplier": 1.5}}, self.rows),
            ("difficulty_0x1ff_mult1.5", 0x1FF, {"coin": 50, "level": 1, "total_xp": 22}, {"modifiers": {"XPMultiplier": 1.5}}, self.rows),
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
            if label.startswith("difficulty_0x"):
                note = "exe truncates difficulty to r8b (low byte); port model masks & 0xFF"
            if label.startswith("posinf_mult"):
                note = "+inf XPMultiplier: real _finite(+inf)=0 -> 1.0f fallback; effective_total_xp=total propagated into preview"
            self.add("get_difficulty_preview", label, {"difficulty": diff, "state": state_d, "rule": ov}, emu, port, note=note)

    def set_progress(self, p2b0=0, p248=0):
        e = self.e
        p = e.alloc(0x300)
        e.uc.mem_write(p, b"\x00" * 0x300)
        e.wi32(p + 0x2B0, p2b0)
        e.wi32(p + 0x248, p248)
        e.progress_ptr = p
        return p

    @staticmethod
    def _s32(v):
        v &= 0xFFFFFFFF
        return v - 0x100000000 if (v & 0x80000000) else v

    def _emu_events(self):
        out = []
        for b in self.e.broadcasts:
            off = b.get("delegate_off")
            d = b.get("dwords") or []
            if off == 0xB0:
                out.append(["0xb0", b.get("byte0")])
            elif off == 0xA0:
                out.append(["0xa0", [d[0], d[1]] if len(d) >= 2 else d])
            elif off in (0xC0, 0x148):
                out.append([hex(off), [d[0], d[1]] if len(d) >= 2 else d])
            elif off == 0x158:
                out.append(["0x158", [d[0]] if d else []])
            else:
                out.append([hex(off) if off is not None else hex(b["delegate_abs"]), d])
        return out

    @staticmethod
    def _port_events(ps):
        out = []
        for ev in ps.events:
            name = ev[0]
            payload = ev[1] if len(ev) > 1 else None
            if name == "one_shot_flag_broadcast":
                out.append(["0xb0", 1])
            elif name == "cached_alcohol_changed":
                out.append(["0xa0", [int(payload[0]), int(payload[1])]])
            elif name == "lp_changed":
                out.append(["0xc0", [int(payload[0]), int(payload[1])]])
            elif name == "level_changed":
                out.append(["0x148", [int(payload[0]), int(payload[1])]])
            elif name == "effective_xp_changed":
                out.append(["0x158", [int(payload)]])
            else:
                out.append(["?" + name, payload])
        return out

    def _emu_state(self, st):
        e = self.e
        return {
            "total_xp": e.ri32(st + 0x250), "level": e.ri32(st + 0x24C),
            "coin": e.ri32(st + 0x238), "lp": e.ri32(st + 0x244),
            "max_lp": e.ri32(st + 0x248), "alcohol_max": e.ri32(st + 0x23C),
            "trick_count": e.ri32(st + 0x278), "hand_limit": e.ri32(st + 0x234),
            "soul_capacity": e.ri32(st + 0x264), "soul_variety": e.ri32(st + 0x268),
            "difficulty": e.ri32(st + 0x254),
            "current_game_level": e.ri32(st + 0x19C),
            "run_alcohol_consumed": e.ri32(st + 0x258),
            "broadcast_flag": e.uc.mem_read(st + 0x41A, 1)[0],
            "cached_alcohol_flag": e.uc.mem_read(st + 0x1EC, 1)[0],
            "cached_alcohol": e.ri32(st + 0x1E8),
            "alcohol_max_base": e.ri32(st + 0x240),
        }

    def _apply_case(self, label, *, row_spec, row_index, rule, ov, st_kw, prog=None,
                    rows_list=None):
        M = self.M
        e = self.e
        rows = rows_list if rows_list is not None else self.rows
        st, rule_ptr = self.setup(
            rows=rows, rule=rule,
            level=st_kw.get("level", 1), total=st_kw.get("total_xp", 0),
            lp=st_kw.get("lp", 0), max_lp=st_kw.get("max_lp", 0),
            alc=st_kw.get("alcohol_max", 0), coin=st_kw.get("coin", 300),
            cur=st_kw.get("current_game_level", 1),
            saved_diff=st_kw.get("difficulty", 0),
            run=st_kw.get("run_alcohol_consumed", 0),
            flag=st_kw.get("broadcast_flag", 0),
            f1ec=st_kw.get("cached_alcohol_flag", 0),
            f1e8=st_kw.get("cached_alcohol", 0),
            f240=st_kw.get("alcohol_max_base", 0))
        if prog is not None:
            self.set_progress(prog[0], prog[1])
        e.broadcasts.clear(); e.cached_calc_calls.clear(); e.progress_calls.clear()
        row_ptr = e.rows[row_index]
        e.call("apply_level_row", (st, row_ptr))
        emu_state = self._emu_state(st)
        emu_events = self._emu_events()
        emu_calls = len(e.progress_calls)
        ps = M.PlayerState(**st_kw)
        M.apply_level_row(ps, row_spec, rule,
                          prog[0] if prog else 0, prog[1] if prog else 0)
        port_state = ps.as_dict()
        port_events = self._port_events(ps)
        inputs = {"state": st_kw, "row_index": row_index, "rule": ov,
                  "progress": list(prog) if prog else None}
        self.add("apply_level_row", f"{label}_state", inputs, emu_state, port_state)
        self.add("apply_level_row", f"{label}_events", inputs, emu_events, port_events,
                 note="real 0x144e07e80 executed; canonical delegate broadcasts")
        expect_calls = 1 if st_kw.get("cached_alcohol_flag", 0) == 0 else 0
        self.add("apply_level_row", f"{label}_progress_lookup_calls", inputs,
                 emu_calls, expect_calls,
                 note="0x144e0b870 called once iff byte[+0x1ec]==0")

    def probe_apply_level_row(self):
        M = self.M
        row6 = self.rows[5]  # LP2, Trick1, Hand4, Alcohol20
        self._apply_case("row6_flag0_f1ec0_change", row_spec=row6, row_index=6,
                         rule=M.Rule(), ov=None,
                         st_kw={"alcohol_max": 10, "broadcast_flag": 0,
                                "cached_alcohol_flag": 0, "cached_alcohol": 0,
                                "alcohol_max_base": 3})
        self._apply_case("row6_flag1_f1ec0_change", row_spec=row6, row_index=6,
                         rule=M.Rule(), ov=None,
                         st_kw={"alcohol_max": 10, "broadcast_flag": 1,
                                "cached_alcohol_flag": 0, "cached_alcohol": 0,
                                "alcohol_max_base": 3})
        self._apply_case("row6_flag1_f1ec0_same_cached", row_spec=row6, row_index=6,
                         rule=M.Rule(), ov=None,
                         st_kw={"alcohol_max": 10, "broadcast_flag": 1,
                                "cached_alcohol_flag": 0, "cached_alcohol": 23,
                                "alcohol_max_base": 3})
        self._apply_case("row6_flag0_f1ec1_alc_unchanged", row_spec=row6, row_index=6,
                         rule=M.Rule(), ov=None,
                         st_kw={"alcohol_max": 20, "broadcast_flag": 0,
                                "cached_alcohol_flag": 1, "cached_alcohol": 7})
        self._apply_case("row6_flag0_f1ec1_alc_changed", row_spec=row6, row_index=6,
                         rule=M.Rule(), ov=None,
                         st_kw={"alcohol_max": 10, "broadcast_flag": 0,
                                "cached_alcohol_flag": 1, "cached_alcohol": 7})
        self._apply_case("row6_flag1_f1ec1_alc_changed", row_spec=row6, row_index=6,
                         rule=M.Rule(), ov=None,
                         st_kw={"alcohol_max": 10, "broadcast_flag": 1,
                                "cached_alcohol_flag": 1, "cached_alcohol": 7})
        self._apply_case("row6_flag0_f1ec0_progress", row_spec=row6, row_index=6,
                         rule=M.Rule(), ov=None,
                         st_kw={"alcohol_max": 10, "broadcast_flag": 0,
                                "cached_alcohol_flag": 0, "cached_alcohol": 0,
                                "alcohol_max_base": 3}, prog=(5, 7))
        self._apply_case("row6_flag1_f1ec0_progress_cap", row_spec=row6, row_index=6,
                         rule=M.Rule(), ov=None,
                         st_kw={"alcohol_max": 20, "broadcast_flag": 1,
                                "cached_alcohol_flag": 0, "cached_alcohol": 0,
                                "alcohol_max_base": 90}, prog=(5, 7))
        syn = {"XPToThisLevel": 0, "XPToThisLevelHard": 0, "AlcoholMax": 150,
               "TrickCount": 9, "HandLimit": -2, "LP": 5,
               "SoulCapacity": 3, "SoulVariety": 3}
        self._apply_case("synthetic_caps_flag1", row_spec=syn, row_index=1,
                         rule=M.Rule({"0xf8": 99}), ov={"0xf8": 99},
                         st_kw={"alcohol_max": 0, "broadcast_flag": 1,
                                "cached_alcohol_flag": 1},
                         rows_list=[syn])
        syn_neg = {"XPToThisLevel": 0, "XPToThisLevelHard": 0, "AlcoholMax": -5,
                   "TrickCount": -2, "HandLimit": -3, "LP": -1,
                   "SoulCapacity": -4, "SoulVariety": -5}
        self._apply_case("synthetic_negative_fields", row_spec=syn_neg, row_index=1,
                         rule=M.Rule(), ov=None,
                         st_kw={"alcohol_max": 10, "broadcast_flag": 0,
                                "cached_alcohol_flag": 1},
                         rows_list=[syn_neg])
        self._apply_case("row6_rule_cap_negative", row_spec=row6, row_index=6,
                         rule=M.Rule({"0xf8": -5}), ov={"0xf8": -5},
                         st_kw={"alcohol_max": 10, "broadcast_flag": 1,
                                "cached_alcohol_flag": 1})
        self._apply_case("row6_rule_null_cap", row_spec=row6, row_index=6,
                         rule=None, ov="null",
                         st_kw={"alcohol_max": 10, "broadcast_flag": 0,
                                "cached_alcohol_flag": 1})
        row1 = self.rows[0]
        self._apply_case("row1_flag0_f1ec0_defaults", row_spec=row1, row_index=1,
                         rule=M.Rule(), ov=None, st_kw={})

    def probe_calc_cached_alcohol(self):
        M = self.M
        e = self.e
        cases = [
            ("zero", 0, 0, None, 0, 0),
            ("base_plus_alc", 10, 5, None, 0, 0),
            ("progress_nonzero", 10, 5, None, 3, 4),
            ("progress_negative_floor0", 10, 5, None, -20, -1),
            ("cap_clamp", 10, 5, {"0xf8": 12}, 0, 0),
            ("cap_negative_zero", 10, 5, {"0xf8": -3}, 0, 0),
            ("rule_null_sum", 10, 5, "null", 0, 0),
            ("int_overflow_saturates", 2000000000, 2000000000, "null", 0, 0),
            ("intmax_cap_rule", 2000000000, 2000000000, {"0xf8": 2147483647}, 0, 0),
            ("progress_cap_clamp", 10, 5, {"0xf8": 19}, 3, 4),
        ]
        for label, alc, base, ov, p2b0, p248 in cases:
            rule = None if ov in (None, "null") else M.Rule(ov)
            st, _ = self.setup(rows=self.rows, rule=rule, alc=alc, f240=base)
            if p2b0 or p248:
                self.set_progress(p2b0, p248)
            e.progress_calls.clear()
            raw = e.call("calc_cached_alcohol", (st,))
            emu = self._s32(raw)
            calls = len(e.progress_calls)
            ps = M.PlayerState(alcohol_max=alc, alcohol_max_base=base)
            port = M.calc_cached_alcohol(ps, rule, p2b0, p248)
            self.add("calc_cached_alcohol", label,
                     {"alcohol_max": alc, "alcohol_max_base": base, "rule": ov,
                      "progress_2b0": p2b0, "progress_248": p248},
                     emu, port, note=f"progress_lookup_calls={calls}")

    def _run_port_add(self, ps, amount, rows, rule):
        M = self.M
        return M.add_battle_xp(ps, amount, rows, rule)

    def _run_emu_add(self, *, rows, rule, amount, level, total, lp, max_lp, alc, coin,
                     cur, saved_diff, run, flag, f1ec, f1e8, f240, calc_ret=0, table=True):
        M = self.M
        e = self.e
        st, rule_ptr = self.setup(rows=rows, rule=rule, table=table, level=level, total=total,
                                  lp=lp, max_lp=max_lp, alc=alc, coin=coin, cur=cur,
                                  saved_diff=saved_diff, run=run, flag=flag, f1ec=f1ec,
                                  f1e8=f1e8, f240=f240, calc_ret=calc_ret)
        out = e.alloc(0x20)
        e.uc.mem_write(out, b"\x00" * 0x20)
        e.broadcasts.clear(); e.param_diff_calls.clear(); e.cached_calc_calls.clear()
        e.progress_calls.clear()
        e.call("add_battle_xp", (st, out, amount & 0xFFFFFFFF))
        state = self._emu_state(st)
        seq = self._emu_events()
        eff = None
        leveled = False
        for ev in seq:
            if ev[0] == "0x158" and ev[1]:
                eff = ev[1][0]
            if ev[0] == "0x148":
                leveled = True
        res = {
            "state": state, "effective_xp": eff, "leveled_up": leveled,
            "broadcast_seq": seq, "progress_lookup_calls": len(e.progress_calls),
            "param_diff_calls": len(e.param_diff_calls), "out_num": e.r32(out + 8),
        }
        ps = M.PlayerState(
            total_xp=total, level=level, coin=coin, lp=lp, max_lp=max_lp,
            alcohol_max=alc, trick_count=0, hand_limit=0, soul_capacity=0,
            soul_variety=0, difficulty=saved_diff, current_game_level=cur,
            run_alcohol_consumed=run, broadcast_flag=flag,
            cached_alcohol_flag=f1ec, cached_alcohol=f1e8,
            alcohol_max_base=f240,
        )
        pres = M.add_battle_xp(ps, amount, rows, rule)
        pstate = ps.as_dict()
        ps_eq = {k: state.get(k) == pstate.get(k) for k in pstate}
        pseq = self._port_events(ps)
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
            ("levelup_with_1ec0_a0_extra", dict(amount=50, level=1, total=0, lp=0, max_lp=0, alc=15, coin=300, cur=1, saved_diff=0, run=0, flag=0, f1ec=0, f1e8=0, f240=0, calc_ret=0), None),
            ("levelup_flag0_f1ec0_a0_b0_order", dict(amount=50, level=1, total=0, lp=0, max_lp=0, alc=15, coin=300, cur=1, saved_diff=0, run=0, flag=0, f1ec=0, f1e8=0, f240=0, calc_ret=0), None),
            ("levelup_flag1_f1ec0_cached_same", dict(amount=50, level=1, total=0, lp=0, max_lp=0, alc=15, coin=300, cur=1, saved_diff=0, run=0, flag=1, f1ec=0, f1e8=16, f240=0, calc_ret=0), None),
            ("levelup_flag0_f1ec1_alc_changed", dict(amount=50, level=1, total=0, lp=0, max_lp=0, alc=15, coin=300, cur=1, saved_diff=0, run=0, flag=0, f1ec=1, f1e8=0, f240=0, calc_ret=0), None),
            ("levelup_flag1_f1ec0_base5", dict(amount=50, level=1, total=0, lp=0, max_lp=0, alc=15, coin=300, cur=1, saved_diff=0, run=0, flag=1, f1ec=0, f1e8=0, f240=5, calc_ret=0), None),
            ("xp150_flag0_f1ec0_lp_c0_order", dict(amount=150, level=1, total=0, lp=0, max_lp=0, alc=15, coin=300, cur=1, saved_diff=0, run=0, flag=0, f1ec=0, f1e8=0, f240=0, calc_ret=0), None),
            ("posinf_mult_hard_flag0_f1ec0", dict(amount=10, level=1, total=37, lp=0, max_lp=0, alc=0, coin=300, cur=1, saved_diff=1, run=0, flag=0, f1ec=0, f1e8=0, f240=0, calc_ret=0), {"modifiers": {"XPMultiplier": inf}}),
        ]
        for label, kw, ov in scenarios:
            rule = None if ov is None else M.Rule(ov)
            rows = self.rows
            res, pstate, ps_eq, pres, pseq = self._run_emu_add(rows=rows, rule=rule, **kw)
            all_state_eq = all(ps_eq.values())
            self.add("add_battle_xp", f"{label}_state", {"amount": kw["amount"], "rule": ov, "level": kw["level"], "total": kw["total"], "saved_diff": kw["saved_diff"], "f1ec": kw["f1ec"], "f1e8": kw["f1e8"], "f240": kw["f240"]},
                     res["state"], pstate, status=MATCH if all_state_eq else MISMATCH,
                     note="field-equal=" + str(ps_eq))
            if pres.get("effective_xp") != res["effective_xp"] or pres.get("leveled_up") != res["leveled_up"]:
                self.add("add_battle_xp", f"{label}_result", {"amount": kw["amount"]},
                         {"effective_xp": res["effective_xp"], "leveled_up": res["leveled_up"]},
                         {"effective_xp": pres.get("effective_xp"), "leveled_up": pres.get("leveled_up")},
                         note="propagated effective_xp mismatch")
            self.add("add_battle_xp", f"{label}_broadcast_sequence", {"amount": kw["amount"], "f1ec": kw["f1ec"], "f1e8": kw["f1e8"], "f240": kw["f240"]},
                     res["broadcast_seq"], pseq,
                     status=MATCH if res["broadcast_seq"] == pseq else MISMATCH,
                     note=f"progress_lookup_calls={res['progress_lookup_calls']}")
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
        self.probe_calc_cached_alcohol()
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
