// Umbrella public header for the dg::platform abstraction layer.
//
// Consumers normally include either this file or the individual module header:
//   #include "platform/platform.h"
// Link against the `dg_platform` target (alias `dg::platform`).
#pragma once

#include <string>

#include "platform/platform_config.h"

namespace dg::platform {

// Compile-time target name: "windows", "linux" or "ps4".
constexpr const char* platformName() noexcept {
#if DG_PLATFORM_WINDOWS
  return "windows";
#elif DG_PLATFORM_LINUX
  return "linux";
#elif DG_PLATFORM_PS4
  return "ps4";
#else
  return "unknown";
#endif
}

// Process-wide platform initialisation.  Idempotent.  On Windows this raises
// the system timer resolution to 1 ms for accurate sleeps; on Linux it is a
// no-op; on PS4 libkernel needs no process-wide setup (renderer/audio/input
// layers load their own sceSysmodule modules).  Returns false and fills *error
// (when non-null) if initialisation fails.
bool initialize(std::string* error = nullptr);

// Releases resources acquired by initialize().  Safe to call multiple times;
// does nothing if initialize() was never called or already shut down.
void shutdown() noexcept;

// True between a successful initialize() and shutdown().
bool isInitialized() noexcept;

}  // namespace dg::platform

#include "platform/timer.h"
#include "platform/paths.h"
#include "platform/file.h"
#include "platform/thread.h"
#include "platform/library.h"
#include "platform/window.h"
#include "platform/fatal.h"
