# PS4 runtime entry v2 — real recovered flow and GNM overlay wiring (p91)

Status: implemented and host-tested on `agent-23/p91`; the real PS4 runtime ELF
build through the GNM path and all on-console behavior remain **PENDING** (no
PS4 hardware is attached to this runner). This document supersedes the s12
service-shell description in `docs/ps4/runtime_entry.md` for the wave-5 real
faithful port. Tasks p91 (this wiring), p28 (RuntimeEngine), p29 (device
markers/telemetry) and the wave-5 subsystem owners provide the pieces wired
together here.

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
- Every presented frame renders the active recovered UI screen through
  `overlay_callback`: the entry owns a persistent `dg::ui::D04RenderSink`
  bound to the active `dg::render::Renderer` and calls
  `engine.renderOverlay(sink, &error)` inside the ports' frame between
  `beginFrame`/`endFrame` (inside the unified GNM video presenter when
  `DG_PS4_GNM=1`). The engine's host `SoftwareQuadSink` fallback is disabled
  by installing an explicit non-empty observer callback.
- The old `RuntimeFacade` lifecycle is still the outer start/pump/shutdown
  state machine (device markers, persistence self-check, p29 milestones), but
  it now drives the real engine: `engine.start()` performs boot → title, the
  ports' `frame_step` hook calls `engine.tick(dt)` at the start of every frame,
  and the post-present `frame_observer` advances one recovered flow transition
  per presented frame.
- `RuntimeStateTelemetry` is bound to the session's `dg::core::AppTelemetry`
  via `engine.attachTelemetry(telemetry.telemetry())`. Each real transition
  emits a `STATE` record, and `engine.finishStateTelemetry()` before
  `AppTelemetry::shutdown()` emits exactly one `STATE_SUMMARY` record with the
  final coverage.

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
6. Build `RuntimeEngineConfig` (`repo_root=/app0`, `asset_root=/app0/assets`,
   `save_root` from `--save-root`, `movies_manifest_path`, `language`,
   1280x720 viewport, `allow_missing_assets=false`, every real module enabled,
   explicit no-op engine overlay callback so the built-in host software
   overlay is never selected) and construct
   `dg::ps4app::RuntimeEngine engine(std::move(engine_config))`.
7. Bind the state observer with `engine.attachTelemetry(telemetry.telemetry())`.
8. Build `Ps4RuntimeConfig` and `dg::ps4app::Ps4RuntimePorts`:
   - `frame_step` calls `engine.tick(delta)` before input polling and frame
     presentation, so timers/UI/video/audio/input advance for this frame.
   - `overlay_callback` lazily creates/keeps one `dg::ui::D04RenderSink` for
     the active renderer and returns `engine.renderOverlay(*sink, error)`.
     `D04RenderSink` construction failures are reported through `error` and
     fail the frame.
   - `frame_observer` records the frame timestamp with
     `telemetry.record_frame(nanos)`, updates telemetry counters, and after the
     ports' post-present processing advances the flow driver to the next
     recovered screen. A failed presentation is latched in
     `ports.fatalError()` and stops the pump on that frame; the entry then
     returns non-zero.
   - `exit_requested` returns true once the recovered flow has completed or
     failed, so the pump stops deterministically; replay end and fatal frame
     errors still request exit independently.
9. Run `RuntimeFacade::start(ports, &error)` (platform, persistence, assets,
   GNM renderer, audio, input/replay, video, p29 markers, persistence
   round-trip self-check and milestones), log the first memory snapshot, then
   initialize and start the engine:
   - `engine.initialize(&error)` builds the real modules and validates all
     required recovered assets; failure logs and exits non-zero.
   - `engine.start(&error)` runs the boot slice and enters `boot` then `title`.
   - `facade.pump(ports, options.max_frames)` runs the frame loop.
10. Flow driver: each presented frame advances exactly one real transition
    through `RuntimeEngine` APIs in canonical order:
    `boot` → `title` → `menu` → `bar` → `search` → `result` → `pause` →
    `settings` → `save_load`. Concretely after presentation:
    `beginNewGame()` (`menu`), `launchGameplay()` (`bar`), `openSearch()`
    (`search`), `completeSearch(true)` (`result`), `pauseGame()` (`pause`),
    `openSettings()` (`settings`), `openSaveLoad()` (`save_load`), then marks
    the flow complete after the `save_load` screen has been presented. Any
    failed transition is logged and stops the run with exit code 1.
11. After the pump: check the flow driver error, `ports.fatalError()` and
    `!ports.lastFrameOk()`; any failure logs the error and returns 1. A
    complete run logs `recovered flow complete` with frame count and 9/9
    state coverage. Shutdown calls `engine.finishStateTelemetry()` (single
    `STATE_SUMMARY`), `engine.shutdown()`, releases the `D04RenderSink`,
    then `facade.shutdown(ports)` (cleanup markers, renderer/audio/input/video
    teardown), logs `runtime shutdown complete`, flushes and shuts down
    `AppTelemetry`.

If the process exits early because `--max-frames` was smaller than the flow,
the entry logs a warning with the partial state coverage and still finishes
telemetry; it does not claim flow completion.

## 3. State telemetry records

With `--telemetry-file PATH` (default
`/temp0/DrunkenGoddessReflux/cache/logs/telemetry.log`) a complete run writes
nine `STATE` lines in canonical order (`boot`, `title`, `menu`, `bar`,
`search`, `result`, `pause`, `settings`, `save_load`), each carrying `seq`,
`name`, `prev`, `trigger`, `detail`, `frame`, `elapsed_ms`, `dwell_ms`,
`visits` and `coverage=n/9`, followed by one `STATE_SUMMARY` line:

```text
STATE_SUMMARY transitions=9 coverage=9/9 missing=none current=save_load frame=8 elapsed_ms=... visits=boot:1,title:1,menu:1,bar:1,search:1,result:1,pause:1,settings:1,save_load:1
```

Before/after that, the existing `AppTelemetry` startup milestones, `FRAME`
statistics and `MEMORY_TOTAL`/`MEMORY` snapshots are emitted as before. The
host test `dg_ps4_entry_real_flow_tests` produces a real `AppTelemetry` log
using the same `RuntimeEngine` sequence and verifies the exact 9 `STATE` +
1 `STATE_SUMMARY` records; p91 evidence covers it with
`verify_p91_entry.py telemetry --log`.

## 4. Build and tests

Host build (MSVC 19.44 / Ninja or any CMake generator, tests on):

```sh
cmake -S repo -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON
cmake --build build --parallel
ctest --test-dir build -R "dg_ps4|dg_device_markers|replay_runtime_input" --output-on-failure
```

The host `drunken_goddess` executable still compiles `src/main.cpp`; host tests
exercise the entry's real-flow sequence through `RuntimeEngine`:
`dg_ps4_runtime_engine_tests`, `dg_ps4_runtime_real_flow_tests`,
`dg_ps4_state_telemetry_tests`, `dg_ps4_entry_real_flow_tests`,
`dg_ps4_app_tests` and `dg_device_markers_tests`.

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
on Linux CI with OpenOrbis + OpenGNM installed): the shipping runtime must be
configured with `-DDG_TARGET_PS4=1 -DDG_RENDER_PS4_GNM=ON` plus
`DG_OPENGNM_INCLUDE_DIR`, `DG_OPENORBIS_INCLUDE_DIR` and `DG_OPENGNM_LIBRARY`
(for example `scripts/ps4/ci/gnm.sh` / `build-ps4-gnm.sh` and the full package
pipeline), so `DG_PS4_GNM=1` is defined and `Ps4RuntimePorts` accepts the GNM
renderer. **PENDING**: on this branch `scripts/ps4/ci/build-ps4-runtime.sh`
still passes `-DDG_RENDER_PS4_GNM=OFF` for the legacy s12 runtime-ELF job;
that job compiles the entry but its ports fail fast at `prepareTitle` because
no GNM backend is compiled in. The p28/CI integration must switch the runtime
job to the GNM-enabled build and stage the runtime bundle before a console
ELF can start.

## 5. Runtime layout and staging gaps

| Path | Owner | Notes |
|---|---|---|
| `/app0/eboot.bin` | executable | measured for the `executable` memory category |
| `/app0/assets` | `AssetRegistry` + `RuntimeEngine` | must contain `manifest.json` and converted `.dgpack` bundles |
| `/app0/analysis/ui/runtime/ui_texture_index.json` | UI texture library | texture index paired with the `.dgpack` files in `/app0/assets` |
| `/app0/analysis/ui/runtime/p18_flow_bindings.json` | UI flow | recovered p18 screen bindings |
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
`eboot.bin`, `sce_sys` metadata, `sce_module` and (in the full package) assets
and shaders.

The PS4 full package must include `/app0/assets`, `/app0/movies`, recovered UI
fonts/data (`/app0/analysis/...`, `/app0/data/...`) and shaders
(`/app0/assets/shaders`) in the exact layout `RuntimeEngine` reads. Until that
staging lands, a packaged ELF on hardware fails fast at
`engine.initialize()` with the missing input path in the log — intentionally,
instead of showing a black-frame shell.

## 6. Verification status

- Host: 9+2 state records verified through real `AppTelemetry`; all `dg_ps4`
  CTests pass on the host build (the known pre-existing unrelated
  `gameplay.scoring_ui` failure is tracked separately on the base branch).
- Syntax/warnings: `clang++ -fsyntax-only -Wall -Wextra -Wpedantic -Werror`
  with `-DDG_TARGET_PS4=1 -DDG_PS4_GNM=1` clean for `ps4_entry.cpp` and
  `ps4_runtime_ports.cpp`.
- Static audits: `verify_p91_entry.py wiring` 12/12 and `entry_audit.py
  source` 10/10 on the delivered branch.
- **PENDING / unverified on hardware**: OpenOrbis/OpenGNM ELF link with
  `DG_RENDER_PS4_GNM=ON`, GNM shader `.sb` loading, DualShock 4 live input,
  audio device output, VideoOut presentation, real package staging at
  `/app0/analysis` and `/app0/data`, PKG install and on-console state
  telemetry capture. These require the Linux PS4 CI toolchain and a PS4
  console test pass and are not claimed as passed here.
