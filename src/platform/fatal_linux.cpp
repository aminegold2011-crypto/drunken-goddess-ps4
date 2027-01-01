#include "platform/fatal_detail.h"

#if DG_PLATFORM_LINUX

#include <syslog.h>

namespace dg::platform::detail {

void platformFatalReport(const char* message) noexcept {
  if (message == nullptr) return;
  // stderr is already written by fatal.cpp; also send to syslog when available.
  openlog("drunken-goddess-reflux", LOG_PID | LOG_NDELAY, LOG_USER);
  syslog(LOG_CRIT, "[FATAL] %s", message);
  closelog();
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_LINUX
