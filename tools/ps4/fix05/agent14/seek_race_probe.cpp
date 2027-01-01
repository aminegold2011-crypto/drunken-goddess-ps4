// fix05 agent-14: seek vs audio-callback concurrency probe.
//
// Reproduces the race in VideoService::seek() when the audio callback thread
// renders a grain between MovieAudioPlayback::seek() (source repositioned to
// the new position) and player_.seek() -> Ps4AudioOutClock::onSeek()
// (clock epoch reset): the grain consumes 256 frames of NEW-position PCM and
// submits them to the OLD clock epoch; onSeek then zeroes hardwareFrames, so
// the source cursor ends up 256 frames ahead of the device timeline.
//
// Invariant checked at quiescence after each seek (audio thread stopped):
//   source.timelinePositionFrames() == targetFrame + clock.hardwareFrames()
// (targets are exact multiples of 256 frames and far from EOF, so every
// post-seek grain is full content == 256 frames).
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <iostream>
#include <memory>
#include <string>
#include <thread>
#include <vector>

#include "runtime/video_service.h"
#include "test_harness.h"
#include "video/aac_decoder.h"

namespace fs = std::filesystem;
using namespace dg::runtime;
using namespace dg::runtime::test;

namespace {

class ProbeVideoSource final : public dg::video::VideoSource {
 public:
  ProbeVideoSource(uint32_t frameCount, double fps) {
    info_.width = 8;
    info_.height = 8;
    info_.fps = fps;
    info_.frameCount = frameCount;
    info_.format = dg::video::PixelFormat::Rgba8;
  }
  bool open(const std::string& uri, std::string* error) override {
    if (uri.empty()) {
      if (error != nullptr) *error = "probe video: empty uri";
      return false;
    }
    open_ = true;
    return true;
  }
  void close() override { open_ = false; }
  bool isOpen() const override { return open_; }
  const dg::video::VideoInfo& info() const override { return info_; }
  bool readFrame(uint32_t frameIndex, std::vector<uint8_t>& out,
                 std::string* error) override {
    if (!open_ || frameIndex >= info_.frameCount) {
      if (error != nullptr) *error = "probe video: frame out of range";
      return false;
    }
    out = makeUniformFrame(info_.width, info_.height, frameIndex);
    return true;
  }
  const char* backendName() const noexcept override { return "probe-video"; }

 private:
  dg::video::VideoInfo info_;
  bool open_ = false;
};

fs::path findMovie(const fs::path& root, const std::string& filename) {
  std::error_code ec;
  for (const fs::directory_entry& entry :
       fs::recursive_directory_iterator(root, ec)) {
    if (entry.is_regular_file(ec) &&
        entry.path().filename().string() == filename) {
      return entry.path();
    }
  }
  return {};
}

}  // namespace

int main(int argc, char** argv) {
  const int trials = argc > 1 ? std::atoi(argv[1]) : 400;
  const char* env = std::getenv("DG_VIDEO_ORIGINAL_DIR");
  if ((env == nullptr || env[0] == '\0') && argc > 2) env = argv[2];
  if (env == nullptr || env[0] == '\0') {
    std::cerr << "DG_VIDEO_ORIGINAL_DIR not set\n";
    return 2;
  }
  if (!dg::video::aacDecoderCompiled()) {
    std::cerr << "AAC decoder not compiled\n";
    return 2;
  }
  const fs::path movie0 = findMovie(env, "T_EVENT_010_090.mp4");
  if (movie0.empty()) {
    std::cerr << "T_EVENT_010_090.mp4 not found under " << env << "\n";
    return 2;
  }
  const fs::path moviesDir = fs::temp_directory_path() / "a14_seek_race_probe";
  std::error_code ec;
  fs::remove_all(moviesDir, ec);
  fs::create_directories(moviesDir / "app0" / "movies", ec);

  CompactMovieSpec spec;
  spec.filename = "T_EVENT_010_090.mp4";
  spec.category = "Event";
  spec.action = "copy";
  spec.hasAudio = true;
  MovieCatalog catalog;
  std::string catError;
  if (!buildCompactCatalog({spec}, &catalog, &catError)) {
    std::cerr << "buildCompactCatalog failed: " << catError << "\n";
    return 2;
  }
  const fs::path moviePath = moviesDir / "app0" / "movies" / "movie_00.mp4";
  fs::copy_file(movie0, moviePath, fs::copy_options::overwrite_existing, ec);
  if (ec) {
    std::cerr << "copy movie0 failed: " << ec.message() << "\n";
    return 2;
  }

  MemoryFrameUploader mem;
  VideoServiceConfig cfg;
  cfg.paths.app0Root = (moviesDir / "app0").string();
  cfg.paths.app0Mount = "/app0";
  cfg.backend = VideoBackendKind::Custom;
  cfg.audioSync = AudioSyncMode::Ps4AudioOutClock;
  cfg.uploader = &mem;
  cfg.movieAudioEnabled = true;
  cfg.sourceFactory =
      [](const PreparedMovieInfo&, const ResolvedMoviePath&,
         std::string*) -> std::unique_ptr<dg::video::VideoSource> {
    return std::make_unique<ProbeVideoSource>(20, 10.0);
  };

  VideoService svc(cfg);
  svc.setCatalog(catalog);
  std::string err;
  if (!svc.preload("T_EVENT_010_090.mp4", &err)) {
    std::cerr << "preload failed: " << err << "\n";
    return 2;
  }
  if (!svc.play(0.0)) {
    std::cerr << "play failed: " << svc.lastError() << "\n";
    return 2;
  }
  auto& clock = svc.ps4AudioClock();
  if (!clock.available() || !clock.playing()) {
    std::cerr << "clock not available/playing after play()\n";
    return 2;
  }
  const uint64_t totalFrames = svc.movieAudio().presentedFrames();
  std::cout << "movie0 presentedFrames=" << totalFrames
            << " seekTrials=" << trials << "\n";

  // Target is an exact 256-frame grain boundary far enough before EOF that a
  // full trial's bounded audio grains (64 * 256 = 16384 frames) stay inside
  // the presentation (12800 + 16384 = 29184 < 52000), so the cursor/hw
  // invariant below can never be perturbed by EOF padding.
  const uint64_t targetFrame = 12800;
  const double target = static_cast<double>(targetFrame) / 48000.0;
  constexpr uint64_t kMaxGrainsPerTrial = 64;

  uint64_t mismatches = 0;
  uint64_t maxDelta = 0;
  uint64_t totalGrains = 0;
  int firstMismatchPrinted = 0;
  for (int t = 0; t < trials; ++t) {
    std::atomic<bool> ready{false};
    std::atomic<uint64_t> grains{0};
    std::thread audio([&]() {
      std::vector<float> buf(256 * dg::video::kMovieAudioChannels);
      ready.store(true, std::memory_order_release);
      // Bounded hammer: keeps the audio thread contending on the feeder lock
      // while seek() runs, then self-terminates so a pre-fix spinlock
      // starvation cannot run the source to EOF.
      while (grains.load(std::memory_order_relaxed) < kMaxGrainsPerTrial) {
        svc.movieAudio().renderFloat(buf.data(), 256);
        grains.fetch_add(1, std::memory_order_relaxed);
      }
    });
    while (!ready.load(std::memory_order_acquire)) std::this_thread::yield();
    while (grains.load(std::memory_order_relaxed) < 1) std::this_thread::yield();
    const bool ok = svc.seek(target);
    audio.join();
    if (!ok) {
      std::cerr << "seek failed: " << svc.lastError() << "\n";
      return 3;
    }
    const uint64_t srcPos = svc.movieAudio().source().timelinePositionFrames();
    const uint64_t hw = clock.hardwareFrames();
    totalGrains += grains.load(std::memory_order_relaxed);
    const uint64_t expected = targetFrame + hw;
    if (srcPos != expected) {
      ++mismatches;
      const uint64_t delta = srcPos > expected ? srcPos - expected : expected - srcPos;
      if (delta > maxDelta) maxDelta = delta;
      if (firstMismatchPrinted < 8) {
        ++firstMismatchPrinted;
        std::cout << "MISMATCH trial=" << t << " targetFrame=" << targetFrame
                  << " clockHw=" << hw << " srcPos=" << srcPos
                  << " expected=" << expected << " delta=" << delta << "\n";
      }
    }
  }
  const auto clockStats = clock.stats();
  const auto feederStats = svc.movieAudio().stats();
  std::cout << "RESULT trials=" << trials << " mismatches=" << mismatches
            << " maxDelta=" << maxDelta << " audioGrains=" << totalGrains
            << " clockGrains=" << clockStats.grainsSubmitted
            << " contentFrames=" << feederStats.contentFrames
            << " repayDropped=" << feederStats.repayFramesDropped
            << " partial=" << feederStats.partialGrains
            << " starved=" << feederStats.starvedGrains << "\n";
  svc.stop();
  fs::remove_all(moviesDir, ec);
  return mismatches == 0 ? 0 : 1;
}
