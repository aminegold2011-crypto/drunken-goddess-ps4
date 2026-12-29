#include "platform/timer_detail.h"

#if DG_PLATFORM_PS4

#include <chrono>
#include <cstdint>
#include <limits>
#include <thread>

namespace dg::platform::detail {

// PS4 stub: std::chrono::steady_clock is used as a portable placeholder so the
// layer compiles and unit tests can run on a host with DG_PLATFORM_PS4=1.
// TODO(d02/PS4): verify steady_clock resolution on OpenOrbis/ps4-kit and switch
// to sceKernelReadTsc()/sceKernelGetSystemTimeWide() if tighter timing or a
// system-wide epoch is required.
std::uint64_t platformMonotonicNanos() noexcept {
  const auto now = std::chrono::steady_clock::now().time_since_epoch();
  return static_cast<std::uint64_t>(
      std::chrono::duration_cast<std::chrono::nanoseconds>(now).count());
}

void platformSleepNanos(std::uint64_t nanoseconds) {
  if (nanoseconds == 0) return;
  constexpr std::uint64_t kMaxInt64 =
      static_cast<std::uint64_t>((std::numeric_limits<std::int64_t>::max)());
  if (nanoseconds > kMaxInt64) nanoseconds = kMaxInt64;
  // TODO(d02/PS4): replace with usleep()/sceKernelUsleep() if libc++ sleep_for
  // is unavailable or lacks 1 ms sleep precision on the target.
  std::this_thread::sleep_for(
      std::chrono::nanoseconds(static_cast<std::int64_t>(nanoseconds)));
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_PS4
