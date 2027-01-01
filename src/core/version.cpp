#include "core/version.h"

namespace dg::core {

std::string format_version(const Version& value) {
  return std::to_string(value.major) + "." + std::to_string(value.minor) + "." +
         std::to_string(value.patch);
}

std::optional<Version> parse_version(std::string_view text) noexcept {
  Version parsed;
  int* const components[3] = {&parsed.major, &parsed.minor, &parsed.patch};
  std::size_t pos = 0;
  for (int i = 0; i < 3; ++i) {
    const std::size_t start = pos;
    int value = 0;
    while (pos < text.size() && text[pos] >= '0' && text[pos] <= '9') {
      if (value > 99999999) {
        return std::nullopt;  // Keep component value well inside int range.
      }
      value = value * 10 + (text[pos] - '0');
      ++pos;
    }
    if (pos == start) {
      return std::nullopt;
    }
    *components[i] = value;
    if (i < 2) {
      if (pos >= text.size() || text[pos] != '.') {
        return std::nullopt;
      }
      ++pos;
    }
  }
  if (pos != text.size()) {
    return std::nullopt;
  }
  return parsed;
}

std::string version_string() {
  return format_version(version());
}

std::string platform_name() {
#if defined(DG_TARGET_PS4) || defined(__ORBIS__) || defined(__PS4__)
  return "ps4";
#elif defined(_WIN32)
  return "windows";
#elif defined(__linux__)
  return "linux";
#elif defined(__APPLE__)
  return "macos";
#else
  return "unknown";
#endif
}

std::string compiler_name() {
#if defined(__clang__)
  return "clang";
#elif defined(_MSC_VER)
  return "msvc";
#elif defined(__GNUC__)
  return "gcc";
#else
  return "unknown";
#endif
}

std::string compiler_version() {
#if defined(__clang__)
  return std::to_string(__clang_major__) + "." + std::to_string(__clang_minor__) + "." +
         std::to_string(__clang_patchlevel__);
#elif defined(_MSC_VER)
  return std::to_string(_MSC_VER / 100) + "." + std::to_string(_MSC_VER % 100);
#elif defined(__GNUC__)
  return std::to_string(__GNUC__) + "." + std::to_string(__GNUC_MINOR__) + "." +
         std::to_string(__GNUC_PATCHLEVEL__);
#else
  return "0.0.0";
#endif
}

long cpp_standard_value() noexcept {
#if defined(_MSVC_LANG)
  return static_cast<long>(_MSVC_LANG);
#else
  return static_cast<long>(__cplusplus);
#endif
}

std::string cpp_standard_name() {
  const long value = cpp_standard_value();
  if (value >= 202302L) {
    return "c++23";
  }
  if (value >= 202002L) {
    return "c++20";
  }
  if (value >= 201703L) {
    return "c++17";
  }
  return "c++unknown";
}

std::string build_summary() {
  return "drunken_goddess " + version_string() + " (" + platform_name() + ", " + compiler_name() +
         " " + compiler_version() + ", " + cpp_standard_name() + ")";
}

}  // namespace dg::core
