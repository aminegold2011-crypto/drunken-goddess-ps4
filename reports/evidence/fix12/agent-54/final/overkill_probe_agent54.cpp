// fix12 helper agent-54: independent runtime witness for the IsFamOverkill
// player-busted (+0x120) gate on a candidate tree.
//
// Drives the candidate's real MainGameSession through the public API (Rig from
// tests/gameplay/session_test_helpers.h) in a Cheer where both Player and Fam
// bust, with Fam overflow >= Rule.OverkillAlcoholMargin (+0xec, CDO 10).
// Original exe: IsFamOverkill 0x144df26b0 -> 0x144df273c cmp byte [rdx+0x120],0
// (player status busted flag) => false when player busted; CalcVictoryCoinReward
// 0x144ded2b0 calls it at 0x144ded350 and only adds +OverkillCoinPerAlcohol*excess
// (0x144ded359+) when it returns true.
#include <cstdio>
#include <string>
#include <vector>

#include "session_test_helpers.h"

using namespace dg::gameplay::session;
using namespace dg::test::session_helpers;

namespace {

bool wanted_action(const std::string& a) {
    return a == "overkill" || a == "busted_select" || a == "victory_coin" ||
           a == "add_coin" || a == "script" || a == "script_command" ||
           a == "script_completed" || a == "transition" || a == "enter";
}

std::string q(const std::string& in) {
    std::string out = "\"";
    for (char c : in) {
        if (c == '"' || c == '\\') {
            out.push_back('\\');
            out.push_back(c);
        } else if (c == '\n') {
            out += "\\n";
        } else if (c == '\r') {
            out += "\\r";
        } else if (c == '\t') {
            out += "\\t";
        } else if (static_cast<unsigned char>(c) < 0x20) {
            char buf[8];
            std::snprintf(buf, sizeof(buf), "\\u%04x", static_cast<unsigned char>(c));
            out += buf;
        } else {
            out.push_back(c);
        }
    }
    out += "\"";
    return out;
}

struct ProbeResult {
    std::string name;
    std::string state_after_enter;
    bool player_busted = false;
    bool fam_busted = false;
    std::string outcome;
    int overkill_excess = -1;
    int battle_alcohol_score = -1;
    int coin_before = -1;
    int coin_after_pump = -1;
    int last_coin_delta = -1;
    bool has_overkill_true = false;
    bool has_overkill_false = false;
    bool has_base_112 = false;
    bool has_base_62 = false;
    std::vector<std::string> filtered;
};

void collect(const SessionContext& ctx, std::vector<std::string>& out) {
    for (const SessionTraceEntry& e : ctx.trace) {
        if (!wanted_action(e.action)) {
            continue;
        }
        std::string line = std::to_string(e.sequence) + "|" + std::to_string(e.tick) + "|" +
                           e.action + "|" + e.state;
        if (!e.detail.empty()) {
            line += "|" + e.detail;
        }
        out.push_back(line);
    }
}

ProbeResult run_cheer(bool both_bust_fam_excess_10) {
    ProbeResult r;
    Rig rig({}, false);  // deferred MemoryScriptRunner: async waits for pump
    rig.progress->set_coin(0);
    rig.ctx().active_fam_rule_id = 0;
    rig.ctx().has_miser_soul = false;
    if (both_bust_fam_excess_10) {
        r.name = "bustboth_player_busted_fam_excess_10";
        // Rule 0 drink 10 adds +1 to both actors:
        // Player 14/14 + 1 = 15/14 (busted); Fam 15/6 + 1 = 16/6 (excess 10).
        rig.ctx().player_intoxication = 14;
        rig.ctx().player_alcohol_max = 14;
        rig.ctx().fam_intoxication = 15;
        rig.ctx().fam_alcohol_max = 6;
    } else {
        r.name = "bustbartender_player_alive_fam_excess_10_control";
        // Player 10/14 + 1 = 11/14 (alive); Fam 15/6 + 1 = 16/6 (excess 10, busted).
        rig.ctx().player_intoxication = 10;
        rig.ctx().player_alcohol_max = 14;
        rig.ctx().fam_intoxication = 15;
        rig.ctx().fam_alcohol_max = 6;
    }
    rig.ctx().player_drink_id = 10;
    rig.ctx().fam_drink_id = 10;
    rig.enter(StateIndex::Cheer);
    const SessionContext& after_enter = rig.ctx();
    r.state_after_enter = std::string(rig.machine.top_name());
    r.player_busted = after_enter.last_player_busted;
    r.fam_busted = after_enter.last_fam_busted;
    r.outcome = after_enter.last_bust_outcome;
    r.overkill_excess = after_enter.overkill_excess;
    r.battle_alcohol_score = after_enter.battle_alcohol_score;
    r.coin_before = rig.progress->coin();
    rig.session.pump(rig.machine);
    rig.step();
    const SessionContext& done = rig.ctx();
    r.coin_after_pump = rig.progress->coin();
    r.last_coin_delta = done.last_coin_delta;
    collect(done, r.filtered);
    for (const std::string& line : r.filtered) {
        if (line.find("|overkill|") != std::string::npos) {
            if (line.find("overkill=true") != std::string::npos) r.has_overkill_true = true;
            if (line.find("overkill=false") != std::string::npos) r.has_overkill_false = true;
        }
        if (line.find("|victory_coin|") != std::string::npos) {
            if (line.find("base=112") != std::string::npos) r.has_base_112 = true;
            if (line.find("base=62") != std::string::npos) r.has_base_62 = true;
        }
    }
    return r;
}

}  // namespace

int main(int argc, char** argv) {
    std::string out_path;
    for (int i = 1; i + 1 < argc; i += 2) {
        if (std::string(argv[i]) == "--out") {
            out_path = argv[i + 1];
        }
    }
    ProbeResult a = run_cheer(true);
    ProbeResult b = run_cheer(false);

    std::string body;
    body += "{\n  \"probe\": \"fix12_agent54_overkill_player_busted_runtime_probe_v1\",\n";
    body += "  \"scenarios\": [\n";
    ProbeResult* all[2] = {&a, &b};
    for (int i = 0; i < 2; ++i) {
        ProbeResult& s = *all[i];
        body += "    {\n";
        body += "      \"name\": " + q(s.name) + ",\n";
        body += "      \"state_after_enter\": " + q(s.state_after_enter) + ",\n";
        body += "      \"last_player_busted\": " + std::string(s.player_busted ? "true" : "false") + ",\n";
        body += "      \"last_fam_busted\": " + std::string(s.fam_busted ? "true" : "false") + ",\n";
        body += "      \"last_bust_outcome\": " + q(s.outcome) + ",\n";
        body += "      \"overkill_excess\": " + std::to_string(s.overkill_excess) + ",\n";
        body += "      \"battle_alcohol_score\": " + std::to_string(s.battle_alcohol_score) + ",\n";
        body += "      \"coin_before_pump\": " + std::to_string(s.coin_before) + ",\n";
        body += "      \"coin_after_pump\": " + std::to_string(s.coin_after_pump) + ",\n";
        body += "      \"last_coin_delta\": " + std::to_string(s.last_coin_delta) + ",\n";
        body += "      \"overkill_true_seen\": " + std::string(s.has_overkill_true ? "true" : "false") + ",\n";
        body += "      \"overkill_false_seen\": " + std::string(s.has_overkill_false ? "true" : "false") + ",\n";
        body += "      \"victory_coin_base_112_seen\": " + std::string(s.has_base_112 ? "true" : "false") + ",\n";
        body += "      \"victory_coin_base_62_seen\": " + std::string(s.has_base_62 ? "true" : "false") + ",\n";
        body += "      \"trace\": [\n";
        for (std::size_t j = 0; j < s.filtered.size(); ++j) {
            body += "        " + q(s.filtered[j]) + (j + 1 < s.filtered.size() ? "," : "") + "\n";
        }
        body += "      ]\n";
        body += "    }" + std::string(i == 0 ? "," : "") + "\n";
    }
    body += "  ]\n}\n";

    if (!out_path.empty()) {
        FILE* f = std::fopen(out_path.c_str(), "wb");
        if (f == nullptr) {
            std::fprintf(stderr, "cannot write %s\n", out_path.c_str());
            return 2;
        }
        std::fwrite(body.data(), 1, body.size(), f);
        std::fclose(f);
    }
    std::printf("%s", body.c_str());
    return 0;
}
