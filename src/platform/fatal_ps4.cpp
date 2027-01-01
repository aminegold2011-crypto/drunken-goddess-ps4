#include "platform/fatal_detail.h"

#if DG_PLATFORM_PS4

#include "platform/ps4_sdk.h"

#if DG_PLATFORM_PS4_SDK

#include <cstdio>

#include <orbis/libkernel.h>

namespace dg::platform::detail {

void platformFatalReport(const char* message) noexcept {
  if (message == nullptr) return;
  // fatal.cpp already writes "[FATAL] <message>\n" to stderr; stderr may not be
  // visible on a retail PS4, so also emit the line through the kernel debug
  // channel.  sceKernelDebugOutText() takes a plain string and does not format
  // varargs (OpenOrbis libkernel.h:27; ps4-kit formats with vsnprintf first).
  char line[1024];
  const int written = std::snprintf(line, sizeof(line), "[FATAL] %s\n", message);
  if (written < 0) return;
  line[sizeof(line) - 1] = '\0';
  (void)sceKernelDebugOutText(0, line);
}

}  // namespace dg::platform::detail

#else  // !DG_PLATFORM_PS4_SDK: host compile-check fallback

namespace dg::platform::detail {

void platformFatalReport(const char* message) noexcept {
  if (message == nullptr) return;
  // Common fatal.cpp already writes the message to stderr on the host.
  (void)message;
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_PS4_SDK

#endif  // DG_PLATFORM_PS4
