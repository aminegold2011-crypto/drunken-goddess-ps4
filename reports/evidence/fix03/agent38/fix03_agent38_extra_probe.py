#!/usr/bin/env python3
"""Agent-38 independent edge probe for reopened fix03.

Compares the original shipping-exe bodies (emulated with agent-43's Emu43, which
hooks the real CRT _finite via IAT 0x1468f2910) against whatever candidate
worktree is passed as argv[1] (default local fix03_owner worktree).

Focus: the par03 correction surfaces not covered (or thinly covered) by the
197-case adapted probe:
  * +inf / -inf / NaN / -0.0 multipliers across totals, difficulties and
    effective_total_xp / get_difficulty_preview,
  * is_special raw integers around the byte boundary (0/1/255/256/257/511/512/
    65536/2^31-1/negatives) in CalcDrinkDeckBonus,
  * COIN_ZERO AddSaveStat payload == 1 through AddCoinHelper / SetCoin wrapper.

Writes derived values only (no exe bytes); exits 0 iff 0 mismatches.
"""
from __future__ import annotations

import hashlib
import json
import math
import struct
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
CAND = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else WORK / "fix03_owner"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(CAND / "tools" / "gameplay"))
import p07_scoring_model as M  # noqa: E402
from par03_emu43 import Emu43, EXE_PATH  # noqa: E402

STATE = 0x60080000
ROWS_BASE = 0x6000B000
INF = float("inf")
NAN = float("nan")
FLT_MAX = struct.unpack("<f", struct.pack("<I", 0x7F7FFFFF))[0]

rows_doc = json.loads(
    (CAND / "analysis" / "gameplay" / "extracted" / "data" / "tables" / "DT_PlayerLevelStatus.json")
    .read_text(encoding="utf-8"))
REAL_ROWS = [rows_doc["rows"][str(i)] for i in range(1, rows_doc["rowCount"] + 1)]

RESULTS = []


def s32(v):
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v & 0x80000000 else v


def add(group, name, exe, port, inputs=None):
    status = "MATCH" if exe == port else "MISMATCH"
    RESULTS.append({"group": group, "name": name, "inputs": inputs,
                    "exe": exe, "port": port, "status": status})


def write_rule(e, addr, rule):
    e.uc.mem_write(addr, b"\x00" * 0x300)
    if rule is not None:
        for off, v in rule.values.items():
            if isinstance(v, float):
                e.wf32(addr + off, v)
            else:
                e.wi32(addr + off, int(v))
        return addr
    return 0


def setup(e, rule, *, total_xp=0, level=1, coin=0, difficulty=0, flag=0, mult_a=1.0, mult_b=1.0):
    st = e.reset_state(STATE)
    e.w32(st + 0x2D0, write_rule(e, 0x600A0000, rule))
    e.w32(st + 0x2D8, ROWS_BASE)
    e.wi32(st + 0x250, total_xp)
    e.wi32(st + 0x24C, level)
    e.wi32(st + 0x238, coin)
    e.uc.mem_write(st + 0x254, bytes([int(difficulty) & 0xFF]))
    e.uc.mem_write(st + 0x41A, bytes([int(flag) & 0xFF]))
    e.wf32(st + 0x398, mult_a)
    e.wf32(st + 0x3A0, mult_b)
    return st


def reset_logs(e):
    e.broadcasts.clear()
    e.stat_events.clear()
    e.seq.clear()
    e.param_diff_calls.clear()
    e.getrow_calls.clear()
    e.cached_calls.clear()


def probe_effective(e):
    cases = [
        ("hard_posinf_total37", 1, 37, INF),
        ("hard_posinf_total0", 1, 0, INF),
        ("hard_posinf_totalneg5", 1, -5, INF),
        ("hard_posinf_total_intmax", 1, 2147483647, INF),
        ("hard_neginf_total37", 1, 37, -INF),
        ("hard_neginf_total0", 1, 0, -INF),
        ("hard_neginf_totalneg5", 1, -5, -INF),
        ("hard_nan_total37", 1, 37, NAN),
        ("hard_nan_total0", 1, 0, NAN),
        ("hard_nan_totalneg5", 1, -5, NAN),
        ("hard_negzero_total37", 1, 37, -0.0),
        ("hard_negzero_total0", 1, 0, -0.0),
        ("hard_poszero_total37", 1, 37, 0.0),
        ("hard_neg2_total37", 1, 37, -2.0),
        ("hard_fltmax_total100", 1, 100, FLT_MAX),
        ("hard_1e30_total100", 1, 100, 1e30),
        ("normal_posinf_total37", 0, 37, INF),
        ("diff2_posinf_total37", 2, 37, INF),
        ("diff0x101_posinf_total37", 0x101, 37, INF),
        ("diff0xffffff01_posinf_total37", -255, 37, INF),
        ("diff0x100_posinf_total37", 0x100, 37, INF),
        ("hard_1_5_total_intmax", 1, 2147483647, 1.5),
    ]
    for name, diff, total, mult in cases:
        rule = M.Rule({"modifiers": {"XPMultiplier": mult}})
        st = setup(e, rule, total_xp=total)
        reset_logs(e)
        exe = s32(e.call(0x144E07F00, (st, diff)))
        port = M.effective_total_xp(total, diff, rule)
        add("effective_total_xp", name, exe, port,
            {"difficulty": diff, "total_xp": total, "mult": repr(mult)})
    # rule == null hard should use default 1.0
    for name, diff, total in [("rule_null_hard_37", 1, 37), ("rule_null_normal_37", 0, 37)]:
        st = setup(e, None, total_xp=total)
        reset_logs(e)
        exe = s32(e.call(0x144E07F00, (st, diff)))
        port = M.effective_total_xp(total, diff, None)
        add("effective_total_xp", name, exe, port,
            {"difficulty": diff, "total_xp": total, "rule": None})


def probe_preview(e):
    e.set_rows(REAL_ROWS, base=ROWS_BASE)
    cases = [
        ("posinf_total37", 1, 37, 1, 50, INF),
        ("posinf_total0", 1, 0, 1, 50, INF),
        ("neginf_total37", 1, 37, 1, 50, -INF),
        ("nan_total37", 1, 37, 1, 50, NAN),
        ("negzero_total37", 1, 37, 1, 50, -0.0),
        ("posinf_normal_ignored", 0, 37, 1, 50, INF),
    ]
    for name, diff, total, level, coin, mult in cases:
        rule = M.Rule({"modifiers": {"XPMultiplier": mult}})
        st = setup(e, rule, total_xp=total, level=level, coin=coin)
        out = 0x60092000
        e.uc.mem_write(out, b"\x00" * 0x40)
        reset_logs(e)
        e.call(0x144E0ABB0, (st, out, diff))
        exe = list(struct.unpack("<12i", bytes(e.uc.mem_read(out, 48))))
        ps = M.PlayerState(total_xp=total, level=level, coin=coin)
        port = M.get_difficulty_preview(ps, diff, REAL_ROWS, rule)
        add("get_difficulty_preview", name, exe, port,
            {"difficulty": diff, "total_xp": total, "mult": repr(mult)})


def probe_deck(e):
    def deck(comps, a=1.0, b=1.0):
        st = setup(e, M.Rule(), mult_a=a, mult_b=b)
        n = len(comps)
        arr = e.alloc(max(8, 8 * n))
        for i, c in enumerate(comps):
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

    for val in (0, 1, 2, 3, 127, 128, 255, 256, 257, 258, 511, 512, 513,
                65535, 65536, 65537, 16777216, 2147483647, -1, -2, -255, -256, -257):
        comps = [{"alcohol": 10}, {"alcohol": 20, "is_special": val}]
        exe, port = deck(comps)
        add("calc_drink_deck_bonus", f"is_special_{val}", exe, port,
            {"is_special": val})
    combos = [
        ("two_256", [{"alcohol": 10, "is_special": 256}, {"alcohol": 20, "is_special": 256}]),
        ("256_and_1_same_alc", [{"alcohol": 10, "is_special": 256}, {"alcohol": 10, "is_special": 1}]),
        ("257_and_0", [{"alcohol": 10, "is_special": 257}, {"alcohol": 20, "is_special": 0}]),
        ("512_and_511", [{"alcohol": 10, "is_special": 512}, {"alcohol": 20, "is_special": 511}]),
    ]
    for name, comps in combos:
        exe, port = deck(comps)
        add("calc_drink_deck_bonus", name, exe, port, {"components": comps})


def probe_coins(e):
    def add_coin(old, edx, gain, ov=None, flag=0):
        rule = M.Rule(ov) if ov else M.Rule()
        st = setup(e, rule, coin=old, flag=flag)
        reset_logs(e)
        e.call(0x144E12820, (st, s32(edx), 1 if gain else 0))
        ps = M.PlayerState(coin=old, broadcast_flag=flag)
        M._add_coin_helper(ps, edx, rule, bool(gain))
        exe_sem = []
        for ev in e.seq:
            if ev[0] == "broadcast" and ev[1] == 0x40:
                exe_sem.append(("broadcast", "0x40", list(ev[2])))
            elif ev[0] == "stat":
                exe_sem.append(("stat", ev[1], ev[2]))
            elif ev[0] == "broadcast" and ev[1] == 0xB0:
                exe_sem.append(("broadcast", "0xb0", 1))
        port_sem = []
        for pev in ps.events:
            if pev[0] == "coin_changed_0x40":
                port_sem.append(("broadcast", "0x40", list(pev[1])))
            elif pev[0] == "COIN_ZERO":
                port_sem.append(("stat", "COIN_ZERO", pev[1]["value"]))
            elif pev[0] == "COIN_EARNED":
                port_sem.append(("stat", "COIN_EARNED", pev[1]["amount"]))
            elif pev[0] == "one_shot_flag_broadcast":
                port_sem.append(("broadcast", "0xb0", 1))
        return ({"coin": e.ri32(st + 0x238), "flag": e.uc.mem_read(st + 0x41A, 1)[0],
                 "seq": exe_sem},
                {"coin": ps.coin, "flag": ps.broadcast_flag, "seq": port_sem})

    for name, old, edx, gain, ov, flag in [
        ("old100_to_0_gain", 100, 0, True, None, 0),
        ("old100_to_0_nogain", 100, 0, False, None, 0),
        ("old50_to_0", 50, 0, True, None, 0),
        ("old1_to_0", 1, 0, True, None, 0),
        ("old100_neg10_to_0", 100, -10, True, None, 0),
        ("old50_neg_cap_to_0", 50, 5, True, {"0xe4": -100}, 0),
        ("old100_to_5_no_zero", 100, 5, True, None, 0),
    ]:
        exe, port = add_coin(old, edx, gain, ov, flag)
        add("add_coin_helper", name, exe, port,
            {"old": old, "edx": edx, "gain": gain, "rule": ov})

    for name, old, val, ov in [
        ("set_0_from_300", 300, 0, None),
        ("set_neg5_from_50", 50, -5, None),
        ("set_0_cap_override", 300, 0, {"0xe4": 100}),
    ]:
        rule = M.Rule(ov) if ov else M.Rule()
        st = setup(e, rule, coin=old)
        reset_logs(e)
        e.call(0x144E12810, (st, s32(val)))
        ps = M.PlayerState(coin=old)
        M.set_coin(ps, val, rule)
        exe_sem = []
        for ev in e.seq:
            if ev[0] == "broadcast" and ev[1] == 0x40:
                exe_sem.append(("broadcast", "0x40", list(ev[2])))
            elif ev[0] == "stat":
                exe_sem.append(("stat", ev[1], ev[2]))
            elif ev[0] == "broadcast" and ev[1] == 0xB0:
                exe_sem.append(("broadcast", "0xb0", 1))
        port_sem = []
        for pev in ps.events:
            if pev[0] == "coin_changed_0x40":
                port_sem.append(("broadcast", "0x40", list(pev[1])))
            elif pev[0] == "COIN_ZERO":
                port_sem.append(("stat", "COIN_ZERO", pev[1]["value"]))
            elif pev[0] == "COIN_EARNED":
                port_sem.append(("stat", "COIN_EARNED", pev[1]["amount"]))
            elif pev[0] == "one_shot_flag_broadcast":
                port_sem.append(("broadcast", "0xb0", 1))
        add("set_coin_wrapper", name,
            {"coin": e.ri32(st + 0x238), "flag": e.uc.mem_read(st + 0x41A, 1)[0], "seq": exe_sem},
            {"coin": ps.coin, "flag": ps.broadcast_flag, "seq": port_sem},
            {"old": old, "value": val, "rule": ov})


def main():
    e = Emu43()
    probe_effective(e)
    probe_preview(e)
    probe_deck(e)
    probe_coins(e)
    cnt = Counter(r["status"] for r in RESULTS)
    groups = {}
    for r in RESULTS:
        groups.setdefault(r["group"], Counter())[r["status"]] += 1
    out = {
        "agent": "agent-38",
        "purpose": "independent edge probe for reopened fix03 (par03 corrections)",
        "candidate": str(CAND),
        "exe_sha256": hashlib.sha256(EXE_PATH.read_bytes()).hexdigest(),
        "summary": dict(cnt),
        "total": len(RESULTS),
        "groups": {k: dict(v) for k, v in groups.items()},
        "results": RESULTS,
    }
    out_path = WORK / "a38probe" / f"fix03_agent38_extra_probe_{CAND.name}.json"
    out_path.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("SUMMARY", dict(cnt), "total", len(RESULTS))
    for g, c in groups.items():
        print(" ", g, dict(c))
    for r in RESULTS:
        if r["status"] != "MATCH":
            print("MISMATCH |", r["group"], "|", r["name"])
            print("   exe :", str(r["exe"])[:240])
            print("   port:", str(r["port"])[:240])
            print("   in  :", r["inputs"])
    return 0 if cnt.get("MISMATCH", 0) == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
