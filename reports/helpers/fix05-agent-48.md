# fix05 — End-to-end A/V playback parity harness + boot-logo F2 closure (agent-48 helper)

## Summary

Helper slice on `fix05` (owner a44), branch `agent-48/help-fix05`, based on
`origin/agent-44/fix05` @ `58eb89f8`. The branch carries the integrated helper
stack (a50 `9bf32356`, a34 `481981cc`, merge `2bea8e6b`, a33 `2fbdd20a`
cherry-picked clean, a43 `06743460` cherry-picked with the a47-style conflict
resolution) plus this slice's new commit:

- **New end-to-end A/V parity harness** (`tests/ps4_app/fix05_av_parity_tests.cpp`,
  target `dg_fix05_av_parity_tests`, CTest-registered and env-gated) that drives
  the merged production path with the **real original shipping movies**
  (EN/JP/SC boot logos, movie0 `T_EVENT_010_090.mp4`, no-audio
  `T_FAM_RULE_CUTIN.mp4`):
  `makePs4VideoServiceConfig` → `Ps4VideoPresentation::tick` →
  `Ps4VideoPresenter` → shared `VideoService` → `Ps4AudioOutClock` +
  `MovieAudioPlayback`/`mixMovieAudio` (256-frame grains, 48 kHz / 60 Hz =
  800 frames/tick budget) + OpenH264 software decode hook; plus one
  `RuntimeEngine::start` boot-slice case mirroring `ps4_entry` ordering.
- **New parity orchestrator** (`tools/video/fix05_agent48_av_parity.py`) that
  records original SHA-256/ffprobe/decoded frame counts, extracts FFmpeg 9.1
  PCM goldens via the shared agent-10 extractor and RGBA BT.709-limited probe
  frames, runs the harness, cross-checks all parsed values and writes a JSON
  evidence report.
- **Result (host, measured):** harness `PASS checks=844 failures=0`;
  orchestrator `231/231` checks passed, `failures=0`, exit 0. All 5 direct
  cases and the boot-logo case present every frame with `framesDropped=0`
  (973/0 for all three logos and for the boot case, 26/0 for movie0, 42/0 for
  the no-audio cut-in), the displayed frame sequence is exactly `0..N-1`
  (B-frame `ctts` movie0 included), decoded PCM matches the FFmpeg golden
  (logos ≤ 3.9995 LSB, SNR 87.09 dB; movie0 bit-identical), and hook RGBA
  frames match FFmpeg at 47.16–60.36 dB PSNR (black tail frame bit-identical).
- **a33 F2 closed on the boot path (host):** with the audio callback budget
  fed inside the boot tick, the real EN boot logo is **973 presented / 0
  dropped, 2433/2433 audio-driven updates, 0 wall/fallback updates**, versus
  a33's F2 baseline of 962 presented / 11 dropped under wall fallback when no
  audio feeder was wired. Full-res hook frames confirm the mid-logo frame
  (frame 480, t=20.000) is bright and the final black tail frame (972) is
  presented.
- **Scope honesty:** all evidence is **host** (MinGW g++ 14.2.0, OpenH264
  software hook, FDK-AAC 2.0.3, 64×36 software renderer; full-res frames
  captured at the uploader). No production code was changed by this slice, and
  no new production defect was found in the merged path. PS4 console playback
  (Orbis ELF on hardware, GNM/VideoOut scanout, sceAudioOut callback, packaged
  `/app0` movie boot) remains **CONSOLE-PENDING** — not claimed here.

## Findings

### 1. Boot-logo presentation + audio mastering (a33 F2 closure)

`dg_fix05_av_parity_tests` result lines (`av-parity:`), reproduced on the
integrated tree:

| case | movie (index) | frames presented | dropped | uploads | ticks | audio updates | wall/fallback | presenter audio ticks | grains | max drift (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| `logo_en` | `T_PRERENDER_OP_EN.mp4` (68) | 973 | 0 | 973 | 2433 | 2433 | 0 / 0 | 2432 (+1 explicit ended tick) | 7603 | 0.004667 |
| `logo_jp` | `T_PRERENDER_OP_JP.mp4` (69) | 973 | 0 | 973 | 2433 | 2433 | 0 / 0 | 2432 (+1) | 7603 | 0.004667 |
| `logo_sc` | `T_PRERENDER_OP_SC.mp4` (70) | 973 | 0 | 973 | 2433 | 2433 | 0 / 0 | 2432 (+1) | 7603 | 0.004667 |
| `movie0` | `T_EVENT_010_090.mp4` (0) | 26 | 0 | 26 | 66 | 66 | 0 / 0 | 65 (+1) | 206 | 0.004667 |
| `cutin` | `T_FAM_RULE_CUTIN.mp4` (51) | 42 | 0 | 42 | 105 | 0 | 105 / 0 | 0 (explicit-time path) | 0 | n/a |
| `boot_logo_en` | `RuntimeEngine` boot slice, EN logo (68) | 973 | 0 | 973 | 2433 | 2433 | 0 / 0 | 2432 (+1) | 7603 | 0.004667 |

- Logos/movie0: `VideoService` reports `updates == activeUpdates == ticks`,
  `audioDrivenUpdates == ticks`, `wallDrivenUpdates == 0`,
  `audioFallbackUpdates == 0`, `ends == 1`, `uploadFailures == 0`,
  `lastFrameIndex == frames-1`. `Ps4VideoPresenter` presents exactly once per
  tick (`presents == movieDraws == ticks`, `movieSkips == 0`,
  `presentFailures == 0`, `pacingMismatches == 0`, `droppedFrames == 0`,
  `textureCreates == 1`, `textureUpdates == frames-1`).
- `VideoPlayer::stats().updates` counts one extra paused preload update
  (`ClockSource::None`) that uploads frame 0, so `ps.updates == ticks + 1`
  while `ps.audioDrivenUpdates == ticks`; `VideoService::stats().updates` is
  the public tick count and equals `ticks`. This is expected production
  behavior, asserted explicitly.
- The single ended tick is presented with explicit clip-local time, not the
  audio clock (`explicitTimeTicks == 1`, `audioClockTicks == presents - 1`), by
  `Ps4VideoPresenter` design ("so the pacer settles on the last frame at
  t = duration"). The last presented surface is the original's black fade tail
  (frame 972: `final_nonblack=0/2304`; frame 480: `mid_nonblack=2304/2304` at
  `mid_media_time=20.000`).
- Boot case exact lifecycle: `preloadCalls == 1`,
  `service.playCalls == 1`, `VideoServiceBootLogoBackend` calls
  `service_->stop()` on end → final state `Idle`,
  `movieAudio().isPrepared() == false`, `textureDestroys == 1`,
  `closedCalls >= 1`, `renderer.stats().frame_index == presents`, engine
  reaches title (`boot_slice_ok`, `boot_reached_title`, `boot_phase == "title"`).
- a33's own `dg_ps4_boot_logo_present_tests` still reports
  `service_frames=962 service_dropped=11 wall_updates=2402 audio_updates=31`
  because that test's boot lambdas do **not** feed the audio callback budget
  (`movieAudioEnabled=true`, no grains). That is not a regression: its 126
  checks are for the F1 presentation fix and still pass; this harness proves
  F2 closes when the a10/a43 audio feeder actually runs during the boot tick.

### 2. Grain / tail accounting (no drift, silence tail verified zero)

- Simulated device callback budget: 48 000 Hz × (1/60 s) = 800 frames per
  tick; grains are 256 frames. Grains are fed while `clock.playing()`; the
  final starved grain that makes the clock reach the service duration is
  included, so the harness feeds one grain more than a10's unit test which
  stops feeding at source `atEnd()` (7603 vs 7602 grains for logos; 206 vs
  204 for movie0).
- Logo: `frames_output=1,946,368 = 7603×256`, `content_frames=1,946,000`,
  `silence_frames=368`, `underrun_grains=2` → 7601 full grains + 1 partial
  grain (144 content frames + 112 silence) + 1 starved grain (256 silence).
  Movie0: `frames_output=52,736 = 206×256`, `content_frames=52,000`,
  `silence_frames=736`, `underrun_grains=3` → 203 full grains + 1 partial
  grain (32 content frames + 224 silence) + 2 starved grains (512 silence).
- Every rendered sample after the golden PCM end is exactly `0.0f`
  (`tail_all_zero=1`, tail 368 frames for logos, 736 for movie0) and the
  clock media time at end (`40.549333 s` / `1.098667 s`) matches
  `frames_output/48000`; `max_drift_s=0.004667` < 0.05 gate.
  `decodeErrors=0`, `tailZeroFrames=0`, `framesDelivered == presentedFrames ==
  pcmFrames`, no priming trim or repayment drops on the original files
  (`primingFramesTrimmed=0`, `repayFramesDropped=0`).

### 3. No-audio movie (`T_FAM_RULE_CUTIN.mp4`, movie_51)

- Audio clock unavailable with reason containing `no audio track`
  (`!clock.available()`), `movieAudio().isPrepared() == false`,
  `clock.hardwareFrames() == 0`, `grainsSubmitted == 0`, no PCM golden
  expected or present.
- 42 frames presented / 0 dropped in 105 ticks; `VideoService` updates are
  all wall-driven (`wallDrivenUpdates == 105`, `audioDrivenUpdates == 0`,
  `audioFallbackUpdates == 0`); `VideoService::audioFallbackUpdates` stays 0
  because the service takes the no-audio path from preload. The presenter
  receives explicit clip-local media time every tick (`explicitTimeTicks ==
  presents == 105`, `audioClockTicks == 0`, `wallTimeTicks == 0`).
- Surface probes: frame 0 `2304/2304` non-black, frame 20 `2112/2304`, frame
  41 `2304/2304` at aspect-fit 64×36.

### 4. Original-vs-port media parity (FFmpeg 9.1 oracle)

Originals are the extracted shipping files under
`C:\dgps4-cache\tools\orig_movies\...\Content\Bacchus\Movie\` (never
committed); all 5 appear in `analysis/video/prepared_movies_manifest.json`
(85 videos, `videosChecked=85`, `report.ok=true` in every case) and were copied
to a temp `/app0/movies/movie_XX.mp4` tree under their manifest names.

| tag | original file | bytes | mp4 sha256 | video (ffprobe + counted) | audio |
|---|---|---|---|---|---|
| `logo_en` | `Logo/T_PRERENDER_OP_EN.mp4` | 83,715,183 | `3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423` | H.264 High yuv420p 1920×1080 24/1, 973 frames, 40.541667 s | AAC-LC 48 kHz stereo, 1902 frames, 40.541667 s |
| `logo_jp` | `Logo/T_PRERENDER_OP_JP.mp4` | 83,685,215 | `d71372d4e483d77fd1582645b803f3b211ab374acb88a4b33c1e3f9bb267ca57` | same, 973 | same |
| `logo_sc` | `Logo/T_PRERENDER_OP_SC.mp4` | 53,918,832 | `a9d4badb1d4dcdb2698e224b5076de2b89723ca939bb36353a4e62d1b98f8d0a` | same, 973 | same |
| `movie0` | `Event/T_EVENT_010_090.mp4` | 1,265,876 | `6a3a400293abac597c005ab48116e9380af06002ffadc2f872a149e7b6a6e68d` | H.264 Main yuv420p 1320×600 24/1 `tv`/`bt709`, 26 frames, 1.083333 s | AAC-LC 48 kHz stereo, 52 frames, 1.083333 s |
| `cutin` | `Fam/T_FAM_RULE_CUTIN.mp4` | 653,707 | `0e528c17f39fa6115fa473a7fffd34d618ccd53f2f9773d437017833639cf604` | H.264 Main yuv420p 1920×1080 24/1, 42 frames, 1.749958 s | **none** (0 audio streams) |

FFmpeg PCM goldens (`tools/ps4/fix05/agent10/extract_audio_pcm.py`, exit 0,
manifest `failures=0`, `noAudio` cut-in `audioStreams=0`):

| golden | frames | bytes | sha256 |
|---|---|---|---|
| `logo_{en,jp,sc}.s16le` | 1,946,000 | 7,784,000 | `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc` |
| `movie0.s16le` | 52,000 | 208,000 | `6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c` |

Port PCM (FDK-AAC through `Mp4MovieAudioPcmSource` → `MovieAudioPlayback` →
`mixMovieAudio`) vs FFmpeg golden (`av-parity-pcm:`):

| case | compared frames | max diff (LSB) | mean abs (LSB) | SNR (dB) | tail frames | tail all zero |
|---|---|---|---|---|---|---|
| `logo_en` | 1,946,000 | 3.9995 | 0.3309 | 87.09 | 368 | yes |
| `logo_jp` | 1,946,000 | 3.9995 | 0.3309 | 87.09 | 368 | yes |
| `logo_sc` | 1,946,000 | 3.9995 | 0.3309 | 87.09 | 368 | yes |
| `movie0` | 52,000 | 0.0000 | 0.0000 | inf (bit-identical) | 736 | yes |
| `boot_logo_en` | 1,946,000 | 3.9995 | 0.3309 | 87.09 | 368 | yes |

`mixMovieAudio` scales with `/32767` and clamps to `[-1, 1]`; comparison uses
`out*32767` vs the s16 golden. Gates: ≤ 8 LSB, SNR ≥ 75 dB.

FFmpeg RGBA frame goldens use
`select='...',scale=in_range=tv:in_color_matrix=bt709:out_range=pc,format=rgba`
(same oracle as a33's `vs_ffmpeg_bt709_limited`; logos carry no container
color tags). Hook frames are captured at the uploader in full decoded
resolution (`TeeCaptureUploader` forwards to the real `Ps4VideoPresenter`)
and compared byte-for-byte with the golden (`av-parity-frame:`):

| case | frame | PSNR (dB) | max abs | mean abs | hook sha256 (excerpt / anchor) |
|---|---|---|---|---|---|
| `logo_en` | 0 | 60.36 | 3 | 0.0478 | `32731f4b47885d3b4f95968d17193edda666ec8567b95fa53b07fed603ceb2df` |
| `logo_en` | 480 | 48.20 | 14 | 0.7217 | `e9f935f802aa023ddd901546325b2defa36687830f87d3a3d25a0345e204c669` |
| `logo_en` | 972 | inf | 0 | 0.0000 | `d7489c5f92e95426f405806b89a221d798c8dd31992b20de26caf7a97789fc99` (bit-identical black) |
| `logo_jp` | 0 | 60.33 | 3 | 0.0479 | `7cc89743c67ac7b84158741e8bc99e04ae3c8a7ba9d6725ac934843fb2bcf9a8` |
| `logo_jp` | 480 | 48.19 | 13 | 0.7214 | `8f0c0ee3014a3de1dbdc02a02189098562d7109d4e1a5c245716bb538725a03e` |
| `logo_jp` | 972 | inf | 0 | 0.0000 | `d7489c5f…97789fc99` |
| `logo_sc` | 0 | 60.25 | 3 | 0.0486 | `d394675bcd16ef15b9c77764eb821c4521858da911d4a9958ff4a7ac7250386b` |
| `logo_sc` | 480 | 48.16 | 14 | 0.7233 | `d12fdaf6e4437da374c623fa7820e0dfe3777e7d19f03059b85655ffa80fcf98` |
| `logo_sc` | 972 | inf | 0 | 0.0000 | `d7489c5f…97789fc99` |
| `movie0` | 0 | 47.74 | 3 | 0.7687 | `f8d44154bd6e6579…` |
| `movie0` | 1 | 47.74 | 3 | 0.7681 | `3d8c0fa17e5564a0…` |
| `movie0` | 5 | 47.64 | 3 | 0.7810 | `6191896c65148813…` |
| `movie0` | 12 | 47.68 | 3 | 0.7756 | `990cef84cad3fa64…` |
| `movie0` | 25 | 47.72 | 3 | 0.7713 | `2c1e6ace75505dc9…` |
| `cutin` | 0 | 47.16 | 2 | 0.7500 | `23c8300995ee6a13…` |
| `cutin` | 20 | 48.50 | 3 | 0.5710 | `fc8a9e978eeda7da…` |
| `cutin` | 41 | 47.16 | 2 | 0.7506 | `ec0cbfbdd1e77ce7…` |

- All 17 probes pass the ≥ 40 dB gate; all 9 logo anchors match the hook frame
  SHA-256 byte-exactly; the ffmpeg golden SHA-256 recorded by the test matches
  the golden file for every probe.
- The logo PSNR numbers reproduce a33's `vs_ffmpeg_bt709_limited` result to
  two decimals (60.36/48.20/inf etc.). Note a33's stored
  `ffmpeg_rgba_frames[*].sha256` used FFmpeg's default matrix (e.g. EN f0
  `ebb6641c…`), whereas this harness's golden and the test's oracle use the
  explicit BT.709 limited→PC conversion (EN f0 golden
  `ce594d0d8ac839fe510f1f3de66bc06b8adc9d850ed8bb93a6abfd1c1f98a59c`). Both
  encode the same measured PSNR against the hook output.
- Residual max_abs 13–14 at logo frame 480 and 2–3 on movie0/cut-in probes is
  YUV→RGBA color-conversion rounding between OpenH264's built-in converter and
  FFmpeg swscale (decoded YUV parity itself is reported by other helpers'
  hook-probe tests); no frame is misplaced or stale — the displayed sequence
  is exact 0..N-1 for all five movies.

### 5. Integration state of the branch (review notes for owner a44)

- Merge/cherry-pick resolutions on `agent-48/help-fix05` relative to owner
  `58eb89f8`:
  - kept a43's path-based `src/video/mp4_movie_audio_source.{h,cpp}` +
    `tests/video/mp4_movie_audio_source_tests.cpp` (target
    `dg_movie_audio_source_tests`), superseding owner `58eb89f8`'s duplicate
    demux-borrowing adapter and `tests/video/movie_audio_source_tests.cpp`;
  - kept owner `58eb89f8` `src/video/aac_decoder.{h,cpp}` rewrite;
  - root `CMakeLists.txt`: single `dg_movie_audio_source_tests` entry plus
    `dg_movie_audio_playback_tests`; `tests/video/CMakeLists.txt` uses
    `mp4_movie_audio_source_tests.cpp`.
- Integration suites re-run on this tree
  (`work/fix05-a48-build`, logs in
  `reports/evidence/fix05/agent48/integration_*.txt`): see Verification table.
- `dg_fix05_av_parity_tests` skips cleanly (returns 0, prints `skipped`) when
  the OpenH264 hook is not compiled or `DG_VIDEO_ORIGINAL_DIR` is unset, so
  default CTest on hosts without originals stays green; with the env set and
  no `DG_FIX05_AV_PARITY_DIR` it runs all non-golden checks.
- No production source file was modified by this slice; the top commit only
  adds the harness, its CMake target, the orchestrator, evidence and this
  report.

## Changes

Files added/modified by this slice's commit on top of `06743460`:

- `tests/ps4_app/fix05_av_parity_tests.cpp` (new, 49,386 B, 844 runtime
  checks): 5 direct cases (3 logos, movie0, no-audio cut-in) + 1 boot-slice
  case; asserts manifest validation (85 videos), service/player/presenter/
  clock/feeder/golden stats, full-res hook frame anchors/PSNR, PCM SNR/tail,
  displayed sequence, aspect-fit rect, surface probes, lifecycle/cleanup.
- `tests/ps4_app/CMakeLists.txt`: add `dg_fix05_av_parity_tests` executable
  (links `dg_ps4_app dg_ui dg_render dg_video_runtime dg_warnings`,
  `-Wall -Wextra -Wpedantic -Werror`, `CXX_EXTENSIONS OFF`,
  `DG_BOOT_LOGO_TEST_REPO_ROOT` define) and `add_test` when not PS4.
- `tools/video/fix05_agent48_av_parity.py` (new, 37,447 B): deterministic
  orchestrator (originals sha256/ffprobe/frame count → PCM goldens ─ RGBA
  goldens → run test → parse → 231 contract checks → JSON evidence).
- `reports/evidence/fix05/agent48/av_parity.json` (82,573 B, sha256
  `e38a4a79b5c4cffae2eac89a3df885b6d13a1351226236b32105462ab6e35223`) and
  `av_parity_console.txt` (3,014 B, sha256
  `b3c37f651adee020c3c40c60223865521b4059e6dd694f8744b2fad983f2a812`).
- `reports/evidence/fix05/agent48/integration_*.txt`: the 7 integration test
  logs from the merged tree (source, playback, boot-logo-present,
  movie-audio, movie-audio-runtime, video-ps4, video).
- `reports/helpers/fix05-agent-48.md` (this report).

Earlier commits already on the branch (peer integration, not new work by this
helper, listed for branch topology):

- `9bf32356` a50 D6 AAC Orbis build closure (picked up via merge)
- `481981cc` a34 helper (open/seek error + 85-movie source oracle/seek sweep)
- `2bea8e6b` merge `origin/agent-50/help-fix05`
- `2fbdd20a` a33 helper (boot-logo presentation fix + review test + parity)
- `06743460` a43 helper (production movie audio path + tests)

No original media, binaries, or secrets are committed.

## Verification

Environment: Windows host, MinGW g++ 14.2.0 (`C:/mingw64/bin/g++.exe`),
CMake 3.31.6, Ninja 1.13.2, Release, Python 3.12.10, FFmpeg/ffprobe
`9.1-essentials_build-www.gyan.dev`. Build config:
`C:\dgps4-a48\work\fix05-a48-build` with `DG_BUILD_TESTS=ON`,
`DG_VIDEO_ENABLE_OPENH264=ON`, `DG_VIDEO_ENABLE_AAC=ON`,
`DG_OPENH264_INCLUDE_DIR=.../openh264-652bdb77.../codec/api/wels`,
`DG_OPENH264_LIBRARY=.../hostlibs/openh264/libdg_openh264.a`
(624,284 B, sha256 `00fd18593a951dd62ed62005c4ed98f235ce972c6cbd62f8693ebed46f015a44`),
`DG_AAC_INCLUDE_DIR=.../fdk-aac-2.0.3`, `DG_AAC_LIBRARY=.../hostlibs/aac/libdg_aac.a`
(1,287,050 B, sha256 `f82d687d633f99254b88c990d26c71003f417ea509eb29ffd81411b2fa55f31c`).
No FFmpeg development libraries are present, so the OpenH264 hook is the
compiled decode backend (`service.player().backendName() ==
"ps4-openh264-software-decode"`, asserted).

Commands:

```powershell
cmake --build C:\dgps4-a48\work\fix05-a48-build --target dg_fix05_av_parity_tests -j 8
# -> Linking CXX executable bin\dg_fix05_av_parity_tests.exe

cd C:\dgps4-a48\work\fix05-owner
python tools\video\fix05_agent48_av_parity.py `
  --originals C:\dgps4-cache\tools\orig_movies `
  --test-exe C:\dgps4-a48\work\fix05-a48-build\bin\dg_fix05_av_parity_tests.exe `
  --parity-dir C:\dgps4-a48\work\fix05-a48-parity `
  --json reports\evidence\fix05\agent48\av_parity.json `
  --ffmpeg C:\dgps4-cache\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe `
  --ffprobe C:\dgps4-cache\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffprobe.exe `
  --timeout 1800
```

Output (exit 0, `reports/evidence/fix05/agent48/av_parity_console.txt`):

```
[boot_logo_en] presented=973 dropped=0 ticks=2433 audio_updates=2433 mid_frame=480 mid_nonblack=2304 final_nonblack=0
[pcm boot_logo_en] compared=1946000 max_diff_lsb=3.9995 mean_abs_lsb=0.3309 snr_db=87.09 tail=368 tail_all_zero=1
...
checks: 231/231 passed, 0 failed
```

JSON evidence summary: test `returncode=0`, `elapsed_seconds=167.481`,
`parsed.summary = {"status":"PASS","checks":844,"failures":0}`, orchestrator
`passed_checks=231`, `total_checks=231`, `failures=0`; PCM extractor exit 0
with manifest `failures=0`; 5 originals with matching sha256/ffprobe/decoded
frame counts; 5 PCM goldens (4 files + no-audio assertion); 17 RGBA golden
frames.

Integration suites on the merged tree (same build dir, run at integrated tree
`06743460`; production sources unchanged by this slice — only the new test
file/target was added afterwards; logs copied into evidence):

| binary | result |
|---|---|
| `dg_movie_audio_source_tests.exe` | `checks=13316 failures=0`; `mp4_movie_audio_source_originals: movies=85 withAudio=84 withoutAudio=1 logos=3 totalFrames=16916800 totalAUs=16642 tailZeroFrames=0 seekComparisons=333 elapsed=3.95995s logoPcmSha256=ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc`; prepared skipped (`DG_VIDEO_MOVIE_DIR` unset) |
| `dg_movie_audio_playback_tests.exe` | `checks=9721 failures=0`; `playback_originals: logo frames=1946000 grains=7602 sha256=ca3949c3…`; prepared skipped |
| `dg_ps4_boot_logo_present_tests.exe` | `PASS checks=126`; fake `boot_ticks=109 uploads=10 presents=60 movie_draws=60`; real-logo `backend=ps4-openh264-software-decode video=1920x1080 fps=24 frames=973 duration=40.5417 boot_ticks=2482 uploads=962 presents=2433 movie_draws=2433 movie_skips=0 texture_creates=1 texture_updates=961 texture_destroys=1 closed=1 presentation_ticks=2433 presented_ticks=2433 service_frames=962 service_dropped=11 service_last_frame=972 wall_updates=2402 audio_updates=31 fallback_updates=0 ends=1 elapsed_ms=50155`; `final_nonblack_pixels=0/2304` (wall fallback because the test feeds no audio; see Findings §1) |
| `dg_movie_audio_tests.exe` | `PASS 2755 checks, 0 failures`; `[avsync] ticks=2433 updates=2433 audio_driven=2433 wall_driven=0 fallback=0 stall_fallbacks=0 frames_presented=973 max_drift_s=0.006000 clock_s=40.544000 pcm_frames=1946000` |
| `dg_movie_audio_runtime_tests.exe` | `PASS 35 checks, 0 failures`; `runtime pipeline: blocks=7602 frames=1946112 pcm_frames=1946000 clock_s=40.544000 telemetry.callbacks=7607 pcm_mismatches=0` |
| `dg_video_ps4_tests.exe` | `PASS 4837 checks` |
| `dg_video_tests.exe` | `PASS: 1117 checks` |

Reproduce from a clean host: ensure originals are extracted
(`python bin\ps4-fetch.py ensure`, originals under
`C:\dgps4-cache\tools\orig_movies\PUKEY_GODDESS_SHOT_TRICK\Content\Bacchus\Movie\`),
build `dg_fix05_av_parity_tests` with `DG_VIDEO_ENABLE_OPENH264=ON` (host
OpenH264 static lib) and `DG_VIDEO_ENABLE_AAC=ON` (host FDK-AAC static lib),
then run the orchestrator command above; it regenerates PCM/RGBA goldens under
`--parity-dir` (use `--skip-extract` to reuse them) and fails non-zero if any
of the 231 checks fails.

## Handoff / Next steps

- **Owner a44 (integration):** this slice is self-contained in the top commit
  on `agent-48/help-fix05` (`tests/ps4_app/fix05_av_parity_tests.cpp`,
  `tests/ps4_app/CMakeLists.txt`, `tools/video/fix05_agent48_av_parity.py`,
  `reports/evidence/fix05/agent48/*`, this report). Cherry-pick it onto the
  current fix05 tip (or copy those files and append the CMake target block);
  the only likely conflict is `tests/ps4_app/CMakeLists.txt` if other helper
  test targets were added nearby. The earlier branch commits (`9bf32356`,
  `481981cc`, `2fbdd20a`, `06743460`) are peer integrations already covered by
  a2/owner's candidate and do not need a second merge.
- **Residual gap closed:** a33 F2 / a2's "boot-logo suite dropped 11/973
  frames under wall clock" is closed on host when the audio callback budget
  is fed during the boot tick (973/0, 2433 audio-driven updates, 0 wall
  fallback). a33's suite intentionally feeds no audio and keeps its 962/11
  wall-fallback observation; keep both for coverage.
- **Not covered by this slice (honest gaps):**
  - Only 5 representative movies run through the full
    `VideoService` + `Ps4VideoPresentation` + audio-clock harness here; all 85
    originals are covered at source/playback level by a34/a43 tests
    (`movies=85 withAudio=84 withoutAudio=1`, 16,916,800 frames, 16,642 AUs,
    333 seek comparisons).
  - Prepared-pack `movie_XX.mp4` (720p remux) playback parity was not run here
    (`DG_VIDEO_MOVIE_DIR` unset; a43 round 2 covers prepared head-trim/pack
    parity separately).
  - Original Windows exe runtime behavior (ElectraPlayer/UMG movie host) was
    not re-probed in this slice; format/frame semantics come from a33/a43
    original-media evidence and ffprobe/FFmpeg oracle checks above.
  - **PS4 console hardware is PENDING:** Orbis ELF build/closure, GNM
    scanout, VideoOut presentation and sceAudioOut callback playback on a
    real console are not verified here (host OpenH264 + FDK-AAC + software
    renderer only). Orbis build closure is covered by a2/a21/a50/a53.
- **No blockers** on this slice; evidence JSON and logs are committed under
  `reports/evidence/fix05/agent48/`.
