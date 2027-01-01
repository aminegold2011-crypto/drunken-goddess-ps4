// Unified PS4 video presenter (task s10).
//
// One presentation path owned by the GNM renderer (s08/d04):
//   * implements dg::video::VideoFrameUploader so r21's VideoService / d11's
//     VideoPlayer upload decoded frames straight into a Renderer RGBA8 texture;
//     accepted source frames are RGBA8, planar YUV420p and semi-planar NV12
//     (YUV is converted through dg::video::videoFrameToRgba8, ITU-R BT.709
//     limited range by default);
//   * presents the movie texture aspect-fit on the display target through
//     dg::render::Renderer/Ps4GnmBackend, which owns the single sceVideoOut
//     handle and its three-buffer asynchronous flip queue. This class never
//     opens VideoOut and never touches OpenOrbis/GNM symbols directly;
//   * drives the shared 60 Hz Ps4FramePacer from an audio master clock, an
//     explicit clip-local media time (with loop unwrapping) or a wall clock,
//     choosing the same priority order as the d11 VideoPlayer;
//   * invokes an optional software UI overlay callback inside the frame
//     (between beginFrame and endFrame) so dg_ui / D04RenderSink can draw on
//     top of the movie;
//   * exposes deterministic counters and makeReport() for host tests, the PS4
//     smoke driver and the committed s10 report.
//
// Ownership: the Renderer must outlive the presenter. VideoOut open/flip/close
// is owned exclusively by the GNM device behind the Renderer
// (gnm_videoout_ps4.cpp / ps4_gnm_device_ps4.cpp).
#pragma once

#include <cstdint>
#include <functional>
#include <string>
#include <vector>

#include "render/renderer.h"
#include "video/audio_clock.h"
#include "video/ps4_frame_pacer.h"
#include "video/video_convert.h"
#include "video/video_types.h"
#include "video/video_uploader.h"

namespace dg::render::ps4 {

// Sentinel matching dg::video::VideoPlayer::kInvalidFrame (no frame uploaded).
inline constexpr std::uint32_t kNoVideoFrame = 0xFFFFFFFFu;

struct Ps4VideoPresenterConfig {
  // YUV -> RGBA8 conversion options (default: BT.709 limited range).
  dg::video::YuvConversionOptions yuv{};
  // Sampler filter for the movie quad (bilinear scaling default).
  FilterMode movieFilter = FilterMode::Linear;
  // Background clear color; opaque black by default (letterbox bars are black).
  Color clearColor = Color::black();
  // When false the movie quad is never drawn (overlay-only presentation).
  bool drawMovie = true;
};

// Per-tick presentation request. The caller drives one present() per display
// tick (60 Hz / vblank on PS4) after advancing VideoService/VideoPlayer.
struct Ps4VideoPresenterRequest {
  // Real-time display delta in seconds (wall-clock fallback only).
  double deltaSeconds = 0.0;
  // Playback rate for the wall-clock fallback (>0, default 1.0).
  double playbackRate = 1.0;
  // True while the player is playing (needed for the wall-clock fallback;
  // an audio clock's own isPlaying()/available() is authoritative for audio).
  bool playing = false;
  // End-of-stream: holds the last frame and drives the pacer's ended state.
  bool ended = false;
  // Overlay/movie opacity in [0,1] (VideoService fade envelope).
  double opacity = 1.0;

  // Audio master clock (d11 AudioClock contract: mediaTimeSeconds() is the
  // absolute epoch timeline including loop repetition). Used while
  // available() && isPlaying().
  const dg::video::AudioClock* audioClock = nullptr;

  // Explicit clip-local media time in [0, duration] (e.g.
  // VideoServiceUpdateResult::positionSeconds). Combined with loopsCrossed to
  // unwrap the presentation lap. Used whenever the audio clock is not driving.
  bool hasMediaTime = false;
  double mediaTimeSeconds = 0.0;
  // Loop boundaries crossed since the previous tick (VideoService's
  // UpdateResult.loopsCrossed / PlaybackStats).
  std::uint32_t loopsCrossed = 0;

  // Explicit seek target (clip-local seconds); repositions the pacer without
  // counting the skipped frames as drops.
  bool seekRequested = false;
  double seekSeconds = 0.0;

  // Restart the timeline at 0 (e.g. replay from Ended or a new video epoch).
  bool resetTimeline = false;
};

// State handed to the software UI overlay callback.
struct Ps4VideoPresentContext {
  std::uint32_t surfaceWidth = 0;
  std::uint32_t surfaceHeight = 0;
  bool hasVideo = false;
  bool configured = false;
  std::uint32_t frameIndex = kNoVideoFrame;         // uploaded/displayed frame
  std::uint32_t pacerFrameIndex = kNoVideoFrame;    // pacer-selected frame
  double mediaTimeSeconds = 0.0;                    // clip-local
  double masterTimeSeconds = 0.0;                   // unwrapped epoch timeline
  std::int64_t lap = 0;
  double durationSeconds = 0.0;
  double opacity = 0.0;
  bool playing = false;
  bool ended = false;
  bool paused = false;
  bool newFrame = false;
  bool repeated = false;
  bool pacerConfigured = false;
  std::uint32_t droppedFrames = 0;
  Rect movieRect{};       // fitted destination rect (zero when not drawn)
  bool movieVisible = false;
};

// Overlay callback: draw UI on top of the movie using `renderer` (between
// beginFrame and endFrame). Return false (or let the renderer reject a draw
// command) to signal a rejected overlay; *error may carry a reason.
using Ps4VideoOverlayCallback =
    std::function<bool(Renderer& renderer, const Ps4VideoPresentContext& context,
                       std::string* error)>;

struct Ps4VideoPresenterStats {
  // Uploads.
  std::uint64_t uploads = 0;
  std::uint64_t rgbaUploads = 0;
  std::uint64_t yuvUploads = 0;
  std::uint64_t uploadFailures = 0;
  std::uint64_t textureCreates = 0;
  std::uint64_t textureUpdates = 0;
  std::uint64_t textureDestroys = 0;
  // Lifecycle.
  std::uint64_t configureCalls = 0;
  std::uint64_t closedCalls = 0;
  // Frame presentation.
  std::uint64_t presents = 0;
  std::uint64_t presentFailures = 0;
  std::uint64_t movieDraws = 0;
  std::uint64_t movieSkips = 0;
  std::uint64_t movieDrawFailures = 0;
  std::uint64_t overlayCalls = 0;
  std::uint64_t overlayDrawCalls = 0;
  std::uint64_t overlayRejects = 0;
  std::uint64_t beginFailures = 0;
  std::uint64_t endFailures = 0;
  // Timeline sources / resets.
  std::uint64_t audioClockTicks = 0;
  std::uint64_t explicitTimeTicks = 0;
  std::uint64_t wallTimeTicks = 0;
  std::uint64_t seekResets = 0;
  std::uint64_t loopResets = 0;
  std::uint64_t timelineResets = 0;
  // Pacing summary (mirrors the pacer step) and mismatch diagnostics.
  std::uint64_t newFrameTicks = 0;
  std::uint64_t repeatedTicks = 0;
  std::uint64_t endedTicks = 0;
  std::uint64_t droppedFrames = 0;
  std::uint64_t pacingMismatches = 0;
};

class Ps4VideoPresenter final : public dg::video::VideoFrameUploader {
 public:
  explicit Ps4VideoPresenter(
      Renderer& renderer, const Ps4VideoPresenterConfig& config = {});
  ~Ps4VideoPresenter() override;

  Ps4VideoPresenter(const Ps4VideoPresenter&) = delete;
  Ps4VideoPresenter& operator=(const Ps4VideoPresenter&) = delete;

  // --- dg::video::VideoFrameUploader --------------------------------------
  // Validates/converts the decoded frame and creates or updates the Renderer
  // RGBA8 movie texture. Counts uploads/failures; never throws.
  bool upload(const dg::video::VideoFrameView& frame,
              std::string* error = nullptr) override;
  // Releases the movie texture and resets video/pacer/timeline state (called
  // by VideoPlayer when the movie closes). Cumulative stats are kept.
  void onVideoClosed() override;

  // --- Video configuration -------------------------------------------------
  // Configures the frame pacer for `info` (fps / frameCount / duration) and
  // resets the presentation timeline. Does not allocate a texture: the first
  // upload after configure creates it.
  bool configureVideo(const dg::video::VideoInfo& info,
                      std::string* error = nullptr);
  bool isConfigured() const noexcept { return configured_; }

  // --- Presentation --------------------------------------------------------
  // Presents one display frame: beginFrame(clearColor), optional aspect-fit
  // movie quad (when a frame was uploaded and opacity > 0), optional overlay
  // callback, endFrame(). Returns false with *error set on failure; the
  // renderer is never left inside a frame on failure.
  bool present(const Ps4VideoPresenterRequest& request,
               const Ps4VideoOverlayCallback& overlay = {},
               std::string* error = nullptr);

  // Aspect-fit destination rectangle centered in surfaceWidth x surfaceHeight.
  static Rect fitRect(std::uint32_t contentWidth, std::uint32_t contentHeight,
                      std::uint32_t surfaceWidth,
                      std::uint32_t surfaceHeight) noexcept;

  // --- Accessors -----------------------------------------------------------
  Renderer* renderer() const noexcept { return renderer_; }
  const Ps4VideoPresenterConfig& config() const noexcept { return config_; }
  const dg::video::VideoInfo& videoInfo() const noexcept { return videoInfo_; }
  const dg::video::Ps4FramePacer& pacer() const noexcept { return pacer_; }
  const Ps4VideoPresenterStats& stats() const noexcept { return stats_; }
  const Ps4VideoPresentContext& lastContext() const noexcept { return lastContext_; }
  const dg::video::Ps4FrameStep& lastStep() const noexcept { return lastStep_; }
  const std::string& lastError() const noexcept { return lastError_; }

  bool hasFrame() const noexcept { return hasFrame_; }
  TextureId textureId() const noexcept { return texture_; }
  std::uint32_t textureWidth() const noexcept { return textureWidth_; }
  std::uint32_t textureHeight() const noexcept { return textureHeight_; }
  std::uint32_t lastUploadedFrameIndex() const noexcept { return lastFrameIndex_; }
  double lastUploadedMediaTimeSeconds() const noexcept {
    return lastUploadedMediaTime_;
  }
  double masterTimeSeconds() const noexcept { return masterTime_; }
  double localTimeSeconds() const noexcept { return lastLocalTime_; }
  std::int64_t lap() const noexcept { return lap_; }

  // Deterministic text report (config, video, texture, timeline, pacing and
  // presentation counters, single VideoOut ownership).
  std::string makeReport() const;

 private:
  bool ensureMoviePipeline(std::string* error);
  bool fail(std::string* error, const std::string& message);

  Renderer* renderer_ = nullptr;
  Ps4VideoPresenterConfig config_{};

  dg::video::VideoInfo videoInfo_{};
  bool configured_ = false;
  dg::video::Ps4FramePacer pacer_{};

  PipelineId moviePipeline_ = kInvalidPipeline;
  TextureId texture_ = kInvalidTexture;
  std::uint32_t textureWidth_ = 0;
  std::uint32_t textureHeight_ = 0;
  bool hasFrame_ = false;
  std::uint32_t lastFrameIndex_ = 0;
  double lastUploadedMediaTime_ = 0.0;
  std::vector<std::uint8_t> rgbaScratch_;

  // Presentation timeline.
  double masterTime_ = 0.0;       // absolute epoch seconds
  double lastLocalTime_ = 0.0;    // clip-local seconds
  std::int64_t lap_ = 0;
  bool hasTimelineSample_ = false;

  dg::video::Ps4FrameStep lastStep_{};
  Ps4VideoPresentContext lastContext_{};
  Ps4VideoPresenterStats stats_{};
  std::string lastError_;
};

}  // namespace dg::render::ps4
