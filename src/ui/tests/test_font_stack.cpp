#include "test_framework.h"

#include <cstdio>
#include <string>

#include "test_helpers.h"
#include "ui/bitmap_fallback_font.h"
#include "ui/font_stack.h"

using namespace dg::ui;

TEST_CASE("font_stack: empty stack resolves ASCII via bitmap and misses non-ASCII")
{
    FontStack stack;
    CHECK(stack.empty());
    const ResolvedCodepoint a = stack.resolve(U'A');
    CHECK(a.via_bitmap);
    CHECK(!a.missing);
    CHECK_EQ(a.face_index, kBitmapFaceIndex);
    CHECK_EQ(static_cast<uint32_t>(a.render_codepoint), static_cast<uint32_t>('A'));

    const ResolvedCodepoint cjk = stack.resolve(0x4E2D);
    CHECK(cjk.missing);
    CHECK(cjk.via_bitmap);
    CHECK_EQ(cjk.face_index, kBitmapFaceIndex);
    CHECK_EQ(static_cast<uint32_t>(cjk.render_codepoint), static_cast<uint32_t>('?'));

    const FontMetrics m = stack.primary_metrics(16.0f);
    CHECK_NEAR(m.line_height, 18.0f, 0.001f);  // 9 * scale(2)
    CHECK_NEAR(m.ascent, 14.0f, 0.001f);
    CHECK_NEAR(m.descent, -4.0f, 0.001f);
}

TEST_CASE("font_stack: add_file error handling and primary priority")
{
    FontStack stack;
    std::string error;
    CHECK(!stack.add_file("Z:/no/such/font.ttf", 0, &error));
    CHECK(!error.empty());
    CHECK_EQ(stack.size(), static_cast<std::size_t>(0));

    auto face = testhelpers::load_primary();
    if (!face) {
        std::printf("         [note] no system Latin font; priority test skipped\n");
        return;
    }
    const uint32_t idx0 = stack.add_face(face, "primary");
    CHECK_EQ(idx0, 0u);
    const uint32_t idx1 = stack.add_face(face, "duplicate");
    CHECK_EQ(idx1, 1u);
    CHECK_EQ(stack.size(), static_cast<std::size_t>(2));
    CHECK(stack.face(0) == face);
    CHECK(stack.face(99) == nullptr);

    const ResolvedCodepoint a = stack.resolve(U'A');
    CHECK_EQ(a.face_index, 0u);
    CHECK(!a.missing);
    CHECK(!a.via_bitmap);
    CHECK_EQ(static_cast<uint32_t>(a.render_codepoint), static_cast<uint32_t>('A'));

    // Missing glyph falls back to U+FFFD in the font when present, else '?'.
    // U+10FFFF is a noncharacter absent from every cmap (DejaVu Sans does
    // contain a monochrome U+1F600 glyph, so an emoji is not a safe probe).
    const ResolvedCodepoint emoji = stack.resolve(0x10FFFF);
    CHECK(emoji.missing);
    if (face->has_codepoint(0xFFFD)) {
        CHECK(!emoji.via_bitmap);
        CHECK_EQ(emoji.face_index, 0u);
        CHECK_EQ(static_cast<uint32_t>(emoji.render_codepoint), 0xFFFDu);
    } else {
        CHECK(emoji.via_bitmap);
        CHECK_EQ(static_cast<uint32_t>(emoji.render_codepoint), static_cast<uint32_t>('?'));
    }
}

TEST_CASE("font_stack: CJK codepoint falls through primary to CJK fallback face")
{
    auto primary = testhelpers::load_primary();
    if (!primary) {
        std::printf("         [note] no system Latin font; fallback test skipped\n");
        return;
    }
    const SystemFontSet fonts = discover_system_fonts();
    std::string cjk_path;
    auto cjk = testhelpers::load_cjk(fonts, &cjk_path);
    if (!cjk) {
        std::printf("         [note] no system CJK font; CJK fallback assertions skipped\n");
        return;
    }
    if (primary->has_codepoint(0x65E5)) {
        std::printf("         [note] primary font already covers CJK; skipping chain check\n");
        return;
    }

    FontStack stack;
    stack.add_face(primary, "latin");
    stack.add_face(cjk, "cjk");
    const ResolvedCodepoint latin = stack.resolve(U'A');
    CHECK_EQ(latin.face_index, 0u);
    CHECK(!latin.missing);

    const ResolvedCodepoint jp = stack.resolve(0x65E5);  // 日
    CHECK(!jp.missing);
    CHECK(!jp.via_bitmap);
    CHECK_EQ(jp.face_index, 1u);
    CHECK_EQ(static_cast<uint32_t>(jp.render_codepoint), 0x65E5u);

    // Kerning helper only applies within one face.
    CHECK_NEAR(stack.kerning(U'A', U'V', 0u, 32.0f),
               primary->kerning(U'A', U'V', 32.0f), 0.0001f);
    CHECK_NEAR(stack.kerning(U'A', U'V', kBitmapFaceIndex, 32.0f), 0.0f, 0.0001f);
    std::printf("         [note] CJK fallback face: %s\n", cjk_path.c_str());
}
