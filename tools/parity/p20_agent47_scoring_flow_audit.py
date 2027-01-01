#!/usr/bin/env python3
"""p20 helper agent-47: scoring/result transition audit for the host playthrough trace.

Validates the scoring/result portion of a ``dg-parity-trace-v1`` JSONL trace
against the recovered p86 evidence:

* difficulty select stage (``WB_DifficultySelect`` + ``bind_difficulty_select``):
  recovered Normal preview values (alcohol_max 15, lp 0, initial_hand 0,
  hand_limit 2, level 1, max_level 20) and real localized English labels.
* bar round session golden: ``run_full_round_scenario(20261229)`` must match
  the current merged p95+fix12 pins (598 entries, 153 ticks, trace hash
  c187ff5fc44a2794; seed 12345 => 598 entries / 607f895985e17c6e). This is the
  a57+a13+a60+a18 union plus the fix12 F1/F2 polarity/gate union and fix12c
  par03 LP residual (a16 + a49 R2-1/R2-2 + a25 P03-C + a22 + a13 BustPlayer
  F3/F4 + a60 F7 Ending_01 + a18 F5 GameOver + F1/F2 + LP=0 reset row):
  fix12 P03-C wires
  Cheer's recovered IsFamOverkill/GetExcessAlcohol evaluation into ctx and
  records one ``overkill`` trace row per Cheer (+6 vs the pre-fix a16/a49 base
  562 / 0518e3a233655d38); a13 splits BustPlayer's synchronous coin flip into
  the recovered Start CoinFlip -> OnPressed -> Result/RandomBool + WaitDelay
  (2.0 s) -> OnFinish chain (+121 ticks) and adds end_ability@368/@3260/@290,
  coin_flip_start, coin_flip_finish and 3x restart_glass rows (+8 -> 576 /
  59cf0e5d7ee1cf6e; previously 568 / 32 ticks / aa251774ca587d40); a18 F5
  gates WB_GameOver/growth on RunScriptAsync(CS_Battle_GameOver) completion
  and adds 13 GameOver lifecycle rows (+13 -> 589 / 571eb369dfbe3c52), then
  the fix12 F1/F2 polarity/gate union (+8) and fix12c par03 LP residual
  gave 597 / a6ce4727d645f155, then the decoded second HideCoinUI occurrence
  in CS_EVENT_010_00 completion (+1, agent-44 r3) gives 598 /
  c187ff5fc44a2794 (seed 12345: 598 / 607f895985e17c6e). Pass
  ``--session-trace-hash`` only when auditing an older trace against its own
  golden.
* BustBartender victory coin reward: p86 removed the synthetic
  ``victory_coin_reward = 100`` host hook; with fix12 P03-C overkill wiring the
  recovered p07 U08 CalcVictoryCoinReward sees real round state (turn-4 Fam
  118/6 => excess 112 >= margin 10, alcohol score 120) and yields
  ``base=800 coins=1600 resolved=true unresolved=`` (rule 1 MultiplyCostCoin
  x2) and ``add_coin amount=1600 coin=0->1600`` (analysis/gameplay/
  r15_full_round_trace.txt). The pre-fix zero-context result was ``base=0
  coins=0``.
* GameOver session events (growth_transition, add_battle_xp, choice_dialog,
  growth_layout) as emitted by ``MainGameSession``.
* Result binder (``scoring_ui::bind_game_over``) at the result stage:
  4 recovered level-1 status rows (p86 level_stat_rows returns the four
  recovered descriptors), choice dialog keys/use_money/retry_text_resolved/
  hide_retry_button, gauge/choice bound texts and score records consistent with
  the growth transition.

The audit is intentionally strict: the pre-p86 base (origin/agent-44/p20
@486a7c4) produces status_rows=6, victory_coin base=100/coins=200
unresolved=U08 and session hash 18ab32864d7c9869, all of which fail here.

Usage:
    python tools/parity/p20_agent47_scoring_flow_audit.py --trace trace.jsonl \
        [--json-out evidence.json]

Exit status 0 only when every check passes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

AUDIT_VERSION = "p20-agent47-scoring-flow-v1"

# Recovered p86 expectations refreshed by fix12 helper agent-57 for the merged
# tree (a57 R2 + a13 F3/F4 + a60 F7 + a18 F5).
# Sources:
#  * analysis/gameplay/r15_full_round_trace.txt (598 entries, normalized LF
#    37,580 bytes, sha256
#    2791dec3a3edcf854ee04bccd9aeecc5eaca9dc3e6d97d5486ee05b2df0a3766;
#    regenerated from the merged a57+a60+a18 tree + fix12 F1/F2 union + fix12c
#    LP residual reset row lp=0 + decoded second HideCoinUI occurrence)
#  * tests/gameplay/test_scoring.cpp (lv1 level_stat_rows == 4 descriptors)
#  * tests/scoring_ui/test_scoring_ui.cpp (bind_game_over status_rows == 4)
#  * tests/gameplay/test_main_game_session_scenario.cpp (598 entries, 153 ticks,
#    trace_hash c187ff5fc44a2794; seed 12345 -> 598 / 607f895985e17c6e)
P86_SESSION_TRACE_HASH = "c187ff5fc44a2794"
P86_SESSION_ENTRIES = 598
P86_SESSION_TICKS = 153
P86_SEED12345_HASH = "607f895985e17c6e"
P86_SEED12345_ENTRIES = 598

DIFFICULTY_SELECTED = {
    "difficulty": "normal",
    "level": 1,
    "max_level": 20,
    "alcohol_max": 15,
    "hand_limit": 2,
    "initial_hand": 0,
    "lp": 0,
}
MENU_VALUES = {
    "value_alcohol_max": "15",
    "value_lp": "0",
    "value_initial_hand": "0",
    "value_hand_limit": "2",
}
MENU_LABELS = {
    "label_alcohol_max": "Max Intoxication",
    "label_lp": "Lives (number of candles)",
    "label_initial_hand": "Starting Hand Size",
    "label_hand_limit": "Max Hand Size",
}
VICTORY_COIN = {"base": 800, "coins": 1600, "resolved": "true", "unresolved": ""}
ADD_COIN = {"amount": 1600, "coin_before": 0, "coin_after": 1600}
GAME_OVER_GROWTH = {
    "xp_granted": 0,
    "total_xp_before": 0,
    "total_xp_after": 0,
    "level_before": 1,
    "level_after": 1,
    "ticks": 1,
    "finished": "true",
}
GAME_OVER_CHOICE_DETAIL = {
    "left": "SYS_05BTN_END_000",
    "right": "SYS_05BTN_TTL_000",
    "use_money": "false",
    "retry_text_resolved": "true",
}
GROWTH_LAYOUT = {
    "retry_map": "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame",
    "title_map": "/Game/Bacchus/Maps/Boot.Boot",
    "title_option": "From=Menu?",
    "fade_out_delay": "0.600000",
}
BINDER_GROWTH = {
    "status_rows": 4,
    "finished": True,
    "level_before": 1,
    "level_after": 1,
    "xp_granted": 0,
    "total_xp_before": 0,
    "total_xp_after": 0,
    "ticks_executed": 1,
}
BINDER_CHOICE = {
    "left_key": "SYS_05BTN_END_000",
    "right_key": "SYS_05BTN_TTL_000",
    "use_money": False,
    "retry_text_resolved": True,
    "hide_retry_button": False,
}
RESULT_CHOICE_TEXT = "Title Screen"
RESULT_CHOICE_WIDGET = (
    "CanvasPanel_12/Root_Hand_Left/Root_Hand_Left_text/"
    "WidgetSwitcher_Text_Left/TextBox_Left"
)
GAUGE_CURRENT_WIDGET = (
    "CanvasPanel_19/VerticalBox_67/WB_GameOver_Gauge/"
    "HorizontalBox_50/Text_CurrentLevel"
)
GAUGE_MAX_WIDGET = (
    "CanvasPanel_19/VerticalBox_67/WB_GameOver_Gauge/"
    "HorizontalBox_50/Text_MaxLevel"
)


def load_trace(path: str | Path) -> tuple[list[dict], bytes]:
    raw = Path(path).read_bytes()
    records = [json.loads(line) for line in raw.decode("utf-8").splitlines()
               if line.strip()]
    if not records:
        raise ValueError(f"empty trace: {path}")
    return records, raw


def parse_kv_detail(detail: str) -> dict[str, str]:
    """Parse ``key=value`` tokens; values may be empty (``unresolved=``)."""
    out: dict[str, str] = {}
    if not isinstance(detail, str):
        return out
    for token in detail.split():
        if "=" not in token:
            continue
        key, value = token.split("=", 1)
        out[key] = value
        m = re.match(r"^(-?\d+)->(-?\d+)$", value)
        if m:
            out[key + "_before"] = m.group(1)
            out[key + "_after"] = m.group(2)
    return out


def _events(records: list[dict], name: str) -> list[dict]:
    return [r for r in records
            if r.get("type") == "event" and r.get("name") == name]


def _is_session_event(rec: dict) -> bool:
    data = rec.get("data")
    return isinstance(data, dict) and "seq" in data and "state" in data


def _scores(records: list[dict], target: str, reason: str | None = None) -> list[dict]:
    matches = [r for r in records
               if r.get("type") == "score" and r.get("target") == target]
    if reason is not None:
        matches = [r for r in matches if r.get("reason") == reason]
    return matches


class Checks:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def check(self, check_id: str, ok: bool, detail: str) -> bool:
        self.items.append({"id": check_id, "ok": bool(ok), "detail": detail})
        return bool(ok)

    def eq(self, check_id: str, actual, expected, what: str = "") -> bool:
        ok = actual == expected
        label = (what + ": ") if what else ""
        return self.check(check_id, ok, f"{label}expected {expected!r}, got {actual!r}")

    def contains(self, check_id: str, haystack: str, needle: str,
                 what: str = "") -> bool:
        ok = needle in (haystack or "")
        label = (what + ": ") if what else ""
        return self.check(check_id, ok,
                          f"{label}expected {needle!r} in {haystack!r}")


def audit_records(records: list[dict],
                  session_trace_hash: str = P86_SESSION_TRACE_HASH) -> dict:
    checks = Checks()
    if len(records) < 3:
        checks.check("trace.structure", False,
                     f"expected header + body + summary, got {len(records)} records")
        return _result(checks)

    header = records[0]
    body = records[1:-1]
    summary = records[-1]
    if summary.get("type") != "summary" and header.get("type") == "summary":
        header, summary = summary, header

    # ---- Header / summary contract -------------------------------------
    checks.eq("trace.schema", header.get("schema"), "dg-parity-trace-v1")
    checks.eq("trace.source", header.get("source"), "port")
    checks.check("trace.screens.result",
                 "result" in (header.get("screens") or []),
                 f"header.screens={header.get('screens')!r}")
    checks.eq("trace.summary.result", summary.get("result"), "ok")
    checks.eq("trace.summary.type", summary.get("type"), "summary")
    counters = summary.get("counters")
    if not isinstance(counters, dict):
        counters = {}
        checks.check("trace.summary.counters", False, "summary.counters missing")

    # ---- Result-screen state coverage ----------------------------------
    result_states = [r for r in body
                     if r.get("type") == "state" and r.get("screen") == "result"]
    checks.check("result.state_record", bool(result_states),
                 f"state records with screen=result: {len(result_states)}")

    # ---- Difficulty stage ----------------------------------------------
    diff_events = _events(body, "difficulty_selected")
    if diff_events:
        data = diff_events[0].get("data") or {}
        for key, expected in DIFFICULTY_SELECTED.items():
            checks.eq(f"difficulty.{key}", data.get(key), expected)
        checks.check("difficulty.bound",
                     isinstance(data.get("bound"), int) and data.get("bound", 0) > 0,
                     f"difficulty select bound paths: {data.get('bound')!r}")
    else:
        checks.check("difficulty.event", False,
                     "missing difficulty_selected event")

    menu_ui = {}
    for rec in body:
        if rec.get("type") == "ui" and rec.get("screen") == "menu":
            tag = rec.get("tag")
            if tag:
                menu_ui[tag] = rec.get("text", "")
    for tag, expected in MENU_VALUES.items():
        checks.eq(f"menu.{tag}", menu_ui.get(tag), expected)
    for tag, expected in MENU_LABELS.items():
        checks.eq(f"menu.{tag}", menu_ui.get(tag), expected)

    # ---- Session golden / round category -------------------------------
    checks.eq("session.entries", counters.get("session_entries"),
              P86_SESSION_ENTRIES)
    checks.eq("session.ticks", counters.get("session_ticks"), P86_SESSION_TICKS)
    checks.eq("session.trace_hash", counters.get("session_trace_hash"),
              session_trace_hash)

    # ---- BustBartender victory coin (p86 U08 recovered default) --------
    victory = [r for r in _events(body, "victory_coin")
               if _is_session_event(r)
               and (r.get("data") or {}).get("state") == "BustBartender"]
    if victory:
        parsed = parse_kv_detail(victory[0].get("detail", ""))
        checks.eq("victory_coin.base", parsed.get("base"),
                  str(VICTORY_COIN["base"]))
        checks.eq("victory_coin.coins", parsed.get("coins"),
                  str(VICTORY_COIN["coins"]))
        checks.eq("victory_coin.resolved", parsed.get("resolved"),
                  VICTORY_COIN["resolved"])
        checks.eq("victory_coin.unresolved", parsed.get("unresolved", ""),
                  VICTORY_COIN["unresolved"])
        checks.check("victory_coin.no_synthetic_hook",
                     "base=100" not in victory[0].get("detail", ""),
                     "p86 removed the synthetic victory_coin_reward=100 hook; "
                     f"detail={victory[0].get('detail')!r}")
    else:
        checks.check("victory_coin.event", False,
                     "missing BustBartender session victory_coin event")

    add_coin = [r for r in _events(body, "add_coin")
                if _is_session_event(r)
                and (r.get("data") or {}).get("state") == "BustBartender"]
    if add_coin:
        parsed = parse_kv_detail(add_coin[0].get("detail", ""))
        checks.eq("add_coin.amount", parsed.get("amount"),
                  str(ADD_COIN["amount"]))
        checks.eq("add_coin.coin_before", parsed.get("coin_before"),
                  str(ADD_COIN["coin_before"]))
        checks.eq("add_coin.coin_after", parsed.get("coin_after"),
                  str(ADD_COIN["coin_after"]))
    else:
        checks.check("add_coin.event", False,
                     "missing BustBartender session add_coin event")

    coin_scores = _scores(body, "coins", "bust_bartender_victory_coin")
    if coin_scores:
        checks.eq("score.coins.delta", coin_scores[0].get("delta"),
                  ADD_COIN["amount"])
        checks.eq("score.coins.value", coin_scores[0].get("value"),
                  ADD_COIN["coin_after"])
    else:
        # The owner runner may omit coin score records; if any bust_bartender
        # coin score record exists it must carry the recovered reward amount.
        mismatched = [r for r in _scores(body, "coins")
                      if r.get("reason") == "bust_bartender_victory_coin"
                      and r.get("delta") not in (ADD_COIN["amount"], None)]
        checks.check("score.coins.no_mismatched_reward", not mismatched,
                     f"unexpected coin score records: {mismatched!r}")

    # ---- GameOver session events (MainGameSession) ---------------------
    growth_session = [r for r in _events(body, "growth_transition")
                      if _is_session_event(r)
                      and (r.get("data") or {}).get("state") == "GameOver"]
    if growth_session:
        parsed = parse_kv_detail(growth_session[0].get("detail", ""))
        for key, expected in GAME_OVER_GROWTH.items():
            checks.eq(f"gameover.growth.{key}", parsed.get(key), str(expected))
    else:
        checks.check("gameover.growth.event", False,
                     "missing GameOver session growth_transition event")

    battle_xp = [r for r in _events(body, "add_battle_xp")
                 if _is_session_event(r)
                 and (r.get("data") or {}).get("state") == "GameOver"]
    if battle_xp:
        parsed = parse_kv_detail(battle_xp[0].get("detail", ""))
        checks.eq("gameover.add_battle_xp.xp", parsed.get("xp"), "0")
        checks.eq("gameover.add_battle_xp.total_xp", parsed.get("total_xp"), "0")
        checks.eq("gameover.add_battle_xp.level", parsed.get("level"), "1")
    else:
        checks.check("gameover.add_battle_xp.event", False,
                     "missing GameOver add_battle_xp event")

    choice_session = [r for r in _events(body, "choice_dialog")
                      if _is_session_event(r)
                      and (r.get("data") or {}).get("state") == "GameOver"]
    if choice_session:
        parsed = parse_kv_detail(choice_session[0].get("detail", ""))
        for key, expected in GAME_OVER_CHOICE_DETAIL.items():
            checks.eq(f"gameover.choice.{key}", parsed.get(key), expected)
    else:
        checks.check("gameover.choice.event", False,
                     "missing GameOver session choice_dialog event")

    layout_events = [r for r in _events(body, "growth_layout")
                     if _is_session_event(r)
                     and (r.get("data") or {}).get("state") == "GameOver"]
    if layout_events:
        parsed = parse_kv_detail(layout_events[0].get("detail", ""))
        for key, expected in GROWTH_LAYOUT.items():
            checks.eq(f"gameover.layout.{key}", parsed.get(key), expected)
    else:
        checks.check("gameover.layout.event", False,
                     "missing GameOver growth_layout event")

    # ---- Result binder (scoring_ui::bind_game_over) --------------------
    growth_binder = [r for r in _events(body, "growth_transition")
                     if not _is_session_event(r)
                     and isinstance(r.get("data"), dict)
                     and "status_rows" in (r.get("data") or {})]
    if growth_binder:
        data = growth_binder[0]["data"]
        for key, expected in BINDER_GROWTH.items():
            checks.eq(f"result.growth.{key}", data.get(key), expected)
        checks.check("result.growth.bound",
                     isinstance(data.get("bound"), int) and data.get("bound", 0) > 0,
                     f"result bind bound paths: {data.get('bound')!r}")
    else:
        checks.check("result.growth.event", False,
                     "missing bound growth_transition event with status_rows")

    choice_binder = [r for r in _events(body, "choice_dialog")
                     if not _is_session_event(r)
                     and isinstance(r.get("data"), dict)
                     and "left_key" in (r.get("data") or {})]
    if choice_binder:
        data = choice_binder[0]["data"]
        for key, expected in BINDER_CHOICE.items():
            checks.eq(f"result.choice.{key}", data.get(key), expected)
        checks.check("result.choice.no_guessed_english_fallback",
                     data.get("left_key") == "SYS_05BTN_END_000"
                     and data.get("right_key") == "SYS_05BTN_TTL_000",
                     "p86 scoring_ui resolves real keys without guessed-English "
                     f"fallback (keys={data.get('left_key')!r}/"
                     f"{data.get('right_key')!r})")
    else:
        checks.check("result.choice.event", False,
                     "missing bound choice_dialog event with left_key")

    xp_scores = _scores(body, "xp.total", "growth_transition")
    level_scores = _scores(body, "player.level", "growth_transition")
    checks.eq("result.score.xp.count", len(xp_scores), 1)
    checks.eq("result.score.level.count", len(level_scores), 1)
    if xp_scores:
        checks.eq("result.score.xp.value", xp_scores[0].get("value"),
                  BINDER_GROWTH["total_xp_after"])
        checks.eq("result.score.xp.delta", xp_scores[0].get("delta"),
                  BINDER_GROWTH["xp_granted"])
    if level_scores:
        checks.eq("result.score.level.value", level_scores[0].get("value"),
                  BINDER_GROWTH["level_after"])
        checks.eq("result.score.level.delta", level_scores[0].get("delta"),
                  BINDER_GROWTH["level_after"] - BINDER_GROWTH["level_before"])

    result_ui: dict[tuple[str, str], str] = {}
    for rec in body:
        if rec.get("type") == "ui" and rec.get("screen") == "result":
            result_ui[(rec.get("tag", ""), rec.get("widget", ""))] = rec.get("text", "")
    checks.eq("result.ui.gauge_current_level",
              result_ui.get(("bound_gauge", GAUGE_CURRENT_WIDGET)),
              str(BINDER_GROWTH["level_after"]))
    checks.eq("result.ui.gauge_max_level",
              result_ui.get(("bound_gauge", GAUGE_MAX_WIDGET)), "20")
    checks.eq("result.ui.bound_choice_title",
              result_ui.get(("bound_choice", RESULT_CHOICE_WIDGET)),
              RESULT_CHOICE_TEXT)

    if "result_status_rows" in counters:
        checks.eq("summary.result_status_rows", counters.get("result_status_rows"),
                  BINDER_GROWTH["status_rows"])
    if "result_bound" in counters:
        checks.check("summary.result_bound",
                     isinstance(counters.get("result_bound"), int)
                     and counters.get("result_bound", 0) > 0,
                     f"summary.result_bound={counters.get('result_bound')!r}")

    return _result(checks, counters=counters, header_screens=header.get("screens"))


def _result(checks: Checks, counters: dict | None = None,
            header_screens: list | None = None) -> dict:
    failed = [c for c in checks.items if not c["ok"]]
    return {
        "audit": AUDIT_VERSION,
        "ok": not failed,
        "checks_total": len(checks.items),
        "checks_passed": len(checks.items) - len(failed),
        "failures": failed,
        "checks": checks.items,
        "observed": {
            "summary_counters": {
                k: counters.get(k)
                for k in ("session_entries", "session_ticks", "session_trace_hash",
                          "result_status_rows", "result_bound")
            } if counters else {},
            "header_screens": header_screens,
        },
    }


def audit_file(path: str | Path,
               session_trace_hash: str = P86_SESSION_TRACE_HASH) -> dict:
    records, raw = load_trace(path)
    result = audit_records(records, session_trace_hash=session_trace_hash)
    result["trace"] = {
        "path": str(path),
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "records": len(records),
    }
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--trace", required=True, help="dg-parity-trace-v1 JSONL path")
    parser.add_argument("--json-out", help="write full audit JSON to this path")
    parser.add_argument("--quiet", action="store_true", help="only print failures")
    parser.add_argument(
        "--session-trace-hash", default=P86_SESSION_TRACE_HASH,
        help="expected r15 session trace hash (default: current merged "
             f"fix12c golden {P86_SESSION_TRACE_HASH}; pass an older golden "
             "such as 571eb369dfbe3c52, 1f78bbcd77032a08 or f142f4eacaa64e57 "
             "only when auditing that older trace)")
    args = parser.parse_args(argv)
    try:
        result = audit_file(args.trace, session_trace_hash=args.session_trace_hash)
    except Exception as exc:  # noqa: BLE001 - CLI must report parse errors as failure
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if not args.quiet:
        print(f"{AUDIT_VERSION}: trace={result['trace']['path']} "
              f"bytes={result['trace']['bytes']} sha256={result['trace']['sha256']} "
              f"records={result['trace']['records']}")
        print(f"checks passed: {result['checks_passed']}/{result['checks_total']}")
    for failure in result["failures"]:
        print(f"FAIL {failure['id']}: {failure['detail']}")
    if result["ok"]:
        print("RESULT: PASS (p86 scoring/result transitions conform)")
        return 0
    print(f"RESULT: FAIL ({len(result['failures'])} failing checks)")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
