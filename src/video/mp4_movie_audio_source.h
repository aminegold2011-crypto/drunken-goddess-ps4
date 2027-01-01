// MP4 movie audio PCM source for PS4 movie playback (task fix05).
//
// Adapts an opened Mp4Demuxer + the in-tree FDK-AAC wrapper (AacDecoder) to
// the MovieAudioPcmSource interface consumed by MovieAudioGrainFeeder
// (movie_audio_output.h). The source owns the emitted stream layout:
//
//   * Head trim: decoded samples [0, outputDelay + editMediaTime) are the
//     AAC-LC decoder priming plus the track edit-list media_time. Originals
//     carry editMediaTime=0 (trim 1024); the prepared uniform720 pack carries
//     editMediaTime=1024 (trim 2048). This matches decodeTrack() in
//     tests/video/aac_decode_tests.cpp (the AAC PCM golden oracle).
//   * Presentation length: llround(audio().durationSeconds * sampleRate)
//     frames (tkhd/elst presentation length). Decoder output beyond that
//     length (encoder padding) is clipped; a shorter decoded tail is zero
//     padded (no FDK flush loop: AACDEC_FLUSH returns zero frames forever).
//   * seekTo(t): repositions to presentation frame round(t * sampleRate) by
//     reopening the decoder and pre-rolling up to 8 access units earlier so
//     MDCT overlap / synthesis filterbank state matches continuous decoding,
//     then discarding raw samples before the target frame.
//
// Threading: like the other MovieAudioPcmSource implementations, readPcm() and
// atEnd() are called on the audio callback thread while seekTo() is issued by
// the game thread; MovieAudioGrainFeeder serializes both under its grain lock.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "aac_decoder.h"
#include "movie_audio_output.h"
#include "mp4_demuxer.h"

namespace dg::video {

struct Mp4MovieAudioSourceStats {
  uint64_t seeks = 0;
  uint64_t decodedAccessUnits = 0;
  uint64_t decodedRawFrames = 0;   // decoder output before trim (this epoch)
  uint64_t decodeErrors = 0;
};

class Mp4MovieAudioPcmSource final : public MovieAudioPcmSource {
 public:
  Mp4MovieAudioPcmSource();
  ~Mp4MovieAudioPcmSource() override;

  Mp4MovieAudioPcmSource(const Mp4MovieAudioPcmSource&) = delete;
  Mp4MovieAudioPcmSource& operator=(const Mp4MovieAudioPcmSource&) = delete;

  // Opens the demuxer's AAC-LC track and the decoder. Fails closed when the
  // demuxer has no audio track, the AudioSpecificConfig is missing/not
  // AAC-LC, the decoder is not compiled in, or the track is not 48 kHz
  // stereo (the PS4 AudioOut device format; no resampling is done here).
  // The demuxer must stay alive and open while the source is used.
  bool open(const Mp4Demuxer& demux, std::string* error = nullptr);
  void close();
  bool isOpen() const noexcept { return open_; }

  // Presentation facts. Valid after open().
  uint32_t sampleRate() const noexcept { return sampleRate_; }
  uint32_t channels() const noexcept { return channels_; }
  uint32_t frameSize() const noexcept { return frameSize_; }       // 1024
  uint32_t outputDelay() const noexcept { return outputDelay_; }   // 1024
  uint64_t headTrimFrames() const noexcept { return headTrim_; }
  uint64_t totalPresentationFrames() const noexcept { return targetFrames_; }
  uint32_t accessUnitCount() const noexcept { return audioSampleCount_; }
  const AacDecoderInfo& decoderInfo() const noexcept { return decoderInfo_; }
  const Mp4MovieAudioSourceStats& stats() const noexcept { return stats_; }
  const std::string& lastError() const noexcept { return error_; }

  // Diagnostics used by MovieAudioPlayback/VideoService reports and tests.
  // framesDelivered()/tailZeroFrames() are cumulative since open();
  // timelinePositionFrames() is the presentation-frame cursor of the current
  // epoch (reset by seekTo()).
  uint64_t editMediaTime() const noexcept { return editMediaTime_; }
  uint64_t framesDelivered() const noexcept { return framesDelivered_; }
  uint64_t timelinePositionFrames() const noexcept {
    return timelinePositionFrames_;
  }
  uint64_t tailZeroFrames() const noexcept { return tailZeroFrames_; }
  uint64_t accessUnitsDecoded() const noexcept {
    return stats_.decodedAccessUnits;
  }
  uint64_t decodeErrors() const noexcept { return stats_.decodeErrors; }
  uint64_t seeks() const noexcept { return stats_.seeks; }

  // MovieAudioPcmSource.
  bool seekTo(double mediaSeconds, std::string* error) override;
  size_t readPcm(int16_t* dstStereo, size_t maxFrames) override;
  bool atEnd() const override;

 private:
  bool decodeNextAccessUnit();
  void beginAtPresentationFrame(uint64_t presentationFrame);
  void drainQueue(int16_t* dstStereo, size_t maxFrames, size_t* written);

  const Mp4Demuxer* demux_ = nullptr;
  AacDecoder decoder_;
  AacDecoderInfo decoderInfo_{};
  bool open_ = false;

  std::vector<uint8_t> audioSpecificConfig_;
  uint32_t audioSampleCount_ = 0;
  uint32_t sampleRate_ = 0;
  uint32_t channels_ = 0;
  uint32_t frameSize_ = 0;
  uint32_t outputDelay_ = 0;
  uint64_t headTrim_ = 0;
  uint64_t editMediaTime_ = 0;
  uint64_t targetFrames_ = 0;  // 0 = container reports no duration
  uint64_t framesDelivered_ = 0;
  uint64_t timelinePositionFrames_ = 0;
  uint64_t tailZeroFrames_ = 0;

  // Stream cursor for the current epoch.
  uint32_t nextAu_ = 0;
  uint64_t rawPos_ = 0;        // absolute raw frame index of next AU output
  uint64_t wantStartRaw_ = 0;  // absolute raw index of presentation frame 0
  uint64_t endRaw_ = 0;        // absolute raw index where presentation ends
  bool hasEndRaw_ = false;
  bool finished_ = false;
  bool failed_ = false;

  std::vector<int16_t> auPcm_;
  std::vector<int16_t> queue_;
  size_t queuePos_ = 0;
  std::string error_;
  Mp4MovieAudioSourceStats stats_;
  uint64_t epochRawFrames_ = 0;
};

}  // namespace dg::video
