#include "platform/timer_detail.h"

#if DG_PLATFORM_LINUX

#include <cerrno>
#include <cstdint>
#include <ctime>
#include <limits>

namespace dg::platform::detail {

std::uint64_t platformMonotonicNanos() noexcept {
  struct timespec ts;
  if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0) return 0;
  const std::uint64_t seconds = static_cast<std::uint64_t>(ts.tv_sec);
  const std::uint64_t nanos = static_cast<std::uint64_t>(ts.tv_nsec);
  return seconds * 1000000000ULL + nanos;
}

void platformSleepNanos(std::uint64_t nanoseconds) {
  if (nanoseconds == 0) return;

  struct timespec request;
  request.tv_sec = static_cast<time_t>(nanoseconds / 1000000000ULL);
  request.tv_nsec = static_cast<long>(nanoseconds % 1000000000ULL);

  struct timespec remaining = request;
  while (nanosleep(&remaining, &remaining) != 0 && errno == EINTR) {
    // Resume sleeping with the remaining time.
  }
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_LINUX
