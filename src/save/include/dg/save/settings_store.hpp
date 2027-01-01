// Typed settings persistence built on SaveStore + settings schema codec.
#pragma once

#include <string>

#include "dg/save/settings.hpp"
#include "dg/save/store.hpp"

namespace dg {
namespace save {

struct SettingsLoadOutcome {
    Settings settings;
    LoadStatus status = LoadStatus::IoFailure;
    ErrorCode error = ErrorCode::Ok;
    std::string detail;
    bool used_defaults = true;
};

class SettingsStore {
public:
    explicit SettingsStore(std::string path, StoreOptions options = {});

    // Returns sanitized settings plus the load status. Missing/corrupt files
    // fall back to defaults (see LoadStatus).
    SettingsLoadOutcome load() const;

    // Sanitizes settings and writes them atomically (with backup rotation).
    Result<void> save(const Settings& settings) const;

    const SaveStore& store() const { return store_; }
    const std::string& path() const { return store_.primary_path(); }

private:
    SaveStore store_;
};

}  // namespace save
}  // namespace dg
