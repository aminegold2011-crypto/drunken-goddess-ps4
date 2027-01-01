// Production MovieAudioPcmSource backed by the in-tree Mp4Demuxer + AAC-LC
// decoder wrapper (task fix05, agent-43 helper).
//
// A movie's AAC audio track is presented on the movie timeline:
//   * t = 0 is the first presented audio frame: the decoder priming delay
//     (AacDecoderInfo::outputDelay, 1024 frames on the shipping originals)
//     plus any positive audio edit-list media_time (1024 frames on the
//     prepared uniform720 pack) are trimmed at the head;
//   * the stream is clipped or zero-padded at the tail to the track
//     presentation duration round(audio().durationSeconds * sampleRate);
//   * seekTo() reopens the decoder and starts two access units early so the
//     FDK-AAC filterbank/MDCT overlap state reproduces the continuous decode
//     bit-exactly from the requested frame (verified in
//     tests/video/mp4_movie_audio_source_tests.cpp);
//   * unsupported tracks (no audio track, non AAC-LC, non 48 kHz stereo,
//     empty AudioSpecificConfig, decoder not compiled, decode errors) fail
//     closed with a diagnostic instead of emitting fabricated PCM.
//
// Threading: one audio thread calls readPcm(); repositioning (open/close/
// seekTo) happens on the control thread. MovieAudioGrainFeeder serializes all
// of them with its own lock, so direct callers must do the same.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

#include "aac_decoder.h"
#include "mp4_demuxer.h"
#include "movie_audio_output.h"

namespace dg::video {

struct Mp4MovieAudioSourceInfo {
  bool open = false;
  uint32_t sampleRate = 0;
  uint32_t channels = 0;
  uint32_t frameSize = 0;       // PCM frames per AAC access unit (1024 AAC-LC)
  uint32_t outputDelay = 0;     // decoder priming delay at stream start
  uint64_t editMediaTime = 0;   // positive audio edit-list media_time (ticks)
  uint64_t headTrimFrames = 0;  // outputDelay + editMediaTime removed at head
  double durationSeconds = 0.0; // demuxer presentation duration
  uint64_t presentedFrames = 0; // timeline length round(duration * sampleRate)
  uint32_t accessUnits = 0;     // audio sample count in the MP4
};

class Mp4MovieAudioPcmSource final : public MovieAudioPcmSource {
 public:
  // FDK-AAC emits at most 2048 PCM frames per access unit (AAC-LC: 1024).
  static constexpr uint32_t kMaxFramesPerAccessUnit = 2048;
  // Fresh FDK decoders need two access units before their output matches the
  // continuous decode bit-exactly (measured against the shipping originals:
  // output block i >= 2 of a restart at AU k equals continuous block k + i).
  static constexpr uint32_t kSeekPrerollAccessUnits = 2;

  Mp4MovieAudioPcmSource();
  ~Mp4MovieAudioPcmSource() override;

  Mp4MovieAudioPcmSource(const Mp4MovieAudioPcmSource&) = delete;
  Mp4MovieAudioPcmSource& operator=(const Mp4MovieAudioPcmSource&) = delete;

  // Opens an MP4 file, requires a decodable AAC-LC 48 kHz stereo audio track
  // and positions the stream at t = 0. On failure the source is closed and
  // *error explains why.
  bool open(const std::string& path, std::string* error = nullptr);
  void close() noexcept;
  bool isOpen() const noexcept { return open_; }

  // MovieAudioPcmSource.
  bool seekTo(double mediaSeconds, std::string* error = nullptr) override;
  size_t readPcm(int16_t* dstStereo, size_t maxFrames) override;
  bool atEnd() const override;

  const Mp4MovieAudioSourceInfo& info() const noexcept { return info_; }
  const std::string& path() const noexcept { return path_; }
  const std::string& lastError() const noexcept { return lastError_; }
  bool failed() const noexcept { return failed_; }

  // Diagnostics (cumulative since open()).
  uint64_t framesDelivered() const noexcept { return framesDelivered_; }
  uint64_t timelinePositionFrames() const noexcept {
    return nextTimelineFrame_;
  }
  uint64_t accessUnitsDecoded() const noexcept {
    return accessUnitsDecoded_;
  }
  uint64_t decodeErrors() const noexcept { return decodeErrors_; }
  uint64_t seeks() const noexcept { return seekCount_; }
  uint64_t tailZeroFrames() const noexcept { return tailZeroFrames_; }

 private:
  bool fail(const std::string& message, std::string* error);
  bool openDecoderLocked(std::string* error);
  bool beginAtTimelineFrameLocked(uint64_t timelineFrame,
                                  std::string* error);
  bool decodeNextAccessUnitLocked();
  void clearPendingLocked() noexcept;
  size_t pendingFramesLocked() const noexcept;

  Mp4Demuxer demux_;
  AacDecoder decoder_;
  std::string path_;
  std::vector<uint8_t> audioSpecificConfig_;
  Mp4MovieAudioSourceInfo info_;

  std::vector<int16_t> decodeScratch_;
  std::vector<int16_t> pending_;
  size_t pendingOffsetFrames_ = 0;

  uint32_t frameSize_ = 0;
  uint64_t headTrimFrames_ = 0;
  uint64_t totalFrames_ = 0;
  uint64_t nextTimelineFrame_ = 0;
  uint32_t accessUnitCount_ = 0;
  uint32_t nextAccessUnit_ = 0;
  uint64_t skipRawFrames_ = 0;
  uint64_t rawEmittedFrames_ = 0;

  bool open_ = false;
  bool failed_ = false;
  std::string lastError_;

  uint64_t framesDelivered_ = 0;
  uint64_t accessUnitsDecoded_ = 0;
  uint64_t decodeErrors_ = 0;
  uint64_t seekCount_ = 0;
  uint64_t tailZeroFrames_ = 0;
};

}  // namespace dg::video
