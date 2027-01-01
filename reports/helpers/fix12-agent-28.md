# fix12 — BustBoth/BustBartender abort/fail continuation fidelity (helper agent-28)

## Summary

Closed the result-script abort/fail continuation mismatch for `BustBoth` and
`BustBartender` on the corrected-polarity base `e3669f6b`
(`e3669f6b790a58703957c60c598b67f14870073f`), branch
`agent-28/help-fix12`.

Before this change both states passed the same `on_script_finished`
continuation as both the completion callback and the abort callback of
`SessionContext::run_script`. An aborted or missing/faulted result script
therefore executed decoded result-script commands, awarded coins, hid UI,
sent `Turn.End` and transitioned (`BustBoth` -> `Start` T27; `BustBartender`
-> `ChoiseSkillItem` T26). Re-probing the shipping original uassets shows the
`OnAborted`/`OnFailed` Kismet callbacks contain no script commands or
continuation; only the script itself applies its decoded command list.

The port now supplies a distinct abort handler for both states that records
`script_abort_handler` and records no decoded commands, coin award, coin/UI
continuation, `Turn.End`, restart or transition. The normal completed-script
continuation is untouched. Regression tests cover deferred abort through
`MemoryScriptRunner` and missing/faulted-script routing through
`StoryScriptRunner` for both states. This directly addresses agent-34's
requested contract in `#fix12`: `on_aborted` must not apply decoded commands,
award, restart or transition; trace `script_aborted` only; regression tests
for both states; the `StoryScriptRunner` faulted/unfinished path routes to
`on_aborted`, so the abort handler covers it.

## Findings

- Original Kismet (StateProbe on the local original cache, exe size
  `151393064` B, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`):
  - `GA_MainGameState_BustBoth` (8 exports, 6 functions, 28 ubergraph
    statements):
    - `K2_ActivateAbility @604` jumps to `@29` and calls
      `RunScriptAsync(CS_Battle_Draw)` at `@127`, wires delegates
      `OnStarted @211` .. `OnFailed @426`, and `Activate @467`.
    - `OnStarted @580` -> `@599` jumps to return `@609` (no-op).
    - `OnCompleted @556` -> `@575` jump `10` -> `K2_EndAbility @10`.
    - `OnAborted @532` -> `@551` jump `10` -> `K2_EndAbility @10`; it only
      stores `Instance` (`EX_LetObj`) then ends the ability.
    - `OnFailed @508` -> `@527` jump `10` -> `K2_EndAbility @10`; store then
      end ability only.
  - `GA_MainGameState_BustBartender` (31 exports, 29 functions, 334 ubergraph
    statements):
    - `OnFailed @4239` -> `@4258 EX_PopExecutionFlow`,
      `OnAborted @4259` -> `@4278 EX_PopExecutionFlow`,
      `OnCompleted @4279` -> `@4298 EX_PopExecutionFlow`,
      `OnStarted @4299` -> `@4318 EX_PopExecutionFlow`. All four are identical
      stubs: `EX_LetObj` stores `Instance`, then a pop/return; no commands,
      coin, UI, `Delay`, `Turn.End` or transition.
    - Activation: `K2_ActivateAbility @6087`, recover-coinflip branch `@6117`,
      `Start CoinFlip @6153` / `Bust @6168`; `Bust` (`@6909` -> `@6183` ->
      `@4319`) calls `GetGameInstanceSubsystem @4319`, `MarkFamWon @4349`,
      selects `CS_EVENT_010_00 @4410` / `CS_Battle_Win @4429`,
      `SwitchValue` + `RunScriptAsync @4546`, `IsValid @4631/@4660`, binds
      `OnStarted @4670`, `OnCompleted @4734`, `OnAborted @4798`,
      `OnFailed @4862`, `Activate @4926`, `PopExecutionFlow @4962` -> return
      `@8573`.
    - Later coin/UI continuation addresses (`CalcVictoryCoinReward @1596`,
      `AddCoin @1646`, `Delay(3.0) @1687`, `Out Coin UI @1485`,
      `OnPressedAccept @1521`, `Turn.End @875`) are not part of the
      `RunScriptAsync` callbacks.
  - Derived probe: `%TEMP%\opencode\a28_bust_probe.json`, 267722 B, sha256
    `8754a7e9012fe6b40cf592df92e971afd7b9c71e38cdd2e40416954d4e58935c`
    (loaded 2/2, failed 0); compact committed extract:
    `reports/evidence/fix12/agent-28/state_probe_callback_digest.json` and
    `kismet_callback_summary.md`. No original asset bytes are committed.
- Port defect confirmed pre-fix with new regression assertions on base
  `e3669f6b` (tests added, source unfixed):
  - `dg_gameplay_session_tests`: `Summary: 38/41 tests passed, 47 failed
    checks` (`prefix_red_tests.txt`).
  - `BustBoth` abort with deferred `MemoryScriptRunner`: aborted
    `CS_Battle_Draw` drove coin `5 -> 128` (`last_coin_delta=123`), emitted
    `script_command`, `victory_coin`, `add_coin`, `restart_main_game`,
    `start_game_phase`, hid `WB_MainGame`, transitioned to
    `PlayDrinkToBoard` (T27) and recorded completion.
  - `BustBartender` abort with deferred `MemoryScriptRunner`: aborted
    `CS_EVENT_010_00` emitted `victory_coin`/`add_coin`, `HideOverkillBonus`,
    `wait_delay`, transitioned to `ChoiseSkillItem` (T26) and recorded
    completion.
  - Missing/faulted library through `StoryScriptRunner`: both states ran the
    continuation and transitioned (`BustBoth` -> `PlayDrinkToBoard`,
    `BustBartender` -> `ChoiseSkillItem`); `aborted().size()` was 3 instead
    of 1 because follow-on state scripts also failed.
- StoryScriptRunner routing (`src/gameplay/story_script_runner.cpp` lines
  200-229): `succeeded = found && finished && !faulted`; missing, faulted or
  unfinished scripts are appended to `aborted()` and call `on_aborted`
  (never `done`). The new distinct abort handlers therefore also cover
  faulted/unfinished and missing scripts.
- Pre-existing unrelated failures: the full parity unittest run ends
  `Ran 320 tests ... FAILED (failures=4, skipped=4)`. The four failures are
  `p16_agent38` host/parity tests (`test_fam_binding_when_recovered_runtime_is_merged`,
  `test_replays_execute_byte_identically_to_goldens`,
  `test_separate_manifest_gate_passes_with_documented_coverage_gaps`,
  `test_write_corpus_regenerates_committed_files_byte_for_byte`). Stashing my
  three changed files back to pristine `e3669f6b` reproduced all four
  (`Ran 4 tests in 29.105s, FAILED (failures=4)`), so they are not caused by
  this slice.

## Changes

- `src/gameplay/main_game_session.cpp`
  - `BustBartenderState::on_enter` (lines 2162-2183): added a dedicated
    `on_script_aborted` lambda sharing the `fired` guard; if the state is
    still active it records `script_abort_handler` /
    `BustBartender` / `<script> OnAborted @4259/OnFailed @4239 -> store
    Instance + PopExecutionFlow (no continuation)`. The normal
    `on_script_finished` path (lines ~2100-2161) is unchanged.
  - `BustBothState::on_enter` (lines 2245-2264): added a dedicated
    `on_script_aborted` lambda sharing the `fired` guard; records
    `script_abort_handler` / `BustBoth` / `CS_Battle_Draw OnAborted
    @532/OnFailed @508 -> K2_EndAbility @10 (no script commands)`. Normal
    completion path (lines ~2190-2243) is unchanged.
  - Abort callbacks leave `active_state` at the bust state, do not invoke
    `apply_battle_result_script_commands`, do not award coins, do not hide
    coin UI, do not restart/send `Turn.End` and do not transition. No change
    to `SessionContext::run_script` trace ordering and no change to
    `BustPlayer` F3/F4 wiring.
- `tests/gameplay/test_main_game_session_results.cpp`
  - `fix12_bust_both_draw_coin_flow_deferred` (line 1384; abort block lines
    1462-1515): replaced the old "OnAborted drives the same continuation"
    assertions with abort-fidelity checks: state remains `BustBoth`,
    `script_aborted` + `script_abort_handler` present, `script_completed`
    absent, no `script_command`/`victory_coin`/`add_coin`/
    `restart_main_game`/`start_game_phase`/transition rows, coin unchanged
    (`5`, delta 0), `running_scripts == 0`, empty `last_bust_transition`, no
    `WB_MainGame` hide/coin display, `aborted()` has only `CS_Battle_Draw`
    and it is not in `completed()`.
  - `fix12_bustbartender_result_lifecycle_and_script_choice` (line 1531;
    abort block lines 1669-1709): replaced the old abort-continuation block
    with abort-fidelity checks for `CS_EVENT_010_00`: state remains
    `BustBartender`, `script_aborted` + `script_abort_handler` present,
    `script_completed` absent, no `script_command`/`victory_coin`/`add_coin`/
    `wait_delay`/`coin_ui`/`send_event Turn.End`/transition, coin stays `5`,
    delta 0, `running_scripts == 0`, empty `last_bust_transition`, no
    `WB_MainGame` hide or `WB_OverkillBonus` show, `aborted()` has the
    selected script and `completed()` is empty.
  - Updated the test header comment to state only `OnCompleted` runs the
    decoded command set; `OnAborted`/`OnFailed` only store `Instance` and
    end the ability.
- `tests/gameplay/test_story_script_runner.cpp`
  - New `fix12_result_scripts_missing_fault_routes_to_abort_without_commands`
    (line 447): constructs `StoryScriptRunner` with a null library for
    `BustBoth` and `BustBartender`; verifies the script is not found and is
    `faulted`/`VmStatus::Fault`, `aborted()` has exactly the expected result
    script, `completed()` is empty, `script_aborted` and
    `script_abort_handler` rows exist, `script_completed`/`script_command`/
    `victory_coin`/`add_coin`/restart/T26/T27 transitions are absent, coin
    stays `5`, `running_scripts == 0`, and no `WB_MainGame` hide/overkill UI
    occurs.
- Evidence added under `reports/evidence/fix12/agent-28/`:
  `state_probe_callback_digest.json`, `kismet_callback_summary.md`,
  `prefix_red_tests.txt`, `postfix_green_session_tests.txt`,
  `ctest_201_pass.txt`, `trace_playthrough_verify.txt`, `p20_validate.txt`,
  `p20_check_golden.txt`, `p20_scoring_flow_audit.{txt,json}`,
  `parity_unittest_full_run.txt`,
  `parity_unittest_4_preexisting_base_repro.txt`.

## Verification

All commands run on agent-28 (Windows, `work\build-host` Ninja Release, GCC
MinGW, Python 3, .NET SDK with dotnet 11.0.101; repo base `e3669f6b`).

- Original Kismet probe:
  `dotnet run --project tools\gameplay\state_probe -c Release --no-build -- --out "$env:TEMP\opencode\a28_bust_probe.json" --assets "@$env:TEMP\opencode\a28_state_assets.txt"`
  - loaded 2 / requested 2, failed 0; output sha256
    `8754a7e9012fe6b40cf592df92e971afd7b9c71e38cdd2e40416954d4e58935c`.
  - Original cache exe verified: 151393064 B, sha256
    `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- Red test before source fix (new tests compiled against base logic):
  `dg_gameplay_session_tests.exe` -> exit 1,
  `Summary: 38/41 tests passed, 47 failed checks`
  (`reports/evidence/fix12/agent-28/prefix_red_tests.txt`).
- Green after fix:
  `ninja -C C:\dgps4-a28\work\build-host dg_gameplay_session_tests` -> exit
  0; `dg_gameplay_session_tests.exe` -> exit 0,
  `Summary: 41/41 tests passed, 0 failed checks`; the three relevant tests:
  `[ OK ] fix12_result_scripts_missing_fault_routes_to_abort_without_commands`,
  `[ OK ] fix12_bust_both_draw_coin_flow_deferred`,
  `[ OK ] fix12_bustbartender_result_lifecycle_and_script_choice`
  (`postfix_green_session_tests.txt`).
- Full build: `ninja -C C:\dgps4-a28\work\build-host` -> exit 0, final
  `ninja: no work to do.`; `git diff --check` clean.
- Full CTest:
  `"C:\Program Files\CMake\bin\ctest.exe" --test-dir C:\dgps4-a28\work\build-host --output-on-failure -j 2`
  -> exit 0, `100% tests passed, 0 tests failed out of 201`
  (`ctest_201_pass.txt`).
- Full-round trace pins unchanged from a50 base:
  - `dg_gameplay_session_trace.exe full_round --seed 20261229` -> exit 0,
    581 lines, `ticks=32`, `hash=52befc0c2a90a8c3`; file 34858 B, sha256
    `ceb59d58d71acb8029039272a8944883a7418204572f1dbb7caf683ba3d920dc`,
    byte-identical to committed `analysis/gameplay/r15_full_round_trace.txt`.
  - `dg_gameplay_session_trace.exe full_round --seed 12345` -> exit 0,
    581 lines, `hash=8f675a2b03515ec6`; file sha256
    `a7cf7596993cab25794da226e74d90876f42d0a3ee65132678c01aebe8371072`.
- Playthrough pins unchanged (two fresh runs):
  `dg_playthrough.exe --repo-root C:\dgps4-a28\repo --out <dir> --trace <dir>\trace.jsonl --summary <dir>\summary.json`
  -> both exit 0,
  `ok=1 records=749 body_records=747 final_tick=2674 final_screen=load sha256=a2638651e7c9124de1bb8977eba960c1d2d7f27efe30e58ea1f6bfa610bfc676`;
  trace sha256 identical for both runs and to committed
  `analysis/parity/p20_full_playthrough.trace.jsonl`; summary counters
  `script_executions=56`, `script_commands_executed=974`, `script_faults=0`,
  `session_entries=577`, `session_ticks=32`,
  `fnv_hash=52befc0c2a90a8c3`.
- Parity tools on final trace:
  - `python tools\parity\p20_trace_tool.py validate --trace ... --expect-sha256 a2638651...`
    -> exit 0, `PASS ... bytes=102339 records=749 source=port
    scenario=p20.full_playthrough covered=boot,title,menu,bar_round,search,result,pause,settings,save,load`.
  - `python tools\parity\p20_trace_tool.py check-golden --trace ... --golden analysis\parity\p20_trace_golden.json`
    -> exit 0, `PASS golden=p20.full_playthrough trace_sha256=a2638651...
    bytes=102339 records=749`.
  - `python tools\parity\p20_agent47_scoring_flow_audit.py --trace ...` ->
    exit 0, `checks passed: 79/79`, `RESULT: PASS (p86 scoring/result
    transitions conform)`.
  - `git -C repo diff --exit-code e3669f6b -- analysis/gameplay/r15_full_round_trace.txt analysis/parity/p20_full_playthrough.trace.jsonl analysis/parity/p20_trace_golden.json`
    -> exit 0 (all committed trace pins/goldens unchanged).
- Parity unittests:
  `python -m unittest discover -s tests\parity -p "test_*.py"` -> 320 tests,
  4 pre-existing failures, 4 skipped; verified the same 4 failures on
  pristine base `e3669f6b` via `git stash` (`Ran 4 tests in 29.105s,
  FAILED (failures=4)`), then restored changes.
- Console/PS4 hardware and live-original runtime capture: NOT run in this
  slice (BLOCKED / console-PENDING, not claimed PASS).

## Handoff / Next steps

- Owner agent-31: integrate branch `agent-28/help-fix12` (stacked on
  `e3669f6b`, touching only `src/gameplay/main_game_session.cpp`,
  `tests/gameplay/test_main_game_session_results.cpp`,
  `tests/gameplay/test_story_script_runner.cpp`, this report and evidence).
  On rebase onto a newer integrated candidate, re-run the three named tests
  plus full-round/playthrough pins.
- No overlap with in-flight slices: `BustPlayer CS_EVENT_020_00` F3/F4 (a13),
  `WB_CoinFlip` gating/unconditional show (a23/a40/a50), `SessionContext::
  run_script` trace ordering (a46 finding (b)), and score/plan fields (a26)
  were not changed.
- Residual outside this slice (do not treat as closed): a46 finding (b)
  `script_completed` trace row precedes callback rows; a46 finding (c)
  `WB_CoinFlip` shown unconditionally on `BustBartender` entry; double-award
  question around `AddCoinBattleWin` vs `PopCoin` continuation remains
  BLOCKED on live-original runtime capture; console/PS4 verification remains
  PENDING/BLOCKED.
- Useful next verification: run the a23/a50 adapted lifecycle probe and
  on-hardware PS4 capture once console access exists; update final integrated
  trace pins only once after all remaining helper branches merge.
