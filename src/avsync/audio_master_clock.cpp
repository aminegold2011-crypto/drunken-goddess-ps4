#include "avsync/audio_master_clock.h"

#include <algorithm>
#include <cmath>

namespace dg::avsync {
namespace {

// Tolerance so that a stall timeout reached by summing platform-timer deltas
// (e.g. 0.01 x 20 + 0.1 x 5) still triggers at the intended boundary despite
// binary floating-point rounding.
constexpr double kTimeEpsilon = 1e-9;

double clampFinite(double value, double low, double high, double fallback) noexcept {
  if (!std::isfinite(value)) {
    return fallback;
  }
  return std::min(std::max(value, low), high);
}

}  // namespace

const char* clockMasterName(ClockMaster master) noexcept {
  switch (master) {
    case ClockMaster::Paused:
      return "paused";
    case ClockMaster::AudioSamples:
      return "audio-samples";
    case ClockMaster::PlatformTimer:
      return "platform-timer";
  }
  return "unknown";
}

AudioMasterClockConfig AudioMasterClock::sanitize(
    const AudioMasterClockConfig& config) noexcept {
  AudioMasterClockConfig out = config;
  if (out.sampleRate == 0) {
    out.sampleRate = kDefaultSampleRate;
  }
  if (!std::isfinite(out.playbackRate) || !(out.playbackRate > 0.0)) {
    out.playbackRate = 1.0;
  }
  if (!std::isfinite(out.stallTimeoutSeconds)) {
    out.stallTimeoutSeconds = 0.5;
  } else if (out.stallTimeoutSeconds < 0.0) {
    out.stallTimeoutSeconds = 0.0;
  }
  out.maxSlewRate = clampFinite(out.maxSlewRate, 0.0, 0.5, 0.05);
  if (!std::isfinite(out.hardResyncThresholdSeconds)) {
    out.hardResyncThresholdSeconds = 0.25;
  } else if (out.hardResyncThresholdSeconds < 0.0) {
    out.hardResyncThresholdSeconds = 0.0;
  }
  return out;
}

AudioMasterClock::AudioMasterClock(const AudioMasterClockConfig& config,
                                   PlatformTimer* timer)
    : config_(sanitize(config)),
      timer_(timer != nullptr ? timer : &ownedTimer_) {
  audioAvailable_.store(config_.audioAvailable, std::memory_order_release);
  reset(0.0);
  // reset() leaves audioAvailable_ and config_ intact; re-sync snapshot flag.
  snapshot_.audioAvailable = audioAvailable();
}

AudioMasterClock::~AudioMasterClock() = default;

void AudioMasterClock::syncUnderrunCounters() noexcept {
  stats_.underruns = underrunCount_.load(std::memory_order_relaxed);
  stats_.underrunFrames = underrunFrames_.load(std::memory_order_relaxed);
  snapshot_.underruns = stats_.underruns;
  snapshot_.underrunFrames = stats_.underrunFrames;
}

void AudioMasterClock::refreshPausedSnapshot() noexcept {
  snapshot_.master = ClockMaster::Paused;
  snapshot_.running = false;
  snapshot_.audioAvailable = audioAvailable();
  snapshot_.audioStalled = false;
  snapshot_.underrunActive = underrunActive_;
  snapshot_.presentationSeconds = presentationSeconds_;
  snapshot_.audioSeconds = audioSeconds_;
  snapshot_.platformExpectedSeconds = platformExpectedSeconds_;
  snapshot_.driftSeconds = driftSeconds_;
  snapshot_.driftPpm = driftPpm_;
  snapshot_.residualSeconds = residualSeconds_;
  snapshot_.slewRate = 0.0;
  snapshot_.effectiveRate = 0.0;
  snapshot_.realDeltaSeconds = 0.0;
  snapshot_.presentationDeltaSeconds = 0.0;
  snapshot_.stallSeconds = stallSeconds_;
  snapshot_.activePlatformSeconds = activePlatformSeconds_;
  snapshot_.sampleRate = config_.sampleRate;
  snapshot_.renderedFrames = samplesObserved_;
  snapshot_.totalRenderedFrames = totalSamplesObserved_;
}

void AudioMasterClock::reset(double mediaSeconds) {
  double base = 0.0;
  if (std::isfinite(mediaSeconds) && mediaSeconds > 0.0) {
    base = mediaSeconds;
  }

  running_.store(false, std::memory_order_release);
  hasFirstSample_ = false;
  fallbackActive_ = false;
  underrunActive_ = false;
  epochBaseSeconds_ = base;
  presentationSeconds_ = base;
  audioSeconds_ = base;
  platformExpectedSeconds_ = base;
  driftSeconds_ = 0.0;
  driftPpm_ = 0.0;
  residualSeconds_ = 0.0;
  slewRate_ = 0.0;
  effectiveRate_ = 0.0;
  stallSeconds_ = 0.0;
  activePlatformSeconds_ = 0.0;
  samplesObserved_ = 0;
  totalSamplesObserved_ = 0;
  renderedFrames_.store(0, std::memory_order_relaxed);
  underrunCount_.store(0, std::memory_order_relaxed);
  underrunFrames_.store(0, std::memory_order_relaxed);
  underrunSignal_.store(false, std::memory_order_relaxed);
  lastTimerSeconds_ = timer_->nowSeconds();

  stats_ = ClockStats{};
  snapshot_ = ClockSnapshot{};
  snapshot_.sampleRate = config_.sampleRate;
  snapshot_.audioAvailable = audioAvailable();
  refreshPausedSnapshot();
}

void AudioMasterClock::seek(double mediaSeconds) {
  double base = 0.0;
  if (std::isfinite(mediaSeconds) && mediaSeconds > 0.0) {
    base = mediaSeconds;
  }

  epochBaseSeconds_ = base;
  presentationSeconds_ = base;
  audioSeconds_ = base;
  platformExpectedSeconds_ = base;
  driftSeconds_ = 0.0;
  driftPpm_ = 0.0;
  residualSeconds_ = 0.0;
  slewRate_ = 0.0;
  effectiveRate_ = 0.0;
  stallSeconds_ = 0.0;
  activePlatformSeconds_ = 0.0;
  hasFirstSample_ = false;
  fallbackActive_ = false;
  underrunActive_ = false;
  underrunSignal_.store(false, std::memory_order_relaxed);
  renderedFrames_.store(0, std::memory_order_relaxed);
  samplesObserved_ = 0;
  lastTimerSeconds_ = timer_->nowSeconds();
  ++stats_.seeks;

  if (running_.load(std::memory_order_acquire)) {
    snapshot_.master = audioAvailable() ? ClockMaster::AudioSamples
                                        : ClockMaster::PlatformTimer;
    snapshot_.running = true;
  } else {
    syncUnderrunCounters();
    refreshPausedSnapshot();
    return;
  }
  syncUnderrunCounters();
  snapshot_.audioAvailable = audioAvailable();
  snapshot_.audioStalled = false;
  snapshot_.underrunActive = false;
  snapshot_.presentationSeconds = base;
  snapshot_.audioSeconds = base;
  snapshot_.platformExpectedSeconds = base;
  snapshot_.driftSeconds = 0.0;
  snapshot_.driftPpm = 0.0;
  snapshot_.residualSeconds = 0.0;
  snapshot_.slewRate = 0.0;
  snapshot_.effectiveRate = audioAvailable() ? 1.0 : config_.playbackRate;
  snapshot_.realDeltaSeconds = 0.0;
  snapshot_.presentationDeltaSeconds = 0.0;
  snapshot_.stallSeconds = 0.0;
  snapshot_.activePlatformSeconds = 0.0;
  snapshot_.sampleRate = config_.sampleRate;
  snapshot_.renderedFrames = 0;
  snapshot_.totalRenderedFrames = totalSamplesObserved_;
}

void AudioMasterClock::play() {
  if (running_.exchange(true, std::memory_order_acq_rel)) {
    return;
  }
  ++stats_.resumes;
  // Exclude the paused wall span from the next platform delta.
  lastTimerSeconds_ = timer_->nowSeconds();
  snapshot_.running = true;
  snapshot_.audioAvailable = audioAvailable();
  snapshot_.underrunActive = underrunActive_;
  snapshot_.realDeltaSeconds = 0.0;
  snapshot_.presentationDeltaSeconds = 0.0;
  if (!audioAvailable()) {
    snapshot_.master = ClockMaster::PlatformTimer;
  } else if (fallbackActive_ || underrunActive_) {
    snapshot_.master = ClockMaster::PlatformTimer;
  } else {
    snapshot_.master = ClockMaster::AudioSamples;
  }
}

void AudioMasterClock::pause() {
  if (!running_.exchange(false, std::memory_order_acq_rel)) {
    return;
  }
  ++stats_.pauses;
  syncUnderrunCounters();
  refreshPausedSnapshot();
}

void AudioMasterClock::setAudioAvailable(bool available) {
  const bool previous = audioAvailable_.exchange(available, std::memory_order_acq_rel);
  if (previous == available) {
    return;
  }
  snapshot_.audioAvailable = available;
  if (!available) {
    fallbackActive_ = false;
    underrunActive_ = false;
    stallSeconds_ = 0.0;
    underrunSignal_.store(false, std::memory_order_relaxed);
    if (!running_.load(std::memory_order_acquire)) {
      refreshPausedSnapshot();
    }
  }
}

void AudioMasterClock::setPlaybackRate(double rate) noexcept {
  if (std::isfinite(rate) && rate > 0.0) {
    config_.playbackRate = rate;
  }
}

void AudioMasterClock::onSamplesRendered(uint64_t frames) noexcept {
  if (frames == 0 || !running_.load(std::memory_order_acquire) ||
      !audioAvailable_.load(std::memory_order_acquire)) {
    return;
  }
  renderedFrames_.fetch_add(frames, std::memory_order_relaxed);
}

void AudioMasterClock::notifyUnderrun(uint64_t missingFrames) noexcept {
  underrunCount_.fetch_add(1, std::memory_order_relaxed);
  underrunFrames_.fetch_add(missingFrames, std::memory_order_relaxed);
  underrunSignal_.store(true, std::memory_order_release);
}

const ClockSnapshot& AudioMasterClock::update() {
  const double now = timer_->nowSeconds();
  double realDt = now - lastTimerSeconds_;
  if (!(realDt > 0.0) || !std::isfinite(realDt)) {
    realDt = 0.0;
  }
  lastTimerSeconds_ = now;
  ++stats_.updates;

  if (!running_.load(std::memory_order_acquire)) {
    ++stats_.pausedUpdates;
    // lastTimerSeconds_ was advanced to `now` above, so a paused wall-clock
    // span never leaks into the next active delta (play() re-anchors too).
    syncUnderrunCounters();
    refreshPausedSnapshot();
    return snapshot_;
  }

  const bool audioReady = audioAvailable();
  activePlatformSeconds_ += realDt;
  platformExpectedSeconds_ = epochBaseSeconds_ + activePlatformSeconds_;

  const uint64_t samples = renderedFrames_.load(std::memory_order_relaxed);
  uint64_t deltaSamples = 0;
  if (samples >= samplesObserved_) {
    deltaSamples = samples - samplesObserved_;
  }
  samplesObserved_ = samples;
  totalSamplesObserved_ += deltaSamples;
  const bool audioAdvanced = deltaSamples > 0;
  audioSeconds_ = epochBaseSeconds_ +
                  static_cast<double>(samples) /
                      static_cast<double>(config_.sampleRate);

  syncUnderrunCounters();
  if (underrunSignal_.exchange(false, std::memory_order_acq_rel)) {
    underrunActive_ = true;
  }
  if (underrunActive_ && audioAdvanced) {
    underrunActive_ = false;
  }

  const double previousPresentation = presentationSeconds_;
  double newPresentation = previousPresentation;
  double residual = 0.0;
  double slew = 0.0;
  ClockMaster master = ClockMaster::PlatformTimer;
  bool stalled = false;

  if (!audioReady) {
    fallbackActive_ = false;
    underrunActive_ = false;
    stallSeconds_ = 0.0;
    master = ClockMaster::PlatformTimer;
    newPresentation = previousPresentation + realDt * config_.playbackRate;
    ++stats_.platformFallbackUpdates;
  } else if (underrunActive_) {
    fallbackActive_ = true;
    master = ClockMaster::PlatformTimer;
    stalled = true;
    stallSeconds_ += realDt;
    newPresentation = previousPresentation + realDt * config_.playbackRate;
    ++stats_.platformFallbackUpdates;
  } else if (audioAdvanced) {
    stallSeconds_ = 0.0;
    fallbackActive_ = false;
    master = ClockMaster::AudioSamples;
    ++stats_.audioDrivenUpdates;
    const double predicted = previousPresentation + realDt;
    if (!hasFirstSample_) {
      hasFirstSample_ = true;
      newPresentation = audioSeconds_;
      residual = 0.0;
      slew = 0.0;
    } else {
      residual = audioSeconds_ - predicted;
      const double threshold = config_.hardResyncThresholdSeconds;
      if (threshold > 0.0 && std::fabs(residual) > threshold) {
        newPresentation = audioSeconds_;
        slew = 0.0;
        ++stats_.hardResyncs;
      } else if (realDt > 0.0) {
        const double maxCorrection = config_.maxSlewRate * realDt;
        const double correction =
            std::min(std::max(residual, -maxCorrection), maxCorrection);
        newPresentation = predicted + correction;
        slew = correction / realDt;
      } else {
        // No platform time elapsed: hold the smoothed estimate until the next
        // timed update applies the residual.
        newPresentation = predicted;
        slew = 0.0;
      }
    }
  } else {
    // No new samples this update.
    if (config_.stallTimeoutSeconds <= 0.0) {
      master = ClockMaster::AudioSamples;
      newPresentation = previousPresentation + realDt;
      ++stats_.audioDrivenUpdates;
    } else if (fallbackActive_) {
      master = ClockMaster::PlatformTimer;
      stalled = true;
      stallSeconds_ += realDt;
      newPresentation = previousPresentation + realDt * config_.playbackRate;
      ++stats_.platformFallbackUpdates;
    } else {
      const double previousStall = stallSeconds_;
      const double timeout = config_.stallTimeoutSeconds;
      stallSeconds_ = previousStall + realDt;
      if (stallSeconds_ + kTimeEpsilon >= timeout) {
        fallbackActive_ = true;
        ++stats_.stallFallbacks;
        master = ClockMaster::PlatformTimer;
        stalled = true;
        double beforeTimeout = timeout - previousStall;
        if (beforeTimeout < 0.0) {
          beforeTimeout = 0.0;
        } else if (beforeTimeout > realDt) {
          beforeTimeout = realDt;
        }
        const double afterTimeout = realDt - beforeTimeout;
        newPresentation = previousPresentation + beforeTimeout +
                          afterTimeout * config_.playbackRate;
        ++stats_.platformFallbackUpdates;
      } else {
        master = ClockMaster::AudioSamples;
        newPresentation = previousPresentation + realDt;
        ++stats_.audioDrivenUpdates;
      }
    }
  }

  if (audioReady) {
    driftSeconds_ = audioSeconds_ - platformExpectedSeconds_;
    if (activePlatformSeconds_ > 1.0e-9) {
      driftPpm_ = driftSeconds_ / activePlatformSeconds_ * 1.0e6;
    } else {
      driftPpm_ = 0.0;
    }
    const double absDrift = std::fabs(driftSeconds_);
    if (absDrift > stats_.maxAbsDriftSeconds) {
      stats_.maxAbsDriftSeconds = absDrift;
    }
  } else {
    driftSeconds_ = 0.0;
    driftPpm_ = 0.0;
  }

  const double absResidual = std::fabs(residual);
  if (absResidual > stats_.maxAbsResidualSeconds) {
    stats_.maxAbsResidualSeconds = absResidual;
  }
  const double absSlew = std::fabs(slew);
  if (absSlew > stats_.maxAbsSlewRate) {
    stats_.maxAbsSlewRate = absSlew;
  }

  presentationSeconds_ = newPresentation;
  residualSeconds_ = residual;
  slewRate_ = slew;
  if (realDt > 0.0) {
    effectiveRate_ = (newPresentation - previousPresentation) / realDt;
  } else {
    effectiveRate_ = (master == ClockMaster::AudioSamples) ? 1.0 : config_.playbackRate;
  }
  if (master == ClockMaster::PlatformTimer) {
    effectiveRate_ = config_.playbackRate;
  }

  snapshot_.master = master;
  snapshot_.running = true;
  snapshot_.audioAvailable = audioReady;
  snapshot_.audioStalled = stalled;
  snapshot_.underrunActive = underrunActive_;
  snapshot_.presentationSeconds = presentationSeconds_;
  snapshot_.audioSeconds = audioSeconds_;
  snapshot_.platformExpectedSeconds = platformExpectedSeconds_;
  snapshot_.driftSeconds = driftSeconds_;
  snapshot_.driftPpm = driftPpm_;
  snapshot_.residualSeconds = residualSeconds_;
  snapshot_.slewRate = slewRate_;
  snapshot_.effectiveRate = effectiveRate_;
  snapshot_.realDeltaSeconds = realDt;
  snapshot_.presentationDeltaSeconds = newPresentation - previousPresentation;
  snapshot_.stallSeconds = stallSeconds_;
  snapshot_.activePlatformSeconds = activePlatformSeconds_;
  snapshot_.sampleRate = config_.sampleRate;
  snapshot_.renderedFrames = samples;
  snapshot_.totalRenderedFrames = totalSamplesObserved_;
  snapshot_.underruns = stats_.underruns;
  snapshot_.underrunFrames = stats_.underrunFrames;
  return snapshot_;
}

}  // namespace dg::avsync
