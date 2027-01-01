// Host real MP4 video source (p74).
//
// Decodes the converted H.264/AAC MP4 movie pack (bundle-uniform720-v1 /
// analysis/video/prepared_movies_manifest.json) with the host FFmpeg CLI
// (libavformat/libavcodec/libswscale inside ffmpeg.exe; verified with FFmpeg
// 9.1). This is a real decode path, not a stub: every frame returned by
// readFrame() is an actual decoded picture from the MP4 stream, converted to
// the requested VideoInfo pixel format (RGBA8, YUV420p or NV12).
//
// Contract: implements dg::video::VideoSource so it plugs into VideoService
// through VideoBackendKind::Custom / VideoServiceConfig::sourceFactory and
// works with VideoPlayer/AvRuntime unchanged. PS4 uses the parallel
// Ps4VideoDecodeSource + Ps4VideoDecodeHook contract (p25/p63).
//
// Sequential decode: frames are streamed from a long-lived `ffmpeg -f rawvideo`
// pipe, one frame per readFrame() call. Random access: readFrame() to a frame
// index earlier than the next sequential frame restarts the decoder from frame
// 0 and skips forward; this is exact frame indexing at the cost of re-decoding
// (prepared movies are <= 973 frames at 720p). Frame index n is defined as the
// n-th decoded frame in presentation order (fps_mode passthrough), matching
// the VideoPlayer n/fps contract.
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <memory>
#include <string>
#include <vector>

#include "video_source.h"
#include "video_types.h"

namespace dg::video {

struct HostMp4Options {
  // Executables resolved through PATH (or absolute paths). Overridable for
  // deterministic CI caches.
  std::string ffmpegPath = "ffmpeg";
  std::string ffprobePath = "ffprobe";
  PixelFormat outputFormat = PixelFormat::Rgba8;
};

struct HostMp4Probe {
  std::string codecName;
  std::string pixelFormat;
  uint32_t width = 0;
  uint32_t height = 0;
  uint32_t fpsNumerator = 0;
  uint32_t fpsDenominator = 0;
  double fps = 0.0;
  uint32_t frameCount = 0;
  double durationSeconds = 0.0;
};

// Runs `ffprobe` on an MP4 and parses container/stream metadata. Returns false
// with *error set if the file is missing, ffprobe fails, or required fields
// (dimensions, fps, frame count) are absent.
bool probeHostMp4(const std::string& path, const HostMp4Options& options,
                  HostMp4Probe* out, std::string* error = nullptr);

// Streams decoded frames from an MP4 through ffmpeg. Not thread-safe.
class HostMp4VideoSource final : public VideoSource {
 public:
  explicit HostMp4VideoSource(HostMp4Options options = {});
  ~HostMp4VideoSource() override;

  HostMp4VideoSource(const HostMp4VideoSource&) = delete;
  HostMp4VideoSource& operator=(const HostMp4VideoSource&) = delete;

  bool open(const std::string& uri, std::string* error) override;
  void close() override;
  bool isOpen() const override;
  const VideoInfo& info() const override;
  bool readFrame(uint32_t frameIndex, std::vector<uint8_t>& outData,
                 std::string* error) override;
  const char* backendName() const noexcept override;
  bool isHardwareAccelerated() const noexcept override { return false; }

  // Probe metadata captured during open() (codec/pix_fmt/fps rational).
  const HostMp4Probe& probe() const noexcept;
  // Number of times the decoder process was (re)started (diagnostics/tests).
  uint64_t decoderStarts() const noexcept;
  // Number of frames read/decoded so far (including skipped frames).
  uint64_t framesDecoded() const noexcept;

 private:
  struct Impl;
  std::unique_ptr<Impl> impl_;
};

// Convenience factory matching VideoServiceConfig::sourceFactory.
std::unique_ptr<VideoSource> openHostMp4Source(const std::string& path,
                                               const HostMp4Options& options,
                                               std::string* error);

// Runs an external command (argv[0] + args) and captures its stdout bytes.
// Used by the host A/V path for ffprobe/ffmpeg invocations (movie audio PCM
// decode, probes). Returns false with *error set on spawn/I/O failure; the
// exit code is always written to *exitCode when non-null. Refuses outputs
// larger than maxOutputBytes.
bool runHostProcessCapture(const std::vector<std::string>& argv,
                           std::vector<uint8_t>* stdoutBytes, int* exitCode,
                           std::string* error = nullptr,
                           size_t maxOutputBytes = 512ull * 1024ull * 1024ull);

std::function<std::unique_ptr<VideoSource>(const std::string& resolvedPath,
                                           std::string* error)>
makeHostMp4UrlFactory(HostMp4Options options = {});

}  // namespace dg::video
