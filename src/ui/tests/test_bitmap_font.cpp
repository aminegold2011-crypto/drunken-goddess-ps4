#include "test_framework.h"

#include "test_helpers.h"
#include "ui/bitmap_fallback_font.h"
#include "ui/font_stack.h"
#include "ui/glyph_atlas.h"
#include "ui/text_renderer.h"

using namespace dg::ui;

TEST_CASE("bitmap fallback: glyph table covers ASCII 0x20..0x7E")
{
    CHECK(bitmap_font::has_glyph(U' '));
    CHECK(bitmap_font::has_glyph(U'~'));
    CHECK(!bitmap_font::has_glyph(U'\x1F'));
    CHECK(!bitmap_font::has_glyph(U'\x7F'));
    CHECK(!bitmap_font::has_glyph(0x4E2D));
    CHECK(bitmap_font::glyph_rows(U' ') != nullptr);
    for (int r = 0; r < bitmap_font::kGlyphHeight; ++r) {
        CHECK_EQ(bitmap_font::glyph_rows(U' ')[r], static_cast<uint8_t>(0));
    }
    int non_zero = 0;
    for (int r = 0; r < bitmap_font::kGlyphHeight; ++r) {
        if (bitmap_font::glyph_rows(U'A')[r] != 0) {
            ++non_zero;
        }
    }
    CHECK_GT(non_zero, 3);
}

TEST_CASE("bitmap fallback: pixel size scaling and metrics")
{
    CHECK_EQ(bitmap_font::scale_for_pixel_size(1.0f), 1);
    CHECK_EQ(bitmap_font::scale_for_pixel_size(0.0f), 1);
    CHECK_EQ(bitmap_font::scale_for_pixel_size(-5.0f), 1);
    CHECK_EQ(bitmap_font::scale_for_pixel_size(7.9f), 1);
    CHECK_EQ(bitmap_font::scale_for_pixel_size(16.0f), 2);
    CHECK_EQ(bitmap_font::scale_for_pixel_size(24.0f), 3);
    const bitmap_font::Metrics m = bitmap_font::metrics_for_scale(2);
    CHECK_EQ(m.width, 10);
    CHECK_EQ(m.height, 14);
    CHECK_EQ(m.advance, 12);
    CHECK_EQ(m.bearing_x, 0);
    CHECK_EQ(m.bearing_y, 14);
    CHECK_EQ(m.line_height, 18);
}

TEST_CASE("bitmap fallback: atlas slots and full text draw with no TrueType faces")
{
    FontStack empty;
    GlyphAtlas atlas;
    const GlyphSlot a = atlas.ensure(empty, U'A', 16.0f);
    CHECK(a.valid);
    CHECK(a.has_bitmap);
    CHECK(a.via_bitmap);
    CHECK(!a.missing);
    CHECK_EQ(a.face_index, kBitmapFaceIndex);
    CHECK_EQ(a.rect.w, 10u);
    CHECK_EQ(a.rect.h, 14u);
    CHECK_NEAR(a.bearing_y, 14.0f, 0.001f);
    CHECK_NEAR(a.advance, 12.0f, 0.001f);
    CHECK_EQ(atlas.pages().size(), static_cast<std::size_t>(1));

    const GlyphSlot space = atlas.ensure(empty, U' ', 16.0f);
    CHECK(space.valid);
    CHECK(!space.has_bitmap);
    CHECK_NEAR(space.advance, 12.0f, 0.001f);

    TextRenderer renderer;
    SoftwareQuadSink sink(240, 80, 0x101010FFu);
    testhelpers::RecordingSink rec(sink);
    TextStyle style;
    style.pixel_size = 16.0f;
    const TextMetrics m = renderer.draw(rec, empty, "AB 12", style, RectF{4, 4, 0, 0});
    CHECK_EQ(m.glyph_count, 5u);
    CHECK_EQ(m.bitmap_fallback_count, 4u);
    CHECK_EQ(m.missing_glyph_count, 0u);
    CHECK_EQ(m.quad_count, 4u);
    CHECK_EQ(rec.quads.size(), static_cast<std::size_t>(4));
    CHECK_GT(m.width, 0.0f);
    CHECK_NEAR(m.height, m.line_height, 0.001f);
    // Drawn pixels differ from the background.
    bool changed = false;
    for (std::size_t i = 0; i < sink.pixels().size(); i += 4) {
        if (sink.pixels()[i] != 0x10 || sink.pixels()[i + 1] != 0x10 ||
            sink.pixels()[i + 2] != 0x10) {
            changed = true;
            break;
        }
    }
    CHECK(changed);

    // Non-ASCII on the bitmap-only stack falls back to '?' and is counted missing.
    const TextMetrics miss = renderer.measure(empty, "\xE4\xB8\xAD", style);
    CHECK_EQ(miss.missing_glyph_count, 1u);
    CHECK_EQ(miss.bitmap_fallback_count, 1u);
    CHECK_EQ(miss.quad_count, 1u);
    const GlyphSlot missing_slot = renderer.atlas().ensure(empty, 0x4E2D, 16.0f);
    CHECK(missing_slot.missing);
    CHECK(missing_slot.via_bitmap);
    CHECK_EQ(missing_slot.render_codepoint, static_cast<uint32_t>('?'));
}
