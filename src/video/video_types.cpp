#include "video_types.h"

#include <cmath>
#include <limits>

namespace dg::video {

const char* pixelFormatName(PixelFormat format) noexcept {
  switch (format) {
    case PixelFormat::Rgba8:
      return "rgba8";
    case PixelFormat::Yuv420p:
      return "yuv420p";
    case PixelFormat::Nv12:
      return "nv12";
  }
  return "unknown";
}

size_t bytesPerPixel(PixelFormat format) noexcept {
  switch (format) {
    case PixelFormat::Rgba8:
      return 4;
    case PixelFormat::Yuv420p:
    case PixelFormat::Nv12:
      return 0;  // planar/semi-planar; use VideoInfo/FrameView plane helpers
  }
  return 0;
}

bool isSupportedPixelFormat(PixelFormat format) noexcept {
  switch (format) {
    case PixelFormat::Rgba8:
    case PixelFormat::Yuv420p:
    case PixelFormat::Nv12:
      return true;
  }
  return false;
}

bool isPlanarPixelFormat(PixelFormat format) noexcept {
  return format == PixelFormat::Yuv420p || format == PixelFormat::Nv12;
}

uint32_t pixelFormatPlaneCount(PixelFormat format) noexcept {
  switch (format) {
    case PixelFormat::Rgba8:
      return 1;
    case PixelFormat::Yuv420p:
      return 3;
    case PixelFormat::Nv12:
      return 2;
  }
  return 0;
}

bool VideoInfo::valid() const noexcept {
  if (width == 0 || height == 0 || frameCount == 0) {
    return false;
  }
  if (!(fps > 0.0) || !std::isfinite(fps)) {
    return false;
  }
  if (!isSupportedPixelFormat(format)) {
    return false;
  }
  if (width > std::numeric_limits<uint32_t>::max() / 4u) {
    return false;
  }
  const uint64_t pixels = static_cast<uint64_t>(width) * height;
  if (format == PixelFormat::Rgba8) {
    return pixels <=
           static_cast<uint64_t>(std::numeric_limits<size_t>::max() / 4);
  }
  // 4:2:0 subsampling requires even dimensions so plane sizes are unambiguous.
  if ((width & 1u) != 0u || (height & 1u) != 0u) {
    return false;
  }
  // Total bytes = pixels * 3 / 2; pixels is even and <= SIZE_MAX / 4 keeps the
  // sum of all three plane sizes representable.
  return pixels <=
         static_cast<uint64_t>(std::numeric_limits<size_t>::max() / 4);
}

uint32_t VideoInfo::planeCount() const noexcept {
  return pixelFormatPlaneCount(format);
}

uint32_t VideoInfo::planeStrideBytes(uint32_t plane) const noexcept {
  if (plane >= planeCount()) {
    return 0;
  }
  switch (format) {
    case PixelFormat::Rgba8:
      return width * 4u;
    case PixelFormat::Yuv420p:
      return plane == 0 ? width : width / 2u;
    case PixelFormat::Nv12:
      return width;
  }
  return 0;
}

size_t VideoInfo::planeBytes(uint32_t plane) const noexcept {
  if (plane >= planeCount()) {
    return 0;
  }
  const uint64_t stride = planeStrideBytes(plane);
  uint64_t rows = height;
  if (isPlanarPixelFormat(format)) {
    rows = plane == 0 ? static_cast<uint64_t>(height)
                      : static_cast<uint64_t>(height / 2u);
  }
  const uint64_t bytes = stride * rows;
  if (bytes > static_cast<uint64_t>(std::numeric_limits<size_t>::max())) {
    return 0;
  }
  return static_cast<size_t>(bytes);
}

uint32_t VideoInfo::strideBytes() const noexcept {
  return planeStrideBytes(0);
}

size_t VideoInfo::frameBytes() const noexcept {
  const uint32_t planes = planeCount();
  if (planes == 0) {
    return 0;
  }
  size_t total = 0;
  for (uint32_t plane = 0; plane < planes; ++plane) {
    const size_t bytes = planeBytes(plane);
    if (bytes == 0 || total > std::numeric_limits<size_t>::max() - bytes) {
      return 0;
    }
    total += bytes;
  }
  return total;
}

double VideoInfo::durationSeconds() const noexcept {
  if (!(fps > 0.0)) {
    return 0.0;
  }
  return static_cast<double>(frameCount) / fps;
}

const char* playbackStateName(PlaybackState state) noexcept {
  switch (state) {
    case PlaybackState::Closed:
      return "closed";
    case PlaybackState::Paused:
      return "paused";
    case PlaybackState::Playing:
      return "playing";
    case PlaybackState::Ended:
      return "ended";
  }
  return "unknown";
}

const char* clockSourceName(ClockSource source) noexcept {
  switch (source) {
    case ClockSource::None:
      return "none";
    case ClockSource::Wall:
      return "wall";
    case ClockSource::Audio:
      return "audio";
  }
  return "unknown";
}

}  // namespace dg::video
