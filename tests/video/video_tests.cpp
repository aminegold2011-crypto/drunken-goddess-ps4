// Host tests for src/video: playback interface, directory/DGFV host sources,
// audio-clock sync, loop/seek timing, uploader contract and PS4 decode hook.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <memory>
#include <string>
#include <vector>

#include "audio_clock.h"
#include "host_sources.h"
#include "ps4_decode_hook.h"
#include "ps4_ffmpeg_hook.h"
#include "ps4_openh264_hook.h"
#include "video_player.h"
#include "video_source.h"
#include "video_types.h"
#include "video_uploader.h"

namespace fs = std::filesystem;
using namespace dg::video;

namespace {

int g_checks = 0;
int g_failures = 0;
std::string g_currentTest;
std::string g_timingReport;

void reportFailure(const char* file, int line, const std::string& expression,
                   const std::string& detail) {
  ++g_failures;
  std::cerr << "FAIL [" << g_currentTest << "] " << file << ":" << line
            << ": " << expression;
  if (!detail.empty()) {
    std::cerr << " -- " << detail;
  }
  std::cerr << "\n";
}

#define CHECK(expr)                                                     \
  do {                                                                  \
    ++g_checks;                                                         \
    if (!(expr)) {                                                      \
      reportFailure(__FILE__, __LINE__, #expr, std::string());          \
    }                                                                   \
  } while (false)

#define CHECK_MSG(expr, detailExpr)                                     \
  do {                                                                  \
    ++g_checks;                                                         \
    if (!(expr)) {                                                      \
      reportFailure(__FILE__, __LINE__, #expr, (detailExpr));           \
    }                                                                   \
  } while (false)

void checkNear(double actual, double expected, double tolerance,
               const char* expr, const char* file, int line) {
  ++g_checks;
  if (!(std::fabs(actual - expected) <= tolerance)) {
    reportFailure(file, line, expr,
                  "actual=" + std::to_string(actual) +
                      " expected=" + std::to_string(expected) +
                      " tol=" + std::to_string(tolerance));
  }
}

#define CHECK_NEAR(actual, expected, tol) \
  checkNear((actual), (expected), (tol), #actual " ~= " #expected, __FILE__, __LINE__)

struct TempDir {
  fs::path path;
  TempDir() {
    static uint64_t counter = 0;
    ++counter;
    const auto stamp =
        std::chrono::steady_clock::now().time_since_epoch().count();
    path = fs::temp_directory_path() /
           ("dg_video_tests_" + std::to_string(stamp) + "_" +
            std::to_string(counter));
    std::error_code ec;
    fs::create_directories(path, ec);
  }
  ~TempDir() {
    std::error_code ec;
    fs::remove_all(path, ec);
  }
  TempDir(const TempDir&) = delete;
  TempDir& operator=(const TempDir&) = delete;
};

std::vector<uint8_t> makeFramePixels(uint32_t frameIndex, uint32_t width,
                                     uint32_t height) {
  std::vector<uint8_t> out(static_cast<size_t>(width) * height * 4);
  for (uint32_t y = 0; y < height; ++y) {
    for (uint32_t x = 0; x < width; ++x) {
      const uint32_t pixel = y * width + x;
      const size_t base = static_cast<size_t>(pixel) * 4;
      out[base + 0] = static_cast<uint8_t>((frameIndex * 37 + pixel * 3 + 11) & 0xFF);
      out[base + 1] = static_cast<uint8_t>((frameIndex * 91 + y * 17 + 7) & 0xFF);
      out[base + 2] = static_cast<uint8_t>((pixel * 13 + frameIndex * 5 + 23) & 0xFF);
      out[base + 3] = 255;
    }
  }
  return out;
}

std::string frameFileName(uint32_t index) {
  std::string name;
  std::string error;
  formatFramePattern("frame_%06u.rgba", index, &name, &error);
  return name;
}

void writeBinaryFile(const fs::path& path, const std::vector<uint8_t>& bytes) {
  std::ofstream out(path, std::ios::binary | std::ios::trunc);
  out.write(reinterpret_cast<const char*>(bytes.data()),
            static_cast<std::streamsize>(bytes.size()));
}

bool writeFrameDirectory(const fs::path& dir, uint32_t width, uint32_t height,
                         uint32_t frameCount, bool writeManifest = false,
                         const std::string& manifestFps = "24") {
  std::error_code ec;
  fs::create_directories(dir, ec);
  for (uint32_t i = 0; i < frameCount; ++i) {
    writeBinaryFile(dir / frameFileName(i),
                    makeFramePixels(i, width, height));
  }
  if (writeManifest) {
    std::ofstream out(dir / "sequence.dgseq", std::ios::binary | std::ios::trunc);
    if (!out) {
      return false;
    }
    out << "DGFSEQ 1\n"
        << "width=" << width << "\n"
        << "height=" << height << "\n"
        << "fps=" << manifestFps << "\n"
        << "frames=" << frameCount << "\n"
        << "pattern=frame_%06u.rgba\n"
        << "format=rgba8\n";
  }
  return true;
}

bool uploaderMatchesFrame(const MemoryFrameUploader& uploader,
                          uint32_t frameIndex, uint32_t width,
                          uint32_t height) {
  const std::vector<uint8_t> expected =
      makeFramePixels(frameIndex, width, height);
  return uploader.hasFrame() && uploader.lastFrameIndex() == frameIndex &&
         uploader.width() == width && uploader.height() == height &&
         uploader.rgba() == expected;
}

bool openPlayerWithDirectory(VideoPlayer& player, MemoryFrameUploader& uploader,
                             const fs::path& dir, uint32_t width,
                             uint32_t height, double fps,
                             const PlaybackOptions& options,
                             AudioClock* clock, std::string* error) {
  DirectoryFrameHints hints;
  hints.width = width;
  hints.height = height;
  hints.fps = fps;
  std::unique_ptr<VideoSource> source =
      openHostDirectorySource(dir.string(), hints, error);
  if (!source) {
    return false;
  }
  return player.open(std::move(source), dir.string(), options, &uploader, clock,
                     error);
}

void patchU32(std::vector<uint8_t>& bytes, size_t offset, uint32_t value) {
  bytes[offset + 0] = static_cast<uint8_t>(value & 0xFF);
  bytes[offset + 1] = static_cast<uint8_t>((value >> 8) & 0xFF);
  bytes[offset + 2] = static_cast<uint8_t>((value >> 16) & 0xFF);
  bytes[offset + 3] = static_cast<uint8_t>((value >> 24) & 0xFF);
}

std::vector<uint8_t> readBinaryFile(const fs::path& path) {
  std::ifstream in(path, std::ios::binary);
  return std::vector<uint8_t>(std::istreambuf_iterator<char>(in),
                              std::istreambuf_iterator<char>());
}

// Failing uploader wrapper used to verify retry semantics and close callback.
class FailingUploader final : public VideoFrameUploader {
 public:
  explicit FailingUploader(int failuresBeforeSuccess)
      : remainingFailures_(failuresBeforeSuccess) {}

  bool upload(const VideoFrameView& frame, std::string* error) override {
    ++uploadCalls;
    if (remainingFailures_ > 0) {
      --remainingFailures_;
      if (error != nullptr) {
        *error = "simulated upload failure";
      }
      return false;
    }
    return inner.upload(frame, error);
  }

  void onVideoClosed() override {
    closedCount++;
    inner.onVideoClosed();
  }

  MemoryFrameUploader inner;
  uint64_t uploadCalls = 0;
  int closedCount = 0;

 private:
  int remainingFailures_ = 0;
};

// Minimal VideoSource used to probe open() validation paths. close() writes
// an external flag because VideoPlayer destroys the source on open failure.
class InvalidInfoSource final : public VideoSource {
 public:
  explicit InvalidInfoSource(bool* closedFlag) : closedFlag_(closedFlag) {}
  bool open(const std::string&, std::string*) override {
    open_ = true;
    return true;
  }
  void close() override {
    open_ = false;
    if (closedFlag_ != nullptr) {
      *closedFlag_ = true;
    }
  }
  bool isOpen() const override { return open_; }
  const VideoInfo& info() const override { return info_; }
  bool readFrame(uint32_t, std::vector<uint8_t>&, std::string*) override {
    return false;
  }
  const char* backendName() const noexcept override { return "invalid-info"; }

  bool open_ = false;
  bool* closedFlag_ = nullptr;
  VideoInfo info_;  // invalid (zero dimensions)
};

// Configurable fake PS4 decode hook to verify Ps4VideoDecodeSource end to end.
class FakePs4Hook final : public Ps4VideoDecodeHook {
 public:
  Ps4DecodeCapabilities queryCapabilities() const override {
    Ps4DecodeCapabilities caps;
    caps.hardwareDecodeAvailable = true;
    caps.softwareDecodeAvailable = false;
    caps.supportsSeek = true;
    caps.outputsRgba8 = true;
    caps.detail = "fake hardware hook for adapter test";
    return caps;
  }

  bool open(const Ps4DecoderConfig& config, VideoInfo* outInfo,
            std::string* error) override {
    lastConfig = config;
    if (returnInvalidInfo) {
      *outInfo = VideoInfo{};
      return true;
    }
    if (!openSucceeds) {
      if (error != nullptr) {
        *error = "fake hook open failure";
      }
      return false;
    }
    info_.width = 4;
    info_.height = 3;
    info_.fps = 10.0;
    info_.frameCount = 3;
    info_.format = PixelFormat::Rgba8;
    *outInfo = info_;
    open_ = true;
    return true;
  }

  bool readFrame(uint32_t frameIndex, std::vector<uint8_t>& outRgba,
                 std::string* error) override {
    if (!open_) {
      if (error != nullptr) {
        *error = "fake hook not open";
      }
      return false;
    }
    outRgba = makeFramePixels(frameIndex, info_.width, info_.height);
    if (returnWrongFrameSize) {
      outRgba.pop_back();
    }
    return true;
  }

  void close() override {
    open_ = false;
    closeCalls++;
    if (externalCloseCalls != nullptr) {
      ++(*externalCloseCalls);
    }
  }
  bool isOpen() const override { return open_; }
  const VideoInfo& info() const override { return info_; }
  const char* backendName() const noexcept override { return "fake-ps4-hw"; }

  bool openSucceeds = true;
  bool returnInvalidInfo = false;
  bool returnWrongFrameSize = false;
  bool open_ = false;
  int closeCalls = 0;
  int* externalCloseCalls = nullptr;
  Ps4DecoderConfig lastConfig;
  VideoInfo info_;
};

// ---------------------------------------------------------------------------
void testTypesNamesAndHelpers() {
  g_currentTest = "types_names_and_helpers";
  VideoInfo info;
  CHECK(!info.valid());
  info.width = 8;
  info.height = 6;
  info.fps = 24.0;
  info.frameCount = 12;
  CHECK(info.valid());
  CHECK(info.strideBytes() == 32);
  CHECK(info.frameBytes() == 8u * 6u * 4u);
  CHECK_NEAR(info.durationSeconds(), 0.5, 1e-12);
  CHECK(std::string(pixelFormatName(PixelFormat::Rgba8)) == "rgba8");
  CHECK(bytesPerPixel(PixelFormat::Rgba8) == 4);
  CHECK(std::string(playbackStateName(PlaybackState::Closed)) == "closed");
  CHECK(std::string(playbackStateName(PlaybackState::Paused)) == "paused");
  CHECK(std::string(playbackStateName(PlaybackState::Playing)) == "playing");
  CHECK(std::string(playbackStateName(PlaybackState::Ended)) == "ended");
  CHECK(std::string(clockSourceName(ClockSource::None)) == "none");
  CHECK(std::string(clockSourceName(ClockSource::Wall)) == "wall");
  CHECK(std::string(clockSourceName(ClockSource::Audio)) == "audio");

  VideoInfo bad = info;
  bad.fps = 0.0;
  CHECK(!bad.valid());
  bad = info;
  bad.frameCount = 0;
  CHECK(!bad.valid());
  bad = info;
  bad.width = 0;
  CHECK(!bad.valid());
  bad = info;
  bad.fps = std::nan("");
  CHECK(!bad.valid());

  std::string out;
  std::string error;
  CHECK(formatFramePattern("frame_%06u.rgba", 7, &out, &error));
  CHECK(out == "frame_000007.rgba");
  CHECK(formatFramePattern("f_%d.raw", 123, &out, &error));
  CHECK(out == "f_123.raw");
  CHECK(formatFramePattern("x_%03u_%%_end", 9, &out, &error));
  CHECK(out == "x_009_%_end");
  CHECK(formatFramePattern("frame_%06u.rgba", 1234567, &out, &error));
  CHECK(out == "frame_1234567.rgba");
  CHECK(!formatFramePattern("no_conversion.rgba", 0, &out, &error));
  CHECK(error.find("lacks an integer conversion") != std::string::npos);
  error.clear();
  CHECK(!formatFramePattern("%u_%u.rgba", 0, &out, &error));
  CHECK(error.find("more than one") != std::string::npos);
  error.clear();
  CHECK(!formatFramePattern("%s.rgba", 0, &out, &error));

  HostAudioClock clock;
  CHECK(clock.available());
  CHECK(!clock.isPlaying());
  clock.advance(0.5);
  CHECK_NEAR(clock.mediaTimeSeconds(), 0.0, 1e-12);
  clock.setPlaying(true);
  clock.advance(0.5);
  CHECK_NEAR(clock.mediaTimeSeconds(), 0.5, 1e-12);
  clock.setAvailable(false);
  clock.advance(0.25);
  CHECK_NEAR(clock.mediaTimeSeconds(), 0.5, 1e-12);
  clock.setAvailable(true);
  clock.onSeek(2.0);
  CHECK_NEAR(clock.mediaTimeSeconds(), 2.0, 1e-12);
  clock.reset(0.25);
  CHECK_NEAR(clock.mediaTimeSeconds(), 0.25, 1e-12);
  clock.advance(-1.0);
  CHECK_NEAR(clock.mediaTimeSeconds(), 0.25, 1e-12);

  // FNV-1a 64 reference vectors.
  CHECK(MemoryFrameUploader::fnv1a64(nullptr, 0) == 14695981039346656037ULL);
  const uint8_t a = 'a';
  CHECK(MemoryFrameUploader::fnv1a64(&a, 1) == 12638187200555641996ULL);
  const uint8_t hello[] = {'h', 'e', 'l', 'l', 'o'};
  CHECK(MemoryFrameUploader::fnv1a64(hello, 5) == 0xa430d84680aabd0bULL);
}

void testMemoryUploader() {
  g_currentTest = "memory_uploader";
  MemoryFrameUploader uploader;
  const uint32_t w = 2;
  const uint32_t h = 2;
  std::vector<uint8_t> tight = {
      1, 2, 3, 255, 5, 6, 7, 255,
      9, 10, 11, 255, 13, 14, 15, 255};
  VideoFrameView view;
  view.width = w;
  view.height = h;
  view.stride = w * 4;
  view.format = PixelFormat::Rgba8;
  view.data = tight.data();
  view.sizeBytes = tight.size();
  view.frameIndex = 4;
  view.frameTimestampSeconds = 0.4;
  view.mediaTimeSeconds = 0.41;
  std::string error;
  CHECK(uploader.upload(view, &error));
  CHECK(uploader.hasFrame());
  CHECK(uploader.uploadCount() == 1);
  CHECK(uploader.lastFrameIndex() == 4);
  CHECK_NEAR(uploader.lastMediaTimeSeconds(), 0.41, 1e-12);
  CHECK(uploader.width() == w && uploader.height() == h && uploader.stride() == 8);
  CHECK(uploader.rgba() == tight);
  CHECK(uploader.lastHash() == MemoryFrameUploader::fnv1a64(tight.data(), tight.size()));

  // Strided rows with padding must be repacked tightly.
  std::vector<uint8_t> strided = {
      1, 2, 3, 255, 5, 6, 7, 255, 99, 99, 99, 99,
      9, 10, 11, 255, 13, 14, 15, 255, 88, 88, 88, 88};
  view.stride = 12;
  view.sizeBytes = strided.size();
  view.data = strided.data();
  view.frameIndex = 5;
  CHECK(uploader.upload(view, &error));
  CHECK(uploader.rgba() == tight);
  CHECK(uploader.stride() == 8);
  CHECK(uploader.uploadCount() == 2);
  CHECK(uploader.lastFrameIndex() == 5);

  // Invalid uploads must fail with readable diagnostics.
  error.clear();
  VideoFrameView bad = view;
  bad.data = nullptr;
  CHECK(!uploader.upload(bad, &error));
  CHECK(error.find("null") != std::string::npos);
  error.clear();
  bad = view;
  bad.width = 0;
  CHECK(!uploader.upload(bad, &error));
  CHECK(error.find("dimensions") != std::string::npos);
  error.clear();
  bad = view;
  bad.stride = 4;
  CHECK(!uploader.upload(bad, &error));
  CHECK(error.find("stride") != std::string::npos);
  error.clear();
  bad = view;
  bad.sizeBytes = 8;
  CHECK(!uploader.upload(bad, &error));
  CHECK(error.find("size") != std::string::npos);
  CHECK(uploader.uploadCount() == 2);

  // Changing dimensions without closing the video is rejected.
  error.clear();
  std::vector<uint8_t> big(3u * 2u * 4u, 0);
  bad = view;
  bad.width = 3;
  bad.height = 2;
  bad.stride = 12;
  bad.data = big.data();
  bad.sizeBytes = big.size();
  CHECK(!uploader.upload(bad, &error));
  CHECK(error.find("dimensions changed") != std::string::npos);

  uploader.onVideoClosed();
  CHECK(!uploader.hasFrame());
  CHECK(uploader.rgba().empty());
  CHECK(uploader.uploadCount() == 2);
  bad = view;
  bad.width = 3;
  bad.height = 2;
  bad.stride = 12;
  bad.data = big.data();
  bad.sizeBytes = big.size();
  CHECK(uploader.upload(bad, &error));
  CHECK(uploader.uploadCount() == 3);
  CHECK(uploader.width() == 3 && uploader.height() == 2);
  uploader.reset();
  CHECK(!uploader.hasFrame());
  CHECK(uploader.uploadCount() == 0);
  CHECK(uploader.lastHash() == 0);
}

void testDirectoryAutodetectAndPlayback() {
  g_currentTest = "directory_autodetect_and_playback";
  TempDir temp;
  const uint32_t w = 8;
  const uint32_t h = 6;
  const uint32_t count = 12;
  const double fps = 24.0;
  const fs::path dir = temp.path / "frames";
  CHECK(writeFrameDirectory(dir, w, h, count, /*writeManifest=*/false));

  DirectoryFrameHints hints;
  hints.width = w;
  hints.height = h;
  hints.fps = fps;
  std::string error;
  std::unique_ptr<VideoSource> source =
      openHostSource(dir.string(), hints, &error);
  CHECK_MSG(source != nullptr, error);
  if (!source) {
    return;
  }
  CHECK(source->isOpen());
  CHECK(std::string(source->backendName()) == "host-directory");
  CHECK(!source->isHardwareAccelerated());
  CHECK(source->info().width == w && source->info().height == h);
  CHECK(source->info().frameCount == count);
  CHECK_NEAR(source->info().fps, fps, 1e-12);
  std::vector<uint8_t> frameBytes;
  CHECK(source->readFrame(5, frameBytes, &error));
  CHECK(frameBytes == makeFramePixels(5, w, h));
  CHECK(!source->readFrame(count, frameBytes, &error));
  CHECK(error.find("out of range") != std::string::npos);

  MemoryFrameUploader uploader;
  VideoPlayer player;
  PlaybackOptions options;  // paused, play once
  CHECK_MSG(player.open(std::move(source), dir.string(), options, &uploader,
                        nullptr, &error),
            error);
  CHECK(player.isOpen());
  CHECK(player.state() == PlaybackState::Paused);
  CHECK(player.isPlaying() == false);
  CHECK(player.durationSeconds() == 0.5);
  CHECK(player.currentFrameIndex() == VideoPlayer::kInvalidFrame);
  CHECK(std::string(player.backendName()) == "host-directory");

  // Paused update uploads the current frame without advancing time.
  UpdateResult r = player.update(0.5);
  CHECK(r.framePresented);
  CHECK(!r.uploadFailed);
  CHECK(r.frameIndex == 0);
  CHECK(r.clockSource == ClockSource::None);
  CHECK(uploaderMatchesFrame(uploader, 0, w, h));
  CHECK_NEAR(player.positionSeconds(), 0.0, 1e-12);
  CHECK(uploader.uploadCount() == 1);

  player.play();
  CHECK(player.state() == PlaybackState::Playing);
  r = player.update(0.0);
  CHECK(!r.framePresented);
  CHECK(r.frameIndex == 0);
  CHECK(uploader.uploadCount() == 1);

  for (uint32_t frame = 1; frame < count; ++frame) {
    r = player.update(1.0 / fps);
    CHECK_MSG(r.framePresented, "frame=" + std::to_string(frame));
    CHECK(r.frameIndex == frame);
    CHECK(r.droppedFrames == 0);
    CHECK(r.clockSource == ClockSource::Wall);
    CHECK(uploaderMatchesFrame(uploader, frame, w, h));
  }
  CHECK(player.stats().framesPresented == count);
  CHECK(player.stats().framesDropped == 0);
  CHECK(uploader.uploadCount() == count);

  r = player.update(1.0 / fps);  // t = duration exactly -> end (no loop)
  CHECK(r.ended);
  CHECK(!r.looped);
  CHECK(!r.framePresented);
  CHECK(r.frameIndex == count - 1);
  CHECK(player.state() == PlaybackState::Ended);
  CHECK_NEAR(player.positionSeconds(), 0.5, 1e-9);
  CHECK(player.stats().framesPresented == count);
  CHECK(player.stats().updates == 1 + 1 + count);  // paused + play(0) + steps

  player.close();
  CHECK(!player.isOpen());
  CHECK(player.state() == PlaybackState::Closed);
  CHECK(!uploader.hasFrame());  // onVideoClosed called
  UpdateResult closed = player.update(1.0);
  CHECK(!closed.framePresented && !closed.ended);
  CHECK(closed.frameIndex == VideoPlayer::kInvalidFrame);
  CHECK(closed.clockSource == ClockSource::None);
  player.close();  // idempotent
}

void testDirectoryManifestAndValidation() {
  g_currentTest = "directory_manifest_and_validation";
  TempDir temp;
  const uint32_t w = 4;
  const uint32_t h = 3;
  const fs::path dir = temp.path / "manifest_seq";
  CHECK(writeFrameDirectory(dir, w, h, 5, /*writeManifest=*/true, "25"));

  // Manifest overrides conflicting hints.
  DirectoryFrameHints hints;
  hints.width = 99;
  hints.height = 99;
  hints.fps = 99.0;
  hints.frameCount = 99;
  std::string error;
  std::unique_ptr<VideoSource> source =
      openHostDirectorySource(dir.string(), hints, &error);
  CHECK_MSG(source != nullptr, error);
  if (source) {
    CHECK(source->info().width == w && source->info().height == h);
    CHECK(source->info().frameCount == 5);
    CHECK_NEAR(source->info().fps, 25.0, 1e-12);
    std::vector<uint8_t> bytes;
    std::string readError;
    CHECK(source->readFrame(4, bytes, &readError));
    CHECK(bytes == makeFramePixels(4, w, h));
  }

  // Manifest declaring more frames than exist fails fast at open.
  {
    const fs::path badDir = temp.path / "missing_frame";
    CHECK(writeFrameDirectory(badDir, w, h, 3, /*writeManifest=*/false));
    std::ofstream manifest(badDir / "sequence.dgseq", std::ios::binary);
    manifest << "DGFSEQ 1\nwidth=4\nheight=3\nfps=10\nframes=4\n";
    manifest.close();
    std::string err;
    auto bad = openHostDirectorySource(badDir.string(), hints, &err);
    CHECK(bad == nullptr);
    CHECK(err.find("missing or unreadable") != std::string::npos);
  }

  // Auto-detect stops at a gap; explicit frameCount rejects the gap.
  {
    const fs::path gapDir = temp.path / "gap";
    std::error_code ec;
    fs::create_directories(gapDir, ec);
    writeBinaryFile(gapDir / frameFileName(0), makeFramePixels(0, w, h));
    writeBinaryFile(gapDir / frameFileName(2), makeFramePixels(2, w, h));
    DirectoryFrameHints autoHints;
    autoHints.width = w;
    autoHints.height = h;
    autoHints.fps = 10.0;
    std::string err;
    auto autoSource = openHostDirectorySource(gapDir.string(), autoHints, &err);
    CHECK_MSG(autoSource != nullptr, err);
    if (autoSource) {
      CHECK(autoSource->info().frameCount == 1);
    }
    DirectoryFrameHints explicitHints = autoHints;
    explicitHints.frameCount = 3;
    err.clear();
    auto explicitSource =
        openHostDirectorySource(gapDir.string(), explicitHints, &err);
    CHECK(explicitSource == nullptr);
    CHECK(err.find("missing or unreadable") != std::string::npos);
  }

  // Wrong frame size is rejected at open.
  {
    const fs::path sizeDir = temp.path / "wrong_size";
    CHECK(writeFrameDirectory(sizeDir, w, h, 3, true, "10"));
    writeBinaryFile(sizeDir / frameFileName(1), std::vector<uint8_t>(5, 0));
    std::string err;
    auto bad = openHostDirectorySource(sizeDir.string(), hints, &err);
    CHECK(bad == nullptr);
    CHECK(err.find("wrong size") != std::string::npos);
  }

  // Malformed manifests.
  {
    const fs::path badDir = temp.path / "bad_manifest";
    CHECK(writeFrameDirectory(badDir, w, h, 2, false));
    auto writeManifest = [&](const std::string& text) {
      std::ofstream out(badDir / "sequence.dgseq", std::ios::binary | std::ios::trunc);
      out << text;
    };
    {
      writeManifest("DGFSEQ 2\nwidth=4\nheight=3\nfps=10\nframes=2\n");
      std::string err;
      CHECK(openHostDirectorySource(badDir.string(), hints, &err) == nullptr);
      CHECK(err.find("header") != std::string::npos);
    }
    {
      writeManifest("DGFSEQ 1\nwidth=4\nheight=3\nfps=10\n");
      std::string err;
      CHECK(openHostDirectorySource(badDir.string(), hints, &err) == nullptr);
      CHECK(err.find("missing required keys") != std::string::npos);
    }
    {
      writeManifest("DGFSEQ 1\nwidth=4\nheight=3\nfps=10\nframes=2\nbogus=1\n");
      std::string err;
      CHECK(openHostDirectorySource(badDir.string(), hints, &err) == nullptr);
      CHECK(err.find("unknown manifest key") != std::string::npos);
    }
    {
      writeManifest("DGFSEQ 1\nwidth=4\nheight=3\nfps=-1\nframes=2\n");
      std::string err;
      CHECK(openHostDirectorySource(badDir.string(), hints, &err) == nullptr);
      CHECK(err.find("invalid value") != std::string::npos);
    }
    {
      writeManifest("DGFSEQ 1\nwidth=4\nheight=3\nfps=10\nframes=2\nformat=jpeg\n");
      std::string err;
      CHECK(openHostDirectorySource(badDir.string(), hints, &err) == nullptr);
      CHECK(err.find("invalid value") != std::string::npos);
    }
    {
      writeManifest("DGFSEQ 1\nwidth=4294967295\nheight=4294967295\nfps=10\nframes=0\n");
      std::string err;
      CHECK(openHostDirectorySource(badDir.string(), hints, &err) == nullptr);
    }
  }

  // Empty directory / missing directory / wrong path kind / missing hints.
  {
    const fs::path emptyDir = temp.path / "empty";
    std::error_code ec;
    fs::create_directories(emptyDir, ec);
    std::string err;
    DirectoryFrameHints goodHints;
    goodHints.width = 4;
    goodHints.height = 3;
    goodHints.fps = 10.0;
    CHECK(openHostDirectorySource(emptyDir.string(), goodHints, &err) == nullptr);
    CHECK(err.find("no pre-decoded frames") != std::string::npos);

    err.clear();
    DirectoryFrameHints noHints;
    CHECK(openHostDirectorySource(emptyDir.string(), noHints, &err) == nullptr);
    CHECK(err.find("requires positive width") != std::string::npos);

    err.clear();
    CHECK(openHostDirectorySource((temp.path / "nope").string(), goodHints,
                                  &err) == nullptr);
    CHECK(err.find("does not exist") != std::string::npos);

    err.clear();
    const fs::path textFile = temp.path / "file.txt";
    writeBinaryFile(textFile, {'a', 'b', 'c'});
    CHECK(openHostDirectorySource(textFile.string(), goodHints, &err) == nullptr);
    CHECK(err.find("not a directory") != std::string::npos);
  }
}

void testDgfvContainer() {
  g_currentTest = "dgfv_container";
  TempDir temp;
  const uint32_t w = 6;
  const uint32_t h = 4;
  const uint32_t count = 7;
  std::vector<std::vector<uint8_t>> frames;
  for (uint32_t i = 0; i < count; ++i) {
    frames.push_back(makeFramePixels(i, w, h));
  }
  const fs::path path = temp.path / "sample.dgfv";
  std::string error;
  CHECK_MSG(writeDgfvFile(path.string(), w, h, 30000, 1001, frames, &error),
            error);
  CHECK(fs::file_size(path) == kDgfvHeaderSize + count * w * h * 4u);

  DirectoryFrameHints noHints;
  std::unique_ptr<VideoSource> source =
      openHostSource(path.string(), noHints, &error);
  CHECK_MSG(source != nullptr, error);
  if (!source) {
    return;
  }
  CHECK(source->isOpen());
  CHECK(std::string(source->backendName()) == "host-dgfv");
  CHECK(!source->isHardwareAccelerated());
  CHECK(source->info().width == w && source->info().height == h);
  CHECK(source->info().frameCount == count);
  CHECK_NEAR(source->info().fps, 30000.0 / 1001.0, 1e-12);
  std::vector<uint8_t> bytes;
  CHECK(source->readFrame(6, bytes, &error));
  CHECK(bytes == makeFramePixels(6, w, h));
  CHECK(source->readFrame(0, bytes, &error));
  CHECK(bytes == makeFramePixels(0, w, h));
  error.clear();
  CHECK(!source->readFrame(7, bytes, &error));
  CHECK(error.find("out of range") != std::string::npos);

  // Play the DGFV through VideoPlayer with looping.
  MemoryFrameUploader uploader;
  VideoPlayer player;
  PlaybackOptions options;
  options.loopCount = 1;
  options.autoplay = true;
  CHECK_MSG(player.open(std::move(source), path.string(), options, &uploader,
                        nullptr, &error),
            error);
  UpdateResult r = player.update(0.0);
  CHECK(r.framePresented && r.frameIndex == 0);
  CHECK(uploaderMatchesFrame(uploader, 0, w, h));
  // 7 frames at ~29.97 fps; advance one full duration to cross the loop point.
  const double duration = player.durationSeconds();
  r = player.update(duration);
  CHECK(r.looped);
  CHECK(r.loopsCrossed == 1);
  CHECK(r.frameIndex == 0);
  CHECK(uploaderMatchesFrame(uploader, 0, w, h));
  r = player.update(duration);
  CHECK(r.ended);
  CHECK(player.state() == PlaybackState::Ended);
  CHECK(r.frameIndex == count - 1);

  // Writer validation.
  error.clear();
  CHECK(!writeDgfvFile(path.string(), 0, h, 1, 1, frames, &error));
  CHECK(error.find("positive") != std::string::npos);
  error.clear();
  CHECK(!writeDgfvFile(path.string(), w, h, 0, 1, frames, &error));
  CHECK(error.find("fps") != std::string::npos);
  error.clear();
  CHECK(!writeDgfvFile(path.string(), w, h, 1, 1, {}, &error));
  CHECK(error.find("at least one frame") != std::string::npos);
  error.clear();
  std::vector<std::vector<uint8_t>> badFrames = frames;
  badFrames[2].pop_back();
  CHECK(!writeDgfvFile(path.string(), w, h, 1, 1, badFrames, &error));
  CHECK(error.find("frame 2") != std::string::npos);

  // Header corruption cases operate on a fresh good file each time.
  CHECK(writeDgfvFile(path.string(), w, h, 30000, 1001, frames, &error));
  const std::vector<uint8_t> good = readBinaryFile(path);

  auto expectBadFile = [&](const std::vector<uint8_t>& bytes,
                           const std::string& expectedText,
                           const char* label) {
    const fs::path badPath =
        temp.path / ("bad_" + std::to_string(g_checks) + ".dgfv");
    writeBinaryFile(badPath, bytes);
    std::string err;
    auto bad = openDgfvFileSource(badPath.string(), &err);
    if (bad != nullptr) {
      reportFailure(__FILE__, __LINE__,
                    std::string("reject ") + label, "file unexpectedly opened");
      ++g_checks;
      return;
    }
    ++g_checks;
    if (err.find(expectedText) == std::string::npos) {
      reportFailure(__FILE__, __LINE__,
                    std::string("error text for ") + label,
                    "got: " + err + " expected substring: " + expectedText);
    }
  };

  {
    std::vector<uint8_t> bad = good;
    bad[0] = 'X';
    expectBadFile(bad, "magic", "bad magic");
  }
  {
    std::vector<uint8_t> bad = good;
    patchU32(bad, 4, 2);
    expectBadFile(bad, "version", "bad version");
  }
  {
    std::vector<uint8_t> bad = good;
    patchU32(bad, 8, 64);
    expectBadFile(bad, "header size", "bad header size");
  }
  {
    std::vector<uint8_t> bad = good;
    patchU32(bad, 32, 1);
    expectBadFile(bad, "pixel format", "bad pixel format");
  }
  {
    std::vector<uint8_t> bad = good;
    patchU32(bad, 36, 1);
    expectBadFile(bad, "flags", "bad flags");
  }
  {
    std::vector<uint8_t> bad = good;
    patchU32(bad, 24, 0);
    expectBadFile(bad, "fps", "zero fps numerator");
  }
  {
    std::vector<uint8_t> bad = good;
    patchU32(bad, 12, 0);
    expectBadFile(bad, "positive", "zero width");
  }
  {
    std::vector<uint8_t> bad = good;
    bad.resize(bad.size() - 1);
    expectBadFile(bad, "size mismatch", "truncated file");
  }
  {
    std::vector<uint8_t> bad = good;
    bad.push_back(0);
    expectBadFile(bad, "size mismatch", "trailing byte");
  }
  {
    std::vector<uint8_t> bad = good;
    patchU32(bad, 40, 0xFFFFFFFFu);
    patchU32(bad, 44, 0);
    expectBadFile(bad, "payload offset", "payload offset outside file");
  }
  {
    std::vector<uint8_t> bad(good.begin(), good.begin() + 20);
    expectBadFile(bad, "truncated", "shorter than header");
  }
  {
    std::vector<uint8_t> bad(48, 0);
    expectBadFile(bad, "magic", "all-zero header");
  }
  {
    std::vector<uint8_t> bad = good;
    patchU32(bad, 12, 4294967295u);
    patchU32(bad, 16, 4294967295u);
    expectBadFile(bad, "too large", "overflowing dimensions");
  }
}

void testInfiniteLoopTiming() {
  g_currentTest = "infinite_loop_timing";
  TempDir temp;
  const uint32_t w = 4;
  const uint32_t h = 4;
  const uint32_t count = 10;
  const double fps = 10.0;
  const fs::path dir = temp.path / "loop10";
  CHECK(writeFrameDirectory(dir, w, h, count, true, "10"));

  MemoryFrameUploader uploader;
  VideoPlayer player;
  PlaybackOptions options;
  options.loopCount = -1;
  options.autoplay = true;
  std::string error;
  CHECK_MSG(openPlayerWithDirectory(player, uploader, dir, w, h, fps, options,
                                    nullptr, &error),
            error);
  UpdateResult r = player.update(0.0);
  CHECK(r.framePresented && r.frameIndex == 0);
  CHECK(uploaderMatchesFrame(uploader, 0, w, h));
  uint64_t expectedUploads = 1;

  for (int tick = 1; tick <= 25; ++tick) {
    r = player.update(0.1);
    const uint32_t expectedFrame = static_cast<uint32_t>(tick % 10);
    const bool expectedLoop = (tick == 10 || tick == 20);
    CHECK_MSG(r.framePresented, "tick=" + std::to_string(tick));
    CHECK(r.frameIndex == expectedFrame);
    CHECK(r.clockSource == ClockSource::Wall);
    CHECK(r.droppedFrames == 0);
    if (expectedLoop) {
      CHECK(r.looped);
      CHECK(r.loopsCrossed == 1);
      CHECK_NEAR(r.mediaTimeSeconds, 0.0, 1e-9);
    } else {
      CHECK(!r.looped);
      CHECK(r.loopsCrossed == 0);
    }
    CHECK(uploaderMatchesFrame(uploader, expectedFrame, w, h));
    ++expectedUploads;
    CHECK(uploader.uploadCount() == expectedUploads);
    CHECK(player.state() == PlaybackState::Playing);
  }
  CHECK(player.stats().loops == 2);
  CHECK(player.stats().framesPresented == 26);
  CHECK(player.stats().framesDropped == 0);
  CHECK(player.stats().updates == 26);
  CHECK_NEAR(player.positionSeconds(), 0.5, 1e-9);

  // A single update spanning several loops reports loopsCrossed and dropped
  // frames deterministically.
  MemoryFrameUploader jumpUploader;
  VideoPlayer jumpPlayer;
  CHECK_MSG(openPlayerWithDirectory(jumpPlayer, jumpUploader, dir, w, h, fps,
                                    options, nullptr, &error),
            error);
  r = jumpPlayer.update(0.0);
  CHECK(r.framePresented && r.frameIndex == 0);
  r = jumpPlayer.update(2.3);
  // t=2.3 -> lap 2, local 0.3 -> frame 3 (10 fps), unwrapped frame 23.
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 3);
  CHECK(r.looped);
  CHECK(r.loopsCrossed == 2);
  CHECK(r.ended == false);
  CHECK(r.droppedFrames == 22);
  CHECK(uploaderMatchesFrame(jumpUploader, 3, w, h));
  CHECK(jumpPlayer.stats().loops == 2);
  CHECK(jumpPlayer.stats().framesDropped == 22);
  CHECK(jumpPlayer.stats().framesPresented == 2);
  CHECK_NEAR(r.mediaTimeSeconds, 0.3, 1e-9);
}

void testFiniteLoopsEndAndReplay() {
  g_currentTest = "finite_loops_end_and_replay";
  TempDir temp;
  const uint32_t w = 4;
  const uint32_t h = 4;
  const uint32_t count = 10;
  const fs::path dir = temp.path / "loops2";
  CHECK(writeFrameDirectory(dir, w, h, count, true, "10"));

  MemoryFrameUploader uploader;
  VideoPlayer player;
  PlaybackOptions options;
  options.loopCount = 2;  // initial play + 2 extra loops = 3 playthroughs
  options.autoplay = true;
  std::string error;
  CHECK_MSG(openPlayerWithDirectory(player, uploader, dir, w, h, 10.0, options,
                                    nullptr, &error),
            error);
  UpdateResult r = player.update(0.0);
  CHECK(r.framePresented && r.frameIndex == 0);

  for (int tick = 1; tick <= 29; ++tick) {
    r = player.update(0.1);
    const uint32_t expectedFrame = static_cast<uint32_t>(tick % 10);
    CHECK_MSG(r.framePresented, "tick=" + std::to_string(tick));
    CHECK(r.frameIndex == expectedFrame);
    CHECK(!r.ended);
    const bool isLoopTick = (tick == 10 || tick == 20);
    CHECK(r.looped == isLoopTick);
    CHECK(player.state() == PlaybackState::Playing);
  }
  CHECK(player.stats().loops == 2);
  CHECK(player.stats().framesPresented == 30);
  CHECK(player.stats().framesDropped == 0);
  CHECK(uploader.uploadCount() == 30);

  r = player.update(0.1);  // t = 3.0s -> third boundary ends playback
  CHECK(r.ended);
  CHECK(!r.looped);
  CHECK(r.loopsCrossed == 0);
  CHECK(!r.framePresented);
  CHECK(r.frameIndex == count - 1);
  CHECK(player.state() == PlaybackState::Ended);
  CHECK_NEAR(player.positionSeconds(), 1.0, 1e-9);
  CHECK(player.stats().loops == 2);
  CHECK(player.stats().framesPresented == 30);
  CHECK(uploader.uploadCount() == 30);

  // Staying at Ended does not upload again.
  r = player.update(0.5);
  CHECK(r.ended);
  CHECK(!r.framePresented);
  CHECK(r.frameIndex == count - 1);
  CHECK(uploader.uploadCount() == 30);

  // Seeking from Ended pauses at the new position and uploads frame 7.
  CHECK(player.seek(0.75));
  CHECK(player.state() == PlaybackState::Paused);
  CHECK(player.stats().seeks == 1);
  r = player.update(0.0);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 7);
  CHECK(uploaderMatchesFrame(uploader, 7, w, h));
  CHECK(uploader.uploadCount() == 31);

  // Loop allowance was already consumed; playing from 0.75 hits the next
  // boundary at 1.0s and ends there, presenting final frame 9.
  player.play();
  r = player.update(0.1);  // 0.85 -> frame 8
  CHECK(r.framePresented && r.frameIndex == 8 && !r.ended);
  r = player.update(0.2);  // 1.05 -> crosses boundary; no loops left -> ended
  CHECK(r.ended);
  CHECK(player.state() == PlaybackState::Ended);
  CHECK(r.frameIndex == count - 1);
  CHECK(r.framePresented);
  CHECK(r.droppedFrames == 0);
  CHECK(uploaderMatchesFrame(uploader, count - 1, w, h));

  // play() from Ended restarts at t=0 with a fresh loop allowance.
  player.play();
  CHECK(player.state() == PlaybackState::Playing);
  CHECK_NEAR(player.positionSeconds(), 0.0, 1e-12);
  r = player.update(0.0);
  CHECK(r.framePresented && r.frameIndex == 0);
  CHECK(uploaderMatchesFrame(uploader, 0, w, h));
  r = player.update(0.1);
  CHECK(r.framePresented && r.frameIndex == 1 && !r.ended);
}

void testSeekPauseAndClamping() {
  g_currentTest = "seek_pause_and_clamping";
  TempDir temp;
  const uint32_t w = 4;
  const uint32_t h = 4;
  const uint32_t count = 24;
  const fs::path dir = temp.path / "seek24";
  CHECK(writeFrameDirectory(dir, w, h, count, true, "24"));

  MemoryFrameUploader uploader;
  VideoPlayer player;
  PlaybackOptions options;
  options.autoplay = true;
  std::string error;
  CHECK_MSG(openPlayerWithDirectory(player, uploader, dir, w, h, 24.0, options,
                                    nullptr, &error),
            error);
  UpdateResult r = player.update(0.0);
  CHECK(r.framePresented && r.frameIndex == 0);

  r = player.update(0.25);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 6);  // 0.25 * 24 = 6 exactly (epsilon handles fp)
  CHECK(r.droppedFrames == 5);
  CHECK(player.stats().framesDropped == 5);

  CHECK(player.seek(0.125));
  CHECK_NEAR(player.positionSeconds(), 0.125, 1e-12);
  r = player.update(0.0);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 3);
  CHECK(r.droppedFrames == 0);
  CHECK(player.stats().framesDropped == 5);  // seek resets drop baseline
  CHECK(uploaderMatchesFrame(uploader, 3, w, h));

  player.pause();
  CHECK(player.state() == PlaybackState::Paused);
  const uint64_t uploadsBeforePause = uploader.uploadCount();
  r = player.update(0.5);
  CHECK(!r.framePresented);
  CHECK(uploader.uploadCount() == uploadsBeforePause);
  CHECK_NEAR(player.positionSeconds(), 0.125, 1e-12);

  CHECK(player.seek(0.5));
  r = player.update(0.0);
  CHECK(r.framePresented && r.frameIndex == 12);
  CHECK(player.state() == PlaybackState::Paused);
  CHECK(uploaderMatchesFrame(uploader, 12, w, h));

  CHECK(player.seek(-5.0));
  CHECK_NEAR(player.positionSeconds(), 0.0, 1e-12);
  r = player.update(0.0);
  CHECK(r.framePresented && r.frameIndex == 0);

  CHECK(player.seek(99.0));
  CHECK_NEAR(player.positionSeconds(), 1.0, 1e-9);
  r = player.update(0.0);
  CHECK(r.framePresented && r.frameIndex == count - 1);
  CHECK(player.state() == PlaybackState::Paused);

  const uint64_t uploadsAtEnd = uploader.uploadCount();
  player.play();
  r = player.update(0.0);  // playing at duration boundary -> ended
  CHECK(r.ended);
  CHECK(player.state() == PlaybackState::Ended);
  CHECK(uploader.uploadCount() == uploadsAtEnd);  // final frame already shown

  CHECK(!player.seek(std::nan("")));
  CHECK(player.lastError().find("finite") != std::string::npos);
  CHECK(!player.seek(INFINITY));
  CHECK(player.state() == PlaybackState::Ended);

  VideoPlayer closedPlayer;
  CHECK(!closedPlayer.seek(1.0));
  CHECK(closedPlayer.lastError().find("not open") != std::string::npos);

  // Exact 30fps boundary check: t=0.1 must select frame 3, not frame 2.
  TempDir temp2;
  const fs::path dir30 = temp2.path / "thirty";
  CHECK(writeFrameDirectory(dir30, w, h, 30, true, "30"));
  MemoryFrameUploader up30;
  VideoPlayer p30;
  CHECK_MSG(openPlayerWithDirectory(p30, up30, dir30, w, h, 30.0, options,
                                   nullptr, &error),
            error);
  r = p30.update(0.0);
  CHECK(r.frameIndex == 0);
  r = p30.update(0.1);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 3);
  CHECK(r.droppedFrames == 2);
  CHECK(up30.lastFrameIndex() == 3);
}

void testPlaybackRate() {
  g_currentTest = "playback_rate";
  TempDir temp;
  const fs::path dir = temp.path / "rate30";
  CHECK(writeFrameDirectory(dir, 4, 4, 30, true, "30"));
  MemoryFrameUploader uploader;
  VideoPlayer player;
  PlaybackOptions options;
  options.autoplay = true;
  options.loopCount = -1;
  options.playbackRate = 2.0;
  std::string error;
  CHECK_MSG(openPlayerWithDirectory(player, uploader, dir, 4, 4, 30.0, options,
                                    nullptr, &error),
            error);
  UpdateResult r = player.update(0.0);
  CHECK(r.framePresented && r.frameIndex == 0);
  r = player.update(0.1);  // media time 0.2 -> frame 6
  CHECK(r.framePresented && r.frameIndex == 6);
  CHECK(r.droppedFrames == 5);
  r = player.update(0.1);  // media time 0.4 -> frame 12
  CHECK(r.framePresented && r.frameIndex == 12);

  CHECK(!player.setPlaybackRate(0.0));
  CHECK(player.lastError().find("rate") != std::string::npos);
  CHECK(!player.setPlaybackRate(-1.0));
  CHECK(!player.setPlaybackRate(std::nan("")));
  CHECK(!player.setPlaybackRate(INFINITY));
  CHECK(player.setPlaybackRate(0.5));
  CHECK_NEAR(player.options().playbackRate, 0.5, 1e-12);
  r = player.update(0.2);  // media time 0.4 + 0.1 = 0.5 -> frame 15
  CHECK(r.framePresented && r.frameIndex == 15);

  player.pause();
  const double pausedPos = player.positionSeconds();
  r = player.update(1.0);
  CHECK(!r.framePresented);
  CHECK_NEAR(player.positionSeconds(), pausedPos, 1e-12);
  player.play();
  r = player.update(0.1);  // 0.5 + 0.05 = 0.55 -> frame 16
  CHECK(r.framePresented && r.frameIndex == 16);

  player.setLooping(false);
  CHECK(player.options().loopCount == 0);
  player.setLooping(true);
  CHECK(player.options().loopCount == -1);
  player.setLoopCount(4);
  CHECK(player.options().loopCount == 4);
}

void testAudioClockSync() {
  g_currentTest = "audio_clock_sync";
  TempDir temp;
  const fs::path dir = temp.path / "audio30";
  CHECK(writeFrameDirectory(dir, 4, 4, 30, true, "30"));

  HostAudioClock clock;
  clock.setAvailable(true);
  clock.setPlaying(true);
  clock.setMediaTime(0.0);

  MemoryFrameUploader uploader;
  VideoPlayer player;
  PlaybackOptions options;
  options.autoplay = true;
  options.loopCount = 0;
  options.audioStallTimeoutSeconds = 0.5;
  std::string error;
  CHECK_MSG(openPlayerWithDirectory(player, uploader, dir, 4, 4, 30.0, options,
                                    &clock, &error),
            error);
  CHECK_NEAR(clock.mediaTimeSeconds(), 0.0, 1e-12);  // onSeek(0) on open

  UpdateResult r = player.update(0.0);
  CHECK(r.framePresented && r.frameIndex == 0);
  CHECK(r.clockSource == ClockSource::Audio);

  // Audio advances only 0.2s while wall delta is 0.5s: audio is master.
  clock.advance(0.2);
  r = player.update(0.5);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 6);
  CHECK(r.clockSource == ClockSource::Audio);
  CHECK(r.droppedFrames == 5);
  CHECK_NEAR(player.stats().lastAudioDriftSeconds, -0.3, 1e-9);
  CHECK_NEAR(player.stats().maxAudioDriftSeconds, 0.3, 1e-9);
  CHECK(player.stats().audioDrivenUpdates == 2);
  CHECK(player.stats().wallDrivenUpdates == 0);

  clock.advance(0.2);  // audio 0.4, wall 0.6 -> frame 12
  r = player.update(0.1);
  CHECK(r.framePresented && r.frameIndex == 12);
  CHECK(r.clockSource == ClockSource::Audio);
  CHECK_NEAR(player.stats().lastAudioDriftSeconds, -0.2, 1e-9);
  CHECK_NEAR(player.stats().maxAudioDriftSeconds, 0.3, 1e-9);

  // Audio clock stops playing -> wall clock fallback (0.7s -> frame 21).
  clock.setPlaying(false);
  r = player.update(0.1);
  CHECK(r.framePresented && r.frameIndex == 21);
  CHECK(r.clockSource == ClockSource::Wall);
  CHECK(r.droppedFrames == 8);
  CHECK(player.stats().audioFallbackUpdates == 1);
  CHECK(player.stats().wallDrivenUpdates == 1);

  // Audio resumes advancing at 0.7s -> audio master again (same frame 21).
  clock.setPlaying(true);
  clock.advance(0.3);  // 0.4 + 0.3 = 0.7
  r = player.update(0.1);  // wall 0.8, audio 0.7 -> frame 21
  CHECK(r.clockSource == ClockSource::Audio);
  CHECK(!r.framePresented);
  CHECK(r.frameIndex == 21);
  CHECK_NEAR(player.stats().lastAudioDriftSeconds, -0.1, 1e-9);

  // Audio clock governs even when wall time passes clip duration (0.75 -> 22).
  clock.advance(0.05);
  r = player.update(0.5);  // wall 1.3, audio 0.75 -> frame 22, not ended
  CHECK(r.framePresented && r.frameIndex == 22);
  CHECK(!r.ended);
  CHECK(player.state() == PlaybackState::Playing);
  CHECK(r.clockSource == ClockSource::Audio);

  // Seek notifies the audio clock; frame 12 is frame 0.4*30.
  CHECK(player.seek(0.4));
  CHECK_NEAR(clock.mediaTimeSeconds(), 0.4, 1e-12);
  r = player.update(0.0);
  CHECK(r.framePresented && r.frameIndex == 12);
  CHECK(r.clockSource == ClockSource::Audio);
  CHECK(r.droppedFrames == 0);

  // Audio unavailable -> wall clock from the seek position (0.4 + 0.1 = 0.5).
  clock.setAvailable(false);
  r = player.update(0.1);
  CHECK(r.framePresented && r.frameIndex == 15);
  CHECK(r.clockSource == ClockSource::Wall);
  // Unavailable audio clock is simply not counted as an available-but-unused
  // fallback update; the earlier stop-while-playing did count once.
  CHECK(player.stats().audioFallbackUpdates == 1);

  // Positive drift is tracked as absolute max drift. The earlier 0.5s wall
  // jump at audio 0.75s already produced |drift| = 0.55s for the session.
  clock.setAvailable(true);
  clock.setPlaying(true);
  clock.setMediaTime(0.9);
  r = player.update(0.0);  // wall still 0.5, audio 0.9 -> drift +0.4
  CHECK(r.framePresented && r.frameIndex == 27);
  CHECK(r.clockSource == ClockSource::Audio);
  CHECK_NEAR(player.stats().lastAudioDriftSeconds, 0.4, 1e-9);
  CHECK_NEAR(player.stats().maxAudioDriftSeconds, 0.55, 1e-9);
  CHECK(player.stats().audioDrivenUpdates >= 5);

  // Audio clock reaching duration ends non-looping playback at the boundary.
  clock.setMediaTime(1.0);
  r = player.update(0.0);
  CHECK(r.ended);
  CHECK(player.state() == PlaybackState::Ended);
  CHECK(r.frameIndex == 29);
}

void testAudioStallFallback() {
  g_currentTest = "audio_stall_fallback";
  TempDir temp;
  const fs::path dir = temp.path / "stall30";
  CHECK(writeFrameDirectory(dir, 4, 4, 30, true, "30"));

  HostAudioClock clock;
  clock.setAvailable(true);
  clock.setPlaying(true);
  clock.setMediaTime(0.0);

  MemoryFrameUploader uploader;
  VideoPlayer player;
  PlaybackOptions options;
  options.autoplay = true;
  options.loopCount = -1;
  options.audioStallTimeoutSeconds = 0.25;
  std::string error;
  CHECK_MSG(openPlayerWithDirectory(player, uploader, dir, 4, 4, 30.0, options,
                                    &clock, &error),
            error);
  UpdateResult r = player.update(0.0);
  CHECK(r.framePresented && r.frameIndex == 0);
  CHECK(r.clockSource == ClockSource::Audio);

  // Audio clock is frozen at 0 while updates tick: within timeout, audio stays
  // master (frame stays 0).
  r = player.update(0.1);
  CHECK(r.clockSource == ClockSource::Audio);
  CHECK(!r.framePresented && r.frameIndex == 0);
  r = player.update(0.1);
  CHECK(r.clockSource == ClockSource::Audio);
  CHECK(!r.framePresented && r.frameIndex == 0);
  CHECK(player.stats().audioStallFallbacks == 0);

  // Third 0.1s tick: stall 0.3 > 0.25 -> wall fallback, wall time 0.3 -> frame 9.
  r = player.update(0.1);
  CHECK(r.clockSource == ClockSource::Wall);
  CHECK(r.framePresented && r.frameIndex == 9);
  CHECK(r.droppedFrames == 8);
  CHECK(player.stats().audioStallFallbacks == 1);
  CHECK(player.stats().audioFallbackUpdates == 1);

  // Still frozen: remains on wall clock (0.4 -> frame 12).
  r = player.update(0.1);
  CHECK(r.clockSource == ClockSource::Wall);
  CHECK(r.framePresented && r.frameIndex == 12);
  CHECK(r.droppedFrames == 2);
  CHECK(player.stats().audioStallFallbacks == 1);
  CHECK(player.stats().audioFallbackUpdates == 2);

  // Audio advances to 0.5 -> resumes audio master (frame 15).
  clock.advance(0.5);
  r = player.update(0.1);
  CHECK(r.clockSource == ClockSource::Audio);
  CHECK(r.framePresented && r.frameIndex == 15);
  CHECK(player.stats().audioStallFallbacks == 1);

  // Stall guard disabled (<= 0) keeps frozen audio as master.
  MemoryFrameUploader up2;
  HostAudioClock clock2;
  clock2.setAvailable(true);
  clock2.setPlaying(true);
  clock2.setMediaTime(0.0);
  VideoPlayer p2;
  PlaybackOptions opt2 = options;
  opt2.audioStallTimeoutSeconds = 0.0;
  CHECK_MSG(openPlayerWithDirectory(p2, up2, dir, 4, 4, 30.0, opt2, &clock2,
                                   &error),
            error);
  r = p2.update(0.0);
  CHECK(r.frameIndex == 0);
  for (int i = 0; i < 10; ++i) {
    r = p2.update(0.1);
    CHECK(r.clockSource == ClockSource::Audio);
    CHECK(r.frameIndex == 0);
  }
  CHECK(p2.stats().audioStallFallbacks == 0);
  CHECK(p2.stats().audioFallbackUpdates == 0);
}

void testPs4DecodeHook() {
  g_currentTest = "ps4_decode_hook";
  const bool openh264 = ps4OpenH264HookCompiled();
  const bool ffmpeg = ps4FfmpegHookCompiled();
  auto defaultHook = createPs4VideoDecodeHook();
  Ps4DecoderConfig config;
  config.outputWidth = 1920;
  config.outputHeight = 1080;
  std::string error;
  std::vector<uint8_t> bytes;
  MemoryFrameUploader uploader;
  VideoPlayer player;
  PlaybackOptions options;
  if (!openh264 && !ffmpeg) {
    // Host build without a compiled software decoder: the default factory
    // returns nullptr and sources report the missing hook instead of faking
    // decoded frames.
    CHECK(defaultHook == nullptr);
    const Ps4VideoBackendAvailability availability =
        queryPs4VideoBackendAvailability();
    CHECK(!availability.softwareFfmpeg);
    CHECK(!availability.softwareOpenH264);
    CHECK(!availability.hardwareVideodec2);

    auto nullSource =
        createPs4VideoDecodeSource(createPs4VideoDecodeHook(), config);
    CHECK(nullSource != nullptr);
    if (nullSource != nullptr) {
      CHECK(!nullSource->open("asset://movie.mp4", &error));
      CHECK(error.find("no hook instance") != std::string::npos);
      CHECK(!nullSource->isOpen());
      CHECK(std::string(nullSource->backendName()) == "ps4-decode-hook");
      CHECK(!nullSource->isHardwareAccelerated());
      error.clear();
      CHECK(!nullSource->readFrame(0, bytes, &error));
      CHECK(error.find("not open") != std::string::npos);
    }

    error.clear();
    CHECK(!player.open(createPs4VideoDecodeSource(createPs4VideoDecodeHook(),
                                                  config),
                       "asset://movie.mp4", options, &uploader, nullptr,
                       &error));
    CHECK(error.find("no hook instance") != std::string::npos);
    CHECK(player.state() == PlaybackState::Closed);
  } else {
    // A real software decoder is compiled in: the default factory resolves
    // through the selection policy (FFmpeg first when also built, otherwise
    // the self-contained OpenH264 subset).
    CHECK(defaultHook != nullptr);
    if (defaultHook != nullptr) {
      const Ps4DecodeCapabilities caps = defaultHook->queryCapabilities();
      CHECK(!caps.hardwareDecodeAvailable);
      CHECK(caps.softwareDecodeAvailable);
      CHECK(caps.supportsSeek);
      CHECK(caps.outputsRgba8);
      const std::string expectedBackend =
          ffmpeg ? "ps4-ffmpeg-software-decode"
                 : "ps4-openh264-software-decode";
      CHECK(std::string(defaultHook->backendName()) == expectedBackend);

      auto realSource =
          createPs4VideoDecodeSource(createPs4VideoDecodeHook(), config);
      CHECK(realSource != nullptr);
      if (realSource != nullptr) {
        error.clear();
        CHECK(!realSource->open("asset://movie.mp4", &error));
        CHECK(error.find("asset://") != std::string::npos);
        CHECK(!realSource->isOpen());
        CHECK(std::string(realSource->backendName()) == expectedBackend);
        CHECK(!realSource->isHardwareAccelerated());
        error.clear();
        CHECK(!realSource->readFrame(0, bytes, &error));
        CHECK(error.find("not open") != std::string::npos);
      }
    }

    error.clear();
    CHECK(!player.open(createPs4VideoDecodeSource(createPs4VideoDecodeHook(),
                                                  config),
                       "asset://movie.mp4", options, &uploader, nullptr,
                       &error));
    CHECK(!error.empty());
    CHECK(player.state() == PlaybackState::Closed);
  }

  // Injected fake hardware hook verifies the adapter/player wiring contract.
  int externalCloseCalls = 0;
  auto fake = std::make_unique<FakePs4Hook>();
  fake->externalCloseCalls = &externalCloseCalls;
  FakePs4Hook* fakePtr = fake.get();
  auto source = createPs4VideoDecodeSource(std::move(fake), config);
  CHECK(source->isHardwareAccelerated());
  {
    auto probe = std::make_unique<Ps4VideoDecodeSource>(
        std::make_unique<FakePs4Hook>());
    CHECK(probe->queryCapabilities().hardwareDecodeAvailable);
    CHECK(probe->isHardwareAccelerated());
  }
  CHECK_MSG(player.open(std::move(source), "asset://movie.mp4", options,
                        &uploader, nullptr, &error),
            error);
  CHECK(fakePtr->lastConfig.streamUri == "asset://movie.mp4");
  CHECK(fakePtr->lastConfig.outputWidth == 1920);
  CHECK(fakePtr->lastConfig.outputHeight == 1080);
  CHECK(std::string(player.backendName()) == "fake-ps4-hw");
  CHECK(player.isHardwareAccelerated());
  CHECK(player.info().width == 4 && player.info().height == 3);
  CHECK(player.info().frameCount == 3);
  UpdateResult r = player.update(0.0);  // paused -> uploads frame 0
  CHECK(r.framePresented && r.frameIndex == 0);
  CHECK(uploaderMatchesFrame(uploader, 0, 4, 3));
  player.play();
  r = player.update(0.1);
  CHECK(r.framePresented && r.frameIndex == 1);
  CHECK(uploaderMatchesFrame(uploader, 1, 4, 3));
  player.close();
  CHECK(externalCloseCalls >= 1);

  // Adapter rejects invalid VideoInfo and wrong frame byte counts.
  auto invalidFake = std::make_unique<FakePs4Hook>();
  invalidFake->returnInvalidInfo = true;
  auto invalidSource = createPs4VideoDecodeSource(std::move(invalidFake), config);
  error.clear();
  CHECK(!invalidSource->open("x", &error));
  CHECK(error.find("invalid VideoInfo") != std::string::npos);

  auto wrongFake = std::make_unique<FakePs4Hook>();
  wrongFake->returnWrongFrameSize = true;
  auto wrongSource = createPs4VideoDecodeSource(std::move(wrongFake), config);
  CHECK(wrongSource->open("x", &error));
  bytes.clear();
  error.clear();
  CHECK(!wrongSource->readFrame(0, bytes, &error));
  CHECK(error.find("wrong frame byte count") != std::string::npos);
  CHECK(bytes.empty());

  auto failingFake = std::make_unique<FakePs4Hook>();
  failingFake->openSucceeds = false;
  auto failingSource =
      createPs4VideoDecodeSource(std::move(failingFake), config);
  error.clear();
  CHECK(!failingSource->open("x", &error));
  CHECK(error.find("fake hook open failure") != std::string::npos);
}

void testUploadAndDecodeFailureRetry() {
  g_currentTest = "upload_and_decode_failure_retry";
  TempDir temp;
  const uint32_t w = 4;
  const uint32_t h = 4;
  const fs::path dir = temp.path / "retry";
  CHECK(writeFrameDirectory(dir, w, h, 4, true, "10"));

  // Upload failures retry on the next update without advancing content.
  {
    DirectoryFrameHints hints;
    hints.width = w;
    hints.height = h;
    hints.fps = 10.0;
    std::string error;
    auto source = openHostDirectorySource(dir.string(), hints, &error);
    CHECK_MSG(source != nullptr, error);
    if (!source) {
      return;
    }
    FailingUploader uploader(2);
    VideoPlayer player;
    PlaybackOptions options;
    options.autoplay = true;
    CHECK_MSG(player.open(std::move(source), dir.string(), options, &uploader,
                          nullptr, &error),
              error);
    UpdateResult r = player.update(0.0);
    CHECK(r.uploadFailed);
    CHECK(!r.framePresented);
    CHECK(r.frameIndex == 0);
    CHECK(player.lastError().find("simulated upload failure") !=
          std::string::npos);
    CHECK(player.stats().uploadFailures == 1);
    CHECK(player.stats().framesPresented == 0);
    CHECK(player.currentFrameIndex() == VideoPlayer::kInvalidFrame);

    r = player.update(0.0);
    CHECK(r.uploadFailed);
    CHECK(player.stats().uploadFailures == 2);
    CHECK(uploader.uploadCalls == 2);

    r = player.update(0.0);
    CHECK_MSG(!r.uploadFailed, player.lastError());
    CHECK(r.framePresented);
    CHECK(r.frameIndex == 0);
    CHECK(uploader.uploadCalls == 3);
    CHECK(player.stats().uploadFailures == 2);
    CHECK(player.stats().framesPresented == 1);
    CHECK(uploaderMatchesFrame(uploader.inner, 0, w, h));
    CHECK(player.lastError().find("simulated upload failure") !=
          std::string::npos);

    player.close();
    CHECK(uploader.closedCount == 1);
    CHECK(!uploader.inner.hasFrame());
  }

  // Decode failure (frame file removed after open) is retried on next update.
  {
    DirectoryFrameHints hints;
    hints.width = w;
    hints.height = h;
    hints.fps = 10.0;
    std::string error;
    auto source = openHostDirectorySource(dir.string(), hints, &error);
    CHECK_MSG(source != nullptr, error);
    if (!source) {
      return;
    }
    MemoryFrameUploader uploader;
    VideoPlayer player;
    PlaybackOptions options;
    options.autoplay = true;
    CHECK_MSG(player.open(std::move(source), dir.string(), options, &uploader,
                          nullptr, &error),
              error);
    UpdateResult r = player.update(0.0);
    CHECK(r.framePresented && r.frameIndex == 0);
    const uint64_t uploadsBefore = uploader.uploadCount();

    const fs::path frame1 = dir / frameFileName(1);
    const std::vector<uint8_t> saved = readBinaryFile(frame1);
    std::error_code ec;
    fs::remove(frame1, ec);
    CHECK(!ec || !fs::exists(frame1));

    r = player.update(0.1);  // t=0.1 -> frame 1, decode fails
    CHECK(r.uploadFailed);
    CHECK(!r.framePresented);
    CHECK(r.frameIndex == 1);
    CHECK(player.stats().decodeFailures == 1);
    CHECK(player.stats().uploadFailures == 0);
    CHECK(player.lastError().find("decode frame 1") != std::string::npos);
    CHECK(uploader.uploadCount() == uploadsBefore);
    CHECK(player.currentFrameIndex() == 0);

    writeBinaryFile(frame1, saved);
    r = player.update(0.0);  // still t=0.1, retry succeeds
    CHECK_MSG(!r.uploadFailed, player.lastError());
    CHECK(r.framePresented && r.frameIndex == 1);
    CHECK(uploaderMatchesFrame(uploader, 1, w, h));
    CHECK(uploader.uploadCount() == uploadsBefore + 1);
    CHECK(player.stats().decodeFailures == 1);
    CHECK(player.stats().framesPresented == 2);
  }
}

void testOpenValidationAndReopen() {
  g_currentTest = "open_validation_and_reopen";
  TempDir temp;
  const fs::path dir = temp.path / "valid";
  CHECK(writeFrameDirectory(dir, 4, 4, 3, true, "10"));
  DirectoryFrameHints hints;
  hints.width = 4;
  hints.height = 4;
  hints.fps = 10.0;

  std::string error;
  MemoryFrameUploader uploader;
  VideoPlayer player;
  PlaybackOptions options;

  CHECK(!player.open(nullptr, dir.string(), options, &uploader, nullptr,
                     &error));
  CHECK(error.find("source is null") != std::string::npos);

  error.clear();
  auto sourceForNullUploader = openHostDirectorySource(dir.string(), hints, &error);
  CHECK(sourceForNullUploader != nullptr);
  error.clear();
  CHECK(!player.open(std::move(sourceForNullUploader), dir.string(), options,
                     nullptr, nullptr, &error));
  CHECK(error.find("uploader is null") != std::string::npos);

  auto expectInvalidOptions = [&](const PlaybackOptions& badOptions,
                                  const std::string& needle) {
    error.clear();
    auto src = openHostDirectorySource(dir.string(), hints, &error);
    CHECK(src != nullptr);
    error.clear();
    const bool opened = player.open(std::move(src), dir.string(), badOptions,
                                    &uploader, nullptr, &error);
    CHECK(!opened);
    CHECK_MSG(error.find(needle) != std::string::npos, error);
  };
  {
    PlaybackOptions bad;
    bad.playbackRate = 0.0;
    expectInvalidOptions(bad, "playbackRate");
  }
  {
    PlaybackOptions bad;
    bad.playbackRate = -2.0;
    expectInvalidOptions(bad, "playbackRate");
  }
  {
    PlaybackOptions bad;
    bad.playbackRate = std::nan("");
    expectInvalidOptions(bad, "playbackRate");
  }
  {
    PlaybackOptions bad;
    bad.audioStallTimeoutSeconds = std::nan("");
    expectInvalidOptions(bad, "audioStallTimeoutSeconds");
  }

  bool invalidSourceClosed = false;
  auto invalidSource =
      std::make_unique<InvalidInfoSource>(&invalidSourceClosed);
  error.clear();
  CHECK(!player.open(std::move(invalidSource), "bad", options, &uploader,
                     nullptr, &error));
  CHECK(error.find("invalid video info") != std::string::npos);
  CHECK(invalidSourceClosed);
  CHECK(player.state() == PlaybackState::Closed);

  // Reopening a valid source resets stats and geometry and closes the old one.
  error.clear();
  auto first = openHostDirectorySource(dir.string(), hints, &error);
  CHECK(first != nullptr);
  PlaybackOptions autoOptions;
  autoOptions.autoplay = true;
  autoOptions.loopCount = -1;
  CHECK(player.open(std::move(first), dir.string(), autoOptions, &uploader,
                    nullptr, &error));
  UpdateResult r = player.update(0.0);
  CHECK(r.framePresented && r.frameIndex == 0);
  player.pause();
  CHECK(player.stats().updates >= 1);

  const fs::path dir2 = temp.path / "valid2";
  CHECK(writeFrameDirectory(dir2, 4, 4, 2, true, "5"));
  error.clear();
  auto second = openHostDirectorySource(dir2.string(), hints, &error);
  CHECK(second != nullptr);
  PlaybackOptions pausedOptions;
  CHECK_MSG(player.open(std::move(second), dir2.string(), pausedOptions,
                        &uploader, nullptr, &error),
            error);
  CHECK(player.state() == PlaybackState::Paused);
  CHECK(player.stats().updates == 0);
  CHECK(player.stats().seeks == 0);
  CHECK_NEAR(player.durationSeconds(), 2.0 / 5.0, 1e-12);
  CHECK(player.uri() == dir2.string());
  CHECK(!uploader.hasFrame());  // old uploader frame released on reopen
  r = player.update(0.0);
  CHECK(r.framePresented && r.frameIndex == 0);
  CHECK(uploaderMatchesFrame(uploader, 0, 4, 4));

  // Factory error paths.
  error.clear();
  CHECK(openHostSource((temp.path / "missing").string(), hints, &error) ==
        nullptr);
  CHECK(error.find("does not exist") != std::string::npos);
  const fs::path textFile = temp.path / "tiny.bin";
  writeBinaryFile(textFile, {'D', 'G', 'F', 'V'});
  error.clear();
  CHECK(openDgfvFileSource(textFile.string(), &error) == nullptr);
  CHECK(error.find("truncated") != std::string::npos);

  VideoPlayer fresh;
  CHECK(fresh.state() == PlaybackState::Closed);
  CHECK(!fresh.isOpen());
  CHECK(!fresh.isPlaying());
  fresh.close();
  fresh.pause();
  fresh.play();
  UpdateResult none = fresh.update(1.0);
  CHECK(!none.framePresented && !none.ended);
  CHECK(none.frameIndex == VideoPlayer::kInvalidFrame);
  CHECK(std::string(fresh.backendName()) == "none");
  CHECK(fresh.makeTimingReport().find("state=closed") != std::string::npos);
}

void testDeterministicTimingReport() {
  g_currentTest = "deterministic_timing_report";
  TempDir temp;
  const uint32_t w = 4;
  const uint32_t h = 4;
  const uint32_t count = 5;
  const double fps = 10.0;
  const fs::path dir = temp.path / "timing5";
  CHECK(writeFrameDirectory(dir, w, h, count, true, "10"));

  MemoryFrameUploader uploader;
  VideoPlayer player;
  PlaybackOptions options;
  options.autoplay = true;
  options.loopCount = -1;
  std::string error;
  CHECK_MSG(openPlayerWithDirectory(player, uploader, dir, w, h, fps, options,
                                    nullptr, &error),
            error);

  // 25 ticks at 50 ms: t = 0.00 .. 1.20s. Frames change at 0.1s intervals and
  // the 0.5s clip loops at t=0.5 and t=1.0.
  for (int tick = 0; tick < 25; ++tick) {
    const double t = tick * 0.05;
    UpdateResult r = player.update(tick == 0 ? 0.0 : 0.05);
    const uint32_t expectedFrame =
        static_cast<uint32_t>(
            static_cast<int>(std::floor(t * fps + 1e-6)) % count);
    const bool expectedPresent =
        (tick == 0) || ((tick % 2) == 0);
    const bool expectedLoop = (tick == 10 || tick == 20);
    CHECK_MSG(r.frameIndex == expectedFrame,
              "tick=" + std::to_string(tick) +
                  " got=" + std::to_string(r.frameIndex) +
                  " expected=" + std::to_string(expectedFrame));
    CHECK_MSG(r.framePresented == expectedPresent,
              "tick=" + std::to_string(tick));
    CHECK_MSG(r.looped == expectedLoop, "tick=" + std::to_string(tick));
    CHECK(r.droppedFrames == 0);
    if (r.framePresented) {
      CHECK(uploaderMatchesFrame(uploader, expectedFrame, w, h));
    }
  }
  CHECK(player.stats().updates == 25);
  CHECK(player.stats().framesPresented == 13);
  CHECK(player.stats().framesDropped == 0);
  CHECK(player.stats().loops == 2);
  CHECK(uploader.uploadCount() == 13);
  CHECK_NEAR(player.positionSeconds(), 0.2, 1e-9);

  g_timingReport = player.makeTimingReport();
  CHECK(g_timingReport.find("VideoPlayer timing report") != std::string::npos);
  CHECK(g_timingReport.find("backend=host-directory") != std::string::npos);
  CHECK(g_timingReport.find("fps=10.000000") != std::string::npos);
  CHECK(g_timingReport.find("frame_count=5") != std::string::npos);
  CHECK(g_timingReport.find("duration_s=0.500000") != std::string::npos);
  CHECK(g_timingReport.find("stats.updates=25") != std::string::npos);
  CHECK(g_timingReport.find("stats.frames_presented=13") != std::string::npos);
  CHECK(g_timingReport.find("stats.frames_dropped=0") != std::string::npos);
  CHECK(g_timingReport.find("stats.loops=2") != std::string::npos);
  CHECK(g_timingReport.find("stats.wall_driven_updates=25") != std::string::npos);
  CHECK(g_timingReport.find("state=playing") != std::string::npos);

  // Second timing scenario in the report: audio-clocked loop with a late tick
  // showing dropped-frame accounting.
  TempDir temp2;
  const fs::path dir2 = temp2.path / "timing_audio";
  CHECK(writeFrameDirectory(dir2, 4, 4, 10, true, "10"));
  HostAudioClock clock;
  clock.setPlaying(true);
  clock.setAvailable(true);
  clock.setMediaTime(0.0);
  MemoryFrameUploader audioUploader;
  VideoPlayer audioPlayer;
  PlaybackOptions audioOptions;
  audioOptions.autoplay = true;
  audioOptions.loopCount = 1;
  CHECK_MSG(openPlayerWithDirectory(audioPlayer, audioUploader, dir2, 4, 4,
                                    10.0, audioOptions, &clock, &error),
            error);
  audioPlayer.update(0.0);
  clock.advance(0.3);
  audioPlayer.update(0.3);  // frame 3, dropped 2
  clock.advance(0.3);
  audioPlayer.update(0.3);  // frame 6, dropped 2
  clock.advance(0.5);
  audioPlayer.update(0.5);  // t=1.1 -> loop 1, frame 1, dropped 4 (7,8,9,0 skipped)
  g_timingReport += "\n---\n";
  g_timingReport += audioPlayer.makeTimingReport();
  CHECK(g_timingReport.find("stats.audio_driven_updates=4") !=
        std::string::npos);
}

}  // namespace

int main(int argc, char** argv) {
  std::string timingReportPath;
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--timing-report" && i + 1 < argc) {
      timingReportPath = argv[++i];
    } else {
      std::cerr << "usage: dg_video_tests [--timing-report <path>]\n";
      return 2;
    }
  }

  testTypesNamesAndHelpers();
  testMemoryUploader();
  testDirectoryAutodetectAndPlayback();
  testDirectoryManifestAndValidation();
  testDgfvContainer();
  testInfiniteLoopTiming();
  testFiniteLoopsEndAndReplay();
  testSeekPauseAndClamping();
  testPlaybackRate();
  testAudioClockSync();
  testAudioStallFallback();
  testPs4DecodeHook();
  testUploadAndDecodeFailureRetry();
  testOpenValidationAndReopen();
  testDeterministicTimingReport();

  if (!timingReportPath.empty()) {
    std::ofstream out(timingReportPath, std::ios::binary | std::ios::trunc);
    if (!out) {
      std::cerr << "failed to write timing report: " << timingReportPath << "\n";
      return 1;
    }
    out << g_timingReport;
    out.flush();
    if (!out) {
      std::cerr << "failed to flush timing report: " << timingReportPath << "\n";
      return 1;
    }
  }

  if (g_failures == 0) {
    std::cout << "PASS: " << g_checks << " checks\n";
    return 0;
  }
  std::cerr << "FAILED: " << g_failures << " of " << g_checks << " checks\n";
  return 1;
}
