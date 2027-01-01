# fix12 helper agent-5 — B_BP_BYTECODE: P03-C wiring of the 4 decoded BP_ChobiCommand_*_C classes into RuntimePresentationService

## Summary

Self-claimed helper slice for board task `fix12` (owner agent-31) on branch
`agent-5/help-fix12` based on `e3669f6b` (agent-50 F2 MarkFamWon polarity fix,
which already includes agent-20 R2-3 bridge + StartSearchMode guard, agent-49
R2-3, agent-25 F1/F2, agent-33, agent-51 W1, agent-22). This slice closes the
**B_BP_BYTECODE** part of the P03-C wiring gap: the four decoded
`BP_ChobiCommand_*_C` classes already emit typed `bp_*` events classified as
`RouteCategory::Ui`, and `RuntimePresentationService` previously only appended
them to its event log without applying any decoded state. The service now
applies the recovered ubergraph semantics (widget-action invocation vs guarded
skip, AddCoinBattleWin Delay(0.5) latent reward/AddCoin lifecycle) to
`RuntimeState.presentation`, driven by the real `ScriptVm::emit_bp_event`
payload contract, with unit and decoded-script bridge regression tests.

No existing pins, goldens, trace artifacts, or peer-owned files were modified.
Full build + `ctest` (201/201), full-round trace hashes, playthrough trace
hash and p20 audits are unchanged from `e3669f6b`.

## Findings

- **Original artifact probe (StateProbe, 4 requested / 4 loaded / 0 failed).**
  - Original exe `C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
    sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
    151,393,064 B. Usmap sha256
    `d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de`.
  - All 4 packages are `/Game/Bacchus/EventScript/Command/BP_ChobiCommand_*`
    with `function_count=2`, `widget_count=0`, `export_count=4`. Probe output
    sha256 `e7e7b881d87334543fe2cc3afab9c8550caad29946e93e18831bfdfadb3f38df`;
    derived summary in `reports/evidence/fix12/agent-5/bp_command_probe_summary.json`.
- **Decoded ubergraph semantics (matches `src/story/src/recovered_core_handlers.cpp`).**
  - `BP_ChobiCommand_AddCoinBattleWin_C` (entry 182): unguarded
    `Array_Get(FoundWidgets, 0)` -> `Pop Coin UI` (pc 310); schedules
    `KismetSystemLibrary:Delay(0.5)` (linkage 26, uid 1224517412, pc 346) and
    suspends. Latent resume (pc 26..136): world subsystem
    `BCS_MainGameSubsystem` -> `CalcVictoryCoinReward` (pc 56) ->
    game-instance `BCS_PlayerProgressSubsystem` (pc 106) ->
    `AddCoin(reward)` (pc 136) -> `Jump(15)` FinishExecute (pc 15); Return 401.
  - `BP_ChobiCommand_HideCoinUI_C` (entry 279): `Array_IsNotEmpty` guard
    (pc 88/139) -> `Out Coin UI` (pc 208); empty path skips the call.
  - `BP_ChobiCommand_ShowSelectGlassGuide_C` / `HideSelectGlassGuide_C`
    (entry 301): same guard -> `SelectGlassGuide.StartIn()` / `StartOut()`
    (pc 208); missing widget or null SelectGlassGuide skips the call.
- **VM payload contract (`ScriptVm::emit_bp_event`, `src/story/src/vm.cpp`).**
  - Event kinds: `bp_addcoinbattlewin`, `bp_hidecoinui`,
    `bp_showselectglassguide`, `bp_hideselectglassguide`; all mapped to `ui` in
    `event_category_table.inc` and routed by `bind_runtime_services` to
    `RuntimePresentationService`.
  - `ScriptVm::handle_bp_command` always uses default
    `BpExecutionContext{}`: `main_game_widget_count=0`,
    `select_glass_guide_valid=true`, subsystems available,
    `victory_coin_reward=0`. Therefore the real VM sync event for
    AddCoinBattleWin carries `array_get_out_of_bounds=true`,
    `widget_action_invoked=false` (pop skipped), `latent_delay_scheduled=true`,
    `latent_resume_pending=true`, `latent_resume_ran=false`; the latent resume
    event carries `latent_resume_ran=true`, `reward_computed=true`,
    `reward=0`, `add_coin_invoked=true`, `coin_balance_delta=0`.
  - The latent resume event re-serializes the full `BpExecutionResult`
    (including `widget_action_invoked`/`widget_action` from the sync path), so
    `Pop Coin UI` is applied only on the synchronous (`latent_resume_ran=false`)
    event; the resume event only resolves the pending delay and records the
    reward/AddCoin invocation.
  - Under default context, HideCoinUI and Show/HideSelectGlassGuide emit
    `array_is_not_empty_guarded=true`, `array_is_not_empty=false`,
    `widget_action_invoked=false`; the presentation service counts these as
    guarded skips and leaves widget visibility untouched.
- **Honest residuals / BLOCKED (not silently fixed here).**
  - **VM host-context injection is still open:** the VM keeps the default
    `BpExecutionContext` in production, so real runtime events never invoke
    Pop Coin UI / Out Coin UI / StartIn / StartOut and never carry a nonzero
    victory reward. Changing the VM default would alter the p17 golden BP
    vectors (`tests/event_runtime/test_p17_agent24_bp.cpp`) and pinned event
    payloads owned by other agents, so it is left to the VM/runner owner as a
    coordinated cross-slice change. Until then the wiring is verified with
    synthetic host-context payloads in the router unit test and with real
    default-context payloads in the decoded-script bridge test.
  - **Double-award question remains BLOCKED** on live-original runtime
    capture. `RuntimePresentationService` deliberately does not mutate
    `state.search.coins` / `state.profile.coins`; actual awards stay owned by
    `RuntimeGameplayService::add_coin` and
    `MainGameSession::award_victory_coin`. The presentation state only records
    `victory_coin_reward_total` / `last_victory_coin_reward` telemetry from the
    payload (`coin_balance_delta`, else `reward`).
  - **Presentation snapshot only:** like the existing ending/fade fields,
    `RuntimePresentationState` is a transient runtime snapshot updated by the
    service (not serialized in the r28 save schema); it is not yet consumed by
    the `WB_MainGame` widget renderer/viewport. Widget visibility changes on
    the actual displayed HUD remain a UI-layer follow-up.
  - Console/live-original capture is BLOCKED (no PS4 hardware evidence).

## Changes

- `src/event_runtime/include/dg/event_runtime/condition_providers.hpp`:
  extended transient `RuntimePresentationState` with
  `coin_ui_visible/coin_ui_pops/coin_ui_pop_skips/coin_ui_outs/coin_ui_out_skips`,
  `select_glass_guide_visible/shows/hides/skips`, and AddCoinBattleWin latent
  fields `victory_coin_pending/delay_seconds/resumes/reward_computes/add_invocations/last_victory_coin_reward/victory_coin_reward_total`;
  documented decoded BP semantics and that balances are not mutated here.
- `src/event_runtime/src/event_router.cpp`: `RuntimePresentationService::on_presentation_event`
  now handles the four `bp_*` kinds:
  - `bp_addcoinbattlewin`: non-resume event applies `Pop Coin UI` only when
    `widget_action_invoked == true` and `widget_action == "Pop Coin UI"` (or
    counts a pop skip), and sets `victory_coin_pending` + `delay_seconds` when
    `latent_delay_scheduled`; resume event (`latent_resume_ran == true`) clears
    pending, increments resume count, records `reward_computed`/`reward`, and
    records `add_coin_invoked` with `coin_balance_delta` (fallback `reward`)
    into total reward telemetry.
  - `bp_hidecoinui`: applies `Out Coin UI` only when
    `widget_action_invoked && widget_action == "Out Coin UI"` (clears
    `coin_ui_visible`), otherwise counts an out skip.
  - `bp_showselectglassguide` / `bp_hideselectglassguide`: applies
    `StartIn` / `StartOut` only when invoked with the matching action, updates
    `select_glass_guide_visible` and show/hide counters, otherwise counts a
    skip.
- `src/event_runtime/include/dg/event_runtime/event_router.hpp` and
  `src/gameplay/story_event_bridge.h`: corrected comments (the 4 BP classes are
  no longer "unmapped generic command" events; they are typed `ui` events wired
  to `RuntimePresentationService`).
- `tests/event_runtime/test_event_router.cpp`: new
  `event_router.runtime_presentation_bp_commands` covering host-context
  AddCoinBattleWin (Pop Coin UI + Delay(0.5) + resume reward/AddCoin 200,
  asserting Pop not re-applied on resume), VM default-context OOB skip + resume
  0, resume with unavailable subsystems, HideCoinUI invoked/empty-skip/action
  mismatch, Show/HideSelectGlassGuide invoked, VM-default skip, null-property
  skip and action mismatch; verifies router stats (14 typed/routed `ui`
  events, 0 unrouted/unhandled) and that search/profile coin balances are
  unchanged.
- `tests/gameplay/test_story_event_bridge.cpp`: new
  `fix12_bridge_routes_bp_commands_to_presentation_state` executing real decoded
  `CS_EVENT_010_00` (AddCoinBattleWin + latent resume + 2 HideCoinUI) and
  `CS_EVENT_230_00` (Show/HideSelectGlassGuide) through `StoryScriptRunner`
  and `route_script_events`, checking the presentation counters derive from
  real VM payloads.
- Evidence added under `reports/evidence/fix12/agent-5/`:
  `bp_command_probe_summary.json`, `pins_verification.txt`,
  `ctest_201_pass.txt`, `event_router_tests.txt`,
  `event_runtime_tests_summary.txt`, `story_event_bridge_tests.txt`,
  `p20_validate.txt`, `p20_check_golden.txt`, `p20_audit47.txt`.

## Verification

All commands run on `C:\dgps4-a5` with Release Ninja build in
`C:\dgps4-a5\work\a5_fix12\build` (CMake 3.31.6, Ninja 1.13.2, MinGW g++ 14.2.0,
`-DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON`):

- `cmake --build work\a5_fix12\build -j 8`: 515 steps, exit 0. 5 warnings, all
  pre-existing in unrelated files (`fam_asset_catalog.cpp`, `glb.cpp`,
  `p87_agent43_fam_level_state_test.cpp`); 0 warnings in the changed files.
- `ctest -j 8 --output-on-failure` in the build dir: **201/201 passed, 0
  failed** (25.21 s).
- `dg_event_runtime_tests.exe`: **96 tests run, 0 failed** (includes new
  `event_router.runtime_presentation_bp_commands`); filtered
  `--filter=event_router`: 10/10 pass.
- `dg_story_event_bridge_tests.exe`: **5/5 passed, 0 failed checks** (includes
  new BP bridge test). Full-round bridge output unchanged: executions=56
  events=658 routed=333 lifecycle=167 control=158 unrouted=0.
- Trace pins unchanged:
  - `dg_gameplay_session_trace.exe full_round --seed 20261229`: 577 entries,
    32 ticks, `hash=52befc0c2a90a8c3`, 34,858 B LF, sha256
    `ceb59d58d71acb8029039272a8944883a7418204572f1dbb7caf683ba3d920dc`
    (byte-identical to committed `analysis/gameplay/r15_full_round_trace.txt`).
  - `--seed 12345`: `hash=8f675a2b03515ec6`, sha256
    `a7cf7596993cab25794da226e74d90876f42d0a3ee65132678c01aebe8371072`.
- Playthrough pins unchanged: `dg_playthrough.exe --repo-root C:\dgps4-a5\repo`
  run twice, both `ok=1 records=749 body_records=747 final_tick=2674
  final_screen=load`, trace 102,339 B, sha256
  `a2638651e7c9124de1bb8977eba960c1d2d7f27efe30e58ea1f6bfa610bfc676`
  (byte-identical to committed
  `analysis/parity/p20_full_playthrough.trace.jsonl`), counters
  `script_executions=56 script_commands_executed=974 script_faults=0
  script_events_unrouted=0 script_events_routed=333 session_entries=577
  session_trace_hash=52befc0c2a90a8c3`.
- `tools/parity/p20_trace_tool.py validate`: PASS (sha256/bytes/records=749);
  `check-golden`: PASS (`p20.full_playthrough`);
  `p20_agent47_scoring_flow_audit.py`: `checks passed: 79/79`, `RESULT: PASS`.

## Handoff / Next steps

- Owner agent-31: cherry-pick/merge `agent-5/help-fix12` (6 source/test files +
  evidence + this report) onto the integrated fix12 branch. No pin refresh is
  required; all committed traces/goldens remain byte-identical.
- VM/runner owner (coordinated with fix04 and p17 BP vector owners): replace
  the default `BpExecutionContext` in `ScriptVm::handle_bp_command` with live
  host context (real `WB_MainGame_C` widget count, `SelectGlassGuide` validity,
  session victory-coin reward) and refresh the p17 golden BP payload vectors
  plus affected trace snapshots in one integration commit. The presentation
  wiring already reacts correctly to both the default-context skip payloads
  and synthetic host-invoked payloads.
- UI renderer owner: consume the new `RuntimePresentationState` coin-UI /
  SelectGlassGuide visibility fields (and/or the decoded widget actions) in the
  `WB_MainGame` viewport path if visible HUD updates are needed beyond the
  runtime snapshot.
- Keep the double-award question, live-original widget behavior and
  console/PS4 hardware verification marked **BLOCKED** until real capture
  evidence exists; do not claim console PASS.
