// p16 owner integration: recovered EBCS_SearchModeInteractPointID -> spot map
// and cooked BCS_GameLevelDataAsset draw defaults consumed by the native
// placement bridge (agent-2 + agent-39).
#include <cstdint>
#include <set>
#include <string>

#include "gameplay/search_collection.h"
#include "gameplay/search_native_placement.h"
#include "gameplay_test_runner.h"
#include "test_harness.h"

using namespace dg::gameplay::search;
using namespace dg::gameplay::search_placement;

namespace {

CatalogDrawContext context_for_level(int level) {
  CatalogDrawContext ctx;
  ctx.level = level;
  ctx.phase = 3;
  ctx.progress_present = true;
  ctx.flag_satisfied = true;
  ctx.seed_state = 0x12345678u;
  ctx.param3_byte = 1;
  // Populate spot_by_enum/level_data from the recovered exe + cooked level
  // data (agent-39), not a synthetic fixture.
  DG_CHECK(apply_recovered_catalog_defaults(ctx, level));
  for (const auto& soul : default_catalog().souls) {
    if (soul.category == SoulCategory::Unique) {
      ctx.acquired_soul_counts[std::string(soul.soul_id)] = 1;
    }
  }
  for (int i = 0; i < 4; ++i) {
    NativeDrinkElement drink;
    drink.drink_id = 100 + i;
    drink.is_special = true;
    drink.enabled = true;
    ctx.unlocked_drinks.push_back(drink);
  }
  return ctx;
}

}  // namespace

DG_TEST(p16_owner_recovered_spot_map_matches_enum_evidence) {
  CatalogDrawContext ctx;
  apply_recovered_spot_map(ctx);
  DG_CHECK_EQ(ctx.spot_by_enum.size(), 29u);
  DG_CHECK_EQ(ctx.spot_by_enum[8], std::string("PaintingLeft"));
  DG_CHECK_EQ(ctx.spot_by_enum[7], std::string("PaintingRight"));
  DG_CHECK_EQ(ctx.spot_by_enum[3], std::string("Gramophone"));
  DG_CHECK_EQ(ctx.spot_by_enum[9], std::string("Armor"));
  DG_CHECK_EQ(ctx.spot_by_enum[12], std::string("ToiletMirror"));
  DG_CHECK_EQ(ctx.spot_by_enum[6], std::string("WallMirror"));
  // Values without placed map actors must never be invented.
  for (std::uint8_t value : {std::uint8_t{0}, std::uint8_t{1}, std::uint8_t{27},
                             std::uint8_t{29}, std::uint8_t{33},
                             std::uint8_t{34}, std::uint8_t{255}}) {
    DG_CHECK(ctx.spot_by_enum.find(value) == ctx.spot_by_enum.end());
  }
  const Catalog& catalog = default_catalog();
  for (const auto& entry : ctx.spot_by_enum) {
    DG_CHECK(catalog.find_spot(entry.second) != nullptr);
  }
}

DG_TEST(p16_owner_recovered_level_draw_data_uses_cdo_defaults) {
  CatalogDrawContext ctx;
  for (int level = 1; level <= 5; ++level) {
    ctx.level_data.soul_drop_count = -1;
    ctx.level_data.unique_soul_draw_rate = -1;
    ctx.level_data.soul_spot_candidates = {1, 2};
    DG_CHECK(apply_recovered_level_draw_data(ctx, level));
    DG_CHECK_EQ(ctx.level_data.soul_drop_count, 3);
    DG_CHECK_EQ(ctx.level_data.unique_soul_draw_rate, 80);
    DG_CHECK(ctx.level_data.soul_spot_candidates ==
             (std::vector<std::uint8_t>{8, 7, 3, 9}));
  }
  // Invalid 1-based indices leave existing data untouched.
  ctx.level_data.soul_drop_count = 7;
  ctx.level_data.unique_soul_draw_rate = 42;
  ctx.level_data.soul_spot_candidates = {4};
  DG_CHECK(!apply_recovered_level_draw_data(ctx, 0));
  DG_CHECK(!apply_recovered_level_draw_data(ctx, 6));
  DG_CHECK_EQ(ctx.level_data.soul_drop_count, 7);
  DG_CHECK_EQ(ctx.level_data.unique_soul_draw_rate, 42);
  DG_CHECK(ctx.level_data.soul_spot_candidates ==
           (std::vector<std::uint8_t>{4}));
}

DG_TEST(p16_owner_recovered_placement_end_to_end) {
  const Catalog& catalog = default_catalog();
  const CatalogDrawContext ctx = context_for_level(2);
  const PlacementResult result = place_catalog_souls(catalog, ctx);
  DG_CHECK_EQ(result.draw.records.size(), 3u);
  DG_CHECK(result.unmapped_records.empty());
  const std::set<std::uint8_t> candidates = {8, 7, 3, 9};
  int fixed = 0;
  int drawn = 0;
  for (const auto& assignment : result.assignments) {
    DG_CHECK(catalog.find_soul(assignment.soul_id) != nullptr);
    if (assignment.fixed_guaranteed) {
      ++fixed;
      continue;
    }
    ++drawn;
    DG_CHECK(candidates.count(static_cast<std::uint8_t>(assignment.spot_byte)) != 0);
    const auto it = ctx.spot_by_enum.find(static_cast<std::uint8_t>(assignment.spot_byte));
    DG_CHECK(it != ctx.spot_by_enum.end());
    if (it != ctx.spot_by_enum.end()) {
      DG_CHECK_EQ(assignment.spot_short, it->second);
      DG_CHECK(catalog.find_spot(assignment.spot_short) != nullptr);
    }
  }
  DG_CHECK_EQ(fixed, 1);
  DG_CHECK_EQ(drawn, 3);
}

int main() {
  return run_gameplay_test_suite(
      "p16 owner recovered search placement integration");
}
