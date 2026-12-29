#include "audio_clock.h"

#include <cmath>

namespace dg::video {

void HostAudioClock::advance(double deltaSeconds) noexcept {
  if (!available_ || !playing_) {
    return;
  }
  if (deltaSeconds > 0.0 && std::isfinite(deltaSeconds)) {
    mediaTimeSeconds_ += deltaSeconds;
  }
}

void HostAudioClock::reset(double seconds) noexcept {
  mediaTimeSeconds_ = seconds;
}

void HostAudioClock::onSeek(double mediaSeconds) {
  mediaTimeSeconds_ = mediaSeconds;
}

}  // namespace dg::video
