#pragma once

#include "dg/audio/audio_clip.hpp"
#include "dg/audio/audio_types.hpp"

#include <cstddef>
#include <cstdint>
#include <memory>

namespace dg::audio {

// Pull-based decoded audio source for streaming voices.
// Contract:
//   - sampleRate() > 0 and channels() is 1 or 2; values are fixed for the stream lifetime.
//   - readFrames(dst, frameCount) writes up to frameCount interleaved source frames
//     (float, channels() channels) and returns the number of frames written.
//   - A return of 0 means end-of-stream. Partial reads (< frameCount) are allowed.
//   - rewind() returns true if playback can restart at frame 0. The default is
//     non-seekable (false); looping streaming voices stop at EOF when rewind() fails.
// Implementations need not be thread-safe; each stream is owned by the mixer thread.
class AudioStream {
public:
  virtual ~AudioStream() = default;
  virtual uint32_t sampleRate() const noexcept = 0;
  virtual uint16_t channels() const noexcept = 0;
  virtual size_t readFrames(float* dst, size_t frameCount) noexcept = 0;
  virtual bool rewind() noexcept { return false; }
};

// Seekable in-memory stream over an AudioClip, with optional per-read frame cap used to
// exercise partial-chunk streaming paths in tests (0 = unlimited).
class MemoryAudioStream final : public AudioStream {
public:
  explicit MemoryAudioStream(std::shared_ptr<const AudioClip> clip, size_t maxFramesPerRead = 0);

  uint32_t sampleRate() const noexcept override;
  uint16_t channels() const noexcept override;
  size_t readFrames(float* dst, size_t frameCount) noexcept override;
  bool rewind() noexcept override;

  size_t positionFrames() const noexcept { return position_; }
  size_t rewindCount() const noexcept { return rewindCount_; }

private:
  std::shared_ptr<const AudioClip> clip_;
  size_t maxFramesPerRead_ = 0;
  size_t position_ = 0;
  size_t rewindCount_ = 0;
};

} // namespace dg::audio
