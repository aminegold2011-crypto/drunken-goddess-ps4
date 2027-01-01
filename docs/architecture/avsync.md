# A/V sync master clock and presentation scheduler

> **Historical wave 1-4 host module retained on `main`.** Not evidence of the
> final wave-5 real A/V path; wave-5 work is branch-only and console PENDING.
> Current status: [project_status.md](../project_status.md); release notes:
> [RELEASE_NOTES.md](../RELEASE_NOTES.md).

Status: implemented for the clean-room PS4 port (`src/avsync/`, `tests/avsync/`).
Owner task: `r09` (agent-17). No original game media is stored in git; all test
video/PCM fixtures are synthetic and generated at runtime in temporary
directories or the build directory.

## 1. Scope

`dg::avsync` ties the three runtime timelines together on one master clock:

- **d06 audio** (`dg::audio::Mixer` / `AudioBackend`) renders PCM frames and
  reports the rendered frame count; when audio is available, samples are the
  authoritative media timeline.
- **d11 video** (`dg::video::VideoPlayer`) selects frames from the smoothed
  timeline through the `dg::video::AudioClock` bridge, stages/uploads them via
  callbacks and an optional `dg::video::VideoFrameUploader` sink.
- **d08 core loop** (`dg::core::GameLoop`) receives the presentation-time delta
  of each tick and runs fixed-step simulation plus an interpolated render.
- **d04 renderer** integration is provided as `RendererVideoUploader`, which
  turns uploaded RGBA8 frames into a `dg::render::Renderer` texture.

The module is platform-independent C++17. The host build uses a manual timer,
recording uploader and software renderer for fully deterministic tests; on PS4
only the `PlatformTimer`, audio sink and renderer/decoder hooks change.

## 2. Files

| File | Contents |
| --- | --- |
| `platform_timer.h/.cpp` | `PlatformTimer` interface, `SystemPlatformTimer` (monotonic nanos from `dg::platform`), `ManualPlatformTimer` for deterministic tests. |
| `audio_master_clock.h/.cpp` | `AudioMasterClock`, `AudioMasterClockConfig`, `ClockSnapshot`, `ClockStats`, `ClockMaster` (`Paused`/`AudioSamples`/`PlatformTimer`). |
| `video_clock_bridge.h/.cpp` | `VideoAudioClockBridge`, adapts `AudioMasterClock` to `dg::video::AudioClock`. |
| `frame_stage.h` | `StagedFrame`, `FrameUploadResult`, `FrameStageCallback`, `FrameUploadCallback`. |
| `presentation_scheduler.h/.cpp` | `PresentationScheduler`, `SchedulerConfig`, `SchedulerStats`, `SchedulerTickReport`, `SchedulerState`. |
| `renderer_video_uploader.h/.cpp` | d04 integration: `RendererVideoUploader : dg::video::VideoFrameUploader`. |
| `runtime_integration.h/.cpp` | r01 helpers: `MixerClockPump`, `openHostVideoOnScheduler`. |
| `CMakeLists.txt` | `dg_avsync` (`dg::avsync`) target; links `dg_video dg_render dg::platform` publicly and `dg::audio` + `dg_core_state`/`dg_core_loop` privately. |
| `tests/avsync/` | Standalone deterministic test executable `dg_avsync_tests`. |

## 3. Master clock (`AudioMasterClock`)

### 3.1 Configuration and sanitization

`AudioMasterClockConfig` defaults: `sampleRate=48000`, `audioAvailable=true`,
`playbackRate=1.0`, `stallTimeoutSeconds=0.5`, `maxSlewRate=0.05`,
`hardResyncThresholdSeconds=0.25`. `AudioMasterClock::sanitize()` normalizes
bad input:

- `sampleRate == 0` -> `48000` (other non-zero rates are kept as given).
- `playbackRate` non-finite or `<= 0` -> `1.0`.
- `stallTimeoutSeconds` non-finite -> `0.5`; negative -> `0.0` (disables the
  stall guard).
- `maxSlewRate` non-finite -> `0.05`; otherwise clamped to `[0.0, 0.5]`.
- `hardResyncThresholdSeconds` non-finite -> `0.25`; negative -> `0.0`
  (disables snapping; all residuals are slewed).

`playbackRate` only scales time while the platform timer is master (audio
unavailable, stall fallback or underrun). While audio samples are master the
content timeline advances at 1.0 content second per second because rendered
sample counts already reflect the rate at which audio is produced.

### 3.2 Per-update algorithm

`AudioMasterClock::update()` is called once per presentation frame on the
control thread and returns the updated `ClockSnapshot`:

1. `realDt = now - lastTimerSeconds` from the injected `PlatformTimer`; invalid
   or negative deltas become `0`. `lastTimerSeconds` is always advanced.
2. **Paused**: `pausedUpdates++`, nothing advances. The snapshot reports
   `master=Paused`, `running=false`, `effectiveRate=0`, zero deltas.
3. **Running**:
   - `activePlatformSeconds += realDt`;
     `platformExpectedSeconds = epochBase + activePlatformSeconds`.
   - `audioSeconds = epochBase + renderedFrames / sampleRate` (the raw sample
     timeline; `renderedFrames` is the accumulated atomic counter).
   - `driftSeconds = audioSeconds - platformExpectedSeconds` (when audio is
     available), `driftPpm = drift / activePlatformSeconds * 1e6`.
   - A pending `notifyUnderrun()` signal sets `underrunActive`; any new sample
     progress clears `underrunActive` again.
   - Master selection:
     - **Audio unavailable**: `PlatformTimer` at `playbackRate`;
       `platformFallbackUpdates++`.
     - **Underrun active**: `PlatformTimer` at `playbackRate`,
       `audioStalled=true`, `stallSeconds += realDt`,
       `platformFallbackUpdates++`. The raw audio counter is still advanced by
       whatever the sink reports, if anything.
     - **New samples rendered** (at least one frame since last update):
       - First sample of an epoch: presentation snaps to `audioSeconds`
         (initial lock, not a hard resync).
       - Otherwise `residual = audioSeconds - (presentation + realDt)`.
       - If `hardResyncThresholdSeconds > 0` and `|residual|` exceeds it:
         presentation snaps to `audioSeconds`, `hardResyncs++`, `slewRate=0`.
       - Else `correction = clamp(residual, +/- maxSlewRate * realDt)`,
         `presentation = presentPrev + realDt + correction`,
         `slewRate = correction / realDt` (for `realDt == 0`, hold the previous
         presentation and report zero slew).
       - `stallSeconds = 0`, platform fallback cleared.
     - **No new samples**:
       - `stallTimeoutSeconds <= 0`: stay on `AudioSamples`, extrapolate
         `presentation += realDt`.
       - Already in fallback: stay on `PlatformTimer`, `audioStalled=true`,
         `presentation += realDt * playbackRate`, `stallSeconds += realDt`.
       - Otherwise `stallSeconds += realDt`; once it reaches the timeout
         (1 ns tolerance for summed timer deltas) switch to `PlatformTimer`
         (`stallFallbacks++`, `audioStalled=true`), blending pre-timeout time at
         1.0 with post-timeout time at `playbackRate`. Before the timeout the
         clock stays on `AudioSamples` and extrapolates `presentation += realDt`.
4. `effectiveRate = (newPresentation - previousPresentation) / realDt`
   (forced to `playbackRate` while the platform timer is master); snapshot
   fields, drift/residual/slew maxima and counters are recorded.

### 3.3 Invariants

- **I1** While running in `AudioSamples` mode without a hard resync, the
  presentation clock is non-decreasing: `|slewRate| <= maxSlewRate <= 0.5`, so
  a tick advances by at least `(1 - maxSlewRate) * realDt`; ticks with no new
  samples advance by exactly `realDt`.
- **I2** The first observed audio sample of an epoch locks presentation time to
  `audioSeconds`; this is not counted as a hard resync.
- **I3** With new samples, `|residual| > hardResyncThresholdSeconds` snaps and
  counts `hardResyncs`; otherwise the residual is removed at no more than
  `maxSlewRate` seconds of correction per real second.
- **I4** The platform timer is used for interpolation/fallback only while audio
  is unavailable, after `stallTimeoutSeconds` without sample progress, or while
  an underrun is active. The stall fallback is counted once per stall in
  `stallFallbacks`; `platformFallbackUpdates` counts every update spent on the
  platform timeline.
- **I5** `notifyUnderrun(missingFrames)` counts `underruns` and
  `underrunFrames` immediately (from the audio/sink thread) and forces the next
  update onto platform fallback until samples advance again. The audio timeline
  is not rewound; resumed audio is slewed/hard-resynced like any other sample
  transition.
- **I6** `seek(seconds)` starts a new epoch at the clamped position (`>= 0`,
  non-finite/negative -> 0): epoch sample counter, drift anchors, stall and
  underrun state reset; running state and cumulative stats are preserved;
  `seeks++`. The first sample of the new epoch re-locks presentation time.
- **I7** `reset(seconds)` pauses the clock at the clamped target, opens an empty
  epoch, clears all `ClockStats` and the cumulative `totalRenderedFrames`.
- **I8** Paused updates integrate nothing and `onSamplesRendered()` calls are
  ignored while paused or while audio is unavailable; `play()` re-anchors
  `lastTimerSeconds` so the paused wall span is excluded. `play()`/`pause()`
  are idempotent; `resumes`/`pauses` count actual transitions.
- **I9** `setAudioAvailable(false)` drops stall/underrun state and keeps a
  running clock on the platform timeline; enabling audio again lets the next
  sample lock or correct normally.

### 3.4 `ClockSnapshot` and `ClockStats`

`ClockSnapshot` exposes `master`, `running`, `audioAvailable`, `audioStalled`,
`underrunActive`, `presentationSeconds`, `audioSeconds`,
`platformExpectedSeconds`, `driftSeconds`, `driftPpm`, `residualSeconds`,
`slewRate`, `effectiveRate`, `realDeltaSeconds`, `presentationDeltaSeconds`,
`stallSeconds`, `activePlatformSeconds`, `sampleRate`, `renderedFrames`
(current epoch), `totalRenderedFrames`, `underruns`, `underrunFrames`.

`ClockStats` accumulates `updates`, `pausedUpdates`, `audioDrivenUpdates`,
`platformFallbackUpdates`, `stallFallbacks`, `underruns`, `underrunFrames`,
`hardResyncs`, `seeks`, `pauses`, `resumes`, `maxAbsDriftSeconds`,
`maxAbsResidualSeconds`, `maxAbsSlewRate`.

### 3.5 Threading

`update()`, `play()`, `pause()`, `seek()`, `reset()` and the getters are
control-thread calls. `onSamplesRendered()` and `notifyUnderrun()` touch only
atomics and may be called from an audio/sink thread. Because `seek()`/`reset()`
reset the sample counter, a real-time audio thread must be quiesced or told to
reset through its own queue before calling them (the offline/test pump is
synchronous and has no such race).

## 4. Video clock bridge (`VideoAudioClockBridge`)

Implements `dg::video::AudioClock`:

- `available()` = `enabled && clock != null && clock->audioAvailable()`.
  `enabled` is `SchedulerConfig::useAudioMaster`. When false the d11 player uses
  its internal wall clock.
- `isPlaying()` = `available() && clock->isRunning()`. During platform-timer
  stall/underrun fallback it remains true and `mediaTimeSeconds()` keeps
  advancing, so d11 stays on the master clock and does not apply a second
  fallback.
- `mediaTimeSeconds()` = `clock->presentationTimeSeconds()` (smoothed,
  drift-corrected media time, including loop progress across repetitions).
- `onSeek(seconds)` forwards to `clock->seek(seconds)`, called by the player on
  open, seek and replay.

## 5. Presentation scheduler (`PresentationScheduler`)

### 5.1 Configuration and state

`SchedulerConfig` contains `clock` (`AudioMasterClockConfig`), `useAudioMaster`
(default true), and `video` (`dg::video::PlaybackOptions` used by the
`openVideo(source, uri, sink, error)` overload). With `useAudioMaster=false`
the constructor marks the clock's audio unavailable, so the master runs on
`PlatformTimer` and the bridge is disabled.

`SchedulerState` is `Paused`, `Playing` or `Ended` (video reached its end and
paused the master clock). `SchedulerStats` counts `ticks`, `runningTicks`,
`pausedTicks`, `stalledTicks`, `underrunTicks`, `framesStaged`,
`framesUploaded`, `uploadFailures`, `stagingRejected`, `videoLoops`,
`videoEnds`, `seeks`, `plays`, `pauses`, `simTicksRun`, `simTicksDropped`.
`makeReport()` emits a deterministic text report of scheduler, clock and (when
open) player state.

### 5.2 Video lifecycle

- `openVideo(...)`: a null source fails with `openVideo failed: source is null`
  and changes nothing. Otherwise any previously open video is closed first
  (notifying the old sink via `onVideoClosed` while it is still the target),
  the master clock is reset to a paused epoch at t=0, the bridge is enabled per
  config, and the player is opened with the internal `FrameSink`. On player
  failure (bad options, source open error, invalid info) the target is cleared,
  the scheduler is `Paused` and the error is reported. On success the clock's
  `playbackRate` is set from the options; state is `Paused` (or `Playing` with
  `options.autoplay`). The player's open calls `bridge.onSeek(0)`, which counts
  one clock seek.
- `closeVideo()`: closes the player (forwards `onVideoClosed`), detaches the
  sink and leaves `Ended -> Paused`, otherwise `Playing` if the clock is running
  else `Paused`. A running master clock continues as an audio-only timeline.
- `play()`: if the clock is already running, ensures the player is playing and
  state is `Playing` (no `plays` increment). Otherwise `plays++`; an open player
  in `Ended` replays from t=0 (d11 resets the epoch and notifies the clock via
  `onSeek(0)`), a paused player resumes, the simulation baseline is re-anchored,
  the clock starts and state becomes `Playing`.
- `pause()`: pauses the player and (if running) the clock (`pauses++`), state
  becomes `Paused` unless it is `Ended`.
- `seek(seconds)`: rejects non-finite input. With an open player the player
  clamps to `[0, duration]`, opens a new epoch through the bridge (preserving
  running state) and uploads the target frame on the next tick. With no player
  the clock itself seeks to the clamped position. The simulation baseline is
  re-anchored so a seek never produces a simulation jump; `Ended -> Paused`;
  `seeks++`.
- `reset(seconds)`: clamps the target (non-finite/negative -> 0), resets the
  clock, pauses and seeks an open player, then resets the clock again at the
  player's clamped position so clock stats stay cleared. Scheduler stats, tick
  index, last report and staged-frame serial restart; the video/sink remain
  attached and d11 player stats plus the d08 game loop/state machine are not
  reset. State is `Paused`.
- `setAudioAvailable`, `setPlaybackRate` (updates clock + player; rejects
  non-finite/`<= 0` leaving both unchanged), `setLooping`, `setLoopCount`.

### 5.3 Tick order and invariants

`tick()` executes in this order:

1. Update the master clock. Copy `running`, `master`, `presentationSeconds`,
   `audioSeconds`, `driftSeconds`, `effectiveRate`, `audioStalled`, `underrun`
   (clock `underrunActive`) into the report and tally running/paused/stalled/
   underrun ticks.
2. Compute `simDelta = presentation - lastSimPresentation` when running; clamp
   negative/non-finite to 0. Update the baseline.
3. If a video is open, call `player.update(running ? realDelta : 0)`.
   Frame uploads are therefore staged before simulation/render. Loop crossings
   add to `videoLoops`. If the player reports `ended` and is in `Ended`, the
   report marks `videoEnded`, the scheduler transitions to `Ended` once
   (`videoEnds++`), and if the clock was running it is paused (this pause is
   counted by the clock, not by `scheduler.stats.pauses`); the report marks
   `pausedByVideoEnd`, `running=false`, `master=Paused` and clears
   stalled/underrun flags for that tick. Later ticks remain paused and report
   `videoEnded` without recounting.
4. If a game loop is attached: when `simDelta > 0` call
   `GameLoop::advance(simDelta)` before reporting; otherwise only read
   `interpolation_alpha()` and neither advance nor render simulation. Simulation
   ticks run/dropped are accumulated in the report and stats.

Invariants:

- Only `tick()` advances the clock, the video timeline while playing, and the
  attached game loop; transport calls only change state and baselines.
- Paused ticks integrate nothing; d11 may still upload a seek-pending frame,
  but the game loop is never advanced or rendered.
- Because video update precedes simulation, state `render()` calls observe the
  texture uploaded by the current tick.
- A backward audio hard resync yields `simDelta <= 0`, which is clamped to 0 so
  the game loop never rewinds or steps backwards. A large forward jump is
  clamped by d08 (`max_frame_dt`), excess whole fixed steps are dropped and
  reported via `simDroppedSteps` / `simTicksDropped`.
- `report.running` is the clock state after the tick (so it is false on the
  tick that pauses due to video end).

### 5.4 Staging/upload callbacks

`FrameSink` (private to the scheduler) implements `dg::video::VideoFrameUploader`
and is what d11 calls for each newly selected frame:

1. Copy the frame view metadata into `StagedFrame`, set
   `presentationSeconds` from the master clock and assign a 1-based
   `presentationSerial` (restarts at 1 after `reset()`). `framesStaged++`.
   `StagedFrame::data` points into the player's buffer and is valid only during
   the callbacks.
2. If `FrameStageCallback` is set, call it. Returning false (optionally setting
   `*error`) rejects the frame: the sink is not called, the player counts an
   upload failure and retries the frame on the next update.
3. Otherwise forward to the installed `VideoFrameUploader` sink. A null sink
   (callback-only consumer) is treated as a successful upload.
4. Update `framesUploaded`/`uploadFailures`/`stagingRejected` and, if set, call
   `FrameUploadCallback` with `FrameUploadResult`: metadata copy with
   `frame.data = nullptr`, `ok`, `stagingRejected`, `error`, completion
   `presentationSeconds` and `audioLocked`. The callback runs for successes,
   staging rejections and sink failures.
5. Return `ok` to the player, which records upload failures and retries the
   pending frame next tick (including while paused after open/seek).

Callbacks run synchronously on the control thread; do not call scheduler
transport methods or `tick()` recursively from them.

## 6. d04 renderer integration (`RendererVideoUploader`)

`RendererVideoUploader(dg::render::Renderer*)` implements the d11 uploader
contract on top of the d04 renderer:

- Validates: renderer non-null, frame data non-null, positive dimensions,
  `PixelFormat::Rgba8`, `stride >= width * 4`, and
  `sizeBytes >= stride * height`.
- First upload or size change creates a new
  `TextureDesc{width, height, TextureFormat::RGBA8}` via `createTexture`,
  uploads the pixels, and only then destroys the previously owned texture. If
  create or update fails the candidate is destroyed and any previous texture
  stays valid (no blank frame left behind).
- Same-size uploads call `updateTexture` on the existing texture (no
  recreation).
- Frames with padding (`stride > width * 4`) are row-repacked into an internal
  staging buffer before `updateTexture`.
- `onVideoClosed()`, `releaseTexture()` and the destructor destroy the owned
  texture; `onVideoClosed()`/`releaseTexture()` are idempotent.
- Counters: `uploads()`, `textureCreates()`, `textureUpdates()`,
  `textureReleases()`; accessors `textureId()`, `hasTexture()`,
  `textureWidth()`, `textureHeight()`.

The renderer must outlive the uploader; call it only on the presentation/render
thread. Draw with `textureId()` after `scheduler.tick()`. If the renderer is
destroyed or uninitialized, `releaseTexture()` simply clears the handle.

## 7. d06/r01 integration (`runtime_integration.h`)

`MixerClockPump` bridges a d06 audio backend callback to the master clock:

- Constructors accept `(dg::audio::Mixer*, AudioMasterClock*)` or
  `(dg::audio::Mixer*, PresentationScheduler*)` (uses `scheduler.clock()`).
- `renderCallback(void* user, float* interleavedStereo, size_t frames)` is the
  `dg::audio::AudioRenderCallback` trampoline (pass `&pump` as user pointer).
- `render()` returns immediately for `frames == 0`; otherwise renders through
  `Mixer::renderFloat` (or writes silence for a null mixer), increments
  `callbacks()`/`framesRendered()` and calls `clock->onSamplesRendered(frames)`.
- `reportUnderrun(missingFrames)` increments `underrunReports()` and calls
  `clock->notifyUnderrun(missingFrames)` for sink starvation (e.g. PS4 AudioOut
  underruns).
- Callbacks are real-time safe with respect to the pump (atomics only), subject
  to the d06 mixer's own threading rules.

`openHostVideoOnScheduler(scheduler, path, hints, options, uploader, error)`
opens a host directory sequence or `.dgfv` file through
`dg::video::openHostSource` and hands it to `scheduler.openVideo`. `uploader`
may be a `RendererVideoUploader`, a memory uploader or null for callback-only
use; the caller keeps ownership and must keep it alive until the scheduler
closes the video.

Typical r01 host wiring:

```cpp
dg::render::Renderer renderer;
renderer.initialize({dg::render::BackendKind::Software, 640, 360});
dg::avsync::RendererVideoUploader uploader(&renderer);
dg::audio::Mixer mixer(48000);
// ... add BGM voices ...
dg::avsync::PresentationScheduler scheduler(schedulerConfig, &timer);
scheduler.attachGameLoop(&gameLoop);
dg::avsync::MixerClockPump pump(&mixer, &scheduler);
dg::audio::WavFileBackend backend(wavConfig);
backend.open({48000, 2}, &dg::avsync::MixerClockPump::renderCallback, &pump);
backend.start();
dg::avsync::openHostVideoOnScheduler(scheduler, videoPath, hints, options,
                                     &uploader, &error);
scheduler.play();
for (;;) {
  timer.advance(1.0 / 60.0);        // or real platform timer
  backend.renderOffline(800);       // pulls 800 frames -> pump -> clock
  const auto report = scheduler.tick();
  renderer.drawRect(pipeline, uploader.textureId(), dst, color, uv, &error);
}
```

With a real-time backend the audio thread calls `renderCallback` and the host
loop calls `tick()` once per presented frame; no additional synchronization is
needed because sample/underrun inputs are atomics.

## 8. d08 game loop integration

Attach a non-owning `dg::core::GameLoop*` with `attachGameLoop(&loop)` (detach
with `nullptr`). `tick()` calls `loop.advance(presentationDelta)` only when the
presentation delta is positive, so paused ticks and backward resyncs never
advance, render or rewind the simulation. `report.simTicksRun`,
`report.simDroppedSteps`, `report.interpolationAlpha` and `report.simRendered`
mirror `dg::core::AdvanceResult`. `LoopConfig::max_frame_dt` and
`max_fixed_steps_per_frame` bound the work after a forward time jump (excess
whole steps are counted as dropped). The scheduler does not reset the loop or
its state machine on `reset()`.

## 9. Deterministic host tests and build

`tests/avsync/CMakeLists.txt` is a standalone CMake project that builds the
real dependencies (`src/platform`, `src/audio`, `src/video`, `src/render`, a
minimal `dg_core_loop` from d08 sources) plus `src/avsync` and
`dg_avsync_tests`:

```powershell
# GCC + Ninja, warnings as errors
$env:CXX='g++'; $env:CC='gcc'
cmake -S tests/avsync -B build/avsync-gcc -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS="-Werror"
cmake --build build/avsync-gcc
ctest --test-dir build/avsync-gcc --output-on-failure
.\build\avsync-gcc\dg_avsync_tests.exe --timing-report build\avsync-gcc\timing.txt

# Clang + Ninja, warnings as errors
$env:CXX='clang++'; $env:CC='clang'
cmake -S tests/avsync -B build/avsync-clang -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS="-Werror"
cmake --build build/avsync-clang
ctest --test-dir build/avsync-clang --output-on-failure
```

Convenience scripts: `scripts/build_avsync_host.ps1` and
`scripts/build_avsync_host.sh` (optional build dir and timing report path).
CTest also writes `avsync_timing_report.txt` into the build directory via the
`--timing-report` argument; reports live in the build tree and are never
committed.

Test sources:

- `clock_tests.cpp`: sanitize/timer basics, first-sample lock, exact audio
  tracking, bounded slew, forward/backward hard resync, stall timeout fallback
  and recovery, underrun fallback/recovery, pause/resume paused-span exclusion,
  seek/reset epochs, audio-unavailable/platform timeline/playback rate,
  disabled guards, `VideoAudioClockBridge` semantics.
- `scheduler_tests.cpp`: open failure paths, paused initial upload through stage
  and upload callbacks, audio-driven 30 fps/6-frame playback ending at 0.2 s
  and auto-pausing, replay from `Ended`, closeVideo while playing, old-sink
  notification on reopen failure, looping (`loopCount=-1`), staging rejection
  and sink failure retries, callback-only (null sink) mode.
- `timeline_tests.cpp`: wall-timeline transport, paused seek/pause/reset
  semantics, playback rate, config overload with autoplay/loop setters, d08
  fixed-step accumulation and paused behavior, large forward jump clamping and
  dropped steps, audio underrun/stall/backward-resync with the game loop.
- `integration_tests.cpp`: `RendererVideoUploader` validation, create/update/
  resize/reuse, strided repack, failure preservation, release on close/destroy,
  software renderer pixel checks; `MixerClockPump` with a looping synthetic
  `AudioClip` and real `WavFileBackend` Float32 output verified through
  `readWavFile`, underrun reporting and null-mixer silence.
- `r01_scenario_tests.cpp`: full r01-style scenario with synthetic 8x8 20 fps
  directory frames (4 frames = 0.2 s), software renderer + uploader, looping
  stereo mixer clip rendered to WAV, 60 Hz fixed-step game loop and
  `PresentationScheduler` driven by 800-frame/48 kHz audio pumps: 12 ticks,
  9600 WAV frames, 4 uploads, 12 pixel-verified draws, timed end with texture
  released on scheduler destruction; fills the `--timing-report` output.
- `test_harness.h`: check macros, temp fixture directory, synthetic frame/DGFV
  writers, `RecordingUploader`.

No `.rgba`, `.dgfv` or `.wav` files are committed; `build/` is git-ignored.

## 10. Integration notes and limitations

- The root `CMakeLists.txt` / `src/CMakeLists.txt` intentionally do not add
  `src/avsync` yet: the root build on this branch does not define
  `dg_video`/`dg::audio`/`dg_core_state` in the same configuration. The
  integrator should add `add_subdirectory(src/avsync)` after the video, audio,
  render and core targets exist; `src/avsync/CMakeLists.txt` selects
  `dg_core_state` when present (falling back to `dg_core_loop` for standalone
  tests).
- `AudioMasterClock::playbackRate` scales only platform-fallback/silent time;
  the d11 player also receives `options.playbackRate` for its own wall clock.
  While audio samples are master the content timeline is driven by rendered
  samples at 1.0 content time per sample second.
- `seek()`/`reset()` reset the clock's rendered-sample counter; coordinate with
  a real-time audio thread (quiesce or send a seek command) before calling.
- On an initial d11 frame-upload failure (before any frame has been displayed)
  the player reports `frameIndex = VideoPlayer::kInvalidFrame` for that update;
  subsequent retries upload the pending frame.
- Pausing at the video end is performed by the clock (`clock.stats().pauses`
  increments) and is reported via `pausedByVideoEnd`; it does not increment
  `scheduler.stats.pauses`, which counts explicit `pause()` calls.
- `useAudioMaster=false` disables audio availability at construction; call
  `setAudioAvailable(true)` afterwards if a wall-timeline scheduler should
  switch back to audio master.
