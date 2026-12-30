#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pure-stdlib model of the p15 agent-24 U08 residual slice.

Recovered from the original shipping executable
(PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe, sha256
9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082):

  * 0x144dcfe70  draw-weight decay helper
  * 0x144dc3400  BCS_DrinkDataAsset::GetAdditionalSkillRandom native impl
  * 0x144dc37b0  BCS_DrinkDataAsset::GetAdditionalSkills native impl
  * 0x144e0ffa0  weighted hand generation (draw phase)
  * 0x144e082f0  hand-slot replacement (ClearCurrentSkillItems native impl)
  * 0x144daa520  BCS_DrinkerStatusComponent::GetLastDrink native impl
  * 0x144da9b50  BCS_DrinkerStatusComponent::Drink native body (LastDrink append)
  * 0x144daae90  BCS_DrinkerStatusComponent::Reset native impl (LastDrink clear)

All float arithmetic that the binary performs in SSE single precision is
modelled with explicit float32 rounding.  `std::powf` is approximated by
rounding Python's double-precision pow to float32; callers compare with a
small tolerance where exact UCRT powf bit-equality has not been proven.
"""
from __future__ import annotations

import math
import struct

EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064
EXE_RELATIVE_PATH = (
    "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/"
    "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

F32_ONE = 1.0
MIN_DECAY = struct.unpack("<f", bytes.fromhex("0ad7233c"))[0]  # 0.01f, 0x1469262c8
INV_32767 = struct.unpack("<f", bytes.fromhex("00010038"))[0]  # 1/32767f, 0x146952cb4
RAND_MASK = 0x7FFF
MAX_HAND_GEN_COUNT = 5
REPLACED_HISTORY_CAP = 0x40


def f32(value: float) -> float:
    """Round a Python float to IEEE-754 binary32."""
    return struct.unpack("<f", struct.pack("<f", float(value)))[0]


def powf_approx(base: float, exponent: float) -> float:
    """Approximate C `powf(float, float)` (hypothesis: correctly-rounded f32)."""
    return f32(math.pow(float(base), float(exponent)))


def rand_unit(rand_value: int) -> float:
    """(rand() & 0x7fff) * (1/32767f) in float32, matching the binary order."""
    r = float(int(rand_value) & RAND_MASK)
    return f32(f32(r) * INV_32767)


def decayed_draw_weight(base_weight: int, hand_count_decay: float,
                        matching_copies: int) -> float:
    """Exact model of 0x144dcfe70 (rcx=skill, edx=baseWeight, r8=&handArray).

    Disassembly:
      0x144dcfe7c test edx,edx ; 0x144dcfe81 cmovs edx,r9d(0)
      0x144dcfe89 cvtdq2ps xmm6,xmm6                  ; w = (float)max(base,0)
      0x144dcfe91 movss xmm2,[rcx+0x80]               ; HandCountDrawDecay
      0x144dcfe99 movss xmm1,[1.0f]                   ; 0x146926338
      0x144dcfea1 comiss xmm2,xmm1 ; jae return w     ; decay >= 1.0
      0x144dcfea9 comiss xmm6,xmm0(0) ; jbe return w  ; w <= 0
      count hand elements with [elem+0x34] == skill.SkillItemID (+0x34), skip null
      0x144dcfedd test r9d,r9d ; je return w          ; copies == 0
      0x144dcfee2 minss xmm2,xmm1                     ; decay = min(decay, 1.0)
      0x144dcfeee maxss xmm2,[0.01f]                  ; decay = max(decay, 0.01)
      0x144dcfef9 call 0x1467d65f5 (powf)             ; powf(decay, (float)copies)
      0x144dcfefe mulss xmm0,xmm6                     ; result * w
    """
    w = f32(max(int(base_weight), 0))
    if w <= 0.0:
        return w
    decay = f32(hand_count_decay)
    if decay >= F32_ONE:
        return w
    copies = max(0, int(matching_copies))
    if copies == 0:
        return w
    decay = f32(min(decay, F32_ONE))
    decay = f32(max(decay, MIN_DECAY))
    return f32(f32(powf_approx(decay, f32(float(copies)))) * w)


def copies_in_hand(hand_skill_item_ids, skill_item_id: int) -> int:
    """Count non-null hand elements whose SkillItemID (+0x34) matches."""
    count = 0
    for sid in hand_skill_item_ids:
        if sid is None:
            continue
        if int(sid) == int(skill_item_id):
            count += 1
    return count


def _weighted_pick(candidates, weights, total: float, rand_value: int):
    """Weighted roll shared by 0x144dc3400 and 0x144e0ffa0.

    roll = (rand()&0x7fff) * (1/32767f) * total
    walk in order; for each weight > 0: cumulative += weight; chosen = item;
    first index where roll < cumulative wins; otherwise last positive item.
    """
    roll = f32(rand_unit(rand_value) * f32(total))
    cumulative = f32(0.0)
    chosen = None
    for cand, weight in zip(candidates, weights):
        if weight > 0.0:
            cumulative = f32(cumulative + f32(weight))
            chosen = cand
            if roll < cumulative:
                break
    return chosen


def _uniform_index(rand_value: int, n: int) -> int:
    """min(trunc((rand()&0x7fff) * (float)n * (1/32767f)), n-1)."""
    if n <= 0:
        return 0
    scaled = f32(f32(f32(float(int(rand_value) & RAND_MASK)) * f32(float(n))) * INV_32767)
    idx = int(scaled)  # cvttss2si: truncate toward zero
    return idx if idx < n - 1 else n - 1


def select_additional_skill_random(entries, hand_skill_item_ids, rand_value: int):
    """Model of BCS_DrinkDataAsset::GetAdditionalSkillRandom (0x144dc3400).

    entries: ordered list of dicts for BCS_WeightedAdditionalSkill (stride 16):
      {"name": any, "skill_item_id": int, "weight": int, "hand_count_decay": float}
      A None entry means a null Skill pointer and is skipped.
      Base weight is max(entry["weight"], 0); every non-null entry becomes a
      candidate even when its computed weight is 0.
    hand_skill_item_ids: current hand elements' SkillItemIDs (None for null).
    rand_value: raw 32-bit int returned by rand() (masked with 0x7fff).

    Returns the chosen entry's "name" or None when there are no candidates.
    """
    candidates = []
    weights = []
    total = f32(0.0)
    for entry in entries:
        if entry is None:
            continue
        copies = copies_in_hand(hand_skill_item_ids, entry["skill_item_id"])
        weight = decayed_draw_weight(int(entry["weight"]),
                                     f32(entry.get("hand_count_decay", 0.0)),
                                     copies)
        candidates.append(entry.get("name", entry["skill_item_id"]))
        weights.append(weight)
        total = f32(total + weight)
    n = len(candidates)
    if n == 0:
        return None
    if total > 0.0:
        return _weighted_pick(candidates, weights, total, rand_value)
    # total <= 0: uniform over *all* candidates, including zero-weight ones
    return candidates[_uniform_index(rand_value, n)]


def get_additional_skills(additional_skills, additional_special_skill):
    """Model of BCS_DrinkDataAsset::GetAdditionalSkills (0x144dc37b0).

    Appends each non-null AdditionalSkills[i].Skill uniquely by pointer,
    then appends AdditionalSpecialSkill when non-null and not already present.
    """
    out = []
    for skill in additional_skills:
        if skill is None:
            continue
        if skill not in out:
            out.append(skill)
    if additional_special_skill is not None and additional_special_skill not in out:
        out.append(additional_special_skill)
    return out


def hand_gen_count(field_278: int, field_27c: int) -> int:
    """0x144e1022c..0x144e1026a: clamp(field_278 + field_27c, 0, 5)."""
    n = int(field_278) + int(field_27c)
    if n > MAX_HAND_GEN_COUNT:
        n = MAX_HAND_GEN_COUNT
    if n < 0:
        n = 0
    return n


def weighted_hand_draw(candidates, hand_skill_item_ids, count_fields,
                       base_hand_limit: int, rand_values,
                       bonus_hand_limit: int = 0, create=None):
    """Model of the weighted hand generation routine 0x144e0ffa0.

    candidates: ordered list of created item dicts:
      {"name": any, "skill_item_id": int, "weight": int, "hand_count_decay": float}
    hand_skill_item_ids: initial hand element SkillItemIDs (copied; list[int|None]).
    count_fields: (field_278, field_27c) summed and clamped to [0, 5].
    base_hand_limit: int at [+0x234]; bonus_hand_limit: int at [+0x250] of the
      0x144e0b870() object when present (0 for absent influence).
    rand_values: iterable of raw rand() ints, consumed one per pick attempt.
    create: optional callable(candidate) -> hand skill_item_id or None.

    Returns dict:
      hand, passes, events, flag_41a, weights_used (list of per-pass weight lists)
    """
    hand = list(hand_skill_item_ids)
    n_limit = hand_gen_count(*count_fields)
    rands = iter(rand_values)
    passes = 0
    events = []
    flag_41a = False
    weights_used = []
    while passes < n_limit:
        # 0x144e102a0..0x144e102cb: remaining slots must be > 0
        eff_limit = base_hand_limit + int(bonus_hand_limit)
        if eff_limit < 0:
            eff_limit = 0
        free_slots = eff_limit - len(hand)
        if free_slots < 0:
            free_slots = 0
        if free_slots <= 0:
            break
        # 0x144e10436..0x144e10498: recompute every candidate weight
        weights = []
        total = f32(0.0)
        for cand in candidates:
            copies = copies_in_hand(hand, cand["skill_item_id"])
            weight = decayed_draw_weight(int(cand["weight"]),
                                         f32(cand.get("hand_count_decay", 0.0)),
                                         copies)
            weights.append(weight)
            total = f32(total + weight)
        weights_used.append(list(weights))
        if total <= 0.0:
            # 0x144e1049a..0x144e1049e -> 0x144e10654 -> 0x144e105b2: stop
            break
        rand_value = next(rands)
        chosen = _weighted_pick(candidates, weights, total, rand_value)
        created = create(chosen) if create is not None else chosen["skill_item_id"]
        if created is not None:
            hand.append(created)
        passes += 1
    # 0x144e105b2..0x144e105e3: delegates 0xb0 (once, when flag was 0) and 0x178
    if not flag_41a:
        flag_41a = True
        events.append("delegate_0xb0")
    events.append("delegate_0x178")
    return {
        "hand": hand,
        "passes": passes,
        "events": events,
        "flag_41a": flag_41a,
        "weights_used": weights_used,
    }


def random_draw_rate_gate(random_draw_rate: int, flag_a1: bool, eligible: bool) -> bool:
    """0x144e0837c..0x144e0839d: RandomDrawRate (+0x7c) > 0 inclusion gate.

    RandomDrawRate is compared as a signed int against 0 and is not used as a
    numeric weight anywhere else in the recovered draw paths.
    """
    return int(random_draw_rate) > 0 and bool(flag_a1) and bool(eligible)


def replace_hand_slots(skills, drinks, hand_items, rand_values, create=None):
    """Model of the hand-slot replacement routine 0x144e082f0.

    skills: ordered list of skill item dicts from [+0x2f0]:
      {"name": any, "skill_item_id": int, "random_draw_rate": int,
       "flag_a1": bool, "eligible": bool}
      Eligibility = 0x144dd00d0(skill) (TSet/TMap check at +0xa8..+0xf0).
    drinks: effective drink list (the binary uses 0x144df10e0(player) when the
      player branch is active, else [+0x2e0]).  Each entry:
      {"enabled_48": bool, "flag_49": bool,
       "special": None | {"name": any, "skill_item_id": int,
                          "flag_a1": bool, "eligible": bool}}
    hand_items: list of current hand slot dicts:
      {"name": any, "skill_item_id": int, "flag_a1": bool, "eligible": bool}
    rand_values: raw rand() ints, consumed one per replaced slot.
    create: optional callable(chosen_candidate, old_slot) -> new slot or None.

    Returns dict: candidates, hand, replaced, events, flag_41a.
    """
    candidates = []
    seen_ids = set()

    # Phase 1: [+0x2f0] skill items with RandomDrawRate>0, flag_a1, eligible
    for skill in skills:
        if not random_draw_rate_gate(skill["random_draw_rate"],
                                     skill["flag_a1"], skill["eligible"]):
            continue
        sid = int(skill["skill_item_id"])
        if sid in seen_ids:
            continue
        seen_ids.add(sid)
        candidates.append(skill)

    # Phase 2: drinks' AdditionalSpecialSkill (+0xa0) when drink enabled (+0x48)
    # and flag +0x49 is clear; special needs flag_a1 and eligible; dedup by ID.
    for drink in drinks:
        if not drink.get("enabled_48", False) or drink.get("flag_49", False):
            continue
        special = drink.get("special")
        if special is None:
            continue
        if not special.get("flag_a1", False) or not special.get("eligible", False):
            continue
        sid = int(special["skill_item_id"])
        if sid in seen_ids:
            continue
        seen_ids.add(sid)
        candidates.append(special)

    hand = list(hand_items)
    replaced = []
    events = []
    flag_41a = False
    if not candidates:
        # 0x144e0875d: no candidates -> skip replacements and broadcasts
        return {
            "candidates": candidates,
            "hand": hand,
            "replaced": replaced,
            "events": events,
            "flag_41a": flag_41a,
        }

    rands = iter(rand_values)
    for i, old in enumerate(list(hand)):
        if old is None:
            continue
        if not old.get("flag_a1", False) or not old.get("eligible", False):
            continue
        rand_value = next(rands)
        idx = _uniform_index(rand_value, len(candidates))
        chosen = candidates[idx]
        new_item = create(chosen, old) if create is not None else dict(chosen)
        if new_item is None:
            continue
        replaced.append(old)
        if len(replaced) > REPLACED_HISTORY_CAP:
            replaced = replaced[-REPLACED_HISTORY_CAP:]
        hand[i] = new_item

    # 0x144e08905..0x144e08952: broadcasts after candidate-present path
    if not flag_41a:
        flag_41a = True
        events.append("delegate_0xb0")
    events.append("delegate_0x178")
    events.append("delegate_0x188")
    return {
        "candidates": candidates,
        "hand": hand,
        "replaced": replaced,
        "events": events,
        "flag_41a": flag_41a,
    }


# ---------------------------------------------------------------------------
# BCS_DrinkerStatusComponent::LastDrink scope (0x144daa520 / 0x144da9b50 /
# 0x144daae90)
# ---------------------------------------------------------------------------
def last_drink_append(state: dict, player_key: int, drinks) -> dict:
    """Model of Drink (0x144da9b50) updating the map at component+0x138.

    0x144da8d80 = TMap::FindOrAdd keyed by player [+0x37c] (entry stride 0x20,
    value TArray header at entry+8).  If len(drinks) == 0 the map entry is
    touched but nothing is appended.  Otherwise 0x14113f800 grows the entry's
    TArray by len(drinks) (append, preserving existing elements) and
    0x144af5a90 copies the incoming 8-byte pointers to data + oldCount*8.
    """
    entry = state.setdefault(int(player_key), [])
    if drinks:
        entry.extend(list(drinks))
    return state


def last_drink_get(state: dict, player_key: int):
    """Model of GetLastDrink (0x144daa520): returns a copy of the array."""
    return list(state.get(int(player_key), []))


def last_drink_reset(state: dict) -> dict:
    """Model of Reset (0x144daae90, exec thunk 0x144cf9f60): clears the map."""
    state.clear()
    return state


def doping_draw_count(last_drink_glasses: int) -> int:
    """Doping effect count from GetLastDrink().Drinks.Length (== 0 => 0)."""
    n = int(last_drink_glasses)
    return n if n >= 1 else 0


def doping_liver_item_id(rank: int) -> int:
    """DA_SkillItemV2_0007 rank 0..3 -> liver item 101..104 (p04, cross-check)."""
    return 101 + max(0, min(int(rank), 3))
