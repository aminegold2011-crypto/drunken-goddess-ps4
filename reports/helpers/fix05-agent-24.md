# fix05 — helper agent-24: full original-vs-port movie playback parity (85 originals, real port runtime on host) + owner/peer branch review

## Summary

Helper slice on `fix05` (owner a44, `agent-44/fix05` @ `58eb89f855b82ab05df3da43f07bc35754390bfb`),
branch `agent-24/help-fix05` (base `origin/main` `c51e2131`).

- **Original-vs-port parity, all 85 original movies through the real port runtime**
  (`VideoService` + `VideoPlayer` + `Ps4Decode` + `createPs4OpenH264DecodeHook`, and
  `Mp4Demuxer` -> `Mp4MovieAudioPcmSource` + FDK-AAC -> `MovieAudioGrainFeeder` ->
  `Ps4AudioOutClock`) vs FFmpeg reference decode: **2,125 checks, 0 failed, 85/85 movies OK**
  (`reports/evidence/fix05/agent24/parity_evidence.json`).
  - Video: 8,811/8,811 frames uploaded/presented in order in both production Rgba8 and
    Yuv420p modes; **8,810/8,811 YUV420p frames byte-identical to FFmpeg**; the single
    mismatch (movie 0 frame 5) is 28 differing bytes of 1,188,000 with `max_abs=1`,
    PSNR 94.407 dB (OpenH264 vs FFmpeg decoder rounding); best match against all FFmpeg
    frames is frame 5, so no frame-order bug. 254/254 sampled production RGBA frames
    match FFmpeg-YUV + the port's BT.709 converter exactly.
  - Audio: 84 tracks opened on originals (16,916,800 PCM frames total, equal to FFmpeg on
    every track); 81 silent tracks are bit-identical all-zero PCM (11,078,800 frames);
    3 logos are non-silent (3 x 1,946,000 frames): FDK vs FFmpeg `max_abs=4`,
    mean 0.3303, exact 68.1385 %, SNR 87.095 dB; the 1 no-audio movie (`movie_51`,
    `T_FAM_RULE_CUTIN.mp4`) fails closed with `movie audio: movie has no audio track`;
    `MovieAudioGrainFeeder` output equals direct FDK PCM (hash + frame count) on all 84
    tracks (66,113 grains).
- **Owner host suites on `58eb89f8`** (host build with OpenH264 + FDK-AAC enabled, real
  original fixtures): `dg_video_ps4_tests` PASS 4,837; `dg_movie_audio_source_tests` PASS
  67 (64 without PCM fixtures); `dg_movie_audio_tests` PASS 2,755 (2,623 without);
  `dg_movie_audio_runtime_tests` PASS 35; `dg_ps4_boot_logo_video_tests` PASS 168 with
  the real EN logo; `dg_ps4_video_presentation_tests` PASS 683.
- **Review of peer branches / owner gaps** (all confirmed by source inspection and/or
  `git merge-tree`):
  - **a33 F1 boot-logo never presented is real and still absent from owner `58eb89f8`**:
    owner `boot_logo_video_backend.cpp` only calls `service_->update(dt)`; `ps4_entry.cpp`
    runs `engine.start()` (which synchronously runs the 40.54 s boot logo) before
    `facade.pump()`, and `presentation->tick()` is only called from
    `ps4_runtime_ports.cpp:578` in the frame loop. `dg_ps4_boot_logo_video_tests` PASS 168
    does not catch this because it has no renderer presenter.
  - **a33 F2 / a47 D6 production movie-audio wiring + FDK-AAC PS4 closure are still
    missing in owner `58eb89f8`**: no production `submitGrain` / `MovieAudioGrainFeeder` /
    `openWithCallback` movie caller exists in `src/` (only smoke main/tests; our probe
    wires the feeder manually); `DG_VIDEO_ENABLE_AAC` defaults OFF
    (`src/video/CMakeLists.txt:65`); `build-ps4-runtime.sh` wires OpenH264 only
    (ELF checks for `ps4-openh264-software-decode`, `createPs4OpenH264DecodeHook`,
    `WelsCreateDecoder`) and neither PS4 builder references AAC/FDK (`DG_VIDEO_ENABLE_AAC`,
    `DG_AAC_LIBRARY`, `build-aac.sh`: 0 hits). Host build scripts are not the PS4 closure.
  - **a43** (`a676018f`, base `973c6bec`): 4 merge conflicts; duplicate/incompatible
    `mp4_movie_audio_source.{h,cpp}` API; its new runtime wiring
    (`src/runtime/movie_audio_playback.{h,cpp}`, `VideoServiceConfig::movieAudioEnabled`,
    `VideoService::movieAudio()`, `ps4_runtime_ports.cpp` `openWithCallback` feeder) is
    absent from owner and must be ported onto the owner adapter API.
  - **a42** (`75ef9698`, base `973c6bec`): 4 merge conflicts in `aac_decoder.{h,cpp}` and
    tests. Owner `flush()` is a validated no-op but its comment
    (`aac_decoder.cpp:448-452`) inaccurately says FDK flush is always all-zero; a42's raw
    FDK probe shows 1-2 non-zero past-duration tail blocks after 2 AUs before all-zero.
    a42 also adds public `aacFdkErrorName()`, all-33-enum/unknown tests, mono pre-decode
    info, whole-AU contract checks; owner has split-AU reassembly (`needMoreInput=true`),
    file-local `fdkErrorString`, ASC pre-decode info, precheck before FDK. Reconcile.
  - **a47** (`41ba1a66`, base `f585f5dc`): 0 merge conflicts vs owner (53 ahead / 280
    behind); its D6 report matches our closure findings.
  - **a50**: no remote branch `origin/agent-50/help-fix05` (`git fetch` rc=128
    `couldn't find remote ref`); not reviewed.
- **Console scope:** agent-24 has no Orbis toolchain/hardware. Host probe/tests validate
  source-asset decode + runtime logic on x86_64 MinGW OpenH264/FDK host builds; Orbis
  ELF linking, GNM present and `sceAudioOut` playback remain **CONSOLE-PENDING**.

## Findings

### 1. Original-vs-port parity probe (owner snapshot `58eb89f8`)

Tools: `tools/video/fix05_agent24_movie_playback_probe.cpp` (CLI modes `play`, `audio`,
`dump-frame`) and `tools/video/fix05_agent24_parity.py` (FFmpeg/ffprobe reference +
rounding-tolerance comparison + JSON evidence).

Probe facts:
- `play` mode configures `VideoServiceConfig{backend=Ps4Decode, outputFormat=Rgba8|Yuv420p,
  audioSync=None}` with manifest `owner/analysis/video/prepared_movies_manifest.json` and
  `--app0 originals_app0` whose `movies/movie_XX.mp4` are hardlinks to the 85 staged
  originals. It preloads by index key, calls `play(0.0)` and drives `update(1/fps)` to
  `Ended`, hashing every upload (SHA-256 via Windows CNG) and checking geometry/order/
  format/decode/upload error counters.
- `audio` mode opens each original `Mp4Demuxer`, uses `Mp4MovieAudioPcmSource` (FDK-AAC)
  directly and through `MovieAudioGrainFeeder` (256-frame grains, `Ps4AudioOutClock`
  anchored/playing), compared with FFmpeg `-f s16le -ac 2 -ar 48000`; logo PCM written to
  `logs/pcm/{68,69,70}.s16le`.
- `dump-frame` decodes one frame through `ps4_openh264_hook` for mismatch diagnostics.

Environment:
- g++ 14.2.0 (x86_64-posix-seh-rev2, MinGW-Builds), cmake 3.31.6, ninja 1.13.2,
  Python 3.12.10, numpy 2.6.0; FFmpeg/ffprobe `N-131233-gbb18a56c46-20261231` (agent-43
  build); deps from agent-43: `libdg_openh264.a` 624,284 B sha256
  `00fd18593a951dd62ed62005c4ed98f235ce972c6cbd62f8693ebed46f015a44`; `lib_dg_aac.a`
  1,287,050 B sha256 `1471471327449797a34acff7b5bd201167040d1372045bc9caaecdb0bfa12654`.
- Originals staged at `work/fix05_a24/originals`: **85 files, 484,012,981 B**; every file's
  sha256 equals `prepared_movies_manifest.json` `input.sha256` (85/85). Manifest sha256
  `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`.
- Probe binary: 2,592,932 B sha256
  `c24f5a648966a0e0fb763495e3c7da12e7c08c82ead2bb1b6f6c0fd28d16c8c2`;
  probe source 36,907 B sha256
  `a9a13c7e7f35ee3e6d6f972d9c5a6e3e569f19bff08be57f56d0ce06852f2e9f`;
  parity driver 30,205 B sha256
  `44e62e7c86ff4c001549e1ffca4ac3c5e41be25744f829111879b27ab8ecfee0`;
  evidence JSON 222,053 B sha256
  `213b5bdc40cb00893ee0c2481fbeb233101b3f195bd69306b70e089b12d2a5ba`.

Parity results (`logs/parity_out_v3/parity_summary.json`, committed as
`reports/evidence/fix05/agent24/parity_evidence.json`):
- `checks=2125 checks_failed=0 all_ok=true`; `movies=85 movies_ok=85`.
- Port video: 8,811 RGBA uploads and 8,811 YUV420p frames (exact original frame total);
  all 85 end `Ended`, `sequence_ok`, `format_ok`, 0 decode/upload/uploader failures.
- Per-frame YUV420p SHA-256 vs FFmpeg rawvideo `yuv420p` (every frame of all 85 movies):
  8,810 exact; 1 mismatch at movie 0 `T_EVENT_010_090.mp4` frame 5: 28/1,188,000 bytes
  differ, `max_abs=1`, mean 2.4e-05, PSNR 94.407 dB (probe `dump-frame` sha256
  `e2087d9ff95e20af8e6c8bf04584cb060760ccf831592fb95dd529bfb2691977`). Cross-check against
  all 26 FFmpeg frames of movie 0: frame 5 best match (PSNR 94.407; frame 4 = 59.131,
  frame 6 = 17.987) — alignment/order is correct, difference is H.264 decoder rounding
  between OpenH264 and FFmpeg.
- RGBA (production default) sampled frames 0, mid, last-1 of every movie: 254/254 exact
  against an independent NumPy port of `videoFrameToRgba8` (BT.709 limited, coefficients
  `cy=76309 rv=117504 gu=-13975 gv=-34925 bu=138423 yOffset=16`) applied to the FFmpeg
  YUV reference. All 85 stream hashes are in the evidence JSON.
- Audio: 84 tracks present, 1 absent; 16,916,800 frames port == 16,916,800 FFmpeg;
  presentation frames == direct frames == FFmpeg frames on every track; feeder == direct
  (hash + frames) on all 84; 66,113 grains. 81 tracks `pcm_exact` and all-zero (peak 0,
  0 non-zero samples, 11,078,800 frames); 3 logos non-silent:
  - `movie_68/69/70` (`T_PRERENDER_OP_EN/JP/SC.mp4`): 1,902 AUs, editMediaTime=0,
    headTrim=1024, presentation=1,946,000 frames; FDK PCM sha256
    `ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc` vs FFmpeg sha256
    `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc`; `max_abs=4`,
    mean 0.3303, exact 68.1385 %, SNR 87.095 dB, peak 32768 both.
  - `movie_51` (`T_FAM_RULE_CUTIN.mp4`) has no audio; `Mp4MovieAudioPcmSource::open` fails
    closed with `movie audio: movie has no audio track`.
- Prepared pipeline (`prepared_movies_manifest.json`): actions `copy=18`,
  `remux_faststart=1`, `transcode=66`; all derivatives preserve `nb_frames` and `fps`;
  66 originals (2560x1440 Main@L5.0) are transcoded to 1280x720 (profile/level L4.2 in
  output manifest), 18 copied (1920x1080 / 1320x600 / 3 logos) and 1 remuxed faststart.
  The probe staged **originals** (not the prepared 720p derivatives), so it proves the
  runtime handles the true source assets at full resolution/level on host software decode.
  The prepared 720p pack is not present on agent-24 (`C:\dgps4-cache\analysis\video_prepared`
  missing) and was not probed here; owner tests that require the prepared pack
  (`DG_VIDEO_MOVIE_DIR`, expecting 1280x720 `movie_*.mp4` and editMediaTime=1024) remain
  dependent on staging that pack. Also note e04's 2560x1440->1280x720 transcode changes
  source resolution/level for 66/85 movies; this is a pre-existing pipeline decision, not
  introduced by fix05, and should be explicitly accepted or revisited by the owner.

### 2. Owner host suite results on `58eb89f8` (host OpenH264 + FDK build)

Build cache: `DG_VIDEO_ENABLE_AAC=ON`, `DG_VIDEO_ENABLE_OPENH264=ON` with the agent-24
deps above. Logs under `work/fix05_a24/logs/`.

| suite | result | notes |
|---|---|---|
| `dg_video_ps4_tests` | PASS 4,837, rc=0 | incl. `aac-original-movies: movies=85 with_audio=84 without_audio=1 non_lc=0 failed=0 access_units=16642 pcm_frames=16916800 hash64=57d6d32059f9047e`; `original-movies: movies=85 failed_movies=0 bframe_movies=1 frames_decoded=1665 elapsed_ms=72775` |
| `dg_movie_audio_source_tests` | PASS 67, rc=0 with `DG_MOVIE_AUDIO_PCM_DIR` (64 default) | FDK vs FFmpeg `max_abs_diff=4 exact=68.14% snr_db=87.09`; logo_en 1,946,000 frames sha256 `ca3949...`; `DG_VIDEO_MOVIE_DIR` prepared-pack skip stays skipped |
| `dg_movie_audio_tests` | PASS 2,755, rc=0 with 4 FFmpeg PCM fixtures (2,623 default) | `movie_audio_real_pcm` OK; trim check; `avsync player: ticks=2433 updates=2433 audio_driven=2433 wall_driven=0 fallback=0 stall_fallbacks=0 frames_presented=973 max_drift_s=0.006 clock_s=40.544000 pcm_frames=1946000`; no-audio wall OK |
| `dg_movie_audio_runtime_tests` | PASS 35, rc=0 with `DG_MOVIE_AUDIO_PCM_DIR` | `blocks=7602 frames=1946112 pcm_frames=1946000 clock_s=40.544000 telemetry.callbacks=7607 pcm_mismatches=0` (feeder -> `Ps4AudioRuntime::openWithCallback` -> fake device -> clock) |
| `dg_ps4_boot_logo_video_tests` | PASS 168, rc=0 with `DG_FIX05_LOGO_MP4` = original EN logo | `real-logo: backend=ps4-openh264-software-decode video=1920x1080 fps=24 frames=973 duration=40.5417 boot_ticks=2482 presented=973 uploads=973 ends=1 elapsed_ms=50773 frame0_rgba_sha256=32731f4b47885d3b4f95968d17193edda666ec8567b95fa53b07fed603ceb2df last_rgba_sha256=d7489c5f92e95426f405806b89a221d798c8dd31992b20de26caf7a97789fc99` |
| `dg_ps4_video_presentation_tests` | PASS 683, rc=0 | 0 failures |

Note: the 168-check boot-logo suite exercises the video service upload path only; it does
not create `Ps4VideoPresentation`/renderer surfaces or `Ps4AudioOutClock` audio stalls, so
its 973/973 result does **not** contradict a33's F1/F2 failures on the real presenter path.

### 3. Peer branch and owner gap review

Merge review command: `git merge-tree --write-tree 58eb89f8 origin/agent-<N>/help-fix05`
(detached worktree `work/fix05_a24/owner`, logs `work/fix05_a24/logs/review_branches.txt`).

- **a33 / `d78ed761` (`base=a520f1f1`, ahead 5, behind owner 9, 8 conflicts):**
  - F1 confirmed present in owner: `src/ps4_app/boot_logo_video_backend.cpp` `update()` only
    calls `(void)service_->update(dt)`; `runtime_engine.cpp:694` constructs the backend
    with 2 arguments; `ps4_entry.cpp:516-553` sets `shared_video_service` and calls
    `engine.start()` before `facade.pump(ports, options.max_frames)`; `presentation->tick`
    appears only at `ps4_runtime_ports.cpp:578` (frame loop). The entire boot slice, incl.
    the 40.5417 s logo, completes inside `engine.start()` (after `facade.start()` has
    prepared the ports) before any presentation tick; a13's/owner's test uses a recording
    uploader without a presenter.
    a33's report measured on base `7893746a`: `presents=0 movie_draws=0`, 7/104 failures;
    a33 fix passes 126/126 with real 973-frame logos presented 2,433 times.
  - Conflicts to resolve if integrating: add/add `boot_logo_video_backend.{h,cpp}`;
    content `ps4_entry.cpp`, `ps4_runtime_ports.{h,cpp}`, `runtime_engine.{h,cpp}`,
    `tests/ps4_app/CMakeLists.txt`. Take a33's `TickFn`/`shared_video_tick`/`tickBootVideo`
    plus its regression test, keeping owner changes in those files (shared service,
    boot-slice/other fix05 updates).
  - F2 confirmed present in owner: `makePs4VideoServiceConfig` sets
    `AudioSyncMode::Ps4AudioOutClock`; there is no production call to `submitGrain` /
    `MovieAudioGrainFeeder` / `MovieAudioRuntimeCallback` / `openWithCallback` for movies
    outside tests and `src/render/ps4/ps4_video_smoke_main.cpp:443`. a33 reports real-logo
    presenter path `framesPresented=962 framesDropped=11` (vs 973/0 with `AudioSyncMode::None`).
- **a43 / `a676018f` (`base=973c6bec`, ahead 1, behind 1, 4 conflicts):** add/add
  `src/video/mp4_movie_audio_source.{cpp,h}`, content `CMakeLists.txt`,
  `tests/video/CMakeLists.txt`. The two adapters have incompatible APIs:
  a43 has `open(const std::string&, ...)`, `info()`, `seekTo`, `tailZeroFrames`,
  `accessUnitsDecoded`, `decodeErrors`, `seeks`, `failed()`; owner has
  `open(const Mp4Demuxer&, ...)`, `sampleRate()`, `channels()`, `frameSize()`,
  `outputDelay()`, `headTrimFrames()`, `totalPresentationFrames()`, `accessUnitCount()`,
  `stats()`, `lastError()`. a43 also adds `src/runtime/movie_audio_playback.{h,cpp}` (156
  + 143 lines), `VideoServiceConfig::movieAudioEnabled`, `VideoService::movieAudio()`
  (+117 lines in `video_service.cpp`), and `ps4_runtime_ports.cpp` (+74 lines:
  `openWithCallback`/`audioRenderCallback`/`mixMovieAudio`/`movieAudioEnabled =
  enable_audio`) with a 1,211-line runtime test; none of that wiring exists in owner
  `58eb89f8`. Port a43's runtime wiring/tests onto the owner adapter (or explicitly pick
  one API) when integrating; do not merge the duplicate adapter add/add blindly.
- **a42 / `75ef9698` (`base=973c6bec`, ahead 1, behind 1, 4 conflicts):**
  `src/video/aac_decoder.{cpp,h}`, `tests/video/aac_decode_tests.cpp`,
  `tests/video/ps4_test_main.cpp`. Both branches independently modified the wrapper from
  the same base. Owner `58eb89f8` has file-local `fdkErrorString` covering all 33 codes,
  ASC pre-decode info, precheck `frameSize > maxFramesPerChannel` before FDK, and
  split-AU pending+`replayHistory` reassembly with `needMoreInput=true`. a42 exposes
  public `aacFdkErrorName()`, whole-AU-only contract (`needMoreInput=false`, reopen after
  failure), all-33-enum + unknown-code tests, mono pre-decode info, flush bad-arg checks.
  Owner `flush()` (lines 448-452) is a validated no-op (`framesWritten=0`, false on
  closed/null/zero); its comment claims AACDEC_FLUSH is always all-zero "verified 64/64
  calls", but a42's raw FDK probe shows 1-2 non-zero tail blocks after 2 AUs before all-zero
  (the 1902-AU logo's final AUs are silent, so 4 flush calls are zero there). Correct the
  comment/contract and keep owner split-AU safety while adopting a42's tests/coverage.
- **a47 / `41ba1a66` (`base=f585f5dc`, ahead 53, behind 280, 0 conflicts):** merge-tree
  clean vs owner; report D6 confirms PS4 builders/workflow do not fetch/build/enable/link
  FDK-AAC and `DG_VIDEO_ENABLE_AAC` defaults OFF.
- **a50:** no `origin/agent-50/help-fix05` ref; `git fetch origin agent-50/help-fix05`
  failed rc=128 (`couldn't find remote ref`). Nothing to merge/review yet.
- **PS4 closure gap (owner `58eb89f8`):** `src/video/CMakeLists.txt:65` option
  `DG_VIDEO_ENABLE_AAC` default OFF; `scripts/ps4/ci/build-ps4-runtime.sh` only builds/links
  OpenH264 (`DG_VIDEO_ENABLE_OPENH264=ON`, lines 223-256/304-306, ELF symbol greps for
  `ps4-openh264-software-decode` at 385, `createPs4OpenH264DecodeHook` at 388,
  `WelsCreateDecoder` at 395); `build-ps4-full-package.sh` has 0 AAC/FDK references;
  google-grep of `.github/workflows` + those scripts for `DG_VIDEO_ENABLE_AAC`,
  `DG_AAC_LIBRARY`, `libdg_aac`, `build-aac` returns nothing. Therefore the current PS4
  ELF links the real video decoder but not FDK-AAC/movie audio; a42/a43/a50 work must close
  this (build `libdg_aac.a` Orbis via `scripts/ps4/ci/build-aac.sh --variant orbis` or
  equivalent, pass `-DDG_VIDEO_ENABLE_AAC=ON -DDG_AAC_INCLUDE_DIR=... -DDG_AAC_LIBRARY=...`,
  add an ELF symbol check, add a production feeder caller + enable audio in PS4 runtime).
  Host evidence cannot and does not prove this closure.

## Changes

| file | change |
|---|---|
| `tools/video/fix05_agent24_movie_playback_probe.cpp` | New host CLI probe (36,907 B): `play` drives all movies through `VideoService` (`Ps4Decode` + OpenH264 hook) in Rgba8/Yuv420p and hashes every upload; `audio` drives `Mp4Demuxer` -> `Mp4MovieAudioPcmSource` -> `MovieAudioGrainFeeder` -> `Ps4AudioOutClock`, dumping non-silent PCM; `dump-frame` writes raw frame bytes for mismatch diagnostics. |
| `tools/video/fix05_agent24_parity.py` | New deterministic parity driver (30,205 B): reads probe JSONs, runs ffprobe/FFmpeg reference on all originals, compares container/geometry/fps/frame count/duration, per-frame YUV420p hashes (with dumped-frame tolerance only for sparse <=1 LSB decoder rounding, PSNR>=80 dB), sampled production RGBA vs NumPy port converter, audio frame/PCM/peak/feeder/clock parity, staged-original sha256 vs manifest, and prepared derivative timeline/actions; emits JSON summary. |
| `reports/evidence/fix05/agent24/parity_evidence.json` | Compact evidence (222,053 B): all 85 movies with port/FFmpeg hashes, per-frame mismatch detail, RGBA samples, audio hashes/counts, prepared actions/dims, tool hashes, full summary. |
| `reports/helpers/fix05-agent-24.md` | This report. No product code modified by this helper slice. |

## Verification

Commands run from `C:\dgps4-a24\work\fix05_a24` unless noted (PowerShell; `$env:PATH` has
MinGW `C:\mingw64\bin`; `DG_VIDEO_ORIGINAL_DIR=C:\dgps4-a24\work\fix05_a24\originals`):

```powershell
# Probe build (owner host libs from work/fix05_a24/build_owner, deps from agent-43)
g++ -std=c++20 -O2 -DDG_PLATFORM_WINDOWS=1 -DDG_PLATFORM_LINUX=0 -DDG_PLATFORM_PS4=0 `
  -I owner/src -I owner/src/audio/include -I owner/src/avsync -I owner/src/video `
  -I owner/src/render -I owner/src/platform -I owner/src/text `
  C:\dgps4-a24\repo\tools\video\fix05_agent24_movie_playback_probe.cpp `
  build_owner/lib/libdg_video_runtime.a build_owner/lib/libdg_avsync.a `
  build_owner/lib/libdg_video.a build_owner/lib/libdg_render.a build_owner/lib/libdg_text.a `
  build_owner/lib/libdg_audio.a build_owner/lib/libdg_platform.a build_owner/lib/libdg_core_state.a `
  build_owner/lib/libdg_video.a deps/openh264/libdg_openh264.a deps/fdk/lib_dg_aac.a `
  -lwinmm -luser32 -lbcrypt -o bin/fix05_agent24_probe.exe

# 85-movie probe runs (staged originals; manifest for catalog key ordering)
.\bin\fix05_agent24_probe.exe play --list movies.tsv --app0 originals_app0 `
  --manifest owner\analysis\video\prepared_movies_manifest.json --format rgba --movies all --out logs\probe_rgba.json
.\bin\fix05_agent24_probe.exe play --list movies.tsv --app0 originals_app0 `
  --manifest owner\analysis\video\prepared_movies_manifest.json --format yuv420p --movies all --out logs\probe_yuv.json
.\bin\fix05_agent24_probe.exe audio --list movies.tsv --originals originals `
  --pcm-dir logs\pcm --movies all --out logs\probe_audio.json
# results: play rgba -> selected=85 ok=85 failed=0 uploads=8811 expected=8811;
#          play yuv  -> selected=85 ok=85 failed=0 uploads=8811 expected=8811;
#          audio     -> selected=85 ok=85 failed=0 audio_present=84 audio_absent=1
#                       total_direct_frames=16916800 total_grains=66113

python C:\dgps4-a24\repo\tools\video\fix05_agent24_parity.py `
  --probe .\bin\fix05_agent24_probe.exe `
  --manifest owner\analysis\video\prepared_movies_manifest.json `
  --movies-tsv movies.tsv --originals originals --work logs `
  --ffmpeg .\bin\ffmpeg.exe --ffprobe .\bin\ffprobe.exe --out-dir logs\parity_out_v3
# rc=0, elapsed=2m14.7s:
# {"checks": 2125, "checks_failed": 0, "all_ok": true,
#  "totals": {"movies": 85, "movies_ok": 85, "port_rgba_uploads": 8811,
#    "port_yuv_frames": 8811, "ref_yuv_frames": 8811, "yuv_exact_frames": 8810,
#    "yuv_mismatch_frames": 1, "yuv_rounding_tolerated_frames": 1,
#    "rgba_sampled_frames": 254, "rgba_sampled_exact": 254, "audio_tracks": 84,
#    "audio_silent_exact": 81, "audio_nonsilent": 3, "audio_absent": 1,
#    "audio_frames_port": 16916800, "audio_frames_ref": 16916800,
#    "prepared_input_sha_matches": 85, "prepared_transcoded": 66}}

# Movie-0 frame-5 mismatch alignment check (dump-frame vs all 26 FFmpeg frames)
python movie0_frame5_order.py
# dump-frame rc 0 sha256 e2087d9f...; best match ffmpeg_frame=5 max_abs=1
# differing_bytes=28 psnr_db=94.407 (frame4 59.131, frame6 17.987)

# Owner host tests on 58eb89f8 (work/fix05_a24/build_owner/bin)
# FFmpeg PCM fixtures for logo_en/jp/sc + movie0 generated into logs/pcm_ffmpeg
#   (logo sha256 4a828b2f... 7,784,000 B each; movie0 sha256 6c723ebf... 208,000 B)
$env:DG_MOVIE_AUDIO_PCM_DIR="C:\dgps4-a24\work\fix05_a24\logs\pcm_ffmpeg"
$env:DG_FIX05_LOGO_MP4="C:\dgps4-a24\work\fix05_a24\originals\PUKEY_GODDESS_SHOT_TRICK\Content\Bacchus\Movie\Logo\T_PRERENDER_OP_EN.mp4"
.\build_owner\bin\dg_video_ps4_tests.exe            # PASS 4837 checks (original movies + aac 85 originals)
.\build_owner\bin\dg_movie_audio_source_tests.exe   # PASS 67 checks, 0 failures
.\build_owner\bin\dg_movie_audio_tests.exe          # PASS 2755 checks, 0 failures
.\build_owner\bin\dg_movie_audio_runtime_tests.exe  # PASS 35 checks, 0 failures
.\build_owner\bin\dg_ps4_boot_logo_video_tests.exe  # PASS 168 checks (real logo 973 frames)
.\build_owner\bin\dg_ps4_video_presentation_tests.exe # PASS 683 checks, 0 failures

# Peer merge review
cd owner; git merge-tree --write-tree 58eb89f8 origin/agent-43/help-fix05  # 4 conflicts
git merge-tree --write-tree 58eb89f8 origin/agent-42/help-fix05  # 4 conflicts
git merge-tree --write-tree 58eb89f8 origin/agent-33/help-fix05  # 8 conflicts
git merge-tree --write-tree 58eb89f8 origin/agent-47/help-fix05  # 0 conflicts
git fetch origin agent-50/help-fix05  # rc=128 couldn't find remote ref
```

Original-file hashes spot-checked: `T_PRERENDER_OP_EN.mp4` sha256
`3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423` (83,715,183 B);
`T_EVENT_010_090.mp4` sha256
`6a3a400293abac597c005ab48116e9380af06002ffadc2f872a149e7b6a6e68d` (1,265,876 B).
Original 85 files hash-verified against manifest `input.sha256` (85/85).

## Handoff / Next steps

1. **Owner integration (audio):** port a43's runtime wiring (`movie_audio_playback.{h,cpp}`,
   `VideoServiceConfig::movieAudioEnabled`, `VideoService::movieAudio()`,
   `ps4_runtime_ports.cpp` `openWithCallback`/`audioRenderCallback`/`mixMovieAudio`) onto
   the owner adapter API (`Mp4MovieAudioPcmSource::open(const Mp4Demuxer&, ...)`); do not
   merge the duplicate a43 adapter add/add wholesale. Wire a production
   `MovieAudioGrainFeeder`/`MovieAudioRuntimeCallback` caller into the `Ps4AudioOutClock`
   path and verify on the presenter path that the real logo reaches 973/973 presented with
   zero drops (a33's F2 test).
2. **Owner integration (boot logo presentation):** integrate a33's `TickFn`/`shared_video_tick`
   /`tickBootVideo`/`ps4_entry.cpp` wiring + `dg_ps4_boot_logo_present_tests` (resolving the
   8 conflicts in `boot_logo_video_backend.{h,cpp}`, `ps4_entry.cpp`,
   `ps4_runtime_ports.{h,cpp}`, `runtime_engine.{h,cpp}`, `tests/ps4_app/CMakeLists.txt`).
   Confirm the boot logo is actually drawn via `Ps4VideoPresenter`/renderer during
   `engine.start()` and its final frame is cleared before title.
3. **Reconcile a42 vs owner `aac_decoder`:** keep owner split-AU safety/precheck/ASC info,
   adopt public `aacFdkErrorName()` + all-33-enum/unknown tests + mono pre-decode info +
   flush bad-arg checks; correct the `flush()` comment to "1-2 non-zero tail blocks then
   all-zero" per a42's FDK probe. Re-run `dg_video_ps4_tests` on originals.
4. **Close PS4 build/runtime closure (a50/a42/a43/owner):** make `build-ps4-runtime.sh` /
   `build-ps4-full-package.sh` fetch/build Orbis `libdg_aac.a` (`build-aac.sh --variant
   orbis`), pass `DG_VIDEO_ENABLE_AAC=ON`, `DG_AAC_INCLUDE_DIR`, `DG_AAC_LIBRARY`, add an
   ELF symbol closure check for FDK-AAC (`aacDecoder_Open`/`aacDecoder_DecodeFrame` or
   equivalent), and confirm `movieAudioEnabled`/audio callback is enabled in the PS4 entry
   flow. Re-check the release candidate ELF for both OpenH264 and FDK symbols.
5. **Prepared uniform720 pack validation:** owner tests expecting prepared `movie_*.mp4`
   at 1280x720 with `elst editMediaTime=1024` (`DG_VIDEO_MOVIE_DIR`) were skipped on
   agent-24 because the prepared pack is not present locally. On a host with the prepared
   pack staged, run `DG_VIDEO_MOVIE_DIR=<prepared>/movies dg_video_ps4_tests.exe` and
   `dg_movie_audio_source_tests.exe`; also decide/record acceptance of e04's 66-movie
   2560x1440 -> 1280x720 transcode vs strict "same original assets" policy.
6. **Final-tip parity rerun:** once a43/a42/a33 changes are merged into the owner branch,
   rerun the probe + parity driver against the new owner tip (same commands above; swap
   `owner` worktree/libs/manifest) to confirm no regression from integration.
7. **Console:** build the Orbis ELF and run on PS4 hardware to verify OpenH264 Orbis
   archive, GNM upload/present, `sceAudioOut` callback grain playback and A/V sync — all
   **CONSOLE-PENDING** on agent-24 (no Orbis toolchain or PS4 here).
