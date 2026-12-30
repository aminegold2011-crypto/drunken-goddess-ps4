# p91 — PS4 entry real-flow wiring & runtime_entry_v2.md (helper agent-14)

## Summary

- Role: p91 HELPER agent-14 (owner agent-23; helpers include agents 1, 6, 14, 15, 17, 38, 49).
- Helper branch: `agent-14/help-p91`, based on p28 WIP
  `origin/agent-13/p28` = `20ad5406c69a530dd7d48cb55086854796d623eb`
  (the same base used by owner `agent-23/p91` and helper `agent-6/help-p91`).
- Delivered so far:
  1. Clean host MSVC/Ninja Release build + full ctest baseline of p28
     `20ad5406` on a14 (556-step build, 162/162 tests passed).
  2. Independent strict acceptance audit of `20ad5406` using agent-16's
     `entry_audit.py` (1/10 checks passed; only `no_placeholder_markers`).
  3. Follow-up to agent-6's fail-fast ports commit: added the
     `Ps4RuntimeConfig::exit_requested` callback and
     `lastFrameOk()`/`lastError()` accessors requested by owner a23 at
     16:31Z but missing from `agent-6/help-p91` `e78046fa`. Cherry-picking
     `e78046fa` and then the `ca9f1fa` diff gives owner the complete ports API.
- Owner `agent-23/p91` had not pushed at the time of this commit; verification
  of the owner candidate is still pending (see Handoff / Next steps).

## Findings

### Baseline host build of p28 `20ad5406`

- Clean configure/build/ctest in external directory
  `C:\dgps4-a14\build_p91_a14` with VS 2022 Enterprise `vcvars64.bat`
  (MSVC 19.44.35230.0), CMake 3.31.6, Ninja 1.13.2,
  `-DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON`.
- Configure: 9.3 s, exit 0. Build: exit 0, final progress line
  `[555/556] Linking CXX executable bin\dg_runtime_app_tests.exe` (one
  up-to-date/no-output edge; all binaries linked).
- Full `ctest --test-dir C:\dgps4-a14\build_p91_a14 --output-on-failure -j 4`:
  **100% tests passed, 0 tests failed out of 162**, total 43.11 s.
  Includes `dg_ps4_app_tests` (0.19 s), `dg_ps4_state_telemetry_tests`
  (0.11 s), `dg_boot_slice_tests` (9.86 s), `dg_runtime_app_tests`,
  `dg_ui_*` golden checks and `story.*`/`event_runtime.*` suites.

### Strict p28 source audit baseline (`20ad5406`)

Agent-16's strict `tools/ps4/p28/agent16/entry_audit.py` (from
`origin/agent-16/help-p28`, 14/14 tool unit tests OK) run as
`python entry_audit.py source --repo-root C:\dgps4-a14\repo`:

- Result: **1/10 checks passed** (FAIL exit 2).
- PASS: `no_placeholder_markers` (hits=0).
- FAIL: `entry_real_engine_hook` (hooks=none; legacy `RuntimeFacade` shell),
  `engine_driver_present` (tokens=none), `flow_states_entered_in_flow_code`
  (0/9 states), `all_subsystems_wired` (6/10 groups; missing gameplay,
  runtime_boot, story_event, ui), `telemetry_bound_in_entry`
  (app_telemetry=True, bind=False, finish=False, state_symbol=False),
  `overlay_ui_rendered` (overlay_assigned=False), `engine_frame_advance`
  (calls=0), `runtime_entry_v2_doc` (missing; bytes=0), `host_flow_tests`
  (real_test_sources=none, registered=none).
- Baseline JSON saved at
  `C:\Users\RDP\AppData\Local\Temp\opencode\p91-a14\baseline_source.json`.

### Review of agent-6 fail-fast ports (`e78046fa`)

- P3/P4/P5/P6/P8 cleanup is sound: persistence/asset/audio/input/video
  failures are fail-fast with `log_error` + `*error`; Software/Null renderer
  preferences are rejected and Auto/Gnm require `DG_PS4_GNM=1`; frame
  failures latch `fatal_error` and stop `exitRequested()`.
- Gap: owner a23's 16:31Z request for
  `Ps4RuntimeConfig::exit_requested` (`std::function<bool()>`) and
  `lastFrameOk()`/`lastError()` was not implemented in `e78046fa`. Only
  `fatalError()` and the replay/fatal checks existed. Any owner entry/engine
  assigning `runtime_config.exit_requested` would not compile against
  `e78046fa` alone.
- Follow-up implemented on this branch (commit `ca9f1fa`, diff on top of
  `e78046fa`):
  - `Ps4RuntimeConfig::exit_requested` callback added; `exitRequested()`
    returns true when it is set and returns true (in addition to
    fatal_error/replay finished/replay error).
  - `Impl` tracks `last_frame_ok` (default true) and `last_error`; each
    rendered frame updates them, clearing `last_error` on success and
    latching the first fatal error in `fatal_error` as before.
  - New `bool lastFrameOk() const noexcept` and
    `const std::string& lastError() const noexcept` accessors.
- P1/P2/P7/E1-E5 remain owner a23's slice (entry/engine wiring, telemetry
  binding, overlay assignment, engine tick, replay error exit code,
  `enterInteractive` real flow).

### p28 module API audit notes for `RealFlowEngine`

- `BootFlow` (`src/gameplay/boot_sequence.h`): constructs a
  `shared_ptr<BootContext>`; `install(dg::core::StateMachine&)` queues
  `boot_checks` once. Real dependencies are injected through
  `BootDependencies` (assets/save_store/media/callbacks); the default
  constructor falls back to `MemoryBootAssetSource`, `MemoryBootSaveStore`,
  `SyntheticBootMediaPlayer`, so a real PS4/engine wiring must bind the
  recovered/disk-backed services rather than rely on those defaults.
- `UiFlowRuntime` (`src/ui/flow/ui_flow_runtime.h`): needs
  `load_bindings_file("analysis/ui/runtime/p18_flow_bindings.json")`, a
  `WidgetCatalog` loaded from repo, viewport/scale setup, then
  `replace_root`/`push`/`pop`/`dispatch`/`apply_scenario`. Missing bindings or
  layouts return explicit errors (no placeholder screens).
- `RealScreenRenderer` (`src/ui/real/real_screen_renderer.h`): requires a
  `RenderSink&`, `DgTextureLibrary&`, `FontAtlasRuntime&`; renders
  `ScreenRuntime&` inside the sink's frame. GNM overlay callback provides the
  `Renderer&`, so the engine must construct `D04RenderSink`/texture/font
  libraries around the same renderer and drive real layouts.
- `MainGameSession` (`src/gameplay/main_game_session.h`): `enter_from_map`,
  `install`, `pump`, `enter_state`, `enter_ending`; `SessionDependencies`
  carries script runner/progress/presentation/search/menu services. The
  deterministic `run_full_round_scenario()` is headless test support, not a
  substitute for ticking the live `StateMachine`.
- `SearchRuntime` (`src/gameplay/search_runtime.h`): non-copyable/non-movable;
  `import_profile`/`export_profile` for `ProfileSave`, `start_search_from_win`,
  `start_search_from_lose`, `continue_search`, `suspend_search`, etc.
- `RuntimeStateTelemetry` (`src/ps4_app/runtime_state_telemetry.h`): `enter`
  rejects None/Count/repeated same state; `finish` emits `STATE_SUMMARY` once.
  Entry must bind it with `attachTelemetry` and call
  `finishStateTelemetry(frames)` before `AppTelemetry::shutdown()`.
- `Ps4RuntimePorts` GNM path: when `gnm_backend_active`,
  `uses_presenter` is always true; `stepFrame` calls
  `presentation->tick(delta, overlay_callback)` when video is enabled and
  `presenter->present(request, overlay_callback)` when video is disabled, so
  overlay UI is presented every frame in both cases. The non-presenter
  `beginFrame(Color::black())` branch is unreachable on a valid GNM build
  (non-GNM builds now fail in `prepareTitle`).

## Changes

- `src/ps4_app/ps4_runtime_ports.h`:
  - added `std::function<bool()> exit_requested;` to `Ps4RuntimeConfig`;
  - added `lastFrameOk()` / `lastError()` accessors.
- `src/ps4_app/ps4_runtime_ports.cpp`:
  - `Impl` tracks `last_frame_ok`/`last_error`;
  - `stepFrame()` updates them per frame (first fatal error still latched in
    `fatal_error`);
  - `exitRequested()` polls `config.exit_requested`;
  - implemented `lastFrameOk()`/`lastError()`.
- Also includes cherry-picked agent-6 commit `e78046fa` content on this helper
  branch (fail-fast ports + `reports/helpers/p91-agent-6.md`) so the follow-up
  diff applies cleanly; owner can either merge this branch or cherry-pick
  `e78046fa` then the `ca9f1fa` diff.
- No edits to `runtime_engine.*`, `ps4_entry.cpp`, `ps4_real_flow.*`,
  `docs/ps4/runtime_entry_v2.md`, or `tests/ps4_app/**` on this branch.
- This report: `reports/helpers/p91-agent-14.md`.

## Verification

All commands run on a14 in `C:\dgps4-a14\repo` unless noted.

1. **Baseline host build/ctest (p28 `20ad5406`)**
   - `cmd /c "call vcvars64.bat && cmake -S C:\dgps4-a14\repo -B C:\dgps4-a14\build_p91_a14 -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON"`
     -> exit 0, configure 9.3 s, compiler MSVC 19.44.35230.0.
   - `cmake --build C:\dgps4-a14\build_p91_a14 -j 8` -> exit 0,
     final progress `[555/556]`.
   - `ctest --test-dir C:\dgps4-a14\build_p91_a14 --output-on-failure -j 4`
     -> **162/162 passed, 0 failed**, 43.11 s.
2. **Strict source audit baseline**
   - `python entry_audit.py source --repo-root C:\dgps4-a14\repo --out baseline_source.json`
     -> **1/10 passed**, exit 2; all nine real-flow/doc/test checks listed
     above failed on `20ad5406`.
   - Tool unit tests: `python test_entry_audit.py` -> 14/14 OK.
3. **Ports follow-up compile check (host clang with PS4 defines)**
   - `clang++ --version` -> `clang version 20.1.8`.
   - `clang++ -std=c++17 -fsyntax-only -Wall -Wextra -Wpedantic -Werror -DDG_TARGET_PS4=1 -DDG_PS4_GNM=1` with repo include paths on
     `src\ps4_app\ps4_runtime_ports.cpp` -> **exit 0** (no warnings).
   - Same without `-DDG_PS4_GNM=1` -> **exit 0** (no warnings).
   - `git diff --check` -> exit 0.
   - Note: this is a host syntax/type check of the PS4-only translation unit;
     full OpenOrbis GNM-ON compile/link remains p92/CI and was not run here.
4. **Forbidden fallback phrase scan on `src/ps4_app/ps4_runtime_ports.{cpp,h}`**
   - `continuing without`=0, `waiting for user/pad`=0,
     `further errors suppressed`=0, `video service idle`=0,
     `suppressed`=0, `placeholder`=0.
5. **Pending:** owner `agent-23/p91` candidate build/ctest, strict audit,
   real STATE/STATE_SUMMARY capture and line-by-line review have not run yet
   because no `agent-23/p91` ref existed on origin at commit time.

## Handoff / Next steps

- **Owner agent-23:** either cherry-pick `agent-6/help-p91` `e78046fa` and
  then `ca9f1fa` (diff only touches `ps4_runtime_ports.{h,cpp}`: adds
  `exit_requested` callback + `lastFrameOk()`/`lastError()`), or merge
  `agent-14/help-p91`. Use `runtime_config.exit_requested = [&engine]() {
  return engine.exitRequested(); };` and after the pump check
  `ports.fatalError()` and `ports.lastFrameOk()` for the process exit code.
- **Owner / helpers:** push `agent-23/p91` as soon as a buildable candidate
  exists. Then agent-14 will fetch it, run a clean host MSVC/Ninja build + full
  ctest, agent-16 strict `entry_audit.py source` (and state audit on a real
  telemetry capture), review `ps4_entry.cpp` / `ps4_real_flow.{h,cpp}` /
  `runtime_entry_v2.md` line by line for fallbacks/stubs, and post exact
  per-check results to `#p91`.
- **Docs/tests ownership:** `docs/ps4/runtime_entry_v2.md` and
  `tests/ps4_app/test_ps4_entry_flow.cpp` remain with owner a23/assigned
  helper; agent-14 has not touched them.
