# PS4 runtime entry point and full application ELF (task s12)

Status: implemented and host-tested; the OpenOrbis runtime ELF/OELF/eboot/fake PKG
pipeline was run locally in full. PS4 hardware install/launch is **Unverified**
(no console available on this runner). Upstream task **r11** (host runtime
application shell) had not landed on `main` when s12 was delivered; it is now
available on `origin/agent-51/r11` (commit `1d7d115`), and section 6 documents
the concrete binding seam that keeps this entry point ready for r11.

## 1. Components and CMake wiring

| File | Target | Notes |
|---|---|---|
| `src/ps4_app/ps4_entry.cpp` | `drunken_goddess` (PS4 only) | PS4 `main()`; replaces `src/main.cpp` when `DG_TARGET_PS4=1`. Host builds never compile it. |
| `src/ps4_app/runtime_facade.{h,cpp}` | `dg_ps4_app` (all targets) | Host-testable lifecycle state machine and narrow `RuntimePorts` contract; no PS4/OpenOrbis headers. |
| `src/ps4_app/ps4_runtime_ports.{h,cpp}` | `dg_ps4_app` (PS4 only) | Concrete ports wiring platform, persistence, assets, renderer, audio, input, video and 60 Hz pacing. |
| `src/ps4_app/CMakeLists.txt` | — | Builds `dg_ps4_app`; on PS4 also compiles the ports and links `dg_platform`, `dg_audio`, `dg_input`, `dg_video`, `dg_render`, `dg_runtime`, `dg_persistence`, `dgpack`. Sets `DG_PS4_APP_HAVE_VIDEOOUT_ORBIS=1` when `DG_VIDEO_PS4_ORBIS` is on. |
| `tests/ps4_app/test_runtime_facade.cpp` | `dg_ps4_app_tests` (host only) | 12 test functions covering lifecycle, rollback, restart, pump limits, milestone sink. |
| `scripts/ps4/ci/build-ps4-runtime.sh` | CI/local build | CMake cross-build, ELF/import/entry audit, `create-fself`, fake PKG packaging and checksums. |

`CMakeLists.txt` adds `src/ps4_app` (and `tests/ps4_app` when tests are enabled)
and registers both targets in the required-target lists. `src/CMakeLists.txt`
keeps the host `drunken_goddess` executable on `src/main.cpp` + `dg_core`; for
`DG_TARGET_PS4` it compiles `ps4_app/ps4_entry.cpp` and links `dg_ps4_app` +
`dg_core`. `tools/ci/host_test_inventory.py` registers the `ps4_app` module test
`dg_ps4_app_tests`.

`.github/workflows/build-ps4.yml` already has the `ps4-runtime` job ("OpenOrbis
drunken_goddess runtime ELF + fake PKG build"). It runs
`scripts/ps4/ci/build-ps4-runtime.sh` and uploads `$PS4_OUT_DIR` as artifact
`ps4-runtime-${{ github.run_id }}-${{ github.run_attempt }}` (14-day retention),
publishing `build-info.txt`, `SHA256SUMS.txt` and the PKG log tail in the job
summary. The workflow did not need structural changes; the script now also
writes deterministic `drunken_goddess.readelf-{header,sections,segments,dynamic,symbols}.txt`
and `drunken_goddess.imports.txt` dumps (all covered by `SHA256SUMS.txt`) and
fails unless the ELF is ELF64/x86-64 PIE, its `DT_NEEDED` list contains
`libkernel.so` and only the six allow-listed OpenOrbis stub libraries, a GLOBAL
DEFAULT `main` function symbol is defined, and `.text` is readable. The parsed
values are recorded in `build-info.txt` as `elf_bytes`, `elf_text_bytes`,
`elf_text_hex`, `elf_needed_libs`, `elf_sce_imports`,
`elf_undefined_symbols` and `elf_main_symbol`.

## 2. Entry flow and lifecycle

`ps4_entry.cpp`:

1. Parses CLI arguments with `dg::core::parse_cli`; `--help`, `--version` and
   `--self-test` return before any runtime service is touched.
2. Creates the `dg::core::Logger` (`--log-file` appends to a file, otherwise a
   stderr sink), initializes `dg::core::AppTelemetry` (enabled by default,
   `--telemetry-file` overrides the path, `--no-telemetry` disables the file),
   installs the default logger and emits `StartupMilestone::ProcessStart`.
3. Builds `Ps4RuntimePorts` with a `frame_observer` that calls
   `telemetry.record_frame(step_nanos)` for every frame and
   `telemetry.log_frame_stats()` every 300 frames.
4. Runs `RuntimeFacade::run()` (start phases, frame pump, shutdown) with a
   milestone sink forwarding `PlatformReady`, `PackageReady`, `TitleReady`,
   `InteractiveReady`, `StartupComplete` to telemetry.
5. On startup failure logs `startup failed: <phase>: <detail>`, flushes/shuts
   down telemetry and returns 1. On clean shutdown logs
   `runtime shutdown complete`, flushes/shuts down telemetry and returns 0.

`RuntimeFacade` phase/rollback contract:

| Phase | `Ps4RuntimePorts` work | Milestone |
|---|---|---|
| `initializePlatform` | `dg::platform::initialize()`, `resolveAppPaths({appName="DrunkenGoddessReflux"})`, `ensureAppDirectories()`, logs save/cache/log paths (directory failure is a warning). Failure aborts startup. | `PlatformReady` |
| `preparePackage` | Creates `PersistenceService::for_platform({app_name})`, calls `ensure_directories()` and `bootstrap()` (warnings on failure); creates `AssetRegistry` and `mount({asset_root="/app0/assets"})` (warning and continue if manifest missing/rejected). | `PackageReady` |
| `prepareTitle` | Initializes `Renderer` (`Software` 1280x720 default, `Null` when `software_renderer=false`; failure aborts). Opens PS4 audio (`Ps4AudioRuntime::openWithMixer`, 48000 Hz stereo, `Mixer` 48000/64 voices) and starts it (warning on failure). Creates `make_ps4_runtime_input()` and starts it (warning/null tolerated). Creates `VideoService` (`app0Root=/app0`, `app0Mount=/app0`, backend `Auto`, audio sync `AudioMaster`, optional `Ps4VideoOutUploader` + renderer when `DG_VIDEO_PS4_ORBIS`) and probes movie manifests (warning/idle if none). | `TitleReady` |
| `enterInteractive` | Logs `has_game_save` from persistence and `interactive ready`. | `InteractiveReady`, `StartupComplete` |

Frame loop (`RuntimeFacade::pump`):

* `beginFrame()` records `monotonicNanos()` and returns `FrameTimer{60, 0.25}.tick()`.
* `stepFrame(dt)` polls input, calls `VideoService::update(dt)`, submits one
  renderer `beginFrame(black)`/`endFrame()` pair (errors logged once), invokes
  the frame observer, then sleeps the remaining time toward a 60 Hz period
  (`1e9 / 60` ns) when `pace_frames` is enabled.
* `exitRequested()` currently always returns `false`: on a console the shell is
  expected to run until the system terminates the process. A bounded run is
  available through `RuntimeFacadeOptions::maxFrames` (used by host tests).
* Shutdown always runs for every attempted phase in reverse order
  (`shutdownTitle` -> `shutdownPackage` -> `shutdownPlatform`) and is
  idempotent.

## 3. Runtime asset, save and log paths

| Path | Owner | Notes |
|---|---|---|
| `/app0/eboot.bin` | platform | Packaged executable path reported by `platformExecutablePath()`; no relative paths on PS4. |
| `/app0/assets` | `AssetRegistry::mount` | Default asset root; expects `/app0/assets/manifest.json` (schema `dg.asset-manifest/1`, see `docs/ps4/asset_pipeline.md`). Missing/invalid manifest logs a warning and startup continues with assets unmounted. |
| `/app0/movies/prepared_movies_manifest.json` | `VideoService` | First probe. Fallbacks: `/app0/assets/prepared_movies_manifest.json`, `/app0/prepared_movies_manifest.json`; an explicit `movies_manifest_path` overrides the probe list. |
| `/data/DrunkenGoddessReflux/save` | persistence | Platform default save root for `appName="DrunkenGoddessReflux"` (`resolveAppPaths`). `save_root_override` can replace it in `Ps4RuntimeConfig`. |
| root-relative persistence files | `PersistencePaths` | `PersistencePaths` joins `save/profile.sav`, `save/challenge.sav`, `save/system.sav`, `save/slots/slot_0..15.sav`, `config/settings.sav`, `config/achievements.sav`, `config/benchmark_in_progress.txt` under the resolved root. With the default PS4 root, the `save/...` entries therefore resolve one level deeper (`/data/DrunkenGoddessReflux/save/save/...`) and config entries under `/data/DrunkenGoddessReflux/save/config/...`. This is inherited from the existing persistence/platform path composition; verify on hardware or change via the existing persistence path options. |
| `/data/drunken-goddess-reflux` | persistence | Default read-only legacy d09 migration source on PS4 (`legacy_root`); skipped if empty. |
| `/temp0/DrunkenGoddessReflux/cache` | platform | Regenerable cache root; log directory is `<cacheDir>/logs`, so default telemetry is `/temp0/DrunkenGoddessReflux/cache/logs/telemetry.log`. |

The `ps4-runtime` job packages only `eboot.bin`, `sce_sys/param.sfo`,
`sce_sys/icon0.png` and the `sce_module` stubs; it does **not** stage
`/app0/assets` or movie manifests. The runtime tolerates that (warnings, idle
video, empty asset registry). Asset-enabled builds need the full clean-room
package pipeline (`docs/ps4/packaging.md` and the `ps4-full-package` job).

## 4. Cross-built binary layout and imports (local evidence)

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
| `drunken_goddess.elf` | 4,050,808 | `a3efa13aa4c16b65cc101e89cc52fb5010ced132900fc169540e3d2d373534f4` |
| `drunken_goddess.oelf` | 4,166,440 | `cee1485b59ce56de649a17a46622c609c431430e01f1c5b86009e8d12f2a43c4` |
| `drunken_goddess.eboot.bin` | 3,008,144 | `9721d2813fdd68eda03bab53ee7fcc724b354da38a8159f955d5f082ccacc087` |
| `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` | 6,619,136 | time-dependent fake-PKG hash (see note) |
| `drunken_goddess.imports.txt` | 3,592 | `794755ad6a1dd3d3e5e51a0531e3337e830510ef388bbb29efdbb7eabede025b` |
| `drunken_goddess.readelf-header.txt` | 1,003 | `854e0860e259183232329216b9e2a8776cfdc64e4bc29c67fc24b8ac50e547fe` |
| `drunken_goddess.readelf-sections.txt` | 46,178 | `b2231e6e4c43107cf40815427adf6c85fd795d8646c3447bb02829eb47a1d0da` |
| `drunken_goddess.readelf-segments.txt` | 30,994 | `b2c077c810450439acbd950347e23d97d878a13b72ff00f20895c30bb973ec32` |
| `drunken_goddess.readelf-dynamic.txt` | 1,617 | `d4c227c3accd1dd8b8bd28ecdbb71df8c147dd147b6891f6914e7d2398d7244a` |
| `drunken_goddess.readelf-symbols.txt` | 1,533,862 | `d822b17c7a44d99887a1898ca05feb0be9a798887e9c0b504c02d6f98375ff27` |

The ELF, OELF, eboot and readelf/import audit hashes were identical across
repeated local script runs on the same tree (the hashes above are the final
post-merge run). `build-info.txt` reports
`pkg_validate_ok_checks=28`, `packaging=ok`,
`content_id=IV0000-DGOD00001_00-DRUNKENGODDESS00`, `title_id=DGOD00001`,
`elf_bytes=4050808`, `elf_text_bytes=2106789`, `elf_text_hex=0x2025a5`,
`elf_needed_libs=libkernel.so,libScePad.so,libSceAudioOut.so,libSceUserService.so,libSceVideoOut.so,libSceGnmDriver.so`,
`elf_sce_imports=54`, `elf_undefined_symbols=118` and
`elf_main_symbol=0x0000000000000020 size=6816`; the log records
`ELF audit: needed=... sce_imports=54 undefined=118 main=0x0000000000000020
size=6816 .text=0x2025a5 (2106789 bytes)`. The OELF header reports
`Type: SCE Executable (ASLR) - 0xFE10`, `Machine: EM_X86_64`, entry `0xb5e38`,
9 program headers, 220 section headers; the eboot is an fSELF (`4f 15 3d 1d`)
and the PKG magic is `7f 43 4e 54`.

ELF header and segments (`readelf -hW` / `-lW`):

* ELF64, little-endian, `ET_DYN` PIE x86-64, entry point `0xb5e38`, 9 program
  headers, 220 section headers.
* `.text`: offset `0x004000`, size `0x2025a5` (2,106,789 bytes), `AX`.
* `.rodata`: offset `0x222f90`, size `0x22200` (139,776 bytes), `AMS`.
* `.dynsym` `0xba0` bytes, `.dynstr` `0x808` bytes, `.rela.dyn` `0x19fc8` bytes,
  `.init_array` 8 bytes.

| LOAD | Offset | VirtAddr | FileSz | MemSz | Flags | Align |
|---|---|---|---|---|---|---|
| 1 | `0x004000` | `0x0` | `0x202d10` | `0x202d10` | R E | `0x4000` |
| 2 | `0x206d10` | `0x202d10` | `0x0a5898` | `0x0a5898` | R | `0x1000` |
| 3 | `0x2b0000` | `0x2ac000` | `0x00c648` | `0x00c648` | RW | `0x4000` |
| 4 | `0x2c0000` | `0x2bc000` | `0x004420` | `0x0088d8` | RW | `0x4000` |

Additional headers: `TLS` (`0x2a85a8`), `DYNAMIC` (`0x2b5628`, `0x1b0` bytes),
`GNU_RELRO` (`0x2ac000`, `0xc648` bytes), `GNU_EH_FRAME` (`0x286f50`, `0xfa1c`
bytes), `GNU_STACK` RW (non-executable).
`main` is a GLOBAL DEFAULT function at `0x20` in `.text`, size 6816 bytes;
`ps4_entry.cpp` and the `dg::ps4app::RuntimeFacade` / `Ps4RuntimePorts` symbols
are present in the symbol table. `.rodata` contains the expected runtime path
and log strings (`/app0/assets`,
`/app0/movies/prepared_movies_manifest.json`, `DrunkenGoddessReflux`, etc.).

Dynamic dependencies (`DT_NEEDED`, 6): `libkernel.so`, `libScePad.so`,
`libSceAudioOut.so`, `libSceUserService.so`, `libSceVideoOut.so`,
`libSceGnmDriver.so`. `build-ps4-runtime.sh` fails if `libkernel.so` or any of
the five service stubs is missing, if any other library appears in `DT_NEEDED`,
or if a GLOBAL DEFAULT `main` is not defined.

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
  path (`src/video/ps4_videoout.cpp`); the GNM renderer backend remains OFF by
  default (`DG_RENDER_PS4_GNM=OFF`) and the shell uses the Software renderer.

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
   writes `startup_complete` and subsequent telemetry, and enters the 60 Hz
   loop (it does not exit on its own; terminate from the system UI or debugger).
5. Inspect GoldHEN Klog (TCP 3232) or FTP (2121), or pull
   `/temp0/DrunkenGoddessReflux/cache/logs/telemetry.log` if writable, to verify
   the milestones (`PlatformReady` through `StartupComplete`) and frame
   telemetry. Missing `/app0/assets` or movie manifests are expected with the
   skeleton runtime PKG and appear as warnings; asset-enabled testing requires
   the full package pipeline with staged clean-room assets.
6. Record console model, firmware, GoldHEN/exploit hash, install route, launch
   result and Klog output in the device test report.

## 6. Binding to r11

Upstream r11 (`Host runtime application shell integrating all core libraries`)
was still `claimed` while s12 was implemented; it has since been delivered on
`origin/agent-51/r11` (commit `1d7d115`, not yet merged into this s12 branch or
`origin/main`). Its implementation is `dg::app` (`dg_runtime_app` static lib +
host `dg_runtime` executable, host-only and skipped on `DG_TARGET_PS4`) with
`AppOptions`/`parse_app_options`, `AppAssets`, `AppAudio`, `AppScene`,
`AppWindow`, deterministic input scripts, `run_runtime_session()` (returns
`RuntimeRunResult`), `run_runtime_app()`, 17 unit/integration tests, and
`docs/architecture/runtime_app.md`. The seam stays small and keeps r11
host-buildable:

* `ps4_entry.cpp` depends only on `RuntimeFacade` + `RuntimePorts`; it does not
  need to change when r11 is wired in. `dg::app::run_runtime_session()` is a
  fixed-tick deterministic host session, so either add an incremental
  step/update entry point to `dg_runtime_app` or wrap it for deterministic
  tick stepping; do not call the blocking whole-session loop from
  `stepFrame`.
* Add an r11-backed `RuntimePorts` implementation (either a new adapter or
  `Ps4RuntimePorts` delegating phases/steps to r11 services) mapping r11 boot
  pieces onto the four startup phases: platform/window init ->
  `initializePlatform`; asset/pack/save stores (`AppAssets`, persistence
  bootstrap, manifest mount) -> `preparePackage`; renderer/audio/input/video/UI
  boot (`AppScene`, `AppAudio`, `VideoService` manifest check, input) ->
  `prepareTitle`; boot-flow interactive transition -> `enterInteractive`. Keep
  the existing `StartupMilestone` sink so telemetry output stays compatible.
* Drive r11's per-tick update from `stepFrame(dt)` while retaining the 60 Hz
  `beginFrame()` pacing and per-frame telemetry observer. The r25
  `AvLoopAdapter` (`src/runtime/av_loop_adapter.h`) remains the isolated A/V
  loop seam; once r11 drives video, delegate tick/flip to that adapter instead
  of owning `VideoService` directly.
* Keep PS4-only code behind `DG_TARGET_PS4`; r11's host executable and
  deterministic headless tests build on host compilers without OpenOrbis. When
  merging r11 into s12, reconcile the shared `CMakeLists.txt`,
  `tools/ci/host_test_inventory.py` registration lines and the renamed
  `dg_runtime` (video library -> `dg_video_runtime`, `dg::runtime` alias)
  references. Add a host integration test that runs `RuntimeFacade` with the
  r11-backed ports, then re-run `scripts/ps4/ci/build-ps4-runtime.sh` to confirm
  the ELF still links and imports the same six platform stubs plus any new
  r11-driven services.

## 7. Local verification

* Host: `cmake -S repo -B build-host -G Ninja -DCMAKE_BUILD_TYPE=Release
  -DDG_BUILD_TESTS=ON -DDG_CXX_STANDARD=17` built cleanly; after merges with
  origin/main the incremental builds ran 35/35 then 8/8 steps and CTest passed
  131/131 then 132/132 tests including `dg_ps4_app_tests`
  (`dg_ps4_app_tests: all checks passed`).
* PS4: `scripts/ps4/ci/build-ps4-runtime.sh` completed the ELF -> OELF/eboot ->
  fake PKG pipeline (28/28 `pkg_validate` checks OK); the second run produced
  byte-identical ELF/OELF/eboot/readelf audit outputs and reported
  `ELF audit: needed=libkernel.so,libScePad.so,libSceAudioOut.so,libSceUserService.so,libSceVideoOut.so,libSceGnmDriver.so sce_imports=54 undefined=118 main=0x0000000000000020 size=6816 .text=0x2025a5 (2106789 bytes)`.
* Cross-compile matrix: `scripts/ps4/ci/build-ps4-cross-compile.sh` ->
  `overall=PASS passed=24 failed=0 skipped=1`, `drunken_goddess` PASS with
  `undef=118 sce_imports=54 unresolved=0` (only skip is `dg_ps4_firstlight`,
  which needs OpenGNM).
* Workflow: `python scripts/ps4/ci/validate-workflow.py` -> OK (51 steps, 4
  pinned actions, 0 errors).
* See `reports/tasks/s12.md` for the complete command/result log and the
  upstream merge history/verification notes.
