// Wave-5 real-asset UI screen renderer demo / evidence capture tool.
//
// Loads an extracted e06 widget layout through WidgetCatalog + ScreenRuntime,
// lays out text with the prebaked font atlas (FontAtlasRuntime), resolves every
// brush texture from the real converted dgpack bundle (DgTextureLibrary) and
// renders the real widget tree with RealScreenRenderer. Host runs draw into
// SoftwareQuadSink (BCn/BGRA8 textures decoded with the same bcdec decoders the
// GPU path samples natively); a PS4 build uses the same RealScreenRenderer +
// FontAtlasRuntime + DgTextureLibrary on D04RenderSink over GNM.
//
// Never falls back to placeholder blocks or the 5x7 bitmap font: unresolved
// resources are counted and reported explicitly.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "render/image_io.h"
#include "render/renderer.h"
#include "ui/d04_render_sink.h"
#include "ui/real/dg_texture_library.h"
#include "ui/real/font_atlas_runtime.h"
#include "ui/real/real_screen_renderer.h"
#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_screen_runtime.h"
#include "ui/software_quad_sink.h"

#ifndef DG_UI_REPO_ROOT
#define DG_UI_REPO_ROOT "."
#endif

namespace {

using namespace dg::ui;
using namespace dg::ui::real;

std::string join_path(const std::string& dir, const char* leaf)
{
    if (dir.empty()) {
        return leaf;
    }
    const char last = dir.back();
    if (last == '/' || last == '\\') {
        return dir + leaf;
    }
    return dir + "/" + leaf;
}

void print_usage()
{
    std::printf(
        "usage: dg_ui_real_demo [--screen <id|asset>] [--repo <dir>]\n"
        "                       [--pack-dir <dir>] [--pages-dir <dir>]\n"
        "                       [--atlas-manifest <json>] [--index <json>]\n"
        "                       [--font-manifest <json>] [--out <file.png|ppm>]\n"
        "                       [--width <px>] [--height <px>] [--lang <locale>]\n"
        "                       [--state name=true|false|number|string]\n"
        "                       [--clear <0xRRGGBBAA>] [--no-focus] [--json <file>]\n"
        "                       [--backend quad|d04]\n");
}

bool parse_rgba_hex(const char* text, uint32_t* out)
{
    if (text == nullptr || out == nullptr) {
        return false;
    }
    char* end = nullptr;
    const unsigned long value = std::strtoul(text, &end, 16);
    if (end == text || *end != '\0' || value > 0xFFFFFFFFul) {
        return false;
    }
    *out = static_cast<uint32_t>(value);
    return true;
}

}  // namespace

int main(int argc, char** argv)
{
    std::string screen = "title";
    std::string repo_root = DG_UI_REPO_ROOT;
    std::string pack_dir = "C:/dgps4-cache/bundle";
    std::string pages_dir = "C:/dgps4-cache/analysis/fonts/atlas";
    std::string atlas_manifest;
    std::string index_path;
    std::string font_manifest;
    std::string out_path;
    std::string json_path;
    std::string language = "en";
    int width = 1920;
    int height = 1080;
    uint32_t clear_rgba = 0x101018FFu;
    bool focus_first = true;
    std::string backend = "quad";
    std::vector<std::string> state_sets;

    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        const auto next = [&](const char* what) -> const char* {
            if (i + 1 >= argc) {
                std::fprintf(stderr, "missing value for %s\n", what);
                std::exit(2);
            }
            return argv[++i];
        };
        if (arg == "--screen") {
            screen = next("--screen");
        } else if (arg == "--repo") {
            repo_root = next("--repo");
        } else if (arg == "--pack-dir") {
            pack_dir = next("--pack-dir");
        } else if (arg == "--pages-dir") {
            pages_dir = next("--pages-dir");
        } else if (arg == "--atlas-manifest") {
            atlas_manifest = next("--atlas-manifest");
        } else if (arg == "--index") {
            index_path = next("--index");
        } else if (arg == "--font-manifest") {
            font_manifest = next("--font-manifest");
        } else if (arg == "--out") {
            out_path = next("--out");
        } else if (arg == "--json") {
            json_path = next("--json");
        } else if (arg == "--width") {
            width = std::atoi(next("--width"));
        } else if (arg == "--height") {
            height = std::atoi(next("--height"));
        } else if (arg == "--lang") {
            language = next("--lang");
        } else if (arg == "--clear") {
            if (!parse_rgba_hex(next("--clear"), &clear_rgba)) {
                std::fprintf(stderr, "invalid --clear value (expected 0xRRGGBBAA)\n");
                return 2;
            }
        } else if (arg == "--state") {
            state_sets.emplace_back(next("--state"));
        } else if (arg == "--backend" || arg == "--sink") {
            backend = next("--backend");
        } else if (arg == "--no-focus") {
            focus_first = false;
        } else if (arg == "--help" || arg == "-h") {
            print_usage();
            return 0;
        } else {
            std::fprintf(stderr, "unknown argument: %s\n", arg.c_str());
            print_usage();
            return 2;
        }
    }
    if (width <= 0 || height <= 0) {
        std::fprintf(stderr, "width/height must be positive\n");
        return 2;
    }
    if (atlas_manifest.empty()) {
        atlas_manifest = join_path(repo_root, "analysis/fonts/font_atlas_manifest.json");
    }
    if (font_manifest.empty()) {
        font_manifest = join_path(repo_root, "data/ui/font_manifest.json");
    }
    if (index_path.empty()) {
        index_path = join_path(repo_root, "analysis/ui/runtime/ui_texture_index.json");
    }

    WidgetCatalog catalog;
    std::string error;
    if (!catalog.load_repo(repo_root, &error)) {
        std::fprintf(stderr, "failed to load catalog from %s: %s\n", repo_root.c_str(),
                     error.c_str());
        return 1;
    }
    std::string asset = screen;
    if (catalog.find_screen(screen) != nullptr) {
        asset = catalog.entry_asset_for_screen(screen);
    }
    if (asset.empty()) {
        std::fprintf(stderr, "screen '%s' not found in catalog\n", screen.c_str());
        return 1;
    }

    FontAtlasRuntime fonts;
    if (!fonts.open(atlas_manifest, font_manifest, pages_dir, &error)) {
        std::fprintf(stderr, "font atlas open failed: %s\n", error.c_str());
        return 1;
    }
    DgTextureLibrary textures;
    if (!textures.open(pack_dir, index_path, &error)) {
        std::fprintf(stderr, "texture library open failed: %s\n", error.c_str());
        return 1;
    }

    ScreenRuntime runtime;
    runtime.set_text_measure(make_real_text_measure(fonts));
    InstantiateOptions options;
    options.language = language;
    if (!runtime.load_extracted(catalog, asset, options, &error)) {
        std::fprintf(stderr, "failed to instantiate %s: %s\n", asset.c_str(), error.c_str());
        return 1;
    }
    runtime.set_viewport(static_cast<float>(width), static_cast<float>(height));
    runtime.set_scale_mode(ScaleMode::Fit);
    for (const std::string& kv : state_sets) {
        const std::size_t eq = kv.find('=');
        if (eq == std::string::npos) {
            continue;
        }
        const std::string name = kv.substr(0, eq);
        const std::string val = kv.substr(eq + 1);
        if (val == "true") {
            runtime.set_state(name, StateValue::make_bool(true));
        } else if (val == "false") {
            runtime.set_state(name, StateValue::make_bool(false));
        } else if (val == "null") {
            runtime.set_state(name, StateValue::make_null());
        } else {
            char* end = nullptr;
            const double num = std::strtod(val.c_str(), &end);
            if (end != nullptr && *end == '\0' && end != val.c_str()) {
                runtime.set_state(name, StateValue::make_number(num));
            } else {
                runtime.set_state(name, StateValue::make_string(val));
            }
        }
    }
    if (focus_first) {
        runtime.focus_first();
    }

    RealRenderStats st{};
    TextureLibraryStats lib{};
    uint64_t hash = 0;
    uint64_t draw_calls = 0;
    uint32_t live_textures = 0;
    std::vector<uint8_t> frame_pixels;
    uint32_t drawn = static_cast<uint32_t>(runtime.paint_order().size());

    if (backend == "quad" || backend == "software-quad") {
        SoftwareQuadSink sink(static_cast<uint32_t>(width), static_cast<uint32_t>(height),
                              clear_rgba);
        RealScreenRenderer renderer(sink, textures, fonts);
        RealRenderOptions render_options;
        if (!renderer.render(runtime, render_options, &error)) {
            std::fprintf(stderr, "real render failed: %s\n", error.c_str());
            return 1;
        }
        st = renderer.stats();
        lib = textures.stats();
        hash = sink.fnv1a64();
        draw_calls = sink.draw_calls();
        live_textures = sink.live_textures();
        frame_pixels = sink.pixels();
        fonts.release_textures(sink);
    } else if (backend == "d04" || backend == "software") {
        dg::render::RendererConfig config;
        config.backend = dg::render::BackendKind::Software;
        config.width = static_cast<std::uint32_t>(width);
        config.height = static_cast<std::uint32_t>(height);
        config.msaa_samples = 1;
        config.title = "dg_ui_real_demo";
        dg::render::Renderer renderer;
        if (!renderer.initialize(config, &error)) {
            std::fprintf(stderr, "d04 renderer init failed: %s\n", error.c_str());
            return 1;
        }
        D04RenderSink sink(renderer);
        if (sink.failure_count() != 0) {
            std::fprintf(stderr, "d04 sink init failed: %s\n", sink.last_error().c_str());
            return 1;
        }
        RealScreenRenderer real_renderer(sink, textures, fonts);
        const dg::render::Color clear(static_cast<uint8_t>((clear_rgba >> 24) & 0xFF),
                                      static_cast<uint8_t>((clear_rgba >> 16) & 0xFF),
                                      static_cast<uint8_t>((clear_rgba >> 8) & 0xFF),
                                      static_cast<uint8_t>(clear_rgba & 0xFF));
        if (!renderer.beginFrame(clear, &error)) {
            std::fprintf(stderr, "d04 beginFrame failed: %s\n", error.c_str());
            return 1;
        }
        RealRenderOptions render_options;
        if (!real_renderer.render(runtime, render_options, &error)) {
            std::fprintf(stderr, "real render failed: %s\n", error.c_str());
            return 1;
        }
        if (!renderer.endFrame(&error)) {
            std::fprintf(stderr, "d04 endFrame failed: %s\n", error.c_str());
            return 1;
        }
        if (!renderer.captureFrame(frame_pixels, &error)) {
            std::fprintf(stderr, "d04 captureFrame failed: %s\n", error.c_str());
            return 1;
        }
        st = real_renderer.stats();
        lib = textures.stats();
        hash = SoftwareQuadSink::fnv1a64(frame_pixels.data(), frame_pixels.size());
        draw_calls = renderer.stats().draw_calls;
        live_textures = renderer.stats().live_textures;
        fonts.release_textures(sink);
        if (sink.failure_count() != 0) {
            std::fprintf(stderr, "d04 sink failed: %s\n", sink.last_error().c_str());
            return 1;
        }
    } else {
        std::fprintf(stderr, "unknown --backend '%s' (expected quad or d04)\n",
                     backend.c_str());
        return 2;
    }

    std::printf(
        "screen=%s asset=%s viewport=%dx%d nodes=%d drawn=%u focus=%d\n"
        "render visited=%u texture_quads=%u solid_quads=%u glyph_quads=%u "
        "shadow_glyph_quads=%u text_blocks=%u focus_outlines=%u text_quads=%u\n"
        "resources placeholders=%u unresolved=%u video_brushes=%u material_brushes=%u "
        "sprite_brushes=%u sprite_quads=%u unresolved_sprite_brushes=%u upload_failures=%u "
        "glyph_page_failures=%u glyph_quads_skipped=%u "
        "text_missing_glyphs=%u "
        "(replacement=%u missing_box=%u) texture_paths=%zu font_stacks=%zu\n"
        "transform nodes=%u quads=%u rotated=%u fit_text_shrinks=%u\n"
        "library index_entries=%u lookups=%u misses=%u uploads=%u uploaded_bytes=%llu "
        "read_failures=%u upload_failures=%u\n"
        "fonts pages_requested=%u pages_loaded=%u page_failures=%u page_bytes=%llu\n"
        "sink draw_calls=%llu live_textures=%u fnv1a64=0x%016llX backend=%s\n",
        screen.c_str(), asset.c_str(), width, height, runtime.node_count(), drawn,
        runtime.focused(), st.nodes_visited, st.texture_quads, st.solid_quads,
        st.glyph_quads, st.shadow_glyph_quads, st.text_blocks, st.focus_outlines,
        st.glyph_quads + st.shadow_glyph_quads, st.placeholder_quads, st.unresolved_brushes,
        st.video_brushes, st.material_brushes, st.sprite_brushes, st.sprite_quads,
        st.unresolved_sprite_brushes, st.texture_upload_failures,
        st.glyph_page_failures, st.glyph_quads_skipped,
        st.text_missing_glyphs, st.text_replacement_glyphs, st.text_missing_boxes,
        st.texture_paths_used.size(), st.font_stacks_used.size(), st.transformed_nodes,
        st.transformed_quads, st.rotated_quads, st.fit_text_shrinks, lib.index_entries,
        lib.lookups, lib.lookup_misses, lib.uploads,
        static_cast<unsigned long long>(lib.uploaded_bytes), lib.read_failures,
        lib.upload_failures, fonts.stats().pages_requested, fonts.stats().pages_loaded,
        fonts.stats().page_failures, static_cast<unsigned long long>(fonts.stats().page_bytes_loaded),
        static_cast<unsigned long long>(draw_calls), live_textures,
        static_cast<unsigned long long>(hash), backend.c_str());

    if (!out_path.empty()) {
        if (!dg::render::write_screenshot(out_path, frame_pixels.data(), frame_pixels.size(),
                                          static_cast<uint32_t>(width),
                                          static_cast<uint32_t>(height),
                                          dg::render::ImageFormat::Auto, &error)) {
            std::fprintf(stderr, "failed to write %s: %s\n", out_path.c_str(), error.c_str());
            return 1;
        }
        std::printf("wrote %s\n", out_path.c_str());
    }

    if (!json_path.empty()) {
        std::FILE* f = std::fopen(json_path.c_str(), "wb");
        if (f == nullptr) {
            std::fprintf(stderr, "cannot open %s for writing\n", json_path.c_str());
            return 1;
        }
        std::fprintf(f, "{\n");
        std::fprintf(f, "  \"schema\": \"dg.ui-real-render/1\",\n");
        std::fprintf(f, "  \"screen\": \"%s\",\n", screen.c_str());
        std::fprintf(f, "  \"asset\": \"%s\",\n", asset.c_str());
        std::fprintf(f, "  \"viewport\": [%d, %d],\n", width, height);
        const std::string focus_path =
            runtime.focused() >= 0
                ? runtime.model().nodes[static_cast<std::size_t>(runtime.focused())].path
                : std::string();
        std::fprintf(f, "  \"nodes\": %d, \"drawn\": %u, \"focus\": %d, \"focus_path\": \"%s\",\n",
                     runtime.node_count(), drawn, runtime.focused(), focus_path.c_str());
        std::fprintf(f, "  \"stats\": {\"visited\": %u, \"texture_quads\": %u, \"solid_quads\": %u, "
                        "\"glyph_quads\": %u, \"shadow_glyph_quads\": %u, \"text_blocks\": %u, "
                        "\"focus_outlines\": %u, \"placeholders\": %u, \"unresolved\": %u, "
                        "\"video_brushes\": %u, \"material_brushes\": %u, \"sprite_brushes\": %u, "
                        "\"sprite_quads\": %u, \"unresolved_sprite_brushes\": %u, "
                        "\"upload_failures\": %u, \"glyph_page_failures\": %u, "
                        "\"glyph_quads_skipped\": %u, \"text_missing_glyphs\": %u, "
                        "\"text_replacement_glyphs\": %u, \"text_missing_boxes\": %u, "
                        "\"transformed_nodes\": %u, \"transformed_quads\": %u, "
                        "\"rotated_quads\": %u, \"fit_text_shrinks\": %u, "
                        "\"default_texts_skipped\": %u, "
                        "\"texture_paths\": %zu, \"font_stacks\": %zu},\n",
                     st.nodes_visited, st.texture_quads, st.solid_quads, st.glyph_quads,
                     st.shadow_glyph_quads, st.text_blocks, st.focus_outlines,
                     st.placeholder_quads, st.unresolved_brushes, st.video_brushes,
                     st.material_brushes, st.sprite_brushes, st.sprite_quads,
                     st.unresolved_sprite_brushes, st.texture_upload_failures,
                     st.glyph_page_failures, st.glyph_quads_skipped, st.text_missing_glyphs,
                     st.text_replacement_glyphs, st.text_missing_boxes, st.transformed_nodes,
                     st.transformed_quads, st.rotated_quads, st.fit_text_shrinks,
                     st.default_texts_skipped, st.texture_paths_used.size(),
                     st.font_stacks_used.size());
        std::fprintf(f, "  \"texture_paths_used\": [");
        for (std::size_t i = 0; i < st.texture_paths_used.size(); ++i) {
            std::fprintf(f, "%s\"%s\"", i == 0 ? "" : ", ", st.texture_paths_used[i].c_str());
        }
        std::fprintf(f, "],\n  \"font_stacks_used\": [");
        for (std::size_t i = 0; i < st.font_stacks_used.size(); ++i) {
            std::fprintf(f, "%s\"%s\"", i == 0 ? "" : ", ", st.font_stacks_used[i].c_str());
        }
        std::fprintf(f, "],\n  \"unresolved_resources\": [");
        for (std::size_t i = 0; i < st.unresolved_resources.size(); ++i) {
            std::fprintf(f, "%s\"%s\"", i == 0 ? "" : ", ",
                         st.unresolved_resources[i].c_str());
        }
        std::fprintf(f, "],\n  \"video_brush_resources\": [");
        for (std::size_t i = 0; i < st.video_brush_resources.size(); ++i) {
            std::fprintf(f, "%s\"%s\"", i == 0 ? "" : ", ",
                         st.video_brush_resources[i].c_str());
        }
        std::fprintf(f, "],\n  \"material_brush_resources\": [");
        for (std::size_t i = 0; i < st.material_brush_resources.size(); ++i) {
            std::fprintf(f, "%s\"%s\"", i == 0 ? "" : ", ",
                         st.material_brush_resources[i].c_str());
        }
        std::fprintf(f, "],\n  \"sprite_brush_resources\": [");
        for (std::size_t i = 0; i < st.sprite_brush_resources.size(); ++i) {
            std::fprintf(f, "%s\"%s\"", i == 0 ? "" : ", ",
                         st.sprite_brush_resources[i].c_str());
        }
        std::fprintf(
            f,
            "],\n  \"backend\": \"%s\", \"draw_calls\": %llu, \"live_textures\": %u,\n"
            "  \"library\": {\"index_entries\": %u, \"lookups\": %u, \"lookup_misses\": %u, "
            "\"uploads\": %u, \"uploaded_bytes\": %llu, \"read_failures\": %u, "
            "\"decode_failures\": %u, \"upload_failures\": %u},\n"
            "  \"fonts\": {\"pages_requested\": %u, \"pages_loaded\": %u, "
            "\"page_failures\": %u, \"page_bytes\": %llu},\n"
            "  \"fnv1a64\": \"0x%016llX\"\n}\n",
            backend.c_str(), static_cast<unsigned long long>(draw_calls), live_textures,
            lib.index_entries, lib.lookups, lib.lookup_misses, lib.uploads,
            static_cast<unsigned long long>(lib.uploaded_bytes), lib.read_failures,
            lib.decode_failures, lib.upload_failures, fonts.stats().pages_requested,
            fonts.stats().pages_loaded, fonts.stats().page_failures,
            static_cast<unsigned long long>(fonts.stats().page_bytes_loaded),
            static_cast<unsigned long long>(hash));
        std::fclose(f);
    }

    return 0;
}
