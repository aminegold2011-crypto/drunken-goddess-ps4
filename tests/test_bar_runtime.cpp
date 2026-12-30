// Host tests for the x05 gameplay dataset loader, catalog comparison and the
// r16 bar/drink/skill-item runtime adapter (delegating to g01 bar_rules).
//
// All inputs are the canonical data/gameplay/*.json files (passed as
// DG_GAMEPLAY_DATA_DIR by CMake) or mutated copies written to a temporary
// directory. No game binaries, clock, network or GPU are touched.
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <optional>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "gameplay/bar_runtime.h"
#include "test_harness.h"

using namespace dg::gameplay::bar_runtime;
namespace bar = dg::gameplay::bar;

#ifndef DG_REQUIRE
#define DG_REQUIRE(cond)                                                        \
  do {                                                                          \
    if (!(cond)) {                                                              \
      ::dg::test::report_failure(__FILE__, __LINE__,                            \
                                 std::string("REQUIRE failed: ") + #cond);       \
      return;                                                                   \
    }                                                                           \
  } while (0)
#endif

namespace {

constexpr std::uint64_t kFnv1aOffset = 14695981039346656037ULL;

std::string S(std::string_view value) { return std::string(value); }

bar::RuleContext base_ctx() {
  bar::RuleContext ctx;
  ctx.hard_mode = false;
  ctx.player_intoxication = 0;
  ctx.player_alcohol_max = 14;
  ctx.fam_intoxication = 0;
  ctx.fam_alcohol_max = 14;
  ctx.unlocked_drinks = {10, 20};
  ctx.combo_pick = false;
  return ctx;
}

bool same_ctx(const bar::RuleContext& a, const bar::RuleContext& b) {
  return a.hard_mode == b.hard_mode &&
         a.player_intoxication == b.player_intoxication &&
         a.player_alcohol_max == b.player_alcohol_max &&
         a.fam_intoxication == b.fam_intoxication &&
         a.fam_alcohol_max == b.fam_alcohol_max &&
         a.unlocked_drinks == b.unlocked_drinks &&
         a.combo_pick == b.combo_pick;
}

bar::DrinkStrength test_classify(int drink_id) {
  return (drink_id == 10 || drink_id == 30) ? bar::DrinkStrength::Weak
                                           : bar::DrinkStrength::Strong;
}

bar::RuleHooks classify_hooks() {
  bar::RuleHooks hooks;
  hooks.classify_drink = [](int drink_id) { return test_classify(drink_id); };
  return hooks;
}

int count_events(const std::vector<bar::BarEvent>& events, bar::EventType type) {
  int count = 0;
  for (const bar::BarEvent& event : events) {
    if (event.type == type) {
      ++count;
    }
  }
  return count;
}

bool same_event(const bar::BarEvent& a, const bar::BarEvent& b) {
  return a.type == b.type && a.rule_id == b.rule_id &&
         a.confidence == b.confidence && a.a == b.a && a.b == b.b &&
         a.c == b.c;
}

void check_same_events(const std::vector<bar::BarEvent>& actual,
                       const std::vector<bar::BarEvent>& expected) {
  DG_CHECK_EQ(actual.size(), expected.size());
  if (actual.size() != expected.size()) {
    return;
  }
  for (std::size_t i = 0; i < actual.size(); ++i) {
    DG_CHECK(same_event(actual[i], expected[i]));
  }
}

void check_trace_evidence(const std::vector<bar::BarEvent>& events) {
  for (const bar::BarEvent& event : events) {
    const bar::EvidenceRef* ref = bar::find_evidence(event.rule_id);
    DG_CHECK(ref != nullptr);
    if (ref != nullptr) {
      DG_CHECK(event.confidence == ref->confidence);
    }
    DG_CHECK(!bar::describe_event(event).empty());
    DG_CHECK(std::string(bar::event_type_name(event.type)) != "Unknown");
  }
}

void expect_logged_exactly(BarRuntime& rt, std::size_t before,
                           const std::vector<bar::BarEvent>& events) {
  const std::size_t expected = before + events.size();
  DG_CHECK_EQ(rt.state().event_log.size(), expected);
  if (rt.state().event_log.size() != expected) {
    return;
  }
  for (std::size_t i = 0; i < events.size(); ++i) {
    DG_CHECK(same_event(rt.state().event_log[before + i], events[i]));
  }
}

void expect_glass_logged_exactly(BarRuntime& rt, std::size_t before,
                                 const GlassApplication& application) {
  const std::size_t expected = before + application.resolution.events.size() +
                               application.application.events.size();
  DG_CHECK_EQ(rt.state().event_log.size(), expected);
  if (rt.state().event_log.size() != expected) {
    return;
  }
  std::size_t index = before;
  for (const bar::BarEvent& event : application.resolution.events) {
    DG_CHECK(same_event(rt.state().event_log[index], event));
    ++index;
  }
  for (const bar::BarEvent& event : application.application.events) {
    DG_CHECK(same_event(rt.state().event_log[index], event));
    ++index;
  }
}

// Test-local RNG that replays a fixed sequence of uniform() results.
class SequenceRng final : public bar::RandomSource {
 public:
  explicit SequenceRng(std::vector<std::uint32_t> values)
      : values_(std::move(values)) {}
  std::uint32_t uniform(std::uint32_t bound) override {
    const std::uint32_t value =
        index_ < values_.size() ? values_[index_++] : 0u;
    return bound == 0 ? 0u : value % bound;
  }
  int calls() const { return static_cast<int>(index_); }

 private:
  std::vector<std::uint32_t> values_;
  std::size_t index_ = 0;
};

// Temporary copy of the eight consumed x05 datasets, removed on destruction.
class TempDataset {
 public:
  TempDataset() {
    static int counter = 0;
    dir_ = std::filesystem::temp_directory_path() /
           ("dg_bar_runtime_test_" + std::to_string(++counter));
    std::error_code ec;
    std::filesystem::remove_all(dir_, ec);
    std::filesystem::create_directories(dir_, ec);
    static const char* const kFiles[] = {
        "bar_rules", "config", "drinks", "skill_items",
        "fam_rules", "decks",  "scoring", "search_mode"};
    for (const char* name : kFiles) {
      std::error_code copy_ec;
      std::filesystem::copy_file(
          std::filesystem::path(DG_GAMEPLAY_DATA_DIR) /
              (std::string(name) + ".json"),
          dir_ / (std::string(name) + ".json"),
          std::filesystem::copy_options::overwrite_existing, copy_ec);
      if (copy_ec) {
        copy_failed_ = true;
      }
    }
  }
  ~TempDataset() {
    std::error_code ec;
    std::filesystem::remove_all(dir_, ec);
  }
  TempDataset(const TempDataset&) = delete;
  TempDataset& operator=(const TempDataset&) = delete;

  bool ok() const { return !copy_failed_; }
  std::string path() const { return dir_.string(); }

  std::string read_file(const std::string& name) const {
    std::ifstream in(dir_ / (name + ".json"), std::ios::binary);
    std::ostringstream out;
    out << in.rdbuf();
    return out.str();
  }

  bool write_file(const std::string& name, const std::string& text) const {
    std::ofstream out(dir_ / (name + ".json"),
                      std::ios::binary | std::ios::trunc);
    out << text;
    out.flush();
    return out.good();
  }

  bool remove_file(const std::string& name) const {
    std::error_code ec;
    return std::filesystem::remove(dir_ / (name + ".json"), ec);
  }

 private:
  std::filesystem::path dir_;
  bool copy_failed_ = false;
};

bool replace_once(std::string& text, const std::string& from,
                  const std::string& to) {
  const std::size_t pos = text.find(from);
  if (pos == std::string::npos) {
    return false;
  }
  text.replace(pos, from.size(), to);
  return true;
}

void expect_load_failure(const std::string& dir, const std::string& expected) {
  BarDataBundle bundle;
  std::string error;
  const bool ok = load_bar_data(dir, bundle, &error);
  if (ok) {
    dg::test::report_failure(__FILE__, __LINE__,
                             "expected load_bar_data to fail; expected error: " +
                                 expected);
    return;
  }
  if (error.find(expected) == std::string::npos) {
    dg::test::report_failure(__FILE__, __LINE__,
                             "error mismatch; expected substring '" + expected +
                                 "' but got '" + error + "'");
  }
}

void expect_mutation_failure(const std::string& file, const std::string& from,
                             const std::string& to,
                             const std::string& expected) {
  TempDataset temp;
  DG_CHECK(temp.ok());
  if (!temp.ok()) {
    return;
  }
  std::string text = temp.read_file(file);
  if (!replace_once(text, from, to)) {
    dg::test::report_failure(__FILE__, __LINE__,
                             "mutation target not found in " + file + ": " +
                                 from);
    return;
  }
  DG_CHECK(temp.write_file(file, text));
  expect_load_failure(temp.path(), expected);
}

struct ScriptSummary {
  std::uint64_t hash = 0;
  std::size_t log_size = 0;
  int player_intoxication = 0;
  int fam_intoxication = 0;
  int active_rule = 0;
  int gauge_progress = 0;
  bool deck_ok = false;
};

ScriptSummary run_scripted_session(const BarDataBundle& bundle,
                                   std::uint64_t seed) {
  BarRuntime rt(bundle, classify_hooks());
  rt.state().ctx = base_ctx();
  bar::DeterministicRng rng(seed);

  const bar::BottleOptionsResult initial_bottles = rt.build_bottle_options();
  DG_CHECK_EQ(initial_bottles.options.size(), 2u);

  const bar::FamRuleSelection selection = rt.select_fam_rule(rng);
  DG_CHECK(selection.ok);

  const bar::FamActivationResult activated = rt.activate_fam_rule(3);
  DG_CHECK_EQ(activated.fam_intoxication_after, 0);

  const bar::BottleOptionsResult bottles = rt.build_bottle_options();
  DG_CHECK_EQ(bottles.options.size(), 3u);

  const bar::DeckBuildResult deck = rt.build_turn_glasses(rng);
  DG_CHECK(deck.ok);
  DG_CHECK_EQ(deck.glasses.size(), 3u);

  bar::GlassResolutionInput input;
  input.drink_id = 20;
  input.actor = bar::Actor::Player;
  const GlassApplication application = rt.apply_glass(input);
  DG_CHECK_EQ(application.resolution.delta, 5);
  DG_CHECK(application.application.outcome == bar::BustOutcome::Safe);
  DG_CHECK_EQ(rt.state().ctx.player_intoxication, 5);

  bar::SkillUseContext use;
  use.rank = 1;
  use.glass_is_unopened = true;
  const bar::SkillUseOutcome skill = rt.resolve_skill_use(1, use, rng);
  DG_CHECK(skill.ok);

  const bar::FamGaugeResult gauge = rt.advance_fam_rule_gauge(1);
  DG_CHECK_EQ(gauge.progress_after, 1);

  const bar::BuffCardState card = rt.add_buff_card(101);
  DG_CHECK_EQ(card.skill_id, 101);
  const bar::BuffTickResult tick = rt.tick_buff_cards();
  DG_CHECK_EQ(tick.cards.size(), 1u);

  const bar::KeyGrantResult grant = rt.grant_key_item("KEY_GODDESS_FRAGMENT");
  DG_CHECK(grant.granted);
  DG_CHECK(rt.level_for_xp(40) != nullptr);

  check_trace_evidence(rt.state().event_log);
  const std::uint64_t hash = rt.event_hash();
  DG_CHECK_EQ(hash, bar::hash_event_log(rt.state().event_log));
  DG_CHECK(rt.state().event_log.size() > 10u);

  ScriptSummary summary;
  summary.hash = hash;
  summary.log_size = rt.state().event_log.size();
  summary.player_intoxication = rt.state().ctx.player_intoxication;
  summary.fam_intoxication = rt.state().ctx.fam_intoxication;
  summary.active_rule = rt.state().active_fam_rule_id;
  summary.gauge_progress = rt.state().fam_gauge_progress;
  summary.deck_ok = deck.ok;
  return summary;
}

}  // namespace

// ---------------------------------------------------------------------------
// Dataset loading and g01 catalog bridge
// ---------------------------------------------------------------------------

DG_TEST(bar_runtime_load_dataset_and_catalog_bridge) {
  BarDataBundle bundle;
  std::string error = "stale";
  DG_REQUIRE(load_bar_data(DG_GAMEPLAY_DATA_DIR, bundle, &error));
  DG_CHECK(error.empty());

  // Null error pointer is accepted as well.
  {
    BarDataBundle second;
    DG_CHECK(load_bar_data(DG_GAMEPLAY_DATA_DIR, second, nullptr));
    DG_CHECK_EQ(second.catalog.drinks.size(), 12u);
  }

  const bar::RulesCatalog& catalog = bundle.catalog;
  DG_CHECK_EQ(catalog.drinks.size(), 12u);
  DG_CHECK_EQ(catalog.skill_items.size(), 21u);
  DG_CHECK_EQ(catalog.fam_rules.size(), 19u);
  DG_CHECK_EQ(catalog.key_items.size(), 3u);
  DG_CHECK_EQ(catalog.level_table.size(), 20u);
  DG_CHECK_EQ(catalog.deck_templates.size(), 4u);

  const bar::MainRuleDef& main = catalog.main_rule;
  DG_CHECK_EQ(main.initial_alcohol_max, 14);
  DG_CHECK(main.initial_unlocked_drinks == std::vector<int>({10, 20}));
  DG_CHECK_EQ(main.drink_transform_rules.size(), 2u);
  DG_CHECK_EQ(main.drink_deck_patterns.size(), 4u);
  DG_CHECK_EQ(main.fam_rule_data_assets.size(), 18u);
  DG_CHECK_EQ(main.check_skill_item, 1);
  DG_CHECK_EQ(main.self_destruct_trick, 3);
  DG_CHECK_EQ(main.self_destruct_use_count, 3);
  DG_CHECK_EQ(main.max_search_available_count, 4);
  DG_CHECK_EQ(main.search_available_count_denominator, 5);
  DG_CHECK_EQ(main.hard_modifiers.fam_skills_ignoring_fam_alcohol_condition.size(), 1u);
  if (!main.hard_modifiers.fam_skills_ignoring_fam_alcohol_condition.empty()) {
    DG_CHECK_EQ(
        main.hard_modifiers.fam_skills_ignoring_fam_alcohol_condition[0], 6);
  }
  DG_CHECK_EQ(main.hard_modifiers.fam_skill_combo_weight_multipliers.size(), 1u);
  if (!main.hard_modifiers.fam_skill_combo_weight_multipliers.empty()) {
    DG_CHECK_EQ(main.hard_modifiers.fam_skill_combo_weight_multipliers[0].rule_id,
                6);
    DG_CHECK_NEAR(main.hard_modifiers.fam_skill_combo_weight_multipliers[0].multiplier,
                  2.0, 1e-12);
  }
  DG_CHECK_NEAR(main.hard_modifiers.fam_alcohol_max_multiplier, 1.5, 1e-12);

  // x05 data matches g01 default_catalog() built from the e08 extracts.
  std::vector<std::string> diffs;
  DG_CHECK(bundle.catalog_matches_default(&diffs));
  DG_CHECK(diffs.empty());
  DG_CHECK(bundle.catalog_matches_default(nullptr));

  // Character records come from scoring.characters (cross-checked with config).
  DG_REQUIRE(bundle.characters.size() == 2u);
  const BarCharacterInfo* fam = nullptr;
  const BarCharacterInfo* player = nullptr;
  for (const BarCharacterInfo& info : bundle.characters) {
    if (info.kind == "fam") {
      fam = &info;
    } else if (info.kind == "player") {
      player = &info;
    }
  }
  DG_REQUIRE(fam != nullptr);
  DG_REQUIRE(player != nullptr);
  DG_CHECK_EQ(fam->id, std::string("Data_Initialize_Fam"));
  DG_CHECK_EQ(fam->asset,
              std::string("/Game/Bacchus/Gameplay/Character/Fam/Data_Initialize_Fam"));
  DG_CHECK_EQ(fam->alcohol_max, 13);
  DG_CHECK(fam->has_level_up);
  DG_CHECK_EQ(fam->level_up_threshold, 4);
  DG_CHECK_EQ(fam->level_up_threshold_min, 1);
  DG_CHECK_EQ(fam->level_up_threshold_max, 2);
  DG_CHECK(fam->ability_sets.empty());
  DG_CHECK(fam->input_config.empty());

  DG_CHECK_EQ(player->id, std::string("Data_Initialize_Player"));
  DG_CHECK_EQ(player->alcohol_max, 13);
  DG_CHECK(!player->has_level_up);
  DG_REQUIRE(player->ability_sets.size() == 1u);
  DG_CHECK_EQ(player->ability_sets[0],
              std::string("/Game/Bacchus/Gameplay/Character/Player/Data_AbilitySet_Player"));
  DG_CHECK_EQ(player->input_config,
              std::string("/Game/Bacchus/Gameplay/Character/Player/Data_InputConfig_Player"));

  // Bridge field 1: b09 scalar payloads (param/param2/has_param) on effects.
  const bar::SkillItemDef* skill1 = catalog.find_skill(1);
  DG_REQUIRE(skill1 != nullptr);
  DG_REQUIRE(skill1->ranks.size() == 4u);
  const int check_chance[4] = {0, 30, 60, 90};
  for (int rank = 0; rank < 4; ++rank) {
    const bar::SkillRankDef& rank_def = skill1->ranks[static_cast<std::size_t>(rank)];
    DG_REQUIRE(rank_def.effects.size() == 1u);
    DG_CHECK(rank_def.effects[0].effect == bar::EffectClass::CheckGlassAlcohol);
    DG_CHECK_EQ(S(rank_def.effects[0].class_name),
                std::string("BP_SkillEffect_SelectGlass_CheckGlassAlcohol_C"));
    DG_CHECK_EQ(rank_def.effects[0].param, check_chance[rank]);
    DG_CHECK_EQ(rank_def.effects[0].param2, 0);
    DG_CHECK(rank_def.effects[0].has_param);
  }

  // Bridge field 2: legacy/V2 link lists referenced_skill_items.
  const bar::SkillItemDef* skill6 = catalog.find_skill(6);
  DG_REQUIRE(skill6 != nullptr);
  DG_CHECK(skill6->referenced_skill_items == std::vector<int>({1}));
  const bar::SkillItemDef* skill7 = catalog.find_skill(7);
  DG_REQUIRE(skill7 != nullptr);
  DG_CHECK(skill7->referenced_skill_items ==
           std::vector<int>({101, 102, 103, 104}));
  const bar::SkillItemDef* skill9 = catalog.find_skill(9);
  DG_REQUIRE(skill9 != nullptr);
  DG_CHECK(skill9->referenced_skill_items == std::vector<int>({1}));

  // Bridge field 3: FamRule text-table presence flag.
  const bar::FamRuleDef* fam10 = catalog.find_fam_rule(10);
  DG_REQUIRE(fam10 != nullptr);
  DG_CHECK(fam10->localization_missing);
  const bar::FamRuleDef* fam1 = catalog.find_fam_rule(1);
  DG_REQUIRE(fam1 != nullptr);
  DG_CHECK(!fam1->localization_missing);

  // Stable string interning survives moves of the bundle.
  BarDataBundle moved = std::move(bundle);
  const bar::SkillItemDef* moved_skill = moved.catalog.find_skill(1);
  DG_REQUIRE(moved_skill != nullptr);
  DG_CHECK_EQ(S(moved_skill->name_key), std::string("SYS_00TRK_01_00"));
  DG_CHECK_EQ(S(moved_skill->ranks[0].description_key),
              std::string("SYS_00TRK_01_01"));
}

DG_TEST(bar_runtime_load_rejects_malformed_datasets) {
  // Missing file.
  {
    TempDataset temp;
    DG_REQUIRE(temp.ok());
    DG_REQUIRE(temp.remove_file("config"));
    expect_load_failure(temp.path(), "config.json: cannot read");
  }
  // Truncated JSON.
  {
    TempDataset temp;
    DG_REQUIRE(temp.ok());
    std::string text = temp.read_file("bar_rules");
    DG_REQUIRE(text.size() > 20u);
    text.resize(text.size() / 2);
    DG_REQUIRE(temp.write_file("bar_rules", text));
    expect_load_failure(temp.path(), "bar_rules.json: parse error at byte");
  }
  // Envelope generator / schema / schemaVersion.
  expect_mutation_failure("bar_rules", "\"generator\":\"x05-gameplay-data/1.0\"",
                          "\"generator\":\"x05-gameplay-data/9.9\"",
                          "unsupported generator 'x05-gameplay-data/9.9'");
  expect_mutation_failure("bar_rules", "\"schema\":\"dgps4.gameplay.bar_rules/1\"",
                          "\"schema\":\"dgps4.gameplay.bar_rules/9\"",
                          "expected schema 'dgps4.gameplay.bar_rules/1'");
  expect_mutation_failure("bar_rules", "\"schemaVersion\":1",
                          "\"schemaVersion\":2", "expected 1");
  // Source digests must agree across all eight datasets.
  expect_mutation_failure(
      "config",
      "\"censusSha256\":\"abc965127d999ae11dd3b26e654b642bb343886c458656b8f21dd0e5c5df63ba\"",
      "\"censusSha256\":\"bbc965127d999ae11dd3b26e654b642bb343886c458656b8f21dd0e5c5df63ba\"",
      "source digests differ from other datasets");
  // Declared counts must match recomputed payload counts.
  expect_mutation_failure("bar_rules", "\"constants\":5", "\"constants\":6",
                          "declared counts do not match payload: counts.constants");
  // Canonical cross-file equality rules.
  expect_mutation_failure(
      "bar_rules", "\"initialAlcoholMax\":14", "\"initialAlcoholMax\":13",
      "cross-check: initialAlcoholMax differs between bar_rules(13), config(14) "
      "and scoring(14)");
  expect_mutation_failure("config", "\"famAlcoholMaxMultiplier\":1.5",
                          "\"famAlcoholMaxMultiplier\":2.0",
                          "cross-check: famAlcoholMaxMultiplier differs");
  // Referential integrity: Fam rule 0006 requires Astaquila 0120.
  expect_mutation_failure("fam_rules", "DA_Drink_0120", "DA_Drink_0121",
                          "cross-check: Fam rule 6 requires unknown drink 121");
  // Bridge failure: an x05 effect class absent from g01's default catalog must
  // fail closed instead of inventing scalar payload values.
  {
    TempDataset temp;
    DG_REQUIRE(temp.ok());
    std::string text = temp.read_file("skill_items");
    const std::string check_class =
        "BP_SkillEffect_SelectGlass_CheckGlassAlcohol_C";
    const std::string twice_class = "BP_SkillEffect_SelectGlassTwice_C";
    DG_REQUIRE(replace_once(text, "\"className\":\"" + check_class + "\"",
                            "\"className\":\"" + twice_class + "\""));
    DG_REQUIRE(replace_once(text, "\"class\":\"" + check_class + "\"",
                            "\"class\":\"" + twice_class + "\""));
    DG_REQUIRE(temp.write_file("skill_items", text));
    expect_load_failure(
        temp.path(),
        "bridge: no g01 default_catalog scalar payload for skill item 1 (v2) "
        "rank 0 effect 0 class 'BP_SkillEffect_SelectGlassTwice_C'");
  }
  // Strong guarantee: a failed load leaves an already-loaded bundle untouched.
  {
    BarDataBundle bundle;
    std::string error;
    DG_REQUIRE(load_bar_data(DG_GAMEPLAY_DATA_DIR, bundle, &error));
    DG_CHECK(error.empty());
    TempDataset temp;
    DG_REQUIRE(temp.ok());
    DG_REQUIRE(temp.remove_file("drinks"));
    DG_CHECK(!load_bar_data(temp.path(), bundle, &error));
    DG_CHECK(error.find("drinks.json: cannot read") != std::string::npos);
    DG_CHECK_EQ(bundle.catalog.drinks.size(), 12u);
    DG_CHECK_EQ(bundle.catalog.skill_items.size(), 21u);
    DG_CHECK_EQ(bundle.characters.size(), 2u);
    DG_CHECK(bundle.catalog_matches_default());
    // A subsequent successful load replaces the old catalog and clears error.
    DG_CHECK(load_bar_data(DG_GAMEPLAY_DATA_DIR, bundle, &error));
    DG_CHECK(error.empty());
    DG_CHECK(bundle.catalog_matches_default());
  }
}

// ---------------------------------------------------------------------------
// Catalog comparison
// ---------------------------------------------------------------------------

DG_TEST(bar_runtime_catalog_comparison) {
  BarDataBundle bundle;
  std::string error;
  DG_REQUIRE(load_bar_data(DG_GAMEPLAY_DATA_DIR, bundle, &error));

  std::vector<std::string> diffs;
  DG_CHECK(catalogs_equal(bundle.catalog, bundle.catalog, &diffs));
  DG_CHECK(diffs.empty());
  DG_CHECK(catalogs_equal(bundle.catalog, bar::default_catalog(), &diffs));
  DG_CHECK(diffs.empty());

  bar::RulesCatalog modified = bar::default_catalog();
  modified.main_rule.initial_alcohol_max = 13;
  std::size_t drink10_index = modified.drinks.size();
  for (std::size_t i = 0; i < modified.drinks.size(); ++i) {
    if (modified.drinks[i].drink_id == 10) {
      drink10_index = i;
      break;
    }
  }
  DG_REQUIRE(drink10_index < modified.drinks.size());
  modified.drinks[drink10_index].alcohol = 99;
  modified.drinks[drink10_index].name_key = "BROKEN_KEY";

  diffs.clear();
  DG_CHECK(!catalogs_equal(modified, bundle.catalog, &diffs));
  DG_CHECK(!diffs.empty());
  bool saw_main = false;
  bool saw_alcohol = false;
  bool saw_name = false;
  const std::string alcohol_line =
      "drinks[" + std::to_string(drink10_index) +
      "].alcohol: actual 99 expected 1";
  const std::string name_line =
      "drinks[" + std::to_string(drink10_index) +
      "].name_key: actual \"BROKEN_KEY\" expected \"SYS_02BOT_10_00\"";
  for (const std::string& line : diffs) {
    if (line == "main_rule.initial_alcohol_max: actual 13 expected 14") {
      saw_main = true;
    }
    if (line == alcohol_line) {
      saw_alcohol = true;
    }
    if (line == name_line) {
      saw_name = true;
    }
  }
  DG_CHECK(saw_main);
  DG_CHECK(saw_alcohol);
  DG_CHECK(saw_name);
  DG_CHECK(diffs.size() >= 3u);

  // Cross-check a structural mismatch (vector length) too.
  modified = bar::default_catalog();
  modified.drinks.pop_back();
  diffs.clear();
  DG_CHECK(!catalogs_equal(modified, bundle.catalog, &diffs));
  bool saw_size = false;
  for (const std::string& line : diffs) {
    if (line == "drinks.size: actual 11 expected 12") {
      saw_size = true;
    }
  }
  DG_CHECK(saw_size);
}

// ---------------------------------------------------------------------------
// Runtime adapter: hooks, RNG boundary and event log discipline
// ---------------------------------------------------------------------------

DG_TEST(bar_runtime_hooks_rng_and_event_log) {
  BarDataBundle bundle;
  std::string error;
  DG_REQUIRE(load_bar_data(DG_GAMEPLAY_DATA_DIR, bundle, &error));

  // Missing classify_drink hook propagates g01's U01 failure unchanged.
  {
    BarRuntime plain(bundle);
    plain.state().ctx = base_ctx();
    bar::DeterministicRng rng(1);
    const bar::DeckBuildResult blocked = plain.build_turn_glasses(rng);
    DG_CHECK(!blocked.ok);
    DG_CHECK_EQ(S(blocked.unresolved_id), std::string("U01"));
    DG_CHECK(!blocked.error.empty());
    DG_CHECK(blocked.glasses.empty());
    DG_CHECK_EQ(blocked.pattern_index, -1);
    DG_CHECK(plain.state().event_log.empty());
    DG_CHECK_EQ(plain.event_hash(), kFnv1aOffset);
    DG_CHECK_EQ(plain.event_hash(), bar::hash_event_log(plain.state().event_log));
  }

  // Hooks U02..U14 are passed through to g01 untouched.
  int divide_num = -1;
  int divide_den = -1;
  int weight_skill = -1;
  int weight_copies = -1;
  int weight_hand = -1;
  double weight_reference = -1.0;
  int base_drink = -1;
  bar::Actor base_actor = bar::Actor::Player;
  int base_reference = -1;

  bar::RuleHooks hooks = classify_hooks();
  hooks.divide_round = [&](int numerator, int denominator) {
    divide_num = numerator;
    divide_den = denominator;
    return numerator / denominator + 1;
  };
  hooks.draw_weight = [&](const bar::SkillItemDef& skill, int copies,
                          int hand_size, double reference) {
    weight_skill = skill.skill_id;
    weight_copies = copies;
    weight_hand = hand_size;
    weight_reference = reference;
    return reference * 2.0;
  };
  hooks.resolve_base_abv = [&](const bar::DrinkDef& drink, bar::Actor actor,
                               const bar::RuleContext&, int reference) {
    base_drink = drink.drink_id;
    base_actor = actor;
    base_reference = reference;
    return reference + 2;
  };

  BarRuntime rt(bundle, hooks);
  rt.state().ctx = base_ctx();
  rt.state().ctx.fam_intoxication = 9;
  std::size_t before = rt.state().event_log.size();
  const bar::FamActivationResult act = rt.activate_fam_rule(6);
  DG_CHECK_EQ(divide_num, 9);
  DG_CHECK_EQ(divide_den, 2);
  DG_CHECK_EQ(act.fam_intoxication_after, 5);
  DG_CHECK_EQ(rt.state().active_fam_rule_id, 6);
  DG_CHECK_EQ(rt.state().ctx.fam_intoxication, 5);
  expect_logged_exactly(rt, before, act.events);

  DG_CHECK_NEAR(rt.skill_draw_weight(2, 2, 4), 19.6, 1e-12);
  DG_CHECK_EQ(weight_skill, 2);
  DG_CHECK_EQ(weight_copies, 2);
  DG_CHECK_EQ(weight_hand, 4);
  DG_CHECK_NEAR(weight_reference,9.8, 1e-12);

  rt.activate_fam_rule(0);
  rt.state().ctx = base_ctx();
  rt.state().ctx.fam_intoxication = 7;
  bar::GlassResolutionInput input;
  input.drink_id = 120;
  input.actor = bar::Actor::Fam;
  before = rt.state().event_log.size();
  const bar::GlassResolution resolution = rt.resolve_glass(input);
  DG_CHECK_EQ(base_drink, 120);
  DG_CHECK(base_actor == bar::Actor::Fam);
  DG_CHECK_EQ(base_reference, 7);
  DG_CHECK_EQ(resolution.base_abv, 9);
  DG_CHECK_EQ(resolution.delta, 9);
  expect_logged_exactly(rt, before, resolution.events);

  // classify_drink hook makes deck construction succeed and matches direct g01.
  rt.state().ctx = base_ctx();
  rt.state().active_fam_rule_id = 0;
  before = rt.state().event_log.size();
  bar::DeterministicRng rng(777);
  const bar::DeckBuildResult deck = rt.build_turn_glasses(rng);
  DG_CHECK(deck.ok);
  DG_CHECK(deck.unresolved_id.empty());
  DG_REQUIRE(deck.glasses.size() == 3u);
  DG_CHECK(deck.pattern_index >= 0 && deck.pattern_index < 4);
  for (const bar::BuiltGlass& glass : deck.glasses) {
    DG_CHECK(glass.base_drink_id == 10 || glass.base_drink_id == 20);
    DG_CHECK_EQ(glass.final_drink_id, glass.base_drink_id);
    DG_CHECK(!glass.transformed);
    DG_CHECK(glass.strength == test_classify(glass.final_drink_id));
  }
  DG_CHECK_EQ(count_events(deck.events, bar::EventType::DeckPatternSelected), 1);
  DG_CHECK_EQ(count_events(deck.events, bar::EventType::GlassDraw), 3);
  expect_logged_exactly(rt, before, deck.events);

  bar::DeterministicRng direct_rng(777);
  const bar::DeckBuildResult direct = bar::build_turn_glasses(
      bundle.catalog, rt.state().ctx, rt.state().active_fam_rule_id, direct_rng,
      hooks);
  DG_CHECK_EQ(deck.ok, direct.ok);
  DG_CHECK_EQ(deck.pattern_index, direct.pattern_index);
  DG_REQUIRE(deck.glasses.size() == direct.glasses.size());
  for (std::size_t i = 0; i < deck.glasses.size(); ++i) {
    DG_CHECK_EQ(deck.glasses[i].slot, direct.glasses[i].slot);
    DG_CHECK_EQ(deck.glasses[i].base_drink_id, direct.glasses[i].base_drink_id);
    DG_CHECK_EQ(deck.glasses[i].final_drink_id, direct.glasses[i].final_drink_id);
    DG_CHECK_EQ(deck.glasses[i].transformed, direct.glasses[i].transformed);
    DG_CHECK(deck.glasses[i].strength == direct.glasses[i].strength);
  }
  check_same_events(deck.events, direct.events);

  // Every adapter call logs its returned events exactly once.
  DG_CHECK(rt.event_hash() == bar::hash_event_log(rt.state().event_log));
  DG_CHECK(rt.event_hash() != kFnv1aOffset);
  check_trace_evidence(rt.state().event_log);

  const std::size_t log_size_before_clear = rt.state().event_log.size();
  DG_CHECK(log_size_before_clear > 0u);
  rt.clear_event_log();
  DG_CHECK(rt.state().event_log.empty());
  DG_CHECK_EQ(rt.event_hash(), kFnv1aOffset);

  // Repeated scripted sessions with the same seed are bit-for-bit identical.
  const ScriptSummary first = run_scripted_session(bundle, 424242u);
  const ScriptSummary second = run_scripted_session(bundle, 424242u);
  DG_CHECK(first.deck_ok);
  DG_CHECK(first.log_size > 10u);
  DG_CHECK_EQ(first.player_intoxication, 5);
  DG_CHECK_EQ(first.fam_intoxication, 0);
  DG_CHECK_EQ(first.active_rule, 3);
  DG_CHECK_EQ(first.gauge_progress, 1);
  DG_CHECK_EQ(first.hash, second.hash);
  DG_CHECK_EQ(first.log_size, second.log_size);
  DG_CHECK_EQ(first.player_intoxication, second.player_intoxication);
  DG_CHECK_EQ(first.fam_intoxication, second.fam_intoxication);
  DG_CHECK_EQ(first.active_rule, second.active_rule);
  DG_CHECK_EQ(first.gauge_progress, second.gauge_progress);
  DG_CHECK(first.hash != kFnv1aOffset);
}

// ---------------------------------------------------------------------------
// Runtime adapter: bar flow (bottles, Fam rules, glass, intoxication, Femme)
// ---------------------------------------------------------------------------

DG_TEST(bar_runtime_bar_flow) {
  BarDataBundle bundle;
  std::string error;
  DG_REQUIRE(load_bar_data(DG_GAMEPLAY_DATA_DIR, bundle, &error));
  const bar::RuleHooks hooks = classify_hooks();
  BarRuntime rt(bundle, hooks);
  rt.state().ctx = base_ctx();

  // Bottle options baseline; rule 0003 adds Water (0030).
  std::size_t before = rt.state().event_log.size();
  bar::BottleOptionsResult options = rt.build_bottle_options();
  DG_REQUIRE(options.options.size() == 2u);
  DG_CHECK_EQ(options.options[0].drink_id, 10);
  DG_CHECK_EQ(options.options[0].weight, 1);
  DG_CHECK_EQ(options.options[1].drink_id, 20);
  DG_CHECK_EQ(options.options[1].weight, 1);
  expect_logged_exactly(rt, before, options.events);

  before = rt.state().event_log.size();
  bar::FamActivationResult act = rt.activate_fam_rule(3);
  DG_CHECK_EQ(act.fam_intoxication_after, 0);
  DG_CHECK_EQ(rt.state().active_fam_rule_id, 3);
  DG_CHECK_EQ(rt.state().ctx.fam_intoxication, 0);
  expect_logged_exactly(rt, before, act.events);

  before = rt.state().event_log.size();
  options = rt.build_bottle_options();
  DG_REQUIRE(options.options.size() == 3u);
  DG_CHECK_EQ(options.options[0].drink_id, 10);
  DG_CHECK_EQ(options.options[1].drink_id, 20);
  DG_CHECK_EQ(options.options[2].drink_id, 30);
  DG_CHECK_EQ(options.options[2].weight, 1);
  DG_CHECK_EQ(count_events(options.events, bar::EventType::BottleAddedByRule), 1);
  expect_logged_exactly(rt, before, options.events);

  // Rule descriptions and coin multipliers read the active rule from state.
  const bar::FamRuleBehavior rule3 = rt.describe_fam_rule(3);
  DG_CHECK(rule3.valid);
  DG_CHECK(rule3.add_bottle_drinks == std::vector<int>({30}));
  const bar::FamRuleBehavior rule1 = rt.describe_fam_rule(1);
  DG_CHECK(rule1.valid);
  DG_CHECK_EQ(rule1.coin_multiplier, 2);
  DG_CHECK_EQ(rule1.abv_multiplier, 2);
  DG_CHECK(rule1.doubles_gauge_progress);
  DG_CHECK_EQ(rt.adjust_coin_amount(10), 10);
  rt.activate_fam_rule(1);
  DG_CHECK_EQ(rt.adjust_coin_amount(10), 20);
  DG_CHECK_EQ(rt.adjust_coin_amount(-5), -10);
  rt.activate_fam_rule(2);
  DG_CHECK_EQ(rt.adjust_coin_amount(10), 30);
  DG_CHECK_EQ(rt.adjust_coin_amount(0), 0);

  // select_fam_rule is a pure query: it logs its events but does not mutate
  // active_fam_rule_id or ctx, and matches direct g01 for the same seed.
  rt.activate_fam_rule(3);
  rt.state().ctx = base_ctx();
  const bar::RuleContext ctx_before = rt.state().ctx;
  before = rt.state().event_log.size();
  bar::DeterministicRng sel_rng(1234);
  const bar::FamRuleSelection selection = rt.select_fam_rule(sel_rng);
  DG_CHECK(selection.ok);
  DG_CHECK_EQ(selection.weights.size(), 14u);
  DG_CHECK(selection.rule_id > 0);
  DG_CHECK_EQ(rt.state().active_fam_rule_id, 3);
  DG_CHECK(same_ctx(rt.state().ctx, ctx_before));
  expect_logged_exactly(rt, before, selection.events);
  bar::DeterministicRng direct_sel_rng(1234);
  const bar::FamRuleSelection direct_selection =
      bar::select_fam_rule(bundle.catalog, ctx_before, direct_sel_rng, hooks);
  DG_CHECK_EQ(selection.ok, direct_selection.ok);
  DG_CHECK_EQ(selection.rule_id, direct_selection.rule_id);
  DG_CHECK_EQ(selection.weights.size(), direct_selection.weights.size());
  if (selection.weights.size() == direct_selection.weights.size()) {
    for (std::size_t i = 0; i < selection.weights.size(); ++i) {
      DG_CHECK_EQ(selection.weights[i].first, direct_selection.weights[i].first);
      DG_CHECK_NEAR(selection.weights[i].second, direct_selection.weights[i].second,
                    1e-12);
    }
  }
  check_same_events(selection.events, direct_selection.events);

  // Activating rule 0006 halves current Fam intoxication (U04 default floor).
  rt.state().ctx = base_ctx();
  rt.state().ctx.fam_intoxication = 9;
  before = rt.state().event_log.size();
  act = rt.activate_fam_rule(6);
  DG_CHECK_EQ(act.fam_intoxication_after, 4);
  DG_REQUIRE(act.events.size() == 2u);
  DG_CHECK(act.events[0].type == bar::EventType::FamRuleActivated);
  DG_CHECK(act.events[1].type == bar::EventType::FamIntoxicationHalved);
  DG_CHECK_EQ(rt.state().active_fam_rule_id, 6);
  DG_CHECK_EQ(rt.state().ctx.fam_intoxication, 4);
  expect_logged_exactly(rt, before, act.events);

  // Gauge progress lives in BarRuntimeState and flows back into g01.
  rt.activate_fam_rule(0);
  rt.state().ctx = base_ctx();
  rt.state().fam_gauge_progress = 0;
  before = rt.state().event_log.size();
  bar::FamGaugeResult gauge = rt.advance_fam_rule_gauge(1);
  DG_CHECK_EQ(gauge.progress_after, 1);
  DG_CHECK(!gauge.trigger_due);
  DG_CHECK_EQ(rt.state().fam_gauge_progress, 1);
  expect_logged_exactly(rt, before, gauge.events);

  rt.activate_fam_rule(1);
  rt.state().fam_gauge_progress = 0;
  before = rt.state().event_log.size();
  gauge = rt.advance_fam_rule_gauge(1);
  DG_CHECK_EQ(gauge.progress_after, 2);
  DG_CHECK(!gauge.trigger_due);
  DG_CHECK_EQ(rt.state().fam_gauge_progress, 2);
  expect_logged_exactly(rt, before, gauge.events);

  rt.activate_fam_rule(0);
  rt.state().fam_gauge_progress = 2;
  before = rt.state().event_log.size();
  gauge = rt.advance_fam_rule_gauge(1);
  DG_CHECK_EQ(gauge.progress_after, 0);
  DG_CHECK(gauge.trigger_due);
  DG_CHECK_EQ(rt.state().fam_gauge_progress, 0);
  DG_CHECK_EQ(count_events(gauge.events, bar::EventType::FamRuleTriggered), 1);
  expect_logged_exactly(rt, before, gauge.events);

  rt.activate_fam_rule(2);
  rt.state().fam_gauge_progress = 0;
  before = rt.state().event_log.size();
  gauge = rt.advance_fam_rule_gauge(1);
  // Rule 0002 ships MultiplyGlassAlcohol 3.0: 0 + 1*3 = 3 -> trigger.
  DG_CHECK_EQ(gauge.progress_after, 0);
  DG_CHECK(gauge.trigger_due);
  DG_CHECK(gauge.forced_next_turn);
  DG_CHECK_EQ(rt.state().fam_gauge_progress, 0);
  expect_logged_exactly(rt, before, gauge.events);

  // resolve_glass uses state's active rule and buff cards, overriding caller
  // supplied stale copies.
  rt.state().ctx = base_ctx();
  rt.state().buff_cards.clear();
  rt.activate_fam_rule(1);
  rt.add_buff_card(201);
  DG_REQUIRE(rt.state().buff_cards.size() == 1u);
  bar::GlassResolutionInput input;
  input.drink_id = 10;
  input.actor = bar::Actor::Player;
  input.active_fam_rule_id = 999;
  input.buff_card_ids = {999};
  before = rt.state().event_log.size();
  bar::GlassResolution resolution = rt.resolve_glass(input);
  DG_CHECK_EQ(resolution.base_abv, 1);
  DG_CHECK_EQ(resolution.abv_after_multipliers, 2);
  DG_CHECK_EQ(resolution.buff_offset, 1);
  DG_CHECK_EQ(resolution.delta, 3);
  DG_CHECK(!resolution.buffs_ignored);
  expect_logged_exactly(rt, before, resolution.events);

  // Water ignores buff cards but still receives the active ABV multiplier.
  input = bar::GlassResolutionInput{};
  input.drink_id = 30;
  input.actor = bar::Actor::Player;
  before = rt.state().event_log.size();
  resolution = rt.resolve_glass(input);
  DG_CHECK_EQ(resolution.base_abv, -3);
  DG_CHECK_EQ(resolution.abv_after_multipliers, -6);
  DG_CHECK_EQ(resolution.buff_offset, 0);
  DG_CHECK_EQ(resolution.delta, -6);
  DG_CHECK(resolution.buffs_ignored);
  expect_logged_exactly(rt, before, resolution.events);

  // Fam glasses ignore player-held buff cards.
  input = bar::GlassResolutionInput{};
  input.drink_id = 20;
  input.actor = bar::Actor::Fam;
  before = rt.state().event_log.size();
  resolution = rt.resolve_glass(input);
  DG_CHECK_EQ(resolution.base_abv, 5);
  DG_CHECK_EQ(resolution.abv_after_multipliers, 10);
  DG_CHECK_EQ(resolution.buff_offset, 0);
  DG_CHECK_EQ(resolution.delta, 10);
  expect_logged_exactly(rt, before, resolution.events);

  // apply_intoxication updates ctx, handles floor clamping, busts and Last Call.
  rt.activate_fam_rule(0);
  rt.state().ctx = base_ctx();
  rt.state().ctx.player_intoxication = 5;
  rt.state().ctx.fam_intoxication = 4;
  before = rt.state().event_log.size();
  bar::DrinkApplication app = rt.apply_intoxication(bar::Actor::Player, 3);
  DG_CHECK_EQ(app.new_intoxication, 8);
  DG_CHECK_EQ(app.adjusted_intoxication, 8);
  DG_CHECK(app.outcome == bar::BustOutcome::Safe);
  DG_CHECK_EQ(app.state.player_intoxication, 8);
  DG_CHECK_EQ(app.state.fam_intoxication, 4);
  DG_CHECK_EQ(rt.state().ctx.player_intoxication, 8);
  DG_CHECK_EQ(rt.state().ctx.fam_intoxication, 4);
  expect_logged_exactly(rt, before, app.events);

  rt.state().ctx = base_ctx();
  rt.state().ctx.player_intoxication = 14;
  before = rt.state().event_log.size();
  app = rt.apply_intoxication(bar::Actor::Player, 1);
  DG_CHECK_EQ(app.new_intoxication, 15);
  DG_CHECK_EQ(app.adjusted_intoxication, 15);
  DG_CHECK(app.outcome == bar::BustOutcome::Busted);
  DG_CHECK_EQ(rt.state().ctx.player_intoxication, 15);
  expect_logged_exactly(rt, before, app.events);

  rt.state().ctx = base_ctx();
  rt.state().ctx.fam_intoxication = 13;
  rt.state().ctx.fam_alcohol_max = 14;
  rt.activate_fam_rule(14);  // Last Call
  before = rt.state().event_log.size();
  app = rt.apply_intoxication(bar::Actor::Fam, 5);
  DG_CHECK_EQ(app.new_intoxication, 18);
  DG_CHECK_EQ(app.adjusted_intoxication, 8);
  DG_CHECK(app.outcome == bar::BustOutcome::LastCallReset);
  DG_CHECK_EQ(app.state.fam_intoxication, 8);
  DG_CHECK_EQ(rt.state().ctx.fam_intoxication, 8);
  expect_logged_exactly(rt, before, app.events);

  // apply_glass composes resolve_glass + apply_intoxication and logs both.
  rt.activate_fam_rule(0);
  rt.state().ctx = base_ctx();
  rt.state().buff_cards.clear();
  rt.activate_fam_rule(1);
  rt.add_buff_card(201);
  input = bar::GlassResolutionInput{};
  input.drink_id = 10;
  input.actor = bar::Actor::Player;
  before = rt.state().event_log.size();
  const GlassApplication application = rt.apply_glass(input);
  DG_CHECK_EQ(application.resolution.delta, 3);
  DG_CHECK_EQ(application.application.new_intoxication, 3);
  DG_CHECK_EQ(application.application.adjusted_intoxication, 3);
  DG_CHECK(application.application.outcome == bar::BustOutcome::Safe);
  DG_CHECK_EQ(application.application.state.player_intoxication, 3);
  DG_CHECK_EQ(rt.state().ctx.player_intoxication, 3);
  expect_glass_logged_exactly(rt, before, application);

  // Femme's Blessing (0017) updates state.ctx.player_alcohol_max.
  rt.activate_fam_rule(0);
  rt.state().ctx = base_ctx();
  rt.activate_fam_rule(17);
  before = rt.state().event_log.size();
  bar::FemmeBlessingResult blessing = rt.evaluate_femme_blessing(5, 5);
  DG_CHECK(blessing.triggered);
  DG_CHECK_EQ(blessing.player_alcohol_max_after, 4);
  DG_CHECK_EQ(rt.state().ctx.player_alcohol_max, 4);
  expect_logged_exactly(rt, before, blessing.events);

  rt.state().ctx.player_alcohol_max = 14;
  before = rt.state().event_log.size();
  blessing = rt.evaluate_femme_blessing(6, 5);
  DG_CHECK(!blessing.triggered);
  DG_CHECK_EQ(blessing.player_alcohol_max_after, 14);
  DG_CHECK_EQ(rt.state().ctx.player_alcohol_max, 14);
  DG_CHECK(blessing.events.empty());
  expect_logged_exactly(rt, before, blessing.events);

  check_trace_evidence(rt.state().event_log);
  DG_CHECK_EQ(rt.event_hash(), bar::hash_event_log(rt.state().event_log));
}

// ---------------------------------------------------------------------------
// Runtime adapter: skills, buff cards and draw
// ---------------------------------------------------------------------------

DG_TEST(bar_runtime_skills_cards_draw) {
  BarDataBundle bundle;
  std::string error;
  DG_REQUIRE(load_bar_data(DG_GAMEPLAY_DATA_DIR, bundle, &error));
  const bar::RuleHooks hooks = classify_hooks();
  BarRuntime rt(bundle, hooks);
  rt.state().ctx = base_ctx();

  // Card requirements use ctx.player_intoxication / alcohol_max and active rule.
  bar::CardRequirement req = rt.evaluate_card_requirement(1);
  DG_CHECK(req.valid);
  DG_CHECK_EQ(req.active_rank, -1);
  DG_CHECK(req.thresholds == std::vector<int>({1, 13, 25, 37}));
  DG_CHECK(!req.can_use);
  DG_CHECK(req.block_reason == bar::CardBlockReason::IntoxicationTooLow);

  rt.state().ctx.player_intoxication = 13;
  req = rt.evaluate_card_requirement(1);
  DG_CHECK_EQ(req.active_rank, 1);
  DG_CHECK(req.can_use);

  rt.activate_fam_rule(9);  // Pukey Kiss: +20 threshold bonus.
  req = rt.evaluate_card_requirement(1);
  DG_CHECK(req.thresholds == std::vector<int>({21, 33, 45, 57}));
  DG_CHECK_EQ(req.active_rank, -1);
  DG_CHECK(!req.can_use);
  rt.state().ctx.player_intoxication = 21;
  req = rt.evaluate_card_requirement(1);
  DG_CHECK_EQ(req.active_rank, 0);
  DG_CHECK(req.can_use);

  // rank_parameters returns bridged params and propagates g01 unresolved ids.
  const int check_chance[4] = {0, 30, 60, 90};
  for (int rank = 0; rank < 4; ++rank) {
    std::string_view unresolved = "sentinel";
    const bar::SkillRankParameters params = rt.rank_parameters(1, rank, &unresolved);
    DG_CHECK_EQ(params.extra_check_chance, check_chance[rank]);
    DG_CHECK(unresolved.empty());
    DG_CHECK_EQ(params.effects.size(), 1u);
    if (params.effects.size() == 1u) {
      DG_CHECK_EQ(params.effects[0].param, check_chance[rank]);
      DG_CHECK_EQ(params.effects[0].param2, 0);
      DG_CHECK(params.effects[0].has_param);
    }
  }
  {
    std::string_view unresolved;
    bar::SkillRankParameters params = rt.rank_parameters(9, 0, &unresolved);
    DG_CHECK_EQ(S(unresolved), std::string("U15"));
    DG_CHECK(params.shifts_gain_to_fam);
    DG_CHECK_EQ(params.forced_check_cards, 0);
    unresolved = "sentinel";
    params = rt.rank_parameters(4, 0, &unresolved);
    DG_CHECK_EQ(S(unresolved), std::string("U22"));
    DG_CHECK_EQ(params.glass_abv_multiplier, 2);
    params = rt.rank_parameters(4, 1, &unresolved);
    DG_CHECK(unresolved.empty());
    DG_CHECK_EQ(params.glass_abv_multiplier, 3);
    params = rt.rank_parameters(8, 0, &unresolved);
    DG_CHECK_EQ(S(unresolved), std::string("U22"));
    DG_CHECK_EQ(params.coin_spin_speed_percent, 100);
    params = rt.rank_parameters(8, 1, &unresolved);
    DG_CHECK(unresolved.empty());
    DG_CHECK_EQ(params.coin_spin_speed_percent, 50);
    params = rt.rank_parameters(999, 0, &unresolved);
    DG_CHECK(unresolved.empty());
    DG_CHECK(params.effects.empty());
  }

  // resolve_skill_use, including RNG boundary and event log appends.
  rt.activate_fam_rule(0);
  rt.state().ctx = base_ctx();
  {
    bar::SkillUseContext use;
    use.rank = 1;
    use.glass_is_unopened = true;
    SequenceRng proc_rng({29});
    std::size_t before = rt.state().event_log.size();
    const bar::SkillUseOutcome proc = rt.resolve_skill_use(1, use, proc_rng);
    DG_CHECK(proc.ok);
    DG_CHECK(proc.error == bar::SkillUseError::None);
    DG_CHECK(proc.checks_selected_glass);
    DG_CHECK_EQ(proc.extra_glass_check_chance, 30);
    DG_CHECK(proc.extra_glass_check_proc);
    DG_CHECK_EQ(proc_rng.calls(), 1);
    DG_CHECK_EQ(proc.events.size(), 2u);
    expect_logged_exactly(rt, before, proc.events);

    SequenceRng fail_rng({30});
    before = rt.state().event_log.size();
    const bar::SkillUseOutcome fail = rt.resolve_skill_use(1, use, fail_rng);
    DG_CHECK(fail.ok);
    DG_CHECK(!fail.extra_glass_check_proc);
    DG_CHECK_EQ(fail_rng.calls(), 1);
    DG_REQUIRE(fail.events.size() == 2u);
    DG_CHECK_EQ(fail.events[1].c, 0);
    expect_logged_exactly(rt, before, fail.events);

    use.glass_is_unopened = false;
    SequenceRng no_roll_rng({});
    before = rt.state().event_log.size();
    const bar::SkillUseOutcome blocked = rt.resolve_skill_use(1, use, no_roll_rng);
    DG_CHECK(!blocked.ok);
    DG_CHECK(blocked.error == bar::SkillUseError::TargetMustBeUnopenedGlass);
    DG_CHECK(blocked.events.empty());
    DG_CHECK_EQ(no_roll_rng.calls(), 0);
    expect_logged_exactly(rt, before, blocked.events);
  }
  {
    SequenceRng rng({});
    const bar::SkillUseOutcome unknown =
        rt.resolve_skill_use(999, bar::SkillUseContext{}, rng);
    DG_CHECK(!unknown.ok);
    DG_CHECK(unknown.error == bar::SkillUseError::UnknownSkill);
    DG_CHECK(unknown.events.empty());
    const bar::SkillUseOutcome buff =
        rt.resolve_skill_use(101, bar::SkillUseContext{}, rng);
    DG_CHECK(!buff.ok);
    DG_CHECK(buff.error == bar::SkillUseError::UnsupportedSkillKind);
    DG_CHECK(buff.events.empty());
  }

  // Active skill 0007 Doping produces liver buff cards; r15 loops over
  // buff_cards_to_add and calls add_buff_card().
  {
    bar::SkillUseContext use;
    use.rank = 0;
    use.glasses_drunk = 3;
    SequenceRng rng({});
    std::size_t before = rt.state().event_log.size();
    const bar::SkillUseOutcome doping = rt.resolve_skill_use(7, use, rng);
    DG_CHECK(doping.ok);
    DG_CHECK(doping.buff_cards_to_add == std::vector<int>({101, 101, 101}));
    DG_CHECK_EQ(doping.events.size(), 4u);
    expect_logged_exactly(rt, before, doping.events);
  }

  // add_buff_card only stores BuffDebuff cards; tick replaces state.buff_cards.
  rt.state().buff_cards.clear();
  std::size_t before = rt.state().event_log.size();
  bar::BuffCardState card = rt.add_buff_card(101);
  DG_CHECK_EQ(card.skill_id, 101);
  DG_CHECK_EQ(card.remaining_turns, 2);
  DG_CHECK_EQ(rt.state().buff_cards.size(), 1u);
  card = rt.add_buff_card(1);  // Active skill -> not a buff card.
  DG_CHECK_EQ(card.remaining_turns, 0);
  DG_CHECK_EQ(rt.state().buff_cards.size(), 1u);
  card = rt.add_buff_card(201);
  DG_CHECK_EQ(card.skill_id, 201);
  DG_CHECK_EQ(card.remaining_turns, 2);
  DG_CHECK_EQ(rt.state().buff_cards.size(), 2u);
  expect_logged_exactly(rt, before, {});  // add_buff_card emits no events.

  before = rt.state().event_log.size();
  bar::BuffTickResult tick = rt.tick_buff_cards();
  DG_REQUIRE(tick.cards.size() == 2u);
  DG_CHECK_EQ(tick.cards[0].skill_id, 101);
  DG_CHECK_EQ(tick.cards[0].remaining_turns, 1);
  DG_CHECK_EQ(tick.cards[1].skill_id, 201);
  DG_CHECK_EQ(tick.cards[1].remaining_turns, 1);
  DG_CHECK_EQ(rt.state().buff_cards.size(), 2u);
  DG_CHECK_EQ(rt.state().buff_cards[0].remaining_turns, 1);
  DG_CHECK_EQ(count_events(tick.events, bar::EventType::BuffCardTicked), 2);
  expect_logged_exactly(rt, before, tick.events);

  before = rt.state().event_log.size();
  tick = rt.tick_buff_cards();
  DG_CHECK(tick.cards.empty());
  DG_CHECK(rt.state().buff_cards.empty());
  DG_CHECK_EQ(count_events(tick.events, bar::EventType::BuffCardExpired), 2);
  expect_logged_exactly(rt, before, tick.events);

  rt.state().buff_cards = {{104, 0}};
  before = rt.state().event_log.size();
  tick = rt.tick_buff_cards();
  DG_CHECK(tick.cards.empty());
  DG_CHECK_EQ(count_events(tick.events, bar::EventType::BuffCardExpired), 1);
  expect_logged_exactly(rt, before, tick.events);

  // Buff metadata accessors.
  DG_CHECK_EQ(rt.buff_alcohol_offset(101), -1);
  DG_CHECK_EQ(rt.buff_alcohol_offset(104), -4);
  DG_CHECK_EQ(rt.buff_alcohol_offset(201), 1);
  DG_CHECK_EQ(rt.buff_alcohol_offset(204), 4);
  DG_CHECK_EQ(rt.buff_alcohol_offset(1), 0);
  DG_CHECK_EQ(rt.buff_alcohol_offset(999), 0);
  DG_CHECK(rt.is_buff_card(101));
  DG_CHECK(rt.is_buff_card(204));
  DG_CHECK(!rt.is_buff_card(1));
  DG_CHECK(!rt.is_buff_card(999));

  // Draw weights and deterministic draws match direct g01, without logging.
  DG_CHECK_NEAR(rt.skill_draw_weight(1, 0, 5), 70.0, 1e-12);
  DG_CHECK_NEAR(rt.skill_draw_weight(1, 3, 5), 70.0, 1e-12);
  DG_CHECK_NEAR(rt.skill_draw_weight(2, 0, 0), 20.0, 1e-12);
  DG_CHECK_NEAR(rt.skill_draw_weight(2, 1, 1), 14.0, 1e-12);
  DG_CHECK_NEAR(rt.skill_draw_weight(2, 2, 2), 9.8, 1e-12);
  DG_CHECK_EQ(rt.skill_draw_weight(4, 0, 0), 0.0);
  DG_CHECK_EQ(rt.skill_draw_weight(101, 0, 0), 0.0);
  DG_CHECK_EQ(rt.skill_draw_weight(999, 0, 0), 0.0);

  const std::size_t log_before_draw = rt.state().event_log.size();
  bar::DeterministicRng draw_rng(2024);
  bar::DeterministicRng direct_draw_rng(2024);
  for (int i = 0; i < 30; ++i) {
    const std::optional<int> pick = rt.draw_random_skill({}, draw_rng);
    const std::optional<int> direct_pick =
        bar::draw_random_skill(bundle.catalog, {}, direct_draw_rng, hooks);
    DG_CHECK(pick.has_value());
    DG_CHECK(direct_pick.has_value());
    if (pick.has_value() && direct_pick.has_value()) {
      DG_CHECK_EQ(*pick, *direct_pick);
      DG_CHECK(*pick == 1 || *pick == 2 || *pick == 3);
    }
  }
  DG_CHECK_EQ(rt.state().event_log.size(), log_before_draw);
  check_trace_evidence(rt.state().event_log);
  DG_CHECK_EQ(rt.event_hash(), bar::hash_event_log(rt.state().event_log));
}

// ---------------------------------------------------------------------------
// Runtime adapter: progression and key items
// ---------------------------------------------------------------------------

DG_TEST(bar_runtime_progression_key_items) {
  BarDataBundle bundle;
  std::string error;
  DG_REQUIRE(load_bar_data(DG_GAMEPLAY_DATA_DIR, bundle, &error));
  BarRuntime rt(bundle, classify_hooks());
  rt.state().ctx = base_ctx();

  // Level lookup uses ctx.hard_mode for the hard XP thresholds.
  rt.state().ctx.hard_mode = false;
  DG_CHECK(rt.level_for_xp(-1) == nullptr);
  const bar::LevelRowDef* level = rt.level_for_xp(0);
  DG_REQUIRE(level != nullptr);
  DG_CHECK_EQ(level->level, 1);
  DG_CHECK_EQ(rt.level_for_xp(29)->level, 1);
  DG_CHECK_EQ(rt.level_for_xp(30)->level, 2);
  DG_CHECK_EQ(rt.level_for_xp(32)->level, 2);
  DG_CHECK_EQ(rt.level_for_xp(33)->level, 3);
  DG_CHECK_EQ(rt.level_for_xp(124)->level, 19);
  DG_CHECK_EQ(rt.level_for_xp(125)->level, 20);
  DG_CHECK_EQ(rt.level_for_xp(9999)->level, 20);

  rt.state().ctx.hard_mode = true;
  DG_CHECK(rt.level_for_xp(-1) == nullptr);
  DG_CHECK_EQ(rt.level_for_xp(32)->level, 1);
  DG_CHECK_EQ(rt.level_for_xp(33)->level, 2);
  DG_CHECK_EQ(rt.level_for_xp(37)->level, 2);
  DG_CHECK_EQ(rt.level_for_xp(38)->level, 3);
  DG_CHECK_EQ(rt.level_for_xp(191)->level, 20);
  rt.state().ctx.hard_mode = false;

  // Key item linked to defeating the Fam with skill 0009 Pukey Kiss.
  const bar::KeyItemDef* goddess = rt.key_item_for_fam_defeat_skill(9);
  DG_REQUIRE(goddess != nullptr);
  DG_CHECK_EQ(S(goddess->key_item_id), std::string("KEY_GODDESS_FRAGMENT"));
  DG_CHECK(goddess->unlock_drinks_on_first_grant == std::vector<int>({120}));
  DG_CHECK(rt.key_item_for_fam_defeat_skill(1) == nullptr);
  DG_CHECK(rt.key_item_for_fam_defeat_skill(0) == nullptr);
  DG_CHECK(rt.key_item_for_fam_defeat_skill(999) == nullptr);

  // First grant unlocks 0120 and records obtained_key_items.
  rt.state().ctx = base_ctx();
  rt.state().obtained_key_items.clear();
  std::size_t before = rt.state().event_log.size();
  bar::KeyGrantResult grant = rt.grant_key_item("KEY_GODDESS_FRAGMENT");
  DG_CHECK(grant.granted);
  DG_CHECK(grant.unlocked_drinks == std::vector<int>({10, 20, 120}));
  DG_CHECK(rt.state().ctx.unlocked_drinks == std::vector<int>({10, 20, 120}));
  DG_CHECK(rt.state().obtained_key_items ==
           std::vector<std::string>({"KEY_GODDESS_FRAGMENT"}));
  DG_CHECK_EQ(grant.events.size(), 2u);
  DG_CHECK(grant.events[0].type == bar::EventType::KeyItemGranted);
  DG_CHECK(grant.events[1].type == bar::EventType::DrinkUnlocked);
  expect_logged_exactly(rt, before, grant.events);

  // Repeat grant derives first_grant=false from obtained_key_items.
  before = rt.state().event_log.size();
  grant = rt.grant_key_item("KEY_GODDESS_FRAGMENT");
  DG_CHECK(grant.granted);
  DG_CHECK(grant.unlocked_drinks == std::vector<int>({10, 20, 120}));
  DG_CHECK_EQ(grant.events.size(), 1u);
  DG_CHECK_EQ(grant.events[0].b, 0);
  DG_CHECK_EQ(rt.state().obtained_key_items.size(), 1u);
  expect_logged_exactly(rt, before, grant.events);

  // Another first grant is recorded even with no drinks to unlock.
  before = rt.state().event_log.size();
  grant = rt.grant_key_item("KEY_GOLD");
  DG_CHECK(grant.granted);
  DG_CHECK(grant.unlocked_drinks == std::vector<int>({10, 20, 120}));
  DG_CHECK_EQ(grant.events.size(), 1u);
  DG_CHECK_EQ(rt.state().obtained_key_items.size(), 2u);
  expect_logged_exactly(rt, before, grant.events);

  // Unknown key item is a no-op and is not recorded.
  before = rt.state().event_log.size();
  grant = rt.grant_key_item("KEY_UNKNOWN");
  DG_CHECK(!grant.granted);
  DG_CHECK(grant.unlocked_drinks == std::vector<int>({10, 20, 120}));
  DG_CHECK(grant.events.empty());
  DG_CHECK_EQ(rt.state().obtained_key_items.size(), 2u);
  expect_logged_exactly(rt, before, grant.events);

  // Restored obtained list prevents a post-load grant from unlocking again.
  rt.state().ctx = base_ctx();
  rt.state().obtained_key_items = {"KEY_GODDESS_FRAGMENT"};
  before = rt.state().event_log.size();
  grant = rt.grant_key_item("KEY_GODDESS_FRAGMENT");
  DG_CHECK(grant.granted);
  DG_CHECK(grant.unlocked_drinks == std::vector<int>({10, 20}));
  DG_CHECK_EQ(grant.events.size(), 1u);
  DG_CHECK_EQ(grant.events[0].b, 0);
  DG_CHECK_EQ(rt.state().obtained_key_items.size(), 1u);
  expect_logged_exactly(rt, before, grant.events);

  check_trace_evidence(rt.state().event_log);
  DG_CHECK_EQ(rt.event_hash(), bar::hash_event_log(rt.state().event_log));
}

// ---------------------------------------------------------------------------
// Runner
// ---------------------------------------------------------------------------

int main() {
  const auto& tests = dg::test::registry();
  int failed_tests = 0;
  std::printf("Running %llu dg_bar_runtime tests\n",
              static_cast<unsigned long long>(tests.size()));
  for (const auto& test : tests) {
    const int before = dg::test::failure_count();
    std::printf("[ RUN  ] %s\n", test.name.c_str());
    test.fn();
    const int after = dg::test::failure_count();
    if (after == before) {
      std::printf("[  OK  ] %s\n", test.name.c_str());
    } else {
      std::printf("[ FAIL ] %s (%d failed checks)\n", test.name.c_str(),
                  after - before);
      ++failed_tests;
    }
  }
  const int total = static_cast<int>(tests.size());
  std::printf("Summary: %d/%d tests passed, %d failed checks\n",
              total - failed_tests, total, dg::test::failure_count());
  return failed_tests == 0 ? 0 : 1;
}
