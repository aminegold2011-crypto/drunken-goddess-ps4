// Fatal error reporting hook.
//
// The default reporter writes "[FATAL] <message>" to stderr and calls the
// platform diagnostic hook (OutputDebugStringA on Windows, syslog/stderr on
// Linux, kernel log TODO on PS4), then aborts the process.  A custom handler
// replaces the default reporter; fatalError() still aborts after the handler
// returns, so handlers must not rely on returning to continue execution.
#pragma once

#include <string>

#include "platform/platform_config.h"

namespace dg::platform {

// Plain function pointer + opaque user data so reporting is safe to invoke from
// low-memory / already-locked contexts without allocation or locks.
using FatalHandler = void (*)(const char* message, void* userData);

void setFatalHandler(FatalHandler handler, void* userData = nullptr) noexcept;
void clearFatalHandler() noexcept;

// Reports message through the installed handler (or the default reporter) and
// terminates the process with std::abort().  Never returns.
[[noreturn]] void fatalError(const std::string& message);

// printf-style variant; output is truncated cleanly if it exceeds 2047 bytes.
[[noreturn]] void fatalErrorf(const char* format, ...);

}  // namespace dg::platform
