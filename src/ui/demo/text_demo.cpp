// Host sample renderer for task d05: renders Unicode sample text with the
// TrueType glyph-atlas text renderer into a PPM/PNG image.
//
// Backends:
//   --backend software  reference SoftwareQuadSink (default; no dependencies)
//   --backend d04       d04 renderer (dg::render::Renderer software backend)
//                       via D04RenderSink; requires DG_UI_HAVE_D04_RENDERER
//   --backend auto      d04 when compiled in, otherwise software
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "ui/font_face.h"
#include "ui/font_stack.h"
#include "ui/glyph_atlas.h"
#include "ui/render_sink.h"
#include "ui/software_quad_sink.h"
#include "ui/system_fonts.h"
#include "ui/text_renderer.h"
#include "ui/utf8.h"

#ifndef DG_UI_FIXTURE_FONT_DIR
#define DG_UI_FIXTURE_FONT_DIR "tests/fixtures/fonts"
#endif
#ifdef DG_UI_HAVE_D04_RENDERER
#include "render/renderer.h"
#include "ui/d04_render_sink.h"
#endif

namespace {

using namespace dg::ui;

void add_candidates(FontStack& stack, const std::vector<FontCandidate>& candidates,
                    std::size_t limit, std::vector<std::string>* loaded)
{
    std::size_t count = 0;
    for (const FontCandidate& c : candidates) {
        if (count >= limit) {
            break;
        }
        std::string error;
        if (stack.add_file(c.path, c.face_index, &error)) {
            ++count;
            if (loaded) {
                loaded->push_back(c.path);
            }
        } else {
            std::fprintf(stderr, "warning: failed to load font %s: %s\n", c.path.c_str(),
                         error.c_str());
        }
    }
}

struct RenderSummary {
    uint32_t lines = 0;
    uint32_t glyphs = 0;
    uint32_t quads = 0;
    uint32_t missing = 0;
    uint32_t replacement = 0;
    uint32_t notdef = 0;
    uint32_t overflow = 0;
    uint32_t uploads = 0;
    std::size_t atlas_pages = 0;
    std::size_t atlas_bytes = 0;
};

template <typename FillRect>
RenderSummary render_scene(RenderSink& sink, FillRect&& fill_rect, int width, int height,
                           TextRenderer& renderer, const FontStack& body_stack,
                           const FontStack& heading_stack,
                           std::size_t font_count, const char* backend_label)
{
    const float sx = static_cast<float>(width) / 960.0f;
    const float sy = static_cast<float>(height) / 540.0f;
    const auto X = [sx](float v) { return v * sx; };
    const auto Y = [sy](float v) { return v * sy; };

    // Panel + accent bar.
    fill_rect(X(24), Y(24), X(912), Y(492), 0x141B2EFFu);
    fill_rect(X(24), Y(24), X(912), Y(5), 0xF2B84BFFu);
    fill_rect(X(48), Y(146), X(864), 2, 0x2E3A5CFFu);

    RenderSummary sum;
    const auto accumulate = [&sum](const TextMetrics& m) {
        sum.lines += m.line_count;
        sum.glyphs += m.glyph_count;
        sum.quads += m.quad_count;
        sum.missing += m.missing_glyph_count;
        sum.replacement += m.replacement_glyph_count;
        sum.notdef += m.notdef_glyph_count;
        sum.overflow += m.overflow_count;
        sum.uploads += m.texture_upload_count;
    };

    TextStyle title_style;
    title_style.pixel_size = 44.0f;
    title_style.rgba = 0xFFD98AFFu;
    accumulate(renderer.draw(sink, heading_stack, "Drunken Goddess Reflux", title_style,
                             RectF{X(48), Y(46), 0, 0}));

    TextStyle subtitle_style;
    subtitle_style.pixel_size = 20.0f;
    subtitle_style.rgba = 0x9CC2FFFFu;
    accumulate(renderer.draw(
        sink, body_stack,
        "2D UI text renderer \xE2\x80\x94 TrueType glyph atlas + Unicode layout (task d05)",
        subtitle_style, RectF{X(48), Y(108), 0, 0}));

    TextStyle body_style;
    body_style.pixel_size = 23.0f;
    body_style.rgba = 0xEEF2FAFFu;
    const char* body_lines[] = {
        "Latin: The quick brown fox jumps over the lazy dog. 0123456789",
        "Greek / Cyrillic: \xCE\x95\xCE\xBB\xCE\xBB\xCE\xB7\xCE\xBD\xCE\xB9\xCE\xBA\xCE\xAC \xE2\x80\x94 \xD0\xA0\xD1\x83\xD1\x81\xD1\x81\xD0\xBA\xD0\xB8\xD0\xB9",
        "Japanese: \xE3\x83\x89\xE3\x83\xA9\xE3\x83\xB3\xE3\x82\xB1\xE3\x83\xB3\xE3\x83\xBB\xE3\x82\xB4\xE3\x83\x83\xE3\x83\x87\xE3\x82\xB9 \xE6\x97\xA5\xE6\x9C\xAC\xE8\xAA\x9E\xE8\xA1\xA8\xE7\xA4\xBA",
        "Chinese: \xE9\x86\x89\xE5\xA5\xB3\xE7\xA5\x9E\xE5\x8F\x8D\xE8\xBD\xAC \xE9\x85\x92\xE7\xA5\x9E\xE9\xA2\x82 \xE4\xB8\xAD\xE6\x96\x87\xE5\xAD\x97\xE7\xAC\xA6\xE6\xB5\x8B\xE8\xAF\x95",
        "Korean: \xEC\xB7\xA8\xED\x95\x9C \xEC\x97\xAC\xEC\x8B\xA0 \xEB\xA6\xAC\xED\x94\x8C\xEB\x9F\xAD\xEC\x8A\xA4 \xED\x95\x9C\xEA\xB8\x80 \xED\x91\x9C\xEC\x8B\x9C",
        "Symbols: \xE2\x86\x90 \xE2\x86\x91 \xE2\x86\x92 \xE2\x86\x93 \xE2\x98\x85 \xE2\x99\xAA \xC2\xA9 \xC2\xAE \xE2\x84\xA2 \xC2\xB1 \xC3\x97 \xC3\xB7 \xE2\x89\xA0 \xE2\x89\xA4 \xE2\x89\xA5 \xE2\x88\x91 \xE2\x88\x9A \xE2\x88\x9E",
    };
    float body_y = 168.0f;
    for (const char* line : body_lines) {
        accumulate(renderer.draw(sink, body_stack, line, body_style,
                                 RectF{X(48), Y(body_y), 0, 0}));
        body_y += 31.0f;
    }

    TextStyle align_style;
    align_style.pixel_size = 20.0f;
    align_style.rgba = 0xF2B84BFFu;
    align_style.h_align = TextStyle::HAlign::Left;
    accumulate(renderer.draw(sink, body_stack, "Left aligned", align_style,
                             RectF{X(48), Y(384), X(270), Y(30)}));
    align_style.h_align = TextStyle::HAlign::Center;
    accumulate(renderer.draw(sink, body_stack, "Centered", align_style,
                             RectF{X(48 + 288), Y(384), X(280), Y(30)}));
    align_style.h_align = TextStyle::HAlign::Right;
    accumulate(renderer.draw(sink, body_stack, "Right aligned", align_style,
                             RectF{X(48 + 584), Y(384), X(280), Y(30)}));

    TextStyle wrap_style;
    wrap_style.pixel_size = 18.0f;
    wrap_style.rgba = 0xCDD6EAFFu;
    TextLayoutOptions wrap_options;
    wrap_options.max_width = X(470);
    accumulate(renderer.draw(
        sink, body_stack,
        "Wrapped text: the glyph atlas packs coverage bitmaps into shelf rows and emits one "
        "tinted quad per glyph through the d04 renderer sink.",
        wrap_style, RectF{X(48), Y(424), X(470), Y(72)}, wrap_options));

    TextStyle note_style;
    note_style.pixel_size = 16.0f;
    note_style.rgba = 0x8FE3B0FFu;
    accumulate(renderer.draw(sink, body_stack, "Real sfnt atlas: 0123456789",
                             note_style, RectF{X(548), Y(430), 0, 0}));

    TextStyle footer_style;
    footer_style.pixel_size = 13.0f;
    footer_style.rgba = 0x7F8BA8FFu;
    const std::string footer =
        "fonts=" + std::to_string(font_count) +
        " atlas_pages=" + std::to_string(renderer.atlas().pages().size()) +
        " quads=" + std::to_string(sum.quads) + " missing=" + std::to_string(sum.missing) +
        " replacement=" + std::to_string(sum.replacement) +
        " notdef=" + std::to_string(sum.notdef) + " host_sink=" + backend_label;
    accumulate(renderer.draw(sink, body_stack, footer, footer_style,
                             RectF{X(48), Y(504), 0, 0}));

    sum.atlas_pages = renderer.atlas().pages().size();
    sum.atlas_bytes = renderer.atlas().bytes_allocated();
    return sum;
}

void print_fonts_and_stats(const std::string& out_path, int width, int height,
                           const RenderSummary& sum, const std::vector<std::string>& body_fonts,
                           const std::vector<std::string>& heading_fonts, const char* backend_name,
                           uint64_t draw_calls, uint64_t hash, const std::string& extra)
{
    std::printf("d05 sample rendered: %s (%dx%d) backend=%s\n", out_path.c_str(), width, height,
                backend_name);
    std::printf("  body fonts:");
    for (const std::string& f : body_fonts) {
        std::printf(" %s", f.c_str());
    }
    std::printf("\n  heading fonts:");
    for (const std::string& f : heading_fonts) {
        std::printf(" %s", f.c_str());
    }
    std::printf("\n");
    std::printf(
        "  lines=%u glyphs=%u quads=%u missing=%u replacement=%u notdef=%u overflow=%u "
        "texture_uploads=%u atlas_pages=%zu atlas_bytes=%zu draw_calls=%llu%s\n",
        sum.lines, sum.glyphs, sum.quads, sum.missing, sum.replacement, sum.notdef,
        sum.overflow, sum.uploads,
        sum.atlas_pages, sum.atlas_bytes, static_cast<unsigned long long>(draw_calls),
        extra.c_str());
    std::printf("  framebuffer_fnv1a64=%016llx\n", static_cast<unsigned long long>(hash));
}

int usage()
{
    std::printf(
        "usage: dg_ui_text_demo [--out <file.ppm|file.png>] [--width W] [--height H]\n"
        "                       [--backend software|d04|auto] [--font-system]\n"
        "                       [--list-fonts]\n"
        "By default the synthetic test fixture faces in tests/fixtures/fonts are\n"
        "used (deterministic across machines, real TrueType outlines, no 5x7\n"
        "fallback). --font-system selects host-installed system fonts instead.\n");
    return 0;
}

}  // namespace

int main(int argc, char** argv)
{
    std::string out_path = "d05_sample_text.ppm";
    int width = 960;
    int height = 540;
    std::string backend = "software";
    bool list_fonts = false;
    bool use_system_fonts = false;
    for (int i = 1; i < argc; ++i) {
        if (std::strcmp(argv[i], "--out") == 0 && i + 1 < argc) {
            out_path = argv[++i];
        } else if (std::strcmp(argv[i], "--width") == 0 && i + 1 < argc) {
            width = std::atoi(argv[++i]);
        } else if (std::strcmp(argv[i], "--height") == 0 && i + 1 < argc) {
            height = std::atoi(argv[++i]);
        } else if (std::strcmp(argv[i], "--backend") == 0 && i + 1 < argc) {
            backend = argv[++i];
        } else if (std::strcmp(argv[i], "--list-fonts") == 0) {
            list_fonts = true;
        } else if (std::strcmp(argv[i], "--font-system") == 0) {
            use_system_fonts = true;
        } else if (std::strcmp(argv[i], "--help") == 0 || std::strcmp(argv[i], "-h") == 0) {
            return usage();
        } else {
            std::fprintf(stderr, "unknown argument: %s\n", argv[i]);
            return 2;
        }
    }
    if (width < 320 || height < 200) {
        std::fprintf(stderr, "width/height too small\n");
        return 2;
    }
    if (backend != "software" && backend != "d04" && backend != "auto") {
        std::fprintf(stderr, "unknown backend: %s\n", backend.c_str());
        return 2;
    }

    const SystemFontSet fonts = discover_system_fonts();
    if (list_fonts) {
        const auto dump = [](const char* role, const std::vector<FontCandidate>& v) {
            std::printf("%s (%zu):\n", role, v.size());
            for (const FontCandidate& c : v) {
                std::printf("  [%d] %s (%s)\n", c.face_index, c.path.c_str(), c.label.c_str());
            }
        };
        dump("latin", fonts.latin);
        dump("bold", fonts.bold);
        dump("cjk", fonts.cjk);
        dump("symbols", fonts.symbols);
        return 0;
    }

    FontStack body_stack;
    std::vector<std::string> body_fonts;
    FontStack heading_stack;
    std::vector<std::string> heading_fonts;
    if (use_system_fonts) {
        add_candidates(body_stack, fonts.latin, 1, &body_fonts);
        add_candidates(body_stack, fonts.cjk, 6, &body_fonts);
        add_candidates(body_stack, fonts.symbols, 1, &body_fonts);
        add_candidates(heading_stack, fonts.bold, 1, &heading_fonts);
        if (heading_fonts.empty()) {
            add_candidates(heading_stack, fonts.latin, 1, &heading_fonts);
        }
        add_candidates(heading_stack, fonts.cjk, 2, &heading_fonts);
    }
    // Deterministic default: synthetic test fixture faces (real sfnt outlines,
    // generated by tools/text/gen_test_fixture_font.py). No 5x7 fallback
    // exists, so when system fonts are unavailable and the fixture tree is
    // missing the stack stays empty and nothing is drawn.
    if (body_stack.empty()) {
        const std::string fixture =
            std::string(DG_UI_FIXTURE_FONT_DIR) + "/dg_fixture_primary.ttf";
        if (body_stack.add_file(fixture, 0)) {
            body_fonts.push_back(fixture);
        }
    }
    if (heading_stack.empty()) {
        const std::string fixture =
            std::string(DG_UI_FIXTURE_FONT_DIR) + "/dg_fixture_primary.ttf";
        if (heading_stack.add_file(fixture, 0)) {
            heading_fonts.push_back(fixture);
        }
    }
    if (body_stack.empty()) {
        std::fprintf(stderr, "no usable fonts found (system fonts or test fixtures)\n");
        return 1;
    }
    const std::size_t font_count = body_fonts.size() + heading_fonts.size();

    if (backend == "software") {
        SoftwareQuadSink sink(static_cast<uint32_t>(width), static_cast<uint32_t>(height),
                              0x0B1020FFu);
        TextRenderer renderer;
        const auto fill = [&sink](float x, float y, float w, float h, uint32_t rgba) {
            sink.fill_rect(x, y, w, h, rgba);
        };
        const RenderSummary sum =
            render_scene(sink, fill, width, height, renderer, body_stack, heading_stack,
                         font_count, "SoftwareQuadSink");
        if (!sink.write_ppm(out_path)) {
            std::fprintf(stderr, "failed to write %s\n", out_path.c_str());
            return 1;
        }
        renderer.release_textures(sink);
        print_fonts_and_stats(out_path, width, height, sum, body_fonts, heading_fonts,
                              "SoftwareQuadSink", sink.draw_calls(), sink.fnv1a64(), "");
        return 0;
    }

#ifdef DG_UI_HAVE_D04_RENDERER
    if (backend == "d04" || backend == "auto") {
        dg::render::RendererConfig config;
        config.backend = dg::render::BackendKind::Software;
        config.width = static_cast<uint32_t>(width);
        config.height = static_cast<uint32_t>(height);
        dg::render::Renderer d04;
        std::string error;
        if (!d04.initialize(config, &error)) {
            std::fprintf(stderr, "d04 initialize failed: %s\n", error.c_str());
            return 1;
        }
        dg::render::PipelineDesc fill_desc;
        fill_desc.topology = dg::render::PrimitiveTopology::TriangleList;
        fill_desc.blend = dg::render::BlendMode::Alpha;
        fill_desc.filter = dg::render::FilterMode::Nearest;
        fill_desc.wrap = dg::render::WrapMode::Clamp;
        const dg::render::PipelineId fill_pipeline = d04.createPipeline(fill_desc, &error);
        if (fill_pipeline == dg::render::kInvalidPipeline) {
            std::fprintf(stderr, "d04 createPipeline failed: %s\n", error.c_str());
            d04.shutdown();
            return 1;
        }

        RenderSummary sum;
        uint64_t draw_calls = 0;
        uint64_t hash = 0;
        {
            D04RenderSink sink(d04);
            if (!sink.ready()) {
                std::fprintf(stderr, "d04 adapter init failed: %s\n", sink.last_error().c_str());
                d04.destroyPipeline(fill_pipeline, &error);
                d04.shutdown();
                return 1;
            }
            if (!d04.beginFrame(dg::render::Color(0x0B, 0x10, 0x20, 0xFF), &error)) {
                std::fprintf(stderr, "d04 beginFrame failed: %s\n", error.c_str());
                return 1;
            }
            const auto fill = [&d04, fill_pipeline](float x, float y, float w, float h,
                                                    uint32_t rgba) {
                if (!(w > 0.0f) || !(h > 0.0f)) {
                    return;
                }
                const dg::render::Color tint(
                    static_cast<uint8_t>((rgba >> 24) & 0xFFu),
                    static_cast<uint8_t>((rgba >> 16) & 0xFFu),
                    static_cast<uint8_t>((rgba >> 8) & 0xFFu),
                    static_cast<uint8_t>(rgba & 0xFFu));
                std::string fill_error;
                d04.drawRect(fill_pipeline, dg::render::kInvalidTexture,
                             dg::render::Rect{x, y, w, h}, tint, dg::render::UvRect::full(),
                             &fill_error);
            };
            TextRenderer renderer;
            sum = render_scene(sink, fill, width, height, renderer, body_stack, heading_stack,
                               font_count, "D04RenderSink+d04-SoftwareBackend");
            renderer.release_textures(sink);
            if (!d04.endFrame(&error)) {
                std::fprintf(stderr, "d04 endFrame failed: %s\n", error.c_str());
                return 1;
            }
            if (!d04.saveScreenshot(out_path, dg::render::ImageFormat::Auto, &error)) {
                std::fprintf(stderr, "d04 saveScreenshot failed: %s\n", error.c_str());
                return 1;
            }
            std::vector<uint8_t> rgba;
            if (!d04.captureFrame(rgba, &error)) {
                std::fprintf(stderr, "d04 captureFrame failed: %s\n", error.c_str());
                return 1;
            }
            hash = SoftwareQuadSink::fnv1a64(rgba.data(), rgba.size());
            const auto stats = d04.stats();
            draw_calls = stats.draw_calls;
            const std::string extra =
                " d04_draw_calls=" + std::to_string(stats.draw_calls) +
                " d04_texture_creates=" + std::to_string(stats.texture_creates) +
                " d04_texture_destroys=" + std::to_string(stats.texture_destroys) +
                " d04_live_textures=" + std::to_string(stats.live_textures) +
                " d04_rejected_commands=" + std::to_string(stats.rejected_commands);
            print_fonts_and_stats(out_path, width, height, sum, body_fonts, heading_fonts,
                                  "D04RenderSink+d04-SoftwareBackend", draw_calls, hash, extra);
        }
        d04.destroyPipeline(fill_pipeline, &error);
        d04.shutdown();
        return 0;
    }
#else
    std::fprintf(stderr,
                 "backend '%s' is not available in this build (d04 renderer not found; "
                 "rebuild with DG_UI_WITH_D04_RENDERER)\n",
                 backend.c_str());
    return 2;
#endif
    return 0;
}
