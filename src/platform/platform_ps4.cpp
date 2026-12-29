#include "platform/platform_detail.h"

#if DG_PLATFORM_PS4

namespace dg::platform::detail {

bool platformInitialize(std::string* error) {
  if (error != nullptr) error->clear();
  // TODO(d02/PS4): PS4-specific process initialisation hook.
  //   - Display/video output and GPU device creation are owned by the renderer
  //     backend (see c06/d04) and should be initialised there, not here.
  //   - Audio output initialisation is owned by the audio backend (c10/d06).
  //   - Verify C++ runtime / pthread startup under OpenOrbis/ps4-kit (c01/c03)
  //     and add any required sceSysmodule / sceKernel calls here.
  return true;
}

void platformShutdown() noexcept {
  // TODO(d02/PS4): symmetric teardown once platformInitialize() gains real work.
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_PS4
