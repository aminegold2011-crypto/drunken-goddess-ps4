// Shared video frame validation and YUV420p/NV12/RGBA8 -> RGBA8 conversion.
//
// The PS4 GNM movie texture upload path (dg::render::ps4::Ps4VideoPresenter)
// and the renderer-hosted d04 uploader (dg::avsync::RendererVideoUploader)
// both consume this helper so the accepted plane layout and YUV matrix are
// identical everywhere.
//
// Default colour model: ITU-R BT.709, limited (studio) range. That is the
// standard matrix for HD (720p/1080p) H.264/HEVC movies; callers can request
// BT.601 or full range explicitly via YuvConversionOptions.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

#include "video_types.h"

namespace dg::video {

enum class YuvMatrix : uint8_t {
  Bt709 = 0,  // HD (default)
  Bt601 = 1,  // SD
};

enum class YuvRange : uint8_t {
  Limited = 0,  // studio range: Y 16..235, chroma 16..240 (default)
  Full = 1,     // full range: Y 0..255, chroma 0..255
};

struct YuvConversionOptions {
  YuvMatrix matrix = YuvMatrix::Bt709;
  YuvRange range = YuvRange::Limited;
};

// Validates dimensions, pixel format, plane pointers, row strides and plane
// sizes of a VideoFrameView. Rgba8 requires stride >= width * 4 and sizeBytes
// >= stride * height. Yuv420p/Nv12 require even width/height and:
//   Yuv420p: plane0 Y stride>=width, plane1 U and plane2 V stride>=width/2,
//            each chroma plane >= stride * height/2.
//   Nv12:    plane0 Y stride>=width, plane1 interleaved UV stride>=width,
//            >= stride * height/2.
// Returns false and sets *error to a human-readable reason on failure.
bool validateVideoFrameView(const VideoFrameView& frame,
                            std::string* error = nullptr);

// Converts any supported frame view into tightly packed top-left-origin RGBA8
// (width * height * 4 bytes, alpha 255 for YUV sources). Rgba8 input is copied
// out of strided rows as-is. The output vector is resized on success; on
// failure *error is set and the function returns false.
bool videoFrameToRgba8(const VideoFrameView& frame,
                       std::vector<uint8_t>* outRgba,
                       std::string* error = nullptr,
                       const YuvConversionOptions& options = {});

// Number of tightly packed RGBA8 bytes for a width x height frame (0 if the
// dimensions are zero or overflow size_t).
size_t rgbaFrameBytes(uint32_t width, uint32_t height) noexcept;

}  // namespace dg::video
