// Host tests for the PS4 movie audio output path (fix05, agent-10):
//   * thread-safe Ps4AudioOutClock (concurrent submitGrain / readers / seek)
//   * MovieAudioGrainFeeder: 256-frame grain assembly, encoder priming trim,
//     underrun debt repayment, pause gating, seek/restart, float bridge
//   * real original-movie PCM through the feeder + clock (when
//     DG_MOVIE_AUDIO_PCM_DIR is supplied; files decoded independently with
//     ffmpeg from the original movies in C:\dgps4-cache\original)
//   * A/V sync through VideoPlayer + Ps4AudioOutClock driven by real audio
//     grains (audio-driven updates, zero stall fallbacks, drift bound)
//   * movie 51 (no audio track) wall-clock fallback.
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <memory>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

#include "movie_audio_output.h"
#include "ps4_audio_clock.h"
#include "ps4_video_test_support.h"
#include "video_player.h"
#include "video_source.h"
#include "video_types.h"
#include "video_uploader.h"

namespace {

using namespace dg::video;
using namespace dg::video::test;

// ---------------------------------------------------------------------------
// Minimal SHA-256 (FIPS 180-4) for PCM golden verification.
// ---------------------------------------------------------------------------
class Sha256 {
 public:
  Sha256() { reset(); }

  void reset() {
    h_[0] = 0x6a09e667u;
    h_[1] = 0xbb67ae85u;
    h_[2] = 0x3c6ef372u;
    h_[3] = 0xa54ff53au;
    h_[4] = 0x510e527fu;
    h_[5] = 0x9b05688cu;
    h_[6] = 0x1f83d9abu;
    h_[7] = 0x5be0cd19u;
    bufferLen_ = 0;
    totalBits_ = 0;
  }

  void update(const void* data, size_t len) {
    const uint8_t* p = static_cast<const uint8_t*>(data);
    totalBits_ += static_cast<uint64_t>(len) * 8u;
    while (len > 0) {
      const size_t take = std::min<size_t>(len, 64u - bufferLen_);
      std::memcpy(buffer_ + bufferLen_, p, take);
      bufferLen_ += take;
      p += take;
      len -= take;
      if (bufferLen_ == 64u) {
        transform(buffer_);
        bufferLen_ = 0;
      }
    }
  }

  std::string hex() {
    const uint64_t bits = totalBits_;
    const uint8_t one = 0x80u;
    update(&one, 1);
    const uint8_t zero = 0x00u;
    while (bufferLen_ != 56u) {
      update(&zero, 1);
    }
    uint8_t lenBytes[8];
    for (int i = 0; i < 8; ++i) {
      lenBytes[7 - i] = static_cast<uint8_t>((bits >> (8 * i)) & 0xFFu);
    }
    // Feed directly so totalBits_ is not modified for the length field.
    std::memcpy(buffer_ + 56, lenBytes, 8);
    transform(buffer_);
    bufferLen_ = 0;
    std::ostringstream out;
    out << std::hex << std::setfill('0');
    for (int i = 0; i < 8; ++i) {
      out << std::setw(8) << h_[i];
    }
    return out.str();
  }

 private:
  static uint32_t rotr(uint32_t x, int n) {
    return (x >> n) | (x << (32 - n));
  }

  void transform(const uint8_t* block) {
    static const uint32_t k[64] = {
        0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u, 0x3956c25bu,
        0x59f111f1u, 0x923f82a4u, 0xab1c5ed5u, 0xd807aa98u, 0x12835b01u,
        0x243185beu, 0x550c7dc3u, 0x72be5d74u, 0x80deb1feu, 0x9bdc06a7u,
        0xc19bf174u, 0xe49b69c1u, 0xefbe4786u, 0x0fc19dc6u, 0x240ca1ccu,
        0x2de92c6fu, 0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau, 0x983e5152u,
        0xa831c66du, 0xb00327c8u, 0xbf597fc7u, 0xc6e00bf3u, 0xd5a79147u,
        0x06ca6351u, 0x14292967u, 0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu,
        0x53380d13u, 0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u,
        0xa2bfe8a1u, 0xa81a664bu, 0xc24b8b70u, 0xc76c51a3u, 0xd192e819u,
        0xd6990624u, 0xf40e3585u, 0x106aa070u, 0x19a4c116u, 0x1e376c08u,
        0x2748774cu, 0x34b0bcb5u, 0x391c0cb3u, 0x4ed8aa4au, 0x5b9cca4fu,
        0x682e6ff3u, 0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u,
        0x90befffau, 0xa4506cebu, 0xbef9a3f7u, 0xc67178f2u};
    uint32_t w[64];
    for (int i = 0; i < 16; ++i) {
      w[i] = (static_cast<uint32_t>(block[i * 4]) << 24) |
             (static_cast<uint32_t>(block[i * 4 + 1]) << 16) |
             (static_cast<uint32_t>(block[i * 4 + 2]) << 8) |
             static_cast<uint32_t>(block[i * 4 + 3]);
    }
    for (int i = 16; i < 64; ++i) {
      const uint32_t s0 =
          rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >> 3);
      const uint32_t s1 =
          rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >> 10);
      w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    uint32_t a = h_[0], b = h_[1], c = h_[2], d = h_[3];
    uint32_t e = h_[4], f = h_[5], g = h_[6], h = h_[7];
    for (int i = 0; i < 64; ++i) {
      const uint32_t s1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
      const uint32_t ch = (e & f) ^ (~e & g);
      const uint32_t t1 = h + s1 + ch + k[i] + w[i];
      const uint32_t s0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
      const uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
      const uint32_t t2 = s0 + maj;
      h = g;
      g = f;
      f = e;
      e = d + t1;
      d = c;
      c = b;
      b = a;
      a = t1 + t2;
    }
    h_[0] += a;
    h_[1] += b;
    h_[2] += c;
    h_[3] += d;
    h_[4] += e;
    h_[5] += f;
    h_[6] += g;
    h_[7] += h;
  }

  uint32_t h_[8]{};
  uint8_t buffer_[64]{};
  size_t bufferLen_ = 0;
  uint64_t totalBits_ = 0;
};

std::string sha256Pcm(const std::vector<int16_t>& samples, size_t offsetSamples = 0) {
  Sha256 sha;
  if (offsetSamples < samples.size()) {
    sha.update(samples.data() + offsetSamples,
               (samples.size() - offsetSamples) * sizeof(int16_t));
  }
  return sha.hex();
}

// ---------------------------------------------------------------------------
// Test PCM sources
// ---------------------------------------------------------------------------
class MemoryPcmSource final : public MovieAudioPcmSource {
 public:
  explicit MemoryPcmSource(std::vector<int16_t> interleavedStereo)
      : samples_(std::move(interleavedStereo)) {}

  size_t frameCount() const noexcept { return samples_.size() / 2u; }
  size_t position() const noexcept { return pos_; }

  bool seekTo(double mediaSeconds, std::string* error) override {
    if (!std::isfinite(mediaSeconds) || mediaSeconds < 0.0) {
      if (error != nullptr) {
        *error = "invalid seek time";
      }
      return false;
    }
    const uint64_t frame = static_cast<uint64_t>(
        std::llround(mediaSeconds * static_cast<double>(kMovieAudioSampleRate)));
    pos_ = frame >= frameCount() ? frameCount() : static_cast<size_t>(frame);
    return true;
  }

  size_t readPcm(int16_t* dstStereo, size_t maxFrames) override {
    const size_t avail = frameCount() - pos_;
    const size_t n = std::min(avail, maxFrames);
    if (n > 0 && dstStereo != nullptr) {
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

std::vector<int16_t> makePatternFrames(size_t frames) {
  std::vector<int16_t> out(frames * 2u);
  for (size_t i = 0; i < frames; ++i) {
    const int32_t l = static_cast<int32_t>((i * 37u + 1234u) % 30001u) - 15000;
    const int32_t r = 15000 - static_cast<int32_t>((i * 53u + 77u) % 30001u);
    out[i * 2u] = static_cast<int16_t>(l);
    out[i * 2u + 1u] = static_cast<int16_t>(r);
  }
  return out;
}

class StallablePcmSource final : public MovieAudioPcmSource {
 public:
  explicit StallablePcmSource(size_t frames)
      : pcm_(makePatternFrames(frames)), totalFrames_(frames) {}

  bool seekTo(double mediaSeconds, std::string* error) override {
    if (!std::isfinite(mediaSeconds) || mediaSeconds < 0.0) {
      if (error != nullptr) {
        *error = "invalid seek time";
      }
      return false;
    }
    const uint64_t frame = static_cast<uint64_t>(
        std::llround(mediaSeconds * static_cast<double>(kMovieAudioSampleRate)));
    pos_ = frame >= totalFrames_ ? totalFrames_ : static_cast<size_t>(frame);
    return true;
  }

  size_t readPcm(int16_t* dstStereo, size_t maxFrames) override {
    if (stall) {
      return 0;
    }
    const size_t avail = totalFrames_ - pos_;
    const size_t n = std::min(avail, maxFrames);
    if (n > 0) {
      std::memcpy(dstStereo, pcm_.data() + pos_ * 2u, n * 2u * sizeof(int16_t));
      pos_ += n;
    }
    return n;
  }

  bool atEnd() const override { return pos_ >= totalFrames_; }

  double currentSeconds() const {
    return static_cast<double>(pos_) / kMovieAudioSampleRate;
  }

  const int16_t* pcm() const { return pcm_.data(); }
  size_t position() const { return pos_; }
  bool stall = false;

 private:
  std::vector<int16_t> pcm_;
  size_t totalFrames_ = 0;
  size_t pos_ = 0;
};

// ---------------------------------------------------------------------------
// Synthetic frame source + uploader for VideoPlayer A/V sync tests
// ---------------------------------------------------------------------------
class SyntheticVideoSource final : public VideoSource {
 public:
  SyntheticVideoSource(uint32_t width, uint32_t height, double fps,
                       uint32_t frameCount)
      : width_(width), height_(height) {
    info_.width = width;
    info_.height = height;
    info_.fps = fps;
    info_.frameCount = frameCount;
    info_.format = PixelFormat::Rgba8;
  }

  bool open(const std::string& /*uri*/, std::string* error) override {
    if (error != nullptr) {
      error->clear();
    }
    open_ = true;
    return true;
  }
  void close() override { open_ = false; }
  bool isOpen() const override { return open_; }
  const VideoInfo& info() const override { return info_; }
  bool readFrame(uint32_t frameIndex, std::vector<uint8_t>& outData,
                 std::string* error) override {
    if (!open_ || frameIndex >= info_.frameCount) {
      if (error != nullptr) {
        *error = "bad frame index";
      }
      return false;
    }
    outData.assign(info_.frameBytes(), 0);
    const uint8_t v = static_cast<uint8_t>(frameIndex & 0xFFu);
    for (size_t i = 0; i < outData.size(); i += 4) {
      outData[i] = v;
      outData[i + 1] = static_cast<uint8_t>(v * 3u);
      outData[i + 2] = static_cast<uint8_t>(v * 7u);
      outData[i + 3] = 0xFFu;
    }
    return true;
  }
  const char* backendName() const noexcept override {
    return "synthetic-test";
  }

 private:
  uint32_t width_ = 0;
  uint32_t height_ = 0;
  VideoInfo info_;
  bool open_ = false;
};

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

std::string pcmDir() {
  const char* dir = std::getenv("DG_MOVIE_AUDIO_PCM_DIR");
  return dir == nullptr ? std::string() : std::string(dir);
}

// Feeds a whole PCM source in 256-frame grains; returns content frames and
// fills `contentOut` with the delivered PCM (excluding silence padding).
struct FeedResult {
  uint64_t contentFrames = 0;
  uint64_t grains = 0;
  std::vector<int16_t> contentOut;
};

FeedResult feedAll(MovieAudioGrainFeeder& feeder, Ps4AudioOutClock* clock,
                   uint32_t grainFrames = 256, uint32_t stopAfterGrains = 0) {
  FeedResult result;
  std::vector<int16_t> grain(static_cast<size_t>(grainFrames) * 2u);
  while (!feeder.atEnd()) {
    if (stopAfterGrains != 0 && result.grains >= stopAfterGrains) {
      break;
    }
    const uint32_t content =
        feeder.renderGrain(grain.data(), grainFrames, clock);
    ++result.grains;
    if (content > 0) {
      result.contentOut.insert(result.contentOut.end(), grain.begin(),
                               grain.begin() + static_cast<size_t>(content) * 2u);
      result.contentFrames += content;
    }
    if (content == 0) {
      // A source that produces no data and is not atEnd() would loop forever;
      // for full-stream feeding treat a starved grain as end of test.
      break;
    }
  }
  return result;
}

// ---------------------------------------------------------------------------
// 1. Clock baseline semantics (kept compatible with ps4_core_tests).
// ---------------------------------------------------------------------------
void testClockLegacySemantics() {
  Ps4AudioOutClockConfig config;
  Ps4AudioOutClock clock(config);
  CHECK(clock.config().sampleRate == 48000u);
  CHECK(clock.config().nominalGrainFrames == 256u);
  CHECK(clock.config().maxDebtFrames == 24000u);
  CHECK(clock.config().repayFramesPerGrain == 16u);
  CHECK(!clock.available());
  CHECK(!clock.isPlaying());
  CHECK(clock.mediaTimeSeconds() == 0.0);
  CHECK(clock.hardwareFrames() == 0u);
  CHECK(clock.debtFrames() == 0u);

  CHECK(clock.anchor(0.0));
  CHECK(clock.available());
  CHECK(clock.isAnchored());
  CHECK(!clock.isPlaying());
  CHECK(clock.submitGrain(256, 256) == 0u);  // paused grain
  CHECK(clock.stats().pausedGrains == 1u);
  CHECK(clock.hardwareFrames() == 0u);

  clock.setPlaying(true);
  for (int i = 0; i < 48; ++i) {
    CHECK(clock.submitGrain(256, 256) == 0u);
  }
  CHECK(clock.hardwareFrames() == 12288u);
  CHECK_NEAR(clock.mediaTimeSeconds(), 0.256, 1e-12);
  Ps4AudioOutClockStats stats = clock.stats();
  CHECK(stats.grainsSubmitted == 48u);
  CHECK(stats.contentGrains == 48u);
  CHECK(stats.underrunGrains == 0u);

  // Underrun debt + repayment math.
  Ps4AudioOutClock debtClock;
  CHECK(debtClock.anchor(0.0));
  debtClock.setPlaying(true);
  CHECK(debtClock.submitGrain(256, 0) == 0u);
  CHECK(debtClock.debtFrames() == 256u);
  uint32_t repay = 0;
  for (int i = 0; i < 16; ++i) {
    repay = debtClock.submitGrain(256, 256);
    CHECK(repay == 16u);
  }
  CHECK(debtClock.debtFrames() == 0u);
  CHECK(debtClock.stats().repaidFrames == 256u);
  CHECK(debtClock.submitGrain(256, 256) == 0u);

  // Debt cap 500 ms at 48 kHz.
  Ps4AudioOutClock capClock;
  CHECK(capClock.anchor(0.0));
  capClock.setPlaying(true);
  for (int i = 0; i < 100; ++i) {
    capClock.submitGrain(256, 0);
  }
  CHECK(capClock.debtFrames() == 24000u);
  CHECK(capClock.stats().droppedDebtFrames == 100u * 256u - 24000u);

  // State-explicit grain accounting: the feeder decides once per grain
  // whether it rendered playing PCM or paused silence. A concurrent
  // pause()/resume() must not reclassify an in-flight grain.
  {
    Ps4AudioOutClock raceClock;
    CHECK(raceClock.anchor(0.0));
    raceClock.setPlaying(false);
    raceClock.notePausedGrain(256);  // rendered paused; resume races in
    raceClock.setPlaying(true);
    CHECK(raceClock.hardwareFrames() == 0u);
    CHECK(raceClock.stats().pausedGrains == 1u);
    // Rendered playing; pause races in before submission. PCM was consumed
    // for this grain, so the device timeline must still account for it.
    CHECK(raceClock.submitPlayingGrain(256, 256) == 0u);
    raceClock.setPlaying(false);
    CHECK(raceClock.submitPlayingGrain(256, 128) == 0u);
    CHECK(raceClock.hardwareFrames() == 512u);
    CHECK(raceClock.debtFrames() == 128u);
    // Unavailable clock never advances even for a playing grain.
    raceClock.markUnavailable("device lost");
    CHECK(raceClock.submitPlayingGrain(256, 256) == 0u);
    CHECK(raceClock.hardwareFrames() == 512u);
    CHECK(raceClock.stats().pausedGrains == 2u);
  }

  // Seek resets hardware count and debt, keeps base.
  capClock.onSeek(12.5);
  CHECK(capClock.hardwareFrames() == 0u);
  CHECK(capClock.debtFrames() == 0u);
  CHECK_NEAR(capClock.mediaTimeSeconds(), 12.5, 1e-12);
  CHECK(capClock.stats().seeks == 1u);

  capClock.setAvSyncOffsetMs(25.0);
  CHECK_NEAR(capClock.mediaTimeSeconds(), 12.525, 1e-12);
  CHECK_NEAR(capClock.avSyncOffsetMs(), 25.0, 1e-12);

  // Invalid configure is rejected and keeps previous config.
  std::string error;
  Ps4AudioOutClockConfig bad = config;
  bad.sampleRate = 4000;
  CHECK(!capClock.configure(bad, &error));
  CHECK(capClock.config().sampleRate == 48000u);
  CHECK(!error.empty());

  // Invalid anchor marks unavailable.
  CHECK(!capClock.anchor(std::nan("")));
  CHECK(!capClock.available());
  capClock.markUnavailable("movie has no audio track");
  CHECK(capClock.unavailableReason() == "movie has no audio track");
}

// ---------------------------------------------------------------------------
// 2. Concurrent audio-thread submitGrain vs game-thread readers/seek/pause.
// ---------------------------------------------------------------------------
void testClockConcurrentThreads() {
  Ps4AudioOutClock clock;
  CHECK(clock.anchor(0.0));
  clock.setPlaying(true);

  constexpr int kGrains = 60000;
  std::atomic<bool> done{false};
  std::atomic<uint64_t> bad{0};
  std::atomic<uint64_t> snapshots{0};

  std::thread audio([&] {
    for (int i = 0; i < kGrains; ++i) {
      clock.submitGrain(256, (i % 1000 == 500) ? 0 : 256);
      if ((i % 4096) == 0) {
        std::this_thread::yield();
      }
    }
    done.store(true, std::memory_order_release);
  });

  std::thread reader([&] {
    double last = -1.0;
    while (!done.load(std::memory_order_acquire)) {
      const double t = clock.mediaTimeSeconds();
      const Ps4AudioOutClockStats s = clock.stats();
      if (!std::isfinite(t) || t < last - 1e-12) {
        bad.fetch_add(1, std::memory_order_relaxed);
      }
      last = t;
      // Every snapshot must be internally consistent (seqlock).
      if (s.framesOutput != s.grainsSubmitted * 256u) {
        bad.fetch_add(1, std::memory_order_relaxed);
      }
      if (s.contentFrames + s.silenceFrames != s.framesOutput) {
        bad.fetch_add(1, std::memory_order_relaxed);
      }
      if (s.contentGrains + s.underrunGrains != s.grainsSubmitted) {
        bad.fetch_add(1, std::memory_order_relaxed);
      }
      snapshots.fetch_add(1, std::memory_order_relaxed);
    }
  });

  audio.join();
  reader.join();

  CHECK(bad.load() == 0u);
  CHECK(snapshots.load() > 0u);
  const Ps4AudioOutClockStats finalStats = clock.stats();
  CHECK(finalStats.grainsSubmitted == static_cast<uint64_t>(kGrains));
  CHECK(finalStats.framesOutput == static_cast<uint64_t>(kGrains) * 256u);
  CHECK(finalStats.underrunGrains == static_cast<uint64_t>(kGrains / 1000));
  CHECK(finalStats.contentGrains ==
        static_cast<uint64_t>(kGrains) - finalStats.underrunGrains);
  CHECK(clock.hardwareFrames() == static_cast<uint64_t>(kGrains) * 256u);
  CHECK_NEAR(clock.mediaTimeSeconds(),
             static_cast<double>(kGrains) * 256.0 / 48000.0, 1e-9);

  // Phase 2: game thread seeks/pauses while the audio thread submits grains.
  std::atomic<uint64_t> bad2{0};
  std::atomic<bool> done2{false};
  std::thread audio2([&] {
    for (int i = 0; i < 30000; ++i) {
      clock.submitGrain(256, 256);
      if ((i % 1024) == 0) {
        std::this_thread::yield();
      }
    }
    done2.store(true, std::memory_order_release);
  });
  std::thread reader2([&] {
    while (!done2.load(std::memory_order_acquire)) {
      const double t = clock.mediaTimeSeconds();
      const Ps4AudioOutClockStats s = clock.stats();
      if (!std::isfinite(t) || t < 0.0) {
        bad2.fetch_add(1, std::memory_order_relaxed);
      }
      if (s.framesOutput != s.grainsSubmitted * 256u) {
        bad2.fetch_add(1, std::memory_order_relaxed);
      }
      if (s.contentFrames + s.silenceFrames != s.framesOutput) {
        bad2.fetch_add(1, std::memory_order_relaxed);
      }
      if (s.contentGrains + s.underrunGrains != s.grainsSubmitted) {
        bad2.fetch_add(1, std::memory_order_relaxed);
      }
    }
  });
  for (int i = 0; i < 60; ++i) {
    clock.setPlaying((i % 3) != 0);
    if ((i % 5) == 0) {
      clock.onSeek(static_cast<double>(i) * 0.1);
    }
    std::this_thread::yield();
  }
  clock.setPlaying(true);
  audio2.join();
  reader2.join();
  CHECK(bad2.load() == 0u);
  CHECK(clock.available());
  CHECK(clock.playing());
}

// ---------------------------------------------------------------------------
// 3. Feeder grain assembly + priming trim (synthetic pattern PCM).
// ---------------------------------------------------------------------------
void testFeederGrainAssemblyAndTrim() {
  const size_t totalFrames = 1636;  // 1024 priming + 2*256 + 100 tail
  MemoryPcmSource source(makePatternFrames(totalFrames));
  const std::vector<int16_t> pattern = makePatternFrames(totalFrames);

  MovieAudioGrainConfig cfg;
  cfg.primingTrimFrames = 1024;
  MovieAudioGrainFeeder feeder(cfg);
  std::string error;
  CHECK(feeder.configure(cfg, &error));
  CHECK(feeder.setSource(&source, &error));

  Ps4AudioOutClock clock;
  CHECK(clock.anchor(0.0));
  clock.setPlaying(true);

  CHECK(feeder.restart(0.0, true, &error));
  int16_t grain[256 * 2];

  // Grain 1: priming trim 1024 consumed first, then 256 content frames.
  uint32_t content = feeder.renderGrain(grain, 256, &clock);
  CHECK(content == 256u);
  CHECK(std::memcmp(grain, pattern.data() + 1024 * 2,
                    256 * 2 * sizeof(int16_t)) == 0);
  CHECK(clock.hardwareFrames() == 256u);
  CHECK(clock.stats().contentGrains == 1u);

  // Grain 2: next 256 content frames.
  content = feeder.renderGrain(grain, 256, &clock);
  CHECK(content == 256u);
  CHECK(std::memcmp(grain, pattern.data() + (1024 + 256) * 2,
                    256 * 2 * sizeof(int16_t)) == 0);

  // Grain 3: 100 tail frames + 156 zero-padded silence (partial/underrun).
  content = feeder.renderGrain(grain, 256, &clock);
  CHECK(content == 100u);
  CHECK(std::memcmp(grain, pattern.data() + (1024 + 512) * 2,
                    100 * 2 * sizeof(int16_t)) == 0);
  for (size_t i = 100 * 2; i < 256 * 2; ++i) {
    CHECK(grain[i] == 0);
  }
  CHECK(clock.stats().underrunGrains == 1u);
  CHECK(clock.stats().contentFrames == 612u);
  CHECK(clock.stats().silenceFrames == 156u);
  CHECK(clock.debtFrames() == 156u);
  CHECK(clock.hardwareFrames() == 768u);

  // Grain 4: EOF -> full silence, debt grows by 256.
  content = feeder.renderGrain(grain, 256, &clock);
  CHECK(content == 0u);
  for (size_t i = 0; i < 256 * 2; ++i) {
    CHECK(grain[i] == 0);
  }
  CHECK(clock.debtFrames() == 156u + 256u);
  CHECK(clock.stats().underrunGrains == 2u);

  const MovieAudioGrainFeederStats fs = feeder.stats();
  CHECK(fs.primingFramesTrimmed == 1024u);
  CHECK(fs.fullGrains == 2u);
  CHECK(fs.partialGrains == 1u);
  CHECK(fs.starvedGrains == 1u);
  CHECK(fs.contentFrames == 612u);
  CHECK(fs.silenceFrames == 156u + 256u);
  CHECK(fs.framesRendered == 1024u);
  CHECK(fs.grainsRendered == 4u);
  CHECK(fs.eofGrains >= 1u);

  // Restart without priming trim (mid-stream seek): position maps to frames.
  MemoryPcmSource seekSource(pattern);
  MovieAudioGrainFeeder seekFeeder(cfg);
  CHECK(seekFeeder.setSource(&seekSource, &error));
  Ps4AudioOutClock seekClock;
  CHECK(seekClock.anchor(0.0));
  seekClock.setPlaying(true);
  CHECK(seekFeeder.restart(0.0, true, &error));
  content = seekFeeder.renderGrain(grain, 256, &seekClock);
  CHECK(content == 256u);
  CHECK(seekFeeder.seek(256.0 / 48000.0, &error));  // frame 256, no trim
  content = seekFeeder.renderGrain(grain, 256, &seekClock);
  CHECK(content == 256u);
  CHECK(std::memcmp(grain, pattern.data() + 256 * 2,
                    256 * 2 * sizeof(int16_t)) == 0);
  CHECK(seekFeeder.stats().seeks == 1u);
  CHECK(seekFeeder.stats().restarts == 2u);  // initial restart + seek
  CHECK(seekFeeder.stats().primingFramesTrimmed == 1024u);
}

// ---------------------------------------------------------------------------
// 4. Underrun debt repayment drops decoded frames from the next grain.
// ---------------------------------------------------------------------------
void testFeederRepaymentAfterUnderrun() {
  const size_t totalFrames = 256 * 40;
  StallablePcmSource source(totalFrames);
  MovieAudioGrainFeeder feeder;
  std::string error;
  CHECK(feeder.setSource(&source, &error));

  Ps4AudioOutClock clock;
  CHECK(clock.anchor(0.0));
  clock.setPlaying(true);
  CHECK(feeder.restart(0.0, false, &error));

  source.stall = true;
  int16_t grain[256 * 2];
  uint32_t content = feeder.renderGrain(grain, 256, &clock);
  CHECK(content == 0u);
  CHECK(clock.debtFrames() == 256u);
  CHECK(feeder.stats().starvedGrains == 1u);

  source.stall = false;
  // First full grain: starts at source frame 0 (no repayment pending yet).
  content = feeder.renderGrain(grain, 256, &clock);
  CHECK(content == 256u);
  CHECK(std::memcmp(grain, source.pcm(), 256 * 2 * sizeof(int16_t)) == 0);
  CHECK(feeder.stats().pendingRepayFrames == 16u);
  CHECK(clock.debtFrames() == 240u);

  // Next grain drops 16 frames, then reads 256 -> source frames 272..527.
  content = feeder.renderGrain(grain, 256, &clock);
  CHECK(content == 256u);
  CHECK(std::memcmp(grain, source.pcm() + 272 * 2,
                    256 * 2 * sizeof(int16_t)) == 0);
  CHECK(feeder.stats().repayFramesDropped == 16u);
  CHECK(source.position() == 528u);
  CHECK(clock.debtFrames() == 224u);

  // 14 more full grains repay the rest (debt 256 = 16 * 16 grains total:
  // 1 already repaid + this loop), then one more drop of the 16th repayment.
  for (int i = 0; i < 14; ++i) {
    content = feeder.renderGrain(grain, 256, &clock);
    CHECK(content == 256u);
  }
  CHECK(clock.debtFrames() == 0u);
  CHECK(feeder.stats().repayFramesDropped == 15u * 16u);
  CHECK(feeder.stats().pendingRepayFrames == 16u);  // returned by 16th grain

  // 17th grain applies the final 16-frame repayment drop.
  content = feeder.renderGrain(grain, 256, &clock);
  CHECK(content == 256u);
  CHECK(clock.debtFrames() == 0u);
  CHECK(feeder.stats().repayFramesDropped == 256u);
  CHECK(feeder.stats().pendingRepayFrames == 0u);
  CHECK(clock.stats().repaidFrames == 256u);
  CHECK(clock.stats().repaymentGrains == 16u);

  // No further drops once debt is repaid.
  const size_t before = source.position();
  content = feeder.renderGrain(grain, 256, &clock);
  CHECK(content == 256u);
  CHECK(source.position() == before + 256u);
  CHECK(feeder.stats().repayFramesDropped == 256u);
}

// ---------------------------------------------------------------------------
// 5. Pause gating, float bridge and runtime callback trampoline.
// ---------------------------------------------------------------------------
void testFeederPauseAndFloatBridge() {
  const size_t totalFrames = 2048;
  MemoryPcmSource source(makePatternFrames(totalFrames));
  const std::vector<int16_t> pattern = makePatternFrames(totalFrames);
  MovieAudioGrainFeeder feeder;
  std::string error;
  CHECK(feeder.setSource(&source, &error));
  CHECK(feeder.restart(0.0, true, &error));

  Ps4AudioOutClock clock;
  CHECK(clock.anchor(0.0));
  // Not playing yet: feeder emits silence, consumes nothing, clock pauses.
  int16_t grain[256 * 2];
  uint32_t content = feeder.renderGrain(grain, 256, &clock);
  CHECK(content == 0u);
  for (size_t i = 0; i < 256 * 2; ++i) {
    CHECK(grain[i] == 0);
  }
  CHECK(source.position() == 0u);
  CHECK(clock.hardwareFrames() == 0u);
  CHECK(clock.stats().pausedGrains == 1u);
  CHECK(feeder.stats().pausedGrains == 1u);

  clock.setPlaying(true);
  content = feeder.renderGrain(grain, 256, &clock);
  CHECK(content == 256u);
  CHECK(std::memcmp(grain, pattern.data(), 256 * 2 * sizeof(int16_t)) == 0);
  CHECK(source.position() == 256u);
  CHECK(clock.hardwareFrames() == 256u);

  // Pause again: clock freezes, source position unchanged.
  clock.setPlaying(false);
  content = feeder.renderGrain(grain, 256, &clock);
  CHECK(content == 0u);
  CHECK(source.position() == 256u);
  CHECK(clock.hardwareFrames() == 256u);
  CHECK(clock.stats().pausedGrains == 2u);

  // Float bridge: 2 grains (512 frames) with clock playing.
  clock.setPlaying(true);
  std::vector<float> floats(512 * 2, 0.0f);
  feeder.renderFloat(floats.data(), 512, &clock);
  for (size_t i = 0; i < 512 * 2; ++i) {
    const float expected = std::max(
        -1.0f, std::min(1.0f, static_cast<float>(pattern[256 * 2 + i]) / 32767.0f));
    CHECK(floats[i] == expected);
  }
  CHECK(source.position() == 256u + 512u);
  CHECK(clock.hardwareFrames() == 256u + 512u);

  // Runtime callback trampoline with a single 256-frame block.
  MovieAudioRuntimeCallback binding;
  binding.feeder = &feeder;
  binding.clock = &clock;
  std::vector<float> block(256 * 2, 0.0f);
  MovieAudioRuntimeCallback::trampoline(&binding, block.data(), 256);
  CHECK(source.position() == 256u + 512u + 256u);
  CHECK(clock.hardwareFrames() == 256u + 512u + 256u);
  CHECK(block[0] == pattern[768 * 2] / 32767.0f);

  // Null user fills silence.
  std::vector<float> silence(16 * 2, 1.0f);
  MovieAudioRuntimeCallback::trampoline(nullptr, silence.data(), 16);
  for (float v : silence) {
    CHECK(v == 0.0f);
  }
}

// ---------------------------------------------------------------------------
// 6. Real original movie PCM through the feeder + clock.
// ---------------------------------------------------------------------------
struct RealPcmCase {
  const char* file;
  uint64_t frames;
  const char* sha256;
};

void testRealOriginalMoviePcm() {
  const std::string dir = pcmDir();
  if (dir.empty()) {
    std::cout << "  [SKIP] DG_MOVIE_AUDIO_PCM_DIR not set\n";
    return;
  }
  const RealPcmCase cases[] = {
      {"logo_en.s16le", 1946000u,
       "4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc"},
      {"logo_jp.s16le", 1946000u,
       "4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc"},
      {"logo_sc.s16le", 1946000u,
       "4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc"},
      {"movie0.s16le", 52000u,
       "6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c"},
  };
  for (const RealPcmCase& testCase : cases) {
    std::vector<int16_t> pcm;
    const std::string path = dir + "/" + testCase.file;
    if (!readPcmFile(path, &pcm)) {
      std::cout << "  [MISSING] " << path << "\n";
      CHECK_MSG(false, "missing PCM fixture " + path);
      continue;
    }
    CHECK(pcm.size() == testCase.frames * 2u);
    CHECK(sha256Pcm(pcm) == testCase.sha256);

    MemoryPcmSource source(pcm);
    MovieAudioGrainFeeder feeder;
    std::string error;
    CHECK(feeder.setSource(&source, &error));
    Ps4AudioOutClock clock;
    CHECK(clock.anchor(0.0));
    clock.setPlaying(true);
    CHECK(feeder.restart(0.0, true, &error));

    const FeedResult result = feedAll(feeder, &clock, 256);
    CHECK(result.contentFrames == testCase.frames);
    CHECK(result.contentOut.size() == pcm.size());
    CHECK(sha256Pcm(result.contentOut) == testCase.sha256);

    const uint64_t expectedGrains =
        (testCase.frames + 255u) / 256u;
    const uint64_t expectedHw = expectedGrains * 256u;
    const uint32_t tail = static_cast<uint32_t>(testCase.frames % 256u);
    const Ps4AudioOutClockStats cs = clock.stats();
    CHECK(cs.grainsSubmitted == expectedGrains);
    CHECK(cs.framesOutput == expectedHw);
    CHECK(cs.contentFrames == testCase.frames);
    CHECK(cs.silenceFrames == expectedHw - testCase.frames);
    CHECK(cs.underrunGrains == 1u);  // only the final partial grain
    CHECK(cs.contentGrains == expectedGrains - 1u);
    CHECK(cs.pausedGrains == 0u);
    CHECK(clock.hardwareFrames() == expectedHw);
    CHECK(clock.debtFrames() == (expectedHw - testCase.frames));

    const MovieAudioGrainFeederStats fs = feeder.stats();
    CHECK(fs.fullGrains == expectedGrains - 1u);
    CHECK(fs.partialGrains == (tail == 0 ? 0u : 1u));
    CHECK(fs.primingFramesTrimmed == 0u);
    CHECK(fs.repayFramesDropped == 0u);  // debt created only by the last grain
    CHECK(fs.contentFrames == testCase.frames);
    CHECK(fs.eofGrains == 1u);

    std::cout << "  [real] " << testCase.file << " frames=" << result.contentFrames
              << " grains=" << cs.grainsSubmitted
              << " hw=" << cs.framesOutput
              << " media_s=" << std::fixed << std::setprecision(6)
              << clock.mediaTimeSeconds() << " sha256=" << testCase.sha256
              << "\n";
  }

  // Prepared-pack priming trim (elst media_time=1024): drop first 1024 frames.
  std::vector<int16_t> logo;
  CHECK(readPcmFile(dir + "/logo_en.s16le", &logo));
  if (logo.size() == 1946000u * 2u) {
    MemoryPcmSource source(logo);
    MovieAudioGrainConfig trimCfg;
    trimCfg.primingTrimFrames = 1024;
    MovieAudioGrainFeeder feeder(trimCfg);
    std::string error;
    CHECK(feeder.setSource(&source, &error));
    Ps4AudioOutClock clock;
    CHECK(clock.anchor(0.0));
    clock.setPlaying(true);
    CHECK(feeder.restart(0.0, true, &error));
    const FeedResult result = feedAll(feeder, &clock, 256);
    CHECK(result.contentFrames == 1946000u - 1024u);
    CHECK(feeder.stats().primingFramesTrimmed == 1024u);
    CHECK(sha256Pcm(result.contentOut) == sha256Pcm(logo, 1024 * 2));
    std::cout << "  [trim] logo_en trimmed 1024 -> frames="
              << result.contentFrames
              << " sha256=" << sha256Pcm(result.contentOut) << "\n";
  }
}

// ---------------------------------------------------------------------------
// 7. A/V sync: VideoPlayer driven by Ps4AudioOutClock fed with real logo PCM.
// ---------------------------------------------------------------------------
void testAvSyncWithVideoPlayerRealPcm() {
  const std::string dir = pcmDir();
  if (dir.empty()) {
    std::cout << "  [SKIP] DG_MOVIE_AUDIO_PCM_DIR not set\n";
    return;
  }
  std::vector<int16_t> logo;
  if (!readPcmFile(dir + "/logo_en.s16le", &logo)) {
    std::cout << "  [SKIP] logo_en.s16le missing\n";
    return;
  }
  CHECK(logo.size() == 1946000u * 2u);

  MemoryPcmSource source(logo);
  MovieAudioGrainFeeder feeder;
  std::string error;
  CHECK(feeder.setSource(&source, &error));

  Ps4AudioOutClock clock;
  std::string playerError;
  MemoryFrameUploader uploader;
  PlaybackOptions options;
  options.loopCount = 0;
  options.autoplay = false;
  options.audioStallTimeoutSeconds = 0.5;
  auto video = std::make_unique<SyntheticVideoSource>(16, 16, 24.0, 973);
  VideoPlayer player;
  CHECK(player.open(std::move(video), "synthetic://T_PRERENDER_OP_EN",
                    options, &uploader, &clock, &playerError));
  CHECK(clock.anchor(0.0));
  clock.setPlaying(true);
  CHECK(feeder.restart(0.0, true, &error));
  player.play();

  const double dt = 1.0 / 60.0;
  double budget = 0.0;
  std::vector<int16_t> devicePcm;
  devicePcm.reserve(logo.size() + 512);
  uint64_t grainsSubmitted = 0;
  int ticks = 0;
  bool ended = false;
  UpdateResult last;
  bool audioSource = true;
  bool feeding = true;
  while (ticks < 4000) {
    budget += 800.0;  // 48000 frames/s / 60 ticks/s
    while (budget >= 256.0 && feeding) {
      int16_t grain[256 * 2];
      const uint32_t content = feeder.renderGrain(grain, 256, &clock);
      ++grainsSubmitted;
      budget -= 256.0;
      devicePcm.insert(devicePcm.end(), grain, grain + content * 2);
      if (source.atEnd()) {
        feeding = false;
      }
    }
    last = player.update(dt);
    ++ticks;
    if (last.clockSource != ClockSource::Audio) {
      audioSource = false;
    }
    if (last.ended) {
      ended = true;
      break;
    }
  }
  CHECK(ended);
  CHECK(audioSource);
  CHECK(player.state() == PlaybackState::Ended);
  CHECK(uploader.uploadCount() > 0u);
  CHECK(uploader.lastFrameIndex() == 972u);
  const PlaybackStats ps = player.stats();
  CHECK(ps.framesPresented == 973u);
  CHECK(ps.audioDrivenUpdates > 0u);
  CHECK(ps.audioDrivenUpdates == ps.updates);
  CHECK(ps.wallDrivenUpdates == 0u);
  CHECK(ps.audioFallbackUpdates == 0u);
  CHECK(ps.audioStallFallbacks == 0u);
  CHECK(ps.maxAudioDriftSeconds < 0.05);
  CHECK(player.currentFrameIndex() == 972u);

  CHECK(devicePcm.size() == logo.size());
  CHECK(sha256Pcm(devicePcm) ==
        "4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc");
  CHECK(source.position() == source.frameCount());
  const Ps4AudioOutClockStats cs = clock.stats();
  CHECK(grainsSubmitted == 7602u);
  CHECK(cs.grainsSubmitted == 7602u);
  CHECK(cs.framesOutput == 1946112u);
  CHECK(cs.contentFrames == 1946000u);
  CHECK(cs.silenceFrames == 112u);
  CHECK(cs.contentGrains == 7601u);
  CHECK(cs.underrunGrains == 1u);
  CHECK(cs.pausedGrains == 0u);
  CHECK(clock.hardwareFrames() == 1946112u);
  CHECK(clock.debtFrames() == 112u);
  CHECK_NEAR(clock.mediaTimeSeconds(), 1946112.0 / 48000.0, 1e-9);
  CHECK(feeder.stats().contentFrames == 1946000u);

  std::cout << "  [avsync] ticks=" << ticks << " updates=" << ps.updates
            << " audio_driven=" << ps.audioDrivenUpdates
            << " wall_driven=" << ps.wallDrivenUpdates
            << " fallback=" << ps.audioFallbackUpdates
            << " stall_fallbacks=" << ps.audioStallFallbacks
            << " frames_presented=" << ps.framesPresented
            << " max_drift_s=" << std::fixed << std::setprecision(6)
            << ps.maxAudioDriftSeconds
            << " clock_s=" << clock.mediaTimeSeconds()
            << " pcm_frames=" << devicePcm.size() / 2u << "\n";
}

// ---------------------------------------------------------------------------
// 8. Movie 51 (no audio track): wall-clock path, no stall fallbacks.
// ---------------------------------------------------------------------------
void testNoAudioMovieWallClock() {
  Ps4AudioOutClock clock;
  clock.markUnavailable("movie has no audio track");
  MemoryFrameUploader uploader;
  PlaybackOptions options;
  options.loopCount = 0;
  options.autoplay = false;
  std::string error;
  auto source = std::make_unique<SyntheticVideoSource>(16, 16, 24.0, 100);
  VideoPlayer player;
  CHECK(player.open(std::move(source), "synthetic://T_FAM_RULE_CUTIN", options,
                    &uploader, &clock, &error));
  clock.markUnavailable("movie has no audio track");
  CHECK(!clock.available());
  CHECK(clock.mediaTimeSeconds() == 0.0);
  player.play();
  bool ended = false;
  int ticks = 0;
  while (ticks < 600) {
    const UpdateResult r = player.update(1.0 / 60.0);
    ++ticks;
    if (r.ended) {
      ended = true;
      break;
    }
  }
  CHECK(ended);
  const PlaybackStats ps = player.stats();
  CHECK(ps.audioDrivenUpdates == 0u);
  CHECK(ps.wallDrivenUpdates == ps.updates);
  CHECK(ps.audioFallbackUpdates == 0u);
  CHECK(ps.audioStallFallbacks == 0u);
  CHECK(ps.framesPresented == 100u);
  CHECK(player.state() == PlaybackState::Ended);
  CHECK(clock.hardwareFrames() == 0u);
  CHECK(clock.stats().pausedGrains == 0u);
}

}  // namespace

int main() {
  std::setvbuf(stdout, nullptr, _IONBF, 0);
  runTest("movie_audio_clock_legacy", testClockLegacySemantics);
  runTest("movie_audio_clock_concurrent", testClockConcurrentThreads);
  runTest("movie_audio_feeder_grain_trim", testFeederGrainAssemblyAndTrim);
  runTest("movie_audio_feeder_repayment", testFeederRepaymentAfterUnderrun);
  runTest("movie_audio_feeder_pause_float", testFeederPauseAndFloatBridge);
  runTest("movie_audio_real_pcm", testRealOriginalMoviePcm);
  runTest("movie_audio_avsync_player", testAvSyncWithVideoPlayerRealPcm);
  runTest("movie_audio_no_audio_wall", testNoAudioMovieWallClock);

  std::cout << (dg::video::test::g_failures == 0 ? "PASS" : "FAIL") << " "
            << dg::video::test::g_checks << " checks, "
            << dg::video::test::g_failures << " failures\n";
  return dg::video::test::g_failures == 0 ? 0 : 1;
}
