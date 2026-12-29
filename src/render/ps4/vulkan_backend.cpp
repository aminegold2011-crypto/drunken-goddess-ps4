// PS4 Vulkan (ps4-kit / Mesa RADV + VideoOut WSI) backend placeholder.
//
// The planned implementation is milestone M3 in docs/ps4/renderer_plan.md:
// the same GLSL 450 shaders compiled to SPIR-V, a swapchain over
// ps4_vk_wsi, and the textured triangle / UI quad pipelines. Building Mesa
// RADV for PS4 needs a Linux/WSL2 host with clang 21 and the ps4-kit sysroot,
// which was not available on this Windows agent; see the plan for the exact
// build commands. Until then this factory returns a renderer whose init()
// fails with a precise message so callers can report the backend state.
#include "renderer.h"

#include <cstdio>

namespace dg {
namespace render {
namespace {

class VulkanStubRenderer final : public IRenderer {
public:
    VulkanStubRenderer() {
        caps_.backend_name = "ps4-vulkan-radv (not implemented, milestone M3)";
        caps_.shader_model = "GLSL 450 -> SPIR-V (glslangValidator -V)";
        caps_.color_space = "R8G8B8A8_UNORM/B8G8R8A8_UNORM swapchain, sRGB views";
        caps_.max_texture_size = 0;
        caps_.vsync_control = true;
        caps_.software_raster = false;
        caps_.supports_readback = false;
        stats_ = {};
    }
    Backend backend() const override { return Backend::Ps4Vulkan; }
    const Capabilities& caps() const override { return caps_; }
    bool init(const InitDesc&, char* err, size_t err_size) override {
        std::snprintf(err, err_size,
                      "PS4 Vulkan (ps4-kit RADV) backend is milestone M3; build ps4-kit/Mesa on "
                      "Linux/WSL2 first (see docs/ps4/renderer_plan.md)");
        return false;
    }
    void shutdown() override {}
    TextureHandle create_texture(const TextureDesc&) override { return TextureHandle{0}; }
    void destroy_texture(TextureHandle) override {}
    bool begin_frame() override { return false; }
    void set_viewport(uint32_t, uint32_t, uint32_t, uint32_t) override {}
    void clear(Color) override {}
    void draw_triangle(const TriangleDraw&) override {}
    void draw_ui_quad(const UiQuadDraw&) override {}
    bool end_frame() override { return false; }
    bool wait_frame(uint32_t) override { return false; }
    bool readback_rgba8(uint8_t*, size_t, uint32_t*, uint32_t*) override { return false; }
    const FrameStats& stats() const override { return stats_; }

private:
    Capabilities caps_;
    FrameStats stats_;
};

}  // namespace

IRenderer* create_ps4_vulkan_renderer() { return new VulkanStubRenderer(); }

}  // namespace render
}  // namespace dg
