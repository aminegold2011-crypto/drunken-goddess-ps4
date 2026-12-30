#include "platform/paths_detail.h"

#if DG_PLATFORM_LINUX

#include <cerrno>
#include <climits>
#include <cstdlib>
#include <cstring>
#include <pwd.h>
#include <string>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>
#include <vector>

#include "platform/paths.h"

namespace dg::platform::detail {
namespace {

std::string errnoMessage(int code) {
  const char* text = std::strerror(code);
  return text != nullptr ? std::string(text)
                         : "errno " + std::to_string(code);
}

std::string getenvString(const char* name) {
  if (name == nullptr || *name == '\0') return std::string();
  const char* value = std::getenv(name);
  return value != nullptr ? std::string(value) : std::string();
}

}  // namespace

std::string platformExecutablePath() {
  std::vector<char> buffer;
  buffer.resize(PATH_MAX > 0 ? static_cast<std::size_t>(PATH_MAX)
                             : 4096u);
  while (true) {
    const ssize_t length =
        readlink("/proc/self/exe", buffer.data(), buffer.size());
    if (length < 0) return std::string();
    if (static_cast<std::size_t>(length) < buffer.size()) {
      return std::string(buffer.data(), static_cast<std::size_t>(length));
    }
    buffer.resize(buffer.size() * 2);
  }
}

std::string platformCurrentWorkingDirectory() {
  std::vector<char> buffer(4096);
  while (true) {
    if (getcwd(buffer.data(), buffer.size()) != nullptr) {
      return std::string(buffer.data());
    }
    if (errno != ERANGE) return ".";
    buffer.resize(buffer.size() * 2);
  }
}

std::string platformHomeDirectory() {
  const std::string home = getenvString("HOME");
  if (!home.empty()) return home;
  const struct passwd* entry = getpwuid(getuid());
  if (entry != nullptr && entry->pw_dir != nullptr && *entry->pw_dir != '\0') {
    return std::string(entry->pw_dir);
  }
  return ".";
}

std::string platformTempDirectory() {
  const std::string tmp = getenvString("TMPDIR");
  return tmp.empty() ? std::string("/tmp") : tmp;
}

std::string platformEnvironmentVariable(const char* name) {
  return getenvString(name);
}

std::string platformDefaultSaveRoot(const std::string& appName) {
  std::string base = getenvString("XDG_DATA_HOME");
  if (base.empty() || base[0] != '/') {
    base = pathJoin(platformHomeDirectory(), ".local/share");
  }
  return pathJoin(pathJoin(base, appName), "save");
}

std::string platformDefaultCacheRoot(const std::string& appName) {
  std::string base = getenvString("XDG_CACHE_HOME");
  if (base.empty() || base[0] != '/') {
    base = pathJoin(platformHomeDirectory(), ".cache");
  }
  return pathJoin(pathJoin(base, appName), "cache");
}

bool platformDirectoryExists(const std::string& path) {
  if (path.empty()) return false;
  struct stat info;
  return stat(path.c_str(), &info) == 0 && S_ISDIR(info.st_mode);
}

bool platformFileExists(const std::string& path) {
  if (path.empty()) return false;
  struct stat info;
  return stat(path.c_str(), &info) == 0 && S_ISREG(info.st_mode);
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

      struct stat info;
      if (stat(current.c_str(), &info) == 0) {
        if (!S_ISDIR(info.st_mode)) {
          if (error != nullptr) {
            *error = "path exists and is not a directory: " + current;
          }
          return false;
        }
      } else if (mkdir(current.c_str(), 0755) != 0) {
        const int code = errno;
        if (code == EEXIST) {
          if (stat(current.c_str(), &info) != 0 || !S_ISDIR(info.st_mode)) {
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

#endif  // DG_PLATFORM_LINUX
