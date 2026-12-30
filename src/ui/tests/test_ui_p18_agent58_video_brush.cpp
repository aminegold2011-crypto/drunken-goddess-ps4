// Helper p18/agent-58: real movie/video brush frame registration tests.
//
// Covers the additive RealScreenRenderer::register_video_frame() API:
//   * key normalization, validation, replacement and texture cleanup,
//   * WB_Title Root/Movie -> M_EventScript drawing a registered decoded RGBA8
//     frame while keeping video_brushes / texture_quads / glyph stats intact,
//   * WB_Boot Root/AA_logo -> MP_Logo_Video_Mat staying skipped while the node
//     is Collapsed and drawing the frame once the runtime shows it.
// Asset-dependent checks skip cleanly when the converted bundle / baked atlas
// pages are not present on the machine (same policy as test_ui_real_renderer).
#include "test_framework.h"

#include <cstdint>
#include <cstdio>
#include <fstream>
#include <string>
#include <vector>

#if defined(DG_UI_HAVE_REAL_ASSETS)
#include "ui/real/dg_texture_library.h"
#include "ui/real/font_atlas_runtime.h"
#include "ui/real/real_screen_renderer.h"
#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_screen_runtime.h"
#include "ui/software_quad_sink.h"
#endif

#ifndef DG_UI_REPO_ROOT
#define DG_UI_REPO_ROOT "."
#endif

#if defined(DG_UI_HAVE_REAL_ASSETS)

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

struct VideoRenderFixture {
    WidgetCatalog catalog;
    dg::ui::real::FontAtlasRuntime fonts;
    bool available = false;
    std::string skip_reason;
};

bool open_video_fixture(VideoRenderFixture* fx)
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
    fx->available = true;
    return true;
}

bool open_library(dg::ui::real::DgTextureLibrary* lib, std::string* err)
{
    return lib->open("C:/dgps4-cache/bundle",
                     repo_path("analysis/ui/runtime/ui_texture_index.json"), err);
}

std::size_t count_rgb(const std::vector<uint8_t>& pixels, uint8_t r, uint8_t g, uint8_t b)
{
    std::size_t count = 0;
    for (std::size_t i = 0; i + 3 < pixels.size(); i += 4) {
        if (pixels[i] == r && pixels[i + 1] == g && pixels[i + 2] == b &&
            pixels[i + 3] == 255) {
            ++count;
        }
    }
    return count;
}

}  // namespace

TEST_CASE("video_brush: frame registration validation, replacement and cleanup")
{
    using namespace dg::ui::real;

    SoftwareQuadSink sink(8, 8);
    DgTextureLibrary lib;
    FontAtlasRuntime fonts;
    std::vector<uint8_t> frame_a(2 * 2 * 4, 255);
    std::vector<uint8_t> frame_b(2 * 2 * 4, 128);
    {
        RealScreenRenderer renderer(sink, lib, fonts);
        std::string err;
        CHECK(!renderer.register_video_frame("", 2, 2, frame_a.data(), &err));
        CHECK(!err.empty());
        err.clear();
        CHECK(!renderer.register_video_frame("M_EventScript", 0, 2, frame_a.data(), &err));
        CHECK(!err.empty());
        err.clear();
        CHECK(!renderer.register_video_frame("M_EventScript", 2, 0, frame_a.data(), &err));
        CHECK(!err.empty());
        err.clear();
        CHECK(!renderer.register_video_frame("M_EventScript", 2, 2, nullptr, &err));
        CHECK(!err.empty());
        CHECK_EQ(renderer.video_frame_count(), 0u);
        CHECK(!renderer.has_video_frame("M_EventScript"));

        CHECK_MSG(renderer.register_video_frame("M_EventScript", 2, 2, frame_a.data(), &err),
                  err);
        CHECK_EQ(renderer.video_frame_count(), 1u);
        CHECK(renderer.has_video_frame("M_EventScript"));
        CHECK(renderer.has_video_frame("m_eventscript"));
        CHECK(renderer.has_video_frame(
            "/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript"));
        CHECK(!renderer.has_video_frame("MP_Logo_Video_Mat"));
        // white fill + one video frame texture.
        CHECK_EQ(sink.live_textures(), 2u);

        // Re-registering under the full UE package path replaces the frame.
        CHECK_MSG(renderer.register_video_frame(
                      "/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript", 2, 2,
                      frame_b.data(), &err),
                  err);
        CHECK_EQ(renderer.video_frame_count(), 1u);
        CHECK_EQ(sink.live_textures(), 2u);

        renderer.clear_video_frames();
        CHECK_EQ(renderer.video_frame_count(), 0u);
        CHECK(!renderer.has_video_frame("M_EventScript"));
        CHECK_EQ(sink.live_textures(), 1u);

        CHECK_MSG(renderer.register_video_frame("MP_Logo_Video_Mat", 2, 2, frame_a.data(), &err),
                  err);
        CHECK(renderer.has_video_frame(
            "/Game/Bacchus/Movie/Logo/MP_Logo_Video_Mat.MP_Logo_Video_Mat"));
        CHECK_EQ(sink.live_textures(), 2u);
    }
    // Destructor destroys the white fill and every registered frame texture.
    CHECK_EQ(sink.live_textures(), 0u);
}

TEST_CASE("video_brush: WB_Title movie brush draws a registered frame, untouched without one")
{
    using namespace dg::ui::real;
    VideoRenderFixture fx;
    if (!open_video_fixture(&fx)) {
        std::printf("         [note] skipped: %s\n", fx.skip_reason.c_str());
        return;
    }
    std::string err;
    InstantiateOptions options;
    options.language = "en";
    ScreenRuntime rt;
    rt.set_text_measure(make_real_text_measure(fx.fonts));
    CHECK_MSG(rt.load_extracted(fx.catalog, "WB_Title", options, &err), err);
    rt.set_viewport(960.0f, 540.0f);
    rt.set_scale_mode(ScaleMode::Fit);
    rt.focus_first();

    // Baseline: no registered frame -> counted-but-skipped exactly as before.
    uint64_t baseline_hash = 0;
    std::vector<uint8_t> baseline_pixels;
    {
        SoftwareQuadSink sink(960, 540, 0x101018FFu);
        DgTextureLibrary lib;
        CHECK_MSG(open_library(&lib, &err), err);
        RealScreenRenderer renderer(sink, lib, fx.fonts);
        CHECK_MSG(renderer.render(rt, RealRenderOptions{}, &err), err);
        const RealRenderStats st = renderer.stats();
        CHECK_EQ(st.video_brushes, 1u);
        CHECK_EQ(st.video_quads, 0u);
        CHECK(st.video_frames_used.empty());
        CHECK_EQ(st.video_brush_resources.size(), 1u);
        CHECK_EQ(st.texture_quads, 12u);
        CHECK_EQ(st.glyph_quads, 119u);
        CHECK_EQ(st.unresolved_brushes, 0u);
        CHECK_EQ(st.placeholder_quads, 0u);
        baseline_hash = sink.fnv1a64();
        baseline_pixels = sink.pixels();
        CHECK_EQ(count_rgb(baseline_pixels, 255, 0, 255), 0u);
        fx.fonts.release_textures(sink);
    }

    // Solid magenta 16x9 RGBA8 frame registered by asset leaf name.
    std::vector<uint8_t> magenta(16 * 9 * 4);
    for (std::size_t i = 0; i < magenta.size(); i += 4) {
        magenta[i] = 255;
        magenta[i + 1] = 0;
        magenta[i + 2] = 255;
        magenta[i + 3] = 255;
    }
    uint64_t framed_hash = 0;
    {
        SoftwareQuadSink sink(960, 540, 0x101018FFu);
        DgTextureLibrary lib;
        CHECK_MSG(open_library(&lib, &err), err);
        RealScreenRenderer renderer(sink, lib, fx.fonts);
        CHECK_MSG(renderer.register_video_frame("M_EventScript", 16, 9, magenta.data(), &err), err);
        CHECK(renderer.has_video_frame("M_EventScript"));
        CHECK_MSG(renderer.render(rt, RealRenderOptions{}, &err), err);
        const RealRenderStats st = renderer.stats();
        CHECK_EQ(st.video_brushes, 1u);
        CHECK_EQ(st.video_quads, 1u);
        CHECK_EQ(st.video_frames_used.size(), 1u);
        if (!st.video_frames_used.empty()) {
            CHECK_EQ(st.video_frames_used[0], std::string("m_eventscript"));
        }
        // Movie quads are tracked separately from static brush texture quads.
        CHECK_EQ(st.texture_quads, 12u);
        CHECK_EQ(st.glyph_quads, 119u);
        CHECK_EQ(st.unresolved_brushes, 0u);
        CHECK_EQ(st.texture_upload_failures, 0u);
        framed_hash = sink.fnv1a64();
        CHECK(framed_hash != baseline_hash);
        const std::vector<uint8_t>& pixels = sink.pixels();
        const std::size_t magenta_pixels = count_rgb(pixels, 255, 0, 255);
        // The full-screen 16:9 video fills the 960x540 canvas behind the title
        // widgets; the UI covers part of it, so a large background region stays
        // the exact solid frame colour.
        CHECK(magenta_pixels > 100000u);
        CHECK(magenta_pixels < 518400u);
        CHECK_EQ(sink.live_textures(), 9u);  // 6 brushes + atlas page + white + frame
        fx.fonts.release_textures(sink);
        CHECK_EQ(sink.live_textures(), 8u);
    }

    // Clearing the frame restores the baseline pixels and hash exactly.
    {
        SoftwareQuadSink sink(960, 540, 0x101018FFu);
        DgTextureLibrary lib;
        CHECK_MSG(open_library(&lib, &err), err);
        RealScreenRenderer renderer(sink, lib, fx.fonts);
        CHECK_MSG(renderer.register_video_frame("M_EventScript", 16, 9, magenta.data(), &err), err);
        renderer.clear_video_frames();
        CHECK_EQ(renderer.video_frame_count(), 0u);
        CHECK_MSG(renderer.render(rt, RealRenderOptions{}, &err), err);
        const RealRenderStats st = renderer.stats();
        CHECK_EQ(st.video_brushes, 1u);
        CHECK_EQ(st.video_quads, 0u);
        CHECK(st.video_frames_used.empty());
        CHECK_EQ(sink.fnv1a64(), baseline_hash);
        CHECK(sink.pixels() == baseline_pixels);
        fx.fonts.release_textures(sink);
    }
}

TEST_CASE("video_brush: WB_Boot logo material draws only once AA_logo is shown")
{
    using namespace dg::ui::real;
    VideoRenderFixture fx;
    if (!open_video_fixture(&fx)) {
        std::printf("         [note] skipped: %s\n", fx.skip_reason.c_str());
        return;
    }
    std::string err;
    InstantiateOptions options;
    options.language = "en";
    ScreenRuntime rt;
    rt.set_text_measure(make_real_text_measure(fx.fonts));
    CHECK_MSG(rt.load_extracted(fx.catalog, "WB_Boot", options, &err), err);
    rt.set_viewport(480.0f, 270.0f);
    rt.set_scale_mode(ScaleMode::Fit);

    std::vector<uint8_t> green(16 * 9 * 4);
    for (std::size_t i = 0; i < green.size(); i += 4) {
        green[i] = 0;
        green[i + 1] = 255;
        green[i + 2] = 0;
        green[i + 3] = 255;
    }

    // Extracted WB_Boot defaults: AA_logo is Collapsed, so the registered
    // MP_Logo_Video_Mat frame is uploaded but not drawn and the frame is
    // pixel-identical to the baseline without any registered frame.
    uint64_t baseline_hash = 0;
    {
        SoftwareQuadSink sink(480, 270, 0x101018FFu);
        DgTextureLibrary lib;
        CHECK_MSG(open_library(&lib, &err), err);
        RealScreenRenderer renderer(sink, lib, fx.fonts);
        CHECK_MSG(renderer.render(rt, RealRenderOptions{}, &err), err);
        const RealRenderStats st = renderer.stats();
        CHECK_EQ(st.video_brushes, 0u);
        CHECK_EQ(st.video_quads, 0u);
        CHECK_EQ(st.material_brushes, 1u);
        baseline_hash = sink.fnv1a64();
        fx.fonts.release_textures(sink);
    }
    {
        SoftwareQuadSink sink(480, 270, 0x101018FFu);
        DgTextureLibrary lib;
        CHECK_MSG(open_library(&lib, &err), err);
        RealScreenRenderer renderer(sink, lib, fx.fonts);
        CHECK_MSG(renderer.register_video_frame("MP_Logo_Video_Mat", 16, 9, green.data(), &err),
                  err);
        CHECK(renderer.has_video_frame("MP_Logo_Video_Mat"));
        CHECK_MSG(renderer.render(rt, RealRenderOptions{}, &err), err);
        const RealRenderStats st = renderer.stats();
        CHECK_EQ(st.video_brushes, 0u);
        CHECK_EQ(st.video_quads, 0u);
        CHECK(st.video_frames_used.empty());
        CHECK_EQ(sink.fnv1a64(), baseline_hash);
        CHECK_EQ(count_rgb(sink.pixels(), 0, 255, 0), 0u);
        fx.fonts.release_textures(sink);
    }

    // Runtime state from WB_Boot ExecuteUbergraph (L15 AA_logo.SetVisibility(3),
    // HitTestInvisible): the full-screen logo frame is drawn.
    CHECK(rt.set_visibility("Root/AA_logo", Visibility::HitTestInvisible));
    {
        SoftwareQuadSink sink(480, 270, 0x101018FFu);
        DgTextureLibrary lib;
        CHECK_MSG(open_library(&lib, &err), err);
        RealScreenRenderer renderer(sink, lib, fx.fonts);
        CHECK_MSG(renderer.register_video_frame(
                      "/Game/Bacchus/Movie/Logo/MP_Logo_Video_Mat.MP_Logo_Video_Mat", 16, 9,
                      green.data(), &err),
                  err);
        CHECK_MSG(renderer.render(rt, RealRenderOptions{}, &err), err);
        const RealRenderStats st = renderer.stats();
        CHECK_EQ(st.video_brushes, 1u);
        CHECK_EQ(st.video_quads, 1u);
        CHECK_EQ(st.video_frames_used.size(), 1u);
        if (!st.video_frames_used.empty()) {
            CHECK_EQ(st.video_frames_used[0], std::string("mp_logo_video_mat"));
        }
        CHECK_EQ(st.material_brushes, 1u);
        CHECK_EQ(st.unresolved_brushes, 0u);
        const std::size_t green_pixels = count_rgb(sink.pixels(), 0, 255, 0);
        CHECK(green_pixels > 15000u);  // 480x270 = 129600 px canvas
        CHECK(green_pixels < 129600u);
        CHECK(sink.fnv1a64() != baseline_hash);
        fx.fonts.release_textures(sink);
    }
}

#endif  // DG_UI_HAVE_REAL_ASSETS
