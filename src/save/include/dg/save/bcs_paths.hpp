// Real on-disk locations recovered from the shipping UE 5.8 build and host
// run captures:
//
//   Saves (Windows host):
//     %LOCALAPPDATA%/../LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK/<slot>.sav
//     (built by MySaveModule path override at VA 0x1461b1090: env
//      LOCALAPPDATA + ".." + "LocalLow" + "AllianceArts" +
//      "PUKEY_GODDESS_SHOT_TRICK" + "%s.sav"; raw GVAS, no compression)
//   Legacy save directory scanned/migrated at VA 0x1461b0cf0:
//     %LOCALAPPDATA%/../LocalLow/AllianceArts/DrunkenGoddessReflux/*.sav
//   Settings:
//     %LOCALAPPDATA%/PUKEY_GODDESS_SHOT_TRICK/Saved/Config/Windows/GameUserSettings.ini
//
// Slot strings recovered from the exe: "GameData" (BCS_PlayerProgressSubsystem
// ctor, FString at object+0x3f8), "ChallengeData" (+0x408) and "SystemData"
// (BCS_UserSettingsSubsystem / SaveGameToSlot call sites, used with
// BCS_SystemSaveGame).
//
// PS4: /data/DrunkenGoddessReflux is the proposed save root agreed with the
// persistence/PS4 squads (task p27/p65); it is host-testable but hardware
// mount verification remains console-PENDING.  The pre-BCS DGRS layout lived
// under <save_root>/save (/data/DrunkenGoddessReflux/save), so the PS4 builder
// reports that nested directory as legacy_save_root.  Legacy scan policy
// (recovered from the original at VA 0x1461b0cf0): only runs when the active
// BCS root does not exist yet and the legacy root does; top-level *.sav files
// are COPIED (never moved/deleted) into the active root; any copy failure
// rolls back by deleting the active root; legacy files are left untouched.
#pragma once

#include <string>
#include <string_view>

#include "dg/save/paths.hpp"

namespace dg {
namespace save {

constexpr const char* kBcsSlotGameData = "GameData";
constexpr const char* kBcsSlotChallengeData = "ChallengeData";
constexpr const char* kBcsSlotSystemData = "SystemData";
constexpr const char* kPs4BcsSaveRoot = "/data/DrunkenGoddessReflux";
constexpr const char* kBcsWindowsConfigSubdir = "Saved/Config/Windows";
constexpr const char* kBcsSettingsFileName = "GameUserSettings.ini";

struct BcsPaths {
    std::string save_root;                // directory holding <slot>.sav
    std::string game_user_settings_ini;   // full path of GameUserSettings.ini
    std::string legacy_save_root;         // legacy *.sav source dir (host LocalLow, PS4 <save_root>/save)
    SavePlatform platform = SavePlatform::Host;

    // Returns "" when the slot is empty or contains path separators / "..".
    std::string slot_path(std::string_view slot) const;
    std::string game_data_path() const { return slot_path(kBcsSlotGameData); }
    std::string challenge_data_path() const { return slot_path(kBcsSlotChallengeData); }
    std::string system_data_path() const { return slot_path(kBcsSlotSystemData); }
};

// Explicit host builder.  local_app_data is the %LOCALAPPDATA% value; when it
// is empty the paths fall back to relative "LocalLow/..." / "PUKEY_..." paths.
// save_override replaces the save root only; config_override replaces the
// full GameUserSettings.ini path.
BcsPaths bcs_paths_for_host(const std::string& local_app_data,
                            const std::string& save_override = {},
                            const std::string& config_override = {});

// Explicit PS4 builder; defaults to /data/DrunkenGoddessReflux.
BcsPaths bcs_paths_for_ps4(const std::string& save_override = {},
                           const std::string& config_override = {});

// Platform default: DG_SAVE_DIR overrides the save root, DG_CONFIG_DIR
// overrides the settings file.  Host reads %LOCALAPPDATA%; PS4 builds
// (__ORBIS__ or DG_PLATFORM_PS4) use /data/DrunkenGoddessReflux.
BcsPaths default_bcs_paths();

}  // namespace save
}  // namespace dg
