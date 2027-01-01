#!/usr/bin/env python3
"""Agent-54 independent adversarial edge probe (fix03 reopened).

Runs additional exe-emulation vs port-model cases beyond the archived
agent-43 adapted 197-case probe (a54_probe43.py, which is the owner-archived
probe with only CAND/OUT path hooks):

  * effective_total_xp: +inf/-inf/NaN/sNaN/-0.0/subnormal/f32max multipliers,
    f32 rounding boundary, floor/clamp boundaries, many uint8 difficulty values
    (incl. negative and >32-bit signed boundaries);
  * get_difficulty_preview & add_battle_xp with NaN/-inf/-0.0/0.5/tiny-negative
    multipliers and clamp boundaries;
  * calc_drink_deck_bonus: raw is_special values 0..0x7fffffff, negative values
    and >2^32 style values, plus mixed multi-component combos (M6 low byte);
  * add_coin_helper / set_coin: COIN_ZERO payload=1 across old/new/gain/flag/cap
    combinations (M5).

Requires A54_CAND pointing at the candidate worktree (or default wt_owner) and
the original exe in the standard cache path. Writes JSON to A54_OUT.
"""
from __future__ import annotations

import hashlib
import json
import os
import struct
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "probe"))
import a54_probe43 as P  # noqa: E402

M = P.M
s32 = P.s32
e = P.Emu43()
e.set_rows(P.REAL_ROWS)
RESULTS = []


def add(group, name, exe, port, inputs=None, status=None, note=""):
    if status is None:
        status = "MATCH" if exe == port else "MISMATCH"
    RESULTS.append({"group": group, "name": name, "inputs": inputs,
                    "exe_emulated": exe, "port_model": port,
                    "status": status, "note": note})


def probe_effective():
    def run(diff, total, ov):
        rule = M.Rule(ov)
        st = P.setup(e, rule, P.REAL_ROWS, total_xp=total)
        P.reset_logs(e)
        exe = s32(e.call(0x144E07F00, (st, s32(diff))))
        port = M.effective_total_xp(total, diff, rule)
        add("effective_total_xp", f"d{diff}_t{total}_m{ov}", exe, port,
            inputs={"difficulty": diff, "total_xp": total, "rule": ov})

    inf, nan = float("inf"), float("nan")
    snan = struct.unpack("<f", bytes.fromhex("0100807f"))[0]
    cases = [
        ("inf_37", 1, 37, inf), ("inf_0", 1, 0, inf), ("inf_neg5", 1, -5, inf),
        ("neginf_37", 1, 37, -inf), ("nan_37", 1, 37, nan),
        ("negnan_37", 1, 37, -nan), ("snan_37", 1, 37, snan),
        ("negzero_37", 1, 37, -0.0), ("subnormal_37", 1, 37, 1e-45),
        ("f32max_100", 1, 100, 3.4028234663852886e38),
        ("tinyneg_37", 1, 37, -1e-30),
        ("mult_1.0000001_37", 1, 37, 1.0000001),
        ("mult_0.5_1", 1, 1, 0.5), ("mult_0.5_3", 1, 3, 0.5),
        ("mult_2_intmax", 1, 2147483647, 2.0),
        ("mult_1.5_1431655765", 1, 1431655765, 1.5),
        ("mult_1.5_1431655766", 1, 1431655766, 1.5),
        ("mult_0_37", 1, 37, 0.0), ("mult_1.9999999_37", 1, 37, 1.9999999),
        ("diff_256", 256, 37, 1.5), ("diff_257", 257, 37, 1.5),
        ("diff_511", 511, 37, 1.5), ("diff_513", 513, 37, 1.5),
        ("diff_neg255", -255, 37, 1.5), ("diff_neg256", -256, 37, 1.5),
        ("diff_intmax", 2147483647, 37, 1.5),
        ("diff_intmin", -2147483648, 37, 1.5),
    ]
    for name, diff, total, mult in cases:
        run(diff, total, {"modifiers": {"XPMultiplier": mult}})
        RESULTS[-1]["name"] = "a54_" + name


def probe_preview():
    def preview(diff, total, level, coin, ov):
        rule = M.Rule(ov)
        e.set_rows(P.REAL_ROWS)
        st = P.setup(e, rule, P.REAL_ROWS, total_xp=total, level=level, coin=coin)
        out = 0x60092000
        e.uc.mem_write(out, b"\x00" * 0x40)
        P.reset_logs(e)
        e.call(0x144E0ABB0, (st, out, s32(diff)))
        exe = list(struct.unpack("<12i", bytes(e.uc.mem_read(out, 48))))
        ps = M.PlayerState(total_xp=total, level=level, coin=coin)
        port = M.get_difficulty_preview(ps, diff, P.REAL_ROWS, rule)
        return exe, port

    inf, nan = float("inf"), float("nan")
    for name, diff, total, mult in [
        ("neg_inf_mult", 1, 37, -inf), ("nan_mult", 1, 37, nan),
        ("neginf_mult", 1, 37, -inf), ("negzero_mult", 1, 37, -0.0),
        ("zero_mult", 1, 37, 0.0), ("subnormal_mult", 1, 37, 1e-45),
        ("tinyneg_mult", 1, 37, -1e-30), ("half_mult", 1, 37, 0.5),
        ("inf_mult_total0", 1, 0, inf), ("inf_mult_diff0x1ff", 0x1FF, 37, inf),
        ("inf_mult_diff0x201", 0x201, 37, inf), ("two_mult", 1, 37, 2.0),
    ]:
        ov = {"modifiers": {"XPMultiplier": mult}}
        exe, port = preview(diff, 37 if "total0" not in name else 0, 1, 50, ov)
        add("get_difficulty_preview_a54", "a54_" + name, exe, port,
            inputs={"difficulty": diff, "total_xp": 0 if "total0" in name else 37,
                    "rule": {"XPMultiplier": str(mult)}})


def probe_add_battle_xp():
    def run(name, amount=10, total=37, saved_diff=1, mult=None, f1ec=1):
        ov = {"modifiers": {"XPMultiplier": mult}} if mult is not None else None
        rule = M.Rule(ov) if ov else M.Rule()
        st = P.setup(e, rule, P.REAL_ROWS, level=1, total_xp=total, lp=0,
                     max_lp=0, alcohol_max=15, coin=300, current_game_level=1,
                     saved_diff=saved_diff, run_alcohol_consumed=0, flag=0,
                     f1ec=f1ec, f1e8=0, f240=0)
        out = P.OUT
        e.uc.mem_write(out, b"\x00" * 0x20)
        P.reset_logs(e)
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
            "broadcast_seq": P.exe_codes(e),
        }
        ps = M.PlayerState(total_xp=total, level=1, coin=300, lp=0, max_lp=0,
                           alcohol_max=15, trick_count=0, hand_limit=0,
                           soul_capacity=0, soul_variety=0, difficulty=saved_diff,
                           current_game_level=1, run_alcohol_consumed=0,
                           broadcast_flag=0, cached_alcohol_flag=f1ec,
                           cached_alcohol=0, alcohol_max_base=0)
        pres = M.add_battle_xp(ps, amount, P.REAL_ROWS, rule)
        pcodes = P.port_event_codes(ps)
        port_core = [c for c in pcodes if c != "(port:synthetic_alc_event)"]
        port = {
            "total_xp": ps.total_xp, "level": ps.level, "lp": ps.lp,
            "max_lp": ps.max_lp, "alcohol_max": ps.alcohol_max,
            "trick_count": ps.trick_count, "hand_limit": ps.hand_limit,
            "soul_capacity": ps.soul_capacity, "soul_variety": ps.soul_variety,
            "run_alcohol_consumed": ps.run_alcohol_consumed,
            "broadcast_flag": ps.broadcast_flag, "cached_1e8": ps.cached_alcohol,
            "effective_xp": pres.get("effective_xp"),
        }
        ok = (exe["broadcast_seq"] == port_core
              and all(exe[k] == port[k] for k in
                      ("total_xp", "level", "lp", "max_lp", "alcohol_max",
                       "trick_count", "hand_limit", "soul_capacity",
                       "soul_variety", "run_alcohol_consumed", "broadcast_flag",
                       "cached_1e8", "effective_xp")))
        add("add_battle_xp_a54", "a54_" + name, exe, port,
            inputs={"amount": amount, "total": total, "saved_diff": saved_diff,
                    "XPMultiplier": None if mult is None else str(mult)},
            status="MATCH" if ok else "MISMATCH")

    inf, nan = float("inf"), float("nan")
    run("inf_mult", mult=inf)
    run("neginf_mult", mult=-inf)
    run("nan_mult", mult=nan)
    run("negzero_mult", mult=-0.0)
    run("zero_mult", mult=0.0)
    run("half_mult", mult=0.5)
    run("tinyneg_mult", mult=-1e-30)
    run("subnormal_mult", mult=1e-45)
    run("inf_mult_total_intmax_minus5", total=2147483640, mult=inf)
    run("two_mult_total_1431655765", total=1431655765, mult=2.0)
    run("normal_diff0_mult1.5", saved_diff=0, mult=1.5)
    run("diff0x101_mult1.5", saved_diff=0x101, mult=1.5)


def probe_deck():
    def deck(comps, a=1.0, b=1.0):
        st = P.setup(e, M.Rule(), P.REAL_ROWS, mult_a=a, mult_b=b)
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
        P.reset_logs(e)
        e.call(0x144DECDE0, (st, outs, outs + 4, outs + 8), stack_args=(outs + 12,),
               max_insn=3000000)
        exe = list(struct.unpack("<4i", bytes(e.uc.mem_read(outs, 16))))
        pres = M.calc_drink_deck_bonus(comps, a, b)
        port = [pres["sum_alcohol"], pres["special_count"],
                pres["same_alcohol_count"], pres["bonus"]]
        return exe, port

    for v in [0, 2, 3, 255, 256, 257, 258, 511, 512, 513, 65535, 65536, 65537,
              0x7FFFFFFF, 0x80000000, 0xFFFFFFFF, -1, -2, -255, -256, -257,
              0x01000001, 0x1000000]:
        comps = [{"alcohol": 10}, {"alcohol": 20, "is_special": v}]
        exe, port = deck(comps)
        add("calc_drink_deck_bonus_a54", f"a54_single_raw_{v}", exe, port,
            inputs={"components": comps})
    # NOTE: the Unicorn TMap harness fails on >=4 *distinct* alcohol keys
    # (map growth path hits an unemulated helper). These combos stay at <=3
    # distinct keys while still exercising 4 components and mixed low-byte
    # is_special values. Tested: 4 components / 3 distinct keys emulate fine.
    combos = [
        ("combo_lowbyte_mix",
         [{"alcohol": 10, "is_special": 1}, {"alcohol": 20, "is_special": 256},
          {"alcohol": 30, "is_special": 257}, {"alcohol": 20, "is_special": -256}]),
        ("combo_pair_special1",
         [{"alcohol": 5, "is_special": 65537}, {"alcohol": 5, "is_special": 65536}]),
        ("combo_pair_special2",
         [{"alcohol": 3, "is_special": 511}, {"alcohol": 3, "is_special": 512}]),
        ("combo_triple_neg1",
         [{"alcohol": 3, "is_special": -1}, {"alcohol": 3, "is_special": -1},
          {"alcohol": 3, "is_special": -1}]),
        ("combo_high_masked_all_zero",
         [{"alcohol": 7, "is_special": 256}, {"alcohol": 8, "is_special": 512},
          {"alcohol": 9, "is_special": 0x10000}, {"alcohol": 7, "is_special": -256}]),
        ("combo_high_masked_mixed",
         [{"alcohol": 1, "is_special": 258}, {"alcohol": 1, "is_special": 2},
          {"alcohol": 4, "is_special": -255}, {"alcohol": 4, "is_special": 65535}]),
    ]
    for name, comps in combos:
        exe, port = deck(comps)
        add("calc_drink_deck_bonus_a54", "a54_" + name, exe, port,
            inputs={"components": comps})


def probe_coins():
    def add_coin(name, coin, edx, gain, ov, flag=0):
        rule = None if ov == "NULL" else (M.Rule(ov) if ov else M.Rule())
        st = P.setup(e, rule, P.REAL_ROWS, coin=coin, flag=flag)
        P.reset_logs(e)
        ret_reg = s32(e.call(0x144E12820, (st, s32(edx), 1 if gain else 0)))
        ps = M.PlayerState(coin=coin, broadcast_flag=flag)
        ret = M._add_coin_helper(ps, edx, rule, bool(gain))
        exe = {"coin": e.ri32(st + 0x238),
               "flag": e.uc.mem_read(st + 0x41A, 1)[0],
               "seq": list(e.seq)}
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
        for pev in ps.events:
            if pev[0] == "coin_changed_0x40":
                port_sem.append(("broadcast", "0x40", list(pev[1])))
            elif pev[0] == "one_shot_flag_broadcast":
                port_sem.append(("broadcast", "0xb0", 1))
            elif pev[0] == "COIN_ZERO":
                port_sem.append(("stat", "COIN_ZERO", pev[1]["value"]))
            elif pev[0] == "COIN_EARNED":
                port_sem.append(("stat", "COIN_EARNED", pev[1]["amount"]))
        ok = (exe["coin"] == ps.coin and exe["flag"] == ps.broadcast_flag
              and exe_sem == port_sem)
        add("add_coin_helper_a54", "a54_" + name,
            {"coin": exe["coin"], "flag": exe["flag"], "seq": exe_sem},
            {"coin": ps.coin, "flag": ps.broadcast_flag, "seq": port_sem},
            inputs={"old": coin, "edx": edx, "gain": gain, "rule": ov, "flag": flag},
            status="MATCH" if ok else "MISMATCH")

    def set_coin(name, old, val, ov=None):
        rule = M.Rule(ov) if ov else M.Rule()
        st = P.setup(e, rule, P.REAL_ROWS, coin=old)
        P.reset_logs(e)
        e.call(0x144E12810, (st, s32(val)))
        exe_sem = []
        for ev in e.seq:
            if ev[0] == "broadcast":
                if ev[1] == 0x40:
                    exe_sem.append(("broadcast", "0x40", ev[2]))
                elif ev[1] == 0xB0:
                    exe_sem.append(("broadcast", "0xb0", 1))
            else:
                exe_sem.append(("stat", ev[1], ev[2]))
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
        exe = {"coin": e.ri32(st + 0x238),
               "flag": e.uc.mem_read(st + 0x41A, 1)[0], "seq": exe_sem}
        ok = (exe["coin"] == ps.coin and exe["flag"] == ps.broadcast_flag
              and exe_sem == port_sem)
        add("set_coin_wrapper_a54", "a54_" + name, exe,
            {"coin": ps.coin, "flag": ps.broadcast_flag, "seq": port_sem},
            inputs={"old": old, "value": val, "rule": ov},
            status="MATCH" if ok else "MISMATCH")

    add_coin("old1_to_0_gain_flag0", 1, 0, True, None, 0)
    add_coin("old1_to_0_nogain_flag0", 1, 0, False, None, 0)
    add_coin("old1_to_0_nogain_flag1", 1, 0, False, None, 1)
    add_coin("old2_to_neg1_clamp0_flag0", 2, -1, True, None, 0)
    add_coin("old_intmax_to_0_gain_flag0", 2147483647, 0, True, None, 0)
    add_coin("old_neg5_to_0_flag0", -5, 0, True, None, 0)
    add_coin("old50_to_0_gain_flag1", 50, 0, True, None, 1)
    add_coin("old50_to_60_cap55_gain", 50, 60, True, {"0xe4": 55}, 0)
    add_coin("old0_to_50_nogain_flag0", 0, 50, False, None, 0)
    add_coin("old1_to_intmax_gain_flag0", 1, 2147483647, True, None, 0)
    set_coin("set_old1_to_0", 1, 0)
    set_coin("set_old0_to_50", 0, 50)
    set_coin("set_old50_to_50_noop", 50, 50)
    set_coin("set_old50_to_neg5_clamp0", 50, -5)
    set_coin("set_old_intmax_to_0", 2147483647, 0)
    set_coin("set_old0_to_10_cap5", 0, 10, {"0xe4": 5})


def main():
    probe_effective()
    probe_preview()
    probe_add_battle_xp()
    probe_deck()
    probe_coins()
    cnt = Counter(r["status"] for r in RESULTS)
    groups = {}
    for r in RESULTS:
        groups.setdefault(r["group"], Counter())[r["status"]] += 1
    out = {
        "agent": "agent-54",
        "candidate": os.environ.get("A54_CAND", ""),
        "candidate_model_sha256": hashlib.sha256(
            (P.CAND / "tools/gameplay/p07_scoring_model.py").read_bytes()).hexdigest(),
        "exe_sha256": hashlib.sha256(P.EXE_PATH.read_bytes()).hexdigest(),
        "summary": dict(cnt),
        "groups": {k: dict(v) for k, v in groups.items()},
        "results": RESULTS,
    }
    outp = os.environ.get("A54_OUT", str(HERE / "a54_edge_probe_results.json"))
    Path(outp).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("SUMMARY", dict(cnt), "total", len(RESULTS))
    for g, c in groups.items():
        print(" ", g, dict(c))
    for r in RESULTS:
        if r["status"] != "MATCH":
            print("MISMATCH |", r["group"], "|", r["name"])
            print("   exe :", str(r["exe_emulated"])[:200])
            print("   port:", str(r["port_model"])[:200])


if __name__ == "__main__":
    main()
