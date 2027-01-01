# fix12a helper agent-30 — Kismet gates, Pop Coin UI / Out Coin UI, F1/F2 coin flow verification

## Summary

Independent original-game review of fix12a slice F1/F2 on the final owner ref
`origin/agent-25/fix12a` (`6ed3fe0fc45c502934b0e866fde0b3f0a647d8cb`), using
fresh `state_probe`/CUE4Parse extractions from the shipping UE5.8 cooked assets
and the original exe (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151393064
bytes). Helper code is rebased cleanly onto owner head as commit `733f5737`
(on top of `6ed3fe0f`), with this report and refreshed evidence in the
follow-up commit on branch `agent-30/help-fix12a`.

Confirmed against original Kismet:

- `GA_MainGameState_BustBartender` gates `Start CoinFlip`/`WB_CoinFlip_C` behind
  `BCS_MainGameSubsystem.bIsRecoverCoinFlip` (`@6117`), so there is no
  `WB_CoinFlip` on the default Bust path.
- `HideCoinUI` calls `WB_MainGame`'s `Out Coin UI` (`WB_Coin.End`), never hides
  `WB_MainGame`; `AddCoinBattleWin` calls `WB_MainGame`'s `Pop Coin UI`
  (`WB_Coin.Start`) before the reward.
- `HideOverkillBonus` is a separate unconditional command and must run without
  overkill; `ShowOverkillBonus` is gated by `FamOverkill`.
- `CurveFloat_WinItemDrop` (`@3758`) is in the reward-item select block pushed
  at `@7302`, not on any decoded battle-result script path.

Two real port gaps on owner head were found and fixed on the helper branch:

1. `Pop Coin UI` presentation sink was missing entirely (`AddCoinBattleWin`
   only recorded a trace command and awarded the coin). Added
   `PresentationService::pop_coin_ui`, `MemoryPresentationService` sink, call
   before `award_victory_coin`, and order assertions.
2. `CS_EVENT_110_00` executed `AddCoinBattleWin` even when `FamOverkill` was
   false. Added `BattleCoinFlowPlan::add_coin_battle_win_requires_overkill`
   (only `CS_EVENT_110_00`), helper `battle_coin_flow_runs_add_coin(plan,
   overkill_excess)`, runtime gating, and unit tests.

Verification on the rebuilt owner+helper tree: build OK, scoring tests 17/17,
session tests 59/61 (only two pre-existing stale r15 golden tests fail, 8
checks total), `ctest` 198/204 (the same 6 stale-pin suites only), all original
Kismet/coin-flow audits PASS (p07 476/476 vectors + 88/88 exe fingerprints,
script spec 81/81 + 7/7, condition defaults 11/11 + 7/7, a6 order audit 93/93,
a57 overkill audit 17/17, par03 boundary 171/171, par03 independent exe 216/216).
Owner head `6ed3fe0f` does not contain either helper fix yet (verified by
`git grep` on the ref).

On the rebuilt owner+helper tree the deterministic full-round trace is 598
entries / 153 ticks / hash `84d8b725fc947348` (seed 12345:
`e8295db5d337a882`; playthrough `records=770 body_records=768`). Owner's
committed r15 trace/pins at `6ed3fe0f` are still the pre-a6/pre-a34 golden
(597 entries / `a6ce4727d645f155`), so pins must be refreshed once on the final
merged head (details in Handoff).

Runtime live capture of the original game (and therefore any claim about the
latent `Delay(0.5)` timing or a double-award question) remains **BLOCKED** on
this RDP; console verification is PENDING.

## Findings

### Original Kismet evidence (independent extraction)

Raw extraction used the repo's `tools/gameplay/state_probe` with CUE4Parse
1.2.2.202612 against the original installation at
`C:\dgps4-cache\original` (usmap sha `d43af4f5...`; raw extracts are kept under
`work\a30_raw_*.json` and are not committed as game dumps). Condensed derived
evidence is committed at
`reports/evidence/fix12a/agent-30/kismet_gate_and_command_evidence.json`
(sha256 `e65fb99ddb494f058717af2f5fec09d269e33f57d8a698a8cc2afe6f19394957`,
68634 bytes). Raw extract hashes:

- `work\a30_raw_cmd_probe.json` sha256
  `9f7c7002ebf1775e1b6dce49f613fb8a78d68a2528d99430f70e886ab506e744`
  (`WB_MainGame`, `BP_ChobiCommand_AddCoinBattleWin_C`,
  `BP_ChobiCommand_HideCoinUI_C`, `GA_MainGameState_BustBartender`).
- `work\a30_raw_eventscripts_probe.json` sha256
  `917bb44b42b35cd262861d68790406d63cbf19536c214b34e3b5c96de90849b4`
  (`CS_Battle_Win`, `CS_Battle_Draw`, `CS_EVENT_010_00`, `CS_EVENT_110_00`).
- `work\a30_raw_lifecycle_probe.json` sha256
  `c264f49a15ead9d09f1f466b89c5d71ae4a90159835b866fbcaf7bfed6c5c2ed`.

Confirmed original bytecode/command facts:

- **`BP_ChobiCommand_AddCoinBattleWin_C`**: `Execute@182` ->
  `GetAllWidgetsOfClass(WB_MainGame_C)@203` -> unguarded `Array_Get(0)@255`
  -> local virtual `Pop Coin UI@310` (`WB_MainGame` ubergraph `@60` ->
  `WB_Coin.Start`) -> `Delay(0.5)@346` (`SkipOffset=26`) -> latent resume
  `@26` `GetWorldSubsystem` -> `@56` `CalcVictoryCoinReward` -> `@106`
  `GetGameInstanceSubsystem` -> `@136` `AddCoin` -> `@177` `Jump(15)` ->
  `@15` `FinishExecute`; `@192 SetArray FoundWidgets=[]`; `@400`
  `PopExecutionFlow` -> `@401 Return`. This cross-checks the committed
  a56 evidence on `origin/agent-56/help-fix12a`.
- **`BP_ChobiCommand_HideCoinUI_C`**: `Execute@0` -> `@279`; ubergraph
  `@25 SetArray` -> `@36 GetAllWidgetsOfClass` -> `@88 Array_IsNotEmpty`
  -> `@139 JumpIfNot` -> `@153 Array_Get(0)` -> `@208` local virtual
  `Out Coin UI` -> `@249 FinishExecute`. It never hides `WB_MainGame`.
  `WB_MainGame.Out Coin UI@15` -> `WB_Coin.End`; `Pop Coin UI@60` ->
  `WB_Coin.Start`.
- **`CS_EVENT_110_00`**: root idx7 `If_1` (export 75) condition
  `FamOverkill` (export 27) -> Then `Jump_0` (export 76) -> root idx24
  `Label_2` "オーバーキルの嘔吐" (export 78); false -> root idx22 `Jump_1`
  (export 77) -> root idx48 `Label_3` "鍵を吐き出す" (export 79). Root idx38
  `TiltBoard_0`, idx39 `ShowOverkillBonus_0` (export 17) and idx40
  `AddCoinBattleWin_C_0` (export 28) are inside the true branch. The port
  already gated `ShowOverkillBonus` on `ctx.overkill_excess > 0` but ran
  `AddCoinBattleWin` unconditionally; fixed here (only `CS_EVENT_110_00` is
  gated; `CS_Battle_Win@26`, `CS_EVENT_010_00@8`, `CS_Battle_Draw@26` keep
  top-level unconditional `AddCoinBattleWin`).
- **`GA_MainGameState_BustBartender` (F2)**: `@6117 EX_JumpIfNot` on
  `BCS_MainGameSubsystem.bIsRecoverCoinFlip` (`CodeOffset=6168`). True ->
  `@6153 Start CoinFlip` -> `@4963 Create WB_CoinFlip_C` -> `@5035
  AddToViewport(0)` -> `@7170 BindDelegate OnPressed_Event` -> `@7282
  Result` -> `@6919 RandomBool` -> `@6959 Create WB_CoinFlipResult_C` ->
  `@7012 IsFront` -> `@7100 Delay(2.0) SkipOffset=15` -> resume `@15` ->
  `@51 JumpIfNot CoinFlip Result CodeOffset=830`; true -> `@95 Shuffle(false)`
  -> `@875 Turn.End` -> `@1088 GiveAbilityAndActivateOnceWithEventData`
  (`ChoiseSkillItem`) -> `@1278 K2_EndAbility`; false -> `@830 Bust`.
  `bIsRecoverCoinFlip=false` -> `@6168 Bust` -> `@6909 Jump 6183` ->
  `@6183 Jump 4319` -> `@4349 MarkFamWon` -> `@4391 Temp_bool` -> `@4546
  SwitchValue` -> `@4410 CS_EVENT_010_00` / `@4429 CS_Battle_Win` ->
  `RunScriptAsync` -> `@4926 Activate` -> `@4962 PopExecutionFlow`.
  `WB_CoinFlip_C@4963` is not on the false/Bust path. OnCompleted `@4279`,
  OnAborted `@4259`, OnFailed `@4239`, OnStarted `@4299` are no-op stubs
  (store Instance + PopExecutionFlow).
- **WinItemDrop**: `CurveFloat_WinItemDrop` TimelineFloat `@3758` lies in the
  block pushed by `@7302 PushExecutionFlow [5574]` (Temp_int_Loop_Counter_1
  reward-item select loop), outside the result-script path; none of
  `CS_Battle_Win`, `CS_Battle_Draw`, `CS_EVENT_010_00`, `CS_EVENT_110_00`
  decoded result scripts contain a WinItemDrop/TimelineFloat command.

### State of owner head `origin/agent-25/fix12a` @ `6ed3fe0f`

- Contains a6's second `HideCoinUI`/order fix, a56's T27 restart fix, a28's
  abort/fail routing and a34's in-script command ordering
  (`execute_script_body` before `script_completed`). `git diff 6ac1cd76
  bfbcd4bd` is empty (helper a6 and owner a6 trees identical).
- `git grep` on `origin/agent-25/fix12a` shows no `pop_coin_ui`,
  `add_coin_battle_win_requires_overkill` or `battle_coin_flow_runs_add_coin`;
  owner's `apply_battle_result_script_commands` still has unconditional
  `if (plan.runs_add_coin_battle_win)` and only the `out_coin_ui` sink. Both
  helper fixes are new relative to owner head.
- Owner's committed `analysis/gameplay/r15_full_round_trace.txt` is 601 lines
  / 597 entries / `hash=a6ce4727d645f155`, which predates both a6's second
  `HideCoinUI` row and a34's in-script ordering. `git show --name-status
  6ed3fe0f` shows a34's owner commit modified `src/gameplay/main_game_session.*`
  and `tests/gameplay/test_story_script_runner.cpp` but did **not** refresh
  `analysis/gameplay/r15_full_round_trace.txt`, `tests/gameplay/
  test_main_game_session_scenario.cpp` or `tests/playthrough/test_playthrough.cpp`.
  So owner head already has stale pins against its own code, independent of
  this helper fix.
- Rebuilt owner+helper full-round trace (the deterministic ground truth for
  final pin refresh): 602 content lines, 598 entries, 153 ticks, hash
  `84d8b725fc947348`; seed 12345 hash `e8295db5d337a882` (598 entries);
  playthrough `records=770 body_records=768`. Delta vs owner's committed
  trace: one extra `HideCoinUI` row (a6 order fix), in-script command ordering
  (a34), and **no** trace row from `pop_coin_ui` (it is presentation-log only;
  the +1 count comes from a6, not from `pop_coin_ui`).

### Gap 1 — AddCoinBattleWin `Pop Coin UI` sink

Original `AddCoinBattleWin` calls the `WB_MainGame` widget's `Pop Coin UI`
function (`WB_Coin.Start`) before the reward; the port had no
`PresentationService` method for it and emitted nothing. Fix:

- `src/gameplay/main_game_session.h`: pure virtual
  `virtual void pop_coin_ui(std::string_view widget) = 0;` on
  `PresentationService` with Kismet anchors in the comment, plus
  `MemoryPresentationService::pop_coin_ui` override. Only
  `MemoryPresentationService` derives from `PresentationService` in gameplay
  on this tree (the probe v2 external wrapper was updated separately and is
  work-only).
- `src/gameplay/main_game_session.cpp`: `MemoryPresentationService::pop_coin_ui`
  pushes `("pop_coin_ui", widget)`; `apply_battle_result_script_commands`
  calls `ctx.presentation->pop_coin_ui("WB_MainGame")` after recording the
  `AddCoinBattleWin` script command and before `award_victory_coin`.
- Observed presentation order on the rebuilt tree (probe v2 event logs):
  - `CS_EVENT_010_00` (BustBartender, overkill): `pop_coin_ui:WB_MainGame`
    -> `update_coin_display:5->5` -> `out_coin_ui:WB_MainGame` ->
    `hide_widget:WB_OverkillBonus` -> `out_coin_ui:WB_MainGame` ->
    `show_widget:WB_LevelUpOk` -> `show_widget:WB_MainGame_SelectSkillItem`.
  - `CS_Battle_Win` (Fam already won): `pop_coin_ui:WB_MainGame` ->
    `update_coin_display` -> `out_coin_ui:WB_MainGame` ->
    `hide_widget:WB_OverkillBonus` -> `show_widget:WB_LevelUpOk` ->
    `show_widget:WB_MainGame_SelectSkillItem`.
  - `CS_Battle_Draw` (BustBoth): `pop_coin_ui:WB_MainGame` ->
    `update_coin_display` -> `out_coin_ui:WB_MainGame` ->
    `show_widget:WB_MainGame`.
  - No `hide_widget:WB_MainGame`, no `WB_CoinFlip`, no
    `CurveFloat_WinItemDrop`.
- Note (existing host simplification, not changed): original has a 0.5 s
  latent `Delay` between `Pop Coin UI` and `CalcVictoryCoinReward/AddCoin`;
  the host awards synchronously in the same result tick. Frame-level timing
  would need a runtime capture (BLOCKED).

### Gap 2 — `CS_EVENT_110_00` FamOverkill gate

Original gates `ShowOverkillBonus` and `AddCoinBattleWin` behind
`If_1(FamOverkill)`. Fix:

- `src/gameplay/scoring.h/.cpp`:
  `BattleCoinFlowPlan::add_coin_battle_win_requires_overkill` default false,
  set true only in the `CS_EVENT_110_00` branch of `plan_battle_coin_flow`;
  `bool battle_coin_flow_runs_add_coin(const BattleCoinFlowPlan&, int
  overkill_excess)` returns false when `!runs_add_coin_battle_win`, else
  `!requires_overkill || overkill_excess > 0`.
- `src/gameplay/main_game_session.cpp`:
  `apply_battle_result_script_commands` now checks
  `scoring::battle_coin_flow_runs_add_coin(plan, ctx.overkill_excess)`.
- `recovered_result_composition.cpp`'s static decoded exec order for
  EVENT_110 stays `{39,40}` (UI conformance expects the static decoded list);
  runtime gating lives in the plan/helper + apply function.
- Tests: `tests/gameplay/test_scoring.cpp` asserts win/draw/event010
  unconditional, event110 false at excess 0 and true at excess 12.
  `tests/gameplay/test_main_game_session_results.cpp` asserts `pop_coin_ui`
  presence and full presentation ordering in the BustBartender (overkill and
  Fam-already-won), BustBoth draw and second-win scenarios.

### Independent probe v2 result

`work/a30_probe_v2/fix12_lifecycle_probe.cpp` (work-only, built by
`work/a30_probe_v2/run_probe.ps1` against `work/build-a30-fix12a`) on
owner+helper: **55/61 checks PASS**; the 6 failures are the probe's own
pre-a34 expectations that assert `script_command` / `victory_coin` /
`restart_main_game` occur *after* `script_completed`. Owner `6ed3fe0f`
already carries a34's decoded semantics (commands execute inside
`RunScriptAsync` before `OnCompleted`/`script_completed`), so those 6 probes
are stale, not regressions:

- `f1_f7_bustboth_t27`: `restart_after_script`,
  `draw_award_once_after_completion` (9/11).
- `f2_bustbartender_t26`: `result_award_once_after_completion`,
  `result_commands_after_script_completion` (16/18).
- `f2_bustbartender_t26_fam_already_won`: same two (16/18).

All gate/sink/order checks pass in every scenario: no `WB_CoinFlip` on default
entry, `out_coin_ui` sink present, no `hide_widget WB_MainGame`, no
`WinItemDrop` sequence, `hide_overkill_bonus_without_overkill`,
`result_command_order`/`draw_command_order` (`AddCoinBattleWin < HideCoinUI <
HideOverkillBonus/ShowLevelUp < StartSearchMode`), no coin before pump.
`pop_coin_ui` is visible in the probe's presentation event log
(`presentation.pop_coin_ui:WB_MainGame`).

### Blocked / unresolved

- Original-game live runtime capture (PC or PS4) is not available on this
  RDP: the latent `Delay(0.5)` timing, live widget animation state, and
  whether the BustBartender PopCoin continuation double-awards relative to
  `AddCoinBattleWin` remain **BLOCKED / console-PENDING**; no runtime PASS is
  claimed here.

## Changes

Branch `agent-30/help-fix12a` was rebased onto `origin/agent-25/fix12a`
(`6ed3fe0f`) and committed as `733f5737`:

- `src/gameplay/main_game_session.h`: `PresentationService::pop_coin_ui` pure
  virtual + Kismet doc comment; `MemoryPresentationService::pop_coin_ui`.
- `src/gameplay/main_game_session.cpp`:
  `MemoryPresentationService::pop_coin_ui` pushes `("pop_coin_ui", widget)`;
  `apply_battle_result_script_commands` gates AddCoinBattleWin via
  `battle_coin_flow_runs_add_coin(plan, ctx.overkill_excess)` and emits
  `pop_coin_ui("WB_MainGame")` before `award_victory_coin`.
- `src/gameplay/scoring.h`: new plan flag
  `add_coin_battle_win_requires_overkill` + helper declaration.
- `src/gameplay/scoring.cpp`: set flag for `CS_EVENT_110_00`; implement
  `battle_coin_flow_runs_add_coin`.
- `tests/gameplay/test_scoring.cpp`: plan flag/helper assertions for win,
  draw, event010, event110.
- `tests/gameplay/test_main_game_session_results.cpp`: `pop_coin_ui`
  presence/count and presentation order assertions in
  `r15_cheer_bust_routing_bartender_and_both` and
  `fix12_bustbartender_result_lifecycle_and_script_choice` (BustBartender,
  draw, second win).
- `reports/evidence/fix12a/agent-30/` (17 files, all hashes in
  `manifest.json`): condensed Kismet evidence, probe JSON/summary, r15 trace
  and delta summary, session/ctest summary, audit summaries, scoring tests.
  Old pre-rebase evidence files were replaced so the committed evidence
  matches the delivered tree.

## Verification

All commands run on this RDP with the rebuilt tree at owner `6ed3fe0f` +
helper `733f5737` unless noted.

- Build: `cmake --build C:\dgps4-a30\work\build-a30-fix12a -j 8` -> exit 0
  (74 targets, log `work\a30_ev_head\build_rebased_owner.log`).
- Independent probe v2:
  `work\a30_probe_v2\run_probe.ps1 -BuildDir C:\dgps4-a30\work\build-a30-fix12a
  -CandidateRoot C:\dgps4-a30\repo -OutJson
  C:\dgps4-a30\work\a30_probe_fix12a_ownerplus.json` -> exit 0; scenario
  counts 8/8, 6/6, 9/11, 16/18, 16/18 = 55/61; JSON sha256
  `ae324ecb05926f7eb4910e595c6680714cb22cd7907eb0f599dcec59a313893c`
  (6 failures are stale pre-a34 ordering expectations, explained above).
- `dg_scoring_tests.exe` -> `Summary: 17/17 tests passed, 0 failed checks`.
- `dg_gameplay_session_tests.exe` -> `59/61 tests passed, 8 failed checks`;
  only `fix12_full_round_scenario_executes_decoded_scripts_via_story_runner`
  (2) and `r15_full_round_scenario_golden` (6) fail on stale r15 pins
  (598 vs 597, hash `84d8b725fc947348` vs `a6ce4727d645f155`, seed12345
  `e8295db5d337a882` vs `581e1b878bc2cfbb`); all new assertions and
  `r15_cheer_bust_routing_bartender_and_both`,
  `fix12_bust_both_draw_coin_flow_deferred`,
  `fix12_bustbartender_result_lifecycle_and_script_choice`,
  `fix12_bust_player_on_failed_distinct_from_on_aborted_and_on_completed`
  PASS.
- `ctest --test-dir work\build-a30-fix12a -j 8 --output-on-failure` ->
  `97% tests passed, 6 tests failed out of 204` (139, 188, 189, 193, 202,
  203); every failure is a stale r15/playthrough pin or golden
  (`session_entries` 598 vs 597, `records=770 body_records=768` vs regex
  `records=769 body_records=767`, hash `84d8b725fc947348` vs
  `a6ce4727d645f155`). Log `work\a30_ctest_ownerplus.log`.
- Deterministic trace: `dg_gameplay_session_trace.exe full_round` -> 602
  content lines, 598 entries, 153 ticks, `hash=84d8b725fc947348`, LF
  sha256 `4417b1ab7c413e494a58e9f52f5be95bf6a094f9b80d6d9c3bed40472ee91ec2`
  (`reports/evidence/fix12a/agent-30/r15_full_round_ownerplus_lf.txt`).
- `python -X utf8 repo\tools\gameplay\p07_validate.py --exe` -> `OVERALL
  PASS`: data 5/5, vectors 476/476 (units=30), dossier 30/30, constants
  111/111, exe fingerprints 88/88 + data_checks 14/14, original exe sha
  `9c657b78...`.
- `python -X utf8 repo\tools\parity\fix12_script_command_spec.py --repo repo
  --json-out ...` -> `PASS: 81 script checks, 7 exe checks`,
  `script_checks=81/81 exe_checks=7/7`, exe anchors 23/23, classes 57/57,
  canonical sha256
  `9aeead55b88c626f33c6e59b1e382f674469ee595e47ebed338554c2ca670dc3`.
- `python -X utf8 repo\tools\parity\fix12_condition_default_probe.py --repo
  repo --exe <original> --json-out ...` -> `PASS: 11/11 offline checks, 7/7
  exe checks`, constructors 6/6, propertyless_total=10, canonical sha256
  `4fc6828c3d9d18619e6ead4e68ff7af77f9abe50a0816fea8645dab7a75aed44`.
- `fix12_agent6_coin_flow_order_audit.py` -> `PASS: 93/93 checks
  decoded_sha256=4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`;
  its unittest `Ran 4 tests ... OK`.
- `fix12_agent57_overkill_branch_audit.py` -> verdict PASS, checks
  17/17 (`reports/evidence/fix12a/agent-30/overkill_branch_audit.txt`).
- `par03_boundary_audit.py` with freshly built
  `dg_p16_agent5_scoring_conformance.exe` -> vectors=171 checks=178
  boundary=171/171 pass, defect_probes_fixed=7/7 open=0,
  verdict=BOUNDARY_PASS.
- `par03_independent_exe_audit.py` (after `pip install capstone==5.0.7`)
  against original exe + repo data -> checks=216 passed=216 failed=0
  verdict=PASS (source_of_truth 10/10, cooked_data 93/93, exe_identity 5/5,
  instruction_anchor 32/32, rodata 31/31, fresh_data_hash 24/24).
- Evidence manifest: `reports/evidence/fix12a/agent-30/manifest.json` lists
  every committed evidence file's byte size and sha256.

## Handoff / Next steps

- **Owner a25 / integrator a20:** merge or fast-forward
  `agent-30/help-fix12a` (code commit `733f5737`, parent `6ed3fe0f`, plus the
  report/evidence commit on top). The rebase onto owner head was clean; the
  diff is the 6 source/test files above plus
  `reports/helpers/fix12a-agent-30.md` and
  `reports/evidence/fix12a/agent-30/`. No owner/main files were edited by
  this helper; owner head was only read with `git show`/`git grep` and
  rebuilt after rebasing this helper branch onto it.
- **Refresh pins once on the final merged head** (owner `6ed3fe0f` pins are
  already stale before this helper fix):
  - `analysis/gameplay/r15_full_round_trace.txt`: 598 entries, 153 ticks,
    hash `84d8b725fc947348`, last line
    `598|153|transition|GameOver|to=LV_Sandbox_MainGame G10 options=From=NewGame?`.
  - `tests/gameplay/test_main_game_session_scenario.cpp`: 598 entries,
    hash `84d8b725fc947348`, seed12345 598 entries / `e8295db5d337a882`.
  - `tests/gameplay/test_story_script_runner.cpp`,
    `tests/ps4_app/test_runtime_engine.cpp`,
    `tests/ps4_app/test_runtime_real_flow.cpp`,
    `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`: same 598 /
    `84d8b725fc947348`.
  - `tests/playthrough/test_playthrough.cpp` and playthrough CLI regex:
    `session_entries` 598, trace hash `84d8b725fc947348`,
    `records=770 body_records=768` (CLI sha256
    `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`).
  - After refresh, `ctest` should be 204/204; before refresh 198/204 with
    only those same 6 stale-pin suites failing.
- **Optional follow-up:** decide whether to model the original 0.5 s latent
  delay between `Pop Coin UI` and `CalcVictoryCoinReward/AddCoin` (host
  currently awards in the same result tick). This needs either a runtime
  capture or an explicit host-tick policy; not changed in this slice.
- **Blocked / console-PENDING:** live original runtime capture for the
  double-award question (`AddCoinBattleWin` decoration vs BustBartender
  PopCoin continuation); needs a PC/PS4 capture and cannot be closed on this
  RDP. Keep it marked OPEN/BLOCKED rather than claiming parity.
