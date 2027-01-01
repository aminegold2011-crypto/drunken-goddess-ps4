#!/usr/bin/env python3
"""agent-58 independent extra edge probe for reopened fix03 on owner head.

Runs unmodified original shipping-exe functions under Unicorn via agent-43's
Emu43 and compares against the candidate model (p07_scoring_model.py at
C:\\dgps4-a58\\work\\cand_fix03_a58 = origin/agent-37/fix03 @ 8a4bf131).
Adds cases beyond the 197-case differential: more _finite / uint8-difficulty
combinations, is_special low-byte extremes, COIN_ZERO paths and no-event
controls.
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import a58_probe197 as P  # noqa: E402  (CAND = work/cand_fix03_a58)

M = P.M
Emu43 = P.Emu43
s32 = P.s32
REAL_ROWS = P.REAL_ROWS

RESULTS = []


def add(group, name, exe, port, status=None, note="", inputs=None):
    if status is None:
        status = "MATCH" if exe == port else "MISMATCH"
    RESULTS.append({"group": group, "name": name, "inputs": inputs,
                    "exe_emulated": exe, "port_model": port,
                    "status": status, "note": note})


def main():
    e = Emu43()
    # ---------------------------------------------------------------- _finite
    def eff(diff, total, mult):
        rule = M.Rule({"modifiers": {"XPMultiplier": mult}}) if mult is not None else M.Rule()
        st = P.setup(e, rule, REAL_ROWS, total_xp=total)
        P.reset_logs(e)
        exe = s32(e.call(0x144E07F00, (st, diff)))
        port = M.effective_total_xp(total, diff, rule)
        return exe, port

    inf, nan = float("inf"), float("nan")
    eff_cases = [
        ("hard_pinf_total1", 1, 1, inf),
        ("hard_pinf_total2147483646", 1, 2147483646, inf),
        ("hard_pinf_total2147483647", 1, 2147483647, inf),
        ("hard_ninf_total37", 1, 37, -inf),
        ("hard_nan_total37", 1, 37, nan),
        ("hard_pinf_diff257_lowbyte1", 0x101, 37, inf),
        ("hard_pinf_diff0_normal", 0, 37, inf),
        ("hard_pinf_diff0x1000001_lowbyte1", 0x1000001, 37, inf),
        ("hard_f32max_total37", 1, 37, 3.4028234663852886e38),
        ("hard_f32max_total0", 1, 0, 3.4028234663852886e38),
        ("hard_tiny_total37", 1, 37, 1e-45),
        ("hard_neg1_total37_fallback1", 1, 37, -1.0),
        ("hard_neg_zero_total37", 1, 37, -0.0),
        ("hard_pos_zero_total37", 1, 37, 0.0),
        ("hard_one_total37", 1, 37, 1.0),
        ("hard_1p5_total0", 1, 0, 1.5),
        ("normal_total37_mult_inf", 0, 37, inf),
    ]
    for name, diff, total, mult in eff_cases:
        exe, port = eff(diff, total, mult)
        add("effective_total_xp_extra", name, exe, port,
            inputs={"difficulty": diff, "total_xp": total, "XPMultiplier": repr(mult)})

    # ------------------------------------------------------------- deck special
    def deck(raw_special):
        comps = [{"alcohol": 10}, {"alcohol": 20, "is_special": raw_special}]
        st = P.setup(e, M.Rule(), REAL_ROWS, mult_a=1.0, mult_b=1.0)
        arr = e.alloc(16)
        p1 = e.alloc(0x60)
        p2 = e.alloc(0x60)
        for p, alc in ((p1, 10), (p2, 20)):
            e.uc.mem_write(p, b"\x00" * 0x60)
            e.wi32(p + 0x4C, alc)
        # exe view: only the low byte at +0x48 exists in the struct
        e.uc.mem_write(p2 + 0x48, bytes([raw_special & 0xFF]))
        e.w64(arr, p1)
        e.w64(arr + 8, p2)
        e.w64(st + 0xC8, arr)
        e.wi32(st + 0xD0, 2)
        outs = 0x60092000
        e.uc.mem_write(outs, b"\x00" * 0x20)
        P.reset_logs(e)
        e.call(0x144DECDE0, (st, outs, outs + 4, outs + 8), stack_args=(outs + 12,),
               max_insn=3000000)
        exe = list(struct.unpack("<4i", bytes(e.uc.mem_read(outs, 16))))
        pres = M.calc_drink_deck_bonus(comps, 1.0, 1.0)
        port = [pres["sum_alcohol"], pres["special_count"], pres["same_alcohol_count"], pres["bonus"]]
        return exe, port, comps

    for raw in (0, 1, 255, 256, 257, 511, 512, 0x10000, 0x1000000, 65537, -1, -256, 0x1000001, 0x7FFFFFFF):
        exe, port, comps = deck(raw)
        add("calc_drink_deck_bonus_extra", f"special_raw_{raw}", exe, port,
            inputs={"components": comps})

    # -------------------------------------------------------------- COIN_ZERO
    def add_coin(coin, edx, gain, rule, flag=0):
        st = P.setup(e, rule, REAL_ROWS, coin=coin, flag=flag)
        P.reset_logs(e)
        ret_reg = s32(e.call(0x144E12820, (st, s32(edx), 1 if gain else 0)))
        ps = M.PlayerState(coin=coin, broadcast_flag=flag)
        ret = M._add_coin_helper(ps, edx, rule, bool(gain))
        early = (ps.coin == s32(coin))
        exe = {"coin": e.ri32(st + 0x238), "flag": e.uc.mem_read(st + 0x41A, 1)[0],
               "early_return": ret_reg if early else None}
        exe_sem = []
        for ev in e.seq:
            if ev[0] == "broadcast" and ev[1] == 0x40:
                exe_sem.append(("broadcast", "0x40", ev[2]))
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
        return exe, {"coin": ps.coin, "flag": ps.broadcast_flag, "sequence": port_sem,
                     "early_return": ret if early else None}, exe_sem

    coin_cases = [
        ("old1_to_0_neg1", 1, -1, True, None, 0),
        ("old250_to_0_exact0", 250, 0, True, None, 0),
        ("old10_to_0_negcap100", 10, 5, True, {"0xe4": -100}, 0),
        ("old10_to_0_cap20_neg50", 10, -50, True, {"0xe4": 20}, 0),
        ("old1_to_0_flag_already1", 1, -1, True, None, 1),
        ("old0_to_5_no_zero", 0, 5, True, None, 0),
        ("old5_to_10_no_zero", 5, 10, True, None, 0),
        ("old5_to_3_neg_below_zero", 5, -3, True, None, 0),
    ]
    for name, coin, edx, gain, ov, flag in coin_cases:
        rule = M.Rule(ov) if ov else M.Rule()
        exe, port, exe_sem = add_coin(coin, edx, gain, rule, flag)
        ok = (exe["coin"] == port["coin"] and exe["flag"] == port["flag"]
              and exe_sem == port["sequence"]
              and exe["early_return"] == port["early_return"])
        add("add_coin_helper_extra", name,
            {"coin": exe["coin"], "flag": exe["flag"], "sequence": exe_sem,
             "early_return": exe["early_return"]},
            port, status="MATCH" if ok else "MISMATCH",
            inputs={"old": coin, "edx": edx, "gain": gain, "rule": ov, "flag_in": flag})

    # set_coin wrapper extras
    def set_coin(old, val):
        st = P.setup(e, M.Rule(), REAL_ROWS, coin=old)
        P.reset_logs(e)
        e.call(0x144E12810, (st, s32(val)))
        exe = {"coin": e.ri32(st + 0x238), "flag": e.uc.mem_read(st + 0x41A, 1)[0]}
        exe_sem = []
        for ev in e.seq:
            if ev[0] == "broadcast" and ev[1] == 0x40:
                exe_sem.append(("broadcast", "0x40", ev[2]))
            elif ev[0] == "stat":
                exe_sem.append(("stat", ev[1], ev[2]))
            elif ev[0] == "broadcast" and ev[1] == 0xB0:
                exe_sem.append(("broadcast", "0xb0", 1))
        ps = M.PlayerState(coin=old)
        M.set_coin(ps, val, M.Rule())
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
        return exe, {"coin": ps.coin, "flag": ps.broadcast_flag, "sequence": port_sem}, exe_sem

    for name, old, val in [("set_1_to_0", 1, 0), ("set_200_to_neg3_clamp0", 200, -3),
                           ("set_0_to_0_no_zero", 0, 0), ("set_0_to_25", 0, 25)]:
        exe, port, exe_sem = set_coin(old, val)
        ok = (exe["coin"] == port["coin"] and exe["flag"] == port["flag"]
              and exe_sem == port["sequence"])
        add("set_coin_wrapper_extra", name,
            {"coin": exe["coin"], "flag": exe["flag"], "sequence": exe_sem},
            port, status="MATCH" if ok else "MISMATCH",
            inputs={"old": old, "val": val})

    from collections import Counter
    cnt = Counter(r["status"] for r in RESULTS)
    groups = {}
    for r in RESULTS:
        g = groups.setdefault(r["group"], Counter())
        g[r["status"]] += 1
    out = {
        "agent": "agent-58",
        "role": "fix03 helper independent re-verification",
        "candidate": "origin/agent-37/fix03 @ 8a4bf131 (work/cand_fix03_a58)",
        "model_sha256": P.hashlib.sha256((P.CAND / "tools/gameplay/p07_scoring_model.py").read_bytes()).hexdigest(),
        "summary": dict(cnt),
        "groups": {k: dict(v) for k, v in groups.items()},
        "results": RESULTS,
    }
    p = HERE / "a58_extra_probe_results.json"
    p.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("SUMMARY", dict(cnt), "total", len(RESULTS))
    for g, c in groups.items():
        print(" ", g, dict(c))
    for r in RESULTS:
        if r["status"] != "MATCH":
            print("MISMATCH", r["group"], r["name"], "\n exe:", r["exe_emulated"], "\n port:", r["port_model"])


if __name__ == "__main__":
    main()
