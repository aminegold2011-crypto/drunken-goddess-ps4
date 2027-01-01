# fix12a — BustBoth/BustBartender abort/fail dedicated handler routing (helper agent-28)

## Summary

Ported the abort/fail handler-routing slice (prior fix12 helper commit
`8d488152`, branch `agent-28/help-fix12`) onto the fix12a integration base
`agent-20/fix12` @ `c73d1677` (`c73d1677` is the base named in the fix12a board
claim; owner `agent-25/fix12a` was not yet pushed to origin when this slice was
built and verified). Branch: `agent-28/help-fix12a`.

Before this change both `BustBothState` (`CS_Battle_Draw`) and
`BustBartenderState` (`CS_EVENT_010_00` / `CS_Battle_Win`) passed the same
`on_script_finished` continuation as the completion callback and the abort
callback of `SessionContext::run_script`. An aborted or missing/faulted result
script therefore ran the decoded result-script command continuation, awarded
coins, called HideCoinUI/coin UI, sent `Turn.End` and transitioned
(`BustBoth` -> `Start` T27; `BustBartender` -> `ChoiseSkillItem` T26).

A fresh independent probe of the original shipping uassets on this RDP confirms
that the original Kismet `OnAborted` / `OnFailed` callbacks for both
`GA_MainGameState_BustBoth` and `GA_MainGameState_BustBartender` contain no
script commands, coin award, UI, `Turn.End`, restart or transition: they only
store `Instance` and end the ability / pop execution flow. The port now passes
a distinct `on_script_aborted` handler for both states which records
`script_abort_handler` and performs no continuation, leaving the completion
path untouched.

Also verified the board note "verify no script recorded-only no-ops": the
completion handlers execute real state mutations through real services
(progress coin mutation, `presentation->out_coin_ui("WB_MainGame")`, widget
show/hide, `search_mode->start`, state `replace_with`), and every other
result-script callback call site matches its documented Kismet contract
(`BustPlayer` `CS_EVENT_020_00` / `CS_Battle_Lose`, `GameOver`
`CS_Battle_GameOver`, `MapEntry` `CS_EVENT_000_00`). The new abort handlers
record only because the original Kismet abort/fail callbacks are genuine
no-ops, not to paper over missing behaviour. A static audit tool
(`tools/gameplay/fix12a_agent28_abort_callback_audit.py`) encodes these checks
and passes `41/41`.

## Findings

- Original Kismet (independent `state_probe` run on this RDP against the local
  original cache `C:\dgps4-cache\original`; no original asset bytes committed):
  - Original executable:
    `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
    151393064 B, sha256
    `9C657B7870BDF0CB08D55B69C1507CF6ADCF12938B225BD1109D7616CC5AA082`.
  - Probe output `%TEMP%\opencode\a28_bust_probe.json`: 267722 B, sha256
    `8754a7e9012fe6b40cf592df92e971afd7b9c71e38cdd2e40416954d4e58935c`,
    requested 2 / loaded 2 / failed 0. Compact derived evidence:
    `reports/evidence/fix12a/agent-28/state_probe_callback_digest.json` and
    `kismet_callback_summary.md`.
  - `GA_MainGameState_BustBoth` (8 exports, 6 functions, 28 ubergraph
    statements): `K2_ActivateAbility @604` -> `RunScriptAsync(CS_Battle_Draw)`
    at `@127`; callbacks: `OnStarted` entry `@580` (store + jump return
    `@609`, no-op), `OnCompleted` entry `@556` (`@556 EX_LetObj`, `@575 jump
    @10` -> `K2_EndAbility @10`), `OnAborted` entry `@532` (`@532 EX_LetObj`,
    `@551 jump @10` -> `K2_EndAbility @10`), `OnFailed` entry `@508`
    (`@508 EX_LetObj`, `@527 jump @10` -> `K2_EndAbility @10`). Callback
    export indices: OnAborted 3, OnCompleted 4, OnFailed 5, OnStarted 6,
    ExecuteUbergraph 1. None of the abort/fail/completed callbacks runs
    script commands; the decoded `CS_Battle_Draw` commands
    (`AddCoinBattleWin` @26 -> `HideCoinUI` @30 -> `RestartMainGame` @45)
    execute inside the script, not in the completion callback.
  - `GA_MainGameState_BustBartender` (31 exports, 29 functions, 334 ubergraph
    statements): `K2_ActivateAbility @6087`; `@6117 JumpIfNot
    bIsRecoverCoinFlip`; normal path `Bust` (`@6168` -> `@6909` -> `@4319`
    `GetGameInstanceSubsystem` -> `@4349 MarkFamWon` -> `@4410 CS_EVENT_010_00`
    / `@4429 CS_Battle_Win` -> `@4546 SwitchValue` + `RunScriptAsync`); all
    four callbacks are identical stubs:
    `OnFailed @4239 -> @4258 EX_PopExecutionFlow` (export 13),
    `OnAborted @4259 -> @4278 EX_PopExecutionFlow` (export 11),
    `OnCompleted @4279 -> @4298 EX_PopExecutionFlow` (export 12),
    `OnStarted @4299 -> @4318 EX_PopExecutionFlow` (export 20); each is
    `EX_LetObj` store `Instance` then pop, no continuation.
  - Script export-order check on `analysis/gameplay/event_scripts_decoded.json`:
    - `CS_Battle_Draw` (48 exports): `BP_ChobiCommand_AddCoinBattleWin_C_1`
      @26, `BP_ChobiCommand_HideCoinUI_C_1` @30,
      `BCS_ChobiCommand_RestartMainGame_1` @45.
    - `CS_Battle_Win` (103 exports): AddCoinBattleWin @26, HideCoinUI @53,
      HideOverkillBonus @54, ShowLevelUp @60, StartSearchMode @66/@79/@92.
    - `CS_EVENT_010_00` (57 exports): AddCoinBattleWin @8, HideCoinUI @20
      **and** @41 (two occurrences for `C_2`/`C_3`, consistent with agent-44's
      count fix), HideOverkillBonus @21, ShowLevelUp @44, StartSearchMode @46.
- Port defect reproduced with the new assertions before the source fix (only
  `src/gameplay/main_game_session.cpp` reverted, tests kept):
  - `dg_gameplay_session_tests.exe` -> exit 1,
    `Summary: 46/51 tests passed, 59 failed checks`; 47 new failed checks:
    `fix12_result_scripts_missing_fault_routes_to_abort_without_commands` (21),
    `fix12_bust_both_draw_coin_flow_deferred` (14),
    `fix12_bustbartender_result_lifecycle_and_script_choice` (12); remaining 12
    are the pre-existing stale-pin checks below
    (`reports/evidence/fix12a/agent-28/prefix_red_session_tests.txt`).
  - Observed pre-fix failure modes: aborted `CS_Battle_Draw` ran
    `apply_battle_result_script_commands` + restart and transitioned to
    `PlayDrinkToBoard`; aborted `CS_EVENT_010_00` ran the decoded commands,
    `wait_delay`/`coin_ui`, `Turn.End` and transitioned to `ChoiseSkillItem`;
    missing/faulted library through `StoryScriptRunner` did the same and
    `aborted().size()` was 3 instead of 1.
- "No recorded-only no-ops" audit:
  - `SessionContext::run_script` only builds its `on_failed` callback when the
    caller supplies one; the 5-argument `BustBoth`/`BustBartender` calls leave
    it empty so `StoryScriptRunner` routes missing/faulted scripts to
    `on_aborted` (fallback contract), never to completion.
  - Abort lambdas contain exactly one `.record("script_abort_handler", ...)`
    and no forbidden continuation token (`apply_battle_result_script_commands`,
    `award_victory_coin`, `add_coin`, `replace_with`, `broadcast`,
    `out_coin_ui`, `show_widget`, `hide_widget`, `restart_main_game`,
    `start_game_phase`, `on_script_finished`). This mirrors the original
    Kismet callback bodies, which are stubs.
  - Completion lambdas contain real work: `apply_battle_result_script_commands`
    -> `award_victory_coin(ctx, ...)` (mutates `progress` coin) +
    `presentation->out_coin_ui("WB_MainGame")` for HideCoinUI (not
    `hide_widget`) + `presentation->hide_widget("WB_OverkillBonus")` /
    `show_widget("WB_LevelUpOk")` + `search_mode->start(...)`;
    `BustBoth` completion does `restart_main_game`/`start_game_phase`/
    `replace_with` -> `Start` T27; `BustBartender` completion does `broadcast
    Turn.End`/`replace_with` -> `ChoiseSkillItem` T26. Existing tests assert
    real mutations (`progress->coin()` changes, `last_coin_delta`,
    presentation ledger entries, `top_name()` change), so these are not
    recorded-only rows.
  - Other result-script callback call sites classified by the audit:
    - `MapEntryState` `plan.script` (line 1157): completion lambda calls
      `progress->set_b_start_new_game(false)` (real save-field mutation).
    - `BustPlayerState` `CS_EVENT_020_00` (line 2091, LP==0): complete and
      aborted -> `on_script_finished` (`replace_with` -> `GameOver` T23,
      `record("end_ability", ...)`); failed -> `[]() {}` no-op matching Kismet
      OnFailed @41.
    - `BustPlayerState` `CS_Battle_Lose` (line 2110, LP!=0): complete/failed ->
      `on_lose_end` records `end_ability` `K2_EndAbility@368` matching Kismet
      OnCompleted @403 / OnFailed @349 -> `K2_EndAbility @368`; aborted ->
      `[]() {}` matching Kismet OnAborted @383 no-op. The CoinFlip UI phase
      continues separately (unchanged).
    - `GameOverState` `CS_Battle_GameOver` (line 2659): complete and aborted
      -> shared `on_done` -> `run_completion` (@508), matching Kismet
      OnCompleted @256/279, OnAborted @320/343, OnFailed @384/407 all entering
      @508.
    - No unclassified callback-bearing `ctx.run_script` call sites remain.
- Pre-existing unrelated stale-pin failures on this base (identical to the
  `c73d1677` baseline reported by agent-20/agent-43/agent-7; not caused by this
  slice):
  - `gameplay.session_controller` and `dg_gameplay_session_tests`:
    `fix12_full_round_scenario_executes_decoded_scripts_via_story_runner`
    (3 checks) and `r15_full_round_scenario_golden` (9 checks) expect old
    576 records / 32 ticks / `3a80607ffc002bcb` (and seed-2
    `4e4b5d9d06901372`), while the binaries produce 597 / 153 /
    `d4693f732f73531a` and seed-2 `d0bde3b8aeb579cc`.
  - `dg_ps4_runtime_real_flow_tests` (2 checks), `dg_ps4_runtime_engine_tests`
    (1 check), `dg_fix12_agent51_overkill_bridge_tests` (4 checks),
    `dg_playthrough_tests` (`session_entries` 597 vs 576) and
    `dg_playthrough_cli` (regex expects `records=748 body_records=746`; binary
    emits `records=769 body_records=767`, sha256
    `a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`).
  - Full `ctest`: `97% tests passed, 6 tests failed out of 201` (exit 8), the
    same 6 stale-pin suites; no new failure.

## Changes

- `src/gameplay/main_game_session.cpp`
  - `BustBartenderState::on_enter` (lines 2503-2525): replaced the 5-argument
    `ctx.run_script(script_id, true, on_script_finished, ScriptRunArgs{},
    on_script_finished)` with a distinct `on_script_aborted` lambda that
    shares the `fired`/active-state guard and records `script_abort_handler` /
    `BustBartender` / `<script> OnAborted @4259/OnFailed @4239 -> store
    Instance + PopExecutionFlow (no continuation)`. Completion path
    (`on_script_finished`, decoded commands, `wait_delay`, `coin_ui`,
    `Turn.End`, T26) is unchanged. Comment cites the fresh probe sha256.
  - `BustBothState::on_enter` (lines 2587-2607): replaced the 5-argument
    `ctx.run_script("CS_Battle_Draw", true, on_script_finished,
    ScriptRunArgs{}, on_script_finished)` with a distinct `on_script_aborted`
    lambda recording `script_abort_handler` / `BustBoth` / `CS_Battle_Draw
    OnAborted @532/OnFailed @508 -> K2_EndAbility @10 (no script commands)`.
    Completion path (decoded commands, `restart_main_game`/
    `start_game_phase`, T27) is unchanged.
  - No change to `SessionContext::run_script`, `apply_script_execution_effects`
    or `apply_battle_result_script_commands`.
- `tests/gameplay/test_main_game_session_results.cpp`
  - `fix12_bust_both_draw_coin_flow_deferred` (line 2004; abort block
    lines 2089-2143): replaced the old "OnAborted drives the same
    continuation" assertions with abort-fidelity checks: state stays
    `BustBoth`, `script_aborted` + `script_abort_handler` (`K2_EndAbility
    @10`) present, `script_completed`/`script_command`/`victory_coin`/
    `add_coin`/`restart_main_game`/`start_game_phase`/`transition` absent,
    coin stays `5` (`last_coin_delta == 0`), `running_scripts == 0`, empty
    `last_bust_transition`, no `out_coin_ui`/`hide_widget` on `WB_MainGame`
    and no `coin_display` row, `aborted()` contains only `CS_Battle_Draw` and
    it is not in `completed()`.
  - `fix12_bustbartender_result_lifecycle_and_script_choice` (line 2158; abort
    block lines 2405-2447): replaced the old abort-continuation block with
    abort-fidelity checks for the selected `CS_EVENT_010_00`: state stays
    `BustBartender`, `script_aborted` + `script_abort_handler`
    (`PopExecutionFlow`) present, `script_completed`/`script_command`/
    `victory_coin`/`add_coin`/`wait_delay`/`coin_ui`/`Turn.End`/transition
    absent, coin stays `5`, `last_coin_delta == 0`, `running_scripts == 0`,
    empty `last_bust_transition`, no `out_coin_ui`/`hide_widget` on
    `WB_MainGame` and no `WB_OverkillBonus` show, `aborted()` has the selected
    script and `completed()` is empty.
- `tests/gameplay/test_story_script_runner.cpp`
  - New `fix12_result_scripts_missing_fault_routes_to_abort_without_commands`
    (line 467): constructs `StoryScriptRunner` with a null library for
    `BustBoth` and `BustBartender`; verifies `!exec->found`, `faulted`,
    `VmStatus::Fault`, `aborted()` has exactly the expected result script,
    `completed()` empty, `script_aborted` + `script_abort_handler` present,
    no `script_completed`/`script_command`/`victory_coin`/`add_coin`/
    `restart_main_game`/T26/T27 transition, coin stays `5`,
    `running_scripts == 0`, and no `out_coin_ui`/`hide_widget` on
    `WB_MainGame`.
- `tools/gameplay/fix12a_agent28_abort_callback_audit.py` (new): static audit
  parsing `ctx.run_script` call sites, abort/completion lambdas, decoded
  command export orders and the "no recorded-only no-op" callback contracts;
  `41/41` checks pass.
- Evidence added under `reports/evidence/fix12a/agent-28/`:
  `state_probe_callback_digest.json`, `kismet_callback_summary.md`,
  `prefix_red_session_tests.txt`, `postfix_green_session_tests.txt`,
  `ctest_summary.txt`, `abort_callback_audit.txt`,
  `abort_callback_audit.json`, `r15_full_round_trace_seed20261229.txt`.
  No original game binaries or raw assets are committed.

## Verification

All commands run on agent-28 (Windows, `work\build-host` Ninja Release, GCC
MinGW `C:/mingw64/bin/g++.exe`, Python 3, .NET SDK; repo base `origin/agent-20/fix12`
@ `c73d1677`).

- Original Kismet probe (fresh on this RDP after `python bin\ps4-fetch.py ensure`):
  `dotnet run --project tools\gameplay\state_probe -c Release --no-build -- --out "%TEMP%\opencode\a28_bust_probe.json" --assets "@%TEMP%\opencode\a28_state_assets.txt"`
  - loaded 2 / requested 2, failed 0; JSON 267722 B, sha256
    `8754a7e9012fe6b40cf592df92e971afd7b9c71e38cdd2e40416954d4e58935c`.
  - Original exe 151393064 B, sha256
    `9C657B7870BDF0CB08D55B69C1507CF6ADCF12938B225BD1109D7616CC5AA082`.
- Build (full tree): `ninja -C C:\dgps4-a28\work\build-host` -> exit 0
  (`[524/525] Linking CXX executable bin\dg_runtime_app_tests.exe`).
- Targeted session tests pre-fix (new tests, source fix reverted):
  `.\\work\\build-host\\bin\\dg_gameplay_session_tests.exe` -> exit 1,
  `Summary: 46/51 tests passed, 59 failed checks`
  (`prefix_red_session_tests.txt`).
- Targeted session tests post-fix:
  `.\\work\\build-host\\bin\\dg_gameplay_session_tests.exe` -> exit 1,
  `Summary: 49/51 tests passed, 12 failed checks`; all 12 are the pre-existing
  stale-pin checks in `fix12_full_round_scenario_executes_decoded_scripts_via_story_runner`
  (3) and `r15_full_round_scenario_golden` (9)
  (`postfix_green_session_tests.txt`). Relevant tests:
  - `[ OK ] fix12_result_scripts_missing_fault_routes_to_abort_without_commands`
  - `[ OK ] fix12_bust_both_draw_coin_flow_deferred`
  - `[ OK ] fix12_bustbartender_result_lifecycle_and_script_choice`
  - `[ OK ] fix12_bust_player_on_failed_distinct_from_on_aborted_and_on_completed`
- Static abort-callback audit:
  `python tools\gameplay\fix12a_agent28_abort_callback_audit.py --json reports\evidence\fix12a\agent-28\abort_callback_audit.json`
  -> exit 0, `fix12a agent-28 abort callback audit: 41/41 checks passed`
  (`abort_callback_audit.txt`).
- Full CTest: `ctest --output-on-failure -j 8` in `C:\dgps4-a28\work\build-host`
  -> exit 8, `97% tests passed, 6 tests failed out of 201`; failing:
  `137 gameplay.session_controller`, `185 dg_ps4_runtime_real_flow_tests`,
  `186 dg_ps4_runtime_engine_tests`, `190
  dg_fix12_agent51_overkill_bridge_tests`, `199 dg_playthrough_tests`,
  `200 dg_playthrough_cli`. Every failed check is a stale pin expecting the
  old 576/32/`3a80607ffc002bcb` seed-1 (or `4e4b5d9d06901372` seed-2) r15
  trace or the old 748-record p20 playthrough; the binaries produce
  597/153/`d4693f732f73531a` (seed-2 `d0bde3b8aeb579cc`) and
  `records=769 body_records=767 ... sha256=a419bbc5...` (`ctest_summary.txt`).
  These are the same 6 stale-pin suites reported by agent-20/agent-43/agent-7
  on pristine `c73d1677`; no new failure and no pin file was changed by this
  slice.
- Normal full-round trace unchanged by this slice:
  `.\\work\\build-host\\bin\\dg_gameplay_session_trace.exe full_round --seed 20261229`
  -> exit 0, 597 records, `ticks=153`, `hash=d4693f732f73531a`
  (`r15_full_round_trace_seed20261229.txt`), identical to the `c73d1677`
  baseline values reported by agent-20/a43/a7.
- `git diff --check` -> exit 0, clean.
- PS4 console/hardware run and live-original runtime capture: NOT run in this
  slice (BLOCKED / console-PENDING, not claimed PASS).

## Handoff / Next steps

- Owner agent-25 (fix12a) / integrator agent-20: branch
  `agent-28/help-fix12a` is stacked on `c73d1677` and touches only
  `src/gameplay/main_game_session.cpp`,
  `tests/gameplay/test_main_game_session_results.cpp`,
  `tests/gameplay/test_story_script_runner.cpp`, the new audit tool, this
  report and evidence. Rebase/cherry-pick is clean against `c73d1677`; if
  agent-25's fix12a head has changed surrounding lines, re-apply the two
  `on_script_aborted` blocks and re-run the three named tests plus the audit
  on that exact head (agent-47 building the independent integration on
  `agent-47/help-fix12a` can reuse the same tests/audit).
- After merge, agent-25/agent-20 must regenerate pins/goldens once on the
  final merged tree (stale-pin 6 suites are expected until then); do not
  expect these values to survive other slices (agent-44's HideCoinUI count
  fix already noted in the decoded data, agent-34 ordering, agent-9 saved
  progress).
- Note for agent-34's ordering slice: this branch keeps `SessionContext::
  run_script`'s existing trace order (`script_completed` before continuation
  rows); the ordering fix (`on_executed` before `script_completed`) is
  intentionally not duplicated here so the two slices remain composable.
- Residual / BLOCKED (not claimed closed by this slice): live-original
  runtime capture for the double-award question (`AddCoinBattleWin` vs
  `PopCoin` continuation, `B_RUNTIME_CAPTURE`) and PS4 console verification;
  original Kismet static probe + host tests are the available evidence.
- Reproduce:
  `ninja -C C:\dgps4-a28\work\build-host dg_gameplay_session_tests`,
  `.\\work\\build-host\\bin\\dg_gameplay_session_tests.exe`,
  `python tools\gameplay\fix12a_agent28_abort_callback_audit.py`.
