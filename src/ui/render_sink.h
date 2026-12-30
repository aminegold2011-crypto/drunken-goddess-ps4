// Minimal 2D draw sink consumed by the UI text renderer.
//
// This is the seam between src/ui/ and the renderer task d04
// (src/render/renderer.h). The surface is intentionally the exact subset of
// renderer primitives text needs:
//   - single-channel (coverage/alpha) textures that are sampled as white with
//     source alpha, clamp-to-edge filtering
//   - textured screen-space quads with a straight-alpha RGBA tint, drawn with
//     source-over alpha blending in pixel coordinates (origin top-left, y down)
// The d04 adapter (src/ui/d04_render_sink.*) implements this interface on top
// of the d04 renderer API; the host software sink in src/ui/software_quad_sink.*
// is used for host tests and the sample image until/alongside d04.
#pragma once

#include <cstdint>

namespace dg::ui {

using TextureId = uint32_t;
constexpr TextureId kInvalidTexture = 0;

// Screen-space textured quad. (x,y) is the top-left corner in framebuffer
// pixels; (u0,v0)-(u1,v1) are normalized texture coordinates with v down.
// `rgba` is 0xRRGGBBAA (straight alpha) multiplied with the texture coverage.
struct TextQuad {
    float x = 0.0f;
    float y = 0.0f;
    float w = 0.0f;
    float h = 0.0f;
    float u0 = 0.0f;
    float v0 = 0.0f;
    float u1 = 0.0f;
    float v1 = 0.0f;
    uint32_t rgba = 0xFFFFFFFFu;
    TextureId texture = kInvalidTexture;
    // True when `texture` was created with create_rgba_texture() (full color
    // straight-alpha RGBA8, bilinear/clamp sampling). Alpha coverage textures
    // created with create_alpha_texture() keep this false.
    bool rgba_texture = false;
};

class RenderSink {
public:
    virtual ~RenderSink() = default;

    // Creates an 8-bit alpha (coverage) texture initialized with `alpha`
    // (width*height bytes, row-major). Returns kInvalidTexture on failure.
    virtual TextureId create_alpha_texture(uint32_t width, uint32_t height,
                                           const uint8_t* alpha) = 0;

    // Replaces the full contents of an existing alpha texture.
    virtual void update_alpha_texture(TextureId id, uint32_t width, uint32_t height,
                                      const uint8_t* alpha) = 0;

    // Optional full-color RGBA8 texture support (straight alpha, row-major,
    // width*height*4 bytes) used by the real-asset UI renderer. Sinks that do
    // not implement it return kInvalidTexture; callers must not fall back to
    // placeholders. Default implementations keep existing adapters (d04/GNM)
    // compiling; real PS4 GNM RGBA support is tracked by p22.
    virtual TextureId create_rgba_texture(uint32_t /*width*/, uint32_t /*height*/,
                                          const uint8_t* /*rgba*/)
    {
        return kInvalidTexture;
    }

    virtual void update_rgba_texture(TextureId /*id*/, uint32_t /*width*/,
                                     uint32_t /*height*/, const uint8_t* /*rgba*/)
    {
    }

    virtual void destroy_texture(TextureId id) = 0;

    // Draws one textured quad with source-over blending.
    virtual void draw_textured_quad(const TextQuad& quad) = 0;
};

}  // namespace dg::ui
