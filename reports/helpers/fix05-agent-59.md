# fix05 — Integrate boot-logo presentation fix + production movie-audio playback onto owner AAC/Mp4 adapter (helper agent-59)

## Summary

Delivered on branch `agent-59/help-fix05` (base owner tip `agent-44/fix05` @
`58eb89f855b82ab05df3da43f07bc35754390bfb`) a cherry-pickable integration of the
two outstanding fix05 runtime gaps on top of the owner's new FDK-AAC wrapper
and `Mp4MovieAudioPcmSource(Mp4Demuxer&, AacDecoder)` adapter:

1. **a33 F1 boot-logo presentation fix** (`d78ed761`, source-only patch, applied
   cleanly): boot logo decoded inside `RuntimeEngine::start()` was never
   presented because it called plain `VideoService::update()`; new
   `RuntimeEngineConfig::shared_video_tick` ->
   `Ps4RuntimePorts::tickBootVideo()` ->
   `Ps4VideoPresentation::tick(dt, empty overlay)` presents every boot-logo
   frame through the unified `Ps4VideoPresenter` (no re-entrant overlay during
   the synchronous boot slice).
2. **a43 production movie-audio playback layer** (`a676018f`), adapted to the
   owner `58eb89f8` adapter API (the owner adapter takes an already-open
   `Mp4Demuxer&` and exposes `totalPresentationFrames()`, `headTrimFrames()`,
   `stats()` instead of a43's path-based source/info/framesDelivered API):
   `MovieAudioPlayback` owns its `Mp4Demuxer`, opens the owner
   `Mp4MovieAudioPcmSource`, attaches it to `MovieAudioGrainFeeder`, and wires
   `VideoServiceConfig::movieAudioEnabled` lifecycle (preload fail-closed,
   play/restart, seek, loop wrap, stop/destructor, `movie_audio.*` report),
   `mixMovieAudio`, and the PS4 `Ps4AudioRuntime::openWithCallback` mixer+movie
   callback with teardown ordering.

Host-verified with real original media (`C:\dgps4-cache\original` pak extract:
85 movies, 484,012,981 B) and real OpenH264 v2.6.0 + FDK-AAC v2.0.3 host
libraries: 9719-check playback suite (logo full 1,946,000-frame drain hash
`ca3949c3…`, movie0 52,000-frame AAC drain byte-exact against golden, seek,
pause/resume, underrun repayment, loop, service lifecycle), 168-check real logo
decode (`frame0_rgba_sha256=32731f4b…`, 973/973 frames), 126-check real logo
presentation (2433 presents, 0 failed, mid frame 2304/2304 non-black, final
frame black), 4837-check OpenH264 all-85-originals hook suite, and neighboring
suites. PS4 Orbis ELF/GNM/AudioOut hardware execution remains **CONSOLE-PENDING**
(no Orbis toolchain/hardware on this RDP); `ps4_runtime_ports.cpp` and
`ps4_entry.cpp` were host syntax-checked with `-DDG_TARGET_PS4=1`.

## Findings

### F1 — Owner AAC adapter requires an externally owned, live demuxer

Owner `58eb89f8` `Mp4MovieAudioPcmSource::open(const Mp4Demuxer&, std::string*)`
stores a non-owning `const Mp4Demuxer*` (header comment: "The demuxer must stay
alive and open while the source is used"). a43's `MovieAudioPlayback` owned a
path-based source. Adaptation: `MovieAudioPlayback` now declares
`Mp4Demuxer demux_` before `source_`, opens the demuxer with
`demux_.openFile(mp4Path, &err)`, then opens the source with
`source_.open(demux_, &err)`; `stop()` detaches the feeder source before
closing the source and demuxer. Presentation duration is
`source_.totalPresentationFrames() / 48000.0`.

### F2 — Owner adapter stats differ from a43's info() accessors

Owner `Mp4MovieAudioSourceStats` exposes `seeks`, `decodedAccessUnits`,
`decodedRawFrames`, `decodeErrors`; there is no `framesDelivered()`,
`timelinePositionFrames()`, or `tailZeroFrames()`. The playback tests were
adapted accordingly:

- `source().decodeErrors()` -> `source().stats().decodeErrors`
- `source().seeks()` -> `source().stats().seeks`
- `framesDelivered()==N` checks -> existing feeder `stats().contentFrames`
  checks (the boundary is already pinned by exact PCM comparisons)
- `timelinePositionFrames()` checks -> exact PCM match at the seek target on
  resume plus `source().atEnd()` at EOF
- prepared-pack `tailZeroFrames()` -> derived from
  `stats().decodedRawFrames - headTrimFrames()` vs presentation frames
- `VideoService::makeReport()` lines now read the owner stats fields and emit
  `movie_audio.source_decoded_raw_frames`.

Prepared uniform720 pack (`DG_VIDEO_MOVIE_DIR`) was not present on this RDP, so
that branch stays **SKIPPED** here (a43 FNV anchors retained; not independently
re-run by agent-59).

### F3 — Error diagnostics must name the audio stage

a43 tests required the audio preparation error text to contain `"movie audio"`.
With the owner adapter the demuxer/source errors are e.g. `"MP4: …"` /
`"movie has no audio track"`, so `VideoService::preload()` reported
`video preload failed: MP4: …` without identifying the audio stage. Fixed in
`MovieAudioPlayback::prepare()/start()/seek()` by prefixing
`"movie audio open failed: …"`, `"movie audio source open failed: …"`,
`"movie audio feeder attach failed: …"`, `"movie audio restart failed: …"`,
`"movie audio seek failed: …"` (previous error cause appended). This turned the
3 initial playback-test failures (lines 192, 1186, 1208 on a garbage MP4) into
9719/9719 PASS.

### F4 — a33 F1 and a43 audio callback combine cleanly in ps4_runtime_ports.cpp

`a33_f1.patch` and the a43 core patch both touch
`src/ps4_app/ps4_runtime_ports.cpp`; both applied cleanly and the combined file
contains `tickBootVideo()` (empty-overlay presentation tick used by
`shared_video_tick`) and `audioRenderCallback` (`Mixer::renderFloat` +
`mixMovieAudio`), `openWithCallback`, `movieAudioEnabled`, and the
`shutdownTitle()` ordering that clears the `movie_audio` atomic and stops the
audio thread before destroying `VideoService`. This translation unit is
compiled only for `DG_TARGET_PS4`; host syntax check with `-DDG_TARGET_PS4=1`
passed for both `ps4_runtime_ports.cpp` and `ps4_entry.cpp`.

### F5 — Overlap check with other fix05 helpers

Posted the chosen slice in `#fix05` (2027-01-01T06:22:00Z) tagging a44/a47/a43/
a55/a33/a34; no objection or overlapping pushed commit on origin before
delivery (a47 round 3 delivered Part A build-script closure `cf3b8af0` and a
local-only trial merge that kept a43's duplicate path-based source instead of
the owner `58eb89f8` adapter; a43 round 2 active; a34 reviewing owner snapshot;
a55 independently verifying merged stack; a50 not pushed). This branch keeps
and compiles the owner's `aac_decoder.*`/`mp4_movie_audio_source.*` unchanged.

## Changes

| File | Change |
|---|---|
| `src/ps4_app/boot_logo_video_backend.{h,cpp}` | a33 F1: `TickFn` callback so boot-logo `update()` calls the presentation-aware tick instead of `service_->update()`; failure stops the service. |
| `src/ps4_app/runtime_engine.{h,cpp}` | a33 F1: `RuntimeEngineConfig::shared_video_tick` passed to `VideoServiceBootLogoBackend`. |
| `src/ps4_app/ps4_entry.cpp` | a33 F1: sets `shared_video_tick` forwarding to `ports.tickBootVideo(dt, err)`. |
| `src/ps4_app/ps4_runtime_ports.{h,cpp}` | a33 F1: `tickBootVideo()` (empty overlay `Ps4VideoPresentation::tick`); a43: `AudioCallbackState` + `audioRenderCallback` mixing mixer + `mixMovieAudio`, `openWithCallback` replacing `openWithMixer`, `video_config.movieAudioEnabled = enable_audio`, atomic movie-audio registration, teardown detach/stop ordering. |
| `src/runtime/movie_audio_playback.{h,cpp}` (new) | a43 `MovieAudioPlayback` + `mixMovieAudio`, adapted to owner `58eb89f8`: owns `Mp4Demuxer`, opens owner `Mp4MovieAudioPcmSource(demux)`, feeder config 48 kHz / 256-frame grains / primingTrim 0, audio-stage error prefixes. |
| `src/runtime/video_service.{h,cpp}` | a43 wiring: `VideoServiceConfig::movieAudioEnabled` (default false), `movieAudio()` accessor/member, clock binding, fail-closed preload (`AudioSyncMode::Ps4AudioOutClock` required), play/restart, seek + clear repayment, loop restart, stop/destructor detach, `movie_audio.*` statistics report adapted to owner `Mp4MovieAudioSourceStats`. |
| `src/runtime/CMakeLists.txt` | Adds `movie_audio_playback.cpp` to `dg_video_runtime`. |
| `tests/runtime/movie_audio_playback_tests.cpp` (new) + `tests/runtime/CMakeLists.txt` | a43 playback suite adapted to owner adapter API (see F2), new target `dg_movie_audio_playback_tests`. |
| `tests/ps4_app/test_boot_logo_presentation_review.cpp` (new) + `tests/ps4_app/CMakeLists.txt` | a33 F1 regression test `dg_ps4_boot_logo_present_tests` (fake pixel-exact hook + real EN logo via OpenH264 when `DG_FIX05_LOGO_MP4`/`DG_VIDEO_ORIGINAL_DIR` set). |
| `CMakeLists.txt` | Adds `dg_movie_audio_playback_tests` to `_dg_required_targets`. |
| `reports/evidence/fix05/agent59/*.txt` | Committed host test logs, syntax-check logs, env/build provenance. |

No original game binaries/media are committed. No changes to
`aac_decoder.*`, `mp4_movie_audio_source.*`, `mp4_demuxer.*`, build
scripts/workflow, or other agents' reports.

## Verification

Environment (see `reports/evidence/fix05/agent59/env_and_build.txt`):
g++ 14.2.0 (MinGW-Builds), CMake 3.31.6, Ninja 1.13.2; host OpenH264 v2.6.0
`libdg_openh264.a` sha256 `a3fe5980000321662d3c3baabe3454ca992315cf4fad069473d7c31115fa0c73`;
FDK-AAC v2.0.3 `libdg_aac.a` sha256 `0e28f4d5e7c3b96d1f4c2c5711f9449bcdad4d384961897ca4a7a973695ffb2e`;
85 original MP4s (484,012,981 B) extracted from
`PUKEY_GODDESS_SHOT_TRICK-Windows.pak` into
`work/fix05_a59/originals/`.

Configure/build:
```
cmake -S repo -B work/fix05_a59/build -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON \
  -DDG_VIDEO_ENABLE_OPENH264=ON \
  -DDG_OPENH264_INCLUDE_DIR=.../openh264-2.6.0/codec/api/wels \
  -DDG_OPENH264_LIBRARY=.../libdg_openh264.a \
  -DDG_VIDEO_ENABLE_AAC=ON -DDG_AAC_INCLUDE_DIR=.../fdk-aac-2.0.3 \
  -DDG_AAC_LIBRARY=.../libdg_aac.a
cmake --build work/fix05_a59/build --target dg_movie_audio_playback_tests \
  dg_movie_audio_source_tests dg_movie_audio_tests dg_movie_audio_runtime_tests \
  dg_video_ps4_tests dg_ps4_boot_logo_video_tests dg_ps4_boot_logo_present_tests \
  dg_ps4_app_tests dg_ps4_runtime_engine_tests dg_runtime_tests -j 8
```
Status: OpenH264 + FDK-AAC enabled; FFmpeg dev files absent (hook not compiled).
All targets built cleanly.

Test runs (logs under `reports/evidence/fix05/agent59/`; env
`DG_VIDEO_ORIGINAL_DIR=work/fix05_a59/originals`,
`DG_FIX05_LOGO_MP4=.../Bacchus/Movie/Logo/T_PRERENDER_OP_EN.mp4`):

| Suite | Result |
|---|---|
| `dg_movie_audio_playback_tests` | **PASS 9719 checks, 0 failures** — contract fail-closed, logo full 1,946,000-frame drain (7602 grains) PCM sha256 `ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc` (= FDK golden), logo pause/unpause/underrun-past-EOF, movie0 52,000-frame `renderFloat` + mixer `mixMovieAudio` clamped output byte-exact vs golden `6c723ebf…`, 5 arbitrary seeks (`0.25`, `0.5+7/48000`, `1/48+0.0007`, `0.75`, `0.02083`) exact PCM, tail seek, restart, underrun repayment (16-frame drop), `VideoService` lifecycle e1-e5 with real movie0 AAC payload (preload/play/pause/resume/seek paused+playing/loop wrap/end/replay/stop, no-audio wall-clock fallback, fail-closed bad/missing audio). `playback_prepared` SKIPPED (`DG_VIDEO_MOVIE_DIR` unset). |
| `dg_movie_audio_source_tests` | PASS 64 checks, 0 failures — logo_en 1,946,000 frames sha256 `ca3949c3…` hash64 `0xe744a402548cecd6`; seek 20.0 s bit-exact; movie0 52,000 frames sha256 `6c723ebf…`; no-audio `T_FAM_RULE_CUTIN` fails closed; prepared SKIPPED. |
| `dg_ps4_boot_logo_video_tests` | **PASS 168 checks** — real original EN logo through shared `VideoService` + `RuntimeEngine`: `backend=ps4-openh264-software-decode video=1920x1080 fps=24 frames=973 duration=40.5417 boot_ticks=2482 presented=973 uploads=973 ends=1 frame0_rgba_sha256=32731f4b47885d3b4f95968d17193edda666ec8567b95fa53b07fed603ceb2df last_rgba_sha256=d7489c5f…`. |
| `dg_ps4_boot_logo_present_tests` | **PASS 126 checks** — fake hook 60 presents/60 draws/0 skips; real logo: `uploads=962 presents=2433 movie_draws=2433 movie_skips=0 service_frames=962 service_dropped=11 service_last_frame=972 audio_updates=31 fallback_updates=0`, mid frame 480 nonblack 2304/2304, final nonblack 0/2304. |
| `dg_video_ps4_tests` | PASS 4837 checks — `ps4_openh264_original_movies`: movies=85 failed_movies=0 bframe_movies=1 frames_decoded=1665; all other PS4 video suite cases OK. |
| `dg_movie_audio_tests` | PASS 2623 checks, 0 failures (real-PCM env-gated tests SKIPPED). |
| `dg_movie_audio_runtime_tests` | exit 0; SKIPPED (`DG_MOVIE_AUDIO_PCM_DIR` not set). |
| `dg_runtime_tests` | ALL TESTS PASSED (pinned SHA/hashes unchanged, incl. `r25_av_runtime_session_hash=f80d126820705e85`, manifest sha256 `1df0c144…`). |
| `dg_ps4_app_tests` / `dg_ps4_runtime_engine_tests` / `dg_ps4_runtime_entry_flow_tests` / `dg_ps4_window_fallback_tests` | all PASS (46 checks window fallback; entry-flow PASS). |
| PS4-only syntax check | `ps4_runtime_ports.cpp` rc=0 and `ps4_entry.cpp` rc=0 via `g++ -std=c++20 -fsyntax-only -DDG_TARGET_PS4=1` with project includes. |

Honest limits / **PENDING**: no Orbis toolchain or physical PS4 here, so PS4
ELF compile/link, GNM/VideoOut scanout present, `sceAudioOut` callback timing
and device latency, and real console movie/boot-logo A/V sync were not run.
Prepared uniform720 pack tests (`DG_VIDEO_MOVIE_DIR`) and FFmpeg-PCM runtime
tests (`DG_MOVIE_AUDIO_PCM_DIR`) are SKIPPED on this RDP (no pack/FFmpeg).
a47's Part A AAC production build closure (`cf3b8af0`) is a separate deliverable
not included in this branch.

## Handoff / Next steps

1. **Owner agent-44 — integrate `agent-59/help-fix05`** (or cherry-pick this
   commit) onto `agent-44/fix05`: it contains a33 F1 boot-logo presentation +
   a43 production movie-audio playback adapted to your `58eb89f8`
   `Mp4MovieAudioPcmSource(Mp4Demuxer&)` API, with `dg_movie_audio_playback_tests`
   registered. Do not also merge a43's old path-based `mp4_movie_audio_source.*`
   / `mp4_movie_audio_source_tests` files (they conflict with your adapter);
   keep your `aac_decoder.*` + `mp4_movie_audio_source.*`.
2. **Combine with a47 Part A (`cf3b8af0`)** for production FDK-AAC wiring in
   `build-ps4-runtime.sh` / `build-ps4-full-package.sh` / workflow and rebuild
   the PS4 ELF with `-DDG_VIDEO_ENABLE_OPENH264=ON -DDG_VIDEO_ENABLE_AAC=ON`
   (out of scope here).
3. **Console verification (PENDING):** once an Orbis build/PS4 is available,
   verify the real boot logo presents through GNM, `openWithCallback` renders
   movie audio via `sceAudioOut`, and check A/V lip-sync and teardown on the
   device; verify `ps4_runtime_ports.cpp` real compile/link inside the PS4
   target (host syntax check only here).
4. If a prepared uniform720 pack is available, run
   `DG_VIDEO_MOVIE_DIR=<pack> dg_movie_audio_playback_tests` and
   `dg_movie_audio_source_tests` to exercise the prepared-pack edit-list
   (headTrim 2048) branch that was SKIPPED on this RDP.
