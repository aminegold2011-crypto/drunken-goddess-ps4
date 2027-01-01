#!/usr/bin/env python3
"""agent-58 residual check: add_coin_helper early-out return register when
old coin == 0 and target < 0 (state/events expected identical per agent-38)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import a58_probe197 as P  # noqa: E402

M = P.M
e = P.Emu43()
out = []
for edx, gain in ((-5, True), (-1, True), (-5, False), (0, True)):
    st = P.setup(e, M.Rule(), P.REAL_ROWS, coin=0)
    P.reset_logs(e)
    ret_reg = P.s32(e.call(0x144E12820, (st, P.s32(edx), 1 if gain else 0)))
    exe_coin = e.ri32(st + 0x238)
    exe_flag = e.uc.mem_read(st + 0x41A, 1)[0]
    exe_sem = []
    for ev in e.seq:
        if ev[0] == "broadcast" and ev[1] == 0x40:
            exe_sem.append(("broadcast", "0x40", ev[2]))
        elif ev[0] == "stat":
            exe_sem.append(("stat", ev[1], ev[2]))
        elif ev[0] == "broadcast" and ev[1] == 0xB0:
            exe_sem.append(("broadcast", "0xb0", 1))
    ps = M.PlayerState(coin=0, broadcast_flag=0)
    ret = M._add_coin_helper(ps, edx, M.Rule(), bool(gain))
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
    out.append({
        "edx": edx, "gain": gain,
        "exe": {"ret_rax": ret_reg, "coin": exe_coin, "flag": exe_flag, "sequence": exe_sem},
        "port": {"ret_rax": ret, "coin": ps.coin, "flag": ps.broadcast_flag, "sequence": port_sem},
        "state_events_equal": (exe_coin == ps.coin and exe_flag == ps.broadcast_flag and exe_sem == port_sem),
        "ret_equal": (ret_reg == ret),
    })
p = HERE / "a58_residual_earlyout_results.json"
p.write_text(json.dumps({"agent": "agent-58", "candidate": "8a4bf131", "results": out}, indent=1), encoding="utf-8")
for r in out:
    print(json.dumps(r, sort_keys=True))
