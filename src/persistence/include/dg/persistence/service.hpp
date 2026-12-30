// Runtime persistence service (task r28).
//
// PersistenceService is the single runtime entry point for save/profile/
// settings data on top of r04's DGRS codecs/stores (dg_save) and d02's
// per-platform application directories (dg_platform):
//
//   * typed load/save for SystemSave, ProfileSave, ChallengeSave,
//     GameUserSettings and AchievementsSave (DGRS + CRC32/SHA-256 checksums,
//     atomic temp+fsync+rename writes, .bak rotation, .corrupt quarantine,
//     backup recovery, newer-version preservation);
//   * serialized read-modify-write helpers (update_*) so concurrent service
//     instances/processes cannot lose updates;
//   * save slots 0..15 (load/create/save/update/delete/list);
//   * legacy d09 settings migration (from <root>/settings.json or an explicit
//     legacy root, plus d09 FNV envelopes found at config/settings.sav) with
//     the legacy source left byte-identical;
//   * language/defaults sync (SystemSave owns the saved boot language,
//     GameUserSettings.language mirrors it; see persistence/language.hpp);
//   * a BootFlow BootSaveStore adapter in persistence/boot_adapter.hpp.
//
// Cross-process safety: every mutating operation (and every load that might
// quarantine/recover/rewrite files) is guarded by an exclusive lock file
// "<primary>.lock" created with O_CREAT|O_EXCL / CREATE_NEW. Lock wait is
// bounded (lock_retries * lock_retry_delay_ms) and reports ErrorCode::Busy;
// abandoned locks older than lock_stale_ms can be reclaimed. Multi-file
// operations acquire their locks in sorted path order to avoid deadlocks.
// Loads against a completely absent store skip locking so a fresh root is
// never created or modified by a read.
#pragma once

#include <functional>
#include <string>
#include <vector>

#include "dg/persistence/language.hpp"
#include "dg/persistence/paths.hpp"
#include "dg/persistence/slot.hpp"
#include "dg/save/error.hpp"
#include "dg/save/game_user_settings.hpp"
#include "dg/save/gameplay.hpp"
#include "dg/save/store.hpp"

namespace dg {
namespace persistence {

struct PersistenceOptions {
    // Store framing/backup/pretty/size options applied to every DGRS store.
    dg::save::StoreOptions store;
    // Language table + default culture (b18 seam).
    LanguageDefaults languages;
    // Lock configuration. When enable_write_lock is false the service performs
    // no locking (single-writer callers only); atomic writes still apply.
    bool enable_write_lock = true;
    int lock_retries = 100;
    int lock_retry_delay_ms = 5;
    // A lock file whose modification time is older than this is considered
    // abandoned and reclaimed. <= 0 disables stale-lock reclaim.
    int lock_stale_ms = 30000;
};

// Lock file path used for a resource's primary path ("<primary>.lock").
std::string persistence_lock_path(const std::string& primary_path);

// Typed load result. `usable()` is true only when `value` came from a real,
// valid save file (primary or recovered backup) instead of defaults.
template <typename T>
struct ServiceLoadResult {
    T value{};
    dg::save::LoadStatus status = dg::save::LoadStatus::IoFailure;
    dg::save::ErrorCode error = dg::save::ErrorCode::Ok;
    std::string detail;
    bool used_defaults = true;
    // True when a legacy d09 settings file was migrated into config/settings.sav.
    bool migrated_legacy = false;

    bool usable() const {
        using dg::save::LoadStatus;
        return !used_defaults &&
               (status == LoadStatus::Loaded || status == LoadStatus::RecoveredFromBackup);
    }
};

using SystemLoadResult = ServiceLoadResult<dg::save::SystemSave>;
using ProfileLoadResult = ServiceLoadResult<dg::save::ProfileSave>;
using ChallengeLoadResult = ServiceLoadResult<dg::save::ChallengeSave>;
using SettingsLoadResult = ServiceLoadResult<dg::save::GameUserSettings>;
using AchievementsLoadResult = ServiceLoadResult<dg::save::AchievementsSave>;
using SlotLoadResult = ServiceLoadResult<SaveSlot>;

// Consistent point-in-time read of every store plus slot summaries.
struct PersistenceSnapshot {
    SystemLoadResult system;
    ProfileLoadResult profile;
    ChallengeLoadResult challenge;
    SettingsLoadResult settings;
    AchievementsLoadResult achievements;
    std::vector<SlotInfo> slots;
    bool has_game_save = false;
};

struct LanguageSyncOutcome {
    bool ok = true;
    dg::save::ErrorCode error = dg::save::ErrorCode::Ok;
    std::string detail;
    LanguageSyncReport report;
    bool system_saved = false;
    bool settings_saved = false;
};

// Boot-flow state persisted through save_boot_state() (system owns the boot
// language + played flag; settings.language mirrors a saved culture).
struct BootSystemUpdate {
    bool has_played_boot_flow = false;
    bool has_saved_language = false;
    std::string language_code;
};

struct BootStateSaveResult {
    bool ok = false;
    dg::save::ErrorCode error = dg::save::ErrorCode::Ok;
    std::string detail;
    bool settings_mirror_updated = false;
    dg::save::SystemSave system;
};

struct BootstrapResult {
    bool ok = false;
    dg::save::ErrorCode error = dg::save::ErrorCode::Ok;
    std::string detail;
    SettingsLoadResult settings;
    bool settings_created = false;
    LanguageSyncOutcome language;
};

class PersistenceService {
public:
    explicit PersistenceService(PersistencePaths paths, PersistenceOptions options = {});

    // Resolves per-platform application paths (see persistence/paths.hpp) and
    // constructs a service for them.
    static PersistenceService for_platform(const PersistencePathOptions& path_options = {},
                                           PersistenceOptions options = {});

    const PersistencePaths& paths() const { return paths_; }
    const PersistenceOptions& options() const { return options_; }

    // Creates <root>/save, <root>/save/slots and <root>/config.
    dg::save::Result<void> ensure_directories() const;

    // True when save/profile.sav (or its backup) exists or any slot primary/
    // backup exists. Used for BootSystemData.has_game_save (Title Continue).
    bool has_game_save() const;

    // ---- Typed global stores ------------------------------------------------
    SystemLoadResult load_system() const;
    dg::save::Result<void> save_system(const dg::save::SystemSave& save) const;

    ProfileLoadResult load_profile() const;
    dg::save::Result<void> save_profile(const dg::save::ProfileSave& save) const;

    ChallengeLoadResult load_challenge() const;
    dg::save::Result<void> save_challenge(const dg::save::ChallengeSave& save) const;

    SettingsLoadResult load_settings() const;
    dg::save::Result<void> save_settings(const dg::save::GameUserSettings& settings) const;

    AchievementsLoadResult load_achievements() const;
    dg::save::Result<void> save_achievements(const dg::save::AchievementsSave& save) const;

    // ---- Serialized read-modify-write helpers --------------------------------
    // Load + mutate + save while holding the resource lock. The mutator returns
    // false to abort with ValidationFailed (no write). Missing files start from
    // defaults and are created; files that failed to load for any reason other
    // than DefaultsFileMissing (corrupt, unreadable, newer schema) are refused
    // with the load's error so recovery evidence is never silently overwritten.
    dg::save::Result<void> update_system(
        const std::function<bool(dg::save::SystemSave&)>& mutator) const;
    dg::save::Result<void> update_profile(
        const std::function<bool(dg::save::ProfileSave&)>& mutator) const;
    dg::save::Result<void> update_challenge(
        const std::function<bool(dg::save::ChallengeSave&)>& mutator) const;
    dg::save::Result<void> update_settings(
        const std::function<bool(dg::save::GameUserSettings&)>& mutator) const;
    dg::save::Result<void> update_achievements(
        const std::function<bool(dg::save::AchievementsSave&)>& mutator) const;

    // ---- Save slots (0..kMaxSaveSlots-1) -------------------------------------
    // Recovery-aware load (may quarantine corrupt files / restore from backup).
    // Out-of-range slots return IoFailure + ValidationFailed and default data.
    SlotLoadResult load_slot(int slot) const;
    // Creates a new slot and fails with AlreadyExists when primary or backup
    // already exists. `initial.slot` is overridden with `slot`.
    dg::save::Result<SaveSlot> create_slot(int slot) const;
    dg::save::Result<SaveSlot> create_slot(int slot, const SaveSlot& initial) const;
    // Updates an existing slot; fails with NotFound when the slot is empty.
    dg::save::Result<void> save_slot(const SaveSlot& slot) const;
    // Locked read-modify-write of an existing slot.
    dg::save::Result<void> update_slot(
        int slot, const std::function<bool(SaveSlot&)>& mutator) const;
    // Removes primary/backup/quarantine/tmp artifacts. Fails with NotFound when
    // the slot is already empty.
    dg::save::Result<void> delete_slot(int slot) const;
    // Read-only inspection of all slots (no writes, no quarantine).
    std::vector<SlotInfo> list_slots() const;

    // ---- Language/defaults sync ----------------------------------------------
    // Validates and mirrors SystemSave language <-> GameUserSettings.language
    // (see persistence/language.hpp). With persist=true writes only files that
    // changed and are safe to write (never overwrites newer/unreadable files,
    // never creates system.sav when absent, and writes a missing settings file
    // only to store a mirror of an already-saved system language).
    LanguageSyncOutcome sync_language(bool persist = true) const;

    // Explicit language change (settings UI): validates `culture` against
    // LanguageDefaults and writes both SystemSave (language/noLanguageSelect)
    // and the GameUserSettings mirror under one lock pair.
    dg::save::Result<void> set_language(const std::string& culture) const;

    // Persists boot-flow state for the BootSaveStore adapter: updates
    // SystemSave (preserving lastWindowTitle) and, when a culture is saved,
    // best-effort mirrors it into GameUserSettings.language. Refuses to
    // overwrite a newer-schema system file. A failed settings-mirror write is
    // reported in `detail` but does not fail the system save.
    BootStateSaveResult save_boot_state(const BootSystemUpdate& update) const;

    // First-launch helper: ensures directories, migrates legacy d09 settings
    // when present, creates config/settings.sav with defaults when no settings
    // file exists, and runs sync_language(true). Never creates system.sav.
    BootstrapResult bootstrap() const;

    // Locked consistent snapshot of all stores + slots.
    PersistenceSnapshot load_all() const;

private:
    PersistencePaths paths_;
    PersistenceOptions options_;
};

}  // namespace persistence
}  // namespace dg
