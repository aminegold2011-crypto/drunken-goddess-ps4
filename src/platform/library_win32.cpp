#include "platform/library_detail.h"

#if DG_PLATFORM_WINDOWS

#include <cstring>
#include <string>

#include "platform/win32_util.h"

namespace dg::platform::detail {

bool platformOpenLibrary(const std::string& path, void** handle,
                         std::string* error) {
  if (handle == nullptr) {
    if (error != nullptr) *error = "platformOpenLibrary: null handle output";
    return false;
  }
  *handle = nullptr;
  const std::wstring widePath = windowsPathFromUtf8(path);
  HMODULE module = LoadLibraryExW(widePath.c_str(), nullptr, 0);
  if (module == nullptr) {
    const DWORD code = GetLastError();
    if (error != nullptr) {
      *error = "LoadLibraryExW failed for '" + path + "': " +
               windowsErrorString(static_cast<unsigned long>(code));
    }
    return false;
  }
  *handle = reinterpret_cast<void*>(module);
  return true;
}

void platformCloseLibrary(void* handle) noexcept {
  if (handle != nullptr) {
    FreeLibrary(reinterpret_cast<HMODULE>(handle));
  }
}

void* platformLibrarySymbol(void* handle, const char* name,
                            std::string* error) {
  if (handle == nullptr) {
    if (error != nullptr) *error = "platformLibrarySymbol: null handle";
    return nullptr;
  }
  const FARPROC proc =
      GetProcAddress(reinterpret_cast<HMODULE>(handle), name);
  if (proc == nullptr) {
    if (error != nullptr) {
      *error = "GetProcAddress failed for '" + std::string(name) + "': " +
               lastWindowsErrorString();
    }
    return nullptr;
  }
  // Function-pointer to object-pointer conversion via memcpy to stay clear of
  // ISO C++ pedantic warnings.
  void* symbol = nullptr;
  static_assert(sizeof(proc) == sizeof(symbol),
                "FARPROC and void* size mismatch");
  std::memcpy(&symbol, &proc, sizeof(symbol));
  return symbol;
}

const char* platformLibrarySuffix() noexcept { return ".dll"; }

std::string platformDecorateLibraryName(const std::string& baseName) {
  const std::string suffix = ".dll";
  if (baseName.size() >= suffix.size() &&
      baseName.compare(baseName.size() - suffix.size(), suffix.size(),
                       suffix) == 0) {
    return baseName;
  }
  return baseName + suffix;
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_WINDOWS
