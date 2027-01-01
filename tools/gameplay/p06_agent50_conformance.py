#!/usr/bin/env python3
"""Deterministic conformance harness for p06 / agent-50.

Checks an independent Python implementation of the recovered native
search/collection rules against the Unicorn-observed shipping-exe vectors
(captured by agent-13) and checks the recovered host behaviour
(tools/gameplay/p06_agent50_host_probe.cpp, observations schema /2) for
conformance with the native model. The 12 historical divergence_cases in the
vectors file document what the clean-room host did before p16.

Usage:
  python tools/gameplay/p06_agent50_conformance.py --check
  python tools/gameplay/p06_agent50_conformance.py --check --verbose

No original game files are opened or modified by this script; all inputs are
small committed JSON extracts.
"""
from __future__ import annotations

import argparse
import json
import math
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_VECTORS = ROOT / "analysis/gameplay/p06_agent50_conformance_vectors.json"
DEFAULT_HOST = ROOT / "analysis/gameplay/p06_agent50_host_observations.json"

INT_MAX = 2147483647
NATIVE_RECENT_CAP = 5
LCG_MUL = 0x0BB38435
LCG_ADD = 0x3619636B


def f32(value: float) -> float:
    return struct.unpack("<f", struct.pack("<f", float(value)))[0]


def clamp(value: int, lo: int, hi: int) -> int:
    return max(lo, min(value, hi))


class NativeLcg:
    """DrawSearchAssignments 0x144e2c080 RNG (only seed_pair+4 evolves)."""

    def __init__(self, state: int):
        self.state = state & 0xFFFFFFFF

    def index(self, bound: int) -> int:
        if bound <= 0:
            return 0
        self.state = (self.state * LCG_MUL + LCG_ADD) & 0xFFFFFFFF
        bits = (self.state >> 9) | 0x3F800000
        frac = f32(struct.unpack("<f", struct.pack("<I", bits))[0] - 1.0)
        # mulss with the int-to-float bound, then cvttss2si truncation.
        return int(f32(frac * f32(float(bound))))


def native_rng_uniform_sequence(seed: int, bound: int, count: int) -> tuple[list[int], int]:
    rng = NativeLcg(seed)
    values = [rng.index(bound) for _ in range(count)]
    return values, rng.state


def native_acquire_soul(inputs: dict) -> dict:
    """AcquireSoul 0x144e293e0 (confirmed rules from agent-13 vectors)."""
    coins_before = int(inputs["coins_before"])
    if not inputs.get("soul_present", True):
        return {"ok": False, "coins_after": coins_before, "recent_ids_after": [], "spawn_ids_after": []}
    if not inputs.get("soul_enabled", 0):
        return {"ok": False, "coins_after": coins_before, "recent_ids_after": [], "spawn_ids_after": []}
    category = int(inputs.get("soul_category", 0))
    acquired_before = int(inputs.get("acquired_count_before", 0))
    if category != 1 and acquired_before > 0:
        return {"ok": False, "coins_after": coins_before, "recent_ids_after": [], "spawn_ids_after": []}

    base = max(0, int(inputs.get("required_coin_field", 0)))
    rate = float(inputs.get("multiplier", 1.0))
    if not math.isfinite(rate) or rate < 0.0:
        rate = 1.0
    required = int(clamp(math.floor(float(base) * rate), 0, INT_MAX))
    if coins_before < required:
        return {"ok": False, "coins_after": coins_before, "recent_ids_after": [], "spawn_ids_after": []}

    coins_after = coins_before - required
    soul_id = int(inputs["soul_id"])
    recent = list(inputs.get("recent_before", [])) + [soul_id]
    if len(recent) > NATIVE_RECENT_CAP:
        recent = recent[-NATIVE_RECENT_CAP:]

    gate_bytes = bytes.fromhex(inputs.get("gate_bytes_hex", ""))
    if len(gate_bytes) < 52:
        gate_bytes = gate_bytes + b"\x00" * (52 - len(gate_bytes))
    gate_value = f32(struct.unpack("<f", gate_bytes[0:4])[0])
    dword4 = struct.unpack("<i", gate_bytes[4:8])[0]
    dword8 = struct.unpack("<i", gate_bytes[8:12])[0]
    dword12 = struct.unpack("<i", gate_bytes[12:16])[0]
    dword16 = struct.unpack("<i", gate_bytes[16:20])[0]
    dword48 = struct.unpack("<i", gate_bytes[48:52])[0]
    # Gate 0x144e36370: true means SKIP appending to the pending-next-round list.
    # eps exact value is not extracted; vectors only exercise 1.0f vs zero/nonzero dword +4.
    gate_true = (
        abs(gate_value - 1.0) <= 1e-6
        and dword4 == 0
        and dword8 == 0
        and dword12 == 0
        and dword16 <= 0
        and dword48 == 0
    )
    spawn = [] if gate_true else [soul_id]
    return {
        "ok": True,
        "coins_after": coins_after,
        "required_coin": required,
        "map_count_after": acquired_before + 1,
        "recent_ids_after": recent,
        "spawn_ids_after": spawn,
        "broadcast_calls": 1,
        "set_coin": ({"old": coins_before, "arg": coins_after, "new": coins_after} if required > 0 else None),
    }


def native_eligibility(inputs: dict) -> int:
    """Soul eligibility 0x144e2f600 (confirmed; challenge branch excluded)."""
    obj = inputs.get("object", {})
    if not obj.get("enabled", 1):
        return 0
    if obj.get("category", 0) != 1 and inputs.get("acquired_value", 0) > 0:
        return 0
    level = int(inputs.get("level", 0))
    phase = int(inputs.get("phase", 0))
    if level < int(obj.get("min_level", 0)):
        return 0
    stage_list = obj.get("stage_list") or []
    if stage_list and level not in stage_list:
        return 0
    if phase < int(obj.get("min_phase", 0)):
        return 0
    counts = inputs.get("required_soul_counts", {})
    for required_id in obj.get("required_soul_ids") or []:
        count = counts.get(str(required_id), counts.get(required_id, 0))
        if count < 1:
            return 0
    if obj.get("required_flag", 0) and not inputs.get("flag_satisfied", 0):
        return 0
    if inputs.get("final_level_flag", 0) and obj.get("final_gate", 0):
        return 0
    if obj.get("challenge_gate", 0):
        raise ValueError("challenge gate (obj+0x124) is not vector-covered; explicit p06 blocker")
    return 1


def _spot_id(spot: dict) -> int:
    return int(spot["id"] if "id" in spot else spot["obj_id"])


def native_draw(inputs: dict) -> tuple[list[dict], int]:
    """DrawSearchAssignments 0x144e2c080; returns (records, final_lcg_state)."""
    param3 = int(inputs["param3_byte"]) & 0xFF
    rng = NativeLcg(int(inputs["seed_state"]))
    level = int(inputs.get("level", 0))
    phase = int(inputs.get("phase", 0))
    final_level_flag = int(inputs.get("final_level_flag", 0))
    flag_satisfied = int(inputs.get("flag_satisfied", 0))
    spots = inputs.get("spots", [])
    records: list[dict] = []
    assigned_bytes: set[int] = set()

    # Pass 1: AppearOn objects (runs for any param3; returns immediately for param3==0).
    for spot in spots:
        appearon = spot.get("appearon") or []
        if not appearon:
            continue
        mode = int(spot.get("mode", 0))
        accepted = mode in (1, 2) if param3 == 0 else mode in (0, 2)
        if not accepted:
            continue
        distinct: list[int] = []
        for raw_byte in appearon:
            byte = int(raw_byte) & 0xFF
            if byte != 0 and byte not in distinct:
                distinct.append(byte)
        if not distinct:
            continue
        if len(distinct) == 1:
            choice = distinct[0]
        else:
            choice = distinct[rng.index(len(distinct))]
        records.append({"byte": choice, "id": _spot_id(spot)})
        assigned_bytes.add(choice)
    if param3 == 0:
        return records, rng.state

    # Pass 2: filter/dedupe level bytes, forward Fisher-Yates, category pools.
    level_data = inputs["level_data"]
    level_bytes: list[int] = []
    for raw_byte in level_data.get("bytes", []):
        byte = int(raw_byte) & 0xFF
        if byte != 0 and byte not in assigned_bytes and byte not in level_bytes:
            level_bytes.append(byte)
    n = len(level_bytes)
    for i in range(max(0, n - 1)):
        j = i + rng.index(n - i)
        level_bytes[i], level_bytes[j] = level_bytes[j], level_bytes[i]

    limit = max(0, min(int(level_data.get("limit", 0)), n))
    cap = clamp(int(level_data.get("weight_cap", 0)), 0, 100)

    pool_a: list[dict] = []
    pool_b: list[dict] = []
    for spot in spots:
        if spot.get("appearon_flag", 0) != 0:
            continue
        if spot.get("appearon"):
            continue
        if int(spot.get("weight", 0)) <= 0:
            continue
        if int(spot.get("mode", 0)) not in (0, 2):
            continue
        eligible = native_eligibility(
            {
                "level": level,
                "phase": phase,
                "final_level_flag": final_level_flag,
                "flag_satisfied": flag_satisfied,
                "acquired_value": spot.get("acquired_count", 0),
                "object": {
                    "enabled": spot.get("enabled", 1),
                    "category": spot.get("category", 0),
                    "min_level": spot.get("min_level", 0),
                    "min_phase": spot.get("min_phase", 0),
                    "stage_list": spot.get("stage_list", []),
                    "final_gate": spot.get("final_gate", 0),
                    "required_flag": spot.get("required_flag", 0),
                },
            }
        )
        if not eligible:
            continue
        (pool_a if spot.get("category", 0) == 0 else pool_b).append(spot)

    for i in range(limit):
        if not pool_a and not pool_b:
            break
        roll = rng.index(100)
        want_a = roll < cap
        if not pool_a:
            chosen_pool = pool_b
        elif not pool_b:
            chosen_pool = pool_a
        else:
            chosen_pool = pool_a if want_a else pool_b

        if chosen_pool is pool_a:
            groups: list[list[dict]] = []
            key_index: dict[int, int] = {}
            for spot in pool_a:
                key = int(spot.get("group_key", 0))
                if key == 0:
                    groups.append([spot])
                else:
                    if key not in key_index:
                        key_index[key] = len(groups)
                        groups.append([])
                    groups[key_index[key]].append(spot)
            group_weights = [max(int(member.get("weight", 0)) for member in group) for group in groups]
            total_weight = sum(group_weights)
            roll_group = rng.index(total_weight) if total_weight > 0 else 0
            accum = 0
            group_idx = len(groups) - 1
            for idx, weight in enumerate(group_weights):
                accum += weight
                if roll_group < accum:
                    group_idx = idx
                    break
            members = groups[group_idx]
            member_idx = rng.index(len(members)) if members else 0
            chosen = members[member_idx]
            pool_a.remove(chosen)
        else:
            total_weight = sum(max(0, int(spot.get("weight", 0))) for spot in pool_b)
            roll_pick = rng.index(total_weight) if total_weight > 0 else 0
            accum = 0
            chosen_idx = len(pool_b) - 1
            for idx, spot in enumerate(pool_b):
                accum += max(0, int(spot.get("weight", 0)))
                if roll_pick < accum:
                    chosen_idx = idx
                    break
            chosen = pool_b.pop(chosen_idx)
        records.append({"byte": level_bytes[i], "id": _spot_id(chosen)})
    return records, rng.state


def native_build(inputs: dict) -> dict:
    """BuildSearchAssignments 0x144e2a3f0 wrapper over native_draw."""
    draw_inputs = dict(inputs)
    draw_inputs["seed_state"] = int(inputs["rand_value"])
    records, final_state = native_draw(draw_inputs)
    slot_values = {int(k): int(v, 16) for k, v in inputs.get("slot_values", {}).items()}
    mapped = [slot_values[r["id"]] for r in records if slot_values.get(r["id"], 0) != 0]
    return {
        "records": records,
        "mapped_values": mapped,
        "final_state": final_state,
        "seed_pair_equal": True,  # rand() -> [rsp+0x90] and [rsp+0x94]; Draw only evolves +4
        "rand_calls": 1,
    }


def check_native_vectors(vectors: dict, verbose: bool) -> tuple[int, int, list[str]]:
    failures: list[str] = []
    passed = 0
    total = 0
    native_vectors = vectors["native_vectors"]

    for vector in native_vectors["acquire"]:
        total += 1
        got = native_acquire_soul(vector["inputs"])
        expected = vector["expected"]
        ok = got["ok"] == expected["ok"] and got["coins_after"] == expected["coins_after"]
        if expected["ok"]:
            ok = ok and got["required_coin"] == expected["required_coin"]
            ok = ok and got["map_count_after"] == expected["map_count_after"]
            ok = ok and got["recent_ids_after"] == expected["recent_ids_after"]
            ok = ok and got["spawn_ids_after"] == expected["spawn_ids_after"]
            expected_coin = expected["set_coin_calls"][0] if expected["set_coin_calls"] else None
            ok = ok and got["set_coin"] == expected_coin
        else:
            ok = ok and expected["broadcast_calls"] == 0
        if ok:
            passed += 1
            if verbose:
                print(f"PASS acquire {vector['id']}")
        else:
            failures.append(f"acquire {vector['id']}: got={got} expected={expected}")
            print(f"FAIL acquire {vector['id']}: got={got} expected={expected}")

    for vector in native_vectors["eligibility"]:
        total += 1
        got = native_eligibility(vector["inputs"])
        expected = vector["expected"]["return_al"]
        if got == expected:
            passed += 1
            if verbose:
                print(f"PASS eligibility {vector['id']} -> {got}")
        else:
            failures.append(f"eligibility {vector['id']}: got={got} expected={expected}")
            print(f"FAIL eligibility {vector['id']}: got={got} expected={expected}")

    for vector in native_vectors["draw"]:
        total += 1
        records, final_state = native_draw(vector["inputs"])
        expected = vector["expected"]
        ok = records == expected["records"] and final_state == expected["final_state"]
        if ok:
            passed += 1
            if verbose:
                print(f"PASS draw {vector['id']} state=0x{final_state:08x}")
        else:
            failures.append(f"draw {vector['id']}: got={records} state=0x{final_state:08x} expected={expected}")
            print(f"FAIL draw {vector['id']}: got={records} state=0x{final_state:08x} expected={expected}")

    for vector in native_vectors["build"]:
        total += 1
        got = native_build(vector["inputs"])
        expected = vector["expected"]
        ok = (
            got["records"] == expected["records"]
            and got["mapped_values"] == expected["mapped_values"]
            and got["rand_calls"] == expected["rand_calls"]
            and got["seed_pair_equal"] == expected["seed_pair_equal"]
        )
        if ok:
            passed += 1
            if verbose:
                print(f"PASS build {vector['id']} records={got['records']}")
        else:
            failures.append(f"build {vector['id']}: got={got} expected={expected}")
            print(f"FAIL build {vector['id']}: got={got} expected={expected}")

    return passed, total, failures


def check_rng(vectors: dict, host: dict) -> tuple[bool, str]:
    cfg = vectors["rng_comparison"]
    native_seq, native_final = native_rng_uniform_sequence(cfg["seed"], cfg["bound"], cfg["count"])
    host_seq = host.get("rng_native_lcg_uniform100_seed_0x12345678")
    base_seq = cfg["host_splitmix_sequence"]
    ok = (
        native_seq == cfg["native_lcg_sequence"]
        and native_final == cfg["native_lcg_final_state"]
        and host_seq == native_seq
        and base_seq != native_seq
    )
    detail = (
        f"seed=0x{cfg['seed']:08x} bound={cfg['bound']} count={cfg['count']} "
        f"native_lcg={native_seq} (state=0x{native_final:08x}) host_native_lcg={host_seq} "
        f"base_splitmix={base_seq}"
    )
    return ok, detail


def check_host_conformance(vectors: dict, host: dict) -> tuple[bool, list[str], int]:
    """Cross-check empirically probed recovered-host observations against the native model.

    The 12 historical divergence_cases in the vectors file document what the
    clean-room host (base 6ed57ab) did differently. The recovered host now
    matches the native rules, so the probe observations (schema /2) are checked
    for conformance; only the legacy weighted draw_souls sampler remains
    host-only and is explicitly flagged in the observations.
    """
    messages: list[str] = []
    checks = 0
    ok_all = True

    def expect(condition: bool, label: str) -> None:
        nonlocal checks, ok_all
        checks += 1
        if condition:
            messages.append(f"PASS {label}")
        else:
            ok_all = False
            messages.append(f"FAIL {label}")

    expect(
        host.get("schema") == "dgps4.p06_agent50_host_observations/2"
        and host.get("host_checks_ok") is True,
        "host observations schema /2 (recovered host) and host_checks_ok=true",
    )

    # D01: host DeterministicRng::uniform now uses NativeLcg32.
    rng_cfg = vectors["rng_comparison"]
    native_seq, _ = native_rng_uniform_sequence(rng_cfg["seed"], rng_cfg["bound"], rng_cfg["count"])
    host_rng = host["rng_native_lcg_uniform100_seed_0x12345678"]
    expect(
        host_rng == native_seq and host_rng != rng_cfg["host_splitmix_sequence"],
        f"D01 host uniform100 {host_rng} == native LCG {native_seq} (base SplitMix {rng_cfg['host_splitmix_sequence']})",
    )

    # D02: base 33, native rate 1.5 => floor 49; recovered host charges 49.
    rate_case = host["acquire_rate_case"]
    native_rate_result = native_acquire_soul(
        {
            "soul_id": 1,
            "soul_present": True,
            "soul_enabled": 1,
            "soul_category": 0,
            "required_coin_field": rate_case["base_required_coin"],
            "multiplier": rate_case["native_rate"],
            "coins_before": 100,
            "acquired_count_before": 0,
            "recent_before": [],
            "gate_bytes_hex": "0000803f" + "00" * 48,
        }
    )
    expect(
        native_rate_result["ok"]
        and native_rate_result["required_coin"] == 49
        and native_rate_result["coins_after"] == 51
        and rate_case["host_ok"] is True
        and rate_case["host_coin_spent"] == native_rate_result["required_coin"]
        and rate_case["host_coins_after"] == native_rate_result["coins_after"]
        and rate_case["host_error"] == "None",
        "D02 host scaled required=49 == native (base 33, rate 1.5), coins 100->51",
    )

    # D03: unique category repeatable natively and recovered host.
    unique_case = host["unique_reacquire_case"]
    native_unique_second = native_acquire_soul(
        {
            "soul_id": 2,
            "soul_present": True,
            "soul_enabled": 1,
            "soul_category": 1,
            "required_coin_field": 5,
            "multiplier": 1.0,
            "coins_before": 45,
            "acquired_count_before": 1,
            "recent_before": [2],
            "gate_bytes_hex": "0000803f" + "00" * 48,
        }
    )
    expect(
        native_unique_second["ok"] is True
        and native_unique_second["coins_after"] == 40
        and unique_case["first_ok"] is True
        and unique_case["second_ok"] is True
        and unique_case["second_error"] == "None"
        and unique_case["host_coins_after"] == native_unique_second["coins_after"]
        and unique_case["second_acquired_count"] == 2,
        "D03 unique re-acquire ok=true twice, coins 45->40, acquired count 2",
    )

    # D05: base 100 * rate 1.25 => 125 rejects at coins 120 in native and host.
    afford = host["affordability_case"]
    native_afford = native_acquire_soul(
        {
            "soul_id": 3,
            "soul_present": True,
            "soul_enabled": 1,
            "soul_category": 0,
            "required_coin_field": afford["base_required_coin"],
            "multiplier": afford["native_rate"],
            "coins_before": afford["coins_before"],
            "acquired_count_before": 0,
            "recent_before": [],
            "gate_bytes_hex": "0000803f" + "00" * 48,
        }
    )
    expect(
        native_afford["ok"] is False
        and native_afford["coins_after"] == 120
        and afford["host_ok"] is False
        and afford["host_coin_spent"] == 0
        and afford["host_coins_after"] == 120
        and afford["host_error"] == "InsufficientCoins",
        "D05 host required=125 rejects coins=120 (InsufficientCoins, spent 0)",
    )

    # D04: Win-only soul on Lose: native AcquireSoul/eligibility ignore AppearOn.
    appear = host["appear_gate_case"]
    native_appear = native_acquire_soul(
        {
            "soul_id": 4,
            "soul_present": True,
            "soul_enabled": 1,
            "soul_category": 0,
            "required_coin_field": 0,
            "multiplier": 1.0,
            "coins_before": 0,
            "acquired_count_before": 0,
            "recent_before": [],
            "gate_bytes_hex": "0000803f" + "00" * 48,
        }
    )
    expect(
        native_appear["ok"] is True
        and appear["host_ok"] is True
        and appear["host_error"] == "None"
        and appear["host_available"] is True
        and appear["host_affordable"] is True
        and appear["host_reasons"] == [],
        "D04 host AcquireSoul/eligibility ignore AppearOn (ok=true, available=true, reasons=[])",
    )

    # D06: recent history cap 5 matches native (vectors acquire_09/10 verify cap 5).
    options = host["runtime_options"]
    expect(
        options["recent_soul_history_limit"] == NATIVE_RECENT_CAP
        and options["native_recent_soul_cap"] == NATIVE_RECENT_CAP
        and NATIVE_RECENT_CAP == 5,
        "D06 host recent_soul_history_limit=5 == native cap 5",
    )

    # D07: legacy weighted draw_souls sampler stays host-only and is flagged;
    # the native Draw/BuildSearchAssignments are covered by the 7+2 native vectors.
    draw_case = host["draw_souls_case"]
    expect(
        draw_case.get("legacy_host_only") is True
        and draw_case["weights"] == [15, 5]
        and draw_case["seed"] == 0x12345678
        and draw_case["host_picked"] in (["ProbeA"], ["ProbeB"])
        and len(vectors["native_vectors"]["draw"]) == 7
        and len(vectors["native_vectors"]["build"]) == 2,
        "D07 legacy draw_souls sampler flagged host-only; native draw/build covered by 9 vectors",
    )

    # D11: DemoBuild+KEY_GOLD CS_EVENT_060_00 dead branch removed.
    stool = host["stool_flow"]
    expect(
        stool["demo_gold_missing_asset"] is False
        and stool["demo_gold_event_script"] == ""
        and stool["demo_gold_branch"] == "FamTalkNormal"
        and stool["live_state_branch"] == "FamTalkNormal"
        and stool["demo_branch_removed"] is True,
        "D11 DemoBuild+KEY_GOLD CS_EVENT_060_00 dead branch removed; resolves FamTalkNormal",
    )

    # P08 native search counters recovered in host.
    p08 = host["p08_native_counters"]
    expect(
        p08["alcohol_12_denom_5_max_4"] == [3, 3]
        and p08["reduce_from_1"] == 0
        and p08["clear_from_2"] == 0
        and p08["can_resume_v7_inprogress"] is True
        and p08["can_resume_v6"] is False,
        "P08 native counters: alcohol 12/5 -> 3, reduce 1->0, clear 2->0, resume v7=true v6=false",
    )

    return ok_all, messages, checks


HOST_SOURCE_ANCHORS = [
    ("src/gameplay/search_collection.cpp",
     "std::uint32_t DeterministicRng::uniform(std::uint32_t bound) { return lcg_.index(bound); }"),
    ("src/gameplay/search_collection.cpp",
     "return native_required_coin(soul.has_required_coin ? soul.required_coin : 0,"),
    ("src/gameplay/search_collection.cpp", "if (!unique && acquired_count > 0) {"),
    ("src/gameplay/search_collection.cpp",
     "const int coin = effective_required_coin(state, soul, hooks);"),
    ("src/gameplay/search_collection.cpp", "if (level->advance.require_script_approval) {"),
    ("src/gameplay/search_collection.cpp", "state.key_items_returned_this_win.clear();"),
    ("src/gameplay/search_collection.cpp",
     "if (state.owns_key_item(\"KEY_SILVER\") && state.game_level == 1) {"),
    ("src/gameplay/search_collection.h", "int alcohol_current = 0; // drinker status +0x124"),
    ("src/gameplay/search_runtime.h", "int recent_soul_history_limit = 5;"),
    ("src/gameplay/search_runtime.cpp", "state_.owned_souls.clear();"),
    ("src/gameplay/search_runtime.cpp", "assignment.face_down = false;"),
    ("src/gameplay/search_runtime.cpp",
     "// owned_souls/ever_acquired_souls are catalog-derived views of count > 0."),
]


def check_host_source_anchors(verbose: bool) -> tuple[bool, int, list[str]]:
    failures: list[str] = []
    count = 0
    for relative, needle in HOST_SOURCE_ANCHORS:
        path = ROOT / relative
        count += 1
        text = path.read_text(encoding="utf-8")
        if needle not in text:
            failures.append(f"{relative}: missing anchor {needle!r}")
        elif verbose:
            print(f"PASS anchor {relative}: {needle[:60]}")
    return not failures, count, failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vectors", default=str(DEFAULT_VECTORS))
    parser.add_argument("--host-observations", default=str(DEFAULT_HOST))
    parser.add_argument("--check", action="store_true", help="run all deterministic checks")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    vectors = json.loads(Path(args.vectors).read_text(encoding="utf-8"))
    host = json.loads(Path(args.host_observations).read_text(encoding="utf-8"))

    failures: list[str] = []

    counts = vectors["counts"]
    native_vectors = vectors["native_vectors"]
    actual_counts = {
        "acquire": len(native_vectors["acquire"]),
        "eligibility": len(native_vectors["eligibility"]),
        "draw": len(native_vectors["draw"]),
        "build": len(native_vectors["build"]),
    }
    for key, value in actual_counts.items():
        if counts[key] != value:
            failures.append(f"count mismatch {key}: declared={counts[key]} actual={value}")
    if counts["total"] != sum(actual_counts.values()):
        failures.append(f"count mismatch total: declared={counts['total']} actual={sum(actual_counts.values())}")
    if counts["total"] != 40:
        failures.append(f"expected 40 native vectors, got {counts['total']}")
    if counts["divergence_cases"] != len(vectors["divergence_cases"]):
        failures.append("divergence case count mismatch")

    passed, total, vector_failures = check_native_vectors(vectors, args.verbose)
    failures.extend(vector_failures)

    rng_ok, rng_detail = check_rng(vectors, host)
    print(f"[rng] {'PASS' if rng_ok else 'FAIL'} {rng_detail}")
    if not rng_ok:
        failures.append("RNG comparison failed")

    div_ok, div_messages, div_checks = check_host_conformance(vectors, host)
    for message in div_messages:
        if args.verbose or message.startswith("FAIL"):
            print(f"[conformance] {message}")
    print(f"[conformance] {'PASS' if div_ok else 'FAIL'} {div_checks} recovered-host conformance checks")
    if not div_ok:
        failures.append("host conformance checks failed")

    anchors_ok, anchor_count, anchor_failures = check_host_source_anchors(args.verbose)
    print(f"[source-anchors] {'PASS' if anchors_ok else 'FAIL'} {anchor_count} host-source anchors")
    if not anchors_ok:
        failures.extend(anchor_failures)

    print(f"[native-vectors] {'PASS' if passed == total else 'FAIL'} {passed}/{total}")
    print(f"[summary] native_vectors={passed}/{total} divergence_cases={len(vectors['divergence_cases'])} "
          f"host_conformance_checks={div_checks} source_anchors={anchor_count} failures={len(failures)}")
    if failures:
        for failure in failures:
            print(f"ERROR: {failure}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
