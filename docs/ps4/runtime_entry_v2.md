# PS4 runtime entry v2 — real recovered flow and GNM overlay wiring (p91, fix02)

Status: implemented and host-tested; the real PS4 runtime ELF build through
the GNM path and all on-console behavior remain **PENDING** (no PS4 hardware is
attached to this runner). This document supersedes the s12 service-shell
description in `docs/ps4/runtime_entry.md` for the wave-5 real faithful port.
Tasks p91 (this wiring), p28 (RuntimeEngine), p29 (device markers/telemetry),
fix02 (entry/runtime wiring fixes) and the wave-5 subsystem owners provide the
pieces wired together here.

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
- The active recovered UI screen is rendered every presented frame through
  two callbacks: the ports' `overlay_callback` calls
  `RuntimeEntryBridge::handlePortsOverlay()`, which dispatches input-driven
  flow transitions, calls `engine.tick(dt)`, and lets the engine's
  `overlay_callback` invoke `RuntimeEntryBridge::drawEngineOverlay()`. That
  keeps one persistent `dg::ui::D04RenderSink` bound to the active
  `dg::render::Renderer` and calls `engine.renderOverlay(sink, &error)`
  inside the ports' frame between `beginFrame`/`endFrame` (inside the unified
  GNM video presenter when `DG_PS4_GNM=1`). `RuntimeEngineConfig::overlay_callback`
  is non-empty (`bridge.drawEngineOverlay()`), so the engine's built-in host
  `SoftwareQuadSink` path is never selected.
- The `RuntimeFacade` lifecycle is the outer start/pump/shutdown state machine
  (device markers, persistence self-check, p29 milestones), but the startup
  order (fix02) is now `engine.initialize()` → `engine.start()` →
  `facade.start(ports)` → `facade.pump(ports)`: the engine mounts assets once
  and runs the recovered boot slice to Title before the ports prepare the
  package/title/interactive phases and emit `PlatformReady`, `PackageReady`,
  `TitleReady`, `InteractiveReady` and `StartupComplete`. The observed order
  is recorded by `src/ps4_app/runtime_startup.{h,cpp}` and emitted as an
  `INIT` telemetry record (see section 3).
- Single shared asset registry (fix02): `RuntimeEngine::initialize()` mounts
  the converted dgpack bundles once; the entry then passes
  `engine.assetRegistry()` to `Ps4RuntimePorts` through
  `Ps4RuntimeConfig::shared_assets`, and `preparePackage()` adopts that
  mounted registry through `dg::ps4app::adoptSharedAssetRegistry()` instead of
  calling `AssetRegistry::mount()` again. Before fix02 both mounts kept full
  pack byte copies resident (10 packs / 2,444,803,422 B → 4,889,606,844 B);
  now one registry (one resident copy) is shared by the engine and the ports.
  `RuntimeEngineStatus` reports `asset_mount_count`, `asset_registry_shared`,
  `asset_pack_count` and `asset_pack_bytes`; `Ps4RuntimePorts` reports
  `assetMountCount()` and `assetRegistry()`. `RuntimeEngine` and
  `Ps4RuntimePorts` each hold a `std::shared_ptr` so the registry stays alive
  until both release it (`engine.shutdown()` then `ports.shutdownPackage()`).
- Crash/exception handling (fix02): after telemetry initialization the entry
  installs `dg::ps4app::CrashHandler` (`src/ps4_app/crash_handler.{h,cpp}`).
  It installs `std::terminate` and fatal signal handlers
  (`SIGABRT`/`SIGSEGV`/`SIGFPE`/`SIGILL`/`SIGBUS` where defined), records a
  checkpoint at startup/runtime milestones, writes
  `<report_dir>/crash-<unix>-<pid>.txt` (schema `dg.ps4-crash-report/1`) and
  appends a `[CRASH]` row to `<report_dir>/crash.log` (primary
  `/data/DrunkenGoddessReflux/crash`, fallback
  `/temp0/DrunkenGoddessReflux/crash`), mirrors `[FATAL] crash ...` to stderr
  (Klog on PS4), forwards the fatal message to the bound
  `dg::core::Telemetry` fatal hook, and terminates with exit code 3. This is a
  user-space terminate/signal handler, not the original Windows SEH handler;
  no OpenOrbis kernel exception handler API is verified/present in this repo
  (see section 6 residuals). `--crash-report-dir PATH` overrides the primary
  directory; `--no-crash-handler` disables installation.
- Language selection (fix02): `--language CODE` is optional and no longer
  hard-pins the system/UI language. With no `--language`, the engine leaves
  `BootOptions.system_language_code` empty so the recovered boot slice's
  `LanguageSelect` keeps its default highlight (original first-run behavior
  when no save records a language). A passed `--language CODE` is routed to
  `BootOptions.select_language`, which navigates/confirms that boot language
  code through the same `LanguageSelect` state (invalid codes fail the boot
  slice with `unsupported select_language: CODE`). After boot, the selected
  content language (`boot_result.ui_language`, e.g. `es-ES` → `es`) is
  propagated to `UiFlowRuntime::set_language()` and
  `RuntimeEngineStatus::ui_language`.
- `RuntimeStateTelemetry` is bound to the session's `dg::core::AppTelemetry`
  via `engine.attachTelemetry(telemetry.telemetry())`. Each real transition
  emits a `STATE` record, and `engine.finishStateTelemetry()` before
  `AppTelemetry::shutdown()` emits exactly one `STATE_SUMMARY` record with the
  final coverage.
- Candidate packaging `scripts/ps4/package_full.py` (fix02) now accepts
  `analysis/` and `data/` entries in `ALLOWED_EXTRA_STAGE_PREFIXES` alongside
  `assets/` and `movies/`, matching the extra `/app0/analysis` and `/app0/data`
  files the final PKG carries instead of raising `PackageError`.

## 2. Entry flow

`main()` in `src/ps4_app/ps4_entry.cpp` (PS4 only) executes:

1. Collect `argv` and parse entry launch options (`--replay PATH`,
   `--save-root PATH`, `--asset-root PATH`, `--repo-root PATH`,
   `--movies-manifest PATH`, `--language CODE`, `--crash-report-dir DIR`,
   `--no-crash-handler`) before the shared `dg::core::parse_cli`. Value
   options accept both `--opt VALUE` and `--opt=VALUE` and are recognized
   before or after the shared `--` separator; `--no-crash-handler` takes no
   value. Defaults are `/app0` repo root, `/app0/assets` asset root, empty
   `--language` (no pin), and the crash directories above.
2. Shared CLI actions: `--help`, `--version`, `--self-test` return before any
   logger/telemetry/service starts. `--console-commands-check` (p29 gate 9)
   runs before logger/telemetry creation through
   `run_console_commands_check_cli()`. `--max-frames N` bounds the pump.
3. Create the `dg::core::Logger` (`--log-file` appends to a file, otherwise a
   stderr sink) and initialize `dg::core::AppTelemetry` (`--telemetry-file`,
   `--no-telemetry`). Emit `StartupMilestone::ProcessStart`. Handle
   `--simulate-fatal` (p29 gate 8) after telemetry init so the real installed
   fatal handler writes the FATAL record and aborts.
4. Install the crash handler (unless `--no-crash-handler`) with the telemetry
   instance, version, log/telemetry file paths and resolved report
   directory/fallback. Log `crash handler installed report_dir=...`. Set the
   checkpoint at each phase: `process.start`, `engine.initialize`,
   `engine.start`, `facade.start`, `frame-loop`, `shutdown`. The handler is
   restored on every normal or failed exit path before telemetry shutdown.
5. Measure `/app0/eboot.bin` with `measure_file_bytes(executablePath())` and
   report only the real `executable` memory category; log a memory snapshot
   after startup and every 300 frames (`log_frame_stats()` +
   `log_memory_snapshot()`).
6. Resolve the prepared movie manifest (explicit path, then
   `/app0/movies/prepared_movies_manifest.json`,
   `<asset_root>/prepared_movies_manifest.json`,
   `/app0/prepared_movies_manifest.json`,
   `<repo_root>/analysis/video/prepared_movies_manifest.json`).
7. Build the `RuntimeEntryBridge` and `Ps4RuntimeConfig`:
   - `frame_observer` records the frame timestamp with
     `telemetry.record_frame(nanos)`, increments the frame counter, and every
     300th frame (when telemetry is enabled) calls `log_frame_stats()` and
     `log_memory_snapshot()`. It does not advance flow transitions.
   - `exit_requested` returns `bridge.exit_requested`, which is set only when
     `dispatchEntryFlowInput()` receives a Quit command (Cancel on most
     screens, Menu on Bar, or Confirm/Cancel/Menu on SaveLoad). There is no
     separate flow-completed flag; reaching SaveLoad does not exit by itself.
   - `overlay_callback` calls `bridge.handlePortsOverlay(active_renderer,
     error)`. Inside the presented frame it first dispatches input-driven
     transitions via `dispatchEntryFlowInput(engine, *input_state,
     &bridge.exit_requested, &flow_error)`, then computes the frame delta from
     `dg::platform::monotonicNanos()` (clamped to `[0, kMaxFrameSeconds]`),
     calls `engine.tick(dt)`, and checks the overlay error. `engine.tick()`
     invokes `engine_config.overlay_callback` → `bridge.drawEngineOverlay()`,
     which lazily creates one `dg::ui::D04RenderSink` per active renderer and
     calls `engine.renderOverlay(*sink, &render_error)`. Sink construction,
     tick or overlay errors are latched in `bridge.last_error`, returned
     through `error`, and fail the frame. `Ps4RuntimeConfig::frame_step` is
     left unset.
8. Construct `RuntimeEngineConfig` (`repo_root=/app0`, `asset_root=/app0/assets`,
   `save_root` from `--save-root`, `movies_manifest_path`, fallback UI
   `language="en"`, empty `system_language`, `select_language` from
   `--language`, 1280x720 viewport, `allow_missing_assets=false`, every real
   module enabled, non-empty engine `overlay_callback` calling
   `bridge.drawEngineOverlay()`), construct
   `dg::ps4app::RuntimeEngine engine(std::move(engine_config))`, bind
   `bridge.engine = &engine`, and bind the state observer with
   `engine.attachTelemetry(telemetry.telemetry())`. The `RuntimeFacade`
   milestone sink forwards facade milestones to telemetry.
9. Run the startup sequence through `dg::ps4app::runStartupSequence()`
   (`runtime_startup.{h,cpp}`): each step is recorded immediately before it
   runs, in this exact order:
   1. `engine.initialize(&error)` — mounts the shared asset registry once,
      builds the real modules and validates every required recovered asset;
      failure logs `runtime engine initialize failed: ...`.
   2. `engine.start(&error)` — runs the recovered boot slice through the
      `LanguageSelect` gate and enters `boot` then `title`; failure logs
      `runtime engine start failed: ...` (an invalid `--language` code fails
      here with `boot slice failed: unsupported select_language: ...`).
   3. `facade.start(*ports, &error)` — the entry constructs
      `Ps4RuntimePorts` here, after setting
      `runtime_config.shared_assets = engine.assetRegistry()` and
      `bridge.input_state = &ports.inputState()`, so `preparePackage()` adopts
      the engine's mounted registry (0 extra mounts). The facade emits
      `PlatformReady`, `PackageReady`, `TitleReady`, `InteractiveReady` and
      `StartupComplete` in order.
   After the sequence completes (success or failure) one telemetry record is
   emitted with category `INIT` and body
   `order=engine.initialize=N,engine.start=N,facade.start=N engine_before_facade=1 engine_start_after_initialize=1 verdict=ok`
   (missing steps are `0` and `verdict` lists the violations). On success the
   entry also logs `startup order ...`; on failure it logs the failing step
   error and `startup failed: <step>: <detail>`, tears down, logs
   `runtime shutdown complete`, flushes telemetry and returns 1.
10. After startup the entry logs the first memory snapshot, then
    `runtime engine ready: ui_screens=... story_scripts=... audio_cues=...
    movies=... language=<boot language> ui_language=<content language>
    asset_packs=... asset_pack_bytes=... asset_mounts=... asset_shared=...`
    and an `assets` line with `ps4 ports registry_shared=1 ports_mounts=0
    engine_mounts=1`. It sets checkpoint `frame-loop` and runs
    `facade.pump(*ports, options.max_frames)`.
11. Flow driver (input-driven, not one transition per frame): each presented
    frame's overlay callback maps the just-pressed logical action from
    `ports.inputState()` to one real `RuntimeEngine` transition:
    - `title`: Confirm → `beginNewGame()` (`menu`); Cancel → Quit.
    - `menu`: Confirm → `launchGameplay()` (`bar`); Cancel → Quit.
    - `bar`: Confirm → `openSearch()` (`search`); Menu → `pauseGame()`
      (`pause`); Cancel → Quit.
    - `search`: Confirm → `completeSearch(true)` (`result`); Cancel → Quit.
    - `result`: Confirm → `pauseGame()` (`pause`); Cancel → Quit.
    - `pause`: Confirm or Menu → `openSettings()` (`settings`); Cancel → Quit.
    - `settings`: Confirm or TabRight → `openSaveLoad()` (`save_load`);
      Cancel → Quit.
    - `save_load`: Confirm, Cancel or Menu → Quit (`bridge.exit_requested`).
    - `boot`/`none`: no command.
    Any failed transition is logged, latched in `bridge.last_error` and fails
    the frame. Replay input drives the same `FrameState` path (and reaching the
    end of a replay or a replay consistency error also requests exit).
12. After the pump the entry checks, in order: `ports.fatalError()`,
    `!ports.lastFrameOk()` (with `ports.lastError()`),
    `ports.inputError()`, `bridge.last_error` and
    `engine.status().last_error`. Any non-empty error is logged as an error and
    sets `run_failed` (exit code 1). Otherwise it logs
    `runtime frame loop complete: frames=<N> engine_frames=<M>
    states=<coverage>/9 current=<state>`. There is no separate
    "recovered flow complete" record and no partial-coverage warning; the
    `states=<coverage>/9` field is the coverage evidence.
13. Shutdown: set checkpoint `shutdown`; `shutdown_engine_and_facade()` calls
    `engine.finishStateTelemetry()` (single `STATE_SUMMARY`), `engine.shutdown()`
    and detaches telemetry, clears `bridge.input_state` and the overlay sink,
    then `facade.shutdown(*ports)` (idempotent `shutdownTitle` →
    `shutdownPackage`, which releases the ports' shared registry reference, →
    `shutdownPlatform`). Log `runtime shutdown complete`, restore the crash
    handler, flush and shut down `AppTelemetry`, and return `run_failed ? 1 :
    0`. Startup failure branches log the same `runtime shutdown complete` line
    before returning 1.

## 3. Telemetry records

With `--telemetry-file PATH` (default
`/temp0/DrunkenGoddessReflux/cache/logs/telemetry.log`) a complete run writes:

- one `INIT` record from the startup sequence, for example:

  ```text
  ... [INFO ] INIT: order=engine.initialize=1,engine.start=2,facade.start=3 engine_before_facade=1 engine_start_after_initialize=1 verdict=ok
  ```

- the six startup milestones in order: `MILESTONE name=process_start` early
  (step 3), then `platform_ready`, `package_ready`, `title_ready`,
  `interactive_ready` and `startup_complete` emitted by `RuntimeFacade::start()`
  after `engine.initialize()`/`engine.start()` have already succeeded;
- nine `STATE` lines in canonical order (driven by input/replay through the
  flow in section 2, or fewer when the run stops early): `boot`, `title`,
  `menu`, `bar`, `search`, `result`, `pause`, `settings`, `save_load`, each
  carrying `seq`, `name`, `prev`, `trigger`, `detail`, `frame`, `elapsed_ms`,
  `dwell_ms`, `visits` and `coverage=n/9`, followed by one `STATE_SUMMARY`
  line:

  ```text
  STATE_SUMMARY transitions=9 coverage=9/9 missing=none current=save_load frame=8 elapsed_ms=... visits=boot:1,title:1,menu:1,bar:1,search:1,result:1,pause:1,settings:1,save_load:1
  ```

- `FRAME` statistics and `MEMORY_TOTAL`/`MEMORY` snapshots as before;
- on a crash, a `[FATAL] crash: FATAL message=crash report=<file>
  kind=<kind> detail=<detail>` line written through
  `Telemetry::handle_fatal_message()` (the crash report file and `crash.log`
  row are written as well).

The host test `dg_ps4_entry_real_flow_tests` produces a real `AppTelemetry`
log using the same `RuntimeEngine` sequence and verifies the exact 9 `STATE` +
1 `STATE_SUMMARY` records; p91 evidence covers it with
`verify_p91_entry.py telemetry --log`. The fix02 host tests cover the `INIT`
record/order (including a wrong-order negative control and failure paths) and
the crash-report/telemetry fatal path.

## 4. Build and tests

Host build (GCC 14 / Ninja or any CMake generator, tests on):

```sh
cmake -S repo -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON
cmake --build build --parallel
ctest --test-dir build -R "dg_ps4|dg_device_markers|replay_runtime_input" --output-on-failure
```

The host `drunken_goddess` executable still compiles `src/main.cpp`; host tests
exercise the entry's real-flow sequence through `RuntimeEngine`:
`dg_ps4_runtime_engine_tests`, `dg_ps4_runtime_real_flow_tests`,
`dg_ps4_state_telemetry_tests`, `dg_ps4_entry_real_flow_tests`,
`dg_ps4_runtime_entry_flow_tests`, `dg_ps4_app_tests`,
`dg_device_markers_tests`, and the fix02 tests
`dg_ps4_fix02_entry_wiring_tests` (shared registry single-mount/byte
accounting on the synthetic multi-pack fixture, startup order + `INIT`
telemetry, boot language selection/default/`--language` flow) and
`dg_ps4_crash_handler_tests` (report format/writer/`crash.log`, handler
install/restore, real subprocess uncaught-exception/SIGABRT/SIGSEGV/
`handleFatal` fallback paths with exit code 3).

`ps4_entry.cpp` and `ps4_runtime_ports.cpp` are compiled only for
`DG_TARGET_PS4=1`. Portable syntax check with the host clang++ and the PS4
defines:

```sh
clang++ -std=c++17 -fsyntax-only -Wall -Wextra -Wpedantic -Werror \
  -Wno-deprecated-declarations \
  -DDG_TARGET_PS4=1 -DDG_PS4_GNM=1 -Isrc -Isrc/persistence/include \
  -Isrc/audio/include -Isrc/audio_session/include -Isrc/save/include \
  -Isrc/story/include -Isrc/replay/include -Isrc/video -Isrc/video/include \
  -Isrc/render/include -Isrc/avsync -Isrc/assets \
  -Isrc/event_runtime/include -Isrc/gameplay \
  src/ps4_app/ps4_entry.cpp src/ps4_app/ps4_runtime_ports.cpp \
  src/ps4_app/runtime_startup.cpp src/ps4_app/crash_handler.cpp \
  src/ps4_app/shared_assets.cpp src/ps4_app/runtime_engine.cpp
```

(`-Wno-deprecated-declarations` is only needed when the host clang++ picks up
MSVC/UCRT headers, where `fopen`/`gmtime` are marked deprecated; the Linux PS4
clang toolchain does not emit those.)

PS4 ELF build through OpenOrbis/OpenGNM (`scripts/ps4/ci/build-ps4-runtime.sh`
on Linux CI with OpenOrbis + OpenGNM installed): `build-ps4-runtime.sh` now
defaults `RENDER_GNM="${PS4_RENDER_PS4_GNM:-ON}"` (line 76) and passes
`-DDG_RENDER_PS4_GNM=$RENDER_GNM` to CMake (line 249), so the default runtime
job builds with the real GNM backend; `PS4_RENDER_PS4_GNM=OFF` keeps the
OpenGNM-less diagnostic configuration in which `Ps4RuntimePorts` still fails
fast at `prepareTitle` because no GNM backend is compiled in. GNM ON requires
`DG_OPENGNM_INCLUDE_DIR`, `DG_OPENORBIS_INCLUDE_DIR` and `DG_OPENGNM_LIBRARY`
(see `scripts/ps4/ci/gnm.sh` / `build-ps4-gnm.sh` and the full package
pipeline). **PENDING**: a full Linux PS4 CI link with OpenOrbis/OpenGNM, staged
runtime bundle and console execution has not been run on this Windows RDP
agent.

## 5. Runtime layout and staging

| Path | Owner | Notes |
|---|---|---|
| `/app0/eboot.bin` | executable | measured for the `executable` memory category |
| `/app0/assets` | `AssetRegistry` (mounted once, shared by engine + ports) | must contain `manifest.json` and converted `.dgpack` bundles |
| `/app0/assets/shaders` | GNM runtime | validated `.sb` shaders staged by the runtime build |
| `/app0/analysis/ui/runtime/ui_texture_index.json` | UI texture library | texture index paired with the `.dgpack` files in `/app0/assets` |
| `/app0/analysis/ui/runtime/p18_flow_bindings.json` | UI flow | recovered p18 screen bindings |
| `/app0/analysis/fonts/font_atlas_manifest.json`, `/app0/analysis/fonts/atlas` | font atlas | real glyph atlas pages; paired with `/app0/data/ui/font_manifest.json` |
| `/app0/analysis/gameplay/story_bundle.json` | story/EventScript runtime | recovered script library |
| `/app0/data/audio/audio_cue_manifest.json` | audio cue controller | recovered cue manifest |
| `/app0/movies/prepared_movies_manifest.json` | `VideoService` + `RuntimeEngine` | matched movie manifest must ship |
| `/data/DrunkenGoddessReflux/save` | persistence | default save root; override with `--save-root` |
| `/data/DrunkenGoddessReflux/crash`, fallback `/temp0/DrunkenGoddessReflux/crash` | crash handler | `crash-<unix>-<pid>.txt` reports + appended `crash.log`; override primary with `--crash-report-dir` |
| `/temp0/DrunkenGoddessReflux/cache/logs/telemetry.log` | telemetry | default log path; override with `--telemetry-file` |

The UI widget catalog is loaded from `repo_root` (`WidgetCatalog::load_repo`),
so the packaged `/app0` tree must also carry the catalog layout/data it
reads. Candidate `scripts/ps4/package_full.py` now allows `analysis/` and
`data/` extra stage prefixes (fix02), so the final PKG's `/app0/analysis` and
`/app0/data` extras are accepted instead of raising `PackageError`; the final
package contents/manifest provenance remain owned by the p93/p95/fix11
packaging work. A packaged ELF on hardware still fails fast at
`engine.initialize()` if any required input path above is absent — intentionally,
instead of showing a black-frame shell.

## 6. Verification status and residual risks

- Host: all `dg_ps4*` CTests pass on the host build, including the fix02
  single-mount/shared-registry accounting test (synthetic fixture: 9 packs,
  58,030 B; single-mount/shared = 58,030 B resident, pre-fix duplicate-mount
  control = 116,060 B) and the real subprocess crash-handler tests (exit code
  3, report + `crash.log` + telemetry `[FATAL]` record for uncaught exception,
  SIGABRT, SIGSEGV and `handleFatal` fallback).
- Syntax/warnings: `clang++ -fsyntax-only -Wall -Wextra -Wpedantic -Werror`
  with `-DDG_TARGET_PS4=1 -DDG_PS4_GNM=1` clean for the PS4 entry, ports and
  new runtime modules (using host headers; see section 4).
- Static audits: `verify_p91_entry.py wiring` 12/12 and `entry_audit.py
  source` 10/10 on the p91 branch; fix02 packaging test
  `python tests/ps4/test_bundle_reference.py` passes.
- **Residual risks / PENDING on hardware**:
  - OpenOrbis/OpenGNM ELF link with `DG_RENDER_PS4_GNM=ON`, GNM shader `.sb`
    loading, DualShock 4 live input, audio device output, VideoOut
    presentation, PKG install and on-console telemetry capture are unverified
    here (require Linux PS4 CI and a console).
  - The actual 10-pack PS4 resident-byte and peak-memory reduction is not
    measured on hardware from this host; the shared-registry code path is
    covered by the fixture accounting test, and real-pack measurement is a
    separate helper slice. The engine's `shared_assets` adoption relies on the
    ports `preparePackage()` being called after `engine.initialize()`; a
    standalone/legacy caller that does not pass `shared_assets` still mounts
    its own registry once (no regression, just no sharing).
  - The crash handler uses `std::terminate` + `std::signal` handlers and stdio
    file writes. stdio is not strictly async-signal-safe on every libc, so a
    signal delivered mid-stdio could deadlock; this is a documented best-effort
    limitation. No verified OpenOrbis kernel exception handler
    (`sceKernelInstallExceptionHandler` or equivalent) is included because the
    SDK headers are not available in this repo; the original Windows SEH
    behavior is not replicated on PS4.
  - The recovered boot-flow/language-select behavior itself (pre-title screens,
    save-language precedence) is owned by fix01; fix02 only stops the
    `--language` pin and wires the default/selected language into the UI flow.
  - Packaging: accepting `analysis/`/`data/` extras in `package_full.py` does
    not regenerate or validate the candidate PKG; PKG hashes/manifest
    provenance belong to the packaging owners.
