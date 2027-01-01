// Host integration test (fix05, agent-10): original movie PCM -> 
// MovieAudioGrainFeeder (renderFloat) -> production dg::audio::Ps4AudioRuntime
// openWithCallback -> floatToPcm16 -> simulated sceAudioOut device
// (FakePs4AudioOutDevice) -> Ps4AudioOutClock device timeline.
//
// Runs only when DG_MOVIE_AUDIO_PCM_DIR points at the ffmpeg-decoded original
// logo PCM (logo_en.s16le, 1,946,000 stereo frames, sha256 4a828b2f...).
#if defined(__ORBIS__)
#error "movie_audio_runtime_tests.cpp is a host-only test"
#endif

#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <string>
#include <thread>
#include <vector>

#include "dg/audio/audio_types.hpp"
#include "dg/audio/ps4_audio_out_backend.hpp"
#include "dg/audio/ps4_audio_runtime.hpp"
#include "movie_audio_output.h"
#include "ps4_audio_clock.h"

namespace {

int gChecks = 0;
int gFailures = 0;

void reportFailure(const char* file, int line, const std::string& detail) {
  ++gFailures;
  std::cerr << "FAIL " << file << ":" << line << ": " << detail << "\n";
}

#define CHECK(expr)                                                     \
  do {                                                                  \
    ++gChecks;                                                          \
    if (!(expr)) {                                                      \
      reportFailure(__FILE__, __LINE__, #expr);                         \
    }                                                                   \
  } while (false)

#define CHECK_INT(actual, expected)                                     \
  do {                                                                  \
    ++gChecks;                                                          \
    const long long a_ = static_cast<long long>(actual);                \
    const long long e_ = static_cast<long long>(expected);              \
    if (a_ != e_) {                                                     \
      reportFailure(__FILE__, __LINE__,                                 \
                    std::string(#actual) + " = " + std::to_string(a_) + \
                        " expected " + std::to_string(e_));             \
    }                                                                   \
  } while (false)

bool readPcmFile(const std::string& path, std::vector<int16_t>* out) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    return false;
  }
  in.seekg(0, std::ios::end);
  const std::streamoff size = in.tellg();
  if (size <= 0 || (size % 4) != 0) {
    return false;
  }
  in.seekg(0, std::ios::beg);
  out->resize(static_cast<size_t>(size) / sizeof(int16_t));
  in.read(reinterpret_cast<char*>(out->data()), size);
  return static_cast<std::streamoff>(in.gcount()) == size;
}

class MemoryPcmSource final : public dg::video::MovieAudioPcmSource {
 public:
  explicit MemoryPcmSource(std::vector<int16_t> pcm)
      : samples_(std::move(pcm)) {}
  size_t frameCount() const noexcept { return samples_.size() / 2u; }

  bool seekTo(double mediaSeconds, std::string* error) override {
    if (!std::isfinite(mediaSeconds) || mediaSeconds < 0.0) {
      if (error != nullptr) {
        *error = "bad seek";
      }
      return false;
    }
    const uint64_t frame = static_cast<uint64_t>(
        std::llround(mediaSeconds * 48000.0));
    pos_ = frame >= frameCount() ? frameCount() : static_cast<size_t>(frame);
    return true;
  }
  size_t readPcm(int16_t* dstStereo, size_t maxFrames) override {
    const size_t avail = frameCount() - pos_;
    const size_t n = avail < maxFrames ? avail : maxFrames;
    if (n > 0) {
      std::memcpy(dstStereo, samples_.data() + pos_ * 2u,
                  n * 2u * sizeof(int16_t));
      pos_ += n;
    }
    return n;
  }
  bool atEnd() const override { return pos_ >= frameCount(); }

 private:
  std::vector<int16_t> samples_;
  size_t pos_ = 0;
};

// Stops submitting grains to the clock once the PCM stream reaches EOF (the
// audio device keeps running, so later blocks are plain silence like the
// VideoService stop-at-EOF path).
struct RuntimeGate {
  dg::video::MovieAudioGrainFeeder* feeder = nullptr;
  dg::video::Ps4AudioOutClock* clock = nullptr;
  std::atomic<bool> feeding{true};
  std::atomic<uint64_t> activeBlocks{0};
};

void gateRenderCallback(void* user, float* interleavedStereo, size_t frames) {
  auto* gate = static_cast<RuntimeGate*>(user);
  if (gate != nullptr && interleavedStereo != nullptr &&
      gate->feeding.load(std::memory_order_acquire)) {
    gate->feeder->renderFloat(interleavedStereo, frames, gate->clock);
    gate->activeBlocks.fetch_add(1, std::memory_order_relaxed);
    if (gate->feeder->atEnd()) {
      gate->feeding.store(false, std::memory_order_release);
    }
    return;
  }
  if (interleavedStereo != nullptr) {
    for (size_t i = 0; i < frames * dg::video::kMovieAudioChannels; ++i) {
      interleavedStereo[i] = 0.0f;
    }
  }
}

}  // namespace

int main() {
  std::setvbuf(stdout, nullptr, _IONBF, 0);
  const char* dirEnv = std::getenv("DG_MOVIE_AUDIO_PCM_DIR");
  if (dirEnv == nullptr || dirEnv[0] == '\0') {
    std::cout << "[SKIP] DG_MOVIE_AUDIO_PCM_DIR not set\n";
    return 0;
  }
  std::vector<int16_t> pcm;
  const std::string path = std::string(dirEnv) + "/logo_en.s16le";
  if (!readPcmFile(path, &pcm)) {
    std::cout << "[SKIP] " << path << " missing\n";
    return 0;
  }
  const uint64_t pcmFrames = pcm.size() / 2u;
  CHECK_INT(pcmFrames, 1946000u);
  const uint64_t expectedGrains = (pcmFrames + 255u) / 256u;  // 7602
  const uint64_t expectedHwFrames = expectedGrains * 256u;    // 1,946,112
  CHECK_INT(expectedGrains, 7602u);

  using namespace dg::audio;
  using namespace dg::video;

  MemoryPcmSource source(pcm);
  MovieAudioGrainFeeder feeder;
  std::string error;
  CHECK(feeder.setSource(&source, &error));
  Ps4AudioOutClock clock;
  CHECK(clock.anchor(0.0));
  clock.setPlaying(true);
  CHECK(feeder.restart(0.0, true, &error));

  RuntimeGate gate;
  gate.feeder = &feeder;
  gate.clock = &clock;

  Ps4AudioRuntimeConfig cfg;
  cfg.backend.blockFrames = 256;
  cfg.backend.deviceQueueBlocks = 4;
  cfg.hostBlockingOutput = true;
  Ps4AudioRuntime runtime(cfg);
  CHECK(runtime.openWithCallback(AudioSpec{48000, 2}, &gateRenderCallback,
                                 &gate, &error));
  CHECK(runtime.start());
  CHECK(runtime.isRunning());

  FakePs4AudioOutDevice& fake = runtime.backend().fakeDevice();
  std::vector<int16_t> devicePcm;
  devicePcm.reserve(static_cast<size_t>(expectedHwFrames) * 2u);
  int16_t block[256 * 2];
  bool consumedAll = true;
  for (uint64_t i = 0; i < expectedGrains; ++i) {
    if (!fake.waitForQueuedBlocks(1, 5000)) {
      consumedAll = false;
      break;
    }
    const size_t got = fake.consumeFrames(block, 256);
    if (got != 256) {
      consumedAll = false;
      break;
    }
    devicePcm.insert(devicePcm.end(), block, block + 256 * 2);
    // Yield periodically so the audio thread is not starved on 1-core hosts.
    if ((i % 256) == 255) {
      std::this_thread::yield();
    }
  }
  CHECK(consumedAll);
  CHECK_INT(devicePcm.size(), expectedHwFrames * 2u);
  CHECK_INT(clock.hardwareFrames(), expectedHwFrames);
  CHECK_INT(gate.activeBlocks.load(), expectedGrains);
  CHECK(!gate.feeding.load());

  const Ps4AudioOutClockStats cs = clock.stats();
  CHECK_INT(cs.grainsSubmitted, expectedGrains);
  CHECK_INT(cs.framesOutput, expectedHwFrames);
  CHECK_INT(cs.contentFrames, pcmFrames);
  CHECK_INT(cs.silenceFrames, expectedHwFrames - pcmFrames);
  CHECK_INT(cs.contentGrains, expectedGrains - 1u);
  CHECK_INT(cs.underrunGrains, 1u);
  CHECK_INT(cs.pausedGrains, 0u);
  CHECK_INT(clock.debtFrames(), expectedHwFrames - pcmFrames);
  CHECK(std::fabs(clock.mediaTimeSeconds() -
                  static_cast<double>(expectedHwFrames) / 48000.0) < 1e-9);

  const MovieAudioGrainFeederStats fs = feeder.stats();
  CHECK_INT(fs.grainsRendered, expectedGrains);
  CHECK_INT(fs.contentFrames, pcmFrames);
  CHECK_INT(fs.silenceFrames, expectedHwFrames - pcmFrames);
  CHECK_INT(fs.fullGrains, expectedGrains - 1u);
  CHECK_INT(fs.partialGrains, 1u);

  // Device output must equal the original PCM after the runtime's
  // pcm16 -> float (/32767) -> convertFloatToPcm16 (lround(*32767)) path,
  // except -32768 which saturates to -32767 (documented 1 LSB behaviour),
  // followed by the final grain's zero padding.
  uint64_t mismatches = 0;
  int64_t firstMismatch = -1;
  for (size_t i = 0; i < pcm.size(); ++i) {
    int16_t expected = pcm[i];
    if (expected < -32767) {
      expected = -32767;
    }
    if (devicePcm[i] != expected) {
      if (firstMismatch < 0) {
        firstMismatch = static_cast<int64_t>(i);
      }
      ++mismatches;
    }
  }
  for (size_t i = pcm.size(); i < devicePcm.size(); ++i) {
    if (devicePcm[i] != 0) {
      if (firstMismatch < 0) {
        firstMismatch = static_cast<int64_t>(i);
      }
      ++mismatches;
    }
  }
  if (mismatches != 0) {
    std::cerr << "first mismatch sample=" << firstMismatch << "\n";
  }
  CHECK_INT(mismatches, 0u);

  const Ps4AudioTelemetry telemetry = runtime.telemetry();
  CHECK(telemetry.callbacks >= expectedGrains);
  CHECK(telemetry.framesRendered >= expectedHwFrames);
  CHECK(telemetry.blocksSubmitted >= expectedGrains);
  CHECK_INT(telemetry.deviceErrors, 0);
  CHECK_INT(telemetry.overrunEvents, 0);
  CHECK_INT(telemetry.underrunEvents, 0);

  runtime.stop();
  runtime.close();
  CHECK(!runtime.isOpen());

  std::cout << "runtime pipeline: blocks=" << expectedGrains
            << " frames=" << expectedHwFrames
            << " pcm_frames=" << pcmFrames
            << " clock_s=" << std::fixed << std::setprecision(6)
            << clock.mediaTimeSeconds()
            << " telemetry.callbacks=" << telemetry.callbacks
            << " pcm_mismatches=" << mismatches << "\n";
  std::cout << (gFailures == 0 ? "PASS" : "FAIL") << " " << gChecks
            << " checks, " << gFailures << " failures\n";
  return gFailures == 0 ? 0 : 1;
}
