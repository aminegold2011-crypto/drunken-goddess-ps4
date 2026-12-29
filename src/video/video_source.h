// Pluggable frame source / decode hook contract used by VideoPlayer.
#pragma once

#include <string>
#include <vector>

#include "video_types.h"

namespace dg::video {

// A VideoSource supplies metadata and random-access frames (RGBA8, YUV420p or
// NV12; see VideoInfo/VideoFrameView plane layout).
// Host tests use DirectoryFrameSource and DgfvFileSource (RGBA8); PS4
// integrates via Ps4VideoDecodeHook / Ps4VideoDecodeSource (see
// ps4_decode_hook.h), whose output format is selected by
// Ps4DecoderConfig::outputFormat.
class VideoSource {
 public:
  virtual ~VideoSource() = default;

  // Opens a URI (directory or file path for the host sources; stream URI for
  // a PS4 decoder hook). On failure returns false and fills *error if non-null.
  virtual bool open(const std::string& uri, std::string* error) = 0;

  virtual void close() = 0;
  virtual bool isOpen() const = 0;
  virtual const VideoInfo& info() const = 0;

  // Decodes/writes frame data for frameIndex into outData. The buffer is
  // info().frameBytes() bytes in the contiguous plane layout documented on
  // VideoInfo (RGBA8 bytes for Rgba8; Y then U then V for Yuv420p; Y then UV
  // for Nv12). Must fail cleanly for out-of-range indices or truncated data.
  virtual bool readFrame(uint32_t frameIndex, std::vector<uint8_t>& outData,
                         std::string* error) = 0;

  virtual const char* backendName() const noexcept = 0;
  virtual bool isHardwareAccelerated() const noexcept { return false; }
};

}  // namespace dg::video
