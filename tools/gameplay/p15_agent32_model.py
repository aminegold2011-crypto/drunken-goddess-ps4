#!/usr/bin/env python3
"""p15 helper (agent-32) pure-Python model for p04 residuals U04/U05/U06.

This model is derived from native instructions and cooked Blueprint evidence in
the original shipping build
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082).

Recovered anchors (VA, image base 0x140000000):
  0x144cf5720  transform dispatch `GetApplyResultToAlcohol(effect, int)`
               (native flag [class+0xd8]&0x80 -> [vtable+0x2b8], else UFunction)
  0x144cf5990  post-apply dispatch `PostApply(effect)` ([vtable+0x2c0]/UFunction)
  0x144cf57b0  BCS_DrinkResultEffect native apply  = identity
  0x144479830  BCS_DrinkResultEffect native post   = ret
  0x144dabbe0  BCS_DrinkResultEffect_AddAlcohol native apply = alcohol + [effect+0x70]
  0x144dabc10  BCS_DrinkResultEffect_AddAlcohol post = dec [OwnerSkillItem(+0x68)+0xa4]
  0x144dabbf0  BCS_DrinkResultEffect_GiveDeltaAlcohol native apply:
               [effect+0x70]=max(alcohol,0); return 0
  0x144dabce0  GiveDeltaAlcohol post -> 0x144dab980(status, [effect+0x70], OwnerSkillItem, actor)
  0x144dabe10  BCS_DrinkResultEffect_InvertAlcohol native apply
  0x144dd6880  BCS_DrinkResultEffect_OverkillOnly native apply ([effect+0x78] default 6)
  0x144da9910  per-drink AddAlcohol list application (bIgnorePerGlassAlcoholEffects branch)
  0x144daa870  preview pipeline (wrappers 0x144daa850 flag=0, 0x144daacc0 flag=0,
               0x144daace0 flag=1)
  0x144da9b50  core drink pipeline (caller 0x144da9a40 -> UFunction thunk 0x144cf70e0)
  0x144dd6a00  move first OverkillOnly element to end of TArray
  0x144da90a0  stable filter removing all OverkillOnly elements
  0x144dab010  SetCurrentAlcoholInternal (previous/current/percent/state, +0xd0 broadcast)
  0x144da9700  apply delta helper (total consumed += delta if >0; tail 0x144dab010)
  0x144dab980  GiveDeltaAlcohol post helper (Invert -> Overkill -> delta -> would-bust)
  0x144da9860  Bust(status): bBusted=1, player notify, OnBusted broadcast

Field offsets on BCS_DrinkerStatusComponent used here:
  +0xa8 OwnerPrivate, +0xb0 WorldPrivate
  +0xc0 OnBusted, +0xd0 OnUpdatedAlcohol, +0xf0 OnUpdatedTotalTP,
  +0x100 OnDrinked, +0x110 OnUpdatedAlcoholByDrink
  +0x120 bBusted, +0x121 bFamDefeatSealedOnCheer,
  +0x124 AlcoholCurrent, +0x128 AlcoholPrevious, +0x12c AlcoholMax,
  +0x130 AlcoholCurrentPercent, +0x138 DrinkHistory,
  +0x198 TotalTP, +0x19c TotalAlcoholConsumed, +0x1a0 AlcoholState,
  +0x1a1 LastDrinkAlcoholPower (bool: delta >= 5),
  +0x1a8/+0x1b0 DrinkResultEffects TArray, +0x1c8 OwnerDrinker weak.

Drink data asset BCS_DrinkDataAsset:
  +0x4c Alcohol (int32), +0x50 FinalAlcohol (int32 write),
  +0x54 bIgnorePerGlassAlcoholEffects (byte), +0x58 ResultAlcohol (int32 write),
  +0x5c TP (int32), +0x60 bAlcoholFollowsBartender (byte).

Core pipeline 0x144da9b50 flag semantics (r9b, stored at [rbp+0x7f]):
  * flag != 0: L = copy(status.DrinkResultEffects) with ALL OverkillOnly elements
    stably removed (inlined 0x144da90a0 logic at 0x144da9e58..0x144da9fb0);
    bust check at the tail is skipped.
  * flag == 0: L aliases status.DrinkResultEffects; no removal; after the
    per-drink loop 0x144dd6a00 moves the first OverkillOnly in L (mutating the
    actual status array) to the end; tail bust check runs when current >= max.
  * In both branches: F = AddAlcohol elements of L; per-drink 0x144da9910 for
    every non-null drink; global loop over L skipping AddAlcohol elements;
    PostApply over actual status effects; cleanup compaction over actual status
    effects with P(e) = !bDoOnce && (owner null || owner.a3==0 || owner.a4>0).

Pre-filter 0x144da8ea0 (called from preview on its local L copy and from core on
status.DrinkResultEffects in place, only after the OwnerPrivate/world[+0x228]
preconditions at 0x144da9ccf..0x144da9d41 hold):
  stable filter KEEPING e iff e==null OR OwnerSkillItem null OR owner class
  invalid OR owner.a3==0 OR owner identity is present in the extras pointer
  array at world+0x228 -> +0x300/+0x308. Effects with a valid, active
  OwnerSkillItem (a3!=0) absent from that array are removed.

Unresolved items are deliberately NOT invented in this model:
  * 0x144d9c800 / 0x144d9c820 (owner-drinker gates; FName pointers at
    0x148b00888 / 0x148b00890) are exposed as explicit boolean parameters.
  * 0x144da8ea0 extras pre-filter is modelled exactly for an explicit
    `extras_owners` list (None = preconditions not met / no filter applied);
    what populates world+0x228 -> +0x300 is not resolved.
  * 0x144dab130(status, otherStatus) computes the flag passed by 0x144da9a40;
    its result is exposed as `apply_effects_flag` rather than guessing the tag
    match.
  * AddAlcohol post-apply world/subsystem tail when OwnerSkillItem a4 <= 0 is not
    modelled beyond the decrement.
"""
from __future__ import annotations

import math
import struct
from typing import Any, Dict, Iterable, List, Optional

F32_ONE = 1.0
ALCOHOL_DELTA_MIN = -99
ALCOHOL_DELTA_MAX = 99
STATE_PERCENT_HIGH = 0.6
STATE_PERCENT_LOW = 0.2
TP_MAX = 3
LAST_POWER_STRONG_MIN = 5
OVERKILL_DEFAULT_VALUE = 6
OVERKILL_DEFAULT_BONUS = 10


def f32(value: float) -> float:
    """Round a Python float to IEEE-754 binary32."""
    return struct.unpack("<f", struct.pack("<f", float(value)))[0]


def clamp_int(value: int, lo: int, hi: int) -> int:
    v = int(value)
    if v < lo:
        return lo
    if v > hi:
        return hi
    return v


def trunc_to_zero(value: float) -> int:
    """x86 cvttss2si: truncate float toward zero (finite inputs)."""
    return int(math.trunc(value))


def percent_for(current: int, maximum: int) -> float:
    """0x144dab010 / 0x144daa4f0: max<=0 -> 0.0f else min(f32(cur)/f32(max), 1.0f)."""
    if int(maximum) <= 0:
        return 0.0
    return f32(min(f32(f32(current) / f32(maximum)), f32(1.0)))


def state_from_percent(percent: float) -> int:
    """Strict `>` against f32 0.6f then 0.2f (constants 0x146a129cc / 0x1469698a0)."""
    p = f32(percent)
    if p > f32(STATE_PERCENT_HIGH):
        return 2
    if p > f32(STATE_PERCENT_LOW):
        return 1
    return 0


# ---------------------------------------------------------------------------
# Individual BCS_DrinkResultEffect payloads
# ---------------------------------------------------------------------------
def multiply_alco_apply(alcohol: int, multiplier: float) -> int:
    """BP_DrinkResultEffect_MultiplyAlco_C::GetApplyResultToAlcohol (Kismet).

    if Alcohol > 0: (int)FTrunc((double)Alcohol * (double)Multiplier)
    else: Alcohol unchanged (zero and negative values pass through).
    """
    a = int(alcohol)
    if a <= 0:
        return a
    return int(math.trunc(float(a) * float(multiplier)))


def add_alcohol_apply(alcohol: int, value: int) -> int:
    """0x144dabbe0: mov eax,[rcx+0x70]; add eax,edx; ret."""
    return int(alcohol) + int(value)


def give_delta_alcohol_apply(effect: Dict[str, Any], alcohol: int) -> int:
    """0x144dabbf0: payload(+0x70)=max(alcohol,0); return 0."""
    effect["delta"] = max(int(alcohol), 0)
    return 0


def invert_alcohol_apply(alcohol: int, status: Optional[Dict[str, Any]]) -> int:
    """0x144dabe10.

    * alcohol == 0 -> 0.
    * weak status (+0x70) null/invalid -> alcohol unchanged.
    * cur = status.AlcoholCurrent (+0x124).
    * alcohol > 0 -> -min(alcohol, max(cur, 0)).
    * alcohol < 0 -> clamp(-alcohol, -99, 99) (i.e. -alcohol, since input <= -1).
    """
    a = int(alcohol)
    if a == 0:
        return 0
    if status is None:
        return a
    cur = int(status.get("alcohol_current", 0))
    if a > 0:
        return -min(a, max(cur, 0))
    return clamp_int(-a, ALCOHOL_DELTA_MIN, ALCOHOL_DELTA_MAX)


def overkill_only_apply(
    alcohol: int,
    status: Optional[Dict[str, Any]],
    value: int = OVERKILL_DEFAULT_VALUE,
    overkill_bonus: int = OVERKILL_DEFAULT_BONUS,
) -> int:
    """0x144dd6880 BCS_DrinkResultEffect_OverkillOnly::GetApplyResultToAlcohol.

    weak status null/invalid -> 0.
    cur = status.AlcoholCurrent (+0x124), max = status.AlcoholMax (+0x12c).
    bonus (default 10) comes from world [+0x9e8] lookup -> [+0x2d0] -> [+0xec],
    clamped to >=1; otherwise 10.
    total = start + cur.
    if total >= max + bonus or total < max: return 0.
    else return max(max - value, 0) - cur, where value = effect[+0x78] (CDO 6).
    """
    if status is None:
        return 0
    start = int(alcohol)
    cur = int(status.get("alcohol_current", 0))
    maximum = int(status.get("alcohol_max", 0))
    bonus = max(int(overkill_bonus), 1)
    total = start + cur
    if total >= maximum + bonus:
        return 0
    if total < maximum:
        return 0
    headroom = maximum - int(value)
    if headroom < 0:
        headroom = 0
    # No clamp on the final subtraction: when cur > max - value the result is
    # negative (e.g. cur=95, max=100, value=6 -> -1).
    return headroom - cur


def apply_effect_result(
    effect: Optional[Dict[str, Any]],
    alcohol: int,
    status: Optional[Dict[str, Any]] = None,
    overkill_bonus: int = OVERKILL_DEFAULT_BONUS,
) -> int:
    """Native GetApplyResultToAlcohol body for a known effect payload.

    `effect["bound_status"]` (if key present) represents the effect's own weak
    pointer at +0x70, overriding the `status` argument; value None means the
    weak pointer is null/unresolvable.
    """
    if effect is None:
        return int(alcohol)
    kind = effect.get("kind")
    if kind == "Base" or kind == "Identity":
        return int(alcohol)
    if kind == "MultiplyAlco":
        return multiply_alco_apply(alcohol, effect.get("multiplier", 0.5))
    if kind == "AddAlcohol":
        return add_alcohol_apply(alcohol, effect.get("value", 0))
    if kind == "GiveDeltaAlcohol":
        return give_delta_alcohol_apply(effect, alcohol)
    bound = effect["bound_status"] if "bound_status" in effect else status
    if kind == "InvertAlcohol":
        return invert_alcohol_apply(alcohol, bound)
    if kind == "OverkillOnly":
        return overkill_only_apply(
            alcohol,
            bound,
            value=int(effect.get("value", OVERKILL_DEFAULT_VALUE)),
            overkill_bonus=overkill_bonus,
        )
    raise ValueError(f"unknown effect kind: {kind!r}")


# ---------------------------------------------------------------------------
# 0x144da9910 - per-drink AddAlcohol list application
# ---------------------------------------------------------------------------
def drink_effect_chain_0x144da9910(
    drink: Optional[Dict[str, Any]],
    delta: int,
    effects: Iterable[Optional[Dict[str, Any]]],
    overkill_bonus: int = OVERKILL_DEFAULT_BONUS,
) -> int:
    """Exact structure of 0x144da9910(drink, delta, &F).

    * drink == null -> 0.
    * F empty -> clamp(delta, -99, 99).
    * F non-empty, drink.bIgnorePerGlassAlcoholEffects (+0x54) != 0:
        rsi = delta (raw sign-extended)
        for effect in F:
            arg = clamp(rsi, -99, 99)
            res = GetApplyResultToAlcohol(effect, arg)
            if res > arg: rsi = res
        return clamp(rsi, -99, 99)
      (max-only / incremental behaviour; a non-improving result is ignored.)
    * F non-empty, +0x54 == 0:
        for effect in F:
            rsi = GetApplyResultToAlcohol(effect, clamp(rsi, -99, 99))
        rsi = max(rsi, 0)
        return clamp(rsi, -99, 99)
      (overwrite behaviour; final floor at zero before clamp.)
    """
    if drink is None:
        return 0
    effs = list(effects)
    if not effs:
        return clamp_int(delta, ALCOHOL_DELTA_MIN, ALCOHOL_DELTA_MAX)
    rsi = int(delta)
    if int(drink.get("ignore_per_glass_effects", 0)) != 0:
        for effect in effs:
            if effect is None:
                continue
            arg = clamp_int(rsi, ALCOHOL_DELTA_MIN, ALCOHOL_DELTA_MAX)
            res = apply_effect_result(effect, arg, None, overkill_bonus)
            if res > arg:
                rsi = res
        return clamp_int(rsi, ALCOHOL_DELTA_MIN, ALCOHOL_DELTA_MAX)
    for effect in effs:
        if effect is None:
            continue
        arg = clamp_int(rsi, ALCOHOL_DELTA_MIN, ALCOHOL_DELTA_MAX)
        rsi = apply_effect_result(effect, arg, None, overkill_bonus)
    if rsi < 0:
        rsi = 0
    return clamp_int(rsi, ALCOHOL_DELTA_MIN, ALCOHOL_DELTA_MAX)


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------
def per_drink_delta(alcohol: int, mult: Optional[float]) -> int:
    """cvtdq2ps Alcohol(+0x4c); mulss f32 mult (1.0f if absent); cvttss2si; clamp."""
    m = f32(F32_ONE if mult is None else mult)
    product = f32(f32(int(alcohol)) * m)
    raw = trunc_to_zero(product)
    return clamp_int(raw, ALCOHOL_DELTA_MIN, ALCOHOL_DELTA_MAX)


def move_first_overkill_to_end(effects: List[Optional[Dict[str, Any]]]) -> List[Optional[Dict[str, Any]]]:
    """0x144dd6a00: move the first OverkillOnly instance to the array end."""
    for i, effect in enumerate(effects):
        if effect is not None and effect.get("kind") == "OverkillOnly":
            if i != len(effects) - 1:
                effects.append(effects.pop(i))
            break
    return effects


def remove_all_overkill(effects: List[Optional[Dict[str, Any]]]) -> List[Optional[Dict[str, Any]]]:
    """0x144da90a0: stable filter keeping every element that is NOT OverkillOnly."""
    return [e for e in effects if not (e is not None and e.get("kind") == "OverkillOnly")]


def _pre_filter_keep(effect: Optional[Dict[str, Any]], extras_owners: List[Any]) -> bool:
    """Predicate used by 0x144da8ea0 (stable filter keeping matching entries)."""
    if effect is None:
        return True
    owner = effect.get("owner_skill")
    if owner is None:
        return True
    if not owner.get("valid_class", True):
        return True
    if int(owner.get("a3", 0)) == 0:
        return True
    return any(o is owner for o in extras_owners)


def pre_filter_effect_list(
    effects: Iterable[Optional[Dict[str, Any]]],
    extras_owners: Optional[Iterable[Any]],
) -> Dict[str, Any]:
    """Apply 0x144da8ea0 stable filter to a list.

    `extras_owners is None` means the caller's OwnerPrivate/world[+0x228]
    preconditions did not hold, so the native code skips 0x144da8ea0 entirely.
    Otherwise the list is stable-filtered keeping entries for which
    `_pre_filter_keep` is true. Returns `{"effects": [...], "removed": n}`.
    """
    src = list(effects)
    if extras_owners is None:
        return {"effects": src, "removed": 0}
    extras = list(extras_owners)
    kept = [e for e in src if _pre_filter_keep(e, extras)]
    return {"effects": kept, "removed": len(src) - len(kept)}


def pre_filter_status_effects(
    status: Dict[str, Any],
    extras_owners: Optional[Iterable[Any]],
) -> int:
    """In-place 0x144da8ea0 filter on status.DrinkResultEffects (core path)."""
    outcome = pre_filter_effect_list(status.get("effects", []), extras_owners)
    status["effects"] = outcome["effects"]
    return int(outcome["removed"])


def effect_survives_post_cleanup(effect: Optional[Dict[str, Any]]) -> bool:
    """Core post-cleanup predicate at 0x144daa14d..0x144daa203.

    The stable partition keeps an effect iff:
      byte[effect+0x60] (bDoOnce) == 0
      AND (OwnerSkillItem(effect+0x68) == null
           OR byte[owner+0xa3] == 0
           OR dword[owner+0xa4] > 0)
    Elements failing this predicate are removed from
    DrinkerStatus.DrinkResultEffects (+0x1a8/+0x1b0).
    """
    if effect is None:
        return False
    # 0x144dab970 sets byte[+0x60]=1 for GiveDeltaAlcohol, so an effect dict
    # without an explicit flag still counts as bDoOnce for that subclass.
    b_do_once = effect.get("b_do_once", effect.get("kind") == "GiveDeltaAlcohol")
    if b_do_once:
        return False
    owner = effect.get("owner_skill")
    if owner is None:
        return True
    if int(owner.get("a3", 0)) == 0:
        return True
    return int(owner.get("a4", 0)) > 0


def set_current_alcohol(status: Dict[str, Any], new_value: int, update_previous_flag: int = 1) -> None:
    """0x144dab010 SetCurrentAlcoholInternal.

    previous = current; current = max(new_value, 0);
    if update_previous_flag == 0: previous = current (new value);
    recompute percent/state; broadcast OnUpdatedAlcohol (+0xd0) with OwnerDrinker.
    """
    old = int(status.get("alcohol_current", 0))
    status["alcohol_previous"] = old
    new = max(int(new_value), 0)
    status["alcohol_current"] = new
    if int(update_previous_flag) == 0:
        status["alcohol_previous"] = new
    maximum = int(status.get("alcohol_max", 0))
    pct = percent_for(new, maximum)
    status["percent"] = pct
    status["state"] = state_from_percent(pct)
    status.setdefault("events", []).append(
        {"event": "OnUpdatedAlcohol", "current": new, "previous": status["alcohol_previous"]}
    )


def apply_delta_0x144da9700(status: Dict[str, Any], delta: int) -> None:
    """0x144da9700: if delta>0 add to TotalAlcoholConsumed; tail 0x144dab010(cur+delta, r8b=1)."""
    d = int(delta)
    if d > 0:
        status["total_alcohol_consumed"] = int(status.get("total_alcohol_consumed", 0)) + d
    set_current_alcohol(status, int(status.get("alcohol_current", 0)) + d, update_previous_flag=1)


# ---------------------------------------------------------------------------
# Post-apply helpers
# ---------------------------------------------------------------------------
def give_delta_post_0x144dab980(
    status: Dict[str, Any],
    start_delta: int,
    actor_bonus: int = OVERKILL_DEFAULT_BONUS,
    actor_present: bool = True,
    owner_skill_item_present: bool = True,
) -> int:
    """0x144dab980(status, startDelta, OwnerSkillItem, actor). Returns post-transform delta.

    1. Save old bBusted (+0x120) and old AlcoholCurrent (+0x124).
    2. Find FIRST InvertAlcohol and FIRST OverkillOnly in status.DrinkResultEffects.
    3. r13 = startDelta; if Invert found: r13 = Apply(Invert, r13).
       ebx = r13; if Overkill found: ebx = Apply(Overkill, r13).
    4. 0x144da9700(status, ebx) (consumed counter + SetCurrentAlcohol(cur+ebx, prev=current)).
    5. If new AlcoholCurrent >= AlcoholMax:
         bonus = actor ? max(actor[+0x2d0][+0xec],1) : 10
         threshold = AlcoholMax + (Overkill found ? bonus : 0)
         wouldBust = r13 > 0 && oldAlcohol < threshold
         if !oldBusted && wouldBust && actor && OwnerSkillItem:
             call 0x144df2b70(actor, OwnerSkillItem)
         ALWAYS call 0x144da9860(status) (sets bBusted=1, broadcasts OnBusted)
    6. Return ebx.
    """
    old_busted = bool(status.get("busted", False))
    old_alcohol = int(status.get("alcohol_current", 0))
    invert = None
    overkill = None
    for effect in status.get("effects", []):
        if effect is None:
            continue
        kind = effect.get("kind")
        if kind == "InvertAlcohol" and invert is None:
            invert = effect
        elif kind == "OverkillOnly" and overkill is None:
            overkill = effect
    r13 = int(start_delta)
    if invert is not None:
        r13 = apply_effect_result(invert, r13, status)
    ebx = r13
    if overkill is not None:
        ebx = apply_effect_result(overkill, r13, status, actor_bonus)
    apply_delta_0x144da9700(status, ebx)
    events = status.setdefault("events", [])
    maximum = int(status.get("alcohol_max", 0))
    if int(status["alcohol_current"]) >= maximum:
        threshold = maximum + (int(actor_bonus) if overkill is not None else 0)
        would_bust = (r13 > 0) and (old_alcohol < threshold)
        if (not old_busted) and would_bust and actor_present and owner_skill_item_present:
            events.append({"event": "Call_0x144df2b70", "actor_present": True})
        status["busted"] = True
        events.append({"event": "OnBusted", "source": "0x144da9860"})
        if status.get("owner_is_player", False):
            events.append({"event": "PlayerBustWorldNotify"})
    return ebx


def post_apply_effect(effect: Dict[str, Any], status: Dict[str, Any], **kwargs: Any) -> None:
    """Apply native PostApply body ([vtable+0x2c0]) for known payloads."""
    kind = effect.get("kind")
    if kind == "AddAlcohol":
        owner = effect.get("owner_skill")
        if owner is not None:
            owner["a4"] = int(owner.get("a4", 0)) - 1
            if owner["a4"] <= 0:
                status.setdefault("events", []).append(
                    {"event": "AddAlcoholPostOwnerDepleted"}
                )
        return
    if kind == "GiveDeltaAlcohol":
        give_delta_post_0x144dab980(
            status,
            int(effect.get("delta", 0)),
            actor_bonus=int(kwargs.get("actor_bonus", OVERKILL_DEFAULT_BONUS)),
            actor_present=bool(kwargs.get("actor_present", True)),
            owner_skill_item_present=bool(effect.get("owner_skill") is not None),
        )
        return


# ---------------------------------------------------------------------------
# Preview pipeline 0x144daa870
# ---------------------------------------------------------------------------
def preview_pipeline(
    status: Dict[str, Any],
    drinks: List[Optional[Dict[str, Any]]],
    mults: Optional[List[float]] = None,
    remove_overkill_flag: int = 0,
    extras_owners: Optional[Iterable[Any]] = None,
    owner_is_drinker: bool = False,
    owner_gate_0x144d9c800: bool = False,
    overkill_bonus: int = OVERKILL_DEFAULT_BONUS,
) -> Dict[str, Any]:
    """0x144daa870 preview pipeline.

    * Per-drink delta = clamp(cvttss2si(f32(Alcohol[+0x4c]) * mult), -99, 99);
      default mult 1.0f when index missing; null drinks skipped; NO drink field
      (+0x50/+0x58) is written by preview.
    * L = copy of status.DrinkResultEffects. If extras_owners is not None (native
      OwnerPrivate/world[+0x228]/0x144da8e20 preconditions held), L is first
      stable-filtered by 0x144da8ea0 (see pre_filter_effect_list); status.effects
      itself is NOT mutated by preview.
    * If remove_overkill_flag != 0 (wrapper 0x144daace0 sets 1; wrappers
      0x144daa850 / 0x144daacc0 set 0): L = remove_all_overkill(L) (0x144da90a0).
    * F = AddAlcohol elements of L; running = sum over non-null drinks of
      0x144da9910(drink, delta_i, F); out_total = 0.
    * move first OverkillOnly in L to end (0x144dd6a00).
    * For each non-AddAlcohol effect in L in order:
        running = Apply(effect, running)
        if effect IsA GiveDeltaAlcohol: out_total += int32[effect+0x70]
    * If status owner is BCS_Drinker and 0x144d9c800(owner) returns true:
      preview delta forced to 0 (out_total still returned via stack arg).
    """
    deltas: List[Optional[int]] = []
    for i, drink in enumerate(drinks):
        if drink is None:
            deltas.append(None)
            continue
        m = None
        if mults is not None and i < len(mults):
            m = mults[i]
        deltas.append(per_drink_delta(int(drink.get("alcohol", 0)), m))
    pending = list(status.get("effects", []))
    removed_by_extras = 0
    if extras_owners is not None:
        outcome = pre_filter_effect_list(pending, extras_owners)
        pending = outcome["effects"]
        removed_by_extras = outcome["removed"]
    if int(remove_overkill_flag) != 0:
        pending = remove_all_overkill(pending)
    per_glass = [e for e in pending if e is not None and e.get("kind") == "AddAlcohol"]
    running = 0
    per_drink_result: List[Optional[int]] = []
    for i, drink in enumerate(drinks):
        if drink is None:
            per_drink_result.append(None)
            continue
        res = drink_effect_chain_0x144da9910(drink, deltas[i], per_glass, overkill_bonus)
        per_drink_result.append(res)
        running += res
    ordered = list(pending)
    move_first_overkill_to_end(ordered)
    out_total = 0
    for effect in ordered:
        if effect is None:
            continue
        if effect.get("kind") == "AddAlcohol":
            continue
        running = apply_effect_result(effect, running, status, overkill_bonus)
        if effect.get("kind") == "GiveDeltaAlcohol":
            out_total += int(effect.get("delta", 0))
    result_delta = 0 if (owner_is_drinker and owner_gate_0x144d9c800) else running
    return {
        "delta": result_delta,
        "out_total": out_total,
        "deltas": deltas,
        "per_drink_result": per_drink_result,
        "ordered_effects": ordered,
        "removed_by_extras": removed_by_extras,
    }


# ---------------------------------------------------------------------------
# Core pipeline 0x144da9b50
# ---------------------------------------------------------------------------
def core_pipeline(
    status: Dict[str, Any],
    drinks: List[Optional[Dict[str, Any]]],
    mults: Optional[List[float]] = None,
    apply_effects_flag: int = 0,
    extras_owners: Optional[Iterable[Any]] = None,
    overkill_bonus: int = OVERKILL_DEFAULT_BONUS,
    actor_bonus: int = OVERKILL_DEFAULT_BONUS,
    actor_present: bool = True,
    owner_alcohol_gate_0x144d9c800: bool = False,
    owner_tp_gate_0x144d9c820: bool = False,
) -> Dict[str, Any]:
    """0x144da9b50 core drink pipeline.

    Pass 1 (per drink):
      delta_i = clamp(cvttss2si(f32(Alcohol[+0x4c]) * mult_i), -99, 99)
      drink.FinalAlcohol (+0x50) = delta_i
      tp_total += drink.TP (+0x5c)
    Extras pre-filter (conditional on OwnerPrivate/world[+0x228] preconditions):
      if extras_owners is not None: status.effects is stable-filtered in place
      by 0x144da8ea0 (see pre_filter_status_effects).
    Effect list L (flag = r9b, stored at [rbp+0x7f]; wrapper 0x144da9a40
    passes the result of 0x144dab130):
      flag != 0: L = copy of status.DrinkResultEffects with ALL OverkillOnly
                 stably removed (inline 0x144da90a0 / 0x144ce6f00 class);
                 tail bust check is skipped.
      flag == 0: L aliases status.DrinkResultEffects; no OverkillOnly removal;
                 tail bust check runs.
      F = AddAlcohol elements of L (IsA 0x144ce4950)
    Pass 2 (per drink):
      res_i = 0x144da9910(drink_i, delta_i, F)
      drink.ResultAlcohol (+0x58) = res_i
      running += res_i
    Overkill reorder (0x144dd6a00 applied to L):
      moves first OverkillOnly in L to end; when flag==0 L aliases the actual
      status array, so this mutates status.DrinkResultEffects order; when
      flag!=0 L has no OverkillOnly elements (no-op).
    Global transform loop over L in order, skipping AddAlcohol:
      running = Apply(effect, running)
    Post-apply loop over actual status.DrinkResultEffects:
      PostApply(effect) (GiveDelta -> 0x144dab980; AddAlcohol decrements owner a4)
    Cleanup:
      status.DrinkResultEffects = stable filter keeping
      effect_survives_post_cleanup(e); count written to +0x1b0
    State/TP/events/bust:
      status.LastDrinkAlcoholPower (+0x1a1) = (running >= 5)
      if !owner_gate_0x144d9c800:
          previous = current; current = max(current + running, 0);
          recompute percent/state; broadcast OnUpdatedAlcohol(+0xd0);
          if running > 0: TotalAlcoholConsumed += running; stat tags
      if !owner_gate_0x144d9c820:
          if oldTP + tp_total != oldTP: TotalTP = clamp(oldTP+tp_total, 0, 3);
          broadcast OnUpdatedTotalTP(+0xf0)
      OnDrinked (+0x100) and OnUpdatedAlcoholByDrink (+0x110) payload
      {AlcoholCurrent, running}
      bFamDefeatSealedOnCheer (+0x121) = 0
      if apply_effects_flag == 0 and current >= max:
          bBusted=1; player world notify if Owner is Player; broadcast OnBusted(+0xc0)
          return False (al=0)
      return True (al=1)
    """
    events = status.setdefault("events", [])
    deltas: List[Optional[int]] = []
    tp_total = 0
    for i, drink in enumerate(drinks):
        if drink is None:
            deltas.append(None)
            continue
        m = None
        if mults is not None and i < len(mults):
            m = mults[i]
        delta = per_drink_delta(int(drink.get("alcohol", 0)), m)
        deltas.append(delta)
        drink["final_alcohol"] = delta
        tp_total += int(drink.get("tp", 0))
    if extras_owners is not None:
        pre_filter_status_effects(status, extras_owners)
    if int(apply_effects_flag) != 0:
        # 0x144da9df3..0x144da9fb7: L = copy with every OverkillOnly removed.
        pending: List[Optional[Dict[str, Any]]] = remove_all_overkill(
            list(status.get("effects", []))
        )
    else:
        # flag==0 jumps to 0x144da9fbb with r15=&status.DrinkResultEffects.
        pending = status.setdefault("effects", [])
    per_glass = [e for e in pending if e is not None and e.get("kind") == "AddAlcohol"]
    running = 0
    per_drink_result: List[Optional[int]] = []
    for i, drink in enumerate(drinks):
        if drink is None:
            per_drink_result.append(None)
            continue
        res = drink_effect_chain_0x144da9910(drink, deltas[i], per_glass, overkill_bonus)
        per_drink_result.append(res)
        drink["result_alcohol"] = res
        running += res
    move_first_overkill_to_end(pending)
    for effect in pending:
        if effect is None:
            continue
        if effect.get("kind") == "AddAlcohol":
            continue
        running = apply_effect_result(effect, running, status, overkill_bonus)
    # PostApply always walks the actual status list (0x144daa106..0x144daa12f),
    # even when flag!=0 made L a filtered copy.
    for effect in list(status.get("effects", [])):
        if effect is None:
            continue
        post_apply_effect(
            effect,
            status,
            actor_bonus=actor_bonus,
            actor_present=actor_present,
        )
    # Stable cleanup filter over the actual status list.
    status["effects"] = [e for e in status.get("effects", []) if effect_survives_post_cleanup(e)]
    status["last_power_strong"] = running >= LAST_POWER_STRONG_MIN
    if not owner_alcohol_gate_0x144d9c800:
        old = int(status.get("alcohol_current", 0))
        status["alcohol_previous"] = old
        new = max(old + running, 0)
        status["alcohol_current"] = new
        maximum = int(status.get("alcohol_max", 0))
        pct = percent_for(new, maximum)
        status["percent"] = pct
        status["state"] = state_from_percent(pct)
        events.append({"event": "OnUpdatedAlcohol", "current": new, "previous": old})
        if running > 0:
            status["total_alcohol_consumed"] = int(status.get("total_alcohol_consumed", 0)) + running
            events.append({"event": "StatTags", "delta": running})
    if not owner_tp_gate_0x144d9c820:
        old_tp = int(status.get("total_tp", 0))
        raw_tp = old_tp + tp_total
        if raw_tp != old_tp:
            new_tp = raw_tp
            if new_tp > TP_MAX:
                new_tp = TP_MAX
            if new_tp < 0:
                new_tp = 0
            status["total_tp"] = new_tp
            events.append({"event": "OnUpdatedTotalTP", "total_tp": new_tp})
    events.append(
        {
            "event": "OnDrinked",
            "current": int(status.get("alcohol_current", 0)),
            "delta": running,
        }
    )
    events.append(
        {
            "event": "OnUpdatedAlcoholByDrink",
            "payload": {
                "alcohol_current": int(status.get("alcohol_current", 0)),
                "delta": running,
            },
        }
    )
    status["fam_defeat_sealed"] = False
    if int(apply_effects_flag) == 0 and int(status.get("alcohol_current", 0)) >= int(status.get("alcohol_max", 0)):
        status["busted"] = True
        events.append({"event": "OnBusted", "source": "core"})
        if status.get("owner_is_player", False):
            events.append({"event": "PlayerBustWorldNotify"})
        return {
            "ok": False,
            "delta": running,
            "deltas": deltas,
            "per_drink_result": per_drink_result,
            "tp_total": tp_total,
        }
    return {
        "ok": True,
        "delta": running,
        "deltas": deltas,
        "per_drink_result": per_drink_result,
        "tp_total": tp_total,
    }
