#include "platform/file_detail.h"

#if DG_PLATFORM_LINUX

#include <cerrno>
#include <cstdint>
#include <cstring>
#include <fcntl.h>
#include <string>
#include <sys/stat.h>
#include <unistd.h>
#include <utility>

namespace dg::platform::detail {
namespace {

FileReadResult makeError(FileReadStatus status, std::string message) {
  FileReadResult result;
  result.status = status;
  result.error = std::move(message);
  return result;
}

std::string errnoMessage(int code) {
  const char* text = std::strerror(code);
  return text != nullptr ? std::string(text)
                         : "errno " + std::to_string(code);
}

struct FdCloser {
  int fd = -1;
  ~FdCloser() {
    if (fd >= 0) (void)close(fd);
  }
};

}  // namespace

FileReadResult platformReadFile(const std::string& path,
                                std::size_t maxBytes) {
  const int fd = open(path.c_str(), O_RDONLY | O_CLOEXEC);
  if (fd < 0) {
    const int code = errno;
    if (code == ENOENT || code == ENOTDIR) {
      return makeError(FileReadStatus::NotFound,
                       "open(" + path + ") failed: " + errnoMessage(code));
    }
    return makeError(FileReadStatus::IoError,
                     "open(" + path + ") failed: " + errnoMessage(code));
  }
  FdCloser closer{fd};

  struct stat info;
  if (fstat(fd, &info) != 0) {
    const int code = errno;
    return makeError(FileReadStatus::IoError,
                     "fstat(" + path + ") failed: " + errnoMessage(code));
  }
  if (!S_ISREG(info.st_mode)) {
    return makeError(FileReadStatus::NotRegularFile,
                     "not a regular file: '" + path + "'");
  }
  if (info.st_size < 0) {
    return makeError(FileReadStatus::IoError,
                     "invalid file size for '" + path + "'");
  }
  const std::uint64_t size = static_cast<std::uint64_t>(info.st_size);
  if (size > static_cast<std::uint64_t>(maxBytes)) {
    return makeError(FileReadStatus::TooLarge,
                     "file '" + path + "' is " + std::to_string(size) +
                         " bytes (limit " + std::to_string(maxBytes) + ")");
  }

  FileReadResult result;
  result.status = FileReadStatus::Ok;
  result.bytes.resize(static_cast<std::size_t>(size));

  std::size_t offset = 0;
  while (offset < result.bytes.size()) {
    const ssize_t got =
        read(fd, result.bytes.data() + offset, result.bytes.size() - offset);
    if (got < 0) {
      const int code = errno;
      if (code == EINTR) continue;
      return makeError(FileReadStatus::IoError,
                       "read(" + path + ") failed: " + errnoMessage(code));
    }
    if (got == 0) {
      return makeError(FileReadStatus::IoError,
                       "unexpected end of file while reading '" + path + "'");
    }
    offset += static_cast<std::size_t>(got);
  }
  return result;
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_LINUX
