// Monotonic timing and frame pacing primitives.
#pragma once

#include <chrono>
#include <cstdint>

#include "platform/platform_config.h"

namespace dg::platform {

// Nanoseconds from a monotonic clock with an arbitrary, process-stable epoch.
// Never decreases (except for theoretical 64-bit wrap after ~584 years).
std::uint64_t monotonicNanos() noexcept;

// Suspends the calling thread for at least the requested duration (the OS may
// oversleep; never undersleeps by more than clock granularity).
void sleepFor(std::chrono::nanoseconds duration);
void sleepForMs(std::uint64_t milliseconds);

// Manual stopwatch built on monotonicNanos().  Starts running on construction.
class Stopwatch {
 public:
  Stopwatch() noexcept;

  // Zeroes accumulated time and leaves the stopwatch running.
  void reset() noexcept;
  // Equivalent to reset().
  void restart() noexcept;
  // Resumes timing if stopped; no effect if already running.
  void start() noexcept;
  // Pauses timing and accumulates the current interval.
  void stop() noexcept;

  bool isRunning() const noexcept;
  std::uint64_t elapsedNanos() const noexcept;
  double elapsedMilliseconds() const noexcept;
  double elapsedSeconds() const noexcept;

 private:
  bool running_ = false;
  std::uint64_t startNanos_ = 0;
  std::uint64_t accumulatedNanos_ = 0;
};

// Frame delta clock with a configurable clamp for long stalls (default 0.25 s)
// and a target FPS hint used by callers for pacing (tick() itself never sleeps).
class FrameTimer {
 public:
  explicit FrameTimer(double targetFps = 60.0, double maxDeltaSeconds = 0.25) noexcept;

  // Resets the reference point and elapsed/frame counters.
  void reset() noexcept;

  // Returns seconds since the previous tick (or reset), clamped to
  // maxDeltaSeconds, and advances the reference point.
  double tick() noexcept;

  double deltaSeconds() const noexcept { return lastDeltaSeconds_; }
  double elapsedSeconds() const noexcept { return elapsedSeconds_; }
  std::uint64_t frameCount() const noexcept { return frameCount_; }
  double targetFps() const noexcept { return targetFps_; }
  std::uint64_t targetFrameNanos() const noexcept { return targetFrameNanos_; }
  double maxDeltaSeconds() const noexcept { return maxDeltaSeconds_; }

  void setTargetFps(double targetFps) noexcept;
  void setMaxDeltaSeconds(double maxDeltaSeconds) noexcept;

 private:
  std::uint64_t lastNanos_ = 0;
  double lastDeltaSeconds_ = 0.0;
  double elapsedSeconds_ = 0.0;
  std::uint64_t frameCount_ = 0;
  double targetFps_ = 60.0;
  double maxDeltaSeconds_ = 0.25;
  std::uint64_t targetFrameNanos_ = 0;
};

}  // namespace dg::platform
