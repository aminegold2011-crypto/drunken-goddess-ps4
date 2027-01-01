// p16 agent-47 additive parity tests: legacy scoring facade default paths vs
// the recovered scoring runtime (gameplay/scoring_recovered.{h,cpp}).
//
// Every check compares a facade function called with empty ScoringHooks to the
// corresponding recovered function driven by the recovered data tables
// (rec::default_level_rows / rec::default_skill_items / rec::default_levels /
// rec::Rule()).
#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/scoring.h"
#include "gameplay/scoring_recovered.h"
#include "gameplay_test_runner.h"
#include "test_harness.h"

using namespace dg::gameplay::scoring;
namespace rec = dg::gameplay::scoring::recovered;

namespace {

using rec::JsonValue;

bool ints_are(const std::vector<int>& actual, std::initializer_list<int> expected) {
  if (actual.size() != expected.size()) {
    return false;
  }
  std::size_t i = 0;
  for (int value : expected) {
    if (actual[i++] != value) {
      return false;
    }
  }
  return true;
}

std::string key_id_for_asset(std::string_view asset) {
  if (asset == "DA_KeyItem_Silver") return "KEY_SILVER";
  if (asset == "DA_KeyItem_Gold") return "KEY_GOLD";
  if (asset == "DA_KeyItem_GoddessFragment") return "KEY_GODDESS_FRAGMENT";
  return std::string(asset);
}

std::string asset_for_key_id(std::string_view id) {
  if (id == "KEY_SILVER") return "DA_KeyItem_Silver";
  if (id == "KEY_GOLD") return "DA_KeyItem_Gold";
  if (id == "KEY_GODDESS_FRAGMENT") return "DA_KeyItem_GoddessFragment";
  return std::string(id);
}

JsonValue make_fam(long long alcohol, long long alcohol_max) {
  JsonValue::Object o;
  o["alcohol"] = JsonValue::make_number(static_cast<double>(alcohol));
  o["alcohol_max"] = JsonValue::make_number(static_cast<double>(alcohol_max));
  return JsonValue::make_object(std::move(o));
}

JsonValue make_status(bool player_busted = false) {
  JsonValue::Object o;
  o["byte_0x120"] = JsonValue::make_number(player_busted ? 1.0 : 0.0);
  return JsonValue::make_object(std::move(o));
}

JsonValue make_component(long long alcohol, bool is_special) {
  JsonValue::Object o;
  o["alcohol"] = JsonValue::make_number(static_cast<double>(alcohol));
  o["is_special"] = JsonValue::make_number(is_special ? 1.0 : 0.0);
  return JsonValue::make_object(std::move(o));
}

long long difficulty_code(Difficulty d) {
  return d == Difficulty::Hard ? 1LL : 0LL;
}

int recovered_level_for_xp(int total_xp, Difficulty d, const rec::Rule& rule,
                           const std::vector<rec::PlayerLevelRow>& rows) {
  const long long code = difficulty_code(d);
  const long long eff = rec::effective_total_xp(total_xp, code, &rule);
  return static_cast<int>(rec::calc_level_for_xp(eff, code, &rows, &rule));
}

}  // namespace

DG_TEST(p16_agent47_rule_defaults_and_xp_table_parity) {
  const rec::Rule rule;
  DG_CHECK_NEAR(rule.xp_multiplier(), 1.0, 0.0);
  DG_CHECK_EQ(rule.overkill_margin(), 10LL);
  DG_CHECK_EQ(rule.overkill_coin_per_alcohol(), 5LL);
  DG_CHECK_EQ(rule.max_coins(), 999LL);
  DG_CHECK_EQ(rule.max_alcohol_max(), 99LL);
  DG_CHECK_EQ(rule.initial_alcohol_max(), 14LL);
  DG_CHECK_EQ(rule.max_player_level_override(), 0LL);
  DG_CHECK_EQ(rule.game_level_count(), 5LL);

  const std::vector<rec::PlayerLevelRow>& rows = rec::default_level_rows();
  DG_CHECK_EQ(rows.size(), static_cast<std::size_t>(20));

  const ScoringCatalog& catalog = default_catalog();
  DG_CHECK_EQ(catalog.level_table.size(), rows.size());
  for (std::size_t i = 0; i < std::min(catalog.level_table.size(), rows.size()); ++i) {
    // Legacy catalog rows must not drift from the recovered DataTable rows.
    DG_CHECK_EQ(catalog.level_table[i].xp_to_this_level, static_cast<int>(rows[i].xp_to_this_level));
    DG_CHECK_EQ(catalog.level_table[i].xp_to_this_level_hard,
                static_cast<int>(rows[i].xp_to_this_level_hard));
    DG_CHECK_EQ(catalog.level_table[i].alcohol_max, static_cast<int>(rows[i].alcohol_max));
    DG_CHECK_EQ(catalog.level_table[i].trick_count, static_cast<int>(rows[i].trick_count));
    DG_CHECK_EQ(catalog.level_table[i].hand_limit, static_cast<int>(rows[i].hand_limit));
    DG_CHECK_EQ(catalog.level_table[i].lp, static_cast<int>(rows[i].lp));
  }

  // Cumulative table parity (Normal and Hard cols, fallback on hard<0).
  for (Difficulty diff : {Difficulty::Normal, Difficulty::Hard}) {
    const std::vector<int> facade = resolve_cumulative_xp_table(diff);
    const std::vector<long long> expected =
        rec::get_cumulative_xp_table(&rows, difficulty_code(diff), &rule);
    DG_CHECK_EQ(facade.size(), expected.size());
    for (std::size_t i = 0; i < std::min(facade.size(), expected.size()); ++i) {
      DG_CHECK_EQ(facade[i], static_cast<int>(expected[i]));
    }
    DG_CHECK_EQ(facade.size(), static_cast<std::size_t>(20));
    if (facade.size() == 20) {
      DG_CHECK_EQ(facade.front(), 0);
      DG_CHECK_EQ(facade[1], diff == Difficulty::Hard ? 33 : 30);
      DG_CHECK_EQ(facade.back(), diff == Difficulty::Hard ? 1934 : 1372);
    }
  }
  DG_CHECK(!cumulative_xp_is_hypothesis(ScoringHooks{}));
  DG_CHECK_EQ(max_player_level(catalog, Difficulty::Normal, ScoringHooks{}),
              static_cast<int>(rec::max_player_level(&rows, &rule)));
  DG_CHECK_EQ(max_player_level(catalog, Difficulty::Normal, ScoringHooks{}), 20);

  // Level lookup parity across boundaries and clamping cases.
  const std::vector<int> normal_xps = {-5, 0, 1, 29, 30, 31, 62, 63, 1247, 1371, 1372, 99999};
  for (int xp : normal_xps) {
    const int expected = recovered_level_for_xp(xp, Difficulty::Normal, rule, rows);
    DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, xp, ScoringHooks{}), expected);
  }
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, -5, ScoringHooks{}), 1);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 0, ScoringHooks{}), 1);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 29, ScoringHooks{}), 1);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 30, ScoringHooks{}), 2);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 62, ScoringHooks{}), 2);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 63, ScoringHooks{}), 3);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 1371, ScoringHooks{}), 19);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 1372, ScoringHooks{}), 20);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 99999, ScoringHooks{}), 20);

  const std::vector<int> hard_xps = {-5, 0, 32, 33, 37, 38, 71, 1933, 1934, 99999};
  for (int xp : hard_xps) {
    const int expected = recovered_level_for_xp(xp, Difficulty::Hard, rule, rows);
    DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Hard, xp, ScoringHooks{}), expected);
  }
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Hard, 32, ScoringHooks{}), 1);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Hard, 33, ScoringHooks{}), 2);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Hard, 1933, ScoringHooks{}), 19);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Hard, 1934, ScoringHooks{}), 20);

  // Hook overrides keep precedence over the recovered default path.
  ScoringHooks hooks;
  hooks.cumulative_xp_table = [](Difficulty) { return std::vector<int>{0, 10, 20}; };
  hooks.max_player_level = [](const ScoringCatalog&, Difficulty) { return 3; };
  DG_CHECK(ints_are(resolve_cumulative_xp_table(Difficulty::Normal, hooks), {0, 10, 20}));
  DG_CHECK_EQ(max_player_level(catalog, Difficulty::Hard, hooks), 3);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 19, hooks), 2);
  DG_CHECK_EQ(player_level_for_total_xp(Difficulty::Normal, 20, hooks), 3);
}

DG_TEST(p16_agent47_battle_xp_and_preview_parity) {
  const rec::Rule rule;
  const std::vector<rec::PlayerLevelRow>& rows = rec::default_level_rows();

  struct Case {
    int amount;
    Difficulty difficulty;
    int before;
  };
  const std::vector<Case> cases = {
      {5, Difficulty::Normal, 0},    {0, Difficulty::Normal, 0},
      {-4, Difficulty::Hard, 15},    {30, Difficulty::Normal, 0},
      {29, Difficulty::Normal, 0},   {33, Difficulty::Hard, 0},
      {32, Difficulty::Hard, 0},     {2, Difficulty::Normal, 28},
      {70, Difficulty::Normal, 0},   {1, Difficulty::Normal, 62},
      {100, Difficulty::Hard, 1900}, {15, Difficulty::Normal, 10},
  };
  for (const Case& c : cases) {
    const long long code = difficulty_code(c.difficulty);
    rec::PlayerState state;
    state.total_xp = c.before;
    state.level = recovered_level_for_xp(c.before, c.difficulty, rule, rows);
    state.difficulty = code;
    state.current_game_level = 1;
    if (const rec::PlayerLevelRow* row = rec::get_level_row(&rows, state.level);
        row != nullptr) {
      state.alcohol_max = std::max(0LL, std::min(rule.max_alcohol_max(), row->alcohol_max));
      state.max_lp = row->lp;
      state.lp = row->lp;
      state.trick_count = std::max(0LL, std::min(5LL, row->trick_count));
      state.hand_limit = std::max(0LL, row->hand_limit);
      state.soul_capacity = row->soul_capacity;
      state.soul_variety = row->soul_variety;
    }
    const rec::BattleXpResult expected = rec::add_battle_xp(state, c.amount, &rows, &rule);

    BattleXpResult actual = apply_battle_xp(c.amount, c.difficulty, c.before, ScoringHooks{});
    DG_CHECK(actual.multiplier_resolved);
    DG_CHECK(actual.grant_resolved);
    DG_CHECK_NEAR(actual.xp_multiplier, 1.0, 0.0);
    DG_CHECK_EQ(actual.total_xp_before, c.before);
    DG_CHECK_EQ(actual.total_xp_after, static_cast<int>(expected.total_xp));
    DG_CHECK_EQ(actual.level_after, static_cast<int>(expected.level));
    const int expected_granted =
        c.amount <= 0 ? 0 : static_cast<int>(expected.total_xp) - c.before;
    DG_CHECK_EQ(actual.xp_granted, expected_granted);
    DG_CHECK_EQ(actual.level_before, recovered_level_for_xp(c.before, c.difficulty, rule, rows));
    DG_CHECK_EQ(actual.level_after,
                player_level_for_total_xp(c.difficulty, actual.total_xp_after, ScoringHooks{}));
  }

  // Explicit boundary expectations.
  BattleXpResult basic = apply_battle_xp(5, Difficulty::Normal, 0, ScoringHooks{});
  DG_CHECK_EQ(basic.xp_granted, 5);
  DG_CHECK_EQ(basic.total_xp_after, 5);
  DG_CHECK_EQ(basic.level_after, 1);
  BattleXpResult hard_at = apply_battle_xp(33, Difficulty::Hard, 0, ScoringHooks{});
  DG_CHECK_EQ(hard_at.xp_granted, 33);
  DG_CHECK_EQ(hard_at.level_after, 2);
  BattleXpResult hard_below = apply_battle_xp(32, Difficulty::Hard, 0, ScoringHooks{});
  DG_CHECK_EQ(hard_below.level_after, 1);
  BattleXpResult levelup = apply_battle_xp(2, Difficulty::Normal, 28, ScoringHooks{});
  DG_CHECK_EQ(levelup.level_before, 1);
  DG_CHECK_EQ(levelup.level_after, 2);
  DG_CHECK_EQ(levelup.total_xp_after, 30);
  BattleXpResult skipped = apply_battle_xp(70, Difficulty::Normal, 0, ScoringHooks{});
  DG_CHECK_EQ(skipped.level_after, 3);
  DG_CHECK_EQ(skipped.total_xp_after, 70);

  // Difficulty preview 12-field parity for both difficulties.
  const ScoringCatalog& catalog = default_catalog();
  for (Difficulty diff : {Difficulty::Normal, Difficulty::Hard}) {
    rec::PlayerState state;
    state.total_xp = 0;
    state.level = 1;
    state.coin = 0;
    state.difficulty = difficulty_code(diff);
    state.current_game_level = 1;
    const std::array<long long, 12> expected =
        rec::get_difficulty_preview(state, difficulty_code(diff), &rows, &rule);
    const DifficultyPreview preview = preview_difficulty(catalog, diff, ScoringHooks{});
    DG_CHECK(preview.resolved);
    DG_CHECK(preview.difficulty == diff);
    DG_CHECK_EQ(preview.level, static_cast<int>(expected[0]));
    DG_CHECK_EQ(preview.max_level, static_cast<int>(expected[1]));
    DG_CHECK_EQ(preview.effective_total_xp, static_cast<int>(expected[2]));
    DG_CHECK_EQ(preview.coin, static_cast<int>(expected[3]));
    DG_CHECK_EQ(preview.alcohol_max, static_cast<int>(expected[4]));
    DG_CHECK_EQ(preview.lp, static_cast<int>(expected[5]));
    DG_CHECK_EQ(preview.initial_hand_count, static_cast<int>(expected[6]));
    DG_CHECK_EQ(preview.hand_limit, static_cast<int>(expected[7]));
    DG_CHECK_EQ(preview.alcohol_max_bonus, static_cast<int>(expected[8]));
    DG_CHECK_EQ(preview.lp_bonus, static_cast<int>(expected[9]));
    DG_CHECK_EQ(preview.initial_hand_count_bonus, static_cast<int>(expected[10]));
    DG_CHECK_EQ(preview.hand_limit_bonus, static_cast<int>(expected[11]));
    DG_CHECK_EQ(preview.level, 1);
    DG_CHECK_EQ(preview.max_level, 20);
    DG_CHECK_EQ(preview.effective_total_xp, 0);
    DG_CHECK_EQ(preview.alcohol_max, 15);
    DG_CHECK_EQ(preview.hand_limit, 2);
  }
}

DG_TEST(p16_agent47_level_rows_lp_and_display_key_parity) {
  const std::vector<rec::PlayerLevelRow>& rows = rec::default_level_rows();
  const ScoringCatalog& catalog = default_catalog();

  const auto& descs = rec::level_param_descriptors_json().as_array();
  DG_CHECK_EQ(descs.size(), static_cast<std::size_t>(4));
  std::vector<std::string> desc_fields;
  std::vector<std::string> desc_keys;
  for (const JsonValue& desc : descs) {
    desc_fields.push_back(desc.find("field")->as_string());
    desc_keys.push_back(desc.find("key")->as_string());
  }
  DG_CHECK_EQ(desc_fields.size(), static_cast<std::size_t>(4));
  DG_CHECK_EQ(desc_keys.size(), static_cast<std::size_t>(4));
  if (desc_fields.size() == 4) {
    DG_CHECK_EQ(desc_fields[0], "AlcoholMax");
    DG_CHECK_EQ(desc_fields[1], "TrickCount");
    DG_CHECK_EQ(desc_fields[2], "HandLimit");
    DG_CHECK_EQ(desc_fields[3], "LP");
    DG_CHECK_EQ(desc_keys[0], "SYS_05BTN_MNU_020");
    DG_CHECK_EQ(desc_keys[1], "SYS_05BTN_MNU_022");
    DG_CHECK_EQ(desc_keys[2], "SYS_05BTN_MNU_023");
    DG_CHECK_EQ(desc_keys[3], "SYS_05BTN_MNU_021");
  }

  for (int level : {1, 2, 3, 6, 10, 20}) {
    const std::vector<LevelStatRow> actual = level_stat_rows(catalog, level, ScoringHooks{});
    const JsonValue expected =
        rec::make_level_params_from_row(rows[static_cast<std::size_t>(level - 1)]);
    const auto& expected_entries = expected.as_array();
    DG_CHECK_EQ(actual.size(), expected_entries.size());
    for (std::size_t i = 0; i < std::min(actual.size(), expected_entries.size()); ++i) {
      DG_CHECK_EQ(std::string(actual[i].parameter_name),
                  expected_entries[i].find("field")->as_string());
      DG_CHECK_EQ(std::string(actual[i].display_key), desc_keys[i]);
      int expected_value = 0;
      DG_CHECK(expected_entries[i].find("new_value")->as_int(expected_value));
      DG_CHECK_EQ(actual[i].value, expected_value);
    }
  }
  DG_CHECK(level_stat_rows(catalog, 99, ScoringHooks{}).empty());

  // Level-up diff parity.
  const auto diff_1_6 = level_up_param_diff(catalog, 1, 6, ScoringHooks{});
  const JsonValue expected_1_6 = rec::make_level_up_param_diff(rows[0], rows[5]);
  const auto& expected_entries = expected_1_6.as_array();
  DG_CHECK_EQ(diff_1_6.size(), expected_entries.size());
  DG_CHECK_EQ(diff_1_6.size(), static_cast<std::size_t>(4));
  for (std::size_t i = 0; i < std::min(diff_1_6.size(), expected_entries.size()); ++i) {
    DG_CHECK_EQ(std::string(diff_1_6[i].parameter_name),
                expected_entries[i].find("field")->as_string());
    DG_CHECK_EQ(std::string(diff_1_6[i].display_key), desc_keys[i]);
    int old_v = 0;
    int new_v = 0;
    DG_CHECK(expected_entries[i].find("old_value")->as_int(old_v));
    DG_CHECK(expected_entries[i].find("new_value")->as_int(new_v));
    DG_CHECK_EQ(diff_1_6[i].old_value, old_v);
    DG_CHECK_EQ(diff_1_6[i].new_value, new_v);
  }
  const auto diff_1_2 = level_up_param_diff(catalog, 1, 2, ScoringHooks{});
  DG_CHECK_EQ(diff_1_2.size(), rec::make_level_up_param_diff(rows[0], rows[1]).as_array().size());
  DG_CHECK_EQ(diff_1_2.size(), static_cast<std::size_t>(2));
  DG_CHECK(level_up_param_diff(catalog, 6, 6, ScoringHooks{}).empty());
  if (diff_1_2.size() == 2) {
    DG_CHECK_EQ(std::string(diff_1_2[0].parameter_name), "AlcoholMax");
    DG_CHECK_EQ(diff_1_2[0].old_value, 15);
    DG_CHECK_EQ(diff_1_2[0].new_value, 16);
    DG_CHECK_EQ(std::string(diff_1_2[1].parameter_name), "HandLimit");
    DG_CHECK_EQ(diff_1_2[1].old_value, 2);
    DG_CHECK_EQ(diff_1_2[1].new_value, 3);
  }

  // LP column is absolute on every level; missing level stays unresolved.
  for (int level = 1; level <= 20; ++level) {
    const LpResolution lp = resolve_level_lp(catalog, level, ScoringHooks{});
    DG_CHECK(lp.resolved);
    DG_CHECK_EQ(lp.raw_lp, static_cast<int>(rows[static_cast<std::size_t>(level - 1)].lp));
    DG_CHECK_EQ(lp.value, lp.raw_lp);
  }
  const LpResolution missing = resolve_level_lp(catalog, 99, ScoringHooks{});
  DG_CHECK(!missing.resolved);
  DG_CHECK_EQ(missing.value, 0);

  // Hook overrides still take precedence for rows, diff and LP.
  ScoringHooks row_hooks;
  row_hooks.resolve_lp = [](const PlayerLevelRow&, int raw) { return raw + 5; };
  row_hooks.level_param_display_key = [](std::string_view name) -> std::string_view {
    return name == "LP" ? "CUSTOM_LP" : "";
  };
  const auto hooked_rows = level_stat_rows(catalog, 3, row_hooks);
  DG_CHECK_EQ(hooked_rows.size(), static_cast<std::size_t>(4));
  if (hooked_rows.size() == 4) {
    DG_CHECK_EQ(hooked_rows[3].value, 6);  // raw lp 1 + 5
    DG_CHECK_EQ(hooked_rows[3].display_key, "CUSTOM_LP");
    DG_CHECK_EQ(hooked_rows[0].display_key, "");
  }
}

DG_TEST(p16_agent47_coin_signed_step_and_victory_parity) {
  // Signed number text parity (U18 grouping).
  const std::vector<long long> signed_values = {0,     1,    5,     -5,      999,
                                                1000,  1234, -1234, 2147483647LL,
                                                -2147483648LL};
  const std::vector<std::string> expected_text = {
      "+0",    "+1",    "+5",    "-5",    "+999",
      "+1,000", "+1,234", "-1,234", "+2,147,483,647",
      "-2,147,483,648"};
  for (std::size_t i = 0; i < signed_values.size(); ++i) {
    const long long value = signed_values[i];
    DG_CHECK_EQ(rec::make_signed_number_text(value, false), expected_text[i]);
    if (value >= -2147483647LL && value <= 2147483647LL) {
      DG_CHECK_EQ(reference_signed_number_text(static_cast<int>(value)), expected_text[i]);
    }
  }
  DG_CHECK_EQ(reference_signed_number_text(0), "+0");
  DG_CHECK_EQ(reference_signed_number_text(1234), "+1,234");
  DG_CHECK_EQ(reference_signed_number_text(-1234), "-1,234");
  DG_CHECK_EQ(rec::make_signed_number_text(1234, true), "+ 1,234");

  // Coin change plan formatting.
  const CoinChangePlan zero = plan_coin_change(50, 50, true);
  DG_CHECK_EQ(zero.label_diff, 0);
  DG_CHECK_EQ(zero.change_label, "+0");
  const CoinChangePlan gain_big = plan_coin_change(0, 1234, true);
  DG_CHECK_EQ(gain_big.change_label, "+1,234");
  const CoinChangePlan lose_big = plan_coin_change(2000, 0, true);
  DG_CHECK_EQ(lose_big.change_label, "-2,000");
  const CoinChangePlan lose_small = plan_coin_change(50, 0, true);
  DG_CHECK_EQ(lose_small.change_label, "-50");

  // Coin step and tick parity with WB_Coin.
  const std::vector<std::pair<int, int>> pairs = {
      {0, 0}, {0, 1}, {0, 24}, {0, 25}, {0, 26}, {100, 0}, {0, 100000}, {50, 125}};
  for (const auto& p : pairs) {
    DG_CHECK_EQ(coin_change_step(p.first, p.second),
                static_cast<int>(rec::wb_coin_step(p.first, p.second)));
  }
  DG_CHECK_EQ(coin_change_step(0, 0), 1);
  DG_CHECK_EQ(coin_change_step(0, 25), 1);
  DG_CHECK_EQ(coin_change_step(0, 26), 2);
  DG_CHECK_EQ(coin_change_step(100, 0), 4);
  for (const auto& p : pairs) {
    const int step = coin_change_step(p.first, p.second);
    DG_CHECK_EQ(coin_tick_reference(p.first, p.second, step),
                static_cast<int>(rec::wb_coin_tick(p.first, p.second)));
  }
  DG_CHECK_EQ(coin_tick_reference(0, 100, 10), 10);
  DG_CHECK_EQ(coin_tick_reference(95, 100, 10), 100);
  DG_CHECK_EQ(coin_tick_reference(0, 100, 1), 1);

  // Victory coin reward parity.
  const rec::Rule rule;
  struct VictoryCase {
    int alcohol_score;
    int overkill_excess;
    int fam_mult;
    bool miser;
  };
  const std::vector<VictoryCase> victory_cases = {
      {42, 12, 1, false}, {42, 8, 1, false},  {42, 10, 1, false},
      {30, 0, 2, true},   {20, -5, 1, false}, {0, 0, 1, false},
      {42, 12, 3, false}, {42, 12, 2, true},  {10, 50, 1, false},
      {42, 12, 0, false},
  };
  for (const VictoryCase& c : victory_cases) {
    const JsonValue fam = make_fam(c.alcohol_score, c.alcohol_score - c.overkill_excess);
    JsonValue::Object player_obj;
    player_obj["alcohol"] = JsonValue::make_number(0.0);
    const JsonValue player = JsonValue::make_object(std::move(player_obj));
    const JsonValue level_multiplier;  // Null => recovered fallback 2
    const JsonValue status = make_status();
    const double mult_a = c.fam_mult > 0 ? static_cast<double>(c.fam_mult) : 1.0;
    const double mult_b = c.miser ? 2.0 : 1.0;
    const rec::VictoryCoinReward expected =
        rec::calc_victory_coin_reward(&fam, &player, &level_multiplier, &rule, mult_a,
                                      mult_b, &status);
    VictoryCoinInput input;
    input.alcohol_score = c.alcohol_score;
    input.overkill_excess = c.overkill_excess;
    input.fam_rule_coin_multiplier = c.fam_mult;
    input.has_miser_soul = c.miser;
    const VictoryCoinReward actual = evaluate_victory_coin_reward(input, ScoringHooks{});
    DG_CHECK(actual.resolved);
    DG_CHECK(actual.unresolved_id.empty());
    DG_CHECK_EQ(actual.coins_before_multipliers, static_cast<int>(expected.pre_multiplier_reward));
    DG_CHECK_EQ(actual.coins, static_cast<int>(expected.reward));
    DG_CHECK_EQ(actual.multipliers_applied, c.fam_mult != 1 || c.miser);
  }
  VictoryCoinInput base_input;
  base_input.alcohol_score = 42;
  base_input.overkill_excess = 12;
  const VictoryCoinReward base = evaluate_victory_coin_reward(base_input, ScoringHooks{});
  DG_CHECK_EQ(base.coins_before_multipliers, 144);
  DG_CHECK_EQ(base.coins, 144);
  DG_CHECK_EQ(base.events.size(), static_cast<std::size_t>(1));
  if (!base.events.empty()) {
    DG_CHECK_EQ(base.events[0].a, 144);
    DG_CHECK_EQ(base.events[0].b, 144);
    DG_CHECK_EQ(base.events[0].c, 1);
  }
  VictoryCoinInput below_margin;
  below_margin.alcohol_score = 42;
  below_margin.overkill_excess = 8;
  DG_CHECK_EQ(evaluate_victory_coin_reward(below_margin, ScoringHooks{}).coins, 84);
  // IsFamOverkill 0x144df26b0 requires playerStatus.byte_0x120 == 0: a
  // busted player suppresses the 5*12=60 overkill bonus even at excess 12.
  VictoryCoinInput busted_input = base_input;
  busted_input.player_busted = true;
  const VictoryCoinReward busted =
      evaluate_victory_coin_reward(busted_input, ScoringHooks{});
  const JsonValue busted_status = make_status(true);
  const JsonValue busted_fam = make_fam(42, 30);
  JsonValue::Object busted_player_obj;
  busted_player_obj["alcohol"] = JsonValue::make_number(0.0);
  const JsonValue busted_player =
      JsonValue::make_object(std::move(busted_player_obj));
  const JsonValue level_multiplier_busted;
  const rec::VictoryCoinReward busted_expected = rec::calc_victory_coin_reward(
      &busted_fam, &busted_player, &level_multiplier_busted, &rule, 1.0, 1.0,
      &busted_status);
  DG_CHECK(busted.resolved);
  DG_CHECK_EQ(busted.coins_before_multipliers, 84);
  DG_CHECK_EQ(busted.coins, 84);
  DG_CHECK_EQ(busted.coins_before_multipliers,
              static_cast<int>(busted_expected.pre_multiplier_reward));
  DG_CHECK_EQ(busted.coins, static_cast<int>(busted_expected.reward));
  VictoryCoinInput double_input = base_input;
  double_input.fam_rule_coin_multiplier = 2;
  double_input.has_miser_soul = true;
  const VictoryCoinReward double_reward =
      evaluate_victory_coin_reward(double_input, ScoringHooks{});
  DG_CHECK_EQ(double_reward.coins_before_multipliers, 144);
  DG_CHECK_EQ(double_reward.coins, 576);
  DG_CHECK(double_reward.multipliers_applied);
  DG_CHECK_EQ(double_reward.events.size(), static_cast<std::size_t>(2));

  // apply_coin_multipliers hook still applies on top of the recovered base.
  ScoringHooks mult_hooks;
  mult_hooks.apply_coin_multipliers = [](int before, const VictoryCoinInput&) {
    return before + 1;
  };
  const VictoryCoinReward hooked_base = evaluate_victory_coin_reward(base_input, mult_hooks);
  DG_CHECK(hooked_base.resolved);
  DG_CHECK_EQ(hooked_base.coins_before_multipliers, 144);
  DG_CHECK_EQ(hooked_base.coins, 145);
  DG_CHECK(hooked_base.multipliers_applied);

  // Explicit nullopt hook keeps the unresolved U08 contract.
  ScoringHooks null_hooks;
  null_hooks.victory_coin_reward = [](const VictoryCoinInput&) -> std::optional<int> {
    return std::nullopt;
  };
  const VictoryCoinReward unresolved = evaluate_victory_coin_reward(base_input, null_hooks);
  DG_CHECK(!unresolved.resolved);
  DG_CHECK_EQ(std::string(unresolved.unresolved_id), "U08");
  DG_CHECK_EQ(unresolved.coins, 0);
}

DG_TEST(p16_agent47_deck_bonus_and_overkill_parity) {
  struct DeckCase {
    DeckBonusInputs inputs;
    std::vector<JsonValue> components;
    int expected_bonus;
  };
  const std::vector<DeckCase> cases = {
      {{10, 2, 0},
       {make_component(1, true), make_component(2, true), make_component(3, false),
        make_component(4, false)},
       20},
      // Two equal alcohol values -> recovered same==2 -> (5+5*1)*1.5 = 15.
      {{5, 1, 2},
       {make_component(2, true), make_component(2, false), make_component(1, false)},
       15},
      {{9, 0, 3},
       {make_component(3, false), make_component(3, false), make_component(3, false)},
       18},
      {{10, 2, 2},
       {make_component(3, true), make_component(3, false), make_component(4, true)},
       30},
      {{-10, 0, 0}, {make_component(-10, false)}, 0},
  };
  for (const DeckCase& c : cases) {
    JsonValue::Array comps;
    for (const JsonValue& comp : c.components) {
      comps.push_back(comp);
    }
    const JsonValue arr = JsonValue::make_array(std::move(comps));
    const rec::DrinkDeckBonus expected = rec::calc_drink_deck_bonus(arr, 1.0, 1.0);
    const DeckBonusDisplay actual = build_deck_bonus_display(c.inputs, ScoringHooks{});
    DG_CHECK(actual.bonus_resolved);
    DG_CHECK_EQ(actual.bonus_result, c.expected_bonus);
    DG_CHECK_EQ(actual.bonus_result, static_cast<int>(expected.bonus));
    DG_CHECK_EQ(actual.bonus_text, rec::make_signed_number_text(expected.bonus, false));
  }
  const DeckBonusDisplay plain = build_deck_bonus_display({10, 2, 0}, ScoringHooks{});
  DG_CHECK_EQ(plain.bonus_result, 20);
  DG_CHECK_EQ(plain.bonus_text, "+20");
  const DeckBonusDisplay triple = build_deck_bonus_display({9, 0, 3}, ScoringHooks{});
  DG_CHECK_EQ(triple.bonus_result, 18);
  DG_CHECK_EQ(triple.bonus_text, "+18");
  DG_CHECK(triple.plays_challenge_bonus_se);
  const DeckBonusDisplay zero_bonus = build_deck_bonus_display({-10, 0, 0}, ScoringHooks{});
  DG_CHECK(zero_bonus.bonus_resolved);
  DG_CHECK_EQ(zero_bonus.bonus_result, 0);
  DG_CHECK_EQ(zero_bonus.bonus_text, "+0");

  // Overkill parity: excess clamp, margin 10 and status byte check.
  const rec::Rule rule;
  const std::vector<std::pair<int, int>> overkill_cases = {
      {23, 14}, {24, 14}, {10, 20}, {-5, 14}, {100, 14}, {14, 14}, {25, 14}};
  const JsonValue status = make_status();
  for (const auto& c : overkill_cases) {
    const JsonValue fam = make_fam(c.first, c.second);
    const long long expected_excess = rec::get_excess_alcohol(&fam);
    const bool expected_overkill = rec::is_fam_overkill(&fam, &status, &rule);
    const OverkillEvaluation actual = evaluate_overkill(c.first, c.second, ScoringHooks{});
    DG_CHECK_EQ(actual.excess, static_cast<int>(expected_excess));
    DG_CHECK_EQ(actual.reference_margin, static_cast<int>(rule.overkill_margin()));
    DG_CHECK_EQ(actual.overkill, expected_overkill);
    DG_CHECK(actual.resolved);
    DG_CHECK_EQ(actual.widget_text_key, "SYS_05BTN_ING_070");
  }
  DG_CHECK_EQ(evaluate_overkill(23, 14, ScoringHooks{}).excess, 9);
  DG_CHECK(!evaluate_overkill(23, 14, ScoringHooks{}).overkill);
  DG_CHECK_EQ(evaluate_overkill(24, 14, ScoringHooks{}).excess, 10);
  DG_CHECK(evaluate_overkill(24, 14, ScoringHooks{}).overkill);
  DG_CHECK_EQ(evaluate_overkill(10, 20, ScoringHooks{}).excess, 0);
  DG_CHECK_EQ(evaluate_overkill(24, 14, ScoringHooks{}).reference_margin, 10);
  // Player Busted byte +0x120: IsFamOverkill 0x144df26b0 returns false even
  // when Fam excess 10 reaches margin 10.
  const JsonValue busted_status = make_status(true);
  const JsonValue fam24 = make_fam(24, 14);
  DG_CHECK(!rec::is_fam_overkill(&fam24, &busted_status, &rule));
  const OverkillEvaluation busted_eval =
      evaluate_overkill(24, 14, ScoringHooks{}, true);
  DG_CHECK(busted_eval.player_busted);
  DG_CHECK(!busted_eval.overkill);
  DG_CHECK_EQ(busted_eval.excess, 10);
  DG_CHECK_EQ(busted_eval.reference_margin, 10);
  DG_CHECK(busted_eval.resolved);
  DG_CHECK(!evaluate_overkill(24, 14, ScoringHooks{}).player_busted);
  // The predicate hook receives the corrected reference (false) when the
  // player is busted.
  bool hook_saw_busted_reference = false;
  ScoringHooks busted_hooks;
  busted_hooks.overkill_predicate = [&](int intox, int max, bool reference) {
    if (intox == 24 && max == 14 && !reference) {
      hook_saw_busted_reference = true;
    }
    return false;
  };
  const OverkillEvaluation busted_overridden =
      evaluate_overkill(24, 14, busted_hooks, true);
  DG_CHECK(hook_saw_busted_reference);
  DG_CHECK(busted_overridden.player_busted);
  DG_CHECK(!busted_overridden.overkill);

  // Predicate hook receives the recovered reference answer.
  bool seen = false;
  ScoringHooks overkill_hooks;
  overkill_hooks.overkill_predicate = [&seen](int intox, int max, bool reference) {
    seen = (intox == 24 && max == 14 && reference);
    return false;
  };
  const OverkillEvaluation overridden = evaluate_overkill(24, 14, overkill_hooks);
  DG_CHECK(seen);
  DG_CHECK(overridden.resolved);
  DG_CHECK(!overridden.overkill);

  // Board score CountUpPlayRate default is the recovered 1.0 fallback.
  const BoardScoreCountPlan board = plan_board_score_count(10, 13, ScoringHooks{});
  DG_CHECK(board.play_rate_resolved);
  DG_CHECK_NEAR(board.play_rate, 1.0, 0.0);
  DG_CHECK_EQ(board.steps.size(), static_cast<std::size_t>(3));
}

DG_TEST(p16_agent47_advance_and_key_item_parity) {
  const ScoringCatalog& catalog = default_catalog();
  const std::vector<rec::GameLevelAsset>& levels = rec::default_levels();
  DG_CHECK_EQ(levels.size(), static_cast<std::size_t>(5));
  DG_CHECK_EQ(catalog.levels.size(), levels.size());

  struct AdvanceCase {
    int level;
    std::vector<std::string> owned_assets;
    int wins;
    bool approval;
  };
  const std::vector<AdvanceCase> cases = {
      {1, {}, 0, false},
      {1, {"DA_KeyItem_Silver"}, 0, false},
      {2, {"DA_KeyItem_Gold"}, 0, false},
      {2, {"DA_KeyItem_Silver"}, 0, false},
      {3, {"DA_KeyItem_GoddessFragment"}, 0, true},
      {3, {"DA_KeyItem_GoddessFragment"}, 2, true},
      {3, {"DA_KeyItem_GoddessFragment"}, 3, false},
      {3, {"DA_KeyItem_GoddessFragment"}, 3, true},
      {3, {}, 3, true},
      {3, {"DA_KeyItem_GoddessFragment"}, 0, false},
      {4, {}, 2, false},
      {4, {}, 3, false},
      {4, {"DA_KeyItem_Silver"}, 3, true},
      {5, {}, 98, false},
      {5, {}, 99, false},
  };
  for (const AdvanceCase& c : cases) {
    rec::SearchState sm;
    sm.script_approval = c.approval;
    for (const std::string& asset : c.owned_assets) {
      sm.owned.push_back(key_id_for_asset(asset));
    }
    rec::GameProgress prog;
    prog.current_level = c.level;
    prog.win_count = c.wins;
    const bool expected = rec::evaluate_advance_condition(levels, sm, prog, 0);

    LevelProgress progress;
    progress.level_win_count = c.wins;
    progress.script_approved = c.approval;
    for (const std::string& asset : c.owned_assets) {
      progress.owned_key_items.push_back(asset);
    }
    const LevelAdvanceDecision actual = check_level_advance(catalog, c.level, progress,
                                                            ScoringHooks{});
    DG_CHECK(actual.level_found);
    DG_CHECK(actual.resolved);
    DG_CHECK_EQ(actual.conditions_satisfied, expected);
    DG_CHECK_EQ(actual.can_advance,
                expected && catalog.find_level_def(c.level + 1) != nullptr);
  }

  // Explicit recovered U15 semantics: approval bypasses win count, and keys
  // are always required.
  LevelProgress l3_approval_only;
  l3_approval_only.owned_key_items = {"DA_KeyItem_GoddessFragment"};
  l3_approval_only.level_win_count = 0;
  l3_approval_only.script_approved = true;
  const LevelAdvanceDecision approval_ok = check_level_advance(catalog, 3, l3_approval_only,
                                                               ScoringHooks{});
  DG_CHECK(approval_ok.conditions_satisfied);
  DG_CHECK(approval_ok.can_advance);
  DG_CHECK(approval_ok.insufficient_level_wins);  // raw diagnostic only
  l3_approval_only.owned_key_items.clear();
  DG_CHECK(!check_level_advance(catalog, 3, l3_approval_only, ScoringHooks{}).can_advance);

  LevelProgress l4;
  l4.level_win_count = 2;
  DG_CHECK(!check_level_advance(catalog, 4, l4, ScoringHooks{}).can_advance);
  l4.level_win_count = 3;
  DG_CHECK(check_level_advance(catalog, 4, l4, ScoringHooks{}).can_advance);
  LevelProgress l5;
  l5.level_win_count = 99;
  const LevelAdvanceDecision last = check_level_advance(catalog, 5, l5, ScoringHooks{});
  DG_CHECK(last.conditions_satisfied);
  DG_CHECK(last.at_max_level);
  DG_CHECK(!last.can_advance);
  const LevelAdvanceDecision missing = check_level_advance(catalog, 9, l5, ScoringHooks{});
  DG_CHECK(!missing.level_found);
  DG_CHECK(!missing.can_advance);

  // Key items lost on level start: recovered remove_key_item erases every
  // duplicate occurrence.
  {
    const std::vector<std::string> owned_assets = {
        "DA_KeyItem_Silver", "DA_KeyItem_Silver", "DA_KeyItem_Gold",
        "DA_KeyItem_GoddessFragment"};
    rec::SearchState sm;
    for (const std::string& asset : owned_assets) {
      sm.owned.push_back(key_id_for_asset(asset));
    }
    std::vector<std::string> expected_changed_ids;
    for (const std::string& lost_id : levels[2].key_items_lost_on_level_start) {
      if (rec::remove_key_item(sm, lost_id)) {
        expected_changed_ids.push_back(lost_id);
      }
    }
    std::vector<std::string_view> owned_views(owned_assets.begin(), owned_assets.end());
    const KeyItemTransitionResult lost =
        apply_level_start_key_items(catalog, 3, owned_views);
    DG_CHECK_EQ(lost.changed_items.size(), expected_changed_ids.size());
    DG_CHECK_EQ(lost.owned_after.size(), sm.owned.size());
    for (std::size_t i = 0; i < std::min(lost.owned_after.size(), sm.owned.size()); ++i) {
      DG_CHECK_EQ(key_id_for_asset(lost.owned_after[i]), sm.owned[i]);
    }
    for (std::size_t i = 0; i < std::min(lost.changed_items.size(), expected_changed_ids.size()); ++i) {
      DG_CHECK_EQ(key_id_for_asset(lost.changed_items[i]), expected_changed_ids[i]);
    }
    DG_CHECK_EQ(lost.owned_after.size(), static_cast<std::size_t>(1));
    if (!lost.owned_after.empty()) {
      DG_CHECK_EQ(std::string(lost.owned_after[0]), "DA_KeyItem_GoddessFragment");
    }
    DG_CHECK_EQ(lost.changed_items.size(), static_cast<std::size_t>(2));
    DG_CHECK_EQ(lost.events.size(), static_cast<std::size_t>(1));
  }
  {
    const std::vector<std::string_view> owned = {"DA_KeyItem_Silver",
                                                 "DA_KeyItem_GoddessFragment"};
    const KeyItemTransitionResult lost = apply_level_start_key_items(catalog, 3, owned);
    DG_CHECK_EQ(lost.changed_items.size(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(lost.owned_after.size(), static_cast<std::size_t>(1));
    if (!lost.changed_items.empty()) {
      DG_CHECK_EQ(std::string(lost.changed_items[0]), "DA_KeyItem_Silver");
    }
  }

  // Key items returned on win: exact LevelWinCount equality.
  for (int win_count : {1, 2, 3, 4}) {
    rec::GameProgress prog;
    prog.current_level = 3;
    prog.win_count = win_count;
    prog.round_index = 0;
    prog.cleared_round = 0;
    const std::vector<std::string> returnable =
        rec::get_returnable_key_items_on_current_win(levels, prog);
    const std::vector<std::string_view> owned = {"DA_KeyItem_GoddessFragment"};
    const KeyItemTransitionResult returned =
        key_items_returned_on_win(catalog, 3, win_count, owned);
    std::vector<std::string> expected_new;
    for (const std::string& id : returnable) {
      const std::string asset = asset_for_key_id(id);
      if (std::find(owned.begin(), owned.end(), std::string_view(asset)) == owned.end()) {
        expected_new.push_back(asset);
      }
    }
    DG_CHECK_EQ(returned.changed_items.size(), expected_new.size());
    for (std::size_t i = 0; i < std::min(returned.changed_items.size(), expected_new.size()); ++i) {
      DG_CHECK_EQ(std::string(returned.changed_items[i]), expected_new[i]);
    }
  }
  const KeyItemTransitionResult win2 =
      key_items_returned_on_win(catalog, 3, 2, {"DA_KeyItem_GoddessFragment"});
  DG_CHECK(win2.changed_items.empty());
  const KeyItemTransitionResult win3 =
      key_items_returned_on_win(catalog, 3, 3, {"DA_KeyItem_GoddessFragment"});
  DG_CHECK_EQ(win3.changed_items.size(), static_cast<std::size_t>(2));
  if (win3.changed_items.size() == 2) {
    DG_CHECK_EQ(std::string(win3.changed_items[0]), "DA_KeyItem_Silver");
    DG_CHECK_EQ(std::string(win3.changed_items[1]), "DA_KeyItem_Gold");
  }
  const KeyItemTransitionResult win3_partial =
      key_items_returned_on_win(catalog, 3, 3,
                                {"DA_KeyItem_GoddessFragment", "DA_KeyItem_Silver"});
  DG_CHECK_EQ(win3_partial.changed_items.size(), static_cast<std::size_t>(1));
  if (!win3_partial.changed_items.empty()) {
    DG_CHECK_EQ(std::string(win3_partial.changed_items[0]), "DA_KeyItem_Gold");
  }
  const KeyItemTransitionResult win4 =
      key_items_returned_on_win(catalog, 3, 4, {"DA_KeyItem_GoddessFragment"});
  DG_CHECK(win4.changed_items.empty());
  DG_CHECK(win4.events.empty());
}

DG_TEST(p16_agent47_trick_rank_parity) {
  const rec::SkillItem* skill1 = rec::default_skill_item(1);
  const rec::SkillItem* skill9 = rec::default_skill_item(9);
  DG_CHECK(skill1 != nullptr);
  DG_CHECK(skill9 != nullptr);
  if (skill1 == nullptr || skill9 == nullptr) {
    return;
  }
  DG_CHECK_EQ(skill1->asset, "DA_SkillItemV2_0001");
  DG_CHECK_EQ(skill9->asset, "DA_SkillItemV2_0009");
  DG_CHECK_EQ(skill1->mode, 0);
  DG_CHECK_EQ(skill9->mode, 1);

  const ScoringCatalog& catalog = default_catalog();
  DG_CHECK_EQ(catalog.tricks.size(), static_cast<std::size_t>(10));

  struct ThresholdCase {
    int skill_id;
    int alcohol_max;
    std::vector<int> expected;
  };
  const std::vector<ThresholdCase> threshold_cases = {
      {1, 20, {1, 13, 25, 37}}, {9, 20, {16, 17, 18, 19}},
      {9, 10, {6, 7, 8, 9}},    {9, 0, {0, 0, 0, 0}},
      {9, 5, {1, 2, 3, 4}},     {1, 0, {1, 13, 25, 37}},
  };
  for (const ThresholdCase& c : threshold_cases) {
    const rec::SkillItem* item = rec::default_skill_item(c.skill_id);
    DG_CHECK(item != nullptr);
    if (item == nullptr) {
      continue;
    }
    const std::array<long long, 4> expected =
        rec::build_rank_thresholds(*item, c.alcohol_max);
    const RankThresholdResult actual =
        trick_rank_thresholds(c.skill_id, c.alcohol_max, catalog, ScoringHooks{});
    DG_CHECK(actual.resolved);
    std::vector<int> expected_ints;
    for (long long v : expected) {
      expected_ints.push_back(static_cast<int>(v));
    }
    DG_CHECK(actual.thresholds == expected_ints);
    DG_CHECK(ints_are(actual.thresholds, {c.expected[0], c.expected[1], c.expected[2], c.expected[3]}));
    DG_CHECK_EQ(actual.offset_mode, (item->mode & 0xFF) == 1);
  }
  const RankThresholdResult unknown =
      trick_rank_thresholds(99, 20, catalog, ScoringHooks{});
  DG_CHECK(!unknown.resolved);
  DG_CHECK(unknown.thresholds.empty());

  // Effective rank parity (stored rank 3 = max).
  for (int current = -5; current <= 50; ++current) {
    const int expected = static_cast<int>(rec::get_effective_trick_rank(
        true, skill1, 3, true, true, true, true, true, true, current, 20, 1.0, 0));
    const TrickRankResult actual = evaluate_trick_rank(1, current, 20, catalog, ScoringHooks{});
    DG_CHECK(actual.resolved);
    DG_CHECK_EQ(actual.rank, expected);
    if (actual.rank >= 0 && actual.rank < 4) {
      DG_CHECK_EQ(actual.required_threshold, actual.thresholds[static_cast<std::size_t>(actual.rank)]);
    }
  }
  const std::vector<std::pair<int, int>> skill1_expected = {
      {0, 0}, {1, 0}, {12, 0}, {13, 1}, {24, 1}, {25, 2}, {36, 2}, {37, 3}, {999, 3}};
  for (const auto& p : skill1_expected) {
    const TrickRankResult r = evaluate_trick_rank(1, p.first, 20);
    DG_CHECK_EQ(r.rank, p.second);
    DG_CHECK(r.resolved);
  }
  const std::vector<std::pair<int, int>> skill9_expected = {
      {15, 0}, {16, 0}, {17, 1}, {18, 2}, {19, 3}, {50, 3}};
  for (const auto& p : skill9_expected) {
    const int expected = static_cast<int>(rec::get_effective_trick_rank(
        true, skill9, 3, true, true, true, true, true, true, p.first, 20, 1.0, 0));
    const TrickRankResult actual = evaluate_trick_rank(9, p.first, 20);
    DG_CHECK_EQ(expected, p.second);
    DG_CHECK_EQ(actual.rank, p.second);
    DG_CHECK(actual.resolved);
  }
  const TrickRankResult missing_trick = evaluate_trick_rank(99, 50, 20);
  DG_CHECK_EQ(missing_trick.rank, -1);
  DG_CHECK(!missing_trick.resolved);

  // Hooks: threshold-only hook drives the default rank scan; rank hook gets the
  // recovered reference rank.
  ScoringHooks threshold_only;
  threshold_only.trick_rank_thresholds = [](const TrickRankDef&, int) {
    return std::vector<int>{10, 20, 30, 40};
  };
  const TrickRankResult hooked_thresholds =
      evaluate_trick_rank(1, 25, 20, catalog, threshold_only);
  DG_CHECK_EQ(hooked_thresholds.rank, 1);
  DG_CHECK_EQ(hooked_thresholds.required_threshold, 20);
  DG_CHECK(hooked_thresholds.resolved);

  bool hook_seen = false;
  ScoringHooks rank_hooks;
  rank_hooks.trick_rank = [&hook_seen](const TrickRankDef& trick, int intoxication,
                                       const std::vector<int>& thresholds,
                                       int reference_rank) {
    hook_seen = (trick.skill_id == 1 && intoxication == 13 && thresholds.size() == 4 &&
                 reference_rank == 1);
    return 2;
  };
  const TrickRankResult hooked_rank =
      evaluate_trick_rank(1, 13, 20, catalog, rank_hooks);
  DG_CHECK(hook_seen);
  DG_CHECK(hooked_rank.resolved);
  DG_CHECK_EQ(hooked_rank.rank, 2);
  DG_CHECK_EQ(hooked_rank.required_threshold, 25);
}

DG_TEST(p16_agent47_growth_gauge_and_transition_parity) {
  const ScoringCatalog& catalog = default_catalog();
  const rec::Rule rule;
  const std::vector<rec::PlayerLevelRow>& rows = rec::default_level_rows();

  GrowthGauge gauge(catalog, Difficulty::Normal, 0, 1, ScoringHooks{});
  DG_CHECK(!gauge.cumulative_table_hypothesis());
  const std::vector<long long> normal_table =
      rec::get_cumulative_xp_table(&rows, 0, &rule);
  DG_CHECK_EQ(gauge.need_total_xp().size(), normal_table.size());
  for (std::size_t i = 0; i < std::min(gauge.need_total_xp().size(), normal_table.size()); ++i) {
    DG_CHECK_EQ(gauge.need_total_xp()[i], static_cast<int>(normal_table[i]));
  }
  DG_CHECK_EQ(gauge.max_level(), static_cast<int>(rec::max_player_level(&rows, &rule)));
  DG_CHECK_EQ(gauge.state().next_xp, 30);

  gauge.set_xp_table_difficulty(Difficulty::Hard, ScoringHooks{});
  const std::vector<long long> hard_table =
      rec::get_cumulative_xp_table(&rows, 1, &rule);
  DG_CHECK_EQ(gauge.need_total_xp().size(), hard_table.size());
  for (std::size_t i = 0; i < std::min(gauge.need_total_xp().size(), hard_table.size()); ++i) {
    DG_CHECK_EQ(gauge.need_total_xp()[i], static_cast<int>(hard_table[i]));
  }
  DG_CHECK_EQ(gauge.state().next_xp, 33);  // Hard xp_to_this_level[2] = 33

  // End-to-end growth transition uses the recovered diff/status rows.
  GrowthTransitionInput single;
  single.difficulty = Difficulty::Normal;
  single.total_xp_before = 0;
  single.player_level_before = 1;
  single.run_alcohol_consumed = 10;
  const GrowthTransitionResult plain = simulate_growth_transition(catalog, single);
  DG_CHECK(plain.ok);
  DG_CHECK_EQ(plain.battle_xp.xp_granted, 10);
  DG_CHECK_EQ(plain.battle_xp.total_xp_after, 10);
  DG_CHECK_EQ(plain.battle_xp.level_after, 1);
  DG_CHECK_EQ(plain.status_items.size(), static_cast<std::size_t>(4));

  GrowthTransitionInput up_input;
  up_input.difficulty = Difficulty::Normal;
  up_input.total_xp_before = 28;
  up_input.player_level_before = 1;
  up_input.run_alcohol_consumed = 2;
  const GrowthTransitionResult up = simulate_growth_transition(catalog, up_input);
  DG_CHECK(up.ok);
  DG_CHECK_EQ(up.battle_xp.level_after, 2);
  const JsonValue expected_1_2 = rec::make_level_up_param_diff(rows[0], rows[1]);
  DG_CHECK_EQ(up.level_up_diffs.size(), expected_1_2.as_array().size());
  DG_CHECK_EQ(up.level_up_diffs.size(), static_cast<std::size_t>(2));
  for (std::size_t i = 0; i < std::min(up.level_up_diffs.size(), expected_1_2.as_array().size()); ++i) {
    DG_CHECK_EQ(std::string(up.level_up_diffs[i].parameter_name),
                expected_1_2.as_array()[i].find("field")->as_string());
    int old_v = 0;
    int new_v = 0;
    DG_CHECK(expected_1_2.as_array()[i].find("old_value")->as_int(old_v));
    DG_CHECK(expected_1_2.as_array()[i].find("new_value")->as_int(new_v));
    DG_CHECK_EQ(up.level_up_diffs[i].old_value, old_v);
    DG_CHECK_EQ(up.level_up_diffs[i].new_value, new_v);
  }
  DG_CHECK_EQ(up.status_items.size(), static_cast<std::size_t>(4));

  GrowthTransitionInput skip_input;
  skip_input.difficulty = Difficulty::Normal;
  skip_input.total_xp_before = 0;
  skip_input.player_level_before = 1;
  skip_input.run_alcohol_consumed = 70;
  skip_input.skip = true;
  skip_input.challenge_choice_only = true;
  const GrowthTransitionResult skipped = simulate_growth_transition(catalog, skip_input);
  DG_CHECK(skipped.ok);
  DG_CHECK_EQ(skipped.battle_xp.level_after, 3);
  const JsonValue expected_1_3 = rec::make_level_up_param_diff(rows[0], rows[2]);
  DG_CHECK_EQ(skipped.level_up_diffs.size(), expected_1_3.as_array().size());
  DG_CHECK_EQ(skipped.status_items.size(), static_cast<std::size_t>(4));

  GrowthTransitionInput hard_input;
  hard_input.difficulty = Difficulty::Hard;
  hard_input.total_xp_before = 0;
  hard_input.player_level_before = 1;
  hard_input.run_alcohol_consumed = 33;
  const GrowthTransitionResult hard = simulate_growth_transition(catalog, hard_input);
  DG_CHECK(hard.ok);
  DG_CHECK_EQ(hard.battle_xp.level_after, 2);
  DG_CHECK_EQ(hard.battle_xp.total_xp_after, 33);
  DG_CHECK_EQ(hard.gauge_after.next_xp, 38);
}

int main() { return run_gameplay_test_suite("dg_p16_agent47_scoring_facade"); }
