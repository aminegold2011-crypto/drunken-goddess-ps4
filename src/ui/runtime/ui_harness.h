// Host UI harness build/run layer (task p69).
//
// Defines the documented screen presets (title, menus, settings, pause,
// bar_hud, search, result, language_select), renders a frame through the
// asset-mode ScreenRenderer using real extracted layouts, decoded original
// textures (UiAssetLibrary) and original font faces (UiFontLibrary), encodes
// the frame as deterministic PNG or PPM and produces the screen-tree JSON.
//
// Shared by the dg_ui_host_harness executable and the unit tests so the exact
// same preset composition/pipeline is verified.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "ui/runtime/ui_assets.h"
#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_fonts.h"
#include "ui/runtime/ui_screen_renderer.h"
#include "ui/runtime/ui_screen_runtime.h"
#include "ui/runtime/ui_screen_tree.h"

namespace dg::ui {

struct HarnessVisibilityOverride {
    // Full runtime node path for root-layout overrides; path relative to the
    // appended root for composed children.
    std::string path;
    Visibility visibility = Visibility::Visible;
    // Evidence / rationale recorded in the screen-tree JSON.
    std::string reason;
};

struct HarnessComposeSpec {
    std::string asset_name;
    std::string child_name;  // defaults to asset_name
    bool fill_root_slot = true;
    std::vector<HarnessVisibilityOverride> visibility_overrides;
};

struct HarnessFrameSpec {
    // "primary" frames use the screen id; component frames use
    // "<screen>__<component>".
    std::string frame_id;
    std::string frame_role = "primary";  // "primary" | "component"
    std::string layout_asset;
    std::vector<HarnessComposeSpec> composed_children;
    std::vector<HarnessVisibilityOverride> visibility_overrides;
    // "" = no focus, "first" = first focusable node, otherwise an exact path.
    std::string focus;
    std::vector<std::string> notes;
    std::vector<ScreenTreeNote> gaps;
};

struct HarnessScreenSpec {
    std::string id;
    std::string title;
    std::string source_group;  // p53 shipped screen group
    std::vector<HarnessFrameSpec> frames;  // frames[0] is the primary frame
};

// The 8 listed harness screens and their documented frames. Deterministic
// ordering; the first frame of each screen is always the primary frame.
const std::vector<HarnessScreenSpec>& harness_screen_specs();
const HarnessScreenSpec* find_harness_screen(const std::string& id);

struct HarnessRunContext {
    WidgetCatalog* catalog = nullptr;
    UiAssetLibrary* assets = nullptr;
    UiFontLibrary* fonts = nullptr;
    int viewport_w = 960;
    int viewport_h = 540;
    std::string language = "en";
    bool focus_outline = false;
    uint32_t clear_rgba = 0x000000FFu;
    // "png" | "ppm"
    std::string format = "png";
};

struct HarnessFrameResult {
    bool ok = false;
    std::string error;
    std::string screen_id;
    std::string frame_id;
    std::string frame_role;
    std::string layout_asset;
    std::string format;
    std::string frame_file;
    int width = 0;
    int height = 0;
    // Straight RGBA8 framebuffer (top-down rows).
    std::vector<uint8_t> rgba;
    // Encoded frame bytes in `format`.
    std::vector<uint8_t> encoded_frame;
    // Deterministic screen-tree JSON (empty on failure).
    std::string tree_json;
    uint64_t fnv1a64 = 0;
    uint64_t draw_calls = 0;
    uint32_t nodes = 0;
    uint32_t drawn = 0;
    RenderStats stats;
    int error_issues = 0;
    int unsupported_issues = 0;
    int approximation_issues = 0;
    bool pass() const { return ok && error_issues == 0 && stats.placeholder_quads == 0 &&
                               stats.bitmap_fallback_glyphs == 0; }
};

// Renders one preset frame into `out`. Fails (returns false, out->ok=false)
// when the layout cannot load, a documented override path is missing, the
// renderer fails, or the frame cannot be encoded.
bool run_harness_frame(const HarnessScreenSpec& screen, const HarnessFrameSpec& frame,
                       HarnessRunContext& ctx, HarnessFrameResult* out);

// Deterministic manifest of a harness run (no timestamps or absolute paths).
std::string build_harness_manifest_json(const std::vector<HarnessFrameResult>& frames,
                                        const std::string& format, int width, int height,
                                        const std::string& language);

const char* harness_visibility_name(Visibility v);

}  // namespace dg::ui
