# PS4 video playback backend (task s05)

Status: implemented in `src/video`, host-verified with MSVC and MinGW, OpenOrbis
bindings syntax/compile-checked against pinned public headers with a host shim.
Real PS4 compilation and on-device verification remain pending (section 7).

Scope: Implements the path selected by
[`docs/ps4/video_playback.md`](video_playback.md) (task c09) on top of the
abstraction from [`docs/architecture/video.md`](../architecture/video.md)
(task d11). No iOS-port artifact was consulted.

> **Task s10 update:** the runtime presentation path is now the unified
> `Ps4VideoPresenter` in `src/render/ps4/` driving the GNM renderer (the GNM
> device owns the single `sceVideoOut` handle and a 3-target asynchronous flip
> queue), bridged from `VideoService` by
> `src/runtime/ps4_video_presentation.*`; `dg_video` adds RGBA8/YUV420p/NV12
> conversion (`video_convert.*`). The s05 `Ps4VideoOutUploader` /
> `ps4_videoout_orbis.cpp` linear scanout bindings documented below remain for
> standalone tests but are not used by the runtime path. See
> [`video_presenter.md`](video_presenter.md).

## 1. Path summary

| Path | Status | Evidence |
| --- | --- | --- |
| Host-prepared 720p H.264/AAC + FFmpeg software decode | **Primary, implemented** (`DG_VIDEO_ENABLE_FFMPEG=ON`) | c09 §4.1, §5.2; `ps4_ffmpeg_hook.{h,cpp}` |
| `sceVideoOut` linear triple-buffered scanout uploader | **Primary, implemented** (`DG_VIDEO_PS4_ORBIS=ON`) | c09 §5.3; `ps4_videoout.{h,cpp}`, `ps4_videoout_orbis.{h,cpp}` |
| `sceAudioOut` master audio clock | **Implemented as device-agnostic clock core** | c09 §5.4; `ps4_audio_clock.{h,cpp}` |
| 60 Hz presentation pacer + timestamp math | **Implemented, host-tested** | c09 §5.4; `ps4_frame_pacer.*`, `ps4_timing.*` |
| `sceVideodec2` hardware H.264 decode | **Rejected for v1 / unavailable tier** | c09 §4.2; OpenOrbis `Videodec2.h` only empty void stubs; requires privileged GoldHEN module load + private ABI; policy always falls back to software |
| `sceAvPlayer` | **Rejected** | c09 §4.3; OpenOrbis `AvPlayer.h` only empty void stubs; public on-device evidence reports 0 decoded frames (entitlement wall) |

The runtime never calls proprietary PS4 APIs from playback logic. All queue,
timeout, pacing, timestamp and failure handling lives in host-compiled
translation units with abstract device/clock/allocator interfaces; the OpenOrbis
calls are isolated in `ps4_videoout_orbis.cpp` (compiled only when
`DG_VIDEO_PS4_ORBIS=ON`).

## 2. OpenOrbis API and ABI evidence

Pinned source: `https://github.com/OpenOrbis/OpenOrbis-PS4-Toolchain`, commit
`0a1aaf9dd4a92695538bdeb09fb056d06dd11725` (public headers and sample fetched
from `raw.githubusercontent.com/OpenOrbis/OpenOrbis-PS4-Toolchain/<commit>/...`
on 2026-12-29).

| File | SHA-256 |
| --- | --- |
| `include/orbis/VideoOut.h` | `910142e308e7ad9a6e1bc952e5ba1f24e8b7348f86180f62f4fa27c1e0ff016f` |
| `include/orbis/_types/video.h` | `db650729043436b6c7d551696f7e708bd954c2954ab4c80fe9633fcc4556fb9e` |
| `include/orbis/libkernel.h` | `d15c49347fabdc332e1ba180c2361e7cfe22733be2d06236262210d435ed98ea` |
| `include/orbis/AudioOut.h` | `a1832e3033f032b0630c2d5b6e5a897150a0ec4f27c5e7ee299ad66a69211348` |
| `include/orbis/AvPlayer.h` | `a2459b6faff0b2347cae228b21f632118e6b9e03cf484a26a54fec4005f58ae0` |
| `include/orbis/Videodec2.h` | `d627b78353ddb07acc5736c18058aae5eb45e550ffea96946f296c8d5ce207a6` |
| `samples/_common/graphics.cpp` | `9c84ca9e9ef2c5ad8f7ae20b91031db6f83b0d6fe5dac4f4693869df76756ef7` |

### 2.1 VideoOut declarations and constants

`include/orbis/VideoOut.h`:

```c
int32_t sceVideoOutOpen(OrbisUserServiceUserId, int32_t, int32_t, const void *);
int32_t sceVideoOutClose(int32_t);
int32_t sceVideoOutRegisterBuffers(int32_t, int32_t, void * const *, int32_t, const OrbisVideoOutBufferAttribute *);
int32_t sceVideoOutUnregisterBuffers(int32_t, int);
int32_t sceVideoOutSubmitFlip(int32_t, int32_t, uint32_t, int64_t);
void    sceVideoOutSetBufferAttribute(void *, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t);
int32_t sceVideoOutSetFlipRate(int32_t handle, int32_t fliprate);
int32_t sceVideoOutGetFlipStatus(int32_t, OrbisVideoOutFlipStatus *);
int32_t sceVideoOutIsFlipPending(int32_t);
```

`include/orbis/_types/video.h` constants used by the backend
(`src/video/ps4_videoout.h`):

- `ORBIS_VIDEO_USER_MAIN = 0xFF`, `ORBIS_VIDEO_OUT_BUS_MAIN = 0`
- `ORBIS_VIDEO_OUT_FLIP_VSYNC = 1`, `ORBIS_VIDEO_OUT_FLIP_HSYNC = 2`
- `ORBIS_VIDEO_OUT_FLIP_60HZ = 0` (60 Hz default; the sample calls
  `sceVideoOutSetFlipRate(this->video, 0)`)
- `ORBIS_VIDEO_OUT_TILING_MODE_LINEAR = 1`, 16:9 aspect = 0
- `ORBIS_VIDEO_OUT_PIXEL_FORMAT_A8B8G8R8_SRGB = 0x80002200`
- The OpenOrbis graphics sample uses raw 32-bit words
  `0x80000000 + (color.r << 16) + (color.g << 8) + color.b`
  (`samples/_common/graphics.cpp`, `DrawPixel`), and passes `0x80000000`,
  tiling `1`, aspect `0`, `width`, `height`, `width` to
  `sceVideoOutSetBufferAttribute` (pixel pitch is in pixels, not bytes).
  The backend defaults to this `0x80000000` format and treats
  `pixelPitch` as pixels; `pixelPitch * 4` is the byte stride.

Struct mirrors in `src/video/ps4_videoout.h` are verified by
`static_assert` in `ps4_videoout_orbis.cpp` against the OpenOrbis headers:

- `OrbisVideoOutBufferAttribute` — 40 bytes: `format`(0), `tmode`(4),
  `aspect`(8), `width`(12), `height`(16), `pixelPitch`(20),
  `reserved[2]`(24). Mirrored as `Ps4VideoOutBufferAttribute`.
- `OrbisVideoOutFlipStatus` — 64 bytes: `num`(0), `ptime`(8), `stime`(16),
  `flipArg`(24), `reserved[2]`(32), `numGpuFlipPending`(48),
  `numFlipPending`(52), `currentBuffer`(56), `reserved1`(60). Mirrored as
  `Ps4FlipStatus`.

### 2.2 GNM, direct memory, and sample sequence

- `include/orbis/GnmDriver.h` declares `sceGnmSubmitDone`; the presenter calls
  it immediately after every `sceVideoOutSubmitFlip` (the sample's
  `Scene2D::Flip` does the same).
- `samples/_common/graphics.cpp` (`Scene2D::Init`, `allocateVideoMem`,
  `FrameWait`): opens VideoOut with
  `sceVideoOutOpen(ORBIS_VIDEO_USER_MAIN, ORBIS_VIDEO_OUT_BUS_MAIN, 0, 0)`,
  registers 3 linear frame buffers with `sceVideoOutRegisterBuffers`,
  submits flips with `sceVideoOutSubmitFlip(video, buffer, ORBIS_VIDEO_OUT_FLIP_VSYNC, frameID)`
  and polls `sceVideoOutGetFlipStatus`.
- `include/orbis/libkernel.h`: `sceKernelAllocateDirectMemory(off_t, off_t, size_t, size_t, int32_t, off_t*)`
  (line 49), `sceKernelGetDirectMemorySize()` (167),
  `sceKernelGetProcessTime()` (209), `sceKernelMapDirectMemory(void**, size_t, int32_t, int32_t, off_t, size_t)`
  (305), `sceKernelReleaseDirectMemory(off_t, size_t)` (371),
  `sceKernelUsleep(uint32_t)` (437).
- The sample's `allocateVideoMem(size, 0x200000)` calls
  `sceKernelAllocateDirectMemory(0, sceKernelGetDirectMemorySize(), size, 0x200000, 3, &off)`
  and `sceKernelMapDirectMemory(&ptr, size, 0x33, 0, off, 0x200000)`, releasing
  with `sceKernelReleaseDirectMemory(off, size)`. `Ps4OrbisDirectMemoryAllocator`
  reproduces this (2 MiB alignment, memory type 3, protection `0x33`) and
  subdivides one mapping into evenly spaced frame buffers.

### 2.3 AudioOut and rejected APIs

- `include/orbis/AudioOut.h` declares real prototypes including
  `sceAudioOutOpen`, `sceAudioOutOutput`, `sceAudioOutClose` and
  `sceAudioOutGetLastOutputTime`. The s05 clock core models the device
  timeline from submitted grain counts and returns repayment hints on underrun;
  wiring it to the actual `sceAudioOut` output thread belongs to the s02 audio
  integration (`Ps4AudioOutClock` implements the d11 `AudioClock` interface).
- `include/orbis/AvPlayer.h` and `include/orbis/Videodec2.h` contain only
  parameterless `void` stub declarations; no ABI can be built against them.
  c09 §4.2/§4.3 documents the additional private-ABI/entitlement blockers.

## 3. Modules

| File | Responsibility |
| --- | --- |
| `ps4_decode_hook.{h,cpp}` | `Ps4VideoDecodeHook` contract, default decoder resolution, `queryPs4VideoBackendAvailability()`, selection overload, `Ps4VideoDecodeSource` adapter |
| `ps4_video_decoder_selection.{h,cpp}` | c09 policy: Auto/Hardware/Software/AvPlayer resolution and fallback rules |
| `ps4_ffmpeg_hook.{h,cpp}` | Optional libavformat/libavcodec/libswscale software decoder producing tightly packed RGBA8; frame-index seek/cache, PTS validation, error propagation; compiled only with `DG_VIDEO_ENABLE_FFMPEG=ON` |
| `ps4_timing.{h,cpp}` | Rational fps, frame/time and stream PTS conversions, `FramePtsSchedule` monotonicity check |
| `ps4_frame_pacer.{h,cpp}` | 60 Hz presentation pacer: repeat/drop policy, seek, pause, end-of-stream hold, stats |
| `ps4_audio_clock.{h,cpp}` | `Ps4AudioOutClock` master clock: anchor/seek/pause, underrun silence debt capped at 500 ms with gradual 16/256-frame repayment, A/V offset |
| `ps4_videoout.{h,cpp}` | Device-agnostic VideoOut state machine: buffer layout, RGBA8→word conversion, triple-buffer acquire, bounded pending queue (≤ 2), 3 s flip stall timeout, 1 s buffer wait timeout, hold-last-frame re-flip, fail-closed teardown; `Ps4VideoOutUploader` (VideoFrameUploader) |
| `ps4_videoout_orbis.{h,cpp}` | Thin OpenOrbis bindings (`Ps4OrbisVideoClock`, `Ps4OrbisDirectMemoryAllocator`, `Ps4OrbisVideoOutDevice`); compiled only with `DG_VIDEO_PS4_ORBIS=ON` |

### 3.1 Decode-hook behavior

- `createPs4VideoDecodeHook()` resolves through
  `selectPs4DecodeBackend(Ps4DecodeBackend::Auto, availability, true)` on both
  host and PS4 builds: it returns the real FFmpeg software decode hook when
  compiled in, otherwise `nullptr` (no object that cannot decode any frame).
  Callers inspect `queryPs4VideoBackendAvailability()` or the factory error
  when no decoder is compiled. Hardware decode is not advertised, so `Auto`
  never selects it.
- `createPs4VideoDecodeHook(requested, allowSoftwareFallback)` returns the
  selected FFmpeg hook when available. When no backend resolves it returns a
  non-null error-reporting hook (`ps4-decode-hook-unresolved`) whose `open()`
  fails with the selection reason (e.g. sceAvPlayer rejection, hardware
  without fallback, or no compiled decoder).
- `queryPs4VideoBackendAvailability()` reports `softwareFfmpeg` iff the FFmpeg
  hook was compiled in (`DG_VIDEO_ENABLE_FFMPEG=ON` and FFmpeg development
  files found at configure time); its false detail says the hook was not
  compiled in this build. `hardwareVideodec2 = false` and `avPlayer = false`
  with the c09 reasons.
- `selectPs4DecodeBackend()` implements: Auto prefers hardware if ever
  advertised else software; explicit `HardwareVideodec2` falls back to software
  only when `allowSoftwareFallback` is true; explicit `SoftwareFfmpeg` never
  upgrades; explicit `AvPlayer` succeeds only if availability advertises it
  (never in default builds).

### 3.2 VideoOut presenter behavior

- Layout validation rejects zero dimensions, buffer counts outside `1..8`,
  non-width pitches, and 32/64-bit overflow; `pixelPitch == 0` means `width`,
  byte stride `pixelPitch * 4` must fit `uint32_t`.
- `open()` calls `sceVideoOutOpen` → `SetFlipRate` → `SetBufferAttribute` →
  `RegisterBuffers` and unregisters/closes on any failure.
- `presentRgba()` validates frame geometry (validation errors leave the surface
  open), converts RGBA8 to `0x80000000 | (r<<16) | (g<<8) | b` words into a
  free slot, submits a VSYNC flip followed by `sceGnmSubmitDone`, and polls
  `GetFlipStatus` with a bounded pending queue.
- Device errors, flip stalls (> 3 s without `num` progress), and buffer wait
  timeouts fail closed: the surface releases VideoOut resources, records the
  error and refuses further work. `close()` is idempotent.
- `holdLastFrame()` waits for the last slot and re-flips it without rewriting;
  `Ps4VideoOutUploader` lazily opens/reopens on resolution change, clears
  buffers to black on open, and releases everything on `onVideoClosed()` or
  fail-closed.

## 4. Build integration

`src/video/CMakeLists.txt` and `tests/video/CMakeLists.txt` accept:

| Option | Default | Requirement |
| --- | --- | --- |
| `DG_VIDEO_ENABLE_FFMPEG` | `ON` | `DG_FFMPEG_INCLUDE_DIR` (contains `libavcodec/avcodec.h`), `DG_FFMPEG_LIBRARY_DIR` (finds `avformat`, `avcodec`, `swscale`, `avutil`), optional `DG_FFMPEG_EXTRA_LINK_LIBRARIES` for static dependency flags. When FFmpeg files are not found the hook is skipped with a configure status message so dependency-free host builds still work; passing explicit `DG_FFMPEG_INCLUDE_DIR`/`DG_FFMPEG_LIBRARY_DIR` with missing files fails configure loudly. |
| `DG_VIDEO_PS4_ORBIS` | `OFF` (auto-`ON` for PS4 targets with OpenOrbis headers) | `DG_OPENORBIS_INCLUDE_DIR` (contains `orbis/VideoOut.h`) or `OPENORBIS_INCLUDE_DIR` |

`dg_video_tests` and `dg_video_ps4_tests` pass with FFmpeg enabled or absent;
configure fails loudly if an explicitly requested backend's headers/libraries
are missing.

## 5. Host test coverage

`tests/video/ps4_test_main.cpp` runs 20 named groups in `dg_video_ps4_tests`:
`ps4_timing`, `ps4_frame_pacer_30fps`, `ps4_frame_pacer_24fps_cadence`,
`ps4_frame_pacer_drops_and_late`, `ps4_frame_pacer_seek_pause_config`,
`ps4_audio_clock_config_basics`, `ps4_audio_clock_underrun_repayment`,
`ps4_videoout_layout_packing`, `ps4_videoout_basic_and_hold`,
`ps4_videoout_validation`, `ps4_videoout_open_validation_cleanup`,
`ps4_videoout_fail_closed`, `ps4_videoout_queue_bound_polling`,
`ps4_decoder_selection_policy`, `ps4_decode_hook_selection_fallback`,
`ps4_ffmpeg_hook_config_contract`, `ps4_heap_allocator`,
`ps4_videoout_openorbis_abi_mirror`, `ps4_videoout_uploader_lifecycle`,
`ps4_videoout_uploader_fail_closed_options`.

Optional real-media check: setting `DG_VIDEO_FFMPEG_TEST_MEDIA=<path to a
small H.264/AVI file>` on an FFmpeg-enabled build makes
`ps4_ffmpeg_hook_config_contract` open, decode frame 0 twice (deterministic),
decode frame 1, decode the last frame, and reject out-of-range indices. The
path is never committed; the test skips silently when unset.

## 6. Verification snapshot

Host-verified on 2026-12-29 (see `reports/tasks/s05.md` for full commands and
hashes):

- MSVC VS 2022 Release via `scripts/build_video_host.ps1 -BuildDir build/video-host-s05`: `dg_video_tests` PASS 1118 checks, `dg_video_ps4_tests` PASS 1608 checks, CTest 2/2.
- MinGW g++ 17 Ninja build with `-DDG_VIDEO_ENABLE_FFMPEG=ON` against
  static Rtools FFmpeg libraries: `dg_video_tests` PASS 1118 checks,
  `dg_video_ps4_tests` PASS 1637 checks (1656 with
  `DG_VIDEO_FFMPEG_TEST_MEDIA` pointing at a generated 4-frame MJPEG AVI,
  8228 bytes, SHA-256 `8c2237395ab423b534e574c08d08c599a47b9845d80b3f7e37ec0c75d46c4141`).
- `ps4_videoout_orbis.cpp` compiled with MinGW g++ against the pinned OpenOrbis
  headers plus a host-only compat shim (`orbis_host_compat.h`, not committed):
  object 17,775 bytes, SHA-256 `9086dc416365bce9dcae77ef5d131edd75468aa2d93fba11f4ca0982088db177`.
- All host-compiled `src/video` `.cpp` files compile cleanly with
  `g++ -std=c++17 -Wall -Wextra -Wpedantic -Werror`.

## 7. Pending PS4 verification (not done on this Windows host)

1. Build `dg_video` with the real OpenOrbis toolchain and `DG_VIDEO_PS4_ORBIS=ON`
   (no host compat shim) to confirm headers, `static_assert` layouts and
   `-lerror`-free linkage against `libSceVideoOut`, `libSceGnmDriver`,
   `libSceLibkernel`; inspect the ELF imports (`llvm-nm -u`) for unexpected
   symbols (c09 notes OpenOrbis ELFs do not fail on undefined symbols).
2. Cross-build minimal static FFmpeg with `DG_VIDEO_ENABLE_FFMPEG=ON` using the
   OpenOrbis sysroot and record the exact configure/version; the host MinGW
   static build is not a substitute.
3. Integrate the scanned-out surface with the app's GNM/piglet render path so
   VideoOut is not also driven by the 3D renderer (VideoOut can only be opened
   once per user/bus; the sample opens it in `Scene2D::Init`).
4. On-device: verify 720p H.264 baseline/high software decode, color range
   (`0x80000000` word / `A8B8G8R8_SRGB` format) with a test pattern, triple
   buffer flip timing at 24/30/60 fps, `sceAudioOut` clock sync and underrun
   behavior, pause/seek/end hold, and fail-closed paths under injected errors.
5. Wire `Ps4VideoOutUploader` + `Ps4VideoDecodeSource` into `VideoPlayer` and
   the ps4 app entry point in the integration task; s05 provides the backend
   building blocks only.
