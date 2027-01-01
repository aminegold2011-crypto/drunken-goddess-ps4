// Dynamic shelf-packed glyph atlas with 8-bit coverage pages.
#pragma once

#include <cstdint>
#include <cstddef>
#include <string>
#include <unordered_map>
#include <vector>

#include "ui/font_stack.h"

namespace dg::ui {

struct AtlasRect {
    uint32_t page = 0;
    uint32_t x = 0;
    uint32_t y = 0;
    uint32_t w = 0;
    uint32_t h = 0;
};

struct AtlasPage {
    uint32_t width = 0;
    uint32_t height = 0;
    std::vector<uint8_t> alpha;  // width * height, 0 = transparent, 255 = opaque
    uint32_t revision = 0;       // incremented whenever pixels change

    // Shelf packer cursors.
    bool has_shelf = false;
    uint32_t cursor_x = 0;
    uint32_t shelf_y = 0;
    uint32_t shelf_height = 0;
};

struct GlyphSlot {
    bool valid = false;
    bool has_bitmap = false;
    bool missing = false;      // original codepoint was not found anywhere
    bool overflow = false;     // bitmap did not fit in the atlas (no quad emitted)
    bool from_cache = false;

    uint32_t face_index = kInvalidFaceIndex;  // faces[] index
    uint32_t codepoint = 0;                   // original requested codepoint
    uint32_t render_codepoint = 0;            // glyph actually drawn (replacement on miss)
    uint32_t size_q4 = 0;                     // quantized pixel size (1/4 px units)
    float pixel_size = 0.0f;                  // effective quantized pixel size

    float advance = 0.0f;
    float bearing_x = 0.0f;  // bitmap left relative to pen, pixels
    float bearing_y = 0.0f;  // bitmap top above baseline, pixels (positive up)

    AtlasRect rect;          // texel rect inside page (w/h == 0 when !has_bitmap)
    float u0 = 0.0f, v0 = 0.0f, u1 = 0.0f, v1 = 0.0f;
};

// Glyph rasterization + atlas packing.
//
// Pixel size handling: sizes are quantized to 1/4 pixel steps
// (size_q4 = round(pixel_size * 4), clamped to [1, 512] px) so animations or
// fractional UI scales do not explode the cache. Callers should scale their
// logical font sizes by the UI/canvas scale before calling ensure(); layout
// and rasterization both use the quantized size so advances match bitmaps.
class GlyphAtlas {
public:
    struct Config {
        uint32_t page_width = 512;
        uint32_t page_height = 512;
        uint32_t padding = 1;   // transparent gutter on all sides of each glyph
        uint32_t max_pages = 8;
    };

    GlyphAtlas();
    explicit GlyphAtlas(Config config);

    const Config& config() const { return config_; }

    // Resolves + rasterizes (if needed) + packs a glyph. Returned slot is a
    // value copy; safe to keep across later atlas insertions. A missing
    // codepoint resolves to the face's U+FFFD replacement when available
    // (`missing = true`); when no face has the codepoint or a replacement, the
    // returned slot has valid = false, missing = true, face_index =
    // kInvalidFaceIndex, zero advance and no bitmap.
    GlyphSlot ensure(const FontStack& stack, char32_t codepoint, float pixel_size);

    const std::vector<AtlasPage>& pages() const { return pages_; }

    // Incremented every time any page pixel changes (used by renderers to
    // know when to re-upload textures).
    uint64_t revision() const { return revision_; }

    // Incremented by reset(); lets renderers detect cache flushes.
    uint64_t epoch() const { return epoch_; }

    // Drops all pages and cached glyph slots. Callers must destroy/recreate
    // renderer textures bound to the old pages.
    void reset();

    std::size_t cached_glyph_count() const { return cache_.size(); }
    uint64_t hit_count() const { return hits_; }
    uint64_t miss_count() const { return misses_; }
    uint64_t rasterized_count() const { return rasterized_; }
    uint64_t overflow_count() const { return overflows_; }
    std::size_t bytes_allocated() const;

    // Quantizes a pixel size to 1/4 pixel units, clamped to [1.0, 512.0] px.
    static int quantize_size_q4(float pixel_size);
    static float size_from_q4(int size_q4);

private:
    struct Key {
        uint32_t face_index = 0;
        uint32_t size_q4 = 0;
        uint32_t codepoint = 0;
        bool operator==(const Key& other) const
        {
            return face_index == other.face_index && size_q4 == other.size_q4 &&
                   codepoint == other.codepoint;
        }
    };
    struct KeyHash {
        std::size_t operator()(const Key& key) const noexcept;
    };

    bool pack(uint32_t w, uint32_t h, AtlasRect* out);
    static bool try_place(AtlasPage& page, uint32_t pad, uint32_t rw, uint32_t rh,
                          uint32_t* out_x, uint32_t* out_y);
    GlyphSlot rasterize_slot(const FontStack& stack, char32_t codepoint,
                             const ResolvedCodepoint& resolved, int size_q4);

    Config config_;
    std::vector<AtlasPage> pages_;
    std::unordered_map<Key, GlyphSlot, KeyHash> cache_;
    uint64_t revision_ = 0;
    uint64_t epoch_ = 0;
    uint64_t hits_ = 0;
    uint64_t misses_ = 0;
    uint64_t rasterized_ = 0;
    uint64_t overflows_ = 0;
};

}  // namespace dg::ui
