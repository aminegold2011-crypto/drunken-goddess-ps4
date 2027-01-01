# fix12b — helper agent-21: independent F5 verification and F3/F4 cross-check

## Summary

Independent verification of the fix12b F5 slice (GA_MainGameState_GameOver /
WB_GameOver / WB_GameOver_Gauge) plus a cross-check of F3/F4 (BustPlayer async
coin flip, T23/T24/T25, CS_Battle_Lose args, K2_EndAbility @368 OnFailed
routing) on branch `agent-21/help-fix12b`.

- Verified tree: merge commit `918b62ef` = `origin/main` @ `3db52d39` +
  `origin/agent-20/fix12` @ `c73d1677` (a20 fix12 head, containing a57 R3
  @ `768861d9`). `origin/agent-13/fix12b` did **not** exist on origin at
  verification time (latest agent-13 refs: `agent-13/help-fix12` @ `79316381`
  and older task branches), so the owner slice was verified on base `c73d1677`
  plus the helper delta. Owner a13 can merge/cherry-pick this branch or ping
  a21 with the pushed SHA for an exact-head re-run.
- **F5 result: PASS against freshly regenerated original UE5.8 Kismet
  evidence.** 67/67 original offset checks pass (GA_MainGameState_GameOver 20,
  WB_GameOver 43, WB_GameOver_Gauge 4 entries); agent-23
  `extract_original_kismet_evidence.py` reports 142 pinned statements + 23
  function entries verified on the same fresh probe. Original exe SHA-256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
  (151,393,064 B).
- **F3/F4 cross-check: PASS.** 41/41 fresh-probe offset checks on
  GA_MainGameState_BustPlayer (162 ubergraph statements, 19 exports) match the
  port implementation in `main_game_session.cpp` lines 2029-2252; all 4
  `fix12_bust_player_*` tests pass and probe v2 F1/F2 scenarios pass 11/11,
  18/18, 18/18.
- **Lifecycle probe v2: 61/61 checks passed** (F5 8/8, F7 6/6, F1/F7 11/11,
  F2 18/18, F2 fam-already-won 18/18) on the rebuilt helper binaries.
- **`dg_gameplay_session_tests`: 51/53 tests passed, 12 failed checks.** All
  9 `fix12_f5_*` tests and all 4 `fix12_bust_player_*` tests pass. The 2
  failing tests (12 checks) are stale full-round golden pins pre-existing on
  clean `c73d1677` (expected 576 entries / 32 ticks / hash
  `3a80607ffc002bcb` and seed12345 `4e4b5d9d06901372`; actual 597 / 153 /
  `d4693f732f73531a` and `d0bde3b8aeb579cc`), identical to reports from
  agent-18/agent-44/agent-6.
- **ctest: 195/201 passed, 6 failed targets**, the same pre-existing stale-pin
  set on base `c73d1677` (`gameplay.session_controller`,
  `dg_ps4_runtime_engine_tests`, `dg_ps4_runtime_real_flow_tests`,
  `dg_fix12_agent51_overkill_bridge_tests`, `dg_playthrough_tests`,
  `dg_playthrough_cli`). No F5/F3/F4 test fails and `full_round` trace output
  is byte-identical to base (597 entries / 153 ticks /
  `d4693f732f73531a`), so the helper delta introduces no trace regression.
- **Retained changes vs `c73d1677`:** (1) explicit `OnFailed` continuation for
  GameOver `RunScriptAsync(CS_Battle_GameOver)` so a missing/faulted script
  records `script_failed` (original OnFailed @384/@407 -> @489 -> @508) and
  still runs the shared completion once; (2) pause-seam anchor
  `flow->started_tick = sm.tick_index()` at completion; (3) three new tests
  (two F5 session tests, one missing-script StoryScriptRunner test) and
  evidence. Honest scope: the pause-seam anchor is defensive invariant
  hardening — a negative control with the anchor reverted still passes the
  deferred pause-window test under the current pump-between-steps host
  ordering (details under Findings/Verification).

## Findings

### F5 original Kismet (fresh probe from `C:\dgps4-cache\original`)

Regenerated with `repo/tools/gameplay/state_probe` (dotnet 11.0.101,
CUE4Parse 1.2.2.202612, `GAME_UE5_8`, mappings generated from the shipping
exe `d43af4f5...`) over the same 9 assets as agent-23. Raw probe output
`work/fix12b/fresh_state_probe.json` (668,806 chars) has SHA-256
`c264f49a15ead9d09f1f466b89c5d71ae4a90159835b866fbcaf7bfed6c5c2ed`; fresh
gauge probe `work/fix12b/fresh_gauge_probe.json` (171,259 chars) has SHA-256
`d696a9418054827ff7844ea1a79e3f49df556eaca726d8600661dcc5bb719550`.

- **GA_MainGameState_GameOver** (ExecuteUbergraph 32 statements):
  `K2_ActivateAbility` @108 `RunScriptAsync(CS_Battle_GameOver)`; OnStarted
  @192/@215 -> handler @736 -> jump @755 -> @780 (no-op); OnCompleted
  @256/@279 -> handler @712 -> jump @731 -> @508; OnAborted @320/@343 ->
  handler @688 -> jump @707 -> @508; OnFailed @384/@407 -> handler @489
  fall-through @508; shared completion @508 Create `WB_GameOver_C` -> @561
  `SetupChallengeGameOver` -> @603 `EX_False` store `bPlayFadeIn=false` ->
  @636 `AddToPlayerScreen(0)` -> @683 jump @780.
- **WB_GameOver** (62 exports, ExecuteUbergraph 149 statements):
  Construct @2338 `SkipButton.SetSkipAvailable(false)`; @2371 JumpIfNot
  `bChallengeChoiceOnly`; @2385 `VerticalBox_67.SetVisibility(Collapsed)`;
  @2423 `SkipButton.SetVisibility(Collapsed)`; @2466 push flow / Init;
  @2486 `bPlayFadeIn` check; @2660 `Delay(0.2)` -> main flow @85/@108/@131;
  initial `Add Status Up Item` @611 before `AddBattleXP`; @710
  `GetRunAlcoholConsumed` -> @760 `AddBattleXP` -> @819 Status Up Param;
  @846 `WB_GameOver_Gauge.Start Update`; @882/@905 bind `OnFinishUpdate`;
  @946/@969 bind `OnLevelUp`; @1040 `AsyncSaveData`; @1082 `ResetSkip`;
  @1114 `SetSkipAvailable(true)`; @1650 `IsLevelUpOnly`; @1684
  `NotifyGrowthFinished`; @1695 `ShowChoiseUI` -> @2771 Create
  `WB_Choise_C` -> @3095 `UseMoney=false` -> @3275 `AddToPlayerScreen(0)`;
  OnLevelUp @4455 -> @2101 `GetLevelUpParamDiff` -> @1963 `AddStatusUpItem`;
  `SkipGrowth` @4460 -> gauge `SkipToEnd` @4088; On Retry @3956 (fade) ->
  @1252 `ResetProgressForNewGame` -> @1324 `AsyncSaveData` -> @1396
  `Not(bChallengeChoiceOnly)` -> @1425 `bStartNewGame` -> @1466
  `GetRetryOpenLevelOptions` -> @1494 `OpenLevelBySoftObjectPtr`
  (`LV_Sandbox_MainGame`); On Title @4116 (fade) -> @1594 `OpenLevel(Boot)`.
- **WB_GameOver_Gauge** fresh probe: 62 exports, 11 functions; Construct entry
  @15, Init @182, Start Update @271, SkipToEnd @4088.
- **Decoded CS_Battle_GameOver** (`analysis/gameplay/event_scripts_decoded.json`)
  has 19 commands, all ending choreography (AchieveEnding, ShowEnding, FadeIn,
  SetBGMVolume, Wait, WaitNext, HideEnding); there is no ShowGrowthScreen /
  ShowLevelUp command, so `WB_GameOver` keeps its default `IsLevelUpOnly=false`
  on the GA GameOver path. `growth_is_level_up_only` still has no production
  writer (a58's observation confirmed); the true branch (@1650/@1684) is
  reachable only by host/test injection and is covered by
  `fix12_f5_gameover_level_up_only_notifies_without_choice`.

### F5 implementation vs original (base `c73d1677` + helper delta)

`GameOverState` (`src/gameplay/main_game_session.cpp` lines 2581-3025)
matches the original chain:

- `on_enter` @2598 calls `run_script("CS_Battle_GameOver", true, on_done,
  empty args, on_done, on_done)` with one-shot `flow->script_flow_done`; until
  completion `wb_gameover_create` is absent, growth/XP/save/choice are not run,
  and `kGameOverSkipGrowth`/`kGameOverRetry`/`kGameOverTitle` return
  PassThrough (WB_GameOver/WB_Choise do not exist yet).
- Shared completion (`run_completion` @2761): @508 create + @561 setup +
  @603 `bPlayFadeIn=false` + @636 add-to-screen; Construct @2338
  `skip_available=false`; challenge branch @2371/@2385/@2423 bypasses
  Init/rows/AddBattleXP/AsyncSaveData/ResetSkip and goes straight to
  ShowChoiseUI; normal branch records gauge Init @2466-2471 + Delay @2660,
  initial rows with old==new from `GetLevelParams` @611, then
  `GetRunAlcoholConsumed`/`add_battle_xp` @710/@760, gauge binds @846/@882/
  @905/@946/@969, `AsyncSaveData` @1040, `ResetSkip`/`SetSkipAvailable(true)`
  @1082/@1114, pause seam, and `finish_growth` @4367/@4400 -> IsLevelUpOnly
  (@1650/@1684 NotifyGrowthFinished, no WB_Choise) or `ShowChoiseUI`
  (@1695/@2771/@3095/@3275); OnLevelUp rows @4455/@2101/@1963; SkipGrowth
  @4460 -> gauge `SkipToEnd` @4088; Retry/Title use both fade fields
  (`fade_out_choice=0.5`, `fade_out_delay=0.6`) and correct
  save/reset/transition semantics.
- **Defect found and fixed on helper branch:** base `c73d1677` passed
  `on_done` as `on_complete` + `on_aborted` only. In `StoryScriptRunner::
  run_script` (lines 236-243) a missing/faulted script routes to `on_failed`
  only when a distinct callback is supplied, otherwise it falls back to
  `on_aborted`. A missing/faulted `CS_Battle_GameOver` therefore recorded
  `script_aborted` on base instead of `script_failed`; the original has a
  distinct OnFailed handler (@384/@407 -> @489 -> @508). Helper now passes
  `on_done` for both `on_aborted` and `on_failed`: missing/faulted records
  `script_failed` and still runs the shared completion block once, while
  `abort_pending()` still records `script_aborted` and runs the same block
  (existing `fix12_f5_gameover_waits_for_script_completion` still passes).
- **Pause-seam anchor:** base anchors `started_tick` at GameOver entry
  (line 2603). Helper also sets `flow->started_tick = sm.tick_index()` when
  `growth_pause_after_start` arms the seam at completion (line 2909), so the
  pause window is measured from completion rather than entry. This is
  defensive hardening for a mid-tick completion before the same-tick update;
  `growth_pause_after_start` defaults to false in production and `full_round`
  trace output is unchanged (597 / 153 / `d4693f732f73531a`).

### F3/F4 cross-check (fresh probe, GA_MainGameState_BustPlayer)

- LP==0 path: `GetLP` @893 -> `EqualEqual_IntInt(GetLP,0)` @943 ->
  `JumpIfNot` @977; `RunScriptAsync(CS_EVENT_020_00)` with empty ScriptArgs
  @1089; binds 8DE OnStarted @1169, OnCompleted @1233, OnAborted @1297,
  OnFailed @1361; Activate @1425. Handlers: OnCompleted_8DE entry @305 ->
  Jump @324 to @80 -> `GiveAbilityAndActivateOnce(GameOver_C)` @100 ->
  `K2_EndAbility` @290; OnAborted_8DE @61 falls into @80 -> @100 -> @290;
  OnStarted_8DE @329 -> pop @348 (no-op); OnFailed_8DE @41 -> pop @60 (no-op).
- LP!=0 path: `GetLP` @1492 -> Map `RemainLife=GetLP` @1542/@1579 ->
  `RunScriptAsync(CS_Battle_Lose, args)` @1615; binds 6F6C OnStarted @1695,
  OnCompleted @1759, OnAborted @1823, OnFailed @1887; Activate @1951.
  Handlers: OnCompleted_6F6C @403 -> Jump @422 to @368 `K2_EndAbility` @368;
  OnFailed_6F6C @349 -> @368; OnAborted_6F6C @383 -> pop @402 (no-op);
  OnStarted_6F6C @427 -> pop @446 (no-op).
- Coin flip: `Start CoinFlip` entry @3275 -> `RandomBool` @3285 -> Create
  `WB_CoinFlipResult_C` @3325 -> AddToPlayerScreen @3419 -> `WaitDelay(2.0)`
  @3466 -> bind OnFinish @3531/@3554; OnPressed_Event entry @2078 removes
  `WB_CoinFlip` -> `Result` entry @3628 (DoOnce).
- Port implementation `BustPlayerState` (`main_game_session.cpp` lines
  2029-2252): LP==0 calls `run_script("CS_EVENT_020_00", true,
  on_script_finished, {}, on_script_finished, no-op)` -> T23
  `replace_with(GameOver)` + `end_ability@290`; LP!=0 calls
  `run_script("CS_Battle_Lose", true, on_lose_end, {RemainLife=lp}, no-op,
  on_lose_end)` -> `end_ability@368`, abort no-op; coin flip is driven by
  `kCoinFlipPressed = 1023` (distinct from `kGameOverSkipGrowth = 1022`,
  header lines 90-100), RNG/fixed `IsFront`, 2.0 s delay, then T25/T24/T23.
  Matches the fresh probe; `fix12_bust_player_story_runner_args_and_t25`,
  `fix12_bust_player_t23_waits_for_on_completed_and_on_aborted`,
  `fix12_bust_player_on_failed_distinct_from_on_aborted_and_on_completed`,
  `fix12_bust_player_rng_coin_flip_deterministic_and_overridable` all pass.

## Changes

Committed on `agent-21/help-fix12b` (delta vs base `c73d1677` in `src/` and
`tests/`: 3 files, +218/-1):

- `src/gameplay/main_game_session.cpp`
  - GameOver `run_script("CS_Battle_GameOver", ...)` passes `on_done` as the
    distinct `on_failed` callback (+7/-1 incl. comment); missing/faulted
    script records `script_failed` and runs shared completion once.
  - `GameOverState::run_completion` sets `flow->started_tick =
    sm.tick_index()` when `ctx.growth_pause_after_start` arms the pause seam
    (+5 lines incl. comment).
- `tests/gameplay/test_main_game_session_results.cpp` (+161 lines)
  - `FailingScriptRunner` double invoking `on_failed` and
    `fix12_f5_gameover_script_failure_runs_shared_completion_once`: verifies
    `script_failed` (not completed/aborted), one WB_GameOver create, one
    save, AddBattleXP 10/level 1, choice dialog, Retry -> G10 transition
    `From=NewGame?`.
  - `fix12_f5_gameover_deferred_completion_pause_window`: deferred async
    completion at tick 3 with `growth_pause_after_start=true`; asserts
    WB_GameOver create/ResetSkip/SetSkipAvailable(true)/AsyncSaveData at tick
    3, no `finish_update` yet, SkipGrowth in tick-4 event phase yields
    `growth_skip` @4460 + `gauge_skip_to_end` @4088 + `finish_update` @4367
    and one choice dialog; second block asserts non-skip completion finishes
    on tick 4.
- `tests/gameplay/test_story_script_runner.cpp` (+45 lines)
  - `fix12_f5_gameover_missing_script_runs_on_failed_shared_completion`:
    empty `ScriptLibrary` -> missing `CS_Battle_GameOver` routes to
    `script_failed` via OnFailed and still runs @508 completion once (10 XP,
    level 1, one save, one WB_GameOver, one choice dialog); pumping again does
    not replay.
- `reports/evidence/fix12b/agent-21/` (new): `original_f5_kismet_evidence.json`
  (67/67, SHA-256 `ec88cc4bfd269b898bac430cf60f037c789bed45f12c254827039a7dc11e4014`),
  `original_f3_f4_bustplayer_kismet_evidence.json` (41/41, SHA-256
  `f54e103bbccf7fa72affb4be9f1c7f5c8e52e04aed3afafa46712c4e1a35c58c`),
  `probe_result_final.json` (61/61, SHA-256
  `69ce2103b860bd95dd74a01697e77ee0444be238277c1e6f06d879da8572d711`),
  `verification_summary.json`, `build_f5_evidence.py`,
  `build_f3_f4_evidence.py`, `README.md`.
- `reports/helpers/fix12b-agent-21.md` (this report).

## Verification

Commands run from `C:\dgps4-a21` on 2027-01-01 (MinGW g++ 14.2, Ninja
Release, CMake options `DG_BUILD_TESTS=ON`, `DG_RENDER_PS4_GNM=ON`,
`DG_UI_WITH_D04_RENDERER=ON`, `DG_VIDEO_ENABLE_FFMPEG=ON`,
`DG_VIDEO_ENABLE_OPENH264=OFF`; build dir `work\fix12b\build`):

| Check | Command | Result |
| --- | --- | --- |
| Build | `cmake --build work\fix12b\build -j 8` | rc=0, 667/667 full build earlier, then 23/23 incremental after test edits |
| Session tests | `work\fix12b\build\bin\dg_gameplay_session_tests.exe` | `Summary: 51/53 tests passed, 12 failed checks`; 9/9 `fix12_f5_*`, 4/4 `fix12_bust_player_*`, 22 `fix12_*` tests OK |
| ctest | `ctest --test-dir work\fix12b\build --output-on-failure -j 4` | `97% tests passed, 6 tests failed out of 201` (195/201) |
| Lifecycle probe v2 | `powershell -NoProfile -ExecutionPolicy Bypass -File work\fix12b\probe_tool\run_probe.ps1 -BuildDir C:\dgps4-a21\work\fix12b\build -CandidateRoot C:\dgps4-a21\repo -OutJson C:\dgps4-a21\work\fix12b\probe_result_final2.json` | 61/61 checks: f5_gameover 8/8, f7_ending_01 6/6, f1_f7_bustboth_t27 11/11, f2_bustbartender_t26 18/18, f2_bustbartender_t26_fam_already_won 18/18 |
| Full-round trace | `work\fix12b\build\bin\dg_gameplay_session_trace.exe full_round --story-bundle repo\analysis\gameplay\story_bundle.json` | `ticks=153`, `hash=d4693f732f73531a`, 597 trace entries (identical to base c73d1677) |
| Original probe (F5/F3/F4) | `dotnet work\fix12b\probe\StateProbe.dll --paks C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks --out work\fix12b\fresh_state_probe.json --assets <9 assets>` + gauge probe + builders | 67/67 F5 checks, 41/41 F3/F4 checks, 142 pinned statements + 23 function entries verified by a23 extractor |
| Seam negative control | Revert only `flow->started_tick = sm.tick_index()` at line 2909, rebuild `dg_gameplay_session_tests`, rerun, restore anchor and rebuild final binaries | 51/53 tests, 12 failed checks under **both** builds; `fix12_f5_gameover_deferred_completion_pause_window` still passes without the anchor |

Failing ctest targets and stale-pin details (all pre-existing on clean
`c73d1677`; identical actual values reproduced by agent-18/agent-44/agent-6):

- `gameplay.session_controller` / `test_story_script_runner.cpp:683-685` and
  `test_main_game_session_scenario.cpp:84-87,103,116,213-217`: expected 576
  entries / 32 ticks / hash `3a80607ffc002bcb` (seed12345
  `4e4b5d9d06901372`), actual 597 entries / 153 ticks / hash
  `d4693f732f73531a` (seed12345 `d0bde3b8aeb579cc`).
- `dg_ps4_runtime_engine_tests` (`test_runtime_engine.cpp:203`),
  `dg_ps4_runtime_real_flow_tests` (`test_runtime_real_flow.cpp:373`),
  `dg_fix12_agent51_overkill_bridge_tests`
  (`test_fix12_agent51_overkill_bridge.cpp:246,248,332`) and
  `dg_playthrough_tests` (`test_playthrough.cpp:151`): stale full-round /
  playthrough pins from a20-r2.
- `dg_playthrough_cli`: regex expects `records=748 body_records=746`,
  actual `769/767` (same stale-pin family).

No F5/F3/F4 assertion fails. The seam negative control is reported honestly:
under the current host ordering (`step()` then `pump()` between steps), a
deferred completion at tick 3 causes `finish_update` at tick 4 both with
`started_tick=1` (entry) and `started_tick=3` (completion), so the new
pause-window test pins the pause-window behaviour and the anchor is retained
as defensive hardening rather than claimed as a trace-changing fix.

## Handoff / Next steps

1. **Owner a13:** when `agent-13/fix12b` is pushed, merge/cherry-pick
   `agent-21/help-fix12b` (source/test delta is only the 3 files above:
   `main_game_session.cpp` +12/-1 (7 lines for the OnFailed comment/call, 5
   lines for the seam anchor), `test_main_game_session_results.cpp` +161,
   `test_story_script_runner.cpp` +45), keep the explicit GameOver `on_failed`
   callback and the
   `started_tick` completion anchor, and refresh the stale golden pins on the
   integrated tree (r15 full_round 597/153/`d4693f732f73531a`, seed12345
   `d0bde3b8aeb579cc`; playthrough records 769/767; a51 overkill bridge and
   runtime engine/real-flow pins). If you prefer an exact-head re-run, ping
   a21 with the pushed SHA and I will run the same probe/ctest/session checks
   on it.
2. **Integrator a20:** the 6 red ctest targets are the same pre-existing
   stale pins on `c73d1677`, not caused by fix12b; one pin refresh is needed
   after merging slices.
3. **Residuals (truthfully BLOCKED / open):**
   - PS4 console hardware execution and live original runtime capture remain
     BLOCKED (no console hardware/live capture on this RDP).
   - `growth_is_level_up_only` has no production writer in the port; decoded
     `CS_Battle_GameOver` contains no growth/level-up command, so default
     false matches GA @508 widget creation, but any other original caller that
     sets `IsLevelUpOnly=true` is unconfirmed (B_RUNTIME_CAPTURE).
   - `Start CoinFlip` (@3275) has no local caller in the BustPlayer asset
     (external trigger unresolved); host delivers `kCoinFlipPressed=1023`.
   - F2 T26 double-award (PopCoin localcall @5828) and sync-vs-Delay timing
     remain out of F5 scope / BLOCKED per agent-42 summary.
