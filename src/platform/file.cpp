#include "platform/file.h"

#include "platform/file_detail.h"
#include "platform/paths.h"

namespace dg::platform {

FileReadResult readFile(const std::string& path, std::size_t maxBytes) {
  if (path.empty()) {
    FileReadResult result;
    result.status = FileReadStatus::IoError;
    result.error = "readFile: empty path";
    return result;
  }
  return detail::platformReadFile(normalizePath(path), maxBytes);
}

}  // namespace dg::platform
