#pragma once

#include <optional>
#include <string>
#include <string_view>

// Defaults keep the headers usable in standalone tooling/IDE parsing; CMake
// passes the real values from project(drunken_goddess VERSION ...).
#ifndef DG_VERSION_MAJOR
#define DG_VERSION_MAJOR 0
#endif
#ifndef DG_VERSION_MINOR
#define DG_VERSION_MINOR 1
#endif
#ifndef DG_VERSION_PATCH
#define DG_VERSION_PATCH 0
#endif
#ifndef DG_VERSION_STRING
#define DG_VERSION_STRING "0.1.0"
#endif

namespace dg::core {

struct Version {
  int major = 0;
  int minor = 0;
  int patch = 0;
};

constexpr bool operator==(const Version& lhs, const Version& rhs) noexcept {
  return lhs.major == rhs.major && lhs.minor == rhs.minor && lhs.patch == rhs.patch;
}

constexpr bool operator!=(const Version& lhs, const Version& rhs) noexcept {
  return !(lhs == rhs);
}

constexpr Version version() noexcept {
  return Version{DG_VERSION_MAJOR, DG_VERSION_MINOR, DG_VERSION_PATCH};
}

// "major.minor.patch"
std::string format_version(const Version& value);
// Strict "major.minor.patch" parser; rejects whitespace, signs and extra parts.
std::optional<Version> parse_version(std::string_view text) noexcept;

std::string version_string();
// "ps4", "windows", "linux", "macos" or "unknown".
std::string platform_name();
// "msvc", "clang", "gcc" or "unknown".
std::string compiler_name();
// Dotted compiler version, e.g. "19.44", "20.1.8", "14.2.0".
std::string compiler_version();
// Value of __cplusplus / _MSVC_LANG (e.g. 201703L or 202002L).
long cpp_standard_value() noexcept;
// "c++17", "c++20", "c++23" or "c++unknown".
std::string cpp_standard_name();
// Single-line banner: "drunken_goddess 0.1.0 (windows, msvc 19.44, c++20)".
std::string build_summary();

}  // namespace dg::core
