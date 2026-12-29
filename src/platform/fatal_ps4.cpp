#include "platform/fatal_detail.h"

#if DG_PLATFORM_PS4

namespace dg::platform::detail {

void platformFatalReport(const char* message) noexcept {
  if (message == nullptr) return;
  // TODO(d02/PS4): emit to the PS4 kernel/debug log (e.g. sceKernelDebugOutText
  // / klog or a future on-screen fatal dialog once c04/c12 define the logging
  // and user-facing error path).  stderr is already written by fatal.cpp.
  (void)message;
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_PS4
