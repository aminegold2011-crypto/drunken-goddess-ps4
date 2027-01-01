#include "platform/platform.h"

#include "platform/platform_detail.h"

namespace dg::platform {
namespace {
bool g_initialized = false;
}  // namespace

bool initialize(std::string* error) {
  if (error != nullptr) error->clear();
  if (g_initialized) return true;
  if (!detail::platformInitialize(error)) return false;
  g_initialized = true;
  return true;
}

void shutdown() noexcept {
  if (!g_initialized) return;
  detail::platformShutdown();
  g_initialized = false;
}

bool isInitialized() noexcept { return g_initialized; }

}  // namespace dg::platform
