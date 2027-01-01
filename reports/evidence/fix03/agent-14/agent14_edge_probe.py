#!/usr/bin/env python3
"""Agent-14 independent edge probe on top of par03_emu43 / adapted probe helpers.

Directly executes the unmodified shipping-exe scoring functions in Unicorn and
compares against p07_scoring_model.py from the clean worktree at 8a4bf131.
Adds edge cases beyond the 197-case adapted differential (finite extremes,
difficulty byte aliases, is_special raw low-byte aliases, coin-zero payload
paths) to make sure the fix generalises rather than fitting the 197 vectors.
"""
from __future__ import annotations

import json
import os
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ.setdefault("DG_CAND", r"C:\dgps4-a14\work\fix03-8a4bf131")
import agent14_adapted_probe_env as P  # noqa: E402

M = P.M
s32 = P.s32
e = P.Emu43()
e.set_rows(P.REAL_ROWS)
RESULTS = []


def record(group, name, exe, port, inputs):
    status = "MATCH" if exe == port else "MISMATCH"
    RESULTS.append({"group": group, "name": name, "inputs": inputs,
                    "exe_emulated": exe, "port_model": port, "status": status})


# ---- 0. verify the harness calls the real _finite through the IAT ----------
e._map_page(0x144E07F57)
e._map_page(0x1468F2910)
raw_call = bytes(e.uc.mem_read(0x144E07F57, 6))
iat_val = e.r64(0x1468F2910)
pre = {
    "call_site_bytes": raw_call.hex(),
    "iat_1468F2910_in_emu": hex(iat_val),
    "finite_stub": hex(0x51000100),
    "iat_points_to_stub": iat_val == 0x51000100,
    "call_site_unmodified": raw_call == bytes.fromhex("ff15b3a9ae01"),
}

# ---- 1. effective_total_xp edge cases --------------------------------------
inf, nan = float("inf"), float("-inf")
nan = float("nan")
xp_cases = [
    ("hard_posinf_total100", 1, 100, inf),
    ("hard_posinf_total_intmin", 1, -2147483648, inf),
    ("hard_posinf_total_intmax", 1, 2147483647, inf),
    ("hard_neginf_total37", 1, 37, -inf),
    ("hard_nan_total37", 1, 37, nan),
    ("hard_negzero_total37", 1, 37, -0.0),
    ("hard_negzero_total0", 1, 0, -0.0),
    ("hard_negzero_total100", 1, 100, -0.0),
    ("hard_neg_tiny_total37", 1, 37, -1.0e-30),
    ("hard_maxf32_total1", 1, 1, 3.402823466e38),
    ("hard_maxf32_total100", 1, 100, 3.402823466e38),
    ("hard_tiny_denorm_total100", 1, 100, 1.401298464e-45),
    ("hard_0.5_total37_floor18", 1, 37, 0.5),
    ("hard_2.5_total37_floor92", 1, 37, 2.5),
    ("hard_1.5_total100", 1, 100, 1.5),
    ("normal_posinf_ignored", 0, 37, inf),
    ("diff_0x100_normal_posinf", 0x100, 37, inf),
    ("diff_0x200_normal_mult1.5", 0x200, 37, 1.5),
    ("diff_0x300_lowbyte0_normal", 0x300, 37, 1.5),
    ("diff_0x1FF_hard_1.5", 0x1FF, 37, 1.5),
    ("diff_neg255_hard_posinf", -255, 37, inf),
    ("diff_neg255_hard_1.5", -255, 37, 1.5),
    ("diff_neg1_lowbyte255_normal", -1, 37, 1.5),
    ("null_rule_hard_default1", 1, 37, "NULL"),
]
for name, diff, total, mult in xp_cases:
    rule = None if mult == "NULL" else M.Rule({"modifiers": {"XPMultiplier": mult}})
    st = P.setup(e, rule, P.REAL_ROWS, total_xp=total)
    P.reset_logs(e)
    exe = s32(e.call(0x144E07F00, (st, diff)))
    port = M.effective_total_xp(total, diff, rule)
    record("effective_total_xp_edge", name, exe, port,
           {"difficulty": diff, "total_xp": total, "mult": str(mult)})

# ---- 2. calc_drink_deck_bonus raw is_special low-byte aliases --------------
def deck_case(name, comps, a=1.0, b=1.0):
    st = P.setup(e, M.Rule(), P.REAL_ROWS, mult_a=a, mult_b=b)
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
    P.reset_logs(e)
    e.call(0x144DECDE0, (st, outs, outs + 4, outs + 8), stack_args=(outs + 12,),
           max_insn=3000000)
    exe = list(struct.unpack("<4i", bytes(e.uc.mem_read(outs, 16))))
    pres = M.calc_drink_deck_bonus(comps, a, b)
    port = [pres["sum_alcohol"], pres["special_count"],
            pres["same_alcohol_count"], pres["bonus"]]
    record("calc_drink_deck_bonus_edge", name, exe, port, {"components": comps})


for raw in [0, 1, 2, 255, 256, 257, 511, 512, 65535, 65536, 65537, -1, -255, -256,
            -257, 0x7FFFFFFF]:
    deck_case(f"single_raw_{raw}",
              [{"alcohol": 10}, {"alcohol": 20, "is_special": raw}])
deck_case("mixed_raw_256_257_1",
          [{"alcohol": 10, "is_special": 256},
           {"alcohol": 20, "is_special": 257},
           {"alcohol": 20, "is_special": 1}])
deck_case("same_alcohol_pair_special_512",
          [{"alcohol": 15, "is_special": 512}, {"alcohol": 15, "is_special": 257}])
deck_case("pair_mult_1.5_2.0_raw_257",
          [{"alcohol": 10, "is_special": 257}, {"alcohol": 10}], 1.5, 2.0)

# ---- 3. COIN_ZERO payload value across helper / wrapper paths -------------
def coin_helper_case(name, coin, edx, gain, flag, ov=None):
    rule = None if ov == "NULL" else (M.Rule(ov) if ov else M.Rule())
    st = P.setup(e, rule, P.REAL_ROWS, coin=coin, flag=flag)
    P.reset_logs(e)
    P.s32(e.call(0x144E12820, (st, s32(edx), 1 if gain else 0)))
    ps = M.PlayerState(coin=coin, broadcast_flag=flag)
    M._add_coin_helper(ps, edx, rule, bool(gain))
    exe_sem = []
    for ev in e.seq:
        if ev[0] == "broadcast":
            off, dw, b0 = ev[1], ev[2], ev[3]
            if off == 0x40:
                exe_sem.append(("broadcast", "0x40", dw))
            elif off == 0xB0:
                exe_sem.append(("broadcast", "0xb0", b0))
        else:
            exe_sem.append(("stat", ev[1], ev[2]))
    port_sem = []
    for pev in ps.events:
        if pev[0] == "coin_changed_0x40":
            port_sem.append(("broadcast", "0x40", list(pev[1])))
        elif pev[0] == "one_shot_flag_broadcast":
            port_sem.append(("broadcast", "0xb0", 1))
        elif pev[0] == "COIN_ZERO":
            port_sem.append(("stat", "COIN_ZERO", pev[1]["value"]))
        elif pev[0] == "COIN_EARNED":
            port_sem.append(("stat", "COIN_EARNED", pev[1]["amount"]))
    exe = {"coin": e.ri32(st + 0x238), "flag": e.uc.mem_read(st + 0x41A, 1)[0],
           "sequence": exe_sem}
    port = {"coin": ps.coin, "flag": ps.broadcast_flag, "sequence": port_sem}
    record("add_coin_helper_edge", name, exe, port,
           {"coin": coin, "edx": edx, "gain": gain, "flag": flag, "rule": ov})


coin_helper_case("coin5_minus5_gain_flag0", 5, -5, True, 0)
coin_helper_case("coin10_minus10_nogain_flag1", 10, -10, False, 1)
coin_helper_case("coin1_minus1_gain_flag0", 1, -1, True, 0)
coin_helper_case("coin0_zero_flag0_early", 0, 0, True, 0)
coin_helper_case("coin0_add5_gain_flag0", 0, 5, True, 0)
coin_helper_case("coin100_minus50_flag0", 100, -50, True, 0)
coin_helper_case("coin100_minus150_clamp0_gain", 100, -150, True, 0)
coin_helper_case("coin100_minus150_clamp0_flag1", 100, -150, False, 1)
coin_helper_case("coin100_add50_gain_flag0", 100, 50, True, 0)
coin_helper_case("coin100_add50_nogain_flag0", 100, 50, False, 0)
coin_helper_case("coin100_add50_gain_flag1", 100, 50, True, 1)
coin_helper_case("coin300_minus300_nullrule", 300, -300, True, 0, "NULL")


def set_coin_case(name, old, val, ov=None):
    rule = None if ov == "NULL" else (M.Rule(ov) if ov else M.Rule())
    st = P.setup(e, rule, P.REAL_ROWS, coin=old)
    P.reset_logs(e)
    e.call(0x144E12810, (st, s32(val)))
    exe_sem = []
    for ev in e.seq:
        if ev[0] == "broadcast" and ev[1] == 0x40:
            exe_sem.append(("broadcast", "0x40", ev[2]))
        elif ev[0] == "stat":
            exe_sem.append(("stat", ev[1], ev[2]))
        elif ev[0] == "broadcast" and ev[1] == 0xB0:
            exe_sem.append(("broadcast", "0xb0", 1))
    ps = M.PlayerState(coin=old)
    M.set_coin(ps, val, rule)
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
    exe = {"coin": e.ri32(st + 0x238), "flag": e.uc.mem_read(st + 0x41A, 1)[0],
           "sequence": exe_sem}
    port = {"coin": ps.coin, "flag": ps.broadcast_flag, "sequence": port_sem}
    record("set_coin_wrapper_edge", name, exe, port,
           {"old": old, "val": val, "rule": ov})


set_coin_case("set_300_to_0", 300, 0)
set_coin_case("set_50_to_neg5", 50, -5)
set_coin_case("set_50_to_25", 50, 25)
set_coin_case("set_0_to_0", 0, 0)
set_coin_case("set_0_to_neg1", 0, -1)
set_coin_case("set_10_to_100", 10, 100)
set_coin_case("set_1_to_0_nullrule", 1, 0, "NULL")

summary = {"total": len(RESULTS),
           "match": sum(r["status"] == "MATCH" for r in RESULTS),
           "mismatch": sum(r["status"] != "MATCH" for r in RESULTS)}
out = {"agent": "agent-14", "pre": pre, "candidate": os.environ["DG_CAND"],
       "model_sha256": P.hashlib.sha256((P.CAND / "tools/gameplay/p07_scoring_model.py").read_bytes()).hexdigest(),
       "summary": summary, "results": RESULTS}
print(json.dumps({"pre": pre, "summary": summary}, indent=1))
for r in RESULTS:
    if r["status"] != "MATCH":
        print("MISMATCH", r["group"], r["name"])
        print("  exe :", json.dumps(r["exe_emulated"])[:300])
        print("  port:", json.dumps(r["port_model"])[:300])
Path(os.environ.get("DG_OUT", str(HERE / "agent14_edge_probe_results.json"))).write_text(
    json.dumps(out, indent=1), encoding="utf-8")
