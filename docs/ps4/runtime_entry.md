# PS4 runtime entry point and full application ELF (task s12)

Status: implemented and host-tested; the OpenOrbis runtime ELF/OELF/eboot/fake PKG
pipeline was run locally in full. PS4 hardware install/launch is **Unverified**
(no console available on this runner). Upstream task **r11** (host runtime
application shell) had not landed when s12 was delivered; section 6 documents
the binding seam that keeps this entry point ready for r11.

Wave-5 note (p28/p29): this document records the **s12 runtime baseline** plus
the p29 device-marker/telemetry wiring in the same PS4 ELF entry. The wave-5
real faithful port replaces the s12 service shell/Software renderer with the
real recovered game flow and GNM rendering (p28, still **PENDING** on this
branch); p29 is **implemented and host-tested** (`device_markers.{h,cpp}`,
canonical markers, `--console-commands-check`, `--simulate-fatal`,
`--max-frames`, measured executable memory snapshots). All console results
remain **PENDING**.

## 1. Components and CMake wiring

| File | Target | Notes |
|---|---|---|
| `src/ps4_app/ps4_entry.cpp` | `drunken_goddess` (PS4 only) | PS4 `main()`; replaces `src/main.cpp` when `DG_TARGET_PS4=1`. Host builds never compile it. Handles `--console-commands-check`, `--simulate-fatal`, `--max-frames`, measured executable memory snapshots. |
| `src/ps4_app/device_markers.{h,cpp}` | `dg_ps4_app` (all targets) | Host-testable canonical device marker formatters/predicates (`audio:`, `pad:`, `video:`, `saves:`, `console_commands:`, `cleanup:`), reason sanitizer, console-command checks, real `PersistenceService` save round-trip/recovery self-check, file-size measurement. No PS4 SDK headers. |
| `src/ps4_app/runtime_facade.{h,cpp}` | `dg_ps4_app` (all targets) | Host-testable lifecycle state machine and narrow `RuntimePorts` contract; no PS4/OpenOrbis headers. |
| `src/ps4_app/ps4_runtime_ports.{h,cpp}` | `dg_ps4_app` (PS4 only) | Concrete ports wiring platform, persistence, assets, renderer, audio, input, video and 60 Hz pacing; emits the runtime `audio:`, `pad:`, `video:`, `saves:` and `cleanup:` markers from live subsystem state. |
| `src/ps4_app/CMakeLists.txt` | - | Builds `dg_ps4_app` (`runtime_facade.cpp`, `device_markers.cpp`, links `dg_core` + `dg_persistence` on all targets); on PS4 also compiles the ports and links `dg_platform`, `dg_audio`, `dg_input`, `dg_video`, `dg_render`, `dg_runtime`, `dg_persistence`, `dgpack`. Sets `DG_PS4_APP_HAVE_VIDEOOUT_ORBIS=1` when `DG_VIDEO_PS4_ORBIS` is on. |
| `tests/ps4_app/test_runtime_facade.cpp` | `dg_ps4_app_tests` (host only) | 12 test functions covering lifecycle, rollback, restart, pump limits, milestone sink. |
| `tests/ps4_app/test_device_markers.cpp` | `dg_device_markers_tests` (host only) | Canonical marker payloads/predicates, reason sanitizer, console-command helper, real scratch save round-trip/recovery, file-size helper. |
| `scripts/ps4/ci/build-ps4-runtime.sh` | CI/local build | CMake cross-build, ELF/import/entry audit, `create-fself`, fake PKG packaging and checksums. |

`CMakeLists.txt` adds `src/ps4_app` (and `tests/ps4_app` when tests are enabled)
and registers the targets in the required-target lists. `src/CMakeLists.txt`
keeps the host `drunken_goddess` executable on `src/main.cpp` + `dg_core` +
`dg_ps4_app` (the p29 `--console-commands-check` / `--simulate-fatal` helpers);
for `DG_TARGET_PS4` it compiles `ps4_app/ps4_entry.cpp` and links `dg_ps4_app` +
`dg_core`. Host CTests register `dg_ps4_app_tests` and `dg_device_markers_tests`.

`.github/workflows/build-ps4.yml` already has the `ps4-runtime` job ("OpenOrbis
drunken_goddess runtime ELF + fake PKG build"). It runs
`scripts/ps4/ci/build-ps4-runtime.sh` and uploads `$PS4_OUT_DIR` as artifact
`ps4-runtime-${{ github.run_id }}-${{ github.run_attempt }}` (14-day retention),
publishing `build-info.txt`, `SHA256SUMS.txt` and the PKG log tail in the job
summary. The workflow did not need structural changes; the script now also
records and asserts the ELF's dynamic dependencies, undefined imports and the
`s12` entry symbol `main`.

## 2. Entry flow and lifecycle

`ps4_entry.cpp`:

1. Parses CLI arguments with `dg::core::parse_cli`; `--help`, `--version` and
   `--self-test` return before any runtime service is touched.
   `--console-commands-check [--log-file PATH]` (gate 9) runs the six
   console-command checks before logger/telemetry/services init via
   `run_console_commands_check_cli()` (scratch dir
   `<tempDirectory>/dg_console_commands_check`), prints and optionally appends
   the canonical `console_commands: RESULT PASS ...` / `RESULT FAIL reason=...`
   line, and returns 0/1. `--max-frames N` bounds the frame loop (0 = run until
   system termination) and conflicts with `--console-commands-check`.
2. Creates the `dg::core::Logger` (`--log-file` appends to a file, otherwise a
   stderr sink), initializes `dg::core::AppTelemetry` (enabled by default,
   `--telemetry-file` overrides the path, `--no-telemetry` disables the file),
   installs the default logger and emits `StartupMilestone::ProcessStart`.
   `--simulate-fatal` (gate 8) then flushes telemetry and calls
   `dg::platform::fatalError("simulated fatal: --simulate-fatal")` through the
   installed fatal handler: telemetry writes `<UTC> [FATAL] crash: FATAL
   message=simulated fatal: --simulate-fatal`, stderr/Klog mirrors `[FATAL]
   simulated fatal: --simulate-fatal`, and the process aborts. Run it with a
   dedicated `--telemetry-file` so the FATAL record never contaminates the
   normal session log.
3. Measures the executable size via `measure_file_bytes(executablePath())`
   (`/app0/eboot.bin` on PS4) and sets only the `executable` memory category
   when non-zero and telemetry is enabled (no invented categories). Builds
   `Ps4RuntimePorts` with a `frame_observer` that calls
   `telemetry.record_frame(step_nanos)` every frame and
   `telemetry.log_frame_stats()` + `telemetry.log_memory_snapshot()` every 300
   frames.
4. Starts `RuntimeFacade` with a milestone sink forwarding `PlatformReady`,
   `PackageReady`, `TitleReady`, `InteractiveReady`, `StartupComplete` to
   telemetry; immediately after a successful `start()` logs the first
   `MEMORY_TOTAL`/`MEMORY` snapshot, then runs `facade.pump(ports,
   options.max_frames)` followed by `facade.shutdown(ports)`.
5. On startup failure logs `startup failed: <phase>: <detail>`, flushes/shuts
   down telemetry and returns 1. On clean shutdown logs
   `runtime shutdown complete`, flushes/shuts down telemetry and returns 0.
   The host binary `src/main.cpp` supports `--console-commands-check` and
   `--simulate-fatal` with the same semantics for offline verification only.

`RuntimeFacade` phase/rollback contract:

| Phase | `Ps4RuntimePorts` work | Milestone |
|---|---|---|
| `initializePlatform` | `dg::platform::initialize()`, `resolveAppPaths({appName="DrunkenGoddessReflux"})`, `ensureAppDirectories()`, logs save/cache/log paths (directory failure is a warning). Failure aborts startup. | `PlatformReady` |
| `preparePackage` | Creates the legacy marker-only `PersistenceService` with its root isolated under the platform temp mount (`<tempDirectory>/DrunkenGoddessReflux/p29_legacy_bootstrap`, fix10 agent-12: the user save root `/data/DrunkenGoddessReflux` is owned by `RuntimeEngine` `BcsPersistence` GVAS/INI and receives no DGRS files/dirs), calls `ensure_directories()` and `bootstrap()` (warnings on failure); creates `AssetRegistry` and `mount({asset_root="/app0/assets"})` (warning and continue if manifest missing/rejected). | `PackageReady` |
| `prepareTitle` | Initializes `Renderer` on the real PS4 GNM backend: `Ps4RendererPreference::Auto`/`Gnm` select `BackendKind::Ps4Gcm` only when the build has `DG_PS4_GNM=1` (`DG_RENDER_PS4_GNM=ON`); explicit `Software`/`Null` preferences and GNM-OFF builds fail fast (no CPU/Null fallback). Creates the unified `Ps4VideoPresenter` (sole presenter/uploader; the GNM device owns the single VideoOut handle). Opens PS4 audio (`Ps4AudioRuntime::openWithMixer`, 48000 Hz stereo, `Mixer` 48000/64 voices) and starts it (warning on failure), then emits the gate-4 `audio:` key line (or `audio: RESULT FAIL reason=...`) from real `isOpen()/isRunning()/deviceSpec()/telemetry()` state. Creates `make_ps4_runtime_input()` and starts it (warning/null tolerated; null emits `pad: RESULT FAIL reason=input-unavailable`, otherwise the gate-6 `pad:` marker is emitted in `stepFrame`/`shutdownTitle`). Creates `VideoService` through `makePs4VideoServiceConfig` (`Ps4Decode`, presenter uploader, `Ps4AudioOutClock`, `app0Root=/app0`, `app0Mount=/app0`), the `Ps4VideoPresentation` bridge, and probes movie manifests (warning/idle if none; diagnostics log under `video_service`, not `video:`). | `TitleReady` |
| `enterInteractive` | Logs that the legacy saves marker self-check runs against the scratch root (real save existence is tracked by `RuntimeEngine` `BcsPersistence`); runs `run_saves_self_check()` (real `PersistenceService` slot 0 round-trip + `.bak` rotation + corrupt-primary backup recovery in isolated scratch root `<tempDirectory>/DrunkenGoddessReflux/p29_saves_check`, user `/data` slots untouched) and emits the gate-7 `saves:` marker; logs `interactive ready`. | `InteractiveReady`, `StartupComplete` |

Frame loop (`RuntimeFacade::pump`):

* `beginFrame()` records `monotonicNanos()` and returns `FrameTimer{60, 0.25}.tick()`.
* `stepFrame(dt)` polls input (`Ps4InputIntegration::stats()` counters; emits
  gate-6 `pad: RESULT PASS` on the first real fresh hardware sample), presents
  one frame through the unified `Ps4VideoPresentation::tick` /
  `Ps4VideoPresenter::present` path (clear -> optional movie quad -> overlay
  callback -> `endFrame`, with `VideoService::update` driven by the bridge) and
  emits gate-5 `video: RESULT PASS` / `RESULT FAIL reason=...` once real
  playback/upload state (or a real error) is observed, notifies the
  `present_observer` and `frame_observer`, then sleeps the remaining time
  toward a 60 Hz period (`1e9 / 60` ns) when `pace_frames` is enabled.
* `exitRequested()` returns `true` after a fatal frame/presentation error or
  when the optional `exit_requested` callback reports exit; otherwise a console
  run continues until the system terminates the process. A bounded run is
  available through `RuntimeFacadeOptions::maxFrames` (host tests) and the PS4
  ELF `--max-frames N` flag (0/unset = run forever).
* Shutdown always runs for every attempted phase in reverse order
  (`shutdownTitle` -> `shutdownPackage` -> `shutdownPlatform`) and is
  idempotent. At the end of an attempted `shutdownTitle`, `Ps4RuntimePorts`
  verifies video/input/audio/mixer/renderer release and emits gate-10
  `cleanup: RESULT PASS audio_closed=1 pad_closed=1 video_closed=1
  renderer_closed=1` (or `RESULT FAIL reason=teardown-incomplete ...`); if
  input never produced a fresh sample it first emits `pad: RESULT FAIL
  reason=...`.

## 3. Runtime asset, save and log paths

| Path | Owner | Notes |
|---|---|---|
| `/app0/eboot.bin` | platform | Packaged executable path reported by `platformExecutablePath()`; no relative paths on PS4. |
| `/app0/assets` | `AssetRegistry::mount` | Default asset root; expects `/app0/assets/manifest.json` (schema `dg.asset-manifest/1`, see `docs/ps4/asset_pipeline.md`). Missing/invalid manifest logs a warning and startup continues with assets unmounted. |
| `/app0/movies/prepared_movies_manifest.json` | `VideoService` | First probe. Fallbacks: `/app0/assets/prepared_movies_manifest.json`, `/app0/prepared_movies_manifest.json`; an explicit `movies_manifest_path` overrides the probe list. |
| `/data/DrunkenGoddessReflux/save` | persistence | Platform default save root for `appName="DrunkenGoddessReflux"` (`resolveAppPaths`). `save_root_override` can replace it in `Ps4RuntimeConfig`. This is the runtime root to verify on console; the separate `dg::save` DGRS helpers use `/data/DGR-PS4`. |
| root-relative persistence files | `PersistencePaths` | `PersistencePaths` joins `save/profile.sav`, `save/challenge.sav`, `save/system.sav`, `save/slots/slot_0..15.sav`, `config/settings.sav`, `config/achievements.sav`, `config/benchmark_in_progress.txt` under the resolved root. With the default PS4 root, the `save/...` entries therefore resolve one level deeper (`/data/DrunkenGoddessReflux/save/save/...`) and config entries under `/data/DrunkenGoddessReflux/save/config/...`. **Unresolved**: inherited from the existing persistence/platform path composition; p27/p28 settle the canonical root and `save/save` composition, then verify on hardware. |
| `/data/drunken-goddess-reflux` | persistence | Default read-only legacy d09 migration source on PS4 (`legacy_root`); skipped if empty. |
| `/temp0/DrunkenGoddessReflux/cache` | platform | Regenerable cache root; log directory is `<cacheDir>/logs`, so default telemetry is `/temp0/DrunkenGoddessReflux/cache/logs/telemetry.log`. |
| `/temp0/DrunkenGoddessReflux/p29_saves_check` | `run_saves_self_check` | Isolated scratch root for the gate-7 `saves:` self-check (`PersistencePathOptions{app_name="DrunkenGoddessRefluxP29Check", root_override=<tempDirectory>/DrunkenGoddessReflux/p29_saves_check}`); slot 0 artifacts are removed after the check and `/data` user slots are never touched. |

The `ps4-runtime` job packages only `eboot.bin`, `sce_sys/param.sfo`,
`sce_sys/icon0.png` and the `sce_module` stubs; it does **not** stage
`/app0/assets` or movie manifests. The runtime tolerates that (warnings, idle
video, empty asset registry). Asset-enabled builds need the full wave-5
package pipeline (`docs/ps4/packaging.md` and the `ps4-full-package` job).

## 4. Cross-built binary layout and imports (s12 baseline local evidence)

Built locally on Windows with Git Bash using OpenOrbis v0.5.4
(`C:/Users/RDP/AppData/Local/Temp/opencode/openorbis`), Clang 20.1.8, LLD
20.1.8, CMake 3.31.6 and Ninja. Command:

```bash
export PATH="/c/mingw64/bin:$PATH"
export OO_PS4_TOOLCHAIN="C:/Users/RDP/AppData/Local/Temp/opencode/openorbis"
export PS4_OUT_DIR="C:/Users/RDP/AppData/Local/Temp/opencode/s12-runtime-out"
export PS4_BUILD_ROOT="C:/Users/RDP/AppData/Local/Temp/opencode/s12-runtime-build"
cd /c/dgps4-a54/repo && bash scripts/ps4/ci/build-ps4-runtime.sh
```

Artifacts (hashes recorded in the run's `SHA256SUMS.txt`; the fake PKG bytes are
not reproducible across timestamps per `docs/ps4/packaging.md` section 5):

| Artifact | Bytes | SHA-256 |
|---|---|---|
| `drunken_goddess.elf` | 4,033,832 | `34ada541f27275148e7943280b5fdd0bf4d654a0088a0a92bc91db53bb18b944` |
| `drunken_goddess.oelf` | 4,149,464 | `5eb90c01fa8988d6e3bbe19b235c1b827dea359f2e66633009b8814b4d9860fb` |
| `drunken_goddess.eboot.bin` | 2,991,728 | `df7fc7600251ec12641f76f8c6dfac6cfc410a1d69cdc0a908b1708d2f446487` |
| `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` | 6,619,136 | `1a379536c014909235cc32cb379fd748ae2cc3f4a9d12adec68e4e8aff25b241` |

`build-info.txt` reports `pkg_validate_ok_checks=28`, `packaging=ok`,
`content_id=IV0000-DGOD00001_00-DRUNKENGODDESS00`, `title_id=DGOD00001`. The
OELF header reports `Type: SCE Executable (ASLR) - 0xFE10`,
`Machine: EM_X86_64`, entry `0xb5e38`, 9 program headers, 218 section headers;
the eboot is an fSELF (`4f 15 3d 1d`) and the PKG magic is `7f 43 4e 54`.

ELF header and segments (`readelf -hW` / `-lW`):

* ELF64, little-endian, `ET_DYN` PIE x86-64, entry point `0xb5e38`, 9 program
  headers, 218 section headers.
* `.text`: offset `0x004000`, size `0x201ed5` (2,105,045 bytes), `AX`.
* `.rodata`: offset `0x2228c0`, size `0x221b0` (139,696 bytes), `AMS`.
* `.dynsym` `0xba0` bytes, `.dynstr` `0x808` bytes, `.rela.dyn` `0x19fc8` bytes,
  `.init_array` 8 bytes.

| LOAD | Offset | VirtAddr | FileSz | MemSz | Flags | Align |
|---|---|---|---|---|---|---|
| 1 | `0x004000` | `0x0` | `0x202640` | `0x202640` | R E | `0x4000` |
| 2 | `0x206640` | `0x202640` | `0x0a577c` | `0x0a577c` | R | `0x1000` |
| 3 | `0x2ac000` | `0x2a8000` | `0x00c648` | `0x00c648` | RW | `0x4000` |
| 4 | `0x2bc000` | `0x2b8000` | `0x004420` | `0x0088d8` | RW | `0x4000` |

Additional headers: `TLS` (`0x2a7dc0`), `DYNAMIC` (`0x2b1628`, `0x1b0` bytes),
`GNU_RELRO` (`0x2a8000`, `0xc648` bytes), `GNU_STACK` RW (non-executable).
`main` is a GLOBAL DEFAULT function at `0x20` in `.text`, size 6816 bytes;
`ps4_entry.cpp` and the `dg::ps4app::RuntimeFacade` / `Ps4RuntimePorts` symbols
are present in the symbol table. `.rodata` contains the expected runtime path
and log strings (`/app0/assets`,
`/app0/movies/prepared_movies_manifest.json`, `DrunkenGoddessReflux`, etc.).

Dynamic dependencies (`DT_NEEDED`, 6): `libkernel.so`, `libScePad.so`,
`libSceAudioOut.so`, `libSceUserService.so`, `libSceVideoOut.so`,
`libSceGnmDriver.so`. `build-ps4-runtime.sh` fails if any is missing or if
`main` is not defined.

Named undefined dynamic symbols (118): 54 `sce*` imports and 64
libc/libc++/pthread symbols (full sorted list in
`drunken_goddess.imports.txt`; `readelf` additionally shows the unnamed null
symbol 0 as UND). The s09 cross-compile audit reports the same 118 undefined
symbols with 0 unresolved.

* `sce*` by provider: `sceAudioOut*` 5, `sceGnmSubmitDone` 1,
  `sceKernel*` 10, `scePad*` 6, `scePthread*` 19, `sceUserService*` 4,
  `sceVideoOut*` 9.
* Examples of libc/pthread imports: `__tls_get_addr`, `_open`, `mmap`,
  `poll`, `pthread_create`, `pthread_mutex_*`, `sce` wrappers are resolved by
  the OpenOrbis stub libraries at link time (the s09 cross-compile audit allows
  these six libraries). `sceGnmSubmitDone` is referenced by the PS4 video flip
  path (`src/video/ps4_videoout.cpp`); the s12 `ps4-runtime` CI script pins
  `-DDG_RENDER_PS4_GNM=OFF` and the shell uses the Software renderer. PS4
  targets default `DG_RENDER_PS4_GNM=ON` in `src/render/CMakeLists.txt`; the
  wave-5 runtime rebuilds with GNM ON + real assets (p28/p29), after which the
  artifact sizes/hashes/imports above must be re-recorded.

## 5. Console run steps

Follow `docs/ps4/packaging.md` sections 4.1-4.2 (hardware steps are
**Unverified** here):

1. Prepare a GoldHEN-enabled PS4 (GoldHEN v2.4b18 supports firmware up to
   11.00; newer firmware needs a different enabler route) and confirm GoldHEN
   services are active.
2. Copy `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` from the `ps4-runtime-*`
   artifact (or the local output directory) to a USB drive or the `/data/pkg`
   install route.
3. Install through GoldHEN Debug Settings -> Package Installer (or Remote
   Package Install); the package is an unsigned fake PKG accepted only while
   the enabler patches install/launch checks.
4. Launch "Drunken Goddess Reflux" from the PS4 home screen. The process starts
   at `main`, initializes platform/persistence/assets/renderer/audio/input/video,
   emits all six built-in milestones through `RuntimeFacade` (`process_start`,
   `platform_ready`, `package_ready`, `title_ready`, `interactive_ready`,
   `startup_complete`), writes subsequent telemetry, and enters the 60 Hz loop
   (it does not exit on its own unless `--max-frames N` is supplied; terminate
   from the system UI or debugger). Runtime markers wired by p29: `audio:`
   (`prepareTitle`), `pad:` (`stepFrame`/`shutdownTitle`), `video:`
   (`stepFrame`), `saves:` (`enterInteractive`), `cleanup:` (`shutdownTitle`),
   `console_commands:` (`--console-commands-check`), fatal path
   (`--simulate-fatal --telemetry-file <dedicated file>`), and `MEMORY`
   snapshots (startup + every 300 frames). `first-light:` is emitted by
   `dg_ps4_firstlight` and `ui_2d:` by `dg_ps4_ui2d` (dedicated PS4 drivers);
   real GNM game flow remains PENDING p28. No console run has been executed.
5. Inspect GoldHEN Klog (TCP 3232) or FTP (2121), or pull
   `/temp0/DrunkenGoddessReflux/cache/logs/telemetry.log` if writable, and run
   `telemetry_check.py --full-startup` to verify the six milestones and frame
   telemetry. Missing `/app0/assets` or movie manifests are expected with the
   s12 shell PKG and appear as warnings; asset-enabled testing requires the
   wave-5 package pipeline with staged real game assets.
6. Record console model, firmware, GoldHEN/exploit hash, install route, launch
   result and Klog output in the device test report.

## 6. Binding to r11 when it lands

Upstream r11 (`Host runtime application shell integrating all core libraries`)
was still `claimed` at delivery time; no r11 target/docs existed to link
against yet. The intended seam is small and keeps r11 host-buildable:

* `ps4_entry.cpp` depends only on `RuntimeFacade` + `RuntimePorts`; it does not
  need to change when r11 arrives.
* Add an r11-backed `RuntimePorts` implementation (either a new adapter or
  `Ps4RuntimePorts` delegating phases/steps to r11 services) mapping r11's boot
  flow onto the four startup phases: platform init -> `initializePlatform`;
  asset/pack/save stores -> `preparePackage`; renderer/audio/input/video/UI
  boot -> `prepareTitle`; boot-flow interactive transition ->
  `enterInteractive`. Keep the existing `StartupMilestone` sink so telemetry
  output stays compatible.
* Drive r11's frame/update step from `stepFrame(dt)` while retaining the
  60 Hz `beginFrame()` pacing and per-frame telemetry observer. The r25
  `AvLoopAdapter` (`src/runtime/av_loop_adapter.h`) is already documented as an
  isolated hook for r11's loop; `Ps4RuntimePorts` should delegate A/V ticking to
  that adapter or the r11 shell once available instead of owning
  `VideoService` directly.
* Keep PS4-only code behind `DG_TARGET_PS4`; r11's host executable and its
  deterministic headless tests must build on host compilers without OpenOrbis.
  Add an integration test that runs `RuntimeFacade` with the r11-backed ports
  (host) once r11's service interfaces are frozen, then re-run
  `scripts/ps4/ci/build-ps4-runtime.sh` to confirm the ELF still links and
  imports the same six platform stubs plus any new r11-driven services.

## 7. Local verification

* Host: `cmake -S repo -B build-host -DCMAKE_BUILD_TYPE=Release
  -DDG_BUILD_TESTS=ON -DDG_CXX_STANDARD=17`, target `dg_ps4_app_tests` built
  and passed (`dg_ps4_app_tests: all checks passed`; `ctest -R dg_ps4_app_tests`
  1/1 passed).
* PS4: `scripts/ps4/ci/build-ps4-runtime.sh` completed the ELF -> OELF/eboot ->
  fake PKG pipeline (28/28 `pkg_validate` checks OK).
* Workflow: `python scripts/ps4/ci/validate-workflow.py` -> OK (51 steps, 4
  pinned actions, 0 errors).
* See `reports/tasks/s12.md` for the complete command/result log and the
  upstream host-build caveat encountered on this runner.
