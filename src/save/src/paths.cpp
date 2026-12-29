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

}  // namespace

std::string SavePaths::settings_path() const {
    return join_path(root, "settings.json");
}

std::string SavePaths::slot_path(int slot) const {
    if (slot < 0) return std::string();
    return join_path(root, "saves/slot_" + std::to_string(slot) + ".json");
}

SavePaths default_save_paths() {
    SavePaths paths;
    const char* env = std::getenv("DG_SAVE_DIR");
    if (env && *env) {
        paths.root = normalize_root(std::string(env));
        return paths;
    }
#if defined(__ORBIS__) || defined(DG_PLATFORM_PS4)
    paths.root = "/data/drunken-goddess-reflux";
#else
    paths.root = "dg-savedata";
#endif
    return paths;
}

}  // namespace save
}  // namespace dg
