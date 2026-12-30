#include "platform/fatal.h"

#include <atomic>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>

#include "platform/fatal_detail.h"

namespace dg::platform {
namespace {

std::atomic<FatalHandler> g_handler{nullptr};
std::atomic<void*> g_user_data{nullptr};

}  // namespace

void setFatalHandler(FatalHandler handler, void* userData) noexcept {
  g_user_data.store(userData, std::memory_order_release);
  g_handler.store(handler, std::memory_order_release);
}

void clearFatalHandler() noexcept {
  g_handler.store(nullptr, std::memory_order_release);
  g_user_data.store(nullptr, std::memory_order_release);
}

[[noreturn]] void fatalError(const std::string& message) {
  FatalHandler handler = g_handler.load(std::memory_order_acquire);
  if (handler != nullptr) {
    handler(message.c_str(), g_user_data.load(std::memory_order_acquire));
  } else {
    std::fprintf(stderr, "[FATAL] %s\n", message.c_str());
    std::fflush(stderr);
    detail::platformFatalReport(message.c_str());
  }
  std::abort();
}

[[noreturn]] void fatalErrorf(const char* format, ...) {
  char buffer[2048];
  if (format == nullptr) format = "(null format)";
  std::va_list args;
  va_start(args, format);
  const int written = std::vsnprintf(buffer, sizeof(buffer), format, args);
  va_end(args);
  buffer[sizeof(buffer) - 1] = '\0';
  (void)written;
  fatalError(std::string(buffer));
}

}  // namespace dg::platform
