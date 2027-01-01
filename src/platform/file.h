// Whole-file read primitive shared by runtime asset/save consumers.
//
// Paths use the same UTF-8, '/' separated form as platform/paths.h and are
// normalized before reaching the OS.  On PS4 the path must be absolute (the
// PS4 kernel rejects relative paths; use /app0/..., /data/... or /temp0/...).
#pragma once

#include <cstddef>
#include <string>

#include "platform/platform_config.h"

namespace dg::platform {

enum class FileReadStatus {
  Ok,
  NotFound,        // path does not exist (or a parent is missing)
  NotRegularFile,  // path is a directory, device or other non-regular file
  TooLarge,        // file size exceeds the caller's maxBytes limit
  IoError,         // any other open/stat/read failure (details in error)
};

struct FileReadResult {
  FileReadStatus status = FileReadStatus::IoError;
  std::string bytes;  // populated only when status == Ok
  std::string error;  // human-readable detail, empty on success

  bool ok() const noexcept { return status == FileReadStatus::Ok; }
};

// Reads a whole regular file up to maxBytes (default 64 MiB).  The file size
// from stat is checked before allocating, and reads loop until the whole file
// has been transferred.  Returns status Ok with the exact bytes on success;
// otherwise bytes is empty and error describes the failure.
//
// PS4: implemented with sceKernelOpen / sceKernelFstat / sceKernelPread /
// sceKernelClose (see docs/architecture/platform.md).
FileReadResult readFile(const std::string& path,
                        std::size_t maxBytes = 64u * 1024u * 1024u);

}  // namespace dg::platform
