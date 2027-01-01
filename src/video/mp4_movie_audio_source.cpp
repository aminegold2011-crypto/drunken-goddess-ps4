#include "mp4_movie_audio_source.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <limits>

namespace dg::video {
namespace {

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

}  // namespace

Mp4MovieAudioPcmSource::Mp4MovieAudioPcmSource() = default;

Mp4MovieAudioPcmSource::~Mp4MovieAudioPcmSource() { close(); }

bool Mp4MovieAudioPcmSource::fail(const std::string& message,
                                  std::string* error) {
  lastError_ = message;
  setError(error, message);
  return false;
}

void Mp4MovieAudioPcmSource::clearPendingLocked() noexcept {
  pending_.clear();
  pendingOffsetFrames_ = 0;
}

size_t Mp4MovieAudioPcmSource::pendingFramesLocked() const noexcept {
  const size_t total = pending_.size() / kMovieAudioChannels;
  return total > pendingOffsetFrames_ ? total - pendingOffsetFrames_ : 0;
}

void Mp4MovieAudioPcmSource::close() noexcept {
  decoder_.close();
  demux_.close();
  clearPendingLocked();
  decodeScratch_.clear();
  audioSpecificConfig_.clear();
  path_.clear();
  info_ = Mp4MovieAudioSourceInfo{};
  frameSize_ = 0;
  headTrimFrames_ = 0;
  totalFrames_ = 0;
  nextTimelineFrame_ = 0;
  accessUnitCount_ = 0;
  nextAccessUnit_ = 0;
  skipRawFrames_ = 0;
  rawEmittedFrames_ = 0;
  open_ = false;
  failed_ = false;
  lastError_.clear();
  // Diagnostics are documented as cumulative since open(): reset them here so
  // a reused source (MovieAudioPlayback::prepare -> stop/open) starts at zero.
  framesDelivered_ = 0;
  accessUnitsDecoded_ = 0;
  decodeErrors_ = 0;
  seekCount_ = 0;
  tailZeroFrames_ = 0;
}

bool Mp4MovieAudioPcmSource::openDecoderLocked(std::string* error) {
  std::string localError;
  if (!decoder_.open(audioSpecificConfig_, &localError)) {
    return fail("movie audio: " + (localError.empty()
                                      ? std::string("AAC decoder open failed")
                                      : localError),
                error);
  }
  return true;
}

bool Mp4MovieAudioPcmSource::beginAtTimelineFrameLocked(
    uint64_t timelineFrame, std::string* error) {
  clearPendingLocked();
  failed_ = false;
  lastError_.clear();
  if (timelineFrame > totalFrames_) {
    timelineFrame = totalFrames_;
  }
  if (!openDecoderLocked(error)) {
    return false;
  }
  // Raw stream frame index on the continuous decode timeline. The continuous
  // decode is: decode AU n -> emitted block n (frameSize_ frames); trim
  // headTrimFrames_ (connected decoder delay + edit list) at the head.
  const uint64_t rawTarget = headTrimFrames_ + timelineFrame;
  const uint64_t block = frameSize_ == 0 ? 0 : rawTarget / frameSize_;
  uint32_t startAccessUnit = 0;
  if (block > kSeekPrerollAccessUnits) {
    const uint64_t start = block - kSeekPrerollAccessUnits;
    startAccessUnit = start > accessUnitCount_
                          ? accessUnitCount_
                          : static_cast<uint32_t>(start);
  }
  if (startAccessUnit > accessUnitCount_) {
    startAccessUnit = accessUnitCount_;
  }
  // The first kSeekPrerollAccessUnits emitted blocks of a restarted decoder
  // are overlap-warmup (not equal to the continuous decode); skipping
  // rawTarget - startAccessUnit * frameSize_ frames discards them together
  // with any intra-block offset so the next delivered frame is rawTarget.
  skipRawFrames_ = rawTarget -
                   static_cast<uint64_t>(startAccessUnit) *
                       static_cast<uint64_t>(frameSize_);
  nextAccessUnit_ = startAccessUnit;
  rawEmittedFrames_ = 0;
  nextTimelineFrame_ = timelineFrame;
  return true;
}

bool Mp4MovieAudioPcmSource::open(const std::string& path,
                                  std::string* error) {
  close();
  path_ = path;
  std::string localError;
  if (!demux_.openFile(path, &localError)) {
    const std::string message =
        "movie audio: " + (localError.empty()
                               ? std::string("cannot open MP4 file")
                               : localError);
    close();
    path_ = path;
    return fail(message, error);
  }
  const Mp4AudioTrackInfo& audio = demux_.audio();
  if (!audio.present) {
    const std::string message = "movie audio: file has no audio track";
    close();
    path_ = path;
    return fail(message, error);
  }
  if (!audio.aacLc) {
    const std::string message =
        "movie audio: unsupported audio codec '" + audio.codec +
        "' (AAC-LC required)";
    close();
    path_ = path;
    return fail(message, error);
  }
  if (audio.sampleRate != kMovieAudioSampleRate) {
    const std::string message =
        "movie audio: unsupported audio sample rate " +
        std::to_string(audio.sampleRate) + " Hz (48000 Hz required)";
    close();
    path_ = path;
    return fail(message, error);
  }
  if (audio.channels != kMovieAudioChannels) {
    const std::string message =
        "movie audio: unsupported channel count " +
        std::to_string(audio.channels) + " (stereo required)";
    close();
    path_ = path;
    return fail(message, error);
  }
  if (audio.audioSpecificConfig.empty()) {
    const std::string message =
        "movie audio: empty AAC AudioSpecificConfig";
    close();
    path_ = path;
    return fail(message, error);
  }
  const uint32_t sampleCount = static_cast<uint32_t>(demux_.audioSamples().size());
  if (sampleCount == 0) {
    const std::string message =
        "movie audio: audio track has no access units";
    close();
    path_ = path;
    return fail(message, error);
  }
  audioSpecificConfig_ = audio.audioSpecificConfig;
  if (!openDecoderLocked(&localError)) {
    const std::string message =
        "movie audio: " + (localError.empty()
                               ? std::string("AAC decoder open failed")
                               : localError);
    close();
    path_ = path;
    return fail(message, error);
  }

  // Decode the first access unit once to obtain the stream's real output
  // delay and frame size (FDK reports outputDelay only after the first
  // decode). The decoder is then reopened so the stream starts fresh.
  decodeScratch_.assign(
      static_cast<size_t>(kMaxFramesPerAccessUnit) * kMovieAudioChannels, 0);
  const uint8_t* firstData = nullptr;
  uint32_t firstSize = 0;
  if (!demux_.audioSampleData(0, &firstData, &firstSize, &localError)) {
    const std::string message =
        "movie audio: cannot read first access unit: " + localError;
    close();
    path_ = path;
    return fail(message, error);
  }
  const AacDecodeStatus first = decoder_.decodeAccessUnit(
      firstData, firstSize, decodeScratch_.data(), kMaxFramesPerAccessUnit);
  if (!first.ok) {
    const std::string message =
        "movie audio: first access unit decode failed: " +
        (first.error.empty() ? std::string("unknown decoder error")
                             : first.error);
    close();
    path_ = path;
    return fail(message, error);
  }
  if (first.sampleRate != kMovieAudioSampleRate ||
      first.channels != kMovieAudioChannels) {
    const std::string message =
        "movie audio: decoded format " + std::to_string(first.sampleRate) +
        " Hz / " + std::to_string(first.channels) +
        " ch is not 48000 Hz stereo";
    close();
    path_ = path;
    return fail(message, error);
  }
  if (first.frames == 0 || first.frames > kMaxFramesPerAccessUnit) {
    const std::string message =
        "movie audio: invalid decoded frame size " +
        std::to_string(first.frames);
    close();
    path_ = path;
    return fail(message, error);
  }
  const AacDecoderInfo decoderInfo = decoder_.info();
  frameSize_ = first.frames;
  const uint32_t outputDelay =
      decoderInfo.outputDelay != 0 ? decoderInfo.outputDelay : 0;
  const uint64_t editMediaTime =
      audio.editMediaTime > 0 ? static_cast<uint64_t>(audio.editMediaTime)
                              : 0;
  headTrimFrames_ = static_cast<uint64_t>(outputDelay) + editMediaTime;
  const double durFrames =
      audio.durationSeconds * static_cast<double>(kMovieAudioSampleRate);
  uint64_t target = 0;
  if (durFrames > 0.0 && std::isfinite(durFrames)) {
    const double rounded = std::llround(durFrames);
    if (rounded > 0.0 &&
        rounded < static_cast<double>(std::numeric_limits<uint64_t>::max())) {
      target = static_cast<uint64_t>(rounded);
    }
  }
  const uint64_t estimatedRaw =
      static_cast<uint64_t>(sampleCount) * static_cast<uint64_t>(frameSize_);
  const uint64_t avail =
      estimatedRaw > headTrimFrames_ ? estimatedRaw - headTrimFrames_ : 0;
  totalFrames_ = target != 0 ? target : avail;
  accessUnitCount_ = sampleCount;

  info_.open = true;
  info_.sampleRate = first.sampleRate;
  info_.channels = first.channels;
  info_.frameSize = frameSize_;
  info_.outputDelay = outputDelay;
  info_.editMediaTime = editMediaTime;
  info_.headTrimFrames = headTrimFrames_;
  info_.durationSeconds = audio.durationSeconds;
  info_.presentedFrames = totalFrames_;
  info_.accessUnits = sampleCount;

  if (!beginAtTimelineFrameLocked(0, &localError)) {
    const std::string message =
        "movie audio: decoder reset failed: " +
        (localError.empty() ? std::string("unknown error") : localError);
    close();
    path_ = path;
    return fail(message, error);
  }
  open_ = true;
  return true;
}

bool Mp4MovieAudioPcmSource::seekTo(double mediaSeconds, std::string* error) {
  if (!open_) {
    return fail("movie audio: source is not open", error);
  }
  if (!std::isfinite(mediaSeconds) || mediaSeconds < 0.0) {
    return fail("movie audio: seek time must be finite and >= 0", error);
  }
  uint64_t target = totalFrames_;
  const double durationSeconds =
      static_cast<double>(totalFrames_) /
      static_cast<double>(kMovieAudioSampleRate);
  if (mediaSeconds < durationSeconds) {
    const double frames =
        mediaSeconds * static_cast<double>(kMovieAudioSampleRate);
    const double rounded = std::floor(frames + 0.5);
    target = rounded <= 0.0 ? 0 : static_cast<uint64_t>(rounded);
    if (target > totalFrames_) {
      target = totalFrames_;
    }
  }
  if (!beginAtTimelineFrameLocked(target, error)) {
    failed_ = true;
    return false;
  }
  ++seekCount_;
  return true;
}

bool Mp4MovieAudioPcmSource::decodeNextAccessUnitLocked() {
  if (nextAccessUnit_ >= accessUnitCount_) {
    return false;
  }
  const uint8_t* data = nullptr;
  uint32_t size = 0;
  std::string sampleError;
  if (!demux_.audioSampleData(nextAccessUnit_, &data, &size, &sampleError)) {
    ++decodeErrors_;
    failed_ = true;
    lastError_ = "movie audio: access unit " +
                 std::to_string(nextAccessUnit_) + ": " + sampleError;
    return false;
  }
  const AacDecodeStatus status = decoder_.decodeAccessUnit(
      data, size, decodeScratch_.data(), kMaxFramesPerAccessUnit);
  if (!status.ok) {
    ++decodeErrors_;
    failed_ = true;
    lastError_ = "movie audio: access unit " +
                 std::to_string(nextAccessUnit_) + " decode failed: " +
                 (status.error.empty() ? std::string("unknown decoder error")
                                       : status.error);
    return false;
  }
  if (status.sampleRate != kMovieAudioSampleRate ||
      status.channels != kMovieAudioChannels) {
    ++decodeErrors_;
    failed_ = true;
    lastError_ = "movie audio: access unit " +
                 std::to_string(nextAccessUnit_) + " decoded to " +
                 std::to_string(status.sampleRate) + " Hz / " +
                 std::to_string(status.channels) + " ch";
    return false;
  }
  if (status.frames == 0 || status.frames > kMaxFramesPerAccessUnit) {
    ++decodeErrors_;
    failed_ = true;
    lastError_ = "movie audio: access unit " +
                 std::to_string(nextAccessUnit_) + " produced " +
                 std::to_string(status.frames) + " frames";
    return false;
  }
  if (status.frames != frameSize_) {
    ++decodeErrors_;
    failed_ = true;
    lastError_ = "movie audio: access unit " +
                 std::to_string(nextAccessUnit_) + " frame size " +
                 std::to_string(status.frames) + " != stream frame size " +
                 std::to_string(frameSize_);
    return false;
  }
  ++nextAccessUnit_;
  ++accessUnitsDecoded_;

  const uint64_t emitted = status.frames;
  const uint64_t rawBase = rawEmittedFrames_;
  rawEmittedFrames_ += emitted;
  size_t beginFrame = 0;
  if (rawBase < skipRawFrames_) {
    const uint64_t skip =
        std::min<uint64_t>(emitted, skipRawFrames_ - rawBase);
    beginFrame = static_cast<size_t>(skip);
  }
  if (beginFrame >= emitted) {
    return true;
  }
  const uint64_t cursor =
      nextTimelineFrame_ + static_cast<uint64_t>(pendingFramesLocked());
  const uint64_t remaining =
      totalFrames_ > cursor ? totalFrames_ - cursor : 0;
  size_t keep = static_cast<size_t>(emitted - beginFrame);
  if (static_cast<uint64_t>(keep) > remaining) {
    keep = static_cast<size_t>(remaining);
  }
  if (keep > 0) {
    const int16_t* src =
        decodeScratch_.data() + beginFrame * kMovieAudioChannels;
    pending_.insert(pending_.end(), src,
                    src + keep * kMovieAudioChannels);
  }
  return true;
}

size_t Mp4MovieAudioPcmSource::readPcm(int16_t* dstStereo, size_t maxFrames) {
  if (!open_ || dstStereo == nullptr || maxFrames == 0) {
    return 0;
  }
  size_t produced = 0;
  while (produced < maxFrames) {
    if (failed_ && pendingFramesLocked() == 0) {
      break;
    }
    if (pendingFramesLocked() > 0) {
      const size_t avail = pendingFramesLocked();
      const size_t take = std::min(avail, maxFrames - produced);
      std::memcpy(dstStereo + produced * kMovieAudioChannels,
                  pending_.data() + pendingOffsetFrames_ * kMovieAudioChannels,
                  take * kMovieAudioChannels * sizeof(int16_t));
      pendingOffsetFrames_ += take;
      produced += take;
      nextTimelineFrame_ += take;
      framesDelivered_ += take;
      if (pendingOffsetFrames_ >=
          pending_.size() / kMovieAudioChannels) {
        clearPendingLocked();
      }
      if (failed_ && pendingFramesLocked() == 0) {
        break;
      }
      continue;
    }
    if (nextTimelineFrame_ >= totalFrames_) {
      break;
    }
    if (nextAccessUnit_ >= accessUnitCount_) {
      // Tail zero padding up to the track presentation duration.
      const uint64_t wanted =
          std::min<uint64_t>(maxFrames - produced,
                             totalFrames_ - nextTimelineFrame_);
      const size_t pad = static_cast<size_t>(wanted);
      std::memset(dstStereo + produced * kMovieAudioChannels, 0,
                  pad * kMovieAudioChannels * sizeof(int16_t));
      produced += pad;
      nextTimelineFrame_ += pad;
      framesDelivered_ += pad;
      tailZeroFrames_ += pad;
      break;
    }
    if (!decodeNextAccessUnitLocked()) {
      if (pendingFramesLocked() == 0) {
        break;
      }
    }
  }
  return produced;
}

bool Mp4MovieAudioPcmSource::atEnd() const {
  if (!open_) {
    return true;
  }
  if (failed_ && pendingFramesLocked() == 0) {
    return true;
  }
  return nextTimelineFrame_ >= totalFrames_;
}

}  // namespace dg::video
