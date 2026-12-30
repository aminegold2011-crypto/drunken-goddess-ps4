#include "platform/library_detail.h"

#if DG_PLATFORM_PS4

#include "platform/ps4_sdk.h"

#include <cstdint>
#include <string>

#if DG_PLATFORM_PS4_SDK

#include <orbis/libkernel.h>

namespace dg::platform::detail {
namespace {

bool loadResultIsError(std::uint32_t raw) {
  // sceKernelLoadStartModule() returns a small positive module handle on
  // success and ORBIS_KERNEL_ERROR_* (0x8002xxxx) or ORBIS_FAIL on failure
  // (OpenOrbis libkernel.h:293; sample using_library checks the result as a
  // signed int32 and the piglet sample tests `result < ORBIS_OK`).
  if (raw == 0 || raw == ORBIS_FAIL) return true;
  return static_cast<std::int32_t>(raw) < 0;
}

std::string hex32(std::uint32_t value) {
  static const char kDigits[] = "0123456789ABCDEF";
  std::string text = "0x";
  for (int shift = 28; shift >= 0; shift -= 4) {
    text.push_back(kDigits[(value >> shift) & 0xFu]);
  }
  return text;
}

std::uint32_t handleToModule(void* handle) {
  return static_cast<std::uint32_t>(reinterpret_cast<std::uintptr_t>(handle));
}

void* moduleToHandle(std::uint32_t module) {
  return reinterpret_cast<void*>(static_cast<std::uintptr_t>(module));
}

}  // namespace

bool platformOpenLibrary(const std::string& path, void** handle,
                         std::string* error) {
  if (handle == nullptr) {
    if (error != nullptr) *error = "platformOpenLibrary: null handle output";
    return false;
  }
  *handle = nullptr;

  // PS4 loads relocatable modules (.prx) through libkernel's module loader.
  // Paths must be absolute, e.g. "/app0/sce_module/libExample.prx" (OpenOrbis
  // samples/using_library/using_library/main.cpp:21).  sceKernelLoadStartModule
  // starts module_start and returns the module handle (libkernel.h:293).
  const std::uint32_t raw =
      sceKernelLoadStartModule(path.c_str(), 0, nullptr, 0, nullptr, nullptr);
  if (loadResultIsError(raw)) {
    if (error != nullptr) {
      *error = "sceKernelLoadStartModule failed for '" + path +
               "': " + hex32(raw);
    }
    return false;
  }
  *handle = moduleToHandle(raw);
  return true;
}

void platformCloseLibrary(void* handle) noexcept {
  if (handle == nullptr) return;
  // sceKernelStopUnloadModule(module, args, argp, flags, opt, res)
  // (libkernel.h:417): stop module_stop, unload, and write module_stop's
  // return value through the optional result pointer.
  int32_t stopResult = 0;
  (void)sceKernelStopUnloadModule(static_cast<OrbisKernelModule>(
                                      handleToModule(handle)),
                                  0, nullptr, 0, nullptr, &stopResult);
}

void* platformLibrarySymbol(void* handle, const char* name,
                            std::string* error) {
  if (handle == nullptr) {
    if (error != nullptr) *error = "platformLibrarySymbol: null handle";
    return nullptr;
  }
  if (name == nullptr || *name == '\0') {
    if (error != nullptr) *error = "platformLibrarySymbol: empty symbol name";
    return nullptr;
  }
  // sceKernelDlsym(handle, symbol, &address) returns ORBIS_OK (0) on success
  // (libkernel.h:125).
  void* address = nullptr;
  const int32_t rc = sceKernelDlsym(static_cast<int32_t>(handleToModule(handle)),
                                    name, &address);
  if (rc != 0) {
    if (error != nullptr) {
      *error = "sceKernelDlsym(" + std::string(name) +
               ") failed: 0x" + hex32(static_cast<std::uint32_t>(rc)).substr(2);
    }
    return nullptr;
  }
  if (address == nullptr) {
    if (error != nullptr) {
      *error = "sceKernelDlsym(" + std::string(name) +
               ") returned a null address";
    }
    return nullptr;
  }
  return address;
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

#else  // !DG_PLATFORM_PS4_SDK: host compile-check fallback

namespace dg::platform::detail {

bool platformOpenLibrary(const std::string& /*path*/, void** handle,
                         std::string* error) {
  if (handle != nullptr) *handle = nullptr;
  if (error != nullptr) {
    *error =
        "PS4 SDK headers are unavailable (host compile-check build with "
        "DG_PLATFORM_PS4_SDK=0); dynamic PRX loading requires OpenOrbis "
        "sceKernelLoadStartModule";
  }
  return false;
}

void platformCloseLibrary(void* /*handle*/) noexcept {}

void* platformLibrarySymbol(void* /*handle*/, const char* /*name*/,
                            std::string* error) {
  if (error != nullptr) {
    *error =
        "PS4 SDK headers are unavailable (host compile-check build with "
        "DG_PLATFORM_PS4_SDK=0); symbol lookup requires sceKernelDlsym";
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

#endif  // DG_PLATFORM_PS4_SDK

#endif  // DG_PLATFORM_PS4
