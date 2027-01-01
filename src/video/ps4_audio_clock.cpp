#include "ps4_audio_clock.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <limits>

namespace dg::video {
namespace {

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

}  // namespace

double Ps4AudioOutClock::bitsToDouble(uint64_t bits) noexcept {
  double value = 0.0;
  std::memcpy(&value, &bits, sizeof(value));
  return value;
}

uint64_t Ps4AudioOutClock::doubleToBits(double value) noexcept {
  uint64_t bits = 0;
  std::memcpy(&bits, &value, sizeof(bits));
  return bits;
}

void Ps4AudioOutClock::lockWriter() const noexcept {
  while (writeLock_.exchange(true, std::memory_order_acquire)) {
    // Critical sections are a handful of instructions; spin with a short
    // pause so the audio thread and the game thread never sleep on each other.
    for (int i = 0; i < 64; ++i) {
      std::atomic_signal_fence(std::memory_order_seq_cst);
    }
  }
}

void Ps4AudioOutClock::unlockWriter() const noexcept {
  writeLock_.store(false, std::memory_order_release);
}

void Ps4AudioOutClock::beginWrite() noexcept {
  lockWriter();
  seq_.fetch_add(1, std::memory_order_acq_rel);  // odd: update in progress
}

void Ps4AudioOutClock::endWrite() noexcept {
  seq_.fetch_add(1, std::memory_order_release);  // even: consistent again
  unlockWriter();
}

void Ps4AudioOutClock::setReason(std::string* reason,
                                 const std::string& value) const noexcept {
  // Caller holds the writer lock; reasonLock_ only excludes reason readers.
  while (reasonLock_.exchange(true, std::memory_order_acquire)) {
    for (int i = 0; i < 64; ++i) {
      std::atomic_signal_fence(std::memory_order_seq_cst);
    }
  }
  *reason = value;
  reasonLock_.store(false, std::memory_order_release);
}

bool Ps4AudioOutClock::readSnapshot(Snapshot* out) const noexcept {
  for (int attempt = 0; attempt < 1024; ++attempt) {
    const uint32_t s1 = seq_.load(std::memory_order_acquire);
    if ((s1 & 1u) != 0u) {
      continue;
    }
    Snapshot snap;
    const uint8_t flags = flags_.load(std::memory_order_relaxed);
    snap.anchored = (flags & kFlagAnchored) != 0;
    snap.deviceAvailable = (flags & kFlagDeviceAvailable) != 0;
    snap.playing = (flags & kFlagPlaying) != 0;
    snap.baseSeconds =
        bitsToDouble(baseBits_.load(std::memory_order_relaxed));
    snap.hardwareFrames = hardwareFrames_.load(std::memory_order_relaxed);
    snap.debtFrames = debtFrames_.load(std::memory_order_relaxed);
    snap.avSyncOffsetMs =
        bitsToDouble(avOffsetBits_.load(std::memory_order_relaxed));
    std::atomic_thread_fence(std::memory_order_acquire);
    const uint32_t s2 = seq_.load(std::memory_order_relaxed);
    if (s1 != s2) {
      continue;
    }
    if (out != nullptr) {
      *out = snap;
    }
    return true;
  }
  return false;
}

Ps4AudioOutClock::Ps4AudioOutClock(const Ps4AudioOutClockConfig& config) {
  // Keep a valid default configuration even if the caller passes an invalid
  // one to the constructor (mirrors the previous behaviour).
  Ps4AudioOutClockConfig defaults;
  config_ = defaults;
  avOffsetBits_.store(doubleToBits(defaults.avSyncOffsetMs),
                      std::memory_order_relaxed);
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
  beginWrite();
  const uint8_t flags = flags_.load(std::memory_order_relaxed);
  const bool anchored = (flags & kFlagAnchored) != 0;
  uint32_t debt = debtFrames_.load(std::memory_order_relaxed);
  if (!anchored && debt > config.maxDebtFrames) {
    debt = config.maxDebtFrames;
    debtFrames_.store(debt, std::memory_order_relaxed);
  }
  config_ = config;
  avOffsetBits_.store(doubleToBits(config.avSyncOffsetMs),
                      std::memory_order_relaxed);
  endWrite();
  return true;
}

Ps4AudioOutClockConfig Ps4AudioOutClock::config() const noexcept {
  lockWriter();
  Ps4AudioOutClockConfig snapshot = config_;
  unlockWriter();
  return snapshot;
}

std::string Ps4AudioOutClock::unavailableReason() const {
  while (reasonLock_.exchange(true, std::memory_order_acquire)) {
    for (int i = 0; i < 64; ++i) {
      std::atomic_signal_fence(std::memory_order_seq_cst);
    }
  }
  std::string copy = unavailableReason_;
  reasonLock_.store(false, std::memory_order_release);
  return copy;
}

bool Ps4AudioOutClock::anchor(double mediaSeconds) {
  if (!std::isfinite(mediaSeconds)) {
    beginWrite();
    const uint8_t flags = flags_.load(std::memory_order_relaxed);
    flags_.store(static_cast<uint8_t>(flags & ~kFlagDeviceAvailable),
                 std::memory_order_relaxed);
    setReason(&unavailableReason_,
              "PS4 audio clock anchor requires a finite media time");
    endWrite();
    return false;
  }
  beginWrite();
  baseBits_.store(doubleToBits(mediaSeconds), std::memory_order_relaxed);
  hardwareFrames_.store(0, std::memory_order_relaxed);
  debtFrames_.store(0, std::memory_order_relaxed);
  const uint8_t flags = flags_.load(std::memory_order_relaxed);
  flags_.store(static_cast<uint8_t>(flags | kFlagAnchored |
                                    kFlagDeviceAvailable),
               std::memory_order_relaxed);
  setReason(&unavailableReason_, std::string());
  anchors_.fetch_add(1, std::memory_order_relaxed);
  endWrite();
  return true;
}

void Ps4AudioOutClock::markUnavailable(const std::string& reason) {
  beginWrite();
  const uint8_t flags = flags_.load(std::memory_order_relaxed);
  flags_.store(static_cast<uint8_t>(flags & ~kFlagDeviceAvailable),
               std::memory_order_relaxed);
  setReason(&unavailableReason_,
            reason.empty() ? std::string("PS4 audio device unavailable")
                           : reason);
  endWrite();
}

void Ps4AudioOutClock::setPlaying(bool playing) noexcept {
  beginWrite();
  uint8_t flags = flags_.load(std::memory_order_relaxed);
  if (playing) {
    flags = static_cast<uint8_t>(flags | kFlagPlaying);
  } else {
    flags = static_cast<uint8_t>(flags & ~kFlagPlaying);
  }
  flags_.store(flags, std::memory_order_relaxed);
  endWrite();
}

uint32_t Ps4AudioOutClock::submitPlayingGrainLocked(uint32_t frames,
                                                    uint32_t contentFrames) {
  if (contentFrames > frames) {
    contentFrames = frames;
  }
  grainsSubmitted_.fetch_add(1, std::memory_order_relaxed);
  uint64_t hw = hardwareFrames_.load(std::memory_order_relaxed) + frames;
  hardwareFrames_.store(hw, std::memory_order_relaxed);
  framesOutput_.fetch_add(frames, std::memory_order_relaxed);

  uint32_t repay = 0;
  if (contentFrames < frames) {
    const uint32_t pad = frames - contentFrames;
    contentFrames_.fetch_add(contentFrames, std::memory_order_relaxed);
    silenceFrames_.fetch_add(pad, std::memory_order_relaxed);
    underrunGrains_.fetch_add(1, std::memory_order_relaxed);
    const uint32_t debt = debtFrames_.load(std::memory_order_relaxed);
    const uint32_t room =
        config_.maxDebtFrames > debt ? config_.maxDebtFrames - debt : 0u;
    const uint32_t added = std::min(pad, room);
    const uint32_t newDebt = debt + added;
    debtFrames_.store(newDebt, std::memory_order_relaxed);
    droppedDebtFrames_.fetch_add(static_cast<uint64_t>(pad - added),
                                 std::memory_order_relaxed);
    uint64_t observed = maxDebtFramesObserved_.load(std::memory_order_relaxed);
    if (newDebt > observed) {
      maxDebtFramesObserved_.store(newDebt, std::memory_order_relaxed);
    }
  } else {
    contentFrames_.fetch_add(frames, std::memory_order_relaxed);
    contentGrains_.fetch_add(1, std::memory_order_relaxed);
    const uint32_t debt = debtFrames_.load(std::memory_order_relaxed);
    if (debt != 0) {
      repay = std::min({config_.repayFramesPerGrain, debt, frames});
      debtFrames_.store(debt - repay, std::memory_order_relaxed);
      repaidFrames_.fetch_add(repay, std::memory_order_relaxed);
      if (repay > 0) {
        repaymentGrains_.fetch_add(1, std::memory_order_relaxed);
      }
    }
  }
  return repay;
}

uint32_t Ps4AudioOutClock::submitGrain(uint32_t frames,
                                       uint32_t contentFrames) {
  if (frames == 0) {
    return 0;
  }
  beginWrite();
  const uint8_t flags = flags_.load(std::memory_order_relaxed);
  const bool available =
      (flags & (kFlagAnchored | kFlagDeviceAvailable)) ==
      (kFlagAnchored | kFlagDeviceAvailable);
  const bool playing = (flags & kFlagPlaying) != 0;
  if (!available || !playing) {
    pausedGrains_.fetch_add(1, std::memory_order_relaxed);
    endWrite();
    return 0;
  }
  const uint32_t repay = submitPlayingGrainLocked(frames, contentFrames);
  endWrite();
  return repay;
}

void Ps4AudioOutClock::notePausedGrain(uint32_t frames) {
  if (frames == 0) {
    return;
  }
  beginWrite();
  pausedGrains_.fetch_add(1, std::memory_order_relaxed);
  endWrite();
}

uint32_t Ps4AudioOutClock::submitPlayingGrain(uint32_t frames,
                                              uint32_t contentFrames) {
  if (frames == 0) {
    return 0;
  }
  beginWrite();
  const uint8_t flags = flags_.load(std::memory_order_relaxed);
  const bool available =
      (flags & (kFlagAnchored | kFlagDeviceAvailable)) ==
      (kFlagAnchored | kFlagDeviceAvailable);
  if (!available) {
    // Device went away before the grain was submitted: do not advance the
    // frozen timeline.
    pausedGrains_.fetch_add(1, std::memory_order_relaxed);
    endWrite();
    return 0;
  }
  const uint32_t repay = submitPlayingGrainLocked(frames, contentFrames);
  endWrite();
  return repay;
}

void Ps4AudioOutClock::setAvSyncOffsetMs(double offsetMs) noexcept {
  if (!std::isfinite(offsetMs)) {
    return;
  }
  beginWrite();
  avOffsetBits_.store(doubleToBits(offsetMs), std::memory_order_relaxed);
  config_.avSyncOffsetMs = offsetMs;
  endWrite();
}

Ps4AudioOutClockStats Ps4AudioOutClock::stats() const noexcept {
  Ps4AudioOutClockStats out;
  for (int attempt = 0; attempt < 1024; ++attempt) {
    const uint32_t s1 = seq_.load(std::memory_order_acquire);
    if ((s1 & 1u) != 0u) {
      continue;
    }
    Ps4AudioOutClockStats snap;
    snap.grainsSubmitted = grainsSubmitted_.load(std::memory_order_relaxed);
    snap.framesOutput = framesOutput_.load(std::memory_order_relaxed);
    snap.contentFrames = contentFrames_.load(std::memory_order_relaxed);
    snap.silenceFrames = silenceFrames_.load(std::memory_order_relaxed);
    snap.underrunGrains = underrunGrains_.load(std::memory_order_relaxed);
    snap.contentGrains = contentGrains_.load(std::memory_order_relaxed);
    snap.repaidFrames = repaidFrames_.load(std::memory_order_relaxed);
    snap.repaymentGrains = repaymentGrains_.load(std::memory_order_relaxed);
    snap.droppedDebtFrames =
        droppedDebtFrames_.load(std::memory_order_relaxed);
    snap.pausedGrains = pausedGrains_.load(std::memory_order_relaxed);
    snap.seeks = seeks_.load(std::memory_order_relaxed);
    snap.anchors = anchors_.load(std::memory_order_relaxed);
    snap.maxDebtFramesObserved =
        maxDebtFramesObserved_.load(std::memory_order_relaxed);
    std::atomic_thread_fence(std::memory_order_acquire);
    const uint32_t s2 = seq_.load(std::memory_order_relaxed);
    if (s1 != s2) {
      continue;
    }
    out = snap;
    break;
  }
  return out;
}

void Ps4AudioOutClock::resetStats() noexcept {
  beginWrite();
  grainsSubmitted_.store(0, std::memory_order_relaxed);
  framesOutput_.store(0, std::memory_order_relaxed);
  contentFrames_.store(0, std::memory_order_relaxed);
  silenceFrames_.store(0, std::memory_order_relaxed);
  underrunGrains_.store(0, std::memory_order_relaxed);
  contentGrains_.store(0, std::memory_order_relaxed);
  repaidFrames_.store(0, std::memory_order_relaxed);
  repaymentGrains_.store(0, std::memory_order_relaxed);
  droppedDebtFrames_.store(0, std::memory_order_relaxed);
  pausedGrains_.store(0, std::memory_order_relaxed);
  seeks_.store(0, std::memory_order_relaxed);
  anchors_.store(0, std::memory_order_relaxed);
  maxDebtFramesObserved_.store(0, std::memory_order_relaxed);
  endWrite();
}

bool Ps4AudioOutClock::available() const {
  const uint8_t flags = flags_.load(std::memory_order_acquire);
  return (flags & (kFlagAnchored | kFlagDeviceAvailable)) ==
         (kFlagAnchored | kFlagDeviceAvailable);
}

bool Ps4AudioOutClock::isPlaying() const {
  const uint8_t flags = flags_.load(std::memory_order_acquire);
  return (flags & (kFlagAnchored | kFlagDeviceAvailable | kFlagPlaying)) ==
         (kFlagAnchored | kFlagDeviceAvailable | kFlagPlaying);
}

double Ps4AudioOutClock::mediaTimeSeconds() const {
  Snapshot snap;
  if (!readSnapshot(&snap)) {
    // Extremely unlikely (writer preempted for 1024 reads): fall back to a
    // single atomic read of the device timeline.
    snap.anchored = isAnchored();
    snap.baseSeconds = bitsToDouble(baseBits_.load(std::memory_order_acquire));
    snap.hardwareFrames = hardwareFrames_.load(std::memory_order_acquire);
    snap.avSyncOffsetMs =
        bitsToDouble(avOffsetBits_.load(std::memory_order_acquire));
  }
  if (!snap.anchored) {
    return snap.baseSeconds;
  }
  const double rate = static_cast<double>(config_.sampleRate);
  return snap.baseSeconds +
         static_cast<double>(snap.hardwareFrames) / rate +
         snap.avSyncOffsetMs / 1000.0;
}

void Ps4AudioOutClock::onSeek(double mediaSeconds) {
  if (!std::isfinite(mediaSeconds)) {
    return;
  }
  beginWrite();
  baseBits_.store(doubleToBits(mediaSeconds), std::memory_order_relaxed);
  hardwareFrames_.store(0, std::memory_order_relaxed);
  debtFrames_.store(0, std::memory_order_relaxed);
  seeks_.fetch_add(1, std::memory_order_relaxed);
  endWrite();
}

}  // namespace dg::video
