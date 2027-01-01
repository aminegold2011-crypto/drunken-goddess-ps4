#include "platform/library_detail.h"

#if DG_PLATFORM_LINUX

#include <dlfcn.h>

#include <string>

namespace dg::platform::detail {

bool platformOpenLibrary(const std::string& path, void** handle,
                         std::string* error) {
  if (handle == nullptr) {
    if (error != nullptr) *error = "platformOpenLibrary: null handle output";
    return false;
  }
  *handle = nullptr;
  (void)dlerror();
  void* module = dlopen(path.c_str(), RTLD_NOW | RTLD_LOCAL);
  if (module == nullptr) {
    const char* detail = dlerror();
    if (error != nullptr) {
      *error = "dlopen failed for '" + path + "': " +
               (detail != nullptr ? std::string(detail)
                                  : std::string("unknown error"));
    }
    return false;
  }
  *handle = module;
  return true;
}

void platformCloseLibrary(void* handle) noexcept {
  if (handle != nullptr) {
    (void)dlclose(handle);
  }
}

void* platformLibrarySymbol(void* handle, const char* name,
                            std::string* error) {
  if (handle == nullptr) {
    if (error != nullptr) *error = "platformLibrarySymbol: null handle";
    return nullptr;
  }
  (void)dlerror();
  void* symbol = dlsym(handle, name);
  const char* detail = dlerror();
  if (detail != nullptr) {
    if (error != nullptr) {
      *error = "dlsym failed for '" + std::string(name) + "': " + detail;
    }
    return nullptr;
  }
  return symbol;
}

const char* platformLibrarySuffix() noexcept { return ".so"; }

std::string platformDecorateLibraryName(const std::string& baseName) {
  const std::string suffix = ".so";
  if (baseName.size() >= suffix.size() &&
      baseName.compare(baseName.size() - suffix.size(), suffix.size(),
                       suffix) == 0) {
    return baseName;
  }
  return "lib" + baseName + suffix;
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_LINUX
