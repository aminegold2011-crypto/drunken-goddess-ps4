// Drunken Goddess Reflux PS4 port - recovered native search placement bridge.
// See search_native_placement.h for the evidence-backed field mapping.

#include "gameplay/search_native_placement.h"

#include "gameplay/p16_agent39_level_data.h"

#include <algorithm>

namespace dg::gameplay::search_placement {
namespace {

std::uint64_t fnv1a64(std::string_view text) {
  std::uint64_t hash = 1469598103934665603ULL;
  for (const char c : text) {
    hash ^= static_cast<unsigned char>(c);
    hash *= 1099511628211ULL;
  }
  return hash;
}

int find_soul_index(const search::Catalog& catalog, std::string_view soul_id) {
  for (std::size_t i = 0; i < catalog.souls.size(); ++i) {
    if (catalog.souls[i].soul_id == soul_id) return static_cast<int>(i);
  }
  return -1;
}

std::uint8_t find_spot_byte(const CatalogDrawContext& ctx, std::string_view spot_short) {
  for (const auto& entry : ctx.spot_by_enum) {
    if (entry.second == spot_short) return entry.first;
  }
  return 0;
}

bool is_unique(const search::SoulDef& soul) {
  return soul.category == search::SoulCategory::Unique;
}

// Runs the recovered eligibility predicate 0x144e2f600 for one native spot
// using the same context that DrawSearchAssignments supplies (p06 U04).
search::NativeEligibilityOutcome eligibility_for_spot(const NativeDrawSpot& spot,
                                                     const NativeDrawInput& input) {
  search::NativeEligibilityObject object;
  object.enabled = spot.enabled;
  object.category = spot.category;
  object.min_level = spot.min_level;
  object.stage_list = spot.stage_list;
  object.min_phase = spot.min_phase;
  object.required_soul_ids = spot.required_soul_ids;
  object.required_flag = spot.required_flag;
  object.required_tip_id = spot.required_tip_id;
  object.final_gate = spot.final_gate;
  object.grant_key_items_num = spot.grant_key_items_num;
  object.challenge_gate = spot.challenge_gate;
  object.required_unlocked_special_drink_count =
      spot.required_unlocked_special_drink_count;

  search::NativeEligibilityInput elig;
  elig.level = input.level;
  elig.phase = input.phase;
  elig.final_level_flag = input.final_level_flag;
  elig.flag_satisfied = input.flag_satisfied;
  elig.acquired_value = spot.acquired_count;
  elig.required_soul_counts = input.acquired_soul_counts;
  elig.progress_present = input.progress_present;
  elig.is_challenge_mode = input.is_challenge_mode;
  elig.unlocked_drinks = input.unlocked_drinks;
  return search::native_soul_eligibility(object, elig);
}

}  // namespace

void apply_recovered_spot_map(CatalogDrawContext& ctx) {
  ctx.spot_by_enum.clear();
  for (const auto& info : search::p16_agent39::interact_point_ids()) {
    if (info.value < 0 || info.value > 255) continue;
    if (info.spot_short == nullptr) continue;
    ctx.spot_by_enum[static_cast<std::uint8_t>(info.value)] = info.spot_short;
  }
}

bool apply_recovered_level_draw_data(CatalogDrawContext& ctx,
                                     int one_based_level) {
  const auto* level =
      search::p16_agent39::find_cooked_level_draw_data(one_based_level);
  if (level == nullptr) return false;
  ctx.level_data.soul_drop_count = level->soul_drop_count;
  ctx.level_data.unique_soul_draw_rate = level->unique_soul_draw_rate;
  ctx.level_data.soul_spot_candidates = level->soul_spot_candidates;
  return true;
}

bool apply_recovered_catalog_defaults(CatalogDrawContext& ctx,
                                      int one_based_level) {
  apply_recovered_spot_map(ctx);
  return apply_recovered_level_draw_data(ctx, one_based_level);
}

std::uint64_t native_soul_id(const search::Catalog& catalog, std::string_view soul_id) {
  const int index = find_soul_index(catalog, soul_id);
  return index < 0 ? 0 : static_cast<std::uint64_t>(index) + 1;
}

std::string catalog_soul_id(const search::Catalog& catalog, std::uint64_t id) {
  if (id == 0 || id > catalog.souls.size()) return std::string();
  return std::string(catalog.souls[static_cast<std::size_t>(id - 1)].soul_id);
}

std::vector<NativeDrawSpot> build_native_spots(const search::Catalog& catalog,
                                               const CatalogDrawContext& ctx) {
  std::vector<NativeDrawSpot> spots;
  spots.reserve(catalog.souls.size());
  for (std::size_t index = 0; index < catalog.souls.size(); ++index) {
    const search::SoulDef& soul = catalog.souls[index];
    NativeDrawSpot spot;
    spot.id = static_cast<std::uint64_t>(index) + 1;
    spot.enabled = soul.enabled;
    spot.weight = soul.draw_weight;
    // Native object byte +0x3c is EBCS_SoulCategory: only exact value 1
    // (Unique) bypasses the owned-count gate; every other category maps to 0
    // (no non-Unique cooked soul carries DrawWeight).
    spot.category = is_unique(soul) ? 1 : 0;
    // DrawSeriesID maps onto the native pool-A group key (obj+0xf8); only
    // equality is compared, so a nonzero FNV-1a 64 surrogate preserves the
    // group partition. Pool B ignores group_key.
    spot.group_key = soul.draw_series_id.empty() ? 0 : fnv1a64(soul.draw_series_id);
    // Mode byte +0x100 / AppearOn (+0x140 flag, +0x148 list): omitted AppearOn
    // enters the pass-2 win pool (mode 0, flag 0). The only explicit value in
    // cooked soul assets is Lose (Ice01..03) -> mode 1, flag 1, appear_on
    // bytes resolved from FixedSpotCandidates via ctx.spot_by_enum.
    if (soul.appear_on == "Lose") {
      spot.mode = 1;
      spot.appearon_flag = 1;
      for (const auto fixed : soul.fixed_spots) {
        const std::uint8_t byte = find_spot_byte(ctx, fixed);
        if (byte == 0) continue;
        if (std::find(spot.appear_on.begin(), spot.appear_on.end(), byte) ==
            spot.appear_on.end()) {
          spot.appear_on.push_back(byte);
        }
      }
    } else {
      spot.mode = 0;
    }
    // Eligibility predicate 0x144e2f600 fields (p06 U04 / agent-46 C02).
    const search::SoulConditionDef& condition = soul.appear_condition;
    spot.min_level = condition.min_game_level;
    spot.stage_list = condition.allowed_game_levels;
    // soul+0x120 is RequiredLevelWinCount (p06 field name "min_phase").
    spot.min_phase = condition.required_level_win_count;
    if (condition.min_phase > spot.min_phase) spot.min_phase = condition.min_phase;
    spot.required_unlocked_special_drink_count =
        condition.required_unlocked_special_drink_count;
    if (!condition.required_tip_id.empty()) {
      spot.required_tip_id = 1;      // nonzero FName marker (only != 0 is tested)
      spot.required_flag = true;     // legacy p06 bool alias
    }
    if (condition.required_flag) spot.required_flag = true;
    spot.grant_key_items_num =
        static_cast<int>(soul.acquire_effect.grant_key_items.size());
    if (spot.grant_key_items_num == 0 && condition.final_level_gate) {
      spot.grant_key_items_num = 1;
    }
    spot.final_gate = spot.grant_key_items_num != 0;
    for (const auto required : condition.required_soul_ids) {
      const std::uint64_t required_id = native_soul_id(catalog, required);
      if (required_id != 0) spot.required_soul_ids.push_back(required_id);
    }
    const auto acquired = ctx.acquired_soul_counts.find(std::string(soul.soul_id));
    spot.acquired_count =
        acquired == ctx.acquired_soul_counts.end() ? 0 : acquired->second;
    spots.push_back(std::move(spot));
  }
  return spots;
}

NativeDrawInput build_native_draw_input(const search::Catalog& catalog,
                                        const CatalogDrawContext& ctx) {
  NativeDrawInput input;
  input.seed_state = ctx.seed_state;
  input.param3_byte = ctx.param3_byte;
  input.level = ctx.level;
  input.phase = ctx.phase;
  input.final_level_flag = ctx.final_level_flag;
  input.flag_satisfied = ctx.flag_satisfied;
  input.progress_present = ctx.progress_present;
  input.is_challenge_mode = ctx.is_challenge_mode;
  input.unlocked_drinks = ctx.unlocked_drinks;
  input.level_data.bytes = ctx.level_data.soul_spot_candidates;
  input.level_data.limit = ctx.level_data.soul_drop_count;
  input.level_data.weight_cap = ctx.level_data.unique_soul_draw_rate;
  input.spots = build_native_spots(catalog, ctx);
  // Native acquired-count map is keyed by native soul id.
  for (const auto& entry : ctx.acquired_soul_counts) {
    const std::uint64_t id = native_soul_id(catalog, entry.first);
    if (id != 0) input.acquired_soul_counts[id] = entry.second;
  }
  return input;
}

PlacementResult place_catalog_souls(const search::Catalog& catalog,
                                    const CatalogDrawContext& ctx) {
  PlacementResult result;
  const NativeDrawInput input = build_native_draw_input(catalog, ctx);
  result.native_spots = input.spots;

  // 1. Guaranteed fixed-spot souls without explicit AppearOn (Gold01 /
  //    Silver01) are placed directly at their fixed spot only when the
  //    recovered availability predicate accepts them; no draw RNG consumed.
  for (std::size_t index = 0; index < catalog.souls.size(); ++index) {
    const search::SoulDef& soul = catalog.souls[index];
    if (!soul.guaranteed || soul.fixed_spots.empty()) continue;
    if (!soul.appear_on.empty()) continue;
    if (!eligibility_for_spot(result.native_spots[index], input).eligible) continue;
    const auto* spot = catalog.find_spot(soul.fixed_spots.front());
    if (spot == nullptr || spot->is_rabbit) continue;
    PlacementAssignment assignment;
    assignment.spot_byte = 0;
    assignment.spot_short = std::string(spot->spot_short);
    assignment.soul_id = std::string(soul.soul_id);
    assignment.native_soul_id = static_cast<std::uint64_t>(index) + 1;
    assignment.fixed_guaranteed = true;
    result.assignments.push_back(std::move(assignment));
  }

  // 2. Recovered DrawSearchAssignments (0x144e2c080) over the catalog table.
  result.draw = search::native_draw_search_assignments(input);

  // 3. Resolve output records; unknown spot bytes / soul ids stay unmapped.
  for (const NativeDrawRecord& record : result.draw.records) {
    const auto spot_it = ctx.spot_by_enum.find(static_cast<std::uint8_t>(record.byte));
    const std::string soul_id = catalog_soul_id(catalog, record.id);
    if (spot_it == ctx.spot_by_enum.end() || soul_id.empty()) {
      result.unmapped_records.push_back(record);
      continue;
    }
    PlacementAssignment assignment;
    assignment.spot_byte = record.byte;
    assignment.spot_short = spot_it->second;
    assignment.soul_id = soul_id;
    assignment.native_soul_id = record.id;
    assignment.fixed_guaranteed = false;
    result.assignments.push_back(std::move(assignment));
  }
  return result;
}

}  // namespace dg::gameplay::search_placement
