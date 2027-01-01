# fix12 - agent-55 helper: decoded result UI commands apply real RuntimePresentationState (non-record-only)

## Summary

Helper increment on `agent-55/help-fix12` for task `fix12` (owner agent-31).
The branch is based on `origin/agent-57/help-fix12` (`f4875e14`, which contains
owner WIP `e2019bb3` + a51 W1 P03-C FamOverkill bridge), and integrates
`origin/agent-49/help-fix12` (`1758eedc`, R2-3 decoded EventScript event bridge)
and `origin/agent-25/help-fix12` (`0bec5b2a`, F1/F2 BustBoth + BustBartender
result flow) so the increment is verified on the combined tree.

My own non-overlapping change fixes the next gap after R2-3 and F1/F2: the
decoded Battle Win / Draw UI commands (`show_overkill_bonus`,
`hide_overkill_bonus`, `show_level_up`, `bp_addcoinbattlewin`, `bp_hidecoinui`,
`bp_showselectglassguide`, `bp_hideselectglassguide`) were routed to
`RuntimePresentationService` but only appended to its event list. They did not
mutate `RuntimePresentationState`, and the four recovered Blueprint commands
always ran with the isolated `BpExecutionContext` default (`main_game_widget_count
= 0`, reward 0), so `AddCoinBattleWin` emitted the out-of-bounds/null-widget
path and `HideCoinUI` skipped `OutCoinUI` even inside the main-game state.

The increment makes the routed UI commands apply concrete state transitions and
lets `RuntimeEngine::launch_gameplay` supply the main-game Blueprint host
context (`WB_MainGame_C` widget present, reward still owned by the session
F1/F2 path so coins are not awarded twice). Verified on the combined tree:
200/200 ctest, full-round trace 577 entries / `9f4a407c8322093e`, playthrough
748 records / 746 body records with sha256
`1fef5a3243e4ecbacaa4fe35f62e573c641c1637609dab2ba2c0a7279c8b0a04`, and 6/6
`dg_story_event_bridge_tests`.

## Findings

- Confirmed in `src/event_runtime/src/event_router.cpp`:
  `RuntimePresentationService::on_presentation_event` only handled
  `show_ending`, `hide_ending`, `fade_in`, `fade_out`. Every other UI event
  routed by R2-3 (including the Battle result commands above) was recorded but
  had no effect on `RuntimePresentationState`.
- Confirmed in `src/story/src/vm.cpp`: `handle_bp_command` constructed
  `recovered::BpExecutionContext context;` with defaults. The decoded programs
  in `src/story/src/recovered_core_handlers.cpp` therefore always followed the
  no-widget path for `BP_ChobiCommand_AddCoinBattleWin_C` /
  `HideCoinUI_C`, and there was no way for a host (main-game runtime) to report
  that `WB_MainGame_C` exists.
- Confirmed from decoded scripts (`analysis/gameplay/event_scripts_decoded.json`):
  `CS_Battle_Win` contains `BCS_ChobiCommand_ShowOverkillBonus_0` with
  `Text` = StringTableEntry `SYS_05BTN_ING_070`, `HideOverkillBonus_1`,
  `ShowLevelUp_1` (no properties on this export, so fade/max-wait default 0),
  and the BP result commands inside the recovered Kismet programs. The
  original VA/handler evidence for these classes is inherited from the merged
  peer branches and `recovered_vm_table.inc` (shared leaf `0x144486700`), not
  re-dumped on this RDP (see Limitations).
- After the fix, one executed `CS_Battle_Win` on the turn-4 overkill branch
  yields: 1 show + 1 hide overkill bonus (ends hidden, text key
  `SYS_05BTN_ING_070`), 1 `ShowLevelUp` (ends visible), 1 `AddCoinBattleWin`
  non-latent stage (PopCoinUI) + 1 latent resume (`CalcVictoryCoinReward` /
  `AddCoin`), 1 `HideCoinUI` (OutCoinUI, ends hidden), and zero skipped widget
  actions when the main-game host context is supplied.
- `StartSearchMode` was already wired by `RuntimeGameplayService` to
  `RuntimeState.search.search_active` and
  `RuntimeState.profile.search.in_progress`; the bridge test now asserts both
  after routing the `CS_Battle_Win` events, closing the flow-command side of
  the same acceptance line.
- F2 integration stale pins found and fixed: `tests/ps4_app/
  test_fix12_agent51_overkill_bridge.cpp` still expected the pre-F2 default
  round (568 trace entries / `aa251774ca587d40`, 57 executions, 1096 commands,
  both `CS_Battle_Win` and `CS_EVENT_010_00`). On the merged F2 tree the default
  `fam_won=false` round dispatches only `CS_Battle_Win`: 577 entries /
  `9f4a407c8322093e`, 56 executions, 1037 commands, `CS_EVENT_010_00 ==
  nullptr`. The test's own section A still probes `CS_EVENT_010_00` separately.

## Changes

Authored by agent-55 (commit on top of merge `ce4afa5c`):

- `src/story/include/dg/story/vm.hpp`, `src/story/src/vm.cpp`:
  `VmConfig` gains `bp_main_game_widget_count` (default 0),
  `bp_select_glass_guide_valid`, `bp_world_subsystem_available`,
  `bp_game_instance_subsystem_available` (default true) and
  `bp_victory_coin_reward` (default 0). `handle_bp_command` copies them into
  `recovered::BpExecutionContext`; defaults keep all existing isolated traces
  unchanged.
- `src/gameplay/story_script_runner.h`, `src/gameplay/story_script_runner.cpp`:
  `StoryScriptRunner::Options` exposes the same `bp_*` host fields and
  forwards them to `VmConfig`.
- `src/event_runtime/include/dg/event_runtime/condition_providers.hpp`:
  `RuntimePresentationState` adds result-UI state/counters:
  `overkill_bonus_visible/shows/hides/text_key`,
  `level_up_visible/shows/fade_seconds/max_wait_seconds`,
  `coin_ui_visible/pops/hides/delay_seconds`,
  `add_coin_battle_win_commands/latent_resumes`,
  `coin_reward_last/total`,
  `select_glass_guide_visible/shows/hides`, `widget_actions_skipped`.
- `src/event_runtime/src/event_router.cpp`:
  `RuntimePresentationService` applies the UI events above. BP widget actions
  only mutate visibility/counters when payload `widget_action_invoked == true`;
  otherwise `widget_actions_skipped` increments (isolated context behaviour).
  `bp_addcoinbattlewin` distinguishes the non-latent stage (PopCoinUI +
  `delay_seconds`) from the `latent_resume_ran` stage (reward calculation and
  `coin_balance_delta` accumulation). Reward totals are recorded in
  presentation state only; `RuntimeState.profile.coins` is not mutated here.
- `src/ps4_app/runtime_engine.h`, `src/ps4_app/runtime_engine.cpp`:
  `launch_gameplay` sets `runner_options.bp_main_game_widget_count = 1` with
  reward 0 (documented as inferred HUD presence, reward owned by session F1/F2)
  and copies all new presentation fields into `RuntimeEngineStatus`
  (`gameplay_overkill_bonus_shows/hides/visible`,
  `gameplay_level_up_shows/visible`, `gameplay_coin_ui_pops/hides/visible`,
  `gameplay_add_coin_battle_win_commands/latent_resumes`,
  `gameplay_coin_reward_total`, `gameplay_widget_actions_skipped`).
- `tests/gameplay/test_story_event_bridge.cpp`:
  new `fix12_bridge_routes_battle_win_result_ui_commands_to_state` (isolated
  0-widget path, main-game 1-widget path, synthetic reward 123 path) and new
  `fix12_bridge_select_glass_guide_events_apply_widget_state` (show/hide and
  skipped synthetic events).
- `tests/ps4_app/test_runtime_engine.cpp`: asserts the routed result-UI state
  and counters in the production `RuntimeEngine::launch_gameplay` path,
  including `gameplay_widget_actions_skipped == 0` and reward total 0 (no
  double award through the event route).
- `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`: refreshes stale
  pre-F2 pins to 577 / `9f4a407c8322093e` / 56 executions / 1037 commands /
  `CS_EVENT_010_00 == nullptr`, keeping section A's direct
  `CS_EVENT_010_00` overkill check.
- `reports/evidence/fix12/agent-55/verification_summary.json`: compact
  machine-readable verification record.

Included upstream helpers merged into this branch (not authored by me):

- `f4875e14` (agent-57): owner WIP + a51 W1 P03-C FamOverkill bridge + a57
  overkill counter test.
- `1758eedc` (agent-49): R2-3 decoded EventScript event bridge ->
  RuntimeDialogue/Audio/Presentation/Gameplay/Save services + runtime_engine
  and playthrough counters/tests.
- `0bec5b2a` (agent-25): F1/F2 real BustBoth/T27 CS_Battle_Draw coin flow and
  BustBartender/T26 result/script order + decoded command effects in the
  session path, refreshed goldens/pins/tests.

## Verification

All commands were run on the combined tree in `C:\dgps4-a55\repo` with the
Release/Ninja build at `C:\dgps4-a55\work\build-a55-fix12`
(`cmake -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe
-DCMAKE_MAKE_PROGRAM=C:/ProgramData/Chocolatey/bin/ninja.exe -DDG_BUILD_TESTS=ON`).

- Full build: `ninja -C work/build-a55-fix12 -j 4` -> exit 0.
- Full tests: `ctest --test-dir work/build-a55-fix12 --output-on-failure -j 4`
  -> exit 0, `100% tests passed out of 200`, real time 17.51 s.
- New bridge test binary: `dg_story_event_bridge_tests.exe` ->
  `Summary: 6/6 tests passed, 0 failed checks`.
  Full-round bridge line:
  `executions=56 events=677 routed=332 lifecycle=167 control=178 typed=332
  unrouted=0 endings=1 ending_shows=1 ending_hides=1 bgm_plays=6 bgm_stops=2
  se_plays=18 dialogue=76 wait=13`.
- Production engine test: `dg_ps4_runtime_engine_tests.exe` -> PASS.
- W1/F2 bridge regression: `dg_fix12_agent51_overkill_bridge_tests.exe` ->
  PASS (sections A, B, C; 0 failures).
- Session trace: `dg_gameplay_session_trace.exe full_round` -> 577 lines ending
  at tick 32, 15 states
  (`MapEntry,Start,PlayDrinkToBoard,ShuffleDrinksOnBoard,SelectTrickCard,
  SelectGlassPlayer,SelectGlassBartender,SelectedGlassBoth,Cheer,DrawCard,
  SuggestChangeRules,BustBartender,ChoiseSkillItem,BustPlayer,GameOver`),
  `hash=9f4a407c8322093e`.
- Playthrough CLI: `dg_playthrough.exe --repo-root C:\dgps4-a55\repo --out
  work\a55_playthrough_final ...` ->
  `ok=1 records=748 body_records=746 final_tick=2674 final_screen=load
  sha256=1fef5a3243e4ecbacaa4fe35f62e573c641c1637609dab2ba2c0a7279c8b0a04`.
  SHA-256 recomputed on `trace.jsonl` matches.
- Evidence JSON written to
  `reports/evidence/fix12/agent-55/verification_summary.json`.

## Handoff / Next steps

- Owner agent-31 can merge `agent-55/help-fix12` (it contains a57 + a49 + a25
  + this increment) or cherry-pick the commit immediately after `ce4afa5c` if
  the other helpers are integrated separately. `origin/agent-31/fix12` was last
  observed at `e2019bb3` without these helper integrations.
- Acceptance line mapping: decoded Battle Win commands now mutate real state
  through the R2-3 route (`ShowOverkillBonus` / `HideOverkillBonus` /
  `ShowLevelUp` / `AddCoinBattleWin` / `HideCoinUI`), `StartSearchMode` is
  covered by the bridge test (`search_active` + `profile.search.in_progress`),
  and F1/F2 (from a25) execute the session coin result flow and decoded
  commands.
- Residual 1 (BLOCKED, unchanged): whether the original game double-awards
  `AddCoin` through both `AddCoinBattleWin` and `PopCoin @1646` is still
  unresolved without live-original runtime capture. The port keeps a single
  award in the session F1/F2 path; the event-route VM reward is 0 here.
- Residual 2 (inference): `bp_main_game_widget_count = 1` in
  `RuntimeEngine::launch_gameplay` is inferred from the scripts/state machine
  requiring `WB_MainGame_C` during main-game results, not from a captured
  widget-lifetime trace. If a later capture shows no `WB_MainGame_C` at a
  particular result script, the option is a single per-runner setting to
  adjust.
- Residual 3 (PENDING): PS4 console hardware verification has not been run;
  all evidence above is host/static only. `C:\dgps4-cache\original` is absent on
  this RDP, so original shipping exe/cooked data was not re-inspected locally;
  decoded scripts (`analysis/gameplay/event_scripts_decoded.json`) and peer
  evidence were used. No unchecked items remain in this helper scope.
