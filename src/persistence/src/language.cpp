#include "dg/persistence/language.hpp"

#include <algorithm>
#include <cctype>
#include <string>
#include <vector>

namespace dg {
namespace persistence {

namespace {

char ascii_lower(char c) {
    return (c >= 'A' && c <= 'Z') ? static_cast<char>(c - 'A' + 'a') : c;
}

bool iequals(const std::string& a, const std::string& b) {
    if (a.size() != b.size()) return false;
    for (size_t i = 0; i < a.size(); ++i) {
        if (ascii_lower(a[i]) != ascii_lower(b[i])) return false;
    }
    return true;
}

std::vector<std::string> builtin_supported() {
    std::vector<std::string> out;
    for (const char* name : dg::save::supported_culture_names()) {
        out.emplace_back(name);
    }
    return out;
}

const std::vector<std::string>& effective_supported(const LanguageDefaults& defaults) {
    if (!defaults.supported.empty()) return defaults.supported;
    static const std::vector<std::string> builtin = builtin_supported();
    return builtin;
}

bool valid_culture_token(const std::string& value) {
    if (value.empty() || value.size() > 32) return false;
    for (char c : value) {
        const unsigned char uc = static_cast<unsigned char>(c);
        if (uc <= 0x20 || uc >= 0x7F) return false;
    }
    return true;
}

// The persisted SystemSave/GameUserSettings schemas (dg_save) only accept the
// 15 culture names from DefaultGame.ini; LanguageDefaults may select, order
// or re-default within that table but cannot introduce new persisted codes.
std::string persisted_culture(const std::string& value) {
    return dg::save::canonical_culture_name(value);
}

}  // namespace

LanguageDefaults default_language_defaults() {
    LanguageDefaults defaults;
    defaults.supported = builtin_supported();
    defaults.default_culture = "en";
    return defaults;
}

LanguageDefaults default_language_defaults_with_fallback(const std::string& default_culture) {
    LanguageDefaults defaults = default_language_defaults();
    defaults.default_culture = default_culture;
    return defaults;
}

bool validate_language_defaults(const LanguageDefaults& defaults, std::string* error) {
    std::string local_error;
    if (!defaults.supported.empty()) {
        std::vector<std::string> seen;
        seen.reserve(defaults.supported.size());
        for (const std::string& tag : defaults.supported) {
            if (!valid_culture_token(tag)) {
                local_error = "supported culture '" + tag +
                              "' must be 1..32 printable non-space ASCII characters";
                break;
            }
            if (persisted_culture(tag).empty()) {
                local_error = "supported culture '" + tag +
                              "' is not one of the 15 culture names persisted by "
                              "dg_save SystemSave/GameUserSettings";
                break;
            }
            for (const std::string& prior : seen) {
                if (iequals(prior, tag)) {
                    local_error = "duplicate supported culture '" + tag + "'";
                    break;
                }
            }
            if (!local_error.empty()) break;
            seen.push_back(tag);
        }
    }
    if (local_error.empty()) {
        if (defaults.default_culture.empty()) {
            local_error = "default_culture must not be empty";
        } else if (canonical_language(defaults, defaults.default_culture).empty()) {
            local_error = "default_culture '" + defaults.default_culture +
                          "' is not in the supported culture table";
        }
    }
    if (!local_error.empty()) {
        if (error) *error = local_error;
        return false;
    }
    if (error) error->clear();
    return true;
}

std::string canonical_language(const LanguageDefaults& defaults, const std::string& value) {
    if (value.empty()) return std::string();
    const std::vector<std::string>& table = effective_supported(defaults);
    for (const std::string& tag : table) {
        if (iequals(tag, value)) {
            const std::string persisted = persisted_culture(tag);
            return persisted.empty() ? tag : persisted;
        }
    }
    return std::string();
}

std::string resolve_default_language(const LanguageDefaults& defaults,
                                     const std::string& preferred) {
    const std::string preferred_canonical = canonical_language(defaults, preferred);
    if (!preferred_canonical.empty()) return preferred_canonical;
    const std::string fallback_canonical =
        canonical_language(defaults, defaults.default_culture);
    if (!fallback_canonical.empty()) return fallback_canonical;
    const std::vector<std::string>& table = effective_supported(defaults);
    if (!table.empty()) return table.front();
    return "en";
}

LanguageSyncReport sync_language_models(dg::save::SystemSave& system,
                                        dg::save::GameUserSettings& settings,
                                        const LanguageDefaults& defaults) {
    LanguageSyncReport report;

    // 1. SystemSave owns the saved boot language.
    const std::string canonical_system = canonical_language(defaults, system.language);
    if (!system.language.empty() && canonical_system.empty()) {
        report.system_language_invalid = true;
    }
    if (canonical_system != system.language) {
        system.language = canonical_system;
        report.system_changed = true;
    }
    const bool canonical_no_language_select = system.language.empty();
    if (system.no_language_select != canonical_no_language_select) {
        system.no_language_select = canonical_no_language_select;
        report.system_changed = true;
    }

    // 2. GameUserSettings.language is a mirror (or a pre-selection preference
    //    while SystemSave has no saved language yet).
    const std::string canonical_settings = canonical_language(defaults, settings.language);
    std::string mirror = canonical_settings;
    if (mirror.empty()) {
        mirror = resolve_default_language(defaults);
        report.settings_language_invalid = true;
    }
    if (!system.language.empty()) {
        mirror = system.language;  // saved system language always wins
    }
    if (mirror != settings.language) {
        settings.language = mirror;
        report.settings_changed = true;
    }

    report.has_saved_language = !system.language.empty();
    report.active_language =
        report.has_saved_language ? system.language
                                  : resolve_default_language(defaults, settings.language);
    return report;
}

}  // namespace persistence
}  // namespace dg
