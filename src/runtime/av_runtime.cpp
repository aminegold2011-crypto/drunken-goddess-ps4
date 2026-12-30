// A/V presentation scheduler runtime integration (task r25).
//
// Single-clock sequencing over dg::avsync::PresentationScheduler (r09) and
// dg::runtime::VideoService (r21). See runtime/av_runtime.h for the contract.
#include "runtime/av_runtime.h"

#include <cmath>
#include <iomanip>
#include <sstream>
#include <utility>

namespace dg::runtime {
namespace {

bool isPositiveFinite(double value) {
  return std::isfinite(value) && value > 0.0;
}

dg::avsync::SchedulerConfig makeSchedulerConfig(const AvRuntimeConfig& config) {
  dg::avsync::SchedulerConfig schedulerConfig;
  schedulerConfig.clock = config.clock;
  schedulerConfig.useAudioMaster = config.useAudioMaster;
  // The scheduler's own player is intentionally left closed; AvRuntime drives
  // VideoService for video and ticks the GameLoop itself after the video update.
  return schedulerConfig;
}

VideoServiceConfig makeVideoConfig(const VideoServiceConfig& input,
                                   dg::video::AudioClock* clock) {
  VideoServiceConfig out = input;
  out.audioSync = AudioSyncMode::External;
  out.externalAudioClock = clock;
  out.advanceAudioMasterInUpdate = false;
  return out;
}

uint64_t addSaturating(uint64_t a, uint64_t b) noexcept {
  return (b > 0 && a > UINT64_MAX - b) ? UINT64_MAX : a + b;
}

}  // namespace

// ---------------------------------------------------------------------------
// SchedulerExternalAudioClock
// ---------------------------------------------------------------------------
SchedulerExternalAudioClock::SchedulerExternalAudioClock(
    dg::avsync::AudioMasterClock* clock) noexcept
    : clock_(clock) {}

bool SchedulerExternalAudioClock::available() const {
  return clock_ != nullptr && clock_->audioAvailable();
}

bool SchedulerExternalAudioClock::isPlaying() const {
  return available() && clock_->isRunning();
}

double SchedulerExternalAudioClock::mediaTimeSeconds() const {
  return clock_ != nullptr ? clock_->presentationTimeSeconds() : 0.0;
}

void SchedulerExternalAudioClock::onSeek(double mediaSeconds) {
  ++seekRequests_;
  lastSeekSeconds_ = mediaSeconds;
  if (forwardSeeks_ && clock_ != nullptr) {
    ++forwardedSeeks_;
    clock_->seek(mediaSeconds);
  }
}

// ---------------------------------------------------------------------------
// AvRuntime construction
// ---------------------------------------------------------------------------
AvRuntime::AvRuntime(AvRuntimeConfig config)
    : config_(std::move(config)),
      scheduler_(makeSchedulerConfig(config_), config_.timer),
      externalClock_(&scheduler_.clock()),
      audioPump_(config_.mixer, &scheduler_),
      video_(makeVideoConfig(config_.video, &externalClock_)),
      gameLoop_(config_.gameLoop),
      audioAvailable_(config_.audioAvailable) {
  applyAudioAvailability();
}

AvRuntime::~AvRuntime() = default;

void AvRuntime::applyAudioAvailability() {
  // A loaded movie without an audio track forces the platform timeline; with
  // no movie (Idle) the runtime audio-output availability applies directly so
  // an audio-only timeline can keep using the master clock.
  const bool movieIsSilent = video_.isActive() && !video_.hasAudioTrack();
  const bool effective = config_.useAudioMaster && audioAvailable_ && !movieIsSilent;
  scheduler_.setAudioAvailable(effective);
  (void)video_.setAudioAvailable(audioAvailable_);
}

// ---------------------------------------------------------------------------
// Catalog shortcuts
// ---------------------------------------------------------------------------
bool AvRuntime::loadManifest(const std::string& manifestPath,
                             ManifestValidationReport* report,
                             std::string* error) {
  return video_.loadManifest(manifestPath, report, error);
}

void AvRuntime::setCatalog(MovieCatalog catalog) {
  // VideoService::setCatalog() stops any active movie; keep the master clock
  // in sync with that stop before replacing the catalog.
  if (video_.isActive() && scheduler_.isRunning()) {
    scheduler_.pause();
    ++stats_.pausedClockOnStop;
  }
  video_.setCatalog(std::move(catalog));
  applyAudioAvailability();
}

// ---------------------------------------------------------------------------
// Movie lifecycle / transport
// ---------------------------------------------------------------------------
bool AvRuntime::preloadMovie(std::string_view key,
                             const dg::video::PlaybackOptions& options,
                             std::string* error) {
  ++stats_.preloads;
  if (scheduler_.isRunning()) {
    scheduler_.pause();
  }

  // The d11 open() calls audioClock->onSeek(0); suppress it because the
  // scheduler epoch is reset explicitly below (avoids transient clock seeks).
  externalClock_.setSeekForwarding(false);
  std::string preloadError;
  const bool ok = video_.preload(key, options, &preloadError);
  externalClock_.setSeekForwarding(true);

  if (!ok) {
    ++stats_.preloadFailures;
    scheduler_.reset(0.0);
    applyAudioAvailability();
    if (error != nullptr) {
      *error = preloadError;
    }
    return false;
  }

  // A new movie starts a fresh paused session epoch at t=0 (clears scheduler
  // and clock stats, including the suppressed open-time seek).
  scheduler_.reset(0.0);
  scheduler_.setPlaybackRate(options.playbackRate);
  applyAudioAvailability();
  if (error != nullptr) {
    error->clear();
  }
  return true;
}

bool AvRuntime::preloadMovie(std::string_view key, std::string* error) {
  return preloadMovie(key, config_.video.defaultPlayback, error);
}

bool AvRuntime::play(double fadeInSeconds) {
  // VideoService::play first: from Ended it restarts at t=0 and calls
  // externalClock.onSeek(0) while the clock is still paused, so the clock's
  // new epoch is at 0 before scheduler.play() anchors the simulation baseline.
  if (!video_.play(fadeInSeconds)) {
    return false;
  }
  scheduler_.play();
  ++stats_.plays;
  return true;
}

bool AvRuntime::pause() {
  const bool ok = video_.pause();
  if (scheduler_.isRunning()) {
    scheduler_.pause();
    ++stats_.pauses;
  }
  return ok;
}

bool AvRuntime::stop() {
  const bool ok = video_.stop();
  if (ok) {
    ++stats_.stops;
  }
  if (scheduler_.isRunning()) {
    scheduler_.pause();
    ++stats_.pausedClockOnStop;
  }
  applyAudioAvailability();
  return ok;
}

bool AvRuntime::fadeOut(double seconds, bool stopAfter) {
  const bool ok = video_.fadeOut(seconds, stopAfter);
  if (ok && !video_.isActive() && scheduler_.isRunning()) {
    // fadeOut(0, stopAfter=true) stops synchronously.
    scheduler_.pause();
    ++stats_.pausedClockOnStop;
    applyAudioAvailability();
  }
  return ok;
}

bool AvRuntime::seek(double seconds) {
  if (!std::isfinite(seconds)) {
    return false;
  }
  if (!video_.player().isOpen()) {
    const double target = seconds > 0.0 ? seconds : 0.0;
    scheduler_.seek(target);
    ++stats_.seeks;
    return true;
  }

  const double duration = video_.durationSeconds();
  double target = seconds;
  if (target < 0.0) {
    target = 0.0;
  } else if (target > duration) {
    target = duration;
  }

  // Move the player first with bridge seek forwarding suppressed; a failed
  // seek leaves the master clock untouched. Then move the scheduler epoch and
  // simulation baseline exactly once.
  externalClock_.setSeekForwarding(false);
  const bool ok = video_.seek(target);
  externalClock_.setSeekForwarding(true);
  if (!ok) {
    return false;
  }
  scheduler_.seek(target);
  ++stats_.seeks;
  return true;
}

void AvRuntime::reset() {
  if (video_.isActive()) {
    (void)video_.stop();
  }
  scheduler_.reset(0.0);
  stats_ = AvRuntimeStats{};
  lastFrame_ = AvFrameReport{};
  applyAudioAvailability();
}

bool AvRuntime::setLooping(bool enabled) { return video_.setLooping(enabled); }

bool AvRuntime::setLoopCount(int loopCount) {
  return video_.setLoopCount(loopCount);
}

bool AvRuntime::setPlaybackRate(double rate) {
  if (!isPositiveFinite(rate)) {
    return false;
  }
  if (!video_.setPlaybackRate(rate)) {
    return false;
  }
  scheduler_.setPlaybackRate(rate);
  return true;
}

bool AvRuntime::setAudioAvailable(bool available) {
  audioAvailable_ = available;
  const bool result = video_.setAudioAvailable(available);
  applyAudioAvailability();
  return result;
}

// ---------------------------------------------------------------------------
// Audio pump / inputs (audio-thread safe: pump and scheduler use atomics)
// ---------------------------------------------------------------------------
void AvRuntime::renderAudio(float* interleavedStereo, size_t frames) noexcept {
  if (frames == 0) {
    return;
  }
  audioPump_.render(interleavedStereo, frames);
}

void AvRuntime::onSamplesRendered(uint64_t frames) noexcept {
  if (frames == 0) {
    return;
  }
  scheduler_.onSamplesRendered(frames);
}

void AvRuntime::notifyUnderrun(uint64_t missingFrames) noexcept {
  scheduler_.notifyUnderrun(missingFrames);
}

void AvRuntime::audioRenderCallback(void* user, float* interleavedStereo,
                                    size_t frames) noexcept {
  if (user == nullptr) {
    return;
  }
  static_cast<AvRuntime*>(user)->renderAudio(interleavedStereo, frames);
}

// ---------------------------------------------------------------------------
// Presentation tick
// ---------------------------------------------------------------------------
AvFrameReport AvRuntime::tickFrame() {
  AvFrameReport report;
  ++stats_.frames;
  report.frame = stats_.frames;

  // 1. Master clock update through the r09 scheduler (no video/GameLoop
  //    attached to the scheduler; sim delta is captured here).
  const dg::avsync::SchedulerTickReport schedulerReport = scheduler_.tick();
  const dg::avsync::ClockSnapshot& clockSnapshot =
      scheduler_.clock().snapshot();
  report.clockRunning = schedulerReport.running;
  report.masterDuringTick = schedulerReport.master;
  report.presentationSeconds = schedulerReport.presentationSeconds;
  report.presentationDeltaSeconds = schedulerReport.presentationDeltaSeconds;
  report.audioSeconds = schedulerReport.audioSeconds;
  report.driftSeconds = schedulerReport.driftSeconds;
  report.effectiveRate = schedulerReport.effectiveRate;
  report.audioStalled = schedulerReport.audioStalled;
  report.underrun = schedulerReport.underrun;
  if (schedulerReport.running) {
    ++stats_.playingFrames;
  } else {
    ++stats_.pausedFrames;
  }
  if (schedulerReport.audioStalled) {
    ++stats_.stalledFrames;
  }
  if (schedulerReport.underrun) {
    ++stats_.underrunFrames;
  }

  // 2. Video update/upload against the clock updated above. Paused ticks pass
  //    0 so a seek-pending frame can still upload while time stays frozen.
  const double videoDt =
      schedulerReport.running ? clockSnapshot.realDeltaSeconds : 0.0;
  const VideoServiceUpdateResult videoReport = video_.update(videoDt);
  report.videoActive = videoReport.active;
  report.previousVideoState = videoReport.previousState;
  report.videoState = videoReport.state;
  report.videoFramePresented = videoReport.framePresented;
  report.videoEnded = videoReport.ended;
  report.stoppedAfterFadeOut = videoReport.stoppedAfterFadeOut;
  report.fadeInCompleted = videoReport.fadeInCompleted;
  report.fadeOutCompleted = videoReport.fadeOutCompleted;
  report.videoOpacity = videoReport.opacity;
  report.videoPositionSeconds = videoReport.positionSeconds;
  report.videoDurationSeconds = videoReport.durationSeconds;
  report.frameIndex = videoReport.frameIndex;
  report.textureId = videoReport.textureId;
  if (videoReport.framePresented) {
    ++stats_.videoFramesPresented;
  }
  if (videoReport.player.droppedFrames > 0) {
    stats_.videoFramesDropped = addSaturating(
        stats_.videoFramesDropped, videoReport.player.droppedFrames);
  }
  if (videoReport.player.uploadFailed) {
    ++stats_.videoUploadFailures;
  }
  if (videoReport.player.loopsCrossed > 0) {
    stats_.videoLoops = addSaturating(stats_.videoLoops,
                                      videoReport.player.loopsCrossed);
  }
  if (videoReport.ended) {
    ++stats_.videoEnds;
  }

  // 3. End/stop handling: the clock pauses with the video timeline.
  if (scheduler_.isRunning()) {
    if (videoReport.state == VideoServiceState::Ended) {
      scheduler_.pause();
      report.pausedClockForVideoEnd = true;
      ++stats_.pausedClockOnVideoEnd;
    } else if (!videoReport.active || videoReport.stoppedAfterFadeOut ||
               videoReport.state == VideoServiceState::Ready ||
               videoReport.state == VideoServiceState::Paused) {
      scheduler_.pause();
      report.pausedClockForStop = true;
      ++stats_.pausedClockOnStop;
      applyAudioAvailability();
    }
  }
  report.clockRunningAfter = scheduler_.isRunning();
  report.master = scheduler_.clock().snapshot().master;

  // 4. Fixed-step simulation after the video upload so state render calls see
  //    the frame presented this tick.
  report.hasGameLoop = gameLoop_ != nullptr;
  if (gameLoop_ != nullptr) {
    report.interpolationAlpha = gameLoop_->interpolation_alpha();
    if (schedulerReport.running &&
        schedulerReport.presentationDeltaSeconds > 0.0) {
      const dg::core::AdvanceResult advanced =
          gameLoop_->advance(schedulerReport.presentationDeltaSeconds);
      report.simTicksRun = advanced.ticks_run;
      report.simDroppedSteps = advanced.dropped_steps;
      report.simRendered = advanced.rendered;
      report.interpolationAlpha = advanced.interpolation_alpha;
      stats_.simTicksRun = addSaturating(stats_.simTicksRun,
                                         advanced.ticks_run);
      stats_.simTicksDropped = addSaturating(stats_.simTicksDropped,
                                             advanced.dropped_steps);
      if (advanced.rendered) {
        ++stats_.simFramesRendered;
      }
    }
  }

  lastFrame_ = report;
  return report;
}

// ---------------------------------------------------------------------------
// Diagnostics
// ---------------------------------------------------------------------------
std::string AvRuntime::makeReport() const {
  const dg::avsync::ClockSnapshot& clock = scheduler_.clock().snapshot();
  const VideoServiceStats& videoStats = video_.stats();
  std::ostringstream out;
  out << std::fixed << std::setprecision(6);
  out << "AvRuntime report\n";
  out << "frames=" << stats_.frames << "\n";
  out << "playing_frames=" << stats_.playingFrames << "\n";
  out << "paused_frames=" << stats_.pausedFrames << "\n";
  out << "stalled_frames=" << stats_.stalledFrames << "\n";
  out << "underrun_frames=" << stats_.underrunFrames << "\n";
  out << "preloads=" << stats_.preloads << "\n";
  out << "preload_failures=" << stats_.preloadFailures << "\n";
  out << "plays=" << stats_.plays << "\n";
  out << "pauses=" << stats_.pauses << "\n";
  out << "stops=" << stats_.stops << "\n";
  out << "seeks=" << stats_.seeks << "\n";
  out << "video_frames_presented=" << stats_.videoFramesPresented << "\n";
  out << "video_frames_dropped=" << stats_.videoFramesDropped << "\n";
  out << "video_upload_failures=" << stats_.videoUploadFailures << "\n";
  out << "video_loops=" << stats_.videoLoops << "\n";
  out << "video_ends=" << stats_.videoEnds << "\n";
  out << "paused_clock_on_video_end=" << stats_.pausedClockOnVideoEnd << "\n";
  out << "paused_clock_on_stop=" << stats_.pausedClockOnStop << "\n";
  out << "sim_ticks_run=" << stats_.simTicksRun << "\n";
  out << "sim_ticks_dropped=" << stats_.simTicksDropped << "\n";
  out << "sim_frames_rendered=" << stats_.simFramesRendered << "\n";
  out << "use_audio_master=" << (config_.useAudioMaster ? "true" : "false")
      << "\n";
  out << "audio_available=" << (audioAvailable_ ? "true" : "false") << "\n";
  out << "clock_audio_available="
      << (scheduler_.clock().audioAvailable() ? "true" : "false") << "\n";
  out << "clock_running=" << (scheduler_.isRunning() ? "true" : "false")
      << "\n";
  out << "clock_master=" << dg::avsync::clockMasterName(clock.master) << "\n";
  out << "audio_pump_callbacks=" << audioPump_.callbacks() << "\n";
  out << "audio_pump_frames=" << audioPump_.framesRendered() << "\n";
  out << "audio_pump_underruns=" << audioPump_.underrunReports() << "\n";
  out << "external_clock_available="
      << (externalClock_.available() ? "true" : "false") << "\n";
  out << "external_clock_playing="
      << (externalClock_.isPlaying() ? "true" : "false") << "\n";
  out << "external_clock_media_time=" << externalClock_.mediaTimeSeconds()
      << "\n";
  out << "external_clock_seek_requests=" << externalClock_.seekRequests()
      << "\n";
  out << "external_clock_forwarded_seeks=" << externalClock_.forwardedSeeks()
      << "\n";
  out << "video_state=" << videoServiceStateName(video_.state()) << "\n";
  out << "video_playing=" << (video_.isPlaying() ? "true" : "false") << "\n";
  out << "video_opacity=" << video_.opacity() << "\n";
  out << "video_position_s=" << video_.positionSeconds() << "\n";
  out << "video_duration_s=" << video_.durationSeconds() << "\n";
  out << "video_has_audio=" << (video_.hasAudioTrack() ? "true" : "false")
      << "\n";
  out << "video_audio_driven_updates=" << videoStats.audioDrivenUpdates
      << "\n";
  out << "video_wall_driven_updates=" << videoStats.wallDrivenUpdates << "\n";
  out << "video_audio_fallback_updates=" << videoStats.audioFallbackUpdates
      << "\n";
  out << "---- scheduler ----\n";
  out << scheduler_.makeReport();
  out << "---- video ----\n";
  out << video_.makeReport();
  return out.str();
}

}  // namespace dg::runtime
