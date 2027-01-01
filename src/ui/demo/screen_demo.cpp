// Host demo / screenshot generator for the r06 data-driven UI screen runtime.
//
// Loads an extracted e06 widget layout (for example WB_Title) through the
// WidgetCatalog, runs the ScreenRuntime layout + ScreenRenderer on the host
// SoftwareQuadSink, writes a PPM and prints layout/render statistics.
//
// Text is rendered from real TrueType/OpenType fonts: by default the demo
// loads system fonts discovered on the host (Latin + CJK/symbol fallback), or
// explicit real font files passed with --font FILE[#FACE_INDEX]. There is no
// embedded fallback font: if no real font can be loaded the demo fails with an
// explicit error instead of drawing substitute glyphs.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "ui/font_face.h"
#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_screen_renderer.h"
#include "ui/runtime/ui_screen_runtime.h"
#include "ui/software_quad_sink.h"
#include "ui/system_fonts.h"

#ifndef DG_UI_REPO_ROOT
#define DG_UI_REPO_ROOT "."
#endif

namespace {

using namespace dg::ui;

const char* kind_name(WidgetKind k)
{
    return widget_kind_name(k);
}

const char* visibility_name(Visibility v)
{
    switch (v) {
    case Visibility::Visible: return "Visible";
    case Visibility::Collapsed: return "Collapsed";
    case Visibility::Hidden: return "Hidden";
    case Visibility::HitTestInvisible: return "HitTestInvisible";
    case Visibility::SelfHitTestInvisible: return "SelfHitTestInvisible";
    }
    return "?";
}

void print_usage()
{
    std::printf(
        "usage: dg_ui_screen_demo [--screen <id|asset>] [--out <file.ppm>]\n"
        "                         [--width <px>] [--height <px>] [--scale fit|stretch]\n"
        "                         [--repo <dir>] [--lang <locale>] [--font FILE[#INDEX]]...\n"
        "                         [--font-system] [--print-nodes]\n"
        "                         [--state name=true|false|number|string]\n");
}

}  // namespace

int main(int argc, char** argv)
{
    std::string screen = "title";
    std::string out_path;
    std::string repo_root = DG_UI_REPO_ROOT;
    std::string language = "en";
    int width = 960;
    int height = 540;
    bool stretch = false;
    bool print_nodes = false;
    std::vector<std::string> font_specs;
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
        } else if (arg == "--out") {
            out_path = next("--out");
        } else if (arg == "--width") {
            width = std::atoi(next("--width"));
        } else if (arg == "--height") {
            height = std::atoi(next("--height"));
        } else if (arg == "--repo") {
            repo_root = next("--repo");
        } else if (arg == "--lang") {
            language = next("--lang");
        } else if (arg == "--scale") {
            stretch = std::strcmp(next("--scale"), "stretch") == 0;
        } else if (arg == "--font") {
            font_specs.emplace_back(next("--font"));
        } else if (arg == "--font-system") {
            // System font discovery is the default; accepted for compatibility.
        } else if (arg == "--print-nodes") {
            print_nodes = true;
        } else if (arg == "--state") {
            state_sets.emplace_back(next("--state"));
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

    WidgetCatalog catalog;
    std::string error;
    if (!catalog.load_repo(repo_root, &error)) {
        std::fprintf(stderr, "failed to load catalog from %s: %s\n", repo_root.c_str(),
                     error.c_str());
        return 1;
    }
    for (const std::string& w : catalog.warnings()) {
        std::fprintf(stderr, "catalog warning: %s\n", w.c_str());
    }

    std::string asset = screen;
    if (const CatalogScreen* s = catalog.find_screen(screen)) {
        (void)s;
        asset = catalog.entry_asset_for_screen(screen);
    }
    if (asset.empty()) {
        std::fprintf(stderr, "screen '%s' not found in catalog\n", screen.c_str());
        return 1;
    }

    ScreenRuntime runtime;
    if (!font_specs.empty()) {
        for (const std::string& spec : font_specs) {
            std::string font_path = spec;
            int face_index = 0;
            const std::size_t hash = font_path.rfind('#');
            if (hash != std::string::npos && hash + 1 < font_path.size()) {
                bool digits = true;
                for (std::size_t i = hash + 1; i < font_path.size(); ++i) {
                    if (font_path[i] < '0' || font_path[i] > '9') {
                        digits = false;
                        break;
                    }
                }
                if (digits) {
                    face_index = std::atoi(font_path.c_str() + hash + 1);
                    font_path.resize(hash);
                }
            }
            std::string font_error;
            if (!runtime.fonts().add_file(font_path, face_index, &font_error)) {
                std::fprintf(stderr, "failed to load font %s: %s\n", spec.c_str(),
                             font_error.c_str());
                return 1;
            }
            std::fprintf(stderr, "loaded font: %s (face %d)\n", font_path.c_str(), face_index);
        }
    } else {
        const SystemFontSet fonts = discover_system_fonts();
        for (const FontCandidate& c : fonts.latin) {
            std::string font_error;
            if (runtime.fonts().add_file(c.path, c.face_index, &font_error)) {
                std::fprintf(stderr, "loaded system font: %s\n", c.path.c_str());
                break;
            }
        }
        int cjk_loaded = 0;
        for (const FontCandidate& c : fonts.cjk) {
            if (cjk_loaded >= 2) {
                break;
            }
            std::string font_error;
            if (runtime.fonts().add_file(c.path, c.face_index, &font_error)) {
                std::fprintf(stderr, "loaded system font: %s\n", c.path.c_str());
                ++cjk_loaded;
            }
        }
        for (const FontCandidate& c : fonts.symbols) {
            std::string font_error;
            if (runtime.fonts().add_file(c.path, c.face_index, &font_error)) {
                std::fprintf(stderr, "loaded system font: %s\n", c.path.c_str());
                break;
            }
        }
    }
    if (runtime.fonts().empty()) {
        std::fprintf(stderr,
                     "no real font loaded: install a system TrueType/OpenType font, set "
                     "DG_UI_FONT_PRIMARY, or pass --font FILE[#FACE_INDEX] (there is no "
                     "fallback font)\n");
        return 1;
    }
    InstantiateOptions options;
    options.language = language;
    if (!runtime.load_extracted(catalog, asset, options, &error)) {
        std::fprintf(stderr, "failed to instantiate %s: %s\n", asset.c_str(), error.c_str());
        return 1;
    }
    runtime.set_viewport(static_cast<float>(width), static_cast<float>(height));
    runtime.set_scale_mode(stretch ? ScaleMode::Stretch : ScaleMode::Fit);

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
            if (end && *end == '\0') {
                runtime.set_state(name, StateValue::make_number(num));
            } else {
                runtime.set_state(name, StateValue::make_string(val));
            }
        }
    }
    runtime.focus_first();

    const int node_count = runtime.node_count();
    const int focus = runtime.focused();
    for (const std::string& w : runtime.model().warnings) {
        std::fprintf(stderr, "layout warning: %s\n", w.c_str());
    }

    if (print_nodes) {
        for (int i = 0; i < node_count; ++i) {
            const WidgetNode& n = runtime.model().nodes[static_cast<std::size_t>(i)];
            const UIRect r = runtime.node_rect(i);
            std::printf("%3d %c%c%c %-18s %-28s rect=(%.2f,%.2f %.2fx%.2f) vis=%s%s%s\n",
                        i, runtime.is_arranged(i) ? 'A' : '-', runtime.is_drawn(i) ? 'D' : '-',
                        runtime.is_hit_testable(i) ? 'H' : '-', kind_name(n.kind), n.path.c_str(),
                        r.x, r.y, r.w, r.h, visibility_name(n.visibility),
                        n.text.present ? " text=\"" : "",
                        n.text.present ? (n.resolved_text + "\"").c_str() : "");
        }
    }

    SoftwareQuadSink sink(static_cast<uint32_t>(width), static_cast<uint32_t>(height),
                          0x101018FFu);
    ScreenRenderer renderer(sink);
    const bool rendered = renderer.render(runtime);
    if (!rendered) {
        std::fprintf(stderr, "render failed\n");
        return 1;
    }
    const RenderStats& st = renderer.stats();
    const uint64_t hash = sink.fnv1a64();
    std::printf(
        "screen=%s nodes=%d drawn=%d focus=%d view_scale=%.4f view_offset=%.2f,%.2f\n"
        "render %dx%d visited=%u solid_quads=%u texture_quads=%u unresolved_brushes=%u "
        "text_blocks=%u text_quads=%u focus_outlines=%u draw_calls=%llu\n"
        "fnv1a64=0x%016llX\n",
        asset.c_str(), node_count, static_cast<int>(runtime.paint_order().size()), focus,
        runtime.view().scale, runtime.view().offset_x, runtime.view().offset_y, width, height,
        st.nodes_visited, st.solid_quads, st.texture_quads, st.unresolved_brushes,
        st.text_blocks, st.text_quads, st.focus_outlines,
        static_cast<unsigned long long>(sink.draw_calls()),
        static_cast<unsigned long long>(hash));

    if (!out_path.empty()) {
        if (!sink.write_ppm(out_path)) {
            std::fprintf(stderr, "failed to write %s\n", out_path.c_str());
            runtime.release_textures(sink);
            return 1;
        }
        std::printf("wrote %s\n", out_path.c_str());
    }
    runtime.release_textures(sink);
    return 0;
}
