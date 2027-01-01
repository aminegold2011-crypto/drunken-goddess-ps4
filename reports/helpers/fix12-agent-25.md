# fix12-agent-25 ΓÇö F1 BustBoth/T27 CS_Battle_Draw coin flow + F2 BustBartender/T26 original result/script order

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
  **36 checks, 30 passed, 6 failed** ΓÇö `f1_f7_bustboth_t27` 6/6 PASS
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

---

# Round 2 (2027-01-01) — fix12 independent helper verification of owner head `af2ddd78` + reviewed closure integration on `agent-25/help-fix12` (code commit `8c854b64`)

## Summary

- **Role:** helper on `fix12` (final integration of fix12a–fix12e for the Drunken
  Goddess Reflux PS4 real port). Not a rubber stamp: I independently verified
  `origin/agent-20/fix12 @ af2ddd78`, compared against the original shipping exe
  (`9c657b78...aa082`, 151,393,064 B), reproduced the still-open defects on the
  owner final tree, and built a reviewed closure integration branch
  `agent-25/help-fix12` (code commit
  `8c854b641c3e3c52cb91d1ac5baef25ca3729456`, linear on top of `af2ddd78`,
  7 commits; the branch tip adds the report/evidence commit on top).
- **Baseline `af2ddd78` (fresh Release Ninja build, exit 0 / 673-673):**
  `ctest` 205/205, session 69/69, pin audit PASS 40 checked/0 stale/3 artifacts,
  p20 770 records / 106,429 B / `a079ce1b...` deterministic + golden PASS,
  reference flow PASS, p07 `--exe` PASS 476/476, par03 boundary 171/171 + 7/7,
  par03 independent exe 216/216, a52 42/42, a53 36/36, a56 26/26, a57 17/17 +
  8/8, a6 93/93, a9 26/26, a19 7 checks/0 mismatches, p20 a47 79/79. **However
  five real final-tree gaps were confirmed on `af2ddd78`** (see Findings):
  IsFamOverkill player-busted gate missing (a16 audit **26/40**, 14 FAIL),
  a28 audit stale (**44/45**), a49 retry ResetProgressForNewGame gating missing
  (**66/69**), a1 T27 restart actor-status reset missing (**22/31**, 9 FAIL),
  a14 persist/int32 fixes, F7 per-launch endings delta, a9/a19 pin registry
  entries, fix12b final tail `2d999c83` and stale docs counts.
- **Closure branch `8c854b64` (rebuilt):** `ctest` 205/205, session 72/72,
  scoring 19/19, event_runtime 98/98, scoring_ui 11/11, RuntimeEngine/agent9
  bridge/agent51 bridge PASS, pin audit PASS **54 checked/0 stale** with
  `--refresh` idempotent (no file changes), a16 audit **40/40**, a28 **45/45**,
  a49 retry **72/72**, a1 **38/38**, a52 42/42, a53 36/36, a56 26/26, a57
  event_ids PASS / branch 17/17 / exe 8/8, a36 PASS, a19 7/0 (hash
  `84d8b725fc947348`), a6 93/93, a9 26/26, a40 `--check` PASS, a49 ending fade
  22/22, a22/a6-state/a22c PASS, p07 OVERALL PASS, par03 171/171+7/7 and
  216/216, script spec 81/81+7/7, condition probe 11/11+7/7, p20 validate/golden
  PASS (`a079ce1b...`, 770 records, byte-identical), p20 a47 79/79, duplicate
  `DG_TEST` guard 143 files/463 tests/0 duplicates PASS, parity unittests 410
  OK (skipped=4) and reference-flow integration 16/16 OK when
  `DG_P20_21_BUILD_DIR` is set. Derived r15/p20 pins are unchanged.
- **Recommendation to owner a20:** integrate `agent-25/help-fix12` (code commit
  `8c854b64`; branch tip adds the report/evidence commit) or the listed
  cherry-picks before `done fix12`, add these items to the
  final report table, and correct the remaining stale wording in
  `reports/tasks/fix12.md` (L94-95/L209) without wiring `ShowLevelUp` /
  `ShowGrowthScreen`. PS4 console/hardware acceptance remains 0/12 PENDING;
  all results here are host-only.

## Findings

### F-A25-1 (CONFIRMED original-vs-port mismatch, fixed on branch): IsFamOverkill player-busted `+0x120` gate missing in `af2ddd78`

- Original exe anchors (independently re-disassembled with capstone 5.0.7):
  `IsFamOverkill 0x144df26b0` reads the Player status object
  (`[subsys+0xb0]->+0x340`) and executes
  `0x144df273c cmp byte ptr [rdx+0x120], 0` -> `0x144df2745 mov dl,1` when
  non-zero, then `0x144df2763 test dl,dl; jne false` rejects the overkill.
  `CalcVictoryCoinReward 0x144ded2b0` calls it at `0x144ded350`, and
  `0x144ded357 je 0x144ded3a1` skips the `+OverkillCoinPerAlcohol*excess` term
  at `0x144ded397` when false.
- Port on `af2ddd78`: `src/gameplay/scoring.cpp` hardcoded
  `status_obj["byte_0x120"] = 0.0` in `evaluate_overkill` and
  `evaluate_victory_coin_reward`, and `CheerState` called `evaluate_overkill`
  before computing `player_busted`. On BustBoth/T27 the port therefore paid
  the overkill bonus for a busted player.
- My baseline run of `tools/gameplay/fix12a_agent16_overkill_busted_audit.py
  --exe <orig> --repo .` on `af2ddd78`: **26/40 checks, 14 FAIL** (original-exe
  anchors 21/21 PASS). Post-fix (`dc2ef13b`): **40/40 PASS**.
  Regression coverage: `fix12a_agent16_is_fam_overkill_excludes_busted_player`
  in `dg_scoring_tests` (19/19), plus session tests
  (`fix12a_bust_both_draw_coin_excludes_overkill_for_busted_player`,
  `fix12a_agent1_bust_both_restart_...`), scoring_ui/event_runtime/runtime_engine
  pass-throughs.

### F-A25-2 (CONFIRMED final-tree gap, fixed on branch): T27 `RestartMainGame` actor-status reset missing

- Original `RestartMainGame 0x144df5ed0` loops both actor slots clearing
  `status.byte[+0x120]=0` (e.g. `0x144df5f36`) and calls
  `0x144dab010(status,0,0)` (`0x144df5f49`) before starting the next phase.
  `af2ddd78` left the pre-restart player/fam bust flags, intoxication and
  overkill mirrors stale after BustBoth T27.
- `tools/gameplay/fix12a_agent1_restart_reset_audit.py --exe <orig> --repo
  <af2 tree>`: **22/31, 9 FAIL** baseline; **38/38 PASS** on the closure tree
  (`840843a1`). Session test count rose 69 -> 72 (a16 + a1 + a49 tests).

### F-A25-3 (CONFIRMED final-tree gap, fixed on branch): `ResetProgressForNewGame` retry-branch gating missing

- Original `0x144e106f0` early-returns for `Blocked`, `PendingToken1b0`,
  `ConsumedContinue` and `RestoredLastBattle` before the new-game rebuild at
  `0x144e10ca9` (`DeleteOldSave 0x144e11540` at `0x144e11135`); only
  `ClearedToNewGame` reaches the rebuild. `af2ddd78` called
  `reset_progress_for_new_game()` unconditionally in the shared `WB_GameOver`
  Retry path.
- Baseline with `tools/parity/fix12_agent49_retry_branch_progress_audit.py
  --exe <orig> --repo-root <af2 tree>` (tool taken from agent-49 `33532a05`):
  **66/69, VERDICT FAIL** (`source.apply_helper_present`,
  `source.rebuild_gate_found`, `source.header_comment_corrected`).
  Post-fix (`6bcefd74`, from agent-2 `dad6dbbf`): **72/72 PASS**, verdict PASS.
  Includes regression test `fix12_agent49_retry_branches_preserve_progress_baseline`.

### F-A25-4 (CONFIRMED missing verified helper fixes on `af2ddd78`, integrated)

- `46104f9e` (agent-14 `5c0b84ec`): SearchRuntime int32 ending-token
  round-trip/dedupe (`AchievedEndingIDs` int32 contract, `parse_int32_token`)
  and persist-failure writeback truthfulness in `RuntimeEngine::launch_gameplay`
  (only report written-back/persisted when `SearchRuntime::persist()` succeeds,
  else fail like `begin_new_game`). Includes bridge tests (`parse_saved_ending_token`
  int32 cases) and updated a52 audit; `dg_fix12_agent9_saved_progress_bridge_tests`
  all passed, a52 audit **42/42**.

### F-A25-5 (CONFIRMED defect, fixed on branch): F7 `RuntimeEngineStatus.gameplay_endings_recorded` was a lifetime counter

- `7ab3e29d` (agent-2 `bf01ef18`) snapshots `new_endings_recorded()` before
  `launch_gameplay` and reports the per-launch delta + regression test in
  `tests/ps4_app/test_runtime_engine.cpp`. Observed output of
  `dg_ps4_runtime_engine_tests`: `second launch gameplay_endings_recorded=0`,
  `third launch gameplay_endings_recorded=0`, PASS.

### F-A25-6 (CONFIRMED stale audit tool, fixed): a28 abort-callback audit 44/45 on final tree

- `tools/gameplay/fix12a_agent28_abort_callback_audit.py` expected the old
  5-arg `CS_Battle_GameOver` call, but merged fix12b F5 passes explicit
  `on_failed=on_done` (6 args), matching original Kismet all-callbacks->@508.
- Baseline: `44/45 checks passed` (FAIL `gameover_callbacks_shared_completion`).
  Post-fix (`d7a83f90`, from agent-6 `6c9f9af7`): **45/45 PASS**; adds
  `tests/parity/test_fix12a_agent28_abort_callback_audit_final.py` (3 tests).

### F-A25-7 (CONFIRMED missing tail, integrated): fix12b tip `2d999c83` absent from `af2ddd78`

- `af2ddd78` had the older fix12b report and no
  `tools/gameplay/check_duplicate_dg_tests.py`. `8c854b64` takes exactly
  `reports/tasks/fix12b.md` + `tools/gameplay/check_duplicate_dg_tests.py` from
  `2d999c83` (not the stale docs row from that branch's history). Guard on the
  closure tree: `files_scanned=143 total_tests=463 distinct_names=463 duplicates=0`,
  `RESULT PASS` (exit 0).

### F-A25-8 (CONFIRMED pin-registry gap, fixed): a9/a19 trace-hash literals not refreshed by pin audit

- `af2ddd78` pin audit PASS 40 checked/0 stale, but 11 a9/a19 literals in
  `tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp` (598/`84d8b725fc947348`
  etc.), `tools/parity/fix12_agent9_save_load_f2_f7_audit.py` and
  `tests/parity/test_fix12a_agent19_result_command_audit.py` were not in the
  refresh registry (values matched at baseline). `8c854b64` applies the a28 r4
  registry hunk (from `225a358f`); post-fix **54 checked, 0 stale/missing**,
  3 artifacts OK, `p20 deterministic=True`. `--refresh` exits 0 and leaves
  `git status --short` and `git diff --stat` empty (idempotent). Derived pins
  remain r15 598/153/`84d8b725fc947348`, seed12345 598/153/`e8295db5d337a882`,
  p20 770/768/106,429 B/`a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`.

### F-A25-9 (CONFIRMED doc count mismatch, fixed): `docs/parity_playthrough.md` composition table stale

- Lines 32-38 claimed `769` records = header + `767` body with `event` 595;
  actual committed trace (`analysis/parity/p20_full_playthrough.trace.jsonl`,
  re-counted with Python) is `770` records = header + `768` body + summary,
  `event` 596. `8c854b64` corrects those counts only (pins elsewhere in the doc
  already matched final 598/`84d8b725`/p20 770).

### F-A25-10 (REPORT TRUTH, handed off — not edited by helper): `reports/tasks/fix12.md` stale wording and missing items

- L94-95 and L209 still say `growth_is_level_up_only` has no production writer /
  `ShowGrowthScreen` unhandled / "wire `ShowGrowthScreen` /
  `growth_is_level_up_only`". Corrected fix12b evidence (`reports/tasks/fix12b.md`
  L191-230, from `2d999c83`): **do NOT wire** `ShowLevelUp` into
  `ctx.growth_is_level_up_only`; `SetLevelUpOnly 0x144e65f50`, fresh
  `WB_GameOver_C` at GameOver `@508` (CDO default false), decoded
  `CS_Battle_GameOver` has no `ShowLevelUp`/`ShowGrowthScreen`; a45/a42 differ
  statically on helper `0x144d61c90` (needs runtime breakpoint trace at
  `0x144d61c90`, `0x144e65f50`, `0x144e65e80`). `ShowGrowthScreen` (8 scripts)
  and `ShowGrowthScreenLeftOnly` (2) are decoded/recorded, not applied as widget
  effects; the latter body remains blocked.
- `fix12.md` F1/F2 rows do not record the IsFamOverkill player-busted gate
  (F-A25-1) or the other helper fixes; owner a20 should add them and update the
  Independent helper re-verification section. I did not edit another agent's
  report; proposed corrections are in
  `reports/evidence/fix12/agent-25/owner_report_truth_notes.md`.

### F-A25-11 (peer handoff, not fully re-verified by me): P95-05 stale gate bundle

- Peer agent-10 reported (chat 2027-01-01) that the committed p95 final gate
  bundle is stale (`final_verdict.json` 2026-12-30 p85 `df88f5dd`, components
  from `4bf6eace`, p29 FAIL superseded by fresh PASS_WITH_PENDING, p28
  literal-token false negative; canonical PKG `c1d9a22a` / ELF `a1b86d9f`).
  I verified locally only that p91 `6d4211a` and p95 head `5ad3c14a` are
  ancestors of `af2ddd78` (`git merge-base --is-ancestor` exit 0) and that
  `reports/tasks/p95.md` exists; the gate bundle itself is not in this branch.
  P95 owners a2/a51 should regenerate it on the actual final tree.

## Changes

All work is committed on `agent-25/help-fix12` (based directly on
`af2ddd78`; linear, 29 files changed vs owner head):

| Commit | Source | What |
| --- | --- | --- |
| `dc2ef13b` | `1dda000e` (a16 `1a51af47`) | IsFamOverkill player-busted `+0x120` gate through condition_providers/event_router/scoring/scoring_ui/main_game_session/runtime_engine + tests + `tools/gameplay/fix12a_agent16_overkill_busted_audit.py` + a16 evidence/report |
| `840843a1` | `95606468` (agent-1) | T27 RestartMainGame actor-status reset + regression test + `tools/gameplay/fix12a_agent1_restart_reset_audit.py` + evidence/report |
| `46104f9e` | `5c0b84ec` (agent-14) | SearchRuntime int32 ending tokens + persist-failure writeback truthfulness + bridge tests + a52 audit update |
| `6bcefd74` | `dad6dbbf` (agent-2 r5, from agent-49 `33532a05`) | Retry progress-reset gating (`apply_retry_save_state`, `rebuild_progress` gate, `mark_fam_won` after Challenge) + regression test (test conflict resolved keeping both a1 and a49 tests) |
| `7ab3e29d` | `bf01ef18` (agent-2 r5) | F7 per-launch `gameplay_endings_recorded` delta + regression test |
| `d7a83f90` | `6c9f9af7` (agent-6 r2) | a28 abort audit 6-arg GameOver fix + 3 parity tests + evidence/report |
| `8c854b64` | agent-25 own | pin registry hunk from a28 r4 `225a358f`, a49 retry audit tool from `33532a05`, fix12b tail `2d999c83` (dup-DG guard + corrected fix12b.md), `docs/parity_playthrough.md` composition counts (770/768/event 596), evidence dir + this report |

No production source was modified by agent-25 itself; the product fixes are
the reviewed, independently tested peer commits above. Evidence committed under
`reports/evidence/fix12/agent-25/` (README index, baseline/post outputs,
`summary.json`, `owner_report_truth_notes.md`, `refresh_idempotent.txt`,
original-exe disassembly excerpts).

## Verification

Environment: Windows RDP a25, original cache extracted via
`python bin\ps4-fetch.py ensure`
(`C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`),
`pip install capstone pefile pytest` (capstone 5.0.7, pefile 2024.8.26,
pytest 9.2.0). Fresh Release Ninja build tree
`C:\dgps4-a25\work\build_fix12_final_a25` from detached worktree
`C:\dgps4-a25\work\wt_fix12_final_a25`; baseline full build at `af2ddd78`
exit 0 (673/673), closure incremental rebuild on `8c854b64` exit 0 (82 steps,
log `work\build_fix12_final_a25_closure.log`).

Commands run (all from worktree root unless noted; outputs saved in
`reports/evidence/fix12/agent-25/`):

- Build/ctest: `ninja -j 8` -> exit 0; `ctest --output-on-failure -j 8` ->
  `100% tests passed, 0 tests failed out of 205`.
- Direct test executables (in `build\bin`):
  `dg_gameplay_session_tests.exe` 72/72; `dg_scoring_tests.exe` 19/19;
  `dg_event_runtime_tests.exe` 98/98; `dg_scoring_ui_tests.exe` 11/11;
  `dg_ps4_runtime_engine_tests.exe` PASS (prints second/third launch
  `gameplay_endings_recorded=0`); `dg_fix12_agent9_saved_progress_bridge_tests.exe`
  all passed; `dg_fix12_agent51_overkill_bridge_tests.exe` PASS.
- `python tools\gameplay\check_duplicate_dg_tests.py` ->
  `files_scanned=143 total_tests=463 distinct_names=463 duplicates=0`, PASS.
- `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir
  C:\dgps4-a25\work\build_fix12_final_a25` -> verdict PASS, `pins: 54 checked,
  0 stale/missing`, artifacts OK, p20 deterministic=True; then `--refresh` in
  `C:\dgps4-a25\repo` -> exit 0, clean git status/diff (idempotent).
- Original-exe audits with `--exe <orig>`:
  a16 overkill `40/40` (baseline 26/40); a28 `45/45` (baseline 44/45); a49
  retry `72/72` PASS (baseline 66/69 FAIL); a1 restart reset `38/38` (baseline
  22/31 FAIL); a52 polarity bridge `42/42` (with `--original-root
  C:\dgps4-cache\original`); a53 F2 36/36 skipped=0; a56 26/26; a57 event ids
  PASS / overkill branch 17/17 PASS / overkill exe 8/8 PASS; a36 PASS; a19
  7 checks 0 mismatches (trace hash `84d8b725fc947348`); a6 93/93; a9 26/26;
  a40 `--check reports\evidence\fix12\agent-40\retry_writers_probe.json` CHECK
  PASS (canonical `bf93827b...`); a49 ending fade 22/22; a22 PASS; a6 retry
  state probe PASS; a22c witness ledger PASS; p07 `--exe` OVERALL PASS
  (476/476 vectors, 111/111 constants, 88/88 + 14/14 exe); script spec 81/81 +
  7/7; condition probe 11/11 + 7/7; p20 a47 79/79.
- Static checks: `par03_boundary_audit.py --harness
  build\bin\dg_p16_agent5_scoring_conformance.exe` -> 171/171 + 7/7
  BOUNDARY_PASS; `par03_independent_exe_audit.py --exe <orig> --candidate-root .
  --data-dir analysis\gameplay\extracted\data` -> 216/216 PASS.
- p20: `p20_trace_tool.py validate --trace
  analysis\parity\p20_full_playthrough.trace.jsonl --json --out ...` -> 9 checks
  PASS, 770 records; `check-golden --trace ... --golden
  analysis\parity\p20_trace_golden.json` -> PASS, identical bytes/sha
  `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`,
  106,429 B.
- Python parity tests: `python -m unittest discover -s tests\parity -p
  "test_*.py"` -> **Ran 410 tests, OK (skipped=4)** (default run skips
  reference-flow integration because no build dir is discovered); with
  `DG_P20_21_BUILD_DIR=C:\dgps4-a25\work\build_fix12_final_a25` and MinGW on
  PATH: `python -m unittest tests.parity.test_p20_agent21_reference_flow -v` ->
  **Ran 16 tests, OK** (two fresh runs byte-identical, oracle/scoring/save-load
  roundtrip).
- Baseline vs post evidence files: `baseline_pins.txt`,
  `baseline_a16_overkill_audit.txt`, `baseline_a28_abort_audit.txt`,
  `baseline_a49_retry_audit.txt`, `baseline_a1_restart_reset_audit.txt` vs
  `post_*.txt` (see `reports/evidence/fix12/agent-25/README.md`).

Notes / limitations:

- Host-only verification; **PS4 hardware/console acceptance remains 0/12
  PENDING** (no console run on this RDP), and original-exe verification is
  static disassembly/bytes anchors + host runtime behavior, not a live
  original-game capture. `B_RUNTIME_CAPTURE`, `B_RETRY_OPTION_BYTES`,
  `B_BP_BYTECODE`, `B_SHOW_GROWTH_LEFT` remain open residuals.
- A fresh RDP without `capstone`/`pefile` fails/skips exe-dependent audit tools
  (e.g. `fix12_agent57_overkill_exe_audit.py` imports capstone; agent-6 also
  noted `test_fix12_agent40_retry_writers_probe` skipping writer scan without
  capstone when the original exe is cached). `pip install capstone pefile`
  resolves it.
- The p20 reference-flow integration tests require `DG_P20_21_BUILD_DIR`
  pointing at the build tree; otherwise they skip explicitly.

## Handoff / Next steps

1. **Owner a20 (fix12):** merge/cherry-pick `agent-25/help-fix12` (code commit
   `8c854b64`, linear on `af2ddd78`; branch tip adds the report/evidence commit;
   if `agent-20/fix12` is still at `af2ddd78` it is a clean fast-forward/merge). Minimum set if selecting individually:
   `dc2ef13b`, `840843a1`, `46104f9e`, `6bcefd74`, `7ab3e29d`, `d7a83f90`,
   `8c854b64`. Then rerun `ctest`, pin audit, a16/a28/a49/a1 audits and update
   the F-table / helper verification section in `reports/tasks/fix12.md`.
2. **Owner a20 (report truth):** correct `reports/tasks/fix12.md` L94-95/L209
   stale `ShowGrowthScreen` / `growth_is_level_up_only` wording using
   `reports/tasks/fix12b.md` L191-230 (do NOT wire `ShowLevelUp`); record the
   IsFamOverkill player-busted gate and other closure fixes; keep PS4 0/12 and
   B_* residuals PENDING/honest.
3. **P95 owners a2/a51:** address peer agent-10's P95-05 finding (stale committed
   p95 gate bundle; regenerate on actual final tree with fixed p28 check, keep
   canonical artifact `c1d9a22a`/`a1b86d9f`, label the old bundle a snapshot).
4. **Blocked / console:** PS4 console/hardware acceptance (0/12) and live
   original capture remain pending; schedule on hardware when available. No
   unchecked code fixes are known on the closure tree beyond the residual
   blockers above.
