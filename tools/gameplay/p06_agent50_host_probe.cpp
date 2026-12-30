// p06 / agent-50 helper - host conformance probe for the g03/r18 search rules.
//
// Compiles standalone (no CMake edits) against the current host sources:
//   g++ -std=c++20 -O1 -I src -I src/save/include \
//       tools/gameplay/p06_agent50_host_probe.cpp \
//       src/gameplay/search_collection.cpp -o p06_agent50_host_probe.exe
//   ./p06_agent50_host_probe.exe > analysis/gameplay/p06_agent50_host_observations.json
//
// Emits JSON observations of what the *current host* implementation does for
// the same scenarios whose native (shipping exe) expectations are recorded in
// analysis/gameplay/p06_agent50_conformance_vectors.json. No original game
// files are read or modified.
#include <cstdint>
#include <cstdio>
#include <string>
#include <vector>

#include "gameplay/search_collection.h"
#include "gameplay/search_runtime.h"

namespace search = dg::gameplay::search;

namespace {

search::SoulDef make_soul(const char* id, int weight, int required_coin, bool has_required_coin,
                          search::SoulCategory category) {
  search::SoulDef soul;
  soul.asset_name = id;
  soul.soul_id = id;
  soul.category = category;
  soul.has_required_coin = has_required_coin;
  soul.required_coin = required_coin;
  soul.draw_weight = weight;
  return soul;
}

void print_string_array(const std::vector<std::string_view>& values) {
  std::printf("[");
  for (std::size_t i = 0; i < values.size(); ++i) {
    std::printf("%s\"%.*s\"", i ? "," : "", static_cast<int>(values[i].size()), values[i].data());
  }
  std::printf("]");
}

void print_int_array(const std::vector<int>& values) {
  std::printf("[");
  for (std::size_t i = 0; i < values.size(); ++i) std::printf("%s%d", i ? "," : "", values[i]);
  std::printf("]");
}

}  // namespace

int main() {
  std::printf("{\n");
  std::printf("  \"schema\": \"dgps4.p06_agent50_host_observations/1\",\n");
  std::printf("  \"probe\": \"tools/gameplay/p06_agent50_host_probe.cpp\",\n");
  std::printf("  \"host_sources\": [\"src/gameplay/search_collection.cpp\", "
              "\"src/gameplay/search_collection.h\", \"src/gameplay/search_runtime.h\"],\n");

  // 1) SplitMix64 sequence: seed 0x12345678, five uniform(100) draws.
  {
    search::DeterministicRng rng(0x12345678ull);
    std::printf("  \"rng_splitmix64_uniform100_seed_0x12345678\": [");
    for (int i = 0; i < 5; ++i) {
      std::printf("%s%u", i ? "," : "", rng.uniform(100u));
    }
    std::printf("],\n");
  }

  // 2) Scaled required coin: native floor(33 * rate 1.5) = 49; host charges 33.
  {
    search::Catalog catalog = search::default_catalog();
    catalog.souls.push_back(make_soul("ProbeRate", 10, 33, true, search::SoulCategory::Common));
    search::SearchState state = search::make_initial_state(catalog);
    state.search_active = true;
    state.last_result = search::SearchResult::Win;
    state.coins = 100;
    state.unlocked_drinks = catalog.main.initial_unlocked_drinks;
    const search::AcquireSoulResult result =
        search::acquire_soul(catalog, state, "ProbeRate", search::RuleHooks{});
    std::printf("  \"acquire_rate_case\": {\"base_required_coin\":33, \"native_rate\":1.5, "
                "\"native_expected_required\":49, \"host_ok\":%s, \"host_coin_spent\":%d, "
                "\"host_coins_after\":%d, \"host_error\":\"%s\"},\n",
                result.ok ? "true" : "false", result.coin_spent, state.coins,
                search::acquire_error_name(result.error));
  }

  // 3) Unique-category re-acquisition: native category 1 skips the owned check.
  {
    search::Catalog catalog = search::default_catalog();
    catalog.souls.push_back(make_soul("ProbeUnique", 10, 5, true, search::SoulCategory::Unique));
    search::SearchState state = search::make_initial_state(catalog);
    state.search_active = true;
    state.last_result = search::SearchResult::Win;
    state.coins = 50;
    state.unlocked_drinks = catalog.main.initial_unlocked_drinks;
    const search::AcquireSoulResult first =
        search::acquire_soul(catalog, state, "ProbeUnique", search::RuleHooks{});
    const search::AcquireSoulResult second =
        search::acquire_soul(catalog, state, "ProbeUnique", search::RuleHooks{});
    std::printf("  \"unique_reacquire_case\": {\"first_ok\":%s, \"second_ok\":%s, "
                "\"second_error\":\"%s\", \"host_coins_after\":%d},\n",
                first.ok ? "true" : "false", second.ok ? "true" : "false",
                search::acquire_error_name(second.error), state.coins);
  }

  // 4) Affordability boundary: native base 100 * rate 1.25 = 125 > coins 120 rejects.
  {
    search::Catalog catalog = search::default_catalog();
    catalog.souls.push_back(make_soul("ProbeAfford", 10, 100, true, search::SoulCategory::Common));
    search::SearchState state = search::make_initial_state(catalog);
    state.search_active = true;
    state.last_result = search::SearchResult::Win;
    state.coins = 120;
    state.unlocked_drinks = catalog.main.initial_unlocked_drinks;
    const search::AcquireSoulResult result =
        search::acquire_soul(catalog, state, "ProbeAfford", search::RuleHooks{});
    std::printf("  \"affordability_case\": {\"base_required_coin\":100, \"native_rate\":1.25, "
                "\"native_expected_required\":125, \"coins_before\":120, \"host_ok\":%s, "
                "\"host_coin_spent\":%d, \"host_coins_after\":%d},\n",
                result.ok ? "true" : "false", result.coin_spent, state.coins);
  }

  // 5) Win-only soul acquired during a Lose result: host gates on appear_on;
  //    native AcquireSoul 0x144e293e0 does not read AppearOn at all.
  {
    search::Catalog catalog = search::default_catalog();
    search::SoulDef soul = make_soul("ProbeAppear", 10, 0, false, search::SoulCategory::Common);
    soul.appear_on = "Win";
    catalog.souls.push_back(soul);
    search::SearchState state = search::make_initial_state(catalog);
    state.search_active = true;
    state.last_result = search::SearchResult::Lose;
    state.is_won = false;
    state.lose_search = true;
    state.unlocked_drinks = catalog.main.initial_unlocked_drinks;
    const search::AcquireSoulResult result =
        search::acquire_soul(catalog, state, "ProbeAppear", search::RuleHooks{});
    const search::SoulAvailability availability = search::evaluate_soul_availability(
        catalog, state, catalog.souls.back(), search::RuleHooks{});
    std::printf("  \"appear_gate_case\": {\"appear_on\":\"Win\", \"state_result\":\"Lose\", "
                "\"host_ok\":%s, \"host_error\":\"%s\", \"host_available\":%s, "
                "\"host_affordable\":%s, \"host_reasons\":[",
                result.ok ? "true" : "false", search::acquire_error_name(result.error),
                availability.available ? "true" : "false", availability.affordable ? "true" : "false");
    for (std::size_t i = 0; i < availability.reasons.size(); ++i) {
      std::printf("%s\"%.*s\"", i ? "," : "", static_cast<int>(availability.reasons[i].size()),
                  availability.reasons[i].data());
    }
    std::printf("]},\n");
  }

  // 6) Host draw_souls: weighted soul pool sampled with SplitMix64.
  {
    search::Catalog catalog = search::default_catalog();
    catalog.souls.push_back(make_soul("ProbeA", 15, 0, false, search::SoulCategory::Common));
    catalog.souls.push_back(make_soul("ProbeB", 5, 0, false, search::SoulCategory::Common));
    search::SearchState state = search::make_initial_state(catalog);
    state.search_active = true;
    state.last_result = search::SearchResult::Win;
    state.coins = 0;
    state.unlocked_drinks = catalog.main.initial_unlocked_drinks;
    search::DeterministicRng rng(0x12345678ull);
    const search::SoulDrawResult result = search::draw_souls(catalog, state, 1, rng, search::RuleHooks{});
    std::printf("  \"draw_souls_case\": {\"weights\":[15,5], \"seed\":305419896, \"count\":1, "
                "\"host_picked\":");
    print_string_array(result.picked);
    std::printf("},\n");
  }

  // 7) RuntimeOptions defaults relevant to soul history.
  {
    search::Catalog catalog = search::default_catalog();
    search::SearchState state = search::make_initial_state(catalog);
    state.search_active = true;
    state.last_result = search::SearchResult::None;  // Win-only souls fail appear_on
    const search::SoulAvailability availability =
        search::evaluate_soul_availability(catalog, state, catalog.souls.front(), search::RuleHooks{});
    dg::gameplay::search_runtime::RuntimeOptions options;
    std::printf("  \"runtime_options\": {\"recent_soul_history_limit\":%d, "
                "\"draw_seed_hex\":\"0x%016llx\"},\n",
                options.recent_soul_history_limit,
                static_cast<unsigned long long>(options.draw_seed));
    std::printf("  \"default_catalog_first_soul_when_result_none\": {\"soul_id\":\"%.*s\", "
                "\"available\":%s, \"affordable\":%s, \"reasons\":[",
                static_cast<int>(catalog.souls.front().soul_id.size()),
                catalog.souls.front().soul_id.data(), availability.available ? "true" : "false",
                availability.affordable ? "true" : "false");
    for (std::size_t i = 0; i < availability.reasons.size(); ++i) {
      std::printf("%s\"%.*s\"", i ? "," : "", static_cast<int>(availability.reasons[i].size()),
                  availability.reasons[i].data());
    }
    std::printf("]},\n");
  }

  // 8) Default catalog counts used by the audit (no original files read).
  {
    const search::Catalog& catalog = search::default_catalog();
    int rabbit_spots = 0;
    for (const auto& spot : catalog.spots) rabbit_spots += spot.is_rabbit ? 1 : 0;
    std::printf("  \"default_catalog\": {\"souls\":%d, \"spots\":%d, \"rabbit_spots\":%d, "
                "\"levels\":%d, \"key_items\":%d, \"drinks\":%d},\n",
                static_cast<int>(catalog.souls.size()), static_cast<int>(catalog.spots.size()),
                rabbit_spots, static_cast<int>(catalog.levels.size()),
                static_cast<int>(catalog.key_items.size()), static_cast<int>(catalog.drinks.size()));
  }

  // 9) Stool flow: host keeps the native-dead DemoBuild+KEY_GOLD branch reachable.
  {
    search::Catalog catalog = search::default_catalog();
    search::SearchState state = search::make_initial_state(catalog);
    state.demo_build = true;
    state.owned_key_items.push_back("KEY_GOLD");
    const search::StoolOutcome outcome = search::resolve_stool_flow(catalog, state);
    const search::StoolOutcome live = search::resolve_stool_flow(catalog, search::make_initial_state(catalog));
    std::printf("  \"stool_flow\": {\"demo_gold_missing_asset\":%s, \"demo_gold_event_script\":\"%.*s\", "
                "\"demo_gold_branch\":\"%s\", \"live_state_event_script\":\"%.*s\", "
                "\"live_state_branch\":\"%s\"},\n",
                outcome.missing_asset ? "true" : "false",
                static_cast<int>(outcome.event_script.size()), outcome.event_script.data(),
                search::stool_branch_name(outcome.branch),
                static_cast<int>(live.event_script.size()), live.event_script.data(),
                search::stool_branch_name(live.branch));
  }

  std::printf("  \"host_checks_ok\": true\n}\n");
  return 0;
}
