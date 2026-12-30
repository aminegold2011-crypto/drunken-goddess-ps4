#include "test_framework.h"

#include <cstdio>
#include <string>

#include "test_helpers.h"
#include "ui/font_stack.h"

using namespace dg::ui;

TEST_CASE("font_stack: empty stack has no glyphs and zero metrics")
{
    FontStack stack;
    CHECK(stack.empty());
    const ResolvedCodepoint a = stack.resolve(U'A');
    CHECK(a.missing);
    CHECK(!a.replacement);
    CHECK(!a.notdef);
    CHECK_EQ(a.face_index, kInvalidFaceIndex);
    CHECK_EQ(static_cast<uint32_t>(a.render_codepoint), 0u);

    const FontMetrics m = stack.primary_metrics(16.0f);
    CHECK_NEAR(m.line_height, 0.0f, 0.001f);
    CHECK_NEAR(m.ascent, 0.0f, 0.001f);
    CHECK_NEAR(m.descent, 0.0f, 0.001f);
}

TEST_CASE("font_stack: fixture metrics and direct cmap lookup")
{
    FontStack stack = testhelpers::make_fixture_stack();
    CHECK_EQ(stack.size(), static_cast<std::size_t>(3));
    const FontMetrics m = stack.primary_metrics(20.0f);
    CHECK_NEAR(m.ascent, 16.0f, 0.001f);
    CHECK_NEAR(m.descent, -4.0f, 0.001f);
    CHECK_NEAR(m.line_gap, 0.0f, 0.001f);
    CHECK_NEAR(m.line_height, 20.0f, 0.001f);
    CHECK_NEAR(m.units_per_em, 1000.0f, 0.001f);

    const ResolvedCodepoint a = stack.resolve(U'A');
    CHECK_EQ(a.face_index, 0u);
    CHECK(!a.missing);
    CHECK(!a.replacement);
    CHECK(!a.notdef);
    CHECK_EQ(static_cast<uint32_t>(a.render_codepoint), static_cast<uint32_t>('A'));

    // U+FFFD is in the primary face's cmap => direct, not replacement.
    const ResolvedCodepoint repl = stack.resolve(0xFFFD);
    CHECK_EQ(repl.face_index, 0u);
    CHECK(!repl.missing);
    CHECK(!repl.replacement);
    CHECK_EQ(static_cast<uint32_t>(repl.render_codepoint), 0xFFFDu);

    // '?' is in the primary face's ASCII cmap => direct glyph in face 0.
    const ResolvedCodepoint q = stack.resolve(U'?');
    CHECK_EQ(q.face_index, 0u);
    CHECK(!q.missing);
    CHECK(!q.replacement);
    CHECK_EQ(static_cast<uint32_t>(q.render_codepoint), static_cast<uint32_t>('?'));
}

TEST_CASE("font_stack: original replacement policy and .notdef fallback")
{
    // primary fixture: U+FFFD in cmap => derived candidate order picks U+FFFD.
    {
        FontStack stack;
        CHECK(stack.add_file(testhelpers::fixture_font_path("dg_fixture_primary.ttf")));
        const ResolvedCodepoint miss = stack.resolve(0x10FFFF);
        CHECK(miss.missing);
        CHECK(miss.replacement);
        CHECK(!miss.notdef);
        CHECK_EQ(miss.face_index, 0u);
        CHECK_EQ(static_cast<uint32_t>(miss.render_codepoint), 0xFFFDu);
    }
    // question fixture: no U+FFFD, '?' present => derived order picks '?'.
    {
        FontStack stack;
        CHECK(stack.add_file(testhelpers::fixture_font_path("dg_fixture_question.ttf")));
        const ResolvedCodepoint miss = stack.resolve(0x4E2D);
        CHECK(miss.missing);
        CHECK(miss.replacement);
        CHECK(!miss.notdef);
        CHECK_EQ(miss.face_index, 0u);
        CHECK_EQ(static_cast<uint32_t>(miss.render_codepoint), static_cast<uint32_t>('?'));
    }
    // notdef fixture: neither U+FFFD nor '?' in cmap => glyph 0 .notdef box.
    {
        FontStack stack;
        CHECK(stack.add_file(testhelpers::fixture_font_path("dg_fixture_notdef.ttf")));
        CHECK(!stack.face(0)->has_codepoint(U'?'));
        const ResolvedCodepoint miss = stack.resolve(0x4E2D);
        CHECK(miss.missing);
        CHECK(!miss.replacement);
        CHECK(miss.notdef);
        CHECK_EQ(miss.face_index, 0u);
        CHECK_EQ(static_cast<uint32_t>(miss.render_codepoint), 0u);
    }
    // Explicit manifest policy overrides derived candidates.
    {
        FontStack stack;
        FontReplacementPolicy explicit_none;
        explicit_none.explicit_policy = true;
        explicit_none.has_replacement = false;
        stack.add_file(testhelpers::fixture_font_path("dg_fixture_primary.ttf"), 0, nullptr,
                       explicit_none);
        const ResolvedCodepoint miss = stack.resolve(0x10FFFF);
        CHECK(miss.missing);
        CHECK(!miss.replacement);
        CHECK(miss.notdef);
        CHECK_EQ(static_cast<uint32_t>(miss.render_codepoint), 0u);

        FontStack stack2;
        FontReplacementPolicy explicit_q;
        explicit_q.explicit_policy = true;
        explicit_q.has_replacement = true;
        explicit_q.replacement_codepoint = U'?';
        stack2.add_file(testhelpers::fixture_font_path("dg_fixture_primary.ttf"), 0, nullptr,
                        explicit_q);
        const ResolvedCodepoint miss2 = stack2.resolve(0x10FFFF);
        CHECK(miss2.missing);
        CHECK(miss2.replacement);
        CHECK(!miss2.notdef);
        CHECK_EQ(static_cast<uint32_t>(miss2.render_codepoint), static_cast<uint32_t>('?'));
    }
    // Fallback face is the first stack face: notdef fixture first => box even
    // though a later face has '?'.
    {
        FontStack stack;
        stack.add_file(testhelpers::fixture_font_path("dg_fixture_notdef.ttf"));
        stack.add_file(testhelpers::fixture_font_path("dg_fixture_question.ttf"));
        const ResolvedCodepoint direct = stack.resolve(U'?');
        CHECK_EQ(direct.face_index, 1u);
        CHECK(!direct.missing);
        const ResolvedCodepoint miss = stack.resolve(0x4E2D);
        CHECK(miss.missing);
        CHECK(miss.notdef);
        CHECK_EQ(miss.face_index, 0u);
    }
}

TEST_CASE("font_stack: add_file error handling and primary priority")
{
    FontStack stack;
    std::string error;
    CHECK(!stack.add_file("Z:/no/such/font.ttf", 0, &error));
    CHECK(!error.empty());
    CHECK_EQ(stack.size(), static_cast<std::size_t>(0));

    auto face = testhelpers::load_primary();
    CHECK(face != nullptr);
    if (!face) {
        return;
    }
    const uint32_t idx0 = stack.add_face(face, "primary");
    CHECK_EQ(idx0, 0u);
    const uint32_t idx1 = stack.add_face(face, "duplicate");
    CHECK_EQ(idx1, 1u);
    CHECK_EQ(stack.size(), static_cast<std::size_t>(2));
    CHECK(stack.face(0) == face);
    CHECK(stack.face(99) == nullptr);
    CHECK_EQ(stack.entry(0).name, std::string("primary"));
    CHECK_EQ(stack.add_face(nullptr), kInvalidFaceIndex);

    const ResolvedCodepoint a = stack.resolve(U'A');
    CHECK_EQ(a.face_index, 0u);
    CHECK(!a.missing);
    CHECK(!a.replacement);
    CHECK(!a.notdef);
    CHECK_EQ(static_cast<uint32_t>(a.render_codepoint), static_cast<uint32_t>('A'));

    // Missing glyph falls back to the primary face's replacement U+FFFD.
    const ResolvedCodepoint emoji = stack.resolve(0x10FFFF);
    CHECK(emoji.missing);
    CHECK(emoji.replacement);
    CHECK(!emoji.notdef);
    CHECK_EQ(emoji.face_index, 0u);
    CHECK_EQ(static_cast<uint32_t>(emoji.render_codepoint), 0xFFFDu);

    // Kerning only within a valid face; fixture has no kern table.
    CHECK_NEAR(stack.kerning(U'A', U'V', 0u, 32.0f), 0.0f, 0.0001f);
    CHECK_NEAR(stack.kerning(U'A', U'V', kInvalidFaceIndex, 32.0f), 0.0f, 0.0001f);
}
