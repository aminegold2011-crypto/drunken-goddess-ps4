#include "ps4_audio_clock.h"

#include <algorithm>
#include <cmath>
#include <limits>

namespace dg::video {
namespace {

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

}  // namespace

Ps4AudioOutClock::Ps4AudioOutClock(const Ps4AudioOutClockConfig& config) {
  std::string ignored;
  configure(config, &ignored);
}

bool Ps4AudioOutClock::configure(const Ps4AudioOutClockConfig& config,
                                 std::string* error) {
  if (config.sampleRate < 8000 || config.sampleRate > 192000) {
    setError(error, "PS4 audio clock sampleRate out of range (8000..192000)");
    return false;
  }
  if (config.nominalGrainFrames == 0 ||
      config.nominalGrainFrames > config.sampleRate) {
    setError(error, "PS4 audio clock nominalGrainFrames must be 1..sampleRate");
    return false;
  }
  if (config.repayFramesPerGrain > config.nominalGrainFrames) {
    setError(error,
             "PS4 audio clock repayFramesPerGrain must not exceed the grain");
    return false;
  }
  if (config.maxDebtFrames > config.sampleRate * 10u) {
    setError(error, "PS4 audio clock maxDebtFrames exceeds 10 seconds");
    return false;
  }
  if (!std::isfinite(config.avSyncOffsetMs)) {
    setError(error, "PS4 audio clock avSyncOffsetMs must be finite");
    return false;
  }
  if (!anchored_ && debtFrames_ > config.maxDebtFrames) {
    debtFrames_ = config.maxDebtFrames;
  }
  config_ = config;
  avSyncOffsetMs_ = config.avSyncOffsetMs;
  return true;
}

bool Ps4AudioOutClock::anchor(double mediaSeconds) {
  if (!std::isfinite(mediaSeconds)) {
    unavailableReason_ = "PS4 audio clock anchor requires a finite media time";
    deviceAvailable_ = false;
    return false;
  }
  baseSeconds_ = mediaSeconds;
  hardwareFrames_ = 0;
  debtFrames_ = 0;
  anchored_ = true;
  deviceAvailable_ = true;
  unavailableReason_.clear();
  ++stats_.anchors;
  return true;
}

void Ps4AudioOutClock::markUnavailable(const std::string& reason) {
  deviceAvailable_ = false;
  unavailableReason_ =
      reason.empty() ? std::string("PS4 audio device unavailable") : reason;
}

void Ps4AudioOutClock::setPlaying(bool playing) noexcept {
  playing_ = playing;
}

uint32_t Ps4AudioOutClock::submitGrain(uint32_t frames,
                                       uint32_t contentFrames) {
  if (frames == 0) {
    return 0;
  }
  if (!available() || !playing_) {
    ++stats_.pausedGrains;
    return 0;
  }
  if (contentFrames > frames) {
    contentFrames = frames;
  }
  ++stats_.grainsSubmitted;
  hardwareFrames_ += frames;
  stats_.framesOutput += frames;

  if (contentFrames < frames) {
    const uint32_t pad = frames - contentFrames;
    stats_.contentFrames += contentFrames;
    stats_.silenceFrames += pad;
    ++stats_.underrunGrains;
    const uint32_t room =
        config_.maxDebtFrames > debtFrames_
            ? config_.maxDebtFrames - debtFrames_
            : 0u;
    const uint32_t added = std::min(pad, room);
    debtFrames_ += added;
    stats_.droppedDebtFrames += static_cast<uint64_t>(pad - added);
    stats_.maxDebtFramesObserved =
        std::max<uint64_t>(stats_.maxDebtFramesObserved, debtFrames_);
    return 0;
  }

  stats_.contentFrames += frames;
  ++stats_.contentGrains;
  if (debtFrames_ == 0) {
    return 0;
  }
  const uint32_t repay =
      std::min({config_.repayFramesPerGrain, debtFrames_, frames});
  debtFrames_ -= repay;
  stats_.repaidFrames += repay;
  if (repay > 0) {
    ++stats_.repaymentGrains;
  }
  return repay;
}

void Ps4AudioOutClock::setAvSyncOffsetMs(double offsetMs) noexcept {
  if (std::isfinite(offsetMs)) {
    avSyncOffsetMs_ = offsetMs;
    config_.avSyncOffsetMs = offsetMs;
  }
}

bool Ps4AudioOutClock::available() const {
  return anchored_ && deviceAvailable_;
}

bool Ps4AudioOutClock::isPlaying() const {
  return available() && playing_;
}

double Ps4AudioOutClock::mediaTimeSeconds() const {
  if (!anchored_) {
    return baseSeconds_;
  }
  const double rate = static_cast<double>(config_.sampleRate);
  return baseSeconds_ + static_cast<double>(hardwareFrames_) / rate +
         avSyncOffsetMs_ / 1000.0;
}

void Ps4AudioOutClock::onSeek(double mediaSeconds) {
  if (!std::isfinite(mediaSeconds)) {
    return;
  }
  baseSeconds_ = mediaSeconds;
  hardwareFrames_ = 0;
  debtFrames_ = 0;
  ++stats_.seeks;
}

}  // namespace dg::video
