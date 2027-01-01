#!/usr/bin/env python3
"""Agent-28 helper extended differential probe (reopened fix03).

Loads agent-43's adapted 197-case probe (staged with local paths), runs its
base cases, then appends extra edge cases written here (groups prefixed x_).
Only path/label substitutions were made to agent-43's probe; these extra rows
are agent-28's own independent coverage of the reopened acceptance items:
  - real _finite gate: +inf / -inf / NaN / -0.0 / subnormal multipliers
  - difficulty uint8 truncation extras (0x201/0x1FF/0x100/negative)
  - COIN_ZERO payload on additional paths (flag already set, rule cap 0, no-gain)
  - CalcDrinkDeckBonus is_special low-byte variants (257/511/65536/-1/-256/512)
  - AddBattleXP with NaN/-inf/-0.0 multipliers

Usage: python ext_probe_agent28.py <staged_run_py> <out_json> <candidate_label>
"""
from __future__ import annotations
import hashlib
import importlib.util
import json
import math
import struct
import sys
from collections import Counter
from pathlib import Path

run_py = Path(sys.argv[1]).resolve()
out_json = Path(sys.argv[2]).resolve()
label = sys.argv[3] if len(sys.argv) > 3 else "candidate"

spec = importlib.util.spec_from_file_location("probe_mod", run_py)
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)

M = P.M
Emu43 = P.Emu43
s32 = P.s32


def summarize(results):
    cnt = Counter(r["status"] for r in results)
    groups = {}
    for r in results:
        g = groups.setdefault(r["group"], Counter())
        g[r["status"]] += 1
    return cnt, groups


def run_base(e):
    start = len(P.RESULTS)
    P.probe_static(e)
    P.probe_effective(e)
    P.probe_level_and_preview(e)
    P.probe_apply_level_row(e)
    P.probe_add_battle_xp(e)
    P.probe_coins(e)
    P.probe_deck(e)
    return P.RESULTS[start:]


INF, NAN = float("inf"), float("nan")


def x_effective(e):
    def run(diff, total, mult, rule_none=False):
        rule = None if rule_none else (M.Rule() if mult is None else M.Rule({"modifiers": {"XPMultiplier": mult}}))
        st = P.setup(e, rule, P.REAL_ROWS, total_xp=total)
        P.reset_logs(e)
        exe = s32(e.call(0x144E07F00, (st, diff)))
        port = M.effective_total_xp(total, diff, rule)
        return exe, port
    cases = [
        ("posinf_1", 1, 1, INF), ("posinf_100", 1, 100, INF), ("posinf_intmax", 1, 2147483647, INF),
        ("neginf_0", 1, 0, -INF), ("neginf_37", 1, 37, -INF), ("neginf_neg5", 1, -5, -INF),
        ("nan_0", 1, 0, NAN), ("nan_37", 1, 37, NAN), ("nan_neg5", 1, -5, NAN),
        ("negzero_0", 1, 0, -0.0), ("negzero_37", 1, 37, -0.0),
        ("posinf_normal_diff0", 0, 37, INF), ("posinf_diff_0x1ff", 0x1FF, 37, INF),
        ("posinf_diff_0x201", 0x201, 37, INF),
        ("subnormal_37", 1, 37, 1.401298464e-45), ("neg_subnormal_37", 1, 37, -1.401298464e-45),
        ("tiny_37", 1, 37, 1e-30),
        ("diff_0x201_hard", 0x201, 37, 1.5), ("diff_0x1ff_not_hard", 0x1FF, 37, 1.5),
        ("diff_0x100_not_hard", 0x100, 37, 1.5), ("diff_256_not_hard", 256, 37, 1.5),
        ("diff_257_hard", 257, 37, 1.5), ("diff_neg1_not_hard", -1, 37, 1.5),
        ("diff_neg255_hard", -255, 37, 1.5),
        ("rule_null_lowbyte_hard_falls_default", 1, 37, None), ("rule_null_normal", 0, 37, None),
    ]
    for name, diff, total, mult in cases:
        exe, port = run(diff, total, mult, rule_none=(name.startswith("rule_null")))
        P.add("x_effective_total_xp", name, exe, port,
              inputs={"difficulty": diff, "total_xp": total, "mult": str(mult)})


def x_level(e):
    e.set_rows(P.REAL_ROWS)

    def calc_level(xp, diff):
        rule = M.Rule()
        st = P.setup(e, rule, P.REAL_ROWS)
        P.reset_logs(e)
        exe = s32(e.call(0x144E07FB0, (st, s32(xp), diff)))
        port = M.calc_level_for_xp(xp, diff, P.REAL_ROWS, rule)
        return exe, port
    for name, diff, xp in [
        ("calc_diff_0x201_xp30", 0x201, 30), ("calc_diff_0x100_xp30", 0x100, 30),
        ("calc_diff_0x1ff_xp30", 0x1FF, 30), ("calc_diff_neg255_xp30", -255, 30),
        ("calc_diff_neg1_xp30", -1, 30), ("calc_diff_0x201_xp32", 0x201, 32),
    ]:
        exe, port = calc_level(xp, diff)
        P.add("x_calc_level_for_xp", name, exe, port, inputs={"xp": xp, "difficulty": diff})

    def cum(diff):
        rule = M.Rule()
        e.set_rows(P.REAL_ROWS)
        st = P.setup(e, rule, P.REAL_ROWS)
        out = 0x60091000
        e.uc.mem_write(out, b"\x00" * 0x20)
        P.reset_logs(e)
        e.call(0x144E0A7B0, (st, out, diff))
        ptr, cnt = e.r64(out), e.r32(out + 8)
        exe = [e.ri32(ptr + 4 * i) for i in range(cnt)] if ptr and cnt else []
        port = M.get_cumulative_xp_table(P.REAL_ROWS, diff, rule)
        return exe, port
    for name, diff in [("cum_0x201", 0x201), ("cum_0x100", 0x100), ("cum_0x1ff", 0x1FF),
                       ("cum_neg255", -255), ("cum_neg1", -1)]:
        exe, port = cum(diff)
        P.add("x_get_cumulative_xp_table", name, exe, port, inputs={"difficulty": diff})

    def preview(diff, total, level, coin, ov):
        rule = M.Rule(ov) if ov else M.Rule()
        st = P.setup(e, rule, P.REAL_ROWS, total_xp=total, level=level, coin=coin)
        out = 0x60092000
        e.uc.mem_write(out, b"\x00" * 0x40)
        P.reset_logs(e)
        e.call(0x144E0ABB0, (st, out, diff))
        exe = list(struct.unpack("<12i", bytes(e.uc.mem_read(out, 48))))
        ps = M.PlayerState(total_xp=total, level=level, coin=coin)
        port = M.get_difficulty_preview(ps, diff, P.REAL_ROWS, rule)
        return exe, port
    for name, diff, total, level, coin, ov in [
        ("prev_posinf_mult", 1, 37, 1, 50, {"modifiers": {"XPMultiplier": INF}}),
        ("prev_neginf_mult", 1, 37, 1, 50, {"modifiers": {"XPMultiplier": -INF}}),
        ("prev_nan_mult", 1, 37, 1, 50, {"modifiers": {"XPMultiplier": NAN}}),
        ("prev_negzero_mult", 1, 37, 1, 50, {"modifiers": {"XPMultiplier": -0.0}}),
        ("prev_diff_0x201", 0x201, 30, 1, 50, None),
        ("prev_diff_0x100", 0x100, 30, 1, 50, None),
    ]:
        exe, port = preview(diff, total, level, coin, ov)
        P.add("x_get_difficulty_preview", name, exe, port,
              inputs={"difficulty": diff, "total_xp": total, "mult": str(ov)})


def x_add_battle_xp(e):
    e.set_rows(P.REAL_ROWS)

    def run(name, *, amount, total=0, saved_diff=0, ov=None, f1ec=1):
        rule = M.Rule(ov) if ov else M.Rule()
        st = P.setup(e, rule, P.REAL_ROWS, level=1, total_xp=total, lp=0, max_lp=0,
                     alcohol_max=15, coin=300, current_game_level=1, saved_diff=saved_diff,
                     run_alcohol_consumed=0, flag=0, f1ec=f1ec, f1e8=0, f240=0)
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
                           alcohol_max=15, trick_count=0, hand_limit=0, soul_capacity=0,
                           soul_variety=0, difficulty=saved_diff, current_game_level=1,
                           run_alcohol_consumed=0, broadcast_flag=0,
                           cached_alcohol_flag=f1ec, cached_alcohol=0, alcohol_max_base=0)
        pres = M.add_battle_xp(ps, amount, P.REAL_ROWS, rule)
        port = {
            "total_xp": ps.total_xp, "level": ps.level, "lp": ps.lp, "max_lp": ps.max_lp,
            "alcohol_max": ps.alcohol_max, "trick_count": ps.trick_count,
            "hand_limit": ps.hand_limit, "soul_capacity": ps.soul_capacity,
            "soul_variety": ps.soul_variety, "run_alcohol_consumed": ps.run_alcohol_consumed,
            "broadcast_flag": ps.broadcast_flag, "cached_1e8": ps.cached_alcohol,
            "effective_xp": pres.get("effective_xp"),
            "broadcast_seq": P.port_event_codes(ps),
        }
        keys = ("total_xp", "level", "lp", "max_lp", "alcohol_max", "trick_count", "hand_limit",
                "soul_capacity", "soul_variety", "run_alcohol_consumed", "broadcast_flag",
                "cached_1e8")
        state_eq = all(exe[k] == port[k] for k in keys)
        result_eq = exe["effective_xp"] == port["effective_xp"]
        seq_eq = exe["broadcast_seq"] == port["broadcast_seq"]
        diffs = []
        if not state_eq:
            diffs.append("state " + str({k: (exe[k], port[k]) for k in keys if exe[k] != port[k]}))
        if not result_eq:
            diffs.append(f"eff exe={exe['effective_xp']} port={port['effective_xp']}")
        if not seq_eq:
            diffs.append(f"seq exe={exe['broadcast_seq']} port={port['broadcast_seq']}")
        P.add("x_add_battle_xp", name,
              {"state": {k: exe[k] for k in keys}, "effective_xp": exe["effective_xp"],
               "broadcast_seq": exe["broadcast_seq"]},
              {"state": {k: port[k] for k in keys}, "effective_xp": port["effective_xp"],
               "broadcast_seq": port["broadcast_seq"]},
              status="MATCH" if (state_eq and result_eq and seq_eq) else "MISMATCH",
              note="; ".join(diffs), inputs={"amount": amount, "total": total, "mult": str(ov)})

    for name, kw in [
        ("x_posinf_mult_total0", dict(amount=10, total=0, saved_diff=1, ov={"modifiers": {"XPMultiplier": INF}})),
        ("x_posinf_mult_total100", dict(amount=10, total=100, saved_diff=1, ov={"modifiers": {"XPMultiplier": INF}})),
        ("x_neginf_mult_total37", dict(amount=10, total=37, saved_diff=1, ov={"modifiers": {"XPMultiplier": -INF}})),
        ("x_nan_mult_total37", dict(amount=10, total=37, saved_diff=1, ov={"modifiers": {"XPMultiplier": NAN}})),
        ("x_negzero_mult_total37", dict(amount=10, total=37, saved_diff=1, ov={"modifiers": {"XPMultiplier": -0.0}})),
        ("x_neg_mult_total37", dict(amount=10, total=37, saved_diff=1, ov={"modifiers": {"XPMultiplier": -2.0}})),
        ("x_posinf_hard_below_lvl2", dict(amount=10, total=1, saved_diff=1, ov={"modifiers": {"XPMultiplier": INF}})),
    ]:
        run(name, **kw)


def x_deck(e):
    def deck(comps, a=1.0, b=1.0):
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
        e.call(0x144DECDE0, (st, outs, outs + 4, outs + 8), stack_args=(outs + 12,), max_insn=3000000)
        exe = list(struct.unpack("<4i", bytes(e.uc.mem_read(outs, 16))))
        pres = M.calc_drink_deck_bonus(comps, a, b)
        port = [pres["sum_alcohol"], pres["special_count"], pres["same_alcohol_count"], pres["bonus"]]
        return exe, port
    cases = [
        ("special_257_lowbyte1", [{"alcohol": 10}, {"alcohol": 20, "is_special": 257}]),
        ("special_511_lowbyte255", [{"alcohol": 10}, {"alcohol": 20, "is_special": 511}]),
        ("special_0x1ff", [{"alcohol": 10}, {"alcohol": 20, "is_special": 0x1FF}]),
        ("special_65536_byte0", [{"alcohol": 10}, {"alcohol": 20, "is_special": 0x10000}]),
        ("special_neg1_byte255", [{"alcohol": 10}, {"alcohol": 20, "is_special": -1}]),
        ("special_neg256_byte0", [{"alcohol": 10}, {"alcohol": 20, "is_special": -256}]),
        ("special_512_byte0", [{"alcohol": 10}, {"alcohol": 20, "is_special": 512}]),
        ("special_3_256_1", [{"alcohol": 1, "is_special": 256}, {"alcohol": 1}, {"alcohol": 2, "is_special": 1}]),
        ("special_0x10001", [{"alcohol": 10}, {"alcohol": 20, "is_special": 0x10001}]),
        ("special_256_pair", [{"alcohol": 10, "is_special": 256}, {"alcohol": 10, "is_special": 256}]),
    ]
    for name, comps in cases:
        exe, port = deck(comps)
        P.add("x_calc_drink_deck_bonus", name, exe, port,
              inputs={"components": comps})


def x_coins(e):
    def add_coin(coin, edx, gain, rule, flag=0):
        st = P.setup(e, rule, P.REAL_ROWS, coin=coin, flag=flag)
        P.reset_logs(e)
        ret_reg = s32(e.call(0x144E12820, (st, s32(edx), 1 if gain else 0)))
        ps = M.PlayerState(coin=coin, broadcast_flag=flag)
        ret = M._add_coin_helper(ps, edx, rule, bool(gain))
        early = (ps.coin == s32(coin))
        exe = {"coin": e.ri32(st + 0x238), "flag": e.uc.mem_read(st + 0x41A, 1)[0],
               "seq": list(e.seq), "early_return": ret_reg if early else None}
        port = {"coin": ps.coin, "flag": ps.broadcast_flag, "events": ps.events,
                "early_return": ret if early else None}
        return exe, port
    for name, coin, edx, gain, ov, flag in [
        ("x_old1_neg1_to_0_coin_zero", 1, -1, True, None, 0),
        ("x_old1_to_0_nogain", 1, -1, False, None, 0),
        ("x_old777_to_0_gain", 777, -777, True, None, 0),
        ("x_old1_to_1_noop", 1, 1, True, None, 0),
        ("x_old0_to_1_earned", 0, 1, True, None, 0),
        ("x_old200_to_0_flag1", 200, 0, True, None, 1),
        ("x_old3_to_0_rule_cap0", 3, -5, True, {"0xe4": 0}, 0),
    ]:
        rule = M.Rule(ov) if ov else M.Rule()
        exe, port = add_coin(coin, edx, gain, rule, flag)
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
        early = exe["early_return"] is not None
        ret_eq = (not early) or (exe["early_return"] == port["early_return"])
        ok = exe["coin"] == port["coin"] and exe["flag"] == port["flag"] and exe_sem == port_sem
        P.add("x_add_coin_helper", name,
              {"coin": exe["coin"], "flag": exe["flag"], "sequence": exe_sem, "early_return": exe["early_return"]},
              {"coin": port["coin"], "flag": port["flag"], "sequence": port_sem, "early_return": port["early_return"]},
              status="MATCH" if ok else "MISMATCH",
              note="" if ok else f"exe={exe_sem} port={port_sem}",
              inputs={"old": coin, "edx": edx, "gain": gain, "rule": ov, "flag_in": flag})
        P.RESULTS[-1]["return_mismatch"] = not ret_eq

    for name, old, val, ov in [
        ("x_set_0_from_1_coin_zero", 1, 0, None),
        ("x_set_intmin_clamp0", 5, -2147483648, None),
        ("x_set_0_rulecap0_from_5", 5, 0, {"0xe4": 0}),
        ("x_set_50_from_0_gain", 0, 50, None),
        ("x_set_5_from_5_noop", 5, 5, None),
    ]:
        rule = M.Rule(ov) if ov else M.Rule()
        st = P.setup(e, rule, P.REAL_ROWS, coin=old)
        P.reset_logs(e)
        e.call(0x144E12810, (st, s32(val)))
        exe = {"coin": e.ri32(st + 0x238), "flag": e.uc.mem_read(st + 0x41A, 1)[0], "seq": list(e.seq)}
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
            if pev[0] == "coin_changed_0x40":
                port_sem.append(("broadcast", "0x40", list(pev[1])))
            elif pev[0] == "COIN_ZERO":
                port_sem.append(("stat", "COIN_ZERO", pev[1]["value"]))
            elif pev[0] == "COIN_EARNED":
                port_sem.append(("stat", "COIN_EARNED", pev[1]["amount"]))
            elif pev[0] == "one_shot_flag_broadcast":
                port_sem.append(("broadcast", "0xb0", 1))
        ok = exe["coin"] == ps.coin and exe_sem == port_sem
        P.add("x_set_coin_wrapper", name,
              {"coin": exe["coin"], "flag": exe["flag"], "sequence": exe_sem},
              {"coin": ps.coin, "flag": ps.broadcast_flag, "sequence": port_sem},
              status="MATCH" if ok else "MISMATCH",
              note="" if ok else f"exe={exe_sem} port={port_sem}",
              inputs={"old": old, "val": val, "rule": ov})


def main():
    e = Emu43()
    base = run_base(e)
    bcnt, bgroups = summarize(base)
    start = len(P.RESULTS)
    x_effective(e)
    x_level(e)
    x_add_battle_xp(e)
    x_deck(e)
    x_coins(e)
    extra = P.RESULTS[start:]
    xcnt, xgroups = summarize(extra)
    allr = base + extra
    acnt, agroups = summarize(allr)
    out = {
        "agent": "agent-28", "role": "fix03 helper (independent re-run + extended edge cases)",
        "candidate": label,
        "exe_sha256": hashlib.sha256(P.EXE_PATH.read_bytes()).hexdigest(),
        "base_summary": dict(bcnt), "base_total": len(base),
        "base_groups": {k: dict(v) for k, v in bgroups.items()},
        "extra_summary": dict(xcnt), "extra_total": len(extra),
        "extra_groups": {k: dict(v) for k, v in xgroups.items()},
        "all_summary": dict(acnt), "all_total": len(allr),
        "return_value_mismatches": [r["name"] for r in allr if r.get("return_mismatch")],
        "base_results": base, "extra_results": extra,
    }
    out_json.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("BASE ", dict(bcnt), "total", len(base))
    print("EXTRA", dict(xcnt), "total", len(extra))
    print("ALL  ", dict(acnt), "total", len(allr))
    for g, c in xgroups.items():
        print("  ", g, dict(c))
    print("--- non-MATCH (extra) ---")
    for r in extra:
        if r["status"] != "MATCH":
            print(r["status"], "|", r["group"], "|", r["name"])
            print("   exe :", str(r["exe_emulated"])[:240])
            print("   port:", str(r["port_model"])[:240])
            if r["note"]:
                print("   note:", str(r["note"])[:300])


if __name__ == "__main__":
    main()
