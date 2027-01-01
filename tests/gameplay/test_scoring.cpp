// Host unit tests for the clean-room scoring, difficulty and result-screen
// module (g02).
//
// Expectations trace to reports/tasks/b14.md, docs/gameplay/scoring.md,
// analysis/gameplay/scoring.json and the generated catalog from
// analysis/gameplay/extracted/*.json. Synthetic overrides exercise every
// ScoringHooks boundary for unresolved native logic (U01-U20).
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <initializer_list>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/scoring.h"
#include "gameplay_test_runner.h"
#include "test_harness.h"

using namespace dg::gameplay::scoring;

namespace {

bool has_rule(const std::vector<ScoringEvent>& events, std::string_view rule_id) {
  for (const ScoringEvent& event : events) {
    if (event.rule_id == rule_id) {
      return true;
    }
  }
  return false;
}

bool has_type(const std::vector<ScoringEvent>& events, EventType type) {
  for (const ScoringEvent& event : events) {
    if (event.type == type) {
      return true;
    }
  }
  return false;
}

void check_events_registered(const std::vector<ScoringEvent>& events) {
  for (const ScoringEvent& event : events) {
    if (find_evidence(event.rule_id) == nullptr) {
      DG_CHECK(false);
    }
  }
}

bool ints_are(const std::vector<int>& actual, std::initializer_list<int> expected) {
  if (actual.size() != expected.size()) {
    return false;
  }
  std::size_t i = 0;
  for (int value : expected) {
    if (actual[i] != value) {
      return false;
    }
    ++i;
  }
  return true;
}

}  // namespace

DG_TEST(evidence_unresolved_and_sources_invariants) {
  const auto& evidence = evidence_table();
  DG_CHECK(evidence.size() >= 50);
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
  DG_CHECK(find_evidence("g02.does.not.exist") == nullptr);

  const auto& hyps = hypotheses();
  DG_CHECK_EQ(hyps.size(), static_cast<std::size_t>(10));
  for (int i = 1; i <= 10; ++i) {
    const std::string id = "H" + std::to_string(i);
    const HypothesisRef* h = find_hypothesis(id);
    DG_CHECK(h != nullptr);
    if (h != nullptr) {
      DG_CHECK(!h->topic.empty());
      DG_CHECK(!h->hypothesis.empty());
      DG_CHECK(!h->why.empty());
      DG_CHECK(!h->evidence.empty());
      DG_CHECK(!h->verify_by.empty());
    }
  }
  DG_CHECK(find_hypothesis("H11") == nullptr);

  // p86: p07 resolved U01-U09, U15 and U18 are implemented in the default
  // runtime; only the 9 partial items remain in the hook/blocker table.
  const auto& unresolved = unresolved_mechanics();
  DG_CHECK_EQ(unresolved.size(), static_cast<std::size_t>(9));
  for (const UnresolvedMechanic& mech : unresolved) {
    DG_CHECK(!mech.id.empty());
    DG_CHECK(!mech.title.empty());
    DG_CHECK(!mech.unknown.empty());
    DG_CHECK(!mech.handling.empty());
    DG_CHECK(!mech.follow_up.empty());
    DG_CHECK(!mech.rule_ids.empty());
    DG_CHECK(find_unresolved(mech.id) == &mech);
    for (std::string_view rule_id : mech.rule_ids) {
      DG_CHECK(find_evidence(rule_id) != nullptr);
    }
  }
  DG_CHECK(find_unresolved("U01") == nullptr);
  DG_CHECK(find_unresolved("U08") == nullptr);
  DG_CHECK(find_unresolved("U10") != nullptr);
  DG_CHECK(find_unresolved("U20") != nullptr);
  DG_CHECK(find_unresolved("U21") == nullptr);

  const auto& digests = source_digests();
  DG_CHECK_EQ(digests.size(), static_cast<std::size_t>(12));
  bool found_b14 = false;
  for (const SourceDigest& digest : digests) {
    DG_CHECK(!digest.path.empty());
    DG_CHECK_EQ(digest.sha256.size(), static_cast<std::size_t>(64));
    DG_CHECK(digest.bytes > 0);
    if (digest.path == "analysis/gameplay/scoring.json") {
      found_b14 = true;
      DG_CHECK_EQ(digest.bytes, 141155);
      DG_CHECK_EQ(digest.sha256,
                  "8a051d660d34635203c14cdddace7a36aba369858b7c108bbdb25a8a25b1515c");
    }
  }
  DG_CHECK(found_b14);

  const auto& text = localized_text_table();
  DG_CHECK(text.size() >= 70);
  DG_CHECK_EQ(localized_text("SYS_05BTN_ING_011"), "Base Score");
  DG_CHECK_EQ(localized_text("SYS_05BTN_ING_012"), "Type Bonus");
  DG_CHECK_EQ(localized_text("SYS_05BTN_ING_013"), "House Special");
  DG_CHECK_EQ(localized_text("SYS_05BTN_ING_010"), "Challenge Bonus");
  DG_CHECK_EQ(localized_text("SYS_05BTN_ING_070"), "Overkill Bonus");
  DG_CHECK_EQ(localized_text("SYS_05BTN_END_000"), "Title Screen");
  DG_CHECK_EQ(localized_text("SYS_05BTN_END_020"), "Continue");
  DG_CHECK_EQ(localized_text("SYS_05BTN_TTL_000"), "New Game");
  DG_CHECK_EQ(localized_text("SYS_05BTN_MNU_020"), "Max Intoxication");
  DG_CHECK_EQ(localized_text("SYS_05BTN_MNU_051"), "Required Intoxication: {0}");
  DG_CHECK_EQ(localized_text("SYS_05BTN_MNU_015"), "LEVEL");
  DG_CHECK_EQ(localized_text("SYS_MISSING_KEY"), "");
}

DG_TEST(catalog_difficulty_rules_and_hard_modifiers) {
  const ScoringCatalog& catalog = default_catalog();
  const DifficultyRulesDef& rules = catalog.difficulty_rules;
  DG_CHECK(rules.default_difficulty == Difficulty::Normal);
  DG_CHECK_EQ(rules.heading_key, "SYS_SELECT_DIFFICULTY");
  DG_CHECK_EQ(rules.heading_en, "Difficulty");
  DG_CHECK_EQ(rules.cards.size(), static_cast<std::size_t>(2));
  const DifficultyCardDef* normal = catalog.find_card(Difficulty::Normal);
  const DifficultyCardDef* hard = catalog.find_card(Difficulty::Hard);
  DG_CHECK(normal != nullptr);
  DG_CHECK(hard != nullptr);
  if (normal != nullptr) {
    DG_CHECK_EQ(normal->card_name, "Card_Normal");
    DG_CHECK_EQ(normal->title_key, "SYS_SELECT_DIFFICULTY_01_TITLE");
    DG_CHECK_EQ(normal->title_en, "[Straight]");
    DG_CHECK_EQ(normal->description_key, "SYS_SELECT_DIFFICULTY_01_TEXT");
    DG_CHECK(normal->description_en.find("Straightforward difficulty.") !=
             std::string_view::npos);
  }
  if (hard != nullptr) {
    DG_CHECK_EQ(hard->card_name, "Card_Hard");
    DG_CHECK_EQ(hard->title_key, "SYS_SELECT_DIFFICULTY_02_TITLE");
    DG_CHECK_EQ(hard->title_en, "[Strong]");
    DG_CHECK_EQ(hard->description_key, "SYS_SELECT_DIFFICULTY_02_TEXT");
    DG_CHECK(hard->description_en.find("stronger dose of difficulty") !=
             std::string_view::npos);
  }
  DG_CHECK_EQ(rules.initial_alcohol_max, 14);
  DG_CHECK(ints_are(rules.initial_unlocked_drinks, {10, 20}));
  DG_CHECK_EQ(rules.hard_modifiers.fam_alcohol_max_multiplier, 1.5);
  DG_CHECK_EQ(rules.hard_modifiers.fam_skill_combo_weight_multipliers.size(),
              static_cast<std::size_t>(1));
  if (!rules.hard_modifiers.fam_skill_combo_weight_multipliers.empty()) {
    DG_CHECK_EQ(rules.hard_modifiers.fam_skill_combo_weight_multipliers[0].fam_skill_id, 6);
    DG_CHECK_NEAR(rules.hard_modifiers.fam_skill_combo_weight_multipliers[0].multiplier, 2.0,
                  1e-12);
  }
  DG_CHECK(ints_are(rules.hard_modifiers.fam_skills_ignoring_fam_alcohol_condition, {6}));
  DG_CHECK_EQ(rules.hard_modifiers.declared_unserialized_fields.size(),
              static_cast<std::size_t>(7));
  DG_CHECK_EQ(rules.declared_unserialized_rule_properties.size(),
              static_cast<std::size_t>(30));

  const auto table = hard_modifier_table();
  DG_CHECK_EQ(table.size(), static_cast<std::size_t>(10));
  DG_CHECK(table[0].serialized && table[0].scalar_value_known);
  DG_CHECK_EQ(table[0].name, "FamAlcoholMaxMultiplier");
  DG_CHECK_NEAR(table[0].scalar_value, 1.5, 1e-12);
  DG_CHECK(table[1].serialized && !table[1].scalar_value_known);
  DG_CHECK(table[2].serialized && !table[2].scalar_value_known);
  for (std::size_t i = 3; i < table.size(); ++i) {
    DG_CHECK(!table[i].serialized);
    DG_CHECK(!table[i].scalar_value_known);
  }
  DG_CHECK(is_declared_unserialized_hard_modifier("XPMultiplier"));
  DG_CHECK(is_declared_unserialized_hard_modifier("SoulCostMultiplier"));
  DG_CHECK(!is_declared_unserialized_hard_modifier("FamAlcoholMaxMultiplier"));
  DG_CHECK(is_declared_unserialized_rule_property("InitialCoins"));
  DG_CHECK(is_declared_unserialized_rule_property("MaxPlayerLevelOverride"));
  DG_CHECK(is_declared_unserialized_rule_property("OverkillAlcoholMargin"));
  DG_CHECK(is_declared_unserialized_rule_property("AlcoholUpdateEffectDuration"));
  DG_CHECK(!is_declared_unserialized_rule_property("InitialAlcoholMax"));

  const std::optional<double> alcohol_mult = hard_modifier_value("FamAlcoholMaxMultiplier");
  DG_CHECK(alcohol_mult.has_value());
  if (alcohol_mult.has_value()) {
    DG_CHECK_NEAR(*alcohol_mult, 1.5, 1e-12);
  }
  DG_CHECK(!hard_modifier_value("FamSkillComboWeightMultipliers").has_value());
  DG_CHECK(!hard_modifier_value("FamSkillsIgnoringFamAlcoholCondition").has_value());
  DG_CHECK(!hard_modifier_value("XPMultiplier").has_value());
  ScoringHooks hooks;
  hooks.hard_modifier_value = [](std::string_view name) -> std::optional<double> {
    if (name == "XPMultiplier") {
      return 1.25;
    }
    return std::nullopt;
  };
  const std::optional<double> xp = hard_modifier_value("XPMultiplier", hooks);
  DG_CHECK(xp.has_value());
  if (xp.has_value()) {
    DG_CHECK_NEAR(*xp, 1.25, 1e-12);
  }
  DG_CHECK(!hard_modifier_value("SoulCostMultiplier", hooks).has_value());

  const auto coin_fields = declared_coin_multiplier_fields();
  DG_CHECK_EQ(coin_fields.size(), static_cast<std::size_t>(3));
  DG_CHECK_EQ(coin_fields[0], "CoinGainedMultiplier");
  DG_CHECK_EQ(coin_fields[1], "CoinUsedMultiplier");
  DG_CHECK_EQ(coin_fields[2], "FamCoinGainedMultiplier");
}

DG_TEST(difficulty_selection_and_preview) {
  DifficultySelection normal = select_difficulty(0);
  DG_CHECK(normal.difficulty == Difficulty::Normal);
  DG_CHECK(normal.valid_argument);
  DG_CHECK(!normal.from_card);
  DG_CHECK_EQ(normal.card_index, -1);
  DG_CHECK_EQ(normal.events.size(), static_cast<std::size_t>(1));
  DG_CHECK(has_rule(normal.events, "g02.difficulty.select"));
  check_events_registered(normal.events);

  DifficultySelection hard = select_difficulty(1);
  DG_CHECK(hard.difficulty == Difficulty::Hard);
  DG_CHECK(hard.valid_argument);

  DifficultySelection fallback = select_difficulty(7);
  DG_CHECK(fallback.difficulty == Difficulty::Normal);
  DG_CHECK(!fallback.valid_argument);

  DifficultySelection negative = select_difficulty(-1);
  DG_CHECK(negative.difficulty == Difficulty::Normal);
  DG_CHECK(!negative.valid_argument);
  DG_CHECK(valid_difficulty(1) == Difficulty::Hard);
  DG_CHECK(valid_difficulty(9) == Difficulty::Normal);

  DifficultySelection card0 = select_difficulty_card(0);
  DG_CHECK(card0.from_card);
  DG_CHECK(card0.valid_argument);
  DG_CHECK_EQ(card0.card_index, 0);
  DG_CHECK(card0.difficulty == Difficulty::Normal);
  DG_CHECK(has_rule(card0.events, "g02.difficulty.cards"));

  DifficultySelection card1 = select_difficulty_card(1);
  DG_CHECK(card1.from_card);
  DG_CHECK_EQ(card1.card_index, 1);
  DG_CHECK(card1.difficulty == Difficulty::Hard);

  DifficultySelection card_bad = select_difficulty_card(5);
  DG_CHECK(!card_bad.from_card);
  DG_CHECK(!card_bad.valid_argument);
  DG_CHECK_EQ(card_bad.card_index, -1);
  DG_CHECK(card_bad.difficulty == Difficulty::Normal);

  const ScoringCatalog& catalog = default_catalog();
  DifficultyPreview preview = preview_difficulty(catalog, Difficulty::Hard, ScoringHooks{});
  DG_CHECK(preview.difficulty == Difficulty::Hard);
  DG_CHECK(preview.resolved);
  DG_CHECK_EQ(preview.level, 1);
  DG_CHECK_EQ(preview.max_level, 20);
  DG_CHECK_EQ(preview.effective_total_xp, 0);
  DG_CHECK_EQ(preview.coin, 0);
  DG_CHECK_EQ(preview.alcohol_max, 15);
  DG_CHECK_EQ(preview.hand_limit, 2);
  DG_CHECK_EQ(preview.lp, 0);
  DG_CHECK_EQ(preview.events.size(), static_cast<std::size_t>(1));
  DG_CHECK(has_rule(preview.events, "g02.difficulty.preview"));

  ScoringHooks hooks;
  bool called = false;
  hooks.difficulty_preview = [&called](Difficulty d, const ScoringCatalog&) {
    called = true;
    DifficultyPreview p;
    p.difficulty = d;
    p.level = 4;
    p.max_level = 20;
    p.effective_total_xp = 123;
    p.coin = 77;
    p.alcohol_max = 99;
    p.lp = 3;
    p.initial_hand_count = 5;
    p.hand_limit = 8;
    p.alcohol_max_bonus = 2;
    p.lp_bonus = 1;
    p.initial_hand_count_bonus = 1;
    p.hand_limit_bonus = 2;
    p.resolved = true;
    return p;
  };
  DifficultyPreview custom = preview_difficulty(catalog, Difficulty::Hard, hooks);
  DG_CHECK(called);
  DG_CHECK(custom.resolved);
  DG_CHECK(custom.difficulty == Difficulty::Hard);
  DG_CHECK_EQ(custom.level, 4);
  DG_CHECK_EQ(custom.effective_total_xp, 123);
  DG_CHECK_EQ(custom.coin, 77);
  DG_CHECK_EQ(custom.alcohol_max, 99);
  DG_CHECK_EQ(custom.lp, 3);
  DG_CHECK_EQ(custom.initial_hand_count, 5);
  DG_CHECK_EQ(custom.hand_limit, 8);
  DG_CHECK_EQ(custom.events.size(), static_cast<std::size_t>(1));
}

DG_TEST(xp_table_prefix_sums_and_level_lookup) {
  const ScoringCatalog& catalog = default_catalog();
  DG_CHECK_EQ(catalog.level_table.size(), static_cast<std::size_t>(20));
  const PlayerLevelRow* lv1 = catalog.find_level(1);
  const PlayerLevelRow* lv2 = catalog.find_level(2);
  const PlayerLevelRow* lv20 = catalog.find_level(20);
  DG_CHECK(lv1 != nullptr);
  DG_CHECK(lv2 != nullptr);
  DG_CHECK(lv20 != nullptr);
  if (lv1 != nullptr) {
    DG_CHECK_EQ(lv1->xp_to_this_level, 0);
    DG_CHECK_EQ(lv1->xp_to_this_level_hard, 0);
    DG_CHECK_EQ(lv1->alcohol_max, 15);
    DG_CHECK_EQ(lv1->trick_count, 0);
    DG_CHECK_EQ(lv1->hand_limit, 2);
    DG_CHECK_EQ(lv1->lp, 0);
    DG_CHECK_EQ(lv1->soul_capacity, 3);
    DG_CHECK_EQ(lv1->soul_variety, 7);
  }
  if (lv2 != nullptr) {
    DG_CHECK_EQ(lv2->xp_to_this_level, 30);
    DG_CHECK_EQ(lv2->xp_to_this_level_hard, 33);
    DG_CHECK_EQ(lv2->alcohol_max, 16);
    DG_CHECK_EQ(lv2->hand_limit, 3);
    DG_CHECK_EQ(lv2->lp, 0);
  }
  if (lv20 != nullptr) {
    DG_CHECK_EQ(lv20->xp_to_this_level, 125);
    DG_CHECK_EQ(lv20->xp_to_this_level_hard, 191);
    DG_CHECK_EQ(lv20->alcohol_max, 34);
    DG_CHECK_EQ(lv20->trick_count, 2);
    DG_CHECK_EQ(lv20->hand_limit, 7);
    DG_CHECK_EQ(lv20->lp, 3);
    DG_CHECK_EQ(lv20->soul_capacity, 7);
    DG_CHECK_EQ(lv20->soul_variety, 13);
  }
  DG_CHECK(catalog.find_level(0) == nullptr);
  DG_CHECK(catalog.find_level(21) == nullptr);

  const std::vector<int> raw_normal = raw_xp_column(Difficulty::Normal);
  const std::vector<int> raw_hard = raw_xp_column(Difficulty::Hard);
  DG_CHECK_EQ(raw_normal.size(), static_cast<std::size_t>(20));
  DG_CHECK_EQ(raw_hard.size(), static_cast<std::size_t>(20));
  DG_CHECK(ints_are(raw_normal, {0, 30, 33, 37, 41, 45, 50, 54, 59, 64, 69, 75, 80, 86, 92,
                                 98, 105, 111, 118, 125}));
  DG_CHECK(ints_are(raw_hard, {0, 33, 38, 44, 50, 57, 64, 71, 79, 87, 96, 105, 114, 124, 134,
                               145, 156, 167, 179, 191}));

  const std::vector<int> cumulative_normal = reference_cumulative_xp_table(Difficulty::Normal);
  const std::vector<int> cumulative_hard = reference_cumulative_xp_table(Difficulty::Hard);
  DG_CHECK(ints_are(cumulative_normal, {0, 30, 63, 100, 141, 186, 236, 290, 349, 413, 482,
                                        557, 637, 723, 815, 913, 1018, 1129, 1247, 1372}));
  DG_CHECK(ints_are(cumulative_hard, {0, 33, 71, 115, 165, 222, 286, 357, 436, 523, 619, 724,
                                      838, 962, 1096, 1241, 1397, 1564, 1743, 1934}));
  DG_CHECK_EQ(reference_max_total_xp(Difficulty::Normal), 1372);
  DG_CHECK_EQ(reference_max_total_xp(Difficulty::Hard), 1934);

  ScoringHooks hooks;
  DG_CHECK(!cumulative_xp_is_hypothesis(hooks));
  DG_CHECK(resolve_cumulative_xp_table(Difficulty::Normal) == cumulative_normal);
  DG_CHECK_EQ(max_player_level(catalog, Difficulty::Normal, hooks), 20);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, -5, hooks), 1);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 0, hooks), 1);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 29, hooks), 1);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 30, hooks), 2);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 62, hooks), 2);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 63, hooks), 3);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 1247, hooks), 19);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 1371, hooks), 19);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 1372, hooks), 20);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 99999, hooks), 20);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Hard, 33, hooks), 2);

  hooks.cumulative_xp_table = [](Difficulty) { return std::vector<int>{0, 10, 20}; };
  hooks.max_player_level = [](const ScoringCatalog&, Difficulty) { return 3; };
  DG_CHECK(!cumulative_xp_is_hypothesis(hooks));
  DG_CHECK(ints_are(resolve_cumulative_xp_table(Difficulty::Normal, hooks), {0, 10, 20}));
  DG_CHECK_EQ(max_player_level(catalog, Difficulty::Normal, hooks), 3);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 0, hooks), 1);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 9, hooks), 1);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 10, hooks), 2);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 19, hooks), 2);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 20, hooks), 3);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 50, hooks), 3);
}

DG_TEST(battle_xp_and_level_param_rows) {
  const ScoringCatalog& catalog = default_catalog();
  BattleXpResult basic = apply_battle_xp(5, Difficulty::Normal, 0, ScoringHooks{});
  DG_CHECK_EQ(basic.run_alcohol_consumed, 5);
  DG_CHECK(basic.difficulty == Difficulty::Normal);
  DG_CHECK_NEAR(basic.xp_multiplier, 1.0, 1e-12);
  DG_CHECK(basic.multiplier_resolved);
  DG_CHECK(basic.grant_resolved);
  DG_CHECK_EQ(basic.xp_granted, 5);
  DG_CHECK_EQ(basic.total_xp_before, 0);
  DG_CHECK_EQ(basic.total_xp_after, 5);
  DG_CHECK_EQ(basic.level_before, 1);
  DG_CHECK_EQ(basic.level_after, 1);
  DG_CHECK(has_rule(basic.events, "g02.xp.battle"));
  check_events_registered(basic.events);

  BattleXpResult negative = apply_battle_xp(-4, Difficulty::Hard, 15, ScoringHooks{});
  DG_CHECK_EQ(negative.xp_granted, 0);
  DG_CHECK_EQ(negative.total_xp_after, 15);
  DG_CHECK_EQ(negative.level_before, 1);
  DG_CHECK_EQ(negative.level_after, 1);

  ScoringHooks hooks;
  bool multiplier_seen = false;
  bool grant_seen = false;
  hooks.xp_multiplier = [&multiplier_seen](Difficulty d, double reference) {
    multiplier_seen = (d == Difficulty::Normal && reference == 1.0);
    return 2.0;
  };
  hooks.battle_xp_grant = [&grant_seen](int consumed, Difficulty d, int reference_xp) {
    grant_seen = (consumed == 5 && d == Difficulty::Normal && reference_xp == 10);
    return reference_xp + 3;
  };
  BattleXpResult custom = apply_battle_xp(5, Difficulty::Normal, 28, hooks);
  DG_CHECK(multiplier_seen);
  DG_CHECK(grant_seen);
  DG_CHECK(custom.multiplier_resolved);
  DG_CHECK(custom.grant_resolved);
  DG_CHECK_NEAR(custom.xp_multiplier, 2.0, 1e-12);
  DG_CHECK_EQ(custom.xp_granted, 13);
  DG_CHECK_EQ(custom.total_xp_after, 41);
  DG_CHECK_EQ(custom.level_before, 1);
  DG_CHECK_EQ(custom.level_after, 2);

  // Recovered GetLevelParams emits the four descriptor rows only.
  const std::vector<LevelStatRow> lv1_rows = level_stat_rows(catalog, 1, ScoringHooks{});
  DG_CHECK_EQ(lv1_rows.size(), static_cast<std::size_t>(4));
  if (lv1_rows.size() == 4) {
    DG_CHECK_EQ(lv1_rows[0].parameter_name, "AlcoholMax");
    DG_CHECK_EQ(lv1_rows[0].display_key, "SYS_05BTN_MNU_020");
    DG_CHECK_EQ(lv1_rows[0].value, 15);
    DG_CHECK_EQ(lv1_rows[1].parameter_name, "TrickCount");
    DG_CHECK_EQ(lv1_rows[1].display_key, "SYS_05BTN_MNU_022");
    DG_CHECK_EQ(lv1_rows[1].value, 0);
    DG_CHECK_EQ(lv1_rows[2].parameter_name, "HandLimit");
    DG_CHECK_EQ(lv1_rows[2].display_key, "SYS_05BTN_MNU_023");
    DG_CHECK_EQ(lv1_rows[2].value, 2);
    DG_CHECK_EQ(lv1_rows[3].parameter_name, "LP");
    DG_CHECK_EQ(lv1_rows[3].display_key, "SYS_05BTN_MNU_021");
    DG_CHECK_EQ(lv1_rows[3].value, 0);
  }
  const std::vector<LevelStatRow> lv6_rows = level_stat_rows(catalog, 6, ScoringHooks{});
  DG_CHECK_EQ(lv6_rows.size(), static_cast<std::size_t>(4));
  if (lv6_rows.size() == 4) {
    DG_CHECK_EQ(lv6_rows[0].value, 20);
    DG_CHECK_EQ(lv6_rows[1].value, 1);
    DG_CHECK_EQ(lv6_rows[2].value, 4);
    DG_CHECK_EQ(lv6_rows[3].value, 2);
  }
  DG_CHECK(level_stat_rows(catalog, 99, ScoringHooks{}).empty());

  ScoringHooks param_hooks;
  bool params_called = false;
  param_hooks.level_params = [&params_called](int level, const ScoringCatalog&) {
    params_called = true;
    return std::vector<LevelStatRow>{{"Custom", "CUSTOM_KEY", level * 2}};
  };
  const std::vector<LevelStatRow> custom_rows = level_stat_rows(catalog, 4, param_hooks);
  DG_CHECK(params_called);
  DG_CHECK_EQ(custom_rows.size(), static_cast<std::size_t>(1));
  if (!custom_rows.empty()) {
    DG_CHECK_EQ(custom_rows[0].parameter_name, "Custom");
    DG_CHECK_EQ(custom_rows[0].display_key, "CUSTOM_KEY");
    DG_CHECK_EQ(custom_rows[0].value, 8);
  }

  LpResolution lp1 = resolve_level_lp(catalog, 1, ScoringHooks{});
  DG_CHECK_EQ(lp1.raw_lp, 0);
  DG_CHECK_EQ(lp1.value, 0);
  DG_CHECK(lp1.resolved);  // recovered p07 U05: LP column is absolute
  LpResolution lp3 = resolve_level_lp(catalog, 3, ScoringHooks{});
  DG_CHECK_EQ(lp3.raw_lp, 1);
  DG_CHECK_EQ(lp3.value, 1);
  DG_CHECK(lp3.resolved);
  LpResolution lp_missing = resolve_level_lp(catalog, 99, ScoringHooks{});
  DG_CHECK_EQ(lp_missing.value, 0);
  DG_CHECK(!lp_missing.resolved);

  ScoringHooks lp_hooks;
  lp_hooks.resolve_lp = [](const PlayerLevelRow&, int raw_lp) { return raw_lp + 5; };
  LpResolution lp_custom = resolve_level_lp(catalog, 1, lp_hooks);
  DG_CHECK(lp_custom.resolved);
  DG_CHECK_EQ(lp_custom.raw_lp, 0);
  DG_CHECK_EQ(lp_custom.value, 5);
  const auto lp_rows = level_stat_rows(catalog, 1, lp_hooks);
  DG_CHECK_EQ(lp_rows.size(), static_cast<std::size_t>(4));
  if (lp_rows.size() == 4) {
    DG_CHECK_EQ(lp_rows[3].value, 5);
  }
  ScoringHooks key_hooks;
  key_hooks.level_param_display_key = [](std::string_view name) -> std::string_view {
    return name == "TrickCount" ? "KEY_TRICK_COUNT" : "";
  };
  const auto key_rows = level_stat_rows(catalog, 1, key_hooks);
  DG_CHECK_EQ(key_rows.size(), static_cast<std::size_t>(4));
  if (key_rows.size() == 4) {
    DG_CHECK_EQ(key_rows[1].display_key, "KEY_TRICK_COUNT");
    DG_CHECK_EQ(key_rows[0].display_key, "");
  }

  const auto diff_1_6 = level_up_param_diff(catalog, 1, 6, ScoringHooks{});
  DG_CHECK_EQ(diff_1_6.size(), static_cast<std::size_t>(4));
  bool saw_alcohol = false;
  bool saw_trick = false;
  bool saw_hand = false;
  bool saw_lp = false;
  for (const LevelParamDiff& diff : diff_1_6) {
    if (diff.parameter_name == "AlcoholMax") {
      saw_alcohol = true;
      DG_CHECK_EQ(diff.old_value, 15);
      DG_CHECK_EQ(diff.new_value, 20);
      DG_CHECK_EQ(diff.display_key, "SYS_05BTN_MNU_020");
    } else if (diff.parameter_name == "TrickCount") {
      saw_trick = true;
      DG_CHECK_EQ(diff.old_value, 0);
      DG_CHECK_EQ(diff.new_value, 1);
    } else if (diff.parameter_name == "HandLimit") {
      saw_hand = true;
      DG_CHECK_EQ(diff.old_value, 2);
      DG_CHECK_EQ(diff.new_value, 4);
      DG_CHECK_EQ(diff.display_key, "SYS_05BTN_MNU_023");
    } else if (diff.parameter_name == "LP") {
      saw_lp = true;
      DG_CHECK_EQ(diff.old_value, 0);
      DG_CHECK_EQ(diff.new_value, 2);
      DG_CHECK_EQ(diff.display_key, "SYS_05BTN_MNU_021");
    }
  }
  DG_CHECK(saw_alcohol && saw_trick && saw_hand && saw_lp);
  DG_CHECK(level_up_param_diff(catalog, 6, 6, ScoringHooks{}).empty());
  ScoringHooks diff_hooks;
  diff_hooks.level_up_param_diff = [](int old_level, int new_level, const ScoringCatalog&) {
    return std::vector<LevelParamDiff>{{"Custom", "K", old_level, new_level}};
  };
  const auto custom_diff = level_up_param_diff(catalog, 2, 9, diff_hooks);
  DG_CHECK_EQ(custom_diff.size(), static_cast<std::size_t>(1));
  if (!custom_diff.empty()) {
    DG_CHECK_EQ(custom_diff[0].old_value, 2);
    DG_CHECK_EQ(custom_diff[0].new_value, 9);
  }
}

DG_TEST(gauge_increment_finish_and_state) {
  const ScoringCatalog& catalog = default_catalog();
  GrowthGauge gauge(catalog, Difficulty::Normal, 0, 1, ScoringHooks{});
  DG_CHECK(!gauge.cumulative_table_hypothesis());
  DG_CHECK_EQ(gauge.need_total_xp().size(), static_cast<std::size_t>(20));
  DG_CHECK_EQ(gauge.max_level(), 20);
  GaugeTextState s = gauge.state();
  DG_CHECK_EQ(s.current_level, 1);
  DG_CHECK_EQ(s.current_xp, 0);
  DG_CHECK_EQ(s.target_total_xp, 0);
  DG_CHECK_EQ(s.target_player_level, 1);
  DG_CHECK_EQ(s.max_level, 20);
  DG_CHECK_EQ(s.next_xp, 30);
  DG_CHECK_EQ(s.within_xp, 0);
  DG_CHECK_EQ(s.display_xp, 0);
  DG_CHECK_NEAR(s.progress, 0.0, 1e-12);
  DG_CHECK(!s.timer_active);
  DG_CHECK(!s.loop_se_active);

  gauge.set_target_progress(3, 1);
  GaugeStartOutcome start = gauge.start_update();
  DG_CHECK(start.timer_started);
  DG_CHECK(start.loop_se_started);
  DG_CHECK(start.on_finish_bound);
  DG_CHECK(start.on_level_up_bound);
  DG_CHECK_NEAR(start.timer_interval_seconds, 0.05, 1e-12);
  DG_CHECK(has_rule(start.events, "g02.gauge.start"));
  check_events_registered(start.events);

  GaugeTickOutcome tick1 = gauge.tick();
  DG_CHECK(tick1.timer_was_active);
  DG_CHECK(tick1.incremented_xp);
  DG_CHECK(!tick1.finished_update);
  DG_CHECK(!tick1.leveled_up);
  DG_CHECK(has_rule(tick1.events, "g02.gauge.tick"));
  s = gauge.state();
  DG_CHECK_EQ(s.current_xp, 1);
  DG_CHECK_EQ(s.display_xp, 1);
  DG_CHECK_EQ(s.within_xp, 1);
  DG_CHECK_EQ(s.next_xp, 30);
  DG_CHECK_NEAR(s.progress, 1.0 / 30.0, 1e-12);
  DG_CHECK(s.timer_active);

  GaugeTickOutcome tick2 = gauge.tick();
  DG_CHECK(tick2.incremented_xp);
  DG_CHECK_EQ(gauge.state().current_xp, 2);
  GaugeTickOutcome tick3 = gauge.tick();
  DG_CHECK(tick3.incremented_xp);
  DG_CHECK_EQ(gauge.state().current_xp, 3);
  DG_CHECK_NEAR(gauge.state().progress, 3.0 / 30.0, 1e-12);

  GaugeTickOutcome finish = gauge.tick();
  DG_CHECK(finish.timer_was_active);
  DG_CHECK(!finish.incremented_xp);
  DG_CHECK(finish.finished_update);
  DG_CHECK(finish.cleared_timer);
  DG_CHECK(finish.stopped_loop_se);
  DG_CHECK(finish.played_stop_se);
  DG_CHECK(!finish.leveled_up);
  DG_CHECK(has_rule(finish.events, "g02.gauge.finish"));
  check_events_registered(finish.events);
  s = gauge.state();
  DG_CHECK_EQ(s.current_xp, 3);
  DG_CHECK_EQ(s.current_level, 1);
  DG_CHECK(!s.timer_active);
  DG_CHECK(!s.loop_se_active);
  DG_CHECK(s.on_finish_bound);
  DG_CHECK(s.on_level_up_bound);
}

DG_TEST(gauge_level_up_cap_and_difficulty_switch) {
  const ScoringCatalog& catalog = default_catalog();
  GrowthGauge gauge(catalog, Difficulty::Normal, 29, 1, ScoringHooks{});
  gauge.set_target_progress(30, 2);
  GaugeStartOutcome start = gauge.start_update();
  check_events_registered(start.events);

  GaugeTickOutcome up = gauge.tick();
  DG_CHECK(up.incremented_xp);
  DG_CHECK(up.leveled_up);
  DG_CHECK_EQ(up.old_level, 1);
  DG_CHECK_EQ(up.new_level, 2);
  DG_CHECK(up.played_levelup_animation);
  DG_CHECK_NEAR(up.levelup_animation_seconds, 0.5, 1e-12);
  DG_CHECK(up.played_levelup_se);
  DG_CHECK(up.played_levelcountup_se);
  DG_CHECK(has_rule(up.events, "g02.gauge.levelup"));
  check_events_registered(up.events);
  GaugeTextState s = gauge.state();
  DG_CHECK_EQ(s.current_xp, 30);
  DG_CHECK_EQ(s.current_level, 2);
  DG_CHECK_EQ(s.next_xp, 33);
  DG_CHECK_EQ(s.within_xp, 0);
  DG_CHECK_EQ(s.display_xp, 0);
  DG_CHECK_NEAR(s.progress, 0.0, 1e-12);

  GaugeTickOutcome finish = gauge.tick();
  DG_CHECK(finish.finished_update);
  DG_CHECK(!finish.leveled_up);
  DG_CHECK(has_rule(finish.events, "g02.gauge.finish"));

  // Reaching level 20 (cumulative 1372) is the last allowed level-up.
  GrowthGauge top(catalog, Difficulty::Normal, 1371, 19, ScoringHooks{});
  top.set_target_progress(1372, 20);
  top.start_update();
  GaugeTickOutcome to_top = top.tick();
  DG_CHECK(to_top.incremented_xp);
  DG_CHECK(to_top.leveled_up);
  DG_CHECK_EQ(to_top.old_level, 19);
  DG_CHECK_EQ(to_top.new_level, 20);
  s = top.state();
  DG_CHECK_EQ(s.current_level, 20);
  DG_CHECK_EQ(s.current_xp, 1372);
  DG_CHECK_EQ(s.next_xp, 125);
  DG_CHECK_EQ(s.within_xp, 125);
  DG_CHECK_EQ(s.display_xp, 125);
  DG_CHECK_NEAR(s.progress, 1.0, 1e-12);
  GaugeTickOutcome top_finish = top.tick();
  DG_CHECK(top_finish.finished_update);
  DG_CHECK(!top_finish.leveled_up);
  DG_CHECK_EQ(top.state().current_level, 20);

  // Hooked MaxPlayerLevel guard blocks the level-up.
  ScoringHooks cap_hooks;
  cap_hooks.max_player_level = [](const ScoringCatalog&, Difficulty) { return 1; };
  GrowthGauge capped(catalog, Difficulty::Normal, 29, 1, cap_hooks);
  capped.set_target_progress(30, 2);
  capped.start_update();
  GaugeTickOutcome blocked = capped.tick();
  DG_CHECK(blocked.incremented_xp);
  DG_CHECK(!blocked.leveled_up);
  DG_CHECK_EQ(capped.state().current_level, 1);
  DG_CHECK_EQ(capped.state().current_xp, 30);

  // SetXPTableDifficulty swaps the cumulative table (Hard level-2 delta 33).
  GrowthGauge switched(catalog, Difficulty::Normal, 0, 1, ScoringHooks{});
  DG_CHECK_EQ(switched.state().next_xp, 30);
  switched.set_xp_table_difficulty(Difficulty::Hard, ScoringHooks{});
  DG_CHECK(switched.difficulty() == Difficulty::Hard);
  DG_CHECK_EQ(switched.state().next_xp, 33);
  DG_CHECK_EQ(switched.need_total_xp().back(), 1934);

  // Hooked XP table is used by the gauge and clears the H1 hypothesis flag.
  ScoringHooks table_hooks;
  table_hooks.cumulative_xp_table = [](Difficulty) { return std::vector<int>{0, 5, 12}; };
  table_hooks.max_player_level = [](const ScoringCatalog&, Difficulty) { return 3; };
  GrowthGauge custom(catalog, Difficulty::Normal, 0, 1, table_hooks);
  DG_CHECK(!custom.cumulative_table_hypothesis());
  DG_CHECK_EQ(custom.max_level(), 3);
  DG_CHECK_EQ(custom.state().next_xp, 5);
  custom.set_xp_table_difficulty(Difficulty::Normal, table_hooks);
  DG_CHECK(!custom.cumulative_table_hypothesis());
  DG_CHECK_EQ(custom.state().next_xp, 5);
}

DG_TEST(gauge_skip_to_end_behaviour) {
  const ScoringCatalog& catalog = default_catalog();
  GrowthGauge gauge(catalog, Difficulty::Normal, 0, 1, ScoringHooks{});
  gauge.set_target_progress(63, 3);
  gauge.start_update();
  GaugeTickOutcome skip = gauge.skip_to_end();
  DG_CHECK(skip.leveled_up);
  DG_CHECK_EQ(skip.old_level, 1);
  DG_CHECK_EQ(skip.new_level, 3);
  DG_CHECK(skip.played_levelup_animation);
  DG_CHECK_NEAR(skip.levelup_animation_seconds, 0.5, 1e-12);
  DG_CHECK(skip.played_levelup_se);
  DG_CHECK(skip.played_levelcountup_se);
  DG_CHECK(!skip.finished_update);
  DG_CHECK(has_rule(skip.events, "g02.gauge.skip"));
  DG_CHECK(has_rule(skip.events, "g02.gauge.levelup"));
  check_events_registered(skip.events);
  GaugeTextState s = gauge.state();
  DG_CHECK_EQ(s.current_level, 3);
  DG_CHECK_EQ(s.current_xp, 63);
  DG_CHECK_EQ(s.next_xp, 37);
  DG_CHECK_EQ(s.within_xp, 0);
  DG_CHECK_EQ(s.display_xp, 0);
  DG_CHECK(s.timer_active);
  DG_CHECK(s.loop_se_active);

  GaugeTickOutcome finish = gauge.tick();
  DG_CHECK(finish.timer_was_active);
  DG_CHECK(!finish.incremented_xp);
  DG_CHECK(finish.finished_update);
  DG_CHECK(finish.cleared_timer);
  DG_CHECK(finish.stopped_loop_se);
  DG_CHECK(finish.played_stop_se);
  DG_CHECK(!finish.leveled_up);
  DG_CHECK_EQ(gauge.state().current_level, 3);
  DG_CHECK_EQ(gauge.state().current_xp, 63);
  DG_CHECK(!gauge.state().timer_active);
  DG_CHECK(!gauge.state().loop_se_active);
  check_events_registered(finish.events);

  // Skipping without any level change emits no OnLevelUp event but still
  // plays both SEs (confirmed SkipToEnd bytecode).
  GrowthGauge flat(catalog, Difficulty::Normal, 10, 1, ScoringHooks{});
  flat.set_target_progress(20, 1);
  flat.start_update();
  GaugeTickOutcome flat_skip = flat.skip_to_end();
  DG_CHECK(!flat_skip.leveled_up);
  DG_CHECK(flat_skip.played_levelup_se);
  DG_CHECK(flat_skip.played_levelcountup_se);
  DG_CHECK(!has_rule(flat_skip.events, "g02.gauge.levelup"));
  DG_CHECK_EQ(flat.state().current_xp, 20);
  DG_CHECK_EQ(flat.state().current_level, 1);
}

DG_TEST(growth_status_up_and_display_names) {
  StatusUpUpdate equal = evaluate_status_up_update(3, 3);
  DG_CHECK(equal.equal);
  DG_CHECK(!equal.arrow_visible);
  DG_CHECK(!equal.new_visible);
  DG_CHECK(equal.skip_stat_up_se);
  DG_CHECK(equal.play_fade_in);
  DG_CHECK(has_rule(equal.events, "g02.growth.status_up"));
  DG_CHECK(has_type(equal.events, EventType::StatusUpEqual));
  check_events_registered(equal.events);

  StatusUpUpdate changed = evaluate_status_up_update(3, 5);
  DG_CHECK(!changed.equal);
  DG_CHECK(changed.arrow_visible);
  DG_CHECK(changed.new_visible);
  DG_CHECK(!changed.skip_stat_up_se);
  DG_CHECK(changed.play_fade_in);
  DG_CHECK(has_rule(changed.events, "g02.growth.status_up"));
  DG_CHECK(has_type(changed.events, EventType::StatusUpChanged));
  check_events_registered(changed.events);

  GrowthStatusList list;
  StatusUpUpdate first = list.add_or_update("Max Intoxication", 0, 15);
  DG_CHECK(!first.equal);
  DG_CHECK(first.arrow_visible && first.new_visible);
  DG_CHECK_EQ(list.items().size(), static_cast<std::size_t>(1));
  DG_CHECK(has_rule(first.events, "g02.growth.status_item"));
  check_events_registered(first.events);

  StatusUpUpdate second = list.add_or_update("Max Intoxication", 15, 16);
  DG_CHECK(!second.equal);
  DG_CHECK_EQ(list.items().size(), static_cast<std::size_t>(1));
  const StatusUpItem* existing = list.find("Max Intoxication");
  DG_CHECK(existing != nullptr);
  if (existing != nullptr) {
    DG_CHECK_EQ(existing->old_value, 15);
    DG_CHECK_EQ(existing->new_value, 16);
    DG_CHECK(existing->arrow_visible);
    DG_CHECK(existing->new_visible);
  }

  StatusUpUpdate third = list.add_or_update("Max Hand Size", 2, 3);
  DG_CHECK(!third.equal);
  DG_CHECK_EQ(list.items().size(), static_cast<std::size_t>(2));

  StatusUpUpdate same = list.add_or_update("Max Hand Size", 3, 3);
  DG_CHECK(same.equal);
  DG_CHECK(same.skip_stat_up_se);
  DG_CHECK(same.play_fade_in);
  DG_CHECK_EQ(list.items().size(), static_cast<std::size_t>(2));
  const StatusUpItem* hand = list.find("Max Hand Size");
  DG_CHECK(hand != nullptr);
  if (hand != nullptr) {
    DG_CHECK_EQ(hand->old_value, 3);
    DG_CHECK_EQ(hand->new_value, 3);
    DG_CHECK(!hand->arrow_visible);
    DG_CHECK(!hand->new_visible);
  }
  DG_CHECK(list.find("Missing") == nullptr);

  DG_CHECK_EQ(display_growth_name_key("BCS_RewardEffect_AddPlayerLimit"),
              "SYS_05BTN_MNU_020");
  DG_CHECK_EQ(display_growth_name_key("BCS_RewardEffect_AddInitialActiveTrickCount"),
              "SYS_05BTN_MNU_022");
  DG_CHECK_EQ(display_growth_name_key("BCS_RewardEffect_Other"), "BCS_RewardEffect_Other");
  DG_CHECK_EQ(display_growth_name("BCS_RewardEffect_AddPlayerLimit"), "Max Intoxication");
  DG_CHECK_EQ(display_growth_name("BCS_RewardEffect_AddInitialActiveTrickCount"),
              "Starting Hand Size");
  DG_CHECK_EQ(display_growth_name("BCS_RewardEffect_Other"), "BCS_RewardEffect_Other");
}

DG_TEST(growth_choice_dialog_layout_and_plan) {
  const ScoringCatalog& catalog = default_catalog();
  ChoiceDialogModel base = build_choice_dialog(catalog);
  DG_CHECK_EQ(base.left_text_key, "SYS_05BTN_END_000");
  DG_CHECK_EQ(base.left_text_en, "Title Screen");
  DG_CHECK_EQ(base.right_text_key, "SYS_05BTN_TTL_000");
  DG_CHECK_EQ(base.right_text_en, "New Game");
  // p07 U16: WB_GameOver sets WB_Choise UseMoney=false and resolves the retry
  // label natively (empty override -> default key).
  DG_CHECK(!base.use_money);
  DG_CHECK(!base.hide_retry_button);
  DG_CHECK(base.retry_text_resolved);
  DG_CHECK_EQ(base.events.size(), static_cast<std::size_t>(1));
  DG_CHECK(has_rule(base.events, "g02.growth.choice"));
  check_events_registered(base.events);

  ChoiceDialogModel override_model =
      build_choice_dialog(catalog, "SYS_05BTN_END_020", ScoringHooks{});
  DG_CHECK_EQ(override_model.right_text_key, "SYS_05BTN_END_020");
  DG_CHECK_EQ(override_model.right_text_en, "Continue");
  DG_CHECK(override_model.retry_text_resolved);
  DG_CHECK(has_rule(override_model.events, "g02.growth.retry_text"));
  check_events_registered(override_model.events);

  ChoiceDialogModel hidden =
      build_choice_dialog(catalog, "SYS_05BTN_END_020", ScoringHooks{}, true);
  DG_CHECK(hidden.hide_retry_button);
  DG_CHECK(hidden.retry_text_resolved);
  DG_CHECK(hidden.right_text_key.empty());
  DG_CHECK(hidden.right_text_en.empty());
  DG_CHECK(has_rule(hidden.events, "g02.growth.retry_text"));
  check_events_registered(hidden.events);

  ChoiceDialogModel missing = build_choice_dialog(catalog, "SYS_UNKNOWN_KEY");
  DG_CHECK_EQ(missing.right_text_key, "SYS_UNKNOWN_KEY");
  DG_CHECK_EQ(missing.right_text_en, "SYS_UNKNOWN_KEY");

  bool hook_called = false;
  ScoringHooks hooks;
  hooks.resolve_retry_text = [&hook_called](std::string_view override_key,
                                            std::string_view default_key) -> std::string_view {
    hook_called = true;
    if (override_key == "SYS_05BTN_END_020") {
      return "SYS_05BTN_END_020";
    }
    return default_key;
  };
  ChoiceDialogModel resolved = build_choice_dialog(catalog, "SYS_05BTN_END_020", hooks);
  DG_CHECK(hook_called);
  DG_CHECK(resolved.retry_text_resolved);
  DG_CHECK_EQ(resolved.right_text_key, "SYS_05BTN_END_020");
  DG_CHECK_EQ(resolved.right_text_en, "Continue");

  ResultScreenLayout standard = result_screen_layout(false);
  DG_CHECK(standard.b_play_fade_in);
  DG_CHECK(!standard.challenge_choice_only);
  DG_CHECK(!standard.growth_controls_hidden);
  DG_CHECK(standard.skip_button_available);
  DG_CHECK(standard.skip_growth_calls_gauge_skip_to_end);
  DG_CHECK_NEAR(standard.init_delay_seconds, 0.2, 1e-12);
  DG_CHECK_NEAR(standard.fade_out_choice_seconds, 0.5, 1e-12);
  DG_CHECK_NEAR(standard.fade_out_delay_seconds, 0.6, 1e-12);
  DG_CHECK_EQ(standard.retry_map, "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame");
  DG_CHECK_EQ(standard.title_map, "/Game/Bacchus/Maps/Boot.Boot");
  DG_CHECK_EQ(standard.title_option, "From=Menu?");
  DG_CHECK_EQ(standard.gauge_label_key, "SYS_05BTN_MNU_015");

  ResultScreenLayout challenge = result_screen_layout(true);
  DG_CHECK(challenge.b_play_fade_in);
  DG_CHECK(challenge.challenge_choice_only);
  DG_CHECK(challenge.growth_controls_hidden);
  DG_CHECK(!challenge.skip_button_available);
  DG_CHECK(challenge.skip_growth_calls_gauge_skip_to_end);

  const GrowthScreenPlan& plan = growth_screen_plan();
  DG_CHECK(plan.init_gauge);
  DG_CHECK(plan.populate_level_params);
  DG_CHECK(plan.call_add_battle_xp);
  DG_CHECK(plan.start_gauge_update);
  DG_CHECK(plan.bind_finish_and_levelup);
  DG_CHECK(plan.async_save_data);
  DG_CHECK(plan.skip_button_reset);
  DG_CHECK(plan.show_choice_on_finish);
  DG_CHECK(plan.is_level_up_only_native);
}

DG_TEST(endings_table_follow_up_and_layouts) {
  const ScoringCatalog& catalog = default_catalog();
  DG_CHECK_EQ(catalog.endings.size(), static_cast<std::size_t>(11));
  DG_CHECK(catalog.find_ending(0) == nullptr);
  DG_CHECK(catalog.find_ending(12) == nullptr);

  const EndingDef* e1 = catalog.find_ending(1);
  DG_CHECK(e1 != nullptr);
  if (e1 != nullptr) {
    DG_CHECK_EQ(e1->script, "CS_Battle_GameOver");
    DG_CHECK_EQ(e1->name_key, "END_000");
    DG_CHECK_EQ(e1->name_en, "PERDITION");
    DG_CHECK_EQ(e1->heading_key, "END_HEADING_BAD");
    DG_CHECK_EQ(e1->heading_en, "BAD END");
    DG_CHECK_NEAR(e1->fade_seconds, 0.30000001192092896, 1e-12);
    DG_CHECK(e1->layout == EndingLayout::Normal);
    DG_CHECK(!e1->has_zoom);
    DG_CHECK(e1->follow_up == GrowthFollowUp::None);
    DG_CHECK(e1->retry_text_key.empty());
    DG_CHECK(!e1->is_challenge_ending);
  }
  const EndingDef* e2 = catalog.find_ending(2);
  DG_CHECK(e2 != nullptr);
  if (e2 != nullptr) {
    DG_CHECK_EQ(e2->script, "CS_EVENT_100_00");
    DG_CHECK_EQ(e2->name_en, "LUSSURIA");
    DG_CHECK(e2->follow_up == GrowthFollowUp::ShowGrowthScreen);
    DG_CHECK_EQ(e2->retry_text_key, "SYS_05BTN_END_020");
  }
  const EndingDef* e9 = catalog.find_ending(9);
  DG_CHECK(e9 != nullptr);
  if (e9 != nullptr) {
    DG_CHECK_EQ(e9->script, "CS_EVENT_END09_00");
    DG_CHECK_EQ(e9->name_en, "GODDESS REGAINED");
    DG_CHECK_EQ(e9->heading_en, "TRUE END");
    DG_CHECK(e9->follow_up == GrowthFollowUp::ShowGrowthScreen);
    DG_CHECK_EQ(e9->retry_text_key, "SYS_05BTN_END_020");
  }
  const EndingDef* e10 = catalog.find_ending(10);
  DG_CHECK(e10 != nullptr);
  if (e10 != nullptr) {
    DG_CHECK_EQ(e10->script, "CS_EVENT_END10_00");
    DG_CHECK_EQ(e10->name_en, "PARADISE LOST");
    DG_CHECK(e10->layout == EndingLayout::Full);
    DG_CHECK(e10->has_zoom);
    DG_CHECK_NEAR(e10->zoom, 1.5499999523162842, 1e-6);
    DG_CHECK_NEAR(e10->focus_x, 0.4580000042915344, 1e-6);
    DG_CHECK_NEAR(e10->focus_y, 0.42500001192092896, 1e-6);
    DG_CHECK(e10->follow_up == GrowthFollowUp::ShowGrowthScreenLeftOnly);
    DG_CHECK(e10->retry_text_key.empty());
  }
  const EndingDef* e11 = catalog.find_ending(11);
  DG_CHECK(e11 != nullptr);
  if (e11 != nullptr) {
    DG_CHECK_EQ(e11->script, "CS_EVENT_CHALLENGE_100_00");
    DG_CHECK_EQ(e11->name_en, "A TOAST TO HELL");
    DG_CHECK(e11->layout == EndingLayout::Full);
    DG_CHECK(!e11->has_zoom);
    DG_CHECK_NEAR(e11->fade_seconds, 0.0, 1e-12);
    DG_CHECK(e11->follow_up == GrowthFollowUp::ShowGrowthScreenLeftOnly);
    DG_CHECK(e11->is_challenge_ending);
  }

  for (int id = 1; id <= 11; ++id) {
    EndingPresentation p = resolve_ending_presentation(catalog, id);
    DG_CHECK(p.ending != nullptr);
    if (p.ending == nullptr) {
      continue;
    }
    DG_CHECK_EQ(p.ending->ending_id, id);
    check_events_registered(p.events);
    if (id == 1) {
      DG_CHECK(!p.show_growth_screen);
      DG_CHECK(!p.growth_left_only);
      DG_CHECK(p.growth_command_none);
      DG_CHECK(p.growth_retry_text_key.empty());
      DG_CHECK(has_rule(p.events, "g02.ending.table"));
    } else if (id <= 9) {
      DG_CHECK(p.show_growth_screen);
      DG_CHECK(!p.growth_left_only);
      DG_CHECK(!p.growth_command_none);
      DG_CHECK_EQ(p.growth_retry_text_key, "SYS_05BTN_END_020");
      DG_CHECK(has_rule(p.events, "g02.ending.follow_up"));
    } else {
      DG_CHECK(p.show_growth_screen);
      DG_CHECK(p.growth_left_only);
      DG_CHECK(!p.growth_command_none);
      DG_CHECK(p.growth_retry_text_key.empty());
      DG_CHECK(has_rule(p.events, "g02.ending.follow_up"));
    }
  }

  EndingPresentation unknown = resolve_ending_presentation(catalog, 99);
  DG_CHECK(unknown.ending == nullptr);
  DG_CHECK(!unknown.show_growth_screen);
  DG_CHECK(unknown.growth_command_none);
  DG_CHECK(has_rule(unknown.events, "g02.ending.table"));
}

DG_TEST(coin_step_plan_and_animator) {
  DG_CHECK_EQ(coin_change_step(0, 0), 1);
  DG_CHECK_EQ(coin_change_step(0, 1), 1);
  DG_CHECK_EQ(coin_change_step(0, 25), 1);
  DG_CHECK_EQ(coin_change_step(0, 26), 2);
  DG_CHECK_EQ(coin_change_step(0, 50), 2);
  DG_CHECK_EQ(coin_change_step(0, 51), 3);
  DG_CHECK_EQ(coin_change_step(100, 0), 4);
  DG_CHECK_EQ(coin_change_step(100, 101), 1);
  DG_CHECK_EQ(coin_change_step(100, 100), 1);

  DG_CHECK_EQ(coin_tick_reference(0, 10, 3), 3);
  DG_CHECK_EQ(coin_tick_reference(0, 10, 4), 4);
  DG_CHECK_EQ(coin_tick_reference(0, 10, 0), 1);
  DG_CHECK_EQ(coin_tick_reference(10, 0, 3), 7);
  DG_CHECK_EQ(coin_tick_reference(10, 0, 30), 0);
  DG_CHECK_EQ(coin_tick_reference(10, 10, 5), 10);
  DG_CHECK_EQ(coin_tick_reference(5, 10, 3), 8);

  DG_CHECK_EQ(reference_signed_number_text(0), "+0");
  DG_CHECK_EQ(reference_signed_number_text(5), "+5");
  DG_CHECK_EQ(reference_signed_number_text(-5), "-5");

  CoinChangePlan lose = plan_coin_change(100, 50, true);
  DG_CHECK(lose.is_lose);
  DG_CHECK_EQ(lose.step, 2);
  DG_CHECK(lose.widget_visible);
  DG_CHECK(!lose.plays_gain_coins_se);
  DG_CHECK(lose.plays_lose_coins_se);
  DG_CHECK_EQ(lose.selected_se_name, "LoseCoins");
  DG_CHECK(lose.play_show_change_value);
  DG_CHECK_NEAR(lose.timer_interval_seconds, 0.02, 1e-12);
  DG_CHECK_EQ(lose.label_diff, -50);
  DG_CHECK_EQ(lose.change_label, "-50");
  DG_CHECK(has_rule(lose.events, "g02.coin.update"));
  DG_CHECK(has_rule(lose.events, "g02.number_format"));
  check_events_registered(lose.events);

  CoinChangePlan gain = plan_coin_change(50, 60, true);
  DG_CHECK(!gain.is_lose);
  DG_CHECK_EQ(gain.step, 1);
  DG_CHECK(gain.plays_gain_coins_se);
  DG_CHECK(!gain.plays_lose_coins_se);
  DG_CHECK_EQ(gain.selected_se_name, "GainCoins");
  DG_CHECK_EQ(gain.label_diff, 10);
  DG_CHECK_EQ(gain.change_label, "+10");

  CoinChangePlan zero = plan_coin_change(50, 50, true);
  DG_CHECK(!zero.is_lose);
  DG_CHECK(zero.plays_gain_coins_se);
  DG_CHECK_EQ(zero.selected_se_name, "GainCoins");
  DG_CHECK_EQ(zero.label_diff, 0);
  DG_CHECK_EQ(zero.change_label, "+0");  // recovered MakeSignedNumberText

  CoinChangePlan hidden = plan_coin_change(50, 60, false);
  DG_CHECK(hidden.widget_visible == false);
  DG_CHECK(!hidden.plays_gain_coins_se);
  DG_CHECK(!hidden.plays_lose_coins_se);
  DG_CHECK(!hidden.play_show_change_value);
  DG_CHECK(hidden.change_label.empty());
  DG_CHECK_EQ(hidden.events.size(), static_cast<std::size_t>(1));
  DG_CHECK(has_rule(hidden.events, "g02.coin.update"));

  ScoringHooks format_hooks;
  format_hooks.format_signed_number = [](int value) {
    return std::string("signed:") + std::to_string(value);
  };
  CoinChangePlan formatted = plan_coin_change(10, 13, true, format_hooks);
  DG_CHECK_EQ(formatted.change_label, "signed:3");

  CoinAnimator animator(100, true, false);
  CoinChangePlan begin = animator.begin_change(90);
  DG_CHECK(begin.is_lose);
  DG_CHECK_EQ(begin.step, 1);
  DG_CHECK_EQ(animator.current_coin(), 100);
  DG_CHECK_EQ(animator.goal_coin(), 90);
  DG_CHECK_EQ(animator.step(), 1);
  DG_CHECK(animator.timer_active());
  DG_CHECK(animator.visible());

  CoinTickOutcome tick1 = animator.tick();
  DG_CHECK_EQ(tick1.current, 99);
  DG_CHECK_EQ(tick1.goal, 90);
  DG_CHECK(tick1.plays_update_animation);
  DG_CHECK(!tick1.finished);
  DG_CHECK(!tick1.timer_cleared);
  DG_CHECK(tick1.end_replays_in_pingpong);
  DG_CHECK_NEAR(tick1.end_playback_speed, 2.0, 1e-12);
  DG_CHECK(!tick1.end_uses_out_animation);
  DG_CHECK(has_rule(tick1.events, "g02.coin.tick"));
  check_events_registered(tick1.events);
  DG_CHECK(animator.timer_active());

  CoinTickOutcome last = tick1;
  for (int i = 0; i < 9; ++i) {
    last = animator.tick();
  }
  DG_CHECK_EQ(last.current, 90);
  DG_CHECK(last.finished);
  DG_CHECK(last.timer_cleared);
  DG_CHECK(!last.calls_end);
  DG_CHECK(!last.wait_end_count_timer);
  DG_CHECK(last.end_replays_in_pingpong);
  DG_CHECK_NEAR(last.end_playback_speed, 2.0, 1e-12);
  DG_CHECK(!last.end_uses_out_animation);
  DG_CHECK(has_rule(last.events, "g02.coin.end"));
  check_events_registered(last.events);
  DG_CHECK(!animator.timer_active());
  DG_CHECK_EQ(animator.current_coin(), 90);

  // Disabled timer after completion: tick is inert.
  CoinTickOutcome inert = animator.tick();
  DG_CHECK(!inert.plays_update_animation);
  DG_CHECK(inert.finished);
  DG_CHECK(inert.events.empty());

  // Wait-end timer variation calls End() on reaching the goal.
  CoinAnimator waiter(0, false, true);
  CoinChangePlan waiter_plan = waiter.begin_change(5);
  DG_CHECK(waiter_plan.change_label.empty());
  DG_CHECK_EQ(waiter_plan.step, 1);
  CoinTickOutcome waiter_last = waiter.tick();
  for (int i = 0; i < 4; ++i) {
    waiter_last = waiter.tick();
  }
  DG_CHECK(waiter_last.finished);
  DG_CHECK(waiter_last.calls_end);
  DG_CHECK(waiter_last.wait_end_count_timer);
  DG_CHECK_EQ(waiter_last.current, 5);
  DG_CHECK(has_rule(waiter_last.events, "g02.coin.end"));
  check_events_registered(waiter_last.events);

  // Hook overrides the tick movement and receives the reference value.
  bool tick_hook_called = false;
  ScoringHooks tick_hooks;
  tick_hooks.coin_tick = [&tick_hook_called](int current, int goal, int step,
                                             int reference) {
    tick_hook_called = (current == 20 && goal == 10 && step == 1 && reference == 19);
    return reference - 1;
  };
  CoinAnimator hooked(20, true, false);
  hooked.begin_change(10, tick_hooks);
  CoinTickOutcome hooked_tick = hooked.tick(tick_hooks);
  DG_CHECK(tick_hook_called);
  DG_CHECK_EQ(hooked_tick.current, 18);
  DG_CHECK(!hooked_tick.finished);

  CoinAnimator ended(10, true, false);
  ended.begin_change(15);
  ended.end();
  DG_CHECK(!ended.timer_active());
  CoinTickOutcome after_end = ended.tick();
  DG_CHECK(!after_end.plays_update_animation);
  DG_CHECK(!after_end.finished);
  DG_CHECK_EQ(ended.current_coin(), 10);
}

DG_TEST(victory_coin_reward_and_battle_flow) {
  VictoryCoinInput input;
  input.alcohol_score = 42;
  input.game_level_index = 2;
  input.player_level = 5;
  input.overkill_excess = 12;
  input.difficulty = Difficulty::Hard;

  // Recovered p07 U08/U11: fallback level multiplier 2, overkill excess
  // 42-30=12 >= margin 10 adds 5*12: 2*42 + 60 = 144.
  VictoryCoinReward unresolved = evaluate_victory_coin_reward(input);
  DG_CHECK(unresolved.resolved);
  DG_CHECK_EQ(unresolved.coins_before_multipliers, 144);
  DG_CHECK_EQ(unresolved.coins, 144);
  DG_CHECK(!unresolved.multipliers_applied);
  DG_CHECK(unresolved.unresolved_id.empty());
  DG_CHECK(has_rule(unresolved.events, "g02.coin.victory_reward"));
  check_events_registered(unresolved.events);
  if (!unresolved.events.empty()) {
    DG_CHECK(unresolved.events[0].confidence == Confidence::Confirmed);
  }

  ScoringHooks coin_hooks;
  coin_hooks.victory_coin_reward = [](const VictoryCoinInput& in) -> std::optional<int> {
    return in.alcohol_score + in.overkill_excess;
  };
  VictoryCoinInput doubled = input;
  doubled.fam_rule_coin_multiplier = 2;
  doubled.has_miser_soul = true;
  VictoryCoinReward boosted = evaluate_victory_coin_reward(doubled, coin_hooks);
  DG_CHECK(boosted.resolved);
  DG_CHECK_EQ(boosted.coins_before_multipliers, 54);
  DG_CHECK_EQ(boosted.coins, 54 * 2 * 2);
  DG_CHECK(boosted.multipliers_applied);
  DG_CHECK(has_rule(boosted.events, "g02.coin.victory_reward"));
  DG_CHECK(has_rule(boosted.events, "g02.coin.multipliers"));
  check_events_registered(boosted.events);

  VictoryCoinReward plain = evaluate_victory_coin_reward(input, coin_hooks);
  DG_CHECK(plain.resolved);
  DG_CHECK_EQ(plain.coins, 54);
  DG_CHECK(!plain.multipliers_applied);
  DG_CHECK_EQ(plain.events.size(), static_cast<std::size_t>(1));

  ScoringHooks null_hooks;
  null_hooks.victory_coin_reward = [](const VictoryCoinInput&) -> std::optional<int> {
    return std::nullopt;
  };
  VictoryCoinReward null_reward = evaluate_victory_coin_reward(input, null_hooks);
  DG_CHECK(!null_reward.resolved);
  DG_CHECK_EQ(null_reward.coins, 0);

  ScoringHooks apply_hooks;
  apply_hooks.victory_coin_reward = [](const VictoryCoinInput&) -> std::optional<int> {
    return 20;
  };
  apply_hooks.apply_coin_multipliers = [](int base, const VictoryCoinInput&) { return base * 3; };
  VictoryCoinReward custom_mult = evaluate_victory_coin_reward(input, apply_hooks);
  DG_CHECK(custom_mult.resolved);
  DG_CHECK_EQ(custom_mult.coins_before_multipliers, 20);
  DG_CHECK_EQ(custom_mult.coins, 60);
  DG_CHECK(custom_mult.multipliers_applied);

  VictoryCoinInput triple = input;
  triple.fam_rule_coin_multiplier = 3;
  VictoryCoinReward tripled = evaluate_victory_coin_reward(triple, coin_hooks);
  DG_CHECK_EQ(tripled.coins, 54 * 3);

  BattleCoinFlowPlan rabbit = plan_battle_coin_flow("CS_Search_Rabbit");
  DG_CHECK(rabbit.known_script);
  DG_CHECK(rabbit.direct_script_coin_amount);
  DG_CHECK_EQ(rabbit.direct_coin_amount, 50);
  DG_CHECK(!rabbit.coin_award_unresolved);
  DG_CHECK(!rabbit.runs_add_coin_battle_win);
  DG_CHECK(has_rule(rabbit.events, "g02.coin.battle_flow"));
  check_events_registered(rabbit.events);

  BattleCoinFlowPlan win = plan_battle_coin_flow("CS_Battle_Win");
  DG_CHECK(win.known_script);
  DG_CHECK(win.runs_add_coin_battle_win);
  DG_CHECK(win.runs_hide_coin_ui);
  DG_CHECK_EQ(win.hide_coin_ui_count, 1);
  // CS_Battle_Win: HideCoinUI @53 runs BEFORE HideOverkillBonus @54.
  DG_CHECK_EQ(win.hide_coin_ui_after_overkill_count, 0);
  DG_CHECK(win.runs_show_overkill_bonus);
  // ShowOverkillBonus is nested behind the decoded FamOverkill If; the
  // top-level HideOverkillBonus command (authentic export 54) is separate.
  DG_CHECK(win.runs_hide_overkill_bonus);
  DG_CHECK(win.runs_show_level_up);
  DG_CHECK(win.runs_start_search_mode);
  DG_CHECK(win.start_search_mode_win);
  DG_CHECK(win.coin_award_unresolved);
  DG_CHECK(!win.direct_script_coin_amount);
  // CS_Battle_Win AddCoinBattleWin is root-level @26 (outside the
  // FamOverkill If_9 branch), so it runs even without overkill.
  DG_CHECK(!win.add_coin_battle_win_requires_overkill);
  DG_CHECK(battle_coin_flow_runs_add_coin(win, 0));

  BattleCoinFlowPlan draw = plan_battle_coin_flow("CS_Battle_Draw");
  DG_CHECK(draw.known_script);
  DG_CHECK(draw.runs_add_coin_battle_win);
  DG_CHECK(draw.runs_hide_coin_ui);
  DG_CHECK_EQ(draw.hide_coin_ui_count, 1);
  // CS_Battle_Draw has no HideOverkillBonus; its single HideCoinUI @30
  // precedes RestartMainGame @45.
  DG_CHECK_EQ(draw.hide_coin_ui_after_overkill_count, 0);
  DG_CHECK(draw.runs_restart_main_game);
  DG_CHECK(!draw.runs_show_overkill_bonus);
  DG_CHECK(!draw.runs_hide_overkill_bonus);
  DG_CHECK(draw.coin_award_unresolved);
  DG_CHECK(!draw.add_coin_battle_win_requires_overkill);
  DG_CHECK(battle_coin_flow_runs_add_coin(draw, 0));

  BattleCoinFlowPlan lose = plan_battle_coin_flow("CS_Battle_Lose");
  DG_CHECK(lose.known_script);
  DG_CHECK(lose.runs_start_search_mode);
  DG_CHECK(!lose.start_search_mode_win);
  DG_CHECK(!lose.runs_add_coin_battle_win);
  DG_CHECK(!lose.coin_award_unresolved);

  BattleCoinFlowPlan event010 = plan_battle_coin_flow("CS_EVENT_010_00");
  DG_CHECK(event010.known_script);
  DG_CHECK(event010.runs_add_coin_battle_win);
  DG_CHECK(event010.runs_hide_coin_ui);
  // CS_EVENT_010_00 executes HideCoinUI twice: export 35 @exec index 20
  // (after AddCoinBattleWin @8) and export 36 @exec index 41 (after
  // HideOverkillBonus @21, before ShowLevelUp @44).
  DG_CHECK_EQ(event010.hide_coin_ui_count, 2);
  // The second HideCoinUI (export 36 @41) runs AFTER HideOverkillBonus @21
  // and before ShowLevelUp @44; the first (@20) runs before HideOverkillBonus.
  DG_CHECK_EQ(event010.hide_coin_ui_after_overkill_count, 1);
  DG_CHECK(event010.runs_show_overkill_bonus);
  // CS_EVENT_010_00 export order has HideOverkillBonus at index 21.
  DG_CHECK(event010.runs_hide_overkill_bonus);
  DG_CHECK(event010.runs_show_level_up);
  DG_CHECK(event010.runs_start_search_mode);
  DG_CHECK(event010.start_search_mode_win);
  DG_CHECK(event010.coin_award_unresolved);
  // CS_EVENT_010_00 AddCoinBattleWin is root-level @8 (outside If_1).
  DG_CHECK(!event010.add_coin_battle_win_requires_overkill);
  DG_CHECK(battle_coin_flow_runs_add_coin(event010, 0));

  BattleCoinFlowPlan event110 = plan_battle_coin_flow("CS_EVENT_110_00");
  DG_CHECK(event110.known_script);
  DG_CHECK(event110.runs_add_coin_battle_win);
  DG_CHECK(event110.runs_show_overkill_bonus);
  // CS_EVENT_110_00 decoded order has ShowOverkillBonus_0 but no
  // HideOverkillBonus export, so the hide flag must stay false.
  DG_CHECK(!event110.runs_hide_overkill_bonus);
  DG_CHECK(event110.coin_award_unresolved);
  // If_1 FamOverkill @7 -> Jump_0 Label_2 includes ShowOverkillBonus @39 and
  // AddCoinBattleWin @40; the false path Jump_1 @22 -> Label_3 @48 skips both.
  DG_CHECK(event110.add_coin_battle_win_requires_overkill);
  DG_CHECK(!battle_coin_flow_runs_add_coin(event110, 0));
  DG_CHECK(battle_coin_flow_runs_add_coin(event110, 12));

  BattleCoinFlowPlan event000 = plan_battle_coin_flow("CS_EVENT_000_00");
  DG_CHECK(event000.known_script);
  DG_CHECK(event000.runs_start_search_mode);
  DG_CHECK(!event000.runs_add_coin_battle_win);

  BattleCoinFlowPlan gold = plan_battle_coin_flow("CS_Search_GetKey_Gold");
  BattleCoinFlowPlan silver = plan_battle_coin_flow("CS_Search_GetKey_Silver");
  DG_CHECK(gold.known_script && gold.runs_hide_coin_ui && !gold.coin_award_unresolved);
  DG_CHECK(silver.known_script && silver.runs_hide_coin_ui && !silver.coin_award_unresolved);
  DG_CHECK_EQ(gold.hide_coin_ui_count, 1);
  DG_CHECK_EQ(silver.hide_coin_ui_count, 1);
  DG_CHECK_EQ(gold.hide_coin_ui_after_overkill_count, 0);
  DG_CHECK_EQ(silver.hide_coin_ui_after_overkill_count, 0);
  DG_CHECK_EQ(lose.hide_coin_ui_count, 0);
  DG_CHECK_EQ(lose.hide_coin_ui_after_overkill_count, 0);

  BattleCoinFlowPlan from_lose = plan_battle_coin_flow("CS_Search_StartFromLose");
  DG_CHECK(from_lose.known_script);
  DG_CHECK(from_lose.runs_show_level_up);
  DG_CHECK(!from_lose.coin_award_unresolved);

  BattleCoinFlowPlan unknown = plan_battle_coin_flow("CS_Unknown_Script");
  DG_CHECK(!unknown.known_script);
  DG_CHECK(!unknown.runs_add_coin_battle_win);
  DG_CHECK(unknown.coin_award_unresolved);
  DG_CHECK(has_rule(unknown.events, "g02.coin.battle_flow"));
}

DG_TEST(deck_bonus_overkill_and_board_score) {
  double mult = -1.0;
  bool known = false;
  DG_CHECK_EQ(type_bonus_text_for_count(0, &mult, &known), "0");
  DG_CHECK_NEAR(mult, 0.0, 1e-12);
  DG_CHECK(known);
  DG_CHECK_EQ(type_bonus_text_for_count(1, &mult, &known), "0");
  DG_CHECK(known);
  DG_CHECK_EQ(type_bonus_text_for_count(2, &mult, &known), "x 1.5");
  DG_CHECK_NEAR(mult, 1.5, 1e-12);
  DG_CHECK(known);
  DG_CHECK_EQ(type_bonus_text_for_count(3, &mult, &known), "x 2");
  DG_CHECK_NEAR(mult, 2.0, 1e-12);
  DG_CHECK(known);
  DG_CHECK_EQ(type_bonus_text_for_count(4, &mult, &known), "0");
  DG_CHECK(!known);
  DG_CHECK_EQ(type_bonus_text_for_count(-1), "0");

  DeckBonusInputs inputs{10, 2, 0};
  DeckBonusDisplay plain = build_deck_bonus_display(inputs);
  DG_CHECK_EQ(plain.basic_label_key, "SYS_05BTN_ING_011");
  DG_CHECK_EQ(plain.basic_label_en, "Base Score");
  DG_CHECK_EQ(plain.basic_count, 10);
  DG_CHECK_EQ(plain.basic_line, "Base Score : 10");
  DG_CHECK_EQ(plain.special_label_key, "SYS_05BTN_ING_013");
  DG_CHECK_EQ(plain.special_label_en, "House Special");
  DG_CHECK_EQ(plain.special_count, 10);
  DG_CHECK_EQ(plain.special_line, "House Special : 10");
  DG_CHECK_EQ(plain.type_label_key, "SYS_05BTN_ING_012");
  DG_CHECK_EQ(plain.type_label_en, "Type Bonus");
  DG_CHECK(plain.same_alcohol_count_valid);
  DG_CHECK_EQ(plain.type_bonus_text, "0");
  DG_CHECK_NEAR(plain.type_multiplier, 0.0, 1e-12);
  DG_CHECK(plain.type_multiplier_known);
  DG_CHECK_EQ(plain.same_alcohol_line, "Type Bonus : 0");
  DG_CHECK_EQ(plain.heading_key, "SYS_05BTN_ING_010");
  DG_CHECK_EQ(plain.heading_en, "Challenge Bonus");
  // Recovered p07 U09: Base = 10 + 5*2 = 20, no type bonus (same=0).
  DG_CHECK(plain.bonus_resolved);
  DG_CHECK_EQ(plain.bonus_result, 20);
  DG_CHECK_EQ(plain.bonus_text, "+20");
  DG_CHECK(!plain.plays_challenge_bonus_se);
  DG_CHECK(plain.plays_open_info_panel_se);
  DG_CHECK(plain.plays_fade_in);
  DG_CHECK(has_rule(plain.events, "g02.deck.base"));
  DG_CHECK(!has_rule(plain.events, "g02.deck.audio"));
  check_events_registered(plain.events);

  DeckBonusInputs three{7, 0, 3};
  DeckBonusDisplay triple = build_deck_bonus_display(three);
  DG_CHECK_EQ(triple.basic_count, 7);
  DG_CHECK_EQ(triple.basic_line, "Base Score : 7");
  DG_CHECK_EQ(triple.special_count, 0);
  DG_CHECK_EQ(triple.special_line, "House Special : 0");
  DG_CHECK_EQ(triple.type_bonus_text, "x 2");
  DG_CHECK_NEAR(triple.type_multiplier, 2.0, 1e-12);
  DG_CHECK(triple.type_multiplier_known);
  DG_CHECK_EQ(triple.same_alcohol_line, "Type Bonus : x 2");
  DG_CHECK_EQ(triple.bonus_result, 14);  // recovered same==3 -> Base+Base
  DG_CHECK_EQ(triple.bonus_text, "+14");
  DG_CHECK(triple.plays_challenge_bonus_se);
  DG_CHECK(triple.plays_open_info_panel_se);
  DG_CHECK(has_rule(triple.events, "g02.deck.base"));
  DG_CHECK(has_rule(triple.events, "g02.deck.audio"));
  check_events_registered(triple.events);

  DeckBonusInputs pair{5, 1, 2};
  DeckBonusDisplay twice = build_deck_bonus_display(pair);
  DG_CHECK_EQ(twice.special_count, 5);
  DG_CHECK_EQ(twice.type_bonus_text, "x 1.5");
  DG_CHECK_NEAR(twice.type_multiplier, 1.5, 1e-12);
  DG_CHECK_EQ(twice.bonus_result, 15);  // (5 + 5*1) * 1.5
  DG_CHECK_EQ(twice.bonus_text, "+15");
  DG_CHECK(!twice.plays_challenge_bonus_se);

  DeckBonusInputs invalid{1, 0, 4};
  DeckBonusDisplay bad = build_deck_bonus_display(invalid);
  DG_CHECK(!bad.same_alcohol_count_valid);
  DG_CHECK_EQ(bad.type_bonus_text, "0");
  DG_CHECK(!bad.type_multiplier_known);
  DG_CHECK(!bad.plays_challenge_bonus_se);

  ScoringHooks bonus_hooks;
  bonus_hooks.deck_bonus_result = [](const DeckBonusInputs& in) {
    return in.sum_alcohol * 2 + in.same_alcohol_count;
  };
  DeckBonusDisplay resolved = build_deck_bonus_display(inputs, bonus_hooks);
  DG_CHECK(resolved.bonus_resolved);
  DG_CHECK_EQ(resolved.bonus_result, 20);
  DG_CHECK_EQ(resolved.bonus_text, "+20");

  ScoringHooks bonus_format_hooks = bonus_hooks;
  bonus_format_hooks.format_signed_number = [](int value) {
    return std::string("fmt:") + std::to_string(value);
  };
  DeckBonusDisplay formatted = build_deck_bonus_display(three, bonus_format_hooks);
  DG_CHECK(formatted.bonus_resolved);
  DG_CHECK_EQ(formatted.bonus_result, 17);
  DG_CHECK_EQ(formatted.bonus_text, "fmt:17");

  OverkillEvaluation below = evaluate_overkill(23, 14);
  DG_CHECK_EQ(below.excess, 9);
  DG_CHECK_EQ(below.reference_margin, 10);
  DG_CHECK(!below.overkill);
  DG_CHECK(below.resolved);
  DG_CHECK_EQ(below.widget_text_key, "SYS_05BTN_ING_070");
  DG_CHECK(has_rule(below.events, "g02.overkill"));
  check_events_registered(below.events);

  OverkillEvaluation at = evaluate_overkill(24, 14);
  DG_CHECK_EQ(at.excess, 10);
  DG_CHECK(at.overkill);
  DG_CHECK(at.resolved);

  // Original IsFamOverkill 0x144df26b0 returns false when the live player
  // DrinkerStatus byte[+0x120] is set (0x144df273c cmp byte ptr [rdx+0x120],0
  // -> dl=1 -> 0x144df2763 test dl,dl; jne false). This is the BustBoth /
  // BustPlayer case: the player is busted even though Fam overflow >= margin.
  OverkillEvaluation busted = evaluate_overkill(24, 14, ScoringHooks{}, true);
  DG_CHECK_EQ(busted.excess, 10);
  DG_CHECK_EQ(busted.reference_margin, 10);
  DG_CHECK(!busted.overkill);
  DG_CHECK(busted.resolved);
  // Boundary vector B45 shape: Fam 20/10 (excess 10 == margin 10) with
  // player_status.byte_0x120=1 -> false; with byte_0x120=0 -> true.
  DG_CHECK(!evaluate_overkill(20, 10, ScoringHooks{}, true).overkill);
  DG_CHECK(evaluate_overkill(20, 10, ScoringHooks{}, false).overkill);
  // CalcVictoryCoinReward 0x144ded2b0 calls IsFamOverkill @0x144ded350, so a
  // busted player drops +OverkillCoinPerAlcohol(5)*excess: 2*42 = 84 instead
  // of 2*42 + 5*12 = 144.
  VictoryCoinInput busted_input;
  busted_input.alcohol_score = 42;
  busted_input.game_level_index = 2;
  busted_input.player_level = 5;
  busted_input.overkill_excess = 12;
  busted_input.difficulty = Difficulty::Hard;
  busted_input.player_busted = true;
  VictoryCoinReward busted_reward =
      evaluate_victory_coin_reward(busted_input);
  DG_CHECK(busted_reward.resolved);
  DG_CHECK_EQ(busted_reward.coins_before_multipliers, 84);
  DG_CHECK_EQ(busted_reward.coins, 84);

  bool predicate_seen = false;
  ScoringHooks overkill_hooks;
  overkill_hooks.overkill_predicate = [&predicate_seen](int intoxication, int alcohol_max,
                                                         bool reference) {
    predicate_seen = (intoxication == 24 && alcohol_max == 14 && reference);
    return false;
  };
  OverkillEvaluation overridden = evaluate_overkill(24, 14, overkill_hooks);
  DG_CHECK(predicate_seen);
  DG_CHECK(overridden.resolved);
  DG_CHECK(!overridden.overkill);

  BoardScoreCountPlan up = plan_board_score_count(10, 13);
  DG_CHECK_EQ(up.length, 3);
  DG_CHECK_EQ(up.steps.size(), static_cast<std::size_t>(3));
  if (up.steps.size() == 3) {
    DG_CHECK_EQ(up.steps[0].index, 1);
    DG_CHECK_EQ(up.steps[0].value, 11);
    DG_CHECK(up.steps[0].is_up);
    DG_CHECK_EQ(up.steps[0].sound_cue, "SC_MainGame_Board_Count_Up");
    DG_CHECK_EQ(up.steps[1].index, 2);
    DG_CHECK_EQ(up.steps[1].value, 12);
    DG_CHECK_EQ(up.steps[2].index, 3);
    DG_CHECK_EQ(up.steps[2].value, 13);
  }
  DG_CHECK_NEAR(up.play_rate, 1.0, 1e-12);
  DG_CHECK(up.play_rate_resolved);
  DG_CHECK(has_rule(up.events, "g02.board.score"));
  check_events_registered(up.events);

  BoardScoreCountPlan down = plan_board_score_count(13, 10);
  DG_CHECK_EQ(down.length, 3);
  DG_CHECK_EQ(down.steps.size(), static_cast<std::size_t>(3));
  if (down.steps.size() == 3) {
    DG_CHECK_EQ(down.steps[0].index, 1);
    DG_CHECK_EQ(down.steps[0].value, 12);
    DG_CHECK(!down.steps[0].is_up);
    DG_CHECK_EQ(down.steps[0].sound_cue, "SC_MainGame_Board_Count_Down");
    DG_CHECK_EQ(down.steps[1].value, 11);
    DG_CHECK_EQ(down.steps[2].value, 10);
  }

  BoardScoreCountPlan none = plan_board_score_count(5, 5);
  DG_CHECK_EQ(none.length, 0);
  DG_CHECK(none.steps.empty());

  bool rate_seen = false;
  ScoringHooks rate_hooks;
  rate_hooks.board_play_rate = [&rate_seen](int previous, int current, double reference) {
    rate_seen = (previous == 10 && current == 13 && reference == 1.0);
    return 2.5;
  };
  BoardScoreCountPlan rated = plan_board_score_count(10, 13, rate_hooks);
  DG_CHECK(rate_seen);
  DG_CHECK(rated.play_rate_resolved);
  DG_CHECK_NEAR(rated.play_rate, 2.5, 1e-12);
}

DG_TEST(progression_unlocks_and_level_advance) {
  const ScoringCatalog& catalog = default_catalog();
  DG_CHECK(ints_are(initial_unlocked_drinks(catalog), {10, 20}));

  DG_CHECK_EQ(catalog.key_items.size(), static_cast<std::size_t>(3));
  const KeyItemDef* silver = catalog.find_key_item_by_asset("DA_KeyItem_Silver");
  const KeyItemDef* gold = catalog.find_key_item_by_asset("DA_KeyItem_Gold");
  const KeyItemDef* fragment =
      catalog.find_key_item_by_asset("DA_KeyItem_GoddessFragment");
  DG_CHECK(silver != nullptr && gold != nullptr && fragment != nullptr);
  DG_CHECK(catalog.find_key_item_by_asset("DA_KeyItem_Missing") == nullptr);
  if (silver != nullptr) {
    DG_CHECK_EQ(silver->key_item_id, "KEY_SILVER");
    DG_CHECK(silver->unlock_drinks_on_first_grant.empty());
    DG_CHECK_EQ(silver->granted_on_fam_defeated_by_skill, 0);
  }
  if (gold != nullptr) {
    DG_CHECK_EQ(gold->key_item_id, "KEY_GOLD");
  }
  if (fragment != nullptr) {
    DG_CHECK_EQ(fragment->key_item_id, "KEY_GODDESS_FRAGMENT");
    DG_CHECK(ints_are(fragment->unlock_drinks_on_first_grant, {120}));
    DG_CHECK_EQ(fragment->granted_on_fam_defeated_by_skill, 9);
  }
  const KeyItemDef* by_id = catalog.find_key_item_by_id("KEY_GOLD");
  DG_CHECK(by_id == gold);
  DG_CHECK(catalog.find_key_item_by_id("KEY_NONE") == nullptr);

  DG_CHECK(ints_are(key_item_drink_unlocks(catalog, "DA_KeyItem_GoddessFragment", true),
                    {120}));
  DG_CHECK(key_item_drink_unlocks(catalog, "DA_KeyItem_GoddessFragment", false).empty());
  DG_CHECK(key_item_drink_unlocks(catalog, "DA_KeyItem_Gold", true).empty());
  DG_CHECK(key_item_drink_unlocks(catalog, "DA_KeyItem_Nope", true).empty());

  UnlockResult first = unlock_drinks_with_key_item(
      catalog, "DA_KeyItem_GoddessFragment", true, {10, 20});
  DG_CHECK(ints_are(first.newly_unlocked, {120}));
  DG_CHECK(ints_are(first.unlocked_after, {10, 20, 120}));
  DG_CHECK_EQ(first.events.size(), static_cast<std::size_t>(1));
  DG_CHECK(has_rule(first.events, "g02.progression.key_items"));
  check_events_registered(first.events);
  if (!first.events.empty()) {
    DG_CHECK_EQ(first.events[0].a, 120);
    DG_CHECK_EQ(first.events[0].b, 1);
    DG_CHECK_EQ(first.events[0].c, 3);
  }

  UnlockResult repeat = unlock_drinks_with_key_item(
      catalog, "DA_KeyItem_GoddessFragment", false, {10, 20});
  DG_CHECK(repeat.newly_unlocked.empty());
  DG_CHECK(ints_are(repeat.unlocked_after, {10, 20}));
  DG_CHECK(repeat.events.empty());

  UnlockResult already = unlock_drinks_with_key_item(
      catalog, "DA_KeyItem_GoddessFragment", true, {10, 20, 120});
  DG_CHECK(already.newly_unlocked.empty());
  DG_CHECK(ints_are(already.unlocked_after, {10, 20, 120}));
  DG_CHECK(already.events.empty());

  UnlockResult gold_unlock =
      unlock_drinks_with_key_item(catalog, "DA_KeyItem_Gold", true, {10, 20});
  DG_CHECK(gold_unlock.newly_unlocked.empty());

  DG_CHECK_EQ(catalog.levels.size(), static_cast<std::size_t>(5));
  DG_CHECK(catalog.find_level_def(0) == nullptr);
  DG_CHECK(catalog.find_level_def(6) == nullptr);
  const GameLevelDef* lv1 = catalog.find_level_def(1);
  const GameLevelDef* lv2 = catalog.find_level_def(2);
  const GameLevelDef* lv3 = catalog.find_level_def(3);
  const GameLevelDef* lv4 = catalog.find_level_def(4);
  const GameLevelDef* lv5 = catalog.find_level_def(5);
  DG_CHECK(lv1 != nullptr && lv2 != nullptr && lv3 != nullptr && lv4 != nullptr &&
           lv5 != nullptr);
  if (lv1 != nullptr) {
    DG_CHECK_EQ(lv1->name, "DA_GameLevel_01");
    DG_CHECK(!lv1->has_level_index);
    DG_CHECK(lv1->level_index_inferred);
    DG_CHECK_EQ(lv1->level_index, 1);
    DG_CHECK_EQ(lv1->rounds_count, 3);
    DG_CHECK(ints_are(lv1->round_alcohol_values, {6, 12, 18}));
    DG_CHECK(lv1->advance_condition.enabled);
    DG_CHECK_EQ(lv1->advance_condition.required_key_items.size(), static_cast<std::size_t>(1));
    DG_CHECK(!lv1->victory_coin_multiplier_serialized);
    DG_CHECK_EQ(lv1->declared_unserialized_fields.size(), static_cast<std::size_t>(6));
  }
  if (lv2 != nullptr) {
    DG_CHECK(lv2->has_level_index);
    DG_CHECK(!lv2->level_index_inferred);
    DG_CHECK(ints_are(lv2->round_alcohol_values, {36, 42, 48}));
  }
  if (lv3 != nullptr) {
    DG_CHECK(ints_are(lv3->round_alcohol_values, {66, 72, 78}));
    DG_CHECK(lv3->advance_condition.require_script_approval);
    DG_CHECK_EQ(lv3->advance_condition.required_level_win_count, 3);
    DG_CHECK_EQ(lv3->key_items_lost_on_level_start.size(), static_cast<std::size_t>(2));
    DG_CHECK_EQ(lv3->key_items_returned_on_win.size(), static_cast<std::size_t>(1));
  }
  if (lv4 != nullptr) {
    DG_CHECK(ints_are(lv4->round_alcohol_values, {108, 138, 168}));
    DG_CHECK_EQ(lv4->advance_condition.required_level_win_count, 3);
    DG_CHECK(lv4->advance_condition.required_key_items.empty());
  }
  if (lv5 != nullptr) {
    DG_CHECK_EQ(lv5->rounds_count, 99);
    DG_CHECK_EQ(lv5->round_alcohol_values.size(), static_cast<std::size_t>(99));
    if (lv5->round_alcohol_values.size() == 99) {
      DG_CHECK_EQ(lv5->round_alcohol_values[0], 6);
      DG_CHECK_EQ(lv5->round_alcohol_values[1], 7);
      DG_CHECK_EQ(lv5->round_alcohol_values[4], 10);
      DG_CHECK_EQ(lv5->round_alcohol_values[98], 258);
    }
    DG_CHECK_EQ(lv5->advance_condition.required_level_win_count, 99);
  }

  LevelProgress none_progress;
  LevelAdvanceDecision lv1_missing = check_level_advance(catalog, 1, none_progress);
  DG_CHECK(lv1_missing.level_found);
  DG_CHECK(lv1_missing.condition_enabled);
  DG_CHECK(!lv1_missing.conditions_satisfied);
  DG_CHECK(!lv1_missing.can_advance);
  DG_CHECK(lv1_missing.missing_key_items);
  DG_CHECK(!lv1_missing.insufficient_level_wins);
  DG_CHECK(!lv1_missing.script_approval_missing);
  DG_CHECK(lv1_missing.resolved);
  DG_CHECK(lv1_missing.has_next_level);
  DG_CHECK_EQ(lv1_missing.missing_key_item_assets.size(), static_cast<std::size_t>(1));
  DG_CHECK_EQ(lv1_missing.missing_requirements.size(), static_cast<std::size_t>(1));
  DG_CHECK(has_rule(lv1_missing.events, "g02.progression.level_advance"));
  check_events_registered(lv1_missing.events);

  LevelProgress silver_progress;
  silver_progress.owned_key_items = {"DA_KeyItem_Silver"};
  LevelAdvanceDecision lv1_ok = check_level_advance(catalog, 1, silver_progress);
  DG_CHECK(lv1_ok.conditions_satisfied);
  DG_CHECK(lv1_ok.can_advance);
  DG_CHECK(!lv1_ok.missing_key_items);
  DG_CHECK(!lv1_ok.at_max_level);

  LevelProgress gold_progress;
  gold_progress.owned_key_items = {"DA_KeyItem_Gold"};
  DG_CHECK(check_level_advance(catalog, 2, gold_progress).can_advance);
  DG_CHECK(!check_level_advance(catalog, 2, silver_progress).can_advance);

  LevelAdvanceDecision lv3_none = check_level_advance(catalog, 3, none_progress);
  DG_CHECK(lv3_none.missing_key_items);
  DG_CHECK(lv3_none.insufficient_level_wins);
  DG_CHECK(lv3_none.script_approval_missing);
  // Recovered p07 U15: with RequireScriptApproval=true the win counter does
  // not gate the level, so only the key item and script approval are blocking.
  DG_CHECK_EQ(lv3_none.missing_requirements.size(), static_cast<std::size_t>(2));
  DG_CHECK(!lv3_none.can_advance);

  LevelProgress lv3_progress;
  lv3_progress.owned_key_items = {"DA_KeyItem_GoddessFragment"};
  lv3_progress.level_win_count = 3;
  lv3_progress.script_approved = true;
  LevelAdvanceDecision lv3_ok = check_level_advance(catalog, 3, lv3_progress);
  DG_CHECK(lv3_ok.conditions_satisfied);
  DG_CHECK(lv3_ok.can_advance);
  lv3_progress.level_win_count = 2;
  DG_CHECK(check_level_advance(catalog, 3, lv3_progress).insufficient_level_wins);
  lv3_progress.level_win_count = 3;
  lv3_progress.script_approved = false;
  DG_CHECK(check_level_advance(catalog, 3, lv3_progress).script_approval_missing);

  LevelProgress wins2;
  wins2.level_win_count = 2;
  DG_CHECK(check_level_advance(catalog, 4, wins2).insufficient_level_wins);
  wins2.level_win_count = 3;
  DG_CHECK(check_level_advance(catalog, 4, wins2).can_advance);

  LevelProgress wins98;
  wins98.level_win_count = 98;
  DG_CHECK(!check_level_advance(catalog, 5, wins98).conditions_satisfied);
  LevelProgress wins99;
  wins99.level_win_count = 99;
  LevelAdvanceDecision lv5_decision = check_level_advance(catalog, 5, wins99);
  DG_CHECK(lv5_decision.conditions_satisfied);
  DG_CHECK(!lv5_decision.has_next_level);
  DG_CHECK(lv5_decision.at_max_level);
  DG_CHECK(!lv5_decision.can_advance);

  LevelAdvanceDecision missing_level = check_level_advance(catalog, 9, wins99);
  DG_CHECK(!missing_level.level_found);
  DG_CHECK(!missing_level.can_advance);
  DG_CHECK(has_rule(missing_level.events, "g02.progression.level_advance"));

  bool advance_hook_seen = false;
  ScoringHooks advance_hooks;
  advance_hooks.level_advance = [&advance_hook_seen](const GameLevelDef& level,
                                                     const LevelProgress&,
                                                     bool reference) {
    advance_hook_seen = (level.level_index == 1 && reference);
    return false;
  };
  LevelAdvanceDecision hooked = check_level_advance(catalog, 1, silver_progress,
                                                    advance_hooks);
  DG_CHECK(advance_hook_seen);
  DG_CHECK(hooked.resolved);
  DG_CHECK(!hooked.conditions_satisfied);
  DG_CHECK(!hooked.can_advance);

  KeyItemTransitionResult lost = apply_level_start_key_items(
      catalog, 3, {"DA_KeyItem_Silver", "DA_KeyItem_Gold", "DA_KeyItem_GoddessFragment"});
  DG_CHECK_EQ(lost.changed_items.size(), static_cast<std::size_t>(2));
  DG_CHECK_EQ(lost.owned_after.size(), static_cast<std::size_t>(1));
  if (!lost.owned_after.empty()) {
    DG_CHECK_EQ(lost.owned_after[0], "DA_KeyItem_GoddessFragment");
  }
  DG_CHECK_EQ(lost.events.size(), static_cast<std::size_t>(1));
  DG_CHECK(has_rule(lost.events, "g02.progression.key_items_lost"));
  check_events_registered(lost.events);

  KeyItemTransitionResult lost_lv1 =
      apply_level_start_key_items(catalog, 1, {"DA_KeyItem_Silver"});
  DG_CHECK(lost_lv1.changed_items.empty());
  DG_CHECK_EQ(lost_lv1.owned_after.size(), static_cast<std::size_t>(1));
  DG_CHECK(has_rule(lost_lv1.events, "g02.progression.key_items_lost"));

  KeyItemTransitionResult lost_unknown =
      apply_level_start_key_items(catalog, 99, {"DA_KeyItem_Silver"});
  DG_CHECK(lost_unknown.changed_items.empty());
  DG_CHECK(lost_unknown.events.empty());

  KeyItemTransitionResult returned_early =
      key_items_returned_on_win(catalog, 3, 2, {"DA_KeyItem_GoddessFragment"});
  DG_CHECK(returned_early.changed_items.empty());
  DG_CHECK_EQ(returned_early.owned_after.size(), static_cast<std::size_t>(1));
  DG_CHECK(returned_early.events.empty());

  KeyItemTransitionResult returned =
      key_items_returned_on_win(catalog, 3, 3, {"DA_KeyItem_GoddessFragment"});
  DG_CHECK_EQ(returned.changed_items.size(), static_cast<std::size_t>(2));
  DG_CHECK_EQ(returned.owned_after.size(), static_cast<std::size_t>(3));
  DG_CHECK_EQ(returned.events.size(), static_cast<std::size_t>(1));
  DG_CHECK(has_rule(returned.events, "g02.progression.key_items_returned"));
  check_events_registered(returned.events);

  KeyItemTransitionResult partial_return =
      key_items_returned_on_win(catalog, 3, 3, {"DA_KeyItem_GoddessFragment", "DA_KeyItem_Silver"});
  DG_CHECK_EQ(partial_return.changed_items.size(), static_cast<std::size_t>(1));
  if (!partial_return.changed_items.empty()) {
    DG_CHECK_EQ(partial_return.changed_items[0], "DA_KeyItem_Gold");
  }

  KeyItemTransitionResult returned_unknown =
      key_items_returned_on_win(catalog, 99, 3, {});
  DG_CHECK(returned_unknown.changed_items.empty());
  DG_CHECK(returned_unknown.events.empty());
}

DG_TEST(trick_ranks_and_required_text) {
  const ScoringCatalog& catalog = default_catalog();
  DG_CHECK_EQ(catalog.tricks.size(), static_cast<std::size_t>(10));
  DG_CHECK_EQ(catalog.rank_label_keys.size(), static_cast<std::size_t>(4));
  DG_CHECK_EQ(catalog.rank_labels.size(), static_cast<std::size_t>(4));
  if (catalog.rank_label_keys.size() == 4) {
    DG_CHECK_EQ(catalog.rank_label_keys[0], "SYS_00TRK_00_01");
    DG_CHECK_EQ(catalog.rank_label_keys[1], "SYS_00TRK_00_02");
    DG_CHECK_EQ(catalog.rank_label_keys[2], "SYS_00TRK_00_03");
    DG_CHECK_EQ(catalog.rank_label_keys[3], "SYS_00TRK_00_04");
  }
  if (catalog.rank_labels.size() == 4) {
    DG_CHECK_EQ(catalog.rank_labels[0], "Lv. 1");
    DG_CHECK_EQ(catalog.rank_labels[1], "Lv. 2");
    DG_CHECK_EQ(catalog.rank_labels[2], "Lv. 3");
    DG_CHECK_EQ(catalog.rank_labels[3], "Lv. MAX");
  }

  const TrickRankDef* t1 = catalog.find_trick(1);
  const TrickRankDef* t4 = catalog.find_trick(4);
  const TrickRankDef* t9 = catalog.find_trick(9);
  DG_CHECK(t1 != nullptr && t4 != nullptr && t9 != nullptr);
  DG_CHECK(catalog.find_trick(0) == nullptr);
  DG_CHECK(catalog.find_trick(11) == nullptr);
  if (t1 != nullptr) {
    DG_CHECK_EQ(t1->asset_name, "DA_SkillItemV2_0001");
    DG_CHECK(ints_are(t1->rank_required_alcohol, {1, 13, 25, 37}));
    DG_CHECK(t1->rank_mode == RankAlcoholMode::Absolute);
    DG_CHECK(t1->has_required_alcohol);
    DG_CHECK_EQ(t1->required_alcohol, 1);
  }
  if (t4 != nullptr) {
    DG_CHECK(ints_are(t4->rank_required_alcohol, {10, 22, 34, 46}));
    DG_CHECK_EQ(t4->required_alcohol, 10);
  }
  if (t9 != nullptr) {
    DG_CHECK(ints_are(t9->rank_required_alcohol, {-4, -3, -2, -1}));
    DG_CHECK(t9->rank_mode == RankAlcoholMode::OffsetFromAlcoholMax);
  }

  RankThresholdResult abs = trick_rank_thresholds(1, 20);
  DG_CHECK_EQ(abs.skill_id, 1);
  DG_CHECK(ints_are(abs.thresholds, {1, 13, 25, 37}));
  DG_CHECK(!abs.offset_mode);
  DG_CHECK(abs.resolved);
  DG_CHECK(has_rule(abs.events, "g02.trick.rank_eval"));
  check_events_registered(abs.events);

  RankThresholdResult offset = trick_rank_thresholds(9, 20);
  DG_CHECK(ints_are(offset.thresholds, {16, 17, 18, 19}));
  DG_CHECK(offset.offset_mode);
  DG_CHECK(offset.resolved);
  RankThresholdResult offset_low = trick_rank_thresholds(9, 10);
  DG_CHECK(ints_are(offset_low.thresholds, {6, 7, 8, 9}));

  RankThresholdResult unknown_skill = trick_rank_thresholds(99, 20);
  DG_CHECK(unknown_skill.thresholds.empty());
  DG_CHECK(!unknown_skill.resolved);
  DG_CHECK(has_rule(unknown_skill.events, "g02.trick.rank_eval"));

  ScoringHooks threshold_hooks;
  threshold_hooks.trick_rank_thresholds = [](const TrickRankDef& trick, int alcohol_max) {
    return std::vector<int>{trick.skill_id, alcohol_max};
  };
  RankThresholdResult custom_thresholds = trick_rank_thresholds(3, 18, catalog, threshold_hooks);
  DG_CHECK(custom_thresholds.resolved);
  DG_CHECK(ints_are(custom_thresholds.thresholds, {3, 18}));

  TrickRankResult below = evaluate_trick_rank(1, 0, 20);
  DG_CHECK_EQ(below.rank, 0);  // recovered: 0 when below rank 0 threshold
  DG_CHECK_EQ(below.required_threshold, 1);
  DG_CHECK(ints_are(below.thresholds, {1, 13, 25, 37}));
  DG_CHECK(below.resolved);
  DG_CHECK(has_rule(below.events, "g02.trick.rank_eval"));
  check_events_registered(below.events);

  DG_CHECK_EQ(evaluate_trick_rank(1, 1, 20).rank, 0);
  DG_CHECK_EQ(evaluate_trick_rank(1, 12, 20).rank, 0);
  TrickRankResult r1 = evaluate_trick_rank(1, 13, 20);
  DG_CHECK_EQ(r1.rank, 1);
  DG_CHECK_EQ(r1.required_threshold, 13);
  DG_CHECK_EQ(evaluate_trick_rank(1, 24, 20).rank, 1);
  TrickRankResult r2 = evaluate_trick_rank(1, 25, 20);
  DG_CHECK_EQ(r2.rank, 2);
  DG_CHECK_EQ(r2.required_threshold, 25);
  DG_CHECK_EQ(evaluate_trick_rank(1, 36, 20).rank, 2);
  TrickRankResult r3 = evaluate_trick_rank(1, 37, 20);
  DG_CHECK_EQ(r3.rank, 3);
  DG_CHECK_EQ(r3.required_threshold, 37);
  DG_CHECK_EQ(evaluate_trick_rank(1, 999, 20).rank, 3);

  DG_CHECK_EQ(evaluate_trick_rank(9, 15, 20).rank, 0);
  TrickRankResult o0 = evaluate_trick_rank(9, 16, 20);
  DG_CHECK_EQ(o0.rank, 0);
  DG_CHECK_EQ(o0.required_threshold, 16);
  DG_CHECK_EQ(evaluate_trick_rank(9, 17, 20).rank, 1);
  DG_CHECK_EQ(evaluate_trick_rank(9, 18, 20).rank, 2);
  DG_CHECK_EQ(evaluate_trick_rank(9, 19, 20).rank, 3);
  DG_CHECK_EQ(evaluate_trick_rank(9, 50, 20).rank, 3);

  TrickRankResult missing_trick = evaluate_trick_rank(99, 50, 20);
  DG_CHECK_EQ(missing_trick.rank, -1);
  DG_CHECK(missing_trick.thresholds.empty());
  DG_CHECK(!missing_trick.resolved);

  bool rank_hook_seen = false;
  ScoringHooks rank_hooks;
  rank_hooks.trick_rank = [&rank_hook_seen](const TrickRankDef& trick, int intoxication,
                                            const std::vector<int>& thresholds,
                                            int reference_rank) {
    rank_hook_seen = (trick.skill_id == 1 && intoxication == 13 &&
                      thresholds.size() == 4 && reference_rank == 1);
    return 2;
  };
  TrickRankResult hooked_rank = evaluate_trick_rank(1, 13, 20, catalog, rank_hooks);
  DG_CHECK(rank_hook_seen);
  DG_CHECK(hooked_rank.resolved);
  DG_CHECK_EQ(hooked_rank.rank, 2);
  DG_CHECK_EQ(hooked_rank.required_threshold, 25);

  DG_CHECK_EQ(format_required_intoxication_text(13), "Required Intoxication: 13");
  DG_CHECK_EQ(format_required_intoxication_text(-4, catalog), "Required Intoxication: -4");
  DG_CHECK_EQ(format_required_intoxication_text(0), "Required Intoxication: 0");
}

DG_TEST(end_to_end_growth_transition_and_event_helpers) {
  const ScoringCatalog& catalog = default_catalog();

  GrowthTransitionInput simple;
  simple.difficulty = Difficulty::Normal;
  simple.total_xp_before = 0;
  simple.player_level_before = 1;
  simple.run_alcohol_consumed = 10;
  GrowthTransitionResult plain = simulate_growth_transition(catalog, simple);
  DG_CHECK(plain.ok);
  DG_CHECK(plain.finished);
  DG_CHECK(plain.error.empty());
  DG_CHECK_EQ(plain.ticks_executed, 11);
  DG_CHECK_EQ(plain.battle_xp.xp_granted, 10);
  DG_CHECK_EQ(plain.battle_xp.total_xp_after, 10);
  DG_CHECK_EQ(plain.gauge_after.current_level, 1);
  DG_CHECK_EQ(plain.gauge_after.current_xp, 10);
  DG_CHECK_EQ(plain.gauge_after.max_level, 20);
  DG_CHECK_EQ(plain.gauge_after.next_xp, 30);
  DG_CHECK_EQ(plain.gauge_after.within_xp, 10);
  DG_CHECK_EQ(plain.gauge_after.display_xp, 10);
  DG_CHECK_NEAR(plain.gauge_after.progress, 10.0 / 30.0, 1e-9);
  DG_CHECK(!plain.gauge_after.timer_active);
  DG_CHECK_EQ(plain.status_items.size(), static_cast<std::size_t>(4));
  DG_CHECK(plain.level_up_diffs.empty());
  DG_CHECK_EQ(plain.choice.left_text_key, "SYS_05BTN_END_000");
  DG_CHECK_EQ(plain.choice.right_text_key, "SYS_05BTN_TTL_000");
  DG_CHECK(!plain.layout.challenge_choice_only);
  DG_CHECK(plain.layout.skip_button_available);
  DG_CHECK(has_type(plain.events, EventType::GaugeStarted));
  DG_CHECK(has_type(plain.events, EventType::GaugeTickIncremented));
  DG_CHECK(has_type(plain.events, EventType::GaugeFinished));
  DG_CHECK(has_type(plain.events, EventType::BattleXpApplied));
  DG_CHECK(has_type(plain.events, EventType::StatusUpAdded));
  DG_CHECK(has_type(plain.events, EventType::ChoiceDialogBuilt));
  DG_CHECK(has_type(plain.events, EventType::GrowthTransitionFinished));
  DG_CHECK(!has_type(plain.events, EventType::GaugeLevelUp));
  check_events_registered(plain.events);
  if (!plain.events.empty()) {
    const ScoringEvent& last = plain.events.back();
    DG_CHECK(last.type == EventType::GrowthTransitionFinished);
    DG_CHECK_EQ(last.rule_id, "g02.growth.flow");
    DG_CHECK(last.confidence == Confidence::Confirmed);
    DG_CHECK_EQ(last.a, 11);
    DG_CHECK_EQ(last.b, 1);
  }
  bool saw_intox_key = false;
  bool saw_hand_key = false;
  for (const StatusUpItem& item : plain.status_items) {
    if (item.category == "SYS_05BTN_MNU_020") {
      saw_intox_key = true;
      DG_CHECK_EQ(item.new_value, 15);
    }
    if (item.category == "SYS_05BTN_MNU_023") {
      saw_hand_key = true;
      DG_CHECK_EQ(item.new_value, 2);
    }
  }
  DG_CHECK(saw_intox_key);
  DG_CHECK(saw_hand_key);

  GrowthTransitionInput levelup;
  levelup.difficulty = Difficulty::Normal;
  levelup.total_xp_before = 28;
  levelup.player_level_before = 1;
  levelup.run_alcohol_consumed = 2;
  levelup.retry_text_override_key = "SYS_05BTN_END_020";
  GrowthTransitionResult up = simulate_growth_transition(catalog, levelup);
  DG_CHECK(up.ok);
  DG_CHECK_EQ(up.ticks_executed, 3);
  DG_CHECK_EQ(up.battle_xp.level_before, 1);
  DG_CHECK_EQ(up.battle_xp.level_after, 2);
  DG_CHECK_EQ(up.battle_xp.total_xp_after, 30);
  DG_CHECK_EQ(up.gauge_after.current_level, 2);
  DG_CHECK_EQ(up.gauge_after.current_xp, 30);
  DG_CHECK_EQ(up.gauge_after.next_xp, 33);
  DG_CHECK_EQ(up.gauge_after.within_xp, 0);
  DG_CHECK_EQ(up.gauge_after.display_xp, 0);
  DG_CHECK_NEAR(up.gauge_after.progress, 0.0, 1e-12);
  DG_CHECK(has_type(up.events, EventType::GaugeLevelUp));
  DG_CHECK(has_type(up.events, EventType::GaugeFinished));
  check_events_registered(up.events);
  DG_CHECK_EQ(up.level_up_diffs.size(), static_cast<std::size_t>(2));
  bool diff_alcohol = false;
  bool diff_hand = false;
  for (const LevelParamDiff& diff : up.level_up_diffs) {
    if (diff.parameter_name == "AlcoholMax") {
      diff_alcohol = true;
      DG_CHECK_EQ(diff.old_value, 15);
      DG_CHECK_EQ(diff.new_value, 16);
    }
    if (diff.parameter_name == "HandLimit") {
      diff_hand = true;
      DG_CHECK_EQ(diff.old_value, 2);
      DG_CHECK_EQ(diff.new_value, 3);
    }
  }
  DG_CHECK(diff_alcohol && diff_hand);
  // Map dedupe: the 4 initial descriptor rows are updated in place.
  DG_CHECK_EQ(up.status_items.size(), static_cast<std::size_t>(4));
  for (const StatusUpItem& item : up.status_items) {
    if (item.category == "SYS_05BTN_MNU_020") {
      DG_CHECK_EQ(item.old_value, 15);
      DG_CHECK_EQ(item.new_value, 16);
      DG_CHECK(item.arrow_visible);
      DG_CHECK(item.new_visible);
    }
    if (item.category == "SYS_05BTN_MNU_023") {
      DG_CHECK_EQ(item.old_value, 2);
      DG_CHECK_EQ(item.new_value, 3);
      DG_CHECK(item.arrow_visible);
      DG_CHECK(item.new_visible);
    }
  }
  DG_CHECK_EQ(up.choice.right_text_key, "SYS_05BTN_END_020");
  DG_CHECK_EQ(up.choice.right_text_en, "Continue");
  DG_CHECK(up.choice.retry_text_resolved);
  DG_CHECK(!up.choice.use_money);

  GrowthTransitionInput skip;
  skip.difficulty = Difficulty::Normal;
  skip.total_xp_before = 0;
  skip.player_level_before = 1;
  skip.run_alcohol_consumed = 70;
  skip.skip = true;
  skip.challenge_choice_only = true;
  skip.max_ticks = 10;
  GrowthTransitionResult skipped = simulate_growth_transition(catalog, skip);
  DG_CHECK(skipped.ok);
  DG_CHECK_EQ(skipped.ticks_executed, 1);
  DG_CHECK_EQ(skipped.battle_xp.level_after, 3);
  DG_CHECK_EQ(skipped.gauge_after.current_level, 3);
  DG_CHECK_EQ(skipped.gauge_after.current_xp, 70);
  DG_CHECK_EQ(skipped.gauge_after.next_xp, 37);
  DG_CHECK_EQ(skipped.gauge_after.within_xp, 7);
  DG_CHECK_EQ(skipped.gauge_after.display_xp, 7);
  DG_CHECK_NEAR(skipped.gauge_after.progress, 7.0 / 37.0, 1e-9);
  DG_CHECK(skipped.layout.challenge_choice_only);
  DG_CHECK(skipped.layout.growth_controls_hidden);
  DG_CHECK(!skipped.layout.skip_button_available);
  DG_CHECK(has_type(skipped.events, EventType::GaugeSkippedToEnd));
  DG_CHECK(has_type(skipped.events, EventType::GaugeLevelUp));
  DG_CHECK(has_type(skipped.events, EventType::GaugeFinished));
  check_events_registered(skipped.events);
  DG_CHECK_EQ(skipped.level_up_diffs.size(), static_cast<std::size_t>(3));
  DG_CHECK_EQ(skipped.status_items.size(), static_cast<std::size_t>(4));

  GrowthTransitionInput hard;
  hard.difficulty = Difficulty::Hard;
  hard.total_xp_before = 0;
  hard.player_level_before = 1;
  hard.run_alcohol_consumed = 33;
  GrowthTransitionResult hard_result = simulate_growth_transition(catalog, hard);
  DG_CHECK(hard_result.ok);
  DG_CHECK_EQ(hard_result.ticks_executed, 34);
  DG_CHECK_EQ(hard_result.battle_xp.level_after, 2);
  DG_CHECK_EQ(hard_result.gauge_after.current_level, 2);
  DG_CHECK_EQ(hard_result.gauge_after.next_xp, 38);
  DG_CHECK_EQ(hard_result.gauge_after.current_xp, 33);

  GrowthTransitionInput limited;
  limited.total_xp_before = 0;
  limited.player_level_before = 1;
  limited.run_alcohol_consumed = 1000;
  limited.max_ticks = 5;
  GrowthTransitionResult truncated = simulate_growth_transition(catalog, limited);
  DG_CHECK(!truncated.ok);
  DG_CHECK(!truncated.finished);
  DG_CHECK_EQ(truncated.ticks_executed, 5);
  DG_CHECK_EQ(truncated.error, "tick limit exceeded");
  DG_CHECK(has_type(truncated.events, EventType::GrowthTransitionFinished));
  if (!truncated.events.empty()) {
    DG_CHECK_EQ(truncated.events.back().b, 0);
  }

  // Event helpers and enum names.
  ScoringEvent manual = make_event(EventType::GaugeFinished, "g02.gauge.finish", 1, 2, 3,
                                   Confidence::High);
  DG_CHECK(manual.type == EventType::GaugeFinished);
  DG_CHECK_EQ(manual.rule_id, "g02.gauge.finish");
  DG_CHECK_EQ(manual.a, 1);
  DG_CHECK_EQ(manual.b, 2);
  DG_CHECK_EQ(manual.c, 3);
  DG_CHECK(manual.confidence == Confidence::High);
  DG_CHECK_EQ(describe_event(manual), "GaugeFinished[g02.gauge.finish](1,2,3,High)");
  const std::vector<ScoringEvent> two = {manual, plain.events.back()};
  const std::string described = describe_events(two);
  DG_CHECK(described.find("GaugeFinished[g02.gauge.finish](1,2,3,High)\n") == 0);
  DG_CHECK(described.find("GrowthTransitionFinished[g02.growth.flow]") != std::string::npos);
  const std::uint64_t h1 = hash_event_log(plain.events);
  const std::uint64_t h2 = hash_event_log(plain.events);
  const std::uint64_t h3 = hash_event_log(two);
  DG_CHECK(h1 != 0);
  DG_CHECK_EQ(h1, h2);
  DG_CHECK(h1 != h3);
  DG_CHECK(hash_event_log({}) == 14695981039346656037ULL);

  DG_CHECK_EQ(std::string_view(confidence_name(Confidence::Confirmed)), "Confirmed");
  DG_CHECK_EQ(std::string_view(confidence_name(Confidence::High)), "High");
  DG_CHECK_EQ(std::string_view(confidence_name(Confidence::Medium)), "Medium");
  DG_CHECK_EQ(std::string_view(confidence_name(Confidence::Low)), "Low");
  DG_CHECK_EQ(std::string_view(confidence_name(Confidence::Blocked)), "Blocked");
  DG_CHECK_EQ(std::string_view(confidence_name(static_cast<Confidence>(99))), "Unknown");
  DG_CHECK_EQ(std::string_view(difficulty_name(Difficulty::Normal)), "Normal");
  DG_CHECK_EQ(std::string_view(difficulty_name(Difficulty::Hard)), "Hard");
  DG_CHECK_EQ(std::string_view(difficulty_name(static_cast<Difficulty>(9))), "Unknown");
  DG_CHECK_EQ(std::string_view(ending_layout_name(EndingLayout::Normal)), "Normal");
  DG_CHECK_EQ(std::string_view(ending_layout_name(EndingLayout::Full)), "Full");
  DG_CHECK_EQ(std::string_view(ending_layout_name(static_cast<EndingLayout>(9))), "Unknown");
  DG_CHECK_EQ(std::string_view(growth_follow_up_name(GrowthFollowUp::None)), "None");
  DG_CHECK_EQ(std::string_view(growth_follow_up_name(GrowthFollowUp::ShowGrowthScreen)),
              "ShowGrowthScreen");
  DG_CHECK_EQ(std::string_view(growth_follow_up_name(GrowthFollowUp::ShowGrowthScreenLeftOnly)),
              "ShowGrowthScreenLeftOnly");
  DG_CHECK_EQ(std::string_view(growth_follow_up_name(static_cast<GrowthFollowUp>(9))),
              "Unknown");
  DG_CHECK_EQ(std::string_view(rank_mode_name(RankAlcoholMode::Absolute)), "Absolute");
  DG_CHECK_EQ(std::string_view(rank_mode_name(RankAlcoholMode::OffsetFromAlcoholMax)),
              "OffsetFromAlcoholMax");
  DG_CHECK_EQ(std::string_view(rank_mode_name(static_cast<RankAlcoholMode>(9))), "Unknown");
  DG_CHECK_EQ(std::string_view(event_type_name(EventType::Unknown)), "Unknown");
  DG_CHECK_EQ(std::string_view(event_type_name(EventType::DifficultySelected)),
              "DifficultySelected");
  DG_CHECK_EQ(std::string_view(event_type_name(EventType::DifficultyPreviewed)),
              "DifficultyPreviewed");
  DG_CHECK_EQ(std::string_view(event_type_name(EventType::GrowthTransitionFinished)),
              "GrowthTransitionFinished");
  DG_CHECK_EQ(std::string_view(event_type_name(static_cast<EventType>(9999))), "Unknown");

  // Key confidence/anchor checks for the evidence table.
  const EvidenceRef* xp_cumulative = find_evidence("g02.xp.cumulative");
  DG_CHECK(xp_cumulative != nullptr);
  if (xp_cumulative != nullptr) {
    DG_CHECK(xp_cumulative->source == "analysis/gameplay/scoring_recovered.json");
    DG_CHECK(xp_cumulative->confidence == Confidence::Confirmed);
  }
  const EvidenceRef* victory_ref = find_evidence("g02.coin.victory_reward");
  DG_CHECK(victory_ref != nullptr);
  if (victory_ref != nullptr) {
    DG_CHECK(victory_ref->source == "analysis/gameplay/scoring_recovered.json");
    DG_CHECK(victory_ref->confidence == Confidence::Confirmed);
  }
  const EvidenceRef* difficulty_ref = find_evidence("g02.difficulty.enum");
  DG_CHECK(difficulty_ref != nullptr);
  if (difficulty_ref != nullptr) {
    DG_CHECK(difficulty_ref->confidence == Confidence::Confirmed);
  }
  for (const UnresolvedMechanic& mech : unresolved_mechanics()) {
    for (std::string_view rule_id : mech.rule_ids) {
      const EvidenceRef* ref = find_evidence(rule_id);
      DG_CHECK(ref != nullptr);
      if (ref != nullptr) {
        DG_CHECK(mech.id != "U01" || rule_id != "g02.xp.table" ||
                 ref->confidence == Confidence::Confirmed);
      }
    }
  }
}

DG_TEST(growth_transition_initial_level_params_old_equals_new) {
  const ScoringCatalog& catalog = default_catalog();
  GrowthTransitionInput input;
  input.difficulty = Difficulty::Normal;
  input.total_xp_before = 0;
  input.player_level_before = 1;
  input.run_alcohol_consumed = 10;
  GrowthTransitionResult plain = simulate_growth_transition(catalog, input);
  DG_CHECK(plain.ok);
  DG_CHECK(plain.level_up_diffs.empty());
  DG_CHECK_EQ(plain.status_items.size(), static_cast<std::size_t>(4));
  int equal_rows = 0;
  for (const StatusUpItem& item : plain.status_items) {
    // Original MakeLevelParamsFromRow 0x144e03bd0 (flag 0) emits all four
    // descriptors with OldValue == NewValue (recovered H4/U04).
    DG_CHECK_EQ(item.old_value, item.new_value);
    DG_CHECK(!item.arrow_visible);
    DG_CHECK(!item.new_visible);
  }
  for (const ScoringEvent& event : plain.events) {
    if (event.type == EventType::StatusUpEqual) {
      ++equal_rows;
    }
  }
  DG_CHECK_EQ(equal_rows, 4);
  DG_CHECK(!has_type(plain.events, EventType::StatusUpChanged));
  check_events_registered(plain.events);

  // Level-up diffs still use MakeLevelUpParamDiff (flag 1) changed-only rows
  // and update the existing map items to old -> new with arrow/new visible.
  GrowthTransitionInput levelup = input;
  levelup.total_xp_before = 28;
  levelup.run_alcohol_consumed = 2;
  GrowthTransitionResult up = simulate_growth_transition(catalog, levelup);
  DG_CHECK(up.ok);
  DG_CHECK_EQ(up.level_up_diffs.size(), static_cast<std::size_t>(2));
  DG_CHECK(has_type(up.events, EventType::StatusUpChanged));
  bool saw_alcohol = false;
  for (const StatusUpItem& item : up.status_items) {
    if (item.category == "SYS_05BTN_MNU_020") {
      saw_alcohol = true;
      DG_CHECK_EQ(item.old_value, 15);
      DG_CHECK_EQ(item.new_value, 16);
      DG_CHECK(item.arrow_visible);
      DG_CHECK(item.new_visible);
    }
  }
  DG_CHECK(saw_alcohol);
}

DG_TEST(fix12a_agent16_is_fam_overkill_excludes_busted_player) {
  // Original IsFamOverkill 0x144df26b0 (reports/evidence/fix12a/agent-16):
  //   0x144df273c cmp byte ptr [rdx+0x120], 0   ; playerStatus.busted
  //   0x144df2745 mov dl, 1 / 0x144df2763 test dl, dl / jne false
  // Bar-rule vector V128 (analysis/gameplay/bar_rule_vectors.json) pins
  // args [10,true,true,true,true,false,0] => false: a busted player makes the
  // reference predicate false even when Fam overflow >= margin.
  OverkillEvaluation busted = evaluate_overkill(24, 14, ScoringHooks{}, true);
  DG_CHECK_EQ(busted.excess, 10);
  DG_CHECK(!busted.overkill);
  DG_CHECK(busted.resolved);
  OverkillEvaluation alive = evaluate_overkill(24, 14, ScoringHooks{}, false);
  DG_CHECK_EQ(alive.excess, 10);
  DG_CHECK(alive.overkill);
  DG_CHECK(alive.resolved);

  // Hooks receive the predicate reference already gated by the busted byte.
  bool seen_reference = true;
  ScoringHooks hooks;
  hooks.overkill_predicate = [&seen_reference](int, int, bool reference) {
    seen_reference = reference;
    return reference;
  };
  OverkillEvaluation hooked = evaluate_overkill(24, 14, hooks, true);
  DG_CHECK(!seen_reference);
  DG_CHECK(!hooked.overkill);

  // CalcVictoryCoinReward 0x144ded2b0 calls IsFamOverkill 0x144df26b0 at
  // 0x144ded350 with the live subsystem; when the player is busted the
  // +5*excess overkill term is skipped. alcohol_score 42, excess 12:
  //   player not busted: 2*42 + 5*12 = 144
  //   player busted:     2*42        = 84
  VictoryCoinInput input;
  input.alcohol_score = 42;
  input.overkill_excess = 12;
  VictoryCoinReward normal = evaluate_victory_coin_reward(input);
  DG_CHECK_EQ(normal.coins_before_multipliers, 144);
  VictoryCoinInput busted_input = input;
  busted_input.player_busted = true;
  VictoryCoinReward busted_reward = evaluate_victory_coin_reward(busted_input);
  DG_CHECK_EQ(busted_reward.coins_before_multipliers, 84);
  DG_CHECK_EQ(busted_reward.coins, 84);
  // Coin multipliers still apply to the non-overkill base.
  busted_input.fam_rule_coin_multiplier = 2;
  busted_input.has_miser_soul = true;
  VictoryCoinReward busted_mult = evaluate_victory_coin_reward(busted_input);
  DG_CHECK_EQ(busted_mult.coins_before_multipliers, 84);
  DG_CHECK_EQ(busted_mult.coins, 84 * 2 * 2);
}

int main() { return run_gameplay_test_suite("dg_scoring"); }
