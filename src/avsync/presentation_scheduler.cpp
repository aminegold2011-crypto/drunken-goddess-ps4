#include "avsync/presentation_scheduler.h"

#include <cmath>
#include <iomanip>
#include <sstream>
#include <utility>

namespace dg::avsync {

const char* schedulerStateName(SchedulerState state) noexcept {
  switch (state) {
    case SchedulerState::Paused:
      return "paused";
    case SchedulerState::Playing:
      return "playing";
    case SchedulerState::Ended:
      return "ended";
  }
  return "unknown";
}

// Uploader handed to dg::video::VideoPlayer. It stages the frame view (calls
// the optional stage callback), forwards to the caller's sink (if any), then
// reports the outcome through the optional upload callback.
class PresentationScheduler::FrameSink final
    : public dg::video::VideoFrameUploader {
 public:
  explicit FrameSink(PresentationScheduler& owner) noexcept : owner_(&owner) {}

  void setTarget(dg::video::VideoFrameUploader* target) noexcept {
    target_ = target;
  }
  dg::video::VideoFrameUploader* target() const noexcept { return target_; }

  bool upload(const dg::video::VideoFrameView& frame,
              std::string* error) override {
    PresentationScheduler& s = *owner_;
    ++s.stats_.framesStaged;
    const uint64_t serial = ++s.stagedSerial_;

    StagedFrame staged;
    staged.width = frame.width;
    staged.height = frame.height;
    staged.stride = frame.stride;
    staged.format = frame.format;
    staged.data = frame.data;
    staged.sizeBytes = frame.sizeBytes;
    staged.frameIndex = frame.frameIndex;
    staged.frameTimestampSeconds = frame.frameTimestampSeconds;
    staged.mediaTimeSeconds = frame.mediaTimeSeconds;
    staged.presentationSeconds = s.clock_.presentationTimeSeconds();
    staged.presentationSerial = serial;

    if (error != nullptr) {
      error->clear();
    }

    bool ok = false;
    bool stagingRejected = false;
    std::string failure;

    bool stageAccepted = true;
    if (s.stageCallback_) {
      std::string stageError;
      stageAccepted = s.stageCallback_(staged, &stageError);
      if (!stageAccepted) {
        stagingRejected = true;
        failure = stageError.empty() ? std::string("frame rejected by staging callback")
                                     : stageError;
      }
    }

    if (stageAccepted) {
      if (target_ == nullptr) {
        ok = true;  // callback-only consumer
      } else {
        std::string sinkError;
        if (target_->upload(frame, &sinkError)) {
          ok = true;
        } else {
          failure = sinkError.empty() ? std::string("frame sink rejected upload")
                                      : sinkError;
        }
      }
    }

    if (ok) {
      ++s.stats_.framesUploaded;
    } else {
      ++s.stats_.uploadFailures;
      if (stagingRejected) {
        ++s.stats_.stagingRejected;
      }
      if (error != nullptr) {
        *error = failure;
      }
    }

    if (s.uploadCallback_) {
      FrameUploadResult result;
      result.frame = staged;
      result.frame.data = nullptr;  // pixel storage is owned by the player
      result.ok = ok;
      result.stagingRejected = stagingRejected;
      result.error = failure;
      result.presentationSeconds = s.clock_.presentationTimeSeconds();
      result.audioLocked = s.clock_.audioLocked();
      s.uploadCallback_(result);
    }
    return ok;
  }

  void onVideoClosed() override {
    if (target_ != nullptr) {
      target_->onVideoClosed();
    }
  }

 private:
  PresentationScheduler* owner_ = nullptr;
  dg::video::VideoFrameUploader* target_ = nullptr;
};

PresentationScheduler::PresentationScheduler(const SchedulerConfig& config,
                                             PlatformTimer* timer)
    : config_(config),
      clock_(config_.clock, timer),
      bridge_(&clock_, config_.useAudioMaster),
      frameSink_(std::make_unique<FrameSink>(*this)) {
  if (!config_.useAudioMaster) {
    clock_.setAudioAvailable(false);
  }
  state_ = SchedulerState::Paused;
  lastSimPresentationSeconds_ = clock_.snapshot().presentationSeconds;
}

PresentationScheduler::~PresentationScheduler() {
  // Player destruction closes the source and notifies the sink target.
  player_.close();
  frameSink_->setTarget(nullptr);
}

void PresentationScheduler::onSamplesRendered(uint64_t frames) noexcept {
  clock_.onSamplesRendered(frames);
}

void PresentationScheduler::notifyUnderrun(uint64_t missingFrames) noexcept {
  clock_.notifyUnderrun(missingFrames);
}

void PresentationScheduler::setStageCallback(FrameStageCallback callback) {
  stageCallback_ = std::move(callback);
}

void PresentationScheduler::setUploadCallback(FrameUploadCallback callback) {
  uploadCallback_ = std::move(callback);
}

bool PresentationScheduler::openVideoImpl(
    std::unique_ptr<dg::video::VideoSource> source, const std::string& uri,
    const dg::video::PlaybackOptions& options,
    dg::video::VideoFrameUploader* sink, std::string* error) {
  if (!source) {
    if (error != nullptr) {
      *error = "openVideo failed: source is null";
    }
    return false;
  }

  // Close any previously open video before retargeting the sink so the old
  // sink receives onVideoClosed() while it is still the active target.
  if (player_.isOpen()) {
    closeVideo();
  }

  // A new video always starts from a clean, paused master epoch at t=0.
  clock_.reset(0.0);
  frameSink_->setTarget(sink);
  bridge_.setEnabled(config_.useAudioMaster);

  std::string openError;
  if (!player_.open(std::move(source), uri, options, frameSink_.get(), &bridge_,
                    &openError)) {
    // player.open() already closed any previously open video (notifying the
    // previous sink target via onVideoClosed).
    frameSink_->setTarget(nullptr);
    if (error != nullptr) {
      *error = openError;
    }
    state_ = SchedulerState::Paused;
    lastSimPresentationSeconds_ = clock_.snapshot().presentationSeconds;
    return false;
  }

  // player.open() called bridge_.onSeek(0) -> clock_.seek(0) while paused.
  clock_.setPlaybackRate(options.playbackRate);
  lastSimPresentationSeconds_ = clock_.snapshot().presentationSeconds;
  state_ = SchedulerState::Paused;
  if (options.autoplay) {
    play();
  }
  return true;
}

bool PresentationScheduler::openVideo(
    std::unique_ptr<dg::video::VideoSource> source, const std::string& uri,
    const dg::video::PlaybackOptions& options,
    dg::video::VideoFrameUploader* sink, std::string* error) {
  return openVideoImpl(std::move(source), uri, options, sink, error);
}

bool PresentationScheduler::openVideo(
    std::unique_ptr<dg::video::VideoSource> source, const std::string& uri,
    dg::video::VideoFrameUploader* sink, std::string* error) {
  return openVideoImpl(std::move(source), uri, config_.video, sink, error);
}

void PresentationScheduler::closeVideo() {
  if (player_.isOpen()) {
    player_.close();  // forwards onVideoClosed to the sink target
  }
  frameSink_->setTarget(nullptr);
  if (state_ == SchedulerState::Ended) {
    state_ = SchedulerState::Paused;
  } else {
    state_ = clock_.isRunning() ? SchedulerState::Playing
                                : SchedulerState::Paused;
  }
}

bool PresentationScheduler::hasVideo() const noexcept { return player_.isOpen(); }

void PresentationScheduler::play() {
  if (clock_.isRunning()) {
    // Clock already running: only make sure the player follows it.
    if (player_.isOpen() && !player_.isPlaying()) {
      const bool wasEnded =
          player_.state() == dg::video::PlaybackState::Ended;
      player_.play();  // Ended -> restart at 0 and notify clock via onSeek(0)
      if (wasEnded) {
        lastSimPresentationSeconds_ = clock_.snapshot().presentationSeconds;
      }
    }
    state_ = SchedulerState::Playing;
    return;
  }

  ++stats_.plays;
  if (player_.isOpen()) {
    if (player_.state() == dg::video::PlaybackState::Ended) {
      // Replays from t=0; d11 calls audioClock->onSeek(0) -> clock_.seek(0).
      player_.play();
    } else if (!player_.isPlaying()) {
      player_.play();
    }
  }
  lastSimPresentationSeconds_ = clock_.snapshot().presentationSeconds;
  clock_.play();
  state_ = SchedulerState::Playing;
}

void PresentationScheduler::pause() {
  const bool wasRunning = clock_.isRunning();
  if (player_.isOpen()) {
    player_.pause();
  }
  if (wasRunning) {
    clock_.pause();
    ++stats_.pauses;
  }
  if (state_ != SchedulerState::Ended) {
    state_ = SchedulerState::Paused;
  }
}

bool PresentationScheduler::seek(double mediaSeconds) {
  if (!std::isfinite(mediaSeconds)) {
    return false;
  }
  if (player_.isOpen()) {
    // Player clamps to [0, duration] and calls bridge_.onSeek(clamped), which
    // opens a new clock epoch at the clamped position (preserving running).
    if (!player_.seek(mediaSeconds)) {
      return false;
    }
  } else {
    const double clamped = mediaSeconds > 0.0 ? mediaSeconds : 0.0;
    clock_.seek(clamped);
  }
  lastSimPresentationSeconds_ = clock_.snapshot().presentationSeconds;
  if (state_ == SchedulerState::Ended) {
    state_ = SchedulerState::Paused;
  }
  ++stats_.seeks;
  return true;
}

void PresentationScheduler::reset(double mediaSeconds) {
  double target = 0.0;
  if (std::isfinite(mediaSeconds) && mediaSeconds > 0.0) {
    target = mediaSeconds;
  }
  clock_.reset(target);
  if (player_.isOpen()) {
    player_.pause();
    // Seeks the player (clamped) and notifies the bridge, then re-reset the
    // clock at the clamped position so clock stats stay at their reset state.
    player_.seek(target);
    clock_.reset(player_.positionSeconds());
  }
  stats_ = SchedulerStats{};
  lastTick_ = SchedulerTickReport{};
  tickIndex_ = 0;
  stagedSerial_ = 0;  // first staged frame of the new session gets serial 1
  lastSimPresentationSeconds_ = clock_.snapshot().presentationSeconds;
  state_ = SchedulerState::Paused;
}

void PresentationScheduler::setAudioAvailable(bool available) {
  clock_.setAudioAvailable(available);
}

bool PresentationScheduler::setPlaybackRate(double rate) noexcept {
  if (!(rate > 0.0) || !std::isfinite(rate)) {
    return false;
  }
  clock_.setPlaybackRate(rate);
  if (player_.isOpen()) {
    return player_.setPlaybackRate(rate);
  }
  return true;
}

void PresentationScheduler::setLooping(bool enabled) noexcept {
  if (player_.isOpen()) {
    player_.setLooping(enabled);
  }
}

void PresentationScheduler::setLoopCount(int loopCount) noexcept {
  if (player_.isOpen()) {
    player_.setLoopCount(loopCount);
  }
}

SchedulerTickReport PresentationScheduler::tick() {
  SchedulerTickReport report;
  ++tickIndex_;
  ++stats_.ticks;
  report.tick = tickIndex_;

  // 1. Master clock update (drift correction, stall/underrun fallback).
  const ClockSnapshot& cs = clock_.update();
  report.running = cs.running;
  report.master = cs.master;
  report.presentationSeconds = cs.presentationSeconds;
  report.audioSeconds = cs.audioSeconds;
  report.driftSeconds = cs.driftSeconds;
  report.effectiveRate = cs.effectiveRate;
  report.audioStalled = cs.audioStalled;
  report.underrun = cs.underrunActive;
  if (cs.running) {
    ++stats_.runningTicks;
  } else {
    ++stats_.pausedTicks;
  }
  if (cs.audioStalled) {
    ++stats_.stalledTicks;
  }
  if (cs.underrunActive) {
    ++stats_.underrunTicks;
  }

  // 2. Presentation-time delta fed to the fixed-step game loop.
  double simDelta = 0.0;
  if (cs.running) {
    simDelta = cs.presentationSeconds - lastSimPresentationSeconds_;
    if (!(simDelta > 0.0) || !std::isfinite(simDelta)) {
      simDelta = 0.0;
    }
  }
  lastSimPresentationSeconds_ = cs.presentationSeconds;

  // 3. Video frame selection + staging/upload (before simulation render so
  //    state render calls see the frame uploaded this tick).
  if (player_.isOpen()) {
    report.videoOpen = true;
    const double playerDt = cs.running ? cs.realDeltaSeconds : 0.0;
    report.video = player_.update(playerDt);
    if (report.video.looped) {
      stats_.videoLoops +=
          report.video.loopsCrossed > 0 ? report.video.loopsCrossed : 1u;
    }
    if (report.video.ended &&
        player_.state() == dg::video::PlaybackState::Ended) {
      report.videoEnded = true;
      if (state_ != SchedulerState::Ended) {
        state_ = SchedulerState::Ended;
        ++stats_.videoEnds;
      }
      if (clock_.isRunning()) {
        clock_.pause();
        report.pausedByVideoEnd = true;
        report.running = false;
        report.master = ClockMaster::Paused;
        report.audioStalled = false;
        report.underrun = false;
        report.effectiveRate = 0.0;
      }
    }
  }
  report.presentationDeltaSeconds = simDelta;

  // 4. d08 fixed-step simulation + interpolated render.
  if (gameLoop_ != nullptr) {
    report.hasGameLoop = true;
    if (simDelta > 0.0) {
      const dg::core::AdvanceResult advanced = gameLoop_->advance(simDelta);
      report.simTicksRun = advanced.ticks_run;
      report.simDroppedSteps = advanced.dropped_steps;
      report.interpolationAlpha = advanced.interpolation_alpha;
      report.simRendered = advanced.rendered;
      stats_.simTicksRun += advanced.ticks_run;
      stats_.simTicksDropped += advanced.dropped_steps;
    } else {
      report.interpolationAlpha = gameLoop_->interpolation_alpha();
    }
  }

  lastTick_ = report;
  return report;
}

std::string PresentationScheduler::makeReport() const {
  const ClockSnapshot& cs = clock_.snapshot();
  const ClockStats& cstats = clock_.stats();
  const dg::video::PlaybackStats& vstats = player_.stats();
  std::ostringstream out;
  out << std::fixed << std::setprecision(6);
  out << "PresentationScheduler report\n";
  out << "state=" << schedulerStateName(state_) << "\n";
  out << "ticks=" << stats_.ticks << "\n";
  out << "clock.master=" << clockMasterName(cs.master) << "\n";
  out << "clock.running=" << (cs.running ? "true" : "false") << "\n";
  out << "clock.audio_available=" << (cs.audioAvailable ? "true" : "false") << "\n";
  out << "clock.audio_stalled=" << (cs.audioStalled ? "true" : "false") << "\n";
  out << "clock.underrun_active=" << (cs.underrunActive ? "true" : "false") << "\n";
  out << "clock.presentation_s=" << cs.presentationSeconds << "\n";
  out << "clock.audio_s=" << cs.audioSeconds << "\n";
  out << "clock.platform_expected_s=" << cs.platformExpectedSeconds << "\n";
  out << "clock.drift_s=" << cs.driftSeconds << "\n";
  out << "clock.drift_ppm=" << cs.driftPpm << "\n";
  out << "clock.residual_s=" << cs.residualSeconds << "\n";
  out << "clock.slew_rate=" << cs.slewRate << "\n";
  out << "clock.effective_rate=" << cs.effectiveRate << "\n";
  out << "clock.rendered_frames=" << cs.renderedFrames << "\n";
  out << "clock.total_rendered_frames=" << cs.totalRenderedFrames << "\n";
  out << "clock.updates=" << cstats.updates << "\n";
  out << "clock.audio_driven_updates=" << cstats.audioDrivenUpdates << "\n";
  out << "clock.platform_fallback_updates=" << cstats.platformFallbackUpdates << "\n";
  out << "clock.stall_fallbacks=" << cstats.stallFallbacks << "\n";
  out << "clock.underruns=" << cstats.underruns << "\n";
  out << "clock.underrun_frames=" << cstats.underrunFrames << "\n";
  out << "clock.hard_resyncs=" << cstats.hardResyncs << "\n";
  out << "clock.seeks=" << cstats.seeks << "\n";
  out << "clock.pauses=" << cstats.pauses << "\n";
  out << "clock.resumes=" << cstats.resumes << "\n";
  out << "clock.max_abs_drift_s=" << cstats.maxAbsDriftSeconds << "\n";
  out << "clock.max_abs_residual_s=" << cstats.maxAbsResidualSeconds << "\n";
  out << "clock.max_abs_slew_rate=" << cstats.maxAbsSlewRate << "\n";
  out << "scheduler.running_ticks=" << stats_.runningTicks << "\n";
  out << "scheduler.paused_ticks=" << stats_.pausedTicks << "\n";
  out << "scheduler.stalled_ticks=" << stats_.stalledTicks << "\n";
  out << "scheduler.underrun_ticks=" << stats_.underrunTicks << "\n";
  out << "scheduler.frames_staged=" << stats_.framesStaged << "\n";
  out << "scheduler.frames_uploaded=" << stats_.framesUploaded << "\n";
  out << "scheduler.upload_failures=" << stats_.uploadFailures << "\n";
  out << "scheduler.staging_rejected=" << stats_.stagingRejected << "\n";
  out << "scheduler.video_loops=" << stats_.videoLoops << "\n";
  out << "scheduler.video_ends=" << stats_.videoEnds << "\n";
  out << "scheduler.seeks=" << stats_.seeks << "\n";
  out << "scheduler.plays=" << stats_.plays << "\n";
  out << "scheduler.pauses=" << stats_.pauses << "\n";
  out << "scheduler.sim_ticks_run=" << stats_.simTicksRun << "\n";
  out << "scheduler.sim_ticks_dropped=" << stats_.simTicksDropped << "\n";
  out << "video.open=" << (player_.isOpen() ? "true" : "false") << "\n";
  if (player_.isOpen()) {
    out << "video.state=" << dg::video::playbackStateName(player_.state()) << "\n";
    out << "video.position_s=" << player_.positionSeconds() << "\n";
    out << "video.current_frame="
        << (player_.currentFrameIndex() == dg::video::VideoPlayer::kInvalidFrame
                ? std::string("none")
                : std::to_string(player_.currentFrameIndex()))
        << "\n";
    out << "video.updates=" << vstats.updates << "\n";
    out << "video.frames_presented=" << vstats.framesPresented << "\n";
    out << "video.frames_dropped=" << vstats.framesDropped << "\n";
    out << "video.upload_failures=" << vstats.uploadFailures << "\n";
    out << "video.decode_failures=" << vstats.decodeFailures << "\n";
    out << "video.loops=" << vstats.loops << "\n";
    out << "video.audio_driven_updates=" << vstats.audioDrivenUpdates << "\n";
    out << "video.wall_driven_updates=" << vstats.wallDrivenUpdates << "\n";
    out << "video.audio_fallback_updates=" << vstats.audioFallbackUpdates << "\n";
    out << "video.audio_stall_fallbacks=" << vstats.audioStallFallbacks << "\n";
    out << "video.max_audio_drift_s=" << vstats.maxAudioDriftSeconds << "\n";
  }
  return out.str();
}

}  // namespace dg::avsync
