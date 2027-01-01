# fix05 agent-37 helper evidence (movie audio seek race + grain state accounting)

Target candidate: `agent-2/help-fix05 @ 50a60f91` (owner a44 base `58eb89f8`
+ a2/a33/a43). Branch: `agent-37/help-fix05`. Fix verified again on owner tip
`origin/agent-44/fix05 @ 5659cee6` (patch applies cleanly; no conflicts).

Environment (this RDP): Windows, MinGW g++ 14.2.0 (x86_64-posix-seh),
CMake 3.31.6, Ninja 1.13.2, FFmpeg 9.1 essentials, host OpenH264 v2.6.0
(`libdg_openh264.a` sha256 `a3fe5980...`) and host FDK-AAC v2.0.3
(`libdg_aac.a` sha256 `0e28f4d5...`). Build flags:
`DG_BUILD_TESTS=ON DG_VIDEO_ENABLE_FFMPEG=OFF DG_VIDEO_ENABLE_OPENH264=ON
DG_VIDEO_ENABLE_AAC=ON`.

## Defect reproduced and fixed

`VideoService::seek()` repositioned the decoded PCM source
(`movieAudio_.seek`) while `Ps4AudioOutClock` was still playing, and only
reset the clock epoch afterwards through `player_.seek() -> clock.onSeek()`.
A concurrent audio callback grain in that window consumed new-position PCM
under the old clock epoch; `onSeek()` then set `hardwareFrames = 0`, leaving
the PCM cursor ahead of the new anchor for the rest of playback.

While reproducing this, the regression also exposed a coupled
pause/resume-vs-audio-thread race: `MovieAudioGrainFeeder::renderGrainLocked`
checked `clock->playing()` once to decide paused vs playing, but
`Ps4AudioOutClock::submitGrain()` re-evaluated `playing/available` at
submission time. A paused grain in flight across `resume()` advanced
`hardwareFrames` with silence (false underrun debt), while a playing grain in
flight across `pause()` consumed PCM without advancing the timeline.

Fix:
* `src/runtime/video_service.cpp` — gate `ps4AudioClock_` before the movie
  audio reposition, keep it gated through `player_.seek()` (`onSeek`) and
  `movieAudio_.clearRepayment()`, then resume if it was playing (also restored
  on seek failure paths).
* `src/video/ps4_audio_clock.{h,cpp}` — add state-explicit
  `notePausedGrain(frames)` and `submitPlayingGrain(frames, contentFrames)`
  with shared locked bookkeeping; legacy `submitGrain()` semantics unchanged.
* `src/video/movie_audio_output.cpp` — feeder uses the state-explicit calls so
  each grain is accounted according to the playing/paused decision made under
  the feeder lock (unavailable clock still never advances).
* `tests/runtime/movie_audio_playback_tests.cpp` — e6 concurrent seek test
  (200 seeks alternating 0.5 s / 0.25 s with a spinning audio-thread renderer,
  asserting `source.timelinePositionFrames() - targetFrame ==
  clock.hardwareFrames()` after every seek).
* `tests/video/ps4_movie_audio_tests.cpp` — clock unit checks for
  `notePausedGrain`/`submitPlayingGrain` across pause/resume and unavailable.

## Before / after regression logs

Command (from `work/a37/fix05`):
```
DG_VIDEO_ORIGINAL_DIR=C:/dgps4-cache/analysis/video
DG_VIDEO_MOVIE_DIR=C:/dgps4-a37/work/a37/fix05/prepared_720/movies
DG_MOVIE_AUDIO_PCM_DIR=C:/dgps4-a37/work/a37/fix05/ffmpeg_pcm
build_host\bin\dg_movie_audio_playback_tests.exe
```

Unfixed `50a60f91` (source files stashed, test present) — 3 runs:
| log | rc | seek_audio_race |
|---|---|---|
| `seek_race_buggy_run1.log` | 1 | mismatches=149/200, stale_epoch_frames=44016 |
| `seek_race_buggy_run2.log` | 1 | mismatches=181/200, stale_epoch_frames=65600 |
| `seek_race_buggy_run3.log` | 1 | mismatches=158/200, stale_epoch_frames=55024 |

Fixed (`agent-37/help-fix05`) — 3 runs:
| log | rc | seek_audio_race |
|---|---|---|
| `seek_race_fixed_run1.log` | 0 | mismatches=0, stale_epoch_frames=0, checks=9986 failures=0 |
| `seek_race_fixed_run2.log` | 0 | mismatches=0, stale_epoch_frames=0, checks=9986 failures=0 |
| `seek_race_fixed_run3.log` | 0 | mismatches=0, stale_epoch_frames=0, checks=9986 failures=0 |

Original test media: `T_EVENT_010_090.mp4` extracted from the original game
(`DG_VIDEO_ORIGINAL_DIR`). The test invariant is PCM-cursor/timeline
accounting (content-independent); the same suite's `playback_originals` check
still reproduces the full 1,946,000-frame non-silent original boot-logo PCM
SHA-256 `ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc`.

## Owner tip compatibility (`origin/agent-44/fix05 @ 5659cee6`)

`git apply --check` succeeded cleanly; applied in a detached worktree,
configured/built `dg_movie_audio_tests` + `dg_movie_audio_playback_tests`, run:
* `owner_tip_seek_race_fixed.log`: rc=0, `seek_audio_race: seeks=200 ... mismatches=0
  stale_epoch_frames=0`, `checks=9986 failures=0`.
* `owner_tip_movie_audio_tests.log`: rc=0, `PASS 2765 checks, 0 failures`
  (including `[avsync] ticks=2433 updates=2433 audio_driven=2433 wall_driven=0
  fallback=0 stall_fallbacks=0 frames_presented=973 max_drift_s=0.006000
  clock_s=40.544000 pcm_frames=1946000`).

## Host suite runs

* `baseline_run_suites_console.log` — unmodified `50a60f91`, all 10 suites
  rc=0 matching a2's table (dg_movie_audio_playback_tests checks=9780).
* `final_run_suites_console.log` — with fix on `agent-37/help-fix05`, all 10
  suites rc=0 (see report for per-suite counts; `dg_movie_audio_tests`
  2755→2765 checks, `dg_movie_audio_playback_tests` 9780→9986 checks).

## Original-vs-prepared media checks (independent on this RDP)

* `original_vs_prepared_audio_loudness.json`: FFmpeg 9.1 s16le PCM sweep of all
  85 original movies (`C:\dgps4-cache\analysis\video\...`) and the
  independently regenerated uniform720 prepared pack
  (`work/a37/fix05/prepared_720`, 85/85 passed, pack digest
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`,
  matching a2). 84/85 have an audio track (`T_FAM_RULE_CUTIN.mp4` index 51 has
  none). 81/84 audio tracks are pure digital silence in both original and
  prepared (peak=0, rms=0, identical PCM sha256). Only the 3 localized boot
  logos (indices 68/69/70 `T_PRERENDER_OP_EN/JP/SC.mp4`, 1,946,000 frames) are
  non-silent: original peak 32768 rms 13461.96 sha256 `4a828b2f4f80...`;
  prepared peak 32768 rms 13385.19 sha256 `47bc16ebf0511e97...` (known encoder
  difference, same lengths/peak).
* Independently regenerated `prepared_720_manifest.json` vs a2's
  `reports/evidence/fix05/agent2/prepared_720_manifest.json`: same schema and
  all 85 video entries identical (0 differing entries); raw file differs only
  in `generated_utc`, `out_dir`, `wall_seconds` and source manifest sha (itself
  only `generated_utc`); a2 raw sha `3fed24fa...` vs mine `78a9b6e2...`.
* FFmpeg PCM goldens used by the host suites (from original/ prepared):
  `logo_{en,jp,sc}.s16le` 7,784,000 B sha256
  `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc`;
  `movie0.s16le` 208,000 B sha256
  `6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c`.

## Evidence hash note (CRLF provenance, not content mismatch)

Verified `reports/evidence/fix05/agent2/SHA256SUMS.txt`: the 6 tracked text
files match their listed SHA-256 at LF bytes; `shader-manifest.json` listed as
`8cfd506e...` is the SHA-256 of the same committed content after CRLF line
transcoding (committed LF blob sha256 `456d857f33c8ecf9...`, 2954 B). Same for
owner `reports/evidence/fix05/owner/orbis/`: `readelf-header.txt` and
`pkg-build.txt` listed hashes match CRLF-transcoded committed bytes, and
`shader-manifest.json` is the same CRLF case. 24 agent2 entries (of 31) and
17 owner orbis entries (of 27) are build artifacts not tracked in git (pkg, ELF/oelf/eboot,
archives, 7 shader `.sb` files, build logs), so they cannot be re-hashed from
the repo on this RDP; actual PS4 hardware behavior remains PENDING.
