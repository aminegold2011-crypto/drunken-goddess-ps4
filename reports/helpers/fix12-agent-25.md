# fix12-agent-25 — F1 BustBoth/T27 CS_Battle_Draw coin flow + F2 BustBartender/T26 original result/script order

## Summary

Helper slice on `agent-25/help-fix12` (base owner WIP `origin/agent-31/fix12` @
`e2019bb3`). Replaces the old clean-room T26/T27 result handling in
`src/gameplay/main_game_session.cpp` with the original Kismet lifecycle and the
decoded `CS_Battle_Draw` / `CS_Battle_Win` / `CS_EVENT_010_00` command effects:

- **F1 (BustBoth / T27):** entry runs a single async `CS_Battle_Draw`
  (`RunScriptAsync` @127). Only from its activation continuation (original
  OnCompleted @575 / OnAborted @551 / OnFailed @527 -> `K2_EndAbility` @10) the
  decoded flow executes: `PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward ->
  AddCoin(reward)` (`AddCoinBattleWin` @26) -> `HideCoinUI` @30 ->
  `RestartMainGame` @45 -> `StartGamePhase` / `GA_MainGameState_Start`.
  `WB_Ending_Kari` and `mark_fam_won` are no longer touched by BustBoth.
- **F2 (BustBartender / T26):** `MarkFamWon()` @4349 first, then
  `SwitchValue` @4546 runs exactly ONE async script: `CS_EVENT_010_00` when
  `fam_won` was already true, otherwise `CS_Battle_Win`. `WB_CoinFlip_C` is
  created/subadded @4963/@5035 after the script call (a46: Activate @4926 ->
  Pop @4962 does not fall through). Completion applies the decoded commands
  (`ShowOverkillBonus` gated on `overkill_excess > 0`, `AddCoinBattleWin`,
  `HideCoinUI`, `HideOverkillBonus`, `ShowLevelUp`, `StartSearchMode(win=true)`
  into `SearchModeService::start(true,false)`), then the recovered PopCoin coin-UI
  continuation (`Delay(3.0)` SkipOffset=1367 -> Out Coin UI @1485 ->
  OnPressedAccept @1521) -> broadcast `Turn.End` @875 -> transition T26 to
  `ChoiseSkillItem`.

The double-award question (does the original also call `AddCoin` a second time
in PopCoin @1646 after `AddCoinBattleWin` already did?) remains **BLOCKED** on
live-original runtime capture. The port awards once per executed
`AddCoinBattleWin` command and records both `victory_coin` and `add_coin`.

## Findings

Original game verification (read-only, `C:\dgps4-cache\original`, never
committed), `tools/gameplay/state_probe` (CUE4Parse, GAME_UE5_8) on
`GA_MainGameState_BustBartender`, `GA_MainGameState_BustBoth`,
`GA_MainGameState_BustPlayer`, `GA_MainGameState_GameOver`: 4 assets loaded, 0
failed, 422,175 bytes, probe output sha256
`8b5cded8ceb769d719403cd239a61e98743140aec06c42143ebfae79312eca2b`.

- BustBartender gate @6117 `bIsRecoverCoinFlip`: true -> Start CoinFlip @6153;
  false -> `Bust()` @6168 -> @6909. `Selected` @5625: `bIsSpecial` @5755 true ->
  `ChoiseSkillItem` @5813; false -> `PopCoin` @5828. PopCoin @8364: Pop Coin UI
  @8482 -> Delay(0.5, SkipOffset=1536) @8518 -> @1596 `CalcVictoryCoinReward` ->
  @1646 `AddCoin` -> Delay(3.0, SkipOffset=1367) @1687 -> Out Coin UI @1485 ->
  OnPressedAccept @1521 -> StartCameraFade @5869 / Delay(2.0) @5982 -> cleanup
  @1742 -> EndAbility @2423. TimelineFloat(CurveFloat_WinItemDrop) @3758.
  This confirms the a23/a46 correction (no linear CS_EVENT_010_00-then-
  CS_Battle_Win order; @4962 Pop does not fall into @4963).
- BustBoth K2_ActivateAbility @604 -> @127 `RunScriptAsync(CS_Battle_Draw)`,
  callbacks @211-426 -> `K2_EndAbility` @10; no ending widget/GameOver.
- Decoded script flows (`tools/parity/fix12_script_command_spec.py --skip-exe`,
  81/81 script checks, spec canonical sha256
  `e0b38ab08613db958f0aabc12a68b6c77181b73812d4198d2f5d83f21d62c32f`):
  - `CS_Battle_Draw`: `[Wait@16, AddCoinBattleWin@26, Wait@27, HideCoinUI@30, Wait@34, Wait@38, RestartMainGame@45, Wait@46]`.
  - `CS_Battle_Win`: `[Wait@20 x4, ShowOverkillBonus@25, AddCoinBattleWin@26, Wait@33, Wait@45, Wait@49, HideCoinUI@53, HideOverkillBonus@54, Wait@57, ShowLevelUp@60, StartSearchMode@66, Wait@67, StartSearchMode@79, Wait@80, StartSearchMode@92, Wait@96]`.
  - `CS_EVENT_010_00`: `[ShowOverkillBonus@7, AddCoinBattleWin@8, Wait@9, HideCoinUI@20, HideOverkillBonus@21, Wait@29, Wait@38, HideCoinUI@41, ShowLevelUp@44, StartSearchMode@46, Wait@49]`.
- `BP_ChobiCommand_AddCoinBattleWin_C`: `GetAllWidgetsOfClass(WB_MainGame_C)` ->
  Pop Coin UI @pc310 -> Delay(0.5, SkipOffset) @pc346 -> CalcVictoryCoinReward ->
  PlayerProgress AddCoin(reward). HideCoinUI enumerates `WB_MainGame_C` guarded;
  RestartMainGame resolves `0x144d735c0` -> `0x144df5ed0`.

## Changes

All on `agent-25/help-fix12` (one commit on top of `e2019bb3`; cherry-pickable):

- `src/gameplay/main_game_session.cpp` (+270/-... net): added anonymous-namespace
  helpers `evaluate_session_victory_coin`, `award_victory_coin` (emits
  `victory_coin` + `add_coin`, `update_coin_display`, `CurveFloat_WinItemDrop`),
  and `apply_battle_result_script_commands` (driven by
  `scoring::plan_battle_coin_flow(script_id)` from `dg_scoring`; records
  `script_command` rows and applies the matching presentation/search-mode/coin
  effects). Rewrote `BustBothState` (async `CS_Battle_Draw`, completion ->
  AddCoinBattleWin/HideCoinUI/RestartMainGame -> Start/T27) and
  `BustBartenderState` (MarkFamWon -> single async event/win script ->
  WB_CoinFlip -> decoded commands -> Delay(3.0)/Out Coin UI/Turn.End -> T26).
  No `ScriptRunner` interface change, no dependency on `dg_scoring_ui`.
- `tests/gameplay/test_main_game_session_results.cpp`: new
  `fix12_bust_both_draw_coin_flow_deferred`,
  `fix12_bustbartender_result_lifecycle_and_script_choice` and updated
  `r15_cheer_bust_routing_bartender_and_both`; `trace_index` ordering helper.
- `tests/gameplay/test_main_game_session_scenario.cpp`,
  `tests/gameplay/test_story_script_runner.cpp`: refreshed pins (below).
- `tests/ps4_app/test_runtime_engine.cpp`, `tests/ps4_app/test_runtime_real_flow.cpp`,
  `tests/playthrough/test_playthrough.cpp`, `tests/playthrough/CMakeLists.txt`:
  refreshed pins/cue counts and CLI regex for the F1/F2 tree.
- `tools/parity/p20_agent47_scoring_flow_audit.py`,
  `tests/parity/test_p20_agent47_scoring_flow_audit.py`: P86 pins -> 577 /
  `9f4a407c8322093e`, seed 12345 -> `c8e8f9c22cebcee7`.
- `analysis/gameplay/r15_full_round_trace.txt` regenerated (577 entries,
  34,833 B, sha256 `d92d89a523105622353918d7bce99ae94e63dd6faa4461e3e41b36906379dbb8`).
- `analysis/parity/p20_full_playthrough.trace.jsonl` +
  `analysis/parity/p20_trace_golden.json` regenerated from two byte-identical
  fresh runs (`96f5f5e8...`, golden sha256
  `a1ae7f765a01ca3891fbade939e9e0aa4cd7c0e5a6510bad7a8aca5be939b216`).
- `reports/evidence/fix12/agent25/f1_f2_evidence.json`,
  `p20_f1_f2_summary.json`, `fix12_lifecycle_probe_after_f1_f2.json`.

## Verification

- Build: Release Ninja `C:\dgps4-a25\work\build_fix12_r2` (MinGW gcc/c++),
  `ninja -C ... -j 8` clean.
- `ctest --test-dir C:\dgps4-a25\work\build_fix12_r2 -C Release -j 8`:
  **198/198 tests passed, 0 failed**.
- `dg_gameplay_session_tests.exe`: **40/40 tests passed, 0 failed checks**.
- `dg_gameplay_session_trace.exe full_round --seed 20261229`: 577 entries, 32
  ticks, hash `9f4a407c8322093e`, 581 lines, sha256
  `d92d89a523105622353918d7bce99ae94e63dd6faa4461e3e41b36906379dbb8`. Seed
  12345: 577 entries, hash `c8e8f9c22cebcee7`, sha256
  `4d594249ccdd9bdca164c0b336097058c8c5a7f0fdfbb333a8ebeebeee78dd62`.
  Before F1/F2 the owner tree (`e2019bb3` / a32 refresh baseline) was 568
  entries / `aa251774ca587d40`; F1/F2 replaces the 10-row old T26 block with 19
  rows (+9).
- Independent `agent-23` lifecycle probe (`fix12_lifecycle_probe`, built against
  this tree; output `reports/evidence/fix12/agent25/fix12_lifecycle_probe_after_f1_f2.json`):
  **36 checks, 30 passed, 6 failed** — `f1_f7_bustboth_t27` 6/6 PASS
  (async CS_Battle_Draw once, no restart before completion, no WB_Ending_Kari,
  coin award/HideCoinUI/restart after script_completed),
  `f2_bustbartender_t26` 8/8 PASS, `f2_bustbartender_t26_fam_already_won` 8/8
  PASS (single async CS_EVENT_010_00, MarkFamWon before script, WB_CoinFlip
  shown once, T26 after pump). Remaining 6 failures are outside this slice:
  F5 `f5_gameover` 6/8 (a18/a21) and F7 `f7_ending_01` 2/6 (a60).
- `dg_playthrough.exe --repo-root C:\dgps4-a25\repo`: two fresh runs
  byte-identical: `ok=1 records=748 body_records=746 final_tick=2674
  final_screen=load`, 101,876 B, sha256
  `96f5f5e84a4534cdfc37e82378953ac633a3a5b0434a9ff6112d4f57b93e2d6a`.
  Counters: `session_entries=577`, `session_ticks=32`, `session_trace_hash=9f4a407c8322093e`,
  `script_dispatches=56`, `script_executions=56`, `script_commands_executed=1032`,
  `script_faults=0`, `audio_cue_records=12` (bgm 4 / one-shot 8 / scripts 4),
  `result_status_rows=4`, `search_coins=50`.
- `tools/parity/p20_trace_tool.py validate` PASS, `check-golden` PASS,
  `p20_agent47_scoring_flow_audit.py --trace analysis/parity/p20_full_playthrough.trace.jsonl`
  **79/79 PASS**; `python -m unittest tests.parity.test_p20_agent47_scoring_flow_audit`
  9/9 OK; combined host/reference/agent47 unittest 37 tests OK (skipped=1).
- `tools/parity/fix12_script_command_spec.py --skip-exe`: script_checks=81/81.
- Note on stale pins on the owner tree: `tests/playthrough/CMakeLists.txt` regex
  was `records=735 body_records=733` (pre-a22), now `748/746`.

## Handoff / Next steps

- **Owner agent-31:** cherry-pick the `agent-25/help-fix12` commit on top of
  `e2019bb3` (or merge the branch). F1/F2 is self-contained in
  `src/gameplay/main_game_session.cpp` plus pins/tests. Reconcile with
  `agent-20` R2-3 `ScriptEffect`/`StoryScriptRunner::drain_effects` and
  `agent-60` F7 `CS_Battle_GameOver` handling so ending effects are not
  double-applied; F1/F2 only handle Draw/Win/Event_010 scripts.
- **agent-32 / agent-52 (integrated pin refresh):** exact deltas vs `e2019bb3`:
  r15 trace 577/`9f4a407c8322093e` (seed 12345 577/`c8e8f9c22cebcee7`, golden
  34,833 B sha256 `d92d89a5...`); playthrough 748/746/101,876 B sha256
  `96f5f5e8...` (replaces owner baseline 739/737/100,266 B
  `0ff5ad29...` and a32/a52 741/739/100,664 B `f18f77d0...`); session_entries
  577, trace hash `9f4a407c8322093e`; script_dispatches/executions 56;
  script_commands_executed 1032 (1037 with agent-51 W1 `62699dbe` merged:
  +5 = CS_Battle_Win FamOverkill branches; CS_EVENT_010_00's +2 no longer runs
  in full-round after F2); audio cues 12/4/8/4 (`me002` 0, `bgm130` 1);
  `tests/ps4_app/test_runtime_engine.cpp` pinned 56/1032 (1037 + W1);
  `tests/ps4_app/test_runtime_real_flow.cpp` 577.
- **agent-23 / agent-51 / agent-57 / agent-21 / agent-60:** F1/F2 probe
  expectations now pass on this tree. W1 `62699dbe` (FamOverkill condition_state
  + run_full_round_scenario observer bridge) and a33 `30310232` (OnAborted
  semantics) are separate branches directly on `e2019bb3`; stack both with
  F1/F2 and then refresh pins once (see deltas above).
- **Residual blockers (honest status):** double-award semantics of
  `CS_Battle_Win`/`CS_EVENT_010_00` `AddCoinBattleWin` vs PopCoin `@1646 AddCoin`
  remain BLOCKED on live-original runtime capture (`B_RUNTIME_CAPTURE`,
  `B_BUST_BRANCH`); port implements single award from the decoded command and
  documents this. Live-original capture BLOCKED; PS4 console verification
  PENDING (host/static evidence only).
