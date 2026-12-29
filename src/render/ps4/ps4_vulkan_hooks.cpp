#include "render/ps4/ps4_vulkan_hooks.h"

#include "render/backend.h"

namespace dg::render {

std::unique_ptr<RenderBackend> createPs4VulkanBackend() {
  // TODO(ps4-vulkan): Return std::make_unique<Ps4VulkanBackend>() when the PS4
  // Vulkan backend translation unit is linked. See ps4_vulkan_hooks.h and
  // docs/architecture/renderer.md for the required mapping.
  return nullptr;
}

}  // namespace dg::render
