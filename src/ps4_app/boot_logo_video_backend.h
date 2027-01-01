// Real decoded-video boot media backend for the shared runtime VideoService
// (task fix05).
//
// The headless boot slice (ConvertedBootMediaPlayer) only verifies the boot
// media metadata records and plays a deterministic timer when no payload is
// available. On the runtime path RuntimeEngine injects this backend so the
// notice-phase Fam clip (T_FAM_STANDBY_A_TYPEC_07) and the localized boot logo
// (T_PRERENDER_OP_EN/JP/SC) are actually resolved through the prepared movie
// catalog, opened by the PS4 decode backend (OpenH264) and stepped through
// VideoService::update(); elapsed/duration/Finished therefore come from real
// decoded playback, not from the inventory timer. Variant "FAM" selects the
// notice clip; "EN"/"JP"/"SC" select the localized logo movie.
#pragma once

#include <cstdint>
#include <functional>
#include <string>
#include <string_view>

#include "bootslice/boot_slice.h"

namespace dg::runtime {
class VideoService;
}

namespace dg::ps4app {

class VideoServiceBootLogoBackend final : public dg::bootslice::BootLogoVideoBackend {
 public:
  // Optional preload override (for example Ps4VideoPresentation::preload so
  // the unified presenter texture is configured before frame 0 is uploaded).
  // Empty -> service.preload(movieKey, options, error).
  using PreloadFn =
      std::function<bool(std::string_view movieKey, std::string* error)>;

  // Optional per-tick display hook. When set, update() calls this instead of
  // service.update(dt): the hook must advance the shared service AND present
  // the decoded frame (for example Ps4VideoPresentation::tick with a
  // boot-safe overlay), so the boot logo is actually visible while the
  // synchronous boot slice runs. Returns false + *error when advancing or
  // presenting failed.
  using TickFn =
      std::function<bool(double deltaSeconds, std::string* error)>;

  explicit VideoServiceBootLogoBackend(dg::runtime::VideoService& service,
                                       PreloadFn preload = {},
                                       TickFn tick = {});

  bool start(const std::string& variant, const std::string& uri,
             double fallback_duration_seconds, std::string* error) override;
  dg::gameplay::boot::BootMediaStatus update(double dt,
                                             double* elapsed_seconds,
                                             double* duration_seconds,
                                             std::string* error) override;
  void stop() override;

  const std::string& current_movie_key() const noexcept { return movie_key_; }
  bool active() const noexcept { return active_; }

 private:
  dg::runtime::VideoService* service_ = nullptr;
  PreloadFn preload_;
  TickFn tick_;
  std::string movie_key_;
  double fallback_duration_ = 0.0;
  std::uint64_t ends_at_start_ = 0;
  bool active_ = false;
};

}  // namespace dg::ps4app
