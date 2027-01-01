// Internal per-target fatal diagnostic hook implemented by fatal_<target>.cpp.
#pragma once

namespace dg::platform::detail {

void platformFatalReport(const char* message) noexcept;

}  // namespace dg::platform::detail
