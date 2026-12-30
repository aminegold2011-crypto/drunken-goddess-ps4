# PS4 runtime entry v2 — real recovered flow, input routing and GNM overlay wiring (p91/p92)

Status: implemented and host-tested on the integrated p95-based tree
(`agent-38/help-p92`, based on `agent-54/help-p92` = p95 `44401792` + p28
`RuntimeEngine` + p91 entry wiring + p92 input-driven flow + GNM-ON build
path); the on-console behavior remains **PENDING** (no PS4 hardware is
attached to this runner). This document supersedes the s12 service-shell
description in `docs/ps4/runtime_entry.md` for the wave-5 real faithful port.
Tasks p91 (entry wiring), p28 (RuntimeEngine), p29 (device markers/telemetry),
p92 (final GNM-ON ELF build, build-path tests and strict entry audit) and the
wave-5 subsystem owners provide the pieces wired together here.

## 1. What changed from the s12 shell

`src/ps4_app/ps4_entry.cpp` no longer boots a black-frame service shell. The
s12 entry created `Ps4RuntimePorts` with a null overlay, submitted empty black
frames through the Software/Null renderer path, tolerated missing assets,
video, input and audio with warnings, and ran until the console killed the
process. In v2:

- The entry constructs the real p28 `dg::ps4app::RuntimeEngine`
  (`src/ps4_app/runtime_engine.{h,cpp}`) over the recovered boot slice, UI
  flow + real-asset renderer, EventScript/story runtime, gameplay/search
  runtime, persistence, asset registry, audio, input and video services.
- `RuntimeEngine::initialize()` runs with `allow_missing_assets = false`: a
  missing converted `.dgpack` bundle, font atlas, UI texture/widget/p18
  binding table, story bundle, audio manifest or movie manifest fails startup
  with an explicit error and exit code 1.
- The entry no longer tolerates a missing renderer or failed frame. The
  concrete `Ps4RuntimePorts` (fail-fast p91 ports) require the real GNM backend
  (`DG_RENDER_PS4_GNM=ON` / `DG_PS4_GNM=1`); no Software or Null renderer
  fallback exists, missing live input/replay, video manifest or persistence is
  an error, and a failed frame/present is latched in `fatalError()` so the
  entry returns non-zero.
- **Input-driven flow (p92).** The flow is no longer auto-advanced by a
  scripted per-frame demo. Each presented frame polls fresh logical input from
  the physical DualShock 4 or the `--replay` `ReplayRuntimeInput` adapter
  (`Ps4RuntimePorts::inputState()` / `inputError()`), and
  `runtime_entry_flow.{h,cpp}` maps just-pressed action edges onto the real
  `RuntimeEngine` transition methods:
  - `Title` + Confirm → `beginNewGame()` (`menu`); Cancel → quit.
  - `Menu` + Confirm → `launchGameplay()` (`bar`); Cancel → quit.
  - `Bar` + Confirm → `openSearch()` (`search`); Menu → `pauseGame()` (`pause`);
    Cancel → quit.
  - `Search` + Confirm → `completeSearch(true)` (`result`); Cancel → quit.
  - `Result` + Confirm → `pauseGame()` (`pause`); Cancel → quit.
  - `Pause` + Confirm/Menu → `openSettings()` (`settings`); Cancel → quit.
  - `Settings` + Confirm/TabRight → `openSaveLoad()` (`save_load`); Cancel →
    quit.
  - `SaveLoad` + Confirm/Cancel/Menu → quit (the recovered state is kept; the
    run does not auto-exit on reaching `save_load`).
  The router is host-testable (`tests/ps4_app/test_runtime_entry_flow.cpp`);
  the entry exits only on a quit edge, replay end or a fatal frame error.
- Every presented frame renders the active recovered UI screen through
  `overlay_callback`: the entry owns a persistent `dg::ui::D04RenderSink`
  bound to the active `dg::render::Renderer` and calls
  `engine.renderOverlay(sink, &error)` inside the ports' frame between
  `beginFrame`/`endFrame` (inside the unified GNM video presenter when
  `DG_PS4_GNM=1`). The engine's host `SoftwareQuadSink` fallback is disabled
  by installing an explicit non-empty observer callback.
- The old `RuntimeFacade` lifecycle is still the outer start/pump/shutdown
  state machine (device markers, persistence self-check, p29 milestones);
  `engine.start()` performs boot → title, and the ports' overlay callback runs
  the per-frame bridge: dispatch input edge → `engine.tick(dt)` → GNM overlay
  draw → `engine.renderOverlay(D04RenderSink)`.
- `RuntimeStateTelemetry` is bound to the session's `dg::core::AppTelemetry`
  via `engine.attachTelemetry(telemetry.telemetry())`. Each real transition
  emits a `STATE` record, and `engine.finishStateTelemetry()` before
  `AppTelemetry::shutdown()` emits exactly one `STATE_SUMMARY` record with the
  final coverage.
- The p29 integration-base hooks are preserved: `device_markers.h` inclusion,
  console-commands-check, `--simulate-fatal`, executable memory telemetry
  (`measure_file_bytes(executablePath())`, `set_memory_usage`,
  `log_memory_snapshot`), plus the p29 marker formatters in the ports.

## 2. Entry flow

`main()` in `src/ps4_app/ps4_entry.cpp` (PS4 only) executes:

1. Collect `argv` and parse entry launch options
   (`--replay PATH`, `--save-root PATH`, `--asset-root PATH`,
   `--repo-root PATH`, `--movies-manifest PATH`, `--language LANG`, both
   `--opt VALUE` and `--opt=VALUE`) before the shared `dg::core::parse_cli`.
   Defaults are `/app0` repo root, `/app0/assets` asset root and `en`.
2. Shared CLI actions: `--help`, `--version`, `--self-test` return before any
   logger/telemetry/service starts. `--console-commands-check` (p29 gate 9)
   runs before logger/telemetry creation through
   `run_console_commands_check_cli()`. `--max-frames N` bounds the pump.
3. Create the `dg::core::Logger` (`--log-file` appends to a file, otherwise a
   stderr sink) and initialize `dg::core::AppTelemetry` (`--telemetry-file`,
   `--no-telemetry`). Emit `StartupMilestone::ProcessStart`. Handle
   `--simulate-fatal` (p29 gate 8) after telemetry init so the real installed
   fatal handler writes the FATAL record and aborts.
4. Measure `/app0/eboot.bin` with `measure_file_bytes(executablePath())` and
   report only the real `executable` memory category; log a memory snapshot
   after startup and every 300 frames (`log_frame_stats()` +
   `log_memory_snapshot()`).
5. Resolve the prepared movie manifest (explicit path, then
   `/app0/movies/prepared_movies_manifest.json`,
   `<asset_root>/prepared_movies_manifest.json`,
   `/app0/prepared_movies_manifest.json`,
   `<repo_root>/analysis/video/prepared_movies_manifest.json`).
6. Build `Ps4RuntimeConfig` and `dg::ps4app::Ps4RuntimePorts`:
   - `frame_observer` records the frame timestamp with
     `telemetry.record_frame(nanos)`, updates telemetry counters and logs
     frame stats + memory snapshot every 300 frames.
   - `overlay_callback` delegates to `RuntimeEntryBridge::handlePortsOverlay`:
     it dispatches the freshly polled `ports.inputState()` edge through
     `dispatchEntryFlowInput()`, computes clamped delta time from
     `monotonicNanos()`, calls `engine.tick(dt)` (which invokes the engine
     overlay callback that lazily creates/keeps one `dg::ui::D04RenderSink`
     for the active renderer and calls `engine.renderOverlay(*sink, error)`),
     and fails the frame on any transition/tick/overlay error.
   - `exit_requested` returns true only when the input router set the quit
     flag (or the facade observes replay end / fatal frame errors), so the
     pump stops deterministically on player quit, not after a fixed script.
7. Build `RuntimeEngineConfig` (`repo_root=/app0`, `asset_root=/app0/assets`,
   `save_root` from `--save-root`, `movies_manifest_path`, `language`,
   1280x720 viewport, `allow_missing_assets=false`, every real module enabled,
   `telemetry` bound to `AppTelemetry`, explicit engine overlay callback that
   draws through the `RuntimeEntryBridge` sink) and construct
   `dg::ps4app::RuntimeEngine engine(std::move(engine_config))`.
8. Bind the state observer with `engine.attachTelemetry(telemetry.telemetry())`.
9. Run `RuntimeFacade::start(ports, &error)` (platform, persistence, assets,
   GNM renderer, audio, input/replay, video, p29 markers, persistence
   round-trip self-check and milestones), log the first memory snapshot, then
   initialize and start the engine:
   - `engine.initialize(&error)` builds the real modules and validates all
     required recovered assets; failure logs and exits non-zero.
   - `engine.start(&error)` runs the boot slice and enters `boot` then `title`.
   - `facade.pump(ports, options.max_frames)` runs the frame loop until the
     player quits, the replay ends, a fatal frame error occurs or the frame
     bound is reached.
10. After the pump: check `ports.fatalError()`, `!ports.lastFrameOk()`,
    `ports.inputError()`, the bridge error and `engine.status().last_error`;
    any failure logs the error and returns 1. Shutdown calls
    `engine.finishStateTelemetry()` (single `STATE_SUMMARY`),
    `engine.shutdown()`, releases the `D04RenderSink` before the ports tear
    down the renderer, then `facade.shutdown(ports)` (cleanup markers,
    renderer/audio/input/video teardown), logs `runtime shutdown complete`,
    flushes and shuts down `AppTelemetry`.

The canonical state order is `boot` → `title` → `menu` → `bar` → `search` →
`result` → `pause` → `settings` → `save_load` (`boot`/`title` from
`engine.start()`, the remaining seven driven by input edges in that order).
If the process exits early (quit edge, replay end, `--max-frames`), the entry
logs the partial state coverage and still finishes telemetry; it does not claim
flow completion.

## 3. State telemetry records

With `--telemetry-file PATH` (default
`/temp0/DrunkenGoddessReflux/cache/logs/telemetry.log`) a complete input-driven
run writes nine `STATE` lines in canonical order (`boot`, `title`, `menu`,
`bar`, `search`, `result`, `pause`, `settings`, `save_load`), each carrying
`seq`, `name`, `prev`, `trigger`, `detail`, `frame`, `elapsed_ms`, `dwell_ms`,
`visits` and `coverage=n/9`, followed by one `STATE_SUMMARY` line:

```text
STATE_SUMMARY transitions=9 coverage=9/9 missing=none current=save_load frame=8 elapsed_ms=... visits=boot:1,title:1,menu:1,bar:1,search:1,result:1,pause:1,settings:1,save_load:1
```

Before/after that, the existing `AppTelemetry` startup milestones, `FRAME`
statistics and `MEMORY_TOTAL`/`MEMORY` snapshots are emitted as before. Host
tests `dg_ps4_runtime_entry_flow_tests` (input edge mapping + real engine
telemetry) and `dg_ps4_entry_real_flow_tests` produce real `AppTelemetry` logs
with the exact 9 `STATE` + 1 `STATE_SUMMARY` records; `verify_p91_entry.py
telemetry --log` and the agent-16 strict `entry_audit.py state --log` audit
them.

## 4. Build and tests

Host build (MinGW g++ 14.2 / MSVC 19.44 / Ninja or any CMake generator, tests
on):

```sh
cmake -S repo -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON
cmake --build build --parallel
ctest --test-dir build --output-on-failure
```

The host `drunken_goddess` executable still compiles `src/main.cpp`; host tests
exercise the entry's real flow through `RuntimeEngine` and the input router:
`dg_ps4_runtime_entry_flow_tests`, `dg_ps4_entry_real_flow_tests`,
`dg_ps4_runtime_engine_tests`, `dg_ps4_runtime_real_flow_tests`,
`dg_ps4_state_telemetry_tests`, `dg_ps4_app_tests`, `dg_device_markers_tests`
and `dg_replay_runtime_input_tests`.

`ps4_entry.cpp` is compiled only for `DG_TARGET_PS4=1`. Portable syntax check
with the host clang++ and the PS4 defines:

```sh
clang++ -std=c++17 -fsyntax-only -Wall -Wextra -Wpedantic -Werror \
  -DDG_TARGET_PS4=1 -DDG_PS4_GNM=1 -Isrc -Isrc/persistence/include \
  -Isrc/audio/include -Isrc/audio_session/include -Isrc/save/include \
  -Isrc/story/include -Isrc/replay/include -Isrc/video -Isrc/video/include \
  -Isrc/render/include -Isrc/avsync -Isrc/assets/include \
  src/ps4_app/ps4_entry.cpp src/ps4_app/ps4_runtime_ports.cpp
```

PS4 ELF build through OpenOrbis/OpenGNM (`scripts/ps4/ci/build-ps4-runtime.sh`
with `PS4_RENDER_PS4_GNM=ON` default, `scripts/ps4/ci/gnm_prepare.sh`,
glslang 16.7.0, `opengnm-psbc` and OpenOrbis v0.5.4): the runtime build now
compiles and links the real GNM backend and stages the seven validated `.sb`
shaders (`clear.frag`, `dg_2d.vert/frag`, `tri_static.vert/frag`,
`dg_scene3d.vert/frag`) under `/app0/assets/shaders`; the build record
(`build-info.txt`) carries `render_ps4_gnm=ON`, `gnm_backend=opengnm`,
`shader_sb_count=7`, `shader_manifest_sha256` and the ELF hashes. `.sb` shaders
require the OpenGNM PSBC host tool; `compile_shaders.py` lists the full
7-shader GNM set.

## 5. Runtime layout and staging gaps

| Path | Owner | Notes |
|---|---|---|
| `/app0/eboot.bin` | executable | measured for the `executable` memory category |
| `/app0/assets` | `AssetRegistry` + `RuntimeEngine` | must contain `manifest.json` and converted `.dgpack` bundles |
| `/app0/assets/shaders` | GNM renderer | seven validated `.sb` shaders staged by the runtime build |
| `/app0/analysis/ui/runtime/ui_texture_index.json` | UI texture library | texture index paired with the `.dgpack` files in `/app0/assets` |
| `/app0/analysis/ui/runtime/p18_flow_bindings.json` | UI flow | recovered p18 screen bindings |
| `/app0/analysis/ui/layouts` | UI widget catalog | recovered widget layouts |
| `/app0/analysis/fonts/font_atlas_manifest.json`, `/app0/analysis/fonts/atlas` | font atlas | real glyph atlas pages; paired with `/app0/data/ui/font_manifest.json` |
| `/app0/analysis/gameplay/story_bundle.json` | story/EventScript runtime | recovered script library |
| `/app0/data/audio/audio_cue_manifest.json` | audio cue controller | recovered cue manifest |
| `/app0/movies/prepared_movies_manifest.json` | `VideoService` + `RuntimeEngine` | matched movie manifest must ship |
| `/data/DrunkenGoddessReflux/save` | persistence | default save root; override with `--save-root` |
| `/temp0/DrunkenGoddessReflux/cache/logs/telemetry.log` | telemetry | default log path; override with `--telemetry-file` |

The UI widget catalog is loaded from `repo_root` (`WidgetCatalog::load_repo`),
so the packaged `/app0` tree must also carry the catalog layout/data it
reads. All of these `/app0/analysis`, `/app0/data`, font and movie inputs are
**PENDING** in the current PS4 package staging scripts; the package only ships
`eboot.bin`, `sce_sys` metadata, `sce_module`, movies and assets/shaders.

The PS4 full package must include `/app0/assets`, `/app0/movies`, recovered UI
fonts/data (`/app0/analysis/...`, `/app0/data/...`) and shaders
(`/app0/assets/shaders`) in the exact layout `RuntimeEngine` reads. Until that
staging lands, a packaged ELF on hardware fails fast at
`engine.initialize()` with the missing input path in the log — intentionally,
instead of showing a black-frame shell or placeholders.

## 6. Verification status

- Host: 9 `STATE` + 1 `STATE_SUMMARY` records verified through real
  `AppTelemetry` in `dg_ps4_runtime_entry_flow_tests` and
  `dg_ps4_entry_real_flow_tests`; `dg_ps4` / `dg_device_markers` /
  `replay_runtime_input` CTests pass on the host build (the known pre-existing
  unrelated `gameplay.scoring_ui` failure #138 is tracked separately on the
  base branch).
- Syntax/warnings: `clang++ -fsyntax-only -Wall -Wextra -Wpedantic -Werror`
  with `-DDG_TARGET_PS4=1 -DDG_PS4_GNM=1` clean for `ps4_entry.cpp` and
  `ps4_runtime_ports.cpp`.
- Static audits: `verify_p91_entry.py verify ... --p95` (wiring, telemetry,
  ELF symbol groups, p95 base preservation) and the agent-16 strict
  `entry_audit.py` (source, ELF, state, verify) pass on the integrated branch.
- Build-path: `build-ps4-runtime.sh` with `PS4_RENDER_PS4_GNM=ON` builds the
  GNM-ON ELF with the 7-shader manifest and `pkg_validate` checks OK on the
  integrated branch (exact ELF sha256/size, toolchain versions and logs are in
  `reports/helpers/p92-agent-38.md` / `reports/evidence/p92-agent38/`).
- **PENDING / unverified on hardware**: GNM shader `.sb` loading on console,
  DualShock 4 live input, audio device output, VideoOut presentation, real
  package staging at `/app0/analysis` and `/app0/data`, PKG install and
  on-console state telemetry capture. These require a PS4 console test pass
  and are not claimed as passed here.
