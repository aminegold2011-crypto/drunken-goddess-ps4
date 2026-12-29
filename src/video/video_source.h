// Pluggable frame source / decode hook contract used by VideoPlayer.
#pragma once

#include <string>
#include <vector>

#include "video_types.h"

namespace dg::video {

// A VideoSource supplies metadata and random-access RGBA8 frames.
// Host tests use DirectoryFrameSource and DgfvFileSource; PS4 integrates via
// Ps4VideoDecodeHook / Ps4VideoDecodeSource (see ps4_decode_hook.h).
class VideoSource {
 public:
  virtual ~VideoSource() = default;

  // Opens a URI (directory or file path for the host sources; stream URI for
  // a PS4 decoder hook). On failure returns false and fills *error if non-null.
  virtual bool open(const std::string& uri, std::string* error) = 0;

  virtual void close() = 0;
  virtual bool isOpen() const = 0;
  virtual const VideoInfo& info() const = 0;

  // Decodes/writes tightly packed RGBA8 bytes for frameIndex into outRgba.
  // Must fail cleanly for out-of-range indices or truncated data.
  virtual bool readFrame(uint32_t frameIndex, std::vector<uint8_t>& outRgba,
                         std::string* error) = 0;

  virtual const char* backendName() const noexcept = 0;
  virtual bool isHardwareAccelerated() const noexcept { return false; }
};

}  // namespace dg::video
