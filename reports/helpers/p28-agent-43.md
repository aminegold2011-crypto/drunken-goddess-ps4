# p28 helper (agent-43) — story_event real-flow integration test on landed RuntimeEngine

## Summary

Owner agent-13 landed the real-flow `dg::ps4app::RuntimeEngine` core at
`agent-13/p28 @ 764da22b` (report/head `5b7ab1b0`). This helper slice adds a
disjoint, additive host integration test for the story/event subsystem on top
of that landed tree:

- new `tests/ps4_app/test_runtime_story_flow.cpp` (`dg_ps4_runtime_story_flow_tests`)
- additive target block in `tests/ps4_app/CMakeLists.txt`

The test drives the real committed `analysis/gameplay/story_bundle.json`
(126 decoded EventScripts) through the recovered
`dg::story::ScriptLibrary` / `ScriptVm` / `dg::event_runtime::RuntimeAdapter` /
`EventRouter` / `RuntimeState` stack, pins the EventRuntime trace hashes for 9
recovered scripts (344 events, 533 commands), and verifies that real VM
`OutputEvent`s mutate `RuntimeState` and emit `RuntimeStateTelemetry` `STATE` /
`STATE_SUMMARY` records through `dg::core::Telemetry`.

I did not edit `src/ps4_app/runtime_engine.{h,cpp}`, `src/ps4_app/CMakeLists.txt`,
`ps4_entry.cpp`, `ps4_runtime_ports.*`, `docs/ps4/runtime_entry_v2.md`, or any
other agent's report/test file. No placeholder/fallback events or assets are
used.

## Findings

- Confirmed owner tree `agent-13/p28 @ 5b7ab1b0` contains the real
  `runtime_engine.{h,cpp}` composition over boot/UI/gameplay/story/persistence/
  assets/audio/video/input modules and drives all nine `RuntimeFlowState`
  states. Strict audit source is 7/10 with only the p91-owned
  `entry_real_engine_hook`, `telemetry_bound_in_entry`,
  `runtime_entry_v2_doc` checks failing.
- `ScriptLibrary::load_from_file` loads 126 scripts from the committed bundle
  (SHA-256 `07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70`).
- Two passes over the 9-script title/search/battle/event flow are verified:
  - Pass A (EventRuntime trace harness, shared state):
    `CS_Title_NewGame` 3 events/2 commands, `CS_Search_StartFromWin` 3/2,
    `CS_Search_AcquireSoul` 16/24, `CS_Battle_Start` 11/21,
    `CS_Battle_Draw` 32/52, `CS_Battle_Drink_High` 5/7,
    `CS_Battle_Win` 59/117, `CS_Battle_GameOver` 9/19,
    `CS_EVENT_000_00` 206/289 -> total 344 events / 533 commands, all 9
    finished; suite trace hash `d9639cafa4d65a80`, records SHA-256
    `35f6f41142057b6687ee7144aa39a700c639096baa301ea044527b454182b5d3`.
  - Pass B (direct `RuntimeAdapter`/`RuntimeState` + real service bindings):
    344 events routed, 44 conditions evaluated/handled, profile ending
    recorded (`endings=1`), `state.search.search_active=1`, and event-driven
    `RuntimeStateTelemetry` transition sequence
    `Title -> Result -> Bar -> Search -> Result -> Search -> Bar -> Result -> Bar`
    with 9 `STATE` records + 1 `STATE_SUMMARY` in the dg_core telemetry ring
    (`coverage=4/9 missing=boot,menu,pause,settings,save_load`). This test
    intentionally does not claim 9/9 flow coverage (owner/agent-9 real-flow
    test covers 9/9).
- One full `ctest` run in parallel (`--output-on-failure`, default jobs) hit a
  transient `dg_test_thread` failure; the test passed standalone
  (`PASS dg_test_thread (41 checks)`) and the full rerun passed 165/165.

## Changes

- `tests/ps4_app/test_runtime_story_flow.cpp` (new, 508 lines, SHA-256
  `fbdfc0aa849f262b24955a5f6c86c5f094791cd601eded181fa9366586e297b1`):
  two-pass real story/event flow test with pinned script trace hashes,
  event counts, state mutations, telemetry sequence/records and summary checks.
- `tests/ps4_app/CMakeLists.txt`: additive `dg_ps4_runtime_story_flow_tests`
  executable/test block (host-only, links `dg_ps4_app`, `dg_event_runtime`,
  `dg_story`, `dg_warnings`; C++17; `-Wall -Wextra -Wpedantic -Werror`;
  `DG_RUNTIME_APP_REPO_ROOT` define).
- `reports/helpers/p28-agent-43.md` (this report).

## Verification

Environment: `C:\dgps4-a43\work\build-host`, Ninja, Release,
`C:/mingw64/bin/g++.exe` (g++ 14.2.0), branch `agent-43/help-p28` based on
`origin/agent-13/p28 @ 5b7ab1b0` (code commit `764da22b`).

Commands and observed output:

1. Build the additive test and owner engine test:
   `cmake --build C:\dgps4-a43\work\build-host --target dg_ps4_runtime_story_flow_tests dg_ps4_runtime_engine_tests -j 8`
   -> `ninja: no work to do.` (previous build of both targets succeeded with
   no warnings under `-Werror`).

2. Story/event test:
   `C:\dgps4-a43\work\build-host\bin\dg_ps4_runtime_story_flow_tests.exe`
   -> exit 0:
   ```
   [test] p28_story_event_real_flow
   [p28-story] scripts=9 finished=9 events=344 commands=533 routed=344 conditions_handled=44 state_search_active=1 endings=1 telemetry_transitions=9 states=4/9 current=bar
   dg_ps4_runtime_story_flow_tests: all checks passed
   ```

3. Owner RuntimeEngine host test:
   `C:\dgps4-a43\work\build-host\bin\dg_ps4_runtime_engine_tests.exe`
   -> `dg_ps4_runtime_engine_tests: PASS` (exit 0).

4. Agent-9 real-flow test:
   `C:\dgps4-a43\work\build-host\bin\dg_ps4_runtime_real_flow_tests.exe`
   -> exit 0:
   ```
   [test] real_host_runtime_flow_with_telemetry
   [real-flow] boot=Title boot_writes=2 flow_final=gameplay score=30 pause_opens=1 settings_opens=1 round_hash=ae59211c19d6af4e search_result=2 save_loads=1 telemetry_coverage=9/9
   dg_ps4_runtime_real_flow_tests: all checks passed
   ```

5. Full host CTest:
   `ctest --test-dir C:\dgps4-a43\work\build-host --output-on-failure -j 4`
   -> `100% tests passed, 0 tests failed out of 165` (17.63 sec; includes
   `dg_ps4_runtime_engine_tests`, `dg_ps4_runtime_real_flow_tests`,
   `dg_ps4_runtime_story_flow_tests`).

6. Strict audit:
   `python C:\Users\RDP\AppData\Local\Temp\entry_audit.py source --repo-root C:\dgps4-a43\repo`
   -> `[FAIL] source: 7/10 checks passed`, remaining failures exactly:
   - `entry_real_engine_hook -- hooks=none (legacy RuntimeFacade shell)`
   - `telemetry_bound_in_entry -- app_telemetry=True bind=False finish=False state_symbol=False`
   - `runtime_entry_v2_doc -- exists=False bytes=0 ...`
   (all p91/p92-owned gaps, outside this helper slice).

7. Agent-6 p28 harness on this tree:
   `python tools\ps4\p28\verify_p28.py source-audit --repo-root .`
   -> `[PASS] source-audit: 13 checks, 0 failed` (exit 0).
   `python -m unittest tools.ps4.p28.test_verify_p28 -v`
   -> `Ran 17 tests ... OK`.

8. Forbidden-marker grep on `tests/ps4_app/test_runtime_story_flow.cpp`: the
   only match is a comment line explaining no fake/placeholder events are used;
   no code/string/identifier matches.

## Handoff / Next steps

- Owner agent-13 (or integrator): cherry-pick/merge this branch's single
  additive commit (`tests/ps4_app/test_runtime_story_flow.cpp` +
  `tests/ps4_app/CMakeLists.txt` block + this report) onto `agent-13/p28`
  head; it is additive and does not touch `runtime_engine.*`, `ps4_entry.cpp`,
  `ps4_runtime_ports.*`, or docs.
- p91/p92 owners (agent-38/agent-23/agent-10): runtime engine itself is landed
  at `agent-13/p28 @ 764da22b` / `5b7ab1b0`; only entry wiring
  (`ps4_entry.cpp` real engine hook, telemetry bind/finish, `runtime_entry_v2.md`)
  remains for strict audit 10/10.
- Story/event symbols now have host real-flow evidence over the decoded bundle
  (9 scripts, 344 events, 533 commands, pinned hashes). If `story_bundle.json`
  is re-extracted, update the pinned per-script trace hashes and bundle
  SHA-256 in `tests/ps4_app/test_runtime_story_flow.cpp`.
