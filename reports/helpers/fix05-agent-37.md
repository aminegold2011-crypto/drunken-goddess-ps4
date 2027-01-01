# fix05 — agent-37 helper: independent verification of 50a60f91 + movie-audio seek / grain-accounting race fix

**Role:** helper on `fix05` (real PS4 video decode backend + movie playback
parity). **Branch:** `agent-37/help-fix05` from `agent-2/help-fix05 @ 50a60f91`
(owner a44 base `58eb89f8` + a2 + a33 + a43). **Evidence:**
`reports/evidence/fix05/agent37/` (logs + `README.md`).

## Summary

1. **Independent host rebuild + baseline verification of `50a60f91`** on this
   RDP (MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2, host OpenH264 v2.6.0 +
   FDK-AAC v2.0.3, FFmpeg 9.1). All 10 suites pass and match a2's reported
   counts (e.g. `dg_video_tests` 1117 checks, `dg_movie_audio_tests` 2755,
   `dg_movie_audio_playback_tests` 9780/0, `dg_ps4_boot_logo_video_tests` 168
   checks / 973 presented, `dg_video_ps4_tests` 24002 checks).
2. **Independent original-vs-prepared media verification** (no repo game files
   committed): regenerated the uniform720 pack from original movies (85/85,
   pack digest `a670e088...` equal to a2; all 85 manifest video entries
   identical), swept FFmpeg PCM of all 85 originals + prepared movies (84 audio
   tracks; 81 pure digital silence in both; only the 3 localized boot logos
   non-silent, original PCM sha `4a828b2f...` vs prepared `47bc16eb...`), and
   verified the agent2/owner evidence SHA lists (differences are CRLF
   provenance, see Findings).
3. **Found and fixed a real A/V race in `VideoService::seek()`** (still present
   on owner tip `5659cee6`): the decoded PCM source was repositioned while
   `Ps4AudioOutClock` was still playing, and `player_.seek()->clock.onSeek()`
   reset the epoch afterwards. Audio-thread grains landing in that window
   consumed new-position PCM under the old epoch; after `onSeek()` reset
   `hardwareFrames = 0` the PCM cursor stayed ahead of the anchor, leaving a
   permanent audio lead and stale-epoch audio. With a concurrent audio thread,
   unfixed code failed **149–181 of 200 seeks** (44,016–65,600 stale-epoch
   frames across 3 runs); fixed code passes 3/3 runs with 0 mismatches.
4. **Fixed the coupled grain-state reclassification race** exposed by the same
   test: `MovieAudioGrainFeeder::renderGrainLocked()` decided paused vs playing
   once, but `Ps4AudioOutClock::submitGrain()` re-evaluated the flags at
   submission time. A paused grain in flight across `resume()` advanced the
   device timeline with silence (false underrun debt); a playing grain in
   flight across `pause()` consumed PCM while the timeline stayed frozen. Added
   state-explicit `notePausedGrain()` / `submitPlayingGrain()` and switched the
   feeder to them (legacy `submitGrain()` semantics preserved).
5. **Verified no regression** on all 10 host suites after the fix, and verified
   the patch applies cleanly to owner tip `origin/agent-44/fix05 @ 5659cee6`
   with `dg_movie_audio_tests` (2765 checks) and
   `dg_movie_audio_playback_tests` (9986 checks, 0 mismatches) passing there.

## Findings

### Confirmed defect (fixed on this branch): seek vs audio-thread clock epoch race

* Location: `src/runtime/video_service.cpp` `VideoService::seek()` at
  `50a60f91` (unchanged on owner tip `5659cee6`). `movieAudio_.seek(clamped)`
  runs before `player_.seek(seconds)`, and `VideoPlayer::seek()` calls
  `resetEpoch(seconds, true)` -> `audioClock_->onSeek(clamped)`
  (`src/video/video_player.cpp:147`), which sets `baseSeconds = clamped`,
  `hardwareFrames = 0`, `debtFrames = 0`
  (`src/video/ps4_audio_clock.cpp:366`). Between the feeder unlock inside
  `movieAudio_.seek()` and `onSeek()`, `ps4AudioClock_` is still available and
  playing, so the audio callback renders grains from the **new** PCM cursor
  and calls `submitGrain()` against the **old** epoch. `onSeek()` then discards
  those hardware frame increments while the PCM source has already advanced
  256 (or more) frames. Result: the grain is mixed into the stale device
  timeline, and every subsequent grain is ahead of the seek target by the
  consumed frames for the rest of playback (audio leads video).
* Repro: new `e6` block in `tests/runtime/movie_audio_playback_tests.cpp`
  (200 seeks alternating 0.5 s / 0.25 s on original `T_EVENT_010_090.mp4`,
  while a worker thread renders 256-frame grains through
  `video.movieAudio().renderFloat()`). Invariant after each seek (worker
  joined): `source.timelinePositionFrames() - targetFrame ==
  clock.hardwareFrames()`.
* Unfixed source (test present), 3 runs:
  * `seek_race_buggy_run1.log`: `mismatches=149/200 stale_epoch_frames=44016`
  * `seek_race_buggy_run2.log`: `mismatches=181/200 stale_epoch_frames=65600`
  * `seek_race_buggy_run3.log`: `mismatches=158/200 stale_epoch_frames=55024`
* Fixed source, 3 runs: `mismatches=0 stale_epoch_frames=0 checks=9986
  failures=0` (`seek_race_fixed_run{1,2,3}.log`).
* Fix: in `VideoService::seek()`, when `config_.audioSync ==
  AudioSyncMode::Ps4AudioOutClock` and `ps4AudioClock_.isPlaying()`, call
  `ps4AudioClock_.setPlaying(false)` **before** `movieAudio_.seek()`, keep it
  gated through `player_.seek()` (`onSeek`) and `movieAudio_.clearRepayment()`,
  then `setPlaying(true)` if it was playing (restored on the failure paths).
  While gated, feeder grains emit silence and consume no PCM; the
  `onSeek()` + `clearRepayment()` pair establishes the new epoch cleanly
  before playback resumes.

### Confirmed defect (fixed on this branch): in-flight grain reclassified across pause/resume

* Location: `src/video/movie_audio_output.cpp` `renderGrainLocked()`
  (`50a60f91`): paused branch called `clock->submitGrain(frames, 0)`; playing
  branch called `clock->submitGrain(frames, content)`. `submitGrain()` reads
  `flags_` at submission time, so:
  * a paused grain rendered while `!playing` but submitted after a concurrent
    `setPlaying(true)` is counted as a 256-frame device grain with 0 content:
    `hardwareFrames` advances with silence and `debtFrames` grows by 256 (false
    underrun debt; observed in the first fix attempt as 106/200 seek mismatches
    with negative cursor delta before the clock semantics were fixed).
  * a playing grain whose PCM was already consumed but submitted after a
    concurrent `setPlaying(false)` is dropped from the timeline, desynchronising
    the PCM cursor from `hardwareFrames`.
* Fix: added `Ps4AudioOutClock::notePausedGrain(uint32_t frames)` (counts
  `pausedGrains` only, never advances timeline even if resume races in) and
  `Ps4AudioOutClock::submitPlayingGrain(uint32_t frames, uint32_t
  contentFrames)` (counts timeline whenever the clock is still available, even
  if pause races in; if unavailable, counts as paused). Shared bookkeeping
  factored into private `submitPlayingGrainLocked()`; existing
  `submitGrain()` behaviour for smoke/tests unchanged. Feeder now calls the
  state-explicit methods. Added deterministic clock checks in
  `tests/video/ps4_movie_audio_tests.cpp` covering paused-grain/resume,
  playing-grain/pause, and unavailable device.

### Verified non-issues / evidence audit

* **No audio-failure flag bug in `Ps4RuntimePorts::prepareTitle()`**:
  `video_config.movieAudioEnabled = impl_->config.enable_audio` at
  `src/ps4_app/ps4_runtime_ports.cpp:483` is only reached after audio
  `openWithCallback()` + `start()` succeed; failure returns false earlier
  (`audio_fail_reason` branch, lines 353–404). So the flag is not left true
  after a failed audio start.
* **Boot-logo test `audio_updates=31` is a test artifact, not a production
  defect**: `dg_ps4_boot_logo_video_tests` creates a VideoService without a
  live AudioOut callback; the wall-clock fallback after the 0.5 s stall timeout
  explains the 31 audio-driven ticks. Production starts audio before
  VideoService; owner/helper E2E logs show 2433/2433 audio-driven logo ticks.
  Unchanged by this patch.
* **Original media facts (independent sweep)**: 85 movies; 84 with AAC audio;
  `T_FAM_RULE_CUTIN.mp4` (index 51) has no audio; 81/84 audio tracks are pure
  digital silence in both original and prepared pack (peak 0, rms 0, identical
  PCM sha256); only `T_PRERENDER_OP_EN/JP/SC.mp4` (indices 68/69/70) are
  non-silent (original PCM `4a828b2f...`, 1,946,000 frames, peak 32768, rms
  13461.96; prepared PCM `47bc16eb...`, rms 13385.19). Therefore movie0/movie01
  silence is the original content, not a transcode bug. FFmpeg goldens:
  `logo_{en,jp,sc}.s16le` 7,784,000 B `4a828b2f...`, `movie0.s16le` 208,000 B
  `6c723ebf...`.
* **Prepared pack/manifest parity**: regenerated
  `work/a37/fix05/prepared_720` (85/85 passed, pack digest
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa` = a2).
  Compared my manifest to committed
  `reports/evidence/fix05/agent2/prepared_720_manifest.json`: same schema, all
  85 `videos` entries identical (0 diffs); only `generated_utc`, `out_dir`,
  `wall_seconds` differ (source manifest sha differs only in its generated_utc).
* **Evidence SHA lists verified (CRLF caveat, not content mismatch)**:
  `reports/evidence/fix05/agent2/SHA256SUMS.txt`: the 6 tracked text files match
  at LF bytes; `shader-manifest.json` claimed `8cfd506e...` equals sha256 of
  the same committed manifest after CRLF transcoding (committed LF blob hash
  `456d857f33c8ecf9...`, 2954 B, identical to `p92-agent54/final/`). Same CRLF
  case for owner `reports/evidence/fix05/owner/orbis/shader-manifest.json`,
  `drunken_goddess.readelf-header.txt`, `drunken_goddess.pkg-build.txt`.
  Untracked build artifacts (24/31 agent2 entries; 17/27 owner orbis entries:
  pkg, ELF/oelf/eboot, archives, 7 shader `.sb` files, build logs) are absent
  from git and cannot be re-hashed on this RDP; a2's ELF `91a2b605...` (10,142,496
  B) and owner tip's ELF `eb2b055f...` (10,182,712 B) are different builds as
  expected. Console/hardware behavior remains **PENDING**.
* **Residual noted, not changed**: `VideoService::setPlaybackRate()` updates
  `player_` and `audioMasterClock_` but not the PS4 audio device rate (audio
  clock stays 1x for audio-bearing movies). No production caller requesting
  non-1.0 rate was found in `src/ps4_app`/`src/runtime`; document if rate
  control is needed. No PS4 hardware or Orbis toolchain exists on this RDP, so
  verification here is host-only.

## Changes

* `src/runtime/video_service.cpp` — gate `ps4AudioClock_` around movie-audio
  seek reposition/onSeek/clearRepayment and restore playing state (incl.
  failure paths).
* `src/video/ps4_audio_clock.h`, `src/video/ps4_audio_clock.cpp` — add
  `notePausedGrain()`, `submitPlayingGrain()`, private
  `submitPlayingGrainLocked()`; legacy `submitGrain()` semantics unchanged.
* `src/video/movie_audio_output.cpp` — feeder uses state-explicit clock calls
  for paused and playing grains.
* `tests/runtime/movie_audio_playback_tests.cpp` — e6 concurrent seek race
  regression test (worker thread + 200 seeks, PCM cursor vs clock invariant).
* `tests/video/ps4_movie_audio_tests.cpp` — clock unit checks for state-explicit
  grain accounting across pause/resume and unavailable device.
* `reports/evidence/fix05/agent37/` — before/after logs, baseline/final suite
  logs, owner-tip logs, audio loudness sweep JSON, `README.md`.
* `reports/helpers/fix05-agent-37.md` — this report.

## Verification

All commands run from `C:\dgps4-a37\work\a37\fix05` (`build_host` configured
with `-DDG_BUILD_TESTS=ON -DDG_VIDEO_ENABLE_FFMPEG=OFF
-DDG_VIDEO_ENABLE_OPENH264=ON -DDG_VIDEO_ENABLE_AAC=ON` and pinned host libs).
Environment: `DG_VIDEO_ORIGINAL_DIR=C:/dgps4-cache/analysis/video`,
`DG_VIDEO_MOVIE_DIR=.../prepared_720/movies`,
`DG_MOVIE_AUDIO_PCM_DIR=.../ffmpeg_pcm`, `DG_FIX05_LOGO_MP4=<original logo>`.

* **Baseline (unmodified `50a60f91`)** `run_suites.ps1`: all 10 suites rc=0,
  matching a2 (`reports/evidence/fix05/agent37/baseline_run_suites_console.log`):
  `dg_video_tests` 1117 checks; `dg_movie_audio_tests` 2755/0;
  `dg_movie_audio_source_tests` 72804/0 (85 files, 84 checked, 336 seeks);
  `dg_movie_audio_runtime_tests` 35/0 (blocks=7602 frames=1946112
  pcm_frames=1946000 clock_s=40.544 telemetry.callbacks=7607
  pcm_mismatches=0); `dg_movie_audio_playback_tests` 9780/0 (movie_68 FNV
  `b0ce52ee0aa98ed8`, original logo sha `ca3949c3...`); `dg_runtime_tests`
  ALL TESTS PASSED; `dg_ps4_video_presentation_tests` 683/0;
  `dg_ps4_boot_logo_video_tests` PASS 168 checks (real logo 1920x1080 24fps 973
  frames, presented=973, uploads=973, ends=1, frame0 RGBA
  `32731f4b...`/last `d7489c5f...`); `dg_ps4_boot_logo_present_tests` PASS 126
  (mid_frame=480, mid_nonblack=2304/2304, final_nonblack=0/2304);
  `dg_video_ps4_tests` PASS 24002 checks.
* **Buggy repro**: 3 runs 149–181/200 seek mismatches (see Findings; logs
  `seek_race_buggy_run{1,2,3}.log`).
* **Fixed, all 10 suites** `run_suites.ps1 -Prefix final2` rc=0
  (`reports/evidence/fix05/agent37/final_run_suites_console.log`):
  `dg_video_tests` 1117 checks; `dg_movie_audio_tests` **2765**/0 (+10 new
  clock checks); `dg_movie_audio_source_tests` 72804/0;
  `dg_movie_audio_runtime_tests` 35/0 (blocks=7602 frames=1946112
  pcm_frames=1946000, pcm_mismatches=0); `dg_movie_audio_playback_tests`
  **9986**/0 (+206 checks; `seek_audio_race: seeks=200 ... mismatches=0
  stale_epoch_frames=0`, original logo sha `ca3949c3...`); `dg_runtime_tests`
  ALL TESTS PASSED; `dg_ps4_video_presentation_tests` 683/0;
  `dg_ps4_boot_logo_video_tests` PASS 168 checks (973/973 presented, uploads
  973, ends=1); `dg_ps4_boot_logo_present_tests` PASS 126 (mid 2304/2304
  non-black, final 0/2304); `dg_video_ps4_tests` PASS 24002 checks.
* **Owner tip compatibility** (`origin/agent-44/fix05 @ 5659cee6`): patch
  applied cleanly in detached worktree; built with same host options;
  `dg_movie_audio_tests` PASS 2765/0; `dg_movie_audio_playback_tests`
  checks=9986 failures=0, `seek_audio_race: seeks=200 ... mismatches=0`
  (`owner_tip_*.log`).
* **Original-vs-port facts**: audio loudness sweep JSON, prepared manifest
  comparison, FFmpeg PCM hashes as listed in Findings and evidence `README.md`.

## Handoff / Next steps

* Owner a44: cherry-pick/merge `agent-37/help-fix05` onto `agent-44/fix05`
  (clean apply on `5659cee6`) — 4 source files + 2 test files, no API breaks
  (`submitGrain()` retained). Rebuild Orbis ELF/pkg and re-run console smoke;
  host-only proof here cannot substitute for PS4 hardware verification.
* Remaining PENDING (unchanged): real PS4 console boot/video/audio crash
  verification; on-console confirmation that the 3 non-silent boot logos play
  audio/video in sync; validation of untracked ELF/pkg artifacts from a2/owner
  builds (not present in git).
* Optional follow-up: decide whether `ps4_runtime_ports` should call
  `setAudioAvailable(false)` on mid-run audio device failure (currently the
  VideoPlayer 0.5 s stall fallback handles a stalled clock, but boot-slice
  fixed-dt loop would run non-realtime), and whether `setPlaybackRate()` should
  reject non-1.0 rates for `Ps4AudioOutClock` audio-bearing movies.
