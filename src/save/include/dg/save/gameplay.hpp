// b08-reconciled gameplay save payloads (profile/challenge/system/
// achievements), defensive validation/sanitization and DGRS typed stores.
//
// Every field name below traces to task b08's original-build evidence
// (analysis/gameplay/save_schema.json on branch agent-58/b08, commit
// 3e8c286). Task b20 resolved the 39 b08 transient/runtime tokens using
// native usmap reflection (BCS_SaveGame = 46 own UPROPERTYs), Blueprint
// kismet and event-script consumers; the 8 new profile fields and the
// v1->v2 migration come from that evidence (analysis/gameplay/
// b20_token_evidence.json). Native UPROPERTY offsets/runtime defaults are
// still undecoded; clean-room JSON types are explicit choices documented in
// docs/architecture/save_schema_evidence.md. These files are NOT compatible
// with the original game's save format.
#pragma once

#include <map>
#include <string>
#include <vector>

#include "dg/save/dgrs.hpp"
#include "dg/save/error.hpp"
#include "dg/save/json.hpp"
#include "dg/save/store.hpp"

namespace dg {
namespace save {

constexpr int kProfileSchemaVersion = 2;
constexpr int kChallengeSchemaVersion = 1;
constexpr int kSystemSchemaVersion = 1;
constexpr int kAchievementsSchemaVersion = 1;

// Defensive caps applied on validation and sanitization (b08
// ps4_storage_plan.platform_adaptations: cap saved collections on load).
constexpr size_t kMaxIdEntries = 1024;
constexpr size_t kMaxIdLength = 64;
constexpr size_t kMaxAssignments = 256;
constexpr size_t kMaxTimestampLength = 64;
constexpr size_t kMaxTextLength = 128;
constexpr size_t kMaxWindowTitleLength = 256;
constexpr size_t kMaxAchievementRecords = 256;
constexpr size_t kMaxAchievementStats = 512;
constexpr int kMaxGameplayCounter = 1000000000;

// --- Profile (Normal-mode BCS_SaveGame + embedded BCS_SearchSaveState) -----

// BCS_SearchSavedSoulAssignment. b08 observed the struct name; SpotID/SoulID
// are hypothesized candidate field tokens. Native type (int32/FName)
// unresolved; stored as canonical string tokens (JSON integers accepted when
// reading and converted to decimal strings).
struct SoulAssignment {
    std::string spot_id;
    std::string soul_id;
};

// BCS_SearchSavedRabbitAssignment. SpotName/MemoID/bFaceDown are confirmed
// field tokens in the struct cluster; SpotName/MemoID native type unresolved
// (stored as canonical string tokens).
struct RabbitAssignment {
    std::string spot_name;
    std::string memo_id;
    bool face_down = false;
};

// BCS_SearchSaveState (14 confirmed field-name tokens).
struct SearchState {
    bool in_progress = false;          // bInProgress
    bool win = false;                  // bWin
    double player_alcohol = 0.0;       // PlayerAlcohol (int32/float unresolved)
    double fam_alcohol = 0.0;          // FamAlcohol (int32/float unresolved)
    int remaining_search_count = 0;    // RemainingSearchCount
    int max_search_count = 0;          // MaxSearchCount
    std::string lock_drink;            // LockDrink (semantic type unresolved)
    bool reset_glass_location = false; // bResetGlassLocation
    std::vector<SoulAssignment> soul_assignments;
    std::string rabbit_spot_name;
    bool rabbit_found = false;
    std::vector<RabbitAssignment> rabbit_assignments;
    bool fam_room_documents_read = false;  // bFamRoomDocumentsRead
    bool bar_drink_used = false;           // bBarDrinkUsed
};

bool operator==(const SoulAssignment& a, const SoulAssignment& b);
bool operator==(const RabbitAssignment& a, const RabbitAssignment& b);
bool operator==(const SearchState& a, const SearchState& b);

// Normal-mode save. Top-level schemaVersion carries SaveDataVersion; the 4
// challenge-target fields live in ChallengeSave instead. ID collections use
// canonical string tokens because b08's native types are hypothesized
// (int32/FName); JSON integers are accepted on read and normalized to decimal.
struct ProfileSave {
    std::string last_saved_time;  // LastSavedTime (FDateTime/int64 unresolved)
    int clear_round_index = 0;    // ClearRoundIndex
    std::vector<std::string> unlocked_drink_ids;
    std::vector<std::string> current_skill_item_ids;
    std::vector<std::string> achieved_ending_ids;
    std::vector<std::string> ending_ids_reached_this_run;
    std::vector<std::string> acquired_tip_ids;
    std::vector<std::string> read_tip_ids;
    std::vector<std::string> seen_painting_ids;
    std::vector<std::string> owned_key_item_ids;
    std::vector<std::string> ever_acquired_key_item_ids;
    std::vector<std::string> pending_next_round_soul_ids;
    std::vector<std::string> recent_acquired_soul_ids;
    std::map<std::string, int> acquired_soul_counts;
    std::map<std::string, int> each_round_win_counts;
    SearchState search;  // SearchState
    bool has_seen_fam_rule_suggest = false;
    bool has_seen_drink_deck_help = false;
    bool has_seen_first_play_help = false;
    bool has_seen_level_help = false;
    bool has_seen_fam_trick_help = false;
    bool has_acquired_rabbit_memo = false;
    bool has_pressed_challenge_button = false;
    int one_night_count = 0;
    int coins = 0;
    int player_level = 0;
    int total_xp = 0;
    double run_alcohol_consumed = 0.0;  // RunAlcoholConsumed (int32/float unresolved)

    // --- b20 native-reflection confirmed BCS_SaveGame fields (schema v2) ---
    // Native BCS_SaveGame: GameLevel int32, LevelWinCount int32,
    // SkillItemRanks TMap<int32,int32>, SeenSkillRanks TMap<int32,int32>,
    // bHasWonAgainstFam/bBarDrinkBonusPending/bFamRoomMorningTalkPending/
    // bFamInRoom bool. Map keys are int32 IDs stored as canonical decimal
    // string tokens (matching all other clean-room ID maps).
    int game_level = 0;                    // GameLevel (mirror: CurrentGameLevel)
    int level_win_count = 0;               // LevelWinCount (mirror: CurrentLevelWinCount)
    std::map<std::string, int> skill_item_ranks;  // SkillItemRanks
    std::map<std::string, int> seen_skill_ranks;  // SeenSkillRanks
    bool has_won_against_fam = false;              // bHasWonAgainstFam
    bool bar_drink_bonus_pending = false;          // bBarDrinkBonusPending
    bool fam_room_morning_talk_pending = false;    // bFamRoomMorningTalkPending
    bool fam_in_room = false;                      // bFamInRoom
};

bool operator==(const ProfileSave& a, const ProfileSave& b);
bool operator!=(const ProfileSave& a, const ProfileSave& b);

ProfileSave default_profile_save();
void sanitize_profile_save(ProfileSave& save);
bool validate_profile_payload(const Json& payload, std::string& error);
Json profile_to_json(const ProfileSave& save);
Result<ProfileSave> profile_from_json(const Json& payload);
DgrsCodec make_profile_codec();

// --- Challenge (BCS_SaveGame challenge-target fields) ----------------------

struct ChallengeSave {
    std::string last_saved_time;
    int max_started_internal_level = 0;  // ChallengeMaxStartedInternalLevel
    int battle_round = 0;                // ChallengeBattleRound
    bool battle_uses_level4 = false;     // bChallengeBattleUsesLevel4
    int bgm_game_level = 0;              // ChallengeBGMGameLevel
};

bool operator==(const ChallengeSave& a, const ChallengeSave& b);
bool operator!=(const ChallengeSave& a, const ChallengeSave& b);

ChallengeSave default_challenge_save();
void sanitize_challenge_save(ChallengeSave& save);
bool validate_challenge_payload(const Json& payload, std::string& error);
Json challenge_to_json(const ChallengeSave& save);
Result<ChallengeSave> challenge_from_json(const Json& payload);
DgrsCodec make_challenge_codec();

// --- System (BCS_SystemSaveGame candidate; contents largely unresolved) ----

struct SystemSave {
    // Saved display culture (one of the 15 canonical culture names), or ""
    // when no language has been selected yet.
    std::string language;
    bool no_language_select = true;  // NoLanguageSelect
    bool boot_flow_played = false;   // bootFlowPlayed (hypothesized storage)
    // LastWindowTitle (hypothesized): PC window-manager string; reserved and
    // written empty on PS4 by callers.
    std::string last_window_title;
};

bool operator==(const SystemSave& a, const SystemSave& b);
bool operator!=(const SystemSave& a, const SystemSave& b);

SystemSave default_system_save();
void sanitize_system_save(SystemSave& save);
bool validate_system_payload(const Json& payload, std::string& error);
Json system_to_json(const SystemSave& save);
Result<SystemSave> system_from_json(const Json& payload);
DgrsCodec make_system_codec();

// --- Achievements local records/stats --------------------------------------

struct AchievementRecord {
    bool unlocked = false;
    std::string unlocked_at_utc;  // UnlockedAtUtc (FDateTime/string unresolved)
    bool pending = false;         // bPending
};

struct AchievementStatRecord {
    int value = 0;
    int pending_delta = 0;  // PendingDelta
};

bool operator==(const AchievementRecord& a, const AchievementRecord& b);
bool operator==(const AchievementStatRecord& a, const AchievementStatRecord& b);

struct AchievementsSave {
    std::map<std::string, AchievementRecord> records;
    std::map<std::string, AchievementStatRecord> stats;
};

bool operator==(const AchievementsSave& a, const AchievementsSave& b);
bool operator!=(const AchievementsSave& a, const AchievementsSave& b);

AchievementsSave default_achievements_save();
void sanitize_achievements_save(AchievementsSave& save);
bool validate_achievements_payload(const Json& payload, std::string& error);
Json achievements_to_json(const AchievementsSave& save);
Result<AchievementsSave> achievements_from_json(const Json& payload);
DgrsCodec make_achievements_codec();

// --- Typed DGRS stores ------------------------------------------------------

struct ProfileLoadOutcome {
    ProfileSave save;
    LoadStatus status = LoadStatus::IoFailure;
    ErrorCode error = ErrorCode::Ok;
    std::string detail;
    bool used_defaults = true;
};

class ProfileStore {
public:
    explicit ProfileStore(std::string path, StoreOptions options = {});
    ProfileLoadOutcome load() const;
    Result<void> save(const ProfileSave& save) const;
    const DgrsStore& store() const { return store_; }
    const std::string& path() const { return store_.primary_path(); }

private:
    DgrsStore store_;
};

struct ChallengeLoadOutcome {
    ChallengeSave save;
    LoadStatus status = LoadStatus::IoFailure;
    ErrorCode error = ErrorCode::Ok;
    std::string detail;
    bool used_defaults = true;
};

class ChallengeStore {
public:
    explicit ChallengeStore(std::string path, StoreOptions options = {});
    ChallengeLoadOutcome load() const;
    Result<void> save(const ChallengeSave& save) const;
    const DgrsStore& store() const { return store_; }
    const std::string& path() const { return store_.primary_path(); }

private:
    DgrsStore store_;
};

struct SystemLoadOutcome {
    SystemSave save;
    LoadStatus status = LoadStatus::IoFailure;
    ErrorCode error = ErrorCode::Ok;
    std::string detail;
    bool used_defaults = true;
};

class SystemStore {
public:
    explicit SystemStore(std::string path, StoreOptions options = {});
    SystemLoadOutcome load() const;
    Result<void> save(const SystemSave& save) const;
    const DgrsStore& store() const { return store_; }
    const std::string& path() const { return store_.primary_path(); }

private:
    DgrsStore store_;
};

struct AchievementsLoadOutcome {
    AchievementsSave save;
    LoadStatus status = LoadStatus::IoFailure;
    ErrorCode error = ErrorCode::Ok;
    std::string detail;
    bool used_defaults = true;
};

class AchievementsStore {
public:
    explicit AchievementsStore(std::string path, StoreOptions options = {});
    AchievementsLoadOutcome load() const;
    Result<void> save(const AchievementsSave& save) const;
    const DgrsStore& store() const { return store_; }
    const std::string& path() const { return store_.primary_path(); }

private:
    DgrsStore store_;
};

}  // namespace save
}  // namespace dg
