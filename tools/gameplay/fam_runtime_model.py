#!/usr/bin/env python3
"""Deterministic Python reference model of the recovered Fam/skill runtime.

Every function carries the shipping-executable address it was recovered from.
The model intentionally mirrors the integer/float widths, clamping and branch
ordering of the native code so test vectors can be reproduced bit-for-bit.
It uses only the Python standard library.
"""
from __future__ import annotations

import math
import struct
from dataclasses import dataclass, field
from typing import Callable, Iterable, Optional

INT32_MAX = 0x7FFFFFFF
INT32_MIN = -0x80000000


def f32(value: float) -> float:
    return struct.unpack("<f", struct.pack("<f", value))[0]


def f32_bits(value: float) -> int:
    return struct.unpack("<I", struct.pack("<f", value))[0]


def bits_f32(bits: int) -> float:
    return struct.unpack("<f", struct.pack("<I", bits & 0xFFFFFFFF))[0]


def i32(value: int) -> int:
    value &= 0xFFFFFFFF
    return value - 0x100000000 if value & 0x80000000 else value


def clamp_i32(value: int, lo: int, hi: int) -> int:
    return lo if value < lo else hi if value > hi else value


# ---------------------------------------------------------------------------
# Eligibility
# 0x144dcda50 outer, 0x144dce0f0 inner (BCS_PlayerProgressSubsystem wrappers)
# ---------------------------------------------------------------------------
def eligible_inner(item: dict, unlocked_drinks: Iterable[dict]) -> bool:
    req_special = int(item.get("required_unlocked_special_drink_count", 0))
    req_drink_ids = [int(x) for x in item.get("required_unlocked_drink_ids", [])]
    drinks = list(unlocked_drinks)
    if req_special <= 0 and not req_drink_ids:
        return True
    if req_special > 0:
        # 0x144dce0f0 counts distinct DrinkID values for enabled special drinks
        # that are not draw-only-by-transform.
        seen = set()
        for d in drinks:
            if (
                bool(d.get("enabled", True))
                and bool(d.get("is_special", False))
                and not bool(d.get("draw_only_by_transform", False))
            ):
                seen.add(int(d["drink_id"]))
        if len(seen) < req_special:
            return False
    if req_drink_ids:
        present = {int(d["drink_id"]) for d in drinks}
        for drink_id in req_drink_ids:
            if drink_id not in present:
                return False
    return True


def eligible(
    item: dict,
    unlocked_drinks: Iterable[dict],
    fam_alcohol: int,
    fam_alcohol_max: int,
    ignore_alcohol_condition: bool = False,
) -> bool:
    if not eligible_inner(item, unlocked_drinks):
        return False
    req_pct = int(item.get("required_fam_alcohol_percent", 0))
    if ignore_alcohol_condition or req_pct <= 0:
        return True
    if fam_alcohol_max <= 0:
        return False
    return int(fam_alcohol) * 100 >= req_pct * int(fam_alcohol_max)


# ---------------------------------------------------------------------------
# Weight scaling 0x144ded240
# ---------------------------------------------------------------------------
def weight_scaling(mode: int, fam_alcohol: int, fam_alcohol_max: int) -> float:
    mode &= 0xFF
    if mode == 0:
        return 1.0
    if mode == 1:
        if fam_alcohol_max <= 0:
            return 0.0
        ratio = f32(f32(float(fam_alcohol)) / f32(float(fam_alcohol_max)))
        return f32(max(0.0, min(ratio, 1.0)))
    if mode == 2:
        if fam_alcohol_max <= 0:
            return 1.0
        if int(fam_alcohol) * 2 >= int(fam_alcohol_max):
            return 2.0
        return 1.0
    return 1.0


# ---------------------------------------------------------------------------
# Weighted picker 0x144df3e30
# ---------------------------------------------------------------------------
def rng_state_next(state: int) -> tuple[int, float]:
    """Update the Selector RNG state and return (new_state, unit_double)."""
    s = i32((state & 0xFFFFFFFF) * 0xBB38435 + 0x3619636B)
    u32 = s & 0xFFFFFFFF
    bits = ((u32 >> 9) | 0x3F800000) & 0xFFFFFFFF
    unit_f = f32(bits_f32(bits) - 1.0)
    return s, float(unit_f)


def weighted_pick(
    items: list,
    raw_weights: list[float],
    diff_weight_fn: Optional[Callable[[object], float]] = None,
    rng_state: Optional[int] = None,
    rand15: Optional[int] = None,
):
    """Reimplementation of 0x144df3e30.

    Raw weights are multiplied by the per-item difficulty multiplier; if the
    scaled total is > 0 scaled weights are used, otherwise raw weights if their
    total is > 0.  Returns (item, new_rng_state) or (None, new_rng_state).
    """
    if diff_weight_fn is None:
        diff_weight_fn = lambda _item: 1.0
    scaled = []
    sum_raw = 0.0
    sum_scaled = 0.0
    for item, w in zip(items, raw_weights):
        wf = f32(w)
        sum_raw = f32(sum_raw + wf)
        m = f32(diff_weight_fn(item))
        eff = f32(wf * m)
        scaled.append(eff)
        sum_scaled = f32(sum_scaled + eff)
    if sum_scaled > 0.0:
        weights = scaled
        total = sum_scaled
    elif sum_raw > 0.0:
        weights = [f32(w) for w in raw_weights]
        total = sum_raw
    else:
        return None, rng_state
    new_state = rng_state
    if rng_state is not None:
        new_state, unit = rng_state_next(rng_state)
        roll = f32(unit * float(total))
    else:
        r15 = 0 if rand15 is None else int(rand15)
        roll = f32(f32(f32(r15 & 0x7FFF) * f32(1.0 / 32768.0)) * total)
    cumulative = 0.0
    for item, w in zip(items, weights):
        if w > 0.0:
            cumulative = f32(cumulative + w)
            if roll <= cumulative:
                return item, new_state
    return None, new_state


# ---------------------------------------------------------------------------
# Cut-in category combiner 0x144dce340
# ---------------------------------------------------------------------------
def combine_categories(categories: list[Optional[int]]) -> int:
    cats = []
    for c in categories:
        if c is None or len(cats) >= 2:
            continue
        cats.append(int(c) & 0xFF)
    while len(cats) < 2:
        cats.append(0)
    a, b = cats[0], cats[1]
    if len([c for c in categories if c is not None]) >= 2 and ((a == 0) != (b == 0)):
        return 0
    lo, hi = (a, b) if a <= b else (b, a)
    if lo == 0:
        if hi == 1:
            return 1
        if hi == 2:
            return 2
        if hi == 3:
            return 3
        return 0
    if lo == 1:
        if hi == 1:
            return 4
        if hi == 2:
            return 5
        return 6
    if lo == 2:
        return 7 if hi == 2 else 8
    return 9


# ---------------------------------------------------------------------------
# ECBS_CompareOp comparators 0x144d61630 (64-bit) / 0x14448d300 (32-bit)
# ---------------------------------------------------------------------------
def compare_op(op: int, lhs: int, rhs: int) -> bool:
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


def fam_trick_cutin_evaluate(computed_category: int, op: int, rhs: int) -> bool:
    """0x144d91840; null subsystem path uses LHS=0."""
    return compare_op(op, int(computed_category), int(rhs))


def fam_table_level_evaluate(table_level: int, op: int, rhs: int) -> bool:
    """0x144d91720; null world/subsystem path returns false."""
    return compare_op(op, int(table_level), int(rhs))


def cutin_script_branch(computed_category: int, op: int = 0, value: int = 0) -> str:
    """CS_Battle_FamRule_CutIn entry If uses serialized FamTrickCutIn == None.

    The entry condition is BCS_ChobiCondition_FamTrickCutIn with default
    Op=Equal (0) and Value=None (0), so it tests the computed category itself
    (not the arbitrary condition used by the evaluator vectors).
    """
    return "fullscreen_movie" if compare_op(0, int(computed_category), 0) else "in_scene_cutin"


# ---------------------------------------------------------------------------
# Gauge 0x144df1660 / 0x144df1650 / 0x144df2790 / 0x144df71f0 /
#       0x144deb110 / 0x144df5cd0
# ---------------------------------------------------------------------------
@dataclass
class GaugeState:
    gauge: int = 0
    overflow: int = 0
    max_field: int = 3
    broadcasts: list = field(default_factory=list)

    def max_value(self) -> int:
        return max(int(self.max_field), 1)

    def set(self, value: int) -> None:
        m = self.max_value()
        new = max(0, min(int(value), m))
        if new != self.gauge:
            self.gauge = new
            self.broadcasts.append({"gauge": new, "max": m})

    def add(self, delta: int) -> None:
        if delta <= 0:
            return
        m = self.max_value()
        total = self.gauge + self.overflow + int(delta)
        self.overflow = clamp_i32(total - m, 0, INT32_MAX)
        self.set(total if total < m else m)

    def reset(self) -> None:
        m = self.max_value()
        if self.gauge >= m and self.overflow > 0:
            carry = min(m, self.overflow)
            self.overflow -= carry
            self.set(carry)
        else:
            self.overflow = 0
            self.set(0)

    def is_full(self) -> bool:
        return self.gauge >= self.max_value()


# ---------------------------------------------------------------------------
# Blessing 0x144df1060 / 0x144df0bb0 / 0x144dec630 / 0x144df2f20
# ---------------------------------------------------------------------------
def drink_blessing_count(counts: dict[int, int], drink_id: int) -> int:
    return int(counts.get(int(drink_id), 0))


def blessed_alcohol(counts: dict[int, int], drink: dict) -> int:
    count = drink_blessing_count(counts, int(drink["drink_id"]))
    applied = int(drink.get("applied_blessing_count", 0))
    shift = max(0, min(min(count, 16) - applied, 16))
    value = i32(int(drink.get("alcohol", 0)))
    for _ in range(shift):
        value = i32(value + value)
    return value


def bless_drink_by_id(
    counts: dict[int, int],
    drink_id: int,
    drinks: Iterable[dict],
    owner_ok: Callable[[dict], bool],
) -> tuple[int, int]:
    """0x144dec630. Returns (updated_drink_count, new_count)."""
    key = int(drink_id)
    old_count = int(counts.get(key, 0))
    if old_count >= 16:
        return 0, old_count
    new_count = old_count + 1
    counts[key] = new_count
    updated = 0
    for drink in drinks:
        if int(drink["drink_id"]) != key or not owner_ok(drink):
            continue
        if int(drink.get("flags", 0)) & 0x10200000:
            continue
        if bool(drink.get("skip_applied", False)):
            continue
        cap = min(new_count, 16)
        old_applied = int(drink.get("applied_blessing_count", 0))
        if old_applied >= cap:
            continue
        value = i32(int(drink.get("alcohol", 0)))
        for _ in range(cap - old_applied):
            value = i32(value + value)
            value = max(-99, min(99, value))
        drink["alcohol"] = value
        drink["applied_blessing_count"] = cap
        updated += 1
    return updated, new_count


# ---------------------------------------------------------------------------
# Cost scaling 0x144decd20 and cost formulas 0x144df0840/940/1400/0c30
# ---------------------------------------------------------------------------
def cost_scaler(value: int, multiplier_b: float, multiplier_c: float) -> int:
    """0x144decd20 CostScaler.

    Native ABI: xmm0 = double value, xmm1 = float32 b (priceScale), xmm2 =
    float32 c (multiplier).  Both invalid-input fallbacks load the float at
    0x146926338 = 1.0f (not 0.9 for c), and the clamp is the double at
    0x14695a190 = 2147483647.0 (not 600000000).
    """
    b = f32(float(multiplier_b))
    c = f32(float(multiplier_c))
    if not math.isfinite(b) or b < 0.0:
        b = 1.0
    if not math.isfinite(c) or c < 0.0:
        c = 1.0
    product = (b * float(value)) * c
    # SSE floor + minsd(2147483647.0) + maxsd(0.0) + cvttsd2si.
    if math.isnan(product):
        return INT32_MAX
    if math.isinf(product):
        return INT32_MAX if product > 0 else 0
    result = math.floor(product)
    if not (result < 2147483647.0):
        result = 2147483647.0
    if not (result > 0.0):
        result = 0.0
    return int(result)


def current_alcohol_max(round_fam_alcohol_max: Optional[int],
                        difficulty_multiplier: float) -> int:
    """0x144df0df0 GetCurrentFamAlcoholMax."""
    if round_fam_alcohol_max is None:
        return 12
    mult = f32(float(difficulty_multiplier))
    if not math.isfinite(mult) or mult < 0.0:
        mult = 1.0
    base = int(round_fam_alcohol_max)
    # xmm1 = (cvtps2pd(mult) + cvtps2pd(mult)) * cvtdq2pd(base) - 0.5
    shifted = (float(mult) + float(mult)) * float(base) - 0.5
    # cvtsd2si r64 (round-to-nearest-even); NaN/out-of-range -> INT64_MIN.
    if (math.isnan(shifted) or shifted < -9223372036854775808.0
            or shifted >= 9223372036854775808.0):
        rounded = -9223372036854775808
    else:
        rounded = int(round(shifted))
    rounded >>= 1  # sar rax,1
    if rounded < 1:
        return 1
    return i32(rounded)


def fam_rule_change_cost(
    *,
    has_combo_or_partner: bool,
    combo_cost_cached: int,
    level_has_combos: bool,
    combo_cost_lookup: int,
    change_count: int,
    base_change_cost: int,
    price_scale: float,
    fam_rule_change_mult: float,
) -> int:
    """0x144df1400."""
    if has_combo_or_partner and level_has_combos:
        cost = combo_cost_lookup if combo_cost_cached == -1 else combo_cost_cached
        return cost_scaler(max(cost, 0), price_scale, fam_rule_change_mult)
    base = max(int(base_change_cost), 0)
    count = max(int(change_count) + 1, 0)
    return cost_scaler(count * base, price_scale, fam_rule_change_mult)


def reroll_cost(
    *,
    base_cost: int,
    change_count: int,
    cache_epoch: int,
    current_epoch: int,
    cached_max: int,
    free_count: int,
    price_scale: float,
    reroll_mult: float,
) -> tuple[int, int, int]:
    """0x144df0c30. Returns (cost, new_cached_epoch, new_cached_max)."""
    base = max(int(base_cost), 0)
    count = max(int(change_count), 0)
    if cache_epoch == current_epoch and count >= cached_max:
        # Native 0x144df0c67..0x144df0c87 jge path skips both cache stores:
        # +0x670 (cached max) stays at cached_max (erratum D1, p87 agent-11).
        delta = count - cached_max
        new_max = cached_max
    else:
        delta = 0
        new_max = count
    effective = max(delta - max(int(free_count), 0), 0)
    cost = cost_scaler(effective * base, price_scale, reroll_mult)
    return cost, current_epoch, new_max


# ---------------------------------------------------------------------------
# Skill selection wrapper 0x144df6c00 / selector 0x144df6270
# ---------------------------------------------------------------------------
def select_skill(
    *,
    items: list[dict],
    combos: list[dict],
    unlocked_drinks: list[dict],
    fam_alcohol: int,
    fam_alcohol_max: int,
    diff: dict,
    force_combo_attempt: bool = False,
    rand15_combo: int = 0,
    rand15_single: int = 0,
    rng_state: Optional[int] = None,
) -> dict:
    """Pure-data subset of 0x144df6270.

    Item dicts: id, enabled, cutin_category, weight, weight_scaling, change_cost,
    required_fam_alcohol_percent, required_unlocked_special_drink_count,
    required_unlocked_drink_ids.
    Combo dicts: b_random_pair, item, partner, weight, weight_scaling,
    change_cost; item/partner are item dicts.
    diff: ignore_ids (set), item_weight_mult {item_id: mult}, combo_weight_mult
    {item_id: mult}, combo_chance (level FamSkillComboBaseChance).
    """
    ignore_ids = set(diff.get("ignore_ids", set()))
    item_mult = diff.get("item_weight_mult", {})
    combo_mult = diff.get("combo_weight_mult", {})

    def eligible_for(item: dict) -> bool:
        return eligible(
            item,
            unlocked_drinks,
            fam_alcohol,
            fam_alcohol_max,
            ignore_alcohol_condition=int(item["id"]) in ignore_ids,
        )

    def item_weight_multiplier(item: dict) -> float:
        return f32(float(item_mult.get(int(item["id"]), 1.0)))

    def combo_weight_multiplier(item: dict) -> float:
        return f32(float(combo_mult.get(int(item["id"]), 1.0)))

    singles = []
    for item in items:
        w = f32(float(item.get("weight", 0.0)))
        if not math.isfinite(w) or w <= 0.0:
            continue
        if not item.get("enabled", True):
            continue
        if not eligible_for(item):
            continue
        scaled = f32(weight_scaling(int(item.get("weight_scaling", 0)), fam_alcohol, fam_alcohol_max) * w)
        if not math.isfinite(scaled) or scaled < 0.0:
            scaled = 0.0
        singles.append((item, scaled))

    def try_combo():
        entries = []
        for combo in combos:
            combo_w = f32(float(combo.get("weight", 0.0)))
            mode = int(combo.get("weight_scaling", 0))
            scale = weight_scaling(mode, fam_alcohol, fam_alcohol_max)
            w = f32(combo_w * scale)
            if not math.isfinite(w) or w <= 0.0:
                continue
            if combo.get("b_random_pair", False):
                if len(singles) < 2:
                    continue
                entries.append({"random_pair": True, "weight": w})
                continue
            item = combo["item"]
            partner = combo.get("partner")
            if not item.get("enabled", True) or not eligible_for(item):
                continue
            if partner is not None:
                if not partner.get("enabled", True) or partner is item or not eligible_for(partner):
                    continue
            # 0x144df35a0 arg7 flag skips combos without partner in forced mode;
            # caller only sets it for re-roll while a combo is active.
            if force_combo_attempt and partner is None:
                continue
            m_item = float(item_weight_multiplier(item)) * (
                float(combo_weight_multiplier(partner)) if partner is not None else 1.0
            )
            w = f32(w * f32(f32(item_weight_multiplier(item)) * (f32(combo_weight_multiplier(partner)) if partner is not None else 1.0)))
            entries.append({"random_pair": False, "item": item, "partner": partner, "weight": w, "change_cost": int(combo.get("change_cost", -1))})
        if not entries:
            return None
        # Random-pair entries are expanded with two deterministic picks; the
        # native code tries up to 32 pair draws with predicate 0x144ded3f0.
        def choose_weighted(entries_list, rand15):
            return weighted_pick(
                entries_list,
                [e["weight"] for e in entries_list],
                diff_weight_fn=lambda _e: 1.0,
                rng_state=None,
                rand15=rand15,
            )[0]
        chosen = choose_weighted(entries, rand15_combo)
        if chosen is None:
            return None
        if not chosen["random_pair"]:
            return {
                "item": chosen["item"],
                "partner": chosen["partner"],
                "is_combo": True,
                "combo_cost": chosen["change_cost"],
            }
        if len(singles) < 2:
            return None
        picked = []
        for idx in range(2):
            pick, _ = weighted_pick(
                [s[0] for s in singles],
                [s[1] for s in singles],
                diff_weight_fn=lambda _it: 1.0,
                rng_state=None,
                rand15=rand15_single + idx,
            )
            picked.append(pick)
        if picked[0] is None or picked[1] is None or picked[0] is picked[1]:
            return None
        return {"item": picked[0], "partner": picked[1], "is_combo": True, "combo_cost": -1}

    def single_pick():
        if not singles:
            return None
        pick, _ = weighted_pick(
            [s[0] for s in singles],
            [s[1] for s in singles],
            diff_weight_fn=lambda _it: 1.0,
            rng_state=None,
            rand15=rand15_single,
        )
        return pick

    # Combo attempt gate from 0x144df6270.
    try_combo_now = force_combo_attempt
    if not try_combo_now and singles and combos and diff.get("combo_chance", 0.0) > 0.0:
        chance = f32(min(max(f32(float(diff["combo_chance"])), 0.0), 1.0))
        if fam_alcohol_max > 0:
            ratio = f32(min(max(f32(f32(float(fam_alcohol)) / f32(float(fam_alcohol_max))), 0.0), 1.0))
        else:
            ratio = 0.0
        chance = f32(chance * ratio)
        if chance > 0.0:
            roll = f32(f32(rand15_combo & 0x7FFF) * f32(1.0 / 32768.0))
            if chance > roll:  # succeeds when roll < chance
                try_combo_now = True
    if try_combo_now:
        picked = try_combo()
        if picked is not None:
            return picked
    item = single_pick()
    return {"item": item, "partner": None, "is_combo": False, "combo_cost": -1}
