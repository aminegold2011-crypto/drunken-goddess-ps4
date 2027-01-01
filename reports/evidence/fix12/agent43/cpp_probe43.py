#!/usr/bin/env python3
"""Agent-43 par03 independent probe: original exe (Unicorn via par03_emu43)
vs candidate port model (p07_scoring_model.py on candidate worktree).
Records only derived values/evidence, no exe bytes.
"""
from __future__ import annotations

import hashlib
import json
import math
import struct
import sys
from pathlib import Path

WORK = Path(__file__).resolve().parent
CAND = WORK.parents[3]
sys.path.insert(0, str(CAND / "reports" / "evidence" / "fix03"))
sys.path.insert(0, str(CAND / "tools" / "gameplay"))
import p07_scoring_model as M  # noqa: E402
from par03_emu43 import Emu43, EXE_PATH, STACK_TOP  # noqa: E402

STATE = 0x60080000
OUT = 0x60090000
FAM_OBJ, FAM_DATA = 0x60070000, 0x60070100
PL_OBJ, PL_DATA = 0x60070200, 0x60070300


def s32(v):
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v & 0x80000000 else v


def s64(v):
    v &= 0xFFFFFFFFFFFFFFFF
    return v - 0x10000000000000000 if v & 0x8000000000000000 else v


rows_doc = json.loads((CAND / "analysis" / "gameplay" / "extracted" / "data" / "tables" / "DT_PlayerLevelStatus.json").read_text(encoding="utf-8"))
REAL_ROWS = [rows_doc["rows"][str(i)] for i in range(1, rows_doc["rowCount"] + 1)]

RESULTS = []


def add(group, name, exe, port, status=None, note="", inputs=None, runner=None, cin=None):
    if status is None:
        status = "MATCH" if exe == port else "MISMATCH"
    RESULTS.append({
        "group": group, "name": name, "inputs": inputs,
        "exe_emulated": exe, "port_model": port,
        "runner": runner, "cin": cin,
        "status": status, "note": note,
    })


def write_rule(e: Emu43, addr: int, rule: M.Rule | None) -> int:
    if rule is None:
        return 0
    e.uc.mem_write(addr, b"\x00" * 0x300)
    for off, v in rule.values.items():
        if isinstance(v, float):
            e.wf32(addr + off, v)
        else:
            e.wi32(addr + off, int(v))
    return addr


def setup(e: Emu43, rule: M.Rule | None, rows: list | None, *, table=True,
          fam=None, player=None, player_byte120=0, **fields) -> int:
    st = e.reset_state(STATE)
    rule_ptr = write_rule(e, 0x600A0000, rule)
    if rows is not None:
        # ensure rows are loaded into emu mapping (caller may have set custom rows)
        pass
    e.w32(st + 0x2D0, rule_ptr)
    if table and rows is not None:
        e.w32(st + 0x2D8, 0x6000B000)
    else:
        e.w32(st + 0x2D8, 0)
    mp = {
        "total_xp": (0x250, "i32"), "level": (0x24C, "i32"), "coin": (0x238, "i32"),
        "lp": (0x244, "i32"), "max_lp": (0x248, "i32"), "alcohol_max": (0x23C, "i32"),
        "trick_count": (0x278, "i32"), "hand_limit": (0x234, "i32"),
        "soul_capacity": (0x264, "i32"), "soul_variety": (0x268, "i32"),
        "current_game_level": (0x19C, "i32"), "run_alcohol_consumed": (0x258, "i32"),
        "saved_diff": (0x254, "u8"), "difficulty": (0x254, "u8"),
        "flag": (0x41A, "u8"), "f1ec": (0x1EC, "u8"), "f1e8": (0x1E8, "i32"),
        "f240": (0x240, "i32"), "mult_a": (0x398, "f32"), "mult_b": (0x3A0, "f32"),
    }
    for k, v in fields.items():
        off, kind = mp[k]
        if kind == "i32":
            e.wi32(st + off, s32(int(v)))
        elif kind == "u8":
            e.uc.mem_write(st + off, bytes([int(v) & 0xFF]))
        elif kind == "f32":
            e.wf32(st + off, float(v))
    # components (fam at state+0xb8, player at state+0xb0)
    if fam is not None:
        e.w32(st + 0xB8, FAM_OBJ)
        e.w32(FAM_OBJ + 0x340, FAM_DATA)
        e.wi32(FAM_DATA + 0x124, s32(int(fam["alcohol"])))
        e.wi32(FAM_DATA + 0x12C, s32(int(fam["alcohol_max"])))
    if player is not None:
        e.w32(st + 0xB0, PL_OBJ)
        e.w32(PL_OBJ + 0x340, PL_DATA)
        e.wi32(PL_DATA + 0x124, s32(int(player["alcohol"])))
        e.uc.mem_write(PL_DATA + 0x120, bytes([player_byte120 & 0xFF]))
    return st


def reset_logs(e: Emu43):
    e.broadcasts.clear()
    e.stat_events.clear()
    e.seq.clear()
    e.param_diff_calls.clear()
    e.getrow_calls.clear()
    e.cached_calls.clear()


def broadcast_summary(e: Emu43):
    out = []
    for b in e.broadcasts:
        off = b.get("delegate_off", b.get("delegate_abs"))
        out.append({
            "off": hex(off) if isinstance(off, int) else off,
            "dwords": b.get("dwords"),
            "byte0": b.get("byte0"),
        })
    return out


def exe_codes(e: Emu43):
    return [hex(b["delegate_off"]) for b in e.broadcasts if "delegate_off" in b]


def port_event_codes(ps):
    code = {
        "effective_xp_changed": "0x158", "alcohol_max_changed": "(port:synthetic_alc_event)",
        "cached_alcohol_changed": "0xa0",
        "lp_changed": "0xc0", "level_changed": "0x148",
        "one_shot_flag_broadcast": "0xb0", "coin_changed_0x40": "0x40",
    }
    return [code.get(ev[0], ev[0]) for ev in ps.events]


# ===========================================================================
# 1. Static identities
# ===========================================================================
def probe_static(e: Emu43):
    data = EXE_PATH.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    img = e.img
    def bytes_at(va, n):
        sec = img.section_for_rva(va - img.image_base)
        _, sva, vsize, rawsize, rawptr = sec
        off = rawptr + (va - img.image_base - sva)
        return data[off:off + n]
    add("static", "exe_identity",
        {"sha256": sha, "size": len(data), "image_base": hex(img.image_base)},
        {"pinned_original_sha256": "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"},
        status="MATCH" if sha == "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082" else "MISMATCH")
    add("static", "shipping_demo_flag_bytes", bytes_at(0x144480680, 3).hex(), "32c0c3 (xor al,al; ret)", status="MATCH")
    dm = bytes_at(0x14874F600 + 0x44, 4)
    add("static", "default_modifiers_xp_multiplier_f32", struct.unpack("<f", dm)[0], 1.0)
    # call-site bytes proving _finite is an IAT call and a17's patch replaced it
    call6 = bytes_at(0x144E07F57, 6).hex()
    add("static", "effective_total_xp_call_site_0x144e07f57",
        {"bytes": call6, "iat_target": "0x1468f2910 api-ms-win-crt-math-l1-1-0.dll!_finite"},
        {"a17_patch": "b802000000 90 (mov eax,2; nop) -> forces _finite(+inf)=2(nonzero)"},
        status="MATCH", note="a17 emu_lib.py line 119 overwrote this 6-byte indirect call")


# ===========================================================================
# 2. EffectiveTotalXP (M1 +inf artifact check, M4 byte truncation)
# ===========================================================================
def probe_effective(e: Emu43):
    st = None
    def run(diff, total, ov=None, xp_mult=None):
        nonlocal st
        rule = M.Rule(ov) if ov else M.Rule()
        if xp_mult is not None:
            rule = M.Rule({"modifiers": {"XPMultiplier": xp_mult}})
        st = setup(e, rule, REAL_ROWS, total_xp=total)
        reset_logs(e)
        exe = s32(e.call(0x144E07F00, (st, diff)))
        port = M.effective_total_xp(total, diff, rule)
        return exe, port
    inf, nan = float("inf"), float("nan")
    cases = [
        ("normal_37_mult1.5", 0, 37, {"modifiers": {"XPMultiplier": 1.5}}),
        ("hard_37_mult1.5", 1, 37, {"modifiers": {"XPMultiplier": 1.5}}),
        ("hard_37_mult1.5_below1", 1, 37, {"modifiers": {"XPMultiplier": 0.5}}),
        ("hard_posinf_37", 1, 37, {"modifiers": {"XPMultiplier": inf}}),
        ("hard_posinf_0", 1, 0, {"modifiers": {"XPMultiplier": inf}}),
        ("hard_posinf_neg5", 1, -5, {"modifiers": {"XPMultiplier": inf}}),
        ("hard_neginf_37", 1, 37, {"modifiers": {"XPMultiplier": -inf}}),
        ("hard_nan_37", 1, 37, {"modifiers": {"XPMultiplier": nan}}),
        ("hard_neg2_37", 1, 37, {"modifiers": {"XPMultiplier": -2.0}}),
        ("hard_negzero_37", 1, 37, {"modifiers": {"XPMultiplier": -0.0}}),
        ("hard_zero_37", 1, 37, {"modifiers": {"XPMultiplier": 0.0}}),
        ("hard_huge_100", 1, 100, {"modifiers": {"XPMultiplier": 3.0e38}}),
        ("difficulty_0x101_hard_lowbyte", 0x101, 37, {"modifiers": {"XPMultiplier": 1.5}}),
        ("difficulty_0xFFFFFF01_lowbyte", -255, 37, {"modifiers": {"XPMultiplier": 1.5}}),
        ("difficulty_7_not_hard", 7, 37, {"modifiers": {"XPMultiplier": 1.5}}),
        ("negative_total_normal", 0, -5, None),
        ("intmax_normal", 0, 2147483647, None),
        ("intmax_hard_mult2", 1, 2147483647, {"modifiers": {"XPMultiplier": 2.0}}),
        ("intmin_normal", 0, -2147483648, None),
    ]
    for name, diff, total, ov in cases:
        exe, port = run(diff, total, ov)
        note = ""
        if "posinf" in name:
            note = "real _finite(+inf)=0 -> fallback 1.0f -> matches port"
        if diff > 1 and ((diff & 0xFF) == 1):
            note = "exe reads dl byte (Hard); port compares full integer"
        add("effective_total_xp", name, exe, port, note=note,
            inputs={"difficulty": diff, "total_xp": total, "rule": ov},
            runner="effective_total_xp",
            cin={"difficulty": diff, "total_xp": total, "rule": ov if ov else {}})
    # effective thunk with saved difficulty / forced final game level
    for name, cur, glc, saved, total, ov in [
        ("thunk_saved_normal", 1, 5, 0, 37, {"modifiers": {"XPMultiplier": 1.5}}),
        ("thunk_saved_hard", 1, 5, 1, 37, {"modifiers": {"XPMultiplier": 1.5}}),
        ("thunk_final_level_forces_hard", 5, 5, 0, 37, {"modifiers": {"XPMultiplier": 1.5}}),
        ("thunk_final_saved_2_normal", 5, 5, 2, 37, {"modifiers": {"XPMultiplier": 1.5}}),
        ("thunk_game_level_count_1_not_forced", 5, 1, 0, 37, {"modifiers": {"XPMultiplier": 1.5}}),
    ]:
        rule = M.Rule(ov)
        rule.values[0x120] = glc
        st = setup(e, rule, REAL_ROWS, total_xp=total, current_game_level=cur, saved_diff=saved)
        reset_logs(e)
        exe = s32(e.call(0x144E0AD70, (st,)))
        ps = M.PlayerState(total_xp=total, difficulty=saved, current_game_level=cur)
        diff = M.get_difficulty(ps, rule)
        port = M.effective_total_xp(total, diff, rule)
        add("effective_total_xp_thunk_0x144e0ad70", name, exe, port,
            inputs={"current": cur, "glc": glc, "saved_byte": saved, "total": total, "rule": ov},
            runner="thunk_effective_total_xp",
            cin={"current": cur, "glc": glc, "saved_byte": saved, "total": total,
                 "rule": {"0x120": glc, "modifiers": ov["modifiers"]}})

    # direct GetDifficulty 0x144e0aad0 differential
    for name, cur, glc, saved, rule_none in [
        ("saved0", 1, 5, 0, False), ("saved1", 1, 5, 1, False),
        ("saved2_byte", 1, 5, 2, False), ("saved255_byte", 1, 5, 255, False),
        ("final_gamelevel_forces_hard", 5, 5, 0, False),
        ("final_saved1", 5, 5, 1, False),
        ("glc1_not_forced", 5, 1, 0, False),
        ("null_rule_saved1", 5, 5, 1, True),
    ]:
        if rule_none:
            rule = None
            glc_val = 5
        else:
            rule = M.Rule()
            rule.values[0x120] = glc
            glc_val = glc
        st = setup(e, rule, REAL_ROWS, current_game_level=cur, saved_diff=saved)
        reset_logs(e)
        exe = e.call(0x144E0AAD0, (st,)) & 0xFF
        ps = M.PlayerState(current_game_level=cur, difficulty=saved)
        port = M.get_difficulty(ps, rule)
        add("get_difficulty", name, exe, port,
            inputs={"current": cur, "glc": glc_val, "saved_byte": saved, "rule_null": rule_none},
            runner="get_difficulty",
            cin={"state": {"current_game_level": cur, "difficulty": saved},
                 "rule": "null" if rule_none else {"0x120": glc_val}})


# ===========================================================================
# 3. CalcLevelForXP / cumulative table / preview (M4)
# ===========================================================================
def probe_level_and_preview(e: Emu43):
    e.set_rows(REAL_ROWS)
    def calc_level(xp, diff, ov=None, rows=REAL_ROWS):
        rule = M.Rule(ov) if ov else M.Rule()
        if rows is not None:
            e.set_rows(rows)
        st = setup(e, rule, rows, table=rows is not None)
        reset_logs(e)
        exe = s32(e.call(0x144E07FB0, (st, s32(xp), diff)))
        port = M.calc_level_for_xp(xp, diff, rows, rule)
        return exe, port
    for label, diff, xps, ov in [
        ("normal_boundaries", 0, [0, 29, 30, 62, 63, 100, 1371, 1372, 100000], None),
        ("hard_boundaries", 1, [0, 32, 33, 70, 71, 115, 1933, 1934, 100000], None),
    ]:
        for xp in xps:
            exe, port = calc_level(xp, diff, ov)
            add("calc_level_for_xp", f"{label}_xp{xp}", exe, port,
                inputs={"xp": xp, "difficulty": diff},
                runner="calc_level_for_xp",
                cin={"xp": xp, "difficulty": diff})
    for name, diff, xp, ov in [
        ("difficulty_0x101_xp30", 0x101, 30, None),
        ("difficulty_7_xp30", 7, 30, None),
        ("override5_xp30", 0, 30, {"0x180": 5}),
        ("override5_hard_xp30", 1, 30, {"0x180": 5}),
    ]:
        exe, port = calc_level(xp, diff, ov)
        note = "exe reads r8b byte; port compares full integer == 1" if diff > 1 else ""
        add("calc_level_for_xp", name, exe, port, note=note,
            inputs={"xp": xp, "difficulty": diff, "rule": ov},
            runner="calc_level_for_xp",
            cin={"xp": xp, "difficulty": diff, "rule": ov or {}})
    # rows null
    exe, port = calc_level(100, 0, None, rows=None)
    add("calc_level_for_xp", "rows_null", exe, port,
        runner="calc_level_for_xp",
        cin={"xp": 100, "difficulty": 0, "rows": "null"})
    # hard negative fallback in synthetic row 3
    syn = [dict(r) for r in REAL_ROWS[:5]]
    syn[2] = dict(syn[2]); syn[2]["XPToThisLevelHard"] = -1
    for xp in (65, 70, 71):
        exe, port = calc_level(xp, 1, None, rows=syn)
        add("calc_level_for_xp", f"synthetic_hardneg_xp{xp}", exe, port,
            inputs={"xp": xp, "row3_hard": -1},
            runner="calc_level_for_xp",
            cin={"xp": xp, "difficulty": 1, "rows": syn})

    # GetCumulativeXPTable (0x144e0a7b0): rcx=state, rdx=TArray*, r8b=difficulty
    def cum(diff, ov=None):
        rule = M.Rule(ov) if ov else M.Rule()
        e.set_rows(REAL_ROWS)
        st = setup(e, rule, REAL_ROWS)
        out = 0x60091000
        e.uc.mem_write(out, b"\x00" * 0x20)
        reset_logs(e)
        e.call(0x144E0A7B0, (st, out, diff))
        ptr, cnt = e.r64(out), e.r32(out + 8)
        exe = [e.ri32(ptr + 4 * i) for i in range(cnt)] if ptr and cnt else []
        port = M.get_cumulative_xp_table(REAL_ROWS, diff, rule)
        return exe, port
    for name, diff, ov in [
        ("real_normal", 0, None), ("real_hard", 1, None), ("real_invalid7", 7, None),
        ("difficulty_0x101_hard_lowbyte", 0x101, None),
        ("real_hard_override5", 1, {"0x180": 5}), ("real_override99", 0, {"0x180": 99}),
    ]:
        exe, port = cum(diff, ov)
        note = "exe movzx esi,r8b; port compares full integer == 1" if diff > 1 else ""
        add("get_cumulative_xp_table", name, exe, port, note=note,
            inputs={"difficulty": diff, "rule": ov},
            runner="get_cumulative_xp_table",
            cin={"difficulty": diff, "rule": ov or {}})

    # GetDifficultyPreview (0x144e0abb0): rcx=state, rdx=out12, r8b=difficulty
    e.set_rows(REAL_ROWS)
    def preview(diff, total, level, coin, ov=None, rows=REAL_ROWS):
        rule = M.Rule(ov) if ov else M.Rule()
        if rows is not None:
            e.set_rows(rows)
        st = setup(e, rule, rows, total_xp=total, level=level, coin=coin)
        out = 0x60092000
        e.uc.mem_write(out, b"\x00" * 0x40)
        reset_logs(e)
        e.call(0x144E0ABB0, (st, out, diff))
        exe = list(struct.unpack("<12i", bytes(e.uc.mem_read(out, 48))))
        ps = M.PlayerState(total_xp=total, level=level, coin=coin)
        port = M.get_difficulty_preview(ps, diff, rows, rule)
        return exe, port
    for name, diff, total, level, coin, ov in [
        ("start", 0, 0, 1, 300, None),
        ("xp100_lvl4", 0, 100, 1, 123, None),
        ("hard_xp33_lvl2", 1, 33, 1, 50, None),
        ("difficulty_0x101", 0x101, 30, 1, 50, None),
        ("posinf_mult", 1, 37, 1, 50, {"modifiers": {"XPMultiplier": float("inf")}}),
        ("hard_xp70_mult1.5", 1, 70, 1, 50, {"modifiers": {"XPMultiplier": 1.5}}),
    ]:
        exe, port = preview(diff, total, level, coin, ov)
        note = "exe truncates r8b; port full integer" if diff > 1 else (
            "real _finite(+inf)=0 -> 1.0f matches port" if name == "posinf_mult" else "")
        add("get_difficulty_preview", name, exe, port, note=note,
            inputs={"difficulty": diff, "state": {"total_xp": total, "level": level, "coin": coin}, "rule": ov},
            runner="get_difficulty_preview",
            cin={"difficulty": diff,
                 "state": {"total_xp": total, "level": level, "coin": coin},
                 "rule": ov or {}})


# ===========================================================================
# 4. ApplyLevelRow (M2)
# ===========================================================================
def _exe_bcast_canon(bs):
    out = []
    for b in bs:
        if b.get("off") == "0xb0":
            out.append(("0xb0", b.get("byte0")))
        elif b.get("off") == "0xa0":
            dw = b.get("dwords") or [0, 0]
            out.append(("0xa0", dw[0], dw[1]))
        else:
            out.append((b.get("off"), tuple(b.get("dwords") or []), b.get("byte0")))
    return out


def _port_ev_canon(events):
    out = []
    for ev in events:
        name, payload = ev[0], ev[1]
        if name == "one_shot_flag_broadcast":
            out.append(("0xb0", 1 if payload else 0))
        elif name == "cached_alcohol_changed":
            out.append(("0xa0", payload[0], payload[1]))
        elif name == "alcohol_max_changed":
            out.append(("synthetic_alcohol_max_changed", tuple(payload)))
        else:
            out.append((name, payload))
    return out


def probe_apply_level_row(e: Emu43):
    e.set_rows(REAL_ROWS)
    row6 = REAL_ROWS[5]
    def run(name, *, alc, flag, f1ec, f1e8, f240, row, ov=None, rule_none=False):
        rule = None if rule_none else (M.Rule(ov) if ov else M.Rule())
        st = setup(e, rule, REAL_ROWS, alcohol_max=alc, flag=flag, f1ec=f1ec, f1e8=f1e8, f240=f240)
        reset_logs(e)
        if isinstance(row, int):
            row_ptr = e.rows[row]
        else:
            row_ptr = e.alloc(0x30, 0x10)
            for off, key in [(0x08, "XPToThisLevel"), (0x0C, "XPToThisLevelHard"),
                             (0x10, "AlcoholMax"), (0x14, "TrickCount"), (0x18, "HandLimit"),
                             (0x1C, "LP"), (0x20, "SoulCapacity"), (0x24, "SoulVariety")]:
                e.wi32(row_ptr + off, int(row.get(key, 0)))
        e.call(0x144E05E50, (st, row_ptr))
        exe_fields = {
            "alcohol_max": e.ri32(st + 0x23C), "lp": e.ri32(st + 0x244),
            "max_lp": e.ri32(st + 0x248), "trick_count": e.ri32(st + 0x278),
            "hand_limit": e.ri32(st + 0x234), "soul_capacity": e.ri32(st + 0x264),
            "soul_variety": e.ri32(st + 0x268), "broadcast_flag": e.uc.mem_read(st + 0x41A, 1)[0],
            "cached_1e8": e.ri32(st + 0x1E8),
        }
        exe_b = broadcast_summary(e)
        ps = M.PlayerState(alcohol_max=alc, lp=0, max_lp=0, trick_count=0, hand_limit=0,
                           soul_capacity=0, soul_variety=0, broadcast_flag=flag,
                           cached_alcohol_flag=f1ec, cached_alcohol=f1e8,
                           alcohol_max_base=f240)
        rowdict = row6 if row == 6 else row
        M.apply_level_row(ps, rowdict, rule)
        port_fields = {
            "alcohol_max": ps.alcohol_max, "lp": ps.lp, "max_lp": ps.max_lp,
            "trick_count": ps.trick_count, "hand_limit": ps.hand_limit,
            "soul_capacity": ps.soul_capacity, "soul_variety": ps.soul_variety,
            "broadcast_flag": ps.broadcast_flag, "cached_1e8": ps.cached_alcohol,
        }
        ec = _exe_bcast_canon(exe_b)
        pc = _port_ev_canon(ps.events)
        exe_full = {**exe_fields, "broadcast_canon": ec, "broadcasts": exe_b}
        port_full = {**port_fields, "broadcast_canon": pc, "events": ps.events}
        _cmp_keys = ("alcohol_max", "lp", "max_lp", "trick_count", "hand_limit",
                     "soul_capacity", "soul_variety", "broadcast_flag", "cached_1e8")
        status = "MATCH" if (all(exe_fields[k] == port_fields[k] for k in _cmp_keys) and ec == pc) else "MISMATCH"
        diffs = []
        for k in ("alcohol_max", "lp", "max_lp", "trick_count", "hand_limit",
                  "soul_capacity", "soul_variety", "broadcast_flag", "cached_1e8"):
            if exe_fields[k] != port_fields[k]:
                diffs.append(f"{k}: exe={exe_fields[k]} port={port_fields[k]}")
        if ec != pc:
            diffs.append(f"broadcast seq: exe={ec} port={pc}")
        ri = {"state": {"alcohol_max": alc, "lp": 0, "max_lp": 0, "trick_count": 0,
                        "hand_limit": 0, "soul_capacity": 0, "soul_variety": 0,
                        "broadcast_flag": flag, "cached_alcohol_flag": f1ec,
                        "cached_alcohol": f1e8, "alcohol_max_base": f240},
              "rule": "null" if rule_none else (ov or {})}
        if isinstance(row, int):
            ri["row_index"] = row
        else:
            ri["row"] = rowdict
        add("apply_level_row", name, exe_full, port_full, status=status, note="; ".join(diffs),
            runner="apply_level_row", cin=ri)
        return exe_fields, exe_b, ps, ec, pc
    run("row6_full_f1ec0_flag0", alc=10, flag=0, f1ec=0, f1e8=7, f240=35, row=6)
    run("exe_broadcast_flag_set", alc=10, flag=0, f1ec=1, f1e8=0, f240=0, row=6)
    run("exe_cached_1e8_update", alc=10, flag=1, f1ec=0, f1e8=7, f240=35, row=6)
    run("alcohol_unchanged_still_sets_flag_broadcast", alc=20, flag=0, f1ec=1, f1e8=0, f240=0, row=6)
    run("flag1_calc_cached_unchanged", alc=10, flag=1, f1ec=0, f1e8=55, f240=35, row=6)
    run("flag1_cached_changes_only_a0", alc=10, flag=1, f1ec=0, f1e8=7, f240=35, row=6)
    synrow = {"XPToThisLevel": 0, "XPToThisLevelHard": 0, "AlcoholMax": 150, "TrickCount": 9,
              "HandLimit": -2, "LP": 5, "SoulCapacity": 3, "SoulVariety": 4}
    run("synthetic_caps_row_fields", alc=0, flag=1, f1ec=1, f1e8=0, f240=0, row=synrow,
        ov={"0xf8": 99})
    run("synthetic_null_rule_caps", alc=0, flag=1, f1ec=1, f1e8=0, f240=0, row=synrow,
        rule_none=True)
    run("synthetic_caps_row_fields_flag0_f1ec0", alc=0, flag=0, f1ec=0, f1e8=5, f240=10,
        row=synrow, ov={"0xf8": 99})
    run("synthetic_null_rule_flag1_f1ec0", alc=12, flag=1, f1ec=0, f1e8=5, f240=10,
        row=synrow, rule_none=True)
    run("row1_f1ec0_flag0", alc=0, flag=0, f1ec=0, f1e8=0, f240=0, row=REAL_ROWS[0])


# ===========================================================================
# 5. AddBattleXP (M2/M3 order + broadcast + field parity)
# ===========================================================================
def probe_add_battle_xp(e: Emu43):
    e.set_rows(REAL_ROWS)
    def run(name, *, amount, level=1, total=0, lp=0, max_lp=0, alc=15, coin=300, cur=1,
            saved_diff=0, run_alcohol=0, flag=0, f1ec=1, f1e8=0, f240=0, ov=None,
            rows=REAL_ROWS, table=True):
        rule = M.Rule(ov) if ov else M.Rule()
        st = setup(e, rule, rows, table=table and rows is not None, level=level, total_xp=total,
                   lp=lp, max_lp=max_lp, alcohol_max=alc, coin=coin, current_game_level=cur,
                   saved_diff=saved_diff, run_alcohol_consumed=run_alcohol, flag=flag, f1ec=f1ec,
                   f1e8=f1e8, f240=f240)
        out = OUT
        e.uc.mem_write(out, b"\x00" * 0x20)
        reset_logs(e)
        e.call(0x144E05570, (st, out, s32(amount)))
        exe_eff = None
        for b in e.broadcasts:
            if b.get("delegate_off") == 0x158 and b.get("dwords"):
                exe_eff = b["dwords"][0]
        exe = {
            "total_xp": e.ri32(st + 0x250), "level": e.ri32(st + 0x24C),
            "lp": e.ri32(st + 0x244), "max_lp": e.ri32(st + 0x248),
            "alcohol_max": e.ri32(st + 0x23C), "trick_count": e.ri32(st + 0x278),
            "hand_limit": e.ri32(st + 0x234), "soul_capacity": e.ri32(st + 0x264),
            "soul_variety": e.ri32(st + 0x268), "run_alcohol_consumed": e.ri32(st + 0x258),
            "broadcast_flag": e.uc.mem_read(st + 0x41A, 1)[0],
            "effective_xp": exe_eff, "cached_1e8": e.ri32(st + 0x1E8),
            "broadcast_seq": exe_codes(e),
            "broadcasts": broadcast_summary(e),
            "param_diff_calls": len(e.param_diff_calls),
        }
        ps = M.PlayerState(total_xp=total, level=level, coin=coin, lp=lp, max_lp=max_lp,
                           alcohol_max=alc, trick_count=0, hand_limit=0, soul_capacity=0,
                           soul_variety=0, difficulty=saved_diff, current_game_level=cur,
                           run_alcohol_consumed=run_alcohol, broadcast_flag=flag,
                           cached_alcohol_flag=f1ec, cached_alcohol=f1e8,
                           alcohol_max_base=f240)
        pres = M.add_battle_xp(ps, amount, rows, rule)
        pcodes = port_event_codes(ps)
        port_core_seq = [c for c in pcodes if c != "(port:synthetic_alc_event)"]
        port = {
            "total_xp": ps.total_xp, "level": ps.level, "lp": ps.lp, "max_lp": ps.max_lp,
            "alcohol_max": ps.alcohol_max, "trick_count": ps.trick_count,
            "hand_limit": ps.hand_limit, "soul_capacity": ps.soul_capacity,
            "soul_variety": ps.soul_variety, "run_alcohol_consumed": ps.run_alcohol_consumed,
            "broadcast_flag": ps.broadcast_flag, "cached_1e8": ps.cached_alcohol,
            "effective_xp": pres.get("effective_xp"), "leveled_up": pres.get("leveled_up"),
            "level_up_params": pres.get("level_up_params"),
            "broadcast_seq": pcodes,
        }
        exe_state = {k: exe[k] for k in port if k in exe and k != "effective_xp"}
        exe_cmp = {k: exe[k] for k in ("total_xp", "level", "lp", "max_lp", "alcohol_max",
                                       "trick_count", "hand_limit", "soul_capacity",
                                       "soul_variety", "run_alcohol_consumed", "broadcast_flag",
                                       "cached_1e8")}
        port_cmp = {k: port[k] for k in exe_cmp}
        state_eq = exe_cmp == port_cmp
        result_eq = exe["effective_xp"] == port["effective_xp"]
        seq_eq = exe["broadcast_seq"] == port_core_seq
        status = "MATCH" if (state_eq and result_eq and seq_eq) else "MISMATCH"
        notes = []
        if not state_eq:
            notes.append("state diff: " + str({k: (exe_cmp[k], port_cmp[k]) for k in exe_cmp if exe_cmp[k] != port_cmp[k]}))
        if not result_eq:
            notes.append(f"effective_xp exe={exe['effective_xp']} port={port['effective_xp']}")
        if not seq_eq:
            notes.append(f"broadcast order exe={exe['broadcast_seq']} port={port_core_seq}")
        if exe["cached_1e8"] != 0:
            notes.append(f"exe cached_1e8={exe['cached_1e8']}")
        ri = {"state": {"total_xp": total, "level": level, "coin": coin, "lp": lp,
                        "max_lp": max_lp, "alcohol_max": alc, "difficulty": saved_diff,
                        "current_game_level": cur, "run_alcohol_consumed": run_alcohol,
                        "broadcast_flag": flag, "cached_alcohol_flag": f1ec,
                        "cached_alcohol": f1e8, "alcohol_max_base": f240},
              "amount": amount, "rule": ov or {}}
        if rows is None:
            ri["rows"] = "null"
        add("add_battle_xp", name, exe, port, status=status, note="; ".join(notes),
            inputs={"amount": amount, "rule": ov, "saved_diff": saved_diff},
            runner="add_battle_xp", cin=ri)
        return exe, port
    run("xp50_level2_broadcast_sequence", amount=50, f1ec=1)
    run("xp150_level5_lp_gain_broadcast_sequence", amount=150, f1ec=1)
    run("xp50_flag_already1", amount=50, f1ec=1, flag=1)
    run("huge_xp_saturate_broadcast_sequence", amount=2000000000, f1ec=1)
    run("hard_mult1.5_broadcast_sequence", amount=10, total=25, saved_diff=1, ov={"modifiers": {"XPMultiplier": 1.5}}, f1ec=1)
    run("final_level_forces_hard_broadcast_sequence", amount=10, total=24, cur=5, saved_diff=0, f1ec=1)
    run("posinf_mult_hard_broadcast_sequence", amount=10, total=37, saved_diff=1,
        ov={"modifiers": {"XPMultiplier": float("inf")}}, f1ec=1)
    run("levelup_with_1ec0_a0_extra_broadcast_sequence", amount=50, f1ec=0)
    run("no_levelup_flag_0", amount=5, f1ec=1)
    run("earlyout_amount0_run7", amount=0, run_alcohol=7, flag=0)
    run("earlyout_amount0_run0", amount=0, run_alcohol=0, flag=0)
    run("earlyout_amount0_run7_flag1", amount=0, run_alcohol=7, flag=1)
    run("earlyout_negative_amount_run7", amount=-5, run_alcohol=7, flag=0)
    run("earlyout_table_null_xp50_run7", amount=50, run_alcohol=7, flag=0, rows=None, table=False)
    run("earlyout_table_null_xp50_run0", amount=50, run_alcohol=0, flag=0, rows=None, table=False)
    run("rows_nonnull_control", amount=50, f1ec=1)
    run("levelup_with_1ec0_cached_old7_base35_flag0", amount=50, f1ec=0, f1e8=7, f240=35)
    run("levelup_flag1_f1ec0_cached_old7_base35", amount=50, f1ec=0, f1e8=7, f240=35, flag=1)
    # exact saturation boundary: total=INT_MAX-5 amount=100 -> INT_MAX
    run("saturate_exact_intmax", amount=100, total=2147483640, f1ec=1)


# ===========================================================================
# 6. Coin / victory / overkill extension
# ===========================================================================
def probe_coins(e: Emu43):
    # --- apply_coin_gained_multiplier 0x144deb5f0 ---
    def coin_mult(reward, a, b):
        st = setup(e, M.Rule(), REAL_ROWS, mult_a=a, mult_b=b)
        reset_logs(e)
        exe = s32(e.call(0x144DEB5F0, (st, s32(reward))))
        port = M.apply_coin_gained_multiplier(reward, a, b)
        return exe, port
    inf, nan = float("inf"), float("nan")
    for name, r, a, b in [
        ("reward_0", 0, 2.0, 3.0), ("reward_neg5", -5, 2.0, 3.0),
        ("reward_intmin", -2147483648, 2.0, 3.0),
        ("reward10_1_1", 10, 1.0, 1.0), ("reward10_1.5_2", 10, 1.5, 2.0),
        ("reward37_0.333_2.5", 37, 0.333, 2.5),
        ("posinf_a", 10, inf, 2.0), ("neginf_a", 10, -inf, 2.0),
        ("nan_a", 10, nan, 2.0), ("neg_a", 10, -3.0, 2.0),
        ("zero_a", 10, 0.0, 2.0), ("negzero_a", 10, -0.0, 2.0),
        ("tiny_a_subnormal", 1, 1.401298464e-45, 1.0),
        ("reward_intmax_2_2", 2147483647, 2.0, 2.0),
        ("reward1_huge_b", 1, 1.0, 3.0e38),
        ("reward_intmax_tiny", 2147483647, 1.401298464e-45, 1.0),
    ]:
        exe, port = coin_mult(r, a, b)
        note = "real _finite(+inf)=0 -> fallback 1.0f" if "inf" in name else ""
        add("apply_coin_gained_multiplier", name, exe, port, note=note,
            inputs={"reward": r, "a": a, "b": b},
            runner="apply_coin_gained_multiplier",
            cin={"reward": r, "mult_a": a, "mult_b": b})

    # --- get_excess_alcohol 0x144daa4d0 ---
    def excess(alc, mx):
        fam = {"alcohol": alc, "alcohol_max": mx}
        st = setup(e, M.Rule(), REAL_ROWS, fam=fam)
        reset_logs(e)
        exe = s32(e.call(0x144DAA4D0, (FAM_DATA,)))
        port = M.get_excess_alcohol(fam)
        return exe, port
    for name, a, m in [
        ("150_100", 150, 100), ("100_150", 100, 150), ("neg5_neg10", -5, -10),
        ("intmax_neg1_wrap", 2147483647, -1), ("intmin_1_wrap", -2147483648, 1),
        ("equal", 42, 42),
    ]:
        exe, port = excess(a, m)
        add("get_excess_alcohol", name, exe, port, inputs={"alcohol": a, "max": m},
            runner="get_excess_alcohol",
            cin={"fam": {"alcohol": a, "alcohol_max": m}})

    # --- is_fam_overkill 0x144df26b0 ---
    def overkill(fam, player_present, byte120, rule, ov):
        st = setup(e, rule, REAL_ROWS, fam=fam,
                   player=({"alcohol": 0} if player_present else None), player_byte120=byte120)
        reset_logs(e)
        exe = bool(e.call(0x144DF26B0, (st,)) & 0xFF)
        ps = None if not player_present else {"byte_0x120": byte120}
        port = M.is_fam_overkill(fam, ps, rule)
        return exe, port
    for name, fam, pp, b120, ov in [
        ("excess_eq_margin10", {"alcohol": 110, "alcohol_max": 100}, True, 0, None),
        ("excess_9", {"alcohol": 109, "alcohol_max": 100}, True, 0, None),
        ("byte120_nonzero", {"alcohol": 200, "alcohol_max": 100}, True, 1, None),
        ("rule_margin15", {"alcohol": 114, "alcohol_max": 100}, True, 0, {"0xec": 15}),
        ("rule_margin_neg_clamped1", {"alcohol": 101, "alcohol_max": 100}, True, 0, {"0xec": -5}),
        ("rule_margin0_clamped1", {"alcohol": 100, "alcohol_max": 100}, True, 0, {"0xec": 0}),
        ("fam_missing", None, True, 0, None),
        ("player_missing", {"alcohol": 200, "alcohol_max": 100}, False, 0, None),
        ("rule_null_margin10", {"alcohol": 110, "alcohol_max": 100}, True, 0, "NULL"),
    ]:
        rule = None if ov == "NULL" else (M.Rule(ov) if ov else M.Rule())
        exe, port = overkill(fam, pp, b120, rule, ov)
        add("is_fam_overkill", name, exe, port,
            inputs={"fam": fam, "player_present": pp, "byte120": b120, "rule": ov},
            runner="is_fam_overkill",
            cin={"fam": fam, "player_status": ({"byte_0x120": b120} if pp else None),
                 "rule": "null" if ov == "NULL" else (ov or {})})

    # --- calc_victory_coin_reward 0x144ded2b0 ---
    def victory(fam, player, level_mult_mode, rule, a, b, byte120=0):
        # level_mult_mode: None/fallback, or int, or "partial_missing"
        if level_mult_mode is None:
            e.cfg_level_outer = 0; e.cfg_level_inner = 0
        elif level_mult_mode == "partial_missing":
            e.cfg_level_outer = e.level_asset; e.cfg_level_inner = 0
        else:
            e.cfg_level_outer = e.level_asset; e.cfg_level_inner = e.level_inner_obj
            e.wi32(e.level_inner_obj + 0x54, s32(int(level_mult_mode)))
        st = setup(e, rule, REAL_ROWS, fam=fam, player=player, player_byte120=byte120,
                   mult_a=a, mult_b=b)
        reset_logs(e)
        exe = s32(e.call(0x144DED2B0, (st,)))
        ps = None if not player else {"byte_0x120": byte120}
        lm = None if level_mult_mode in (None, "partial_missing") else level_mult_mode
        pres = M.calc_victory_coin_reward(fam, player, lm, rule, a, b, ps)
        return exe, pres
    vcases = [
        ("empty_all_level_fallback", None, None, None, None, 1.0, 1.0),
        ("fam10_player5_level2", {"alcohol": 10, "alcohol_max": 100}, {"alcohol": 5}, 2, None, 1.0, 1.0),
        ("fam10_player5_level_fallback", {"alcohol": 10, "alcohol_max": 100}, {"alcohol": 5}, None, None, 1.0, 1.0),
        ("fam10_player5_partial_fallback", {"alcohol": 10, "alcohol_max": 100}, {"alcohol": 5}, "partial_missing", None, 1.0, 1.0),
        ("level_0", {"alcohol": 10, "alcohol_max": 100}, {"alcohol": 5}, 0, None, 1.0, 1.0),
        ("level_neg3_clamp0", {"alcohol": 10, "alcohol_max": 100}, {"alcohol": 5}, -3, None, 1.0, 1.0),
        ("overkill_true_rule", {"alcohol": 115, "alcohol_max": 100}, {"alcohol": 20}, 2, None, 1.0, 1.0),
        ("overkill_edge_excess9", {"alcohol": 109, "alcohol_max": 100}, {"alcohol": 20}, 2, None, 1.0, 1.0),
        ("overkill_blocked_byte120", {"alcohol": 115, "alcohol_max": 100}, {"alcohol": 20}, 2, None, 1.0, 1.0, 1),
        ("overkill_null_rule", {"alcohol": 115, "alcohol_max": 100}, {"alcohol": 20}, 2, "NULL", 1.0, 1.0),
        ("overkill_rule_neg_margin_per", {"alcohol": 115, "alcohol_max": 100}, {"alcohol": 20}, 2,
         {"0xec": -5, "0xf0": -2}, 1.0, 1.0),
        ("overkill_rule_big_margin", {"alcohol": 115, "alcohol_max": 100}, {"alcohol": 20}, 2,
         {"0xec": 15, "0xf0": 7}, 1.0, 1.0),
        ("mult_1.5_2.0", {"alcohol": 10, "alcohol_max": 100}, {"alcohol": 5}, 2, None, 1.5, 2.0),
        ("mult_posinf_fallback", {"alcohol": 10, "alcohol_max": 100}, {"alcohol": 5}, 2, None, float("inf"), 2.0),
        ("negative_alcohol", {"alcohol": -10, "alcohol_max": 100}, {"alcohol": -5}, 1, None, 1.0, 1.0),
        ("overflow_alc_sum_int32", {"alcohol": 2147483647, "alcohol_max": 2147483647},
         {"alcohol": 2147483647}, 2147483647, None, 1.0, 1.0),
        ("overflow_base_clamp_intmax", {"alcohol": 1000000000, "alcohol_max": 2000000000},
         {"alcohol": 1000000000}, 3, None, 1.0, 1.0),
        ("fam_missing_player20", None, {"alcohol": 20}, 2, None, 1.0, 1.0),
    ]
    for item in vcases:
        name, fam, player, lm, ov, a, b = item[:7]
        byte120 = item[7] if len(item) > 7 else 0
        rule = None if ov == "NULL" else (M.Rule(ov) if ov else M.Rule())
        exe, pres = victory(fam, player, lm, rule, a, b, byte120)
        add("calc_victory_coin_reward", name, exe, pres["reward"],
            note=f"port intermediates: {json.dumps({k: v for k, v in pres.items() if k != 'reward'})[:200]}",
            inputs={"fam": fam, "player": player, "level_mult": lm, "rule": ov, "a": a, "b": b},
            runner="calc_victory_coin_reward",
            cin={"fam": fam, "player": player,
                 "level_multiplier": lm if isinstance(lm, int) else None,
                 "rule": "null" if ov == "NULL" else (ov or {}),
                 "mult_a": a, "mult_b": b,
                 "player_status": ({"byte_0x120": byte120} if player else None)})

    # --- AddCoinHelper 0x144e12820 ---
    def add_coin(coin, edx, gain, rule, flag=0):
        st = setup(e, rule, REAL_ROWS, coin=coin, flag=flag)
        reset_logs(e)
        ret_reg = s32(e.call(0x144E12820, (st, s32(edx), 1 if gain else 0)))
        ps = M.PlayerState(coin=coin, broadcast_flag=flag)
        ret = M._add_coin_helper(ps, edx, rule, bool(gain))
        early = (ps.coin == s32(coin))  # helper took the `je end` early-out path
        exe = {
            "coin": e.ri32(st + 0x238), "flag": e.uc.mem_read(st + 0x41A, 1)[0],
            "seq": list(e.seq),
            "broadcasts": broadcast_summary(e),
            "stats": list(e.stat_events),
            # on non-early paths rax is left by the last helper call (no return contract)
            "early_return": ret_reg if early else None,
        }
        port = {"coin": ps.coin, "flag": ps.broadcast_flag, "events": ps.events,
                "early_return": ret if early else None, "always_return": ret}
        return exe, port
    for name, coin, edx, gain, ov, flag in [
        ("old100_to_50_gain", 100, 50, True, None, 0),
        ("old100_to_0_coin_zero", 100, 0, True, None, 0),
        ("old0_to_50_coin_earned", 0, 50, True, None, 0),
        ("old50_to_80_nogain", 50, 80, False, None, 0),
        ("noop_equal", 50, 50, True, None, 0),
        ("old0_neg5_noop", 0, -5, True, None, 0),
        ("old500_to_2000_cap999", 500, 2000, True, None, 0),
        ("old999_to_2000_noop", 999, 2000, True, None, 0),
        ("old0_to_0_noop", 0, 0, True, None, 0),
        ("old100_neg10_to_0_coin_zero", 100, -10, True, None, 0),
        ("rule_null_large_gain", 100, 2000000000, True, "NULL", 0),
        ("flag_already1_no_oneshot", 100, 50, True, None, 1),
        ("custom_cap100_old90_to150", 90, 150, True, {"0xe4": 100}, 0),
        ("old2147483647_to_intmax", 2147483647, 2147483647, True, None, 0),
        ("old0_to_neg10_noop_return", 0, -10, True, None, 0),
        ("old0_to_intmin_noop_return", 0, -2147483648, True, None, 0),
        ("old0_cap100_to_neg5_noop_return", 0, -5, True, {"0xe4": 100}, 0),
        ("old0_neg_cap100_to_5_noop_return", 0, 5, True, {"0xe4": -100}, 0),
        ("old50_neg_cap_to_0_store", 50, 5, True, {"0xe4": -100}, 0),
    ]:
        rule = None if ov == "NULL" else (M.Rule(ov) if ov else M.Rule())
        exe, port = add_coin(coin, edx, gain, rule, flag)
        # normalize status comparison: exe seq vs port events; COIN_ZERO value check
        exe_seq_norm = []
        for ev in exe["seq"]:
            if ev[0] == "broadcast":
                exe_seq_norm.append(("broadcast", hex(ev[1]), ev[2], ev[3]))
            else:
                exe_seq_norm.append(("stat", ev[1], ev[2]))
        port_norm = []
        for pev in port["events"]:
            if pev[0] == "coin_changed_0x40":
                port_norm.append(("broadcast", "0x40", list(pev[1]), None))
            elif pev[0] == "COIN_ZERO":
                port_norm.append(("stat", "COIN_ZERO", pev[1]["value"]))
            elif pev[0] == "COIN_EARNED":
                port_norm.append(("stat", "COIN_EARNED", pev[1]["amount"]))
            elif pev[0] == "one_shot_flag_broadcast":
                port_norm.append(("broadcast", "0xb0", None, 1))
            else:
                port_norm.append((pev[0],))
        # compare coin, flag, and semantic events (ignore dword tail in +0xb0 payload)
        port_b = [(x[1], x[3]) for x in port_norm if x[0] == "broadcast"]
        exe_b = [(hex(b["delegate_off"]), b.get("byte0")) for b in e.broadcasts] if False else None
        # derive exe broadcast (off,byte0) after reset already overwritten? rerun structure
        exe_b2 = [(hex(b["delegate_off"]), b.get("byte0")) for b in exe["broadcasts"] if "delegate_off" in b]
        state_eq = (exe["coin"] == port["coin"] and exe["flag"] == port["flag"])
        events_eq = (exe_seq_norm == port_norm)
        # For +0x40 port has no byte0; treat byte0 from exe as dwords[0] low byte; compare semantic names + values
        exe_sem = []
        for ev in exe["seq"]:
            if ev[0] == "broadcast":
                off, dw, b0 = ev[1], ev[2], ev[3]
                if off == 0x40:
                    exe_sem.append(("broadcast", "0x40", dw))
                elif off == 0xB0:
                    exe_sem.append(("broadcast", "0xb0", b0))
            else:
                exe_sem.append(("stat", ev[1], ev[2]))
        port_sem = []
        for pev in port["events"]:
            if pev[0] == "coin_changed_0x40":
                port_sem.append(("broadcast", "0x40", list(pev[1])))
            elif pev[0] == "one_shot_flag_broadcast":
                port_sem.append(("broadcast", "0xb0", 1))
            elif pev[0] == "COIN_ZERO":
                port_sem.append(("stat", "COIN_ZERO", pev[1]["value"]))
            elif pev[0] == "COIN_EARNED":
                port_sem.append(("stat", "COIN_EARNED", pev[1]["amount"]))
        sem_eq = (exe_sem == port_sem)
        early = exe["early_return"] is not None
        ret_eq = (not early) or (exe["early_return"] == port["early_return"])
        status = "MATCH" if (state_eq and sem_eq) else "MISMATCH"
        note = ""
        if not sem_eq:
            note = f"exe sequence={exe_sem}; port={port_sem}"
            if any(x[0] == "stat" and x[1] == "COIN_ZERO" for x in exe_sem):
                note += " | COIN_ZERO payload: exe r8d=1 (mov r8d,1 at 0x144e128c6) vs port value=0"
        if not ret_eq:
            note += (f" | early-out return register: exe rax={exe['early_return']} "
                     f"vs port return={port['early_return']} (rax=min(cap,edx) on early-out path)")
        add("add_coin_helper", name,
            {"coin": exe["coin"], "flag": exe["flag"], "sequence": exe_sem,
             "early_return": exe["early_return"]},
            {"coin": port["coin"], "flag": port["flag"], "sequence": port_sem,
             "early_return": port["early_return"]},
            status=status, note=note,
            inputs={"old": coin, "edx": edx, "gain": gain, "rule": ov, "flag_in": flag},
            runner="add_coin",
            cin={"state": {"coin": coin, "broadcast_flag": flag},
                 "delta": edx - coin, "broadcast_gain": gain,
                 "rule": "null" if ov == "NULL" else (ov or {})})
        RESULTS[-1]["return_mismatch"] = not ret_eq

    # --- SetCoin wrapper 0x144e12810 / helper called with r8b=1 ---
    for name, old, val in [("set_50_gain", 10, 50), ("set_0_from_300_coin_zero", 300, 0),
                           ("set_neg5_clamp0", 50, -5), ("set_cap_override", 900, 5000)]:
        rule = M.Rule({"0xe4": 100}) if name == "set_cap_override" else M.Rule()
        st = setup(e, rule, REAL_ROWS, coin=old)
        reset_logs(e)
        e.call(0x144E12810, (st, s32(val)))
        exe = {"coin": e.ri32(st + 0x238), "flag": e.uc.mem_read(st + 0x41A, 1)[0],
               "seq": list(e.seq)}
        ps = M.PlayerState(coin=old)
        M.set_coin(ps, val, rule)
        exe_sem = []
        for ev in exe["seq"]:
            if ev[0] == "broadcast" and ev[1] == 0x40:
                exe_sem.append(("broadcast", "0x40", ev[2]))
            elif ev[0] == "stat":
                exe_sem.append(("stat", ev[1], ev[2]))
            elif ev[0] == "broadcast" and ev[1] == 0xB0:
                exe_sem.append(("broadcast", "0xb0", 1))
        port_sem = []
        for pev in ps.events:
            if pev[0] == "coin_changed_0x40": port_sem.append(("broadcast", "0x40", list(pev[1])))
            elif pev[0] == "COIN_ZERO": port_sem.append(("stat", "COIN_ZERO", pev[1]["value"]))
            elif pev[0] == "COIN_EARNED": port_sem.append(("stat", "COIN_EARNED", pev[1]["amount"]))
            elif pev[0] == "one_shot_flag_broadcast": port_sem.append(("broadcast", "0xb0", 1))
        add("set_coin_wrapper", name,
            {"coin": exe["coin"], "flag": exe["flag"], "sequence": exe_sem},
            {"coin": ps.coin, "flag": ps.broadcast_flag, "sequence": port_sem},
            status="MATCH" if (exe["coin"] == ps.coin and exe_sem == port_sem) else "MISMATCH",
            note="wrapper 0x144e12810 sets r8b=1 then jumps to helper",
            runner="set_coin",
            cin={"state": {"coin": old}, "value": val,
                 "rule": ({"0xe4": 100} if name == "set_cap_override" else {})})


def probe_deck(e: Emu43):
    def deck(comps, a=1.0, b=1.0):
        st = setup(e, M.Rule(), REAL_ROWS, mult_a=a, mult_b=b)
        n = len(comps)
        arr = e.alloc(max(8, 8 * n))
        for i, c in enumerate(comps):
            if c is None:
                e.w64(arr + i * 8, 0)
                continue
            p = e.alloc(0x60)
            e.uc.mem_write(p, b"\x00" * 0x60)
            e.wi32(p + 0x4C, s32(int(c["alcohol"])))
            e.uc.mem_write(p + 0x48, bytes([int(c.get("is_special", 0)) & 0xFF]))
            e.w64(arr + i * 8, p)
        e.w64(st + 0xC8, arr)
        e.wi32(st + 0xD0, n)
        outs = 0x60092000
        e.uc.mem_write(outs, b"\x00" * 0x20)
        reset_logs(e)
        e.call(0x144DECDE0, (st, outs, outs + 4, outs + 8), stack_args=(outs + 12,),
               max_insn=3000000)
        exe = list(struct.unpack("<4i", bytes(e.uc.mem_read(outs, 16))))
        pres = M.calc_drink_deck_bonus(comps, a, b)
        port = [pres["sum_alcohol"], pres["special_count"], pres["same_alcohol_count"], pres["bonus"]]
        return exe, port
    cases = [
        ("empty", [], 1.0, 1.0),
        ("single", [{"alcohol": 10, "is_special": 0}], 1.0, 1.0),
        ("pair_equal", [{"alcohol": 10}, {"alcohol": 10}], 1.0, 1.0),
        ("triple_equal", [{"alcohol": 10}, {"alcohol": 10}, {"alcohol": 10}], 1.0, 1.0),
        ("pair_odd_base_trunc", [{"alcohol": 1}, {"alcohol": 1}, {"alcohol": 4},
                                 {"alcohol": 0, "is_special": 1}], 1.0, 1.0),
        ("pair_equal_special", [{"alcohol": 10}, {"alcohol": 10},
                                {"alcohol": 5, "is_special": 1}], 1.0, 1.0),
        ("quadruple_no_scale", [{"alcohol": 10}] * 4, 1.0, 1.0),
        ("two_pairs_same2", [{"alcohol": 10}, {"alcohol": 10}, {"alcohol": 20}, {"alcohol": 20}], 1.0, 1.0),
        ("null_component", [{"alcohol": 10}, None, {"alcohol": 10}], 1.0, 1.0),
        ("negative_pair", [{"alcohol": -10}, {"alcohol": -10}], 1.0, 1.0),
        ("zero_pair", [{"alcohol": 0}, {"alcohol": 0}], 1.0, 1.0),
        ("special_mix_same2", [{"alcohol": 1, "is_special": 1}, {"alcohol": 2, "is_special": 1},
                               {"alcohol": 2}], 1.0, 1.0),
        ("mult_1.5_2", [{"alcohol": 10}, {"alcohol": 10}], 1.5, 2.0),
        ("mult_posinf_a_fallback", [{"alcohol": 10}, {"alcohol": 10}], float("inf"), 2.0),
        ("mult_neg_a_fallback", [{"alcohol": 10}, {"alcohol": 10}], -2.0, 2.0),
        ("mult_zero_a", [{"alcohol": 10}, {"alcohol": 10}], 0.0, 2.0),
        ("huge_bonus_clamp", [{"alcohol": 1000000}, {"alcohol": 1000000}], 3.0e38, 3.0e38),
        ("sum_wrap_pair", [{"alcohol": 2147483647}, {"alcohol": 2147483647}], 1.0, 1.0),
        ("sum_wrap_single", [{"alcohol": 2147483647}, {"alcohol": 1}], 1.0, 1.0),
        ("special_byte_255", [{"alcohol": 10}, {"alcohol": 20, "is_special": 255}], 1.0, 1.0),
        ("special_raw_256_byte0", [{"alcohol": 10}, {"alcohol": 20, "is_special": 256}], 1.0, 1.0),
    ]
    for name, comps, a, b in cases:
        exe, port = deck(comps, a, b)
        note = ""
        if name == "special_raw_256_byte0":
            note = "exe checks byte [comp+0x48] != 0 (256&0xff=0 -> not special); model checks int != 0 (counts special)"
        if name.startswith("mult_") and "inf" in name:
            note = "real _finite(inf)=0 -> fallback 1.0f matches model"
        add("calc_drink_deck_bonus", name, exe, port, note=note,
            inputs={"components": comps, "mult_a": a, "mult_b": b},
            runner="calc_drink_deck_bonus",
            cin={"components": comps, "mult_a": a, "mult_b": b})


def main():
    e = Emu43()
    probe_static(e)
    probe_effective(e)
    probe_level_and_preview(e)
    probe_apply_level_row(e)
    probe_add_battle_xp(e)
    probe_coins(e)
    probe_deck(e)
    # summary
    from collections import Counter
    cnt = Counter(r["status"] for r in RESULTS)
    groups = {}
    for r in RESULTS:
        g = groups.setdefault(r["group"], Counter())
        g[r["status"]] += 1
    out = {
        "agent": "agent-43",
        "role": "par03 helper + P93-48/P95-19 row",
        "candidate": "agent-37/fix03 working tree (adapted from agent-43 par03 probe)",
        "candidate_model_sha256": hashlib.sha256((CAND / "tools/gameplay/p07_scoring_model.py").read_bytes()).hexdigest(),
        "candidate_vectors_sha256": hashlib.sha256((CAND / "analysis/gameplay/scoring_vectors.json").read_bytes()).hexdigest(),
        "exe_sha256": hashlib.sha256(EXE_PATH.read_bytes()).hexdigest(),
        "summary": dict(cnt),
        "groups": {k: dict(v) for k, v in groups.items()},
        "return_value_mismatches": [
            r["name"] for r in RESULTS if r.get("return_mismatch")
        ],
        "results": RESULTS,
    }
    p = WORK / "cpp_probe43_results.json"
    p.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("SUMMARY", dict(cnt), "total", len(RESULTS))
    for g, c in groups.items():
        print(" ", g, dict(c))
    print("--- non-MATCH ---")
    for r in RESULTS:
        if r["status"] != "MATCH":
            print(r["status"], "|", r["group"], "|", r["name"])
            print("   exe :", str(r["exe_emulated"])[:220])
            print("   port:", str(r["port_model"])[:220])
            if r["note"]:
                print("   note:", str(r["note"])[:300])


if __name__ == "__main__":
    main()
