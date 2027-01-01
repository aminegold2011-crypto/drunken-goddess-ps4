#!/usr/bin/env python3
"""Deterministic p07 vector cases for scoring, difficulty, rank and result flow.

Pure-stdlib.  Every case names a runner in RUNNERS and JSON-serialisable inputs.
The runner invokes the recovered reference model in p07_scoring_model.py; the
validator sets/reruns expected outputs and stores them in
analysis/gameplay/scoring_vectors.json.
"""
from __future__ import annotations

import copy
import json
import math
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_GAMEPLAY = REPO_ROOT / "tools" / "gameplay"
if str(TOOLS_GAMEPLAY) not in sys.path:
    sys.path.insert(0, str(TOOLS_GAMEPLAY))

import p07_scoring_model as m  # noqa: E402

ROWS = m.load_level_rows()
SKILLS = m.load_skill_items()
RAW_LEVELS = m.load_game_levels()
KEY_ITEMS = m.load_key_items()
LEVELS = m.normalize_game_levels(RAW_LEVELS, KEY_ITEMS)
RULE_ASSET = m.load_rule_asset()


def canonical(obj: Any) -> Any:
    """Round-trip through JSON so tuples/dict keys match committed JSON."""
    return json.loads(json.dumps(obj, ensure_ascii=False, sort_keys=True))


def _rule(overrides: Optional[Dict[str, Any]] = None) -> Optional[m.Rule]:
    if overrides is None:
        return m.Rule()
    if overrides == "null":
        return None
    return m.Rule(copy.deepcopy(overrides))


def _rows(spec: Any = None) -> Optional[List[Dict[str, int]]]:
    if spec is None:
        return ROWS
    if spec == "null":
        return None
    return copy.deepcopy(spec)


def _state(overrides: Optional[Dict[str, Any]] = None) -> m.PlayerState:
    return m.PlayerState(**copy.deepcopy(overrides or {}))


def _float(spec: Any) -> float:
    if isinstance(spec, str):
        return {"nan": float("nan"), "inf": float("inf"), "-inf": float("-inf")}[spec]
    return float(spec)


def _item(inp: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if "item" in inp:
        return copy.deepcopy(inp["item"])
    if "item_id" in inp:
        return copy.deepcopy(SKILLS[int(inp["item_id"])])
    return None


def _make_level(spec: Dict[str, Any]) -> Dict[str, Any]:
    """Build a normalized level asset fixture from a compact spec."""
    base = {
        "name": spec.get("name", "DA_SyntheticLevel"),
        "level_index": spec.get("level_index", 1),
        "victory_coin_multiplier": spec.get("victory_coin_multiplier"),
        "norm": {
            "advance_condition": {
                "bEnabled": True,
                "bRequireScriptApproval": False,
                "RequiredLevelWinCount": 0,
                "RequiredKeyItems": [],
            },
            "challenge_skip_options": [],
            "key_items_lost_on_level_start": [],
            "key_items_returned_on_win": [],
            "rounds": [],
        },
    }
    norm = spec.get("norm") or {}
    for key in ("challenge_skip_options", "key_items_lost_on_level_start",
                "key_items_returned_on_win", "rounds"):
        if key in norm:
            base["norm"][key] = copy.deepcopy(norm[key])
    ac = spec.get("advance_condition") or norm.get("advance_condition")
    if ac:
        base["norm"]["advance_condition"].update(copy.deepcopy(ac))
    return base


def _levels(inp: Dict[str, Any]) -> List[Dict[str, Any]]:
    if "levels_spec" in inp:
        return [_make_level(s) for s in inp["levels_spec"]]
    return copy.deepcopy(LEVELS)


def _prog(inp: Dict[str, Any]) -> m.GameProgress:
    fields = {k: copy.deepcopy(inp[k]) for k in (
        "current_level", "win_count", "round_index", "cleared_round",
        "skip_resource", "disable_auto_advance", "pending_win", "pending_flag",
        "retry_continue_level", "challenge_bgm_level", "upcoming_level_hint",
    ) if k in inp}
    # round_wins is not a ctor arg
    return m.GameProgress(**fields)


def _prog_dict(p: m.GameProgress) -> Dict[str, Any]:
    return {
        "current_level": p.current_level,
        "win_count": p.win_count,
        "round_index": p.round_index,
        "cleared_round": p.cleared_round,
        "skip_resource": p.skip_resource,
        "disable_auto_advance": p.disable_auto_advance,
        "pending_win": p.pending_win,
        "pending_flag": p.pending_flag,
        "retry_continue_level": p.retry_continue_level,
        "challenge_bgm_level": p.challenge_bgm_level,
        "upcoming_level_hint": p.upcoming_level_hint,
        "level_advanced_this_start": p.level_advanced_this_start,
        "round_wins": {str(k): v for k, v in sorted(p.round_wins.items())},
        "events": list(p.events),
    }


def _sm(inp: Dict[str, Any]) -> m.SearchState:
    s = m.SearchState(inp.get("owned"), inp.get("ever"), inp.get("known_keys"))
    if inp.get("script_approval"):
        s.script_approval = True
    return s


# ---------------------------------------------------------------------------
# Runners: simple calls
# ---------------------------------------------------------------------------

def r_get_level_row(inp):
    return m.get_level_row(_rows(inp.get("rows")), int(inp["level"]))


def r_max_player_level(inp):
    return m.max_player_level(_rows(inp.get("rows")), _rule(inp.get("rule")))


def r_cumulative_xp_table(inp):
    return m.get_cumulative_xp_table(_rows(inp.get("rows")), int(inp["difficulty"]), _rule(inp.get("rule")))


def r_effective_total_xp(inp):
    return m.effective_total_xp(int(inp["total_xp"]), int(inp["difficulty"]), _rule(inp.get("rule")))


def r_calc_level_for_xp(inp):
    return m.calc_level_for_xp(int(inp["xp"]), int(inp["difficulty"]), _rows(inp.get("rows")), _rule(inp.get("rule")))


def r_apply_level_row(inp):
    st = _state(inp.get("state"))
    row = inp["row"] if "row" in inp else ROWS[int(inp["row_index"]) - 1]
    m.apply_level_row(st, row, _rule(inp.get("rule")),
                      int(inp.get("progress_2b0", 0)),
                      int(inp.get("progress_248", 0)))
    return {"state": st.as_dict(), "events": st.events}


def r_calc_cached_alcohol(inp):
    st = _state(inp.get("state"))
    return m.calc_cached_alcohol(st, _rule(inp.get("rule")),
                                 int(inp.get("progress_2b0", 0)),
                                 int(inp.get("progress_248", 0)))


def r_make_level_params_from_row(inp):
    row = inp["row"] if "row" in inp else ROWS[int(inp["row_index"]) - 1]
    return m.make_level_params_from_row(row)


def r_make_level_up_param_diff(inp):
    def resolve(r):
        if isinstance(r, dict):
            return r
        return ROWS[int(r) - 1]
    return m.make_level_up_param_diff(resolve(inp["old_row"]), resolve(inp["new_row"]))


def r_add_battle_xp(inp):
    st = _state(inp.get("state"))
    before_run = st.run_alcohol_consumed
    res = m.add_battle_xp(st, int(inp["amount"]), _rows(inp.get("rows")),
                          _rule(inp.get("rule")), inp.get("difficulty_arg"))
    return {"state": st.as_dict(), "events": st.events, "result": res,
            "run_before": before_run}


def r_get_difficulty_preview(inp):
    return m.get_difficulty_preview(_state(inp.get("state")), int(inp["difficulty"]),
                                    _rows(inp.get("rows")), _rule(inp.get("rule")))


def r_add_coin(inp):
    st = _state(inp.get("state"))
    ret = m.add_coin(st, int(inp["delta"]), _rule(inp.get("rule")),
                     bool(inp.get("broadcast_gain", True)))
    return {"return": ret, "state": st.as_dict(), "events": st.events}


def r_set_coin(inp):
    st = _state(inp.get("state"))
    ret = m.set_coin(st, int(inp["value"]), _rule(inp.get("rule")))
    return {"return": ret, "state": st.as_dict(), "events": st.events}


def r_get_excess_alcohol(inp):
    return m.get_excess_alcohol(copy.deepcopy(inp.get("fam")))


def r_is_fam_overkill(inp):
    return m.is_fam_overkill(copy.deepcopy(inp.get("fam")), copy.deepcopy(inp.get("player_status")),
                             _rule(inp.get("rule")))


def r_apply_coin_gained_multiplier(inp):
    return m.apply_coin_gained_multiplier(int(inp["reward"]), _float(inp["mult_a"]), _float(inp["mult_b"]))


def r_calc_victory_coin_reward(inp):
    return m.calc_victory_coin_reward(
        copy.deepcopy(inp.get("fam")), copy.deepcopy(inp.get("player")),
        inp.get("level_multiplier"), _rule(inp.get("rule")),
        _float(inp.get("mult_a", 1.0)), _float(inp.get("mult_b", 1.0)),
        copy.deepcopy(inp.get("player_status")))


def r_calc_drink_deck_bonus(inp):
    return m.calc_drink_deck_bonus(copy.deepcopy(inp.get("components") or []),
                                   _float(inp.get("mult_a", 1.0)), _float(inp.get("mult_b", 1.0)))


def r_make_signed_number_text(inp):
    return m.make_signed_number_text(int(inp["value"]), bool(inp["leading_space"]))


def r_build_rank_thresholds(inp):
    return m.build_rank_thresholds(_item(inp), int(inp["max_alcohol"]))


def r_is_pct_or_offset_mode(inp):
    return m.is_pct_or_offset_mode(_item(inp))


def r_rank_req_value(inp):
    return m.rank_req_value(int(inp["thr"]), float(inp["scale"]), int(inp["base"]), int(inp["adj"]))


def r_rank_adjustment_helper(inp):
    return m.rank_adjustment_helper(
        bool(inp["this_present"]), _item(inp), bool(inp["owner_present"]),
        bool(inp["owner_228_present"]), bool(inp["soul_subsystem_present"]),
        int(inp["soul_field_2bc"]), bool(inp["is_fam_skill"]))


def _trick_args(inp):
    item = _item(inp)
    return dict(
        this_present=bool(inp.get("this_present", True)), item=item,
        stored_rank=int(inp.get("stored_rank", 0)),
        progress_present=bool(inp.get("progress_present", True)),
        owner_present=bool(inp.get("owner_present", True)),
        owner_228_present=bool(inp.get("owner_228_present", True)),
        main_present=bool(inp.get("main_present", True)),
        player_present=bool(inp.get("player_present", True)),
        status_present=bool(inp.get("status_present", True)),
        current_alcohol=int(inp.get("current_alcohol", 0)),
        max_alcohol=int(inp.get("max_alcohol", 20)),
        scale=float(inp.get("scale", 1.0)), sign_base=int(inp.get("sign_base", 0)),
        soul_subsystem_present=bool(inp.get("soul_subsystem_present", False)),
        soul_field_2bc=int(inp.get("soul_field_2bc", 0)),
        is_fam_skill=bool(inp.get("is_fam_skill", False)),
    )


def r_get_effective_trick_rank(inp):
    return m.get_effective_trick_rank(**_trick_args(inp))


def r_get_effective_trick_required_alcohol(inp):
    return m.get_effective_trick_required_alcohol(**_trick_args(inp))


def r_skill_rank_ops(inp):
    rank_map = {int(k): int(v) for k, v in (inp.get("initial") or {}).items()}
    results = []
    for op in inp["ops"]:
        kind = op[0]
        if kind == "get":
            results.append(["get", int(op[1]), m.get_skill_rank_from_map(rank_map, int(op[1]))])
        elif kind == "set":
            results.append(["set", int(op[1]), int(op[2]), m.set_skill_rank(rank_map, int(op[1]), int(op[2]))])
        elif kind == "up":
            results.append(["up", int(op[1]), m.rank_up_skill(rank_map, int(op[1]))])
        elif kind == "reset":
            results.append(["reset", int(op[1]), m.reset_skill_rank(rank_map, int(op[1]))])
        else:
            raise ValueError(kind)
    return {"results": results, "map": [[k, rank_map[k]] for k in sorted(rank_map)]}


# ---------------------------------------------------------------------------
# Runners: difficulty / result flow (U16-U18)
# ---------------------------------------------------------------------------

def r_get_difficulty(inp):
    return m.get_difficulty(_state(inp.get("state")), _rule(inp.get("rule")),
                            bool(inp.get("demo_build", False)))


def r_resolve_retry_button_text(inp):
    return m.resolve_retry_button_text(bool(inp["hide_retry_button"]),
                                        inp.get("override_text"), inp["default_text"])


def r_is_level_up_only(inp):
    return m.is_level_up_only(int(inp["flag_byte_0x328"]))


def r_set_level_up_only(inp):
    return m.set_level_up_only(int(inp["flag_byte_0x328"]), bool(inp["value"]))


def r_challenge_check(inp):
    return m.challenge_check(bool(inp["subsystem_present"]), int(inp["challenge_flag_3f0"]),
                             bool(inp.get("demo_build", False)))


def r_get_retry_open_level_options(inp):
    return m.get_retry_open_level_options(
        has_gi=bool(inp.get("has_gi", True)), has_subsystem=bool(inp.get("has_subsystem", True)),
        challenge_flag_3f0=int(inp.get("challenge_flag_3f0", 0)),
        continue_flag_1b7=int(inp.get("continue_flag_1b7", 0)),
        flag_1d4=int(inp.get("flag_1d4", 0)), flag_1b5=int(inp.get("flag_1b5", 0)),
        demo_build=bool(inp.get("demo_build", False)))


def r_setup_challenge_game_over(inp):
    mode = inp.get("post_action")
    fn = None
    if mode is not None:
        ret = bool(mode)
        fn = lambda: ret
    res = m.setup_challenge_game_over(
        has_gi=bool(inp.get("has_gi", True)), has_subsystem=bool(inp.get("has_subsystem", True)),
        challenge_flag_3f0=int(inp.get("challenge_flag_3f0", 0)),
        post_action_fn=fn, post_action_returns=bool(inp.get("post_action_returns", False)),
        demo_build=bool(inp.get("demo_build", False)),
        flag_0x341=bool(inp.get("flag_0x341", False)))
    return res


def r_notify_growth_finished(inp):
    return m.notify_growth_finished(bool(inp["already_notified"]), inp.get("delegates") or [])


def r_apply_game_over_growth(inp):
    return m.apply_game_over_growth([bool(x) for x in inp["conds"]])


# ---------------------------------------------------------------------------
# Runners: U15 advance chain
# ---------------------------------------------------------------------------

def r_evaluate_advance_condition(inp):
    levels = _levels(inp)
    sm = _sm(inp)
    prog = _prog(inp)
    return m.evaluate_advance_condition(levels, sm, prog, int(inp.get("extra_wins", 0)))


def r_is_final_level_cleared(inp):
    return m.is_final_level_cleared(_levels(inp), _sm(inp), _prog(inp))


def r_set_current_game_level(inp):
    levels = _levels(inp)
    prog = _prog(inp)
    changed = m.set_current_game_level(levels, prog, int(inp["n"]))
    return {"changed": changed, "prog": _prog_dict(prog)}


def r_try_advance_game_level_on_round_start(inp):
    levels = _levels(inp)
    sm = _sm(inp)
    prog = _prog(inp)
    ret = m.try_advance_game_level_on_round_start(levels, sm, prog)
    return {"return": ret, "prog": _prog_dict(prog),
            "owned": list(sm.owned), "script_approval": sm.script_approval,
            "sm_events": list(sm.events)}


def r_remove_key_item(inp):
    sm = _sm(inp)
    ret = m.remove_key_item(sm, inp["key"])
    return {"return": ret, "owned": list(sm.owned), "events": list(sm.events)}


def r_get_returnable_key_items_on_current_win(inp):
    return m.get_returnable_key_items_on_current_win(_levels(inp), _prog(inp))


def r_grant_key_item(inp):
    levels = _levels(inp)
    sm = _sm(inp)
    prog = _prog(inp)
    ret = m.grant_key_item(levels, sm, prog, inp["key"])
    return {"return": ret, "owned": list(sm.owned), "ever": list(sm.ever),
            "events": list(sm.events)}


def r_return_key_item_on_current_win(inp):
    levels = _levels(inp)
    sm = _sm(inp)
    prog = _prog(inp)
    ret = m.return_key_item_on_current_win(levels, sm, prog, inp["key"])
    return {"return": ret, "owned": list(sm.owned), "ever": list(sm.ever),
            "pending": list(sm.pending), "events": list(sm.events)}


def _round_wins_in(inp):
    return {int(k): int(v) for k, v in (inp.get("round_wins") or {}).items()}


def r_advance_cleared_round_index(inp):
    prog = _prog(inp)
    prog.round_wins = _round_wins_in(inp)
    m.advance_cleared_round_index(prog)
    return _prog_dict(prog)


def r_reset_cleared_round_index(inp):
    prog = _prog(inp)
    prog.round_wins = _round_wins_in(inp)
    m.reset_cleared_round_index(prog)
    return _prog_dict(prog)


def r_get_round_data(inp):
    return m.get_round_data(_levels(inp), _prog(inp), int(inp["idx_1based"]))


def r_fam_table_queries(inp):
    levels = _levels(inp)
    prog = _prog(inp)
    return {
        "fam_table_game_level": m.get_fam_table_game_level(levels, prog),
        "upcoming_fam_table_game_level": m.get_upcoming_fam_table_game_level(levels, prog),
        "challenge_bgm_game_level": m.get_challenge_bgm_game_level(levels, prog),
    }


def r_challenge_skip_lookup(inp):
    return m.challenge_skip_lookup(_levels(inp), _prog(inp), int(inp["n"]))


def r_can_advance_challenge_rounds(inp):
    return m.can_advance_challenge_rounds(_levels(inp), _prog(inp), int(inp["n"]),
                                          bool(inp.get("client", False)))


def r_try_advance_challenge_rounds(inp):
    levels = _levels(inp)
    prog = _prog(inp)
    ret = m.try_advance_challenge_rounds(levels, prog, int(inp["a"]), int(inp["b"]),
                                         bool(inp.get("client", False)))
    return {"return": ret, "prog": _prog_dict(prog)}


def r_advance_challenge_rounds(inp):
    levels = _levels(inp)
    prog = _prog(inp)
    ret = m.advance_challenge_rounds(levels, prog, int(inp.get("count", 5)))
    return {"return": ret, "prog": _prog_dict(prog)}


def r_chobi_game_level_condition(inp):
    return m.chobi_game_level_condition(int(inp["op"]), int(inp["value"]), int(inp["current"]))


def r_approve_level_advance(inp):
    sm = _sm(inp)
    ret = m.approve_level_advance(sm)
    return {"return": ret, "script_approval": sm.script_approval}


# ---------------------------------------------------------------------------
# Runners: WB_OverkillBonus + WB_Coin + metadata snapshots
# ---------------------------------------------------------------------------

def r_overkill_widget_sequence(inp):
    d = inp.get("defaults") or {}
    w = m.OverkillWidgetState(
        slide_duration=float(d.get("slide_duration", 0.15)),
        slide_offset_x=float(d.get("slide_offset_x", -120.0)),
        fade_duration=float(d.get("fade_duration", 0.2)))
    if inp.get("has_bonus_text"):
        w.bonus_text = inp.get("bonus_text", "Overkill Bonus")
    out = []
    for op in inp["ops"]:
        name = op[0]
        if name == "show_start":
            w.show_start()
            out.append({"op": "show_start", "state": w.as_dict()})
        elif name == "hide":
            w.hide()
            out.append({"op": "hide", "state": w.as_dict()})
        elif name == "tick":
            w.tick(float(op[1]))
            out.append({"op": "tick", "dt": float(op[1]), "state": w.as_dict()})
        elif name == "set_text":
            ok = w.set_text(op[1])
            if ok:
                w.bonus_text = op[1]
            out.append({"op": "set_text", "text": op[1], "return": ok, "bonus_text": w.bonus_text})
        else:
            raise ValueError(name)
    return {"steps": out, "final": w.as_dict()}


def r_plan_show_overkill_bonus(inp):
    return m.plan_show_overkill_bonus(bool(inp["widget_exists"]), bool(inp["fade_active"]))


def r_wb_coin_step(inp):
    return m.wb_coin_step(int(inp["current"]), int(inp["goal"]))


def r_wb_coin_tick_sequence(inp):
    current = int(inp["current"])
    goal = int(inp["goal"])
    trace = []
    for _ in range(int(inp["steps"])):
        current = m.wb_coin_tick(current, goal)
        trace.append(current)
        if current == goal:
            break
    return {"trace": trace, "final": current, "reached": current == goal,
            "step_from_start": m.wb_coin_step(int(inp["current"]), goal)}


def r_rule_metadata(inp):
    ra = RULE_ASSET
    keys = inp.get("keys") or ["InitialAlcoholMax", "HardModifiers", "GameLevelDatas"]
    out = {
        "rule_cdo_defaults": {f"0x{k:02x}": v for k, v in sorted(m.RULE_CDO_DEFAULTS.items())},
        "default_modifiers": {k: v for k, v in sorted(m.DEFAULT_MODIFIERS.items())},
        "modifier_float_offsets": dict(m.MODIFIER_FLOAT_OFFSETS),
        "modifier_rule_offsets": dict(m.MODIFIER_RULE_OFFSETS),
        "default_modifiers_offsets": {f"0x{k:02x}": v for k, v in sorted(m.DEFAULT_MODIFIERS_OFFSETS.items())},
        "shipped_rule_asset": {k: ra.get(k) for k in keys},
        "shipped_rule_asset_key_count": len(ra),
        "victory_coin_multiplier_offset": m.GAME_LEVEL_VICTORY_COIN_MULTIPLIER_OFFSET,
        "victory_coin_multiplier_fallback": m.GAME_LEVEL_VICTORY_COIN_MULTIPLIER_FALLBACK,
    }
    return out


def r_level_descriptors(inp):
    return {
        "descriptors": copy.deepcopy(m.LEVEL_PARAM_DESCRIPTORS),
        "row1_params": m.make_level_params_from_row(ROWS[0]),
        "row1_to_row3_diff": m.make_level_up_param_diff(ROWS[0], ROWS[2]),
    }


def r_result_flow_snapshot(inp):
    keys = inp.get("keys") or list(m.RESULT_FLOW.keys())
    out = {}
    rf = m.RESULT_FLOW
    for path in keys:
        parts = path.split(".")
        cur = rf
        for p in parts:
            cur = cur[p]
        out[path] = copy.deepcopy(cur)
    return out


def r_data_audit(inp):
    return {
        "player_level_rows": len(ROWS),
        "player_level_keys": sorted(ROWS[0].keys()),
        "skill_item_count": len(SKILLS),
        "skill_rank_snapshot": [
            {"skill_item_id": sid, **{k: v for k, v in SKILLS[sid].items() if k != "asset"},
             "asset": SKILLS[sid]["asset"]}
            for sid in sorted(SKILLS)
        ],
        "game_levels": [
            {"name": lv["name"], "level_index": lv["level_index"],
             "victory_coin_multiplier": lv["victory_coin_multiplier"],
             "advance_condition": lv["norm"]["advance_condition"],
             "challenge_skip_options": lv["norm"]["challenge_skip_options"],
             "key_items_lost_on_level_start": lv["norm"]["key_items_lost_on_level_start"],
             "key_items_returned_on_win": lv["norm"]["key_items_returned_on_win"],
             "round_count": len(lv["norm"]["rounds"]),
             "first_round": lv["norm"]["rounds"][0] if lv["norm"]["rounds"] else None,
             "last_round": lv["norm"]["rounds"][-1] if lv["norm"]["rounds"] else None}
            for lv in LEVELS
        ],
        "overkill_widget_defaults": copy.deepcopy(m.OVERKILL_WIDGET_DEFAULTS),
    }


RUNNERS: Dict[str, Callable[[Dict[str, Any]], Any]] = {
    "get_level_row": r_get_level_row,
    "max_player_level": r_max_player_level,
    "cumulative_xp_table": r_cumulative_xp_table,
    "effective_total_xp": r_effective_total_xp,
    "calc_level_for_xp": r_calc_level_for_xp,
    "apply_level_row": r_apply_level_row,
    "calc_cached_alcohol": r_calc_cached_alcohol,
    "make_level_params_from_row": r_make_level_params_from_row,
    "make_level_up_param_diff": r_make_level_up_param_diff,
    "add_battle_xp": r_add_battle_xp,
    "get_difficulty_preview": r_get_difficulty_preview,
    "add_coin": r_add_coin,
    "set_coin": r_set_coin,
    "get_excess_alcohol": r_get_excess_alcohol,
    "is_fam_overkill": r_is_fam_overkill,
    "apply_coin_gained_multiplier": r_apply_coin_gained_multiplier,
    "calc_victory_coin_reward": r_calc_victory_coin_reward,
    "calc_drink_deck_bonus": r_calc_drink_deck_bonus,
    "make_signed_number_text": r_make_signed_number_text,
    "build_rank_thresholds": r_build_rank_thresholds,
    "is_pct_or_offset_mode": r_is_pct_or_offset_mode,
    "rank_req_value": r_rank_req_value,
    "rank_adjustment_helper": r_rank_adjustment_helper,
    "get_effective_trick_rank": r_get_effective_trick_rank,
    "get_effective_trick_required_alcohol": r_get_effective_trick_required_alcohol,
    "skill_rank_ops": r_skill_rank_ops,
    "get_difficulty": r_get_difficulty,
    "resolve_retry_button_text": r_resolve_retry_button_text,
    "is_level_up_only": r_is_level_up_only,
    "set_level_up_only": r_set_level_up_only,
    "challenge_check": r_challenge_check,
    "get_retry_open_level_options": r_get_retry_open_level_options,
    "setup_challenge_game_over": r_setup_challenge_game_over,
    "notify_growth_finished": r_notify_growth_finished,
    "apply_game_over_growth": r_apply_game_over_growth,
    "evaluate_advance_condition": r_evaluate_advance_condition,
    "is_final_level_cleared": r_is_final_level_cleared,
    "set_current_game_level": r_set_current_game_level,
    "try_advance_game_level_on_round_start": r_try_advance_game_level_on_round_start,
    "remove_key_item": r_remove_key_item,
    "get_returnable_key_items_on_current_win": r_get_returnable_key_items_on_current_win,
    "grant_key_item": r_grant_key_item,
    "return_key_item_on_current_win": r_return_key_item_on_current_win,
    "advance_cleared_round_index": r_advance_cleared_round_index,
    "reset_cleared_round_index": r_reset_cleared_round_index,
    "get_round_data": r_get_round_data,
    "fam_table_queries": r_fam_table_queries,
    "challenge_skip_lookup": r_challenge_skip_lookup,
    "can_advance_challenge_rounds": r_can_advance_challenge_rounds,
    "try_advance_challenge_rounds": r_try_advance_challenge_rounds,
    "advance_challenge_rounds": r_advance_challenge_rounds,
    "chobi_game_level_condition": r_chobi_game_level_condition,
    "approve_level_advance": r_approve_level_advance,
    "overkill_widget_sequence": r_overkill_widget_sequence,
    "plan_show_overkill_bonus": r_plan_show_overkill_bonus,
    "wb_coin_step": r_wb_coin_step,
    "wb_coin_tick_sequence": r_wb_coin_tick_sequence,
    "rule_metadata": r_rule_metadata,
    "level_descriptors": r_level_descriptors,
    "result_flow_snapshot": r_result_flow_snapshot,
    "data_audit": r_data_audit,
}


def _v(case_id: str, units: List[str], runner: str, inputs: Dict[str, Any]) -> Dict[str, Any]:
    return {"id": case_id, "units": units, "runner": runner, "inputs": inputs}


SYN_ROWS_3 = [
    {"XPToThisLevel": 0, "XPToThisLevelHard": 0, "AlcoholMax": 10, "TrickCount": 0,
     "HandLimit": 2, "LP": 2, "SoulCapacity": 1, "SoulVariety": 1},
    {"XPToThisLevel": 10, "XPToThisLevelHard": 20, "AlcoholMax": 12, "TrickCount": 1,
     "HandLimit": 3, "LP": 3, "SoulCapacity": 2, "SoulVariety": 2},
    {"XPToThisLevel": 15, "XPToThisLevelHard": 25, "AlcoholMax": 99, "TrickCount": 9,
     "HandLimit": 4, "LP": 5, "SoulCapacity": 3, "SoulVariety": 3},
]

SYN_ROWS_NEG_HARD = [
    {"XPToThisLevel": 0, "XPToThisLevelHard": 0, "AlcoholMax": 10, "TrickCount": 0,
     "HandLimit": 2, "LP": 0, "SoulCapacity": 1, "SoulVariety": 1},
    {"XPToThisLevel": 5, "XPToThisLevelHard": -1, "AlcoholMax": 11, "TrickCount": 0,
     "HandLimit": 2, "LP": 0, "SoulCapacity": 1, "SoulVariety": 1},
    {"XPToThisLevel": 7, "XPToThisLevelHard": 9, "AlcoholMax": 12, "TrickCount": 0,
     "HandLimit": 2, "LP": 0, "SoulCapacity": 1, "SoulVariety": 1},
]

CASES: List[Dict[str, Any]] = []

# ---- H1/U01: cumulative XP table / prefix sums --------------------------------
CASES += [
    _v("H1_U01_001_cumulative_normal_real", ["H1", "U01"], "cumulative_xp_table", {"difficulty": 0}),
    _v("H1_U01_002_cumulative_hard_real", ["H1", "U01"], "cumulative_xp_table", {"difficulty": 1}),
    _v("H1_U01_003_cumulative_invalid_enum", ["H1", "U01"], "cumulative_xp_table", {"difficulty": 7}),
    _v("H1_U01_004_cumulative_override_5", ["H1", "U01"], "cumulative_xp_table",
       {"difficulty": 0, "rule": {"0x180": 5}}),
    _v("H1_U01_005_cumulative_override_above_count", ["H1", "U01"], "cumulative_xp_table",
       {"difficulty": 0, "rule": {"0x180": 99}}),
    _v("H1_U01_006_cumulative_override_zero_ignored", ["H1", "U01"], "cumulative_xp_table",
       {"difficulty": 0, "rule": {"0x180": 0}}),
    _v("H1_U01_007_cumulative_rows_null", ["H1", "U01"], "cumulative_xp_table",
       {"difficulty": 0, "rows": "null"}),
    _v("H1_U01_008_cumulative_synthetic_hard_negative_fallback", ["H1", "U01"], "cumulative_xp_table",
       {"difficulty": 1, "rows": SYN_ROWS_NEG_HARD}),
]

# ---- H2/U02: max level, level row indexing, CalcLevelForXP --------------------
CASES += [
    _v("H2_U02_001_max_level_real", ["H2", "U02"], "max_player_level", {}),
    _v("H2_U02_002_max_level_override_5", ["H2", "U02"], "max_player_level", {"rule": {"0x180": 5}}),
    _v("H2_U02_003_max_level_override_99_capped", ["H2", "U02"], "max_player_level", {"rule": {"0x180": 99}}),
    _v("H2_U02_004_max_level_override_neg_ignored", ["H2", "U02"], "max_player_level", {"rule": {"0x180": -3}}),
    _v("H2_U02_005_max_level_rows_null", ["H2", "U02"], "max_player_level", {"rows": "null"}),
    _v("H2_U02_006_max_level_rule_null", ["H2", "U02"], "max_player_level", {"rule": "null"}),
    _v("H2_U02_007_max_level_synthetic_3", ["H2", "U02"], "max_player_level", {"rows": SYN_ROWS_3}),
    _v("H4_U02_008_get_level_row_1", ["H2", "U02"], "get_level_row", {"level": 1}),
    _v("H4_U02_009_get_level_row_20", ["H2", "U02"], "get_level_row", {"level": 20}),
    _v("H4_U02_010_get_level_row_0_out_of_range", ["H2", "U02"], "get_level_row", {"level": 0}),
    _v("H4_U02_011_get_level_row_21_out_of_range", ["H2", "U02"], "get_level_row", {"level": 21}),
    _v("H4_U02_012_get_level_row_rows_null", ["H2", "U02"], "get_level_row", {"level": 1, "rows": "null"}),
    _v("H2_U02_013_calc_level_xp0_normal", ["H2", "U02"], "calc_level_for_xp", {"xp": 0, "difficulty": 0}),
    _v("H2_U02_014_calc_level_xp29_normal", ["H2", "U02"], "calc_level_for_xp", {"xp": 29, "difficulty": 0}),
    _v("H2_U02_015_calc_level_xp30_normal", ["H2", "U02"], "calc_level_for_xp", {"xp": 30, "difficulty": 0}),
    _v("H2_U02_016_calc_level_xp62_normal", ["H2", "U02"], "calc_level_for_xp", {"xp": 62, "difficulty": 0}),
    _v("H2_U02_017_calc_level_xp63_normal", ["H2", "U02"], "calc_level_for_xp", {"xp": 63, "difficulty": 0}),
    _v("H2_U02_018_calc_level_xp100_normal", ["H2", "U02"], "calc_level_for_xp", {"xp": 100, "difficulty": 0}),
    _v("H2_U02_019_calc_level_xp_huge_cap20", ["H2", "U02"], "calc_level_for_xp", {"xp": 2147483647, "difficulty": 0}),
    _v("H2_U02_020_calc_level_xp32_hard", ["H2", "U02"], "calc_level_for_xp", {"xp": 32, "difficulty": 1}),
    _v("H2_U02_021_calc_level_xp33_hard", ["H2", "U02"], "calc_level_for_xp", {"xp": 33, "difficulty": 1}),
    _v("H2_U02_022_calc_level_xp70_hard", ["H2", "U02"], "calc_level_for_xp", {"xp": 70, "difficulty": 1}),
    _v("H2_U02_023_calc_level_xp71_hard", ["H2", "U02"], "calc_level_for_xp", {"xp": 71, "difficulty": 1}),
    _v("H2_U02_024_calc_level_invalid_enum_normal", ["H2", "U02"], "calc_level_for_xp", {"xp": 30, "difficulty": 7}),
    _v("H2_U02_025_calc_level_rows_null", ["H2", "U02"], "calc_level_for_xp", {"xp": 500, "difficulty": 0, "rows": "null"}),
    _v("H2_U02_026_calc_level_synthetic_override", ["H2", "U02"], "calc_level_for_xp",
       {"xp": 10, "difficulty": 0, "rows": SYN_ROWS_3, "rule": {"0x180": 2}}),
]

# ---- H3/U03: GetEffectiveTotalXP + AddBattleXP ---------------------------------
CASES += [
    _v("H3_U03_001_effective_xp_normal", ["H3", "U03"], "effective_total_xp", {"total_xp": 37, "difficulty": 0}),
    _v("H3_U03_002_effective_xp_hard_shipped_mult_1", ["H3", "U03"], "effective_total_xp",
       {"total_xp": 37, "difficulty": 1}),
    _v("H3_U03_003_effective_xp_hard_mult_1_5_floor", ["H3", "U03"], "effective_total_xp",
       {"total_xp": 39, "difficulty": 1, "rule": {"modifiers": {"XPMultiplier": 1.5}}}),
    _v("H3_U03_004_effective_xp_hard_mult_1_5_exact", ["H3", "U03"], "effective_total_xp",
       {"total_xp": 40, "difficulty": 1, "rule": {"modifiers": {"XPMultiplier": 1.5}}}),
    _v("H3_U03_005_effective_xp_hard_mult_bad_negative", ["H3", "U03"], "effective_total_xp",
       {"total_xp": 37, "difficulty": 1, "rule": {"modifiers": {"XPMultiplier": -2.0}}}),
    _v("H3_U03_006_effective_xp_negative_total_clamped0", ["H3", "U03"], "effective_total_xp",
       {"total_xp": -5, "difficulty": 0}),
    _v("H3_U03_007_effective_xp_saturate_intmax", ["H3", "U03"], "effective_total_xp",
       {"total_xp": 2147483647, "difficulty": 1, "rule": {"modifiers": {"XPMultiplier": 2.0}}}),
    _v("H3_U03_008_effective_xp_hard_rule_null", ["H3", "U03"], "effective_total_xp",
       {"total_xp": 37, "difficulty": 1, "rule": "null"}),
    _v("H3_U03_009_add_xp_early_out_zero_consumes_run", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 10, "level": 1, "run_alcohol_consumed": 8}, "amount": 0}),
    _v("H3_U03_010_add_xp_early_out_zero_broadcasts_flag", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 10, "level": 1, "run_alcohol_consumed": 8, "broadcast_flag": 0}, "amount": 0}),
    _v("H3_U03_011_add_xp_negative_amount_clamped0", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 10, "level": 1, "run_alcohol_consumed": 4}, "amount": -9}),
    _v("H3_U03_012_add_xp_rows_null_early_out", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 10, "level": 1, "run_alcohol_consumed": 4}, "amount": 50, "rows": "null"}),
    _v("H3_U03_013_add_xp_29_no_levelup", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 0, "level": 1, "lp": 0, "max_lp": 0}, "amount": 29}),
    _v("H3_U03_014_add_xp_30_level2", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 0, "level": 1, "lp": 0, "max_lp": 0}, "amount": 30}),
    _v("H3_U03_015_add_xp_63_level3_lp_diff", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 0, "level": 1, "lp": 0, "max_lp": 0}, "amount": 63}),
    _v("H3_U03_016_add_xp_100_level4_jump_diff", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 0, "level": 1, "lp": 0, "max_lp": 0,
                  "alcohol_max": 15, "hand_limit": 2}, "amount": 100}),
    _v("H3_U03_017_add_xp_state_level_already_high_no_levelup", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 100, "level": 4, "lp": 1, "max_lp": 1}, "amount": 1}),
    _v("H3_U03_018_add_xp_hard_difficulty_real", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 20, "level": 1, "difficulty": 1, "lp": 0, "max_lp": 0}, "amount": 12}),
    _v("H3_U03_019_add_xp_hard_custom_mult_1_5", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 0, "level": 1, "difficulty": 1, "lp": 0, "max_lp": 0},
        "amount": 39, "rule": {"modifiers": {"XPMultiplier": 1.5}}}),
    _v("H3_U03_020_add_xp_final_level_forces_hard", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 0, "level": 1, "difficulty": 0, "current_game_level": 5,
                  "lp": 0, "max_lp": 0}, "amount": 33}),
    _v("H3_U03_021_add_xp_synthetic_lp_carry_level2", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 0, "level": 1, "lp": 1, "max_lp": 2}, "amount": 10,
        "rows": SYN_ROWS_3}),
    _v("H3_U03_022_add_xp_synthetic_lp_carry_jump_level3", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 0, "level": 1, "lp": 1, "max_lp": 2}, "amount": 25,
        "rows": SYN_ROWS_3}),
    _v("H3_U03_023_add_xp_synthetic_clamps_alcohol_trick", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 0, "level": 1, "lp": 0, "max_lp": 0}, "amount": 25,
        "rows": SYN_ROWS_3}),
    _v("H3_U03_024_add_xp_intmax_cap", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 2147483640, "level": 1}, "amount": 100}),
    _v("H3_U03_025_add_xp_negative_total_stays_negative", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": -5, "level": 1}, "amount": 3}),
    _v("H3_U03_026_add_xp_one_shot_flag_already_set", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 0, "level": 1, "run_alcohol_consumed": 5, "broadcast_flag": 1},
        "amount": 30}),
    _v("H3_U03_027_add_xp_difficulty_arg_ignored", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 0, "level": 1, "difficulty": 0}, "amount": 30, "difficulty_arg": 1}),
    _v("H3_U03_028_add_xp_synthetic_hard_custom", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 0, "level": 1, "difficulty": 1}, "amount": 25,
        "rows": SYN_ROWS_3, "rule": {"modifiers": {"XPMultiplier": 2.0}}}),
]

# ---- H4/U04: level params / descriptor diff ------------------------------------
CASES += [
    _v("H4_U04_001_level_params_row1", ["H4", "U04"], "make_level_params_from_row", {"row_index": 1}),
    _v("H4_U04_002_level_params_row6", ["H4", "U04"], "make_level_params_from_row", {"row_index": 6}),
    _v("H4_U04_003_level_diff_1_to_3", ["H4", "U04"], "make_level_up_param_diff",
       {"old_row": 1, "new_row": 3}),
    _v("H4_U04_004_level_diff_1_to_6", ["H4", "U04"], "make_level_up_param_diff",
       {"old_row": 1, "new_row": 6}),
    _v("H4_U04_005_level_diff_1_to_2_no_diff", ["H4", "U04"], "make_level_up_param_diff",
       {"old_row": 1, "new_row": 2}),
    _v("H4_U04_006_level_diff_conditional_rows", ["H4", "U04"], "make_level_up_param_diff",
       {"old_row": {"AlcoholMax": 15, "TrickCount": 0, "HandLimit": 2, "LP": 0},
        "new_row": {"AlcoholMax": 15, "TrickCount": 1, "HandLimit": 2, "LP": 3}}),
    _v("H4_U04_007_descriptor_table_and_canonical_params", ["H4", "U04"], "level_descriptors", {}),
]

# ---- H5/U05: LP interpretation + preview ----------------------------------------
CASES += [
    _v("H5_U05_001_apply_row1_lp0", ["H5", "U05"], "apply_level_row", {"row_index": 1}),
    _v("H5_U05_002_apply_row3_lp1", ["H5", "U05"], "apply_level_row", {"row_index": 3}),
    _v("H5_U05_003_apply_row6_lp2_trick1", ["H5", "U05"], "apply_level_row", {"row_index": 6}),
    _v("H5_U05_004_apply_synthetic_caps", ["H5", "U05"], "apply_level_row",
       {"row": SYN_ROWS_3[2], "state": {"alcohol_max": 5}}),
    _v("H5_U05_005_apply_synthetic_alcohol_unchanged", ["H5", "U05"], "apply_level_row",
       {"row": SYN_ROWS_3[0], "state": {"alcohol_max": 10}}),
    _v("H6_U06_001_preview_start_real", ["H6", "U06"], "get_difficulty_preview",
       {"state": {"total_xp": 0, "level": 1, "coin": 300}, "difficulty": 0}),
    _v("H6_U06_002_preview_xp100_level4", ["H6", "U06"], "get_difficulty_preview",
       {"state": {"total_xp": 100, "level": 1, "coin": 123}, "difficulty": 0}),
    _v("H6_U06_003_preview_hard_xp33_level2", ["H6", "U06"], "get_difficulty_preview",
       {"state": {"total_xp": 33, "level": 1, "coin": 50}, "difficulty": 1}),
    _v("H6_U06_004_preview_hard_xp32_level1", ["H6", "U06"], "get_difficulty_preview",
       {"state": {"total_xp": 32, "level": 1, "coin": 50}, "difficulty": 1}),
    _v("H6_U06_005_preview_hard_custom_mult", ["H6", "U06"], "get_difficulty_preview",
       {"state": {"total_xp": 22, "level": 1, "coin": 50}, "difficulty": 1,
        "rule": {"modifiers": {"XPMultiplier": 1.5}}}),
    _v("H6_U06_006_preview_invalid_enum", ["H6", "U06"], "get_difficulty_preview",
       {"state": {"total_xp": 30, "level": 1, "coin": 50}, "difficulty": 9}),
    _v("H6_U06_007_preview_override_max_level", ["H6", "U06"], "get_difficulty_preview",
       {"state": {"total_xp": 500, "level": 1, "coin": 50}, "difficulty": 0,
        "rule": {"0x180": 5}}),
    _v("H6_U06_008_preview_rows_null", ["H6", "U06"], "get_difficulty_preview",
       {"state": {"total_xp": 30, "level": 4, "coin": 77}, "difficulty": 0, "rows": "null"}),
    _v("H6_U06_009_preview_synthetic_caps", ["H6", "U06"], "get_difficulty_preview",
       {"state": {"total_xp": 25, "level": 1, "coin": 9}, "difficulty": 0, "rows": SYN_ROWS_3}),
    _v("H6_U06_010_preview_coin_field_negative", ["H6", "U06"], "get_difficulty_preview",
       {"state": {"total_xp": 0, "level": 1, "coin": -5}, "difficulty": 0}),
]

# ---- H7/H8/H9/H10 + U08/U09/U10/U14/U12: coin, reward, deck, overkill --------
CASES += [
    _v("H10_U14_001_add_coin_gain", ["H10", "U14"], "add_coin",
       {"state": {"coin": 100, "broadcast_flag": 0}, "delta": 50}),
    _v("H10_U14_002_add_coin_clamp_cap_999", ["H10", "U14"], "add_coin",
       {"state": {"coin": 990}, "delta": 50}),
    _v("H10_U14_003_add_coin_clamp_zero", ["H10", "U14"], "add_coin",
       {"state": {"coin": 5}, "delta": -50}),
    _v("H10_U14_004_add_coin_zero_event", ["H10", "U14"], "add_coin",
       {"state": {"coin": 10}, "delta": -10}),
    _v("H10_U14_005_add_coin_noop_equal", ["H10", "U14"], "add_coin",
       {"state": {"coin": 10, "broadcast_flag": 0}, "delta": 0}),
    _v("H10_U14_006_add_coin_gain_no_broadcast", ["H10", "U14"], "add_coin",
       {"state": {"coin": 10}, "delta": 25, "broadcast_gain": False}),
    _v("H10_U14_007_add_coin_negative_state_to_zero_event", ["H10", "U14"], "add_coin",
       {"state": {"coin": -3}, "delta": 0}),
    _v("H10_U14_008_add_coin_int32_overflow_clamp", ["H10", "U14"], "add_coin",
       {"state": {"coin": 2147483640}, "delta": 100}),
    _v("H10_U14_009_add_coin_int32_underflow_clamp", ["H10", "U14"], "add_coin",
       {"state": {"coin": -2147483640}, "delta": -100}),
    _v("H10_U14_010_set_coin_lower", ["H10", "U14"], "set_coin",
       {"state": {"coin": 300, "broadcast_flag": 0}, "value": 120}),
    _v("H10_U14_011_set_coin_negative_clamp0_event", ["H10", "U14"], "set_coin",
       {"state": {"coin": 300}, "value": -7}),
    _v("H10_U14_012_set_coin_cap_999", ["H10", "U14"], "set_coin",
       {"state": {"coin": 300}, "value": 5000}),
    _v("H10_U14_013_set_coin_equal_noop", ["H10", "U14"], "set_coin",
       {"state": {"coin": 300, "broadcast_flag": 0}, "value": 300}),
    _v("H9_U10_001_excess_alcohol_positive", ["H9", "U10"], "get_excess_alcohol",
       {"fam": {"alcohol": 50, "alcohol_max": 30}}),
    _v("H9_U10_002_excess_alcohol_equal_zero", ["H9", "U10"], "get_excess_alcohol",
       {"fam": {"alcohol": 30, "alcohol_max": 30}}),
    _v("H9_U10_003_excess_alcohol_under_zero", ["H9", "U10"], "get_excess_alcohol",
       {"fam": {"alcohol": 20, "alcohol_max": 30}}),
    _v("H9_U10_004_excess_alcohol_null", ["H9", "U10"], "get_excess_alcohol", {"fam": None}),
    _v("H9_U10_005_overkill_below_margin", ["H9", "U10"], "is_fam_overkill",
       {"fam": {"alcohol": 49, "alcohol_max": 40}, "player_status": {"byte_0x120": 0}}),
    _v("H9_U10_006_overkill_equal_margin", ["H9", "U10"], "is_fam_overkill",
       {"fam": {"alcohol": 50, "alcohol_max": 40}, "player_status": {"byte_0x120": 0}}),
    _v("H9_U10_007_overkill_status_byte_nonzero", ["H9", "U10"], "is_fam_overkill",
       {"fam": {"alcohol": 60, "alcohol_max": 40}, "player_status": {"byte_0x120": 1}}),
    _v("H9_U10_008_overkill_fam_null", ["H9", "U10"], "is_fam_overkill",
       {"fam": None, "player_status": {"byte_0x120": 0}}),
    _v("H9_U10_009_overkill_status_null", ["H9", "U10"], "is_fam_overkill",
       {"fam": {"alcohol": 60, "alcohol_max": 40}, "player_status": None}),
    _v("H9_U10_010_overkill_margin_zero_effective_one", ["H9", "U10"], "is_fam_overkill",
       {"fam": {"alcohol": 41, "alcohol_max": 40}, "player_status": {"byte_0x120": 0},
        "rule": {"0xec": 0}}),
    _v("H9_U10_011_overkill_negative_margin_effective_one", ["H9", "U10"], "is_fam_overkill",
       {"fam": {"alcohol": 41, "alcohol_max": 40}, "player_status": {"byte_0x120": 0},
        "rule": {"0xec": -5}}),
    _v("H9_U10_012_overkill_custom_margin_20", ["H9", "U10"], "is_fam_overkill",
       {"fam": {"alcohol": 59, "alcohol_max": 40}, "player_status": {"byte_0x120": 0},
        "rule": {"0xec": 20}}),
    _v("H7_U08_001_victory_reward_default_mult", ["H7", "U08"], "calc_victory_coin_reward",
       {"fam": {"alcohol": 20, "alcohol_max": 50}, "player": {"alcohol": 10}}),
    _v("H7_U08_002_victory_reward_level_mult_3", ["H7", "U08"], "calc_victory_coin_reward",
       {"fam": {"alcohol": 20, "alcohol_max": 50}, "player": {"alcohol": 10},
        "level_multiplier": 3}),
    _v("H7_U08_003_victory_reward_level_mult_zero", ["H7", "U08"], "calc_victory_coin_reward",
       {"fam": {"alcohol": 20, "alcohol_max": 50}, "player": {"alcohol": 10},
        "level_multiplier": 0}),
    _v("H7_U08_004_victory_reward_negative_mult_clamped0", ["H7", "U08"], "calc_victory_coin_reward",
       {"fam": {"alcohol": 20, "alcohol_max": 50}, "player": {"alcohol": 10},
        "level_multiplier": -4}),
    _v("H7_U08_005_victory_reward_overkill", ["H7", "U08"], "calc_victory_coin_reward",
       {"fam": {"alcohol": 60, "alcohol_max": 40}, "player": {"alcohol": 10},
        "player_status": {"byte_0x120": 0}}),
    _v("H7_U08_006_victory_reward_overkill_blocked_by_status", ["H7", "U08"], "calc_victory_coin_reward",
       {"fam": {"alcohol": 60, "alcohol_max": 40}, "player": {"alcohol": 10},
        "player_status": {"byte_0x120": 1}}),
    _v("H7_U08_007_victory_reward_overkill_negative_per_clamped0", ["H7", "U08"], "calc_victory_coin_reward",
       {"fam": {"alcohol": 60, "alcohol_max": 40}, "player": {"alcohol": 10},
        "player_status": {"byte_0x120": 0}, "rule": {"0xf0": -5}}),
    _v("H7_U08_008_victory_reward_no_components", ["H7", "U08"], "calc_victory_coin_reward", {}),
    _v("H7_U08_009_victory_reward_multipliers_1_5_2", ["H7", "U08"], "calc_victory_coin_reward",
       {"fam": {"alcohol": 20, "alcohol_max": 50}, "player": {"alcohol": 10},
        "mult_a": 1.5, "mult_b": 2.0}),
    _v("H7_U08_010_victory_reward_multipliers_floor", ["H7", "U08"], "calc_victory_coin_reward",
       {"fam": {"alcohol": 7, "alcohol_max": 50}, "player": {"alcohol": 1},
        "mult_a": 1.1, "mult_b": 1.1}),
    _v("H7_U08_011_victory_reward_multiplier_negative_fallback", ["H7", "U08"], "calc_victory_coin_reward",
       {"fam": {"alcohol": 20, "alcohol_max": 50}, "player": {"alcohol": 10},
        "mult_a": -2.0, "mult_b": 2.0}),
    _v("H7_U08_012_victory_reward_multiplier_zero", ["H7", "U08"], "calc_victory_coin_reward",
       {"fam": {"alcohol": 20, "alcohol_max": 50}, "player": {"alcohol": 10},
        "mult_a": 0.0, "mult_b": 3.0}),
    _v("H7_U08_013_apply_multiplier_floor_60_1_1_1_1", ["H7", "U08"], "apply_coin_gained_multiplier",
       {"reward": 60, "mult_a": 1.1, "mult_b": 1.1}),
    _v("H7_U08_014_apply_multiplier_floor_61_1_5_1_5", ["H7", "U08"], "apply_coin_gained_multiplier",
       {"reward": 61, "mult_a": 1.5, "mult_b": 1.5}),
    _v("H7_U08_015_apply_multiplier_reward_zero", ["H7", "U08"], "apply_coin_gained_multiplier",
       {"reward": 0, "mult_a": 2.0, "mult_b": 2.0}),
    _v("H7_U08_016_apply_multiplier_reward_negative_unchanged", ["H7", "U08"], "apply_coin_gained_multiplier",
       {"reward": -5, "mult_a": 2.0, "mult_b": 2.0}),
    _v("H7_U08_017_apply_multiplier_negative_fallback", ["H7", "U08"], "apply_coin_gained_multiplier",
       {"reward": 10, "mult_a": -1.0, "mult_b": 3.0}),
    _v("H7_U08_018_apply_multiplier_nan_fallback", ["H7", "U08"], "apply_coin_gained_multiplier",
       {"reward": 10, "mult_a": "nan", "mult_b": 3.0}),
    _v("H7_U08_019_apply_multiplier_inf_fallback", ["H7", "U08"], "apply_coin_gained_multiplier",
       {"reward": 10, "mult_a": "inf", "mult_b": 3.0}),
    _v("H7_U08_020_apply_multiplier_saturate", ["H7", "U08"], "apply_coin_gained_multiplier",
       {"reward": 2147483647, "mult_a": 10.0, "mult_b": 10.0}),
    _v("H7_U08_021_apply_multiplier_float32_product_order", ["H7", "U08"], "apply_coin_gained_multiplier",
       {"reward": 7, "mult_a": 0.1, "mult_b": 3.0}),
    _v("H8_U09_001_deck_empty", ["H8", "U09"], "calc_drink_deck_bonus", {"components": []}),
    _v("H8_U09_002_deck_single_plain", ["H8", "U09"], "calc_drink_deck_bonus",
       {"components": [{"alcohol": 7}]}),
    _v("H8_U09_003_deck_single_special", ["H8", "U09"], "calc_drink_deck_bonus",
       {"components": [{"alcohol": 7, "is_special": 1}]}),
    _v("H8_U09_004_deck_pair_1_5x", ["H8", "U09"], "calc_drink_deck_bonus",
       {"components": [{"alcohol": 3}, {"alcohol": 3}]}),
    _v("H8_U09_005_deck_triple_2x", ["H8", "U09"], "calc_drink_deck_bonus",
       {"components": [{"alcohol": 3}, {"alcohol": 3}, {"alcohol": 3}]}),
    _v("H8_U09_006_deck_quad_no_multiplier", ["H8", "U09"], "calc_drink_deck_bonus",
       {"components": [{"alcohol": 3}, {"alcohol": 3}, {"alcohol": 3}, {"alcohol": 3}]}),
    _v("H8_U09_007_deck_pair_mixed_trunc", ["H8", "U09"], "calc_drink_deck_bonus",
       {"components": [{"alcohol": 3}, {"alcohol": 3}, {"alcohol": 1}]}),
    _v("H8_U09_008_deck_pair_special_both", ["H8", "U09"], "calc_drink_deck_bonus",
       {"components": [{"alcohol": 3, "is_special": 1}, {"alcohol": 3, "is_special": 2}]}),
    _v("H8_U09_009_deck_specials_and_pairs", ["H8", "U09"], "calc_drink_deck_bonus",
       {"components": [{"alcohol": 5, "is_special": 1}, {"alcohol": 5},
                       {"alcohol": 9, "is_special": 1}]}),
    _v("H8_U09_010_deck_negative_base_zero", ["H8", "U09"], "calc_drink_deck_bonus",
       {"components": [{"alcohol": -5}]}),
    _v("H8_U09_011_deck_multipliers_1_5_2", ["H8", "U09"], "calc_drink_deck_bonus",
       {"components": [{"alcohol": 3}, {"alcohol": 3}], "mult_a": 1.5, "mult_b": 2.0}),
    _v("H8_U09_012_deck_multiplier_negative_fallback", ["H8", "U09"], "calc_drink_deck_bonus",
       {"components": [{"alcohol": 3}, {"alcohol": 3}], "mult_a": -1.0, "mult_b": 2.0}),
    _v("H8_U09_013_deck_ignores_none_component", ["H8", "U09"], "calc_drink_deck_bonus",
       {"components": [None, {"alcohol": 4}, None]}),
    # 0x144deceb6 cmp byte ptr [rsi+0x48], 0: isSpecial is a byte, so only the
    # low 8 bits count (256 -> 0 not special; 257/-1 -> nonzero special).
    _v("H8_U09_014_deck_special_256_lowbyte_zero", ["H8", "U09"], "calc_drink_deck_bonus",
       {"components": [{"alcohol": 7, "is_special": 256}]}),
    _v("H8_U09_015_deck_special_257_lowbyte_one", ["H8", "U09"], "calc_drink_deck_bonus",
       {"components": [{"alcohol": 7, "is_special": 257}]}),
    _v("H8_U09_016_deck_special_neg1_lowbyte_ff", ["H8", "U09"], "calc_drink_deck_bonus",
       {"components": [{"alcohol": 7, "is_special": -1}]}),
    _v("H10_U14_014_coin_flow_win_and_draw_commands", ["H10", "U14"], "result_flow_snapshot",
       {"keys": ["event_scripts.CS_Battle_Win", "event_scripts.CS_Battle_Draw",
                 "event_scripts.CS_Battle_Lose", "add_coin_battle_win_bytecode",
                 "game_over_choice.coin_gating"]}),
    _v("U12_001_wb_coin_step_same", ["U12"], "wb_coin_step", {"current": 10, "goal": 10}),
    _v("U12_002_wb_coin_step_diff1", ["U12"], "wb_coin_step", {"current": 10, "goal": 11}),
    _v("U12_003_wb_coin_step_diff25", ["U12"], "wb_coin_step", {"current": 0, "goal": 25}),
    _v("U12_004_wb_coin_step_diff26", ["U12"], "wb_coin_step", {"current": 0, "goal": 26}),
    _v("U12_005_wb_coin_step_diff50", ["U12"], "wb_coin_step", {"current": 0, "goal": 50}),
    _v("U12_006_wb_coin_step_diff51", ["U12"], "wb_coin_step", {"current": 0, "goal": 51}),
    _v("U12_007_wb_coin_tick_up_10_to_60", ["U12"], "wb_coin_tick_sequence",
       {"current": 10, "goal": 60, "steps": 40}),
    _v("U12_008_wb_coin_tick_down_60_to_10", ["U12"], "wb_coin_tick_sequence",
       {"current": 60, "goal": 10, "steps": 40}),
    _v("U12_009_wb_coin_tick_small_gain", ["U12"], "wb_coin_tick_sequence",
       {"current": 0, "goal": 3, "steps": 10}),
    _v("U12_010_wb_coin_bytecode_and_end_semantics", ["U12"], "result_flow_snapshot",
       {"keys": ["widgets.WB_Coin"]}),
]

# ---- U18: MakeSignedNumberText + WB_MainGame_DrinkDeckBonus placeholders -------
CASES += [
    _v("U18_001_signed_zero", ["U18"], "make_signed_number_text", {"value": 0, "leading_space": False}),
    _v("U18_002_signed_zero_space", ["U18"], "make_signed_number_text", {"value": 0, "leading_space": True}),
    _v("U18_003_signed_28", ["U18"], "make_signed_number_text", {"value": 28, "leading_space": False}),
    _v("U18_004_signed_28_space", ["U18"], "make_signed_number_text", {"value": 28, "leading_space": True}),
    _v("U18_005_signed_neg28", ["U18"], "make_signed_number_text", {"value": -28, "leading_space": False}),
    _v("U18_006_signed_neg28_space", ["U18"], "make_signed_number_text", {"value": -28, "leading_space": True}),
    _v("U18_007_signed_1234", ["U18"], "make_signed_number_text", {"value": 1234, "leading_space": False}),
    _v("U18_008_signed_intmin", ["U18"], "make_signed_number_text",
       {"value": -2147483648, "leading_space": False}),
    _v("U18_009_signed_intmax_space", ["U18"], "make_signed_number_text",
       {"value": 2147483647, "leading_space": True}),
    _v("U18_010_deck_bonus_widget_strings", ["U18", "H8"], "result_flow_snapshot",
       {"keys": ["widgets.WB_MainGame_DrinkDeckBonus", "ui_assets.WB_MainGame_DrinkDeckBonus"]}),
]

# ---- U19: trick rank thresholds and effective rank -----------------------------
CASES += [
    _v("U19_001_threshold_item1_real", ["U19"], "build_rank_thresholds",
       {"item_id": 1, "max_alcohol": 20}),
    _v("U19_002_threshold_item9_offset_real", ["U19"], "build_rank_thresholds",
       {"item_id": 9, "max_alcohol": 20}),
    _v("U19_003_threshold_item9_offset_max0", ["U19"], "build_rank_thresholds",
       {"item_id": 9, "max_alcohol": 0}),
    _v("U19_004_threshold_item1_negative_max_no_effect_fixed", ["U19"], "build_rank_thresholds",
       {"item_id": 1, "max_alcohol": -5}),
    _v("U19_005_threshold_empty_nonpercent_negative_base", ["U19"], "build_rank_thresholds",
       {"item": {"rank_required_alcohol": [], "rank_required_alcohol_percent": False,
                 "required_alcohol": -7, "mode": 0}, "max_alcohol": 20}),
    _v("U19_006_threshold_empty_percent_base5_max20", ["U19"], "build_rank_thresholds",
       {"item": {"rank_required_alcohol": [], "rank_required_alcohol_percent": True,
                 "required_alcohol": 5, "mode": 0}, "max_alcohol": 20}),
    _v("U19_007_threshold_empty_percent_base10_max10", ["U19"], "build_rank_thresholds",
       {"item": {"rank_required_alcohol": [], "rank_required_alcohol_percent": True,
                 "required_alcohol": 10, "mode": 0}, "max_alcohol": 10}),
    _v("U19_008_threshold_empty_percent_base7_max15", ["U19"], "build_rank_thresholds",
       {"item": {"rank_required_alcohol": [], "rank_required_alcohol_percent": True,
                 "required_alcohol": 7, "mode": 0}, "max_alcohol": 15}),
    _v("U19_009_threshold_empty_percent_max0", ["U19"], "build_rank_thresholds",
       {"item": {"rank_required_alcohol": [], "rank_required_alcohol_percent": True,
                 "required_alcohol": 7, "mode": 0}, "max_alcohol": 0}),
    _v("U19_010_threshold_single_fixed", ["U19"], "build_rank_thresholds",
       {"item": {"rank_required_alcohol": [5], "rank_required_alcohol_percent": False,
                 "required_alcohol": 0, "mode": 0}, "max_alcohol": 20}),
    _v("U19_011_threshold_two_fixed_repeat_last", ["U19"], "build_rank_thresholds",
       {"item": {"rank_required_alcohol": [2, 9], "rank_required_alcohol_percent": False,
                 "required_alcohol": 0, "mode": 0}, "max_alcohol": 20}),
    _v("U19_012_threshold_nonmonotonic_cummax", ["U19"], "build_rank_thresholds",
       {"item": {"rank_required_alcohol": [-4, 10, 5, 20], "rank_required_alcohol_percent": False,
                 "required_alcohol": 0, "mode": 0}, "max_alcohol": 20}),
    _v("U19_013_threshold_five_values_first4", ["U19"], "build_rank_thresholds",
       {"item": {"rank_required_alcohol": [1, 2, 3, 4, 5], "rank_required_alcohol_percent": False,
                 "required_alcohol": 0, "mode": 0}, "max_alcohol": 20}),
    _v("U19_014_threshold_offset_cummax", ["U19"], "build_rank_thresholds",
       {"item": {"rank_required_alcohol": [5, 3, 10, 2], "rank_required_alcohol_percent": False,
                 "required_alcohol": 0, "mode": 1}, "max_alcohol": 20}),
    _v("U19_015_is_pct_or_offset_item1", ["U19"], "is_pct_or_offset_mode", {"item_id": 1}),
    _v("U19_016_is_pct_or_offset_item9", ["U19"], "is_pct_or_offset_mode", {"item_id": 9}),
    _v("U19_017_is_pct_or_offset_empty_nonpercent", ["U19"], "is_pct_or_offset_mode",
       {"item": {"rank_required_alcohol": [], "rank_required_alcohol_percent": False, "mode": 0}}),
    _v("U19_018_is_pct_or_offset_empty_percent", ["U19"], "is_pct_or_offset_mode",
       {"item": {"rank_required_alcohol": [], "rank_required_alcohol_percent": True, "mode": 0}}),
    _v("U19_019_rank_req_scale1_thr13", ["U19"], "rank_req_value",
       {"thr": 13, "scale": 1.0, "base": 0, "adj": 0}),
    _v("U19_020_rank_req_scale1_thr1", ["U19"], "rank_req_value",
       {"thr": 1, "scale": 1.0, "base": 0, "adj": 0}),
    _v("U19_021_rank_req_scale0_5_thr13", ["U19"], "rank_req_value",
       {"thr": 13, "scale": 0.5, "base": 0, "adj": 0}),
    _v("U19_022_rank_req_scale2_thr10", ["U19"], "rank_req_value",
       {"thr": 10, "scale": 2.0, "base": 0, "adj": 0}),
    _v("U19_023_rank_req_scale2_thr1", ["U19"], "rank_req_value",
       {"thr": 1, "scale": 2.0, "base": 0, "adj": 0}),
    _v("U19_024_rank_req_negative_base_unclamped", ["U19"], "rank_req_value",
       {"thr": 1, "scale": 2.0, "base": -5, "adj": 0}),
    _v("U19_025_rank_req_negative_threshold", ["U19"], "rank_req_value",
       {"thr": -3, "scale": 1.0, "base": 0, "adj": 0}),
    _v("U19_026_rank_req_adj_clamps_zero", ["U19"], "rank_req_value",
       {"thr": 1, "scale": 2.0, "base": -5, "adj": 2}),
    _v("U19_027_rank_req_adj_adds", ["U19"], "rank_req_value",
       {"thr": 10, "scale": 2.0, "base": 3, "adj": 2}),
    _v("U19_028_rank_req_scale0_25_thr3", ["U19"], "rank_req_value",
       {"thr": 3, "scale": 0.25, "base": 0, "adj": 0}),
    _v("U19_029_rank_adjust_all_gates_true", ["U19"], "rank_adjustment_helper",
       {"this_present": True, "item_id": 1, "owner_present": True, "owner_228_present": True,
        "soul_subsystem_present": True, "soul_field_2bc": 5, "is_fam_skill": False}),
    _v("U19_030_rank_adjust_soul_zero", ["U19"], "rank_adjustment_helper",
       {"this_present": True, "item_id": 1, "owner_present": True, "owner_228_present": True,
        "soul_subsystem_present": True, "soul_field_2bc": 0, "is_fam_skill": False}),
    _v("U19_031_rank_adjust_this_missing", ["U19"], "rank_adjustment_helper",
       {"this_present": False, "item_id": 1, "owner_present": True, "owner_228_present": True,
        "soul_subsystem_present": True, "soul_field_2bc": 5, "is_fam_skill": False}),
    _v("U19_032_rank_adjust_item_missing", ["U19"], "rank_adjustment_helper",
       {"this_present": True, "item": None, "owner_present": True, "owner_228_present": True,
        "soul_subsystem_present": True, "soul_field_2bc": 5, "is_fam_skill": False}),
    _v("U19_033_rank_adjust_pct_or_offset_mode", ["U19"], "rank_adjustment_helper",
       {"this_present": True, "item_id": 9, "owner_present": True, "owner_228_present": True,
        "soul_subsystem_present": True, "soul_field_2bc": 5, "is_fam_skill": False}),
    _v("U19_034_rank_adjust_fam_skill", ["U19"], "rank_adjustment_helper",
       {"this_present": True, "item_id": 1, "owner_present": True, "owner_228_present": True,
        "soul_subsystem_present": True, "soul_field_2bc": 5, "is_fam_skill": True}),
    _v("U19_035_rank_adjust_owner_missing", ["U19"], "rank_adjustment_helper",
       {"this_present": True, "item_id": 1, "owner_present": False, "owner_228_present": True,
        "soul_subsystem_present": True, "soul_field_2bc": 5, "is_fam_skill": False}),
    _v("U19_036_rank_adjust_owner228_missing", ["U19"], "rank_adjustment_helper",
       {"this_present": True, "item_id": 1, "owner_present": True, "owner_228_present": False,
        "soul_subsystem_present": True, "soul_field_2bc": 5, "is_fam_skill": False}),
    _v("U19_037_rank_adjust_soul_missing", ["U19"], "rank_adjustment_helper",
       {"this_present": True, "item_id": 1, "owner_present": True, "owner_228_present": True,
        "soul_subsystem_present": False, "soul_field_2bc": 5, "is_fam_skill": False}),
    _v("U19_038_effective_rank_null", ["U19"], "get_effective_trick_rank",
       {"this_present": True, "item": None}),
    _v("U19_039_effective_rank_this_null", ["U19"], "get_effective_trick_rank",
       {"this_present": False, "item_id": 1, "stored_rank": 3}),
    _v("U19_040_effective_rank_stored0", ["U19"], "get_effective_trick_rank",
       {"item_id": 1, "stored_rank": 0, "current_alcohol": 100}),
    _v("U19_041_effective_rank_fam_skill_passthrough", ["U19"], "get_effective_trick_rank",
       {"item_id": 1, "stored_rank": 7, "is_fam_skill": True, "current_alcohol": 0}),
    _v("U19_042_effective_rank_no_owner_returns_stored", ["U19"], "get_effective_trick_rank",
       {"item_id": 1, "stored_rank": 2, "owner_present": False, "current_alcohol": 0}),
    _v("U19_043_effective_rank_no_main_returns_stored", ["U19"], "get_effective_trick_rank",
       {"item_id": 1, "stored_rank": 2, "main_present": False, "current_alcohol": 0}),
    _v("U19_044_effective_rank_no_player_returns_stored", ["U19"], "get_effective_trick_rank",
       {"item_id": 1, "stored_rank": 2, "player_present": False, "current_alcohol": 0}),
    _v("U19_045_effective_rank_item1_current12", ["U19"], "get_effective_trick_rank",
       {"item_id": 1, "stored_rank": 3, "current_alcohol": 12}),
    _v("U19_046_effective_rank_item1_current13", ["U19"], "get_effective_trick_rank",
       {"item_id": 1, "stored_rank": 3, "current_alcohol": 13}),
    _v("U19_047_effective_rank_item1_current24", ["U19"], "get_effective_trick_rank",
       {"item_id": 1, "stored_rank": 3, "current_alcohol": 24}),
    _v("U19_048_effective_rank_item1_current25", ["U19"], "get_effective_trick_rank",
       {"item_id": 1, "stored_rank": 3, "current_alcohol": 25}),
    _v("U19_049_effective_rank_item1_current36", ["U19"], "get_effective_trick_rank",
       {"item_id": 1, "stored_rank": 3, "current_alcohol": 36}),
    _v("U19_050_effective_rank_item1_current37", ["U19"], "get_effective_trick_rank",
       {"item_id": 1, "stored_rank": 3, "current_alcohol": 37}),
    _v("U19_051_effective_rank_stored1_current12", ["U19"], "get_effective_trick_rank",
       {"item_id": 1, "stored_rank": 1, "current_alcohol": 12}),
    _v("U19_052_effective_rank_stored1_current13", ["U19"], "get_effective_trick_rank",
       {"item_id": 1, "stored_rank": 1, "current_alcohol": 13}),
    _v("U19_053_effective_rank_item9_offset20_current17", ["U19"], "get_effective_trick_rank",
       {"item_id": 9, "stored_rank": 3, "current_alcohol": 17, "max_alcohol": 20}),
    _v("U19_054_effective_rank_item9_offset20_current18", ["U19"], "get_effective_trick_rank",
       {"item_id": 9, "stored_rank": 3, "current_alcohol": 18, "max_alcohol": 20}),
    _v("U19_055_effective_rank_item9_offset0_current17", ["U19"], "get_effective_trick_rank",
       {"item_id": 9, "stored_rank": 3, "current_alcohol": 17, "max_alcohol": 0}),
    _v("U19_056_effective_rank_scale0_5_item1_current6", ["U19"], "get_effective_trick_rank",
       {"item_id": 1, "stored_rank": 3, "current_alcohol": 6, "scale": 0.5}),
    _v("U19_057_effective_rank_scale0_5_item1_current7", ["U19"], "get_effective_trick_rank",
       {"item_id": 1, "stored_rank": 3, "current_alcohol": 7, "scale": 0.5}),
    _v("U19_058_effective_rank_sign_base_5_current17", ["U19"], "get_effective_trick_rank",
       {"item_id": 1, "stored_rank": 3, "current_alcohol": 17, "sign_base": 5}),
    _v("U19_059_effective_rank_sign_base_5_current18", ["U19"], "get_effective_trick_rank",
       {"item_id": 1, "stored_rank": 3, "current_alcohol": 18, "sign_base": 5}),
    _v("U19_060_effective_rank_adj_from_soul", ["U19"], "get_effective_trick_rank",
       {"item_id": 1, "stored_rank": 3, "current_alcohol": 40,
        "soul_subsystem_present": True, "soul_field_2bc": 5}),
    _v("U19_061_effective_rank_adj_soul_missing_no_adj", ["U19"], "get_effective_trick_rank",
       {"item_id": 1, "stored_rank": 3, "current_alcohol": 36,
        "soul_subsystem_present": False, "soul_field_2bc": 5}),
    _v("U19_062_effective_rank_stored_over3_clamped", ["U19"], "get_effective_trick_rank",
       {"item_id": 1, "stored_rank": 9, "current_alcohol": 37}),
    _v("U19_063_effective_rank_stored_negative_zero", ["U19"], "get_effective_trick_rank",
       {"item_id": 1, "stored_rank": -2, "current_alcohol": 100}),
    _v("U19_064_required_alcohol_null", ["U19"], "get_effective_trick_required_alcohol",
       {"item": None}),
    _v("U19_065_required_alcohol_item1_rank3_live", ["U19"], "get_effective_trick_required_alcohol",
       {"item_id": 1, "stored_rank": 3, "current_alcohol": 40}),
    _v("U19_066_required_alcohol_item1_rank0_no_main", ["U19"], "get_effective_trick_required_alcohol",
       {"item_id": 1, "stored_rank": 0, "current_alcohol": 0, "this_present": False}),
    _v("U19_067_required_alcohol_item1_main_only_scale2", ["U19"], "get_effective_trick_required_alcohol",
       {"item_id": 1, "stored_rank": 3, "current_alcohol": 40, "player_present": False,
        "scale": 2.0, "sign_base": 3}),
    _v("U19_068_required_alcohol_item9_live_rank2", ["U19"], "get_effective_trick_required_alcohol",
       {"item_id": 9, "stored_rank": 3, "current_alcohol": 18, "max_alcohol": 20}),
    _v("U19_069_required_alcohol_adj_soul", ["U19"], "get_effective_trick_required_alcohol",
       {"item_id": 1, "stored_rank": 3, "current_alcohol": 40,
        "soul_subsystem_present": True, "soul_field_2bc": 5}),
    _v("U19_070_skill_rank_ops_sequence", ["U19"], "skill_rank_ops",
       {"initial": {"2": 1}, "ops": [["get", 1], ["get", 2], ["set", 3, 5], ["set", 4, -2],
                                     ["up", 2], ["up", 2], ["reset", 2], ["get", 2],
                                     ["set", 0, 2], ["up", 0], ["reset", 0],
                                     ["set", 5, 2], ["set", 5, 2], ["up", 5]]}),
]

# ---- H6/U06/U07/U11/U17: difficulty, metadata, rule defaults -------------------
CASES += [
    _v("U06_U17_001_difficulty_normal_level1", ["U06", "U17"], "get_difficulty",
       {"state": {"difficulty": 0, "current_game_level": 1}}),
    _v("U06_U17_002_difficulty_hard_level1", ["U06", "U17"], "get_difficulty",
       {"state": {"difficulty": 1, "current_game_level": 1}}),
    _v("U06_U17_003_difficulty_final_level_forces_hard", ["U06", "U17"], "get_difficulty",
       {"state": {"difficulty": 0, "current_game_level": 5}}),
    _v("U06_U17_004_difficulty_level4_not_forced", ["U06", "U17"], "get_difficulty",
       {"state": {"difficulty": 0, "current_game_level": 4}}),
    _v("U06_U17_005_difficulty_demo_forces_normal", ["U06", "U17"], "get_difficulty",
       {"state": {"difficulty": 1, "current_game_level": 5}, "demo_build": True}),
    _v("U06_U17_006_difficulty_rule_null_reads_state", ["U06", "U17"], "get_difficulty",
       {"state": {"difficulty": 1, "current_game_level": 5}, "rule": "null"}),
    _v("U06_U17_007_difficulty_rule_count1_no_force", ["U06", "U17"], "get_difficulty",
       {"state": {"difficulty": 0, "current_game_level": 1}, "rule": {"0x120": 1}}),
    _v("U06_U17_008_difficulty_rule_count3_current3_force", ["U06", "U17"], "get_difficulty",
       {"state": {"difficulty": 0, "current_game_level": 3}, "rule": {"0x120": 3}}),
    _v("H6_U07_001_rule_and_modifier_defaults", ["H6", "U07", "U11"], "rule_metadata", {}),
    _v("H6_U07_002_rule_asset_serialized_fields", ["H6", "U07", "U11"], "rule_metadata",
       {"keys": ["InitialAlcoholMax", "HardModifiers", "GameLevelDatas", "PlayerLevelDataTable",
                 "FamSkillItemDataAssets", "DrinkDeckPatterns", "EscapeSpecialSouls"]}),
    _v("H6_U07_003_data_audit_all_sources", ["H6", "U04", "U11", "U15"], "data_audit", {}),
]

# ---- U16: result flow retry/growth helpers -------------------------------------
CASES += [
    _v("U16_001_retry_text_hide_true", ["U16"], "resolve_retry_button_text",
       {"hide_retry_button": True, "override_text": "Custom", "default_text": "Default"}),
    _v("U16_002_retry_text_override", ["U16"], "resolve_retry_button_text",
       {"hide_retry_button": False, "override_text": "Custom", "default_text": "Default"}),
    _v("U16_003_retry_text_empty_override", ["U16"], "resolve_retry_button_text",
       {"hide_retry_button": False, "override_text": "", "default_text": "Default"}),
    _v("U16_004_retry_text_null_override", ["U16"], "resolve_retry_button_text",
       {"hide_retry_button": False, "override_text": None, "default_text": "Default"}),
    _v("U16_005_retry_text_default_empty", ["U16"], "resolve_retry_button_text",
       {"hide_retry_button": False, "override_text": None, "default_text": ""}),
    _v("U16_006_level_up_only_flag_false", ["U16"], "is_level_up_only", {"flag_byte_0x328": 0}),
    _v("U16_007_level_up_only_flag_true", ["U16"], "is_level_up_only", {"flag_byte_0x328": 1}),
    _v("U16_008_level_up_only_high_byte_ignored", ["U16"], "is_level_up_only", {"flag_byte_0x328": 256}),
    _v("U16_009_level_up_only_low_byte_set", ["U16"], "is_level_up_only", {"flag_byte_0x328": 257}),
    _v("U16_010_set_level_up_only_true", ["U16"], "set_level_up_only",
       {"flag_byte_0x328": 0, "value": True}),
    _v("U16_011_set_level_up_only_false_preserves_high", ["U16"], "set_level_up_only",
       {"flag_byte_0x328": 4660, "value": False}),
    _v("U16_012_set_level_up_only_true_preserves_high", ["U16"], "set_level_up_only",
       {"flag_byte_0x328": 4863, "value": True}),
    _v("U16_013_challenge_check_true", ["U16"], "challenge_check",
       {"subsystem_present": True, "challenge_flag_3f0": 1}),
    _v("U16_014_challenge_check_zero", ["U16"], "challenge_check",
       {"subsystem_present": True, "challenge_flag_3f0": 0}),
    _v("U16_015_challenge_check_two", ["U16"], "challenge_check",
       {"subsystem_present": True, "challenge_flag_3f0": 2}),
    _v("U16_016_challenge_check_demo", ["U16"], "challenge_check",
       {"subsystem_present": True, "challenge_flag_3f0": 1, "demo_build": True}),
    _v("U16_017_challenge_check_no_subsystem", ["U16"], "challenge_check",
       {"subsystem_present": False, "challenge_flag_3f0": 1}),
    _v("U16_018_retry_options_default", ["U16"], "get_retry_open_level_options", {}),
    _v("U16_019_retry_options_no_gi", ["U16"], "get_retry_open_level_options", {"has_gi": False}),
    _v("U16_020_retry_options_no_subsystem", ["U16"], "get_retry_open_level_options", {"has_subsystem": False}),
    _v("U16_021_retry_options_challenge", ["U16"], "get_retry_open_level_options",
       {"challenge_flag_3f0": 1}),
    _v("U16_022_retry_options_challenge_beats_continue", ["U16"], "get_retry_open_level_options",
       {"challenge_flag_3f0": 1, "continue_flag_1b7": 1}),
    _v("U16_023_retry_options_demo_challenge_ignored", ["U16"], "get_retry_open_level_options",
       {"challenge_flag_3f0": 1, "demo_build": True}),
    _v("U16_024_retry_options_continue", ["U16"], "get_retry_open_level_options",
       {"continue_flag_1b7": 1}),
    _v("U16_025_retry_options_continue_beats_1d4", ["U16"], "get_retry_open_level_options",
       {"continue_flag_1b7": 1, "flag_1d4": 1}),
    _v("U16_026_retry_options_1d4", ["U16"], "get_retry_open_level_options", {"flag_1d4": 1}),
    _v("U16_027_retry_options_1b5", ["U16"], "get_retry_open_level_options", {"flag_1b5": 1}),
    _v("U16_028_setup_challenge_gameover_no_gi", ["U16"], "setup_challenge_game_over",
       {"has_gi": False}),
    _v("U16_029_setup_challenge_gameover_not_challenge", ["U16"], "setup_challenge_game_over",
       {"challenge_flag_3f0": 0, "flag_0x341": True}),
    _v("U16_030_setup_challenge_gameover_challenge_post_false", ["U16"], "setup_challenge_game_over",
       {"challenge_flag_3f0": 1, "post_action": False}),
    _v("U16_031_setup_challenge_gameover_challenge_post_true", ["U16"], "setup_challenge_game_over",
       {"challenge_flag_3f0": 1, "post_action": True}),
    _v("U16_032_setup_challenge_gameover_demo", ["U16"], "setup_challenge_game_over",
       {"challenge_flag_3f0": 1, "demo_build": True}),
    _v("U16_033_notify_growth_first", ["U16"], "notify_growth_finished",
       {"already_notified": False, "delegates": ["d1", None, "d2"]}),
    _v("U16_034_notify_growth_already", ["U16"], "notify_growth_finished",
       {"already_notified": True, "delegates": ["d1", "d2"]}),
    _v("U16_035_growth_copy_all", ["U16"], "apply_game_over_growth",
       {"conds": [True, True, True, True, True]}),
    _v("U16_036_growth_reset_widget", ["U16"], "apply_game_over_growth",
       {"conds": [True, True, True, False, True]}),
    _v("U16_037_growth_no_widget", ["U16"], "apply_game_over_growth",
       {"conds": [True, True, True, True, False]}),
    _v("U16_038_growth_empty_conds", ["U16"], "apply_game_over_growth", {"conds": []}),
    _v("U16_039_result_flow_native_strings", ["U16"], "result_flow_snapshot",
       {"keys": ["native_show_flows", "command_schemas"]}),
    _v("U20_001_gauge_audio_order", ["U20"], "result_flow_snapshot",
       {"keys": ["gauge_audio_bytecode_order"]}),
]

# ---- H9/U10: Overkill widget state machine + show/hide planning ----------------
CASES += [
    _v("H9_U10_101_overkill_show_tick_complete", ["H9", "U10"], "overkill_widget_sequence",
       {"ops": [["show_start"], ["tick", 0.05], ["tick", 0.05], ["tick", 0.05]]}),
    _v("H9_U10_102_overkill_show_tick_overshoot_clamped", ["H9", "U10"], "overkill_widget_sequence",
       {"ops": [["show_start"], ["tick", 1.0]]}),
    _v("H9_U10_103_overkill_show_hide_fade_mid", ["H9", "U10"], "overkill_widget_sequence",
       {"ops": [["show_start"], ["tick", 0.15], ["hide"], ["tick", 0.1]]}),
    _v("H9_U10_104_overkill_show_hide_fade_complete", ["H9", "U10"], "overkill_widget_sequence",
       {"ops": [["show_start"], ["tick", 0.15], ["hide"], ["tick", 0.25]]}),
    _v("H9_U10_105_overkill_hide_during_slide_priority", ["H9", "U10"], "overkill_widget_sequence",
       {"ops": [["show_start"], ["tick", 0.05], ["hide"], ["tick", 0.05], ["tick", 0.1]]}),
    _v("H9_U10_106_overkill_show_restarts_fade", ["H9", "U10"], "overkill_widget_sequence",
       {"ops": [["show_start"], ["tick", 0.15], ["hide"], ["show_start"], ["tick", 0.075]]}),
    _v("H9_U10_107_overkill_zero_durations_immediate", ["H9", "U10"], "overkill_widget_sequence",
       {"defaults": {"slide_duration": 0.0, "fade_duration": 0.0},
        "ops": [["show_start"], ["tick", 0.016], ["hide"]]}),
    _v("H9_U10_108_overkill_hide_before_show_zero_fade", ["H9", "U10"], "overkill_widget_sequence",
       {"defaults": {"fade_duration": 0.0}, "ops": [["hide"]]}),
    _v("H9_U10_109_overkill_set_text_without_widget_text", ["H9", "U10"], "overkill_widget_sequence",
       {"has_bonus_text": False, "ops": [["set_text", "+28"]]}),
    _v("H9_U10_110_overkill_set_text_with_widget_text", ["H9", "U10"], "overkill_widget_sequence",
       {"has_bonus_text": True, "ops": [["set_text", "+28"]]}),
    _v("H9_U10_111_overkill_plan_absent", ["H9", "U10"], "plan_show_overkill_bonus",
       {"widget_exists": False, "fade_active": False}),
    _v("H9_U10_112_overkill_plan_fading", ["H9", "U10"], "plan_show_overkill_bonus",
       {"widget_exists": True, "fade_active": True}),
    _v("H9_U10_113_overkill_plan_idle", ["H9", "U10"], "plan_show_overkill_bonus",
       {"widget_exists": True, "fade_active": False}),
    _v("H9_U10_114_overkill_defaults_and_widget_layout", ["H9", "U10"], "result_flow_snapshot",
       {"keys": ["ui_assets.WB_OverkillBonus", "event_scripts.CS_EVENT_110_00"]}),
    # Native SSE/double/NaN edge cases verified against Overkill_Tick 0x144e76130
    # disassembly and agent-4's independent oracle (P16A4_H9_014..019).
    _v("H9_U10_115_overkill_negative_dt_clamps_alpha", ["H9", "U10"], "overkill_widget_sequence",
       {"ops": [["show_start"], ["tick", -0.05], ["tick", 0.2]]}),
    _v("H9_U10_116_overkill_nan_fade_duration_clamps_complete", ["H9", "U10"],
       "overkill_widget_sequence",
       {"defaults": {"fade_duration": "nan"},
        "ops": [["show_start"], ["tick", 0.2], ["hide"], ["tick", 0.1]]}),
    _v("H9_U10_117_overkill_nan_slide_duration_immediate", ["H9", "U10"],
       "overkill_widget_sequence",
       {"defaults": {"slide_duration": "nan"}, "ops": [["show_start"], ["tick", 0.1]]}),
    _v("H9_U10_118_overkill_non_dyadic_slide_x_sse", ["H9", "U10"], "overkill_widget_sequence",
       {"ops": [["show_start"], ["tick", 0.1]]}),
    _v("H9_U10_119_overkill_non_dyadic_fade_double_x_zero", ["H9", "U10"],
       "overkill_widget_sequence",
       {"ops": [["show_start"], ["tick", 0.2], ["hide"], ["tick", 0.07]]}),
    _v("H9_U10_120_overkill_non_dyadic_fade_double_x_slide", ["H9", "U10"],
       "overkill_widget_sequence",
       {"ops": [["show_start"], ["tick", 0.05], ["hide"], ["tick", 0.07]]}),
]

# ---- U15: GameLevel advance chain ---------------------------------------------
CH_LEVELS_SPEC = [
    {"name": "L1"}, {"name": "L2"}, {"name": "L3"}, {"name": "L4"},
    {"name": "L5", "advance_condition": {
        "bEnabled": True, "bRequireScriptApproval": False,
        "RequiredLevelWinCount": 20, "RequiredKeyItems": []},
     "norm": {"challenge_skip_options": [[5, 20], [10, 30]], "rounds": []}},
]
CH_REQ0_SPEC = [
    {"name": "L1"}, {"name": "L2"}, {"name": "L3"}, {"name": "L4"},
    {"name": "L5", "advance_condition": {
        "bEnabled": True, "bRequireScriptApproval": False,
        "RequiredLevelWinCount": 0, "RequiredKeyItems": []},
     "norm": {"challenge_skip_options": [[5, 0]], "rounds": []}},
]
CH_DISABLED_SPEC = [
    {"name": "L1"}, {"name": "L2"}, {"name": "L3"}, {"name": "L4"},
    {"name": "L5", "advance_condition": {
        "bEnabled": False, "bRequireScriptApproval": False,
        "RequiredLevelWinCount": 20, "RequiredKeyItems": []},
     "norm": {"challenge_skip_options": [[5, 0]], "rounds": []}},
]
CH_ZERO_N_SPEC = [
    {"name": "L1"}, {"name": "L2"}, {"name": "L3"}, {"name": "L4"},
    {"name": "L5", "advance_condition": {
        "bEnabled": True, "bRequireScriptApproval": False,
        "RequiredLevelWinCount": 20, "RequiredKeyItems": []},
     "norm": {"challenge_skip_options": [[0, 0]], "rounds": []}},
]
SYN_ADV_LEVELS_SPEC = [
    {"name": "S1", "advance_condition": {
        "bEnabled": True, "bRequireScriptApproval": False,
        "RequiredLevelWinCount": 0, "RequiredKeyItems": []}},
    {"name": "S2", "norm": {"key_items_lost_on_level_start": ["KEY_SILVER", "KEY_GOLD"]}},
]
SYN_RETURN_LEVELS_SPEC = [
    {"name": "R1"}, {"name": "R2"}, {"name": "R3"}, {"name": "R4"},
    {"name": "R5", "norm": {"key_items_returned_on_win": [
        {"level_win_count": 1, "key_items": ["KEY_SILVER"]}]}},
]
SYN_EVAL_KEYS_SPEC = [
    {"name": "K1", "advance_condition": {
        "bEnabled": True, "bRequireScriptApproval": False,
        "RequiredLevelWinCount": 2, "RequiredKeyItems": ["KEY_A", "KEY_B"]}},
]

CASES += [
    _v("U15_001_eval_L1_no_key", ["U15"], "evaluate_advance_condition",
       {"current_level": 1, "win_count": 0, "owned": []}),
    _v("U15_002_eval_L1_with_silver", ["U15"], "evaluate_advance_condition",
       {"current_level": 1, "win_count": 0, "owned": ["KEY_SILVER"]}),
    _v("U15_003_eval_L2_with_gold", ["U15"], "evaluate_advance_condition",
       {"current_level": 2, "win_count": 0, "owned": ["KEY_GOLD"]}),
    _v("U15_004_eval_L2_no_gold", ["U15"], "evaluate_advance_condition",
       {"current_level": 2, "win_count": 0, "owned": ["KEY_SILVER"]}),
    _v("U15_005_eval_L3_no_approval_no_key", ["U15"], "evaluate_advance_condition",
       {"current_level": 3, "win_count": 3, "owned": []}),
    _v("U15_006_eval_L3_approval_no_key", ["U15"], "evaluate_advance_condition",
       {"current_level": 3, "win_count": 3, "owned": [], "script_approval": True}),
    _v("U15_007_eval_L3_key_no_approval", ["U15"], "evaluate_advance_condition",
       {"current_level": 3, "win_count": 3, "owned": ["KEY_GODDESS_FRAGMENT"]}),
    _v("U15_008_eval_L3_approval_key_win0", ["U15"], "evaluate_advance_condition",
       {"current_level": 3, "win_count": 0, "owned": ["KEY_GODDESS_FRAGMENT"],
        "script_approval": True}),
    _v("U15_009_eval_L4_win2", ["U15"], "evaluate_advance_condition",
       {"current_level": 4, "win_count": 2, "owned": []}),
    _v("U15_010_eval_L4_win3", ["U15"], "evaluate_advance_condition",
       {"current_level": 4, "win_count": 3, "owned": []}),
    _v("U15_011_eval_L4_win2_extra1", ["U15"], "evaluate_advance_condition",
       {"current_level": 4, "win_count": 2, "owned": [], "extra_wins": 1}),
    _v("U15_012_eval_L5_win98", ["U15"], "evaluate_advance_condition",
       {"current_level": 5, "win_count": 98, "owned": []}),
    _v("U15_013_eval_L5_win99", ["U15"], "evaluate_advance_condition",
       {"current_level": 5, "win_count": 99, "owned": []}),
    _v("U15_014_eval_L5_win98_extra1", ["U15"], "evaluate_advance_condition",
       {"current_level": 5, "win_count": 98, "owned": [], "extra_wins": 1}),
    _v("U15_015_eval_disabled", ["U15"], "evaluate_advance_condition",
       {"current_level": 1, "win_count": 99, "owned": [],
        "levels_spec": [{"name": "D1", "advance_condition": {
            "bEnabled": False, "bRequireScriptApproval": False,
            "RequiredLevelWinCount": 0, "RequiredKeyItems": []}}]}),
    _v("U15_016_eval_required_keys_missing_one", ["U15"], "evaluate_advance_condition",
       {"current_level": 1, "win_count": 2, "owned": ["KEY_A"], "levels_spec": SYN_EVAL_KEYS_SPEC}),
    _v("U15_017_eval_required_keys_both", ["U15"], "evaluate_advance_condition",
       {"current_level": 1, "win_count": 2, "owned": ["KEY_A", "KEY_B"], "levels_spec": SYN_EVAL_KEYS_SPEC}),
    _v("U15_018_eval_required_keys_win_short", ["U15"], "evaluate_advance_condition",
       {"current_level": 1, "win_count": 1, "owned": ["KEY_A", "KEY_B"], "levels_spec": SYN_EVAL_KEYS_SPEC}),
    _v("U15_019_eval_required_keys_extra_win", ["U15"], "evaluate_advance_condition",
       {"current_level": 1, "win_count": 1, "owned": ["KEY_A", "KEY_B"],
        "extra_wins": 1, "levels_spec": SYN_EVAL_KEYS_SPEC}),
    _v("U15_020_is_final_cleared_L4", ["U15"], "is_final_level_cleared",
       {"current_level": 4, "win_count": 99, "owned": []}),
    _v("U15_021_is_final_cleared_L5_98", ["U15"], "is_final_level_cleared",
       {"current_level": 5, "win_count": 98, "owned": []}),
    _v("U15_022_is_final_cleared_L5_99", ["U15"], "is_final_level_cleared",
       {"current_level": 5, "win_count": 99, "owned": []}),
    _v("U15_023_set_level_1_to_3", ["U15"], "set_current_game_level",
       {"current_level": 1, "win_count": 5, "n": 3}),
    _v("U15_024_set_level_same_noop", ["U15"], "set_current_game_level",
       {"current_level": 3, "win_count": 5, "n": 3}),
    _v("U15_025_set_level_clamp_low", ["U15"], "set_current_game_level",
       {"current_level": 3, "win_count": 5, "n": 0}),
    _v("U15_026_set_level_clamp_high", ["U15"], "set_current_game_level",
       {"current_level": 1, "win_count": 5, "n": 99}),
    _v("U15_027_set_level_synthetic_2_clamp", ["U15"], "set_current_game_level",
       {"current_level": 1, "win_count": 5, "n": 99, "levels_spec": [{"name": "A"}, {"name": "B"}]}),
    _v("U15_028_try_advance_L1_silver", ["U15"], "try_advance_game_level_on_round_start",
       {"current_level": 1, "win_count": 0, "owned": ["KEY_SILVER"], "script_approval": True}),
    _v("U15_029_try_advance_L1_no_silver", ["U15"], "try_advance_game_level_on_round_start",
       {"current_level": 1, "win_count": 0, "owned": [], "script_approval": True}),
    _v("U15_030_try_advance_disabled_guard", ["U15"], "try_advance_game_level_on_round_start",
       {"current_level": 1, "win_count": 0, "owned": ["KEY_SILVER"],
        "script_approval": True, "disable_auto_advance": True}),
    _v("U15_031_try_advance_L2_gold_to_L3_lost_keys", ["U15"], "try_advance_game_level_on_round_start",
       {"current_level": 2, "win_count": 0,
        "owned": ["KEY_GOLD", "KEY_SILVER", "KEY_EXTRA"], "script_approval": True}),
    _v("U15_032_try_advance_L5_no_beyond", ["U15"], "try_advance_game_level_on_round_start",
       {"current_level": 5, "win_count": 99, "owned": [], "script_approval": True}),
    _v("U15_033_try_advance_synthetic_lost_keys", ["U15"], "try_advance_game_level_on_round_start",
       {"current_level": 1, "win_count": 0,
        "owned": ["KEY_SILVER", "KEY_GOLD", "KEY_KEEP"], "script_approval": True,
        "levels_spec": SYN_ADV_LEVELS_SPEC}),
    _v("U15_034_remove_key_item_all_occurrences", ["U15"], "remove_key_item",
       {"owned": ["KEY_SILVER", "KEY_X", "KEY_SILVER"], "key": "KEY_SILVER"}),
    _v("U15_035_remove_key_item_absent", ["U15"], "remove_key_item",
       {"owned": ["KEY_X"], "key": "KEY_SILVER"}),
    _v("U15_036_returnable_L3_win3", ["U15"], "get_returnable_key_items_on_current_win",
       {"current_level": 3, "win_count": 3, "round_index": 3, "cleared_round": 3}),
    _v("U15_037_returnable_L3_win2_cleared_lt_round", ["U15"], "get_returnable_key_items_on_current_win",
       {"current_level": 3, "win_count": 2, "round_index": 3, "cleared_round": 2}),
    _v("U15_038_returnable_L3_win3_cleared_lt_round", ["U15"], "get_returnable_key_items_on_current_win",
       {"current_level": 3, "win_count": 3, "round_index": 3, "cleared_round": 2}),
    _v("U15_039_returnable_L5_real_win1", ["U15"], "get_returnable_key_items_on_current_win",
       {"current_level": 5, "win_count": 1, "round_index": 1, "cleared_round": 1}),
    _v("U15_040_grant_key_L3_silver", ["U15"], "grant_key_item",
       {"current_level": 3, "owned": [], "ever": [], "known_keys": ["KEY_SILVER"],
        "key": "KEY_SILVER"}),
    _v("U15_041_grant_key_L5_final_blocked", ["U15"], "grant_key_item",
       {"current_level": 5, "owned": [], "ever": [], "known_keys": ["KEY_SILVER"],
        "key": "KEY_SILVER"}),
    _v("U15_042_grant_key_unknown", ["U15"], "grant_key_item",
       {"current_level": 3, "owned": [], "ever": [], "known_keys": ["KEY_SILVER"],
        "key": "KEY_UNKNOWN"}),
    _v("U15_043_grant_key_duplicate_ever", ["U15"], "grant_key_item",
       {"current_level": 3, "owned": ["KEY_SILVER"], "ever": ["KEY_SILVER"],
        "known_keys": ["KEY_SILVER"], "key": "KEY_SILVER"}),
    _v("U15_044_return_key_L3_silver_grant_and_pending", ["U15"], "return_key_item_on_current_win",
       {"current_level": 3, "win_count": 3, "round_index": 3, "cleared_round": 3,
        "owned": [], "ever": [], "known_keys": ["KEY_SILVER", "KEY_GOLD"], "key": "KEY_SILVER"}),
    _v("U15_045_return_key_L3_already_owned", ["U15"], "return_key_item_on_current_win",
       {"current_level": 3, "win_count": 3, "round_index": 3, "cleared_round": 3,
        "owned": ["KEY_SILVER"], "ever": ["KEY_SILVER"], "known_keys": ["KEY_SILVER"],
        "key": "KEY_SILVER"}),
    _v("U15_046_return_key_L3_unknown_pending_only", ["U15"], "return_key_item_on_current_win",
       {"current_level": 3, "win_count": 3, "round_index": 3, "cleared_round": 3,
        "owned": [], "ever": [], "known_keys": [], "key": "KEY_SILVER"}),
    _v("U15_047_return_key_L3_not_returnable", ["U15"], "return_key_item_on_current_win",
       {"current_level": 3, "win_count": 3, "round_index": 3, "cleared_round": 3,
        "owned": [], "ever": [], "known_keys": ["KEY_SILVER"], "key": "KEY_GOLD"}),
    _v("U15_048_return_key_empty", ["U15"], "return_key_item_on_current_win",
       {"current_level": 3, "win_count": 3, "round_index": 3, "cleared_round": 3,
        "owned": [], "known_keys": ["KEY_SILVER"], "key": ""}),
    _v("U15_049_return_key_L5_final_grant_blocked_pending_quirk", ["U15"],
       "return_key_item_on_current_win",
       {"current_level": 5, "win_count": 1, "round_index": 1, "cleared_round": 1,
        "owned": [], "ever": [], "known_keys": ["KEY_SILVER"], "key": "KEY_SILVER",
        "levels_spec": SYN_RETURN_LEVELS_SPEC}),
    _v("U15_050_advance_cleared_round_increments", ["U15"], "advance_cleared_round_index",
       {"cleared_round": 0, "round_index": 3, "win_count": 0, "pending_win": 7,
        "pending_flag": True, "round_wins": {}}),
    _v("U15_051_advance_cleared_round_existing_win_map", ["U15"], "advance_cleared_round_index",
       {"cleared_round": 0, "round_index": 2, "win_count": 2, "round_wins": {"0": 2}}),
    _v("U15_052_advance_cleared_round_not_less_only_clear_pending", ["U15"],
       "advance_cleared_round_index",
       {"cleared_round": 2, "round_index": 2, "win_count": 5, "pending_win": 3,
        "pending_flag": True, "round_wins": {"0": 1}}),
    _v("U15_053_reset_cleared_round", ["U15"], "reset_cleared_round_index",
       {"cleared_round": 2, "round_index": 3, "win_count": 5,
        "round_wins": {"0": 2, "1": 1}}),
    _v("U15_054_round_data_L1_idx1", ["U15"], "get_round_data",
       {"current_level": 1, "idx_1based": 1}),
    _v("U15_055_round_data_L1_idx99_clamps3", ["U15"], "get_round_data",
       {"current_level": 1, "idx_1based": 99}),
    _v("U15_056_round_data_L1_idx0_clamps1", ["U15"], "get_round_data",
       {"current_level": 1, "idx_1based": 0}),
    _v("U15_057_round_data_L5_idx9", ["U15"], "get_round_data",
       {"current_level": 5, "idx_1based": 9}),
    _v("U15_058_round_data_L5_idx99_last", ["U15"], "get_round_data",
       {"current_level": 5, "idx_1based": 99}),
    _v("U15_059_round_data_L5_idx999_clamps99", ["U15"], "get_round_data",
       {"current_level": 5, "idx_1based": 999}),
    _v("U15_060_round_data_default_empty", ["U15"], "get_round_data",
       {"current_level": 1, "idx_1based": 1, "levels_spec": [{"name": "EMPTY"}]}),
    _v("U15_061_fam_queries_nonfinal", ["U15"], "fam_table_queries",
       {"current_level": 4, "win_count": 0, "challenge_bgm_level": 3}),
    _v("U15_062_fam_queries_L5_win0", ["U15"], "fam_table_queries",
       {"current_level": 5, "win_count": 0}),
    _v("U15_063_fam_queries_L5_win8_internal2", ["U15"], "fam_table_queries",
       {"current_level": 5, "win_count": 8, "challenge_bgm_level": 3}),
    _v("U15_064_fam_queries_L5_pending_override", ["U15"], "fam_table_queries",
       {"current_level": 5, "win_count": 0, "pending_win": 1, "pending_flag": True}),
    _v("U15_065_fam_queries_L5_pending_no_flag", ["U15"], "fam_table_queries",
       {"current_level": 5, "win_count": 0, "pending_win": 1, "pending_flag": False}),
    _v("U15_066_fam_queries_L5_pending_skip_upcoming", ["U15"], "fam_table_queries",
       {"current_level": 5, "win_count": 8, "pending_win": 9, "pending_flag": False,
        "upcoming_level_hint": 0}),
    _v("U15_067_fam_queries_L5_upcoming_hint_suppresses", ["U15"], "fam_table_queries",
       {"current_level": 5, "win_count": 8, "upcoming_level_hint": 2}),
    _v("U15_068_fam_queries_L5_bgm5", ["U15"], "fam_table_queries",
       {"current_level": 5, "win_count": 0, "challenge_bgm_level": 5}),
    _v("U15_069_fam_queries_L5_bgm9_out_of_range", ["U15"], "fam_table_queries",
       {"current_level": 5, "win_count": 0, "challenge_bgm_level": 9}),
    _v("U15_070_chobi_op0_eq_true", ["U15"], "chobi_game_level_condition",
       {"op": 0, "value": 10, "current": 10}),
    _v("U15_071_chobi_op0_eq_false", ["U15"], "chobi_game_level_condition",
       {"op": 0, "value": 9, "current": 10}),
    _v("U15_072_chobi_op1_ne_true", ["U15"], "chobi_game_level_condition",
       {"op": 1, "value": 9, "current": 10}),
    _v("U15_073_chobi_op1_ne_false", ["U15"], "chobi_game_level_condition",
       {"op": 1, "value": 10, "current": 10}),
    _v("U15_074_chobi_op2_lt_true", ["U15"], "chobi_game_level_condition",
       {"op": 2, "value": 10, "current": 9}),
    _v("U15_075_chobi_op2_lt_false", ["U15"], "chobi_game_level_condition",
       {"op": 2, "value": 10, "current": 10}),
    _v("U15_076_chobi_op3_le_true_equal", ["U15"], "chobi_game_level_condition",
       {"op": 3, "value": 10, "current": 10}),
    _v("U15_077_chobi_op3_le_false", ["U15"], "chobi_game_level_condition",
       {"op": 3, "value": 10, "current": 11}),
    _v("U15_078_chobi_op4_gt_true", ["U15"], "chobi_game_level_condition",
       {"op": 4, "value": 10, "current": 11}),
    _v("U15_079_chobi_op4_gt_false_equal", ["U15"], "chobi_game_level_condition",
       {"op": 4, "value": 10, "current": 10}),
    _v("U15_080_chobi_op5_ge_true_equal", ["U15"], "chobi_game_level_condition",
       {"op": 5, "value": 10, "current": 10}),
    _v("U15_081_chobi_op5_ge_false", ["U15"], "chobi_game_level_condition",
       {"op": 5, "value": 10, "current": 9}),
    _v("U15_082_chobi_op7_invalid_false", ["U15"], "chobi_game_level_condition",
       {"op": 7, "value": 10, "current": 10}),
    _v("U15_083_chobi_op_neg1_invalid_false", ["U15"], "chobi_game_level_condition",
       {"op": -1, "value": 10, "current": 10}),
    _v("U15_084_approve_level_advance", ["U15"], "approve_level_advance",
       {"script_approval": False}),
    _v("U15_085_challenge_skip_lookup_real_L5", ["U15"], "challenge_skip_lookup",
       {"current_level": 5, "n": 5}),
    _v("U15_086_challenge_skip_lookup_fixture_5", ["U15"], "challenge_skip_lookup",
       {"current_level": 5, "n": 5, "levels_spec": CH_LEVELS_SPEC}),
    _v("U15_087_challenge_skip_lookup_fixture_10", ["U15"], "challenge_skip_lookup",
       {"current_level": 5, "n": 10, "levels_spec": CH_LEVELS_SPEC}),
    _v("U15_088_challenge_skip_lookup_fixture_miss", ["U15"], "challenge_skip_lookup",
       {"current_level": 5, "n": 7, "levels_spec": CH_LEVELS_SPEC}),
    _v("U15_089_can_advance_challenge_success", ["U15"], "can_advance_challenge_rounds",
       {"current_level": 5, "win_count": 14, "skip_resource": 25, "n": 5,
        "levels_spec": CH_LEVELS_SPEC}),
    _v("U15_090_can_advance_challenge_client_false", ["U15"], "can_advance_challenge_rounds",
       {"current_level": 5, "win_count": 14, "skip_resource": 25, "n": 5,
        "client": True, "levels_spec": CH_LEVELS_SPEC}),
    _v("U15_091_can_advance_challenge_nonfinal_false", ["U15"], "can_advance_challenge_rounds",
       {"current_level": 4, "win_count": 14, "skip_resource": 25, "n": 5,
        "levels_spec": CH_LEVELS_SPEC}),
    _v("U15_092_can_advance_challenge_resource_short", ["U15"], "can_advance_challenge_rounds",
       {"current_level": 5, "win_count": 14, "skip_resource": 19, "n": 5,
        "levels_spec": CH_LEVELS_SPEC}),
    _v("U15_093_can_advance_challenge_win_count_exceeds", ["U15"], "can_advance_challenge_rounds",
       {"current_level": 5, "win_count": 15, "skip_resource": 25, "n": 5,
        "levels_spec": CH_LEVELS_SPEC}),
    _v("U15_094_can_advance_challenge_n10_exceeds", ["U15"], "can_advance_challenge_rounds",
       {"current_level": 5, "win_count": 14, "skip_resource": 30, "n": 10,
        "levels_spec": CH_LEVELS_SPEC}),
    _v("U15_095_can_advance_challenge_required_zero_false", ["U15"], "can_advance_challenge_rounds",
       {"current_level": 5, "win_count": 0, "skip_resource": 0, "n": 5,
        "levels_spec": CH_REQ0_SPEC}),
    _v("U15_096_can_advance_challenge_disabled_false", ["U15"], "can_advance_challenge_rounds",
       {"current_level": 5, "win_count": 14, "skip_resource": 25, "n": 5,
        "levels_spec": CH_DISABLED_SPEC}),
    _v("U15_097_can_advance_challenge_n0_false", ["U15"], "can_advance_challenge_rounds",
       {"current_level": 5, "win_count": 0, "skip_resource": 0, "n": 0,
        "levels_spec": CH_ZERO_N_SPEC}),
    _v("U15_098_can_advance_challenge_win_negative_false", ["U15"], "can_advance_challenge_rounds",
       {"current_level": 5, "win_count": -5, "skip_resource": 25, "n": 5,
        "levels_spec": CH_LEVELS_SPEC}),
    _v("U15_099_try_advance_challenge_success", ["U15"], "try_advance_challenge_rounds",
       {"current_level": 5, "win_count": 14, "skip_resource": 25, "a": 5, "b": 20,
        "pending_win": 9, "pending_flag": True, "levels_spec": CH_LEVELS_SPEC}),
    _v("U15_100_try_advance_challenge_cost_mismatch", ["U15"], "try_advance_challenge_rounds",
       {"current_level": 5, "win_count": 14, "skip_resource": 25, "a": 5, "b": 19,
        "pending_win": 9, "pending_flag": True, "levels_spec": CH_LEVELS_SPEC}),
    _v("U15_101_try_advance_challenge_client_false", ["U15"], "try_advance_challenge_rounds",
       {"current_level": 5, "win_count": 14, "skip_resource": 25, "a": 5, "b": 20,
        "client": True, "levels_spec": CH_LEVELS_SPEC}),
    _v("U15_102_try_advance_challenge_resource_short", ["U15"], "try_advance_challenge_rounds",
       {"current_level": 5, "win_count": 14, "skip_resource": 19, "a": 5, "b": 20,
        "levels_spec": CH_LEVELS_SPEC}),
    _v("U15_103_try_advance_challenge_win_exceeds", ["U15"], "try_advance_challenge_rounds",
       {"current_level": 5, "win_count": 15, "skip_resource": 25, "a": 5, "b": 20,
        "levels_spec": CH_LEVELS_SPEC}),
    _v("U15_104_advance_challenge_default_5", ["U15"], "advance_challenge_rounds",
       {"current_level": 5, "win_count": 14, "skip_resource": 25,
        "levels_spec": CH_LEVELS_SPEC}),
    _v("U15_105_advance_challenge_lookup_miss_count7", ["U15"], "advance_challenge_rounds",
       {"current_level": 5, "win_count": 14, "skip_resource": 25, "count": 7,
        "levels_spec": CH_LEVELS_SPEC}),
    _v("U15_106_advance_challenge_real_L5_no_options", ["U15"], "advance_challenge_rounds",
       {"current_level": 5, "win_count": 14, "skip_resource": 25}),
    _v("U15_107_advance_challenge_zero_cost_updates", ["U15"], "advance_challenge_rounds",
       {"current_level": 5, "win_count": 0, "skip_resource": 0, "count": 5,
        "levels_spec": [
            {"name": "Z1"}, {"name": "Z2"}, {"name": "Z3"}, {"name": "Z4"},
            {"name": "Z5", "advance_condition": {
                "bEnabled": True, "bRequireScriptApproval": False,
                "RequiredLevelWinCount": 20, "RequiredKeyItems": []},
             "norm": {"challenge_skip_options": [[5, 0]]}}]}),
    _v("U15_108_result_flow_event_scripts_and_levels", ["U15"], "result_flow_snapshot",
       {"keys": ["event_scripts", "game_over_choice"]}),
]

# ---- U13: WB_MainGame_Board_Score CountUpPlayRate metadata (duration blocked) ----
CASES += [
    _v("U13_001_board_play_rate_metadata", ["U13"], "result_flow_snapshot",
       {"keys": ["widgets.WB_MainGame_Board_Score"]}),
]

# ---- fix03 M1/M4: effective XP non-finite/uint8 difficulty regressions ----------
# exe citations: 0x144e07f17 movzx ebx,dl (uint8 difficulty); 0x144e07f51
# cvtps2pd widens the f32 multiplier, then 0x144e07f57 call qword ptr
# [rip+0x1aea9b3] -> IAT 0x1468f2910 = CRT _finite; test eax,eax; je 0x144e07f69
# falls back to 1.0f (0x146926338) for NaN and +/-inf.  For finite values
# 0x144e07f61 xorps/comiss/jae keeps m >= 0.0 (including -0.0) and replaces
# finite negatives with 1.0f.  0x144e07f91 roundpd floor; minsd(_,2147483647.0)
# caps at INT_MAX; maxsd(_,0.0); cvttsd2si.  Hence +inf multiplier falls back
# to 1.0f: total 37 -> 37, 0 -> 0, -5 -> 0.
CASES += [
    _v("H3_U03_029_effective_xp_hard_posinf_total37", ["H3", "U03"], "effective_total_xp",
       {"total_xp": 37, "difficulty": 1, "rule": {"modifiers": {"XPMultiplier": "inf"}}}),
    _v("H3_U03_030_effective_xp_hard_posinf_total0", ["H3", "U03"], "effective_total_xp",
       {"total_xp": 0, "difficulty": 1, "rule": {"modifiers": {"XPMultiplier": "inf"}}}),
    _v("H3_U03_031_effective_xp_hard_posinf_neg5", ["H3", "U03"], "effective_total_xp",
       {"total_xp": -5, "difficulty": 1, "rule": {"modifiers": {"XPMultiplier": "inf"}}}),
    _v("H3_U03_032_effective_xp_hard_nan_fallback", ["H3", "U03"], "effective_total_xp",
       {"total_xp": 37, "difficulty": 1, "rule": {"modifiers": {"XPMultiplier": "nan"}}}),
    _v("H3_U03_033_effective_xp_hard_neginf_fallback", ["H3", "U03"], "effective_total_xp",
       {"total_xp": 37, "difficulty": 1, "rule": {"modifiers": {"XPMultiplier": "-inf"}}}),
    _v("H3_U03_034_effective_xp_hard_negzero_kept", ["H3", "U03"], "effective_total_xp",
       {"total_xp": 37, "difficulty": 1, "rule": {"modifiers": {"XPMultiplier": -0.0}}}),
    _v("H3_U03_035_effective_xp_difficulty_0x201_lowbyte_hard", ["H3", "U03"], "effective_total_xp",
       {"total_xp": 37, "difficulty": 0x201, "rule": {"modifiers": {"XPMultiplier": 1.5}}}),
    _v("H3_U03_036_effective_xp_difficulty_0x1ff_normal", ["H3", "U03"], "effective_total_xp",
       {"total_xp": 37, "difficulty": 0x1FF, "rule": {"modifiers": {"XPMultiplier": 1.5}}}),
    _v("H3_U03_037_effective_xp_difficulty_0x100_normal", ["H3", "U03"], "effective_total_xp",
       {"total_xp": 37, "difficulty": 0x100, "rule": {"modifiers": {"XPMultiplier": 1.5}}}),
    _v("H3_U03_038_effective_xp_hard_rule_null", ["H3", "U03"], "effective_total_xp",
       {"total_xp": 37, "difficulty": 1, "rule": "null"}),
]

# ---- fix03 M2/M3: ApplyLevelRow flag/cached-alcohol + AddBattleXP order -------
# exe citations: ApplyLevelRow 0x144e05e50 (alcohol change -> +0x41a one-shot
# +0xb0 byte 1; byte[+0x1ec]==0 -> CalcCachedAlcohol 0x144e07e80, compare/store
# +0x1e8 and broadcast +0xa0 pair on change; LP/trick stores; second +0x41a
# check -> +0xb0; hand/soul stores).  AddBattleXP 0x144e05570: +0x158 eff,
# ApplyLevelRow broadcasts, +0xc0 LP change, +0x148 level change, trailing +0xb0.
CASES += [
    _v("H3_U03_039_add_xp_levelup_flag0_f1ec0_a0_b0_order", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 0, "level": 1, "coin": 300, "lp": 0, "max_lp": 0,
                  "alcohol_max": 15, "trick_count": 0, "hand_limit": 0,
                  "soul_capacity": 0, "soul_variety": 0, "difficulty": 0,
                  "current_game_level": 1, "run_alcohol_consumed": 0,
                  "broadcast_flag": 0, "cached_alcohol_flag": 0,
                  "cached_alcohol": 0, "alcohol_max_base": 0},
        "amount": 50}),
    _v("H3_U03_040_add_xp_levelup_flag1_f1ec0_cached_same", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 0, "level": 1, "lp": 0, "max_lp": 0, "alcohol_max": 15,
                  "broadcast_flag": 1, "cached_alcohol_flag": 0,
                  "cached_alcohol": 16, "alcohol_max_base": 0},
        "amount": 50}),
    _v("H3_U03_041_add_xp_levelup_flag0_f1ec1_alc_changed", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 0, "level": 1, "lp": 0, "max_lp": 0, "alcohol_max": 15,
                  "broadcast_flag": 0, "cached_alcohol_flag": 1,
                  "cached_alcohol": 0, "alcohol_max_base": 0},
        "amount": 50}),
    _v("H3_U03_042_add_xp_levelup_flag1_f1ec0_base5", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 0, "level": 1, "lp": 0, "max_lp": 0, "alcohol_max": 15,
                  "broadcast_flag": 1, "cached_alcohol_flag": 0,
                  "cached_alcohol": 0, "alcohol_max_base": 5},
        "amount": 50}),
    _v("H3_U03_043_add_xp_xp150_flag0_f1ec0_lp_c0_order", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 0, "level": 1, "lp": 0, "max_lp": 0, "alcohol_max": 15,
                  "broadcast_flag": 0, "cached_alcohol_flag": 0,
                  "cached_alcohol": 0, "alcohol_max_base": 0},
        "amount": 150}),
    _v("H3_U03_044_add_xp_posinf_mult_hard_levelup", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 37, "level": 1, "lp": 0, "max_lp": 0, "alcohol_max": 0,
                  "difficulty": 1, "broadcast_flag": 0,
                  "cached_alcohol_flag": 1, "cached_alcohol": 0,
                  "alcohol_max_base": 0},
        "amount": 10, "rule": {"modifiers": {"XPMultiplier": "inf"}}}),
    _v("H3_U03_045_add_xp_final_level_forces_hard_mult1_5", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 0, "level": 1, "lp": 0, "max_lp": 0, "alcohol_max": 0,
                  "difficulty": 0, "current_game_level": 5, "broadcast_flag": 0,
                  "cached_alcohol_flag": 1},
        "amount": 39, "rule": {"modifiers": {"XPMultiplier": 1.5}}}),
    _v("H3_U03_046_add_xp_posinf_hard_flag0_f1ec0_order", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 37, "level": 1, "lp": 0, "max_lp": 0, "alcohol_max": 0,
                  "difficulty": 1, "broadcast_flag": 0,
                  "cached_alcohol_flag": 0, "cached_alcohol": 0,
                  "alcohol_max_base": 0},
        "amount": 10, "rule": {"modifiers": {"XPMultiplier": "inf"}}}),
    _v("H3_U03_047_add_xp_levelup_flag1_f1ec1_unchanged", ["H3", "U03"], "add_battle_xp",
       {"state": {"total_xp": 0, "level": 1, "lp": 0, "max_lp": 0, "alcohol_max": 16,
                  "broadcast_flag": 1, "cached_alcohol_flag": 1,
                  "cached_alcohol": 0, "alcohol_max_base": 0},
        "amount": 50}),
]

# ---- fix03 M4: uint8 difficulty in cumulative table / CalcLevelForXP / preview / GetDifficulty
CASES += [
    _v("H1_U01_009_cumulative_difficulty_0x101_hard_lowbyte", ["H1", "U01"],
       "cumulative_xp_table", {"difficulty": 0x101}),
    _v("H1_U01_010_cumulative_difficulty_0x100_normal_lowbyte", ["H1", "U01"],
       "cumulative_xp_table", {"difficulty": 0x100}),
    _v("H1_U01_011_cumulative_difficulty_0x201_hard_lowbyte", ["H1", "U01"],
       "cumulative_xp_table", {"difficulty": 0x201}),
    _v("H1_U01_012_cumulative_difficulty_0x1ff_normal_lowbyte", ["H1", "U01"],
       "cumulative_xp_table", {"difficulty": 0x1FF}),
    _v("H2_U02_027_calc_level_difficulty_0x101_xp30", ["H2", "U02"], "calc_level_for_xp",
       {"xp": 30, "difficulty": 0x101}),
    _v("H2_U02_028_calc_level_difficulty_0x201_xp33", ["H2", "U02"], "calc_level_for_xp",
       {"xp": 33, "difficulty": 0x201}),
    _v("H2_U02_029_calc_level_difficulty_0x1ff_xp30", ["H2", "U02"], "calc_level_for_xp",
       {"xp": 30, "difficulty": 0x1FF}),
    _v("H2_U02_030_calc_level_difficulty_0x100_xp30", ["H2", "U02"], "calc_level_for_xp",
       {"xp": 30, "difficulty": 0x100}),
    _v("H2_U02_031_calc_level_difficulty_0x301_xp33", ["H2", "U02"], "calc_level_for_xp",
       {"xp": 33, "difficulty": 0x301}),
    _v("H6_U06_011_preview_difficulty_0x101_hard_lowbyte", ["H6", "U06"],
       "get_difficulty_preview",
       {"state": {"total_xp": 30, "level": 1, "coin": 50}, "difficulty": 0x101}),
    _v("H6_U06_012_preview_difficulty_0x201_mult1_5", ["H6", "U06"],
       "get_difficulty_preview",
       {"state": {"total_xp": 22, "level": 1, "coin": 50}, "difficulty": 0x201,
        "rule": {"modifiers": {"XPMultiplier": 1.5}}}),
    _v("H6_U06_013_preview_posinf_mult_total37", ["H6", "U06"], "get_difficulty_preview",
       {"state": {"total_xp": 37, "level": 1, "coin": 50}, "difficulty": 1,
        "rule": {"modifiers": {"XPMultiplier": "inf"}}}),
    _v("H6_U06_014_preview_posinf_mult_total0", ["H6", "U06"], "get_difficulty_preview",
       {"state": {"total_xp": 0, "level": 1, "coin": 50}, "difficulty": 1,
        "rule": {"modifiers": {"XPMultiplier": "inf"}}}),
    _v("H6_U06_015_preview_posinf_normal_ignored", ["H6", "U06"], "get_difficulty_preview",
       {"state": {"total_xp": 37, "level": 1, "coin": 50}, "difficulty": 0,
        "rule": {"modifiers": {"XPMultiplier": "inf"}}}),
    _v("H6_U06_016_preview_difficulty_0x1ff_mult1_5", ["H6", "U06"],
       "get_difficulty_preview",
       {"state": {"total_xp": 22, "level": 1, "coin": 50}, "difficulty": 0x1FF,
        "rule": {"modifiers": {"XPMultiplier": 1.5}}}),
    _v("U06_U17_009_difficulty_saved_0x101_lowbyte1", ["U06", "U17"], "get_difficulty",
       {"state": {"difficulty": 0x101, "current_game_level": 1}}),
    _v("U06_U17_010_difficulty_saved_0x100_lowbyte0", ["U06", "U17"], "get_difficulty",
       {"state": {"difficulty": 0x100, "current_game_level": 1}}),
    _v("U06_U17_011_difficulty_saved_0x201_lowbyte1", ["U06", "U17"], "get_difficulty",
       {"state": {"difficulty": 0x201, "current_game_level": 1}}),
    _v("U06_U17_012_difficulty_saved_0x1ff_lowbyte255", ["U06", "U17"], "get_difficulty",
       {"state": {"difficulty": 0x1FF, "current_game_level": 1}}),
]

# ---- fix03 M2: CalcCachedAlcohol 0x144e07e80 + ApplyLevelRow broadcasts --------
SYN_ROW_NEGATIVE = {
    "XPToThisLevel": 0, "XPToThisLevelHard": 0, "AlcoholMax": -5,
    "TrickCount": -2, "HandLimit": -3, "LP": -1,
    "SoulCapacity": -4, "SoulVariety": -5,
}

CASES += [
    _v("H5_U05_006_calc_cached_zero_default", ["H5", "U05"], "calc_cached_alcohol",
       {"state": {"alcohol_max": 0, "alcohol_max_base": 0}}),
    _v("H5_U05_007_calc_cached_base_plus_alc", ["H5", "U05"], "calc_cached_alcohol",
       {"state": {"alcohol_max": 10, "alcohol_max_base": 5}}),
    _v("H5_U05_008_calc_cached_progress_terms_nonzero", ["H5", "U05"], "calc_cached_alcohol",
       {"state": {"alcohol_max": 10, "alcohol_max_base": 5},
        "progress_2b0": 3, "progress_248": 4}),
    _v("H5_U05_009_calc_cached_progress_negative_floor0", ["H5", "U05"], "calc_cached_alcohol",
       {"state": {"alcohol_max": 10, "alcohol_max_base": 5},
        "progress_2b0": -20, "progress_248": -1}),
    _v("H5_U05_010_calc_cached_cap_clamp", ["H5", "U05"], "calc_cached_alcohol",
       {"state": {"alcohol_max": 10, "alcohol_max_base": 5}, "rule": {"0xf8": 12}}),
    _v("H5_U05_011_calc_cached_cap_negative_zero", ["H5", "U05"], "calc_cached_alcohol",
       {"state": {"alcohol_max": 10, "alcohol_max_base": 5}, "rule": {"0xf8": -3}}),
    _v("H5_U05_012_calc_cached_rule_null_sum", ["H5", "U05"], "calc_cached_alcohol",
       {"state": {"alcohol_max": 10, "alcohol_max_base": 5}, "rule": "null"}),
    _v("H5_U05_013_calc_cached_int_overflow_saturates", ["H5", "U05"], "calc_cached_alcohol",
       {"state": {"alcohol_max": 2000000000, "alcohol_max_base": 2000000000},
        "rule": "null"}),
    _v("H5_U05_014_calc_cached_intmax_cap_rule", ["H5", "U05"], "calc_cached_alcohol",
       {"state": {"alcohol_max": 2000000000, "alcohol_max_base": 2000000000},
        "rule": {"0xf8": 2147483647}}),
    _v("H5_U05_015_calc_cached_progress_cap_clamp", ["H5", "U05"], "calc_cached_alcohol",
       {"state": {"alcohol_max": 10, "alcohol_max_base": 5}, "rule": {"0xf8": 19},
        "progress_2b0": 3, "progress_248": 4}),
    _v("H5_U05_016_apply_flag0_f1ec0_change_broadcast_order", ["H5", "U05"],
       "apply_level_row",
       {"row_index": 6, "state": {"alcohol_max": 10, "broadcast_flag": 0,
                                  "cached_alcohol_flag": 0, "cached_alcohol": 0,
                                  "alcohol_max_base": 3}}),
    _v("H5_U05_017_apply_flag1_f1ec0_cached_changed", ["H5", "U05"],
       "apply_level_row",
       {"row_index": 6, "state": {"alcohol_max": 10, "broadcast_flag": 1,
                                  "cached_alcohol_flag": 0, "cached_alcohol": 0,
                                  "alcohol_max_base": 3}}),
    _v("H5_U05_018_apply_flag1_f1ec0_cached_same_no_events", ["H5", "U05"],
       "apply_level_row",
       {"row_index": 6, "state": {"alcohol_max": 10, "broadcast_flag": 1,
                                  "cached_alcohol_flag": 0, "cached_alcohol": 23,
                                  "alcohol_max_base": 3}}),
    _v("H5_U05_019_apply_flag0_f1ec1_alc_unchanged_second_b0", ["H5", "U05"],
       "apply_level_row",
       {"row_index": 6, "state": {"alcohol_max": 20, "broadcast_flag": 0,
                                  "cached_alcohol_flag": 1, "cached_alcohol": 7}}),
    _v("H5_U05_020_apply_flag0_f1ec1_alc_changed_first_b0", ["H5", "U05"],
       "apply_level_row",
       {"row_index": 6, "state": {"alcohol_max": 10, "broadcast_flag": 0,
                                  "cached_alcohol_flag": 1, "cached_alcohol": 7}}),
    _v("H5_U05_021_apply_flag1_f1ec1_alc_changed_no_events", ["H5", "U05"],
       "apply_level_row",
       {"row_index": 6, "state": {"alcohol_max": 10, "broadcast_flag": 1,
                                  "cached_alcohol_flag": 1, "cached_alcohol": 7}}),
    _v("H5_U05_022_apply_progress_terms_calc", ["H5", "U05"], "apply_level_row",
       {"row_index": 6, "progress_2b0": 5, "progress_248": 7,
        "state": {"alcohol_max": 10, "broadcast_flag": 0,
                  "cached_alcohol_flag": 0, "cached_alcohol": 0,
                  "alcohol_max_base": 3}}),
    _v("H5_U05_023_apply_progress_cap_clamp", ["H5", "U05"], "apply_level_row",
       {"row_index": 6, "progress_2b0": 5, "progress_248": 7,
        "state": {"alcohol_max": 20, "broadcast_flag": 1,
                  "cached_alcohol_flag": 0, "cached_alcohol": 0,
                  "alcohol_max_base": 90}}),
    _v("H5_U05_024_apply_rule_cap_negative", ["H5", "U05"], "apply_level_row",
       {"row_index": 6, "rule": {"0xf8": -5},
        "state": {"alcohol_max": 10, "broadcast_flag": 1,
                  "cached_alcohol_flag": 1}}),
    _v("H5_U05_025_apply_rule_null_cap", ["H5", "U05"], "apply_level_row",
       {"row_index": 6, "rule": "null",
        "state": {"alcohol_max": 10, "broadcast_flag": 0,
                  "cached_alcohol_flag": 1}}),
    _v("H5_U05_026_apply_synthetic_negative_fields", ["H5", "U05"],
       "apply_level_row",
       {"row": SYN_ROW_NEGATIVE,
        "state": {"alcohol_max": 10, "broadcast_flag": 0,
                  "cached_alcohol_flag": 1}}),
    _v("H5_U05_027_apply_row1_defaults_cached_init", ["H5", "U05"],
       "apply_level_row", {"row_index": 1, "state": {}}),
]


