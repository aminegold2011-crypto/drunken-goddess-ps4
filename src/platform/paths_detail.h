// Internal per-target filesystem/location hooks implemented by paths_<target>.cpp.
#pragma once

#include <string>

namespace dg::platform::detail {

std::string platformExecutablePath();
std::string platformCurrentWorkingDirectory();
std::string platformHomeDirectory();
std::string platformTempDirectory();
std::string platformEnvironmentVariable(const char* name);
std::string platformDefaultSaveRoot(const std::string& appName);
std::string platformDefaultCacheRoot(const std::string& appName);
bool platformCreateDirectories(const std::string& path, std::string* error);
bool platformDirectoryExists(const std::string& path);
bool platformFileExists(const std::string& path);

}  // namespace dg::platform::detail
