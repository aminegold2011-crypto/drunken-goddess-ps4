#include "ps4_decode_hook.h"

#include <utility>

namespace dg::video {
namespace {

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

// ---------------------------------------------------------------------------
// Host-build stub. Replace / extend under DGPS4_PLATFORM_PS4:
//   1. Allocate the PS4 decoder selected by task c09 (hardware media path or
//      a software decoder) and configure it for config.streamUri.
//   2. Produce RGBA8 frames in readFrame(); if the decoder outputs YUV (NV12 /
//      P010), either convert to RGBA8 in a PS4 GPU pass or extend the frame
//      uploader contract in docs/architecture/video.md.
//   3. Keep seek semantics identical to DgfvFileSource (frame-accurate random
//      access) so VideoPlayer timing/looping logic stays unchanged.
// ---------------------------------------------------------------------------
class Ps4DecodeHookStub final : public Ps4VideoDecodeHook {
 public:
  Ps4DecodeCapabilities queryCapabilities() const override {
    Ps4DecodeCapabilities caps;
    caps.hardwareDecodeAvailable = false;
    caps.softwareDecodeAvailable = false;
    caps.supportsSeek = false;
    caps.outputsRgba8 = true;
    caps.detail =
        "PS4 decode hook is a host-build stub. Implement Ps4VideoDecodeHook "
        "in src/video/ps4_decode_hook.cpp under DGPS4_PLATFORM_PS4 (decoder "
        "choice to be confirmed by task c09 / docs/ps4/video_playback.md) "
        "and upload RGBA8 frames through a GCM/Vulkan VideoFrameUploader.";
    return caps;
  }

  bool open(const Ps4DecoderConfig& config, VideoInfo* outInfo,
            std::string* error) override {
    (void)config;
    if (outInfo != nullptr) {
      *outInfo = VideoInfo{};
    }
    setError(error,
             "PS4 video decode hook is not configured in this host build "
             "(queryCapabilities() documents the integration contract; see "
             "docs/architecture/video.md)");
    return false;
  }

  bool readFrame(uint32_t frameIndex, std::vector<uint8_t>& outRgba,
                 std::string* error) override {
    (void)frameIndex;
    outRgba.clear();
    setError(error, "PS4 video decode hook is not open (host stub)");
    return false;
  }

  void close() override {}
  bool isOpen() const override { return false; }
  const VideoInfo& info() const override { return info_; }
  const char* backendName() const noexcept override {
    return "ps4-decode-hook-stub";
  }

 private:
  VideoInfo info_;
};

}  // namespace

std::unique_ptr<Ps4VideoDecodeHook> createPs4VideoDecodeHook() {
  // NOTE: When DGPS4_PLATFORM_PS4 is introduced (task c01/c02), return the
  // real hardware/software PS4 decoder hook here. Keep the stub available for
  // host builds and CI so callers get a deterministic diagnostic.
  return std::make_unique<Ps4DecodeHookStub>();
}

Ps4VideoDecodeSource::Ps4VideoDecodeSource(
    std::unique_ptr<Ps4VideoDecodeHook> hook)
    : hook_(std::move(hook)) {}

Ps4VideoDecodeSource::~Ps4VideoDecodeSource() {
  if (isOpen()) {
    close();
  }
}

bool Ps4VideoDecodeSource::open(const std::string& uri, std::string* error) {
  if (!hook_) {
    setError(error, "PS4 decode source has no hook instance");
    return false;
  }
  if (isOpen()) {
    hook_->close();
  }
  if (config_.outputFormat != PixelFormat::Rgba8) {
    setError(error, "PS4 decode source currently requires RGBA8 output");
    return false;
  }
  Ps4DecoderConfig effective = config_;
  effective.streamUri = uri;
  VideoInfo info;
  std::string hookError;
  if (!hook_->open(effective, &info, &hookError)) {
    setError(error, hookError.empty() ? std::string("PS4 decode hook open failed")
                                      : hookError);
    return false;
  }
  if (!info.valid()) {
    hook_->close();
    setError(error, "PS4 decode hook returned invalid VideoInfo");
    return false;
  }
  info_ = info;
  config_ = effective;
  return true;
}

void Ps4VideoDecodeSource::close() {
  if (hook_) {
    hook_->close();
  }
  info_ = VideoInfo{};
}

bool Ps4VideoDecodeSource::isOpen() const {
  return hook_ && hook_->isOpen();
}

const VideoInfo& Ps4VideoDecodeSource::info() const { return info_; }

bool Ps4VideoDecodeSource::readFrame(uint32_t frameIndex,
                                     std::vector<uint8_t>& outRgba,
                                     std::string* error) {
  if (!isOpen()) {
    setError(error, "PS4 decode source is not open");
    return false;
  }
  if (frameIndex >= info_.frameCount) {
    setError(error, "frame index out of range: " +
                        std::to_string(frameIndex) + " >= " +
                        std::to_string(info_.frameCount));
    return false;
  }
  std::string hookError;
  if (!hook_->readFrame(frameIndex, outRgba, &hookError)) {
    setError(error, hookError.empty() ? std::string("PS4 decode hook readFrame failed")
                                      : hookError);
    outRgba.clear();
    return false;
  }
  if (outRgba.size() != info_.frameBytes()) {
    setError(error, "PS4 decode hook returned wrong frame byte count");
    outRgba.clear();
    return false;
  }
  return true;
}

const char* Ps4VideoDecodeSource::backendName() const noexcept {
  return hook_ ? hook_->backendName() : "ps4-decode-hook";
}

bool Ps4VideoDecodeSource::isHardwareAccelerated() const noexcept {
  if (!hook_) {
    return false;
  }
  return hook_->queryCapabilities().hardwareDecodeAvailable;
}

Ps4DecodeCapabilities Ps4VideoDecodeSource::queryCapabilities() const {
  if (!hook_) {
    Ps4DecodeCapabilities caps;
    caps.detail = "no hook bound";
    return caps;
  }
  return hook_->queryCapabilities();
}

std::unique_ptr<VideoSource> createPs4VideoDecodeSource(
    std::unique_ptr<Ps4VideoDecodeHook> hook, const Ps4DecoderConfig& config) {
  auto source = std::make_unique<Ps4VideoDecodeSource>(std::move(hook));
  source->setConfig(config);
  return source;
}

}  // namespace dg::video
