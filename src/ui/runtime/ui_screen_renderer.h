// Renderer for executable UI screens (task r06) on top of RenderSink (d05).
//
// Draws widget backgrounds/brushes, ProgressBar/Slider primitives and all text
// through TextRenderer. Resource-backed brushes are drawn only when a decoded
// texture is supplied through a BrushTextureSource; otherwise they are counted
// in RenderStats::unresolved_brushes and left undrawn. Tint-only brushes are
// emitted as solid quads. The renderer never derives colors from resource names.
#pragma once

#include <cstdint>

#include "ui/render_sink.h"
#include "ui/runtime/ui_screen_runtime.h"

namespace dg::ui {

// Optional source of decoded brush textures for ScreenRenderer. Implementations
// resolve a widget brush to a texture that was already uploaded to the same
// RenderSink passed to ScreenRenderer (for example the wave-5 real-asset
// DgTextureLibrary path used by RealScreenRenderer). Returning
// kInvalidTexture marks the brush as unresolved: the renderer skips it and
// increments RenderStats::unresolved_brushes.
class BrushTextureSource {
public:
    virtual ~BrushTextureSource() = default;
    virtual TextureId resolve_brush_texture(const Brush& brush) = 0;
};

struct RenderOptions {
    bool draw_focus_outline = true;
    uint32_t focus_outline_rgba = 0xFFD040FFu;
};

struct RenderStats {
    uint32_t nodes_visited = 0;
    uint32_t solid_quads = 0;
    uint32_t texture_quads = 0;       // resource brushes drawn from decoded textures
    uint32_t text_blocks = 0;
    uint32_t text_quads = 0;
    uint32_t unresolved_brushes = 0;  // resource brushes without a decoded texture
    uint32_t focus_outlines = 0;
};

class ScreenRenderer {
public:
    explicit ScreenRenderer(RenderSink& sink, BrushTextureSource* brush_textures = nullptr);
    ~ScreenRenderer();
    ScreenRenderer(const ScreenRenderer&) = delete;
    ScreenRenderer& operator=(const ScreenRenderer&) = delete;

    // Optional decoded-texture source for resource-backed brushes. May be
    // changed between frames; nullptr leaves resource brushes unresolved.
    void set_brush_textures(BrushTextureSource* brush_textures)
    {
        brush_textures_ = brush_textures;
    }
    BrushTextureSource* brush_textures() const { return brush_textures_; }

    // Renders the runtime's current layout at runtime.view(). The caller is
    // responsible for clearing the target before calling (RenderSink has no
    // clear primitive; SoftwareQuadSink::clear is host-only).
    bool render(ScreenRuntime& runtime, const RenderOptions& options = {});

    RenderSink& sink() { return sink_; }
    TextureId white_texture() const { return white_; }
    const RenderStats& stats() const { return stats_; }

private:
    RenderSink& sink_;
    BrushTextureSource* brush_textures_ = nullptr;
    TextureId white_ = kInvalidTexture;
    RenderStats stats_;
};

}  // namespace dg::ui
