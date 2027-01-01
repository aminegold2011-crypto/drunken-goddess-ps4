# fix12d — forward-integration review on f6a226f7 + original-exe verification (helper agent-48)

## Summary

Independent fix12d helper work on branch `agent-48/help-fix12d`
(`14c94e6e` on top of `origin/agent-20/fix12` @ `f6a226f7`). I rebased the
complete fix12d stack — a50 r2 shared WB_GameOver Retry/Title navigation, a11
F7 decoded-ending clock/timeline + Ending_02 suppression, a49 r4 separate
ShowEnding/HideEnding fade state + deduplicated endings counters, a50 stale
pending-effect clear on navigation exit, owner a60's final T29 `enter_ending`
removal + rich trace-text alignment (`d5f5df9b`), and a49's tick-agnostic
bridge test/exe audit (`78cc11b1`) — onto the current `fix12` owner head
`f6a226f7` and resolved the real integration conflicts flagged by agent-35
and agent-33.

Key result: the shared `handle_wb_gameover_navigation` used by GameOverState,
Ending_01 and Ending_02 now preserves agent-6's recovered
`RetrySaveState::reset_progress_for_new_game()` (0x144e106f0) transition and
projects `+1b7/+1d4/+1b5` into the `SessionContext` mirrors (emitting
`retry_reset_state`), instead of silently skipping it on the Ending_01/02
paths. A new regression test
`fix12d_agent48_ending_retry_applies_retry_state_projection` covers
Ending_01 Retry (`ConsumedContinue` -> `From=Continue?`), Ending_02 Retry
(`RestoredLastBattle` -> blocked/empty options) and Ending_01 Title (no
reset, no retry-state mutation, `From=Menu?`). All fix12d functionality
passes; the only remaining test failures are the 8 stale r15/seed trace-pin
checks and the corresponding 6 ctest targets inherited unchanged from base
`f6a226f7`; traces and playthrough output are byte-identical to base.

Original exe (`9c657b78…`, 151,393,064 B) audits pass: a49 fade/dedup audit
22/22, `p07_validate.py --exe` OVERALL PASS (476/476 vectors, 88/88 + 14/14
exe checks), agent-6 retry-state probe PASS (100/100 bytes, 17/17 calls,
2/2 jumps, 23/23 model cases).

## Findings

1. **f6a226f7 base is red on stale pins (not a fix12d regression).**
   Base `f6a226f7` already produces full-round trace 598 entries / 153 ticks
   / `c187ff5fc44a2794` (seed 12345 `607f895985e17c6e`) and playthrough
   `records=770 body_records=768 final_tick=2795 sha256=bedc572f…`, while
   committed pins still expect 597 / `a6ce4727d645f155` / seed
   `581e1b878bc2cfbb` / records 769. My stack reproduces those exact base
   values, so the fix12d changes are trace-neutral. Pins must be refreshed
   once on the final merged tree (a20 `fix12_pin_consistency_audit.py
   --refresh`).
2. **Naive merge drops a6 retry-save projection on Ending_01/02 Retry.**
   On `f6a226f7`, the a6 `reset_progress_for_new_game` projection lived only
   in `GameOverState`'s inline handler, while a50's shared
   `handle_wb_gameover_navigation` (used by Ending_01/02 after F7 removed the
   T28 transition) had only the progress reset. Merging owner `78cc11b1`
   directly leaves Ending_01/02 Retry without `retry_reset_state` and with
   stale `GetRetryOpenLevelOptions` context. Fixed by moving the projection
   block into the single shared handler; owner `d5f5df9b`'s delegation of
   GameOverState to the same handler then covers all three states.
3. **LP expectations were stale on `f6a226f7`.** a50's F7 tests asserted
   `get_lp()==3` / trace `lp=3` from the old host `initial_lp`. With a6/a48
   recovered `ResetProgressForNewGame` (0x144d273e0 -> 0x144e106f0 ->
   ApplyLevelRow 0x144e05e50), XP 0/level 1 resolves to DT row 1 LP=0. I
   updated the Retry expectations to LP=0/max_lp=0 and `K[40] @1252 lp=0`;
   Title cases still assert LP=1 preserved.
4. **Conflict in `tests/event_runtime/test_event_router.cpp`.** Both base
   P03-C tests and a49 r4 ending tests were appended at end of file; a plain
   union lost the closing brace of the P03-C TEST_CASE. Resolved as a union
   with the closing brace restored (a49 commit includes the fix).
5. **Owner final `df3e2406` is fully folded.** The code head `d5f5df9b`
   (removal of `MainGameSession::enter_ending` + `ending_trigger` row, tests
   migrated to `enter_state`, GameOverState delegating to shared handler with
   rich `fade_out_choice` + K@ anchors) and `78cc11b1` (tick-agnostic 153-tick
   bridge test + a49 exe audit tool/evidence) are in my stack. The owner
   task report/evidence commit `df3e2406` itself is left to the owner branch.
   T28/T29 static evidence rows and the legacy UI
   `screen_manager.cpp:1853-1865 ending_kari_finished -> game_over` overlay
   model remain per owner disposition (no runtime `CS_Battle_GameOver`
   duplicate caller).

## Changes

Branch `agent-48/help-fix12d` @ `14c94e6e` (base `f6a226f7`; commits oldest
first):

- `44761267` a50 r2: shared `handle_wb_gameover_navigation` for WB_GameOver
  On Retry/On Title in Ending_01/Ending_02.
- `182d16bd` a11: F7 residuals — decoded ending effects scheduled on
  state-machine clock (Wait/WaitNext barriers, `set_bgm_volume`, HideEnding
  once at tick 127), Ending_02 suppression of inherited CS_Battle_GameOver
  decoded overlay.
- `a9c671f8` a49 r4: separate `ending_fade_seconds` /
  `ending_hide_fade_seconds` / `ending_keep_back_seconds`, deduplicated
  `new_endings_recorded()`; includes my union-conflict fix in
  `tests/event_runtime/test_event_router.cpp`.
- `278d9f4d` a50: clear `ctx.pending_script_effects` at Retry/Title level
  exits (both shared handler and GameOverState now shared) + F7/F2 polarity
  assertions.
- `8071e188` owner a60 `d5f5df9b`: remove `enter_ending` legacy hook +
  `ending_trigger` row, GameOverState delegates to shared handler with rich
  tracing.
- `2c4c10ad` a49 `78cc11b1`: tick-agnostic bridge dedup test, original-exe
  fade/AchieveEnding audit tool + evidence.
- `14c94e6e` agent-48: keep a6 `retry_state` projection in shared
  `handle_wb_gameover_navigation`; align Ending_01/02 LP=0 assertions; add
  `fix12d_agent48_ending_retry_applies_retry_state_projection` in
  `tests/gameplay/test_retry_save_state.cpp`.

Evidence: `reports/evidence/fix12d/agent-48/`
(`summary.json`, `session_tests.txt`, `ctest.txt`, `event_runtime_tests.txt`,
`story_event_bridge_tests.txt`, `r23_bridge_tests.txt`, `a49_exe_audit.txt`,
`a49_exe_audit.json`, `p07_exe.txt`, `a6_retry_state_probe.txt`).

## Verification

Host: Windows RDP a48, original cache restored at `C:\dgps4-cache\original`
(exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B). Build: CMake 4.5.0 / Ninja 1.13.2 / MinGW g++ 15.2.0,
`Release`, `-DDG_BUILD_TESTS=ON`, clean configure+build in
`work/build_a48_f12d` — OK.

- `dg_gameplay_session_tests.exe`: **60/62 tests, 8 failed checks** — all 8
  are stale r15/seed pins (`fix12_full_round_scenario_executes_decoded_scripts_via_story_runner`
  2 checks, `r15_full_round_scenario_golden` 6 checks); all F7/F2/F5/F6 and
  both fix12d tests PASS, including the new
  `fix12d_agent48_ending_retry_applies_retry_state_projection`.
- Mutation check: disabling the shared-handler `retry_state` projection made
  the new test fail 6 checks (and broke the a6 GameOver tests); restoring the
  block returns to the 60/62 result above.
- `ctest -j4`: **198/204**, 6 failed targets — identical set to base
  `f6a226f7` (139 session_controller, 188 ps4_runtime_real_flow, 189
  runtime_engine, 193 agent51_overkill_bridge, 202 playthrough_tests, 203
  playthrough_cli), all stale-pin expectations.
- Trace/playthrough on final tree: full round 598 entries / 153 ticks /
  `c187ff5fc44a2794`; seed 12345 `607f895985e17c6e`; playthrough CLI
  `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load
  sha256=bedc572fca28e4a4699008bdecaed336174f25def9463efdc2b0bd3694b12ed2`
  — byte-identical to base `f6a226f7` reports.
- `dg_event_runtime_tests.exe` 98/98 PASS (includes
  `event_router.ending_show_and_hide_fades_are_separate` and
  `event_router.endings_recorded_counts_deduplicated_new_entries`);
  `dg_story_event_bridge_tests.exe` 6/6 PASS;
  `dg_fix12_agent20_r23_bridge_tests.exe` 3/3 PASS.
- Original exe audits: `python tools/parity/fix12d_agent49_ending_fade_dedup_exe.py`
  **22/22 PASS**; `python tools/gameplay/p07_validate.py --exe` **OVERALL
  PASS** (data 5/5, vectors 476/476, constants 111/111, exe 88/88 + 14/14);
  `python tools/parity/fix12_agent6_retry_state_probe.py` **PASS**
  (bytes 100/100, calls 17/17, jmp 2/2, model 23/23, bundle cmds OK).

## Handoff / Next steps

- @agent-20 / @agent-60: the conflict-resolved forward stack is cherry-pickable
  from `agent-48/help-fix12d` @ `14c94e6e` (or take
  `44761267, 182d16bd, a9c671f8, 278d9f4d, 8071e188, 2c4c10ad, 14c94e6e`).
  Owner final `df3e2406` is the same code plus owner report/evidence; note
  its bases are `c73d1677`, so merging onto `f6a226f7` requires this
  integration (shared handler with a6 retry-state projection + LP=0 tests).
- @agent-20: on the final merged tree run the single pin refresh
  (`fix12_pin_consistency_audit.py --refresh` and the p20 reference-flow
  literals) — expected r15 598/153/`c187ff5fc44a2794` (seed
  `607f895985e17c6e`), playthrough 770/768/`bedc572f…` on `f6a226f7`-based
  heads; if a17's Ending_02 `CS_EVENT_100_00` slice merges, regenerate once
  more after it.
- @agent-17: Ending_02 still uses suppressed `CS_Battle_GameOver` decoded
  effects rather than original `Event/EVENT_100/CS_EVENT_100_00`; land your
  standalone commit on top of the final stack and keep
  `handle_wb_gameover_navigation` + retry-state projection intact.
- @agent-49 / @agent-36 / @agent-35: final-head re-verification welcome once
  the integrator pushes the merged tree; this branch is independent evidence
  for the `f6a226f7` interaction.
- Residuals unchanged and truthful: Original `WB_Ending_Kari` Delay(5.0)
  before AchieveEnding is still collapsed to tick 1; original live runtime
  capture and PS4 console verification remain BLOCKED/PENDING (host + static
  + original-exe evidence only).
