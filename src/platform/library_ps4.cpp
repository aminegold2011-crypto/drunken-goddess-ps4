#include "platform/library_detail.h"

#if DG_PLATFORM_PS4

#include <string>

namespace dg::platform::detail {

// PS4 STUB: Orbis dynamic module loading is not wired in yet.
// TODO(d02/PS4): decide between static linking of all modules and dynamic
// loading via sceKernelLoadStartModule / sceKernelGetModuleInfo (or dlopen if
// the OpenOrbis/ps4-kit libc shim provides it) once c01/c03 report the
// toolchain layout.
bool platformOpenLibrary(const std::string& /*path*/, void** handle,
                         std::string* error) {
  if (handle != nullptr) *handle = nullptr;
  if (error != nullptr) {
    *error =
        "PS4 stub: dynamic library loading is not implemented "
        "(TODO: sceKernelLoadStartModule / PRX module loader)";
  }
  return false;
}

void platformCloseLibrary(void* /*handle*/) noexcept {}

void* platformLibrarySymbol(void* /*handle*/, const char* /*name*/,
                            std::string* error) {
  if (error != nullptr) {
    *error = "PS4 stub: dynamic symbol lookup is not implemented";
  }
  return nullptr;
}

const char* platformLibrarySuffix() noexcept { return ".prx"; }

std::string platformDecorateLibraryName(const std::string& baseName) {
  const std::string suffix = ".prx";
  if (baseName.size() >= suffix.size() &&
      baseName.compare(baseName.size() - suffix.size(), suffix.size(),
                       suffix) == 0) {
    return baseName;
  }
  return "lib" + baseName + suffix;
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_PS4
