#!/usr/bin/env python3
"""Independent expected-value model for the p16 agent-6 flow parity cases.

Derived from docs/gameplay/search_rules_recovered.md and the recovered flow
rules in search_collection.cpp (fam room door/exit/documents, door-to-bar,
challenge mood, fam talk choices/execution, bar talk case selection).
"""

from __future__ import annotations

from p16_agent6_parity_model import (
    ACTION_ADVANCE,
    ACTION_BAR_DRINK,
    ACTION_CHANGE_MOOD,
    ACTION_CONTINUE,
    ACTION_NONE,
    ACTION_START_MAIN,
    CHOICE_ADV10,
    CHOICE_ADV5,
    CHOICE_CHANGEMOOD,
    CHOICE_EXPLORE,
    CHOICE_FEMME,
    CHOICE_NEXT,
    CHOICE_NONE,
    CHOICE_ONEDRINK,
    FAM_TALK_TOKENS,
    _advance,
    _lookup_cost,
    catalog_challenge_data,
)


def initial_state() -> dict:
    return {
        "acquired_tip_ids": [],
        "ever_acquired_key_item_ids": [],
        "fam_in_room": False,
        "player_in_fam_room": False,
        "fam_room_morning_talk": False,
        "remain_life": 0,
        "trip_death": False,
        "challenge_mode": False,
        "challenge_can_advance5": False,
        "challenge_can_advance10": False,
        "challenge_bgm_level": 1,
        "bar_drink_used": False,
        "bar_drink_count": 0,
        "game_level": 1,
        "level_win_count": 0,
        "coins": 0,
        "fam_table_level": 0,
        "search_active": False,
        "lose_search": False,
        "last_result": "None",
        "challenge_rounds_advanced": 0,
    }


_BOOL_KEYS = (
    "fam_in_room",
    "player_in_fam_room",
    "fam_room_morning_talk",
    "trip_death",
    "challenge_mode",
    "challenge_can_advance5",
    "challenge_can_advance10",
    "bar_drink_used",
    "search_active",
    "lose_search",
)
_INT_KEYS = (
    "remain_life",
    "challenge_bgm_level",
    "game_level",
    "level_win_count",
    "coins",
    "fam_table_level",
)


def apply_patch(state: dict, patch: dict | None) -> dict:
    if not isinstance(patch, dict):
        return state
    for token in patch.get("acquired_tip_ids") or []:
        state["acquired_tip_ids"].append(str(token))
    for token in patch.get("ever_acquired_key_item_ids") or []:
        state["ever_acquired_key_item_ids"].append(str(token))
    for key in _BOOL_KEYS:
        if key in patch:
            state[key] = bool(patch[key])
    for key in _INT_KEYS:
        if key in patch:
            state[key] = int(patch[key])
    if "last_result" in patch:
        lr = str(patch["last_result"])
        state["last_result"] = lr if lr in ("Win", "Lose") else "None"
    return state


def _has_tip(state: dict, tip_id: str) -> bool:
    return tip_id in state["acquired_tip_ids"]


def _ever_had_key(state: dict, key_id: str) -> bool:
    return key_id in state["ever_acquired_key_item_ids"]


def _row(case: dict, **extra) -> dict:
    out = {"id": str(case.get("id", "")), "kind": str(case.get("kind", ""))}
    out.update(extra)
    return out


def select_bar_talk_case(state: dict) -> int:
    if state["challenge_mode"]:
        if state["fam_table_level"] >= 4:
            return 1 if _has_tip(state, "LustSoul") else 2
        return 3
    if state["game_level"] == 1:
        return 4
    if state["game_level"] == 2:
        return 5
    if state["game_level"] == 3:
        memo = _has_tip(state, "Memo010")
        ever_silver = _ever_had_key(state, "KEY_SILVER")
        if memo and ever_silver:
            return 6
        if (not memo) and ever_silver:
            return 7
        if memo and (not ever_silver):
            return 8
        return 9
    if state["game_level"] == 4:
        return 10 if _has_tip(state, "LustSoul") else 11
    return 12


def select_fam_talk_bgm(state: dict) -> str:
    bgm = state["challenge_bgm_level"]
    if bgm == 4:
        return "bgm180"
    if 1 <= bgm <= 3:
        return "bgm150_2"
    if state["challenge_mode"]:
        return "bgm120"
    if state["game_level"] == 4:
        return "bgm180"
    return "bgm150_2"


def build_fam_talk_choices(state: dict) -> list[dict]:
    choices: list[dict] = []

    def add(choice: int, token_key: str, has_help: bool) -> None:
        choices.append({
            "choice": choice,
            "label": FAM_TALK_TOKENS[token_key],
            "has_help": has_help,
        })

    if state["challenge_mode"]:
        add(CHOICE_NEXT, "choice01", False)
        if state["challenge_can_advance5"]:
            add(CHOICE_ADV5, "choice02", False)
        if state["challenge_can_advance10"]:
            add(CHOICE_ADV10, "choice03", False)
        add(CHOICE_EXPLORE, "explore", False)
        if not state["bar_drink_used"]:
            add(CHOICE_ONEDRINK, "one_drink", True)
        add(CHOICE_CHANGEMOOD, "mood", False)
    else:
        add(CHOICE_FEMME, "femme", False)
        add(CHOICE_EXPLORE, "explore", False)
        if not state["bar_drink_used"]:
            add(CHOICE_ONEDRINK, "one_drink", True)
    return choices


def _execute_fam_talk_choice(catalog: dict, state: dict, choice: int) -> dict:
    result = {
        "ok": False,
        "action": ACTION_NONE,
        "rounds_advanced": 0,
        "coins_spent": 0,
        "error": "",
        "event_count": 0,
    }

    if choice == CHOICE_NONE:
        result["error"] = "invalid fam talk choice"
        return result

    action = ACTION_NONE
    requested_rounds = 0
    use_advance_policy = False
    if choice == CHOICE_FEMME:
        if state["challenge_mode"]:
            result["error"] = "challenge femme is only available in normal mode"
            return result
        action = ACTION_START_MAIN
    elif choice == CHOICE_NEXT:
        if not state["challenge_mode"]:
            result["error"] = "challenge next round requires challenge mode"
            return result
        action = ACTION_START_MAIN
        requested_rounds = 0
        use_advance_policy = True
    elif choice == CHOICE_ADV5:
        if not state["challenge_mode"] or not state["challenge_can_advance5"]:
            result["error"] = "challenge advance 5 is not available"
            return result
        action = ACTION_ADVANCE
        requested_rounds = 5
        use_advance_policy = True
    elif choice == CHOICE_ADV10:
        if not state["challenge_mode"] or not state["challenge_can_advance10"]:
            result["error"] = "challenge advance 10 is not available"
            return result
        action = ACTION_ADVANCE
        requested_rounds = 10
        use_advance_policy = True
    elif choice == CHOICE_EXPLORE:
        action = ACTION_CONTINUE
    elif choice == CHOICE_ONEDRINK:
        if state["bar_drink_used"]:
            result["error"] = "one drink one chat already used"
            return result
        action = ACTION_BAR_DRINK
    elif choice == CHOICE_CHANGEMOOD:
        if not state["challenge_mode"]:
            result["error"] = "change the mood requires challenge mode"
            return result
        action = ACTION_CHANGE_MOOD
    else:
        # Out-of-range enum value: switch falls through with action None.
        result["action"] = ACTION_NONE
        result["ok"] = True
        result["event_count"] = 1
        return result

    challenge_data = catalog_challenge_data(catalog)
    policy_rounds = 0
    policy_cost = 0
    if use_advance_policy:
        policy_rounds = requested_rounds
        if requested_rounds in (5, 10):
            lookup = _lookup_cost(challenge_data, requested_rounds)
            policy_cost = lookup if lookup >= 0 else 0
        else:
            policy_cost = 0
        policy_rounds = max(0, policy_rounds)
        policy_cost = max(0, policy_cost)
        if state["coins"] < policy_cost:
            result["action"] = action
            result["error"] = "insufficient coins for challenge advance"
            return result

    result["action"] = action
    result["ok"] = True
    events = 1  # FamTalkChoiceMade

    if action == ACTION_START_MAIN:
        if use_advance_policy and policy_cost > 0:
            state["coins"] -= policy_cost
            result["coins_spent"] = policy_cost
            events += 1
        if use_advance_policy and policy_rounds > 0:
            state["challenge_rounds_advanced"] += policy_rounds
            result["rounds_advanced"] = policy_rounds
            events += 1
        state["search_active"] = False
        events += 1  # StartMainGameRequested
    elif action == ACTION_ADVANCE:
        player = {
            "level": state["game_level"],
            "win_count": state["level_win_count"],
            "coins": state["coins"],
        }
        outcome = _advance(player, challenge_data, requested_rounds, policy_cost)
        if not outcome["ok"]:
            result["ok"] = False
            events = 0
            result["error"] = "challenge advance rejected: " + outcome["reason"]
            result["event_count"] = events
            return result
        spent = state["coins"] - int(outcome["coins"])
        state["coins"] = int(outcome["coins"])
        state["level_win_count"] = int(outcome["win_count"])
        if spent > 0:
            result["coins_spent"] = spent
            events += 1  # CoinSpent
        state["challenge_rounds_advanced"] += requested_rounds
        result["rounds_advanced"] = requested_rounds
        events += 1  # ChallengeRoundsAdvanced
        state["search_active"] = False
        events += 1  # StartMainGameRequested
    elif action == ACTION_CONTINUE:
        pass
    elif action == ACTION_BAR_DRINK:
        state["bar_drink_used"] = True
        state["bar_drink_count"] += 1
        events += 2  # BarDrinkConsumed + BarTalkCaseSelected
    elif action == ACTION_CHANGE_MOOD:
        pass

    result["event_count"] = events
    return result


def expected_flow_case(catalog: dict, case: dict) -> dict:
    kind = str(case.get("kind", ""))
    state = apply_patch(initial_state(), case.get("state"))

    if kind == "choose_fam_room_door":
        choice = int(case.get("choice", 0))
        if choice < 1 or choice > 3:
            return _row(
                case,
                ok=False,
                locked=False,
                prompted=False,
                entered_room=False,
                ran_event=False,
                event_script="",
                error="invalid fam room door choice",
                event_count=0,
                fam_in_room=state["fam_in_room"],
                player_in_fam_room=state["player_in_fam_room"],
            )
        if not state["fam_in_room"]:
            return _row(
                case,
                ok=True,
                locked=True,
                prompted=False,
                entered_room=False,
                ran_event=False,
                event_script="",
                error="",
                event_count=2,
                fam_in_room=state["fam_in_room"],
                player_in_fam_room=state["player_in_fam_room"],
            )
        entered = ran_event = False
        script = ""
        event_count = 1
        if choice == 1:
            state["fam_in_room"] = False
            state["player_in_fam_room"] = True
            entered = True
        elif choice == 3:
            state["player_in_fam_room"] = True
            ran_event = True
            script = "CS_EVENT_090_00"
            event_count = 2
        return _row(
            case,
            ok=True,
            locked=False,
            prompted=True,
            entered_room=entered,
            ran_event=ran_event,
            event_script=script,
            error="",
            event_count=event_count,
            fam_in_room=state["fam_in_room"],
            player_in_fam_room=state["player_in_fam_room"],
        )

    if kind == "choose_fam_room_exit":
        choice = int(case.get("choice", 0))
        if choice == 1:
            state["player_in_fam_room"] = False
            if state["fam_room_morning_talk"]:
                state["fam_in_room"] = False
                ran = True
                script = "CS_EVENT_090_01"
                event_count = 2
            else:
                ran = False
                script = ""
                event_count = 1
            return _row(
                case,
                ok=True,
                exited=True,
                ran_morning_event=ran,
                event_script=script,
                error="",
                event_count=event_count,
                fam_in_room=state["fam_in_room"],
                player_in_fam_room=state["player_in_fam_room"],
            )
        if choice == 2:
            return _row(
                case,
                ok=True,
                exited=False,
                ran_morning_event=False,
                event_script="",
                error="",
                event_count=1,
                fam_in_room=state["fam_in_room"],
                player_in_fam_room=state["player_in_fam_room"],
            )
        return _row(
            case,
            ok=False,
            exited=False,
            ran_morning_event=False,
            event_script="",
            error="invalid fam room exit choice",
            event_count=0,
            fam_in_room=state["fam_in_room"],
            player_in_fam_room=state["player_in_fam_room"],
        )

    if kind == "resolve_fam_room_documents":
        choice = int(case.get("choice", 0))
        read = choice == 1
        return _row(case, event_count=2 if read else 1, read=read)

    if kind == "resolve_door_to_bar":
        remain = state["remain_life"]
        if remain == 0:
            remain_case = 0
        elif remain == 1:
            remain_case = 1
        else:
            remain_case = 2
        end05 = bool(state["trip_death"])
        lose = bool(state["lose_search"]) or state["last_result"] == "Lose"
        if remain_case == 1:
            fam_anim_count = 2
            dialogue_count = 2
        else:
            fam_anim_count = 3
            dialogue_count = 3
        event_count = (1 if end05 else 0) + 2
        state["search_active"] = False
        return _row(
            case,
            ok=True,
            remain_life_case=remain_case,
            end05_script=end05,
            camera_offset_z=50 if lose else 10,
            fam_anim_tags=fam_anim_count,
            dialogue_keys=dialogue_count,
            event_count=event_count,
            search_active=state["search_active"],
        )

    if kind == "apply_challenge_mood":
        level = int(case.get("level", 0))
        if 1 <= level <= 5:
            ok = True
            state["challenge_bgm_level"] = level
        else:
            ok = False
        return _row(case, result=ok, challenge_bgm_level=state["challenge_bgm_level"])

    if kind == "select_fam_talk_bgm":
        return _row(case, bgm=select_fam_talk_bgm(state))

    if kind == "build_fam_talk_choices":
        return _row(case, choices=build_fam_talk_choices(state))

    if kind == "execute_fam_talk_choice":
        choice = int(case.get("choice", 0))
        result = _execute_fam_talk_choice(catalog, state, choice)
        return _row(
            case,
            ok=result["ok"],
            action=result["action"],
            rounds_advanced=result["rounds_advanced"],
            coins_spent=result["coins_spent"],
            error=result["error"],
            event_count=result["event_count"],
            coins=state["coins"],
            level_win_count=state["level_win_count"],
            challenge_rounds_advanced=state["challenge_rounds_advanced"],
            search_active=state["search_active"],
            bar_drink_used=state["bar_drink_used"],
            bar_drink_count=state["bar_drink_count"],
        )

    if kind == "select_bar_talk_case":
        return {
            "id": str(case.get("id", "")),
            "kind": kind,
            "case": select_bar_talk_case(state),
        }

    return _row(case, error="unknown flow kind")


def expected_flows(catalog: dict, cases: list[dict]) -> list[dict]:
    return [expected_flow_case(catalog, c) for c in cases]
