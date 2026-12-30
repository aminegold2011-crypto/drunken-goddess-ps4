#include "avsync/platform_timer.h"

#include <cmath>

#include "platform/timer.h"

namespace dg::avsync {

double SystemPlatformTimer::nowSeconds() const {
  const std::uint64_t nanos = dg::platform::monotonicNanos();
  return static_cast<double>(nanos) * 1.0e-9;
}

ManualPlatformTimer::ManualPlatformTimer(double startSeconds) noexcept {
  reset(startSeconds);
}

double ManualPlatformTimer::nowSeconds() const { return nowSeconds_; }

void ManualPlatformTimer::setNow(double seconds) noexcept {
  if (std::isfinite(seconds)) {
    nowSeconds_ = seconds;
  }
}

void ManualPlatformTimer::advance(double deltaSeconds) noexcept {
  if (std::isfinite(deltaSeconds) && deltaSeconds > 0.0) {
    nowSeconds_ += deltaSeconds;
  }
}

void ManualPlatformTimer::reset(double seconds) noexcept {
  nowSeconds_ = (std::isfinite(seconds) && seconds > 0.0) ? seconds : 0.0;
}

}  // namespace dg::avsync
