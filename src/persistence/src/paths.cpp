#include "dg/persistence/paths.hpp"

#include <string>

#include "platform/paths.h"

namespace dg {
namespace persistence {

namespace {

std::string root_file(const std::string& root, const std::string& child) {
    if (root.empty()) return child;
    return dg::platform::pathJoin(root, child);
}

std::string normalized_or_empty(const std::string& path) {
    return path.empty() ? std::string() : dg::platform::normalizePath(path);
}

}  // namespace

std::string PersistencePaths::profile_path() const { return root_file(root, "save/profile.sav"); }

std::string PersistencePaths::challenge_path() const {
    return root_file(root, "save/challenge.sav");
}

std::string PersistencePaths::system_path() const { return root_file(root, "save/system.sav"); }

std::string PersistencePaths::settings_path() const {
    return root_file(root, "config/settings.sav");
}

std::string PersistencePaths::achievements_path() const {
    return root_file(root, "config/achievements.sav");
}

std::string PersistencePaths::benchmark_marker_path() const {
    return root_file(root, "config/benchmark_in_progress.txt");
}

std::string PersistencePaths::slot_path(int slot) const {
    if (slot < 0 || slot >= kMaxSaveSlots) return std::string();
    return root_file(root, "save/slots/slot_" + std::to_string(slot) + ".sav");
}

std::string PersistencePaths::legacy_settings_path() const {
    return root_file(root, "settings.json");
}

std::string PersistencePaths::legacy_root_settings_path() const {
    if (legacy_root.empty()) return std::string();
    return dg::platform::pathJoin(legacy_root, "settings.json");
}

std::string PersistencePaths::legacy_slot_path(int slot) const {
    if (slot < 0) return std::string();
    const std::string base = legacy_root.empty() ? root : legacy_root;
    if (base.empty()) return std::string();
    return dg::platform::pathJoin(base, "saves/slot_" + std::to_string(slot) + ".json");
}

std::string legacy_save_root_for(bool is_ps4) {
    return is_ps4 ? std::string("/data/drunken-goddess-reflux") : std::string();
}

std::string default_legacy_save_root() {
#if defined(__ORBIS__) || (defined(DG_PLATFORM_PS4) && DG_PLATFORM_PS4)
    return legacy_save_root_for(true);
#else
    return legacy_save_root_for(false);
#endif
}

PersistencePaths persistence_paths_for_root(const std::string& root,
                                            const std::string& legacy_root) {
    PersistencePaths paths;
    paths.root = normalized_or_empty(root);
    paths.legacy_root = normalized_or_empty(legacy_root);
    return paths;
}

PersistencePaths resolve_persistence_paths(const PersistencePathOptions& options) {
    dg::platform::AppPathOptions app;
    app.appName = options.app_name;
    app.portable = options.portable;
    app.executableDirOverride = options.executable_dir_override;
    app.saveOverride = options.root_override;
    app.cacheOverride = options.cache_override;
    const dg::platform::AppPaths resolved = dg::platform::resolveAppPaths(app);

    PersistencePaths paths;
    paths.root = resolved.saveDir;
    paths.cache_root = resolved.cacheDir;
    paths.legacy_root = options.legacy_root.empty() ? default_legacy_save_root()
                                                    : dg::platform::normalizePath(options.legacy_root);
    return paths;
}

}  // namespace persistence
}  // namespace dg
