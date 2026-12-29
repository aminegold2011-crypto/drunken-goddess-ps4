// Clean-room video playback types for Drunken Goddess Reflux PS4 port.
// No third-party code and no original game media are included here.
#pragma once

#include <cstddef>
#include <cstdint>
#include <limits>
#include <string>

namespace dg::video {

enum class PixelFormat : uint32_t {
  Rgba8 = 0,  // tightly packed R,G,B,A bytes, row-major, top-left origin
};

const char* pixelFormatName(PixelFormat format) noexcept;
size_t bytesPerPixel(PixelFormat format) noexcept;

// Immutable metadata describing an opened video stream.
struct VideoInfo {
  uint32_t width = 0;
  uint32_t height = 0;
  double fps = 0.0;
  uint32_t frameCount = 0;
  PixelFormat format = PixelFormat::Rgba8;

  bool valid() const noexcept;
  double durationSeconds() const noexcept;
  uint32_t strideBytes() const noexcept;
  size_t frameBytes() const noexcept;
};

// Non-owning view of one decoded RGBA8 frame handed to a frame uploader.
struct VideoFrameView {
  uint32_t width = 0;
  uint32_t height = 0;
  uint32_t stride = 0;  // bytes per row, >= width * 4
  PixelFormat format = PixelFormat::Rgba8;
  const uint8_t* data = nullptr;
  size_t sizeBytes = 0;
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
  bool framePresented = false;  // a new RGBA frame was uploaded this update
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
