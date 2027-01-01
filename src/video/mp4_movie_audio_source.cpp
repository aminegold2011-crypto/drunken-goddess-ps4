// MP4 movie audio PCM source for PS4 movie playback (task fix05).
#include "video/mp4_movie_audio_source.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <limits>

namespace dg::video {
namespace {

constexpr uint32_t kDecoderOutputFrames = 2048;
constexpr uint64_t kSeekPreRollAccessUnits = 8;

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) *error = message;
}

}  // namespace

Mp4MovieAudioPcmSource::Mp4MovieAudioPcmSource() = default;
Mp4MovieAudioPcmSource::~Mp4MovieAudioPcmSource() { close(); }

void Mp4MovieAudioPcmSource::close() {
  decoder_.close();
  demux_ = nullptr;
  decoderInfo_ = AacDecoderInfo{};
  open_ = false;
  audioSpecificConfig_.clear();
  audioSampleCount_ = 0;
  sampleRate_ = 0;
  channels_ = 0;
  frameSize_ = 0;
  outputDelay_ = 0;
  headTrim_ = 0;
  editMediaTime_ = 0;
  tailZeroFrames_ = 0;
  positionFrames_ = 0;
  targetFrames_ = 0;
  nextAu_ = 0;
  rawPos_ = 0;
  wantStartRaw_ = 0;
  endRaw_ = 0;
  hasEndRaw_ = false;
  finished_ = false;
  failed_ = false;
  auPcm_.clear();
  queue_.clear();
  queuePos_ = 0;
  error_.clear();
  epochRawFrames_ = 0;
  stats_ = Mp4MovieAudioSourceStats{};
}

bool Mp4MovieAudioPcmSource::open(const Mp4Demuxer& demux,
                                  std::string* error) {
  close();
  // Every failed open() records lastError() as well as the optional out-param
  // so callers can inspect the source's diagnostic state uniformly.
  auto fail = [&](const std::string& message) {
    error_ = message;
    setError(error, message);
    return false;
  };
  if (!demux.isOpen()) {
    return fail("movie audio: demuxer is not open");
  }
  const Mp4AudioTrackInfo& audio = demux.audio();
  if (!audio.present || demux.audioSamples().empty()) {
    return fail("movie audio: movie has no audio track");
  }
  if (!audio.aacLc) {
    return fail("movie audio: unsupported audio codec '" + audio.codec +
                "' (only AAC-LC is supported)");
  }
  if (audio.audioSpecificConfig.empty()) {
    return fail("movie audio: missing AudioSpecificConfig");
  }
  std::string decoderError;
  if (!decoder_.open(audio.audioSpecificConfig, &decoderError)) {
    return fail("movie audio: " + decoderError);
  }
  decoderInfo_ = decoder_.info();
  const uint32_t sr =
      decoderInfo_.sampleRate != 0 ? decoderInfo_.sampleRate : audio.sampleRate;
  uint32_t ch =
      decoderInfo_.channels != 0 ? decoderInfo_.channels : audio.channels;
  if (ch == 0) ch = 2;
  if (sr != kMovieAudioSampleRate) {
    decoder_.close();
    return fail("movie audio: unsupported sample rate " + std::to_string(sr) +
                " (expected 48000)");
  }
  if (ch != kMovieAudioChannels) {
    decoder_.close();
    return fail("movie audio: unsupported channel count " +
                std::to_string(ch) + " (expected 2)");
  }
  const uint32_t frameSize =
      decoderInfo_.frameSize != 0 ? decoderInfo_.frameSize : 1024u;
  const uint32_t outputDelay = decoderInfo_.outputDelay != 0
                                   ? decoderInfo_.outputDelay
                                   : frameSize;

  demux_ = &demux;
  audioSpecificConfig_ = audio.audioSpecificConfig;
  audioSampleCount_ = static_cast<uint32_t>(demux.audioSamples().size());
  sampleRate_ = sr;
  channels_ = ch;
  frameSize_ = frameSize;
  outputDelay_ = outputDelay;
  // Presentation trim contract (matches tests/video/aac_decode_tests.cpp
  // decodeTrack): discard decoder outputDelay + edit-list media_time at the
  // head, then present exactly round(durationSeconds * sampleRate) frames.
  editMediaTime_ = static_cast<uint64_t>(audio.editMediaTime > 0
                                             ? audio.editMediaTime
                                             : 0);
  headTrim_ = static_cast<uint64_t>(outputDelay_) + editMediaTime_;
  targetFrames_ = 0;
  if (audio.durationSeconds > 0.0) {
    const double frames = audio.durationSeconds * static_cast<double>(sr);
    if (frames > 0.0 && frames < 1.0e15) {
      targetFrames_ = static_cast<uint64_t>(std::llround(frames));
    }
  }
  auPcm_.assign(static_cast<size_t>(kDecoderOutputFrames) * ch, 0);
  open_ = true;
  stats_ = Mp4MovieAudioSourceStats{};
  beginAtPresentationFrame(0);
  return true;
}

void Mp4MovieAudioPcmSource::beginAtPresentationFrame(
    uint64_t presentationFrame) {
  queue_.clear();
  queuePos_ = 0;
  failed_ = false;
  finished_ = false;
  error_.clear();
  epochRawFrames_ = 0;
  hasEndRaw_ = targetFrames_ != 0;
  if (!hasEndRaw_) {
    // Unknown container duration: clamp so headTrim_ + presentationFrame
    // cannot overflow uint64 (a seek with a huge finite mediaSeconds reaches
    // here as UINT64_MAX); past the last decodable access unit is EOF.
    const uint64_t fs = frameSize_ == 0 ? 1024u : frameSize_;
    const uint64_t decodedEnd =
        static_cast<uint64_t>(audioSampleCount_) * fs;
    const uint64_t maxPresentation =
        decodedEnd > headTrim_ ? decodedEnd - headTrim_ : 0;
    if (presentationFrame > maxPresentation) {
      presentationFrame = maxPresentation;
    }
  }
  wantStartRaw_ = headTrim_ + presentationFrame;
  positionFrames_ = presentationFrame;
  endRaw_ = hasEndRaw_ ? headTrim_ + targetFrames_
                       : std::numeric_limits<uint64_t>::max();
  if (hasEndRaw_ && presentationFrame >= targetFrames_) {
    nextAu_ = audioSampleCount_;
    rawPos_ = endRaw_;
    finished_ = true;
    return;
  }
  const uint64_t fs = frameSize_ == 0 ? 1024u : frameSize_;
  const uint64_t au0 = wantStartRaw_ / fs;
  const uint64_t preRoll =
      au0 < kSeekPreRollAccessUnits ? au0 : kSeekPreRollAccessUnits;
  const uint64_t startAu = au0 - preRoll;
  if (startAu >= audioSampleCount_) {
    // Seek past the last decodable access unit: decodeNextAccessUnit()
    // zero-pads up to the presentation end.
    nextAu_ = audioSampleCount_;
    rawPos_ = wantStartRaw_;
    return;
  }
  nextAu_ = static_cast<uint32_t>(startAu);
  rawPos_ = startAu * fs;
}

bool Mp4MovieAudioPcmSource::seekTo(double mediaSeconds, std::string* error) {
  if (!open_) {
    error_ = "movie audio: source is not open";
    setError(error, error_);
    return false;
  }
  if (!std::isfinite(mediaSeconds) || mediaSeconds < 0.0) {
    error_ = "movie audio: invalid seek time";
    setError(error, error_);
    return false;
  }
  const double framePos = mediaSeconds * static_cast<double>(sampleRate_);
  uint64_t presentationFrame = 0;
  if (framePos >= 9.0e15) {
    presentationFrame = std::numeric_limits<uint64_t>::max();
  } else {
    presentationFrame = static_cast<uint64_t>(std::llround(framePos));
  }
  if (hasEndRaw_ && presentationFrame > targetFrames_) {
    presentationFrame = targetFrames_;
  }
  // Reposition by reopening the decoder so MDCT overlap/filterbank state is
  // rebuilt by the pre-roll from a clean handle.
  decoder_.close();
  std::string decoderError;
  if (!decoder_.open(audioSpecificConfig_, &decoderError)) {
    // Fail closed and drop any buffered pre-seek audio so readPcm() cannot
    // emit stale frames after a failed seek.
    failed_ = true;
    finished_ = true;
    queue_.clear();
    queuePos_ = 0;
    error_ = "movie audio: seek reopen failed: " + decoderError;
    setError(error, error_);
    return false;
  }
  decoderInfo_ = decoder_.info();
  beginAtPresentationFrame(presentationFrame);
  ++stats_.seeks;
  return true;
}

bool Mp4MovieAudioPcmSource::decodeNextAccessUnit() {
  if (finished_ || failed_ || !open_ || demux_ == nullptr) return false;
  if (nextAu_ >= audioSampleCount_) {
    // Decoder output ended. Match decodeTrack(): zero-pad any final
    // encoder-padding gap up to the presentation length instead of looping
    // FDK flush (which returns zero frames forever).
    bool added = false;
    if (hasEndRaw_) {
      const uint64_t startAbs = std::max(rawPos_, wantStartRaw_);
      if (endRaw_ > startAbs) {
        const size_t frames = static_cast<size_t>(endRaw_ - startAbs);
        const size_t oldSize = queue_.size();
        queue_.resize(oldSize + frames * channels_, 0);
        rawPos_ = endRaw_;
        tailZeroFrames_ += frames;
        added = frames > 0;
      }
    }
    finished_ = true;
    return added;
  }
  const uint32_t index = nextAu_;
  const uint8_t* data = nullptr;
  uint32_t size = 0;
  std::string demuxError;
  if (!demux_->audioSampleData(index, &data, &size, &demuxError)) {
    failed_ = true;
    error_ = demuxError;
    return false;
  }
  const AacDecodeStatus st = decoder_.decodeAccessUnit(
      data, size, auPcm_.data(), kDecoderOutputFrames);
  if (!st.ok) {
    ++stats_.decodeErrors;
    failed_ = true;
    error_ = st.error.empty() ? "movie audio: AAC decode failed" : st.error;
    return false;
  }
  if (st.channels != channels_) {
    ++stats_.decodeErrors;
    failed_ = true;
    error_ = "movie audio: decoder channel count changed";
    return false;
  }
  ++nextAu_;
  ++stats_.decodedAccessUnits;
  const uint64_t frames = st.frames;
  const uint64_t rawStart = rawPos_;
  const uint64_t rawEnd = rawStart + frames;
  rawPos_ = rawEnd;
  epochRawFrames_ += frames;
  stats_.decodedRawFrames = epochRawFrames_;

  const uint64_t startAbs = std::max(rawStart, wantStartRaw_);
  const uint64_t endAbs = std::min(rawEnd, endRaw_);
  if (endAbs > startAbs) {
    const size_t firstFrame = static_cast<size_t>(startAbs - rawStart);
    const size_t countFrames = static_cast<size_t>(endAbs - startAbs);
    const size_t firstSample = firstFrame * channels_;
    const size_t sampleCount = countFrames * channels_;
    const size_t oldSize = queue_.size();
    queue_.resize(oldSize + sampleCount);
    std::memcpy(queue_.data() + oldSize, auPcm_.data() + firstSample,
                sampleCount * sizeof(int16_t));
  }
  if (hasEndRaw_ && rawPos_ >= endRaw_) finished_ = true;
  // Leave finished_ false when AUs ran out before the presentation end so
  // the next call can zero-pad the final encoder-padding gap.
  if (nextAu_ >= audioSampleCount_ && (!hasEndRaw_ || rawPos_ >= endRaw_)) {
    finished_ = true;
  }
  return true;
}

size_t Mp4MovieAudioPcmSource::readPcm(int16_t* dstStereo, size_t maxFrames) {
  if (!open_ || dstStereo == nullptr || maxFrames == 0 || channels_ == 0) {
    return 0;
  }
  size_t written = 0;
  while (written < maxFrames) {
    if (queuePos_ < queue_.size()) {
      const size_t queuedFrames = (queue_.size() - queuePos_) / channels_;
      const size_t take = std::min(queuedFrames, maxFrames - written);
      std::memcpy(dstStereo + written * channels_,
                  queue_.data() + queuePos_, take * channels_ * sizeof(int16_t));
      queuePos_ += take * channels_;
      written += take;
      positionFrames_ += take;
      if (queuePos_ >= queue_.size()) {
        queue_.clear();
        queuePos_ = 0;
      }
      continue;
    }
    if (atEnd()) break;
    if (!decodeNextAccessUnit()) break;
  }
  return written;
}

bool Mp4MovieAudioPcmSource::atEnd() const {
  if (!open_) return true;
  return (finished_ || failed_) && queuePos_ >= queue_.size();
}

}  // namespace dg::video
