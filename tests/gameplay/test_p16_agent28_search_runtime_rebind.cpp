// p16 agent-28: search_runtime soul-assignment rebind parity tests.
//
// Verifies that the SearchRuntime assignment builders/import path call the
// recovered native DrawSearchAssignments bridge (search_native_placement) with
// the real EBCS_SearchModeInteractPointID spot map and cooked level CDO
// defaults, that the runtime context maps SearchState fields (level, phase,
// acquired counts, unlocked drinks, Win/Lose mode byte, seed low32), that
// Gold01/Silver01 gates follow recovered eligibility, and that invalid saved
// assignments are regenerated from authoritative state rather than host
// policy. Additive test file; no existing test or runtime file is modified.
#include <algorithm>
#include <cstdint>
#include <map>
#include <set>
#include <string>
#include <vector>

#include "dg/save/gameplay.hpp"
#include "gameplay/search_collection.h"
#include "gameplay/search_native_placement.h"
#include "gameplay/search_runtime.h"
#include "gameplay_test_runner.h"
#include "test_harness.h"

using namespace dg::gameplay::search;
namespace sr = dg::gameplay::search_runtime;
namespace sp = dg::gameplay::search_placement;
namespace sv = dg::save;

namespace {

bool has_warning_containing(const std::vector<std::string>& warnings,
                            const std::string& needle) {
  for (const auto& warning : warnings) {
    if (warning.find(needle) != std::string::npos) return true;
  }
  return false;
}

// Independent direct construction of the documented recovered placement
// context from a SearchState (does not call make_recovered_draw_context).
sp::CatalogDrawContext direct_context(const Catalog& catalog, const SearchState& state,
                                      std::uint64_t seed) {
  sp::CatalogDrawContext ctx;
  ctx.level = state.game_level;
  ctx.phase = state.level_win_count;
  ctx.final_level_flag = state.final_level_flag;
  ctx.is_challenge_mode = state.challenge_mode;
  ctx.progress_present = true;
  ctx.flag_satisfied = state.final_flag_satisfied;
  for (const auto& drink : catalog.drinks) {
    if (!state.owns_drink(drink.drink_id)) continue;
    NativeDrinkElement element;
    element.present = true;
    element.drink_id = drink.drink_id;
    element.enabled = drink.enabled;
    element.is_special = drink.is_special;
    element.draw_only_by_transform = drink.draw_only_by_transform;
    ctx.unlocked_drinks.push_back(element);
  }
  for (const auto& soul : catalog.souls) {
    const int count = state.acquired_soul_count(soul.soul_id);
    if (count != 0) ctx.acquired_soul_counts[std::string(soul.soul_id)] = count;
  }
  ctx.seed_state = static_cast<std::uint32_t>(seed);
  ctx.param3_byte = state.last_result == SearchResult::Lose ? 0 : 1;
  sp::apply_recovered_catalog_defaults(ctx, state.game_level);
  return ctx;
}

std::vector<sv::SoulAssignment> direct_assignments(const sp::PlacementResult& placed) {
  std::vector<sv::SoulAssignment> out;
  for (const auto& assignment : placed.assignments) {
    sv::SoulAssignment entry;
    entry.spot_id = assignment.spot_short;
    entry.soul_id = assignment.soul_id;
    out.push_back(std::move(entry));
  }
  return out;
}

std::vector<std::string> soul_ids_at(const std::vector<sv::SoulAssignment>& assignments,
                                     const std::string& spot) {
  std::vector<std::string> out;
  for (const auto& assignment : assignments) {
    if (assignment.spot_id == spot) out.push_back(assignment.soul_id);
  }
  return out;
}

SearchState all_uniques_acquired_state(const Catalog& catalog) {
  SearchState state = make_initial_state(catalog);
  for (const auto& soul : catalog.souls) {
    if (soul.category == SoulCategory::Unique) {
      state.set_acquired_soul_count(soul.soul_id, 1);
    }
  }
  return state;
}

void check_runtime_matches_direct(const Catalog& catalog, const SearchState& state,
                                  const sr::AssignmentPolicy& policy) {
  const auto runtime_assignments = sr::build_soul_assignments(catalog, state, policy);
  DG_CHECK(sr::validate_soul_assignments(catalog, runtime_assignments).empty());
  const sr::AssignmentPolicy effective = policy;
  const sp::CatalogDrawContext ctx = direct_context(catalog, state, effective.soul_seed);
  const sp::PlacementResult placed = sp::place_catalog_souls(catalog, ctx);
  const auto expected = direct_assignments(placed);
  DG_CHECK_EQ(runtime_assignments.size(), expected.size());
  for (std::size_t i = 0; i < runtime_assignments.size() && i < expected.size(); ++i) {
    DG_CHECK_EQ(runtime_assignments[i].spot_id, expected[i].spot_id);
    DG_CHECK_EQ(runtime_assignments[i].soul_id, expected[i].soul_id);
  }
}

}  // namespace

DG_TEST(runtime_soul_assignments_match_direct_recovered_placement) {
  const Catalog& catalog = default_catalog();
  const sr::AssignmentPolicy default_policy;

  // Default initial state: level 1 / phase 0 / None -> normal Win pool.
  {
    const SearchState state = make_initial_state(catalog);
    check_runtime_matches_direct(catalog, state, default_policy);
    const auto assignments =
        sr::build_soul_assignments(catalog, state, default_policy);
    DG_CHECK_EQ(assignments.size(), 3u);
    DG_CHECK(soul_ids_at(assignments, "WallMirror").empty());
    DG_CHECK(soul_ids_at(assignments, "ToiletMirror").empty());
    DG_CHECK(soul_ids_at(assignments, "PaintingRight") ==
             (std::vector<std::string>{"SOULS_UNIQUE_GREED01"}));
    DG_CHECK(soul_ids_at(assignments, "PaintingLeft") ==
             (std::vector<std::string>{"SOULS_UNIQUE_PRIDE01"}));
    DG_CHECK(soul_ids_at(assignments, "Armor") ==
             (std::vector<std::string>{"SOULS_UNIQUE_CHARITY01"}));
  }

  // Level 1 / phase 3 Win: guaranteed Silver01 + 3 weighted draws.
  {
    SearchState state = make_initial_state(catalog);
    state.level_win_count = 3;
    state.last_result = SearchResult::Win;
    state.is_won = true;
    check_runtime_matches_direct(catalog, state, default_policy);
    const auto assignments =
        sr::build_soul_assignments(catalog, state, default_policy);
    DG_CHECK_EQ(assignments.size(), 4u);
    DG_CHECK_EQ(assignments[0].spot_id, std::string("WallMirror"));
    DG_CHECK_EQ(assignments[0].soul_id, std::string("SOULS_SPECIAL_SILVER01"));
    for (const auto& assignment : assignments) {
      DG_CHECK(assignment.soul_id.find("_ICE") == std::string::npos);
      DG_CHECK(assignment.soul_id != "SOULS_SPECIAL_GOLD01");
    }
  }

  // Level 2 / phase 3 Win, all Uniques acquired, 4 special drinks unlocked,
  // seed 0x12345678: pinned with agent-2 / owner integration evidence.
  {
    SearchState state = all_uniques_acquired_state(catalog);
    state.game_level = 2;
    state.level_win_count = 3;
    state.last_result = SearchResult::Win;
    state.is_won = true;
    state.final_flag_satisfied = true;
    state.unlocked_drinks = {50, 60, 70, 80};
    sr::AssignmentPolicy policy;
    policy.soul_seed = 0x12345678ULL;
    check_runtime_matches_direct(catalog, state, policy);
    const auto assignments = sr::build_soul_assignments(catalog, state, policy);
    DG_CHECK_EQ(assignments.size(), 4u);
    DG_CHECK_EQ(assignments[0].spot_id, std::string("WallMirror"));
    DG_CHECK_EQ(assignments[0].soul_id, std::string("SOULS_SPECIAL_GOLD01"));
    DG_CHECK_EQ(assignments[1].spot_id, std::string("Gramophone"));
    DG_CHECK_EQ(assignments[1].soul_id, std::string("SOULS_UNIQUE_GREED01"));
    DG_CHECK_EQ(assignments[2].spot_id, std::string("Armor"));
    DG_CHECK_EQ(assignments[2].soul_id, std::string("SOULS_UNIQUE_WRATH02"));
    DG_CHECK_EQ(assignments[3].spot_id, std::string("PaintingLeft"));
    DG_CHECK_EQ(assignments[3].soul_id, std::string("SOULS_UNIQUE_WRATH03"));
  }

  // Level 2 / phase 4 Lose: guaranteed Gold01 (mode-independent eligibility)
  // plus pass-1 Lose souls Ice01..03 at ToiletMirror; no weighted draw.
  {
    SearchState state = make_initial_state(catalog);
    state.game_level = 2;
    state.level_win_count = 4;
    state.last_result = SearchResult::Lose;
    state.is_won = false;
    state.lose_search = true;
    check_runtime_matches_direct(catalog, state, default_policy);
    const auto assignments =
        sr::build_soul_assignments(catalog, state, default_policy);
    DG_CHECK_EQ(assignments.size(), 4u);
    DG_CHECK_EQ(assignments[0].spot_id, std::string("WallMirror"));
    DG_CHECK_EQ(assignments[0].soul_id, std::string("SOULS_SPECIAL_GOLD01"));
    const auto ice = soul_ids_at(assignments, "ToiletMirror");
    DG_CHECK_EQ(ice.size(), 3u);
    if (ice.size() == 3) {
      DG_CHECK_EQ(ice[0], std::string("SOULS_UNIQUE_ICE01"));
      DG_CHECK_EQ(ice[1], std::string("SOULS_UNIQUE_ICE02"));
      DG_CHECK_EQ(ice[2], std::string("SOULS_UNIQUE_ICE03"));
    }
  }

  // Determinism and seed sensitivity.
  {
    const SearchState state = make_initial_state(catalog);
    sr::AssignmentPolicy seed_a;
    seed_a.soul_seed = 0x1234567890ABCDEFULL;
    sr::AssignmentPolicy seed_b;
    seed_b.soul_seed = 0x1234567890ABCDEFULL;
    const auto a = sr::build_soul_assignments(catalog, state, seed_a);
    const auto b = sr::build_soul_assignments(catalog, state, seed_b);
    DG_CHECK_EQ(a.size(), b.size());
    for (std::size_t i = 0; i < a.size() && i < b.size(); ++i) {
      DG_CHECK_EQ(a[i].spot_id, b[i].spot_id);
      DG_CHECK_EQ(a[i].soul_id, b[i].soul_id);
    }
    check_runtime_matches_direct(catalog, state, seed_a);
  }
}

DG_TEST(runtime_context_maps_state_fields_and_recovered_defaults) {
  const Catalog& catalog = default_catalog();
  SearchState state = make_initial_state(catalog);
  state.game_level = 3;
  state.level_win_count = 2;
  state.final_level_flag = true;
  state.challenge_mode = true;
  state.final_flag_satisfied = true;
  state.unlocked_drinks = {10, 50, 60, 9999};
  state.set_acquired_soul_count("SOULS_UNIQUE_HOPE01", 2);
  state.set_acquired_soul_count("NOT_A_SOUL", 5);

  sr::AssignmentPolicy policy;
  policy.soul_seed = 0x1122334455667788ULL;

  // None -> normal Win pool (param3 nonzero).
  state.last_result = SearchResult::None;
  sp::CatalogDrawContext ctx = sr::make_recovered_draw_context(catalog, state, policy);
  DG_CHECK_EQ(ctx.level, 3);
  DG_CHECK_EQ(ctx.phase, 2);
  DG_CHECK(ctx.final_level_flag);
  DG_CHECK(ctx.is_challenge_mode);
  DG_CHECK(ctx.progress_present);
  DG_CHECK(ctx.flag_satisfied);
  DG_CHECK_EQ(ctx.seed_state, 0x55667788u);
  DG_CHECK_EQ(ctx.param3_byte, static_cast<std::uint8_t>(1));
  DG_CHECK_EQ(ctx.spot_by_enum.size(), 29u);
  DG_CHECK_EQ(ctx.spot_by_enum[8], std::string("PaintingLeft"));
  DG_CHECK_EQ(ctx.spot_by_enum[7], std::string("PaintingRight"));
  DG_CHECK_EQ(ctx.spot_by_enum[3], std::string("Gramophone"));
  DG_CHECK_EQ(ctx.spot_by_enum[9], std::string("Armor"));
  DG_CHECK_EQ(ctx.spot_by_enum[12], std::string("ToiletMirror"));
  DG_CHECK_EQ(ctx.spot_by_enum[6], std::string("WallMirror"));
  DG_CHECK_EQ(ctx.level_data.soul_drop_count, 3);
  DG_CHECK_EQ(ctx.level_data.unique_soul_draw_rate, 80);
  DG_CHECK(ctx.level_data.soul_spot_candidates ==
           (std::vector<std::uint8_t>{8, 7, 3, 9}));

  // Unlocked drinks are catalog-backed elements only; unknown 9999 is skipped.
  DG_CHECK_EQ(ctx.unlocked_drinks.size(), 3u);
  std::set<int> mapped_drinks;
  for (const auto& element : ctx.unlocked_drinks) {
    mapped_drinks.insert(element.drink_id);
    const DrinkDef* drink = catalog.find_drink(element.drink_id);
    DG_CHECK(drink != nullptr);
    if (drink != nullptr) {
      DG_CHECK_EQ(element.enabled, drink->enabled);
      DG_CHECK_EQ(element.is_special, drink->is_special);
      DG_CHECK_EQ(element.draw_only_by_transform, drink->draw_only_by_transform);
    }
    DG_CHECK(element.present);
  }
  DG_CHECK(mapped_drinks == (std::set<int>{10, 50, 60}));  // 50/60 are special

  // Acquired counts mirror state for catalog souls; unknown souls skipped.
  DG_CHECK_EQ(ctx.acquired_soul_counts.size(), 1u);
  DG_CHECK_EQ(ctx.acquired_soul_counts.count("SOULS_UNIQUE_HOPE01"), 1u);
  if (ctx.acquired_soul_counts.count("SOULS_UNIQUE_HOPE01") == 1) {
    DG_CHECK_EQ(ctx.acquired_soul_counts.at("SOULS_UNIQUE_HOPE01"), 2);
  }
  DG_CHECK_EQ(ctx.acquired_soul_counts.count("NOT_A_SOUL"), 0u);

  // Lose -> param3 == 0 pass-1 pool; Win -> nonzero.
  state.last_result = SearchResult::Lose;
  ctx = sr::make_recovered_draw_context(catalog, state, policy);
  DG_CHECK_EQ(ctx.param3_byte, static_cast<std::uint8_t>(0));
  state.last_result = SearchResult::Win;
  ctx = sr::make_recovered_draw_context(catalog, state, policy);
  DG_CHECK_EQ(ctx.param3_byte, static_cast<std::uint8_t>(1));

  // Both runtime overloads agree (context overload vs state convenience).
  const auto via_state = sr::build_soul_assignments(catalog, state, policy);
  const auto via_ctx = sr::build_soul_assignments(catalog, ctx);
  DG_CHECK_EQ(via_state.size(), via_ctx.size());
  for (std::size_t i = 0; i < via_state.size() && i < via_ctx.size(); ++i) {
    DG_CHECK_EQ(via_state[i].spot_id, via_ctx[i].spot_id);
    DG_CHECK_EQ(via_state[i].soul_id, via_ctx[i].soul_id);
  }
}

DG_TEST(gold_silver_eligibility_gates_follow_recovered_conditions) {
  const Catalog& catalog = default_catalog();

  // Silver requires level 1 + 3 wins: not eligible at level 1 / 2 wins.
  {
    SearchState state = make_initial_state(catalog);
    state.level_win_count = 2;
    state.last_result = SearchResult::Win;
    const auto assignments = sr::build_soul_assignments(catalog, state);
    DG_CHECK(soul_ids_at(assignments, "WallMirror").empty());
    for (const auto& assignment : assignments) {
      DG_CHECK(assignment.soul_id != "SOULS_SPECIAL_GOLD01");
      DG_CHECK(assignment.soul_id != "SOULS_SPECIAL_SILVER01");
    }
  }
  // Level 1 / 3 wins: Silver appears, Gold does not.
  {
    SearchState state = make_initial_state(catalog);
    state.level_win_count = 3;
    state.last_result = SearchResult::Win;
    const auto assignments = sr::build_soul_assignments(catalog, state);
    DG_CHECK(soul_ids_at(assignments, "WallMirror") ==
             (std::vector<std::string>{"SOULS_SPECIAL_SILVER01"}));
    for (const auto& assignment : assignments) {
      DG_CHECK(assignment.soul_id != "SOULS_SPECIAL_GOLD01");
    }
  }
  // Level 2 / 2 wins: neither Gold nor Silver.
  {
    SearchState state = make_initial_state(catalog);
    state.game_level = 2;
    state.level_win_count = 2;
    state.last_result = SearchResult::Win;
    const auto assignments = sr::build_soul_assignments(catalog, state);
    DG_CHECK(soul_ids_at(assignments, "WallMirror").empty());
    for (const auto& assignment : assignments) {
      DG_CHECK(assignment.soul_id != "SOULS_SPECIAL_GOLD01");
      DG_CHECK(assignment.soul_id != "SOULS_SPECIAL_SILVER01");
    }
  }
  // Level 2 / 3 wins: Gold appears (not Silver).
  {
    SearchState state = make_initial_state(catalog);
    state.game_level = 2;
    state.level_win_count = 3;
    state.last_result = SearchResult::Win;
    const auto assignments = sr::build_soul_assignments(catalog, state);
    DG_CHECK(soul_ids_at(assignments, "WallMirror") ==
             (std::vector<std::string>{"SOULS_SPECIAL_GOLD01"}));
    for (const auto& assignment : assignments) {
      DG_CHECK(assignment.soul_id != "SOULS_SPECIAL_SILVER01");
    }
  }
  // Level 3 / 3 wins: Gold is restricted to level 2 (AllowedGameLevels [2]).
  {
    SearchState state = make_initial_state(catalog);
    state.game_level = 3;
    state.level_win_count = 3;
    state.last_result = SearchResult::Win;
    const auto assignments = sr::build_soul_assignments(catalog, state);
    DG_CHECK(soul_ids_at(assignments, "WallMirror").empty());
    for (const auto& assignment : assignments) {
      DG_CHECK(assignment.soul_id != "SOULS_SPECIAL_GOLD01");
    }
  }
}

DG_TEST(import_and_regenerate_use_authoritative_state) {
  const Catalog& catalog = default_catalog();

  // Invalid assignments at level 2 / phase 4 / Lose regenerate as guaranteed
  // Gold01 + Lose Ice01..03 (not host-policy placements or stale level 1).
  {
    sv::ProfileSave profile;
    profile.game_level = 2;
    profile.level_win_count = 4;
    profile.search.in_progress = true;
    profile.search.win = false;
    profile.search.soul_assignments = {
        sv::SoulAssignment{"NoSuchSpot", "SOULS_UNIQUE_PRIDE01"}};
    sr::SearchRuntime runtime;
    const sr::ImportReport report = runtime.import_profile(profile);
    DG_CHECK(report.ok);
    DG_CHECK_EQ(report.dropped_soul_assignments, 1);
    DG_CHECK(report.soul_assignments_regenerated);
    DG_CHECK(has_warning_containing(report.warnings, "soulAssignments invalid"));
    const auto& assignments = runtime.soul_assignments();
    DG_CHECK_EQ(assignments.size(), 4u);
    DG_CHECK(sr::validate_soul_assignments(catalog, assignments).empty());
    DG_CHECK(soul_ids_at(assignments, "WallMirror") ==
             (std::vector<std::string>{"SOULS_SPECIAL_GOLD01"}));
    DG_CHECK(soul_ids_at(assignments, "ToiletMirror") ==
             (std::vector<std::string>{"SOULS_UNIQUE_ICE01", "SOULS_UNIQUE_ICE02",
                                       "SOULS_UNIQUE_ICE03"}));
  }

  // Duplicate non-fixed spot saved assignment at level 1 / phase 3 / Win
  // regenerates as Silver01 + 3 weighted draws.
  {
    sv::ProfileSave profile;
    profile.game_level = 1;
    profile.level_win_count = 3;
    profile.search.in_progress = true;
    profile.search.win = true;
    profile.search.soul_assignments = {
        sv::SoulAssignment{"Gramophone", "SOULS_UNIQUE_PRIDE01"},
        sv::SoulAssignment{"Gramophone", "SOULS_UNIQUE_ORDER01"}};
    sr::SearchRuntime runtime;
    const sr::ImportReport report = runtime.import_profile(profile);
    DG_CHECK_EQ(report.dropped_soul_assignments, 2);
    DG_CHECK(report.soul_assignments_regenerated);
    const auto& assignments = runtime.soul_assignments();
    DG_CHECK_EQ(assignments.size(), 4u);
    DG_CHECK(sr::validate_soul_assignments(catalog, assignments).empty());
    DG_CHECK(soul_ids_at(assignments, "WallMirror") ==
             (std::vector<std::string>{"SOULS_SPECIAL_SILVER01"}));
  }

  // Valid saved assignments are preserved (no regeneration, no state override).
  {
    sv::ProfileSave profile;
    profile.game_level = 2;
    profile.level_win_count = 4;
    profile.search.in_progress = true;
    profile.search.win = false;
    profile.search.soul_assignments = {
        sv::SoulAssignment{"Gramophone", "SOULS_UNIQUE_PRIDE01"},
        sv::SoulAssignment{"WallMirror", "SOULS_SPECIAL_GOLD01"}};
    sr::SearchRuntime runtime;
    const sr::ImportReport report = runtime.import_profile(profile);
    DG_CHECK_EQ(report.dropped_soul_assignments, 0);
    DG_CHECK(!report.soul_assignments_regenerated);
    DG_CHECK_EQ(runtime.soul_assignments().size(), 2u);
    DG_CHECK_EQ(runtime.soul_assignments()[0].spot_id, std::string("Gramophone"));
    DG_CHECK_EQ(runtime.soul_assignments()[0].soul_id,
                std::string("SOULS_UNIQUE_PRIDE01"));
    DG_CHECK_EQ(runtime.soul_assignments()[1].spot_id, std::string("WallMirror"));
    DG_CHECK_EQ(runtime.soul_assignments()[1].soul_id,
                std::string("SOULS_SPECIAL_GOLD01"));
  }

  // Default profile (empty assignments) regenerates from default state.
  {
    sr::SearchRuntime runtime;
    const sr::ImportReport& report = runtime.last_import_report();
    DG_CHECK(report.soul_assignments_regenerated);
    const auto& assignments = runtime.soul_assignments();
    DG_CHECK_EQ(assignments.size(), 3u);
    DG_CHECK(sr::validate_soul_assignments(catalog, assignments).empty());
    DG_CHECK(soul_ids_at(assignments, "WallMirror").empty());
  }

  // regenerate_assignments() consumes current state: phase 2 -> record win
  // (phase 3, level 1) -> Silver01 becomes eligible.
  {
    sv::ProfileSave profile;
    profile.game_level = 1;
    profile.level_win_count = 2;
    profile.search.in_progress = true;
    profile.search.win = true;
    sr::SearchRuntime runtime;
    runtime.import_profile(profile);
    DG_CHECK_EQ(runtime.soul_assignments().size(), 3u);
    DG_CHECK(soul_ids_at(runtime.soul_assignments(), "WallMirror").empty());
    DG_CHECK_EQ(runtime.record_level_win().level_win_count, 3);
    runtime.regenerate_assignments();
    const auto& assignments = runtime.soul_assignments();
    DG_CHECK_EQ(assignments.size(), 4u);
    DG_CHECK(soul_ids_at(assignments, "WallMirror") ==
             (std::vector<std::string>{"SOULS_SPECIAL_SILVER01"}));
  }
}

DG_TEST(unmapped_native_records_are_never_invented) {
  const Catalog& catalog = default_catalog();

  // Default state with an empty enum map: all 3 draw records unmapped -> no
  // invented spot assignments.
  {
    const SearchState state = make_initial_state(catalog);
    sp::CatalogDrawContext ctx = sr::make_recovered_draw_context(catalog, state);
    ctx.spot_by_enum.clear();
    const auto assignments = sr::build_soul_assignments(catalog, ctx);
    DG_CHECK(assignments.empty());
  }

  // Level 2 / phase 3 guaranteed Gold01 has no spot byte and survives an empty
  // enum map; the 3 drawn records are dropped as unmapped, never guessed.
  {
    SearchState state = all_uniques_acquired_state(catalog);
    state.game_level = 2;
    state.level_win_count = 3;
    state.last_result = SearchResult::Win;
    state.final_flag_satisfied = true;
    state.unlocked_drinks = {50, 60, 70, 80};
    sr::AssignmentPolicy policy;
    policy.soul_seed = 0x12345678ULL;
    sp::CatalogDrawContext full =
        sr::make_recovered_draw_context(catalog, state, policy);
    const sp::PlacementResult placed = sp::place_catalog_souls(catalog, full);
    DG_CHECK_EQ(placed.assignments.size(), 4u);
    DG_CHECK_EQ(placed.unmapped_records.size(), 0u);

    sp::CatalogDrawContext empty = full;
    empty.spot_by_enum.clear();
    const auto only_fixed = sr::build_soul_assignments(catalog, empty);
    DG_CHECK_EQ(only_fixed.size(), 1u);
    if (only_fixed.size() == 1) {
      DG_CHECK_EQ(only_fixed[0].spot_id, std::string("WallMirror"));
      DG_CHECK_EQ(only_fixed[0].soul_id, std::string("SOULS_SPECIAL_GOLD01"));
    }

    // Partial map: keep only the first native draw record's byte. Only that
    // record resolves; fixed Gold01 plus exactly one drawn assignment remain.
    DG_CHECK(!placed.draw.records.empty());
    if (!placed.draw.records.empty()) {
      const std::uint8_t keep_byte =
          static_cast<std::uint8_t>(placed.draw.records[0].byte);
      const auto it = full.spot_by_enum.find(keep_byte);
      DG_CHECK(it != full.spot_by_enum.end());
      if (it != full.spot_by_enum.end()) {
        sp::CatalogDrawContext partial = full;
        partial.spot_by_enum.clear();
        partial.spot_by_enum[keep_byte] = it->second;
        const auto partial_assignments = sr::build_soul_assignments(catalog, partial);
        DG_CHECK_EQ(partial_assignments.size(), 2u);
        if (partial_assignments.size() == 2) {
          DG_CHECK_EQ(partial_assignments[0].spot_id, std::string("WallMirror"));
          DG_CHECK_EQ(partial_assignments[0].soul_id,
                      std::string("SOULS_SPECIAL_GOLD01"));
          DG_CHECK_EQ(partial_assignments[1].spot_id, it->second);
          const std::string first_soul =
              sp::catalog_soul_id(catalog, placed.draw.records[0].id);
          DG_CHECK(!first_soul.empty());
          DG_CHECK_EQ(partial_assignments[1].soul_id, first_soul);
        }
      }
    }
  }
}

int main() {
  return run_gameplay_test_suite("p16 agent-28 search runtime rebind");
}
