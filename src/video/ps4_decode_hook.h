// PS4 hardware/software decode hook.
//
// The runtime never calls proprietary PS4 APIs directly from playback logic.
// Instead a Ps4VideoDecodeHook implementation (hardware media decoder or
// software decoder such as FFmpeg) is wrapped in Ps4VideoDecodeSource and
// passed to VideoPlayer like any other VideoSource. The hook must produce
// tightly packed RGBA8 frames; VideoPlayer then hands each frame to a
// VideoFrameUploader (on PS4: a GCM/Vulkan texture uploader).
//
// In this host build createPs4VideoDecodeHook() returns an explicit stub that
// reports a clear diagnostic instead of pretending to decode. The real PS4
// implementation is compiled under DGPS4_PLATFORM_PS4 once task c09 confirms
// which PS4 decode path is available to OpenOrbis/homebrew.
#pragma once

#include <memory>
#include <string>
#include <vector>

#include "ps4_video_decoder_selection.h"
#include "video_source.h"
#include "video_types.h"

namespace dg::video {

struct Ps4DecoderConfig {
  // Original/converted stream URI (e.g. movie asset path or .dgfv stream).
  std::string streamUri;
  bool preferHardware = true;
  bool allowSoftwareFallback = true;
  // Requested upload surface dimensions. 0 keeps the decoded stream size.
  uint32_t outputWidth = 0;
  uint32_t outputHeight = 0;
  PixelFormat outputFormat = PixelFormat::Rgba8;
  // Maximum number of decoded frames buffered ahead of upload.
  uint32_t decodeQueueDepth = 3;
};

struct Ps4DecodeCapabilities {
  bool hardwareDecodeAvailable = false;
  bool softwareDecodeAvailable = false;
  bool supportsSeek = false;
  bool outputsRgba8 = false;
  std::string detail;
};

class Ps4VideoDecodeHook {
 public:
  virtual ~Ps4VideoDecodeHook() = default;

  virtual Ps4DecodeCapabilities queryCapabilities() const = 0;

  // Opens a stream described by config. Fills *outInfo with frame geometry,
  // fps and frame count (or an upper bound when decoding on the fly). On
  // failure returns false and fills *error with a diagnostic.
  virtual bool open(const Ps4DecoderConfig& config, VideoInfo* outInfo,
                    std::string* error) = 0;

  virtual bool readFrame(uint32_t frameIndex, std::vector<uint8_t>& outRgba,
                         std::string* error) = 0;
  virtual void close() = 0;
  virtual bool isOpen() const = 0;
  virtual const VideoInfo& info() const = 0;
  virtual const char* backendName() const noexcept = 0;
};

// Returns the platform hook. When a real software decoder is compiled in
// (DG_VIDEO_ENABLE_OPENH264=ON, or any PS4 target) this resolves through the
// c09/p25 selection policy: FFmpeg software decode when
// DG_VIDEO_ENABLE_FFMPEG=ON and Auto prefers it, otherwise the self-contained
// OpenH264 subset; with no backend it returns an explicit unavailable
// diagnostic hook. A host build with no compiled software decoder returns the
// legacy diagnostic stub whose open() fails with an actionable message.
// sceVideodec2 hardware decode stays off until proven.
std::unique_ptr<Ps4VideoDecodeHook> createPs4VideoDecodeHook();

// Backends this build can actually offer (FFmpeg / OpenH264 compiled in,
// hardware tiers unavailable/rejected per docs/ps4/video_playback.md).
Ps4VideoBackendAvailability queryPs4VideoBackendAvailability();

// Creates the hook selected by selectPs4DecodeBackend() (c09/p25 policy).
// When no backend resolves, returns a non-null diagnostic hook whose open()
// fails with the selection reason. Allows tests to exercise Auto /
// SoftwareFfmpeg / SoftwareOpenH264 / HardwareVideodec2 fallback / AvPlayer
// rejection without depending on the default returned by
// createPs4VideoDecodeHook().
std::unique_ptr<Ps4VideoDecodeHook> createPs4VideoDecodeHook(
    Ps4DecodeBackend requested, bool allowSoftwareFallback = true);

// Adapts any Ps4VideoDecodeHook into the generic VideoSource contract so it
// can be passed to VideoPlayer::open(). open(uri) copies uri into
// config.streamUri before delegating to the hook.
class Ps4VideoDecodeSource final : public VideoSource {
 public:
  explicit Ps4VideoDecodeSource(std::unique_ptr<Ps4VideoDecodeHook> hook);
  ~Ps4VideoDecodeSource() override;

  bool open(const std::string& uri, std::string* error) override;
  void close() override;
  bool isOpen() const override;
  const VideoInfo& info() const override;
  bool readFrame(uint32_t frameIndex, std::vector<uint8_t>& outRgba,
                 std::string* error) override;
  const char* backendName() const noexcept override;
  bool isHardwareAccelerated() const noexcept override;

  void setConfig(const Ps4DecoderConfig& config) { config_ = config; }
  const Ps4DecoderConfig& config() const noexcept { return config_; }
  const Ps4VideoDecodeHook* hook() const noexcept { return hook_.get(); }
  Ps4DecodeCapabilities queryCapabilities() const;

 private:
  std::unique_ptr<Ps4VideoDecodeHook> hook_;
  Ps4DecoderConfig config_;
  VideoInfo info_;
};

std::unique_ptr<VideoSource> createPs4VideoDecodeSource(
    std::unique_ptr<Ps4VideoDecodeHook> hook, const Ps4DecoderConfig& config);

}  // namespace dg::video
