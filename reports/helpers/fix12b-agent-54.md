# fix12b — agent-54 helper: F3/F4 BustPlayer witness-conformance verification

## Summary

Independent helper review of the fix12b F3/F4 slice (`GA_MainGameState_BustPlayer`,
T23/T24/T25, coin-flip lifecycle, lose args, OnCompleted/OnAborted/OnFailed routing)
against my original-Kismet CFG evidence for the same asset
(`reports/evidence/fix12/agent-54/fix12_agent54_bust_player_cfg.json`, digest
`791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c`, 162 statements,
27/27 witness paths, 20/20 invariants).

Result: **F3/F4 host implementation matches every witness path that is observable at
the host boundary.** A new independent probe (not linked against candidate test
code; it links the candidate's real `dg_gameplay_session` static library through the
same build.ninja compile/link recipe used by `dg_gameplay_session_trace`) drove
`MainGameSession`/`StateMachine` through 11 scenarios / 136 checks:

- base `c73d1677` (fix12b base, worktree `work/wt-a54base`, fresh Ninja build): **136/136 PASS**, probe JSON sha256 `68c0bad19efe9c0bba39f670bba56fc647a29b54c72c0c2c63bc62a79dcd6fab`.
- candidate `6ae1b8c0` (agent-10 superset, existing build `work/build-a54v`): **136/136 PASS**, byte-identical probe JSON (same sha256).

No production code was changed by this helper; deliverables are the probe tool,
run script, JSON evidence and this report. Six residual divergences/unknowns
(D1–D6) are listed below; none is an observed contradiction of a CFG witness, but
D3 and D6 concern host wiring that the 27 witnesses do not cover and must be
tracked honestly (runtime capture BLOCKED — no PS4/original runtime here).

Note: owner a13's `agent-13/fix12b` branch was **not pushed to origin** at
verification time (09:48 claim only; refs checked 10:10Z: no `agent-13/fix12b`,
no `agent-13/help-fix12b`). This verification therefore covers the board-specified
fix12b base `c73d1677` plus the already-built candidate `6ae1b8c0`; the probe is
re-runnable on a13's exact head once pushed.

## Findings

### Observed conformance (PASS on both `c73d1677` and `6ae1b8c0`)

Implementation under test: `src/gameplay/main_game_session.cpp` class
`BustPlayerState` (line 2024 on `c73d1677`; line 2074 on `6ae1b8c0`; F3/F4 logic
identical, the only class-body difference is the unrelated a50/a30
`out_coin_ui` vs `call_widget_function` sink in result-command code).

- F3 LP==0 (`on_enter` c73:2029): `GetLP == 0` -> async `CS_EVENT_020_00` with empty
  `ScriptRunArgs`; no transition on the activation tick; state remains `BustPlayer`.
  OnCompleted -> `to=GameOver T23` + `end_ability K2_EndAbility@290`; OnAborted ->
  same T23 GameOver path; OnFailed -> no-op (no `script_completed`, no T23, no
  `end_ability@290`, `running_scripts` back to 0). No `WB_CoinFlip` show and no
  WaitDelay on the LP==0 path. Probe s1 (19 checks), s2 (10), s3 (9).
- F4 LP!=0: `CS_Battle_Lose` async with `CBS_ScriptArgs{RemainLife=GetLP()}`.
  Probe verified `RemainLife=3` for LP=3 and rendered trace row
  `CS_Battle_Lose async RemainLife=3`. OnCompleted -> `end_ability K2_EndAbility@368`;
  OnFailed -> `end_ability K2_EndAbility@368` (separate callback, not routed through
  abort); OnAborted -> no-op (no `script_aborted` misrouting, no `end_ability@368`).
  Probe s4 (26), s5 (8), s6 (8).
- Coin flip `Start CoinFlip` surface: activation shows `WB_CoinFlip` only;
  `WB_CoinFlipResult` not shown and no `WaitDelay` until `kCoinFlipPressed`.
  On press: `hide_widget WB_CoinFlip` then `show_widget WB_CoinFlipResult`,
  `coin_flip_ui IsFront=...`, `WaitDelay=2.000000`, result recorded; duplicate press
  during the delay is ignored (Result DoOnce @3628). WaitDelay finishes exactly
  120 ticks after the press tick (still `BustPlayer` at 119 ticks, OnFinish at 120).
  Probe s4 press, s7 (21 checks including exact tick timing and second-press no-op).
- OnFinish true (T25): hides `WB_CoinFlipResult`, records `Shuffle(false)@3965`,
  `restart_glasses count=N` plus one `restart_glass Restart@2504` row per glass,
  `send_event Turn.End`, `to=ChoiseSkillItem T25`, `end_ability K2_EndAbility@3260`;
  ordering matches witness 23 trace (`4114,4071,4107,3921,3935,3965,...2827,2857,3050,3070,3260,3274`).
  Zero-glass case skips restarts but still emits Shuffle/Turn.End/T25/3260
  (witness 22). Probe s7 (21), s8 (6).
- OnFinish false -> local-call `Bust@3704`: re-reads `GetLP` at the finish tick
  (not cached from activation). LP==0 -> DoOnce GameOver `T23` + `end_ability
  K2_EndAbility@823` (witness 19; probe s10, 10 checks; LP was mutated 1->0 during
  WaitDelay to prove re-read). LP!=0 -> `SearchModeService::start(false,false)@3867`
  called once on the service, `end_ability K2_EndAbility@1988`, pop back to the
  caller (`PlayDrinkToBoard`), T24 row; no T23/T25. Probe s9 (13 checks).
- `fired` lambda guard (8DE) / `result_done_` / `bust_done_` flags are present and
  do not alter any witnessed path; second-call witness 20 is unreachable through
  the public API because `on_finish` sets `Phase::Finished` and replaces/pops.

### Residual divergences / unresolveds (report, do not rubber-stamp)

- **D1 RandomBool bit selection.** `on_coin_pressed` draws
  `(ctx.rng.next_u64() & 1u)` (SplitMix64 host RNG) at the `RandomBool @3285`
  position. The CFG proves `KismetMathLibrary::RandomBool()` is called, but the
  equivalence of the port's low-bit draw with UE's `RandomBool` stream/seed is not
  proven (`B_RUNTIME_CAPTURE`). Deterministic/fixed mode (`bust_coin_flip_fix_result`)
  is unaffected.
- **D2 Shuffle(false)/Restart are trace-only.** T25 true branch records
  `shuffle` + `restart_glass` rows for each `ctx.board_glasses` entry but does not
  mutate `board_glasses` nor invoke a real glass placement restart service (the
  host has no `GlassPlacementHandler::Shuffle` or `BP_Glass::Restart`
  implementation; `git grep Shuffle` finds only the cross-reference text). This
  satisfies observation of the call order but not the original effect on glass
  placement/animation. Probe s7 explicitly verified `board_glasses` is unchanged.
- **D3 Start CoinFlip@3275 external trigger unresolved (host wiring invented).**
  My CFG extraction (`sites.start_coinflip_refs_in_kismet = []`) and witness 3
  (`activate_lp_nonzero_runscript_cs_battle_lose` trace ends `...1951,1987,4119`)
  show the activation path for LP!=0 makes **no** call to `Start CoinFlip@3275`
  and creates no `WB_CoinFlip_C`. The host eagerly runs Start CoinFlip during
  activation (`show_widget WB_CoinFlip` on the activation tick, before
  `CS_Battle_Lose` completes). Witness 13 only validates Start CoinFlip's own body
  (`3275->447 Create WB_CoinFlip_C->519 AddToPlayerScreen->2036 bind OnPressed`).
  Consequence observed in probe s4 (check
  `host_eager_WB_CoinFlip_shown_while_lose_pending`): widget is visible while the
  lose script is still pending, and would already be shown if the script later
  fails/aborts even though OnFailed/OnAborted only emit `end_ability@368` or
  nothing. Exact original trigger (and whether press is possible before
  `OnCompleted/OnFailed` arrive) needs original runtime capture. The code comment
  at c73:2058 honestly marks this as unresolved; keep it that way.
- **D4 Invalid-task branch guards not modeled.** Witnesses 2, 4 (`RunScriptAsync`
  `IsValid=false` -> PopExecutionFlow, no bind) and 17 (`WaitDelay IsValid=false`
  -> PopExecutionFlow) have no host analogue; a failing script routes to OnFailed
  instead. Host `ScriptRunner` API cannot return an invalid task handle. Not
  reachable in normal play (assets present); document as residual.
- **D5 Glass restart loop skip paths not modeled.** Witnesses 24/25
  (`IsValid=false` / `DynamicCast bSuccess=false` skip `Restart@2504`) are not
  modeled: every `ctx.board_glasses` element is treated as a valid `BP_Glass`.
  Host has no invalid entries or cast failures.
- **D6 Input after `K2_EndAbility@368` (OnFailed_6F6C) accepted by host.** Probe
  s11 (6 checks, extra host-behaviour scenario not in the 27 witnesses):
  LP=2, `CS_Battle_Lose` fails -> `script_failed` + `K2_EndAbility@368`, state
  stays `BustPlayer`; a subsequent `kCoinFlipPressed` is still processed by the
  host (`coin_flip_ui`, WaitDelay, OnFinish, T25/3260). In UE, `K2_EndAbility`
  terminates the ability; whether the widget's bound `OnPressed_Event` on the
  ended ability instance can still fire is not covered by any CFG witness and is
  unresolved (`B_RUNTIME_CAPTURE`). Same model question applies after OnCompleted
  `@368` in the normal path (host relies on the delegate still firing post-EndAbility).

### Candidate tests on base `c73d1677`

Built `dg_gameplay_session_tests` against base `c73d1677`
(`cmake --build work/build-a54base --target dg_gameplay_session_tests`):
`48/50 tests passed, 12 failed checks`. Every failing check belongs to the two
stale-pin tests (`fix12_full_round_scenario_executes_decoded_scripts_via_story_runner`
3 checks, `r15_full_round_scenario_golden` 9 checks; expected 576/32/`3a80607f...`
vs actual 597/153/`d4693f73...`), matching owner a13's claim note that fix12b
refreshes those pins. All F3/F4 tests pass: `fix12_bust_player_story_runner_args_and_t25`,
`fix12_bust_player_t23_waits_for_on_completed_and_on_aborted`,
`fix12_bust_player_on_failed_distinct_from_on_aborted_and_on_completed`,
`fix12_bust_player_rng_coin_flip_deterministic_and_overridable`,
`r15_bust_player_decision_branches`, `fix12_bust_both_draw_coin_flow_deferred`,
`fix12_bustbartender_result_lifecycle_and_script_choice` (full log in
`reports/evidence/fix12b/agent-54/base_c73_session_tests.txt`).

### Witness coverage map (27 witnesses)

| # | Witness id | Covered by |
|---|---|---|
| 1 | activate_lp0_runscript_cs_event_020_00 | s1 (19 checks) |
| 2 | activate_lp0_runscript_invalid_pop | D4 static |
| 3 | activate_lp_nonzero_runscript_cs_battle_lose | s4 (26; D3 caveat) |
| 4 | activate_lp_nonzero_runscript_invalid_pop | D4 static |
| 5 | callback_8de_onstarted_noop | static note (host registers no OnStarted) |
| 6 | callback_8de_onfailed_noop | s2 (10) |
| 7 | callback_8de_onaborted_gameover | s3 (9) |
| 8 | callback_8de_oncompleted_gameover | s1 (19) |
| 9 | callback_6f6c_onstarted_noop | static note |
| 10 | callback_6f6c_onaborted_noop | s5 (8) |
| 11 | callback_6f6c_oncompleted_endability | s4 (26) |
| 12 | callback_6f6c_onfailed_endability | s6 (8) |
| 13 | start_coinflip_creates_wb_coinflip_widget | s4 (26; D3 caveat) |
| 14 | onpressed_event_remove_then_result | s4 press, s7 |
| 15 | result_first_call_runs_body | s4 press, s7 |
| 16 | result_second_call_is_noop | s7 duplicate press |
| 17 | result_first_call_waitdelay_invalid_returns | D4 static |
| 18 | bust_direct_lp0_gameover | s10 via OnFinish false -> Bust |
| 19 | onfinish_false_bust_lp0_gameover | s10 (10) |
| 20 | onfinish_false_bust_lp0_second_call_noop | static (bust_done_; unreachable via API) |
| 21 | onfinish_false_bust_lp_nonzero_searchmode | s9 (13) |
| 22 | onfinish_true_win_zero_glasses_turn_end_choise | s8 (6) |
| 23 | onfinish_true_win_glass_restart_loop_once | s7 (21; D2/D5 caveats) |
| 24 | onfinish_true_win_glass_invalid_skips_restart | D5 static |
| 25 | onfinish_true_win_glass_cast_fail_skips_restart | D5 static |
| 26 | stub_onpressed_event_0_pops_sentinel | static note (no host binding) |
| 27 | stub_onpressed_event_1_pops_sentinel | static note (no host binding) |

## Changes

Added on branch `agent-54/help-fix12b` (based on `c73d1677`):

- `tools/parity/fix12b_agent54/f3f4_witness_probe.cpp` — standalone F3/F4 witness
  probe (11 scenarios, 136 checks; records full session trace, script calls,
  presentation log, and per-scenario divergence strings D1–D6). Supports both
  `PresentationService` variants (`call_widget_function` sink on 6ae/`out_coin_ui`
  sink on c73, `mark_fam_won` bool/void) via compile-time detection.
- `tools/parity/fix12b_agent54/run_f3f4_probe.ps1` — builds the probe against an
  existing candidate Ninja build directory (compile flags/link libs extracted from
  `build.ninja` `dg_gameplay_session_trace` blocks; does not modify candidate tree).
- `reports/evidence/fix12b/agent-54/probe_c73d1677.json`,
  `reports/evidence/fix12b/agent-54/probe_6ae1b8c0.json` — observed probe results
  (byte-identical, sha256 `68c0bad1...`).
- `reports/evidence/fix12b/agent-54/base_c73_session_tests.txt` — full output of
  `dg_gameplay_session_tests.exe` built on `c73d1677` (48/50, 12 stale-pin checks).
- `reports/helpers/fix12b-agent-54.md` — this report.

No production source, tests, pins, or other agents' files were modified.

## Verification

All commands run on agent-54 RDP (Windows, `C:\dgps4-a54`) on 2027-01-01:

1. Base worktree/build:
   - `git -C repo worktree add --detach work/wt-a54base c73d1677` (HEAD `c73d1677`,
     "owner a20: integrate base a57 R3 F3/F4 F5 F7 + F1/F2 union").
   - `cmake -S work/wt-a54base -B work/build-a54base -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON -DDG_AUDIO_BUILD_TESTS=ON -DDG_PLATFORM_BUILD_TESTS=ON` (configured in 5.4 s).
   - `cmake --build work/build-a54base --target dg_gameplay_session_trace` -> 139/139 steps, linked `bin/dg_gameplay_session_trace.exe`.
2. Probe on `c73d1677`:
   - `pwsh -NoProfile -File work/a54_probe/run_f3f4_probe.ps1 -BuildDir work/build-a54base -CandidateRoot work/wt-a54base -OutJson work/a54_probe/probe_c73.json`
   - output: `mark_fam_won_signature=bool call_widget_function_sink=no out_coin_ui_sink=yes`; `PASS scenarios=11 checks=136/136`; per-scenario: s1 19/19, s2 10/10, s3 9/9, s4 26/26, s5 8/8, s6 8/8, s7 21/21, s8 6/6, s9 13/13, s10 10/10, s11 6/6; rc=0.
3. Probe on `6ae1b8c0`:
   - same script with `-BuildDir work/build-a54v -CandidateRoot work/wt-a54v -OutJson work/a54_probe/probe_6ae.json`
   - output: `mark_fam_won_signature=bool call_widget_function_sink=yes out_coin_ui_sink=no`; `PASS scenarios=11 checks=136/136`; rc=0.
   - Both JSON outputs identical sha256 `68c0bad19efe9c0bba39f670bba56fc647a29b54c72c0c2c63bc62a79dcd6fab`.
4. Base unit tests: `cmake --build work/build-a54base --target dg_gameplay_session_tests` (7 steps) then
   `work/build-a54base/bin/dg_gameplay_session_tests.exe` -> `Summary: 48/50 tests passed, 12 failed checks`, rc=1, only the two stale-pin tests listed above; all 4 `fix12_bust_player_*` tests OK.
5. Witness source: `reports/evidence/fix12/agent-54/fix12_agent54_bust_player_cfg.json`
   digest `791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c`; offsets
   compared for witnesses 3, 8, 11, 12, 13, 14, 15, 19, 21, 22, 23 (see Findings).
6. Not run / BLOCKED: original runtime capture and PS4 console execution (no
   hardware/emulator runtime); original-exe live trace for RandomBool stream and
   Start CoinFlip caller (D1/D3/D6) remain open.

## Handoff / Next steps

- Owner a13: the F3/F4 logic on base `c73d1677` needs **no code change** for the
  observed witness paths; when `agent-13/fix12b` is pushed, re-run
  `tools/parity/fix12b_agent54/run_f3f4_probe.ps1` against the exact-head build
  and confirm 136/136 (or report differences).
- Keep D1–D6 visible in the fix12b/final report: D1 RandomBool equivalence
  (BLOCKED live capture), D2 Shuffle/Restart trace-only (real glass placement
  service not implemented in host), D3 Start CoinFlip external trigger unresolved
  (host eager trigger is a wiring hypothesis; widget shown before Lose script
  resolves), D4/D5 invalid-task/cast-skip guards unmodeled, D6 post-EndAbility@368
  input accepted by host (unresolved in original). None is a fake pass; all 27
  witnesses are accounted for above.
- Do not duplicate this probe work in other helper rounds; agent-21/a44/a58 cover
  F5 scoring/GameOver lifecycle, agent-23 covered a generic lifecycle probe.
- Runtime residuals stay BLOCKED until original/PS4 capture is available; do not
  mark them PASS.
