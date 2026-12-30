#include "ui/real/ui_texture_index.h"

#include <fstream>
#include <sstream>

#include "render/texture_decode.h"
#include "ui/runtime/ui_json.h"

namespace dg::ui::real {
namespace {

std::string ascii_lower(std::string_view text)
{
    std::string out;
    out.reserve(text.size());
    for (unsigned char c : text) {
        if (c >= 'A' && c <= 'Z') {
            out.push_back(static_cast<char>(c - 'A' + 'a'));
        } else {
            out.push_back(static_cast<char>(c));
        }
    }
    return out;
}

std::string read_file(const std::string& path)
{
    std::ifstream in(path, std::ios::binary);
    if (!in) {
        return {};
    }
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

}  // namespace

std::vector<std::string> UiTextureIndex::lookup_keys(std::string_view resource_name,
                                                     std::string_view resource_path)
{
    std::vector<std::string> keys;
    const auto push_unique = [&keys](std::string key) {
        if (key.empty()) {
            return;
        }
        for (const std::string& existing : keys) {
            if (existing == key) {
                return;
            }
        }
        keys.push_back(std::move(key));
    };

    if (!resource_name.empty()) {
        push_unique(ascii_lower(resource_name));
    }
    if (!resource_path.empty()) {
        const std::string full = ascii_lower(resource_path);
        push_unique(full);
        // UE object paths are "/Package/Asset.Asset" (optionally with a
        // ":SubObject" suffix). The asset leaf is the segment after the last
        // '/' with the ".Asset" suffix removed.
        const std::size_t slash = full.find_last_of('/');
        const std::string leaf =
            slash == std::string::npos ? full : full.substr(slash + 1);
        const std::size_t dot = leaf.find('.');
        push_unique(dot == std::string::npos ? leaf : leaf.substr(0, dot));
        push_unique(leaf);
        // Import paths in extracted layouts may omit the directory ("ui/...").
        const std::size_t slash2 = full.find_last_of('/');
        if (slash2 != std::string::npos && dot != std::string::npos) {
            push_unique(full.substr(0, slash2 + 1) + leaf.substr(0, dot));
        }
    }
    return keys;
}

bool UiTextureIndex::load_file(const std::string& path, std::string* error)
{
    const std::string text = read_file(path);
    if (text.empty()) {
        if (error != nullptr) {
            *error = "cannot read UI texture index: " + path;
        }
        return false;
    }
    return load_json(text, error);
}

bool UiTextureIndex::load_json(const std::string& json, std::string* error)
{
    JsonValue root;
    std::string parse_error;
    if (!parse_json(json, &root, &parse_error) || !root.is_object()) {
        if (error != nullptr) {
            *error = "invalid UI texture index JSON: " + parse_error;
        }
        return false;
    }
    const JsonValue* entries_value = root.find("entries");
    if (entries_value == nullptr || !entries_value->is_object()) {
        if (error != nullptr) {
            *error = "UI texture index has no \"entries\" object";
        }
        return false;
    }

    std::vector<UiTextureEntry> entries;
    std::unordered_map<std::string, std::size_t> by_key;
    std::unordered_map<std::string, std::size_t> by_runtime_path;
    entries.reserve(entries_value->object_items.size());
    for (const auto& item : entries_value->object_items) {
        const JsonValue& value = item.second;
        if (!value.is_object()) {
            continue;
        }
        UiTextureEntry entry;
        entry.name = value.get_string("name");
        entry.ue_path = value.get_string("ue_path");
        entry.runtime_path = value.get_string("runtime_path");
        entry.pack = value.get_string("pack");
        entry.pack_path = value.get_string("pack_path");
        entry.format_name = value.get_string("format");
        entry.width = static_cast<std::uint32_t>(value.get_number("width", 0.0));
        entry.height = static_cast<std::uint32_t>(value.get_number("height", 0.0));
        entry.stored_size = static_cast<std::uint64_t>(value.get_number("stored_size", 0.0));
        entry.raw_size = static_cast<std::uint64_t>(value.get_number("raw_size", 0.0));
        entry.resolved_by = value.get_string("resolved_by");
        if (!dg::render::parse_texture_format(entry.format_name, &entry.format)) {
            if (error != nullptr) {
                *error = "UI texture index entry \"" + item.first + "\" has unknown format \"" +
                         entry.format_name + "\"";
            }
            return false;
        }
        if (entry.pack_path.empty() || entry.runtime_path.empty() || entry.width == 0 ||
            entry.height == 0) {
            if (error != nullptr) {
                *error = "UI texture index entry \"" + item.first + "\" is incomplete";
            }
            return false;
        }
        const std::size_t index = entries.size();
        entries.push_back(std::move(entry));
        const UiTextureEntry& stored = entries.back();

        // Every key the generator emitted plus derived aliases (asset name,
        // UE path leaf, runtime path).
        by_key[ascii_lower(item.first)] = index;
        auto add_key = [&](const std::string& key) {
            if (!key.empty()) {
                by_key.emplace(key, index);
            }
        };
        add_key(ascii_lower(stored.name));
        add_key(ascii_lower(stored.ue_path));
        if (!stored.ue_path.empty()) {
            const std::size_t slash = stored.ue_path.find_last_of('/');
            if (slash != std::string::npos) {
                add_key(ascii_lower(stored.ue_path.substr(slash + 1)));
            }
        }
        by_runtime_path[ascii_lower(stored.runtime_path)] = index;
    }

    UiTextureIndexSummary summary;
    if (const JsonValue* s = root.find("summary"); s != nullptr && s->is_object()) {
        summary.entries = static_cast<std::uint32_t>(s->get_number("entries", 0.0));
        summary.layout_textures =
            static_cast<std::uint32_t>(s->get_number("layout_textures", 0.0));
        summary.resolved = static_cast<std::uint32_t>(s->get_number("resolved", 0.0));
        summary.unresolved = static_cast<std::uint32_t>(s->get_number("unresolved", 0.0));
    }
    if (summary.entries == 0) {
        summary.entries = static_cast<std::uint32_t>(entries.size());
    }

    entries_ = std::move(entries);
    by_key_ = std::move(by_key);
    by_runtime_path_ = std::move(by_runtime_path);
    summary_ = summary;
    loaded_ = true;
    return true;
}

const UiTextureEntry* UiTextureIndex::find(std::string_view resource_name,
                                           std::string_view resource_path) const
{
    for (const std::string& key : lookup_keys(resource_name, resource_path)) {
        const auto it = by_key_.find(key);
        if (it != by_key_.end()) {
            return &entries_[it->second];
        }
    }
    return nullptr;
}

const UiTextureEntry* UiTextureIndex::find_by_runtime_path(std::string_view runtime_path) const
{
    const auto it = by_runtime_path_.find(ascii_lower(runtime_path));
    return it == by_runtime_path_.end() ? nullptr : &entries_[it->second];
}

const UiTextureEntry* UiTextureIndex::find_by_asset_key(std::string_view key) const
{
    const auto it = by_key_.find(ascii_lower(key));
    return it == by_key_.end() ? nullptr : &entries_[it->second];
}

}  // namespace dg::ui::real
