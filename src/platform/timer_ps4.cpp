#include "platform/timer_detail.h"

#if DG_PLATFORM_PS4

#include "platform/ps4_sdk.h"

#include <cstdint>

#if DG_PLATFORM_PS4_SDK

#include <orbis/libkernel.h>

namespace dg::platform::detail {
namespace {

bool kernelErrorIs(int32_t code, std::uint32_t expected) {
  return code < 0 && static_cast<std::uint32_t>(code) == expected;
}

}  // namespace

// sceKernelGetProcessTime() returns microseconds from the kernel's monotonic
// process clock (OpenOrbis include/orbis/libkernel.h:209).  ps4-kit uses the
// same value as a microsecond clock (runtime/ps4_runtime.cpp compares deltas
// against 2,000,000 for 2 s).  Convert to nanoseconds to match the
// dg::platform contract.
std::uint64_t platformMonotonicNanos() noexcept {
  return static_cast<std::uint64_t>(sceKernelGetProcessTime()) * 1000ULL;
}

void platformSleepNanos(std::uint64_t nanoseconds) {
  if (nanoseconds == 0) return;

  OrbisKernelTimespec request{};
  request.tv_sec = static_cast<decltype(request.tv_sec)>(
      nanoseconds / 1000000000ULL);
  request.tv_nsec = static_cast<decltype(request.tv_nsec)>(
      nanoseconds % 1000000000ULL);

  // sceKernelNanosleep() returns 0 on success or a negative
  // ORBIS_KERNEL_ERROR_* value (libkernel.h:337).  Resume with the remaining
  // time after EINTR.
  for (;;) {
    OrbisKernelTimespec remaining{};
    const int32_t rc = sceKernelNanosleep(&request, &remaining);
    if (rc == 0) return;
    if (!kernelErrorIs(rc, ORBIS_KERNEL_ERROR_EINTR)) return;
    if (remaining.tv_sec <= 0 && remaining.tv_nsec <= 0) return;
    request = remaining;
  }
}

}  // namespace dg::platform::detail

#else  // !DG_PLATFORM_PS4_SDK: host compile-check fallback

#include <chrono>
#include <limits>
#include <thread>

namespace dg::platform::detail {

// Host fallback used only when compiling the PS4 sources without OpenOrbis
// headers (DG_PLATFORM_TARGET=ps4 compile check, or non-SDK host tests).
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
  std::this_thread::sleep_for(
      std::chrono::nanoseconds(static_cast<std::int64_t>(nanoseconds)));
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_PS4_SDK

#endif  // DG_PLATFORM_PS4
