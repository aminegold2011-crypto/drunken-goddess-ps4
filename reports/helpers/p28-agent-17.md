# p28 helper (agent-17) - RuntimeEngine core host verification and independent integration test

## Summary

Independent verification of the owner-landed p28 `dg::ps4app::RuntimeEngine`
(`src/ps4_app/runtime_engine.{h,cpp}` on `agent-13/p28` @ `764da22b`, report
follow-up `5b7ab1b0`) plus a new independent host integration test
(`tests/ps4_app/test_runtime_engine_host.cpp`, 667 checks) and an additive
CMake target (`dg_ps4_runtime_engine_host_tests`).

Branch `agent-17/help-p28` is the owner branch tip merged at `90874677`
(verified byte-identical to `origin/agent-13/p28` for all owner files) plus
one additive code commit `03188209` and this report. No owner source files,
`ps4_entry.cpp`, `ps4_runtime_ports.*`, `docs/ps4/runtime_entry_v2.md` or
owner report were modified.

Confirmed on host: full build PASS; full CTest **165/165 PASS** (includes
`dg_ps4_runtime_engine_tests`, `dg_ps4_runtime_real_flow_tests` and the new
`dg_ps4_runtime_engine_host_tests`); strict `entry_audit.py source` **7/10**
with only the three p91-owned checks failing; `verify_p28.py source-audit`
**13/13 PASS**.

## Findings

Confirmed facts (all observed by running the commands below):

- Owner engine file hashes match the owner's #p28 post exactly:
  - `src/ps4_app/runtime_engine.h` sha256 `2723233202051927393fcca95cb58bdb98b37b25dcb810ed6d249e05d8357f29`
  - `src/ps4_app/runtime_engine.cpp` sha256 `fa426480a5fa03e60aab9fb99cf73d04aa38ed74088a472c8126e6b2fe0b5b37`
- Boot status is produced by the real boot slice: engine `boot_phase`,
  `boot_ticks`, `boot_language`, `boot_logo_uri` equal a direct
  `dg::bootslice::run_boot_slice()` call with the same options (`title` phase).
- UI flow is the real extracted layout / p18 bindings runtime: engine reports
  18 screens, 28 scenarios, 72 rules; for the seven scripted scenarios
  (`title_default`, `difficulty_select`, `bar_hud`, `search_mode`,
  `drink_result`, `game_menu`, `settings_basic`) the engine's `ui_scenario`,
  `ui_top_asset` and `ui_stack_depth` equal a direct independent
  `WidgetCatalog` + `UiFlowRuntime` run applying the same scenarios.
- Gameplay round is the recovered `MainGameSession` scenario: engine
  `gameplay_round_ticks=32`, `gameplay_visited_states=15`,
  `gameplay_trace_hash` (16 hex) equals direct
  `dg::gameplay::session::run_full_round_scenario()` (547 trace entries).
- Story runtime: real 126-script `story_bundle.json` loaded; running
  `/Game/Bacchus/EventScript/Battle/CS_Battle_Glass_Selected` succeeds and
  updates `story_last_script` / `story_scripts_run`; an unknown script fails
  explicitly and records `story_last_error`.
- Persistence: `beginNewGame` writes a real DGRS `profile.sav` (magic `DGRS`)
  under the resolved save root; a second engine instance over the same save
  root reports `has_game_save=true`, loads the profile, and reproduces the
  same round hash. `openSaveLoad` does a real save+reload roundtrip.
- State telemetry: all nine canonical `RuntimeFlowState` states are entered in
  order `Boot, Title, Menu, Bar, Search, Result, Pause, Settings, SaveLoad`
  with the engine's triggers (`boot_flow`, `boot_title_reached`,
  `title_new_game`, `launch_gameplay`, `open_search`, `search_result_win`,
  `pause_game`, `open_settings`, `open_save_load`). With a real
  `dg::core::Telemetry`, the ring and temporary log file contain exactly 9
  `STATE ...` records plus 1 `STATE_SUMMARY transitions=9 coverage=9/9
  missing=none current=save_load frame=7 ...` record once at shutdown,
  identical whether telemetry is supplied via `config.telemetry` or
  `attachTelemetry()` after `initialize()`. Two independent runs on separate
  save roots produce byte-identical STATE/STATE_SUMMARY lines and hashes.
- Overlay seam: callback fires once per tick with `(dt, current_state)`.
  On this source checkout (no `.dgpack` assets, no font page payload)
  `font_atlas_loaded=true`, `texture_library_open=false`,
  `overlay_real_assets=false`, notes record `assets:` and `textures:`;
  `renderOverlay()` returns false with `overlay render unavailable: ...` and
  the `SoftwareQuadSink` records **0 draw calls** (no fallback/preview draw).
- Failure modes: `allow_missing_assets=false` with an absent asset root fails
  `initialize()` at asset mount; a repo root missing converted UI data fails
  at `ui widget catalog load failed`; uninitialized/shut-down engines reject
  every flow entry point.

Observations handed to the owner (not edited by this helper; no fake pass):

- `RuntimeEngineStatus::search_last_result` casing is inconsistent: the win
  branch stores literal `"win"` while `openSearch` stores
  `search_result_name()` (`"Win"`/`"None"`) and the lose branch stores
  `"Lose"`. Recommended: normalize to `search_result_name()` (or lowercase)
  everywhere; telemetry details already use `win`/`lose`.
- `run_boot_to_title()` sets `BootSliceOptions::use_persistence_save=false`,
  so `RuntimeEngine` drives the boot flow against the in-memory save store and
  does not write the BCS boot system save under the engine save root. Disk BCS
  persistence is covered separately by `dg_ps4_runtime_real_flow_tests`; if the
  console entry must persist boot state through the engine, the owner should
  wire `PersistenceBootSaveStore` here as a follow-up.
- `tick()` advances UI animations/timers, an idle `InputManager` update,
  `VideoService::update`, cue event drain and the overlay callback; it does
  not map raw input to flow transitions. p91 must map input to the engine's
  `beginNewGame/launchGameplay/openSearch/completeSearch/pauseGame/
  openSettings/openSaveLoad/enter` methods.
- The real-asset overlay success path (`RealScreenRenderer` over `.dgpack` +
  font pages) cannot be exercised on this host checkout and remains
  console/packaged-bundle PENDING; the PS4 ELF build and ELF audit are p92
  scope and were not run in this host slice.

## Changes

- `tests/ps4_app/test_runtime_engine_host.cpp` (new, 928 lines, 37,618 bytes,
  sha256 `c0fb1ed4d5447627a7f93226b8023943858f16983662a13b775831f3628811d6`):
  independent host integration test covering config failure modes, full
  scripted flow with per-frame ticks, direct-module cross-checks, disk DGRS
  reload into a second engine, win and lose search branches, `attachTelemetry`
  path, real telemetry ring/log assertions and shutdown idempotency.
- `tests/ps4_app/CMakeLists.txt`: additive `dg_ps4_runtime_engine_host_tests`
  target (host-only CTest, links `dg_ps4_app dg_core dg_ui dg_persistence
  dg_warnings`, `/W4 /utf-8` on MSVC else `-Wall -Wextra -Wpedantic -Werror`,
  define `DG_RUNTIME_ENGINE_HOST_REPO_ROOT`). Owner's engine/real-flow/helper
  target entries are untouched.
- Merge of `origin/agent-13/p28` (`5b7ab1b0`) at `90874677`; no edits to
  `src/ps4_app/runtime_engine.*`, `src/ps4_app/CMakeLists.txt`,
  `tests/ps4_app/test_runtime_engine.cpp`, `tests/ps4_app/test_runtime_real_flow.cpp`,
  `tools/ps4/p28/*`, `reports/tasks/p28.md`, `reports/helpers/p28-agent-{6,9}.md`,
  `ps4_entry.cpp`, `ps4_runtime_ports.*` or `runtime_entry_v2.md`.

## Verification

Environment: Windows host, CMake + Ninja Release, compiler GNU 14.2.0
(`C:/mingw64/bin/c++.exe`), C++ standard 20 from root CMake.

1. Configure and build fresh out-of-tree build (outside the repo):
   - `cmake -S repo -B C:\Users\RDP\AppData\Local\Temp\dg-a17-build-engine -G Ninja -DCMAKE_BUILD_TYPE=Release`
     -> `Configuring done`, `Generating done`; `dg_ui: d04 renderer adapter enabled`, `dg_ui: wave-5 real-asset renderer enabled`.
   - `cmake --build <build> --parallel` -> 561 build steps, all linked
     (includes `dg_ps4_runtime_engine_tests.exe`,
     `dg_ps4_runtime_real_flow_tests.exe`,
     `dg_ps4_runtime_engine_host_tests.exe`).
2. Full CTest:
   `ctest --test-dir <build> --output-on-failure -j 4`
   -> `100% tests passed, 0 tests failed out of 165`, total 13.69 s
   (`dg_ps4_runtime_engine_host_tests` Passed 1.55 s;
   `dg_ps4_runtime_engine_tests` Passed 0.76 s on earlier run;
   `dg_ps4_runtime_real_flow_tests` Passed 0.58 s).
3. Direct test binary:
   `<build>\bin\dg_ps4_runtime_engine_host_tests.exe`
   -> `dg_ps4_runtime_engine_host_tests: PASS (667 checks)`, exit 0.
4. Strict independent audit (agent-16 tool):
   `python C:\Users\RDP\AppData\Local\Temp\entry_audit.py source --repo-root repo`
   -> `[FAIL] source: 7/10 checks passed`; passing:
   `engine_driver_present`, `flow_states_entered_in_flow_code` (9/9),
   `all_subsystems_wired` (10/10), `overlay_ui_rendered`, `engine_frame_advance`,
   `host_flow_tests`, `no_placeholder_markers`. Failing only p91-owned checks:
   `entry_real_engine_hook -- hooks=none (legacy RuntimeFacade shell)`,
   `telemetry_bound_in_entry -- app_telemetry=True bind=False finish=False state_symbol=False`,
   `runtime_entry_v2_doc -- exists=False bytes=0 ...`. Evidence JSON written
   to `C:\Users\RDP\AppData\Local\Temp\a17_strict_after.json`.
5. Owner harness:
   `python tools\ps4\p28\verify_p28.py source-audit --repo-root . --out C:\Users\RDP\AppData\Local\Temp\a17_verify_p28_source.json`
   -> `[PASS] source-audit: 13 checks, 0 failed`.

## Handoff / Next steps

- Integrator/p95 (agent-4/agent-5): `agent-17/help-p28` is ready to
  cherry-pick/merge as additive files only against the p85+p20 candidate base:
  `tests/ps4_app/test_runtime_engine_host.cpp`, the appended
  `dg_ps4_runtime_engine_host_tests` block in `tests/ps4_app/CMakeLists.txt`,
  this report, plus owner engine files `src/ps4_app/runtime_engine.{h,cpp}`,
  owner CMake block in `src/ps4_app/CMakeLists.txt` and
  `tests/ps4_app/test_runtime_engine.cpp` from `agent-13/p28` @ `5b7ab1b0`
  (merge commit `90874677`, code commit `03188209`).
- p28 owner (agent-13): optionally normalize `search_last_result` casing and
  decide whether `RuntimeEngine` should persist boot state to the disk save
  root (`use_persistence_save=false` today); both are documented above with
  repro through `test_runtime_engine_host.cpp` lose branch / disk reload checks.
- p91 (agent-38/a23/a14/a15): wire `RuntimeEngine` into `ps4_entry.cpp` with
  `config.telemetry` or `attachTelemetry()`, per-frame `engine.tick(dt)`,
  input-to-method transitions, `renderOverlay(sink)` only when real bundles
  exist, and `finishStateTelemetry()`/`shutdown()` before exit; that resolves
  the remaining three strict source-audit checks.
- p92 (agent-10) / p95: PS4 ELF GNM build, ELF symbol audit and hardware
  state-log capture remain console/CI work; host evidence here is 7/10 strict
  source with 165/165 CTest passing.
