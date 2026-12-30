#include "video_uploader.h"

#include <cstring>

namespace dg::video {
namespace {
void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}
}  // namespace

bool MemoryFrameUploader::upload(const VideoFrameView& frame,
                                 std::string* error) {
  if (frame.data == nullptr) {
    setError(error, "frame data is null");
    return false;
  }
  if (frame.width == 0 || frame.height == 0) {
    setError(error, "frame dimensions must be positive");
    return false;
  }
  if (frame.format != PixelFormat::Rgba8) {
    setError(error, "unsupported frame pixel format");
    return false;
  }
  const uint64_t minStride = static_cast<uint64_t>(frame.width) * 4u;
  if (minStride > UINT32_MAX || frame.stride < minStride) {
    setError(error, "frame stride is smaller than width * 4");
    return false;
  }
  const uint64_t requiredBytes =
      static_cast<uint64_t>(frame.stride) * frame.height;
  if (frame.sizeBytes < requiredBytes) {
    setError(error, "frame size is smaller than stride * height");
    return false;
  }
  if (hasFrame_ &&
      (frame.width != width_ || frame.height != height_)) {
    setError(error, "frame dimensions changed without onVideoClosed()");
    return false;
  }

  const uint32_t rowBytes = frame.width * 4u;
  pixels_.resize(static_cast<size_t>(rowBytes) * frame.height);
  for (uint32_t y = 0; y < frame.height; ++y) {
    std::memcpy(pixels_.data() + static_cast<size_t>(y) * rowBytes,
                frame.data + static_cast<size_t>(y) * frame.stride, rowBytes);
  }
  width_ = frame.width;
  height_ = frame.height;
  stride_ = rowBytes;
  hasFrame_ = true;
  ++uploadCount_;
  lastFrameIndex_ = frame.frameIndex;
  lastMediaTimeSeconds_ = frame.mediaTimeSeconds;
  lastHash_ = fnv1a64(pixels_.data(), pixels_.size());
  return true;
}

void MemoryFrameUploader::onVideoClosed() {
  hasFrame_ = false;
  pixels_.clear();
  width_ = 0;
  height_ = 0;
  stride_ = 0;
  lastFrameIndex_ = 0;
  lastMediaTimeSeconds_ = 0.0;
}

void MemoryFrameUploader::reset() {
  onVideoClosed();
  uploadCount_ = 0;
  lastHash_ = 0;
}

uint64_t MemoryFrameUploader::fnv1a64(const uint8_t* data,
                                      size_t size) noexcept {
  uint64_t hash = 14695981039346656037ULL;
  for (size_t i = 0; i < size; ++i) {
    hash ^= static_cast<uint64_t>(data[i]);
    hash *= 1099511628211ULL;
  }
  return hash;
}

}  // namespace dg::video
