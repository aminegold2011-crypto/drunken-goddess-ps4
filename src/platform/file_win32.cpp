#include "platform/file_detail.h"

#if DG_PLATFORM_WINDOWS

#include <cstdint>
#include <string>
#include <utility>

#include "platform/win32_util.h"

namespace dg::platform::detail {
namespace {

FileReadResult makeError(FileReadStatus status, std::string message) {
  FileReadResult result;
  result.status = status;
  result.error = std::move(message);
  return result;
}

bool isMissingFileError(DWORD code) {
  return code == ERROR_FILE_NOT_FOUND || code == ERROR_PATH_NOT_FOUND ||
         code == ERROR_INVALID_NAME || code == ERROR_BAD_NETPATH ||
         code == ERROR_BAD_PATHNAME || code == ERROR_DIRECTORY;
}

struct HandleCloser {
  HANDLE handle = INVALID_HANDLE_VALUE;
  ~HandleCloser() {
    if (handle != INVALID_HANDLE_VALUE) CloseHandle(handle);
  }
};

}  // namespace

FileReadResult platformReadFile(const std::string& path,
                                std::size_t maxBytes) {
  const std::wstring widePath = windowsPathFromUtf8(path);
  if (widePath.empty()) {
    return makeError(FileReadStatus::IoError,
                     "readFile: invalid UTF-8 path");
  }

  const DWORD attributes = GetFileAttributesW(widePath.c_str());
  if (attributes == INVALID_FILE_ATTRIBUTES) {
    const DWORD code = GetLastError();
    if (isMissingFileError(code)) {
      return makeError(FileReadStatus::NotFound,
                       "GetFileAttributesW(" + path +
                           ") failed: " + windowsErrorString(code));
    }
    return makeError(FileReadStatus::IoError,
                     "GetFileAttributesW(" + path +
                         ") failed: " + windowsErrorString(code));
  }
  if ((attributes & FILE_ATTRIBUTE_DIRECTORY) != 0) {
    return makeError(FileReadStatus::NotRegularFile,
                     "not a regular file: '" + path + "'");
  }

  HANDLE handle = CreateFileW(
      widePath.c_str(), GENERIC_READ,
      FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr,
      OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL | FILE_FLAG_SEQUENTIAL_SCAN,
      nullptr);
  if (handle == INVALID_HANDLE_VALUE) {
    const DWORD code = GetLastError();
    if (isMissingFileError(code)) {
      return makeError(FileReadStatus::NotFound,
                       "CreateFileW(" + path +
                           ") failed: " + windowsErrorString(code));
    }
    return makeError(FileReadStatus::IoError,
                     "CreateFileW(" + path +
                         ") failed: " + windowsErrorString(code));
  }
  HandleCloser closer{handle};

  LARGE_INTEGER size{};
  if (!GetFileSizeEx(handle, &size)) {
    const DWORD code = GetLastError();
    return makeError(FileReadStatus::IoError,
                     "GetFileSizeEx(" + path +
                         ") failed: " + windowsErrorString(code));
  }
  if (size.QuadPart < 0) {
    return makeError(FileReadStatus::IoError,
                     "invalid file size for '" + path + "'");
  }
  const std::uint64_t fileSize = static_cast<std::uint64_t>(size.QuadPart);
  if (fileSize > static_cast<std::uint64_t>(maxBytes)) {
    return makeError(FileReadStatus::TooLarge,
                     "file '" + path + "' is " + std::to_string(fileSize) +
                         " bytes (limit " + std::to_string(maxBytes) + ")");
  }

  FileReadResult result;
  result.status = FileReadStatus::Ok;
  result.bytes.resize(static_cast<std::size_t>(fileSize));

  std::size_t offset = 0;
  while (offset < result.bytes.size()) {
    const std::size_t remaining = result.bytes.size() - offset;
    const DWORD chunk = remaining > 0x10000000u
                            ? static_cast<DWORD>(0x10000000u)
                            : static_cast<DWORD>(remaining);
    DWORD got = 0;
    if (!ReadFile(handle, result.bytes.data() + offset, chunk, &got,
                  nullptr)) {
      const DWORD code = GetLastError();
      return makeError(FileReadStatus::IoError,
                       "ReadFile(" + path +
                           ") failed: " + windowsErrorString(code));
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

#endif  // DG_PLATFORM_WINDOWS
