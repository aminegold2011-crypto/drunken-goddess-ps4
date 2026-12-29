// Default save/settings path layout. PS4 root is a documented assumption to be
// confirmed on hardware / wired to platform layer d02.
#pragma once

#include <string>

namespace dg {
namespace save {

struct SavePaths {
    std::string root;  // data root directory, UTF-8, no trailing slash

    std::string settings_path() const;
    // Slot 0..N-1 -> "<root>/saves/slot_<n>.json"; negative slot returns "".
    std::string slot_path(int slot) const;
};

// Host builds: $DG_SAVE_DIR when set and non-empty, otherwise "dg-savedata"
// (relative to the process working directory). PS4 builds (__ORBIS__ or
// DG_PLATFORM_PS4): $DG_SAVE_DIR override, otherwise "/data/drunken-goddess-reflux".
SavePaths default_save_paths();

}  // namespace save
}  // namespace dg
