// Integration tests for the d04 renderer adapter (compiled only when the d04
// renderer sources are available; see src/ui/CMakeLists.txt).
#include "test_framework.h"

#include <cstdint>
#include <fstream>
#include <string>
#include <vector>

#include "render/renderer.h"
#include "test_helpers.h"
#include "ui/d04_render_sink.h"
#include "ui/text_renderer.h"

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

std::size_t file_size(const std::string& path)
{
    std::ifstream in(path, std::ios::binary | std::ios::ate);
    if (!in) {
        return 0;
    }
    return static_cast<std::size_t>(in.tellg());
}

}  // namespace

TEST_CASE("d04 adapter: pipeline/error paths, alpha-to-RGBA upload and drawRect mapping")
{
    const uint8_t alpha[4] = {255, 0, 0, 255};

    // Uninitialized renderer: construction and every operation fail cleanly.
    {
        dg::render::Renderer uninit;
        D04RenderSink bad(uninit);
        CHECK(!bad.ready());
        CHECK_EQ(bad.pipeline(), dg::render::kInvalidPipeline);
        CHECK_GT(bad.failure_count(), 0u);
        const uint64_t failures = bad.failure_count();
        CHECK_EQ(bad.create_alpha_texture(2, 2, alpha), kInvalidTexture);
        CHECK_GT(bad.failure_count(), failures);
        bad.update_alpha_texture(1, 2, 2, alpha);
        bad.destroy_texture(1);
        TextQuad quad;
        quad.w = 4.0f;
        quad.h = 4.0f;
        quad.texture = 1;
        bad.draw_textured_quad(quad);
        CHECK_GE(bad.failure_count(), failures + 4u);
    }

    dg::render::RendererConfig cfg;
    cfg.backend = dg::render::BackendKind::Software;
    cfg.width = 160;
    cfg.height = 80;
    dg::render::Renderer renderer;
    std::string error;
    CHECK(renderer.initialize(cfg, &error));
    CHECK_EQ(renderer.stats().live_pipelines, 0u);

    {
        D04RenderSink sink(renderer);
        CHECK(sink.ready());
        CHECK_NE(sink.pipeline(), dg::render::kInvalidPipeline);
        CHECK_EQ(sink.failure_count(), 0u);
        CHECK_EQ(renderer.stats().live_pipelines, 1u);

        // Input validation: bad buffers do not reach the d04 renderer.
        CHECK_EQ(sink.create_alpha_texture(0, 2, alpha), kInvalidTexture);
        CHECK_EQ(sink.create_alpha_texture(2, 0, alpha), kInvalidTexture);
        CHECK_EQ(sink.create_alpha_texture(2, 2, nullptr), kInvalidTexture);
        CHECK_EQ(sink.live_texture_count(), 0u);
        CHECK_EQ(renderer.stats().live_textures, 0u);

        const TextureId tex = sink.create_alpha_texture(2, 2, alpha);
        CHECK_NE(tex, kInvalidTexture);
        CHECK_EQ(sink.live_texture_count(), static_cast<std::size_t>(1));
        CHECK_EQ(renderer.stats().live_textures, 1u);

        // Bad update / destroy arguments are rejected and counted.
        uint64_t failures = sink.failure_count();
        sink.update_alpha_texture(tex, 3, 2, alpha);  // dimension mismatch
        CHECK_GT(sink.failure_count(), failures);
        failures = sink.failure_count();
        sink.update_alpha_texture(9999, 2, 2, alpha);
        CHECK_GT(sink.failure_count(), failures);
        failures = sink.failure_count();
        sink.destroy_texture(9999);
        CHECK_GT(sink.failure_count(), failures);

        // Bad quad arguments / drawing outside a frame fail without drawing.
        TextQuad quad;
        quad.texture = tex;
        quad.w = 20.0f;
        quad.h = 20.0f;
        quad.x = 10.0f;
        quad.y = 10.0f;
        quad.u0 = 0.0f;
        quad.v0 = 0.0f;
        quad.u1 = 1.0f;
        quad.v1 = 1.0f;
        quad.rgba = 0xFF8040FFu;  // opaque orange

        TextQuad invalid = quad;
        invalid.w = 0.0f;
        failures = sink.failure_count();
        sink.draw_textured_quad(invalid);
        CHECK_GT(sink.failure_count(), failures);
        invalid = quad;
        invalid.texture = 9999;
        failures = sink.failure_count();
        sink.draw_textured_quad(invalid);
        CHECK_GT(sink.failure_count(), failures);
        CHECK_EQ(renderer.stats().draw_calls, 0u);

        failures = sink.failure_count();
        const uint64_t rejected = renderer.stats().rejected_commands;
        sink.draw_textured_quad(quad);  // outside beginFrame/endFrame
        CHECK_GT(sink.failure_count(), failures);
        CHECK_GT(renderer.stats().rejected_commands, rejected);
        CHECK_EQ(renderer.stats().draw_calls, 0u);

        // Frame 1: texel (0,0) and (1,1) opaque, (1,0) and (0,1) transparent.
        CHECK(renderer.beginFrame(dg::render::Color(0, 0, 0, 255), &error));
        sink.draw_textured_quad(quad);
        CHECK_EQ(renderer.stats().draw_calls, 1u);
        CHECK(renderer.endFrame(&error));
        std::vector<uint8_t> fb;
        CHECK(renderer.captureFrame(fb, &error));
        CHECK_EQ(fb.size(), static_cast<std::size_t>(160u * 80u * 4u));

        // Quad covers [10,30) x [10,30): each texel maps to a 10x10 block.
        const Rgba tl = pixel_at(fb, 160, 15, 15);
        CHECK_EQ(tl.r, 255);
        CHECK_EQ(tl.g, 128);
        CHECK_EQ(tl.b, 64);
        CHECK_EQ(tl.a, 255);
        const Rgba tr = pixel_at(fb, 160, 25, 15);
        CHECK_EQ(tr.r, 0);
        CHECK_EQ(tr.g, 0);
        CHECK_EQ(tr.b, 0);
        CHECK_EQ(tr.a, 255);
        const Rgba bl = pixel_at(fb, 160, 15, 25);
        CHECK_EQ(bl.r, 0);
        CHECK_EQ(bl.g, 0);
        CHECK_EQ(bl.b, 0);
        const Rgba br = pixel_at(fb, 160, 25, 25);
        CHECK_EQ(br.r, 255);
        CHECK_EQ(br.g, 128);
        CHECK_EQ(br.b, 64);
        const Rgba outside = pixel_at(fb, 160, 2, 2);
        CHECK_EQ(outside.r, 0);
        CHECK_EQ(outside.g, 0);
        CHECK_EQ(outside.b, 0);
        CHECK_EQ(outside.a, 255);

        // Frame 2: updateTexture swaps the coverage (inverted checkerboard).
        const uint8_t alpha2[4] = {0, 255, 255, 0};
        sink.update_alpha_texture(tex, 2, 2, alpha2);
        CHECK(renderer.beginFrame(dg::render::Color(0, 0, 0, 255), &error));
        sink.draw_textured_quad(quad);
        CHECK(renderer.endFrame(&error));
        fb.clear();
        CHECK(renderer.captureFrame(fb, &error));
        const Rgba tl2 = pixel_at(fb, 160, 15, 15);
        CHECK_EQ(tl2.r, 0);
        CHECK_EQ(tl2.g, 0);
        CHECK_EQ(tl2.b, 0);
        const Rgba tr2 = pixel_at(fb, 160, 25, 15);
        CHECK_EQ(tr2.r, 255);
        CHECK_EQ(tr2.g, 128);
        CHECK_EQ(tr2.b, 64);

        // Explicit destroy removes the d04 texture.
        sink.destroy_texture(tex);
        CHECK_EQ(sink.live_texture_count(), static_cast<std::size_t>(0));
        CHECK_EQ(renderer.stats().live_textures, 0u);

        // A leftover texture is reclaimed by the sink destructor below.
        const TextureId leftover = sink.create_alpha_texture(2, 2, alpha);
        CHECK_NE(leftover, kInvalidTexture);
        CHECK_EQ(sink.live_texture_count(), static_cast<std::size_t>(1));
    }

    CHECK_EQ(renderer.stats().live_textures, 0u);
    CHECK_EQ(renderer.stats().live_pipelines, 0u);
    renderer.shutdown();
}

TEST_CASE("d04 adapter: TextRenderer end-to-end through the d04 software backend")
{
    FontStack stack = testhelpers::make_default_stack(dg::ui::discover_system_fonts());
    dg::render::RendererConfig cfg;
    cfg.backend = dg::render::BackendKind::Software;
    cfg.width = 360;
    cfg.height = 100;
    dg::render::Renderer renderer;
    std::string error;
    CHECK(renderer.initialize(cfg, &error));

    TextRenderer text;
    TextStyle style;
    style.pixel_size = 26.0f;
    style.rgba = 0xFFE0A0FFu;
    const char* sample = "D04 UI Text 123";
    const RectF box{12.0f, 16.0f, 0.0f, 0.0f};

    std::vector<uint8_t> frame1;
    uint32_t quad_count = 0;
    {
        D04RenderSink sink(renderer);
        CHECK(sink.ready());

        CHECK(renderer.beginFrame(dg::render::Color(11, 16, 32, 255), &error));
        const TextMetrics m = text.draw(sink, stack, sample, style, box);
        quad_count = m.quad_count;
        CHECK_GT(m.quad_count, 5u);
        CHECK_EQ(m.missing_glyph_count, 0u);
        CHECK_EQ(m.overflow_count, 0u);
        CHECK_GT(m.texture_upload_count, 0u);
        CHECK_EQ(renderer.stats().draw_calls, static_cast<uint64_t>(m.quad_count));
        CHECK_EQ(renderer.stats().live_textures, 1u);
        CHECK_EQ(renderer.stats().rejected_commands, 0u);
        CHECK_EQ(sink.failure_count(), 0u);
        CHECK(renderer.endFrame(&error));

        CHECK(renderer.captureFrame(frame1, &error));
        CHECK_EQ(frame1.size(), static_cast<std::size_t>(360u * 100u * 4u));
        int lit = 0;
        for (std::size_t i = 0; i < frame1.size(); i += 4) {
            if (frame1[i] != 11 || frame1[i + 1] != 16 || frame1[i + 2] != 32) {
                ++lit;
            }
        }
        CHECK_GT(lit, 100);

        // release_textures destroys the d04 page texture through the sink.
        text.release_textures(sink);
        CHECK_EQ(renderer.stats().live_textures, 0u);
        CHECK_EQ(sink.live_texture_count(), static_cast<std::size_t>(0));

        // Re-rendering after release re-creates the texture and is pixel-identical.
        CHECK(renderer.beginFrame(dg::render::Color(11, 16, 32, 255), &error));
        const TextMetrics m2 = text.draw(sink, stack, sample, style, box);
        CHECK_GT(m2.texture_upload_count, 0u);
        CHECK_EQ(m2.quad_count, quad_count);
        CHECK_EQ(sink.failure_count(), 0u);
        CHECK(renderer.endFrame(&error));
        std::vector<uint8_t> frame2;
        CHECK(renderer.captureFrame(frame2, &error));
        CHECK(frame1 == frame2);
        CHECK_EQ(renderer.stats().rejected_commands, 0u);

        if (!testfw::out_dir().empty()) {
            const std::string ppm = testfw::out_dir() + "/d05_unit_d04.ppm";
            CHECK(renderer.saveScreenshot(ppm, dg::render::ImageFormat::Auto, &error));
            CHECK_EQ(file_size(ppm), static_cast<std::size_t>(360u * 100u * 3u + 15u));
        }

        text.release_textures(sink);
        CHECK_EQ(renderer.stats().live_textures, 0u);
    }

    CHECK_EQ(renderer.stats().live_pipelines, 0u);
    CHECK_GE(renderer.stats().texture_creates, 2u);
    CHECK_GE(renderer.stats().texture_destroys, 2u);
    renderer.shutdown();
}
