#!/usr/bin/env python3
"""fix03 supplementary exe-emulation cases for M5 (COIN_ZERO payload) and
M6 (is_special low byte), reusing agent-43's par03_emu43 Unicorn emulator and
the adapted fix03 probe helpers.  Prints a JSON result to stdout.
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import par03_probe43_fix03b as P  # noqa: E402

M = P.M
s32 = P.s32
e = P.Emu43()
RESULTS = []


def deck_case(name, comps, a=1.0, b=1.0):
    st = P.setup(e, M.Rule(), P.REAL_ROWS, mult_a=a, mult_b=b)
    n = len(comps)
    arr = e.alloc(max(8, 8 * n))
    for i, c in enumerate(comps):
        p = e.alloc(0x60)
        e.uc.mem_write(p, b"\x00" * 0x60)
        e.wi32(p + 0x4C, s32(int(c["alcohol"])))
        # real exe reads byte[comp+0x48]; store the low byte like the exe view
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
    port = [pres["sum_alcohol"], pres["special_count"], pres["same_alcohol_count"], pres["bonus"]]
    RESULTS.append({"group": "calc_drink_deck_bonus_extra", "name": name,
                    "inputs": {"components": comps},
                    "exe_emulated": exe, "port_model": port,
                    "status": "MATCH" if exe == port else "MISMATCH"})


def coin_case(name, coin, edx, gain, ov, flag):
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
    RESULTS.append({"group": "add_coin_helper_extra", "name": name,
                    "inputs": {"coin": coin, "edx": edx, "gain": gain,
                               "flag": flag, "rule": ov},
                    "exe_emulated": exe, "port_model": port,
                    "status": "MATCH" if (exe == port) else "MISMATCH"})


def main():
    deck_case("special_raw_257_byte1",
              [{"alcohol": 10}, {"alcohol": 20, "is_special": 257}])
    deck_case("special_raw_512_byte0",
              [{"alcohol": 10}, {"alcohol": 20, "is_special": 512}])
    deck_case("special_raw_neg1_byte255",
              [{"alcohol": 10}, {"alcohol": 20, "is_special": -1}])
    deck_case("special_raw_65537_byte1",
              [{"alcohol": 10}, {"alcohol": 20, "is_special": 65537}])
    # M5: COIN_ZERO payload when broadcast flag already set (no one-shot)
    coin_case("flag1_old50_to_0_coin_zero_payload", 50, 0, True, None, 1)
    # M5: helper path with gain=False still emits COIN_ZERO value 1
    coin_case("helper_old100_to_0_gain_false_coin_zero", 100, 0, False, None, 0)
    out = {"results": RESULTS,
           "summary": {"total": len(RESULTS),
                       "match": sum(r["status"] == "MATCH" for r in RESULTS),
                       "mismatch": sum(r["status"] != "MATCH" for r in RESULTS)}}
    print(json.dumps(out, indent=1))
    for r in RESULTS:
        if r["status"] != "MATCH":
            print("MISMATCH", r["name"], r["exe_emulated"], r["port_model"], file=sys.stderr)


if __name__ == "__main__":
    main()
