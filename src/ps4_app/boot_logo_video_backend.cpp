#include "ps4_app/boot_logo_video_backend.h"

#include <utility>

#include "input/input_manager.hpp"
#include "runtime/video_service.h"

namespace dg::ps4app {

bool bootLogoSkipRequested(const dg::input::FrameState& state) {
  const dg::input::ActionState& confirm =
      state.action(dg::input::LogicalAction::Confirm);
  const dg::input::ActionState& cancel =
      state.action(dg::input::LogicalAction::Cancel);
  return confirm.just_pressed || cancel.just_pressed;
}

namespace {

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

// "Movie/Logo/T_PRERENDER_OP_EN.mp4" -> "T_PRERENDER_OP_EN.mp4" (catalog
// filename lookup key). Keeps any directory prefix out of the key.
std::string catalogKeyFromUri(const std::string& uri) {
  const std::size_t slash = uri.find_last_of('/');
  return slash == std::string::npos ? uri : uri.substr(slash + 1);
}

}  // namespace

VideoServiceBootLogoBackend::VideoServiceBootLogoBackend(
    dg::runtime::VideoService& service, PreloadFn preload, TickFn tick)
    : service_(&service),
      preload_(std::move(preload)),
      tick_(std::move(tick)) {}

bool VideoServiceBootLogoBackend::start(const std::string& variant,
                                        const std::string& uri,
                                        double fallback_duration_seconds,
                                        std::string* error) {
  active_ = false;
  movie_key_.clear();
  fallback_duration_ =
      fallback_duration_seconds > 0.0 ? fallback_duration_seconds : 0.0;
  if (service_ == nullptr) {
    setError(error, "boot logo backend: video service is null");
    return false;
  }
  if (!service_->hasCatalog()) {
    setError(error,
             "boot logo backend: shared video service has no prepared movie "
             "manifest loaded");
    return false;
  }
  const std::string key = catalogKeyFromUri(uri);
  if (key.empty()) {
    setError(error, "boot logo backend: empty logo uri");
    return false;
  }
  if (service_->catalog().find(key) == nullptr) {
    setError(error, "boot logo backend: logo movie '" + key +
                        "' is not in the prepared movie catalog");
    return false;
  }

  dg::video::PlaybackOptions options;
  options.loopCount = 0;  // boot logo plays once
  std::string preload_error;
  bool preloaded = false;
  if (preload_) {
    preloaded = preload_(key, &preload_error);
  } else {
    preloaded = service_->preload(key, options, &preload_error);
  }
  if (!preloaded) {
    if (preload_error.empty()) preload_error = service_->lastError();
    setError(error, "boot logo backend: preload '" + key + "' failed: " +
                        (preload_error.empty() ? std::string("decode open failed")
                                               : preload_error));
    return false;
  }
  // Baseline end counter before playback so a short logo that ends inside a
  // single update() tick is still observed by update().
  ends_at_start_ = service_->stats().ends;
  if (!service_->play(0.0)) {
    const std::string play_error = service_->lastError();
    setError(error, "boot logo backend: play '" + key + "' failed: " +
                        (play_error.empty() ? std::string("video play failed")
                                            : play_error));
    return false;
  }
  movie_key_ = key;
  active_ = true;
  (void)variant;
  return true;
}

dg::gameplay::boot::BootMediaStatus VideoServiceBootLogoBackend::update(
    double dt, double* elapsed_seconds, double* duration_seconds,
    std::string* error) {
  if (!active_ || service_ == nullptr) {
    setError(error, "boot logo backend: update without active playback");
    return dg::gameplay::boot::BootMediaStatus::Failed;
  }
  const double step = dt > 0.0 ? dt : 0.0;
  if (tick_) {
    // The presentation hook owns the per-tick service.update(dt) + present
    // step; never update the shared service twice for one logo tick.
    std::string tick_error;
    if (!tick_(step, &tick_error)) {
      setError(error, tick_error.empty()
                          ? "boot logo backend: present tick failed"
                          : tick_error);
      (void)service_->stop();
      active_ = false;
      return dg::gameplay::boot::BootMediaStatus::Failed;
    }
  } else {
    (void)service_->update(step);
  }
  double duration = service_->durationSeconds();
  if (!(duration > 0.0)) duration = fallback_duration_;
  if (elapsed_seconds != nullptr) *elapsed_seconds = service_->positionSeconds();
  if (duration_seconds != nullptr) *duration_seconds = duration;

  const dg::runtime::VideoServiceState state = service_->state();
  if (state == dg::runtime::VideoServiceState::Error) {
    std::string message = service_->lastError();
    if (message.empty()) message = "boot logo backend: video service error";
    setError(error, message);
    active_ = false;
    return dg::gameplay::boot::BootMediaStatus::Failed;
  }
  const bool ended =
      state == dg::runtime::VideoServiceState::Ended ||
      service_->player().state() == dg::video::PlaybackState::Ended ||
      service_->stats().ends > ends_at_start_;
  if (ended) {
    if (elapsed_seconds != nullptr && duration > 0.0) {
      *elapsed_seconds = duration;
    }
    // The boot slice does not call stop() after the logo finishes; release the
    // decoded frame/texture now so it cannot stay overlaid on the title screen.
    (void)service_->stop();
    active_ = false;
    return dg::gameplay::boot::BootMediaStatus::Finished;
  }
  return dg::gameplay::boot::BootMediaStatus::Playing;
}

void VideoServiceBootLogoBackend::stop() {
  if (active_ && service_ != nullptr) {
    (void)service_->stop();
  }
  active_ = false;
}

}  // namespace dg::ps4app
