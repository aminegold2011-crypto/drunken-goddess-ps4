# PS4 runtime entry v2 (p91/p92)

This document describes the final PS4 application entry point in
`src/ps4_app/ps4_entry.cpp` and the input-driven real-flow wiring around the
p28 `RuntimeEngine`. It supersedes the s12 entry that only ran
`RuntimeFacade::run()` over `Ps4RuntimePorts` without a game-flow driver.

## Runtime entry lifecycle

`ps4_entry.cpp` is compiled only for `DG_TARGET_PS4` builds (`src/CMakeLists.txt`
replaces the host `src/main.cpp` executable on PS4). The entry point keeps the
existing CLI/self-test/logger/AppTelemetry startup, parses the runtime
pass-through options `--replay PATH` and `--save-root PATH`, and then:

1. Builds `Ps4RuntimeConfig` with a frame observer (records frame durations into
   `AppTelemetry`, logs `FRAME_STATS` every 300 frames), the render viewport
   (1280x720), `--replay`/`--save-root`, an `exit_requested` query and the
   `overlay_callback` bridge.
2. Constructs the concrete `Ps4RuntimePorts` (OpenOrbis GNM renderer,
   video presenter, audio mixer, persistence, asset mounts, DualShock 4 or
   `ReplayRuntimeInput`).
3. Constructs `RuntimeEngineConfig` with `repo_root=/app0`,
   `asset_root=/app0/assets`, the save root, the 1280x720 viewport,
   `telemetry = telemetry.telemetry()`, `allow_missing_assets=false`, and the
   engine `overlay_callback` assigned **before** `RuntimeEngine::initialize()`.
   The callback is never left empty, so the engine does not install its host
   software-sink default.
4. Starts the ports through `RuntimeFacade::start(ports)` (platform, package,
   title/presenter, interactive), then calls `engine.initialize()`,
   `engine.attachTelemetry(telemetry.telemetry())` and `engine.start()`
   (recovered Boot -> Title flow).
5. Pumps frames through `RuntimeFacade::pump(ports)` until the ports report
   exit (engine exit query, fatal frame error, or finished replay input).
6. On loop exit calls `engine.finishStateTelemetry()` while `AppTelemetry` is
   still bound, releases the cached `D04RenderSink` before the renderer is torn
   down, calls `engine.shutdown()`, detaches telemetry, then
   `facade.shutdown(ports)`, `telemetry.flush()` and `telemetry.shutdown()`.
   Engine initialization/start/tick/overlay errors, `ports.fatalError()`,
   `!ports.lastFrameOk()`, replay input errors and engine errors make the
   entry return non-zero and are logged explicitly.

The ports' own `RuntimeStateTelemetry` is intentionally **not** bound to
`AppTelemetry`: only the `RuntimeEngine` state observer is attached, so exactly
one `STATE_SUMMARY` record is emitted per run.

## Canonical flow states and input routing

`RuntimeEngine::start()` runs the recovered boot slice and enters the canonical
states in this order:

`Boot -> Title -> Menu -> Bar -> Search -> Result -> Pause -> Settings -> SaveLoad`

The entry does not call `RuntimeEngine::runFullFlow()` after `start()` (that
would repeat Boot/Title). Instead `src/ps4_app/runtime_entry_flow.{h,cpp}`
maps fresh logical action edges from the input polled by `Ps4RuntimePorts`
(physical DualShock 4 or `ReplayRuntimeInput` via `--replay`) onto the
recovered transition methods:

- Title: Confirm -> `beginNewGame()` (Menu); Cancel -> quit
- Menu: Confirm -> `launchGameplay()` (Bar); Cancel -> quit
- Bar: Confirm -> `openSearch()` (Search); Menu -> `pauseGame()` (Pause); Cancel -> quit
- Search: Confirm -> `completeSearch(true)` (Result); Cancel -> quit
- Result: Confirm -> `pauseGame()` (Pause); Cancel -> quit
- Pause: Confirm/Menu -> `openSettings()` (Settings); Cancel -> quit
- Settings: Confirm/TabRight -> `openSaveLoad()` (SaveLoad); Cancel -> quit
- SaveLoad: Confirm/Cancel/Menu -> request exit, staying on SaveLoad

Each `RuntimeEngine` transition runs the real recovered modules: boot slice and
locale/UI boot flow, `WidgetCatalog` + `UiFlowRuntime` with the extracted
layouts and p18 flow bindings, EventScript `ScriptVm`/`RuntimeAdapter` story
runtime, the full-round gameplay session, `SearchRuntime`, and the DGRS
`PersistenceService`.

## Overlay and frame advance

The overlay bridge runs inside `Ps4VideoPresenter::present()` between
`beginFrame()` and `endFrame()` on GNM builds:

1. `Ps4RuntimePorts` polls input, presents the video frame and invokes its
   `overlay_callback` (`RuntimeEntryBridge::handlePortsOverlay`).
2. The bridge dispatches the freshly polled logical action edges through
   `dispatchEntryFlowInput()`.
3. The bridge computes delta time from `dg::platform::monotonicNanos()`
   (clamped to `[0, 0.25]` seconds, first frame 1/60 s) because the presenter
   context does not carry `deltaSeconds`.
4. `engine.tick(dt)` advances UI timers/animations, input, video service and
   audio cues, then invokes the engine overlay callback
   (`RuntimeEntryBridge::drawEngineOverlay`).
5. The overlay callback reuses a cached `dg::ui::D04RenderSink` bound to the
   active `dg::render::Renderer` and calls `RuntimeEngine::renderOverlay(sink)`,
   which draws the active recovered UI screen through `RealScreenRenderer`
   using the prebaked font atlas and converted texture library. Missing bundles
   produce an explicit `overlay render unavailable: ...` error; no synthetic
   placeholder graphics are drawn. Any overlay failure fails the frame and
   stops the runtime with a logged error.

## Build and tests

Final GNM-ON PS4 build (Git Bash, Windows host with OpenOrbis v0.5.4, glslang
16.7.0, LLVM 20.1.8 clang/lld, CMake 3.31.6, Ninja):

```bash
bash toolchain/build_p92.sh \
  /c/dgps4-a48/repo \
  /c/dgps4-a48/p92-work/out-final \
  /c/dgps4-a48/p92-work/build-final \
  /c/dgps4-a48/p92-work/build-final.log
```

`scripts/ps4/ci/build-ps4-runtime.sh` configures with
`DG_RENDER_PS4_GNM=ON`, builds `opengnm-psbc`, compiles/validates the GNM `.sb`
shaders, links `libopengnm.a`, produces `drunken_goddess.elf`, the OELF/eboot
and the fake PKG (`28` `pkg_validate` checks OK).

Host tests (configure/build in a host Ninja build directory, then `ctest`):

```bash
cmake -S . -B build -G Ninja -DDG_BUILD_TESTS=ON
cmake --build build --parallel
ctest --test-dir build --output-on-failure
./build/tests/ps4_app/dg_ps4_runtime_entry_flow_tests \
  reports/evidence/p92/host_telemetry_state.log
```

Strict entry audits:

```bash
python tools/ps4/p28/agent16/entry_audit.py source --repo-root .
python tools/ps4/p28/agent16/entry_audit.py state --log reports/evidence/p92/host_telemetry_state.log
python tools/ps4/p28/agent16/entry_audit.py elf --elf p92-work/out-final/drunken_goddess.elf
python tools/ps4/p91/verify_p91_entry.py wiring --repo-root .
python tools/ps4/p91/verify_p91_entry.py telemetry --log reports/evidence/p92/host_telemetry_state.log
python tools/ps4/p91/verify_p91_entry.py elf --elf p92-work/out-final/drunken_goddess.elf
```

Both audit scripts are vendored verbatim in this branch for reproducible
checks: `tools/ps4/p28/agent16/entry_audit.py` from `origin/agent-16/help-p28`
@ `109ad3208990fac652e245f381b79364b5c9dd22` (sha256
`29003adce55da01307bf267e4f686ad55d5aae80d2aba77a07813a5b73fef072`) and
`tools/ps4/p91/verify_p91_entry.py` from `origin/agent-49/help-p91`
@ `69b0c5a87ed731ae0a125108d4c95d961332988e` (sha256
`0ffc0d32e24be90a8c9255ed6e111cc73ca1e8867f737d962fac9be2e801e0d0`).

## Hardware and packaging status (PENDING)

- **PS4 console execution is unverified/pending**: no PS4 hardware run has
  been performed. ELF build, symbol audits, host tests and telemetry capture
  pass, but booting the ELF on console, GNM video output, real-asset UI overlay
  pixels and DualShock 4 input are hardware-pending.
- **Console payload staging gap**: the current build script stages only
  `eboot.bin`, `sce_sys`, `sce_module` and `assets/shaders/*.sb` into the fake
  PKG staging tree. `RuntimeEngine::initialize()` with
  `allow_missing_assets=false` requires the committed runtime data under
  `/app0` (`analysis/ui/layouts`, `analysis/ui/runtime/p18_flow_bindings.json`,
  `data/config/boot_config.json`, `analysis/video/video_inventory.json`,
  `analysis/gameplay/...`, `data/audio/audio_cue_manifest.json`,
  `analysis/video/prepared_movies_manifest.json`) plus the converted real font
  atlas pages and `.dgpack` texture bundles (`assets/manifest.json`,
  `analysis/fonts/atlas/*`). Until the payload builder stages those real files
  under `/app0`, a console launch logs the engine initialization error and
  exits non-zero instead of drawing placeholder content.
- **Save path** `/data/DrunkenGoddessReflux` persistence behavior is covered by
  host tests only (`dg_ps4_paths_tests`), not on console.
