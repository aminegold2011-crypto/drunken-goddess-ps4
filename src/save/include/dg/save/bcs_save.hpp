// Typed models and canonical GVAS serializers for the original game's save
// classes recovered from the UE 5.8 shipping build (see
// docs/gameplay/save_format_host.md for the byte-to-evidence map):
//
//   * /Script/Bacchus.BCS_SaveGame          (profile slot "GameData")
//   * /Script/Bacchus.BCS_SystemSaveGame    (system slot "SystemData")
//   * /Script/Bacchus.BCS_GameUserSettings  (GVAS representation)
//   * /Script/Bacchus.BCS_SearchSaveState   (nested struct in BCS_SaveGame)
//   * BCS_SearchSavedSoulAssignment / BCS_SearchSavedRabbitAssignment
//
// The typed serializers mirror the original writer's canonical form:
//   * properties are emitted in recovered schema (class) order
//   * scalar/bool/name/struct properties equal to the recovered object default
//     are omitted (observed 0-tag default file and partial captures)
//   * empty arrays/maps are omitted
//   * array-of-struct elements emit every field in schema order even when
//     equal to its default (observed SpotName="None", SoulID="None")
//   * MapProperty payloads carry removedCount=0 followed by entries in order
//   * BoolProperty has Size=0 and TagByte 0x10 (true) / 0x00 (false)
//
// Unknown properties (a newer/forward field inside an otherwise supported
// SaveDataVersion) are preserved verbatim and reported explicitly; unknown
// enum values are refused with ErrorCode::ValidationFailed.  SaveDataVersion
// is accepted for any int32 >= 0 with no upper bound (the live original writer
// emits 19 for BCS_SaveGame and 1 for BCS_SystemSaveGame); negative values are
// refused with ErrorCode::ValidationFailed.
#pragma once

#include <cstdint>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "dg/save/error.hpp"
#include "dg/save/gvas.hpp"

namespace dg {
namespace save {

constexpr const char* kBcsSaveGameClass = "/Script/Bacchus.BCS_SaveGame";
constexpr const char* kBcsSystemSaveGameClass = "/Script/Bacchus.BCS_SystemSaveGame";
constexpr const char* kBcsGameUserSettingsClass = "/Script/Bacchus.BCS_GameUserSettings";
constexpr const char* kBcsSearchSaveStateStruct = "BCS_SearchSaveState";
constexpr const char* kBcsSearchSavedSoulAssignmentStruct = "BCS_SearchSavedSoulAssignment";
constexpr const char* kBcsSearchSavedRabbitAssignmentStruct =
    "BCS_SearchSavedRabbitAssignment";
constexpr const char* kBcsScriptPackage = "/Script/Bacchus";

// Historical clean-room schema version kept for the playthrough trace golden
// (tests/playthrough/test_playthrough.cpp expects SystemData 1869 B /
// "en-US").  The live original writer emits SaveDataVersion=19 for
// BCS_SaveGame and 1 for BCS_SystemSaveGame (see below); loaders accept any
// SaveDataVersion >= 0 and preserve the stored value verbatim.
constexpr int32_t kCurrentBcsSaveDataVersion = 3;

// Live original writer values recovered for fix10:
//   * BCS_SaveGame: the sync writer (VA 0x144e0608a) stores 19 at object+0x28;
//     live GameData captures carry SaveDataVersion=19 (2,190 B).
//   * BCS_SystemSaveGame: live SystemData captures carry SaveDataVersion=1,
//     CultureName="en" (1,866 B, sha256 7f28e2308ec9...c67bcb0).
constexpr int32_t kFreshBcsSaveGameDataVersion = 19;
constexpr int32_t kFreshBcsSystemSaveDataVersion = 1;
constexpr const char* kFreshBcsSystemCulture = "en";

// EBCS_Difficulty members (mappings_misc.txt: 0=Normal, 1=Hard).
enum class BcsDifficulty : int32_t {
    Normal = 0,
    Hard = 1,
};

// EBCS_TextSpeedType members (0=Slow, 1=Normal, 2=Fast, 3=Maximum).
enum class BcsTextSpeedType : int32_t {
    Slow = 0,
    Normal = 1,
    Fast = 2,
    Maximum = 3,
};

// GVAS EnumProperty value strings ("EBCS_Difficulty::Hard").
const char* bcs_difficulty_gvas_value(BcsDifficulty value);
bool parse_bcs_difficulty_gvas(std::string_view text, BcsDifficulty& out);
const char* bcs_text_speed_gvas_value(BcsTextSpeedType value);
bool parse_bcs_text_speed_gvas(std::string_view text, BcsTextSpeedType& out);

// INI config enum strings ("EBCS_TextSpeedType_Normal" observed on disk).
// The difficulty INI spelling follows the same pattern (hypothesis until an
// INI carrying a non-default difficulty is observed) and also accepts the
// GVAS "::" form and the bare member name.
const char* bcs_text_speed_ini_value(BcsTextSpeedType value);
bool parse_bcs_text_speed_ini(std::string_view text, BcsTextSpeedType& out);
const char* bcs_difficulty_ini_value(BcsDifficulty value);
bool parse_bcs_difficulty_ini(std::string_view text, BcsDifficulty& out);

// Insertion-ordered map so parse -> serialize preserves the original entry
// order byte for byte (UE TMap wire order is not sorted, so a std::map could
// reorder captured maps).
template <typename K, typename V>
struct BcsMap {
    std::vector<std::pair<K, V>> entries;

    bool empty() const { return entries.empty(); }
    size_t size() const { return entries.size(); }
    void clear() { entries.clear(); }

    const V* find(const K& key) const {
        for (const auto& entry : entries) {
            if (entry.first == key) return &entry.second;
        }
        return nullptr;
    }
    V* find(const K& key) {
        for (auto& entry : entries) {
            if (entry.first == key) return &entry.second;
        }
        return nullptr;
    }
    V& operator[](const K& key) {
        if (V* existing = find(key)) return *existing;
        entries.emplace_back(key, V{});
        return entries.back().second;
    }
    void set(const K& key, const V& value) { (*this)[key] = value; }
    bool erase(const K& key) {
        for (auto it = entries.begin(); it != entries.end(); ++it) {
            if (it->first == key) {
                entries.erase(it);
                return true;
            }
        }
        return false;
    }
    bool operator==(const BcsMap& other) const { return entries == other.entries; }
    bool operator!=(const BcsMap& other) const { return !(*this == other); }
};

struct BcsSearchSavedSoulAssignment {
    std::string spot_name = "None";
    std::string soul_id = "None";
    std::vector<GvasProperty> unknown_properties;  // preserved verbatim

    bool operator==(const BcsSearchSavedSoulAssignment& o) const {
        return spot_name == o.spot_name && soul_id == o.soul_id &&
               unknown_properties.size() == o.unknown_properties.size();
    }
    bool operator!=(const BcsSearchSavedSoulAssignment& o) const { return !(*this == o); }
};

struct BcsSearchSavedRabbitAssignment {
    std::string spot_name = "None";
    std::string memo_id = "None";
    bool found = false;
    std::vector<GvasProperty> unknown_properties;  // preserved verbatim

    bool operator==(const BcsSearchSavedRabbitAssignment& o) const {
        return spot_name == o.spot_name && memo_id == o.memo_id && found == o.found &&
               unknown_properties.size() == o.unknown_properties.size();
    }
    bool operator!=(const BcsSearchSavedRabbitAssignment& o) const { return !(*this == o); }
};

// BCS_SearchSaveState (class default verified by probe34 raw memory dump:
// bInProgress=false, bWin=true, all other fields zero/empty/"None").
struct BcsSearchSaveState {
    bool in_progress = false;
    bool win = true;
    int32_t player_alcohol = 0;
    int32_t fam_alcohol = 0;
    int32_t remaining_search_count = 0;
    int32_t max_search_count = 0;
    std::vector<BcsSearchSavedSoulAssignment> soul_assignments;
    std::string rabbit_spot_name = "None";
    bool rabbit_found = false;
    std::vector<BcsSearchSavedRabbitAssignment> rabbit_assignments;
    bool fam_room_documents_read = false;
    bool bar_drink_used = false;

    std::vector<GvasProperty> unknown_properties;  // preserved verbatim

    bool operator==(const BcsSearchSaveState& o) const {
        return in_progress == o.in_progress && win == o.win &&
               player_alcohol == o.player_alcohol && fam_alcohol == o.fam_alcohol &&
               remaining_search_count == o.remaining_search_count &&
               max_search_count == o.max_search_count &&
               soul_assignments == o.soul_assignments &&
               rabbit_spot_name == o.rabbit_spot_name && rabbit_found == o.rabbit_found &&
               rabbit_assignments == o.rabbit_assignments &&
               fam_room_documents_read == o.fam_room_documents_read &&
               bar_drink_used == o.bar_drink_used &&
               unknown_properties.size() == o.unknown_properties.size();
    }
    bool operator!=(const BcsSearchSaveState& o) const { return !(*this == o); }
};

// BCS_SaveGame class defaults recovered from probe33 raw object dump:
// GameLevel=1, ChallengeMaxStartedInternalLevel=1, PlayerLevel=1, everything
// else zero/false/empty (difficulty Normal, LastSavedTime 0, SearchState
// default).  A default-valued object serializes to the 1763-byte 0-tag file.
struct BcsSaveGame {
    int32_t save_data_version = 0;
    int32_t clear_round_index = 0;
    int32_t game_level = 1;
    int32_t level_win_count = 0;
    int32_t challenge_max_started_internal_level = 1;
    int32_t challenge_battle_round = 0;
    bool challenge_battle_uses_level4 = false;
    int32_t challenge_bgm_game_level = 0;
    BcsMap<int32_t, int32_t> each_round_win_counts;
    std::vector<int32_t> unlocked_drink_ids;
    std::vector<int32_t> current_skill_item_ids;
    BcsMap<int32_t, int32_t> skill_item_ranks;
    BcsMap<int32_t, int32_t> seen_skill_ranks;
    std::vector<int32_t> achieved_ending_ids;
    std::vector<int32_t> ending_ids_reached_this_run;
    bool has_seen_fam_rule_suggest = false;
    bool has_seen_drink_deck_help = false;
    bool has_seen_first_play_help = false;
    bool has_seen_level_help = false;
    bool has_seen_fam_trick_help = false;
    bool has_acquired_rabbit_memo = false;
    std::vector<std::string> acquired_tip_ids;
    std::vector<std::string> read_tip_ids;
    std::vector<std::string> seen_painting_ids;
    bool has_pressed_challenge_button = false;
    bool fam_in_room = false;
    bool fam_room_morning_talk_pending = false;
    int32_t one_night_count = 0;
    bool has_won_against_fam = false;
    int32_t alcohol_max = 0;
    int32_t persistent_alcohol_max_bonus = 0;
    int32_t coins = 0;
    int32_t lp = 0;
    int32_t initial_active_trick_count = 0;
    int32_t player_level = 1;
    int32_t total_xp = 0;
    BcsDifficulty difficulty = BcsDifficulty::Normal;
    int32_t run_alcohol_consumed = 0;
    bool bar_drink_bonus_pending = false;
    uint64_t last_saved_time = 0;  // FDateTime ticks (struct is 8 bytes, tag 0x08)
    BcsMap<std::string, int32_t> acquired_soul_counts;
    std::vector<std::string> owned_key_item_ids;
    std::vector<std::string> ever_acquired_key_item_ids;
    std::vector<std::string> pending_next_round_soul_ids;
    std::vector<std::string> recent_acquired_soul_ids;
    BcsSearchSaveState search_state;

    bool operator==(const BcsSaveGame& o) const;
    bool operator!=(const BcsSaveGame& o) const { return !(*this == o); }
};

// BCS_SystemSaveGame defaults from probe33: SaveDataVersion=0, CultureName="".
struct BcsSystemSaveGame {
    int32_t save_data_version = 0;
    std::string culture_name;

    bool operator==(const BcsSystemSaveGame& o) const {
        return save_data_version == o.save_data_version && culture_name == o.culture_name;
    }
    bool operator!=(const BcsSystemSaveGame& o) const { return !(*this == o); }
};

// BCS_GameUserSettings class defaults from probe32 raw object dump:
// TextSpeedType=Normal(1), volumes 100, look sensitivity 3, bSpecialScreenEffect=true,
// SearchFieldOfView=80, SearchMoveSpeedPercent=100, bInvertLookY*=false,
// MoveKeyPreset="WASD", BorderlessRenderResolution=(0,0),
// DialogueTextSpeedScale=1.0f, bDialogueIgnoreUserTextSpeed=false,
// bBacchusDefaultsApplied=true, bMoveKeyPresetInitialized=true.
struct BcsGameUserSettings {
    BcsTextSpeedType text_speed_type = BcsTextSpeedType::Normal;
    int32_t sound_volume_master = 100;
    int32_t sound_volume_bgm = 100;
    int32_t sound_volume_se = 100;
    int32_t sound_volume_voice = 100;
    int32_t look_sensitivity_mouse = 3;
    int32_t look_sensitivity_gamepad = 3;
    bool special_screen_effect = true;
    int32_t search_field_of_view = 80;
    int32_t search_move_speed_percent = 100;
    bool invert_look_y_mouse = false;
    bool invert_look_y_gamepad = false;
    std::string move_key_preset = "WASD";
    int32_t borderless_render_resolution_x = 0;
    int32_t borderless_render_resolution_y = 0;
    float dialogue_text_speed_scale = 1.0f;
    bool dialogue_ignore_user_text_speed = false;
    bool bacchus_defaults_applied = true;
    bool move_key_preset_initialized = true;

    bool operator==(const BcsGameUserSettings& o) const;
    bool operator!=(const BcsGameUserSettings& o) const { return !(*this == o); }
};

// ---------------------------------------------------------------------------
// Property-list level conversion.  Unknown properties are collected into
// unknown_fields as "Path.Name (PropertyType)" descriptions and preserved in
// the corresponding unknown_properties vector on the typed struct.
// ---------------------------------------------------------------------------
Result<BcsSearchSaveState> bcs_search_state_from_properties(
    const std::vector<GvasProperty>& properties,
    std::vector<std::string>* unknown_fields = nullptr,
    const std::string& path_prefix = "SearchState");

Result<std::vector<GvasProperty>> bcs_search_state_to_properties(
    const BcsSearchSaveState& state, bool force_all_fields = false);

Result<BcsSaveGame> bcs_savegame_from_properties(
    const std::vector<GvasProperty>& properties,
    std::vector<std::string>* unknown_fields = nullptr);

Result<std::vector<GvasProperty>> bcs_savegame_to_properties(
    const BcsSaveGame& game, const std::vector<GvasProperty>& extra_properties = {});

Result<BcsSystemSaveGame> bcs_system_savegame_from_properties(
    const std::vector<GvasProperty>& properties,
    std::vector<std::string>* unknown_fields = nullptr);

Result<std::vector<GvasProperty>> bcs_system_savegame_to_properties(
    const BcsSystemSaveGame& save, const std::vector<GvasProperty>& extra_properties = {});

Result<BcsGameUserSettings> bcs_game_user_settings_from_properties(
    const std::vector<GvasProperty>& properties,
    std::vector<std::string>* unknown_fields = nullptr);

Result<std::vector<GvasProperty>> bcs_game_user_settings_to_properties(
    const BcsGameUserSettings& settings,
    const std::vector<GvasProperty>& extra_properties = {});

// ---------------------------------------------------------------------------
// File-level GVAS load/save.  The File structs retain the parsed header and
// any unknown properties so load -> save is byte-exact even for forward
// fields; typed field edits are then re-serialized canonically.
// ---------------------------------------------------------------------------
struct BcsSaveGameFile {
    GvasHeader header = default_gvas_header();
    BcsSaveGame game;
    std::vector<GvasProperty> unknown_properties;  // appended after known fields
    std::vector<std::string> unknown_fields;       // explicit descriptions
};

struct BcsSystemSaveFile {
    GvasHeader header = default_gvas_header();
    BcsSystemSaveGame data;
    std::vector<GvasProperty> unknown_properties;
    std::vector<std::string> unknown_fields;
};

struct BcsGameUserSettingsFile {
    GvasHeader header = default_gvas_header();
    BcsGameUserSettings settings;
    std::vector<GvasProperty> unknown_properties;
    std::vector<std::string> unknown_fields;
};

// Default loaders use the original shipping loader's container policy
// (GvasParseOptions::tolerant_version, VA 0x142890130): GVAS FileVersion >= 3
// is accepted and parsed with the recovered v3 layout (no package-version
// floor, no upper bound), SaveDataVersion >= 0 is accepted with no upper bound
// (the live original writer emits 19 for BCS_SaveGame and 1 for
// BCS_SystemSaveGame), and the loaded header/version are preserved verbatim so
// load -> save is byte-exact.  The strict container parser remains available
// through parse_gvas(bytes) with default options; magic, CustomVersionFormat,
// class name, sizes, trailer and typed field validation are always enforced.
Result<BcsSaveGameFile> load_bcs_savegame_file(std::string_view bytes);
Result<std::string> save_bcs_savegame_file(const BcsSaveGameFile& file);

Result<BcsSystemSaveFile> load_bcs_system_save_file(std::string_view bytes);
Result<std::string> save_bcs_system_save_file(const BcsSystemSaveFile& file);

Result<BcsGameUserSettingsFile> load_bcs_game_user_settings_file(std::string_view bytes);
Result<std::string> save_bcs_game_user_settings_file(const BcsGameUserSettingsFile& file);

// Convenience wrappers that drop the preserved header/unknown properties.
Result<BcsSaveGame> load_bcs_savegame(std::string_view bytes,
                                      std::vector<std::string>* unknown_fields = nullptr);
Result<std::string> save_bcs_savegame(
    const BcsSaveGame& game, const std::vector<GvasProperty>& extra_properties = {});
Result<BcsSystemSaveGame> load_bcs_system_savegame(
    std::string_view bytes, std::vector<std::string>* unknown_fields = nullptr);
Result<std::string> save_bcs_system_savegame(
    const BcsSystemSaveGame& save, const std::vector<GvasProperty>& extra_properties = {});
Result<BcsGameUserSettings> load_bcs_game_user_settings(
    std::string_view bytes, std::vector<std::string>* unknown_fields = nullptr);
Result<std::string> save_bcs_game_user_settings(
    const BcsGameUserSettings& settings,
    const std::vector<GvasProperty>& extra_properties = {});

// Explicit tolerant aliases (identical to the default loaders above).
Result<BcsSaveGameFile> load_bcs_savegame_file_tolerant(std::string_view bytes);
Result<BcsSystemSaveFile> load_bcs_system_save_file_tolerant(std::string_view bytes);
Result<BcsGameUserSettingsFile> load_bcs_game_user_settings_file_tolerant(
    std::string_view bytes);

Result<BcsSaveGame> load_bcs_savegame_tolerant(
    std::string_view bytes, std::vector<std::string>* unknown_fields = nullptr);
Result<BcsSystemSaveGame> load_bcs_system_savegame_tolerant(
    std::string_view bytes, std::vector<std::string>* unknown_fields = nullptr);
Result<BcsGameUserSettings> load_bcs_game_user_settings_tolerant(
    std::string_view bytes, std::vector<std::string>* unknown_fields = nullptr);

}  // namespace save
}  // namespace dg
