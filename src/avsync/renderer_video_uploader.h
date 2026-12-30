// d04 renderer integration for the d11 video frame uploader contract (r09).
//
// RendererVideoUploader implements dg::video::VideoFrameUploader on top of
// dg::render::Renderer (task d04):
//   - first upload or frame size change: creates a new TextureDesc{RGBA8}
//     texture via Renderer::createTexture(), uploads into it, then destroys
//     the previous texture (a failed create/update keeps the previous valid
//     frame instead of leaving a blank texture);
//   - subsequent uploads with the same dimensions: Renderer::updateTexture();
//   - strided frames (stride > width * 4) are repacked into an internal
//     staging buffer before the texture update;
//   - onVideoClosed() and the destructor release the owned texture so no
//     video texture leaks when a clip ends or is reopened.
//
// Lifetime: the Renderer must outlive the uploader (and therefore the player
// using it). RendererVideoUploader does not own the renderer and is not
// thread-safe; call it from the presentation/render thread only.
//
// Typical wiring (see runtime_integration.h for a complete r01 helper):
//   dg::render::Renderer renderer;
//   renderer.initialize({BackendKind::Software, 1280, 720});
//   dg::avsync::RendererVideoUploader videoUploader(&renderer);
//   scheduler.openVideo(source, uri, options, &videoUploader, &error);
//   // draw with videoUploader.textureId() after scheduler.tick()
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

#include "render/renderer.h"
#include "video_uploader.h"

namespace dg::avsync {

class RendererVideoUploader final : public dg::video::VideoFrameUploader {
 public:
  explicit RendererVideoUploader(dg::render::Renderer* renderer) noexcept;
  ~RendererVideoUploader() override;

  RendererVideoUploader(const RendererVideoUploader&) = delete;
  RendererVideoUploader& operator=(const RendererVideoUploader&) = delete;

  // Validates the RGBA8 view, creates/updates the renderer texture and
  // returns false with *error set on validation or renderer failure.
  bool upload(const dg::video::VideoFrameView& frame,
              std::string* error) override;

  // Releases the owned video texture (called by VideoPlayer::close()).
  void onVideoClosed() override;

  // Explicitly destroys the current texture (no-op when none is owned).
  void releaseTexture() noexcept;

  dg::render::Renderer* renderer() const noexcept { return renderer_; }
  dg::render::TextureId textureId() const noexcept { return textureId_; }
  bool hasTexture() const noexcept {
    return textureId_ != dg::render::kInvalidTexture;
  }
  uint32_t textureWidth() const noexcept { return width_; }
  uint32_t textureHeight() const noexcept { return height_; }
  uint64_t uploads() const noexcept { return uploads_; }
  // Number of accepted uploads whose source format was Yuv420p or Nv12 (all
  // converted to RGBA8 before Renderer::updateTexture).
  uint64_t yuvUploads() const noexcept { return yuvUploads_; }
  uint64_t textureCreates() const noexcept { return creates_; }
  uint64_t textureUpdates() const noexcept { return updates_; }
  uint64_t textureReleases() const noexcept { return releases_; }

 private:
  dg::render::Renderer* renderer_ = nullptr;
  dg::render::TextureId textureId_ = dg::render::kInvalidTexture;
  uint32_t width_ = 0;
  uint32_t height_ = 0;
  std::vector<uint8_t> staging_;
  uint64_t uploads_ = 0;
  uint64_t yuvUploads_ = 0;
  uint64_t creates_ = 0;
  uint64_t updates_ = 0;
  uint64_t releases_ = 0;
};

}  // namespace dg::avsync
