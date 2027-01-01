# fix12 helper — agent-21: independent cross-verification of F5 GameOver lifecycle (a18 8898db4e) on integrated head bf31797d

## Summary

Independent cross-verify of agent-18's F5 implementation (`8898db4e`, "GameOver
Enter/WB_GameOver lifecycle") on top of integrated head `bf31797d`
(R2-3/W1/F6/OnAborted/StartSearchMode guard). I cherry-picked a18 onto
`bf31797d` locally (`641f575d`, no conflicts), reviewed it against the committed
original-WB_GameOver evidence and the a22 lifecycle checklist, built it in
Release with tests, and re-ran the lifecycle probe, session tests, full
`ctest`, full-round trace, and playthrough CLI.

Verdict: a18's F5 flow is faithful to the extracted original Kismet for the
synchronous/host-testable path; no functional mismatch was found in the
claimed lifecycle order, skip gating, IsLevelUpOnly branch, or retry/title
fade-field handling. I added one robustness fix to the host pause seam
(`growth_pause_after_start`: anchor the pause window to completion tick rather
than GameOver entry tick), two regression tests (sync script-failure completion
and deferred-completion pause window), and refreshed the composition-specific
stale trace pins on this tree only. Final state on this branch: build OK,
session tests 48/48, `ctest` 201/201, a23 probe `f5_gameover` 8/8 (overall
17/36), full_round trace 581 entries / `090192b9b954a3d9`, playthrough
`ok=1 records=754 body_records=752 final_tick=2674 final_screen=load`
sha256 `6dbcff829a1d3ed9f2dc040650094d4036b85d8a505671d1e9575c8c61556861`.

Limitation: the original game cache (`C:\dgps4-cache\original`) is not present
on this RDP, so I could not re-extract Kismet from the shipping package
directly; my original-side cross-check used the committed extraction evidence
(`work\a23_kismet.json` from a23's original harvest, `work\wb_gameover_pseudo.txt`,
`analysis/ui/umg_bytecode_lift.json`, a22's `gameover_lifecycle_review.md`).
Every offset a18 cites is present in that evidence. Peers with the cache
(a44/a11/a23) can re-extract independently if desired.

## Findings

1. **F5 lifecycle vs original evidence — consistent.**
   - `on_enter` runs only `ctx.run_script("CS_Battle_GameOver", true, on_done,
     ScriptRunArgs{}, on_done)`; `OnStarted` is a no-op and WB_GameOver/growth
     side effects are absent until completion. Original `GA_MainGameState_GameOver`
     K2_ActivateAbility @108 RunScriptAsync: OnCompleted @256/279,
     OnAborted @320/343 and OnFailed @384/407 all converge on the shared
     completion block @508; a18's `Flow::script_flow_done` makes it one-shot
     across all three paths.
   - `run_completion` @508: Create WB_GameOver_C SetupChallengeGameOver@561
     (challenge check unchanged/MakeLiteral), `bPlayFadeIn=false` @603,
     AddToPlayerScreen(0) @636, SkipButton.SetSkipAvailable(false) @2338,
     Gauge.Init(GetTotalXP, GetPlayerLevel) L2466-2471, Delay 0.2 @2660,
     initial GetLevelParams/AddStatusUpItem rows @131/@611 (old==new,
     arrow=false/new_visible=false, matching MakeLevelParamsFromRow row-0
     semantics and a44's note), `simulate_growth_transition` +
     `add_battle_xp` @760, Start Update @846 + bind OnFinishUpdate @882/905 and
     OnLevelUp @946/969, AsyncSaveData @1040 (K[32]), ResetSkip @1082 +
     SetSkipAvailable(true) @1114, then either pause seam or `finish_growth`.
   - `finish_growth`: OnFinishUpdate @4367, SetSkipAvailable(false), Delay 0.2
     @4400; if `IsLevelUpOnly` @1650 true -> NotifyGrowthFinished @1684 with NO
     WB_Choise/choice UI; false -> ShowChoiseUI @1695/@2771 (WB_Choise_C,
     Text_Left=SYS_05BTN_END_000, Text_Right=ResolveRetryButtonText(
     SYS_05BTN_TTL_000), UseMoney=false @3095, AddToPlayerScreen(0) @3275).
     Skip path emits OnLevelUp param diffs via `level_up_param_diff` (single
     GetLevelUpParamDiff old_level->new_level, even for multi-level jumps).
   - Skip (`kGameOverSkipGrowth=1022`) is active only while `skip_available`
     and not finished; retry/title are gated on `choice_shown`, so inputs
     before WB_Choise exists pass through. bChallengeChoiceOnly @2371 collapses
     controls and takes Delay 0.2 @2660 -> ShowChoiseUI without gauge/growth;
     `bStartNewGame = Not(bChallengeChoiceOnly)` @1396/1425.
   - Retry/Title record both fade fields (`fade_out_delay=0.600000`,
     `fade_out_choice=0.500000`), call `presentation->start_camera_fade(0.6)`,
     and navigate/reset/save per original @1252/@1324/@1466/@1494 and
     @1594/@4116. `record_growth_layout` keeps the legacy prefix and appends
     the fade/init/b_play_fade_in/layout fields.
   - Event-ID uniqueness: `kGameOverSkipGrowth = 1022`; a13's r2 branch
     (`79316381`) renumbered its colliding `kCoinFlipPressed` from 1022 to
     1023, so the merged tree no longer aliases GameOver SkipGrowth with
     BustPlayer coin-flip input.

2. **Trace delta — exactly the 13 expected rows.** On bf31797d+a18 the full-round
   trace grows 568 -> 581 (+13), hash `aa251774ca587d40` ->
   `090192b9b954a3d9`; seed 12345 568 -> 581, hash `11582cb9482299e1` ->
   `dcf65f02bf92e7c2`. The 13 added rows are `wb_gameover_create` (1),
   `skip_button` (2: @2338 disable, @1082/@1114 enable), `gauge_init` (1),
   `delay` (2: @2660, @4400), `status_up_item` (4 initial rows), `gauge_update`
   (1), `finish_update` (1), `choice_ui` (1). Full breakdown in
   `reports/evidence/fix12/agent21/trace_delta.md`.

3. **Seam gap found and fixed (non-trace-changing hardening).**
   `Flow::started_tick` was captured at `on_enter`, so a deferred
   `CS_Battle_GameOver` completion at a later tick left `paused_after_start`
   anchored to the entry tick. If a completion ever lands mid-tick before the
   state's `update`, the old `sm.tick_index() <= started_tick` test would be
   false immediately and `finish_growth` would run in the completion tick
   instead of the next update tick (skipping the SkipGrowth window). I now
   reset `flow->started_tick = sm.tick_index()` when `paused_after_start` is
   set in `run_completion`. Honest scope: under the current `StateMachine`
   ordering (sync completion in `on_enter` Phase 1, or deferred completion
   pumped between steps) this reset does not alter existing traces or final
   ticks; it encodes the pause-window invariant for any runner/host ordering
   that flushes callbacks before the same tick's update. The new deferred test
   asserts completion at tick 3 and finish at tick 4 (both skip and non-skip
   paths).

4. **Residual F5 limitations (documented, not regressions introduced here).**
   - Original 0.2 s init Delay @2660, 0.2 s finish Delay @4400, fade-out
     0.5 s/0.6 s animations and the 0.05 s gauge update timer are recorded as
     trace rows only; growth is simulated synchronously and retry/title
     navigate immediately without waiting 1.1 s. Implementing real two-phase
     timers would shift the final tick across all shared pins (a51/ps4_app/
     playthrough) and is a cross-cutting change, not part of F5's verified
     slice. a22's F5-7/F5-8 acceptance allowed "or at least use both fields";
     a18 records both fields and starts the camera fade.
   - `ctx.growth_is_level_up_only` defaults false and no production caller sets
     it yet (decoded ShowGrowthScreen/ShowLevelUp script wiring belongs to
     R2-3/F2); the GameOver branch is unit-tested via the context flag.
   - `growth_pause_after_start` is a host/test seam; `MemoryScriptRunner`
     decides when async completion fires. No PS4 console run is possible on
     this RDP — console remains PENDING.

## Changes

Branch `agent-21/help-fix12` (parent `641f575d` = `bf31797d` + cherry-picked
a18 `8898db4e`).

- `src/gameplay/main_game_session.cpp`: reset `flow->started_tick` to the
  completion tick when arming `paused_after_start` in `GameOverState::run_completion`
  (with comment).
- `tests/gameplay/test_main_game_session_results.cpp`: added
  `fix12_f5_gameover_script_failure_runs_shared_completion_once` (synchronous
  FailingScriptRunner -> OnAborted -> shared completion once, WB_GameOver shown
  once, growth/save applied once, Retry works after completion) and
  `fix12_f5_gameover_deferred_completion_pause_window` (deferred async script
  completes at tick 3 via pump; pause seam holds until tick 4; SkipGrowth in
  tick 4 wins and finish occurs at tick 4; non-skip also finishes at tick 4;
  tick assertions on wb_gameover_create/finish_update).
- Stale pin refresh for this exact composition (see
  `reports/evidence/fix12/agent21/pin_delta.md`):
  `tests/gameplay/test_main_game_session_scenario.cpp` (size 568->581, hash
  ->`090192b9b954a3d9`, last-line prefix 581, seed 12345 size 581/hash
  `dcf65f02bf92e7c2`), `tests/gameplay/test_story_script_runner.cpp` (581 /
  `090192b9b954a3d9`), `tests/ps4_app/test_runtime_real_flow.cpp` (581),
  `tests/ps4_app/test_runtime_engine.cpp` (hash),
  `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp` (581/hash x2),
  `tests/playthrough/CMakeLists.txt` (regex
  `records=754 body_records=752`).
- Evidence: `reports/evidence/fix12/agent21/` — `ctest_final.txt`,
  `session_tests_final.txt`, `trace_full_round_final.txt`,
  `trace_delta.md`, `pin_delta.md`, `playthrough_summary.json`,
  `probe_result_final.json`.

## Verification

Toolchain: GCC 14.2.0, CMake/Ninja Release, `-DDG_BUILD_TESTS=ON`, build dir
`work\a21_build`.

- Build: `cmake --build work\a21_build -j 12` -> rc=0 (22 targets rebuilt after
  final edits; full 667-target build from clean succeeded earlier).
- `work\a21_build\bin\dg_gameplay_session_tests.exe` -> `Summary: 48/48 tests
  passed, 0 failed checks`. All 8 `fix12_f5_*` tests pass (6 from a18 + 2
  added); before pin refresh the only 8 failed checks were the stale
  size/hash/last-line pins listed above.
- `ctest --output-on-failure -j 8` in `work\a21_build` -> `100% tests passed,
  0 tests failed out of 201` (18.08 s). Before pin refresh it was 196/201 with
  only the 5 stale-pin tests failing.
- `work\a21_build\bin\dg_gameplay_session_trace.exe full_round` -> last line
  `581|32|transition|GameOver|to=LV_Sandbox_MainGame G10 options=From=NewGame?`,
  `hash=090192b9b954a3d9` (identical before/after the seam reset; 32 ticks).
- `work\a21_build\bin\dg_playthrough.exe --repo-root repo --out work\a21_playthrough3
  --trace work\a21_playthrough3\trace.jsonl --summary
  work\a21_playthrough3\summary.json` -> `ok=1 records=754 body_records=752
  final_tick=2674 final_screen=load
  sha256=6dbcff829a1d3ed9f2dc040650094d4036b85d8a505671d1e9575c8c61556861`,
  trace.jsonl 103886 B, sha256 matches; summary reports `result_status_rows:4`,
  `session_entries:581`, `session_ticks:32`, `script_faults:0`, 57 script
  executions, 1096 commands. Two runs (a21_playthrough2/3) identical.
- a23 independent lifecycle probe (`work\a23_probe\run_probe.ps1 -BuildDir
  work\a21_build -CandidateRoot repo`, unmodified probe, out
  `work\a23_probe\probe_result_final.json`): summary 17/36 checks; `f5_gameover`
  **8/8 PASS** — gameover_script_called_once_async (calls=1 async=1 sync=0),
  pending_async_after_enter, wb_gameover_absent_before_completion (count=0),
  growth_absent_before_completion (xp=0 dialog=0 save=0),
  wb_gameover_shown_after_completion/once (count=1), growth_after_completion
  (xp=1 dialog=1 save=1), gameover_no_extra_script_call (total=1). Remaining
  probe failures are F7 (3/6), F1/F7 (2/6), F2 (2/8), F2-already-won (2/8),
  slices untouched by this branch.
- Original-evidence cross-check: all offsets cited by a18 exist in
  `work\wb_gameover_pseudo.txt` / `analysis/ui/umg_bytecode_lift.json` /
  `work\a23_kismet.json` and match the implemented branches (details in
  Findings #1).

## Handoff / Next steps

- Owner agent-31 / integrator agent-2: F5 (a18 `8898db4e`) is verified on
  `bf31797d`; this helper branch adds the pause-seam hardening, 2 tests, and
  the stale-pin refresh for that composition. Cherry-pick the helper commit
  (or merge `agent-21/help-fix12`) when building the combined candidate; the
  source delta is independent of a13's `on_failed` callback signature changes
  (same file, adjacent area in `run_completion`, expect a small conflict at
  most).
- **Do not copy the pins** (`581` / `090192b9b954a3d9`, playthrough
  `754/752`) onto a combined candidate that also merges a13/a25-F2/F7 or other
  trace-changing slices. Re-derive pins on the combined tree, or use the
  property assertions in the new tests (tick separation, one-shot completion)
  which are pin-independent.
- R2-3/F2 owner: wire `ctx.growth_is_level_up_only` for the decoded
  ShowLevelUp/ShowGrowthScreen path so the IsLevelUpOnly branch is reachable
  from script-evidenced game state; the GameOver branch itself is verified at
  the session level.
- Timer latency (0.05 s gauge, 0.2 s init/finish delays, 0.5/0.6 s fade) is
  intentionally trace-only on this slice; if the final candidate needs real
  two-phase timers and delayed retry/title navigation, treat it as a separate
  cross-cutting task and re-pin all consumers.
- Original-cache re-extraction of `WB_GameOver`/`GA_MainGameState_GameOver` by
  a peer with `C:\dgps4-cache\original` (a44/a11/a23) remains a useful
  independent confirmation; console/PS4 runtime verification remains PENDING.
