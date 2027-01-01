#!/usr/bin/env python3
"""Independent Python oracle for the p16 Fam runtime conformance vectors.

Task p16 helper slice (agent-59).  Stdlib only.  This module deliberately does
NOT import tools/gameplay/fam_runtime_model.py: every function is re-derived
from the recovered p08 dossier semantics and the native instruction bytes
checked by tools/gameplay/p16_agent59_fam_native_evidence.py.  Floating point
widths are modelled explicitly with struct pack/unpack at every C++ float step.

Two families of edge behaviour are modelled where the current dossier/C++
runtime and the native executable disagree (agent-32 owns the fix):

  * run_* functions   -> current agent-15 runtime / dossier semantics;
  * native_* helpers  -> shipping exe semantics (0x144df0df0, 0x144decd20).

For every other function the two are identical (the vector generator asserts
this and only marks known_open where native_expect != expect).
"""
from __future__ import annotations

import math
import struct

INT32_MAX = 0x7FFFFFFF
INT32_MIN = -0x80000000
F32_NAN_BITS = 0x7FC00000
F32_INF_BITS = 0x7F800000
F32_NEG_INF_BITS = 0xFF800000


def f32(value: float) -> float:
    value = float(value)
    try:
        return struct.unpack("<f", struct.pack("<f", value))[0]
    except OverflowError:
        # C++ static_cast<float> of a finite double outside float range -> inf.
        return math.copysign(math.inf, value)


def f32_bits(value: float) -> int:
    return struct.unpack("<I", struct.pack("<f", float(value)))[0]


def _bits_int(bits) -> int:
    return int(bits, 0) if isinstance(bits, str) else int(bits)


def bits_f32(bits) -> float:
    return struct.unpack("<f", struct.pack("<I", _bits_int(bits) & 0xFFFFFFFF))[0]


def bits_f64(bits) -> float:
    return struct.unpack("<d", struct.pack("<Q", _bits_int(bits) & 0xFFFFFFFFFFFFFFFF))[0]


def f64_bits(value: float) -> int:
    return struct.unpack("<Q", struct.pack("<d", float(value)))[0]


def hex32(value: int) -> str:
    return f"0x{int(value) & 0xFFFFFFFF:08x}"


def hex64(value: int) -> str:
    return f"0x{int(value) & 0xFFFFFFFFFFFFFFFF:016x}"


def wrap_i32(value: int) -> int:
    value = int(value) & 0xFFFFFFFF
    return value - 0x100000000 if value & 0x80000000 else value


def fbits(value: float) -> str:
    return hex32(f32_bits(f32(value)))


# ---------------------------------------------------------------------------
# Eligibility (0x144dcda50 / 0x144dce0f0)
# ---------------------------------------------------------------------------
def eligible_inner(item: dict, drinks: list[dict]) -> bool:
    req_special = int(item.get("required_unlocked_special_drink_count", 0))
    req_ids = [int(x) for x in item.get("required_unlocked_drink_ids", [])]
    if req_special <= 0 and not req_ids:
        return True
    if req_special > 0:
        seen = set()
        for d in drinks:
            if (bool(d.get("enabled", True)) and bool(d.get("is_special", False))
                    and not bool(d.get("draw_only_by_transform", False))):
                seen.add(int(d["drink_id"]))
        if len(seen) < req_special:
            return False
    if req_ids:
        present = {int(d["drink_id"]) for d in drinks}
        if any(x not in present for x in req_ids):
            return False
    return True


def eligible(item: dict, drinks: list[dict], alcohol: int, alcohol_max: int,
             ignore: bool = False) -> bool:
    if not eligible_inner(item, drinks):
        return False
    req_pct = int(item.get("required_fam_alcohol_percent", 0))
    if ignore or req_pct <= 0:
        return True
    if alcohol_max <= 0:
        return False
    return int(alcohol) * 100 >= req_pct * int(alcohol_max)


# ---------------------------------------------------------------------------
# Weight scaling (0x144ded240)
# ---------------------------------------------------------------------------
def weight_scaling(mode: int, alcohol: int, alcohol_max: int) -> float:
    masked = int(mode) & 0xFF
    if masked == 0:
        return 1.0
    if masked == 1:
        if alcohol_max <= 0:
            return 0.0
        ratio = f32(f32(float(alcohol)) / f32(float(alcohol_max)))
        return f32(max(0.0, min(ratio, 1.0)))
    if masked == 2:
        if alcohol_max <= 0:
            return 1.0
        return 2.0 if int(alcohol) * 2 >= int(alcohol_max) else 1.0
    return 1.0


# ---------------------------------------------------------------------------
# RNG + weighted picker (0x144df3e30)
# ---------------------------------------------------------------------------
def rng_state_next(state: int) -> tuple[int, float]:
    u = int(state) & 0xFFFFFFFF
    s = (u * 0x0BB38435 + 0x3619636B) & 0xFFFFFFFF
    unit = f32(bits_f32((s >> 9) | 0x3F800000) - 1.0)
    return wrap_i32(s), unit


def weighted_pick(raw_weights_bits: list[int], mult_bits: list[int],
                  rng_state: int | None, rand15: int | None) -> dict:
    n = len(raw_weights_bits)
    raw = [bits_f32(b) for b in raw_weights_bits]
    mults = [bits_f32(b) for b in mult_bits]
    scaled = [0.0] * n
    sum_raw = 0.0
    sum_scaled = 0.0
    for i in range(n):
        wf = raw[i]
        sum_raw = f32(sum_raw + wf)
        m = mults[i] if i < len(mults) else 1.0
        eff = f32(wf * m)
        scaled[i] = eff
        sum_scaled = f32(sum_scaled + eff)
    if sum_scaled > 0.0:
        weights = scaled
        total = sum_scaled
    elif sum_raw > 0.0:
        weights = raw
        total = sum_raw
    else:
        return {"found": False, "index": 0, "rng_state": 0 if rng_state is None else rng_state}
    new_state = 0 if rng_state is None else int(rng_state)
    if rng_state is not None:
        new_state, unit = rng_state_next(rng_state)
        roll = f32(unit * total)
    else:
        r15 = 0 if rand15 is None else int(rand15)
        roll = f32(f32(f32(float(r15 & 0x7FFF)) * f32(1.0 / 32768.0)) * total)
    cumulative = 0.0
    for i, w in enumerate(weights):
        if w > 0.0:
            cumulative = f32(cumulative + w)
            if roll <= cumulative:
                return {"found": True, "index": i, "rng_state": new_state}
    return {"found": False, "index": 0, "rng_state": new_state}


# ---------------------------------------------------------------------------
# Category combiner (0x144dce340)
# ---------------------------------------------------------------------------
def combine_categories(cats: list[int | None]) -> int:
    stored: list[int] = []
    non_null = 0
    for c in cats:
        if c is None:
            continue
        non_null += 1
        if len(stored) < 2:
            stored.append(int(c) & 0xFF)
    while len(stored) < 2:
        stored.append(0)
    a, b = stored
    if non_null >= 2 and ((a == 0) != (b == 0)):
        return 0
    lo, hi = (a, b) if a <= b else (b, a)
    if lo == 0:
        return hi if hi in (1, 2, 3) else 0
    if lo == 1:
        if hi == 1:
            return 4
        return 5 if hi == 2 else 6
    if lo == 2:
        return 7 if hi == 2 else 8
    return 9


# ---------------------------------------------------------------------------
# Comparators (0x144d61630 / 0x14448d300) + cut-in conditions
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


def cutin_script_branch(computed_category: int) -> str:
    return "fullscreen_movie" if compare_op(0, computed_category, 0) else "in_scene_cutin"


# ---------------------------------------------------------------------------
# Gauge (0x144df1650 / 1660 / 2790 / 71f0 / 0x144deb110 / 0x144df5cd0)
# ---------------------------------------------------------------------------
def run_gauge(init: dict, ops: list[dict]) -> dict:
    gauge = int(init.get("gauge", 0))
    overflow = int(init.get("overflow", 0))
    max_field = int(init.get("max_field", 3))
    broadcasts: list[list[int]] = []

    def max_value() -> int:
        return max_field if max_field > 1 else 1

    def set_value(value: int) -> None:
        nonlocal gauge
        m = max_value()
        clamped = max(0, min(value, m))
        if clamped != gauge:
            gauge = clamped
            broadcasts.append([gauge, m])

    for op in ops:
        name = op["op"]
        if name == "set":
            set_value(int(op["value"]))
        elif name == "add":
            delta = int(op["value"])
            if delta <= 0:
                continue
            m = max_value()
            total = gauge + overflow + delta
            diff = total - m
            if diff < 0:
                overflow = 0
            elif diff > INT32_MAX:
                overflow = INT32_MAX
            else:
                overflow = diff
            set_value(total if total < m else m)
        elif name == "reset":
            m = max_value()
            if gauge >= m and overflow > 0:
                carry = min(m, overflow)
                overflow -= carry
                set_value(carry)
            else:
                overflow = 0
                set_value(0)
        else:
            raise ValueError(f"unknown gauge op {name!r}")
    return {
        "gauge": gauge, "overflow": overflow, "max": max_value(),
        "is_full": gauge >= max_value(), "broadcasts": broadcasts,
    }


# ---------------------------------------------------------------------------
# Blessing (0x144df1060 / 0x144df0bb0 / 0x144dec630)
# ---------------------------------------------------------------------------
def blessed_alcohol(counts: dict[int, int], drink: dict) -> int:
    count = int(counts.get(int(drink["drink_id"]), 0))
    applied = int(drink.get("applied", 0))
    shift = min(count, 16) - applied
    shift = max(0, min(shift, 16))
    value = wrap_i32(int(drink.get("alcohol", 0)))
    for _ in range(shift):
        value = wrap_i32(value + value)
    return value


def bless_drink(counts: dict[int, int], drink_id: int, drinks: list[dict],
                owner_id: int = 7) -> dict:
    counts = {int(k): int(v) for k, v in counts.items()}
    drinks = [dict(d) for d in drinks]
    old_count = counts.get(drink_id, 0)
    if old_count >= 16:
        return {"updated": 0, "new_count": old_count,
                "counts": [[k, counts[k]] for k in sorted(counts)],
                "drinks": [[d["drink_id"], d["alcohol"], d["applied"], d["owner_id"]] for d in drinks]}
    new_count = old_count + 1
    counts[drink_id] = new_count
    updated = 0
    for drink in drinks:
        if int(drink["drink_id"]) != drink_id:
            continue
        if int(drink.get("owner_id", 7)) != owner_id:
            continue
        if int(drink.get("flags", 0)) & 0x10200000:
            continue
        if bool(drink.get("skip_applied", False)):
            continue
        cap = min(new_count, 16)
        old_applied = int(drink.get("applied", 0))
        if old_applied >= cap:
            continue
        value = wrap_i32(int(drink["alcohol"]))
        for _ in range(cap - old_applied):
            value = wrap_i32(value + value)
            value = max(-99, min(99, value))
        drink["alcohol"] = value
        drink["applied"] = cap
        updated += 1
    return {"updated": updated, "new_count": new_count,
            "counts": [[k, counts[k]] for k in sorted(counts)],
            "drinks": [[d["drink_id"], d["alcohol"], d["applied"], d["owner_id"]] for d in drinks]}


# ---------------------------------------------------------------------------
# Current (dossier/agent-15) cost scaler, change cost, reroll cost
# ---------------------------------------------------------------------------
def run_cost_scaler(value: int, b_bits: int, c_bits: int) -> int:
    b = bits_f64(b_bits)
    c = bits_f64(c_bits)
    if not math.isfinite(b) or b < 0.0:
        b = 1.0
    if not math.isfinite(c) or c < 0.0:
        c = 0.9
    product = b * float(value) * c
    if not math.isfinite(product):
        result = 0.0 if product < 0.0 else 600000000.0
    else:
        result = float(math.floor(product))
    if result < 0.0:
        result = 0.0
    if result > 600000000.0:
        result = 600000000.0
    return wrap_i32(int(result))


def run_change_cost(a: dict) -> int:
    if bool(a["has_combo_or_partner"]) and bool(a["level_has_combos"]):
        cost = int(a["combo_cost_lookup"]) if int(a["combo_cost_cached"]) == -1 else int(a["combo_cost_cached"])
        return run_cost_scaler(max(cost, 0), int(a["price_scale_bits"], 16), int(a["fam_rule_change_mult_bits"], 16))
    base = max(int(a["base_change_cost"]), 0)
    count = max(int(a["change_count"]) + 1, 0)
    return run_cost_scaler(count * base, int(a["price_scale_bits"], 16), int(a["fam_rule_change_mult_bits"], 16))


def run_reroll_cost(a: dict) -> dict:
    base = max(int(a["base_cost"]), 0)
    count = max(int(a["change_count"]), 0)
    if int(a["cache_epoch"]) == int(a["current_epoch"]) and count >= int(a["cached_max"]):
        # Native 0x144df0c30 jge path (0x144df0c77) skips both cache stores:
        # +0x670 cached max stays unchanged (p87 agent-11 D1 erratum).
        delta = count - int(a["cached_max"])
        new_max = int(a["cached_max"])
    else:
        delta = 0
        new_max = count
    effective = max(delta - max(int(a["free_count"]), 0), 0)
    cost = run_cost_scaler(effective * base, int(a["price_scale_bits"], 16), int(a["reroll_mult_bits"], 16))
    return {"cost": cost, "cached_epoch": int(a["current_epoch"]), "cached_max": new_max}


# ---------------------------------------------------------------------------
# Native cost scaler (0x144decd20) and native current alcohol max (0x144df0df0)
# ---------------------------------------------------------------------------
def native_cost_scaler(value: int, b_bits: int, c_bits: int) -> int:
    # Native inputs arrive in xmm1/xmm2 as float32 (cvtss2sd at function entry).
    b = f32(bits_f64(b_bits))
    c = f32(bits_f64(c_bits))
    if not math.isfinite(b) or b < 0.0:
        b = 1.0
    if not math.isfinite(c) or c < 0.0:
        c = 1.0
    prod = (float(b) * float(value)) * float(c)
    if not math.isfinite(prod):
        floor_val = 0 if prod < 0.0 else 2147483647.0
    else:
        floor_val = math.floor(prod)
    clamped = min(max(float(floor_val), 0.0), 2147483647.0)
    return int(clamped)


def run_alcohol_max(round_max: int | None, mult_bits: int) -> int | None:
    """Current agent-15 fam_current_alcohol_max (llround half away, INT_MAX clamp)."""
    if round_max is None:
        return 12
    mult = bits_f32(mult_bits)
    product = f32(float(round_max)) * mult
    if not math.isfinite(product):
        # std::llround has unspecified/domain-error behaviour on NaN/Inf;
        # record no dossier expectation so the harness classifies any
        # non-native result as a known open divergence instead of guessing.
        return None
    rounded = math.floor(product + 0.5) if product >= 0.0 else math.ceil(product - 0.5)
    if rounded < 1:
        return 1
    if rounded > INT32_MAX:
        return INT32_MAX
    return int(rounded)


def native_alcohol_max(round_max: int | None, mult_bits: int) -> int:
    """0x144df0df0: max(1, cvtsd2si(RNE)((2*mult)*M - 0.5) >> 1) low 32 bits."""
    if round_max is None:
        return 12
    mult = bits_f32(mult_bits)
    if not math.isfinite(mult) or mult < 0.0:
        mult = 1.0
    raw = (2.0 * float(mult)) * float(round_max) - 0.5
    # Python round() on a finite float is round-half-to-even (MXCSR default).
    n = int(round(raw))
    q = n >> 1
    if q < 1:
        q = 1
    return wrap_i32(q)


# ---------------------------------------------------------------------------
# Skill selector (0x144df6270 / 0x144df35a0 / 0x144df6f00 wrapper)
# ---------------------------------------------------------------------------
def run_selector(a: dict) -> dict:
    items = a["items"]
    combos = a["combos"]
    drinks = a["drinks"]
    alcohol = int(a["fam_alcohol"])
    alcohol_max = int(a["fam_alcohol_max"])
    diff = a["diff"]
    params = a["params"]
    ignore_ids = set(int(x) for x in diff.get("ignore_ids", []))
    item_mult = {int(k): bits_f32(v) for k, v in diff.get("item_weight_mult", [])}
    combo_mult = {int(k): bits_f32(v) for k, v in diff.get("combo_weight_mult", [])}

    def eligible_for(item: dict) -> bool:
        return eligible(item, drinks, alcohol, alcohol_max, int(item["id"]) in ignore_ids)

    singles: list[tuple[int, float]] = []
    for idx, item in enumerate(items):
        w = bits_f32(item["weight_bits"])
        if not math.isfinite(w) or w <= 0.0:
            continue
        if not bool(item.get("enabled", True)):
            continue
        if not eligible_for(item):
            continue
        scaled = f32(weight_scaling(int(item.get("weight_scaling", 0)), alcohol, alcohol_max) * w)
        if not math.isfinite(scaled) or scaled < 0.0:
            scaled = 0.0
        singles.append((idx, scaled))

    def pick_index(weights: list[float], rand15: int) -> int:
        pick = weighted_pick([f32_bits(w) for w in weights],
                             [0x3F800000] * len(weights), None, rand15)
        return pick["index"] if pick["found"] else -1

    def try_combo() -> dict | None:
        entries = []
        # First pass: build explicit/random entries in original combo order.
        raw_entries = []
        for combo in combos:
            combo_w = bits_f32(combo["weight_bits"])
            scale = weight_scaling(int(combo.get("weight_scaling", 0)), alcohol, alcohol_max)
            w = f32(combo_w * scale)
            if not math.isfinite(w) or w <= 0.0:
                continue
            if bool(combo.get("b_random_pair", False)):
                if len(singles) < 2:
                    continue
                raw_entries.append({"random_pair": True, "weight": w})
                continue
            item_idx = int(combo.get("item_index", -1))
            if item_idx < 0 or item_idx >= len(items):
                continue
            item = items[item_idx]
            if not bool(item.get("enabled", True)) or not eligible_for(item):
                continue
            partner_idx = int(combo.get("partner_index", -1))
            has_partner = partner_idx >= 0
            partner = None
            if has_partner:
                if partner_idx >= len(items):
                    continue
                partner = items[partner_idx]
                if not bool(partner.get("enabled", True)) or partner_idx == item_idx or not eligible_for(partner):
                    continue
            if bool(params.get("force_combo_attempt", False)) and not has_partner:
                continue
            im = item_mult.get(int(item["id"]), 1.0)
            inner = im
            if has_partner:
                inner = f32(im * combo_mult.get(int(partner["id"]), 1.0))
            raw_entries.append({"random_pair": False, "item_index": item_idx,
                                "partner_index": partner_idx, "has_partner": has_partner,
                                "weight": f32(w * inner), "change_cost": int(combo.get("change_cost", -1))})
        entries = raw_entries
        if not entries:
            return None
        weights = [e["weight"] for e in entries]
        chosen = pick_index(weights, int(params.get("rand15_combo", 0)))
        if chosen < 0:
            return None
        e = entries[chosen]
        if not e["random_pair"]:
            return {"item_id": items[e["item_index"]]["id"],
                    "partner_id": items[e["partner_index"]]["id"] if e["has_partner"] else None,
                    "is_combo": True, "combo_cost": e["change_cost"]}
        if len(singles) < 2:
            return None
        picked = []
        for k in range(2):
            weights = [s[1] for s in singles]
            p = pick_index(weights, int(params.get("rand15_single", 0)) + k)
            if p < 0:
                return None
            picked.append(singles[p][0])
        if picked[0] == picked[1]:
            return None
        return {"item_id": items[picked[0]]["id"], "partner_id": items[picked[1]]["id"],
                "is_combo": True, "combo_cost": -1}

    def single_pick():
        if not singles:
            return None
        weights = [s[1] for s in singles]
        chosen = pick_index(weights, int(params.get("rand15_single", 0)))
        if chosen < 0:
            return None
        return items[singles[chosen][0]]["id"]

    force = bool(params.get("force_combo_attempt", False))
    try_combo_now = force
    diff_chance = float(diff.get("combo_chance", 0.0))
    if not try_combo_now and singles and combos and diff_chance > 0.0:
        chance = f32(min(max(f32(diff_chance), 0.0), 1.0))
        ratio = 0.0
        if alcohol_max > 0:
            ratio = f32(f32(float(alcohol)) / f32(float(alcohol_max)))
            ratio = f32(min(max(ratio, 0.0), 1.0))
        chance = f32(chance * ratio)
        if chance > 0.0:
            roll = f32(f32(float(int(params.get("rand15_combo", 0)) & 0x7FFF)) * f32(1.0 / 32768.0))
            if chance > roll:
                try_combo_now = True
    if try_combo_now:
        picked = try_combo()
        if picked is not None:
            return picked
    return {"item_id": single_pick(), "partner_id": None, "is_combo": False, "combo_cost": -1}
