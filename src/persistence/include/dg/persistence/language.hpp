// Language ownership and defaults sync policy (task r28, b18 seam).
//
// Ownership model:
//   * SystemSave owns the boot-flow language state: `language` is the culture
//     the player confirmed, `no_language_select` is its inverse, and an empty
//     language means "language not chosen yet" (first-run picker is shown).
//   * GameUserSettings.language is a mirror only. When SystemSave has a saved
//     language, that language wins and the mirror is rewritten to match.
//   * When SystemSave has no saved language, the mirror is canonicalized (or
//     reset to the configured default culture) but SystemSave is NOT seeded
//     from GameUserSettings. A default mirror value must never suppress the
//     first-run language picker.
//
// b18 (boot open questions u1-u7) may confirm a different default culture or
// language table. Callers can build LanguageDefaults from BootConfig
// (persistence/boot_adapter.hpp) or supply their own table; helpers here are
// pure and deterministic.
#pragma once

#include <string>
#include <vector>

#include "dg/save/game_user_settings.hpp"
#include "dg/save/gameplay.hpp"

namespace dg {
namespace persistence {

struct LanguageDefaults {
    // Canonical culture tags. Empty means the built-in 15-culture table from
    // dg::save::supported_culture_names() (b08 DefaultGame.ini evidence).
    std::vector<std::string> supported;
    // Default/fallback culture. Must resolve within `supported` (or the
    // built-in table when `supported` is empty). Defaults to "en".
    std::string default_culture = "en";
};

// Built-in table: the 15 cultures from r04/b08, fallback "en".
LanguageDefaults default_language_defaults();

// Same as default_language_defaults() with a different fallback culture.
LanguageDefaults default_language_defaults_with_fallback(const std::string& default_culture);

// Validates a LanguageDefaults override: supported entries must be 1..32
// printable non-space ASCII characters, unique case-insensitively, and one of
// the 15 persisted culture names accepted by dg_save's SystemSave and
// GameUserSettings schemas (the table may select/order/re-default within those
// 15, e.g. b18's BootConfig languages; adding a brand-new culture requires
// extending dg_save + BootConfig first). default_culture must be non-empty and
// resolve within the table. An empty `supported` list is valid and means the
// built-in 15-culture table.
bool validate_language_defaults(const LanguageDefaults& defaults,
                                std::string* error = nullptr);

// Case-insensitive lookup against the supported table. Returns the canonical
// spelling from the table, or "" when unsupported.
std::string canonical_language(const LanguageDefaults& defaults, const std::string& value);

// Returns canonical(preferred) when supported, otherwise canonical(default
// culture), otherwise the first supported culture, otherwise "en".
std::string resolve_default_language(const LanguageDefaults& defaults,
                                     const std::string& preferred = {});

struct LanguageSyncReport {
    bool system_changed = false;      // SystemSave language/no_language_select updated
    bool settings_changed = false;    // GameUserSettings.language mirror updated
    bool system_language_invalid = false;    // unsupported system language cleared
    bool settings_language_invalid = false;  // unsupported settings language reset
    bool has_saved_language = false;  // SystemSave has a canonical saved language
    std::string active_language;      // saved language, else resolved default
};

// Pure, idempotent sync of the two models according to the ownership model
// above. A second call with the same inputs reports no changes.
LanguageSyncReport sync_language_models(dg::save::SystemSave& system,
                                        dg::save::GameUserSettings& settings,
                                        const LanguageDefaults& defaults);

}  // namespace persistence
}  // namespace dg
