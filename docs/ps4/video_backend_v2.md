# PS4 video playback backend v2 (task p25)

Status: implemented and host-verified on 2026-12-30 (agent-11, task p25).
`dg_video` now links a real software H.264 decoder (pinned OpenH264 v2.6.0
subset + in-tree MP4 demuxer), the default hook resolves to that decoder (or
compiled FFmpeg when present) and returns `nullptr` when neither software
decoder is compiled in, `dg_ps4_video_smoke` drives real prepared
movies through `VideoPlayer` -> `Ps4VideoPresenter` -> GNM/VideoOut with the
`Ps4AudioOutClock` master clock, and a PS4 ELF/OELF/eboot/fake PKG artifact was
built and inspected. **On-console execution remains PENDING (no PS4 hardware
on this Windows host);** section 8 lists the exact console items.

Scope: implements the c09 design in
[`video_playback.md`](video_playback.md) with the additions requested by p25,
building on [`video_backend.md`](video_backend.md) (s05) and
[`video_presenter.md`](video_presenter.md) (s10). No iOS-port artifact was
consulted.

## 1. Decoder decision and evidence

| Option | Decision | Evidence |
| --- | --- | --- |
| OpenH264 v2.6.0 decoder subset + in-tree MP4 demuxer | **Chosen and default in the PS4 GNM build** (`DG_VIDEO_ENABLE_OPENH264=ON`) | 37 C++ sources, pure portable code, no asm/encoder/console app; builds unchanged for host (MinGW g++ 14.2.0) and Orbis (`x86_64-pc-freebsd12-elf`, clang 20.1.8 + OpenOrbis v0.5.4 sysroot) |
| FFmpeg software decode (`DG_VIDEO_ENABLE_FFMPEG`, default ON when FFmpeg dev files are found) | Retained as the c09 primary when both are compiled in | Existing `ps4_ffmpeg_hook.{h,cpp}`; selection policy prefers FFmpeg in `Auto`, then OpenH264; dependency-free host builds configure with the hook unbuilt and a status message |
| `sceVideodec2` hardware decode | Rejected / disabled tier (c09 section 4.2) | OpenOrbis `Videodec2.h` exposes only parameterless `void` functions; private ABI + privileged module |
| `sceAvPlayer` | Rejected (c09 section 4.3) | OpenOrbis `AvPlayer.h` exposes only parameterless `void` declarations; entitlement wall |

Pinned upstream: `cisco/openh264` v2.6.0, commit
`652bdb7719f30b52b08e506645a7322ff1b2cc6f`, BSD-2-Clause, archive SHA-256
`7a060916a9fcb63ba51d83a4f2388660c0b58797be547c4fa5c52e8d65660a85`
(`scripts/ps4/ci/fetch-openh264-ci.sh` verifies the archive and writes a
marker). `scripts/ps4/ci/build_openh264.py` compiles a deterministic 37-source
subset (16 common + 20 decoder core + 1 decoder-plus `ISVCDecoder` API), with
source SHA-256
`36696aee48f1e702a834bcf3ec9c2ecb4ed956f3ff5c31eb6eba614bc9afcda7`:

| Archive | Compiler | Size | SHA-256 |
| --- | --- | --- | --- |
| host `libdg_openh264.a` | MinGW g++ 14.2.0 | 624,284 B | `00fd18593a951dd62ed62005c4ed98f235ce972c6cbd62f8693ebed46f015a44` |
| Orbis `libdg_openh264.a` | clang++ 20.1.8, `-std=gnu++17 -O2 -DNDEBUG -fPIC -fno-exceptions -fno-rtti -fno-strict-aliasing -nostdinc++` | 680,894 B | `b6b52ad12010a8a990d556f65f7deb0d43bc0079bab174b837043ed80328aba6` |

Orbis portability fix: OpenOrbis libc has no `<sys/sysctl.h>`, so the Orbis
build generates a compat header whose `sysctlbyname()` returns -1 (OpenH264
falls back to its default thread count). The hook uses one decoder instance per
stream; threaded decode is not required.

### 1.1 In-tree MP4 demuxer

`src/video/mp4_demuxer.{h,cpp}` is an ISO-BMFF parser limited to what the
prepared pack needs, with bounds checks on every box/table read:

- `moov/mvhd`, `trak/tkhd/edts/mdia(mdhd,hdlr,minf/stbl)`.
- H.264 video track (`avc1`/`avc3`) with `avcC` SPS/PPS and NAL length size;
  rejects composition offsets / B-frame reordering (the uniform720 pack has no
  B-frames and no `ctts`).
- AAC audio track (`mp4a`/`esds`, AudioSpecificConfig metadata: sample rate,
  channels, object type, AAC-LC flag). The decode hook does not decode AAC;
  it exposes the audio track metadata/duration used by the clock and audio
  integration (the host smoke advances the audio clock with simulated
  `sceAudioOut` grains, see section 3).
- Sample tables `stsd/stts/ctts/stss/stsz/stsc/stco/co64`; keyframe index
  (`stss`; all samples are sync when absent) for seek resets.

### 1.2 Decode hook behavior (`ps4_openh264_hook`)

- Backend name `ps4-openh264-software-decode`; capabilities advertise software
  decode + seek, RGBA8/YUV420p/NV12 output, no hardware tier.
- Outputs tightly packed RGBA8 (BT.709 limited conversion shared with the GNM
  presenter via `video_convert`), planar YUV420p or semi-planar NV12 depending
  on `Ps4DecoderConfig::outputFormat`. No scaler: requested output dimensions
  must be zero or equal the stream dimensions; 4:2:0 streams must have even
  dimensions.
- Frame index `n` is presented at `n / fps`; random access resets the decoder
  and decodes forward from the preceding `stss` sync sample (forward jumps up
  to a small limit decode in order), exact repeats are served from the
  last-decoded-frame cache, and frame 0 re-decodes deterministically after a
  seek/reset.
- Hard decode error bits (`dsRefLost`, `dsBitstreamError`, `dsDepLayerLost`,
  `dsNoParamSets`, `dsDataErrorConcealed`, `dsRefListNullPtrs`,
  `dsInvalidArgument`, `dsInitialOptExpected`, `dsOutOfMemory`,
  `dsDstBufNeedExpan`) fail the frame with an actionable error; informational
  `dsFramePending` from `DecodeFrameNoDelay` is not treated as failure.
- `asset://` URIs are rejected with an explicit message; p25 accepts local
  filesystem paths (the packaged smoke app stages its clip at
  `/app0/assets/video/movie_00.mp4`).
- Limits: dimensions <= 8192, sample count <= `INT32_MAX`.

### 1.3 Backend selection

`Ps4DecodeBackend::SoftwareOpenH264` was added to
`ps4_video_decoder_selection.{h,cpp}`:

- `Auto`: FFmpeg if compiled, else OpenH264, else `Unavailable`; `AvPlayer` is
  never chosen automatically.
- Explicit `HardwareVideodec2` falls back to the available software decoder
  when `allowSoftwareFallback` is true, else `Unavailable`.
- Explicit `SoftwareFfmpeg` / `SoftwareOpenH264` never upgrade or switch
  silently.
- `createPs4VideoDecodeHook()` resolves through the selection policy; it
  returns the compiled FFmpeg or OpenH264 decoder, and `nullptr` when neither
  software decoder is compiled in (callers such as `VideoService` and
  `dg_ps4_video_smoke` report the missing backend from
  `queryPs4VideoBackendAvailability()`). The explicit overload
  `createPs4VideoDecodeHook(requested, allowSoftwareFallback)` returns a
  non-null error-reporting hook (`backendName()` =
  `ps4-decode-hook-unresolved`) carrying the selection reason when the
  requested backend cannot be resolved.
- `src/video/CMakeLists.txt` defaults `DG_VIDEO_ENABLE_FFMPEG` to ON; when
  FFmpeg development files are not found (and no `DG_FFMPEG_INCLUDE_DIR` /
  `DG_FFMPEG_LIBRARY_DIR` was supplied) the hook is skipped with a status
  message so host builds stay dependency-free; `dg_ps4_video_smoke_host` and
  tests compile the real OpenH264 hook with `DG_VIDEO_ENABLE_OPENH264=ON`.

## 2. Presentation path (VideoOut / GNM)

The runtime path is the s10 presenter unchanged in ownership:

`VideoPlayer` -> `Ps4VideoPresentation` -> `Ps4VideoPresenter` -> `Renderer`
(`BackendKind::Ps4Gcm` on PS4, `Software` for the host twin).

- The GNM device owns the single `sceVideoOut` handle and a 3-target
  asynchronous flip queue (`flip_queue=gnm_device_async_triple_buffer`);
  `Ps4VideoPresenter` opens no VideoOut handle
  (`videoout_opens_by_presenter=0` in smoke stats).
- Movie uploads accept YUV420p, NV12 or RGBA8; the presenter converts to an
  RGBA8 texture with fixed-point **BT.709 limited-range** coefficients by
  default (`YuvConversionOptions` supports BT.601/full range), creates one
  texture per movie resolution, uses linear clamp sampling, alpha blend and a
  black clear color.
- The movie quad is aspect-fit (letterboxed, centered) with an opacity tint;
  the optional UI overlay runs inside the same `beginFrame`/`endFrame`.
- Five GNM shaders are compiled through `glslang 16.7.0` -> `opengnm-psbc`
  (pinned from `scripts/ps4/opengnm/build_psbc.py`) and validated by
  `validate_sb.py`; the video smoke stages `clear.frag.sb`, `dg_2d.vert.sb`,
  `dg_2d.frag.sb` (plus `tri_static.*.sb`) under `/app0/assets/shaders`.
- `Ps4FramePacer` (60 Hz, `allowedLateFrames=1`) repeats/drops frames, holds
  the last frame on end/pause and resets on seek/loop.

The presenter drives whichever renderer backend is compiled in.
`dg_ps4_video_smoke` (PS4) links the real OpenGNM/OpenOrbis GNM backend and
`libSceGnmDriver.so`/`libSceVideoOut.so`; `dg_ps4_video_smoke_host` is the host
twin (Software backend) used for the 85-movie matrix.

## 3. A/V sync (audio-oracle master clock)

`VideoPlayer` accepts an optional `AudioClock`; when the `Ps4AudioOutClock` is
available and advancing, it is the master timeline:

- `Ps4AudioOutClock` (`ps4_audio_clock.{h,cpp}`) converts submitted 48 kHz
  device grains to media time, supports anchor/seek/pause, caps underrun
  silence debt at 500 ms and repays it gradually (16 frames per 256-frame
  grain), and tracks the A/V offset.
- `VideoPlayer::update()` selects `ClockSource::Audio` while the clock advances
  (recording `audioDrivenUpdates`, `maxAudioDriftSeconds`), falls back to the
  explicit media timeline (`wallDrivenUpdates`) when no audio clock is active
  (video-only movie 51, `--no-audio-clock`, or `audioClock == nullptr`), and
  switches to wall clock after the 0.5 s audio stall guard
  (`audioStallFallbacks`, `audioFallbackUpdates`).
- The presenter uses the same priority: audio clock media time + unwrapped lap
  epoch, else explicit clip time (unwrapping loops/seek), else wall clock.
- Pause pauses the clock as well as the player; seek calls
  `audioClock->onSeek(seconds)`; loop crossings unwrap the clip epoch so the
  monotonic master timeline continues across the boundary.

In the host smoke (and current `dg_ps4_video_smoke`), the real `sceAudioOut`
device thread from p26/audio runtime is not yet wired; the smoke simulates
48 kHz/256-frame grains (`800` frames = 1/60 s per tick, 60 ticks/s) and feeds
them to `Ps4AudioOutClock`. On console this grain source must be replaced by
the actual `sceAudioOutOutput` completion timeline (PENDING item 4). Full
`movie_70` host run (2,460 ticks, 973 video frames): `audio_clock_ticks=2432
explicit_ticks=28 audio_driven_ticks=2433 wall_driven_ticks=0
max_audio_drift=0.000000 grains_submitted=9732`, `ended_ticks=28`,
`presents=2460`, `RESULT PASS`.

## 4. Playback control semantics: skip / pause / loop / seek (per p13)

The runtime implements the c09 section 5.5 state-machine contract. **p13
original-logic recovery note (2026-12-30):** p13 (`agent-2`) has posted
preliminary exe-confirmed audio-cue semantics — PlayBGM ctor `0x144d646d0` /
Execute `0x144d64890`, PlaySE ctor `0x144d64c20` / Execute `0x144d64e40`, and
the skip/fast-forward flag at `0x144d56750` which forces PlayBGM/PlaySE fades
to 0 and drops simple unnamed non-loop non-keep PlaySE cues. As of this
delivery p13 is still in progress (45%) and has **not** yet published recovered
original movie-player skip/pause/loop addresses or trigger tables on `main`;
the rules below are the verified runtime behavior plus the c09 contract, not
claims of recovered UE5 movie-player logic. Once p13 lands, its movie-control
findings should be folded into a thin policy layer over this state machine.

| Control | Runtime behavior (verified by tests/smoke) |
| --- | --- |
| **Pause / resume** | `VideoPlayer::pause()` puts the player in `Paused`; the audio clock is paused, no new frames are decoded/uploaded, the presenter/pacer re-presents the held frame (VideoOut holds the last flipped slot). `play()` resumes and re-anchors the clock. Smoke pause at tick 10 for 20 ticks on `movie_00`: `paused_ticks=20`, `uploads=26`, `frames_presented=26`, `audio_clock_ticks=64`, `max_audio_drift=0.000000`, PASS. |
| **Loop** | `PlaybackOptions::loopCount`: `0` = play once, `N>0` = N extra repetitions, `<0` = loop forever; `setLooping(bool)` / `setLoopCount(int)` wrappers. Each boundary increments `loopsCompleted_`/`stats.loops` and resets the audio clock epoch; the presenter unwraps `loopsCrossed` and resets the pacer. Smoke `movie_00 --loop --frames 100`: `loops=1 uploads=41 frames_presented=41 audio_clock_ticks=100`, PASS. |
| **Seek** | `VideoPlayer::seek(seconds)` clamps to `[0, duration]`, works while paused, notifies the audio clock, and uploads the target frame on the next `update()`. The OpenH264 hook resets to the preceding `stss` sync sample and decodes forward (or forward-decodes small jumps); the presenter calls `pacer.onSeek()` without counting skipped frames as drops. Smoke `--seek-tick 20 --seek-seconds 0.5` on `movie_00`/`movie_51` and `10.25` on `movie_70`: `seeks=1`, PASS. |
| **Skip / stop** | Skippable cutscenes call `VideoPlayer::close()`: notifies `uploader->onVideoClosed()` (destroys the movie texture/resets the pacer), closes the source (destroys the OpenH264 decoder and demuxer), clears audio timeline state; the presenter returns to its inactive black/overlay frame and gameplay continues without deadlock. Decode/open failure keeps the explicit error state (`lastError`, `decodeFailures`) so the game can continue with a static fallback card instead of hanging the story flow. |
| **End of stream** | `state == Ended`, the last frame is held/re-flipped, `ended_ticks` counts held ticks; `play()` from `Ended` replays from 0 with a fresh loop allowance, `seek()` leaves `Ended` into `Paused`. No automatic scene exit is performed by the video layer. |

## 5. Prepared asset verification (uniform720)

All 85 prepared movies in `C:\dgps4-cache\analysis\video_prepared_720\movies`
(`movie_00.mp4` .. `movie_84.mp4`) were hashed and compared against
`analysis/video/video_fragment_uniform720.json` and the release manifest:
85/85 entries match, **118,386,369 bytes total**, all 1280x720, 75 at 24 fps +
10 at 30 fps, 84 with AAC audio and 1 video-only (`movie_51.mp4`).
`movie_70.mp4` (ending, 24 fps, 40.541667 s, 973 frames): 20,171,956 bytes,
SHA-256 `bf4044890a1fde39b86eb8e1f38105e112997eb3736e4539171bbbe66e0b600a`.

## 6. Build and CI integration

- CMake (`src/video/CMakeLists.txt`): `DG_VIDEO_ENABLE_OPENH264=ON` requires
  `DG_OPENH264_INCLUDE_DIR` (contains `codec_api.h`) and `DG_OPENH264_LIBRARY`;
  the explicit include directory is resolved before `find_path` so the PS4
  toolchain's `CMAKE_FIND_ROOT_PATH_MODE_INCLUDE=ONLY` cannot hide the fetched
  source tree. `mp4_demuxer.cpp` and `ps4_openh264_hook.cpp` are always in the
  target; the hook compiles to a no-op when the openh264 option is disabled.
- Host twin (`src/render/CMakeLists.txt`): `dg_ps4_video_smoke_host` builds the
  same driver source with the Software backend for host validation; the PS4
  target keeps the executable name `dg_ps4_video_smoke`.
- `scripts/ps4/ci/build-openh264.sh` builds host/orbis `libdg_openh264.a`;
  `scripts/ps4/ci/fetch-openh264-ci.sh` downloads/verifies the pinned source.
- `.github/workflows/build-ps4.yml` adds the `OPENH264_*` env pins and the
  fetch step. `scripts/ps4/ci/build-ps4-gnm.sh` builds/uses the Orbis OpenH264
  archive, configures CMake with `DG_VIDEO_ENABLE_OPENH264=ON`, asserts the
  `dg_ps4_video_smoke` ELF contains `ps4-openh264-software-decode` and
  `--movie`, optionally stages `PS4_VIDEO_SMOKE_MOVIE` as
  `/app0/assets/video/movie_00.mp4`, and records
  `libdg_openh264_orbis_{bytes,sha256}` in `build-info.txt`.
  `scripts/ps4/ci/validate-workflow.py` passes with 0 errors.
- fix05 production closure: `scripts/ps4/ci/build-ps4-runtime.sh` and
  `scripts/ps4/ci/build-ps4-full-package.sh` (when building `drunken_goddess`)
  now require `OPENH264_SRC`, build/reuse the pinned Orbis archive
  (`OPENH264_ORBIS_LIBRARY` optional), configure CMake with
  `DG_VIDEO_ENABLE_OPENH264=ON` plus `DG_OPENH264_INCLUDE_DIR` /
  `DG_OPENH264_LIBRARY`, and fail closed unless the ELF carries the
  `ps4-openh264-software-decode` marker, the real decode-hook error path, and
  defined `createPs4OpenH264DecodeHook` / `WelsCreateDecoder` symbols (the
  `DG_VIDEO_ENABLE_OPENH264=OFF` return-false/`nullptr` fallback has none of
  the marker/symbol/error-path checks). Evidence is written to
  `video-closure.txt`, and `build-info.txt` records
  `libdg_openh264_orbis_{bytes,sha256}` + `video_decoder_backend`. The workflow
  adds the pinned OpenH264 fetch step to the `ps4-runtime` and
  `ps4-full-package` jobs, and `validate-workflow.py` rejects any regression
  that drops the fetch step, flags, or closure checks.
- fix05 movie-audio closure: the pinned FDK-AAC v2.0.3 source is fetched and
  SHA-256 verified by `scripts/ps4/ci/fetch-aac-ci.sh` (env `AAC_VERSION`,
  `AAC_SHA256`, `AAC_URL`, `AAC_SRC`), and `scripts/ps4/ci/build_aac.py
  --variant orbis` builds the 100-source decoder subset `libdg_aac.a`
  (`scripts/ps4/ci/build-aac.sh` for host). All seven `aacDecoder_*` API entry
  points live in one archive member (`libAACdec__src__aacdecoder_lib.cpp.o`).
  `build-ps4-runtime.sh` and `build-ps4-full-package.sh` require `AAC_SRC`,
  build/reuse the Orbis archive (`AAC_ORBIS_LIBRARY` optional), configure CMake
  with `DG_VIDEO_ENABLE_AAC=ON` plus `DG_AAC_INCLUDE_DIR` (FDK source root) and
  `DG_AAC_LIBRARY` (`libdg_aac.a`), and pass
  `PS4_EXTRA_LINK_LIBRARIES=--undefined=aacDecoder_Open;--undefined=_ZN2dg5video10AacDecoderC1Ev`
  so `ld.lld` (invoked directly as `CMAKE_LINKER`, so raw `--undefined=` flags,
  not `-Wl,-u`) pulls both the `AacDecoder` wrapper object and the FDK archive
  member even before a production `MovieAudioPcmSource` references
  `AacDecoder`. `write_reproduce.py`/`reproduce.sh` record and re-export
  `OPENH264_SRC` and `AAC_SRC` so a replayed build keeps the closure. Both
  builders fail closed unless the ELF defines
  `aacDecoder_Open`/`ConfigRaw`/`Fill`/`DecodeFrame`/`Close` and does not carry
  the `DG_VIDEO_ENABLE_AAC=OFF` stub diagnostic `AAC: decoder is not compiled in
  this build` (built or supplied ELF; prebuilt-eboot-only packages record
  `audio_decoder_backend=not-checked-prebuilt-eboot`). Evidence:
  `aac-closure.txt`, `build-info.txt` (`audio_decoder_backend=fdk-aac-v2.0.3-orbis`,
  `libdg_aac_orbis_{bytes,sha256}`). `.github/workflows/build-ps4.yml` pins
  `AAC_*` and runs `fetch-aac-ci.sh` in the `ps4-runtime` and
  `ps4-full-package` jobs; `validate-workflow.py` rejects any regression that
  drops the pins, fetch step, flags, or closure checks.
- fix05 GNM/runtime closure (full package): `scripts/ps4/ci/build-ps4-full-package.sh`
  now defaults `PS4_RENDER_PS4_GNM=ON` (rejecting `OFF` unless `PS4_ALLOW_GNM_OFF=1`
  explicitly selects a diagnostic non-release build), sources
  `scripts/ps4/ci/gnm_prepare.sh`, calls `prepare_gnm_toolchain` before CMake
  (building `opengnm-psbc`, compiling/validating the seven `.sb` shaders and
  `libopengnm.a`), passes `GNM_CMAKE_ARGS`, and auto-stages the seven `.sb`
  shaders as `assets/shaders/*.sb` (console `/app0/assets/shaders`). Every ELF
  is fail-closed checked for the GNM/runtime closure: `libSceGnmDriver.so` +
  `sceGnmSubmitAndFlipCommandBuffers` imports, `clear.frag.sb`/`dg_2d.vert.sb`/
  `dg_2d.frag.sb` markers, absence of the `PS4 GNM renderer required but this
  build was configured with` fail-fast diagnostic, the unified GNM presenter and
  movie-audio wiring markers, and defined `openWithCallback`/`mixMovieAudio`
  symbols (no GNM-OFF `nullptr` hook ELF is packaged in release mode).
  `gnm-closure.txt` + `build-info.txt` (`gnm_backend=opengnm`, `psbc_*`,
  `libopengnm_*`, `shader_manifest_sha256`, `shader_sb_count`,
  `shaders_console_path=/app0/assets/shaders`) record the closure, and
  `SHA256SUMS.txt` includes the staged shaders. The `ps4-full-package` CI job
  installs pinned glslang 16.7.0 plus python3-yaml/python3-mako and pins
  `PS4_RENDER_PS4_GNM=ON`; `write_reproduce.py`/`reproduce.sh` re-export
  `PS4_RENDER_PS4_GNM` (+ `PS4_ALLOW_GNM_OFF`, `GLSLANG_ROOT`/`GLSLANG_VALIDATOR`,
  `PS4_PSBC_WORK`/`PS4_PSBC_DIST`), and `validate-workflow.py` rejects any
  regression that drops the GNM default, `gnm_prepare.sh` step, glslang step,
  closure checks, or reproduce.sh propagation.
- `dg_ps4_video_smoke` options (real-movie mode): `--movie PATH`,
  `--format yuv420p|nv12|rgba8`, `--loop/--no-loop`, `--frames N`,
  `--seek-tick T --seek-seconds S`, `--pause-tick T --pause-ticks N`,
  `--no-audio-clock`, `--backend software` (host only).

## 7. Host verification summary

| Check | Result |
| --- | --- |
| `dg_video_ps4_tests` (no movie env) | **PASS** 1779 checks, exit 0 |
| `dg_video_ps4_tests` with `DG_VIDEO_MOVIE_DIR` (new `ps4_openh264_real_movies`) | **PASS** 20,944 checks, exit 0; `movies=85 failed_movies=0 fps24=75 fps30=10 frames=8811 bytes=12180326400 hash64=0x68fbee0717048681 elapsed_ms=75576` |
| `dg_ps4_video_smoke_host` over all 85 movies (`--frames 8 --no-loop`) | **PASS** 85/85 in 53 s; every run `decode=ps4-openh264-software-decode`, `RESULT PASS` |
| Smoke matrix (`movie_00`, `movie_70`, `movie_51`) | **PASS**: no-loop end hold, infinite loop, pause/resume, YUV420p/NV12/RGBA8, audio-clock vs explicit/wall clock, seek on all three |
| Full `movie_70` software decode/present (2,460 ticks) | **PASS** exit 0 in 381.9 s wall on the host Software renderer (decode test alone: 8,811 frames in 75.6 s), 973/973 frames presented, 2432 audio-clock ticks, max drift 0 |
| `validate-workflow.py` | **PASS** 0 errors (55 steps, 4 pinned actions, toolchain v0.5.4; fix05 closure checks) |

Host tests in `tests/video/ps4_backend_tests.cpp` also cover selection policy
(including `SoftwareOpenH264` Auto/explicit/fallback), demuxer parsing and
error handling (via the real-movie test), out-of-range frame errors, exact
repeat caching, mid-frame seek reset, frame-0 determinism, and RGBA8/NV12
output paths on real movies.

## 8. PS4 artifact and console-PENDING items

Built on this Windows host by running the same steps as
`scripts/ps4/ci/build-ps4-gnm.sh` (PSBC and OpenGNM built via their pinned
Python builders; CMake configure + Ninja build with
`cmake/toolchains/ps4.cmake`, clang 20.1.8, OpenOrbis v0.5.4; `create-fself
--paid 0x3800000000000011`; `scripts/ps4/build_pkg.py package`):

| Artifact | Size | SHA-256 |
| --- | --- | --- |
| `dg_ps4_video_smoke.elf` | 2,643,072 B | `6e5ff64b036a5fba9ea6e16239b96e9d2c02a1aa6e612b9df23621a3edafdad6` |
| `dg_ps4_video_smoke.oelf` | 2,728,720 B | `6ea02d78b2ffef0378d12658e6fb931cb10ebed3268520d0bcc9711aac0ca78e` |
| `dg_ps4_video_smoke.eboot.bin` | 1,992,896 B | `059e2aed65b3e63aa56219c909960b0dda6c8b3bb98e0b9bacc706b6f98f3b9a` |
| `IV0000-DGOD00004_00-DRUNKENGODDESS00.pkg` | 6,619,136 B | `fad1cba3631eb3c5212f05be1059595395cdfd840c4047b191c108cab67f1ac1` |

- ELF64 x86-64 DYN, `DT_NEEDED`: `libkernel.so`, `libSceGnmDriver.so`,
  `libSceVideoOut.so`; 96 undefined symbols of which 35 are `sce*`
  (kernel/VideoOut/GNM). Strings present in the p25-built ELF:
  `video-smoke: RESULT PASS` (historical p25 marker; the current p28/p90
  driver emits the canonical `video: RESULT PASS` checked by
  `scripts/ps4/ci/build-ps4-gnm.sh`, so these p25 artifact hashes/sizes must
  be refreshed on the next console/CI rebuild), `ps4-openh264-software-decode`,
  `--movie`, `clear.frag.sb`, `dg_2d.vert.sb`,
  `dg_2d.frag.sb`. PKG staged `movie_00.mp4` (SHA-256
  `2d677fa41f4a842f33502b3148766037e22ea1be4867f6e41b6a7b8b89925275`) at
  `/app0/assets/video/movie_00.mp4`, the 5 validated `.sb` shaders, OpenOrbis
  sample `libc.prx`/`libSceFios2.prx`/`right.sprx`; `pkg_validate` reported
  28/28 checks `[OK]`, 0 `[FAIL]`.
- `create-fself`/`readoelf` accepted the ELF (SCE Executable ASLR, entry
  `0x53b70`, 9 program headers).
- The orchestration shell script `scripts/ps4/ci/build-ps4-gnm.sh` was
  syntax-checked (`bash -n`, OK); the PS4 build above was executed manually
  step-by-step on Windows rather than through the full bash script (the CI
  Linux job will run the script end-to-end on push). Remaining uncertainty:
  the script's exact Linux invocation of the OpenH264 Orbis build path has not
  been executed on this Windows host.

**Console-PENDING (not executed on PS4 hardware):**

1. Install/launch the `DGOD00004` package or ELF payload on a PS4, capture
   Klog; confirm exit 0 and the canonical `video: RESULT PASS` marker for the
   synthetic run (rebuild the smoke ELF from the current tree first; the p25
   hashes above predate the canonical `video:` marker rename).
2. Run `dg_ps4_video_smoke ... --movie /app0/assets/video/movie_00.mp4` on
   console: confirm real H.264 decode of the staged prepared movie, visible
   movie + overlay output, and capture a frame; repeat with movie_51
   (video-only) and movie_70 (ending) if staged.
3. Verify actual `sceVideoOut` linear sRGB scanout color range/appearance
   against host BT.709 limited conversion (no console capture exists yet).
4. Replace the smoke's simulated 48 kHz/256-frame audio grains with the real
   `sceAudioOut` completion timeline from the p26/audio runtime and verify
   A/V sync and underrun repayment on console.
5. Confirm `sceVideoOutOpen` is owned solely by the GNM device, no flip
   stalls/timeouts, and measure software 720p decode cadence on console.
   Host reference points: the OpenH264 real-movie test decoded/presented all
   8,811 frames in 75.6 s (about 8.6 ms/frame including seeks/errors), while
   the full 2,460-tick `movie_70` smoke took 381.9 s wall on the host
   software renderer (a 1280x720 clear+overlay software raster per tick);
   console performance is unmeasured.
6. Run the GitHub Actions `ps4-gnm`, `ps4-runtime` and `ps4-full-package`
   jobs end-to-end to validate the edited `build-ps4-gnm.sh`,
   `build-ps4-runtime.sh`, `build-ps4-full-package.sh` +
   `fetch-openh264-ci.sh` paths on Linux (the fix05 production closure has
   been syntax/configure/guard-checked locally but not Orbis-linked on this
   Windows RDP; the Linux CI jobs are the first full Orbis link).
