// Internal per-target dynamic library hooks implemented by library_<target>.cpp.
#pragma once

#include <string>

namespace dg::platform::detail {

bool platformOpenLibrary(const std::string& path, void** handle,
                         std::string* error);
void platformCloseLibrary(void* handle) noexcept;
void* platformLibrarySymbol(void* handle, const char* name,
                            std::string* error);
const char* platformLibrarySuffix() noexcept;
std::string platformDecorateLibraryName(const std::string& baseName);

}  // namespace dg::platform::detail
