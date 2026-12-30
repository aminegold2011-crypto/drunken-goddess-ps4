// Wave-5 real UI flow demo / evidence capture tool (task p18).
//
// Drives the recovered screen/widget flow (UiFlowRuntime) over the committed
// flow bindings (analysis/ui/runtime/p18_flow_bindings.json), mounts real
// ScreenRuntime layers from the extracted e06 widget layouts, applies a named
// capture scenario (scenario ops: state, localized text, visibility, switcher
// page, dynamic template children, focus, animation sampling) and renders the
// whole stack in order with RealScreenRenderer over the real converted dgpack
// textures + prebaked font atlas. Optional `--events` replays flow events
// (e.g. `title.setting@0.0,settings.back@0.5`) before rendering.
//
// Never falls back to placeholder blocks or the 5x7 bitmap font: unresolved
// resources are counted and reported explicitly.
#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <utility>
#include <vector>

#include "render/image_io.h"
#include "render/renderer.h"
#include "ui/d04_render_sink.h"
#include "ui/flow/ui_flow_runtime.h"
#include "ui/real/dg_texture_library.h"
#include "ui/real/font_atlas_runtime.h"
#include "ui/real/real_screen_renderer.h"
#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_json.h"
#include "ui/software_quad_sink.h"

#ifndef DG_UI_REPO_ROOT
#define DG_UI_REPO_ROOT "."
#endif

namespace {

using namespace dg::ui;
using namespace dg::ui::flow;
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
        "usage: dg_ui_real_flow_demo [--scenario <id>] [--preset <id>]\n"
        "                            [--bindings <json>] [--repo <dir>]\n"
        "                            [--pack-dir <dir>] [--pages-dir <dir>]\n"
        "                            [--atlas-manifest <json>] [--index <json>]\n"
        "                            [--font-manifest <json>] [--out <file.png|ppm>]\n"
        "                            [--height <px>] [--width <px>] [--lang <locale>]\n"
        "                            [--events <ev[@dt],...>] [--clear <0xRRGGBBAA>]\n"
        "                            [--backend quad|d04] [--json <file>]\n"
        "                            [--list-scenarios]\n");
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

std::string json_escape(const std::string& in)
{
    std::string out;
    out.reserve(in.size() + 8);
    for (std::size_t i = 0; i < in.size(); ++i) {
        const unsigned char c = static_cast<unsigned char>(in[i]);
        switch (c) {
        case '"': out += "\\\""; break;
        case '\\': out += "\\\\"; break;
        case '\b': out += "\\b"; break;
        case '\f': out += "\\f"; break;
        case '\n': out += "\\n"; break;
        case '\r': out += "\\r"; break;
        case '\t': out += "\\t"; break;
        default:
            if (c < 0x20) {
                char buf[8];
                std::snprintf(buf, sizeof(buf), "\\u%04X", static_cast<unsigned int>(c));
                out += buf;
            } else {
                out.push_back(static_cast<char>(c));
            }
            break;
        }
    }
    return out;
}

std::string state_to_json(const StateValue& v)
{
    switch (v.type) {
    case StateValue::Type::Bool:
        return v.bool_value ? "true" : "false";
    case StateValue::Type::Number: {
        char buf[64];
        if (v.number_value == static_cast<double>(static_cast<long long>(v.number_value))) {
            std::snprintf(buf, sizeof(buf), "%lld",
                          static_cast<long long>(v.number_value));
        } else {
            std::snprintf(buf, sizeof(buf), "%.9g", v.number_value);
        }
        return buf;
    }
    case StateValue::Type::String:
        return "\"" + json_escape(v.string_value) + "\"";
    case StateValue::Type::Null:
    default:
        return "null";
    }
}

void append_unique(std::vector<std::string>* dst, const std::vector<std::string>& src)
{
    for (const std::string& s : src) {
        bool found = false;
        for (const std::string& existing : *dst) {
            if (existing == s) {
                found = true;
                break;
            }
        }
        if (!found) {
            dst->push_back(s);
        }
    }
}

void add_stats(RealRenderStats* total, const RealRenderStats& s)
{
    total->nodes_visited += s.nodes_visited;
    total->solid_quads += s.solid_quads;
    total->texture_quads += s.texture_quads;
    total->glyph_quads += s.glyph_quads;
    total->shadow_glyph_quads += s.shadow_glyph_quads;
    total->text_blocks += s.text_blocks;
    total->default_texts_skipped += s.default_texts_skipped;
    total->focus_outlines += s.focus_outlines;
    total->placeholder_quads += s.placeholder_quads;
    total->unresolved_brushes += s.unresolved_brushes;
    total->video_brushes += s.video_brushes;
    total->material_brushes += s.material_brushes;
    total->sprite_brushes += s.sprite_brushes;
    total->sprite_quads += s.sprite_quads;
    total->unresolved_sprite_brushes += s.unresolved_sprite_brushes;
    total->texture_upload_failures += s.texture_upload_failures;
    total->texture_lookups += s.texture_lookups;
    total->glyph_page_failures += s.glyph_page_failures;
    total->glyph_quads_skipped += s.glyph_quads_skipped;
    total->text_missing_glyphs += s.text_missing_glyphs;
    total->text_replacement_glyphs += s.text_replacement_glyphs;
    total->text_missing_boxes += s.text_missing_boxes;
    total->transformed_nodes += s.transformed_nodes;
    total->transformed_quads += s.transformed_quads;
    total->rotated_quads += s.rotated_quads;
    total->fit_text_shrinks += s.fit_text_shrinks;
    append_unique(&total->unresolved_resources, s.unresolved_resources);
    append_unique(&total->video_brush_resources, s.video_brush_resources);
    append_unique(&total->material_brush_resources, s.material_brush_resources);
    append_unique(&total->sprite_brush_resources, s.sprite_brush_resources);
    append_unique(&total->texture_paths_used, s.texture_paths_used);
    append_unique(&total->font_stacks_used, s.font_stacks_used);
}

void print_stats_fields(std::FILE* f, const RealRenderStats& st)
{
    std::fprintf(f,
                 "{\"visited\": %u, \"texture_quads\": %u, \"solid_quads\": %u, "
                 "\"glyph_quads\": %u, \"shadow_glyph_quads\": %u, \"text_blocks\": %u, "
                 "\"default_texts_skipped\": %u, \"focus_outlines\": %u, "
                 "\"placeholders\": %u, \"unresolved\": %u, \"video_brushes\": %u, "
                 "\"material_brushes\": %u, \"sprite_brushes\": %u, "
                 "\"sprite_quads\": %u, \"unresolved_sprite_brushes\": %u, "
                 "\"upload_failures\": %u, \"texture_lookups\": %u, "
                 "\"glyph_page_failures\": %u, \"glyph_quads_skipped\": %u, "
                 "\"text_missing_glyphs\": %u, \"text_replacement_glyphs\": %u, "
                 "\"text_missing_boxes\": %u, \"transformed_nodes\": %u, "
                 "\"transformed_quads\": %u, \"rotated_quads\": %u, "
                 "\"fit_text_shrinks\": %u, \"texture_paths\": %zu, \"font_stacks\": %zu}",
                 st.nodes_visited, st.texture_quads, st.solid_quads, st.glyph_quads,
                 st.shadow_glyph_quads, st.text_blocks, st.default_texts_skipped,
                 st.focus_outlines, st.placeholder_quads, st.unresolved_brushes,
                 st.video_brushes, st.material_brushes, st.sprite_brushes,
                 st.sprite_quads, st.unresolved_sprite_brushes,
                 st.texture_upload_failures, st.texture_lookups, st.glyph_page_failures,
                 st.glyph_quads_skipped, st.text_missing_glyphs, st.text_replacement_glyphs,
                 st.text_missing_boxes, st.transformed_nodes, st.transformed_quads,
                 st.rotated_quads, st.fit_text_shrinks, st.texture_paths_used.size(),
                 st.font_stacks_used.size());
}

void print_string_array(std::FILE* f, const std::vector<std::string>& items)
{
    std::fprintf(f, "[");
    for (std::size_t i = 0; i < items.size(); ++i) {
        std::fprintf(f, "%s\"%s\"", i == 0 ? "" : ", ", json_escape(items[i]).c_str());
    }
    std::fprintf(f, "]");
}

std::vector<std::string> split_char(const std::string& text, char sep)
{
    std::vector<std::string> out;
    std::size_t start = 0;
    while (start <= text.size()) {
        const std::size_t pos = text.find(sep, start);
        if (pos == std::string::npos) {
            if (start < text.size()) {
                out.push_back(text.substr(start));
            }
            break;
        }
        if (pos > start) {
            out.push_back(text.substr(start, pos - start));
        }
        start = pos + 1;
    }
    return out;
}

}  // namespace

int main(int argc, char** argv)
{
    std::string scenario = "title_default";
    std::string repo_root = DG_UI_REPO_ROOT;
    std::string bindings_path;
    std::string pack_dir = "C:/dgps4-cache/bundle";
    std::string pages_dir = "C:/dgps4-cache/analysis/fonts/atlas";
    std::string atlas_manifest;
    std::string index_path;
    std::string font_manifest;
    std::string out_path;
    std::string json_path;
    std::string language = "en";
    std::string events_arg;
    int width = 1920;
    int height = 1080;
    uint32_t clear_rgba = 0x101018FFu;
    std::string backend = "quad";
    bool list_scenarios = false;

    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        const auto next = [&](const char* what) -> const char* {
            if (i + 1 >= argc) {
                std::fprintf(stderr, "missing value for %s\n", what);
                std::exit(2);
            }
            return argv[++i];
        };
        if (arg == "--scenario" || arg == "--preset") {
            scenario = next(arg.c_str());
        } else if (arg == "--bindings") {
            bindings_path = next("--bindings");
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
        } else if (arg == "--events") {
            events_arg = next("--events");
        } else if (arg == "--clear") {
            if (!parse_rgba_hex(next("--clear"), &clear_rgba)) {
                std::fprintf(stderr, "invalid --clear value (expected 0xRRGGBBAA)\n");
                return 2;
            }
        } else if (arg == "--backend" || arg == "--sink") {
            backend = next("--backend");
        } else if (arg == "--list-scenarios") {
            list_scenarios = true;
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
    if (bindings_path.empty()) {
        bindings_path = join_path(repo_root, "analysis/ui/runtime/p18_flow_bindings.json");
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

    UiFlowRuntime flow;
    if (!flow.load_bindings_file(bindings_path, &error)) {
        std::fprintf(stderr, "failed to load flow bindings %s: %s\n", bindings_path.c_str(),
                     error.c_str());
        return 1;
    }
    flow.set_catalog(&catalog);
    flow.set_language(language);
    flow.set_viewport(static_cast<float>(width), static_cast<float>(height));
    flow.set_scale_mode(ScaleMode::Fit);

    if (list_scenarios) {
        const JsonValue* scenarios = flow.bindings().find("scenarios");
        if (scenarios != nullptr && scenarios->is_array()) {
            for (const JsonValue& s : scenarios->array_items) {
                std::printf("%s\t%s\n", s.get_string("id", "").c_str(),
                            s.get_string("description", "").c_str());
            }
        }
        return 0;
    }

    FontAtlasRuntime fonts;
    if (!fonts.open(atlas_manifest, font_manifest, pages_dir, &error)) {
        std::fprintf(stderr, "font atlas open failed: %s\n", error.c_str());
        return 1;
    }
    flow.set_text_measure(make_real_text_measure(fonts));

    DgTextureLibrary textures;
    if (!textures.open(pack_dir, index_path, &error)) {
        std::fprintf(stderr, "texture library open failed: %s\n", error.c_str());
        return 1;
    }

    if (!flow.apply_scenario(scenario, &error)) {
        std::fprintf(stderr, "failed to apply scenario '%s': %s\n", scenario.c_str(),
                     error.c_str());
        return 1;
    }

    struct EventRecord {
        std::string event;
        double dt = 0.0;
        FlowDispatchResult result;
        std::string error;
    };
    std::vector<EventRecord> event_records;
    if (!events_arg.empty()) {
        for (const std::string& token : split_char(events_arg, ',')) {
            std::string ev = token;
            double dt = 0.0;
            const std::size_t at = token.rfind('@');
            if (at != std::string::npos) {
                ev = token.substr(0, at);
                dt = std::atof(token.substr(at + 1).c_str());
                if (dt < 0.0) {
                    dt = 0.0;
                }
            }
            if (dt > 0.0) {
                flow.advance_animations(dt);
                flow.advance_timers(dt);
            }
            EventRecord rec;
            rec.event = ev;
            rec.dt = dt;
            rec.result = flow.dispatch(ev);
            if (!rec.result.accepted) {
                rec.error = rec.result.reason;
            }
            event_records.push_back(std::move(rec));
        }
    }
    if (flow.stack_size() == 0) {
        std::fprintf(stderr, "scenario '%s' left an empty layer stack\n", scenario.c_str());
        return 1;
    }

    RealRenderStats total{};
    TextureLibraryStats lib{};
    uint64_t hash = 0;
    uint64_t draw_calls = 0;
    uint32_t live_textures = 0;
    std::vector<uint8_t> frame_pixels;
    std::vector<RealRenderStats> layer_stats;

    const auto render_layers = [&](RealScreenRenderer& renderer) -> bool {
        for (int i = 0; i < flow.stack_size(); ++i) {
            ScreenRuntime* rt = flow.layer(i);
            if (rt == nullptr) {
                std::fprintf(stderr, "missing layer %d\n", i);
                return false;
            }
            RealRenderOptions options;
            if (!renderer.render(*rt, options, &error)) {
                std::fprintf(stderr, "real render failed on layer %d: %s\n", i,
                             error.c_str());
                return false;
            }
            const RealRenderStats st = renderer.stats();
            layer_stats.push_back(st);
            add_stats(&total, st);
        }
        return true;
    };

    if (backend == "quad" || backend == "software-quad") {
        SoftwareQuadSink sink(static_cast<uint32_t>(width), static_cast<uint32_t>(height),
                              clear_rgba);
        RealScreenRenderer renderer(sink, textures, fonts);
        if (!render_layers(renderer)) {
            return 1;
        }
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
        config.title = "dg_ui_real_flow_demo";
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
        if (!render_layers(real_renderer)) {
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
        "scenario=%s layers=%d stack=%zu viewport=%dx%d\n"
        "render visited=%u texture_quads=%u solid_quads=%u glyph_quads=%u "
        "shadow_glyph_quads=%u text_blocks=%u focus_outlines=%u\n"
        "resources placeholders=%u unresolved=%u video_brushes=%u material_brushes=%u "
        "sprite_brushes=%u upload_failures=%u glyph_page_failures=%u "
        "glyph_quads_skipped=%u text_missing_glyphs=%u\n"
        "sink draw_calls=%llu live_textures=%u fnv1a64=0x%016llX backend=%s\n",
        scenario.c_str(), flow.stack_size(), flow.stack_screens().size(), width, height,
        total.nodes_visited, total.texture_quads, total.solid_quads, total.glyph_quads,
        total.shadow_glyph_quads, total.text_blocks, total.focus_outlines,
        total.placeholder_quads, total.unresolved_brushes, total.video_brushes,
        total.material_brushes, total.sprite_brushes, total.texture_upload_failures,
        total.glyph_page_failures, total.glyph_quads_skipped, total.text_missing_glyphs,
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
        std::string description;
        if (const JsonValue* scenarios = flow.bindings().find("scenarios");
            scenarios != nullptr && scenarios->is_array()) {
            for (const JsonValue& s : scenarios->array_items) {
                if (s.get_string("id", "") == scenario) {
                    description = s.get_string("description", "");
                }
            }
        }
        const ScreenRuntime* top = flow.top();
        std::string focus_path;
        if (top != nullptr && top->focused() >= 0) {
            focus_path = top->model()
                             .nodes[static_cast<std::size_t>(top->focused())]
                             .path;
        }
        std::fprintf(f, "{\n");
        std::fprintf(f, "  \"schema\": \"dg.ui-flow-capture/1\",\n");
        std::fprintf(f, "  \"scenario\": \"%s\",\n", json_escape(scenario).c_str());
        std::fprintf(f, "  \"description\": \"%s\",\n", json_escape(description).c_str());
        std::fprintf(f, "  \"bindings\": \"%s\",\n", json_escape(bindings_path).c_str());
        std::fprintf(f, "  \"language\": \"%s\",\n", json_escape(language).c_str());
        std::fprintf(f, "  \"viewport\": [%d, %d],\n", width, height);

        std::fprintf(f, "  \"stack_screens\": ");
        print_string_array(f, flow.stack_screens());
        std::fprintf(f, ",\n  \"stack_assets\": ");
        print_string_array(f, flow.stack_assets());
        std::fprintf(f, ",\n  \"focus_path\": \"%s\",\n", json_escape(focus_path).c_str());

        std::fprintf(f, "  \"screens\": [\n");
        for (int i = 0; i < flow.stack_size(); ++i) {
            const ScreenRuntime* rt = flow.layer(i);
            const RealRenderStats& st = layer_stats[static_cast<std::size_t>(i)];
            std::string lfocus;
            if (rt != nullptr && rt->focused() >= 0) {
                lfocus = rt->model()
                             .nodes[static_cast<std::size_t>(rt->focused())]
                             .path;
            }
            std::fprintf(f,
                         "    {\"index\": %d, \"screen\": \"%s\", \"asset\": \"%s\", "
                         "\"nodes\": %d, \"drawn\": %zu, \"animations\": %zu, "
                         "\"focused\": %d, \"focus_path\": \"%s\", \"stats\": ",
                         i, json_escape(flow.layer_screen(i)).c_str(),
                         json_escape(flow.layer_asset(i)).c_str(),
                         rt != nullptr ? rt->node_count() : 0,
                         rt != nullptr ? rt->paint_order().size() : static_cast<std::size_t>(0),
                         flow.layer_animation_count(i), rt != nullptr ? rt->focused() : -1,
                         json_escape(lfocus).c_str());
            print_stats_fields(f, st);
            std::fprintf(f, "}%s\n", i + 1 < flow.stack_size() ? "," : "");
        }
        std::fprintf(f, "  ],\n");

        std::fprintf(f, "  \"states\": {");
        bool first_state = true;
        for (const auto& kv : flow.states()) {
            std::fprintf(f, "%s\"%s\": %s", first_state ? "" : ", ",
                         json_escape(kv.first).c_str(), state_to_json(kv.second).c_str());
            first_state = false;
        }
        std::fprintf(f, "},\n");

        std::fprintf(f, "  \"trace\": ");
        print_string_array(f, flow.trace());
        std::fprintf(f, ",\n  \"external_urls\": ");
        print_string_array(f, flow.external_urls());
        std::fprintf(f, ",\n  \"last_errors\": ");
        print_string_array(f, flow.last_errors());
        std::fprintf(f, ",\n  \"quit_requested\": %s,\n",
                     flow.quit_requested() ? "true" : "false");

        std::fprintf(f, "  \"events\": [\n");
        for (std::size_t i = 0; i < event_records.size(); ++i) {
            const EventRecord& rec = event_records[i];
            std::fprintf(f,
                         "    {\"event\": \"%s\", \"dt\": %.6f, \"accepted\": %s, "
                         "\"flow_id\": \"%s\", \"rule_id\": \"%s\", \"guard\": \"%s\", "
                         "\"reason\": \"%s\", \"stack_after\": ",
                         json_escape(rec.event).c_str(), rec.dt,
                         rec.result.accepted ? "true" : "false",
                         json_escape(rec.result.flow_id).c_str(),
                         json_escape(rec.result.rule_id).c_str(),
                         json_escape(rec.result.guard).c_str(),
                         json_escape(rec.result.reason).c_str());
            print_string_array(f, rec.result.stack_after);
            std::fprintf(f, ", \"actions\": [");
            for (std::size_t a = 0; a < rec.result.actions.size(); ++a) {
                const FlowActionRecord& act = rec.result.actions[a];
                std::fprintf(f,
                             "%s{\"op\": \"%s\", \"target\": \"%s\", \"detail\": \"%s\", "
                             "\"ok\": %s}",
                             a == 0 ? "" : ", ", json_escape(act.op).c_str(),
                             json_escape(act.target).c_str(),
                             json_escape(act.detail).c_str(), act.ok ? "true" : "false");
            }
            std::fprintf(f, "]}%s\n", i + 1 < event_records.size() ? "," : "");
        }
        std::fprintf(f, "  ],\n");

        std::fprintf(f, "  \"backend\": \"%s\", \"draw_calls\": %llu, "
                        "\"live_textures\": %u,\n",
                     json_escape(backend).c_str(),
                     static_cast<unsigned long long>(draw_calls), live_textures);
        std::fprintf(f, "  \"stats\": ");
        print_stats_fields(f, total);
        std::fprintf(f, ",\n  \"texture_paths_used\": ");
        print_string_array(f, total.texture_paths_used);
        std::fprintf(f, ",\n  \"unresolved_resources\": ");
        print_string_array(f, total.unresolved_resources);
        std::fprintf(f, ",\n  \"video_brush_resources\": ");
        print_string_array(f, total.video_brush_resources);
        std::fprintf(f, ",\n  \"material_brush_resources\": ");
        print_string_array(f, total.material_brush_resources);
        std::fprintf(f, ",\n  \"sprite_brush_resources\": ");
        print_string_array(f, total.sprite_brush_resources);
        std::fprintf(f, ",\n  \"library\": {\"index_entries\": %u, \"lookups\": %u, "
                        "\"lookup_misses\": %u, \"uploads\": %u, \"uploaded_bytes\": %llu, "
                        "\"read_failures\": %u, \"decode_failures\": %u, "
                        "\"upload_failures\": %u},\n",
                     lib.index_entries, lib.lookups, lib.lookup_misses, lib.uploads,
                     static_cast<unsigned long long>(lib.uploaded_bytes), lib.read_failures,
                     lib.decode_failures, lib.upload_failures);
        const auto fstats = fonts.stats();
        std::fprintf(f,
                     "  \"fonts\": {\"pages_requested\": %u, \"pages_loaded\": %u, "
                     "\"page_failures\": %u, \"page_bytes\": %llu},\n",
                     fstats.pages_requested, fstats.pages_loaded, fstats.page_failures,
                     static_cast<unsigned long long>(fstats.page_bytes_loaded));
        std::fprintf(f, "  \"fnv1a64\": \"0x%016llX\"\n}\n",
                     static_cast<unsigned long long>(hash));
        std::fclose(f);
    }

    return 0;
}
