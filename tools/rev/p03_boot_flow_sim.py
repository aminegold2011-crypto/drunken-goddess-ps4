#!/usr/bin/env python3
"""Deterministic simulator for the recovered p03 boot/title screen flow.

Reads ``analysis/gameplay/boot_flow_recovered.json`` and executes the recovered
state machine for hand-authored trace fixtures under
``tests/traces/p03_boot_flow``.  The simulator intentionally does *not* invent
defaults for open UserSettings values: each fixture supplies explicit initial
state (world options, boot-flow flag/tokens, settings, save state).

Usage (from the repo root):
    python -X utf8 tools/rev/p03_boot_flow_sim.py --check
    python -X utf8 tools/rev/p03_boot_flow_sim.py --trace tests/traces/p03_boot_flow/01_first_run_en_natural_end.json
    python -X utf8 tools/rev/p03_boot_flow_sim.py --list
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
MODEL_REL = "analysis/gameplay/boot_flow_recovered.json"
TRACE_DIR_REL = "tests/traces/p03_boot_flow"
TRACE_SCHEMA = "dgps4.gameplay.boot-flow-trace/1"
EXPECTED_MODEL_SCHEMA = "dgps4.gameplay.boot-flow-recovered/1"


class SimError(RuntimeError):
    pass


def load_model() -> dict:
    path = REPO_ROOT / MODEL_REL
    model = json.loads(path.read_text(encoding="utf-8"))
    if model.get("schema") != EXPECTED_MODEL_SCHEMA:
        raise SimError(f"{MODEL_REL}: unexpected schema {model.get('schema')!r}")
    return model


def extract_option(options: str, key: str) -> str | None:
    """Query-style option extractor (0x142892fb0): split on '?', key stricmp."""
    if not options:
        return None
    target = key.lower()
    for segment in options.split("?"):
        if not segment:
            continue
        if "=" not in segment:
            continue
        k, v = segment.split("=", 1)
        if k.lower() == target:
            return v
    return None


def boot_logo_variant_for(culture: str | None) -> str | None:
    """GetLocalizedLogoMovie (0x144e488c0) rule.

    - StartsWith('ja', ignore-case, count 2) -> JP
    - StartsWith('zh-Hans', ignore-case, count 7) or stricmp zh-CN / zh-SG -> SC
    - otherwise (including zh-Hant) or null -> EN
    Returns None when culture itself is unresolved (language timeout open path).
    """
    if culture is None:
        return None
    c = culture.lower()
    if c.startswith("ja"):
        return "JP"
    if c.startswith("zh-hans") or c in ("zh-cn", "zh-sg"):
        return "SC"
    return "EN"


def title_logo_index_for(culture: str | None) -> int | None:
    """WB_Title_Logo Update Image (kismet): en->0, ja->1, zh-Hans->2, default->0."""
    if culture is None:
        return None
    c = culture.lower()
    if c == "en":
        return 0
    if c == "ja":
        return 1
    if c == "zh-hans":
        return 2
    return 0


def _require(mapping: dict, key: str, context: str):
    if not isinstance(mapping, dict) or key not in mapping:
        raise SimError(f"{context}: missing required key {key!r}")
    return mapping[key]


class Simulator:
    def __init__(self, model: dict, trace: dict):
        self.model = model
        self.trace = trace
        self.states = [s["id"] for s in model["states"]]
        self.state_by_id = {s["id"]: s for s in model["states"]}
        self.transitions = {t["id"]: t for t in model["transitions"]}
        self.transitions_by_from: dict[str, list[dict]] = {}
        for t in model["transitions"]:
            self.transitions_by_from.setdefault(t["from_state"], []).append(t)
        self.languages = [l["code"] for l in model["data_assets"]["boot_config"]["languages"]]
        self.initial = self._validated_initial()
        self.env = self._init_env()
        self.current = "engine_preinit"
        self.states_visited = [self.current]
        self.transitions_taken: list[str] = []
        self.inferred_taken: list[str] = []
        self.open_taken: list[str] = []
        self.autoadvance_consumed = False

    def _validated_initial(self) -> dict:
        if self.trace.get("schema") != TRACE_SCHEMA:
            raise SimError(f"trace schema must be {TRACE_SCHEMA!r}")
        initial = _require(self.trace, "initial", "trace")
        world_options = _require(initial, "world_options", "initial")
        boot = _require(initial, "boot_flow", "initial")
        settings = _require(initial, "settings", "initial")
        save = _require(initial, "save", "initial")
        played = _require(boot, "played_flag", "initial.boot_flow")
        if not isinstance(played, int) or isinstance(played, bool) or played not in (0, 1):
            raise SimError("initial.boot_flow.played_flag must be integer 0 or 1")
        saved_token = _require(boot, "saved_token", "initial.boot_flow")
        dev_token = _require(boot, "dev_token", "initial.boot_flow")
        if saved_token is not None and not isinstance(saved_token, str):
            raise SimError("initial.boot_flow.saved_token must be string or null")
        if dev_token is not None and not isinstance(dev_token, str):
            raise SimError("initial.boot_flow.dev_token must be string or null")
        no_lang = _require(settings, "no_language_select", "initial.settings")
        saved_culture = _require(settings, "saved_culture", "initial.settings")
        autoadv = _require(settings, "boot_notice_autoadvance", "initial.settings")
        culture = _require(settings, "culture", "initial.settings")
        if not isinstance(no_lang, bool) or not isinstance(autoadv, bool):
            raise SimError("initial.settings.no_language_select and boot_notice_autoadvance must be bool")
        if saved_culture is not None and not isinstance(saved_culture, str):
            raise SimError("initial.settings.saved_culture must be string or null")
        if culture is not None and not isinstance(culture, str):
            raise SimError("initial.settings.culture must be string or null")
        flags = {}
        for key in ("data_exists", "challenge_exists", "continue_prepare_ok", "challenge_continue_prepare_ok"):
            val = _require(save, key, "initial.save")
            if not isinstance(val, bool):
                raise SimError(f"initial.save.{key} must be bool")
            flags[key] = val
        events = _require(self.trace, "events", "trace")
        if not isinstance(events, list):
            raise SimError("trace.events must be a list")
        for i, ev in enumerate(events):
            if not isinstance(ev, dict) or not isinstance(ev.get("event"), str):
                raise SimError(f"trace.events[{i}] must be an object with string 'event'")
        return {
            "world_options": world_options,
            "played_flag": played,
            "saved_token": saved_token,
            "dev_token": dev_token,
            "no_language_select": no_lang,
            "saved_culture": saved_culture,
            "boot_notice_autoadvance": autoadv,
            "culture": culture,
            "data_exists": flags["data_exists"],
            "challenge_exists": flags["challenge_exists"],
            "continue_prepare_ok": flags["continue_prepare_ok"],
            "challenge_continue_prepare_ok": flags["challenge_continue_prepare_ok"],
        }

    def _init_env(self) -> dict:
        ini = self.initial
        return {
            "played_flag": ini["played_flag"],
            "culture": ini["culture"],
            "boot_logo_variant": None,
            "save_data_exists": ini["data_exists"],
            "challenge_save_exists": ini["challenge_exists"],
            "continue_enabled_at_construct": None,
            "language_deleted_on_save_clear": False,
            "main_game_options": None,
            "main_game_options_source": None,
            "quit_called": False,
            "urls_launched": [],
            "difficulty_selected": None,
            "open_flags": [],
            "language_selected_index": None,
            "boot_notice_shown": False,
            "language_select_shown": False,
        }

    # ---- guards ----

    def _gate_result(self) -> tuple[bool, str]:
        opts = self.initial["world_options"]
        from_val = extract_option(opts, "From")
        if from_val is not None and from_val.lower() == "menu":
            return False, "from_menu"
        if self.env["played_flag"] == 0:
            self.env["played_flag"] = 1
            return True, "first_play_flag_zero"
        saved = self.initial["saved_token"]
        dev = self.initial["dev_token"]
        token_match = saved is not None and dev is not None and saved.lower() == dev.lower()
        if token_match:
            self.env["played_flag"] = 1
            return True, "saved_token_matches_dev_token"
        return False, "played_flag_set_and_token_mismatch"

    def _needs_first_language_select(self) -> bool:
        """NeedsFirstLanguageSelect (0x144dc0750).

        NoLanguageSelect true -> false.  Otherwise return [settings+0x70] <= 1
        where settings+0x68 is the saved-language FString and +0x70 is its Num:
        <= 1 means no saved language yet (null or empty string).
        """
        if self.initial["no_language_select"]:
            return False
        saved = self.initial["saved_culture"]
        return saved is None or saved == ""

    def _transition_guard_ok(self, t: dict, payload: dict) -> bool:
        tid = t["id"]
        if tid == "t_title_newgame_nosave":
            return not self.env["save_data_exists"]
        if tid == "t_title_newgame_hassave":
            return self.env["save_data_exists"]
        if tid == "t_title_continue_blocked":
            return not self.initial["continue_prepare_ok"]
        if tid == "t_title_continue":
            return self.initial["continue_prepare_ok"]
        if tid == "t_title_challenge_nosave":
            return not self.env["challenge_save_exists"]
        if tid == "t_title_challenge_choice":
            return self.env["challenge_save_exists"]
        if tid == "t_confirm_cancelled":
            return payload.get("confirmed") is False
        if tid == "t_confirm_newgame":
            return payload.get("confirmed") is True and payload.get("request_id") == "NewGame"
        if tid == "t_confirm_exit":
            return payload.get("confirmed") is True and payload.get("request_id") == "Exit"
        if tid == "t_confirm_challenge_newgame":
            return payload.get("confirmed") is True and payload.get("request_id") == "ChallengeNewGame"
        if tid == "t_confirm_delete_save":
            return payload.get("confirmed") is True and payload.get("request_id") not in (
                "NewGame",
                "Exit",
                "ChallengeNewGame",
            )
        if tid == "t_choice_continue_challenge":
            return payload.get("request_id") == "ChallengeChoice" and payload.get("choice_index") == 1
        if tid == "t_choice_newgame":
            return payload.get("request_id") == "ChallengeChoice" and payload.get("choice_index") == 2
        if tid == "t_choice_dismissed":
            return payload.get("request_id") != "ChallengeChoice"
        return True

    # ---- effects ----

    def _add_flag(self, flag: str) -> None:
        if flag not in self.env["open_flags"]:
            self.env["open_flags"].append(flag)

    def _apply_transition(self, t: dict, payload: dict) -> None:
        tid = t["id"]
        if t["confidence"] == "inferred":
            self.inferred_taken.append(tid)
        elif t["confidence"] == "open":
            self.open_taken.append(tid)

        if tid == "t_lang_decided":
            idx = payload.get("index")
            if not isinstance(idx, int) or isinstance(idx, bool) or not (0 <= idx < len(self.languages)):
                raise SimError(f"language_decided payload index out of range: {idx!r}")
            self.env["language_selected_index"] = idx
            self.env["culture"] = self.languages[idx]
            self.env["boot_logo_variant"] = boot_logo_variant_for(self.env["culture"])
            self.env["boot_notice_shown"] = True
        elif tid == "t_lang_timeout":
            # Timeout auto-decision language is open (p48_o4): culture and logo variant
            # stay unresolved rather than being guessed.
            self.env["culture"] = None
            self.env["boot_logo_variant"] = None
            self.env["boot_notice_shown"] = True
            self._add_flag("p48_o4_timeout_auto_language_unresolved")
        elif tid == "t_lang_bypass_immediate":
            self.env["boot_logo_variant"] = boot_logo_variant_for(self.env["culture"])
            self.env["boot_notice_shown"] = True
        elif tid == "t_title_show":
            self.env["continue_enabled_at_construct"] = self.env["save_data_exists"]
        elif tid == "t_difficulty_selected":
            if "difficulty" not in payload:
                raise SimError("difficulty_selected event requires payload 'difficulty'")
            self.env["difficulty_selected"] = payload["difficulty"]
        elif tid == "t_confirm_delete_save":
            self.env["language_deleted_on_save_clear"] = True
            self.env["save_data_exists"] = False
            self._add_flag("p48_o3_delete_save_order_open")
        elif tid == "t_newgame_load":
            self.env["main_game_options"] = "From=NewGame?"
            self.env["main_game_options_source"] = "literal bytecode string @1935 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame,true,'From=NewGame?')"
        elif tid == "t_continue_load":
            self.env["main_game_options"] = "From=Continue?"
            self.env["main_game_options_source"] = "literal bytecode string @2120 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame,true,'From=Continue?')"
        elif tid == "t_challenge_load":
            self.env["main_game_options"] = None
            self.env["main_game_options_source"] = "GetChallengeStartMapOptions() (value unresolved, p48_o3; @3768/@3818)"
            self._add_flag("p48_o3_challenge_start_map_options_unresolved")
        elif tid == "t_exit_quit":
            self.env["quit_called"] = True
        elif tid == "t_title_link_qq":
            self.env["urls_launched"].append("https://x.com/pukeygoddess")
        elif tid == "t_title_link_discord":
            self.env["urls_launched"].append("https://alliance-arts.co.jp/redirect/whoyou_discord/ ")
        elif tid == "t_title_link_x":
            self.env["urls_launched"].append("https://steamcommunity.com/app/4150720/discussions/")
        elif tid == "t_title_link_streamguide":
            self.env["urls_launched"].append("https://alliance-arts.co.jp/news-detail/2793/")
        # Record language select visibility when leaving boot_beginplay via gate_true.
        if tid == "t_boot_begin_gate_true":
            self.env["language_select_shown"] = True
        # Confirm challenge choice with save starts with challenge_save_exists true; keep.

    # ---- execution ----

    def _next_auto_event(self) -> str | None:
        if self.current == "engine_preinit":
            return "engine_boot_done"
        if self.current == "boot_beginplay":
            gate, _reason = self._gate_result()
            return "gate_true" if gate else "gate_false"
        if self.current == "language_select":
            if not self._needs_first_language_select():
                return "immediate_finish"
            return None
        if self.current == "boot_notice_logo":
            if self.initial["boot_notice_autoadvance"] and not self.autoadvance_consumed:
                return "autoadvance"
            return None
        if self.current == "title_wait_delay":
            return "title_show"
        return None

    def _take(self, t: dict, payload: dict) -> None:
        if t["id"] == "t_notice_autoadvance":
            self.autoadvance_consumed = True
        self._apply_transition(t, payload)
        self.transitions_taken.append(t["id"])
        self.current = t["to_state"]
        self.states_visited.append(self.current)

    def _settle_auto(self) -> None:
        while True:
            ev = self._next_auto_event()
            if ev is None:
                return
            candidates = [t for t in self.transitions_by_from.get(self.current, []) if t["event"] == ev]
            if len(candidates) != 1:
                raise SimError(f"auto event {ev!r} at state {self.current}: expected 1 transition, got {len(candidates)}")
            self._take(candidates[0], {})

    def run(self) -> dict:
        self._settle_auto()
        for idx, raw_ev in enumerate(self.trace["events"]):
            ev_name = raw_ev["event"]
            payload = {k: v for k, v in raw_ev.items() if k != "event"}
            candidates = [t for t in self.transitions_by_from.get(self.current, []) if t["event"] == ev_name]
            if not candidates:
                raise SimError(
                    f"events[{idx}] {ev_name!r}: no transition from state {self.current!r} "
                    f"(available events: {sorted({t['event'] for t in self.transitions_by_from.get(self.current, [])})})"
                )
            matching = [t for t in candidates if self._transition_guard_ok(t, payload)]
            if len(matching) != 1:
                raise SimError(
                    f"events[{idx}] {ev_name!r} at state {self.current}: expected 1 guard-matching transition, "
                    f"got {[t['id'] for t in matching]} (candidates {[t['id'] for t in candidates]})"
                )
            self._take(matching[0], payload)
            self._settle_auto()

        final_state = self.current
        final = {
            "state": final_state,
            "culture": self.env["culture"],
            "boot_logo_variant": self.env["boot_logo_variant"],
            "title_logo_index": title_logo_index_for(self.env["culture"]),
            "boot_flow_played_flag": self.env["played_flag"],
            "save_data_exists": self.env["save_data_exists"],
            "continue_enabled_at_construct": self.env["continue_enabled_at_construct"],
            "language_deleted_on_save_clear": self.env["language_deleted_on_save_clear"],
            "main_game_options": self.env["main_game_options"],
            "main_game_options_source": self.env["main_game_options_source"],
            "quit_called": self.env["quit_called"],
            "urls_launched": self.env["urls_launched"],
            "open_flags": self.env["open_flags"],
            "difficulty_selected": self.env["difficulty_selected"],
            "inferred_transitions_taken": self.inferred_taken,
            "open_transitions_taken": self.open_taken,
            "language_selected_index": self.env["language_selected_index"],
            "boot_notice_shown": self.env["boot_notice_shown"],
            "language_select_shown": self.env["language_select_shown"],
            "title_entered": "title_menu" in self.states_visited,
        }
        return {
            "name": self.trace.get("name"),
            "states": self.states_visited,
            "transitions": self.transitions_taken,
            "final": final,
        }


def simulate(model: dict, trace: dict) -> dict:
    return Simulator(model, copy.deepcopy(trace)).run()


def compare_expected(result: dict, expected: dict) -> list[str]:
    errors = []
    if "states" not in expected:
        errors.append("expected.states missing")
    elif result["states"] != expected["states"]:
        errors.append(f"states mismatch:\n  actual:   {result['states']}\n  expected: {expected['states']}")
    if "transitions" not in expected:
        errors.append("expected.transitions missing")
    elif result["transitions"] != expected["transitions"]:
        errors.append(f"transitions mismatch:\n  actual:   {result['transitions']}\n  expected: {expected['transitions']}")
    exp_final = expected.get("final")
    if not isinstance(exp_final, dict):
        errors.append("expected.final missing or not object")
    else:
        for key, want in exp_final.items():
            if key not in result["final"]:
                errors.append(f"expected.final.{key}: unknown final field")
            elif result["final"][key] != want:
                errors.append(f"final.{key} mismatch: actual={result['final'][key]!r} expected={want!r}")
    return errors


def list_trace_files() -> list[Path]:
    d = REPO_ROOT / TRACE_DIR_REL
    if not d.exists():
        return []
    return sorted(p for p in d.glob("*.json"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="replay all trace fixtures and verify expected outputs")
    parser.add_argument("--trace", help="run one trace fixture and print JSON result")
    parser.add_argument("--list", action="store_true", help="list trace fixtures")
    args = parser.parse_args()
    model = load_model()
    files = list_trace_files()
    if args.list:
        for p in files:
            print(p.relative_to(REPO_ROOT).as_posix())
        return 0
    if args.trace:
        path = Path(args.trace)
        if not path.is_absolute():
            path = (Path.cwd() / path).resolve()
        trace = json.loads(path.read_text(encoding="utf-8"))
        result = simulate(model, trace)
        sys.stdout.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        return 0
    if args.check:
        if not files:
            print(f"FAIL: no trace fixtures under {TRACE_DIR_REL}")
            return 1
        errors = []
        for p in files:
            try:
                trace = json.loads(p.read_text(encoding="utf-8"))
                result = simulate(model, trace)
            except Exception as exc:
                errors.append(f"{p.name}: simulation error: {exc}")
                continue
            expected = trace.get("expected")
            if not isinstance(expected, dict):
                errors.append(f"{p.name}: missing expected object")
                continue
            for err in compare_expected(result, expected):
                errors.append(f"{p.name}: {err}")
        if errors:
            for err in errors:
                print("FAIL:", err)
            return 1
        print(f"OK: {len(files)} boot-flow trace fixtures replayed deterministically")
        return 0
    parser.error("choose --check, --trace <file> or --list")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
