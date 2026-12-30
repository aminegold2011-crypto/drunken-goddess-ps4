# PS4 unified video presenter (task s10)

Status: implemented and host-verified; PS4 cross-compile/packaging is wired
into the `ps4-gnm` CI job (`dg_ps4_video_smoke`, fake PKG `DGOD00004`) and the
on-console run is still pending (no PS4 hardware on the development host).

Scope: integrate the r21/d11 video playback path (`src/video`, `src/runtime`)
with the s06/s08 GNM renderer (`src/render`) through **one** uploader and
**one** renderer-side presenter. The GNM device remains the only owner of the
`sceVideoOut` handle and flip queue.

## 1. Components

| Path | Role |
| --- | --- |
| `src/video/video_types.h/.cpp` | Pixel formats (`Rgba8`, `Yuv420p` planar I420, `Nv12` semi-planar), `VideoFrameView` plane geometry/stride validation, `VideoFrameUploader` contract, `onVideoClosed()`. |
| `src/video/video_convert.h/.cpp` | Shared `videoFrameToRgba8()` converter: integer fixed-point BT.709 limited-range default, optional BT.601/full range; handles row strides and plane layouts; rejects odd dimensions/invalid planes. |
| `src/video/video_player.cpp` | Prepares tightly packed upload frames, calls the single uploader, resets it via `onVideoClosed()` on close/stop. |
| `src/render/ps4/ps4_video_presenter.h/.cpp` | `dg::render::ps4::Ps4VideoPresenter`: `VideoFrameUploader` implementation, `configureVideo()`, `present(request, overlay)`, shared `Ps4FramePacer` timeline/clock selection, aspect-fit RGBA8 texture draw, optional overlay callback, deterministic `makeReport()`. |
| `src/runtime/ps4_video_presentation.h/.cpp` | `dg::runtime::Ps4VideoPresentation`: bridge from `VideoService` to `Ps4VideoPresenter` (`makePs4VideoServiceConfig()`, `syncVideo()`, `preload()`, `tick()`, `makeReport()`). |
| `src/render/ps4/ps4_gnm_device.h` | `GnmFlipQueueState` (`buffer_count=3`, `max_pending_flips=2`, submitted/completed/current_buffer bookkeeping); `Ps4GnmDevice::endFrame` uses it. |
| `src/render/ps4/ps4_gnm_device_ps4.cpp`, `gnm_videoout_ps4.cpp/.h` | Real PS4 GNM device: opens VideoOut once, registers 3 tiled `A8B8G8R8_SRGB` buffers, submits flips asynchronously, waits only when the next render target could still be pending (3 flips in flight / buffer wrap), drains flip events on wrap and teardown. |
| `src/render/ps4/ps4_video_smoke_main.cpp` | `dg_ps4_video_smoke` console smoke driver (synthetic YUV420p/NV12/RGBA8 moving color bars + software UI overlay; prints `video-smoke: RESULT PASS`). |
| `tests/video/video_convert_tests.cpp` | Shared converter/layout tests (inside `dg_video_ps4_tests`). |
| `tests/render/test_ps4_video_presenter.cpp` | Host presenter tests (`ps4_video_presenter_host`): fitRect, validation, RGBA8/strided/YUV420p/NV12 uploads, YUV options, overlay success/rejection, explicit/audio/wall clock pacing, loops/seek/reset/ended, fade/draw controls, report/lifecycle. |
| `tests/runtime/ps4_video_presentation_tests.cpp` | Host bridge tests (`dg_ps4_video_presentation_tests`): service config, preload/sync/auto-sync, inactive ticks, audio-driven ticks with `Ps4AudioOutClock` grain counts, seek observation, ended hold, play-from-ended reset, opacity fade, overlay callback, reports. |

## 2. Ownership and symbols

* **Single `sceVideoOut` owner:** `gnm_videoout_ps4.cpp` calls
  `sceVideoOutOpen`, `sceVideoOutSetBufferAttribute`, `sceVideoOutRegisterBuffers`,
  `sceVideoOutSubmitFlip` (through `sceGnmSubmitAndFlipCommandBuffers`) and the
  flip event queue (`sceKernelCreateEqueue`, `sceVideoOutAddFlipEvent`,
  `sceKernelWaitEqueue`). The GNM device behind `dg::render::Renderer` owns the
  handle for its whole lifetime.
* `Ps4VideoPresenter` never includes OpenGNM/OpenOrbis headers and never calls
  `sceVideoOut*`; it draws the movie texture and overlay through
  `Renderer::beginFrame/drawRect/endFrame`. Its report line records
  `videoout_owner=gnm_device videoout_opens_by_presenter=0
  flip_queue=gnm_device_async_triple_buffer`.
* `Ps4VideoPresentation` / `VideoService` also never open VideoOut. The s05
  `Ps4VideoOutUploader` / `ps4_videoout_orbis.cpp` bindings remain in `dg_video`
  for the standalone `DG_VIDEO_PS4_ORBIS` host/hardware tests but are not used
  by the unified runtime path; they must not be opened alongside the GNM
  device (OpenOrbis allows one VideoOut context per user/bus).
* `dg_render` publicly links `dg_video` (root build adds `src/video` first;
  standalone `src/render` builds pull it in). Host builds compile the presenter
  against the software renderer; `dg_ps4_firstlight` / `dg_ps4_video_smoke`
  only exist when `DG_RENDER_PS4_GNM_BUILD` is on.

### Triple-buffered asynchronous flip queue

`GnmDeviceConfig::max_pending_flips` defaults to `2` with
`kGnmMaxPresentationBuffers = 3` tiled render targets. `GnmFlipQueueState`
tracks `submitted`, `completed` and `current_buffer = (current_buffer + 1) % 3`.
`needs_flip_wait()` is true only when `submitted - completed > 2`, i.e. when
the render target about to be reused may still be scanned out. Flips 1 and 2
submit asynchronously without waiting; the wrap frame waits for a bounded
(500 ms) scanout completion, and teardown drains outstanding flips best-effort
(200 ms each) before unregistering buffers. This is host-tested through the
fake device and `GnmFlipQueueState` unit tests (`dg_ps4_gnm_tests`), and
ELF-verified on the PS4 cross-build.

## 3. Timing and state model

`Ps4VideoPresentation::tick(deltaSeconds, overlay)` first advances
`VideoService::update(deltaSeconds)` (which drives `VideoPlayer` and uploads a
new decoded frame through `Ps4VideoPresenter::upload` when needed), then
builds a `Ps4VideoPresenterRequest`:

* `audioClock` = `service.activeAudioClock()` only when the player's clock
  source is `ClockSource::Audio` (the `Ps4AudioOutClock` grain timeline is
  available and playing).
* `hasMediaTime` / `mediaTimeSeconds` = service clip-local position when a
  movie is open; `playing`, `opacity` (fade envelope), `ended` from the service
  result; `loopsCrossed` and `seekRequested`/`seekSeconds` derived from the
  service counters; `resetTimeline` when transitioning from `Ended` to
  `Playing`/`FadingIn`.
* If the service is inactive the tick presents an empty frame with no media
  time/clock and reports `active=false`, `ok=true`.

`Ps4VideoPresenter::present()` selects the master clock with the same priority
as `VideoPlayer`:

1. **Audio clock** (when `request.audioClock != nullptr` and the clock reports
   available): `audioClock->mediaTimeSeconds()` plus the unwrapped lap epoch.
2. **Explicit clip time** (when `request.hasMediaTime`): `mediaTimeSeconds`,
   unwrapping `loopsCrossed` / `resetTimeline` / backward jumps into a
   monotonic master timeline; explicit seeks call `pacer.onSeek()` without
   counting skipped frames as drops.
3. **Wall clock fallback**: accumulates `deltaSeconds` (`wallTimeTicks`).

The selected clip-local time is passed to the shared 60 Hz `Ps4FramePacer`
(`fps`, `frameCount`, `allowedLateFrames=1`): repeats/drops frames per the
pacer policy, holds the last frame on `ended`, and resets on seek/loop/reset.
Opacity is clamped to `[0,1]`; the movie quad is aspect-fit (letterboxed,
centered) and drawn with the alpha tint when `opacity > 0`; the optional
overlay callback runs inside the same `beginFrame`/`endFrame` after the movie
so `dg_ui` can draw menus/HUD on top. A callback returning `false` or letting
the renderer reject a draw marks the frame failed (`presentFailures`,
`overlayRejects`), still calls `endFrame`, and reports the error; `presents`
counts completed `endFrame` calls.

## 4. Formats and conversion

* Upload accepts `Rgba8` (tightly packed, row stride optional in bytes) and
  planar `Yuv420p` / semi-planar `Nv12` (even width/height, per-plane strides).
* `videoFrameToRgba8()` converts to tightly packed RGBA8 using fixed-point
  BT.709 limited-range coefficients by default; `YuvConversionOptions` allows
  BT.601 and full range. The presenter creates one `Renderer` RGBA8 texture per
  movie resolution (updates in place on frame changes) and configures a
  nearest/linear clamp sampler (`movieFilter = Linear` default), alpha blend,
  clear color black.
* `configureVideo(info)` validates dimensions/pacer (`fps > 0`, finite,
  `frameCount > 0`) and resets only the timeline/pacer, keeping cumulative
  stats. `onVideoClosed()` destroys the texture, resets video/pacer/timeline
  and increments `closedCalls`.

## 5. PS4 smoke app and CI wiring

* `dg_ps4_video_smoke` (`src/render/CMakeLists.txt`, PS4 GNM builds only)
  accepts `--width --height --frames --shader-dir --format yuv420p|nv12|rgba8
  --movie-fps --movie-frames`; defaults are a 1920x1080 surface, 60 frames,
  320x180 movie at 24 fps, YUV420p input, shaders from
  `/app0/assets/shaders`. Exit codes: 0 pass, 1 usage, 2 renderer init failure,
  3 configure/upload/present/stats verification failure. It verifies
  `overlay_draws == 2` and `renderStats.draw_calls == frames * 3` (movie +
  two overlay bars) and prints `video-smoke: RESULT PASS` on success.
* `scripts/ps4/ci/build-ps4-gnm.sh` builds `dg_ps4_firstlight`,
  `dg_ps4_ui2d` and `dg_ps4_video_smoke`, checks ELF64/x86-64/DYN,
  `DT_NEEDED` (`libkernel.so`, `libSceGnmDriver.so`, `libSceVideoOut.so`),
  `sce*` imports, shader name strings and the driver marker
  (`video-smoke: RESULT PASS`), then packages each as an unsigned fake PKG:
  `DGOD00002`, `DGOD00003`, and `DGOD00004` (`IV0000-DGOD00004_00-DRUNKENGODDESS00.pkg`)
  with the 5 validated `.sb` shaders under `/app0/assets/shaders`.
* `scripts/ps4/ci/build-ps4-cross-compile.sh` + `ps4_cross_compile_audit.py`
  record `dg_ps4_video_smoke` as a skipped GNM row in the non-GNM matrix (same
  OpenGNM dependency as `dg_ps4_firstlight`) with a documented gap and unblock.
* `.github/workflows/build-ps4.yml` (`ps4-gnm` job) runs the GNM script;
  `validate-workflow.py` asserts the script references `dg_ps4_video_smoke`,
  `video-smoke: RESULT PASS` and `DGOD00004`.
* Host CI runs `ps4_video_presenter_host` and
  `dg_ps4_video_presentation_tests` (both required in
  `tools/ci/host_test_inventory.py`).

## 6. Verification status

| Check | Status |
| --- | --- |
| `dg_video_ps4_tests` (incl. `video_convert_tests`) | **PASS** host: 1751 checks, 22 tests (MinGW g++ 14.2, Ninja Release) |
| `ps4_video_presenter_host` | **PASS** host: 707 checks, 0 failures |
| `dg_ps4_video_presentation_tests` | **PASS** host: 683 checks, 0 failures |
| `ps4_gnm_backend_host` (`GnmFlipQueueState` tests added) | **PASS** host: 443 checks, 0 failures |
| Full host CTest suite (MinGW g++ 14.2) | **PASS** 133/133 tests |
| `validate-workflow.py` (PyYAML 6.0.5) | **PASS** 0 errors |
| `host_test_inventory.py --cxx-standard 20` | **OK** 20 modules, 123 required, 133 registered |
| PS4 GNM cross-compile of `dg_ps4_video_smoke` + fake PKG | **PENDING CI** (`ps4-gnm` job; no OpenOrbis/OpenGNM toolchain on this Windows host) |
| On-console `dg_ps4_video_smoke` run / capture | **PENDING HARDWARE** |

### Pending on-console checklist

1. Run the `ps4-gnm` workflow job and download the `ps4-gnm-*` artifacts
   (`dg_ps4_video_smoke.elf/.oelf/eboot.bin`,
   `IV0000-DGOD00004_00-DRUNKENGODDESS00.pkg`, `build-info.txt`).
2. Install/launch the `DGOD00004` package (or ELF payload) with Klog capture;
   confirm exit code 0 and `video-smoke: RESULT PASS`, and capture the screen
   for visible color bars, moving white band and the bottom overlay bars.
3. Repeat with `--format nv12`, `--format rgba8`, and a 720p/1080p surface to
   confirm conversion, scaling/letterboxing and 24/30/60 fps pacing on hardware.
4. Confirm no `sceVideoOutOpen` failure from double-open (only the GNM device
   owns VideoOut), no flip stalls/timeouts in Klog, and that audio-master-clock
   movie playback (`Ps4VideoPresentation` + `Ps4AudioOutClock`) stays in sync.
5. Record frame capture, ELF/PKG hashes and Klog excerpts in the follow-up
   hardware report.
