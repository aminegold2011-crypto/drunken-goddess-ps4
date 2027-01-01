#!/usr/bin/env python3
"""Agent-13 round-2 independent verification of agent-60's repaired
p16_agent5_extra_vectors.json expectations against the ORIGINAL shipping exe.

Uses agent-43's par03_emu43.py (unmodified exe bodies under Unicorn with the
same documented UE/CRT hooks) on my RDP. For each of the 15 repaired vectors we
run the exe function(s) and compare the exe-observed state/events/fname VAs to
the repaired expected values in candidate 04653811.

Mapping notes (disassembly evidence, no bytes copied):
- AddCoin helper 0x144e12820(st, edx=pre, r8b=broadcast_gain): clamps
  [0, rule->0xe4] (default INT_MAX if rule null), no-op if equal to old coin,
  else broadcasts coin_changed@+0x40, COIN_ZERO stat with r8d=1 when
  old>0 && new==0, COIN_EARNED stat when gain && new>old, one-shot +0xb0 flag.
  Wrapper 0x144e12810 sets r8b=1 then jumps to helper (SetCoin / gain=true).
  Wrapper 0x144e0f1e0 computes pre = clamp_i32(signext(coin)+signext(delta)) in
  64-bit and jumps to helper with r8=0 (gain=false). For broadcast_gain=true
  vectors we obtain the exe-clamped value from 0x144e0f1e0, then feed that
  idempotent clamped value to 0x144e12810 so the exe emits the gain path.
- ApplyLevelRow 0x144e05e50(st, row_ptr).
- AddBattleXP 0x144e05570(st, out_ptr, amount). MakeLevelUpParamDiff
  0x144e03bf0 is hooked to an empty TArray (documented emulator limitation), so
  level_up_params is not compared here; state/events/effective_xp/level are.
"""
import hashlib
import json
import sys
from pathlib import Path

CAND = Path(r"C:\dgps4-a13\work\cand60")
WORK = Path(r"C:\dgps4-a13\work")
sys.path.insert(0, r"C:\dgps4-a13\work\a43_cand60")
import par03_probe43_fix03b as P  # noqa: E402
from par03_emu43 import Emu43, EXE_PATH  # noqa: E402

STATE_DEFAULTS = {
    "total_xp": 0, "level": 1, "coin": 300, "lp": 0, "max_lp": 0,
    "alcohol_max": 0, "trick_count": 0, "hand_limit": 0,
    "soul_capacity": 0, "soul_variety": 0, "difficulty": 0,
    "current_game_level": 1, "run_alcohol_consumed": 0,
    "broadcast_flag": 0, "cached_alcohol_flag": 0, "cached_alcohol": 0,
    "alcohol_max_base": 0,
}


def s32(v):
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v & 0x80000000 else v


def rule_from_input(inp):
    v = inp.get("rule", None)
    if v is None:
        return P.M.Rule()
    if v == "null":
        return None
    return P.M.Rule(v)


def state_fields(inp):
    st = dict(STATE_DEFAULTS)
    st.update(inp.get("state", {}))
    return {
        "total_xp": st["total_xp"], "level": st["level"], "coin": st["coin"],
        "lp": st["lp"], "max_lp": st["max_lp"], "alcohol_max": st["alcohol_max"],
        "trick_count": st["trick_count"], "hand_limit": st["hand_limit"],
        "soul_capacity": st["soul_capacity"], "soul_variety": st["soul_variety"],
        "difficulty": st["difficulty"],
        "current_game_level": st["current_game_level"],
        "run_alcohol_consumed": st["run_alcohol_consumed"],
        "flag": st["broadcast_flag"], "f1ec": st["cached_alcohol_flag"],
        "f1e8": st["cached_alcohol"], "f240": st["alcohol_max_base"],
    }


def read_state(e, st):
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


def read_events(e):
    stats_by_seq = list(e.seq)
    out = []
    for item in stats_by_seq:
        if item[0] == "stat":
            name, val = item[1], s32(item[2])
            rec = next((s for s in reversed(e.stat_events)
                        if s["name"] == name and s["value"] == item[2]), {})
            va = rec.get("name_va")
            if name == "COIN_ZERO":
                out.append(["COIN_ZERO", {"fname_va": va, "value": val}])
            elif name == "COIN_EARNED":
                out.append(["COIN_EARNED", {"fname_va": va, "amount": val}])
            else:
                out.append([name, {"fname_va": va, "value": val}])
        elif item[0] == "broadcast":
            off, dw, b0 = item[1], item[2] or [], item[3]
            if off == 0x40:
                out.append(["coin_changed_0x40", [dw[0], dw[1]]])
            elif off == 0xB0:
                out.append(["one_shot_flag_broadcast", bool(b0)])
            elif off == 0xA0:
                out.append(["cached_alcohol_changed", [dw[0], dw[1]]])
            elif off == 0xC0:
                out.append(["lp_changed", [dw[0], dw[1]]])
            elif off == 0x148:
                out.append(["level_changed", [dw[0], dw[1]]])
            elif off == 0x158:
                out.append(["effective_xp_changed", dw[0]])
            else:
                out.append(["unknown_broadcast_" + hex(off), dw, b0])
        else:
            out.append(["unknown_seq", str(item)])
    return out


def write_row(e, row):
    p = e.alloc(0x30, 0x10)
    for off, key in [(0x08, "XPToThisLevel"), (0x0C, "XPToThisLevelHard"),
                     (0x10, "AlcoholMax"), (0x14, "TrickCount"),
                     (0x18, "HandLimit"), (0x1C, "LP"),
                     (0x20, "SoulCapacity"), (0x24, "SoulVariety")]:
        e.wi32(p + off, s32(int(row.get(key, 0))))
    return p


def diff_state(exe, exp):
    return {k: {"exe": exe.get(k), "expected": exp.get(k)}
            for k in exp if exe.get(k) != exp.get(k)}


def verify_add_coin(e, v):
    inp = v["inputs"]
    rule = rule_from_input(inp)
    fields = state_fields(inp)
    delta = s32(int(inp["delta"]))
    gain = bool(inp.get("broadcast_gain", True))
    # Step 1: exe clamp path (wrapper 0x144e0f1e0, default gain=false)
    st = P.setup(e, rule, P.REAL_ROWS, **fields)
    P.reset_logs(e)
    e.call(0x144E0F1E0, (st, delta))
    clamped_coin = e.ri32(st + 0x238)
    if not gain:
        return read_state(e, st), read_events(e), {"clamp_source": "0x144e0f1e0", "clamped_coin": clamped_coin}
    # Step 2: fresh state, call 0x144e12810 (mov r8b,1 -> helper) with the
    # exe-clamped value; helper clamp is idempotent.
    st = P.setup(e, rule, P.REAL_ROWS, **fields)
    P.reset_logs(e)
    ret = s32(e.call(0x144E12810, (st, clamped_coin)))
    return read_state(e, st), read_events(e), {"clamp_source": "0x144e0f1e0", "clamped_coin": clamped_coin, "ret_reg": ret}


def verify_set_coin(e, v):
    inp = v["inputs"]
    rule = rule_from_input(inp)
    fields = state_fields(inp)
    st = P.setup(e, rule, P.REAL_ROWS, **fields)
    P.reset_logs(e)
    ret = s32(e.call(0x144E12810, (st, s32(int(inp["value"])))))
    return read_state(e, st), read_events(e), {"wrapper": "0x144e12810", "ret_reg": ret}


def verify_apply_level_row(e, v):
    inp = v["inputs"]
    rule = rule_from_input(inp)
    fields = state_fields(inp)
    e.set_rows(P.REAL_ROWS)
    st = P.setup(e, rule, P.REAL_ROWS, **fields)
    row_ptr = write_row(e, inp["row"])
    P.reset_logs(e)
    e.call(0x144E05E50, (st, row_ptr))
    return read_state(e, st), read_events(e), {"row_ptr": "allocated synthetic DT_PlayerLevelStatus row (8 int32 fields at +0x08..+0x24)"}


def verify_add_battle_xp(e, v):
    inp = v["inputs"]
    rule = rule_from_input(inp)
    fields = state_fields(inp)
    e.set_rows(P.REAL_ROWS)
    st = P.setup(e, rule, P.REAL_ROWS, **fields)
    out = P.OUT
    e.uc.mem_write(out, b"\x00" * 0x20)
    P.reset_logs(e)
    e.call(0x144E05570, (st, out, s32(int(inp["amount"]))))
    st_out = read_state(e, st)
    evs = read_events(e)
    eff = None
    leveled = False
    for ev in evs:
        if ev[0] == "effective_xp_changed":
            eff = ev[1]
        if ev[0] == "level_changed":
            leveled = True
    extra = {
        "exe_effective_xp": eff,
        "exe_leveled_up": leveled,
        "exe_state_level": st_out["level"],
        "exe_state_total_xp": st_out["total_xp"],
        "out_struct_r32_at_8": e.r32(out + 8),
    }
    return st_out, evs, extra


VERIFIERS = {
    "add_coin": verify_add_coin,
    "set_coin": verify_set_coin,
    "apply_level_row": verify_apply_level_row,
    "add_battle_xp": verify_add_battle_xp,
}


def main():
    exe_sha = hashlib.sha256(EXE_PATH.read_bytes()).hexdigest()
    cand_extra = json.loads((CAND / "analysis/gameplay/p16_agent5_extra_vectors.json").read_text(encoding="utf-8"))
    base_extra_path = Path(r"C:\dgps4-a13\repo\analysis\gameplay\p16_agent5_extra_vectors.json")
    base_extra = json.loads(base_extra_path.read_text(encoding="utf-8"))
    base_by = {x["id"]: x for x in base_extra["vectors"]}
    changed = [x for x in cand_extra["vectors"] if x != base_by.get(x["id"])]
    e = Emu43()
    results = []
    for v in changed:
        runner = v["runner"]
        exe_st, exe_ev, extra = VERIFIERS[runner](e, v)
        exp = v["expected"]
        exp_st = exp["state"]
        exp_ev = exp["events"]
        st_diffs = diff_state(exe_st, exp_st)
        ev_eq = (exe_ev == exp_ev)
        extra_diffs = {}
        ret_check = None
        if runner in ("add_coin", "set_coin"):
            # On early-out the exe return reg equals min(cap, edx); on
            # non-early paths callers observe the new coin from state (the
            # helper has no explicit return contract after broadcasts).
            exp_ret = exp.get("return")
            if not exe_ev:
                ret_check = {"early_out": True, "exe_ret_reg": extra.get("ret_reg"), "expected_return": exp_ret,
                             "equal": extra.get("ret_reg") == exp_ret}
                if not ret_check["equal"]:
                    extra_diffs["return"] = ret_check
            else:
                ret_check = {"early_out": False, "exe_coin_state": exe_st["coin"], "expected_return": exp_ret,
                             "equal": exe_st["coin"] == exp_ret}
                if not ret_check["equal"]:
                    extra_diffs["return"] = ret_check
        if runner == "add_battle_xp":
            exp_res = exp.get("result", {})
            for k_exp, k_exe in [("effective_xp", "exe_effective_xp"),
                                 ("leveled_up", "exe_leveled_up"),
                                 ("level", "exe_state_level"),
                                 ("total_xp", "exe_state_total_xp")]:
                if exp_res.get(k_exp) != extra[k_exe]:
                    extra_diffs[k_exp] = {"exe": extra[k_exe], "expected": exp_res.get(k_exp)}
        status = "MATCH" if (not st_diffs and ev_eq and not extra_diffs) else "MISMATCH"
        rec = {
            "id": v["id"], "runner": runner, "status": status,
            "state_equal": not st_diffs, "state_diffs": st_diffs,
            "events_equal": ev_eq,
            "exe_events": exe_ev, "expected_events": exp_ev,
            "return_check": ret_check,
            "extra": extra, "extra_diffs": extra_diffs,
            "exe_state": exe_st, "expected_state": exp_st,
        }
        results.append(rec)
        print(v["id"], status, "state_diffs=", st_diffs, "events_equal=", ev_eq, "extra_diffs=", extra_diffs)
        if status != "MATCH":
            print("  exe_events   =", exe_ev)
            print("  expected_ev  =", exp_ev)
            if runner == "add_battle_xp":
                print("  extra        =", extra)
    summary = {
        "total": len(results),
        "match": sum(r["status"] == "MATCH" for r in results),
        "mismatch": sum(r["status"] == "MISMATCH" for r in results),
        "changed_vector_ids": [v["id"] for v in changed],
    }
    print("SUMMARY", json.dumps(summary, indent=1))
    out = {
        "agent": "agent-13",
        "role": "fix03 round-2 helper independent re-run of repaired p16 extra vectors",
        "candidate_branch": "agent-60/help-fix03",
        "candidate_commit": "04653811",
        "candidate_extra_vectors_sha256": hashlib.sha256(
            (CAND / "analysis/gameplay/p16_agent5_extra_vectors.json").read_bytes()).hexdigest(),
        "exe_path": str(EXE_PATH),
        "exe_sha256": exe_sha,
        "summary": summary,
        "limitations": [
            "MakeLevelUpParamDiff 0x144e03bf0 is hooked to an empty TArray in the emulator; "
            "add_battle_xp level_up_params is not compared against exe memory here "
            "(compared via candidate C++ harness expected==actual, and state fields such as "
            "level/alcohol_max/hand_limit are compared here).",
            "AddCoin public wrappers inline the int32 saturating pre-clamp; for gain=true vectors "
            "the clamp is taken from exe wrapper 0x144e0f1e0 and passed to exe wrapper 0x144e12810 "
            "(helper clamp is idempotent). Early-out return reg is helper RAX=min(cap,edx); "
            "non-early return is observed as state coin.",
        ],
        "results": results,
    }
    outdir = Path(r"C:\dgps4-a13\repo\reports\evidence\fix03\agent13_round2")
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "extra_vectors_exe_verify.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    (Path(r"C:\dgps4-a13\work\extra_exe_verify_a13_v2.json")).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
