#include "avsync/video_clock_bridge.h"

namespace dg::avsync {

VideoAudioClockBridge::VideoAudioClockBridge(AudioMasterClock* clock,
                                             bool enabled) noexcept
    : clock_(clock), enabled_(enabled) {}

bool VideoAudioClockBridge::available() const {
  return enabled_ && clock_ != nullptr && clock_->audioAvailable();
}

bool VideoAudioClockBridge::isPlaying() const {
  return available() && clock_->isRunning();
}

double VideoAudioClockBridge::mediaTimeSeconds() const {
  return clock_ != nullptr ? clock_->presentationTimeSeconds() : 0.0;
}

void VideoAudioClockBridge::onSeek(double mediaSeconds) {
  if (clock_ != nullptr) {
    clock_->seek(mediaSeconds);
  }
}

}  // namespace dg::avsync
