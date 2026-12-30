// A/V presentation scheduler runtime integration (task r25).
//
// AvRuntime connects the done r09 A/V modules and the r21 runtime video
// service behind one master timeline and one presentation tick:
//
//   audio pump (MixerClockPump::render / AvRuntime::renderAudio)
//        -> r09 AudioMasterClock::onSamplesRendered (atomics)
//   AvRuntime::tickFrame()
//        1. r09 PresentationScheduler::tick() updates the master clock
//           (samples/master, drift slew, hard resync, stall/underrun fallback,
//           pause/seek epochs) and computes the clamped presentation delta.
//        2. r21 VideoService::update(realDelta) advances its d11 VideoPlayer
//           and uploads the selected frame (catalog/manifest, fades, source
//           backends and RendererVideoUploader stay owned by VideoService).
//        3. A video that reached Ended, stopped, or completed a stopAfter
//           fade-out pauses the master clock.
//        4. Optional d08 GameLoop::advance(presentationDelta) runs the
//           fixed-step simulation + render AFTER step 2 so state render calls
//           observe the frame uploaded this tick.
//
// Clock ownership
//  - The scheduler clock (scheduler().clock()) is the ONLY AudioMasterClock in
//    this integration. VideoService is forced to AudioSyncMode::External with
//    config.externalAudioClock pointing at externalAudioClock(), a thin
//    AudioClock adapter backed by scheduler().clock(). VideoService's own
//    clock/bridge stay unused (stats.audioMasterUpdates == 0).
//  - externalAudioClock() mirrors r09 VideoAudioClockBridge semantics
//    (available == master clock audio available; isPlaying == available &&
//    clock running; mediaTimeSeconds == presentationTimeSeconds, including
//    platform fallback and loop/seek epochs). Because it reads the master
//    clock directly, a stall/underrun fallback is handled once (in r09) and
//    d11's own audio-stall fallback does not trigger.
//  - AvRuntime::seek() moves the master clock epoch exactly once: the d11
//    player's onSeek() notification is recorded but not forwarded while the
//    scheduler moves the clock and re-baselines the simulation.
//
// Transport invariants
//  - Only tickFrame() advances the clock, the video timeline while playing and
//    the attached GameLoop. Transport calls only change state/epochs.
//  - AvRuntime does not use PresentationScheduler's internal player or
//    attachGameLoop()/GameLoop coupling: the scheduler is ticked with its own
//    player closed and gameLoop() null so video updates from VideoService can
//    run between clock update and simulation advance. Attach the game loop to
//    AvRuntime (config.gameLoop or attachGameLoop()), not to scheduler().
//  - Paused ticks pass delta 0 to VideoService, never advance the simulation,
//    may still upload a seek-pending frame, and freeze fades.
//  - preloadMovie() starts a fresh paused session epoch at t=0 (scheduler
//    clock/stats reset) and applies hasAudio && runtime audio availability to
//    the master clock. A failed preload leaves the clock parked at 0 paused.
//  - play() starts/resumes the movie and master clock together; from Ended the
//    d11 player restarts at 0 on a fresh clock epoch (onSeek(0) forwarded while
//    the clock is still paused) and then the scheduler anchors the simulation.
//  - Backward hard resyncs yield a clamped 0 simulation delta (no rewind).
//
// This module synthesizes existing frame/source assets only in tests; no
// original game media or threads live here. See docs/architecture/av_runtime.md
// and runtime/av_loop_adapter.h for the isolated r11 main-loop hook.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>

#include "avsync/audio_master_clock.h"
#include "avsync/platform_timer.h"
#include "avsync/presentation_scheduler.h"
#include "avsync/runtime_integration.h"
#include "core/game_loop.h"
#include "render/renderer.h"
#include "runtime/video_service.h"
#include "video/audio_clock.h"
#include "video/video_player.h"

namespace dg::audio {
class Mixer;
}

namespace dg::runtime {

// External AudioClock handed to VideoService (AudioSyncMode::External).
// Semantics match r09 VideoAudioClockBridge, backed by the scheduler's master
// clock, with an explicit seek-forwarding gate used by AvRuntime::seek() and
// preloadMovie() to keep clock epochs single-stepped.
class SchedulerExternalAudioClock final : public dg::video::AudioClock {
 public:
  explicit SchedulerExternalAudioClock(
      dg::avsync::AudioMasterClock* clock) noexcept;

  bool available() const override;
  bool isPlaying() const override;
  double mediaTimeSeconds() const override;
  void onSeek(double mediaSeconds) override;

  void setSeekForwarding(bool enabled) noexcept { forwardSeeks_ = enabled; }
  bool seekForwardingEnabled() const noexcept { return forwardSeeks_; }
  uint64_t seekRequests() const noexcept { return seekRequests_; }
  uint64_t forwardedSeeks() const noexcept { return forwardedSeeks_; }
  double lastSeekSeconds() const noexcept { return lastSeekSeconds_; }
  dg::avsync::AudioMasterClock* clock() const noexcept { return clock_; }

 private:
  dg::avsync::AudioMasterClock* clock_ = nullptr;
  bool forwardSeeks_ = true;
  uint64_t seekRequests_ = 0;
  uint64_t forwardedSeeks_ = 0;
  double lastSeekSeconds_ = 0.0;
};

struct AvRuntimeConfig {
  // r21 VideoService configuration (paths, catalog manifest, backend,
  // renderer/uploader, PS4 decoder, fades, default playback...). AvRuntime
  // forces audioSync = External, externalAudioClock = &externalAudioClock()
  // and advanceAudioMasterInUpdate = false.
  VideoServiceConfig video{};
  // r09 master clock configuration (sample rate, stall/slew/resync guards).
  dg::avsync::AudioMasterClockConfig clock{};
  // Non-owning fixed-step simulation loop; null disables simulation coupling.
  dg::core::GameLoop* gameLoop = nullptr;
  // Non-owning mixer rendered by audioPump()/renderAudio(); null renders
  // silence while still reporting rendered frames to the master clock.
  dg::audio::Mixer* mixer = nullptr;
  // Non-owning platform timer for the master clock; null uses the clock-owned
  // SystemPlatformTimer. Deterministic/offline loops pass a ManualPlatformTimer
  // and advance it before each tickFrame().
  dg::avsync::PlatformTimer* timer = nullptr;
  // Initial audio-output availability. Effective master-clock availability is
  // useAudioMaster && audioAvailable; while a loaded movie has no audio track
  // it is forced off so the clock runs on its platform timeline.
  bool audioAvailable = true;
  // Mirrors SchedulerConfig::useAudioMaster: false pins the master clock to
  // the platform timeline and makes externalAudioClock() unavailable.
  bool useAudioMaster = true;
};

struct AvRuntimeStats {
  uint64_t frames = 0;                 // tickFrame() calls
  uint64_t playingFrames = 0;          // clock running during the clock update
  uint64_t pausedFrames = 0;           // clock paused at tick start
  uint64_t stalledFrames = 0;          // clock on platform fallback (stall/underrun)
  uint64_t underrunFrames = 0;         // clock underrun active at tick end
  uint64_t preloads = 0;               // preloadMovie() calls
  uint64_t preloadFailures = 0;
  uint64_t plays = 0;                  // successful play() calls
  uint64_t pauses = 0;                 // explicit pause() calls that paused the clock
  uint64_t stops = 0;                  // stop() calls that stopped an active movie
  uint64_t seeks = 0;                  // successful seek() calls
  uint64_t videoFramesPresented = 0;   // uploaded video frames (incl. preload)
  uint64_t videoFramesDropped = 0;     // frames skipped by the d11 player
  uint64_t videoUploadFailures = 0;
  uint64_t videoLoops = 0;             // loop crossings reported by the player
  uint64_t videoEnds = 0;              // transitions into VideoServiceState::Ended
  uint64_t pausedClockOnVideoEnd = 0;  // clock paused when video reached Ended
  uint64_t pausedClockOnStop = 0;      // clock paused when video stopped (fade/stop)
  uint64_t simTicksRun = 0;            // sum of GameLoop AdvanceResult::ticks_run
  uint64_t simTicksDropped = 0;        // sum of AdvanceResult::dropped_steps
  uint64_t simFramesRendered = 0;      // advances that rendered the state stack
};

// Combined output of one AvRuntime::tickFrame().
struct AvFrameReport {
  uint64_t frame = 0;                     // 1-based tick index since construction/reset
  // --- Master clock (r09 scheduler tick) ---
  bool clockRunning = false;              // clock running during the clock update
  bool clockRunningAfter = false;         // running after end/stop handling
  dg::avsync::ClockMaster masterDuringTick = dg::avsync::ClockMaster::Paused;
  dg::avsync::ClockMaster master = dg::avsync::ClockMaster::Paused;  // final snapshot
  double presentationSeconds = 0.0;
  double presentationDeltaSeconds = 0.0;  // clamped >= 0 delta fed to GameLoop
  double audioSeconds = 0.0;
  double driftSeconds = 0.0;
  double effectiveRate = 0.0;
  bool audioStalled = false;              // clock on platform fallback this tick
  bool underrun = false;                  // underrun active this tick
  // --- Video (r21 VideoService update) ---
  bool videoActive = false;
  VideoServiceState previousVideoState = VideoServiceState::Idle;
  VideoServiceState videoState = VideoServiceState::Idle;
  bool videoFramePresented = false;
  bool videoEnded = false;                // transition into Ended this tick
  bool stoppedAfterFadeOut = false;
  bool fadeInCompleted = false;
  bool fadeOutCompleted = false;
  bool pausedClockForVideoEnd = false;    // this tick paused the clock at end
  bool pausedClockForStop = false;        // this tick paused the clock on stop
  double videoOpacity = 0.0;
  double videoPositionSeconds = 0.0;
  double videoDurationSeconds = 0.0;
  uint32_t frameIndex = dg::video::VideoPlayer::kInvalidFrame;
  dg::render::TextureId textureId = dg::render::kInvalidTexture;
  // --- Simulation (d08 GameLoop advance, after video update) ---
  bool hasGameLoop = false;
  uint32_t simTicksRun = 0;
  uint32_t simDroppedSteps = 0;
  bool simRendered = false;
  double interpolationAlpha = 1.0;
};

class AvRuntime {
 public:
  explicit AvRuntime(AvRuntimeConfig config = {});
  ~AvRuntime();

  AvRuntime(const AvRuntime&) = delete;
  AvRuntime& operator=(const AvRuntime&) = delete;

  // --- Component access ----------------------------------------------------
  dg::avsync::PresentationScheduler& scheduler() noexcept { return scheduler_; }
  const dg::avsync::PresentationScheduler& scheduler() const noexcept {
    return scheduler_;
  }
  dg::avsync::AudioMasterClock& masterClock() noexcept {
    return scheduler_.clock();
  }
  const dg::avsync::AudioMasterClock& masterClock() const noexcept {
    return scheduler_.clock();
  }
  SchedulerExternalAudioClock& externalAudioClock() noexcept {
    return externalClock_;
  }
  const SchedulerExternalAudioClock& externalAudioClock() const noexcept {
    return externalClock_;
  }
  dg::avsync::MixerClockPump& audioPump() noexcept { return audioPump_; }
  const dg::avsync::MixerClockPump& audioPump() const noexcept {
    return audioPump_;
  }
  VideoService& video() noexcept { return video_; }
  const VideoService& video() const noexcept { return video_; }
  dg::core::GameLoop* gameLoop() const noexcept { return gameLoop_; }
  void attachGameLoop(dg::core::GameLoop* loop) noexcept { gameLoop_ = loop; }

  // --- Catalog shortcuts ---------------------------------------------------
  bool loadManifest(const std::string& manifestPath,
                    ManifestValidationReport* report = nullptr,
                    std::string* error = nullptr);
  void setCatalog(MovieCatalog catalog);

  // --- Movie lifecycle / transport -----------------------------------------
  // Preloads `key` and resets the scheduler clock/stats to a paused t=0 epoch.
  // Fails with lastError() populated on the VideoService; the clock stays
  // parked at 0 paused.
  bool preloadMovie(std::string_view key,
                    const dg::video::PlaybackOptions& options,
                    std::string* error = nullptr);
  // Uses VideoServiceConfig::defaultPlayback.
  bool preloadMovie(std::string_view key, std::string* error = nullptr);
  // Starts/resumes playback and the master clock together. From Ended the
  // movie replays from t=0 on a fresh clock epoch. Returns false (leaving the
  // clock untouched) when no movie is loaded or fadeInSeconds is invalid.
  bool play(double fadeInSeconds = -1.0);
  // Pauses the movie and the master clock. Returns VideoService::pause()
  // (false for Ready/Ended/Idle/Error); a running clock is still paused.
  bool pause();
  // Stops/closes the movie (releasing owned textures) and pauses the clock.
  bool stop();
  // Fades opacity out over `seconds`; playback continues as-is while fading.
  // stopAfter=true pauses the clock when the fade completes/stop happens.
  bool fadeOut(double seconds, bool stopAfter = true);
  // Seeks the video (clamped to [0, duration]) and the master clock epoch to
  // `seconds`, preserving the running state and re-baselining simulation so a
  // seek never produces a simulation jump. The clock is seeked exactly once.
  // With no movie open, seeks the audio-only master timeline (clamped >= 0).
  bool seek(double seconds);
  // Resets the runtime to Idle: stops video, resets scheduler clock/stats to
  // paused at 0, clears AvRuntimeStats/lastFrame (caller GameLoop/StateMachine
  // and VideoService cumulative stats are not reset). Keeps audioAvailable().
  void reset();
  bool setLooping(bool enabled);
  bool setLoopCount(int loopCount);
  // Validates finite rate > 0; requires an active movie. Updates the d11
  // player and the master clock's platform-fallback rate together.
  bool setPlaybackRate(double rate);
  // Runtime audio-output availability. Effective master clock availability is
  // audioAvailable && useAudioMaster && movie has an audio track. Returns
  // VideoService::setAudioAvailable() (records the flag when Idle/Error).
  bool setAudioAvailable(bool available);
  bool audioAvailable() const noexcept { return audioAvailable_; }

  // --- Audio pump / clock inputs -------------------------------------------
  // Renders `frames` stereo frames through the d06 mixer bound to audioPump()
  // (silence if config.mixer is null) and reports them to the master clock.
  void renderAudio(float* interleavedStereo, size_t frames) noexcept;
  // Direct sample report (same atomic path as MixerClockPump).
  void onSamplesRendered(uint64_t frames) noexcept;
  // Sink starvation report (e.g. PS4 AudioOut underrun).
  void notifyUnderrun(uint64_t missingFrames = 0) noexcept;
  // AudioRenderCallback trampoline with `this` as user pointer.
  static void audioRenderCallback(void* user, float* interleavedStereo,
                                  size_t frames) noexcept;

  // --- Presentation tick ----------------------------------------------------
  // Advances clock -> video -> end/stop handling -> simulation exactly once.
  AvFrameReport tickFrame();

  // --- Inspection -----------------------------------------------------------
  const AvFrameReport& lastFrame() const noexcept { return lastFrame_; }
  const AvRuntimeStats& stats() const noexcept { return stats_; }
  bool isRunning() const noexcept { return scheduler_.isRunning(); }
  bool isPlayingMovie() const noexcept { return video_.isPlaying(); }
  // Deterministic text report: runtime counters + scheduler report + video
  // service report (fixed 6 decimal digits).
  std::string makeReport() const;

 private:
  void applyAudioAvailability();

  AvRuntimeConfig config_;
  dg::avsync::PresentationScheduler scheduler_;
  SchedulerExternalAudioClock externalClock_;
  dg::avsync::MixerClockPump audioPump_;
  VideoService video_;
  dg::core::GameLoop* gameLoop_ = nullptr;
  bool audioAvailable_ = true;
  AvRuntimeStats stats_{};
  AvFrameReport lastFrame_{};
};

}  // namespace dg::runtime
