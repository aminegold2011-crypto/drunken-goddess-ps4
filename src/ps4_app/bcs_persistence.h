// PS4 runtime persistence over the recovered original BCS save format
// (task fix10): GVAS GameData.sav / SystemData.sav and GameUserSettings.ini.
//
// Replaces the legacy clean-room DGRS PersistenceService on the PS4 runtime
// path. All file locations come from the recovered dg::save::BcsPaths builder
// and all serialization uses the recovered dg_save GVAS/INI codecs:
//
//   * <save_root>/GameData.sav          BCS_SaveGame (profile + challenge +
//                                       search state; fresh writer emits
//                                       SaveDataVersion=19 as observed in the
//                                       live original captures)
//   * <save_root>/SystemData.sav        BCS_SystemSaveGame (fresh writer emits
//                                       SaveDataVersion=1 / CultureName="en")
//   * <save_root>/GameUserSettings.ini  [/Script/Bacchus.BCS_GameUserSettings]
//                                       (fresh writer emits the live original
//                                       2,232 B / 4 sections / 72 keys layout)
//
// Loader policy matches the original shipping loader: GVAS FileVersion >= 3
// and SaveDataVersion >= 0 with no upper bound, header/version/unknown fields
// preserved verbatim on re-save. Valid existing files are never rewritten by
// open(); corrupt/missing SystemData/INI are replaced with the fresh original
// layout, corrupt/missing GameData simply reports has_game_save() == false.
//
// Legacy transition (VA 0x1461b0cf0): when the active save root does not exist
// yet and the legacy root exists, top-level legacy *.sav files are copied
// (never moved or deleted) into the active root; a copy failure rolls back
// the newly created active root.
#pragma once

#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

#include "dg/save/bcs_paths.hpp"
#include "dg/save/bcs_save.hpp"
#include "dg/save/bcs_settings_ini.hpp"
#include "dg/save/gameplay.hpp"

namespace dg::ps4app {

struct BcsProfileLoadResult {
  dg::save::ProfileSave value;
  bool usable = false;
  std::string detail;
};

struct BcsChallengeLoadResult {
  dg::save::ChallengeSave value;
  bool usable = false;
  std::string detail;
};

struct BcsSettingsLoadResult {
  dg::save::BcsGameUserSettings value;
  bool usable = false;
  std::string detail;
};

class BcsPersistence {
 public:
  explicit BcsPersistence(dg::save::BcsPaths paths);

  // Explicit save_root override (RuntimeEngineConfig::save_root): keeps the
  // original PS4 layout (<root>/GameData.sav, <root>/SystemData.sav,
  // <root>/GameUserSettings.ini, legacy <root>/save). Empty override uses the
  // platform default from dg::save::default_bcs_paths().
  static dg::save::BcsPaths resolve_paths(const std::string& save_root_override = {});

  // Runs the legacy scan, loads GameData/SystemData/GameUserSettings, writes
  // fresh original-form SystemData/INI when missing or unparseable. Corrupt
  // GameData never fails open() (has_game_save() stays false). Returns false
  // with *error only when the save root cannot be prepared/written.
  bool open(std::string* error = nullptr);
  bool opened() const { return opened_; }

  const dg::save::BcsPaths& paths() const { return paths_; }
  const std::string& save_root() const { return paths_.save_root; }
  const std::string& culture_name() const { return culture_name_; }
  const std::string& legacy_scan_detail() const { return legacy_scan_detail_; }
  bool system_file_loaded() const { return has_system_file_; }
  bool game_file_loaded() const { return has_game_file_; }
  bool settings_ini_loaded() const { return has_ini_; }
  bool system_file_present() const { return system_present_; }
  bool settings_file_present() const { return ini_present_; }
  bool settings_file_recovered() const { return ini_recovered_; }
  bool has_game_save() const { return has_game_file_; }

  // Merges ProfileSave into the loaded (or fresh v19) BCS_SaveGame preserving
  // header/unknown properties/BCS-only fields, writes GameData.sav atomically
  // (skipped when bytes are unchanged) and ensures SystemData/INI exist.
  dg::save::Result<void> save_profile(const dg::save::ProfileSave& profile);
  BcsProfileLoadResult load_profile() const;

  // Challenge fields live inside BCS_SaveGame (GameData.sav).
  dg::save::Result<void> save_challenge(const dg::save::ChallengeSave& challenge);
  BcsChallengeLoadResult load_challenge() const;

  // Typed GameUserSettings.ini access (document-local update preserving all
  // other sections, comments and unknown keys).
  dg::save::Result<void> save_settings(const dg::save::BcsGameUserSettings& settings);
  BcsSettingsLoadResult load_settings() const;
  const dg::save::BcsGameUserSettings& settings() const { return settings_; }

 private:
  bool ensure_system_file(std::string* detail);
  bool ensure_settings_file(std::string* detail);
  dg::save::Result<void> write_game_file(const dg::save::BcsSaveGameFile& file,
                                         const std::string& bytes);
  void legacy_scan();

  dg::save::BcsPaths paths_;
  bool opened_ = false;
  bool has_system_file_ = false;
  bool system_present_ = false;
  dg::save::BcsSystemSaveFile system_file_;
  bool has_game_file_ = false;
  dg::save::BcsSaveGameFile game_file_;
  std::string last_game_bytes_;
  bool has_ini_ = false;
  bool ini_present_ = false;
  bool ini_recovered_ = false;
  dg::save::IniDocument ini_doc_;
  dg::save::BcsGameUserSettings settings_;
  std::string culture_name_ = dg::save::kFreshBcsSystemCulture;
  std::string legacy_scan_detail_;
};

}  // namespace dg::ps4app
