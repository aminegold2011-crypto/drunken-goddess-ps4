// Reference host software implementation of ui::RenderSink.
//
// Used by the host tests and the sample screenshot renderer when the d04
// renderer backend is not linked. It is deliberately small: an RGBA8
// framebuffer, alpha textures and source-over textured quads plus PPM export.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "ui/render_sink.h"

namespace dg::ui {

class SoftwareQuadSink : public RenderSink {
public:
    SoftwareQuadSink(uint32_t width, uint32_t height, uint32_t clear_rgba = 0x101018FFu);

    uint32_t width() const { return width_; }
    uint32_t height() const { return height_; }

    void clear(uint32_t rgba);
    // Axis-aligned solid fill (demo panels/borders only; not part of RenderSink).
    void fill_rect(float x, float y, float w, float h, uint32_t rgba);

    TextureId create_alpha_texture(uint32_t width, uint32_t height,
                                   const uint8_t* alpha) override;
    void update_alpha_texture(TextureId id, uint32_t width, uint32_t height,
                              const uint8_t* alpha) override;
    TextureId create_rgba_texture(uint32_t width, uint32_t height,
                                  const uint8_t* rgba) override;
    TextureId create_texture(uint32_t width, uint32_t height, TexturePixelFormat format,
                             const uint8_t* pixels, std::size_t size) override;
    void update_rgba_texture(TextureId id, uint32_t width, uint32_t height,
                             const uint8_t* rgba) override;
    void destroy_texture(TextureId id) override;
    void draw_textured_quad(const TextQuad& quad) override;
    void draw_textured_quad_corners(const TexturedQuadCorners& quad) override;

    const std::vector<uint8_t>& pixels() const { return pixels_; }  // RGBA8
    uint64_t draw_calls() const { return draw_calls_; }
    uint32_t live_textures() const;

    bool write_ppm(const std::string& path) const;
    uint64_t fnv1a64() const;

    static uint64_t fnv1a64(const uint8_t* data, std::size_t size);

private:
    struct Texture {
        uint32_t width = 0;
        uint32_t height = 0;
        bool rgba = false;  // false: coverage (alpha8, white RGB), true: RGBA8
        std::vector<uint8_t> alpha;  // coverage bytes for alpha textures
        std::vector<uint8_t> pixels;  // RGBA8 straight-alpha texels
        bool alive = false;
    };

    void blend_pixel(uint32_t px, uint32_t py, uint32_t rgb, uint8_t alpha);
    void blend_rgba_pixel(uint32_t px, uint32_t py, uint8_t r, uint8_t g, uint8_t b,
                          uint8_t a);
    void draw_rgba_quad(const Texture& tex, const TextQuad& quad);
    void draw_affine_quad(const Texture& tex, const TexturedQuadCorners& quad);

    uint32_t width_ = 0;
    uint32_t height_ = 0;
    std::vector<uint8_t> pixels_;
    std::vector<Texture> textures_;
    uint64_t draw_calls_ = 0;
};

}  // namespace dg::ui
