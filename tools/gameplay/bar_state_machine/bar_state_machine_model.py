#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deterministic trace simulator for the p05 recovered bar-loop state machine.

Pure standard library. Loads analysis/gameplay/bar_state_machine_recovered.json
and evaluates the recovered branches/guards/actions for every trace vector.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

SCHEMA = "dgps4.gameplay.bar_state_machine_recovered/1"
DEFAULT_RECOVERED = "analysis/gameplay/bar_state_machine_recovered.json"

# No-transition traces (self-loop / normal boot path / dev one-shot blocked).
TWICEFAM_TRACE = [
    "HasGameplayTag(Twice.Fam)==true",
    "SendGameplayEventToAll(Bacchus.Event.Glass.Selected.Fam)",
    "GiveAbilityAndActivateOnceWithEventData(GA_Fam_SelectGlass_C)",
]
G13_NORMAL_TRACE = [
    "Boot BeginPlay",
    "LoadAsset(LV_Sandbox_MainGame)@216 preload",
    "ShouldPlayBootFlow",
    "ShowFirstLanguageSelectIfNeeded",
    "Play LogoMovie",
    "OnFinishFadeOut -> Show Title",
]
G13_DEV_TWO_BLOCKED_TRACE = [
    "Guard DevelopmentBuild()@1659/@1679",
    "PushExecutionFlow(353)@1319",
    "Guard Temp_bool_IsClosed==true@353 -> PopExecutionFlow (no OpenLevel)",
]


@dataclass
class StepResult:
    state: str
    transition_ids: List[str] = field(default_factory=list)
    next: str = ""
    trace: List[str] = field(default_factory=list)
    outcome: Optional[str] = None
    blocker_id: Optional[str] = None
    resume: Optional[str] = None
    level: Optional[int] = None

    def as_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "state": self.state,
            "transition_ids": list(self.transition_ids),
            "next": self.next,
            "trace": list(self.trace),
        }
        if self.outcome is not None:
            out["outcome"] = self.outcome
        if self.blocker_id is not None:
            out["blocker_id"] = self.blocker_id
        if self.resume is not None:
            out["resume"] = self.resume
        if self.level is not None:
            out["level"] = self.level
        return out


class RecoveredMachine:
    def __init__(self, data: Dict[str, Any]):
        if data.get("schema") != SCHEMA:
            raise ValueError(f"unexpected schema {data.get('schema')!r}")
        self.data = data
        self.transitions = {t["id"]: t for t in data["transitions"]}
        self.vectors = {v["id"]: v for v in data["trace_vectors"]}
        self.states = {s["id"]: s for s in data["states"]}

    @classmethod
    def load(cls, path: str | Path) -> "RecoveredMachine":
        with open(path, encoding="utf-8") as f:
            return cls(json.load(f))

    def _emit(self, tid: str, next_state: str, *, outcome: Optional[str] = None,
              blocker_id: Optional[str] = None, resume: Optional[str] = None,
              level: Optional[int] = None, trace: Optional[List[str]] = None) -> StepResult:
        t = self.transitions.get(tid)
        actions = list(t["actions"]) if t is not None else []
        return StepResult(
            state="",
            transition_ids=[tid] if tid else [],
            next=next_state,
            trace=list(trace) if trace is not None else actions,
            outcome=outcome,
            blocker_id=blocker_id,
            resume=resume,
            level=level,
        )

    def step(self, state: str, inputs: Dict[str, Any]) -> StepResult:
        """Evaluate one state/flow step. Returns transition id(s), next node and ordered trace."""
        r: StepResult
        if state == "Start":
            if inputs.get("ability_started") and inputs.get("run_script_completed"):
                r = self._emit("T01", "PlayDrinkToBoard")
            else:
                r = StepResult(state, next=state)
        elif state == "PlayDrinkToBoard":
            if inputs.get("drink_placement_or_selection_accepted"):
                r = self._emit("T02", "ShuffleDrinksOnBoard")
            else:
                r = StepResult(state, next=state)
        elif state == "ShuffleDrinksOnBoard":
            if inputs.get("shuffle_complete"):
                r = self._emit("T03", "SelectTrickCard")
            else:
                r = StepResult(state, next=state)
        elif state == "SelectTrickCard":
            if inputs.get("trick_card_phase_done"):
                r = self._emit("T04", "SelectGlassPlayer")
            else:
                r = StepResult(state, next=state)
        elif state == "SelectGlassPlayer":
            skip = bool(inputs.get("Skip.Player"))
            selected = bool(inputs.get("glass_selected"))
            twice = bool(inputs.get("Twice.Player"))
            if selected and twice and not skip:
                r = self._emit("T06", "SelectGlassPlayer", level=1)
            elif skip or selected:
                r = self._emit("T05", "SelectGlassBartender")
            else:
                r = StepResult(state, next=state)
        elif state == "SelectGlassBartender":
            if inputs.get("Twice.Fam"):
                r = StepResult(state, next="SelectGlassBartender (re-entry)", trace=list(TWICEFAM_TRACE))
            elif inputs.get("Skip.Player") or inputs.get("IsSelectedByPlayerAndBartender") is True:
                r = self._emit("T07", "SelectedGlassBoth")
            elif inputs.get("IsSelectedByPlayerAndBartender") is False:
                r = self._emit("T08", "SelectGlassPlayer")
            else:
                r = StepResult(state, next=state)
        elif state == "SelectedGlassBoth":
            if inputs.get("entry"):
                r = self._emit("T10", "Cheer")
            elif (inputs.get("Cheer_activated_and_ended")
                  and inputs.get("Turn.End_received")
                  and inputs.get("glass_return_timeline_finished")):
                r = self._emit("T09", "DrawCard")
            else:
                r = StepResult(state, next=state)
        elif state == "DrawCard":
            if inputs.get("draw_or_discard_finished"):
                r = self._emit("T11", "SuggestChangeRules")
            else:
                r = StepResult(state, next=state)
        elif state == "SuggestChangeRules":
            # T12/T13 recovered predicate (agent-36 Kismet decode):
            # BooleanOR(BCS_MainGameSubsystem::IsFamRuleGaugeFull(),
            # this.ForceSuggest). TRUE -> T12 full suggestion/accept flow;
            # FALSE -> T13 Idle skip (@2641 Idle -> @2961 Transition).
            if inputs.get("fam_rule_gauge_full") or inputs.get("force_suggest"):
                r = self._emit("T12", "PlayDrinkToBoard")
            elif inputs.get("idle_skip_completed"):
                r = self._emit("T13", "PlayDrinkToBoard")
            else:
                r = StepResult(state, next=state)
        elif state == "ChoiseSkillItem":
            if inputs.get("selection_done_or_skip"):
                r = self._emit("T14", "SuggestChangeRules")
            else:
                r = StepResult(state, next=state)
        elif state == "ReduceAlcohol":
            if inputs.get("state_entered"):
                r = self._emit("T15", "PlayDrinkToBoard")
            else:
                r = StepResult(state, next=state)
        elif state == "CustomDeck":
            if inputs.get("state_entered"):
                r = self._emit("T16", "1stCheers")
            else:
                r = StepResult(state, next=state)
        elif state == "1stCheers":
            if inputs.get("first_cheers_selection_done"):
                r = self._emit("T17", "SelectGlassBartender")
            else:
                r = StepResult(state, next=state)
        elif state == "CoinFlip":
            res = str(inputs.get("coinflip_result", ""))
            if "RandResult<4" in res:
                r = self._emit("T19", "SelectGlassBartender")
            elif "RandResult>=4" in res or "FixResult.Front" in res:
                r = self._emit("T18", "SelectGlassPlayer")
            else:
                r = StepResult(state, next=state)
        elif state == "Cheer":
            p = bool(inputs.get("IsBustedPlayer"))
            b = bool(inputs.get("IsBustedBartender"))
            if p and b:
                r = self._emit("T22", "BustBoth")
            elif p:
                r = self._emit("T20", "BustPlayer")
            elif b:
                r = self._emit("T21", "BustBartender")
            else:
                r = StepResult(state, next=state)
        elif state == "BustPlayer":
            if "LP" in inputs and int(inputs["LP"]) == 0:
                r = self._emit("T23", "GameOver")
            elif "LP" in inputs and int(inputs["LP"]) != 0:
                if inputs.get("CoinFlip_result_false"):
                    r = self._emit("T24", "SearchMode (subsystem sub-loop)")
                elif inputs.get("CoinFlip_result_true"):
                    r = self._emit("T25", "ChoiseSkillItem")
                else:
                    r = StepResult(state, next=state)
            else:
                r = StepResult(state, next=state)
        elif state == "BustBartender":
            if inputs.get("bartender_busted"):
                r = self._emit("T26", "ChoiseSkillItem")
            else:
                r = StepResult(state, next=state)
        elif state == "BustBoth":
            if inputs.get("both_busted"):
                r = self._emit("T27", "Terminal (CS_Battle_Draw)", resume="Start")
            else:
                r = StepResult(state, next=state)
        elif state == "Ending_01":
            if inputs.get("ending_screen_choreography_done"):
                r = self._emit("T28", "WB_GameOver (UI)")
            else:
                r = StepResult(state, next=state)
        elif state == "EndingTrigger":
            if inputs.get("AchieveEnding"):
                r = self._emit(
                    "T29",
                    "(no transition to GA_MainGameState_Ending*)",
                    outcome="blocked",
                    blocker_id="B-T29-BLUEPRINT-ENDING-TRIGGER",
                )
            else:
                r = StepResult(state, next=state)
        elif state == "Boot.umap":
            if inputs.get("DevBuild_Two"):
                if inputs.get("Temp_bool_IsClosed"):
                    r = StepResult(state, next="Boot.umap (dev Two one-shot blocked)",
                                   trace=list(G13_DEV_TWO_BLOCKED_TRACE))
                else:
                    r = self._emit("G13", "LV_Sandbox_MainGame")
            elif inputs.get("normal_startup"):
                r = StepResult(state, next="Title (WB_Title)", trace=list(G13_NORMAL_TRACE))
            elif inputs.get("BeginPlay"):
                r = self._emit("G01", "Title (WB_Title)")
            else:
                r = StepResult(state, next=state)
        elif state == "WB_Title":
            if inputs.get("NewGame") and inputs.get("difficulty_selected"):
                r = self._emit("G02", "LV_Sandbox_MainGame")
            elif inputs.get("NewGame"):
                r = self._emit("G12", "WB_DifficultySelect / WB_Confirm")
            elif inputs.get("Continue") and inputs.get("save_exists"):
                r = self._emit("G03", "LV_Sandbox_MainGame")
            elif inputs.get("ChallengeStart"):
                r = self._emit("G04", "LV_Sandbox_MainGame")
            elif inputs.get("Exit") and inputs.get("confirmed"):
                r = self._emit("G05", "Quit")
            else:
                r = StepResult(state, next=state)
        elif state == "LV_Sandbox_MainGame":
            fromv = inputs.get("From")
            if fromv == "NewGame":
                r = self._emit("G06", "CS_EVENT_000_00 (NewGame intro)")
            elif fromv == "Continue":
                r = self._emit("G07", "CS_Search_Continue (continue script)")
            elif "From" in inputs:
                r = self._emit("G08", "BCS_MainGameSubsystem:StartGamePhase")
            else:
                r = StepResult(state, next=state)
        elif state == "BCS_MainGameSubsystem::StartGamePhase":
            if (inputs.get("bIsGamePhase") is False
                    and inputs.get("guard_5d0") is False
                    and inputs.get("obj110_is_4_or_null") is True):
                level = 1 if inputs.get("FinishedOpening") else 0
                r = self._emit("G09", "GA_MainGameState_Start", level=level)
            else:
                r = StepResult(state, next=state)
        elif state == "WB_GameOver":
            if inputs.get("Retry"):
                r = self._emit("G10", "LV_Sandbox_MainGame (Retry)")
            elif inputs.get("Title"):
                r = self._emit("G11", "Boot.umap (Title)")
            else:
                r = StepResult(state, next=state)
        elif state in ("GameOver", "Ending", "Ending_02", "WB_GameMenu"):
            # No recovered outgoing Blueprint transition from these states (see T29 blocker / G10-G11 UI flows;
            # WB_GameMenu native quit/title confirmation is documented in Q6 without a state-machine edge).
            r = StepResult(state, next=state)
        else:
            raise KeyError(f"unknown state/flow node: {state}")
        r.state = state
        return r

    def run_vector(self, vector: Dict[str, Any]) -> Tuple[StepResult, List[str]]:
        """Run one deterministic trace vector and return (result, errors)."""
        errors: List[str] = []
        res = self.step(vector["state"], vector.get("inputs", {}))
        exp_ids = vector.get("transition_ids", [])
        if res.transition_ids != exp_ids:
            errors.append(f"transition_ids {res.transition_ids!r} != expected {exp_ids!r}")
        if res.next != vector["expected_next"]:
            errors.append(f"next {res.next!r} != expected {vector['expected_next']!r}")
        expected_trace = vector.get("expected_trace", vector.get("trace"))
        if expected_trace is not None and res.trace != expected_trace:
            errors.append(f"trace {res.trace!r} != expected {expected_trace!r}")
        if vector.get("outcome") is not None and res.outcome != vector["outcome"]:
            errors.append(f"outcome {res.outcome!r} != expected {vector['outcome']!r}")
        if vector.get("blocker_id") is not None and res.blocker_id != vector["blocker_id"]:
            errors.append(f"blocker_id {res.blocker_id!r} != expected {vector['blocker_id']!r}")
        if vector.get("expected_resume") is not None and res.resume != vector["expected_resume"]:
            errors.append(f"resume {res.resume!r} != expected {vector['expected_resume']!r}")
        return res, errors

    def run_all_vectors(self) -> Tuple[int, List[str]]:
        failures: List[str] = []
        for vector in self.data["trace_vectors"]:
            _, errors = self.run_vector(vector)
            for e in errors:
                failures.append(f"{vector['id']}: {e}")
        return len(self.data["trace_vectors"]), failures

    def simulate_sequence(self, steps: Iterable[Tuple[str, Dict[str, Any]]]) -> Dict[str, Any]:
        """Run a multi-step scenario, returning flattened trace/transition order."""
        trace: List[str] = []
        transitions: List[str] = []
        nexts: List[str] = []
        for state, inputs in steps:
            res = self.step(state, inputs)
            trace.extend(res.trace)
            transitions.extend(res.transition_ids)
            nexts.append(res.next)
        return {"transition_order": transitions, "nexts": nexts, "trace": trace}


def simulate_vector_file(recovered_path: str | Path, vector_id: str) -> Dict[str, Any]:
    machine = RecoveredMachine.load(recovered_path)
    vector = machine.vectors[vector_id]
    res, errors = machine.run_vector(vector)
    out = res.as_dict()
    out["errors"] = errors
    return out


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Run p05 bar state machine trace simulator")
    ap.add_argument("--recovered", default=DEFAULT_RECOVERED)
    ap.add_argument("--vector", default=None, help="run one vector id (default: all)")
    args = ap.parse_args()
    machine = RecoveredMachine.load(args.recovered)
    if args.vector:
        out = simulate_vector_file(args.recovered, args.vector)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        raise SystemExit(1 if out["errors"] else 0)
    n, failures = machine.run_all_vectors()
    print(f"bar-state-machine simulator: vectors={n} failures={len(failures)}")
    for f in failures:
        print("FAIL", f)
    raise SystemExit(1 if failures else 0)
