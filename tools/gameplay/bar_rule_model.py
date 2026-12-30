#!/usr/bin/env python3
"""Reference model of the recovered bar/drink/skill-item rules (task p04).

Every function below is a direct transcription of a shipping-exe function (or
of the arithmetic block cited in the docstring). Addresses are virtual
addresses in PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe (image base
0x140000000), sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082.

Only functions whose native body was decoded are implemented here. Blueprint
effect payloads that could not be recovered are listed as blockers in
analysis/gameplay/bar_rules_recovered.json and are deliberately NOT modelled.

Float32 notes:
  * SSE scalar-single arithmetic is rounded through IEEE-754 binary32 with
    f32() after each operation that the original performs with ss/pd ops.
  * cvtss2si rounds to nearest-even; Python round() has the same tie rule.
    The recurring bias idiom in the exe is
        cvtss2si(-0.5f - x) >> 1
    (arithmetic shift, as in x86 sar).
  * RNG helpers use the two exact float constants baked in the exe:
    [0x146952cb4] = 0x38000100 (slightly above 1/32768, used by RandRange)
    [0x146952cb8] = 0x38800100 (slightly above 2/32768, fallback slot bias)
"""

from __future__ import annotations

import math
import struct

EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064
EXE_IMAGE_BASE = 0x140000000


def _bits_f32(bits: int) -> float:
    return struct.unpack("<f", struct.pack("<I", bits))[0]


F32_ONE = _bits_f32(0x3F800000)       # [0x146926338]
F32_TWO = _bits_f32(0x40000000)       # [0x146952df8]
F32_INV_32768 = _bits_f32(0x38000100)  # [0x146952cb4]
F32_TWO_INV_32768 = _bits_f32(0x38800100)  # [0x146952cb8]
INT32_MAX = 0x7FFFFFFF


def f32(x) -> float:
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


def mul_f32(a, b) -> float:
    return f32(f32(a) * f32(b))


def rne(x: float) -> int:
    """Round to nearest integer, ties to even (x86 cvtss2si/cvtpd2si)."""
    return int(round(x))


def _s32(x: int) -> int:
    x &= 0xFFFFFFFF
    return x - 0x100000000 if x >= 0x80000000 else x


def sdiv2(x: float) -> int:
    """-(cvtss2si(-0.5f - x) >> 1): bias-based ceil(x/2) used in rank math."""
    t = f32(-0.5 - x)
    return -((rne(t)) >> 1)


# ---------------------------------------------------------------------------
# U01 - strong/weak drink predicate and deck split
# ---------------------------------------------------------------------------
def drink_strength(alcohol: int) -> str:
    """0x144df2217 (InitDrinkDeckOption 0x144df1ff0): cmp [rax+0x4c], 4; setge.

    +0x4c is BCS_DrinkDataAsset::Alcohol. Strong iff alcohol >= 4.
    """
    return "strong" if int(alcohol) >= 4 else "weak"


# ---------------------------------------------------------------------------
# DrinkerStatus core (U05/U06/U13)
# ---------------------------------------------------------------------------
def can_drink(cur: int, mx: int) -> bool:
    # 0x144cf6d30: mov eax,[rcx+0x12c]; cmp [rcx+0x124],eax; setl
    return cur < mx


def is_bustable(cur: int, mx: int) -> bool:
    # 0x144cf8d00: cmp [rcx+0x124],[rcx+0x12c]; setg  (strict >)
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
    # 0x144dab4b0: edx=cur+previewDelta; cmovs edx,0; cmp edx,max; setge
    v = cur + delta
    if v < 0:
        v = 0
    return v >= mx


def pre_drink_delta(alcohol: int, mult) -> int:
    # 0x144daa870 / 0x144da9b50: cvtdq2ps; mulss mult (1.0f if no index);
    # cvttss2si; clamp [-99, 99]. Truncation is toward zero.
    m = F32_ONE if mult is None else f32(mult)
    v = f32(f32(alcohol) * m)
    t = int(math.trunc(v))
    return max(-99, min(99, t))


def state_from_percent(p: float) -> int:
    # 0x144dab010 / 0x144daafa0: >0.6f -> 2, >0.2f -> 1, else 0
    if p > f32(0.6):
        return 2
    if p > f32(0.2):
        return 1
    return 0


def drink_apply(cur: int, mx: int, delta: int, bust_skip: int) -> dict:
    # 0x144da9b50 core: hydrate max(0,cur+delta), recompute pct/state, then
    # bust iff !bustSkip && new >= max.
    new = max(0, cur + delta)
    pct = alcohol_percent(new, mx)
    busted = not (bust_skip != 0 or new < mx)
    return {
        "new_current": new,
        "ok": not busted,
        "busted": busted,
        "percent": round(pct, 7),
        "state": state_from_percent(pct),
    }


def hydrate_current(cur: int, delta: int) -> int:
    # 0x144dab010 / AddCurrentAlcohol 0x144da9700 / SetCurrentAlcohol 0x144cfa750:
    # clamp new current >= 0, no upper clamp.
    return max(0, cur + delta)


def max_floor_clamp(cur: int, new_max: int) -> int:
    # 0x144daafa0: max[+0x12c] = max(0, newMax), then pct/state recomputed.
    return max(0, new_max)


def preview_give_delta_add(base_total: int, bonus_list) -> int:
    # 0x144daa870 tail: BCS_DrinkResultEffect_GiveDeltaAlcohol effects add
    # *(int*)(effect+0x70) to the preview total.
    return base_total + sum(bonus_list)


# ---------------------------------------------------------------------------
# U07 - rank thresholds and effective rank
# ---------------------------------------------------------------------------
def _percent_value(mx: int, val: int) -> int:
    # 0x144dcfc10 count==0 percent branch:
    # x = f32(f32(mx)*0.02f)*f32(val); cvtss2si(-0.5f - x) >> 1; negate.
    if mx <= 0:
        return 0
    x = f32(f32(f32(mx) * f32(0.02)) * f32(val))
    return sdiv2(x)


def rank_table(rank_list, mode: str, required_alcohol, is_percent: bool, mx: int):
    """0x144dcfc10 FillRankRequiredAlcohol(rankData, out[4], alcoholMax)."""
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
            # 0x144dcfd10: lea eax,[r8+r10] (32-bit wrapping add) then
            # test eax,eax / cmovs r8d,r9d(0) sign-clamp before running max.
            v = _s32(v + mx) if mx > 0 else 0
        if v < 0:
            v = 0
        if prev is not None and v < prev:
            v = prev
        out.append(v)
        prev = v
    return out


def _rank_need(base: int, w: float, req: int, offset: int) -> int:
    # 0x144dce860 / 0x144df1890: addss w,w; mulss by f32(req);
    # e = cvtss2si(-0.5f - x) >> 1; r = base - e;
    # if offset != 0: r += offset, clamp r >= 0.
    ww = f32(f32(w) + f32(w))
    x = mul_f32(req, ww)
    e = rne(f32(-0.5 - x)) >> 1
    r = base - e
    if offset != 0:
        r += offset
        if r < 0:
            r = 0
    return r


def effective_rank(base_rank: int, cur: int, req4, w: float, base: int, offset: int) -> int:
    # 0x144dce5f0 loop: edx=clamp(baseRank,0,3); k=edx..1; return k when
    # cur >= need(k); else 0.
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
    # 0x144dce860: idx=clamp(eff,0,3); need(base,w,req4[idx],offset).
    idx = max(0, min(eff, 3))
    return _rank_need(base, w, req4[idx], offset)


# ---------------------------------------------------------------------------
# U02 - RequiredFamAlcoholPercent gate (0x144dcda50) + EventScript condition
# ---------------------------------------------------------------------------
def fam_skill_percent_condition(current: int, maximum: int, required_percent: int) -> bool:
    """0x144dcda50 Fam-skill eligibility gate percent predicate.

    pct = int32 RequiredFamAlcoholPercent(+0x150): pct <= 0 passes; maximum <= 0
    fails; otherwise signed 64-bit cross-multiply (int64)cur * 100 >= pct * max
    with cur = int32[Fam+0x124], max = int32[Fam+0x12c].
    """
    pct = _s32(required_percent)
    if pct <= 0:
        return True
    mx = _s32(maximum)
    if mx <= 0:
        return False
    return _s32(current) * 100 >= pct * mx


def _compare_op(op: int, lhs: int, rhs: int) -> bool:
    """0x144d61630 ECBS_CompareOp: 0=EQ,1=NE,2=LT,3=LE,4=GT,5=GE; >5 false."""
    op &= 0xFF
    if op == 0:
        return lhs == rhs
    if op == 1:
        return lhs != rhs
    if op == 2:
        return lhs < rhs
    if op == 3:
        return lhs <= rhs
    if op == 4:
        return lhs > rhs
    if op == 5:
        return lhs >= rhs
    return False


def fam_alcohol_percent_event_eval(op: int, value: int, current: int,
                                   maximum: int) -> bool:
    """BCS_ChobiCondition_FamAlcoholPercent::Evaluate 0x144d91310.

    denom = int32[fam+0x12c]; percent = 0 if denom <= 0 else
    trunc(int64(max(int32[fam+0x124],0)) * 100 / denom); then CompareOp(op,
    percent, int32(value + 0x3c)). Ctor defaults op=5 (GE), value=50.
    """
    denom = _s32(maximum)
    if denom <= 0:
        percent = 0
    else:
        cur = _s32(current)
        cur = cur if cur > 0 else 0
        numerator = cur * 100
        q = abs(numerator) // abs(denom)
        if (numerator < 0) != (denom < 0):
            q = -q
        percent = _s32(q)
    return _compare_op(op, percent, _s32(value))


# ---------------------------------------------------------------------------
# U10 - bAlcoholFollowsBartender consumer (0x144deb320)
# ---------------------------------------------------------------------------
def follows_bartender_alcohol(base: int, applied_blessing_count: int) -> int:
    """0x144deb320 runtime drink copy Alcohol(+0x4c) recomputation.

    base = valid Halve ability snapshot (post-halve) else live Fam current;
    alcohol = clamp[-99,99]((1 << clamp(AppliedBlessingCount(+0xac),0,16)) * base).
    """
    shift = max(0, min(_s32(applied_blessing_count), 16))
    product = (1 << shift) * _s32(base)
    return max(-99, min(99, product))


# ---------------------------------------------------------------------------
# U12 - Fam gauge, blessing, cost rounding, combo activation
# ---------------------------------------------------------------------------
def blessing_multiplier(applied: int) -> int:
    # 0x144cf78f0: 1 << clamp(*(int*)(drink+0xac), 0, 16)
    return 1 << max(0, min(applied, 16))


def blessed_alcohol(alcohol: int, count: int, applied: int) -> int:
    # 0x144df0bb0: shift=clamp(min(count,16)-applied,0,16); repeated add eax,eax
    shift = max(0, min(min(count, 16) - applied, 16))
    return _s32((alcohol << shift) & 0xFFFFFFFF)


def blessing_apply_step(alcohol: int, applied: int, count: int):
    """0x144deae90 per-glass blessing application loop.

    For each missing blessing up to min(count,16), doubles +0x4c and clamps
    the running value to [-99,99]; +0xac is raised to the target count.
    Returns [new_applied, new_alcohol].
    """
    target = min(count, 16)
    value = _s32(alcohol)
    a = applied
    while a < target:
        value = max(-99, min(99, value * 2))
        a += 1
    return [a, value]


def scale_round(value, a, b) -> int:
    # 0x144decd20: validate a,b finite && >=0 else 1.0; roundpd nearest-even of
    # double(a)*value*double(b); min 2147483647.0; max 0; cvttsd2si.
    def valid(x):
        try:
            xf = float(x)
        except (TypeError, ValueError):
            return F32_ONE
        if not math.isfinite(xf) or xf < 0:
            return F32_ONE
        return f32(xf)

    a = valid(a)
    b = valid(b)
    r = rne((float(a) * float(value)) * float(b))
    return max(0, min(r, INT32_MAX))


def gauge_max(override_present: bool, override_value: int) -> int:
    # 0x144deb110: [subsys+0x2d0] ? max([item+0x1f8],1) : 3
    return max(override_value, 1) if override_present else 3


def gauge_add(cur: int, ov: int, delta: int, mx: int):
    # 0x144deb110: delta<=0 -> unchanged; total=cur+ov+delta;
    # ov'=clamp(total-max,0,INT_MAX); cur'=clamp(min(total,max),0,max).
    if delta <= 0:
        return [cur, ov]
    total = cur + ov + delta
    new_ov = min(max(total - mx, 0), INT32_MAX)
    new_cur = min(total, mx)
    new_cur = max(0, min(new_cur, mx))
    return [new_cur, new_ov]


def gauge_reset(gauge: int, ov: int, max_gauge_raw: int):
    """0x144df5cd0 (ResetFamRuleGauge impl; wrapper 0x144d273a0).

    maxGauge = max(rule+0x1f8, 1) (default 3 when rule item absent).
    If gauge >= maxGauge and overflow > 0: take=min(maxGauge,overflow),
    overflow-=take, gauge is set to take through 0x144df71f0.
    Otherwise overflow=0 and gauge=0.
    Returns [new_gauge, new_overflow].
    """
    mx = max(max_gauge_raw, 1)
    if gauge >= mx and ov > 0:
        take = min(mx, ov)
        return [take, ov - take]
    return [0, 0]


def fam_combo_partner(a: int, b: int) -> int:
    # 0x144deb9f0: itemA null -> no partner; partner=(itemB!=itemA)?itemB:0
    if a == 0:
        return 0
    return b if (b != 0 and b != a) else 0


# ---------------------------------------------------------------------------
# U09 - Fam skill weight scaling and selector chance (0x144df6270)
# ---------------------------------------------------------------------------
def fam_weight_scale(mode: int, fam_cur: int, fam_max: int) -> float:
    """0x144ded240(mode cl, famCur edx, famMax r8d)."""
    if mode == 1:
        if fam_max <= 0:
            return 0.0
        ratio = f32(f32(fam_cur) / f32(fam_max))
        return max(0.0, min(ratio, F32_ONE))
    if mode == 2:
        if fam_max > 0 and 2 * fam_cur >= fam_max:
            return F32_TWO
        return F32_ONE
    return F32_ONE


def effective_weight(mode: int, fam_cur: int, fam_max: int, weight: float) -> float:
    # 0x144df64c3..0x144df64f0: w = scale*weight; finite && >=0 ? w : 0.
    w = mul_f32(fam_weight_scale(mode, fam_cur, fam_max), f32(weight))
    if not math.isfinite(w) or w < 0.0:
        return 0.0
    return 0.0 if w == 0.0 else w


def selector_chance(gate: int, chance_raw: float, fam_cur: int, fam_max: int) -> float:
    """0x144df6558..0x144df65c6 chance for the weighted selector path.

    Requires selector selector-object [+0x158] != 0. chance = clamp(+0x148,0,1)
    * clamp(famCur/famMax,0,1) with 0 when famMax<=0.
    """
    if not gate:
        return 0.0
    c = f32(chance_raw)
    if not math.isfinite(c):
        c = 0.0
    else:
        c = max(0.0, min(c, 1.0))
    if fam_max > 0:
        ratio = f32(f32(fam_cur) / f32(fam_max))
        ratio = max(0.0, min(ratio, 1.0))
        return mul_f32(c, ratio)
    return mul_f32(c, 0.0)


def selector_uses_weighted(gate: int, chance_raw: float, fam_cur: int,
                           fam_max: int, rand15: int) -> bool:
    """0x144df65cb..0x144df65f6: weighted path iff gate && chance>0 && rng<chance."""
    if not gate:
        return False
    chance = selector_chance(gate, chance_raw, fam_cur, fam_max)
    if chance <= 0.0:
        return False
    rng = mul_f32(f32(int(rand15) & 0x7FFF), F32_INV_32768)
    return chance > rng


# ---------------------------------------------------------------------------
# U14/U18 - deck pattern roll and four-slot fallback (SetupDrinkDeck 0x144df7710)
# ---------------------------------------------------------------------------
def rand_range_inclusive(minv: int, maxv: int, rand15: int) -> int:
    """0x141ea8830: min + min(trunc((rand&0x7fff)*count*0x38000100), count-1)."""
    count = (maxv - minv) + 1
    if count <= 0:
        return minv
    t = mul_f32(mul_f32(f32(int(rand15) & 0x7FFF), f32(count)), F32_INV_32768)
    delta = min(int(math.trunc(t)), count - 1)
    return minv + delta


def pattern_pick(patterns, rand15: int):
    """Weighted deck-pattern choice from SetupDrinkDeck 0x144df77d0..0x144df78e3.

    patterns: [[strong_count, weak_count, weight], ...].
    Filters strong+weak>0 && weight>0, sums weights, rolls 1..total inclusive,
    and returns the first pattern whose cumulative weight >= roll as
    [strong_count, weak_count, roll]; returns None when no entry qualifies
    (caller then runs the four-slot fallback at 0x144df7a44).
    """
    valid = [p for p in patterns if int(p[0]) + int(p[1]) > 0 and int(p[2]) > 0]
    if not valid:
        return None
    total = sum(int(p[2]) for p in valid)
    roll = rand_range_inclusive(1, total, rand15)
    cum = 0
    chosen = valid[-1]
    for p in valid:
        cum += int(p[2])
        if roll <= cum:
            chosen = p
            break
    return [int(chosen[0]), int(chosen[1]), roll]


def pattern_slots(strong_count: int, weak_count: int):
    """Slot order: strong loop (dl=1) first, then weak loop (dl=0), 0x144df78f9/0x144df799e."""
    return ["strong"] * int(strong_count) + ["weak"] * int(weak_count)


def fallback_slot_strong(rand15: int) -> bool:
    """One fallback slot at 0x144df7a44..: strong iff truncated bucket == 0."""
    x = mul_f32(f32(int(rand15) & 0x7FFF), F32_TWO_INV_32768)
    bucket = int(math.trunc(x))
    capped = bucket if bucket < 1 else 1
    return capped == 0


def fallback_pattern(rand15_list):
    """Four independent fallback slots at 0x144df7a44 (no pattern selected)."""
    if len(rand15_list) != 4:
        raise ValueError("fallback_pattern requires exactly four rand15 values")
    return ["strong" if fallback_slot_strong(r) else "weak" for r in rand15_list]


# ---------------------------------------------------------------------------
# U11/U20/U21 - Femme's Blessing and IsFamOverkill
# ---------------------------------------------------------------------------
def femme_trigger(player_acc: int, fam_acc: int) -> bool:
    # 0x144dd55f0: mode 1 accumulates [this+0x500] (player), mode 0 accumulates
    # [this+0x504] (fam); 0x144dd579e cmp [0x500],[0x504]; jg skip => trigger
    # iff playerAcc <= famAcc (ties and 0/0 trigger).
    return player_acc <= fam_acc


def femme_bust(mode: int, triggered: bool, status_present: bool,
               already_busted: bool, cur: int, mx: int) -> bool:
    # 0x144dd57b4..: only mode==0 (OnFamAlcoholUpdatedByDrink), outer status
    # byte[+0x120]==0, current>=max -> call Bust 0x144da9860.
    return bool(mode == 0 and triggered and status_present and not already_busted and cur >= mx)


def femme_max_down(base_max: int, cumulative: int, amount: int) -> int:
    # 0x144deb260: edx<=0 return base; [subsys+0x644]=sat_add32(cum,amount);
    # SetAlcoholMax(playerStatus, max(0, base - [0x644])).
    if amount <= 0:
        return base_max
    cum = min(INT32_MAX, cumulative + amount)
    return max(0, base_max - cum)


def is_fam_overkill(ov: int, status_a: bool, obj_b: bool, b_status: bool,
                    b_busted: bool, item_present: bool, item_threshold: int) -> bool:
    # 0x144df26b0: overflow=GetAlcoholOverflow(famStatus[+0x340]);
    # thr = rule item ? max([item+0xec],1) : 10;
    # true iff famStatus && [subsys+0xb0] && its +0x340 && overflow>=thr && !busted.
    thr = max(item_threshold, 1) if item_present else 10
    return bool(status_a and obj_b and b_status and ov >= thr and not b_busted)


def overkill_cost(fam_cur: int, player_cur: int, row_value: int,
                  row_present: bool = True, is_overkill: bool = False,
                  fam_overflow: int = 0, item_present: bool = False,
                  coin_per_alcohol: int = 5) -> int:
    """0x144ded2b0 cost helper (tail-calls 0x144deb5f0 with edx=cost).

    famCur = MS[0xb8]->status[0x340]+0x124 (0 if absent);
    playerCur = MS[0xb0]->status[0x340]+0x124 (0 if absent).
    row = levelRow via FindPlayerProgress 0x144df17e0 + 0x144e0a880; if row
    absent lv = 2, else lv = max(int32[row+0x54], 0).
    base = lv * int32(famCur + playerCur);
    if IsFamOverkill(MS): base += (rule ? max(rule[+0xf0],0) : 5) * famOverflow;
    round(double(base)) nearest-even, clamp [0, 2147483647], trunc to int.
    """
    if row_present:
        lv = max(int(row_value), 0)
    else:
        lv = 2
    pair = _s32(int(fam_cur) + int(player_cur))
    base = lv * pair
    if is_overkill:
        rate = max(int(coin_per_alcohol), 0) if item_present else 5
        base += rate * int(fam_overflow)
    r = rne(float(base))
    return max(0, min(r, INT32_MAX))


# ---------------------------------------------------------------------------
# U19 - skill gating and coin cost
# ---------------------------------------------------------------------------
def coin_cost(count: int, mult: float, row_float: float) -> int:
    # 0x144df1b70: count<=0 -> 0; else RoundScaledCost(0x144decd20, double(count), mult, row).
    if int(count) <= 0:
        return 0
    return scale_round(int(count), mult, row_float)


def trick_gate_reason(c: dict):
    """CanUseTrick impl 0x144ded680 branch order.

    Returns [allowed, reason]. rank_required is the threshold produced by the
    caller pipeline FillRankRequiredAlcohol + GetRankRequirementOffset/need;
    this model isolates the gate ordering and branch predicates.
    """
    if not c.get("skill_present", True):
        return [False, 1]
    if not c.get("a1_enabled", True):
        return [False, 2]
    if c.get("sealed", False):
        return [False, 7]  # face-down (+0x131) is NOT checked here
    if c.get("other_blocked", False):
        return [False, 8]
    if c.get("has_player_status", True):
        if c.get("player_current", 0) < c.get("rank_required", 0):
            return [False, 3]
    if c.get("fam_restriction", False):
        if (c.get("has_player_status", True) and c.get("has_fam_status", False)
                and c.get("player_current", 0) < c.get("fam_current", 0)):
            return [False, 4]
    if c.get("single_restriction", False):
        rid = c.get("restricted_id", -1)
        if rid != -1 and c.get("skill_id", 0) != rid:
            return [False, 5]
    if c.get("coin_lock_count", 0) > 0 and c.get("has_progress", True):
        balance = c.get("coin_balance", 0) - c.get("coins_spent", 0)
        if balance < c.get("coin_cost", 0):
            return [False, 6]
    return [True, 0]


# ---------------------------------------------------------------------------
# U20/U23 - base alcohol max and player level curves
# ---------------------------------------------------------------------------
def base_alcohol_max(a240: int, a23c: int, prog_2b0: int = 0,
                     prog_248: int = 0, cap: int = INT32_MAX) -> int:
    """0x144e07e80 (wrapper 0x144e0a180 jmp): BaseAlcoholMax.

    sum = int32(player+0x240) + int32(player+0x23c)
          + optional(int32(progress+0x2b0) + int32(progress+0x248)).
    cap = rule+0xf8 when rule exists, else INT32_MAX; negative cap becomes 0.
    result = max(0, min(sum, cap_effective)).
    """
    total = int(a240) + int(a23c) + int(prog_2b0) + int(prog_248)
    cap_eff = 0 if int(cap) < 0 else int(cap)
    return max(0, min(total, cap_eff))


def cumulative_xp_table(normal_xp, hard_xp, use_hard: bool = False):
    """0x144e0a7b0 GetCumulativeXPTable.

    For each level row 1..N: threshold = hard_xp[i] if use_hard && hard>=0,
    else normal_xp[i]; cumulative += threshold; append cumulative.
    (Hard mode is forced off when 0x144480680() is true; caller applies that.)
    """
    out = []
    cum = 0
    for n, h in zip(normal_xp, hard_xp):
        v = int(h) if (use_hard and int(h) >= 0) else int(n)
        cum += v
        out.append(cum)
    return out


def max_player_level(row_count: int, has_table: bool = True, rule_cap: int = 0) -> int:
    # 0x144e0b670: count = table ? [table+8] : 20; max(count,1); if rule+0x180 >= 1 then min.
    n = int(row_count) if has_table else 20
    n = max(n, 1)
    if int(rule_cap) >= 1:
        n = min(n, int(rule_cap))
    return n


def calc_level_for_xp(xp: int, normal_xp, hard_xp, use_hard: bool = False,
                      max_level: int = 20) -> int:
    """0x144e07fb0 CalcLevelForXP(this, totalXP, hardFlag).

    No level data table -> 1. maxLevel = GetMaxPlayerLevel (default 20, min1,
    capped by rule+0x180 if >=1). Loops level 1..maxLevel accumulating the row
    threshold (hard && hard>=0 ? hard : normal); if totalXP < cumulative returns
    max(level-1,1); else maxLevel. Caller passes use_hard=False when the global
    check 0x144480680() returns true (hard column forced off).
    """
    if not normal_xp or not hard_xp:
        return 1
    limit = max(1, int(max_level))
    if limit > len(normal_xp) or limit > len(hard_xp):
        raise ValueError("max_level exceeds level row arrays")
    cum = 0
    for level in range(1, limit + 1):
        h = int(hard_xp[level - 1])
        n = int(normal_xp[level - 1])
        th = h if (use_hard and h >= 0) else n
        cum += th
        if int(xp) < cum:
            return max(level - 1, 1)
    return limit


# ---------------------------------------------------------------------------
# U18/U24 - deck template list copy and LockRandomTrickType filter
# ---------------------------------------------------------------------------
def init_deck_templates(incoming):
    """0x144df22f0 InitDrinkDeckTemplates: clears MS+0x1c8 ptr array and copies
    every template pointer from the incoming array in order."""
    return list(incoming)


def lock_random_trick_filter(entries, locked_id: int, gate_enabled: bool = True):
    """0x144dd2a20 LockRandomTrickType impl filter (0x144dd2a3f..0x144dd2bd3).

    Requires the 0x1448810c0() gate and locked_id != -1. Iterates the progress
    skill-item array and skips null, already-sealed (+0x130 != 0), items failing
    0x144dd00d0, and items whose skill id (+0x34) equals locked_id. The remaining
    items are passed to SetSkillItemsSealed(..., 1) and each is appended to the
    MS+0x518 list (deduped by object equality 0x144b0b300). Items matching
    locked_id are left unsealed. Returns the indices classified by that filter.
    """
    if not gate_enabled or int(locked_id) == -1:
        return {"seal_indices": [], "match_indices": []}
    seal = []
    match = []
    for i, e in enumerate(entries):
        if not e.get("present", True):
            continue
        if e.get("sealed", False):
            continue
        if not e.get("valid", True):
            continue
        if int(e["skill_id"]) == int(locked_id):
            match.append(i)
        else:
            seal.append(i)
    return {"seal_indices": seal, "match_indices": match}


# ---------------------------------------------------------------------------
# Cooked Blueprint effect rules (p04 state_probe; derived evidence is in
# analysis/gameplay/bar_rules_blueprints.json; no raw assets are shipped).
# ---------------------------------------------------------------------------
def percent_roll_success(random_percent: int, rng_roll: int) -> bool:
    """Common skill-effect roll protocol (cooked BP_SkillEffect_* Kismet).

    BP_SkillEffect_ReduceAlcoholResultRandom_C, BP_SkillEffect_AddDrawCard_C,
    BP_SkillEffect_SelectGlassTwice_Fam_C:
      @20  roll = KismetMathLibrary::RandomIntegerInRange(1, 100)
      @58  ok   = KismetMathLibrary::GreaterEqual_IntInt(RandomPercent, roll)
           (Kismet operand order verified: first param = instance variable
            RandomPercent, second param = roll local)
      @96  JumpIfNot(ok) -> OnEnd (failure path)
    Success iff RandomPercent >= roll, roll uniform in {1..100}.
    Percent=100 always succeeds; percent=50 succeeds on rolls 1..50.
    """
    return int(random_percent) >= int(rng_roll)


def reduce_alcohol_result_success(random_percent: int, rng_roll: int) -> bool:
    """BP_SkillEffect_ReduceAlcoholResultRandom_C::ExecuteUbergraph.

    Uses the common percent_roll_success protocol above (Kismet @20/@58/@96).
    """
    return percent_roll_success(random_percent, rng_roll)


def multiply_alco_apply(alcohol: int, multiplier) -> int:
    """BP_DrinkResultEffect_MultiplyAlco_C::GetApplyResultToAlcohol.

    Kismet: if (Alcohol > 0) { ReturnValue = (int)FTrunc((double)Alcohol *
    (double)Multiplier); } else { ReturnValue = Alcohol; }. Positives are
    truncated toward zero (e.g. 1 * 0.5 -> 0, 3 * 0.5 -> 1); zero and negative
    values are returned unchanged.
    """
    a = int(alcohol)
    if a <= 0:
        return a
    return int(math.trunc(float(a) * float(multiplier)))


def clear_cards_replacement_count(rank: int) -> int:
    """DA_SkillItemV2_0009 RankDataMap (rank index 0..3 = Lv.1..Lv.4).

    The four ClearCards exports carry ReplacementSkillItems arrays of 0/1/2/3
    entries (each entry DA_SkillItemV2_0001 Check); rank0/1/2/3 map to counts
    0/1/2/3. BP_SkillEffect_ClearCards_C passes that array to
    BCS_DrawCardEffectLibrary::QueueReplaceHandOnNextDraw then OnEnd.
    """
    return max(0, min(int(rank), 3))


def doping_liver_item_id(rank: int) -> int:
    """DA_SkillItemV2_0007 RankDataMap: rank 0..3 sets
    AdditionalSkillItemDataAsset = DA_SkillItemV2_0101/0102/0103/0104."""
    return 101 + max(0, min(int(rank), 3))


def doping_draw_count(last_drink_glasses: int) -> int:
    """BP_SkillEffect_AddDrawCardByAlcoh_C OnUpdatedAlcoholByDrink handler.

    If DrinkerStatus.GetLastDrink().Drinks.Length >= 1, the handler adds
    AdditionalSkillItemDataAsset once per drink (Temp = 0 .. len-1) to the
    array and passes it to a spawned BCS_DrawCardEffect_Random via
    SetArrayPropertyByName("AdditionalSkillItemDataAssets"). With length 0
    nothing is spawned.
    """
    n = int(last_drink_glasses)
    return n if n >= 1 else 0


def multiply_alcohol_rank_multiplier(rank: int) -> int:
    """DA_SkillItemV2_0004 ranks 0..3 = [2, 3, 4, 5].

    Rank0 (Lv.1) uses export with no Multiply override, so the Blueprint CDO
    default BP_SkillEffect_SelectGlass_MultiplyAlcohol_C.Multiply = 2 applies;
    rank1/2/3 exports set Multiply = 3/4/5. The BP passes Multiply as the
    ability level to GA_SkillEffect_SelectGlass_MultiplyAlcohol_C.
    """
    return [2, 3, 4, 5][max(0, min(int(rank), 3))]


def coinflip_rotate_speed_percent(rank: int) -> int:
    """DA_SkillItemV2_0008 ranks 0..3 = [100, 50, 25, 10].

    Rank0 (Lv.1) uses export with no RotateSpeedPercent override, so the
    Blueprint CDO default BP_SkillEffect_SelectGlass_ChangeDrink_CoinFlip_C.
    RotateSpeedPercent = 100 applies; rank1/2/3 exports set 50/25/10. The BP
    passes RotateSpeedPercent as the ability level to
    GA_SkillEffect_SelectGlass_ChangeDrinkByCoinflip_C.
    """
    return [100, 50, 25, 10][max(0, min(int(rank), 3))]


def coinflip_animation_enum(rotate_speed_percent: int) -> int:
    """GA_SkillEffect_SelectGlass_ChangeDrinkByCoinflip_C::GetCoinFlipAnimation.

    Compares GetAbilityLevel(): 100 -> EBCS_CoinFlipAnimation 1; 50 -> 2;
    25 -> 3; anything else (observed 10) -> 4.
    """
    p = int(rotate_speed_percent)
    if p == 100:
        return 1
    if p == 50:
        return 2
    if p == 25:
        return 3
    return 4


# ---------------------------------------------------------------------------
# Cooked skill-item rank payloads (DA_SkillItemV2_0001/0003/0005/0006/0007/0008/0009).
# Rank argument is the 0-based RankDataMap key (Lv.1 = 0 .. Lv.4 = 3).
# ---------------------------------------------------------------------------
def _rank4(rank: int, table):
    return table[max(0, min(int(rank), 3))]


def confusion_success_percent(rank: int) -> int:
    """DA_SkillItemV2_0005 (Bell of Confusion) rank 0..3.

    SelectGlassTwice_Fam instances carry RandomPercent = 50/70/90/100, so the
    localized fail chance 50/30/10/0% equals 100 - RandomPercent and the
    success chance is RandomPercent / 100.  Uses percent_roll_success.
    """
    return _rank4(rank, [50, 70, 90, 100])


def breakthrough_check_count(rank: int) -> int:
    """DA_SkillItemV2_0006 (Breakthrough) AddDrawCard array length by rank.

    Rank 0 (Lv.1) has only RemoveGlass (no AddDrawCard -> 0 Checks).
    Rank 1/2/3 AddDrawCard instances hold 1/1/2 copies of DA_SkillItemV2_0001
    (Check), matching the localized 50% one Check / one Check / two Checks.
    """
    return _rank4(rank, [0, 1, 1, 2])


def breakthrough_chance_percent(rank: int) -> int:
    """DA_SkillItemV2_0006 AddDrawCard.RandomPercent by rank (0 if absent)."""
    return _rank4(rank, [0, 50, 100, 100])


def cool_off_player_delta(rank: int) -> int:
    """DA_SkillItemV2_0003 (Cool Off) AddAlcoholToPlayer Value by rank.

    Rank 0..3 = -8, -8, -8, -10 (matches localized "Reduce your intoxication
    by 8/8/8/10").
    """
    return _rank4(rank, [-8, -8, -8, -10])


def cool_off_max_delta(rank: int) -> int:
    """DA_SkillItemV2_0003 (Cool Off) AddAlcoholMax Value by rank.

    Rank 0..3 = -3, -2, -1, -1 (matches localized "Reduce your max
    intoxication by 3/2/1/1").
    """
    return _rank4(rank, [-3, -2, -1, -1])


def check_bonus_chance_percent(rank: int) -> int:
    """DA_SkillItemV2_0001 (Check) RandomAdditionlalChance by rank.

    Rank 0 (Lv.1) applies no override (localized text has no extra-check
    line; treated as 0%); ranks 1/2/3 carry 30/60/90, matching localized
    30%/60%/90% chance to check another random glass.
    """
    return _rank4(rank, [0, 30, 60, 90])
