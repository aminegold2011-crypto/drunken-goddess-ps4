#include "dg/save/gameplay.hpp"

#include <cmath>
#include <set>
#include <string>
#include <utility>

#include "dg/save/game_user_settings.hpp"

namespace dg {
namespace save {

bool operator==(const SoulAssignment& a, const SoulAssignment& b) {
    return a.spot_id == b.spot_id && a.soul_id == b.soul_id;
}

bool operator==(const RabbitAssignment& a, const RabbitAssignment& b) {
    return a.spot_name == b.spot_name && a.memo_id == b.memo_id && a.face_down == b.face_down;
}

bool operator==(const SearchState& a, const SearchState& b) {
    return a.in_progress == b.in_progress && a.win == b.win &&
           a.player_alcohol == b.player_alcohol && a.fam_alcohol == b.fam_alcohol &&
           a.remaining_search_count == b.remaining_search_count &&
           a.max_search_count == b.max_search_count && a.lock_drink == b.lock_drink &&
           a.reset_glass_location == b.reset_glass_location &&
           a.soul_assignments == b.soul_assignments &&
           a.rabbit_spot_name == b.rabbit_spot_name && a.rabbit_found == b.rabbit_found &&
           a.rabbit_assignments == b.rabbit_assignments &&
           a.fam_room_documents_read == b.fam_room_documents_read &&
           a.bar_drink_used == b.bar_drink_used;
}

bool operator==(const ProfileSave& a, const ProfileSave& b) {
    return a.last_saved_time == b.last_saved_time &&
           a.clear_round_index == b.clear_round_index &&
           a.unlocked_drink_ids == b.unlocked_drink_ids &&
           a.current_skill_item_ids == b.current_skill_item_ids &&
           a.achieved_ending_ids == b.achieved_ending_ids &&
           a.ending_ids_reached_this_run == b.ending_ids_reached_this_run &&
           a.acquired_tip_ids == b.acquired_tip_ids && a.read_tip_ids == b.read_tip_ids &&
           a.seen_painting_ids == b.seen_painting_ids &&
           a.owned_key_item_ids == b.owned_key_item_ids &&
           a.ever_acquired_key_item_ids == b.ever_acquired_key_item_ids &&
           a.pending_next_round_soul_ids == b.pending_next_round_soul_ids &&
           a.recent_acquired_soul_ids == b.recent_acquired_soul_ids &&
           a.acquired_soul_counts == b.acquired_soul_counts &&
           a.each_round_win_counts == b.each_round_win_counts && a.search == b.search &&
           a.has_seen_fam_rule_suggest == b.has_seen_fam_rule_suggest &&
           a.has_seen_drink_deck_help == b.has_seen_drink_deck_help &&
           a.has_seen_first_play_help == b.has_seen_first_play_help &&
           a.has_seen_level_help == b.has_seen_level_help &&
           a.has_seen_fam_trick_help == b.has_seen_fam_trick_help &&
           a.has_acquired_rabbit_memo == b.has_acquired_rabbit_memo &&
           a.has_pressed_challenge_button == b.has_pressed_challenge_button &&
           a.one_night_count == b.one_night_count && a.coins == b.coins &&
           a.player_level == b.player_level && a.total_xp == b.total_xp &&
           a.run_alcohol_consumed == b.run_alcohol_consumed &&
           a.game_level == b.game_level && a.level_win_count == b.level_win_count &&
           a.skill_item_ranks == b.skill_item_ranks &&
           a.seen_skill_ranks == b.seen_skill_ranks &&
           a.has_won_against_fam == b.has_won_against_fam &&
           a.bar_drink_bonus_pending == b.bar_drink_bonus_pending &&
           a.fam_room_morning_talk_pending == b.fam_room_morning_talk_pending &&
           a.fam_in_room == b.fam_in_room;
}

bool operator!=(const ProfileSave& a, const ProfileSave& b) { return !(a == b); }

bool operator==(const ChallengeSave& a, const ChallengeSave& b) {
    return a.last_saved_time == b.last_saved_time &&
           a.max_started_internal_level == b.max_started_internal_level &&
           a.battle_round == b.battle_round &&
           a.battle_uses_level4 == b.battle_uses_level4 &&
           a.bgm_game_level == b.bgm_game_level;
}

bool operator!=(const ChallengeSave& a, const ChallengeSave& b) { return !(a == b); }

bool operator==(const SystemSave& a, const SystemSave& b) {
    return a.language == b.language && a.no_language_select == b.no_language_select &&
           a.boot_flow_played == b.boot_flow_played &&
           a.last_window_title == b.last_window_title;
}

bool operator!=(const SystemSave& a, const SystemSave& b) { return !(a == b); }

bool operator==(const AchievementRecord& a, const AchievementRecord& b) {
    return a.unlocked == b.unlocked && a.unlocked_at_utc == b.unlocked_at_utc &&
           a.pending == b.pending;
}

bool operator==(const AchievementStatRecord& a, const AchievementStatRecord& b) {
    return a.value == b.value && a.pending_delta == b.pending_delta;
}

bool operator==(const AchievementsSave& a, const AchievementsSave& b) {
    return a.records == b.records && a.stats == b.stats;
}

bool operator!=(const AchievementsSave& a, const AchievementsSave& b) { return !(a == b); }

namespace {

// --- common helpers -------------------------------------------------------

bool valid_printable(const std::string& value, size_t min_len, size_t max_len) {
    if (value.size() < min_len || value.size() > max_len) return false;
    for (unsigned char c : value) {
        if (c < 0x20 || c == 0x7F) return false;
    }
    return true;
}

bool valid_id_token(const std::string& value) {
    return valid_printable(value, 1, kMaxIdLength);
}

std::string child_path(const std::string& parent, const char* key) {
    if (parent.empty()) return std::string(key);
    return parent + "." + key;
}

std::string indexed_path(const std::string& parent, const char* key, size_t index) {
    return child_path(parent, key) + "[" + std::to_string(index) + "]";
}

double clamp_finite(double value, double lo, double hi, double fallback) {
    if (!std::isfinite(value)) return fallback;
    if (value < lo) return lo;
    if (value > hi) return hi;
    return value;
}

int clamp_int(int value, int lo, int hi) { return value < lo ? lo : (value > hi ? hi : value); }

bool is_id_token_value(const Json& value) {
    if (value.is_string()) return valid_id_token(value.as_string());
    if (value.is_integer()) {
        const int64_t v = value.as_int();
        return v >= -static_cast<int64_t>(kMaxGameplayCounter) &&
               v <= static_cast<int64_t>(kMaxGameplayCounter);
    }
    return false;
}

std::string token_string(const Json& value) {
    if (value.is_string()) return value.as_string();
    if (value.is_integer()) return std::to_string(value.as_int());
    return std::string();
}

void sanitize_timestamp(std::string& value, size_t max_len) {
    if (!valid_printable(value, 0, max_len)) value.clear();
}

void sanitize_id_list(std::vector<std::string>& list) {
    std::vector<std::string> clean;
    std::set<std::string> seen;
    for (const auto& id : list) {
        if (!valid_id_token(id)) continue;
        if (!seen.insert(id).second) continue;
        if (clean.size() >= kMaxIdEntries) break;
        clean.push_back(id);
    }
    list = std::move(clean);
}

void sanitize_count_map(std::map<std::string, int>& counts) {
    std::map<std::string, int> clean;
    for (const auto& kv : counts) {
        if (!valid_id_token(kv.first)) continue;
        clean[kv.first] = clamp_int(kv.second, 0, kMaxGameplayCounter);
        if (clean.size() >= kMaxIdEntries) break;
    }
    counts = std::move(clean);
}

// --- validation helpers ---------------------------------------------------

bool validate_optional_bool(const Json& obj, const char* key, const std::string& parent,
                            std::string& error) {
    const Json* value = obj.find(key);
    if (!value) return true;
    if (!value->is_bool()) {
        error = child_path(parent, key) + " must be a boolean";
        return false;
    }
    return true;
}

bool validate_optional_string(const Json& obj, const char* key, const std::string& parent,
                              size_t min_len, size_t max_len, std::string& error) {
    const Json* value = obj.find(key);
    if (!value) return true;
    if (!value->is_string()) {
        error = child_path(parent, key) + " must be a string";
        return false;
    }
    if (!valid_printable(value->as_string(), min_len, max_len)) {
        error = child_path(parent, key) + " must be " + std::to_string(min_len) + ".." +
                std::to_string(max_len) + " printable characters";
        return false;
    }
    return true;
}

bool validate_optional_int(const Json& obj, const char* key, const std::string& parent,
                           int lo, int hi, std::string& error) {
    const Json* value = obj.find(key);
    if (!value) return true;
    if (!value->is_integer()) {
        error = child_path(parent, key) + " must be an integer";
        return false;
    }
    const int64_t v = value->as_int();
    if (v < lo || v > hi) {
        error = child_path(parent, key) + " out of range [" + std::to_string(lo) + ", " +
                std::to_string(hi) + "]";
        return false;
    }
    return true;
}

bool validate_optional_number(const Json& obj, const char* key, const std::string& parent,
                              double lo, double hi, std::string& error) {
    const Json* value = obj.find(key);
    if (!value) return true;
    if (!value->is_number()) {
        error = child_path(parent, key) + " must be a number";
        return false;
    }
    const double v = value->as_double();
    if (!std::isfinite(v) || v < lo || v > hi) {
        error = child_path(parent, key) + " out of range";
        return false;
    }
    return true;
}

bool validate_id_list(const Json& obj, const char* key, const std::string& parent,
                      std::string& error) {
    const Json* value = obj.find(key);
    if (!value) return true;
    const std::string path = child_path(parent, key);
    if (!value->is_array()) {
        error = path + " must be an array";
        return false;
    }
    const auto& arr = value->as_array();
    if (arr.size() > kMaxIdEntries) {
        error = path + " exceeds maximum entries (" + std::to_string(kMaxIdEntries) + ")";
        return false;
    }
    for (size_t i = 0; i < arr.size(); ++i) {
        if (!is_id_token_value(arr[i])) {
            error = path + "[" + std::to_string(i) + "] must be a string or integer ID token";
            return false;
        }
    }
    return true;
}

bool validate_count_map(const Json& obj, const char* key, const std::string& parent,
                        std::string& error) {
    const Json* value = obj.find(key);
    if (!value) return true;
    const std::string path = child_path(parent, key);
    if (!value->is_object()) {
        error = path + " must be an object";
        return false;
    }
    const auto& m = value->as_object();
    if (m.size() > kMaxIdEntries) {
        error = path + " exceeds maximum entries (" + std::to_string(kMaxIdEntries) + ")";
        return false;
    }
    for (const auto& kv : m) {
        if (!valid_id_token(kv.first)) {
            error = path + " key must be a printable ID token (1.." +
                    std::to_string(kMaxIdLength) + ")";
            return false;
        }
        if (!kv.second.is_integer()) {
            error = path + "." + kv.first + " must be an integer";
            return false;
        }
        const int64_t v = kv.second.as_int();
        if (v < 0 || v > kMaxGameplayCounter) {
            error = path + "." + kv.first + " out of range [0, " +
                    std::to_string(kMaxGameplayCounter) + "]";
            return false;
        }
    }
    return true;
}

bool validate_search_payload(const Json& search, std::string& error) {
    const std::string path = "profile.search";
    if (!search.is_object()) {
        error = path + " must be an object";
        return false;
    }
    if (!validate_optional_bool(search, "bInProgress", path, error) ||
        !validate_optional_bool(search, "bWin", path, error) ||
        !validate_optional_number(search, "playerAlcohol", path, 0.0, kMaxGameplayCounter,
                                  error) ||
        !validate_optional_number(search, "famAlcohol", path, 0.0, kMaxGameplayCounter, error) ||
        !validate_optional_int(search, "remainingSearchCount", path, 0, kMaxGameplayCounter,
                               error) ||
        !validate_optional_int(search, "maxSearchCount", path, 0, kMaxGameplayCounter, error) ||
        !validate_optional_string(search, "lockDrink", path, 0, kMaxTextLength, error) ||
        !validate_optional_bool(search, "bResetGlassLocation", path, error) ||
        !validate_optional_string(search, "rabbitSpotName", path, 0, kMaxIdLength, error) ||
        !validate_optional_bool(search, "bRabbitFound", path, error) ||
        !validate_optional_bool(search, "bFamRoomDocumentsRead", path, error) ||
        !validate_optional_bool(search, "bBarDrinkUsed", path, error)) {
        return false;
    }
    if (const Json* souls = search.find("soulAssignments")) {
        if (!souls->is_array()) {
            error = path + ".soulAssignments must be an array";
            return false;
        }
        const auto& arr = souls->as_array();
        if (arr.size() > kMaxAssignments) {
            error = path + ".soulAssignments exceeds maximum entries (" +
                    std::to_string(kMaxAssignments) + ")";
            return false;
        }
        for (size_t i = 0; i < arr.size(); ++i) {
            if (!arr[i].is_object()) {
                error = indexed_path(path, "soulAssignments", i) + " must be an object";
                return false;
            }
            for (const char* key : {"spotID", "soulID"}) {
                const Json* field = arr[i].find(key);
                if (field && !is_id_token_value(*field)) {
                    error = indexed_path(path, "soulAssignments", i) + "." + key +
                            " must be a string or integer ID token";
                    return false;
                }
            }
        }
    }
    if (const Json* rabbits = search.find("rabbitAssignments")) {
        if (!rabbits->is_array()) {
            error = path + ".rabbitAssignments must be an array";
            return false;
        }
        const auto& arr = rabbits->as_array();
        if (arr.size() > kMaxAssignments) {
            error = path + ".rabbitAssignments exceeds maximum entries (" +
                    std::to_string(kMaxAssignments) + ")";
            return false;
        }
        for (size_t i = 0; i < arr.size(); ++i) {
            const std::string item = indexed_path(path, "rabbitAssignments", i);
            if (!arr[i].is_object()) {
                error = item + " must be an object";
                return false;
            }
            for (const char* key : {"spotName", "memoID"}) {
                const Json* field = arr[i].find(key);
                if (field && !is_id_token_value(*field)) {
                    error = item + "." + key + " must be a string or integer ID token";
                    return false;
                }
            }
            if (!validate_optional_bool(arr[i], "bFaceDown", item, error)) return false;
        }
    }
    return true;
}

// --- reading helpers ------------------------------------------------------

bool read_optional_bool(const Json::Object& obj, const char* key, bool& out,
                        const std::string& parent, std::string& error) {
    auto it = obj.find(key);
    if (it == obj.end()) return true;
    if (!it->second.is_bool()) {
        error = child_path(parent, key) + " must be a boolean";
        return false;
    }
    out = it->second.as_bool();
    return true;
}

bool read_optional_string(const Json::Object& obj, const char* key, std::string& out,
                          const std::string& parent, std::string& error) {
    auto it = obj.find(key);
    if (it == obj.end()) return true;
    if (!it->second.is_string()) {
        error = child_path(parent, key) + " must be a string";
        return false;
    }
    out = it->second.as_string();
    return true;
}

bool read_optional_int(const Json::Object& obj, const char* key, int& out,
                       const std::string& parent, std::string& error) {
    auto it = obj.find(key);
    if (it == obj.end()) return true;
    if (!it->second.is_integer()) {
        error = child_path(parent, key) + " must be an integer";
        return false;
    }
    int64_t value = it->second.as_int();
    if (value < -static_cast<int64_t>(kMaxGameplayCounter)) value = -kMaxGameplayCounter;
    if (value > static_cast<int64_t>(kMaxGameplayCounter)) value = kMaxGameplayCounter;
    out = static_cast<int>(value);
    return true;
}

bool read_optional_number(const Json::Object& obj, const char* key, double& out,
                          const std::string& parent, std::string& error) {
    auto it = obj.find(key);
    if (it == obj.end()) return true;
    if (!it->second.is_number()) {
        error = child_path(parent, key) + " must be a number";
        return false;
    }
    out = it->second.as_double();
    return true;
}

bool read_token_field(const Json::Object& obj, const char* key, std::string& out,
                      const std::string& parent, std::string& error) {
    auto it = obj.find(key);
    if (it == obj.end()) return true;
    if (!it->second.is_string() && !it->second.is_integer()) {
        error = child_path(parent, key) + " must be a string or integer ID token";
        return false;
    }
    out = token_string(it->second);
    return true;
}

bool read_id_list(const Json::Object& obj, const char* key, std::vector<std::string>& out,
                  const std::string& parent, std::string& error) {
    auto it = obj.find(key);
    if (it == obj.end()) return true;
    const std::string path = child_path(parent, key);
    if (!it->second.is_array()) {
        error = path + " must be an array";
        return false;
    }
    const auto& arr = it->second.as_array();
    if (arr.size() > kMaxIdEntries) {
        error = path + " exceeds maximum entries (" + std::to_string(kMaxIdEntries) + ")";
        return false;
    }
    out.reserve(arr.size());
    for (size_t i = 0; i < arr.size(); ++i) {
        if (!arr[i].is_string() && !arr[i].is_integer()) {
            error = path + "[" + std::to_string(i) + "] must be a string or integer ID token";
            return false;
        }
        out.push_back(token_string(arr[i]));
    }
    return true;
}

bool read_count_map(const Json::Object& obj, const char* key, std::map<std::string, int>& out,
                    const std::string& parent, std::string& error) {
    auto it = obj.find(key);
    if (it == obj.end()) return true;
    const std::string path = child_path(parent, key);
    if (!it->second.is_object()) {
        error = path + " must be an object";
        return false;
    }
    const auto& m = it->second.as_object();
    if (m.size() > kMaxIdEntries) {
        error = path + " exceeds maximum entries (" + std::to_string(kMaxIdEntries) + ")";
        return false;
    }
    for (const auto& kv : m) {
        if (!valid_id_token(kv.first)) {
            error = path + " key must be a printable ID token (1.." +
                    std::to_string(kMaxIdLength) + ")";
            return false;
        }
        if (!kv.second.is_integer()) {
            error = path + "." + kv.first + " must be an integer";
            return false;
        }
        int64_t value = kv.second.as_int();
        if (value < -static_cast<int64_t>(kMaxGameplayCounter)) value = -kMaxGameplayCounter;
        if (value > static_cast<int64_t>(kMaxGameplayCounter)) value = kMaxGameplayCounter;
        out[kv.first] = static_cast<int>(value);
    }
    return true;
}

bool read_search_state(const Json::Object& obj, SearchState& search, std::string& error) {
    auto it = obj.find("search");
    if (it == obj.end()) return true;
    const std::string path = "profile.search";
    if (!it->second.is_object()) {
        error = path + " must be an object";
        return false;
    }
    const auto& o = it->second.as_object();
    if (!read_optional_bool(o, "bInProgress", search.in_progress, path, error) ||
        !read_optional_bool(o, "bWin", search.win, path, error) ||
        !read_optional_number(o, "playerAlcohol", search.player_alcohol, path, error) ||
        !read_optional_number(o, "famAlcohol", search.fam_alcohol, path, error) ||
        !read_optional_int(o, "remainingSearchCount", search.remaining_search_count, path,
                           error) ||
        !read_optional_int(o, "maxSearchCount", search.max_search_count, path, error) ||
        !read_optional_string(o, "lockDrink", search.lock_drink, path, error) ||
        !read_optional_bool(o, "bResetGlassLocation", search.reset_glass_location, path,
                            error) ||
        !read_optional_string(o, "rabbitSpotName", search.rabbit_spot_name, path, error) ||
        !read_optional_bool(o, "bRabbitFound", search.rabbit_found, path, error) ||
        !read_optional_bool(o, "bFamRoomDocumentsRead", search.fam_room_documents_read, path,
                            error) ||
        !read_optional_bool(o, "bBarDrinkUsed", search.bar_drink_used, path, error)) {
        return false;
    }

    auto soul_it = o.find("soulAssignments");
    if (soul_it != o.end()) {
        const std::string list_path = path + ".soulAssignments";
        if (!soul_it->second.is_array()) {
            error = list_path + " must be an array";
            return false;
        }
        const auto& arr = soul_it->second.as_array();
        if (arr.size() > kMaxAssignments) {
            error = list_path + " exceeds maximum entries (" +
                    std::to_string(kMaxAssignments) + ")";
            return false;
        }
        for (size_t i = 0; i < arr.size(); ++i) {
            const std::string item = list_path + "[" + std::to_string(i) + "]";
            if (!arr[i].is_object()) {
                error = item + " must be an object";
                return false;
            }
            const auto& ao = arr[i].as_object();
            SoulAssignment assignment;
            if (!read_token_field(ao, "spotID", assignment.spot_id, item, error) ||
                !read_token_field(ao, "soulID", assignment.soul_id, item, error)) {
                return false;
            }
            search.soul_assignments.push_back(std::move(assignment));
        }
    }

    auto rabbit_it = o.find("rabbitAssignments");
    if (rabbit_it != o.end()) {
        const std::string list_path = path + ".rabbitAssignments";
        if (!rabbit_it->second.is_array()) {
            error = list_path + " must be an array";
            return false;
        }
        const auto& arr = rabbit_it->second.as_array();
        if (arr.size() > kMaxAssignments) {
            error = list_path + " exceeds maximum entries (" +
                    std::to_string(kMaxAssignments) + ")";
            return false;
        }
        for (size_t i = 0; i < arr.size(); ++i) {
            const std::string item = list_path + "[" + std::to_string(i) + "]";
            if (!arr[i].is_object()) {
                error = item + " must be an object";
                return false;
            }
            const auto& ao = arr[i].as_object();
            RabbitAssignment assignment;
            if (!read_token_field(ao, "spotName", assignment.spot_name, item, error) ||
                !read_token_field(ao, "memoID", assignment.memo_id, item, error) ||
                !read_optional_bool(ao, "bFaceDown", assignment.face_down, item, error)) {
                return false;
            }
            search.rabbit_assignments.push_back(std::move(assignment));
        }
    }
    return true;
}

bool read_achievement_record(const Json& item, AchievementRecord& record,
                             const std::string& path, std::string& error) {
    if (!item.is_object()) {
        error = path + " must be an object";
        return false;
    }
    const auto& o = item.as_object();
    return read_optional_bool(o, "unlocked", record.unlocked, path, error) &&
           read_optional_string(o, "unlockedAtUtc", record.unlocked_at_utc, path, error) &&
           read_optional_bool(o, "pending", record.pending, path, error);
}

bool read_achievement_stat(const Json& item, AchievementStatRecord& stat,
                           const std::string& path, std::string& error) {
    if (!item.is_object()) {
        error = path + " must be an object";
        return false;
    }
    const auto& o = item.as_object();
    return read_optional_int(o, "value", stat.value, path, error) &&
           read_optional_int(o, "pendingDelta", stat.pending_delta, path, error);
}

void write_id_list(Json& root, const char* key, const std::vector<std::string>& ids) {
    Json arr = Json::array();
    for (const auto& id : ids) arr.push(id);
    root.set(key, std::move(arr));
}

void write_count_map(Json& root, const char* key, const std::map<std::string, int>& counts) {
    Json obj = Json::object();
    for (const auto& kv : counts) obj.set(kv.first, kv.second);
    root.set(key, std::move(obj));
}

void sanitize_search_state(SearchState& s) {
    s.player_alcohol = clamp_finite(s.player_alcohol, 0.0, kMaxGameplayCounter, 0.0);
    s.fam_alcohol = clamp_finite(s.fam_alcohol, 0.0, kMaxGameplayCounter, 0.0);
    s.remaining_search_count = clamp_int(s.remaining_search_count, 0, kMaxGameplayCounter);
    s.max_search_count = clamp_int(s.max_search_count, 0, kMaxGameplayCounter);
    if (!valid_printable(s.lock_drink, 0, kMaxTextLength)) s.lock_drink.clear();
    if (!valid_printable(s.rabbit_spot_name, 0, kMaxIdLength)) s.rabbit_spot_name.clear();

    std::vector<SoulAssignment> souls;
    for (auto& a : s.soul_assignments) {
        if (!valid_id_token(a.spot_id)) a.spot_id.clear();
        if (!valid_id_token(a.soul_id)) a.soul_id.clear();
        if (a.spot_id.empty() || a.soul_id.empty()) continue;
        if (souls.size() >= kMaxAssignments) break;
        souls.push_back(std::move(a));
    }
    s.soul_assignments = std::move(souls);

    std::vector<RabbitAssignment> rabbits;
    for (auto& a : s.rabbit_assignments) {
        if (!valid_id_token(a.spot_name)) a.spot_name.clear();
        if (!valid_id_token(a.memo_id)) a.memo_id.clear();
        if (a.spot_name.empty() || a.memo_id.empty()) continue;
        if (rabbits.size() >= kMaxAssignments) break;
        rabbits.push_back(a);
    }
    s.rabbit_assignments = std::move(rabbits);
}

}  // namespace

// --- Profile --------------------------------------------------------------

ProfileSave default_profile_save() { return ProfileSave{}; }

void sanitize_profile_save(ProfileSave& save) {
    sanitize_timestamp(save.last_saved_time, kMaxTimestampLength);
    save.clear_round_index = clamp_int(save.clear_round_index, 0, kMaxGameplayCounter);
    sanitize_id_list(save.unlocked_drink_ids);
    sanitize_id_list(save.current_skill_item_ids);
    sanitize_id_list(save.achieved_ending_ids);
    sanitize_id_list(save.ending_ids_reached_this_run);
    sanitize_id_list(save.acquired_tip_ids);
    sanitize_id_list(save.read_tip_ids);
    sanitize_id_list(save.seen_painting_ids);
    sanitize_id_list(save.owned_key_item_ids);
    sanitize_id_list(save.ever_acquired_key_item_ids);
    sanitize_id_list(save.pending_next_round_soul_ids);
    sanitize_id_list(save.recent_acquired_soul_ids);
    sanitize_count_map(save.acquired_soul_counts);
    sanitize_count_map(save.each_round_win_counts);
    sanitize_search_state(save.search);
    save.one_night_count = clamp_int(save.one_night_count, 0, kMaxGameplayCounter);
    save.coins = clamp_int(save.coins, 0, kMaxGameplayCounter);
    save.player_level = clamp_int(save.player_level, 0, kMaxGameplayCounter);
    save.total_xp = clamp_int(save.total_xp, 0, kMaxGameplayCounter);
    save.run_alcohol_consumed =
        clamp_finite(save.run_alcohol_consumed, 0.0, kMaxGameplayCounter, 0.0);
    save.game_level = clamp_int(save.game_level, 0, kMaxGameplayCounter);
    save.level_win_count = clamp_int(save.level_win_count, 0, kMaxGameplayCounter);
    sanitize_count_map(save.skill_item_ranks);
    sanitize_count_map(save.seen_skill_ranks);
}

bool validate_profile_payload(const Json& payload, std::string& error) {
    if (!payload.is_object()) {
        error = "profile payload must be a JSON object";
        return false;
    }
    const std::string path = "profile";
    if (!validate_optional_string(payload, "lastSavedTime", path, 0, kMaxTimestampLength,
                                  error) ||
        !validate_optional_int(payload, "clearRoundIndex", path, 0, kMaxGameplayCounter,
                               error) ||
        !validate_id_list(payload, "unlockedDrinkIDs", path, error) ||
        !validate_id_list(payload, "currentSkillItemIDs", path, error) ||
        !validate_id_list(payload, "achievedEndingIDs", path, error) ||
        !validate_id_list(payload, "endingIDsReachedThisRun", path, error) ||
        !validate_id_list(payload, "acquiredTipIDs", path, error) ||
        !validate_id_list(payload, "readTipIDs", path, error) ||
        !validate_id_list(payload, "seenPaintingIDs", path, error) ||
        !validate_id_list(payload, "ownedKeyItemIDs", path, error) ||
        !validate_id_list(payload, "everAcquiredKeyItemIDs", path, error) ||
        !validate_id_list(payload, "pendingNextRoundSoulIDs", path, error) ||
        !validate_id_list(payload, "recentAcquiredSoulIDs", path, error) ||
        !validate_count_map(payload, "acquiredSoulCounts", path, error) ||
        !validate_count_map(payload, "eachRoundWinCounts", path, error) ||
        !validate_optional_bool(payload, "bHasSeenFamRuleSuggest", path, error) ||
        !validate_optional_bool(payload, "bHasSeenDrinkDeckHelp", path, error) ||
        !validate_optional_bool(payload, "bHasSeenFirstPlayHelp", path, error) ||
        !validate_optional_bool(payload, "bHasSeenLevelHelp", path, error) ||
        !validate_optional_bool(payload, "bHasSeenFamTrickHelp", path, error) ||
        !validate_optional_bool(payload, "bHasAcquiredRabbitMemo", path, error) ||
        !validate_optional_bool(payload, "bHasPressedChallengeButton", path, error) ||
        !validate_optional_int(payload, "oneNightCount", path, 0, kMaxGameplayCounter, error) ||
        !validate_optional_int(payload, "coins", path, 0, kMaxGameplayCounter, error) ||
        !validate_optional_int(payload, "playerLevel", path, 0, kMaxGameplayCounter, error) ||
        !validate_optional_int(payload, "totalXP", path, 0, kMaxGameplayCounter, error) ||
        !validate_optional_number(payload, "runAlcoholConsumed", path, 0.0,
                                  kMaxGameplayCounter, error) ||
        !validate_optional_int(payload, "gameLevel", path, 0, kMaxGameplayCounter, error) ||
        !validate_optional_int(payload, "levelWinCount", path, 0, kMaxGameplayCounter, error) ||
        !validate_count_map(payload, "skillItemRanks", path, error) ||
        !validate_count_map(payload, "seenSkillRanks", path, error) ||
        !validate_optional_bool(payload, "bHasWonAgainstFam", path, error) ||
        !validate_optional_bool(payload, "bBarDrinkBonusPending", path, error) ||
        !validate_optional_bool(payload, "bFamRoomMorningTalkPending", path, error) ||
        !validate_optional_bool(payload, "bFamInRoom", path, error)) {
        return false;
    }
    if (const Json* search = payload.find("search")) {
        if (!validate_search_payload(*search, error)) return false;
    }
    return true;
}

Json profile_to_json(const ProfileSave& save) {
    ProfileSave s = save;
    sanitize_profile_save(s);

    Json root = Json::object();
    root.set("lastSavedTime", s.last_saved_time);
    root.set("clearRoundIndex", s.clear_round_index);
    write_id_list(root, "unlockedDrinkIDs", s.unlocked_drink_ids);
    write_id_list(root, "currentSkillItemIDs", s.current_skill_item_ids);
    write_id_list(root, "achievedEndingIDs", s.achieved_ending_ids);
    write_id_list(root, "endingIDsReachedThisRun", s.ending_ids_reached_this_run);
    write_id_list(root, "acquiredTipIDs", s.acquired_tip_ids);
    write_id_list(root, "readTipIDs", s.read_tip_ids);
    write_id_list(root, "seenPaintingIDs", s.seen_painting_ids);
    write_id_list(root, "ownedKeyItemIDs", s.owned_key_item_ids);
    write_id_list(root, "everAcquiredKeyItemIDs", s.ever_acquired_key_item_ids);
    write_id_list(root, "pendingNextRoundSoulIDs", s.pending_next_round_soul_ids);
    write_id_list(root, "recentAcquiredSoulIDs", s.recent_acquired_soul_ids);
    write_count_map(root, "acquiredSoulCounts", s.acquired_soul_counts);
    write_count_map(root, "eachRoundWinCounts", s.each_round_win_counts);

    Json search = Json::object();
    search.set("bInProgress", s.search.in_progress);
    search.set("bWin", s.search.win);
    search.set("playerAlcohol", s.search.player_alcohol);
    search.set("famAlcohol", s.search.fam_alcohol);
    search.set("remainingSearchCount", s.search.remaining_search_count);
    search.set("maxSearchCount", s.search.max_search_count);
    search.set("lockDrink", s.search.lock_drink);
    search.set("bResetGlassLocation", s.search.reset_glass_location);
    Json souls = Json::array();
    for (const auto& a : s.search.soul_assignments) {
        Json item = Json::object();
        item.set("spotID", a.spot_id);
        item.set("soulID", a.soul_id);
        souls.push(std::move(item));
    }
    search.set("soulAssignments", std::move(souls));
    search.set("rabbitSpotName", s.search.rabbit_spot_name);
    search.set("bRabbitFound", s.search.rabbit_found);
    Json rabbits = Json::array();
    for (const auto& a : s.search.rabbit_assignments) {
        Json item = Json::object();
        item.set("spotName", a.spot_name);
        item.set("memoID", a.memo_id);
        item.set("bFaceDown", a.face_down);
        rabbits.push(std::move(item));
    }
    search.set("rabbitAssignments", std::move(rabbits));
    search.set("bFamRoomDocumentsRead", s.search.fam_room_documents_read);
    search.set("bBarDrinkUsed", s.search.bar_drink_used);
    root.set("search", std::move(search));

    root.set("bHasSeenFamRuleSuggest", s.has_seen_fam_rule_suggest);
    root.set("bHasSeenDrinkDeckHelp", s.has_seen_drink_deck_help);
    root.set("bHasSeenFirstPlayHelp", s.has_seen_first_play_help);
    root.set("bHasSeenLevelHelp", s.has_seen_level_help);
    root.set("bHasSeenFamTrickHelp", s.has_seen_fam_trick_help);
    root.set("bHasAcquiredRabbitMemo", s.has_acquired_rabbit_memo);
    root.set("bHasPressedChallengeButton", s.has_pressed_challenge_button);
    root.set("oneNightCount", s.one_night_count);
    root.set("coins", s.coins);
    root.set("playerLevel", s.player_level);
    root.set("totalXP", s.total_xp);
    root.set("runAlcoholConsumed", s.run_alcohol_consumed);
    root.set("gameLevel", s.game_level);
    root.set("levelWinCount", s.level_win_count);
    write_count_map(root, "skillItemRanks", s.skill_item_ranks);
    write_count_map(root, "seenSkillRanks", s.seen_skill_ranks);
    root.set("bHasWonAgainstFam", s.has_won_against_fam);
    root.set("bBarDrinkBonusPending", s.bar_drink_bonus_pending);
    root.set("bFamRoomMorningTalkPending", s.fam_room_morning_talk_pending);
    root.set("bFamInRoom", s.fam_in_room);
    return root;
}

Result<ProfileSave> profile_from_json(const Json& payload) {
    if (!payload.is_object()) {
        return Result<ProfileSave>::failure(ErrorCode::ValidationFailed,
                                            "profile payload must be a JSON object");
    }
    ProfileSave s = default_profile_save();
    const auto& o = payload.as_object();
    const std::string path = "profile";
    std::string error;
    if (!read_optional_string(o, "lastSavedTime", s.last_saved_time, path, error) ||
        !read_optional_int(o, "clearRoundIndex", s.clear_round_index, path, error) ||
        !read_id_list(o, "unlockedDrinkIDs", s.unlocked_drink_ids, path, error) ||
        !read_id_list(o, "currentSkillItemIDs", s.current_skill_item_ids, path, error) ||
        !read_id_list(o, "achievedEndingIDs", s.achieved_ending_ids, path, error) ||
        !read_id_list(o, "endingIDsReachedThisRun", s.ending_ids_reached_this_run, path,
                      error) ||
        !read_id_list(o, "acquiredTipIDs", s.acquired_tip_ids, path, error) ||
        !read_id_list(o, "readTipIDs", s.read_tip_ids, path, error) ||
        !read_id_list(o, "seenPaintingIDs", s.seen_painting_ids, path, error) ||
        !read_id_list(o, "ownedKeyItemIDs", s.owned_key_item_ids, path, error) ||
        !read_id_list(o, "everAcquiredKeyItemIDs", s.ever_acquired_key_item_ids, path, error) ||
        !read_id_list(o, "pendingNextRoundSoulIDs", s.pending_next_round_soul_ids, path, error) ||
        !read_id_list(o, "recentAcquiredSoulIDs", s.recent_acquired_soul_ids, path, error) ||
        !read_count_map(o, "acquiredSoulCounts", s.acquired_soul_counts, path, error) ||
        !read_count_map(o, "eachRoundWinCounts", s.each_round_win_counts, path, error) ||
        !read_search_state(o, s.search, error) ||
        !read_optional_bool(o, "bHasSeenFamRuleSuggest", s.has_seen_fam_rule_suggest, path,
                            error) ||
        !read_optional_bool(o, "bHasSeenDrinkDeckHelp", s.has_seen_drink_deck_help, path,
                            error) ||
        !read_optional_bool(o, "bHasSeenFirstPlayHelp", s.has_seen_first_play_help, path,
                            error) ||
        !read_optional_bool(o, "bHasSeenLevelHelp", s.has_seen_level_help, path, error) ||
        !read_optional_bool(o, "bHasSeenFamTrickHelp", s.has_seen_fam_trick_help, path, error) ||
        !read_optional_bool(o, "bHasAcquiredRabbitMemo", s.has_acquired_rabbit_memo, path,
                            error) ||
        !read_optional_bool(o, "bHasPressedChallengeButton", s.has_pressed_challenge_button,
                            path, error) ||
        !read_optional_int(o, "oneNightCount", s.one_night_count, path, error) ||
        !read_optional_int(o, "coins", s.coins, path, error) ||
        !read_optional_int(o, "playerLevel", s.player_level, path, error) ||
        !read_optional_int(o, "totalXP", s.total_xp, path, error) ||
        !read_optional_number(o, "runAlcoholConsumed", s.run_alcohol_consumed, path, error) ||
        !read_optional_int(o, "gameLevel", s.game_level, path, error) ||
        !read_optional_int(o, "levelWinCount", s.level_win_count, path, error) ||
        !read_count_map(o, "skillItemRanks", s.skill_item_ranks, path, error) ||
        !read_count_map(o, "seenSkillRanks", s.seen_skill_ranks, path, error) ||
        !read_optional_bool(o, "bHasWonAgainstFam", s.has_won_against_fam, path, error) ||
        !read_optional_bool(o, "bBarDrinkBonusPending", s.bar_drink_bonus_pending, path,
                            error) ||
        !read_optional_bool(o, "bFamRoomMorningTalkPending", s.fam_room_morning_talk_pending,
                            path, error) ||
        !read_optional_bool(o, "bFamInRoom", s.fam_in_room, path, error)) {
        return Result<ProfileSave>::failure(ErrorCode::ValidationFailed, error);
    }
    sanitize_profile_save(s);
    return Result<ProfileSave>::success(std::move(s));
}

namespace {

// b20 schema v1 -> v2: the 8 newly confirmed native BCS_SaveGame/GameLevel
// fields are optional on read and take their documented defaults. Parsing the
// validated v1 payload and re-emitting the v2 shape keeps the migration pure
// and deterministic (DgrsCodec sets schemaVersion = 2 afterwards).
bool migrate_profile_v1_to_v2(Json& payload, std::string& error) {
    auto parsed = profile_from_json(payload);
    if (!parsed.ok()) {
        error = "profile v1 payload invalid: " + parsed.error().message;
        return false;
    }
    payload = profile_to_json(parsed.value());
    return true;
}

}  // namespace

DgrsCodec make_profile_codec() {
    DgrsCodec codec("profile", kProfileSchemaVersion, &validate_profile_payload);
    codec.register_migration(1, &migrate_profile_v1_to_v2);
    return codec;
}

// --- Challenge ------------------------------------------------------------

ChallengeSave default_challenge_save() { return ChallengeSave{}; }

void sanitize_challenge_save(ChallengeSave& save) {
    sanitize_timestamp(save.last_saved_time, kMaxTimestampLength);
    save.max_started_internal_level =
        clamp_int(save.max_started_internal_level, 0, kMaxGameplayCounter);
    save.battle_round = clamp_int(save.battle_round, 0, kMaxGameplayCounter);
    save.bgm_game_level = clamp_int(save.bgm_game_level, 0, kMaxGameplayCounter);
}

bool validate_challenge_payload(const Json& payload, std::string& error) {
    if (!payload.is_object()) {
        error = "challenge payload must be a JSON object";
        return false;
    }
    const std::string path = "challenge";
    return validate_optional_string(payload, "lastSavedTime", path, 0, kMaxTimestampLength,
                                    error) &&
           validate_optional_int(payload, "maxStartedInternalLevel", path, 0,
                                 kMaxGameplayCounter, error) &&
           validate_optional_int(payload, "battleRound", path, 0, kMaxGameplayCounter, error) &&
           validate_optional_bool(payload, "battleUsesLevel4", path, error) &&
           validate_optional_int(payload, "bgmGameLevel", path, 0, kMaxGameplayCounter, error);
}

Json challenge_to_json(const ChallengeSave& save) {
    ChallengeSave s = save;
    sanitize_challenge_save(s);
    Json root = Json::object();
    root.set("lastSavedTime", s.last_saved_time);
    root.set("maxStartedInternalLevel", s.max_started_internal_level);
    root.set("battleRound", s.battle_round);
    root.set("battleUsesLevel4", s.battle_uses_level4);
    root.set("bgmGameLevel", s.bgm_game_level);
    return root;
}

Result<ChallengeSave> challenge_from_json(const Json& payload) {
    if (!payload.is_object()) {
        return Result<ChallengeSave>::failure(ErrorCode::ValidationFailed,
                                              "challenge payload must be a JSON object");
    }
    ChallengeSave s = default_challenge_save();
    const auto& o = payload.as_object();
    const std::string path = "challenge";
    std::string error;
    if (!read_optional_string(o, "lastSavedTime", s.last_saved_time, path, error) ||
        !read_optional_int(o, "maxStartedInternalLevel", s.max_started_internal_level, path,
                           error) ||
        !read_optional_int(o, "battleRound", s.battle_round, path, error) ||
        !read_optional_bool(o, "battleUsesLevel4", s.battle_uses_level4, path, error) ||
        !read_optional_int(o, "bgmGameLevel", s.bgm_game_level, path, error)) {
        return Result<ChallengeSave>::failure(ErrorCode::ValidationFailed, error);
    }
    sanitize_challenge_save(s);
    return Result<ChallengeSave>::success(std::move(s));
}

DgrsCodec make_challenge_codec() {
    return DgrsCodec("challenge", kChallengeSchemaVersion, &validate_challenge_payload);
}

// --- System ---------------------------------------------------------------

SystemSave default_system_save() { return SystemSave{}; }

void sanitize_system_save(SystemSave& save) {
    const std::string canonical = canonical_culture_name(save.language);
    if (canonical.empty()) {
        save.language.clear();
        save.no_language_select = true;
    } else {
        save.language = canonical;
        save.no_language_select = false;
    }
    sanitize_timestamp(save.last_window_title, kMaxWindowTitleLength);
}

bool validate_system_payload(const Json& payload, std::string& error) {
    if (!payload.is_object()) {
        error = "system payload must be a JSON object";
        return false;
    }
    const std::string path = "system";
    if (!validate_optional_string(payload, "language", path, 0, kMaxIdLength, error) ||
        !validate_optional_bool(payload, "noLanguageSelect", path, error) ||
        !validate_optional_bool(payload, "bootFlowPlayed", path, error) ||
        !validate_optional_string(payload, "lastWindowTitle", path, 0, kMaxWindowTitleLength,
                                  error)) {
        return false;
    }
    if (const Json* language = payload.find("language")) {
        const std::string value = language->as_string();
        if (!value.empty() && !is_supported_culture_name(value)) {
            error = "system.language must be empty or one of the 15 supported culture names";
            return false;
        }
    }
    return true;
}

Json system_to_json(const SystemSave& save) {
    SystemSave s = save;
    sanitize_system_save(s);
    Json root = Json::object();
    root.set("language", s.language);
    root.set("noLanguageSelect", s.no_language_select);
    root.set("bootFlowPlayed", s.boot_flow_played);
    root.set("lastWindowTitle", s.last_window_title);
    return root;
}

Result<SystemSave> system_from_json(const Json& payload) {
    if (!payload.is_object()) {
        return Result<SystemSave>::failure(ErrorCode::ValidationFailed,
                                           "system payload must be a JSON object");
    }
    SystemSave s = default_system_save();
    const auto& o = payload.as_object();
    const std::string path = "system";
    std::string error;
    if (!read_optional_string(o, "language", s.language, path, error) ||
        !read_optional_bool(o, "noLanguageSelect", s.no_language_select, path, error) ||
        !read_optional_bool(o, "bootFlowPlayed", s.boot_flow_played, path, error) ||
        !read_optional_string(o, "lastWindowTitle", s.last_window_title, path, error)) {
        return Result<SystemSave>::failure(ErrorCode::ValidationFailed, error);
    }
    sanitize_system_save(s);
    return Result<SystemSave>::success(std::move(s));
}

DgrsCodec make_system_codec() {
    return DgrsCodec("system", kSystemSchemaVersion, &validate_system_payload);
}

// --- Achievements ---------------------------------------------------------

AchievementsSave default_achievements_save() { return AchievementsSave{}; }

void sanitize_achievements_save(AchievementsSave& save) {
    std::map<std::string, AchievementRecord> records;
    for (const auto& kv : save.records) {
        if (!valid_id_token(kv.first)) continue;
        AchievementRecord record = kv.second;
        sanitize_timestamp(record.unlocked_at_utc, kMaxTimestampLength);
        records[kv.first] = record;
        if (records.size() >= kMaxAchievementRecords) break;
    }
    save.records = std::move(records);

    std::map<std::string, AchievementStatRecord> stats;
    for (const auto& kv : save.stats) {
        if (!valid_id_token(kv.first)) continue;
        AchievementStatRecord stat = kv.second;
        stat.value = clamp_int(stat.value, -kMaxGameplayCounter, kMaxGameplayCounter);
        stat.pending_delta =
            clamp_int(stat.pending_delta, -kMaxGameplayCounter, kMaxGameplayCounter);
        stats[kv.first] = stat;
        if (stats.size() >= kMaxAchievementStats) break;
    }
    save.stats = std::move(stats);
}

bool validate_achievements_payload(const Json& payload, std::string& error) {
    if (!payload.is_object()) {
        error = "achievements payload must be a JSON object";
        return false;
    }
    if (const Json* records = payload.find("records")) {
        if (!records->is_object()) {
            error = "achievements.records must be an object";
            return false;
        }
        const auto& m = records->as_object();
        if (m.size() > kMaxAchievementRecords) {
            error = "achievements.records exceeds maximum entries (" +
                    std::to_string(kMaxAchievementRecords) + ")";
            return false;
        }
        for (const auto& kv : m) {
            if (!valid_id_token(kv.first)) {
                error = "achievements.records key must be a printable ID token (1.." +
                        std::to_string(kMaxIdLength) + ")";
                return false;
            }
            const std::string path = "achievements.records." + kv.first;
            if (!kv.second.is_object()) {
                error = path + " must be an object";
                return false;
            }
            if (!validate_optional_bool(kv.second, "unlocked", path, error) ||
                !validate_optional_string(kv.second, "unlockedAtUtc", path, 0,
                                          kMaxTimestampLength, error) ||
                !validate_optional_bool(kv.second, "pending", path, error)) {
                return false;
            }
        }
    }
    if (const Json* stats = payload.find("stats")) {
        if (!stats->is_object()) {
            error = "achievements.stats must be an object";
            return false;
        }
        const auto& m = stats->as_object();
        if (m.size() > kMaxAchievementStats) {
            error = "achievements.stats exceeds maximum entries (" +
                    std::to_string(kMaxAchievementStats) + ")";
            return false;
        }
        for (const auto& kv : m) {
            if (!valid_id_token(kv.first)) {
                error = "achievements.stats key must be a printable ID token (1.." +
                        std::to_string(kMaxIdLength) + ")";
                return false;
            }
            const std::string path = "achievements.stats." + kv.first;
            if (!kv.second.is_object()) {
                error = path + " must be an object";
                return false;
            }
            if (!validate_optional_int(kv.second, "value", path, -kMaxGameplayCounter,
                                       kMaxGameplayCounter, error) ||
                !validate_optional_int(kv.second, "pendingDelta", path, -kMaxGameplayCounter,
                                       kMaxGameplayCounter, error)) {
                return false;
            }
        }
    }
    return true;
}

Json achievements_to_json(const AchievementsSave& save) {
    AchievementsSave s = save;
    sanitize_achievements_save(s);
    Json root = Json::object();
    Json records = Json::object();
    for (const auto& kv : s.records) {
        Json item = Json::object();
        item.set("unlocked", kv.second.unlocked);
        item.set("unlockedAtUtc", kv.second.unlocked_at_utc);
        item.set("pending", kv.second.pending);
        records.set(kv.first, std::move(item));
    }
    root.set("records", std::move(records));
    Json stats = Json::object();
    for (const auto& kv : s.stats) {
        Json item = Json::object();
        item.set("value", kv.second.value);
        item.set("pendingDelta", kv.second.pending_delta);
        stats.set(kv.first, std::move(item));
    }
    root.set("stats", std::move(stats));
    return root;
}

Result<AchievementsSave> achievements_from_json(const Json& payload) {
    if (!payload.is_object()) {
        return Result<AchievementsSave>::failure(ErrorCode::ValidationFailed,
                                                 "achievements payload must be a JSON object");
    }
    AchievementsSave save = default_achievements_save();
    std::string error;
    if (const Json* records = payload.find("records")) {
        if (!records->is_object()) {
            return Result<AchievementsSave>::failure(ErrorCode::ValidationFailed,
                                                     "achievements.records must be an object");
        }
        const auto& m = records->as_object();
        if (m.size() > kMaxAchievementRecords) {
            return Result<AchievementsSave>::failure(
                ErrorCode::ValidationFailed,
                "achievements.records exceeds maximum entries (" +
                    std::to_string(kMaxAchievementRecords) + ")");
        }
        for (const auto& kv : m) {
            if (!valid_id_token(kv.first)) {
                return Result<AchievementsSave>::failure(
                    ErrorCode::ValidationFailed,
                    "achievements.records key must be a printable ID token (1.." +
                        std::to_string(kMaxIdLength) + ")");
            }
            AchievementRecord record;
            if (!read_achievement_record(kv.second, record, "achievements.records." + kv.first,
                                         error)) {
                return Result<AchievementsSave>::failure(ErrorCode::ValidationFailed, error);
            }
            save.records[kv.first] = record;
        }
    }
    if (const Json* stats = payload.find("stats")) {
        if (!stats->is_object()) {
            return Result<AchievementsSave>::failure(ErrorCode::ValidationFailed,
                                                     "achievements.stats must be an object");
        }
        const auto& m = stats->as_object();
        if (m.size() > kMaxAchievementStats) {
            return Result<AchievementsSave>::failure(
                ErrorCode::ValidationFailed,
                "achievements.stats exceeds maximum entries (" +
                    std::to_string(kMaxAchievementStats) + ")");
        }
        for (const auto& kv : m) {
            if (!valid_id_token(kv.first)) {
                return Result<AchievementsSave>::failure(
                    ErrorCode::ValidationFailed,
                    "achievements.stats key must be a printable ID token (1.." +
                        std::to_string(kMaxIdLength) + ")");
            }
            AchievementStatRecord stat;
            if (!read_achievement_stat(kv.second, stat, "achievements.stats." + kv.first,
                                       error)) {
                return Result<AchievementsSave>::failure(ErrorCode::ValidationFailed, error);
            }
            save.stats[kv.first] = stat;
        }
    }
    sanitize_achievements_save(save);
    return Result<AchievementsSave>::success(std::move(save));
}

DgrsCodec make_achievements_codec() {
    return DgrsCodec("achievements", kAchievementsSchemaVersion,
                     &validate_achievements_payload);
}

// --- Typed stores ---------------------------------------------------------

namespace {

template <typename T, typename ParseFn>
bool parse_or_default(const Json& payload, T& value_out, T default_value, ParseFn parse,
                      LoadStatus& status, ErrorCode& error, bool& used_defaults,
                      std::string& detail) {
    auto parsed = parse(payload);
    if (parsed.ok()) {
        value_out = parsed.take();
        return true;
    }
    value_out = default_value;
    used_defaults = true;
    error = parsed.error().code;
    status = LoadStatus::DefaultsAfterCorruption;
    detail += "; payload decode failed: " + parsed.error().message;
    return false;
}

}  // namespace

ProfileStore::ProfileStore(std::string path, StoreOptions options)
    : store_(make_profile_codec(), std::move(path), options) {}

ProfileLoadOutcome ProfileStore::load() const {
    ProfileLoadOutcome out;
    out.save = default_profile_save();
    LoadOutcome raw = store_.load(profile_to_json(out.save));
    out.status = raw.status;
    out.error = raw.error;
    out.detail = raw.detail;
    out.used_defaults = raw.used_defaults;
    parse_or_default(raw.payload, out.save, default_profile_save(), &profile_from_json,
                     out.status, out.error, out.used_defaults, out.detail);
    return out;
}

Result<void> ProfileStore::save(const ProfileSave& save) const {
    ProfileSave sanitized = save;
    sanitize_profile_save(sanitized);
    return store_.save(profile_to_json(sanitized));
}

ChallengeStore::ChallengeStore(std::string path, StoreOptions options)
    : store_(make_challenge_codec(), std::move(path), options) {}

ChallengeLoadOutcome ChallengeStore::load() const {
    ChallengeLoadOutcome out;
    out.save = default_challenge_save();
    LoadOutcome raw = store_.load(challenge_to_json(out.save));
    out.status = raw.status;
    out.error = raw.error;
    out.detail = raw.detail;
    out.used_defaults = raw.used_defaults;
    parse_or_default(raw.payload, out.save, default_challenge_save(), &challenge_from_json,
                     out.status, out.error, out.used_defaults, out.detail);
    return out;
}

Result<void> ChallengeStore::save(const ChallengeSave& save) const {
    ChallengeSave sanitized = save;
    sanitize_challenge_save(sanitized);
    return store_.save(challenge_to_json(sanitized));
}

SystemStore::SystemStore(std::string path, StoreOptions options)
    : store_(make_system_codec(), std::move(path), options) {}

SystemLoadOutcome SystemStore::load() const {
    SystemLoadOutcome out;
    out.save = default_system_save();
    LoadOutcome raw = store_.load(system_to_json(out.save));
    out.status = raw.status;
    out.error = raw.error;
    out.detail = raw.detail;
    out.used_defaults = raw.used_defaults;
    parse_or_default(raw.payload, out.save, default_system_save(), &system_from_json,
                     out.status, out.error, out.used_defaults, out.detail);
    return out;
}

Result<void> SystemStore::save(const SystemSave& save) const {
    SystemSave sanitized = save;
    sanitize_system_save(sanitized);
    return store_.save(system_to_json(sanitized));
}

AchievementsStore::AchievementsStore(std::string path, StoreOptions options)
    : store_(make_achievements_codec(), std::move(path), options) {}

AchievementsLoadOutcome AchievementsStore::load() const {
    AchievementsLoadOutcome out;
    out.save = default_achievements_save();
    LoadOutcome raw = store_.load(achievements_to_json(out.save));
    out.status = raw.status;
    out.error = raw.error;
    out.detail = raw.detail;
    out.used_defaults = raw.used_defaults;
    parse_or_default(raw.payload, out.save, default_achievements_save(),
                     &achievements_from_json, out.status, out.error, out.used_defaults,
                     out.detail);
    return out;
}

Result<void> AchievementsStore::save(const AchievementsSave& save) const {
    AchievementsSave sanitized = save;
    sanitize_achievements_save(sanitized);
    return store_.save(achievements_to_json(sanitized));
}

}  // namespace save
}  // namespace dg
