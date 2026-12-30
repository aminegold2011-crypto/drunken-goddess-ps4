// PS4 Vulkan backend (ps4-kit / Mesa RADV + VideoOut WSI, milestone M3).
//
// The planned implementation is milestone M3 in docs/ps4/renderer_plan.md:
// the same GLSL 450 shaders compiled to SPIR-V, a swapchain over
// ps4_vk_wsi, and the textured triangle / UI quad pipelines. Building Mesa
// RADV for PS4 needs a Linux/WSL2 host with clang 21 and the ps4-kit sysroot,
// which is not part of this Windows host prototype build. Until that backend
// is compiled in, the factory returns nullptr so callers report the missing
// build configuration instead of pretending to render.
#include "renderer.h"

namespace dg {
namespace render {

IRenderer* create_ps4_vulkan_renderer() { return nullptr; }

}  // namespace render
}  // namespace dg
