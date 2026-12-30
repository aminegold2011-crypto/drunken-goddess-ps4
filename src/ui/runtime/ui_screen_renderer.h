// Renderer for executable UI screens (task r06) on top of RenderSink (d05).
//
// Draws widget backgrounds/brushes, ProgressBar/Slider primitives and all text
// through TextRenderer. Missing image resources are drawn as deterministic
// placeholder blocks derived from the resource path hash + brush tint so host
// tests and CI never depend on original game textures.
#pragma once

#include <cstdint>

#include "ui/render_sink.h"
#include "ui/runtime/ui_screen_runtime.h"

namespace dg::ui {

struct RenderOptions {
    bool draw_focus_outline = true;
    uint32_t focus_outline_rgba = 0xFFD040FFu;
    // Placeholder block channels are mapped into [min,max] from a hash of the
    // resource path, then multiplied by the brush tint and by
    // `placeholder_alpha` so overlapping layout layers stay visible.
    float placeholder_min = 0.25f;
    float placeholder_max = 0.80f;
    float placeholder_alpha = 0.35f;
};

struct RenderStats {
    uint32_t nodes_visited = 0;
    uint32_t solid_quads = 0;
    uint32_t text_blocks = 0;
    uint32_t text_quads = 0;
    uint32_t placeholder_quads = 0;
    uint32_t focus_outlines = 0;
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

private:
    RenderSink& sink_;
    TextureId white_ = kInvalidTexture;
    RenderStats stats_;
};

}  // namespace dg::ui
