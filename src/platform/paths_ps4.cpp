#include "platform/paths_detail.h"

#if DG_PLATFORM_PS4

#include "platform/ps4_sdk.h"

#include <cstdlib>
#include <string>

#include "platform/paths.h"

#if DG_PLATFORM_PS4_SDK

#include <cstdint>

#include <orbis/libkernel.h>
#include <sys/stat.h>

namespace dg::platform::detail {
namespace {

bool kernelErrorIs(int32_t code, std::uint32_t expected) {
  return code < 0 && static_cast<std::uint32_t>(code) == expected;
}

std::string hex32(std::uint32_t value) {
  static const char kDigits[] = "0123456789ABCDEF";
  std::string text = "0x";
  for (int shift = 28; shift >= 0; shift -= 4) {
    text.push_back(kDigits[(value >> shift) & 0xFu]);
  }
  return text;
}

std::string describeKernelError(int32_t code) {
  std::string text = hex32(static_cast<std::uint32_t>(code));
  if (kernelErrorIs(code, ORBIS_KERNEL_ERROR_EPERM)) text += " (EPERM)";
  else if (kernelErrorIs(code, ORBIS_KERNEL_ERROR_ENOENT)) text += " (ENOENT)";
  else if (kernelErrorIs(code, ORBIS_KERNEL_ERROR_EIO)) text += " (EIO)";
  else if (kernelErrorIs(code, ORBIS_KERNEL_ERROR_EACCES)) text += " (EACCES)";
  else if (kernelErrorIs(code, ORBIS_KERNEL_ERROR_EEXIST)) text += " (EEXIST)";
  else if (kernelErrorIs(code, ORBIS_KERNEL_ERROR_ENOTDIR)) text += " (ENOTDIR)";
  else if (kernelErrorIs(code, ORBIS_KERNEL_ERROR_EISDIR)) text += " (EISDIR)";
  else if (kernelErrorIs(code, ORBIS_KERNEL_ERROR_EINVAL)) text += " (EINVAL)";
  else if (kernelErrorIs(code, ORBIS_KERNEL_ERROR_ENOSPC)) text += " (ENOSPC)";
  else if (kernelErrorIs(code, ORBIS_KERNEL_ERROR_EROFS)) text += " (EROFS)";
  else if (kernelErrorIs(code, ORBIS_KERNEL_ERROR_ENAMETOOLONG)) {
    text += " (ENAMETOOLONG)";
  } else if (kernelErrorIs(code, ORBIS_KERNEL_ERROR_ENOSYS)) {
    text += " (ENOSYS)";
  }
  return text;
}

bool statPath(const std::string& path, OrbisKernelStat* info) {
  return sceKernelStat(path.c_str(), info) == 0;
}

}  // namespace

// PS4 application paths (docs/ps4/runtime_constraints.md and c05):
//   - The loader mounts the packaged app at /app0 (eboot.bin is always
//     /app0/eboot.bin); there is no general /proc to query the real path.
//   - The persistent data partition is /data, temporary storage is /temp0
//     (provided by the app-content mounts; the paths are case-sensitive and
//     the kernel rejects relative paths).
//   - The PS4 kernel has no usable getcwd() (ENOSYS stub in OpenOrbis); use
//     "/" as the process root and require absolute paths for all file calls.
//   These locations are verified against public OpenOrbis/ps4-kit docs but
//   still need a hardware smoke test (see report s03).
std::string platformExecutablePath() { return "/app0/eboot.bin"; }

std::string platformCurrentWorkingDirectory() { return "/"; }

std::string platformHomeDirectory() { return "/data"; }

std::string platformTempDirectory() { return "/temp0"; }

std::string platformEnvironmentVariable(const char* name) {
  if (name == nullptr || *name == '\0') return std::string();
  const char* value = std::getenv(name);
  return value != nullptr ? std::string(value) : std::string();
}

std::string platformDefaultSaveRoot(const std::string& appName) {
  // Persistent data partition root for the application.  Callers append
  // their own layout (the DGRS persistence service adds "save/..." and
  // "config/..."), so the default must not add another "save" level (which
  // produced /data/<app>/save/save/... before task p27).
  return pathJoin("/data", appName);
}

std::string platformDefaultCacheRoot(const std::string& appName) {
  return pathJoin(pathJoin("/temp0", appName), "cache");
}

bool platformDirectoryExists(const std::string& path) {
  if (path.empty()) return false;
  OrbisKernelStat info{};
  return statPath(path, &info) && S_ISDIR(info.st_mode);
}

bool platformFileExists(const std::string& path) {
  if (path.empty()) return false;
  OrbisKernelStat info{};
  return statPath(path, &info) && S_ISREG(info.st_mode);
}

bool platformCreateDirectories(const std::string& path, std::string* error) {
  if (error != nullptr) error->clear();
  if (path.empty()) return true;
  if (path[0] != '/') {
    if (error != nullptr) {
      *error = "PS4 path must be absolute: '" + path + "'";
    }
    return false;
  }

  std::string current;
  std::size_t index = 1;
  current = "/";
  while (index < path.size()) {
    std::size_t slash = path.find('/', index);
    if (slash == std::string::npos) slash = path.size();
    const std::string component = path.substr(index, slash - index);
    if (!component.empty()) {
      if (current == "/") {
        current += component;
      } else {
        current += "/" + component;
      }

      OrbisKernelStat info{};
      if (statPath(current, &info)) {
        if (!S_ISDIR(info.st_mode)) {
          if (error != nullptr) {
            *error = "path exists and is not a directory: " + current;
          }
          return false;
        }
      } else {
        const int32_t rc =
            sceKernelMkdir(current.c_str(), static_cast<OrbisKernelMode>(0755));
        if (rc != 0) {
          if (kernelErrorIs(rc, ORBIS_KERNEL_ERROR_EEXIST)) {
            if (!statPath(current, &info) || !S_ISDIR(info.st_mode)) {
              if (error != nullptr) {
                *error = "path exists and is not a directory: " + current;
              }
              return false;
            }
          } else {
            if (error != nullptr) {
              *error = "sceKernelMkdir failed for '" + current +
                       "': " + describeKernelError(rc);
            }
            return false;
          }
        }
      }
    }
    if (slash == path.size()) break;
    index = slash + 1;
  }
  return true;
}

}  // namespace dg::platform::detail

#else  // !DG_PLATFORM_PS4_SDK: host compile-check fallback

#include <cerrno>
#include <cstring>
#include <sys/stat.h>
#include <sys/types.h>

#if defined(_WIN32)
#include <direct.h>
#define DG_PS4_FALLBACK_MKDIR(path) _mkdir(path)
#define DG_PS4_S_IFDIR _S_IFDIR
#define DG_PS4_S_IFREG _S_IFREG
#else
#include <unistd.h>
#define DG_PS4_FALLBACK_MKDIR(path) mkdir((path), 0755)
#define DG_PS4_S_IFDIR S_IFDIR
#define DG_PS4_S_IFREG S_IFREG
#endif

namespace dg::platform::detail {
namespace {

bool statIsDirectory(const std::string& path) {
  struct stat info;
  return stat(path.c_str(), &info) == 0 &&
         (info.st_mode & DG_PS4_S_IFDIR) != 0;
}

bool statIsFile(const std::string& path) {
  struct stat info;
  return stat(path.c_str(), &info) == 0 &&
         (info.st_mode & DG_PS4_S_IFREG) != 0;
}

std::string errnoMessage(int code) {
  const char* text = std::strerror(code);
  return text != nullptr ? std::string(text)
                         : "errno " + std::to_string(code);
}

}  // namespace

// Host compile-check fallback (DG_PLATFORM_PS4_SDK=0): same path constants as
// the OpenOrbis branch, but filesystem checks use the host libc so the PS4
// source files build without OpenOrbis headers.  Real PS4 builds use the
// sceKernel* branch above.

std::string platformExecutablePath() { return "/app0/eboot.bin"; }

std::string platformCurrentWorkingDirectory() { return "/"; }

std::string platformHomeDirectory() { return "/data"; }

std::string platformTempDirectory() { return "/temp0"; }

std::string platformEnvironmentVariable(const char* name) {
  if (name == nullptr || *name == '\0') return std::string();
  const char* value = std::getenv(name);
  return value != nullptr ? std::string(value) : std::string();
}

std::string platformDefaultSaveRoot(const std::string& appName) {
  // Same constant as the OpenOrbis branch: /data/<app>, without an extra
  // "save" component (task p27).
  return pathJoin("/data", appName);
}

std::string platformDefaultCacheRoot(const std::string& appName) {
  return pathJoin(pathJoin("/temp0", appName), "cache");
}

bool platformDirectoryExists(const std::string& path) {
  return !path.empty() && statIsDirectory(path);
}

bool platformFileExists(const std::string& path) {
  return !path.empty() && statIsFile(path);
}

bool platformCreateDirectories(const std::string& path, std::string* error) {
  if (error != nullptr) error->clear();
  if (path.empty()) return true;
  if (path[0] != '/') {
    if (error != nullptr) {
      *error = "PS4 path must be absolute: '" + path + "'";
    }
    return false;
  }

  std::string current = "/";
  std::size_t index = 1;
  while (index < path.size()) {
    std::size_t slash = path.find('/', index);
    if (slash == std::string::npos) slash = path.size();
    const std::string component = path.substr(index, slash - index);
    if (!component.empty()) {
      if (current == "/") {
        current += component;
      } else {
        current += "/" + component;
      }

      struct stat info;
      if (stat(current.c_str(), &info) == 0) {
        if ((info.st_mode & DG_PS4_S_IFDIR) == 0) {
          if (error != nullptr) {
            *error = "path exists and is not a directory: " + current;
          }
          return false;
        }
      } else if (DG_PS4_FALLBACK_MKDIR(current.c_str()) != 0) {
        const int code = errno;
        if (code == EEXIST) {
          if (stat(current.c_str(), &info) != 0 ||
              (info.st_mode & DG_PS4_S_IFDIR) == 0) {
            if (error != nullptr) {
              *error = "path exists and is not a directory: " + current;
            }
            return false;
          }
        } else {
          if (error != nullptr) {
            *error = "mkdir failed for '" + current + "': " +
                     errnoMessage(code);
          }
          return false;
        }
      }
    }
    if (slash == path.size()) break;
    index = slash + 1;
  }
  return true;
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_PS4_SDK

#endif  // DG_PLATFORM_PS4
