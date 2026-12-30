// Deterministic screen-tree JSON dump for the host UI harness (task p69).
//
// Captures everything needed to audit a rendered frame without shipping game
// assets: layout model + per-node layout/visibility/brush/font resolution,
// texture and font provenance (manifest sha256 verified against the locally
// extracted original files), renderer statistics, residual-gap issues and the
// framebuffer hash. Output contains no timestamps or absolute machine paths so
// repeated runs produce byte-identical JSON.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "ui/runtime/ui_assets.h"
#include "ui/runtime/ui_fonts.h"
#include "ui/runtime/ui_screen_renderer.h"
#include "ui/runtime/ui_screen_runtime.h"

namespace dg::ui {

struct ScreenTreeNote {
    std::string code;
    std::string detail;
};

struct ScreenTreeOptions {
    // Required screen role from the harness catalog (language_select, title,
    // menus, settings, pause, bar_hud, search, result, ...).
    std::string screen_id;
    std::string screen_title;
    // Frame identity: primary frames use the screen id; component frames use
    // "<screen>__<component>" (e.g. bar_hud__board).
    std::string frame_id;
    // "primary" | "component" | "custom".
    std::string frame_role = "primary";
    std::string preset_id;
    // Root layout asset and any full-screen widgets layered over it via
    // ScreenRuntime::append_template_child(..., fill_root_slot=true).
    std::string layout_asset;
    std::vector<std::string> composed_assets;
    std::string language = "en";
    int viewport_w = 960;
    int viewport_h = 540;
    bool focus_outline = true;
    std::string focus_node;
    // Frame artifact metadata (filename relative to the output dir).
    std::string frame_file;
    std::string frame_format;  // "ppm" | "png"
    uint64_t frame_bytes = 0;
    uint64_t frame_fnv1a64 = 0;
    uint64_t draw_calls = 0;
    // Documented harness state/visibility overrides applied after load.
    std::vector<std::string> applied_overrides;
    std::vector<std::string> notes;
    std::vector<ScreenTreeNote> gaps;
    // Layout inventory counts for provenance.
    int layout_packages = 0;
    int layout_screens = 0;
};

// Dumps the current runtime/render state to pretty-printed JSON. `assets` is
// non-const because decoding a used texture updates its verification cache.
std::string dump_screen_tree_json(ScreenRuntime& runtime,
                                  const ScreenRenderer& renderer,
                                  UiAssetLibrary& assets,
                                  const UiFontLibrary& fonts,
                                  const ScreenTreeOptions& options);

// Exposed for unit tests: deterministic float formatting ("%.3f" trimmed).
std::string format_tree_number(double value);

}  // namespace dg::ui
