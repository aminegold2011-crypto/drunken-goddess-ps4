#include "platform/paths_detail.h"

#if DG_PLATFORM_PS4

#include <cerrno>
#include <cstdlib>
#include <cstring>
#include <string>
#include <sys/stat.h>
#include <sys/types.h>

#if defined(_WIN32)
// Host-only shim so the PS4 stub can be compile-checked with
// -DDG_PLATFORM_PS4=1 on a Windows development machine.
#include <direct.h>
#define DG_PS4_STUB_MKDIR(path) _mkdir(path)
#else
#include <unistd.h>
#define DG_PS4_STUB_MKDIR(path) mkdir((path), 0755)
#endif

#include "platform/paths.h"

namespace dg::platform::detail {
namespace {

bool statIsDirectory(const std::string& path) {
  struct stat info;
  return stat(path.c_str(), &info) == 0 &&
         (info.st_mode & S_IFDIR) != 0;
}

bool statIsFile(const std::string& path) {
  struct stat info;
  return stat(path.c_str(), &info) == 0 &&
         (info.st_mode & S_IFREG) != 0;
}

std::string errnoMessage(int code) {
  const char* text = std::strerror(code);
  return text != nullptr ? std::string(text)
                         : "errno " + std::to_string(code);
}

}  // namespace

// PS4 stub paths.  The directory layout is provisional and MUST be confirmed
// against OpenOrbis/ps4-kit runtime constraints (c03/c04/c05) before shipping.
//   - TODO(d02/PS4): confirm the executable path reported by the loader.
//   - TODO(d02/PS4): confirm writable persistent (/data/...) and temporary
//     (/temp0/...) mount points on the target firmware/loader.
std::string platformExecutablePath() { return "/app0/eboot.bin"; }

std::string platformCurrentWorkingDirectory() {
  // TODO(d02/PS4): replace with a real getcwd/PWD query once verified.
  return ".";
}

std::string platformHomeDirectory() { return "/data"; }

std::string platformTempDirectory() { return "/temp0"; }

std::string platformEnvironmentVariable(const char* name) {
  if (name == nullptr || *name == '\0') return std::string();
  const char* value = std::getenv(name);
  return value != nullptr ? std::string(value) : std::string();
}

std::string platformDefaultSaveRoot(const std::string& appName) {
  return pathJoin(pathJoin("/data", appName), "save");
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

  std::string current;
  std::size_t index = 0;
  if (path[0] == '/') {
    current = "/";
    index = 1;
  }

  while (index < path.size()) {
    std::size_t slash = path.find('/', index);
    if (slash == std::string::npos) slash = path.size();
    const std::string component = path.substr(index, slash - index);
    if (!component.empty()) {
      if (current.empty()) {
        current = component;
      } else if (current == "/") {
        current += component;
      } else {
        current += "/" + component;
      }
      if (!statIsDirectory(current)) {
        if (DG_PS4_STUB_MKDIR(current.c_str()) != 0 && errno != EEXIST) {
          if (error != nullptr) {
            *error = "mkdir failed for '" + current + "': " +
                     errnoMessage(errno);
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

#endif  // DG_PLATFORM_PS4
