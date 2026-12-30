#include "test_framework.h"

#include <cstdio>
#include <string>
#include <vector>

#include "test_helpers.h"
#include "ui/glyph_atlas.h"

using namespace dg::ui;

namespace {

bool rects_overlap(const AtlasRect& a, const AtlasRect& b)
{
    if (a.page != b.page) {
        return false;
    }
    return a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
}

void check_packing(const GlyphAtlas& atlas, const std::vector<GlyphSlot>& slots, uint32_t pad)
{
    for (const GlyphSlot& s : slots) {
        if (!s.has_bitmap) {
            continue;
        }
        CHECK_LT(s.rect.page, atlas.pages().size());
        const AtlasPage& page = atlas.pages()[s.rect.page];
        CHECK_GE(s.rect.x, pad);
        CHECK_GE(s.rect.y, pad);
        CHECK_LE(s.rect.x + s.rect.w + pad, page.width);
        CHECK_LE(s.rect.y + s.rect.h + pad, page.height);
        // UVs match the texel rect.
        const float inv_w = 1.0f / static_cast<float>(page.width);
        const float inv_h = 1.0f / static_cast<float>(page.height);
        CHECK_NEAR(s.u0, s.rect.x * inv_w, 1e-5f);
        CHECK_NEAR(s.v0, s.rect.y * inv_h, 1e-5f);
        CHECK_NEAR(s.u1, (s.rect.x + s.rect.w) * inv_w, 1e-5f);
        CHECK_NEAR(s.v1, (s.rect.y + s.rect.h) * inv_h, 1e-5f);
        // One-pixel zero gutter around the bitmap (nearest neighbours).
        const auto px = [&](uint32_t x, uint32_t y) {
            return page.alpha[static_cast<std::size_t>(y) * page.width + x];
        };
        if (s.rect.x > 0) {
            for (uint32_t y = s.rect.y; y < s.rect.y + s.rect.h; ++y) {
                CHECK_EQ(px(s.rect.x - 1, y), static_cast<uint8_t>(0));
            }
        }
        if (s.rect.y > 0) {
            for (uint32_t x = s.rect.x; x < s.rect.x + s.rect.w; ++x) {
                CHECK_EQ(px(x, s.rect.y - 1), static_cast<uint8_t>(0));
            }
        }
        if (s.rect.x + s.rect.w < page.width) {
            for (uint32_t y = s.rect.y; y < s.rect.y + s.rect.h; ++y) {
                CHECK_EQ(px(s.rect.x + s.rect.w, y), static_cast<uint8_t>(0));
            }
        }
        if (s.rect.y + s.rect.h < page.height) {
            for (uint32_t x = s.rect.x; x < s.rect.x + s.rect.w; ++x) {
                CHECK_EQ(px(x, s.rect.y + s.rect.h), static_cast<uint8_t>(0));
            }
        }
    }
    for (std::size_t i = 0; i < slots.size(); ++i) {
        if (!slots[i].has_bitmap) {
            continue;
        }
        for (std::size_t j = i + 1; j < slots.size(); ++j) {
            if (!slots[j].has_bitmap) {
                continue;
            }
            const AtlasRect& a = slots[i].rect;
            const AtlasRect& b = slots[j].rect;
            if (a.page == b.page && a.x == b.x && a.y == b.y && a.w == b.w && a.h == b.h) {
                continue;  // repeated codepoint resolving to the same cached glyph slot
            }
            CHECK_MSG(!rects_overlap(a, b), "glyph atlas rects overlap");
        }
    }
}

}  // namespace

TEST_CASE("glyph_atlas: packing, gutter padding, UVs and determinism")
{
    auto face = testhelpers::load_primary();
    FontStack stack;
    CHECK(face != nullptr);
    if (face) {
        stack.add_face(face, "primary");
    }
    const char* text = "Sphinx of black quartz, judge my vow! 0123456789";
    GlyphAtlas::Config cfg;
    cfg.page_width = 128;
    cfg.page_height = 128;
    cfg.padding = 1;
    cfg.max_pages = 8;

    GlyphAtlas atlas(cfg);
    std::vector<GlyphSlot> slots;
    for (const char* p = text; *p; ++p) {
        slots.push_back(atlas.ensure(stack, static_cast<unsigned char>(*p), 20.0f));
    }
    check_packing(atlas, slots, cfg.padding);
    CHECK_GE(atlas.pages().size(), static_cast<std::size_t>(1));
    CHECK_GT(atlas.rasterized_count(), 0u);
    CHECK_EQ(atlas.overflow_count(), 0u);
    // Every printable glyph except spaces has a bitmap.
    for (std::size_t i = 0; i < slots.size(); ++i) {
        CHECK(slots[i].valid);
        if (text[i] != ' ') {
            CHECK(slots[i].has_bitmap);
            CHECK_GT(slots[i].rect.w, 0u);
            CHECK_GT(slots[i].rect.h, 0u);
        }
    }

    // Determinism: a second atlas filled in the same order is bit-identical.
    GlyphAtlas atlas2(cfg);
    for (const char* p = text; *p; ++p) {
        atlas2.ensure(stack, static_cast<unsigned char>(*p), 20.0f);
    }
    CHECK_EQ(atlas2.pages().size(), atlas.pages().size());
    for (std::size_t i = 0; i < atlas.pages().size(); ++i) {
        CHECK_EQ(atlas2.pages()[i].alpha.size(), atlas.pages()[i].alpha.size());
        CHECK(atlas2.pages()[i].alpha == atlas.pages()[i].alpha);
    }
}

TEST_CASE("glyph_atlas: cache hits, size quantization and whitespace slots")
{
    auto face = testhelpers::load_primary();
    FontStack stack;
    if (face) {
        stack.add_face(face, "primary");
    }
    GlyphAtlas atlas;

    CHECK_EQ(GlyphAtlas::quantize_size_q4(24.0f), 96);
    CHECK_EQ(GlyphAtlas::quantize_size_q4(24.1f), 96);   // 96.4 -> 96
    CHECK_EQ(GlyphAtlas::quantize_size_q4(24.12f), 96);  // 96.48 -> 96
    CHECK_EQ(GlyphAtlas::quantize_size_q4(24.2f), 97);   // 96.8 -> 97
    CHECK_EQ(GlyphAtlas::quantize_size_q4(0.0f), 4);
    CHECK_EQ(GlyphAtlas::quantize_size_q4(-10.0f), 4);
    CHECK_EQ(GlyphAtlas::quantize_size_q4(9999.0f), 2048);
    CHECK_NEAR(GlyphAtlas::size_from_q4(97), 24.25f, 0.0001f);

    const GlyphSlot first = atlas.ensure(stack, U'A', 24.1f);
    CHECK(first.valid);
    CHECK(!first.from_cache);
    CHECK_EQ(first.size_q4, 96u);
    CHECK_NEAR(first.pixel_size, 24.0f, 0.0001f);
    CHECK_EQ(atlas.miss_count(), 1u);
    CHECK_EQ(atlas.hit_count(), 0u);

    const GlyphSlot second = atlas.ensure(stack, U'A', 24.12f);  // still q4 = 96
    CHECK(second.from_cache);
    CHECK_EQ(second.size_q4, 96u);
    CHECK_EQ(second.rect.page, first.rect.page);
    CHECK_EQ(second.rect.x, first.rect.x);
    CHECK_EQ(second.rect.y, first.rect.y);
    CHECK_EQ(atlas.hit_count(), 1u);
    CHECK_EQ(atlas.cached_glyph_count(), static_cast<std::size_t>(1));

    const GlyphSlot third = atlas.ensure(stack, U'A', 24.2f);  // q4 = 97 -> new slot
    CHECK(!third.from_cache);
    CHECK_EQ(third.size_q4, 97u);
    CHECK_EQ(atlas.cached_glyph_count(), static_cast<std::size_t>(2));

    const GlyphSlot space = atlas.ensure(stack, U' ', 24.1f);
    CHECK(space.valid);
    CHECK(!space.has_bitmap);
    CHECK_EQ(space.rect.w, 0u);
    CHECK_GT(space.advance, 0.0f);
    const GlyphSlot space2 = atlas.ensure(stack, U' ', 24.1f);
    CHECK(space2.from_cache);
}

TEST_CASE("glyph_atlas: multi-page packing keeps rects in bounds")
{
    auto face = testhelpers::load_primary();
    FontStack stack;
    if (face) {
        stack.add_face(face, "primary");
    }
    GlyphAtlas::Config cfg;
    cfg.page_width = 32;
    cfg.page_height = 32;
    cfg.padding = 1;
    cfg.max_pages = 32;
    GlyphAtlas atlas(cfg);

    std::vector<GlyphSlot> slots;
    const char* alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
    for (const char* p = alphabet; *p; ++p) {
        slots.push_back(atlas.ensure(stack, static_cast<unsigned char>(*p), 16.0f));
    }
    CHECK_GE(atlas.pages().size(), static_cast<std::size_t>(2));
    CHECK_LE(atlas.pages().size(), static_cast<std::size_t>(cfg.max_pages));
    CHECK_EQ(atlas.overflow_count(), 0u);
    for (const GlyphSlot& s : slots) {
        CHECK(s.has_bitmap);
        CHECK(!s.overflow);
    }
    check_packing(atlas, slots, cfg.padding);
    CHECK_EQ(atlas.bytes_allocated(), atlas.pages().size() * 32u * 32u);
}

TEST_CASE("glyph_atlas: oversized glyph reports overflow and reset clears cache")
{
    auto face = testhelpers::load_primary();
    FontStack stack;
    if (face) {
        stack.add_face(face, "primary");
    }
    GlyphAtlas::Config cfg;
    cfg.page_width = 24;
    cfg.page_height = 24;
    cfg.padding = 1;
    cfg.max_pages = 1;
    GlyphAtlas atlas(cfg);

    const GlyphSlot big = atlas.ensure(stack, U'W', 64.0f);
    CHECK(big.valid);
    CHECK(big.overflow);
    CHECK(!big.has_bitmap);
    CHECK_EQ(atlas.overflow_count(), 1u);

    const GlyphSlot small = atlas.ensure(stack, U'A', 8.0f);
    CHECK(small.valid);
    CHECK(small.has_bitmap);
    CHECK(!small.overflow);
    CHECK_EQ(atlas.pages().size(), static_cast<std::size_t>(1));

    const uint64_t epoch_before = atlas.epoch();
    atlas.reset();
    CHECK_EQ(atlas.epoch(), epoch_before + 1);
    CHECK_EQ(atlas.pages().size(), static_cast<std::size_t>(0));
    CHECK_EQ(atlas.cached_glyph_count(), static_cast<std::size_t>(0));
    const GlyphSlot after = atlas.ensure(stack, U'B', 8.0f);
    CHECK(after.valid);
    CHECK(!after.from_cache);
    CHECK_EQ(atlas.pages().size(), static_cast<std::size_t>(1));
}

TEST_CASE("glyph_atlas: missing codepoint uses face replacement or .notdef box")
{
    // primary fixture => replacement U+FFFD.
    {
        FontStack stack;
        CHECK(stack.add_file(testhelpers::fixture_font_path("dg_fixture_primary.ttf")));
        GlyphAtlas atlas;
        const GlyphSlot missing =
            atlas.ensure(stack, 0x10FFFF, 20.0f);  // noncharacter never in a cmap
        CHECK(missing.valid);
        CHECK(missing.missing);
        CHECK(missing.replacement);
        CHECK(!missing.notdef);
        CHECK(missing.has_bitmap);
        CHECK_EQ(missing.render_codepoint, 0xFFFDu);
        // Cache returns the same slot for a different missing codepoint that
        // resolves to the same replacement glyph.
        const GlyphSlot other = atlas.ensure(stack, 0x4E2D, 20.0f);
        CHECK(other.from_cache);
        CHECK(other.missing);
        CHECK(other.replacement);
        CHECK_EQ(other.render_codepoint, 0xFFFDu);
        CHECK_EQ(other.codepoint, 0x4E2Du);
    }
    // question fixture => replacement '?'.
    {
        FontStack stack;
        CHECK(stack.add_file(testhelpers::fixture_font_path("dg_fixture_question.ttf")));
        GlyphAtlas atlas;
        const GlyphSlot missing = atlas.ensure(stack, 0x4E2D, 20.0f);
        CHECK(missing.valid);
        CHECK(missing.missing);
        CHECK(missing.replacement);
        CHECK(!missing.notdef);
        CHECK_EQ(missing.render_codepoint, static_cast<uint32_t>('?'));
    }
    // notdef fixture => `.notdef` glyph 0 hollow box; cache key must not
    // collide with a direct U+0000 request.
    {
        FontStack stack;
        CHECK(stack.add_file(testhelpers::fixture_font_path("dg_fixture_notdef.ttf")));
        GlyphAtlas atlas;
        const GlyphSlot missing = atlas.ensure(stack, 0x4E2D, 20.0f);
        CHECK(missing.valid);
        CHECK(missing.missing);
        CHECK(!missing.replacement);
        CHECK(missing.notdef);
        CHECK(missing.has_bitmap);
        CHECK_EQ(missing.render_codepoint, 0u);
        CHECK_GT(missing.rect.w, 0u);
        CHECK_GT(missing.rect.h, 0u);
        // Verify the bitmap is hollow: center pixel transparent, edge opaque.
        const AtlasPage& page = atlas.pages()[missing.rect.page];
        const auto at = [&](uint32_t x, uint32_t y) {
            return page.alpha[static_cast<std::size_t>(missing.rect.y + y) * page.width +
                              missing.rect.x + x];
        };
        CHECK_GT(at(0, 0), 0);
        CHECK_EQ(at(missing.rect.w / 2, missing.rect.h / 2), static_cast<uint8_t>(0));
        // Missing on the same face twice hits the notdef cache entry.
        const GlyphSlot again = atlas.ensure(stack, 0x65E5, 20.0f);
        CHECK(again.from_cache);
        CHECK(again.notdef);
        CHECK(again.replacement == false);
        // A direct U+0000 lookup (absent from cmap) also resolves to notdef and
        // shares the same cache entry; it is not a distinct glyph.
        const GlyphSlot nul = atlas.ensure(stack, 0, 20.0f);
        CHECK(nul.from_cache);
        CHECK(nul.missing);
        CHECK(nul.notdef);
    }
    // Empty stack: no glyph is available, no quads emitted.
    {
        FontStack empty;
        GlyphAtlas atlas;
        const GlyphSlot none = atlas.ensure(empty, U'A', 20.0f);
        CHECK(!none.valid);
        CHECK(none.missing);
        CHECK(!none.has_bitmap);
    }
}
