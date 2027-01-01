#include "dg/save/bcs_paths.hpp"

#include <cstdlib>
#include <string>

namespace dg {
namespace save {

namespace {

std::string strip_trailing_slashes(std::string path) {
    while (path.size() > 1 && (path.back() == '/' || path.back() == '\\')) {
        path.pop_back();
    }
    return path;
}

std::string join_slash(const std::string& base, const std::string& tail) {
    if (base.empty()) return tail;
    if (tail.empty()) return base;
    const char last = base.back();
    if (last == '/' || last == '\\') return base + tail;
    return base + "/" + tail;
}

std::string env_value(const char* name) {
    const char* value = std::getenv(name);
    return value != nullptr ? std::string(value) : std::string();
}

bool compiled_for_ps4() {
#if defined(__ORBIS__) || defined(DG_PLATFORM_PS4)
    return true;
#else
    return false;
#endif
}

bool valid_slot(std::string_view slot) {
    if (slot.empty()) return false;
    if (slot == "." || slot == "..") return false;
    for (char c : slot) {
        if (c == '/' || c == '\\' || c == ':' || c == '\0') return false;
    }
    return true;
}

}  // namespace

std::string BcsPaths::slot_path(std::string_view slot) const {
    if (!valid_slot(slot)) return std::string();
    return join_slash(save_root, std::string(slot) + ".sav");
}

BcsPaths bcs_paths_for_host(const std::string& local_app_data,
                            const std::string& save_override,
                            const std::string& config_override) {
    BcsPaths paths;
    paths.platform = SavePlatform::Host;
    const std::string local = strip_trailing_slashes(local_app_data);
    if (!save_override.empty()) {
        paths.save_root = strip_trailing_slashes(save_override);
    } else if (!local.empty()) {
        // Mirrors MySaveModule path override 0x1461b1090:
        // LOCALAPPDATA + ".." + "LocalLow" + "AllianceArts" + <project>.
        paths.save_root = local + "/../LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK";
    } else {
        paths.save_root = "LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK";
    }
    if (!config_override.empty()) {
        paths.game_user_settings_ini = strip_trailing_slashes(config_override);
    } else if (!local.empty()) {
        paths.game_user_settings_ini =
            local + "/PUKEY_GODDESS_SHOT_TRICK/" + kBcsWindowsConfigSubdir + "/" +
            kBcsSettingsFileName;
    } else {
        paths.game_user_settings_ini =
            std::string("PUKEY_GODDESS_SHOT_TRICK/") + kBcsWindowsConfigSubdir + "/" +
            kBcsSettingsFileName;
    }
    if (!local.empty()) {
        paths.legacy_save_root = local + "/../LocalLow/AllianceArts/DrunkenGoddessReflux";
    }
    return paths;
}

BcsPaths bcs_paths_for_ps4(const std::string& save_override,
                           const std::string& config_override) {
    BcsPaths paths;
    paths.platform = SavePlatform::PS4;
    paths.save_root =
        strip_trailing_slashes(save_override.empty() ? std::string(kPs4BcsSaveRoot)
                                                     : save_override);
    if (!config_override.empty()) {
        paths.game_user_settings_ini = config_override;
    } else {
        paths.game_user_settings_ini = join_slash(paths.save_root, kBcsSettingsFileName);
    }
    // Pre-BCS PS4/clean-room installs kept DGRS saves under <save_root>/save/
    // (save/profile.sav, challenge.sav, system.sav, slots/slot_<n>.sav).  The
    // Windows original scans <LocalLow>/AllianceArts/DrunkenGoddessReflux/*.sav
    // once when the BCS root is missing (VA 0x1461b0cf0); the PS4 analogue is
    // this nested legacy directory.  Console mount verification remains
    // console-PENDING.
    paths.legacy_save_root = join_slash(paths.save_root, "save");
    return paths;
}

BcsPaths default_bcs_paths() {
    const std::string save_override = env_value("DG_SAVE_DIR");
    const std::string config_override = env_value("DG_CONFIG_DIR");
    if (compiled_for_ps4()) {
        return bcs_paths_for_ps4(save_override, config_override);
    }
    return bcs_paths_for_host(env_value("LOCALAPPDATA"), save_override, config_override);
}

}  // namespace save
}  // namespace dg
