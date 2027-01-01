// Clean-room renderer abstraction for the Drunken Goddess PS4 port.
//
// This header is the contract between the game/render layer and whatever
// backend is active:
//   * Software  - host reference rasterizer in sw_renderer.cpp (always built
//                 on Windows/Linux CI; used for deterministic golden frames).
//   * Ps4Gnm    - PS4 direct GNM via OpenGNM + PSBC shader binaries
//                 (gnm_backend.cpp + gnm_videoout_ps4.cpp; PS4 build only).
//   * Ps4Vulkan - PS4 Vulkan via ps4-kit / Mesa RADV + VideoOut WSI (M3, see
//                 docs/ps4/renderer_plan.md; not implemented in this prototype).
//
// Canonical conventions (all backends must honour these):
//   * Clip space is Vulkan NDC: x -1 (left) .. +1 (right),
//     y -1 (top) .. +1 (bottom), z 0 .. 1. The software backend and RADV
//     agree natively; the GNM backend flips the viewport Y (scale.y > 0).
//   * UI coordinates are pixels with origin at the top-left of the framebuffer.
//   * Texture UV (0,0) is the top-left texel, (1,1) the bottom-right.
//   * Colors are linear floats in 0..1; the prototype writes 8-bit UNORM
//     targets without an sRGB encode step (see renderer_plan.md section 6).
#pragma once

#include <cstddef>
#include <cstdint>

namespace dg {
namespace render {

constexpr uint32_t kDefaultWidth = 1920;
constexpr uint32_t kDefaultHeight = 1080;

enum class Backend : uint32_t {
    Software = 0,
    Ps4Gnm = 1,
    Ps4Vulkan = 2,
};

enum class Format : uint32_t {
    RGBA8Unorm = 0,
    RGBA8Srgb,
    BGRA8Unorm,
    BGRA8Srgb,
    BC1Rgba,
    BC3Rgba,
    BC7Rgba,
    RGBA16Float,
    D24S8,
};

struct Color {
    float r;
    float g;
    float b;
    float a;
};

// Pixel-space rectangle, origin top-left.
struct Rect {
    float x;
    float y;
    float w;
    float h;
};

struct InitDesc {
    uint32_t width;
    uint32_t height;
    bool vsync;
    const char* shader_dir;  // compiled .spv / .sb directory (PS4 backends)
    const char* asset_dir;   // optional runtime content root
};

struct TextureDesc {
    uint32_t width;
    uint32_t height;
    Format format;
    const void* pixels;    // nullptr => zero-filled; RGBA8 rows, top-left origin
    uint32_t row_pitch;    // bytes per row; 0 => width * 4
    const char* debug_name;
};

struct TextureHandle {
    uint32_t id;
    bool valid() const { return id != 0; }
};

// Canonical Vulkan-style clip space (y down), see file header.
struct TriangleVertex {
    float x, y, z, w;
    float u, v;
};

struct TriangleDraw {
    TriangleVertex vertices[3];
    TextureHandle texture;
};

struct UiQuadDraw {
    Rect rect;       // pixel-space, clipped to the framebuffer
    Color color;     // vertex color multiplied by the texture sample
    TextureHandle texture;
    float u0, v0, u1, v1;
};

struct FrameStats {
    uint64_t frame_index;
    uint64_t frames_presented;
    uint64_t triangles_drawn;
    uint64_t ui_quads_drawn;
    uint64_t flips_skipped;
};

struct Capabilities {
    const char* backend_name;
    const char* shader_model;
    const char* color_space;
    uint32_t max_texture_size;
    bool vsync_control;
    bool software_raster;
    bool supports_readback;
};

class IRenderer {
public:
    virtual ~IRenderer() {}
    virtual Backend backend() const = 0;
    virtual const Capabilities& caps() const = 0;
    virtual bool init(const InitDesc& desc, char* err, size_t err_size) = 0;
    virtual void shutdown() = 0;
    virtual TextureHandle create_texture(const TextureDesc& desc) = 0;
    virtual void destroy_texture(TextureHandle handle) = 0;
    virtual bool begin_frame() = 0;
    virtual void set_viewport(uint32_t x, uint32_t y, uint32_t width, uint32_t height) = 0;
    virtual void clear(Color color) = 0;
    virtual void draw_triangle(const TriangleDraw& draw) = 0;
    virtual void draw_ui_quad(const UiQuadDraw& draw) = 0;
    virtual bool end_frame() = 0;
    virtual bool wait_frame(uint32_t timeout_us) = 0;
    virtual bool readback_rgba8(uint8_t* dst, size_t dst_size, uint32_t* out_w, uint32_t* out_h) = 0;
    virtual const FrameStats& stats() const = 0;
};

IRenderer* create_software_renderer();
IRenderer* create_ps4_gnm_renderer();
IRenderer* create_ps4_vulkan_renderer();
void destroy_renderer(IRenderer* renderer);

inline const char* backend_name(Backend backend) {
    switch (backend) {
    case Backend::Software: return "software";
    case Backend::Ps4Gnm: return "ps4-gnm";
    case Backend::Ps4Vulkan: return "ps4-vulkan";
    }
    return "unknown";
}

inline const char* format_name(Format format) {
    switch (format) {
    case Format::RGBA8Unorm: return "RGBA8_UNORM";
    case Format::RGBA8Srgb: return "RGBA8_SRGB";
    case Format::BGRA8Unorm: return "BGRA8_UNORM";
    case Format::BGRA8Srgb: return "BGRA8_SRGB";
    case Format::BC1Rgba: return "BC1_RGBA";
    case Format::BC3Rgba: return "BC3_RGBA";
    case Format::BC7Rgba: return "BC7_RGBA";
    case Format::RGBA16Float: return "RGBA16_FLOAT";
    case Format::D24S8: return "D24S8";
    }
    return "unknown";
}

// Tightly packed row bytes for uncompressed RGBA8/BGRA8 formats; 0 otherwise.
inline uint32_t format_tight_row_bytes(Format format, uint32_t width) {
    switch (format) {
    case Format::RGBA8Unorm:
    case Format::RGBA8Srgb:
    case Format::BGRA8Unorm:
    case Format::BGRA8Srgb:
        return width * 4u;
    default:
        return 0u;
    }
}

inline void destroy_renderer(IRenderer* renderer) { delete renderer; }

}  // namespace render
}  // namespace dg
