// Host test for the shared 2D UI scene used by dg_ps4_ui2d (compiled only when
// the d04 renderer adapter is available).
#include "test_framework.h"

#include <cstdint>
#include <string>
#include <vector>

#include "render/renderer.h"
#include "ui/ui2d_scene.h"

using namespace dg::ui;

namespace {

struct Rgba {
    uint8_t r = 0, g = 0, b = 0, a = 0;
};

Rgba pixel_at(const std::vector<uint8_t>& fb, uint32_t width, uint32_t x, uint32_t y)
{
    const std::size_t off = (static_cast<std::size_t>(y) * width + x) * 4u;
    return Rgba{fb[off + 0], fb[off + 1], fb[off + 2], fb[off + 3]};
}

}  // namespace

TEST_CASE("ui2d scene: uninitialized renderer / invalid config fail cleanly")
{
    dg::render::Renderer uninit;
    Ui2dScene scene(uninit);
    Ui2dSceneConfig cfg;
    std::string error;
    CHECK(!scene.initialize(cfg, &error));
    CHECK(!scene.isInitialized());
    CHECK(!scene.renderFrame(0, dg::render::Color::black(), nullptr, &error));

    dg::render::RendererConfig rcfg;
    rcfg.backend = dg::render::BackendKind::Software;
    rcfg.width = 320;
    rcfg.height = 180;
    dg::render::Renderer renderer;
    CHECK(renderer.initialize(rcfg, &error));
    Ui2dScene valid_scene(renderer);
    Ui2dSceneConfig bad_cfg;
    bad_cfg.width = 0;
    bad_cfg.height = 180;
    CHECK(!valid_scene.initialize(bad_cfg, &error));
    CHECK_EQ(renderer.stats().live_textures, 0u);
    CHECK_EQ(renderer.stats().live_pipelines, 0u);
    renderer.shutdown();
}

TEST_CASE("ui2d scene: two deterministic frames exercise texture create/update and real font text")
{
    dg::render::RendererConfig rcfg;
    rcfg.backend = dg::render::BackendKind::Software;
    rcfg.width = 640;
    rcfg.height = 360;
    dg::render::Renderer renderer;
    std::string error;
    CHECK(renderer.initialize(rcfg, &error));

    Ui2dScene scene(renderer);
    Ui2dSceneConfig scfg;
    scfg.width = 640;
    scfg.height = 360;
    CHECK(scene.initialize(scfg, &error));
    CHECK(scene.isInitialized());
    CHECK_EQ(renderer.stats().live_textures, 1u);   // checker texture
    CHECK_EQ(renderer.stats().live_pipelines, 2u);  // quad + D04RenderSink pipelines

    const dg::render::Color clear(14, 22, 42, 255);
    Ui2dFrameMetrics frame0;
    CHECK(scene.renderFrame(0, clear, &frame0, &error));
    CHECK_EQ(frame0.frame_index, 1u);
    CHECK_EQ(frame0.line1.quad_count, 20u);
    CHECK_EQ(frame0.line2.quad_count, 22u);
    CHECK_EQ(frame0.line1.replacement_glyph_count, 0u);
    CHECK_EQ(frame0.line2.replacement_glyph_count, 0u);
    CHECK_EQ(frame0.line1.notdef_glyph_count, 0u);
    CHECK_EQ(frame0.line2.notdef_glyph_count, 0u);
    CHECK_EQ(frame0.line1.missing_glyph_count, 0u);
    CHECK_EQ(frame0.line2.missing_glyph_count, 0u);
    CHECK_EQ(frame0.line1.overflow_count, 0u);
    CHECK_EQ(frame0.line2.overflow_count, 0u);
    CHECK_EQ(frame0.texture_uploads, 2u);  // atlas create + update (new glyphs)
    CHECK_EQ(frame0.draw_calls, 45u);      // 3 scene quads + 42 glyph quads
    CHECK_EQ(frame0.triangles, 90u);
    CHECK_EQ(scene.checker_updates(), 0u);

    std::vector<uint8_t> fb0;
    CHECK(renderer.captureFrame(fb0, &error));
    CHECK_EQ(fb0.size(), static_cast<std::size_t>(640u * 360u * 4u));

    Ui2dFrameMetrics frame1;
    CHECK(scene.renderFrame(1, clear, &frame1, &error));
    CHECK_EQ(frame1.frame_index, 2u);
    CHECK_EQ(frame1.line1.quad_count, 20u);
    CHECK_EQ(frame1.line2.quad_count, 22u);
    CHECK_EQ(frame1.texture_uploads, 0u);  // atlas already synced
    CHECK_EQ(frame1.draw_calls, 45u);
    CHECK_EQ(frame1.triangles, 90u);
    CHECK_EQ(scene.checker_updates(), 1u);

    std::vector<uint8_t> fb1;
    CHECK(renderer.captureFrame(fb1, &error));
    CHECK_EQ(fb1.size(), fb0.size());
    CHECK(scene.draw_calls_per_frame() == 45u);
    CHECK(scene.triangles_per_frame() == 90u);
    CHECK_EQ(scene.texture_uploads_total(), 2u);
    CHECK_EQ(scene.sink_failures(), 0u);

    const dg::render::RenderStats mid = renderer.stats();
    CHECK_EQ(mid.frame_index, 2u);
    CHECK_EQ(mid.frames_begun, 2u);
    CHECK_EQ(mid.draw_calls, 90u);
    CHECK_EQ(mid.triangles, 180u);
    CHECK_EQ(mid.rejected_commands, 0u);
    CHECK_EQ(mid.texture_creates, 2u);  // checker + glyph atlas page
    CHECK_EQ(mid.pipeline_creates, 2u);
    CHECK_EQ(mid.live_textures, 2u);
    CHECK_EQ(mid.live_pipelines, 2u);
    CHECK(!mid.in_frame);

    // Checker panel occupies x=[396.8,540.8), y=[180,324). In frame 0 the panel
    // shows palette A (220,80,40)/(40,80,220); frame 1 shows palette B
    // (40,200,120)/(230,210,60) after updateTexture().
    uint32_t a_orange_f0 = 0, b_green_f0 = 0;
    uint32_t a_orange_f1 = 0, b_green_f1 = 0;
    for (uint32_t y = 182; y < 322; ++y) {
        for (uint32_t x = 400; x < 538; ++x) {
            const Rgba p0 = pixel_at(fb0, 640, x, y);
            const Rgba p1 = pixel_at(fb1, 640, x, y);
            if (p0.r == 220 && p0.g == 80 && p0.b == 40 && p0.a == 255) {
                ++a_orange_f0;
            }
            if (p0.r == 40 && p0.g == 200 && p0.b == 120 && p0.a == 255) {
                ++b_green_f0;
            }
            if (p1.r == 220 && p1.g == 80 && p1.b == 40 && p1.a == 255) {
                ++a_orange_f1;
            }
            if (p1.r == 40 && p1.g == 200 && p1.b == 120 && p1.a == 255) {
                ++b_green_f1;
            }
        }
    }
    CHECK_GT(a_orange_f0, 100u);
    CHECK_EQ(b_green_f0, 0u);
    CHECK_EQ(a_orange_f1, 0u);
    CHECK_GT(b_green_f1, 100u);

    // Text glyphs (tint 0xFFF2C8 = 255,242,200 for line 1) must produce bright
    // pixels inside the backdrop band on both frames.
    uint32_t bright_f0 = 0, bright_f1 = 0;
    for (uint32_t y = 24; y < 150; ++y) {
        for (uint32_t x = 30; x < 600; ++x) {
            const Rgba p0 = pixel_at(fb0, 640, x, y);
            const Rgba p1 = pixel_at(fb1, 640, x, y);
            if (p0.r > 200 && p0.g > 150) {
                ++bright_f0;
            }
            if (p1.r > 200 && p1.g > 150) {
                ++bright_f1;
            }
        }
    }
    CHECK_GT(bright_f0, 200u);
    CHECK_EQ(bright_f0, bright_f1);

    // Only pixels inside the panel changed between frames (texture swap); the
    // clear colour and glyphs stay identical.
    const Rgba corner0 = pixel_at(fb0, 640, 2, 2);
    const Rgba corner1 = pixel_at(fb1, 640, 2, 2);
    CHECK_EQ(corner0.r, clear.r);
    CHECK_EQ(corner0.g, clear.g);
    CHECK_EQ(corner0.b, clear.b);
    CHECK_EQ(corner0.a, 255u);
    CHECK_EQ(corner1.r, clear.r);
    CHECK_EQ(corner1.g, clear.g);
    CHECK_EQ(corner1.b, clear.b);

    scene.shutdown();
    const dg::render::RenderStats after = renderer.stats();
    CHECK_EQ(after.live_textures, 0u);
    CHECK_EQ(after.live_pipelines, 0u);
    CHECK_EQ(after.texture_destroys, after.texture_creates);
    CHECK_EQ(after.pipeline_destroys, after.pipeline_creates);
    renderer.shutdown();
}
