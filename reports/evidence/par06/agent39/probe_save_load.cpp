#include <cstdio>
#include <fstream>
#include <iterator>
#include <string>
#include "dg/save/bcs_save.hpp"
static std::string slurp(const char* p){ std::ifstream f(p, std::ios::binary); return std::string(std::istreambuf_iterator<char>(f), {}); }
int main(int argc, char** argv){
    if (argc < 3) return 2;
    std::string bytes = slurp(argv[2]);
    if (std::string(argv[1]) == "game") {
        auto r = dg::save::load_bcs_savegame_file(bytes);
        if (!r.ok()) { std::printf("GameData FAIL code=%s msg=%s\n", dg::save::error_code_name(r.error().code), r.error().message.c_str()); return 1; }
        const auto& f = r.value();
        std::printf("GameData OK version=%d coins=%d alcohol_max=%d unlocked=%zu seen_skill=%zu last_saved_time=%llu unknown_fields=%zu\n", f.game.save_data_version, f.game.coins, f.game.alcohol_max, f.game.unlocked_drink_ids.size(), f.game.seen_skill_ranks.size(), (unsigned long long)f.game.last_saved_time, f.unknown_fields.size());
        for (const auto& u : f.unknown_fields) std::printf("  unknown: %s\n", u.c_str());
        return 0;
    } else {
        auto r = dg::save::load_bcs_system_save_file(bytes);
        if (!r.ok()) { std::printf("SystemData FAIL code=%s msg=%s\n", dg::save::error_code_name(r.error().code), r.error().message.c_str()); return 1; }
        std::printf("SystemData OK version=%d culture=%s unknown_fields=%zu\n", r.value().data.save_data_version, r.value().data.culture_name.c_str(), r.value().unknown_fields.size());
        return 0;
    }
}
