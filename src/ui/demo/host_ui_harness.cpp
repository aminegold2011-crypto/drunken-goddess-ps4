// Host UI screen harness with real extracted layouts, textures and fonts
// (task p69).
//
// Renders the documented presets (title, menus, settings, pause, bar_hud,
// search, result, language_select) through the asset-mode ScreenRenderer using
// original converted textures (--texture-root) and extracted original font
// payloads (--font-root), writes each frame as a deterministic PNG (or PPM) and
// writes a deterministic screen-tree JSON next to it.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <string>
#include <vector>

#include "ui/runtime/ui_assets.h"
#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_fonts.h"
#include "ui/runtime/ui_harness.h"

#ifndef DG_UI_REPO_ROOT
#define DG_UI_REPO_ROOT "."
#endif

namespace {

using namespace dg::ui;

void print_usage()
{
    std::printf(
        "usage: dg_ui_host_harness [--repo <dir>] [--out-dir <dir>] [--format png|ppm]\n"
        "       [--width <px>] [--height <px>] [--lang <locale>]\n"
        "       [--texture-root <dir>] [--font-root <dir>]\n"
        "       [--screen <id>[,<id>...]] [--screens a,b,c] [--no-components]\n"
        "       [--manifest <file>] [--list-screens] [--list-frames] [--allow-errors]\n"
        "\n"
        "Defaults: --repo <build repo root> --out-dir C:/dgps4-cache/analysis/ui_harness\n"
        "          --format png --width 960 --height 540 --lang en\n"
        "          --texture-root C:/dgps4-cache/analysis/textures\n"
        "          --font-root C:/dgps4-cache/analysis/fonts\n");
}

bool write_file(const std::string& path, const void* data, std::size_t size,
                std::string* error)
{
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    if (!out) {
        if (error) {
            *error = "cannot open for writing: " + path;
        }
        return false;
    }
    out.write(reinterpret_cast<const char*>(data), static_cast<std::streamsize>(size));
    if (!out.good()) {
        if (error) {
            *error = "write failed: " + path;
        }
        return false;
    }
    return true;
}

void split_csv(const std::string& text, std::vector<std::string>* out)
{
    std::size_t start = 0;
    while (start <= text.size()) {
        const std::size_t comma = text.find(',', start);
        const std::string item = text.substr(
            start, comma == std::string::npos ? std::string::npos : comma - start);
        if (!item.empty()) {
            out->push_back(item);
        }
        if (comma == std::string::npos) {
            break;
        }
        start = comma + 1;
    }
}

}  // namespace

int main(int argc, char** argv)
{
    std::string repo_root = DG_UI_REPO_ROOT;
    std::string out_dir = "C:/dgps4-cache/analysis/ui_harness";
    std::string manifest_path;
    std::string language = "en";
    std::string format = "png";
    std::string texture_root;
    std::string font_root;
    int width = 960;
    int height = 540;
    bool include_components = true;
    bool list_screens = false;
    bool list_frames = false;
    bool allow_errors = false;
    std::vector<std::string> selected;

    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        const auto next = [&](const char* what) -> std::string {
            if (i + 1 >= argc) {
                std::fprintf(stderr, "missing value for %s\n", what);
                std::exit(2);
            }
            return argv[++i];
        };
        if (arg == "--repo") {
            repo_root = next("--repo");
        } else if (arg == "--out-dir") {
            out_dir = next("--out-dir");
        } else if (arg == "--format") {
            format = next("--format");
        } else if (arg == "--width") {
            width = std::atoi(next("--width").c_str());
        } else if (arg == "--height") {
            height = std::atoi(next("--height").c_str());
        } else if (arg == "--lang") {
            language = next("--lang");
        } else if (arg == "--texture-root") {
            texture_root = next("--texture-root");
        } else if (arg == "--font-root") {
            font_root = next("--font-root");
        } else if (arg == "--screen") {
            split_csv(next("--screen"), &selected);
        } else if (arg == "--screens") {
            split_csv(next("--screens"), &selected);
        } else if (arg == "--manifest") {
            manifest_path = next("--manifest");
        } else if (arg == "--no-components") {
            include_components = false;
        } else if (arg == "--list-screens") {
            list_screens = true;
        } else if (arg == "--list-frames") {
            list_frames = true;
        } else if (arg == "--allow-errors") {
            allow_errors = true;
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
    if (format != "png" && format != "ppm") {
        std::fprintf(stderr, "--format must be png or ppm\n");
        return 2;
    }

    if (list_screens) {
        for (const HarnessScreenSpec& s : harness_screen_specs()) {
            std::printf("%s\t%d frames\t%s\n", s.id.c_str(),
                        static_cast<int>(s.frames.size()), s.title.c_str());
        }
        return 0;
    }
    if (list_frames) {
        for (const HarnessScreenSpec& s : harness_screen_specs()) {
            for (const HarnessFrameSpec& f : s.frames) {
                std::printf("%s\t%s\t%s\t%s\n", s.id.c_str(), f.frame_id.c_str(),
                            f.frame_role.c_str(), f.layout_asset.c_str());
            }
        }
        return 0;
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

    UiAssetLibrary assets;
    if (!assets.load_repo_manifest(repo_root, &error)) {
        std::fprintf(stderr, "failed to load UI texture manifest: %s\n", error.c_str());
        return 1;
    }
    if (!texture_root.empty()) {
        assets.set_texture_root(texture_root);
    }
    for (const std::string& w : assets.warnings()) {
        std::fprintf(stderr, "texture manifest warning: %s\n", w.c_str());
    }

    UiFontLibrary fonts;
    if (!fonts.load_repo_manifest(repo_root, &error)) {
        std::fprintf(stderr, "failed to load font manifest: %s\n", error.c_str());
        return 1;
    }
    if (!font_root.empty()) {
        fonts.set_font_root(font_root);
    }

    // Resolve selected screens in catalog order, rejecting unknown ids.
    std::vector<const HarnessScreenSpec*> run_screens;
    if (selected.empty()) {
        for (const HarnessScreenSpec& s : harness_screen_specs()) {
            run_screens.push_back(&s);
        }
    } else {
        for (const std::string& id : selected) {
            const HarnessScreenSpec* s = find_harness_screen(id);
            if (!s) {
                std::fprintf(stderr, "unknown harness screen: %s\n", id.c_str());
                return 2;
            }
            bool seen = false;
            for (const HarnessScreenSpec* existing : run_screens) {
                if (existing == s) {
                    seen = true;
                }
            }
            if (!seen) {
                run_screens.push_back(s);
            }
        }
        // Preserve catalog order.
        std::vector<const HarnessScreenSpec*> ordered;
        for (const HarnessScreenSpec& s : harness_screen_specs()) {
            for (const HarnessScreenSpec* chosen : run_screens) {
                if (chosen == &s) {
                    ordered.push_back(chosen);
                    break;
                }
            }
        }
        run_screens = ordered;
    }

    std::error_code ec;
    std::filesystem::create_directories(out_dir, ec);
    if (!std::filesystem::exists(out_dir)) {
        std::fprintf(stderr, "cannot create output directory %s\n", out_dir.c_str());
        return 1;
    }

    HarnessRunContext ctx;
    ctx.catalog = &catalog;
    ctx.assets = &assets;
    ctx.fonts = &fonts;
    ctx.viewport_w = width;
    ctx.viewport_h = height;
    ctx.language = language;
    ctx.format = format;
    ctx.focus_outline = false;
    ctx.clear_rgba = 0x000000FFu;

    std::printf("harness repo=%s format=%s %dx%d lang=%s\n", repo_root.c_str(),
                format.c_str(), width, height, language.c_str());
    std::printf("assets manifests=%zu textures_root=%s fonts=%zu font_root=%s\n",
                assets.manifest_texture_count(), assets.texture_root().c_str(),
                fonts.face_count(), fonts.font_root().c_str());

    std::vector<HarnessFrameResult> results;
    bool any_failure = false;
    for (const HarnessScreenSpec* screen : run_screens) {
        for (const HarnessFrameSpec& frame : screen->frames) {
            if (!include_components && frame.frame_role != "primary") {
                continue;
            }
            HarnessFrameResult result;
            const bool ran = run_harness_frame(*screen, frame, ctx, &result);
            if (ran) {
                std::string werr;
                if (!write_file(out_dir + "/" + result.frame_file, result.encoded_frame.data(),
                                result.encoded_frame.size(), &werr)) {
                    std::fprintf(stderr, "write frame failed: %s\n", werr.c_str());
                    result.ok = false;
                    result.error = werr;
                }
                if (!write_file(out_dir + "/" + result.frame_id + ".tree.json",
                                result.tree_json.data(), result.tree_json.size(), &werr)) {
                    std::fprintf(stderr, "write tree failed: %s\n", werr.c_str());
                    result.ok = false;
                    result.error = werr;
                }
            }
            const RenderStats& st = result.stats;
            std::printf(
                "frame=%s role=%s layout=%s ok=%d nodes=%u drawn=%u textured=%u tint=%u "
                "text_blocks=%u text_quads=%u placeholders=%u bitmap_fallback=%u "
                "missing_glyph=%u unsupported=%u approx=%u missing_tex=%u errors=%d "
                "draw_calls=%llu hash=0x%016llX bytes=%zu\n",
                result.frame_id.c_str(), result.frame_role.c_str(),
                result.layout_asset.c_str(), result.ok ? 1 : 0, result.nodes, result.drawn,
                st.textured_quads, st.tint_only_quads, st.text_blocks, st.text_quads,
                st.placeholder_quads, st.bitmap_fallback_glyphs, st.missing_glyph_count,
                result.unsupported_issues, result.approximation_issues,
                st.missing_texture_quads, result.error_issues,
                static_cast<unsigned long long>(result.draw_calls),
                static_cast<unsigned long long>(result.fnv1a64),
                result.encoded_frame.size());
            if (!result.ok) {
                std::fprintf(stderr, "  frame error: %s\n", result.error.c_str());
                any_failure = true;
            } else if (!result.pass() && !allow_errors) {
                std::fprintf(stderr,
                             "  frame did not pass strict checks (errors=%d placeholders=%u "
                             "bitmap_fallback=%u)\n",
                             result.error_issues, st.placeholder_quads,
                             st.bitmap_fallback_glyphs);
                any_failure = true;
            }
            results.push_back(std::move(result));
        }
    }

    const std::string manifest = build_harness_manifest_json(results, format, width, height,
                                                             language);
    if (manifest_path.empty()) {
        manifest_path = out_dir + "/manifest.json";
    }
    std::string werr;
    if (!write_file(manifest_path, manifest.data(), manifest.size(), &werr)) {
        std::fprintf(stderr, "write manifest failed: %s\n", werr.c_str());
        any_failure = true;
    }
    std::printf("frames=%zu manifest=%s passed=%d\n", results.size(), manifest_path.c_str(),
                any_failure ? 0 : 1);
    return any_failure ? 1 : 0;
}
