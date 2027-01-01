#include "dg/audio/audio_stream.hpp"

#include <algorithm>
#include <stdexcept>
#include <utility>

namespace dg::audio {

MemoryAudioStream::MemoryAudioStream(std::shared_ptr<const AudioClip> clip, size_t maxFramesPerRead)
    : clip_(std::move(clip)), maxFramesPerRead_(maxFramesPerRead) {
  if (!clip_ || clip_->frameCount() == 0) {
    throw std::invalid_argument("MemoryAudioStream requires a non-empty AudioClip");
  }
}

uint32_t MemoryAudioStream::sampleRate() const noexcept {
  return clip_->sampleRate();
}

uint16_t MemoryAudioStream::channels() const noexcept {
  return clip_->channels();
}

size_t MemoryAudioStream::readFrames(float* dst, size_t frameCount) noexcept {
  if (dst == nullptr || frameCount == 0) {
    return 0;
  }
  const size_t total = clip_->frameCount();
  if (position_ >= total) {
    return 0;
  }
  size_t count = std::min(frameCount, total - position_);
  if (maxFramesPerRead_ > 0) {
    count = std::min(count, maxFramesPerRead_);
  }
  const size_t channels = static_cast<size_t>(clip_->channels());
  const float* source = clip_->data() + position_ * channels;
  std::copy_n(source, count * channels, dst);
  position_ += count;
  return count;
}

bool MemoryAudioStream::rewind() noexcept {
  position_ = 0;
  ++rewindCount_;
  return true;
}

} // namespace dg::audio
