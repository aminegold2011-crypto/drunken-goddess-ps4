// Real UI asset resolution + PNG decoding for the host UI harness (task p69).
//
// The committed manifest analysis/ui/runtime/ui_layouts_bundle.json contains
// assets.textures: one entry per converted original UI texture, keyed by
// runtime_path, with the source UE object path (ue_path), converted filename
// (source_converted_filename), expected dimensions and sha256. The original
// converted PNGs live outside the repo (default C:\dgps4-cache\analysis\textures
// for local runs, overridable with --texture-root); nothing here embeds or
// copies original game assets into git.
//
// Brush resources that were not converted (Material / MaterialInstanceConstant
// / TextureArray) are reported as Unsupported with a stable reason code so the
// renderer can record them as residual gaps instead of drawing placeholders.
#pragma once

#include <cstdint>
#include <string>
#include <unordered_map>
#include <vector>

#include "ui/runtime/ui_types.h"

namespace dg::ui {

struct TextureAssetInfo {
    std::string runtime_path;    // manifest key, e.g. textures/ui/...
    std::string ue_path;         // source UE object path
    std::string normalized_ue_path;
    std::string name;
    std::string class_name;
    std::string role;            // direct | texture_array_layer | paper_sprite_texture
    std::string related_to;      // raw related UE object path (if any)
    std::string related_normalized;
    std::string source_converted_filename;  // relative to texture_root
    std::string sha256;          // manifest sha256 of the converted PNG
    uint32_t width = 0;
    uint32_t height = 0;
    uint64_t converted_bytes = 0;
};

struct DecodedTexture {
    std::string runtime_path;
    std::string source_file;     // relative to texture_root
    uint32_t width = 0;
    uint32_t height = 0;
    std::string sha256;          // sha256 of the source PNG bytes
    bool hash_verified = false;
    std::vector<uint8_t> rgba;   // width*height*4 straight alpha, top-down rows
};

enum class AssetResolutionKind { None, Texture, Unsupported };

struct AssetResolution {
    AssetResolutionKind kind = AssetResolutionKind::None;
    std::string requested_class;
    std::string requested_name;
    std::string requested_path;
    std::string normalized_ue_path;
    std::string runtime_path;
    std::string resolved_class;
    // "texture2d_direct" | "paper_sprite_related_texture" |
    // "unsupported:<ClassName>"
    std::string resolution;
    // Stable residual-gap code for Unsupported resources.
    std::string reason;
    std::string error;
    const TextureAssetInfo* asset = nullptr;
};

class UiAssetLibrary {
public:
    // Normalizes a UE object path: forward slashes, trims, and strips the
    // trailing ".ObjectName" suffix from "/Game/Dir/Asset.Asset".
    static std::string normalize_ue_path(const std::string& path);

    bool load_manifest_file(const std::string& path, std::string* error = nullptr);
    bool load_repo_manifest(const std::string& repo_root, std::string* error = nullptr);

    void set_texture_root(std::string root) { texture_root_ = std::move(root); }
    const std::string& texture_root() const { return texture_root_; }

    AssetResolution resolve(const Brush& brush) const;
    AssetResolution resolve_resource(const std::string& resource_class,
                                     const std::string& resource_name,
                                     const std::string& resource_path) const;

    // Reads and decodes the original PNG for `asset`, verifying dimensions and
    // sha256 against the manifest. Results are cached per runtime_path. Returns
    // nullptr and fills `error` on missing file / decode error / mismatch.
    const DecodedTexture* load_texture(const TextureAssetInfo& asset,
                                       std::string* error = nullptr);
    const DecodedTexture* load_texture_by_runtime_path(const std::string& runtime_path,
                                                       std::string* error = nullptr);

    std::size_t manifest_texture_count() const { return assets_.size(); }
    const std::vector<TextureAssetInfo>& assets() const { return all_assets_; }
    const TextureAssetInfo* find_runtime_path(const std::string& runtime_path) const;
    const std::vector<std::string>& warnings() const { return warnings_; }

    static const char* default_texture_root();

private:
    std::string select_candidate(const std::vector<std::string>& candidates,
                                 const char* preferred_role) const;

    std::string texture_root_ = default_texture_root();
    std::unordered_map<std::string, TextureAssetInfo> assets_;
    std::vector<TextureAssetInfo> all_assets_;
    std::unordered_map<std::string, std::vector<std::string>> by_ue_path_;
    std::unordered_map<std::string, std::vector<std::string>> by_related_;
    std::unordered_map<std::string, DecodedTexture> decoded_;
    std::unordered_map<std::string, std::string> decode_errors_;
    std::vector<std::string> warnings_;
};

}  // namespace dg::ui
