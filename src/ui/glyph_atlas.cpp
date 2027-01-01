#include "ui/glyph_atlas.h"

#include <algorithm>
#include <cmath>

#include "ui/bitmap_fallback_font.h"

namespace dg::ui {

std::size_t GlyphAtlas::KeyHash::operator()(const Key& key) const noexcept
{
    uint64_t h = static_cast<uint64_t>(key.face_index) * 0x9E3779B97F4A7C15ull;
    h ^= static_cast<uint64_t>(key.size_q4) * 0xBF58476D1CE4E5B9ull + (h << 6) + (h >> 2);
    h ^= static_cast<uint64_t>(key.codepoint) * 0x94D049BB133111EBull + (h << 6) + (h >> 2);
    h ^= h >> 31;
    return static_cast<std::size_t>(h);
}

int GlyphAtlas::quantize_size_q4(float pixel_size)
{
    if (!(pixel_size > 0.0f)) {
        return 4;
    }
    if (pixel_size > 512.0f) {
        pixel_size = 512.0f;
    }
    const long q = std::lround(pixel_size * 4.0f);
    return static_cast<int>(std::clamp<long>(q, 4, 2048));
}

float GlyphAtlas::size_from_q4(int size_q4)
{
    return static_cast<float>(size_q4) * 0.25f;
}

GlyphAtlas::GlyphAtlas() : GlyphAtlas(Config{}) {}

GlyphAtlas::GlyphAtlas(Config config) : config_(config)
{
    if (config_.page_width < 16) {
        config_.page_width = 16;
    }
    if (config_.page_height < 16) {
        config_.page_height = 16;
    }
    if (config_.padding < 1) {
        config_.padding = 1;
    }
    if (config_.max_pages == 0) {
        config_.max_pages = 1;
    }
}

void GlyphAtlas::reset()
{
    pages_.clear();
    cache_.clear();
    ++epoch_;
    ++revision_;
}

std::size_t GlyphAtlas::bytes_allocated() const
{
    std::size_t total = 0;
    for (const AtlasPage& page : pages_) {
        total += page.alpha.size();
    }
    return total;
}

bool GlyphAtlas::try_place(AtlasPage& page, uint32_t pad, uint32_t rw, uint32_t rh,
                           uint32_t* out_x, uint32_t* out_y)
{
    if (rw + pad > page.width || rh + pad > page.height) {
        return false;  // cannot fit on an empty page of this size
    }
    if (!page.has_shelf) {
        page.has_shelf = true;
        page.cursor_x = pad;
        page.shelf_y = pad;
        page.shelf_height = 0;
    }
    if (page.cursor_x + rw <= page.width && page.shelf_y + rh <= page.height) {
        *out_x = page.cursor_x;
        *out_y = page.shelf_y;
        page.cursor_x += rw;
        if (rh > page.shelf_height) {
            page.shelf_height = rh;
        }
        return true;
    }
    // Start a new shelf below the current one.
    const uint32_t new_y = page.shelf_y + page.shelf_height;
    if (new_y + rh > page.height || pad + rw > page.width) {
        return false;
    }
    page.shelf_y = new_y;
    page.cursor_x = pad + rw;
    page.shelf_height = rh;
    *out_x = pad;
    *out_y = new_y;
    return true;
}

bool GlyphAtlas::pack(uint32_t w, uint32_t h, AtlasRect* out)
{
    if (w == 0 || h == 0) {
        return false;
    }
    const uint32_t pad = config_.padding;
    const uint32_t rw = w + pad;
    const uint32_t rh = h + pad;
    for (std::size_t i = 0; i < pages_.size(); ++i) {
        uint32_t x = 0, y = 0;
        if (try_place(pages_[i], pad, rw, rh, &x, &y)) {
            out->page = static_cast<uint32_t>(i);
            out->x = x;
            out->y = y;
            out->w = w;
            out->h = h;
            return true;
        }
    }
    if (pages_.size() >= config_.max_pages) {
        return false;
    }
    AtlasPage page;
    page.width = config_.page_width;
    page.height = config_.page_height;
    page.alpha.assign(static_cast<std::size_t>(page.width) * page.height, 0);
    pages_.push_back(std::move(page));
    uint32_t x = 0, y = 0;
    if (!try_place(pages_.back(), pad, rw, rh, &x, &y)) {
        pages_.pop_back();
        return false;
    }
    out->page = static_cast<uint32_t>(pages_.size() - 1);
    out->x = x;
    out->y = y;
    out->w = w;
    out->h = h;
    return true;
}

GlyphSlot GlyphAtlas::rasterize_slot(const FontStack& stack, char32_t codepoint,
                                     const ResolvedCodepoint& resolved, int size_q4)
{
    GlyphSlot slot;
    slot.valid = false;
    slot.codepoint = static_cast<uint32_t>(codepoint);
    slot.render_codepoint = static_cast<uint32_t>(resolved.render_codepoint);
    slot.face_index = resolved.face_index;
    slot.via_bitmap = resolved.via_bitmap;
    slot.missing = resolved.missing;
    slot.size_q4 = static_cast<uint32_t>(size_q4);
    slot.pixel_size = size_from_q4(size_q4);

    if (resolved.face_index == kInvalidFaceIndex) {
        return slot;  // no glyph available at all
    }
    slot.valid = true;

    if (resolved.via_bitmap) {
        const int scale = bitmap_font::scale_for_pixel_size(slot.pixel_size);
        const bitmap_font::Metrics bm = bitmap_font::metrics_for_scale(scale);
        slot.advance = static_cast<float>(bm.advance);
        slot.bearing_x = static_cast<float>(bm.bearing_x);
        slot.bearing_y = static_cast<float>(bm.bearing_y);
        const uint8_t* rows = bitmap_font::glyph_rows(resolved.render_codepoint);
        if (!rows) {
            return slot;
        }
        bool any = false;
        for (int r = 0; r < bitmap_font::kGlyphHeight; ++r) {
            if (rows[r] != 0) {
                any = true;
                break;
            }
        }
        if (!any) {
            return slot;  // whitespace: advance only
        }
        AtlasRect rect;
        if (!pack(static_cast<uint32_t>(bm.width), static_cast<uint32_t>(bm.height), &rect)) {
            slot.overflow = true;
            ++overflows_;
            return slot;
        }
        AtlasPage& page = pages_[rect.page];
        for (int gy = 0; gy < bitmap_font::kGlyphHeight; ++gy) {
            const uint8_t row_bits = rows[gy];
            for (int gx = 0; gx < bitmap_font::kGlyphWidth; ++gx) {
                if ((row_bits & (1u << (4 - gx))) == 0) {
                    continue;
                }
                for (int sy = 0; sy < scale; ++sy) {
                    const uint32_t py = rect.y + static_cast<uint32_t>(gy * scale + sy);
                    uint8_t* dst = page.alpha.data() +
                                   static_cast<std::size_t>(py) * page.width + rect.x +
                                   static_cast<uint32_t>(gx * scale);
                    for (int sx = 0; sx < scale; ++sx) {
                        dst[sx] = 255;
                    }
                }
            }
        }
        slot.has_bitmap = true;
        slot.rect = rect;
        slot.u0 = static_cast<float>(rect.x) / static_cast<float>(page.width);
        slot.v0 = static_cast<float>(rect.y) / static_cast<float>(page.height);
        slot.u1 = static_cast<float>(rect.x + rect.w) / static_cast<float>(page.width);
        slot.v1 = static_cast<float>(rect.y + rect.h) / static_cast<float>(page.height);
        page.revision += 1;
        revision_ += 1;
        return slot;
    }

    const std::shared_ptr<FontFace>& face = stack.face(resolved.face_index);
    if (!face) {
        slot.valid = false;
        return slot;
    }
    RasterGlyph glyph;
    if (!face->rasterize(resolved.render_codepoint, slot.pixel_size, &glyph)) {
        // cmap said present but rasterization failed; treat as invalid/overflow.
        slot.valid = false;
        slot.overflow = true;
        ++overflows_;
        return slot;
    }
    slot.advance = glyph.advance;
    slot.bearing_x = static_cast<float>(glyph.bearing_x);
    slot.bearing_y = static_cast<float>(glyph.bearing_y);
    if (!glyph.has_bitmap || glyph.width <= 0 || glyph.height <= 0) {
        return slot;  // whitespace / zero-size outline
    }
    AtlasRect rect;
    if (!pack(static_cast<uint32_t>(glyph.width), static_cast<uint32_t>(glyph.height), &rect)) {
        slot.overflow = true;
        ++overflows_;
        return slot;
    }
    AtlasPage& page = pages_[rect.page];
    for (int row = 0; row < glyph.height; ++row) {
        const uint8_t* src = glyph.bitmap.data() +
                             static_cast<std::size_t>(row) * glyph.width;
        uint8_t* dst = page.alpha.data() +
                       static_cast<std::size_t>(rect.y + row) * page.width + rect.x;
        std::copy(src, src + glyph.width, dst);
    }
    slot.has_bitmap = true;
    slot.rect = rect;
    slot.u0 = static_cast<float>(rect.x) / static_cast<float>(page.width);
    slot.v0 = static_cast<float>(rect.y) / static_cast<float>(page.height);
    slot.u1 = static_cast<float>(rect.x + rect.w) / static_cast<float>(page.width);
    slot.v1 = static_cast<float>(rect.y + rect.h) / static_cast<float>(page.height);
    page.revision += 1;
    revision_ += 1;
    return slot;
}

GlyphSlot GlyphAtlas::ensure(const FontStack& stack, char32_t codepoint, float pixel_size)
{
    const int size_q4 = quantize_size_q4(pixel_size);
    const ResolvedCodepoint resolved = stack.resolve(codepoint);
    if (resolved.face_index == kInvalidFaceIndex) {
        GlyphSlot invalid;
        invalid.codepoint = static_cast<uint32_t>(codepoint);
        invalid.size_q4 = static_cast<uint32_t>(size_q4);
        invalid.missing = true;
        return invalid;
    }
    Key key;
    key.face_index = resolved.face_index;
    key.size_q4 = static_cast<uint32_t>(size_q4);
    key.codepoint = static_cast<uint32_t>(resolved.render_codepoint);

    const auto it = cache_.find(key);
    if (it != cache_.end()) {
        ++hits_;
        GlyphSlot slot = it->second;
        slot.codepoint = static_cast<uint32_t>(codepoint);
        slot.missing = resolved.missing;
        slot.from_cache = true;
        return slot;
    }
    ++misses_;
    GlyphSlot slot = rasterize_slot(stack, codepoint, resolved, size_q4);
    if (slot.valid) {
        ++rasterized_;
        cache_.emplace(key, slot);
    }
    slot.from_cache = false;
    return slot;
}

}  // namespace dg::ui
