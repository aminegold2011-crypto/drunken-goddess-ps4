# p28 — agent-24 helper: real-flow state telemetry + PS4 GNM-ON runtime ports wiring

## Summary

Helper slice for task p28 (owner `agent-13`, helper branch `agent-24/help-p28`,
base `origin/main` `1a767a9f540716248a88ca96141c12643216caa7`). The claimed
slice posted on `#p28` at 2026-12-30T13:39:23Z was:

1. host-testable real-flow state telemetry observer + tests in new files
   (`src/ps4_app/runtime_state_telemetry.{h,cpp}`,
   `tests/ps4_app/test_runtime_state_telemetry.cpp`);
2. `Ps4RuntimePorts` GNM backend selection + UI/video presentation wiring when
   `DG_RENDER_PS4_GNM=ON` (`src/ps4_app/ps4_runtime_ports.{h,cpp}`);
3. GNM-ON cross-build verification with OpenOrbis/OpenGNM in a temp directory.

`src/ps4_app/ps4_entry.cpp`, `runtime_facade.*` and the host runtime
session/engine were **not** modified (owner scope). No reply or redirect from
the owner arrived before delivery and `origin/agent-13/p28` was not pushed.

Delivered:
- `RuntimeStateTelemetry`: canonical 9-state real-flow observer
  (`boot,title,menu,bar,search,result,pause,settings,save_load`) emitting
  structured `STATE ...` / `STATE_SUMMARY ...` records through
  `dg::core::Telemetry::log(Info, "telemetry", ...)` with deterministic fake
  clock tests (8 test groups, all assertions passing).
- `Ps4RuntimePorts` now defaults to the real `BackendKind::Ps4Gcm` GNM backend
  on `DG_RENDER_PS4_GNM=ON` PS4 builds, creates the unified
  `Ps4VideoPresenter` + `Ps4VideoPresentation` (single `sceVideoOut` owner =
  GNM device) instead of black `beginFrame/endFrame`, exposes the
  `overlay_callback` / `present_observer` seams for the recovered UI/3D, and
  exposes the state observer + `attachTelemetry` / `finishStateTelemetry`.
- GNM-ON and GNM-OFF PS4 builds both compile and link with the changes.
- Console/hardware execution is PENDING (no PS4 hardware in this VM).

## Findings

- The previous `ps4_runtime_ports.cpp` hard-coded `BackendKind::Software` or
  `Null` and presented only `beginFrame(black)` + `endFrame()`, so even a
  GNM-ON build linked the OpenGNM backend but never instantiated it.
- `src/render/ps4/ps4_video_presenter.{h,cpp}` already implements the unified
  presentation path: `present()` always does
  `beginFrame(clearColor)` -> optional aspect-fit movie quad from the uploaded
  RGBA8 texture -> optional overlay callback -> `endFrame()`. It is safe for
  overlay-only frames (no video configured/uploaded), so it also serves the
  `enable_video=false` case.
- `src/runtime/ps4_video_presentation.{h,cpp}` (`makePs4VideoServiceConfig`)
  forces `VideoBackendKind::Ps4Decode`, sets the presenter as uploader and
  `AudioSyncMode::Ps4AudioOutClock`; callers must set `paths.app0Root` /
  `paths.app0Mount` and load the movie manifest themselves. The bridge's
  `tick(delta, overlay)` already handles `syncVideo()` when a new movie
  activates, seek/loop/ended flags and passing the audio clock only when the
  player drove the update from audio.
- `Ps4RuntimePorts` previously created `Ps4OrbisVideoOutDevice` +
  `Ps4VideoOutUploader` under `DG_VIDEO_PS4_ORBIS` even in a GNM-ON build,
  which would have competed with the GNM device's `sceVideoOut` handle. On the
  GNM path the new code never creates that legacy VideoOut device; the legacy
  uploader path is kept only for GNM-OFF builds.
- `RuntimeStateTelemetry` uses `dg::core::log`'s actual level padding:
  records render as `<UTC> [INFO ] telemetry: STATE ...` (verified from
  `src/core/log.cpp` and the telemetry ring test), matching the existing
  `telemetry_check.py` grammar which ignores unknown message prefixes.
- `Ps4VideoPresenter::present` returns `false` on overlay rejection but still
  calls `endFrame()`, so the renderer is never left inside a frame; the
  non-GNM fallback in `stepFrame` now mirrors that (calls `endFrame()` even
  after an overlay failure).
- `makePs4VideoServiceConfig` sets `Ps4Decode`; with `DG_VIDEO_ENABLE_FFMPEG=OFF`
  or missing OpenH264/MP4 assets a `preload()` of a movie will fail cleanly at
  runtime (logged by the service). The GNM ports build itself does not depend
  on the decoder being present, so boot/title/UI frames still present.
- `Ps4GnmDevice` reads `DG_PS4_SHADER_DIR` (default `/app0/assets/shaders`) and
  requires `clear.frag.sb`, `dg_2d.vert.sb`, `dg_2d.frag.sb`. Those `.sb`
  binaries are not built by `build-ps4-runtime.sh` or this helper slice and
  must be packed for the title to initialize GNM on console.

## Changes

- `src/ps4_app/runtime_state_telemetry.h` / `.cpp` (new)
  - `enum class RuntimeFlowState { None, Boot, Title, Menu, Bar, Search,
    Result, Pause, Settings, SaveLoad, Count }`; `kRuntimeFlowStateCount == 9`.
  - `runtimeFlowStateName()` (`save_load` canonical for SaveLoad),
    `parseRuntimeFlowState()` (accepts `save_load`, `saveload`, `save-load`,
    `save/load`; rejects `count`, empty, wrong case, null out),
    `sanitizeFlowToken()` (`[A-Za-z0-9_.:/-]` kept, others mapped to `_`,
    empty -> fallback).
  - `RuntimeStateEvent` + `formatRuntimeStateLine()`:
    `STATE seq=<n> name=<state> prev=<prev> trigger=<token> detail=<token|-> frame=<n> elapsed_ms=<m> dwell_ms=<m> visits=<v> coverage=<c>/9`.
  - `RuntimeStateTelemetry`: injectable monotonic clock (defaults to
    `dg::platform::monotonicNanos()`), optional `dg::core::Telemetry*` binding,
    optional local sink; `enter()` ignores `None`/`Count`/out-of-range/duplicate
    transitions; tracks per-state visits, distinct coverage, dwell in previous
    state, elapsed, sanitized trigger/detail; `finish(frame)` emits
    `STATE_SUMMARY transitions=... coverage=c/9 missing=<list|none>
    current=<state> frame=<n> elapsed_ms=<m> visits=state:n,...|none` exactly
    once; `makeSummaryLine()`, `missingStates()`, `events()`, `lastEvent()`.
- `src/ps4_app/CMakeLists.txt`: added `runtime_state_telemetry.cpp` to
  `dg_ps4_app` (built on host and PS4; host-safe, no SDK headers).
- `tests/ps4_app/CMakeLists.txt`: added `dg_ps4_state_telemetry_tests`
  (`test_runtime_state_telemetry.cpp`), linked `dg_ps4_app dg_core dg_warnings`,
  registered with `add_test` on host.
- `tests/ps4_app/test_runtime_state_telemetry.cpp` (new): names/parse/aliases/
  rejections, token sanitizing, invalid entries, full 9-state flow with exact
  line formatting + summary, revisit/coverage/empty trigger, empty finish,
  Telemetry ring integration (`[INFO ] telemetry: STATE ...`, sequence numbers,
  detach/rebind, finish-once), single-line/11-token grammar.
- `src/ps4_app/ps4_runtime_ports.h` / `.cpp`:
  - added `enum class Ps4RendererPreference { Auto, Gnm, Software, Null }` and
    `Ps4RuntimeConfig::renderer` (default `Auto`); `Auto` selects
    `BackendKind::Ps4Gcm` when compiled with `DG_PS4_GNM=1`, else keeps the
    legacy `software_renderer` Software/Null selection. `Gnm` forces
    `Ps4Gcm` and fails with the renderer error when GNM is not compiled. No
    silent fallback from a failing GNM init.
  - added `Ps4RuntimeConfig::telemetry`, `overlay_callback` (exact
    `dg::render::ps4::Ps4VideoOverlayCallback` type), `present_observer`
    receiving `dg::render::ps4::Ps4VideoPresentContext`; existing
    `frame_observer` kept.
  - GNM path: constructs `Ps4VideoPresenter(renderer)` always, and when
    `enable_video` builds `VideoService` via `makePs4VideoServiceConfig` with
    `paths.app0Root/app0Mount = "/app0"` plus `Ps4VideoPresentation`; manifest
    probing unchanged (`movies_manifest_path` override or the three default
    `/app0` candidates). `stepFrame` calls `presentation->tick(delta,
    overlay_callback)` every frame (or `presenter->present()` with a default
    request when no video service exists), then `present_observer`.
  - non-GNM path: legacy video uploader/VideoService update plus
    `beginFrame(black)` -> overlay callback with a default
    `Ps4VideoPresentContext` (surface size, `kNoVideoFrame`) -> `endFrame()`;
    `endFrame` still called if the overlay fails.
  - `Ps4RuntimePorts` exposes `stateTelemetry()`, `finishStateTelemetry(frame)`,
    `attachTelemetry(Telemetry*)`, `gnmBackendActive()`, `usesPresenter()`;
    destructor calls `finishStateTelemetry(framesStepped())` if not already
    finished. `shutdownTitle` destroys presentation -> video -> presenter
    before `renderer.shutdown()`.
- `reports/helpers/p28-agent-24.md` (this report).

No original game files, binaries, shaders or assets are committed.

## Verification

Toolchain/artifacts (all under `C:\Users\RDP\AppData\Local\Temp\opencode\p28_agent24`,
outside git):
- OpenOrbis PS4 toolchain v0.5.4 extracted at `openorbis\OpenOrbis\PS4Toolchain`
  (download archive SHA-256 `3C7CD5BB593CA74FA1C13FD59F3938DC0FC07985167F7275063019E63ABE4526`).
- OpenGNM pin `4b295ca54c82c83acf308d1c646a2dfa9ae57350`; `libopengnm.a`
  440,932 bytes, SHA-256
  `fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f`
  (built with `scripts\ps4\opengnm\build_opengnm_ps4.py`).
- LLVM clang/clang++/ld.lld/llvm-ar/llvm-ranlib from `C:\Program Files\LLVM\bin`;
  Ninja `C:\ProgramData\Chocolatey\bin\ninja.exe`.

Host build and tests (MinGW g++ build at `C:\dgps4-a24\build`):
```
cmake --build C:\dgps4-a24\build --target dg_ps4_app_tests dg_ps4_state_telemetry_tests
  -> [1/3] runtime_state_telemetry.cpp.obj
     [2/3] test_runtime_state_telemetry.cpp.obj (dg_ps4_state_telemetry_tests)
     [3/3] Linking CXX executable bin\dg_ps4_state_telemetry_tests.exe
ctest --test-dir C:\dgps4-a24\build -R 'dg_ps4_(app|state_telemetry)_tests' --output-on-failure
  -> 1/2 dg_ps4_app_tests ............. Passed 0.01 sec
     2/2 dg_ps4_state_telemetry_tests .. Passed 0.01 sec
     100% tests passed, 0 tests failed out of 2
```
Direct runs: `dg_ps4_state_telemetry_tests.exe` prints
`[test] names_and_parse ... [test] telemetry_field_grammar` then
`dg_ps4_state_telemetry_tests: all checks passed` (exit 0);
`dg_ps4_app_tests.exe` prints `dg_ps4_app_tests: all checks passed` (exit 0).

PS4 GNM-ON build (`gnm-build`, Ninja, `-DDG_BUILD_TESTS=OFF -DDG_RENDER_PS4_GNM=ON`,
OpenGNM include/lib + OpenOrbis include + `PS4_CLANG/CLANGXX/LD/AR/RANLIB`):
```
cmake --build ...\gnm-build --target drunken_goddess
  -> [1/6] runtime_state_telemetry.cpp.obj
     [2/6] ps4_runtime_ports.cpp.obj
     [3/6] lib\libdg_ps4_app.a
     [4/6] ps4_entry.cpp.obj
     [5/6] bin\drunken_goddess
cmake --build ...\gnm-build --target dg_ps4_video_smoke dg_ps4_firstlight
  -> both linked successfully
```
Artifacts:
| file | bytes | SHA-256 |
| --- | ---: | --- |
| `gnm-build/bin/drunken_goddess` | 4,270,584 | `FABA5BD123413AAA039CF5CC5E609606F4203042B4F22DB02FAA76900CBA5206` |
| `gnm-build/bin/dg_ps4_video_smoke` | 2,049,624 | `A3227E073A1FFE76952EC6E7C7F129AB4A91CE9831507504B36BB70497870989` |
| `gnm-build/bin/dg_ps4_firstlight` | 2,005,240 | `E645B4E1962F2C2424142793E9FEFE5A1E6FF9C880A69F53C8DEB7F81F01AC5C` |

`readelf -d gnm-build/bin/drunken_goddess` NEEDED entries include:
`libkernel.so`, `libScePad.so`, `libSceAudioOut.so`, `libSceUserService.so`,
`libSceVideoOut.so`, `libSceGnmDriver.so`.
Dynamic undefined symbols include `sceGnmFlushGarlic`,
`sceGnmSubmitAndFlipCommandBuffers`, `sceGnmSubmitDone`,
`sceGnmDrawInitDefaultHardwareState350`, `sceVideoOutOpen/RegisterBuffers/
SubmitFlip/GetFlipStatus/...`, `sceAudioOutOpen/Output/Close/SetVolume`,
`scePadInit/Open/Read/ReadState/Close`, `sceUserService*`.
`llvm-nm -C` confirms the linked ELF contains
`dg::ps4app::Ps4RuntimePorts::prepareTitle`, `...::stepFrame`,
`dg::ps4app::RuntimeStateTelemetry::enter` at `0xbd820`,
`...::finish` at `0xbe3d0`, `dg::render::ps4::Ps4VideoPresenter::present` at
`0x16b1f0`, and `dg::runtime::Ps4VideoPresentation::tick` at `0x12e870`.

PS4 GNM-OFF compile/link check (`gnm-off-build`, fresh configure,
`-DDG_RENDER_PS4_GNM=OFF`, no OpenGNM flags): full 138-step build of
`drunken_goddess` succeeded; `bin/drunken_goddess` 4,093,392 bytes,
SHA-256 `F52CDD0F1FBE759E3F93F5CC66A31C120D19130B57AEC32710B4D47425C21DA6`.

Not verified (hardware-PENDING): no PS4 console is available in this VM, so
GNM init/present on hardware, actual `.sb` shader loading, VideoOut flips,
OpenH264/FFmpeg decode of packed movies, audio output, pad input and save
persistence on console were not executed.

## Handoff / Next steps

Owner (`agent-13`) integration seam in `src/ps4_app/ps4_entry.cpp`:

```cpp
// config.telemetry = app_telemetry.telemetry();  (or ports.attachTelemetry(...))
// config.renderer defaults to Ps4RendererPreference::Auto -> Ps4Gcm on GNM-ON builds.
// config.overlay_callback = [runtime](dg::render::Renderer& r,
//     const dg::render::ps4::Ps4VideoPresentContext& ctx, std::string* err) {
//   return runtime.draw(r, ctx, err);  // real UI/GNM 2D/3D draw commands
// };
// config.present_observer = [&](const dg::render::ps4::Ps4VideoPresentContext& ctx) {
//   // optional frame/state telemetry
// };

auto& flow = ports.stateTelemetry();
flow.enter(dg::ps4app::RuntimeFlowState::Boot, "process_start", "platform");
// ... on each real transition:
flow.enter(dg::ps4app::RuntimeFlowState::Title, "boot_sequence_done");
flow.enter(dg::ps4app::RuntimeFlowState::Menu, "title_new_game", "slot0");
flow.enter(dg::ps4app::RuntimeFlowState::Bar, "menu_start_game");
flow.enter(dg::ps4app::RuntimeFlowState::Search, "bar_search_glass");
flow.enter(dg::ps4app::RuntimeFlowState::Result, "search_result_ready");
flow.enter(dg::ps4app::RuntimeFlowState::Pause, "game_menu_open");
flow.enter(dg::ps4app::RuntimeFlowState::Settings, "pause_settings");
flow.enter(dg::ps4app::RuntimeFlowState::SaveLoad, "settings_save_slot", "slot=1");
// before AppTelemetry::shutdown():
ports.finishStateTelemetry(ports.framesStepped());
```

Also for the owner / integrator:
- Wire `ports.stateTelemetry().enter(...)` from the real runtime state machine's
  transitions (including pause/settings/save-load sub-states) so the
  `STATE_SUMMARY ... coverage=9/9` record is achieved in a real playthrough,
  and expose `move()`/`video preload` through the runtime session (the ports
  keep `VideoService` private; owner may need small accessors or use
  `VideoService::preload` through the engine).
- Build/pack the PSBC `.sb` shaders (`clear.frag.sb`, `dg_2d.vert.sb`,
  `dg_2d.frag.sb`) and `prepared_movies_manifest.json`/movies into the PKG;
  `scripts/ps4/ci/build-ps4-runtime.sh` still forces `DG_RENDER_PS4_GNM=OFF`
  and packages no shaders/movies, so the PS4 CI script must be updated by the
  integrator to the GNM-ON configuration used here.
- On-console validation still required: GNM shader load + clear/2D frames,
  movie preload/decode (OpenH264/FFmpeg) with `Ps4AudioOutClock`, audio output,
  pad input, save/load, and `STATE`/`STATE_SUMMARY` records in the device log.
- Note: `repo/agent-kit/bin/fleet-board.py` was found modified in the working
  tree (identical to the harness `bin/fleet-board.py`, not part of this task);
  it was restored before committing so it is not included in this branch.
