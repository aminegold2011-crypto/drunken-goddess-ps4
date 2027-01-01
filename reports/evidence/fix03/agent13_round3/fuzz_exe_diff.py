#!/usr/bin/env python3
"""Agent-13 round-3 NEW randomized + boundary differential fuzz of the scoring
core: original shipping exe (Unicorn via archived par03_emu43.py, unmodified
function bodies with the documented UE/CRT hooks including the real _finite
IAT 0x1468f2910 stub) vs the port model tools/gameplay/p07_scoring_model.py.

This is independent of the 197-case adapted agent-43 probe, the owner 201-case
probe and the other helpers' edge probes: inputs are drawn deterministically
from a fixed seed plus explicit boundary pools (NaN/+inf/-inf/-0.0/subnormal,
byte-truncated difficulty, int32 extrema, negative rule caps, synthetic tables,
null rules/components/players, raw is_special bytes incl. 256/512/65536/-1).

The script also emits a vector file compatible with
dg_p16_agent5_scoring_conformance.exe / p07_vectors.py so the same cases can be
cross-checked through the recovered C++ runtime.

No exe bytes are copied into the evidence; only original-eval vs port-model
values are recorded.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import random
import struct
import sys
import traceback
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _find_repo_root(start: Path) -> Path:
    for p in [start, *start.parents]:
        if (p / "tools" / "gameplay" / "p07_scoring_model.py").exists():
            return p
    return start


def _find_emu_dir(start: Path, cand: Path) -> Path:
    for p in (start, start.parent, cand / "reports" / "evidence" / "fix03"):
        if (p / "par03_emu43.py").exists():
            return p
    return start


STATE = 0x60080000
OUT = 0x60090000
RULE_ADDR = 0x600A0000
ROWS_ADDR = 0x600B1000
SYN_ROW_ADDR = 0x600B2000
FAM_OBJ, FAM_DATA = 0x60070000, 0x60070100
PL_OBJ, PL_DATA = 0x60070200, 0x60070300
DECK_OUT = 0x60092000

INT_MAX = 2147483647
INT_MIN = -2147483648


def s32(v):
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v & 0x80000000 else v


def s64(v):
    v &= 0xFFFFFFFFFFFFFFFF
    return v - 0x10000000000000000 if v & 0x8000000000000000 else v


def jsonable(x):
    if isinstance(x, float):
        if math.isnan(x):
            return "nan"
        if math.isinf(x):
            return "inf" if x > 0 else "-inf"
        return x
    if isinstance(x, dict):
        return {str(k): jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jsonable(v) for v in x]
    return x


# PlayerState fields -> (state offset, kind)
STATE_FIELDS = {
    "total_xp": (0x250, "i32"),
    "level": (0x24C, "i32"),
    "coin": (0x238, "i32"),
    "lp": (0x244, "i32"),
    "max_lp": (0x248, "i32"),
    "alcohol_max": (0x23C, "i32"),
    "trick_count": (0x278, "i32"),
    "hand_limit": (0x234, "i32"),
    "soul_capacity": (0x264, "i32"),
    "soul_variety": (0x268, "i32"),
    "difficulty": (0x254, "u8"),
    "current_game_level": (0x19C, "i32"),
    "run_alcohol_consumed": (0x258, "i32"),
    "broadcast_flag": (0x41A, "u8"),
    "cached_alcohol_flag": (0x1EC, "u8"),
    "cached_alcohol": (0x1E8, "i32"),
    "alcohol_max_base": (0x240, "i32"),
}

FLOAT_POOL = [
    0.0, -0.0, 1.0, 0.5, 1.5, 2.0, 3.0, 0.1, -0.1, -1.0, -2.0, -3.0,
    1e-7, 1e-30, 1.401298464324817e-45, 3.4028234663852886e38,
    float("inf"), float("-inf"), float("nan"), 0.333, 2.5, 10.0,
]
DIFF_POOL = [0, 1, 2, 3, 7, 127, 128, 255, 256, 257, 0x101, 0x1FF,
             -1, -255, -256, 512, 65537, 2147483647, -2147483648]
XP_POOL = [-2147483648, -1000000, -100, -1, 0, 1, 2, 5, 10, 15, 20, 24, 25,
           29, 30, 31, 32, 33, 39, 40, 62, 63, 65, 70, 71, 100, 115, 200,
           999, 1000, 1371, 1372, 1933, 1934, 100000, 2147483646, 2147483647]
ALC_POOL = [-2147483648, -1000, -100, -10, -5, -1, 0, 1, 5, 10, 15, 20, 24,
            35, 42, 50, 95, 99, 100, 109, 110, 114, 115, 150, 200, 300, 500,
            900, 999, 1000, 2000, 1000000000, 2147483646, 2147483647]
COIN_POOL = [-2147483648, -100, -10, -5, -1, 0, 1, 2, 10, 50, 100, 300, 500,
             900, 999, 1000, 1500, 2000, 2147483646, 2147483647]
BYTE120_POOL = [0, 1, 2, 7, 127, 128, 200, 254, 255]

RULE_INT_POOLS = {
    "0xe4": [0, 1, 50, 100, 500, 900, 999, 1000, 2000, 2147483647, -1, -100],
    "0xec": [1, 3, 5, 10, 15, 0, -5, 2147483647, -2147483648],
    "0xf0": [0, 1, 5, 7, 100, -2, 2147483647, -2147483648],
    "0xf8": [0, 1, 10, 35, 50, 99, 150, 2147483647, -1, -100],
    "0x180": [-3, 0, 1, 2, 3, 5, 10, 20, 99, 2147483647],
    "0x120": [0, 1, 2, 3, 5, 20, 2147483647, -1],
}


def default_state(**over):
    s = {
        "total_xp": 0, "level": 1, "coin": 300, "lp": 0, "max_lp": 0,
        "alcohol_max": 0, "trick_count": 0, "hand_limit": 0,
        "soul_capacity": 0, "soul_variety": 0, "difficulty": 0,
        "current_game_level": 1, "run_alcohol_consumed": 0,
        "broadcast_flag": 0, "cached_alcohol_flag": 0,
        "cached_alcohol": 0, "alcohol_max_base": 0,
    }
    s.update(over)
    return s


def rand_i32(rng):
    return rng.randint(INT_MIN, INT_MAX)


def rand_float(rng):
    r = rng.random()
    if r < 0.55:
        return rng.choice(FLOAT_POOL)
    if r < 0.8:
        v = round(rng.uniform(-5.0, 10.0), 4)
        return v if v != 0 else 0.5
    if r < 0.95:
        return rng.uniform(0.0, 100.0)
    return rng.choice([1e-40, 1e-20, 1e-10, 1e10, 1e20, 1e38])


def rand_rule_ov(rng, *, none_prob=0.10, include=(), modifiers_prob=0.5):
    if rng.random() < none_prob:
        return None
    ov = {}
    if "modifiers" in include or rng.random() < modifiers_prob:
        ov["modifiers"] = {"XPMultiplier": rand_float(rng)}
    for k in include:
        if k == "modifiers":
            continue
        if rng.random() < 0.85:
            ov[k] = rng.choice(RULE_INT_POOLS[k])
    for k in RULE_INT_POOLS:
        if k in include:
            continue
        if rng.random() < 0.08:
            ov[k] = rng.choice(RULE_INT_POOLS[k])
    return ov


def write_rule(e, addr, rule):
    if rule is None:
        return 0
    e.uc.mem_write(addr, b"\x00" * 0x300)
    for off, v in rule.values.items():
        if isinstance(v, float):
            e.wf32(addr + off, v)
        else:
            e.wi32(addr + off, s32(int(v)))
    return addr


def setup_state(e, rule, rows, *, st_spec, table=None, fam=None, player=None,
                player_byte120=0, mult_a=None, mult_b=None):
    st = e.reset_state(STATE)
    rp = write_rule(e, RULE_ADDR, rule)
    e.w32(st + 0x2D0, rp)
    if table is None:
        table = rows is not None
    e.w32(st + 0x2D8, 0x6000B000 if (table and rows is not None) else 0)
    for name, (off, kind) in STATE_FIELDS.items():
        if name not in st_spec:
            continue
        v = int(st_spec[name])
        if kind == "i32":
            e.wi32(st + off, s32(v))
        else:
            e.uc.mem_write(st + off, bytes([v & 0xFF]))
    if mult_a is not None:
        e.wf32(st + 0x398, float(mult_a))
    if mult_b is not None:
        e.wf32(st + 0x3A0, float(mult_b))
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


def read_state(e, st):
    out = {}
    for name, (off, kind) in STATE_FIELDS.items():
        if kind == "i32":
            out[name] = e.ri32(st + off)
        else:
            out[name] = e.uc.mem_read(st + off, 1)[0]
    return out


def reset_logs(e):
    e.broadcasts.clear()
    e.stat_events.clear()
    e.seq.clear()
    e.param_diff_calls.clear()
    e.getrow_calls.clear()
    e.cached_calls.clear()


def exe_codes(e):
    return [hex(b["delegate_off"]) for b in e.broadcasts if "delegate_off" in b]


def exe_bcast_canon(e):
    out = []
    for b in e.broadcasts:
        off = b.get("delegate_off")
        if off == 0xB0:
            out.append(["0xb0", b.get("byte0")])
        elif off == 0xA0:
            dw = b.get("dwords") or [0, 0]
            out.append(["0xa0", dw[0], dw[1]])
        else:
            out.append([hex(off) if isinstance(off, int) else off,
                        list(b.get("dwords") or []), b.get("byte0")])
    return out


def port_events_canon(events):
    out = []
    for ev in events:
        name, payload = ev[0], ev[1]
        if name == "one_shot_flag_broadcast":
            out.append(["0xb0", 1 if payload else 0])
        elif name == "cached_alcohol_changed":
            out.append(["0xa0", payload[0], payload[1]])
        else:
            out.append([name, payload])
    return out


def port_event_codes(events):
    code = {
        "effective_xp_changed": "0x158",
        "cached_alcohol_changed": "0xa0",
        "lp_changed": "0xc0",
        "level_changed": "0x148",
        "one_shot_flag_broadcast": "0xb0",
        "coin_changed_0x40": "0x40",
        "COIN_ZERO": "COIN_ZERO",
        "COIN_EARNED": "COIN_EARNED",
    }
    return [code.get(ev[0], ev[0]) for ev in events]


def exe_coin_sem(e):
    out = []
    for ev in e.seq:
        if ev[0] == "broadcast":
            off, dw, b0 = ev[1], ev[2], ev[3]
            if off == 0x40:
                out.append(["coin_changed_0x40", list(dw or [])])
            elif off == 0xB0:
                out.append(["one_shot_flag_broadcast", b0])
            else:
                out.append(["broadcast", hex(off), list(dw or []), b0])
        else:
            out.append(["stat", ev[1], ev[2]])
    return out


def port_coin_sem(events):
    out = []
    for pev in events:
        n, payload = pev[0], pev[1]
        if n == "coin_changed_0x40":
            out.append([n, list(payload)])
        elif n == "COIN_ZERO":
            out.append(["stat", "COIN_ZERO", payload["value"]])
        elif n == "COIN_EARNED":
            out.append(["stat", "COIN_EARNED", payload["amount"]])
        elif n == "one_shot_flag_broadcast":
            out.append([n, 1])
        else:
            out.append([n, payload])
    return out


def make_rule(ov):
    return None if ov is None else M.Rule(copy.deepcopy(ov))


def rule_vec(ov):
    return "null" if ov is None else jsonable(ov)


RESULTS = []
VECTORS = []
CURRENT_GROUP = [""]


def record(cid, runner, vinputs, exe, port, ok, note="", extra=None):
    status = "MATCH" if ok else "MISMATCH"
    RESULTS.append({
        "id": cid, "group": CURRENT_GROUP[0], "runner": runner,
        "inputs": jsonable(vinputs) if vinputs is not None else None,
        "exe": jsonable(exe), "port": jsonable(port), "status": status,
        "note": note, "extra": jsonable(extra) if extra else {},
    })
    if runner and vinputs is not None:
        VECTORS.append({"id": cid, "runner": runner, "inputs": jsonable(vinputs)})


def error_record(cid, runner, vinputs, exc):
    RESULTS.append({
        "id": cid, "group": CURRENT_GROUP[0], "runner": runner,
        "inputs": jsonable(vinputs) if vinputs is not None else None,
        "exe": None, "port": None, "status": "ERROR",
        "note": f"{type(exc).__name__}: {exc} | {traceback.format_exc().splitlines()[-2:]}",
        "extra": {},
    })


def rand_row(rng, extreme=False):
    val = lambda: rand_i32(rng) if extreme else rng.choice(XP_POOL)
    alc = rng.choice(ALC_POOL) if extreme or rng.random() < 0.5 else rng.randint(-50, 200)
    return {
        "XPToThisLevel": rng.choice(XP_POOL),
        "XPToThisLevelHard": rng.choice(XP_POOL),
        "AlcoholMax": alc,
        "TrickCount": rng.choice([-10, -1, 0, 1, 5, 6, 100, INT_MIN, INT_MAX, rng.randint(-5, 10)]) if rng.random() < 0.6 else rng.randint(-5, 10),
        "HandLimit": rng.choice([-10, -1, 0, 1, 2, 3, 4, 20, INT_MIN, INT_MAX, rng.randint(-5, 10)]) if rng.random() < 0.6 else rng.randint(-5, 10),
        "LP": rng.choice([-10, -1, 0, 1, 2, 5, 50, INT_MIN, INT_MAX, rng.randint(-5, 10)]) if rng.random() < 0.6 else rng.randint(-5, 10),
        "SoulCapacity": rng.choice([-5, 0, 1, 3, 4, 20, INT_MIN, INT_MAX, rng.randint(-5, 10)]),
        "SoulVariety": rng.choice([-5, 0, 1, 4, 7, 20, INT_MIN, INT_MAX, rng.randint(-5, 10)]),
    }


def gen_rows(rng, allow_none=0.10, allow_empty=0.05):
    r = rng.random()
    if r < allow_none:
        return None
    if r < allow_none + allow_empty:
        return []
    if r < allow_none + allow_empty + 0.28:
        n = rng.randint(1, 8)
        rows = [rand_row(rng) for _ in range(n)]
        # make real-ish prefix order monotonic sometimes
        if rng.random() < 0.6:
            acc = 0
            for row in rows:
                row["XPToThisLevel"] = acc + rng.choice([0, 1, 5, 10, 20, 30])
                row["XPToThisLevelHard"] = rng.choice([-1, row["XPToThisLevel"], row["XPToThisLevel"] + rng.choice([1, 5, 10, 25])])
                acc = row["XPToThisLevel"]
        return rows
    return REAL_ROWS


def rows_vec(rows):
    if rows is REAL_ROWS:
        return None  # omit -> default real rows
    if rows is None:
        return "null"
    return jsonable(rows)


def put_rows_input(vinputs, rows):
    rv = rows_vec(rows)
    if rv is not None:
        vinputs["rows"] = rv


def write_syn_row(e, addr, row):
    e.uc.mem_write(addr, b"\x00" * 0x30)
    for off, key in [(0x08, "XPToThisLevel"), (0x0C, "XPToThisLevelHard"),
                     (0x10, "AlcoholMax"), (0x14, "TrickCount"),
                     (0x18, "HandLimit"), (0x1C, "LP"),
                     (0x20, "SoulCapacity"), (0x24, "SoulVariety")]:
        e.wi32(addr + off, s32(int(row.get(key, 0))))
    return addr


# ---------------------------------------------------------------------------
# Groups
# ---------------------------------------------------------------------------

def group_effective(e, rng, n):
    for i in range(n):
        cid = f"A13R3_effective_{i:03d}"
        if i < len(DIFF_POOL):
            diff = DIFF_POOL[i % len(DIFF_POOL)]
            total = XP_POOL[(i * 7) % len(XP_POOL)]
            ov = {"modifiers": {"XPMultiplier": FLOAT_POOL[i % len(FLOAT_POOL)]}}
            if i % 11 == 0:
                ov = None
        else:
            diff = rng.choice(DIFF_POOL) if rng.random() < 0.6 else rand_i32(rng)
            total = rng.choice(XP_POOL) if rng.random() < 0.6 else rand_i32(rng)
            ov = rand_rule_ov(rng, none_prob=0.12, include=("modifiers",))
        vinputs = {"total_xp": total, "difficulty": diff, "rule": rule_vec(ov)}
        try:
            rule = make_rule(ov)
            st = setup_state(e, rule, REAL_ROWS, st_spec=default_state(total_xp=total))
            reset_logs(e)
            exe = s32(e.call(0x144E07F00, (st, diff & 0xFFFFFFFF)))
            port = int(M.effective_total_xp(total, diff, rule))
            record(cid, "effective_total_xp", vinputs, exe, port, exe == port)
        except Exception as exc:
            error_record(cid, "effective_total_xp", vinputs, exc)


def group_calc_level(e, rng, n):
    e.set_rows(REAL_ROWS, base=ROWS_ADDR)
    for i in range(n):
        cid = f"A13R3_calc_level_{i:03d}"
        if i < len(DIFF_POOL):
            diff = DIFF_POOL[i]
            xp = XP_POOL[(i * 5 + 3) % len(XP_POOL)]
            rows = REAL_ROWS if i % 5 != 0 else None
            ov = {} if i % 4 else {"0x180": rng.choice(RULE_INT_POOLS["0x180"])}
        else:
            diff = rng.choice(DIFF_POOL) if rng.random() < 0.6 else rand_i32(rng)
            xp = rng.choice(XP_POOL) if rng.random() < 0.6 else rand_i32(rng)
            rows = gen_rows(rng)
            ov = rand_rule_ov(rng, none_prob=0.08, include=("0x180",), modifiers_prob=0.0)
        vinputs = {"xp": xp, "difficulty": diff, "rule": rule_vec(ov)}
        put_rows_input(vinputs, rows)
        try:
            rule = make_rule(ov)
            e.set_rows(rows, base=ROWS_ADDR)
            st = setup_state(e, rule, rows, st_spec=default_state())
            reset_logs(e)
            exe = s32(e.call(0x144E07FB0, (st, s32(xp), diff & 0xFFFFFFFF)))
            port = int(M.calc_level_for_xp(xp, diff, rows, rule))
            record(cid, "calc_level_for_xp", vinputs, exe, port, exe == port)
        except Exception as exc:
            error_record(cid, "calc_level_for_xp", vinputs, exc)


def group_cumulative(e, rng, n):
    for i in range(n):
        cid = f"A13R3_cumulative_{i:03d}"
        if i < len(DIFF_POOL):
            diff = DIFF_POOL[i]
            rows = REAL_ROWS if i % 4 else (None if i % 8 == 0 else [rand_row(rng) for _ in range(3)])
            ov = {} if i % 3 else {"0x180": rng.choice(RULE_INT_POOLS["0x180"])}
        else:
            diff = rng.choice(DIFF_POOL) if rng.random() < 0.6 else rand_i32(rng)
            rows = gen_rows(rng, allow_none=0.10, allow_empty=0.06)
            ov = rand_rule_ov(rng, none_prob=0.08, include=("0x180",), modifiers_prob=0.0)
        vinputs = {"difficulty": diff, "rule": rule_vec(ov)}
        put_rows_input(vinputs, rows)
        try:
            rule = make_rule(ov)
            e.set_rows(rows, base=ROWS_ADDR)
            st = setup_state(e, rule, rows, st_spec=default_state())
            out = OUT
            e.uc.mem_write(out, b"\x00" * 0x20)
            reset_logs(e)
            e.call(0x144E0A7B0, (st, out, diff & 0xFFFFFFFF))
            ptr, cnt = e.r64(out), e.r32(out + 8)
            exe = [e.ri32(ptr + 4 * k) for k in range(cnt)] if ptr and cnt else []
            port = list(M.get_cumulative_xp_table(rows, diff, rule))
            record(cid, "cumulative_xp_table", vinputs, exe, port, exe == port)
        except Exception as exc:
            error_record(cid, "cumulative_xp_table", vinputs, exc)


def group_preview(e, rng, n):
    for i in range(n):
        cid = f"A13R3_preview_{i:03d}"
        diff = DIFF_POOL[i] if i < len(DIFF_POOL) else (
            rng.choice(DIFF_POOL) if rng.random() < 0.6 else rand_i32(rng))
        total = rng.choice(XP_POOL) if rng.random() < 0.7 else rand_i32(rng)
        level = rng.choice([-3, 0, 1, 2, 5, 10, 20, 21, INT_MAX, INT_MIN, rng.randint(-2, 25)])
        coin = rng.choice(COIN_POOL)
        rows = gen_rows(rng, allow_none=0.15, allow_empty=0.05)
        if i < len(DIFF_POOL):
            rows = REAL_ROWS
        ov = rand_rule_ov(rng, none_prob=0.10, include=("0x180", "0xf8", "modifiers"))
        st_spec = default_state(total_xp=total, level=level, coin=coin)
        vinputs = {"state": st_spec, "difficulty": diff, "rule": rule_vec(ov)}
        put_rows_input(vinputs, rows)
        try:
            rule = make_rule(ov)
            e.set_rows(rows, base=ROWS_ADDR)
            st = setup_state(e, rule, rows, st_spec=st_spec)
            out = OUT
            e.uc.mem_write(out, b"\x00" * 0x40)
            reset_logs(e)
            e.call(0x144E0ABB0, (st, out, diff & 0xFFFFFFFF))
            exe = list(struct.unpack("<12i", bytes(e.uc.mem_read(out, 48))))
            port = list(M.get_difficulty_preview(M.PlayerState(**st_spec), diff, rows, rule))
            record(cid, "get_difficulty_preview", vinputs, exe, port, exe == port)
        except Exception as exc:
            error_record(cid, "get_difficulty_preview", vinputs, exc)


def group_get_difficulty(e, rng, n):
    for i in range(n):
        cid = f"A13R3_get_difficulty_{i:03d}"
        if i < 8:
            cur = [-3, 0, 1, 2, 5, 20, 21, INT_MAX][i]
            glc = [0, 1, 2, 5, 5, 20, 21, 1][i]
            saved = [0, 1, 2, 5, 0, 0, 1, 1][i]
            ov = {"0x120": glc} if i != 7 else None
        else:
            cur = rng.choice([-3, 0, 1, 2, 3, 5, 10, 20, 21, INT_MAX, INT_MIN, rng.randint(-5, 25)])
            saved = rng.choice([0, 1, 2, 7, 127, 128, 254, 255])
            ov = rand_rule_ov(rng, none_prob=0.12, include=("0x120",), modifiers_prob=0.0)
        st_spec = default_state(current_game_level=cur, difficulty=saved)
        vinputs = {"state": st_spec, "rule": rule_vec(ov)}
        try:
            rule = make_rule(ov)
            st = setup_state(e, rule, REAL_ROWS, st_spec=st_spec)
            reset_logs(e)
            exe = e.call(0x144E0AAD0, (st,)) & 0xFF
            port = int(M.get_difficulty(M.PlayerState(**st_spec), rule))
            record(cid, "get_difficulty", vinputs, exe, port, exe == port)
        except Exception as exc:
            error_record(cid, "get_difficulty", vinputs, exc)


def group_apply_level_row(e, rng, n):
    e.set_rows(REAL_ROWS, base=ROWS_ADDR)
    for i in range(n):
        cid = f"A13R3_apply_row_{i:03d}"
        rows = REAL_ROWS
        if i % 2 == 0:
            idx = rng.randint(1, len(REAL_ROWS))
            row = REAL_ROWS[idx - 1]
            row_use = "rows"
        else:
            row = rand_row(rng, extreme=(i % 4 == 1))
            row_use = "syn"
        st_spec = default_state(
            alcohol_max=rng.choice(ALC_POOL),
            broadcast_flag=rng.choice([0, 1]),
            cached_alcohol_flag=rng.choice([0, 1]),
            cached_alcohol=rng.choice(ALC_POOL),
            alcohol_max_base=rng.choice(ALC_POOL),
            lp=rng.choice([-5, 0, 1, 5, INT_MAX, rng.randint(0, 20)]),
            max_lp=rng.choice([-5, 0, 1, 5, INT_MAX, rng.randint(0, 20)]),
            trick_count=rng.randint(-2, 8),
            hand_limit=rng.randint(-2, 8),
        )
        ov = rand_rule_ov(rng, none_prob=0.15, include=("0xf8",), modifiers_prob=0.0)
        vinputs = {"state": st_spec, "row": row, "rule": rule_vec(ov)}
        try:
            rule = make_rule(ov)
            st = setup_state(e, rule, rows, st_spec=st_spec)
            if row_use == "rows":
                row_ptr = e.rows[idx]
            else:
                row_ptr = write_syn_row(e, SYN_ROW_ADDR, row)
            reset_logs(e)
            e.call(0x144E05E50, (st, row_ptr))
            exe = {"state": read_state(e, st), "events": exe_bcast_canon(e)}
            ps = M.PlayerState(**st_spec)
            M.apply_level_row(ps, row, rule)
            port = {"state": ps.as_dict(), "events": port_events_canon(ps.events)}
            ok = exe["state"] == port["state"] and exe["events"] == port["events"]
            note = ""
            if not ok:
                diffs = {k: (exe["state"][k], port["state"][k])
                         for k in exe["state"] if exe["state"][k] != port["state"][k]}
                if diffs:
                    note += f"state diff {diffs}"
                if exe["events"] != port["events"]:
                    note += f" events exe={exe['events']} port={port['events']}"
            record(cid, "apply_level_row", vinputs, exe, port, ok, note)
        except Exception as exc:
            error_record(cid, "apply_level_row", vinputs, exc)


def group_add_battle_xp(e, rng, n):
    for i in range(n):
        cid = f"A13R3_add_xp_{i:03d}"
        rows = gen_rows(rng, allow_none=0.12, allow_empty=0.04)
        if i < 8:
            rows = REAL_ROWS if i % 4 else None
        st_spec = default_state(
            total_xp=rng.choice(XP_POOL),
            level=rng.choice([-2, 0, 1, 2, 3, 5, 10, 20, 21, 25, 99, INT_MAX, INT_MIN]),
            lp=rng.choice([-5, 0, 1, 5, 15, 50, INT_MAX, rng.randint(0, 30)]),
            max_lp=rng.choice([-5, 0, 1, 5, 15, 50, INT_MAX, rng.randint(0, 30)]),
            alcohol_max=rng.choice(ALC_POOL),
            coin=rng.choice(COIN_POOL),
            current_game_level=rng.choice([-2, 0, 1, 2, 3, 5, 20, 21, INT_MAX, INT_MIN]),
            difficulty=rng.choice([0, 1, 2, 7, 127, 128, 254, 255]),
            run_alcohol_consumed=rng.choice([-5, 0, 1, 7, 100, INT_MAX, INT_MIN, rng.randint(0, 20)]),
            broadcast_flag=rng.choice([0, 1]),
            cached_alcohol_flag=rng.choice([0, 1]),
            cached_alcohol=rng.choice(ALC_POOL),
            alcohol_max_base=rng.choice(ALC_POOL),
            hand_limit=rng.randint(-2, 8),
            soul_capacity=rng.randint(-2, 8),
            soul_variety=rng.randint(-2, 8),
            trick_count=rng.randint(-2, 8),
        )
        amount = rng.choice(XP_POOL) if rng.random() < 0.75 else rand_i32(rng)
        if i < 10:
            amount = [0, 1, -1, -5, 10, 25, 29, 39, 50, 2147483647][i]
        ov = rand_rule_ov(rng, none_prob=0.12, include=("modifiers", "0x180", "0xf8", "0x120"))
        vinputs = {"state": st_spec, "amount": amount, "rule": rule_vec(ov)}
        put_rows_input(vinputs, rows)
        try:
            rule = make_rule(ov)
            e.set_rows(rows, base=ROWS_ADDR)
            st = setup_state(e, rule, rows, st_spec=st_spec)
            out = OUT
            e.uc.mem_write(out, b"\x00" * 0x20)
            reset_logs(e)
            e.call(0x144E05570, (st, out, s32(amount)))
            exe_eff = None
            for b in e.broadcasts:
                if b.get("delegate_off") == 0x158 and b.get("dwords"):
                    exe_eff = b["dwords"][0]
            exe = {
                "state": read_state(e, st),
                "effective_xp": exe_eff,
                "broadcast_seq": exe_codes(e),
                "param_diff_calls": len(e.param_diff_calls),
            }
            ps = M.PlayerState(**st_spec)
            pres = M.add_battle_xp(ps, amount, rows, rule)
            port = {
                "state": ps.as_dict(),
                "effective_xp": pres.get("effective_xp"),
                "leveled_up": pres.get("leveled_up"),
                "level": pres.get("level"),
                "total_xp": pres.get("total_xp"),
                "broadcast_seq": [c for c in port_event_codes(ps.events)
                                  if c != "(port:synthetic_alc_event)"],
            }
            ok = (exe["state"] == port["state"]
                  and exe["effective_xp"] == port["effective_xp"]
                  and exe["broadcast_seq"] == port["broadcast_seq"]
                  and port["level"] == exe["state"]["level"]
                  and port["total_xp"] == exe["state"]["total_xp"]
                  and port["leveled_up"] == (exe["state"]["level"] > st_spec["level"]))
            note = "level_up_params not observable in emulator (MakeLevelUpParamDiff hooked to empty TArray)"
            if not ok:
                diffs = {k: (exe["state"][k], port["state"][k])
                         for k in exe["state"] if exe["state"][k] != port["state"][k]}
                note += (f" | state diff {diffs} eff exe={exe['effective_xp']} port={port['effective_xp']}"
                         f" seq exe={exe['broadcast_seq']} port={port['broadcast_seq']}")
            record(cid, "add_battle_xp", vinputs, exe, port, ok, note)
        except Exception as exc:
            error_record(cid, "add_battle_xp", vinputs, exc)


def _coin_case(e, rng, cid, *, mode, st_spec, rule_ov, arg, gain=True):
    """mode: 'helper' (0x144E12820), 'set' (0x144E12810), 'add' (0x144E0F1E0 clamp
    + wrapper for gain=true, matching agent-13 round-2 mapping)."""
    if mode == "helper":
        vinputs = None
        runner = None
    elif mode == "set":
        runner = "set_coin"
        vinputs = {"state": st_spec, "value": arg, "rule": rule_vec(rule_ov)}
    else:
        runner = "add_coin"
        vinputs = {"state": st_spec, "delta": arg, "rule": rule_vec(rule_ov),
                   "broadcast_gain": bool(gain)}
    try:
        rule = make_rule(rule_ov)
        ret_reg = None
        if mode == "helper":
            st = setup_state(e, rule, REAL_ROWS, st_spec=st_spec)
            reset_logs(e)
            ret_reg = s32(e.call(0x144E12820, (st, s32(arg), 1 if gain else 0)))
        elif mode == "set":
            st = setup_state(e, rule, REAL_ROWS, st_spec=st_spec)
            reset_logs(e)
            ret_reg = s32(e.call(0x144E12810, (st, s32(arg))))
        else:
            # Step 1: clamp+helper no-gain path 0x144e0f1e0
            st = setup_state(e, rule, REAL_ROWS, st_spec=st_spec)
            reset_logs(e)
            e.call(0x144E0F1E0, (st, s32(arg)))
            clamped = e.ri32(st + 0x238)
            if not gain:
                ret_reg = clamped
            else:
                # Step 2: fresh state, wrapper 0x144e12810 (r8b=1) with the
                # exe-clamped value (helper clamp idempotent).
                st = setup_state(e, rule, REAL_ROWS, st_spec=st_spec)
                reset_logs(e)
                ret_reg = s32(e.call(0x144E12810, (st, clamped)))
        exe = {"state": read_state(e, st), "events": exe_coin_sem(e)}
        ps = M.PlayerState(**st_spec)
        if mode == "helper":
            ret = M._add_coin_helper(ps, arg, rule, bool(gain))
        elif mode == "set":
            ret = M.set_coin(ps, arg, rule)
        else:
            ret = M.add_coin(ps, arg, rule, broadcast_gain=bool(gain))
        port = {"state": ps.as_dict(), "events": port_coin_sem(ps.events)}
        ok = exe["state"] == port["state"] and exe["events"] == port["events"]
        extra = {"ret_reg": ret_reg, "port_return": ret, "early_out": ps.coin == st_spec["coin"]}
        note = ""
        if not ok:
            diffs = {k: (exe["state"][k], port["state"][k])
                     for k in exe["state"] if exe["state"][k] != port["state"][k]}
            note = f"state diff {diffs} events exe={exe['events']} port={port['events']}"
        record(cid, runner, vinputs, exe, port, ok, note, extra)
    except Exception as exc:
        error_record(cid, runner, vinputs, exc)


def group_add_coin_helper(e, rng, n):
    for i in range(n):
        cid = f"A13R3_coin_helper_{i:03d}"
        st_spec = default_state(
            coin=rng.choice(COIN_POOL) if rng.random() < 0.8 else rand_i32(rng),
            broadcast_flag=rng.choice([0, 1]),
        )
        edx = rng.choice(COIN_POOL) if rng.random() < 0.85 else rand_i32(rng)
        gain = rng.random() < 0.6
        ov = rand_rule_ov(rng, none_prob=0.12, include=("0xe4",), modifiers_prob=0.0)
        _coin_case(e, rng, cid, mode="helper", st_spec=st_spec, rule_ov=ov, arg=edx, gain=gain)


def group_set_coin(e, rng, n):
    for i in range(n):
        cid = f"A13R3_set_coin_{i:03d}"
        st_spec = default_state(
            coin=rng.choice(COIN_POOL) if rng.random() < 0.8 else rand_i32(rng),
            broadcast_flag=rng.choice([0, 1]),
        )
        val = rng.choice(COIN_POOL) if rng.random() < 0.85 else rand_i32(rng)
        ov = rand_rule_ov(rng, none_prob=0.12, include=("0xe4",), modifiers_prob=0.0)
        _coin_case(e, rng, cid, mode="set", st_spec=st_spec, rule_ov=ov, arg=val)


def group_add_coin(e, rng, n):
    for i in range(n):
        cid = f"A13R3_add_coin_{i:03d}"
        st_spec = default_state(
            coin=rng.choice(COIN_POOL) if rng.random() < 0.8 else rand_i32(rng),
            broadcast_flag=rng.choice([0, 1]),
        )
        delta = rng.choice(COIN_POOL) if rng.random() < 0.85 else rand_i32(rng)
        gain = rng.random() < 0.6
        ov = rand_rule_ov(rng, none_prob=0.12, include=("0xe4",), modifiers_prob=0.0)
        _coin_case(e, rng, cid, mode="add", st_spec=st_spec, rule_ov=ov, arg=delta, gain=gain)


def group_excess(e, rng, n):
    for i in range(n):
        cid = f"A13R3_excess_{i:03d}"
        alc = rng.choice(ALC_POOL) if rng.random() < 0.8 else rand_i32(rng)
        mx = rng.choice(ALC_POOL) if rng.random() < 0.8 else rand_i32(rng)
        fam = {"alcohol": alc, "alcohol_max": mx}
        vinputs = {"fam": fam}
        try:
            st = setup_state(e, M.Rule(), REAL_ROWS, st_spec=default_state(), fam=fam)
            reset_logs(e)
            exe = s32(e.call(0x144DAA4D0, (FAM_DATA,)))
            port = int(M.get_excess_alcohol(fam))
            record(cid, "get_excess_alcohol", vinputs, exe, port, exe == port)
        except Exception as exc:
            error_record(cid, "get_excess_alcohol", vinputs, exc)


def group_overkill(e, rng, n):
    for i in range(n):
        cid = f"A13R3_overkill_{i:03d}"
        fam = None if rng.random() < 0.15 else {
            "alcohol": rng.choice(ALC_POOL) if rng.random() < 0.8 else rand_i32(rng),
            "alcohol_max": rng.choice(ALC_POOL) if rng.random() < 0.8 else rand_i32(rng),
        }
        player = None if rng.random() < 0.15 else {"alcohol": 0}
        b120 = rng.choice(BYTE120_POOL)
        ov = rand_rule_ov(rng, none_prob=0.15, include=("0xec",), modifiers_prob=0.0)
        ps = None if player is None else {"byte_0x120": b120}
        vinputs = {"fam": fam, "player_status": ps, "rule": rule_vec(ov)}
        try:
            rule = make_rule(ov)
            st = setup_state(e, rule, REAL_ROWS, st_spec=default_state(), fam=fam,
                             player=player, player_byte120=b120)
            reset_logs(e)
            exe = bool(e.call(0x144DF26B0, (st,)) & 0xFF)
            port = bool(M.is_fam_overkill(copy.deepcopy(fam), copy.deepcopy(ps), rule))
            record(cid, "is_fam_overkill", vinputs, exe, port, exe == port)
        except Exception as exc:
            error_record(cid, "is_fam_overkill", vinputs, exc)


def group_coin_mult(e, rng, n):
    for i in range(n):
        cid = f"A13R3_coin_mult_{i:03d}"
        reward = rng.choice(COIN_POOL) if rng.random() < 0.8 else rand_i32(rng)
        a = rand_float(rng)
        b = rand_float(rng)
        vinputs = {"reward": reward, "mult_a": a, "mult_b": b}
        try:
            st = setup_state(e, M.Rule(), REAL_ROWS, st_spec=default_state(), mult_a=a, mult_b=b)
            reset_logs(e)
            exe = s32(e.call(0x144DEB5F0, (st, s32(reward))))
            port = int(M.apply_coin_gained_multiplier(reward, a, b))
            record(cid, "apply_coin_gained_multiplier", vinputs, exe, port, exe == port)
        except Exception as exc:
            error_record(cid, "apply_coin_gained_multiplier", vinputs, exc)


def group_victory(e, rng, n):
    for i in range(n):
        cid = f"A13R3_victory_{i:03d}"
        fam = None if rng.random() < 0.15 else {
            "alcohol": rng.choice(ALC_POOL) if rng.random() < 0.75 else rand_i32(rng),
            "alcohol_max": rng.choice(ALC_POOL) if rng.random() < 0.75 else rand_i32(rng),
        }
        player = None if rng.random() < 0.15 else {
            "alcohol": rng.choice(ALC_POOL) if rng.random() < 0.75 else rand_i32(rng),
        }
        b120 = rng.choice(BYTE120_POOL)
        r = rng.random()
        if r < 0.10:
            lm = None
            lm_mode = "none"
        elif r < 0.20:
            lm = None
            lm_mode = "partial_missing"
        else:
            lm = rng.choice([INT_MIN, INT_MAX, -3, -1, 0, 1, 2, 3, 10, 100,
                             rng.randint(-5, 15)])
            lm_mode = "int"
        ov = rand_rule_ov(rng, none_prob=0.15, include=("0xec", "0xf0", "modifiers"))
        a = rand_float(rng)
        b = rand_float(rng)
        ps = None if player is None else {"byte_0x120": b120}
        vinputs = {"fam": fam, "player": player, "rule": rule_vec(ov),
                   "mult_a": a, "mult_b": b, "player_status": ps}
        if lm_mode == "int":
            vinputs["level_multiplier"] = lm
        try:
            rule = make_rule(ov)
            if lm_mode == "none":
                e.cfg_level_outer = 0
                e.cfg_level_inner = 0
            elif lm_mode == "partial_missing":
                e.cfg_level_outer = e.level_asset
                e.cfg_level_inner = 0
            else:
                e.cfg_level_outer = e.level_asset
                e.cfg_level_inner = e.level_inner_obj
                e.wi32(e.level_inner_obj + 0x54, s32(lm))
            st = setup_state(e, rule, REAL_ROWS, st_spec=default_state(), fam=fam,
                             player=player, player_byte120=b120, mult_a=a, mult_b=b)
            reset_logs(e)
            exe = s32(e.call(0x144DED2B0, (st,)))
            pres = M.calc_victory_coin_reward(
                copy.deepcopy(fam), copy.deepcopy(player),
                lm if lm_mode == "int" else None, rule, a, b, copy.deepcopy(ps))
            port = pres["reward"]
            record(cid, "calc_victory_coin_reward", vinputs, exe,
                   {"reward": port, "level_mult_mode": lm_mode,
                    "intermediates": {k: v for k, v in pres.items() if k != "reward"}},
                   exe == port, note=f"lm_mode={lm_mode}")
            # vector inputs: partial_missing is indistinguishable from fallback in runners
        except Exception as exc:
            error_record(cid, "calc_victory_coin_reward", vinputs, exc)


def group_deck(e, rng, n):
    for i in range(n):
        cid = f"A13R3_deck_{i:03d}"
        k = rng.randint(0, 8)
        if i < 6:
            k = [0, 1, 2, 3, 4, 6][i]
        comps = []
        for j in range(k):
            if rng.random() < 0.10:
                comps.append(None)
                continue
            if rng.random() < 0.55:
                alc = rng.choice([-2147483648, -10, -5, -1, 0, 1, 2, 4, 5, 10, 20, 50, 2147483647])
            else:
                alc = rng.randint(-50, 200)
            if rng.random() < 0.55:
                sp = rng.choice([0, 1, 2, 127, 128, 255, 256, 257, 512, 65535, 65536, 65537, -1, -256, -255])
            else:
                sp = rng.randint(-1000, 1000)
            comps.append({"alcohol": alc, "is_special": sp})
        a = rand_float(rng)
        b = rand_float(rng)
        vinputs = {"components": comps, "mult_a": a, "mult_b": b}
        try:
            st = setup_state(e, M.Rule(), REAL_ROWS, st_spec=default_state(), mult_a=a, mult_b=b)
            nn = len(comps)
            arr = e.alloc(max(8, 8 * nn))
            for ci, c in enumerate(comps):
                if c is None:
                    e.w64(arr + ci * 8, 0)
                    continue
                p = e.alloc(0x60)
                e.uc.mem_write(p, b"\x00" * 0x60)
                e.wi32(p + 0x4C, s32(int(c["alcohol"])))
                e.uc.mem_write(p + 0x48, bytes([int(c.get("is_special", 0)) & 0xFF]))
                e.w64(arr + ci * 8, p)
            e.w64(st + 0xC8, arr)
            e.wi32(st + 0xD0, nn)
            outs = DECK_OUT
            e.uc.mem_write(outs, b"\x00" * 0x20)
            reset_logs(e)
            e.call(0x144DECDE0, (st, outs, outs + 4, outs + 8), stack_args=(outs + 12,),
                   max_insn=3000000)
            exe = list(struct.unpack("<4i", bytes(e.uc.mem_read(outs, 16))))
            pres = M.calc_drink_deck_bonus(copy.deepcopy(comps), a, b)
            port = [pres["sum_alcohol"], pres["special_count"],
                    pres["same_alcohol_count"], pres["bonus"]]
            record(cid, "calc_drink_deck_bonus", vinputs, exe, port, exe == port)
        except Exception as exc:
            error_record(cid, "calc_drink_deck_bonus", vinputs, exc)


GROUP_FUNCS = [
    ("effective", group_effective, 56),
    ("calc_level", group_calc_level, 52),
    ("cumulative", group_cumulative, 36),
    ("preview", group_preview, 44),
    ("get_difficulty", group_get_difficulty, 28),
    ("apply_level_row", group_apply_level_row, 52),
    ("add_battle_xp", group_add_battle_xp, 52),
    ("add_coin_helper", group_add_coin_helper, 52),
    ("set_coin", group_set_coin, 32),
    ("add_coin", group_add_coin, 32),
    ("excess", group_excess, 24),
    ("overkill", group_overkill, 40),
    ("coin_mult", group_coin_mult, 44),
    ("victory", group_victory, 44),
    ("deck", group_deck, 44),
]


def load_env(cand: Path, emu_dir: Path):
    """Import par03_emu43 + p07_scoring_model, load real level rows, create emulator."""
    global M, REAL_ROWS, e, Emu43, EXE_PATH
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    sys.path.insert(0, str(emu_dir))
    sys.path.insert(0, str(cand / "tools" / "gameplay"))
    import p07_scoring_model as _M
    from par03_emu43 import Emu43 as _Emu43, EXE_PATH as _EXE_PATH, STUB_BASE
    from scoring_emu_ext import make_fuzz_emu_class
    M = _M
    EXE_PATH = _EXE_PATH
    Emu43 = make_fuzz_emu_class(_Emu43, _EXE_PATH, STUB_BASE)

    rows_doc = json.loads((cand / "analysis" / "gameplay" / "extracted" / "data" / "tables" / "DT_PlayerLevelStatus.json").read_text(encoding="utf-8"))
    REAL_ROWS = [rows_doc["rows"][str(i)] for i in range(1, rows_doc["rowCount"] + 1)]

    e = Emu43()
    return e


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", default="")
    ap.add_argument("--emu-dir", default="")
    ap.add_argument("--out", default=str(HERE / "fuzz_results.json"))
    ap.add_argument("--vectors-out", default=str(HERE / "fuzz_vectors.json"))
    ap.add_argument("--seed", type=int, default=20270101)
    ap.add_argument("--per-group", type=int, default=0)
    args = ap.parse_args()

    cand = Path(args.candidate).resolve() if args.candidate else _find_repo_root(HERE)
    emu_dir = Path(args.emu_dir).resolve() if args.emu_dir else _find_emu_dir(HERE, cand)
    e = load_env(cand, emu_dir)
    for name, fn, count in GROUP_FUNCS:
        n = min(count, args.per_group) if args.per_group else count
        CURRENT_GROUP[0] = name
        rng = random.Random(f"{args.seed}:{name}")
        before = len(RESULTS)
        # time each group
        import time
        t0 = time.time()
        fn(e, rng, n)
        got = len(RESULTS) - before
        st = Counter(r["status"] for r in RESULTS[before:])
        print(f"[{name}] cases={got} {dict(st)} {time.time()-t0:.1f}s", file=sys.stderr, flush=True)

    summary = Counter(r["status"] for r in RESULTS)
    groups = {}
    for r in RESULTS:
        groups.setdefault(r["group"], Counter())[r["status"]] += 1
    mismatches = [r for r in RESULTS if r["status"] != "MATCH"]
    ret_notes = []
    for r in RESULTS:
        ex = r.get("extra") or {}
        if isinstance(ex, dict) and "ret_reg" in ex:
            early = bool(ex.get("early_out"))
            eq = ex.get("ret_reg") == ex.get("port_return")
            if early:
                ret_notes.append({"id": r["id"], "exe_ret_reg": ex.get("ret_reg"),
                                  "port_return": ex.get("port_return"), "equal": eq})
    out = {
        "agent": "agent-13",
        "task": "fix03 round-3 helper new randomized/boundary exe differential fuzz",
        "candidate": str(cand),
        "seed": args.seed,
        "exe_sha256": hashlib.sha256(EXE_PATH.read_bytes()).hexdigest(),
        "model_sha256": hashlib.sha256((cand / "tools/gameplay/p07_scoring_model.py").read_bytes()).hexdigest(),
        "emu_sha256": hashlib.sha256((emu_dir / "par03_emu43.py").read_bytes()).hexdigest(),
        "total_cases": len(RESULTS),
        "summary": dict(summary),
        "groups": {k: dict(v) for k, v in groups.items()},
        "vector_count": len(VECTORS),
        "mismatch_ids": [r["id"] for r in mismatches],
        "mismatches": mismatches,
        "early_out_return_notes": ret_notes,
        "results": RESULTS,
    }
    outp = Path(args.out)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    vp = Path(args.vectors_out)
    vp.write_text(json.dumps({"vectors": VECTORS}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"total": len(RESULTS), "summary": dict(summary),
                      "groups": out["groups"], "vectors": len(VECTORS),
                      "mismatch_ids": out["mismatch_ids"],
                      "early_out_return_notes": len(ret_notes)}, indent=1))


if __name__ == "__main__":
    main()
