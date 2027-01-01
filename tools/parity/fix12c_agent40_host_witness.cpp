// fix12c helper agent-40: independent host-execution witness for F6
// GetRetryOpenLevelOptions, ProgressSnapshot/MemoryProgressService ctor and
// reset/new-game LP recompute, and MemoryProgressService::add_battle_xp.
//
// This harness only records observed host outputs. Expected values are derived
// independently from the original-exe disassembly / DT_PlayerLevelStatus table
// by tools/parity/fix12c_agent40_independent_witness_ledger.py, which compares
// them against this JSON. No expected F6/LP/XP value is hardcoded here.
//
// Build (from repo root, with a configured host build dir):
//   c++ -std=c++20 -O2 -I src tools/parity/fix12c_agent40_host_witness.cpp \
//       -o host_witness.exe <link libs from dg_gameplay_session_tests>
//
// Output: deterministic JSON on stdout (or --json-out <path>).

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

#include "gameplay/main_game_session.h"
#include "gameplay/scoring_recovered.h"
#include "scoring_ui/recovered_result_composition.h"

namespace rec = dg::gameplay::scoring::recovered;
namespace ui_rec = dg::scoring_ui::recovered;
namespace scoring = dg::gameplay::scoring;
namespace session = dg::gameplay::session;

namespace {

std::string js(const std::string& s) {
    std::string out = "\"";
    for (char ch : s) {
        const unsigned char c = static_cast<unsigned char>(ch);
        switch (ch) {
            case '"': out += "\\\""; break;
            case '\\': out += "\\\\"; break;
            case '\n': out += "\\n"; break;
            case '\r': out += "\\r"; break;
            case '\t': out += "\\t"; break;
            default:
                if (c < 0x20) {
                    char buf[8];
                    std::snprintf(buf, sizeof(buf), "\\u%04x", c);
                    out += buf;
                } else {
                    out.push_back(ch);
                }
        }
    }
    out += "\"";
    return out;
}

std::string jb(bool v) { return v ? "true" : "false"; }

std::string jarr_str(const std::vector<std::string>& items) {
    std::string out = "[";
    for (std::size_t i = 0; i < items.size(); ++i) {
        if (i) out += ",";
        out += items[i];
    }
    out += "]";
    return out;
}

long long int_to_ll(long long v) { return v; }

struct F6Case {
    const char* name;
    bool has_gi;
    bool subsystem;
    long long challenge;
    long long cont;
    long long f1d4;
    long long f1b5;
    bool demo;
    bool forced;
};

void emit_f6_section(std::string& out, bool& first) {
    const session::SessionPolicies policies = session::default_session_policies();
    const bool policy_present = static_cast<bool>(policies.retry_open_level_options);

    std::vector<std::string> base_rows;
    int count_new = 0, count_continue = 0, count_empty = 0, base_disagreements = 0;
    for (int has_gi = 0; has_gi < 2; ++has_gi) {
        for (int mask = 0; mask < 32; ++mask) {
            const bool subsystem = (mask & 0x10) != 0;
            const long long challenge = (mask & 0x08) ? 1 : 0;
            const long long cont = (mask & 0x04) ? 1 : 0;
            const long long f1d4 = (mask & 0x02) ? 1 : 0;
            const long long f1b5 = (mask & 0x01) ? 1 : 0;
            const std::string r = rec::get_retry_open_level_options(
                has_gi != 0, subsystem, challenge, cont, f1d4, f1b5, false);
            const std::string u = ui_rec::get_retry_open_level_options(
                has_gi != 0, subsystem, static_cast<std::int32_t>(challenge),
                static_cast<std::int32_t>(cont), static_cast<std::int32_t>(f1d4),
                static_cast<std::int32_t>(f1b5), false);
            session::SessionContext ctx;
            ctx.retry_has_game_instance = has_gi != 0;
            ctx.retry_subsystem_present = subsystem;
            ctx.retry_challenge_flag_3f0 = static_cast<int>(challenge);
            ctx.retry_continue_flag_1b7 = cont != 0;
            ctx.retry_block_flag_1d4 = f1d4 != 0;
            ctx.retry_block_flag_1b5 = f1b5 != 0;
            ctx.retry_demo_build = false;
            ctx.challenge_choice_only = false;
            const std::string p = policies.retry_open_level_options(ctx);
            ctx.challenge_choice_only = true;
            const std::string f = policies.retry_open_level_options(ctx);
            if (r != u || r != p) ++base_disagreements;
            if (r == "From=NewGame?") ++count_new;
            else if (r == "From=Continue?") ++count_continue;
            else ++count_empty;
            base_rows.push_back("[" + std::to_string(has_gi) + "," +
                                std::to_string(subsystem ? 1 : 0) + "," +
                                std::to_string(challenge) + "," +
                                std::to_string(cont) + "," + std::to_string(f1d4) +
                                "," + std::to_string(f1b5) + "," + js(r) + "," +
                                js(u) + "," + js(p) + "," + js(f) + "]");
        }
    }

    const long long raw_values[] = {-1LL, 0LL, 1LL, 2LL, 3LL, 0xFELL, 0xFFLL,
                                    0x100LL, 0x101LL, 0x1FFLL};
    std::vector<std::string> raw_value_items;
    for (long long v : raw_values) raw_value_items.push_back(std::to_string(v));

    std::vector<std::string> challenge_checks;
    int challenge_disagreements = 0;
    for (long long v : raw_values) {
        for (int subsystem = 0; subsystem < 2; ++subsystem) {
            for (int demo = 0; demo < 2; ++demo) {
                const bool rr = rec::challenge_check(subsystem != 0, v, demo != 0);
                const bool uu = ui_rec::challenge_check(
                    subsystem != 0, static_cast<std::int32_t>(v), demo != 0);
                if (rr != uu) ++challenge_disagreements;
                challenge_checks.push_back("[" + std::to_string(v) + "," +
                                           std::to_string(subsystem) + "," +
                                           std::to_string(demo) + "," + jb(rr) +
                                           "," + jb(uu) + "]");
            }
        }
    }

    std::vector<std::string> raw_edge_rows;
    int raw_new = 0, raw_continue = 0, raw_empty = 0, raw_disagreements = 0;
    auto record_raw = [&](const std::string& kind, long long v, bool has_gi,
                          bool subsystem, long long challenge, long long cont,
                          long long f1d4, long long f1b5, bool demo,
                          bool forced) {
        const std::string r = rec::get_retry_open_level_options(
            has_gi, subsystem, challenge, cont, f1d4, f1b5, demo);
        const std::string u = ui_rec::get_retry_open_level_options(
            has_gi, subsystem, static_cast<std::int32_t>(challenge),
            static_cast<std::int32_t>(cont), static_cast<std::int32_t>(f1d4),
            static_cast<std::int32_t>(f1b5), demo);
        session::SessionContext ctx;
        ctx.retry_has_game_instance = has_gi;
        ctx.retry_subsystem_present = subsystem;
        ctx.retry_challenge_flag_3f0 = static_cast<int>(challenge);
        // The recovered function is fed raw integer bytes and masks & 0xFF;
        // SessionContext stores bools for the byte mirrors, so normalize the
        // byte domain the same way for the policy call.
        ctx.retry_continue_flag_1b7 = (cont & 0xFF) != 0;
        ctx.retry_block_flag_1d4 = (f1d4 & 0xFF) != 0;
        ctx.retry_block_flag_1b5 = (f1b5 & 0xFF) != 0;
        ctx.retry_demo_build = demo;
        ctx.challenge_choice_only = forced;
        const std::string p = policies.retry_open_level_options(ctx);
        if (r != u || r != p) ++raw_disagreements;
        if (r == "From=NewGame?") ++raw_new;
        else if (r == "From=Continue?") ++raw_continue;
        else ++raw_empty;
        raw_edge_rows.push_back("[" + js(kind) + "," + std::to_string(v) + "," +
                                js(r) + "," + js(u) + "," + js(p) + "]");
    };
    for (long long v : raw_values) {
        // Challenge byte raw value with subsystem present.
        record_raw("challenge_subsystem", v, true, true, v, 0, 0, 0, false, false);
        // Challenge byte raw value, subsystem absent (short-circuit).
        record_raw("challenge_no_subsystem", v, true, false, v, 0, 0, 0, false, false);
        // Challenge byte raw value with demo flag true (ChallengeCheck bypass).
        record_raw("challenge_demo", v, true, true, v, 0, 0, 0, true, false);
        // Continue byte raw value (challenge byte zero).
        record_raw("continue", v, true, true, 0, v, 0, 0, false, false);
        // Block byte +0x1d4 raw value.
        record_raw("flag_1d4", v, true, true, 0, 0, v, 0, false, false);
        // Block byte +0x1b5 raw value.
        record_raw("flag_1b5", v, true, true, 0, 0, 0, v, false, false);
        // Demo build with continue raw value.
        record_raw("continue_demo", v, true, true, 0, v, 0, 0, true, false);
    }
    const long long combo_values[] = {-1LL, 0LL, 1LL, 0x100LL, 0x101LL};
    for (long long v1 : combo_values) {
        for (long long v2 : combo_values) {
            record_raw("block_pair", v1 * 100000LL + v2, true, true, 0, 0, v1,
                       v2, false, false);
        }
    }

    const F6Case witness_cases[] = {
        {"no_game_instance", false, true, 1, 1, 1, 1, false, false},
        {"no_subsystem", true, false, 1, 1, 1, 1, false, false},
        {"challenge_over_continue", true, true, 1, 1, 1, 1, false, false},
        {"challenge_byte_2_not_challenge", true, true, 2, 1, 0, 0, false, false},
        {"challenge_byte_0x101_challenges", true, true, 0x101, 0, 0, 0, false, false},
        {"challenge_byte_0x100_not_challenge", true, true, 0x100, 0, 0, 0, false, false},
        {"demo_bypass_challenge", true, true, 1, 0, 0, 0, true, false},
        {"demo_challenge_continue", true, true, 1, 1, 0, 0, true, false},
        {"continue_before_blocks", true, true, 0, 1, 1, 1, false, false},
        {"block_1d4_only", true, true, 0, 0, 1, 0, false, false},
        {"block_1b5_only", true, true, 0, 0, 0, 1, false, false},
        {"all_zero", true, true, 0, 0, 0, 0, false, false},
        {"continue_byte_0x100_ignored", true, true, 0, 0x100, 0, 0, false, false},
        {"continue_byte_0x101_continues", true, true, 0, 0x101, 0, 0, false, false},
        {"forced_choice_no_subsystem", true, false, 0, 1, 0, 0, false, true},
        {"forced_choice_present", true, true, 0, 1, 1, 1, false, true},
        {"forced_choice_demo", true, true, 0, 0, 0, 0, true, true},
    };
    std::vector<std::string> witnesses;
    for (const F6Case& c : witness_cases) {
        const std::string r = rec::get_retry_open_level_options(
            c.has_gi, c.subsystem, c.challenge, c.cont, c.f1d4, c.f1b5, c.demo);
        const std::string u = ui_rec::get_retry_open_level_options(
            c.has_gi, c.subsystem, static_cast<std::int32_t>(c.challenge),
            static_cast<std::int32_t>(c.cont), static_cast<std::int32_t>(c.f1d4),
            static_cast<std::int32_t>(c.f1b5), c.demo);
        session::SessionContext ctx;
        ctx.retry_has_game_instance = c.has_gi;
        ctx.retry_subsystem_present = c.subsystem;
        ctx.retry_challenge_flag_3f0 = static_cast<int>(c.challenge);
        ctx.retry_continue_flag_1b7 = (c.cont & 0xFF) != 0;
        ctx.retry_block_flag_1d4 = (c.f1d4 & 0xFF) != 0;
        ctx.retry_block_flag_1b5 = (c.f1b5 & 0xFF) != 0;
        ctx.retry_demo_build = c.demo;
        ctx.challenge_choice_only = false;
        const std::string p = policies.retry_open_level_options(ctx);
        ctx.challenge_choice_only = c.forced;
        const std::string f = policies.retry_open_level_options(ctx);
        witnesses.push_back(
            "{\"name\":" + js(c.name) + ",\"inputs\":[" +
            std::to_string(c.has_gi ? 1 : 0) + "," +
            std::to_string(c.subsystem ? 1 : 0) + "," +
            std::to_string(c.challenge) + "," + std::to_string(c.cont) + "," +
            std::to_string(c.f1d4) + "," + std::to_string(c.f1b5) + "," +
            std::to_string(c.demo ? 1 : 0) + "," +
            std::to_string(c.forced ? 1 : 0) + "],\"rec\":" + js(r) +
            ",\"ui\":" + js(u) + ",\"policy\":" + js(p) +
            ",\"forced_policy\":" + js(f) + "}");
    }

    session::SessionContext default_ctx;
    const std::string default_policy_out =
        policy_present ? policies.retry_open_level_options(default_ctx) : "<absent>";
    session::SessionContext forced_ctx;
    forced_ctx.challenge_choice_only = true;
    const std::string forced_default_ctx_out =
        policy_present ? policies.retry_open_level_options(forced_ctx) : "<absent>";

    if (!first) out += ",\n";
    first = false;
    out += "  \"f6\": {\n";
    out += "    \"base_rows\": " + jarr_str(base_rows) + ",\n";
    out += "    \"base_counts\": {\"From=NewGame?\":" + std::to_string(count_new) +
           ",\"From=Continue?\":" + std::to_string(count_continue) +
           ",\"empty\":" + std::to_string(count_empty) + "},\n";
    out += "    \"base_disagreements\": " + std::to_string(base_disagreements) + ",\n";
    out += "    \"raw_values\": " + jarr_str(raw_value_items) + ",\n";
    out += "    \"challenge_checks\": " + jarr_str(challenge_checks) + ",\n";
    out += "    \"challenge_disagreements\": " +
           std::to_string(challenge_disagreements) + ",\n";
    out += "    \"raw_edge_rows\": " + jarr_str(raw_edge_rows) + ",\n";
    out += "    \"raw_edge_counts\": {\"From=NewGame?\":" + std::to_string(raw_new) +
           ",\"From=Continue?\":" + std::to_string(raw_continue) +
           ",\"empty\":" + std::to_string(raw_empty) + "},\n";
    out += "    \"raw_edge_disagreements\": " + std::to_string(raw_disagreements) +
           ",\n";
    out += "    \"precedence_witnesses\": [" + [&]() {
        std::string s;
        for (std::size_t i = 0; i < witnesses.size(); ++i) {
            if (i) s += ",";
            s += witnesses[i];
        }
        return s;
    }() + "],\n";
    out += "    \"policies\": {\"present\":" + jb(policy_present) +
           ",\"default_ctx_fields\":{\"retry_has_game_instance\":" +
           jb(default_ctx.retry_has_game_instance) +
           ",\"retry_subsystem_present\":" + jb(default_ctx.retry_subsystem_present) +
           ",\"retry_demo_build\":" + jb(default_ctx.retry_demo_build) +
           ",\"retry_challenge_flag_3f0\":" +
           std::to_string(default_ctx.retry_challenge_flag_3f0) +
           ",\"retry_continue_flag_1b7\":" +
           jb(default_ctx.retry_continue_flag_1b7) +
           ",\"retry_block_flag_1d4\":" + jb(default_ctx.retry_block_flag_1d4) +
           ",\"retry_block_flag_1b5\":" + jb(default_ctx.retry_block_flag_1b5) +
           ",\"challenge_choice_only\":" + jb(default_ctx.challenge_choice_only) +
           "},\"default_ctx_output\":" + js(default_policy_out) +
           ",\"forced_default_ctx_output\":" + js(forced_default_ctx_out) + "}\n";
    out += "  }";
}

void emit_lp_section(std::string& out, bool& first) {
    const session::ProgressSnapshot snap_default;
    const session::MemoryProgressService svc_default;
    const auto& rows = rec::default_level_rows();
    std::vector<std::string> level_rows;
    for (std::size_t i = 0; i < rows.size(); ++i) {
        const auto& r = rows[i];
        level_rows.push_back("[" + std::to_string(i + 1) + "," +
                             std::to_string(r.xp_to_this_level) + "," +
                             std::to_string(r.xp_to_this_level_hard) + "," +
                             std::to_string(r.lp) + "]");
    }

    struct ResetCase {
        const char* name;
        int total_xp;
        int stored_diff;  // 0 Normal, 1 Hard
        int current_game_level;
        const char* via;  // "reset" or "newgame"
        int newgame_diff; // 0 Normal, 1 Hard (only newgame)
    };
    const ResetCase reset_cases[] = {
        {"fresh_reset", 0, 0, 1, "reset", 0},
        {"fresh_newgame_normal", 0, 0, 1, "newgame", 0},
        {"normal_xp29_l1_lp0", 29, 0, 1, "reset", 0},
        {"normal_xp30_l2_lp0", 30, 0, 1, "reset", 0},
        {"normal_xp63_l3_lp1", 63, 0, 1, "reset", 0},
        {"hard_xp63_l2_lp0", 63, 1, 1, "reset", 0},
        {"hard_xp71_l3_lp1", 71, 1, 1, "reset", 0},
        {"normal_xp141_l5_lp1", 141, 0, 1, "reset", 0},
        {"normal_xp186_l6_lp2", 186, 0, 1, "reset", 0},
        {"normal_xp349_l9_lp2", 349, 0, 1, "reset", 0},
        {"normal_xp413_l10_lp3", 413, 0, 1, "reset", 0},
        {"normal_xp1372_l20_lp3", 1372, 0, 1, "reset", 0},
        {"negative_xp_minus25_l1_lp0", -25, 0, 1, "reset", 0},
        {"final_level_forces_hard_xp63_l2_lp0", 63, 0, 5, "reset", 0},
        {"final_level_hard_xp71_l3_lp1", 71, 1, 5, "reset", 0},
        {"newgame_normal_xp63_l3_lp1", 63, 1, 1, "newgame", 0},
        {"newgame_hard_xp63_l2_lp0", 63, 0, 1, "newgame", 1},
        {"huge_xp_l20_lp3", 100000, 0, 1, "reset", 0},
    };
    std::vector<std::string> reset_rows;
    for (const ResetCase& c : reset_cases) {
        session::ProgressSnapshot s;
        s.total_xp = c.total_xp;
        s.player_level = 7;
        s.lp = 3;
        s.max_lp = 4;
        s.difficulty = c.stored_diff ? scoring::Difficulty::Hard
                                     : scoring::Difficulty::Normal;
        s.current_game_level = c.current_game_level;
        s.run_alcohol_consumed = 9;
        s.fam_won = false;
        s.start_new_game = false;
        session::MemoryProgressService svc(s);
        if (std::string(c.via) == "newgame") {
            svc.start_new_game_with_difficulty(c.newgame_diff
                                                   ? scoring::Difficulty::Hard
                                                   : scoring::Difficulty::Normal);
        } else {
            svc.reset_progress_for_new_game();
        }
        const auto& o = svc.snapshot();
        reset_rows.push_back(
            "{\"name\":" + js(c.name) + ",\"input\":{\"total_xp\":" +
            std::to_string(c.total_xp) + ",\"stored_difficulty\":" +
            std::to_string(c.stored_diff) + ",\"current_game_level\":" +
            std::to_string(c.current_game_level) + ",\"via\":" + js(c.via) +
            ",\"newgame_difficulty\":" + std::to_string(c.newgame_diff) +
            "},\"observed\":{\"total_xp\":" + std::to_string(o.total_xp) +
            ",\"player_level\":" + std::to_string(o.player_level) +
            ",\"lp\":" + std::to_string(o.lp) + ",\"max_lp\":" +
            std::to_string(o.max_lp) + ",\"difficulty\":" +
            std::to_string(static_cast<int>(o.difficulty)) +
            ",\"current_game_level\":" + std::to_string(o.current_game_level) +
            ",\"run_alcohol_consumed\":" +
            std::to_string(o.run_alcohol_consumed) + ",\"fam_won\":" +
            jb(o.fam_won) + ",\"start_new_game\":" + jb(o.start_new_game) +
            ",\"reset_count\":" + std::to_string(svc.reset_count()) +
            ",\"new_game_count\":" + std::to_string(svc.new_game_count()) +
            ",\"save_count\":" + std::to_string(svc.save_count()) + "}}");
    }

    struct BattleCase {
        const char* name;
        int total_xp;
        int player_level;
        int lp;
        int max_lp;
        int stored_diff;
        int current_game_level;
        int run_alcohol_consumed;
        int amount;
    };
    const BattleCase battle_cases[] = {
        {"early_zero_clears_run_alcohol", 63, 3, 1, 1, 0, 1, 7, 0},
        {"negative_amount_clamps_zero", 10, 1, 0, 0, 0, 1, 3, -50},
        {"below_level2_no_levelup", 0, 1, 0, 0, 0, 1, 0, 29},
        {"level_up_normal_to_l2_lp0", 0, 1, 0, 0, 0, 1, 0, 30},
        {"level_up_normal_to_l3_lp1", 0, 1, 0, 0, 0, 1, 0, 63},
        {"hard_xp63_to_l2_lp0", 0, 1, 0, 0, 1, 1, 0, 63},
        {"hard_xp71_to_l3_lp1", 0, 1, 0, 0, 1, 1, 0, 71},
        {"final_level_forces_hard_xp63_l2", 0, 1, 0, 0, 0, 5, 0, 63},
        {"final_level_hard_l6_lp2", 141, 5, 1, 1, 0, 5, 0, 81},
        {"lp_carry_clamped_old_lp", 141, 5, 3, 1, 0, 1, 0, 45},
        {"lp_carry_gain", 63, 3, 0, 1, 0, 1, 0, 123},
        {"cross_band_to_l10_lp3", 349, 9, 2, 2, 0, 1, 0, 64},
        {"no_level_up_at_max_stays", 5000, 20, 3, 3, 0, 1, 0, 100},
        {"stored_level_not_lowered", 0, 10, 3, 3, 0, 1, 0, 5},
        {"run_alcohol_cleared_positive", 0, 1, 0, 0, 0, 1, 5, 10},
        {"int_max_clamp", 2147483000, 1, 0, 0, 0, 1, 0, 1000},
    };
    std::vector<std::string> battle_rows;
    for (const BattleCase& c : battle_cases) {
        session::ProgressSnapshot s;
        s.total_xp = c.total_xp;
        s.player_level = c.player_level;
        s.lp = c.lp;
        s.max_lp = c.max_lp;
        s.difficulty = c.stored_diff ? scoring::Difficulty::Hard
                                     : scoring::Difficulty::Normal;
        s.current_game_level = c.current_game_level;
        s.run_alcohol_consumed = c.run_alcohol_consumed;
        session::MemoryProgressService svc(s);
        const int returned_total_xp = svc.add_battle_xp(c.amount);
        const auto& o = svc.snapshot();
        const auto& r = svc.last_battle_xp();
        battle_rows.push_back(
            "{\"name\":" + js(c.name) + ",\"input\":{\"total_xp\":" +
            std::to_string(c.total_xp) + ",\"player_level\":" +
            std::to_string(c.player_level) + ",\"lp\":" + std::to_string(c.lp) +
            ",\"max_lp\":" + std::to_string(c.max_lp) +
            ",\"stored_difficulty\":" + std::to_string(c.stored_diff) +
            ",\"current_game_level\":" + std::to_string(c.current_game_level) +
            ",\"run_alcohol_consumed\":" +
            std::to_string(c.run_alcohol_consumed) + ",\"amount\":" +
            std::to_string(c.amount) + "},\"returned_total_xp\":" +
            std::to_string(returned_total_xp) + ",\"observed\":{\"total_xp\":" +
            std::to_string(o.total_xp) + ",\"player_level\":" +
            std::to_string(o.player_level) + ",\"lp\":" + std::to_string(o.lp) +
            ",\"max_lp\":" + std::to_string(o.max_lp) +
            ",\"run_alcohol_consumed\":" +
            std::to_string(o.run_alcohol_consumed) + "},\"result\":{\"total_xp\":" +
            std::to_string(r.total_xp) + ",\"has_effective_xp\":" +
            jb(r.has_effective_xp) + ",\"effective_xp\":" +
            std::to_string(r.effective_xp) + ",\"level\":" +
            std::to_string(r.level) + ",\"leveled_up\":" + jb(r.leveled_up) +
            "}}");
    }

    if (!first) out += ",\n";
    first = false;
    out += "  \"lp\": {\n";
    out += "    \"ctor_defaults\": {\"snapshot\":{\"coin\":" +
           std::to_string(snap_default.coin) + ",\"lp\":" +
           std::to_string(snap_default.lp) + ",\"max_lp\":" +
           std::to_string(snap_default.max_lp) + ",\"total_xp\":" +
           std::to_string(snap_default.total_xp) + ",\"player_level\":" +
           std::to_string(snap_default.player_level) +
           ",\"current_game_level\":" +
           std::to_string(snap_default.current_game_level) +
           ",\"run_alcohol_consumed\":" +
           std::to_string(snap_default.run_alcohol_consumed) +
           ",\"difficulty\":" +
           std::to_string(static_cast<int>(snap_default.difficulty)) +
           ",\"fam_won\":" + jb(snap_default.fam_won) +
           ",\"start_new_game\":" + jb(snap_default.start_new_game) +
           ",\"save_exists\":" + jb(snap_default.save_exists) +
           "},\"service\":{\"get_lp\":" + std::to_string(svc_default.get_lp()) +
           ",\"max_lp\":" + std::to_string(svc_default.max_lp()) +
           ",\"total_xp\":" + std::to_string(svc_default.total_xp()) +
           ",\"player_level\":" + std::to_string(svc_default.player_level()) +
           ",\"current_game_level\":" +
           std::to_string(svc_default.current_game_level()) +
           ",\"difficulty\":" +
           std::to_string(static_cast<int>(svc_default.difficulty())) +
           ",\"run_alcohol_consumed\":" +
           std::to_string(svc_default.get_run_alcohol_consumed()) + "}},\n";
    out += "    \"level_rows\": " + jarr_str(level_rows) + ",\n";
    out += "    \"reset_cases\": [" + [&]() {
        std::string s;
        for (std::size_t i = 0; i < reset_rows.size(); ++i) {
            if (i) s += ",";
            s += reset_rows[i];
        }
        return s;
    }() + "],\n";
    out += "    \"battle_xp_cases\": [" + [&]() {
        std::string s;
        for (std::size_t i = 0; i < battle_rows.size(); ++i) {
            if (i) s += ",";
            s += battle_rows[i];
        }
        return s;
    }() + "]\n";
    out += "  }";
}

}  // namespace

int main(int argc, char** argv) {
    std::string json_out;
    for (int i = 1; i < argc; ++i) {
        if (std::string(argv[i]) == "--json-out" && i + 1 < argc) {
            json_out = argv[++i];
        }
    }
    std::string out = "{\n  \"schema\": \"fix12c.agent40.host_witness.v1\",\n";
    bool first = true;
    emit_f6_section(out, first);
    emit_lp_section(out, first);
    out += "\n}\n";

    if (!json_out.empty()) {
        std::ofstream fh(json_out, std::ios::binary);
        if (!fh) {
            std::cerr << "cannot write " << json_out << "\n";
            return 2;
        }
        fh << out;
        fh.close();
    } else {
        std::cout << out;
    }
    return 0;
}
