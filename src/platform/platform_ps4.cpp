#include "platform/platform_detail.h"

#if DG_PLATFORM_PS4

namespace dg::platform::detail {

bool platformInitialize(std::string* error) {
  if (error != nullptr) error->clear();
  // The PS4 backend uses libkernel directly (sceKernel* / scePthread*), which
  // is always mapped into the process; no global initialisation is required
  // for timing, files, threads, dynamic modules or debug output.
  //
  // System libraries that require their sceSysmodule modules to be loaded
  // before use (SystemService, UserService, VideoOut, AudioOut, Pad; see
  // docs/ps4/runtime_constraints.md and ps4-kit ps4_modules) are owned by the
  // renderer (c06/d04), audio (c10/d06) and input (c07/d07) backends.  Those
  // layers must call sceSysmoduleLoadModule (or the equivalents) before their
  // own initialization; keeping that out of dg::platform avoids linking all
  // system libraries into headless/CI builds.
  return true;
}

void platformShutdown() noexcept {
  // Nothing is acquired by platformInitialize() yet; keep symmetric with
  // future process-wide resource acquisition.
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_PS4
