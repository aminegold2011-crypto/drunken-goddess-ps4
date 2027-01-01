#include "platform/paths_detail.h"

#if DG_PLATFORM_WINDOWS

#include <string>
#include <vector>

#include "platform/paths.h"
#include "platform/win32_util.h"

namespace dg::platform::detail {
namespace {

std::wstring queryEnvironmentW(const wchar_t* name) {
  if (name == nullptr || *name == L'\0') return std::wstring();
  const DWORD needed = GetEnvironmentVariableW(name, nullptr, 0);
  if (needed == 0) return std::wstring();
  std::vector<wchar_t> buffer(static_cast<std::size_t>(needed));
  const DWORD written = GetEnvironmentVariableW(name, buffer.data(), needed);
  if (written == 0 || written >= needed) return std::wstring();
  return std::wstring(buffer.data(), written);
}

std::wstring queryModuleFileNameW() {
  std::vector<wchar_t> buffer(MAX_PATH);
  while (true) {
    const DWORD written = GetModuleFileNameW(
        nullptr, buffer.data(), static_cast<DWORD>(buffer.size()));
    if (written == 0) return std::wstring();
    if (written < buffer.size()) {
      return std::wstring(buffer.data(), written);
    }
    if (buffer.size() >= 32768) {
      return std::wstring(buffer.data(), written);
    }
    buffer.resize(buffer.size() * 2);
  }
}

std::wstring queryCurrentDirectoryW() {
  std::vector<wchar_t> buffer(MAX_PATH);
  while (true) {
    const DWORD written =
        GetCurrentDirectoryW(static_cast<DWORD>(buffer.size()), buffer.data());
    if (written == 0) return std::wstring();
    if (written < buffer.size()) {
      return std::wstring(buffer.data(), written);
    }
    buffer.resize(static_cast<std::size_t>(written) + 1);
  }
}

bool createDirectoryRecursiveW(const std::wstring& directory,
                               std::string* error) {
  if (directory.empty()) return true;

  const DWORD attributes = GetFileAttributesW(directory.c_str());
  if (attributes != INVALID_FILE_ATTRIBUTES) {
    if ((attributes & FILE_ATTRIBUTE_DIRECTORY) != 0) return true;
    if (error != nullptr) {
      *error = "path exists and is not a directory: " +
               wideToUtf8(directory);
    }
    return false;
  }

  if (directory.size() > 1) {
    const std::size_t slash = directory.find_last_of(L"\\/");
    if (slash != std::wstring::npos && slash > 0) {
      const std::wstring parent = directory.substr(0, slash);
      const bool isDriveRoot = parent.size() == 2 && parent[1] == L':';
      const bool isUncPrefix = parent.size() == 2 && parent[0] == L'\\' &&
                               parent[1] == L'\\';
      if (!isDriveRoot && !isUncPrefix) {
        if (!createDirectoryRecursiveW(parent, error)) return false;
      }
    }
  }

  if (!CreateDirectoryW(directory.c_str(), nullptr)) {
    const DWORD code = GetLastError();
    if (code == ERROR_ALREADY_EXISTS) {
      const DWORD now = GetFileAttributesW(directory.c_str());
      if (now != INVALID_FILE_ATTRIBUTES &&
          (now & FILE_ATTRIBUTE_DIRECTORY) != 0) {
        return true;
      }
    }
    if (error != nullptr) {
      *error = "CreateDirectoryW failed for '" + wideToUtf8(directory) +
               "': " + windowsErrorString(static_cast<unsigned long>(code));
    }
    return false;
  }
  return true;
}

std::string appDataLocalRoot() {
  const std::wstring localAppData = queryEnvironmentW(L"LOCALAPPDATA");
  if (!localAppData.empty()) return wideToUtf8(localAppData);
  return pathJoin(platformHomeDirectory(), "AppData/Local");
}

}  // namespace

std::string platformExecutablePath() {
  const std::wstring path = queryModuleFileNameW();
  if (path.empty()) return std::string();
  return wideToUtf8(path);
}

std::string platformCurrentWorkingDirectory() {
  const std::wstring path = queryCurrentDirectoryW();
  if (path.empty()) return ".";
  return wideToUtf8(path);
}

std::string platformHomeDirectory() {
  std::wstring value = queryEnvironmentW(L"USERPROFILE");
  if (value.empty()) value = queryEnvironmentW(L"HOME");
  if (value.empty()) return ".";
  return wideToUtf8(value);
}

std::string platformTempDirectory() {
  std::wstring value = queryEnvironmentW(L"TEMP");
  if (value.empty()) value = queryEnvironmentW(L"TMP");
  if (value.empty()) {
    return pathJoin(platformHomeDirectory(), "AppData/Local/Temp");
  }
  return wideToUtf8(value);
}

std::string platformEnvironmentVariable(const char* name) {
  if (name == nullptr || *name == '\0') return std::string();
  const std::wstring wideName = utf8ToWide(name);
  const std::wstring value = queryEnvironmentW(wideName.c_str());
  if (value.empty()) return std::string();
  return wideToUtf8(value);
}

std::string platformDefaultSaveRoot(const std::string& appName) {
  const std::string base = appDataLocalRoot();
  return pathJoin(pathJoin(base, appName), "save");
}

std::string platformDefaultCacheRoot(const std::string& appName) {
  const std::string base = appDataLocalRoot();
  return pathJoin(pathJoin(base, appName), "cache");
}

bool platformDirectoryExists(const std::string& path) {
  if (path.empty()) return false;
  const DWORD attributes =
      GetFileAttributesW(windowsPathFromUtf8(path).c_str());
  return attributes != INVALID_FILE_ATTRIBUTES &&
         (attributes & FILE_ATTRIBUTE_DIRECTORY) != 0;
}

bool platformFileExists(const std::string& path) {
  if (path.empty()) return false;
  const DWORD attributes =
      GetFileAttributesW(windowsPathFromUtf8(path).c_str());
  return attributes != INVALID_FILE_ATTRIBUTES &&
         (attributes & FILE_ATTRIBUTE_DIRECTORY) == 0;
}

bool platformCreateDirectories(const std::string& path, std::string* error) {
  if (error != nullptr) error->clear();
  if (path.empty()) return true;
  return createDirectoryRecursiveW(windowsPathFromUtf8(path), error);
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_WINDOWS
