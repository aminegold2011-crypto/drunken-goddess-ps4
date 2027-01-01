#!/usr/bin/env python3
"""p16 agent-51: independent search/collection conformance driver.

Verification-only helper slice (owner p16, agent-60).  This tool does NOT
modify or import the C++ search runtime.  It provides:

  1. --audit-corpus: strict audit of the committed p06 311-vector corpus
     (analysis/gameplay/p06_search_rules_vectors.json): schema, canonical
     sha256, units/runners, duplicate ids, evidence pins and full
     re-derivation through the committed p06 oracle; plus an independent
     cross-check of every overlapping rule against this tool's own model.
  2. --audit-native: strict audit of the frozen copy of agent-50's 40 native
     Unicorn-observed vectors (analysis/gameplay/p16_agent51_native_vectors.json)
     against a third, independent Python implementation of the recovered
     native rules (acquire 17, eligibility 14, draw 7, build 2), the recorded
     native LCG sequence, and the D01-D12 divergence table.
  3. --check-extra / --emit-extra: regenerate and/or verify the spec-derived
     edge/tie/rounding vector supplement
     (analysis/gameplay/p16_agent51_extra_vectors.json).
  4. --cross-check-oracle: cross-check the independent model against the p06
     oracle reference functions on the overlapping extra vectors.
  5. --harness <exe>: execute the thin C++ JSONL conformance harness
     (tests/gameplay/p16_agent51_search_conformance.cpp, which calls agent-1's
     recovered native_* search runtime API) over the frozen 40 native vectors
     plus the extra vectors and compare every output with strict JSON
     semantics.
  6. --input-jsonl <file>: replay a previously captured harness transcript.
  7. --selftest: negative controls for the strict comparator, the independent
     model and the frozen native vectors.

Exit codes: 0 pass, 1 mismatch/audit failure, 2 usage/IO error.
Pure stdlib; no network calls.  Never reads or references the iOS port.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
P06_ORACLE_REL = Path("tools/gameplay/p06_search_rules_oracle.py")
P06_VECTORS_REL = Path("analysis/gameplay/p06_search_rules_vectors.json")
P06_DOC_REL = Path("docs/gameplay/search_rules_recovered.md")
NATIVE_VECTORS_REL = Path("analysis/gameplay/p16_agent51_native_vectors.json")
EXTRA_VECTORS_REL = Path("analysis/gameplay/p16_agent51_extra_vectors.json")

P06_SCHEMA = "dgps4.gameplay.p06_search_rules_vectors/1"
P06_VECTOR_COUNT = 311
P06_DISK_SHA256 = "c88d61b3b294c4959b9135150f4f3df66415d7613ac53076b7901821f10c6d61"
P06_UNITS = {
    "U01": 7, "U02": 32, "U03": 2, "U04": 21, "U05": 5, "U06": 4,
    "U07": 30, "U08": 24, "U09": 21, "U10": 26, "U11": 5, "U12": 5,
    "U13": 23, "U14": 7, "U15": 10, "U16": 10, "U17": 35, "U18": 16,
    "U19": 6, "U20": 9, "U21": 13,
}
NATIVE_SCHEMA = "dgps4.p06_agent50_conformance_vectors/1"
NATIVE_DISK_SHA256 = "37ca583c5883b50a3f07b7d7bbbba0c8e1467c49e20e33cd51e366844112a55f"
NATIVE_SOURCE_COMMIT = "002849f"
NATIVE_SOURCE_BRANCH = "agent-50/help-p06"
NATIVE_COUNTS = {"acquire": 17, "eligibility": 14, "draw": 7, "build": 2, "total": 40, "divergence_cases": 12}
EXTRA_SCHEMA = "dgps4.gameplay.p16_agent51_extra_vectors/1"

INT_MAX = 2147483647
MASK32 = 0xFFFFFFFF
LCG_MUL = 0x0BB38435
LCG_ADD = 0x3619636B
RECENT_CAP = 5
NONFINITE_MARKERS = {
    "__Infinity__": float("inf"),
    "__NegInfinity__": float("-inf"),
    "__NaN__": float("nan"),
}
JSON_FLOAT_TO_MARKER = {float("inf"): "__Infinity__", float("-inf"): "__NegInfinity__"}


class ToolError(Exception):
    pass


# ---------------------------------------------------------------------------
# JSON / number helpers
# ---------------------------------------------------------------------------

def f32(value: float) -> float:
    return struct.unpack("<f", struct.pack("<f", float(value)))[0]


def f32_hex(value: float) -> str:
    return struct.pack("<f", float(value)).hex()


def to_wire(obj: Any) -> Any:
    """Convert Python values to strict-JSON wire values (non-finite -> marker)."""
    if isinstance(obj, float):
        if math.isnan(obj):
            return "__NaN__"
        if math.isinf(obj):
            return JSON_FLOAT_TO_MARKER[obj]
        return obj
    if isinstance(obj, dict):
        return {str(k): to_wire(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_wire(v) for v in obj]
    if isinstance(obj, bool) or obj is None or isinstance(obj, (int, str)):
        return obj
    raise ToolError(f"cannot serialize {type(obj).__name__} to wire JSON")


def wire_number(value: Any, default: float = 0.0) -> float:
    """Read a number that may be a non-finite marker string."""
    if value is None:
        return default
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        if value in NONFINITE_MARKERS:
            return NONFINITE_MARKERS[value]
        try:
            return float(value)
        except ValueError as exc:
            raise ToolError(f"bad numeric value {value!r}") from exc
    raise ToolError(f"bad numeric type {type(value).__name__}")


def as_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return len(value) > 0
    return default


def as_int(value: Any, default: int = 0) -> int:
    if value is None:
        return default
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str):
        return int(value, 0)
    raise ToolError(f"bad integer type {type(value).__name__}")


def parse_id_key(text: str) -> int:
    return int(str(text), 0)


def trunc_div(a: int, b: int) -> int:
    """C/C++ signed integer division truncates toward zero."""
    if b == 0:
        raise ZeroDivisionError("integer division by zero")
    q = abs(a) // abs(b)
    return -q if (a < 0) != (b < 0) else q


def clamp_int(value: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, value))


def canonical_sha256(obj: Any) -> str:
    """Stable hash used in audit reports (sorted keys, compact separators)."""
    text = json.dumps(to_wire(obj), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Independent Python model of the recovered native rules (p06 evidence)
# Written from the recovered descriptions in docs/gameplay/search_rules_recovered.md
# (U01/U02/U04/U09) and the native API contract; it shares no code with
# tools/gameplay/p06_search_rules_oracle.py or agent-50's helper script.
# ---------------------------------------------------------------------------

class NativeLcg:
    """Draw RNG: state' = state*0xBB38435 + 0x3619636B; index via f32 frac."""

    def __init__(self, seed: int):
        self.state = int(seed) & MASK32

    def index(self, bound: int) -> int:
        n = int(bound)
        if n <= 0:
            raise ToolError("rng.index requires bound > 0")
        self.state = (self.state * LCG_MUL + LCG_ADD) & MASK32
        bits = (self.state >> 9) | 0x3F800000
        unit = f32(struct.unpack("<f", struct.pack("<I", bits))[0] - 1.0)
        scaled = f32(unit * f32(float(n)))
        idx = int(scaled)  # truncation toward zero; frac is in [0, 1)
        return n - 1 if idx >= n else idx


def model_required_coin(field: int, multiplier: Any) -> int:
    rate = wire_number(multiplier, 1.0)
    if not math.isfinite(rate) or rate < 0.0:
        rate = 1.0
    base = max(0, int(field))
    product = float(base) * rate  # double multiply, floor, clamp to [0, INT_MAX]
    if not math.isfinite(product):
        return INT_MAX
    floored = math.floor(product)
    if floored <= 0:
        return 0
    if floored >= INT_MAX:
        return INT_MAX
    return int(floored)


def gate_suppresses_from_hex(hex_text: str) -> bool:
    raw = bytes.fromhex(str(hex_text or ""))
    if len(raw) < 52:
        raw = raw + b"\x00" * (52 - len(raw))
    f0 = struct.unpack("<f", raw[0:4])[0]
    d4, d8, d12, d16 = struct.unpack("<iiii", raw[4:20])
    d48 = struct.unpack("<i", raw[48:52])[0]
    # 0x144e36370: near 1.0f, +4/+8/+0xc == 0, +0x10 <= 0, +0x30 == 0.
    # Epsilon constant not extracted; vectors stay far from the boundary.
    return abs(float(f0) - 1.0) <= 1e-6 and d4 == 0 and d8 == 0 and d12 == 0 and d16 <= 0 and d48 == 0


def model_acquire(inputs: Dict[str, Any]) -> Dict[str, Any]:
    soul_present = as_bool(inputs.get("soul_present"), True)
    soul_enabled = as_bool(inputs.get("soul_enabled"), True)
    category = as_int(inputs.get("soul_category"), 0)
    acquired_before = as_int(inputs.get("acquired_count_before"), 0)
    required_field = as_int(inputs.get("required_coin_field"), 0)
    multiplier = inputs.get("multiplier", 1.0)
    coins_before = as_int(inputs.get("coins_before"), 0)
    soul_id = as_int(inputs.get("soul_id"), 0)
    recent_before = [as_int(v) for v in (inputs.get("recent_before") or [])]
    gate_hex = inputs.get("gate_bytes_hex", "")
    out: Dict[str, Any] = {
        "ok": False,
        "coins_after": coins_before,
        "required_coin": 0,
        "map_count_after": 0,
        "recent_ids_after": [],
        "spawn_ids_after": [],
        "broadcast_calls": 0,
        "set_coin_calls": [],
    }
    if not soul_present or not soul_enabled:
        return out
    # Category 1 is the unique category; all others reject a positive count.
    if category != 1 and acquired_before > 0:
        return out
    required = model_required_coin(required_field, multiplier)
    if coins_before < required:
        return out
    out["ok"] = True
    out["required_coin"] = required
    out["coins_after"] = coins_before - required
    out["map_count_after"] = acquired_before + 1
    recent = recent_before + [soul_id]
    if len(recent) > RECENT_CAP:
        recent = recent[-RECENT_CAP:]
    out["recent_ids_after"] = recent
    if not gate_suppresses_from_hex(gate_hex):
        out["spawn_ids_after"] = [soul_id]
    out["broadcast_calls"] = 1
    if required > 0:
        out["set_coin_calls"] = [{
            "old": coins_before,
            "arg": out["coins_after"],
            "new": out["coins_after"],
        }]
    return out


def model_eligibility(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """Recovered 0x144e2f600 eligibility (C02/B01 closed by agent-46).

    Mirrors the host wrapper in src/gameplay/search_collection.cpp:
    * final_level_flag (and is_challenge_mode) is the recovered 0x144e0c540
      challenge/final-level predicate: when progress is present it skips
      normal level/stage/phase/special-drink gates and the RequiredTipID gate,
      but rejects when AcquireEffect.GrantKeyItems.Num() != 0.
    * RequiredUnlockedSpecialDrinkCount (+0x124; legacy challenge_gate alias
      means == 1) compares against the 0x144dcdac0 distinct-special counter
      over unlocked drinks; challenge_gate_blocked is retired (always false).
    * RequiredSoulIDs applies on both normal and challenge paths.
    """
    obj = inputs.get("object") or {}
    counts = inputs.get("required_soul_counts") or {}
    if not isinstance(counts, dict):
        counts = {}
    acquired_value = as_int(inputs.get("acquired_value"), 0)
    level = as_int(inputs.get("level"), 0)
    phase = as_int(inputs.get("phase"), 0)
    progress_present = as_bool(inputs.get("progress_present"), True)
    challenge_mode = progress_present and (
        as_bool(inputs.get("is_challenge_mode"), False)
        or as_bool(inputs.get("final_level_flag"), False))
    flag_satisfied = as_bool(inputs.get("flag_satisfied"), False)
    enabled = as_bool(obj.get("enabled"), True)
    category = as_int(obj.get("category"), 0)
    min_level = as_int(obj.get("min_level"), 0)
    stage_list = [as_int(v) for v in (obj.get("stage_list") or [])]
    min_phase = as_int(obj.get("min_phase"), 0)
    required_ids = [as_int(v) for v in (obj.get("required_soul_ids") or [])]
    required_flag = as_bool(obj.get("required_flag"), False)
    required_tip_id = as_int(obj.get("required_tip_id"), 0)
    final_gate = as_bool(obj.get("final_gate"), False)
    grant_key_items_num = as_int(obj.get("grant_key_items_num"), 0)
    if grant_key_items_num == 0 and final_gate:
        grant_key_items_num = 1
    challenge_gate = as_bool(obj.get("challenge_gate"), False)
    required_special = as_int(
        obj.get("required_unlocked_special_drink_count"), 0)
    if required_special == 0 and challenge_gate:
        required_special = 1
    out = {"return_al": 0, "challenge_gate_blocked": False}
    if not enabled:
        return out
    if category != 1 and acquired_value > 0:
        return out
    challenge_shortcut = False
    if challenge_mode:
        if grant_key_items_num != 0:
            return out
        challenge_shortcut = True
    if not challenge_shortcut:
        if level < min_level:
            return out
        if stage_list and level not in stage_list:
            return out
        if phase < min_phase:
            return out
        if required_special > 0:
            if not progress_present:
                return out
            drinks = inputs.get("unlocked_drinks") or []
            distinct = set()
            for drink in drinks:
                if not isinstance(drink, dict):
                    continue
                if not as_bool(drink.get("enabled"), True):
                    continue
                if not as_bool(drink.get("is_special"), True):
                    continue
                if as_bool(drink.get("draw_only_by_transform"), False):
                    continue
                distinct.add(as_int(drink.get("id_lo",
                                             drink.get("drink_id", 0)), 0)
                             & 0xFFFFFFFF)
            if len(distinct) < required_special:
                return out
    count_map = {parse_id_key(k): as_int(v) for k, v in counts.items()}
    for rid in required_ids:
        if count_map.get(rid, 0) < 1:
            return out
    if not challenge_shortcut:
        if (required_tip_id != 0 or required_flag) and not progress_present:
            return out
        if (required_tip_id != 0 or required_flag) and not flag_satisfied:
            return out
    out["return_al"] = 1
    return out


def normalize_draw_spot(spot: Dict[str, Any]) -> Dict[str, Any]:
    sid = spot.get("id")
    if sid is None:
        sid = spot.get("obj_id", 0)
    return {
        "id": as_int(sid, 0),
        "category": as_int(spot.get("category"), 0),
        "weight": as_int(spot.get("weight"), 0),
        "group_key": as_int(spot.get("group_key"), 0),
        "mode": as_int(spot.get("mode"), 0),
        "enabled": as_bool(spot.get("enabled"), True),
        "min_level": as_int(spot.get("min_level"), 0),
        "min_phase": as_int(spot.get("min_phase"), 0),
        "final_gate": as_bool(spot.get("final_gate"), False),
        "required_flag": as_bool(spot.get("required_flag"), False),
        "challenge_gate": as_bool(spot.get("challenge_gate"), False),
        "stage_list": [as_int(v) for v in (spot.get("stage_list") or [])],
        "appearon_flag": as_int(spot.get("appearon_flag"), 0),
        "appearon": [as_int(v) & 0xFF for v in (spot.get("appearon") or [])],
        "acquired_count": as_int(spot.get("acquired_count"), 0),
    }


def draw_eligibility(spot: Dict[str, Any], inp: Dict[str, Any]) -> bool:
    obj = {
        "enabled": spot["enabled"],
        "category": spot["category"],
        "min_level": spot["min_level"],
        "stage_list": spot["stage_list"],
        "min_phase": spot["min_phase"],
        "required_soul_ids": [],
        "required_flag": spot["required_flag"],
        "final_gate": spot["final_gate"],
        "challenge_gate": spot["challenge_gate"],
    }
    res = model_eligibility({
        "object": obj,
        "level": as_int(inp.get("level"), 0),
        "phase": as_int(inp.get("phase"), 0),
        "final_level_flag": as_bool(inp.get("final_level_flag"), False),
        "flag_satisfied": as_bool(inp.get("flag_satisfied"), False),
        "acquired_value": spot["acquired_count"],
        "required_soul_counts": {},
    })
    return res["return_al"] == 1


def model_draw(inputs: Dict[str, Any]) -> Dict[str, Any]:
    seed = inputs.get("rand_value", inputs.get("seed_state", 0))
    rng = NativeLcg(as_int(seed, 0))
    param3 = as_int(inputs.get("param3_byte"), 0) & 0xFF
    level_data = inputs.get("level_data") or {}
    level_bytes_raw = [as_int(v) & 0xFF for v in (level_data.get("bytes") or [])]
    spots = [normalize_draw_spot(s) for s in (inputs.get("spots") or [])]
    records: List[Dict[str, int]] = []
    assigned: set[int] = set()

    # Pass 1: AppearOn selection runs for every param3 value.
    for spot in spots:
        if not spot["appearon"]:
            continue
        accepted = (spot["mode"] in (1, 2)) if param3 == 0 else (spot["mode"] in (0, 2))
        if not accepted:
            continue
        distinct: List[int] = []
        for raw in spot["appearon"]:
            if raw != 0 and raw not in distinct:
                distinct.append(raw)
        if not distinct:
            continue
        choice = distinct[0] if len(distinct) == 1 else distinct[rng.index(len(distinct))]
        records.append({"byte": choice, "id": spot["id"]})
        assigned.add(choice)

    if param3 == 0:
        return {"records": records, "final_state": rng.state}

    # Pass 2: filtered level bytes, forward Fisher-Yates, category pools.
    items: List[int] = []
    for raw in level_bytes_raw:
        if raw == 0 or raw in assigned or raw in items:
            continue
        items.append(raw)
    n = len(items)
    for i in range(max(0, n - 1)):
        j = i + rng.index(n - i)
        items[i], items[j] = items[j], items[i]
    limit = max(0, min(as_int(level_data.get("limit"), 0), n))
    cap = clamp_int(as_int(level_data.get("weight_cap"), 0), 0, 100)
    pool_a: List[int] = []
    pool_b: List[int] = []
    for idx, spot in enumerate(spots):
        if spot["appearon_flag"] != 0:
            continue
        if spot["appearon"]:
            continue
        if spot["weight"] <= 0:
            continue
        if spot["mode"] not in (0, 2):
            continue
        if not draw_eligibility(spot, inputs):
            continue
        (pool_a if spot["category"] == 0 else pool_b).append(idx)

    for slot in range(limit):
        if not pool_a and not pool_b:
            break
        roll = rng.index(100)
        want_a = roll < cap
        if not pool_a:
            choose_a = False
        elif not pool_b:
            choose_a = True
        else:
            choose_a = want_a
        if choose_a:
            groups: List[Dict[str, Any]] = []
            key_to_group: Dict[int, int] = {}
            for spot_idx in pool_a:
                key = spots[spot_idx]["group_key"]
                if key == 0:
                    groups.append({"members": [spot_idx]})
                elif key in key_to_group:
                    groups[key_to_group[key]]["members"].append(spot_idx)
                else:
                    key_to_group[key] = len(groups)
                    groups.append({"members": [spot_idx]})
            weights = [max(spots[i]["weight"] for i in g["members"]) for g in groups]
            total = sum(weights)
            group_roll = rng.index(total)
            accum = 0
            chosen_group = len(groups) - 1
            for gi, weight in enumerate(weights):
                accum += weight
                if group_roll < accum:
                    chosen_group = gi
                    break
            members = groups[chosen_group]["members"]
            member_idx = rng.index(len(members))
            chosen = members[member_idx % len(members)]
            pool_a.remove(chosen)
        else:
            weights_b = [max(0, spots[i]["weight"]) for i in pool_b]
            total = sum(weights_b)
            pick_roll = rng.index(total)
            accum = 0
            chosen_pos = len(pool_b) - 1
            for pos, weight in enumerate(weights_b):
                accum += weight
                if pick_roll < accum:
                    chosen_pos = pos
                    break
            chosen = pool_b.pop(chosen_pos)
        records.append({"byte": items[slot], "id": spots[chosen]["id"]})
    return {"records": records, "final_state": rng.state}


def model_build(inputs: Dict[str, Any], slot_values: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    draw = model_draw(inputs)
    raw_slots = slot_values if slot_values is not None else (inputs.get("slot_values") or {})
    mapped_lookup: Dict[int, int] = {}
    for k, v in raw_slots.items():
        key = int(str(k), 0) if isinstance(k, str) else int(k)
        if isinstance(v, str):
            val = int(v, 0)
        elif isinstance(v, dict):
            val = as_int(v.get("value"), 0)
        else:
            val = as_int(v, 0)
        mapped_lookup[key] = val & 0xFFFFFFFFFFFFFFFF
    mapped = []
    for rec in draw["records"]:
        value = mapped_lookup.get(rec["id"])
        if value is not None and value != 0:
            mapped.append(value)
    return {
        "records": draw["records"],
        "mapped_values": mapped,
        "final_state": draw["final_state"],
        "rand_calls": 1,
        "seed_pair_equal": True,
    }


def model_on_update_alcohol(inputs: Dict[str, Any]) -> Dict[str, Any]:
    alcohol = as_int(inputs.get("alcohol_current", inputs.get("alcohol_current_124", 0)), 0)
    denominator = as_int(inputs.get("denominator", inputs.get("denominator_208", 5)), 5)
    rule_max = as_int(inputs.get("max_search_count", 4), 4)
    current = as_int(inputs.get("current_search_count", rule_max), rule_max)
    flag_1f2 = as_bool(inputs.get("flag_1f2"), False)
    flag_213 = as_bool(inputs.get("flag_213"), False)
    drinker_ready = as_bool(inputs.get("drinker_ready"), True)
    out = {
        "skipped": False, "changed": False, "max_changed": False, "current_changed": False,
        "old_max": rule_max, "new_max": rule_max, "old_current": current, "new_current": current,
    }
    if flag_1f2 or flag_213 or not drinker_ready or denominator == 0:
        out["skipped"] = True
        return out
    value = trunc_div(alcohol, denominator) + 1
    if value < 1:
        value = 1
    if value > rule_max:
        value = rule_max
    out["new_max"] = value
    out["new_current"] = value
    out["max_changed"] = value != rule_max
    out["current_changed"] = value != current
    out["changed"] = out["max_changed"] or out["current_changed"]
    return out


def model_reduce(inputs: Dict[str, Any]) -> Dict[str, Any]:
    current = as_int(inputs.get("current_search_count", 0), 0)
    skip = as_bool(inputs.get("skip_next_cost_reduction"), False)
    if skip:
        return {"skipped": True, "changed": False, "old_current": current,
                "new_current": current, "skip_flag_after": False}
    nxt = current - 1
    return {"skipped": False, "changed": True, "old_current": current,
            "new_current": nxt, "skip_flag_after": False}


def model_clear(inputs: Dict[str, Any]) -> Dict[str, Any]:
    current = as_int(inputs.get("current_search_count", 0), 0)
    if current <= 0:
        return {"skipped": True, "changed": False, "exhausted_changed": False,
                "old_current": current, "new_current": current}
    return {"skipped": False, "changed": True, "exhausted_changed": True,
            "old_current": current, "new_current": 0}


def model_can_resume(inputs: Dict[str, Any]) -> Dict[str, Any]:
    present = as_bool(inputs.get("save_present"), False)
    version = as_int(inputs.get("save_version"), 0)
    in_progress = as_bool(inputs.get("in_progress"), False)
    return {"can_resume": bool(present and version >= 7 and in_progress)}


def model_dispatch(group: str, inputs: Dict[str, Any]) -> Dict[str, Any]:
    if group == "required_coin":
        return {"required_coin": model_required_coin(
            as_int(inputs.get("required_coin_field"), 0), inputs.get("multiplier", 1.0))}
    if group == "acquire":
        return model_acquire(inputs)
    if group == "eligibility":
        return model_eligibility(inputs)
    if group == "draw":
        return model_draw(inputs)
    if group == "build":
        return model_build(inputs)
    if group == "on_update_alcohol":
        return model_on_update_alcohol(inputs)
    if group == "reduce_search_count":
        return model_reduce(inputs)
    if group == "clear_search_count":
        return model_clear(inputs)
    if group == "can_resume_from_save":
        return model_can_resume(inputs)
    raise ToolError(f"unknown vector group {group!r}")


# ---------------------------------------------------------------------------
# Strict JSON comparator
# ---------------------------------------------------------------------------

def compare_values(actual: Any, expected: Any, path: str = "$") -> List[str]:
    """Strict comparison with expected-subset object semantics.

    * dict: every key present in expected must exist in actual and match
      recursively (actual may carry additional diagnostic keys);
    * list: identical length and element order;
    * bool is distinct from int (True != 1);
    * numbers compare exactly (int/float numeric equality allowed, no epsilon);
    * strings/null compare by exact value and type.
    """
    diffs: List[str] = []
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return [f"{path}: expected object, got {type(actual).__name__}"]
        for key in sorted(expected.keys()):
            child = f"{path}.{key}"
            if key not in actual:
                diffs.append(f"{child}: missing (expected {expected[key]!r})")
            else:
                diffs.extend(compare_values(actual[key], expected[key], child))
        return diffs
    if isinstance(expected, list):
        if not isinstance(actual, list):
            return [f"{path}: expected array, got {type(actual).__name__}"]
        if len(actual) != len(expected):
            return [f"{path}: length {len(actual)} != expected {len(expected)} "
                    f"(actual={actual!r} expected={expected!r})"]
        for i, (a, e) in enumerate(zip(actual, expected)):
            diffs.extend(compare_values(a, e, f"{path}[{i}]"))
        return diffs
    if isinstance(expected, bool) or expected is None or isinstance(expected, str):
        if type(actual) is not type(expected) or actual != expected:
            diffs.append(f"{path}: {actual!r} != expected {expected!r}")
        return diffs
    if isinstance(expected, (int, float)):
        if isinstance(actual, bool) or not isinstance(actual, (int, float)):
            diffs.append(f"{path}: {actual!r} (type {type(actual).__name__}) != expected {expected!r}")
        elif isinstance(expected, float) or isinstance(actual, float):
            if not (float(actual) == float(expected)):
                diffs.append(f"{path}: {actual!r} != expected {expected!r}")
        elif int(actual) != int(expected):
            diffs.append(f"{path}: {actual!r} != expected {expected!r}")
        return diffs
    if actual != expected:
        diffs.append(f"{path}: {actual!r} != expected {expected!r}")
    return diffs


# ---------------------------------------------------------------------------
# Audit helpers
# ---------------------------------------------------------------------------

def load_json_file(path: Path) -> Any:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ToolError(f"cannot read {path}: {exc}") from exc
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ToolError(f"invalid JSON in {path}: {exc}") from exc


def load_oracle(root: Path):
    oracle_path = root / P06_ORACLE_REL
    if not oracle_path.is_file():
        raise ToolError(f"missing p06 oracle: {oracle_path}")
    spec = importlib.util.spec_from_file_location("p16_agent51_p06_oracle", oracle_path)
    if spec is None or spec.loader is None:
        raise ToolError(f"cannot import p06 oracle: {oracle_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _p06_gate_hex(gate: Optional[Dict[str, Any]]) -> str:
    if not gate:
        # p06 oracle default_spot_gate(None) is False -> spawn appended.
        return gate_hex(f0=0.0)
    f0 = f32(gate.get("f32", 0.0))
    d4 = as_int(gate.get("d4", 0))
    d8 = as_int(gate.get("d8", 0))
    d12 = as_int(gate.get("dc", 0))
    d16 = as_int(gate.get("d10", 0))
    d48 = as_int(gate.get("d30", 0))
    return (struct.pack("<f", f0) + struct.pack("<iiii", d4, d8, d12, d16)
            + b"\x00" * 28 + struct.pack("<i", d48)).hex()


def cross_check_p06_vector(vec: Dict[str, Any]) -> Tuple[int, List[str]]:
    """Independently recompute selected p06 vector fields via the agent-51 model."""
    rule = vec["rule"]
    inp = vec["input"]
    exp = vec["expected"]
    model_out: Dict[str, Any] = {}
    compared = 0
    if rule == "can_resume_from_save":
        out = model_can_resume({
            "save_present": inp["save"], "save_version": inp["save_plus_28"],
            "in_progress": as_bool(inp["save_plus_280"]),
        })
        model_out = {"can_resume": out["can_resume"]}
        compared = 1
        return compared, compare_values(exp, model_out["can_resume"])
    if rule == "lcg_next":
        seed = as_int(inp["seed"])
        new_state = (seed * LCG_MUL + LCG_ADD) & MASK32
        bits = (new_state >> 9) | 0x3F800000
        frac = f32(struct.unpack("<f", struct.pack("<I", bits))[0] - 1.0)
        idx = int(f32(frac * f32(100.0)))
        if idx >= 100:
            idx = 99
        big_endian_bits = struct.pack(">f", frac).hex()
        return 3, compare_values(
            {"seed": exp["seed"], "index_100": exp["index_100"], "frac_bits": exp["frac_bits"]},
            {"seed": new_state, "index_100": idx, "frac_bits": big_endian_bits})
    if rule == "mode_accepts":
        got = (as_int(inp["mode"]) in (0, 2)) if as_bool(inp["param3_nonzero"]) else (as_int(inp["mode"]) in (1, 2))
        return 1, compare_values(exp, got)
    if rule == "pass1_select_byte":
        distinct = []
        for raw in inp["distinct"]:
            b = as_int(raw) & 0xFF
            if b != 0 and b not in distinct:
                distinct.append(b)
        seed = as_int(inp["seed"])
        rng = NativeLcg(seed)
        if not distinct:
            got = {"seed": seed, "byte": None, "consumed": False}
        elif len(distinct) == 1:
            got = {"seed": seed, "byte": distinct[0], "consumed": False}
        else:
            b = distinct[rng.index(len(distinct))]
            got = {"seed": rng.state, "byte": b, "consumed": True}
        return 3, compare_values(exp, got)
    if rule == "fisher_yates_forward":
        items = list(inp["items"])
        rng = NativeLcg(as_int(inp["seed"]))
        steps = []
        n = len(items)
        for i in range(max(0, n - 1)):
            j = i + rng.index(n - i)
            items[i], items[j] = items[j], items[i]
            steps.append([i, j])
        return 3, compare_values(exp, {"seed": rng.state, "items": items, "steps": steps})
    if rule == "pick_grouped":
        cands = inp["candidates"]
        groups: List[Dict[str, Any]] = []
        by_key: Dict[int, int] = {}
        for c in cands:
            key = as_int(c.get("group_key", 0))
            if key != 0 and key in by_key:
                groups[by_key[key]]["members"].append(c)
            else:
                if key != 0:
                    by_key[key] = len(groups)
                groups.append({"members": [c]})
        rng = NativeLcg(as_int(inp["seed"]))
        weights = [max(as_int(m["weight"]) for m in g["members"]) for g in groups]
        total = sum(weights)
        group_roll = rng.index(total)
        accum = 0
        gidx = len(groups) - 1
        for gi, w in enumerate(weights):
            accum += w
            if group_roll < accum:
                gidx = gi
                break
        step1 = rng.state
        members = groups[gidx]["members"]
        midx = rng.index(len(members))
        got = {"seed": rng.state, "picked_id": members[midx]["id"], "group_index": gidx,
               "member_index": midx, "group_roll": group_roll, "group_total": total, "step1": step1}
        return 6, compare_values(exp, got)
    if rule == "pick_weighted":
        cands = inp["candidates"]
        weights = [max(0, as_int(c["weight"])) for c in cands]
        total = sum(weights)
        rng = NativeLcg(as_int(inp["seed"]))
        roll = rng.index(total)
        accum = 0
        picked = cands[-1]["id"]
        for c, w in zip(cands, weights):
            accum += w
            if roll < accum:
                picked = c["id"]
                break
        return 4, compare_values(exp, {"picked_id": picked, "roll": roll,
                                       "seed": rng.state, "total": total})
    if rule == "slot_choice":
        cap = clamp_int(as_int(inp["cap"]), 0, 100)
        a = as_bool(inp["a_nonempty"])
        b = as_bool(inp["b_nonempty"])
        rng = NativeLcg(as_int(inp["seed"]))
        roll = rng.index(100)
        if roll < cap:
            cat = "A" if a else ("B" if b else None)
        else:
            cat = "B" if b else ("A" if a else None)
        return 3, compare_values(exp, {"category": cat, "roll": roll, "seed": rng.state})
    if rule == "draw_record_hex":
        return 1, compare_values(exp, struct.pack("<B3xQ", as_int(inp["spot_byte"]) & 0xFF,
                                                 as_int(inp["spot_id"]) & 0xFFFFFFFFFFFFFFFF).hex())
    if rule == "required_coin":
        mult = inp.get("mult")
        if isinstance(mult, str) and mult == "None":
            mult = None
        got = model_required_coin(as_int(inp["base"]), mult)
        return 1, compare_values(exp, got)
    if rule == "soul_eligibility":
        soul = inp["soul"]
        ctx = inp["ctx"]
        acquired = ctx.get("acquired") or {}
        id_map: Dict[str, int] = {}
        def numeric_id(name: Any) -> int:
            key = str(name)
            if key not in id_map:
                id_map[key] = len(id_map) + 1
            return id_map[key]
        soul_id = soul.get("id", "self")
        obj = {
            "enabled": as_bool(soul.get("enabled"), True),
            "category": 1 if as_bool(soul.get("unique"), False) else 0,
            "min_level": as_int(soul.get("min_level", 0)),
            "stage_list": [as_int(v) for v in (soul.get("allowed_levels") or [])],
            "min_phase": as_int(soul.get("min_phase", 0)),
            "required_soul_ids": [numeric_id(rid) for rid in (soul.get("required_souls") or [])],
            "required_flag": as_bool(soul.get("required_flag", False)),
            "final_gate": as_int(soul.get("final_level_flag", 0)) != 0,
            "challenge_gate": False,
        }
        counts = {str(numeric_id(k)): as_int(v) for k, v in acquired.items()}
        got = model_eligibility({
            "object": obj,
            "level": as_int(ctx.get("level", 0)),
            "phase": as_int(ctx.get("phase", 0)),
            "acquired_value": as_int(acquired.get(soul_id, 0)),
            "final_level_flag": as_bool(ctx.get("has_final_level_flag"), False),
            "flag_satisfied": as_bool(ctx.get("final_flag"), False),
            "required_soul_counts": counts,
        })
        return 1, compare_values(exp, got["return_al"] == 1)
    if rule == "acquire_soul":
        soul = inp.get("soul")
        state = inp.get("state")
        progress = inp.get("progress")
        if soul is None:
            return 1, compare_values(exp["result"]["ok"], False)
        sid = soul.get("id", 0)
        acquired_state = (state or {}).get("acquired", {})
        got = model_acquire({
            "soul_present": True,
            "soul_enabled": as_bool(soul.get("enabled"), True),
            "soul_category": 1 if as_bool(soul.get("unique"), False) else 0,
            "acquired_count_before": as_int(acquired_state.get(sid, 0)),
            "required_coin_field": as_int(soul.get("base_coin", 0)),
            "multiplier": (progress or {}).get("rate"),
            "coins_before": as_int((progress or {}).get("coins", 0)),
            "soul_id": sid if isinstance(sid, int) else 0,
            "recent_before": [v if isinstance(v, int) else 0 for v in (state or {}).get("recent", [])],
            "gate_bytes_hex": _p06_gate_hex(soul.get("spawn_gate")),
        })
        result = exp["result"]
        after = exp["after"]
        diffs: List[str] = []
        if got["ok"] != result["ok"]:
            diffs.append(f"ok {got['ok']} != {result['ok']}")
        if got["ok"]:
            if got["required_coin"] != result.get("required"):
                diffs.append(f"required {got['required_coin']} != {result.get('required')}")
            if got["coins_after"] != after["progress"]["coins"]:
                diffs.append(f"coins {got['coins_after']} != {after['progress']['coins']}")
            if (state or {}).get("spawn") is not None and len(got["spawn_ids_after"]) != len(after["state"]["spawn"]):
                diffs.append(f"spawn len {len(got['spawn_ids_after'])} != {len(after['state']['spawn'])}")
            if isinstance(sid, int) and got["map_count_after"] != after["state"]["acquired"].get(sid):
                diffs.append(f"map count {got['map_count_after']} != {after['state']['acquired'].get(sid)}")
        return 2, diffs
    if rule == "on_update_alcohol":
        old = inp.get("old")
        if as_int(inp.get("max_204", 0)) < 1:
            return 0, []  # boundary outside pinned max>=1 range
        got = model_on_update_alcohol({
            "alcohol_current": inp["alcohol_current_124"],
            "denominator": inp["denominator_208"],
            "max_search_count": inp["max_204"],
            "current_search_count": inp["max_204"] if old is None else old,
        })
        diffs = compare_values(exp["value"], got["new_current"])
        if old is not None:
            diffs += compare_values(exp["changed"], got["current_changed"])
        return (2 if old is not None else 1), diffs
    if rule == "reduce_search_count":
        got = model_reduce({"current_search_count": inp["count"],
                            "skip_next_cost_reduction": inp["skip_flag"] != 0})
        got_map = {"count": got["new_current"],
                   "skip_flag": 1 if got["skip_flag_after"] else 0,
                   "touched": not got["skipped"], "broadcast": not got["skipped"]}
        return 4, compare_values(got_map, {k: exp[k] for k in got_map})
    if rule == "is_can_search":
        return 1, compare_values(exp, as_int(inp["count"]) > 0)
    if rule == "force_end_search":
        got = model_clear({"current_search_count": inp["count"]})
        return 1, compare_values(exp["count"], got["new_current"])
    if rule == "save_search_count_clamp":
        return 1, compare_values(exp, clamp_int(as_int(inp["sum"]), 0, 5))
    return 0, []


def audit_corpus(root: Path) -> Dict[str, Any]:
    failures: List[str] = []
    vectors_path = root / P06_VECTORS_REL
    oracle_path = root / P06_ORACLE_REL
    doc_path = root / P06_DOC_REL
    if not vectors_path.is_file():
        raise ToolError(f"missing {vectors_path}")
    raw = vectors_path.read_bytes()
    disk_sha = hashlib.sha256(raw).hexdigest()
    if disk_sha != P06_DISK_SHA256:
        failures.append(f"disk sha256 {disk_sha} != expected {P06_DISK_SHA256}")
    if not oracle_path.is_file():
        failures.append(f"missing oracle {oracle_path}")
    if not doc_path.is_file():
        failures.append(f"missing recovered rules doc {doc_path}")
    doc = load_json_file(vectors_path)
    if doc.get("schema") != P06_SCHEMA:
        failures.append(f"schema {doc.get('schema')!r} != {P06_SCHEMA!r}")
    vectors = doc.get("vectors")
    if not isinstance(vectors, list):
        failures.append("vectors is not a list")
        vectors = []
    if doc.get("vector_count") != P06_VECTOR_COUNT or len(vectors) != P06_VECTOR_COUNT:
        failures.append(f"vector_count {doc.get('vector_count')} / len {len(vectors)} != {P06_VECTOR_COUNT}")
    if doc.get("vectors_by_u") != P06_UNITS:
        failures.append("vectors_by_u does not match expected unit map")
    ids: Dict[str, int] = {}
    rules: Dict[str, int] = {}
    by_u: Dict[str, int] = {}
    for i, vec in enumerate(vectors):
        if not isinstance(vec, dict):
            failures.append(f"vector[{i}] is not an object")
            continue
        vid = vec.get("id")
        if not isinstance(vid, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", vid):
            failures.append(f"vector[{i}] bad id {vid!r}")
            continue
        ids[vid] = ids.get(vid, 0) + 1
        u = vec.get("u")
        rule = vec.get("rule")
        if not isinstance(u, str) or not isinstance(rule, str):
            failures.append(f"{vid}: missing u/rule")
            continue
        by_u[u] = by_u.get(u, 0) + 1
        rules[rule] = rules.get(rule, 0) + 1
        if "input" not in vec or "expected" not in vec:
            failures.append(f"{vid}: missing input/expected")
    dupes = sorted(k for k, n in ids.items() if n != 1)
    if dupes:
        failures.append(f"duplicate vector ids: {dupes[:10]}")
    if by_u != P06_UNITS:
        failures.append(f"by_u mismatch: {by_u}")
    oracle_check = "not-run"
    oracle = None
    try:
        oracle = load_oracle(root)
        generated_doc = oracle.build_document(root)
        generated_text = oracle.dumps(generated_doc)
        disk_text = raw.decode("utf-8")
        if generated_text != disk_text:
            failures.append("p06 oracle build_document output differs from committed file")
        else:
            oracle_check = "canonical-match"
        if not (generated_doc.get("evidence") or {}).get("ok"):
            failures.append("p06 oracle evidence pins did not pass")
    except Exception as exc:  # noqa: BLE001 - report exact failure
        failures.append(f"p06 oracle re-derivation failed: {type(exc).__name__}: {exc}")
    if oracle is not None:
        missing_funcs = sorted({v["rule"] for v in vectors if hasattr(oracle, v["rule"]) is False})
        if missing_funcs:
            failures.append(f"oracle lacks rule functions: {missing_funcs}")
    cross_checked = 0
    cross_vectors = 0
    cross_failures: List[str] = []
    for vec in vectors:
        try:
            compared, diffs = cross_check_p06_vector(vec)
        except Exception as exc:  # noqa: BLE001
            cross_failures.append(f"{vec.get('id')}: translator error {type(exc).__name__}: {exc}")
            continue
        if compared:
            cross_vectors += 1
            cross_checked += compared
            for d in diffs:
                cross_failures.append(f"{vec.get('id')} ({vec.get('rule')}): {d}")
    failures.extend(cross_failures[:20])
    if len(cross_failures) > 20:
        failures.append(f"... and {len(cross_failures) - 20} more cross-check failures")
    return {
        "ok": not failures,
        "failures": failures,
        "stats": {
            "sha256": disk_sha,
            "bytes": len(raw),
            "vector_count": len(vectors),
            "unique_ids": len(ids),
            "rule_count": len(rules),
            "unit_count": len(by_u),
            "oracle_re_derivation": oracle_check,
            "independent_cross_checked_vectors": cross_vectors,
            "independent_cross_checked_assertions": cross_checked,
            "independent_cross_check_failures": len(cross_failures),
        },
    }


def audit_native(root: Path) -> Dict[str, Any]:
    failures: List[str] = []
    path = root / NATIVE_VECTORS_REL
    if not path.is_file():
        raise ToolError(f"missing {path}")
    raw = path.read_bytes()
    disk_sha = hashlib.sha256(raw).hexdigest()
    if disk_sha != NATIVE_DISK_SHA256:
        failures.append(f"frozen native vectors sha256 {disk_sha} != {NATIVE_DISK_SHA256}")
    doc = load_json_file(path)
    if doc.get("schema") != NATIVE_SCHEMA:
        failures.append(f"schema {doc.get('schema')!r} != {NATIVE_SCHEMA!r}")
    if doc.get("task") != "p06" or "agent-50" not in str(doc.get("agent", "")):
        failures.append("unexpected task/agent provenance in frozen native vectors")
    nv = doc.get("native_vectors") or {}
    counts = doc.get("counts") or {}
    if counts != NATIVE_COUNTS:
        failures.append(f"counts {counts} != {NATIVE_COUNTS}")
    model_pass = 0
    model_total = 0
    per_group: Dict[str, int] = {}
    seen_ids: set[str] = set()
    for group in ("acquire", "eligibility", "draw", "build"):
        vecs = nv.get(group)
        if not isinstance(vecs, list):
            failures.append(f"native_vectors.{group} missing/not list")
            continue
        per_group[group] = len(vecs)
        if len(vecs) != NATIVE_COUNTS[group]:
            failures.append(f"native_vectors.{group} count {len(vecs)} != {NATIVE_COUNTS[group]}")
        for vec in vecs:
            model_total += 1
            vid = vec.get("id", "?")
            if vid in seen_ids:
                failures.append(f"duplicate native vector id {vid}")
            seen_ids.add(vid)
            for key in ("description", "entry", "inputs", "expected"):
                if key not in vec:
                    failures.append(f"{vid}: missing {key}")
            try:
                got = model_dispatch(group, vec.get("inputs") or {})
            except Exception as exc:  # noqa: BLE001
                failures.append(f"{vid}: model error {type(exc).__name__}: {exc}")
                continue
            diffs = compare_values(got, vec.get("expected") or {})
            if diffs:
                failures.append(f"{vid}: " + "; ".join(diffs[:5]))
            else:
                model_pass += 1
    rng_info = doc.get("rng_comparison") or {}
    rng_ok = False
    try:
        rng = NativeLcg(as_int(rng_info["seed"]))
        seq = [rng.index(as_int(rng_info["bound"])) for _ in range(as_int(rng_info["count"]))]
        rng_ok = (seq == rng_info.get("native_lcg_sequence")
                  and rng.state == rng_info.get("native_lcg_final_state")
                  and seq != rng_info.get("host_splitmix_sequence"))
        if not rng_ok:
            failures.append("rng_comparison independent sequence/state mismatch")
    except Exception as exc:  # noqa: BLE001
        failures.append(f"rng_comparison malformed: {exc}")
    div = doc.get("divergence_cases") or []
    div_ids = [d.get("id", "") for d in div if isinstance(d, dict)]
    expected_div = [f"D{i:02d}" for i in range(1, 13)]
    if len(div) != 12 or any(not any(did.startswith(prefix) for did in div_ids) for prefix in expected_div):
        failures.append(f"divergence_cases missing/renumbered: {div_ids}")
    for d in div:
        for key in ("id", "severity", "confidence", "title", "native_rule", "host_rule"):
            if not isinstance(d, dict) or key not in d:
                failures.append(f"divergence case malformed at {d.get('id') if isinstance(d, dict) else d}: missing {key}")
                break
    return {
        "ok": not failures,
        "failures": failures,
        "stats": {
            "sha256": disk_sha,
            "bytes": len(raw),
            "source_commit": NATIVE_SOURCE_COMMIT,
            "source_branch": NATIVE_SOURCE_BRANCH,
            "native_vectors": model_total,
            "independent_model_pass": model_pass,
            "per_group": per_group,
            "rng_reference_ok": rng_ok,
            "divergence_cases": len(div),
        },
    }


# ---------------------------------------------------------------------------
# Spec-derived edge/tie/rounding supplement (agent-51)
# ---------------------------------------------------------------------------

def gate_hex(f0: float = 1.0, d4: int = 0, d8: int = 0, d12: int = 0,
             d16: int = 0, d48: int = 0) -> str:
    return (struct.pack("<f", f32(f0)) + struct.pack("<iiii", d4, d8, d12, d16)
            + b"\x00" * 28 + struct.pack("<i", d48)).hex()


def extra_spot(sid: int, category: int = 0, weight: int = 10, group_key: int = 0,
               mode: int = 0, enabled: int = 1, min_level: int = 0, min_phase: int = 0,
               appearon_flag: int = 0, appearon: Optional[List[int]] = None,
               stage_list: Optional[List[int]] = None, acquired_count: int = 0,
               final_gate: int = 0, required_flag: int = 0,
               challenge_gate: int = 0) -> Dict[str, Any]:
    return {
        "id": sid, "category": category, "weight": weight, "group_key": group_key,
        "mode": mode, "enabled": enabled, "min_level": min_level, "min_phase": min_phase,
        "final_gate": final_gate, "required_flag": required_flag,
        "challenge_gate": challenge_gate, "stage_list": stage_list or [],
        "appearon_flag": appearon_flag, "appearon": appearon or [],
        "acquired_count": acquired_count,
    }


def draw_input(seed: int, param3: int, level_data: Dict[str, Any],
               spots: List[Dict[str, Any]], level: int = 5, phase: int = 2,
               final_level_flag: int = 0, flag_satisfied: int = 0) -> Dict[str, Any]:
    return {
        "seed_state": seed & MASK32, "param3_byte": param3 & 0xFF,
        "level": level, "phase": phase,
        "final_level_flag": final_level_flag, "flag_satisfied": flag_satisfied,
        "level_data": level_data, "spots": spots,
    }


def build_extra_vectors() -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []

    def add(group: str, name: str, inputs: Dict[str, Any], description: str,
            expected_override: Optional[Dict[str, Any]] = None,
            confidence: str = "confirmed-spec-derived", blocker: Optional[str] = None) -> None:
        vid = f"a51_{group}_{name}"
        expected = expected_override if expected_override is not None else model_dispatch(group, inputs)
        vec = {
            "id": vid, "group": group, "source": "agent51_spec_derived",
            "confidence": confidence, "description": description,
            "inputs": inputs, "expected": expected,
        }
        if blocker:
            vec["blocker"] = blocker
        out.append(vec)

    # ---- required_coin (rounding, clamps, fallbacks) ----
    rc_cases = [
        ("zero_base", 0, 1.0, "0 * 1.0 -> 0"),
        ("negative_base_clamps_zero", -5, 1.25, "negative base clamps to 0 before multiply"),
        ("floor_49_5", 33, 1.5, "33 * 1.5 = 49.5 floors to 49"),
        ("exact_125", 100, 1.25, "100 * 1.25 exact 125"),
        ("half_1_0_5", 1, 0.5, "1 * 0.5 = 0.5 floors to 0"),
        ("double_1000_0p001", 1000, 0.001, "1000 * 0.001 -> 1 (double product exactly 1.0)"),
        ("almost_one_3_third", 3, 1.0 / 3.0, "3 * (1/3) = 0.9999999999999999 floors to 0"),
        ("almost_one_7_0p1", 7, 0.1, "7 * 0.1 = 0.7000000000000001 floors to 0"),
        ("exact_100_2", 100, 2.0, "100 * 2 = 200"),
        ("intmax_base_1", 2147483647, 1.0, "INT_MAX base identity"),
        ("intmax_clamp_product", 2147483647, 2.0, "product > INT_MAX clamps to INT_MAX"),
        ("pos_inf_fallback", 100, "__Infinity__", "+inf rate falls back to 1.0"),
        ("neg_inf_fallback", 100, "__NegInfinity__", "-inf rate falls back to 1.0"),
        ("nan_fallback", 100, "__NaN__", "NaN rate falls back to 1.0"),
        ("negative_rate_fallback", 100, -1.0, "negative rate falls back to 1.0"),
        ("zero_rate", 100, 0.0, "0.0 rate -> required 0"),
        ("zero_base_nan", 0, "__NaN__", "0 * NaN fallback -> 0"),
        ("just_below_50", 33, 1.4999999999999998, "product 49.499999... floors to 49"),
        ("min_multiplier_one", 7, 1.0, "identity 7"),
    ]
    for name, base, mult, desc in rc_cases:
        add("required_coin", name, {"required_coin_field": base, "multiplier": mult}, desc)

    # ---- acquire (affordability, recent cap, gate bytes, category) ----
    def acq(name: str, desc: str, *, present: bool = True, enabled: int = 1,
            category: int = 0, acquired: int = 0, field: int = 100,
            mult: Any = 1.25, coins: int = 200, sid: int = 5001,
            recent: Optional[List[int]] = None, gate: Optional[str] = None) -> None:
        add("acquire", name, {
            "soul_id": sid, "soul_present": present, "soul_enabled": enabled,
            "soul_category": category, "required_coin_field": field,
            "multiplier": mult, "coins_before": coins,
            "acquired_count_before": acquired, "recent_before": recent or [],
            "gate_bytes_hex": gate if gate is not None else gate_hex(),
        }, desc)

    acq("basic_125", "100*1.25=125; 200 coins -> 75; spawn suppressed by default gate")
    acq("exact_boundary", "coins == required (125) succeeds with 0 left", coins=125)
    acq("short_by_one", "coins 124 < required 125 rejects", coins=124)
    acq("zero_required_zero_coins", "required 0 with 0 coins succeeds; no set-coin call",
        field=0, mult=1.0, coins=0)
    acq("zero_required_negative_coins", "required 0 with -1 coins rejects affordability",
        field=0, mult=1.0, coins=-1)
    acq("unique_ignores_acquired", "category 1 ignores acquired_count_before=7; map count 8",
        category=1, acquired=7, field=10, mult=1.0, coins=50)
    acq("nonunique_negative_acquired", "acquired_count_before=-3 is not >0; map count becomes -2",
        acquired=-3, field=10, mult=1.0, coins=50)
    acq("nonunique_acquired_positive", "acquired_count_before=1 rejects", acquired=1,
        field=10, mult=1.0, coins=50)
    acq("recent_keeps_tail_cap5", "recent_before len 5 drops oldest and appends new id",
        field=0, mult=1.0, coins=0, sid=42, recent=[1, 2, 3, 4, 5])
    acq("recent_len7_truncates", "recent_before len 7 keeps last 4 + new id",
        field=0, mult=1.0, coins=0, sid=42, recent=[1, 2, 3, 4, 5, 6, 7])
    acq("recent_short_appends", "recent_before len 3 becomes len 4",
        field=0, mult=1.0, coins=0, sid=42, recent=[8, 9, 10])
    acq("recent_empty", "empty recent becomes [id]", field=0, mult=1.0, coins=0,
        sid=0, recent=[])
    acq("missing_soul", "soul_present false rejects before any state change", present=False)
    acq("disabled_soul", "soul_enabled 0 rejects", enabled=0)
    acq("unique_with_negative_multiplier", "negative rate fallback 1.0; unique with acquired count",
        category=1, acquired=2, field=40, mult=-2.0, coins=100)
    acq("nan_multiplier_fallback", "NaN multiplier falls back to 1.0",
        field=30, mult="__NaN__", coins=30)
    acq("inf_multiplier_fallback", "+inf multiplier falls back to 1.0",
        field=30, mult="__Infinity__", coins=30)
    acq("intmax_required_exact", "required clamps to INT_MAX and coins INT_MAX succeeds",
        field=2147483647, mult=2.0, coins=2147483647)
    acq("intmax_required_short", "required INT_MAX with INT_MAX-1 coins rejects",
        field=2147483647, mult=2.0, coins=2147483646)
    acq("gate_f0_half_appends", "f0=0.5 fails 1.0 tolerance -> spawn appended",
        field=0, mult=1.0, coins=0, gate=gate_hex(f0=0.5))
    acq("gate_f0_zero_appends", "f0=0.0 -> append", field=0, mult=1.0, coins=0,
        gate=gate_hex(f0=0.0))
    acq("gate_f0_negative_appends", "f0=-1.0 -> append", field=0, mult=1.0, coins=0,
        gate=gate_hex(f0=-1.0))
    acq("gate_d4_nonzero_appends", "d4=1 -> append", field=0, mult=1.0, coins=0,
        gate=gate_hex(d4=1))
    acq("gate_d8_nonzero_appends", "d8=1 -> append", field=0, mult=1.0, coins=0,
        gate=gate_hex(d8=1))
    acq("gate_d12_nonzero_appends", "d12=1 -> append", field=0, mult=1.0, coins=0,
        gate=gate_hex(d12=1))
    acq("gate_d16_positive_appends", "d16=1 violates <=0 -> append", field=0, mult=1.0,
        coins=0, gate=gate_hex(d16=1))
    acq("gate_d16_negative_suppresses", "d16=-1 satisfies <=0 -> suppress", field=0,
        mult=1.0, coins=0, gate=gate_hex(d16=-1))
    acq("gate_d48_nonzero_appends", "d48=1 -> append", field=0, mult=1.0, coins=0,
        gate=gate_hex(d48=1))

    # ---- eligibility (predicate order/boundaries) ----
    def elig(name: str, desc: str, *, level: int = 1, phase: int = 0,
             acquired: int = 0, final_level_flag: int = 0, flag_satisfied: int = 0,
             counts: Optional[Dict[str, int]] = None, **obj_overrides: Any) -> None:
        obj = {
            "enabled": 1, "category": 0, "min_level": 1, "stage_list": [],
            "min_phase": 0, "required_soul_ids": [], "required_flag": 0,
            "final_gate": 0, "challenge_gate": 0,
        }
        obj.update(obj_overrides)
        add("eligibility", name, {
            "level": level, "phase": phase, "acquired_value": acquired,
            "final_level_flag": final_level_flag, "flag_satisfied": flag_satisfied,
            "object": obj, "required_soul_counts": counts or {},
        }, desc)

    elig("base_pass", "all gates pass")
    elig("enabled_zero", "disabled rejects", enabled=0)
    elig("category1_acquired_ignored", "unique category ignores acquired_value=5",
         category=1, acquired=5)
    elig("category2_acquired_pos", "only category 1 is unique; category 2 acquired=5 rejects",
         category=2, acquired=5)
    elig("acquired_negative_passes", "negative acquired count is not >0", category=0, acquired=-2)
    elig("acquired_zero_passes", "zero acquired count passes", category=0, acquired=0)
    elig("level_below_min", "level 0 < min 1 rejects", level=0, min_level=1)
    elig("level_equal_min", "level 1 == min 1 passes", level=1, min_level=1)
    elig("level_above_min", "level 5 >= min 1 passes", level=5, min_level=1)
    elig("stage_list_match", "level 2 in [2,4] passes", level=2, stage_list=[2, 4])
    elig("stage_list_miss", "level 3 not in [2,4] rejects", level=3, stage_list=[2, 4])
    elig("stage_list_empty_ignored", "empty stage list imposes no level restriction",
         level=99, min_level=1, stage_list=[])
    elig("phase_below_min", "phase 0 < min_phase 2 rejects", phase=0, min_phase=2)
    elig("phase_equal_min", "phase 2 == min_phase 2 passes", phase=2, min_phase=2)
    elig("phase_above_min", "phase 3 > min_phase 2 passes", phase=3, min_phase=2)
    elig("required_ids_two_present", "both required counts >=1 pass",
         required_soul_ids=[11, 12], counts={"11": 1, "12": 1})
    elig("required_ids_second_zero", "second required count 0 rejects",
         required_soul_ids=[11, 12], counts={"11": 1, "12": 0})
    elig("required_ids_second_missing", "missing key defaults to count 0 -> rejects",
         required_soul_ids=[11, 12], counts={"11": 1})
    elig("required_ids_negative_count", "required count -1 rejects",
         required_soul_ids=[11, 12], counts={"11": -1, "12": 1})
    elig("required_ids_count2", "counts >=1 pass (2 and 1)",
         required_soul_ids=[11, 12], counts={"11": 2, "12": 1})
    elig("required_flag_unsatisfied", "required_flag=1, flag_satisfied=0 rejects",
         required_flag=1, flag_satisfied=0)
    elig("required_flag_satisfied", "required_flag=1, flag_satisfied=1 passes",
         required_flag=1, flag_satisfied=1)
    elig("required_flag_zero", "required_flag=0 ignores flag_satisfied",
         required_flag=0, flag_satisfied=0)
    elig("final_gate_with_final_flag", "final_level_flag=1 + final_gate=1 rejects",
         final_level_flag=1, final_gate=1)
    elig("final_gate_without_flag", "final_level_flag=0 + final_gate=1 passes",
         final_level_flag=0, final_gate=1)
    elig("no_final_gate_with_flag", "final_level_flag=1 + final_gate=0 passes",
         final_level_flag=1, final_gate=0)
    elig("disabled_beats_other_failures", "enabled=0 rejects even with min_level failure",
         enabled=0, level=0, min_level=5)
    elig("stage_and_phase_all_pass", "combined stage/phase/required flag gates all pass",
         level=3, phase=4, stage_list=[2, 3], min_phase=4, required_flag=1,
         flag_satisfied=1, min_level=2)
    add("eligibility", "challenge_gate_b01_recovered_denies", {
        "level": 1, "phase": 0, "acquired_value": 0, "final_level_flag": 0,
        "flag_satisfied": 0,
        "object": {
            "enabled": 1, "category": 0, "min_level": 1, "stage_list": [],
            "min_phase": 0, "required_soul_ids": [], "required_flag": 0,
            "final_gate": 0, "challenge_gate": 1,
        },
        "required_soul_counts": {},
    }, "B01 closed by agent-46: obj+0x124 (legacy challenge_gate == required 1 "
       "unlocked special drink) rejects when zero valid unlocked drinks are "
       "present; challenge_gate_blocked is retired false")

    # ---- draw (pass1/pass2/grouped/weighted/limits/clamps/eligibility) ----
    def dadd(name: str, desc: str, seed: int, param3: int, level_data: Dict[str, Any],
             spots: List[Dict[str, Any]], **kw: Any) -> None:
        add("draw", name, draw_input(seed, param3, level_data, spots, **kw), desc)

    dadd("pass1_param3_zero_mode_matrix", "param3=0: pass1 accepts modes 1/2, rejects 0/3; "
         "returns before pass2 (limit 2 ignored)",
         0x0BADF00D, 0, {"limit": 2, "weight_cap": 100, "bytes": [1, 2]},
         [extra_spot(1, mode=0, appearon=[5], appearon_flag=1),
          extra_spot(2, mode=1, appearon=[7, 3], appearon_flag=1),
          extra_spot(3, mode=2, appearon=[0, 9, 4, 9], appearon_flag=1),
          extra_spot(4, mode=3, appearon=[6], appearon_flag=1)])
    dadd("pass1_single_byte_no_rng", "single distinct nonzero byte consumes no RNG; "
         "zeros/duplicates collapse", 12345, 1, {"limit": 0, "weight_cap": 100, "bytes": []},
         [extra_spot(10, mode=0, appearon=[0, 7, 7, 0], appearon_flag=1)])
    dadd("pass1_multi_distinct_zero_order", "distinct nonzero appearon preserves order; "
         "one RNG draw selects byte", 0x1234ABCD, 1,
         {"limit": 0, "weight_cap": 100, "bytes": []},
         [extra_spot(10, mode=2, appearon=[0, 5, 3, 5, 0, 9], appearon_flag=1)])
    dadd("pass1_two_spots_mixed_modes", "param3=1 accepts mode 0 and 2 in pass1; mode 1 "
         "rejected; single byte then multi byte consumes one RNG",
         0x77777777, 1, {"limit": 0, "weight_cap": 100, "bytes": []},
         [extra_spot(11, mode=1, appearon=[4], appearon_flag=1),
          extra_spot(12, mode=0, appearon=[6], appearon_flag=1),
          extra_spot(13, mode=2, appearon=[0, 8, 2], appearon_flag=1)])
    dadd("pass2_filter_shuffle_full", "pass1 assigns byte 2; pass2 drops 0, assigned 2 and "
         "duplicates, then forward Fisher-Yates over remaining [4,7]",
         0xA5A5A5A5, 1, {"limit": 2, "weight_cap": 100, "bytes": [4, 0, 2, 4, 7, 2]},
         [extra_spot(20, mode=0, appearon=[2], appearon_flag=1),
          extra_spot(21, mode=0), extra_spot(22, mode=2, weight=20)])
    dadd("limit_negative_zero_slots", "negative limit clamps to 0 pass2 slots; shuffle RNG "
         "still consumed when bytes nonempty", 0xDEADBEEF, 1,
         {"limit": -5, "weight_cap": 100, "bytes": [1, 2, 3]}, [extra_spot(30, mode=0)])
    dadd("limit_exceeds_bytes", "limit 99 capped at 2 level bytes", 0x01020304, 1,
         {"limit": 99, "weight_cap": 100, "bytes": [1, 2]},
         [extra_spot(31), extra_spot(32), extra_spot(33), extra_spot(34)])
    dadd("weight_cap_over100_clamped", "cap 250 clamps to 100 so A chosen before B fallback",
         0x11111111, 1, {"limit": 2, "weight_cap": 250, "bytes": [1, 2]},
         [extra_spot(40, category=0), extra_spot(41, category=1)])
    dadd("weight_cap_negative_clamped", "cap -9 clamps to 0 so B chosen before A fallback",
         0x22222222, 1, {"limit": 2, "weight_cap": -9, "bytes": [1, 2]},
         [extra_spot(42, category=0), extra_spot(43, category=1)])
    dadd("weight_cap_50_mix_seed_a", "cap 50 borderline roll path seed A",
         0x00000007, 1, {"limit": 3, "weight_cap": 50, "bytes": [1, 2, 3]},
         [extra_spot(44, category=0), extra_spot(45, category=1, weight=5)])
    dadd("weight_cap_50_mix_seed_b", "cap 50 borderline roll path seed B",
         0x00000009, 1, {"limit": 3, "weight_cap": 50, "bytes": [4, 5, 6]},
         [extra_spot(46, category=0), extra_spot(47, category=1, weight=5)])
    dadd("B_only_weighted_pick", "capacity 0 selects pool B only; weighted walk over 15/5/20",
         0x33333333, 1, {"limit": 3, "weight_cap": 0, "bytes": [10, 20, 30]},
         [extra_spot(50, category=1, weight=15), extra_spot(51, category=1, weight=5),
          extra_spot(52, category=1, weight=20)])
    dadd("B_only_zero_negative_weights_filtered", "weight<=0 spots excluded from pool B",
         0x44444444, 1, {"limit": 3, "weight_cap": 0, "bytes": [7, 8, 9]},
         [extra_spot(53, category=1, weight=0), extra_spot(54, category=1, weight=12),
          extra_spot(55, category=1, weight=-3), extra_spot(56, category=1, weight=6)])
    dadd("A_grouped_shared_keys", "A groups by nonzero key (max weight 30) and key 0 each "
         "own group; uniformly picks member after group roll",
         0x55555555, 1, {"limit": 3, "weight_cap": 100, "bytes": [1, 2, 3]},
         [extra_spot(60, category=0, weight=5, group_key=7),
          extra_spot(61, category=0, weight=30, group_key=7),
          extra_spot(62, category=0, weight=10, group_key=9),
          extra_spot(63, category=0, weight=8, group_key=0)])
    dadd("A_group_key0_each_own_group", "multiple key-0 spots are never merged",
         0x66666666, 1, {"limit": 2, "weight_cap": 100, "bytes": [2, 4]},
         [extra_spot(64, category=0, weight=6, group_key=0),
          extra_spot(65, category=0, weight=9, group_key=0),
          extra_spot(66, category=0, weight=4, group_key=0)])
    dadd("slot_exhaustion_breaks", "one A spot with limit 3 yields one record then breaks",
         0x88888888, 1, {"limit": 3, "weight_cap": 100, "bytes": [1, 2, 3]},
         [extra_spot(70, category=0, weight=1)])
    dadd("eligibility_filters_all_but_one", "normal mode: disabled/already-owned/"
         "min_level/min_phase/flag/stage/weight/mode/appearon filters remove every "
         "ineligible spot (final_gate is challenge-only under recovered C02)",
         0x99999999, 1, {"limit": 2, "weight_cap": 50, "bytes": [5, 6]},
         [extra_spot(80, enabled=0),
          extra_spot(81, min_level=9),
          extra_spot(82, min_phase=9),
          extra_spot(83, acquired_count=1),
          extra_spot(84, required_flag=1),
          extra_spot(85, stage_list=[2, 3]),
          extra_spot(86, weight=0),
          extra_spot(87, weight=-4),
          extra_spot(88, mode=1),
          extra_spot(89, mode=3),
          extra_spot(90, appearon_flag=1),
          extra_spot(91, appearon=[1], appearon_flag=1),
          extra_spot(92, category=1, weight=15)],
         level=5, phase=2, final_level_flag=0, flag_satisfied=0)
    dadd("eligibility_unique_acquired_kept", "unique spot with acquired_count>0 kept; "
         "nonunique with acquired_count=1 filtered; category 2 behaves nonunique",
         0xAAAAAAAA, 1, {"limit": 3, "weight_cap": 0, "bytes": [11, 12, 13]},
         [extra_spot(100, category=1, acquired_count=3, min_level=1, min_phase=1),
          extra_spot(101, category=0, acquired_count=1, min_level=1, min_phase=1),
          extra_spot(102, category=2, acquired_count=0, min_level=1, min_phase=1)],
         level=5, phase=2)
    dadd("eligibility_flag_satisfied", "required_flag spot passes when flag_satisfied=1",
         0xBBBBBBBB, 1, {"limit": 1, "weight_cap": 100, "bytes": [21]},
         [extra_spot(110, required_flag=1, min_level=1, min_phase=1)], flag_satisfied=1)
    dadd("eligibility_final_gate_off", "recovered 0x144e0c540 challenge shortcut: "
         "final_level_flag=1 skips min_level/min_phase/stage/required_flag/challenge_gate "
         "when GrantKeyItems is empty (spot 111), while final_gate=1 rejects (spot 112)",
         0xCCCCCCCC, 1, {"limit": 1, "weight_cap": 100, "bytes": [22]},
         [extra_spot(111, final_gate=0, min_level=99, min_phase=99,
                     stage_list=[99], required_flag=1, challenge_gate=1),
          extra_spot(112, final_gate=1, min_level=1, min_phase=1)],
         final_level_flag=1)
    dadd("eligibility_stage_list_match", "stage_list [5,6] passes at level 5",
         0xDDDDDDDD, 1, {"limit": 1, "weight_cap": 100, "bytes": [23]},
         [extra_spot(113, stage_list=[5, 6], min_level=1, min_phase=1)])
    dadd("eligibility_stage_list_miss", "stage_list [6,7] excludes at level 5",
         0xDDDDDDDE, 1, {"limit": 1, "weight_cap": 100, "bytes": [24]},
         [extra_spot(114, stage_list=[6, 7], min_level=1, min_phase=1)])
    dadd("A_to_B_fallback_when_A_empty", "cap 100 prefers A; after A exhausted B fallback",
         0xEEEEEEEE, 1, {"limit": 2, "weight_cap": 100, "bytes": [31, 32]},
         [extra_spot(120, category=0, weight=10), extra_spot(121, category=1, weight=5)])
    dadd("B_to_A_fallback_when_B_empty", "cap 0 prefers B; after B exhausted A fallback",
         0xEEEEEEEF, 1, {"limit": 2, "weight_cap": 0, "bytes": [33, 34]},
         [extra_spot(122, category=0, weight=10), extra_spot(123, category=1, weight=5)])
    dadd("param3_2_treated_nonzero", "param3=2 uses pass1 modes 0/2 and runs pass2",
         0x12121212, 2, {"limit": 1, "weight_cap": 100, "bytes": [41]},
         [extra_spot(130, mode=0, appearon=[42], appearon_flag=1),
          extra_spot(131, mode=2, appearon=[43, 44], appearon_flag=1),
          extra_spot(132, mode=0, weight=10)])
    dadd("param3_255_treated_nonzero", "param3=255 is nonzero for pass1/pass2 decision",
         0x34343434, 255, {"limit": 0, "weight_cap": 100, "bytes": [51]},
         [extra_spot(133, mode=2, appearon=[0, 52, 53], appearon_flag=1)])
    dadd("pass1_all_zero_bytes_no_record", "appearon all zeros leaves no distinct byte; "
         "no RNG consumed", 0x45454545, 1, {"limit": 0, "weight_cap": 100, "bytes": []},
         [extra_spot(134, mode=0, appearon=[0, 0], appearon_flag=1)])
    dadd("pass1_empty_list_skipped", "empty appearon list is skipped entirely",
         0x56565656, 1, {"limit": 0, "weight_cap": 100, "bytes": []},
         [extra_spot(135, mode=0, appearon=[], appearon_flag=1)])
    dadd("limit_zero_shuffle_consumes_rng", "limit 0 still shuffles level bytes; "
         "final_state includes Fisher-Yates draws", 0x67676767, 1,
         {"limit": 0, "weight_cap": 100, "bytes": [3, 1, 4, 1, 5]},
         [extra_spot(136, mode=0)])
    dadd("nested_group_repeat_removal", "group key 5 with 2 members and key 0 spot; "
         "repeated slots recompute remaining groups", 0x78787878, 1,
         {"limit": 3, "weight_cap": 100, "bytes": [1, 2, 3]},
         [extra_spot(140, group_key=5, weight=5),
          extra_spot(141, group_key=5, weight=9),
          extra_spot(142, group_key=0, weight=7)])

    # ---- build (slot mapping, rand seed source, empty/degenerate) ----
    def badd(name: str, desc: str, inputs: Dict[str, Any]) -> None:
        add("build", name, inputs, desc)

    base_spots = [extra_spot(129, mode=0), extra_spot(130, mode=0, category=1)]
    badd("basic_all_mapped", "one draw record per slot; mapped values follow record order",
         {"seed_state": 0x13572468, "param3_byte": 1, "level": 1, "phase": 1,
          "final_level_flag": 0, "flag_satisfied": 0,
          "level_data": {"limit": 2, "weight_cap": 100, "bytes": [7, 8]},
          "spots": base_spots, "slot_values": {"129": "0xabcd0081", "130": "0xabcd0082"}})
    badd("missing_zero_values_skipped", "missing slot id and zero mapped value are skipped; "
         "remaining mapped value kept",
         {"seed_state": 0x24681357, "param3_byte": 1, "level": 1, "phase": 1,
          "final_level_flag": 0, "flag_satisfied": 0,
          "level_data": {"limit": 2, "weight_cap": 100, "bytes": [3, 4]},
          "spots": base_spots,
          "slot_values": {"129": "0x0", "999": "0x1234"}})
    badd("rand_value_only_seed_source", "build without seed_state uses rand_value as seed",
         {"rand_value": 324478056, "param3_byte": 1, "level": 1, "phase": 1,
          "final_level_flag": 0, "flag_satisfied": 0,
          "level_data": {"limit": 2, "weight_cap": 100, "bytes": [5, 6]},
          "spots": base_spots, "slot_values": {"129": "0x10"}})
    badd("rand_value_overrides_seed_state", "parse contract: rand_value overrides seed_state "
         "when both present",
         {"seed_state": 1, "rand_value": 0x76543210, "param3_byte": 1, "level": 1, "phase": 1,
          "final_level_flag": 0, "flag_satisfied": 0,
          "level_data": {"limit": 1, "weight_cap": 0, "bytes": [9, 10, 11]},
          "spots": [extra_spot(150, category=1), extra_spot(151, category=1)],
          "slot_values": {"150": "0x55", "151": "0x66"}})
    badd("empty_draw_no_records", "no level bytes and no pass1 -> empty records/mapped",
         {"seed_state": 77, "param3_byte": 1, "level": 1, "phase": 1,
          "final_level_flag": 0, "flag_satisfied": 0,
          "level_data": {"limit": 3, "weight_cap": 100, "bytes": []},
          "spots": [], "slot_values": {"1": "0x1"}})
    badd("prev_demo_fields_ignored", "prev_present/demo_byte_3c1 do not alter normalized draw",
         {"seed_state": 0x11223344, "param3_byte": 1, "prev_present": False,
          "demo_byte_3c1": 1, "level": 1, "phase": 1, "final_level_flag": 0,
          "flag_satisfied": 0, "level_data": {"limit": 1, "weight_cap": 100, "bytes": [12]},
          "spots": [extra_spot(160)], "slot_values": {"160": "0x77"}})
    badd("slot_value_object_value", "slot value may be an object with numeric value field",
         {"seed_state": 0x55667788, "param3_byte": 1, "level": 1, "phase": 1,
          "final_level_flag": 0, "flag_satisfied": 0,
          "level_data": {"limit": 1, "weight_cap": 100, "bytes": [13]},
          "spots": [extra_spot(170)], "slot_values": {"170": {"value": 123}}})
    badd("empty_slot_values", "slot_values empty -> mapped_values empty",
         {"seed_state": 0x99AABBCC, "param3_byte": 1, "level": 1, "phase": 1,
          "final_level_flag": 0, "flag_satisfied": 0,
          "level_data": {"limit": 1, "weight_cap": 100, "bytes": [14]},
          "spots": [extra_spot(171)], "slot_values": {}})

    # ---- on_update_alcohol ----
    def hadd(name: str, desc: str, alcohol: int, denom: int, max_count: int,
             current: int, flag_1f2: int = 0, flag_213: int = 0, ready: int = 1) -> None:
        add("on_update_alcohol", name, {
            "alcohol_current": alcohol, "denominator": denom,
            "max_search_count": max_count, "current_search_count": current,
            "flag_1f2": flag_1f2, "flag_213": flag_213, "drinker_ready": ready,
        }, desc)

    hadd("zero_alcohol_clamp1", "0/5+1=1", 0, 5, 4, 4)
    hadd("exact_div_5", "5/5+1=2", 5, 5, 4, 4)
    hadd("trunc_19_div5", "19/5 trunc 3 +1=4 (no rounding up)", 19, 5, 4, 1)
    hadd("clamp_max_20_div5", "20/5+1=5 clamps to max 4", 20, 5, 4, 1)
    hadd("negative_alcohol_trunc_toward_zero", "-1/5 truncates to 0 +1=1", -1, 5, 4, 4)
    hadd("negative_9_div5_trunc", "-9/5 truncates to -1 +1=0 clamps to 1", -9, 5, 4, 1)
    hadd("negative_10_div5_clamp", "-10/5=-2 +1=-1 clamps to 1", -10, 5, 4, 4)
    hadd("max1_clamp", "max 1 keeps value at 1", 25, 5, 1, 1)
    hadd("max10_mid", "max 10: 15/3=5+1=6", 15, 3, 10, 10)
    hadd("current_zero_changes_both", "current 0, new max/current 2: both changed", 5, 5, 4, 0)
    hadd("same_value_unchanged", "current already 2: no change, no broadcast", 5, 5, 4, 2)
    hadd("denom1", "denominator 1: 3/1+1=4", 3, 1, 4, 0)
    hadd("large_alcohol_clamp", "large alcohol clamps to max 7", 1000000, 5, 7, 0)
    hadd("skip_flag_1f2", "flag_1f2 suppresses update", 20, 5, 4, 0, flag_1f2=1)
    hadd("skip_flag_213", "flag_213 suppresses update", 20, 5, 4, 0, flag_213=1)
    hadd("skip_not_drinker_ready", "drinker_ready false suppresses update",
         20, 5, 4, 0, ready=0)
    hadd("skip_both_flags", "both guard flags set", 20, 5, 4, 2, flag_1f2=1, flag_213=1)
    hadd("negative_denominator_trunc", "negative denominator trunc toward zero: 9/-5=-1+1=0->1",
         9, -5, 4, 4)

    # ---- reduce_search_count ----
    def radd(name: str, desc: str, current: int, skip: int) -> None:
        add("reduce_search_count", name, {
            "current_search_count": current, "skip_next_cost_reduction": skip,
        }, desc)

    radd("normal_3_to_2", "normal decrement", 3, 0)
    radd("one_to_zero", "1 -> 0", 1, 0)
    radd("zero_to_minus_one_no_clamp", "0 -> -1 (no lower clamp)", 0, 0)
    radd("negative_minus2_to_minus3", "-2 -> -3", -2, 0)
    radd("large", "100 -> 99", 100, 0)
    radd("skip_flag_consumed", "skip flag true keeps count and clears flag", 3, 1)
    radd("skip_flag_at_zero", "skip flag true at count 0 keeps 0, clears flag", 0, 1)
    radd("skip_flag_negative_count", "skip flag true at -2 keeps -2, clears flag", -2, 1)
    radd("skip_flag_value_2_truthy", "non-byte int flag 2 is truthy and clears", 5, 2)
    radd("normal_count_1", "1 -> 0 again distinct id", 1, 0)

    # ---- clear_search_count (ForceEndSearch) ----
    def cadd(name: str, desc: str, current: int) -> None:
        add("clear_search_count", name, {"current_search_count": current}, desc)

    cadd("count2_to_zero", "positive count zeroed and broadcast flags set", 2)
    cadd("count1_to_zero", "1 -> 0", 1)
    cadd("count100_to_zero", "100 -> 0", 100)
    cadd("count0_skipped", "0 stays 0 and skipped", 0)
    cadd("count_negative_skipped", "-3 stays -3 and skipped", -3)
    cadd("count_intmax", "INT_MAX -> 0", 2147483647)
    cadd("count_minint", "INT_MIN <= 0 skipped", -2147483648)
    cadd("count7", "7 -> 0", 7)

    # ---- can_resume_from_save ----
    def cradd(name: str, desc: str, present: int, version: int, in_progress: int) -> None:
        add("can_resume_from_save", name, {
            "save_present": present, "save_version": version, "in_progress": in_progress,
        }, desc)

    cradd("all_true_v7", "present, v7, in progress -> true", 1, 7, 1)
    cradd("all_true_v8", "present, v8 -> true", 1, 8, 1)
    cradd("version_6_boundary", "version 6 < 7 -> false", 1, 6, 1)
    cradd("version_0", "version 0 -> false", 1, 0, 1)
    cradd("version_negative", "version -1 -> false", 1, -1, 1)
    cradd("no_save", "save absent -> false", 0, 9, 1)
    cradd("not_in_progress", "in_progress false -> false", 1, 9, 0)
    cradd("no_save_and_not_in_progress", "both false -> false", 0, 9, 0)
    cradd("no_save_low_version", "absent and old version -> false", 0, 1, 1)
    cradd("version_intmax", "very large version passes threshold", 1, 2147483647, 1)

    # deterministic ordering by (group, id) for stable diffs
    order = ["required_coin", "acquire", "eligibility", "draw", "build",
             "on_update_alcohol", "reduce_search_count", "clear_search_count",
             "can_resume_from_save"]
    out.sort(key=lambda v: (order.index(v["group"]), v["id"]))
    return out


def build_extra_document() -> Dict[str, Any]:
    vectors = build_extra_vectors()
    counts: Dict[str, int] = {}
    for vec in vectors:
        counts[vec["group"]] = counts.get(vec["group"], 0) + 1
    return {
        "schema": EXTRA_SCHEMA,
        "task": "p16",
        "agent": 51,
        "description": "Spec-derived edge/tie/rounding vectors for the recovered p06 "
                       "search/collection native rules (independent of agent-50 native "
                       "vectors; B01 challenge/RequiredUnlockedSpecialDrinkCount gate "
                       "and 0x144e0c540 final-level/challenge shortcut updated after "
                       "agent-46 closed C02/B01/C09).",
        "generator": "tools/gameplay/p16_agent51_search_conformance.py --emit-extra",
        "basis": {
            "p06_vectors_sha256": P06_DISK_SHA256,
            "native_vectors_sha256": NATIVE_DISK_SHA256,
            "recovered_rules_doc": str(P06_DOC_REL).replace("\\", "/"),
        },
        "counts": {"total": len(vectors), "by_group": counts},
        "vectors": vectors,
    }


def dump_json(obj: Any) -> str:
    return json.dumps(to_wire(obj), ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def check_extra_document(root: Path, check_canonical: bool = True) -> Dict[str, Any]:
    failures: List[str] = []
    path = root / EXTRA_VECTORS_REL
    if not path.is_file():
        raise ToolError(f"missing {path}")
    raw = path.read_bytes()
    disk_sha = hashlib.sha256(raw).hexdigest()
    doc = load_json_file(path)
    if doc.get("schema") != EXTRA_SCHEMA:
        failures.append(f"schema {doc.get('schema')!r} != {EXTRA_SCHEMA!r}")
    vectors = doc.get("vectors") or []
    if not isinstance(vectors, list) or not vectors:
        failures.append("vectors missing/empty")
        vectors = []
    if check_canonical:
        expected_doc = build_extra_document()
        if dump_json(expected_doc) != raw.decode("utf-8"):
            failures.append("committed extra vectors differ from deterministic generator output")
    seen: set[str] = set()
    passed = 0
    model_failures: List[str] = []
    for vec in vectors:
        vid = vec.get("id", "?")
        if vid in seen:
            failures.append(f"duplicate extra vector id {vid}")
        seen.add(vid)
        group = vec.get("group")
        inputs = vec.get("inputs")
        expected = vec.get("expected")
        if not isinstance(group, str) or not isinstance(inputs, dict) or not isinstance(expected, dict):
            failures.append(f"{vid}: malformed vector")
            continue
        try:
            got = model_dispatch(group, inputs)
        except Exception as exc:  # noqa: BLE001
            model_failures.append(f"{vid}: model error {type(exc).__name__}: {exc}")
            continue
        diffs = compare_values(got, expected)
        if diffs:
            model_failures.append(f"{vid}: " + "; ".join(diffs[:4]))
        else:
            passed += 1
    failures.extend(model_failures[:20])
    # Independent oracle cross-check on overlapping extra vectors where a
    # direct p06 oracle rule exists.
    oracle_cross = 0
    oracle_failures: List[str] = []
    try:
        oracle = load_oracle(root)
        for vec in vectors:
            group = vec["group"]
            inp = vec["inputs"]
            exp = vec["expected"]
            if group == "required_coin":
                got = oracle.required_coin(as_int(inp["required_coin_field"]),
                                           wire_number(inp["multiplier"], 1.0) if not (
                                               isinstance(inp["multiplier"], str)
                                               and inp["multiplier"] in NONFINITE_MARKERS)
                                           else NONFINITE_MARKERS[inp["multiplier"]])
                oracle_cross += 1
                if got != exp["required_coin"]:
                    oracle_failures.append(f"{vec['id']}: oracle {got} != {exp['required_coin']}")
            elif group == "can_resume_from_save":
                got = oracle.can_resume_from_save(bool(inp["save_present"]),
                                                  as_int(inp["save_version"]),
                                                  as_int(inp["in_progress"]))
                oracle_cross += 1
                if got != exp["can_resume"]:
                    oracle_failures.append(f"{vec['id']}: oracle {got} != {exp['can_resume']}")
            elif group == "reduce_search_count":
                got = oracle.reduce_search_count(as_int(inp["current_search_count"]),
                                                 as_int(inp["skip_next_cost_reduction"]))
                ok = (got["count"] == exp["new_current"]
                      and bool(got["skip_flag"]) == bool(exp["skip_flag_after"])
                      and got["touched"] == (not exp["skipped"])
                      and got["broadcast"] == (not exp["skipped"]))
                oracle_cross += 1
                if not ok:
                    oracle_failures.append(f"{vec['id']}: oracle {got} != {exp}")
            elif group == "clear_search_count":
                got = oracle.force_end_search(as_int(inp["current_search_count"]))
                ok = (got["count"] == exp["new_current"]
                      and (len(got["broadcasts"]) > 0) == exp["exhausted_changed"])
                oracle_cross += 1
                if not ok:
                    oracle_failures.append(f"{vec['id']}: oracle {got} != {exp}")
    except Exception as exc:  # noqa: BLE001
        oracle_failures.append(f"oracle cross-check error: {type(exc).__name__}: {exc}")
    failures.extend(oracle_failures[:20])
    counts = doc.get("counts") or {}
    by_group: Dict[str, int] = {}
    for vec in vectors:
        by_group[vec.get("group", "?")] = by_group.get(vec.get("group", "?"), 0) + 1
    if counts.get("total") != len(vectors) or counts.get("by_group") != by_group:
        failures.append(f"extra counts mismatch: {counts} vs total={len(vectors)} by_group={by_group}")
    return {
        "ok": not failures,
        "failures": failures,
        "stats": {
            "sha256": disk_sha, "bytes": len(raw), "vectors": len(vectors),
            "by_group": by_group, "model_pass": passed,
            "oracle_cross_checked": oracle_cross,
            "oracle_cross_failures": len(oracle_failures),
        },
    }


# ---------------------------------------------------------------------------
# Harness execution / transcript replay
# ---------------------------------------------------------------------------

def load_native_vector_list(root: Path) -> List[Dict[str, Any]]:
    doc = load_json_file(root / NATIVE_VECTORS_REL)
    result: List[Dict[str, Any]] = []
    for group in ("acquire", "eligibility", "draw", "build"):
        for vec in (doc.get("native_vectors") or {}).get(group, []):
            result.append({
                "id": vec["id"], "group": group, "inputs": vec["inputs"],
                "expected": vec["expected"], "origin": "native_agent50",
            })
    return result


def load_extra_vector_list(root: Path, extra_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    path = extra_path if extra_path is not None else (root / EXTRA_VECTORS_REL)
    doc = load_json_file(path)
    if doc.get("schema") != EXTRA_SCHEMA:
        raise ToolError(f"extra vectors schema {doc.get('schema')!r} != {EXTRA_SCHEMA!r}")
    result = []
    for vec in doc.get("vectors") or []:
        result.append({
            "id": vec["id"], "group": vec["group"], "inputs": vec["inputs"],
            "expected": vec["expected"], "origin": "extra_agent51",
        })
    return result


def evaluate_transcript(transcript_lines: List[str], vectors: List[Dict[str, Any]]) -> Dict[str, Any]:
    expected_by_id = {v["id"]: v for v in vectors}
    outputs: Dict[str, Dict[str, Any]] = {}
    parse_errors: List[str] = []
    error_entries: List[str] = []
    unknown: List[str] = []
    for line_no, line in enumerate(transcript_lines, 1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            obj = json.loads(stripped)
        except json.JSONDecodeError as exc:
            parse_errors.append(f"line {line_no}: invalid JSON: {exc}")
            continue
        if not isinstance(obj, dict) or not isinstance(obj.get("id"), str):
            parse_errors.append(f"line {line_no}: missing string id")
            continue
        vid = obj["id"]
        if vid not in expected_by_id:
            unknown.append(vid)
            continue
        if "error" in obj:
            error_entries.append(f"{vid}: harness error: {obj['error']}")
            continue
        if "output" not in obj or not isinstance(obj["output"], dict):
            error_entries.append(f"{vid}: output missing or not an object")
            continue
        if vid in outputs:
            error_entries.append(f"{vid}: duplicate transcript output")
            continue
        outputs[vid] = obj["output"]

    failures: List[Dict[str, Any]] = []
    passed = 0
    by_group: Dict[str, Dict[str, int]] = {}
    by_origin: Dict[str, Dict[str, int]] = {}
    for vec in vectors:
        vid = vec["id"]
        grp = by_group.setdefault(vec["group"], {"pass": 0, "fail": 0})
        org = by_origin.setdefault(vec["origin"], {"pass": 0, "fail": 0})
        actual = outputs.get(vid)
        if actual is None:
            diffs = ["missing transcript output"]
        else:
            diffs = compare_values(actual, vec["expected"])
        if diffs:
            grp["fail"] += 1
            org["fail"] += 1
            failures.append({"id": vid, "group": vec["group"], "origin": vec["origin"],
                             "diffs": diffs})
        else:
            passed += 1
            grp["pass"] += 1
            org["pass"] += 1
    all_failures = parse_errors + error_entries
    return {
        "ok": not failures and not all_failures,
        "total": len(vectors),
        "passed": passed,
        "failed": len(failures),
        "by_group": by_group,
        "by_origin": by_origin,
        "failures": failures,
        "transcript_errors": all_failures,
        "unknown_ids": unknown,
    }


def run_harness(harness: Path, vectors: List[Dict[str, Any]]) -> Tuple[List[str], List[str], int]:
    if not harness.is_file():
        raise ToolError(f"harness executable not found: {harness}")
    lines = []
    for vec in vectors:
        lines.append(json.dumps(to_wire({
            "id": vec["id"], "group": vec["group"], "inputs": vec["inputs"],
        }), separators=(",", ":"), ensure_ascii=False))
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".jsonl",
                                     delete=False) as handle:
        handle.write("\n".join(lines) + "\n")
        input_path = handle.name
    try:
        proc = subprocess.run(
            [str(harness), input_path],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
        )
    finally:
        try:
            Path(input_path).unlink()
        except OSError:
            pass
    stdout_lines = proc.stdout.splitlines()
    stderr_lines = proc.stderr.splitlines()
    return stdout_lines, stderr_lines, proc.returncode


def run_conformance(root: Path, harness: Path, extra_path: Optional[Path],
                    only_native: bool = False, only_extra: bool = False) -> Dict[str, Any]:
    vectors: List[Dict[str, Any]] = []
    if not only_extra:
        vectors.extend(load_native_vector_list(root))
    if not only_native:
        vectors.extend(load_extra_vector_list(root, extra_path))
    ids = [v["id"] for v in vectors]
    if len(ids) != len(set(ids)):
        raise ToolError("duplicate vector ids across native+extra collections")
    stdout_lines, stderr_lines, rc = run_harness(harness, vectors)
    result = evaluate_transcript(stdout_lines, vectors)
    result["harness_exit_code"] = rc
    result["harness_stderr_lines"] = len(stderr_lines)
    result["harness_stderr_head"] = stderr_lines[:10]
    result["harness"] = str(harness)
    result["ok"] = bool(result["ok"] and rc == 0)
    return result


def replay_transcript(root: Path, transcript_path: Path,
                      only_native: bool = False, only_extra: bool = False) -> Dict[str, Any]:
    if not transcript_path.is_file():
        raise ToolError(f"transcript not found: {transcript_path}")
    lines = transcript_path.read_text(encoding="utf-8").splitlines()
    vectors: List[Dict[str, Any]] = []
    if not only_extra:
        vectors.extend(load_native_vector_list(root))
    if not only_native:
        vectors.extend(load_extra_vector_list(root))
    result = evaluate_transcript(lines, vectors)
    result["transcript"] = str(transcript_path)
    return result


# ---------------------------------------------------------------------------
# Self-test with negative controls
# ---------------------------------------------------------------------------

def run_selftest(root: Path) -> Dict[str, Any]:
    failures: List[str] = []
    checks = 0

    def check(name: str, condition: bool, detail: str = "") -> None:
        nonlocal checks
        checks += 1
        if not condition:
            failures.append(f"{name}{': ' + detail if detail else ''}")

    # Comparator positive/negative controls.
    check("cmp_equal", compare_values({"a": 1, "b": [True, "x"]}, {"a": 1, "b": [True, "x"]}) == [])
    check("cmp_subset_ok", compare_values({"a": 1, "extra": 2}, {"a": 1}) == [])
    check("cmp_wrong_value", len(compare_values({"a": 1}, {"a": 2})) == 1)
    check("cmp_bool_vs_int", len(compare_values({"a": True}, {"a": 1})) == 1)
    check("cmp_int_vs_zero_bool", len(compare_values({"a": 0}, {"a": False})) == 1)
    check("cmp_list_order", len(compare_values({"a": [1, 2]}, {"a": [2, 1]})) >= 1)
    check("cmp_list_len", len(compare_values({"a": [1]}, {"a": [1, 2]})) == 1)
    check("cmp_missing_key", len(compare_values({"a": 1}, {"a": 1, "b": 2})) == 1)
    check("cmp_float_int_equal", compare_values({"a": 1.0}, {"a": 1}) == [])
    check("cmp_str_vs_num", len(compare_values({"a": "1"}, {"a": 1})) == 1)

    # Independent model sanity pins (values derived from the p06 recovered doc).
    rng = NativeLcg(0x12345678)
    seq = [rng.index(100) for _ in range(5)]
    check("lcg_reference_sequence", seq == [58, 86, 47, 67, 30], repr(seq))
    check("lcg_reference_state", rng.state == 0x4E837367, hex(rng.state))
    check("required_coin_33x1p5", model_required_coin(33, 1.5) == 49)
    check("required_coin_fallback", model_required_coin(40, -2.0) == 40)
    check("required_coin_clamp", model_required_coin(2147483647, 2.0) == INT_MAX)
    check("gate_default_suppresses", gate_suppresses_from_hex(gate_hex()))
    check("gate_f0_half_appends", not gate_suppresses_from_hex(gate_hex(f0=0.5)))
    check("gate_d16_negative_suppresses", gate_suppresses_from_hex(gate_hex(d16=-1)))
    acq = model_acquire({
        "soul_id": 4097, "soul_present": True, "soul_enabled": 1, "soul_category": 0,
        "required_coin_field": 100, "multiplier": 1.25, "coins_before": 200,
        "acquired_count_before": 0, "recent_before": [], "gate_bytes_hex": gate_hex(),
    })
    check("acquire_basic", acq["ok"] and acq["coins_after"] == 75
          and acq["required_coin"] == 125 and acq["map_count_after"] == 1
          and acq["recent_ids_after"] == [4097] and acq["spawn_ids_after"] == []
          and acq["broadcast_calls"] == 1 and len(acq["set_coin_calls"]) == 1)
    red = model_reduce({"current_search_count": 0, "skip_next_cost_reduction": False})
    check("reduce_no_lower_clamp", red["new_current"] == -1)
    skip_red = model_reduce({"current_search_count": 3, "skip_next_cost_reduction": True})
    check("reduce_skip_clears_flag", skip_red["skipped"] and skip_red["new_current"] == 3
          and skip_red["skip_flag_after"] is False)
    cleared = model_clear({"current_search_count": 3})
    check("clear_positive", cleared["changed"] and cleared["new_current"] == 0
          and cleared["exhausted_changed"])
    alc = model_on_update_alcohol({"alcohol_current": -9, "denominator": 5,
                                   "max_search_count": 4, "current_search_count": 4})
    check("alcohol_negative_trunc", alc["new_current"] == 1)
    resume = model_can_resume({"save_present": True, "save_version": 7, "in_progress": True})
    check("resume_boundary", resume["can_resume"] is True)
    resume6 = model_can_resume({"save_present": True, "save_version": 6, "in_progress": True})
    check("resume_v6_false", resume6["can_resume"] is False)

    # Corrupted native vector must be detected by the comparator.
    native = load_native_vector_list(root)
    if not native:
        failures.append("selftest: no native vectors loaded")
    else:
        first = native[0]
        good = model_dispatch(first["group"], first["inputs"])
        check("native_first_model_matches", compare_values(good, first["expected"]) == [],
              "; ".join(compare_values(good, first["expected"])))
        bad = dict(good)
        if "coins_after" in bad:
            bad["coins_after"] = int(bad["coins_after"]) + 1
        else:
            bad["records"] = []
        check("native_corruption_detected", len(compare_values(bad, first["expected"])) >= 1)
    # Extra document must exist and pass its own check.
    extra = check_extra_document(root)
    if not extra["ok"]:
        failures.extend(extra["failures"][:5])
    checks += 1
    return {"ok": not failures, "checks": checks, "failures": failures}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def print_section(name: str, ok: bool, stats: Dict[str, Any], failures: List[str],
                  quiet: bool) -> None:
    if quiet and ok:
        return
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {json.dumps(stats, sort_keys=True)}")
    for line in failures[:50]:
        print(f"  - {line}")
    if len(failures) > 50:
        print(f"  ... and {len(failures) - 50} more failures")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=str(REPO_ROOT), help="repo root")
    parser.add_argument("--audit-corpus", action="store_true",
                        help="audit p06 311-vector corpus and cross-check overlapping rules")
    parser.add_argument("--audit-native", action="store_true",
                        help="audit frozen agent-50 40 native vectors against model")
    parser.add_argument("--check-extra", action="store_true",
                        help="verify committed spec-derived extra vectors")
    parser.add_argument("--emit-extra", action="store_true",
                        help="write deterministic extra vectors file")
    parser.add_argument("--cross-check-oracle", action="store_true",
                        help="cross-check model vs p06 oracle on p06 vectors")
    parser.add_argument("--selftest", action="store_true",
                        help="run comparator negative controls and model sanity pins")
    parser.add_argument("--harness", help="path to compiled C++ JSONL harness")
    parser.add_argument("--input-jsonl", help="replay captured harness JSONL transcript")
    parser.add_argument("--extra-vectors", help="override extra vectors JSON path")
    parser.add_argument("--only-native", action="store_true")
    parser.add_argument("--only-extra", action="store_true")
    parser.add_argument("--json", action="store_true", help="emit machine-readable summary")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    if (args.only_native and args.only_extra):
        print("ERROR: --only-native and --only-extra are mutually exclusive", file=sys.stderr)
        return 2
    actions = [args.audit_corpus, args.audit_native, args.check_extra, args.emit_extra,
               args.cross_check_oracle, args.selftest, bool(args.harness),
               bool(args.input_jsonl)]
    if not any(actions):
        args.audit_corpus = args.audit_native = args.check_extra = args.selftest = True
        actions = [True, True, True, False, False, True, False, False]

    summary: Dict[str, Any] = {"ok": True, "sections": {}}

    def record(name: str, result: Dict[str, Any]) -> None:
        nonlocal_summary = summary["sections"]
        nonlocal_summary[name] = result
        if not result.get("ok", False):
            summary["ok"] = False

    try:
        if args.emit_extra:
            doc = build_extra_document()
            text = dump_json(doc)
            out_path = root / EXTRA_VECTORS_REL
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(text, encoding="utf-8", newline="\n")
            result = {"ok": True, "path": str(out_path), "bytes": len(text.encode("utf-8")),
                      "vectors": len(doc["vectors"]), "counts": doc["counts"]}
            record("emit_extra", result)
            if not args.quiet:
                print_section("emit-extra", True, {k: result[k] for k in ("bytes", "vectors", "counts")},
                              [], args.quiet)
        if args.audit_corpus:
            result = audit_corpus(root)
            record("audit_corpus", result)
            print_section("audit-corpus", result["ok"], result["stats"], result["failures"], args.quiet)
        if args.cross_check_oracle:
            result = audit_corpus(root)
            stats = dict(result["stats"])
            stats["scope"] = "p06 overlapping rule vectors"
            result = {"ok": result["ok"], "failures": result["failures"], "stats": stats}
            record("cross_check_oracle", result)
            print_section("cross-check-oracle", result["ok"], result["stats"],
                          result["failures"], args.quiet)
        if args.audit_native:
            result = audit_native(root)
            record("audit_native", result)
            print_section("audit-native", result["ok"], result["stats"], result["failures"], args.quiet)
        if args.check_extra:
            result = check_extra_document(root)
            record("check_extra", result)
            print_section("check-extra", result["ok"], result["stats"], result["failures"], args.quiet)
        if args.selftest:
            result = run_selftest(root)
            record("selftest", result)
            print_section("selftest", result["ok"], {"checks": result["checks"]},
                          result["failures"], args.quiet)
        if args.harness:
            extra_path = Path(args.extra_vectors).resolve() if args.extra_vectors else None
            result = run_conformance(root, Path(args.harness).resolve(), extra_path,
                                     only_native=args.only_native, only_extra=args.only_extra)
            record("harness", result)
            stats = {k: result[k] for k in ("harness", "total", "passed", "failed",
                                            "by_group", "by_origin", "harness_exit_code")}
            failure_lines = [f"{f['id']}: " + "; ".join(f["diffs"][:4])
                             for f in result["failures"]]
            failure_lines += result.get("transcript_errors", [])
            print_section("harness", result["ok"], stats, failure_lines, args.quiet)
            if result["harness_stderr_head"] and not args.quiet:
                print("  harness stderr head: " + " | ".join(result["harness_stderr_head"][:3]))
        if args.input_jsonl:
            result = replay_transcript(root, Path(args.input_jsonl).resolve(),
                                       only_native=args.only_native, only_extra=args.only_extra)
            record("input_jsonl", result)
            stats = {k: result[k] for k in ("transcript", "total", "passed", "failed",
                                            "by_group", "by_origin")}
            failure_lines = [f"{f['id']}: " + "; ".join(f["diffs"][:4])
                             for f in result["failures"]]
            failure_lines += result.get("transcript_errors", [])
            print_section("input-jsonl", result["ok"], stats, failure_lines, args.quiet)
    except ToolError as exc:
        if args.json:
            print(json.dumps({"ok": False, "error": str(exc)}))
        else:
            print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(to_wire(summary), sort_keys=True, indent=1))
    elif not args.quiet or not summary["ok"]:
        print(f"RESULT: {'PASS' if summary['ok'] else 'FAIL'}")
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
