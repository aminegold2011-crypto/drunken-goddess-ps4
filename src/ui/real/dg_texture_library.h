// Real UI texture library over the converted dgpack bundles.
//
// Opens ui.dgpack + textures.dgpack and the committed
// analysis/ui/runtime/ui_texture_index.json, resolves UE widget brush
// resources to pack entries and uploads them to a RenderSink:
//   * GPU-direct native payloads (BGRA8 / BC1 / BC3 / BC7) through
//     RenderSink::create_texture when the sink supports them (d04/GNM path),
//   * or decoded straight-alpha RGBA8 for host-side inspection/tests
//     (dg::render::decode_texture_rgba8 / bcdec).
#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>

#include "ui/real/ui_texture_index.h"
#include "ui/render_sink.h"

namespace dg::assets {
class AssetPack;
}

namespace dg::ui::real {

struct DecodedTexture {
    const UiTextureEntry* entry = nullptr;
    std::uint32_t width = 0;
    std::uint32_t height = 0;
    dg::render::TextureFormat source_format = dg::render::TextureFormat::RGBA8;
    std::vector<std::uint8_t> rgba;  // width*height*4, straight alpha
};

struct TextureLibraryStats {
    std::uint32_t index_entries = 0;
    std::uint32_t ui_pack_entries = 0;
    std::uint64_t ui_pack_bytes = 0;
    std::uint32_t textures_pack_entries = 0;
    std::uint64_t textures_pack_bytes = 0;
    std::uint32_t lookups = 0;
    std::uint32_t lookup_misses = 0;
    std::uint32_t read_failures = 0;
    std::uint32_t decode_failures = 0;
    std::uint32_t upload_failures = 0;
    std::uint32_t uploads = 0;
    std::uint64_t uploaded_bytes = 0;
    std::uint32_t decoded = 0;
    std::uint64_t decoded_bytes = 0;
};

class DgTextureLibrary {
public:
    DgTextureLibrary();
    ~DgTextureLibrary();
    DgTextureLibrary(const DgTextureLibrary&) = delete;
    DgTextureLibrary& operator=(const DgTextureLibrary&) = delete;

    // Opens ui.dgpack + textures.dgpack from `pack_dir` (either
    // <pack_dir>/{ui,textures}.dgpack or the game bundle layout
    // <pack_dir>/packs/{ui,textures}.dgpack) and the texture index at
    // `index_path`. On failure fills `error` and returns false.
    bool open(const std::string& pack_dir, const std::string& index_path,
              std::string* error = nullptr);

    bool is_open() const { return open_; }
    const UiTextureIndex& index() const { return index_; }
    const TextureLibraryStats& stats() const { return stats_; }
    const std::vector<std::string>& errors() const { return errors_; }

    // Resolves a widget brush resource to its converted pack entry.
    const UiTextureEntry* find_brush(std::string_view resource_name,
                                     std::string_view resource_path);

    // Reads the native (compressed/linear) payload of an entry. `out` receives
    // exactly texture_storage_size(w, h, format) bytes (top mip only; trailing
    // mip bytes present in some pack payloads are ignored).
    bool read_payload(const UiTextureEntry& entry, std::vector<std::uint8_t>* out,
                      std::string* error = nullptr) const;

    // Decodes an entry to straight-alpha RGBA8 (cached per runtime path).
    const DecodedTexture* decode(const UiTextureEntry& entry, std::string* error = nullptr);

    // Uploads an entry to `sink` in its native format through
    // RenderSink::create_texture (cached per runtime path). Returns
    // kInvalidTexture on failure and records the reason in `error`.
    TextureId upload(RenderSink& sink, const UiTextureEntry& entry,
                     std::string* error = nullptr);

    // Drops cached texture ids (call when `sink` is replaced/destroyed).
    void clear_uploads() { uploaded_.clear(); }

private:
    struct PackHolder;

    const dg::assets::AssetPack* pack_for(const std::string& pack_name) const;
    void record_error(const std::string& message);

    UiTextureIndex index_;
    std::unique_ptr<PackHolder> ui_pack_;
    std::unique_ptr<PackHolder> textures_pack_;
    std::unordered_map<std::string, std::unique_ptr<DecodedTexture>> decoded_;
    std::unordered_map<std::string, TextureId> uploaded_;
    TextureLibraryStats stats_{};
    std::vector<std::string> errors_;
    bool open_ = false;
};

// Maps a render TextureFormat to the RenderSink pixel format enum.
TexturePixelFormat to_pixel_format(dg::render::TextureFormat format);

const char* texture_format_name(dg::render::TextureFormat format);

}  // namespace dg::ui::real
