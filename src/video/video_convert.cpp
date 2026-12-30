#include "video_convert.h"

#include <algorithm>
#include <cstring>
#include <limits>

namespace dg::video {
namespace {

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

bool fail(std::string* error, const std::string& message) {
  setError(error, message);
  return false;
}

// Fixed-point (Q16) YUV -> RGB coefficients. Each value is coefficient * 65536
// rounded to the nearest integer.
struct YuvCoefficients {
  int32_t cy;
  int32_t rv;
  int32_t gu;
  int32_t gv;
  int32_t bu;
  int32_t yOffset;
};

constexpr YuvCoefficients kBt709Limited{76309, 117504, -13975, -34925, 138423,
                                        16};
constexpr YuvCoefficients kBt709Full{65536, 103206, -12275, -30675, 121609, 0};
constexpr YuvCoefficients kBt601Limited{76309, 104597, -25674, -53279, 132201,
                                        16};
constexpr YuvCoefficients kBt601Full{65536, 91881, -22554, -46802, 116130, 0};

YuvCoefficients coefficientsFor(const YuvConversionOptions& options) noexcept {
  if (options.matrix == YuvMatrix::Bt601) {
    return options.range == YuvRange::Full ? kBt601Full : kBt601Limited;
  }
  return options.range == YuvRange::Full ? kBt709Full : kBt709Limited;
}

inline int32_t roundShift16(int32_t value) noexcept {
  // Round to nearest; handle negative values without relying on
  // implementation-defined signed right shift behaviour.
  return value >= 0 ? (value + 32768) >> 16 : -(((-value) + 32768) >> 16);
}

inline uint8_t clampByte(int32_t value) noexcept {
  if (value <= 0) {
    return 0;
  }
  if (value >= 255) {
    return 255;
  }
  return static_cast<uint8_t>(value);
}

struct Rgb {
  uint8_t r;
  uint8_t g;
  uint8_t b;
};

inline Rgb yuvToRgb(uint8_t y, uint8_t u, uint8_t v,
                    const YuvCoefficients& c) noexcept {
  int32_t yScaled = static_cast<int32_t>(y) - c.yOffset;
  if (yScaled < 0) {
    yScaled = 0;
  }
  const int32_t cb = static_cast<int32_t>(u) - 128;
  const int32_t cr = static_cast<int32_t>(v) - 128;
  const int32_t r = roundShift16(c.cy * yScaled + c.rv * cr);
  const int32_t g = roundShift16(c.cy * yScaled + c.gu * cb + c.gv * cr);
  const int32_t b = roundShift16(c.cy * yScaled + c.bu * cb);
  return Rgb{clampByte(r), clampByte(g), clampByte(b)};
}

}  // namespace

size_t rgbaFrameBytes(uint32_t width, uint32_t height) noexcept {
  if (width == 0 || height == 0) {
    return 0;
  }
  const uint64_t pixels = static_cast<uint64_t>(width) * height;
  if (pixels > static_cast<uint64_t>(std::numeric_limits<size_t>::max() / 4)) {
    return 0;
  }
  return static_cast<size_t>(pixels) * 4u;
}

bool validateVideoFrameView(const VideoFrameView& frame, std::string* error) {
  if (!isSupportedPixelFormat(frame.format)) {
    return fail(error, "unsupported frame pixel format");
  }
  if (frame.width == 0 || frame.height == 0) {
    return fail(error, "frame dimensions must be positive");
  }
  if (frame.data == nullptr) {
    return fail(error, "frame data is null");
  }
  if (frame.width > std::numeric_limits<uint32_t>::max() / 4u) {
    return fail(error, "frame dimensions are too large");
  }

  if (frame.format == PixelFormat::Rgba8) {
    const uint64_t rowBytes64 = static_cast<uint64_t>(frame.width) * 4u;
    if (rowBytes64 > std::numeric_limits<uint32_t>::max() ||
        frame.stride < rowBytes64) {
      return fail(error, "frame stride is smaller than width * 4");
    }
    const uint64_t required =
        static_cast<uint64_t>(frame.stride) * frame.height;
    if (frame.sizeBytes < required ||
        required > std::numeric_limits<size_t>::max()) {
      return fail(error, "frame size is smaller than stride * height");
    }
    const uint64_t packed = rowBytes64 * frame.height;
    if (packed > std::numeric_limits<size_t>::max()) {
      return fail(error, "frame byte size overflow");
    }
    return true;
  }

  // 4:2:0 planar / semi-planar layouts.
  if ((frame.width & 1u) != 0u || (frame.height & 1u) != 0u) {
    return fail(error,
                "frame dimensions must be even for 4:2:0 pixel format");
  }
  const uint32_t chromaRows = frame.height / 2u;
  const uint32_t chromaWidth = frame.width / 2u;

  // Plane 0: Y.
  if (frame.stride < frame.width) {
    return fail(error, "frame luma stride is smaller than width");
  }
  const uint64_t lumaRequired =
      static_cast<uint64_t>(frame.stride) * frame.height;
  if (lumaRequired > std::numeric_limits<size_t>::max() ||
      frame.sizeBytes < lumaRequired) {
    return fail(error, "frame luma size is smaller than stride * height");
  }

  // Plane 1: U (Yuv420p) or interleaved UV (Nv12).
  const uint32_t requiredChromaStride =
      frame.format == PixelFormat::Nv12 ? frame.width : chromaWidth;
  if (frame.data2 == nullptr) {
    return fail(error, "frame plane 1 data is null");
  }
  if (frame.stride2 < requiredChromaStride) {
    return fail(error, "frame plane 1 stride is smaller than plane width");
  }
  const uint64_t chromaRequired =
      static_cast<uint64_t>(frame.stride2) * chromaRows;
  if (chromaRequired > std::numeric_limits<size_t>::max() ||
      frame.sizeBytes2 < chromaRequired) {
    return fail(error,
                "frame plane 1 size is smaller than stride * chroma height");
  }

  if (frame.format == PixelFormat::Yuv420p) {
    if (frame.data3 == nullptr) {
      return fail(error, "frame plane 2 data is null");
    }
    if (frame.stride3 < chromaWidth) {
      return fail(error, "frame plane 2 stride is smaller than plane width");
    }
    const uint64_t chroma2Required =
        static_cast<uint64_t>(frame.stride3) * chromaRows;
    if (chroma2Required > std::numeric_limits<size_t>::max() ||
        frame.sizeBytes3 < chroma2Required) {
      return fail(
          error, "frame plane 2 size is smaller than stride * chroma height");
    }
  }
  return true;
}

bool videoFrameToRgba8(const VideoFrameView& frame,
                       std::vector<uint8_t>* outRgba, std::string* error,
                       const YuvConversionOptions& options) {
  if (outRgba == nullptr) {
    return fail(error, "RGBA8 output buffer is null");
  }
  if (!validateVideoFrameView(frame, error)) {
    return false;
  }
  const size_t outBytes = rgbaFrameBytes(frame.width, frame.height);
  if (outBytes == 0) {
    return fail(error, "frame byte size overflow");
  }
  outRgba->resize(outBytes);

  if (frame.format == PixelFormat::Rgba8) {
    const size_t rowBytes = static_cast<size_t>(frame.width) * 4u;
    if (frame.stride == rowBytes) {
      std::memcpy(outRgba->data(), frame.data, rowBytes * frame.height);
    } else {
      for (uint32_t y = 0; y < frame.height; ++y) {
        std::memcpy(outRgba->data() + static_cast<size_t>(y) * rowBytes,
                    frame.data + static_cast<size_t>(y) * frame.stride,
                    rowBytes);
      }
    }
    return true;
  }

  const YuvCoefficients coeffs = coefficientsFor(options);
  // Each pair of luma rows shares one chroma row (4:2:0 subsampling).
  const bool planar = frame.format == PixelFormat::Yuv420p;
  for (uint32_t y = 0; y < frame.height; ++y) {
    const uint8_t* yRow = frame.data + static_cast<size_t>(y) * frame.stride;
    const uint32_t cy = y / 2u;
    const uint8_t* uvRow = frame.data2 + static_cast<size_t>(cy) * frame.stride2;
    const uint8_t* vRow =
        planar ? frame.data3 + static_cast<size_t>(cy) * frame.stride3
               : nullptr;
    uint8_t* outRow =
        outRgba->data() + static_cast<size_t>(y) * frame.width * 4u;
    for (uint32_t x = 0; x < frame.width; ++x) {
      const uint32_t cx = x / 2u;
      const uint8_t u = planar ? uvRow[cx] : uvRow[static_cast<size_t>(cx) * 2u];
      const uint8_t v =
          planar ? vRow[cx] : uvRow[static_cast<size_t>(cx) * 2u + 1u];
      const Rgb rgb = yuvToRgb(yRow[x], u, v, coeffs);
      uint8_t* px = outRow + static_cast<size_t>(x) * 4u;
      px[0] = rgb.r;
      px[1] = rgb.g;
      px[2] = rgb.b;
      px[3] = 255u;
    }
  }
  return true;
}

}  // namespace dg::video
