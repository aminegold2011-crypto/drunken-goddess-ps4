#include "platform/file_detail.h"

#if DG_PLATFORM_PS4

#include "platform/ps4_sdk.h"

#include <cstdint>
#include <string>
#include <utility>

#if DG_PLATFORM_PS4_SDK

#include <fcntl.h>
#include <orbis/libkernel.h>
#include <sys/stat.h>

namespace dg::platform::detail {
namespace {

FileReadResult makeError(FileReadStatus status, std::string message) {
  FileReadResult result;
  result.status = status;
  result.error = std::move(message);
  return result;
}

std::string hex32(std::uint32_t value) {
  static const char kDigits[] = "0123456789ABCDEF";
  std::string text = "0x";
  for (int shift = 28; shift >= 0; shift -= 4) {
    text.push_back(kDigits[(value >> shift) & 0xFu]);
  }
  return text;
}

const char* kernelErrorName(std::uint32_t code) {
  switch (code) {
    case ORBIS_KERNEL_ERROR_EPERM: return "ORBIS_KERNEL_ERROR_EPERM";
    case ORBIS_KERNEL_ERROR_ENOENT: return "ORBIS_KERNEL_ERROR_ENOENT";
    case ORBIS_KERNEL_ERROR_EIO: return "ORBIS_KERNEL_ERROR_EIO";
    case ORBIS_KERNEL_ERROR_EBADF: return "ORBIS_KERNEL_ERROR_EBADF";
    case ORBIS_KERNEL_ERROR_ENOMEM: return "ORBIS_KERNEL_ERROR_ENOMEM";
    case ORBIS_KERNEL_ERROR_EACCES: return "ORBIS_KERNEL_ERROR_EACCES";
    case ORBIS_KERNEL_ERROR_EEXIST: return "ORBIS_KERNEL_ERROR_EEXIST";
    case ORBIS_KERNEL_ERROR_ENOTDIR: return "ORBIS_KERNEL_ERROR_ENOTDIR";
    case ORBIS_KERNEL_ERROR_EISDIR: return "ORBIS_KERNEL_ERROR_EISDIR";
    case ORBIS_KERNEL_ERROR_EINVAL: return "ORBIS_KERNEL_ERROR_EINVAL";
    case ORBIS_KERNEL_ERROR_ENFILE: return "ORBIS_KERNEL_ERROR_ENFILE";
    case ORBIS_KERNEL_ERROR_EMFILE: return "ORBIS_KERNEL_ERROR_EMFILE";
    case ORBIS_KERNEL_ERROR_ENOSPC: return "ORBIS_KERNEL_ERROR_ENOSPC";
    case ORBIS_KERNEL_ERROR_EROFS: return "ORBIS_KERNEL_ERROR_EROFS";
    case ORBIS_KERNEL_ERROR_ETIMEDOUT: return "ORBIS_KERNEL_ERROR_ETIMEDOUT";
    case ORBIS_KERNEL_ERROR_ENAMETOOLONG:
      return "ORBIS_KERNEL_ERROR_ENAMETOOLONG";
    case ORBIS_KERNEL_ERROR_ENOSYS: return "ORBIS_KERNEL_ERROR_ENOSYS";
    case ORBIS_KERNEL_ERROR_EOVERFLOW: return "ORBIS_KERNEL_ERROR_EOVERFLOW";
    default: return nullptr;
  }
}

std::string describeKernelError(int32_t code) {
  const std::uint32_t raw = static_cast<std::uint32_t>(code);
  std::string text = hex32(raw);
  const char* name = kernelErrorName(raw);
  if (name != nullptr) {
    text += " (";
    text += name;
    text += ")";
  }
  return text;
}

bool kernelErrorIs(int32_t code, std::uint32_t expected) {
  return code < 0 && static_cast<std::uint32_t>(code) == expected;
}

struct FdCloser {
  int32_t fd = -1;
  ~FdCloser() {
    if (fd >= 0) (void)sceKernelClose(fd);
  }
};

}  // namespace

FileReadResult platformReadFile(const std::string& path,
                                std::size_t maxBytes) {
  // The PS4 kernel refuses relative paths (see docs/ps4/runtime_constraints.md
  // and ps4-kit io-toolchain notes); reject them before allocating anything.
  if (path.empty() || path[0] != '/') {
    return makeError(FileReadStatus::IoError,
                     "readFile: PS4 path must be absolute: '" + path + "'");
  }

  const int32_t fd = sceKernelOpen(path.c_str(), O_RDONLY, 0);
  if (fd < 0) {
    const std::string detail = describeKernelError(fd);
    if (kernelErrorIs(fd, ORBIS_KERNEL_ERROR_ENOENT) ||
        kernelErrorIs(fd, ORBIS_KERNEL_ERROR_ENOTDIR)) {
      return makeError(FileReadStatus::NotFound,
                       "sceKernelOpen(" + path + ") failed: " + detail);
    }
    if (kernelErrorIs(fd, ORBIS_KERNEL_ERROR_EISDIR)) {
      return makeError(FileReadStatus::NotRegularFile,
                       "sceKernelOpen(" + path + ") failed: " + detail);
    }
    return makeError(FileReadStatus::IoError,
                     "sceKernelOpen(" + path + ") failed: " + detail);
  }
  FdCloser closer{fd};

  OrbisKernelStat info{};
  const int32_t statResult = sceKernelFstat(fd, &info);
  if (statResult < 0) {
    return makeError(FileReadStatus::IoError,
                     "sceKernelFstat(" + path +
                         ") failed: " + describeKernelError(statResult));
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
    const std::size_t remaining = result.bytes.size() - offset;
    // libkernel.h declares sceKernelPread()/sceKernelRead() as returning
    // size_t (libkernel.h:349), while the kernel reports failures as negative
    // ORBIS_KERNEL_ERROR_* values in the low 32 bits (sign-extended to 64 bits
    // on x86-64).  Inspect the high bit explicitly and reject counts larger
    // than the requested chunk instead of trusting the unsigned declaration.
    const std::size_t got = sceKernelPread(
        fd, result.bytes.data() + offset, remaining,
        static_cast<off_t>(offset));
    const std::uint64_t raw = static_cast<std::uint64_t>(got);
    if ((raw & 0x80000000ULL) != 0) {
      const int32_t code =
          static_cast<int32_t>(static_cast<std::uint32_t>(raw & 0xFFFFFFFFULL));
      if (kernelErrorIs(code, ORBIS_KERNEL_ERROR_EINTR)) continue;
      return makeError(FileReadStatus::IoError,
                       "sceKernelPread(" + path +
                           ") failed: " + describeKernelError(code));
    }
    if (got == 0) {
      return makeError(FileReadStatus::IoError,
                       "unexpected end of file while reading '" + path + "'");
    }
    if (got > remaining) {
      return makeError(FileReadStatus::IoError,
                       "sceKernelPread(" + path +
                           ") returned an invalid byte count " +
                           std::to_string(got));
    }
    offset += got;
  }
  return result;
}

}  // namespace dg::platform::detail

#else  // !DG_PLATFORM_PS4_SDK: host compile-check fallback

#include <cerrno>
#include <cstdio>
#include <cstring>
#include <sys/stat.h>
#include <sys/types.h>

#if defined(_WIN32)
#define DG_PS4_FILE_SEEK _fseeki64
#define DG_PS4_FILE_TELL _ftelli64
#define DG_PS4_FILE_S_IFREG _S_IFREG
#else
#define DG_PS4_FILE_SEEK fseeko
#define DG_PS4_FILE_TELL ftello
#define DG_PS4_FILE_S_IFREG S_IFREG
#endif

namespace dg::platform::detail {
namespace {

FileReadResult makeError(FileReadStatus status, std::string message) {
  FileReadResult result;
  result.status = status;
  result.error = std::move(message);
  return result;
}

}  // namespace

// Host fallback used only when compiling the PS4 sources on a host without
// OpenOrbis headers (DG_PLATFORM_TARGET=ps4 compile check).
FileReadResult platformReadFile(const std::string& path,
                                std::size_t maxBytes) {
  if (path.empty() || path[0] != '/') {
    return makeError(FileReadStatus::IoError,
                     "readFile: PS4 path must be absolute: '" + path + "'");
  }
  struct stat info;
  if (stat(path.c_str(), &info) != 0) {
    const int code = errno;
    const std::string detail = std::strerror(code);
    if (code == ENOENT || code == ENOTDIR) {
      return makeError(FileReadStatus::NotFound,
                       "stat(" + path + ") failed: " + detail);
    }
    return makeError(FileReadStatus::IoError,
                     "stat(" + path + ") failed: " + detail);
  }
  if ((info.st_mode & DG_PS4_FILE_S_IFREG) == 0) {
    return makeError(FileReadStatus::NotRegularFile,
                     "not a regular file: '" + path + "'");
  }
  std::FILE* file = std::fopen(path.c_str(), "rb");
  if (file == nullptr) {
    const int code = errno;
    const std::string detail = std::strerror(code);
    if (code == ENOENT || code == ENOTDIR) {
      return makeError(FileReadStatus::NotFound,
                       "fopen(" + path + ") failed: " + detail);
    }
    return makeError(FileReadStatus::IoError,
                     "fopen(" + path + ") failed: " + detail);
  }

  if (DG_PS4_FILE_SEEK(file, 0, SEEK_END) != 0) {
    std::fclose(file);
    return makeError(FileReadStatus::IoError,
                     "seek failed for '" + path + "'");
  }
  const long long size = static_cast<long long>(DG_PS4_FILE_TELL(file));
  if (size < 0) {
    std::fclose(file);
    return makeError(FileReadStatus::IoError,
                     "tell failed for '" + path + "'");
  }
  if (static_cast<unsigned long long>(size) >
      static_cast<unsigned long long>(maxBytes)) {
    std::fclose(file);
    return makeError(FileReadStatus::TooLarge,
                     "file '" + path + "' exceeds the read limit");
  }
  if (DG_PS4_FILE_SEEK(file, 0, SEEK_SET) != 0) {
    std::fclose(file);
    return makeError(FileReadStatus::IoError,
                     "rewind failed for '" + path + "'");
  }

  FileReadResult result;
  result.status = FileReadStatus::Ok;
  result.bytes.resize(static_cast<std::size_t>(size));
  std::size_t offset = 0;
  while (offset < result.bytes.size()) {
    const std::size_t got =
        std::fread(result.bytes.data() + offset, 1,
                   result.bytes.size() - offset, file);
    if (got == 0) {
      std::fclose(file);
      return makeError(FileReadStatus::IoError,
                       "unexpected end of file while reading '" + path + "'");
    }
    offset += got;
  }
  std::fclose(file);
  return result;
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_PS4_SDK

#endif  // DG_PLATFORM_PS4
