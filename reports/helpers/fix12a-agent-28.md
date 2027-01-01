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

## Round 3 (2026-01-01) - integrated owner head verification, pin refresh and green ctest

### Summary (Round 3)

Owner branch `origin/agent-25/fix12a` was pushed at `6ed3fe0f` and already
contains a6's HideCoinUI ordering, a56's restart round semantics, my round-2
abort/fail routing (`5c187a6d`) and a34's result-script command ordering
(`6ed3fe0f`). I merged it into `agent-28/help-fix12a` (`0d45ed3a`, tree
identical to `6ed3fe0f`, verified with `git diff --stat origin/agent-25/fix12a`)
and audited that exact tree. Two verified findings:

1. Owner head `6ed3fe0f` claims "refresh r15/p20 traces, pins, golden, docs,
   tests and evidence" in its commit message, but its diff touches only 17
   files (2 src, 2 gameplay tests, agent-34 reports/evidence) and no
   pin/trace/golden/doc file. A fresh Release build on that tree is RED:
   `dg_gameplay_session_tests.exe` 59/61 tests / 8 failed checks, and ctest
   6/204 failed - all stale pins (`597`/`a6ce4727d645f155`/`records=769
   body_records=767`) against the tree's actual values.
2. The shared pin refresh tool `tools/parity/fix12_pin_consistency_audit.py`
   had a gap: it registered `test_playthrough.cpp` audio/script/session-entry
   pins but not `session_ticks` or `session_trace_hash`, so even after
   `--refresh` `#202 dg_playthrough_tests` stayed red (`a6ce4727d645f155` at
   `tests/playthrough/test_playthrough.cpp:153`). It also reported 5 advisory
   stale agent-21 reference-flow pins plus old values in the reference-flow
   evidence JSON.

I added the two missing pins (41 checked now), refreshed all values on
`6ed3fe0f`, regenerated the agent-21 reference-flow evidence live on this
host, updated my abort/ordering audit tool for the integrated 7-arg
`run_script` form (57/57 + 5 unit tests), and re-ran verification: build exit
0, `dg_gameplay_session_tests.exe` 61/61, ctest 204/204 (100%), pin audit
PASS 41/41 + 3/3 artifacts, reference flow 63/63 deterministic.

### Findings (Round 3)

- Actual r15/p20 values on `6ed3fe0f` (fresh binaries, confirmed independently
  by pin audit and determinism):
  - r15 `full_round --seed 20261229`: `entries=598 ticks=153 hash=84d8b725fc947348`,
    normalised file 37580 B, `sha256=4417b1ab7c413e494a58e9f52f5be95bf6a094f9b80d6d9c3bed40472ee91ec2`.
  - r15 seed 12345: `entries=598 ticks=153 hash=e8295db5d337a882`,
    `sha256=d59f5e2cc99778fd3d9f5a42b578ef79e88f9a3e6d6e83a159b00206c901ea9b`.
  - p20 playthrough: `records=770 body_records=768 bytes=106429
    sha256=a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77
    final_tick=2795 deterministic=True`; summary counters
    `session_entries=598 session_ticks=153
    session_trace_hash=84d8b725fc947348 script_executions=56
    script_commands_executed=974 audio_cue_records=13 audio_cue_bgm=4
    audio_cue_one_shot=9 audio_cue_scripts=4`.
  - Reference flow regenerated with
    `python tools/parity/p20_agent21_reference_flow/run_reference_flow.py --build-dir C:\dgps4-a28\work\build-host --output C:\dgps4-a28\work\a28_r3c_reference_flow_trace.jsonl --evidence analysis/parity/p20_agent21_reference_flow_evidence.json`
    -> `records=818 bytes=146463 sha256=e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219 runs=2 deterministic=true checks=63 passed`.
- F1/F2 independent evidence on the refreshed tree:
  - Original shipping exe present: 151393064 B, sha256
    `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
    `python tools/parity/fix12_script_command_spec.py --exe <exe>` PASS:
    81 script checks + 7 exe checks, anchors 23/23, classes 57/57, canonical
    spec sha256 `9aeead55b88c626f33c6e59b1e382f674469ee595e47ebed338554c2ca670dc3`.
    Decoded result-flow orders match a6/a34:
    - `CS_EVENT_010_00`: `ShowOverkillBonus@7, AddCoinBattleWin@8, Wait@9,
      HideCoinUI@20, HideOverkillBonus@21, Wait@29, Wait@38, HideCoinUI@41,
      ShowLevelUp@44, StartSearchMode@46, Wait@49`.
    - `CS_Battle_Win`: `... ShowOverkillBonus@25, AddCoinBattleWin@26 ...
      HideCoinUI@53, HideOverkillBonus@54 ... ShowLevelUp@60,
      StartSearchMode@66/79/92`.
    - `CS_Battle_Draw`: `Wait@16, AddCoinBattleWin@26 ... HideCoinUI@30 ...
      RestartMainGame@45`.
  - r15 trace rows 361-377 (in `r3_f1_f2_order_witness.json` and
    `r15_full_round_trace_r3_seed20261229.txt`): `MarkFamWon=true ->
    CS_EVENT_010_00` (line 361) -> `ShowOverkillBonus` (363) ->
    `AddCoinBattleWin ...` (364) -> `victory_coin base=800 coins=1600` (365)
    -> `add_coin amount=1600 coin=0->1600` (366) -> `HideCoinUI` (367) ->
    `HideOverkillBonus` (368) -> `HideCoinUI` (369) -> `ShowLevelUp` (370) ->
    `StartSearchMode win=true` (371) -> `search_mode_start` (372) ->
    `script_completed` (373) -> `wait_delay Delay=3.0` (374) -> `coin_ui
    WB_MainGame Out Coin UI -> OnPressedAccept` (375) -> `Turn.End` (376) ->
    `T26 ChoiseSkillItem` (377). p20 trace repeats the same T26 sequence at
    tick 2590 (lines 491-510).
  - a34 ordering + round-2 abort slice: `tests/parity/test_fix12a_agent28_abort_callback_audit.py`
    5/5 pass (4 mutation controls: completion reused as abort, body after
    `script_completed`, abort lambda calling body, HideCoinUI-after-overkill
    count reverted). Audit 57/57 on `6ed3fe0f`: `BustBothState_split_7arg_call`
    line 2742 plus BustBartender 7-arg calls, distinct `on_script_aborted`,
    empty `on_failed`, `body()` before `script_completed`, abort lambda skips
    body, a6 split around HideOverkillBonus verified.
  - a56 T27 restart slice: `fix12a_agent56_restart_audit.py --exe <exe>` 26/26;
    regression test `fix12a_bust_both_restart_keeps_round_and_level_runtime`
    OK in the 61/61 session run.
  - a6 coin-flow order audit: 93/93 (decoded sha256
    `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`).

### Changes (Round 3)

- Commit `e60e411e` (audit tool + unit tests):
  - `tools/gameplay/fix12a_agent28_abort_callback_audit.py` updated for the
    integrated owner tree: 7-arg split `run_script(script, true,
    on_script_completed, ScriptRunArgs{}, on_script_aborted, {},
    execute_script_body)`; `execute_script_body` must guard active state and
    call `apply_battle_result_script_commands`; `body()` must run before
    `script_completed`; abort lambda must not call body; completion
    continuation required tokens per split form (BustBoth: `replace_with`,
    `StateIndex::Start`, `"T27"`, `runs_restart_main_game`; BustBartender:
    `broadcast`, `kTurnEnd`, `wait_delay`, `coin_ui`,
    `StateIndex::ChoiseSkillItem`, `"T26"`); a6 split checks
    (`hide_coin_ui_after_overkill_count` default 0, CS_EVENT_010_00 = 1;
    `emit_hide_coin_ui` order around HideOverkillBonus before ShowLevelUp;
    decoded CS_EVENT_010_00 HideCoinUI=[20,41] with HideOverkillBonus=[21];
    CS_Battle_Win HideCoinUI=[53] < HideOverkillBonus=[54]).
  - New `tests/parity/test_fix12a_agent28_abort_callback_audit.py` (5 tests).
- Commit `a029955b` (pin refresh + reference flow + evidence):
  - `tools/parity/fix12_pin_consistency_audit.py`: added the missing PINS for
    `tests/playthrough/test_playthrough.cpp` `session_ticks` and
    `session_trace_hash` (39 -> 41 pins).
  - `python tools/parity/fix12_pin_consistency_audit.py --build-dir ..\work\build-host --refresh`
    rewrote: `analysis/gameplay/r15_full_round_trace.txt`,
    `analysis/parity/p20_full_playthrough.trace.jsonl`,
    `analysis/parity/p20_trace_golden.json`,
    `tests/gameplay/test_main_game_session_scenario.cpp`,
    `tests/gameplay/test_story_script_runner.cpp`,
    `tests/parity/test_p20_agent47_scoring_flow_audit.py`,
    `tests/playthrough/CMakeLists.txt`, `tests/playthrough/test_playthrough.cpp`,
    `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`,
    `tests/ps4_app/test_runtime_engine.cpp`,
    `tests/ps4_app/test_runtime_real_flow.cpp`,
    `tools/parity/p20_agent47_scoring_flow_audit.py`.
  - Reference flow: regenerated `analysis/parity/p20_agent21_reference_flow_evidence.json`;
    updated stale 597/`a6ce4727d645f155` pins to 598/`84d8b725fc947348` in
    `tools/parity/p20_agent21_reference_flow/run_reference_flow.py` (entries,
    trace hash, step event count 598, doc string) and
    `tests/parity/test_p20_agent21_reference_flow.py` (expected metrics and
    comment) plus the save/load local-tick pins `+626/+628` -> `+627/+629`
    (`tick_offset=2556`; save tick 3183, load tick 3185 in the regenerated
    reference flow trace).
  - Evidence under `reports/evidence/fix12a/agent-28/`:
    `r3_pin_check_before_refresh.txt`, `r3_pin_refresh_initial.txt`,
    `r3_pin_refresh_final.txt`, `r3_pin_consistency_audit.txt`,
    `r3_reference_flow.txt`, `r3_script_command_spec_exe.txt`,
    `r3_agent6_order_audit.txt`, `r3_agent56_restart_audit_exe.txt`,
    `r3_abort_callback_audit.txt`, `abort_callback_audit_r3.json`,
    `r3_f1_f2_order_witness.json`,
    `r15_full_round_trace_r3_seed20261229.txt`, `r3d_session_tests.txt`,
    `r3d_ctest.txt`, `r3d_parity_unittest.txt`.

### Verification (Round 3)

- Fresh Release build on merged owner head `6ed3fe0f` (= `0d45ed3a`):
  `ninja -C work\build-host` -> exit 0, 673 steps.
- Pre-refresh failures reproduced on that exact tree:
  - `dg_gameplay_session_tests.exe` -> exit 1, `Summary: 59/61 tests passed,
    8 failed checks`: `fix12_full_round_scenario_executes_decoded_scripts_via_story_runner`
    (2 checks) and `r15_full_round_scenario_golden` (6 checks).
  - `ctest --test-dir work\build-host -j 8 --output-on-failure` -> exit 8,
    `97% tests passed, 6 tests failed out of 204`: `#139 gameplay.session_controller`,
    `#188 dg_ps4_runtime_real_flow_tests`, `#189 dg_ps4_runtime_engine_tests`,
    `#193 dg_fix12_agent51_overkill_bridge_tests`, `#202 dg_playthrough_tests`
    (`playthrough.compose_full_flow`), `#203 dg_playthrough_cli` (regex
    `ok=1 records=769 body_records=767`).
- Pin audit before my tool fix: `verdict=FAIL`, 39 checked / 0 stale reported,
  but 5 advisory reference-flow pins stale; after adding the two missing
  `test_playthrough.cpp` pins: `verdict=FAIL`, 41 checked / 1 stale
  (`tests/playthrough/test_playthrough.cpp:153 key=p20.session_hash
  captured='a6ce4727d645f155' expected='84d8b725fc947348'`) plus 5 advisory
  reference-flow pins.
- After refresh + reference-flow regeneration + rebuild:
  - `python tools\parity\fix12_pin_consistency_audit.py --build-dir ..\work\build-host`
    -> exit 0, `verdict=PASS`, `pins: 41 checked, 0 stale/missing`, all 3
    artifacts OK (r15 OK, p20 OK, golden OK), determinism true; only advisory
    LEGACY comment/historical literals remain (10, listed in
    `r3_pin_consistency_audit.txt`).
  - Reference flow: `REF_EXIT=0`, `records=818 bytes=146463
    sha256=e11f4bbe... runs=2 deterministic=true checks=63 passed`.
  - `ninja -C work\build-host` -> exit 0 (14 steps).
  - `dg_gameplay_session_tests.exe` -> exit 0, `Summary: 61/61 tests passed,
    0 failed checks` (`r3d_session_tests.txt`).
  - `ctest --test-dir work\build-host -j 8 --output-on-failure` -> exit 0,
    `100% tests passed, 0 tests failed out of 204`, 14.95 s (`r3d_ctest.txt`).
  - `python tests\parity\test_fix12_pin_consistency_audit.py` -> 9 tests OK;
    `python tests\parity\test_fix12a_agent28_abort_callback_audit.py` -> 5 tests OK;
    `python tests\parity\test_fix12_agent6_coin_flow_order_audit.py` -> 4 tests OK;
    `python tests\parity\test_p20_agent47_scoring_flow_audit.py` -> 9 tests OK.
  - Parity unittest suite (with `DG_P20_21_BUILD_DIR=C:\dgps4-a28\work\build-host`
    and `CXX=C:\mingw64\bin\g++.exe`):
    `python -m unittest discover -s tests/parity -p "test_*.py"` -> exit 0,
    `Ran 403 tests in 110.439s`, `OK (skipped=3)` (`r3d_parity_unittest.txt`).
    The agent-21 reference-flow integration tests ran live on the freshly
    built tree (63/63 oracle checks); the 3 skips are the Windows-only
    capture tests. A first run on this host had 2 failures: (a) the reference
    flow save/load local-tick pins (+627/+629 after the +1 trace entry, now
    refreshed and committed), and (b) `test_fix12_agent40_retry_writers_probe`
    full-exe check needed the optional `capstone` module (reference evidence
    has capstone 5.0.7 `writer_scan`; installed `capstone==5.0.7` with pip on
    this RDP, rerun green).
  - `git diff --check` -> exit 0 (only CRLF/LF normalization warnings from
    git).
- PS4 console/hardware and live-original runtime capture: still BLOCKED /
  console-PENDING; not claimed PASS in round 3.

### Handoff / Next steps (Round 3)

- Owner agent-25 / integrator agent-20: do NOT treat `6ed3fe0f` alone as
  green - it is red on pins. Merge/cherry-pick my round-3 commits on top of
  `6ed3fe0f` (`e60e411e` audit+test, `a029955b` pin refresh + reference-flow
  evidence + pin-tool fix) for a green 204/204 tree. Branch
  `agent-28/help-fix12a` is a fast-forward descendant of
  `origin/agent-28/help-fix12a` @ `60d3b6b2` and merges owner `6ed3fe0f`.
- If more trace-affecting slices land after this (e.g. a52's a9/a17
  saved-progress bridge), re-run the single refresh on the final merged head:
  `python tools\parity\fix12_pin_consistency_audit.py --build-dir <build> --refresh`
  and regenerate the reference flow
  (`python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --build-dir <build> --evidence analysis\parity\p20_agent21_reference_flow_evidence.json`),
  then update the reference-flow pins in `run_reference_flow.py` and
  `test_p20_agent21_reference_flow.py` if values move again.
- F1/F2 semantic checks verified on original exe + traces: HideCoinUI@20 ->
  HideOverkillBonus@21 -> HideCoinUI@41 (a6), commands before
  `script_completed` (a34), distinct no-op abort handler + body skipped on
  abort/fault (a28), T27 restart keeps round/level (a56), MarkFamWon=true ->
  single `CS_EVENT_010_00` on fresh save, default `bIsRecoverCoinFlip=false`
  without WB_CoinFlip, `out_coin_ui(WB_MainGame)` sink. Residual original
  runtime double-award capture and PS4 console evidence remain open.
