// Runtime for the original game's prebaked font atlas (dg.font-atlas/1).
//
// Loads the committed compact manifest (analysis/fonts/font_atlas_manifest.json)
// plus the language font stacks from data/ui/font_manifest.json, resolves UE
// font resources (Font_Main / Font_Heading / single-face wrappers) to glyph
// records at the snapped quarter-pixel tier, lays out wrapped/justified UTF-8
// text with the original line metrics and GPOS kerning, and uploads the 47
// prebaked 1024x1024 R8 coverage pages on demand through RenderSink.
#pragma once

#include <cstdint>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>

#include "ui/real/font_atlas_manifest.h"
#include "ui/render_sink.h"

namespace dg::assets {
class AssetPack;
}

namespace dg::ui::real {

// One resolved composite/single-face font stack (ordered fallback faces).
struct RealFontStack {
    std::string key;    // "main", "heading", or face id for single-face wrappers
    std::string role;   // "main" | "heading" | "single"
    std::vector<std::string> faces;  // stack order, including unbaked faces
    std::vector<int32_t> tiers;      // baked quarter-pixel tier ladder
};

struct RealGlyph {
    enum class Kind { Direct, Replacement, MissingBox };

    Kind kind = Kind::MissingBox;
    std::string face_id;
    uint32_t codepoint = 0;          // requested codepoint
    uint32_t render_codepoint = 0;   // codepoint actually drawn (replacement or 0)
    uint32_t glyph_index = 0;        // glyph id in face_id (for GPOS kerning)
    int32_t size_q4 = 0;             // snapped tier in quarter pixels
    int32_t page = -1;               // -1 = empty bitmap (whitespace advance only)
    int32_t x = 0;
    int32_t y = 0;
    int32_t w = 0;
    int32_t h = 0;
    int32_t advance_q6 = 0;          // 1/64 px
    int32_t lsb_q6 = 0;              // 1/64 px
    int32_t bearing_x = 0;           // bitmap left offset from pen (px)
    int32_t bearing_y = 0;           // bitmap top above baseline (px, up positive)

    bool has_bitmap() const { return page >= 0 && w > 0 && h > 0; }
};

struct RealTextStyle {
    float pixel_size = 24.0f;        // em size in device pixels before tier snap
    uint32_t rgba = 0xFFFFFFFFu;     // 0xRRGGBBAA straight alpha tint
    float letter_spacing = 0.0f;
    float line_height_scale = 1.0f;
    bool kerning = true;
    bool snap_to_pixels = true;

    enum class HAlign { Left, Center, Right };
    enum class VAlign { Top, Middle, Bottom };
    HAlign h_align = HAlign::Left;
    VAlign v_align = VAlign::Top;
};

struct RealTextLayoutOptions {
    float max_width = 0.0f;  // <= 0: no wrapping
    uint32_t tab_width = 4;
};

struct RealTextMetrics {
    float width = 0.0f;
    float height = 0.0f;
    float line_height = 0.0f;
    float ascent = 0.0f;
    float descent = 0.0f;
    uint32_t line_count = 0;
    uint32_t glyph_count = 0;
    uint32_t bitmap_quads = 0;
    uint32_t direct_glyphs = 0;
    uint32_t replacement_glyphs = 0;
    uint32_t missing_boxes = 0;
    uint32_t missing_glyphs = 0;  // replacement_glyphs + missing_boxes
    int32_t requested_size_q4 = 0;
    int32_t snapped_size_q4 = 0;
};

struct RealPositionedGlyph {
    RealGlyph glyph;
    float x = 0.0f;  // pen x relative to line start in device pixels
    bool is_space = false;
};

struct RealTextLine {
    std::vector<RealPositionedGlyph> glyphs;
    float width = 0.0f;
    float baseline_y = 0.0f;
};

struct RealTextLayout {
    std::vector<RealTextLine> lines;
    RealTextMetrics metrics;
};

class FontAtlasRuntime {
public:
    struct Stats {
        uint32_t pages_requested = 0;
        uint32_t pages_loaded = 0;
        uint32_t page_failures = 0;
        uint64_t page_bytes_loaded = 0;
    };

    FontAtlasRuntime();
    ~FontAtlasRuntime();
    FontAtlasRuntime(const FontAtlasRuntime&) = delete;
    FontAtlasRuntime& operator=(const FontAtlasRuntime&) = delete;

    // Loads the compact atlas manifest, the language stacks from
    // `font_manifest_path` (data/ui/font_manifest.json), and remembers
    // `pages_dir` (directory containing font_atlas_NNN.r8). Pages are loaded
    // lazily on first use. `pages_dir` may be empty when pages are supplied
    // through set_pages_pack().
    bool open(const std::string& atlas_manifest_path, const std::string& font_manifest_path,
              const std::string& pages_dir, std::string* error = nullptr);

    // Optional: read page payloads (textures/ui/font_atlas/font_atlas_NNN) from
    // an already-open dgpack instead of pages_dir (used by the PS4 runtime).
    void set_pages_pack(const dg::assets::AssetPack* pack) { pages_pack_ = pack; }

    bool loaded() const { return loaded_; }
    const AtlasManifest& manifest() const { return atlas_; }
    const std::string& pages_dir() const { return pages_dir_; }
    const Stats& stats() const { return stats_; }
    const std::vector<std::string>& warnings() const { return warnings_; }

    // Resolves UE font resource names:
    //   "" / "Font_Main" / "Font_Main.Main"  -> stack "main"
    //   "Font_Heading"                        -> stack "heading"
    //   wrapper names ("Amarante-Regular_Font", "promptfont_Font",
    //   "MiSans-Demibold_Font", ...)          -> single-face stack of the face
    //   direct face ids ("oswald_medium")     -> single-face stack
    const RealFontStack* resolve_font_name(std::string_view font_name) const;
    const RealFontStack* find_stack(std::string_view key) const;
    const std::unordered_map<std::string, RealFontStack>& stacks() const { return stacks_; }

    // Snaps a requested quarter-pixel size to the stack's baked tier ladder.
    // Returns 0 when the stack has no usable baked tiers.
    int32_t snap_size(const RealFontStack& stack, int32_t requested_q4) const;

    // Shapes one codepoint following the x13 replacement policy:
    //   1. first baked stack face whose snapped size record has a glyph for cp
    //   2. primary baked face's replacement codepoint (if baked)
    //   3. primary baked face's .notdef missing box
    RealGlyph shape_glyph(const RealFontStack& stack, uint32_t cp, int32_t snapped_q4) const;

    // GPOS kerning delta in Q6 pixels for two consecutive glyphs of one face.
    int32_t kerning_delta_q6(const RealGlyph& left, const RealGlyph& right) const;

    // Full text layout (paragraphs, wrapping, alignment-agnostic line widths,
    // line metrics, baseline positions). Does not touch any GPU/render sink.
    RealTextLayout layout_text(const RealFontStack& stack, const std::string& utf8_text,
                               const RealTextStyle& style, const RealTextLayoutOptions& options,
                               RealTextMetrics* metrics_out = nullptr) const;

    // Uploads the R8 coverage page `page` through the sink (nearest-sampled
    // alpha texture) and caches the texture id. Returns kInvalidTexture and
    // fills `error` on failure (missing page file, bad size).
    TextureId ensure_page(RenderSink& sink, uint32_t page, std::string* error = nullptr);

    // Destroys uploaded page textures through the sink.
    void release_textures(RenderSink& sink);

    // Reads a page's raw R8 bytes (width*height) from the pages pack or dir.
    bool read_page_bytes(uint32_t page, std::vector<std::uint8_t>* out,
                         std::string* error = nullptr) const;

private:
    struct PrimaryLineMetrics {
        float ascent = 0.0f;
        float descent = 0.0f;
        float line_height_px = 0.0f;
        bool from_atlas = false;
    };

    PrimaryLineMetrics primary_line_metrics(const RealFontStack& stack, int32_t snapped_q4) const;
    bool load_font_manifest(const std::string& path, std::string* error);
    void add_stack(RealFontStack stack, const std::vector<std::string>& aliases);

    AtlasManifest atlas_;
    std::string pages_dir_;
    const dg::assets::AssetPack* pages_pack_ = nullptr;
    std::unordered_map<std::string, RealFontStack> stacks_;
    std::unordered_map<std::string, std::string> aliases_;  // lowercase name -> stack key
    std::vector<std::string> warnings_;
    std::vector<TextureId> page_textures_;
    std::vector<uint8_t> page_state_;  // 0 = none, 1 = ready, 2 = failed
    Stats stats_{};
    bool loaded_ = false;
};

}  // namespace dg::ui::real
