#include <algorithm>
#include <filesystem>
#include <fstream>
#include <map>
#include <string>
#include <vector>

#include "playthrough/playthrough.h"
#include "test_framework.h"
#include "ui/runtime/ui_json.h"

namespace {

namespace fs = std::filesystem;

struct ParsedTrace {
    bool ok = false;
    std::string error;
    std::vector<dg::ui::JsonValue> records;
};

ParsedTrace parse_trace(const std::string& text) {
    ParsedTrace out;
    std::size_t pos = 0;
    while (pos < text.size()) {
        const std::size_t nl = text.find('\n', pos);
        if (nl == std::string::npos) {
            out.error = "trace does not end with a newline";
            return out;
        }
        const std::string line = text.substr(pos, nl - pos);
        pos = nl + 1;
        if (line.empty()) {
            out.error = "empty trace line";
            return out;
        }
        dg::ui::JsonValue rec;
        std::string err;
        if (!dg::ui::parse_json(line, &rec, &err)) {
            out.error = "parse error: " + err;
            return out;
        }
        out.records.push_back(std::move(rec));
    }
    out.ok = true;
    return out;
}

bool has_screen(const std::vector<std::string>& screens, const std::string& s) {
    return std::find(screens.begin(), screens.end(), s) != screens.end();
}

std::string read_binary(const fs::path& p) {
    std::ifstream in(p, std::ios::binary);
    if (!in) {
        return {};
    }
    return std::string((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
}

}  // namespace

TEST_CASE("playthrough.compose_full_flow") {
    const fs::path base = fs::temp_directory_path() / "dg_p20_playthrough_test_a";
    std::error_code ec;
    fs::remove_all(base, ec);

    dg::playthrough::PlaythroughOptions opt;
    opt.repo_root = DG_PLAYTHROUGH_REPO_ROOT;
    opt.output_dir = (base / "out").string();
    opt.reset_save_dir = true;
    const auto result = dg::playthrough::run_playthrough(opt);
    CHECK(result.ok);
    if (!result.ok) {
        CHECK_EQ(result.error, std::string());
        return;
    }
    CHECK(result.records > 500);
    CHECK(result.body_records + 2 == result.records);
    CHECK_EQ(result.final_screen, std::string("load"));
    CHECK(result.final_tick >= 2674);
    CHECK(has_screen(result.screens, "boot"));
    CHECK(has_screen(result.screens, "title"));
    CHECK(has_screen(result.screens, "menu"));
    CHECK(has_screen(result.screens, "bar_round"));
    CHECK(has_screen(result.screens, "search"));
    CHECK(has_screen(result.screens, "result"));
    CHECK(has_screen(result.screens, "save"));
    CHECK(has_screen(result.screens, "load"));
    CHECK(has_screen(result.screens, "settings"));
    CHECK(result.trace_text.find('\r') == std::string::npos);
    CHECK(!result.trace_text.empty() && result.trace_text.back() == '\n');
    CHECK_EQ(result.trace_sha256.size(), static_cast<std::size_t>(64));

    const ParsedTrace parsed = parse_trace(result.trace_text);
    CHECK(parsed.ok);
    if (parsed.ok) {
        CHECK(!parsed.records.empty());
        if (!parsed.records.empty()) {
            const auto& header = parsed.records.front();
            CHECK_EQ(header.get_string("type", ""), std::string("header"));
            CHECK_EQ(header.get_string("schema", ""), std::string("dg-parity-trace-v1"));
            CHECK_EQ(header.get_string("source", ""), std::string("port"));
            CHECK_EQ(header.get_number("tick_rate", 0), 60.0);
            const auto& summary = parsed.records.back();
            CHECK_EQ(summary.get_string("type", ""), std::string("summary"));
            CHECK_EQ(summary.get_string("result", ""), std::string("ok"));
            CHECK_EQ(summary.get_string("final_screen", ""), std::string("load"));
            CHECK(summary.find("counters") != nullptr);
        }
        long long last_tick = -1;
        int summaries = 0;
        int save_records = 0;
        int save_digest_records = 0;
        int state_records = 0;
        int audio_records = 0;
        int victory_coin_events = 0;
        int victory_coin_scores = 0;
        int growth_result_events = 0;
        std::map<std::string, int> audio_by_cue;
        for (std::size_t i = 0; i < parsed.records.size(); ++i) {
            const auto& rec = parsed.records[i];
            const std::string type = rec.get_string("type", "");
            if (i > 0) {
                const long long tick = static_cast<long long>(rec.get_number("tick", -1));
                CHECK(tick >= last_tick);
                last_tick = tick;
            }
            if (type == "summary") {
                ++summaries;
                CHECK(i + 1 == parsed.records.size());
                if (i + 1 == parsed.records.size()) {
                    const auto* counters = rec.find("counters");
                    CHECK(counters != nullptr);
                    if (counters != nullptr) {
                        CHECK_EQ(counters->get_number("audio_cue_records", 0), 14.0);
                        CHECK_EQ(counters->get_number("audio_cue_bgm", 0), 5.0);
                        CHECK_EQ(counters->get_number("audio_cue_one_shot", 0), 9.0);
                        CHECK_EQ(counters->get_number("audio_cue_scripts", 0), 5.0);
                        // Post-p86 merged controller (p20 base + p86 scoring):
                        // 559-entry session trace, recovered victory-coin
                        // default (no synthetic 100-coin hook), 4 status rows.
                        CHECK_EQ(counters->get_number("body_records", 0), 730.0);
                        CHECK_EQ(counters->get_number("records", 0), 732.0);
                        CHECK_EQ(counters->get_number("final_tick", 0), 2674.0);
                        CHECK_EQ(counters->get_number("session_entries", 0), 559.0);
                        CHECK_EQ(counters->get_number("session_ticks", 0), 32.0);
                        CHECK_EQ(counters->get_string("session_trace_hash", ""),
                                 std::string("f142f4eacaa64e57"));
                        CHECK_EQ(counters->get_number("result_bound", 0), 37.0);
                        CHECK_EQ(counters->get_number("result_status_rows", 0), 4.0);
                        CHECK_EQ(counters->get_number("save_profile_bytes", 0), 5752.0);
                        CHECK_EQ(counters->get_number("save_system_bytes", 0), 1869.0);
                        CHECK_EQ(counters->get_number("save_settings_bytes", 0), 464.0);
                    }
                }
            } else if (type == "event") {
                const std::string name = rec.get_string("name", "");
                if (name == "victory_coin") {
                    ++victory_coin_events;
                    CHECK_EQ(rec.get_string("detail", ""),
                             std::string("base=0 coins=0 resolved=true unresolved="));
                } else if (name == "growth_transition") {
                    const auto* data = rec.find("data");
                    CHECK(data != nullptr);
                    if (data != nullptr) {
                        CHECK_EQ(data->get_number("status_rows", 0), 4.0);
                        CHECK_EQ(data->get_number("bound", 0), 37.0);
                        CHECK_EQ(data->get_number("xp_granted", 0), 0.0);
                        CHECK_EQ(data->get_number("ticks_executed", 0), 1.0);
                    }
                    ++growth_result_events;
                }
            } else if (type == "score") {
                if (rec.get_string("reason", "") == "bust_bartender_victory_coin") {
                    ++victory_coin_scores;
                    CHECK_EQ(rec.get_string("target", ""), std::string("coins"));
                    CHECK_EQ(rec.get_number("delta", -1), 0.0);
                    CHECK_EQ(rec.get_number("value", -1), 0.0);
                }
            } else if (type == "save") {
                ++save_records;
                CHECK_EQ(rec.get_string("result", ""), std::string("ok"));
                const std::string sha = rec.get_string("sha256", "");
                if (!sha.empty()) {
                    ++save_digest_records;
                    CHECK_EQ(sha.size(), static_cast<std::size_t>(64));
                }
            } else if (type == "state") {
                ++state_records;
            } else if (type == "audio") {
                ++audio_records;
                const std::string action = rec.get_string("action", "");
                CHECK(action == "play" || action == "one_shot");
                const std::string cue = rec.get_string("cue", "");
                CHECK(!cue.empty());
                CHECK(!rec.get_string("channel", "").empty());
                CHECK(rec.find("tick") != nullptr);
                CHECK(rec.find("data") == nullptr);
                ++audio_by_cue[cue];
            }
        }
        CHECK_EQ(summaries, 1);
        CHECK_EQ(save_records, 8);
        CHECK_EQ(save_digest_records, 6);
        CHECK(state_records >= 10);
        CHECK_EQ(audio_records, 14);
        CHECK_EQ(victory_coin_events, 1);
        CHECK_EQ(victory_coin_scores, 1);
        CHECK_EQ(growth_result_events, 1);
        // Real recovered cue values from analysis/parity/p20_av_cue_table.json.
        CHECK_EQ(audio_by_cue["bgm/bgm010"], 1);
        CHECK_EQ(audio_by_cue["se/ArtNext"], 2);
        CHECK_EQ(audio_by_cue["bgm/bgm070"], 1);
        CHECK_EQ(audio_by_cue["se/CloseBarDoor"], 1);
        CHECK_EQ(audio_by_cue["se/JustLocked"], 1);
        CHECK_EQ(audio_by_cue["me/me002"], 1);
        CHECK_EQ(audio_by_cue["bgm/bgm130"], 2);
        CHECK_EQ(audio_by_cue["me/me004"], 2);
        CHECK_EQ(audio_by_cue["se/Playerlimit"], 1);
        CHECK_EQ(audio_by_cue["bgm/bgm200"], 1);
        CHECK_EQ(audio_by_cue["se/Blackout"], 1);
    }

    // Save files written by the recovered p73 GVAS/INI serializers must carry
    // the recovered formats and be byte-stable across a second run.
    const fs::path profile = base / "out" / "save_state" / "GameData.sav";
    const fs::path system = base / "out" / "save_state" / "SystemData.sav";
    const fs::path settings = base / "out" / "save_state" / "GameUserSettings.ini";
    CHECK(fs::exists(profile));
    CHECK(fs::exists(system));
    CHECK(fs::exists(settings));
    const std::string profile_bytes = read_binary(profile);
    const std::string system_bytes = read_binary(system);
    const std::string settings_bytes = read_binary(settings);
    CHECK(profile_bytes.size() > 1800);
    CHECK_EQ(system_bytes.size(), static_cast<std::size_t>(1869));
    CHECK(!settings_bytes.empty());
    CHECK_EQ(profile_bytes.substr(0, 4), std::string("GVAS"));
    CHECK_EQ(system_bytes.substr(0, 4), std::string("GVAS"));
    CHECK(settings_bytes.find("[/Script/Bacchus.BCS_GameUserSettings]") !=
          std::string::npos);
    CHECK(settings_bytes.find("SoundVolumeMaster=100") != std::string::npos);

    dg::playthrough::PlaythroughOptions opt2 = opt;
    opt2.output_dir = (base / "out2").string();
    const auto result2 = dg::playthrough::run_playthrough(opt2);
    CHECK(result2.ok);
    CHECK_EQ(result2.trace_sha256, result.trace_sha256);
    CHECK_EQ(result2.trace_text, result.trace_text);
    CHECK_EQ(result2.records, result.records);
    CHECK_EQ(profile_bytes, read_binary(base / "out2" / "save_state" / "GameData.sav"));
    CHECK_EQ(system_bytes, read_binary(base / "out2" / "save_state" / "SystemData.sav"));
    CHECK_EQ(settings_bytes, read_binary(base / "out2" / "save_state" / "GameUserSettings.ini"));

    std::string err;
    CHECK(dg::playthrough::write_playthrough_trace(result, (base / "written").string(), &err));
    CHECK(err.empty());
    CHECK_EQ(read_binary(base / "written" / "trace.jsonl"), result.trace_text);
}

TEST_CASE("playthrough.option_validation") {
    dg::playthrough::PlaythroughOptions bad;
    bad.repo_root = (fs::temp_directory_path() / "dg_p20_missing_repo_root").string();
    const auto result = dg::playthrough::run_playthrough(bad);
    CHECK(!result.ok);
    CHECK(!result.error.empty());
}
