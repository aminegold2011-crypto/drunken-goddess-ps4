// Tests for the wave-5 real-asset 2D UI renderer:
//   * render/texture_decode (packed BCn/BGRA8/R8 sizing + bcdec decoding),
//   * UiTextureIndex (committed UE brush -> dgpack index),
//   * AtlasManifest / FontAtlasRuntime (committed prebaked font atlas),
//   * RealScreenRenderer + DgTextureLibrary over the converted bundle
//     (asset-dependent integration checks skip cleanly when the bundle or
//     baked atlas pages are not present on the machine).
#include "test_framework.h"

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <memory>
#include <string>
#include <vector>

#if defined(DG_UI_HAVE_D04_RENDERER)
#include "render/texture_decode.h"
#endif

#if defined(DG_UI_HAVE_REAL_ASSETS)
#include "render/renderer.h"
#include "ui/d04_render_sink.h"
#include "ui/real/dg_texture_library.h"
#include "ui/real/font_atlas_manifest.h"
#include "ui/real/font_atlas_runtime.h"
#include "ui/real/real_screen_renderer.h"
#include "ui/real/ui_texture_index.h"
#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_screen_runtime.h"
#include "ui/software_quad_sink.h"
#endif

using namespace dg::ui;

#ifndef DG_UI_REPO_ROOT
#define DG_UI_REPO_ROOT "."
#endif

namespace {

std::string repo_path(const char* rel)
{
    return std::string(DG_UI_REPO_ROOT) + "/" + rel;
}

bool file_exists(const std::string& path)
{
    std::ifstream in(path, std::ios::binary);
    return static_cast<bool>(in);
}

}  // namespace

#if defined(DG_UI_HAVE_D04_RENDERER)

TEST_CASE("texture_decode: packed storage sizes, format names and validation")
{
    using namespace dg::render;

    CHECK_EQ(static_cast<int>(TextureFormat::RGBA8), 0);
    CHECK_EQ(static_cast<int>(TextureFormat::BC7), 6);
    CHECK_EQ(texture_storage_size(2, 3, TextureFormat::RGBA8), 24u);
    CHECK_EQ(texture_storage_size(2, 3, TextureFormat::RGB8), 18u);
    CHECK_EQ(texture_storage_size(2, 3, TextureFormat::BGRA8), 24u);
    CHECK_EQ(texture_storage_size(2, 3, TextureFormat::R8), 6u);
    // BCn: ceil(w/4) * ceil(h/4) blocks, 8 bytes (BC1) or 16 bytes (BC3/BC7).
    CHECK_EQ(texture_storage_size(5, 5, TextureFormat::BC1), 32u);
    CHECK_EQ(texture_storage_size(5, 5, TextureFormat::BC3), 64u);
    CHECK_EQ(texture_storage_size(5, 5, TextureFormat::BC7), 64u);
    CHECK_EQ(texture_storage_size(940, 164, TextureFormat::BC7),
             static_cast<std::uint64_t>(235) * 41 * 16);
    CHECK_EQ(texture_storage_size(0, 5, TextureFormat::RGBA8), 0u);
    CHECK_EQ(texture_storage_size(5, 0, TextureFormat::BC7), 0u);
    CHECK_EQ(texture_storage_size(4, 4, static_cast<TextureFormat>(9)), 0u);

    CHECK(is_supported_texture_format(TextureFormat::R8));
    CHECK(is_supported_texture_format(TextureFormat::BC7));
    CHECK(!is_supported_texture_format(static_cast<TextureFormat>(9)));

    TextureFormat fmt = TextureFormat::RGBA8;
    CHECK(parse_texture_format("bc7", &fmt) && fmt == TextureFormat::BC7);
    CHECK(parse_texture_format("BC3", &fmt) && fmt == TextureFormat::BC3);
    CHECK(parse_texture_format("dxt1", &fmt) && fmt == TextureFormat::BC1);
    CHECK(parse_texture_format("dxt5", &fmt) && fmt == TextureFormat::BC3);
    CHECK(parse_texture_format("pf_bc7", &fmt) && fmt == TextureFormat::BC7);
    CHECK(parse_texture_format("bgra8", &fmt) && fmt == TextureFormat::BGRA8);
    CHECK(parse_texture_format("R8", &fmt) && fmt == TextureFormat::R8);
    CHECK(parse_texture_format("rgba8", &fmt) && fmt == TextureFormat::RGBA8);
    CHECK(parse_texture_format("rgb8", &fmt) && fmt == TextureFormat::RGB8);
    CHECK(!parse_texture_format("astc4x4", &fmt));
    CHECK(!parse_texture_format("bc7", nullptr));
}

TEST_CASE("texture_decode: linear and BCn decoders produce straight-alpha RGBA8")
{
    using namespace dg::render;
    std::vector<std::uint8_t> out;
    std::string err;

    // RGBA8 copy.
    const std::uint8_t rgba[4] = {1, 2, 3, 4};
    CHECK(decode_texture_rgba8(TextureFormat::RGBA8, 1, 1, rgba, sizeof(rgba), &out, &err));
    CHECK(out == std::vector<std::uint8_t>({1, 2, 3, 4}));

    // RGB8 expands with alpha 255.
    const std::uint8_t rgb[3] = {10, 20, 30};
    CHECK(decode_texture_rgba8(TextureFormat::RGB8, 1, 1, rgb, sizeof(rgb), &out, &err));
    CHECK(out == std::vector<std::uint8_t>({10, 20, 30, 255}));

    // BGRA8 swaps R/B and keeps alpha.
    const std::uint8_t bgra[8] = {10, 20, 30, 40, 50, 60, 70, 80};
    CHECK(decode_texture_rgba8(TextureFormat::BGRA8, 2, 1, bgra, sizeof(bgra), &out, &err));
    CHECK(out == std::vector<std::uint8_t>({30, 20, 10, 40, 70, 60, 50, 80}));

    // R8 expands to white RGB with the coverage byte as alpha.
    const std::uint8_t r8[2] = {0, 200};
    CHECK(decode_texture_rgba8(TextureFormat::R8, 2, 1, r8, sizeof(r8), &out, &err));
    CHECK(out == std::vector<std::uint8_t>({255, 255, 255, 0, 255, 255, 255, 200}));

    // BC1: one block with color0 = color1 = pure red (0xF800), all indices 0.
    // A 2x2 target crops the 4x4 block and consumes exactly 8 bytes.
    const std::uint8_t bc1[8] = {0x00, 0xF8, 0x00, 0xF8, 0x00, 0x00, 0x00, 0x00};
    CHECK(decode_texture_rgba8(TextureFormat::BC1, 2, 2, bc1, sizeof(bc1), &out, &err));
    CHECK_EQ(out.size(), 16u);
    for (std::size_t i = 0; i < 4; ++i) {
        CHECK_EQ(out[i * 4 + 0], 255);
        CHECK_EQ(out[i * 4 + 1], 0);
        CHECK_EQ(out[i * 4 + 2], 0);
        CHECK_EQ(out[i * 4 + 3], 255);
    }

    // BC3: alpha0 = alpha1 = 128 (all indices 0), color0 = color1 = pure green
    // (0x07E0), all indices 0 -> every texel is (0, 255, 0, 128).
    const std::uint8_t bc3[16] = {128, 128, 0, 0, 0, 0, 0, 0,
                                  0xE0, 0x07, 0xE0, 0x07, 0, 0, 0, 0};
    CHECK(decode_texture_rgba8(TextureFormat::BC3, 1, 1, bc3, sizeof(bc3), &out, &err));
    CHECK_EQ(out.size(), 4u);
    CHECK_EQ(out[0], 0);
    CHECK_EQ(out[1], 255);
    CHECK_EQ(out[2], 0);
    CHECK_EQ(out[3], 128);

    // BC7: a zero block decodes to a deterministic, fully-sized RGBA8 image
    // (the real BC7 assets are exercised by the bundle integration test).
    const std::uint8_t bc7[16] = {0};
    CHECK(decode_texture_rgba8(TextureFormat::BC7, 4, 4, bc7, sizeof(bc7), &out, &err));
    CHECK_EQ(out.size(), 64u);

    // Error paths leave `out` untouched and fill `error`.
    out.assign({9, 9, 9, 9});
    err.clear();
    CHECK(!decode_texture_rgba8(TextureFormat::BC7, 4, 4, bc7, sizeof(bc7) - 1, &out, &err));
    CHECK(err.find("payload too small") != std::string::npos);
    CHECK(out == std::vector<std::uint8_t>({9, 9, 9, 9}));
    CHECK(!decode_texture_rgba8(TextureFormat::RGBA8, 0, 4, rgba, sizeof(rgba), &out, &err));
    CHECK(err.find("invalid dimensions") != std::string::npos);
    CHECK(!decode_texture_rgba8(static_cast<TextureFormat>(9), 1, 1, rgba, sizeof(rgba), &out,
                                &err));
    CHECK(err.find("unsupported texture format") != std::string::npos);
    CHECK(!decode_texture_rgba8(TextureFormat::RGBA8, 1, 1, nullptr, 4, &out, &err));
    CHECK(!decode_texture_rgba8(TextureFormat::RGBA8, 1, 1, rgba, 4, nullptr, &err));
}

#endif  // DG_UI_HAVE_D04_RENDERER

#if defined(DG_UI_HAVE_REAL_ASSETS)

TEST_CASE("ui_texture_index: committed index resolves every layout texture brush")
{
    using namespace dg::ui::real;

    UiTextureIndex index;
    std::string err;
    CHECK_MSG(index.load_file(repo_path("analysis/ui/runtime/ui_texture_index.json"), &err), err);
    CHECK(index.loaded());
    CHECK_EQ(index.size(), 91u);
    CHECK_EQ(index.summary().entries, 91u);
    CHECK_EQ(index.summary().layout_textures, 93u);
    CHECK_EQ(index.summary().resolved, 93u);
    CHECK_EQ(index.summary().unresolved, 0u);

    // A real BC7 button brush referenced from the extracted title/settings
    // layouts resolves by asset name + UE package path.
    const UiTextureEntry* button = index.find(
        "Base_Button_Normal_",
        "/Game/Bacchus/Art/UI/Common/Texture/Base_Button_Normal_.Base_Button_Normal_");
    CHECK(button != nullptr);
    if (button != nullptr) {
        CHECK_EQ(button->name, std::string("Base_Button_Normal_"));
        CHECK_EQ(button->runtime_path,
                 std::string("textures/ui/common/texture/base_button_normal"));
        CHECK_EQ(button->pack, std::string("ui"));
        CHECK_EQ(button->format_name, std::string("bc7"));
        CHECK(button->format == dg::render::TextureFormat::BC7);
        CHECK_EQ(button->width, 940u);
        CHECK_EQ(button->height, 164u);
        CHECK_EQ(button->stored_size,
                 dg::render::texture_storage_size(940, 164, dg::render::TextureFormat::BC7));
        CHECK(index.find_by_asset_key("base_button_normal_") == button);
        CHECK(index.find_by_runtime_path("textures/ui/common/texture/base_button_normal") ==
              button);
        // Same brush resolved with only the leaf asset name.
        CHECK(index.find("Base_Button_Normal_", "") == button);
    }
    CHECK(index.find("Does_Not_Exist_Texture", "/Game/Nope/Nope.Nope") == nullptr);
    CHECK(index.find_by_runtime_path("textures/nope") == nullptr);
    CHECK(index.find_by_asset_key("nope") == nullptr);

    const std::vector<std::string> keys = UiTextureIndex::lookup_keys(
        "Base_Button_Normal_",
        "/Game/Bacchus/Art/UI/Common/Texture/Base_Button_Normal_.Base_Button_Normal_");
    CHECK(!keys.empty());
    CHECK(!keys[0].empty());
    bool has_leaf = false;
    for (const std::string& key : keys) {
        if (key == "base_button_normal_") {
            has_leaf = true;
        }
        for (char c : key) {
            CHECK(!(c >= 'A' && c <= 'Z'));
        }
    }
    CHECK(has_leaf);

    // Malformed JSON fails cleanly and does not mark the index loaded.
    UiTextureIndex bad;
    err.clear();
    CHECK(!bad.load_json("{not json", &err));
    CHECK(!err.empty());
    CHECK(!bad.loaded());
    err.clear();
    CHECK(!bad.load_json("{\"schema\":\"other/1\"}", &err));
    CHECK(!bad.loaded());
    err.clear();
    CHECK(!bad.load_file(repo_path("analysis/ui/runtime/no_such_index.json"), &err));
    CHECK(!err.empty());
}

TEST_CASE("font_atlas_manifest: committed dg.font-atlas/1 manifest structure")
{
    using namespace dg::ui::real;

    AtlasManifest manifest;
    std::string err;
    CHECK_MSG(AtlasManifest::load_file(repo_path("analysis/fonts/font_atlas_manifest.json"),
                                       &manifest, &err),
              err);
    CHECK(manifest.loaded());
    CHECK_EQ(manifest.schema(), std::string("dg.font-atlas/1"));
    CHECK_EQ(manifest.pixel_format(), std::string("r8"));
    CHECK_EQ(manifest.page_width(), 1024);
    CHECK_EQ(manifest.page_height(), 1024);
    CHECK_EQ(manifest.page_count(), 47);
    CHECK_EQ(manifest.pages().size(), 47u);
    CHECK_EQ(manifest.total_page_bytes(), 49283072u);
    CHECK_EQ(manifest.pages()[0].file, std::string("font_atlas_000.r8"));
    CHECK_EQ(manifest.pages()[0].bytes, 1048576u);
    CHECK_EQ(manifest.pages()[0].path,
             std::string("textures/ui/font_atlas/font_atlas_000"));

    // 15 baked faces + 2 unbaked (documented in the manifest).
    CHECK_EQ(manifest.faces().size(), 15u);
    CHECK_EQ(manifest.unbaked_faces().size(), 2u);
    CHECK(!manifest.is_baked("noto_emoji"));
    CHECK(!manifest.is_baked("noto_serif_tibetan"));
    CHECK(manifest.is_baked("oswald_medium"));
    CHECK(manifest.is_baked("noto_serif_black"));

    const AtlasFaceRecord* oswald = manifest.find_face("oswald_medium");
    CHECK(oswald != nullptr);
    if (oswald != nullptr) {
        CHECK_EQ(oswald->units_per_em, 1000u);
        CHECK_EQ(oswald->hhea_ascent, 1193);
        CHECK_EQ(oswald->hhea_descent, -289);
        CHECK_EQ(oswald->hhea_line_gap, 0);
        CHECK(oswald->has_replacement);
        CHECK_EQ(oswald->replacement_codepoint, 63u);
        // GPOS pair (1, 31) has delta -9 font units.
        CHECK_EQ(oswald->kerning_delta_units(1, 31), -9);
        CHECK_EQ(oswald->kerning_delta_units(31, 1), 0);
        CHECK_EQ(oswald->kerning_delta_units(999999, 999999), 0);

        const AtlasSizeRecord* size128 = oswald->find_size(128);
        CHECK(size128 != nullptr);
        if (size128 != nullptr) {
            CHECK_EQ(size128->glyphs.size(), 240u);
            CHECK_EQ(size128->line.ascent_q6, 1649);
            CHECK_EQ(size128->line.descent_q6, -399);
            CHECK_EQ(size128->line.line_height_q6, 2048);
            // Glyph records are sorted ascending by codepoint.
            for (std::size_t i = 1; i < size128->glyphs.size(); ++i) {
                CHECK(size128->glyphs[i - 1].codepoint < size128->glyphs[i].codepoint);
            }
            const AtlasGlyph* glyph_a = size128->find_glyph(65);
            CHECK(glyph_a != nullptr);
            if (glyph_a != nullptr) {
                CHECK_EQ(glyph_a->glyph_index, 1u);
                CHECK(glyph_a->page >= 0);
                CHECK_EQ(glyph_a->w, 11);
                CHECK_EQ(glyph_a->h, 18);
                CHECK_EQ(glyph_a->advance_q6, 721);
                CHECK_EQ(glyph_a->bearing_x, 0);
                CHECK_EQ(glyph_a->bearing_y, 18);
                CHECK(glyph_a->has_bitmap());
            }
            const AtlasGlyph* space = size128->find_glyph(32);
            CHECK(space != nullptr);
            if (space != nullptr) {
                CHECK(space->page == -1);
                CHECK(!space->has_bitmap());
                CHECK_EQ(space->advance_q6, 336);
            }
            CHECK(size128->find_glyph(0x10FFFD) == nullptr);
        }
        CHECK(oswald->find_size(127) == nullptr);
    }

    // Tiers: main 13 steps, heading 6 steps, three single-face ladders.
    CHECK_EQ(manifest.tiers().main_q4.size(), 13u);
    CHECK_EQ(manifest.tiers().main_q4.front(), 48);
    CHECK_EQ(manifest.tiers().main_q4.back(), 272);
    CHECK_EQ(manifest.tiers().heading_q4.size(), 6u);
    CHECK_EQ(manifest.tiers().heading_q4.front(), 64);
    CHECK_EQ(manifest.tiers().single_q4.size(), 3u);

    const std::vector<int32_t> ladder = {48, 56, 64};
    CHECK_EQ(AtlasManifest::snap_to_tier(ladder, 48), 48);
    CHECK_EQ(AtlasManifest::snap_to_tier(ladder, 50), 48);  // tie -> smaller
    CHECK_EQ(AtlasManifest::snap_to_tier(ladder, 53), 56);
    CHECK_EQ(AtlasManifest::snap_to_tier(ladder, 1000), 64);
    CHECK_EQ(AtlasManifest::snap_to_tier(std::vector<int32_t>{}, 77), 77);

    // Malformed input fails cleanly.
    AtlasManifest bad;
    err.clear();
    CHECK(!bad.load("not json", "test", &err));
    CHECK(!err.empty());
    CHECK(!bad.loaded());
}

TEST_CASE("font_atlas_runtime: stacks, tiers, glyph shaping, kerning and layout")
{
    using namespace dg::ui::real;

    FontAtlasRuntime fonts;
    std::string err;
    // Empty pages dir: layout/shaping works without loading any atlas page.
    CHECK_MSG(fonts.open(repo_path("analysis/fonts/font_atlas_manifest.json"),
                         repo_path("data/ui/font_manifest.json"), "", &err),
              err);
    CHECK(fonts.loaded());
    CHECK_EQ(fonts.manifest().page_count(), 47);
    CHECK_EQ(fonts.stats().pages_loaded, 0u);

    const RealFontStack* main = fonts.resolve_font_name("");
    CHECK(main != nullptr);
    CHECK(main == fonts.find_stack("main"));
    CHECK(fonts.resolve_font_name("Font_Main") == main);
    CHECK(fonts.resolve_font_name("Font_Main.Font_Main") == main);
    if (main != nullptr) {
        CHECK_EQ(main->role, std::string("main"));
        CHECK_EQ(main->faces.size(), 10u);
        CHECK_EQ(main->faces.front(), std::string("oswald_medium"));
        CHECK_EQ(main->tiers.size(), 13u);
    }
    const RealFontStack* heading = fonts.resolve_font_name("Font_Heading");
    CHECK(heading != nullptr);
    CHECK(heading == fonts.find_stack("heading"));
    if (heading != nullptr) {
        CHECK_EQ(heading->faces.front(), std::string("noto_serif_black"));
        CHECK_EQ(heading->tiers.size(), 6u);
    }

    // Wrapper names map to single-face stacks.
    const RealFontStack* amarante = fonts.resolve_font_name("Amarante-Regular_Font");
    CHECK(amarante != nullptr);
    if (amarante != nullptr) {
        CHECK_EQ(amarante->role, std::string("single"));
        CHECK_EQ(amarante->key, std::string("amarante_regular"));
        CHECK_EQ(amarante->faces.size(), 1u);
        CHECK_EQ(amarante->tiers.size(), 9u);
    }
    const RealFontStack* unknown = fonts.resolve_font_name("NoSuchFont_Font");
    CHECK(unknown != nullptr);
    CHECK(unknown == main);  // documented fallback to the main stack

    // Tier snapping.
    if (main != nullptr) {
        CHECK_EQ(fonts.snap_size(*main, 128), 128);
        CHECK_EQ(fonts.snap_size(*main, 99), 96);   // 99 is nearer 96 than 112
        CHECK_EQ(fonts.snap_size(*main, 100), 96);  // tie -> smaller tier
        CHECK_EQ(fonts.snap_size(*main, 4000), 272);
        CHECK_EQ(fonts.snap_size(*main, 1), 48);
    }
    if (heading != nullptr) {
        CHECK_EQ(fonts.snap_size(*heading, 250), 192);
    }

    // Shaping at 32 px (q4 = 128): oswald_medium covers ASCII in the main stack.
    if (main != nullptr) {
        const RealGlyph a = fonts.shape_glyph(*main, 'A', 128);
        CHECK(a.kind == RealGlyph::Kind::Direct);
        CHECK_EQ(a.face_id, std::string("oswald_medium"));
        CHECK_EQ(a.codepoint, 65u);
        CHECK_EQ(a.render_codepoint, 65u);
        CHECK_EQ(a.glyph_index, 1u);
        CHECK_EQ(a.size_q4, 128);
        CHECK(a.has_bitmap());
        CHECK_EQ(a.advance_q6, 721);
        CHECK_EQ(a.bearing_y, 18);

        // Unassigned codepoint falls back to the primary face's replacement
        // glyph ('?', 63) as specified by the manifest replacement policy.
        const RealGlyph missing = fonts.shape_glyph(*main, 0x10FFFD, 128);
        CHECK(missing.kind == RealGlyph::Kind::Replacement);
        CHECK_EQ(missing.codepoint, 0x10FFFDu);
        CHECK_EQ(missing.render_codepoint, 63u);
        CHECK_EQ(missing.face_id, std::string("oswald_medium"));
        const RealGlyph question = fonts.shape_glyph(*main, '?', 128);
        CHECK(question.kind == RealGlyph::Kind::Direct);
        CHECK_EQ(missing.glyph_index, question.glyph_index);
        CHECK_EQ(missing.advance_q6, question.advance_q6);
        CHECK_EQ(missing.page, question.page);

        // GPOS kerning: glyph 1 ('A') + glyph 198 ('V') = -36 units at 128 q4:
        // round(-36 * 128 * 16 / (1193 + 289)) = round(-49.75) = -50 q6.
        const RealGlyph v = fonts.shape_glyph(*main, 'V', 128);
        CHECK_EQ(v.glyph_index, 198u);
        CHECK_EQ(fonts.kerning_delta_q6(a, v), -50);
        // The manifest also has the symmetric GPOS pair (198, 1, -36).
        CHECK_EQ(fonts.kerning_delta_q6(v, a), -50);
        CHECK_EQ(fonts.kerning_delta_q6(a, a), 0);
    }

    // Heading stack uses noto_serif_black at 32 px (q4 = 128).
    if (heading != nullptr) {
        const RealGlyph a = fonts.shape_glyph(*heading, 'A', 128);
        CHECK(a.kind == RealGlyph::Kind::Direct);
        CHECK_EQ(a.face_id, std::string("noto_serif_black"));
        CHECK_EQ(a.glyph_index, 36u);
        CHECK_EQ(a.advance_q6, 1185);
    }

    // Layout: two paragraphs, line height comes from the primary face metrics
    // (oswald_medium @128: 2048 q6 = 32 px).
    if (main != nullptr) {
        RealTextStyle style;
        style.pixel_size = 32.0f;
        RealTextLayoutOptions opts;
        const RealTextLayout layout = fonts.layout_text(*main, "Hello\nWorld", style, opts);
        CHECK_EQ(layout.lines.size(), 2u);
        CHECK_EQ(layout.metrics.line_count, 2u);
        CHECK_EQ(layout.metrics.glyph_count, 10u);
        CHECK_EQ(layout.metrics.direct_glyphs, 10u);
        CHECK_EQ(layout.metrics.missing_glyphs, 0u);
        CHECK_EQ(layout.metrics.bitmap_quads, 10u);
        CHECK_EQ(layout.metrics.requested_size_q4, 128);
        CHECK_EQ(layout.metrics.snapped_size_q4, 128);
        CHECK_NEAR(layout.metrics.line_height, 32.0f, 1e-3f);
        CHECK_NEAR(layout.metrics.height, 64.0f, 1e-3f);
        CHECK_NEAR(layout.metrics.ascent, 1649.0f / 64.0f, 1e-3f);
        CHECK_NEAR(layout.lines[0].baseline_y, 1649.0f / 64.0f, 1e-3f);
        CHECK_NEAR(layout.lines[1].baseline_y, 1649.0f / 64.0f + 32.0f, 1e-3f);
        CHECK_GT(layout.lines[0].width, 0.0f);

        // Kerning reduces "AV" width by exactly 50/64 px.
        RealTextStyle no_kern = style;
        no_kern.kerning = false;
        const RealTextLayout kerned = fonts.layout_text(*main, "AV", style, opts);
        const RealTextLayout plain = fonts.layout_text(*main, "AV", no_kern, opts);
        CHECK_EQ(kerned.metrics.glyph_count, 2u);
        CHECK_NEAR(plain.metrics.width - kerned.metrics.width, 50.0f / 64.0f, 0.01f);
        CHECK_EQ(kerned.lines[0].glyphs.size(), 2u);
        if (kerned.lines[0].glyphs.size() == 2u) {
            CHECK_NEAR(kerned.lines[0].glyphs[0].x, 0.0f, 1e-4f);
            CHECK_NEAR(kerned.lines[0].glyphs[1].x, (721.0f - 50.0f) / 64.0f, 1e-3f);
        }

        // Word wrap: with a 80 px max width, "Hello world foo bar" wraps.
        RealTextLayoutOptions wrap;
        wrap.max_width = 80.0f;
        const RealTextLayout wrapped =
            fonts.layout_text(*main, "Hello world foo bar", style, wrap);
        CHECK(wrapped.lines.size() >= 3u);
        for (const RealTextLine& line : wrapped.lines) {
            CHECK(line.width <= 80.5f);
        }
        // Explicit wrap drops trailing space clusters at the break.
        CHECK(wrapped.metrics.line_count == wrapped.lines.size());

        // Missing glyphs are counted as replacement glyphs with the fallback
        // face chain (emoji is unbaked -> falls through to replacement).
        const RealTextLayout with_missing =
            fonts.layout_text(*main, "A\xF0\x9F\x98\x80" "B", style, opts);
        CHECK_EQ(with_missing.metrics.glyph_count, 3u);
        CHECK(with_missing.metrics.missing_glyphs >= 1u);
        CHECK(with_missing.metrics.replacement_glyphs + with_missing.metrics.missing_boxes ==
              with_missing.metrics.missing_glyphs);
        CHECK_GT(with_missing.lines[0].width, 0.0f);
    }

    // No pages dir/pack: reading a page fails cleanly and ensure_page counts
    // the failure without touching the sink.
    {
        SoftwareQuadSink sink(64, 64);
        std::vector<std::uint8_t> bytes;
        err.clear();
        CHECK(!fonts.read_page_bytes(0, &bytes, &err));
        CHECK(err.find("no font atlas pages directory") != std::string::npos);
        err.clear();
        CHECK_EQ(fonts.ensure_page(sink, 0, &err), kInvalidTexture);
        CHECK(!err.empty());
        CHECK_EQ(fonts.stats().page_failures, 1u);
        CHECK_EQ(fonts.stats().pages_loaded, 0u);
        CHECK_EQ(fonts.ensure_page(sink, 999, &err), kInvalidTexture);
        CHECK_EQ(fonts.stats().page_failures, 2u);
        // Failed pages stay failed (no repeated I/O).
        CHECK_EQ(fonts.ensure_page(sink, 0, &err), kInvalidTexture);
        CHECK_EQ(fonts.stats().page_failures, 2u);
        CHECK_EQ(sink.live_textures(), 0u);
    }

    // Invalid manifest path fails cleanly.
    {
        FontAtlasRuntime bad;
        err.clear();
        CHECK(!bad.open(repo_path("analysis/fonts/nope.json"),
                        repo_path("data/ui/font_manifest.json"), "", &err));
        CHECK(!err.empty());
        CHECK(!bad.loaded());
    }
}

TEST_CASE("font_atlas_runtime: real R8 coverage pages upload/read/release")
{
    using namespace dg::ui::real;
    const std::string pages_dir = "C:/dgps4-cache/analysis/fonts/atlas";
    if (!file_exists(pages_dir + "/font_atlas_000.r8")) {
        std::printf("         [note] skipped: %s/font_atlas_000.r8 not present\n",
                    pages_dir.c_str());
        return;
    }
    FontAtlasRuntime fonts;
    std::string err;
    CHECK_MSG(fonts.open(repo_path("analysis/fonts/font_atlas_manifest.json"),
                         repo_path("data/ui/font_manifest.json"), pages_dir, &err),
              err);
    std::vector<std::uint8_t> bytes;
    CHECK_MSG(fonts.read_page_bytes(0, &bytes, &err), err);
    CHECK_EQ(bytes.size(), 1048576u);
    // Coverage gutters are zero and the page contains non-zero glyph pixels.
    std::size_t nonzero = 0;
    for (std::uint8_t b : bytes) {
        if (b != 0) {
            ++nonzero;
        }
    }
    CHECK(nonzero > 1000u);
    CHECK(nonzero < bytes.size());

    SoftwareQuadSink sink(64, 64);
    const TextureId id = fonts.ensure_page(sink, 0, &err);
    CHECK_MSG(id != kInvalidTexture, err);
    CHECK_EQ(fonts.stats().pages_requested, 1u);
    CHECK_EQ(fonts.stats().pages_loaded, 1u);
    CHECK_EQ(fonts.stats().page_bytes_loaded, 1048576u);
    CHECK_EQ(fonts.ensure_page(sink, 0, &err), id);  // cached
    CHECK_EQ(fonts.stats().pages_loaded, 1u);
    CHECK_EQ(sink.live_textures(), 1u);
    fonts.release_textures(sink);
    CHECK_EQ(sink.live_textures(), 0u);
    // After release the page is re-uploaded on demand.
    const TextureId again = fonts.ensure_page(sink, 0, &err);
    CHECK(again != kInvalidTexture);
    CHECK_EQ(fonts.stats().pages_loaded, 2u);
    fonts.release_textures(sink);
}

namespace {

struct RealRenderFixture {
    WidgetCatalog catalog;
    dg::ui::real::FontAtlasRuntime fonts;
    dg::ui::real::DgTextureLibrary textures;
    bool available = false;
    std::string skip_reason;
};

bool open_real_fixture(RealRenderFixture* fx)
{
    const std::string pack_dir = "C:/dgps4-cache/bundle";
    const std::string pages_dir = "C:/dgps4-cache/analysis/fonts/atlas";
    const std::string nested_dir = pack_dir + "/packs";
    const bool flat_packs = file_exists(pack_dir + "/ui.dgpack") &&
                            file_exists(pack_dir + "/textures.dgpack");
    const bool nested_packs = file_exists(nested_dir + "/ui.dgpack") &&
                              file_exists(nested_dir + "/textures.dgpack");
    if (!flat_packs && !nested_packs) {
        fx->skip_reason = pack_dir + "/{packs/,}{ui,textures}.dgpack not present";
        return false;
    }
    if (!file_exists(pages_dir + "/font_atlas_000.r8")) {
        fx->skip_reason = pages_dir + "/font_atlas_000.r8 not present";
        return false;
    }
    std::string err;
    if (!fx->catalog.load_repo(DG_UI_REPO_ROOT, &err)) {
        fx->skip_reason = "catalog load failed: " + err;
        return false;
    }
    if (!fx->fonts.open(repo_path("analysis/fonts/font_atlas_manifest.json"),
                        repo_path("data/ui/font_manifest.json"), pages_dir, &err)) {
        fx->skip_reason = "font atlas open failed: " + err;
        return false;
    }
    if (!fx->textures.open(pack_dir, repo_path("analysis/ui/runtime/ui_texture_index.json"),
                           &err)) {
        fx->skip_reason = "texture library open failed: " + err;
        return false;
    }
    fx->available = true;
    return true;
}

}  // namespace

TEST_CASE("dg_texture_library: real UI bundle payloads, BC7 decode and native uploads")
{
    using namespace dg::ui::real;
    RealRenderFixture fx;
    if (!open_real_fixture(&fx)) {
        std::printf("         [note] skipped: %s\n", fx.skip_reason.c_str());
        return;
    }
    CHECK_EQ(fx.textures.stats().index_entries, 91u);
    CHECK(fx.textures.stats().ui_pack_entries > 0u);
    CHECK(fx.textures.stats().textures_pack_entries > 0u);

    // BC7 UI button brush: payload size matches storage size (top mip), decodes
    // to straight-alpha RGBA8 with the expected alpha variation.
    const UiTextureEntry* button = fx.textures.find_brush(
        "Base_Button_Normal_",
        "/Game/Bacchus/Art/UI/Common/Texture/Base_Button_Normal_.Base_Button_Normal_");
    CHECK(button != nullptr);
    if (button == nullptr) {
        return;
    }
    std::string err;
    std::vector<std::uint8_t> payload;
    CHECK_MSG(fx.textures.read_payload(*button, &payload, &err), err);
    CHECK_EQ(payload.size(), 235u * 41u * 16u);
    const DecodedTexture* decoded = fx.textures.decode(*button, &err);
    CHECK_MSG(decoded != nullptr, err);
    if (decoded != nullptr) {
        CHECK_EQ(decoded->width, 940u);
        CHECK_EQ(decoded->height, 164u);
        CHECK(decoded->source_format == dg::render::TextureFormat::BC7);
        CHECK_EQ(decoded->rgba.size(), 940u * 164u * 4u);
        std::size_t opaque = 0;
        std::size_t transparent = 0;
        std::size_t colored = 0;
        for (std::size_t i = 0; i < decoded->rgba.size(); i += 4) {
            const std::uint8_t a = decoded->rgba[i + 3];
            opaque += a > 250 ? 1 : 0;
            transparent += a < 5 ? 1 : 0;
            // Non-gray RGB texels (the button art has a coloured tint/border).
            if (decoded->rgba[i] != decoded->rgba[i + 1] ||
                decoded->rgba[i + 1] != decoded->rgba[i + 2]) {
                ++colored;
            }
        }
        CHECK(opaque > 1000u);
        CHECK(transparent > 1000u);
        CHECK(colored > 1000u);
        const DecodedTexture* decoded_again = fx.textures.decode(*button, &err);
        CHECK(decoded_again == decoded);  // cached
    }

    // Native upload through SoftwareQuadSink decodes BC7; the d04 sink path
    // (exercised in the full-title test below) receives native BC7 payloads.
    SoftwareQuadSink quad(64, 64);
    const TextureId id = fx.textures.upload(quad, *button, &err);
    CHECK_MSG(id != kInvalidTexture, err);
    CHECK_EQ(fx.textures.upload(quad, *button, &err), id);  // cached
    CHECK_EQ(quad.live_textures(), 1u);
    CHECK(fx.textures.stats().uploads >= 1u);
    CHECK_EQ(fx.textures.stats().upload_failures, 0u);
    CHECK_EQ(fx.textures.stats().read_failures, 0u);
    CHECK_EQ(fx.textures.stats().decode_failures, 0u);
    // A missing brush is a lookup miss counted by the library, no placeholder.
    CHECK(fx.textures.find_brush("No_Such_Brush_", "/Game/No/No.No") == nullptr);
    CHECK_EQ(fx.textures.stats().lookup_misses, 1u);
}

TEST_CASE("ui_extracted: promoted LabelText on WB_Setting tab buttons localizes labels")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(catalog.load_repo(DG_UI_REPO_ROOT, &err), err);
    ScreenRuntime rt;
    InstantiateOptions options;
    options.language = "en";
    CHECK_MSG(rt.load_extracted(catalog, "WB_Setting", options, &err), err);
    const int tab = rt.find_node("Root/PanelOverlay/Content/UINavSectionsPanel/TabBasic");
    CHECK(tab >= 0);
    if (tab >= 0) {
        CHECK_EQ(rt.model().nodes[static_cast<std::size_t>(tab)].class_name,
                 std::string("WB_Setting_TabButton_C"));
    }
    // Outer instance property LabelText = SYS_05BTN_SET_010 (UI table) must
    // replace the embedded design-time default "TAB" on the expanded Label.
    const int tab_label =
        rt.find_node("Root/PanelOverlay/Content/UINavSectionsPanel/TabBasic/Overlay_Root/Label");
    CHECK(tab_label >= 0);
    if (tab_label >= 0) {
        CHECK_EQ(rt.node_text(tab_label), std::string("General Settings"));
        const WidgetNode& node = rt.model().nodes[static_cast<std::size_t>(tab_label)];
        CHECK_EQ(node.text.key, std::string("SYS_05BTN_SET_010"));
    }
    // Promoted HeadingText on the WB_Common_Frame instance resolves through
    // the combined localization table and un-collapses HeadingRoot/HeadingTextBlock.
    bool heading_visible = false;
    bool language_tab_resolved = false;
    for (const WidgetNode& n : rt.model().nodes) {
        const bool drawable = n.visibility != Visibility::Collapsed && n.visibility != Visibility::Hidden;
        if (n.resolved_text == "SETTINGS" && drawable) {
            heading_visible = true;
        }
        if (n.resolved_text == "Language Settings") {
            language_tab_resolved = true;
        }
    }
    CHECK(heading_visible);
    CHECK(language_tab_resolved);
    // Plain TextBlocks keep their own ComponentText values.
    const int desc = rt.find_node("Root/PanelOverlay/Content/HeaderOverlay/DescriptionText");
    CHECK(desc >= 0);
}

TEST_CASE("ui_extracted: nav button class-default Button Style overrides designer placeholder")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(catalog.load_repo(DG_UI_REPO_ROOT, &err), err);

    // WB_Setting footer instance without a Button Style override must use the
    // class-default art recorded on WB_UINavButton_Text_C asset_refs
    // (Normal/Disabled = Base_Button_Normal_, Hovered = Base_Button_Hovered_,
    // Pressed = Base_Button_Pressed_), not the design-time NEWGAME placeholder.
    {
        ScreenRuntime rt;
        InstantiateOptions options;
        options.language = "en";
        CHECK_MSG(rt.load_extracted(catalog, "WB_Setting", options, &err), err);
        const int btn = rt.find_node("Root/PanelOverlay/Content/FooterOverlay/DecideButton/NavButton");
        CHECK(btn >= 0);
        if (btn >= 0) {
            const WidgetNode& node = rt.model().nodes[static_cast<std::size_t>(btn)];
            CHECK_EQ(node.brush.resource_name, std::string("Base_Button_Normal_"));
            CHECK_EQ(node.brush_hovered.resource_name, std::string("Base_Button_Hovered_"));
            CHECK_EQ(node.brush_pressed.resource_name, std::string("Base_Button_Pressed_"));
            CHECK_EQ(node.brush_disabled.resource_name, std::string("Base_Button_Normal_"));
        }
        const int nav_text =
            rt.find_node("Root/PanelOverlay/Content/FooterOverlay/DecideButton/NavButton/NavText");
        CHECK(nav_text >= 0);
        if (nav_text >= 0) {
            CHECK_EQ(rt.node_text(nav_text), std::string("Confirm"));
        }

        // DefaultButton carries its own instance "Button Style" (title03_*)
        // which wins over the class-default Base_Button_* art.
        const int def =
            rt.find_node("Root/PanelOverlay/Content/HeaderOverlay/DefaultButton/NavButton");
        CHECK(def >= 0);
        if (def >= 0) {
            const WidgetNode& node = rt.model().nodes[static_cast<std::size_t>(def)];
            CHECK_EQ(node.brush.resource_name, std::string("title03_Button_Normal_"));
            CHECK_EQ(node.brush_hovered.resource_name, std::string("title03_Button_Hovered_"));
        }
    }

    // WB_GameMenu pause-menu buttons have no Button Style of their own either.
    {
        ScreenRuntime rt;
        InstantiateOptions options;
        options.language = "en";
        CHECK_MSG(rt.load_extracted(catalog, "WB_GameMenu", options, &err), err);
        const int btn =
            rt.find_node("Root/PanelOverlay/Content/MenuButtons/SettingButton/NavButton");
        CHECK(btn >= 0);
        if (btn >= 0) {
            const WidgetNode& node = rt.model().nodes[static_cast<std::size_t>(btn)];
            CHECK_EQ(node.brush.resource_name, std::string("Base_Button_Normal_"));
            CHECK_EQ(node.brush_hovered.resource_name, std::string("Base_Button_Hovered_"));
        }
        const int nav_text = rt.find_node(
            "Root/PanelOverlay/Content/MenuButtons/SettingButton/NavButton/NavText");
        CHECK(nav_text >= 0);
        if (nav_text >= 0) {
            CHECK_EQ(rt.node_text(nav_text), std::string("Settings"));
        }
        // BCS_ButtonGuideGlyph keeps its raw UMG default key so the real
        // renderer can skip the placeholder text instead of drawing it.
        const int guide = rt.find_node("Root/PanelOverlay/Content/BackGuideGlyph");
        CHECK(guide >= 0);
        if (guide >= 0) {
            CHECK_EQ(rt.model().nodes[static_cast<std::size_t>(guide)].text.key,
                     std::string("TextBlockDefaultValue"));
        }
    }
}

TEST_CASE("real_screen_renderer: real title and settings frames render without placeholders")
{
    using namespace dg::ui::real;
    RealRenderFixture fx;
    if (!open_real_fixture(&fx)) {
        std::printf("         [note] skipped: %s\n", fx.skip_reason.c_str());
        return;
    }
    std::string err;

    // --- WB_Title at 960x540 through SoftwareQuadSink ---
    SoftwareQuadSink sink(960, 540, 0x101018FFu);
    ScreenRuntime rt;
    rt.set_text_measure(make_real_text_measure(fx.fonts));
    InstantiateOptions options;
    options.language = "en";
    CHECK_MSG(rt.load_extracted(fx.catalog, "WB_Title", options, &err), err);
    rt.set_viewport(960.0f, 540.0f);
    rt.set_scale_mode(ScaleMode::Fit);
    rt.focus_first();
    RealScreenRenderer renderer(sink, fx.textures, fx.fonts);
    CHECK_MSG(renderer.render(rt, RealRenderOptions{}, &err), err);
    const RealRenderStats st = renderer.stats();
    CHECK_EQ(st.placeholder_quads, 0u);
    CHECK_EQ(st.texture_upload_failures, 0u);
    CHECK_EQ(st.glyph_page_failures, 0u);
    CHECK_EQ(st.glyph_quads_skipped, 0u);
    CHECK_EQ(st.text_missing_glyphs, 0u);
    CHECK_EQ(st.nodes_visited, 54u);
    CHECK_EQ(st.texture_quads, 12u);
    CHECK_EQ(st.solid_quads, 0u);
    CHECK_EQ(st.glyph_quads, 119u);
    CHECK_EQ(st.text_blocks, 12u);
    CHECK_EQ(st.texture_paths_used.size(), 6u);
    CHECK_EQ(st.font_stacks_used.size(), 1u);
    // The only non-texture brush is WB_Title Root/Movie -> M_EventScript, a
    // video-pipeline material surface; it is counted as a deferred video
    // brush, not an unresolved UI texture.
    CHECK_EQ(st.unresolved_brushes, 0u);
    CHECK_EQ(st.unresolved_resources.size(), 0u);
    CHECK_EQ(st.video_brushes, 1u);
    CHECK_EQ(st.video_brush_resources.size(), 1u);
    if (!st.video_brush_resources.empty()) {
        CHECK(st.video_brush_resources[0].find("M_EventScript") != std::string::npos);
    }
    CHECK_EQ(fx.textures.stats().lookup_misses, 0u);
    CHECK(fx.textures.stats().uploads >= 6u);
    CHECK(fx.fonts.stats().pages_loaded >= 1u);
    CHECK_NEAR(fx.fonts.stats().page_bytes_loaded,
               1048576.0 * fx.fonts.stats().pages_loaded, 1.0);
    const uint64_t title_hash = sink.fnv1a64();
    CHECK(title_hash != 0u);
    fx.fonts.release_textures(sink);
    // Atlas pages are released; the 6 UI brush uploads + white 1x1 fill stay.
    CHECK_EQ(sink.live_textures(), 7u);

    // Deterministic second render into a fresh sink/library: identical pixels.
    {
        SoftwareQuadSink sink2(960, 540, 0x101018FFu);
        DgTextureLibrary lib2;
        CHECK_MSG(lib2.open("C:/dgps4-cache/bundle",
                            repo_path("analysis/ui/runtime/ui_texture_index.json"), &err),
                  err);
        RealScreenRenderer renderer2(sink2, lib2, fx.fonts);
        CHECK_MSG(renderer2.render(rt, RealRenderOptions{}, &err), err);
        CHECK_EQ(sink2.fnv1a64(), title_hash);
        CHECK(sink2.pixels() == sink.pixels());
        fx.fonts.release_textures(sink2);
    }

    // --- WB_Setting: localized tab labels, no unresolved brushes ---
    {
        SoftwareQuadSink settings_sink(960, 540, 0x101018FFu);
        DgTextureLibrary lib;
        CHECK_MSG(lib.open("C:/dgps4-cache/bundle",
                           repo_path("analysis/ui/runtime/ui_texture_index.json"), &err),
                  err);
        ScreenRuntime settings;
        settings.set_text_measure(make_real_text_measure(fx.fonts));
        InstantiateOptions opts;
        opts.language = "en";
        CHECK_MSG(settings.load_extracted(fx.catalog, "WB_Setting", opts, &err), err);
        settings.set_viewport(960.0f, 540.0f);
        settings.set_scale_mode(ScaleMode::Fit);
        settings.focus_first();
        fx.fonts.release_textures(sink);
        fx.textures.clear_uploads();
        RealScreenRenderer r2(settings_sink, lib, fx.fonts);
        CHECK_MSG(r2.render(settings, RealRenderOptions{}, &err), err);
        const RealRenderStats sst = r2.stats();
        CHECK_EQ(sst.placeholder_quads, 0u);
        CHECK_EQ(sst.unresolved_brushes, 0u);
        CHECK_EQ(sst.texture_upload_failures, 0u);
        CHECK_EQ(sst.glyph_page_failures, 0u);
        CHECK_EQ(sst.text_missing_glyphs, 0u);
        CHECK_EQ(sst.glyph_quads_skipped, 0u);
        CHECK_EQ(sst.texture_quads, 20u);
        CHECK_EQ(sst.solid_quads, 8u);
        // 288 glyph quads: localized English tab/heading labels after promoted
        // FText parameters (LabelText/HeadingText) expand into embedded widgets,
        // minus the skipped UMG default "Text Block" on BackGuideGlyph. The
        // WB_UINavButton_Text header/footer buttons now apply their recovered
        // PreConstruct class-default size (380x66 instead of the designer
        // 488.4855x200); the reflowed layout intersects the 960x540 viewport
        // with 8 more glyph quads (280 -> 288; transformed_quads 0 -> 8).
        CHECK_EQ(sst.glyph_quads, 288u);
        CHECK_EQ(sst.text_blocks, 44u);
        CHECK_EQ(sst.default_texts_skipped, 1u);
        CHECK_EQ(sst.texture_paths_used.size(), 8u);
        CHECK_EQ(sst.font_stacks_used.size(), 2u);
        CHECK(settings_sink.fnv1a64() != title_hash);
        fx.fonts.release_textures(settings_sink);
    }
}

TEST_CASE("real_screen_renderer: material and sprite brushes are classified, no unresolved textures")
{
    using namespace dg::ui::real;
    RealRenderFixture fx;
    if (!open_real_fixture(&fx)) {
        std::printf("         [note] skipped: %s\n", fx.skip_reason.c_str());
        return;
    }
    std::string err;

    // WB_Boot: MaterialInstanceConstant chroma-key brush is deferred as a
    // material brush, not reported as a missing UI texture.
    {
        SoftwareQuadSink sink(480, 270, 0x101018FFu);
        ScreenRuntime rt;
        rt.set_text_measure(make_real_text_measure(fx.fonts));
        InstantiateOptions options;
        options.language = "en";
        CHECK_MSG(rt.load_extracted(fx.catalog, "WB_Boot", options, &err), err);
        rt.set_viewport(480.0f, 270.0f);
        rt.set_scale_mode(ScaleMode::Fit);
        RealScreenRenderer renderer(sink, fx.textures, fx.fonts);
        CHECK_MSG(renderer.render(rt, RealRenderOptions{}, &err), err);
        const RealRenderStats st = renderer.stats();
        CHECK_EQ(st.placeholder_quads, 0u);
        CHECK_EQ(st.unresolved_brushes, 0u);
        CHECK_EQ(st.video_brushes, 0u);
        CHECK_EQ(st.material_brushes, 1u);
        CHECK_EQ(st.material_brush_resources.size(), 1u);
        if (!st.material_brush_resources.empty()) {
            CHECK(st.material_brush_resources[0].find("MI_Boot_Fam_ChromaKey") !=
                  std::string::npos);
        }
        fx.fonts.release_textures(sink);
    }

    // WB_GameMenu: PaperSprite glass icon is deferred as a sprite brush; all
    // Texture2D brushes still resolve from the real bundle.
    {
        SoftwareQuadSink sink(960, 540, 0x101018FFu);
        ScreenRuntime rt;
        rt.set_text_measure(make_real_text_measure(fx.fonts));
        InstantiateOptions options;
        options.language = "en";
        CHECK_MSG(rt.load_extracted(fx.catalog, "WB_GameMenu", options, &err), err);
        rt.set_viewport(960.0f, 540.0f);
        rt.set_scale_mode(ScaleMode::Fit);
        rt.focus_first();
        fx.fonts.release_textures(sink);
        fx.textures.clear_uploads();
        RealScreenRenderer renderer(sink, fx.textures, fx.fonts);
        CHECK_MSG(renderer.render(rt, RealRenderOptions{}, &err), err);
        const RealRenderStats st = renderer.stats();
        CHECK_EQ(st.placeholder_quads, 0u);
        CHECK_EQ(st.unresolved_brushes, 0u);
        CHECK_EQ(st.video_brushes, 0u);
        CHECK_EQ(st.material_brushes, 0u);
        CHECK_EQ(st.sprite_brushes, 1u);
        CHECK_EQ(st.sprite_brush_resources.size(), 1u);
        if (!st.sprite_brush_resources.empty()) {
            CHECK(st.sprite_brush_resources[0].find("T_GLASS_A_TYPEA_LOOP_0001_Sprite") !=
                  std::string::npos);
        }
        CHECK(st.texture_quads >= 14u);
        CHECK_EQ(st.texture_upload_failures, 0u);
        CHECK_EQ(st.glyph_page_failures, 0u);
        CHECK_EQ(st.text_missing_glyphs, 0u);
        fx.fonts.release_textures(sink);
    }
}

TEST_CASE("real_screen_renderer: WB_GameOver ProgressBar draws real EXPbar textures")
{
    using namespace dg::ui::real;
    RealRenderFixture fx;
    if (!open_real_fixture(&fx)) {
        std::printf("         [note] skipped: %s\n", fx.skip_reason.c_str());
        return;
    }
    std::string err;
    SoftwareQuadSink sink(960, 540, 0x101018FFu);
    ScreenRuntime rt;
    rt.set_text_measure(make_real_text_measure(fx.fonts));
    InstantiateOptions options;
    options.language = "en";
    CHECK_MSG(rt.load_extracted(fx.catalog, "WB_GameOver", options, &err), err);
    rt.set_viewport(960.0f, 540.0f);
    rt.set_scale_mode(ScaleMode::Fit);
    fx.fonts.release_textures(sink);
    fx.textures.clear_uploads();
    RealScreenRenderer renderer(sink, fx.textures, fx.fonts);
    CHECK_MSG(renderer.render(rt, RealRenderOptions{}, &err), err);
    const RealRenderStats st = renderer.stats();
    CHECK_EQ(st.placeholder_quads, 0u);
    CHECK_EQ(st.unresolved_brushes, 0u);
    CHECK_EQ(st.texture_upload_failures, 0u);
    // Outer ornate frame + gauge background (EXPbar_Negative) + clipped fill
    // (EXPbar_Positive, tinted by FillColorAndOpacity) from the real bundle.
    CHECK(st.texture_quads >= 4u);
    CHECK_EQ(st.sprite_brushes, 2u);  // Icon_Outline / Icon PaperSprite
    bool gauge_tex = false;
    for (const std::string& p : st.texture_paths_used) {
        if (p.find("expbar_negative") != std::string::npos ||
            p.find("expbar_positive") != std::string::npos) {
            gauge_tex = true;
        }
    }
    CHECK(gauge_tex);
    fx.fonts.release_textures(sink);
}

#endif  // DG_UI_HAVE_REAL_ASSETS
