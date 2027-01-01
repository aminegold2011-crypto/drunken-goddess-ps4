#include "platform/fatal_detail.h"

#if DG_PLATFORM_WINDOWS

#include "platform/win32_util.h"

namespace dg::platform::detail {

void platformFatalReport(const char* message) noexcept {
  if (message == nullptr) return;
  // Make fatal problems visible in debugger output in addition to stderr.
  OutputDebugStringA("[FATAL] ");
  OutputDebugStringA(message);
  OutputDebugStringA("\n");
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_WINDOWS
