#include "video_types.h"

#include <cmath>
#include <limits>

namespace dg::video {

const char* pixelFormatName(PixelFormat format) noexcept {
  switch (format) {
    case PixelFormat::Rgba8:
      return "rgba8";
  }
  return "unknown";
}

size_t bytesPerPixel(PixelFormat format) noexcept {
  switch (format) {
    case PixelFormat::Rgba8:
      return 4;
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
  switch (format) {
    case PixelFormat::Rgba8:
      break;
    default:
      return false;
  }
  const uint64_t pixels = static_cast<uint64_t>(width) * height;
  if (pixels >
      static_cast<uint64_t>(std::numeric_limits<size_t>::max() / 4)) {
    return false;
  }
  const uint32_t stride = width * 4u;
  if (stride < width) {  // overflow
    return false;
  }
  return true;
}

uint32_t VideoInfo::strideBytes() const noexcept { return width * 4u; }

size_t VideoInfo::frameBytes() const noexcept {
  return static_cast<size_t>(width) * static_cast<size_t>(height) *
         bytesPerPixel(format);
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
