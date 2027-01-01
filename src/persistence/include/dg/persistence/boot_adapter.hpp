// BootFlow BootSaveStore adapter over PersistenceService (task r28).
//
// Binds g06's dg::gameplay::boot::BootFlow to the runtime persistence service
// with real save directories:
//   * load() maps SystemStore outcomes to BootSaveStatus:
//       Loaded / RecoveredFromBackup       -> Ok
//       DefaultsFileMissing                -> NotFound
//       DefaultsAfterCorruption            -> Corrupt
//       UnsupportedNewerVersion            -> Corrupt (save() then refuses to
//                                             overwrite the newer file)
//       IoFailure                          -> IoError
//     has_saved_language is true only when SystemSave has a non-empty language
//     that is canonical in the configured LanguageDefaults and
//     noLanguageSelect is false. has_played_boot_flow comes from
//     bootFlowPlayed. has_game_save is true when profile.sav(/bak) or any slot
//     file exists. (BootFlow itself ignores data on NotFound/Corrupt/IoError
//     and continues with clean defaults + save_recovered.)
//   * save() persists has_played_boot_flow / language into SystemSave (keeping
//     lastWindowTitle) and mirrors a saved language into
//     GameUserSettings.language. A has_saved_language=false update never
//     stores language_code.
#pragma once

#include <string>

#include "dg/persistence/language.hpp"
#include "dg/persistence/service.hpp"
#include "gameplay/boot_sequence.h"

namespace dg {
namespace persistence {

// Converts BootConfig.languages + default_language (the b15/b18 seam) into
// LanguageDefaults. Unknown codes are skipped; if none are recognized the
// built-in 15-culture table is used. fallback prefers config.default_language,
// then "en", then the first supported culture.
LanguageDefaults language_defaults_from_boot_config(
    const dg::gameplay::boot::BootConfig& config);

class PersistenceBootSaveStore final : public dg::gameplay::boot::BootSaveStore {
public:
    explicit PersistenceBootSaveStore(PersistenceService service);
    PersistenceBootSaveStore(PersistencePaths paths, PersistenceOptions options = {});

    dg::gameplay::boot::BootSaveLoadResult load() override;
    bool save(const dg::gameplay::boot::BootSystemData& data, std::string* error) override;

    const PersistenceService& service() const { return service_; }
    const dg::gameplay::boot::BootSaveLoadResult& last_load() const { return last_load_; }
    const std::string& last_save_detail() const { return last_save_detail_; }
    int load_calls() const { return load_calls_; }
    int save_calls() const { return save_calls_; }

private:
    PersistenceService service_;
    dg::gameplay::boot::BootSaveLoadResult last_load_;
    std::string last_save_detail_;
    int load_calls_ = 0;
    int save_calls_ = 0;
};

}  // namespace persistence
}  // namespace dg
