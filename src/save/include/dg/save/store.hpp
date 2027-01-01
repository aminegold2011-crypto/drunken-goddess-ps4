// Generic versioned save store: atomic save with backup rotation, checksum
// validation, migration-aware loading, corrupt-file quarantine and fallback.
#pragma once

#include <cstddef>
#include <string>

#include "dg/save/codec.hpp"
#include "dg/save/error.hpp"
#include "dg/save/json.hpp"

namespace dg {
namespace save {

enum class LoadStatus {
    Loaded,                  // primary file decoded successfully
    RecoveredFromBackup,     // primary missing/corrupt; backup decoded and used
    DefaultsFileMissing,     // primary and backup absent; defaults returned
    DefaultsAfterCorruption, // primary/backup unusable; quarantined; defaults
    UnsupportedNewerVersion, // a file is newer than codec; files left untouched
    IoFailure,               // unreadable/unwritable I/O error
};

const char* load_status_name(LoadStatus status);

struct StoreOptions {
    bool enable_backup = true;
    bool pretty = true;
    size_t max_file_bytes = 4 * 1024 * 1024;
};

struct LoadOutcome {
    Json payload;
    LoadStatus status = LoadStatus::IoFailure;
    ErrorCode error = ErrorCode::Ok;
    std::string detail;
    bool used_defaults = true;
};

class SaveStore {
public:
    // The codec is copied into the store. primary_path must be a UTF-8 path.
    SaveStore(SaveCodec codec, std::string primary_path, StoreOptions options = {});

    // Never throws; falls back to defaults per the status matrix documented in
    // docs/architecture/persistence.md. Corrupt primary/backup files are moved
    // to "<path>.corrupt" before returning defaults.
    LoadOutcome load(const Json& defaults) const;

    // Validates+encodes payload, rotates a valid previous primary to
    // "<primary>.bak" (when backups are enabled), then atomically writes
    // "<primary>.tmp" -> "<primary>".
    Result<void> save(const Json& payload) const;

    const std::string& primary_path() const { return primary_path_; }
    std::string backup_path() const { return primary_path_ + ".bak"; }
    std::string quarantine_path() const { return primary_path_ + ".corrupt"; }
    const SaveCodec& codec() const { return codec_; }

private:
    SaveCodec codec_;
    std::string primary_path_;
    StoreOptions options_;
};

}  // namespace save
}  // namespace dg
