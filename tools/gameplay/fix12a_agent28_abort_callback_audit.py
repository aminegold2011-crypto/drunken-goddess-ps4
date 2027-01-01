#!/usr/bin/env python3
"""fix12a helper agent-28 static audit: result-script abort/fail callbacks.

Verifies the fix12a abort/fail routing slice on the owner integration base
(agent-20/fix12 @ c73d1677) against the original shipping Kismet callbacks and
the decoded event_scripts data:

  * Every `ctx.run_script(...)` call site that passes callbacks in
    src/gameplay/main_game_session.cpp is parsed and its OnCompleted /
    OnAborted / OnFailed arguments are listed.
  * BustBoth and BustBartender must pass a DISTINCT `on_script_aborted`
    callback (never the completion continuation). The abort lambda must only
    record `script_abort_handler` (no decoded commands, coin award, UI,
    Turn.End, restart or transition). This matches the original Kismet no-op
    callbacks (probe sha256 8754a7e9012fe6b40cf592df92e971afd7b9c71e38cdd2e40416954d4e58935c):
      - GA_MainGameState_BustBoth OnAborted @532 -> @551 jump @10 and
        OnFailed @508 -> @527 jump @10: store Instance + K2_EndAbility @10.
      - GA_MainGameState_BustBartender OnAborted @4259 -> @4278 and
        OnFailed @4239 -> @4258: store Instance + EX_PopExecutionFlow.
  * Integrated fix12a owner tree (agent-25/fix12a @ 6ed3fe0f: a6 + a56 +
    a28 + a34): both states use the 7-argument
    `ctx.run_script(script, true, on_script_completed, ScriptRunArgs{},
    on_script_aborted, {}, execute_script_body)` form: decoded result-script
    commands execute in `execute_script_body` before `script_completed`
    (a34 ordering / a46 finding C), the `on_script_completed` continuation
    does the post-script Turn.End/T26 or T27 transition, and `on_script_aborted`
    stays the Kismet no-op. `on_failed` (arg 5) is `{}` so a missing/faulted
    script reaches OnAborted (the original BustBoth/BustBartender OnFailed
    bodies are also no-op stubs); the abort lambda never calls the body.
  * "No recorded-only no-ops": the script body/completion handlers of these
    result scripts must perform real state mutations through real services
    (progress coin, presentation out_coin_ui/hide/show, state transition),
    not just append trace rows; every other result-script callback call site
    (BustPlayer CS_EVENT_020_00 / CS_Battle_Lose, GameOver
    CS_Battle_GameOver, MapEntry plan.script) must match its documented
    Kismet callback contract (real handler vs explicit Kismet no-op).
  * Decoded `analysis/gameplay/event_scripts_decoded.json` execution orders
    for CS_Battle_Draw / CS_Battle_Win / CS_EVENT_010_00 carry the expected
    top-level commands used by scoring::plan_battle_coin_flow (CS_EVENT_010_00
    executes HideCoinUI twice, at export order 20 and 41, with
    HideOverkillBonus at 21 BETWEEN them; the plan field
    hide_coin_ui_after_overkill_count=1 and apply_battle_result_script_commands
    split the two emissions around HideOverkillBonus).

Usage:
  python tools/gameplay/fix12a_agent28_abort_callback_audit.py [--json OUT]
Exit code 0 when every check passes.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src/gameplay/main_game_session.cpp"
SCORING_SRC = REPO / "src/gameplay/scoring.cpp"
SCORING_H = REPO / "src/gameplay/scoring.h"
DECODED = REPO / "analysis/gameplay/event_scripts_decoded.json"

# script -> list of (name prefix, expected occurrence count, expected indices)
EXPECTED_EXEC_ORDER = {
    "CS_Battle_Draw": [
        ("BP_ChobiCommand_AddCoinBattleWin_C_", 1, [26]),
        ("BP_ChobiCommand_HideCoinUI_C_", 1, [30]),
        ("BCS_ChobiCommand_RestartMainGame_", 1, [45]),
    ],
    "CS_Battle_Win": [
        ("BP_ChobiCommand_AddCoinBattleWin_C_", 1, [26]),
        ("BP_ChobiCommand_HideCoinUI_C_", 1, [53]),
        ("BCS_ChobiCommand_HideOverkillBonus_", 1, [54]),
        ("BCS_ChobiCommand_ShowLevelUp_", 1, [60]),
        # StartSearchMode appears in the main branch (66) and two labelled
        # reward-item branches (79, 92); all are win=true search starts.
        ("BCS_ChobiCommand_StartSearchMode_", 3, [66, 79, 92]),
    ],
    "CS_EVENT_010_00": [
        ("BP_ChobiCommand_AddCoinBattleWin_C_", 1, [8]),
        ("BP_ChobiCommand_HideCoinUI_C_", 2, [20, 41]),
        ("BCS_ChobiCommand_HideOverkillBonus_", 1, [21]),
        ("BCS_ChobiCommand_ShowLevelUp_", 1, [44]),
        ("BCS_ChobiCommand_StartSearchMode_", 1, [46]),
    ],
}

FORBIDDEN_ABORT_TOKENS = [
    "apply_battle_result_script_commands",
    "award_victory_coin",
    "add_coin",
    "replace_with",
    "broadcast",
    "out_coin_ui",
    "show_widget",
    "hide_widget",
    "restart_main_game",
    "start_game_phase",
    "on_script_finished",
    "on_script_completed",
    "execute_script_body",
]


def strip_comments(text: str) -> str:
    out = []
    in_str = None
    esc = False
    i = 0
    while i < len(text):
        ch = text[i]
        if in_str:
            out.append(ch)
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == in_str:
                in_str = None
            i += 1
            continue
        if ch in ('"', "'"):
            in_str = ch
            out.append(ch)
            i += 1
            continue
        if text.startswith("//", i):
            j = text.find("\n", i)
            if j < 0:
                break
            out.append(" " * (j - i))
            i = j
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = len(text) if j < 0 else j + 2
            out.extend(" " if c != "\n" else "\n" for c in text[i:j])
            i = j
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def split_top_level(argstr: str) -> list[str]:
    args: list[str] = []
    depth = 0
    in_str = None
    esc = False
    start = 0
    for i, ch in enumerate(argstr):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == in_str:
                in_str = None
            continue
        if ch in ('"', "'"):
            in_str = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "," and depth == 0:
            args.append(" ".join(argstr[start:i].split()))
            start = i + 1
    tail = " ".join(argstr[start:].split())
    if tail:
        args.append(tail)
    return args


def parse_ctx_run_script_calls(text: str) -> list[dict]:
    clean = strip_comments(text)
    calls: list[dict] = []
    for m in re.finditer(r"\bctx\.run_script\s*\(", clean):
        open_idx = clean.find("(", m.start())
        depth = 0
        in_str = None
        esc = False
        end = -1
        for i in range(open_idx, len(clean)):
            ch = clean[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == in_str:
                    in_str = None
                continue
            if ch in ('"', "'"):
                in_str = ch
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    end = i
                    break
        if end < 0:
            continue
        line_no = clean.count("\n", 0, m.start()) + 1
        calls.append({
            "line": line_no,
            "args": split_top_level(clean[open_idx + 1:end]),
            "raw": " ".join(clean[open_idx + 1:end].split()),
        })
    return calls


def enclosing_class(lines: list[str], line_no: int) -> str:
    for idx in range(line_no - 1, -1, -1):
        m = re.match(r"class\s+(\w+)\s*(?:final\s*)?:\s*public\s+SessionStateBase", lines[idx])
        if m:
            return m.group(1)
    return "?"


def find_lambda_body(text: str, name: str, before_off: int) -> tuple[int, str]:
    """Return (offset, body-with-braces) of the nearest `auto <name> = [...]`
    lambda defined before `before_off` (searching from the end)."""
    clean = strip_comments(text)
    candidates = [m.start() for m in re.finditer(rf"\bauto\s+{re.escape(name)}\s*=\s*\[", clean)
                  if m.start() < before_off]
    if not candidates:
        return -1, ""
    start = candidates[-1]
    lb = clean.find("[", start)
    p = lb
    while p < len(clean) and clean[p] != "{":
        if clean[p] == "(":
            d = 0
            while p < len(clean):
                if clean[p] == "(":
                    d += 1
                elif clean[p] == ")":
                    d -= 1
                    if d == 0:
                        break
                p += 1
        p += 1
    if p >= len(clean):
        return -1, ""
    body_open = p
    depth = 0
    in_str = None
    esc = False
    for i in range(body_open, len(clean)):
        ch = clean[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == in_str:
                in_str = None
            continue
        if ch in ('"', "'"):
            in_str = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return start, clean[body_open:i + 1]
    return -1, ""


def find_function_body(clean: str, signature_re: str) -> str:
    m = re.search(signature_re, clean)
    if not m:
        return ""
    brace = clean.find("{", m.end())
    if brace < 0:
        return ""
    depth = 0
    in_str = None
    esc = False
    for i in range(brace, len(clean)):
        ch = clean[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == in_str:
                in_str = None
            continue
        if ch in ('"', "'"):
            in_str = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return clean[brace:i + 1]
    return ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", help="write JSON report path")
    args = ap.parse_args()

    text = SRC.read_text(encoding="utf-8")
    clean = strip_comments(text)
    lines = text.splitlines()
    calls = parse_ctx_run_script_calls(text)
    checks: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append((name, ok, detail))

    def offset_of_line(line_no: int) -> int:
        return sum(len(l) + 1 for l in lines[:line_no - 1])

    callable_rows = []
    for c in calls:
        cls = enclosing_class(lines, c["line"])
        c["class"] = cls
        if len(c["args"]) >= 3:
            row = {
                "line": c["line"],
                "class": cls,
                "n_args": len(c["args"]),
                "script": c["args"][0],
                "complete": c["args"][2] if len(c["args"]) > 2 else "",
                "aborted": c["args"][4] if len(c["args"]) > 4 else "",
                "failed": c["args"][5] if len(c["args"]) > 5 else "",
                "executed": c["args"][6] if len(c["args"]) > 6 else "",
            }
            row["classification"] = describe_callbacks(c, row, text)
            callable_rows.append(row)

    def find_call(cls: str, script: str) -> tuple[dict | None, str]:
        rows = [c for c in calls if c["class"] == cls and len(c["args"]) > 0
                and c["args"][0].strip('"') == script]
        detail = f"{len(rows)} ctx.run_script call(s) with {script} at lines {[r['line'] for r in rows]}"
        return (rows[0] if len(rows) == 1 else None), detail

    # --- 1. BustBoth / BustBartender abort routing -------------------------
    for cls, script, expected_detail in (
        ("BustBothState", "CS_Battle_Draw", "K2_EndAbility @10"),
        ("BustBartenderState", "script_id", "PopExecutionFlow"),
    ):
        row, detail = find_call(cls, script)
        check(f"{cls}_call_found", row is not None, detail)
        if row is None:
            continue
        a = row["args"]
        check(f"{cls}_async_true", len(a) > 1 and a[1] == "true",
              f"async arg={a[1] if len(a) > 1 else ''}")
        split_form = len(a) == 7
        check(f"{cls}_split_7arg_call",
              split_form and a[2] == "on_script_completed" and
              a[3] == "ScriptRunArgs{}" and a[4] == "on_script_aborted" and
              a[5] == "{}" and a[6] == "execute_script_body",
              f"argc={len(a)} args={[shorten(x, 24) for x in a[2:]]}")
        check(f"{cls}_abort_handler_distinct",
              len(a) > 4 and a[4] == "on_script_aborted" and a[2] == "on_script_completed",
              f"complete={a[2] if len(a) > 2 else ''} aborted={a[4] if len(a) > 4 else ''}")
        # Head's 7-argument contract: (script, async, on_complete, args,
        # on_aborted, on_failed, on_executed). fix12a integration keeps the
        # explicit empty ScriptDone{} on_failed (so failure falls back to the
        # Kismet-noop on_aborted, never to the decoded body) and passes the
        # decoded command body as the trailing on_executed lambda (adapts
        # agent-34 e604718c: commands run inside the script before
        # script_completed and are skipped on abort/failure).
        check(f"{cls}_no_on_failed_fallback_to_abort",
              len(a) == 7 and a[5] == "ScriptDone{}" and a[6] == "execute_script_body",
              f"argc={len(a)} failed={a[5] if len(a) > 5 else ''} "
              f"executed={a[6] if len(a) > 6 else ''} "
              "(explicit empty OnFailed -> runner falls back to on_aborted)")
        call_off = offset_of_line(row["line"])
        pos, abort_body = find_lambda_body(text, "on_script_aborted", call_off)
        check(f"{cls}_abort_lambda_present", pos >= 0, f"offset={pos}")
        if abort_body:
            hits = [f for f in FORBIDDEN_ABORT_TOKENS if f in abort_body]
            check(f"{cls}_abort_lambda_no_continuation", not hits, f"forbidden hits={hits}")
            records = re.findall(r"\.record\s*\(\s*\"([^\"]+)\"", abort_body)
            check(f"{cls}_abort_lambda_only_records_handler",
                  records == ["script_abort_handler"],
                  f"record() calls in abort lambda={records}")
            check(f"{cls}_abort_lambda_evidence_detail", expected_detail in abort_body,
                  f"detail mentions {expected_detail!r}")
        # The decoded-command body (on_executed, runs on success before
        # script_completed) and the OnCompleted continuation must be real work,
        # not recorded-only no-ops, and distinct from the abort handler.
        bpos, body_body = find_lambda_body(text, "execute_script_body", call_off)
        check(f"{cls}_completion_lambda_present", bpos >= 0, f"body_offset={bpos}")
        if body_body:
            missing = [r for r in ["apply_battle_result_script_commands"]
                       if r not in body_body]
            if cls == "BustBothState":
                missing += [r for r in ["restart_main_game", "start_game_phase"]
                            if r not in body_body]
            check(f"{cls}_completion_lambda_real_work", not missing,
                  f"body required tokens missing={missing}")
            check(f"{cls}_completion_lambda_not_same_as_abort",
                  body_body != abort_body, "decoded body and abort bodies differ")
        cpos, comp_body = find_lambda_body(text, "on_script_completed", call_off)
        if comp_body:
            cont_required = ["replace_with"]
            if cls == "BustBothState":
                cont_required += ["StateIndex::Start", "T27"]
            else:
                cont_required += ["broadcast", "kTurnEnd"]
            cont_missing = [r for r in cont_required if r not in comp_body]
            check(f"{cls}_completion_continuation_real_work", not cont_missing,
                  f"continuation ({'offset=%d' % cpos}) tokens missing={cont_missing}")
            check(f"{cls}_completion_continuation_not_abort",
                  comp_body != abort_body and comp_body != body_body,
                  "continuation distinct from decoded body and abort")
        else:
            check(f"{cls}_completion_continuation_real_work", False,
                  "on_script_completed lambda not found")
            check(f"{cls}_completion_continuation_not_abort", False,
                  "on_script_completed lambda not found")

    # --- 2. run_script ordering + failure fallback semantics ---------------
    check("run_script_has_on_failed_arg",
          re.search(r"ScriptDone on_aborted,\s*\n\s*ScriptDone on_failed", text) is not None,
          "SessionContext::run_script signature carries on_failed")
    check("run_script_has_on_executed_arg",
          re.search(r"ScriptDone on_failed, ScriptDone on_executed", text) is not None,
          "SessionContext::run_script signature carries trailing on_executed body hook")
    check("run_script_fail_only_when_callback_supplied",
          re.search(r"ScriptDone fail;\s*\n\s*if \(on_failed\)", text) is not None,
          "empty on_failed leaves runner fallback to on_aborted/on_complete")
    run_body = find_function_body(clean, r"void SessionContext::run_script\s*\(")
    if run_body:
        b_pos = run_body.find("if (body) {")
        b_call = run_body.find("body();", b_pos) if b_pos >= 0 else -1
        comp_rec = run_body.find('record("script_completed"')
        check("run_script_body_before_script_completed",
              0 <= b_call < comp_rec,
              f"body() offset={b_call} script_completed offset={comp_rec}")
        # The abort lambda must not invoke the decoded-command body.
        ab_m = re.search(r"auto abort = \[[^\]]*\]\(\)\s*\{", run_body)
        ab_text = ""
        if ab_m:
            depth = 0
            for i in range(ab_m.end() - 1, len(run_body)):
                if run_body[i] == "{":
                    depth += 1
                elif run_body[i] == "}":
                    depth -= 1
                    if depth == 0:
                        ab_text = run_body[ab_m.end() - 1:i + 1]
                        break
        abort_forbidden = [t for t in ("body()", "on_executed", "execute_script_body",
                                       "apply_battle_result_script_commands",
                                       "finish(") if t in ab_text]
        check("run_script_abort_lambda_skips_body",
              bool(ab_text) and not abort_forbidden and 'record("script_aborted"' in ab_text,
              f"abort lambda forbidden hits={abort_forbidden}")
    else:
        check("run_script_body_before_script_completed", False, "run_script body not found")
        check("run_script_abort_lambda_skips_body", False, "run_script body not found")

    # --- 2b. decoded HideCoinUI/HideOverkillBonus interleaving --------------
    apply_body = find_function_body(clean, r"void apply_battle_result_script_commands\s*\(")
    check("apply_has_hide_coin_ui_emit_helper",
          bool(apply_body) and "emit_hide_coin_ui" in apply_body and
          apply_body.count("emit_hide_coin_ui()") >= 2,
          "apply_battle_result_script_commands splits HideCoinUI around HideOverkillBonus")
    if apply_body:
        order_ok = False
        if "emit_hide_coin_ui" in apply_body:
            m_first = re.search(r"for \(int i = 0; i < hide_coin_ui_before; \+\+i\)\s*\{\s*emit_hide_coin_ui\(\);", apply_body)
            m_hide_ok = apply_body.find('record("script_command", state, tick, "HideOverkillBonus")')
            m_after = re.search(r"for \(int i = 0; i < hide_coin_ui_after; \+\+i\)\s*\{\s*emit_hide_coin_ui\(\);", apply_body)
            m_level = apply_body.find("if (plan.runs_show_level_up)")
            order_ok = bool(m_first and m_after) and \
                m_first.start() < m_hide_ok < m_after.start() < m_level
        check("apply_hide_coin_ui_split_around_hide_overkill",
              order_ok,
              "HideCoinUI(before) -> HideOverkillBonus -> HideCoinUI(after) -> ShowLevelUp")
    scoring_text = SCORING_SRC.read_text(encoding="utf-8")
    scoring_h_text = SCORING_H.read_text(encoding="utf-8")
    check("plan_declares_hide_coin_ui_after_overkill_count",
          "hide_coin_ui_after_overkill_count" in scoring_h_text,
          "BattleCoinFlowPlan.hide_coin_ui_after_overkill_count")
    ev010_pos = scoring_text.find("CS_EVENT_010_00")
    ev_pos = scoring_text.find("out.hide_coin_ui_after_overkill_count = 1;")
    check("plan_event010_hide_coin_ui_after_overkill_is_1",
          ev_pos >= 0 and 0 <= ev010_pos < ev_pos,
          f"CS_EVENT_010_00 offset={ev010_pos} assign offset={ev_pos}")
    check("plan_hide_coin_ui_after_overkill_default_zero",
          re.search(r"int hide_coin_ui_after_overkill_count = 0;", scoring_h_text) is not None,
          "default 0 (Win/Draw/search key scripts keep all HideCoinUI before)")

    # --- 3. Decoded commands route through real services -------------------
    service_tokens = [
        "award_victory_coin(ctx",
        "presentation->out_coin_ui(\"WB_MainGame\")",
        "presentation->hide_widget(\"WB_OverkillBonus\")",
        "presentation->show_widget(\"WB_OverkillBonus\")",
        "presentation->show_widget(\"WB_LevelUpOk\")",
        "search_mode->start(",
    ]
    check("decoded_commands_use_real_services",
          bool(apply_body) and all(t in apply_body for t in service_tokens),
          f"missing={[t for t in service_tokens if t not in apply_body]}")
    check("hide_coin_ui_uses_out_coin_ui_not_hide_widget",
          "out_coin_ui(\"WB_MainGame\")" in apply_body and
          "hide_widget(\"WB_MainGame\")" not in apply_body,
          "HideCoinUI -> presentation->out_coin_ui(WB_MainGame)")

    # --- 4. Other result-script callback sites match Kismet ---------------
    # BustPlayer LP==0: CS_EVENT_020_00: OnCompleted @305 / OnAborted @61 ->
    # GameOver (T23); OnFailed @41 no-op.
    r, detail = find_call("BustPlayerState", "CS_EVENT_020_00")
    check("bust_player_event020_call_found", r is not None, detail)
    if r is not None:
        a = r["args"]
        ok = (len(a) == 6 and a[1] == "true" and a[2] == "on_script_finished" and
              a[4] == "on_script_finished" and a[5] == "[]() {}")
        check("bust_player_event020_callbacks", ok,
              f"complete={a[2]} aborted={a[4]} failed={a[5]} (Kismet @305/@61 -> T23, @41 no-op)")
        pos, body = find_lambda_body(text, "on_script_finished", offset_of_line(r["line"]))
        tokens = ["replace_with", "StateIndex::GameOver", "\"T23\"", "\"end_ability\""]
        check("bust_player_event020_completion_real_work",
              pos >= 0 and all(t in body for t in tokens),
              f"missing={[t for t in tokens if t not in body]}")

    # BustPlayer LP!=0: CS_Battle_Lose: OnCompleted @403 / OnFailed @349 ->
    # K2_EndAbility @368; OnAborted @383 no-op.
    r, detail = find_call("BustPlayerState", "CS_Battle_Lose")
    check("bust_player_lose_call_found", r is not None, detail)
    if r is not None:
        a = r["args"]
        ok = (len(a) == 6 and a[1] == "true" and a[2] == "on_lose_end" and
              a[4] == "[]() {}" and a[5] == "on_lose_end")
        check("bust_player_lose_callbacks", ok,
              f"complete={a[2]} aborted={a[4]} failed={a[5]} (Kismet @403/@349 -> EndAbility@368, @383 no-op)")
        pos, body = find_lambda_body(text, "on_lose_end", offset_of_line(r["line"]))
        tokens = ["\"end_ability\"", "K2_EndAbility@368"]
        check("bust_player_lose_end_ability_handler",
              pos >= 0 and all(t in body for t in tokens),
              f"missing={[t for t in tokens if t not in body]}")

    # GameOver: CS_Battle_GameOver: OnCompleted @256/279, OnAborted @320/343,
    # OnFailed @384/407 all enter the shared completion block @508.
    r, detail = find_call("GameOverState", "CS_Battle_GameOver")
    check("gameover_call_found", r is not None, detail)
    if r is not None:
        a = r["args"]
        ok = (len(a) == 5 and a[1] == "true" and a[2] == "on_done" and
              a[4] == "on_done")
        check("gameover_callbacks_shared_completion", ok,
              f"complete={a[2]} aborted={a[4]} (Kismet all callbacks -> @508)")
        pos, body = find_lambda_body(text, "on_done", offset_of_line(r["line"]))
        check("gameover_completion_real_work",
              pos >= 0 and "run_completion(" in body,
              "on_done invokes run_completion(@508)")

    # MapEntry: CS_EVENT_000_00 OnCompleted clears bStartNewGame.
    rows = [c for c in calls if c["class"] == "MapEntryState" and len(c["args"]) == 3
            and c["args"][0] == "plan.script"]
    check("map_entry_plan_script_call_found", len(rows) == 1,
          f"calls={len(rows)} at lines {[r['line'] for r in rows]}")
    if len(rows) == 1:
        body = rows[0]["args"][2]
        check("map_entry_completion_real_work",
              "set_b_start_new_game(false)" in body,
              "OnCompleted CS_EVENT_000_00 bStartNewGame=false")

    # Every callback-bearing call site must be classified (no anonymous
    # unclassified callback that could hide a recorded-only no-op).
    unclassified = [r for r in callable_rows if r["classification"].startswith("UNCLASSIFIED")]
    check("all_result_script_callbacks_classified", not unclassified,
          f"unclassified={[(r['line'], r['class'], r['script']) for r in unclassified]}")

    # --- 5. Decoded script export orders -----------------------------------
    decoded = json.loads(DECODED.read_text(encoding="utf-8"))
    assets = {a["asset_path"].split("/")[-1].split(".")[0]: a for a in decoded["assets"]}
    decoded_rows = []
    for script, expected in EXPECTED_EXEC_ORDER.items():
        a = assets.get(script)
        order = a.get("execution_order_names") if a else []
        rows_ok = True
        detail_rows = []
        for prefix, count, exp_idx in expected:
            found = [i for i, n in enumerate(order or []) if n.startswith(prefix)]
            ok = len(found) == count and found == exp_idx
            rows_ok = rows_ok and ok
            detail_rows.append({"prefix": prefix, "expected_count": count,
                                "expected_indices": exp_idx, "actual_indices": found})
        check(f"decoded_{script}_commands_match_plan", rows_ok, f"rows={detail_rows}")
        decoded_rows.append({"script": script, "rows": detail_rows,
                             "export_count": len(order or [])})
    # HideCoinUI @20 -> HideOverkillBonus @21 -> HideCoinUI @41 for
    # CS_EVENT_010_00; HideCoinUI @53 -> HideOverkillBonus @54 for Win.
    a010 = assets.get("CS_EVENT_010_00")
    o010 = (a010 or {}).get("execution_order_names") or []
    h010 = [i for i, n in enumerate(o010) if n.startswith("BP_ChobiCommand_HideCoinUI_C_")]
    k010 = [i for i, n in enumerate(o010) if n.startswith("BCS_ChobiCommand_HideOverkillBonus_")]
    check("decoded_CS_EVENT_010_00_hide_overkill_between_coin_ui",
          h010 == [20, 41] and k010 == [21] and h010[0] < k010[0] < h010[1],
          f"HideCoinUI={h010} HideOverkillBonus={k010}")
    awin = assets.get("CS_Battle_Win")
    owin = (awin or {}).get("execution_order_names") or []
    hwin = [i for i, n in enumerate(owin) if n.startswith("BP_ChobiCommand_HideCoinUI_C_")]
    kwin = [i for i, n in enumerate(owin) if n.startswith("BCS_ChobiCommand_HideOverkillBonus_")]
    check("decoded_CS_Battle_Win_hide_coin_ui_before_hide_overkill",
          hwin == [53] and kwin == [54] and hwin[0] < kwin[0],
          f"HideCoinUI={hwin} HideOverkillBonus={kwin}")

    passed = sum(1 for _, ok, _ in checks if ok)
    print(f"fix12a agent-28 abort callback audit: {passed}/{len(checks)} checks passed")
    for name, ok, detail in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}: {detail}")
    print("ctx.run_script callback call sites:")
    for r in callable_rows:
        print(f"  line {r['line']} {r['class']}: script={r['script']} args={r['n_args']} "
              f"complete={shorten(r['complete'])} aborted={shorten(r['aborted'])} "
              f"failed={shorten(r['failed'])} executed={shorten(r['executed'])} "
              f"-> {r['classification']}")
    if args.json:
        Path(args.json).write_text(json.dumps({
            "checks": [{"name": n, "ok": ok, "detail": d} for n, ok, d in checks],
            "passed": passed,
            "total": len(checks),
            "callable_run_script_sites": callable_rows,
            "decoded_scripts": decoded_rows,
        }, indent=2) + "\n", encoding="utf-8")
    return 0 if passed == len(checks) else 1


def shorten(text: str, limit: int = 46) -> str:
    one = " ".join(text.split())
    return one if len(one) <= limit else one[:limit - 3] + "..."


def describe_callbacks(call: dict, row: dict, text: str) -> str:
    """Classify a callback-bearing call site against its documented Kismet
    contract so a recorded-only no-op cannot pass as a real handler."""
    a = call["args"]
    cls = row["class"]
    script = a[0].strip('"')
    if cls == "BustBothState" and script == "CS_Battle_Draw":
        return ("abort=Kismet-noop-stub(store Instance + K2_EndAbility @10); "
                "body=decoded commands+restart(before script_completed); complete=T27 transition")
    if cls == "BustBartenderState" and script == "script_id":
        return ("abort=Kismet-noop-stub(store Instance + PopExecutionFlow); "
                "body=decoded commands(before script_completed); complete=coin UI+Turn.End+T26")
    if cls == "BustPlayerState" and script == "CS_EVENT_020_00":
        return "abort/complete=GameOver T23; failed=Kismet no-op @41"
    if cls == "BustPlayerState" and script == "CS_Battle_Lose":
        return "abort=Kismet no-op @383; complete/failed=EndAbility @368"
    if cls == "GameOverState" and script == "CS_Battle_GameOver":
        return "abort/complete=shared @508 completion block"
    if cls == "MapEntryState" and script == "plan.script":
        return "complete=clear bStartNewGame (real progress mutation)"
    return "UNCLASSIFIED"


if __name__ == "__main__":
    sys.exit(main())
