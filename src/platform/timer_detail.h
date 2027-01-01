// Internal per-target clock/sleep hooks implemented by timer_<target>.cpp.
#pragma once

#include <cstdint>

namespace dg::platform::detail {

std::uint64_t platformMonotonicNanos() noexcept;
void platformSleepNanos(std::uint64_t nanoseconds);

}  // namespace dg::platform::detail
