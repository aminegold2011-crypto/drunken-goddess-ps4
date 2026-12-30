// Isolated host main-loop hook for r25 (see runtime/av_loop_adapter.h).
#include "runtime/av_loop_adapter.h"

#include <cmath>
#include <iomanip>
#include <sstream>
#include <utility>

namespace dg::runtime {

AvLoopAdapter::AvLoopAdapter(AvLoopAdapterConfig config) {
  if (config.deterministicTimer) {
    manualTimer_ = std::make_unique<dg::avsync::ManualPlatformTimer>(0.0);
    config.runtime.timer = manualTimer_.get();
  }
  ownedRuntime_ = std::make_unique<AvRuntime>(std::move(config.runtime));
  runtime_ = ownedRuntime_.get();
}

AvLoopAdapter::AvLoopAdapter(AvRuntime& runtime) noexcept
    : runtime_(&runtime) {}

AvLoopAdapter::~AvLoopAdapter() = default;

AvLoopFrame AvLoopAdapter::advanceFrame(double frameDeltaSeconds) {
  if (manualTimer_ != nullptr && std::isfinite(frameDeltaSeconds) &&
      frameDeltaSeconds > 0.0) {
    manualTimer_->advance(frameDeltaSeconds);
  }

  const AvFrameReport report = runtime_->tickFrame();
  AvLoopFrame frame;
  frame.frame = report.frame;
  frame.clockRunning = report.clockRunning;
  frame.clockRunningAfter = report.clockRunningAfter;
  frame.clockMaster = dg::avsync::clockMasterName(report.master);
  frame.presentationSeconds = report.presentationSeconds;
  frame.presentationDeltaSeconds = report.presentationDeltaSeconds;
  frame.audioSeconds = report.audioSeconds;
  frame.driftSeconds = report.driftSeconds;
  frame.effectiveRate = report.effectiveRate;
  frame.audioStalled = report.audioStalled;
  frame.underrun = report.underrun;

  frame.videoActive = report.videoActive;
  frame.videoState = videoServiceStateName(report.videoState);
  frame.videoFramePresented = report.videoFramePresented;
  frame.videoEnded = report.videoEnded;
  frame.stoppedAfterFadeOut = report.stoppedAfterFadeOut;
  frame.videoOpacity = report.videoOpacity;
  frame.videoPositionSeconds = report.videoPositionSeconds;
  frame.videoDurationSeconds = report.videoDurationSeconds;
  frame.videoFrameIndex = report.frameIndex;
  frame.videoTextureId = report.textureId;

  frame.hasGameLoop = report.hasGameLoop;
  frame.simTicksRun = report.simTicksRun;
  frame.simDroppedSteps = report.simDroppedSteps;
  frame.simRendered = report.simRendered;
  frame.interpolationAlpha = report.interpolationAlpha;

  lastFrame_ = frame;
  ++framesAdvanced_;
  return frame;
}

bool AvLoopAdapter::loadManifest(const std::string& manifestPath,
                                 ManifestValidationReport* report,
                                 std::string* error) {
  return runtime_->loadManifest(manifestPath, report, error);
}

void AvLoopAdapter::setCatalog(MovieCatalog catalog) {
  runtime_->setCatalog(std::move(catalog));
}

bool AvLoopAdapter::preloadMovie(std::string_view key,
                                 const dg::video::PlaybackOptions& options,
                                 std::string* error) {
  return runtime_->preloadMovie(key, options, error);
}

bool AvLoopAdapter::preloadMovie(std::string_view key, std::string* error) {
  return runtime_->preloadMovie(key, error);
}

bool AvLoopAdapter::play(double fadeInSeconds) {
  return runtime_->play(fadeInSeconds);
}

bool AvLoopAdapter::pause() { return runtime_->pause(); }

bool AvLoopAdapter::stop() { return runtime_->stop(); }

bool AvLoopAdapter::fadeOut(double seconds, bool stopAfter) {
  return runtime_->fadeOut(seconds, stopAfter);
}

bool AvLoopAdapter::seek(double seconds) { return runtime_->seek(seconds); }

void AvLoopAdapter::reset() { runtime_->reset(); }

bool AvLoopAdapter::setLooping(bool enabled) {
  return runtime_->setLooping(enabled);
}

bool AvLoopAdapter::setLoopCount(int loopCount) {
  return runtime_->setLoopCount(loopCount);
}

bool AvLoopAdapter::setPlaybackRate(double rate) {
  return runtime_->setPlaybackRate(rate);
}

bool AvLoopAdapter::setAudioAvailable(bool available) {
  return runtime_->setAudioAvailable(available);
}

void AvLoopAdapter::renderAudio(float* interleavedStereo,
                                size_t frames) noexcept {
  runtime_->renderAudio(interleavedStereo, frames);
}

void AvLoopAdapter::onSamplesRendered(uint64_t frames) noexcept {
  runtime_->onSamplesRendered(frames);
}

void AvLoopAdapter::notifyUnderrun(uint64_t missingFrames) noexcept {
  runtime_->notifyUnderrun(missingFrames);
}

void AvLoopAdapter::audioRenderCallback(void* user, float* interleavedStereo,
                                        size_t frames) noexcept {
  if (user == nullptr) {
    return;
  }
  static_cast<AvLoopAdapter*>(user)->renderAudio(interleavedStereo, frames);
}

std::string AvLoopAdapter::makeReport() const {
  std::ostringstream out;
  out << std::fixed << std::setprecision(6);
  out << "AvLoopAdapter report\n";
  out << "frames_advanced=" << framesAdvanced_ << "\n";
  out << "deterministic_timer=" << (manualTimer_ ? "true" : "false") << "\n";
  out << "last_frame=" << lastFrame_.frame << "\n";
  out << "last_clock_master=" << lastFrame_.clockMaster << "\n";
  out << "last_video_state=" << lastFrame_.videoState << "\n";
  out << "last_presentation_s=" << lastFrame_.presentationSeconds << "\n";
  out << "last_presentation_delta_s=" << lastFrame_.presentationDeltaSeconds
      << "\n";
  out << "last_interpolation_alpha=" << lastFrame_.interpolationAlpha << "\n";
  out << "---- runtime ----\n";
  out << runtime_->makeReport();
  return out.str();
}

}  // namespace dg::runtime
