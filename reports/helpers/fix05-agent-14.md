# fix05 — agent-14 helper: seek/audio-callback atomicity fix + a12 loop-wrap integration verification

Branch: `agent-14/help-fix05` (worktree `C:\dgps4-a14\work\fix05-a14`), merges `origin/agent-44/fix05`
@ `5659cee6` (owner candidate: 50a60f91 + a12 `634004f0` loop-wrap + a26 localized logos + a39 routing +
a48 FFmpeg parity) onto `639916bc` (a2 host candidate). Own product/test commits sit on top.
Review target: the integrated fix05 candidate built on host with OpenH264 v2.6.0 + FDK-AAC v2.0.3.
Evidence: `reports/evidence/fix05/agent14/`; probes: `tools/ps4/fix05/agent14/`.

## Summary

Independent debug/review of the integrated fix05 candidate, focused on the audio-callback vs game-thread
concurrency boundary that neither a10 (clock unit) nor a12 (single-threaded loop regression) exercised. Two
real defects were reproduced with deterministic-invariant host probes and fixed in product code, each with a
regression test. No placeholders, no rubber-stamping, no duplicated work on routing/payload/boot/Orbis.

1. **`VideoService::seek()` vs audio callback race (FIXED).** In the candidate, `movieAudio_.seek()` released
   the feeder lock after `source->seekTo()`, then `player_.seek()` called `ps4AudioClock_.onSeek()` later.
   An audio callback grain rendered in that window consumed 256 frames of NEW-position PCM and submitted
   them to the OLD clock epoch; `onSeek()` then zeroed `hardwareFrames_`, so those content frames vanished
   from the device timeline and the PCM cursor stayed permanently ahead of the video clock. Old-epoch
   repayment debt could also drop 16 frames of new-position PCM before `clearRepayment()`. Fix: atomic
   `MovieAudioGrainFeeder::seekAndResetClock()` / `MovieAudioPlayback::seekAndResetClock()` holding the feeder
   lock across `source->seekTo()`, feeder reset/counters and `clock->onSeek(mediaSeconds)`;
   `VideoPlayer::seek(seconds, notifyAudio=true)` lets `VideoService::seek` suppress the duplicate
   `onSeek`. Pre-fix repro: 53/60 bounded trials mismatched (delta 512/1024 frames); post-fix: 0/400
   mismatches, all counters exact.

2. **Residual race in the a12 loop-wrap debt clear (FIXED).** a12's loop wrap called
   `movieAudio_.start(loopPosition)` then `ps4AudioClock_.clearDebt()` then `movieAudio_.clearRepayment()`
   as three separate steps. A callback grain that rendered between the feeder restart unlock and
   `clearDebt()` submitted NEW-lap PCM while OLD-lap underrun debt was still live: `submitGrain()` returned
   `repay=16`, incrementing `clock.repaidFrames`, and a following grain could drop 16 frames of new-lap PCM
   before `clearRepayment()`. Fix: atomic
   `MovieAudioGrainFeeder::restartAndClearClockDebt()` / `MovieAudioPlayback::startAndClearClockDebt()`
   (source `seekTo` + pending-repayment reset + `clock->clearDebt()` under one feeder lock, clock timeline
   unchanged) used by the loop-wrap path. Probe (production `Ps4AudioOutClock` + `MovieAudioGrainFeeder`):
   old 3-step sequence reproduced the defect in 1/200 and 2/2000 trials (up to 240 frames dropped or paid
   back on new-lap PCM); atomic sequence 0/2000, PCM contiguous.

3. **a12 loop-wrap fix independently verified.** Rebuilt a12's standalone regression test
   (`tools/ps4/fix05/agent12/loop_wrap_debt_regression_test.cpp`) against the merged candidate's production
   `ps4_audio_clock.cpp` + `movie_audio_output.cpp`: OLD `start(0.0)+keepDebt` error range -512..+1872
   frames (-10.67..39.00 ms); NEW `start(local)+clearDebt` error 0.00..0.00 ms; `clearDebt()` primitive
   256 -> 0 with repay 16 -> 0; PASS. The candidate also keeps e2 loop test passing in
   `dg_movie_audio_playback_tests` (973/… loop checks inside the 10,101-check suite).

4. **Host verification.** Full host build (OpenH264 + FDK-AAC) exit 0; `dg_movie_audio_playback_tests`
   10,101 checks / 0 failures on 3/3 runs with real original movies; full `ctest` run recorded below;
   `reports/evidence/fix05/agent14/` has the raw logs.

## Findings

### F1 — `VideoService::seek()` audio-callback race (candidate `50a60f91`/`5659cee6`)

Code path (pre-fix `src/runtime/video_service.cpp`): `movieAudio_.seek(clamped)` (`feeder_.seek` ->
`restart` with lock around `source->seekTo`, unlock, re-lock only to `++stats_.seeks`) then
`player_.seek(seconds)` -> `resetEpoch` -> `audioClock_->onSeek(clamped)` (`base=clamped`,
`hardwareFrames_=0`, `debtFrames_=0`), then `movieAudio_.clearRepayment()`.

Interleaving proven by `tools/ps4/fix05/agent14/seek_race_probe.cpp` (real original movie0
`T_EVENT_010_090.mp4`, sha256 `6a3a400293abac597c005ab48116e9380af06002ffadc2f872a149e7b6a6e68d`,
52,000 presented frames, FDK-AAC source + fake 20-frame/2 s video through real `VideoService`):

1. Game thread: `feeder.seek()` holds feeder lock, `source->seekTo(target)`, unlocks.
2. Audio thread: renders a 256-frame grain from the NEW source position, calls `clock->submitGrain(256,256)`
   which increments OLD `hardwareFrames_` (e.g. 256) and `contentFrames`.
3. Game thread: `player_.seek()` -> `clock.onSeek(target)` zeroes `hardwareFrames_` (loses the grain's 256
   device frames) and resets the epoch. PCM source cursor is now 256 (or N*256) frames ahead of the clock.
4. Invariant checked at quiescence: `source.timelinePositionFrames() == targetFrame + clock.hardwareFrames()`.

- Pre-fix bounded probe (60 trials, target 12,800 frames, audio thread bounded to 64 grains/trial so EOF
  cannot mask the defect): **53/60 mismatches**, all delta 512 or 1024 frames (2–4 leaked grains; audio
  content cursor ahead of device clock = permanent A/V offset of 10.7–21.3 ms per seek, plus old-debt
  repayments), `repayDropped=0 partial=0 starved=0`, exit 1.
  Log: `reports/evidence/fix05/agent14/seek_race_prefix_50a60f91.log` and
  `seek_race_prefix_400trials_50a60f91.log` (earlier unbounded run: 400 trials, 375 mismatches, up to
  3,568 repayment-dropped frames and runaway grain counts once the audio thread outran EOF).
- Post-fix (atomic `seekAndResetClock` + `player_.seek(seconds, notifyAudio=false)`): **0/400 mismatches**,
  maxDelta 0, 25,600 audio grains = 25,600 clock grains, 6,553,600 content frames, 0 repay-dropped,
  0 partial, 0 starved, exit 0. Log: `seek_race_postfix_400trials.log`.

Fix preserves all existing e1/e2 counter expectations: `movieAudio().stats().seeks +1`,
`stats().restarts +1`, `ps4AudioClock().stats().seeks +1`, source `seeks() +1`, `onSeek` called exactly
once (now inside the feeder lock), clock `base == target`, `hardwareFrames == 0`. Lock order is feeder ->
clock on both threads (`renderGrainLocked()` -> `submitGrain()` and `seekAndResetClock()` -> `onSeek()`);
no inverse order exists, so no deadlock.

### F2 — Loop-wrap debt-clear race in a12 integration (`634004f0` path)

a12's fix is correct in intent and verified single-threaded, but the sequence
`movieAudio_.start(loopPosition)` -> `ps4AudioClock_.clearDebt()` -> `movieAudio_.clearRepayment()` leaves a
window between the feeder unlock (end of `restart`) and `clearDebt()`:

1. Callback grain renders new-lap PCM at `loopPosition`; `clock->submitGrain(256,256)` sees old-lap
   `debtFrames_` (e.g. 256 from tail silence) and returns `repay=16`; `repaidFrames += 16`,
   `pendingRepay_ = 16`. Those 16 frames are paid back from new-lap timeline debt that was cleared right
   after, so the device clock and PCM content diverge.
2. If a second grain renders between `clearDebt()` and `clearRepayment()`, it drops 16 frames of new-lap
   PCM (`repayFramesDropped += 16`) — an irreversible audio skip of 0.33 ms per event.

Probe `tools/ps4/fix05/agent14/loopwrap_debt_race_probe.cpp` seeds debt via `clock.submitGrain(256,0)` and
gates a hammer callback thread inside the source `seekTo` (so it is blocked on the feeder lock when the
restart unlock happens), then compares the delegated pre-fix 3-step sequence with the atomic method on
production `Ps4AudioOutClock` + `MovieAudioGrainFeeder` + ramp source:

- 200 trials: OLD `bugTrials=1 repaidTrials=1 dropTrials=1 maxDroppedFrames=128`; NEW `bugTrials=0
  repaidTrials=0 dropTrials=0 pcmBad=0`.
- 2,000 trials: OLD `bugTrials=2 repaidTrials=2 dropTrials=2 maxDroppedFrames=240`; NEW `bugTrials=0
  repaidTrials=0 dropTrials=0 pcmBad=0`. Logs: `loopwrap_debt_race_probe_200trials.log`,
  `loopwrap_debt_race_probe_2000trials.log`.

Fix: `restartAndClearClockDebt()` performs `source->seekTo`, `pendingRepay_=0`, `trimRemaining_=0`,
`++stats_.restarts`, and `clock->clearDebt()` while holding the feeder lock (no `onSeek`, timeline stays
monotonic; lock order feeder -> clock as above). `VideoService` loop wrap now calls
`movieAudio_.startAndClearClockDebt(loopPosition, &ps4AudioClock_, &audioError)`; `clearRepayment()` is
kept as an inexpensive defense-in-depth no-op.

### F3 — a12 loop-wrap fix verification

`tools/ps4/fix05/agent12/loop_wrap_debt_regression_test.cpp` compiled with the candidate's production
`src/video/ps4_audio_clock.cpp` + `src/video/movie_audio_output.cpp`:

```
fix05 agent-12 loop-wrap A/V parity regression (clock+feeder real units): rate=48000 grain=256 duration_frames=47872 audio_frames=45472 tail_deficit=2400 frames (50.0 ms)
OLD start(0.0)+keepDebt: wrap_hw=48384 eps_frames=512 debt_at_wrap=2912 local=0.010667s | lap2 grains=150 err_frames[min=-512 max=1872 final=1872] (-10.67..39.00 ms) debt_after=512 ramp_ok=1
NEW start(local)+clearDebt: wrap_hw=48384 eps_frames=512 debt_at_wrap=2912 local=0.010667s | lap2 grains=150 err_frames[min=0 max=0 final=0] (0.00..0.00 ms) debt_after=0 ramp_ok=1
clearDebt primitive: debt_after_underrun=256 repay_before=16 debt_after_clear=0 repay_after_clear=0 hw_delta=512 t_delta=0.010666667s available=1 playing=1 -> PASS
RESULT: new_aligned=1 old_broken=1 clearDebt_primitive=1 timeline_monotonic=1 -> PASS
```

Log: `reports/evidence/fix05/agent14/a12_loop_wrap_regression.log`. The VideoService-level e2 loop test in
`dg_movie_audio_playback_tests` also passes with real movie0 audio (post-loop grain matches ref PCM frame
0, clock monotonic 48,384 frames, restarts==2 before our F2 change and still passes after it).

### Scope, non-duplication, limits

- Not duplicated (owned by peers, covered by the same host ctest sweep): a39 movie-command routing
  (`dg_ps4_movie_command_routing_tests`), a48 FFmpeg A/V parity (`dg_fix05_av_parity_tests`), a26
  localized boot logos (`dg_boot_logo_av_integration_tests`), a2's host suite, owner's Orbis ELF/PKG build.
- **Console-PENDING:** this RDP has no PS4 hardware and no Orbis/OpenGNM toolchain; physical console
  AudioOut callback behavior, GNM present, packaged `/app0` playback, and real-device A/V drift after
  seek/loop remain unverified on hardware. Nothing in this report claims console PASS.
- **Prepared-pack tests skipped:** `DG_VIDEO_MOVIE_DIR` (uniform720 prepared pack) is absent on this
  RDP; `playback_prepared` skipped by design. Original-media path tested (`DG_VIDEO_ORIGINAL_DIR`).
- Host build warnings observed only in untouched `src/gameplay/fam_asset_catalog.cpp` (`-Wdangling-reference`,
  2 lines); no warnings from changed files.

## Changes

Product (all on `agent-14/help-fix05`, merged over owner candidate `5659cee6`):

- `src/video/movie_audio_output.h/.cpp`: new
  `MovieAudioGrainFeeder::seekAndResetClock(double, Ps4AudioOutClock*, std::string*)` and
  `MovieAudioGrainFeeder::restartAndClearClockDebt(double, bool, Ps4AudioOutClock*, std::string*)`;
  both hold the existing spinlock across source seek + counters + clock call. Existing `seek/restart`
  behavior unchanged.
- `src/runtime/movie_audio_playback.h/.cpp`: new `seekAndResetClock()` and
  `startAndClearClockDebt()` wrappers (check `attached_`, update `lastError_`).
- `src/video/video_player.h/.cpp`: `bool seek(double seconds, bool notifyAudio = true)` forwards
  `notifyAudio` to `resetEpoch()`; default preserves behavior for all existing callers/tests.
- `src/runtime/video_service.cpp`: `seek()` uses atomic `seekAndResetClock` when movie audio is active and
  calls `player_.seek(seconds, /*notifyAudio=*/!movieAudioActive)`; loop wrap uses
  `startAndClearClockDebt()` (atomic source restart + clock debt clear) instead of
  `start()` + `clearDebt()` + `clearRepayment()`.
- `tests/runtime/movie_audio_playback_tests.cpp`: +262 lines: `testSeekAudioThreadAtomicity()` (real movie0
  through `VideoService` with hammering audio thread for 24 trials, asserts the cursor/clock invariant,
  counters, zero partial/starved/repay) and `testLoopWrapDebtAtomicity()` (gated-hammer
  `MovieAudioGrainFeeder` + `Ps4AudioOutClock` + ramp source for 16 trials, asserts debt 0, repaid 0,
  dropped 0, contiguous PCM from loop position) plus unattached-precondition checks.

Tools / evidence (committed, small):

- `tools/ps4/fix05/agent14/seek_race_probe.cpp`, `loopwrap_debt_race_probe.cpp`.
- `reports/evidence/fix05/agent14/`: `seek_race_prefix_50a60f91.log`,
  `seek_race_prefix_400trials_50a60f91.log`, `seek_race_postfix_fixed.log`,
  `seek_race_postfix_400trials.log`, `loopwrap_debt_race_probe_200trials.log`,
  `loopwrap_debt_race_probe_2000trials.log`, `a12_loop_wrap_regression.log`,
  `movie_audio_playback_tests_postfix.log`, `movie_audio_playback_tests_run1..3.log`,
  `host_build_final.log`, `ctest_postfix.log`, `ctest_final.log`. (All `.log` files are force-added
  because the repo `.gitignore` ignores `*.log`; same convention as peer `reports/evidence/fix05/agent12/`.)

No original media or binaries were committed; the original movie used by the probe/test stays in
`work\media\original` (never staged).

## Verification

Toolchain on this RDP: MinGW-w64 `g++ 14.2.0` (`x86_64-posix-seh-rev2`), CMake `3.31.6`,
Ninja `1.13.2`; host OpenH264 v2.6.0 static lib `work\deps\oh264-host\libdg_openh264.a`, FDK-AAC v2.0.3
static lib `work\deps\aac-host\libdg_aac.a`; build dir `C:\dgps4-a14\work\build-fix05-a14b`
(Ninja Release, `-DDG_BUILD_TESTS=ON -DDG_VIDEO_ENABLE_OPENH264=ON -DDG_VIDEO_ENABLE_AAC=ON` plus the
OpenH264/FDK-AAC include+library cache entries above).

| Check | Command (cwd `C:\dgps4-a14`) | Result |
|---|---|---|
| Host build | `ninja -C work\build-fix05-a14b -j 8` | exit 0 (79 targets rebuilt/relinked; log `host_build_final.log`) |
| Pre-fix seek race repro | `a14_seek_race_probe.exe 60` with `DG_VIDEO_ORIGINAL_DIR=C:\dgps4-a14\work\media\original` | 53/60 mismatches, delta 512/1024, exit 1 |
| Post-fix seek race | `a14_seek_race_probe.exe 400` same env | 0/400 mismatches, 25,600 grains, 6,553,600 content frames, 0 drops, exit 0 |
| Loop-wrap debt probe | `a14_loopwrap_race_probe.exe 200` and `2000` | OLD bug 1/200 and 2/2000 trials (max 128/240 dropped frames); NEW 0/2000, PCM contiguous, exit 0 |
| a12 regression | `g++ -std=c++17 -O2 -I src tools/ps4/fix05/agent12/loop_wrap_debt_regression_test.cpp src/video/ps4_audio_clock.cpp src/video/movie_audio_output.cpp -o a14_a12_loop_wrap_test.exe && a14_a12_loop_wrap_test.exe` | PASS (`new_aligned=1 old_broken=1 clearDebt_primitive=1 timeline_monotonic=1`), exit 0 |
| Playback suite (real originals) | `dg_movie_audio_playback_tests.exe` ×3 with `DG_VIDEO_ORIGINAL_DIR` | 10,101 checks, 0 failures each run; `playback_originals: logo frames=1946000 grains=7602 sha256=ca3949c3...`; exit 0 (prepared pack skipped, env absent) |
| Full host ctest | `ctest --test-dir work\build-fix05-a14b --output-on-failure -j 4` with `DG_VIDEO_ORIGINAL_DIR` | **207/207 passed, 0 failed**, total 249.82 s; includes `dg_movie_audio_playback_tests` (2.88 s), `dg_movie_audio_source_tests`, `dg_movie_audio_runtime_tests`, `dg_video_ps4_tests` (113.75 s), `dg_fix05_av_parity_tests` (245.92 s), `dg_boot_logo_av_integration_tests` (249.79 s), `dg_ps4_movie_command_routing_tests` (24.74 s), `dg_runtime_tests`, `dg_ps4_runtime_*`, `dg_ps4_video_presentation_tests`; log `ctest_final.log` |

Real original movie0 identity used by the seek probe/test:
`PUKEY_GODDESS_SHOT_TRICK\Content\Bacchus\Movie\Event\T_EVENT_010_090.mp4`, 52,000 presented audio
frames, SHA-256 `6A3A400293ABAC597C005AB48116E9380AF06002FFADC2F872A149E7B6A6E68D`; original media tree
(85 files, 484,012,981 bytes) from `work\media\original` (no `C:\dgps4-cache` on this RDP).

## Handoff / Next steps

- Owner/coordinator: fast-forward or cherry-pick `agent-14/help-fix05` (merge commit `eafb034a` +
  fix commit) into `origin/agent-44/fix05` / main. No API break: `VideoPlayer::seek` gained a defaulted
  parameter; feeder `seek/restart` untouched.
- Rebuild the PS4 Orbis ELF/PKG after merging so the final package contains both atomic fixes, then on
  physical PS4 (console-PENDING): play movie0, scrub/seek repeatedly while audio is playing, and confirm
  no A/V drift accumulates (expected: clock/media time restarts at target, first grains match target-frame
  PCM); loop a short clip with an audio-shorter-than-video tail and confirm lap-2 PCM starts at the loop
  position with no 16-frame skips (`repaidFrames` not incremented by new-lap grains).
- If a prepared uniform720 pack becomes available, set `DG_VIDEO_MOVIE_DIR` and re-run
  `dg_movie_audio_playback_tests.exe` to cover `playback_prepared` (skipped here).
- Remaining known console-PENDING items from the owner report (GNM present, AudioOut hardware callback
  latency, packaged `/app0` movie playback, performance) are unchanged by this helper branch.
