// Host tests for the device-agnostic PS4 VideoOut triple-buffer presenter:
// layout/geometry, pixel packing, flip queue, status tracking, fail-closed
// paths, timeouts, hold-last-frame and teardown.
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>
#include <string>
#include <vector>

#include "ps4_video_test_support.h"
#include "ps4_videoout.h"

namespace {
using namespace dg::video;
using namespace dg::video::test;

struct SurfaceFixture {
  FakeClock clock;
  FakeVideoOutDevice dev;
  Ps4VideoOutConfig config;
  Ps4VideoOutSurface surface;
  std::vector<std::vector<uint32_t>> mem;
  std::vector<void*> ptrs;
  std::string error;

  explicit SurfaceFixture(uint32_t width = 4, uint32_t height = 2)
      : mem(3, std::vector<uint32_t>(
                    static_cast<size_t>(width) * height, 0u)) {
    config.width = width;
    config.height = height;
    for (auto& buffer : mem) {
      ptrs.push_back(buffer.data());
    }
  }

  bool open() {
    return surface.open(config, &dev, &clock, ptrs.data(), &error);
  }
};

}  // namespace

void testPs4VideoOutLayoutPacking() {
  Ps4VideoOutBufferLayout layout;
  std::string error;
  CHECK(computePs4VideoOutBufferLayout(1280, 720, 3, 0, &layout, &error));
  CHECK(layout.width == 1280u);
  CHECK(layout.height == 720u);
  CHECK(layout.bufferCount == 3u);
  CHECK(layout.pixelPitch == 1280u);
  CHECK(layout.pitchBytes == 5120u);
  CHECK(layout.frameBytes == 3686400u);
  CHECK(layout.totalBytes == 11059200u);

  CHECK(computePs4VideoOutBufferLayout(1920, 1080, 3, 1920, &layout, &error));
  CHECK(layout.frameBytes == 1920u * 1080u * 4u);
  CHECK(layout.totalBytes == 1920u * 1080u * 4u * 3u);
  CHECK(computePs4VideoOutBufferLayout(4, 2, 3, 8, &layout, &error));
  CHECK(layout.pixelPitch == 8u);
  CHECK(layout.pitchBytes == 32u);
  CHECK(layout.frameBytes == 64u);
  CHECK(layout.totalBytes == 192u);

  CHECK(!computePs4VideoOutBufferLayout(0, 2, 3, 0, &layout, &error));
  CHECK(!error.empty());
  CHECK(!computePs4VideoOutBufferLayout(4, 0, 3, 0, &layout, &error));
  CHECK(!computePs4VideoOutBufferLayout(4, 2, 1, 0, &layout, &error));
  CHECK(!computePs4VideoOutBufferLayout(4, 2, 9, 0, &layout, &error));
  CHECK(!computePs4VideoOutBufferLayout(4, 2, 3, 3, &layout, &error));
  CHECK(error.find("pixelPitch") != std::string::npos);
  CHECK(!computePs4VideoOutBufferLayout(
      std::numeric_limits<uint32_t>::max(),
      std::numeric_limits<uint32_t>::max(), 8, 0, &layout, &error));
  CHECK(error.find("overflow") != std::string::npos);
  CHECK(!computePs4VideoOutBufferLayout(4, 2, 3, 0x40000000u, &layout,
                                        &error));
  CHECK(error.find("overflow") != std::string::npos);
  CHECK(!computePs4VideoOutBufferLayout(4, 2, 3, 0, nullptr, &error));
  CHECK(!error.empty());

  CHECK(packRgba8ToPs4VideoOutWord(0, 0, 0) == 0x80000000u);
  CHECK(packRgba8ToPs4VideoOutWord(255, 0, 0) == 0x80FF0000u);
  CHECK(packRgba8ToPs4VideoOutWord(0, 255, 0) == 0x8000FF00u);
  CHECK(packRgba8ToPs4VideoOutWord(0, 0, 255) == 0x800000FFu);
  CHECK(packRgba8ToPs4VideoOutWord(0x12, 0x34, 0x56) == 0x80123456u);
  CHECK(packRgba8ToPs4VideoOutWord(255, 255, 255) == 0x80FFFFFFu);

  // 2x2 RGBA input with a 12-byte stride into a 4-word-pitch destination.
  const uint8_t src[2 * 12] = {
      1, 2, 3, 99, 4, 5, 6, 98, 0xEE, 0xEE, 0xEE, 0xEE,
      7, 8, 9, 97, 10, 11, 12, 96, 0xDD, 0xDD, 0xDD, 0xDD};
  uint32_t dst[2 * 4] = {0xDEADBEEFu, 0xDEADBEEFu, 0xDEADBEEFu,
                         0xDEADBEEFu, 0xDEADBEEFu, 0xDEADBEEFu,
                         0xDEADBEEFu, 0xDEADBEEFu};
  convertRgba8ToPs4VideoOutWords(src, 2, 2, 12, dst, 4);
  CHECK(dst[0] == packRgba8ToPs4VideoOutWord(1, 2, 3));
  CHECK(dst[1] == packRgba8ToPs4VideoOutWord(4, 5, 6));
  CHECK(dst[2] == 0xDEADBEEFu);  // row padding untouched
  CHECK(dst[3] == 0xDEADBEEFu);
  CHECK(dst[4] == packRgba8ToPs4VideoOutWord(7, 8, 9));
  CHECK(dst[5] == packRgba8ToPs4VideoOutWord(10, 11, 12));
  CHECK(dst[6] == 0xDEADBEEFu);
  CHECK(dst[7] == 0xDEADBEEFu);

  const std::vector<uint8_t> rgba = makeRgba(4, 2, 9);
  std::vector<uint32_t> words(4 * 2, 0u);
  convertRgba8ToPs4VideoOutWords(rgba.data(), 4, 2, 4 * 4, words.data(), 4);
  CHECK(bufferMatchesRgba(words.data(), rgba.data(), 4, 2, 4));
  // Null/zero guards are no-ops.
  convertRgba8ToPs4VideoOutWords(nullptr, 4, 2, 16, words.data(), 4);
  convertRgba8ToPs4VideoOutWords(rgba.data(), 0, 2, 16, words.data(), 4);
  convertRgba8ToPs4VideoOutWords(rgba.data(), 4, 2, 16, nullptr, 4);
}

void testPs4VideoOutBasicAndHold() {
  SurfaceFixture fx;
  CHECK_MSG(fx.open(), fx.error);
  CHECK(fx.surface.isOpen());
  CHECK(fx.surface.handle() == fx.dev.nextHandle);
  CHECK(!fx.surface.failed());
  CHECK(fx.dev.openCalls == 1);
  CHECK(fx.dev.setAttributeCalls == 1);
  CHECK(fx.dev.registerCalls == 1);
  CHECK(fx.dev.setFlipRateCalls == 1);
  CHECK(fx.dev.lastFlipRate == kPs4VideoOutFlip60Hz);
  CHECK(fx.dev.registeredBuffers.size() == 3u);
  CHECK(fx.dev.registeredBuffers[0] == fx.ptrs[0]);
  CHECK(fx.dev.registeredBuffers[1] == fx.ptrs[1]);
  CHECK(fx.dev.registeredBuffers[2] == fx.ptrs[2]);
  const Ps4VideoOutBufferAttribute& attr = fx.dev.lastSetAttribute;
  CHECK(attr.format == static_cast<int32_t>(kPs4VideoOutPixelFormatLinear32));
  CHECK(attr.tmode == static_cast<int32_t>(kPs4VideoOutTilingLinear));
  CHECK(attr.aspect == static_cast<int32_t>(kPs4VideoOutAspect16x9));
  CHECK(attr.width == 4u && attr.height == 2u && attr.pixelPitch == 4u);
  CHECK(fx.dev.lastRegisterAttribute.width == 4u);
  CHECK(fx.dev.lastRegisterAttribute.pixelPitch == 4u);
  CHECK(fx.surface.layout().frameBytes == 32u);
  CHECK(fx.surface.stats().openCount == 1u);
  CHECK(fx.surface.bufferData(0) == fx.ptrs[0]);
  CHECK(fx.surface.bufferData(3) == nullptr);

  // Opening an already-open surface is rejected without touching resources.
  std::string secondError;
  CHECK(!fx.surface.open(fx.config, &fx.dev, &fx.clock, fx.ptrs.data(),
                         &secondError));
  CHECK(secondError.find("already open") != std::string::npos);
  CHECK(fx.dev.openCalls == 1);
  CHECK(fx.surface.isOpen());

  const std::vector<uint8_t> f0 = makeRgba(4, 2, 0);
  const std::vector<uint8_t> f1 = makeRgba(4, 2, 1);
  const std::vector<uint8_t> f2 = makeRgba(4, 2, 2);
  const std::vector<uint8_t> f3 = makeRgba(4, 2, 3);

  CHECK_MSG(fx.surface.presentRgba(makeView(f0, 4, 2, 0), &fx.error), fx.error);
  CHECK(fx.surface.hasPresented());
  CHECK(fx.surface.lastPresentedSlot() == 0u);
  CHECK(fx.surface.pendingFlipCount() == 1u);
  CHECK(fx.surface.completedFlips() == 0u);
  CHECK(fx.dev.submitFlipCalls == 1);
  CHECK(fx.dev.submitDoneCalls == 1);
  CHECK(fx.dev.lastSubmitSlot == 0);
  CHECK(fx.dev.lastSubmitArg == 1);
  CHECK(fx.dev.lastFlipType == static_cast<int32_t>(kPs4VideoOutFlipVsync));
  CHECK(fx.dev.submittedArgs == std::vector<int64_t>({1}));
  CHECK(bufferMatchesRgba(fx.mem[0].data(), f0.data(), 4, 2, 4));
  CHECK(fx.mem[1][0] == 0u);
  CHECK(fx.surface.stats().framesPresented == 1u);
  CHECK(fx.surface.stats().flipsSubmitted == 1u);
  CHECK(fx.surface.stats().bytesCopied == 32u);
  CHECK(fx.surface.stats().pixelsConverted == 8u);

  // Queue a second flip while the first is still pending (queue depth <= 2).
  CHECK_MSG(fx.surface.presentRgba(makeView(f1, 4, 2, 1), &fx.error), fx.error);
  CHECK(fx.surface.pendingFlipCount() == 2u);
  CHECK(fx.surface.lastPresentedSlot() == 1u);
  CHECK(fx.dev.submitFlipCalls == 2);
  CHECK(fx.dev.submitDoneCalls == 2);
  CHECK(bufferMatchesRgba(fx.mem[1].data(), f1.data(), 4, 2, 4));
  std::vector<std::string> expectedEvents = {
      "submitFlip:1", "submitDone", "submitFlip:2", "submitDone"};
  CHECK(fx.dev.events == expectedEvents);

  // First flip completes (flipArg=1, currentBuffer=0); the third frame goes to
  // slot 2 and retires flip 1.
  fx.dev.completeOldest();
  CHECK_MSG(fx.surface.presentRgba(makeView(f2, 4, 2, 2), &fx.error), fx.error);
  CHECK(fx.surface.completedFlips() == 1u);
  CHECK(fx.surface.currentBuffer() == 0);
  CHECK(fx.surface.lastFlipArg() == 1);
  CHECK(fx.surface.pendingFlipCount() == 2u);
  CHECK(fx.surface.lastPresentedSlot() == 2u);
  CHECK(fx.dev.submitFlipCalls == 3);
  CHECK(fx.dev.lastSubmitArg == 3);
  CHECK(bufferMatchesRgba(fx.mem[2].data(), f2.data(), 4, 2, 4));
  CHECK(bufferMatchesRgba(fx.mem[1].data(), f1.data(), 4, 2, 4));

  // Complete flips 2 and 3; frame 3 wraps to slot 0.
  fx.dev.completeAll();
  CHECK_MSG(fx.surface.presentRgba(makeView(f3, 4, 2, 3), &fx.error), fx.error);
  CHECK(fx.surface.completedFlips() == 3u);
  CHECK(fx.surface.lastPresentedSlot() == 0u);
  CHECK(fx.surface.pendingFlipCount() == 1u);
  CHECK(fx.dev.lastSubmitArg == 4);
  CHECK(bufferMatchesRgba(fx.mem[0].data(), f3.data(), 4, 2, 4));
  CHECK(fx.surface.stats().framesPresented == 4u);
  CHECK(fx.surface.stats().flipsCompleted == 3u);

  // Hold-last-frame re-flips the same buffer without rewriting it. The hold
  // polls the status first, retiring the completed flip 4, then submits 5.
  fx.dev.completeAll();
  CHECK_MSG(fx.surface.holdLastFrame(&fx.error), fx.error);
  CHECK(fx.surface.completedFlips() == 4u);
  CHECK(fx.surface.stats().flipsCompleted == 4u);
  CHECK(fx.surface.stats().heldFrames == 1u);
  CHECK(fx.surface.lastPresentedSlot() == 0u);
  CHECK(fx.surface.pendingFlipCount() == 1u);
  CHECK(fx.dev.lastSubmitSlot == 0);
  CHECK(fx.dev.lastSubmitArg == 5);
  CHECK(bufferMatchesRgba(fx.mem[0].data(), f3.data(), 4, 2, 4));
  fx.dev.completeOldest();
  CHECK_MSG(fx.surface.holdLastFrame(&fx.error), fx.error);
  CHECK(fx.surface.completedFlips() == 5u);
  CHECK(fx.surface.stats().heldFrames == 2u);
  CHECK(fx.dev.lastSubmitArg == 6);
  fx.dev.completeOldest();
  CHECK(fx.surface.completedFlips() == 5u);  // polled on the next operation
  CHECK(fx.dev.submitFlipCalls == fx.dev.submitDoneCalls);
  CHECK(fx.dev.submitFlipCalls == 6);
  CHECK(fx.surface.stats().bytesCopied == 4u * 32u);
  CHECK(fx.surface.stats().pixelsConverted == 4u * 8u);
  CHECK(fx.surface.stats().waitSleeps == 0u);

  // Idempotent teardown.
  fx.surface.close();
  CHECK(!fx.surface.isOpen());
  CHECK(fx.surface.handle() == -1);
  CHECK(fx.dev.unregisterCalls == 1);
  CHECK(fx.dev.closeCalls == 1);
  CHECK(fx.dev.lastClosedHandle == fx.dev.nextHandle);
  CHECK(fx.surface.pendingFlipCount() == 0u);
  CHECK(fx.surface.stats().closeCount == 1u);
  fx.surface.close();
  CHECK(fx.dev.unregisterCalls == 1);
  CHECK(fx.dev.closeCalls == 1);
  CHECK(fx.surface.stats().closeCount == 1u);
  CHECK(!fx.surface.presentRgba(makeView(f0, 4, 2), &fx.error));
  CHECK(fx.error.find("not open") != std::string::npos);
  CHECK(!fx.surface.holdLastFrame(&fx.error));
}

void testPs4VideoOutValidation() {
  SurfaceFixture fx;
  CHECK(!fx.surface.holdLastFrame(&fx.error));
  CHECK(fx.error.find("not open") != std::string::npos);
  CHECK_MSG(fx.open(), fx.error);
  fx.error.clear();

  // holdLastFrame before any presentation is rejected but leaves surface open.
  CHECK(!fx.surface.holdLastFrame(&fx.error));
  CHECK(fx.error.find("requires a previously presented frame") !=
        std::string::npos);
  CHECK(fx.surface.isOpen());
  CHECK(!fx.surface.failed());
  CHECK(fx.dev.submitFlipCalls == 0);

  const std::vector<uint8_t> frame = makeRgba(4, 2, 0);
  VideoFrameView view = makeView(frame, 4, 2);
  VideoFrameView bad = view;
  bad.data = nullptr;
  CHECK(!fx.surface.presentRgba(bad, &fx.error));
  CHECK(fx.error.find("data is null") != std::string::npos);

  const std::vector<uint8_t> wrongDims = makeRgba(3, 2, 0);
  CHECK(!fx.surface.presentRgba(makeView(wrongDims, 3, 2), &fx.error));
  CHECK(fx.error.find("do not match") != std::string::npos);

  bad = view;
  bad.width = 4;
  bad.height = 3;
  bad.stride = 16;
  bad.sizeBytes = 48;
  CHECK(!fx.surface.presentRgba(bad, &fx.error));
  CHECK(fx.error.find("do not match") != std::string::npos);

  bad = view;
  bad.format = static_cast<PixelFormat>(9);
  CHECK(!fx.surface.presentRgba(bad, &fx.error));
  CHECK(fx.error.find("RGBA8") != std::string::npos);

  bad = view;
  bad.stride = 15;
  CHECK(!fx.surface.presentRgba(bad, &fx.error));
  CHECK(fx.error.find("stride") != std::string::npos);

  bad = view;
  bad.sizeBytes = 10;
  CHECK(!fx.surface.presentRgba(bad, &fx.error));
  CHECK(fx.error.find("size") != std::string::npos);

  // In 8-byte frames (stride 16, height 2) a larger view.stride is allowed.
  std::vector<uint8_t> padded(48, 0);
  for (uint32_t y = 0; y < 2; ++y) {
    std::memcpy(padded.data() + y * 24, frame.data() + y * 16, 16);
  }
  // Padded stride (24 bytes for a 16-byte row) is accepted and only the first
  // width*4 bytes of each row are converted.
  CHECK(fx.surface.isOpen());
  CHECK(!fx.surface.failed());
  CHECK(fx.dev.submitFlipCalls == 0);  // no submit happened for any bad view
  bad = view;
  bad.data = padded.data();
  bad.stride = 24;
  bad.sizeBytes = padded.size();
  fx.error.clear();
  CHECK_MSG(fx.surface.presentRgba(bad, &fx.error), fx.error);
  CHECK(fx.dev.submitFlipCalls == 1);
  CHECK(bufferMatchesRgba(fx.mem[0].data(), frame.data(), 4, 2, 4));
  CHECK(fx.surface.stats().failClosedEvents == 0u);
  fx.surface.close();
}

void testPs4VideoOutOpenValidationAndCleanup() {
  FakeClock clock;
  FakeVideoOutDevice dev;
  std::array<std::vector<uint32_t>, 3> mem = {
      std::vector<uint32_t>(8, 0u), std::vector<uint32_t>(8, 0u),
      std::vector<uint32_t>(8, 0u)};
  std::array<void*, 3> ptrs = {mem[0].data(), mem[1].data(), mem[2].data()};
  std::string error;
  Ps4VideoOutConfig config;
  config.width = 4;
  config.height = 2;

  auto rejects = [&](const Ps4VideoOutConfig& cfg, Ps4VideoOutDevice* d,
                     Ps4VideoClock* c, void* const* buffers) {
    Ps4VideoOutSurface surface;
    error.clear();
    const bool ok = surface.open(cfg, d, c, buffers, &error);
    const bool result = !ok && !error.empty() && !surface.isOpen() &&
                        surface.handle() == -1 &&
                        surface.stats().openCount == 0u && !surface.failed();
    surface.close();
    return result;
  };

  CHECK(rejects(config, nullptr, &clock, ptrs.data()));
  CHECK(rejects(config, &dev, nullptr, ptrs.data()));
  CHECK(rejects(config, &dev, &clock, nullptr));
  {
    // open with null device increments openFailures.
    Ps4VideoOutSurface surface;
    CHECK(!surface.open(config, nullptr, &clock, ptrs.data(), &error));
    CHECK(surface.stats().openFailures == 1u);
  }

  Ps4VideoOutConfig bad = config;
  bad.width = 0;
  CHECK(rejects(bad, &dev, &clock, ptrs.data()));
  bad = config;
  bad.height = 0;
  CHECK(rejects(bad, &dev, &clock, ptrs.data()));
  bad = config;
  bad.bufferCount = 2;
  CHECK(rejects(bad, &dev, &clock, ptrs.data()));
  bad = config;
  bad.bufferCount = 9;
  CHECK(rejects(bad, &dev, &clock, ptrs.data()));
  bad = config;
  bad.pixelPitch = 3;
  CHECK(rejects(bad, &dev, &clock, ptrs.data()));
  bad = config;
  bad.maxPendingFlips = 0;
  CHECK(rejects(bad, &dev, &clock, ptrs.data()));
  bad = config;
  bad.maxPendingFlips = 3;
  CHECK(rejects(bad, &dev, &clock, ptrs.data()));
  bad = config;
  bad.flipType = 0;
  CHECK(rejects(bad, &dev, &clock, ptrs.data()));
  bad = config;
  bad.flipType = 99;
  CHECK(rejects(bad, &dev, &clock, ptrs.data()));
  bad = config;
  bad.flipRate = -2;
  CHECK(rejects(bad, &dev, &clock, ptrs.data()));
  bad = config;
  bad.flipRate = 3;
  CHECK(rejects(bad, &dev, &clock, ptrs.data()));
  bad = config;
  bad.flipStallTimeoutSeconds = 0.0;
  CHECK(rejects(bad, &dev, &clock, ptrs.data()));
  bad = config;
  bad.flipStallTimeoutSeconds =
      std::numeric_limits<double>::quiet_NaN();
  CHECK(rejects(bad, &dev, &clock, ptrs.data()));
  bad = config;
  bad.bufferWaitTimeoutSeconds = 0.0;
  CHECK(rejects(bad, &dev, &clock, ptrs.data()));
  bad = config;
  bad.pollIntervalMicros = 0;
  CHECK(rejects(bad, &dev, &clock, ptrs.data()));
  std::array<void*, 3> nullPtrs = {mem[0].data(), nullptr, mem[2].data()};
  CHECK(rejects(config, &dev, &clock, nullPtrs.data()));
  CHECK(dev.openCalls == 0);  // all rejected before touching the device

  // Device failures during open clean up in the right order.
  {
    FakeVideoOutDevice d;
    d.openRc = -5;
    Ps4VideoOutSurface surface;
    CHECK(!surface.open(config, &d, &clock, ptrs.data(), &error));
    CHECK(error.find("sceVideoOutOpen failed rc=-5") != std::string::npos);
    CHECK(d.openCalls == 1);
    CHECK(d.closeCalls == 0);
    CHECK(d.unregisterCalls == 0);
    CHECK(surface.stats().openFailures == 1u);
  }
  {
    FakeVideoOutDevice d;
    d.failSetAttribute = true;
    Ps4VideoOutSurface surface;
    CHECK(!surface.open(config, &d, &clock, ptrs.data(), &error));
    CHECK(error.find("sceVideoOutSetBufferAttribute failed rc=-9") !=
          std::string::npos);
    CHECK(d.openCalls == 1 && d.setAttributeCalls == 1);
    CHECK(d.registerCalls == 0 && d.setFlipRateCalls == 0);
    CHECK(d.unregisterCalls == 0 && d.closeCalls == 1);
    CHECK(surface.handle() == -1 && !surface.isOpen());
  }
  {
    FakeVideoOutDevice d;
    d.failRegister = true;
    Ps4VideoOutSurface surface;
    CHECK(!surface.open(config, &d, &clock, ptrs.data(), &error));
    CHECK(error.find("sceVideoOutRegisterBuffers failed rc=-11") !=
          std::string::npos);
    CHECK(d.openCalls == 1 && d.setAttributeCalls == 1);
    CHECK(d.registerCalls == 1 && d.setFlipRateCalls == 0);
    CHECK(d.unregisterCalls == 0 && d.closeCalls == 1);
    CHECK(surface.handle() == -1 && !surface.isOpen());
  }
  {
    FakeVideoOutDevice d;
    d.failSetFlipRate = true;
    Ps4VideoOutSurface surface;
    CHECK(!surface.open(config, &d, &clock, ptrs.data(), &error));
    CHECK(error.find("sceVideoOutSetFlipRate failed rc=-17") !=
          std::string::npos);
    CHECK(d.openCalls == 1 && d.registerCalls == 1);
    CHECK(d.unregisterCalls == 1 && d.closeCalls == 1);
    CHECK(surface.handle() == -1 && !surface.isOpen());
  }
}

void testPs4VideoOutFailClosed() {
  // Negative submitFlip -> fail closed, release handle/buffers.
  {
    SurfaceFixture fx;
    CHECK_MSG(fx.open(), fx.error);
    fx.dev.failSubmitFlip = true;
    const std::vector<uint8_t> frame = makeRgba(4, 2, 0);
    CHECK(!fx.surface.presentRgba(makeView(frame, 4, 2), &fx.error));
    CHECK(fx.error.find("sceVideoOutSubmitFlip failed rc=-13") !=
          std::string::npos);
    CHECK(fx.surface.failed());
    CHECK(!fx.surface.isOpen());
    CHECK(fx.surface.handle() == -1);
    CHECK(fx.surface.stats().submitFailures == 1u);
    CHECK(fx.surface.stats().failClosedEvents == 1u);
    CHECK(fx.dev.submitFlipCalls == 1);
    CHECK(fx.dev.submitDoneCalls == 0);
    CHECK(fx.dev.unregisterCalls == 1);
    CHECK(fx.dev.closeCalls == 1);
    CHECK(fx.surface.pendingFlipCount() == 0u);
    fx.surface.close();
    CHECK(fx.dev.unregisterCalls == 1);
    CHECK(fx.dev.closeCalls == 1);
    CHECK(fx.surface.stats().closeCount == 1u);
    CHECK(!fx.surface.presentRgba(makeView(frame, 4, 2), &fx.error));
    CHECK(fx.error.find("failed closed") != std::string::npos);
    CHECK(fx.surface.stats().failClosedEvents == 1u);
    // A new open resets the failed state.
    fx.dev.failSubmitFlip = false;
    fx.error.clear();
    CHECK_MSG(fx.open(), fx.error);
    CHECK(fx.surface.isOpen());
    CHECK(!fx.surface.failed());
    CHECK(fx.surface.stats().openCount == 2u);
    CHECK_MSG(fx.surface.presentRgba(makeView(frame, 4, 2), &fx.error),
              fx.error);
  }

  // Negative sceGnmSubmitDone -> fail closed after the flip was submitted.
  {
    SurfaceFixture fx;
    CHECK_MSG(fx.open(), fx.error);
    fx.dev.submitDoneRc = -7;
    const std::vector<uint8_t> frame = makeRgba(4, 2, 0);
    CHECK(!fx.surface.presentRgba(makeView(frame, 4, 2), &fx.error));
    CHECK(fx.error.find("sceGnmSubmitDone failed rc=-7") !=
          std::string::npos);
    CHECK(fx.surface.failed());
    CHECK(!fx.surface.isOpen());
    CHECK(fx.surface.stats().submitDoneFailures == 1u);
    CHECK(fx.surface.stats().failClosedEvents == 1u);
    CHECK(fx.dev.submitFlipCalls == 1);
    CHECK(fx.dev.submitDoneCalls == 1);
    CHECK(fx.dev.unregisterCalls == 1);
    CHECK(fx.dev.closeCalls == 1);
    CHECK(fx.surface.pendingFlipCount() == 0u);
  }

  // Negative getFlipStatus -> fail closed with diagnostic.
  {
    SurfaceFixture fx;
    CHECK_MSG(fx.open(), fx.error);
    fx.dev.getStatusRc = -13;
    const std::vector<uint8_t> frame = makeRgba(4, 2, 0);
    CHECK(!fx.surface.presentRgba(makeView(frame, 4, 2), &fx.error));
    CHECK(fx.error.find("sceVideoOutGetFlipStatus failed rc=-13") !=
          std::string::npos);
    CHECK(fx.surface.failed());
    CHECK(!fx.surface.isOpen());
    CHECK(fx.surface.stats().statusFailures == 1u);
    CHECK(fx.surface.stats().failClosedEvents == 1u);
    CHECK(fx.dev.submitFlipCalls == 0);
    CHECK(fx.dev.unregisterCalls == 1);
    CHECK(fx.dev.closeCalls == 1);
  }

  // Flip stall: queue full with no progress beyond 3 seconds -> fail closed.
  {
    SurfaceFixture fx;
    CHECK_MSG(fx.open(), fx.error);
    const std::vector<uint8_t> frame = makeRgba(4, 2, 0);
    CHECK_MSG(fx.surface.presentRgba(makeView(frame, 4, 2, 0), &fx.error),
              fx.error);
    CHECK_MSG(fx.surface.presentRgba(makeView(frame, 4, 2, 1), &fx.error),
              fx.error);
    CHECK(fx.surface.pendingFlipCount() == 2u);
    CHECK(fx.dev.submitFlipCalls == 2);
    CHECK(!fx.surface.presentRgba(makeView(frame, 4, 2, 2), &fx.error));
    CHECK(fx.error.find("flip stall") != std::string::npos);
    CHECK(fx.surface.failed());
    CHECK(!fx.surface.isOpen());
    CHECK(fx.surface.stats().flipStalls == 1u);
    CHECK(fx.surface.stats().failClosedEvents == 1u);
    CHECK(fx.surface.stats().waitSleeps == 3000u);
    CHECK(fx.clock.now == 3000000u);
    CHECK(fx.dev.submitFlipCalls == 2);  // third flip never queued
    CHECK(fx.dev.submitDoneCalls == 2);
    CHECK(fx.dev.unregisterCalls == 1);
    CHECK(fx.dev.closeCalls == 1);
  }

  // Buffer wait timeout: selected slot remains the current scanout buffer.
  {
    SurfaceFixture fx;
    CHECK_MSG(fx.open(), fx.error);
    fx.dev.statusCurrentBuffer = 0;
    const std::vector<uint8_t> frame = makeRgba(4, 2, 0);
    CHECK(!fx.surface.presentRgba(makeView(frame, 4, 2), &fx.error));
    CHECK(fx.error.find("remained busy") != std::string::npos);
    CHECK(fx.surface.failed());
    CHECK(!fx.surface.isOpen());
    CHECK(fx.surface.stats().bufferWaitTimeouts == 1u);
    CHECK(fx.surface.stats().failClosedEvents == 1u);
    CHECK(fx.surface.stats().waitSleeps == 1000u);
    CHECK(fx.clock.now == 1000000u);
    CHECK(fx.dev.submitFlipCalls == 0);
    CHECK(fx.dev.unregisterCalls == 1);
    CHECK(fx.dev.closeCalls == 1);
  }
}

void testPs4VideoOutQueueBoundAndPolling() {
  SurfaceFixture fx;
  fx.config.pollIntervalMicros = 500;
  CHECK_MSG(fx.open(), fx.error);
  const std::vector<uint8_t> frame = makeRgba(4, 2, 0);

  CHECK_MSG(fx.surface.presentRgba(makeView(frame, 4, 2, 0), &fx.error),
            fx.error);
  CHECK_MSG(fx.surface.presentRgba(makeView(frame, 4, 2, 1), &fx.error),
            fx.error);
  CHECK(fx.dev.getFlipStatusCalls == 2);
  CHECK(fx.surface.pendingFlipCount() == 2u);
  CHECK(fx.surface.stats().waitSleeps == 0u);

  // Polls 3 and 4 see no completion (queue full -> sleeps). Poll 5 completes
  // flip 1, freeing queue room and allowing the third flip on slot 2.
  fx.dev.completeOnStatusPoll = 5;
  CHECK_MSG(fx.surface.presentRgba(makeView(frame, 4, 2, 2), &fx.error),
            fx.error);
  CHECK(fx.dev.getFlipStatusCalls == 5);
  CHECK(fx.surface.stats().waitSleeps == 2u);
  CHECK(fx.clock.now == 1000u);  // 2 sleeps x 500 us
  CHECK(fx.clock.sleepCalls == 2u);
  CHECK(fx.clock.maxSleepMicros == 500u);
  CHECK(fx.surface.completedFlips() == 1u);
  CHECK(fx.surface.stats().flipsCompleted == 1u);
  CHECK(fx.surface.lastFlipArg() == 1);
  CHECK(fx.surface.currentBuffer() == 0);
  CHECK(fx.surface.pendingFlipCount() == 2u);
  CHECK(fx.surface.lastPresentedSlot() == 2u);
  CHECK(fx.dev.submitFlipCalls == 3);
  CHECK(fx.dev.submitDoneCalls == 3);
  CHECK(fx.dev.submittedArgs == std::vector<int64_t>({1, 2, 3}));
  std::vector<std::string> expected = {
      "submitFlip:1", "submitDone", "submitFlip:2", "submitDone",
      "submitFlip:3", "submitDone"};
  CHECK(fx.dev.events == expected);
  CHECK(fx.surface.stats().failClosedEvents == 0u);
  CHECK(fx.surface.isOpen());
}
