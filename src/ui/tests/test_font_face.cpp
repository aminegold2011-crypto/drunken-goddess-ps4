#include "test_framework.h"

#include <cstdio>
#include <string>
#include <vector>

#include "test_helpers.h"
#include "ui/font_face.h"
#include "ui/system_fonts.h"

using namespace dg::ui;

TEST_CASE("font_face: rejects invalid buffers and missing files cleanly")
{
    std::string error;
    auto tiny = FontFace::from_memory(std::vector<uint8_t>(4, 0), 0, "tiny", &error);
    CHECK(tiny == nullptr);
    CHECK(!error.empty());

    error.clear();
    auto garbage = FontFace::from_memory(std::vector<uint8_t>(64, 0xAB), 0, "garbage", &error);
    CHECK(garbage == nullptr);
    CHECK(!error.empty());

    error.clear();
    auto missing = FontFace::from_file("Z:/definitely/not/here/font.ttf", 0, &error);
    CHECK(missing == nullptr);
    CHECK(error.find("cannot open") != std::string::npos || !error.empty());

    CHECK_EQ(FontFace::count_faces(std::vector<uint8_t>(4, 0)), 0);
}

TEST_CASE("font_face: system TrueType metrics, rasterization and scaling")
{
    std::string path;
    auto face = testhelpers::load_primary(&path);
    if (!face) {
        std::printf("         [note] no system Latin font found; TrueType assertions skipped\n");
        return;
    }
    std::printf("         [note] primary test font: %s\n", path.c_str());
    CHECK_EQ(face->face_index(), 0);
    CHECK_GE(face->face_count(), 1);
    CHECK_GT(FontFace::count_faces(face->data()), 0);

    const FontMetrics m32 = face->metrics(32.0f);
    CHECK_GT(m32.ascent, 0.0f);
    CHECK_LT(m32.descent, 0.0f);
    CHECK_GE(m32.line_height, 30.0f);
    CHECK_GT(m32.units_per_em, 0.0f);
    CHECK_LE(m32.units_per_em, 16384.0f);

    const FontMetrics m16 = face->metrics(16.0f);
    CHECK_NEAR(m32.ascent, m16.ascent * 2.0f, 0.05f);
    CHECK_NEAR(m32.line_height, m16.line_height * 2.0f, 0.05f);

    RasterGlyph a32;
    CHECK(face->rasterize(U'A', 32.0f, &a32));
    CHECK_GT(a32.glyph_index, 0u);
    CHECK(a32.has_bitmap);
    CHECK_GT(a32.width, 0);
    CHECK_GT(a32.height, 0);
    CHECK_EQ(a32.bitmap.size(), static_cast<std::size_t>(a32.width * a32.height));
    CHECK_GT(a32.advance, 10.0f);
    CHECK_LT(a32.advance, 60.0f);
    CHECK_GE(a32.bearing_y, 0);
    int lit = 0;
    for (uint8_t px : a32.bitmap) {
        if (px > 0) {
            ++lit;
        }
    }
    CHECK_GT(lit, 10);

    RasterGlyph a16;
    CHECK(face->rasterize(U'A', 16.0f, &a16));
    CHECK_GT(a16.advance, 0.0f);
    CHECK_NEAR(a32.advance, a16.advance * 2.0f, 0.6f);
    CHECK_GT(a32.width, 0);

    RasterGlyph space;
    CHECK(face->rasterize(U' ', 32.0f, &space));
    CHECK(!space.has_bitmap);
    CHECK_GT(space.advance, 0.0f);

    RasterGlyph absent;
    CHECK(!face->rasterize(0x10FFFF, 32.0f, &absent));
    CHECK_EQ(face->glyph_index(0x10FFFF), 0u);
    CHECK(!face->has_codepoint(0x10FFFF));

    const float kern = face->kerning(U'A', U'V', 32.0f);
    CHECK(kern <= 0.01f);
    CHECK(kern > -20.0f);

    // Round-trip through from_memory using the loaded bytes.
    std::string err2;
    auto copy = FontFace::from_memory(face->data(), 0, "memory-copy", &err2);
    CHECK(copy != nullptr);
    CHECK(copy != nullptr && copy->debug_name() == "memory-copy");
    CHECK_NEAR(copy->metrics(32.0f).ascent, m32.ascent, 0.001f);
}

TEST_CASE("font_face: TTC face index handling when a system TTC exists")
{
    const SystemFontSet fonts = discover_system_fonts();
    std::string ttc_path;
    for (const auto& c : fonts.cjk) {
        if (c.path.size() >= 4 && c.path.substr(c.path.size() - 4) == ".ttc") {
            ttc_path = c.path;
            break;
        }
    }
    if (ttc_path.empty()) {
        std::printf("         [note] no system TTC font found; TTC index test skipped\n");
        return;
    }
    std::string error;
    auto face0 = FontFace::from_file(ttc_path, 0, &error);
    CHECK(face0 != nullptr);
    if (!face0) {
        return;
    }
    int faces = face0->face_count();
    CHECK_GE(faces, 1);
    // An out-of-range index clamps to face 0.
    auto clamped = FontFace::from_file(ttc_path, 9999, &error);
    CHECK(clamped != nullptr);
    if (clamped) {
        CHECK_EQ(clamped->face_index(), 0);
        CHECK_EQ(clamped->face_count(), faces);
    }
    std::printf("         [note] TTC %s: faces=%d\n", ttc_path.c_str(), faces);
}
