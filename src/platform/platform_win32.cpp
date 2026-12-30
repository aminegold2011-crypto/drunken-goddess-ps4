#include "platform/platform_detail.h"

#if DG_PLATFORM_WINDOWS

#include "platform/win32_util.h"

#include <mmsystem.h>

namespace dg::platform::detail {
namespace {
bool g_timerRaised = false;
}  // namespace

bool platformInitialize(std::string* error) {
  if (!g_timerRaised) {
    const MMRESULT result = timeBeginPeriod(1);
    if (result != TIMERR_NOERROR) {
      if (error != nullptr) {
        *error = "platform::initialize: timeBeginPeriod(1) failed with code " +
                 std::to_string(static_cast<unsigned long>(result));
      }
      return false;
    }
    g_timerRaised = true;
  }
  return true;
}

void platformShutdown() noexcept {
  if (g_timerRaised) {
    timeEndPeriod(1);
    g_timerRaised = false;
  }
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_WINDOWS
