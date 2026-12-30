// Host-testable 60 Hz presentation pacer for PS4 video playback.
//
// c09 section 5.4:
//   * 30 fps content repeats each frame for 2 vblanks; 24 fps content displays
//     on a 2/3-vblank cadence derived from timestamps.
//   * Video picks the newest frame with pts <= clock, drops older due frames
//     only when behind the clock by more than a frame, keeps audio continuous,
//     and holds the last frame at EOF.
//   * Pause freezes the clock and repeats the current frame; seek selects the
//     frame at the seek position without counting skipped frames as drops.
//
// The pacer is clock-agnostic: callers pass the master media time from
// Ps4AudioOutClock (or a wall/process clock when a movie has no audio, e.g.
// movie index 51) once per display tick / update.
#pragma once

#include <cstdint>

namespace dg::video {

struct Ps4FramePacerConfig {
  double fps = 24.0;
  uint32_t frameCount = 0;
  // Number of late frames tolerated before dropping older due frames. c09:
  // "drop frames only when behind clock by more than a frame" => 1.
  uint32_t allowedLateFrames = 1;
};

struct Ps4FrameStep {
  bool newFrame = false;      // a new decoded frame should be presented now
  bool repeated = false;      // current/held frame repeated this tick
  bool ended = false;         // playback reached end of stream
  uint32_t frameIndex = 0;    // presented frame index (valid if newFrame or repeated)
  uint32_t droppedFrames = 0; // frames skipped before this presentation
  double mediaTimeSeconds = 0.0;
};

struct Ps4FramePacerStats {
  uint64_t ticks = 0;
  uint64_t framesPresented = 0;
  uint64_t repeatedTicks = 0;
  uint64_t droppedFrames = 0;
  uint64_t endedTicks = 0;
  uint64_t latePresentations = 0;  // behind==1 presented without dropping
  uint64_t seeks = 0;
};

class Ps4FramePacer {
 public:
  Ps4FramePacer() = default;
  explicit Ps4FramePacer(const Ps4FramePacerConfig& config);

  bool configure(const Ps4FramePacerConfig& config);
  void reset();
  const Ps4FramePacerConfig& config() const noexcept { return config_; }
  bool configured() const noexcept {
    return config_.fps > 0.0 && config_.frameCount > 0;
  }
  double durationSeconds() const noexcept;

  // Repositions to the frame containing mediaSeconds; the next advance()
  // presents that frame directly (no drop accounting for the seek itself).
  void onSeek(double mediaSeconds);

  // Processes one presentation tick at absolute master media time.
  Ps4FrameStep advance(double mediaSeconds);

  bool ended() const noexcept { return ended_; }
  uint32_t nextFrame() const noexcept { return nextFrame_; }
  bool hasPresented() const noexcept { return hasPresented_; }
  uint32_t lastPresentedFrame() const noexcept { return lastPresented_; }
  const Ps4FramePacerStats& stats() const noexcept { return stats_; }

 private:
  void presentFrame(uint32_t index, bool dropped, double mediaSeconds,
                    Ps4FrameStep* step);

  Ps4FramePacerConfig config_;
  uint32_t nextFrame_ = 0;
  uint32_t lastPresented_ = 0;
  bool hasPresented_ = false;
  bool ended_ = false;
  Ps4FramePacerStats stats_;
};

}  // namespace dg::video
