// Unit tests for the clean-room bar, drink and skill-item rules module (task g01).
//
// All inputs are deterministic synthetic contexts + typed catalog data generated
// from analysis/gameplay/extracted/data/*.json. No game binaries/assets are read
// at runtime, no clock/network/GPU is touched. DeterministicRng is a host test
// policy (SplitMix64) and is not claimed to reproduce the original game RNG.
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <optional>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "gameplay/bar_rules.h"
#include "test_harness.h"

using namespace dg::gameplay::bar;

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

#ifndef DG_NEAR
#define DG_NEAR DG_CHECK_NEAR
#endif

namespace {

std::string S(std::string_view value) { return std::string(value); }

RuleContext base_ctx() {
  RuleContext ctx;
  ctx.hard_mode = false;
  ctx.player_intoxication = 0;
  ctx.player_alcohol_max = 14;
  ctx.fam_intoxication = 0;
  ctx.fam_alcohol_max = 14;
  ctx.unlocked_drinks = {10, 20};
  ctx.combo_pick = false;
  return ctx;
}

int count_events(const std::vector<BarEvent>& events, EventType type) {
  int count = 0;
  for (const BarEvent& event : events) {
    if (event.type == type) {
      ++count;
    }
  }
  return count;
}

const BarEvent* find_event(const std::vector<BarEvent>& events, EventType type) {
  for (const BarEvent& event : events) {
    if (event.type == type) {
      return &event;
    }
  }
  return nullptr;
}

// Test-local RNG that replays a fixed sequence of uniform() results.
class SequenceRng final : public RandomSource {
 public:
  explicit SequenceRng(std::vector<std::uint32_t> values) : values_(std::move(values)) {}
  std::uint32_t uniform(std::uint32_t bound) override {
    const std::uint32_t value = index_ < values_.size() ? values_[index_++] : 0u;
    return bound == 0 ? 0u : value % bound;
  }
  int calls() const { return static_cast<int>(index_); }

 private:
  std::vector<std::uint32_t> values_;
  std::size_t index_ = 0;
};

void check_trace_evidence(const std::vector<BarEvent>& events) {
  for (const BarEvent& event : events) {
    const EvidenceRef* ref = find_evidence(event.rule_id);
    DG_CHECK(ref != nullptr);
    if (ref != nullptr) {
      DG_CHECK(event.confidence == ref->confidence);
    }
    DG_CHECK(!describe_event(event).empty());
    DG_CHECK(std::string(event_type_name(event.type)) != "Unknown");
  }
}

}  // namespace

// ---------------------------------------------------------------------------
// Catalog / typed data
// ---------------------------------------------------------------------------

DG_TEST(bar_rules_catalog_typed_data) {
  const RulesCatalog& catalog = default_catalog();
  DG_CHECK(&catalog == &default_catalog());

  // ---- Drinks (12) ----
  DG_CHECK_EQ(catalog.drinks.size(), 12u);
  const DrinkDef* d10 = catalog.find_drink(10);
  DG_REQUIRE(d10 != nullptr);
  DG_CHECK_EQ(d10->alcohol, 1);
  DG_CHECK_EQ(d10->tp, 1);
  DG_CHECK(!d10->draw_only_by_transform);
  DG_CHECK(!d10->ignore_per_glass_alcohol_effects);
  DG_CHECK(!d10->is_special);
  DG_CHECK(!d10->alcohol_follows_bartender);
  DG_CHECK_EQ(d10->additional_skills.size(), 3u);
  DG_CHECK_EQ(d10->additional_skills[0].skill_id, 1);
  DG_CHECK_EQ(d10->additional_skills[0].weight, 70);
  DG_CHECK_EQ(d10->additional_skills[1].skill_id, 2);
  DG_CHECK_EQ(d10->additional_skills[1].weight, 20);
  DG_CHECK_EQ(d10->additional_skills[2].skill_id, 3);
  DG_CHECK_EQ(d10->additional_skills[2].weight, 10);
  DG_CHECK_EQ(d10->additional_special_skill, 0);
  DG_CHECK_EQ(S(d10->name_key), std::string("SYS_02BOT_10_00"));

  const DrinkDef* d20 = catalog.find_drink(20);
  DG_REQUIRE(d20 != nullptr);
  DG_CHECK_EQ(d20->alcohol, 5);
  DG_CHECK_EQ(d20->tp, 1);

  const DrinkDef* d30 = catalog.find_drink(30);
  DG_REQUIRE(d30 != nullptr);
  DG_CHECK_EQ(d30->alcohol, -3);
  DG_CHECK(d30->draw_only_by_transform);
  DG_CHECK(d30->ignore_per_glass_alcohol_effects);
  DG_CHECK(!d30->is_special);

  const DrinkDef* d40 = catalog.find_drink(40);
  DG_REQUIRE(d40 != nullptr);
  DG_CHECK_EQ(d40->alcohol, 9);
  DG_CHECK_EQ(d40->tp, 2);
  DG_CHECK(d40->draw_only_by_transform);
  DG_CHECK(!d40->is_special);

  struct SpecialExpect {
    int drink_id;
    int special_skill;
    int tp;
    int alcohol;
  };
  const SpecialExpect specials[] = {
      {50, 8, 2, 1}, {60, 5, 2, 1}, {70, 9, 3, 1}, {80, 6, 0, 5},
      {90, 4, 2, 5}, {100, 10, 3, 5}, {110, 7, 3, 5}};
  for (const SpecialExpect& expected : specials) {
    const DrinkDef* drink = catalog.find_drink(expected.drink_id);
    DG_REQUIRE(drink != nullptr);
    DG_CHECK(drink->is_special);
    DG_CHECK_EQ(drink->additional_special_skill, expected.special_skill);
    DG_CHECK_EQ(drink->tp, expected.tp);
    DG_CHECK_EQ(drink->alcohol, expected.alcohol);
    DG_CHECK(!drink->draw_only_by_transform);
  }

  const DrinkDef* d120 = catalog.find_drink(120);
  DG_REQUIRE(d120 != nullptr);
  DG_CHECK_EQ(d120->alcohol, 1);
  DG_CHECK_EQ(d120->tp, 3);
  DG_CHECK(d120->is_special);
  DG_CHECK(d120->draw_only_by_transform);
  DG_CHECK(d120->alcohol_follows_bartender);
  DG_CHECK_EQ(d120->additional_special_skill, 0);
  DG_CHECK(catalog.find_drink(999) == nullptr);

  // ---- Skill items (21 = 10 active + 8 buff/debuff + 3 legacy) ----
  DG_CHECK_EQ(catalog.skill_items.size(), 21u);
  const SkillItemDef* s1 = catalog.find_skill(1);
  DG_REQUIRE(s1 != nullptr);
  DG_CHECK(s1->kind == SkillKind::Active);
  DG_CHECK(s1->enabled);
  DG_CHECK(s1->can_select);
  DG_CHECK_EQ(s1->random_draw_rate, 70);
  DG_CHECK(s1->has_required_alcohol);
  DG_CHECK_EQ(s1->required_alcohol, 1);
  DG_CHECK(s1->requires_unopened_glass);
  DG_CHECK(!s1->force_move_to_select_glass);
  DG_CHECK_EQ(s1->ranks.size(), 4u);
  DG_CHECK_EQ(S(s1->name_key), std::string("SYS_00TRK_01_00"));

  const SkillItemDef* s2 = catalog.find_skill(2);
  DG_REQUIRE(s2 != nullptr);
  DG_CHECK(s2->has_hand_count_decay);
  DG_NEAR(s2->hand_count_decay, 0.7, 1e-12);
  DG_CHECK_EQ(s2->random_draw_rate, 20);
  const SkillItemDef* s3 = catalog.find_skill(3);
  DG_REQUIRE(s3 != nullptr);
  DG_CHECK(s3->has_hand_count_decay);
  DG_NEAR(s3->hand_count_decay, 0.7, 1e-12);
  DG_CHECK_EQ(s3->random_draw_rate, 10);

  const SkillItemDef* s9 = catalog.find_skill(9);
  DG_REQUIRE(s9 != nullptr);
  DG_CHECK(s9->rank_mode == RankAlcoholMode::OffsetFromAlcoholMax);
  DG_CHECK_EQ(s9->rank_required_alcohol.size(), 4u);
  DG_CHECK_EQ(s9->rank_required_alcohol[0], -4);
  DG_CHECK_EQ(s9->rank_required_alcohol[1], -3);
  DG_CHECK_EQ(s9->rank_required_alcohol[2], -2);
  DG_CHECK_EQ(s9->rank_required_alcohol[3], -1);
  DG_CHECK(!s9->has_required_alcohol);
  DG_CHECK(s9->force_move_to_select_glass);

  const SkillItemDef* s101 = catalog.find_skill(101);
  DG_REQUIRE(s101 != nullptr);
  DG_CHECK(s101->kind == SkillKind::BuffDebuff);
  DG_CHECK(!s101->can_select);
  DG_CHECK(s101->auto_remove);
  DG_CHECK_EQ(s101->auto_remove_remain_turn, 2);
  DG_CHECK(catalog.find_skill(204) != nullptr);

  // Legacy disabled skills share ids 6..8 with active skills.
  const SkillItemDef* l6 = catalog.find_legacy_skill(6);
  DG_REQUIRE(l6 != nullptr);
  DG_CHECK(l6->kind == SkillKind::Legacy);
  DG_CHECK(!l6->enabled);
  DG_CHECK(catalog.find_skill(6)->kind == SkillKind::Active);
  DG_CHECK(catalog.find_legacy_skill(1) == nullptr);
  DG_CHECK(catalog.find_legacy_skill(7)->kind == SkillKind::Legacy);
  DG_CHECK(catalog.find_legacy_skill(8)->kind == SkillKind::Legacy);
  DG_CHECK(catalog.find_skill(999) == nullptr);

  // ---- Fam rules (19) ----
  DG_CHECK_EQ(catalog.fam_rules.size(), 19u);
  const FamRuleDef* f1 = catalog.find_fam_rule(1);
  DG_REQUIRE(f1 != nullptr);
  DG_CHECK(f1->enabled);
  DG_CHECK(f1->cut_in_category == CutInCategory::Rule);
  DG_CHECK_EQ(f1->abilities.size(), 2u);
  DG_CHECK(f1->abilities[0].is_native);
  DG_CHECK(f1->abilities[0].has_magnitude);
  DG_NEAR(f1->abilities[0].magnitude, 2.0, 1e-12);
  DG_NEAR(f1->abilities[1].magnitude, 2.0, 1e-12);
  DG_CHECK_EQ(S(f1->name_key), std::string("SYS_01RUL_01_00"));

  const FamRuleDef* f5 = catalog.find_fam_rule(5);
  DG_REQUIRE(f5 != nullptr);
  DG_CHECK(!f5->enabled);
  DG_CHECK(f5->cut_in_category == CutInCategory::None);
  DG_CHECK_EQ(f5->required_unlocked_special_drink_count, 1);

  const FamRuleDef* f6 = catalog.find_fam_rule(6);
  DG_REQUIRE(f6 != nullptr);
  DG_CHECK(f6->enabled);
  DG_CHECK(f6->cut_in_category == CutInCategory::Bottle);
  DG_CHECK(f6->has_required_fam_alcohol_percent);
  DG_CHECK_EQ(f6->required_fam_alcohol_percent, 50);
  DG_CHECK_EQ(f6->required_unlocked_drinks.size(), 1u);
  DG_CHECK_EQ(f6->required_unlocked_drinks[0], 120);

  const FamRuleDef* f7 = catalog.find_fam_rule(7);
  DG_REQUIRE(f7 != nullptr);
  DG_CHECK_EQ(f7->required_unlocked_special_drink_count, 2);
  DG_CHECK(f7->cut_in_category == CutInCategory::Card);

  const FamRuleDef* f10 = catalog.find_fam_rule(10);
  DG_REQUIRE(f10 != nullptr);
  DG_CHECK(!f10->enabled);
  DG_CHECK(f10->localization_missing);
  DG_CHECK(f10->abilities.empty());
  DG_CHECK(f10->cut_in_category == CutInCategory::None);
  DG_CHECK_EQ(S(f10->name_key), std::string("SYS_01RUL_10_00"));
  DG_CHECK(catalog.find_fam_rule(16)->enabled == false);
  DG_CHECK(catalog.find_fam_rule(18)->cut_in_category == CutInCategory::None);

  // ---- Main rule ----
  const MainRuleDef& main = catalog.main_rule;
  DG_CHECK_EQ(main.initial_alcohol_max, 14);
  DG_CHECK_EQ(main.initial_unlocked_drinks.size(), 2u);
  DG_CHECK_EQ(main.initial_unlocked_drinks[0], 10);
  DG_CHECK_EQ(main.initial_unlocked_drinks[1], 20);
  DG_CHECK_EQ(main.drink_transform_rules.size(), 2u);
  DG_CHECK(main.drink_transform_rules[0].source_type == TransformSource::SpecificDrink);
  DG_CHECK_EQ(main.drink_transform_rules[0].source_drink_id, 10);
  DG_CHECK_EQ(main.drink_transform_rules[0].target_drink_id, 30);
  DG_CHECK_EQ(main.drink_transform_rules[0].rate, 30);
  DG_CHECK(main.drink_transform_rules[0].require_target_unlocked);
  DG_CHECK_EQ(main.drink_transform_rules[1].target_drink_id, 40);
  DG_CHECK_EQ(main.drink_transform_rules[1].rate, 100);
  DG_CHECK(main.drink_transform_rules[1].require_target_unlocked);
  DG_CHECK_EQ(main.drink_deck_patterns.size(), 4u);
  DG_CHECK_EQ(main.drink_deck_patterns[0].strong_count, 1);
  DG_CHECK_EQ(main.drink_deck_patterns[0].weak_count, 2);
  DG_CHECK_EQ(main.drink_deck_patterns[0].weight, 45);
  DG_CHECK_EQ(main.drink_deck_patterns[1].strong_count, 2);
  DG_CHECK_EQ(main.drink_deck_patterns[1].weak_count, 1);
  DG_CHECK_EQ(main.drink_deck_patterns[1].weight, 45);
  DG_CHECK_EQ(main.drink_deck_patterns[2].strong_count, 0);
  DG_CHECK_EQ(main.drink_deck_patterns[2].weak_count, 3);
  DG_CHECK_EQ(main.drink_deck_patterns[2].weight, 5);
  DG_CHECK_EQ(main.drink_deck_patterns[3].strong_count, 3);
  DG_CHECK_EQ(main.drink_deck_patterns[3].weak_count, 0);
  DG_CHECK_EQ(main.drink_deck_patterns[3].weight, 5);
  DG_CHECK_EQ(main.hard_modifiers.fam_skills_ignoring_fam_alcohol_condition.size(), 1u);
  DG_CHECK_EQ(main.hard_modifiers.fam_skills_ignoring_fam_alcohol_condition[0], 6);
  DG_CHECK_EQ(main.hard_modifiers.fam_skill_combo_weight_multipliers.size(), 1u);
  DG_CHECK_EQ(main.hard_modifiers.fam_skill_combo_weight_multipliers[0].rule_id, 6);
  DG_NEAR(main.hard_modifiers.fam_skill_combo_weight_multipliers[0].multiplier, 2.0, 1e-12);
  DG_NEAR(main.hard_modifiers.fam_alcohol_max_multiplier, 1.5, 1e-12);
  DG_CHECK_EQ(main.fam_rule_data_assets.size(), 18u);
  bool has_fam_10 = false;
  bool has_fam_19 = false;
  for (int id : main.fam_rule_data_assets) {
    has_fam_10 = has_fam_10 || id == 10;
    has_fam_19 = has_fam_19 || id == 19;
  }
  DG_CHECK(!has_fam_10);
  DG_CHECK(has_fam_19);
  DG_CHECK_EQ(main.check_skill_item, 1);
  DG_CHECK_EQ(main.self_destruct_trick, 3);
  DG_CHECK_EQ(main.self_destruct_use_count, 3);
  DG_CHECK_EQ(main.max_search_available_count, 4);
  DG_CHECK_EQ(main.search_available_count_denominator, 5);

  // ---- Key items ----
  DG_CHECK_EQ(catalog.key_items.size(), 3u);
  const KeyItemDef* goddess = catalog.find_key_item("KEY_GODDESS_FRAGMENT");
  DG_REQUIRE(goddess != nullptr);
  DG_CHECK_EQ(goddess->unlock_drinks_on_first_grant.size(), 1u);
  DG_CHECK_EQ(goddess->unlock_drinks_on_first_grant[0], 120);
  DG_CHECK_EQ(goddess->granted_on_fam_defeated_by_skill, 9);
  DG_CHECK_EQ(S(goddess->name_key), std::string("SYS_00KEY_03_00"));
  const KeyItemDef* gold = catalog.find_key_item("KEY_GOLD");
  DG_REQUIRE(gold != nullptr);
  DG_CHECK(gold->unlock_drinks_on_first_grant.empty());
  DG_CHECK_EQ(gold->granted_on_fam_defeated_by_skill, 0);
  DG_CHECK(catalog.find_key_item("KEY_MISSING") == nullptr);

  // ---- Deck templates ----
  DG_CHECK_EQ(catalog.deck_templates.size(), 4u);
  DG_REQUIRE(catalog.find_deck_template(0) != nullptr);
  DG_CHECK_EQ(catalog.find_deck_template(0)->rate, 60);
  DG_CHECK_EQ(catalog.find_deck_template(0)->strong_count, 3);
  DG_CHECK_EQ(catalog.find_deck_template(0)->weak_count, 3);
  DG_CHECK_EQ(catalog.find_deck_template(1)->rate, 40);
  DG_CHECK_EQ(catalog.find_deck_template(1)->strong_count, 4);
  DG_CHECK_EQ(catalog.find_deck_template(1)->weak_count, 2);
  DG_CHECK_EQ(catalog.find_deck_template(2)->rate, 0);
  DG_CHECK_EQ(catalog.find_deck_template(2)->strong_count, 5);
  DG_CHECK_EQ(catalog.find_deck_template(2)->weak_count, 1);
  DG_CHECK_EQ(catalog.find_deck_template(3)->rate, 0);
  DG_CHECK_EQ(catalog.find_deck_template(3)->strong_count, 6);
  DG_CHECK_EQ(catalog.find_deck_template(3)->weak_count, 0);
  DG_CHECK(catalog.find_deck_template(4) == nullptr);

  // ---- Level table ----
  DG_CHECK_EQ(catalog.level_table.size(), 20u);
  const LevelRowDef* lvl1 = catalog.find_level(1);
  DG_REQUIRE(lvl1 != nullptr);
  DG_CHECK_EQ(lvl1->xp_to_this_level, 0);
  DG_CHECK_EQ(lvl1->xp_to_this_level_hard, 0);
  DG_CHECK_EQ(lvl1->alcohol_max, 15);
  DG_CHECK_EQ(lvl1->hand_limit, 2);
  DG_CHECK_EQ(lvl1->soul_capacity, 3);
  DG_CHECK_EQ(lvl1->soul_variety, 7);
  const LevelRowDef* lvl2 = catalog.find_level(2);
  DG_REQUIRE(lvl2 != nullptr);
  DG_CHECK_EQ(lvl2->xp_to_this_level, 30);
  DG_CHECK_EQ(lvl2->xp_to_this_level_hard, 33);
  DG_CHECK_EQ(lvl2->alcohol_max, 16);
  const LevelRowDef* lvl3 = catalog.find_level(3);
  DG_REQUIRE(lvl3 != nullptr);
  DG_CHECK_EQ(lvl3->xp_to_this_level, 33);
  DG_CHECK_EQ(lvl3->xp_to_this_level_hard, 38);
  DG_CHECK_EQ(lvl3->lp, 1);
  const LevelRowDef* lvl20 = catalog.find_level(20);
  DG_REQUIRE(lvl20 != nullptr);
  DG_CHECK_EQ(lvl20->alcohol_max, 34);
  DG_CHECK(catalog.find_level(21) == nullptr);
}

DG_TEST(bar_rules_evidence_and_transitions) {
  const auto& evidence = evidence_table();
  DG_CHECK(evidence.size() >= 30u);
  for (std::size_t i = 0; i < evidence.size(); ++i) {
    const EvidenceRef& ref = evidence[i];
    DG_CHECK(!ref.rule_id.empty());
    DG_CHECK(!ref.source.empty());
    DG_CHECK(!ref.locator.empty());
    DG_CHECK(!ref.note.empty());
    DG_CHECK(find_evidence(ref.rule_id) == &ref);
    for (std::size_t j = i + 1; j < evidence.size(); ++j) {
      DG_CHECK(ref.rule_id != evidence[j].rule_id);
    }
  }
  DG_REQUIRE(find_evidence("DATA-MAIN") != nullptr);
  DG_CHECK(find_evidence("DATA-MAIN")->confidence == Confidence::Confirmed);
  DG_REQUIRE(find_evidence("LOC-TRICK") != nullptr);
  DG_CHECK(find_evidence("LOC-TRICK")->confidence == Confidence::Confirmed);
  DG_REQUIRE(find_evidence("PARAM-B09") != nullptr);
  DG_CHECK(find_evidence("PARAM-B09")->confidence == Confidence::Medium);
  DG_REQUIRE(find_evidence("RNG-POLICY") != nullptr);
  DG_CHECK(find_evidence("RNG-POLICY")->confidence == Confidence::Low);
  DG_REQUIRE(find_evidence("MULTIPLY-ALCO-EFFECT") != nullptr);
  DG_CHECK(find_evidence("MULTIPLY-ALCO-EFFECT")->confidence == Confidence::Confirmed);
  DG_REQUIRE(find_evidence("DRINKER-WOULD-BUST") != nullptr);
  DG_CHECK(find_evidence("DRINKER-WOULD-BUST")->confidence == Confidence::Confirmed);
  DG_CHECK(find_evidence("NOT-A-RULE") == nullptr);

  const auto& unresolved = unresolved_mechanics();
  // p87 merge adds U13 "Intoxication floor clamp" on top of the p95 16-entry
  // unresolved register (p87 resolved the gauge multiplier under U12 and kept
  // the remaining gauge policy entries).
  DG_CHECK_EQ(unresolved.size(), 17u);
  for (std::size_t i = 0; i < unresolved.size(); ++i) {
    const UnresolvedMechanic& item = unresolved[i];
    DG_CHECK(!item.id.empty());
    DG_CHECK(!item.title.empty());
    DG_CHECK(!item.unknown.empty());
    DG_CHECK(!item.handling.empty());
    DG_CHECK(!item.follow_up.empty());
    DG_CHECK(!item.rule_ids.empty());
    DG_CHECK(find_unresolved(item.id) == &item);
    for (std::string_view rule_id : item.rule_ids) {
      DG_CHECK(find_evidence(rule_id) != nullptr);
    }
    for (std::size_t j = i + 1; j < unresolved.size(); ++j) {
      DG_CHECK(item.id != unresolved[j].id);
    }
  }
  DG_CHECK(find_unresolved("U24") != nullptr);
  DG_CHECK(find_unresolved("U01") == nullptr);  // resolved: DRINK-CLASSIFY
  DG_CHECK(find_unresolved("U02") == nullptr);  // resolved: FAM-PERCENT
  DG_CHECK(find_unresolved("U10") == nullptr);  // resolved: BARTENDER-ABV
  DG_CHECK(find_unresolved("U15") == nullptr);  // resolved: Pukey Kiss ClearCards
  DG_CHECK(find_unresolved("U22") == nullptr);  // resolved: rank payload defaults
  DG_CHECK(find_unresolved("U23") == nullptr);  // resolved: LEVEL
  DG_CHECK(find_unresolved("U11") == nullptr);  // resolved: FEMME-TRIGGER
  DG_CHECK(find_unresolved("U12") != nullptr);  // Fam rule gauge policy (multiplier resolved)
  DG_CHECK(find_unresolved("U13") != nullptr);  // p87: Intoxication floor clamp
  DG_CHECK_EQ(find_unresolved("U13")->title, std::string("Intoxication floor clamp"));
  DG_CHECK(find_unresolved("U99") == nullptr);

  // Hook/proof register: 9 active blocked hooks + 6 removed proven hooks.
  const auto& hooks = hook_registry();
  DG_CHECK_EQ(hooks.size(), 15u);
  for (std::size_t i = 0; i < hooks.size(); ++i) {
    const HookBinding& b = hooks[i];
    DG_CHECK(!b.hook.empty());
    DG_CHECK(!b.evidence_key.empty());
    DG_CHECK(!b.note.empty());
    DG_CHECK(find_evidence(b.evidence_key) != nullptr);
    DG_CHECK(std::string(hook_status_name(b.status)) != "Unknown");
    DG_CHECK(find_hook_binding(b.hook) == &b);
    if (b.status == HookStatus::ActiveBlocked) {
      const UnresolvedMechanic* u = find_unresolved(b.unresolved_id);
      DG_REQUIRE(u != nullptr);
      bool key_in_rule_ids = false;
      for (std::string_view rule_id : u->rule_ids) {
        if (rule_id == b.evidence_key) {
          key_in_rule_ids = true;
        }
      }
      DG_CHECK(key_in_rule_ids);
    } else {
      DG_CHECK(b.status == HookStatus::RemovedProven);
      DG_CHECK(b.unresolved_id.empty());
      const EvidenceRef* ref = find_evidence(b.evidence_key);
      DG_REQUIRE(ref != nullptr);
      DG_CHECK(ref->confidence == Confidence::Confirmed);
    }
    for (std::size_t j = i + 1; j < hooks.size(); ++j) {
      DG_CHECK(b.hook != hooks[j].hook);
    }
  }
  const HookBinding* removed_classify = find_hook_binding("classify_drink");
  DG_REQUIRE(removed_classify != nullptr);
  DG_CHECK(removed_classify->status == HookStatus::RemovedProven);
  DG_CHECK_EQ(S(removed_classify->evidence_key), std::string("DRINK-CLASSIFY"));
  const HookBinding* removed_divide = find_hook_binding("divide_round");
  DG_REQUIRE(removed_divide != nullptr);
  DG_CHECK(removed_divide->status == HookStatus::RemovedProven);
  DG_CHECK_EQ(S(removed_divide->evidence_key), std::string("MULTIPLY-ALCO-EFFECT"));
  const HookBinding* removed_clamp = find_hook_binding("clamp_intoxication");
  DG_REQUIRE(removed_clamp != nullptr);
  DG_CHECK(removed_clamp->status == HookStatus::RemovedProven);
  DG_CHECK_EQ(S(removed_clamp->evidence_key), std::string("DRINKER-SET-CURRENT"));
  const HookBinding* removed_femme = find_hook_binding("femme_blessing_triggers");
  DG_REQUIRE(removed_femme != nullptr);
  DG_CHECK(removed_femme->status == HookStatus::RemovedProven);
  DG_CHECK_EQ(S(removed_femme->evidence_key), std::string("FEMME-TRIGGER"));
  const HookBinding* removed_fam_percent = find_hook_binding("fam_alcohol_percent_condition");
  DG_REQUIRE(removed_fam_percent != nullptr);
  DG_CHECK(removed_fam_percent->status == HookStatus::RemovedProven);
  DG_CHECK_EQ(S(removed_fam_percent->evidence_key), std::string("FAM-PERCENT"));
  const HookBinding* removed_base_abv = find_hook_binding("resolve_base_abv");
  DG_REQUIRE(removed_base_abv != nullptr);
  DG_CHECK(removed_base_abv->status == HookStatus::RemovedProven);
  DG_CHECK_EQ(S(removed_base_abv->evidence_key), std::string("BARTENDER-ABV"));
  std::size_t active_hooks = 0;
  std::size_t removed_hooks = 0;
  for (const HookBinding& b : hook_registry()) {
    if (b.status == HookStatus::ActiveBlocked) {
      ++active_hooks;
    } else if (b.status == HookStatus::RemovedProven) {
      ++removed_hooks;
    }
  }
  DG_CHECK_EQ(active_hooks, 9u);
  DG_CHECK_EQ(removed_hooks, 6u);
  const HookBinding* fam_halve = find_hook_binding("fam_activation_halve");
  DG_REQUIRE(fam_halve != nullptr);
  DG_CHECK(fam_halve->status == HookStatus::ActiveBlocked);
  DG_CHECK_EQ(S(fam_halve->unresolved_id), std::string("U04"));
  DG_CHECK(find_hook_binding("not_a_hook") == nullptr);

  const auto& transitions = bar_loop_transitions();
  DG_CHECK_EQ(transitions.size(), 27u);
  for (std::size_t i = 0; i < transitions.size(); ++i) {
    const LoopTransitionRef& ref = transitions[i];
    const std::string expected_id = "T" + std::string(i + 1 < 10 ? "0" : "") +
                                    std::to_string(i + 1);
    DG_CHECK_EQ(S(ref.transition_id), expected_id);
    DG_CHECK(!ref.from_state.empty());
    DG_CHECK(!ref.to_state.empty());
    DG_CHECK(!ref.b05_confidence.empty());
    DG_CHECK(!ref.trigger.empty());
    DG_CHECK(!ref.rule_entry.empty());
    DG_CHECK(std::string(confidence_name(ref.confidence)) != "Unknown");
    DG_CHECK(ref.confidence != Confidence::Blocked);
  }
  DG_CHECK_EQ(S(transitions[0].from_state), std::string("Start"));
  DG_CHECK_EQ(S(transitions[0].to_state), std::string("PlayDrinkToBoard"));
  DG_CHECK(transitions[0].confidence == Confidence::Confirmed);
  DG_CHECK(transitions[5].confidence == Confidence::Low);  // T06 hypothesized
  DG_CHECK_EQ(S(transitions[5].b05_confidence), std::string("hypothesized"));
  DG_CHECK(transitions[7].confidence == Confidence::Low);  // T08 hypothesized
  DG_CHECK(transitions[9].confidence == Confidence::Medium);  // T10 mixed
  DG_CHECK(transitions[18].confidence == Confidence::Low);    // T19 hypothesized
  DG_CHECK(transitions[22].confidence == Confidence::Medium); // T23 mixed
  DG_CHECK_EQ(S(transitions[26].transition_id), std::string("T27"));
  DG_CHECK_EQ(S(transitions[26].from_state), std::string("BustBoth"));
  DG_CHECK_EQ(S(transitions[26].to_state), std::string("Terminal (CS_Battle_Draw)"));
}

DG_TEST(bar_rules_proven_drinker_vectors) {
  // BCS_DrinkerStatusComponent::CanDrink (0x144cf6d30): current < max.
  DG_CHECK(can_drink(0, 14));
  DG_CHECK(can_drink(13, 14));
  DG_CHECK(!can_drink(14, 14));
  DG_CHECK(!can_drink(15, 14));
  DG_CHECK(!can_drink(0, 0));
  DG_CHECK(can_drink(-1, 0));
  DG_CHECK(can_drink(-5, 14));

  // WouldBustOnDrink (0x144cfb360 -> 0x144dab4b0):
  // clamp(current + delta, 0) >= max.
  DG_CHECK(would_bust_on_drink(0, 14, 14));
  DG_CHECK(!would_bust_on_drink(0, 13, 14));
  DG_CHECK(would_bust_on_drink(5, 9, 14));
  DG_CHECK(!would_bust_on_drink(5, 8, 14));
  DG_CHECK(!would_bust_on_drink(13, -5, 14));
  DG_CHECK(!would_bust_on_drink(0, -5, 14));  // negative sum clamps to 0 < 14
  DG_CHECK(would_bust_on_drink(0, 100, 14));
  DG_CHECK(!would_bust_on_drink(10, -20, 14));
  DG_CHECK(would_bust_on_drink(14, 0, 14));  // at max: zero delta still busts
  DG_CHECK(!would_bust_on_drink(14, -1, 14));
  DG_CHECK(would_bust_on_drink(4, 1, 4));
  DG_CHECK(!would_bust_on_drink(14, -14, 14));  // sum 0 -> no bust

  // IsBustable getter (0x144cf8d00): strict current > max, unlike >= above.
  DG_CHECK(!is_bustable(14, 14));
  DG_CHECK(!is_bustable(13, 14));
  DG_CHECK(is_bustable(15, 14));
  DG_CHECK(!is_bustable(0, 0));
  DG_CHECK(is_bustable(1, 0));
  DG_CHECK(is_bustable(0, -1));

  // GetAlcoholOverflow (0x144daa4d0): max(0, current - max).
  DG_CHECK_EQ(alcohol_overflow(17, 14), 3);
  DG_CHECK_EQ(alcohol_overflow(14, 14), 0);
  DG_CHECK_EQ(alcohol_overflow(13, 14), 0);
  DG_CHECK_EQ(alcohol_overflow(0, 14), 0);
  DG_CHECK_EQ(alcohol_overflow(20, 0), 20);
  DG_CHECK_EQ(alcohol_overflow(-5, 14), 0);

  // GetAlcoholPercent (0x144daa4f0): max <= 0 -> 0; else min(current/max, 1.0f).
  DG_NEAR(alcohol_percent(7, 14), 0.5f, 1e-6);
  DG_NEAR(alcohol_percent(14, 14), 1.0f, 1e-6);
  DG_NEAR(alcohol_percent(20, 14), 1.0f, 1e-6);
  DG_NEAR(alcohol_percent(0, 14), 0.0f, 1e-6);
  DG_NEAR(alcohol_percent(7, 0), 0.0f, 1e-6);
  DG_NEAR(alcohol_percent(7, -2), 0.0f, 1e-6);
  DG_NEAR(alcohol_percent(-7, 14), -0.5f, 1e-6);  // no lower clamp in original

  // Floor clamp (0x144dab010 cmovg with 0; 0x144da9910 cmovs with 0).
  DG_CHECK_EQ(clamp_intoxication(-100), 0);
  DG_CHECK_EQ(clamp_intoxication(-1), 0);
  DG_CHECK_EQ(clamp_intoxication(0), 0);
  DG_CHECK_EQ(clamp_intoxication(1), 1);
  DG_CHECK_EQ(clamp_intoxication(25), 25);

  // MultiplyAlco (BP_DrinkResultEffect_MultiplyAlco):
  // positive alcohol -> trunc(alcohol * multiplier); alcohol <= 0 unchanged.
  DG_CHECK_EQ(multiply_alcohol_result(5, 0.5), 2);
  DG_CHECK_EQ(multiply_alcohol_result(19, 0.5), 9);
  DG_CHECK_EQ(multiply_alcohol_result(9, 0.5), 4);
  DG_CHECK_EQ(multiply_alcohol_result(1, 0.5), 0);
  DG_CHECK_EQ(multiply_alcohol_result(0, 0.5), 0);
  DG_CHECK_EQ(multiply_alcohol_result(-1, 0.5), -1);
  DG_CHECK_EQ(multiply_alcohol_result(-3, 0.5), -3);
  DG_CHECK_EQ(multiply_alcohol_result(10, 0.25), 2);
  DG_CHECK_EQ(multiply_alcohol_result(7, 0.3), 2);
  DG_CHECK_EQ(multiply_alcohol_result(5, 1.0), 5);

  // Double-Fist RNG (BP_SkillEffect_ReduceAlcoholResultRandom):
  // roll = 1 + uniform(100) in 1..100; success when percent >= roll.
  {
    SequenceRng rng({49});
    int roll = -1;
    DG_CHECK(random_percent_succeeds(50, rng, &roll));
    DG_CHECK_EQ(roll, 50);
    DG_CHECK_EQ(rng.calls(), 1);
  }
  {
    SequenceRng rng({50});
    int roll = -1;
    DG_CHECK(!random_percent_succeeds(50, rng, &roll));
    DG_CHECK_EQ(roll, 51);
  }
  {
    SequenceRng rng({99});
    int roll = -1;
    DG_CHECK(random_percent_succeeds(100, rng, &roll));
    DG_CHECK_EQ(roll, 100);
  }
  {
    SequenceRng rng({0});
    int roll = -1;
    DG_CHECK(!random_percent_succeeds(0, rng, &roll));
    DG_CHECK_EQ(roll, 1);
    int roll_two = -1;
    SequenceRng rng_two({0});
    DG_CHECK(random_percent_succeeds(1, rng_two, &roll_two));
    DG_CHECK_EQ(roll_two, 1);
  }
}

DG_TEST(bar_rules_events_and_rng) {
  DG_CHECK_EQ(hash_event_log({}), 14695981039346656037ULL);
  const BarEvent e1 = make_event(EventType::GlassDraw, "DECK-DRAW", 0, 10, 1);
  const BarEvent e2 = make_event(EventType::GlassDraw, "DECK-DRAW", 0, 10, 1);
  const BarEvent e3 = make_event(EventType::GlassDraw, "DECK-DRAW", 1, 10, 1);
  const BarEvent e4 = make_event(EventType::GlassDraw, "TRANSFORM", 0, 10, 1);
  DG_CHECK_EQ(hash_event_log({e1}), hash_event_log({e2}));
  DG_CHECK(hash_event_log({e1}) != hash_event_log({e3}));
  DG_CHECK(hash_event_log({e1}) != hash_event_log({e4}));
  DG_CHECK(hash_event_log({e1, e3}) != hash_event_log({e3, e1}));
  DG_CHECK_EQ(S(describe_event(e1)),
              std::string("GlassDraw rule=DECK-DRAW conf=Confirmed a=0 b=10 c=1"));
  DG_CHECK_EQ(S(describe_events({e1, e3})),
              S(describe_event(e1)) + "\n" + S(describe_event(e3)));
  DG_CHECK(describe_events({}).empty());
  DG_CHECK_EQ(S(event_type_name(EventType::Unknown)), std::string("Unknown"));
  DG_CHECK_EQ(S(event_type_name(EventType::BustEvaluated)), std::string("BustEvaluated"));
  DG_CHECK_EQ(S(event_type_name(EventType::KeyItemGranted)), std::string("KeyItemGranted"));

  DeterministicRng a(42);
  DeterministicRng b(42);
  DeterministicRng c(43);
  bool differs_from_c = false;
  for (int i = 0; i < 20; ++i) {
    const std::uint64_t va = a.next_u64();
    DG_CHECK_EQ(va, b.next_u64());
    if (va != c.next_u64()) {
      differs_from_c = true;
    }
  }
  DG_CHECK(differs_from_c);
  DeterministicRng d(7);
  DeterministicRng e(7);
  for (int i = 0; i < 200; ++i) {
    const std::uint32_t v = d.uniform(100);
    DG_CHECK(v < 100u);
    DG_CHECK_EQ(v, e.uniform(100));
  }
  DG_CHECK_EQ(d.uniform(0), 0u);
  DG_CHECK(d.uniform(1) == 0u);

  // Enum name helpers
  DG_CHECK_EQ(S(confidence_name(Confidence::Confirmed)), std::string("Confirmed"));
  DG_CHECK_EQ(S(confidence_name(Confidence::Blocked)), std::string("Blocked"));
  DG_CHECK_EQ(S(confidence_name(static_cast<Confidence>(99))), std::string("Unknown"));
  DG_CHECK_EQ(S(drink_strength_name(DrinkStrength::Weak)), std::string("Weak"));
  DG_CHECK_EQ(S(drink_strength_name(DrinkStrength::Strong)), std::string("Strong"));
  DG_CHECK_EQ(S(drink_strength_name(DrinkStrength::Unknown)), std::string("Unknown"));
  DG_CHECK_EQ(S(skill_kind_name(SkillKind::BuffDebuff)), std::string("BuffDebuff"));
  DG_CHECK_EQ(S(skill_kind_name(SkillKind::Legacy)), std::string("Legacy"));
  DG_CHECK_EQ(S(cut_in_category_name(CutInCategory::Bottle)), std::string("Bottle"));
  DG_CHECK_EQ(S(cut_in_category_name(CutInCategory::Card)), std::string("Card"));
  DG_CHECK_EQ(S(cut_in_category_name(CutInCategory::None)), std::string("None"));
  DG_CHECK_EQ(S(actor_name(Actor::Player)), std::string("Player"));
  DG_CHECK_EQ(S(actor_name(Actor::Fam)), std::string("Fam"));
  DG_CHECK_EQ(S(bust_outcome_name(BustOutcome::Safe)), std::string("Safe"));
  DG_CHECK_EQ(S(bust_outcome_name(BustOutcome::LastCallReset)), std::string("LastCallReset"));
  DG_CHECK_EQ(S(bust_outcome_name(BustOutcome::OverkillBusted)), std::string("OverkillBusted"));
  DG_CHECK_EQ(S(bust_outcome_name(BustOutcome::Busted)), std::string("Busted"));
  DG_CHECK_EQ(S(card_block_reason_name(CardBlockReason::IntoxicationTooLow)),
              std::string("IntoxicationTooLow"));
  DG_CHECK_EQ(S(skill_use_error_name(SkillUseError::TargetMustBeUnopenedGlass)),
              std::string("TargetMustBeUnopenedGlass"));
  DG_CHECK_EQ(S(effect_class_name(EffectClass::AddDrawCardByAlcohol)),
              std::string("AddDrawCardByAlcohol"));
  DG_CHECK_EQ(S(effect_class_name(EffectClass::OffsetAlcoholResult)),
              std::string("OffsetAlcoholResult"));
  DG_CHECK_EQ(S(effect_class_name(EffectClass::Unknown)), std::string("Unknown"));
}

DG_TEST(bar_rules_fam_rule_description) {
  const RulesCatalog& catalog = default_catalog();
  const FamRuleBehavior b1 = describe_fam_rule(catalog, 1);
  DG_CHECK(b1.valid);
  DG_CHECK(!b1.blocked);
  DG_CHECK_EQ(b1.rule_id, 1);
  DG_CHECK_EQ(b1.coin_multiplier, 2);
  DG_CHECK_EQ(b1.abv_multiplier, 2);
  DG_CHECK(b1.doubles_gauge_progress);
  DG_CHECK(!b1.triggers_next_turn);
  DG_CHECK(b1.add_bottle_drinks.empty());

  const FamRuleBehavior b2 = describe_fam_rule(catalog, 2);
  DG_CHECK(b2.valid);
  DG_CHECK_EQ(b2.coin_multiplier, 3);
  DG_CHECK_EQ(b2.abv_multiplier, 3);
  DG_CHECK(!b2.doubles_gauge_progress);
  DG_CHECK(b2.triggers_next_turn);

  const FamRuleBehavior b3 = describe_fam_rule(catalog, 3);
  DG_REQUIRE(b3.add_bottle_drinks.size() == 1u);
  DG_CHECK_EQ(b3.add_bottle_drinks[0], 30);
  const FamRuleBehavior b4 = describe_fam_rule(catalog, 4);
  DG_REQUIRE(b4.add_bottle_drinks.size() == 1u);
  DG_CHECK_EQ(b4.add_bottle_drinks[0], 40);

  const FamRuleBehavior b5 = describe_fam_rule(catalog, 5);
  DG_CHECK(b5.valid);
  DG_CHECK(b5.special_weight_doubled);

  const FamRuleBehavior b6 = describe_fam_rule(catalog, 6);
  DG_CHECK(b6.halve_fam_intoxication);
  DG_REQUIRE(b6.add_bottle_drinks.size() == 1u);
  DG_CHECK_EQ(b6.add_bottle_drinks[0], 120);
  DG_CHECK_EQ(b6.coin_multiplier, 1);
  DG_CHECK_EQ(b6.abv_multiplier, 1);

  DG_CHECK(describe_fam_rule(catalog, 7).chaos_trick);
  DG_CHECK(describe_fam_rule(catalog, 8).bottle_abv_min_5);
  DG_CHECK_EQ(describe_fam_rule(catalog, 9).card_requirement_bonus, 20);

  const FamRuleBehavior b10 = describe_fam_rule(catalog, 10);
  DG_CHECK(b10.valid);
  DG_CHECK(b10.blocked);
  DG_CHECK_EQ(b10.coin_multiplier, 1);
  DG_CHECK_EQ(b10.abv_multiplier, 1);
  DG_CHECK(!b10.doubles_gauge_progress);
  DG_CHECK(b10.add_bottle_drinks.empty());

  const FamRuleBehavior b11 = describe_fam_rule(catalog, 11);
  DG_REQUIRE(b11.restrict_bottles_to.size() == 2u);
  DG_CHECK_EQ(b11.restrict_bottles_to[0], 30);
  DG_CHECK_EQ(b11.restrict_bottles_to[1], 40);
  DG_CHECK(describe_fam_rule(catalog, 12).limit_trick_type);
  DG_CHECK(describe_fam_rule(catalog, 13).fam_drink_reduces_alcohol);
  DG_CHECK(describe_fam_rule(catalog, 14).last_call);
  DG_CHECK(describe_fam_rule(catalog, 15).hangover);
  DG_CHECK(describe_fam_rule(catalog, 16).blind_shuffle);
  DG_CHECK(describe_fam_rule(catalog, 17).femme_blessing);
  DG_CHECK(describe_fam_rule(catalog, 18).prohibition);
  DG_CHECK(describe_fam_rule(catalog, 19).trick_tax);

  const FamRuleBehavior unknown = describe_fam_rule(catalog, 999);
  DG_CHECK(!unknown.valid);
  DG_CHECK_EQ(unknown.rule_id, 0);
}

DG_TEST(bar_rules_fam_eligibility_and_selection) {
  const RulesCatalog& catalog = default_catalog();
  RuleContext ctx = base_ctx();
  RuleHooks hooks;

  const std::vector<int> base_eligible = eligible_fam_rules(catalog, ctx, hooks);
  // 19 total - {5,10,16 disabled} - {6 (needs 0120 + 50%), 7 (needs 2 special)} = 14.
  DG_CHECK_EQ(base_eligible.size(), 14u);
  auto contains = [](const std::vector<int>& ids, int id) {
    for (int v : ids) {
      if (v == id) {
        return true;
      }
    }
    return false;
  };
  DG_CHECK(!contains(base_eligible, 5));
  DG_CHECK(!contains(base_eligible, 6));
  DG_CHECK(!contains(base_eligible, 7));
  DG_CHECK(!contains(base_eligible, 10));
  DG_CHECK(!contains(base_eligible, 16));
  DG_CHECK(contains(base_eligible, 1));
  DG_CHECK(contains(base_eligible, 18));
  DG_CHECK(contains(base_eligible, 19));
  // Catalog order is preserved.
  for (std::size_t i = 1; i < base_eligible.size(); ++i) {
    DG_CHECK(base_eligible[i - 1] < base_eligible[i]);
  }

  std::string reason;
  const FamRuleDef* f5 = catalog.find_fam_rule(5);
  const FamRuleDef* f6 = catalog.find_fam_rule(6);
  const FamRuleDef* f7 = catalog.find_fam_rule(7);
  DG_REQUIRE(f5 != nullptr && f6 != nullptr && f7 != nullptr);
  DG_CHECK(!fam_rule_eligible(catalog, *f5, ctx, hooks, &reason));
  DG_CHECK_EQ(reason, std::string("disabled"));
  DG_CHECK(!fam_rule_eligible(catalog, *f6, ctx, hooks, &reason));
  DG_CHECK_EQ(reason, std::string("requires unlocked drink 120"));
  DG_CHECK(!fam_rule_eligible(catalog, *f7, ctx, hooks, &reason));
  DG_CHECK_EQ(reason, std::string("requires 2 unlocked special drink(s), have 0"));

  ctx.unlocked_drinks = {10, 20, 120};
  DG_CHECK(!fam_rule_eligible(catalog, *f6, ctx, hooks, &reason));
  DG_CHECK_EQ(reason, std::string("fam alcohol percent condition not met"));
  DG_CHECK(!fam_rule_eligible(catalog, *f7, ctx, hooks, &reason));
  DG_CHECK_EQ(reason, std::string("requires 2 unlocked special drink(s), have 1"));

  // Rule 0009 card bonus etc does not affect eligibility; special count uses typed is_special.
  ctx.unlocked_drinks = {10, 20, 50, 60, 120};
  ctx.fam_intoxication = 0;
  ctx.fam_alcohol_max = 14;
  const std::vector<int> unlocked_eligible = eligible_fam_rules(catalog, ctx, hooks);
  DG_CHECK(contains(unlocked_eligible, 7));
  DG_CHECK(!contains(unlocked_eligible, 6));
  DG_CHECK_EQ(unlocked_eligible.size(), 15u);

  // 50% threshold reference: fam_intoxication * 100 >= 50 * fam_max.
  ctx.fam_intoxication = 7;
  DG_CHECK(fam_rule_eligible(catalog, *f6, ctx, hooks, &reason));
  DG_CHECK_EQ(reason, std::string("eligible"));
  ctx.fam_intoxication = 6;
  DG_CHECK(!fam_rule_eligible(catalog, *f6, ctx, hooks, &reason));
  ctx.fam_alcohol_max = 0;
  ctx.fam_intoxication = 10;
  DG_CHECK(!fam_rule_eligible(catalog, *f6, ctx, hooks, &reason));

  // U02 recovered gate 0x144dcda50: signed 64-bit cross-multiply, pct<=0 passes,
  // max<=0 fails. INT_MAX*100 must not overflow 32-bit.
  DG_CHECK(fam_skill_percent_condition(7, 14, 50));
  DG_CHECK(!fam_skill_percent_condition(6, 14, 50));
  DG_CHECK(fam_skill_percent_condition(0, 0, 0));
  DG_CHECK(fam_skill_percent_condition(0, -5, 0));
  DG_CHECK(!fam_skill_percent_condition(10, 0, 50));
  DG_CHECK(fam_skill_percent_condition(std::numeric_limits<int>::max(), 100, 50));
  DG_CHECK(fam_skill_percent_condition(std::numeric_limits<int>::max(), 100,
                                       std::numeric_limits<int>::max()));

  // U02 hook removed: eligibility uses fam_skill_percent_condition() directly.
  ctx.fam_alcohol_max = 20;
  ctx.fam_intoxication = 2;
  DG_CHECK(!fam_rule_eligible(catalog, *f6, ctx, hooks, &reason));
  DG_CHECK_EQ(reason, std::string("fam alcohol percent condition not met"));
  ctx.fam_intoxication = 10;  // 10/20 == 50%
  DG_CHECK(fam_rule_eligible(catalog, *f6, ctx, hooks, &reason));
  DG_CHECK_EQ(reason, std::string("eligible"));

  // Hard mode ignores the alcohol condition for 0006.
  ctx.hard_mode = true;
  ctx.fam_intoxication = 0;
  ctx.fam_alcohol_max = 20;
  DG_CHECK(fam_rule_eligible(catalog, *f6, ctx, hooks, &reason));
  ctx.hard_mode = false;
  DG_CHECK(!fam_rule_eligible(catalog, *f6, ctx, hooks, &reason));

  // Selection: weights in catalog order, deterministic RNG, FamRuleSelected event.
  RuleContext sel_ctx = base_ctx();
  DeterministicRng rng(1234);
  const FamRuleSelection sel = select_fam_rule(catalog, sel_ctx, rng, hooks);
  DG_CHECK(sel.ok);
  DG_CHECK_EQ(sel.weights.size(), 14u);
  DG_CHECK(contains(base_eligible, sel.rule_id));
  for (const auto& entry : sel.weights) {
    DG_NEAR(entry.second, 1.0, 1e-12);
  }
  DG_REQUIRE(sel.events.size() == 1u);
  DG_CHECK(sel.events[0].type == EventType::FamRuleSelected);
  DG_CHECK_EQ(S(sel.events[0].rule_id), std::string("FAM-SELECT"));
  DG_CHECK_EQ(sel.events[0].a, sel.rule_id);
  check_trace_evidence(sel.events);

  // Hard mode + combo pick multiplies 0006 weight by 2.0.
  sel_ctx.hard_mode = true;
  sel_ctx.combo_pick = true;
  sel_ctx.unlocked_drinks = {10, 20, 50, 60, 120};
  sel_ctx.fam_intoxication = 0;
  sel_ctx.fam_alcohol_max = 14;
  DeterministicRng rng2(99);
  const FamRuleSelection combo = select_fam_rule(catalog, sel_ctx, rng2, hooks);
  DG_CHECK(combo.ok);
  DG_CHECK_EQ(combo.weights.size(), 16u);
  bool saw_six = false;
  for (const auto& entry : combo.weights) {
    if (entry.first == 6) {
      saw_six = true;
      DG_NEAR(entry.second, 2.0, 1e-12);
    } else {
      DG_NEAR(entry.second, 1.0, 1e-12);
    }
  }
  DG_CHECK(saw_six);
  // Without combo_pick the multiplier does not apply.
  sel_ctx.combo_pick = false;
  DeterministicRng rng3(99);
  const FamRuleSelection non_combo = select_fam_rule(catalog, sel_ctx, rng3, hooks);
  DG_CHECK(non_combo.ok);
  for (const auto& entry : non_combo.weights) {
    DG_NEAR(entry.second, 1.0, 1e-12);
  }

  // Hook weight override: only rule 3 has positive weight -> always selected.
  double seen_ref_rule6 = -1.0;
  double seen_ref_other = -1.0;
  RuleHooks weight_hooks;
  weight_hooks.fam_rule_weight = [&](const FamRuleDef& rule, const RuleContext&, double reference) {
    if (rule.rule_id == 6) {
      seen_ref_rule6 = reference;
    } else if (rule.rule_id == 3) {
      seen_ref_other = reference;
    }
    return rule.rule_id == 3 ? 5.0 : 0.0;
  };
  sel_ctx.combo_pick = true;
  DeterministicRng rng4(5);
  const FamRuleSelection forced = select_fam_rule(catalog, sel_ctx, rng4, weight_hooks);
  DG_CHECK(forced.ok);
  DG_CHECK_EQ(forced.rule_id, 3);
  DG_NEAR(seen_ref_rule6, 2.0, 1e-12);
  DG_NEAR(seen_ref_other, 1.0, 1e-12);

  // All weights non-positive -> failure, no selection.
  RuleHooks zero_hooks;
  zero_hooks.fam_rule_weight = [](const FamRuleDef&, const RuleContext&, double) { return 0.0; };
  DeterministicRng rng5(5);
  const FamRuleSelection none = select_fam_rule(catalog, sel_ctx, rng5, zero_hooks);
  DG_CHECK(!none.ok);
  DG_CHECK(!none.error.empty());
  DG_CHECK(none.events.empty());

  // No eligible rules in a catalog copy.
  RulesCatalog tiny = catalog;
  for (FamRuleDef& rule : tiny.fam_rules) {
    rule.enabled = false;
  }
  RuleContext tiny_ctx = base_ctx();
  DeterministicRng rng6(5);
  const FamRuleSelection empty = select_fam_rule(tiny, tiny_ctx, rng6, RuleHooks{});
  DG_CHECK(!empty.ok);
  DG_CHECK_EQ(empty.error, std::string("no eligible Fam rules"));
  DG_CHECK(empty.weights.empty());
}

DG_TEST(bar_rules_fam_gauge_coins_activation) {
  const RulesCatalog& catalog = default_catalog();
  const RuleHooks no_hooks;

  FamGaugeResult g = advance_fam_rule_gauge(catalog, 0, 1, 0, no_hooks);
  DG_CHECK_EQ(g.progress_after, 1);
  DG_CHECK(!g.trigger_due);
  DG_CHECK(!g.forced_next_turn);
  DG_REQUIRE(g.events.size() == 1u);
  DG_CHECK(g.events[0].type == EventType::FamGaugeProgressed);
  DG_CHECK_EQ(g.events[0].a, 1);
  DG_CHECK_EQ(g.events[0].b, 1);
  DG_CHECK_EQ(g.events[0].c, 0);
  check_trace_evidence(g.events);

  g = advance_fam_rule_gauge(catalog, 2, 1, 0, no_hooks);
  DG_CHECK_EQ(g.progress_after, 0);
  DG_CHECK(g.trigger_due);
  DG_REQUIRE(g.events.size() == 2u);
  DG_CHECK(g.events[0].type == EventType::FamGaugeProgressed);
  DG_CHECK_EQ(g.events[0].a, 0);
  DG_CHECK_EQ(g.events[0].c, 1);
  DG_CHECK(g.events[1].type == EventType::FamRuleTriggered);
  DG_CHECK_EQ(g.events[1].a, 0);
  DG_CHECK_EQ(g.events[1].b, 3);

  g = advance_fam_rule_gauge(catalog, 1, 2, 0, no_hooks);
  DG_CHECK_EQ(g.progress_after, 0);
  DG_CHECK(g.trigger_due);
  DG_CHECK_EQ(count_events(g.events, EventType::FamRuleTriggered), 1);

  g = advance_fam_rule_gauge(catalog, 0, 3, 0, no_hooks);
  DG_CHECK_EQ(g.progress_after, 0);
  DG_CHECK(g.trigger_due);

  // Rule 0001 doubles gauge progress; remainder carries.
  g = advance_fam_rule_gauge(catalog, 0, 1, 1, no_hooks);
  DG_CHECK_EQ(g.progress_after, 2);
  DG_CHECK(!g.trigger_due);
  DG_CHECK(!g.forced_next_turn);
  DG_REQUIRE(g.events.size() == 1u);
  DG_CHECK_EQ(g.events[0].a, 2);
  DG_CHECK_EQ(g.events[0].c, 0);
  g = advance_fam_rule_gauge(catalog, 0, 2, 1, no_hooks);
  DG_CHECK_EQ(g.progress_after, 1);  // raw 4 -> threshold 3, remainder 1
  DG_CHECK(g.trigger_due);
  DG_REQUIRE(g.events.size() == 2u);
  DG_CHECK_EQ(g.events[0].a, 1);
  DG_CHECK_EQ(g.events[0].b, 2);
  DG_CHECK_EQ(g.events[0].c, 1);
  DG_CHECK_EQ(g.events[1].a, 1);
  DG_CHECK_EQ(g.events[1].b, 3);

  // Rule 0002 marks "trigger next turn" and ships MultiplyGlassAlcohol 3.0:
  // native 0x144dd4630 installs gauge multiplier 3, 0x144df2fa0 scales drinks.
  g = advance_fam_rule_gauge(catalog, 0, 1, 2, no_hooks);
  DG_CHECK_EQ(g.progress_after, 0);  // 0 + 1*3 = 3 -> trigger, carry 0
  DG_CHECK(g.trigger_due);
  DG_CHECK(g.forced_next_turn);
  DG_REQUIRE(g.events.size() == 2u);
  DG_CHECK_EQ(g.events[0].a, 0);
  DG_CHECK_EQ(g.events[0].b, 1);
  DG_CHECK_EQ(g.events[0].c, 1);
  DG_CHECK_EQ(g.events[1].a, 0);
  DG_CHECK_EQ(g.events[1].b, 3);
  g = advance_fam_rule_gauge(catalog, 0, 2, 2, no_hooks);
  DG_CHECK_EQ(g.progress_after, 3);  // 0 + 2*3 = 6 -> trigger, carry 3
  DG_CHECK(g.trigger_due);
  DG_CHECK(g.forced_next_turn);
  g = advance_fam_rule_gauge(catalog, 0, 1, 14, no_hooks);
  DG_CHECK(!g.forced_next_turn);
  DG_CHECK_EQ(g.progress_after, 1);

  // Zero glasses does not emit events.
  g = advance_fam_rule_gauge(catalog, 2, 0, 0, no_hooks);
  DG_CHECK_EQ(g.progress_after, 2);
  DG_CHECK(!g.trigger_due);
  DG_CHECK(g.events.empty());

  // Gauge hook receives reference result and overrides output.
  RuleHooks gauge_hooks;
  int got_before = -1;
  int got_glasses = -1;
  int got_rule = -1;
  FamGaugeOutput got_reference;
  gauge_hooks.fam_rule_trigger = [&](int progress_before, int glasses, int active_rule,
                                     const FamGaugeOutput& reference) {
    got_before = progress_before;
    got_glasses = glasses;
    got_rule = active_rule;
    got_reference = reference;
    return FamGaugeOutput{77, true};
  };
  g = advance_fam_rule_gauge(catalog, 1, 1, 1, gauge_hooks);
  DG_CHECK_EQ(got_before, 1);
  DG_CHECK_EQ(got_glasses, 1);
  DG_CHECK_EQ(got_rule, 1);
  DG_CHECK_EQ(got_reference.progress_after, 0);
  DG_CHECK(got_reference.trigger_due);
  DG_CHECK_EQ(g.progress_after, 77);
  DG_CHECK(g.trigger_due);
  DG_CHECK(!g.forced_next_turn);
  DG_REQUIRE(g.events.size() == 2u);
  DG_CHECK_EQ(g.events[0].a, 77);
  DG_CHECK_EQ(g.events[1].a, 77);
  DG_CHECK_EQ(g.events[1].b, 3);

  // Coin multiplier applies to earned and spent amounts.
  DG_CHECK_EQ(adjust_coin_amount(catalog, 10, 0), 10);
  DG_CHECK_EQ(adjust_coin_amount(catalog, 10, 1), 20);
  DG_CHECK_EQ(adjust_coin_amount(catalog, 10, 2), 30);
  DG_CHECK_EQ(adjust_coin_amount(catalog, -5, 1), -10);
  DG_CHECK_EQ(adjust_coin_amount(catalog, -5, 2), -15);
  DG_CHECK_EQ(adjust_coin_amount(catalog, 10, 14), 10);
  DG_CHECK_EQ(adjust_coin_amount(catalog, 10, 10), 10);
  DG_CHECK_EQ(adjust_coin_amount(catalog, 10, 99), 10);
  DG_CHECK_EQ(adjust_coin_amount(catalog, 0, 2), 0);

  // Activating 0006 halves current Fam intoxication (U04).
  FamActivationResult act = apply_fam_rule_activation(catalog, 6, 9, no_hooks);
  DG_CHECK_EQ(act.fam_intoxication_after, 4);
  DG_REQUIRE(act.events.size() == 2u);
  DG_CHECK(act.events[0].type == EventType::FamRuleActivated);
  DG_CHECK_EQ(S(act.events[0].rule_id), std::string("FAM-ACTIVATE"));
  DG_CHECK_EQ(act.events[0].a, 6);
  DG_CHECK_EQ(act.events[0].b, 1);
  DG_CHECK_EQ(act.events[0].c, 1);
  DG_CHECK(act.events[1].type == EventType::FamIntoxicationHalved);
  DG_CHECK_EQ(act.events[1].a, 6);
  DG_CHECK_EQ(act.events[1].b, 9);
  DG_CHECK_EQ(act.events[1].c, 4);
  check_trace_evidence(act.events);

  act = apply_fam_rule_activation(catalog, 1, 9, no_hooks);
  DG_CHECK_EQ(act.fam_intoxication_after, 9);
  DG_REQUIRE(act.events.size() == 1u);
  DG_CHECK_EQ(act.events[0].a, 1);
  DG_CHECK_EQ(act.events[0].b, 2);
  DG_CHECK_EQ(act.events[0].c, 2);

  act = apply_fam_rule_activation(catalog, 2, 9, no_hooks);
  DG_CHECK_EQ(act.fam_intoxication_after, 9);
  DG_REQUIRE(act.events.size() == 1u);
  DG_CHECK_EQ(act.events[0].b, 3);
  DG_CHECK_EQ(act.events[0].c, 3);

  act = apply_fam_rule_activation(catalog, 10, 9, no_hooks);
  DG_CHECK_EQ(act.fam_intoxication_after, 9);
  DG_CHECK(act.events.empty());

  act = apply_fam_rule_activation(catalog, 18, 9, no_hooks);
  DG_CHECK_EQ(act.fam_intoxication_after, 9);
  DG_REQUIRE(act.events.size() == 1u);
  DG_CHECK_EQ(act.events[0].a, 18);
  DG_CHECK_EQ(act.events[0].b, 1);
  DG_CHECK_EQ(act.events[0].c, 1);

  act = apply_fam_rule_activation(catalog, 999, 9, no_hooks);
  DG_CHECK_EQ(act.fam_intoxication_after, 9);
  DG_CHECK(act.events.empty());

  // Remaining U04 blocker: 0006 activation halving is isolated behind
  // fam_activation_halve (Double-Fist rounding is proven separately).
  RuleHooks halve_hooks;
  int halve_input = -1;
  halve_hooks.fam_activation_halve = [&](int before) {
    halve_input = before;
    return before / 2 + 1;
  };
  act = apply_fam_rule_activation(catalog, 6, 9, halve_hooks);
  DG_CHECK_EQ(halve_input, 9);
  DG_CHECK_EQ(act.fam_intoxication_after, 5);
  DG_REQUIRE(act.events.size() == 2u);
  DG_CHECK_EQ(act.events[1].c, 5);
}

DG_TEST(bar_rules_bottle_options) {
  const RulesCatalog& catalog = default_catalog();
  RuleContext ctx = base_ctx();
  ctx.unlocked_drinks = {10, 20, 30, 40};

  BottleOptionsResult r = build_bottle_options(catalog, ctx, 0);
  DG_REQUIRE(r.options.size() == 2u);
  DG_CHECK_EQ(r.options[0].drink_id, 10);
  DG_CHECK_EQ(r.options[0].weight, 1);
  DG_CHECK_EQ(r.options[1].drink_id, 20);
  DG_CHECK_EQ(r.options[1].weight, 1);
  DG_REQUIRE(r.events.size() == 1u);
  DG_CHECK(r.events[0].type == EventType::BottleOptionsBuilt);
  DG_CHECK_EQ(S(r.events[0].rule_id), std::string("BOTTLE-OPTIONS"));
  DG_CHECK_EQ(r.events[0].a, 2);
  check_trace_evidence(r.events);

  // Empty unlocked list -> no options.
  ctx.unlocked_drinks.clear();
  r = build_bottle_options(catalog, ctx, 0);
  DG_CHECK(r.options.empty());
  DG_REQUIRE(r.events.size() == 1u);
  DG_CHECK_EQ(r.events[0].a, 0);

  // Rule 0003 adds Water (0030) even though it is bDrawOnlyByTransform.
  ctx = base_ctx();
  r = build_bottle_options(catalog, ctx, 3);
  DG_REQUIRE(r.options.size() == 3u);
  DG_CHECK_EQ(r.options[0].drink_id, 10);
  DG_CHECK_EQ(r.options[1].drink_id, 20);
  DG_CHECK_EQ(r.options[2].drink_id, 30);
  DG_CHECK_EQ(r.options[2].weight, 1);
  DG_REQUIRE(r.events.size() == 2u);
  DG_CHECK(r.events[0].type == EventType::BottleOptionsBuilt);
  DG_CHECK_EQ(r.events[0].a, 3);
  DG_CHECK(r.events[1].type == EventType::BottleAddedByRule);
  DG_CHECK_EQ(r.events[1].a, 30);
  DG_CHECK_EQ(r.events[1].b, 3);
  check_trace_evidence(r.events);

  // Rule 0004 adds Hellspirytus (0040).
  r = build_bottle_options(catalog, ctx, 4);
  DG_REQUIRE(r.options.size() == 3u);
  DG_CHECK_EQ(r.options[2].drink_id, 40);
  DG_REQUIRE(r.events.size() == 2u);
  DG_CHECK(r.events[1].type == EventType::BottleAddedByRule);
  DG_CHECK_EQ(r.events[1].a, 40);
  DG_CHECK_EQ(r.events[1].b, 4);

  // Rule 0006 adds Astaquila (0120).
  r = build_bottle_options(catalog, ctx, 6);
  DG_REQUIRE(r.options.size() == 3u);
  DG_CHECK_EQ(r.options[2].drink_id, 120);
  DG_CHECK_EQ(r.options[2].weight, 1);
  DG_REQUIRE(r.events.size() == 2u);
  DG_CHECK_EQ(r.events[1].a, 120);
  DG_CHECK_EQ(r.events[1].b, 6);

  // Rule 0006 adds Astaquila alongside regular unlocked bottles (80 is a
  // regular special bottle, not draw-only).
  ctx.unlocked_drinks = {10, 20, 80};
  r = build_bottle_options(catalog, ctx, 6);
  DG_REQUIRE(r.options.size() == 4u);
  DG_CHECK_EQ(r.options[0].drink_id, 10);
  DG_CHECK_EQ(r.options[1].drink_id, 20);
  DG_CHECK_EQ(r.options[2].drink_id, 80);
  DG_CHECK_EQ(r.options[2].weight, 1);
  DG_CHECK_EQ(r.options[3].drink_id, 120);
  DG_REQUIRE(r.events.size() == 2u);
  DG_CHECK_EQ(r.events[1].a, 120);

  // Rule 0005 (disabled, but behaviour table) doubles special drink weights.
  ctx = base_ctx();
  ctx.unlocked_drinks = {10, 20, 50, 60};
  r = build_bottle_options(catalog, ctx, 5);
  DG_REQUIRE(r.options.size() == 4u);
  DG_CHECK_EQ(r.options[0].drink_id, 10);
  DG_CHECK_EQ(r.options[0].weight, 1);
  DG_CHECK_EQ(r.options[1].drink_id, 20);
  DG_CHECK_EQ(r.options[1].weight, 1);
  DG_CHECK_EQ(r.options[2].drink_id, 50);
  DG_CHECK_EQ(r.options[2].weight, 2);
  DG_CHECK_EQ(r.options[3].drink_id, 60);
  DG_CHECK_EQ(r.options[3].weight, 2);
  DG_REQUIRE(r.events.size() == 3u);
  DG_CHECK(r.events[0].type == EventType::BottleOptionsBuilt);
  DG_CHECK_EQ(r.events[0].a, 4);
  DG_CHECK(r.events[1].type == EventType::BottleWeightModified);
  DG_CHECK_EQ(r.events[1].a, 50);
  DG_CHECK_EQ(r.events[1].b, 2);
  DG_CHECK(r.events[2].type == EventType::BottleWeightModified);
  DG_CHECK_EQ(r.events[2].a, 60);
  DG_CHECK_EQ(r.events[2].b, 2);
  check_trace_evidence(r.events);

  // Rule 0011 restricts bottle options to Water + Hellspirytus.
  ctx = base_ctx();
  ctx.unlocked_drinks = {10, 20, 50};
  r = build_bottle_options(catalog, ctx, 11);
  DG_REQUIRE(r.options.size() == 2u);
  DG_CHECK_EQ(r.options[0].drink_id, 30);
  DG_CHECK_EQ(r.options[0].weight, 1);
  DG_CHECK_EQ(r.options[1].drink_id, 40);
  DG_CHECK_EQ(r.options[1].weight, 1);
  DG_CHECK_EQ(count_events(r.events, EventType::BottleExcludedByRule), 3);
  DG_CHECK_EQ(count_events(r.events, EventType::BottleAddedByRule), 2);
  DG_CHECK(r.events[0].type == EventType::BottleOptionsBuilt);
  DG_CHECK_EQ(r.events[0].a, 2);
  check_trace_evidence(r.events);

  // Rule 0008 filters out options with base ABV < 5.
  ctx = base_ctx();
  ctx.unlocked_drinks = {10, 20, 50, 80, 90, 120};  // 120 is draw-only -> not in base pool
  r = build_bottle_options(catalog, ctx, 8);
  DG_REQUIRE(r.options.size() == 3u);
  DG_CHECK_EQ(r.options[0].drink_id, 20);
  DG_CHECK_EQ(r.options[1].drink_id, 80);
  DG_CHECK_EQ(r.options[2].drink_id, 90);
  DG_CHECK_EQ(count_events(r.events, EventType::BottleExcludedByRule), 2);
  DG_REQUIRE(r.events.size() == 3u);
  DG_CHECK(r.events[0].type == EventType::BottleOptionsBuilt);
  DG_CHECK_EQ(r.events[0].a, 3);
  DG_CHECK_EQ(r.events[1].a, 10);
  DG_CHECK_EQ(r.events[1].b, 8);
  DG_CHECK_EQ(r.events[2].a, 50);
  DG_CHECK_EQ(r.events[2].b, 8);
  check_trace_evidence(r.events);

  // Rule 0006 adds Astaquila; baseline call keeps all 5 regular unlocked bottles.
  r = build_bottle_options(catalog, ctx, 0);
  DG_CHECK_EQ(r.options.size(), 5u);
}

DG_TEST(bar_rules_transforms_and_deck) {
  const RulesCatalog& catalog = default_catalog();
  const RuleHooks hooks;

  // SpecificDrink 0010 -> 0030 (rate 30) then 0010 -> 0040 (rate 100); both need
  // target unlocked.
  const std::vector<int> unlocked_all = {10, 20, 30, 40};
  int seen_30 = 0;
  int seen_40 = 0;
  for (int seed = 0; seed < 200; ++seed) {
    DeterministicRng rng(static_cast<std::uint64_t>(seed));
    const int out = reference_resolve_transform(catalog, 10, unlocked_all, hooks, rng);
    DG_CHECK(out == 30 || out == 40);
    if (out == 30) {
      ++seen_30;
    } else {
      ++seen_40;
    }
  }
  DG_CHECK(seen_30 > 0);
  DG_CHECK(seen_40 > 0);
  DG_CHECK(seen_40 > seen_30);

  // Initial unlocked {10,20}: targets 30/40 are not unlocked -> no transform.
  for (int seed = 0; seed < 50; ++seed) {
    DeterministicRng rng(static_cast<std::uint64_t>(seed));
    DG_CHECK_EQ(reference_resolve_transform(catalog, 10, {10, 20}, hooks, rng), 10);
  }
  // Only 0030 unlocked: either 0030 or unchanged; 0040 never appears.
  for (int seed = 0; seed < 50; ++seed) {
    DeterministicRng rng(static_cast<std::uint64_t>(seed));
    const int out = reference_resolve_transform(catalog, 10, {10, 20, 30}, hooks, rng);
    DG_CHECK(out == 10 || out == 30);
  }
  {
    DeterministicRng rng(1);
    DG_CHECK_EQ(reference_resolve_transform(catalog, 20, unlocked_all, hooks, rng), 20);
    DG_CHECK_EQ(reference_resolve_transform(catalog, 999, unlocked_all, hooks, rng), 999);
  }

  // U01 resolved: AlcoholType-source transform uses Alcohol >= 4 directly.
  // Drink 10 (Alcohol 1) is Weak -> transforms; drink 20 (Alcohol 5) is Strong.
  RulesCatalog custom = catalog;
  custom.main_rule.drink_transform_rules.clear();
  TransformRuleDef type_rule;
  type_rule.source_type = TransformSource::AlcoholType;
  type_rule.source_alcohol_type = AlcoholType::Weak;
  type_rule.target_drink_id = 30;
  type_rule.rate = 100;
  type_rule.require_target_unlocked = false;
  custom.main_rule.drink_transform_rules.push_back(type_rule);
  {
    DeterministicRng rng(1);
    DG_CHECK_EQ(reference_resolve_transform(custom, 10, {10}, RuleHooks{}, rng), 30);
    DeterministicRng rng2(1);
    DG_CHECK_EQ(reference_resolve_transform(custom, 20, {10}, RuleHooks{}, rng2), 20);
  }

  RuleContext ctx = base_ctx();
  DeterministicRng rng(2024);
  const DeckBuildResult deck = build_turn_glasses(catalog, ctx, 0, rng, hooks);
  DG_REQUIRE(deck.ok);
  DG_CHECK(deck.unresolved_id.empty());
  DG_CHECK(deck.error.empty());
  DG_REQUIRE(deck.pattern_index >= 0 && deck.pattern_index < 4);
  const DeckPatternDef& pattern =
      catalog.main_rule.drink_deck_patterns[static_cast<std::size_t>(deck.pattern_index)];
  DG_REQUIRE(deck.glasses.size() == 3u);
  int strong_count = 0;
  int weak_count = 0;
  for (std::size_t i = 0; i < deck.glasses.size(); ++i) {
    const BuiltGlass& glass = deck.glasses[i];
    DG_CHECK_EQ(glass.slot, static_cast<int>(i));
    DG_CHECK(glass.base_drink_id == 10 || glass.base_drink_id == 20);
    DG_CHECK_EQ(glass.final_drink_id, glass.base_drink_id);
    DG_CHECK(!glass.transformed);
    if (glass.strength == DrinkStrength::Strong) {
      ++strong_count;
      DG_CHECK_EQ(glass.base_drink_id, 20);
    } else if (glass.strength == DrinkStrength::Weak) {
      ++weak_count;
      DG_CHECK_EQ(glass.base_drink_id, 10);
    } else {
      DG_CHECK(false);
    }
  }
  DG_CHECK_EQ(strong_count, pattern.strong_count);
  DG_CHECK_EQ(weak_count, pattern.weak_count);

  DG_CHECK_EQ(count_events(deck.events, EventType::BottleOptionsBuilt), 1);
  DG_CHECK_EQ(count_events(deck.events, EventType::DeckPatternSelected), 1);
  DG_CHECK_EQ(count_events(deck.events, EventType::GlassDraw), 3);
  DG_CHECK_EQ(count_events(deck.events, EventType::DrinkTransformed), 0);
  const BarEvent* pattern_event = find_event(deck.events, EventType::DeckPatternSelected);
  DG_REQUIRE(pattern_event != nullptr);
  DG_CHECK_EQ(S(pattern_event->rule_id), std::string("DECK-PATTERN"));
  DG_CHECK_EQ(pattern_event->a, deck.pattern_index);
  DG_CHECK_EQ(pattern_event->b, pattern.weight);
  DG_CHECK_EQ(pattern_event->c, 100);
  check_trace_evidence(deck.events);

  // Deterministic replay.
  DeterministicRng rng_replay(2024);
  const DeckBuildResult replay = build_turn_glasses(catalog, ctx, 0, rng_replay, hooks);
  DG_REQUIRE(replay.ok);
  DG_CHECK_EQ(hash_event_log(deck.events), hash_event_log(replay.events));
  DG_REQUIRE(replay.glasses.size() == 3u);
  for (std::size_t i = 0; i < 3; ++i) {
    DG_CHECK_EQ(replay.glasses[i].base_drink_id, deck.glasses[i].base_drink_id);
    DG_CHECK_EQ(static_cast<int>(replay.glasses[i].strength),
                static_cast<int>(deck.glasses[i].strength));
  }

  // All four patterns are reachable (weights 45/45/5/5).
  bool seen_patterns[4] = {false, false, false, false};
  for (int seed = 0; seed < 300; ++seed) {
    DeterministicRng r(static_cast<std::uint64_t>(seed));
    const DeckBuildResult d = build_turn_glasses(catalog, ctx, 0, r, hooks);
    DG_CHECK(d.ok);
    if (d.ok && d.pattern_index >= 0 && d.pattern_index < 4) {
      seen_patterns[d.pattern_index] = true;
    }
  }
  DG_CHECK(seen_patterns[0]);
  DG_CHECK(seen_patterns[1]);
  DG_CHECK(seen_patterns[2]);
  DG_CHECK(seen_patterns[3]);

  // sample_drinks hook receives reference picks and can replace them.
  {
    RuleHooks sample_hooks;
    int calls = 0;
    int total_returned = 0;
    sample_hooks.sample_drinks = [&](const std::vector<BottleOption>& candidates, int count,
                                     int strength, RandomSource&, const std::vector<int>& reference) {
      ++calls;
      DG_CHECK(strength == 1 || strength == 2);
      DG_CHECK_EQ(static_cast<int>(reference.size()), count);
      DG_CHECK(!candidates.empty());
      if (candidates.empty()) {
        return std::vector<int>{};
      }
      std::vector<int> picks;
      for (int i = 0; i < count; ++i) {
        picks.push_back(candidates.front().drink_id);
      }
      total_returned += count;
      return picks;
    };
    DeterministicRng r(2024);
    const DeckBuildResult d = build_turn_glasses(catalog, ctx, 0, r, sample_hooks);
    DG_CHECK(d.ok);
    DG_CHECK_EQ(d.pattern_index, deck.pattern_index);
    DG_CHECK(calls >= 1 && calls <= 2);
    DG_CHECK_EQ(total_returned, 3);
    DG_CHECK_EQ(d.glasses.size(), 3u);
    int strong = 0;
    int weak = 0;
    for (const BuiltGlass& glass : d.glasses) {
      if (glass.strength == DrinkStrength::Strong) {
        ++strong;
        DG_CHECK_EQ(glass.base_drink_id, 20);
      } else {
        ++weak;
        DG_CHECK_EQ(glass.base_drink_id, 10);
      }
    }
    DG_CHECK_EQ(strong, pattern.strong_count);
    DG_CHECK_EQ(weak, pattern.weak_count);
  }

  // Wrong hook result size -> failure mentioning U14.
  {
    RuleHooks bad_hooks;
    bad_hooks.sample_drinks = [](const std::vector<BottleOption>&, int, int strength,
                                 RandomSource&, const std::vector<int>&) {
      return std::vector<int>{strength == 2 ? 20 : 10};  // only 1 pick, even if count 2/3
    };
    DeterministicRng r(2024);
    const DeckBuildResult d = build_turn_glasses(catalog, ctx, 0, r, bad_hooks);
    DG_CHECK(!d.ok);
    DG_CHECK(d.error.find("U14") != std::string::npos);
  }

  // resolve_transform hook: base 10 -> 30 with DrinkTransformed events.
  {
    RuleContext transform_ctx = base_ctx();
    transform_ctx.unlocked_drinks = {10, 20, 30, 40};
    RuleHooks transform_hooks;
    int transform_calls = 0;
    transform_hooks.resolve_transform =
        [&](int drink_id, const std::vector<int>& unlocked, const RulesCatalog&,
            const RuleHooks&, RandomSource&) {
          ++transform_calls;
          DG_CHECK_EQ(unlocked.size(), 4u);
          return drink_id == 10 ? 30 : drink_id;
        };
    bool found_transformed = false;
    for (int seed = 0; seed < 100 && !found_transformed; ++seed) {
      DeterministicRng r(static_cast<std::uint64_t>(seed));
      const DeckBuildResult d =
          build_turn_glasses(catalog, transform_ctx, 0, r, transform_hooks);
      DG_REQUIRE(d.ok);
      DG_CHECK_EQ(transform_calls, 3);
      int transforms = 0;
      for (const BuiltGlass& glass : d.glasses) {
        if (glass.base_drink_id == 10) {
          DG_CHECK_EQ(glass.final_drink_id, 30);
          DG_CHECK(glass.transformed);
          ++transforms;
          found_transformed = true;
        } else {
          DG_CHECK_EQ(glass.final_drink_id, 20);
          DG_CHECK(!glass.transformed);
        }
      }
      DG_CHECK_EQ(count_events(d.events, EventType::DrinkTransformed), transforms);
      if (transforms > 0) {
        const BarEvent* ev = find_event(d.events, EventType::DrinkTransformed);
        DG_REQUIRE(ev != nullptr);
        DG_CHECK_EQ(S(ev->rule_id), std::string("TRANSFORM"));
        DG_CHECK_EQ(ev->b, 10);
        DG_CHECK_EQ(ev->c, 30);
      }
      check_trace_evidence(d.events);
      transform_calls = 0;
    }
    DG_CHECK(found_transformed);
  }

  // Transform hook returning an unknown drink id -> error with U03.
  {
    RuleHooks bad_hooks;
    bad_hooks.resolve_transform =
        [](int, const std::vector<int>&, const RulesCatalog&, const RuleHooks&, RandomSource&) {
          return 9999;
        };
    DeterministicRng r(2024);
    const DeckBuildResult d = build_turn_glasses(catalog, ctx, 0, r, bad_hooks);
    DG_CHECK(!d.ok);
    DG_CHECK(d.error.find("U03") != std::string::npos);
  }
}

DG_TEST(bar_rules_glass_intoxication) {
  const RulesCatalog& catalog = default_catalog();
  RuleContext ctx = base_ctx();
  const RuleHooks no_hooks;

  GlassResolutionInput input;
  input.drink_id = 10;
  input.actor = Actor::Player;

  GlassResolution r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.base_abv, 1);
  DG_CHECK_EQ(r.abv_after_multipliers, 1);
  DG_CHECK_EQ(r.buff_offset, 0);
  DG_CHECK_EQ(r.delta, 1);
  DG_CHECK(!r.buffs_ignored);
  DG_CHECK(!r.fam_decree_reversed);
  DG_CHECK(!r.delta_overridden);
  DG_REQUIRE(r.events.size() == 2u);
  DG_CHECK(r.events[0].type == EventType::GlassAbvComputed);
  DG_CHECK_EQ(S(r.events[0].rule_id), std::string("GLASS-ABV"));
  DG_CHECK_EQ(r.events[0].a, 10);
  DG_CHECK_EQ(r.events[0].b, 1);
  DG_CHECK_EQ(r.events[0].c, 1);
  DG_CHECK(r.events[1].type == EventType::IntoxicationDeltaComputed);
  DG_CHECK_EQ(S(r.events[1].rule_id), std::string("GLASS-DELTA"));
  DG_CHECK_EQ(r.events[1].a, 1);
  DG_CHECK_EQ(r.events[1].b, 1);
  DG_CHECK_EQ(r.events[1].c, 1);
  check_trace_evidence(r.events);

  // Demon's Blessing glass multiplier x3 on drink 20 (ABV 5) -> 15.
  input = GlassResolutionInput{};
  input.drink_id = 20;
  input.glass_multiplier = 3;
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.base_abv, 5);
  DG_CHECK_EQ(r.abv_after_multipliers, 15);
  DG_CHECK_EQ(r.delta, 15);
  DG_REQUIRE(r.events.size() == 2u);
  DG_CHECK_EQ(r.events[0].b, 15);
  DG_CHECK_EQ(r.events[0].c, 5);

  // Fam rule 0001 x2 ABV, 0002 x3 ABV; 0006 does not multiply ABV.
  input = GlassResolutionInput{};
  input.drink_id = 10;
  input.glass_multiplier = 2;
  input.active_fam_rule_id = 1;
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.base_abv, 1);
  DG_CHECK_EQ(r.abv_after_multipliers, 4);
  DG_CHECK_EQ(r.delta, 4);
  input.active_fam_rule_id = 2;
  input.glass_multiplier = 1;
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.abv_after_multipliers, 3);
  DG_CHECK_EQ(r.delta, 3);
  input.active_fam_rule_id = 6;
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.delta, 1);

  // Player buff offsets: Demon's Liver 101 (-1), 102 (-2), Bad Buzz 201 (+1).
  input = GlassResolutionInput{};
  input.drink_id = 10;
  input.buff_card_ids = {101, 102, 201};
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.base_abv, 1);
  DG_CHECK_EQ(r.abv_after_multipliers, 1);
  DG_CHECK_EQ(r.buff_offset, -2);
  DG_CHECK_EQ(r.delta, -1);
  DG_CHECK(!r.buffs_ignored);
  DG_REQUIRE(r.events.size() == 2u);
  DG_CHECK_EQ(r.events[0].b, -1);
  DG_CHECK_EQ(r.events[1].b, -1);
  DG_CHECK_EQ(r.events[1].c, -1);

  // Bad Buzz Lv.MAX (204, +4) on drink 20 (5) -> 9.
  input = GlassResolutionInput{};
  input.drink_id = 20;
  input.buff_card_ids = {204};
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.buff_offset, 4);
  DG_CHECK_EQ(r.delta, 9);
  DG_CHECK_EQ(r.events[0].b, 9);

  // Fam actor ignores player-held buff cards.
  input.actor = Actor::Fam;
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.buff_offset, 0);
  DG_CHECK_EQ(r.delta, 5);
  DG_CHECK(!r.buffs_ignored);

  // Water 0030 (ABV -3, bIgnorePerGlassAlcoholEffects) ignores buffs.
  input = GlassResolutionInput{};
  input.drink_id = 30;
  input.buff_card_ids = {204};
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.base_abv, -3);
  DG_CHECK_EQ(r.abv_after_multipliers, -3);
  DG_CHECK_EQ(r.buff_offset, 0);
  DG_CHECK_EQ(r.delta, -3);
  DG_CHECK(r.buffs_ignored);
  DG_REQUIRE(r.events.size() == 3u);
  DG_CHECK(r.events[0].type == EventType::GlassAbvComputed);
  DG_CHECK_EQ(r.events[0].b, -3);
  DG_CHECK_EQ(r.events[0].c, -3);
  DG_CHECK(r.events[1].type == EventType::BuffsIgnored);
  DG_CHECK_EQ(r.events[1].a, 30);
  DG_CHECK(r.events[2].type == EventType::IntoxicationDeltaComputed);
  DG_CHECK_EQ(r.events[2].b, -3);

  // Water with Demon's Blessing multiplier: reference multiplies base ABV.
  input = GlassResolutionInput{};
  input.drink_id = 30;
  input.glass_multiplier = 2;
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.base_abv, -3);
  DG_CHECK_EQ(r.abv_after_multipliers, -6);
  DG_CHECK_EQ(r.delta, -6);

  // Astaquila 0120 follows Fam intoxication (U10).
  ctx.fam_intoxication = 7;
  input = GlassResolutionInput{};
  input.drink_id = 120;
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.base_abv, 7);
  DG_CHECK_EQ(r.abv_after_multipliers, 7);
  DG_CHECK_EQ(r.delta, 7);
  DG_CHECK_EQ(r.events[0].b, 7);
  DG_CHECK_EQ(r.events[0].c, 7);
  input.active_fam_rule_id = 1;  // x2 ABV
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.base_abv, 7);
  DG_CHECK_EQ(r.abv_after_multipliers, 14);
  DG_CHECK_EQ(r.delta, 14);

  // U10 recovered snapshot + applied blessing shift and [-99,99] clamp
  // (0x144deb320): snapshot wins over live Fam current while the ability lives.
  ctx.bartender_ability_snapshot = 5;
  input.active_fam_rule_id = 0;
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.base_abv, 5);
  ctx.drink_applied_blessing_count = 1;  // 5 << 1 = 10
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.base_abv, 10);
  ctx.drink_applied_blessing_count = 16;  // 5 << 16 clamped to 99
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.base_abv, 99);
  ctx.drink_applied_blessing_count = 0;
  ctx.bartender_ability_snapshot = std::nullopt;

  // U10 hook removed: base_abv_reference() applies to every caller (actor does
  // not change the bartender-ABV consumer result).
  input = GlassResolutionInput{};
  input.drink_id = 120;
  input.actor = Actor::Fam;
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.base_abv, 7);
  DG_CHECK_EQ(r.delta, 7);
  DG_CHECK_EQ(r.events[0].c, 7);
  ctx.fam_intoxication = 0;

  // Rule 0013 Demon's Decree reverses Fam glass ABV.
  input = GlassResolutionInput{};
  input.drink_id = 20;
  input.actor = Actor::Fam;
  input.active_fam_rule_id = 13;
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.base_abv, 5);
  DG_CHECK_EQ(r.abv_after_multipliers, 5);
  DG_CHECK_EQ(r.delta, -5);
  DG_CHECK(r.fam_decree_reversed);
  DG_REQUIRE(r.events.size() == 3u);
  DG_CHECK(r.events[0].type == EventType::GlassAbvComputed);
  DG_CHECK_EQ(r.events[0].b, -5);
  DG_CHECK_EQ(r.events[0].c, 5);
  DG_CHECK(r.events[1].type == EventType::FamDecreeReversed);
  DG_CHECK_EQ(r.events[1].a, 20);
  DG_CHECK_EQ(r.events[1].b, -5);
  DG_CHECK_EQ(r.events[2].a, 2);
  DG_CHECK_EQ(r.events[2].b, -5);
  DG_CHECK_EQ(r.events[2].c, -5);
  check_trace_evidence(r.events);

  input.actor = Actor::Player;
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.delta, 5);
  DG_CHECK(!r.fam_decree_reversed);
  DG_CHECK_EQ(count_events(r.events, EventType::FamDecreeReversed), 0);

  input.actor = Actor::Fam;
  input.glass_multiplier = 2;
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.abv_after_multipliers, 10);
  DG_CHECK_EQ(r.delta, -10);

  // Double-Fist halving: proven MultiplyAlco formula (MULTIPLY-ALCO-EFFECT):
  // positive alcohol -> trunc(alcohol * 0.5), non-positive unchanged.
  input = GlassResolutionInput{};
  input.halve_result = true;
  input.drink_id = 20;  // alcohol 5 -> trunc(2.5) = 2
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.delta, 2);
  DG_CHECK_EQ(r.events[0].b, 5);  // GlassAbvComputed final abv before halving
  DG_CHECK_EQ(r.events[1].b, 2);
  input.drink_id = 10;  // alcohol 1 -> trunc(0.5) = 0
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.delta, 0);
  input.drink_id = 40;  // alcohol 9 -> trunc(4.5) = 4
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.delta, 4);
  input.drink_id = 30;  // Water alcohol -3 -> unchanged (not -1)
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.delta, -3);
  input.drink_id = 30;
  input.buff_card_ids = {101};  // Water ignores per-glass alcohol effects -> -3
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK(r.buffs_ignored);
  DG_CHECK_EQ(r.delta, -3);
  // Non-positive final ABV after buff is unchanged by halving: 5 + (-4) = 1 -> 0.
  input = GlassResolutionInput{};
  input.halve_result = true;
  input.drink_id = 20;
  input.buff_card_ids = {104};
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK(!r.buffs_ignored);
  DG_CHECK_EQ(r.buff_offset, -4);
  DG_CHECK_EQ(r.events[0].b, 1);
  DG_CHECK_EQ(r.delta, 0);
  // Positive final ABV after buff: 5 + (-1) = 4 -> trunc(4 * 0.5) = 2.
  input = GlassResolutionInput{};
  input.halve_result = true;
  input.drink_id = 20;
  input.buff_card_ids = {101};
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.delta, 2);
  // Zero final ABV stays 0.
  input = GlassResolutionInput{};
  input.halve_result = true;
  input.drink_id = 10;
  input.buff_card_ids = {101};  // 1 - 1 = 0
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.delta, 0);
  // No hook is required: an empty RuleHooks uses the proven formula, while
  // resolve_alcohol_delta still sees the halved reference (U05).
  input = GlassResolutionInput{};
  input.halve_result = true;
  input.drink_id = 20;
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK(!r.delta_overridden);
  DG_CHECK_EQ(r.events[1].b, 2);

  // U05 resolve_alcohol_delta override sees breakdown.
  RuleHooks delta_hooks;
  int seen_base = -1;
  int seen_after_mult = -1;
  int seen_glass_mult = -1;
  int seen_rule = -1;
  int seen_fam_into = -1;
  int seen_reference = -999;
  std::vector<int> seen_buffs;
  bool seen_halve = false;
  delta_hooks.resolve_alcohol_delta = [&](const GlassDeltaInput& in, int reference) {
    DG_CHECK(in.drink != nullptr);
    if (in.drink == nullptr) {
      return reference;
    }
    seen_base = in.base_abv;
    seen_after_mult = in.abv_after_multipliers;
    seen_glass_mult = in.glass_multiplier;
    seen_rule = in.active_fam_rule_id;
    seen_fam_into = in.fam_intoxication;
    seen_reference = reference;
    seen_buffs = in.buff_card_ids;
    seen_halve = in.halve_result;
    return -42;
  };
  ctx.fam_intoxication = 3;
  input = GlassResolutionInput{};
  input.drink_id = 20;
  input.glass_multiplier = 2;
  input.buff_card_ids = {101};
  input.halve_result = true;
  input.active_fam_rule_id = 1;
  r = resolve_glass_intoxication(catalog, input, ctx, delta_hooks);
  DG_CHECK_EQ(seen_base, 5);
  DG_CHECK_EQ(seen_after_mult, 20);  // 5 * 2 glass * 2 rule 0001
  DG_CHECK_EQ(seen_glass_mult, 2);
  DG_CHECK_EQ(seen_rule, 1);
  DG_CHECK_EQ(seen_fam_into, 3);
  DG_REQUIRE(seen_buffs.size() == 1u);
  DG_CHECK_EQ(seen_buffs[0], 101);
  DG_CHECK(seen_halve);
  // Reference: trunc((20 - 1) * 0.5) = trunc(9.5) = 9 (proven MultiplyAlco).
  DG_CHECK_EQ(seen_reference, 9);
  DG_CHECK_EQ(r.delta, -42);
  DG_CHECK(r.delta_overridden);
  DG_CHECK(r.events.back().type == EventType::IntoxicationDeltaComputed);
  DG_CHECK_EQ(r.events.back().b, -42);
  DG_CHECK_EQ(r.events.back().c, 19);  // final abv before halving (20 - 1)

  // Hook returning the reference value is not flagged as overridden.
  delta_hooks.resolve_alcohol_delta = [](const GlassDeltaInput&, int reference) {
    return reference;
  };
  input = GlassResolutionInput{};
  input.drink_id = 20;
  input.halve_result = true;
  r = resolve_glass_intoxication(catalog, input, ctx, delta_hooks);
  DG_CHECK_EQ(r.delta, 2);
  DG_CHECK(!r.delta_overridden);

  // Unknown drink / unknown buff card are safe no-ops.
  ctx = base_ctx();
  input = GlassResolutionInput{};
  input.drink_id = 999;
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.delta, 0);
  DG_CHECK_EQ(r.base_abv, 0);
  DG_CHECK(r.events.empty());
  input = GlassResolutionInput{};
  input.drink_id = 10;
  input.buff_card_ids = {999, 0};
  r = resolve_glass_intoxication(catalog, input, ctx, no_hooks);
  DG_CHECK_EQ(r.buff_offset, 0);
  DG_CHECK_EQ(r.delta, 1);
}

DG_TEST(bar_rules_intoxication_bust_and_femme_blessing) {
  const RulesCatalog& catalog = default_catalog();
  const RuleHooks no_hooks;
  IntoxicationState state;
  state.player_intoxication = 5;
  state.player_alcohol_max = 14;
  state.fam_intoxication = 4;
  state.fam_alcohol_max = 14;

  DrinkApplication app =
      apply_intoxication_delta(catalog, state, Actor::Player, 3, 0, no_hooks);
  DG_CHECK_EQ(app.new_intoxication, 8);
  DG_CHECK_EQ(app.adjusted_intoxication, 8);
  DG_CHECK(app.outcome == BustOutcome::Safe);
  DG_CHECK_EQ(app.state.player_intoxication, 8);
  DG_CHECK_EQ(app.state.fam_intoxication, 4);
  DG_REQUIRE(app.events.size() == 2u);
  DG_CHECK(app.events[0].type == EventType::IntoxicationChanged);
  DG_CHECK_EQ(S(app.events[0].rule_id), std::string("BUST"));
  DG_CHECK_EQ(app.events[0].a, 1);
  DG_CHECK_EQ(app.events[0].b, 3);
  DG_CHECK_EQ(app.events[0].c, 8);
  DG_CHECK(app.events[1].type == EventType::BustEvaluated);
  DG_CHECK_EQ(app.events[1].a, 1);
  DG_CHECK_EQ(app.events[1].b, static_cast<int>(BustOutcome::Safe));
  DG_CHECK_EQ(app.events[1].c, 8);
  check_trace_evidence(app.events);

  // Proven floor clamp at 0 (DRINKER-SET-CURRENT): 5 - 9 -> 0, still Safe.
  app = apply_intoxication_delta(catalog, state, Actor::Player, -9, 0, no_hooks);
  DG_CHECK_EQ(app.new_intoxication, 0);
  DG_CHECK_EQ(app.adjusted_intoxication, 0);
  DG_CHECK(app.outcome == BustOutcome::Safe);
  DG_CHECK_EQ(app.state.player_intoxication, 0);
  DG_CHECK_EQ(app.events[0].c, 0);

  // Player bust at max + 1 (14 + 1 = 15).
  app = apply_intoxication_delta(catalog, state, Actor::Player, 10, 0, no_hooks);
  DG_CHECK_EQ(app.new_intoxication, 15);
  DG_CHECK_EQ(app.adjusted_intoxication, 15);
  DG_CHECK(app.outcome == BustOutcome::Busted);
  DG_CHECK(app.events[1].b == static_cast<int>(BustOutcome::Busted));

  // Exactly at max busts (proven >= boundary: DRINKER-BUST-FLAG /
  // DRINKER-WOULD-BUST; distinct from the strict > IsBustable getter).
  app = apply_intoxication_delta(catalog, state, Actor::Player, 9, 0, no_hooks);
  DG_CHECK_EQ(app.new_intoxication, 14);
  DG_CHECK(app.outcome == BustOutcome::Busted);
  DG_CHECK_EQ(app.adjusted_intoxication, 14);

  // Fam bust without Last Call: same >= boundary.
  app = apply_intoxication_delta(catalog, state, Actor::Fam, 11, 0, no_hooks);
  DG_CHECK_EQ(app.new_intoxication, 15);
  DG_CHECK(app.outcome == BustOutcome::Busted);
  DG_CHECK_EQ(app.state.fam_intoxication, 15);
  DG_CHECK_EQ(app.events[0].a, 2);
  state.fam_intoxication = 4;
  app = apply_intoxication_delta(catalog, state, Actor::Fam, 10, 0, no_hooks);
  DG_CHECK_EQ(app.new_intoxication, 14);
  DG_CHECK(app.outcome == BustOutcome::Busted);
  DG_CHECK_EQ(app.adjusted_intoxication, 14);

  // Last Call (0014): exceeding max by < 10 resets Fam to max - 6.
  state.fam_intoxication = 13;
  state.fam_alcohol_max = 14;
  app = apply_intoxication_delta(catalog, state, Actor::Fam, 5, 14, no_hooks);
  DG_CHECK_EQ(app.new_intoxication, 18);
  DG_CHECK_EQ(app.adjusted_intoxication, 8);  // 14 - 6
  DG_CHECK(app.outcome == BustOutcome::LastCallReset);
  DG_CHECK_EQ(app.state.fam_intoxication, 8);
  DG_CHECK_EQ(app.events[0].c, 18);  // IntoxicationChanged logs pre-bust clamp
  DG_CHECK_EQ(app.events[1].b, static_cast<int>(BustOutcome::LastCallReset));
  DG_CHECK_EQ(app.events[1].c, 8);

  // Last Call: max + 9 is still a reset; max + 10 is Overkill (U21 boundary).
  state.fam_intoxication = 14;
  app = apply_intoxication_delta(catalog, state, Actor::Fam, 9, 14, no_hooks);
  DG_CHECK_EQ(app.new_intoxication, 23);
  DG_CHECK(app.outcome == BustOutcome::LastCallReset);
  DG_CHECK_EQ(app.adjusted_intoxication, 8);
  app = apply_intoxication_delta(catalog, state, Actor::Fam, 10, 14, no_hooks);
  DG_CHECK_EQ(app.new_intoxication, 24);
  DG_CHECK(app.outcome == BustOutcome::OverkillBusted);
  DG_CHECK_EQ(app.adjusted_intoxication, 24);
  DG_CHECK_EQ(app.state.fam_intoxication, 24);

  // Last Call at exactly max enters the proven >= threshold; the reference
  // (U06/U21) policy resets Fam to max - 6.
  state.fam_intoxication = 13;
  state.fam_alcohol_max = 14;
  app = apply_intoxication_delta(catalog, state, Actor::Fam, 1, 14, no_hooks);
  DG_CHECK_EQ(app.new_intoxication, 14);
  DG_CHECK(app.outcome == BustOutcome::LastCallReset);
  DG_CHECK_EQ(app.adjusted_intoxication, 8);

  // Last Call with a small max clamps the reset at 0 (max 4 -> 0).
  state.fam_intoxication = 4;
  state.fam_alcohol_max = 4;
  app = apply_intoxication_delta(catalog, state, Actor::Fam, 1, 14, no_hooks);
  DG_CHECK(app.outcome == BustOutcome::LastCallReset);
  DG_CHECK_EQ(app.adjusted_intoxication, 0);

  // Last Call rule does not apply to the Player even if 0014 is active.
  state.player_intoxication = 13;
  state.player_alcohol_max = 14;
  app = apply_intoxication_delta(catalog, state, Actor::Player, 2, 14, no_hooks);
  DG_CHECK_EQ(app.new_intoxication, 15);
  DG_CHECK(app.outcome == BustOutcome::Busted);
  DG_CHECK_EQ(app.adjusted_intoxication, 15);

  // Rule 0013 has no effect on apply_intoxication_delta (delta is already signed).
  state.player_intoxication = 5;
  app = apply_intoxication_delta(catalog, state, Actor::Player, -2, 13, no_hooks);
  DG_CHECK_EQ(app.new_intoxication, 3);
  DG_CHECK(app.outcome == BustOutcome::Safe);

  // U06/U21 hook is invoked only when the proven new >= max threshold fires
  // and receives the reference Last Call / Overkill decision to override.
  RuleHooks bust_hooks;
  int hook_calls = 0;
  int got_clamped = -1;
  int got_max = -1;
  bool got_is_fam = false;
  int got_rule = -1;
  BustPolicyResult got_ref;
  bust_hooks.evaluate_bust = [&](int clamped, int alcohol_max, bool is_fam, int active_rule,
                                 const BustPolicyResult& reference) {
    ++hook_calls;
    got_clamped = clamped;
    got_max = alcohol_max;
    got_is_fam = is_fam;
    got_rule = active_rule;
    got_ref = reference;
    return BustPolicyResult{BustOutcome::Busted, 1};
  };
  state.fam_intoxication = 10;
  state.fam_alcohol_max = 10;
  app = apply_intoxication_delta(catalog, state, Actor::Fam, 15, 0, bust_hooks);
  DG_CHECK_EQ(hook_calls, 1);
  DG_CHECK_EQ(got_clamped, 25);
  DG_CHECK_EQ(got_max, 10);
  DG_CHECK(got_is_fam);
  DG_CHECK_EQ(got_rule, 0);
  DG_CHECK(got_ref.outcome == BustOutcome::Busted);
  DG_CHECK_EQ(got_ref.adjusted_intoxication, 25);
  DG_CHECK(app.outcome == BustOutcome::Busted);
  DG_CHECK_EQ(app.adjusted_intoxication, 1);
  DG_CHECK_EQ(app.state.fam_intoxication, 1);
  DG_CHECK_EQ(app.events[1].c, 1);

  // Below the proven threshold the hook is never consulted: a Safe result
  // cannot be overridden.
  state.fam_intoxication = 10;
  state.fam_alcohol_max = 10;
  app = apply_intoxication_delta(catalog, state, Actor::Fam, -1, 0, bust_hooks);
  DG_CHECK_EQ(hook_calls, 1);
  DG_CHECK_EQ(app.new_intoxication, 9);
  DG_CHECK(app.outcome == BustOutcome::Safe);
  DG_CHECK_EQ(app.state.fam_intoxication, 9);

  // Equality triggers both the threshold and the hook; reference sees Busted.
  got_clamped = -1;
  got_ref = BustPolicyResult{};
  state.fam_intoxication = 10;
  state.fam_alcohol_max = 10;
  app = apply_intoxication_delta(catalog, state, Actor::Fam, 0, 0, bust_hooks);
  DG_CHECK_EQ(hook_calls, 2);
  DG_CHECK_EQ(got_clamped, 10);
  DG_CHECK(got_ref.outcome == BustOutcome::Busted);
  DG_CHECK_EQ(got_ref.adjusted_intoxication, 10);
  DG_CHECK(app.outcome == BustOutcome::Busted);
  DG_CHECK_EQ(app.adjusted_intoxication, 1);

  // ---- Femme's Blessing (0017) ----
  FemmeBlessingResult fb =
      evaluate_femme_blessing(catalog, 17, 5, 5, 14, no_hooks);
  DG_CHECK(fb.triggered);
  DG_CHECK_EQ(fb.player_alcohol_max_after, 4);
  DG_REQUIRE(fb.events.size() == 1u);
  DG_CHECK(fb.events[0].type == EventType::FemmeBlessingApplied);
  DG_CHECK_EQ(S(fb.events[0].rule_id), std::string("FEMME-BLESSING"));
  DG_CHECK_EQ(fb.events[0].a, 1);
  DG_CHECK_EQ(fb.events[0].b, 4);
  DG_CHECK_EQ(fb.events[0].c, 14);
  check_trace_evidence(fb.events);

  // Player strictly stronger than Fam's glass -> no trigger.
  fb = evaluate_femme_blessing(catalog, 17, 6, 5, 14, no_hooks);
  DG_CHECK(!fb.triggered);
  DG_CHECK_EQ(fb.player_alcohol_max_after, 14);
  DG_CHECK(fb.events.empty());

  fb = evaluate_femme_blessing(catalog, 17, 3, 5, 14, no_hooks);
  DG_CHECK(fb.triggered);
  DG_CHECK_EQ(fb.player_alcohol_max_after, 4);

  // Clamp at 0 when max < 10 (U20).
  fb = evaluate_femme_blessing(catalog, 17, 0, 0, 7, no_hooks);
  DG_CHECK(fb.triggered);
  DG_CHECK_EQ(fb.player_alcohol_max_after, 0);
  DG_CHECK_EQ(fb.events[0].b, 0);

  // Inactive / wrong / unknown rule never triggers.
  DG_CHECK(!evaluate_femme_blessing(catalog, 0, 0, 5, 14, no_hooks).triggered);
  DG_CHECK(!evaluate_femme_blessing(catalog, 1, 0, 5, 14, no_hooks).triggered);
  DG_CHECK(!evaluate_femme_blessing(catalog, 10, 0, 5, 14, no_hooks).triggered);
  DG_CHECK(!evaluate_femme_blessing(catalog, 999, 0, 5, 14, no_hooks).triggered);

  // U11 resolved (FEMME-TRIGGER): comparator is proven (playerAcc <= famAcc)
  // and the former RuleHooks::femme_blessing_triggers override no longer
  // exists. Empty and populated RuleHooks produce the same proven result.
  RuleHooks fb_hooks;
  fb_hooks.draw_weight = [](const SkillItemDef&, int, int, double reference) {
    return reference;
  };
  fb = evaluate_femme_blessing(catalog, 17, 2, 5, 14, fb_hooks);
  DG_CHECK(fb.triggered);
  DG_CHECK_EQ(fb.player_alcohol_max_after, 4);
  // Tie triggers: 6 vs 6 -> <=, max 14 - 10 = 4.
  fb = evaluate_femme_blessing(catalog, 17, 6, 6, 14, no_hooks);
  DG_CHECK(fb.triggered);
  DG_CHECK_EQ(fb.player_alcohol_max_after, 4);
  // 7 vs 6 -> player strictly stronger, no trigger.
  fb = evaluate_femme_blessing(catalog, 17, 7, 6, 14, no_hooks);
  DG_CHECK(!fb.triggered);
  DG_CHECK_EQ(fb.player_alcohol_max_after, 14);
}

DG_TEST(bar_rules_card_requirements_and_blockers) {
  const RulesCatalog& catalog = default_catalog();
  const RuleHooks no_hooks;

  // Absolute thresholds for 0001 Check: 1,13,25,37.
  CardRequirement req = evaluate_card_requirement(catalog, 1, 0, 14, 0, no_hooks);
  DG_CHECK(req.valid);
  DG_CHECK_EQ(req.active_rank, -1);
  DG_CHECK_EQ(req.required_alcohol, 1);
  DG_REQUIRE(req.thresholds.size() == 4u);
  DG_CHECK_EQ(req.thresholds[0], 1);
  DG_CHECK_EQ(req.thresholds[1], 13);
  DG_CHECK_EQ(req.thresholds[2], 25);
  DG_CHECK_EQ(req.thresholds[3], 37);
  DG_CHECK(!req.can_use);
  DG_CHECK(req.block_reason == CardBlockReason::IntoxicationTooLow);

  req = evaluate_card_requirement(catalog, 1, 1, 14, 0, no_hooks);
  DG_CHECK_EQ(req.active_rank, 0);
  DG_CHECK(req.can_use);
  DG_CHECK(req.block_reason == CardBlockReason::None);
  DG_CHECK_EQ(evaluate_card_requirement(catalog, 1, 12, 14, 0, no_hooks).active_rank, 0);
  DG_CHECK_EQ(evaluate_card_requirement(catalog, 1, 13, 14, 0, no_hooks).active_rank, 1);
  DG_CHECK_EQ(evaluate_card_requirement(catalog, 1, 25, 14, 0, no_hooks).active_rank, 2);
  DG_CHECK_EQ(evaluate_card_requirement(catalog, 1, 37, 14, 0, no_hooks).active_rank, 3);
  DG_CHECK_EQ(evaluate_card_requirement(catalog, 1, 99, 14, 0, no_hooks).active_rank, 3);

  // Rule 0009 card requirement bonus +20 to Active skill thresholds.
  req = evaluate_card_requirement(catalog, 1, 20, 14, 9, no_hooks);
  DG_CHECK_EQ(req.required_alcohol, 21);
  DG_REQUIRE(req.thresholds.size() == 4u);
  DG_CHECK_EQ(req.thresholds[0], 21);
  DG_CHECK_EQ(req.thresholds[1], 33);
  DG_CHECK_EQ(req.thresholds[2], 45);
  DG_CHECK_EQ(req.thresholds[3], 57);
  DG_CHECK_EQ(req.active_rank, -1);
  DG_CHECK(!req.can_use);
  req = evaluate_card_requirement(catalog, 1, 21, 14, 9, no_hooks);
  DG_CHECK_EQ(req.active_rank, 0);
  // Bonus only for Active skills: buff cards still have empty thresholds and
  // are blocked as NotSelectable, legacy/non-active unaffected.
  req = evaluate_card_requirement(catalog, 101, 99, 14, 9, no_hooks);
  DG_CHECK(req.valid);
  DG_CHECK(!req.can_use);
  DG_CHECK(req.block_reason == CardBlockReason::NotSelectable);

  // OffsetFromAlcoholMax for 0009 Pukey Kiss: max 14 -> thresholds 10,11,12,13.
  req = evaluate_card_requirement(catalog, 9, 9, 14, 0, no_hooks);
  DG_CHECK(req.valid);
  DG_REQUIRE(req.thresholds.size() == 4u);
  DG_CHECK_EQ(req.thresholds[0], 10);
  DG_CHECK_EQ(req.thresholds[1], 11);
  DG_CHECK_EQ(req.thresholds[2], 12);
  DG_CHECK_EQ(req.thresholds[3], 13);
  DG_CHECK_EQ(req.required_alcohol, 10);
  DG_CHECK_EQ(req.active_rank, -1);
  DG_CHECK(!req.can_use);
  DG_CHECK(req.block_reason == CardBlockReason::IntoxicationTooLow);
  DG_CHECK_EQ(evaluate_card_requirement(catalog, 9, 10, 14, 0, no_hooks).active_rank, 0);
  DG_CHECK_EQ(evaluate_card_requirement(catalog, 9, 11, 14, 0, no_hooks).active_rank, 1);
  DG_CHECK_EQ(evaluate_card_requirement(catalog, 9, 12, 14, 0, no_hooks).active_rank, 2);
  DG_CHECK_EQ(evaluate_card_requirement(catalog, 9, 13, 14, 0, no_hooks).active_rank, 3);
  // Rule 0009 adds +20 on top of offsets: 30,31,32,33 for max 14.
  req = evaluate_card_requirement(catalog, 9, 29, 14, 9, no_hooks);
  DG_CHECK_EQ(req.thresholds[0], 30);
  DG_CHECK_EQ(req.thresholds[3], 33);
  DG_CHECK(!req.can_use);
  // Larger max shifts offsets.
  req = evaluate_card_requirement(catalog, 9, 18, 22, 0, no_hooks);
  DG_CHECK_EQ(req.thresholds[0], 18);
  DG_CHECK_EQ(req.active_rank, 0);

  // Unknown skill.
  req = evaluate_card_requirement(catalog, 999, 50, 14, 0, no_hooks);
  DG_CHECK(!req.valid);
  DG_CHECK(!req.can_use);
  DG_CHECK(req.block_reason == CardBlockReason::UnknownSkill);
  DG_CHECK(req.thresholds.empty());
  DG_CHECK_EQ(req.required_alcohol, 0);

  // Brain Fog / effective threshold hook (U07).
  RuleHooks fog_hooks;
  int fog_skill = -1;
  int fog_max = -1;
  int fog_rule = -1;
  std::vector<int> seen_thresholds;
  fog_hooks.effective_rank_thresholds =
      [&](const SkillItemDef& skill, int alcohol_max, int active_rule,
          const std::vector<int>& thresholds) {
        fog_skill = skill.skill_id;
        fog_max = alcohol_max;
        fog_rule = active_rule;
        seen_thresholds = thresholds;
        std::vector<int> out = thresholds;
        for (int& value : out) {
          value += 20;
        }
        return out;
      };
  req = evaluate_card_requirement(catalog, 1, 20, 14, 0, fog_hooks);
  DG_CHECK_EQ(fog_skill, 1);
  DG_CHECK_EQ(fog_max, 14);
  DG_CHECK_EQ(fog_rule, 0);
  DG_REQUIRE(seen_thresholds.size() == 4u);
  DG_CHECK_EQ(seen_thresholds[0], 1);
  DG_CHECK_EQ(req.thresholds[0], 21);
  DG_CHECK_EQ(req.active_rank, -1);
  DG_CHECK(!req.can_use);

  // Simulate a catalog with disabled / non-selectable active skill.
  RulesCatalog custom = catalog;
  for (SkillItemDef& skill : custom.skill_items) {
    if (skill.skill_id == 3) {
      skill.can_select = false;
    }
    if (skill.skill_id == 2) {
      skill.enabled = false;
    }
  }
  req = evaluate_card_requirement(custom, 3, 99, 14, 0, no_hooks);
  DG_CHECK(req.valid);
  DG_CHECK(!req.can_use);
  DG_CHECK(req.block_reason == CardBlockReason::NotSelectable);
  DG_CHECK_EQ(req.active_rank, 3);
  req = evaluate_card_requirement(custom, 2, 99, 14, 0, no_hooks);
  DG_CHECK(req.valid);
  DG_CHECK(!req.can_use);
  DG_CHECK(req.block_reason == CardBlockReason::NotSelectable);

  // Hand blockers: priority prohibition > limit rule > trick tax.
  req = evaluate_card_requirement(catalog, 1, 30, 14, 0, no_hooks);
  DG_CHECK(req.can_use);
  HandBlockState blockers;
  apply_hand_blockers(req, blockers);
  DG_CHECK(req.can_use);
  DG_CHECK(req.block_reason == CardBlockReason::None);
  blockers.trick_tax_requires_coin = true;
  blockers.has_enough_coins = false;
  apply_hand_blockers(req, blockers);
  DG_CHECK(!req.can_use);
  DG_CHECK(req.block_reason == CardBlockReason::NeedsCoinsTrickTax);
  // Fresh requirement for tax satisfied.
  req = evaluate_card_requirement(catalog, 1, 30, 14, 0, no_hooks);
  blockers.has_enough_coins = true;
  apply_hand_blockers(req, blockers);
  DG_CHECK(req.can_use);
  DG_CHECK(req.block_reason == CardBlockReason::None);
  // Fresh requirement with limit-rule + trick-tax -> limit rule wins.
  req = evaluate_card_requirement(catalog, 1, 30, 14, 0, no_hooks);
  blockers.excluded_by_limit_rule = true;
  blockers.has_enough_coins = false;
  apply_hand_blockers(req, blockers);
  DG_CHECK(!req.can_use);
  DG_CHECK(req.block_reason == CardBlockReason::LockedByLimitRule);
  // Fresh requirement with all three flags -> prohibition wins.
  req = evaluate_card_requirement(catalog, 1, 30, 14, 0, no_hooks);
  blockers.sealed_by_prohibition = true;
  apply_hand_blockers(req, blockers);
  DG_CHECK(!req.can_use);
  DG_CHECK(req.block_reason == CardBlockReason::SealedByProhibition);

  // Blockers never override a requirement failure.
  req = evaluate_card_requirement(catalog, 1, 0, 14, 0, no_hooks);
  DG_CHECK(req.block_reason == CardBlockReason::IntoxicationTooLow);
  HandBlockState all_blockers;
  all_blockers.sealed_by_prohibition = true;
  all_blockers.excluded_by_limit_rule = true;
  all_blockers.trick_tax_requires_coin = true;
  apply_hand_blockers(req, all_blockers);
  DG_CHECK(req.block_reason == CardBlockReason::IntoxicationTooLow);
  DG_CHECK_EQ(S(card_block_reason_name(CardBlockReason::SealedByProhibition)),
              std::string("SealedByProhibition"));
  DG_CHECK_EQ(S(card_block_reason_name(CardBlockReason::LockedByLimitRule)),
              std::string("LockedByLimitRule"));
  DG_CHECK_EQ(S(card_block_reason_name(CardBlockReason::NeedsCoinsTrickTax)),
              std::string("NeedsCoinsTrickTax"));
  DG_CHECK_EQ(S(card_block_reason_name(CardBlockReason::NotSelectable)),
              std::string("NotSelectable"));
  DG_CHECK_EQ(S(card_block_reason_name(CardBlockReason::UnknownSkill)),
              std::string("UnknownSkill"));
  DG_CHECK_EQ(S(card_block_reason_name(CardBlockReason::None)), std::string("None"));
}

DG_TEST(bar_rules_rank_parameters) {
  const RulesCatalog& catalog = default_catalog();

  // 0001 Check: extra check chance 0/30/60/90 (all ranks recovered).
  const int check_expected[4] = {0, 30, 60, 90};
  for (int rank = 0; rank < 4; ++rank) {
    const SkillRankParameters p = rank_parameters(catalog, 1, rank);
    DG_CHECK_EQ(p.skill_id, 1);
    DG_CHECK_EQ(p.rank, rank);
    DG_CHECK_EQ(p.extra_check_chance, check_expected[rank]);
    DG_CHECK_EQ(p.effects.size(), 1u);
    DG_CHECK_EQ(static_cast<int>(p.effects[0].effect),
                static_cast<int>(EffectClass::CheckGlassAlcohol));
  }

  // 0002 Double-Fist: 0/10/25/50 halve chance; rank0 only SelectGlassTwice.
  const int halve_expected[4] = {0, 10, 25, 50};
  for (int rank = 0; rank < 4; ++rank) {
    const SkillRankParameters p = rank_parameters(catalog, 2, rank);
    DG_CHECK_EQ(p.halve_gain_chance, halve_expected[rank]);
    DG_CHECK_EQ(p.effects.size(), rank == 0 ? 1u : 2u);
  }

  // 0003 Cool Off: AddAlcoholToPlayer -8/-8/-8/-10; AddAlcoholMax -3/-2/-1/-1.
  const int cool_into[4] = {-8, -8, -8, -10};
  const int cool_max[4] = {-3, -2, -1, -1};
  for (int rank = 0; rank < 4; ++rank) {
    const SkillRankParameters p = rank_parameters(catalog, 3, rank);
    DG_CHECK_EQ(p.intoxication_delta, cool_into[rank]);
    DG_CHECK_EQ(p.alcohol_max_delta, cool_max[rank]);
  }

  // 0004 Demon's Blessing: rank0 payload absent -> BP CDO x2 (U22 resolved), 3/4/5.
  {
    SkillRankParameters p = rank_parameters(catalog, 4, 0);
    DG_CHECK_EQ(p.glass_abv_multiplier, 2);
    p = rank_parameters(catalog, 4, 1);
    DG_CHECK_EQ(p.glass_abv_multiplier, 3);
    DG_CHECK_EQ(rank_parameters(catalog, 4, 2).glass_abv_multiplier, 4);
    DG_CHECK_EQ(rank_parameters(catalog, 4, 3).glass_abv_multiplier, 5);
  }

  // 0005 Bell of Confusion: 2 glasses, success 50/70/90/100, fail 50/30/10/0.
  const int bell_success[4] = {50, 70, 90, 100};
  const int bell_fail[4] = {50, 30, 10, 0};
  for (int rank = 0; rank < 4; ++rank) {
    const SkillRankParameters p = rank_parameters(catalog, 5, rank);
    DG_CHECK_EQ(p.fam_drinks_glasses, 2);
    DG_CHECK_EQ(p.success_chance, bell_success[rank]);
    DG_CHECK_EQ(p.fail_chance, bell_fail[rank]);
  }

  // 0006 Breakthrough: smashes glass every rank; chance 0/50/100/100; count 0/1/1/2.
  const int bt_chance[4] = {0, 50, 100, 100};
  const int bt_count[4] = {0, 1, 1, 2};
  for (int rank = 0; rank < 4; ++rank) {
    const SkillRankParameters p = rank_parameters(catalog, 6, rank);
    DG_CHECK(p.smashes_glass);
    DG_CHECK_EQ(p.draw_check_chance, bt_chance[rank]);
    DG_CHECK_EQ(p.draw_check_count, bt_count[rank]);
  }

  // 0007 Doping: raw AddDrawCardByAlcohol -1..-4 -> liver tier 1..4, card 101..104.
  for (int rank = 0; rank < 4; ++rank) {
    const SkillRankParameters p = rank_parameters(catalog, 7, rank);
    DG_CHECK_EQ(p.liver_tier, rank + 1);
    DG_CHECK_EQ(p.liver_card_id, 101 + rank);
  }

  // 0008 Heaven or Hell: rank0 payload absent -> CDO 100% spin speed (U22 resolved).
  {
    SkillRankParameters p = rank_parameters(catalog, 8, 0);
    DG_CHECK_EQ(p.coin_spin_speed_percent, 100);
    p = rank_parameters(catalog, 8, 1);
    DG_CHECK_EQ(p.coin_spin_speed_percent, 50);
    DG_CHECK_EQ(p.coin_spin_animation_enum, 2);
    DG_CHECK_EQ(rank_parameters(catalog, 8, 2).coin_spin_speed_percent, 25);
    DG_CHECK_EQ(rank_parameters(catalog, 8, 2).coin_spin_animation_enum, 3);
    DG_CHECK_EQ(rank_parameters(catalog, 8, 3).coin_spin_speed_percent, 10);
    DG_CHECK_EQ(rank_parameters(catalog, 8, 3).coin_spin_animation_enum, 4);
  }

  // 0009 Pukey Kiss: shifts gain; ClearCards queue 0/1/2/3 Check replacements
  // on the next draw (U15 resolved).
  for (int rank = 0; rank < 4; ++rank) {
    const SkillRankParameters p = rank_parameters(catalog, 9, rank);
    DG_CHECK(p.shifts_gain_to_fam);
    DG_CHECK_EQ(p.forced_check_cards, rank);
    bool has_clear = false;
    for (const SkillEffectRef& e : p.effects) {
      if (e.effect == EffectClass::ClearCards) {
        has_clear = true;
        DG_CHECK_EQ(e.param, rank);
      }
    }
    DG_CHECK(has_clear);
  }

  // 0010 Resetting Shot: rerolls hand; bonus check chance 0/25/50/100.
  const int reset_chance[4] = {0, 25, 50, 100};
  for (int rank = 0; rank < 4; ++rank) {
    const SkillRankParameters p = rank_parameters(catalog, 10, rank);
    DG_CHECK(p.rerolls_hand_cards);
    DG_CHECK_EQ(p.bonus_check_chance, reset_chance[rank]);
  }

  // Buff cards carry no active rank parameters; unknown skill/rank -> empty.
  {
    const SkillRankParameters p = rank_parameters(catalog, 101, 0);
    DG_CHECK_EQ(p.skill_id, 101);
    DG_CHECK_EQ(p.rank, 0);
    DG_CHECK(p.effects.size() == 1u);
    DG_CHECK(p.effects[0].effect == EffectClass::OffsetAlcoholResult);
  }
  {
    const SkillRankParameters p = rank_parameters(catalog, 1, 4);
    DG_CHECK_EQ(p.skill_id, 1);
    DG_CHECK(p.effects.empty());
  }
  {
    const SkillRankParameters p = rank_parameters(catalog, 1, -1);
    DG_CHECK(p.effects.empty());
  }
  {
    const SkillRankParameters p = rank_parameters(catalog, 999, 0);
    DG_CHECK(p.effects.empty());
  }
}

DG_TEST(bar_rules_skill_use_resolution) {
  const RulesCatalog& catalog = default_catalog();
  const RuleHooks no_hooks;

  // Unknown skill.
  {
    SequenceRng rng({});
    const SkillUseOutcome out = resolve_skill_use(catalog, 999, SkillUseContext{}, rng, no_hooks);
    DG_CHECK(!out.ok);
    DG_CHECK(out.error == SkillUseError::UnknownSkill);
    DG_CHECK(out.events.empty());
  }
  // Buff/debuff (non-active) card cannot be "used".
  {
    SequenceRng rng({});
    const SkillUseOutcome out = resolve_skill_use(catalog, 101, SkillUseContext{}, rng, no_hooks);
    DG_CHECK(!out.ok);
    DG_CHECK(out.error == SkillUseError::UnsupportedSkillKind);
    DG_CHECK(out.events.empty());
  }
  // Invalid rank.
  {
    SequenceRng rng({});
    SkillUseContext ctx;
    ctx.rank = 4;
    DG_CHECK(resolve_skill_use(catalog, 1, ctx, rng, no_hooks).error ==
             SkillUseError::InvalidRank);
    ctx.rank = -1;
    DG_CHECK(resolve_skill_use(catalog, 1, ctx, rng, no_hooks).error ==
             SkillUseError::InvalidRank);
  }
  // Check requires an unopened glass target.
  {
    SequenceRng rng({});
    SkillUseContext ctx;
    ctx.rank = 1;
    ctx.glass_is_unopened = false;
    const SkillUseOutcome out = resolve_skill_use(catalog, 1, ctx, rng, no_hooks);
    DG_CHECK(!out.ok);
    DG_CHECK(out.error == SkillUseError::TargetMustBeUnopenedGlass);
    DG_CHECK(out.events.empty());
  }
  // 0001 Check with unopened glass and rank 1 (30%): roll 29 -> proc; 30 -> fail.
  {
    SkillUseContext ctx;
    ctx.rank = 1;
    ctx.glass_is_unopened = true;
    SequenceRng proc_rng({29});
    const SkillUseOutcome proc = resolve_skill_use(catalog, 1, ctx, proc_rng, no_hooks);
    DG_CHECK(proc.ok);
    DG_CHECK(proc.error == SkillUseError::None);
    DG_CHECK(proc.checks_selected_glass);
    DG_CHECK_EQ(proc.extra_glass_check_chance, 30);
    DG_CHECK(proc.extra_glass_check_proc);
    DG_CHECK(!proc.proceeds_to_glass_selection);  // bForceMoveToSelectGlass=false in data
    DG_REQUIRE(proc.events.size() == 2u);
    DG_CHECK(proc.events[0].type == EventType::CardUsed);
    DG_CHECK_EQ(S(proc.events[0].rule_id), std::string("SKILL-USE"));
    DG_CHECK_EQ(proc.events[0].a, 1);
    DG_CHECK_EQ(proc.events[0].b, 1);
    DG_CHECK(proc.events[1].type == EventType::SkillEffectRolled);
    DG_CHECK_EQ(proc.events[1].a, 1);
    DG_CHECK_EQ(proc.events[1].b, 29);
    DG_CHECK_EQ(proc.events[1].c, 1);
    check_trace_evidence(proc.events);

    SequenceRng fail_rng({30});
    const SkillUseOutcome fail = resolve_skill_use(catalog, 1, ctx, fail_rng, no_hooks);
    DG_CHECK(fail.ok);
    DG_CHECK(!fail.extra_glass_check_proc);
    DG_CHECK_EQ(fail.events[1].c, 0);

    // Rank 0 has chance 0 -> no RNG call, no roll event.
    ctx.rank = 0;
    SequenceRng no_roll_rng({0});
    const SkillUseOutcome rank0 = resolve_skill_use(catalog, 1, ctx, no_roll_rng, no_hooks);
    DG_CHECK(rank0.ok);
    DG_CHECK_EQ(rank0.extra_glass_check_chance, 0);
    DG_CHECK(!rank0.extra_glass_check_proc);
    DG_CHECK_EQ(no_roll_rng.calls(), 0);
    DG_CHECK_EQ(rank0.events.size(), 1u);
  }
  // 0002 Double-Fist (proven protocol, MULTIPLY-ALCO-EFFECT): 2 glasses,
  // roll = RandomIntegerInRange(1,100), success when chance >= roll.
  // Rank 3 chance 50: uniform value 49 -> roll 50 -> proc; 50 -> roll 51 -> fail.
  {
    SkillUseContext ctx;
    ctx.rank = 3;
    SequenceRng proc_rng({49});
    const SkillUseOutcome out = resolve_skill_use(catalog, 2, ctx, proc_rng, no_hooks);
    DG_CHECK(out.ok);
    DG_CHECK_EQ(out.glasses_to_drink, 2);
    DG_CHECK_EQ(out.halve_gain_chance, 50);
    DG_CHECK(out.halve_gain_proc);
    DG_CHECK(out.proceeds_to_glass_selection);
    DG_CHECK_EQ(proc_rng.calls(), 1);
    DG_REQUIRE(out.events.size() == 2u);
    DG_CHECK(out.events[1].type == EventType::SkillEffectRolled);
    DG_CHECK_EQ(out.events[1].a, 2);
    DG_CHECK_EQ(out.events[1].b, 50);
    DG_CHECK_EQ(out.events[1].c, 1);
    check_trace_evidence(out.events);

    SequenceRng fail_rng({50});
    const SkillUseOutcome fail = resolve_skill_use(catalog, 2, ctx, fail_rng, no_hooks);
    DG_CHECK(fail.ok);
    DG_CHECK(!fail.halve_gain_proc);
    DG_CHECK_EQ(fail_rng.calls(), 1);
    DG_REQUIRE(fail.events.size() == 2u);
    DG_CHECK_EQ(fail.events[1].b, 51);
    DG_CHECK_EQ(fail.events[1].c, 0);
  }
  // Rank 0 has no ReduceAlcoholResultRandom effect -> no RNG call or roll event.
  {
    SkillUseContext ctx;
    ctx.rank = 0;
    SequenceRng rng({});
    const SkillUseOutcome out = resolve_skill_use(catalog, 2, ctx, rng, no_hooks);
    DG_CHECK(out.ok);
    DG_CHECK_EQ(out.halve_gain_chance, 0);
    DG_CHECK(!out.halve_gain_proc);
    DG_CHECK_EQ(rng.calls(), 0);
    DG_CHECK_EQ(out.events.size(), 1u);
  }
  // Rank 1 chance 10: roll 10 procs (10 >= 10); roll 11 fails.
  {
    SkillUseContext ctx;
    ctx.rank = 1;
    SequenceRng ok_rng({9});
    const SkillUseOutcome ok = resolve_skill_use(catalog, 2, ctx, ok_rng, no_hooks);
    DG_CHECK(ok.halve_gain_proc);
    DG_REQUIRE(ok.events.size() == 2u);
    DG_CHECK_EQ(ok.events[1].b, 10);
    DG_CHECK_EQ(ok.events[1].c, 1);
    SequenceRng fail_rng({10});
    const SkillUseOutcome fail = resolve_skill_use(catalog, 2, ctx, fail_rng, no_hooks);
    DG_CHECK(!fail.halve_gain_proc);
    DG_REQUIRE(fail.events.size() == 2u);
    DG_CHECK_EQ(fail.events[1].b, 11);
    DG_CHECK_EQ(fail.events[1].c, 0);
  }
  // 0003 Cool Off: negative intoxication and max deltas, no RNG.
  {
    SkillUseContext ctx;
    ctx.rank = 3;
    SequenceRng rng({});
    const SkillUseOutcome out = resolve_skill_use(catalog, 3, ctx, rng, no_hooks);
    DG_CHECK(out.ok);
    DG_CHECK_EQ(out.intoxication_delta, -10);
    DG_CHECK_EQ(out.alcohol_max_delta, -1);
    DG_CHECK(!out.proceeds_to_glass_selection);
    DG_CHECK_EQ(rng.calls(), 0);
    DG_CHECK_EQ(out.events.size(), 1u);
  }
  // 0004 Demon's Blessing: rank0 default x2, rank2 x4.
  {
    SkillUseContext ctx;
    ctx.rank = 0;
    SequenceRng rng({});
    SkillUseOutcome out = resolve_skill_use(catalog, 4, ctx, rng, no_hooks);
    DG_CHECK(out.ok);
    DG_CHECK_EQ(out.glass_abv_multiplier, 2);
    ctx.rank = 2;
    out = resolve_skill_use(catalog, 4, ctx, rng, no_hooks);
    DG_CHECK_EQ(out.glass_abv_multiplier, 4);
    DG_CHECK_EQ(out.events.size(), 1u);
  }
  // 0005 Bell of Confusion: rank0 50% always rolls; 49 success, 50 failure.
  {
    SkillUseContext ctx;
    ctx.rank = 0;
    ctx.glass_is_unopened = true;  // not required for 0005
    SequenceRng ok_rng({49});
    SkillUseOutcome out = resolve_skill_use(catalog, 5, ctx, ok_rng, no_hooks);
    DG_CHECK(out.ok);
    DG_CHECK_EQ(out.fam_glasses_to_drink, 2);
    DG_CHECK_EQ(out.fam_confusion_success_chance, 50);
    DG_CHECK(out.fam_confusion_proc);
    DG_CHECK(out.proceeds_to_glass_selection);
    DG_CHECK_EQ(out.events.size(), 2u);
    DG_CHECK_EQ(out.events[1].c, 1);

    SequenceRng fail_rng({50});
    out = resolve_skill_use(catalog, 5, ctx, fail_rng, no_hooks);
    DG_CHECK(!out.fam_confusion_proc);
    DG_CHECK_EQ(out.events[1].c, 0);

    ctx.rank = 3;  // 100% still rolls
    SequenceRng max_rng({99});
    out = resolve_skill_use(catalog, 5, ctx, max_rng, no_hooks);
    DG_CHECK(out.fam_confusion_proc);
    DG_CHECK_EQ(out.events[1].c, 1);
  }
  // 0006 Breakthrough: rank1 50% / 1 card; roll 49 proc; rank0 no roll.
  {
    SkillUseContext ctx;
    ctx.rank = 1;
    SequenceRng rng({49});
    SkillUseOutcome out = resolve_skill_use(catalog, 6, ctx, rng, no_hooks);
    DG_CHECK(out.ok);
    DG_CHECK(out.smashes_glass);
    DG_CHECK_EQ(out.draw_check_chance, 50);
    DG_CHECK_EQ(out.draw_check_count, 1);
    DG_CHECK(out.draw_check_proc);
    DG_CHECK_EQ(out.events.size(), 2u);
    DG_CHECK(out.proceeds_to_glass_selection);

    ctx.rank = 3;
    SequenceRng proc_rng({99});
    out = resolve_skill_use(catalog, 6, ctx, proc_rng, no_hooks);
    DG_CHECK_EQ(out.draw_check_chance, 100);
    DG_CHECK_EQ(out.draw_check_count, 2);
    DG_CHECK(out.draw_check_proc);

    ctx.rank = 0;
    SequenceRng no_roll({});
    out = resolve_skill_use(catalog, 6, ctx, no_roll, no_hooks);
    DG_CHECK(out.smashes_glass);
    DG_CHECK_EQ(out.draw_check_chance, 0);
    DG_CHECK(!out.draw_check_proc);
    DG_CHECK_EQ(no_roll.calls(), 0);
    DG_CHECK_EQ(out.events.size(), 1u);
  }
  // 0007 Doping: adds `glasses_drunk` copies of liver card; zero glasses adds none.
  {
    SkillUseContext ctx;
    ctx.rank = 0;  // liver card 101
    ctx.glasses_drunk = 3;
    SequenceRng rng({});
    SkillUseOutcome out = resolve_skill_use(catalog, 7, ctx, rng, no_hooks);
    DG_CHECK(out.ok);
    DG_REQUIRE(out.buff_cards_to_add.size() == 3u);
    DG_CHECK_EQ(out.buff_cards_to_add[0], 101);
    DG_CHECK_EQ(out.buff_cards_to_add[2], 101);
    DG_REQUIRE(out.events.size() == 4u);
    DG_CHECK(out.events[0].type == EventType::CardUsed);
    DG_CHECK(out.events[1].type == EventType::BuffCardAdded);
    DG_CHECK_EQ(out.events[1].a, 101);
    DG_CHECK_EQ(out.events[1].b, 2);  // AutoRemoveRemainTurn
    check_trace_evidence(out.events);

    ctx.rank = 3;  // liver card 104
    ctx.glasses_drunk = 1;
    out = resolve_skill_use(catalog, 7, ctx, rng, no_hooks);
    DG_REQUIRE(out.buff_cards_to_add.size() == 1u);
    DG_CHECK_EQ(out.buff_cards_to_add[0], 104);

    ctx.glasses_drunk = 0;
    out = resolve_skill_use(catalog, 7, ctx, rng, no_hooks);
    DG_CHECK(out.ok);
    DG_CHECK(out.buff_cards_to_add.empty());
    DG_CHECK_EQ(out.events.size(), 1u);
  }
  // 0008 Heaven or Hell: coin flip transform + spin speed; no RNG.
  {
    SkillUseContext ctx;
    ctx.rank = 0;
    SequenceRng rng({});
    SkillUseOutcome out = resolve_skill_use(catalog, 8, ctx, rng, no_hooks);
    DG_CHECK(out.ok);
    DG_CHECK(out.coin_flip_transform);
    DG_CHECK_EQ(out.coin_spin_speed_percent, 100);
    DG_CHECK_EQ(out.coin_spin_animation_enum, 1);
    ctx.rank = 2;
    out = resolve_skill_use(catalog, 8, ctx, rng, no_hooks);
    DG_CHECK_EQ(out.coin_spin_speed_percent, 25);
    DG_CHECK_EQ(out.coin_spin_animation_enum, 3);
    DG_CHECK_EQ(rng.calls(), 0);
  }
  // 0009 Pukey Kiss: shifts gain to Fam; forced checks = rank; proceeds to select.
  {
    for (int rank = 0; rank < 4; ++rank) {
      SkillUseContext ctx;
      ctx.rank = rank;
      SequenceRng rng({});
      const SkillUseOutcome out = resolve_skill_use(catalog, 9, ctx, rng, no_hooks);
      DG_CHECK(out.ok);
      DG_CHECK(out.shifts_gain_to_fam);
      DG_CHECK_EQ(out.forced_check_cards_after_next_draw, rank);
      DG_CHECK(out.proceeds_to_glass_selection);
      DG_CHECK_EQ(out.events.size(), 1u);
    }
  }
  // 0010 Resetting Shot: rerolls hand; rank1 25% bonus check roll.
  {
    SkillUseContext ctx;
    ctx.rank = 1;
    SequenceRng rng({24});
    SkillUseOutcome out = resolve_skill_use(catalog, 10, ctx, rng, no_hooks);
    DG_CHECK(out.ok);
    DG_CHECK(out.rerolls_hand_cards);
    DG_CHECK_EQ(out.bonus_check_chance, 25);
    DG_CHECK(out.bonus_check_proc);
    DG_CHECK_EQ(out.events.size(), 2u);
    DG_CHECK_EQ(out.events[1].b, 24);
    DG_CHECK_EQ(out.events[1].c, 1);

    ctx.rank = 0;
    SequenceRng no_roll({});
    out = resolve_skill_use(catalog, 10, ctx, no_roll, no_hooks);
    DG_CHECK(out.rerolls_hand_cards);
    DG_CHECK_EQ(out.bonus_check_chance, 0);
    DG_CHECK(!out.bonus_check_proc);
    DG_CHECK_EQ(no_roll.calls(), 0);
  }
  // Error names.
  DG_CHECK_EQ(S(skill_use_error_name(SkillUseError::None)), std::string("None"));
  DG_CHECK_EQ(S(skill_use_error_name(SkillUseError::UnknownSkill)), std::string("UnknownSkill"));
  DG_CHECK_EQ(S(skill_use_error_name(SkillUseError::UnsupportedSkillKind)),
              std::string("UnsupportedSkillKind"));
  DG_CHECK_EQ(S(skill_use_error_name(SkillUseError::InvalidRank)), std::string("InvalidRank"));
  DG_CHECK_EQ(S(skill_use_error_name(SkillUseError::TargetMustBeUnopenedGlass)),
              std::string("TargetMustBeUnopenedGlass"));
}

DG_TEST(bar_rules_skill_draw_buffs) {
  const RulesCatalog& catalog = default_catalog();
  const RuleHooks no_hooks;

  // Active draw weights: 0001 = 70, 0002 = 20 decay 0.7, 0003 = 10 decay 0.7.
  DG_NEAR(skill_draw_weight(catalog, 1, 0, 5, no_hooks), 70.0, 1e-12);
  DG_NEAR(skill_draw_weight(catalog, 1, 3, 5, no_hooks), 70.0, 1e-12);
  DG_NEAR(skill_draw_weight(catalog, 2, 0, 0, no_hooks), 20.0, 1e-12);
  DG_NEAR(skill_draw_weight(catalog, 2, 1, 1, no_hooks), 14.0, 1e-12);
  DG_NEAR(skill_draw_weight(catalog, 2, 2, 2, no_hooks), 9.8, 1e-12);
  DG_NEAR(skill_draw_weight(catalog, 3, 0, 0, no_hooks), 10.0, 1e-12);
  DG_NEAR(skill_draw_weight(catalog, 3, 1, 1, no_hooks), 7.0, 1e-12);
  DG_NEAR(skill_draw_weight(catalog, 3, 2, 2, no_hooks), 4.9, 1e-12);

  // Special-only skills have RandomDrawRate 0; buffs / legacy / unknown -> 0.
  DG_CHECK_EQ(skill_draw_weight(catalog, 4, 0, 0, no_hooks), 0.0);
  DG_CHECK_EQ(skill_draw_weight(catalog, 8, 0, 0, no_hooks), 0.0);
  DG_CHECK_EQ(skill_draw_weight(catalog, 101, 0, 0, no_hooks), 0.0);
  DG_CHECK_EQ(skill_draw_weight(catalog, 999, 0, 0, no_hooks), 0.0);
  DG_CHECK_EQ(skill_draw_weight(catalog, 1, -5, 0, no_hooks), 70.0);

  // Disabled / non-selectable active skills have zero draw weight.
  {
    RulesCatalog custom = catalog;
    for (SkillItemDef& skill : custom.skill_items) {
      if (skill.skill_id == 2) {
        skill.can_select = false;
      }
      if (skill.skill_id == 3) {
        skill.enabled = false;
      }
    }
    DG_CHECK_EQ(skill_draw_weight(custom, 2, 0, 0, no_hooks), 0.0);
    DG_CHECK_EQ(skill_draw_weight(custom, 3, 0, 0, no_hooks), 0.0);
  }

  // U08 draw_weight hook sees copies in hand / hand size / reference weight.
  {
    RuleHooks hook;
    int got_skill = -1;
    int got_copies = -1;
    int got_hand = -1;
    double got_reference = -1.0;
    hook.draw_weight = [&](const SkillItemDef& skill, int copies, int hand_size,
                           double reference) {
      got_skill = skill.skill_id;
      got_copies = copies;
      got_hand = hand_size;
      got_reference = reference;
      return reference * 2.0;
    };
    const double weight = skill_draw_weight(catalog, 2, 2, 4, hook);
    DG_CHECK_EQ(got_skill, 2);
    DG_CHECK_EQ(got_copies, 2);
    DG_CHECK_EQ(got_hand, 4);
    DG_NEAR(got_reference, 9.8, 1e-12);
    DG_NEAR(weight, 19.6, 1e-12);
    hook.draw_weight = [](const SkillItemDef&, int, int, double) { return 0.0; };
    DG_CHECK_EQ(skill_draw_weight(catalog, 1, 0, 0, hook), 0.0);
    hook.draw_weight = [](const SkillItemDef&, int, int, double) { return -3.0; };
    DG_CHECK_EQ(skill_draw_weight(catalog, 1, 0, 0, hook), 0.0);
  }

  // Random draw: deterministic, only draws from active positive-rate skills.
  {
    DeterministicRng rng(2024);
    for (int i = 0; i < 50; ++i) {
      const std::optional<int> pick = draw_random_skill(catalog, {}, rng, no_hooks);
      DG_REQUIRE(pick.has_value());
      DG_CHECK(*pick == 1 || *pick == 2 || *pick == 3);
    }
    DeterministicRng replay(2024);
    DeterministicRng first(2024);
    for (int i = 0; i < 20; ++i) {
      const std::optional<int> a = draw_random_skill(catalog, {}, first, no_hooks);
      const std::optional<int> b = draw_random_skill(catalog, {}, replay, no_hooks);
      DG_REQUIRE(a.has_value() && b.has_value());
      DG_CHECK_EQ(*a, *b);
    }
  }
  // Hook forces a single skill -> always picked; hand containing copies included.
  {
    RuleHooks hook;
    hook.draw_weight = [](const SkillItemDef& skill, int copies, int hand_size,
                          double reference) {
      DG_CHECK(copies >= 0);
      DG_CHECK(hand_size >= 0);
      (void)reference;
      return skill.skill_id == 3 ? 1.0 : 0.0;
    };
    DeterministicRng rng(7);
    const std::optional<int> pick = draw_random_skill(catalog, {1, 1, 2}, rng, hook);
    DG_REQUIRE(pick.has_value());
    DG_CHECK_EQ(*pick, 3);
  }
  // No eligible skill -> nullopt.
  {
    RuleHooks hook;
    hook.draw_weight = [](const SkillItemDef&, int, int, double) { return 0.0; };
    DeterministicRng rng(7);
    DG_CHECK(!draw_random_skill(catalog, {1, 2}, rng, hook).has_value());
  }

  // ---- Buff cards ----
  DG_CHECK_EQ(buff_alcohol_offset(catalog, 101), -1);
  DG_CHECK_EQ(buff_alcohol_offset(catalog, 102), -2);
  DG_CHECK_EQ(buff_alcohol_offset(catalog, 103), -3);
  DG_CHECK_EQ(buff_alcohol_offset(catalog, 104), -4);
  DG_CHECK_EQ(buff_alcohol_offset(catalog, 201), 1);
  DG_CHECK_EQ(buff_alcohol_offset(catalog, 202), 2);
  DG_CHECK_EQ(buff_alcohol_offset(catalog, 203), 3);
  DG_CHECK_EQ(buff_alcohol_offset(catalog, 204), 4);
  DG_CHECK_EQ(buff_alcohol_offset(catalog, 1), 0);
  DG_CHECK_EQ(buff_alcohol_offset(catalog, 999), 0);

  DG_CHECK(is_buff_card(catalog, 101));
  DG_CHECK(is_buff_card(catalog, 204));
  DG_CHECK(!is_buff_card(catalog, 1));
  DG_CHECK(!is_buff_card(catalog, 999));

  // make_buff_card: buffs last AutoRemoveRemainTurn=2; active cards -> 0.
  const BuffCardState card101 = make_buff_card(catalog, 101);
  DG_CHECK_EQ(card101.skill_id, 101);
  DG_CHECK_EQ(card101.remaining_turns, 2);
  const BuffCardState card1 = make_buff_card(catalog, 1);
  DG_CHECK_EQ(card1.remaining_turns, 0);
  DG_CHECK_EQ(make_buff_card(catalog, 999).remaining_turns, 0);

  // tick_buff_cards: 2 -> 1 survives; 1 -> 0 expires; 0 -> 0 expires.
  // Events are emitted per input card, in order.
  std::vector<BuffCardState> cards = {{101, 2}, {201, 1}, {104, 0}};
  BuffTickResult tick = tick_buff_cards(catalog, cards);
  DG_REQUIRE(tick.cards.size() == 1u);
  DG_CHECK_EQ(tick.cards[0].skill_id, 101);
  DG_CHECK_EQ(tick.cards[0].remaining_turns, 1);
  DG_REQUIRE(tick.events.size() == 5u);
  DG_CHECK(tick.events[0].type == EventType::BuffCardTicked);
  DG_CHECK_EQ(tick.events[0].a, 101);
  DG_CHECK_EQ(tick.events[0].b, 1);
  DG_CHECK(tick.events[1].type == EventType::BuffCardTicked);
  DG_CHECK_EQ(tick.events[1].a, 201);
  DG_CHECK_EQ(tick.events[1].b, 0);
  DG_CHECK(tick.events[2].type == EventType::BuffCardExpired);
  DG_CHECK_EQ(tick.events[2].a, 201);
  DG_CHECK(tick.events[3].type == EventType::BuffCardTicked);
  DG_CHECK_EQ(tick.events[3].a, 104);
  DG_CHECK_EQ(tick.events[3].b, 0);
  DG_CHECK(tick.events[4].type == EventType::BuffCardExpired);
  DG_CHECK_EQ(tick.events[4].a, 104);
  DG_CHECK_EQ(S(tick.events[0].rule_id), std::string("BUFF-CARDS"));
  DG_CHECK_EQ(S(tick.events[2].rule_id), std::string("BUFF-CARDS"));
  check_trace_evidence(tick.events);
  // Second tick removes the last card.
  const BuffTickResult tick2 = tick_buff_cards(catalog, tick.cards);
  DG_CHECK(tick2.cards.empty());
  DG_REQUIRE(tick2.events.size() == 2u);
  DG_CHECK(tick2.events[0].type == EventType::BuffCardTicked);
  DG_CHECK_EQ(tick2.events[0].b, 0);
  DG_CHECK(tick2.events[1].type == EventType::BuffCardExpired);
  DG_CHECK(tick_buff_cards(catalog, {}).cards.empty());
  DG_CHECK(tick_buff_cards(catalog, {}).events.empty());
}

DG_TEST(bar_rules_key_items_and_levels) {
  const RulesCatalog& catalog = default_catalog();

  // Key item linked to defeating Fam with skill 0009 Pukey Kiss.
  const KeyItemDef* goddess = key_item_for_fam_defeat_skill(catalog, 9);
  DG_REQUIRE(goddess != nullptr);
  DG_CHECK_EQ(S(goddess->key_item_id), std::string("KEY_GODDESS_FRAGMENT"));
  DG_CHECK(key_item_for_fam_defeat_skill(catalog, 1) == nullptr);
  DG_CHECK(key_item_for_fam_defeat_skill(catalog, 0) == nullptr);
  DG_CHECK(key_item_for_fam_defeat_skill(catalog, 999) == nullptr);

  // First grant unlocks 0120 Astaquila and emits KeyItemGranted + DrinkUnlocked.
  KeyGrantResult granted = grant_key_item(catalog, "KEY_GODDESS_FRAGMENT", true, {10, 20});
  DG_CHECK(granted.granted);
  DG_REQUIRE(granted.unlocked_drinks.size() == 3u);
  DG_CHECK_EQ(granted.unlocked_drinks[0], 10);
  DG_CHECK_EQ(granted.unlocked_drinks[1], 20);
  DG_CHECK_EQ(granted.unlocked_drinks[2], 120);
  DG_REQUIRE(granted.events.size() == 2u);
  DG_CHECK(granted.events[0].type == EventType::KeyItemGranted);
  DG_CHECK_EQ(S(granted.events[0].rule_id), std::string("KEY-ITEM"));
  DG_CHECK_EQ(granted.events[0].a, 0);
  DG_CHECK_EQ(granted.events[0].b, 1);
  DG_CHECK(granted.events[1].type == EventType::DrinkUnlocked);
  DG_CHECK_EQ(granted.events[1].rule_id, std::string("KEY-ITEM"));
  DG_CHECK_EQ(granted.events[1].a, 120);
  DG_CHECK_EQ(granted.events[1].b, 0);
  check_trace_evidence(granted.events);

  // Repeat grant (or already-unlocked drink) does not duplicate or unlock.
  KeyGrantResult repeat = grant_key_item(catalog, "KEY_GODDESS_FRAGMENT", false, {10, 20});
  DG_CHECK(repeat.granted);
  DG_CHECK_EQ(repeat.unlocked_drinks.size(), 2u);
  DG_REQUIRE(repeat.events.size() == 1u);
  DG_CHECK_EQ(repeat.events[0].b, 0);
  KeyGrantResult already = grant_key_item(catalog, "KEY_GODDESS_FRAGMENT", true, {10, 20, 120});
  DG_CHECK(already.granted);
  DG_CHECK_EQ(already.unlocked_drinks.size(), 3u);
  DG_REQUIRE(already.events.size() == 1u);
  DG_CHECK(already.events[0].type == EventType::KeyItemGranted);

  // KEY_GOLD/KEY_SILVER grant no drinks.
  KeyGrantResult gold = grant_key_item(catalog, "KEY_GOLD", true, {10, 20});
  DG_CHECK(gold.granted);
  DG_CHECK_EQ(gold.unlocked_drinks.size(), 2u);
  DG_REQUIRE(gold.events.size() == 1u);
  DG_CHECK_EQ(gold.events[0].a, 1);
  DG_CHECK(grant_key_item(catalog, "KEY_SILVER", true, {10}).events[0].a == 2);
  // Unknown key item is a no-op.
  KeyGrantResult unknown = grant_key_item(catalog, "KEY_UNKNOWN", true, {10});
  DG_CHECK(!unknown.granted);
  DG_CHECK_EQ(unknown.unlocked_drinks.size(), 1u);
  DG_CHECK(unknown.events.empty());

  // U23 resolved: CalcLevelForXP accumulates per-level thresholds
  // (normal cumulative: 0,30,63,100,141,...; hard: 0,33,71,115,...).
  const LevelRowDef* lvl = level_for_xp(catalog, -1, false);
  DG_REQUIRE(lvl != nullptr);
  DG_CHECK_EQ(lvl->level, 1);
  lvl = level_for_xp(catalog, 0, false);
  DG_REQUIRE(lvl != nullptr);
  DG_CHECK_EQ(lvl->level, 1);
  DG_CHECK_EQ(level_for_xp(catalog, 29, false)->level, 1);
  DG_CHECK_EQ(level_for_xp(catalog, 30, false)->level, 2);
  DG_CHECK_EQ(level_for_xp(catalog, 62, false)->level, 2);
  DG_CHECK_EQ(level_for_xp(catalog, 63, false)->level, 3);
  DG_CHECK_EQ(level_for_xp(catalog, 100, false)->level, 4);
  DG_CHECK_EQ(level_for_xp(catalog, 1247, false)->level, 19);
  DG_CHECK_EQ(level_for_xp(catalog, 1371, false)->level, 19);
  DG_CHECK_EQ(level_for_xp(catalog, 1372, false)->level, 20);
  DG_CHECK_EQ(level_for_xp(catalog, 9999, false)->level, 20);
  // Hard mode uses xp_to_this_level_hard thresholds when >= 0.
  DG_CHECK_EQ(level_for_xp(catalog, 32, true)->level, 1);
  DG_CHECK_EQ(level_for_xp(catalog, 33, true)->level, 2);
  DG_CHECK_EQ(level_for_xp(catalog, 70, true)->level, 2);
  DG_CHECK_EQ(level_for_xp(catalog, 71, true)->level, 3);
  DG_CHECK_EQ(level_for_xp(catalog, 1933, true)->level, 19);
  DG_CHECK_EQ(level_for_xp(catalog, 1934, true)->level, 20);
  DG_CHECK_EQ(level_for_xp(catalog, -1, true)->level, 1);
}

DG_TEST(bar_rules_p39_vectors_v001_v159) {
  // All 159 input/output vectors published by p39 (agent-9, branch
  // agent-9/p39 @ f58d43e) in analysis/rev/bar_rules_vectors.json, schema
  // dgps4.rev.bar_rules_vectors/1. Each expectation is transcribed from the
  // shipping-exe formulas cited in docs/rev/bar_rules_dossier.md, not from the
  // clean-room reference implementation.

  // ---- U06: can_drink V001-V004 (0x144cf6d30) ----
  DG_CHECK(can_drink(0, 14));    // V001
  DG_CHECK(can_drink(13, 14));   // V002
  DG_CHECK(!can_drink(14, 14));  // V003
  DG_CHECK(!can_drink(15, 14));  // V004

  // ---- U06: is_bustable V005-V008 (0x144cf8d00) ----
  DG_CHECK(!is_bustable(14, 14));  // V005
  DG_CHECK(is_bustable(15, 14));   // V006
  DG_CHECK(!is_bustable(0, 14));   // V007
  DG_CHECK(!is_bustable(13, 14));  // V008

  // ---- U06: is_busted V009-V010 (0x144cf8d30) ----
  DG_CHECK(!is_busted(0));  // V009
  DG_CHECK(is_busted(1));   // V010

  // ---- U06: alcohol_overflow V011-V015 (0x144cf7770) ----
  DG_CHECK_EQ(alcohol_overflow(20, 14), 6);    // V011
  DG_CHECK_EQ(alcohol_overflow(14, 14), 0);    // V012
  DG_CHECK_EQ(alcohol_overflow(10, 14), 0);    // V013
  DG_CHECK_EQ(alcohol_overflow(0, 14), 0);     // V014
  DG_CHECK_EQ(alcohol_overflow(999, 0), 999);  // V015

  // ---- U06: alcohol_percent V016-V022 (0x144cf77a0) ----
  DG_NEAR(alcohol_percent(7, 14), 0.5f, 1e-6f);          // V016
  DG_NEAR(alcohol_percent(20, 14), 1.0f, 1e-6f);         // V017
  DG_NEAR(alcohol_percent(0, 14), 0.0f, 1e-6f);          // V018
  DG_NEAR(alcohol_percent(5, 0), 0.0f, 1e-6f);           // V019
  DG_NEAR(alcohol_percent(5, -1), 0.0f, 1e-6f);          // V020
  DG_NEAR(alcohol_percent(1, 4), 0.25f, 1e-6f);          // V021
  DG_NEAR(alcohol_percent(12, 14), 0.8571429f, 1e-6f);   // V022

  // ---- U06: would_bust_on_drink V023-V028 (0x144cfb360) ----
  DG_CHECK(would_bust_on_drink(10, 4, 14));     // V023
  DG_CHECK(!would_bust_on_drink(10, 3, 14));    // V024
  DG_CHECK(would_bust_on_drink(13, 5, 14));     // V025
  DG_CHECK(!would_bust_on_drink(0, -10, 14));   // V026
  DG_CHECK(would_bust_on_drink(14, 0, 14));     // V027
  DG_CHECK(!would_bust_on_drink(2, -10, 14));   // V028

  // ---- U05: pre_drink_delta V029-V037 (0x144da9b50 / 0x144daa870) ----
  DG_CHECK_EQ(pre_drink_delta(10, 1.0f), 10);               // V029
  DG_CHECK_EQ(pre_drink_delta(10, 1.5f), 15);               // V030
  DG_CHECK_EQ(pre_drink_delta(12, 1.1f), 13);               // V031
  DG_CHECK_EQ(pre_drink_delta(7, 0.5f), 3);                 // V032
  DG_CHECK_EQ(pre_drink_delta(-7, 0.5f), -3);               // V033
  DG_CHECK_EQ(pre_drink_delta(-4, 1.0f), -4);               // V034
  DG_CHECK_EQ(pre_drink_delta(-99, 2.0f), -99);             // V035
  DG_CHECK_EQ(pre_drink_delta(60, 2.0f), 99);               // V036
  DG_CHECK_EQ(pre_drink_delta(100, std::nullopt), 99);      // V037

  // ---- U06: drink_apply V038-V044 (0x144da9b50) ----
  {
    const auto check = [](int cur, int max, int delta, bool skip, int new_current, bool ok,
                          bool busted, float percent, int state) {
      const DrinkApplyResult r = drink_apply(cur, max, delta, skip);
      DG_CHECK_EQ(r.new_current, new_current);
      DG_CHECK(r.ok == ok);
      DG_CHECK(r.busted == busted);
      DG_CHECK(r.ok == !r.busted);
      DG_NEAR(r.percent, percent, 1e-6f);
      DG_CHECK_EQ(r.state, state);
    };
    check(10, 14, 4, false, 14, false, true, 1.0f, 2);         // V038
    check(10, 14, 3, false, 13, true, false, 0.9285714f, 2);   // V039
    check(10, 14, 4, true, 14, true, false, 1.0f, 2);          // V040
    check(12, 14, -2, false, 10, true, false, 0.7142857f, 2);  // V041
    check(12, 14, -3, false, 9, true, false, 0.6428571f, 2);   // V042
    check(14, 14, 0, false, 14, false, true, 1.0f, 2);         // V043
    check(13, 14, 1, false, 14, false, true, 1.0f, 2);         // V044
  }

  // ---- U13: hydrate_current V045-V048 (0x144dab010) ----
  DG_CHECK_EQ(hydrate_current(10, -3), 7);    // V045
  DG_CHECK_EQ(hydrate_current(2, -5), 0);     // V046
  DG_CHECK_EQ(hydrate_current(14, 0), 14);    // V047
  DG_CHECK_EQ(hydrate_current(0, -100), 0);   // V048

  // ---- U13: preview_give_delta_add V049-V052 (0x144daa870) ----
  DG_CHECK_EQ(preview_give_delta_add(10, std::vector<int>()), 10);        // V049
  DG_CHECK_EQ(preview_give_delta_add(10, std::vector<int>({2})), 12);     // V050
  DG_CHECK_EQ(preview_give_delta_add(10, std::vector<int>({2, 3})), 15);  // V051
  DG_CHECK_EQ(preview_give_delta_add(-5, std::vector<int>({7})), 2);      // V052

  // ---- U12: blessing_multiplier V053-V058 (0x144cf78f0) ----
  DG_CHECK_EQ(blessing_multiplier(-1), 1);      // V053
  DG_CHECK_EQ(blessing_multiplier(0), 1);       // V054
  DG_CHECK_EQ(blessing_multiplier(3), 8);       // V055
  DG_CHECK_EQ(blessing_multiplier(16), 65536);  // V056
  DG_CHECK_EQ(blessing_multiplier(17), 65536);  // V057
  DG_CHECK_EQ(blessing_multiplier(100), 65536); // V058

  // ---- U12: blessed_alcohol V059-V067 (0x144df0bb0) ----
  DG_CHECK_EQ(blessed_alcohol(10, 0, 0), 10);       // V059
  DG_CHECK_EQ(blessed_alcohol(10, 1, 0), 20);       // V060
  DG_CHECK_EQ(blessed_alcohol(10, 2, 1), 20);       // V061
  DG_CHECK_EQ(blessed_alcohol(10, 3, 1), 40);       // V062
  DG_CHECK_EQ(blessed_alcohol(10, 2, 2), 10);       // V063
  DG_CHECK_EQ(blessed_alcohol(10, 5, -1), 640);     // V064
  DG_CHECK_EQ(blessed_alcohol(3, 20, 0), 196608);   // V065
  DG_CHECK_EQ(blessed_alcohol(5, 0, 3), 5);         // V066
  DG_CHECK_EQ(blessed_alcohol(7, 20, 4), 28672);    // V067

  // ---- U07: fill_rank_required_alcohol V068-V082 (0x144dcfc10) ----
  {
    const auto check_rank = [](const std::array<int, 4>& actual,
                               const std::array<int, 4>& expected) {
      for (int i = 0; i < 4; ++i) {
        DG_CHECK_EQ(actual[static_cast<std::size_t>(i)],
                    expected[static_cast<std::size_t>(i)]);
      }
    };
    const RankAlcoholMode fixed = RankAlcoholMode::Absolute;
    const RankAlcoholMode offset = RankAlcoholMode::OffsetFromAlcoholMax;
    check_rank(fill_rank_required_alcohol({1, 13, 25, 37}, fixed, std::nullopt, false, 14),
               {1, 13, 25, 37});  // V068
    check_rank(fill_rank_required_alcohol({2, 14, 26, 38}, fixed, std::nullopt, false, 14),
               {2, 14, 26, 38});  // V069
    check_rank(fill_rank_required_alcohol({10, 22, 34, 46}, fixed, std::nullopt, false, 14),
               {10, 22, 34, 46});  // V070
    check_rank(fill_rank_required_alcohol({-4, -3, -2, -1}, offset, std::nullopt, false, 14),
               {10, 11, 12, 13});  // V071
    check_rank(fill_rank_required_alcohol({-4, -3, -2, -1}, offset, std::nullopt, false, 10),
               {6, 7, 8, 9});  // V072
    check_rank(fill_rank_required_alcohol({-4, -3, -2, -1}, offset, std::nullopt, false, 0),
               {0, 0, 0, 0});  // V073
    check_rank(fill_rank_required_alcohol({10, 22, 99, 99}, fixed, std::nullopt, false, 14),
               {10, 22, 99, 99});  // V074
    check_rank(fill_rank_required_alcohol({7}, fixed, std::nullopt, false, 14),
               {7, 7, 7, 7});  // V075
    check_rank(fill_rank_required_alcohol({-5, 3, 3, 3}, fixed, std::nullopt, false, 14),
               {0, 3, 3, 3});  // V076
    check_rank(fill_rank_required_alcohol({}, fixed, std::optional<int>(50), true, 14),
               {7, 7, 7, 7});  // V077
    check_rank(fill_rank_required_alcohol({}, fixed, std::optional<int>(33), true, 14),
               {5, 5, 5, 5});  // V078
    check_rank(fill_rank_required_alcohol({}, fixed, std::optional<int>(25), true, 14),
               {4, 4, 4, 4});  // V079
    check_rank(fill_rank_required_alcohol({}, fixed, std::optional<int>(50), true, 10),
               {5, 5, 5, 5});  // V080
    check_rank(fill_rank_required_alcohol({}, fixed, std::optional<int>(50), true, 0),
               {0, 0, 0, 0});  // V081
    check_rank(fill_rank_required_alcohol({}, fixed, std::optional<int>(50), false, 14),
               {50, 50, 50, 50});  // V082
  }

  // ---- U07: effective_trick_rank V083-V090 (0x144dce5f0) ----
  {
    const std::array<int, 4> req = {1, 13, 25, 37};
    DG_CHECK_EQ(effective_trick_rank(3, 20, req, 1.0f, 0, 0), 1);  // V083
    DG_CHECK_EQ(effective_trick_rank(3, 20, req, 1.5f, 0, 0), 1);  // V084
    DG_CHECK_EQ(effective_trick_rank(3, 20, req, 1.0f, 5, 0), 1);  // V085
    DG_CHECK_EQ(effective_trick_rank(3, 15, req, 1.0f, 0, 2), 1);  // V086
    DG_CHECK_EQ(effective_trick_rank(3, 14, req, 1.0f, 0, 2), 0);  // V087
    DG_CHECK_EQ(effective_trick_rank(3, 13, req, 1.0f, 0, 0), 1);  // V088
    DG_CHECK_EQ(effective_trick_rank(3, 12, req, 1.0f, 0, 0), 0);  // V089
    DG_CHECK_EQ(effective_trick_rank(0, 99, req, 1.0f, 0, 0), 0);  // V090
  }

  // ---- U07: effective_trick_required V091-V098 (0x144dce860) ----
  {
    const std::array<int, 4> req = {1, 13, 25, 37};
    DG_CHECK_EQ(effective_trick_required(1, req, 1.0f, 0, 0), 13);  // V091
    DG_CHECK_EQ(effective_trick_required(1, req, 1.0f, 5, 0), 18);  // V092
    DG_CHECK_EQ(effective_trick_required(1, req, 1.5f, 0, 0), 20);  // V093
    DG_CHECK_EQ(effective_trick_required(1, req, 1.0f, 0, 2), 15);  // V094
    DG_CHECK_EQ(effective_trick_required(0, req, 1.0f, 0, 0), 1);   // V095
    DG_CHECK_EQ(effective_trick_required(3, req, 1.5f, 5, 2), 63);  // V096
    DG_CHECK_EQ(effective_trick_required(9, req, 1.0f, 0, 0), 37);  // V097
    DG_CHECK_EQ(effective_trick_required(-3, req, 1.0f, 0, 0), 1);  // V098
  }

  // ---- U12: round_scaled_cost V099-V110 (0x144decd20) ----
  DG_CHECK_EQ(round_scaled_cost(100.0, 1.0, 1.0), 100);              // V099
  DG_CHECK_EQ(round_scaled_cost(100.0, 0.5, 1.0), 50);               // V100
  DG_CHECK_EQ(round_scaled_cost(5.0, 1.5, 1.0), 8);                  // V101
  DG_CHECK_EQ(round_scaled_cost(3.0, 0.5, 1.0), 2);                  // V102
  DG_CHECK_EQ(round_scaled_cost(2.0, 0.5, 1.0), 1);                  // V103
  DG_CHECK_EQ(round_scaled_cost(7.0, -1.0, 1.0), 7);                 // V104
  DG_CHECK_EQ(round_scaled_cost(7.0, std::nullopt, 1.0), 7);         // V105
  DG_CHECK_EQ(round_scaled_cost(4.0, 0.5, 0.5), 1);                  // V106
  DG_CHECK_EQ(round_scaled_cost(1.0, 0.5, 1.0), 0);                  // V107
  DG_CHECK_EQ(round_scaled_cost(-5.0, 1.0, 1.0), 0);                 // V108
  DG_CHECK_EQ(round_scaled_cost(1e12, 1.0, 1.0), 2147483647);        // V109
  DG_CHECK_EQ(round_scaled_cost(7.0, 2.0, 0.5), 7);                  // V110

  // ---- U12: fam_gauge_max V111-V115 (0x144df1660) ----
  DG_CHECK_EQ(fam_gauge_max(false, 0), 3);    // V111
  DG_CHECK_EQ(fam_gauge_max(true, 0), 1);     // V112
  DG_CHECK_EQ(fam_gauge_max(true, 1), 1);     // V113
  DG_CHECK_EQ(fam_gauge_max(true, 5), 5);     // V114
  DG_CHECK_EQ(fam_gauge_max(true, -3), 1);    // V115

  // ---- U12: fam_gauge_add V116-V124 (0x144deb110) ----
  {
    const auto check_gauge = [](int g, int o, int d, int m, int expect_g, int expect_o) {
      const FamGaugeAddResult r = fam_gauge_add(g, o, d, m);
      DG_CHECK_EQ(r.gauge, expect_g);
      DG_CHECK_EQ(r.overflow, expect_o);
    };
    check_gauge(0, 0, 1, 3, 1, 0);  // V116
    check_gauge(2, 0, 1, 3, 3, 0);  // V117
    check_gauge(2, 0, 2, 3, 3, 1);  // V118
    check_gauge(3, 1, 1, 3, 3, 2);  // V119
    check_gauge(0, 0, 5, 3, 3, 2);  // V120
    check_gauge(0, 0, 7, 3, 3, 4);  // V121
    check_gauge(1, 2, 0, 3, 1, 2);  // V122
    check_gauge(1, 2, -3, 3, 1, 2); // V123
    check_gauge(0, 0, 1, 5, 1, 0);  // V124
  }

  // ---- U21: is_fam_overkill V125-V135 (0x144df26b0) ----
  DG_CHECK(is_fam_overkill(10, true, true, true, false, false, 0));   // V125
  DG_CHECK(!is_fam_overkill(9, true, true, true, false, false, 0));   // V126
  DG_CHECK(is_fam_overkill(11, true, true, true, false, false, 0));   // V127
  DG_CHECK(!is_fam_overkill(10, true, true, true, true, false, 0));   // V128
  DG_CHECK(!is_fam_overkill(10, false, true, true, false, false, 0)); // V129
  DG_CHECK(!is_fam_overkill(10, true, true, false, false, false, 0)); // V130
  DG_CHECK(is_fam_overkill(6, true, true, true, false, true, 6));     // V131
  DG_CHECK(!is_fam_overkill(5, true, true, true, false, true, 6));    // V132
  DG_CHECK(is_fam_overkill(1, true, true, true, false, true, 0));     // V133
  DG_CHECK(!is_fam_overkill(0, true, true, true, false, true, -5));   // V134
  DG_CHECK(is_fam_overkill(1, true, true, true, false, true, -5));    // V135

  // ---- U12: fam_combo_partner V136-V139 (0x144deb9f0) ----
  DG_CHECK_EQ(fam_combo_partner(5, 7), 7);  // V136
  DG_CHECK_EQ(fam_combo_partner(5, 5), 0);  // V137
  DG_CHECK_EQ(fam_combo_partner(5, 0), 0);  // V138
  DG_CHECK_EQ(fam_combo_partner(0, 7), 0);  // V139

  // ---- U11: femme_trigger V140-V145 (0x144dd55f0) ----
  DG_CHECK(femme_trigger(10, 10));   // V140 (tie inclusive)
  DG_CHECK(femme_trigger(10, 11));   // V141
  DG_CHECK(!femme_trigger(11, 10));  // V142
  DG_CHECK(femme_trigger(0, 0));     // V143 (zero-zero inclusive)
  DG_CHECK(femme_trigger(-5, 3));    // V144
  DG_CHECK(!femme_trigger(5, -1));   // V145

  // ---- U11: femme_bust V146-V152 (0x144dd55f0) ----
  DG_CHECK(femme_bust(0, true, true, false, 14, 14));    // V146
  DG_CHECK(!femme_bust(0, true, true, false, 13, 14));   // V147
  DG_CHECK(!femme_bust(1, true, true, false, 14, 14));   // V148
  DG_CHECK(!femme_bust(0, false, true, false, 14, 14));  // V149
  DG_CHECK(!femme_bust(0, true, false, false, 14, 14));  // V150
  DG_CHECK(!femme_bust(0, true, true, true, 14, 14));    // V151
  DG_CHECK(femme_bust(0, true, true, false, 15, 14));    // V152

  // ---- U20: femme_max_down V153-V159 (0x144deb260) ----
  DG_CHECK_EQ(femme_max_down(14, 0, 10), 4);                   // V153
  DG_CHECK_EQ(femme_max_down(14, 10, 10), 0);                  // V154
  DG_CHECK_EQ(femme_max_down(8, 0, 10), 0);                    // V155
  DG_CHECK_EQ(femme_max_down(5, 0, 0), 5);                     // V156
  DG_CHECK_EQ(femme_max_down(14, 0, -5), 14);                  // V157
  DG_CHECK_EQ(femme_max_down(14, 2147483640, 100), 0);         // V158
  DG_CHECK_EQ(femme_max_down(14, 3, 7), 4);                    // V159
}

DG_TEST(bar_rules_femme_state_machine) {
  // 0x144dd55f0 epoch reset / saturating accumulation / once-per-epoch latch.
  FemmeBlessingState state;

  // Epoch 5: player callback first -> no decision until fam callback arrives.
  FemmeBlessingUpdate u = femme_blessing_record_update(state, 5, 1, 5);
  DG_CHECK(!u.consumed);
  DG_CHECK(!u.triggered);
  DG_CHECK_EQ(u.player_accumulated, 5);
  DG_CHECK_EQ(u.fam_accumulated, 0);
  DG_CHECK(!state.fired);
  DG_CHECK(state.has_player_update);
  DG_CHECK(!state.has_fam_update);

  // Fam callback completes the pair: 5 <= 8 triggers; latch set.
  u = femme_blessing_record_update(state, 5, 0, 8);
  DG_CHECK(u.consumed);
  DG_CHECK(u.triggered);
  DG_CHECK_EQ(u.player_accumulated, 5);
  DG_CHECK_EQ(u.fam_accumulated, 8);
  DG_CHECK(state.fired);

  // Same epoch afterwards: no further accumulation or trigger.
  u = femme_blessing_record_update(state, 5, 1, 100);
  DG_CHECK(!u.consumed);
  DG_CHECK(!u.triggered);
  DG_CHECK_EQ(u.player_accumulated, 5);
  DG_CHECK_EQ(u.fam_accumulated, 8);
  u = femme_blessing_record_update(state, 5, 0, 100);
  DG_CHECK(!u.consumed);
  DG_CHECK(!u.triggered);
  DG_CHECK_EQ(u.player_accumulated, 5);
  DG_CHECK_EQ(u.fam_accumulated, 8);

  // Epoch 6 resets accumulators/flags/latch; latch is consumed even when
  // playerAcc > famAcc (no trigger).
  u = femme_blessing_record_update(state, 6, 0, 2);
  DG_CHECK(!u.consumed);
  DG_CHECK(!u.triggered);
  DG_CHECK_EQ(u.player_accumulated, 0);
  DG_CHECK_EQ(u.fam_accumulated, 2);
  u = femme_blessing_record_update(state, 6, 1, 3);
  DG_CHECK(u.consumed);
  DG_CHECK(!u.triggered);
  DG_CHECK(state.fired);
  u = femme_blessing_record_update(state, 6, 1, -10);
  DG_CHECK(!u.consumed);
  DG_CHECK_EQ(u.player_accumulated, 3);

  // Epoch 7: negative amounts accumulate and compare normally (-5 <= 3).
  u = femme_blessing_record_update(state, 7, 1, -5);
  DG_CHECK(!u.consumed);
  u = femme_blessing_record_update(state, 7, 0, 3);
  DG_CHECK(u.consumed);
  DG_CHECK(u.triggered);
  DG_CHECK_EQ(u.player_accumulated, -5);
  DG_CHECK_EQ(u.fam_accumulated, 3);

  // Epoch 8: zero-zero triggers (tie inclusive).
  u = femme_blessing_record_update(state, 8, 0, 0);
  DG_CHECK(!u.consumed);
  u = femme_blessing_record_update(state, 8, 1, 0);
  DG_CHECK(u.consumed);
  DG_CHECK(u.triggered);
  DG_CHECK_EQ(u.player_accumulated, 0);
  DG_CHECK_EQ(u.fam_accumulated, 0);

  // Epoch 9: saturating int32 accumulation (+INT_MAX saturates, not wraps).
  FemmeBlessingState sat;
  u = femme_blessing_record_update(sat, 1, 1, std::numeric_limits<int>::max());
  DG_CHECK(!u.consumed);
  u = femme_blessing_record_update(sat, 1, 1, 100);
  DG_CHECK(!u.consumed);
  DG_CHECK_EQ(u.player_accumulated, std::numeric_limits<int>::max());
  u = femme_blessing_record_update(sat, 1, 0, std::numeric_limits<int>::max());
  DG_CHECK(u.consumed);
  DG_CHECK(u.triggered);  // INT_MAX <= INT_MAX
  DG_CHECK_EQ(u.player_accumulated, std::numeric_limits<int>::max());
  DG_CHECK_EQ(u.fam_accumulated, std::numeric_limits<int>::max());

  // Epoch 10: negative saturation at INT_MIN.
  FemmeBlessingState neg;
  u = femme_blessing_record_update(neg, 1, 1, std::numeric_limits<int>::min());
  DG_CHECK(!u.consumed);
  u = femme_blessing_record_update(neg, 1, 1, -100);
  DG_CHECK(!u.consumed);
  DG_CHECK_EQ(u.player_accumulated, std::numeric_limits<int>::min());
  u = femme_blessing_record_update(neg, 1, 0, -1);
  DG_CHECK(u.consumed);
  DG_CHECK(u.triggered);  // INT_MIN <= -1
  DG_CHECK_EQ(u.fam_accumulated, -1);

  // Max-down wiring through the state machine: base 14, amount 10 -> 4;
  // a second epoch adds to the cumulative down (14 - 20 -> clamp 0).
  int cumulative = 0;
  cumulative += 10;
  DG_CHECK_EQ(femme_max_down(14, 0, cumulative), 4);
  cumulative += 10;
  DG_CHECK_EQ(femme_max_down(14, 0, cumulative), 0);
}

// @@TEST_APPEND@@
// ---------------------------------------------------------------------------
// Runner
// ---------------------------------------------------------------------------

int main() {
  const auto& tests = dg::test::registry();
  int failed_tests = 0;
  std::printf("Running %llu dg_bar_rules tests\n",
              static_cast<unsigned long long>(tests.size()));
  for (const auto& test : tests) {
    const int before = dg::test::failure_count();
    std::printf("[ RUN  ] %s\n", test.name.c_str());
    test.fn();
    const int after = dg::test::failure_count();
    if (after == before) {
      std::printf("[  OK  ] %s\n", test.name.c_str());
    } else {
      std::printf("[ FAIL ] %s (%d failed checks)\n", test.name.c_str(), after - before);
      ++failed_tests;
    }
  }
  const int total = static_cast<int>(tests.size());
  std::printf("Summary: %d/%d tests passed, %d failed checks\n", total - failed_tests, total,
              dg::test::failure_count());
  return failed_tests == 0 ? 0 : 1;
}
