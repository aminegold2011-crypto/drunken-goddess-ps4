# A/V runtime integration and host loop contract (task r25)

Status: implemented and host-tested (`src/runtime/av_runtime.{h,cpp}`,
`src/runtime/av_loop_adapter.{h,cpp}`, `tests/runtime/av_runtime_tests.cpp`).
Owner task: `r25` (agent-59). Depends on completed r09 (`dg::avsync`), r21
(`dg::runtime::VideoService`), d04 (`dg::render::Renderer` /
`RendererVideoUploader`), d06 (`dg::audio::Mixer`) and d08
(`dg::core::GameLoop`).

This document is the integration contract between the r09 A/V scheduler, the
r21 video service and the r11 host application loop. No original game media is
stored or generated here; the tests synthesize 8x8 DGFV clips in a temporary
directory and use `ManualPlatformTimer`, `MemoryFrameUploader`, a software
renderer and a real `dg::audio::Mixer` voice.

## 1. Components

| File | Responsibility |
| --- | --- |
| `src/runtime/av_runtime.h/.cpp` | `AvRuntime`, `AvRuntimeConfig`, `AvFrameReport`, `AvRuntimeStats`, `SchedulerExternalAudioClock`. Owns one r09 `PresentationScheduler` and one r21 `VideoService`; implements the single-clock presentation tick. |
| `src/runtime/av_loop_adapter.h/.cpp` | `AvLoopAdapter`, `AvLoopAdapterConfig`, `AvLoopFrame`. Isolated r11 host main-loop hook; owns a deterministic `ManualPlatformTimer` when requested. |
| `tests/runtime/av_runtime_tests.cpp` | 12 deterministic test groups registered into `dg_runtime_tests` (ownership/config forcing, drift slew + forward hard resync, stall + backward resync, mixer pump + underrun + audio toggle, transport/fades/pause/resume, seek single epoch/clamping, end/replay/loop, renderer texture upload/release, fade-out/stop variants, adapter loop contract, errors/rate/reset/reports, scripted session hash). |
| `docs/architecture/avsync.md` | r09 master clock/scheduler contract (unchanged by r25). |
| `docs/architecture/video_runtime.md` | r21 `VideoService` lifecycle, catalog, manifest and backend contract (unchanged by r25). |

`dg_video_runtime` (the r21/r25 library target; renamed from `dg_runtime` when
r11 took that name for the host executable) lists `av_runtime.cpp` and
`av_loop_adapter.cpp` in `src/runtime/CMakeLists.txt`; `dg_runtime_tests` adds
`av_runtime_tests.cpp` in `tests/runtime/CMakeLists.txt`. r25 does not modify
r09/r21 core modules.

## 2. Single-clock ownership

There is exactly **one** `dg::avsync::AudioMasterClock` in an `AvRuntime`:

- `scheduler().clock()` (`masterClock()`) is that clock.
- `VideoService` is forced to `AudioSyncMode::External` with
  `externalAudioClock = &externalAudioClock()` and
  `advanceAudioMasterInUpdate = false`, even if the caller configured
  `AudioMaster`. `VideoService`'s own audio-master clock stays unused
  (`video().stats().audioMasterUpdates == 0`).
- `SchedulerExternalAudioClock` mirrors r09 `VideoAudioClockBridge` over the
  master clock:
  - `available()` = master clock audio available;
  - `isPlaying()` = `available() && masterClock().isRunning()`;
  - `mediaTimeSeconds()` = master clock `presentationTimeSeconds()` (includes
    slew, stall/underrun platform fallback and seek epochs);
  - `onSeek()` records `seekRequests`/`lastSeekSeconds` and forwards to
    `AudioMasterClock::seek()` only while `setSeekForwarding(true)` is active.
- `PresentationScheduler`'s own `VideoPlayer` and `GameLoop` are left
  unattached: `scheduler().hasVideo() == false` and
  `scheduler().gameLoop() == nullptr`. AvRuntime drives `VideoService` and the
  caller's `GameLoop` itself so video upload happens between clock update and
  simulation advance.
- `MixerClockPump audioPump_` is bound to `config.mixer` and the scheduler
  clock. Audio callbacks (`renderAudio`, `audioRenderCallback`) render through
  the d06 mixer and report the frame count to the master clock; they never
  touch the video service or game loop.

Effective audio availability is always
`config.useAudioMaster && audioAvailable_ && !(video is active && movie has no
audio track)`. It is re-applied after preload, catalog replacement, stop,
video end/stop ticks, fade-out stop and `setAudioAvailable()`. While Idle (no
movie), runtime `audioAvailable` applies directly so an audio-only timeline
can use the master clock. `useAudioMaster=false` pins the clock to the
platform timeline and makes the external clock unavailable.

## 3. Per-frame tick contract (`AvRuntime::tickFrame()`)

`tickFrame()` is the only call that advances time, video playback and the
simulation. Transport calls only change state/epochs. It runs in this exact
order:

1. **Clock update via r09** — `scheduler().tick()` calls
   `AudioMasterClock::update()` (sample/master selection, drift slew, hard
   resync, stall timeout, underrun fallback, pause/seek epochs) and computes
   `presentationDeltaSeconds` as the clamped (`>= 0`) change of
   `presentationSeconds` since the previous tick/session baseline.
2. **Video update/upload via r21** — `video_.update(videoDt)` where
   `videoDt = clockSnapshot.realDeltaSeconds` if the clock ran during step 1,
   else `0.0`. A paused tick still lets `VideoService` upload a seek-pending
   frame while time stays frozen. Frame selection uses the external clock's
   `presentationTimeSeconds()` while the clock is running and audio is
   available; a silent movie (or audio unavailable) runs on the platform
   timeline and `VideoPlayer` falls back to its wall timeline.
3. **End/stop clock pause** — if the clock is still running after step 2:
   - video state `Ended` pauses the clock and sets `pausedClockForVideoEnd`
     (`stats.pausedClockOnVideoEnd++`);
   - inactive video, `stoppedAfterFadeOut`, state `Ready` or state `Paused`
     pauses the clock, sets `pausedClockForStop`
     (`stats.pausedClockOnStop++`) and re-applies audio availability.
4. **Simulation advance** — if `config.gameLoop` is attached and the clock was
   running during step 1 with `presentationDeltaSeconds > 0`, call
   `gameLoop->advance(presentationDeltaSeconds)` **after** the video upload so
   state `render()` calls observe the frame uploaded this tick. A backward
   hard resync yields delta `0` (simulation never rewinds); a large forward
   resync is clamped/dropped by the d08 GameLoop (`max_frame_dt`,
   `max_fixed_steps_per_frame`).

`AvFrameReport` returns both clock state during the tick (`clockRunning`,
`masterDuringTick`, `presentationDeltaSeconds`) and final state
(`clockRunningAfter`, `master`), video results (`videoState`,
`videoFramePresented`, `videoEnded`, `stoppedAfterFadeOut`, fades, opacity,
position, frame index, texture id) and simulation results (`simTicksRun`,
`simDroppedSteps`, `simRendered`, `interpolationAlpha`).

## 4. Transport, seek and epoch rules

- **`preloadMovie(key, options)`** pauses a running clock, suppresses external
  clock seek forwarding while r21 opens the player (d11 calls `onSeek(0)`),
  then resets the scheduler clock/stats to a fresh paused epoch at `t=0` and
  applies the movie's audio-track availability. A failed preload leaves the
  clock parked at `0` paused and counts `preloadFailures`. `options.autoplay`
  is ignored; only `play()` starts the timeline. `preloadMovie` accepts
  `PlaybackOptions` or uses `video.defaultPlayback`.
- **`play(fade)`** calls `video_.play(fade)` first, then `scheduler_.play()`.
  From `Ended`, d11 restarts at `t=0` and calls `onSeek(0)` while the clock is
  still paused, opening the new epoch at `0`; `scheduler_.play()` then anchors
  the simulation baseline so the next tick yields a normal `1/60` delta with
  no jump or dropped step. Invalid fade values or no open movie leave the
  clock untouched and return `false`.
- **`pause()`** pauses video and then the clock; explicit pauses are counted
  only when the clock was running. Paused wall time is excluded from the next
  active delta (r09 semantics). Calling `pause()` while already paused is a
  no-op for the clock (`stats.pauses` not incremented).
- **`stop()`** stops/closes the video (releasing owned textures), pauses a
  running clock, counts `pausedClockOnStop` and re-applies audio availability.
- **`fadeOut(seconds, stopAfter)`** delegates to r21. Playback and the clock
  keep running during a timed fade. On `stopAfter=true` completion the video
  reaches Idle; tick step 3 pauses the clock (`pausedClockForStop`). A
  synchronous `fadeOut(0, true)` pauses the clock inside the transport call.
  `stopAfter=false` leaves the video active at opacity 0 until end/stop.
- **`seek(seconds)`** rejects non-finite values. With an open movie it clamps
  to `[0, duration]`, suppresses external clock seek forwarding, calls
  `video_.seek(target)` and then `scheduler_.seek(target)` exactly once. A
  failed video seek leaves the clock untouched. Running state is preserved and
  the scheduler re-baselines simulation so the next tick's delta is `1/60`
  rather than a jump; a paused seek uploads the target frame on the next
  paused tick with zero clock/simulation advance. With no movie open it seeks
  the audio-only master timeline clamped `>= 0`. `masterClock().stats().seeks`
  and `scheduler().stats().seeks` each increase by exactly one per successful
  movie/audio seek; `externalAudioClock().forwardedSeeks()` does not.
- **Catalog replacement / `reset()`** — `setCatalog()` pauses a running clock
  (r21 stops an active movie) before replacing the catalog. `reset()` stops
  video and resets scheduler clock/stats and `AvRuntimeStats`/`lastFrame_` to
  paused `t=0` while keeping `audioAvailable_`.
- **Rate/loop/audio flags** — `setPlaybackRate(rate)` requires finite
  `rate > 0` and an active movie and updates both the d11 player and the
  platform-fallback rate. `setLooping`/`setLoopCount` forward to r21.
  `setAudioAvailable(bool)` toggles runtime audio output availability and
  forwards to r21 (which records the flag when Idle/Error) and the master
  clock.

## 5. Audio pump and underrun inputs

Offline/deterministic tests call:

```cpp
timer.advance(dt);                 // ManualPlatformTimer (1/60 s)
runtime.renderAudio(buffer, 800);  // 800 frames @ 48 kHz = 1/60 s, or onSamplesRendered(800)
const AvFrameReport r = runtime.tickFrame();
```

`renderAudio` runs through `audioPump_.render()` (d06 `Mixer::renderFloat`
when a mixer is bound, silence otherwise) and calls
`AudioMasterClock::onSamplesRendered(frames)`. `onSamplesRendered(frames)`
directly feeds the same atomic counter. `notifyUnderrun(missingFrames)` maps
to `MixerClockPump::reportUnderrun()` /
`AudioMasterClock::notifyUnderrun()` and switches the next update to the
platform fallback until samples advance again; the clock's external clock
view stays monotonic, so `VideoPlayer` does not apply a second fallback
(`video().stats().audioFallbackUpdates == 0` in drift/underrun tests).

## 6. Isolated r11 host loop hook (`AvLoopAdapter`)

r11 should include only `runtime/av_loop_adapter.h`. One host frame equals
one `advanceFrame(deltaSeconds)` call:

```cpp
#include "runtime/av_loop_adapter.h"

AvLoopAdapterConfig cfg;
cfg.deterministicTimer = false;          // real host/PS4: caller/platform timer
cfg.runtime.video.paths = videoPaths;    // r21 VideoServiceConfig
cfg.runtime.video.renderer = &renderer;  // or uploader = &customUploader
cfg.runtime.gameLoop = &gameLoop;        // optional d08 coupling
cfg.runtime.mixer = &mixer;              // optional d06 pump
AvLoopAdapter av(std::move(cfg));

// Audio backend registers av.audioRenderCallback with &av as user pointer
// (or offline: av.renderAudio(buffer, frames)).

if (!av.loadManifest(manifestPath, &report, &error)) { /* handle */ }
if (!av.preloadMovie(movieKey, &error)) { /* handle */ }
if (!av.play(fadeInSeconds)) { /* handle */ }

for (;;) {
  const double dt = platformFrameDeltaSeconds();
#if DG_PS4
  // pump/render audio via audioRenderCallback on the audio path
#else
  av.renderAudio(scratchStereo, framesPerTick);  // offline/deterministic
#endif
  const AvLoopFrame f = av.advanceFrame(dt);
  // f.videoState / f.videoEnded / f.videoTextureId / f.presentationDeltaSeconds
  // drive UI, state transitions and texture binding.
  if (f.videoEnded) { /* advance story state or replay with av.play() */ }
  if (shouldQuit) { av.stop(); break; }
}
```

- With `deterministicTimer = true`, the adapter owns a `ManualPlatformTimer(0)`
  and advances it by each finite `frameDeltaSeconds > 0` before ticking;
  negative/NaN deltas do not advance the timer. `ownsDeterministicTimer()`
  reports ownership. This is how headless tests drive the full loop.
- With `deterministicTimer = false` (or the non-owning
  `AvLoopAdapter(AvRuntime&)` constructor), the caller owns/moves the runtime
  timer and `advanceFrame(deltaSeconds)` ignores the argument.
- Audio for a frame is rendered before `advanceFrame()`. Rendering after the
  tick simply takes effect on the next tick; never call `advanceFrame()` from
  the audio callback.
- Simulation coupling is either attached (`runtime.gameLoop`: `AvLoopFrame`
  carries `simTicksRun`/`simDroppedSteps`/`simRendered`/`interpolationAlpha`)
  or caller-driven (`gameLoop == nullptr`: feed
  `AvLoopFrame::presentationDeltaSeconds`, already clamped `>= 0` and
  re-baselined on preload/seek/play, into the caller's own d08 loop).
- Transport passthroughs mirror `AvRuntime` (`preloadMovie`, `play`, `pause`,
  `stop`, `fadeOut`, `seek`, `reset`, `setLooping`, `setLoopCount`,
  `setPlaybackRate`, `setAudioAvailable`, `setCatalog`, `loadManifest`) plus
  audio hooks (`renderAudio`, `onSamplesRendered`, `notifyUnderrun`,
  `audioRenderCallback`) and `makeReport()` for telemetry (`AvLoopAdapter
  report`, `AvRuntime report`, `PresentationScheduler report`, `VideoService
  report`).

## 7. PS4 handoff points

1. **r11 host main loop / platform shell** — replace the host loop with
   `AvLoopAdapter` around `AvRuntime` using `deterministicTimer=false`, the
   real platform timer (`SystemPlatformTimer` or a PS4 monotonic clock), the
   d08 `GameLoop`, and the real renderer/video output. Use
   `AvLoopFrame::videoTextureId`/`videoState`/`videoEnded` for presentation
   and story transitions; feed `presentationDeltaSeconds` if r11 keeps its
   own simulation loop. The adapter is deliberately isolated in
   `av_loop_adapter.h/.cpp`, so r11 can change the host shell without touching
   the r25/r09/r21 runtime contract.
2. **r20 audio runtime / PS4 `sceAudioOut` sink** — call the d06 mixer through
   `AvRuntime::renderAudio` (or register `AvRuntime::audioRenderCallback` /
   `AvLoopAdapter::audioRenderCallback` as the `AudioRenderCallback` user
   pointer). Report sink starvation with `notifyUnderrun(missingFrames)`; the
   r09 master clock switches to its platform fallback until samples advance
   and the external clock keeps `VideoPlayer` monotonic. Audio thread safety
   relies on r09/r21's atomic sample/underrun inputs; seek/reset must quiesce
   the audio thread as documented in `docs/architecture/avsync.md`.
3. **s10 PS4 video decode/output (`sceVideoOut`, FFmpeg/`sceVideodec2`)** —
   keep r21's `VideoServiceConfig` backend/hook seam (`backend`,
   `ps4Decoder`, `ps4HookFactory`, `sourceFactory`, `renderer` /
   `uploader`); configure those in `AvRuntimeConfig::video`. r21 supplies frame
   buffers/decoded frames; on PS4 the scanout presenter or `sceVideoOut`
   triple-buffer path can consume the uploaded frame via a custom
   `dg::video::VideoFrameUploader` (or `RendererVideoUploader` targeting the
   GNM/Vulkan renderer), while r25 keeps clock pacing, fades, seek epochs,
   end/stop pause and simulation ordering unchanged. Audio clock ownership
   stays in `AvRuntime`; do not enable r21's `AudioMaster` mode on device.
4. **Determinism/verification** — host tests use only synthetic fixtures,
   `ManualPlatformTimer`, a memory/software uploader and a real d06 mixer
   voice; the scripted session hash (`r25_av_runtime_session_hash`) is emitted
   by `dg_runtime_tests` for cross-build regression checks.

## 8. Host verification (observed)

- Standalone `tests/runtime` GCC 14.2, `-Wall -Wextra -Wpedantic -Werror`,
  C++17: `dg_runtime_tests` passes `checks=6694`, `failures=0`,
  `av_runtime_failures=0`, `r25_av_runtime_session_hash=f80d126820705e85`;
  CTest 1/1 passed.
- Same suite with Clang 20.1.8 (warnings-as-errors disabled only because of a
  pre-existing unused `kPi` in `service_tests.cpp`; r25 sources compile clean
  under Clang `-Werror`): identical counts/hash.
- Root CMake (GCC, Release) C++17 and C++20 full builds on final base
  `origin/main` `2a6b14b` (r24 merged): 354 Ninja edges build;
  `tools/ci/host_test_inventory.py` reports `OK 16 modules, 109 required, 118
  registered`; CTest passes 118/118 for both standards; root
  `dg_runtime_tests` reports the same counts/hash (`f80d126820705e85`). See
  `reports/tasks/r25.md` for exact commands and outputs.
