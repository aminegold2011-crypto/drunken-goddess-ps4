// PS4 Vulkan backend hook for dg::render.
//
// HOST BUILDS: ps4_vulkan_hooks.cpp returns nullptr, so Renderer::initialize()
// with BackendKind::Ps4Vulkan fails with a clear "not available in this host
// build" error.
//
// PS4 BUILDS: replace ps4_vulkan_hooks.cpp (or provide a strong definition of
// createPs4VulkanBackend() from a PS4 Vulkan translation unit) with a
// RenderBackend subclass mapping the neutral API onto Vulkan:
//
//   RenderBackend method   Vulkan mapping (PS4 Vulkan / vkd3d or RADV route)
//   ---------------------  --------------------------------------------------
//   initialize()           VkInstance/VkDevice + queue, VkSwapchainKHR (or
//                          offscreen VkImage), VkRenderPass with CLEAR +
//                          LOAD/STORE and RGBA8UNORM formats, descriptor pool.
//   capabilities()         supports_capture=true (offscreen/staging readback),
//                          supports_textures=true, supports_resize=true.
//   resize()               Recreate swapchain / offscreen images and views;
//                          called only between frames.
//   createPipeline()       Create VkPipeline with dynamic viewport + scissor,
//                          triangle list topology, blend state from BlendMode
//                          (SRC_ALPHA/ONE_MINUS_SRC_ALPHA, ONE/ONE_MINUS_SRC_ALPHA),
//                          sampler from FilterMode/WrapMode. Vertex input:
//                          float2 pos, float2 uv, float4 rgba (32-byte stride).
//   createTexture()        VkImage + VkDeviceMemory (linear/tiled) + VkImageView;
//                          upload via staging buffer; RGB8 expanded to RGBA8.
//   updateTexture()        Staging buffer + vkCmdCopyBufferToImage on the
//                          graphics queue with a barrier before next sample.
//   destroyTexture/Pipeline Destroy Vulkan objects and free handle table slots.
//   beginFrame()           Acquire image, begin VkCommandBuffer, begin render
//                          pass, record clear with clear_color, bind viewport.
//   endFrame()             End render pass, end command buffer, submit, present
//                          (or blit offscreen image for capture), fence/wait.
//   drawTriangles()        Validate handles/frame state, write transient
//                          vertices into a mapped per-frame buffer, bind
//                          pipeline/descriptor set, vkCmdDraw(count, 1, 0, 0).
//   captureFrame()         Copy current image to host-visible staging buffer
//                          and return tightly packed RGBA8 rows.
//   stats()                Fill RenderStats counters.
//
// Threading: backend calls are render-thread only; per-frame command buffers
// and staging buffers must be fenced before reuse (MAX_FRAMES_IN_FLIGHT).
// See docs/architecture/renderer.md for the full plan.
#pragma once

#include <memory>

#include "render/renderer.h"

namespace dg::render {

class RenderBackend;

// Returns nullptr in host builds (stub); PS4 Vulkan builds return a
// Vulkan-backed RenderBackend.
std::unique_ptr<RenderBackend> createPs4VulkanBackend();

}  // namespace dg::render
