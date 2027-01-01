// Deterministic 2D UI scene shared by the PS4 GNM smoke test (dg_ps4_ui2d)
// and host unit tests.
//
// The scene exercises the full 2D path end to end on top of
// dg::render::Renderer:
//   * RGBA8 checker texture creation with initial pixels and updateTexture()
//     between frames (different deterministic palette);
//   * drawRect() textured quad, drawQuad() with per-corner tints and
//     drawRect() untextured alpha-blended backdrop;
//   * dg_ui text rendering through D04RenderSink + TextRenderer using real
//     TrueType/OpenType faces supplied in Ui2dSceneConfig::fonts (TTF/OTF/TTC).
//     There is no embedded fallback font: initialize() fails explicitly when no
//     loadable real font is supplied. The second string introduces new glyphs,
//     forcing an alpha-texture update through the sink on the first frame
//     (create + update uploads).
#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "render/renderer.h"
#include "ui/d04_render_sink.h"
#include "ui/font_stack.h"
#include "ui/text_renderer.h"

namespace dg::ui {

struct Ui2dFontFile {
    std::string path;  // TTF/OTF/TTC file path (staged real font payload)
    int face_index = 0;
};

struct Ui2dSceneConfig {
    std::uint32_t width = 1920;
    std::uint32_t height = 1080;
    // Ordered real-font fallback list used by both text lines. Must contain at
    // least one loadable sfnt face; empty/invalid lists make initialize() fail.
    std::vector<Ui2dFontFile> fonts;
};

struct Ui2dFrameMetrics {
    TextMetrics line1;
    TextMetrics line2;
    std::uint32_t texture_uploads = 0;  // line1 + line2 uploads this frame
    std::uint64_t draw_calls = 0;       // renderer draw calls this frame
    std::uint64_t triangles = 0;        // renderer triangles this frame
    std::uint64_t frame_index = 0;      // renderer completed-frame counter
};

// Owns its renderer resources (sink, quad pipeline, checker texture, glyph
// atlas textures) and releases them in shutdown() while the renderer is still
// initialized. Not copyable/movable.
class Ui2dScene {
public:
    explicit Ui2dScene(dg::render::Renderer& renderer);
    ~Ui2dScene();

    Ui2dScene(const Ui2dScene&) = delete;
    Ui2dScene& operator=(const Ui2dScene&) = delete;

    bool initialize(const Ui2dSceneConfig& config, std::string* error = nullptr);
    void shutdown();
    bool isInitialized() const { return initialized_; }

    // Renders one complete frame (beginFrame .. endFrame). Frame index 1
    // updates the checker texture to the second palette once; later frames keep
    // that palette. `frame_index` is the zero-based presentation index.
    bool renderFrame(int frame_index, dg::render::Color clear_color,
                     Ui2dFrameMetrics* metrics = nullptr, std::string* error = nullptr);

    // Expected per-frame counts derived from the first rendered frame.
    std::uint32_t line1_quad_count() const { return line1_quads_; }
    std::uint32_t line2_quad_count() const { return line2_quads_; }
    std::uint64_t draw_calls_per_frame() const { return draw_calls_per_frame_; }
    std::uint64_t triangles_per_frame() const { return triangles_per_frame_; }
    std::uint32_t texture_uploads_total() const { return texture_uploads_total_; }
    std::uint32_t checker_updates() const { return checker_updates_; }
    std::uint64_t sink_failures() const { return sink_ ? sink_->failure_count() : 0; }

    // Ordered real-font faces loaded by initialize() (empty before init).
    const FontStack& font_stack() const { return font_stack_; }
    std::size_t font_count() const { return font_stack_.size(); }

    // Fixed scene content/copy (exposed for diagnostics/tests).
    static const char* line1_text();
    static const char* line2_text();

private:
    static constexpr std::uint32_t kCheckerSize = 32;

    dg::render::Renderer& renderer_;
    std::unique_ptr<D04RenderSink> sink_;
    dg::render::PipelineId quad_pipeline_ = dg::render::kInvalidPipeline;
    dg::render::TextureId checker_texture_ = dg::render::kInvalidTexture;
    TextRenderer text_;
    FontStack font_stack_;  // real TrueType/OpenType faces loaded from config
    TextStyle line1_style_;
    TextStyle line2_style_;
    std::vector<std::uint8_t> checker_a_;
    std::vector<std::uint8_t> checker_b_;
    std::uint32_t width_ = 0;
    std::uint32_t height_ = 0;
    float line1_y_ = 0.0f;
    float line2_y_ = 0.0f;
    bool initialized_ = false;
    bool checker_using_b_ = false;
    std::uint32_t checker_updates_ = 0;
    std::uint32_t line1_quads_ = 0;
    std::uint32_t line2_quads_ = 0;
    std::uint64_t draw_calls_per_frame_ = 0;
    std::uint64_t triangles_per_frame_ = 0;
    std::uint32_t texture_uploads_total_ = 0;
};

}  // namespace dg::ui
