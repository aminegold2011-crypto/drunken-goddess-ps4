// Runtime persistence paths (task r28).
//
// The runtime service resolves the per-platform application save/data root via
// dg::platform::resolveAppPaths() and maps the r04 DGRS file layout plus r28
// save slots onto it:
//
//   <root>/save/profile.sav              ProfileSave  (DGRS kind "profile")
//   <root>/save/challenge.sav            ChallengeSave (DGRS kind "challenge")
//   <root>/save/system.sav               SystemSave   (DGRS kind "system")
//   <root>/save/slots/slot_<n>.sav       SaveSlot 0..15 (DGRS kind "slot")
//   <root>/config/settings.sav           GameUserSettings (DGRS kind "settings")
//   <root>/config/achievements.sav       AchievementsSave (DGRS kind "achievements")
//   <root>/config/benchmark_in_progress.txt  reserved r04 marker (unused)
//
// Legacy d09 migration inputs (read-only sources, never created here):
//   <legacy_root>/settings.json          d09 FNV envelope, kind "settings"
//   <root>/settings.json                 fallback when legacy_root is empty
//   <legacy_root>/saves/slot_<n>.json    untyped legacy slots (not migrated)
//
// None of these functions touch the filesystem.
#pragma once

#include <string>

namespace dg {
namespace persistence {

// Runtime save slots are numbered 0..kMaxSaveSlots-1.
constexpr int kMaxSaveSlots = 16;

struct PersistencePaths {
    // Application save/data root (UTF-8, '/', no trailing slash).
    std::string root;
    // Regenerable cache root reported by platform::resolveAppPaths().
    std::string cache_root;
    // Optional legacy d09 root used as a migration source for settings.json.
    std::string legacy_root;

    // r04-reconciled DGRS layout under root.
    std::string profile_path() const;           // <root>/save/profile.sav
    std::string challenge_path() const;         // <root>/save/challenge.sav
    std::string system_path() const;            // <root>/save/system.sav
    std::string settings_path() const;          // <root>/config/settings.sav
    std::string achievements_path() const;      // <root>/config/achievements.sav
    std::string benchmark_marker_path() const;  // <root>/config/benchmark_in_progress.txt

    // Slot 0..kMaxSaveSlots-1 -> <root>/save/slots/slot_<n>.sav.
    // Out-of-range slots return an empty string.
    std::string slot_path(int slot) const;

    // Legacy d09 settings migration inputs.
    std::string legacy_settings_path() const;       // <root>/settings.json
    std::string legacy_root_settings_path() const;  // <legacy_root>/settings.json, "" if no legacy_root
    // Legacy untyped slot path: <legacy_root or root>/saves/slot_<n>.json.
    std::string legacy_slot_path(int slot) const;
};

struct PersistencePathOptions {
    // Explicit app save root; highest precedence (used by CLI --save-dir and
    // tests). Empty falls through to platform resolution.
    std::string root_override;
    // Explicit cache root; empty falls through to platform resolution.
    std::string cache_override;
    // Optional legacy d09 root for settings migration. Empty uses the compiled
    // platform default (PS4: /data/drunken-goddess-reflux; host: none).
    std::string legacy_root;
    // Directory component for per-user OS paths.
    std::string app_name = "DrunkenGoddessReflux";
    // Test/packaging injection for portable mode.
    std::string executable_dir_override;
    bool portable = false;
};

// Pure layout helper for an explicit root (normalized, no filesystem access).
PersistencePaths persistence_paths_for_root(const std::string& root,
                                            const std::string& legacy_root = {});

// Pure platform selector: true -> "/data/drunken-goddess-reflux", false -> "".
// Exposed so host tests can check the PS4 branch without a PS4 compiler.
std::string legacy_save_root_for(bool is_ps4);

// Compiled default legacy d09 save root for the current target: PS4 builds
// return "/data/drunken-goddess-reflux" (non-executable data mount proposed,
// unverified on hardware); host builds return "" so callers opt in explicitly
// (for example "dg-savedata").
std::string default_legacy_save_root();

// Resolves per-platform application paths using dg::platform::resolveAppPaths:
//   root_override > $DG_SAVE_DIR > portable <exeDir>/save > OS default
//   (Windows %LOCALAPPDATA%/<app>/save, Linux $XDG_DATA_HOME/<app>/save or
//   ~/.local/share/<app>/save, PS4 /data/<app> with the DGRS layout under
//   <root>/save and <root>/config, e.g. /data/DrunkenGoddessReflux).
// Does not create directories.
PersistencePaths resolve_persistence_paths(const PersistencePathOptions& options = {});

}  // namespace persistence
}  // namespace dg
