// Shared deterministic test harness for the r09 A/V sync tests.
#pragma once

#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "avsync/platform_timer.h"
#include "host_sources.h"
#include "render/renderer.h"
#include "video_types.h"
#include "video_uploader.h"

namespace dg::avsync::test {

inline int g_checks = 0;
inline int g_failures = 0;
inline std::string g_timingReport;

inline void checkNearImpl(double actual, double expected, double tolerance,
                          const char* expr, const char* file, int line) {
  ++g_checks;
  if (!std::isfinite(actual) || std::fabs(actual - expected) > tolerance) {
    ++g_failures;
    std::cerr << "FAIL " << file << ":" << line << ": " << expr
              << " actual=" << actual << " expected=" << expected
              << " tolerance=" << tolerance << "\n";
  }
}

#define CHECK(cond)                                                        \
  do {                                                                     \
    ++::dg::avsync::test::g_checks;                                        \
    if (!(cond)) {                                                         \
      ++::dg::avsync::test::g_failures;                                    \
      std::cerr << "FAIL " << __FILE__ << ":" << __LINE__ << ": " << #cond \
                << "\n";                                                   \
    }                                                                      \
  } while (0)

#define CHECK_MSG(cond, msg)                                              \
  do {                                                                    \
    ++::dg::avsync::test::g_checks;                                       \
    if (!(cond)) {                                                        \
      ++::dg::avsync::test::g_failures;                                   \
      std::cerr << "FAIL " << __FILE__ << ":" << __LINE__ << ": " << #cond \
                << " (" << msg << ")\n";                                  \
    }                                                                     \
  } while (0)

#define CHECK_NEAR(actual, expected, tolerance)                          \
  ::dg::avsync::test::checkNearImpl((actual), (expected), (tolerance),   \
                                    #actual " ~= " #expected, __FILE__,   \
                                    __LINE__)

// Deterministic physical-style temporary directory, removed on destruction.
class TempDir {
 public:
  explicit TempDir(const std::string& tag) {
    static uint64_t counter = 0;
    const auto stamp =
        std::chrono::steady_clock::now().time_since_epoch().count();
    path_ = std::filesystem::temp_directory_path() /
            ("dg_avsync_r09_" + tag + "_" + std::to_string(stamp) + "_" +
             std::to_string(++counter));
    std::error_code ec;
    std::filesystem::remove_all(path_, ec);
    std::filesystem::create_directories(path_, ec);
  }
  ~TempDir() {
    std::error_code ec;
    std::filesystem::remove_all(path_, ec);
  }
  TempDir(const TempDir&) = delete;
  TempDir& operator=(const TempDir&) = delete;

  const std::filesystem::path& path() const { return path_; }
  std::string str() const { return path_.string(); }
  std::string file(const std::string& name) const {
    return (path_ / name).string();
  }

 private:
  std::filesystem::path path_;
};

// Uniform-color synthetic video frames (same color for every pixel so a
// renderer screenshot sample identifies the frame without sampling details).
inline dg::render::Color frameColor(uint32_t index) {
  return dg::render::Color(static_cast<uint8_t>(20 + 40 * index),
                           static_cast<uint8_t>(60 + 15 * index),
                           static_cast<uint8_t>(200 - 25 * index), 255);
}

inline std::vector<uint8_t> makeUniformFrame(uint32_t width, uint32_t height,
                                             uint32_t index) {
  const dg::render::Color c =
      dg::render::Color(static_cast<uint8_t>(20 + 40 * index),
                        static_cast<uint8_t>(60 + 15 * index),
                        static_cast<uint8_t>(200 - 25 * index), 255);
  std::vector<uint8_t> pixels(static_cast<size_t>(width) * height * 4);
  for (size_t i = 0; i < pixels.size(); i += 4) {
    pixels[i + 0] = c.r;
    pixels[i + 1] = c.g;
    pixels[i + 2] = c.b;
    pixels[i + 3] = c.a;
  }
  return pixels;
}

// Distinct per-pixel pattern for texture upload verification.
inline std::vector<uint8_t> makePatternFrame(uint32_t width, uint32_t height,
                                             uint32_t seed) {
  std::vector<uint8_t> pixels(static_cast<size_t>(width) * height * 4);
  for (uint32_t y = 0; y < height; ++y) {
    for (uint32_t x = 0; x < width; ++x) {
      const size_t i = (static_cast<size_t>(y) * width + x) * 4;
      pixels[i + 0] = static_cast<uint8_t>((x * 40 + y * 17 + seed * 13) & 0xFF);
      pixels[i + 1] = static_cast<uint8_t>((x * 7 + y * 53 + seed * 29) & 0xFF);
      pixels[i + 2] = static_cast<uint8_t>((x * 19 + y * 11 + seed * 71) & 0xFF);
      pixels[i + 3] = 255;
    }
  }
  return pixels;
}

inline bool writeSyntheticDirectory(const std::filesystem::path& dir,
                                    uint32_t width, uint32_t height,
                                    double fps, uint32_t frameCount) {
  std::error_code ec;
  std::filesystem::create_directories(dir, ec);
  for (uint32_t i = 0; i < frameCount; ++i) {
    std::ostringstream name;
    name << "frame_" << std::setw(6) << std::setfill('0') << i << ".rgba";
    std::ofstream out(dir / name.str(), std::ios::binary);
    if (!out) {
      return false;
    }
    const std::vector<uint8_t> pixels = makeUniformFrame(width, height, i);
    out.write(reinterpret_cast<const char*>(pixels.data()),
              static_cast<std::streamsize>(pixels.size()));
    if (!out) {
      return false;
    }
  }
  (void)fps;
  return true;
}

inline bool writeSyntheticDgfv(const std::string& path, uint32_t width,
                               uint32_t height, uint32_t fpsNumerator,
                               uint32_t fpsDenominator,
                               uint32_t frameCount) {
  std::vector<std::vector<uint8_t>> frames;
  frames.reserve(frameCount);
  for (uint32_t i = 0; i < frameCount; ++i) {
    frames.push_back(makeUniformFrame(width, height, i));
  }
  return dg::video::writeDgfvFile(path, width, height, fpsNumerator,
                                  fpsDenominator, frames, nullptr);
}

// Recording uploader sink: copies uploaded pixels, records frame sequence,
// can inject upload failures for retry tests and counts onVideoClosed calls.
class RecordingUploader final : public dg::video::VideoFrameUploader {
 public:
  bool upload(const dg::video::VideoFrameView& frame,
              std::string* error) override {
    ++attempts;
    if (failNext > 0) {
      --failNext;
      if (error != nullptr) {
        *error = "injected sink failure";
      }
      return false;
    }
    if (frame.data == nullptr || frame.width == 0 || frame.height == 0 ||
        frame.stride < frame.width * 4) {
      if (error != nullptr) {
        *error = "recording uploader: invalid frame view";
      }
      return false;
    }
    const size_t packed = static_cast<size_t>(frame.width) * frame.height * 4;
    pixels.assign(packed, 0);
    for (uint32_t y = 0; y < frame.height; ++y) {
      std::memcpy(pixels.data() + static_cast<size_t>(y) * frame.width * 4,
                  frame.data + static_cast<size_t>(y) * frame.stride,
                  static_cast<size_t>(frame.width) * 4);
    }
    ++uploadCount;
    width = frame.width;
    height = frame.height;
    lastFrameIndex = frame.frameIndex;
    lastMediaTimeSeconds = frame.mediaTimeSeconds;
    frameIndices.push_back(frame.frameIndex);
    return true;
  }

  void onVideoClosed() override { ++closedCount; }

  int attempts = 0;
  int failNext = 0;
  uint64_t uploadCount = 0;
  int closedCount = 0;
  uint32_t width = 0;
  uint32_t height = 0;
  uint32_t lastFrameIndex = 0;
  double lastMediaTimeSeconds = 0.0;
  std::vector<uint32_t> frameIndices;
  std::vector<uint8_t> pixels;
};

inline void writeFile(const std::string& path, const std::string& text) {
  std::ofstream out(path, std::ios::binary | std::ios::trunc);
  out << text;
}

void runClockTests();
void runSchedulerTests();
void runTimelineTests();
void runIntegrationTests();
void runR01ScenarioTests();

}  // namespace dg::avsync::test
