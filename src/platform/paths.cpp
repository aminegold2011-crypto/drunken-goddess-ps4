#include "platform/paths.h"

#include <vector>

#include "platform/paths_detail.h"

namespace dg::platform {
namespace {

bool isAsciiLetter(char c) {
  return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z');
}

bool isPathRoot(const std::string& normalized) {
  if (normalized == "/" || normalized == "//") return true;
  return normalized.size() == 3 && isAsciiLetter(normalized[0]) &&
         normalized[1] == ':' && normalized[2] == '/';
}

bool isTruthy(const std::string& value) {
  return value == "1" || value == "true" || value == "TRUE" || value == "yes" ||
         value == "YES" || value == "on" || value == "ON";
}

std::string resolveDirectory(const AppPathOptions& options, bool cache,
                             bool portable) {
  const std::string explicitDir =
      cache ? options.cacheOverride : options.saveOverride;
  if (!explicitDir.empty()) return normalizePath(explicitDir);

  const std::string envDir =
      environmentVariable(cache ? "DG_CACHE_DIR" : "DG_SAVE_DIR");
  if (!envDir.empty()) return normalizePath(envDir);

  if (portable) {
    return pathJoin(options.executableDirOverride, cache ? "cache" : "save");
  }
  if (cache) return detail::platformDefaultCacheRoot(options.appName);
  return detail::platformDefaultSaveRoot(options.appName);
}

}  // namespace

std::string normalizePath(std::string_view path) {
  if (path.empty()) return std::string();

  std::string s(path);
  for (char& ch : s) {
    if (ch == '\\') ch = '/';
  }

  std::string prefix;
  bool absolute = false;
  std::size_t i = 0;

  // Windows drive prefix: treat "C:" as the rooted "C:/" form.
  if (s.size() >= 2 && isAsciiLetter(s[0]) && s[1] == ':') {
    prefix.push_back(s[0]);
    prefix.push_back(':');
    prefix.push_back('/');
    absolute = true;
    i = 2;
    if (i < s.size() && s[i] == '/') ++i;
  } else if (!s.empty() && s[0] == '/') {
    if (s.size() >= 3 && s[1] == '/' && s[2] != '/') {
      // UNC prefix "//server/...".  Three or more leading slashes collapse to
      // a single POSIX root, and "//" alone is treated as root.
      prefix = "//";
      i = 2;
    } else {
      prefix = "/";
      i = 1;
      while (i < s.size() && s[i] == '/') ++i;
    }
    absolute = true;
  }

  std::vector<std::string_view> parts;
  while (i <= s.size()) {
    std::size_t j = s.find('/', i);
    if (j == std::string::npos) j = s.size();
    const std::string_view component(s.data() + i, j - i);
    if (!component.empty() && component != ".") {
      if (component == "..") {
        if (!parts.empty() && parts.back() != "..") {
          parts.pop_back();
        } else if (!absolute) {
          parts.push_back(component);
        }
      } else {
        parts.push_back(component);
      }
    }
    if (j == s.size()) break;
    i = j + 1;
  }

  if (prefix.empty() && parts.empty()) return ".";
  if (prefix == "//" && parts.empty()) return "//";

  std::string out = prefix;
  for (std::size_t k = 0; k < parts.size(); ++k) {
    if (!out.empty() && out.back() != '/') out.push_back('/');
    out.append(parts[k].data(), parts[k].size());
  }
  if (out.empty()) out = absolute ? "/" : ".";
  return out;
}

bool pathIsAbsolute(std::string_view path) {
  std::string norm = normalizePath(path);
  if (norm.empty()) return false;
  if (norm[0] == '/') return true;
  return norm.size() >= 3 && isAsciiLetter(norm[0]) && norm[1] == ':' &&
         norm[2] == '/';
}

std::string pathJoin(std::string_view base, std::string_view child) {
  if (child.empty()) return normalizePath(base);
  if (base.empty() || pathIsAbsolute(child)) return normalizePath(child);

  const std::string b = normalizePath(base);
  const std::string c = normalizePath(child);
  if (b.empty() || b == ".") return c;
  if (c.empty() || c == ".") return b;
  if (isPathRoot(b)) return b + c;
  return b + "/" + c;
}

std::string pathDirname(std::string_view path) {
  const std::string norm = normalizePath(path);
  if (norm.empty() || norm == ".") return ".";
  if (isPathRoot(norm)) return norm;

  const std::size_t pos = norm.find_last_of('/');
  if (pos == std::string::npos) return ".";
  if (pos == 0) return "/";
  if (pos == 2 && isAsciiLetter(norm[0]) && norm[1] == ':' && norm[2] == '/') {
    return norm.substr(0, 3);
  }
  return norm.substr(0, pos);
}

std::string pathBasename(std::string_view path) {
  const std::string norm = normalizePath(path);
  if (norm.empty() || norm == "." || isPathRoot(norm)) return std::string();
  const std::size_t pos = norm.find_last_of('/');
  if (pos == std::string::npos) return norm;
  return norm.substr(pos + 1);
}

std::string pathExtension(std::string_view path) {
  const std::string base = pathBasename(path);
  const std::size_t pos = base.rfind('.');
  if (pos == std::string::npos || pos == 0 || pos + 1 >= base.size()) {
    return std::string();
  }
  return base.substr(pos);
}

bool fileExists(const std::string& path) {
  if (path.empty()) return false;
  return detail::platformFileExists(normalizePath(path));
}

bool directoryExists(const std::string& path) {
  if (path.empty()) return false;
  return detail::platformDirectoryExists(normalizePath(path));
}

bool createDirectories(const std::string& path, std::string* error) {
  if (error != nullptr) error->clear();
  if (path.empty()) {
    if (error != nullptr) *error = "createDirectories: empty path";
    return false;
  }
  return detail::platformCreateDirectories(normalizePath(path), error);
}

std::string currentWorkingDirectory() {
  return normalizePath(detail::platformCurrentWorkingDirectory());
}

std::string executablePath() {
  return normalizePath(detail::platformExecutablePath());
}

std::string executableDirectory() {
  const std::string exe = executablePath();
  if (exe.empty()) return currentWorkingDirectory();
  return pathDirname(exe);
}

std::string homeDirectory() {
  return normalizePath(detail::platformHomeDirectory());
}

std::string tempDirectory() {
  return normalizePath(detail::platformTempDirectory());
}

std::string environmentVariable(const char* name) {
  if (name == nullptr || *name == '\0') return std::string();
  return detail::platformEnvironmentVariable(name);
}

AppPaths resolveAppPaths(const AppPathOptions& options) {
  AppPathOptions opts = options;
  if (opts.appName.empty()) opts.appName = "DrunkenGoddessReflux";

  AppPaths paths;
  paths.executablePath = executablePath();
  if (!opts.executableDirOverride.empty()) {
    opts.executableDirOverride = normalizePath(opts.executableDirOverride);
    paths.executableDir = opts.executableDirOverride;
  } else {
    paths.executableDir = executableDirectory();
    opts.executableDirOverride = paths.executableDir;
  }

  paths.portable = opts.portable || isTruthy(environmentVariable("DG_PORTABLE"));
  paths.saveDir = resolveDirectory(opts, /*cache=*/false, paths.portable);
  paths.cacheDir = resolveDirectory(opts, /*cache=*/true, paths.portable);
  paths.logDir = pathJoin(paths.cacheDir, "logs");
  if (paths.saveDir.empty()) paths.saveDir = ".";
  if (paths.cacheDir.empty()) paths.cacheDir = ".";
  if (paths.logDir.empty()) paths.logDir = ".";
  paths.tempDir = tempDirectory();
  return paths;
}

bool ensureAppDirectories(const AppPaths& paths, std::string* error) {
  if (error != nullptr) error->clear();
  const std::string* dirs[] = {&paths.saveDir, &paths.cacheDir, &paths.logDir};
  for (const std::string* dir : dirs) {
    if (dir->empty()) continue;
    std::string err;
    if (!createDirectories(*dir, &err)) {
      if (error != nullptr) *error = err;
      return false;
    }
  }
  return true;
}

}  // namespace dg::platform
