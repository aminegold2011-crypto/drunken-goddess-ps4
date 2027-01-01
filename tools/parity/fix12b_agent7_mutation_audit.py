#!/usr/bin/env python3
"""fix12b helper agent-7: mutation audit of F3/F4/F5 regression tests.

Applies one source mutation at a time to the fix12b head worktree
(origin/agent-13/fix12b, corrected head 1ea063f7; src/ identical to 40c8da8b),
rebuilds only the test target that links the mutated translation unit, runs
the test executable, and records killed/survived. Restores the file after
every mutant.

HEAD PREREQUISITE (history): commit 40c8da8b does not compile as pushed because
tests/gameplay/test_story_script_runner.cpp duplicates DG_TEST
fix12_f5_gameover_missing_script_runs_on_failed_shared_completion (lines
559-602 == 604-647, identical block sha256 ae18d480...). The audit was
run on a tree with only that 45-line duplicate block removed (patch:
reports/evidence/fix12b/agent-7/exact_head_duplicate_test_block.patch); no
src/ file of the head is modified.

Correction: owner commit 1ea063f7 removed that duplicate block, so the audit
result applies unchanged to the corrected head (src/ files identical; only
tests/gameplay/test_story_script_runner.cpp and reports/tasks/fix12b.md differ).

Usage (defaults resolve <workspace>/work/{wt_a7_head,build_a7_exact}, where
<workspace> is the parent of this repo clone when it contains a work/ dir):
  python -X utf8 tools/parity/fix12b_agent7_mutation_audit.py --dry-run
  python -X utf8 tools/parity/fix12b_agent7_mutation_audit.py \\
      --worktree C:/dgps4-a7/work/wt_a7_head --build-dir C:/dgps4-a7/work/build_a7_exact \\
      --out C:/dgps4-a7/work/a7_fix12b/mutation_audit_result.json
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ROOT = REPO.parent if (REPO.parent / "work").is_dir() else REPO
SRC = ROOT / "work" / "wt_a7_head"
BUILD = ROOT / "work" / "build_a7_exact"
SESSION = "src/gameplay/main_game_session.cpp"
SCORING = "src/gameplay/scoring.cpp"

M = []


def mut(mid, file, old, new, target, exe, note):
    M.append({"id": mid, "file": file, "old": old, "new": new,
              "target": target, "exe": exe, "note": note})


SESSION_T = "dg_gameplay_session_tests"
SESSION_EXE = "dg_gameplay_session_tests.exe"
SCORING_T = "dg_scoring_tests"
SCORING_EXE = "dg_scoring_tests.exe"

# ---------------- F3/F4 BustPlayerState ----------------
mut("F3_onfailed_8de_routes_gameover", SESSION,
    '            ctx.run_script("CS_EVENT_020_00", true, on_script_finished, ScriptRunArgs{},\n'
    '                           on_script_finished, []() {});',
    '            ctx.run_script("CS_EVENT_020_00", true, on_script_finished, ScriptRunArgs{},\n'
    '                           []() {}, on_script_finished);',
    SESSION_T, SESSION_EXE, "OnFailed_8DE must be no-op; mutant routes failure to GameOver T23")
# OnAborted_8DE -> T23: turn the 5th arg (on_aborted) into a no-op while
# keeping on_completed -> on_script_finished.
mut("F3_onaborted_8de_noop", SESSION,
    '                           on_script_finished, []() {});\n            return;',
    '                           []() {}, []() {});\n            return;',
    SESSION_T, SESSION_EXE, "OnAborted_8DE must also grant GameOver_C (T23); mutant makes abort no-op")
mut("F3_lp0_sync_transition", SESSION,
    '            ctx.run_script("CS_EVENT_020_00", true, on_script_finished, ScriptRunArgs{},\n'
    '                           on_script_finished, []() {});\n'
    '            return;',
    '            on_script_finished();\n'
    '            return;',
    SESSION_T, SESSION_EXE, "LP==0 must go through async RunScriptAsync(CS_EVENT_020_00), not sync GameOver")
mut("F3_lose_args_dropped", SESSION,
    '        lose_args.ints.emplace("RemainLife", lp);',
    '        (void)lp;',
    SESSION_T, SESSION_EXE, "CS_Battle_Lose args must carry RemainLife=GetLP()")
mut("F3_lose_args_wrong_value", SESSION,
    '        lose_args.ints.emplace("RemainLife", lp);',
    '        lose_args.ints.emplace("RemainLife", lp + 1);',
    SESSION_T, SESSION_EXE, "RemainLife must equal GetLP() exactly")
mut("F3_lose_args_wrong_key", SESSION,
    '        lose_args.ints.emplace("RemainLife", lp);',
    '        lose_args.ints.emplace("Life", lp);',
    SESSION_T, SESSION_EXE, "CS_Battle_Lose arg key must be RemainLife")
mut("F4_oncompleted_6f6c_noop", SESSION,
    '        ctx.run_script("CS_Battle_Lose", true, on_lose_end, lose_args,',
    '        ctx.run_script("CS_Battle_Lose", true, []() {}, lose_args,',
    SESSION_T, SESSION_EXE, "OnCompleted_6F6C @403 -> K2_EndAbility@368 must run on completion")
mut("F4_onfailed_6f6c_noop", SESSION,
    '                       on_lose_end);  // OnFailed_6F6C @349 -> @368',
    '                       []() {});  // mutant',
    SESSION_T, SESSION_EXE, "OnFailed_6F6C @349 -> K2_EndAbility@368 must run on failure")
mut("F4_onaborted_6f6c_ends", SESSION,
    '                       []() {},       // OnAborted_6F6C @383 no-op',
    '                       on_lose_end,   // mutant',
    SESSION_T, SESSION_EXE, "OnAborted_6F6C @383 must be a no-op (no K2_EndAbility@368)")
mut("F3_coin_delay_same_tick", SESSION,
    '        finish_elapsed_ = sm.elapsed() + 2.0;',
    '        finish_elapsed_ = sm.elapsed() + 0.0;',
    SESSION_T, SESSION_EXE, "WaitDelay(2.0) @3466 must hold OnFinish for 2.0s")
mut("F3_coin_no_widget", SESSION,
    '        if (ctx.presentation) {\n'
    '            ctx.presentation->show_widget("WB_CoinFlip");\n'
    '        }',
    '        // mutant: no WB_CoinFlip show',
    SESSION_T, SESSION_EXE, "Start CoinFlip must show WB_CoinFlip widget")
mut("F3_coin_invert_result", SESSION,
    '        if (!coin_result_) {\n'
    '            bust(sm);\n'
    '            return;\n'
    '        }',
    '        if (coin_result_) {\n'
    '            bust(sm);\n'
    '            return;\n'
    '        }',
    SESSION_T, SESSION_EXE, "OnFinish JumpIfNot CoinFlip Result true -> T25, false -> Bust")
mut("F3_t25_wrong_target", SESSION,
    '        replace_with(sm, ctx_, StateIndex::BustPlayer, StateIndex::ChoiseSkillItem, "T25",\n'
    '                     "ChoiseSkillItem_C@3070 after Turn.End");',
    '        replace_with(sm, ctx_, StateIndex::BustPlayer, StateIndex::DrawCard, "T25",\n'
    '                     "ChoiseSkillItem_C@3070 after Turn.End");',
    SESSION_T, SESSION_EXE, "T25 true coin -> ChoiseSkillItem after Turn.End")
mut("F3_bust_doonce_removed", SESSION,
    '            if (bust_done_) {',
    '            if (false) {',
    SESSION_T, SESSION_EXE, "Bust DoOnce @567..@837 must block a second GameOver grant")
mut("F3_t24_search_mode_flags", SESSION,
    '            ctx.search_mode->start(false, false);',
    '            ctx.search_mode->start(true, true);',
    SESSION_T, SESSION_EXE, "SearchModeService::start(false,false) @3867")
mut("F3_bust_rereads_lp", SESSION,
    '        const int lp = ctx.progress->get_lp();\n'
    '        const bool lp_exhausted = lp == 0;\n'
    '        ctx.record("lp_check", name(), sm.tick_index(),\n'
    '                   "Bust@3734 GetLP=" + std::to_string(lp) +',
    '        const int lp = ctx.progress->get_lp() + 1;\n'
    '        const bool lp_exhausted = lp == 0;\n'
    '        ctx.record("lp_check", name(), sm.tick_index(),\n'
    '                   "Bust@3734 GetLP=" + std::to_string(lp) +',
    SESSION_T, SESSION_EXE, "Bust@3734 must re-read GetLP for T23/T24 routing")

# ---------------- F5 GameOverState ----------------
mut("G_onfailed_noop", SESSION,
    '        ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, on_done,\n'
    '                       on_done);',
    '        ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, on_done,\n'
    '                       []() {});',
    SESSION_T, SESSION_EXE, "OnFailed @384 -> @489 -> @508 must run shared completion")
mut("G_onaborted_noop", SESSION,
    '        ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, on_done,\n'
    '                       on_done);',
    '        ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, []() {},\n'
    '                       on_done);',
    SESSION_T, SESSION_EXE, "OnAborted @320 -> @343 -> @508 must run shared completion")
mut("G_oneshot_removed", SESSION,
    '            if (flow->script_flow_done) {\n'
    '                return;\n'
    '            }',
    '            if (false) {\n'
    '                return;\n'
    '            }',
    SESSION_T, SESSION_EXE, "shared completion must be one-shot across callbacks")
mut("G_script_gate_removed", SESSION,
    '        if (!flow || !flow->script_flow_done) {',
    '        if (!flow) {',
    SESSION_T, SESSION_EXE, "WB_GameOver inputs cannot fire before CS_Battle_GameOver completes")
mut("G_skip_available_guard_removed", SESSION,
    '            if (!flow->skip_available || flow->finished) {',
    '            if (flow->finished) {',
    SESSION_T, SESSION_EXE, "SkipGrowth must be rejected while skip_available=false")
mut("G_skip_finished_guard_only", SESSION,
    '            if (!flow->skip_available || flow->finished) {',
    '            if (!flow->skip_available) {',
    SESSION_T, SESSION_EXE, "second SkipGrowth after finish must be ignored")
mut("G_choice_shown_gate_removed", SESSION,
    '        if (!flow->choice_shown) {',
    '        if (false) {',
    SESSION_T, SESSION_EXE, "Retry/Title only after WB_Choise exists (ShowChoiseUI)")
mut("G_skip_no_snap", SESSION,
    '            finish_growth(ctx, sm, flow, true);\n'
    '            return EventResult::Consumed;',
    '            finish_growth(ctx, sm, flow, false);\n'
    '            return EventResult::Consumed;',
    SESSION_T, SESSION_EXE, "SkipGrowth must call Gauge.SkipToEnd (via_skip=true)")
mut("G_pause_anchor_removed", SESSION,
    '            flow->started_tick = sm.tick_index();\n'
    '            flow->paused_after_start = true;',
    '            flow->paused_after_start = true;',
    SESSION_T, SESSION_EXE, "a21 fix: pause window anchored at completion tick, not entry")
mut("G_pause_cond_lt", SESSION,
    '        if (sm.tick_index() <= flow->started_tick) {',
    '        if (sm.tick_index() < flow->started_tick) {',
    SESSION_T, SESSION_EXE, "pause seam holds update at completion tick")
mut("G_pause_never_finishes", SESSION,
    '        flow->paused_after_start = false;\n'
    '        ctx_->current_tick = sm.tick_index();\n'
    '        finish_growth(*ctx_, sm, flow, false);',
    '        flow->paused_after_start = false;\n'
    '        ctx_->current_tick = sm.tick_index();\n'
    '        // mutant: no finish',
    SESSION_T, SESSION_EXE, "OnFinishUpdate must run on first update tick after pause")
mut("G_skip_available_not_set", SESSION,
    '        flow->skip_available = true;',
    '        flow->skip_available = false;',
    SESSION_T, SESSION_EXE, "ResetSkip @1082 SetSkipAvailable(true) @1114")
mut("G_statusup_initial_old_zero", SESSION,
    '                scoring::evaluate_status_up_update(row.value, row.value);',
    '                scoring::evaluate_status_up_update(0, row.value);',
    SESSION_T, SESSION_EXE, "a44 fix: initial GetLevelParams rows old==new")
mut("G_challenge_branch_off", SESSION,
    '        if (ctx.challenge_choice_only) {\n'
    '            // Construct @2371 JumpIfNot bChallengeChoiceOnly: true falls',
    '        if (false) {\n'
    '            // Construct @2371 JumpIfNot bChallengeChoiceOnly: true falls',
    SESSION_T, SESSION_EXE, "challenge_choice_only branch bypasses Init/Gauge/AddBattleXP")
mut("G_add_battle_xp_skipped", SESSION,
    '            const int new_total = ctx.progress->add_battle_xp(growth.battle_xp.xp_granted);',
    '            const int new_total = ctx.progress->total_xp();',
    SESSION_T, SESSION_EXE, "@760 AddBattleXP(GetRunAlcoholConsumed())")
mut("G_async_save_skipped", SESSION,
    '        ctx.progress->async_save_data();\n'
    '        ctx.record("async_save_data", "GameOver", sm.tick_index(), "K[32] AsyncSaveData");',
    '        ctx.record("async_save_data", "GameOver", sm.tick_index(), "K[32] AsyncSaveData");',
    SESSION_T, SESSION_EXE, "AsyncSaveData @1040 before OnFinishUpdate/choice")
mut("G_levelup_only_off", SESSION,
    '        if (ctx.growth_is_level_up_only) {',
    '        if (false) {',
    SESSION_T, SESSION_EXE, "IsLevelUpOnly true -> NotifyGrowthFinished, no WB_Choise")
mut("G_choice_shown_not_set", SESSION,
    '        emit_choice_ui(ctx, sm, growth.choice);\n'
    '        flow->choice_shown = true;',
    '        emit_choice_ui(ctx, sm, growth.choice);',
    SESSION_T, SESSION_EXE, "ShowChoiseUI enables Retry/Title")
mut("G_retry_no_reset", SESSION,
    '            ctx.progress->reset_progress_for_new_game();\n'
    '            ctx.record("reset_progress_for_new_game", name(), sm.tick_index(),',
    '            ctx.record("reset_progress_for_new_game", name(), sm.tick_index(),',
    SESSION_T, SESSION_EXE, "Retry @1252 ResetProgressForNewGame")
mut("G_title_resets_progress", SESSION,
    '            ctx.record("transition", name(), sm.tick_index(),\n'
    '                       "to=Boot G11 options=" + std::string(layout.title_option));',
    '            ctx.progress->reset_progress_for_new_game();\n'
    '            ctx.record("transition", name(), sm.tick_index(),\n'
    '                       "to=Boot G11 options=" + std::string(layout.title_option));',
    SESSION_T, SESSION_EXE, "Title @1594 must NOT reset progress/save")
mut("G_start_new_game_inverted", SESSION,
    '            const bool start_new_game = !ctx.challenge_choice_only;',
    '            const bool start_new_game = ctx.challenge_choice_only;',
    SESSION_T, SESSION_EXE, "bStartNewGame = Not(bChallengeChoiceOnly) @1396/1425")

# ---------------- a44 F5 scoring (scoring.cpp) ----------------
mut("S_initial_old_zero", SCORING,
    '    StatusUpUpdate update = status_list.add_or_update(category, row.value, row.value);',
    '    StatusUpUpdate update = status_list.add_or_update(category, 0, row.value);',
    SCORING_T, SCORING_EXE, "a44 fix: MakeLevelParamsFromRow flag 0 emits old==new")


def run(cmd, cwd=None, timeout=900):
    t0 = time.time()
    p = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, errors="replace", timeout=timeout)
    return p.returncode, p.stdout, round(time.time() - t0, 1)


def main():
    global SRC, BUILD
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", default="")
    ap.add_argument("--worktree", default=str(SRC))
    ap.add_argument("--build-dir", default=str(BUILD))
    ap.add_argument("--out", default=str(ROOT / "work" / "a7_fix12b" / "mutation_audit_result.json"))
    args = ap.parse_args()
    SRC = Path(args.worktree).resolve()
    BUILD = Path(args.build_dir).resolve()

    files = {SESSION: (SRC / SESSION).read_text(encoding="utf-8"),
             SCORING: (SRC / SCORING).read_text(encoding="utf-8")}
    problems = []
    seen = set()
    for m in M:
        if m["id"] in seen:
            problems.append(f"duplicate id {m['id']}")
        seen.add(m["id"])
        c = files[m["file"]].count(m["old"])
        if c != 1:
            problems.append(f"{m['id']}: old occurs {c} times")
        if m["old"] == m["new"]:
            problems.append(f"{m['id']}: no-op mutation")
    if problems:
        print("DRY-RUN PROBLEMS:")
        for p in problems:
            print(" -", p)
        return 2
    print(f"mutants validated: {len(M)}")
    if args.dry_run:
        return 0

    only = set(x for x in args.only.split(",") if x)
    results = []
    for m in M:
        if only and m["id"] not in only:
            continue
        path = SRC / m["file"]
        original = files[m["file"]]
        text = original.replace(m["old"], m["new"], 1)
        assert text != original
        rec = {"id": m["id"], "note": m["note"], "file": m["file"],
               "target": m["target"], "exe": m["exe"]}
        try:
            path.write_text(text, encoding="utf-8", newline="")
            rc_b, out_b, tb = run(
                ["cmake", "--build", str(BUILD), "--target", m["target"], "-j", "6"],
                cwd=str(ROOT), timeout=600)
            rec["build_seconds"] = tb
            if rc_b != 0:
                rec["status"] = "BUILD_ERROR"
                rec["detail"] = out_b[-2000:]
                print(f"{m['id']}: BUILD_ERROR ({tb}s)")
            else:
                rc_t, out_t, tt = run([str(BUILD / "bin" / m["exe"])],
                                      cwd=str(BUILD), timeout=300)
                rec["test_seconds"] = tt
                rec["test_rc"] = rc_t
                rec["status"] = "KILLED" if rc_t != 0 else "SURVIVED"
                tail = out_t[-1500:]
                rec["output_tail"] = tail
                # extract failure lines if any
                fails = [ln for ln in out_t.splitlines()
                         if ("FAIL" in ln or "failed" in ln.lower())][:12]
                rec["fail_lines"] = fails
                print(f"{m['id']}: {rec['status']} ({tb}s build, {tt}s test, rc={rc_t})")
        finally:
            path.write_text(original, encoding="utf-8", newline="")
        results.append(rec)

    summary = {
        "total": len(results),
        "killed": sum(1 for r in results if r["status"] == "KILLED"),
        "survived": sum(1 for r in results if r["status"] == "SURVIVED"),
        "build_error": sum(1 for r in results if r["status"] == "BUILD_ERROR"),
    }
    head = subprocess.run(["git", "-C", str(SRC), "rev-parse", "HEAD"],
                          capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(SRC), "status", "--porcelain"],
                           capture_output=True, text=True).stdout.strip()
    payload = {"schema": "dgps4.fix12b_agent7.mutation_audit/1",
               "head": head,
               "worktree_dirty_files_at_start": [ln for ln in dirty.splitlines() if ln],
               "summary": summary, "results": results}
    Path(args.out).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n",
                              encoding="utf-8")
    print("SUMMARY:", json.dumps(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
