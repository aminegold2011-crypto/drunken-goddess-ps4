// Renderer for executable UI screens (task r06) on top of RenderSink (d05).
//
// Legacy mode (RenderOptions::assets == nullptr) draws widget
// backgrounds/brushes, ProgressBar/Slider primitives and all text through
// TextRenderer using deterministic placeholder blocks for image resources and
// the embedded 5x7 bitmap font when no font stack is loaded. That path is kept
// byte-identical for the r06 host golden.
//
// Asset mode (RenderOptions::assets != nullptr, task p69) draws real decoded
// original textures through RenderSink::create_rgba_texture, tint-only fills
// for brush-without-resource widgets, and text through the real FontStacks of
// the attached UiFontLibrary. It never draws placeholder blocks or 5x7
// fallback glyphs; unresolved resources / missing glyphs are recorded in
// issues() (and counted in RenderStats) instead.
#pragma once

#include <cstdint>
#include <string>
#include <unordered_map>
#include <vector>

#include "ui/render_sink.h"
#include "ui/runtime/ui_screen_runtime.h"

namespace dg::ui {

class UiAssetLibrary;

struct RenderOptions {
    bool draw_focus_outline = true;
    uint32_t focus_outline_rgba = 0xFFD040FFu;
    // Placeholder block channels are mapped into [min,max] from a hash of the
    // resource path, then multiplied by the brush tint and by
    // `placeholder_alpha` so overlapping layout layers stay visible.
    float placeholder_min = 0.25f;
    float placeholder_max = 0.80f;
    float placeholder_alpha = 0.35f;
    // Non-null enables the real-asset path (p69). The library must outlive the
    // render() call; decoded textures are uploaded via create_rgba_texture and
    // cached on the ScreenRenderer, text uses runtime's attached UiFontLibrary.
    UiAssetLibrary* assets = nullptr;

    bool asset_mode() const { return assets != nullptr; }
};

struct RenderIssue {
    // "error": strict-mode failure (missing texture file, unresolved Texture2D,
    //          missing glyph / 5x7 bitmap fallback, font load failure, sink
    //          without RGBA texture support).
    // "unsupported": a source brush resource class without a converted texture
    //          (Material / MaterialInstanceConstant / unresolved PaperSprite).
    //          Declared residual gap; not drawn, never replaced by a placeholder.
    // "approximation": drawn with a documented approximation (PaperSprite via
    //          related Texture2D, DrawAs=Box stretched, BackgroundBlur no-op,
    //          slider solid primitive, ...).
    std::string severity;
    std::string code;
    std::string path;
    std::string detail;
    std::string brush_class;
    std::string brush_ue_path;
    std::string runtime_path;
};

struct RenderStats {
    uint32_t nodes_visited = 0;
    uint32_t solid_quads = 0;
    uint32_t text_blocks = 0;
    uint32_t text_quads = 0;
    uint32_t placeholder_quads = 0;
    uint32_t focus_outlines = 0;
    // Asset-mode counters (zero in legacy mode).
    uint32_t textured_quads = 0;          // quads drawn from real decoded textures
    uint32_t tint_only_quads = 0;         // tint-only brushes drawn as solid fills
    uint32_t unsupported_brush_quads = 0; // Material/MIC brushes left undrawn
    uint32_t missing_texture_quads = 0;   // Texture2D that failed to resolve/decode/upload
    uint32_t approximated_quads = 0;      // quads drawn with an approximation
    uint32_t background_blur_nodes = 0;   // BackgroundBlur nodes seen (no-op in asset mode)
    uint32_t missing_glyph_count = 0;
    uint32_t bitmap_fallback_glyphs = 0;
    uint32_t text_overflow_glyphs = 0;
    uint32_t font_errors = 0;
};

class ScreenRenderer {
public:
    explicit ScreenRenderer(RenderSink& sink);
    ~ScreenRenderer();
    ScreenRenderer(const ScreenRenderer&) = delete;
    ScreenRenderer& operator=(const ScreenRenderer&) = delete;

    // Renders the runtime's current layout at runtime.view(). The caller is
    // responsible for clearing the target before calling (RenderSink has no
    // clear primitive; SoftwareQuadSink::clear is host-only).
    bool render(ScreenRuntime& runtime, const RenderOptions& options = {});

    RenderSink& sink() { return sink_; }
    TextureId white_texture() const { return white_; }
    const RenderStats& stats() const { return stats_; }
    const std::vector<RenderIssue>& issues() const { return issues_; }

    // RGBA textures decoded from UiAssetLibrary and uploaded to `sink`,
    // keyed by manifest runtime_path. Released by the destructor.
    std::size_t texture_cache_size() const { return rgba_textures_.size(); }
    void release_texture_cache();

private:
    RenderSink& sink_;
    TextureId white_ = kInvalidTexture;
    RenderStats stats_;
    std::unordered_map<std::string, TextureId> rgba_textures_;
    std::vector<RenderIssue> issues_;
};

}  // namespace dg::ui
