#include "test_framework.h"

#include <cstdio>
#include <string>

#include "test_helpers.h"
#include "ui/font_stack.h"

using namespace dg::ui;

TEST_CASE("font_stack: empty stack resolves every codepoint as missing")
{
    FontStack stack;
    CHECK(stack.empty());
    const ResolvedCodepoint a = stack.resolve(U'A');
    CHECK(a.missing);
    CHECK_EQ(a.face_index, kInvalidFaceIndex);
    CHECK_EQ(static_cast<uint32_t>(a.render_codepoint), 0xFFFDu);

    const ResolvedCodepoint cjk = stack.resolve(0x4E2D);
    CHECK(cjk.missing);
    CHECK_EQ(cjk.face_index, kInvalidFaceIndex);
    CHECK_EQ(static_cast<uint32_t>(cjk.render_codepoint), 0xFFFDu);

    const FontMetrics m = stack.primary_metrics(16.0f);
    CHECK_NEAR(m.line_height, 0.0f, 0.0001f);
    CHECK_NEAR(m.ascent, 0.0f, 0.0001f);
    CHECK_NEAR(m.descent, 0.0f, 0.0001f);
    CHECK_NEAR(m.units_per_em, 0.0f, 0.0001f);
    CHECK_NEAR(stack.kerning(U'A', U'V', 0u, 32.0f), 0.0f, 0.0001f);
    CHECK(stack.face(0) == nullptr);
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
    CHECK_EQ(static_cast<uint32_t>(a.render_codepoint), static_cast<uint32_t>('A'));

    // Missing glyph falls back to U+FFFD in the first face that has it, else
    // resolves to no face at all (no bitmap or '?' substitute exists).
    // U+10FFFF is a noncharacter absent from every cmap (DejaVu Sans does
    // contain a monochrome U+1F600 glyph, so an emoji is not a safe probe).
    const ResolvedCodepoint emoji = stack.resolve(0x10FFFF);
    CHECK(emoji.missing);
    CHECK_EQ(static_cast<uint32_t>(emoji.render_codepoint), 0xFFFDu);
    if (face->has_codepoint(0xFFFD)) {
        CHECK_EQ(emoji.face_index, 0u);
    } else {
        CHECK_EQ(emoji.face_index, kInvalidFaceIndex);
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

    const ResolvedCodepoint jp = stack.resolve(0x65E5);  // ?
    CHECK(!jp.missing);
    CHECK_EQ(jp.face_index, 1u);
    CHECK_EQ(static_cast<uint32_t>(jp.render_codepoint), 0x65E5u);

    // Kerning helper only applies within one face.
    CHECK_NEAR(stack.kerning(U'A', U'V', 0u, 32.0f),
               primary->kerning(U'A', U'V', 32.0f), 0.0001f);
    CHECK_NEAR(stack.kerning(U'A', U'V', 0xFFFFu, 32.0f), 0.0f, 0.0001f);
    std::printf("         [note] CJK fallback face: %s\n", cjk_path.c_str());
}
