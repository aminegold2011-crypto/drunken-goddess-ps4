// Internal Win32 helpers shared by the *_win32.cpp translation units.
#pragma once

#if DG_PLATFORM_WINDOWS

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#include <windows.h>

#include <string>

namespace dg::platform::detail {

inline std::wstring utf8ToWide(const std::string& text) {
  if (text.empty()) return std::wstring();
  const int size = MultiByteToWideChar(CP_UTF8, 0, text.data(),
                                       static_cast<int>(text.size()), nullptr, 0);
  if (size <= 0) return std::wstring();
  std::wstring out(static_cast<std::size_t>(size), L'\0');
  MultiByteToWideChar(CP_UTF8, 0, text.data(), static_cast<int>(text.size()),
                      &out[0], size);
  return out;
}

inline std::string wideToUtf8(const std::wstring& text) {
  if (text.empty()) return std::string();
  const int size = WideCharToMultiByte(CP_UTF8, 0, text.data(),
                                       static_cast<int>(text.size()), nullptr, 0,
                                       nullptr, nullptr);
  if (size <= 0) return std::string();
  std::string out(static_cast<std::size_t>(size), '\0');
  WideCharToMultiByte(CP_UTF8, 0, text.data(), static_cast<int>(text.size()),
                      &out[0], size, nullptr, nullptr);
  return out;
}

// Converts a forward-slash UTF-8 path into the wide backslash form expected by
// Win32 file APIs.
inline std::wstring windowsPathFromUtf8(const std::string& path) {
  std::wstring wide = utf8ToWide(path);
  for (auto& ch : wide) {
    if (ch == L'/') ch = L'\\';
  }
  return wide;
}

inline std::string trimWhitespace(std::string text) {
  while (!text.empty() &&
         (text.back() == '\r' || text.back() == '\n' || text.back() == ' ')) {
    text.pop_back();
  }
  return text;
}

inline std::string windowsErrorString(unsigned long code) {
  wchar_t* buffer = nullptr;
  const unsigned long flags = FORMAT_MESSAGE_ALLOCATE_BUFFER |
                              FORMAT_MESSAGE_FROM_SYSTEM |
                              FORMAT_MESSAGE_IGNORE_INSERTS;
  const unsigned long len = FormatMessageW(
      flags, nullptr, code, MAKELANGID(LANG_NEUTRAL, SUBLANG_DEFAULT),
      reinterpret_cast<LPWSTR>(&buffer), 0, nullptr);
  std::string message;
  if (len != 0 && buffer != nullptr) {
    message = trimWhitespace(wideToUtf8(std::wstring(buffer, len)));
  }
  if (buffer != nullptr) LocalFree(buffer);
  if (message.empty()) {
    message = "Win32 error " + std::to_string(code);
  }
  return message;
}

inline std::string lastWindowsErrorString() {
  return windowsErrorString(static_cast<unsigned long>(GetLastError()));
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_WINDOWS
