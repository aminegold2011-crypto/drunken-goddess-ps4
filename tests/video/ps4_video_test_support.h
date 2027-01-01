// Shared harness + fakes for the host-testable PS4 video backend tests.
#pragma once

#include <cmath>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>

#include "ps4_videoout.h"
#include "video_types.h"

namespace dg::video::test {

inline int g_checks = 0;
inline int g_failures = 0;
inline std::string g_currentTest;

inline void reportFailure(const char* file, int line,
                          const std::string& expression,
                          const std::string& detail) {
  ++g_failures;
  std::cerr << "FAIL [" << g_currentTest << "] " << file << ":" << line
            << ": " << expression;
  if (!detail.empty()) {
    std::cerr << " -- " << detail;
  }
  std::cerr << "\n";
}

inline void checkNearImpl(double actual, double expected, double tolerance,
                          const char* expr, const char* file, int line) {
  ++g_checks;
  if (!(std::fabs(actual - expected) <= tolerance)) {
    reportFailure(file, line, expr,
                  "actual=" + std::to_string(actual) +
                      " expected=" + std::to_string(expected) +
                      " tol=" + std::to_string(tolerance));
  }
}

#define CHECK(expr)                                                     \
  do {                                                                  \
    ++::dg::video::test::g_checks;                                      \
    if (!(expr)) {                                                      \
      ::dg::video::test::reportFailure(__FILE__, __LINE__, #expr,       \
                                       std::string());                  \
    }                                                                   \
  } while (false)

#define CHECK_MSG(expr, detailExpr)                                     \
  do {                                                                  \
    ++::dg::video::test::g_checks;                                      \
    if (!(expr)) {                                                      \
      ::dg::video::test::reportFailure(__FILE__, __LINE__, #expr,       \
                                       (detailExpr));                   \
    }                                                                   \
  } while (false)

#define CHECK_NEAR(actual, expected, tol)                               \
  ::dg::video::test::checkNearImpl(                                     \
      (actual), (expected), (tol), #actual " ~= " #expected, __FILE__,  \
      __LINE__)

inline void runTest(const char* name, void (*fn)()) {
  g_currentTest = name;
  const int before = g_failures;
  fn();
  std::cout << (g_failures == before ? "[ OK ] " : "[FAIL] ") << name
            << "\n";
}

inline std::vector<uint8_t> makeRgba(uint32_t width, uint32_t height,
                                     uint8_t seed) {
  std::vector<uint8_t> pixels(static_cast<size_t>(width) * height * 4u);
  for (uint32_t y = 0; y < height; ++y) {
    for (uint32_t x = 0; x < width; ++x) {
      const size_t i = (static_cast<size_t>(y) * width + x) * 4u;
      pixels[i + 0] = static_cast<uint8_t>(x * 17u + y * 31u + seed * 3u);
      pixels[i + 1] = static_cast<uint8_t>(x * 5u + y * 11u + seed * 29u);
      pixels[i + 2] = static_cast<uint8_t>(x * 43u + y * 7u + seed * 13u);
      pixels[i + 3] = static_cast<uint8_t>(0xC0u + seed);
    }
  }
  return pixels;
}

inline VideoFrameView makeView(const std::vector<uint8_t>& pixels,
                               uint32_t width, uint32_t height,
                               uint32_t frameIndex = 0) {
  VideoFrameView view;
  view.width = width;
  view.height = height;
  view.stride = width * 4u;
  view.format = PixelFormat::Rgba8;
  view.data = pixels.data();
  view.sizeBytes = pixels.size();
  view.frameIndex = frameIndex;
  view.frameTimestampSeconds = 0.0;
  view.mediaTimeSeconds = 0.0;
  return view;
}

inline bool bufferMatchesRgba(const void* buffer, const uint8_t* rgba,
                              uint32_t width, uint32_t height,
                              uint32_t pitchPixels) {
  const uint32_t* words = static_cast<const uint32_t*>(buffer);
  for (uint32_t y = 0; y < height; ++y) {
    for (uint32_t x = 0; x < width; ++x) {
      const size_t i = (static_cast<size_t>(y) * width + x) * 4u;
      const uint32_t expected = packRgba8ToPs4VideoOutWord(
          rgba[i + 0], rgba[i + 1], rgba[i + 2]);
      if (words[static_cast<size_t>(y) * pitchPixels + x] != expected) {
        return false;
      }
    }
  }
  return true;
}

class FakeClock final : public Ps4VideoClock {
 public:
  uint64_t now = 0;
  uint64_t sleepCalls = 0;
  uint64_t maxSleepMicros = 0;

  uint64_t nowMicros() override { return now; }
  void sleepMicros(uint32_t microseconds) override {
    ++sleepCalls;
    if (microseconds > maxSleepMicros) {
      maxSleepMicros = microseconds;
    }
    now += microseconds;
  }
  void advance(uint64_t microseconds) { now += microseconds; }
};

// Models the subset of OpenOrbis VideoOut state observed by
// Ps4VideoOutSurface. Flips complete only when the test calls completeOldest()
// / completeAll() or when completeOnStatusPoll is armed.
class FakeVideoOutDevice final : public Ps4VideoOutDevice {
 public:
  struct SubmittedFlip {
    int64_t arg = 0;
    int32_t slot = 0;
  };

  int32_t nextHandle = 7;
  int32_t openRc = 0;
  bool failSetAttribute = false;
  bool failRegister = false;
  bool failSetFlipRate = false;
  bool failSubmitFlip = false;
  int32_t closeRc = 0;
  int32_t unregisterRc = 0;
  int32_t submitDoneRc = 0;
  int32_t getStatusRc = 0;

  // When > 0, getFlipStatus completes the oldest in-flight flip on that exact
  // poll call number (1-based across the device lifetime).
  int32_t completeOnStatusPoll = 0;

  int openCalls = 0;
  int closeCalls = 0;
  int setAttributeCalls = 0;
  int registerCalls = 0;
  int unregisterCalls = 0;
  int submitFlipCalls = 0;
  int submitDoneCalls = 0;
  int setFlipRateCalls = 0;
  int getFlipStatusCalls = 0;
  int32_t lastClosedHandle = -99;
  int32_t lastFlipRate = -1;
  int32_t lastFlipType = -1;
  int32_t lastSubmitSlot = -1;
  int64_t lastSubmitArg = -1;

  Ps4VideoOutBufferAttribute lastSetAttribute;
  Ps4VideoOutBufferAttribute lastRegisterAttribute;
  std::vector<void*> registeredBuffers;

  std::vector<SubmittedFlip> inFlight;
  uint64_t statusNum = 0;
  int64_t statusFlipArg = 0;
  int32_t statusCurrentBuffer = -1;
  int32_t numGpuFlipPending = 0;

  std::vector<std::string> events;
  std::vector<int64_t> submittedArgs;

  void resetFlipState() {
    inFlight.clear();
    statusNum = 0;
    statusFlipArg = 0;
    statusCurrentBuffer = -1;
    numGpuFlipPending = 0;
  }

  void completeOldest() {
    if (inFlight.empty()) {
      return;
    }
    const SubmittedFlip flip = inFlight.front();
    inFlight.erase(inFlight.begin());
    ++statusNum;
    statusFlipArg = flip.arg;
    statusCurrentBuffer = flip.slot;
  }

  void completeAll() {
    while (!inFlight.empty()) {
      completeOldest();
    }
  }

  int32_t open(int32_t /*userId*/, int32_t /*busId*/, int32_t mode,
               const void* /*param*/) override {
    ++openCalls;
    (void)mode;
    if (openRc < 0) {
      return openRc;
    }
    resetFlipState();
    return nextHandle;
  }

  int32_t close(int32_t handle) override {
    ++closeCalls;
    lastClosedHandle = handle;
    return closeRc;
  }

  int32_t setBufferAttribute(
      const Ps4VideoOutBufferAttribute& attr) override {
    ++setAttributeCalls;
    lastSetAttribute = attr;
    return failSetAttribute ? -9 : 0;
  }

  int32_t registerBuffers(int32_t /*handle*/, int32_t /*index*/,
                          void* const* buffers, int32_t count,
                          const Ps4VideoOutBufferAttribute& attr) override {
    ++registerCalls;
    lastRegisterAttribute = attr;
    if (failRegister) {
      return -11;
    }
    registeredBuffers.assign(buffers, buffers + count);
    return 0;
  }

  int32_t unregisterBuffers(int32_t /*handle*/, int32_t /*index*/) override {
    ++unregisterCalls;
    registeredBuffers.clear();
    return unregisterRc;
  }

  int32_t submitFlip(int32_t /*handle*/, int32_t bufferIndex,
                     uint32_t flipType, int64_t flipArg) override {
    ++submitFlipCalls;
    lastSubmitSlot = bufferIndex;
    lastFlipType = static_cast<int32_t>(flipType);
    lastSubmitArg = flipArg;
    submittedArgs.push_back(flipArg);
    events.push_back("submitFlip:" + std::to_string(flipArg));
    if (failSubmitFlip) {
      return -13;
    }
    inFlight.push_back(SubmittedFlip{flipArg, bufferIndex});
    return 0;
  }

  int32_t setFlipRate(int32_t /*handle*/, int32_t flipRate) override {
    ++setFlipRateCalls;
    lastFlipRate = flipRate;
    return failSetFlipRate ? -17 : 0;
  }

  int32_t getFlipStatus(int32_t /*handle*/, Ps4FlipStatus* status) override {
    ++getFlipStatusCalls;
    if (getStatusRc < 0) {
      return getStatusRc;
    }
    if (completeOnStatusPoll > 0 &&
        getFlipStatusCalls == completeOnStatusPoll) {
      completeOldest();
    }
    if (status == nullptr) {
      return -1;
    }
    *status = Ps4FlipStatus{};
    status->num = statusNum;
    status->flipArg = statusFlipArg;
    status->numGpuFlipPending = numGpuFlipPending;
    status->numFlipPending = static_cast<int32_t>(inFlight.size());
    status->currentBuffer = statusCurrentBuffer;
    return 0;
  }

  int32_t isFlipPending(int32_t /*handle*/) override {
    return static_cast<int32_t>(inFlight.size());
  }

  int32_t submitDone() override {
    ++submitDoneCalls;
    events.push_back("submitDone");
    return submitDoneRc;
  }
};

}  // namespace dg::video::test
