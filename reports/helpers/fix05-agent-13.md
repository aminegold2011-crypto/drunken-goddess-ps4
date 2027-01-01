# fix05 — agent-13 helper report: single shared VideoService wiring (P01-D) + real decoded boot logo

## Summary

HELPER slice (owner agent-44) on branch `agent-13/help-fix05`, based on the p95
candidate base `a520f1f1` (`origin/agent-2/p95`) as directed by the owner.
Code commit: `d4df72751df5932f57f26c934749afef3af5abb8` (`d4df7275`); the report
and evidence JSON are committed on top of it.

Delivered two connected pieces:

1. **P01-D: one shared `VideoService`.** `ps4_entry.cpp` now hands the
   ports-owned PS4 `VideoService` (PS4 decode backend / OpenH264 + unified
   presenter uploader + audio-out clock) to `RuntimeEngine` through
   `RuntimeEngineConfig::shared_video_service` + `shared_video_preload`.
   `RuntimeEngine` no longer creates a second dead `VideoService` when a shared
   one is injected, never double-ticks the shared instance, exposes
   `videoService()`, and keeps the owner's service alive across its own
   teardown. `Ps4RuntimePorts` gained the shared movie-playback API
   (`videoService`, `preloadMovie`, `playMovie`, `playBootLogo`, `stopMovie`,
   `moviePlaying`).
2. **Real decoded boot logo.** The localized boot logo
   (`Movie/Logo/T_PRERENDER_OP_{EN,JP,SC}.mp4`) is no longer only an inventory
   metadata timer in the runtime path. A new `BootLogoVideoBackend` seam in
   `ConvertedBootMediaPlayer` is backed by `VideoServiceBootLogoBackend`, which
   resolves the catalog movie, preloads it (through `Ps4VideoPresentation::preload`
   on PS4 so the presenter dimensions are configured), calls
   `VideoService::play(0)`, steps `VideoService::update(dt)` during the boot
   slice, reports decoded elapsed/duration, and stops the service on end.
   `RuntimeEngine::run_boot_to_title` injects this backend whenever a shared
   service with a loaded prepared-movie catalog is present.

Host verification is real: a new 168-check host test (`dg_ps4_boot_logo_video_tests`)
passes, including decoding the **original** 1920x1080 High@L4.2 H.264
`T_PRERENDER_OP_EN.mp4` (973 frames, 40.541667 s, 83,715,183 bytes, sha256
`3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423`)
through the shared `VideoService` + `RuntimeEngine` boot flow with the real
OpenH264 hook: 973/973 frames decoded and uploaded, frame-0 RGBA8 sha256
`32731f4b47885d3b4f95968d17193edda666ec8567b95fa53b07fed603ceb2df` equals
agent-8's independent OpenH264 measurement. All 8 neighboring host test binaries
also pass.

**Explicit limits (not claimed as done):** `ps4_entry.cpp` and
`ps4_runtime_ports.cpp/.h` are compiled only for `DG_TARGET_PS4`; the host Ninja
build does not compile them (reviewed by inspection against the headers, but an
Orbis build/typecheck is still required). PS4 hardware execution of the boot
logo path and the audio-clock interaction are **console-PENDING**.

## Findings

- **The P01-D bug was real and is fixed at the wiring level.** Before this
  change, `Ps4RuntimePorts::prepareTitle` (called from `facade.start(ports)`)
  created the single PS4 `VideoService` with `makePs4VideoServiceConfig`
  (`backend = Ps4Decode`, `uploader = &presenter`,
  `audioSync = Ps4AudioOutClock`), while `RuntimeEngine::Impl::initialize`
  unconditionally constructed its own plain `VideoService(VideoServiceConfig{})`
  and never shared the ports instance. `RuntimeEngine::Impl` now uses
  `owned_video_service` only when no `shared_video_service` is injected;
  `video_service` is the active raw pointer. `FrameStepper::tick` ticks only
  the engine-owned service; the shared service remains ticked by the PS4
  presentation path (`Ps4VideoPresentation::tick`) so it is not advanced twice.
  Teardown clears the raw pointer before resetting the optional owned instance
  and never destroys the caller-owned service.
- **The boot flow now plays the logo through the shared service.** `run_boot_to_title`
  injects `VideoServiceBootLogoBackend` only when `shared_video_service != nullptr`,
  `enable_video`, and `shared_video_service->hasCatalog()`. On the host
  `RuntimeEngine` tests the backend is exercised with both a deterministic fake
  PS4 decode hook and the real OpenH264 hook.
- **`PlaybackOptions::loopCount` default is 0** (play once), so the boot-logo
  preload (default options or the custom preload override) plays the 40.5417 s
  logo exactly once (`ends == 1`, final frame index 972) and then stops the
  service (`Idle`), releasing the frame/texture before the title screen.
- **Video marker after a completed boot logo.** `Ps4RuntimePorts::stepFrame`
  previously read only `video->currentMovie()`; after the synchronous boot logo
  finishes, `stopInternal` clears `currentMovie_`. Added
  `VideoService::lastMovie()` (set on successful preload, cleared on
  `setCatalog`) and used it as the marker fallback so the marker reports the
  real catalog movie dimensions/frame counts of the logo that actually played.
- **Agent-12 proposal naming difference.** Agent-12's P01-D note proposed
  `setExternalVideoService()` / `external_video_service`. Implemented the
  equivalent single-service semantics with plain config fields
  `RuntimeEngineConfig::shared_video_service` +
  `RuntimeEngineConfig::shared_video_preload` and a `RuntimeEngine::videoService()`
  accessor. `ps4_entry.cpp` binds them after `facade.start(ports, &runtime_error)`
  and before `engine.initialize()` / `engine.start()`. A dedicated test covers
  that exact post-construction wiring order.
- **`boot_error` on success is `"phase=title"`.** `boot_failure_detail()` uses
  `phase=<final_phase>` as its fallback text, so the empty-looking status field
  is intentionally non-empty. The first test run failed two assertions that
  expected `boot_error.empty()`; the assertions were corrected to
  `boot_error == "phase=title"` after inspecting `runtime_engine.cpp:74-92`.
  Re-run passed all 168 checks.
- **Host decode performance.** The full original logo test decodes/converts
  973 frames at 1920x1080 single-threaded in ~50 s wall time (`elapsed_ms=50722`,
  total test binary ~52.45 s). Default CI runs without the original payload
  skip that sub-test cleanly (it is gated on `DG_FIX05_LOGO_MP4`,
  `DG_VIDEO_ORIGINAL_DIR`, or the local `C:\dgps4-cache` path).
- **RGBA8 vs FFmpeg reference.** The OpenH264 hook outputs RGBA8 using
  BT.709-limited YUV->RGBA; frame-0 RGBA8 hash matches agent-8's hook RGBA8
  hash (`extra_decode_checks.rgba8_logo_en_frame0.hook_sha256`). The decoded
  YUV420p planes are the byte-identical reference (per agent-8 evidence); raw
  RGBA differs slightly from FFmpeg's conversion policy.

## Changes

Code commit `d4df7275` on `agent-13/help-fix05` (base `a520f1f1`):
14 files changed, +1236 / -28 lines. Per-file sha256/bytes are in
`reports/evidence/fix05/agent13/evidence.json`.

- `src/bootslice/boot_slice.h` / `.cpp`: added `BootLogoVideoBackend` interface;
  `ConvertedBootMediaPlayer` optional backend constructor argument with
  play/update/stop delegation (backend start failure fails `play()` with the
  backend message); `BootSliceOptions::logo_backend`; `run_boot_slice` passes
  the backend through. Without a backend, behavior is unchanged (metadata
  timer for headless slices).
- `src/ps4_app/boot_logo_video_backend.h` / `.cpp` (new):
  `VideoServiceBootLogoBackend` — URI basename -> catalog key, catalog/key
  refusal when missing, preload override or `service.preload(key, options)`,
  baseline `stats().ends` captured **before** `play(0.0)`, update loop maps
  Playing/Finished/Failed from `VideoService` state/player/stats, ends -> stop
  service + `Finished`; `stop()` stops an active playback.
- `src/ps4_app/runtime_engine.h` / `.cpp`: shared-service config fields,
  `videoService()`, owned-vs-shared service handling, boot-logo backend
  injection, single-tick ownership rule, teardown fix.
- `src/ps4_app/CMakeLists.txt`: added `boot_logo_video_backend.cpp`.
- `src/ps4_app/ps4_entry.cpp` (PS4-only): binds `ports.videoService()` and
  `ports.preloadMovie` to `engine.config()` after `facade.start(ports)`.
- `src/ps4_app/ps4_runtime_ports.h` / `.cpp` (PS4-only): shared playback API
  (`videoService`, `preloadMovie` via `Ps4VideoPresentation::preload` when
  present, `playMovie`, `playBootLogo`, `stopMovie`, `moviePlaying`), video
  marker fallback to `lastMovie()`.
- `src/runtime/video_service.h` / `.cpp`: `lastMovie()` accessor + member
  (set on successful preload, reset on `setCatalog`).
- `tests/ps4_app/CMakeLists.txt` + `tests/ps4_app/test_boot_logo_video.cpp`
  (new, 755 lines): test target with `-Wall -Wextra -Wpedantic -Werror` on
  non-MSVC and repo-root define.
- `reports/evidence/fix05/agent13/evidence.json` + `logs/*.log` (this commit):
  machine-readable evidence, per-file hashes, build flags, test logs and
  console-PENDING list.

## Verification

All commands were run on Windows RDP `C:\dgps4-a13` (MinGW g++ 14.2.0, CMake
3.31.6, Ninja 1.13.2). Host build directory:
`C:\dgps4-a13\work\fix05_a13\build`; source worktree:
`C:\dgps4-a13\work\fix05_a13\p95`.

Configure (OpenH264 2.6.0 host library
`libdg_openh264.a` sha256 `a3fe5980000321662d3c3baabe3454ca992315cf4fad069473d7c31115fa0c73`):

```text
cmake -S p95 -B build -G Ninja -DCMAKE_CXX_COMPILER=g++ -DCMAKE_BUILD_TYPE=Release \
  -DDG_BUILD_TESTS=ON -DDG_VIDEO_ENABLE_OPENH264=ON \
  -DDG_OPENH264_INCLUDE_DIR=C:/dgps4-a13/work/fix05_a13/openh264/openh264-2.6.0/codec/api/wels \
  -DDG_OPENH264_LIBRARY=C:/dgps4-a13/work/fix05_a13/openh264_host/libdg_openh264.a
```

The same flags are recorded in `evidence.json` under `build.configure_command`
and `build.cache_flags`.
(Cache also has default `DG_VIDEO_ENABLE_FFMPEG=ON`, but FFmpeg development
files are not installed on this host, so the hook compiled is the OpenH264 one;
observed backend name below confirms it.)

Build:

```text
ninja -C build dg_ps4_boot_logo_video_tests dg_ps4_runtime_engine_tests dg_ps4_app_tests \
  dg_runtime_tests dg_ps4_video_presentation_tests dg_boot_slice_tests \
  dg_ps4_runtime_real_flow_tests dg_ps4_entry_real_flow_tests dg_ps4_runtime_entry_flow_tests
```

Test results (exit code 0 for all; logs under
`reports/evidence/fix05/agent13/logs/`):

| Binary | Result | Elapsed |
|---|---|---|
| `dg_ps4_boot_logo_video_tests` | `PASS checks=168` | 52.45 s |
| `dg_ps4_runtime_engine_tests` | `PASS` | 0.80 s |
| `dg_ps4_app_tests` | `all checks passed` | 0.01 s |
| `dg_runtime_tests` | `ALL TESTS PASSED` (checks=6694, failures=0) | 0.31 s |
| `dg_ps4_video_presentation_tests` | `Summary: 683 checks, 0 failures` `[PASS]` | 0.03 s |
| `dg_boot_slice_tests` | `12 test(s) run, 0 failed` | 5.48 s |
| `dg_ps4_runtime_real_flow_tests` | `all checks passed` (`round_hash=be9a6e1aeb039f74`) | 0.87 s |
| `dg_ps4_entry_real_flow_tests` | `PASS` | 0.58 s |
| `dg_ps4_runtime_entry_flow_tests` | `PASS` | 0.56 s |

New test coverage in `dg_ps4_boot_logo_video_tests`:

1. `ConvertedBootMediaPlayer` delegates `play`/`update`/`stop` to a recording
   `BootLogoVideoBackend` (variant `EN`, URI, fallback duration, elapsed,
   `Finished`, `stop`), propagates backend start failure text, and rejects an
   unknown logo URI before calling the backend.
2. `VideoServiceBootLogoBackend` over a real `VideoService` (`Ps4Decode`
   backend + deterministic fake PS4 decode hook + synthetic `.dgfv` payload,
   8x8@10fps for 10 frames): refuses missing manifest, unknown catalog key and
   failing preload override; succeeds with `preloads=1`, `playCalls=1`,
   `loopCount=0`, frame 0 uploaded at start; update loop reaches `Finished` at
   elapsed/duration 1.0, `ends=1`, `framesPresented=10`, `uploadFailures=0`,
   service `Idle`, uploader closed; second start and `stop()` work.
3. `RuntimeEngine` single shared service: injected service is returned by
   `videoService()`, `video_manifest_loaded=true`, `video_movie_count=1`,
   `start()` reaches Title (`boot_slice_ok`, `boot_reached_title`,
   `boot_phase=="title"`, `boot_error=="phase=title"`, `boot_ticks>=60`,
   `boot_logo_uri=="Movie/Logo/T_PRERENDER_OP_EN.mp4"`), preload called once
   through `shared_video_preload`, service `preloads=1`, `playCalls=1`,
   `framesPresented=10`, `ends=1`, `Idle`. Post-boot `engine.tick()` twice
   leaves `service.stats().updates` unchanged (no double-tick). `shutdown()`
   leaves the shared service alive with its catalog. Also covers no-catalog
   timer fallback (allowed with `allow_missing_assets`) and the exact
   `ps4_entry` post-construction wiring order (`engine.config().shared_video_service`
   set after engine construction, before `initialize()`/`start()`).
4. Real original logo decode (env-gated; auto-detects
   `C:/dgps4-cache/analysis/video/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/Logo/T_PRERENDER_OP_EN.mp4`,
   copied at test time to temp `app0/movies/movie_68.mp4`, removed with temp
   dir): `VideoService::loadManifest` with
   `analysis/video/prepared_movies_manifest.json` (sha256
   `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`,
   85 videos checked, `report.ok=true`), `RuntimeEngine` boot through the shared
   service. Observed output line:

```text
real-logo: backend=ps4-openh264-software-decode video=1920x1080 fps=24 frames=973 duration=40.5417 boot_ticks=2482 presented=973 uploads=973 ends=1 elapsed_ms=50722 frame0_rgba_sha256=32731f4b47885d3b4f95968d17193edda666ec8567b95fa53b07fed603ceb2df last_rgba_sha256=d7489c5f92e95426f405806b89a221d798c8dd31992b20de26caf7a97789fc99
```

Asserted additionally: `preload_calls=1`, `backendName=="ps4-openh264-software-decode"`,
`info 1920x1080@24fps frameCount=973`, duration `40.541667` ±1e-5,
`uploadFailures=0`, `ends=1`, `framesPresented==mem.uploadCount==973`,
`mem.lastFrameIndex==972`, `mem.closedCount>=1`, service `Idle`, final state
`Title`, `boot_ticks>2400`, post-boot engine tick does not advance the shared
service, `shutdown()` leaves the shared service with its catalog.

PS4-only code status:

- `src/ps4_app/ps4_entry.cpp`, `src/ps4_app/ps4_runtime_ports.cpp` are not
  compiled by the host build (explicit `#error` / `#if DG_TARGET_PS4` guard).
  Their edits were reviewed by inspection against
  `VideoService` (`preload(std::string_view, std::string*)`,
  `preload(key, options, error)`, `play(double)`, `stop()`, `isPlaying()`,
  `lastError()`, `lastMovie()`, `currentMovie()`), `Ps4VideoPresentation::preload`
  and `RuntimeEngine::config()` signatures, and headers/lambda captures match.
  A real Orbis compile/typecheck has **not** been run here (no PS4 toolchain in
  this host flow) — console-PENDING.
- PS4 runtime behavior of the boot logo path is console-PENDING: the presenter
  uploader/GNM texture update is invoked from the synchronous boot slice
  (`RuntimeEngine::start -> run_boot_to_title -> VideoServiceBootLogoBackend::update ->
  VideoService::update -> Ps4VideoPresenter::upload`) before the first pumped
  frame, and the service is configured with `AudioSyncMode::Ps4AudioOutClock`.
  If audio grains do not advance the PS4 clock during the boot slice, the
  player's `audioStallTimeoutSeconds` (PlaybackOptions default 0.5 s) falls back
  to its internal wall clock so playback still terminates; audio-synced boot
  playback and `submitGrain` clock wiring belong to agent-10's slice and need
  on-console verification.

## Handoff / Next steps

- Owner agent-44: integrate `d4df7275` (on top of p95 base `a520f1f1`) into the
  p95 candidate. All host tests pass on that base; no files outside this
  slice's scope were modified (`analysis/video/extracted_manifest.json` dirty
  state in the worktree was pre-existing and intentionally left uncommitted).
- PS4 build owner (agent-53 / p95): include the three PS4-only files in the
  next Orbis build to catch any SDK-specific compile issue; they are not
  host-compiled.
- Console validation: test boot with `T_PRERENDER_OP_EN/JP/SC` payloads under
  `/app0/movies/` on PS4 hardware, confirm the logo decodes/uploads/presents
  through the GNM presenter during boot, reaches Title without a crash, and
  releases the texture before Title; confirm `Ps4AudioOutClock` vs stall
  fallback behavior during the boot slice once agent-10's audio runtime clock
  wiring is in.
- Agent-10 (audio slice): the single shared service is now reachable on PS4 via
  `Ps4RuntimePorts::videoService()`, so `submitGrain`/audio consumption can hook
  the same `ps4AudioClock()` used by boot/movie playback.
- Optional follow-up: add a `ps4_runtime_ports` mock/SDK-stub compile check in a
  PS4-CI-only job; keep the default host test's real-logo sub-test gated as it
  is (skips when original media is absent).
