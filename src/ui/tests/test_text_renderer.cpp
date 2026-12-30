#include "test_framework.h"

#include <cmath>
#include <cstdio>
#include <fstream>
#include <string>
#include <vector>

#include "test_helpers.h"
#include "ui/text_renderer.h"
#include "ui/utf8.h"

using namespace dg::ui;

namespace {

FontStack make_stack()
{
    return testhelpers::make_default_stack(discover_system_fonts());
}

std::size_t file_size(const std::string& path)
{
    std::ifstream in(path, std::ios::binary | std::ios::ate);
    if (!in) {
        return 0;
    }
    return static_cast<std::size_t>(in.tellg());
}

}  // namespace

TEST_CASE("text: single line measure/draw, quads, texture upload lifecycle")
{
    FontStack stack = make_stack();
    TextRenderer renderer;
    TextStyle style;
    style.pixel_size = 32.0f;

    const TextMetrics m = renderer.measure(stack, "Hello", style);
    CHECK_EQ(m.line_count, 1u);
    CHECK_EQ(m.glyph_count, 5u);
    CHECK_GT(m.width, 20.0f);
    CHECK_NEAR(m.height, m.line_height, 0.001f);
    CHECK_GT(m.quad_count, 0u);
    CHECK_EQ(m.missing_glyph_count, 0u);

    SoftwareQuadSink sink(320, 120, 0x000000FFu);
    testhelpers::RecordingSink rec(sink);
    const TextMetrics d1 = renderer.draw(rec, stack, "Hello", style, RectF{10.0f, 20.0f, 0.0f, 0.0f});
    CHECK(rec.quads.size() == static_cast<std::size_t>(d1.quad_count));
    CHECK_EQ(d1.quad_count, m.quad_count);
    CHECK_EQ(rec.creates, static_cast<int>(renderer.atlas().pages().size()));
    CHECK_GT(d1.texture_upload_count, 0u);
    CHECK_EQ(rec.updates, 0);
    CHECK_EQ(sink.draw_calls(), static_cast<uint64_t>(rec.quads.size()));
    for (const TextQuad& q : rec.quads) {
        CHECK_NE(q.texture, kInvalidTexture);
        CHECK_GT(q.w, 0.0f);
        CHECK_GT(q.h, 0.0f);
        CHECK_LT(q.u0, q.u1);
        CHECK_LT(q.v0, q.v1);
        CHECK_EQ(q.rgba, style.rgba);
        CHECK_GE(q.x, 9.0f);
        CHECK_LT(q.x, 10.0f + m.width + 40.0f);
    }

    // Second identical draw hits the atlas cache: no texture uploads.
    testhelpers::RecordingSink rec2(sink);
    const TextMetrics d2 = renderer.draw(rec2, stack, "Hello", style, RectF{10.0f, 20.0f, 0.0f, 0.0f});
    CHECK_EQ(d2.texture_upload_count, 0u);
    CHECK_EQ(rec2.creates, 0);
    CHECK_EQ(rec2.updates, 0);
    CHECK_EQ(rec2.quads.size(), rec.quads.size());

    CHECK_EQ(sink.live_textures(), static_cast<uint32_t>(renderer.atlas().pages().size()));
    renderer.release_textures(rec2);
    CHECK_EQ(sink.live_textures(), 0u);
    CHECK_EQ(rec2.destroys, rec.creates);

    // Drawing after release recreates textures.
    testhelpers::RecordingSink rec3(sink);
    const TextMetrics d3 = renderer.draw(rec3, stack, "Hello", style, RectF{10.0f, 20.0f, 0.0f, 0.0f});
    CHECK_GT(d3.texture_upload_count, 0u);
    CHECK_EQ(rec3.creates, rec.creates);
    CHECK(rec3.quads.size() == rec.quads.size());
    renderer.release_textures(rec3);
}

TEST_CASE("text: newlines, CRLF and empty paragraphs")
{
    FontStack stack = make_stack();
    TextRenderer renderer;
    TextStyle style;
    style.pixel_size = 24.0f;

    const TextMetrics empty = renderer.measure(stack, "", style);
    CHECK_EQ(empty.line_count, 0u);
    CHECK_NEAR(empty.height, 0.0f, 0.001f);
    CHECK_EQ(empty.width, 0.0f);

    const TextMetrics one = renderer.measure(stack, "A", style);
    CHECK_EQ(one.line_count, 1u);
    const TextMetrics b_only = renderer.measure(stack, "B", style);
    const float max_ab = one.width > b_only.width ? one.width : b_only.width;
    const TextMetrics two = renderer.measure(stack, "A\nB", style);
    CHECK_EQ(two.line_count, 2u);
    CHECK_NEAR(two.height, two.line_height * 2.0f, 0.001f);
    CHECK_NEAR(two.width, max_ab, 0.01f);

    const TextMetrics crlf = renderer.measure(stack, "A\r\nB\r\n", style);
    CHECK_EQ(crlf.line_count, 3u);
    CHECK_NEAR(crlf.height, crlf.line_height * 3.0f, 0.001f);

    const TextMetrics blank = renderer.measure(stack, "\n", style);
    CHECK_EQ(blank.line_count, 2u);

    const TextMetrics middle = renderer.measure(stack, "A\n\nB", style);
    CHECK_EQ(middle.line_count, 3u);
    CHECK_NEAR(middle.width, max_ab, 0.01f);
}

TEST_CASE("text: letter spacing, tab expansion and pixel snapping")
{
    FontStack stack = make_stack();
    TextRenderer renderer;
    TextStyle style;
    style.pixel_size = 24.0f;

    const TextMetrics base = renderer.measure(stack, "Hello", style);
    TextStyle spaced = style;
    spaced.letter_spacing = 2.0f;
    const TextMetrics sp = renderer.measure(stack, "Hello", spaced);
    CHECK_NEAR(sp.width - base.width, 5.0f * 2.0f, 0.02f);

    TextLayoutOptions opts;
    opts.tab_width = 4;
    const TextMetrics tabbed = renderer.measure(stack, "A\tB", style, opts);
    const TextMetrics spaces3 = renderer.measure(stack, "A   B", style);
    const TextMetrics spaces4 = renderer.measure(stack, "A    B", style);
    CHECK_NEAR(tabbed.width, spaces3.width, 0.01f);
    CHECK_LT(tabbed.width, spaces4.width);

    const TextMetrics tabbed2 = renderer.measure(stack, "AB\tC", style, opts);
    const TextMetrics spaces2 = renderer.measure(stack, "AB  C", style);
    CHECK_NEAR(tabbed2.width, spaces2.width, 0.01f);
}

TEST_CASE("text: pixel snapping on and off")
{
    FontStack stack = make_stack();
    TextRenderer renderer;
    TextStyle style;
    style.pixel_size = 17.0f;
    style.letter_spacing = 0.3f;
    SoftwareQuadSink sink(400, 120, 0x000000FFu);

    style.snap_to_pixels = true;
    testhelpers::RecordingSink snapped(sink);
    renderer.draw(snapped, stack, "iiiiii", style, RectF{10.3f, 12.7f, 0.0f, 0.0f});
    CHECK_GT(snapped.quads.size(), static_cast<std::size_t>(0));
    for (const TextQuad& q : snapped.quads) {
        CHECK_NEAR(q.x, std::round(q.x), 0.0001f);
        CHECK_NEAR(q.y, std::round(q.y), 0.0001f);
    }

    style.snap_to_pixels = false;
    testhelpers::RecordingSink free_sink(sink);
    renderer.draw(free_sink, stack, "iiiiii", style, RectF{10.3f, 12.7f, 0.0f, 0.0f});
    bool fractional = false;
    for (const TextQuad& q : free_sink.quads) {
        if (std::fabs(q.x - std::round(q.x)) > 0.05f ||
            std::fabs(q.y - std::round(q.y)) > 0.05f) {
            fractional = true;
        }
    }
    CHECK(fractional);
}

TEST_CASE("text: wrapping at spaces, long words and CJK break opportunities")
{
    FontStack stack = make_stack();
    TextRenderer renderer;
    TextStyle style;
    style.pixel_size = 20.0f;
    TextLayoutOptions opts;
    opts.max_width = 140.0f;

    const char* sentence = "The quick brown fox jumps over the lazy dog and keeps running";
    const TextMetrics single = renderer.measure(stack, sentence, style);
    const TextMetrics wrapped = renderer.measure(stack, sentence, style, opts);
    CHECK_GT(wrapped.line_count, static_cast<uint32_t>(1));
    CHECK_LT(wrapped.width, single.width);
    CHECK_LE(wrapped.width, opts.max_width + 0.05f);
    CHECK_NEAR(wrapped.height, static_cast<float>(wrapped.line_count) * wrapped.line_height, 0.01f);

    TextLayoutOptions long_opts;
    long_opts.max_width = 90.0f;
    const TextMetrics long_word =
        renderer.measure(stack, "Supercalifragilisticexpialidocious", style, long_opts);
    CHECK_GE(long_word.line_count, 2u);
    CHECK_LE(long_word.width, 90.05f);

    // CJK glyphs are individual break opportunities: 12 ideographs at 24px.
    TextStyle cjk_style;
    cjk_style.pixel_size = 24.0f;
    const std::string twelve = "\xE6\x97\xA5\xE6\x97\xA5\xE6\x97\xA5\xE6\x97\xA5\xE6\x97\xA5\xE6\x97\xA5"
                               "\xE6\x97\xA5\xE6\x97\xA5\xE6\x97\xA5\xE6\x97\xA5\xE6\x97\xA5\xE6\x97\xA5";
    const TextMetrics cjk_single = renderer.measure(stack, twelve, cjk_style);
    CHECK_GT(cjk_single.width, 0.0f);
    TextLayoutOptions cjk_opts;
    cjk_opts.max_width = cjk_single.width / 4.0f;
    const TextMetrics cjk_wrapped = renderer.measure(stack, twelve, cjk_style, cjk_opts);
    CHECK_GE(cjk_wrapped.line_count, 3u);
    CHECK_LE(cjk_wrapped.width, cjk_opts.max_width + 0.05f);

    // Explicit newlines survive wrapping.
    TextLayoutOptions wide;
    wide.max_width = 1000.0f;
    CHECK_EQ(renderer.measure(stack, "A\nB", style, wide).line_count, 2u);
}

TEST_CASE("text: horizontal and vertical alignment offsets")
{
    FontStack stack = make_stack();
    TextRenderer renderer;
    TextStyle style;
    style.pixel_size = 24.0f;
    const TextMetrics m = renderer.measure(stack, "Hi", style);
    SoftwareQuadSink sink(420, 220, 0x000000FFu);

    const auto first_quad = [&](const TextStyle& s, const RectF& box) {
        testhelpers::RecordingSink rec(sink);
        renderer.draw(rec, stack, "Hi", s, box);
        CHECK(!rec.quads.empty());
        return rec.quads.empty() ? TextQuad{} : rec.quads.front();
    };

    TextStyle left = style;
    left.h_align = TextStyle::HAlign::Left;
    TextStyle center = style;
    center.h_align = TextStyle::HAlign::Center;
    TextStyle right = style;
    right.h_align = TextStyle::HAlign::Right;
    const float box_w = m.width + 100.0f;
    const RectF box{20.0f, 10.0f, box_w, 0.0f};
    const TextQuad ql = first_quad(left, box);
    const TextQuad qc = first_quad(center, box);
    const TextQuad qr = first_quad(right, box);
    CHECK_NEAR(qc.x - ql.x, 50.0f, 1.5f);
    CHECK_NEAR(qr.x - ql.x, 100.0f, 1.5f);

    TextStyle top = style;
    top.v_align = TextStyle::VAlign::Top;
    TextStyle middle = style;
    middle.v_align = TextStyle::VAlign::Middle;
    TextStyle bottom = style;
    bottom.v_align = TextStyle::VAlign::Bottom;
    const RectF vbox{20.0f, 10.0f, 0.0f, 120.0f};
    const TextQuad qt = first_quad(top, vbox);
    const TextQuad qm = first_quad(middle, vbox);
    const TextQuad qb = first_quad(bottom, vbox);
    CHECK_NEAR(qm.y - qt.y, (120.0f - m.height) * 0.5f, 1.5f);
    CHECK_NEAR(qb.y - qt.y, 120.0f - m.height, 1.5f);
}

TEST_CASE("text: tint color blending and alpha")
{
    FontStack stack = make_stack();
    TextRenderer renderer;
    TextStyle style;
    style.pixel_size = 40.0f;
    style.rgba = 0xFF0000FFu;  // opaque red
    SoftwareQuadSink sink(160, 80, 0xFFFFFFFFu);
    testhelpers::RecordingSink rec(sink);
    const TextMetrics m = renderer.draw(rec, stack, "M", style, RectF{10.0f, 10.0f, 0.0f, 0.0f});
    CHECK_GT(m.quad_count, 0u);
    int red_pixels = 0;
    int pure_white = 0;
    const auto& px = sink.pixels();
    for (std::size_t i = 0; i < px.size(); i += 4) {
        CHECK_EQ(px[i + 3], static_cast<uint8_t>(255));
        if (px[i] > 200 && px[i + 1] < 160 && px[i + 2] < 160) {
            ++red_pixels;
        }
        if (px[i] == 255 && px[i + 1] == 255 && px[i + 2] == 255) {
            ++pure_white;
        }
    }
    CHECK_GT(red_pixels, 20);
    CHECK_GT(pure_white, 1000);  // background outside the glyph stays white
}

TEST_CASE("text: missing glyph and bitmap fallback counters")
{
    FontStack empty_stack;
    TextRenderer renderer;
    TextStyle style;
    style.pixel_size = 16.0f;
    const TextMetrics bm = renderer.measure(empty_stack, "AB\xE4\xB8\xAD", style);
    CHECK_EQ(bm.glyph_count, 3u);
    CHECK_EQ(bm.missing_glyph_count, 1u);
    CHECK_EQ(bm.bitmap_fallback_count, 3u);
    CHECK_EQ(bm.quad_count, 3u);

    auto face = testhelpers::load_primary();
    if (face) {
        FontStack latin;
        latin.add_face(face, "latin");
        if (!face->has_codepoint(0x4E2D)) {
            const TextMetrics lat = renderer.measure(latin, "A\xE4\xB8\xAD" "B", style);
            CHECK_EQ(lat.glyph_count, 3u);
            CHECK_EQ(lat.missing_glyph_count, 1u);
            CHECK_EQ(lat.quad_count, 3u);
            if (face->has_codepoint(0xFFFD)) {
                CHECK_EQ(lat.bitmap_fallback_count, 0u);
            } else {
                CHECK_EQ(lat.bitmap_fallback_count, 1u);
            }
        }
    }
}

TEST_CASE("text: atlas reset forces texture destruction and re-upload")
{
    FontStack stack = make_stack();
    TextRenderer renderer;
    TextStyle style;
    style.pixel_size = 28.0f;
    SoftwareQuadSink sink(320, 100, 0x000000FFu);
    testhelpers::RecordingSink rec(sink);
    renderer.draw(rec, stack, "Atlas reset test", style, RectF{8.0f, 8.0f, 0.0f, 0.0f});
    const int old_pages = rec.creates;
    CHECK_GT(old_pages, 0);
    CHECK_EQ(sink.live_textures(), static_cast<uint32_t>(old_pages));
    const std::size_t first_quads = rec.quads.size();

    renderer.atlas().reset();
    const TextMetrics m2 =
        renderer.draw(rec, stack, "Atlas reset test", style, RectF{8.0f, 8.0f, 0.0f, 0.0f});
    CHECK_EQ(rec.destroys, old_pages);
    CHECK_GE(rec.creates, old_pages + 1);
    CHECK_GT(m2.texture_upload_count, 0u);
    CHECK_EQ(sink.live_textures(), static_cast<uint32_t>(renderer.atlas().pages().size()));
    CHECK(rec.quads.size() == first_quads * 2);
    // New atlas is repacked identically -> quad streams match.
    for (std::size_t i = 0; i < first_quads; ++i) {
        CHECK_NEAR(rec.quads[i].x, rec.quads[first_quads + i].x, 0.0001f);
        CHECK_NEAR(rec.quads[i].y, rec.quads[first_quads + i].y, 0.0001f);
        CHECK_NEAR(rec.quads[i].u0, rec.quads[first_quads + i].u0, 0.0001f);
    }
    renderer.release_textures(rec);
}

TEST_CASE("text: deterministic embedded-font frame and golden FNV-1a hash")
{
    FontStack bitmap_only;
    TextRenderer renderer;
    TextStyle style;
    style.pixel_size = 24.0f;
    style.rgba = 0xF0E0B0FFu;
    const std::string text = "DGPS4 d05 FONT ATLAS 0123456789";
    TextLayoutOptions opts;

    SoftwareQuadSink a(480, 120, 0x101828FFu);
    SoftwareQuadSink b(480, 120, 0x101828FFu);
    TextRenderer r2;
    const TextMetrics ma = renderer.draw(a, bitmap_only, text, style, RectF{12.0f, 14.0f, 0.0f, 0.0f}, opts);
    r2.draw(b, bitmap_only, text, style, RectF{12.0f, 14.0f, 0.0f, 0.0f}, opts);
    CHECK_EQ(ma.missing_glyph_count, 0u);
    CHECK_EQ(ma.bitmap_fallback_count, 27u);  // 27 non-space characters
    CHECK_EQ(ma.quad_count, 27u);
    CHECK_EQ(a.fnv1a64(), b.fnv1a64());
    CHECK_EQ(a.pixels(), b.pixels());

    std::printf("         [note] embedded-bitmap frame fnv1a64=%016llx\n",
                static_cast<unsigned long long>(a.fnv1a64()));
    // Golden constant for the deterministic embedded bitmap render (see report).
    const uint64_t golden = 0xA0741F41BC73D5E5ull;  // verified on host (MingGW g++ 14.2, x64)
    if (golden != 0) {
        CHECK_EQ(a.fnv1a64(), golden);
    }

    if (!testfw::out_dir().empty()) {
        const std::string ppm = testfw::out_dir() + "/d05_unit_bitmap.ppm";
        CHECK(a.write_ppm(ppm));
        CHECK_EQ(file_size(ppm), static_cast<std::size_t>(480 * 120 * 3 + 15));
        CHECK_GT(file_size(ppm), static_cast<std::size_t>(0));
    }
    renderer.release_textures(a);
}

TEST_CASE("text: layout scratch reuse matches fresh renderer across alternating calls")
{
    FontStack stack = make_stack();
    TextRenderer reused;
    TextRenderer fresh;
    TextStyle style;
    style.pixel_size = 24.0f;
    TextLayoutOptions options;
    options.max_width = 140.0f;

    SoftwareQuadSink reused_sink(240, 160, 0x00000000u);
    SoftwareQuadSink fresh_sink(240, 160, 0x00000000u);
    testhelpers::RecordingSink rec_reused(reused_sink);
    testhelpers::RecordingSink rec_fresh(fresh_sink);

    const std::string long_text =
        "Wrap this line with a longword and \xE6\x97\xA5\xE6\x9C\xAC\xE8\xAA\x9E "
        "text\nsecond line";
    const std::string short_text = "Hi";
    const std::string empty_text = "";
    const std::vector<std::string> calls = {
        long_text, short_text, empty_text, long_text, short_text, long_text,
    };

    for (const std::string& text : calls) {
        const TextMetrics ma = reused.measure(stack, text, style, options);
        const TextMetrics mb = fresh.measure(stack, text, style, options);
        CHECK_EQ(ma.line_count, mb.line_count);
        CHECK_EQ(ma.glyph_count, mb.glyph_count);
        CHECK_EQ(ma.quad_count, mb.quad_count);
        CHECK_EQ(ma.missing_glyph_count, mb.missing_glyph_count);
        CHECK_EQ(ma.line_height, mb.line_height);
        CHECK_NEAR(ma.width, mb.width, 0.001f);
        CHECK_NEAR(ma.height, mb.height, 0.001f);

        const std::size_t before_reused = rec_reused.quads.size();
        const std::size_t before_fresh = rec_fresh.quads.size();
        const TextMetrics da = reused.draw(rec_reused, stack, text, style,
                                           RectF{4.0f, 4.0f, 0.0f, 0.0f}, options);
        const TextMetrics db = fresh.draw(rec_fresh, stack, text, style,
                                          RectF{4.0f, 4.0f, 0.0f, 0.0f}, options);
        CHECK_EQ(da.quad_count, db.quad_count);
        CHECK_EQ(da.line_count, db.line_count);
        CHECK_EQ(da.glyph_count, db.glyph_count);
        CHECK_NEAR(da.width, db.width, 0.001f);
        CHECK_NEAR(da.height, db.height, 0.001f);
        CHECK_EQ(rec_reused.quads.size() - before_reused,
                 rec_fresh.quads.size() - before_fresh);
        const std::size_t produced = rec_reused.quads.size() - before_reused;
        for (std::size_t i = 0; i < produced; ++i) {
            const TextQuad& qa = rec_reused.quads[before_reused + i];
            const TextQuad& qb = rec_fresh.quads[before_fresh + i];
            CHECK_EQ(qa.texture, qb.texture);
            CHECK_EQ(qa.rgba, qb.rgba);
            CHECK_EQ(qa.x, qb.x);
            CHECK_EQ(qa.y, qb.y);
            CHECK_EQ(qa.w, qb.w);
            CHECK_EQ(qa.h, qb.h);
            CHECK_EQ(qa.u0, qb.u0);
            CHECK_EQ(qa.v0, qb.v0);
            CHECK_EQ(qa.u1, qb.u1);
            CHECK_EQ(qa.v1, qb.v1);
        }
    }
    CHECK_EQ(reused_sink.pixels(), fresh_sink.pixels());
    reused.release_textures(rec_reused);
    fresh.release_textures(rec_fresh);
}

TEST_CASE("text: deterministic system-font render and PPM artifact")
{
    FontStack stack = make_stack();
    TextRenderer renderer;
    TextStyle style;
    style.pixel_size = 30.0f;
    const std::string text =
        "Drunken Goddess Reflux 0123456789 "
        "\xE6\x97\xA5\xE6\x9C\xAC\xE8\xAA\x9E";
    SoftwareQuadSink a(560, 140, 0x0B1020FFu);
    SoftwareQuadSink b(560, 140, 0x0B1020FFu);
    const TextMetrics m = renderer.draw(a, stack, text, style, RectF{16.0f, 20.0f, 0.0f, 0.0f});
    TextRenderer r2;
    r2.draw(b, stack, text, style, RectF{16.0f, 20.0f, 0.0f, 0.0f});
    CHECK_GT(m.quad_count, 10u);
    CHECK_EQ(a.fnv1a64(), b.fnv1a64());
    CHECK_EQ(a.pixels(), b.pixels());
    std::printf("         [note] system-font frame fnv1a64=%016llx quads=%u missing=%u pages=%zu\n",
                static_cast<unsigned long long>(a.fnv1a64()), m.quad_count,
                m.missing_glyph_count, renderer.atlas().pages().size());
    if (!testfw::out_dir().empty()) {
        const std::string ppm = testfw::out_dir() + "/d05_unit_ttf.ppm";
        CHECK(a.write_ppm(ppm));
        CHECK_EQ(file_size(ppm), static_cast<std::size_t>(560 * 140 * 3 + 15));
    }
    renderer.release_textures(a);
}
