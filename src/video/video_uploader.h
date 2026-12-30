// RGBA frame upload sink. Renderer backends (host software surface, PS4 GCM /
// Vulkan texture upload) implement VideoFrameUploader; MemoryFrameUploader is
// the headless/reference implementation used by tests.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "video_types.h"

namespace dg::video {

class VideoFrameUploader {
 public:
  virtual ~VideoFrameUploader() = default;

  // Uploads one frame. Implementations must validate dimensions/format/size
  // and return false with *error set on failure. Called only from the player
  // thread. The view's storage is owned by the caller and valid only for the
  // duration of this call.
  virtual bool upload(const VideoFrameView& frame, std::string* error) = 0;

  // Called once when the player closes the current video. Rendering backends
  // may release GPU resources bound to the video here.
  virtual void onVideoClosed() {}
};

// Headless uploader: copies the uploaded frame into a tightly packed RGBA8
// buffer, tracks upload count / last frame index and a FNV-1a 64-bit hash.
class MemoryFrameUploader final : public VideoFrameUploader {
 public:
  bool upload(const VideoFrameView& frame, std::string* error) override;
  void onVideoClosed() override;

  void reset();

  bool hasFrame() const noexcept { return hasFrame_; }
  const std::vector<uint8_t>& rgba() const noexcept { return pixels_; }
  uint64_t uploadCount() const noexcept { return uploadCount_; }
  uint32_t lastFrameIndex() const noexcept { return lastFrameIndex_; }
  uint64_t lastHash() const noexcept { return lastHash_; }
  uint32_t width() const noexcept { return width_; }
  uint32_t height() const noexcept { return height_; }
  uint32_t stride() const noexcept { return stride_; }
  double lastMediaTimeSeconds() const noexcept { return lastMediaTimeSeconds_; }

  static uint64_t fnv1a64(const uint8_t* data, size_t size) noexcept;

 private:
  bool hasFrame_ = false;
  std::vector<uint8_t> pixels_;
  uint64_t uploadCount_ = 0;
  uint32_t lastFrameIndex_ = 0;
  uint64_t lastHash_ = 0;
  uint32_t width_ = 0;
  uint32_t height_ = 0;
  uint32_t stride_ = 0;
  double lastMediaTimeSeconds_ = 0.0;
};

}  // namespace dg::video
