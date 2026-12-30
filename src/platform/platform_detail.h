// Internal platform init hooks implemented by platform_<target>.cpp.
#pragma once

#include <string>

namespace dg::platform::detail {

bool platformInitialize(std::string* error);
void platformShutdown() noexcept;

}  // namespace dg::platform::detail
