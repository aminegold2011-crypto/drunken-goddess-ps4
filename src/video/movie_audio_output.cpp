#include "movie_audio_output.h"

#include <algorithm>
#include <cmath>
#include <cstring>

namespace dg::video {
namespace {

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

inline void zeroStereo(int16_t* dst, uint32_t frames) noexcept {
  if (dst != nullptr && frames > 0) {
    std::memset(dst, 0, static_cast<size_t>(frames) * kMovieAudioChannels *
                            sizeof(int16_t));
  }
}

// Same scale as dg::audio::pcm16ToFloat (v / 32767 clamped to [-1, 1]).
inline float pcm16ToFloat(int16_t value) noexcept {
  float scaled = static_cast<float>(value) / 32767.0f;
  if (scaled > 1.0f) {
    scaled = 1.0f;
  } else if (scaled < -1.0f) {
    scaled = -1.0f;
  }
  return scaled;
}

}  // namespace

MovieAudioGrainFeeder::MovieAudioGrainFeeder(
    const MovieAudioGrainConfig& config) {
  std::string ignored;
  configure(config, &ignored);
}

MovieAudioGrainFeeder::~MovieAudioGrainFeeder() = default;

void MovieAudioGrainFeeder::lock() const noexcept {
  while (lock_.exchange(true, std::memory_order_acquire)) {
    for (int i = 0; i < 64; ++i) {
      std::atomic_signal_fence(std::memory_order_seq_cst);
    }
  }
}

void MovieAudioGrainFeeder::unlock() const noexcept {
  lock_.store(false, std::memory_order_release);
}

bool MovieAudioGrainFeeder::configure(const MovieAudioGrainConfig& config,
                                      std::string* error) {
  if (config.sampleRate != kMovieAudioSampleRate) {
    setError(error,
             "movie audio feeder requires 48000 Hz (PS4 AudioOut rate), got " +
                 std::to_string(config.sampleRate));
    return false;
  }
  if (config.grainFrames == 0 ||
      config.grainFrames > kMovieAudioMaxGrainFrames) {
    setError(error, "movie audio feeder grainFrames must be 1..2048");
    return false;
  }
  if (config.primingTrimFrames > config.sampleRate * 2u) {
    setError(error,
             "movie audio feeder primingTrimFrames must be <= 2 seconds");
    return false;
  }
  lock();
  config_ = config;
  unlock();
  return true;
}

MovieAudioGrainConfig MovieAudioGrainFeeder::config() const noexcept {
  lock();
  MovieAudioGrainConfig copy = config_;
  unlock();
  return copy;
}

bool MovieAudioGrainFeeder::setSource(MovieAudioPcmSource* source,
                                      std::string* error) {
  (void)error;
  lock();
  source_ = source;
  pendingRepay_ = 0;
  trimRemaining_ = 0;
  unlock();
  return true;
}

bool MovieAudioGrainFeeder::hasSource() const noexcept {
  lock();
  const bool has = source_ != nullptr;
  unlock();
  return has;
}

bool MovieAudioGrainFeeder::restart(double mediaSeconds,
                                    bool applyPrimingTrim,
                                    std::string* error) {
  if (!std::isfinite(mediaSeconds) || mediaSeconds < 0.0) {
    setError(error, "movie audio restart requires a finite non-negative time");
    return false;
  }
  lock();
  if (source_ == nullptr) {
    unlock();
    setError(error, "movie audio restart requires an attached PCM source");
    return false;
  }
  std::string seekError;
  const bool ok = source_->seekTo(mediaSeconds, &seekError);
  if (!ok) {
    unlock();
    setError(error, seekError.empty() ? std::string("PCM source seek failed")
                                      : seekError);
    return false;
  }
  pendingRepay_ = 0;
  trimRemaining_ = applyPrimingTrim ? config_.primingTrimFrames : 0u;
  ++stats_.restarts;
  unlock();
  return true;
}

bool MovieAudioGrainFeeder::seek(double mediaSeconds, std::string* error) {
  const bool ok = restart(mediaSeconds, false, error);
  if (ok) {
    lock();
    ++stats_.seeks;
    unlock();
  }
  return ok;
}

bool MovieAudioGrainFeeder::seekAndResetClock(double mediaSeconds,
                                              Ps4AudioOutClock* clock,
                                              std::string* error) {
  if (!std::isfinite(mediaSeconds) || mediaSeconds < 0.0) {
    setError(error, "movie audio seek requires a finite non-negative time");
    return false;
  }
  lock();
  if (source_ == nullptr) {
    unlock();
    setError(error, "movie audio seek requires an attached PCM source");
    return false;
  }
  std::string seekError;
  if (!source_->seekTo(mediaSeconds, &seekError)) {
    unlock();
    setError(error, seekError.empty() ? std::string("PCM source seek failed")
                                      : seekError);
    return false;
  }
  pendingRepay_ = 0;
  trimRemaining_ = 0;
  ++stats_.restarts;
  ++stats_.seeks;
  // Reset the device clock epoch while still holding the feeder lock. The
  // audio thread blocks on this lock for the whole grain, so no grain can
  // submit new-position PCM into the old epoch (or old-epoch repayment debt
  // into the new epoch). Lock order feeder -> clock matches the audio
  // thread's renderGrainLocked() -> submitGrain() order (no deadlock).
  if (clock != nullptr) {
    clock->onSeek(mediaSeconds);
  }
  unlock();
  return true;
}

bool MovieAudioGrainFeeder::restartAndClearClockDebt(double mediaSeconds,
                                                     bool applyPrimingTrim,
                                                     Ps4AudioOutClock* clock,
                                                     std::string* error) {
  if (!std::isfinite(mediaSeconds) || mediaSeconds < 0.0) {
    setError(error, "movie audio restart requires a finite non-negative time");
    return false;
  }
  lock();
  if (source_ == nullptr) {
    unlock();
    setError(error, "movie audio restart requires an attached PCM source");
    return false;
  }
  std::string seekError;
  if (!source_->seekTo(mediaSeconds, &seekError)) {
    unlock();
    setError(error, seekError.empty() ? std::string("PCM source seek failed")
                                      : seekError);
    return false;
  }
  pendingRepay_ = 0;
  trimRemaining_ = applyPrimingTrim ? config_.primingTrimFrames : 0u;
  ++stats_.restarts;
  // Clear previous-lap underrun debt while the audio thread is excluded, so
  // no new-lap grain can be submitted against the stale debt (clock would
  // return repay > 0) and leave a pending repayment drop behind. Lock order
  // feeder -> clock matches renderGrainLocked() -> submitGrain().
  if (clock != nullptr) {
    clock->clearDebt();
  }
  unlock();
  return true;
}

void MovieAudioGrainFeeder::clearRepayment() noexcept {
  lock();
  pendingRepay_ = 0;
  unlock();
}

uint32_t MovieAudioGrainFeeder::renderGrainLocked(int16_t* dstStereo,
                                                  uint32_t frames,
                                                  Ps4AudioOutClock* clock) noexcept {
  const bool clockGates = clock != nullptr && clock->available();
  if (clockGates && !clock->playing()) {
    zeroStereo(dstStereo, frames);
    ++stats_.pausedGrains;
    stats_.framesRendered += frames;
    stats_.silenceFrames += frames;
    // The clock counts the paused grain and keeps the device timeline frozen.
    (void)clock->submitGrain(frames, 0);
    return 0;
  }

  // 1. Repay underrun debt: drop decoded frames requested by the clock before
  //    filling this grain (16 frames of 256 while debt remains).
  uint32_t toDrop = pendingRepay_;
  pendingRepay_ = 0;
  while (toDrop > 0 && source_ != nullptr) {
    const size_t want =
        std::min<size_t>(toDrop, sizeof(dropScratch_) / sizeof(int16_t) /
                                     kMovieAudioChannels);
    size_t got = source_->readPcm(dropScratch_, want);
    if (got == 0) {
      break;
    }
    if (got > want) {
      got = want;
    }
    toDrop -= static_cast<uint32_t>(got);
    stats_.repayFramesDropped += got;
    if (source_->atEnd() && got < want) {
      break;
    }
  }

  // 2. Encoder priming trim at stream start / replay (e.g. prepared pack 1024).
  while (trimRemaining_ > 0 && source_ != nullptr) {
    const size_t want =
        std::min<size_t>(trimRemaining_, sizeof(dropScratch_) / sizeof(int16_t) /
                                             kMovieAudioChannels);
    size_t got = source_->readPcm(dropScratch_, want);
    if (got == 0) {
      break;
    }
    if (got > want) {
      got = want;
    }
    trimRemaining_ -= static_cast<uint32_t>(got);
    stats_.primingFramesTrimmed += got;
  }

  // 3. Fill the grain from decoded PCM; pad with silence on starvation/tail.
  size_t have = 0;
  if (source_ != nullptr) {
    while (have < frames) {
      const size_t want = frames - have;
      size_t got = source_->readPcm(
          dstStereo + have * kMovieAudioChannels, want);
      if (got == 0) {
        break;
      }
      if (got > want) {
        got = want;  // defensive: a broken source cannot overrun the grain
      }
      have += got;
    }
  }
  const uint32_t content = static_cast<uint32_t>(have);
  if (have < frames) {
    zeroStereo(dstStereo + have * kMovieAudioChannels,
               frames - static_cast<uint32_t>(have));
  }

  // 4. Bookkeeping.
  ++stats_.grainsRendered;
  stats_.framesRendered += frames;
  stats_.contentFrames += content;
  stats_.silenceFrames += frames - content;
  if (content == frames) {
    ++stats_.fullGrains;
  } else if (content > 0) {
    ++stats_.partialGrains;
  } else {
    ++stats_.starvedGrains;
  }
  if (source_ != nullptr && source_->atEnd()) {
    ++stats_.eofGrains;
  }

  // 5. Report the grain to the device clock; remember the repayment drop for
  //    the next grain.
  if (clockGates) {
    pendingRepay_ = clock->submitGrain(frames, content);
  }
  return content;
}

uint32_t MovieAudioGrainFeeder::renderGrain(int16_t* dstStereo, uint32_t frames,
                                            Ps4AudioOutClock* clock) noexcept {
  if (dstStereo == nullptr || frames == 0 ||
      frames > kMovieAudioMaxGrainFrames) {
    return 0;
  }
  lock();
  const uint32_t content = renderGrainLocked(dstStereo, frames, clock);
  unlock();
  return content;
}

void MovieAudioGrainFeeder::renderFloat(float* dstStereo, size_t frames,
                                        Ps4AudioOutClock* clock) noexcept {
  if (dstStereo == nullptr || frames == 0) {
    return;
  }
  lock();
  const uint32_t grain = config_.grainFrames;
  size_t done = 0;
  while (done < frames) {
    size_t chunk = frames - done;
    if (chunk > grain) {
      chunk = grain;
    }
    renderGrainLocked(grainScratch_, static_cast<uint32_t>(chunk), clock);
    const size_t samples = chunk * kMovieAudioChannels;
    for (size_t i = 0; i < samples; ++i) {
      dstStereo[done * kMovieAudioChannels + i] =
          pcm16ToFloat(grainScratch_[i]);
    }
    done += chunk;
  }
  unlock();
}

MovieAudioGrainFeederStats MovieAudioGrainFeeder::stats() const noexcept {
  lock();
  MovieAudioGrainFeederStats copy = stats_;
  copy.pendingRepayFrames = pendingRepay_;
  unlock();
  return copy;
}

void MovieAudioGrainFeeder::resetStats() noexcept {
  lock();
  stats_ = MovieAudioGrainFeederStats{};
  unlock();
}

bool MovieAudioGrainFeeder::atEnd() const noexcept {
  lock();
  const bool ended = source_ != nullptr && source_->atEnd();
  unlock();
  return ended;
}

void MovieAudioRuntimeCallback::trampoline(void* user, float* interleavedStereo,
                                           size_t frames) noexcept {
  auto* callback = static_cast<MovieAudioRuntimeCallback*>(user);
  if (callback == nullptr || callback->feeder == nullptr) {
    if (interleavedStereo != nullptr) {
      for (size_t i = 0; i < frames * kMovieAudioChannels; ++i) {
        interleavedStereo[i] = 0.0f;
      }
    }
    return;
  }
  callback->feeder->renderFloat(interleavedStereo, frames, callback->clock);
}

}  // namespace dg::video
