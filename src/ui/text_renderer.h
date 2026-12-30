// Unicode text layout + glyph-atlas quad emission (task d05).
#pragma once

#include <cstdint>
#include <memory>
#include <string>

#include "ui/glyph_atlas.h"
#include "ui/render_sink.h"

namespace dg::ui {

struct RectF {
    float x = 0.0f;
    float y = 0.0f;
    float w = 0.0f;
    float h = 0.0f;
};

struct TextStyle {
    // Em height in pixels at the current UI scale (ascent - descent), matching
    // stbtt_ScaleForPixelHeight. Quantized to 1/4 px by the atlas.
    float pixel_size = 24.0f;
    // Straight-alpha tint 0xRRGGBBAA.
    uint32_t rgba = 0xFFFFFFFFu;
    // Extra spacing added after every glyph advance (may be negative).
    float letter_spacing = 0.0f;
    // Multiplier applied to the primary face's (ascent - descent + line gap).
    float line_height_scale = 1.0f;
    bool kerning = true;
    // Round each glyph quad's top-left to whole pixels for crisp raster text.
    bool snap_to_pixels = true;

    enum class HAlign { Left, Center, Right };
    enum class VAlign { Top, Middle, Bottom };
    HAlign h_align = HAlign::Left;
    VAlign v_align = VAlign::Top;
};

struct TextLayoutOptions {
    // > 0 enables greedy word/character wrapping to this width in pixels.
    float max_width = 0.0f;
    // Tab stops measured in space columns.
    uint32_t tab_width = 4;
};

struct TextMetrics {
    float width = 0.0f;       // width of widest line (trailing spaces trimmed)
    float height = 0.0f;      // line_count * line_height
    float line_height = 0.0f; // pixels per line
    float ascent = 0.0f;
    float descent = 0.0f;
    uint32_t line_count = 0;
    uint32_t glyph_count = 0;         // codepoints laid out (including spaces)
    uint32_t quad_count = 0;          // quads that would be/ were emitted
    uint32_t missing_glyph_count = 0; // codepoints missing from every face
    uint32_t bitmap_fallback_count = 0; // drawn with embedded 5x7 bitmap font
    uint32_t overflow_count = 0;      // glyphs skipped because atlas was full
    uint32_t texture_upload_count = 0; // texture create/update ops during draw()
};

// Reusable layout scratch storage owned by a TextRenderer (private to
// text_renderer.cpp). Kept across draw()/measure() calls so repeated text
// layout does not allocate per frame (p34).
struct LayoutScratch;

// Owns a GlyphAtlas and the renderer texture handles mirroring its pages.
// Not thread-safe; use one TextRenderer per UI thread / renderer context.
class TextRenderer {
public:
    TextRenderer();
    explicit TextRenderer(GlyphAtlas::Config config);
    ~TextRenderer();

    TextRenderer(const TextRenderer&) = delete;
    TextRenderer& operator=(const TextRenderer&) = delete;

    // Lays out and measures only; still rasterizes/packs glyphs into the atlas
    // so subsequent draw() calls hit the cache.
    TextMetrics measure(const FontStack& stack, const std::string& utf8_text,
                        const TextStyle& style,
                        const TextLayoutOptions& options = {});

    // Lays out `utf8_text` inside `box` and emits one textured quad per glyph
    // via `sink`. `box.x`/`box.y` are the top-left origin; `box.w`/`box.h`
    // define the alignment box (<= 0 shrinks that axis to the text block).
    TextMetrics draw(RenderSink& sink, const FontStack& stack,
                     const std::string& utf8_text, const TextStyle& style,
                     const RectF& box, const TextLayoutOptions& options = {});

    GlyphAtlas& atlas() { return atlas_; }
    const GlyphAtlas& atlas() const { return atlas_; }

    // Destroys renderer textures owned by this renderer (call before the sink
    // or renderer context goes away).
    void release_textures(RenderSink& sink);

private:
    struct PageTexture {
        TextureId texture = kInvalidTexture;
        uint32_t width = 0;
        uint32_t height = 0;
        uint32_t revision = 0;
    };

    uint32_t sync_textures(RenderSink& sink);
    LayoutScratch& ensure_scratch();

    GlyphAtlas atlas_;
    std::vector<PageTexture> page_textures_;
    std::unique_ptr<LayoutScratch> scratch_;
    uint64_t synced_epoch_ = 0xFFFFFFFFFFFFFFFFull;
    bool has_synced_epoch_ = false;
};

}  // namespace dg::ui
