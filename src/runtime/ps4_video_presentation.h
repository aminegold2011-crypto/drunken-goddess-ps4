// Runtime bridge between r21's VideoService and the unified PS4 video
// presenter (task s10).
//
// VideoService stays the authority for movie catalog/path resolution, decode
// source selection, fades and playback state; Ps4VideoPresenter is the sole
// frame uploader and the renderer-side presenter. This bridge turns the
// service's per-update result into a Ps4VideoPresenterRequest so the pacer and
// overlay see the same clip-local position, loop crossings, seek events,
// end-of-stream hold and audio master clock that drove the d11 VideoPlayer.
//
// Ownership: the Renderer owns the single VideoOut handle/flip queue (through
// the GNM device); neither the service nor this bridge opens VideoOut.
#pragma once

#include <cstdint>
#include <string>
#include <string_view>

#include "render/ps4/ps4_video_presenter.h"
#include "runtime/video_service.h"

namespace dg::runtime {

struct Ps4VideoPresentationConfig {
  dg::video::Ps4AudioOutClockConfig ps4AudioConfig{};
  dg::video::PlaybackOptions defaultPlayback{};
};

// Builds a VideoServiceConfig wired for the PS4 presentation path:
//   * backend    = VideoBackendKind::Ps4Decode (s05 decode hook / FFmpeg)
//   * uploader   = &presenter (overrides any renderer-owned uploader; the
//                  presenter uploads into the Renderer texture)
//   * audioSync  = AudioSyncMode::Ps4AudioOutClock (s05 device timeline)
VideoServiceConfig makePs4VideoServiceConfig(
    dg::render::ps4::Ps4VideoPresenter& presenter,
    const Ps4VideoPresentationConfig& config = {});

struct Ps4VideoPresentationTick {
  bool active = false;
  bool ok = false;
  VideoServiceUpdateResult service{};
  dg::render::ps4::Ps4VideoPresenterRequest request{};
  dg::render::ps4::Ps4VideoPresentContext context{};
  std::string error;
};

class Ps4VideoPresentation {
 public:
  Ps4VideoPresentation(VideoService& service,
                       dg::render::ps4::Ps4VideoPresenter& presenter);

  Ps4VideoPresentation(const Ps4VideoPresentation&) = delete;
  Ps4VideoPresentation& operator=(const Ps4VideoPresentation&) = delete;

  // Configures the presenter's pacer for the service's currently loaded video
  // (after VideoService::preload succeeds). Safe to call repeatedly.
  bool syncVideo(std::string* error = nullptr);

  // Convenience wrappers: preload through the service and sync the presenter.
  bool preload(std::string_view movieKey,
               const dg::video::PlaybackOptions& options,
               std::string* error = nullptr);
  bool preload(std::string_view movieKey, std::string* error = nullptr);

  // Runs one display tick: advances VideoService by deltaSeconds (which may
  // upload a decoded frame into the presenter), derives the presenter request,
  // then presents the movie + overlay through the Renderer. Returns the tick
  // result; ok is false when configuring or presenting failed.
  Ps4VideoPresentationTick tick(
      double deltaSeconds,
      const dg::render::ps4::Ps4VideoOverlayCallback& overlay = {});

  std::uint64_t ticks() const noexcept { return ticks_; }
  std::uint64_t presentedTicks() const noexcept { return presentedTicks_; }
  std::uint64_t overlayTicks() const noexcept { return overlayTicks_; }
  std::uint64_t observedSeeks() const noexcept { return observedSeeks_; }
  bool configuredForService() const noexcept { return configuredForService_; }

  std::string makeReport() const;

 private:
  static bool sameVideo(const dg::video::VideoInfo& a,
                        const dg::video::VideoInfo& b) noexcept;

  VideoService* service_ = nullptr;
  dg::render::ps4::Ps4VideoPresenter* presenter_ = nullptr;
  bool configuredForService_ = false;
  std::uint64_t observedSeeks_ = 0;
  VideoServiceState previousState_ = VideoServiceState::Idle;
  std::uint64_t ticks_ = 0;
  std::uint64_t presentedTicks_ = 0;
  std::uint64_t overlayTicks_ = 0;
};

}  // namespace dg::runtime
