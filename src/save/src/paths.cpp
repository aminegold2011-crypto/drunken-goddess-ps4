#include "dg/save/paths.hpp"

#include <cstdlib>
#include <string>

#include "dg/save/save_io.hpp"

namespace dg {
namespace save {

namespace {

std::string normalize_root(std::string root) {
    while (root.size() > 1 && (root.back() == '/' || root.back() == '\\')) {
        root.pop_back();
    }
    return root;
}

std::string env_save_dir() {
    const char* env = std::getenv("DG_SAVE_DIR");
    if (env && *env) return normalize_root(std::string(env));
    return std::string();
}

SavePaths make_paths(const std::string& root) {
    SavePaths paths;
    paths.root = normalize_root(root);
    return paths;
}

bool compiled_for_ps4() {
#if defined(__ORBIS__) || (defined(DG_PLATFORM_PS4) && DG_PLATFORM_PS4)
    return true;
#else
    return false;
#endif
}

}  // namespace

std::string SavePaths::settings_path() const { return join_path(root, "settings.json"); }

std::string SavePaths::slot_path(int slot) const {
    if (slot < 0) return std::string();
    return join_path(root, "saves/slot_" + std::to_string(slot) + ".json");
}

std::string SavePaths::profile_path() const { return join_path(root, "save/profile.sav"); }

std::string SavePaths::challenge_path() const { return join_path(root, "save/challenge.sav"); }

std::string SavePaths::system_path() const { return join_path(root, "save/system.sav"); }

std::string SavePaths::game_settings_path() const {
    return join_path(root, "config/settings.sav");
}

std::string SavePaths::achievements_path() const {
    return join_path(root, "config/achievements.sav");
}

std::string SavePaths::benchmark_marker_path() const {
    return join_path(root, "config/benchmark_in_progress.txt");
}

SavePaths legacy_save_paths_for(SavePlatform platform, const std::string& env_override) {
    if (!env_override.empty()) return make_paths(env_override);
    return make_paths(platform == SavePlatform::PS4 ? kPs4LegacySaveRoot : kHostDefaultSaveRoot);
}

SavePaths dgrs_save_paths_for(SavePlatform platform, const std::string& env_override) {
    if (!env_override.empty()) return make_paths(env_override);
    return make_paths(platform == SavePlatform::PS4 ? kPs4DgrsSaveRoot : kHostDefaultSaveRoot);
}

SavePaths default_save_paths() {
    const std::string override_dir = env_save_dir();
    if (!override_dir.empty()) return make_paths(override_dir);
    return legacy_save_paths_for(compiled_for_ps4() ? SavePlatform::PS4 : SavePlatform::Host);
}

SavePaths default_dgrs_save_paths() {
    const std::string override_dir = env_save_dir();
    if (!override_dir.empty()) return make_paths(override_dir);
    return dgrs_save_paths_for(compiled_for_ps4() ? SavePlatform::PS4 : SavePlatform::Host);
}

}  // namespace save
}  // namespace dg
