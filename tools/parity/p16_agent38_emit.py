#!/usr/bin/env python3
"""Deterministic p16 recovered-model reference-trace emitter (agent-38).

This is the replay ``command`` producer used by the separate p16 parity
manifest ``tools/parity/p16_agent38_manifest.json``.  It turns curated,
multi-step scenarios for the recovered search / scoring / Fam logic into
canonical ``dg-parity-trace-v1`` JSONL traces.

IMPORTANT: every trace emitted here is ``source: "synthetic"`` with provenance
``synthetic-p16-recovered-*``.  These are **model-derived reference traces**
computed from the committed recovered Python models, NOT captures of the
original shipping executable and NOT port output.  They let the p14 harness
exercise scenario-level parity (ties, rounding, clamp/fallback paths, key
advancement, cost scaling, selector combos) and give the host hooks a stable
reference to diff ``source: "port"`` runtime traces against.

Models used (all committed in this repository):
  * tools/gameplay/p06_search_rules_oracle.py  (p06 search/collection rules)
  * tools/gameplay/p07_scoring_model.py        (p07 scoring / coin / WB_Coin)
  * tools/gameplay/fam_runtime_model.py        (p08 Fam skill runtime)

CLI:
  python tools/parity/p16_agent38_emit.py --replay SPEC --out OUT --repo REPO
  python tools/parity/p16_agent38_emit.py --write-corpus --repo REPO

``--replay``/``--out``/``--repo`` are the placeholders substituted by the p14
``command`` producer.  ``--write-corpus`` deterministically rewrites the three
reference traces, replay specs and the separate p16 manifest.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPLAY_SCHEMA = "dg-parity-replay-v1"
TRACE_SCHEMA = "dg-parity-trace-v1"
GOLDEN_INDEX_SCHEMA = "dg-parity-golden-index"
GOLDEN_INDEX_VERSION = 1

CORPUS_SUBDIR = "p16_agent38_goldens"
REPLAY_SUBDIR = "p16_agent38_goldens/replays"
MANIFEST_NAME = "p16_agent38_manifest.json"

TRACE_REL = "tools/parity/p16_agent38_emit.py"

_EVIDENCE = (
    "Model-derived reference trace produced by tools/parity/p16_agent38_emit.py "
    "from the committed recovered p06/p07/p08 Python models; synthetic model "
    "trace, not an original executable capture and not port output."
)


# ---------------------------------------------------------------------------
# Builder
# ---------------------------------------------------------------------------


class BuildError(ValueError):
    """Raised when a scenario or replay spec cannot be emitted."""


class TraceBuilder:
    """Deterministic JSONL record builder with nondecreasing logical ticks."""

    def __init__(self) -> None:
        self.records: List[Dict[str, Any]] = []
        self.tick = 0
        self.steps = 0
        self._rng_draws: Dict[str, int] = {}

    # -- tick handling ------------------------------------------------------
    def next_tick(self) -> int:
        self.tick += 1
        self.steps += 1
        return self.tick

    # -- record helpers -----------------------------------------------------
    def _append(self, record: Dict[str, Any]) -> None:
        record["tick"] = self.tick
        self.records.append(record)

    def state(self, screen: str, phase: str, **fields: Any) -> None:
        record: Dict[str, Any] = {
            "type": "state",
            "screen": screen,
            "phase": phase,
        }
        for key, value in fields.items():
            if value is not None:
                record[key] = value
        self._append(record)

    def event(
        self,
        name: str,
        data: Optional[Dict[str, Any]] = None,
        detail: Optional[str] = None,
    ) -> None:
        record: Dict[str, Any] = {"type": "event", "name": name}
        if data:
            record["data"] = {key: _scalar(value) for key, value in data.items()}
        if detail is not None:
            record["detail"] = detail
        self._append(record)

    def rng(self, stream: str, value: int, bits: int = 32) -> None:
        draw = self._rng_draws.get(stream, 0)
        self._rng_draws[stream] = draw + 1
        value = int(value) & ((1 << bits) - 1) if bits < 64 else int(value)
        self._append(
            {
                "type": "rng",
                "stream": stream,
                "draw": draw,
                "value": value,
                "bits": bits,
            }
        )

    def score(
        self,
        target: str,
        value: Any,
        *,
        delta: Optional[Any] = None,
        reason: Optional[str] = None,
    ) -> None:
        record: Dict[str, Any] = {"type": "score", "target": target, "value": value}
        if delta is not None:
            record["delta"] = delta
        if reason:
            record["reason"] = reason
        self._append(record)

    def rng_draw_total(self) -> int:
        return sum(self._rng_draws.values())


def _scalar(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value
    raise BuildError(f"event data value is not scalar: {value!r}")


def _flat(value: Any) -> str:
    if isinstance(value, (list, tuple)):
        return ":".join(_flat(item) for item in value)
    return str(value)


def _events_text(events: Sequence[Any]) -> str:
    return "|".join(_flat(event) for event in events)


# ---------------------------------------------------------------------------
# Scenario: recovered search / collection rules (p06)
# ---------------------------------------------------------------------------


def build_search_flow(b: TraceBuilder, m: Any) -> Dict[str, Any]:
    counters: Dict[str, Any] = {
        "soul_acquisitions": 0,
        "key_grants": 0,
        "level_advances": 0,
        "challenge_advances": 0,
    }
    b.state("search", "enter", raw="p16_agent38_search_model", stack_depth=1)

    seed = 0x12345678

    # -- U02 draw RNG / picks ------------------------------------------------
    b.next_tick()
    new_seed, unit = m.lcg_next(seed)
    b.rng("search.lcg", new_seed, bits=32)
    b.event(
        "search.rng.lcg",
        {"seed": seed, "new_seed": new_seed, "unit": unit},
    )

    indexed_seed, index = m.rng_index(seed, 100)
    b.rng("search.rng_index", indexed_seed, bits=32)
    b.event(
        "search.rng_index",
        {"seed": seed, "n": 100, "index": index, "new_seed": indexed_seed},
    )

    b.next_tick()
    pass1 = m.pass1_select_byte(seed, [3, 7, 7, 0, 9, 3])
    b.event(
        "search.pass1_select_byte",
        {
            "seed": seed,
            "byte": pass1["byte"] if pass1["byte"] is not None else -1,
            "consumed": pass1["consumed"],
            "result_seed": pass1["seed"],
        },
    )

    shuffled = m.fisher_yates_forward(seed, ["A", "B", "C", "D", "E"])
    for swap_index, (i, j) in enumerate(shuffled["steps"]):
        b.event(
            "search.fisher_yates.swap",
            {"swap": swap_index, "i": i, "j": j},
        )
    b.event(
        "search.fisher_yates.result",
        {
            "seed": seed,
            "result_seed": shuffled["seed"],
            "items": ",".join(shuffled["items"]),
            "swaps": len(shuffled["steps"]),
        },
    )

    b.next_tick()
    grouped_candidates = [
        {"id": "a", "weight": 3, "group_key": 1},
        {"id": "b", "weight": 5, "group_key": 1},
        {"id": "c", "weight": 2, "group_key": 0},
    ]
    grouped = m.pick_grouped(seed, grouped_candidates)
    b.rng("search.grouped.step1", grouped["step1"], bits=32)
    b.rng("search.grouped.result", grouped["seed"], bits=32)
    b.event(
        "search.pick_grouped",
        {
            "seed": seed,
            "picked_id": grouped["picked_id"],
            "group_index": grouped["group_index"],
            "member_index": grouped["member_index"],
            "group_roll": grouped["group_roll"],
            "group_total": grouped["group_total"],
            "result_seed": grouped["seed"],
        },
    )

    weighted_candidates = [
        {"id": "x", "weight": 2},
        {"id": "y", "weight": 5},
        {"id": "z", "weight": 1},
    ]
    weighted = m.pick_weighted(seed, weighted_candidates)
    b.rng("search.weighted", weighted["seed"], bits=32)
    b.event(
        "search.pick_weighted",
        {
            "seed": seed,
            "picked_id": weighted["picked_id"],
            "roll": weighted["roll"],
            "total": weighted["total"],
            "result_seed": weighted["seed"],
        },
    )

    slot = m.slot_choice(seed, 60, True, True)
    b.rng("search.slot_choice", slot["seed"], bits=32)
    b.event(
        "search.slot_choice",
        {
            "seed": seed,
            "cap": 60,
            "roll": slot["roll"],
            "category": slot["category"] or "",
            "result_seed": slot["seed"],
        },
    )

    # -- U02/U04/U20 soul acquisition ----------------------------------------
    b.next_tick()
    soul_state: Dict[str, Any] = {"acquired": {}, "recent": [], "spawn": []}
    progress: Dict[str, Any] = {"coins": 120, "rate": 1.5}
    soul_s1 = {
        "id": "S1",
        "enabled": True,
        "unique": False,
        "base_coin": 50,
        "spawn_gate": {"f32": 1.0, "d4": 0, "d8": 0, "dc": 0, "d10": 0, "d30": 0},
    }
    acq = m.acquire_soul(soul_state, soul_s1, progress)
    counters["soul_acquisitions"] += 1 if acq["ok"] else 0
    b.event(
        "search.acquire_soul",
        {
            "case": "non_unique_cost_and_suppressed_spawn",
            "ok": acq["ok"],
            "reason": acq["reason"] or "",
            "required": acq["required"] if acq["required"] is not None else -1,
            "coins": progress["coins"],
            "acquired": soul_state["acquired"].get("S1", 0),
            "spawn_count": len(soul_state["spawn"]),
            "events": _events_text(acq["events"]),
        },
    )
    b.score("coin", progress["coins"], delta=-75, reason="soul_cost_S1")

    b.next_tick()
    acq = m.acquire_soul(soul_state, soul_s1, progress)
    b.event(
        "search.acquire_soul",
        {
            "case": "non_unique_already_acquired",
            "ok": acq["ok"],
            "reason": acq["reason"] or "",
            "required": acq["required"] if acq["required"] is not None else -1,
            "coins": progress["coins"],
            "acquired": soul_state["acquired"].get("S1", 0),
            "spawn_count": len(soul_state["spawn"]),
            "events": _events_text(acq["events"]),
        },
    )

    b.next_tick()
    soul_s2 = {
        "id": "S2",
        "enabled": True,
        "unique": True,
        "base_coin": 100,
        "spawn_gate": {"f32": 0.5, "d4": 0, "d8": 0, "dc": 0, "d10": 0, "d30": 0},
    }
    acq = m.acquire_soul(soul_state, soul_s2, progress)
    b.event(
        "search.acquire_soul",
        {
            "case": "unique_insufficient_coin",
            "ok": acq["ok"],
            "reason": acq["reason"] or "",
            "required": acq["required"] if acq["required"] is not None else -1,
            "coins": progress["coins"],
            "acquired": soul_state["acquired"].get("S2", 0),
            "spawn_count": len(soul_state["spawn"]),
            "events": _events_text(acq["events"]),
        },
    )

    b.next_tick()
    progress["coins"] = 300
    acq = m.acquire_soul(soul_state, soul_s2, progress)
    counters["soul_acquisitions"] += 1 if acq["ok"] else 0
    b.event(
        "search.acquire_soul",
        {
            "case": "unique_success_spawn_appended",
            "ok": acq["ok"],
            "reason": acq["reason"] or "",
            "required": acq["required"] if acq["required"] is not None else -1,
            "coins": progress["coins"],
            "acquired": soul_state["acquired"].get("S2", 0),
            "spawn_count": len(soul_state["spawn"]),
            "events": _events_text(acq["events"]),
        },
    )
    b.score("coin", progress["coins"], delta=-150, reason="soul_cost_S2")

    b.next_tick()
    acq = m.acquire_soul(soul_state, soul_s2, progress)
    counters["soul_acquisitions"] += 1 if acq["ok"] else 0
    b.event(
        "search.acquire_soul",
        {
            "case": "unique_reacquire_allowed",
            "ok": acq["ok"],
            "reason": acq["reason"] or "",
            "required": acq["required"] if acq["required"] is not None else -1,
            "coins": progress["coins"],
            "acquired": soul_state["acquired"].get("S2", 0),
            "spawn_count": len(soul_state["spawn"]),
            "events": _events_text(acq["events"]),
        },
    )
    b.score("coin", progress["coins"], delta=-150, reason="soul_cost_S2")

    b.next_tick()
    disabled = {
        "id": "S3",
        "enabled": False,
        "unique": False,
        "base_coin": 10,
    }
    acq = m.acquire_soul(soul_state, disabled, progress)
    b.event(
        "search.acquire_soul",
        {
            "case": "soul_disabled",
            "ok": acq["ok"],
            "reason": acq["reason"] or "",
            "required": acq["required"] if acq["required"] is not None else -1,
            "coins": progress["coins"],
            "acquired": soul_state["acquired"].get("S3", 0),
            "spawn_count": len(soul_state["spawn"]),
            "events": _events_text(acq["events"]),
        },
    )
    acq = m.acquire_soul(soul_state, None, progress)
    b.event(
        "search.acquire_soul",
        {
            "case": "soul_null",
            "ok": acq["ok"],
            "reason": acq["reason"] or "",
            "required": -1,
            "coins": progress["coins"],
            "acquired": 0,
            "spawn_count": len(soul_state["spawn"]),
            "events": _events_text(acq["events"]),
        },
    )
    acq = m.acquire_soul(
        {"acquired": {}, "recent": [], "spawn": []},
        {"id": "S4", "enabled": True, "unique": False, "base_coin": 1},
        None,
    )
    b.event(
        "search.acquire_soul",
        {
            "case": "progress_null",
            "ok": acq["ok"],
            "reason": acq["reason"] or "",
            "required": -1,
            "coins": -1,
            "acquired": 0,
            "spawn_count": 0,
            "events": _events_text(acq["events"]),
        },
    )

    # -- U03 soul eligibility gates -----------------------------------------
    b.next_tick()
    elig_ctx = {"acquired": {"S1": 1}, "level": 1, "phase": 1, "final_flag": False}
    elig_cases: List[Tuple[str, Dict[str, Any], Dict[str, Any]]] = [
        ("non_unique_acquired_blocked", dict(soul_s1), dict(elig_ctx)),
        ("unique_acquired_allowed", dict(soul_s2), dict(elig_ctx)),
        ("min_level_blocked", {"id": "E1", "min_level": 2}, dict(elig_ctx)),
        ("allowed_levels_blocked", {"id": "E2", "allowed_levels": [2, 3]}, dict(elig_ctx)),
        (
            "required_soul_missing",
            {"id": "E3", "required_souls": ["KEY_X"]},
            dict(elig_ctx),
        ),
        (
            "required_soul_present",
            {"id": "E4", "required_souls": ["S1"]},
            dict(elig_ctx),
        ),
        ("required_flag_blocked", {"id": "E5", "required_flag": True}, dict(elig_ctx)),
        ("phase_blocked", {"id": "E6", "min_phase": 2}, dict(elig_ctx)),
        (
            "final_flag_blocked",
            {"id": "E7", "final_level_flag": 1},
            dict(elig_ctx, has_final_level_flag=True),
        ),
    ]
    for case_id, soul, ctx in elig_cases:
        eligible = m.soul_eligibility(soul, ctx)
        b.event(
            "search.soul_eligibility",
            {"case": case_id, "eligible": eligible},
        )

    # -- U09 search count / U13 speed ---------------------------------------
    b.next_tick()
    updated = m.on_update_alcohol(35, 12, 5, 2)
    b.event(
        "search.on_update_alcohol",
        {
            "alcohol": 35,
            "denominator": 12,
            "max": 5,
            "old": 2,
            "value": updated["value"],
            "changed": updated["changed"],
            "broadcasts": "|".join(updated["broadcasts"]),
        },
    )

    reduced = m.reduce_search_count(3, 0)
    b.event(
        "search.reduce_search_count",
        {
            "case": "normal",
            "skip_flag": 0,
            "count": reduced["count"],
            "broadcast": reduced["broadcast"],
            "touched": reduced["touched"],
        },
    )
    b.score("search_count", reduced["count"], delta=-1, reason="reduce_search_count")

    reduced = m.reduce_search_count(2, 1)
    b.event(
        "search.reduce_search_count",
        {
            "case": "skip_flag_consumed",
            "skip_flag": 1,
            "count": reduced["count"],
            "broadcast": reduced["broadcast"],
            "touched": reduced["touched"],
            "skip_flag_after": reduced["skip_flag"],
        },
    )

    b.event(
        "search.can_search",
        {"count_2": m.is_can_search(2), "count_0": m.is_can_search(0)},
    )

    forced = m.force_end_search(2)
    b.event(
        "search.force_end_search",
        {
            "old": 2,
            "count": forced["count"],
            "broadcasts": "|".join(forced["broadcasts"]),
        },
    )
    b.score("search_count", forced["count"], delta=-2, reason="force_end_search")

    b.event(
        "search.save_count_clamp",
        {
            "sum_9": m.save_search_count_clamp(9),
            "sum_neg3": m.save_search_count_clamp(-3),
        },
    )

    b.event(
        "search.quantize_speed",
        {
            "q_97_5": m.quantize_search_speed(97.5),
            "q_50": m.quantize_search_speed(50.0),
            "q_200": m.quantize_search_speed(200.0),
        },
    )
    speed = m.search_speed(300.0, 110)
    b.event(
        "search.search_speed",
        {"base": 300.0, "pct": 110, "value": speed["value"], "bits": speed["bits"]},
    )

    # -- U14 confirm-finish-search ------------------------------------------
    b.next_tick()
    confirm_cases = [
        ("fam_in_room_stool", True, [], 1),
        ("silver_level1", False, ["KEY_SILVER"], 1),
        ("gold_level2", False, ["KEY_GOLD"], 2),
        ("silver_gold_level3", False, ["KEY_SILVER", "KEY_GOLD"], 3),
        ("default_fam_talk", False, [], 1),
    ]
    for case_id, fam_in_room, keys, level in confirm_cases:
        result = m.confirm_finish_search(fam_in_room, keys, level)
        b.event(
            "search.confirm_finish_search",
            {
                "case": case_id,
                "branch": result["branch"],
                "command": result["command"],
                "target": result.get("target") or "",
                "text_key": result.get("text_key") or "",
            },
        )

    # -- U19 key item grant --------------------------------------------------
    b.next_tick()
    key_state: Dict[str, Any] = {
        "current": ["KEY_SILVER"],
        "ever": ["KEY_SILVER"],
        "has_helper": True,
    }
    key_defs = {
        "KEY_SILVER": {"callbacks": []},
        "KEY_GOLD": {
            "callbacks": [{"active": True, "id": 7}, {"active": False, "id": 8}]
        },
    }
    granted = m.grant_key_item(key_state, "KEY_GOLD", key_defs, {})
    counters["key_grants"] += 1 if granted["ok"] else 0
    b.event(
        "search.grant_key_item",
        {
            "case": "gold_granted_special_notify",
            "ok": granted["ok"],
            "reason": granted["reason"],
            "newly_current": granted["newly_current"],
            "events": _events_text(granted["events"]),
            "current_count": len(key_state["current"]),
            "ever_count": len(key_state["ever"]),
        },
    )
    missing = m.grant_key_item(key_state, "KEY_NOPE", key_defs, {})
    b.event(
        "search.grant_key_item",
        {
            "case": "key_not_defined",
            "ok": missing["ok"],
            "reason": missing["reason"],
            "newly_current": False,
            "events": _events_text(missing["events"]),
            "current_count": len(key_state["current"]),
            "ever_count": len(key_state["ever"]),
        },
    )
    gated = m.grant_key_item(
        {"current": [], "ever": [], "has_helper": True},
        "KEY_GOLD",
        key_defs,
        {"challenge_mode": True},
    )
    b.event(
        "search.grant_key_item",
        {
            "case": "challenge_mode_gate",
            "ok": gated["ok"],
            "reason": gated["reason"],
            "newly_current": False,
            "events": _events_text(gated["events"]),
            "current_count": 0,
            "ever_count": 0,
        },
    )

    # -- U15 level advance ---------------------------------------------------
    b.next_tick()
    levels: Dict[int, Dict[str, Any]] = {
        1: {
            "enabled": True,
            "required_wins": 2,
            "required_keys": [{"active": True, "resolved_id": "KEY_SILVER"}],
            "require_script_approval": False,
        },
        2: {
            "enabled": True,
            "required_wins": 0,
            "required_keys": [],
            "lost_keys": ["KEY_SILVER"],
        },
    }
    cond_cases = [
        ("wins_short", levels[1], {"win_count": 1}, {"approved": False}, ["KEY_SILVER"]),
        ("missing_key", levels[1], {"win_count": 2}, {"approved": False}, ["KEY_GOLD"]),
        ("met", levels[1], {"win_count": 2}, {"approved": False}, ["KEY_SILVER"]),
        (
            "script_approval_required",
            dict(levels[1], require_script_approval=True),
            {"win_count": 0},
            {"approved": False},
            [],
        ),
        (
            "script_approved",
            dict(levels[1], require_script_approval=True),
            {"win_count": 0},
            {"approved": True},
            [],
        ),
    ]
    for case_id, rec, player, soul, owned in cond_cases:
        met = m.advance_condition_met(rec, player, soul, 0, owned)
        b.event("search.advance_condition", {"case": case_id, "met": met})

    player_state: Dict[str, Any] = {"level": 1, "win_count": 2, "coins": 1000}
    soul_state_adv: Dict[str, Any] = {"approved": False, "lock_319": False}
    owned_keys = ["KEY_SILVER"]
    advanced = m.try_advance_game_level(
        player_state, soul_state_adv, levels, owned_keys
    )
    counters["level_advances"] += 1 if advanced["ok"] else 0
    b.event(
        "search.advance_level",
        {
            "case": "advance_and_remove_lost_key",
            "ok": advanced["ok"],
            "reason": advanced["reason"],
            "level": advanced["level"],
            "removed": "|".join(advanced["removed"]),
            "win_count": player_state["win_count"],
            "owned_count": len(owned_keys),
            "approved_after": soul_state_adv["approved"],
        },
    )
    b.score("game_level", advanced["level"], delta=1, reason="round_start_advance")

    b.next_tick()
    locked = m.try_advance_game_level(
        {"level": 1, "win_count": 2, "coins": 1000},
        {"approved": True, "lock_319": True},
        levels,
        ["KEY_SILVER"],
    )
    b.event(
        "search.advance_level",
        {
            "case": "locked_flag",
            "ok": locked["ok"],
            "reason": locked["reason"],
            "level": locked["level"],
            "removed": "|".join(locked["removed"]),
        },
    )
    gate_fail = m.try_advance_game_level(
        {"level": 1, "win_count": 1, "coins": 1000},
        {"approved": False, "lock_319": False},
        levels,
        ["KEY_SILVER"],
    )
    b.event(
        "search.advance_level",
        {
            "case": "gate_not_met",
            "ok": gate_fail["ok"],
            "reason": gate_fail["reason"],
            "level": gate_fail["level"],
            "removed": "|".join(gate_fail["removed"]),
        },
    )
    maxed = m.try_advance_game_level(
        {"level": 2, "win_count": 0, "coins": 1000},
        {"approved": False, "lock_319": False},
        levels,
        [],
    )
    b.event(
        "search.advance_level",
        {
            "case": "max_level",
            "ok": maxed["ok"],
            "reason": maxed["reason"],
            "level": maxed["level"],
            "removed": "|".join(maxed["removed"]),
        },
    )

    # -- U10 challenge rounds ------------------------------------------------
    b.next_tick()
    # Recovered gate 0x144e13590 requires (win_count + 1) + N <= required_wins
    # (p06 oracle exact gates).  required_wins=20 lets both skip_5 calls below
    # pass while still exercising the cost-mismatch rejection first.
    challenge_data = {
        "max_level": 3,
        "cur_level": 3,
        "records": {
            "3": {
                "enabled": True,
                "required_wins": 20,
                "skip_options": {"5": 400, "10": 800},
            }
        },
    }
    challenge_player: Dict[str, Any] = {"level": 3, "win_count": 0, "coins": 1000}
    b.event(
        "search.challenge_lookup",
        {
            "n5": m.challenge_lookup_cost(challenge_data, 5),
            "n10": m.challenge_lookup_cost(challenge_data, 10),
            "n7": m.challenge_lookup_cost(challenge_data, 7),
        },
    )
    b.event(
        "search.can_advance_challenge",
        {
            "n5": m.can_advance_challenge(challenge_player, challenge_data, 5),
            "n10": m.can_advance_challenge(challenge_player, challenge_data, 10),
        },
    )
    mismatch = m.advance_challenge_rounds(
        challenge_player, challenge_data, 10, 399
    )
    b.event(
        "search.advance_challenge",
        {
            "case": "cost_mismatch",
            "ok": mismatch["ok"],
            "reason": mismatch["reason"],
            "coins": challenge_player["coins"],
            "win_count": challenge_player["win_count"],
        },
    )
    advanced_ch = m.advance_challenge_rounds(
        challenge_player, challenge_data, 5, 400
    )
    counters["challenge_advances"] += 1 if advanced_ch["ok"] else 0
    b.event(
        "search.advance_challenge",
        {
            "case": "skip_5",
            "ok": advanced_ch["ok"],
            "reason": advanced_ch.get("reason", ""),
            # p06 advance_challenge_rounds returns {"ok", "reason"} only; the
            # recovered command mutates the player dict in place.
            "coins": challenge_player["coins"],
            "win_count": challenge_player["win_count"],
            "touched_41a": challenge_player["touched_41a"],
        },
    )
    b.score("coin", challenge_player["coins"], delta=-400, reason="challenge_skip_5")
    b.score(
        "challenge_win_count",
        challenge_player["win_count"],
        delta=5,
        reason="challenge_skip_5",
    )
    b.next_tick()
    advanced_ch = m.advance_challenge_rounds(
        challenge_player, challenge_data, 5, 400
    )
    counters["challenge_advances"] += 1 if advanced_ch["ok"] else 0
    b.event(
        "search.advance_challenge",
        {
            "case": "skip_5_second",
            "ok": advanced_ch["ok"],
            "reason": advanced_ch.get("reason", ""),
            "coins": challenge_player["coins"],
            "win_count": challenge_player["win_count"],
            "touched_41a": challenge_player["touched_41a"],
        },
    )
    b.score("coin", challenge_player["coins"], delta=-400, reason="challenge_skip_5")
    b.score(
        "challenge_win_count",
        challenge_player["win_count"],
        delta=5,
        reason="challenge_skip_5",
    )

    counters["steps"] = b.steps
    return counters


# ---------------------------------------------------------------------------
# Scenario: recovered scoring / result logic (p07)
# ---------------------------------------------------------------------------


def build_scoring_flow(b: TraceBuilder, m: Any) -> Dict[str, Any]:
    counters: Dict[str, Any] = {}
    b.state("bar_round", "enter", raw="p16_agent38_scoring_model", stack_depth=1)

    rows = m.load_level_rows()
    rule = m.Rule()

    b.next_tick()
    normal_table = m.get_cumulative_xp_table(rows, 0, rule)
    hard_table = m.get_cumulative_xp_table(rows, 1, rule)
    max_level = m.max_player_level(rows, rule)
    b.event(
        "scoring.xp_table",
        {
            "difficulty": 0,
            "count": len(normal_table),
            "first": normal_table[0],
            "level2": normal_table[1],
            "max_xp": normal_table[-1],
        },
    )
    b.event(
        "scoring.xp_table",
        {
            "difficulty": 1,
            "count": len(hard_table),
            "first": hard_table[0],
            "level2": hard_table[1],
            "max_xp": hard_table[-1],
        },
    )
    b.event("scoring.max_player_level", {"level": max_level})
    counters["max_level"] = max_level
    counters["normal_max_xp"] = normal_table[-1]
    counters["hard_max_xp"] = hard_table[-1]

    b.next_tick()
    for difficulty, xp in [
        (0, 0),
        (0, 29),
        (0, 30),
        (0, 62),
        (0, 63),
        (1, 32),
        (1, 33),
        (1, 70),
        (1, 71),
    ]:
        level = m.calc_level_for_xp(xp, difficulty, rows, rule)
        b.event(
            "scoring.calc_level",
            {"difficulty": difficulty, "xp": xp, "level": level},
        )

    # -- AddBattleXP sequence ------------------------------------------------
    state = m.PlayerState(total_xp=0, level=1, coin=300, lp=0, max_lp=0)
    grants = 0
    for amount in (29, 34, 100):
        b.next_tick()
        prev_total = state.total_xp
        prev_level = state.level
        prev_lp = state.lp
        result = m.add_battle_xp(state, amount, rows, rule)
        grants += 1
        b.event(
            "scoring.battle_xp",
            {
                "amount": amount,
                "total_xp": result["total_xp"],
                "effective_xp": (
                    result["effective_xp"]
                    if result["effective_xp"] is not None
                    else -1
                ),
                "level": result["level"],
                "leveled_up": result["leveled_up"],
                "level_up_params": len(result["level_up_params"]),
                "lp": state.lp,
                "max_lp": state.max_lp,
                "alcohol_max": state.alcohol_max,
                "hand_limit": state.hand_limit,
                "trick_count": state.trick_count,
            },
        )
        b.score(
            "xp.total",
            result["total_xp"],
            delta=result["total_xp"] - prev_total,
            reason="battle_xp",
        )
        if result["level"] != prev_level:
            b.score(
                "player.level",
                result["level"],
                delta=result["level"] - prev_level,
                reason="battle_xp",
            )
        if state.lp != prev_lp:
            b.score(
                "player.lp",
                state.lp,
                delta=state.lp - prev_lp,
                reason="battle_xp",
            )
    counters["battle_xp_grants"] = grants
    counters["final_xp"] = state.total_xp
    counters["final_level"] = state.level

    b.next_tick()
    zero_state = m.PlayerState(
        total_xp=10,
        level=1,
        coin=300,
        run_alcohol_consumed=8,
        broadcast_flag=0,
    )
    zero_result = m.add_battle_xp(zero_state, 0, rows, rule)
    b.event(
        "scoring.battle_xp_zero",
        {
            "amount": 0,
            "total_xp": zero_result["total_xp"],
            "level": zero_result["level"],
            "leveled_up": zero_result["leveled_up"],
            "run_alcohol_consumed": zero_state.run_alcohol_consumed,
            "broadcast_flag": zero_state.broadcast_flag,
            "level_up_params": len(zero_result["level_up_params"]),
        },
    )

    # -- Result-screen mechanics --------------------------------------------
    b.next_tick()
    b.state("bar_round", "exit")
    b.state("result", "enter", raw="p16_agent38_scoring_model", **{"from": "bar_round"})

    victory_cases = [
        ("no_overkill", {"alcohol": 20, "alcohol_max": 30}, {"alcohol": 8}, 2, 1.0, 1.0, None),
        (
            "overkill_scaled_multipliers",
            {"alcohol": 45, "alcohol_max": 30},
            {"alcohol": 10},
            3,
            1.5,
            2.0,
            {"byte_0x120": 0},
        ),
        (
            "overkill_blocked_status_flag",
            {"alcohol": 45, "alcohol_max": 30},
            {"alcohol": 10},
            3,
            1.0,
            1.0,
            {"byte_0x120": 1},
        ),
        (
            "negative_level_multiplier",
            {"alcohol": 10, "alcohol_max": 30},
            {"alcohol": 5},
            -1,
            1.0,
            1.0,
            None,
        ),
        (
            "null_level_multiplier_fallback",
            {"alcohol": 10, "alcohol_max": 30},
            {"alcohol": 5},
            None,
            1.0,
            1.0,
            None,
        ),
        (
            "overkill_exact_margin",
            {"alcohol": 40, "alcohol_max": 30},
            {"alcohol": 0},
            1,
            1.0,
            1.0,
            {"byte_0x120": 0},
        ),
        (
            "overkill_below_margin",
            {"alcohol": 39, "alcohol_max": 30},
            {"alcohol": 0},
            1,
            1.0,
            1.0,
            {"byte_0x120": 0},
        ),
    ]
    for case_id, fam, player, level_multiplier, mult_a, mult_b, status in victory_cases:
        b.next_tick()
        outcome = m.calc_victory_coin_reward(
            fam, player, level_multiplier, rule, mult_a, mult_b, status
        )
        b.event(
            "scoring.victory_coin",
            {
                "case": case_id,
                "multiplier": outcome["multiplier"],
                "alcohol_sum": outcome["alcohol_sum"],
                "base": outcome["base"],
                "overkill": outcome["overkill"],
                "pre_multiplier_reward": outcome["pre_multiplier_reward"],
                "reward": outcome["reward"],
                "mult_a": mult_a,
                "mult_b": mult_b,
            },
        )
        b.score("victory_coin", outcome["reward"], reason=case_id)

    deck_cases = [
        (
            "pair_same_2",
            [{"alcohol": 10, "is_special": 0}, {"alcohol": 10, "is_special": 0}, {"alcohol": 5, "is_special": 1}],
            1.0,
            1.0,
        ),
        (
            "triple_same_3",
            [{"alcohol": 8, "is_special": 0}, {"alcohol": 8, "is_special": 0}, {"alcohol": 8, "is_special": 1}],
            1.0,
            1.0,
        ),
        (
            "triple_same_3_scaled",
            [{"alcohol": 8, "is_special": 0}, {"alcohol": 8, "is_special": 0}, {"alcohol": 8, "is_special": 1}],
            1.5,
            1.0,
        ),
        (
            "quad_same_4_no_type_bonus",
            [{"alcohol": 2, "is_special": 0}] * 4,
            1.0,
            1.0,
        ),
        ("empty", [], 1.0, 1.0),
        ("single_special", [{"alcohol": 3, "is_special": 1}], 1.0, 1.0),
    ]
    for case_id, components, mult_a, mult_b in deck_cases:
        b.next_tick()
        outcome = m.calc_drink_deck_bonus(components, mult_a, mult_b)
        b.event(
            "scoring.deck_bonus",
            {
                "case": case_id,
                "sum_alcohol": outcome["sum_alcohol"],
                "special_count": outcome["special_count"],
                "same_alcohol_count": outcome["same_alcohol_count"],
                "bonus": outcome["bonus"],
                "mult_a": mult_a,
                "mult_b": mult_b,
            },
        )
        b.score("deck_bonus", outcome["bonus"], reason=case_id)

    b.next_tick()
    for value in (5, 0, -5, -28):
        for leading_space in (False, True):
            text = m.make_signed_number_text(value, leading_space)
            b.event(
                "scoring.signed_text",
                {
                    "value": value,
                    "leading_space": leading_space,
                    "text": text,
                },
            )

    b.next_tick()
    for case_id, widget_exists, fade_active in [
        ("absent", False, False),
        ("exists_fading", True, True),
        ("exists_idle", True, False),
    ]:
        plan = m.plan_show_overkill_bonus(widget_exists, fade_active)
        b.event(
            "scoring.overkill_plan",
            {
                "case": case_id,
                "widget_exists": widget_exists,
                "fade_active": fade_active,
                "create_widget": plan["create_widget"],
                "call_show": plan["call_show"],
                "restart_slide": plan["restart_slide"],
                "set_text": plan["set_text"],
            },
        )

    overkill_cases = [
        ("excess_9_below_margin", {"alcohol": 39, "alcohol_max": 30}, {"byte_0x120": 0}),
        ("excess_10_exact_margin", {"alcohol": 40, "alcohol_max": 30}, {"byte_0x120": 0}),
        ("excess_15_status_flag_set", {"alcohol": 45, "alcohol_max": 30}, {"byte_0x120": 1}),
        ("fam_null", None, {"byte_0x120": 0}),
        ("player_status_null", {"alcohol": 45, "alcohol_max": 30}, None),
    ]
    overkill_true = 0
    for case_id, fam, status in overkill_cases:
        b.next_tick()
        verdict = m.is_fam_overkill(fam, status, rule)
        overkill_true += 1 if verdict else 0
        excess = m.get_excess_alcohol(fam)
        b.event(
            "scoring.overkill",
            {
                "case": case_id,
                "excess": excess,
                "margin": rule.overkill_margin,
                "overkill": verdict,
            },
        )
    counters["overkill_true_cases"] = overkill_true

    # -- WB_Coin count-up ----------------------------------------------------
    b.next_tick()
    current = 300
    goal = 1000
    step0 = m.wb_coin_step(current, goal)
    b.event(
        "scoring.wb_coin_plan",
        {"current": current, "goal": goal, "step": step0},
    )
    ticks = 0
    last_step = step0
    while current != goal and ticks < 500:
        last_step = m.wb_coin_step(current, goal)
        nxt = m.wb_coin_tick(current, goal)
        b.next_tick()
        b.score(
            "coin_display",
            nxt,
            delta=nxt - current,
            reason="wb_coin_tick",
        )
        current = nxt
        ticks += 1
    b.event(
        "scoring.wb_coin_done",
        {
            "goal": goal,
            "final": current,
            "ticks": ticks,
            "first_step": step0,
            "last_step": last_step,
        },
    )
    b.next_tick()
    down_step = m.wb_coin_step(100, 40)
    down_next = m.wb_coin_tick(100, 40)
    b.event(
        "scoring.wb_coin_down",
        {
            "current": 100,
            "goal": 40,
            "step": down_step,
            "next": down_next,
        },
    )
    counters["wb_coin_ticks"] = ticks
    counters["wb_coin_final"] = current
    counters["wb_coin_first_step"] = step0
    counters["steps"] = b.steps
    return counters


# ---------------------------------------------------------------------------
# Scenario: recovered Fam / skill runtime (p08)
# ---------------------------------------------------------------------------


def build_fam_flow(b: TraceBuilder, m: Any) -> Dict[str, Any]:
    counters: Dict[str, Any] = {"selector_singles": 0, "selector_combos": 0}
    b.state("bar_round", "enter", raw="p16_agent38_fam_model", stack_depth=1)

    unlocked = [
        {"drink_id": 1, "enabled": True, "is_special": True},
        {"drink_id": 2, "enabled": True, "is_special": True},
        {
            "drink_id": 3,
            "enabled": True,
            "is_special": True,
            "draw_only_by_transform": True,
        },
        {"drink_id": 104, "enabled": True, "is_special": False},
    ]

    # -- eligibility ---------------------------------------------------------
    b.next_tick()
    inner_cases = [
        ("no_requirements", {}),
        (
            "two_special_unlocked",
            {"required_unlocked_special_drink_count": 2},
        ),
        (
            "three_special_unlocked_excludes_transform",
            {"required_unlocked_special_drink_count": 3},
        ),
        (
            "required_ids_present",
            {"required_unlocked_drink_ids": [1, 104]},
        ),
        (
            "required_ids_missing",
            {"required_unlocked_drink_ids": [1, 9]},
        ),
    ]
    for case_id, item in inner_cases:
        verdict = m.eligible_inner(item, unlocked)
        b.event(
            "fam.eligible_inner",
            {"case": case_id, "eligible": verdict},
        )

    pct_item = {"required_fam_alcohol_percent": 50}
    eligible_cases = [
        ("below_percent_4_of_10", pct_item, 4, 10, False),
        ("exact_percent_5_of_10", pct_item, 5, 10, False),
        ("above_percent_8_of_10", pct_item, 8, 10, False),
        ("ignore_alcohol_condition", pct_item, 1, 10, True),
        ("max_zero_with_requirement", pct_item, 5, 0, False),
        (
            "ids_satisfied_and_percent",
            {"required_unlocked_drink_ids": [104], "required_fam_alcohol_percent": 50},
            5,
            10,
            False,
        ),
    ]
    for case_id, item, fam_alcohol, fam_max, ignore in eligible_cases:
        verdict = m.eligible(item, unlocked, fam_alcohol, fam_max, ignore)
        b.event(
            "fam.eligible",
            {
                "case": case_id,
                "alcohol": fam_alcohol,
                "alcohol_max": fam_max,
                "ignore": ignore,
                "eligible": verdict,
            },
        )

    # -- weight scaling ------------------------------------------------------
    b.next_tick()
    scaling_cases = [
        (0, 5, 10),
        (1, 5, 10),
        (1, 1, 3),
        (1, 15, 10),
        (1, 5, 0),
        (2, 5, 10),
        (2, 4, 10),
        (2, 5, 0),
        (7, 5, 10),
    ]
    for mode, alcohol, alcohol_max in scaling_cases:
        value = m.weight_scaling(mode, alcohol, alcohol_max)
        b.event(
            "fam.weight_scaling",
            {
                "mode": mode,
                "alcohol": alcohol,
                "alcohol_max": alcohol_max,
                "value": value,
            },
        )

    # -- weighted picker / RNG ----------------------------------------------
    b.next_tick()
    new_state, unit = m.rng_state_next(12345)
    b.rng("fam.selector_rng", new_state & 0xFFFFFFFF, bits=32)
    b.event(
        "fam.rng_state_next",
        {"state": 12345, "new_state": new_state & 0xFFFFFFFF, "unit": unit},
    )

    pick_items = [
        {"id": 1, "weight": 100.0},
        {"id": 2, "weight": 50.0},
        {"id": 3, "weight": 25.0},
    ]
    pick_weights = [100.0, 50.0, 25.0]
    for case_id, rand15 in [("rand15_1234", 1234), ("rand15_max", 32767)]:
        chosen, state_after = m.weighted_pick(
            pick_items, pick_weights, rng_state=None, rand15=rand15
        )
        b.event(
            "fam.weighted_pick_rand15",
            {
                "case": case_id,
                "rand15": rand15,
                "chosen_id": chosen["id"] if chosen is not None else -1,
                "rng_state": -1 if state_after is None else state_after,
            },
        )
    chosen, state_after = m.weighted_pick(
        pick_items, pick_weights, rng_state=12345
    )
    b.rng("fam.weighted_pick", state_after & 0xFFFFFFFF, bits=32)
    b.event(
        "fam.weighted_pick_rng",
        {
            "state": 12345,
            "chosen_id": chosen["id"] if chosen is not None else -1,
            "new_state": state_after & 0xFFFFFFFF,
        },
    )
    zero_scaled, _ = m.weighted_pick(
        pick_items, pick_weights, diff_weight_fn=lambda _item: 0.0, rand15=1234
    )
    b.event(
        "fam.weighted_pick_fallback",
        {
            "case": "zero_scaled_falls_back_to_raw",
            "chosen_id": zero_scaled["id"] if zero_scaled is not None else -1,
        },
    )
    none_chosen, none_state = m.weighted_pick(
        pick_items, [0.0, 0.0, 0.0], rand15=1234
    )
    b.event(
        "fam.weighted_pick_fallback",
        {
            "case": "zero_total_returns_null",
            "chosen_id": none_chosen["id"] if none_chosen is not None else -1,
            "rng_state": -1 if none_state is None else none_state,
        },
    )

    # -- cut-in category combiner -------------------------------------------
    b.next_tick()
    combine_cases = [
        ([1, 2], 5),
        ([1, 3], 6),
        ([2, 2], 7),
        ([2, 3], 8),
        ([3, 3], 9),
        ([0, 1], 1),
        ([0, 2], 2),
        ([0, 3], 3),
        ([1, 0], 0),
        ([1, None], 1),
        ([None, 1], 1),
        ([None, None], 0),
        ([0, 0], 0),
        ([1, 2, 3], 5),
    ]
    for categories, expected in combine_cases:
        result = m.combine_categories(categories)
        b.event(
            "fam.combine_categories",
            {
                "a": -1 if categories[0] is None else categories[0],
                "b": -1 if len(categories) < 2 or categories[1] is None else categories[1],
                "count": len(categories),
                "result": result,
                "matches_reference": result == expected,
            },
        )
    b.event(
        "fam.cutin_branch",
        {
            "category_0": m.cutin_script_branch(0),
            "category_4": m.cutin_script_branch(4),
        },
    )

    # -- gauge ---------------------------------------------------------------
    b.next_tick()
    gauge = m.GaugeState(gauge=0, overflow=0, max_field=3)
    gauge_ops = [
        ("add_2", lambda: gauge.add(2)),
        ("add_4_overflow", lambda: gauge.add(4)),
        ("add_1_overflow", lambda: gauge.add(1)),
        ("set_1", lambda: gauge.set(1)),
        ("reset_not_full", lambda: gauge.reset()),
        ("add_2_again", lambda: gauge.add(2)),
        ("add_2_full_overflow", lambda: gauge.add(2)),
        ("reset_carry", lambda: gauge.reset()),
    ]
    for case_id, operation in gauge_ops:
        operation()
        b.event(
            "fam.gauge",
            {
                "case": case_id,
                "gauge": gauge.gauge,
                "overflow": gauge.overflow,
                "max": gauge.max_value(),
                "full": gauge.is_full(),
                "broadcasts": len(gauge.broadcasts),
            },
        )
    counters["gauge_broadcasts"] = len(gauge.broadcasts)

    # -- blessing ------------------------------------------------------------
    b.next_tick()
    counts: Dict[int, int] = {7: 1}
    drinks = [
        {
            "drink_id": 7,
            "alcohol": 12,
            "applied_blessing_count": 0,
            "flags": 0,
        },
        {
            "drink_id": 7,
            "alcohol": 12,
            "applied_blessing_count": 0,
            "flags": 0x10200000,
        },
        {
            "drink_id": 7,
            "alcohol": 12,
            "applied_blessing_count": 0,
            "skip_applied": True,
        },
    ]
    before = m.blessed_alcohol(counts, drinks[0])
    updated, new_count = m.bless_drink_by_id(counts, 7, drinks, lambda _d: True)
    after = m.blessed_alcohol(counts, drinks[0])
    b.event(
        "fam.blessing",
        {
            "case": "increment_once_skips_flagged_and_skip",
            "before": before,
            "updated": updated,
            "new_count": new_count,
            "alcohol": drinks[0]["alcohol"],
            "applied": drinks[0]["applied_blessing_count"],
            "after": after,
            "flagged_alcohol": drinks[1]["alcohol"],
            "skipped_alcohol": drinks[2]["alcohol"],
        },
    )
    counts_cap = {9: 16}
    updated_cap, count_cap = m.bless_drink_by_id(
        counts_cap, 9, [{"drink_id": 9, "alcohol": 5}], lambda _d: True
    )
    b.event(
        "fam.blessing",
        {
            "case": "count_cap_16",
            "before": 0,
            "updated": updated_cap,
            "new_count": count_cap,
            "alcohol": 5,
            "applied": 0,
            "after": 0,
            "flagged_alcohol": 0,
            "skipped_alcohol": 0,
        },
    )
    counts_double = {10: 2}
    cap_drink = {"drink_id": 10, "alcohol": 60, "applied_blessing_count": 0, "flags": 0}
    updated_dbl, count_dbl = m.bless_drink_by_id(
        counts_double, 10, [cap_drink], lambda _d: True
    )
    b.event(
        "fam.blessing",
        {
            "case": "alcohol_clamped_99",
            "before": 0,
            "updated": updated_dbl,
            "new_count": count_dbl,
            "alcohol": cap_drink["alcohol"],
            "applied": cap_drink["applied_blessing_count"],
            "after": m.blessed_alcohol(counts_double, cap_drink),
            "flagged_alcohol": 0,
            "skipped_alcohol": 0,
        },
    )
    counters["bless_updates"] = (1 if updated else 0) + (1 if updated_dbl else 0)

    # -- costs ---------------------------------------------------------------
    b.next_tick()
    for case_id, value, mult_b, mult_c in [
        ("basic", 100, 1.5, 0.9),
        ("negative_b_fallback", 100, -1.0, 0.9),
        ("negative_c_fallback", 100, 1.0, -2.0),
        ("clamp_cap", 700000000, 1.0, 1.0),
    ]:
        cost = m.cost_scaler(value, mult_b, mult_c)
        b.event(
            "fam.cost_scaler",
            {
                "case": case_id,
                "value": value,
                "mult_b": mult_b,
                "mult_c": mult_c,
                "cost": cost,
            },
        )
    change_cases = [
        (
            "non_combo_third_change",
            dict(
                has_combo_or_partner=False,
                combo_cost_cached=-1,
                level_has_combos=True,
                combo_cost_lookup=40,
                change_count=2,
                base_change_cost=100,
                price_scale=1.0,
                fam_rule_change_mult=0.9,
            ),
        ),
        (
            "combo_lookup_cost",
            dict(
                has_combo_or_partner=True,
                combo_cost_cached=-1,
                level_has_combos=True,
                combo_cost_lookup=40,
                change_count=0,
                base_change_cost=100,
                price_scale=1.0,
                fam_rule_change_mult=0.9,
            ),
        ),
        (
            "combo_cached_cost",
            dict(
                has_combo_or_partner=True,
                combo_cost_cached=50,
                level_has_combos=True,
                combo_cost_lookup=40,
                change_count=0,
                base_change_cost=100,
                price_scale=1.0,
                fam_rule_change_mult=0.9,
            ),
        ),
        (
            "combo_no_combos_falls_back_base",
            dict(
                has_combo_or_partner=True,
                combo_cost_cached=-1,
                level_has_combos=False,
                combo_cost_lookup=40,
                change_count=1,
                base_change_cost=100,
                price_scale=1.0,
                fam_rule_change_mult=0.9,
            ),
        ),
    ]
    for case_id, kwargs in change_cases:
        cost = m.fam_rule_change_cost(**kwargs)
        b.event(
            "fam.rule_change_cost",
            {
                "case": case_id,
                "change_count": kwargs["change_count"],
                "base_change_cost": kwargs["base_change_cost"],
                "cost": cost,
            },
        )
    reroll_cases = [
        ("epoch_match_count0_free1", 0, 3, 3, 0, 1),
        ("epoch_match_count1_free1", 1, 3, 3, 0, 1),
        ("epoch_match_count2_free1", 2, 3, 3, 0, 1),
        ("epoch_mismatch_count5_free1", 5, 2, 3, 0, 1),
    ]
    for case_id, count, cache_epoch, current_epoch, cached_max, free_count in reroll_cases:
        cost, new_epoch, new_max = m.reroll_cost(
            base_cost=50,
            change_count=count,
            cache_epoch=cache_epoch,
            current_epoch=current_epoch,
            cached_max=cached_max,
            free_count=free_count,
            price_scale=1.0,
            reroll_mult=0.9,
        )
        b.event(
            "fam.reroll_cost",
            {
                "case": case_id,
                "count": count,
                "cache_epoch": cache_epoch,
                "current_epoch": current_epoch,
                "cached_max": cached_max,
                "free_count": free_count,
                "cost": cost,
                "new_cached_epoch": new_epoch,
                "new_cached_max": new_max,
            },
        )

    # -- selector ------------------------------------------------------------
    b.next_tick()
    selector_items = [
        {
            "id": 1,
            "enabled": True,
            "cutin_category": 1,
            "weight": 100.0,
            "weight_scaling": 0,
            "change_cost": 10,
        },
        {
            "id": 2,
            "enabled": True,
            "cutin_category": 2,
            "weight": 50.0,
            "weight_scaling": 1,
            "change_cost": 20,
            "required_fam_alcohol_percent": 50,
        },
        {
            "id": 3,
            "enabled": True,
            "cutin_category": 3,
            "weight": 25.0,
            "weight_scaling": 2,
            "change_cost": 30,
            "required_unlocked_special_drink_count": 2,
        },
        {
            "id": 4,
            "enabled": True,
            "cutin_category": 1,
            "weight": 10.0,
            "weight_scaling": 0,
            "change_cost": 40,
            "required_fam_alcohol_percent": 90,
        },
        {
            "id": 5,
            "enabled": True,
            "cutin_category": 2,
            "weight": 20.0,
            "weight_scaling": 2,
            "change_cost": 50,
            "required_unlocked_drink_ids": [104],
        },
        {
            "id": 6,
            "enabled": True,
            "cutin_category": 0,
            "weight": 15.0,
            "weight_scaling": 0,
            "change_cost": 60,
            "required_unlocked_special_drink_count": 3,
        },
    ]

    def summarize_selection(result: Dict[str, Any], case_id: str, **extra: Any) -> None:
        data: Dict[str, Any] = {
            "case": case_id,
            "is_combo": result["is_combo"],
            "combo_cost": result["combo_cost"],
            "item_id": result["item"]["id"] if result["item"] is not None else -1,
            "partner_id": (
                result["partner"]["id"] if result["partner"] is not None else -1
            ),
        }
        data.update(extra)
        b.event("fam.select_skill", data)
        if result["is_combo"]:
            counters["selector_combos"] += 1
        else:
            counters["selector_singles"] += 1

    # singles with eligibility / scaling filters
    single = m.select_skill(
        items=selector_items,
        combos=[],
        unlocked_drinks=unlocked,
        fam_alcohol=8,
        fam_alcohol_max=10,
        diff={},
        rand15_combo=0,
        rand15_single=0,
    )
    summarize_selection(single, "single_rand15_0", rand15_single=0, alcohol=8)
    single = m.select_skill(
        items=selector_items,
        combos=[],
        unlocked_drinks=unlocked,
        fam_alcohol=8,
        fam_alcohol_max=10,
        diff={},
        rand15_combo=0,
        rand15_single=29000,
    )
    summarize_selection(single, "single_rand15_29000", rand15_single=29000, alcohol=8)

    # explicit combo forced
    combo_explicit = {
        "b_random_pair": False,
        "item": selector_items[0],
        "partner": selector_items[1],
        "weight": 10.0,
        "weight_scaling": 0,
        "change_cost": 77,
    }
    forced_combo = m.select_skill(
        items=selector_items,
        combos=[combo_explicit],
        unlocked_drinks=unlocked,
        fam_alcohol=8,
        fam_alcohol_max=10,
        diff={},
        force_combo_attempt=True,
        rand15_combo=0,
        rand15_single=0,
    )
    summarize_selection(forced_combo, "explicit_combo_forced")

    # random-pair combo requires consecutive single picks to differ; the
    # boundary crossing at rand15_single=14246 exercises both sides of a
    # cumulative weight edge.
    combo_random = {
        "b_random_pair": True,
        "weight": 10.0,
        "weight_scaling": 0,
    }
    pair_combo = m.select_skill(
        items=selector_items,
        combos=[combo_random],
        unlocked_drinks=unlocked,
        fam_alcohol=8,
        fam_alcohol_max=10,
        diff={},
        force_combo_attempt=True,
        rand15_combo=0,
        rand15_single=14246,
    )
    summarize_selection(pair_combo, "random_pair_boundary", rand15_single=14246)

    # combo chance gate: 0.5 * 8/10 = 0.4; roll 10000/32768=0.305 < 0.4,
    # roll 20000/32768=0.610 > 0.4.
    for case_id, rand15_combo, expected_combo in [
        ("chance_hit", 10000, True),
        ("chance_miss", 20000, False),
    ]:
        result = m.select_skill(
            items=selector_items,
            combos=[combo_explicit],
            unlocked_drinks=unlocked,
            fam_alcohol=8,
            fam_alcohol_max=10,
            diff={"combo_chance": 0.5},
            force_combo_attempt=False,
            rand15_combo=rand15_combo,
            rand15_single=0,
        )
        summarize_selection(
            result,
            case_id,
            rand15_combo=rand15_combo,
            expected_combo=expected_combo,
        )

    # eligibility filter summary
    b.next_tick()
    eligible_ids: List[str] = []
    for item in selector_items:
        if m.eligible(item, unlocked, 8, 10):
            eligible_ids.append(str(item["id"]))
    b.event(
        "fam.selector_eligible",
        {
            "alcohol": 8,
            "alcohol_max": 10,
            "eligible_ids": ",".join(eligible_ids),
            "eligible_count": len(eligible_ids),
        },
    )
    b.event(
        "fam.selector_weight_scaling",
        {
            "id1_scale": m.weight_scaling(0, 8, 10),
            "id2_scale": m.weight_scaling(1, 8, 10),
            "id3_scale": m.weight_scaling(2, 8, 10),
            "id5_scale": m.weight_scaling(2, 8, 10),
        },
    )

    counters["steps"] = b.steps
    return counters


# ---------------------------------------------------------------------------
# Scenario registry / trace assembly
# ---------------------------------------------------------------------------

SCENARIOS: Dict[str, Dict[str, Any]] = {
    "p16_agent38_search_flow": {
        "provenance": "synthetic-p16-recovered-search-rules",
        "screens": ["search"],
        "final_screen": "search",
        "builder": build_search_flow,
        "description": (
            "Synthetic p16 recovered-model reference trace for p06 search rules: "
            "RNG draws, grouped/weighted/slot picks, soul acquisition gates, "
            "eligibility, search count, confirm-finish branches, key grant, "
            "round-start level advance and challenge skip rounds (model-derived, "
            "not an original capture)."
        ),
        "replay_description": (
            "Replay for the synthetic p16 search-rules recovered-model reference "
            "trace (p06 oracle outputs; not an original capture)."
        ),
        "entry_id": "p16_agent38.search_flow",
        "trace_name": "p16_agent38_search_flow",
    },
    "p16_agent38_scoring_flow": {
        "provenance": "synthetic-p16-recovered-scoring-rules",
        "screens": ["bar_round", "result"],
        "final_screen": "result",
        "builder": build_scoring_flow,
        "description": (
            "Synthetic p16 recovered-model reference trace for p07 scoring rules: "
            "cumulative XP tables, CalcLevelForXP boundaries, AddBattleXP "
            "level-ups, victory coin overkill/multiplier floors, deck bonus "
            "x1.5/x2 paths, signed number text, overkill margin/plan and WB_Coin "
            "count-up (model-derived, not an original capture)."
        ),
        "replay_description": (
            "Replay for the synthetic p16 scoring-rules recovered-model reference "
            "trace (p07 scoring model outputs; not an original capture)."
        ),
        "entry_id": "p16_agent38.scoring_flow",
        "trace_name": "p16_agent38_scoring_flow",
    },
    "p16_agent38_fam_flow": {
        "provenance": "synthetic-p16-recovered-fam-rules",
        "screens": ["bar_round"],
        "final_screen": "bar_round",
        "builder": build_fam_flow,
        "description": (
            "Synthetic p16 recovered-model reference trace for p08 Fam skill "
            "runtime rules: eligibility, weight scaling F32 ratios, selector RNG "
            "and weighted picks, category combiner, gauge overflow/reset, drink "
            "blessing caps, cost scaler/change/reroll costs and single/combo "
            "skill selection (model-derived, not an original capture)."
        ),
        "replay_description": (
            "Replay for the synthetic p16 Fam-rules recovered-model reference "
            "trace (p08 Fam model outputs; not an original capture)."
        ),
        "entry_id": "p16_agent38.fam_flow",
        "trace_name": "p16_agent38_fam_flow",
    },
}

# Stable canonical order used for corpus files and manifest entries.
SCENARIO_ORDER = (
    "p16_agent38_search_flow",
    "p16_agent38_scoring_flow",
    "p16_agent38_fam_flow",
)


class EmitError(ValueError):
    """Raised when replay spec / repository inputs are invalid."""


def _load_models(repo_root: Path) -> Tuple[Any, Any, Any, Any]:
    repo_text = str(repo_root)
    if repo_text not in sys.path:
        sys.path.insert(0, repo_text)
    from tools.gameplay import fam_runtime_model  # noqa: PLC0415
    from tools.gameplay import p06_search_rules_oracle  # noqa: PLC0415
    from tools.gameplay import p07_scoring_model  # noqa: PLC0415
    from tools.parity import schema  # noqa: PLC0415

    return schema, p06_search_rules_oracle, p07_scoring_model, fam_runtime_model


def build_trace(
    spec: Dict[str, Any],
    repo_root: Path,
    *,
    tick_rate_override: Optional[int] = None,
) -> List[Dict[str, Any]]:
    scenario = spec.get("scenario")
    meta = SCENARIOS.get(scenario)
    if meta is None:
        raise EmitError(f"unknown scenario {scenario!r}")
    screens = spec.get("screens")
    if screens != meta["screens"]:
        raise EmitError(
            f"replay screens {screens!r} do not match scenario {scenario!r} "
            f"expected {meta['screens']!r}"
        )
    tick_rate = tick_rate_override if tick_rate_override is not None else spec.get("tick_rate")
    if not isinstance(tick_rate, int) or isinstance(tick_rate, bool) or not (1 <= tick_rate <= 1000):
        raise EmitError(f"invalid tick_rate {tick_rate!r}")
    spec_id = spec.get("id")
    if not isinstance(spec_id, str) or not spec_id:
        raise EmitError("replay spec is missing a non-empty 'id'")

    schema, p06, p07, fam = _load_models(repo_root)
    builder = TraceBuilder()
    model = {
        "p16_agent38_search_flow": p06,
        "p16_agent38_scoring_flow": p07,
        "p16_agent38_fam_flow": fam,
    }[scenario]
    counters = meta["builder"](builder, model)

    header: Dict[str, Any] = {
        "type": "header",
        "schema": TRACE_SCHEMA,
        "scenario": scenario,
        "source": "synthetic",
        "provenance": meta["provenance"],
        "screens": list(screens),
        "tick_rate": tick_rate,
        "session": spec_id,
        "capture_tool": "p16_agent38_recovered_model_emitter",
        "evidence": _EVIDENCE,
    }
    description = spec.get("description")
    if isinstance(description, str) and description:
        if len(description) > 2000:
            raise EmitError("replay description exceeds 2000 characters")
        header["description"] = description
    else:
        header["description"] = meta["description"]

    summary: Dict[str, Any] = {
        "type": "summary",
        "tick": builder.tick,
        "result": "ok",
        "final_screen": meta["final_screen"],
        "counters": {
            **counters,
            "rng_draws": builder.rng_draw_total(),
            "body_records": len(builder.records),
        },
    }
    records = [header] + builder.records + [summary]
    errors = schema.validate_trace(records)
    if errors:
        raise EmitError("generated trace failed validation: " + "; ".join(errors[:5]))
    return records


def canonical_trace_text(records: Sequence[Dict[str, Any]]) -> str:
    return "".join(
        json.dumps(
            record,
            ensure_ascii=True,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
        for record in records
    )


def _read_json(path: Path, what: str) -> Any:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise EmitError(f"cannot read {what} {path}: {exc}") from exc
    try:
        return json.loads(raw)
    except Exception as exc:  # noqa: BLE001
        raise EmitError(f"invalid JSON in {what} {path}: {exc}") from exc


def _replay_spec_for(scenario: str, ticks: int) -> Dict[str, Any]:
    meta = SCENARIOS[scenario]
    return {
        "schema": REPLAY_SCHEMA,
        "id": meta["trace_name"],
        "scenario": scenario,
        "producer": "command",
        "argv": [
            "python",
            TRACE_REL,
            "--replay",
            "{replay}",
            "--out",
            "{out}",
            "--repo",
            "{repo}",
        ],
        "tick_rate": 60,
        "ticks": ticks,
        "screens": list(meta["screens"]),
        "description": meta["replay_description"],
        "timeout_s": 60,
    }


def write_corpus(repo_root: Path) -> Dict[str, Any]:
    """Deterministically write reference traces, replay specs and manifest."""
    repo_root = Path(repo_root).resolve()
    schema, _p06, _p07, _fam = _load_models(repo_root)
    parity_dir = repo_root / "tools" / "parity"
    trace_dir = parity_dir / CORPUS_SUBDIR
    replay_dir = parity_dir / REPLAY_SUBDIR
    trace_dir.mkdir(parents=True, exist_ok=True)
    replay_dir.mkdir(parents=True, exist_ok=True)

    entries: List[Dict[str, Any]] = []
    written: List[Dict[str, Any]] = []
    for scenario in SCENARIO_ORDER:
        meta = SCENARIOS[scenario]
        # First build with a provisional tick_rate; record count determines the
        # replay spec 'ticks' value (last tick + 1), which is header metadata
        # and does not affect body records.
        provisional = {
            "id": meta["trace_name"],
            "scenario": scenario,
            "screens": list(meta["screens"]),
            "tick_rate": 60,
            "description": meta["replay_description"],
        }
        records = build_trace(provisional, repo_root)
        last_tick = records[-1]["tick"]
        spec = _replay_spec_for(scenario, last_tick + 1)
        replay_rel = f"{REPLAY_SUBDIR}/{meta['trace_name']}.replay.json"
        replay_path = parity_dir / replay_rel
        replay_text = (
            json.dumps(spec, ensure_ascii=True, indent=2, sort_keys=True, allow_nan=False)
            + "\n"
        )
        replay_path.write_bytes(replay_text.encode("utf-8"))

        # Re-emit from the real replay spec so the corpus is byte-identical to
        # what the p14 command producer will execute.
        records = build_trace(_read_json(replay_path, "replay spec"), repo_root)
        trace_text = canonical_trace_text(records)
        trace_bytes = trace_text.encode("utf-8")
        trace_rel = f"{CORPUS_SUBDIR}/{meta['trace_name']}.jsonl"
        trace_path = parity_dir / trace_rel
        trace_path.write_bytes(trace_bytes)

        digest = hashlib.sha256(trace_bytes).hexdigest()
        entries.append(
            {
                "id": meta["entry_id"],
                "scenario": scenario,
                "path": trace_rel,
                "source": "synthetic",
                "provenance": meta["provenance"],
                "screens": list(meta["screens"]),
                "sha256": digest,
                "bytes": len(trace_bytes),
                "records": len(records),
                "tolerance_profile": "exact",
                "gate": True,
                "replay": replay_rel,
                "description": meta["description"],
                "added_by": "agent-38",
            }
        )
        written.append(
            {
                "id": meta["entry_id"],
                "path": trace_rel,
                "replay": replay_rel,
                "sha256": digest,
                "bytes": len(trace_bytes),
                "records": len(records),
                "last_tick": last_tick,
            }
        )

    manifest = {
        "schema": GOLDEN_INDEX_SCHEMA,
        "version": GOLDEN_INDEX_VERSION,
        "description": (
            "p16 agent-38 parity extension (separate from the main p14 corpus): "
            "synthetic recovered-model reference traces for search/scoring/Fam "
            "logic produced by tools/parity/p16_agent38_emit.py from the committed "
            "recovered p06/p07/p08 Python models. These are model-derived "
            "reference traces, not original executable captures."
        ),
        "entries": sorted(entries, key=lambda entry: entry["id"]),
    }
    manifest_text = (
        json.dumps(manifest, ensure_ascii=True, indent=2, sort_keys=True, allow_nan=False)
        + "\n"
    )
    manifest_path = parity_dir / MANIFEST_NAME
    manifest_path.write_bytes(manifest_text.encode("utf-8"))
    manifest_sha = hashlib.sha256(manifest_text.encode("utf-8")).hexdigest()

    # Validate with the p14 manifest validator when available.
    try:
        from tools.parity import goldens  # noqa: PLC0415

        errors = goldens.validate_manifest(manifest_path)
        if errors:
            raise EmitError("manifest validation failed: " + "; ".join(errors[:5]))
    except ImportError:  # pragma: no cover - schema/repo always has goldens
        pass

    return {
        "manifest": manifest_path.name,
        "manifest_sha256": manifest_sha,
        "entries": written,
        "schema": schema.TRACE_SCHEMA,
    }


def _parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="p16_agent38_emit.py",
        description="Emit deterministic synthetic p16 recovered-model parity traces.",
    )
    parser.add_argument("--replay", help="path to a dg-parity-replay-v1 command spec")
    parser.add_argument("--out", help="output JSONL trace path")
    parser.add_argument("--repo", default=None, help="repository root")
    parser.add_argument(
        "--write-corpus",
        action="store_true",
        help="rewrite reference traces, replay specs and the separate manifest",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _parse_args(argv)
    repo_root = (
        Path(args.repo).resolve()
        if args.repo
        else Path(__file__).resolve().parents[2]
    )
    try:
        if args.write_corpus:
            result = write_corpus(repo_root)
            print(
                "WROTE corpus manifest={manifest} entries={n} manifest_sha256={sha}".format(
                    manifest=result["manifest"],
                    n=len(result["entries"]),
                    sha=result["manifest_sha256"],
                )
            )
            for item in result["entries"]:
                print(
                    "  {id} path={path} replay={replay} records={records} "
                    "bytes={bytes} sha256={sha256}".format(**item)
                )
            return 0
        if not args.replay or not args.out:
            print(
                "usage: p16_agent38_emit.py --replay SPEC --out OUT [--repo REPO]",
                file=sys.stderr,
            )
            return 2
        spec = _read_json(Path(args.replay), "replay spec")
        if not isinstance(spec, dict):
            raise EmitError("replay spec must be a JSON object")
        records = build_trace(spec, repo_root)
        text = canonical_trace_text(records)
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(text.encode("utf-8"))
        return 0
    except EmitError as exc:
        print(f"p16_agent38_emit: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
