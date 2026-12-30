#include "platform/timer_detail.h"

#if DG_PLATFORM_WINDOWS

#include <chrono>
#include <cstdint>
#include <limits>
#include <thread>

#include "platform/win32_util.h"

namespace dg::platform::detail {
namespace {

std::uint64_t queryPerformanceFrequency() noexcept {
  static const std::uint64_t frequency = []() noexcept {
    LARGE_INTEGER value;
    if (!QueryPerformanceFrequency(&value) || value.QuadPart <= 0) return 0ULL;
    return static_cast<std::uint64_t>(value.QuadPart);
  }();
  return frequency;
}

}  // namespace

std::uint64_t platformMonotonicNanos() noexcept {
  const std::uint64_t frequency = queryPerformanceFrequency();
  if (frequency == 0) return 0;

  LARGE_INTEGER counter;
  if (!QueryPerformanceCounter(&counter) || counter.QuadPart < 0) return 0;
  const std::uint64_t ticks = static_cast<std::uint64_t>(counter.QuadPart);

  // Split seconds and remainder to avoid overflowing ticks * 1e9.
  const std::uint64_t seconds = ticks / frequency;
  const std::uint64_t remainder = ticks % frequency;
  return seconds * 1000000000ULL + (remainder * 1000000000ULL) / frequency;
}

void platformSleepNanos(std::uint64_t nanoseconds) {
  if (nanoseconds == 0) return;
  constexpr std::uint64_t kMaxInt64 =
      static_cast<std::uint64_t>((std::numeric_limits<std::int64_t>::max)());
  if (nanoseconds > kMaxInt64) nanoseconds = kMaxInt64;
  std::this_thread::sleep_for(
      std::chrono::nanoseconds(static_cast<std::int64_t>(nanoseconds)));
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_WINDOWS
