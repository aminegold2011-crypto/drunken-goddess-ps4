#include "dg/audio/audio_clip.hpp"

#include <stdexcept>
#include <utility>

namespace dg::audio {

AudioClip::AudioClip(std::vector<float> interleavedSamples, uint32_t sampleRate, uint16_t channels)
    : samples_(std::move(interleavedSamples)), sampleRate_(sampleRate), channels_(channels) {
  if (sampleRate_ == 0) {
    throw std::invalid_argument("AudioClip sample rate must be > 0");
  }
  if (channels_ != 1 && channels_ != 2) {
    throw std::invalid_argument("AudioClip supports mono or stereo (1 or 2 channels)");
  }
  if (samples_.empty()) {
    throw std::invalid_argument("AudioClip requires at least one frame");
  }
  if (samples_.size() % static_cast<size_t>(channels_) != 0) {
    throw std::invalid_argument("AudioClip sample count must be a multiple of channels");
  }
}

} // namespace dg::audio
