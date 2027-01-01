#include "dg/save/settings_store.hpp"

#include <utility>

namespace dg {
namespace save {

SettingsStore::SettingsStore(std::string path, StoreOptions options)
    : store_(make_settings_codec(), std::move(path), options) {}

SettingsLoadOutcome SettingsStore::load() const {
    SettingsLoadOutcome out;
    out.settings = default_settings();
    LoadOutcome raw = store_.load(settings_to_json(default_settings()));
    out.status = raw.status;
    out.error = raw.error;
    out.detail = raw.detail;
    out.used_defaults = raw.used_defaults;

    auto parsed = settings_from_json(raw.payload);
    if (parsed.ok()) {
        out.settings = parsed.take();
    } else {
        out.settings = default_settings();
        out.used_defaults = true;
        out.error = parsed.error().code;
        out.status = LoadStatus::DefaultsAfterCorruption;
        out.detail += "; settings decode failed: " + parsed.error().message;
    }
    return out;
}

Result<void> SettingsStore::save(const Settings& settings) const {
    return store_.save(settings_to_json(settings));
}

}  // namespace save
}  // namespace dg
