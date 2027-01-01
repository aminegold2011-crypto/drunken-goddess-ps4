#include "ps4_frame_pacer.h"

#include <cmath>
#include <limits>

#include "ps4_timing.h"

namespace dg::video {

Ps4FramePacer::Ps4FramePacer(const Ps4FramePacerConfig& config) {
  configure(config);
}

bool Ps4FramePacer::configure(const Ps4FramePacerConfig& config) {
  if (!(config.fps > 0.0) || !std::isfinite(config.fps) ||
      config.frameCount == 0) {
    return false;
  }
  config_ = config;
  reset();
  return true;
}

void Ps4FramePacer::reset() {
  nextFrame_ = 0;
  lastPresented_ = 0;
  hasPresented_ = false;
  ended_ = false;
  stats_ = Ps4FramePacerStats{};
}

double Ps4FramePacer::durationSeconds() const noexcept {
  if (!configured()) {
    return 0.0;
  }
  return static_cast<double>(config_.frameCount) / config_.fps;
}

void Ps4FramePacer::onSeek(double mediaSeconds) {
  if (!configured() || !std::isfinite(mediaSeconds)) {
    return;
  }
  double clamped = mediaSeconds;
  const double duration = durationSeconds();
  if (clamped < 0.0) {
    clamped = 0.0;
  }
  if (clamped > duration) {
    clamped = duration;
  }
  hasPresented_ = false;
  ended_ = false;
  lastPresented_ = 0;
  nextFrame_ = frameIndexForTime(clamped, config_.fps, config_.frameCount);
  ++stats_.seeks;
}

void Ps4FramePacer::presentFrame(uint32_t index, bool dropped,
                                 double mediaSeconds, Ps4FrameStep* step) {
  (void)dropped;
  step->newFrame = true;
  step->repeated = false;
  step->frameIndex = index;
  step->mediaTimeSeconds = mediaSeconds;
  lastPresented_ = index;
  hasPresented_ = true;
  nextFrame_ = index + 1;
  ++stats_.framesPresented;
}

Ps4FrameStep Ps4FramePacer::advance(double mediaSeconds) {
  Ps4FrameStep step;
  step.mediaTimeSeconds = mediaSeconds;
  if (!configured()) {
    step.frameIndex = 0;
    return step;
  }
  ++stats_.ticks;
  double t = mediaSeconds;
  if (!std::isfinite(t) || t < 0.0) {
    t = 0.0;
  }
  const double duration = durationSeconds();

  if (ended_) {
    step.ended = true;
    step.repeated = true;
    step.frameIndex = lastPresented_;
    ++stats_.repeatedTicks;
    ++stats_.endedTicks;
    return step;
  }

  const uint32_t lastIndex = config_.frameCount - 1;

  // End-of-stream: ensure the last frame was presented once, then hold it.
  if (t >= duration - 1e-9) {
    if (!hasPresented_) {
      // First tick already at/after end (or a seek to the end): present the
      // newest due frame, which is the last frame, counting skipped ones.
      const uint32_t skipped =
          nextFrame_ <= lastIndex ? lastIndex - nextFrame_ : 0;
      presentFrame(lastIndex, skipped > 0, t, &step);
      step.droppedFrames = skipped;
      stats_.droppedFrames += skipped;
      ended_ = true;
      step.ended = true;
      ++stats_.endedTicks;
      return step;
    }
    if (nextFrame_ <= lastIndex) {
      // Clock jumped to the end before every frame was shown: skip to the
      // last frame and show it once.
      const uint32_t skipped = lastIndex - nextFrame_;
      presentFrame(lastIndex, skipped > 0, t, &step);
      step.droppedFrames = skipped;
      stats_.droppedFrames += skipped;
      ended_ = true;
      step.ended = true;
      ++stats_.endedTicks;
      return step;
    }
    ended_ = true;
    step.ended = true;
    step.repeated = true;
    step.frameIndex = lastPresented_;
    ++stats_.repeatedTicks;
    ++stats_.endedTicks;
    return step;
  }

  const uint32_t target =
      frameIndexForTime(t, config_.fps, config_.frameCount);

  if (!hasPresented_) {
    // First presentation after open/seek: show the due frame immediately and
    // account for any frames skipped by a seek/jump as drops.
    const uint32_t skipped =
        target > nextFrame_ ? target - nextFrame_ : 0;
    if (skipped > 0) {
      stats_.droppedFrames += skipped;
    }
    presentFrame(target, skipped > 0, t, &step);
    step.droppedFrames = skipped;
    return step;
  }

  if (nextFrame_ >= config_.frameCount) {
    // All frames were already presented (possible near the end due to frame
    // timestamp rounding) while clock is still before duration: hold last.
    step.repeated = true;
    step.frameIndex = lastPresented_;
    ++stats_.repeatedTicks;
    return step;
  }

  if (target < nextFrame_) {
    step.repeated = true;
    step.frameIndex = lastPresented_;
    ++stats_.repeatedTicks;
    return step;
  }

  const uint32_t behind = target - nextFrame_;
  if (behind <= config_.allowedLateFrames) {
    // On time (behind == 0) or slightly late (<= allowedLateFrames): present
    // the next frame without dropping. The display catches up at 60 Hz because
    // video rates are 24/30 fps.
    presentFrame(nextFrame_, behind > 0, t, &step);
    if (behind > 0) {
      ++stats_.latePresentations;
    }
    return step;
  }

  // Behind by more than allowed -> drop older due frames and present the
  // newest due frame (c09 section 5.4). `target` is the newest frame with
  // pts <= clock, so frames nextFrame_..target-1 are skipped.
  const uint32_t skipped = target - nextFrame_;
  presentFrame(target, true, t, &step);
  step.droppedFrames = skipped;
  stats_.droppedFrames += skipped;
  return step;
}

}  // namespace dg::video
