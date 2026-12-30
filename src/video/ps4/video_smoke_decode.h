// FFmpeg-backed H.264/AAC decode core for the PS4 video decode smoke (p63).
//
// Compiled for both the Orbis smoke ELF and the host-side decode test from the
// same sources. It uses only libavformat/libavcodec/libswresample (FFmpeg
// 6.1.6, pinned and cross-built by scripts/ps4/ci/build-ffmpeg-orbis.sh) and
// dg_video's explicit BT.709 limited-range converter. No decode stubs and no
// clean-room frame synthesis: every frame returned here comes from the real
// H.264 bitstream in the converted uniform720 MP4 sample.
#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "video/video_types.h"

namespace dg::video::smoke {

// One decoded video frame view. Plane pointers reference the decoder's
// AVFrame and stay valid until the next nextVideoFrame() call on that decoder.
struct SmokeVideoFrame {
  uint32_t width = 0;
  uint32_t height = 0;
  // FFmpeg AVPixelFormat. The smoke accepts AV_PIX_FMT_YUV420P (0), which is
  // what all 85 original / converted movies decode to.
  int pixelFormat = -1;
  const uint8_t* plane[3] = {nullptr, nullptr, nullptr};
  int stride[3] = {0, 0, 0};  // bytes per row (FFmpeg linesize), positive
  int planeHeight[3] = {0, 0, 0};
  int64_t pts = 0;            // raw stream pts (AV_NOPTS_VALUE if absent)
  bool hasPts = false;
  double ptsSeconds = 0.0;    // pts relative to the first decoded frame
  uint32_t index = 0;         // 0-based decode/presentation order
  bool keyframe = false;
};

// Decodes one MP4 file's video stream (H.264) in presentation order.
class SmokeVideoDecoder final {
 public:
  SmokeVideoDecoder();
  ~SmokeVideoDecoder();
  SmokeVideoDecoder(const SmokeVideoDecoder&) = delete;
  SmokeVideoDecoder& operator=(const SmokeVideoDecoder&) = delete;

  bool open(const std::string& path, std::string* error);
  void close();
  bool isOpen() const noexcept { return open_; }

  const std::string& path() const noexcept { return path_; }
  const std::string& codecName() const noexcept { return codecName_; }
  const std::string& pixelFormatName() const noexcept { return pixelFormatName_; }
  uint32_t width() const noexcept { return width_; }
  uint32_t height() const noexcept { return height_; }
  double fps() const noexcept { return fps_; }
  uint32_t declaredFrameCount() const noexcept { return declaredFrames_; }
  double durationSeconds() const noexcept { return durationSeconds_; }
  int64_t startPts() const noexcept { return startPts_; }
  bool hasStreamStartTime() const noexcept { return hasStreamStartTime_; }

  // Returns 1 with *out filled, 0 at end of stream, -1 on error (*error set).
  int nextVideoFrame(SmokeVideoFrame* out, std::string* error);

  // Builds a strided VideoFrameView over the decoded planes (Yuv420p only).
  // Rejects non-positive/too-small linesizes, odd dimensions and unsupported
  // pixel formats; data pointers must be non-null.
  static bool makeFrameView(const SmokeVideoFrame& frame,
                            VideoFrameView* out, std::string* error);

  // Converts a decoded frame to tightly packed RGBA8 using dg_video's
  // fixed-point BT.709 limited-range converter (Y 16..235, chroma 16..240 ->
  // full-range RGB, alpha 255). Rows are read with the frame's real linesize
  // (stride), so decoder row padding never leaks into the output.
  static bool frameToRgba8(const SmokeVideoFrame& frame,
                           std::vector<uint8_t>* outRgba, std::string* error);

 private:
  struct Impl;
  std::unique_ptr<Impl> impl_;
  bool open_ = false;
  std::string path_;
  std::string codecName_;
  std::string pixelFormatName_;
  uint32_t width_ = 0;
  uint32_t height_ = 0;
  double fps_ = 0.0;
  uint32_t declaredFrames_ = 0;
  double durationSeconds_ = 0.0;
  int64_t startPts_ = 0;
  bool hasStreamStartTime_ = false;
  uint32_t decodedCount_ = 0;
  bool firstPtsSet_ = false;
  int64_t firstPts_ = 0;
};

// One decoded AAC chunk converted to interleaved stereo S16 at 48 kHz.
struct SmokeAudioChunk {
  std::vector<int16_t> pcm;  // interleaved L,R (pcm.size() == frames * 2)
  uint32_t frames = 0;       // stereo frames (samples per channel)
  double ptsSeconds = 0.0;   // relative to the first decoded audio frame
  int64_t pts = 0;
  bool hasPts = false;
};

// Decodes the AAC-LC 48 kHz stereo track to PCM S16 (libswresample) for the
// A/V clock hook. Files without an audio stream report ok=false with a
// "no audio stream" diagnostic from open(); callers treat that as the
// documented video-only fallback (movie index 51).
class SmokeAudioDecoder final {
 public:
  SmokeAudioDecoder();
  ~SmokeAudioDecoder();
  SmokeAudioDecoder(const SmokeAudioDecoder&) = delete;
  SmokeAudioDecoder& operator=(const SmokeAudioDecoder&) = delete;

  bool open(const std::string& path, std::string* error);
  void close();
  bool isOpen() const noexcept { return open_; }

  const std::string& codecName() const noexcept { return codecName_; }
  int sampleRate() const noexcept { return sampleRate_; }
  int channels() const noexcept { return channels_; }
  uint32_t declaredFrameCount() const noexcept { return declaredFrames_; }

  // Decodes the whole audio stream into PCM chunks. On success *chunks may be
  // empty only if the stream truly had no decodable frames (returns false).
  bool decodeAll(std::vector<SmokeAudioChunk>* chunks, std::string* error);

 private:
  struct Impl;
  std::unique_ptr<Impl> impl_;
  bool open_ = false;
  std::string codecName_;
  int sampleRate_ = 0;
  int channels_ = 0;
  uint32_t declaredFrames_ = 0;
  bool firstPtsSet_ = false;
  int64_t firstPts_ = 0;
};

}  // namespace dg::video::smoke
