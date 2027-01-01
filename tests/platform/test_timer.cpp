#include <chrono>
#include <cmath>
#include <cstdint>
#include <limits>

#include "platform/platform.h"
#include "test_harness.h"

using namespace dg::platform;

namespace {

void testMonotonicAndSleep() {
  const std::uint64_t first = monotonicNanos();
  const std::uint64_t second = monotonicNanos();
  DG_EXPECT(second >= first);

  sleepFor(std::chrono::milliseconds(25));
  const std::uint64_t third = monotonicNanos();
  DG_EXPECT(third >= second);
  const std::uint64_t elapsed = third - second;
  DG_EXPECT(elapsed >= 15000000ULL);   // Allow scheduler slack below 25 ms.
  DG_EXPECT(elapsed < 2000000000ULL);  // And fail on absurd oversleep.

  // Zero / negative durations are no-ops and must not hang.
  sleepFor(std::chrono::nanoseconds(0));
  sleepFor(std::chrono::nanoseconds(-5));
  sleepForMs(0);
}

void testStopwatch() {
  Stopwatch watch;
  DG_EXPECT(watch.isRunning());
  DG_EXPECT(watch.elapsedNanos() < 1000000000ULL);

  sleepForMs(20);
  const std::uint64_t runningElapsed = watch.elapsedNanos();
  DG_EXPECT(runningElapsed >= 12000000ULL);
  const double seconds = watch.elapsedSeconds();
  const double millis = watch.elapsedMilliseconds();
  // The two accessors sample the clock separately, so allow a small delta.
  DG_EXPECT_NEAR(seconds * 1000.0, millis, 2.0);

  // Stopping freezes elapsed time.
  watch.stop();
  DG_EXPECT(!watch.isRunning());
  const std::uint64_t stoppedAt = watch.elapsedNanos();
  sleepForMs(20);
  DG_EXPECT_EQ(watch.elapsedNanos(), stoppedAt);
  watch.stop();  // idempotent
  DG_EXPECT_EQ(watch.elapsedNanos(), stoppedAt);

  // Resuming continues accumulating.
  watch.start();
  DG_EXPECT(watch.isRunning());
  sleepForMs(15);
  const std::uint64_t resumed = watch.elapsedNanos();
  DG_EXPECT(resumed >= stoppedAt + 8000000ULL);

  // Reset zeroes and restarts.
  watch.reset();
  DG_EXPECT(watch.isRunning());
  DG_EXPECT(watch.elapsedNanos() < resumed);
  watch.start();  // already running: no-op
  DG_EXPECT(watch.isRunning());

  // restart() is equivalent to reset().
  sleepForMs(5);
  DG_EXPECT(watch.elapsedNanos() >= 1000000ULL);
  watch.restart();
  DG_EXPECT(watch.elapsedNanos() < 100000000ULL);
}

void testFrameTimer() {
  FrameTimer timer(60.0, 0.25);
  DG_EXPECT_NEAR(timer.targetFps(), 60.0, 1e-9);
  DG_EXPECT_NEAR(timer.maxDeltaSeconds(), 0.25, 1e-9);
  DG_EXPECT_EQ(timer.frameCount(), static_cast<std::uint64_t>(0));
  DG_EXPECT(timer.targetFrameNanos() >= 16000000ULL);
  DG_EXPECT(timer.targetFrameNanos() <= 17000000ULL);

  const double firstDelta = timer.tick();
  DG_EXPECT(firstDelta >= 0.0);
  DG_EXPECT_EQ(timer.frameCount(), static_cast<std::uint64_t>(1));

  sleepForMs(30);
  const double delta = timer.tick();
  DG_EXPECT(delta >= 0.02);
  DG_EXPECT(delta <= 0.25);
  DG_EXPECT_EQ(timer.frameCount(), static_cast<std::uint64_t>(2));
  DG_EXPECT_EQ(timer.deltaSeconds(), delta);
  DG_EXPECT(timer.elapsedSeconds() >= delta);

  // Long stalls are clamped to maxDeltaSeconds.
  FrameTimer clamped(60.0, 0.05);
  sleepForMs(90);
  const double clampedDelta = clamped.tick();
  DG_EXPECT(clampedDelta > 0.0);
  DG_EXPECT(clampedDelta <= 0.05 + 1e-9);
  DG_EXPECT_EQ(clamped.maxDeltaSeconds(), 0.05);

  // Invalid values fall back to safe defaults.
  clamped.setMaxDeltaSeconds(0.0);
  DG_EXPECT_NEAR(clamped.maxDeltaSeconds(), 0.25, 1e-9);
  clamped.setMaxDeltaSeconds(-1.0);
  DG_EXPECT_NEAR(clamped.maxDeltaSeconds(), 0.25, 1e-9);
  clamped.setTargetFps(0.0);
  DG_EXPECT_NEAR(clamped.targetFps(), 60.0, 1e-9);
  clamped.setTargetFps(std::numeric_limits<double>::quiet_NaN());
  DG_EXPECT_NEAR(clamped.targetFps(), 60.0, 1e-9);
  clamped.setTargetFps(240.0);
  DG_EXPECT(clamped.targetFrameNanos() >= 4100000ULL);
  DG_EXPECT(clamped.targetFrameNanos() <= 4250000ULL);

  clamped.reset();
  DG_EXPECT_EQ(clamped.frameCount(), static_cast<std::uint64_t>(0));
  DG_EXPECT_NEAR(clamped.deltaSeconds(), 0.0, 1e-12);
  DG_EXPECT_NEAR(clamped.elapsedSeconds(), 0.0, 1e-12);
}

}  // namespace

int main() {
  std::string error;
  DG_EXPECT(initialize(&error));
  DG_EXPECT(error.empty());
  testMonotonicAndSleep();
  testStopwatch();
  testFrameTimer();
  shutdown();
  return dg::test::finish("dg_test_timer");
}
