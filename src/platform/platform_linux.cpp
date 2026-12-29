#include "platform/platform_detail.h"

#if DG_PLATFORM_LINUX

namespace dg::platform::detail {

bool platformInitialize(std::string* error) {
  if (error != nullptr) error->clear();
  // Nothing to initialise on Linux today.  Future display/audio backends belong
  // to their own layers; keep this hook for symmetry with Windows/PS4.
  return true;
}

void platformShutdown() noexcept {}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_LINUX
