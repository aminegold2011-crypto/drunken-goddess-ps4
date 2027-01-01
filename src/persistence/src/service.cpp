#include "dg/persistence/service.hpp"

#include <algorithm>
#include <cerrno>
#include <chrono>
#include <climits>
#include <cstdint>
#include <cstring>
#include <memory>
#include <string>
#include <utility>
#include <vector>

#include "dg/save/save_io.hpp"
#include "platform/paths.h"
#include "platform/timer.h"

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#else
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>
#endif

namespace dg {
namespace persistence {

namespace {

namespace ds = dg::save;

// ---------------------------------------------------------------------------
// Platform helpers (UTF-8 paths, file mtime, exclusive lock creation)
// ---------------------------------------------------------------------------

#ifdef _WIN32
bool utf8_to_wide(const std::string& s, std::wstring& out) {
    out.clear();
    if (s.empty()) return true;
    if (s.size() > static_cast<size_t>(INT_MAX)) return false;
    const int needed = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, s.data(),
                                           static_cast<int>(s.size()), nullptr, 0);
    if (needed <= 0) return false;
    out.resize(static_cast<size_t>(needed));
    const int written = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, s.data(),
                                            static_cast<int>(s.size()), &out[0], needed);
    return written == needed;
}
#endif

void remove_path(const std::string& path) {
#ifdef _WIN32
    std::wstring wide;
    if (utf8_to_wide(path, wide)) DeleteFileW(wide.c_str());
#else
    ::unlink(path.c_str());
#endif
}

bool file_mtime_ms(const std::string& path, int64_t& out_ms) {
#ifdef _WIN32
    std::wstring wide;
    if (!utf8_to_wide(path, wide)) return false;
    WIN32_FILE_ATTRIBUTE_DATA data;
    if (!GetFileAttributesExW(wide.c_str(), GetFileExInfoStandard, &data)) return false;
    ULARGE_INTEGER ticks;
    ticks.LowPart = data.ftLastWriteTime.dwLowDateTime;
    ticks.HighPart = data.ftLastWriteTime.dwHighDateTime;
    out_ms = static_cast<int64_t>(ticks.QuadPart / 10000ULL) - 11644473600000LL;
    return true;
#else
    struct stat st;
    if (::stat(path.c_str(), &st) != 0) return false;
#if defined(__linux__) || defined(__APPLE__)
    out_ms = static_cast<int64_t>(st.st_mtim.tv_sec) * 1000 +
             static_cast<int64_t>(st.st_mtim.tv_nsec) / 1000000;
#else
    out_ms = static_cast<int64_t>(st.st_mtime) * 1000;
#endif
    return true;
#endif
}

int64_t now_unix_ms() {
    using namespace std::chrono;
    return duration_cast<milliseconds>(system_clock::now().time_since_epoch()).count();
}

struct LockHandle {
    std::string path;
    bool held = false;
#ifdef _WIN32
    HANDLE handle = INVALID_HANDLE_VALUE;
#else
    int fd = -1;
#endif
    LockHandle() = default;
    LockHandle(const LockHandle&) = delete;
    LockHandle& operator=(const LockHandle&) = delete;
    ~LockHandle() { release(); }

    void release() {
        if (!held) {
            path.clear();
            return;
        }
        held = false;
#ifdef _WIN32
        if (handle != INVALID_HANDLE_VALUE) {
            CloseHandle(handle);
            handle = INVALID_HANDLE_VALUE;
        }
        std::wstring wide;
        if (!path.empty() && utf8_to_wide(path, wide)) DeleteFileW(wide.c_str());
#else
        if (fd >= 0) {
            ::close(fd);
            fd = -1;
        }
        if (!path.empty()) ::unlink(path.c_str());
#endif
        path.clear();
    }
};

enum class LockAttempt { Acquired, Exists, Error };

LockAttempt try_create_lock(const std::string& lock_path, LockHandle& out,
                            std::string& detail) {
    const std::string parent = dg::platform::pathDirname(lock_path);
    std::string dir_error;
    if (!parent.empty() && parent != "." &&
        !dg::platform::createDirectories(parent, &dir_error)) {
        detail = "failed to create lock directory " + parent + ": " + dir_error;
        return LockAttempt::Error;
    }
#ifdef _WIN32
    std::wstring wide;
    if (!utf8_to_wide(lock_path, wide)) {
        detail = "lock path is not valid UTF-8: " + lock_path;
        return LockAttempt::Error;
    }
    HANDLE handle = CreateFileW(wide.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW,
                                FILE_ATTRIBUTE_NORMAL, nullptr);
    if (handle != INVALID_HANDLE_VALUE) {
        out.path = lock_path;
        out.handle = handle;
        out.held = true;
        return LockAttempt::Acquired;
    }
    const DWORD e = GetLastError();
    // CREATE_NEW against a lock file that another thread/process is opening,
    // closing, or deleting can surface as ERROR_ACCESS_DENIED (5) or
    // ERROR_SHARING_VIOLATION (32) in addition to ERROR_FILE_EXISTS (80).
    // All of those are contention: retry instead of reporting an I/O error.
    if (e == ERROR_FILE_EXISTS || e == ERROR_ALREADY_EXISTS ||
        e == ERROR_ACCESS_DENIED || e == ERROR_SHARING_VIOLATION) {
        return LockAttempt::Exists;
    }
    detail = "CreateFileW lock failed (" + lock_path + ", Win32 error " +
             std::to_string(static_cast<unsigned long>(e)) + ")";
    return LockAttempt::Error;
#else
    const int fd = ::open(lock_path.c_str(), O_CREAT | O_EXCL | O_WRONLY, 0600);
    if (fd >= 0) {
        out.path = lock_path;
        out.fd = fd;
        out.held = true;
        return LockAttempt::Acquired;
    }
    const int e = errno;
    if (e == EEXIST) return LockAttempt::Exists;
    detail = "open lock failed (" + lock_path + "): " + std::strerror(e);
    return LockAttempt::Error;
#endif
}

struct LockGuard {
    std::vector<std::unique_ptr<LockHandle>> held;
    bool ok = true;
    ds::ErrorCode error = ds::ErrorCode::Ok;
    std::string detail;
};

LockGuard lock_resources(const std::vector<std::string>& primaries,
                         const PersistenceOptions& options) {
    LockGuard guard;
    if (!options.enable_write_lock || primaries.empty()) return guard;

    std::vector<std::string> lock_paths;
    lock_paths.reserve(primaries.size());
    for (const std::string& primary : primaries) {
        if (!primary.empty()) lock_paths.push_back(persistence_lock_path(primary));
    }
    std::sort(lock_paths.begin(), lock_paths.end());
    lock_paths.erase(std::unique(lock_paths.begin(), lock_paths.end()), lock_paths.end());

    const int retries = options.lock_retries < 0 ? 0 : options.lock_retries;
    const uint64_t delay_ms =
        options.lock_retry_delay_ms > 0 ? static_cast<uint64_t>(options.lock_retry_delay_ms)
                                        : 1ULL;

    for (const std::string& lock_path : lock_paths) {
        bool acquired = false;
        std::string last_detail = "write lock is held: " + lock_path;
        for (int attempt = 0; attempt <= retries; ++attempt) {
            auto handle = std::make_unique<LockHandle>();
            std::string detail;
            const LockAttempt result = try_create_lock(lock_path, *handle, detail);
            if (result == LockAttempt::Acquired) {
                guard.held.push_back(std::move(handle));
                acquired = true;
                break;
            }
            if (result == LockAttempt::Error) {
                guard.ok = false;
                guard.error = ds::ErrorCode::IoError;
                guard.detail = detail;
                return guard;
            }
            bool reclaimed = false;
            if (options.lock_stale_ms > 0) {
                int64_t mtime = 0;
                if (file_mtime_ms(lock_path, mtime)) {
                    const int64_t age = now_unix_ms() - mtime;
                    if (age > static_cast<int64_t>(options.lock_stale_ms)) {
                        remove_path(lock_path);
                        reclaimed = true;
                    }
                }
            }
            if (reclaimed) {
                auto retry_handle = std::make_unique<LockHandle>();
                std::string retry_detail;
                const LockAttempt retry =
                    try_create_lock(lock_path, *retry_handle, retry_detail);
                if (retry == LockAttempt::Acquired) {
                    guard.held.push_back(std::move(retry_handle));
                    acquired = true;
                    break;
                }
                if (retry == LockAttempt::Error) {
                    guard.ok = false;
                    guard.error = ds::ErrorCode::IoError;
                    guard.detail = retry_detail;
                    return guard;
                }
            }
            if (attempt < retries) dg::platform::sleepForMs(delay_ms);
        }
        if (!acquired) {
            guard.ok = false;
            guard.error = ds::ErrorCode::Busy;
            guard.detail = "timed out after " + std::to_string(retries) +
                           " retries waiting for " + last_detail;
            return guard;
        }
    }
    return guard;
}

// ---------------------------------------------------------------------------
// Store presence helpers
// ---------------------------------------------------------------------------

bool store_present(const std::string& primary) {
    return ds::path_exists(primary) || ds::path_exists(primary + ".bak");
}

bool starts_with_dgrs_magic(const std::string& bytes) {
    return bytes.size() >= 4 && bytes[0] == 'D' && bytes[1] == 'G' && bytes[2] == 'R' &&
           bytes[3] == 'S';
}

// Refuses to overwrite a primary written by a newer schema. Returns Ok when
// the primary is absent, unreadable-as-newer (delegated to the store), legacy,
// corrupt, or current-version.
ds::Result<void> refuse_newer_dgrs_primary(const std::string& primary,
                                           const ds::DgrsCodec& codec,
                                           const PersistenceOptions& options) {
    if (!ds::path_exists(primary)) return ds::Result<void>::success();
    const ds::FileReadResult raw = ds::read_file(primary, options.store.max_file_bytes);
    if (!raw.ok()) {
        if (raw.code == ds::ErrorCode::NotFound) return ds::Result<void>::success();
        return ds::Result<void>::failure(
            ds::ErrorCode::IoError,
            "cannot verify existing save before overwrite (" + primary + "): " + raw.detail);
    }
    const ds::Result<ds::Json> decoded = codec.decode(raw.bytes);
    if (!decoded.ok() && decoded.error().code == ds::ErrorCode::UnsupportedVersion) {
        return ds::Result<void>::failure(
            ds::ErrorCode::UnsupportedVersion,
            "refusing to overwrite newer-schema save (" + primary + "): " +
                decoded.error().message);
    }
    return ds::Result<void>::success();
}

std::vector<std::string> legacy_settings_candidates(const PersistencePaths& paths) {
    std::vector<std::string> out;
    const std::string root_legacy = paths.legacy_settings_path();
    if (!root_legacy.empty()) out.push_back(root_legacy);
    const std::string external = paths.legacy_root_settings_path();
    if (!external.empty() && external != root_legacy) out.push_back(external);
    return out;
}

bool settings_store_present(const PersistencePaths& paths) {
    if (store_present(paths.settings_path())) return true;
    for (const std::string& candidate : legacy_settings_candidates(paths)) {
        if (ds::path_exists(candidate)) return true;
    }
    return false;
}

// ---------------------------------------------------------------------------
// Defaults + result helpers
// ---------------------------------------------------------------------------

dg::save::GameUserSettings default_settings_model(const PersistenceOptions& options) {
    dg::save::GameUserSettings settings = dg::save::default_game_user_settings();
    settings.language = resolve_default_language(options.languages);
    return settings;
}

dg::save::GameUserSettings normalize_settings_language(
    dg::save::GameUserSettings settings, const LanguageDefaults& languages) {
    const std::string canonical = canonical_language(languages, settings.language);
    if (canonical.empty()) {
        settings.language = resolve_default_language(languages);
    } else {
        settings.language = canonical;
    }
    return settings;
}

template <typename T>
ServiceLoadResult<T> failure_load_result(T defaults, ds::ErrorCode error,
                                         const std::string& detail) {
    ServiceLoadResult<T> result;
    result.value = std::move(defaults);
    result.status = ds::LoadStatus::IoFailure;
    result.error = error;
    result.detail = detail;
    result.used_defaults = true;
    return result;
}

// ---------------------------------------------------------------------------
// Typed global store helpers (no locking; callers hold the resource lock)
// ---------------------------------------------------------------------------

SystemLoadResult load_system_unlocked(const PersistencePaths& paths,
                                      const PersistenceOptions& options) {
    const dg::save::SystemLoadOutcome outcome =
        ds::SystemStore(paths.system_path(), options.store).load();
    SystemLoadResult result;
    result.value = outcome.save;
    result.status = outcome.status;
    result.error = outcome.error;
    result.detail = outcome.detail;
    result.used_defaults = outcome.used_defaults;
    return result;
}

ds::Result<void> save_system_unlocked(const PersistencePaths& paths,
                                      const PersistenceOptions& options,
                                      const dg::save::SystemSave& save) {
    const ds::Result<void> guard =
        refuse_newer_dgrs_primary(paths.system_path(), ds::make_system_codec(), options);
    if (!guard.ok()) return guard;
    return ds::SystemStore(paths.system_path(), options.store).save(save);
}

ProfileLoadResult load_profile_unlocked(const PersistencePaths& paths,
                                        const PersistenceOptions& options) {
    const dg::save::ProfileLoadOutcome outcome =
        ds::ProfileStore(paths.profile_path(), options.store).load();
    ProfileLoadResult result;
    result.value = outcome.save;
    result.status = outcome.status;
    result.error = outcome.error;
    result.detail = outcome.detail;
    result.used_defaults = outcome.used_defaults;
    return result;
}

ds::Result<void> save_profile_unlocked(const PersistencePaths& paths,
                                       const PersistenceOptions& options,
                                       const dg::save::ProfileSave& save) {
    const ds::Result<void> guard =
        refuse_newer_dgrs_primary(paths.profile_path(), ds::make_profile_codec(), options);
    if (!guard.ok()) return guard;
    return ds::ProfileStore(paths.profile_path(), options.store).save(save);
}

ChallengeLoadResult load_challenge_unlocked(const PersistencePaths& paths,
                                            const PersistenceOptions& options) {
    const dg::save::ChallengeLoadOutcome outcome =
        ds::ChallengeStore(paths.challenge_path(), options.store).load();
    ChallengeLoadResult result;
    result.value = outcome.save;
    result.status = outcome.status;
    result.error = outcome.error;
    result.detail = outcome.detail;
    result.used_defaults = outcome.used_defaults;
    return result;
}

ds::Result<void> save_challenge_unlocked(const PersistencePaths& paths,
                                         const PersistenceOptions& options,
                                         const dg::save::ChallengeSave& save) {
    const ds::Result<void> guard =
        refuse_newer_dgrs_primary(paths.challenge_path(), ds::make_challenge_codec(), options);
    if (!guard.ok()) return guard;
    return ds::ChallengeStore(paths.challenge_path(), options.store).save(save);
}

AchievementsLoadResult load_achievements_unlocked(const PersistencePaths& paths,
                                                  const PersistenceOptions& options) {
    const dg::save::AchievementsLoadOutcome outcome =
        ds::AchievementsStore(paths.achievements_path(), options.store).load();
    AchievementsLoadResult result;
    result.value = outcome.save;
    result.status = outcome.status;
    result.error = outcome.error;
    result.detail = outcome.detail;
    result.used_defaults = outcome.used_defaults;
    return result;
}

ds::Result<void> save_achievements_unlocked(const PersistencePaths& paths,
                                            const PersistenceOptions& options,
                                            const dg::save::AchievementsSave& save) {
    const ds::Result<void> guard = refuse_newer_dgrs_primary(
        paths.achievements_path(), ds::make_achievements_codec(), options);
    if (!guard.ok()) return guard;
    return ds::AchievementsStore(paths.achievements_path(), options.store).save(save);
}

// ---------------------------------------------------------------------------
// Settings store + legacy d09 migration
// ---------------------------------------------------------------------------

SettingsLoadResult settings_defaults_result(const PersistenceOptions& options,
                                            ds::LoadStatus status, ds::ErrorCode error,
                                            const std::string& detail) {
    SettingsLoadResult result;
    result.value = default_settings_model(options);
    result.status = status;
    result.error = error;
    result.detail = detail;
    result.used_defaults = true;
    return result;
}

bool language_defaults_ok(const PersistenceOptions& options, ds::ErrorCode& error,
                          std::string& detail) {
    std::string message;
    if (!validate_language_defaults(options.languages, &message)) {
        error = ds::ErrorCode::ValidationFailed;
        detail = "invalid language defaults: " + message;
        return false;
    }
    return true;
}

SettingsLoadResult load_settings_unlocked(const PersistencePaths& paths,
                                          const PersistenceOptions& options) {
    const std::string primary = paths.settings_path();

    if (ds::path_exists(primary)) {
        bool legacy_at_primary = false;
        const ds::FileReadResult raw = ds::read_file(primary, options.store.max_file_bytes);
        if (raw.ok() && !starts_with_dgrs_magic(raw.bytes)) legacy_at_primary = true;

        const ds::GameUserSettingsStore store(primary, options.store);
        const dg::save::GameUserSettingsLoadOutcome outcome = store.load();
        SettingsLoadResult result;
        result.status = outcome.status;
        result.error = outcome.error;
        result.detail = outcome.detail;
        result.used_defaults = outcome.used_defaults;
        result.migrated_legacy = legacy_at_primary && outcome.status == ds::LoadStatus::Loaded;
        if (outcome.used_defaults) {
            result.value = default_settings_model(options);
        } else {
            result.value = outcome.settings;
        }
        return result;
    }

    // Primary missing: try legacy d09 settings sources in priority order
    // (active root first, then the compiled/explicit legacy root). An invalid
    // source is left untouched and the next candidate is tried; if every
    // present candidate fails, the first failure is reported.
    bool have_failure = false;
    SettingsLoadResult first_failure;
    for (const std::string& candidate : legacy_settings_candidates(paths)) {
        if (!ds::path_exists(candidate)) continue;

        auto note_failure = [&](ds::LoadStatus status, ds::ErrorCode code,
                                const std::string& detail) {
            if (have_failure) return;
            have_failure = true;
            first_failure = settings_defaults_result(options, status, code, detail);
        };

        const ds::FileReadResult raw = ds::read_file(candidate, options.store.max_file_bytes);
        if (!raw.ok()) {
            if (raw.code == ds::ErrorCode::NotFound) continue;
            note_failure(ds::LoadStatus::IoFailure, raw.code,
                         "legacy settings read failed (" + candidate + "): " + raw.detail);
            continue;
        }
        const ds::Result<ds::Envelope> envelope = ds::decode_envelope(raw.bytes);
        if (!envelope.ok()) {
            note_failure(ds::LoadStatus::DefaultsAfterCorruption, envelope.error().code,
                         "legacy settings at " + candidate + " is invalid: " +
                             envelope.error().message + " (source left untouched)");
            continue;
        }
        const ds::Envelope& env = envelope.value();
        if (env.kind != "settings") {
            note_failure(ds::LoadStatus::DefaultsAfterCorruption,
                         ds::ErrorCode::KindMismatch,
                         "legacy file at " + candidate + " has kind '" + env.kind +
                             "' (expected 'settings'; source left untouched)");
            continue;
        }
        if (env.version > dg::save::kGameUserSettingsSchemaVersion) {
            note_failure(ds::LoadStatus::UnsupportedNewerVersion,
                         ds::ErrorCode::UnsupportedVersion,
                         "legacy settings at " + candidate + " has envelope version " +
                             std::to_string(env.version) + " newer than supported " +
                             std::to_string(dg::save::kGameUserSettingsSchemaVersion) +
                             " (source left untouched)");
            continue;
        }

        const ds::DgrsCodec codec = ds::make_game_user_settings_codec();
        ds::Json framed = env.payload;
        framed.set("schemaVersion", env.version);
        const ds::Result<std::string> dgrs_bytes = ds::encode_dgrs(framed, false);
        if (!dgrs_bytes.ok()) {
            note_failure(ds::LoadStatus::DefaultsAfterCorruption, dgrs_bytes.error().code,
                         "legacy settings framing failed (" + candidate + "): " +
                             dgrs_bytes.error().message + " (source left untouched)");
            continue;
        }
        const ds::Result<ds::Json> migrated = codec.decode(dgrs_bytes.value());
        if (!migrated.ok()) {
            note_failure(ds::LoadStatus::DefaultsAfterCorruption, migrated.error().code,
                         "legacy settings migration failed (" + candidate + "): " +
                             migrated.error().message + " (source left untouched)");
            continue;
        }
        ds::Result<dg::save::GameUserSettings> parsed =
            ds::game_user_settings_from_json(migrated.value());
        if (!parsed.ok()) {
            note_failure(ds::LoadStatus::DefaultsAfterCorruption, parsed.error().code,
                         "legacy settings decode failed (" + candidate + "): " +
                             parsed.error().message + " (source left untouched)");
            continue;
        }
        const ds::Result<std::string> encoded = codec.encode(migrated.value(), options.store.pretty);
        if (!encoded.ok()) {
            note_failure(ds::LoadStatus::DefaultsAfterCorruption, encoded.error().code,
                         "legacy settings re-encode failed (" + candidate + "): " +
                             encoded.error().message + " (source left untouched)");
            continue;
        }

        if (options.store.enable_backup) {
            const ds::Result<void> backup =
                ds::atomic_write_file(primary + ".bak", raw.bytes);
            if (!backup.ok()) {
                note_failure(ds::LoadStatus::IoFailure, ds::ErrorCode::IoError,
                             "legacy settings backup write failed (" + candidate + " -> " +
                                 primary + ".bak): " + backup.error().message);
                continue;
            }
        }
        const ds::Result<void> written = ds::atomic_write_file(primary, encoded.value());
        if (!written.ok()) {
            note_failure(ds::LoadStatus::IoFailure, ds::ErrorCode::IoError,
                         "legacy settings migration write failed (" + candidate + " -> " +
                             primary + "): " + written.error().message);
            continue;
        }

        SettingsLoadResult result;
        result.value = parsed.value();
        result.status = ds::LoadStatus::Loaded;
        result.error = ds::ErrorCode::Ok;
        result.used_defaults = false;
        result.migrated_legacy = true;
        result.detail = "migrated legacy d09 settings from " + candidate + " (v" +
                        std::to_string(env.version) + " -> DGRS schema v" +
                        std::to_string(codec.current_version()) + ") to " + primary +
                        "; source left untouched";
        return result;
    }

    if (have_failure) return first_failure;
    return settings_defaults_result(options, ds::LoadStatus::DefaultsFileMissing,
                                    ds::ErrorCode::Ok, "settings file not found: " + primary);
}

ds::Result<void> save_settings_unlocked(const PersistencePaths& paths,
                                        const PersistenceOptions& options,
                                        const dg::save::GameUserSettings& settings) {
    const std::string primary = paths.settings_path();
    if (ds::path_exists(primary)) {
        const ds::FileReadResult raw = ds::read_file(primary, options.store.max_file_bytes);
        if (!raw.ok()) {
            return ds::Result<void>::failure(
                ds::ErrorCode::IoError,
                "cannot verify existing settings before overwrite (" + primary +
                    "): " + raw.detail);
        }
        if (starts_with_dgrs_magic(raw.bytes)) {
            const ds::Result<void> direct = refuse_newer_dgrs_primary(
                primary, ds::make_game_user_settings_codec(), options);
            if (!direct.ok()) return direct;
        } else {
            // Legacy d09 FNV envelope at the DGRS path.
            const ds::Result<ds::Envelope> legacy = ds::decode_envelope(raw.bytes);
            if (legacy.ok() && legacy.value().kind == "settings" &&
                legacy.value().version > dg::save::kGameUserSettingsSchemaVersion) {
                return ds::Result<void>::failure(
                    ds::ErrorCode::UnsupportedVersion,
                    "refusing to overwrite newer legacy settings envelope (version " +
                        std::to_string(legacy.value().version) +
                        " > " + std::to_string(dg::save::kGameUserSettingsSchemaVersion) +
                        "): " + primary);
            }
        }
    }
    const dg::save::GameUserSettings normalized =
        normalize_settings_language(settings, options.languages);
    return ds::GameUserSettingsStore(primary, options.store).save(normalized);
}

// ---------------------------------------------------------------------------
// Slot helpers (no locking)
// ---------------------------------------------------------------------------

// Slot codec bound to the expected slot index: the payload's "slot" field
// (default 0 when absent) must match, so a slot file copied over another slot
// is treated as corrupt by DgrsStore (quarantined, backup recovery attempted).
ds::DgrsCodec slot_codec_for(int expected_slot) {
    return ds::DgrsCodec("slot", kSlotSchemaVersion,
                         [expected_slot](const ds::Json& payload, std::string& error) {
                             if (!validate_save_slot_payload(payload, error)) return false;
                             int payload_slot = 0;
                             if (const ds::Json* field = payload.find("slot")) {
                                 payload_slot = static_cast<int>(field->as_int());
                             }
                             if (payload_slot != expected_slot) {
                                 error = "slot payload index " + std::to_string(payload_slot) +
                                         " does not match expected slot " +
                                         std::to_string(expected_slot);
                                 return false;
                             }
                             return true;
                         });
}

SlotLoadResult load_slot_unlocked(const PersistencePaths& paths,
                                  const PersistenceOptions& options, int slot) {
    if (slot < 0 || slot >= kMaxSaveSlots) {
        SlotLoadResult result;
        result.value = default_save_slot(0);
        result.status = ds::LoadStatus::IoFailure;
        result.error = ds::ErrorCode::ValidationFailed;
        result.detail = "slot " + std::to_string(slot) + " is out of range 0.." +
                        std::to_string(kMaxSaveSlots - 1);
        result.used_defaults = true;
        return result;
    }

    SlotLoadResult result;
    result.value = default_save_slot(slot);
    const ds::DgrsStore store(slot_codec_for(slot), paths.slot_path(slot), options.store);
    const ds::LoadOutcome raw = store.load(save_slot_to_json(result.value));
    result.status = raw.status;
    result.error = raw.error;
    result.detail = raw.detail;
    result.used_defaults = raw.used_defaults;

    ds::Result<SaveSlot> parsed = save_slot_from_json(raw.payload);
    if (!parsed.ok()) {
        result.value = default_save_slot(slot);
        result.used_defaults = true;
        result.error = parsed.error().code;
        result.status = ds::LoadStatus::DefaultsAfterCorruption;
        result.detail += "; slot payload decode failed: " + parsed.error().message;
        return result;
    }
    result.value = parsed.take();
    if (result.usable() && result.value.slot != slot) {
        const int payload_slot = result.value.slot;
        result.value = default_save_slot(slot);
        result.used_defaults = true;
        result.error = ds::ErrorCode::ValidationFailed;
        result.status = ds::LoadStatus::DefaultsAfterCorruption;
        result.detail = "slot payload index " + std::to_string(payload_slot) +
                        " does not match requested slot " + std::to_string(slot);
        return result;
    }
    if (!result.usable()) result.value.slot = slot;
    return result;
}

ds::Result<SaveSlot> create_slot_unlocked(const PersistencePaths& paths,
                                          const PersistenceOptions& options, int slot,
                                          const SaveSlot& initial) {
    if (slot < 0 || slot >= kMaxSaveSlots) {
        return ds::Result<SaveSlot>::failure(
            ds::ErrorCode::ValidationFailed,
            "slot " + std::to_string(slot) + " is out of range 0.." +
                std::to_string(kMaxSaveSlots - 1));
    }
    const std::string primary = paths.slot_path(slot);
    if (ds::path_exists(primary) || ds::path_exists(primary + ".bak")) {
        return ds::Result<SaveSlot>::failure(
            ds::ErrorCode::AlreadyExists, "slot " + std::to_string(slot) + " already exists");
    }
    SaveSlot value = initial;
    value.slot = slot;
    sanitize_save_slot(value);
    const ds::DgrsStore store(slot_codec_for(slot), primary, options.store);
    const ds::Result<void> saved = store.save(save_slot_to_json(value));
    if (!saved.ok()) return ds::Result<SaveSlot>::failure(saved.error());
    return ds::Result<SaveSlot>::success(std::move(value));
}

ds::Result<void> save_slot_unlocked(const PersistencePaths& paths,
                                    const PersistenceOptions& options,
                                    const SaveSlot& slot) {
    if (slot.slot < 0 || slot.slot >= kMaxSaveSlots) {
        return ds::Result<void>::failure(
            ds::ErrorCode::ValidationFailed,
            "slot " + std::to_string(slot.slot) + " is out of range 0.." +
                std::to_string(kMaxSaveSlots - 1));
    }
    const std::string primary = paths.slot_path(slot.slot);
    if (!ds::path_exists(primary) && !ds::path_exists(primary + ".bak")) {
        return ds::Result<void>::failure(
            ds::ErrorCode::NotFound, "slot " + std::to_string(slot.slot) + " does not exist");
    }
    const ds::Result<void> guard =
        refuse_newer_dgrs_primary(primary, make_save_slot_codec(), options);
    if (!guard.ok()) return guard;
    SaveSlot value = slot;
    sanitize_save_slot(value);
    const ds::DgrsStore store(slot_codec_for(value.slot), primary, options.store);
    return store.save(save_slot_to_json(value));
}

ds::Result<void> delete_slot_unlocked(const PersistencePaths& paths, int slot) {
    if (slot < 0 || slot >= kMaxSaveSlots) {
        return ds::Result<void>::failure(
            ds::ErrorCode::ValidationFailed,
            "slot " + std::to_string(slot) + " is out of range 0.." +
                std::to_string(kMaxSaveSlots - 1));
    }
    const std::string primary = paths.slot_path(slot);
    const std::string targets[] = {primary, primary + ".bak", primary + ".corrupt",
                                   primary + ".bak.corrupt", primary + ".tmp"};
    bool any = false;
    for (const std::string& target : targets) {
        if (!ds::path_exists(target)) continue;
        any = true;
        const ds::Result<void> removed = ds::remove_file(target);
        if (!removed.ok()) return removed;
    }
    if (!any) {
        return ds::Result<void>::failure(ds::ErrorCode::NotFound,
                                         "slot " + std::to_string(slot) + " is empty");
    }
    return ds::Result<void>::success();
}

std::vector<SlotInfo> list_slots_impl(const PersistencePaths& paths,
                                      const PersistenceOptions& options) {
    std::vector<SlotInfo> out;
    for (int slot = 0; slot < kMaxSaveSlots; ++slot) {
        const ds::DgrsCodec codec = slot_codec_for(slot);
        SlotInfo info;
        info.slot = slot;
        const std::string primary = paths.slot_path(slot);
        const std::string backup = primary + ".bak";
        std::string source = primary;
        bool from_backup = false;
        if (!ds::path_exists(primary)) {
            if (ds::path_exists(backup)) {
                source = backup;
                from_backup = true;
            } else {
                info.state = SlotState::Empty;
                out.push_back(info);
                continue;
            }
        }
        const ds::FileReadResult raw = ds::read_file(source, options.store.max_file_bytes);
        if (!raw.ok()) {
            info.state = raw.code == ds::ErrorCode::NotFound ? SlotState::Empty
                                                            : SlotState::IoError;
            info.detail = raw.detail;
            out.push_back(info);
            continue;
        }
        const ds::Result<ds::Json> decoded = codec.decode(raw.bytes);
        if (!decoded.ok()) {
            info.state = decoded.error().code == ds::ErrorCode::UnsupportedVersion
                             ? SlotState::UnsupportedVersion
                             : SlotState::Corrupt;
            info.detail = decoded.error().message;
            out.push_back(info);
            continue;
        }
        const ds::Result<SaveSlot> parsed = save_slot_from_json(decoded.value());
        if (!parsed.ok()) {
            info.state = SlotState::Corrupt;
            info.detail = "slot payload decode failed: " + parsed.error().message;
            out.push_back(info);
            continue;
        }
        if (parsed.value().slot != slot) {
            info.state = SlotState::Corrupt;
            info.detail = "slot payload index " + std::to_string(parsed.value().slot) +
                          " does not match slot " + std::to_string(slot);
            out.push_back(info);
            continue;
        }
        info.state = SlotState::Valid;
        info.summary = summarize_save_slot(parsed.value());
        if (from_backup) info.detail = "primary missing; backup present";
        out.push_back(info);
    }
    return out;
}

bool has_game_save_impl(const PersistencePaths& paths) {
    const std::string profile = paths.profile_path();
    if (store_present(profile)) return true;
    for (int slot = 0; slot < kMaxSaveSlots; ++slot) {
        const std::string slot_primary = paths.slot_path(slot);
        if (ds::path_exists(slot_primary) || ds::path_exists(slot_primary + ".bak")) {
            return true;
        }
    }
    return false;
}

// ---------------------------------------------------------------------------
// Composite operations (callers hold the necessary locks)
// ---------------------------------------------------------------------------

bool load_blocked(const ds::LoadStatus status) {
    return status == ds::LoadStatus::UnsupportedNewerVersion ||
           status == ds::LoadStatus::IoFailure;
}

ds::ErrorCode load_block_error(ds::ErrorCode error) {
    return error != ds::ErrorCode::Ok ? error : ds::ErrorCode::IoError;
}

LanguageSyncOutcome sync_language_locked(const PersistencePaths& paths,
                                         const PersistenceOptions& options, bool persist) {
    LanguageSyncOutcome out;
    if (!language_defaults_ok(options, out.error, out.detail)) {
        out.ok = false;
        return out;
    }
    const SettingsLoadResult settings = load_settings_unlocked(paths, options);
    const SystemLoadResult system = load_system_unlocked(paths, options);
    if (load_blocked(system.status)) {
        out.ok = false;
        out.error = load_block_error(system.error);
        out.detail = "system load failed: " + system.detail;
        return out;
    }
    if (load_blocked(settings.status)) {
        out.ok = false;
        out.error = load_block_error(settings.error);
        out.detail = "settings load failed: " + settings.detail;
        return out;
    }
    dg::save::SystemSave sys = system.value;
    dg::save::GameUserSettings set = settings.value;
    out.report = sync_language_models(sys, set, options.languages);
    out.ok = true;
    out.detail = "language state already consistent";

    const bool system_writable = out.report.system_changed && system.usable();
    const bool settings_writable =
        out.report.settings_changed &&
        (settings.usable() || settings.status == ds::LoadStatus::DefaultsFileMissing);
    if (out.report.system_changed && !system_writable) {
        out.detail = "system language change not persisted: " + system.detail;
    }
    if (out.report.settings_changed && !settings_writable) {
        out.detail = "settings mirror change not persisted: " + settings.detail;
    }
    if (!persist) {
        if (out.report.system_changed || out.report.settings_changed) {
            out.detail = "dry run (persist=false): changes not written";
        }
        return out;
    }

    if (system_writable) {
        const ds::Result<void> saved = save_system_unlocked(paths, options, sys);
        if (!saved.ok()) {
            out.ok = false;
            out.error = saved.error().code;
            out.detail = "system save failed: " + saved.error().message;
            return out;
        }
        out.system_saved = true;
        out.detail = "system save written";
    }
    if (settings_writable) {
        const ds::Result<void> saved = save_settings_unlocked(paths, options, set);
        if (!saved.ok()) {
            out.ok = false;
            out.error = saved.error().code;
            out.detail = "settings save failed: " + saved.error().message;
            return out;
        }
        out.settings_saved = true;
        out.detail = "settings mirror written";
    }
    return out;
}

PersistenceSnapshot snapshot_unlocked(const PersistencePaths& paths,
                                      const PersistenceOptions& options) {
    PersistenceSnapshot snapshot;
    snapshot.system = load_system_unlocked(paths, options);
    snapshot.profile = load_profile_unlocked(paths, options);
    snapshot.challenge = load_challenge_unlocked(paths, options);
    snapshot.settings = load_settings_unlocked(paths, options);
    snapshot.achievements = load_achievements_unlocked(paths, options);
    snapshot.slots = list_slots_impl(paths, options);
    snapshot.has_game_save = has_game_save_impl(paths);
    return snapshot;
}

template <typename T, typename LoadFn, typename SaveFn>
ds::Result<void> update_typed(const PersistenceOptions& options,
                              const std::vector<std::string>& lock_targets, LoadFn load,
                              SaveFn save, const std::function<bool(T&)>& mutator,
                              const char* what) {
    if (!mutator) {
        return ds::Result<void>::failure(ds::ErrorCode::ValidationFailed,
                                         std::string(what) + " update mutator is empty");
    }
    LockGuard lock = lock_resources(lock_targets, options);
    if (!lock.ok) return ds::Result<void>::failure(lock.error, lock.detail);

    const ServiceLoadResult<T> loaded = load();
    if (!(loaded.usable() || loaded.status == ds::LoadStatus::DefaultsFileMissing)) {
        return ds::Result<void>::failure(
            load_block_error(loaded.error),
            std::string("cannot update ") + what + ": " + loaded.detail);
    }
    T value = loaded.value;
    if (!mutator(value)) {
        return ds::Result<void>::failure(
            ds::ErrorCode::ValidationFailed,
            std::string(what) + " update mutator rejected the change");
    }
    return save(value);
}

}  // namespace

// ---------------------------------------------------------------------------
// Public API
// ---------------------------------------------------------------------------

std::string persistence_lock_path(const std::string& primary_path) {
    return primary_path + ".lock";
}

PersistenceService::PersistenceService(PersistencePaths paths, PersistenceOptions options)
    : paths_(std::move(paths)), options_(std::move(options)) {}

PersistenceService PersistenceService::for_platform(const PersistencePathOptions& path_options,
                                                    PersistenceOptions options) {
    return PersistenceService(resolve_persistence_paths(path_options), std::move(options));
}

ds::Result<void> PersistenceService::ensure_directories() const {
    std::string error;
    const std::string slots_dir = dg::platform::pathJoin(paths_.root, "save/slots");
    if (!dg::platform::createDirectories(slots_dir, &error)) {
        return ds::Result<void>::failure(
            ds::ErrorCode::IoError, "failed to create directory " + slots_dir + ": " + error);
    }
    const std::string config_dir = dg::platform::pathJoin(paths_.root, "config");
    if (!dg::platform::createDirectories(config_dir, &error)) {
        return ds::Result<void>::failure(
            ds::ErrorCode::IoError, "failed to create directory " + config_dir + ": " + error);
    }
    return ds::Result<void>::success();
}

bool PersistenceService::has_game_save() const { return has_game_save_impl(paths_); }

SystemLoadResult PersistenceService::load_system() const {
    const std::string primary = paths_.system_path();
    if (!store_present(primary)) return load_system_unlocked(paths_, options_);
    LockGuard lock = lock_resources({primary}, options_);
    if (!lock.ok) {
        return failure_load_result(dg::save::default_system_save(), lock.error, lock.detail);
    }
    return load_system_unlocked(paths_, options_);
}

ds::Result<void> PersistenceService::save_system(const dg::save::SystemSave& save) const {
    LockGuard lock = lock_resources({paths_.system_path()}, options_);
    if (!lock.ok) return ds::Result<void>::failure(lock.error, lock.detail);
    return save_system_unlocked(paths_, options_, save);
}

ProfileLoadResult PersistenceService::load_profile() const {
    const std::string primary = paths_.profile_path();
    if (!store_present(primary)) return load_profile_unlocked(paths_, options_);
    LockGuard lock = lock_resources({primary}, options_);
    if (!lock.ok) {
        return failure_load_result(dg::save::default_profile_save(), lock.error, lock.detail);
    }
    return load_profile_unlocked(paths_, options_);
}

ds::Result<void> PersistenceService::save_profile(const dg::save::ProfileSave& save) const {
    LockGuard lock = lock_resources({paths_.profile_path()}, options_);
    if (!lock.ok) return ds::Result<void>::failure(lock.error, lock.detail);
    return save_profile_unlocked(paths_, options_, save);
}

ChallengeLoadResult PersistenceService::load_challenge() const {
    const std::string primary = paths_.challenge_path();
    if (!store_present(primary)) return load_challenge_unlocked(paths_, options_);
    LockGuard lock = lock_resources({primary}, options_);
    if (!lock.ok) {
        return failure_load_result(dg::save::default_challenge_save(), lock.error, lock.detail);
    }
    return load_challenge_unlocked(paths_, options_);
}

ds::Result<void> PersistenceService::save_challenge(
    const dg::save::ChallengeSave& save) const {
    LockGuard lock = lock_resources({paths_.challenge_path()}, options_);
    if (!lock.ok) return ds::Result<void>::failure(lock.error, lock.detail);
    return save_challenge_unlocked(paths_, options_, save);
}

SettingsLoadResult PersistenceService::load_settings() const {
    if (!settings_store_present(paths_)) return load_settings_unlocked(paths_, options_);
    LockGuard lock = lock_resources({paths_.settings_path()}, options_);
    if (!lock.ok) {
        return failure_load_result(default_settings_model(options_), lock.error, lock.detail);
    }
    return load_settings_unlocked(paths_, options_);
}

ds::Result<void> PersistenceService::save_settings(
    const dg::save::GameUserSettings& settings) const {
    LockGuard lock = lock_resources({paths_.settings_path()}, options_);
    if (!lock.ok) return ds::Result<void>::failure(lock.error, lock.detail);
    return save_settings_unlocked(paths_, options_, settings);
}

AchievementsLoadResult PersistenceService::load_achievements() const {
    const std::string primary = paths_.achievements_path();
    if (!store_present(primary)) return load_achievements_unlocked(paths_, options_);
    LockGuard lock = lock_resources({primary}, options_);
    if (!lock.ok) {
        return failure_load_result(dg::save::default_achievements_save(), lock.error,
                                   lock.detail);
    }
    return load_achievements_unlocked(paths_, options_);
}

ds::Result<void> PersistenceService::save_achievements(
    const dg::save::AchievementsSave& save) const {
    LockGuard lock = lock_resources({paths_.achievements_path()}, options_);
    if (!lock.ok) return ds::Result<void>::failure(lock.error, lock.detail);
    return save_achievements_unlocked(paths_, options_, save);
}

ds::Result<void> PersistenceService::update_system(
    const std::function<bool(dg::save::SystemSave&)>& mutator) const {
    return update_typed<dg::save::SystemSave>(
        options_, {paths_.system_path()},
        [this]() { return load_system_unlocked(paths_, options_); },
        [this](const dg::save::SystemSave& value) {
            return save_system_unlocked(paths_, options_, value);
        },
        mutator, "system");
}

ds::Result<void> PersistenceService::update_profile(
    const std::function<bool(dg::save::ProfileSave&)>& mutator) const {
    return update_typed<dg::save::ProfileSave>(
        options_, {paths_.profile_path()},
        [this]() { return load_profile_unlocked(paths_, options_); },
        [this](const dg::save::ProfileSave& value) {
            return save_profile_unlocked(paths_, options_, value);
        },
        mutator, "profile");
}

ds::Result<void> PersistenceService::update_challenge(
    const std::function<bool(dg::save::ChallengeSave&)>& mutator) const {
    return update_typed<dg::save::ChallengeSave>(
        options_, {paths_.challenge_path()},
        [this]() { return load_challenge_unlocked(paths_, options_); },
        [this](const dg::save::ChallengeSave& value) {
            return save_challenge_unlocked(paths_, options_, value);
        },
        mutator, "challenge");
}

ds::Result<void> PersistenceService::update_settings(
    const std::function<bool(dg::save::GameUserSettings&)>& mutator) const {
    return update_typed<dg::save::GameUserSettings>(
        options_, {paths_.settings_path()},
        [this]() { return load_settings_unlocked(paths_, options_); },
        [this](const dg::save::GameUserSettings& value) {
            return save_settings_unlocked(paths_, options_, value);
        },
        mutator, "settings");
}

ds::Result<void> PersistenceService::update_achievements(
    const std::function<bool(dg::save::AchievementsSave&)>& mutator) const {
    return update_typed<dg::save::AchievementsSave>(
        options_, {paths_.achievements_path()},
        [this]() { return load_achievements_unlocked(paths_, options_); },
        [this](const dg::save::AchievementsSave& value) {
            return save_achievements_unlocked(paths_, options_, value);
        },
        mutator, "achievements");
}

SlotLoadResult PersistenceService::load_slot(int slot) const {
    if (slot < 0 || slot >= kMaxSaveSlots) return load_slot_unlocked(paths_, options_, slot);
    const std::string primary = paths_.slot_path(slot);
    if (!store_present(primary)) return load_slot_unlocked(paths_, options_, slot);
    LockGuard lock = lock_resources({primary}, options_);
    if (!lock.ok) {
        return failure_load_result(default_save_slot(slot), lock.error, lock.detail);
    }
    return load_slot_unlocked(paths_, options_, slot);
}

ds::Result<SaveSlot> PersistenceService::create_slot(int slot) const {
    return create_slot(slot, default_save_slot(slot));
}

ds::Result<SaveSlot> PersistenceService::create_slot(int slot, const SaveSlot& initial) const {
    if (slot < 0 || slot >= kMaxSaveSlots) {
        return ds::Result<SaveSlot>::failure(
            ds::ErrorCode::ValidationFailed,
            "slot " + std::to_string(slot) + " is out of range 0.." +
                std::to_string(kMaxSaveSlots - 1));
    }
    LockGuard lock = lock_resources({paths_.slot_path(slot)}, options_);
    if (!lock.ok) return ds::Result<SaveSlot>::failure(lock.error, lock.detail);
    return create_slot_unlocked(paths_, options_, slot, initial);
}

ds::Result<void> PersistenceService::save_slot(const SaveSlot& slot) const {
    if (slot.slot < 0 || slot.slot >= kMaxSaveSlots) {
        return ds::Result<void>::failure(
            ds::ErrorCode::ValidationFailed,
            "slot " + std::to_string(slot.slot) + " is out of range 0.." +
                std::to_string(kMaxSaveSlots - 1));
    }
    LockGuard lock = lock_resources({paths_.slot_path(slot.slot)}, options_);
    if (!lock.ok) return ds::Result<void>::failure(lock.error, lock.detail);
    return save_slot_unlocked(paths_, options_, slot);
}

ds::Result<void> PersistenceService::update_slot(
    int slot, const std::function<bool(SaveSlot&)>& mutator) const {
    if (slot < 0 || slot >= kMaxSaveSlots) {
        return ds::Result<void>::failure(
            ds::ErrorCode::ValidationFailed,
            "slot " + std::to_string(slot) + " is out of range 0.." +
                std::to_string(kMaxSaveSlots - 1));
    }
    if (!mutator) {
        return ds::Result<void>::failure(ds::ErrorCode::ValidationFailed,
                                         "slot update mutator is empty");
    }
    LockGuard lock = lock_resources({paths_.slot_path(slot)}, options_);
    if (!lock.ok) return ds::Result<void>::failure(lock.error, lock.detail);
    const SlotLoadResult loaded = load_slot_unlocked(paths_, options_, slot);
    if (loaded.status == ds::LoadStatus::DefaultsFileMissing) {
        return ds::Result<void>::failure(ds::ErrorCode::NotFound,
                                         "slot " + std::to_string(slot) + " does not exist");
    }
    if (!loaded.usable()) {
        return ds::Result<void>::failure(
            load_block_error(loaded.error),
            "cannot update slot " + std::to_string(slot) + ": " + loaded.detail);
    }
    SaveSlot value = loaded.value;
    if (!mutator(value)) {
        return ds::Result<void>::failure(ds::ErrorCode::ValidationFailed,
                                         "slot update mutator rejected the change");
    }
    value.slot = slot;
    sanitize_save_slot(value);
    const ds::DgrsStore store(slot_codec_for(slot), paths_.slot_path(slot), options_.store);
    return store.save(save_slot_to_json(value));
}

ds::Result<void> PersistenceService::delete_slot(int slot) const {
    if (slot < 0 || slot >= kMaxSaveSlots) {
        return ds::Result<void>::failure(
            ds::ErrorCode::ValidationFailed,
            "slot " + std::to_string(slot) + " is out of range 0.." +
                std::to_string(kMaxSaveSlots - 1));
    }
    LockGuard lock = lock_resources({paths_.slot_path(slot)}, options_);
    if (!lock.ok) return ds::Result<void>::failure(lock.error, lock.detail);
    return delete_slot_unlocked(paths_, slot);
}

std::vector<SlotInfo> PersistenceService::list_slots() const {
    return list_slots_impl(paths_, options_);
}

LanguageSyncOutcome PersistenceService::sync_language(bool persist) const {
    const bool any = settings_store_present(paths_) || store_present(paths_.system_path());
    if (!any) return sync_language_locked(paths_, options_, persist);
    LockGuard lock =
        lock_resources({paths_.settings_path(), paths_.system_path()}, options_);
    if (!lock.ok) {
        LanguageSyncOutcome out;
        out.ok = false;
        out.error = lock.error;
        out.detail = lock.detail;
        return out;
    }
    return sync_language_locked(paths_, options_, persist);
}

ds::Result<void> PersistenceService::set_language(const std::string& culture) const {
    ds::ErrorCode config_error = ds::ErrorCode::Ok;
    std::string config_detail;
    if (!language_defaults_ok(options_, config_error, config_detail)) {
        return ds::Result<void>::failure(config_error, config_detail);
    }
    const std::string canonical = canonical_language(options_.languages, culture);
    if (canonical.empty()) {
        return ds::Result<void>::failure(ds::ErrorCode::ValidationFailed,
                                         "unsupported language culture '" + culture + "'");
    }
    LockGuard lock =
        lock_resources({paths_.settings_path(), paths_.system_path()}, options_);
    if (!lock.ok) return ds::Result<void>::failure(lock.error, lock.detail);

    const SettingsLoadResult settings = load_settings_unlocked(paths_, options_);
    const SystemLoadResult system = load_system_unlocked(paths_, options_);
    if (load_blocked(settings.status)) {
        return ds::Result<void>::failure(load_block_error(settings.error),
                                         "settings load failed: " + settings.detail);
    }
    if (load_blocked(system.status)) {
        return ds::Result<void>::failure(load_block_error(system.error),
                                         "system load failed: " + system.detail);
    }
    dg::save::SystemSave sys = system.value;
    dg::save::GameUserSettings set = settings.value;
    sys.language = canonical;
    sys.no_language_select = false;
    sync_language_models(sys, set, options_.languages);
    const ds::Result<void> saved_system = save_system_unlocked(paths_, options_, sys);
    if (!saved_system.ok()) return saved_system;
    const ds::Result<void> saved_settings = save_settings_unlocked(paths_, options_, set);
    if (!saved_settings.ok()) {
        return ds::Result<void>::failure(
            saved_settings.error().code,
            "system language saved; settings mirror save failed: " +
                saved_settings.error().message);
    }
    return ds::Result<void>::success();
}

BootStateSaveResult PersistenceService::save_boot_state(const BootSystemUpdate& update) const {
    BootStateSaveResult out;
    if (!language_defaults_ok(options_, out.error, out.detail)) {
        out.ok = false;
        return out;
    }
    std::string language;
    if (update.has_saved_language) {
        language = canonical_language(options_.languages, update.language_code);
        if (language.empty()) {
            out.ok = false;
            out.error = ds::ErrorCode::ValidationFailed;
            out.detail = "unsupported language code '" + update.language_code + "'";
            return out;
        }
    }
    LockGuard lock =
        lock_resources({paths_.settings_path(), paths_.system_path()}, options_);
    if (!lock.ok) {
        out.ok = false;
        out.error = lock.error;
        out.detail = lock.detail;
        return out;
    }
    const SystemLoadResult current = load_system_unlocked(paths_, options_);
    if (current.status == ds::LoadStatus::UnsupportedNewerVersion) {
        out.ok = false;
        out.error = ds::ErrorCode::UnsupportedVersion;
        out.detail = "refusing to overwrite newer system save: " + current.detail;
        return out;
    }
    if (current.status == ds::LoadStatus::IoFailure) {
        out.ok = false;
        out.error = load_block_error(current.error);
        out.detail = "system load failed: " + current.detail;
        return out;
    }
    dg::save::SystemSave sys = current.value;
    sys.boot_flow_played = update.has_played_boot_flow;
    sys.language = language;
    sys.no_language_select = language.empty();
    const ds::Result<void> saved = save_system_unlocked(paths_, options_, sys);
    if (!saved.ok()) {
        out.ok = false;
        out.error = saved.error().code;
        out.detail = "system save failed: " + saved.error().message;
        return out;
    }
    dg::save::SystemSave stored = sys;
    dg::save::sanitize_system_save(stored);
    out.system = stored;
    out.ok = true;
    out.detail = "system save written";

    if (!language.empty()) {
        const SettingsLoadResult settings = load_settings_unlocked(paths_, options_);
        const bool settings_writable =
            settings.usable() || settings.status == ds::LoadStatus::DefaultsFileMissing;
        if (!settings_writable) {
            out.detail =
                "system save written; settings mirror skipped: " + settings.detail;
            return out;
        }
        dg::save::GameUserSettings set = settings.value;
        if (set.language != language) {
            set.language = language;
            const ds::Result<void> mirror = save_settings_unlocked(paths_, options_, set);
            if (!mirror.ok()) {
                out.detail = "system save written; settings mirror save failed: " +
                             mirror.error().message;
            } else {
                out.settings_mirror_updated = true;
            }
        }
    }
    return out;
}

BootstrapResult PersistenceService::bootstrap() const {
    BootstrapResult out;
    if (!language_defaults_ok(options_, out.error, out.detail)) {
        out.ok = false;
        return out;
    }
    const ds::Result<void> dirs = ensure_directories();
    if (!dirs.ok()) {
        out.ok = false;
        out.error = dirs.error().code;
        out.detail = dirs.error().message;
        return out;
    }
    LockGuard lock =
        lock_resources({paths_.settings_path(), paths_.system_path()}, options_);
    if (!lock.ok) {
        out.ok = false;
        out.error = lock.error;
        out.detail = lock.detail;
        return out;
    }

    SettingsLoadResult settings = load_settings_unlocked(paths_, options_);
    if (load_blocked(settings.status) ||
        settings.status == ds::LoadStatus::DefaultsAfterCorruption) {
        // Corrupt settings are quarantined to settings.sav.corrupt by the load;
        // report the failure instead of silently replacing them with defaults.
        out.ok = false;
        out.error = load_block_error(settings.error);
        out.detail = "settings load failed: " + settings.detail;
        out.settings = settings;
        return out;
    }
    if (settings.status == ds::LoadStatus::DefaultsFileMissing) {
        const ds::Result<void> saved =
            save_settings_unlocked(paths_, options_, settings.value);
        if (!saved.ok()) {
            out.ok = false;
            out.error = saved.error().code;
            out.detail = "failed to create default settings: " + saved.error().message;
            out.settings = settings;
            return out;
        }
        settings.status = ds::LoadStatus::Loaded;
        settings.used_defaults = false;
        settings.detail = "created default settings.sav";
        out.settings_created = true;
    }
    out.settings = settings;

    const SystemLoadResult system = load_system_unlocked(paths_, options_);
    if (load_blocked(system.status)) {
        out.ok = false;
        out.error = load_block_error(system.error);
        out.detail = "system load failed: " + system.detail;
        return out;
    }
    dg::save::SystemSave sys = system.value;
    dg::save::GameUserSettings set_model = out.settings.value;
    out.language.report = sync_language_models(sys, set_model, options_.languages);
    out.language.ok = true;
    out.language.detail = "language state already consistent";
    if (out.language.report.system_changed && system.usable()) {
        const ds::Result<void> saved = save_system_unlocked(paths_, options_, sys);
        if (!saved.ok()) {
            out.language.ok = false;
            out.language.error = saved.error().code;
            out.language.detail = "system save failed: " + saved.error().message;
            out.ok = false;
            out.error = out.language.error;
            out.detail = out.language.detail;
            return out;
        }
        out.language.system_saved = true;
        out.language.detail = "system save written";
    }
    if (out.language.report.settings_changed &&
        (out.settings.usable() || out.settings.status == ds::LoadStatus::DefaultsFileMissing)) {
        const ds::Result<void> saved = save_settings_unlocked(paths_, options_, set_model);
        if (!saved.ok()) {
            out.language.ok = false;
            out.language.error = saved.error().code;
            out.language.detail = "settings save failed: " + saved.error().message;
            out.ok = false;
            out.error = out.language.error;
            out.detail = out.language.detail;
            return out;
        }
        out.language.settings_saved = true;
        out.language.detail = "settings mirror written";
        out.settings.value = set_model;
    }
    out.ok = true;
    out.detail = "bootstrap complete";
    return out;
}

PersistenceSnapshot PersistenceService::load_all() const {
    const bool any = store_present(paths_.achievements_path()) ||
                     store_present(paths_.challenge_path()) ||
                     store_present(paths_.profile_path()) || settings_store_present(paths_) ||
                     store_present(paths_.system_path()) || has_game_save_impl(paths_);
    if (!any) return snapshot_unlocked(paths_, options_);

    LockGuard lock = lock_resources(
        {paths_.achievements_path(), paths_.challenge_path(), paths_.profile_path(),
         paths_.settings_path(), paths_.system_path()},
        options_);
    if (!lock.ok) {
        PersistenceSnapshot snapshot;
        snapshot.system =
            failure_load_result(dg::save::default_system_save(), lock.error, lock.detail);
        snapshot.profile =
            failure_load_result(dg::save::default_profile_save(), lock.error, lock.detail);
        snapshot.challenge =
            failure_load_result(dg::save::default_challenge_save(), lock.error, lock.detail);
        snapshot.settings =
            failure_load_result(default_settings_model(options_), lock.error, lock.detail);
        snapshot.achievements = failure_load_result(dg::save::default_achievements_save(),
                                                    lock.error, lock.detail);
        snapshot.slots = list_slots_impl(paths_, options_);
        snapshot.has_game_save = has_game_save_impl(paths_);
        return snapshot;
    }
    return snapshot_unlocked(paths_, options_);
}

}  // namespace persistence
}  // namespace dg
