#include "ui/real/dg_texture_library.h"

#include <algorithm>
#include <cstring>

#include "assets/dgpack.h"
#include "render/texture_decode.h"

namespace dg::ui::real {

struct DgTextureLibrary::PackHolder {
    dg::assets::AssetPack pack;
    bool open = false;
};

namespace {

std::string join_path(const std::string& dir, const char* file)
{
    if (dir.empty()) {
        return file;
    }
    const char last = dir.back();
    if (last == '/' || last == '\\') {
        return dir + file;
    }
    return dir + "/" + file;
}

}  // namespace

TexturePixelFormat to_pixel_format(dg::render::TextureFormat format)
{
    switch (format) {
    case dg::render::TextureFormat::RGBA8:
        return TexturePixelFormat::RGBA8;
    case dg::render::TextureFormat::RGB8:
        return TexturePixelFormat::RGB8;
    case dg::render::TextureFormat::BGRA8:
        return TexturePixelFormat::BGRA8;
    case dg::render::TextureFormat::R8:
        return TexturePixelFormat::R8;
    case dg::render::TextureFormat::BC1:
        return TexturePixelFormat::BC1;
    case dg::render::TextureFormat::BC3:
        return TexturePixelFormat::BC3;
    case dg::render::TextureFormat::BC7:
        return TexturePixelFormat::BC7;
    }
    return TexturePixelFormat::RGBA8;
}

const char* texture_format_name(dg::render::TextureFormat format)
{
    switch (format) {
    case dg::render::TextureFormat::RGBA8:
        return "rgba8";
    case dg::render::TextureFormat::RGB8:
        return "rgb8";
    case dg::render::TextureFormat::BGRA8:
        return "bgra8";
    case dg::render::TextureFormat::R8:
        return "r8";
    case dg::render::TextureFormat::BC1:
        return "bc1";
    case dg::render::TextureFormat::BC3:
        return "bc3";
    case dg::render::TextureFormat::BC7:
        return "bc7";
    }
    return "unknown";
}

DgTextureLibrary::DgTextureLibrary() = default;
DgTextureLibrary::~DgTextureLibrary() = default;

void DgTextureLibrary::record_error(const std::string& message)
{
    if (errors_.size() < 64) {
        errors_.push_back(message);
    }
}

const dg::assets::AssetPack* DgTextureLibrary::pack_for(const std::string& pack_name) const
{
    if (pack_name == "ui") {
        return ui_pack_ != nullptr && ui_pack_->open ? &ui_pack_->pack : nullptr;
    }
    if (pack_name == "textures") {
        return textures_pack_ != nullptr && textures_pack_->open ? &textures_pack_->pack : nullptr;
    }
    return nullptr;
}

bool DgTextureLibrary::open(const std::string& pack_dir, const std::string& index_path,
                            std::string* error)
{
    open_ = false;
    decoded_.clear();
    uploaded_.clear();
    errors_.clear();
    stats_ = TextureLibraryStats{};

    if (!index_.load_file(index_path, error)) {
        return false;
    }

    auto open_pack = [&](const char* file, std::unique_ptr<PackHolder>* holder,
                         std::string* open_error) -> bool {
        auto h = std::make_unique<PackHolder>();
        // Accept both a flat bundle directory (<dir>/ui.dgpack) and the
        // canonical game bundle layout produced by build_game_bundle.py
        // (<dir>/packs/ui.dgpack), so the demo and tests work against either.
        const std::string flat = join_path(pack_dir, file);
        const std::string nested = join_path(join_path(pack_dir, "packs"), file);
        std::string path = flat;
        dg::assets::Status status = dg::assets::AssetPack::open_file(path, h->pack);
        if (!status.ok()) {
            const std::string flat_error = status.message;
            path = nested;
            status = dg::assets::AssetPack::open_file(path, h->pack);
            if (!status.ok()) {
                if (open_error != nullptr) {
                    *open_error = "cannot open " + flat + " (" + flat_error + ") or " + nested +
                                  ": " + status.message;
                }
                return false;
            }
        }
        h->open = true;
        *holder = std::move(h);
        return true;
    };

    if (!open_pack("ui.dgpack", &ui_pack_, error)) {
        return false;
    }
    if (!open_pack("textures.dgpack", &textures_pack_, error)) {
        return false;
    }

    stats_.index_entries = static_cast<std::uint32_t>(index_.size());
    stats_.ui_pack_entries = ui_pack_->pack.header().entry_count;
    stats_.ui_pack_bytes = ui_pack_->pack.header().total_size;
    stats_.textures_pack_entries = textures_pack_->pack.header().entry_count;
    stats_.textures_pack_bytes = textures_pack_->pack.header().total_size;

    // Validate that every indexed pack entry exists in the opened packs.
    for (const UiTextureEntry& entry : index_.entries()) {
        const dg::assets::AssetPack* pack = pack_for(entry.pack);
        if (pack == nullptr || !pack->contains(entry.pack_path)) {
            record_error("index entry missing from pack: " + entry.pack + ":" + entry.pack_path);
        }
    }

    open_ = true;
    return true;
}

const UiTextureEntry* DgTextureLibrary::find_brush(std::string_view resource_name,
                                                   std::string_view resource_path)
{
    ++stats_.lookups;
    const UiTextureEntry* entry = index_.find(resource_name, resource_path);
    if (entry == nullptr) {
        ++stats_.lookup_misses;
    }
    return entry;
}

bool DgTextureLibrary::read_payload(const UiTextureEntry& entry, std::vector<std::uint8_t>* out,
                                    std::string* error) const
{
    if (out == nullptr) {
        return false;
    }
    const dg::assets::AssetPack* pack = pack_for(entry.pack);
    if (pack == nullptr) {
        if (error != nullptr) {
            *error = "pack not open: " + entry.pack;
        }
        return false;
    }
    const std::uint64_t required =
        dg::render::texture_storage_size(entry.width, entry.height, entry.format);
    if (required == 0) {
        if (error != nullptr) {
            *error = "invalid texture dimensions/format for " + entry.runtime_path;
        }
        return false;
    }
    std::vector<std::uint8_t> raw;
    const dg::assets::Status status = pack->read_path(entry.pack_path, raw);
    if (!status.ok()) {
        if (error != nullptr) {
            *error = "dgpack read failed for " + entry.pack_path + ": " + status.message;
        }
        return false;
    }
    if (raw.size() < required) {
        if (error != nullptr) {
            *error = "pack payload too small for " + entry.pack_path + " (" +
                     std::to_string(raw.size()) + " < " + std::to_string(required) + ")";
        }
        return false;
    }
    raw.resize(static_cast<std::size_t>(required));
    *out = std::move(raw);
    return true;
}

const DecodedTexture* DgTextureLibrary::decode(const UiTextureEntry& entry, std::string* error)
{
    const auto cached = decoded_.find(entry.runtime_path);
    if (cached != decoded_.end()) {
        return cached->second.get();
    }
    std::vector<std::uint8_t> payload;
    std::string local_error;
    if (!read_payload(entry, &payload, &local_error)) {
        ++stats_.read_failures;
        record_error(local_error);
        if (error != nullptr) {
            *error = local_error;
        }
        return nullptr;
    }
    auto decoded = std::make_unique<DecodedTexture>();
    decoded->entry = &entry;
    decoded->width = entry.width;
    decoded->height = entry.height;
    decoded->source_format = entry.format;
    if (!dg::render::decode_texture_rgba8(entry.format, entry.width, entry.height, payload.data(),
                                          payload.size(), &decoded->rgba, &local_error)) {
        ++stats_.decode_failures;
        record_error(local_error);
        if (error != nullptr) {
            *error = local_error;
        }
        return nullptr;
    }
    ++stats_.decoded;
    stats_.decoded_bytes += decoded->rgba.size();
    const DecodedTexture* result = decoded.get();
    decoded_.emplace(entry.runtime_path, std::move(decoded));
    return result;
}

TextureId DgTextureLibrary::upload(RenderSink& sink, const UiTextureEntry& entry,
                                   std::string* error)
{
    const auto cached = uploaded_.find(entry.runtime_path);
    if (cached != uploaded_.end()) {
        return cached->second;
    }
    std::vector<std::uint8_t> payload;
    std::string local_error;
    if (!read_payload(entry, &payload, &local_error)) {
        ++stats_.read_failures;
        record_error(local_error);
        if (error != nullptr) {
            *error = local_error;
        }
        return kInvalidTexture;
    }
    const TextureId id = sink.create_texture(entry.width, entry.height, to_pixel_format(entry.format),
                                             payload.data(), payload.size());
    if (id == kInvalidTexture) {
        ++stats_.upload_failures;
        local_error = "sink refused texture " + entry.runtime_path + " (" + entry.format_name +
                      " " + std::to_string(entry.width) + "x" + std::to_string(entry.height) + ")";
        record_error(local_error);
        if (error != nullptr) {
            *error = local_error;
        }
        return kInvalidTexture;
    }
    ++stats_.uploads;
    stats_.uploaded_bytes += payload.size();
    uploaded_.emplace(entry.runtime_path, id);
    return id;
}

}  // namespace dg::ui::real
