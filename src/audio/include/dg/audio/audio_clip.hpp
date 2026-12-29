#pragma once

#include "dg/audio/audio_types.hpp"

#include <cstddef>
#include <cstdint>
#include <vector>

namespace dg::audio {

// Immutable in-memory interleaved float PCM clip used by one-shot (and looping) voices.
// Construction validates the layout and throws std::invalid_argument on bad input:
//   - sampleRate must be > 0
//   - channels must be 1 (mono) or 2 (stereo)
//   - at least one frame and samples.size() % channels == 0
// Sample values are stored verbatim; the mixer clips only at its final output stage.
class AudioClip {
public:
  AudioClip() = default;
  AudioClip(std::vector<float> interleavedSamples, uint32_t sampleRate, uint16_t channels);

  uint32_t sampleRate() const noexcept { return sampleRate_; }
  uint16_t channels() const noexcept { return channels_; }
  size_t frameCount() const noexcept {
    return channels_ == 0 ? 0 : samples_.size() / static_cast<size_t>(channels_);
  }
  size_t sampleCount() const noexcept { return samples_.size(); }
  bool empty() const noexcept { return samples_.empty(); }
  const float* data() const noexcept { return samples_.data(); }

  // Precondition: frame < frameCount() and channel < channels().
  float sample(size_t frame, uint16_t channel) const noexcept {
    return samples_[frame * static_cast<size_t>(channels_) + channel];
  }

private:
  std::vector<float> samples_;
  uint32_t sampleRate_ = kMixSampleRate;
  uint16_t channels_ = kMixChannels;
};

} // namespace dg::audio
