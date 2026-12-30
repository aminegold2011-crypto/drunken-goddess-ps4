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

#include <cstddef>
#include <cstdint>

namespace dg::ui {

using TextureId = uint32_t;
constexpr TextureId kInvalidTexture = 0;

// Packed texel formats accepted by RenderSink::create_texture. Values match
// dg::render::TextureFormat so adapters can cast directly.
enum class TexturePixelFormat : uint32_t {
    RGBA8 = 0,
    RGB8 = 1,
    BGRA8 = 2,
    R8 = 3,
    BC1 = 4,
    BC3 = 5,
    BC7 = 6,
};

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
};

// Arbitrary textured quadrilateral for widgets under a rotated render
// transform (UMG RenderTransform Angle). Corners are in framebuffer pixels in
// clockwise order starting at the image's top-left texel; each corner carries
// its own normalized (u,v). `rgba`/`texture` are as in TextQuad.
struct TexturedQuadCorners {
    float x[4] = {0.0f, 0.0f, 0.0f, 0.0f};
    float y[4] = {0.0f, 0.0f, 0.0f, 0.0f};
    float u[4] = {0.0f, 0.0f, 0.0f, 0.0f};
    float v[4] = {0.0f, 0.0f, 0.0f, 0.0f};
    uint32_t rgba = 0xFFFFFFFFu;
    TextureId texture = kInvalidTexture;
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

    // Creates an 8-bit straight-alpha RGBA texture (width*height*4 bytes,
    // row-major, top-left origin). Used by the wave-5 real-asset UI renderer
    // for decoded dgpack brush textures. Sinks that only support coverage
    // textures (e.g. minimal test doubles) keep the default failure result.
    virtual TextureId create_rgba_texture(uint32_t width, uint32_t height,
                                          const uint8_t* rgba)
    {
        (void)width;
        (void)height;
        (void)rgba;
        return kInvalidTexture;
    }

    // Replaces the full contents of an existing RGBA texture.
    virtual void update_rgba_texture(TextureId id, uint32_t width, uint32_t height,
                                     const uint8_t* rgba)
    {
        (void)id;
        (void)width;
        (void)height;
        (void)rgba;
    }

    // Creates a texture from tightly packed top-mip data in `format` (`size`
    // bytes, ignoring any trailing mip chain). Sinks upload native formats
    // GPU-direct when they can (e.g. the d04/GNM path handles BGRA8, BC1, BC3
    // and BC7 without CPU conversion); the default implementation accepts
    // RGBA8 only and forwards to create_rgba_texture.
    virtual TextureId create_texture(uint32_t width, uint32_t height,
                                     TexturePixelFormat format, const uint8_t* pixels,
                                     std::size_t size)
    {
        if (format != TexturePixelFormat::RGBA8 || width == 0 || height == 0 || pixels == nullptr) {
            return kInvalidTexture;
        }
        const std::size_t required = static_cast<std::size_t>(width) * height * 4u;
        if (size < required) {
            return kInvalidTexture;
        }
        return create_rgba_texture(width, height, pixels);
    }

    virtual void destroy_texture(TextureId id) = 0;

    // Draws one textured quad with source-over blending.
    virtual void draw_textured_quad(const TextQuad& quad) = 0;

    // Draws an arbitrary (possibly rotated) textured quadrilateral with
    // source-over blending. Sinks that cannot rasterize arbitrary quads fall
    // back to the axis-aligned bounding box so unrotated corners stay exact.
    virtual void draw_textured_quad_corners(const TexturedQuadCorners& quad)
    {
        if (quad.texture == kInvalidTexture || (quad.rgba & 0xFFu) == 0) {
            return;
        }
        float min_x = quad.x[0], max_x = quad.x[0];
        float min_y = quad.y[0], max_y = quad.y[0];
        for (int i = 1; i < 4; ++i) {
            min_x = quad.x[i] < min_x ? quad.x[i] : min_x;
            max_x = quad.x[i] > max_x ? quad.x[i] : max_x;
            min_y = quad.y[i] < min_y ? quad.y[i] : min_y;
            max_y = quad.y[i] > max_y ? quad.y[i] : max_y;
        }
        TextQuad box;
        box.x = min_x;
        box.y = min_y;
        box.w = max_x - min_x;
        box.h = max_y - min_y;
        box.u0 = quad.u[0];
        box.v0 = quad.v[0];
        box.u1 = quad.u[2];
        box.v1 = quad.v[2];
        box.rgba = quad.rgba;
        box.texture = quad.texture;
        draw_textured_quad(box);
    }
};

}  // namespace dg::ui
