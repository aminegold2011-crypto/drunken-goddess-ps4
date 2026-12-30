#!/usr/bin/env python3
"""Deterministic checker for the p39 bar/drink/skill-item rule vectors.

Every function in this file is transcribed from shipping-exe disassembly
documented in analysis/rev/bar_rules_functions.json (see docs/rev/bar_rules_dossier.md
for addresses and pseudocode). Inputs/outputs live in
analysis/rev/bar_rules_vectors.json.

Run from the repo root:
    python tools/rev/check_bar_rules_vectors.py
Exit code 0 iff every vector matches its expected value.

Float32 notes:
  * The original code mixes integer and scalar-single (SSE) arithmetic. Helpers
    here that model SSE scalar single operations round intermediates through
    IEEE-754 binary32 with f32().
  * The recurring rounding idiom in the exe is
        cvtss2si(reg, -0.5f - x) >> 1   (then negated in some sites)
    cvtss2si rounds to nearest-even; Python round() does the same for exact
    binary values and >> on negative ints is an arithmetic shift, like x86 sar.
"""

from __future__ import annotations

import json
import math
import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO / "analysis" / "rev" / "bar_rules_vectors.json"


def f32(x) -> float:
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


def rne(x: float) -> int:
    """Round to nearest int, ties to even (x86 cvtss2si)."""
    return int(round(x))


def sdiv2(x: float) -> int:
    """-((cvtss2si(-0.5f - x) >> 1)): the exe's bias-based ceil(x/2) helper."""
    t = f32(-0.5 - x)
    return -((rne(t)) >> 1)


# ---------------------------------------------------------------------------
# DrinkerStatusComponent (BCS_DrinkerStatusComponent, table 0x1478c0ae0)
# ---------------------------------------------------------------------------
def can_drink(cur: int, mx: int) -> bool:
    # 0x144cf6d30: mov eax,[rcx+0x12c]; cmp [rcx+0x124],eax; setl
    return cur < mx


def is_bustable(cur: int, mx: int) -> bool:
    # 0x144cf8d00: cmp [rcx+0x124],[rcx+0x12c]; setg
    return cur > mx


def is_busted(flag: int) -> bool:
    # 0x144cf8d30: movzx eax, byte[rcx+0x120]
    return bool(flag)


def overflow(cur: int, mx: int) -> int:
    # 0x144daa4d0: edx=cur-max; eax=0; cmovg eax,edx
    return max(0, cur - mx)


def alcohol_percent(cur: int, mx: int) -> float:
    # 0x144daa4f0: if max<=0 return 0; divss (float)cur/(float)max; minss 1.0f
    if mx <= 0:
        return 0.0
    return min(f32(f32(cur) / f32(mx)), 1.0)


def would_bust(cur: int, mx: int, delta: int) -> bool:
    # 0x144dab4b0: preview delta; edx=cur+delta; cmovs edx,0; cmp edx,max; setge
    v = cur + delta
    if v < 0:
        v = 0
    return v >= mx


def pre_drink_delta(alcohol: int, mult) -> int:
    # 0x144daa870 / 0x144da9b50: cvtdq2ps; mulss mult (1.0f if no index);
    # cvttss2si; clamp [-99, 99]. Truncation is toward zero.
    m = 1.0 if mult is None else f32(mult)
    v = f32(f32(alcohol) * m)
    t = int(math.trunc(v))
    return max(-99, min(99, t))


def _state_from_percent(p: float) -> int:
    # 0x144dab010 / 0x144da9b50: >0.6f -> 2, >0.2f -> 1, else 0
    if p > f32(0.6):
        return 2
    if p > f32(0.2):
        return 1
    return 0


def drink_apply(cur: int, mx: int, delta: int, bust_skip: int) -> dict:
    # 0x144da9b50 core:
    #   if !IsGodModeAlcohol: cur = max(0, cur + delta); recompute pct/state
    #   if bustSkip || cur < max: return true
    #   else byte[+0x120]=1; return false
    new = max(0, cur + delta)
    pct = alcohol_percent(new, mx)
    busted = not (bust_skip != 0 or new < mx)
    return {
        "new_current": new,
        "ok": not busted,
        "busted": busted,
        "percent": round(pct, 7),
        "state": _state_from_percent(pct),
    }


def hydrate_current(cur: int, delta: int) -> int:
    # 0x144dab010 / AddCurrentAlcohol 0x144da9700 / SetCurrentAlcohol 0x144cfa750
    # clamp new current >= 0 (no upper clamp)
    return max(0, cur + delta)


def preview_give_delta_add(base_total: int, bonus_list) -> int:
    # 0x144daa870 tail: for BCS_DrinkResultEffect_GiveDeltaAlcohol (0x144ce4a30)
    # effects, outInt += *(int*)(effect+0x70)
    return base_total + sum(bonus_list)


# ---------------------------------------------------------------------------
# Blessing formulas (BCS_DrinkDataAsset 0x144cf78f0; MainGameSubsystem 0x144df0bb0)
# ---------------------------------------------------------------------------
def blessing_multiplier(applied: int) -> int:
    # 0x144cf78f0: 1 << clamp(*(int*)(this+0xac), 0, 16)
    return 1 << max(0, min(applied, 16))


def _s32(x: int) -> int:
    x &= 0xFFFFFFFF
    return x - 0x100000000 if x >= 0x80000000 else x


def blessed_alcohol(alcohol: int, count: int, applied: int) -> int:
    # 0x144df0bb0: shift=clamp(min(count,16)-applied,0,16); loop add eax,eax
    shift = max(0, min(min(count, 16) - applied, 16))
    return _s32((alcohol << shift) & 0xFFFFFFFF)


# ---------------------------------------------------------------------------
# Skill rank math (BCS_SkillDataFunctionLibrary impls 0x144dcfc10/0x144dce5f0/0x144dce860)
# ---------------------------------------------------------------------------
def _percent_value(mx: int, val: int) -> int:
    # count==0, bRequiredAlcoholIsPercentage: x = f32(f32(mx)*0.02f)*f32(val);
    # cvtss2si(-0.5f - x) >> 1; neg  (0.02f = 0x3ca3d70a)
    if mx <= 0:
        return 0
    x = f32(f32(f32(mx) * f32(0.02)) * f32(val))
    return sdiv2(x)


def rank_table(rank_list, mode: str, required_alcohol, is_percent: bool, mx: int):
    """Transcription of 0x144dcfc10 (fills int out[4], r8d=alcoholMax)."""
    n = len(rank_list)
    if n == 0:
        v = required_alcohol
        if is_percent:
            v = _percent_value(mx, v)
        return [v, v, v, v]
    out = []
    prev = None
    for i in range(4):
        idx = min(n - 1, i)
        v = rank_list[idx]
        if mode == "OffsetFromAlcoholMax":
            v = (v + mx) if mx > 0 else 0
        if v < 0:
            v = 0
        if prev is not None and v < prev:
            v = prev
        out.append(v)
        prev = v
    return out


def _rank_need(base: int, w: float, req: int, offset: int) -> int:
    # x = f32(req) * f32(w + w); t = -0.5f - x; e = rne(t) >> 1; r = base - e
    x = f32(f32(req) * f32(w + w))
    e = rne(f32(-0.5 - x)) >> 1
    r = base - e
    if offset != 0:
        r += offset
        if r < 0:
            r = 0
    return r


def effective_rank(base_rank: int, cur: int, req4, w: float, base: int, offset: int) -> int:
    # 0x144dce5f0 loop: edx=clamp(baseRank,0,3); k=edx..1: if cur>=need(k) return k; return 0
    edx = min(base_rank, 3)
    if edx < 0:
        edx = 0
    k = edx
    while k > 0:
        idx = max(0, min(k, 3))
        if cur >= _rank_need(base, w, req4[idx], offset):
            return k
        k -= 1
    return 0


def effective_required(eff: int, req4, w: float, base: int, offset: int) -> int:
    # 0x144dce860: idx=clamp(eff,0,3); base-(rne(-0.5-2w*req[idx])>>1); +offset clamped if nonzero
    idx = max(0, min(eff, 3))
    return _rank_need(base, w, req4[idx], offset)


# ---------------------------------------------------------------------------
# Cost helper (0x144decd20) and Fam gauge / select / overkill
# ---------------------------------------------------------------------------
def scale_round(value, a, b) -> int:
    # 0x144decd20: validate a,b (finite && >=0 else 1.0); roundpd nearest-even of
    # a*value*b; min 2147483647.0; max 0; cvttsd2si.
    def valid(x):
        try:
            xf = float(x)
        except (TypeError, ValueError):
            return 1.0
        if not math.isfinite(xf) or xf < 0:
            return 1.0
        return xf

    a = valid(a)
    b = valid(b)
    r = rne((a * float(value)) * b)
    return max(0, min(r, 2147483647))


def gauge_max(override_present: bool, override_value: int) -> int:
    # 0x144deb110: [subsys+0x2d0] ? max([item+0x1f8],1) : 3
    return max(override_value, 1) if override_present else 3


def gauge_add(cur: int, ov: int, delta: int, mx: int):
    # 0x144deb110: delta<=0 -> unchanged; total=cur+ov+delta;
    # ov'=clamp(total-max,0,0x7fffffff); cur'=clamp(min(total,max),0,max)
    if delta <= 0:
        return [cur, ov]
    total = cur + ov + delta
    new_ov = min(max(total - mx, 0), 0x7FFFFFFF)
    new_cur = min(total, mx)
    new_cur = max(0, min(new_cur, mx))
    return [new_cur, new_ov]


def is_fam_overkill(ov: int, status_a: bool, obj_b: bool, b_status: bool,
                    b_busted: bool, item_present: bool, item_threshold: int) -> bool:
    # 0x144df26b0 (IsFamOverkill):
    #   overflow = GetAlcoholOverflow([subsys+0xb8][+0x340]);
    #   thr = [subsys+0x2d0] ? max([item+0xec],1) : 10;
    #   true iff status_a && [subsys+0xb0] && [subsys+0xb0][+0x340] &&
    #            overflow>=thr && !b_busted
    thr = max(item_threshold, 1) if item_present else 10
    return bool(status_a and obj_b and b_status and ov >= thr and not b_busted)


def fam_combo_partner(a: int, b: int) -> int:
    # 0x144deb9f0: itemA null -> no partner; partner=(itemB!=itemA)?itemB:0
    if a == 0:
        return 0
    return b if (b != 0 and b != a) else 0


def femme_trigger(player_acc: int, fam_acc: int) -> bool:
    # 0x144dd55f0: mode 1 (OnPlayerAlcoholUpdatedByDrink) accumulates [this+0x500];
    # mode 0 (OnFamAlcoholUpdatedByDrink) accumulates [this+0x504].
    # 0x144dd579e: cmp [0x500],[0x504]; jg skip => trigger iff playerAcc <= famAcc
    return player_acc <= fam_acc


def femme_bust(mode: int, triggered: bool, status_present: bool,
               already_busted: bool, cur: int, mx: int) -> bool:
    # 0x144dd57b4..: mode==0 (OnFamAlcoholUpdatedByDrink), outer status
    # byte[+0x120]==0, current>=max -> call Bust 0x144da9860
    return bool(mode == 0 and triggered and status_present and not already_busted and cur >= mx)


def femme_max_down(base_max: int, cumulative: int, amount: int) -> int:
    # 0x144deb260: edx<=0 return; [subsys+0x644]=sat_add32(cum,amount);
    # SetAlcoholMax(playerStatus, max(0, base - [0x644]))
    if amount <= 0:
        return base_max
    cum = min(0x7FFFFFFF, cumulative + amount)
    return max(0, base_max - cum)


FUNCS = {
    "can_drink": can_drink,
    "is_bustable": is_bustable,
    "is_busted": is_busted,
    "overflow": overflow,
    "alcohol_percent": alcohol_percent,
    "would_bust": would_bust,
    "pre_drink_delta": pre_drink_delta,
    "drink_apply": drink_apply,
    "hydrate_current": hydrate_current,
    "preview_give_delta_add": preview_give_delta_add,
    "blessing_multiplier": blessing_multiplier,
    "blessed_alcohol": blessed_alcohol,
    "rank_table": rank_table,
    "effective_rank": effective_rank,
    "effective_required": effective_required,
    "scale_round": scale_round,
    "gauge_max": gauge_max,
    "gauge_add": gauge_add,
    "is_fam_overkill": is_fam_overkill,
    "fam_combo_partner": fam_combo_partner,
    "femme_trigger": femme_trigger,
    "femme_bust": femme_bust,
    "femme_max_down": femme_max_down,
}


def matches(actual, expect) -> bool:
    if isinstance(expect, bool):
        return isinstance(actual, bool) and actual == expect
    if isinstance(expect, (int, float)) and isinstance(actual, (int, float)):
        if isinstance(expect, int) and isinstance(actual, int):
            return actual == expect
        return math.isclose(actual, expect, rel_tol=1e-6, abs_tol=1e-7)
    if isinstance(expect, list) and isinstance(actual, (list, tuple)):
        return len(expect) == len(actual) and all(matches(a, e) for a, e in zip(actual, expect))
    if isinstance(expect, dict) and isinstance(actual, dict):
        return expect.keys() == actual.keys() and all(matches(actual[k], expect[k]) for k in expect)
    return actual == expect


def main() -> int:
    if not VECTORS_PATH.exists():
        print(f"FAIL: vectors file missing: {VECTORS_PATH}")
        return 1
    data = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    cases = data["cases"]
    failures = []
    per_unit = {}
    for case in cases:
        fn = FUNCS.get(case["fn"])
        if fn is None:
            failures.append((case["id"], f"unknown fn {case['fn']}"))
            continue
        try:
            actual = fn(*case["args"])
        except Exception as exc:  # noqa: BLE001 - report and continue
            failures.append((case["id"], f"exception {exc!r}"))
            continue
        per_unit[case["unit"]] = per_unit.get(case["unit"], 0) + 1
        if not matches(actual, case["expect"]):
            failures.append((case["id"], f"{case['fn']}{tuple(case['args'])} -> {actual!r}, expected {case['expect']!r}"))
    for fid, msg in failures:
        print(f"FAIL {fid}: {msg}")
    units = ", ".join(f"{u}:{n}" for u, n in sorted(per_unit.items()))
    print(f"vectors: {len(cases) - len(failures)}/{len(cases)} passed; units [{units}]")
    if failures:
        print(f"RESULT: FAIL ({len(failures)} mismatches)")
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
