// Deterministic host tests for the r18 search-mode / collection runtime
// adapter over g03 (search_collection) + r04/v2 persistence payloads.
// No original game files are read or written.
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <limits>
#include <map>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "dg/save/gameplay.hpp"
#include "dg/save/json.hpp"
#include "gameplay/search_collection.h"
#include "gameplay/search_runtime.h"
#include "gameplay_test_runner.h"

#ifdef DG_R18_HAVE_PERSISTENCE
#include "dg/persistence/paths.hpp"
#include "dg/persistence/service.hpp"
#endif

namespace {

namespace search = dg::gameplay::search;
namespace sr = dg::gameplay::search_runtime;
namespace sp = dg::gameplay::search_placement;
namespace sv = dg::save;

// ---------------------------------------------------------------------------
// Local helpers
// ---------------------------------------------------------------------------

bool contains_sv(const std::vector<std::string_view>& values, std::string_view needle) {
    return std::find(values.begin(), values.end(), needle) != values.end();
}

bool contains_str(const std::vector<std::string>& values, const std::string& needle) {
    return std::find(values.begin(), values.end(), needle) != values.end();
}

bool errors_contain(const std::vector<std::string>& errors, std::string_view needle) {
    for (const auto& error : errors) {
        if (error.find(needle) != std::string::npos) return true;
    }
    return false;
}

int count_type(const std::vector<search::SearchEvent>& events, search::EventType type) {
    int count = 0;
    for (const auto& event : events) {
        if (event.type == type) ++count;
    }
    return count;
}

bool has_type(const std::vector<search::SearchEvent>& events, search::EventType type) {
    return count_type(events, type) > 0;
}

bool events_have_known_rules(const std::vector<search::SearchEvent>& events) {
    for (const auto& event : events) {
        if (event.type == search::EventType::Unknown) return false;
        const search::EvidenceRef* ref = search::find_evidence(event.rule_id);
        if (ref == nullptr) return false;
        if (event.confidence != ref->confidence) return false;
    }
    return true;
}

sr::AssignmentPolicy default_policy() { return sr::AssignmentPolicy{}; }

sv::ProfileSave started_profile(int coins, int game_level = 1, int level_win_count = 0) {
    sv::ProfileSave p;
    p.game_level = game_level;
    p.level_win_count = level_win_count;
    p.coins = coins;
    p.search.in_progress = true;
    p.search.win = true;
    return p;
}

sv::ProfileSave rich_profile(const search::Catalog& catalog) {
    sv::ProfileSave p;
    p.last_saved_time = "2026-12-29T12:34:56Z";
    p.clear_round_index = 2;
    p.unlocked_drink_ids = {"10", "20", "30", "50", "bad"};
    p.current_skill_item_ids = {"7", "8"};
    p.achieved_ending_ids = {"3", "bad", "1", "3"};
    p.ending_ids_reached_this_run = {"4"};
    p.acquired_tip_ids = {"Memo010", "PaintingMemo01"};
    p.read_tip_ids = {"Memo010"};
    p.seen_painting_ids = {"FamRoomPainting"};
    p.owned_key_item_ids = {"KEY_SILVER"};
    p.ever_acquired_key_item_ids = {"KEY_GOLD"};
    p.pending_next_round_soul_ids = {"SOULS_UNIQUE_HOPE01"};
    p.recent_acquired_soul_ids = {"SOULS_UNIQUE_HOPE01"};
    p.acquired_soul_counts = {
        {"SOULS_UNIQUE_HOPE01", 2}, {"SOULS_UNIQUE_ENVY01", 1}, {"NOT_A_SOUL", 5}};
    p.each_round_win_counts = {{"0", 2}, {"2", 1}};
    p.has_seen_fam_rule_suggest = true;
    p.has_seen_drink_deck_help = true;
    p.has_seen_first_play_help = true;
    p.has_seen_level_help = true;
    p.has_seen_fam_trick_help = true;
    p.has_acquired_rabbit_memo = false;
    p.has_pressed_challenge_button = true;
    p.one_night_count = 3;
    p.coins = 123;
    p.player_level = 9;
    p.total_xp = 456;
    p.run_alcohol_consumed = 1.5;
    p.game_level = 2;
    p.level_win_count = 4;
    p.skill_item_ranks = {{"1", 2}, {"2", 1}, {"bad", 3}, {"3", 0}};
    p.seen_skill_ranks = {{"1", 2}, {"5", 1}};
    p.has_won_against_fam = true;
    p.bar_drink_bonus_pending = true;
    p.fam_room_morning_talk_pending = true;
    p.fam_in_room = true;

    p.search.in_progress = true;
    p.search.win = false;
    p.search.player_alcohol = 3.5;
    p.search.fam_alcohol = 2.25;
    p.search.remaining_search_count = 2;
    p.search.max_search_count = 5;
    p.search.lock_drink = "30";
    p.search.reset_glass_location = true;
    // Recovered placement for this profile's state: gameLevel 2 / 4 wins,
    // in_progress + win=false (Lose -> pass 1 only) -> guaranteed Gold01 plus
    // AppearOn=Lose Ice01..03.
    search::SearchState assignment_state = search::make_initial_state(catalog);
    assignment_state.game_level = p.game_level;
    assignment_state.level_win_count = p.level_win_count;
    assignment_state.last_result = search::SearchResult::Lose;
    assignment_state.is_won = false;
    assignment_state.lose_search = true;
    assignment_state.unlocked_drinks = {10, 20, 30, 50};
    assignment_state.set_acquired_soul_count("SOULS_UNIQUE_HOPE01", 2);
    assignment_state.set_acquired_soul_count("SOULS_UNIQUE_ENVY01", 1);
    p.search.soul_assignments = sr::build_soul_assignments(catalog, assignment_state);
    p.search.rabbit_spot_name = "RabbitBarTable";
    p.search.rabbit_found = true;
    p.search.rabbit_assignments = sr::build_rabbit_assignments(catalog);
    if (!p.search.rabbit_assignments.empty()) {
        p.search.rabbit_assignments[0].face_down = false;
    }
    p.search.fam_room_documents_read = true;
    p.search.bar_drink_used = true;
    return p;
}

struct TempDir {
    std::filesystem::path path;

    explicit TempDir(const char* tag = "r18") {
        static std::atomic<int> counter{0};
        const auto stamp = std::chrono::steady_clock::now().time_since_epoch().count();
        path = std::filesystem::temp_directory_path() /
               ("dg_r18_" + std::string(tag) + "_" + std::to_string(stamp) + "_" +
                std::to_string(counter.fetch_add(1)));
        std::error_code ec;
        std::filesystem::create_directories(path, ec);
    }

    ~TempDir() {
        std::error_code ec;
        std::filesystem::remove_all(path, ec);
    }

    TempDir(const TempDir&) = delete;
    TempDir& operator=(const TempDir&) = delete;

    std::string sub(const std::string& child) const {
        return (path / child).generic_string();
    }
};

// ---------------------------------------------------------------------------
// Deterministic assignment policy and validation
// ---------------------------------------------------------------------------

DG_TEST(assignment_policy_builders_are_deterministic) {
    const search::Catalog& catalog = search::default_catalog();

    // Recovered placement (p06 U02/U03; B02 resolved by agent-2/39): default
    // state level 1 / phase 0 / idle None (normal Win pool) with the default
    // replay seed low32(0x5245475231380001) = 0x31380001 draws 3 weighted
    // Unique souls across the cooked level candidate bytes {8,7,3,9}.
    const search::SearchState default_state = search::make_initial_state(catalog);
    const auto souls_default = sr::build_soul_assignments(catalog, default_state);
    DG_CHECK_EQ(souls_default.size(), static_cast<std::size_t>(3));
    DG_CHECK(sr::validate_soul_assignments(catalog, souls_default).empty());
    const auto souls_again =
        sr::build_soul_assignments(catalog, default_state, default_policy());
    DG_CHECK(souls_default.size() == souls_again.size());
    for (std::size_t i = 0; i < souls_default.size() && i < souls_again.size(); ++i) {
        DG_CHECK_EQ(souls_default[i].spot_id, souls_again[i].spot_id);
        DG_CHECK_EQ(souls_default[i].soul_id, souls_again[i].soul_id);
    }
    const char* expected_default_spots[3] = {"PaintingRight", "PaintingLeft", "Armor"};
    const char* expected_default_souls[3] = {
        "SOULS_UNIQUE_GREED01", "SOULS_UNIQUE_PRIDE01", "SOULS_UNIQUE_CHARITY01"};
    for (std::size_t i = 0; i < souls_default.size() && i < 3; ++i) {
        DG_CHECK_EQ(souls_default[i].spot_id, std::string(expected_default_spots[i]));
        DG_CHECK_EQ(souls_default[i].soul_id, std::string(expected_default_souls[i]));
    }

    // Context mapping: seed low32, level/phase, recovered enum map + cooked
    // CDO level defaults.
    const sp::CatalogDrawContext ctx =
        sr::make_recovered_draw_context(catalog, default_state, default_policy());
    DG_CHECK_EQ(ctx.level, 1);
    DG_CHECK_EQ(ctx.phase, 0);
    DG_CHECK_EQ(ctx.param3_byte, static_cast<std::uint8_t>(1));
    DG_CHECK_EQ(ctx.seed_state, 0x31380001u);
    DG_CHECK_EQ(ctx.spot_by_enum.size(), 29u);
    DG_CHECK_EQ(ctx.level_data.soul_drop_count, 3);
    DG_CHECK_EQ(ctx.level_data.unique_soul_draw_rate, 80);
    DG_CHECK(ctx.level_data.soul_spot_candidates ==
             (std::vector<std::uint8_t>{8, 7, 3, 9}));

    // Recovered Win pool: level 1 phase 3 places guaranteed Silver01 at
    // WallMirror (no RNG) + 3 weighted Uniques; no Ice soul appears.
    search::SearchState silver_state = default_state;
    silver_state.level_win_count = 3;
    silver_state.last_result = search::SearchResult::Win;
    silver_state.is_won = true;
    const auto silver_souls = sr::build_soul_assignments(catalog, silver_state);
    DG_CHECK_EQ(silver_souls.size(), static_cast<std::size_t>(4));
    DG_CHECK(sr::validate_soul_assignments(catalog, silver_souls).empty());
    DG_CHECK_EQ(silver_souls[0].spot_id, std::string("WallMirror"));
    DG_CHECK_EQ(silver_souls[0].soul_id, std::string("SOULS_SPECIAL_SILVER01"));
    for (const auto& assignment : silver_souls) {
        DG_CHECK(assignment.soul_id.find("_ICE") == std::string::npos);
    }

    // Recovered Lose pool (param3 == 0): pass 1 only -> Ice01..03 at
    // ToiletMirror, no weighted Win draw.
    search::SearchState lose_state = default_state;
    lose_state.last_result = search::SearchResult::Lose;
    lose_state.is_won = false;
    lose_state.lose_search = true;
    const auto lose_souls = sr::build_soul_assignments(catalog, lose_state);
    DG_CHECK_EQ(lose_souls.size(), static_cast<std::size_t>(3));
    DG_CHECK(sr::validate_soul_assignments(catalog, lose_souls).empty());
    const char* expected_lose_souls[3] = {
        "SOULS_UNIQUE_ICE01", "SOULS_UNIQUE_ICE02", "SOULS_UNIQUE_ICE03"};
    for (std::size_t i = 0; i < lose_souls.size() && i < 3; ++i) {
        DG_CHECK_EQ(lose_souls[i].spot_id, std::string("ToiletMirror"));
        DG_CHECK_EQ(lose_souls[i].soul_id, std::string(expected_lose_souls[i]));
    }

    // Level 2 / phase 3 Win with every Unique acquired and 4 special drinks
    // unlocked, seed 0x12345678: pinned recovered outcome parity with agent-2 /
    // owner integration context (Gold01 fixed + 3 weighted draws).
    search::SearchState full_state = default_state;
    full_state.game_level = 2;
    full_state.level_win_count = 3;
    full_state.last_result = search::SearchResult::Win;
    full_state.is_won = true;
    full_state.final_flag_satisfied = true;
    for (const auto& soul : catalog.souls) {
        if (soul.category == search::SoulCategory::Unique) {
            full_state.set_acquired_soul_count(soul.soul_id, 1);
        }
    }
    full_state.unlocked_drinks = {50, 60, 70, 80};
    sr::AssignmentPolicy seeded;
    seeded.soul_seed = 0x12345678ULL;
    const auto full_souls = sr::build_soul_assignments(catalog, full_state, seeded);
    DG_CHECK_EQ(full_souls.size(), static_cast<std::size_t>(4));
    DG_CHECK(sr::validate_soul_assignments(catalog, full_souls).empty());
    DG_CHECK_EQ(full_souls[0].spot_id, std::string("WallMirror"));
    DG_CHECK_EQ(full_souls[0].soul_id, std::string("SOULS_SPECIAL_GOLD01"));
    DG_CHECK_EQ(full_souls[1].spot_id, std::string("Gramophone"));
    DG_CHECK_EQ(full_souls[1].soul_id, std::string("SOULS_UNIQUE_GREED01"));
    DG_CHECK_EQ(full_souls[2].spot_id, std::string("Armor"));
    DG_CHECK_EQ(full_souls[2].soul_id, std::string("SOULS_UNIQUE_WRATH02"));
    DG_CHECK_EQ(full_souls[3].spot_id, std::string("PaintingLeft"));
    DG_CHECK_EQ(full_souls[3].soul_id, std::string("SOULS_UNIQUE_WRATH03"));

    // Rabbit assignments: 8 rabbit spots in catalog order with Memo* tips.
    const auto rabbits_default = sr::build_rabbit_assignments(catalog);
    DG_CHECK_EQ(rabbits_default.size(), static_cast<std::size_t>(8));
    DG_CHECK(sr::validate_rabbit_assignments(catalog, rabbits_default).empty());
    const auto rabbits_again = sr::build_rabbit_assignments(catalog, default_policy());
    DG_CHECK(rabbits_default.size() == rabbits_again.size());
    for (std::size_t i = 0; i < rabbits_default.size() && i < rabbits_again.size(); ++i) {
        DG_CHECK_EQ(rabbits_default[i].spot_name, rabbits_again[i].spot_name);
        DG_CHECK_EQ(rabbits_default[i].memo_id, rabbits_again[i].memo_id);
        DG_CHECK_EQ(rabbits_default[i].face_down, rabbits_again[i].face_down);
    }
    const char* expected_rabbit_spots[8] = {
        "RabbitBarTable", "RabbitBox",        "RabbitFamRoomSide", "RabbitUnderFamTable",
        "RabbitTreasureBox", "RabbitToilet",  "RabbitFamRoomChair", "RabbitArmorStool"};
    const char* expected_rabbit_memos[8] = {
        "Memo100", "Memo040", "Memo060", "Memo120",
        "Memo050", "Memo000", "Memo030", "Memo020"};
    for (std::size_t i = 0; i < rabbits_default.size() && i < 8; ++i) {
        DG_CHECK_EQ(rabbits_default[i].spot_name, std::string(expected_rabbit_spots[i]));
        DG_CHECK_EQ(rabbits_default[i].memo_id, std::string(expected_rabbit_memos[i]));
        DG_CHECK(rabbits_default[i].face_down);
    }

    sr::AssignmentPolicy limited_rabbits;
    limited_rabbits.max_rabbit_assignments = 3;
    const auto rabbit3 = sr::build_rabbit_assignments(catalog, limited_rabbits);
    DG_CHECK_EQ(rabbit3.size(), static_cast<std::size_t>(3));
    for (std::size_t i = 0; i < rabbit3.size(); ++i) {
        DG_CHECK_EQ(rabbit3[i].memo_id, rabbits_default[i].memo_id);
    }

    // Different seeds still produce valid deterministic assignments.
    sr::AssignmentPolicy seeded_other;
    seeded_other.soul_seed = 0x1234567890ABCDEFULL;
    seeded_other.rabbit_seed = 0x0FEDCBA987654321ULL;
    const auto souls_seeded_a = sr::build_soul_assignments(catalog, default_state, seeded_other);
    const auto souls_seeded_b = sr::build_soul_assignments(catalog, default_state, seeded_other);
    DG_CHECK_EQ(souls_seeded_a.size(), static_cast<std::size_t>(3));
    DG_CHECK(sr::validate_soul_assignments(catalog, souls_seeded_a).empty());
    for (std::size_t i = 0; i < souls_seeded_a.size(); ++i) {
        DG_CHECK_EQ(souls_seeded_a[i].soul_id, souls_seeded_b[i].soul_id);
    }
    // Low 32 bits of 0x1234567890ABCDEF seed the recovered NativeLcg32 shuffle.
    const char* seeded_expected_spots[3] = {"PaintingLeft", "PaintingRight", "Armor"};
    const char* seeded_expected_souls[3] = {
        "SOULS_UNIQUE_PRIDE01", "SOULS_UNIQUE_SLOTH01", "SOULS_UNIQUE_GREED01"};
    for (std::size_t i = 0; i < souls_seeded_a.size() && i < 3; ++i) {
        DG_CHECK_EQ(souls_seeded_a[i].spot_id, std::string(seeded_expected_spots[i]));
        DG_CHECK_EQ(souls_seeded_a[i].soul_id, std::string(seeded_expected_souls[i]));
    }
    const auto rabbits_seeded_a = sr::build_rabbit_assignments(catalog, seeded_other);
    const auto rabbits_seeded_b = sr::build_rabbit_assignments(catalog, seeded_other);
    DG_CHECK_EQ(rabbits_seeded_a.size(), static_cast<std::size_t>(8));
    DG_CHECK(sr::validate_rabbit_assignments(catalog, rabbits_seeded_a).empty());
    for (std::size_t i = 0; i < rabbits_seeded_a.size(); ++i) {
        DG_CHECK_EQ(rabbits_seeded_a[i].memo_id, rabbits_seeded_b[i].memo_id);
    }
}

DG_TEST(assignment_validators_reject_bad_entries) {
    const search::Catalog& catalog = search::default_catalog();

    const auto valid_souls =
        sr::build_soul_assignments(catalog, search::make_initial_state(catalog));
    DG_CHECK(sr::validate_soul_assignments(catalog, valid_souls).empty());
    const auto valid_rabbits = sr::build_rabbit_assignments(catalog);
    DG_CHECK(sr::validate_rabbit_assignments(catalog, valid_rabbits).empty());

    // Soul validators.
    auto errors = sr::validate_soul_assignments(
        catalog, {sv::SoulAssignment{"NoSuchSpot", "SOULS_UNIQUE_PRIDE01"}});
    DG_CHECK(errors_contain(errors, "unknown spot"));
    errors = sr::validate_soul_assignments(
        catalog, {sv::SoulAssignment{"RabbitBox", "SOULS_UNIQUE_PRIDE01"}});
    DG_CHECK(errors_contain(errors, "not a reward spot"));
    errors = sr::validate_soul_assignments(
        catalog, {sv::SoulAssignment{"Gramophone", "SOULS_UNIQUE_NOPE"}});
    DG_CHECK(errors_contain(errors, "unknown soul"));
    errors = sr::validate_soul_assignments(
        catalog,
        {sv::SoulAssignment{"Gramophone", "SOULS_UNIQUE_PRIDE01"},
         sv::SoulAssignment{"GramophoneBox", "SOULS_UNIQUE_PRIDE01"}});
    DG_CHECK(errors_contain(errors, "duplicate soul"));
    errors = sr::validate_soul_assignments(
        catalog, {sv::SoulAssignment{"Gramophone", "SOULS_SPECIAL_SILVER01"}});
    DG_CHECK(errors_contain(errors, "fixed-spot soul"));
    errors = sr::validate_soul_assignments(
        catalog,
        {sv::SoulAssignment{"Gramophone", "SOULS_UNIQUE_PRIDE01"},
         sv::SoulAssignment{"Gramophone", "SOULS_UNIQUE_ORDER01"}});
    DG_CHECK(errors_contain(errors, "duplicate non-fixed spot"));
    std::vector<sv::SoulAssignment> too_many_souls(
        sv::kMaxAssignments + 1, sv::SoulAssignment{"Gramophone", "SOULS_UNIQUE_PRIDE01"});
    errors = sr::validate_soul_assignments(catalog, too_many_souls);
    DG_CHECK(errors_contain(errors, "exceeds cap"));

    // Rabbit validators.
    errors = sr::validate_rabbit_assignments(
        catalog, {sv::RabbitAssignment{"NoRabbit", "Memo010", true}});
    DG_CHECK(errors_contain(errors, "unknown rabbit spot"));
    errors = sr::validate_rabbit_assignments(
        catalog, {sv::RabbitAssignment{"Gramophone", "Memo010", true}});
    DG_CHECK(errors_contain(errors, "unknown rabbit spot"));
    errors = sr::validate_rabbit_assignments(
        catalog, {sv::RabbitAssignment{"RabbitBox", "PaintingMemo01", true}});
    DG_CHECK(errors_contain(errors, "invalid memo id"));
    errors = sr::validate_rabbit_assignments(
        catalog, {sv::RabbitAssignment{"RabbitBox", "Memo999", true}});
    DG_CHECK(errors_contain(errors, "invalid memo id"));
    errors = sr::validate_rabbit_assignments(
        catalog,
        {sv::RabbitAssignment{"RabbitBox", "Memo010", true},
         sv::RabbitAssignment{"RabbitBox", "Memo020", true}});
    DG_CHECK(errors_contain(errors, "duplicate rabbit spot"));
    errors = sr::validate_rabbit_assignments(
        catalog,
        {sv::RabbitAssignment{"RabbitBox", "Memo010", true},
         sv::RabbitAssignment{"RabbitBarTable", "Memo010", true}});
    DG_CHECK(errors_contain(errors, "duplicate memo id"));
    std::vector<sv::RabbitAssignment> too_many_rabbits(
        sv::kMaxAssignments + 1, sv::RabbitAssignment{"RabbitBox", "Memo010", true});
    errors = sr::validate_rabbit_assignments(catalog, too_many_rabbits);
    DG_CHECK(errors_contain(errors, "exceeds cap"));
}

// ---------------------------------------------------------------------------
// Import / export persistence mapping
// ---------------------------------------------------------------------------

DG_TEST(default_runtime_seeds_initial_state) {
    sr::SearchRuntime runtime;
    const search::Catalog& catalog = search::default_catalog();
    const sr::ImportReport& report = runtime.last_import_report();

    DG_CHECK(report.ok);
    DG_CHECK(report.game_level_clamped);
    DG_CHECK(!report.round_index_clamped);
    DG_CHECK(report.soul_assignments_regenerated);
    DG_CHECK(report.rabbit_assignments_regenerated);
    DG_CHECK_EQ(report.invalid_drink_tokens, 0);
    DG_CHECK_EQ(report.invalid_ending_tokens, 0);
    DG_CHECK_EQ(report.invalid_skill_rank_keys, 0);
    DG_CHECK_EQ(report.invalid_rabbit_spot_name, 0);
    DG_CHECK_EQ(report.dropped_soul_assignments, 0);
    DG_CHECK_EQ(report.dropped_rabbit_assignments, 0);
    DG_CHECK_EQ(report.owned_key_items_merged_into_ever, 0);
    DG_CHECK_EQ(report.warnings.size(), static_cast<std::size_t>(1));

    const search::SearchState& state = runtime.state();
    DG_CHECK_EQ(state.game_level, 1);
    DG_CHECK_EQ(state.current_round_index, 0);
    DG_CHECK_EQ(state.level_win_count, 0);
    DG_CHECK_EQ(state.coins, 0);
    DG_CHECK(!state.search_active);
    DG_CHECK(!state.suspended_search);
    DG_CHECK(state.last_result == search::SearchResult::None);
    DG_CHECK(!state.is_won);
    DG_CHECK(!state.lose_search);
    DG_CHECK(state.unlocked_drinks == std::vector<int>({10, 20}));
    DG_CHECK(!state.fam_in_room);
    DG_CHECK(state.endings_achieved.empty());

    DG_CHECK_EQ(runtime.soul_assignments().size(), static_cast<std::size_t>(3));
    DG_CHECK_EQ(runtime.rabbit_assignments().size(), static_cast<std::size_t>(8));
    // Default state (level 1 / phase 0 / None -> normal Win pool) recovers the
    // 3-soul weighted Unique draw; no Gold/Silver fixed spawn is eligible.
    DG_CHECK(runtime.assigned_souls_at("WallMirror").empty());
    DG_CHECK(runtime.assigned_souls_at("ToiletMirror").empty());
    const auto painting_right = runtime.assigned_souls_at("PaintingRight");
    const auto painting_left = runtime.assigned_souls_at("PaintingLeft");
    const auto armor = runtime.assigned_souls_at("Armor");
    DG_CHECK_EQ(painting_right.size(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(painting_left.size(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(armor.size(), static_cast<std::size_t>(1));
    if (painting_right.size() == 1) {
        DG_CHECK_EQ(painting_right[0], std::string("SOULS_UNIQUE_GREED01"));
    }
    if (painting_left.size() == 1) {
        DG_CHECK_EQ(painting_left[0], std::string("SOULS_UNIQUE_PRIDE01"));
    }
    if (armor.size() == 1) {
        DG_CHECK_EQ(armor[0], std::string("SOULS_UNIQUE_CHARITY01"));
    }
    DG_CHECK(runtime.assigned_souls_at("NoSuchSpot").empty());
    const sv::RabbitAssignment* rabbit = runtime.rabbit_assignment_for_spot("RabbitBarTable");
    DG_CHECK(rabbit != nullptr);
    if (rabbit != nullptr) {
        DG_CHECK_EQ(rabbit->memo_id, std::string("Memo100"));
        DG_CHECK(rabbit->face_down);
    }
    DG_CHECK(runtime.rabbit_assignment_for_spot("NoRabbit") == nullptr);

    const sr::ProgressSnapshot progress = runtime.progress();
    DG_CHECK_EQ(progress.game_level, 1);
    DG_CHECK_EQ(progress.current_round_index, 0);
    DG_CHECK_EQ(progress.level_win_count, 0);
    DG_CHECK_EQ(progress.wins_total, 0);
    DG_CHECK_EQ(progress.soul_acquisitions_total, 0);
    DG_CHECK_EQ(progress.endings_achieved, 0);
    DG_CHECK_EQ(progress.soul_assignments, 3);
    DG_CHECK_EQ(progress.rabbit_assignments, 8);
    DG_CHECK_EQ(progress.max_search_count, catalog.main.max_search_available_count);
    DG_CHECK_EQ(progress.remaining_search_count, catalog.main.max_search_available_count);
    DG_CHECK_EQ(progress.coins, 0);
    DG_CHECK(!progress.search_in_progress);
    DG_CHECK(!progress.rabbit_found);
    DG_CHECK(!progress.fam_room_documents_read);

    const search::CompletionStatus completion = runtime.completion();
    DG_CHECK_EQ(completion.tips_acquired, 0);
    DG_CHECK_EQ(completion.tips_total, static_cast<int>(catalog.tips.size()));
    DG_CHECK_EQ(completion.paintings_seen, 0);
    DG_CHECK_EQ(completion.paintings_total, 3);
    DG_CHECK_EQ(completion.souls_owned, 0);
    DG_CHECK_EQ(completion.souls_total, static_cast<int>(catalog.souls.size()));
    DG_CHECK_EQ(completion.key_items_owned, 0);
    DG_CHECK_EQ(completion.key_items_ever, 0);
    DG_CHECK_EQ(completion.key_items_total, 3);
    DG_CHECK_EQ(completion.drinks_unlocked, 2);
    DG_CHECK_EQ(completion.special_drinks_unlocked, 0);
    DG_CHECK_EQ(completion.rabbits_visited, 0);
    DG_CHECK_EQ(completion.rabbits_total, 8);

    // Exported defaults keep catalog initial drinks, seeded counts, and no tips.
    const sv::ProfileSave exported = runtime.export_profile();
    DG_CHECK(exported.unlocked_drink_ids == std::vector<std::string>({"10", "20"}));
    DG_CHECK_EQ(exported.game_level, 1);
}

DG_TEST(profile_import_export_roundtrip_preserves_fields) {
    const search::Catalog& catalog = search::default_catalog();
    const sv::ProfileSave input = rich_profile(catalog);

    sr::SearchRuntime runtime;
    const sr::ImportReport report = runtime.import_profile(input);
    DG_CHECK(report.ok);
    DG_CHECK(!report.game_level_clamped);
    DG_CHECK(!report.round_index_clamped);
    DG_CHECK_EQ(report.invalid_drink_tokens, 1);
    DG_CHECK_EQ(report.invalid_ending_tokens, 1);
    DG_CHECK_EQ(report.invalid_skill_rank_keys, 1);
    DG_CHECK_EQ(report.invalid_rabbit_spot_name, 0);
    DG_CHECK_EQ(report.dropped_soul_assignments, 0);
    DG_CHECK_EQ(report.dropped_rabbit_assignments, 0);
    DG_CHECK(!report.soul_assignments_regenerated);
    DG_CHECK(!report.rabbit_assignments_regenerated);
    DG_CHECK_EQ(report.owned_key_items_merged_into_ever, 1);
    DG_CHECK_EQ(report.warnings.size(), static_cast<std::size_t>(3));

    const search::SearchState& state = runtime.state();
    DG_CHECK_EQ(state.game_level, 2);
    DG_CHECK_EQ(state.current_round_index, 2);
    DG_CHECK_EQ(state.level_win_count, 4);
    DG_CHECK_EQ(state.coins, 123);
    DG_CHECK(state.search_active);
    DG_CHECK(!state.suspended_search);
    DG_CHECK(state.last_result == search::SearchResult::Lose);
    DG_CHECK(!state.is_won);
    DG_CHECK(state.lose_search);
    DG_CHECK(state.bar_drink_used);
    DG_CHECK(state.fam_in_room);
    DG_CHECK(state.fam_room_morning_talk);
    DG_CHECK(state.unlocked_drinks == std::vector<int>({10, 20, 30, 50}));
    DG_CHECK(state.acquired_tips.size() == 2);
    DG_CHECK(contains_sv(state.acquired_tips, "Memo010"));
    DG_CHECK(contains_sv(state.acquired_tips, "PaintingMemo01"));
    DG_CHECK(state.seen_paintings.size() == 1);
    DG_CHECK(contains_sv(state.seen_paintings, "FamRoomPainting"));
    DG_CHECK(state.owned_key_items.size() == 1);
    DG_CHECK(contains_sv(state.owned_key_items, "KEY_SILVER"));
    DG_CHECK(state.ever_acquired_key_items.size() == 2);
    DG_CHECK(contains_sv(state.ever_acquired_key_items, "KEY_GOLD"));
    DG_CHECK(contains_sv(state.ever_acquired_key_items, "KEY_SILVER"));
    DG_CHECK(state.endings_achieved == std::vector<int>({1, 3}));
    DG_CHECK(state.skill_ranks.size() == 2);
    if (state.skill_ranks.size() == 2) {
        DG_CHECK_EQ(state.skill_ranks[0].first, 1);
        DG_CHECK_EQ(state.skill_ranks[0].second, 2);
        DG_CHECK_EQ(state.skill_ranks[1].first, 2);
        DG_CHECK_EQ(state.skill_ranks[1].second, 1);
    }
    DG_CHECK(state.owned_souls.size() == 2);
    DG_CHECK(contains_sv(state.owned_souls, "SOULS_UNIQUE_ENVY01"));
    DG_CHECK(contains_sv(state.owned_souls, "SOULS_UNIQUE_HOPE01"));
    DG_CHECK(!contains_sv(state.owned_souls, "NOT_A_SOUL"));
    DG_CHECK(state.ever_acquired_souls.size() == 2);
    // Sparse count map keeps unknown ids verbatim alongside the catalog view.
    DG_CHECK_EQ(state.acquired_soul_count("NOT_A_SOUL"), 5);
    DG_CHECK_EQ(state.acquired_soul_count("SOULS_UNIQUE_HOPE01"), 2);
    DG_CHECK(state.visited_rabbits.size() == 1);
    DG_CHECK(contains_sv(state.visited_rabbits, "RabbitBarTable"));

    // Rich profile: gameLevel 2 / 4 wins, in_progress + Lose -> guaranteed
    // Gold01 at WallMirror plus pass-1 Lose souls Ice01..03 at ToiletMirror.
    const auto wall_mirror = runtime.assigned_souls_at("WallMirror");
    DG_CHECK_EQ(wall_mirror.size(), static_cast<std::size_t>(1));
    if (wall_mirror.size() == 1) {
        DG_CHECK_EQ(wall_mirror[0], std::string("SOULS_SPECIAL_GOLD01"));
    }
    const auto toilet_mirror = runtime.assigned_souls_at("ToiletMirror");
    DG_CHECK_EQ(toilet_mirror.size(), static_cast<std::size_t>(3));
    if (toilet_mirror.size() == 3) {
        DG_CHECK_EQ(toilet_mirror[0], std::string("SOULS_UNIQUE_ICE01"));
        DG_CHECK_EQ(toilet_mirror[1], std::string("SOULS_UNIQUE_ICE02"));
        DG_CHECK_EQ(toilet_mirror[2], std::string("SOULS_UNIQUE_ICE03"));
    }
    const sv::RabbitAssignment* rabbit = runtime.rabbit_assignment_for_spot("RabbitBarTable");
    DG_CHECK(rabbit != nullptr && !rabbit->face_down);

    const sv::ProfileSave exported = runtime.export_profile();
    DG_CHECK_EQ(exported.last_saved_time, input.last_saved_time);
    DG_CHECK_EQ(exported.clear_round_index, 2);
    DG_CHECK(exported.unlocked_drink_ids == std::vector<std::string>({"10", "20", "30", "50"}));
    DG_CHECK(exported.current_skill_item_ids == std::vector<std::string>({"7", "8"}));
    DG_CHECK(exported.achieved_ending_ids == std::vector<std::string>({"1", "3"}));
    DG_CHECK(exported.ending_ids_reached_this_run == std::vector<std::string>({"4"}));
    DG_CHECK(exported.acquired_tip_ids ==
             std::vector<std::string>({"Memo010", "PaintingMemo01"}));
    DG_CHECK(exported.read_tip_ids == std::vector<std::string>({"Memo010"}));
    DG_CHECK(exported.seen_painting_ids == std::vector<std::string>({"FamRoomPainting"}));
    DG_CHECK(exported.owned_key_item_ids == std::vector<std::string>({"KEY_SILVER"}));
    DG_CHECK(exported.ever_acquired_key_item_ids ==
             std::vector<std::string>({"KEY_GOLD", "KEY_SILVER"}));
    DG_CHECK(exported.pending_next_round_soul_ids ==
             std::vector<std::string>({"SOULS_UNIQUE_HOPE01"}));
    DG_CHECK(exported.recent_acquired_soul_ids ==
             std::vector<std::string>({"SOULS_UNIQUE_HOPE01"}));
    DG_CHECK(exported.acquired_soul_counts == input.acquired_soul_counts);
    DG_CHECK(exported.each_round_win_counts == input.each_round_win_counts);
    DG_CHECK(exported.has_seen_fam_rule_suggest);
    DG_CHECK(exported.has_seen_drink_deck_help);
    DG_CHECK(exported.has_seen_first_play_help);
    DG_CHECK(exported.has_seen_level_help);
    DG_CHECK(exported.has_seen_fam_trick_help);
    DG_CHECK(!exported.has_acquired_rabbit_memo);
    DG_CHECK(exported.has_pressed_challenge_button);
    DG_CHECK_EQ(exported.one_night_count, 3);
    DG_CHECK_EQ(exported.coins, 123);
    DG_CHECK_EQ(exported.player_level, 9);
    DG_CHECK_EQ(exported.total_xp, 456);
    DG_CHECK_NEAR(exported.run_alcohol_consumed, 1.5, 1e-12);
    DG_CHECK_EQ(exported.game_level, 2);
    DG_CHECK_EQ(exported.level_win_count, 4);
    DG_CHECK(exported.skill_item_ranks ==
             (std::map<std::string, int>{{"1", 2}, {"2", 1}}));
    DG_CHECK(exported.seen_skill_ranks ==
             (std::map<std::string, int>{{"1", 2}, {"5", 1}}));
    DG_CHECK(exported.has_won_against_fam);
    DG_CHECK(exported.bar_drink_bonus_pending);
    DG_CHECK(exported.fam_room_morning_talk_pending);
    DG_CHECK(exported.fam_in_room);

    const sv::SearchState& s = exported.search;
    DG_CHECK(s.in_progress);
    DG_CHECK(!s.win);
    DG_CHECK_NEAR(s.player_alcohol, 3.5, 1e-12);
    DG_CHECK_NEAR(s.fam_alcohol, 2.25, 1e-12);
    DG_CHECK_EQ(s.remaining_search_count, 2);
    DG_CHECK_EQ(s.max_search_count, 5);
    DG_CHECK_EQ(s.lock_drink, std::string("30"));
    DG_CHECK(s.reset_glass_location);
    DG_CHECK_EQ(s.soul_assignments.size(), static_cast<std::size_t>(4));
    DG_CHECK_EQ(s.rabbit_spot_name, std::string("RabbitBarTable"));
    DG_CHECK(s.rabbit_found);
    DG_CHECK_EQ(s.rabbit_assignments.size(), static_cast<std::size_t>(8));
    DG_CHECK(!s.rabbit_assignments[0].face_down);
    DG_CHECK(s.fam_room_documents_read);
    DG_CHECK(s.bar_drink_used);

    // Repeated export is deterministic.
    DG_CHECK(exported == runtime.export_profile());

    // export_into() overwrites only adapter-owned/mirrored fields.
    sv::ProfileSave target;
    target.last_saved_time = "keep-me";
    target.player_level = 77;
    target.total_xp = 88;
    target.current_skill_item_ids = {"99"};
    target.ending_ids_reached_this_run = {"9"};
    target.read_tip_ids = {"keep-tip"};
    target.pending_next_round_soul_ids = {"KEEP_SOUL"};
    target.seen_skill_ranks = {{"4", 2}};
    target.has_seen_first_play_help = true;
    target.has_pressed_challenge_button = true;
    target.one_night_count = 5;
    target.has_won_against_fam = true;
    target.bar_drink_bonus_pending = true;
    target.run_alcohol_consumed = 2.5;
    target.coins = 7;
    target.game_level = 1;
    target.search.in_progress = false;
    target.search.rabbit_spot_name = "stale";
    target.search.soul_assignments = {sv::SoulAssignment{"Stale", "StaleSoul"}};
    runtime.export_into(target);
    DG_CHECK_EQ(target.last_saved_time, std::string("keep-me"));
    DG_CHECK_EQ(target.player_level, 77);
    DG_CHECK_EQ(target.total_xp, 88);
    DG_CHECK(target.current_skill_item_ids == std::vector<std::string>({"99"}));
    DG_CHECK(target.ending_ids_reached_this_run == std::vector<std::string>({"9"}));
    DG_CHECK(target.read_tip_ids == std::vector<std::string>({"keep-tip"}));
    // pendingNextRoundSoulIDs is now authoritative on SearchState (+0x108) and
    // overwritten from the imported profile rather than passed through.
    DG_CHECK(target.pending_next_round_soul_ids ==
             std::vector<std::string>({"SOULS_UNIQUE_HOPE01"}));
    DG_CHECK(target.seen_skill_ranks == (std::map<std::string, int>{{"4", 2}}));
    DG_CHECK(target.has_seen_first_play_help);
    DG_CHECK(target.has_pressed_challenge_button);
    DG_CHECK_EQ(target.one_night_count, 5);
    DG_CHECK(target.has_won_against_fam);
    DG_CHECK(target.bar_drink_bonus_pending);
    DG_CHECK_NEAR(target.run_alcohol_consumed, 2.5, 1e-12);
    // Adapter-owned/mirrored fields were overwritten.
    DG_CHECK_EQ(target.coins, 123);
    DG_CHECK_EQ(target.game_level, 2);
    DG_CHECK_EQ(target.level_win_count, 4);
    DG_CHECK(target.search.in_progress);
    DG_CHECK_EQ(target.search.rabbit_spot_name, std::string("RabbitBarTable"));
    DG_CHECK_EQ(target.search.soul_assignments.size(), static_cast<std::size_t>(4));

    // JSON roundtrip through r04 profile_to_json/profile_from_json.
    const sv::Json json = sv::profile_to_json(exported);
    const auto parsed = sv::profile_from_json(json);
    DG_CHECK(parsed.ok());
    if (parsed.ok()) {
        DG_CHECK(parsed.value() == exported);
        sr::SearchRuntime restored;
        const sr::ImportReport restored_report = restored.import_profile(parsed.value());
        DG_CHECK(restored_report.ok);
        DG_CHECK(!restored_report.game_level_clamped);
        DG_CHECK(!restored_report.round_index_clamped);
        DG_CHECK_EQ(restored_report.invalid_drink_tokens, 0);
        DG_CHECK_EQ(restored_report.invalid_ending_tokens, 0);
        DG_CHECK_EQ(restored_report.invalid_skill_rank_keys, 0);
        DG_CHECK_EQ(restored_report.invalid_rabbit_spot_name, 0);
        DG_CHECK_EQ(restored_report.dropped_soul_assignments, 0);
        DG_CHECK_EQ(restored_report.dropped_rabbit_assignments, 0);
        DG_CHECK(!restored_report.soul_assignments_regenerated);
        DG_CHECK(!restored_report.rabbit_assignments_regenerated);
        DG_CHECK_EQ(restored_report.owned_key_items_merged_into_ever, 0);
        DG_CHECK(restored.export_profile() == exported);
    }
}

DG_TEST(import_clamps_and_regenerates_invalid_data) {
    const search::Catalog& catalog = search::default_catalog();

    // Out-of-range level/round and invalid assignments.
    sv::ProfileSave p;
    p.game_level = 99;
    p.clear_round_index = 999999;
    p.search.in_progress = false;
    p.search.win = false;
    p.search.soul_assignments = {
        sv::SoulAssignment{"NoSuchSpot", "SOULS_UNIQUE_PRIDE01"}};
    p.search.rabbit_assignments = {
        sv::RabbitAssignment{"Gramophone", "Memo010", true}};
    p.search.rabbit_spot_name = "Gramophone";
    p.search.rabbit_found = true;
    p.search.remaining_search_count = 99;
    p.search.max_search_count = 0;
    p.acquired_soul_counts = {{"GHOST_SOUL", 3}, {"SOULS_UNIQUE_ENVY01", 0}};
    p.recent_acquired_soul_ids = {"SOULS_UNIQUE_HOPE01"};

    sr::SearchRuntime runtime;
    const sr::ImportReport report = runtime.import_profile(p);
    DG_CHECK(report.ok);
    DG_CHECK(report.game_level_clamped);
    DG_CHECK(report.round_index_clamped);
    DG_CHECK_EQ(report.invalid_rabbit_spot_name, 1);
    DG_CHECK_EQ(report.dropped_soul_assignments, 1);
    DG_CHECK_EQ(report.dropped_rabbit_assignments, 1);
    DG_CHECK(report.soul_assignments_regenerated);
    DG_CHECK(report.rabbit_assignments_regenerated);
    DG_CHECK(report.warnings.size() >= 4);

    const search::SearchState& state = runtime.state();
    DG_CHECK_EQ(state.game_level, 5);
    const auto* level5 = catalog.find_level(5);
    DG_CHECK(level5 != nullptr);
    if (level5 != nullptr && !level5->rounds.empty()) {
        DG_CHECK_EQ(state.current_round_index,
                    static_cast<int>(level5->rounds.size()) - 1);
    }
    DG_CHECK(state.last_result == search::SearchResult::None);
    DG_CHECK(!state.search_active);
    DG_CHECK(!state.lose_search);
    // Clamped to level 5 / phase 0 / None -> Win pool: 3 drawn Uniques.
    DG_CHECK_EQ(runtime.soul_assignments().size(), static_cast<std::size_t>(3));
    DG_CHECK_EQ(runtime.rabbit_assignments().size(), static_cast<std::size_t>(8));
    // Recovered rule: only acquired_soul_counts > 0 confers ownership; the
    // recent list never does (HOPE01 here has count 0/absent; GHOST unknown).
    DG_CHECK(state.owned_souls.empty());
    DG_CHECK(!state.owns_soul("SOULS_UNIQUE_HOPE01"));
    DG_CHECK_EQ(state.acquired_soul_count("GHOST_SOUL"), 3);
    DG_CHECK_EQ(state.acquired_soul_count("SOULS_UNIQUE_ENVY01"), 0);

    sv::ProfileSave exported = runtime.export_profile();
    DG_CHECK_EQ(exported.search.rabbit_spot_name, std::string(""));
    DG_CHECK(exported.search.rabbit_found);  // rabbit bool kept even though spot cleared
    DG_CHECK_EQ(exported.search.max_search_count, catalog.main.max_search_available_count);
    // Native sm+0x78 is a raw signed int32: no clamp to seeded max (0 -> 4).
    DG_CHECK_EQ(exported.search.remaining_search_count, 99);
    DG_CHECK(exported.acquired_soul_counts ==
             (std::map<std::string, int>{{"GHOST_SOUL", 3}, {"SOULS_UNIQUE_ENVY01", 0}}));
    DG_CHECK(exported.recent_acquired_soul_ids ==
             std::vector<std::string>({"SOULS_UNIQUE_HOPE01"}));

    // gameLevel <= 0 seeds to 1; explicit max/remaining counts keep raw values.
    sv::ProfileSave zero;
    zero.game_level = 0;
    zero.search.max_search_count = 5;
    zero.search.remaining_search_count = 9;
    zero.clear_round_index = 0;
    const sr::ImportReport zero_report = runtime.import_profile(zero);
    DG_CHECK(zero_report.game_level_clamped);
    DG_CHECK_EQ(runtime.state().game_level, 1);
    DG_CHECK_EQ(runtime.state().current_round_index, 0);
    exported = runtime.export_profile();
    DG_CHECK_EQ(exported.search.max_search_count, 5);
    DG_CHECK_EQ(exported.search.remaining_search_count, 9);

    sv::ProfileSave partial;
    partial.game_level = 1;
    partial.search.max_search_count = 5;
    partial.search.remaining_search_count = 0;
    const sr::ImportReport partial_report = runtime.import_profile(partial);
    DG_CHECK(!partial_report.game_level_clamped);
    exported = runtime.export_profile();
    DG_CHECK_EQ(exported.search.max_search_count, 5);
    DG_CHECK_EQ(exported.search.remaining_search_count, 0);

    // Valid custom assignments are preserved; face_down=false marks visited.
    sv::ProfileSave custom = started_profile(0);
    custom.search.soul_assignments = {
        sv::SoulAssignment{"Gramophone", "SOULS_UNIQUE_PRIDE01"},
        sv::SoulAssignment{"WallMirror", "SOULS_SPECIAL_SILVER01"}};
    custom.search.rabbit_assignments = {
        sv::RabbitAssignment{"RabbitBox", "Memo010", false}};
    const sr::ImportReport custom_report = runtime.import_profile(custom);
    DG_CHECK(!custom_report.soul_assignments_regenerated);
    DG_CHECK(!custom_report.rabbit_assignments_regenerated);
    DG_CHECK_EQ(custom_report.dropped_soul_assignments, 0);
    DG_CHECK_EQ(custom_report.dropped_rabbit_assignments, 0);
    DG_CHECK_EQ(runtime.soul_assignments().size(), static_cast<std::size_t>(2));
    DG_CHECK_EQ(runtime.rabbit_assignments().size(), static_cast<std::size_t>(1));
    DG_CHECK(runtime.state().visited_rabbits.size() == 1);
    DG_CHECK(contains_sv(runtime.state().visited_rabbits, "RabbitBox"));

    // Fresh counts when both stored counters are zero; last_result mapping.
    custom = started_profile(0);
    custom.search.soul_assignments = {};
    custom.search.rabbit_assignments = {};
    runtime.import_profile(custom);
    DG_CHECK(runtime.state().last_result == search::SearchResult::Win);
    DG_CHECK(runtime.state().is_won);
    DG_CHECK(!runtime.state().lose_search);
    custom.search.win = false;
    custom.search.in_progress = true;
    runtime.import_profile(custom);
    DG_CHECK(runtime.state().last_result == search::SearchResult::Lose);
    DG_CHECK(!runtime.state().is_won);
    DG_CHECK(runtime.state().lose_search);
    custom.search.in_progress = false;
    custom.search.win = false;
    runtime.import_profile(custom);
    DG_CHECK(runtime.state().last_result == search::SearchResult::None);
    DG_CHECK(!runtime.state().lose_search);
}

DG_TEST(runtime_setters_and_recent_soul_history_limit) {
    sr::RuntimeOptions options;
    options.recent_soul_history_limit = 2;
    sr::SearchRuntime runtime(search::default_catalog(), options);

    sv::ProfileSave p = started_profile(300);
    runtime.import_profile(p);
    DG_CHECK_EQ(runtime.state().coins, 300);

    // Acquire 3 souls; host acquire appends old->new and runtime option trims
    // to the configured 2 (recovered recent list is ordered, duplicates kept).
    DG_CHECK(runtime.acquire_soul("SOULS_UNIQUE_PRIDE01").ok);
    DG_CHECK(runtime.acquire_soul("SOULS_UNIQUE_DAREKA01").ok);
    DG_CHECK(runtime.acquire_soul("SOULS_UNIQUE_DAREKA02").ok);
    sv::ProfileSave exported = runtime.export_profile();
    DG_CHECK(exported.recent_acquired_soul_ids ==
             (std::vector<std::string>{"SOULS_UNIQUE_DAREKA01", "SOULS_UNIQUE_DAREKA02"}));
    DG_CHECK(exported.acquired_soul_counts["SOULS_UNIQUE_PRIDE01"] == 1);
    DG_CHECK(exported.acquired_soul_counts["SOULS_UNIQUE_DAREKA02"] == 1);
    DG_CHECK_EQ(runtime.progress().soul_acquisitions_total, 3);
    DG_CHECK_EQ(runtime.state().coins, 150);

    // Direct adapter-owned field setters clamp/sanitize.
    runtime.set_alcohol(2.5, 4.25);
    runtime.set_search_counts(2, 4);
    runtime.set_lock_drink("glass-30");
    runtime.set_reset_glass_location(true);
    exported = runtime.export_profile();
    DG_CHECK_NEAR(exported.search.player_alcohol, 2.5, 1e-12);
    DG_CHECK_NEAR(exported.search.fam_alcohol, 4.25, 1e-12);
    DG_CHECK_EQ(exported.search.remaining_search_count, 2);
    DG_CHECK_EQ(exported.search.max_search_count, 4);
    DG_CHECK_EQ(exported.search.lock_drink, std::string("glass-30"));
    DG_CHECK(exported.search.reset_glass_location);

    runtime.set_alcohol(-3.0, 1e12);
    // Native sm+0x78 is never clamped down to max (only ReduceSearchCount owns
    // counter transitions), so an externally written 9 stays 9 with max 3.
    runtime.set_search_counts(9, 3);
    runtime.set_lock_drink(std::string("bad\x01token", 9));
    runtime.set_reset_glass_location(false);
    exported = runtime.export_profile();
    DG_CHECK_NEAR(exported.search.player_alcohol, 0.0, 1e-12);
    DG_CHECK_NEAR(exported.search.fam_alcohol,
                  static_cast<double>(sv::kMaxGameplayCounter), 1e-6);
    DG_CHECK_EQ(exported.search.max_search_count, 3);
    DG_CHECK_EQ(exported.search.remaining_search_count, 9);
    DG_CHECK_EQ(exported.search.lock_drink, std::string(""));
    DG_CHECK(!exported.search.reset_glass_location);

    // Negative remaining counts are valid native sm+0x78 values.
    runtime.set_search_counts(-2, 4);
    exported = runtime.export_profile();
    DG_CHECK_EQ(exported.search.remaining_search_count, -2);
    DG_CHECK_EQ(runtime.state().search_available_count, -2);

    runtime.set_alcohol(std::numeric_limits<double>::quiet_NaN(), 1.0);
    exported = runtime.export_profile();
    DG_CHECK_NEAR(exported.search.player_alcohol, 0.0, 1e-12);
    DG_CHECK_NEAR(exported.search.fam_alcohol, 1.0, 1e-12);
}

// ---------------------------------------------------------------------------
// Flows, collection progress, event log and hooks
// ---------------------------------------------------------------------------

DG_TEST(session_flows_and_soul_collection) {
    sr::SearchRuntime runtime;
    DG_CHECK(runtime.event_count() == 0);
    DG_CHECK_EQ(runtime.event_log_hash(),
                search::hash_event_log(std::vector<search::SearchEvent>{}));

    // Continue while idle hands off to main game.
    search::ContinueSearchResult cont = runtime.continue_search();
    DG_CHECK(!cont.resumed);
    DG_CHECK(cont.start_main_game);
    DG_CHECK(has_type(cont.events, search::EventType::StartMainGameRequested));
    DG_CHECK(events_have_known_rules(cont.events));
    DG_CHECK_EQ(runtime.event_count(), cont.events.size());
    DG_CHECK(!runtime.state().search_active);

    // Start from win; suspend; resume; start from lose.
    search::StartSearchOutcome outcome = runtime.start_search_from_win();
    DG_CHECK(outcome.ok);
    DG_CHECK(outcome.result == search::SearchResult::Win);
    DG_CHECK(runtime.state().search_active);
    DG_CHECK(runtime.state().is_won);
    DG_CHECK(runtime.state().last_result == search::SearchResult::Win);
    DG_CHECK(has_type(outcome.events, search::EventType::SearchModeStarted));

    runtime.suspend_search();
    DG_CHECK(!runtime.state().search_active);
    DG_CHECK(runtime.state().suspended_search);
    DG_CHECK(runtime.progress().search_in_progress);
    sv::ProfileSave suspended_export = runtime.export_profile();
    DG_CHECK(suspended_export.search.in_progress);

    cont = runtime.continue_search();
    DG_CHECK(cont.resumed);
    DG_CHECK(!cont.start_main_game);
    DG_CHECK(runtime.state().search_active);
    DG_CHECK(!runtime.state().suspended_search);
    DG_CHECK(runtime.state().search_resumed);
    DG_CHECK(has_type(cont.events, search::EventType::SearchModeResumed));

    outcome = runtime.start_search_from_lose();
    DG_CHECK(outcome.ok);
    DG_CHECK(outcome.result == search::SearchResult::Lose);
    DG_CHECK(outcome.resumed);
    DG_CHECK(outcome.fog_lose);
    DG_CHECK(!outcome.light_swap);
    DG_CHECK(runtime.state().lose_search);
    DG_CHECK(!runtime.state().is_won);
    DG_CHECK(runtime.state().last_result == search::SearchResult::Lose);

    // Fresh lose start without prior resume runs the full wake-up sequence.
    sr::SearchRuntime lose_runtime;
    outcome = lose_runtime.start_search_from_lose();
    DG_CHECK(outcome.ok);
    DG_CHECK(!outcome.resumed);
    DG_CHECK(outcome.light_swap);
    DG_CHECK(outcome.puke_sequence);
    DG_CHECK(outcome.level_up_banner);
    DG_CHECK(outcome.fade_in);
    DG_CHECK(outcome.fog_lose);

    // Now a rich win-state runtime for collection/progress.
    sr::SearchRuntime rt;
    sv::ProfileSave profile = started_profile(500, 1, 3);
    const sv::ProfileSave start_input = profile;
    rt.import_profile(profile);
    DG_CHECK(rt.event_count() == 0);
    DG_CHECK(rt.state().last_result == search::SearchResult::Win);

    // Queries.
    const search::InteractAvailability unknown_spot = rt.evaluate_spot("NoSuchSpot");
    DG_CHECK(!unknown_spot.available);
    DG_CHECK(unknown_spot.reason == search::InteractDenyReason::UnknownSpot);
    const search::InteractAvailability gramophone = rt.evaluate_spot("Gramophone");
    DG_CHECK(gramophone.available);
    DG_CHECK(gramophone.reason == search::InteractDenyReason::None);
    const search::InteractAvailability disabled =
        rt.evaluate_spot("DoorToToilet");
    DG_CHECK(!disabled.available);
    DG_CHECK(disabled.reason == search::InteractDenyReason::DataAssetDisabled);
    const search::InteractAvailability appear_mismatch =
        rt.evaluate_spot("RabbitToilet");
    DG_CHECK(!appear_mismatch.available);
    DG_CHECK(appear_mismatch.reason == search::InteractDenyReason::AppearOnMismatch);
    const search::SoulAvailability unknown_soul = rt.evaluate_soul("SOULS_NOPE");
    DG_CHECK(!unknown_soul.available);
    DG_CHECK(contains_sv(unknown_soul.reasons, "unknown_soul"));
    const search::SoulAvailability pride_before = rt.evaluate_soul("SOULS_UNIQUE_PRIDE01");
    DG_CHECK(pride_before.eligible);
    DG_CHECK(pride_before.affordable);
    DG_CHECK(pride_before.available);

    // Fixed-spot availability: silver requires level 1 + 3 wins.
    search::SoulSpotOffers offers = rt.souls_available_at_spot("WallMirror");
    DG_CHECK(offers.ok);
    DG_CHECK(offers.soul_ids == std::vector<std::string_view>({"SOULS_SPECIAL_SILVER01"}));
    DG_CHECK(has_type(offers.events, search::EventType::SoulOffered));
    offers = rt.souls_available_at_spot("NoSuchSpot");
    DG_CHECK(!offers.ok);
    DG_CHECK_EQ(offers.error, std::string("unknown spot"));

    // Fixed soul at wrong spot is rejected without changing counters.
    search::AcquireSoulResult acquire =
        rt.collect_soul_at_spot("Gramophone", "SOULS_SPECIAL_SILVER01");
    DG_CHECK(!acquire.ok);
    DG_CHECK(acquire.error == search::AcquireError::SpotNotAllowed);
    DG_CHECK(rt.progress().soul_acquisitions_total == 0);

    acquire = rt.collect_soul_at_spot("WallMirror", "SOULS_SPECIAL_SILVER01");
    DG_CHECK(acquire.ok);
    DG_CHECK_EQ(acquire.coin_spent, 0);
    DG_CHECK(acquire.first_key_grant);
    DG_CHECK(acquire.key_items_granted ==
             std::vector<std::string_view>({"KEY_SILVER"}));
    DG_CHECK(rt.state().owns_soul("SOULS_SPECIAL_SILVER01"));
    DG_CHECK(rt.state().owns_key_item("KEY_SILVER"));
    DG_CHECK(rt.progress().soul_acquisitions_total == 1);
    sv::ProfileSave ex = rt.export_profile();
    DG_CHECK_EQ(ex.acquired_soul_counts["SOULS_SPECIAL_SILVER01"], 1);
    DG_CHECK(ex.recent_acquired_soul_ids ==
             std::vector<std::string>({"SOULS_SPECIAL_SILVER01"}));
    DG_CHECK(contains_str(ex.owned_key_item_ids, "KEY_SILVER"));
    DG_CHECK(contains_str(ex.ever_acquired_key_item_ids, "KEY_SILVER"));

    // Draw pool + deterministic draw (reset_draw_rng / import reset).
    search::SoulPoolResult pool = rt.build_soul_draw_pool();
    DG_CHECK(!pool.entries.empty());
    DG_CHECK(has_type(pool.events, search::EventType::SoulPoolBuilt));
    for (const auto& entry : pool.entries) {
        const search::SoulDef* def = rt.catalog().find_soul(entry.soul_id);
        DG_CHECK(def != nullptr);
        if (def != nullptr) DG_CHECK(def->draw_weight > 0);
    }
    search::SoulDrawResult draw_a = rt.draw_souls(2);
    DG_CHECK_EQ(draw_a.picked.size(), static_cast<std::size_t>(2));
    if (draw_a.picked.size() == 2) {
        DG_CHECK(draw_a.picked[0] != draw_a.picked[1]);
    }
    DG_CHECK_EQ(count_type(draw_a.events, search::EventType::SoulDrawn), 2);
    DG_CHECK(events_have_known_rules(draw_a.events));
    rt.reset_draw_rng(rt.options().draw_seed);
    search::SoulDrawResult draw_b = rt.draw_souls(2);
    DG_CHECK(draw_a.picked == draw_b.picked);
    // Import resets the draw RNG and clears the event log; re-import reproduces picks.
    rt.import_profile(profile);
    DG_CHECK(rt.event_count() == 0);
    search::SoulDrawResult draw_c = rt.draw_souls(2);
    DG_CHECK(draw_a.picked == draw_c.picked);

    // Re-import clean state for acquisition chains; keep the 500 coins / 3 wins.
    rt.import_profile(start_input);
    // Native AcquireSoul checks only enabled + non-unique owned + coins; it does
    // not evaluate appear conditions (DAREKA02 succeeds without owning DAREKA01).
    DG_CHECK(rt.acquire_soul("SOULS_UNIQUE_PRIDE01").ok);
    DG_CHECK(rt.acquire_soul("SOULS_UNIQUE_DAREKA02").ok);
    DG_CHECK(rt.state().skill_rank(1) == 2);
    DG_CHECK(rt.state().skill_rank(2) == 2);
    DG_CHECK(rt.state().skill_rank(3) == 2);
    // DAREKA01's rank_up_to 1 never lowers an existing rank 2.
    acquire = rt.acquire_soul("SOULS_UNIQUE_DAREKA01");
    DG_CHECK(acquire.ok);
    DG_CHECK_EQ(acquire.coin_spent, 50);
    DG_CHECK(rt.state().skill_rank(1) == 2);
    DG_CHECK(rt.state().skill_rank(2) == 2);
    DG_CHECK(rt.state().skill_rank(3) == 2);
    DG_CHECK(rt.acquire_soul("SOULS_UNIQUE_DAREKA03").ok);
    DG_CHECK(rt.state().skill_rank(1) == 3);
    DG_CHECK(rt.state().skill_rank(2) == 3);
    DG_CHECK(rt.state().skill_rank(3) == 3);
    DG_CHECK_EQ(rt.state().coins, 500 - 4 * 50);
    ex = rt.export_profile();
    DG_CHECK(ex.acquired_soul_counts["SOULS_UNIQUE_PRIDE01"] == 1);
    DG_CHECK(ex.acquired_soul_counts["SOULS_UNIQUE_DAREKA02"] == 1);
    DG_CHECK(ex.acquired_soul_counts["SOULS_UNIQUE_DAREKA01"] == 1);
    DG_CHECK(ex.acquired_soul_counts["SOULS_UNIQUE_DAREKA03"] == 1);
    DG_CHECK(ex.unlocked_drink_ids ==
             std::vector<std::string>({"10", "20", "50"}));
    DG_CHECK(ex.skill_item_ranks ==
             (std::map<std::string, int>{{"1", 3}, {"2", 3}, {"3", 3}}));
    DG_CHECK_EQ(rt.progress().soul_acquisitions_total, 4);
    DG_CHECK(ex.recent_acquired_soul_ids ==
             (std::vector<std::string>{"SOULS_UNIQUE_PRIDE01", "SOULS_UNIQUE_DAREKA02",
                                       "SOULS_UNIQUE_DAREKA01", "SOULS_UNIQUE_DAREKA03"}));

    // Unique souls may be re-acquired: count increments again.
    acquire = rt.acquire_soul("SOULS_UNIQUE_PRIDE01");
    DG_CHECK(acquire.ok);
    DG_CHECK_EQ(rt.export_profile().acquired_soul_counts["SOULS_UNIQUE_PRIDE01"], 2);
    DG_CHECK_EQ(rt.progress().soul_acquisitions_total, 5);
    // Non-unique souls reject repeat acquisition; unknown ids reject.
    DG_CHECK(rt.acquire_soul("SOULS_COMMON_BLESSED01").ok);
    acquire = rt.acquire_soul("SOULS_COMMON_BLESSED01");
    DG_CHECK(!acquire.ok);
    DG_CHECK(acquire.error == search::AcquireError::AlreadyOwned);
    acquire = rt.acquire_soul("SOULS_UNIQUE_NOPE");
    DG_CHECK(!acquire.ok);
    DG_CHECK(acquire.error == search::AcquireError::UnknownSoul);
    DG_CHECK_EQ(rt.export_profile().acquired_soul_counts["SOULS_UNIQUE_PRIDE01"], 2);
    const std::vector<search::SearchEvent> rejected = rt.reject_soul("SOULS_UNIQUE_PRIDE01");
    DG_CHECK_EQ(count_type(rejected, search::EventType::SoulRejected), 1);
    DG_CHECK(events_have_known_rules(rejected));

    // Lose-only fixed soul.
    sr::SearchRuntime lose_rt;
    sv::ProfileSave lose_profile;
    lose_profile.coins = 100;
    lose_profile.game_level = 1;
    lose_profile.search.in_progress = true;
    lose_profile.search.win = false;
    lose_rt.import_profile(lose_profile);
    DG_CHECK(lose_rt.evaluate_soul("SOULS_UNIQUE_ICE01").available);
    search::AcquireSoulResult ice =
        lose_rt.collect_soul_at_spot("ToiletMirror", "SOULS_UNIQUE_ICE01");
    DG_CHECK(ice.ok);
    DG_CHECK_EQ(ice.coin_spent, 10);
    DG_CHECK_EQ(lose_rt.state().coins, 90);
    DG_CHECK(lose_rt.state().owns_soul("SOULS_UNIQUE_ICE01"));

    // Level 2 / 3 wins: WallMirror offers gold, loses silver (allowed levels {1}).
    sr::SearchRuntime gold_rt;
    sv::ProfileSave gold_profile = started_profile(0, 2, 3);
    gold_rt.import_profile(gold_profile);
    offers = gold_rt.souls_available_at_spot("WallMirror");
    DG_CHECK(offers.ok);
    DG_CHECK(offers.soul_ids == std::vector<std::string_view>({"SOULS_SPECIAL_GOLD01"}));
    acquire = gold_rt.collect_soul_at_spot("WallMirror", "SOULS_SPECIAL_GOLD01");
    DG_CHECK(acquire.ok);
    DG_CHECK(gold_rt.state().owns_key_item("KEY_GOLD"));

    // Every event recorded through the log has a known evidence rule.
    DG_CHECK(events_have_known_rules(rt.event_log()));
    DG_CHECK_EQ(rt.event_log_hash(), search::hash_event_log(rt.event_log()));
    DG_CHECK(!rt.describe_event_log().empty());
}

DG_TEST(interaction_wrappers_rabbits_famroom_bar_and_progress) {
    sr::SearchRuntime runtime;
    sv::ProfileSave profile = started_profile(0);
    profile.fam_in_room = true;
    profile.fam_room_morning_talk_pending = true;
    const search::Catalog& catalog = search::default_catalog();
    runtime.import_profile(profile);

    // Generic dispatch: unknown, blueprint-only, stool, tips, key spots.
    search::InteractionOutcome out = runtime.execute_interaction("NoSuchSpot");
    DG_CHECK(!out.ok);
    DG_CHECK(out.deny == search::InteractDenyReason::UnknownSpot);
    DG_CHECK(has_type(out.events, search::EventType::InteractDenied));

    out = runtime.execute_interaction("Gramophone");
    DG_CHECK(out.ok);
    DG_CHECK(out.flow == search::InteractionFlow::BlueprintOnly);
    DG_CHECK(has_type(out.events, search::EventType::InteractBlueprintUnhandled));
    DG_CHECK(has_type(out.events, search::EventType::InteractResolved));

    out = runtime.execute_interaction("BookPile");
    DG_CHECK(out.ok);
    DG_CHECK(out.flow == search::InteractionFlow::Tips);
    DG_CHECK(has_type(out.events, search::EventType::TipsListShown));

    const search::ItemGetResult item = runtime.resolve_key_spot("KEY_SILVER");
    DG_CHECK(item.ok);
    DG_CHECK(has_type(item.events, search::EventType::ItemGetShown));
    DG_CHECK(!runtime.resolve_key_spot("KEY_NOPE").ok);

    search::KeyGrantResult grant = runtime.grant_key_item("KEY_GOLD");
    DG_CHECK(grant.granted);
    DG_CHECK(grant.first_grant);
    grant = runtime.grant_key_item("KEY_GOLD");
    DG_CHECK(!grant.granted);
    DG_CHECK(runtime.state().owns_key_item("KEY_GOLD"));

    search::KeyAcquireFlowResult flow = runtime.key_acquire_flow("SOULS_SPECIAL_SILVER01");
    DG_CHECK(flow.valid);
    DG_CHECK(flow.script == search::ScriptRef::CS_Search_GetKey_Silver);
    DG_CHECK_EQ(flow.key_item_id, std::string("KEY_SILVER"));
    DG_CHECK(!runtime.key_acquire_flow("SOULS_NOPE").valid);

    // Stool flow while fam_in_room is set is blocked (g03 checks it first).
    DG_CHECK(runtime.grant_key_item("KEY_SILVER").granted);
    search::StoolOutcome stool = runtime.resolve_stool_flow();
    DG_CHECK(stool.branch == search::StoolBranch::FamInRoomBlocked);
    DG_CHECK(stool.fam_room_blocked);
    DG_CHECK(has_type(stool.events, search::EventType::StoolBranchChosen));
    DG_CHECK(has_type(stool.events, search::EventType::UiMessageShown));

    // Outside the fam room at level 1 with silver -> Event040 branch
    // (resolve_key_spot is display-only; KEY_SILVER must be granted).
    sr::SearchRuntime stool_runtime;
    stool_runtime.import_profile(started_profile(0));
    DG_CHECK(stool_runtime.grant_key_item("KEY_SILVER").granted);
    stool = stool_runtime.resolve_stool_flow();
    DG_CHECK(stool.branch == search::StoolBranch::Event040SilverLevel1);
    DG_CHECK(stool.script_ref == search::ScriptRef::CS_EVENT_040_00);
    DG_CHECK(has_type(stool.events, search::EventType::EventScriptTriggered));

    // Fam room doors/memo/documents/exit and painting.
    search::FamRoomDoorResult door = runtime.interact_back_room_door();
    DG_CHECK(door.ok);
    DG_CHECK(door.prompted);
    door = runtime.choose_fam_room_door(1);
    DG_CHECK(door.ok);
    DG_CHECK(door.entered_room);
    DG_CHECK(runtime.state().player_in_fam_room);
    door = runtime.choose_fam_room_door(99);
    DG_CHECK(!door.ok);

    search::TutorialResult memo = runtime.resolve_fam_room_memo();
    DG_CHECK(memo.ok);
    DG_CHECK(has_type(memo.events, search::EventType::TutorialShown));

    std::vector<search::SearchEvent> doc_events = runtime.resolve_fam_room_documents(1);
    DG_CHECK(has_type(doc_events, search::EventType::FamRoomDocumentsChoice));
    DG_CHECK(has_type(doc_events, search::EventType::EventScriptTriggered));
    DG_CHECK(runtime.progress().fam_room_documents_read);
    DG_CHECK(runtime.export_profile().search.fam_room_documents_read);

    out = runtime.execute_interaction("FamRoomPainting");
    DG_CHECK(out.ok);
    DG_CHECK(out.flow == search::InteractionFlow::Painting);
    DG_CHECK(has_type(out.events, search::EventType::TipAcquired));
    DG_CHECK(has_type(out.events, search::EventType::PaintingSeen));
    // g03 executes the painting flow inside execute_interaction(); repeating
    // the direct wrapper reports no new tip/painting but remains ok.
    search::PaintingResult painting = runtime.resolve_painting("FamRoomPainting");
    DG_CHECK(painting.ok);
    DG_CHECK(!painting.tip_added);
    DG_CHECK(!painting.newly_seen);
    DG_CHECK(runtime.state().has_tip("PaintingMemo01"));
    DG_CHECK(contains_sv(runtime.state().seen_paintings, "FamRoomPainting"));
    sv::ProfileSave ex = runtime.export_profile();
    DG_CHECK(contains_str(ex.acquired_tip_ids, "PaintingMemo01"));
    DG_CHECK(contains_str(ex.seen_painting_ids, "FamRoomPainting"));
    DG_CHECK(runtime.completion().tips_acquired >= 1);
    DG_CHECK_EQ(runtime.completion().paintings_seen, 1);

    search::FamRoomExitResult exit = runtime.choose_fam_room_exit(1);
    DG_CHECK(exit.ok);
    DG_CHECK(exit.exited);
    DG_CHECK(exit.ran_morning_event);
    DG_CHECK(!runtime.state().fam_room_morning_talk);
    DG_CHECK(!runtime.export_profile().fam_room_morning_talk_pending);
    exit = runtime.choose_fam_room_exit(2);
    DG_CHECK(exit.ok);
    DG_CHECK(!exit.exited);
    DG_CHECK(has_type(exit.events, search::EventType::FamRoomExitIgnored));
    exit = runtime.choose_fam_room_exit(99);
    DG_CHECK(!exit.ok);

    // Rabbits: default has no memo; hook can enable memo; face_down syncs.
    DG_CHECK(!runtime.resolve_rabbit("NoRabbit").ok);
    search::RabbitResult bad_rabbit = runtime.resolve_rabbit("Gramophone");
    DG_CHECK(!bad_rabbit.ok);
    DG_CHECK_EQ(bad_rabbit.error, std::string("spot is not a rabbit"));

    search::RabbitResult rabbit = runtime.resolve_rabbit("RabbitBarTable");
    DG_CHECK(rabbit.ok);
    DG_CHECK_EQ(rabbit.coin_awarded, 50);
    DG_CHECK_EQ(rabbit.coins_after, 50);
    DG_CHECK(!rabbit.memo_shown);
    DG_CHECK(runtime.progress().rabbit_found);
    DG_CHECK(!runtime.export_profile().has_acquired_rabbit_memo);
    const sv::RabbitAssignment* assignment =
        runtime.rabbit_assignment_for_spot("RabbitBarTable");
    DG_CHECK(assignment != nullptr && !assignment->face_down);
    DG_CHECK(runtime.export_profile().search.rabbit_found);
    DG_CHECK_EQ(runtime.export_profile().search.rabbit_spot_name,
                std::string("RabbitBarTable"));

    search::RuleHooks hooks;
    hooks.rabbit_has_memo = [](const search::InteractSpotDef&, const search::SearchState&,
                               bool) { return true; };
    runtime.set_rule_hooks(hooks);
    rabbit = runtime.resolve_rabbit("RabbitBox");
    DG_CHECK(rabbit.ok);
    DG_CHECK(rabbit.memo_shown);
    DG_CHECK(has_type(rabbit.events, search::EventType::RabbitMemoShown));
    DG_CHECK(runtime.export_profile().has_acquired_rabbit_memo);
    DG_CHECK(!runtime.rabbit_assignment_for_spot("RabbitBox")->face_down);
    ex = runtime.export_profile();
    DG_CHECK(ex.search.rabbit_spot_name == std::string("RabbitBox"));
    DG_CHECK_EQ(ex.coins, 100);

    out = runtime.execute_interaction("RabbitArmorStool");
    DG_CHECK(out.ok);
    DG_CHECK(out.flow == search::InteractionFlow::Rabbit);
    DG_CHECK(has_type(out.events, search::EventType::RabbitFound));
    DG_CHECK(has_type(out.events, search::EventType::RabbitMemoShown));
    DG_CHECK(runtime.export_profile().search.rabbit_spot_name ==
             std::string("RabbitArmorStool"));
    DG_CHECK(runtime.completion().rabbits_visited >= 3);
    DG_CHECK_EQ(runtime.state().coins, 150);
    runtime.set_rule_hooks({});

    // Bar drink + fam talk choices.
    DG_CHECK_EQ(runtime.select_bar_talk_case(), 4);
    const auto choices_before = runtime.fam_talk_choices();
    bool has_one_drink = false;
    for (const auto& choice : choices_before) {
        if (choice.choice == search::FamTalkChoice::OneDrinkOneChat) {
            has_one_drink = true;
            DG_CHECK(choice.has_help);
        }
    }
    DG_CHECK(has_one_drink);
    DG_CHECK(runtime.execute_fam_talk_choice(search::FamTalkChoice::None).ok == false);
    search::FamTalkChoiceResult talk =
        runtime.execute_fam_talk_choice(search::FamTalkChoice::ContinueExploring);
    DG_CHECK(talk.ok);
    DG_CHECK(talk.action == search::FlowAction::ContinueExploring);
    DG_CHECK(has_type(talk.events, search::EventType::FamTalkChoiceMade));
    // g03 RunBarDrink executes perform_bar_drink() inside the choice, so the
    // first drink is consumed here (count 1, used=true).
    talk = runtime.execute_fam_talk_choice(search::FamTalkChoice::OneDrinkOneChat);
    DG_CHECK(talk.ok);
    DG_CHECK(talk.action == search::FlowAction::RunBarDrink);
    DG_CHECK(has_type(talk.events, search::EventType::BarDrinkConsumed));
    DG_CHECK(has_type(talk.events, search::EventType::BarTalkCaseSelected));
    DG_CHECK(runtime.state().bar_drink_used);
    DG_CHECK(runtime.export_profile().search.bar_drink_used);
    const auto choices_after = runtime.fam_talk_choices();
    for (const auto& choice : choices_after) {
        DG_CHECK(choice.choice != search::FamTalkChoice::OneDrinkOneChat);
    }
    talk = runtime.execute_fam_talk_choice(search::FamTalkChoice::OneDrinkOneChat);
    DG_CHECK(!talk.ok);
    DG_CHECK(!talk.error.empty());

    // Direct bar drink wrapper increments the count and reports prior use.
    search::BarDrinkResult drink = runtime.perform_bar_drink();
    DG_CHECK_EQ(drink.glass_drink_id, 10);
    DG_CHECK(drink.already_used_before);
    DG_CHECK_EQ(drink.bar_drink_count, 2);
    drink = runtime.perform_bar_drink();
    DG_CHECK(drink.already_used_before);
    DG_CHECK_EQ(drink.bar_drink_count, 3);

    DG_CHECK(runtime.apply_challenge_mood(3));
    DG_CHECK_EQ(runtime.state().challenge_bgm_level, 3);
    DG_CHECK(!runtime.apply_challenge_mood(0));
    DG_CHECK(!runtime.apply_challenge_mood(6));

    // Door to bar ends the active search session.
    DG_CHECK(runtime.state().search_active);
    search::DoorToBarResult bar = runtime.resolve_door_to_bar();
    DG_CHECK(bar.ok);
    DG_CHECK_EQ(bar.remain_life_case, 0);
    DG_CHECK(bar.start_main_game);
    DG_CHECK(has_type(bar.events, search::EventType::DoorToBarResolved));
    DG_CHECK(has_type(bar.events, search::EventType::StartMainGameRequested));
    DG_CHECK(!runtime.state().search_active);
    DG_CHECK(!runtime.progress().search_in_progress);
    DG_CHECK(!runtime.export_profile().search.in_progress);

    // Direct door/tips wrappers record events too.
    const auto toilet_events = runtime.resolve_door_to_toilet();
    DG_CHECK_EQ(count_type(toilet_events, search::EventType::UiMessageShown), 1);
    const auto tips_events = runtime.resolve_tips_spot();
    DG_CHECK_EQ(count_type(tips_events, search::EventType::TipsListShown), 1);

    // ChallengeFemme hands off to the main game and clears search_active.
    DG_CHECK(runtime.start_search_from_win().ok);
    DG_CHECK(runtime.state().search_active);
    talk = runtime.execute_fam_talk_choice(search::FamTalkChoice::ChallengeFemme);
    DG_CHECK(talk.ok);
    DG_CHECK(talk.action == search::FlowAction::StartMainGame);
    DG_CHECK(has_type(talk.events, search::EventType::StartMainGameRequested));
    DG_CHECK(!runtime.state().search_active);
    DG_CHECK(events_have_known_rules(runtime.event_log()));
    DG_CHECK_EQ(runtime.event_log_hash(), search::hash_event_log(runtime.event_log()));
    (void)catalog;
}

DG_TEST(level_progression_and_win_counts) {
    sr::SearchRuntime runtime;
    sv::ProfileSave profile;
    profile.game_level = 1;
    profile.clear_round_index = 0;
    profile.search.in_progress = true;
    profile.search.win = true;
    runtime.import_profile(profile);

    // Before key: advance blocked (level 1 needs KEY_SILVER).
    search::LevelAdvanceCheck check = runtime.check_level_advance();
    DG_CHECK(!check.can_advance);
    DG_CHECK(check.reason == search::LevelAdvanceDeny::MissingKeyItem);
    DG_CHECK(check.missing_key_items ==
             std::vector<std::string_view>({"KEY_SILVER"}));
    search::LevelAdvanceResult adv = runtime.advance_level();
    DG_CHECK(!adv.ok);
    DG_CHECK(adv.deny == search::LevelAdvanceDeny::MissingKeyItem);
    DG_CHECK(has_type(adv.events, search::EventType::LevelAdvanceBlocked));

    // Wins at level 1, round 0.
    search::LevelWinResult win = runtime.record_level_win();
    DG_CHECK_EQ(win.level, 1);
    DG_CHECK_EQ(win.level_win_count, 1);
    DG_CHECK(has_type(win.events, search::EventType::LevelWinRecorded));
    win = runtime.record_level_win();
    DG_CHECK_EQ(win.level_win_count, 2);
    DG_CHECK(runtime.export_profile().each_round_win_counts ==
             (std::map<std::string, int>{{"0", 2}}));
    DG_CHECK_EQ(runtime.progress().wins_total, 2);
    DG_CHECK_EQ(runtime.progress().level_win_count, 2);

    // Key silver unlocks advance to level 2.
    DG_CHECK(runtime.grant_key_item("KEY_SILVER").granted);
    check = runtime.check_level_advance();
    DG_CHECK(check.can_advance);
    DG_CHECK(check.reason == search::LevelAdvanceDeny::None);
    DG_CHECK_EQ(check.next_level, 2);
    adv = runtime.advance_level();
    DG_CHECK(adv.ok);
    DG_CHECK_EQ(adv.from_level, 1);
    DG_CHECK_EQ(adv.to_level, 2);
    DG_CHECK(has_type(adv.events, search::EventType::LevelAdvanced));
    DG_CHECK_EQ(runtime.state().game_level, 2);
    DG_CHECK_EQ(runtime.state().level_win_count, 0);
    DG_CHECK_EQ(runtime.state().current_round_index, 0);

    // Round sync + a level 2 win keyed by round 1.
    DG_CHECK(runtime.sync_round_from_level(1));
    DG_CHECK_EQ(runtime.state().current_round_index, 1);
    DG_CHECK(!runtime.sync_round_from_level(-1));
    DG_CHECK(!runtime.sync_round_from_level(99));
    DG_CHECK_EQ(runtime.state().current_round_index, 1);
    win = runtime.record_level_win();
    DG_CHECK_EQ(win.level, 2);
    DG_CHECK(runtime.export_profile().each_round_win_counts ==
             (std::map<std::string, int>{{"0", 2}, {"1", 1}}));

    // Key gold unlocks level 3, which removes both keys from owned inventory
    // (ever-acquired list retains them).
    DG_CHECK(runtime.grant_key_item("KEY_GOLD").granted);
    adv = runtime.advance_level();
    DG_CHECK(adv.ok);
    DG_CHECK_EQ(adv.to_level, 3);
    DG_CHECK(adv.lost_key_items ==
             std::vector<std::string_view>({"KEY_SILVER", "KEY_GOLD"}));
    sv::ProfileSave ex = runtime.export_profile();
    DG_CHECK(ex.owned_key_item_ids.empty());
    DG_CHECK(ex.ever_acquired_key_item_ids ==
             std::vector<std::string>({"KEY_SILVER", "KEY_GOLD"}));

    // Level 3 requires 3 wins and KEY_GODDESS_FRAGMENT.
    check = runtime.check_level_advance();
    DG_CHECK(!check.can_advance);
    const search::KeyGrantResult fragment = runtime.grant_key_item("KEY_GODDESS_FRAGMENT");
    DG_CHECK(fragment.granted);
    DG_CHECK(fragment.first_grant);
    DG_CHECK(runtime.state().owns_drink(120));
    ex = runtime.export_profile();
    DG_CHECK(contains_str(ex.unlocked_drink_ids, "120"));
    // Level 3 requires script approval; the approval gate is checked before the
    // win-count threshold (LevelAdvanceGate 0x144e2e820).
    check = runtime.check_level_advance();
    DG_CHECK(!check.can_advance);
    DG_CHECK(check.reason == search::LevelAdvanceDeny::ScriptApprovalRequired);
    for (int i = 0; i < 3; ++i) {
        win = runtime.record_level_win();
        DG_CHECK_EQ(win.level_win_count, i + 1);
    }
    DG_CHECK_EQ(runtime.state().level_win_count, 3);
    check = runtime.check_level_advance();
    DG_CHECK(!check.can_advance);
    DG_CHECK(check.reason == search::LevelAdvanceDeny::ScriptApprovalRequired);
    search::RuleHooks approval_hooks;
    approval_hooks.level_script_approved = [](const search::SearchState&,
                                              int level, bool) { return level == 3; };
    runtime.set_rule_hooks(approval_hooks);
    check = runtime.check_level_advance();
    DG_CHECK(check.can_advance);
    DG_CHECK_EQ(check.next_level, 4);
    adv = runtime.advance_level();
    DG_CHECK(adv.ok);
    DG_CHECK_EQ(adv.to_level, 4);
    runtime.set_rule_hooks({});

    // Level 4 needs 3 wins (no key requirement).
    check = runtime.check_level_advance();
    DG_CHECK(!check.can_advance);
    for (int i = 0; i < 3; ++i) runtime.record_level_win();
    check = runtime.check_level_advance();
    DG_CHECK(check.can_advance);
    DG_CHECK_EQ(check.next_level, 5);
    adv = runtime.advance_level();
    DG_CHECK(adv.ok);
    DG_CHECK_EQ(adv.to_level, 5);

    // Level 5 is the catalog's last level and requires 99 wins to satisfy its
    // condition, so with 0 wins the reason is InsufficientLevelWins.
    check = runtime.check_level_advance();
    DG_CHECK(!check.can_advance);
    DG_CHECK(check.reason == search::LevelAdvanceDeny::InsufficientLevelWins);

    // Per-round wins accumulate under decimal round keys.
    ex = runtime.export_profile();
    DG_CHECK(ex.each_round_win_counts ==
             (std::map<std::string, int>{{"0", 8}, {"1", 1}}));
    DG_CHECK_EQ(runtime.progress().wins_total, 9);
    DG_CHECK_EQ(runtime.progress().game_level, 5);
    DG_CHECK(events_have_known_rules(runtime.event_log()));

    // With the level 5 win condition satisfied there is no next level: MaxLevel.
    sr::SearchRuntime max_runtime;
    sv::ProfileSave max_profile;
    max_profile.game_level = 5;
    max_profile.level_win_count = 99;
    max_profile.search.in_progress = true;
    max_profile.search.win = true;
    max_runtime.import_profile(max_profile);
    check = max_runtime.check_level_advance();
    DG_CHECK(!check.can_advance);
    DG_CHECK(check.reason == search::LevelAdvanceDeny::MaxLevel);
    adv = max_runtime.advance_level();
    DG_CHECK(!adv.ok);
    DG_CHECK(adv.deny == search::LevelAdvanceDeny::MaxLevel);
    DG_CHECK(has_type(adv.events, search::EventType::LevelAdvanceBlocked));
}

DG_TEST(runtime_hooks_event_log_and_persist_callback) {
    struct Observed {
        std::size_t event_calls = 0;
        int last_type = -1;
        int persist_calls = 0;
        sv::ProfileSave last_persisted;
        bool persist_result = true;
    } observed;

    sr::RuntimeHooks hooks;
    hooks.on_event = [&observed](const search::SearchEvent& event) {
        ++observed.event_calls;
        observed.last_type = static_cast<int>(event.type);
    };
    hooks.persist_profile = [&observed](const sv::ProfileSave& profile) {
        ++observed.persist_calls;
        observed.last_persisted = profile;
        return observed.persist_result;
    };

    sr::SearchRuntime runtime(search::default_catalog(), {}, hooks);
    DG_CHECK(runtime.has_persist_callback());
    DG_CHECK(observed.event_calls == 0);
    DG_CHECK(observed.persist_calls == 0);

    search::StartSearchOutcome start = runtime.start_search_from_win();
    DG_CHECK_EQ(observed.event_calls, start.events.size());
    DG_CHECK_EQ(observed.event_calls, runtime.event_count());
    DG_CHECK_EQ(observed.last_type,
                static_cast<int>(search::EventType::SearchModeStarted));
    // Wrappers never persist implicitly.
    DG_CHECK(observed.persist_calls == 0);

    runtime.grant_key_item("KEY_SILVER");
    DG_CHECK_EQ(observed.event_calls, runtime.event_count());
    DG_CHECK(observed.persist_calls == 0);

    DG_CHECK(runtime.persist());
    DG_CHECK_EQ(observed.persist_calls, 1);
    DG_CHECK(observed.last_persisted == runtime.export_profile());
    DG_CHECK(observed.last_persisted.search.in_progress);
    DG_CHECK(observed.last_persisted.search.win);
    DG_CHECK(contains_str(observed.last_persisted.owned_key_item_ids, "KEY_SILVER"));

    observed.persist_result = false;
    DG_CHECK(!runtime.persist());
    DG_CHECK_EQ(observed.persist_calls, 2);

    // set_persist_callback replaces just the persist hook; observer stays.
    int replacement_calls = 0;
    runtime.set_persist_callback([&replacement_calls](const sv::ProfileSave&) {
        ++replacement_calls;
        return true;
    });
    DG_CHECK(runtime.has_persist_callback());
    const std::size_t before_events = observed.event_calls;
    DG_CHECK(runtime.persist());
    DG_CHECK_EQ(replacement_calls, 1);
    DG_CHECK_EQ(observed.persist_calls, 2);
    runtime.resolve_rabbit("RabbitBox");
    DG_CHECK(observed.event_calls > before_events);

    // set_runtime_hooks replaces both hooks.
    runtime.set_runtime_hooks({});
    DG_CHECK(!runtime.has_persist_callback());
    DG_CHECK(!runtime.persist());
    const std::size_t frozen = observed.event_calls;
    runtime.resolve_key_spot("KEY_GOLD");
    DG_CHECK_EQ(observed.event_calls, frozen);
    DG_CHECK_EQ(observed.persist_calls, 2);

    // No callback installed -> persist() is false.
    sr::SearchRuntime plain;
    DG_CHECK(!plain.has_persist_callback());
    DG_CHECK(!plain.persist());

    // Rule hooks are forwarded to g03 queries.
    sr::SearchRuntime hooked;
    int weight_hook_calls = 0;
    search::RuleHooks rule_hooks;
    rule_hooks.soul_draw_weight = [&weight_hook_calls](const search::SoulDef&,
                                                       const search::SearchState&,
                                                       double reference) {
        ++weight_hook_calls;
        return reference;
    };
    hooked.set_rule_hooks(rule_hooks);
    sv::ProfileSave p = started_profile(500);
    hooked.import_profile(p);
    const search::SoulPoolResult pool = hooked.build_soul_draw_pool();
    DG_CHECK(!pool.entries.empty());
    DG_CHECK(weight_hook_calls > 0);

    // can_resume_search override changes continue_search branch.
    search::RuleHooks deny_resume;
    deny_resume.can_resume_search = [](const search::SearchState&, bool) { return false; };
    hooked.set_rule_hooks(deny_resume);
    const search::ContinueSearchResult cont = hooked.continue_search();
    DG_CHECK(!cont.resumed);
    DG_CHECK(cont.start_main_game);
    DG_CHECK(!hooked.state().search_active);
}

DG_TEST(recovered_p08_search_counters_and_resume) {
    sr::SearchRuntime runtime;
    const search::Catalog& catalog = search::default_catalog();
    DG_CHECK_EQ(catalog.main.max_search_available_count, 4);
    DG_CHECK_EQ(catalog.main.search_available_count_denominator, 5);

    // Fresh runtime: max = current = catalog max (4). OnUpdateAlcohol uses
    // int32(playerAlcohol)/denominator + 1 clamped to [1, max], writes both.
    runtime.set_alcohol(12.9, 0.0);
    search::NativeCounterOutcome out = runtime.update_alcohol_search_count();
    DG_CHECK(!out.skipped);
    DG_CHECK(out.changed);
    DG_CHECK(out.max_changed);
    DG_CHECK(out.current_changed);
    DG_CHECK_EQ(out.old_max, 4);
    DG_CHECK_EQ(out.new_max, 3);
    DG_CHECK_EQ(out.old_current, 4);
    DG_CHECK_EQ(out.new_current, 3);
    DG_CHECK_EQ(runtime.state().search_available_count, 3);
    DG_CHECK_EQ(runtime.progress().max_search_count, 3);
    DG_CHECK_EQ(runtime.progress().remaining_search_count, 3);
    sv::ProfileSave exported = runtime.export_profile();
    DG_CHECK_EQ(exported.search.max_search_count, 3);
    DG_CHECK_EQ(exported.search.remaining_search_count, 3);

    // Low clamp: 0 alcohol -> 1.
    runtime.set_alcohol(0.0, 0.0);
    out = runtime.update_alcohol_search_count();
    DG_CHECK(!out.skipped);
    DG_CHECK_EQ(out.new_max, 1);
    DG_CHECK_EQ(out.new_current, 1);
    // High clamp to rule max (catalog +0x204 = 4).
    runtime.set_alcohol(100.0, 0.0);
    out = runtime.update_alcohol_search_count();
    DG_CHECK_EQ(out.new_max, 4);
    DG_CHECK_EQ(out.new_current, 4);

    // Guards: flag_1f2, flag_213, !drinker_ready skip the update untouched.
    runtime.set_alcohol(12.9, 0.0);
    out = runtime.update_alcohol_search_count(true, true, false);
    DG_CHECK(out.skipped);
    DG_CHECK(!out.changed);
    DG_CHECK_EQ(runtime.progress().max_search_count, 4);
    DG_CHECK_EQ(runtime.progress().remaining_search_count, 4);
    out = runtime.update_alcohol_search_count(true, false, true);
    DG_CHECK(out.skipped);
    out = runtime.update_alcohol_search_count(false, false, false);
    DG_CHECK(out.skipped);
    DG_CHECK_EQ(runtime.progress().remaining_search_count, 4);

    // ReduceSearchCount: consumes skip flag once, else decrements with no
    // lower clamp and mirrors current into state (sm+0x78).
    runtime.set_search_counts(2, 4);
    DG_CHECK_EQ(runtime.state().search_available_count, 2);
    out = runtime.reduce_search_count();
    DG_CHECK(!out.skipped);
    DG_CHECK(out.changed);
    DG_CHECK_EQ(out.new_current, 1);
    DG_CHECK_EQ(runtime.state().search_available_count, 1);
    runtime.set_skip_next_search_cost_reduction(true);
    DG_CHECK(runtime.progress().skip_next_search_cost_reduction);
    out = runtime.reduce_search_count();
    DG_CHECK(out.skipped);
    DG_CHECK_EQ(runtime.state().search_available_count, 1);
    DG_CHECK(!runtime.progress().skip_next_search_cost_reduction);
    DG_CHECK(!runtime.state().skip_next_search_cost_reduction);
    out = runtime.reduce_search_count();
    DG_CHECK_EQ(out.new_current, 0);
    out = runtime.reduce_search_count();
    DG_CHECK(out.changed);
    DG_CHECK_EQ(out.new_current, -1);
    DG_CHECK_EQ(runtime.progress().remaining_search_count, -1);
    DG_CHECK_EQ(runtime.export_profile().search.remaining_search_count, -1);

    // ClearSearchCount: no-op at <= 0; positive sets 0 and raises exhausted.
    out = runtime.clear_search_count();
    DG_CHECK(out.skipped);
    DG_CHECK_EQ(runtime.state().search_available_count, -1);
    runtime.set_search_counts(0, 4);
    out = runtime.clear_search_count();
    DG_CHECK(out.skipped);
    runtime.set_search_counts(2, 4);
    out = runtime.clear_search_count();
    DG_CHECK(!out.skipped);
    DG_CHECK(out.changed);
    DG_CHECK(out.current_changed);
    DG_CHECK(out.exhausted_changed);
    DG_CHECK_EQ(out.new_current, 0);
    DG_CHECK_EQ(runtime.state().search_available_count, 0);

    // CanResumeFromSave: save present && version >= 7 && inProgress.
    DG_CHECK(!runtime.can_resume_from_save(7));  // default profile not in progress
    sv::ProfileSave in_progress = started_profile(0);
    runtime.import_profile(in_progress);
    DG_CHECK(runtime.can_resume_from_save(7));
    DG_CHECK(runtime.can_resume_from_save(8));
    DG_CHECK(!runtime.can_resume_from_save(6));
    runtime.suspend_search();
    DG_CHECK(runtime.can_resume_from_save(7));
    DG_CHECK(!search::native_can_resume_from_save(false, 7, true));
    DG_CHECK(!search::native_can_resume_from_save(true, 6, true));
    DG_CHECK(!search::native_can_resume_from_save(true, 7, false));
}

DG_TEST(recovered_soul_acquire_recent_pending_keys_and_rabbits) {
    // Custom catalog copy where PRIDE01's acquire gate returns false so the
    // soul id is appended to pending_next_round_soul_ids (+0x108).
    search::Catalog catalog = search::default_catalog();
    for (auto& soul : catalog.souls) {
        if (soul.soul_id == "SOULS_UNIQUE_PRIDE01") {
            soul.suppress_pending_next_round = false;
        }
    }
    sr::SearchRuntime runtime(catalog);
    sv::ProfileSave p = started_profile(400, 1, 0);
    runtime.import_profile(p);

    // Interleave unique re-acquires: recent list appends old->new with
    // duplicates kept and native cap 5; pending list appends only gate-false ids.
    const char* sequence[6] = {
        "SOULS_UNIQUE_PRIDE01", "SOULS_UNIQUE_PRIDE01", "SOULS_UNIQUE_DAREKA01",
        "SOULS_UNIQUE_PRIDE01", "SOULS_UNIQUE_DAREKA01", "SOULS_UNIQUE_PRIDE01"};
    for (const char* soul_id : sequence) {
        DG_CHECK(runtime.acquire_soul(soul_id).ok);
    }
    sv::ProfileSave exported = runtime.export_profile();
    DG_CHECK_EQ(exported.acquired_soul_counts["SOULS_UNIQUE_PRIDE01"], 4);
    DG_CHECK_EQ(exported.acquired_soul_counts["SOULS_UNIQUE_DAREKA01"], 2);
    DG_CHECK_EQ(runtime.state().coins, 400 - 6 * 50);
    DG_CHECK_EQ(runtime.progress().soul_acquisitions_total, 6);
    DG_CHECK(exported.recent_acquired_soul_ids ==
             (std::vector<std::string>{"SOULS_UNIQUE_PRIDE01",
                                       "SOULS_UNIQUE_DAREKA01",
                                       "SOULS_UNIQUE_PRIDE01",
                                       "SOULS_UNIQUE_DAREKA01",
                                       "SOULS_UNIQUE_PRIDE01"}));
    DG_CHECK(exported.pending_next_round_soul_ids ==
             (std::vector<std::string>{"SOULS_UNIQUE_PRIDE01", "SOULS_UNIQUE_PRIDE01",
                                       "SOULS_UNIQUE_PRIDE01", "SOULS_UNIQUE_PRIDE01"}));

    // Runtime option clamps to native cap [0, 5]; 0 clears recent after acquire.
    sr::RuntimeOptions big_limit;
    big_limit.recent_soul_history_limit = 99;
    sr::SearchRuntime clamped(search::default_catalog(), big_limit);
    DG_CHECK_EQ(clamped.options().recent_soul_history_limit, 5);
    sr::RuntimeOptions negative_limit;
    negative_limit.recent_soul_history_limit = -3;
    sr::SearchRuntime clamped_zero(search::default_catalog(), negative_limit);
    DG_CHECK_EQ(clamped_zero.options().recent_soul_history_limit, 0);
    clamped_zero.import_profile(started_profile(100));
    DG_CHECK(clamped_zero.acquire_soul("SOULS_UNIQUE_PRIDE01").ok);
    DG_CHECK(clamped_zero.export_profile().recent_acquired_soul_ids.empty());

    // Import enforces native recent cap 5 (dropping oldest front entries), keeps
    // duplicate pending entries, and derives ownership only from count > 0.
    sv::ProfileSave imported = started_profile(0);
    imported.recent_acquired_soul_ids = {"R1", "R2", "R3", "R4", "R5", "R6", "R7"};
    imported.pending_next_round_soul_ids = {"SOULS_UNIQUE_ICE01",
                                            "SOULS_UNIQUE_ICE01"};
    imported.acquired_soul_counts = {{"SOULS_UNIQUE_ICE01", 2}};
    sr::SearchRuntime imported_rt;
    const sr::ImportReport import_report = imported_rt.import_profile(imported);
    DG_CHECK_EQ(import_report.recent_soul_ids_truncated, 2);
    DG_CHECK(errors_contain(import_report.warnings, "recentAcquiredSoulIDs truncated"));
    exported = imported_rt.export_profile();
    DG_CHECK(exported.recent_acquired_soul_ids ==
             (std::vector<std::string>{"R3", "R4", "R5", "R6", "R7"}));
    DG_CHECK(exported.pending_next_round_soul_ids ==
             (std::vector<std::string>{"SOULS_UNIQUE_ICE01", "SOULS_UNIQUE_ICE01"}));
    DG_CHECK(imported_rt.state().owns_soul("SOULS_UNIQUE_ICE01"));
    DG_CHECK_EQ(imported_rt.state().acquired_soul_count("SOULS_UNIQUE_ICE01"), 2);
    DG_CHECK(!imported_rt.state().owns_soul("R7"));  // recent list never owns

    // Transient KeyItemsReturnedThisWin (+0xe8) is excluded from saved owned keys
    // until the next win clears the list.
    sv::ProfileSave level3 = started_profile(0, 3, 2);
    sr::SearchRuntime key_runtime;
    key_runtime.import_profile(level3);
    search::LevelWinResult win = key_runtime.record_level_win();
    DG_CHECK_EQ(win.level_win_count, 3);
    DG_CHECK(win.returned_key_items ==
             (std::vector<std::string_view>{"KEY_SILVER", "KEY_GOLD"}));
    DG_CHECK(key_runtime.state().owns_key_item("KEY_SILVER"));
    DG_CHECK(key_runtime.state().owns_key_item("KEY_GOLD"));
    exported = key_runtime.export_profile();
    DG_CHECK(exported.owned_key_item_ids.empty());
    DG_CHECK(exported.ever_acquired_key_item_ids ==
             (std::vector<std::string>{"KEY_SILVER", "KEY_GOLD"}));
    win = key_runtime.record_level_win();
    DG_CHECK_EQ(win.level_win_count, 4);
    DG_CHECK(win.returned_key_items.empty());
    exported = key_runtime.export_profile();
    DG_CHECK(exported.owned_key_item_ids ==
             (std::vector<std::string>{"KEY_SILVER", "KEY_GOLD"}));

    // Rabbit native bFound maps to r04 face_down = !bFound; resolving a rabbit
    // marks only that assignment visited and sets rabbitSpotName/rabbitFound.
    sv::ProfileSave rabbit_profile = started_profile(0);
    rabbit_profile.search.rabbit_assignments =
        sr::build_rabbit_assignments(search::default_catalog());
    sr::SearchRuntime rabbit_rt;
    rabbit_rt.import_profile(rabbit_profile);
    DG_CHECK(rabbit_rt.state().visited_rabbits.empty());
    const search::RabbitResult rabbit = rabbit_rt.resolve_rabbit("RabbitBarTable");
    DG_CHECK(rabbit.ok);
    exported = rabbit_rt.export_profile();
    DG_CHECK(exported.search.rabbit_found);
    DG_CHECK_EQ(exported.search.rabbit_spot_name, std::string("RabbitBarTable"));
    DG_CHECK_EQ(exported.search.rabbit_assignments.size(), static_cast<std::size_t>(8));
    if (exported.search.rabbit_assignments.size() == 8) {
        DG_CHECK(!exported.search.rabbit_assignments[0].face_down);
        DG_CHECK(exported.search.rabbit_assignments[1].face_down);
    }
    DG_CHECK(rabbit_rt.state().visited_rabbits.size() == 1);
    DG_CHECK(contains_sv(rabbit_rt.state().visited_rabbits, "RabbitBarTable"));

    // Documented r04 compatibility boundary: in-memory negative counters
    // round-trip through runtime/ProfileSave, but profile_to_json sanitization
    // clamps remainingSearchCount >= 0.
    sv::ProfileSave debt = started_profile(0);
    debt.search.remaining_search_count = -2;
    sr::SearchRuntime debt_rt;
    debt_rt.import_profile(debt);
    DG_CHECK_EQ(debt_rt.progress().remaining_search_count, -2);
    DG_CHECK_EQ(debt_rt.export_profile().search.remaining_search_count, -2);
    const sv::Json json = sv::profile_to_json(debt_rt.export_profile());
    const auto parsed = sv::profile_from_json(json);
    DG_CHECK(parsed.ok());
    if (parsed.ok()) {
        DG_CHECK_EQ(parsed.value().search.remaining_search_count, 0);
    }
}

#ifdef DG_R18_HAVE_PERSISTENCE
DG_TEST(persistence_service_roundtrip_and_update_profile) {
    TempDir tmp("persist");
    const auto paths = dg::persistence::persistence_paths_for_root(tmp.sub("appdata"));
    dg::persistence::PersistenceService service(paths);
    DG_CHECK(service.ensure_directories().ok());

    sr::SearchRuntime runtime;
    runtime.set_persist_callback([&service](const sv::ProfileSave& profile) {
        return service.save_profile(profile).ok();
    });
    DG_CHECK(runtime.has_persist_callback());

    sv::ProfileSave input = started_profile(400, 1, 3);
    input.last_saved_time = "2026-12-29T00:00:00Z";
    input.player_level = 12;
    input.total_xp = 345;
    input.current_skill_item_ids = {"7", "8"};
    input.read_tip_ids = {"Memo010"};
    input.ending_ids_reached_this_run = {"4"};
    input.pending_next_round_soul_ids = {"SOULS_UNIQUE_HOPE01"};
    input.seen_skill_ranks = {{"1", 2}};
    input.has_seen_first_play_help = true;
    input.has_pressed_challenge_button = true;
    input.one_night_count = 2;
    input.run_alcohol_consumed = 1.5;
    input.has_won_against_fam = true;
    input.bar_drink_bonus_pending = true;
    input.fam_in_room = true;
    input.fam_room_morning_talk_pending = true;
    const sr::ImportReport report = runtime.import_profile(input);
    DG_CHECK(!report.game_level_clamped);
    DG_CHECK(report.soul_assignments_regenerated);
    DG_CHECK(report.rabbit_assignments_regenerated);

    // Exercise the adapter across every save-relevant subsystem.
    DG_CHECK(runtime.acquire_soul("SOULS_UNIQUE_PRIDE01").ok);
    DG_CHECK(runtime.acquire_soul("SOULS_UNIQUE_DAREKA01").ok);
    DG_CHECK(runtime.acquire_soul("SOULS_UNIQUE_DAREKA02").ok);
    DG_CHECK(runtime.collect_soul_at_spot("WallMirror", "SOULS_SPECIAL_SILVER01").ok);
    DG_CHECK(runtime.grant_key_item("KEY_GOLD").granted);
    DG_CHECK(runtime.resolve_fam_room_documents(1).size() >= 1);
    search::RuleHooks hooks;
    hooks.rabbit_has_memo = [](const search::InteractSpotDef&, const search::SearchState&,
                               bool) { return true; };
    runtime.set_rule_hooks(hooks);
    DG_CHECK(runtime.resolve_rabbit("RabbitBarTable").ok);
    runtime.set_rule_hooks({});
    DG_CHECK(runtime.resolve_painting("FamRoomPainting").ok);
    // Imported 3 wins + 1 recorded this session.
    DG_CHECK(runtime.record_level_win().level_win_count == 4);
    DG_CHECK(runtime.perform_bar_drink().bar_drink_count == 1);
    runtime.set_alcohol(3.5, 2.25);
    runtime.set_search_counts(3, 4);
    runtime.set_lock_drink("50");
    runtime.set_reset_glass_location(true);

    // persist() writes through r28 PersistenceService.
    DG_CHECK(runtime.persist());
    const sv::ProfileSave expected = runtime.export_profile();
    dg::persistence::ProfileLoadResult loaded = service.load_profile();
    DG_CHECK(loaded.usable());
    DG_CHECK(loaded.status == sv::LoadStatus::Loaded);
    DG_CHECK(loaded.value == expected);
    DG_CHECK_EQ(loaded.value.last_saved_time, std::string("2026-12-29T00:00:00Z"));

    // Verify save fields explicitly.
    const sv::ProfileSave& saved = loaded.value;
    DG_CHECK_EQ(saved.player_level, 12);
    DG_CHECK_EQ(saved.total_xp, 345);
    DG_CHECK(saved.current_skill_item_ids == std::vector<std::string>({"7", "8"}));
    DG_CHECK(saved.read_tip_ids == std::vector<std::string>({"Memo010"}));
    DG_CHECK(saved.ending_ids_reached_this_run == std::vector<std::string>({"4"}));
    DG_CHECK(saved.pending_next_round_soul_ids ==
             std::vector<std::string>({"SOULS_UNIQUE_HOPE01"}));
    DG_CHECK(saved.seen_skill_ranks == (std::map<std::string, int>{{"1", 2}}));
    DG_CHECK(saved.has_seen_first_play_help);
    DG_CHECK(saved.has_pressed_challenge_button);
    DG_CHECK_EQ(saved.one_night_count, 2);
    DG_CHECK_NEAR(saved.run_alcohol_consumed, 1.5, 1e-12);
    DG_CHECK(saved.has_won_against_fam);
    DG_CHECK(saved.bar_drink_bonus_pending);
    DG_CHECK(saved.fam_in_room);
    // Room was never exited, so the pending morning talk stays set.
    DG_CHECK(saved.fam_room_morning_talk_pending);
    DG_CHECK_EQ(saved.game_level, 1);
    // 3 imported wins + 1 recorded win this session.
    DG_CHECK_EQ(saved.level_win_count, 4);
    // 400 - 3*50 soul coins (Silver is free) + 50 rabbit reward.
    DG_CHECK_EQ(saved.coins, 400 - 150 + 50);
    DG_CHECK(saved.unlocked_drink_ids ==
             std::vector<std::string>({"10", "20", "50"}));
    DG_CHECK(saved.acquired_tip_ids == std::vector<std::string>({"PaintingMemo01"}));
    DG_CHECK(saved.seen_painting_ids == std::vector<std::string>({"FamRoomPainting"}));
    DG_CHECK(saved.owned_key_item_ids ==
             (std::vector<std::string>{"KEY_SILVER", "KEY_GOLD"}));
    DG_CHECK(saved.ever_acquired_key_item_ids ==
             (std::vector<std::string>{"KEY_SILVER", "KEY_GOLD"}));
    DG_CHECK(saved.acquired_soul_counts ==
             (std::map<std::string, int>{{"SOULS_UNIQUE_DAREKA01", 1},
                                         {"SOULS_UNIQUE_DAREKA02", 1},
                                         {"SOULS_SPECIAL_SILVER01", 1},
                                         {"SOULS_UNIQUE_PRIDE01", 1}}));
    DG_CHECK(saved.recent_acquired_soul_ids ==
             (std::vector<std::string>{"SOULS_UNIQUE_PRIDE01",
                                       "SOULS_UNIQUE_DAREKA01",
                                       "SOULS_UNIQUE_DAREKA02",
                                       "SOULS_SPECIAL_SILVER01"}));
    DG_CHECK(saved.each_round_win_counts == (std::map<std::string, int>{{"0", 1}}));
    DG_CHECK(saved.skill_item_ranks ==
             (std::map<std::string, int>{{"1", 2}, {"2", 2}, {"3", 2}}));
    DG_CHECK(saved.search.in_progress);
    DG_CHECK(saved.search.win);
    DG_CHECK_NEAR(saved.search.player_alcohol, 3.5, 1e-12);
    DG_CHECK_NEAR(saved.search.fam_alcohol, 2.25, 1e-12);
    DG_CHECK_EQ(saved.search.remaining_search_count, 3);
    DG_CHECK_EQ(saved.search.max_search_count, 4);
    DG_CHECK_EQ(saved.search.lock_drink, std::string("50"));
    DG_CHECK(saved.search.reset_glass_location);
    // Imported at level 1 / phase 3 / Win: guaranteed Silver01 + 3 draws.
    DG_CHECK_EQ(saved.search.soul_assignments.size(), static_cast<std::size_t>(4));
    DG_CHECK_EQ(saved.search.rabbit_assignments.size(), static_cast<std::size_t>(8));
    DG_CHECK_EQ(saved.search.rabbit_spot_name, std::string("RabbitBarTable"));
    DG_CHECK(saved.search.rabbit_found);
    DG_CHECK(!saved.search.rabbit_assignments[0].face_down);
    DG_CHECK(saved.search.rabbit_assignments[1].face_down);
    DG_CHECK(saved.search.fam_room_documents_read);
    DG_CHECK(saved.search.bar_drink_used);
    DG_CHECK(saved.has_acquired_rabbit_memo);

    // Restore into a new runtime; export/import is stable and reports no repairs.
    sr::SearchRuntime restored;
    const sr::ImportReport restored_report = restored.import_profile(saved);
    DG_CHECK(!restored_report.game_level_clamped);
    DG_CHECK(!restored_report.round_index_clamped);
    DG_CHECK_EQ(restored_report.invalid_drink_tokens, 0);
    DG_CHECK_EQ(restored_report.invalid_ending_tokens, 0);
    DG_CHECK_EQ(restored_report.invalid_skill_rank_keys, 0);
    DG_CHECK_EQ(restored_report.invalid_rabbit_spot_name, 0);
    DG_CHECK_EQ(restored_report.dropped_soul_assignments, 0);
    DG_CHECK_EQ(restored_report.dropped_rabbit_assignments, 0);
    DG_CHECK(!restored_report.soul_assignments_regenerated);
    DG_CHECK(!restored_report.rabbit_assignments_regenerated);
    DG_CHECK(restored.export_profile() == saved);
    DG_CHECK(restored.state().owns_soul("SOULS_UNIQUE_PRIDE01"));
    DG_CHECK(restored.state().owns_key_item("KEY_SILVER"));
    DG_CHECK(restored.state().owns_key_item("KEY_GOLD"));
    DG_CHECK(restored.state().bar_drink_used);
    DG_CHECK(restored.state().has_tip("PaintingMemo01"));
    DG_CHECK(restored.progress().rabbit_found);
    DG_CHECK(restored.progress().fam_room_documents_read);

    // r28 update_profile pattern: external pass-through changes are preserved by
    // export_into(), while adapter-owned fields are refreshed.
    DG_CHECK(service
                 .update_profile([](sv::ProfileSave& profile) {
                     profile.player_level = 42;
                     profile.total_xp = 999;
                     profile.last_saved_time = "2026-12-30T00:00:00Z";
                     profile.read_tip_ids = {"Memo010", "Memo020"};
                     return true;
                 })
                 .ok());
    DG_CHECK(restored.grant_key_item("KEY_GODDESS_FRAGMENT").granted);
    DG_CHECK(service
                 .update_profile([&restored](sv::ProfileSave& profile) {
                     restored.export_into(profile);
                     return true;
                 })
                 .ok());
    dg::persistence::ProfileLoadResult updated = service.load_profile();
    DG_CHECK(updated.usable());
    DG_CHECK_EQ(updated.value.player_level, 42);
    DG_CHECK_EQ(updated.value.total_xp, 999);
    DG_CHECK_EQ(updated.value.last_saved_time, std::string("2026-12-30T00:00:00Z"));
    DG_CHECK(updated.value.read_tip_ids ==
             (std::vector<std::string>{"Memo010", "Memo020"}));
    DG_CHECK(contains_str(updated.value.owned_key_item_ids, "KEY_GODDESS_FRAGMENT"));
    DG_CHECK(contains_str(updated.value.ever_acquired_key_item_ids,
                          "KEY_GODDESS_FRAGMENT"));
    DG_CHECK(contains_str(updated.value.unlocked_drink_ids, "120"));
    DG_CHECK(updated.value.search.rabbit_found);
    DG_CHECK_EQ(updated.value.search.soul_assignments.size(),
                static_cast<std::size_t>(4));
}
#endif

}  // namespace

int main() { return run_gameplay_test_suite("dg_search_runtime"); }
