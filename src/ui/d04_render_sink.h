// Adapter from the d05 RenderSink seam to the d04 renderer (dg::render::Renderer).
//
// Requires the d04 renderer sources (src/render/renderer.h, target dg_render).
// The adapter is compiled into dg_ui when DG_UI_HAVE_D04_RENDERER is defined by
// CMake (see src/ui/CMakeLists.txt).
//
// Mapping notes:
//  - d04 has no single-channel alpha texture format, so 8-bit coverage pages
//    are expanded to RGBA8 (255,255,255,coverage). Quads carry the straight
//    alpha tint; d04 multiplies vertex color by the texel, giving
//    (tint.rgb, tint.a * coverage), identical to sampling an alpha8 page.
//  - The pipeline is TriangleList + BlendMode::Alpha + FilterMode::Nearest +
//    WrapMode::Clamp, matching pixel-aligned UI glyph quads.
//  - draw_textured_quad() must be called inside Renderer::beginFrame() /
//    endFrame(); texture create/update/destroy are accepted at any time by
//    the d04 host backends.
//  - TextRenderer::release_textures(sink) destroys page textures through
//    RenderSink::destroy_texture(). The sink destructor releases the pipeline
//    and any textures still tracked (if the renderer is still initialized).
#pragma once

#include <cstdint>
#include <string>
#include <unordered_map>
#include <vector>

#include "render/renderer.h"
#include "ui/render_sink.h"

namespace dg::ui {

class D04RenderSink final : public RenderSink {
public:
    explicit D04RenderSink(dg::render::Renderer& renderer);
    ~D04RenderSink() override;

    D04RenderSink(const D04RenderSink&) = delete;
    D04RenderSink& operator=(const D04RenderSink&) = delete;

    bool ready() const { return pipeline_ != dg::render::kInvalidPipeline; }
    dg::render::PipelineId pipeline() const { return pipeline_; }
    const std::string& last_error() const { return last_error_; }
    uint64_t failure_count() const { return failures_; }
    std::size_t live_texture_count() const { return textures_.size(); }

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

private:
    struct TextureInfo {
        uint32_t width = 0;
        uint32_t height = 0;
        bool linear = false;  // RGBA brush textures use bilinear sampling
    };

    void fail(const std::string& message);
    bool expand_alpha(uint32_t width, uint32_t height, const uint8_t* alpha);
    dg::render::PipelineId create_pipeline(dg::render::FilterMode filter);

    dg::render::Renderer& renderer_;
    dg::render::PipelineId pipeline_ = dg::render::kInvalidPipeline;
    dg::render::PipelineId pipeline_linear_ = dg::render::kInvalidPipeline;
    std::unordered_map<TextureId, TextureInfo> textures_;
    std::vector<uint8_t> rgba_scratch_;
    std::string last_error_;
    uint64_t failures_ = 0;
};

}  // namespace dg::ui
