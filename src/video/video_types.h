// Clean-room video playback types for Drunken Goddess Reflux PS4 port.
// No third-party code and no original game media are included here.
#pragma once

#include <cstddef>
#include <cstdint>
#include <limits>
#include <string>

namespace dg::video {

enum class PixelFormat : uint32_t {
  Rgba8 = 0,    // tightly packed R,G,B,A bytes, row-major, top-left origin
  Yuv420p = 1,  // planar 8-bit 4:2:0 (I420): Y plane, then U (Cb), then V (Cr);
                // width and height must be even
  Nv12 = 2,     // semi-planar 8-bit 4:2:0: Y plane, then interleaved U,V (CbCr)
                // pairs; width and height must be even
};

const char* pixelFormatName(PixelFormat format) noexcept;
// Bytes per pixel for packed formats (Rgba8 = 4); 0 for planar/semi-planar
// formats, whose size is described by the VideoInfo/VideoFrameView plane
// helpers.
size_t bytesPerPixel(PixelFormat format) noexcept;
bool isSupportedPixelFormat(PixelFormat format) noexcept;
bool isPlanarPixelFormat(PixelFormat format) noexcept;
// 1 for Rgba8, 3 for Yuv420p (Y/U/V), 2 for Nv12 (Y/UV); 0 for unknown.
uint32_t pixelFormatPlaneCount(PixelFormat format) noexcept;

// Immutable metadata describing an opened video stream.
//
// Plane layout contract (top-left origin, row-major):
//   Rgba8:    plane 0 = packed RGBA8, stride = width * 4, height rows.
//   Yuv420p:  plane 0 = Y  (stride width,     height rows);
//             plane 1 = U  (stride width / 2, height / 2 rows);
//             plane 2 = V  (stride width / 2, height / 2 rows).
//   Nv12:     plane 0 = Y  (stride width,     height rows);
//             plane 1 = UV (stride width,     height / 2 rows, U,V bytes).
// Planar formats require even width and height. frameBytes() is the sum of
// all plane sizes in contiguous plane order (Y then U then V for Yuv420p;
// Y then UV for Nv12).
struct VideoInfo {
  uint32_t width = 0;
  uint32_t height = 0;
  double fps = 0.0;
  uint32_t frameCount = 0;
  PixelFormat format = PixelFormat::Rgba8;

  bool valid() const noexcept;
  double durationSeconds() const noexcept;
  // Row stride (bytes) of plane 0: width * 4 for Rgba8, width for 4:2:0.
  uint32_t strideBytes() const noexcept;
  // Total bytes for one frame across all planes (0 when the format/planes are
  // invalid or the size would overflow size_t).
  size_t frameBytes() const noexcept;
  uint32_t planeCount() const noexcept;
  uint32_t planeStrideBytes(uint32_t plane) const noexcept;
  size_t planeBytes(uint32_t plane) const noexcept;
};

// Non-owning view of one decoded frame handed to a frame uploader.
//
// Plane 0 always uses data/stride/sizeBytes. Rgba8 frames set only plane 0.
// Yuv420p/Nv12 frames additionally set plane 1 (data2/stride2/sizeBytes2) and,
// for Yuv420p, plane 2 (data3/stride3/sizeBytes3). Strides may include row
// padding (>= the tightly packed row width); sizes must cover stride * rows.
struct VideoFrameView {
  uint32_t width = 0;
  uint32_t height = 0;
  uint32_t stride = 0;  // bytes per row of plane 0 (>= width * 4 or >= width)
  PixelFormat format = PixelFormat::Rgba8;
  const uint8_t* data = nullptr;
  size_t sizeBytes = 0;
  const uint8_t* data2 = nullptr;  // plane 1: U (Yuv420p) or interleaved UV (Nv12)
  uint32_t stride2 = 0;
  size_t sizeBytes2 = 0;
  const uint8_t* data3 = nullptr;  // plane 2: V (Yuv420p only)
  uint32_t stride3 = 0;
  size_t sizeBytes3 = 0;
  uint32_t frameIndex = 0;
  double frameTimestampSeconds = 0.0;  // frameIndex / fps
  double mediaTimeSeconds = 0.0;       // clip-local playback position
};

enum class PlaybackState {
  Closed,
  Paused,   // opened but not advancing (a paused seek can still upload a frame)
  Playing,
  Ended,
};

// Playback policy. All timing is driven by update(deltaSeconds) so the host
// loop/tests are deterministic; audio sync is optional via AudioClock.
struct PlaybackOptions {
  // Extra repetitions AFTER the first playthrough.
  // 0 = play once, N > 0 = repeat N extra times, negative = loop forever.
  int loopCount = 0;
  double playbackRate = 1.0;
  bool autoplay = false;
  // If an audio clock is available+playing but stops advancing while update()
  // keeps receiving positive deltas, fall back to the internal wall clock after
  // this many seconds (counted with playback-rate-scaled update deltas).
  // <= 0 disables the stall guard.
  double audioStallTimeoutSeconds = 0.5;
};

enum class ClockSource {
  None,
  Wall,
  Audio,
};

struct UpdateResult {
  bool framePresented = false;  // a new frame was uploaded this update
  bool uploadFailed = false;    // decode or uploader failure (see player lastError)
  bool looped = false;          // at least one loop boundary crossed this update
  uint32_t loopsCrossed = 0;
  bool ended = false;           // playback reached the end (state is Ended)
  uint32_t frameIndex = std::numeric_limits<uint32_t>::max();
  uint32_t droppedFrames = 0;   // frames skipped since the previous presentation
  double mediaTimeSeconds = 0.0;
  ClockSource clockSource = ClockSource::None;
};

struct PlaybackStats {
  uint64_t updates = 0;
  uint64_t framesPresented = 0;
  uint64_t framesDropped = 0;
  uint64_t uploadFailures = 0;
  uint64_t decodeFailures = 0;
  uint64_t seeks = 0;
  uint64_t loops = 0;
  uint64_t audioDrivenUpdates = 0;
  uint64_t wallDrivenUpdates = 0;
  uint64_t audioFallbackUpdates = 0;
  uint64_t audioStallFallbacks = 0;
  double maxAudioDriftSeconds = 0.0;
  double lastAudioDriftSeconds = 0.0;
};

const char* playbackStateName(PlaybackState state) noexcept;
const char* clockSourceName(ClockSource source) noexcept;

}  // namespace dg::video
