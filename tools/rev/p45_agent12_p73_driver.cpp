// Differential-conformance driver for agent-12 p45 helper verification.
//
// Compiled against the p73 (agent-51) dg_save C++ codec sources at test time.
// It is intentionally a thin CLI that prints one compact JSON object per
// invocation so tools/rev/p45_agent12_conformance.py can compare p12 (Python)
// and p73 (C++) byte-for-byte / value-for-value on the same inputs.
//
// Commands:
//   driver gvas <input.sav> [resave_out.sav]
//   driver ini  <input.ini> [serialized_out.ini] [applied_out.ini]
//
// All output goes to stdout as a single JSON line.  Exit code 0 means the
// driver itself ran (even when the codec returned a structured error); exit
// code 2 means bad CLI/IO.

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "dg/save/bcs_save.hpp"
#include "dg/save/bcs_settings_ini.hpp"
#include "dg/save/gvas.hpp"

using namespace dg::save;

namespace {

std::string read_file(const std::string& path, bool& ok) {
    std::ifstream in(path, std::ios::binary);
    if (!in) {
        ok = false;
        return {};
    }
    std::ostringstream ss;
    ss << in.rdbuf();
    ok = true;
    return ss.str();
}

bool write_file(const std::string& path, const std::string& data) {
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    if (!out) return false;
    out.write(data.data(), static_cast<std::streamsize>(data.size()));
    return static_cast<bool>(out);
}

std::string jesc(const std::string& s) {
    std::string out;
    out.reserve(s.size() + 8);
    for (unsigned char c : s) {
        switch (c) {
            case '"': out += "\\\""; break;
            case '\\': out += "\\\\"; break;
            case '\b': out += "\\b"; break;
            case '\f': out += "\\f"; break;
            case '\n': out += "\\n"; break;
            case '\r': out += "\\r"; break;
            case '\t': out += "\\t"; break;
            default:
                if (c < 0x20) {
                    char buf[8];
                    std::snprintf(buf, sizeof(buf), "\\u%04x", static_cast<unsigned>(c));
                    out += buf;
                } else {
                    out += static_cast<char>(c);
                }
        }
    }
    return out;
}

std::string jstr(const std::string& s) { return "\"" + jesc(s) + "\""; }

std::string jbool(bool b) { return b ? "true" : "false"; }

std::string jnum(double d) {
    if (std::isnan(d)) return "\"nan\"";
    if (std::isinf(d)) return d < 0 ? "\"-inf\"" : "\"inf\"";
    char buf[64];
    std::snprintf(buf, sizeof(buf), "%.9g", d);
    return std::string(buf);
}

std::string jfloat(float f) { return jnum(static_cast<double>(f)); }

std::string jint(int64_t v) { return std::to_string(v); }

std::string jhex(const unsigned char* p, size_t n) {
    static const char* hex = "0123456789abcdef";
    std::string s;
    s.reserve(n * 2);
    for (size_t i = 0; i < n; ++i) {
        s.push_back(hex[p[i] >> 4]);
        s.push_back(hex[p[i] & 0xF]);
    }
    return s;
}

std::string text_speed_name(BcsTextSpeedType v) {
    switch (v) {
        case BcsTextSpeedType::Slow: return "Slow";
        case BcsTextSpeedType::Normal: return "Normal";
        case BcsTextSpeedType::Fast: return "Fast";
        case BcsTextSpeedType::Maximum: return "Maximum";
    }
    return "?";
}

std::string difficulty_name(BcsDifficulty v) {
    switch (v) {
        case BcsDifficulty::Normal: return "Normal";
        case BcsDifficulty::Hard: return "Hard";
    }
    return "?";
}

template <typename K, typename V, typename Fn>
void dump_map(std::ostream& os, const BcsMap<K, V>& m, Fn dump_value) {
    os << "{";
    bool first = true;
    for (const auto& e : m.entries) {
        if (!first) os << ",";
        first = false;
        std::ostringstream ks;
        ks << e.first;
        os << jstr(ks.str()) << ":" << dump_value(e.second);
    }
    os << "}";
}

void dump_string_array(std::ostream& os, const std::vector<std::string>& v) {
    os << "[";
    for (size_t i = 0; i < v.size(); ++i) {
        if (i) os << ",";
        os << jstr(v[i]);
    }
    os << "]";
}

void dump_int_array(std::ostream& os, const std::vector<int32_t>& v) {
    os << "[";
    for (size_t i = 0; i < v.size(); ++i) {
        if (i) os << ",";
        os << v[i];
    }
    os << "]";
}

void dump_search_state(std::ostream& os, const BcsSearchSaveState& s) {
    os << "{";
    os << "\"bInProgress\":" << jbool(s.in_progress);
    os << ",\"bWin\":" << jbool(s.win);
    os << ",\"PlayerAlcohol\":" << s.player_alcohol;
    os << ",\"FamAlcohol\":" << s.fam_alcohol;
    os << ",\"RemainingSearchCount\":" << s.remaining_search_count;
    os << ",\"MaxSearchCount\":" << s.max_search_count;
    os << ",\"SoulAssignments\":[";
    for (size_t i = 0; i < s.soul_assignments.size(); ++i) {
        if (i) os << ",";
        const auto& a = s.soul_assignments[i];
        os << "{\"SpotName\":" << jstr(a.spot_name) << ",\"SoulID\":" << jstr(a.soul_id) << "}";
    }
    os << "]";
    os << ",\"RabbitSpotName\":" << jstr(s.rabbit_spot_name);
    os << ",\"bRabbitFound\":" << jbool(s.rabbit_found);
    os << ",\"RabbitAssignments\":[";
    for (size_t i = 0; i < s.rabbit_assignments.size(); ++i) {
        if (i) os << ",";
        const auto& a = s.rabbit_assignments[i];
        os << "{\"SpotName\":" << jstr(a.spot_name) << ",\"MemoID\":" << jstr(a.memo_id)
           << ",\"bFound\":" << jbool(a.found) << "}";
    }
    os << "]";
    os << ",\"bFamRoomDocumentsRead\":" << jbool(s.fam_room_documents_read);
    os << ",\"bBarDrinkUsed\":" << jbool(s.bar_drink_used);
    os << "}";
}

void dump_savegame(std::ostream& os, const BcsSaveGame& g) {
    os << "{";
    os << "\"SaveDataVersion\":" << g.save_data_version;
    os << ",\"ClearRoundIndex\":" << g.clear_round_index;
    os << ",\"GameLevel\":" << g.game_level;
    os << ",\"LevelWinCount\":" << g.level_win_count;
    os << ",\"ChallengeMaxStartedInternalLevel\":" << g.challenge_max_started_internal_level;
    os << ",\"ChallengeBattleRound\":" << g.challenge_battle_round;
    os << ",\"bChallengeBattleUsesLevel4\":" << jbool(g.challenge_battle_uses_level4);
    os << ",\"ChallengeBGMGameLevel\":" << g.challenge_bgm_game_level;
    os << ",\"EachRoundWinCounts\":";
    dump_map(os, g.each_round_win_counts, [](int32_t v) { return std::to_string(v); });
    os << ",\"UnlockedDrinkIDs\":";
    dump_int_array(os, g.unlocked_drink_ids);
    os << ",\"CurrentSkillItemIDs\":";
    dump_int_array(os, g.current_skill_item_ids);
    os << ",\"SkillItemRanks\":";
    dump_map(os, g.skill_item_ranks, [](int32_t v) { return std::to_string(v); });
    os << ",\"SeenSkillRanks\":";
    dump_map(os, g.seen_skill_ranks, [](int32_t v) { return std::to_string(v); });
    os << ",\"AchievedEndingIDs\":";
    dump_int_array(os, g.achieved_ending_ids);
    os << ",\"EndingIDsReachedThisRun\":";
    dump_int_array(os, g.ending_ids_reached_this_run);
    os << ",\"bHasSeenFamRuleSuggest\":" << jbool(g.has_seen_fam_rule_suggest);
    os << ",\"bHasSeenDrinkDeckHelp\":" << jbool(g.has_seen_drink_deck_help);
    os << ",\"bHasSeenFirstPlayHelp\":" << jbool(g.has_seen_first_play_help);
    os << ",\"bHasSeenLevelHelp\":" << jbool(g.has_seen_level_help);
    os << ",\"bHasSeenFamTrickHelp\":" << jbool(g.has_seen_fam_trick_help);
    os << ",\"bHasAcquiredRabbitMemo\":" << jbool(g.has_acquired_rabbit_memo);
    os << ",\"AcquiredTipIDs\":";
    dump_string_array(os, g.acquired_tip_ids);
    os << ",\"ReadTipIDs\":";
    dump_string_array(os, g.read_tip_ids);
    os << ",\"SeenPaintingIDs\":";
    dump_string_array(os, g.seen_painting_ids);
    os << ",\"bHasPressedChallengeButton\":" << jbool(g.has_pressed_challenge_button);
    os << ",\"bFamInRoom\":" << jbool(g.fam_in_room);
    os << ",\"bFamRoomMorningTalkPending\":" << jbool(g.fam_room_morning_talk_pending);
    os << ",\"OneNightCount\":" << g.one_night_count;
    os << ",\"bHasWonAgainstFam\":" << jbool(g.has_won_against_fam);
    os << ",\"AlcoholMax\":" << g.alcohol_max;
    os << ",\"PersistentAlcoholMaxBonus\":" << g.persistent_alcohol_max_bonus;
    os << ",\"Coins\":" << g.coins;
    os << ",\"LP\":" << g.lp;
    os << ",\"InitialActiveTrickCount\":" << g.initial_active_trick_count;
    os << ",\"PlayerLevel\":" << g.player_level;
    os << ",\"TotalXP\":" << g.total_xp;
    os << ",\"Difficulty\":" << jstr(difficulty_name(g.difficulty));
    os << ",\"RunAlcoholConsumed\":" << g.run_alcohol_consumed;
    os << ",\"bBarDrinkBonusPending\":" << jbool(g.bar_drink_bonus_pending);
    os << ",\"LastSavedTime\":" << static_cast<uint64_t>(g.last_saved_time);
    os << ",\"AcquiredSoulCounts\":";
    dump_map(os, g.acquired_soul_counts, [](int32_t v) { return std::to_string(v); });
    os << ",\"OwnedKeyItemIDs\":";
    dump_string_array(os, g.owned_key_item_ids);
    os << ",\"EverAcquiredKeyItemIDs\":";
    dump_string_array(os, g.ever_acquired_key_item_ids);
    os << ",\"PendingNextRoundSoulIDs\":";
    dump_string_array(os, g.pending_next_round_soul_ids);
    os << ",\"RecentAcquiredSoulIDs\":";
    dump_string_array(os, g.recent_acquired_soul_ids);
    os << ",\"SearchState\":";
    dump_search_state(os, g.search_state);
    os << "}";
}

void dump_system(std::ostream& os, const BcsSystemSaveGame& s) {
    os << "{\"SaveDataVersion\":" << s.save_data_version << ",\"CultureName\":" << jstr(s.culture_name)
       << "}";
}

void dump_settings_values(std::ostream& os, const BcsGameUserSettings& s) {
    os << "{";
    os << "\"TextSpeedType\":" << jstr(text_speed_name(s.text_speed_type));
    os << ",\"SoundVolumeMaster\":" << s.sound_volume_master;
    os << ",\"SoundVolumeBGM\":" << s.sound_volume_bgm;
    os << ",\"SoundVolumeSE\":" << s.sound_volume_se;
    os << ",\"SoundVolumeVoice\":" << s.sound_volume_voice;
    os << ",\"LookSensitivityMouse\":" << s.look_sensitivity_mouse;
    os << ",\"LookSensitivityGamepad\":" << s.look_sensitivity_gamepad;
    os << ",\"bSpecialScreenEffect\":" << jbool(s.special_screen_effect);
    os << ",\"SearchFieldOfView\":" << s.search_field_of_view;
    os << ",\"SearchMoveSpeedPercent\":" << s.search_move_speed_percent;
    os << ",\"bInvertLookYMouse\":" << jbool(s.invert_look_y_mouse);
    os << ",\"bInvertLookYGamepad\":" << jbool(s.invert_look_y_gamepad);
    os << ",\"MoveKeyPreset\":" << jstr(s.move_key_preset);
    os << ",\"BorderlessRenderResolution\":[" << s.borderless_render_resolution_x << ","
       << s.borderless_render_resolution_y << "]";
    os << ",\"DialogueTextSpeedScale\":" << jfloat(s.dialogue_text_speed_scale);
    os << ",\"bDialogueIgnoreUserTextSpeed\":" << jbool(s.dialogue_ignore_user_text_speed);
    os << ",\"bBacchusDefaultsApplied\":" << jbool(s.bacchus_defaults_applied);
    os << ",\"bMoveKeyPresetInitialized\":" << jbool(s.move_key_preset_initialized);
    os << "}";
}

void dump_string_list(std::ostream& os, const std::vector<std::string>& v) {
    os << "[";
    for (size_t i = 0; i < v.size(); ++i) {
        if (i) os << ",";
        os << jstr(v[i]);
    }
    os << "]";
}

void dump_header(std::ostream& os, const GvasHeader& h, const std::string& class_name) {
    os << "{";
    os << "\"file_version\":" << h.file_version;
    os << ",\"ue4_version\":" << h.ue4_version;
    os << ",\"ue5_version\":" << h.ue5_version;
    os << ",\"engine_major\":" << static_cast<unsigned>(h.engine_major);
    os << ",\"engine_minor\":" << static_cast<unsigned>(h.engine_minor);
    os << ",\"engine_patch\":" << static_cast<unsigned>(h.engine_patch);
    os << ",\"engine_changelist\":" << static_cast<uint64_t>(h.engine_changelist);
    os << ",\"engine_branch\":" << jstr(h.engine_branch.text());
    os << ",\"custom_version_format\":" << h.custom_version_format;
    os << ",\"custom_version_count\":" << h.custom_versions.size();
    os << ",\"class_name\":" << jstr(class_name);
    os << "}";
}

int cmd_gvas(const std::string& input, const std::string& resave_out) {
    bool ok = false;
    std::string bytes = read_file(input, ok);
    if (!ok) {
        std::cout << "{\"io_error\":true}\n";
        return 2;
    }
    std::cout << "{";
    auto generic = parse_gvas(bytes);
    if (!generic) {
        std::cout << "\"generic_ok\":false,\"error_code\":" << jstr(error_code_name(generic.error().code))
                  << ",\"error\":" << jstr(generic.error().message) << "}\n";
        return 0;
    }
    const GvasDocument& doc = generic.value();
    std::string class_name = doc.class_name.text();
    std::cout << "\"generic_ok\":true";
    std::cout << ",\"class_name\":" << jstr(class_name);
    std::cout << ",\"header\":";
    dump_header(std::cout, doc.header, class_name);
    std::cout << ",\"class_leading_byte\":" << static_cast<unsigned>(doc.class_leading_byte);
    std::cout << ",\"trailer_hex\":" << jstr(jhex(doc.trailer.data(), doc.trailer.size()));
    std::cout << ",\"properties_count\":" << doc.properties.size();

    bool typed_ok = false;
    std::string resave;
    if (class_name == kBcsSaveGameClass) {
        auto f = load_bcs_savegame_file(bytes);
        if (!f) {
            std::cout << ",\"typed_ok\":false,\"typed_error_code\":"
                      << jstr(error_code_name(f.error().code))
                      << ",\"typed_error\":" << jstr(f.error().message) << "}\n";
            return 0;
        }
        typed_ok = true;
        std::cout << ",\"typed_ok\":true,\"schema\":\"BCS_SaveGame\",\"values\":";
        dump_savegame(std::cout, f.value().game);
        std::cout << ",\"unknown_fields\":";
        dump_string_list(std::cout, f.value().unknown_fields);
        auto r = save_bcs_savegame_file(f.value());
        if (r) {
            resave = r.value();
        } else {
            std::cout << ",\"resave_error_code\":" << jstr(error_code_name(r.error().code))
                      << ",\"resave_error\":" << jstr(r.error().message);
        }
    } else if (class_name == kBcsSystemSaveGameClass) {
        auto f = load_bcs_system_save_file(bytes);
        if (!f) {
            std::cout << ",\"typed_ok\":false,\"typed_error_code\":"
                      << jstr(error_code_name(f.error().code))
                      << ",\"typed_error\":" << jstr(f.error().message) << "}\n";
            return 0;
        }
        typed_ok = true;
        std::cout << ",\"typed_ok\":true,\"schema\":\"BCS_SystemSaveGame\",\"values\":";
        dump_system(std::cout, f.value().data);
        std::cout << ",\"unknown_fields\":";
        dump_string_list(std::cout, f.value().unknown_fields);
        auto r = save_bcs_system_save_file(f.value());
        if (r) {
            resave = r.value();
        } else {
            std::cout << ",\"resave_error_code\":" << jstr(error_code_name(r.error().code))
                      << ",\"resave_error\":" << jstr(r.error().message);
        }
    } else if (class_name == kBcsGameUserSettingsClass) {
        auto f = load_bcs_game_user_settings_file(bytes);
        if (!f) {
            std::cout << ",\"typed_ok\":false,\"typed_error_code\":"
                      << jstr(error_code_name(f.error().code))
                      << ",\"typed_error\":" << jstr(f.error().message) << "}\n";
            return 0;
        }
        typed_ok = true;
        std::cout << ",\"typed_ok\":true,\"schema\":\"BCS_GameUserSettings\",\"values\":";
        dump_settings_values(std::cout, f.value().settings);
        std::cout << ",\"unknown_fields\":";
        dump_string_list(std::cout, f.value().unknown_fields);
        auto r = save_bcs_game_user_settings_file(f.value());
        if (r) {
            resave = r.value();
        } else {
            std::cout << ",\"resave_error_code\":" << jstr(error_code_name(r.error().code))
                      << ",\"resave_error\":" << jstr(r.error().message);
        }
    } else {
        std::cout << ",\"typed_ok\":false,\"typed_error_code\":\"KindMismatch\","
                     "\"typed_error\":\"unrecognized class\"";
        std::cout << "}\n";
        return 0;
    }
    if (typed_ok) {
        std::cout << ",\"resave_len\":" << resave.size();
        if (!resave_out.empty()) {
            if (!write_file(resave_out, resave)) {
                std::cout << ",\"resave_write_error\":true";
            } else {
                std::cout << ",\"resave_written\":true";
            }
        }
    }
    std::cout << "}\n";
    return 0;
}

int cmd_ini(const std::string& input, const std::string& serialized_out,
            const std::string& applied_out) {
    bool ok = false;
    std::string bytes = read_file(input, ok);
    if (!ok) {
        std::cout << "{\"io_error\":true}\n";
        return 2;
    }
    std::cout << "{";
    auto parsed = IniDocument::parse(bytes);
    if (!parsed) {
        std::cout << "\"parse_ok\":false,\"error_code\":" << jstr(error_code_name(parsed.error().code))
                  << ",\"error\":" << jstr(parsed.error().message) << "}\n";
        return 0;
    }
    IniDocument doc = parsed.value();
    std::string serialized;
    auto ser = serialize_ini_document(doc);
    if (ser) {
        serialized = ser.value();
    }
    std::cout << "\"parse_ok\":true,\"line_count\":" << doc.lines.size();
    std::cout << ",\"serialized_len\":" << serialized.size();
    if (!serialized_out.empty()) {
        if (write_file(serialized_out, serialized)) {
            std::cout << ",\"serialized_written\":true";
        } else {
            std::cout << ",\"serialized_write_error\":true";
        }
    }
    std::vector<std::string> unknown_keys;
    auto settings = bcs_game_user_settings_from_ini(doc, &unknown_keys);
    if (!settings) {
        std::cout << ",\"typed_ok\":false,\"typed_error_code\":"
                  << jstr(error_code_name(settings.error().code))
                  << ",\"typed_error\":" << jstr(settings.error().message);
        std::cout << ",\"unknown_keys\":";
        dump_string_list(std::cout, unknown_keys);
        std::cout << "}\n";
        return 0;
    }
    std::cout << ",\"typed_ok\":true,\"values\":";
    dump_settings_values(std::cout, settings.value());
    std::cout << ",\"unknown_keys\":";
    dump_string_list(std::cout, unknown_keys);
    IniDocument applied_doc = doc;
    auto applied = apply_bcs_game_user_settings_to_ini(applied_doc, settings.value());
    if (!applied) {
        std::cout << ",\"apply_ok\":false,\"apply_error_code\":"
                  << jstr(error_code_name(applied.error().code))
                  << ",\"apply_error\":" << jstr(applied.error().message);
    } else {
        std::cout << ",\"apply_ok\":true";
        auto ser2 = serialize_ini_document(applied_doc);
        if (!ser2) {
            std::cout << ",\"applied_serialize_error_code\":"
                      << jstr(error_code_name(ser2.error().code))
                      << ",\"applied_serialize_error\":" << jstr(ser2.error().message);
        } else {
            const std::string& applied_bytes = ser2.value();
            std::cout << ",\"applied_len\":" << applied_bytes.size();
            if (!applied_out.empty()) {
                if (write_file(applied_out, applied_bytes)) {
                    std::cout << ",\"applied_written\":true";
                } else {
                    std::cout << ",\"applied_write_error\":true";
                }
            }
        }
    }
    std::cout << "}\n";
    return 0;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) {
        std::cerr << "usage: driver gvas <input> [resave_out] | ini <input> [serialized_out] [applied_out]\n";
        return 2;
    }
    std::string cmd = argv[1];
    if (cmd == "gvas") {
        std::string resave_out = argc >= 4 ? argv[3] : "";
        return cmd_gvas(argv[2], resave_out);
    }
    if (cmd == "ini") {
        std::string serialized_out = argc >= 4 ? argv[3] : "";
        std::string applied_out = argc >= 5 ? argv[4] : "";
        return cmd_ini(argv[2], serialized_out, applied_out);
    }
    std::cerr << "unknown command\n";
    return 2;
}
