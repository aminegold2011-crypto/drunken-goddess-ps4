# fix05 — helper agent-43: production movie audio path (Mp4MovieAudioPcmSource + MovieAudioPlayback -> VideoService / Ps4AudioOutClock -> Ps4AudioRuntime callback)

## Summary

Delivered the missing **production wiring** between the already-delivered
fix05 pieces and the running game on branch `agent-43/help-fix05`
(base owner snapshot `a44/agent-44/fix05` =
`973c6bec9ba8dea569897a281d7eae4195a7c1d0`, superset of `p95` `a520f1f1`):

1. **`Mp4MovieAudioPcmSource`** (`src/video/mp4_movie_audio_source.{h,cpp}`) —
   a real `MovieAudioPcmSource` over `Mp4Demuxer` + `AacDecoder` (FDK-AAC).
   Presents the movie timeline directly: skips
   `outputDelay (1024) + max(0, audio().editMediaTime)` = 1024 on originals
   and 2048 on the prepared uniform720 pack, zero-pads to the declared track
   presentation duration, and implements sample-accurate `seekTo()` by
   decoding two warm-up AUs before the target block. Fail-closed on
   no-audio / non-AAC-LC / channel!=2 / rate!=48000 / empty ASC / decoder
   error / AAC not compiled; never calls `AacDecoder::flush()` (a47 D4).
2. **`MovieAudioPlayback` + `mixMovieAudio`**
   (`src/runtime/movie_audio_playback.{h,cpp}`) — owns the PCM source and a
   `MovieAudioGrainFeeder` (48 kHz stereo, 256-frame grains,
   `primingTrimFrames = 0`). `renderFloat()` is the audio-thread entry:
   silence with no PCM consumed while the clock is unavailable or a grain is
   paused, otherwise feeder-rendered float PCM submitted to
   `Ps4AudioOutClock::submitGrain` through the feeder's existing contract.
   `mixMovieAudio()` sums decoded movie PCM into an interleaved stereo mixer
   buffer in 256-frame chunks and clamps to [-1, 1].
3. **`VideoService` integration** (`src/runtime/video_service.{h,cpp}`) —
   `VideoServiceConfig::movieAudioEnabled` (default `false`, existing tests
   unchanged) requiring `AudioSyncMode::Ps4AudioOutClock`; fail-closed
   `prepare()` during preload when the manifest entry declares audio;
   lifecycle hooks: `play()` from `Ready`/`Ended` (`start()`, not on
   `Paused` resume), `seek()` (source seek before `player_.seek()` clock
   `onSeek`, then `clearRepayment()`), loop wrap in `update()`
   (`start(0.0)`), `stop()`/destructor (`stop()` before `player_.close()`),
   `statsReport()` `movie_audio.*` counters.
4. **PS4 runtime audio callback** (`src/ps4_app/ps4_runtime_ports.cpp`) —
   `Ps4AudioRuntime::openWithMixer()` replaced by `openWithCallback()` with
   a static `Impl::audioRenderCallback` that renders `Mixer::renderFloat`
   then `mixMovieAudio` (clamped). `video_config.movieAudioEnabled =
   impl_->config.enable_audio`; `&video->movieAudio()` is published through
   an atomic after the `VideoService` exists and cleared (release) before
   `audio->stop()` joins the audio thread in `shutdownTitle()`, before the
   `VideoService` is destroyed. This covers the shared `VideoService` used
   by `RuntimeEngine`/`VideoServiceBootLogoBackend` (a13 P01-D wiring).

Verified on host against the real shipping originals, the prepared
uniform720 pack, and the owner/a10 test suites: root build configure + build
OK, `ctest -R movie_audio` 4/4 pass, plus all neighbouring suites pass. The
PS4-only translation unit (`ps4_runtime_ports.cpp`, `#if DG_TARGET_PS4`) is
**not compiled or executed here** (no Orbis SDK/console) — console
verification of the callback/GNM/AudioOut path is explicitly PENDING (see
Handoff).

## Findings

- **Original audio timeline (re-verified on all 85 originals):** 84 movies
  carry AAC-LC 48 kHz stereo (`ASC 1190`), 16,642 access units, 16,916,800
  presented PCM frames, **0** tail-padded frames; 1 movie
  (`T_FAM_RULE_CUTIN.mp4`, movie51) has no audio track. Every original has
  edit-list `media_time = 1024`; the decoder emits a 1024-frame
  `outputDelay`, so the total head trim is 2048 frames for prepared files
  (both values are added by `Mp4MovieAudioPcmSource`), 1024 for originals
  (edit list absent/0).
- **Prepared uniform720 pack:** `movie_00.mp4` 52,000 frames (800 tail-zero
  frames), `movie_01.mp4` 112,000 (384), `movie_68.mp4` 1,946,000 (400).
  All three carry the `media_time=1024` edit list on top of the 1024-frame
  encoder delay, hence `editMediaTime == 1024` and
  `headTrimFrames == 2048`. The feeder must not trim again
  (`primingTrimFrames=0`); the playback tests prove no double trim by
  matching the source FNV anchors.
- **FDK-AAC vs FFmpeg decoder PCM (observed, important for parity
  tolerances):** both decode the boot logo to exactly 1,946,000 frames with
  identical edit-list trimming, but samples differ slightly:
  FDK-AAC sha256 `ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc`;
  FFmpeg 9.1 golden `logo_en.s16le` sha256
  `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc`.
  Independent dump comparison (`tmp_probe`, not committed): 1,240,050 of
  3,892,000 samples differ, **max abs delta 4 LSB** out of 32768, mean abs
  delta 1.04 LSB on differing samples, 0 differences in the first 2048
  frames (2048–48,000: max 2 LSB). `movie0` (`T_EVENT_010_090.mp4`, 52,000
  frames) is **byte-identical** between FDK and FFmpeg
  (`6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c`).
  Audio parity against FFmpeg should therefore be judged on frame count,
  timeline and <=4 LSB sample tolerance for long tracks, not byte equality.
- **Localization logos:** FFmpeg PCM for `T_PRERENDER_OP_EN/JP/SC.mp4` is
  identical (`4a828b2f...`, 7,784,000 bytes each), matching the owner/a10
  suite expectation; the JP/SC golden fixtures were generated for this
  verification (not committed).
- **Seek/gating/loop semantics proven with real media:**
  - clock unavailable (not anchored) -> `renderFloat` zero-fills and consumes
    no PCM (`framesDelivered()==0`), closing the feeder's ungated case;
  - clock anchored but paused -> feeder paused grains (zeros, clock hardware
    frames frozen, PCM cursor unchanged);
  - resume continues at the exact next frame; arbitrary non-AU-aligned seek
    times (`0.25`, `0.5+7/48000`, `1/48+0.0007`, `0.75`, `0.02083`) match the
    continuous FDK decode bit-exactly for 15 grains each;
  - underrun repayment: a 128-frame tail grain creates 128 frames of debt;
    the next full grain reports 16 frames repaid and the feeder drops 16
    frames from the following grain (verified against reference PCM);
  - loop wrap (`VideoService::update` with `loopsCrossed>0`) restarts the
    source at frame 0 while `Ps4AudioOutClock` hardware/media time stays
    monotonic; next grain equals reference frame 0;
  - video longer than audio (e1: 2.0 s fake video vs 1.0833 s AAC): PCM
    drains at 52,000 frames, remaining grains starve/zero-fill while the
    clock advances; at the video end the clock pauses and audio stops
    consuming; replay from `Ended` restarts at frame 0;
  - video shorter than audio (e3: 1.0 s vs 1.0833 s): `Ended` pauses the
    clock at the video boundary; no further PCM is consumed;
  - no-audio manifest entry (movie51): preloads without a movie source
    (clock unavailable, reason `movie has no audio track`), audio output is
    silence and `VideoPlayer` falls back to the wall clock as before.
- **Fail-closed behavior:** `movieAudioEnabled` with a non-`Ps4AudioOutClock`
  sync mode fails preload with an explicit message; a manifest entry marked
  `hasAudio=true` whose payload is garbage/missing fails preload with
  `video preload failed: movie audio: ...` and state `Error` (no silent
  fallback); GC of the partially opened player is verified
  (`MemoryFrameUploader::closedCount`).
- **PS4 runtime code review (host-uncompiled TU):**
  `openWithCallback(AudioSpec{48000,2}, AudioRenderCallback, void*, error)`
  signature, `Mixer::renderFloat(float*, size_t)` stereo contract,
  `Ps4AudioRuntime::stop()` idempotence, and thread-lifetime ordering were
  checked against `ps4_audio_runtime.hpp/.cpp`, `mixer.hpp`,
  `audio_backend.hpp`. The atomic publish happens after `VideoService`
  construction while the audio thread may already run (callback renders
  mixer-only until the pointer is set); teardown clears the atomic, joins
  via `audio->stop()`, then destroys the service, then closes audio and
  resets the mixer (pointer nulled first).
- **Residual owner/CI items (unchanged by this branch):** the owner interim
  ELF `d411aab3` still contains no AAC symbols — the FDK-AAC decoder is only
  wired in host builds here; `scripts/ps4/ci` / full-package workflow must
  pass `DG_VIDEO_ENABLE_AAC=ON` + `-DDG_AAC_INCLUDE_DIR` +
  `-DDG_AAC_LIBRARY` (a12/a53 finding). a47 D1/D3/D4 remain owner items;
  `AacDecoder::flush()` is intentionally never called.

## Changes

Base: `973c6bec9ba8dea569897a281d7eae4195a7c1d0` (owner `a44/agent-44/fix05`).
Branch: `agent-43/help-fix05`. No owner files from other agents were
modified; no original media, derived PCM, or secrets are committed.

| File | Change |
| --- | --- |
| `src/video/mp4_movie_audio_source.h/.cpp` (new, 131 + 449 lines) | `Mp4MovieAudioPcmSource` + `Mp4MovieAudioSourceInfo` over `Mp4Demuxer` + `AacDecoder`: fail-closed `open()`, `readPcm()`, `seekTo()`, `atEnd()`, `tailZeroFrames()`, `accessUnitsDecoded()`, `decodeErrors()`, `seeks()`. |
| `src/video/CMakeLists.txt` | Add `mp4_movie_audio_source.cpp` to `dg_video`. |
| `src/runtime/movie_audio_playback.h/.cpp` (new, 143 + 156 lines) | `MovieAudioPlayback` (prepare/stop/start/seek/clearRepayment/renderFloat/setClock/feeders/source/stats, 256-frame grains, primingTrimFrames=0) and `mixMovieAudio()` (chunked add + [-1,1] clamp, audio-thread safe, no allocation). |
| `src/runtime/CMakeLists.txt` | Add `movie_audio_playback.cpp` to `dg_video_runtime`. |
| `src/runtime/video_service.h` | Include `movie_audio_playback.h`; `VideoServiceConfig::movieAudioEnabled` (default false, documented); `movieAudio()` const/non-const accessors; `MovieAudioPlayback movieAudio_` member. |
| `src/runtime/video_service.cpp` | Constructor `setClock(&ps4AudioClock_)`; destructor/`stopInternal` `movieAudio_.stop()`; preload config check + fail-closed `movieAudio_.prepare()` for `hasAudio`; `play()` start/replay; `seek()` reposition + `clearRepayment()`; `update()` loop restart; `statsReport()` `movie_audio.*` lines. |
| `src/ps4_app/ps4_runtime_ports.cpp` | `<atomic>` + `runtime/movie_audio_playback.h`; `Impl::AudioCallbackState` + static `Impl::audioRenderCallback` (mixer + `mixMovieAudio`); `openWithCallback` instead of `openWithMixer`; `video_config.movieAudioEnabled = impl_->config.enable_audio`; atomic movie-audio registration + log line; shutdown detach/stop ordering; mixer pointer nulling. |
| `tests/video/mp4_movie_audio_source_tests.cpp` (new, 778 lines) + `tests/video/CMakeLists.txt` | `dg_movie_audio_source_tests`: fail-closed contract, all-85-originals probe vs continuous decode (frames/AUs/hash/seek slices), prepared pack tail-pad checks. Env-gated by `DG_VIDEO_ORIGINAL_DIR` / `DG_VIDEO_MOVIE_DIR`. |
| `tests/runtime/movie_audio_playback_tests.cpp` (new, 1211 lines) + `tests/runtime/CMakeLists.txt` | `dg_movie_audio_playback_tests`: playback contract, prepared pack FNV anchors through feeder+clock, logo full drain SHA-256 anchor, movie0 float/mix/seek/pause/loop/underrun tests, and `VideoService` lifecycle integration (e1..e5) with the real movie0 AAC payload. |
| `CMakeLists.txt` | Add `dg_movie_audio_source_tests` and `dg_movie_audio_playback_tests` to `_dg_required_targets` (inside `if(DG_BUILD_TESTS)`). |
| `reports/evidence/fix05/agent43/*.txt` | Small test logs (see Verification). |

## Verification

Toolchain: MinGW-w64 g++ 15.2.0 (`C:/mingw64/bin/g++.exe`), CMake 4.5.0,
Ninja; `DG_VIDEO_ENABLE_AAC=ON` with FDK headers
`C:/dgps4-a43/work/fix05/fdk/inc/{libAACdec,libSYS}` and
`lib_dg_aac.a`; `DG_VIDEO_ENABLE_OPENH264=OFF`, `DG_VIDEO_ENABLE_FFMPEG=OFF`
(standalone test builds); root build `DG_BUILD_TESTS=ON`.

Real media used (not committed): 85 originals from
`C:\dgps4-a43\work\fix05\media\original_movies` (extracted from
`C:\dgps4-cache\original`), prepared pack in
`C:\dgps4-a43\work\fix05\media\prepared`, FFmpeg 9.1 PCM goldens in
`C:\dgps4-a43\work\fix05\media\ffmpeg` (`logo_en/jp/sc.s16le`,
`movie0.s16le`).

Commands (from `C:\dgps4-a43\work\fix05`):

```powershell
# standalone source tests
cmake -S C:\dgps4-a43\work\fix05_a43\tests\video -B build_a43 -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_VIDEO_ENABLE_AAC=ON `
  "-DDG_AAC_INCLUDE_DIR=C:/dgps4-a43/work/fix05/fdk/inc/libAACdec;C:/dgps4-a43/work/fix05/fdk/inc/libSYS" `
  -DDG_AAC_LIBRARY=C:/dgps4-a43/work/fix05/fdk/lib_dg_aac.a -DDG_VIDEO_ENABLE_OPENH264=OFF -DDG_VIDEO_ENABLE_FFMPEG=OFF
cmake --build build_a43 --target dg_movie_audio_source_tests dg_movie_audio_tests dg_video_ps4_tests
# standalone runtime tests
cmake -S C:\dgps4-a43\work\fix05_a43\tests\runtime -B build_rt_a43 -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_VIDEO_ENABLE_AAC=ON `
  "-DDG_AAC_INCLUDE_DIR=C:/dgps4-a43/work/fix05/fdk/inc/libAACdec;C:/dgps4-a43/work/fix05/fdk/inc/libSYS" `
  -DDG_AAC_LIBRARY=C:/dgps4-a43/work/fix05/fdk/lib_dg_aac.a -DDG_VIDEO_ENABLE_OPENH264=OFF -DDG_VIDEO_ENABLE_FFMPEG=OFF
cmake --build build_rt_a43 --target dg_movie_audio_playback_tests dg_runtime_tests dg_ps4_video_presentation_tests
# full root configure + build + ctest (proves _dg_required_targets wiring)
cmake -S C:\dgps4-a43\work\fix05_a43 -B build_root_a43 -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON -DDG_VIDEO_ENABLE_AAC=ON `
  "-DDG_AAC_INCLUDE_DIR=C:/dgps4-a43/work/fix05/fdk/inc/libAACdec;C:/dgps4-a43/work/fix05/fdk/inc/libSYS" `
  -DDG_AAC_LIBRARY=C:/dgps4-a43/work/fix05/fdk/lib_dg_aac.a -DDG_VIDEO_ENABLE_OPENH264=OFF -DDG_VIDEO_ENABLE_FFMPEG=OFF
cmake --build build_root_a43 --target dg_movie_audio_playback_tests dg_movie_audio_source_tests dg_movie_audio_runtime_tests dg_movie_audio_tests
# env for the real-media runs
$env:DG_VIDEO_ORIGINAL_DIR='C:\dgps4-a43\work\fix05\media\original_movies'
$env:DG_VIDEO_MOVIE_DIR='C:\dgps4-a43\work\fix05\media\prepared'
$env:DG_MOVIE_AUDIO_PCM_DIR='C:\dgps4-a43\work\fix05\media\ffmpeg'
ctest --test-dir build_root_a43 -R "movie_audio" --output-on-failure
```

Results (logs in `reports/evidence/fix05/agent43/`):

| Test | Result |
| --- | --- |
| `dg_movie_audio_source_tests` (root & standalone, real media) | `checks=16306 failures=0`; `mp4_movie_audio_source_originals: movies=85 withAudio=84 withoutAudio=1 logos=3 totalFrames=16916800 totalAUs=16642 tailZeroFrames=0 seekComparisons=333 elapsed=3.37601s logoPcmSha256=ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc`; prepared `movie_00.mp4 frames=52000 headTrim=2048 hash=65f1b509c0659983`, `movie_01.mp4 frames=112000 hash=a2d00c698de50b83`, `movie_68.mp4 frames=1946000 hash=b0ce52ee0aa98ed8` (FNV-1a 64 over int16 LE PCM, initial `1469598103934665603`) |
| `dg_movie_audio_playback_tests` (real media) | `checks=9780 failures=0`; prepared `movie_00 pad=224 fnv=65f1b509c0659983 tailZeroFrames=800`, `movie_01 pad=128 fnv=a2d00c698de50b83 tailZeroFrames=384`, `movie_68 pad=112 fnv=b0ce52ee0aa98ed8 tailZeroFrames=400` (tailZeroFrames is cumulative; the source suite seeks before reading it, hence 1600/768 for the first two there); `playback_originals: logo frames=1946000 grains=7602 sha256=ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc`; service integration e1–e5 pass |
| `dg_movie_audio_playback_tests` (no env) | `checks=21 failures=0` (contract only, skipped lines for missing env) |
| `ctest --test-dir build_root_a43 -R movie_audio` | 4/4 passed in 4.29 s: `dg_movie_audio_tests`, `dg_movie_audio_source_tests`, `dg_movie_audio_runtime_tests`, `dg_movie_audio_playback_tests` |
| `dg_movie_audio_tests` (root, 4 FFmpeg goldens) | `PASS 2755 checks, 0 failures`; `[real] logo_en/jp/sc ... frames=1946000 ... sha256=4a828b2f...`; `movie0 ... frames=52000 ... sha256=6c723ebf...`; `[avsync] ticks=2433 audio_driven=2433 wall_driven=0 fallback=0 stall_fallbacks=0 frames_presented=973`; without env: `PASS 2623 checks, 0 failures` |
| `dg_movie_audio_runtime_tests` (owner a10, root build) | `runtime pipeline: blocks=7602 frames=1946112 pcm_frames=1946000 clock_s=40.544000 telemetry.callbacks=7607 pcm_mismatches=0`; `PASS 35 checks, 0 failures` |
| `dg_runtime_tests` (pinned `tests/runtime`) | `checks=6694 failures=0 ... r25_av_runtime_session_hash=f80d126820705e85 prepared_manifest_sha256=1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab pack_digest=0ad3fad8a731d331870ed1767a65951b3fc2c88a9c6440ac1854c9df4f1b918d ALL TESTS PASSED` (not modified by this branch) |
| `dg_ps4_video_presentation_tests` | `Summary: 683 checks, 0 failures [PASS]` |
| `dg_video_ps4_tests` | `PASS 1775 checks` default; `PASS 3390 checks` with `DG_VIDEO_ORIGINAL_DIR` |
| JP/SC FFmpeg golden generation | `ffmpeg -i T_PRERENDER_OP_{JP,SC}.mp4 -vn -f s16le -acodec pcm_s16le -ac 2 -ar 48000 logo_{jp,sc}.s16le` -> 7,784,000 bytes each, sha256 `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc` (identical to EN) |

Not verified (honest limits): **PS4 console execution** of
`src/ps4_app/ps4_runtime_ports.cpp` (GNM present, sceAudioOut callback, real
device latency) — the file is compiled only for `DG_TARGET_PS4` and no Orbis
toolchain/hardware is present on this RDP; only host-uncompiled source review
was possible. Root build tests ran host-only with OpenH264/FFmpeg OFF.

## Handoff / Next steps

1. **Owner agent-44:** cherry-pick/integrate `agent-43/help-fix05`
   (`Mp4MovieAudioPcmSource`, `MovieAudioPlayback`, `VideoService`
   `movieAudioEnabled` hooks, `ps4_runtime_ports.cpp` callback wiring, CMake
   target additions, tests/evidence). Owner snapshot base is `973c6bec`.
2. **AAC in the PS4 build closure:** pass `-DDG_VIDEO_ENABLE_AAC=ON`,
   `-DDG_AAC_INCLUDE_DIR=.../libAACdec;.../libSYS` (or FDK source root) and
   `-DDG_AAC_LIBRARY=.../libdg_aac.a` in `scripts/ps4/ci` / full-package
   workflow and rebuild the ELF; the owner interim ELF `d411aab3` has no AAC
   symbols, so on console the callback will fail preload closed for
   audio-bearing movies until AAC is linked. Verify
   `nm`/disassembly shows `aacDecoder_*` symbols in the delivered ELF.
3. **Console verification (PENDING):** on real hardware confirm the
   `openWithCallback` audio thread renders 256-frame grains into
   `sceAudioOut`, that `AudioSpec{48000,2}` device blocks are multiples of
   256 frames (or accept the partial-grain debt/repay on odd block sizes),
   that `Ps4AudioOutClock` hardware time tracks `sceAudioOut` on the device,
   and that the boot logo (shared `VideoService` + `VideoServiceBootLogoBackend`)
   plays with audio and no clock stall (addresses a33 F2: the production
   `submitGrain` caller and `openWithCallback` bridge are now wired; a33 F1
   present-path fix is separate on `agent-33/help-fix05`).
4. **Parity tolerance:** when comparing decoded audio to FFmpeg 9.1 goldens,
   use frame/timeline equality plus <=4 LSB tolerance for long AAC tracks
   (FDK vs FFmpeg difference characterized above); `movie0` is exact.
5. **Residual owner items:** a47 D1/D3/D4 on the AAC wrapper/muxer (D4
   `flush()` never called here), and enabling `movieAudioEnabled` in any
   other `VideoService` construction path that should carry movie audio
   (host/`RuntimeEngine` non-PS4 path defaults stay `false` intentionally).

---

# Round 2 (helper round 2) - merge owner + a34 source adapter, adapt production wiring, verify trim alignment

## Summary

Round 2 rebases the production movie-audio wiring onto the owner's rewritten
AAC wrapper plus the `Mp4MovieAudioPcmSource` adapter and agent-34's
fail-closed fixes, removes the round-1 duplicate adapter, and validates the
prepared-pack head trim against the original logo audio.

Merged commits on `agent-43/help-fix05` (no force-push, fast-forward only):

| Commit | What |
| --- | --- |
| `67dea557` | Merge `origin/agent-44/fix05` (`58eb89f8`, owner: AAC wrapper replay/split-AU fixes + `Mp4MovieAudioPcmSource` + owner source tests) into round-1 tip `a676018f`. |
| `3645cb89` | Merge `origin/agent-34/help-fix05` (`481981cc`, a34: non-empty `lastError()`, fail-closed `seekTo()` reopen, all-85 oracle + seek sweep) onto the owner merge. |
| `a39e9e7d` | Working adaptation: `MovieAudioPlayback` owns an `Mp4Demuxer`, `VideoService` stats use the owner `stats()` API, `"movie audio: "` error prefix on demux failures, source diagnostics (`editMediaTime`, `timelinePositionFrames`, `tailZeroFrames`, unknown-duration seek clamp), prepared-vs-original trim alignment test, round-2 evidence logs. |

Deduplication: the owner's `src/video/mp4_movie_audio_source.{h,cpp}` and
`tests/video/movie_audio_source_tests.cpp` are kept; my round-1 duplicate
`src/video/mp4_movie_audio_source.{h,cpp}` and
`tests/video/mp4_movie_audio_source_tests.cpp` are removed (add/add conflicts
resolved in favour of owner+a34). `MovieAudioPlayback`, `mixMovieAudio`,
`VideoService` lifecycle hooks, the PS4 `openWithCallback` bridge and
`tests/runtime/movie_audio_playback_tests.cpp` remain mine and were adapted to
the owner API: `prepare()` opens an owned `Mp4Demuxer`, then
`source_.open(demux_, &err)`, and reports `totalPresentationFrames()`.

## Findings

1. **Error-contract bug in my playback layer (fixed).** First run of
   `dg_movie_audio_playback_tests` against the merged stack had 3 failures:
   `Mp4Demuxer::openFile` errors (bad path / non-MP4) did not start with
   `"movie audio: "`, unlike every `Mp4MovieAudioPcmSource::open` error.
   `MovieAudioPlayback::prepare()` now prefixes demux open errors and closes
   the demuxer on every failure path; rerun `checks=9789 failures=0`.
2. **Prepared-pack head trim (2048) is correct, not a double trim.**
   Forensics showed prepared `movie_68.mp4` audio has `elst media_time=1024`
   (vs 0 on originals) and a 36-byte AU0 `de 02 00 "Lavc63.24.100" ...`
   (verified at the MP4 `stco` sample-0 offset, so demuxer offsets are right).
   The complete FFmpeg-encoded AAC track decodes with 0 FDK errors
   (`rawFrames = AUs * 1024 = 1,947,648` for 1,902 AUs). Comparing decoded
   presentation against the original `T_PRERENDER_OP_EN.mp4` (head trim 1024)
   over the first 10 s: prepared head trim **2048 -> MAD 987.3**;
   trim 1024 -> 11343.8; trim 0 -> 12126.6; trim 3072 -> 11374.0 (probe:
   `r2_trim_alignment_probe.txt`, full-track MAD 908.7 at 2048 vs 11808.5 at
   1024). So trimming `outputDelay(1024) + editMediaTime(1024)` from the raw
   FDK output aligns the prepared re-encode with the original waveform;
   FFmpeg's AU0 is encoder pre-roll, not an extra presentable frame.
   Added as regression assertions in `dg_movie_audio_playback_tests`
   (`playback_parity: prepared movie_68 vs original logo first10s MAD=987.326
   shifted1024=11374`, gated on `DG_VIDEO_MOVIE_DIR` + `DG_VIDEO_ORIGINAL_DIR`).
3. **`movie_00`/`movie_01` audio is all-zero (silent) in both original and
   prepared pack**, so their FNV anchors cannot validate trim; `movie_68` is
   the non-silent prepared fixture that does. Original `T_EVENT_010_090.mp4`:
   52 AUs, 43,329 audio bytes, ASC `1190`, 52,000 decoded frames all zero.
   Original logo: 1,902 AUs, 1,609,046 bytes, 3,839,270 nonzero samples, peak
   32768. Prepared tracks use ASC `119056e500`; prepared `movie_68` decodes
   1,946,000 presented frames, 400 tail-zero frames, sha256
   `fc891522032e428b2ee8ee31fc8d114fe34ee27e375e842ee7cc820e09cfc4f4`.
4. **Small robustness fix in `Mp4MovieAudioPcmSource` (mine).** With no
   container duration (`targetFrames_ == 0`) a huge finite `seekTo()` could
   overflow `headTrim_ + presentationFrame`; it is now clamped to the
   decodable presentation length (EOF). Additive diagnostics only otherwise
   (`editMediaTime()`, `timelinePositionFrames()`, `tailZeroFrames()`).
5. **Code review of merged owner/a34 stack.** `aac_decoder.cpp` replays
   history on failed AU, buffers split AUs up to `kMaxPendingBytes=32768`
   (16 pieces), disables the FDK PCM limiter, seeds `info()` from the ASC
   before first decode and `flush()` returns 0 frames (a47 D4 respected).
   `mp4_movie_audio_source.cpp` matches the presentation contract above and
   fails closed on closed/bad demuxer, no-audio, non-AAC-LC, wrong rate or
   channels, empty ASC, decoder errors and seek-reopen failure. Residual
   minor weakness (not triggered by any of the 85 originals or the prepared
   pack; no change made): on the split-AU continuation path a hard decode
   error is reported as `needMoreInput` until pending limits are hit, and
   `replayHistory()` ignores fill/decode return codes.
6. **Real FFmpeg PCM goldens fetched from agent-10's RDP** (`pcm_repo`:
   `logo_en/jp/sc.s16le`, `movie0.s16le`; `logo_en.s16le` sha256
   `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc`), kept
   outside git in `work/fix05_r2_env/pcm_repo`; this un-skips a10's real-PCM
   checks (`dg_movie_audio_tests` 2623 -> 2755 checks; runtime tests 0 -> 35).

## Changes (round 2)

| File | Change |
| --- | --- |
| `src/runtime/movie_audio_playback.h/.cpp` | Own `Mp4Demuxer demux_`; `prepare()` calls `demux_.openFile()` then `source_.open(demux_, ...)`, prefixing demux errors with `"movie audio: "` and closing the demuxer on failures; `stop()` closes it; duration uses `totalPresentationFrames()`. |
| `src/runtime/video_service.cpp` | `makeReport()` uses `source().stats()` (`decodedAccessUnits`, `decodeErrors`, `seeks`). |
| `src/video/mp4_movie_audio_source.h/.cpp` | Additive: `editMediaTime()`, `timelinePositionFrames()`, `tailZeroFrames()` counters; unknown-duration seek clamp in `beginAtPresentationFrame()`. |
| `tests/runtime/movie_audio_playback_tests.cpp` | Adapted to owner API (`Mp4Demuxer` + `source.open(demux)`, `headTrimFrames`, `editMediaTime`, `totalPresentationFrames`, `stats`, `timelinePositionFrames`); new `playback_parity` prepared-vs-original logo alignment assertion. |
| `tests/video/movie_audio_source_tests.cpp`, `src/video/aac_decoder.*` | From owner `58eb89f8` / a34 `481981cc` via merges (not hand-edited). |
| `reports/evidence/fix05/agent43/r2_*.txt` | 21 round-2 logs/probes (see Verification). |

## Verification (round 2)

Build: `C:\dgps4-a43\work\fix05_r2_env\fdk_src\fdk-aac-2.0.3` (upstream
v2.0.3 tarball sha256
`e25671cd96b10bad896aa42ab91a695a9e573395262baed4e4a2df178d6a3a78`) built
with `scripts/ps4/ci/build_aac.py --variant host` ->
`fdk_out/libdg_aac.a` (1,314,970 B, sha256
`00915a8ae76ac189cac31e03bb8a59b9ef48f0def0264b90c31b14bac2c63959`, 100
sources, 0 errors). Root CMake configure in `C:\dgps4-a43\work\fix05_r2_build`
(Ninja, MinGW g++ 15.2, `Release`, `DG_VIDEO_ENABLE_AAC=ON`,
`DG_AAC_INCLUDE_DIR=.../fdk-aac-2.0.3`, `DG_AAC_LIBRARY=.../libdg_aac.a`,
`DG_VIDEO_ENABLE_OPENH264=OFF`).

Media env for the real-media runs (not committed):
`DG_VIDEO_ORIGINAL_DIR=C:\dgps4-a43\work\par01_a43\video_regen` (85 extracted
originals, 461.6 MB), `DG_VIDEO_MOVIE_DIR=C:\dgps4-a43\work\p93_pkg_a43\extract\uroot\movies`
(85 prepared `movie_XX.mp4`), `DG_MOVIE_AUDIO_PCM_DIR=C:\dgps4-a43\work\fix05_r2_env\pcm_repo`.

| Test | Env | Result (log under `reports/evidence/fix05/agent43/`) |
| --- | --- | --- |
| `dg_movie_audio_source_tests` | originals + prepared | `PASS 2648 checks, 0 failures`; all-movies `movies=85 with_audio=84 no_audio=1 pcm_frames=16916800 access_units=16642 failed_movies=0`; prepared `movie_00 edit=1024 headTrim=2048 sha256=6c723ebf...`, `movie_68 edit=1024 headTrim=2048 tail400Zero=1 sha256=fc891522...` (`r2_source_tests_originals_prepared.txt`) |
| `dg_movie_audio_source_tests` | prepared only | `PASS 2581 checks, 0 failures` (`r2_source_tests_prepared.txt`) |
| `dg_movie_audio_source_tests` | + PCM goldens | `PASS 2651 checks, 0 failures` (`r2_source_tests_originals_prepared_pcm.txt`) |
| `dg_movie_audio_source_tests` | no env | `PASS 10 checks, 0 failures` (`r2_source_tests_no_media.txt`) |
| `dg_movie_audio_playback_tests` | originals + prepared | `checks=9789 failures=0`; `playback_parity: ... MAD=987.326 shifted1024=11374`; logo sha256 `ca3949c3...`; FNV `movie_00=65f1b509c0659983`, `movie_01=a2d00c698de50b83`, `movie_68=b0ce52ee0aa98ed8` (`r2_playback_tests.txt`) |
| `dg_movie_audio_playback_tests` | no env | `checks=21 failures=0` (`r2_playback_tests_no_media.txt`) |
| `dg_movie_audio_tests` | + PCM goldens | `PASS 2755 checks, 0 failures`; `[real] logo_en/jp/sc frames=1946000 ... sha256=4a828b2f...`; `movie0 frames=52000 sha256=6c723ebf...`; `[avsync] ticks=2433 audio_driven=2433 wall_driven=0 fallback=0 stall_fallbacks=0 frames_presented=973` (`r2_movie_audio_tests_pcm.txt`) |
| `dg_movie_audio_tests` | no PCM dir | `PASS 2623 checks, 0 failures` (real PCM skipped) (`r2_movie_audio_tests_no_pcm.txt`) |
| `dg_movie_audio_runtime_tests` | + PCM goldens | `runtime pipeline: blocks=7602 frames=1946112 pcm_frames=1946000 clock_s=40.544000 telemetry.callbacks=7607 pcm_mismatches=0`; `PASS 35 checks, 0 failures` (`r2_movie_audio_runtime_tests_pcm.txt`) |
| `dg_movie_audio_runtime_tests` | no PCM dir | `[SKIP] DG_MOVIE_AUDIO_PCM_DIR not set`, exit 0 (`r2_movie_audio_runtime_tests_no_pcm.txt`) |
| `dg_video_ps4_tests` | originals + prepared | `PASS 3496 checks` (`r2_video_ps4_tests.txt`) |
| `dg_video_tests` | - | `PASS: 1115 checks` (`r2_video_tests.txt`) |
| `dg_ps4_video_presentation_tests` | - | `683 checks, 0 failures` (`r2_ps4_video_presentation_tests.txt`) |
| `dg_ps4_video_presenter_tests` | - | `707 checks, 0 failures` (`r2_ps4_video_presenter_tests.txt`) |
| `dg_runtime_tests` | - | `checks=6694 failures=0 ... ALL TESTS PASSED` (`r2_runtime_tests.txt`) |
| `dg_ps4_app_tests` | - | `all checks passed` (`r2_ps4_app_tests.txt`) |
| `dg_ps4_runtime_engine_tests` | - | `PASS` (`r2_ps4_runtime_engine_tests.txt`) |
| `dg_ps4_boot_logo_video_tests` | originals + prepared | `PASS checks=127`; real-logo decode skipped because OpenH264 is OFF in this build (`r2_ps4_boot_logo_video_tests.txt`) |
| `dg_ps4_runtime_entry_flow_tests` | - | `PASS` (`r2_ps4_runtime_entry_flow_tests.txt`) |
| `ctest -R` 13 movie/video/runtime/ps4_app tests | media + PCM env | `100% tests passed out of 13`, 7.05 s (`r2_ctest_targeted.txt`) |
| `probe3.exe` trim probe | original logo + prepared `movie_68` | MAD by prepared trim: 0->12697, 1024->11809, 2048->909, 3072->11820 (`r2_trim_alignment_probe.txt`) |

Not verified (honest limits, unchanged from round 1): **no PS4/Orbis
hardware or SDK on this RDP**, so `src/ps4_app/ps4_runtime_ports.cpp`
`sceAudioOut` callback playback, GNM presentation and on-device
`Ps4AudioOutClock` latency are console-PENDING; root build here had
OpenH264/FFmpeg OFF (host-only AAC path), so `dg_ps4_boot_logo_video_tests`
skipped its real-H.264 decode. `src/ps4_app/ps4_runtime_ports.cpp` is wrapped
in `#if defined(DG_TARGET_PS4) && DG_TARGET_PS4` (so the host build compiles
it as an empty translation unit); the callback changes could only be
source-reviewed against the `Ps4AudioRuntime` header, not compiled here.
FFmpeg PCM goldens were copied from agent-10's RDP and are not committed.

## Handoff / Next steps

1. **Owner agent-44 / integrator:** `agent-43/help-fix05` tip now contains
   owner `58eb89f8` + a34 `481981cc` + my round-1/round-2 wiring and can be
   merged or fast-forwarded as a single stack; no files from `main` or other
   agents' branches were changed. `a47` CI AAC build closure and console
   verification remain open as in round 1.
2. **Parity:** prepared pack head trim 2048 is now empirically validated
   against the original logo (first 10 s MAD 987 vs 11374 when shifted by
   1024); keep `playback_parity` in the regression set whenever the prepared
   movie recipe changes.
3. **Remaining owner/decoder items:** the two minor split-AU/replay error
   handling weaknesses in `aac_decoder.cpp` noted above (no observed failure
   on real media); `AacDecoder::flush()` stays unused; `movieAudioEnabled`
   stays opt-in (PS4 runtime enables it with audio).
