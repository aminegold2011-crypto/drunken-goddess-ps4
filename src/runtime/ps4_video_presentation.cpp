#include "ps4_video_presentation.h"

#include <sstream>

namespace dg::runtime {

VideoServiceConfig makePs4VideoServiceConfig(
    dg::render::ps4::Ps4VideoPresenter& presenter,
    const Ps4VideoPresentationConfig& config) {
  VideoServiceConfig serviceConfig;
  serviceConfig.backend = VideoBackendKind::Ps4Decode;
  serviceConfig.uploader = &presenter;
  serviceConfig.audioSync = AudioSyncMode::Ps4AudioOutClock;
  serviceConfig.ps4AudioConfig = config.ps4AudioConfig;
  serviceConfig.defaultPlayback = config.defaultPlayback;
  return serviceConfig;
}

Ps4VideoPresentation::Ps4VideoPresentation(
    VideoService& service, dg::render::ps4::Ps4VideoPresenter& presenter)
    : service_(&service),
      presenter_(&presenter),
      observedSeeks_(service.stats().seeks),
      previousState_(service.state()) {}

bool Ps4VideoPresentation::sameVideo(const dg::video::VideoInfo& a,
                                     const dg::video::VideoInfo& b) noexcept {
  return a.width == b.width && a.height == b.height && a.fps == b.fps &&
         a.frameCount == b.frameCount && a.format == b.format;
}

bool Ps4VideoPresentation::syncVideo(std::string* error) {
  if (!service_->isActive()) {
    configuredForService_ = false;
    return true;
  }
  if (!presenter_->configureVideo(service_->videoInfo(), error)) {
    configuredForService_ = false;
    return false;
  }
  configuredForService_ = true;
  previousState_ = service_->state();
  return true;
}

bool Ps4VideoPresentation::preload(
    std::string_view movieKey, const dg::video::PlaybackOptions& options,
    std::string* error) {
  if (!service_->preload(movieKey, options, error)) {
    configuredForService_ = false;
    return false;
  }
  return syncVideo(error);
}

bool Ps4VideoPresentation::preload(std::string_view movieKey,
                                   std::string* error) {
  if (!service_->preload(movieKey, error)) {
    configuredForService_ = false;
    return false;
  }
  return syncVideo(error);
}

Ps4VideoPresentationTick Ps4VideoPresentation::tick(
    double deltaSeconds,
    const dg::render::ps4::Ps4VideoOverlayCallback& overlay) {
  Ps4VideoPresentationTick out;
  ++ticks_;

  // Configure the presenter before updating when a new video became active
  // (e.g. VideoService::preload called directly rather than through preload()).
  if (service_->isActive() &&
      (!configuredForService_ || !presenter_->isConfigured() ||
       !sameVideo(service_->videoInfo(), presenter_->videoInfo()))) {
    std::string syncError;
    if (!syncVideo(&syncError)) {
      out.error = syncError;
      return out;
    }
  }

  out.service = service_->update(deltaSeconds);
  if (!service_->isActive()) {
    configuredForService_ = false;
  } else if (!configuredForService_) {
    std::string syncError;
    if (!syncVideo(&syncError)) {
      out.error = syncError;
      return out;
    }
  }
  out.active = service_->isActive();

  dg::render::ps4::Ps4VideoPresenterRequest request;
  request.deltaSeconds = deltaSeconds;
  const dg::video::PlaybackOptions& options = service_->playbackOptions();
  request.playbackRate = options.playbackRate;
  request.playing = service_->isPlaying();
  request.opacity = service_->opacity();
  const dg::video::PlaybackState playerState = service_->player().state();
  request.ended = out.service.ended ||
                  playerState == dg::video::PlaybackState::Ended ||
                  service_->state() == VideoServiceState::Ended;
  request.loopsCrossed = out.service.player.loopsCrossed;
  request.hasMediaTime = service_->isActive() && service_->player().isOpen();
  request.mediaTimeSeconds = service_->positionSeconds();

  // VideoService::stats().seeks is cumulative and increments in seek(); a
  // change since the previous tick is an explicit seek to the current position.
  const std::uint64_t seeks = service_->stats().seeks;
  if (service_->isActive() && seeks != observedSeeks_) {
    request.seekRequested = true;
    request.seekSeconds = request.mediaTimeSeconds;
    request.hasMediaTime = true;
    request.ended = false;
  }
  observedSeeks_ = seeks;

  // play() from Ended restarts the player epoch at t=0; reposition the pacer.
  if (configuredForService_ && previousState_ == VideoServiceState::Ended &&
      (service_->state() == VideoServiceState::Playing ||
       service_->state() == VideoServiceState::FadingIn)) {
    request.resetTimeline = true;
  }

  // Mirror the d11 player: only hand the presenter the audio master clock when
  // the player actually drove this update from audio. On wall fallback the
  // explicit clip-local position + loopsCrossed keep the pacer in step.
  if (out.service.player.clockSource == dg::video::ClockSource::Audio) {
    request.audioClock = service_->activeAudioClock();
  } else {
    request.audioClock = nullptr;
  }
  out.request = request;

  std::string presentError;
  const bool ok = presenter_->present(request, overlay, &presentError);
  out.context = presenter_->lastContext();
  out.ok = ok;
  out.error = presentError;

  if (ok) {
    ++presentedTicks_;
  }
  if (overlay) {
    ++overlayTicks_;
  }
  previousState_ = service_->state();
  return out;
}

std::string Ps4VideoPresentation::makeReport() const {
  std::ostringstream out;
  out << "ps4_video_presentation\n";
  out << "  ticks=" << ticks_ << " presented_ticks=" << presentedTicks_
      << " overlay_ticks=" << overlayTicks_
      << " configured_for_service=" << (configuredForService_ ? 1 : 0)
      << " observed_seeks=" << observedSeeks_ << "\n";
  out << "  service_state="
      << videoServiceStateName(service_->state())
      << " service_stats{preloads=" << service_->stats().preloads
      << " play_calls=" << service_->stats().playCalls
      << " pause_calls=" << service_->stats().pauseCalls
      << " stop_calls=" << service_->stats().stopCalls
      << " updates=" << service_->stats().updates
      << " frames_presented=" << service_->stats().framesPresented
      << " frames_dropped=" << service_->stats().framesDropped
      << " loops=" << service_->stats().loops
      << " ends=" << service_->stats().ends
      << " seeks=" << service_->stats().seeks
      << " upload_failures=" << service_->stats().uploadFailures << "}\n";
  out << presenter_->makeReport();
  return out.str();
}

}  // namespace dg::runtime
