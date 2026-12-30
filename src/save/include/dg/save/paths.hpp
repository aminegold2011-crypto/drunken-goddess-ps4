// Default save/settings path layouts.
//
// Two layouts are provided:
//   * legacy d09 layout (preserved for existing tests/API): settings.json and
//     saves/slot_<n>.json under "/data/drunken-goddess-reflux" on PS4 or
//     "dg-savedata" on host builds.
//   * b08-reconciled DGRS layout: save/{profile,challenge,system}.sav and
//     config/{settings,achievements}.sav + config/benchmark_in_progress.txt
//     under "/data/DrunkenGoddessReflux" on PS4 or "dg-savedata" on host
//     builds.
//
// The PS4 root is the application's persistent data directory under /data
// (platformDefaultSaveRoot("DrunkenGoddessReflux")). Storage is isolated here
// so the mount can be changed without touching the rest of the library.
#pragma once

#include <string>

namespace dg {
namespace save {

constexpr const char* kPs4LegacySaveRoot = "/data/drunken-goddess-reflux";
constexpr const char* kPs4DgrsSaveRoot = "/data/DrunkenGoddessReflux";
constexpr const char* kHostDefaultSaveRoot = "dg-savedata";

enum class SavePlatform { Host, PS4 };

struct SavePaths {
    std::string root;  // data root directory, UTF-8, no trailing slash

    // Legacy d09 layout (kept unchanged for API compatibility).
    std::string settings_path() const;
    // Slot 0..N-1 -> "<root>/saves/slot_<n>.json"; negative slot returns "".
    std::string slot_path(int slot) const;

    // b08-reconciled DGRS layout ("<root>" is "/data/DrunkenGoddessReflux" on PS4).
    std::string profile_path() const;           // <root>/save/profile.sav
    std::string challenge_path() const;         // <root>/save/challenge.sav
    std::string system_path() const;            // <root>/save/system.sav
    std::string game_settings_path() const;     // <root>/config/settings.sav
    std::string achievements_path() const;      // <root>/config/achievements.sav
    std::string benchmark_marker_path() const;  // <root>/config/benchmark_in_progress.txt
};

// Explicit platform selection helpers (testable on host without PS4 macros).
// When env_override is non-empty it replaces the platform root (trailing
// slashes are stripped).
SavePaths legacy_save_paths_for(SavePlatform platform, const std::string& env_override = {});
SavePaths dgrs_save_paths_for(SavePlatform platform, const std::string& env_override = {});

// Host builds: $DG_SAVE_DIR when set and non-empty, otherwise "dg-savedata"
// (relative to the process working directory). PS4 builds (__ORBIS__ or
// DG_PLATFORM_PS4): $DG_SAVE_DIR override, otherwise "/data/drunken-goddess-reflux".
// (Legacy d09 behavior, preserved.)
SavePaths default_save_paths();

// Same $DG_SAVE_DIR override, otherwise the DGRS root:
// "/data/DrunkenGoddessReflux" on PS4 builds and "dg-savedata" on host builds.
SavePaths default_dgrs_save_paths();

}  // namespace save
}  // namespace dg
