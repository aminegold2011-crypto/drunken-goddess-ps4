// Tests for real PaperSprite brush rendering (helper slice p18/agent-48).
//
// PaperSprite assets (`<source>_Sprite`) are resolved to the underlying
// Texture2D registered by the asset converter as role `paper_sprite_texture`
// (docs/formats/ui_runtime_bundle.md) and drawn through the real textured-quad
// path of RealScreenRenderer instead of being left undrawn.
#include "test_framework.h"

#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <string>
#include <vector>

#include "ui/runtime/ui_screen_runtime.h"

#ifndef DG_UI_REPO_ROOT
#define DG_UI_REPO_ROOT "."
#endif

#if defined(DG_UI_HAVE_REAL_ASSETS)

#include "ui/real/dg_texture_library.h"
#include "ui/real/font_atlas_runtime.h"
#include "ui/real/real_screen_renderer.h"
#include "ui/real/ui_texture_index.h"
#include "ui/runtime/ui_catalog.h"
#include "ui/software_quad_sink.h"

using namespace dg::ui;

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

struct SpriteFixture {
    WidgetCatalog catalog;
    dg::ui::real::FontAtlasRuntime fonts;
    dg::ui::real::DgTextureLibrary textures;
    bool available = false;
    std::string skip_reason;
};

bool open_sprite_fixture(SpriteFixture* fx)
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

const char* kGlassSpritePath =
    "/Game/Bacchus/Art/Prop/Glass/Texture/T_GLASS_A_TYPEA_LOOP/"
    "T_GLASS_A_TYPEA_LOOP_0001_Sprite.T_GLASS_A_TYPEA_LOOP_0001_Sprite";

std::string synthetic_sprite_screen(const char* name, const char* sprite_path,
                                    float width = 240.0f, float height = 240.0f)
{
    char buf[1600];
    std::snprintf(buf, sizeof(buf),
                  R"json({"schema":"dgps4.ui_screen/1","name":"sprite_probe",
     "design_size":[%.1f,%.1f],
     "root":{"type":"CanvasPanel","name":"Root","visibility":"SelfHitTestInvisible",
      "children":[
       {"type":"Image","name":"Glass","visibility":"Visible",
        "brush":{"ImageSize":{"x":%.1f,"y":%.1f},
                 "ResourceObject":{"name":"%s","class":"PaperSprite",
                                   "path":"%s"}},
        "slot":{"class":"CanvasPanelSlot","anchors":[0,0,0,0],
                "offsets":[0,0,%.1f,%.1f],"alignment":[0,0]}}
      ]}})json",
                  width, height, width, height, name, sprite_path, width, height);
    return std::string(buf);
}

}  // namespace

TEST_CASE("sprite_brush: PaperSprite resolves to its linked Texture2D in the index")
{
    using namespace dg::ui::real;

    // Synthetic index: proves the `_Sprite` suffix stripping rules without the
    // converted bundle.
    UiTextureIndex index;
    std::string err;
    const char* json = R"json({"schema":"dg.ui-texture-index/1","entries":{
      "t_demo_tex":{"name":"T_Demo_Tex","ue_path":"/Game/Demo/T_Demo_Tex.T_Demo_Tex",
        "runtime_path":"textures/demo/t_demo_tex","pack":"textures",
        "pack_path":"textures/demo/t_demo_tex","format":"bc3","width":8,"height":8,
        "resolved_by":"unit"}}})json";
    CHECK_MSG(index.load_json(json, &err), err);

    // Name form (`T_Demo_Tex_Sprite`), object path form, and case-insensitive
    // suffix all resolve to the underlying texture `T_Demo_Tex`.
    const UiTextureEntry* by_name =
        resolve_sprite_texture(index, "T_Demo_Tex_Sprite", "");
    CHECK(by_name != nullptr);
    if (by_name != nullptr) {
        CHECK_EQ(by_name->name, std::string("T_Demo_Tex"));
        CHECK_EQ(by_name->runtime_path, std::string("textures/demo/t_demo_tex"));
    }
    const UiTextureEntry* by_path = resolve_sprite_texture(
        index, "", "/Game/Demo/T_Demo_Tex_Sprite.T_Demo_Tex_Sprite");
    CHECK(by_path == by_name);
    const UiTextureEntry* lower =
        resolve_sprite_texture(index, "t_demo_tex_sprite", "");
    CHECK(lower == by_name);

    // A non-`_Sprite` resource is not a PaperSprite link, and an unknown
    // sprite resolves to nothing (never silently substitutes another texture).
    CHECK(resolve_sprite_texture(index, "T_Demo_Tex", "") == nullptr);
    CHECK(resolve_sprite_texture(index, "T_Unknown_Sprite", "") == nullptr);
    CHECK(resolve_sprite_texture(index, "", "/Game/Demo/Other_Sprite.Other_Sprite") == nullptr);

    SpriteFixture fx;
    if (!open_sprite_fixture(&fx)) {
        std::printf("         [note] bundle skipped: %s\n", fx.skip_reason.c_str());
        return;
    }
    // Real committed index + bundle: T_GLASS_A_TYPEA_LOOP_0001_Sprite renders
    // T_GLASS_A_TYPEA_LOOP_0001 (1200x1200 BC3, role paper_sprite_texture).
    const UiTextureEntry* glass =
        resolve_sprite_texture(fx.textures.index(), "T_GLASS_A_TYPEA_LOOP_0001_Sprite",
                               kGlassSpritePath);
    CHECK(glass != nullptr);
    if (glass != nullptr) {
        CHECK_EQ(glass->name, std::string("T_GLASS_A_TYPEA_LOOP_0001"));
        CHECK_EQ(glass->runtime_path,
                 std::string("textures/ui/art/prop/glass/texture/t_glass_a_typea_loop/"
                             "t_glass_a_typea_loop_0001"));
        CHECK_EQ(glass->pack, std::string("textures"));
        CHECK_EQ(glass->pack_path,
                 std::string("textures/art/prop/glass/texture/t_glass_a_typea_loop/"
                             "t_glass_a_typea_loop_0001"));
        CHECK_EQ(glass->width, 1200u);
        CHECK_EQ(glass->height, 1200u);
        CHECK_EQ(glass->format_name, std::string("bc3"));
    }
    // The standalone texture name is not a sprite link (no `_Sprite` suffix).
    CHECK(resolve_sprite_texture(fx.textures.index(), "T_GLASS_A_TYPEA_LOOP_0001",
                                 "") == nullptr);
}

TEST_CASE("sprite_brush: synthetic PaperSprite image draws real glass pixels, unknown sprite is a counted gap")
{
    using namespace dg::ui::real;
    SpriteFixture fx;
    if (!open_sprite_fixture(&fx)) {
        std::printf("         [note] skipped: %s\n", fx.skip_reason.c_str());
        return;
    }
    std::string err;

    // Known sprite: the PaperSprite brush is drawn through the real texture
    // path with the glass texture's alpha coverage and colour variation.
    {
        SoftwareQuadSink sink(240, 240, 0x00000000u);
        ScreenRuntime rt;
        rt.set_text_measure(make_real_text_measure(fx.fonts));
        CHECK_MSG(rt.load_synthetic(
                      synthetic_sprite_screen("T_GLASS_A_TYPEA_LOOP_0001_Sprite",
                                              kGlassSpritePath),
                      &err),
                  err);
        rt.set_viewport(240.0f, 240.0f);
        rt.set_scale_mode(ScaleMode::Fit);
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
        CHECK_EQ(st.sprite_quads, 1u);
        CHECK_EQ(st.unresolved_sprite_brushes, 0u);
        CHECK_EQ(st.texture_quads, 1u);
        CHECK_EQ(st.texture_upload_failures, 0u);
        CHECK_EQ(st.sprite_brush_resources.size(), 1u);
        CHECK_EQ(st.texture_paths_used.size(), 1u);
        if (!st.texture_paths_used.empty()) {
            CHECK_EQ(st.texture_paths_used[0],
                     std::string("textures/ui/art/prop/glass/texture/"
                                 "t_glass_a_typea_loop/t_glass_a_typea_loop_0001"));
        }
        const std::vector<uint8_t>& px = sink.pixels();
        uint32_t nonzero_alpha = 0;
        uint32_t opaque_pixels = 0;
        uint32_t partial_pixels = 0;
        std::vector<uint32_t> colors;
        for (std::size_t i = 0; i < px.size(); i += 4) {
            const uint8_t a = px[i + 3];
            if (a > 0) {
                ++nonzero_alpha;
                if (a == 255) {
                    ++opaque_pixels;
                } else {
                    ++partial_pixels;
                }
                colors.push_back((static_cast<uint32_t>(px[i]) << 16) |
                                 (static_cast<uint32_t>(px[i + 1]) << 8) |
                                 static_cast<uint32_t>(px[i + 2]));
            }
        }
        std::sort(colors.begin(), colors.end());
        colors.erase(std::unique(colors.begin(), colors.end()), colors.end());
        // The glass sprite texture is a binary-coverage mask (alpha 0 or 255)
        // with a colour gradient inside the glass; both are visible in the
        // real-texel composite (7027 covered pixels out of 57600 at 240x240).
        CHECK_EQ(nonzero_alpha, 7027u);
        CHECK_EQ(opaque_pixels, nonzero_alpha);
        CHECK_EQ(partial_pixels, 0u);
        CHECK(colors.size() > 64u);
        CHECK_EQ(fx.textures.stats().uploads, 1u);
        fx.fonts.release_textures(sink);
    }

    // Unknown sprite: counted as an unresolved sprite brush, never drawn and
    // never reported as a missing Texture2D or placeholder.
    {
        SoftwareQuadSink sink(240, 240, 0x00000000u);
        ScreenRuntime rt;
        rt.set_text_measure(make_real_text_measure(fx.fonts));
        CHECK_MSG(rt.load_synthetic(
                      synthetic_sprite_screen("T_NOT_IN_BUNDLE_Sprite",
                                              "/Game/Test/T_NOT_IN_BUNDLE_Sprite."
                                              "T_NOT_IN_BUNDLE_Sprite"),
                      &err),
                  err);
        rt.set_viewport(240.0f, 240.0f);
        rt.set_scale_mode(ScaleMode::Fit);
        fx.fonts.release_textures(sink);
        fx.textures.clear_uploads();
        RealScreenRenderer renderer(sink, fx.textures, fx.fonts);
        CHECK_MSG(renderer.render(rt, RealRenderOptions{}, &err), err);
        const RealRenderStats st = renderer.stats();
        CHECK_EQ(st.placeholder_quads, 0u);
        CHECK_EQ(st.unresolved_brushes, 0u);
        CHECK_EQ(st.sprite_brushes, 1u);
        CHECK_EQ(st.sprite_quads, 0u);
        CHECK_EQ(st.unresolved_sprite_brushes, 1u);
        CHECK_EQ(st.texture_quads, 0u);
        CHECK_EQ(st.sprite_brush_resources.size(), 1u);
        uint32_t nonzero_alpha = 0;
        const std::vector<uint8_t>& px = sink.pixels();
        for (std::size_t i = 3; i < px.size(); i += 4) {
            if (px[i] != 0) {
                ++nonzero_alpha;
            }
        }
        CHECK_EQ(nonzero_alpha, 0u);
        fx.fonts.release_textures(sink);
    }
}

TEST_CASE("sprite_brush: WB_GameMenu and WB_GameOver draw their glass PaperSprite icons")
{
    using namespace dg::ui::real;
    SpriteFixture fx;
    if (!open_sprite_fixture(&fx)) {
        std::printf("         [note] skipped: %s\n", fx.skip_reason.c_str());
        return;
    }
    std::string err;
    const std::string glass_path =
        "textures/ui/art/prop/glass/texture/t_glass_a_typea_loop/"
        "t_glass_a_typea_loop_0001";
    const auto has_path = [](const std::vector<std::string>& paths,
                             const std::string& needle) {
        for (const std::string& p : paths) {
            if (p == needle) {
                return true;
            }
        }
        return false;
    };

    // WB_GameMenu: GlassIcon (220x220 PaperSprite Image) is now drawn (+1
    // textured quad, +1 texture path over the texture-only baseline).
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
        CHECK_EQ(st.sprite_quads, 1u);
        CHECK_EQ(st.unresolved_sprite_brushes, 0u);
        CHECK_EQ(st.texture_quads, 19u);
        CHECK_EQ(st.texture_paths_used.size(), 14u);
        CHECK(has_path(st.texture_paths_used, glass_path));
        CHECK_EQ(st.texture_upload_failures, 0u);
        fx.fonts.release_textures(sink);
    }

    // WB_GameOver embeds WB_GameOver_Gauge: Icon and Icon_Outline are two
    // PaperSprite quads (outline tinted black, 1.1x scale transform).
    {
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
        CHECK_EQ(st.sprite_brushes, 2u);
        CHECK_EQ(st.sprite_quads, 2u);
        CHECK_EQ(st.unresolved_sprite_brushes, 0u);
        CHECK_EQ(st.texture_quads, 6u);
        CHECK_EQ(st.texture_paths_used.size(), 5u);
        CHECK(has_path(st.texture_paths_used, glass_path));
        CHECK_EQ(st.texture_upload_failures, 0u);
        fx.fonts.release_textures(sink);
    }

    // Standalone gauge widget: its root is 200x200, the two sprite icons are
    // the only textured draws, so every textured quad here is a sprite quad.
    {
        SoftwareQuadSink sink(400, 400, 0x101018FFu);
        ScreenRuntime rt;
        rt.set_text_measure(make_real_text_measure(fx.fonts));
        InstantiateOptions options;
        options.language = "en";
        CHECK_MSG(rt.load_extracted(fx.catalog, "WB_GameOver_Gauge", options, &err), err);
        rt.set_viewport(400.0f, 400.0f);
        rt.set_scale_mode(ScaleMode::Fit);
        fx.fonts.release_textures(sink);
        fx.textures.clear_uploads();
        RealScreenRenderer renderer(sink, fx.textures, fx.fonts);
        CHECK_MSG(renderer.render(rt, RealRenderOptions{}, &err), err);
        const RealRenderStats st = renderer.stats();
        CHECK_EQ(st.placeholder_quads, 0u);
        CHECK_EQ(st.unresolved_brushes, 0u);
        CHECK_EQ(st.sprite_brushes, 2u);
        CHECK_EQ(st.sprite_quads, 2u);
        CHECK_EQ(st.unresolved_sprite_brushes, 0u);
        CHECK_EQ(st.texture_quads, 5u);  // gauge frame + EXPbar bg/fill + 2 glass sprites
        CHECK_EQ(st.texture_paths_used.size(), 4u);
        CHECK(has_path(st.texture_paths_used, glass_path));
        CHECK_EQ(st.transformed_quads, 2u);  // Icon_Outline 1.1x scale + one gauge transform
        fx.fonts.release_textures(sink);
    }
}

#endif  // DG_UI_HAVE_REAL_ASSETS
