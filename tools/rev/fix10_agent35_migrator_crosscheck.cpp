// fix10 (agent-35) C++ cross-check probe for the legacy DGRS -> BCS migrator.
//
// Two modes:
//   gen-legacy <legacy_root> <v2|v1|empty>
//       Writes a real legacy wave 1-4 PS4 save tree (DGRS container files) with
//       the candidate's C++ legacy stores (ProfileStore / ChallengeStore /
//       SystemStore / GameUserSettingsStore). This proves the migrator input
//       fixtures are produced by the port's own legacy codec, not a Python
//       re-implementation.
//   verify-bcs <bcs_root> [--compat-v3]
//       Reads the migrator's BCS outputs with the candidate's C++ dg_save
//       codec: generic GVAS parse + byte-exact re-serialize, property order /
//       types, SaveDataVersion, typed loader (load_bcs_savegame_file /
//       load_bcs_system_save_file for SaveDataVersion<=3 compatibility mode),
//       and GameUserSettings.ini parse + typed INI decode.
//
// Build (from repo root, against a built candidate tree):
//   g++ -std=c++17 -O1 -I src/save/include tools/rev/fix10_agent35_migrator_crosscheck.cpp \
//       -L <build>/lib -ldg_save -o <out>/fix10_agent35_migrator_crosscheck.exe
//
// Output: single-line JSON on stdout; exit 0 = probe ran (JSON carries
// per-check booleans), exit 2 = probe could not run.

#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "dg/save/bcs_save.hpp"
#include "dg/save/bcs_settings_ini.hpp"
#include "dg/save/game_user_settings.hpp"
#include "dg/save/gameplay.hpp"
#include "dg/save/gvas.hpp"

namespace fs = std::filesystem;
using namespace dg::save;

namespace {

std::string json_escape(const std::string& in) {
    std::string out;
    out.reserve(in.size() + 8);
    for (unsigned char c : in) {
        switch (c) {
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
                    out.push_back(static_cast<char>(c));
                }
        }
    }
    return out;
}

std::string jstr(const std::string& s) { return "\"" + json_escape(s) + "\""; }

bool read_file(const fs::path& p, std::string& out) {
    std::ifstream f(p, std::ios::binary);
    if (!f) return false;
    std::ostringstream ss;
    ss << f.rdbuf();
    out = ss.str();
    return true;
}

// ---------------------------------------------------------------------------
// gen-legacy
// ---------------------------------------------------------------------------

ProfileSave make_profile() {
    ProfileSave p;
    p.last_saved_time = "2027-01-01T03:17:34.664Z";
    p.clear_round_index = 3;
    p.unlocked_drink_ids = {"1", "2", "3", "4"};
    p.current_skill_item_ids = {"10", "20"};
    p.achieved_ending_ids = {"100", "200"};
    p.ending_ids_reached_this_run = {"1", "2"};
    p.acquired_tip_ids = {"TipA", "TipB"};
    p.read_tip_ids = {"TipB", "TipC"};
    p.seen_painting_ids = {"P1", "P2"};
    p.owned_key_item_ids = {"Key1", "Key2"};
    p.ever_acquired_key_item_ids = {"Key1", "Key2", "Key3"};
    p.pending_next_round_soul_ids = {"Soul1", "Soul2"};
    p.recent_acquired_soul_ids = {"Soul2", "Soul3"};
    p.acquired_soul_counts = {{"Soul1", 2}, {"Soul2", 5}};
    p.each_round_win_counts = {{"1", 1}, {"2", 2}, {"10", 3}};
    p.search.in_progress = true;
    p.search.win = false;
    p.search.player_alcohol = 45.9;
    p.search.fam_alcohol = 12.0;
    p.search.remaining_search_count = 2;
    p.search.max_search_count = 5;
    p.search.lock_drink = "Mojito";
    p.search.reset_glass_location = true;
    p.search.soul_assignments = {{"Bar1", "Soul1"}, {"Bar2", "Soul2"}};
    p.search.rabbit_spot_name = "SpotA";
    p.search.rabbit_found = true;
    p.search.rabbit_assignments = {{"SpotA", "Memo1", true}, {"SpotB", "Memo2", false}};
    p.search.fam_room_documents_read = true;
    p.search.bar_drink_used = true;
    p.has_seen_fam_rule_suggest = true;
    p.has_seen_drink_deck_help = true;
    p.has_seen_first_play_help = false;
    p.has_seen_level_help = true;
    p.has_seen_fam_trick_help = false;
    p.has_acquired_rabbit_memo = true;
    p.has_pressed_challenge_button = true;
    p.one_night_count = 5;
    p.coins = 1234;
    p.player_level = 7;
    p.total_xp = 8910;
    p.run_alcohol_consumed = 12.75;
    p.game_level = 4;
    p.level_win_count = 9;
    p.skill_item_ranks = {{"10", 1}, {"20", 3}};
    p.seen_skill_ranks = {{"10", 1}, {"20", 2}};
    p.has_won_against_fam = true;
    p.bar_drink_bonus_pending = true;
    p.fam_room_morning_talk_pending = false;
    p.fam_in_room = true;
    return p;
}

ChallengeSave make_challenge() {
    ChallengeSave c;
    c.last_saved_time = "2027-01-01T03:17:34.664Z";
    c.max_started_internal_level = 5;
    c.battle_round = 2;
    c.battle_uses_level4 = true;
    c.bgm_game_level = 3;
    return c;
}

SystemSave make_system() {
    SystemSave s;
    s.language = "en";
    s.no_language_select = false;
    s.boot_flow_played = true;
    s.last_window_title = "Drunken Goddess Reflux";
    return s;
}

GameUserSettings make_settings_v2() {
    GameUserSettings s = default_game_user_settings();
    s.text_speed_type = kTextSpeedFast;
    s.sound_volume_master = 80;
    s.sound_volume_bgm = 70;
    s.sound_volume_se = 60;
    s.sound_volume_voice = 90;
    s.look_sensitivity_mouse = 2.5;
    s.look_sensitivity_gamepad = 1.75;
    s.special_screen_effect = true;
    s.search_field_of_view = 95.5;
    s.search_move_speed_percent = 110.0;
    s.invert_look_y_mouse = true;
    s.invert_look_y_gamepad = false;
    s.move_key_preset = 0;
    s.borderless_render_resolution = kResolution1080p;
    s.dialogue_text_speed_scale = 1.25;
    s.dialogue_ignore_user_text_speed = false;
    s.bacchus_defaults_applied = true;
    s.move_key_preset_initialized = true;
    s.key_mappings = {{"W", "Up", "Z"}};
    s.key_swaps = {{"A", "B"}};
    s.auto_select_layout_keys = true;
    s.frame_rate_index = 2;
    s.window_mode_index = 1;
    s.quality_index = 3;
    s.resolution_size_x = 1920;
    s.resolution_size_y = 1080;
    s.last_user_confirmed_resolution_size_x = 1920;
    s.last_user_confirmed_resolution_size_y = 1080;
    s.preferred_fullscreen_mode = 0;
    s.frame_rate_limit = 60.0;
    s.use_vsync = true;
    s.audio_quality_level = 2;
    s.use_dynamic_resolution = false;
    s.last_cpu_benchmark_result = 123.456789;
    s.last_gpu_benchmark_result = -4.5;
    s.language = "en";
    return s;
}

int cmd_gen_legacy(const std::string& root, const std::string& variant) {
    fs::path r(root);
    fs::create_directories(r / "save");
    fs::create_directories(r / "config");
    std::vector<fs::path> written;
    StoreOptions opts;  // defaults: backup enabled, pretty=true

    if (variant == "v2") {
        ProfileStore profile_store((r / "save" / "profile.sav").string(), opts);
        auto pr = profile_store.save(make_profile());
        if (!pr.ok()) {
            std::cerr << "profile save failed: " << pr.error().message << "\n";
            return 2;
        }
        written.push_back(r / "save" / "profile.sav");

        ChallengeStore challenge_store((r / "save" / "challenge.sav").string(), opts);
        auto cr = challenge_store.save(make_challenge());
        if (!cr.ok()) {
            std::cerr << "challenge save failed: " << cr.error().message << "\n";
            return 2;
        }
        written.push_back(r / "save" / "challenge.sav");

        SystemStore system_store((r / "save" / "system.sav").string(), opts);
        auto sr = system_store.save(make_system());
        if (!sr.ok()) {
            std::cerr << "system save failed: " << sr.error().message << "\n";
            return 2;
        }
        written.push_back(r / "save" / "system.sav");

        GameUserSettingsStore settings_store((r / "config" / "settings.sav").string(), opts);
        auto gr = settings_store.save(make_settings_v2());
        if (!gr.ok()) {
            std::cerr << "settings save failed: " << gr.error().message << "\n";
            return 2;
        }
        written.push_back(r / "config" / "settings.sav");

        AchievementsSave ach;
        ach.records["ACH_TEST"] = AchievementRecord{true, "2027-01-01T03:17:34Z", false};
        ach.stats["STAT_TEST"] = AchievementStatRecord{7, 0};
        AchievementsStore ach_store((r / "config" / "achievements.sav").string(), opts);
        auto ar = ach_store.save(ach);
        if (!ar.ok()) {
            std::cerr << "achievements save failed: " << ar.error().message << "\n";
            return 2;
        }
        written.push_back(r / "config" / "achievements.sav");
    } else if (variant == "v1") {
        // Minimal legacy tree: profile only, default-valued (tests defaults).
        ProfileStore minimal_store((r / "save" / "profile.sav").string(), opts);
        ProfileSave minimal = default_profile_save();
        auto mr = minimal_store.save(minimal);
        if (!mr.ok()) {
            std::cerr << "minimal profile save failed: " << mr.error().message << "\n";
            return 2;
        }
        written.push_back(r / "save" / "profile.sav");
    } else if (variant != "empty") {
        std::cerr << "unknown variant " << variant << "\n";
        return 2;
    }

    std::string out = "{\"ok\":true,\"mode\":\"gen-legacy\",\"variant\":" + jstr(variant) +
                      ",\"root\":" + jstr(root) + ",\"files\":[";
    bool first = true;
    for (const auto& p : written) {
        std::string data;
        if (!read_file(p, data)) continue;
        if (!first) out += ",";
        first = false;
        out += "{\"path\":" + jstr(p.filename().string()) + ",\"size\":" +
               std::to_string(data.size()) + "}";
    }
    out += "]}";
    std::cout << out << "\n";
    return 0;
}

// ---------------------------------------------------------------------------
// verify-bcs
// ---------------------------------------------------------------------------

std::string save_value_kind(const GvasProperty* p) {
    if (!p) return "missing";
    return p->type_name();
}

void emit_sav_summary(std::ostream& os, const std::string& name, const fs::path& path,
                      bool compat_v3) {
    os << jstr(name) << ":{";
    std::string data;
    if (!read_file(path, data)) {
        os << "\"present\":false}";
        return;
    }
    os << "\"present\":true,\"size\":" << data.size();
    auto parsed = parse_gvas(data);
    if (!parsed.ok()) {
        os << ",\"parse_ok\":false,\"parse_error_code\":" << jstr(error_code_name(parsed.error().code))
           << ",\"parse_error\":" << jstr(parsed.error().message) << "}";
        return;
    }
    const GvasDocument& doc = parsed.value();
    auto reser = serialize_gvas(doc);
    bool resave_exact = reser.ok() && reser.value() == data;
    os << ",\"parse_ok\":true"
       << ",\"file_version\":" << doc.header.file_version
       << ",\"ue4_version\":" << doc.header.ue4_version
       << ",\"ue5_version\":" << doc.header.ue5_version
       << ",\"engine\":\"" << doc.header.engine_major << "." << doc.header.engine_minor << "."
       << doc.header.engine_patch << "\""
       << ",\"custom_versions\":" << doc.header.custom_versions.size()
       << ",\"class_name\":" << jstr(doc.class_name.text())
       << ",\"trailer_zero\":"
       << ((doc.trailer[0] == 0 && doc.trailer[1] == 0 && doc.trailer[2] == 0 && doc.trailer[3] == 0)
               ? "true"
               : "false")
       << ",\"unknown_props\":" << (doc.has_unknown_properties() ? "true" : "false")
       << ",\"resave_byte_exact\":" << (resave_exact ? "true" : "false")
       << ",\"props\":[";
    for (size_t i = 0; i < doc.properties.size(); ++i) {
        const GvasProperty& p = doc.properties[i];
        if (i) os << ",";
        os << "[" << jstr(p.name_text()) << "," << jstr(p.type_name()) << "]";
    }
    os << "]";

    const GvasProperty* sdv = doc.find("SaveDataVersion");
    if (sdv && sdv->value.kind == GvasKind::Int) {
        os << ",\"save_data_version\":" << sdv->value.int_value;
    } else {
        os << ",\"save_data_version\":null";
    }
    const GvasProperty* culture = doc.find("CultureName");
    if (culture) {
        os << ",\"culture_name\":" << jstr(culture->value.string_value.text());
    }

    // C++ typed loader (candidate policy caps SaveDataVersion at 3).
    if (name == "GameData.sav" || name == "ChallengeData.sav") {
        auto typed = load_bcs_savegame_file(data);
        if (typed.ok()) {
            const BcsSaveGame& g = typed.value().game;
            os << ",\"typed_load\":\"ok\""
               << ",\"unknown_fields\":" << typed.value().unknown_fields.size()
               << ",\"typed\":{"
               << "\"SaveDataVersion\":" << g.save_data_version
               << ",\"ClearRoundIndex\":" << g.clear_round_index
               << ",\"GameLevel\":" << g.game_level
               << ",\"LevelWinCount\":" << g.level_win_count
               << ",\"Coins\":" << g.coins
               << ",\"PlayerLevel\":" << g.player_level
               << ",\"TotalXP\":" << g.total_xp
               << ",\"OneNightCount\":" << g.one_night_count
               << ",\"RunAlcoholConsumed\":" << g.run_alcohol_consumed
               << ",\"AlcoholMax\":" << g.alcohol_max
               << ",\"LastSavedTime\":" << g.last_saved_time
               << ",\"UnlockedDrinkCount\":" << g.unlocked_drink_ids.size()
               << ",\"SeenSkillRanksSize\":" << g.seen_skill_ranks.size()
               << ",\"ChallengeMaxStartedInternalLevel\":" << g.challenge_max_started_internal_level
               << ",\"ChallengeBattleRound\":" << g.challenge_battle_round
               << ",\"bChallengeBattleUsesLevel4\":"
               << (g.challenge_battle_uses_level4 ? "true" : "false")
               << ",\"ChallengeBGMGameLevel\":" << g.challenge_bgm_game_level
               << ",\"SearchState\":{"
               << "\"bInProgress\":" << (g.search_state.in_progress ? "true" : "false")
               << ",\"bWin\":" << (g.search_state.win ? "true" : "false")
               << ",\"PlayerAlcohol\":" << g.search_state.player_alcohol
               << ",\"FamAlcohol\":" << g.search_state.fam_alcohol
               << ",\"RemainingSearchCount\":" << g.search_state.remaining_search_count
               << ",\"MaxSearchCount\":" << g.search_state.max_search_count
               << ",\"RabbitSpotName\":" << jstr(g.search_state.rabbit_spot_name)
               << ",\"bRabbitFound\":" << (g.search_state.rabbit_found ? "true" : "false")
               << ",\"SoulAssignments\":" << g.search_state.soul_assignments.size()
               << ",\"RabbitAssignments\":" << g.search_state.rabbit_assignments.size();
            if (!g.search_state.rabbit_assignments.empty()) {
                os << ",\"Rabbit0\":[" << jstr(g.search_state.rabbit_assignments[0].spot_name)
                   << "," << jstr(g.search_state.rabbit_assignments[0].memo_id) << ","
                   << (g.search_state.rabbit_assignments[0].found ? "true" : "false") << "]";
            }
            if (!g.search_state.soul_assignments.empty()) {
                os << ",\"Soul0\":[" << jstr(g.search_state.soul_assignments[0].spot_name) << ","
                   << jstr(g.search_state.soul_assignments[0].soul_id) << "]";
            }
            os << "}}";
            auto resaved = save_bcs_savegame_file(typed.value());
            os << ",\"typed_resave_byte_exact\":"
               << ((resaved.ok() && resaved.value() == data) ? "true" : "false");
        } else {
            os << ",\"typed_load\":\"failed\",\"typed_error_code\":"
               << jstr(error_code_name(typed.error().code)) << ",\"typed_error\":"
               << jstr(typed.error().message);
        }
    } else if (name == "SystemData.sav") {
        auto typed = load_bcs_system_save_file(data);
        if (typed.ok()) {
            os << ",\"typed_load\":\"ok\",\"unknown_fields\":" << typed.value().unknown_fields.size()
               << ",\"typed\":{\"SaveDataVersion\":" << typed.value().data.save_data_version
               << ",\"CultureName\":" << jstr(typed.value().data.culture_name) << "}";
            auto resaved = save_bcs_system_save_file(typed.value());
            os << ",\"typed_resave_byte_exact\":"
               << ((resaved.ok() && resaved.value() == data) ? "true" : "false");
        } else {
            os << ",\"typed_load\":\"failed\",\"typed_error_code\":"
               << jstr(error_code_name(typed.error().code)) << ",\"typed_error\":"
               << jstr(typed.error().message);
        }
    }
    (void)compat_v3;
    os << "}";
}

void emit_ini_summary(std::ostream& os, const fs::path& path) {
    os << "\"GameUserSettings.ini\":{";
    std::string data;
    if (!read_file(path, data)) {
        os << "\"present\":false}";
        return;
    }
    os << "\"present\":true,\"size\":" << data.size()
       << ",\"bom\":" << ((data.size() >= 3 && static_cast<unsigned char>(data[0]) == 0xEF &&
                          static_cast<unsigned char>(data[1]) == 0xBB &&
                          static_cast<unsigned char>(data[2]) == 0xBF)
                             ? "true"
                             : "false");
    // CRLF check: every '\n' must be preceded by '\r'.
    bool crlf_only = true;
    for (size_t i = 0; i < data.size(); ++i) {
        if (data[i] == '\n' && (i == 0 || data[i - 1] != '\r')) crlf_only = false;
    }
    os << ",\"crlf_only\":" << (crlf_only ? "true" : "false");
    auto parsed = IniDocument::parse(data);
    if (!parsed.ok()) {
        os << ",\"parse_ok\":false,\"parse_error\":" << jstr(parsed.error().message) << "}";
        return;
    }
    const IniDocument& doc = parsed.value();
    std::string reser = doc.serialize();
    std::vector<std::string> unknown_keys;
    auto typed = bcs_game_user_settings_from_ini(doc, &unknown_keys);
    os << ",\"parse_ok\":true,\"sections\":" << doc.section_count()
       << ",\"lines\":" << doc.lines.size()
       << ",\"reserialize_byte_exact\":" << (reser == data ? "true" : "false")
       << ",\"unknown_key_count\":" << unknown_keys.size() << ",\"unknown_keys\":[";
    for (size_t i = 0; i < unknown_keys.size(); ++i) {
        if (i) os << ",";
        os << jstr(unknown_keys[i]);
    }
    os << "]";
    if (typed.ok()) {
        const BcsGameUserSettings& s = typed.value();
        os << ",\"typed_load\":\"ok\",\"typed\":{"
           << "\"TextSpeedType\":" << static_cast<int>(s.text_speed_type)
           << ",\"SoundVolumeMaster\":" << s.sound_volume_master
           << ",\"SoundVolumeBGM\":" << s.sound_volume_bgm
           << ",\"SoundVolumeSE\":" << s.sound_volume_se
           << ",\"SoundVolumeVoice\":" << s.sound_volume_voice
           << ",\"LookSensitivityMouse\":" << s.look_sensitivity_mouse
           << ",\"LookSensitivityGamepad\":" << s.look_sensitivity_gamepad
           << ",\"bSpecialScreenEffect\":" << (s.special_screen_effect ? "true" : "false")
           << ",\"SearchFieldOfView\":" << s.search_field_of_view
           << ",\"SearchMoveSpeedPercent\":" << s.search_move_speed_percent
           << ",\"bInvertLookYMouse\":" << (s.invert_look_y_mouse ? "true" : "false")
           << ",\"bInvertLookYGamepad\":" << (s.invert_look_y_gamepad ? "true" : "false")
           << ",\"MoveKeyPreset\":" << jstr(s.move_key_preset)
           << ",\"BorderlessRenderResolution\":[" << s.borderless_render_resolution_x << ","
           << s.borderless_render_resolution_y << "]"
           << ",\"bBacchusDefaultsApplied\":" << (s.bacchus_defaults_applied ? "true" : "false")
           << ",\"bMoveKeyPresetInitialized\":" << (s.move_key_preset_initialized ? "true" : "false")
           << "}";
    } else {
        os << ",\"typed_load\":\"failed\",\"typed_error_code\":"
           << jstr(error_code_name(typed.error().code)) << ",\"typed_error\":"
           << jstr(typed.error().message);
    }
    // Selected raw keys for engine/inherited verification.
    auto raw = [&](const char* key) {
        const IniLine* line = doc.find(kBcsGameUserSettingsIniSection, key);
        return line ? line->value : std::string("<absent>");
    };
    os << ",\"raw\":{"
       << "\"ResolutionSizeX\":" << jstr(raw("ResolutionSizeX"))
       << ",\"ResolutionSizeY\":" << jstr(raw("ResolutionSizeY"))
       << ",\"FullscreenMode\":" << jstr(raw("FullscreenMode"))
       << ",\"FrameRateLimit\":" << jstr(raw("FrameRateLimit"))
       << ",\"LastCPUBenchmarkResult\":" << jstr(raw("LastCPUBenchmarkResult"))
       << ",\"LastGPUBenchmarkResult\":" << jstr(raw("LastGPUBenchmarkResult"))
       << ",\"bUseVSync\":" << jstr(raw("bUseVSync"))
       << ",\"bUseDynamicResolution\":" << jstr(raw("bUseDynamicResolution"))
       << ",\"AudioQualityLevel\":" << jstr(raw("AudioQualityLevel"))
       << ",\"TextSpeedType\":" << jstr(raw("TextSpeedType"))
       << ",\"DialogueTextSpeedScale\":" << jstr(raw("DialogueTextSpeedScale"))
       << ",\"bDialogueIgnoreUserTextSpeed\":" << jstr(raw("bDialogueIgnoreUserTextSpeed"))
       << "}";
    const IniLine* title = doc.find("/Script/Bacchus.BCS_UserSettingsSubsystem", "LastWindowTitle");
    os << ",\"LastWindowTitle\":" << (title ? jstr(title->value) : std::string("null"));
    os << "}";
}

int cmd_verify_bcs(const std::string& root, bool compat_v3) {
    fs::path r(root);
    std::ostringstream os;
    os << "{\"ok\":true,\"mode\":\"verify-bcs\",\"compat_v3\":"
       << (compat_v3 ? "true" : "false") << ",\"root\":" << jstr(root) << ",\"files\":{";
    const std::vector<std::string> names = {"GameData.sav", "ChallengeData.sav", "SystemData.sav"};
    for (size_t i = 0; i < names.size(); ++i) {
        if (i) os << ",";
        emit_sav_summary(os, names[i], r / names[i], compat_v3);
    }
    os << "},";
    emit_ini_summary(os, r / "GameUserSettings.ini");
    os << "}";
    std::cout << os.str() << "\n";
    return 0;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 2) {
        std::cerr << "usage: fix10_agent35_migrator_crosscheck gen-legacy <root> <v2|v1|empty>\n"
                     "       fix10_agent35_migrator_crosscheck verify-bcs <root> [--compat-v3]\n";
        return 2;
    }
    std::string mode = argv[1];
    try {
        if (mode == "gen-legacy") {
            if (argc < 4) {
                std::cerr << "gen-legacy requires <root> <variant>\n";
                return 2;
            }
            return cmd_gen_legacy(argv[2], argv[3]);
        }
        if (mode == "verify-bcs") {
            if (argc < 3) {
                std::cerr << "verify-bcs requires <root>\n";
                return 2;
            }
            bool compat = (argc >= 4 && std::string(argv[3]) == "--compat-v3");
            return cmd_verify_bcs(argv[2], compat);
        }
    } catch (const std::exception& e) {
        std::cerr << "exception: " << e.what() << "\n";
        return 2;
    }
    std::cerr << "unknown mode " << mode << "\n";
    return 2;
}
