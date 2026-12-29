// A/V presentation scheduler tying d06 audio frames, d11 video frame timing
// and d08 game-loop fixed steps to one master timeline (task r09).
//
// Per host frame the caller invokes tick() once:
//   1. AudioMasterClock::update() integrates platform time, rendered audio
//      samples, drift slew/hard resync, stall timeout and underrun fallback.
//   2. The scheduler computes the presentation-time delta since the previous
//      tick (0 while paused; re-baselined on seek/reset/open) and captures it
//      for the simulation step.
//   3. If a video is open, dg::video::VideoPlayer::update() runs with the real
//      platform delta of the tick (0 while paused). Frames are selected from
//      the smoothed master timeline via VideoAudioClockBridge, staged and
//      uploaded through FrameSink callbacks.
//   4. A video that reaches Ended pauses the clock and puts the scheduler in
//      Ended (play() replays from t=0 with a fresh loop allowance).
//   5. If a d08 dg::core::GameLoop is attached and the presentation delta is
//      positive, GameLoop::advance(presentationDelta) runs the fixed-step
//      simulation and issues the interpolated render. Because video update
//      runs first, state render calls observe the frame uploaded this tick.
//
// Invariants
//  - Only tick() advances the clock, the video timeline (while playing) and
//    the attached game loop. Transport calls only change state/baseline.
//  - Paused ticks integrate nothing: presentation stays fixed, video
//    update(0) may upload a seek-pending frame, the game loop is not advanced.
//  - seek() re-baselines the simulation so a seek never produces a simulation
//    jump. A backward hard audio resync yields presentationDelta <= 0, is
//    clamped to 0 and never rewinds the game loop; a forward hard resync is
//    clamped/dropped by d08 LoopConfig (max_frame_dt / max_fixed_steps).
//  - reset() restores the initial state (paused at mediaSeconds, clock and
//    scheduler stats cleared, tick counter 0). d11 VideoPlayer stats and the
//    attached GameLoop/StateMachine are not reset by reset().
//  - openVideo() requires no video sink when only callbacks are needed; a null
//    sink is treated as an always-successful upload.
#pragma once

#include <cstdint>
#include <memory>
#include <string>

#include "avsync/audio_master_clock.h"
#include "avsync/frame_stage.h"
#include "avsync/video_clock_bridge.h"
#include "core/game_loop.h"
#include "video_player.h"
#include "video_source.h"
#include "video_types.h"
#include "video_uploader.h"

namespace dg::avsync {

enum class SchedulerState : uint8_t {
  Paused = 0,
  Playing = 1,
  Ended = 2,  // video reached its end and paused the master clock
};

const char* schedulerStateName(SchedulerState state) noexcept;

struct SchedulerConfig {
  AudioMasterClockConfig clock{};
  // true: d11 VideoPlayer receives a VideoAudioClockBridge backed by clock()
  //       (audio-samples master, platform-time fallback handled by the clock).
  // false: the bridge reports unavailable, the player uses its own wall
  //       timeline and the master clock is pinned to PlatformTimer.
  bool useAudioMaster = true;
  // Playback options used by the openVideo(source, uri, sink, error) overload.
  dg::video::PlaybackOptions video{};
};

struct SchedulerStats {
  uint64_t ticks = 0;              // tick() calls since construction/reset
  uint64_t runningTicks = 0;       // clock was running at tick start
  uint64_t pausedTicks = 0;        // clock was paused at tick start
  uint64_t stalledTicks = 0;       // clock on platform fallback (stall/underrun)
  uint64_t underrunTicks = 0;      // clock.underrunActive at tick end
  uint64_t framesStaged = 0;       // frames handed to FrameSink::upload
  uint64_t framesUploaded = 0;     // frames accepted by staging + sink
  uint64_t uploadFailures = 0;     // staging rejected or sink upload failed
  uint64_t stagingRejected = 0;    // subset of uploadFailures rejected by staging
  uint64_t videoLoops = 0;         // loop crossings reported by the player
  uint64_t videoEnds = 0;          // transitions into SchedulerState::Ended
  uint64_t seeks = 0;              // successful scheduler seek() calls
  uint64_t plays = 0;              // paused/ended -> playing transitions
  uint64_t pauses = 0;             // playing -> paused transitions
  uint64_t simTicksRun = 0;        // sum of GameLoop AdvanceResult::ticks_run
  uint64_t simTicksDropped = 0;    // sum of AdvanceResult::dropped_steps
};

struct SchedulerTickReport {
  uint64_t tick = 0;               // 1-based tick index
  bool running = false;            // master clock running after this tick
  ClockMaster master = ClockMaster::Paused;
  double presentationSeconds = 0.0;
  double presentationDeltaSeconds = 0.0;  // fed to the game loop
  double audioSeconds = 0.0;
  double driftSeconds = 0.0;
  double effectiveRate = 0.0;
  bool audioStalled = false;       // clock on platform fallback this tick
  bool underrun = false;           // clock underrun active this tick

  bool videoOpen = false;
  dg::video::UpdateResult video{};
  bool videoEnded = false;         // player is in Ended after this tick
  bool pausedByVideoEnd = false;   // playback stopped here (video reached end)

  bool hasGameLoop = false;
  uint32_t simTicksRun = 0;
  uint32_t simDroppedSteps = 0;
  double interpolationAlpha = 1.0;
  bool simRendered = false;
};

class PresentationScheduler {
 public:
  explicit PresentationScheduler(const SchedulerConfig& config = {},
                                 PlatformTimer* timer = nullptr);
  ~PresentationScheduler();

  PresentationScheduler(const PresentationScheduler&) = delete;
  PresentationScheduler& operator=(const PresentationScheduler&) = delete;

  // --- Component access ---------------------------------------------------
  AudioMasterClock& clock() noexcept { return clock_; }
  const AudioMasterClock& clock() const noexcept { return clock_; }
  dg::video::VideoPlayer& player() noexcept { return player_; }
  const dg::video::VideoPlayer& player() const noexcept { return player_; }

  // --- Audio pump (thread-safe: forwards to atomic clock counters) --------
  void onSamplesRendered(uint64_t frames) noexcept;
  void notifyUnderrun(uint64_t missingFrames = 0) noexcept;

  // --- d08 fixed-step loop integration (non-owning, optional) -------------
  void attachGameLoop(dg::core::GameLoop* loop) noexcept { gameLoop_ = loop; }
  dg::core::GameLoop* gameLoop() const noexcept { return gameLoop_; }

  // --- Staging/upload callbacks -------------------------------------------
  void setStageCallback(FrameStageCallback callback);
  void setUploadCallback(FrameUploadCallback callback);

  // --- Video lifecycle ----------------------------------------------------
  // Resets the master clock to a paused epoch at 0 and opens `source` on the
  // owned d11 VideoPlayer with `sink` (may be null for callback-only use).
  // The scheduler ends Paused, or Playing when options.autoplay is true.
  bool openVideo(std::unique_ptr<dg::video::VideoSource> source,
                 const std::string& uri,
                 const dg::video::PlaybackOptions& options,
                 dg::video::VideoFrameUploader* sink,
                 std::string* error = nullptr);
  // Overload using config().video options.
  bool openVideo(std::unique_ptr<dg::video::VideoSource> source,
                 const std::string& uri,
                 dg::video::VideoFrameUploader* sink,
                 std::string* error = nullptr);
  // Closes the player (forwards onVideoClosed to the sink) and detaches the
  // sink. A still-running master clock keeps running (audio-only timeline).
  void closeVideo();
  bool hasVideo() const noexcept;

  // --- Transport ----------------------------------------------------------
  // Starts/resumes playback. From Ended, replays the video from t=0 (fresh
  // loop allowance) on a fresh clock epoch. No-op when already playing.
  void play();
  // Pauses the clock and the video. Paused ticks never advance time.
  void pause();
  // Seeks the video (clamped to [0, duration]) and/or the master clock to
  // mediaSeconds, preserving running state and re-baselining simulation.
  // Returns false for non-finite input or a closed-source seek failure.
  bool seek(double mediaSeconds);
  // Full transport/statistics reset: paused at mediaSeconds, clock and
  // scheduler stats cleared, tick index 0. The open video (if any) is paused
  // and seeked to the clamped position; the sink stays attached.
  void reset(double mediaSeconds = 0.0);
  // Enables/disables audio-master availability at runtime.
  void setAudioAvailable(bool available);
  // Sets the playback rate on both the clock (fallback/wall timeline) and the
  // video player. Returns false (leaving both unchanged) for rate <= 0/NaN.
  bool setPlaybackRate(double rate) noexcept;
  void setLooping(bool enabled) noexcept;
  void setLoopCount(int loopCount) noexcept;

  // --- Presentation tick --------------------------------------------------
  SchedulerTickReport tick();

  // --- Inspection ---------------------------------------------------------
  SchedulerState state() const noexcept { return state_; }
  bool isRunning() const noexcept { return clock_.isRunning(); }
  const SchedulerTickReport& lastTick() const noexcept { return lastTick_; }
  const SchedulerStats& stats() const noexcept { return stats_; }
  const SchedulerConfig& config() const noexcept { return config_; }
  // Deterministic text report of scheduler, master clock and (when open)
  // video player timing/statistics.
  std::string makeReport() const;

 private:
  class FrameSink;
  bool openVideoImpl(std::unique_ptr<dg::video::VideoSource> source,
                     const std::string& uri,
                     const dg::video::PlaybackOptions& options,
                     dg::video::VideoFrameUploader* sink, std::string* error);

  SchedulerConfig config_{};
  AudioMasterClock clock_;
  VideoAudioClockBridge bridge_;
  dg::video::VideoPlayer player_;
  std::unique_ptr<FrameSink> frameSink_;
  dg::core::GameLoop* gameLoop_ = nullptr;
  FrameStageCallback stageCallback_;
  FrameUploadCallback uploadCallback_;
  SchedulerState state_ = SchedulerState::Paused;
  double lastSimPresentationSeconds_ = 0.0;
  uint64_t tickIndex_ = 0;
  uint64_t stagedSerial_ = 0;
  SchedulerStats stats_{};
  SchedulerTickReport lastTick_{};
};

}  // namespace dg::avsync
