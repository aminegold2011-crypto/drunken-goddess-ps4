// Minimal in-tree ISO-BMFF (MP4) demuxer for PS4 video playback (task p25).
//
// Parses exactly what the recovered host-prepared movie pack needs and
// nothing else:
//   * moov/mvhd, trak/tkhd/edts/mdia(mdhd,hdlr,minf/stbl)
//   * H.264 video track (avc1/avc3) with avcC SPS/PPS + NAL length size
//   * AAC audio track (mp4a) with esds AudioSpecificConfig metadata
//   * stsd/stts/ctts/stss/stsz/stsc/stco/co64 sample tables
//
// No codec libraries, no platform APIs and no dynamic allocation beyond
// std::vector, so the same source compiles for host tests and Orbis.
// All input bounds are checked; malformed or unsupported files fail with a
// diagnostic instead of reading out of bounds.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

namespace dg::video {

struct Mp4Sample {
  uint64_t offset = 0;      // absolute byte offset in the file
  uint32_t size = 0;        // sample size in bytes
  int64_t dts = 0;          // decode timestamp in media timescale ticks
  int64_t pts = 0;          // dts + composition offset (media ticks)
  uint32_t duration = 0;    // sample duration in media timescale ticks
  bool keyframe = false;    // sync sample (stss; all true when stss absent)
};

struct Mp4VideoTrackInfo {
  bool present = false;
  std::string codec;  // "avc1" or "avc3"
  std::string handler;
  uint32_t trackId = 0;
  uint32_t width = 0;
  uint32_t height = 0;
  uint32_t timescale = 0;
  uint32_t sampleCount = 0;
  uint32_t keyframeCount = 0;
  uint64_t totalDurationTicks = 0;
  double durationSeconds = 0.0;
  double fps = 0.0;
  uint8_t nalLengthSize = 4;
  int64_t editMediaTime = 0;  // first elst media_time (media ticks, 0 if none)
  std::vector<std::vector<uint8_t>> sps;
  std::vector<std::vector<uint8_t>> pps;
};

struct Mp4AudioTrackInfo {
  bool present = false;
  std::string codec;  // "aac-lc", "aac" or "mp4a"
  std::string handler;
  uint32_t trackId = 0;
  uint32_t timescale = 0;
  uint32_t sampleCount = 0;
  uint32_t sampleRate = 0;
  uint32_t channels = 0;
  uint32_t audioObjectType = 0;
  bool aacLc = false;
  int64_t editMediaTime = 0;  // first elst media_time (media ticks, 0 if none)
  // First elst segment_duration converted to seconds with the mvhd movie
  // timescale (0 when the track has no edit list). This is the presentation
  // length: for AAC it excludes encoder padding after the last sample.
  double editDurationSeconds = 0.0;
  // Raw AudioSpecificConfig bytes from the esds DecoderSpecificInfo
  // (passed unchanged to aacDecoder_ConfigRaw / the AAC decoder).
  std::vector<uint8_t> audioSpecificConfig;
  // Presentation duration (editDurationSeconds when an edit list is present,
  // otherwise the mdhd track duration; never the sum of padded AU durations).
  double durationSeconds = 0.0;
};

class Mp4Demuxer {
 public:
  Mp4Demuxer() = default;
  ~Mp4Demuxer();

  Mp4Demuxer(const Mp4Demuxer&) = delete;
  Mp4Demuxer& operator=(const Mp4Demuxer&) = delete;

  // Reads and parses an MP4 file from disk. `path` is a host/console
  // filesystem path (no URI schemes).
  bool openFile(const std::string& path, std::string* error = nullptr);
  // Parses an in-memory MP4 image (copied into the demuxer).
  bool openMemory(const uint8_t* data, size_t size,
                  std::string* error = nullptr);
  void close();
  bool isOpen() const noexcept { return open_; }

  const std::string& majorBrand() const noexcept { return majorBrand_; }
  const Mp4VideoTrackInfo& video() const noexcept { return video_; }
  const Mp4AudioTrackInfo& audio() const noexcept { return audio_; }
  const std::vector<Mp4Sample>& videoSamples() const noexcept {
    return samples_;
  }
  // Audio sample table (empty when the file has no AAC/mp4a track).
  const std::vector<Mp4Sample>& audioSamples() const noexcept {
    return audioSamples_;
  }
  const uint8_t* data() const noexcept { return data_.data(); }
  size_t size() const noexcept { return data_.size(); }

  // Returns a non-owning pointer to the raw bytes of video sample `index`
  // (length-prefixed H.264 NAL units). Pointer stays valid until close().
  bool videoSampleData(uint32_t index, const uint8_t** data,
                       uint32_t* size,
                       std::string* error = nullptr) const;
  bool readVideoSample(uint32_t index, std::vector<uint8_t>* out,
                       std::string* error = nullptr) const;

  // Returns a non-owning pointer to the raw bytes of audio sample `index`
  // (a single raw AAC access unit, no ADTS header). Pointer stays valid
  // until close().
  bool audioSampleData(uint32_t index, const uint8_t** data, uint32_t* size,
                       std::string* error = nullptr) const;
  bool readAudioSample(uint32_t index, std::vector<uint8_t>* out,
                       std::string* error = nullptr) const;

  // Largest keyframe sample index <= index. Returns 0 when there is no
  // sync sample at or before index.
  uint32_t keyframeAtOrBefore(uint32_t index) const noexcept;
  double videoPtsSeconds(uint32_t index) const noexcept;
  double videoDtsSeconds(uint32_t index) const noexcept;
  // Audio presentation/decode time in seconds relative to the track edit
  // list (elst media_time subtracted, matching videoPtsSeconds semantics).
  double audioPtsSeconds(uint32_t index) const noexcept;
  double audioDtsSeconds(uint32_t index) const noexcept;

 private:
  bool parse(std::string* error);

  std::vector<uint8_t> data_;
  bool open_ = false;
  std::string majorBrand_;
  Mp4VideoTrackInfo video_;
  Mp4AudioTrackInfo audio_;
  std::vector<Mp4Sample> samples_;
  std::vector<Mp4Sample> audioSamples_;
};

}  // namespace dg::video
