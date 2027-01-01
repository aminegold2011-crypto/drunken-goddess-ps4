// Wave-5 runtime adapter over the recovered BCS save/profile/settings format
// (tasks p12/p73): GVAS slots SystemData.sav / GameData.sav / ChallengeData.sav
// and the UE INI config GameUserSettings.ini. Replaces the legacy r28
// PersistenceService boot seam (save/system.sav + config/settings.sav).
//
// Recovered facts used here (docs/gameplay/save_format_host.md):
//   * BCS_SystemSaveGame only has SaveDataVersion (Int, default 0) and
//     CultureName (Str, default ""). Unknown/forward properties are preserved
//     verbatim across load -> save.  The live original writer emits
//     SaveDataVersion=1 / CultureName="en" for fresh SystemData.sav (fix10);
//     loaders accept any SaveDataVersion >= 0 with no upper bound (original
//     loader 0x142890130 has no SaveDataVersion check) and preserve the stored
//     version verbatim on re-save.  The historical host hard cap of 3 and the
//     "refuse to overwrite newer" state machine were port inventions removed
//     in fix10.
//   * Slots live as raw GVAS files directly under the save root
//     (<save_root>/SystemData.sav etc.); Settings live in
//     <config>/GameUserSettings.ini under
//     [/Script/Bacchus.BCS_GameUserSettings].
//
// Host policy mapping onto g06 BootSystemData (documented, because the
// recovered BCS_SystemSaveGame carries no boot-flow/language-selected flags):
//   has_played_boot_flow = a valid SystemData.sav exists
//   has_saved_language   = !CultureName.empty()
//   language_code        = CultureName
//   has_game_save        = a valid (tolerantly parseable) GameData.sav exists
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "dg/save/bcs_legacy_scan.hpp"
#include "dg/save/bcs_paths.hpp"
#include "dg/save/bcs_save.hpp"
#include "dg/save/bcs_settings_ini.hpp"
#include "gameplay/boot_sequence.h"

namespace dg::app {

// Builds the recovered BCS paths for the runtime CLI:
//   * save_root = --save-dir when non-empty, else the recovered host path
//     under --local-app-data (or the process default_bcs_paths() when neither
//     --save-dir nor --local-app-data is given).
//   * GameUserSettings.ini = <config-dir>/GameUserSettings.ini when
//     --config-dir is non-empty, else the recovered host INI path under
//     --local-app-data. When --save-dir is supplied without --local-app-data
//     or --config-dir, the INI defaults to <save-dir>/GameUserSettings.ini so
//     a test/CLI save root is self-contained.
dg::save::BcsPaths bcs_runtime_paths(const std::string& local_app_data,
                                     const std::string& save_dir,
                                     const std::string& config_dir);

class BcsBootSaveStore final : public dg::gameplay::boot::BootSaveStore {
 public:
  explicit BcsBootSaveStore(dg::save::BcsPaths paths);

  dg::gameplay::boot::BootSaveLoadResult load() override;
  bool save(const dg::gameplay::boot::BootSystemData& data,
            std::string* error) override;

  const dg::save::BcsPaths& paths() const { return paths_; }
  const dg::gameplay::boot::BootSaveLoadResult& last_load() const {
    return last_load_;
  }
  const std::string& last_save_detail() const { return last_save_detail_; }
  int load_calls() const { return load_calls_; }
  int save_calls() const { return save_calls_; }
  bool refuse_overwrite_newer() const { return refuse_overwrite_newer_; }
  bool system_file_present() const { return system_file_present_; }
  bool game_data_present() const { return game_data_present_; }
  bool game_data_valid() const { return game_data_valid_; }
  bool challenge_data_present() const { return challenge_data_present_; }
  int loaded_version() const { return loaded_version_; }
  std::size_t unknown_property_count() const {
    return loaded_file_.unknown_properties.size();
  }
  const std::string& last_load_error() const { return last_load_error_; }
  // Result of the once-per-process recovered legacy *.sav scan
  // (0x1461b0cf0) that load() runs before probing the BCS slots.
  const dg::save::LegacyScanResult& legacy_scan() const { return legacy_scan_; }

 private:
  dg::save::BcsPaths paths_;
  dg::gameplay::boot::BootSaveLoadResult last_load_;
  std::string last_save_detail_;
  std::string last_load_error_;
  dg::save::LegacyScanResult legacy_scan_;
  int load_calls_ = 0;
  int save_calls_ = 0;
  bool refuse_overwrite_newer_ = false;
  bool system_file_present_ = false;
  bool game_data_present_ = false;
  bool game_data_valid_ = false;
  bool challenge_data_present_ = false;
  int loaded_version_ = 0;
  bool has_loaded_file_ = false;
  dg::save::BcsSystemSaveFile loaded_file_;
};

struct BcsSettingsLoadResult {
  dg::save::BcsGameUserSettings settings;  // recovered class defaults
  bool file_found = false;
  bool parse_ok = false;     // false when missing or damaged -> defaults used
  bool recovered = false;    // true when file existed but could not be parsed
  std::string detail;
  std::vector<std::string> unknown_keys;
};

// Loads GameUserSettings.ini; missing file -> recovered class defaults,
// damaged/unreadable file -> defaults + recovered=true (next save rewrites a
// clean document).
BcsSettingsLoadResult load_bcs_settings(const std::string& ini_path);

// Applies settings to an existing INI document (preserving comments, other
// sections and unknown keys) and writes the file atomically. If the existing
// file is missing or damaged a fresh [/Script/Bacchus.BCS_GameUserSettings]
// section is created.
bool save_bcs_settings(const std::string& ini_path,
                       const dg::save::BcsGameUserSettings& settings,
                       std::string* error);

}  // namespace dg::app
