// Wave-5 recovered BCS on-disk save-slot store (p12/p73 format wired into the
// host runtime by p19; helper slice agent-52).
//
// Wraps the typed BCS codecs in dg_save for the recovered slot files under
// <save_root>/<Slot>.sav (raw GVAS, no envelope or checksum):
//
//   * SystemData.sav    -> /Script/Bacchus.BCS_SystemSaveGame
//   * GameData.sav      -> /Script/Bacchus.BCS_SaveGame
//   * ChallengeData.sav -> slot name recovered from the exe, but the save
//     class is NOT confirmed (p12-open-7).  Presence is reported; the file is
//     never decoded as a guessed class.
//
// Load classification (matches docs/gameplay/save_format_host.md):
//   * missing file                                       -> NotFound
//   * GVAS/parse/kind/validation error                   -> Corrupt
//   * ErrorCode::UnsupportedVersion or SaveDataVersion>3 -> UnsupportedNewer
//   * file exists but is unreadable / not a regular file -> IoError
//   * decoded typed file                                 -> Ok
//
// Save policy:
//   * save() refuses to overwrite a slot whose last load was UnsupportedNewer
//     (the newer bytes stay untouched);
//   * save() refuses to overwrite Corrupt bytes unless allow_replace_corrupt is
//     passed explicitly (SystemData boot recovery passes true; a damaged
//     profile is never silently replaced with defaults);
//   * the supplied typed File is serialized verbatim through the recovered
//     codec (header, leading byte and unknown/forward properties preserved),
//     so load -> save without edits is byte-exact.  New files and gameplay
//     edits should set SaveDataVersion = kCurrentBcsSaveDataVersion (see
//     make_current_system_file()/make_current_profile_file());
//   * writes are temp-file + atomic-replace and create missing parent dirs.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

#include "dg/save/bcs_paths.hpp"
#include "dg/save/bcs_save.hpp"

namespace dg {
namespace persistence {

enum class BcsSlotState {
    Ok,
    NotFound,
    Corrupt,
    UnsupportedNewer,
    IoError,
    UnresolvedClass,
};

const char* bcs_slot_state_name(BcsSlotState state);

struct BcsSlotProbe {
    BcsSlotState state = BcsSlotState::NotFound;
    std::string detail;
    std::size_t file_size = 0;
    int32_t data_version = 0;
    std::size_t unknown_property_count = 0;
    std::vector<std::string> unknown_fields;

    bool ok() const { return state == BcsSlotState::Ok; }
    bool refuses_overwrite() const {
        return state == BcsSlotState::UnsupportedNewer ||
               state == BcsSlotState::Corrupt;
    }
};

// Fresh current-version (SaveDataVersion=3) typed files carrying the shipping
// GVAS 5.8.4 header and class defaults.
dg::save::BcsSystemSaveFile make_current_system_file();
dg::save::BcsSaveGameFile make_current_profile_file();

class BcsSlotStore {
public:
    explicit BcsSlotStore(dg::save::BcsPaths paths);

    const dg::save::BcsPaths& paths() const { return paths_; }
    const std::string& system_path() const { return system_path_; }
    const std::string& profile_path() const { return profile_path_; }
    const std::string& challenge_path() const { return challenge_path_; }

    // SystemData.sav (BCS_SystemSaveGame).
    BcsSlotProbe load_system(dg::save::BcsSystemSaveFile& out);
    bool save_system(const dg::save::BcsSystemSaveFile& file, std::string* error,
                     bool allow_replace_corrupt = false);

    // GameData.sav (BCS_SaveGame).
    BcsSlotProbe load_profile(dg::save::BcsSaveGameFile& out);
    bool save_profile(const dg::save::BcsSaveGameFile& file, std::string* error,
                      bool allow_replace_corrupt = false);

    // Read-only probes (no parsing for ChallengeData; GameData/SystemData are
    // decoded through the typed codec to decide health).
    BcsSlotProbe probe_system() const;
    BcsSlotProbe probe_profile() const;
    BcsSlotProbe probe_challenge() const;

    const BcsSlotProbe& last_system() const { return last_system_; }
    const BcsSlotProbe& last_profile() const { return last_profile_; }
    bool refuse_system_newer() const { return refuse_system_newer_; }
    bool refuse_profile_newer() const { return refuse_profile_newer_; }

private:
    dg::save::BcsPaths paths_;
    std::string system_path_;
    std::string profile_path_;
    std::string challenge_path_;
    BcsSlotProbe last_system_;
    BcsSlotProbe last_profile_;
    bool refuse_system_newer_ = false;
    bool refuse_profile_newer_ = false;
};

}  // namespace persistence
}  // namespace dg
