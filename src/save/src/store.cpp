#include "dg/save/store.hpp"

#include <utility>

#include "dg/save/save_io.hpp"

namespace dg {
namespace save {

const char* load_status_name(LoadStatus status) {
    switch (status) {
        case LoadStatus::Loaded: return "Loaded";
        case LoadStatus::RecoveredFromBackup: return "RecoveredFromBackup";
        case LoadStatus::DefaultsFileMissing: return "DefaultsFileMissing";
        case LoadStatus::DefaultsAfterCorruption: return "DefaultsAfterCorruption";
        case LoadStatus::UnsupportedNewerVersion: return "UnsupportedNewerVersion";
        case LoadStatus::IoFailure: return "IoFailure";
    }
    return "Unknown";
}

SaveStore::SaveStore(SaveCodec codec, std::string primary_path, StoreOptions options)
    : codec_(std::move(codec)),
      primary_path_(std::move(primary_path)),
      options_(options) {}

LoadOutcome SaveStore::load(const Json& defaults) const {
    LoadOutcome out;
    out.payload = defaults;
    out.used_defaults = true;

    FileReadResult primary = read_file(primary_path_, options_.max_file_bytes);

    // Case 1: primary is missing.
    if (primary.code == ErrorCode::NotFound) {
        if (!options_.enable_backup) {
            out.status = LoadStatus::DefaultsFileMissing;
            out.detail = "file not found (backup disabled): " + primary_path_;
            return out;
        }
        FileReadResult bak = read_file(backup_path(), options_.max_file_bytes);
        if (bak.code == ErrorCode::NotFound) {
            out.status = LoadStatus::DefaultsFileMissing;
            out.detail = "primary and backup not found";
            return out;
        }
        if (!bak.ok()) {
            out.status = LoadStatus::IoFailure;
            out.error = bak.code;
            out.detail = "primary missing; backup read failed: " + bak.detail;
            return out;
        }
        auto decoded = codec_.decode(bak.bytes);
        if (decoded.ok()) {
            out.payload = decoded.take();
            out.used_defaults = false;
            out.status = LoadStatus::RecoveredFromBackup;
            out.error = ErrorCode::Ok;
            std::string detail = "primary missing; recovered from backup";
            auto encoded = codec_.encode(out.payload, options_.pretty);
            if (!encoded.ok()) {
                detail += "; failed to re-encode recovered payload: " +
                          encoded.error().message;
            } else {
                auto written = atomic_write_file(primary_path_, encoded.value());
                if (!written.ok()) {
                    detail += "; failed to rewrite primary: " + written.error().message;
                } else {
                    detail += " and rewrote primary";
                }
            }
            out.detail = detail;
            return out;
        }
        if (decoded.error().code == ErrorCode::UnsupportedVersion) {
            out.status = LoadStatus::UnsupportedNewerVersion;
            out.error = ErrorCode::UnsupportedVersion;
            out.detail = "primary missing; backup is newer than supported: " +
                         decoded.error().message;
            return out;
        }
        auto quarantined = rename_replace(backup_path(), backup_path() + ".corrupt");
        out.status = LoadStatus::DefaultsAfterCorruption;
        out.error = decoded.error().code;
        out.detail = "primary missing; backup invalid (" + decoded.error().message + ")";
        if (quarantined.ok()) {
            out.detail += "; quarantined backup to " + backup_path() + ".corrupt";
        } else {
            out.detail += "; failed to quarantine backup: " + quarantined.error().message;
        }
        return out;
    }

    // Case 2: primary exists but cannot be read.
    if (!primary.ok()) {
        out.status = LoadStatus::IoFailure;
        out.error = primary.code;
        out.detail = "primary read failed: " + primary.detail;
        return out;
    }

    // Case 3: primary decoded successfully.
    auto decoded = codec_.decode(primary.bytes);
    if (decoded.ok()) {
        out.payload = decoded.take();
        out.used_defaults = false;
        out.status = LoadStatus::Loaded;
        out.error = ErrorCode::Ok;
        return out;
    }
    if (decoded.error().code == ErrorCode::UnsupportedVersion) {
        out.status = LoadStatus::UnsupportedNewerVersion;
        out.error = ErrorCode::UnsupportedVersion;
        out.detail = decoded.error().message + " (file left untouched)";
        return out;
    }

    // Case 4: primary is corrupt -> quarantine it, then try the backup.
    Error primary_error = decoded.error();
    std::string detail;
    auto quarantined = rename_replace(primary_path_, quarantine_path());
    if (quarantined.ok()) {
        detail = "quarantined corrupt primary to " + quarantine_path();
    } else {
        detail = "failed to quarantine corrupt primary: " + quarantined.error().message;
    }
    detail += "; primary error: " + primary_error.message;

    if (options_.enable_backup) {
        FileReadResult bak = read_file(backup_path(), options_.max_file_bytes);
        if (bak.ok()) {
            auto bak_decoded = codec_.decode(bak.bytes);
            if (bak_decoded.ok()) {
                out.payload = bak_decoded.take();
                out.used_defaults = false;
                out.status = LoadStatus::RecoveredFromBackup;
                out.error = ErrorCode::Ok;
                std::string d = detail + "; recovered from backup";
                auto encoded = codec_.encode(out.payload, options_.pretty);
                if (!encoded.ok()) {
                    d += "; failed to re-encode recovered payload: " +
                         encoded.error().message;
                } else {
                    auto written = atomic_write_file(primary_path_, encoded.value());
                    if (!written.ok()) {
                        d += "; failed to rewrite primary: " + written.error().message;
                    } else {
                        d += " and rewrote primary";
                    }
                }
                out.detail = d;
                return out;
            }
            if (bak_decoded.error().code == ErrorCode::UnsupportedVersion) {
                out.status = LoadStatus::UnsupportedNewerVersion;
                out.error = ErrorCode::UnsupportedVersion;
                out.detail = detail + "; backup is newer than supported: " +
                             bak_decoded.error().message;
                return out;
            }
            detail += "; backup invalid (" + bak_decoded.error().message + ")";
            auto qb = rename_replace(backup_path(), backup_path() + ".corrupt");
            if (qb.ok()) {
                detail += "; quarantined backup to " + backup_path() + ".corrupt";
            } else {
                detail += "; failed to quarantine backup: " + qb.error().message;
            }
        } else if (bak.code == ErrorCode::NotFound) {
            detail += "; no backup available";
        } else {
            detail += "; backup read failed: " + bak.detail;
        }
    } else {
        detail += "; backup disabled";
    }

    out.status = LoadStatus::DefaultsAfterCorruption;
    out.error = primary_error.code;
    out.detail = detail;
    return out;
}

Result<void> SaveStore::save(const Json& payload) const {
    auto encoded = codec_.encode(payload, options_.pretty);
    if (!encoded.ok()) {
        return Result<void>::failure(encoded.error());
    }

    if (options_.enable_backup && path_exists(primary_path_)) {
        FileReadResult previous = read_file(primary_path_, options_.max_file_bytes);
        if (previous.ok()) {
            auto previous_decoded = codec_.decode(previous.bytes);
            // Only rotate a valid, current-compatible primary over the backup;
            // a corrupt/newer primary must not destroy a good backup.
            if (previous_decoded.ok()) {
                auto bak = atomic_write_file(backup_path(), previous.bytes);
                if (!bak.ok()) {
                    return Result<void>::failure(
                        ErrorCode::IoError,
                        "backup rotation failed: " + bak.error().message);
                }
            }
        } else if (previous.code != ErrorCode::NotFound) {
            return Result<void>::failure(
                ErrorCode::IoError,
                "backup rotation failed: " + previous.detail);
        }
    }

    return atomic_write_file(primary_path_, encoded.value());
}

}  // namespace save
}  // namespace dg
