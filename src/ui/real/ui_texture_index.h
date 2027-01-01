// Reader for analysis/ui/runtime/ui_texture_index.json (schema
// dg.ui-texture-index/1, produced by tools/assets/build_ui_texture_index.py).
//
// Maps UE widget brush resources (Texture2D asset names / package paths) to
// their canonical runtime pack entry (`pack` + `pack_path`), format and
// dimensions. All 93 texture references of the extracted UI layouts resolve
// (91 unique pack entries); unresolved entries are kept for diagnostics.
#pragma once

#include <cstdint>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>

#include "render/renderer.h"

namespace dg::ui::real {

struct UiTextureEntry {
    std::string name;          // UE asset name (e.g. "Base_Button_Normal_")
    std::string ue_path;       // /Game/... object path (may be empty for ui_art fragments)
    std::string runtime_path;  // canonical runtime path (lowercase, pack virtual path)
    std::string pack;          // "ui" or "textures"
    std::string pack_path;     // entry path inside the dgpack
    dg::render::TextureFormat format = dg::render::TextureFormat::RGBA8;
    std::string format_name;   // "bc7", "bc3", "bc1", "bgra8", ...
    std::uint32_t width = 0;
    std::uint32_t height = 0;
    std::uint64_t stored_size = 0;
    std::uint64_t raw_size = 0;
    std::string resolved_by;
};

struct UiTextureIndexSummary {
    std::uint32_t entries = 0;
    std::uint32_t layout_textures = 0;
    std::uint32_t resolved = 0;
    std::uint32_t unresolved = 0;
};

class UiTextureIndex {
public:
    // Loads the committed JSON index. Returns false and fills `error` when the
    // file is missing or malformed; on failure the index is left unchanged.
    bool load_file(const std::string& path, std::string* error = nullptr);
    bool load_json(const std::string& json, std::string* error = nullptr);

    bool loaded() const { return loaded_; }
    const std::vector<UiTextureEntry>& entries() const { return entries_; }
    const UiTextureIndexSummary& summary() const { return summary_; }
    std::size_t size() const { return entries_.size(); }

    // Resolves a UE brush resource by asset name and/or package/object path.
    // Accepted forms: "Base_Button_Normal_",
    // "/Game/.../Base_Button_Normal_.Base_Button_Normal_",
    // "/Game/.../Base_Button_Normal_", or a runtime path
    // ("textures/ui/common/texture/base_button_normal").
    const UiTextureEntry* find(std::string_view resource_name,
                               std::string_view resource_path) const;
    const UiTextureEntry* find_by_runtime_path(std::string_view runtime_path) const;
    const UiTextureEntry* find_by_asset_key(std::string_view key) const;

    // Returns the lookup keys derived from an asset name or package path:
    // full path, leaf before '.', leaf as-is (all lowercase). Exposed for
    // tests and diagnostics.
    static std::vector<std::string> lookup_keys(std::string_view resource_name,
                                                std::string_view resource_path);

private:
    bool loaded_ = false;
    std::vector<UiTextureEntry> entries_;
    std::unordered_map<std::string, std::size_t> by_key_;
    std::unordered_map<std::string, std::size_t> by_runtime_path_;
    UiTextureIndexSummary summary_{};
};

}  // namespace dg::ui::real
