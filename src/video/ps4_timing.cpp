#include "ps4_timing.h"

#include <cmath>
#include <limits>

namespace dg::video {
namespace {

constexpr double kFrameEpsilon = 1e-6;

}  // namespace

double rationalFpsToDouble(const RationalFps& fps) noexcept {
  if (!fps.valid()) {
    return 0.0;
  }
  return static_cast<double>(fps.num) / static_cast<double>(fps.den);
}

double secondsPerFrame(const RationalFps& fps) noexcept {
  if (!fps.valid()) {
    return 0.0;
  }
  return static_cast<double>(fps.den) / static_cast<double>(fps.num);
}

uint32_t frameIndexForTime(double seconds, double fps,
                           uint32_t frameCount) noexcept {
  if (frameCount == 0 || !(fps > 0.0) || !std::isfinite(fps) ||
      !std::isfinite(seconds) || seconds <= 0.0) {
    return 0;
  }
  const double scaled = seconds * fps + kFrameEpsilon;
  if (!(scaled > 0.0)) {
    return 0;
  }
  const double limit = static_cast<double>(frameCount - 1);
  if (scaled >= limit) {
    return frameCount - 1;
  }
  const double floored = std::floor(scaled);
  if (floored < 0.0) {
    return 0;
  }
  const uint32_t index = static_cast<uint32_t>(floored);
  return index >= frameCount ? frameCount - 1 : index;
}

double frameTimestampSeconds(uint32_t frameIndex, double fps) noexcept {
  if (!(fps > 0.0) || !std::isfinite(fps)) {
    return 0.0;
  }
  return static_cast<double>(frameIndex) / fps;
}

double streamTimestampToSeconds(int64_t pts, int32_t timeBaseNum,
                                int32_t timeBaseDen) noexcept {
  if (timeBaseDen <= 0 || pts == std::numeric_limits<int64_t>::min()) {
    return 0.0;
  }
  return static_cast<double>(pts) * static_cast<double>(timeBaseNum) /
         static_cast<double>(timeBaseDen);
}

int64_t secondsToStreamTimestamp(double seconds, int32_t timeBaseNum,
                                 int32_t timeBaseDen) noexcept {
  if (timeBaseNum <= 0 || timeBaseDen <= 0 || !std::isfinite(seconds)) {
    return 0;
  }
  const double ticksPerSecond =
      static_cast<double>(timeBaseDen) / static_cast<double>(timeBaseNum);
  const double scaled = seconds * ticksPerSecond;
  if (scaled >= static_cast<double>(std::numeric_limits<int64_t>::max())) {
    return std::numeric_limits<int64_t>::max();
  }
  if (scaled <= static_cast<double>(std::numeric_limits<int64_t>::min())) {
    return std::numeric_limits<int64_t>::min();
  }
  return static_cast<int64_t>(std::llround(scaled));
}

uint32_t frameIndexFromStreamPts(int64_t pts, int64_t streamStartPts,
                                 int32_t timeBaseNum, int32_t timeBaseDen,
                                 double fps, uint32_t frameCount) noexcept {
  if (frameCount == 0 || !(fps > 0.0) || !std::isfinite(fps)) {
    return 0;
  }
  const int64_t relative = pts - streamStartPts;
  const double seconds =
      streamTimestampToSeconds(relative, timeBaseNum, timeBaseDen);
  if (!std::isfinite(seconds) || seconds <= 0.0) {
    return 0;
  }
  const double scaled = seconds * fps + kFrameEpsilon;
  if (scaled >= static_cast<double>(frameCount - 1)) {
    return frameCount - 1;
  }
  if (scaled <= 0.0) {
    return 0;
  }
  return static_cast<uint32_t>(std::floor(scaled));
}

void FramePtsSchedule::reset(double fps, uint32_t frameCount) noexcept {
  fps_ = (fps > 0.0 && std::isfinite(fps)) ? fps : 0.0;
  frameCount_ = frameCount;
  hasLastPts_ = false;
  lastPtsSeconds_ = 0.0;
}

double FramePtsSchedule::frameTime(uint32_t frameIndex) const noexcept {
  return frameTimestampSeconds(frameIndex, fps_);
}

uint32_t FramePtsSchedule::frameForTime(double seconds) const noexcept {
  return frameIndexForTime(seconds, fps_, frameCount_);
}

bool FramePtsSchedule::acceptPts(double ptsSeconds,
                                 uint32_t* frameIndexOut) noexcept {
  if (!valid() || !std::isfinite(ptsSeconds)) {
    return false;
  }
  const double tolerance = 0.25 / fps_;  // quarter-frame jitter tolerance
  if (hasLastPts_ && ptsSeconds + tolerance < lastPtsSeconds_) {
    return false;
  }
  if (!hasLastPts_ || ptsSeconds > lastPtsSeconds_) {
    lastPtsSeconds_ = ptsSeconds;
  }
  hasLastPts_ = true;
  if (frameIndexOut != nullptr) {
    *frameIndexOut = frameForTime(ptsSeconds);
  }
  return true;
}

}  // namespace dg::video
