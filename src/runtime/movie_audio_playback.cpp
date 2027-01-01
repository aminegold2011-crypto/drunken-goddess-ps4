// Production movie audio playback chain implementation (task fix05, agent-43).
#include "runtime/movie_audio_playback.h"

#include <cstring>

namespace dg::runtime {
namespace {

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

}  // namespace

MovieAudioPlayback::MovieAudioPlayback() {
  // Feeder configuration is fixed for the PS4 AudioOut path: 48 kHz stereo,
  // 256-frame grains, no feeder-side priming trim (Mp4MovieAudioPcmSource
  // applies outputDelay + edit-list media_time itself). configure() only
  // fails for invalid values, which cannot happen with these constants.
  dg::video::MovieAudioGrainConfig config;
  config.sampleRate = dg::video::kMovieAudioSampleRate;
  config.grainFrames = kGrainFrames;
  config.primingTrimFrames = 0;
  std::string error;
  (void)feeder_.configure(config, &error);
}

MovieAudioPlayback::~MovieAudioPlayback() { stop(); }

bool MovieAudioPlayback::prepare(const std::string& mp4Path,
                                 std::string* error) {
  stop();
  feeder_.resetStats();
  path_ = mp4Path;
  lastError_.clear();

  std::string openError;
  if (!source_.open(mp4Path, &openError)) {
    lastError_ = openError.empty() ? std::string("movie audio open failed")
                                   : openError;
    setError(error, lastError_);
    return false;
  }
  std::string attachError;
  if (!feeder_.setSource(&source_, &attachError)) {
    lastError_ = attachError.empty()
                     ? std::string("movie audio feeder attach failed")
                     : attachError;
    source_.close();
    setError(error, lastError_);
    return false;
  }
  durationSeconds_ = static_cast<double>(source_.info().presentedFrames) /
                     static_cast<double>(dg::video::kMovieAudioSampleRate);
  presentedFrames_.store(source_.info().presentedFrames,
                         std::memory_order_release);
  attached_.store(true, std::memory_order_release);
  return true;
}

void MovieAudioPlayback::stop() noexcept {
  attached_.store(false, std::memory_order_release);
  (void)feeder_.setSource(nullptr);
  source_.close();
  presentedFrames_.store(0, std::memory_order_release);
  durationSeconds_ = 0.0;
}

bool MovieAudioPlayback::start(double mediaSeconds, std::string* error) {
  if (!attached_.load(std::memory_order_acquire)) {
    lastError_ = "movie audio is not prepared";
    setError(error, lastError_);
    return false;
  }
  std::string restartError;
  if (!feeder_.restart(mediaSeconds, /*applyPrimingTrim=*/false,
                       &restartError)) {
    lastError_ =
        restartError.empty()
            ? std::string("movie audio restart failed")
            : restartError;
    setError(error, lastError_);
    return false;
  }
  return true;
}

bool MovieAudioPlayback::seek(double mediaSeconds, std::string* error) {
  if (!attached_.load(std::memory_order_acquire)) {
    lastError_ = "movie audio is not prepared";
    setError(error, lastError_);
    return false;
  }
  std::string seekError;
  if (!feeder_.seek(mediaSeconds, &seekError)) {
    lastError_ = seekError.empty() ? std::string("movie audio seek failed")
                                   : seekError;
    setError(error, lastError_);
    return false;
  }
  return true;
}

bool MovieAudioPlayback::seekAndResetClock(double mediaSeconds,
                                           dg::video::Ps4AudioOutClock* clock,
                                           std::string* error) {
  if (!attached_.load(std::memory_order_acquire)) {
    lastError_ = "movie audio is not prepared";
    setError(error, lastError_);
    return false;
  }
  std::string seekError;
  if (!feeder_.seekAndResetClock(mediaSeconds, clock, &seekError)) {
    lastError_ = seekError.empty() ? std::string("movie audio seek failed")
                                   : seekError;
    setError(error, lastError_);
    return false;
  }
  return true;
}

bool MovieAudioPlayback::startAndClearClockDebt(
    double mediaSeconds, dg::video::Ps4AudioOutClock* clock,
    std::string* error) {
  if (!attached_.load(std::memory_order_acquire)) {
    lastError_ = "movie audio is not prepared";
    setError(error, lastError_);
    return false;
  }
  std::string restartError;
  if (!feeder_.restartAndClearClockDebt(mediaSeconds,
                                        /*applyPrimingTrim=*/false, clock,
                                        &restartError)) {
    lastError_ =
        restartError.empty()
            ? std::string("movie audio restart failed")
            : restartError;
    setError(error, lastError_);
    return false;
  }
  return true;
}

void MovieAudioPlayback::clearRepayment() noexcept {
  feeder_.clearRepayment();
}

void MovieAudioPlayback::renderFloat(float* dstStereo, size_t frames) noexcept {
  if (dstStereo == nullptr || frames == 0) {
    return;
  }
  dg::video::Ps4AudioOutClock* clock =
      clock_.load(std::memory_order_acquire);
  // No attached source, or a clock is owned by a service whose audio device is
  // unavailable (not anchored): emit silence and consume no PCM.
  if (!attached_.load(std::memory_order_acquire) ||
      (clock != nullptr && !clock->available())) {
    std::memset(dstStereo, 0,
                frames * dg::video::kMovieAudioChannels * sizeof(float));
    return;
  }
  feeder_.renderFloat(dstStereo, frames, clock);
}

void mixMovieAudio(MovieAudioPlayback* movie, float* dstStereo,
                   size_t frames) noexcept {
  if (movie == nullptr || dstStereo == nullptr || frames == 0 ||
      !movie->isPrepared()) {
    return;
  }
  constexpr size_t kSamplesPerFrame = dg::video::kMovieAudioChannels;
  constexpr size_t kChunkFrames = MovieAudioPlayback::kGrainFrames;
  float movieChunk[kChunkFrames * kSamplesPerFrame];
  size_t done = 0;
  while (done < frames) {
    const size_t chunk =
        (frames - done) < kChunkFrames ? (frames - done) : kChunkFrames;
    movie->renderFloat(movieChunk, chunk);
    const size_t samples = chunk * kSamplesPerFrame;
    float* out = dstStereo + done * kSamplesPerFrame;
    for (size_t i = 0; i < samples; ++i) {
      float mixed = out[i] + movieChunk[i];
      if (mixed > 1.0f) {
        mixed = 1.0f;
      } else if (mixed < -1.0f) {
        mixed = -1.0f;
      }
      out[i] = mixed;
    }
    done += chunk;
  }
}

}  // namespace dg::runtime
