#include "platform/timer.h"

#include <cmath>
#include <limits>

#include "platform/timer_detail.h"

namespace dg::platform {

std::uint64_t monotonicNanos() noexcept {
  return detail::platformMonotonicNanos();
}

void sleepFor(std::chrono::nanoseconds duration) {
  if (duration.count() <= 0) return;
  detail::platformSleepNanos(static_cast<std::uint64_t>(duration.count()));
}

void sleepForMs(std::uint64_t milliseconds) {
  if (milliseconds == 0) return;
  constexpr std::uint64_t kMaxMillis =
      std::numeric_limits<std::uint64_t>::max() / 1000000ULL;
  std::uint64_t nanos = std::numeric_limits<std::uint64_t>::max();
  if (milliseconds <= kMaxMillis) nanos = milliseconds * 1000000ULL;
  detail::platformSleepNanos(nanos);
}

Stopwatch::Stopwatch() noexcept { restart(); }

void Stopwatch::reset() noexcept {
  accumulatedNanos_ = 0;
  startNanos_ = monotonicNanos();
  running_ = true;
}

void Stopwatch::restart() noexcept { reset(); }

void Stopwatch::start() noexcept {
  if (running_) return;
  startNanos_ = monotonicNanos();
  running_ = true;
}

void Stopwatch::stop() noexcept {
  if (!running_) return;
  const std::uint64_t now = monotonicNanos();
  if (now >= startNanos_) accumulatedNanos_ += now - startNanos_;
  running_ = false;
}

bool Stopwatch::isRunning() const noexcept { return running_; }

std::uint64_t Stopwatch::elapsedNanos() const noexcept {
  if (!running_) return accumulatedNanos_;
  const std::uint64_t now = monotonicNanos();
  if (now < startNanos_) return accumulatedNanos_;
  return accumulatedNanos_ + (now - startNanos_);
}

double Stopwatch::elapsedMilliseconds() const noexcept {
  return static_cast<double>(elapsedNanos()) / 1e6;
}

double Stopwatch::elapsedSeconds() const noexcept {
  return static_cast<double>(elapsedNanos()) / 1e9;
}

FrameTimer::FrameTimer(double targetFps, double maxDeltaSeconds) noexcept {
  setTargetFps(targetFps);
  setMaxDeltaSeconds(maxDeltaSeconds);
  lastNanos_ = monotonicNanos();
}

void FrameTimer::reset() noexcept {
  lastNanos_ = monotonicNanos();
  lastDeltaSeconds_ = 0.0;
  elapsedSeconds_ = 0.0;
  frameCount_ = 0;
}

double FrameTimer::tick() noexcept {
  const std::uint64_t now = monotonicNanos();
  const std::uint64_t deltaNanos = now >= lastNanos_ ? now - lastNanos_ : 0;
  lastNanos_ = now;

  double deltaSeconds = static_cast<double>(deltaNanos) / 1e9;
  if (deltaSeconds < 0.0) deltaSeconds = 0.0;
  if (deltaSeconds > maxDeltaSeconds_) deltaSeconds = maxDeltaSeconds_;

  lastDeltaSeconds_ = deltaSeconds;
  elapsedSeconds_ += deltaSeconds;
  ++frameCount_;
  return deltaSeconds;
}

void FrameTimer::setTargetFps(double targetFps) noexcept {
  if (!std::isfinite(targetFps) || targetFps <= 0.0) targetFps = 60.0;
  targetFps_ = targetFps;
  const double nanos = 1e9 / targetFps;
  targetFrameNanos_ = nanos <= 0.0 ? 0 : static_cast<std::uint64_t>(nanos + 0.5);
}

void FrameTimer::setMaxDeltaSeconds(double maxDeltaSeconds) noexcept {
  if (!std::isfinite(maxDeltaSeconds) || maxDeltaSeconds <= 0.0) {
    maxDeltaSeconds = 0.25;
  }
  maxDeltaSeconds_ = maxDeltaSeconds;
}

}  // namespace dg::platform
