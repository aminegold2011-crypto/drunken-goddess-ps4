// Dynamic library loading (LoadLibrary on Windows, dlopen on Linux, PRX modules
// via sceKernelLoadStartModule on PS4).
#pragma once

#include <string>

#include "platform/platform_config.h"

namespace dg::platform {

class DynamicLibrary {
 public:
  DynamicLibrary() noexcept = default;
  ~DynamicLibrary();

  DynamicLibrary(DynamicLibrary&& other) noexcept;
  DynamicLibrary& operator=(DynamicLibrary&& other) noexcept;
  DynamicLibrary(const DynamicLibrary&) = delete;
  DynamicLibrary& operator=(const DynamicLibrary&) = delete;

  // Opens path (loaded eagerly with local symbol scope).  Any previously open
  // library is closed first.  Returns false and fills *error on failure.
  bool open(const std::string& path, std::string* error = nullptr);

  void close() noexcept;
  bool isOpen() const noexcept { return handle_ != nullptr; }

  // Looks up a symbol by exact name.  Returns nullptr and fills *error if the
  // library is not open or the symbol is missing.
  void* symbol(const char* name, std::string* error = nullptr) const;

  // Convenience wrapper for function pointers:
  //   auto fn = lib.loadFunction<int(*)(int, int)>("my_func");
  template <typename Fn>
  Fn loadFunction(const char* name, std::string* error = nullptr) const {
    return reinterpret_cast<Fn>(symbol(name, error));
  }

  const std::string& path() const noexcept { return path_; }

  // Platform shared-library conventions (compile-time target).
  // Windows: ".dll"; Linux: ".so"; PS4: ".prx" (OpenOrbis relocatable module).
  static const char* defaultSuffix() noexcept;

  // Windows: "<baseName>.dll"; Linux: "lib<baseName>.so"; PS4: "lib<baseName>.prx".
  // No-op if baseName already ends with the platform suffix.
  static std::string decorateName(const std::string& baseName);

 private:
  void* handle_ = nullptr;
  std::string path_;
};

}  // namespace dg::platform
