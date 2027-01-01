// p16 agent-2: recovered native search placement bridge (B02 catalog
// placement) tests. Verifies the cooked catalog -> NativeDrawSpot mapping,
// the CDO level draw defaults (3 / 80 / {8,7,3,9}), Win pass-2 weighted pool B
// selection, Lose pass-1 AppearOn=Lose (Ice) selection, eligibility filtering,
// "guaranteed when available" Gold/Silver placement through 0x144e2f600, and
// unmapped record reporting.
#include <algorithm>
#include <cstdint>
#include <set>
#include <string>
#include <vector>

#include "gameplay/search_collection.h"
#include "gameplay/search_native_placement.h"
#include "gameplay_test_runner.h"
#include "test_harness.h"

using namespace dg::gameplay::search;
using namespace dg::gameplay::search_placement;

namespace {

CatalogDrawContext default_context() {
  CatalogDrawContext ctx;
  ctx.level = 2;
  ctx.phase = 3;
  ctx.progress_present = true;
  ctx.flag_satisfied = true;
  ctx.seed_state = 0x12345678u;
  ctx.param3_byte = 1;
  // Test spot enum table; real EBCS_SearchModeInteractPointID numeric values
  // are supplied by the caller (p16_agent39 exe evidence). Bytes and names here
  // are fixtures, not a claim about the shipped enum numbering.
  ctx.spot_by_enum[8] = "Gramophone";
  ctx.spot_by_enum[7] = "GramophoneBox";
  ctx.spot_by_enum[3] = "PaintingRight";
  ctx.spot_by_enum[9] = "PaintingLeft";
  ctx.spot_by_enum[1] = "ToiletMirror";
  ctx.spot_by_enum[2] = "WallMirror";
  // Mark every Unique soul as acquired so RequiredSoulIDs prerequisite chains
  // are satisfied; Unique (category 1) bypasses the owned-count gate. Special
  // Gold01/Silver01 stay unowned (acquired 0) so their normal availability
  // gates (level/win count) decide the guaranteed placement.
  for (const auto& soul : default_catalog().souls) {
    if (soul.category == SoulCategory::Unique) {
      ctx.acquired_soul_counts[std::string(soul.soul_id)] = 1;
    }
  }
  // Four special drinks satisfy RequiredUnlockedSpecialDrinkCount == 4.
  for (int i = 0; i < 4; ++i) {
    NativeDrinkElement drink;
    drink.drink_id = 100 + i;
    drink.is_special = true;
    drink.enabled = true;
    ctx.unlocked_drinks.push_back(drink);
  }
  return ctx;
}

const SoulDef* find_soul(const Catalog& catalog, const std::string& id) {
  return catalog.find_soul(id);
}

void check_win_shape(const Catalog& catalog, const CatalogDrawContext& ctx,
                     const PlacementResult& result, int expected_fixed) {
  std::set<std::uint8_t> candidate_bytes(ctx.level_data.soul_spot_candidates.begin(),
                                          ctx.level_data.soul_spot_candidates.end());
  int fixed = 0;
  int drawn = 0;
  for (const auto& assignment : result.assignments) {
    const auto* soul = find_soul(catalog, assignment.soul_id);
    DG_CHECK(soul != nullptr);
    if (assignment.fixed_guaranteed) {
      ++fixed;
      DG_CHECK(assignment.spot_byte == 0);
      DG_CHECK(soul != nullptr && soul->fixed_spots.size() == 1);
      DG_CHECK(soul != nullptr && assignment.spot_short == soul->fixed_spots.front());
      continue;
    }
    ++drawn;
    DG_CHECK(soul != nullptr && soul->draw_weight > 0);
    DG_CHECK(soul != nullptr && soul->category == SoulCategory::Unique);
    DG_CHECK(candidate_bytes.count(static_cast<std::uint8_t>(assignment.spot_byte)) != 0);
    const auto it = ctx.spot_by_enum.find(static_cast<std::uint8_t>(assignment.spot_byte));
    DG_CHECK(it != ctx.spot_by_enum.end());
    if (it != ctx.spot_by_enum.end()) DG_CHECK(assignment.spot_short == it->second);
    DG_CHECK(catalog.find_spot(assignment.spot_short) != nullptr);
  }
  DG_CHECK_EQ(fixed, expected_fixed);
  DG_CHECK_EQ(drawn, static_cast<int>(result.draw.records.size()));
  DG_CHECK(result.unmapped_records.empty());
}

}  // namespace

DG_TEST(p16_agent2_catalog_mapping_matches_cooked_draw_data) {
  const Catalog& catalog = default_catalog();
  const CatalogDrawContext ctx = default_context();
  const std::vector<NativeDrawSpot> spots = build_native_spots(catalog, ctx);
  DG_CHECK_EQ(spots.size(), catalog.souls.size());

  int weighted = 0;
  int weighted_category_one = 0;
  int fixed_guaranteed_no_appear = 0;
  int explicit_appear_on = 0;
  int fixed_lose_pass1 = 0;
  std::set<std::uint64_t> series_keys;
  for (std::size_t i = 0; i < catalog.souls.size(); ++i) {
    const SoulDef& soul = catalog.souls[i];
    const NativeDrawSpot& spot = spots[i];
    DG_CHECK_EQ(spot.id, static_cast<std::uint64_t>(i) + 1);
    DG_CHECK_EQ(spot.weight, soul.draw_weight);
    DG_CHECK_EQ(spot.enabled, soul.enabled);
    if (soul.draw_weight > 0) {
      ++weighted;
      if (spot.category == 1) ++weighted_category_one;
      DG_CHECK_EQ(spot.weight, soul.draw_weight);
      if (!soul.draw_series_id.empty()) {
        DG_CHECK(spot.group_key != 0);
        series_keys.insert(spot.group_key);
      }
      DG_CHECK(spot.appear_on.empty());
      DG_CHECK_EQ(spot.appearon_flag, 0);
      DG_CHECK_EQ(spot.mode, 0);
    }
    DG_CHECK_EQ(spot.category, soul.category == SoulCategory::Unique ? 1 : 0);
    const bool fixed = !soul.fixed_spots.empty();
    if (fixed && soul.appear_on.empty()) ++fixed_guaranteed_no_appear;
    if (!soul.appear_on.empty()) {
      ++explicit_appear_on;
      DG_CHECK_EQ(soul.appear_on, std::string("Lose"));
      DG_CHECK_EQ(spot.mode, 1);
      DG_CHECK_EQ(spot.appearon_flag, 1);
      DG_CHECK_EQ(spot.appear_on.size(), 1u);
      // ToiletMirror enum byte is 1 in this test's spot table.
      DG_CHECK(!spot.appear_on.empty() && spot.appear_on.front() == 1);
    } else {
      DG_CHECK_EQ(spot.mode, 0);
      DG_CHECK_EQ(spot.appearon_flag, 0);
      DG_CHECK(spot.appear_on.empty());
    }
    if (fixed && soul.appear_on == "Lose") ++fixed_lose_pass1;
    // Eligibility fields from AppearCondition.
    const SoulConditionDef& cond = soul.appear_condition;
    DG_CHECK_EQ(spot.min_level, cond.min_game_level);
    DG_CHECK(spot.stage_list == cond.allowed_game_levels);
    DG_CHECK_EQ(spot.min_phase, cond.required_level_win_count);
    DG_CHECK_EQ(spot.required_unlocked_special_drink_count,
                cond.required_unlocked_special_drink_count);
    DG_CHECK_EQ(spot.grant_key_items_num,
                static_cast<int>(soul.acquire_effect.grant_key_items.size()));
    DG_CHECK_EQ(spot.required_tip_id, cond.required_tip_id.empty() ? 0u : 1u);
    DG_CHECK_EQ(spot.required_flag, !cond.required_tip_id.empty());
    // RequiredSoulIDs resolve through the same native id table.
    DG_CHECK_EQ(spot.required_soul_ids.size(), cond.required_soul_ids.size());
    for (const auto required : cond.required_soul_ids) {
      const std::uint64_t id = native_soul_id(catalog, required);
      DG_CHECK(id != 0);
      DG_CHECK(std::find(spot.required_soul_ids.begin(), spot.required_soul_ids.end(),
                         id) != spot.required_soul_ids.end());
    }
    const auto acquired = ctx.acquired_soul_counts.find(std::string(soul.soul_id));
    DG_CHECK_EQ(spot.acquired_count,
                acquired == ctx.acquired_soul_counts.end() ? 0 : acquired->second);
  }
  // Cooked souls.json: 38 draw-weighted souls, all Unique; 9 DrawSeriesID
  // groups (Virtue/Dareka + 7 sins); 2 guaranteed fixed without AppearOn
  // (Gold01/Silver01); 3 explicit AppearOn=Lose fixed (Ice01..03).
  DG_CHECK_EQ(weighted, 38);
  DG_CHECK_EQ(weighted_category_one, 38);
  DG_CHECK_EQ(static_cast<int>(series_keys.size()), 9);
  DG_CHECK_EQ(fixed_guaranteed_no_appear, 2);
  DG_CHECK_EQ(explicit_appear_on, 3);
  DG_CHECK_EQ(fixed_lose_pass1, 3);

  DG_CHECK(native_soul_id(catalog, "SOULS_UNIQUE_ICE01") != 0);
  DG_CHECK_EQ(catalog_soul_id(catalog, native_soul_id(catalog, "SOULS_UNIQUE_ENVY04")),
              std::string("SOULS_UNIQUE_ENVY04"));
  DG_CHECK_EQ(catalog_soul_id(catalog, native_soul_id(catalog, "SOULS_UNIQUE_ICE01")),
              std::string("SOULS_UNIQUE_ICE01"));
  DG_CHECK_EQ(native_soul_id(catalog, "NO_SUCH_SOUL"), 0u);
  DG_CHECK_EQ(catalog_soul_id(catalog, 0), std::string());
  DG_CHECK_EQ(catalog_soul_id(catalog, catalog.souls.size() + 1), std::string());
}

DG_TEST(p16_agent2_win_draw_uses_recovered_pool_b_level_data) {
  const Catalog& catalog = default_catalog();
  const CatalogDrawContext ctx = default_context();
  const PlacementResult result = place_catalog_souls(catalog, ctx);
  // LevelDrawData defaults: 3 / 80 / {8,7,3,9} -> 3 drawn records; at level 2
  // phase 3 only Gold01 is guaranteed-available (Silver01 is level 1 only).
  DG_CHECK_EQ(result.draw.records.size(), 3u);
  DG_CHECK_EQ(result.assignments.size(), 4u);  // 1 fixed + 3 drawn
  check_win_shape(catalog, ctx, result, 1);
  // Pinned recovered outcome for seed 0x12345678 at level 2 phase 3: the
  // forward Fisher-Yates over [8,7,3,9] yields [3,9,8,7] and the three
  // weighted pool-B picks end at LCG state 3786476363.
  DG_CHECK_EQ(result.draw.final_state, 3786476363u);
  DG_CHECK_EQ(result.draw.records[0].byte, 3u);
  DG_CHECK_EQ(result.draw.records[1].byte, 9u);
  DG_CHECK_EQ(result.draw.records[2].byte, 8u);
  DG_CHECK_EQ(catalog_soul_id(catalog, result.draw.records[0].id),
              std::string("SOULS_UNIQUE_GREED01"));
  DG_CHECK_EQ(catalog_soul_id(catalog, result.draw.records[1].id),
              std::string("SOULS_UNIQUE_WRATH02"));
  DG_CHECK_EQ(catalog_soul_id(catalog, result.draw.records[2].id),
              std::string("SOULS_UNIQUE_WRATH03"));
  DG_CHECK_EQ(result.assignments[1].spot_short, std::string("PaintingRight"));
  DG_CHECK_EQ(result.assignments[2].spot_short, std::string("PaintingLeft"));
  DG_CHECK_EQ(result.assignments[3].spot_short, std::string("Gramophone"));
  // Replay equals direct native call on the constructed input.
  const NativeDrawInput input = build_native_draw_input(catalog, ctx);
  const NativeDrawOutput direct = native_draw_search_assignments(input);
  DG_CHECK_EQ(direct.records.size(), result.draw.records.size());
  for (std::size_t i = 0; i < direct.records.size() && i < result.draw.records.size(); ++i) {
    DG_CHECK_EQ(result.draw.records[i].byte, direct.records[i].byte);
    DG_CHECK_EQ(result.draw.records[i].id, direct.records[i].id);
  }
  DG_CHECK_EQ(result.draw.final_state, direct.final_state);

  // Deterministic replay and seed sensitivity.
  const PlacementResult again = place_catalog_souls(catalog, ctx);
  DG_CHECK_EQ(again.draw.final_state, result.draw.final_state);
  DG_CHECK_EQ(again.assignments.size(), result.assignments.size());
  for (std::size_t i = 0; i < again.assignments.size() && i < result.assignments.size(); ++i) {
    DG_CHECK_EQ(again.assignments[i].spot_byte, result.assignments[i].spot_byte);
    DG_CHECK_EQ(again.assignments[i].soul_id, result.assignments[i].soul_id);
  }
  CatalogDrawContext other = ctx;
  other.seed_state ^= 0x9E3779B9u;
  const PlacementResult different = place_catalog_souls(catalog, other);
  bool differs = different.assignments.size() != result.assignments.size();
  if (!differs) {
    for (std::size_t i = 0; i < different.assignments.size(); ++i) {
      if (different.assignments[i].soul_id != result.assignments[i].soul_id ||
          different.assignments[i].spot_byte != result.assignments[i].spot_byte) {
        differs = true;
      }
    }
  }
  DG_CHECK(differs);

  for (const auto& rec : result.draw.records) {
    DG_CHECK(rec.id >= 1 && rec.id <= catalog.souls.size());
    const SoulDef& soul = catalog.souls[static_cast<std::size_t>(rec.id - 1)];
    DG_CHECK(soul.draw_weight > 0);
    DG_CHECK(soul.fixed_spots.empty());
    DG_CHECK(soul.appear_on.empty());
  }
  // Lose-only Ice souls never appear in a Win draw.
  for (const auto& assignment : result.assignments) {
    DG_CHECK(assignment.soul_id.find("_ICE") == std::string::npos);
  }
  // Fixed guaranteed assignment: Gold01 at WallMirror.
  DG_CHECK(result.assignments[0].fixed_guaranteed);
  DG_CHECK_EQ(result.assignments[0].soul_id, std::string("SOULS_SPECIAL_GOLD01"));
  DG_CHECK_EQ(result.assignments[0].spot_short, std::string("WallMirror"));
}

DG_TEST(p16_agent2_guaranteed_fixed_spots_respect_availability) {
  const Catalog& catalog = default_catalog();
  auto fixed_souls = [&](const CatalogDrawContext& ctx) {
    const PlacementResult result = place_catalog_souls(catalog, ctx);
    std::vector<std::string> out;
    for (const auto& assignment : result.assignments) {
      if (assignment.fixed_guaranteed) out.push_back(assignment.soul_id);
    }
    return out;
  };

  // Level 1 phase 3: Silver01 (AllowedGameLevels {1}, RequiredLevelWinCount 3)
  // is available; Gold01 (MinGameLevel 2) is not.
  CatalogDrawContext level1 = default_context();
  level1.level = 1;
  const std::vector<std::string> silver = fixed_souls(level1);
  DG_CHECK_EQ(silver.size(), 1u);
  if (!silver.empty()) DG_CHECK_EQ(silver[0], std::string("SOULS_SPECIAL_SILVER01"));

  // Level 2 phase 3: Gold01 available; Silver01 not (allowed level 1 only).
  CatalogDrawContext level2 = default_context();
  const std::vector<std::string> gold = fixed_souls(level2);
  DG_CHECK_EQ(gold.size(), 1u);
  if (!gold.empty()) DG_CHECK_EQ(gold[0], std::string("SOULS_SPECIAL_GOLD01"));

  // Level 2 phase 2: RequiredLevelWinCount 3 not yet reached -> neither.
  CatalogDrawContext early = default_context();
  early.phase = 2;
  DG_CHECK_EQ(fixed_souls(early).size(), 0u);

  // Already-owned Special soul is denied by the owned-count gate (0x144e2f600
  // only category 1 == Unique bypasses it).
  CatalogDrawContext owned = default_context();
  owned.acquired_soul_counts["SOULS_SPECIAL_GOLD01"] = 1;
  DG_CHECK_EQ(fixed_souls(owned).size(), 0u);
}

DG_TEST(p16_agent2_lose_result_picks_appearon_lose_souls_only) {
  const Catalog& catalog = default_catalog();
  CatalogDrawContext ctx = default_context();
  ctx.param3_byte = 0;  // Lose result: pass 1 only.
  const PlacementResult result = place_catalog_souls(catalog, ctx);
  // Three explicit AppearOn=Lose souls (Ice01..03), each a single fixed byte
  // (ToiletMirror enum 1) so no LCG step is consumed in pass 1.
  DG_CHECK_EQ(result.draw.records.size(), 3u);
  DG_CHECK_EQ(result.draw.final_state, ctx.seed_state);
  DG_CHECK_EQ(result.assignments.size(), 4u);  // 1 fixed (Gold) + 3 Ice
  DG_CHECK_EQ(catalog_soul_id(catalog, result.draw.records[0].id),
              std::string("SOULS_UNIQUE_ICE01"));
  DG_CHECK_EQ(catalog_soul_id(catalog, result.draw.records[1].id),
              std::string("SOULS_UNIQUE_ICE02"));
  DG_CHECK_EQ(catalog_soul_id(catalog, result.draw.records[2].id),
              std::string("SOULS_UNIQUE_ICE03"));
  DG_CHECK_EQ(result.draw.records[0].byte, 1u);
  DG_CHECK_EQ(result.draw.records[1].byte, 1u);
  DG_CHECK_EQ(result.draw.records[2].byte, 1u);
  DG_CHECK(result.unmapped_records.empty());
  int ice = 0;
  for (const auto& assignment : result.assignments) {
    if (assignment.fixed_guaranteed) continue;
    ++ice;
    DG_CHECK_EQ(assignment.spot_byte, 1u);
    DG_CHECK_EQ(assignment.spot_short, std::string("ToiletMirror"));
    DG_CHECK(assignment.soul_id == "SOULS_UNIQUE_ICE01" ||
             assignment.soul_id == "SOULS_UNIQUE_ICE02" ||
             assignment.soul_id == "SOULS_UNIQUE_ICE03");
  }
  DG_CHECK_EQ(ice, 3);
  // A Win result never emits pass-1 Lose records (Ice absent).
  ctx.param3_byte = 1;
  const PlacementResult win = place_catalog_souls(catalog, ctx);
  for (const auto& rec : win.draw.records) {
    const std::string id = catalog_soul_id(catalog, rec.id);
    DG_CHECK(id.find("_ICE") == std::string::npos);
  }
}

DG_TEST(p16_agent2_eligibility_filters_weighted_souls) {
  const Catalog& catalog = default_catalog();
  CatalogDrawContext ctx = default_context();
  // Envy02 requires SOULS_UNIQUE_ENVY01 (RequiredSoulIDs).
  const SoulDef* envy02 = find_soul(catalog, "SOULS_UNIQUE_ENVY02");
  const SoulDef* envy01 = find_soul(catalog, "SOULS_UNIQUE_ENVY01");
  DG_CHECK(envy02 != nullptr && envy01 != nullptr);
  // Without the prerequisite acquired, Envy02 must never be drawn.
  ctx.acquired_soul_counts.clear();
  ctx.acquired_soul_counts["SOULS_UNIQUE_ENVY01"] = 0;
  bool saw_env2 = false;
  bool saw_env1 = false;
  for (std::uint32_t seed = 1; seed <= 60; ++seed) {
    ctx.seed_state = seed * 2654435761u;
    const PlacementResult result = place_catalog_souls(catalog, ctx);
    for (const auto& assignment : result.assignments) {
      if (!assignment.fixed_guaranteed && assignment.soul_id == "SOULS_UNIQUE_ENVY02") {
        saw_env2 = true;
      }
      if (!assignment.fixed_guaranteed && assignment.soul_id == "SOULS_UNIQUE_ENVY01") {
        saw_env1 = true;
      }
    }
  }
  DG_CHECK(!saw_env2);
  DG_CHECK(saw_env1);  // control: Envy01 is eligible (no prerequisite, level ok)

  // With Envy01 acquired, Envy02 becomes eligible and appears.
  ctx.acquired_soul_counts["SOULS_UNIQUE_ENVY01"] = 1;
  bool saw_env2_after = false;
  for (std::uint32_t seed = 1; seed <= 60 && !saw_env2_after; ++seed) {
    ctx.seed_state = seed * 2654435761u;
    const PlacementResult result = place_catalog_souls(catalog, ctx);
    for (const auto& assignment : result.assignments) {
      if (!assignment.fixed_guaranteed && assignment.soul_id == "SOULS_UNIQUE_ENVY02") {
        saw_env2_after = true;
      }
    }
  }
  DG_CHECK(saw_env2_after);

  // MinGameLevel gate: at level 2, Virtue/Justice/Prudence souls with
  // MinGameLevel >= 4 never appear even with all prerequisites acquired.
  const SoulDef* order01 = find_soul(catalog, "SOULS_UNIQUE_ORDER01");
  DG_CHECK(order01 != nullptr && order01->appear_condition.min_game_level > 2);
  bool saw_order = false;
  for (std::uint32_t seed = 1; seed <= 60; ++seed) {
    CatalogDrawContext all_unique = default_context();
    all_unique.seed_state = seed * 2654435761u;
    const PlacementResult result = place_catalog_souls(catalog, all_unique);
    for (const auto& assignment : result.assignments) {
      if (!assignment.fixed_guaranteed && assignment.soul_id == "SOULS_UNIQUE_ORDER01") {
        saw_order = true;
      }
    }
  }
  DG_CHECK(!saw_order);

  // Disabled souls are rejected by 0x144e2f600.
  CatalogDrawContext all_env = default_context();
  all_env.acquired_soul_counts["SOULS_UNIQUE_ENVY02"] = 1;
  all_env.acquired_soul_counts["SOULS_UNIQUE_ENVY03"] = 1;
  bool saw_env4_enabled = false;
  for (std::uint32_t seed = 1; seed <= 60 && !saw_env4_enabled; ++seed) {
    all_env.seed_state = seed * 2654435761u;
    const PlacementResult result = place_catalog_souls(catalog, all_env);
    for (const auto& assignment : result.assignments) {
      if (!assignment.fixed_guaranteed && assignment.soul_id == "SOULS_UNIQUE_ENVY04") {
        saw_env4_enabled = true;
      }
    }
  }
  DG_CHECK(saw_env4_enabled);
  Catalog altered = catalog;
  for (auto& soul : altered.souls) {
    if (soul.soul_id == "SOULS_UNIQUE_ENVY04") soul.enabled = false;
  }
  bool saw_disabled = false;
  for (std::uint32_t seed = 1; seed <= 60; ++seed) {
    all_env.seed_state = seed * 2654435761u;
    const PlacementResult result = place_catalog_souls(altered, all_env);
    for (const auto& assignment : result.assignments) {
      if (!assignment.fixed_guaranteed && assignment.soul_id == "SOULS_UNIQUE_ENVY04") {
        saw_disabled = true;
      }
    }
  }
  DG_CHECK(!saw_disabled);
}

DG_TEST(p16_agent2_limit_cap_and_unmapped_records) {
  const Catalog& catalog = default_catalog();
  CatalogDrawContext ctx = default_context();
  ctx.level_data.soul_drop_count = 1;
  PlacementResult one = place_catalog_souls(catalog, ctx);
  DG_CHECK_EQ(one.draw.records.size(), 1u);
  DG_CHECK_EQ(one.assignments.size(), 2u);  // 1 fixed + 1 drawn
  check_win_shape(catalog, ctx, one, 1);

  ctx.level_data.soul_drop_count = 0;
  PlacementResult none = place_catalog_souls(catalog, ctx);
  DG_CHECK_EQ(none.draw.records.size(), 0u);
  DG_CHECK_EQ(none.assignments.size(), 1u);  // fixed guaranteed only
  // Native pass 2 still runs the Fisher-Yates shuffle over level bytes before
  // honoring limit 0, so candidate bytes consume LCG steps.
  // With no candidate bytes, nothing is shuffled and the state is untouched.
  ctx.level_data.soul_spot_candidates.clear();
  PlacementResult empty_bytes = place_catalog_souls(catalog, ctx);
  DG_CHECK_EQ(empty_bytes.draw.records.size(), 0u);
  DG_CHECK_EQ(empty_bytes.draw.final_state, ctx.seed_state);

  ctx.level_data.soul_spot_candidates = {8, 7, 3, 9};
  ctx.level_data.soul_drop_count = 3;
  ctx.level_data.unique_soul_draw_rate = 0;
  PlacementResult cap_zero = place_catalog_souls(catalog, ctx);
  // Pool A is empty in shipped data (no non-Unique weighted souls), so pool B
  // is still drawn when the A/B roll fails.
  DG_CHECK_EQ(cap_zero.draw.records.size(), 3u);
  check_win_shape(catalog, ctx, cap_zero, 1);

  // Missing enum mapping reports records, never invents spot names.
  CatalogDrawContext unmapped = default_context();
  unmapped.spot_by_enum.clear();
  const PlacementResult miss = place_catalog_souls(catalog, unmapped);
  DG_CHECK_EQ(miss.draw.records.size(), 3u);
  DG_CHECK_EQ(miss.unmapped_records.size(), 3u);
  DG_CHECK_EQ(miss.assignments.size(), 1u);  // fixed guaranteed unaffected
  DG_CHECK_EQ(miss.unmapped_records[0].byte, miss.draw.records[0].byte);
  DG_CHECK_EQ(miss.unmapped_records[0].id, miss.draw.records[0].id);
}

int main() { return run_gameplay_test_suite("p16 agent-2 native search placement"); }
