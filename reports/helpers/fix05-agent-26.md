# fix05 — helper agent-26: integrated A/V boot-logo candidate + end-to-end real-media verification

## Summary

Owner agent-44's fix05 tip (`58eb89f8`) had two pending helper branches that
each touched the same production path but had never been built or run
together:

- `agent-33/help-fix05` (`d78ed761`): boot-logo presentation tick
  (`shared_video_tick -> tickBootVideo`) so the decoded logo is presented
  through the unified `Ps4VideoPresentation`/`Ps4VideoPresenter` while
  `RuntimeEngine::start()` runs.
- `agent-43/help-fix05` (`a676018f`): real movie-audio path
  (`Mp4MovieAudioPcmSource` = Mp4Demuxer + FDK-AAC, `MovieAudioPlayback` /
  `mixMovieAudio`, `VideoService` audio lifecycle hooks, PS4
  `openWithCallback` audio render feeding `Ps4AudioOutClock`).

I built the **integrated candidate merge** of `58eb89f8 + a43 + a33` on
branch `agent-26/help-fix05` (both merged, conflicts resolved, full host
build with real OpenH264 2.6.0 and FDK-AAC 2.0.3), and added a new
end-to-end integration test `dg_boot_logo_av_integration_tests` that runs the
merged production composition on three **original** game movies extracted
from `C:\dgps4-cache\original`:

| movie | original | video | audio | result |
|---|---|---|---|---|
| boot logo -> `movies/movie_68.mp4` | `T_PRERENDER_OP_EN.mp4` | 1920x1080 24 fps 973 frames 40.541667 s | AAC-LC 48 kHz stereo 1,946,000 presented frames | **973/973 presented, 0 dropped**, 0 fallbacks, 0 audio stalls, 2,433/2,433 boot ticks audio-clock-driven, max drift 1.02e-12 s; live PCM bit-exact vs FDK reference sha256 `ca3949c3...`; mid-logo frame 480 surface 2304/2304 non-black, frame 972 all black |
| content -> `movies/movie_00.mp4` | `T_EVENT_010_090.mp4` | 1320x600 24 fps 26 frames 1.083333 s | AAC-LC 52,000 frames | **26/26 presented, 0 dropped** in 65 audio-driven ticks; PCM sha256 `6c723ebf...` bit-exact; `seek(0.5)` from Ended -> Paused at frame 12, `play()` replay presents remaining frames 14..25, PCM frames 24,000..51,999 bit-exact, 0 drops/failures |
| no-audio -> `movies/movie_51.mp4` | `T_FAM_RULE_CUTIN.mp4` | 1920x1080 24 fps 42 frames 1.75 s | none | **42/42 presented, 0 dropped**, 105 wall-driven ticks, audio clock unavailable `"movie has no audio track"`, `movieAudio().isPrepared()==false`, `renderFloat` emits only silence (800 zeros/tick), 0 audio-driven updates |

This is the first time the merged candidate's full A/V path is proven
together on real original media: the earlier agent-33 standalone presenter
run had **962 presented / 11 dropped** (wall-clock fallback because nothing
consumed the audio clock). The deterministic per-tick device model here
(800 audio frames rendered through `VideoService::movieAudio().renderFloat`
before each 60 Hz tick, i.e. 48000/60 = 800 device frames) removes all drops
and yields audio-master playback with ~1e-12 s drift. The 11 dropped frames
were a test-harness pacing artifact, not a decode defect; both runs decode
the same 973-frame logo with 0 decode failures and the same frame-0 RGBA
hash.

**Scope note:** host build + host test evidence only. This RDP has no Orbis
toolchain/PS4 console, so PS4 compile of the merged `ps4_runtime_ports.cpp`
and console GNM/AudioOut playback remain console-PENDING (see Handoff).

## Findings

1. **Merge conflicts were real and non-trivial.** Both helpers modified
   `CMakeLists.txt`, `src/video/mp4_movie_audio_source.*`,
   `tests/video/CMakeLists.txt` and `src/ps4_app/ps4_runtime_ports.*`.
   - Owner `58eb89f8` added a const-demuxer PCM adapter also named
     `Mp4MovieAudioPcmSource`; agent-43 added a path-based
     `Mp4MovieAudioPcmSource` (`Mp4Demuxer + AacDecoder`, used by
     `MovieAudioPlayback`). Resolution: kept a43's path-based adapter as
     `Mp4MovieAudioPcmSource` and renamed the owner's const-demuxer adapter
     to `Mp4DemuxerAudioPcmSource` (`src/video/mp4_demuxer_audio_source.{h,cpp}`,
     test `tests/video/mp4_demuxer_audio_source_tests.cpp`, target
     `dg_movie_demuxer_audio_source_tests`). Both test suites retained; the
     duplicate owner `tests/video/movie_audio_source_tests.cpp` was dropped
     in favor of a43's richer `mp4_movie_audio_source_tests.cpp`.
   - `ps4_runtime_ports.{h,cpp}` must carry both agent-43's audio callback
     (`openWithCallback`, `mixMovieAudio` from the audio thread) and
     agent-33's `tickBootVideo` (preload -> presentation tick -> stop on
     End). Both are present in the merged file (verified by grep/read;
     host-compiled only under `DG_TARGET_PS4`, so console compile is
     unverified).
2. **Audio-master pacing is exact on the merged lifecycle.** At preload
   `VideoService::configureAudioForPreload` anchors `Ps4AudioOutClock` at 0
   when the movie has audio; `play()` starts it; each tick's 800 rendered
   frames advance `hardwareFrames` by 800 and `mediaTime` by 1/60 s, equal
   to the `dt` the player accumulates. Result over 2,433 ticks: every
   update is `audio_driven` (`wallDrivenUpdates == 0`,
   `audioFallbackUpdates == 0`, `audioStallFallbacks == 0`), drift bounded
   by double rounding (~1e-12 s), far below the 0.5 s stall threshold.
3. **End-of-logo tail is correct and safe.** The 40.541667 s logo has
   1,946,000 audio frames; 2,433 ticks consume 1,946,400 frames. The last
   tick renders 32 content frames + 512 silence + 256 silence (1 partial
   grain, 2 starved grains); the 400-frame tail is digital zero and appears
   in both the float output and clock stats (`contentFrames=1946000`,
   `silenceFrames=400`). The service pauses the clock at Ended
   (`clock_playing_at_end=0`) and `stop()` marks the clock unavailable
   while preserving hardware frame counts.
4. **No-audio fail-closed path holds through the merged service.** For
   `T_FAM_RULE_CUTIN.mp4` the clock is never anchored/available, no audio
   is prepared, `renderFloat` overwrites caller garbage with zeros, and
   playback falls back to the wall clock for all 105 ticks (42 frames @24
   fps + end detection), 0 dropped.
5. **Seek/replay replay is sample-exact.** `seek(0.5)` on the 52,000-frame
   AAC stream (13/12 s) lands in Paused at frame 12 and `play()` resumes
   audio at frame 24,000; the 28,000 frames rendered in 35 ticks match the
   reference PCM at offset 24,000 bit-for-bit. Clock seek count is 2
   (open reset + explicit seek), matching `VideoPlayer::open/seek ->
   Ps4AudioOutClock::onSeek`.
6. **Presenter/HAL counters are consistent under the merged tick path.**
   Over the logo: 1 texture create/destroy, 972 texture updates, 973
   uploads, 2,433 presents = 2,433 movie draws = 2,433 renderer frame
   index = 2,433 presentation ticks, 0 overlay calls/ticks (boot-safe empty
   overlay), 0 failures; `engine.videoService() == &service` and
   `service.stats().preloads == 1` confirm the single shared service (P01-D)
   while `engine.shutdown()` releases the pointer.

## Changes

Branch `agent-26/help-fix05` based on owner `58eb89f8` (local commits,
pushed by `ps4-git.py deliver`):

- `1be785bd` — merge `agent-43/help-fix05` (`a676018f`):
  `src/runtime/movie_audio_playback.{h,cpp}`, `src/video/mp4_movie_audio_source.{h,cpp}`
  (path-based `Mp4MovieAudioPcmSource`), `src/video/mp4_demuxer_audio_source.{h,cpp}`
  (renamed owner const-demuxer adapter), `VideoService` movieAudio
  prepare/start/seek/stop + `mixMovieAudio` wiring, PS4
  `openWithCallback` audio render callback, tests
  `movie_audio_playback_tests.cpp`, `mp4_movie_audio_source_tests.cpp`,
  `mp4_demuxer_audio_source_tests.cpp`, CMake targets
  `dg_movie_audio_playback_tests`, `dg_movie_audio_source_tests`,
  `dg_movie_demuxer_audio_source_tests`, `dg_movie_audio_runtime_tests`.
- `fd70f0ba` — merge `agent-33/help-fix05` (`d78ed761`):
  `boot_logo_video_backend.{h,cpp}` presentation-tick hook,
  `runtime_engine.{h,cpp}` `shared_video_tick`, `ps4_entry.cpp`
  `tickBootVideo`, `ps4_runtime_ports.{h,cpp}` (both audio callback and
  `tickBootVideo`), tests `test_boot_logo_presentation_review.cpp`
  (`dg_ps4_boot_logo_present_tests`), a33 review tools and evidence.
- Delivery commit — new `tests/ps4_app/test_boot_logo_av_integration.cpp`
  (480 checks) + `dg_boot_logo_av_integration_tests` target in
  `tests/ps4_app/CMakeLists.txt`; evidence under
  `reports/evidence/fix05/agent26/`:
  - `environment_and_commits.txt` (toolchain, configure line, media
    hashes, commit list, command log)
  - `dg_boot_logo_av_integration_tests.log` (full new test output)
  - `ctest_relevant.log` (16 targeted tests, 76.10 s)
  - `ctest_all_206.log` (full suite, 206/206, 106.90 s)
  - `dg_ps4_boot_logo_video_tests_real.log`,
    `dg_ps4_boot_logo_present_tests_real.log` (real-logo standalone runs)
  - `host_build_merged.log` (full 679-step host build, rc=0)
  - this report.

No original media is committed: the test locates originals via
`DG_VIDEO_ORIGINAL_DIR` / `DG_FIX05_LOGO_MP4` (or skips cleanly with an
explicit skip line when absent or when OpenH264/FDK-AAC are not compiled
in) and copies what it needs into a temporary `app0/movies/` directory that
`TempDir` removes.

## Verification

Environment: Windows, CMake 3.31.6, Ninja 1.13.2, g++ 14.2.0
(MinGW-w64 x86_64-posix-seh-rev2), OpenH264 2.6.0 static lib sha256
`00fd18593a951dd62ed62005c4ed98f235ce972c6cbd62f8693ebed46f015a44`,
FDK-AAC 2.0.3 static lib sha256
`f82d687d633f99254b88c990d26c71003f417ea509eb29ffd81411b2fa55f31c`.
Origins from `C:\dgps4-cache\original` (`python bin\ps4-fetch.py ensure`,
`tools/video/extract_videos.py --no-decode-check --no-ffprobe`):
`T_PRERENDER_OP_EN.mp4` sha256 `3fa30081...` (83,715,183 B),
`T_EVENT_010_090.mp4` sha256 `6a3a4002...` (1,265,876 B),
`T_FAM_RULE_CUTIN.mp4` sha256 `0e528c17...` (653,707 B).

```powershell
# configure + full host build
cmake -S repo -B work\build-fix05-a26 -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe `
  -DDG_BUILD_TESTS=ON -DDG_WARNINGS_AS_ERRORS=OFF -DDG_RENDER_PS4_GNM=ON `
  -DDG_UI_WITH_D04_RENDERER=ON -DDG_VIDEO_ENABLE_FFMPEG=OFF `
  -DDG_VIDEO_ENABLE_OPENH264=ON -DDG_OPENH264_INCLUDE_DIR=.../codec/api/wels `
  -DDG_OPENH264_LIBRARY=.../libdg_openh264.a -DDG_VIDEO_ENABLE_AAC=ON `
  -DDG_AAC_INCLUDE_DIR=.../fdk-aac-2.0.3 -DDG_AAC_LIBRARY=.../libdg_aac.a
cmake --build work\build-fix05-a26 -j 4        # 679/679, rc=0
```

New integration test (`dg_boot_logo_av_integration_tests`, 480 checks,
exit 0, 48.8 s standalone / 71.56 s under parallel ctest):

```
[test] real original boot logo: audio-clock-driven 973/973 frames through merged RuntimeEngine + VideoService + Ps4VideoPresentation + FDK/OpenH264
  logo: backend=ps4-openh264-software-decode video=1920x1080 fps=24 frames=973 duration=40.5417 boot_ticks=2482 logo_ticks=2433 ended_tick=2433 live_audio_frames=1946400 clock_hw_frames=1946400 clock_playing_at_end=0 uploads=973 presents=2433 movie_draws=2433 movie_skips=0 texture_creates=1 texture_updates=972 texture_destroys=1 closed=1 presentation_ticks=2433 presented_ticks=2433 service_frames=973 service_dropped=0 service_last_frame=972 audio_updates=2433 wall_updates=0 fallback_updates=0 audio_stall_fallbacks=0 max_audio_drift_s=1.01608e-12 ends=1 elapsed_ms=46819
  logo audio: content_frames=1946000 silence_frames=400 grains=9732 full=9729 partial=1 starved=2 paused=0 clock_grains=9732 clock_content_frames=1946000 clock_silence_frames=400 ref_pcm_sha256=ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc
  logo surface: mid_frame=480 mid_media_time=20 mid_nonblack=2304/2304
  logo surface: final_nonblack=0/2304
[test] real original movie_00 (T_EVENT_010_090.mp4): audio-clock play 26/26 + seek(0.5)/play replay
  movie0: ticks=65 frames=26 uploads=26 presents=65 presented=26 dropped=0 last_frame=25 audio_updates=65 wall_updates=0 fallback_updates=0 stall_fallbacks=0 max_drift_s=1.44329e-15 clock_hw=52000 pcm_sha256=6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c
  movie0 replay: ticks=35 live_frames=28000 presented_total=40 dropped_total=0 last_frame=25 clock_hw=28000 seeks=1 play_calls=2 ends=2 clock_seeks=2
[test] real original movie_51 (T_FAM_RULE_CUTIN.mp4, no audio track): fail-closed audio + wall-clock 42/42
  movie_51: ticks=105 frames=42 uploads=42 presents=105 presented=42 dropped=0 last_frame=41 wall_updates=105 audio_updates=0 fallback_updates=0 clock_hw=0 reason=movie has no audio track
dg_boot_logo_av_integration_tests: PASS checks=480
```

Prior helper real-logo standalone runs on the same merged build (logs in
evidence):

- `dg_ps4_boot_logo_video_tests`: `PASS checks=168`, real logo
  `presented=973 uploads=973 ends=1 elapsed_ms=41695`,
  frame0_rgba_sha256 `32731f4b47885d3b4f95968d17193edda666ec8567b95fa53b07fed603ceb2df`,
  last_rgba_sha256 `d7489c5f92e95426f405806b89a221d798c8dd31992b20de26caf7a97789fc99`.
- `dg_ps4_boot_logo_present_tests`: `PASS checks=126`, real logo with
  stalled audio clock `presented=962 uploads=962 service_dropped=11
  wall_updates=2402 audio_updates=31`, mid frame 480 2304/2304 non-black,
  final frame 0/2304 black — consistent with the audio-driven run above.

Targeted ctest (`ctest -R "boot_logo|movie_audio|video_ps4|video_tests|video_present|runtime_engine|ps4_app_tests|audio_runtime|audio_out|dg_movie_demuxer|dg_video_presentation" --output-on-failure -j 2`):
**16/16 passed** in 76.10 s, including `dg_movie_audio_playback_tests`,
`dg_movie_audio_source_tests`, `dg_movie_demuxer_audio_source_tests`,
`dg_ps4_video_presentation_tests`, `dg_ps4_audio_out_tests`,
`dg_ps4_audio_runtime_tests`, `ps4_video_presenter_host`,
`dg_video_ps4_tests`.

Full root ctest with `DG_VIDEO_ORIGINAL_DIR` and `DG_FIX05_LOGO_MP4` set
(`ctest -j 4 --output-on-failure`): **100% tests passed, 0 tests failed out
of 206**, total 106.90 s. Key real-media entries:
`dg_boot_logo_av_integration_tests` 71.56 s PASS,
`dg_ps4_boot_logo_video_tests` 68.08 s PASS,
`dg_ps4_boot_logo_present_tests` 68.09 s PASS,
`dg_video_ps4_tests` 105.80 s PASS,
`dg_movie_audio_source_tests` 4.77 s PASS,
`dg_movie_demuxer_audio_source_tests` 1.10 s PASS,
`dg_movie_audio_playback_tests` 0.40 s PASS,
`dg_movie_audio_runtime_tests` 0.02 s PASS,
`dg_movie_audio_tests` 0.56 s PASS,
`dg_ps4_runtime_engine_tests` 1.16 s PASS.

Not verified here (honest limits):

- PS4 (Orbis) compile/link of the merged `ps4_runtime_ports.cpp`
  (`openWithCallback` + `tickBootVideo`) — no Orbis toolchain on this RDP;
  the file is inside `#if defined(DG_TARGET_PS4) && DG_TARGET_PS4`.
- PS4 console GNM presentation, `sceAudioOut` callback timing and audible
  video/audio sync on hardware — console-PENDING; must be confirmed by the
  p95/PS4 CI run and a console playthrough before final release sign-off.

## Handoff / Next steps

1. Owner/integrator (`agent-44`): `agent-26/help-fix05` is a candidate
   integration of `58eb89f8 + a33 + a43` that builds clean and passes
   206/206 host ctests; merge or cherry-pick `1be785bd`, `fd70f0ba` and the
   delivery commit onto the fix05 line (or use them as the conflict
   resolution reference). Keep the renamed `Mp4DemuxerAudioPcmSource`
   target/test names to avoid duplicate symbols.
2. PS4 CI: compile the merged `src/ps4_app/ps4_runtime_ports.cpp` with the
   Orbis toolchain and confirm both `audioRenderCallback ->
   mixMovieAudio(...)` and `tickBootVideo` compile/link cleanly; run a
   console boot to validate GNM texture upload of the 1920x1080 logo and
   audible logo audio driven by `sceAudioOut` clock.
3. After merge, re-run `dg_boot_logo_av_integration_tests` and
   `dg_ps4_boot_logo_present_tests` with originals to confirm no regression
   (expect 973/0 audio-driven, and 962/11 only when the audio clock is
   deliberately not consumed).
