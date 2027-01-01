#include "video_player.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <iomanip>
#include <limits>
#include <sstream>
#include <utility>

namespace dg::video {
namespace {

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

constexpr double kFrameIndexEpsilon = 1e-6;
constexpr double kTimeEpsilonRelative = 1e-9;

}  // namespace

VideoPlayer::VideoPlayer() = default;

VideoPlayer::~VideoPlayer() { close(); }

bool VideoPlayer::open(std::unique_ptr<VideoSource> source,
                       const std::string& uri, const PlaybackOptions& options,
                       VideoFrameUploader* uploader, AudioClock* audioClock,
                       std::string* error) {
  close();

  if (!source) {
    setError(error, "video open failed: source is null");
    return false;
  }
  if (uploader == nullptr) {
    source->close();
    setError(error, "video open failed: frame uploader is null");
    return false;
  }
  if (!(options.playbackRate > 0.0) || !std::isfinite(options.playbackRate)) {
    source->close();
    setError(error, "video open failed: playbackRate must be finite and > 0");
    return false;
  }
  if (!std::isfinite(options.audioStallTimeoutSeconds)) {
    source->close();
    setError(error,
             "video open failed: audioStallTimeoutSeconds must be finite");
    return false;
  }

  std::string sourceError;
  if (!source->open(uri, &sourceError)) {
    setError(error, "video open failed: " +
                        (sourceError.empty() ? std::string("source open error")
                                             : sourceError));
    return false;
  }
  const VideoInfo info = source->info();
  if (!info.valid()) {
    source->close();
    setError(error,
             "video open failed: source returned invalid video info "
             "(width/height/frameCount/fps/format)");
    return false;
  }
  const size_t frameBytes = info.frameBytes();
  if (frameBytes == 0) {
    source->close();
    setError(error, "video open failed: invalid frame byte size");
    return false;
  }

  source_ = std::move(source);
  uploader_ = uploader;
  audioClock_ = audioClock;
  uri_ = uri;
  info_ = info;
  options_ = options;
  stats_ = PlaybackStats{};
  lastError_.clear();
  frameBuffer_.clear();
  frameBuffer_.reserve(frameBytes);

  state_ = PlaybackState::Paused;
  resetEpoch(0.0, /*notifyAudio=*/true);
  if (options_.autoplay) {
    state_ = PlaybackState::Playing;
  }
  return true;
}

void VideoPlayer::close() {
  if (source_ && uploader_ != nullptr) {
    uploader_->onVideoClosed();
  }
  if (source_) {
    source_->close();
    source_.reset();
  }
  uploader_ = nullptr;
  audioClock_ = nullptr;
  uri_.clear();
  info_ = VideoInfo{};
  options_ = PlaybackOptions{};
  state_ = PlaybackState::Closed;
  wallTime_ = 0.0;
  currentMediaTime_ = 0.0;
  currentLap_ = 0;
  loopsCompleted_ = 0;
  hasPresentedFrame_ = false;
  frameNeedsUpload_ = true;
  displayedFrameIndex_ = kInvalidFrame;
  displayedMediaTime_ = 0.0;
  lastUnwrappedFrame_ = -1;
  endedUnwrappedFrame_ = -1;
  hasAudioTimelineSample_ = false;
  lastAudioSampleTime_ = 0.0;
  audioStallSeconds_ = 0.0;
  audioFallbackActive_ = false;
  frameBuffer_.clear();
}

bool VideoPlayer::resetEpoch(double seconds, bool notifyAudio) {
  if (!source_) {
    return false;
  }
  const double clamped = std::min(std::max(seconds, 0.0), durationSeconds());
  wallTime_ = clamped;
  currentMediaTime_ = clamped;
  currentLap_ = 0;
  hasPresentedFrame_ = false;
  frameNeedsUpload_ = true;
  displayedFrameIndex_ = kInvalidFrame;
  displayedMediaTime_ = 0.0;
  lastUnwrappedFrame_ = -1;
  endedUnwrappedFrame_ = -1;
  hasAudioTimelineSample_ = false;
  lastAudioSampleTime_ = clamped;
  audioStallSeconds_ = 0.0;
  audioFallbackActive_ = false;
  if (notifyAudio && audioClock_ != nullptr) {
    audioClock_->onSeek(clamped);
  }
  return true;
}

void VideoPlayer::play() {
  if (!source_) {
    return;
  }
  if (state_ == PlaybackState::Ended) {
    // Replay from the beginning with a fresh loop allowance.
    loopsCompleted_ = 0;
    resetEpoch(0.0, /*notifyAudio=*/true);
  }
  if (state_ != PlaybackState::Playing) {
    state_ = PlaybackState::Playing;
  }
}

void VideoPlayer::pause() {
  if (state_ == PlaybackState::Playing) {
    state_ = PlaybackState::Paused;
  }
}

bool VideoPlayer::seek(double seconds, bool notifyAudio) {
  if (!source_ || state_ == PlaybackState::Closed) {
    lastError_ = "seek failed: player is not open";
    return false;
  }
  if (!std::isfinite(seconds)) {
    lastError_ = "seek failed: seconds must be finite";
    return false;
  }
  resetEpoch(seconds, notifyAudio);
  ++stats_.seeks;
  if (state_ == PlaybackState::Ended) {
    state_ = PlaybackState::Paused;
  }
  return true;
}

void VideoPlayer::setLooping(bool enabled) noexcept {
  options_.loopCount = enabled ? -1 : 0;
}

void VideoPlayer::setLoopCount(int loopCount) noexcept {
  options_.loopCount = loopCount;
}

bool VideoPlayer::setPlaybackRate(double rate) noexcept {
  if (!(rate > 0.0) || !std::isfinite(rate)) {
    lastError_ = "setPlaybackRate failed: rate must be finite and > 0";
    return false;
  }
  options_.playbackRate = rate;
  return true;
}

uint32_t VideoPlayer::frameIndexForTime(double localTimeSeconds) const noexcept {
  if (info_.frameCount == 0 || !(info_.fps > 0.0)) {
    return kInvalidFrame;
  }
  if (localTimeSeconds < 0.0) {
    localTimeSeconds = 0.0;
  }
  const double duration = durationSeconds();
  if (localTimeSeconds >= duration) {
    // Caller decides loop/end before asking for a frame; outside end the last
    // frame is the representative frame.
    return info_.frameCount - 1;
  }
  const double scaled = localTimeSeconds * info_.fps;
  double rounded = std::floor(scaled + kFrameIndexEpsilon);
  if (rounded < 0.0) {
    rounded = 0.0;
  }
  if (rounded >= static_cast<double>(info_.frameCount)) {
    return info_.frameCount - 1;
  }
  return static_cast<uint32_t>(rounded);
}

bool VideoPlayer::presentFrame(uint32_t frameIndex, double mediaTime,
                               ClockSource clockSource,
                               int64_t unwrappedFrame, UpdateResult& result) {
  (void)clockSource;
  if (!source_ || uploader_ == nullptr || frameIndex >= info_.frameCount) {
    lastError_ = "presentFrame: invalid frame request";
    result.uploadFailed = true;
    result.frameIndex = frameIndex;
    return false;
  }

  std::string readError;
  frameBuffer_.clear();
  if (!source_->readFrame(frameIndex, frameBuffer_, &readError)) {
    ++stats_.decodeFailures;
    lastError_ = "decode frame " + std::to_string(frameIndex) + ": " +
                 (readError.empty() ? std::string("unknown error") : readError);
    frameNeedsUpload_ = true;
    result.uploadFailed = true;
    result.frameIndex = frameIndex;
    return false;
  }
  if (frameBuffer_.size() != info_.frameBytes()) {
    ++stats_.decodeFailures;
    lastError_ = "decode frame " + std::to_string(frameIndex) + ": wrong byte count (" +
                 std::to_string(frameBuffer_.size()) + ", expected " +
                 std::to_string(info_.frameBytes()) + ")";
    frameBuffer_.clear();
    frameNeedsUpload_ = true;
    result.uploadFailed = true;
    result.frameIndex = frameIndex;
    return false;
  }

  VideoFrameView view;
  view.width = info_.width;
  view.height = info_.height;
  view.format = info_.format;
  if (isPlanarPixelFormat(info_.format)) {
    // Contiguous plane layout produced by decoders/sources:
    //   Yuv420p: Y, U, V; Nv12: Y, UV.
    const size_t plane0Bytes = info_.planeBytes(0);
    const size_t plane1Bytes = info_.planeBytes(1);
    view.stride = info_.planeStrideBytes(0);
    view.data = frameBuffer_.data();
    view.sizeBytes = plane0Bytes;
    view.stride2 = info_.planeStrideBytes(1);
    view.data2 = frameBuffer_.data() + plane0Bytes;
    view.sizeBytes2 = plane1Bytes;
    if (info_.planeCount() > 2) {
      view.stride3 = info_.planeStrideBytes(2);
      view.data3 = frameBuffer_.data() + plane0Bytes + plane1Bytes;
      view.sizeBytes3 = info_.planeBytes(2);
    }
  } else {
    view.stride = info_.strideBytes();
    view.data = frameBuffer_.data();
    view.sizeBytes = frameBuffer_.size();
  }
  view.frameIndex = frameIndex;
  view.frameTimestampSeconds =
      static_cast<double>(frameIndex) / info_.fps;
  view.mediaTimeSeconds = mediaTime;

  std::string uploadError;
  if (!uploader_->upload(view, &uploadError)) {
    ++stats_.uploadFailures;
    lastError_ = "upload frame " + std::to_string(frameIndex) + ": " +
                 (uploadError.empty() ? std::string("unknown error")
                                      : uploadError);
    frameNeedsUpload_ = true;
    result.uploadFailed = true;
    result.frameIndex = frameIndex;
    return false;
  }

  uint32_t dropped = 0;
  if (hasPresentedFrame_ && lastUnwrappedFrame_ >= 0) {
    const int64_t delta = unwrappedFrame - lastUnwrappedFrame_;
    if (delta > 1) {
      dropped = delta > static_cast<int64_t>(std::numeric_limits<uint32_t>::max())
                    ? std::numeric_limits<uint32_t>::max()
                    : static_cast<uint32_t>(delta - 1);
    }
  }
  stats_.framesDropped += dropped;
  ++stats_.framesPresented;
  hasPresentedFrame_ = true;
  frameNeedsUpload_ = false;
  displayedFrameIndex_ = frameIndex;
  displayedMediaTime_ = mediaTime;
  lastUnwrappedFrame_ = unwrappedFrame;
  result.framePresented = true;
  result.uploadFailed = false;
  result.droppedFrames = dropped;
  result.frameIndex = frameIndex;
  return true;
}

UpdateResult VideoPlayer::update(double deltaSeconds) {
  UpdateResult result;
  result.frameIndex = kInvalidFrame;
  result.mediaTimeSeconds = currentMediaTime_;

  if (state_ == PlaybackState::Closed || !source_) {
    return result;
  }

  ++stats_.updates;
  double dt = deltaSeconds;
  if (!std::isfinite(dt)) {
    lastError_ = "update: deltaSeconds must be finite";
    dt = 0.0;
  } else if (dt < 0.0) {
    dt = 0.0;
  }

  if (state_ == PlaybackState::Ended) {
    result.ended = true;
    result.mediaTimeSeconds = currentMediaTime_;
    const uint32_t finalFrame = info_.frameCount - 1;
    if (!hasPresentedFrame_ || frameNeedsUpload_ ||
        displayedFrameIndex_ != finalFrame) {
      // Retry final frame upload if a previous attempt failed; use the ordinal
      // captured when the end boundary was crossed.
      const int64_t ordinal =
          endedUnwrappedFrame_ >= 0
              ? endedUnwrappedFrame_
              : static_cast<int64_t>(finalFrame);
      presentFrame(finalFrame, currentMediaTime_, ClockSource::None, ordinal,
                   result);
    }
    if (result.frameIndex == kInvalidFrame) {
      result.frameIndex = finalFrame;
    }
    return result;
  }

  if (state_ == PlaybackState::Paused) {
    if (frameNeedsUpload_ || !hasPresentedFrame_) {
      const uint32_t frameIndex = frameIndexForTime(currentMediaTime_);
      if (frameIndex != kInvalidFrame) {
        const int64_t ordinal = static_cast<int64_t>(frameIndex);
        presentFrame(frameIndex, currentMediaTime_, ClockSource::None,
                     ordinal, result);
      }
    }
    if (!result.framePresented) {
      result.frameIndex = displayedFrameIndex_;
    }
    result.mediaTimeSeconds = currentMediaTime_;
    return result;
  }

  // Playing.
  const double duration = durationSeconds();
  const double rate = options_.playbackRate;
  wallTime_ += dt * rate;

  double masterTime = wallTime_;
  ClockSource clockSource = ClockSource::Wall;

  bool audioAvailableAndPlaying =
      audioClock_ != nullptr && audioClock_->available() &&
      audioClock_->isPlaying();
  bool audioUsable = false;
  double audioTime = 0.0;
  if (audioAvailableAndPlaying) {
    audioTime = audioClock_->mediaTimeSeconds();
    if (std::isfinite(audioTime)) {
      const bool firstSample = !hasAudioTimelineSample_;
      const bool advancing = !firstSample && audioTime > lastAudioSampleTime_ + 1e-9;
      if (firstSample) {
        audioStallSeconds_ = 0.0;
        audioFallbackActive_ = false;
        lastAudioSampleTime_ = audioTime;
        hasAudioTimelineSample_ = true;
      } else if (advancing) {
        audioStallSeconds_ = 0.0;
        audioFallbackActive_ = false;
        lastAudioSampleTime_ = audioTime;
      } else {
        if (options_.audioStallTimeoutSeconds > 0.0) {
          audioStallSeconds_ += dt * rate;
          if (!audioFallbackActive_ &&
              audioStallSeconds_ > options_.audioStallTimeoutSeconds) {
            audioFallbackActive_ = true;
            ++stats_.audioStallFallbacks;
          }
        }
      }
      if (!audioFallbackActive_) {
        audioUsable = true;
        masterTime = audioTime;
        clockSource = ClockSource::Audio;
      } else {
        ++stats_.audioFallbackUpdates;
      }
    } else {
      hasAudioTimelineSample_ = false;
      audioStallSeconds_ = 0.0;
      audioFallbackActive_ = false;
    }
  } else {
    hasAudioTimelineSample_ = false;
    audioStallSeconds_ = 0.0;
    audioFallbackActive_ = false;
    if (audioClock_ != nullptr && audioClock_->available()) {
      ++stats_.audioFallbackUpdates;
    }
  }

  if (audioUsable) {
    ++stats_.audioDrivenUpdates;
    const double drift = audioTime - wallTime_;
    stats_.lastAudioDriftSeconds = drift;
    const double absDrift = std::fabs(drift);
    if (absDrift > stats_.maxAudioDriftSeconds) {
      stats_.maxAudioDriftSeconds = absDrift;
    }
  } else {
    masterTime = wallTime_;
    clockSource = ClockSource::Wall;
    ++stats_.wallDrivenUpdates;
  }
  result.clockSource = clockSource;

  const double timeEps = kTimeEpsilonRelative * duration;
  int64_t targetLap = 0;
  if (masterTime > 0.0) {
    targetLap = static_cast<int64_t>(
        std::floor((masterTime + timeEps) / duration));
  }
  if (targetLap < 0) {
    targetLap = 0;
  }

  bool looped = false;
  uint32_t loopsCrossed = 0;
  bool ended = false;
  int64_t finalEpochLap = currentLap_;

  if (targetLap > currentLap_) {
    const int64_t crossings = targetLap - currentLap_;
    if (options_.loopCount < 0) {
      loopsCompleted_ += static_cast<uint64_t>(crossings);
      stats_.loops += static_cast<uint64_t>(crossings);
      loopsCrossed = crossings > static_cast<int64_t>(
                                       std::numeric_limits<uint32_t>::max())
                         ? std::numeric_limits<uint32_t>::max()
                         : static_cast<uint32_t>(crossings);
      looped = true;
      currentLap_ = targetLap;
    } else {
      int64_t remaining = static_cast<int64_t>(options_.loopCount) -
                          static_cast<int64_t>(loopsCompleted_);
      if (remaining < 0) {
        remaining = 0;
      }
      if (crossings <= remaining) {
        loopsCompleted_ += static_cast<uint64_t>(crossings);
        stats_.loops += static_cast<uint64_t>(crossings);
        loopsCrossed = static_cast<uint32_t>(crossings);
        looped = true;
        currentLap_ = targetLap;
      } else {
        if (remaining > 0) {
          loopsCompleted_ += static_cast<uint64_t>(remaining);
          stats_.loops += static_cast<uint64_t>(remaining);
          loopsCrossed = static_cast<uint32_t>(remaining);
          looped = true;
        }
        finalEpochLap = currentLap_ + remaining;
        ended = true;
      }
    }
  }

  result.looped = looped;
  result.loopsCrossed = loopsCrossed;

  if (ended) {
    currentMediaTime_ = duration;
    state_ = PlaybackState::Ended;
    result.ended = true;
    result.mediaTimeSeconds = duration;
    result.clockSource = clockSource;
    const uint32_t finalFrame = info_.frameCount - 1;
    const int64_t finalOrdinal =
        finalEpochLap * static_cast<int64_t>(info_.frameCount) +
        static_cast<int64_t>(finalFrame);
    endedUnwrappedFrame_ = finalOrdinal;
    if (!hasPresentedFrame_ || frameNeedsUpload_ ||
        displayedFrameIndex_ != finalFrame || looped) {
      presentFrame(finalFrame, duration, clockSource, finalOrdinal, result);
    }
    if (result.frameIndex == kInvalidFrame) {
      result.frameIndex = finalFrame;
    }
    return result;
  }

  // targetLap <= allowed; compute clip-local time in [0, duration).
  double local = masterTime - static_cast<double>(targetLap) * duration;
  if (local < 0.0) {
    local = 0.0;
  }
  if (local >= duration) {
    local = std::nextafter(duration, 0.0);
  }
  currentMediaTime_ = local;

  double scaled = local * info_.fps;
  if (scaled < 0.0) {
    scaled = 0.0;
  }
  double frameValue = std::floor(scaled + kFrameIndexEpsilon);
  if (frameValue < 0.0) {
    frameValue = 0.0;
  }
  if (frameValue >= static_cast<double>(info_.frameCount)) {
    frameValue = static_cast<double>(info_.frameCount - 1);
  }
  const uint32_t frameIndex = static_cast<uint32_t>(frameValue);
  const int64_t unwrappedFrame =
      targetLap * static_cast<int64_t>(info_.frameCount) +
      static_cast<int64_t>(frameIndex);

  result.mediaTimeSeconds = local;
  const bool shouldPresent =
      !hasPresentedFrame_ || frameNeedsUpload_ ||
      frameIndex != displayedFrameIndex_ || loopsCrossed > 0;
  if (shouldPresent) {
    presentFrame(frameIndex, local, clockSource, unwrappedFrame, result);
  } else {
    result.frameIndex = displayedFrameIndex_;
  }
  return result;
}

PlaybackState VideoPlayer::state() const noexcept { return state_; }
bool VideoPlayer::isOpen() const noexcept {
  return state_ != PlaybackState::Closed && source_ != nullptr;
}
bool VideoPlayer::isPlaying() const noexcept {
  return state_ == PlaybackState::Playing;
}
const VideoInfo& VideoPlayer::info() const noexcept { return info_; }
const PlaybackOptions& VideoPlayer::options() const noexcept {
  return options_;
}
const PlaybackStats& VideoPlayer::stats() const noexcept { return stats_; }
double VideoPlayer::positionSeconds() const noexcept {
  return currentMediaTime_;
}
double VideoPlayer::durationSeconds() const noexcept {
  return info_.durationSeconds();
}
uint32_t VideoPlayer::currentFrameIndex() const noexcept {
  return displayedFrameIndex_;
}
const std::string& VideoPlayer::lastError() const noexcept { return lastError_; }
const std::string& VideoPlayer::uri() const noexcept { return uri_; }

const char* VideoPlayer::backendName() const noexcept {
  return source_ ? source_->backendName() : "none";
}

bool VideoPlayer::isHardwareAccelerated() const noexcept {
  return source_ && source_->isHardwareAccelerated();
}

std::string VideoPlayer::makeTimingReport() const {
  std::ostringstream out;
  out << std::fixed << std::setprecision(6);
  out << "VideoPlayer timing report\n";
  out << "backend=" << backendName() << "\n";
  out << "hardware_accelerated=" << (isHardwareAccelerated() ? "true" : "false")
      << "\n";
  out << "state=" << playbackStateName(state_) << "\n";
  out << "width=" << info_.width << " height=" << info_.height
      << " fps=" << info_.fps << " frame_count=" << info_.frameCount
      << " duration_s=" << info_.durationSeconds() << "\n";
  out << "options.loop_count=" << options_.loopCount
      << " playback_rate=" << options_.playbackRate
      << " audio_stall_timeout_s=" << options_.audioStallTimeoutSeconds
      << "\n";
  out << "position_s=" << currentMediaTime_
      << " current_frame="
      << (displayedFrameIndex_ == kInvalidFrame
              ? std::string("none")
              : std::to_string(displayedFrameIndex_))
      << "\n";
  out << "stats.updates=" << stats_.updates << "\n";
  out << "stats.frames_presented=" << stats_.framesPresented << "\n";
  out << "stats.frames_dropped=" << stats_.framesDropped << "\n";
  out << "stats.upload_failures=" << stats_.uploadFailures << "\n";
  out << "stats.decode_failures=" << stats_.decodeFailures << "\n";
  out << "stats.seeks=" << stats_.seeks << "\n";
  out << "stats.loops=" << stats_.loops << "\n";
  out << "stats.audio_driven_updates=" << stats_.audioDrivenUpdates << "\n";
  out << "stats.wall_driven_updates=" << stats_.wallDrivenUpdates << "\n";
  out << "stats.audio_fallback_updates=" << stats_.audioFallbackUpdates << "\n";
  out << "stats.audio_stall_fallbacks=" << stats_.audioStallFallbacks << "\n";
  out << "stats.max_audio_drift_s=" << stats_.maxAudioDriftSeconds << "\n";
  out << "stats.last_audio_drift_s=" << stats_.lastAudioDriftSeconds << "\n";
  out << "last_error="
      << (lastError_.empty() ? std::string("<none>") : lastError_) << "\n";
  return out.str();
}

}  // namespace dg::video
