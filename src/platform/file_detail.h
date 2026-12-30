// Internal per-target whole-file read hook implemented by file_<target>.cpp.
#pragma once

#include <cstddef>
#include <string>

#include "platform/file.h"

namespace dg::platform::detail {

// `normalizedPath` is non-empty and has already been normalized by file.cpp.
FileReadResult platformReadFile(const std::string& normalizedPath,
                                std::size_t maxBytes);

}  // namespace dg::platform::detail
