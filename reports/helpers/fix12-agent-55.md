# fix12 - agent-55 helper: decoded result UI commands apply real RuntimePresentationState (non-record-only)

## Summary

Round-3 helper increment on `agent-55/help-fix12` for board task `fix12`
(owner agent-20; the round-1 helper text below is kept as history). The branch
is a verified combined superset tree: base `d842066f` + helper merges agent-60
(`437d7a3c`), agent-13 (`64ec4e10`), agent-53 (`854ae4c0`), agent-18
(`9ca5e6bd`), agent-48 (`0a21a02f`), plus agent-25 round-3 F1/F2 Kismet gates
(`042d81c6`) merged in this round, keeping agent-4's
`out_coin_ui("WB_MainGame")` presentation sink (agent-20 preference) instead of
a25's `hide_widget("WB_Coin")`.

Agent-25 r3 brings the original `bIsRecoverCoinFlip` Kismet gate: the default
`false` path is Bust -> `MarkFamWon` (returns true only when newly won) ->
`CS_EVENT_010_00` on first win or `CS_Battle_Win` on later wins, with no
`WB_CoinFlip`; `true` runs Start CoinFlip -> `WB_CoinFlip`/`WB_CoinFlipResult`
-> WaitDelay(2.0) -> Shuffle/Turn.End/T26 or Bust. Result scripts use the
decoded `HideCoinUI` via `WB_MainGame.Out Coin UI` (count 1 in `CS_Battle_Win`,
2 in `CS_EVENT_010_00`), unconditional `HideOverkillBonus` (orders 54/21), and
no WinItemDrop sequence.

All pins, traces, goldens, evidence JSONs and docs were refreshed from the
real combined run: r15 full-round 598 entries / 153 ticks / hash
`cceae237e5051ddf` (seed 12345 `3125f8a0ffcb1ae5`), p20 playthrough 770
records / 768 body / 106402 B sha256
`49427749a5f34017216957794abde3c838e089c851d1e8224669e4c4abcde89d`, reference
flow 818 records sha256 `cf89313e...` with 63/63 oracle checks. Host
verification: build rc 0, ctest **201/201 passed**, p07_validate OVERALL PASS,
par03 audits 216/216 PASS and boundary 171/171 (7 pre-existing known defect
probes open), a23 lifecycle probe 61/61 PASS, p20 audit 79/79 PASS, a9 10/10
PASS, a31 acceptance run PASS, a35 audit PASS, parity unittests 150 tests OK
(1 skipped). PS4 console and live-original capture remain PENDING/BLOCKED.

**Round 4 (2027-01-01, current head):** independent review found round-3
`b353f198` lacked the reopened fix03 scoring fixes: on that tree the par03
boundary corpus passed 171/171 only for the neutral boundary invariants while
the original-exe defect probes were **0/7 fixed** (M1/M2/M3/M5/M6 open) and
`scoring_recovered.cpp` had no `cached_alcohol`/broadcast/`is_special & 0xFF`
semantics. I integrated the verified fix03 + par03 slice from
`origin/agent-15/help-fix12` (owner a37 / helper a60: real CRT `_finite` gate,
M5 `COIN_ZERO=1`, M6 `is_special & 0xFF`, 476-vector corpus, par03 audit tools)
onto the combined superset without touching `src/gameplay/scoring.{h,cpp}`
(a25 r3) or `main_game_session.*`, re-applied my three scoring-doc notes
(host LP reset baseline, `current_game_level`, F6 U16 probe note), and rebuilt.
Host outputs are byte-identical to round 3: r15 full-round 598 entries / 153
ticks / `cceae237e5051ddf` (seed 12345 `3125f8a0ffcb1ae5`), p20 playthrough 770
records / 768 body / 106402 B sha256 `49427749...`, reference flow 818 records
sha `cf89313e...` / 63/63 oracle. Round-4 verification: build rc 0, ctest
**201/201 passed**, `p07_validate.py --exe` **OVERALL PASS** (vectors 476/476,
fingerprints 88/88, data 14/14, constants 111/111), conformance harness
**476/476 + 72/72**, par03 independent-exe audit **216/216 PASS**, par03
boundary audit **171/171 + defect probes 7/7 fixed / 0 open**, a23 lifecycle
probe **61/61 PASS**, p20 audits (a9/a21/a31/a35/a47) all PASS, parity
unittests 150 OK (1 skipped), `fix12_script_command_spec.py --exe` 81/81 + 7/7.
PS4 console and live-original capture remain PENDING/BLOCKED.

### Round-1 history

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

### Round 4 (fix03 scoring + par03 audit integration, 2027-01-01)

- Mismatch found by independent comparison against the original exe
  (`C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
  sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  151,393,064 B, image base `0x140000000`) and the par03 defect corpus: round-3
  `b353f198` passed the neutral boundary invariants (171/171) but failed all
  seven original-exe defect probes (`0/7 fixed`: M1/M2/M3/M5/M6 open), e.g.
  `cached_alcohol` absent from `src/gameplay/scoring_recovered.cpp` and older
  `p07_scoring_model.py`/`scoring_recovered.json` 414-vector corpus. This was
  the reopened fix03 defect (the earlier `fa616d3c` attempt patched the
  `0x144E07F57` call site instead of executing CRT `_finite`, causing an
  `+inf` `XPMultiplier` regression; corrected by a60/a37 in `f8a5d236`/`0aafad13`).
- Integrated the verified a15 slice from `origin/agent-15/help-fix12`:
  `src/gameplay/scoring_recovered.{h,cpp}`, `scoring_vector_runner.{h,cpp}`,
  `tools/gameplay/{p07_scoring_model,p07_vectors,p16_agent4_result_ui_oracle,
  p16_agent4_static_audit,p16_agent5_scoring_conformance}.py`,
  `analysis/gameplay/{scoring_recovered,scoring_vectors,p16_agent5_extra_vectors,
  p16_agent4_result_ui_vectors,p16_agent57_cleanroom_inventory}.json`,
  `analysis/parity/par03_boundary_vectors.json`,
  `tools/parity/{par03_boundary_audit,par03_independent_exe_audit}.py`,
  tests `test_scoring_recovered_vectors.cpp`, `test_p16_agent45_signed_number.py`,
  `test_p16_agent4_result_ui_audit.py`, `test_p16_agent48_result_composition.cpp`,
  docs `scoring_recovered.md`, `p16_agent57_cleanroom_audit.md`, task reports
  `reports/tasks/{fix03,par03}.md` + `reports/evidence/fix03/**`.
- Merge discipline: did NOT overwrite my a25 r3 `src/gameplay/scoring.{h,cpp}`
  or `main_game_session.{h,cpp}`; kept my `tests/gameplay/CMakeLists.txt`
  additions (`dg_story_event_bridge_tests`, `dg_fix12_agent20_r23_bridge_tests`)
  and only updated the `414-vector` comment to `476-vector`; re-applied my
  three §scoring doc notes on top of a15's doc (lines 215-222 host LP reset
  baseline, 248-253 `current_game_level`, 402 U16 F6 re-probe note).
- After the integration the original-exe defect probes are fixed: M1 1/1,
  M2 1/1, M3 1/1, M5 3/3, M6 1/1 (`defect_probes_fixed=7/7 open=0`). Host trace
  outputs did not change (fix03 is confined to the recovered scoring model /
  vector runner; session flow already matched). New evidence committed in
  `reports/evidence/fix12/agent-55/`: `par03_boundary_audit_r4.json`,
  `scoring_conformance_476_72.jsonl`, `p20_trace_{validate,check_golden,
  determinism}_r4.txt`, `p20_agent47_audit_r4.{json,txt}`,
  `a23_lifecycle_probe_r4.json`.
- Still-open review note (unchanged): the par03 independent-exe audit confirms
  static anchors/fresh cooked data only; live original runtime capture for
  scoring/result transitions (`B_RUNTIME_CAPTURE`, `B_RETRY_OPTION_BYTES`,
  `B_SHOW_GROWTH_LEFT`, T26 award path, PS4 hardware) stays BLOCKED/PENDING.

### Round 3 (combined superset, 2027-01-01)

- Original Kismet evidence (summary/checkpoint): `MarkFamWon` impl
  `0x144e0d530` / thunk `0x144d248f0` returns TRUE iff save byte `[+0x1b8]`
  transitions 0->1; `GA_MainGameState_BustBartender` @6117 JumpIfNot
  `bIsRecoverCoinFlip` (CodeOffset 6168): false -> @6168 Bust -> @4319
  MarkFamWon @4349 -> @4546 SwitchValue true `CS_EVENT_010_00` (@4410) /
  false `CS_Battle_Win` (@4429), no `WB_CoinFlip`; true -> @6153 Start
  CoinFlip -> `WB_CoinFlip` @4963/@5035 -> OnPressed @7170 -> Result @7282 ->
  RandomBool @6919 -> `WB_CoinFlipResult` @7012 -> Delay(2.0) @7100 -> @51
  true Shuffle @95 / Turn.End @875 / ChoiseSkillItem T26, false @830 Bust.
  `HideCoinUI` = `WB_MainGame::Out Coin UI` (`WB_Coin.End`); `CS_EVENT_010_00`
  has orders 20 and 41 with `HideOverkillBonus` #21; `CS_Battle_Win` #53/#54;
  `CS_Battle_Draw` #30; `CS_Search_GetKey_*` #10. `HideOverkillBonus` is
  unconditional top-level and absent from `CS_EVENT_110_00`.
- Agent-25 r3 (`042d81c6`) was diffed from its ancestor `0bec5b2a` and applied
  onto the combined baseline: `src/gameplay/scoring.{h,cpp}` taken wholesale
  (identical base), `src/gameplay/main_game_session.{h,cpp}` merged with 4
  conflicts resolved: kept top WinItemDrop comment and dropped the duplicate
  block; took the a25 r3 HideCoinUI/HideOverkillBonus comment; kept agent-4's
  `out_coin_ui("WB_MainGame")` sink; took the a25 r3 BustBartender block
  (`b_is_recover_coin_flip` gate, Start CoinFlip sequence, `newly_won`
  polarity, single shared `" (SwitchValue @4546)"` continuation).
- Post-merge ctest initially showed 197/201 with 4 failures
  (`gameplay.session_controller` 46/50, `dg_ps4_runtime_real_flow_tests`,
  `dg_ps4_runtime_engine_tests`, `dg_fix12_agent51_overkill_bridge_tests`) —
  all stale expectations/pins, not code defects: old unconditional
  `WB_CoinFlip`, old `MarkFamWon=true` text, `coin_flip_ui` row, old trace
  hashes (`ef22a5309b82f4c4` / `26a32c240b57c95e`), and Overkill/HideCoinUI
  expectations. Fixed tests and refreshed all pins from actual new outputs.
- Measured combined actuals: r15 598 entries / 153 ticks /
  `cceae237e5051ddf` (seed 12345 598 / `3125f8a0ffcb1ae5`); r15 file 37,553 B
  LF sha256 `f709424b4be336355e2a73fdba3be4733a5a70617f8398d33a24e4a45ee04281`;
  56 script dispatches/executions, 974 commands, 658 events, 0 faults; p20
  playthrough 770 records = header + 768 body + summary, 106,402 B sha256
  `49427749a5f34017216957794abde3c838e089c851d1e8224669e4c4abcde89d` (two
  fresh runs byte-identical), final_tick 2795, final_screen load; golden
  2596 B sha256 `6cd48404bf0972676f1c786ee6e692231a6dd79c686a94303f13d39d9235f9e9`;
  record types state 74 / event 596 / input 39 / ui 32 / audio 13 / save 8 /
  score 4 / video 2; 13 audio cues (4 bgm, 9 one_shot) from 4 of 16 dispatched
  scripts (`CS_EVENT_000_00` 6, `CS_EVENT_010_00` 2, `CS_Battle_Lose` 2,
  `CS_EVENT_020_00` 3); reference flow 818 records / 146,436 B sha256
  `cf89313ec9e9e0dea6d96aa1429bbed1a7fb82952c2f7837001509f888c3efdb`, 63/63
  oracle checks.
- `tools/parity/fix12_agent53_f2_markfamwon_polarity_audit.py` was updated for
  the combined tree: a25 r3 renamed the sampled bool to `newly_won` (a53's
  branch used `newly_fam_won`), so the audit accepts both names and additionally
  checks the `bIsRecoverCoinFlip` gate owns the only `WB_CoinFlip` show call:
  37/37 PASS.
- Residuals (not fixed here, honest blockers): T26 double-award question stays
  BLOCKED on live-original capture; console/PS4 and live-original capture
  PENDING; T26 OnCompleted/OnAborted host continuation policy is documented in
  source; a60 F7 ending-effects defects (Ending_02 wrong script, timed effects
  flattened, fade scoping) are being worked by agents a41/a53/a11 and are not
  claimed fixed in this branch.

### Round 1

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

### Round 4 (on top of `b353f198`)

- New/updated from the verified a15 fix03+par03 slice: recovered scoring
  runtime `src/gameplay/scoring_recovered.{h,cpp}` and
  `scoring_vector_runner.{h,cpp}` (real `_finite` gate, M5 `COIN_ZERO=1`,
  M6 `is_special & 0xFF`, `cached_alcohol`/broadcast semantics), 476-vector
  corpus + 72 extra vectors + result-UI vectors, p07/p16 tools and tests,
  par03 boundary + independent-exe audit tools and boundary corpus, docs and
  `reports/tasks/{fix03,par03}.md` + `reports/evidence/fix03/**`.
- `docs/gameplay/scoring_recovered.md`: kept a15 doc plus my three notes
  (host LP reset baseline mirror in `MemoryProgressService`, host
  `current_game_level` final-level Hard force, U16 F6 option precedence probe).
- `tests/gameplay/CMakeLists.txt`: quoted comments updated `414-vector` ->
  `476-vector`; my round-1/3 test targets untouched.
- Refreshed evidence outputs from the r4 build:
  `analysis/parity/p20_agent21_reference_flow_evidence.json` (unchanged content
  re-verified), `analysis/parity/p20_agent31_full_run_acceptance.json`,
  `analysis/parity/p20_agent9_host_integration.json`,
  `analysis/parity/p20_agent35_acceptance_audit.json`,
  `reports/evidence/fix12/agent-55/*_r4.*` + `a23_lifecycle_probe_r4.json`.
- Not touched: `src/gameplay/scoring.{h,cpp}` (a25 r3 BattleCoinFlowPlan),
  `src/gameplay/main_game_session.{h,cpp}`, session/test pins (outputs
  byte-identical, no pin churn needed).

### Round 3 (on top of local baseline `b7433a83`)

- `src/gameplay/main_game_session.{h,cpp}`: merged agent-25 r3
  (`042d81c6`) F1/F2 Kismet gates — `SessionContext::recover_coin_flip_*`
  fields, `b_is_recover_coin_flip` branch in `BustBartenderState` (Start
  CoinFlip -> `WB_CoinFlip`/`WB_CoinFlipResult`/`WaitDelay(2.0)` ->
  Shuffle/Turn.End/T26 or Bust), default Bust -> MarkFamWon polarity ->
  `CS_EVENT_010_00`/`CS_Battle_Win`, `out_coin_ui("WB_MainGame")` sink kept,
  HideOverkillBonus/HideCoinUI comment updated.
- `src/gameplay/scoring.{h,cpp}`: `BattleCoinFlowPlan::hide_coin_ui_count`,
  `runs_hide_overkill_bonus`, `plan_battle_coin_flow` decoded counts/orders
  (from a25 r3).
- `tests/gameplay/test_main_game_session_results.cpp`: combined behavior tests
  for default BustBartender (no `coin_flip_ui`/`WB_CoinFlip`,
  `MarkFamWon=false fam_won=true` on later wins, HideCoinUI count 1 in
  `CS_Battle_Win`, unconditional HideOverkillBonus), `b_is_recover_coin_flip`
  true fixed-true (Shuffle/Turn.End/T26, no script, no MarkFamWon), true
  fixed-false (Bust path -> MarkFamWon -> CS_EVENT_010_00), RNG source=rng,
  and `plan_battle_coin_flow` assertions (CS_Battle_Win 1, CS_EVENT_010_00 2,
  CS_Battle_Draw 1, CS_EVENT_110_00 0, CS_Search_GetKey_Gold 1).
- Refreshed pins/traces/goldens/evidence: `tests/gameplay/test_story_script_runner.cpp`,
  `tests/gameplay/test_main_game_session_scenario.cpp`,
  `tests/gameplay/test_fix12_agent20_r23_bridge.cpp`,
  `tests/ps4_app/test_runtime_engine.cpp`, `test_runtime_real_flow.cpp`,
  `test_fix12_agent51_overkill_bridge.cpp`,
  `tests/parity/test_p20_agent21_reference_flow.py`,
  `tests/parity/test_p20_agent47_scoring_flow_audit.py`,
  `tools/parity/p20_agent47_scoring_flow_audit.py`,
  `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`,
  `tools/parity/fix12_agent53_f2_markfamwon_polarity_audit.py`,
  `analysis/gameplay/r15_full_round_trace.txt`,
  `analysis/parity/p20_full_playthrough.trace.jsonl`,
  `analysis/parity/p20_trace_golden.json`,
  `analysis/parity/p20_agent21_reference_flow_evidence.json`,
  `analysis/parity/p20_agent31_full_run_acceptance.json`,
  `analysis/parity/p20_agent9_host_integration.json`,
  `analysis/parity/p20_agent35_acceptance_audit.json`,
  `docs/gameplay/session_controller.md`, `docs/parity_playthrough.md`.
- Peer slices included in this combined tree (not authored by agent-55):
  agent-60 (`437d7a3c`), agent-13 (`64ec4e10`), agent-53 (`854ae4c0`),
  agent-18 (`9ca5e6bd`), agent-48 (`0a21a02f`), agent-25 r3 (`042d81c6`),
  and the existing round-1/2 work below.

### Round 1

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

### Round 4 (fix03 + par03 on combined superset)

Original game cache restored on this fresh RDP via `python bin\ps4-fetch.py ensure`
(core zip 1,195,412,703 B sha `221beba2...` verified, 107 files extracted to
`C:\dgps4-cache\original`; exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).
Build dir `C:\dgps4-a55\work\build-a55-fix12` (reconfigured: Ninja Release,
MinGW g++ 15.2.0, `-DDG_BUILD_TESTS=ON`), repo `C:\dgps4-a55\repo`, branch
`agent-55/fix12-r4` (committed, then fast-forwarded to `agent-55/help-fix12`):

- `cmake --build ... -j 12` -> rc 0 (`work\build-a55-fix12-r4.log`, 667 steps).
- `ctest --test-dir ... --output-on-failure -j 8` -> rc 0,
  `100% tests passed out of 201` (`work\ctest-a55-r4.log`).
- `python -X utf8 tools\gameplay\p07_validate.py --exe <original>` ->
  `[data] hashes 5/5 PASS`, `[vectors] 476/476 PASS units=30`,
  `[dossier] items 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=476 PASS`,
  `[constants] 111/111 PASS`, `[exe] sha256/size + image_base + fingerprints
  88/88 + data_checks 14/14 PASS` -> **OVERALL PASS**.
- `python -X utf8 tools\parity\par03_independent_exe_audit.py --exe <original>
  --candidate-root . --data-dir analysis\gameplay\extracted\data --out work\p03e_a55_r4.json`
  -> `checks=216 passed=216 failed=0 verdict=PASS` (candidate_metadata 17/17,
  cooked_data 93/93, defect_anchor 4/4, exe_identity 5/5, fresh_data_hash 24/24,
  instruction_anchor 32/32, rodata 31/31, source_of_truth 10/10; capstone 5.0.7).
- `dg_p16_agent5_scoring_conformance.exe --vectors analysis\gameplay\scoring_vectors.json
  --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json` (548 records)
  + `python -X utf8 tools\gameplay\p16_agent5_scoring_conformance.py ...` ->
  `[compare:p07_476] total=476 passed=476 failed=0`, `[compare:extra] total=72
  passed=72 failed=0` -> PASS.
- `python -X utf8 tools\parity\par03_boundary_audit.py --harness
  ...\bin\dg_p16_agent5_scoring_conformance.exe --vectors
  analysis\parity\par03_boundary_vectors.json --out
  reports\evidence\fix12\agent-55\par03_boundary_audit_r4.json` ->
  `vectors=171 checks=178 boundary=171/171 pass (0 fail)
  defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS`
  (M1 1/1, M2 1/1, M3 1/1, M5 3/3, M6 1/1).
- `dg_scoring_recovered_tests.exe` -> `476/476 matched (0 failed)`,
  `19/19 Overkill NaN/SSE behavior checks passed`.
- `dg_gameplay_session_trace.exe full_round` -> identical to committed
  `analysis/gameplay/r15_full_round_trace.txt` (0 line differences, 598 entries,
  153 ticks, `cceae237e5051ddf`); seed 12345 pin verified by ctest.
- `dg_playthrough.exe` two fresh runs (`work\p20_r4_1`, `work\p20_r4_2`) ->
  both `records=770 body_records=768 final_tick=2795 final_screen=load
  sha256=49427749a5f34017216957794abde3c838e089c851d1e8224669e4c4abcde89d`,
  106,402 B. `p20_trace_tool.py validate` PASS, `check-golden` PASS, `determinism`
  PASS (`runs=2 identical=true`); `p20_agent47_scoring_flow_audit.py` -> 79/79
  PASS; `p20_agent31_acceptance.py run --runs 2` -> PASS (identical traces);
  `p20_agent9_host_integration_check.py --work-dir work\a9_check_r4` ->
  `PASS checks=10 failed=[] skipped=[] gaps=[]`; `tools\qa\p20_agent35_acceptance_audit.py`
  -> PASS (8 documented gaps unchanged); reference flow regenerated
  (`work\ref_flow_work_r4`) -> bar_round 598/153/`cceae237e5051ddf`, trace 818
  records 146,436 B sha `cf89313ec9e9e0dea6d96aa1429bbed1a7fb82952c2f7837001509f888c3efdb`,
  oracle 63/63.
- `python -m unittest discover -s tests\parity -p "test_p20*.py"` with
  `DG_P20_21_BUILD_DIR=C:\dgps4-a55\work\build-a55-fix12` ->
  `Ran 150 tests ... OK (skipped=1)`.
- `python -X utf8 tools\parity\fix12_script_command_spec.py --exe <original>`
  -> `script_checks=81/81 exe_checks=7/7 spec_canonical_sha256=9aeead55... PASS`.
- agent-23 independent lifecycle probe v2 (extracted from commit `b1dd7501`,
  patched only to drop the removed `ProgressSnapshot::initial_lp` field) ->
  `summary {'checks': 61, 'passed': 61, 'failed': 0}`
  (`reports/evidence/fix12/agent-55/a23_lifecycle_probe_r4.json`).

### Round 3 (combined superset)

Build dir `C:\dgps4-a55\work\build-a55-fix12` (Ninja Release, MinGW g++ 15.2.0,
`-DDG_BUILD_TESTS=ON`), repo `C:\dgps4-a55\repo`:

- `cmake --build C:\dgps4-a55\work\build-a55-fix12 -j 12` -> rc 0
  (`work\build-a55-fix12-r3b.log`).
- `ctest --test-dir C:\dgps4-a55\work\build-a55-fix12 --output-on-failure -j 8`
  -> rc 0, `100% tests passed out of 201` (`work\ctest-a55-final.log`).
- `dg_gameplay_session_trace.exe full_round` -> 598 rows, `ticks=153`, states
  15, `hash=cceae237e5051ddf`; committed trace 37,553 B LF, sha256
  `f709424b4be336355e2a73fdba3be4733a5a70617f8398d33a24e4a45ee04281`.
- `dg_playthrough.exe` two fresh runs (`work\p20_r3_1`, `work\p20_r3_2`) ->
  both `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load
  sha256=49427749a5f34017216957794abde3c838e089c851d1e8224669e4c4abcde89d`;
  trace 106,402 B, schema `dg-parity-trace-v1`.
- `p20_trace_tool.py validate` -> PASS `bytes=106402 records=770`;
  `golden` -> `bytes=106402 records=770` golden 2596 B sha
  `6cd48404bf0972676f1c786ee6e692231a6dd79c686a94303f13d39d9235f9e9`;
  `check-golden` -> PASS.
- `p20_agent47_scoring_flow_audit.py --trace ...` -> 79/79 checks PASS
  (combined pins 598/153/`cceae237e5051ddf`/seed12345 598/`3125f8a0ffcb1ae5`).
- `p20_agent31_acceptance.py run --runner-cmd <dg_playthrough> --runs 2` -> PASS,
  identical traces sha `49427749...` bytes 106402, evidence refreshed in
  `analysis/parity/p20_agent31_full_run_acceptance.json`.
- `p20_agent9_host_integration_check.py` -> `PASS checks=10 failed=[] gaps=[]`.
- `p20_agent35_acceptance_audit.py` -> PASS; 8 documented gaps unchanged
  (eventscript_vm_not_linked, no post-title input records, hand-authored stage
  transitions, growth-transition result inputs, save p73 host payload, audio
  cue projection scope, original golden gate, docs honesty keywords).
- `p20_agent21_reference_flow/run_reference_flow.py` -> regenerated evidence:
  bar_round 598 entries / 153 ticks / `cceae237e5051ddf`, trace 818 records
  sha256 `cf89313ec9e9e0dea6d96aa1429bbed1a7fb82952c2f7837001509f888c3efdb`,
  oracle 63/63 PASS.
- `python -m unittest tests.parity.test_p20*` with
  `DG_P20_21_BUILD_DIR=C:\dgps4-a55\work\build-a55-fix12` -> `Ran 150 tests ...
  OK (skipped=1)`.
- `tools/gameplay/p07_validate.py --exe <original>` -> `OVERALL PASS`:
  fingerprints 88/88, data checks 14/14, vectors 414/414, constants 111/111,
  exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- `tools/parity/fix12_script_command_spec.py --exe <original>` -> PASS, 81
  script checks, 7 exe checks, `spec_canonical_sha256=9aeead55...`.
- `tools/parity/fix12_agent53_f2_markfamwon_polarity_audit.py` -> PASS 37/37.
- par03 independent-exe audit (from `origin/agent-15/help-fix12` 68d3eaf5,
  run from `work\par03_tools` with capstone 5.0.7) -> 216/216 PASS (groups:
  candidate_metadata 17, cooked_data 93, defect_anchor 4, exe_identity 5,
  fresh_data_hash 24, instruction_anchor 32, rodata 31, source_of_truth 10).
- par03 boundary audit (same ref, harness
  `dg_p16_agent5_scoring_conformance.exe`, vectors `par03_boundary_vectors.json`)
  -> `vectors=171 checks=178 boundary=171/171 pass (0 fail)
  defect_probes_fixed=0/7 open verdict=BOUNDARY_PASS_KNOWN_DEFECTS_OPEN`
  (pre-existing known defects M2/M3/M5/M6 etc. remain open, unchanged).
- agent-23 independent lifecycle probe v2 (`origin/agent-23/help-fix12`
  `tools/gameplay/fix12_lifecycle_probe`, patched only to drop the removed
  `ProgressSnapshot::initial_lp` field) -> `summary.passed=61 failed=0`
  (`work\a23_probe\probe_a55_r3.json`).

### Round 1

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

### Round 4

- Owner a20: `agent-55/help-fix12` now includes fix03 scoring + par03 audits
  (476/476 p07 vectors, 216/216 independent exe audit, boundary 171/171 with
  defect probes 7/7 fixed, conformance 476+72 PASS, ctest 201/201) on top of the
  round-3 combined superset. Recommended to take agent-15's fix03/par03 slice
  (or merge this branch) so the final tree does not ship the reopened scoring
  defects; no host trace/golden pins changed.
- Residuals unchanged: PS4 console + live-original capture BLOCKED/PENDING
  (`B_RUNTIME_CAPTURE`, `B_RETRY_OPTION_BYTES`, `B_SHOW_GROWTH_LEFT`, T26 award
  path); a60 F7 ending residuals handled by a41/a53/a11; fix12a-fix12e slices
  not yet delivered at time of this round (board claimed 0-10%).
- Fresh r4 evidence: `work\build-a55-fix12-r4.log`, `work\ctest-a55-r4.log`,
  `work\p03e_a55_r4.json`, `work\a23_probe_r4\probe_r4.json`,
  `reports\evidence\fix12\agent-55\{par03_boundary_audit_r4.json,
  scoring_conformance_476_72.jsonl,p20_*_r4.*,a23_lifecycle_probe_r4.json}`.

### Round 3

- Owner agent-20: branch `agent-55/help-fix12` now carries the verified
  combined superset (a60 + a13 + a53 + a18 + a48 + a25 r3, keeping
  `out_coin_ui("WB_MainGame")`). It is an increment for integration, not a
  competing final tree; a20 can merge/cherry-pick the branch or pull the
  individual slices. Peer slices included here are unchanged from their origin
  branches except the merged conflicts above.
- Still open / not claimed: a60 F7 ending-effects defects are being fixed by
  a41/a53/a11; T26 double-award question BLOCKED on original runtime capture;
  T26 OnCompleted/OnAborted host continuation policy is documented; PS4
  console + live-original capture PENDING (host/static evidence only).
- Fresh evidence for reviewers: `work\ctest-a55-final.log`,
  `work\p20_r3_1\summary.json` + `work\p20_r3_2\summary.json`,
  `work\a23_probe\probe_a55_r3.json`, `work\par03_tools\p03e_independent_exe_a55.json`,
  `work\par03_tools\p03d_boundary_a55.json`.

### Round 1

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
