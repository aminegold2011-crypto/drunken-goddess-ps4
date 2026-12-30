#include "dg/persistence/boot_adapter.hpp"

#include <string>
#include <utility>

namespace dg {
namespace persistence {

namespace {

namespace boot = dg::gameplay::boot;
namespace ds = dg::save;

bool iequals(const std::string& a, const std::string& b) {
    if (a.size() != b.size()) return false;
    for (size_t i = 0; i < a.size(); ++i) {
        char ca = a[i];
        char cb = b[i];
        if (ca >= 'A' && ca <= 'Z') ca = static_cast<char>(ca - 'A' + 'a');
        if (cb >= 'A' && cb <= 'Z') cb = static_cast<char>(cb - 'A' + 'a');
        if (ca != cb) return false;
    }
    return true;
}

std::string load_failure_text(const SystemLoadResult& loaded) {
    if (!loaded.detail.empty()) return loaded.detail;
    if (loaded.error != ds::ErrorCode::Ok) {
        return ds::error_code_name(loaded.error);
    }
    return std::string();
}

}  // namespace

LanguageDefaults language_defaults_from_boot_config(const boot::BootConfig& config) {
    LanguageDefaults defaults;
    // Leave `supported` empty only when BootConfig has no recognized culture so
    // effective_supported() falls back to the built-in 15-culture table.
    for (const boot::BootLanguage& language : config.languages) {
        const std::string canonical = ds::canonical_culture_name(std::string(language.code));
        if (canonical.empty()) continue;
        bool duplicate = false;
        for (const std::string& existing : defaults.supported) {
            if (iequals(existing, canonical)) {
                duplicate = true;
                break;
            }
        }
        if (!duplicate) defaults.supported.push_back(canonical);
    }
    if (defaults.supported.empty()) {
        return default_language_defaults();
    }
    const std::string requested = ds::canonical_culture_name(config.default_language);
    bool requested_present = false;
    for (const std::string& existing : defaults.supported) {
        if (existing == requested) {
            requested_present = true;
            break;
        }
    }
    if (requested_present) {
        defaults.default_culture = requested;
        return defaults;
    }
    for (const std::string& existing : defaults.supported) {
        if (existing == "en") {
            defaults.default_culture = "en";
            return defaults;
        }
    }
    defaults.default_culture = defaults.supported.front();
    return defaults;
}

PersistenceBootSaveStore::PersistenceBootSaveStore(PersistenceService service)
    : service_(std::move(service)) {}

PersistenceBootSaveStore::PersistenceBootSaveStore(PersistencePaths paths,
                                                   PersistenceOptions options)
    : service_(std::move(paths), std::move(options)) {}

boot::BootSaveLoadResult PersistenceBootSaveStore::load() {
    ++load_calls_;
    boot::BootSaveLoadResult out;
    const SystemLoadResult loaded = service_.load_system();

    auto base_data = [this]() {
        boot::BootSystemData data;
        data.has_game_save = service_.has_game_save();
        return data;
    };

    switch (loaded.status) {
        case ds::LoadStatus::Loaded:
        case ds::LoadStatus::RecoveredFromBackup: {
            out.status = boot::BootSaveStatus::Ok;
            out.data.has_played_boot_flow = loaded.value.boot_flow_played;
            const std::string canonical =
                canonical_language(service_.options().languages, loaded.value.language);
            const bool saved = !loaded.value.no_language_select && !canonical.empty();
            out.data.has_saved_language = saved;
            out.data.language_code = saved ? canonical : std::string();
            out.data.has_game_save = service_.has_game_save();
            break;
        }
        case ds::LoadStatus::DefaultsFileMissing: {
            out.status = boot::BootSaveStatus::NotFound;
            out.data = base_data();
            break;
        }
        case ds::LoadStatus::DefaultsAfterCorruption: {
            out.status = boot::BootSaveStatus::Corrupt;
            out.data = base_data();
            out.error = load_failure_text(loaded);
            break;
        }
        case ds::LoadStatus::UnsupportedNewerVersion: {
            // BootFlow has no "newer version" status; Corrupt makes it recover
            // with defaults, while save() refuses to overwrite the newer file.
            out.status = boot::BootSaveStatus::Corrupt;
            out.data = base_data();
            out.error = "unsupported newer system save schema";
            if (!loaded.detail.empty()) out.error += ": " + loaded.detail;
            break;
        }
        case ds::LoadStatus::IoFailure: {
            out.status = boot::BootSaveStatus::IoError;
            out.data = base_data();
            out.error = load_failure_text(loaded);
            break;
        }
    }
    last_load_ = out;
    return out;
}

bool PersistenceBootSaveStore::save(const boot::BootSystemData& data, std::string* error) {
    ++save_calls_;
    BootSystemUpdate update;
    update.has_played_boot_flow = data.has_played_boot_flow;
    update.has_saved_language = data.has_saved_language;
    update.language_code = data.has_saved_language ? data.language_code : std::string();

    const BootStateSaveResult result = service_.save_boot_state(update);
    if (!result.ok) {
        last_save_detail_ = result.detail;
        if (error) {
            *error = result.detail.empty() ? std::string(ds::error_code_name(result.error))
                                           : result.detail;
        }
        return false;
    }
    last_save_detail_ = result.detail;
    if (error) error->clear();
    return true;
}

}  // namespace persistence
}  // namespace dg
