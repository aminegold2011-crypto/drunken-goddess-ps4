// Host-testable timestamp / frame-index helpers for PS4 video playback.
//
// The player contract (docs/architecture/video.md / src/video/video_player.cpp)
// selects a frame as:
//   min(frameCount - 1, floor(localTime * fps + 1e-6))
// These helpers mirror that contract for the PS4 decoder hook and pacer, and
// add rational frame-rate and stream timestamp conversion used by the FFmpeg
// software decode hook (PTS/DTS -> frame index / seconds).
#pragma once

#include <cstdint>

namespace dg::video {

struct RationalFps {
  uint32_t num = 0;
  uint32_t den = 0;

  bool valid() const noexcept { return num > 0 && den > 0; }
};

double rationalFpsToDouble(const RationalFps& fps) noexcept;
// Seconds per frame, or 0 when invalid.
double secondsPerFrame(const RationalFps& fps) noexcept;

// Mirrors VideoPlayer frame selection: clamps to [0, frameCount-1].
// Returns 0 when frameCount == 0 or fps <= 0 is not finite.
uint32_t frameIndexForTime(double seconds, double fps,
                           uint32_t frameCount) noexcept;

double frameTimestampSeconds(uint32_t frameIndex, double fps) noexcept;

// Stream timestamp helpers (e.g. FFmpeg AVStream::time_base = 1/den).
double streamTimestampToSeconds(int64_t pts, int32_t timeBaseNum,
                                int32_t timeBaseDen) noexcept;
int64_t secondsToStreamTimestamp(double seconds, int32_t timeBaseNum,
                                 int32_t timeBaseDen) noexcept;

// Frame index for a decoded presentation timestamp relative to stream start.
// Negative or tiny negative values clamp to 0; values beyond frameCount-1
// clamp to frameCount-1.
uint32_t frameIndexFromStreamPts(int64_t pts, int64_t streamStartPts,
                                 int32_t timeBaseNum, int32_t timeBaseDen,
                                 double fps, uint32_t frameCount) noexcept;

// Constant-frame-rate schedule helper for the PS4 software decoder hook.
// Produces exact frame timestamps for 24/30/23.976/29.97 fps and detects
// regressed presentation timestamps (which libavcodec should already have
// reordered, but the hook guards against).
class FramePtsSchedule {
 public:
  void reset(double fps, uint32_t frameCount) noexcept;
  bool valid() const noexcept { return fps_ > 0.0 && frameCount_ > 0; }
  double fps() const noexcept { return fps_; }
  uint32_t frameCount() const noexcept { return frameCount_; }
  double frameTime(uint32_t frameIndex) const noexcept;
  uint32_t frameForTime(double seconds) const noexcept;

  // Checks monotonic stream PTS (in seconds) for decoded frames; returns false
  // if the timestamp regresses beyond a small epsilon.
  bool acceptPts(double ptsSeconds, uint32_t* frameIndexOut) noexcept;

 private:
  double fps_ = 0.0;
  uint32_t frameCount_ = 0;
  bool hasLastPts_ = false;
  double lastPtsSeconds_ = 0.0;
};

}  // namespace dg::video
