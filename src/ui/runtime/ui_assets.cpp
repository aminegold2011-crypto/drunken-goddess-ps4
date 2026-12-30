#include "ui/runtime/ui_assets.h"

#include <cctype>
#include <cstring>
#include <fstream>
#include <iterator>

#include "ui/runtime/ui_json.h"
#include "ui/runtime/ui_sha256.h"

#if defined(__GNUC__)
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-but-set-variable"
#pragma GCC diagnostic ignored "-Wunused-parameter"
#pragma GCC diagnostic ignored "-Wsign-compare"
#pragma GCC diagnostic ignored "-Wtype-limits"
#pragma GCC diagnostic ignored "-Wmissing-field-initializers"
#pragma GCC diagnostic ignored "-Wpedantic"
#endif
#define STB_IMAGE_IMPLEMENTATION
#define STBI_ONLY_PNG
#define STBI_NO_STDIO
#include "stb_image.h"
#if defined(__GNUC__)
#pragma GCC diagnostic pop
#endif

namespace dg::ui {

namespace {

std::string join_path(const std::string& a, const std::string& b)
{
    if (a.empty()) {
        return b;
    }
    if (b.empty()) {
        return a;
    }
    if (a.back() == '/' || a.back() == '\\') {
        return a + b;
    }
    return a + "/" + b;
}

std::string unsupported_reason(const std::string& cls)
{
    if (cls == "Material") {
        return "material_not_converted";
    }
    if (cls == "MaterialInstanceConstant") {
        return "material_instance_not_converted";
    }
    if (cls == "PaperSprite") {
        return "paper_sprite_unresolved";
    }
    if (cls == "Texture2DArray" || cls == "TextureArray") {
        return "texture_array_not_converted";
    }
    return "unsupported_resource_class";
}

}  // namespace

const char* UiAssetLibrary::default_texture_root()
{
    return "C:/dgps4-cache/analysis/textures";
}

std::string UiAssetLibrary::normalize_ue_path(const std::string& path)
{
    std::string out = path;
    for (char& c : out) {
        if (c == '\\') {
            c = '/';
        }
    }
    while (!out.empty() && std::isspace(static_cast<unsigned char>(out.front()))) {
        out.erase(out.begin());
    }
    while (!out.empty() && std::isspace(static_cast<unsigned char>(out.back()))) {
        out.pop_back();
    }
    const std::size_t slash = out.rfind('/');
    const std::size_t dot = out.rfind('.');
    if (dot != std::string::npos && (slash == std::string::npos || dot > slash)) {
        out.erase(dot);
    }
    while (!out.empty() && out.back() == '/') {
        out.pop_back();
    }
    return out;
}

const TextureAssetInfo* UiAssetLibrary::find_runtime_path(const std::string& runtime_path) const
{
    const auto it = assets_.find(runtime_path);
    return it == assets_.end() ? nullptr : &it->second;
}

bool UiAssetLibrary::load_repo_manifest(const std::string& repo_root, std::string* error)
{
    return load_manifest_file(join_path(repo_root, "analysis/ui/runtime/ui_layouts_bundle.json"),
                              error);
}

bool UiAssetLibrary::load_manifest_file(const std::string& path, std::string* error)
{
    JsonValue doc;
    std::string err;
    if (!load_json_file(path, &doc, &err)) {
        if (error) {
            *error = err;
        }
        return false;
    }
    const JsonValue* assets = doc.find("assets");
    const JsonValue* textures = assets ? assets->find("textures") : nullptr;
    if (!textures || !textures->is_object()) {
        if (error) {
            *error = path + ": missing assets.textures object";
        }
        return false;
    }
    assets_.clear();
    all_assets_.clear();
    by_ue_path_.clear();
    by_related_.clear();
    decoded_.clear();
    decode_errors_.clear();
    warnings_.clear();
    for (const auto& kv : textures->object_items) {
        if (!kv.second.is_object()) {
            continue;
        }
        const JsonValue& v = kv.second;
        TextureAssetInfo info;
        info.runtime_path = v.get_string("runtime_path", kv.first);
        if (info.runtime_path.empty()) {
            info.runtime_path = kv.first;
        }
        info.ue_path = v.get_string("ue_path");
        info.normalized_ue_path = normalize_ue_path(info.ue_path);
        info.name = v.get_string("name");
        if (info.name.empty()) {
            const std::size_t slash = info.runtime_path.rfind('/');
            info.name = slash == std::string::npos ? info.runtime_path
                                                   : info.runtime_path.substr(slash + 1);
        }
        info.class_name = v.get_string("class", "Texture2D");
        info.role = v.get_string("role", "direct");
        info.related_to = v.get_string("related_to");
        info.related_normalized = normalize_ue_path(info.related_to);
        info.source_converted_filename = v.get_string("source_converted_filename");
        info.sha256 = v.get_string("sha256");
        info.width = static_cast<uint32_t>(std::max(0, v.get_int("width", 0)));
        info.height = static_cast<uint32_t>(std::max(0, v.get_int("height", 0)));
        info.converted_bytes =
            static_cast<uint64_t>(std::max(0.0, v.get_number("converted_bytes", 0.0)));
        if (info.source_converted_filename.empty() && !info.ue_path.empty()) {
            warnings_.push_back("texture " + info.runtime_path +
                                ": no source_converted_filename; cannot decode");
        }
        if (!info.normalized_ue_path.empty()) {
            by_ue_path_[info.normalized_ue_path].push_back(info.runtime_path);
        }
        if (!info.related_normalized.empty()) {
            by_related_[info.related_normalized].push_back(info.runtime_path);
        }
        assets_[info.runtime_path] = info;
    }
    // Keep a deterministic ordered copy for reporting/tests.
    all_assets_.reserve(assets_.size());
    for (const auto& kv : assets_) {
        all_assets_.push_back(kv.second);
    }
    std::sort(all_assets_.begin(), all_assets_.end(),
              [](const TextureAssetInfo& a, const TextureAssetInfo& b) {
                  return a.runtime_path < b.runtime_path;
              });
    return true;
}

std::string UiAssetLibrary::select_candidate(const std::vector<std::string>& candidates,
                                             const char* preferred_role) const
{
    if (candidates.empty()) {
        return {};
    }
    // Prefer the requested role, then deterministic runtime_path order.
    std::vector<std::string> sorted = candidates;
    std::sort(sorted.begin(), sorted.end());
    for (const std::string& rp : sorted) {
        const auto it = assets_.find(rp);
        if (it != assets_.end() && preferred_role != nullptr && it->second.role == preferred_role) {
            return rp;
        }
    }
    return sorted.front();
}

AssetResolution UiAssetLibrary::resolve(const Brush& brush) const
{
    if (!brush.has_resource) {
        return AssetResolution{};
    }
    const std::string path =
        !brush.resource_ue_path.empty() ? brush.resource_ue_path : brush.resource_path;
    return resolve_resource(brush.resource_class, brush.resource_name, path);
}

AssetResolution UiAssetLibrary::resolve_resource(const std::string& resource_class,
                                                 const std::string& resource_name,
                                                 const std::string& resource_path) const
{
    AssetResolution res;
    res.requested_class = resource_class;
    res.requested_name = resource_name;
    res.requested_path = resource_path;
    res.normalized_ue_path = normalize_ue_path(resource_path);
    if (resource_class.empty() && resource_name.empty() && resource_path.empty()) {
        return res;
    }
    if (resource_class.empty() || resource_class == "Texture2D") {
        auto it = by_ue_path_.find(res.normalized_ue_path);
        if (it == by_ue_path_.end() || it->second.empty()) {
            res.kind = AssetResolutionKind::Unsupported;
            res.resolution = "unresolved_texture2d";
            res.reason = "texture_not_in_manifest";
            res.error = "Texture2D not found in assets.textures manifest: " +
                        (res.normalized_ue_path.empty() ? resource_name : res.normalized_ue_path);
            return res;
        }
        const std::string chosen = select_candidate(it->second, "direct");
        const TextureAssetInfo* info = find_runtime_path(chosen);
        res.kind = AssetResolutionKind::Texture;
        res.asset = info;
        res.runtime_path = chosen;
        res.resolved_class = "Texture2D";
        res.resolution = "texture2d_direct";
        return res;
    }
    if (resource_class == "PaperSprite") {
        auto it = by_related_.find(res.normalized_ue_path);
        if (it == by_related_.end() || it->second.empty()) {
            it = by_ue_path_.find(res.normalized_ue_path);
        }
        if (it != by_related_.end() && !it->second.empty()) {
            const std::string chosen = select_candidate(it->second, "paper_sprite_texture");
            const TextureAssetInfo* info = find_runtime_path(chosen);
            res.kind = AssetResolutionKind::Texture;
            res.asset = info;
            res.runtime_path = chosen;
            res.resolved_class = "Texture2D";
            res.resolution = "paper_sprite_related_texture";
            return res;
        }
        res.kind = AssetResolutionKind::Unsupported;
        res.resolution = "unsupported:PaperSprite";
        res.reason = unsupported_reason(resource_class);
        return res;
    }
    res.kind = AssetResolutionKind::Unsupported;
    res.resolution = "unsupported:" + resource_class;
    res.reason = unsupported_reason(resource_class);
    return res;
}

const DecodedTexture* UiAssetLibrary::load_texture_by_runtime_path(
    const std::string& runtime_path, std::string* error)
{
    const auto cached = decoded_.find(runtime_path);
    if (cached != decoded_.end()) {
        return &cached->second;
    }
    const auto err_it = decode_errors_.find(runtime_path);
    if (err_it != decode_errors_.end()) {
        if (error) {
            *error = err_it->second;
        }
        return nullptr;
    }
    const TextureAssetInfo* info = find_runtime_path(runtime_path);
    if (!info) {
        if (error) {
            *error = "texture runtime_path not in manifest: " + runtime_path;
        }
        return nullptr;
    }
    return load_texture(*info, error);
}

const DecodedTexture* UiAssetLibrary::load_texture(const TextureAssetInfo& asset,
                                                   std::string* error)
{
    const auto cached = decoded_.find(asset.runtime_path);
    if (cached != decoded_.end()) {
        return &cached->second;
    }
    const auto fail = [&](const std::string& message) -> const DecodedTexture* {
        decode_errors_[asset.runtime_path] = message;
        if (error) {
            *error = message;
        }
        return nullptr;
    };
    if (asset.source_converted_filename.empty()) {
        return fail("texture " + asset.runtime_path + ": missing source_converted_filename");
    }
    const std::string full_path = join_path(texture_root_, asset.source_converted_filename);
    std::vector<uint8_t> bytes;
    if (!read_file_bytes(full_path, &bytes) || bytes.empty()) {
        return fail("texture file missing/unreadable: " + full_path);
    }
    const std::string digest = sha256_hex(bytes.data(), bytes.size());
    if (!asset.sha256.empty() && digest != asset.sha256) {
        return fail("texture sha256 mismatch for " + asset.runtime_path + ": expected " +
                    asset.sha256 + " got " + digest);
    }
    int w = 0, h = 0, comp = 0;
    unsigned char* pixels =
        stbi_load_from_memory(bytes.data(), static_cast<int>(bytes.size()), &w, &h, &comp, 4);
    if (!pixels) {
        const char* why = stbi_failure_reason();
        return fail("texture PNG decode failed for " + asset.runtime_path + ": " +
                    (why ? why : "unknown error"));
    }
    if (w <= 0 || h <= 0 ||
        (asset.width > 0 && static_cast<uint32_t>(w) != asset.width) ||
        (asset.height > 0 && static_cast<uint32_t>(h) != asset.height)) {
        stbi_image_free(pixels);
        return fail("texture dimensions mismatch for " + asset.runtime_path + ": manifest " +
                    std::to_string(asset.width) + "x" + std::to_string(asset.height) + ", PNG " +
                    std::to_string(w) + "x" + std::to_string(h));
    }
    DecodedTexture decoded;
    decoded.runtime_path = asset.runtime_path;
    decoded.source_file = asset.source_converted_filename;
    decoded.width = static_cast<uint32_t>(w);
    decoded.height = static_cast<uint32_t>(h);
    decoded.sha256 = digest;
    decoded.hash_verified = !asset.sha256.empty();
    decoded.rgba.assign(pixels, pixels + static_cast<std::size_t>(w) * h * 4u);
    stbi_image_free(pixels);
    auto inserted = decoded_.emplace(asset.runtime_path, std::move(decoded));
    return &inserted.first->second;
}

}  // namespace dg::ui
