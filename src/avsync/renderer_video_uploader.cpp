#include "avsync/renderer_video_uploader.h"

#include <cstring>
#include <limits>

#include "video/video_convert.h"

namespace dg::avsync {
namespace {

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

}  // namespace

RendererVideoUploader::RendererVideoUploader(
    dg::render::Renderer* renderer) noexcept
    : renderer_(renderer) {}

RendererVideoUploader::~RendererVideoUploader() { releaseTexture(); }

void RendererVideoUploader::releaseTexture() noexcept {
  if (textureId_ != dg::render::kInvalidTexture && renderer_ != nullptr) {
    if (renderer_->isInitialized()) {
      std::string ignored;
      (void)renderer_->destroyTexture(textureId_, &ignored);
      ++releases_;
    }
  }
  textureId_ = dg::render::kInvalidTexture;
  width_ = 0;
  height_ = 0;
  staging_.clear();
}

void RendererVideoUploader::onVideoClosed() { releaseTexture(); }

bool RendererVideoUploader::upload(const dg::video::VideoFrameView& frame,
                                   std::string* error) {
  if (renderer_ == nullptr) {
    setError(error, "video texture upload failed: renderer is null");
    return false;
  }
  std::string validationError;
  if (!dg::video::validateVideoFrameView(frame, &validationError)) {
    setError(error, "video texture upload failed: " + validationError);
    return false;
  }

  const uint32_t rowBytes = frame.width * 4u;
  const uint64_t packedBytes64 =
      static_cast<uint64_t>(rowBytes) * static_cast<uint64_t>(frame.height);
  if (packedBytes64 > std::numeric_limits<size_t>::max()) {
    setError(error, "video texture upload failed: frame byte size overflow");
    return false;
  }
  const size_t packedSize = static_cast<size_t>(packedBytes64);

  // RGBA8 frames keep their fast check/copy path; YUV420p/NV12 frames are
  // converted to tightly packed RGBA8 through the shared dg_video converter.
  const void* pixels = frame.data;
  const bool planar = dg::video::isPlanarPixelFormat(frame.format);
  if (planar) {
    std::string convertError;
    if (!dg::video::videoFrameToRgba8(frame, &staging_, &convertError)) {
      setError(error, "video texture upload failed: " +
                          (convertError.empty() ? std::string("YUV conversion failed")
                                                : convertError));
      return false;
    }
    if (staging_.size() != packedSize) {
      setError(error, "video texture upload failed: converted RGBA8 size mismatch");
      return false;
    }
    pixels = staging_.data();
    ++yuvUploads_;
  } else if (frame.stride != rowBytes) {
    staging_.resize(packedSize);
    for (uint32_t y = 0; y < frame.height; ++y) {
      std::memcpy(staging_.data() + static_cast<size_t>(y) * rowBytes,
                  frame.data + static_cast<size_t>(y) * frame.stride,
                  rowBytes);
    }
    pixels = staging_.data();
  }

  // (Re)create the texture on first use or when the frame size changes. A
  // replacement candidate is created and fully updated before the old texture
  // is destroyed, so a failed resize/create/update never loses the previous
  // valid frame.
  const bool needsNewTexture = textureId_ == dg::render::kInvalidTexture ||
                               width_ != frame.width ||
                               height_ != frame.height;
  dg::render::TextureId targetId = textureId_;
  bool createdCandidate = false;
  if (needsNewTexture) {
    dg::render::TextureDesc desc;
    desc.width = frame.width;
    desc.height = frame.height;
    desc.format = dg::render::TextureFormat::RGBA8;
    desc.pixels = nullptr;
    desc.pixels_size = 0;
    std::string createError;
    const dg::render::TextureId id =
        renderer_->createTexture(desc, &createError);
    if (id == dg::render::kInvalidTexture) {
      setError(error, "video texture create failed: " +
                          (createError.empty() ? std::string("unknown error")
                                               : createError));
      return false;
    }
    targetId = id;
    createdCandidate = true;
    ++creates_;
  }

  std::string updateError;
  if (!renderer_->updateTexture(targetId, pixels, packedSize,
                                &updateError)) {
    setError(error, "video texture update failed: " +
                        (updateError.empty() ? std::string("unknown error")
                                             : updateError));
    if (createdCandidate) {
      // Destroy the uncommitted candidate; the previous texture (if any)
      // remains valid.
      std::string ignored;
      (void)renderer_->destroyTexture(targetId, &ignored);
      ++releases_;
    }
    return false;
  }

  if (createdCandidate) {
    if (textureId_ != dg::render::kInvalidTexture) {
      std::string ignored;
      (void)renderer_->destroyTexture(textureId_, &ignored);
      ++releases_;
    }
    textureId_ = targetId;
    width_ = frame.width;
    height_ = frame.height;
  }

  ++updates_;
  ++uploads_;
  return true;
}

}  // namespace dg::avsync
