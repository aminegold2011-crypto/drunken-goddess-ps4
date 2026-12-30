// p87 agent-43 standalone conformance test for the recovered Fam/level
// runtime-state module (src/gameplay/p87_agent43_fam_level_state.{h,cpp}).
//
// It loads analysis/gameplay/p87_agent43_level_state_vectors.json (generated
// from the hash-pinned cooked DA_GameLevel_01..05 export by
// tools/gameplay/p87_agent43_level_state_vectors.py) and checks:
//   * the embedded cooked cost table and per-level/round data against both the
//     generated vectors and fam::recovered_game_levels();
//   * GetActiveDifficultyModifiers, ResolveGameLevelByIndex, GetRoundData,
//     GetRoundCostBase, GetCurrentFamTableLevel, ResolveCurrentFamTableLevel,
//     GetCurrentFamAlcoholMax, GetSingleChangeCost, GetComboChangeCost;
//   * GetRerollCost sequences (D1 native cache write-back, free rerolls,
//     epoch/round/base/price-scale variants);
//   * GetFamRuleChangeCost + PayFamRuleChangeCost sequences (D2/D3/D4:
//     table-level selection, lookup-hit fixed cost, combo-miss -> base
//     escalation, epoch reset, coin clamping, int32 overflow).
//
// Build/run from the repository root (no CMake edit required):
//   clang++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -I. -Isrc \
//     tests/gameplay/p87_agent43_fam_level_state_test.cpp \
//     src/gameplay/p87_agent43_fam_level_state.cpp \
//     src/gameplay/fam_skill_runtime.cpp src/text/json_lite.cpp \
//     src/text/utf8.cpp -o build/p87_agent43_test.exe
//   build/p87_agent43_test.exe
// Optional argv[1] overrides the vectors path.
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iostream>
#include <limits>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#include "gameplay/fam_skill_runtime.h"
#include "gameplay/p87_agent43_fam_level_state.h"
#include "text/json_lite.h"

namespace {

namespace fam = dg::gameplay::fam;
namespace ns = dg::gameplay::fam::p87_agent43;
using dg::text::JsonValue;

std::uint64_t g_checks = 0;
std::uint64_t g_failures = 0;
constexpr std::uint64_t kMaxPrintedFailures = 60;

void fail(const std::string& what) {
  ++g_failures;
  if (g_failures <= kMaxPrintedFailures) {
    std::cerr << "FAIL: " << what << "\n";
  }
}

void expect(bool condition, const std::string& what) {
  ++g_checks;
  if (!condition) {
    fail(what);
  }
}

template <typename A, typename B>
void expect_eq(const A& actual, const B& expected, const std::string& what) {
  ++g_checks;
  if (!(actual == expected)) {
    std::ostringstream os;
    os << what << ": got " << actual << " expected " << expected;
    fail(os.str());
  }
}

void expect_close(double actual, double expected, double tolerance,
                  const std::string& what) {
  ++g_checks;
  if (!(std::fabs(actual - expected) <= tolerance)) {
    std::ostringstream os;
    os.precision(17);
    os << what << ": got " << actual << " expected " << expected;
    fail(os.str());
  }
}

void expect_float_bits(float actual, float expected, const std::string& what) {
  ++g_checks;
  std::uint32_t a = 0;
  std::uint32_t b = 0;
  std::memcpy(&a, &actual, sizeof(a));
  std::memcpy(&b, &expected, sizeof(b));
  if (a != b) {
    std::ostringstream os;
    os << what << ": float bits 0x" << std::hex << a << " expected 0x" << b
       << " (" << std::dec << actual << " vs " << expected << ")";
    fail(os.str());
  }
}

[[noreturn]] void bad_json(const std::string& message) {
  throw std::runtime_error("p87_agent43 vectors: " + message);
}

const JsonValue& member(const JsonValue& object, const char* key) {
  if (!object.is_object()) {
    bad_json(std::string("expected object while reading '") + key + "'");
  }
  const JsonValue* value = object.find(key);
  if (value == nullptr) {
    bad_json(std::string("missing key '") + key + "'");
  }
  return *value;
}

const JsonValue& at(const JsonValue& array, std::size_t index) {
  if (!array.is_array()) {
    bad_json("expected array");
  }
  if (index >= array.array_items.size()) {
    bad_json("array index out of range");
  }
  return array.array_items[index];
}

int jint(const JsonValue& value) {
  if (!value.is_number()) {
    bad_json("expected integer number");
  }
  const double n = value.number_value;
  if (std::floor(n) != n || n < -2147483648.0 || n > 2147483647.0) {
    bad_json("number is not an exact int32");
  }
  return static_cast<int>(n);
}

double jnum(const JsonValue& value) {
  if (!value.is_number()) {
    bad_json("expected number");
  }
  return value.number_value;
}

bool jbool(const JsonValue& value) {
  if (!value.is_bool()) {
    bad_json("expected bool");
  }
  return value.bool_value;
}

std::string jstr(const JsonValue& value) {
  if (!value.is_string()) {
    bad_json("expected string");
  }
  return value.string_value;
}

int opt_int(const JsonValue& object, const char* key, int fallback) {
  const JsonValue* value = object.find(key);
  return value == nullptr ? fallback : jint(*value);
}

bool opt_bool(const JsonValue& object, const char* key, bool fallback) {
  const JsonValue* value = object.find(key);
  return value == nullptr ? fallback : jbool(*value);
}

float opt_float(const JsonValue& object, const char* key, float fallback) {
  const JsonValue* value = object.find(key);
  return value == nullptr ? fallback
                          : static_cast<float>(jnum(*value));
}

int wrap_add_one(int value) {
  const std::uint32_t u = static_cast<std::uint32_t>(value) + 1u;
  std::int32_t out = 0;
  std::memcpy(&out, &u, sizeof(out));
  return out;
}

ns::LevelRuntimeState parse_state(const JsonValue& object) {
  if (!object.is_object()) {
    bad_json("state is not an object");
  }
  ns::LevelRuntimeState s;
  s.game_level_index = opt_int(object, "game_level_index", s.game_level_index);
  s.round_index = opt_int(object, "round_index", s.round_index);
  s.end_round_one_based =
      opt_int(object, "end_round_one_based", s.end_round_one_based);
  s.end_round_flag = opt_bool(object, "end_round_flag", s.end_round_flag);
  s.table_level_threshold =
      opt_int(object, "table_level_threshold", s.table_level_threshold);
  s.hard_flag = opt_bool(object, "hard_flag", s.hard_flag);
  s.epoch = opt_int(object, "epoch", s.epoch);
  s.price_scale = opt_float(object, "price_scale", s.price_scale);
  s.selected_item_id =
      opt_int(object, "selected_item_id", s.selected_item_id);
  s.selected_partner_id =
      opt_int(object, "selected_partner_id", s.selected_partner_id);
  s.selected_is_combo =
      opt_bool(object, "selected_is_combo", s.selected_is_combo);
  s.selected_combo_cost =
      opt_int(object, "selected_combo_cost", s.selected_combo_cost);
  s.change_epoch_cache =
      opt_int(object, "change_epoch_cache", s.change_epoch_cache);
  s.change_count = opt_int(object, "change_count", s.change_count);
  s.reroll_epoch_cache =
      opt_int(object, "reroll_epoch_cache", s.reroll_epoch_cache);
  s.reroll_cached_max =
      opt_int(object, "reroll_cached_max", s.reroll_cached_max);
  s.free_reroll_base =
      opt_int(object, "free_reroll_base", s.free_reroll_base);
  s.free_reroll_bonus =
      opt_int(object, "free_reroll_bonus", s.free_reroll_bonus);
  s.manager_present = opt_bool(object, "manager_present", s.manager_present);
  s.manager_level_count =
      opt_int(object, "manager_level_count", s.manager_level_count);
  return s;
}

std::string ctx_of(const std::string& group, const std::string& name,
                   std::size_t index) {
  std::ostringstream os;
  os << group << "[" << index << "]";
  if (!name.empty()) {
    os << "(" << name << ")";
  }
  return os.str();
}

void check_reroll_result(const ns::RerollCostResult& actual,
                         const JsonValue& expected, const std::string& ctx) {
  expect_eq(actual.cost, jint(member(expected, "cost")), ctx + ".cost");
  expect_eq(actual.base_cost, jint(member(expected, "base_cost")),
            ctx + ".base_cost");
  expect_eq(actual.count, jint(member(expected, "count")), ctx + ".count");
  expect_eq(actual.delta, jint(member(expected, "delta")), ctx + ".delta");
  expect_eq(actual.free_count, jint(member(expected, "free_count")),
            ctx + ".free_count");
  expect_eq(actual.effective_count, jint(member(expected, "effective_count")),
            ctx + ".effective_count");
  expect_eq(actual.epoch_cache_after,
            jint(member(expected, "epoch_cache_after")),
            ctx + ".epoch_cache_after");
  expect_eq(actual.cached_max_after,
            jint(member(expected, "cached_max_after")),
            ctx + ".cached_max_after");
  expect_float_bits(actual.reroll_multiplier,
                    static_cast<float>(jnum(member(expected, "reroll_multiplier"))),
                    ctx + ".reroll_multiplier");
}

void check_rule_fields(const ns::RuleChangeCostResult& actual,
                       const JsonValue& expected, const std::string& ctx,
                       bool check_change_count) {
  expect_eq(actual.cost, jint(member(expected, "cost")), ctx + ".cost");
  expect_eq(actual.used_combo_branch,
            jbool(member(expected, "used_combo_branch")),
            ctx + ".used_combo_branch");
  expect_eq(actual.used_combo_lookup,
            jbool(member(expected, "used_combo_lookup")),
            ctx + ".used_combo_lookup");
  expect_eq(actual.used_single_lookup,
            jbool(member(expected, "used_single_lookup")),
            ctx + ".used_single_lookup");
  expect_eq(actual.used_base_escalation,
            jbool(member(expected, "used_base_escalation")),
            ctx + ".used_base_escalation");
  expect_eq(actual.lookup_cost, jint(member(expected, "lookup_cost")),
            ctx + ".lookup_cost");
  expect_eq(actual.base_cost, jint(member(expected, "base_cost")),
            ctx + ".base_cost");
  expect_eq(actual.escalation_count,
            jint(member(expected, "escalation_count")),
            ctx + ".escalation_count");
  if (check_change_count) {
    expect_eq(actual.change_count_after,
              jint(member(expected, "change_count_after")),
              ctx + ".change_count_after");
  }
  expect_eq(actual.change_epoch_after,
            jint(member(expected, "change_epoch_after")),
            ctx + ".change_epoch_after");
  expect_eq(actual.level_index_used,
            jint(member(expected, "level_index_used")),
            ctx + ".level_index_used");
  expect_float_bits(actual.price_scale,
                    static_cast<float>(jnum(member(expected, "price_scale"))),
                    ctx + ".price_scale");
  expect_float_bits(
      actual.change_multiplier,
      static_cast<float>(jnum(member(expected, "change_multiplier"))),
      ctx + ".change_multiplier");
}

void check_state_mutations_equal(const ns::LevelRuntimeState& a,
                                 const ns::LevelRuntimeState& b,
                                 const std::string& ctx) {
  expect_eq(a.reroll_epoch_cache, b.reroll_epoch_cache,
            ctx + ".reroll_epoch_cache");
  expect_eq(a.reroll_cached_max, b.reroll_cached_max,
            ctx + ".reroll_cached_max");
  expect_eq(a.change_epoch_cache, b.change_epoch_cache,
            ctx + ".change_epoch_cache");
  expect_eq(a.change_count, b.change_count, ctx + ".change_count");
}

void check_difficulty_modifiers(const ns::DifficultyModifiers& actual,
                                const JsonValue& expected,
                                const std::string& ctx) {
  expect_float_bits(
      actual.drink_reroll_cost_multiplier,
      static_cast<float>(jnum(member(expected, "drink_reroll_cost_multiplier"))),
      ctx + ".drink_reroll_cost_multiplier");
  expect_float_bits(
      actual.fam_rule_change_cost_multiplier,
      static_cast<float>(
          jnum(member(expected, "fam_rule_change_cost_multiplier"))),
      ctx + ".fam_rule_change_cost_multiplier");
  expect_float_bits(
      actual.trick_use_coin_cost_multiplier,
      static_cast<float>(
          jnum(member(expected, "trick_use_coin_cost_multiplier"))),
      ctx + ".trick_use_coin_cost_multiplier");
  expect_float_bits(
      actual.fam_alcohol_max_multiplier,
      static_cast<float>(jnum(member(expected, "fam_alcohol_max_multiplier"))),
      ctx + ".fam_alcohol_max_multiplier");

  const JsonValue& ignore = member(expected, "ignore_alcohol_condition_ids");
  if (!ignore.is_array()) {
    bad_json("ignore_alcohol_condition_ids not array");
  }
  expect_eq(actual.ignore_alcohol_condition_ids.size(),
            ignore.array_items.size(),
            ctx + ".ignore_alcohol_condition_ids.size");
  for (std::size_t i = 0;
       i < actual.ignore_alcohol_condition_ids.size() &&
       i < ignore.array_items.size();
       ++i) {
    expect_eq(actual.ignore_alcohol_condition_ids[i],
              jint(ignore.array_items[i]),
              ctx + ".ignore_alcohol_condition_ids[" + std::to_string(i) +
                  "]");
  }

  const JsonValue& combo =
      member(expected, "combo_weight_multipliers");
  if (!combo.is_array()) {
    bad_json("combo_weight_multipliers not array");
  }
  expect_eq(actual.combo_weight_multipliers.size(), combo.array_items.size(),
            ctx + ".combo_weight_multipliers.size");
  for (const JsonValue& entry : combo.array_items) {
    expect(entry.is_array() && entry.array_items.size() == 2,
           ctx + ".combo_weight_multipliers entry pair");
    if (!entry.is_array() || entry.array_items.size() != 2) {
      continue;
    }
    const int id = jint(entry.array_items[0]);
    const float mult = static_cast<float>(jnum(entry.array_items[1]));
    auto it = actual.combo_weight_multipliers.find(id);
    expect(it != actual.combo_weight_multipliers.end(),
           ctx + ".combo_weight_multipliers has id " + std::to_string(id));
    if (it != actual.combo_weight_multipliers.end()) {
      expect_float_bits(it->second, mult,
                        ctx + ".combo_weight_multipliers[" +
                            std::to_string(id) + "]");
    }
  }
}

void check_levels_and_costs(const JsonValue& doc) {
  const JsonValue& levels = member(doc, "levels");
  const JsonValue& cost_json = member(doc, "cooked_costs");
  if (!levels.is_array() || !cost_json.is_array()) {
    bad_json("levels/cooked_costs not arrays");
  }
  const auto& recovered = fam::recovered_game_levels();
  const auto& cooked = ns::cooked_level_costs();
  expect_eq(levels.array_items.size(), recovered.size(),
            "levels.size == recovered_game_levels().size");
  expect_eq(cost_json.array_items.size(), cooked.size(),
            "cooked_costs.size == cooked_level_costs().size");
  expect_eq(recovered.size(), static_cast<std::size_t>(5), "5 levels");

  std::size_t total_rounds = 0;
  std::size_t total_items = 0;
  std::size_t total_combos = 0;
  std::size_t total_random = 0;
  std::size_t total_overrides = 0;

  for (std::size_t i = 0; i < recovered.size(); ++i) {
    const JsonValue& lvj = at(levels, i);
    const JsonValue& cj = at(cost_json, i);
    const fam::RecoveredGameLevel& lv = recovered[i];
    const std::string ctx = "levels[" + std::to_string(i) + "](" +
                            lv.name + ")";
    expect_eq(lv.name, jstr(member(lvj, "name")), ctx + ".name");
    expect_eq(lv.level_index, jint(member(lvj, "level_index")),
              ctx + ".level_index");
    expect_eq(lv.reroll_cost_base, jint(member(lvj, "reroll_cost_base")),
              ctx + ".reroll_cost_base");
    // json_lite.cpp accumulates fractional digits as digit*0.1+digit*0.01+...
    // (0.7 -> 0.7000000000000001), so compare with double tolerance.
    expect_close(lv.fam_skill_combo_base_chance,
                 jnum(member(lvj, "fam_skill_combo_base_chance")), 1e-12,
                 ctx + ".fam_skill_combo_base_chance");
    expect_eq(lv.fam_skill_combos_count,
              jint(member(lvj, "fam_skill_combos_count")),
              ctx + ".fam_skill_combos_count");
    expect_eq(lv.random_pair_combos,
              jint(member(lvj, "random_pair_combos")),
              ctx + ".random_pair_combos");
    expect_eq(lv.random_fam_skill_pair_cost_percent,
              jint(member(lvj, "random_fam_skill_pair_cost_percent")),
              ctx + ".random_fam_skill_pair_cost_percent");

    const JsonValue& ids = member(lvj, "fam_skill_item_ids");
    expect_eq(ids.array_items.size(), lv.fam_skill_item_ids.size(),
              ctx + ".fam_skill_item_ids.size");
    for (std::size_t k = 0;
         k < ids.array_items.size() && k < lv.fam_skill_item_ids.size(); ++k) {
      expect_eq(lv.fam_skill_item_ids[k], jint(ids.array_items[k]),
                ctx + ".fam_skill_item_ids[" + std::to_string(k) + "]");
    }

    const JsonValue& rounds = member(lvj, "rounds");
    expect_eq(jint(member(lvj, "round_count")),
              static_cast<int>(lv.rounds.size()),
              ctx + ".round_count");
    expect_eq(rounds.array_items.size(), lv.rounds.size(),
              ctx + ".rounds.size");
    total_rounds += lv.rounds.size();
    for (std::size_t r = 0;
         r < rounds.array_items.size() && r < lv.rounds.size(); ++r) {
      const JsonValue& rj = rounds.array_items[r];
      const fam::RecoveredGameLevelRound& rr = lv.rounds[r];
      const std::string rctx = ctx + ".rounds[" + std::to_string(r) + "]";
      expect_eq(rr.internal_level, jint(member(rj, "internal_level")),
                rctx + ".internal_level");
      expect_eq(rr.fam_table_level, jint(member(rj, "fam_table_level")),
                rctx + ".fam_table_level");
      expect_eq(rr.fam_alcohol_max, jint(member(rj, "fam_alcohol_max")),
                rctx + ".fam_alcohol_max");
      expect_eq(rr.reroll_cost_base_override,
                jint(member(rj, "reroll_cost_base_override")),
                rctx + ".reroll_cost_base_override");
      if (rr.reroll_cost_base_override > 0) {
        ++total_overrides;
      }
    }

    // Embedded cooked cost table vs JSON and recovered level.
    expect(i < cooked.size(), "cooked_level_costs has index");
    if (i < cooked.size()) {
      const ns::CookedLevelCosts& cost = cooked[i];
      const std::string cctx = "cooked_costs[" + std::to_string(i) + "]";
      expect_eq(cost.level_index, jint(member(cj, "level_index")),
                cctx + ".level_index");
      expect_eq(cost.level_index, lv.level_index, cctx + ".level_index match");
      expect_eq(cost.name, jstr(member(cj, "name")), cctx + ".name");
      expect_eq(cost.name, lv.name, cctx + ".name match");

      const JsonValue& items = member(cj, "items");
      expect_eq(items.array_items.size(), cost.items.size(),
                cctx + ".items.size");
      expect_eq(cost.items.size(), lv.fam_skill_item_ids.size(),
                cctx + ".items.size == recovered ids");
      for (std::size_t k = 0;
           k < items.array_items.size() && k < cost.items.size(); ++k) {
        const JsonValue& ij = items.array_items[k];
        expect_eq(cost.items[k].item_id, jint(member(ij, "item_id")),
                  cctx + ".items[" + std::to_string(k) + "].item_id");
        expect_eq(cost.items[k].change_cost, jint(member(ij, "change_cost")),
                  cctx + ".items[" + std::to_string(k) + "].change_cost");
        if (k < lv.fam_skill_item_ids.size()) {
          expect_eq(cost.items[k].item_id, lv.fam_skill_item_ids[k],
                    cctx + ".items[" + std::to_string(k) + "].id match");
        }
      }
      total_items += cost.items.size();

      const JsonValue& combos = member(cj, "combos");
      expect_eq(combos.array_items.size(), cost.combos.size(),
                cctx + ".combos.size");
      expect_eq(static_cast<int>(cost.combos.size()),
                lv.fam_skill_combos_count,
                cctx + ".combos.size == recovered count");
      int random_count = 0;
      for (std::size_t k = 0;
           k < combos.array_items.size() && k < cost.combos.size(); ++k) {
        const JsonValue& cj2 = combos.array_items[k];
        const std::string xctx = cctx + ".combos[" + std::to_string(k) + "]";
        expect_eq(cost.combos[k].random_pair,
                  jbool(member(cj2, "random_pair")),
                  xctx + ".random_pair");
        expect_eq(cost.combos[k].item_id, jint(member(cj2, "item_id")),
                  xctx + ".item_id");
        expect_eq(cost.combos[k].partner_id, jint(member(cj2, "partner_id")),
                  xctx + ".partner_id");
        expect_eq(cost.combos[k].change_cost,
                  jint(member(cj2, "change_cost")),
                  xctx + ".change_cost");
        if (cost.combos[k].random_pair) {
          ++random_count;
        }
      }
      expect_eq(random_count, lv.random_pair_combos,
                cctx + ".random_pair count match");
      total_combos += cost.combos.size();
      total_random += random_count;
    }
    expect(ns::find_cooked_level_costs(lv.level_index) == &cooked[i],
           "find_cooked_level_costs(" + std::to_string(lv.level_index) +
               ") points at table entry");
  }
  expect_eq(total_rounds, static_cast<std::size_t>(111), "total rounds 111");
  expect_eq(total_items, static_cast<std::size_t>(51), "total items 51");
  expect_eq(total_combos, static_cast<std::size_t>(30), "total combos 30");
  expect_eq(total_random, static_cast<std::size_t>(3), "random pair combos 3");
  expect_eq(total_overrides, static_cast<std::size_t>(89),
            "override rounds 89");
  expect(ns::find_cooked_level_costs(0) == nullptr,
         "find_cooked_level_costs(0) null");
  expect(ns::find_cooked_level_costs(6) == nullptr,
         "find_cooked_level_costs(6) null");
}

void check_extra_native_edges() {
  // Empty round array -> native static default round at 0x14793b880
  // {0, 0, 10, 0}; cost base falls back to level.RerollCostBase.
  fam::RecoveredGameLevel empty;
  empty.name = "empty";
  empty.level_index = 1;
  empty.reroll_cost_base = 42;
  const fam::RecoveredGameLevelRound& def = ns::get_round_data(empty, 1);
  expect_eq(def.internal_level, 0, "empty round default.internal_level");
  expect_eq(def.fam_table_level, 0, "empty round default.fam_table_level");
  expect_eq(def.fam_alcohol_max, 10, "empty round default.fam_alcohol_max");
  expect_eq(def.reroll_cost_base_override, 0,
            "empty round default.override");
  expect_eq(fam::fam_current_alcohol_max(def.fam_alcohol_max, 1.0f), 10,
            "empty round default alcohol max mult 1.0");
  expect_eq(fam::fam_current_alcohol_max(def.fam_alcohol_max, 1.5f), 15,
            "empty round default alcohol max mult 1.5");
  expect_eq(ns::get_round_cost_base(empty, 7), 42,
            "empty round cost base uses level base");

  // Null table lookups and id 0 / partner 0 semantics.
  expect_eq(ns::get_single_change_cost(nullptr, 1), -1,
            "single lookup null level");
  expect_eq(ns::get_combo_change_cost(nullptr, 8, 9), -1,
            "combo lookup null level");
  const ns::CookedLevelCosts* l2 = ns::find_cooked_level_costs(2);
  expect(l2 != nullptr, "level 2 cost table present");
  expect_eq(ns::get_single_change_cost(l2, 0), -1, "single lookup id 0");
  expect_eq(ns::get_combo_change_cost(l2, 0, 9), -1,
            "combo lookup id 0");
  expect_eq(ns::get_combo_change_cost(l2, 8, 0), -1,
            "combo lookup missing partner");
  expect_eq(ns::get_combo_change_cost(l2, 9, 8), -1,
            "combo lookup reversed pair is miss");
  expect_eq(ns::get_combo_change_cost(l2, 1, 19), 210,
            "combo lookup (1,19)");
  const ns::CookedLevelCosts* l1 = ns::find_cooked_level_costs(1);
  expect_eq(ns::get_combo_change_cost(l1, 1, 19), -1,
            "combo lookup on level 1 no combos");
  expect_eq(ns::get_single_change_cost(l1, 3), 50,
            "single lookup L1 item 3");
  expect_eq(ns::get_single_change_cost(l2, 14), -1,
            "single lookup L2 item 14 missing");

  // Manager absent -> level resolution null and base fallback 10.
  ns::LevelRuntimeState no_mgr;
  no_mgr.manager_present = false;
  no_mgr.game_level_index = 1;
  no_mgr.round_index = 0;
  expect(ns::get_level_data(no_mgr, 1) == nullptr,
         "manager absent get_level_data null");
  expect(ns::get_current_game_level(no_mgr) == nullptr,
         "manager absent get_current_game_level null");
  expect_eq(ns::current_fam_alcohol_max(no_mgr), 12,
            "manager absent alcohol max 12");

  // D1 cross-check: native GetRerollCost leaves +0x670 untouched on the jge
  // path; fam::fam_reroll_cost was corrected to match on owner head 4f5336d,
  // so the module and helper must agree on both cost and cached_max.
  ns::LevelRuntimeState s;
  s.game_level_index = 1;
  s.round_index = 0;
  s.end_round_one_based = 3;
  s.epoch = 7;
  s.reroll_epoch_cache = 7;
  s.reroll_cached_max = 0;
  const ns::RerollCostResult r = ns::get_reroll_cost(s, 2);
  expect_eq(r.cost, 20, "D1 module cost for delta 2");
  expect_eq(r.cached_max_after, 0, "D1 native cached_max stays 0");
  fam::FamRerollCostInput pin;
  pin.base_cost = 10;
  pin.change_count = 2;
  pin.cache_epoch = 7;
  pin.current_epoch = 7;
  pin.cached_max = 0;
  const fam::FamRerollCostResult p = fam::fam_reroll_cost(pin);
  expect_eq(p.cost, 20, "D1 fam_reroll_cost cost matches");
  expect_eq(p.cached_max, 0, "D1 fam_reroll_cost cached_max matches native");
  expect_eq(r.cached_max_after, p.cached_max,
            "D1 module and fam_reroll_cost agree on cached_max");
}

}  // namespace

int main(int argc, char** argv) {
  try {
    const std::string path =
        argc > 1 ? argv[1]
                 : "analysis/gameplay/p87_agent43_level_state_vectors.json";
    std::ifstream in(path, std::ios::binary);
    if (!in) {
      std::cerr << "cannot open vectors file: " << path << "\n";
      return 1;
    }
    std::ostringstream buffer;
    buffer << in.rdbuf();
    const std::string text = buffer.str();
    const JsonValue doc = dg::text::parse_json(text, path);

    // ---- provenance + data tables --------------------------------------
    const JsonValue& src = member(doc, "source");
    expect_eq(jstr(member(src, "exe_sha256")),
              std::string("9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"),
              "source.exe_sha256");
    expect_eq(jint(member(src, "exe_bytes")), 151393064,
              "source.exe_bytes");
    expect_eq(jstr(member(src, "level_data_sha256")),
              std::string("d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705"),
              "source.level_data_sha256");
    expect_eq(jstr(member(src, "dossier_sha256")),
              std::string("cd39ced13bc5c26ed248797dcca064a42fcd7532c30b2a8f3abff810648f34e8"),
              "source.dossier_sha256");
    expect_eq(jstr(member(src, "levels_data_sha256")),
              std::string("a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c"),
              "source.levels_data_sha256");
    expect_eq(jint(member(src, "level_count")), 5, "source.level_count");
    expect_eq(jint(member(src, "round_count")), 111, "source.round_count");
    expect_eq(jint(member(src, "item_count")), 51, "source.item_count");
    expect_eq(jint(member(src, "combo_count")), 30, "source.combo_count");
    expect_eq(jint(member(src, "random_pair_combo_count")), 3,
              "source.random_pair_combo_count");
    expect_eq(jint(member(src, "override_round_count")), 89,
              "source.override_round_count");

    check_levels_and_costs(doc);

    const JsonValue& difficulty = member(doc, "difficulty");
    check_difficulty_modifiers(ns::default_difficulty_modifiers(),
                               member(difficulty, "default"),
                               "difficulty.default");
    check_difficulty_modifiers(ns::hard_difficulty_modifiers(),
                               member(difficulty, "hard"),
                               "difficulty.hard");

    const JsonValue& vectors = member(doc, "vectors");

    // ---- GetRoundData static default row -------------------------------
    {
      const JsonValue& group = member(vectors, "default_round");
      expect_eq(group.array_items.size(), static_cast<std::size_t>(1),
                "default_round size");
      const JsonValue& v = at(group, 0);
      fam::RecoveredGameLevel empty;
      empty.name = "empty";
      empty.level_index = 1;
      empty.reroll_cost_base = 42;
      const fam::RecoveredGameLevelRound& rnd = ns::get_round_data(empty, 1);
      const std::string ctx = ctx_of("default_round", "static", 0);
      expect_eq(rnd.internal_level,
                jint(member(v, "expected_internal_level")),
                ctx + ".internal_level");
      expect_eq(rnd.fam_table_level,
                jint(member(v, "expected_fam_table_level")),
                ctx + ".fam_table_level");
      expect_eq(rnd.fam_alcohol_max,
                jint(member(v, "expected_fam_alcohol_max")),
                ctx + ".fam_alcohol_max");
      expect_eq(rnd.reroll_cost_base_override,
                jint(member(v, "expected_reroll_cost_base_override")),
                ctx + ".reroll_cost_base_override");
      expect_eq(fam::fam_current_alcohol_max(rnd.fam_alcohol_max, 1.0f),
                jint(member(v, "expected_alcohol_max_mult_1_0")),
                ctx + ".alcohol_max_mult_1_0");
      expect_eq(fam::fam_current_alcohol_max(rnd.fam_alcohol_max, 1.5f),
                jint(member(v, "expected_alcohol_max_mult_1_5")),
                ctx + ".alcohol_max_mult_1_5");
      std::cout << "default_round: 1\n";
    }

    // ---- difficulty selection ------------------------------------------
    {
      const JsonValue& group = member(vectors, "difficulty_selection");
      for (std::size_t i = 0; i < group.array_items.size(); ++i) {
        const JsonValue& v = group.array_items[i];
        ns::LevelRuntimeState s;
        s.manager_present = jbool(member(v, "manager_present"));
        s.manager_level_count = jint(member(v, "manager_level_count"));
        s.game_level_index = jint(member(v, "game_level_index"));
        s.hard_flag = jbool(member(v, "hard_flag"));
        const ns::ActiveDifficulty active = ns::select_active_difficulty(s);
        const std::string ctx = ctx_of("difficulty_selection", "", i);
        const bool expected_hard = jbool(member(v, "expected_hard"));
        expect_eq(active.hard, expected_hard, ctx + ".hard");
        expect(active.modifiers != nullptr, ctx + ".modifiers non-null");
        if (active.modifiers != nullptr) {
          check_difficulty_modifiers(
              *active.modifiers,
              member(difficulty, expected_hard ? "hard" : "default"),
              ctx + ".modifiers");
        }
      }
      std::cout << "difficulty_selection: " << group.array_items.size()
                << "\n";
    }

    // ---- level data -----------------------------------------------------
    {
      const JsonValue& group = member(vectors, "level_data");
      for (std::size_t i = 0; i < group.array_items.size(); ++i) {
        const JsonValue& v = group.array_items[i];
        ns::LevelRuntimeState s;
        s.manager_present = jbool(member(v, "manager_present"));
        s.manager_level_count = jint(member(v, "manager_level_count"));
        const int index = jint(member(v, "one_based_index"));
        const int expected = jint(member(v, "expected_level_index"));
        const fam::RecoveredGameLevel* lv = ns::get_level_data(s, index);
        const std::string ctx = ctx_of("level_data", "", i);
        if (expected == 0) {
          expect(lv == nullptr, ctx + " expected null");
        } else {
          expect(lv != nullptr, ctx + " expected level");
          if (lv != nullptr) {
            expect_eq(lv->level_index, expected, ctx + ".level_index");
          }
        }
      }
      std::cout << "level_data: " << group.array_items.size() << "\n";
    }

    // ---- round clamp + cost base ---------------------------------------
    {
      const JsonValue& group = member(vectors, "round_selection");
      const auto& recovered = fam::recovered_game_levels();
      for (std::size_t i = 0; i < group.array_items.size(); ++i) {
        const JsonValue& v = group.array_items[i];
        const int level_index = jint(member(v, "level_index"));
        expect(level_index >= 1 &&
                   level_index <= static_cast<int>(recovered.size()),
               "round_selection level index range");
        if (level_index < 1 ||
            level_index > static_cast<int>(recovered.size())) {
          continue;
        }
        const fam::RecoveredGameLevel& lv = recovered[level_index - 1];
        const int req = jint(member(v, "requested_round"));
        const fam::RecoveredGameLevelRound& rnd = ns::get_round_data(lv, req);
        const std::string ctx = ctx_of("round_selection", "", i) +
                                " level " + std::to_string(level_index) +
                                " req " + std::to_string(req);
        expect_eq(rnd.internal_level,
                  jint(member(v, "expected_internal_level")),
                  ctx + ".internal_level");
        expect_eq(rnd.fam_table_level,
                  jint(member(v, "expected_fam_table_level")),
                  ctx + ".fam_table_level");
        expect_eq(rnd.fam_alcohol_max,
                  jint(member(v, "expected_fam_alcohol_max")),
                  ctx + ".fam_alcohol_max");
        expect_eq(rnd.reroll_cost_base_override,
                  jint(member(v, "expected_reroll_cost_base_override")),
                  ctx + ".override");
        expect_eq(ns::get_round_cost_base(lv, req),
                  jint(member(v, "expected_cost_base")),
                  ctx + ".cost_base");
      }
      std::cout << "round_selection: " << group.array_items.size() << "\n";
    }

    // ---- single / combo change-cost lookups ----------------------------
    {
      const JsonValue& group = member(vectors, "single_lookup");
      for (std::size_t i = 0; i < group.array_items.size(); ++i) {
        const JsonValue& v = group.array_items[i];
        const int level_index = jint(member(v, "level_index"));
        const ns::CookedLevelCosts* table =
            level_index == 0 ? nullptr : ns::find_cooked_level_costs(level_index);
        const int actual =
            ns::get_single_change_cost(table, jint(member(v, "item_id")));
        expect_eq(actual, jint(member(v, "expected")),
                  ctx_of("single_lookup", "", i));
      }
      std::cout << "single_lookup: " << group.array_items.size() << "\n";
    }
    {
      const JsonValue& group = member(vectors, "combo_lookup");
      for (std::size_t i = 0; i < group.array_items.size(); ++i) {
        const JsonValue& v = group.array_items[i];
        const int level_index = jint(member(v, "level_index"));
        const ns::CookedLevelCosts* table =
            level_index == 0 ? nullptr : ns::find_cooked_level_costs(level_index);
        const int actual = ns::get_combo_change_cost(
            table, jint(member(v, "item_id")),
            jint(member(v, "partner_id")));
        expect_eq(actual, jint(member(v, "expected")),
                  ctx_of("combo_lookup", "", i));
      }
      std::cout << "combo_lookup: " << group.array_items.size() << "\n";
    }

    // ---- alcohol max ----------------------------------------------------
    {
      const JsonValue& group = member(vectors, "alcohol_max");
      for (std::size_t i = 0; i < group.array_items.size(); ++i) {
        const JsonValue& v = group.array_items[i];
        ns::LevelRuntimeState s = parse_state(v);
        const std::string ctx =
            ctx_of("alcohol_max", jstr(member(v, "label")), i);
        const int actual = ns::current_fam_alcohol_max(s);
        expect_eq(actual, jint(member(v, "expected")), ctx + ".expected");
      }
      std::cout << "alcohol_max: " << group.array_items.size() << "\n";
    }

    // ---- table level resolution ----------------------------------------
    {
      const JsonValue& group = member(vectors, "table_level");
      for (std::size_t i = 0; i < group.array_items.size(); ++i) {
        const JsonValue& v = group.array_items[i];
        ns::LevelRuntimeState s = parse_state(v);
        const std::string ctx =
            ctx_of("table_level", jstr(member(v, "label")), i);
        expect_eq(ns::get_fam_table_level(s),
                  jint(member(v, "expected_fam_table_level")),
                  ctx + ".fam_table_level");
        expect_eq(ns::resolve_current_fam_table_level(s),
                  jint(member(v, "expected_resolved_fam_table_level")),
                  ctx + ".resolved_fam_table_level");
      }
      std::cout << "table_level: " << group.array_items.size() << "\n";
    }

    // ---- reroll sequences ----------------------------------------------
    {
      const JsonValue& group = member(vectors, "reroll_sequences");
      std::size_t calls_checked = 0;
      for (std::size_t i = 0; i < group.array_items.size(); ++i) {
        const JsonValue& seq = group.array_items[i];
        const std::string name = jstr(member(seq, "name"));
        ns::LevelRuntimeState state = parse_state(member(seq, "state"));
        const ns::LevelRuntimeState initial = state;
        const JsonValue& calls = member(seq, "calls");
        const JsonValue& expected = member(seq, "expected");
        expect_eq(calls.array_items.size(), expected.array_items.size(),
                  "reroll_sequence[" + name + "] calls/expected size");

        // preview_reroll_cost must equal a direct call on a copy and must not
        // mutate the input state.
        if (!calls.array_items.empty()) {
          const int first_count = jint(calls.array_items[0]);
          ns::LevelRuntimeState direct_state = state;
          const ns::RerollCostResult direct =
              ns::get_reroll_cost(direct_state, first_count);
          ns::LevelRuntimeState preview_input = state;
          const ns::RerollCostResult preview =
              ns::preview_reroll_cost(preview_input, first_count);
          check_state_mutations_equal(preview_input, initial,
                                      "preview_reroll[" + name + "] input");
          expect_eq(preview.cost, direct.cost,
                    "preview_reroll[" + name + "] cost matches direct");
          expect_eq(preview.cached_max_after, direct.cached_max_after,
                    "preview_reroll[" + name + "] cached max matches");
          expect_eq(preview.epoch_cache_after, direct.epoch_cache_after,
                    "preview_reroll[" + name + "] epoch matches");
        }

        for (std::size_t k = 0;
             k < calls.array_items.size() && k < expected.array_items.size();
             ++k) {
          const int count = jint(calls.array_items[k]);
          const ns::RerollCostResult actual = ns::get_reroll_cost(state, count);
          const std::string ctx = "reroll_sequence[" + name + "][" +
                                  std::to_string(k) + "] count=" +
                                  std::to_string(count);
          check_reroll_result(actual, expected.array_items[k], ctx);
          expect_eq(state.reroll_epoch_cache, actual.epoch_cache_after,
                    ctx + ".state.epoch_cache");
          expect_eq(state.reroll_cached_max, actual.cached_max_after,
                    ctx + ".state.cached_max");
          ++calls_checked;
        }
      }
      std::cout << "reroll_sequences: " << group.array_items.size()
                << " sequences / " << calls_checked << " calls\n";
    }

    // ---- rule change + payment sequences --------------------------------
    {
      const JsonValue& group = member(vectors, "rule_change_sequences");
      std::size_t steps_checked = 0;
      for (std::size_t i = 0; i < group.array_items.size(); ++i) {
        const JsonValue& seq = group.array_items[i];
        const std::string name = jstr(member(seq, "name"));
        ns::LevelRuntimeState state = parse_state(member(seq, "state"));
        const ns::LevelRuntimeState initial = state;
        const JsonValue& steps = member(seq, "steps");
        const JsonValue& expected = member(seq, "expected");
        expect_eq(steps.array_items.size(), expected.array_items.size(),
                  "rule_sequence[" + name + "] steps/expected size");

        // preview_rule_change_cost must not mutate its input.
        {
          ns::LevelRuntimeState preview_input = state;
          const ns::RuleChangeCostResult preview =
              ns::preview_rule_change_cost(preview_input);
          ns::LevelRuntimeState direct_state = state;
          const ns::RuleChangeCostResult direct =
              ns::get_fam_rule_change_cost(direct_state);
          check_state_mutations_equal(preview_input, initial,
                                      "preview_rule[" + name + "] input");
          expect_eq(preview.cost, direct.cost,
                    "preview_rule[" + name + "] cost matches direct");
          expect_eq(preview.change_count_after, direct.change_count_after,
                    "preview_rule[" + name + "] change_count matches");
        }

        for (std::size_t k = 0;
             k < steps.array_items.size() && k < expected.array_items.size();
             ++k) {
          const JsonValue& step = steps.array_items[k];
          const JsonValue& exp = expected.array_items[k];
          const std::string op = jstr(member(step, "op"));
          const std::string ctx = "rule_sequence[" + name + "][" +
                                  std::to_string(k) + "](" + op + ")";
          if (op == "quote") {
            const ns::RuleChangeCostResult actual =
                ns::get_fam_rule_change_cost(state);
            check_rule_fields(actual, exp, ctx, true);
            expect_eq(state.change_count, actual.change_count_after,
                      ctx + ".state.change_count");
            expect_eq(state.change_epoch_cache, actual.change_epoch_after,
                      ctx + ".state.change_epoch");
          } else if (op == "pay") {
            const ns::LevelRuntimeState before = state;
            ns::LevelRuntimeState quote_state = before;
            const ns::RuleChangeCostResult quote =
                ns::get_fam_rule_change_cost(quote_state);
            check_rule_fields(quote, exp, ctx + ".quote", false);
            const int coin_before = jint(member(step, "coin_before"));
            const ns::RuleChangePayment payment =
                ns::pay_fam_rule_change_cost(state, coin_before);
            expect_eq(payment.cost, jint(member(exp, "cost")),
                      ctx + ".pay.cost");
            expect_eq(payment.coin_before, coin_before,
                      ctx + ".pay.coin_before");
            expect_eq(payment.coin_after, jint(member(exp, "coin_after")),
                      ctx + ".pay.coin_after");
            expect_eq(payment.change_count_after,
                      jint(member(exp, "change_count_after")),
                      ctx + ".pay.change_count_after");
            expect_eq(payment.change_epoch_after,
                      jint(member(exp, "change_epoch_after")),
                      ctx + ".pay.change_epoch_after");
            expect_eq(payment.change_count_after,
                      wrap_add_one(quote.change_count_after),
                      ctx + ".pay change_count == quote+1");
            expect_eq(state.change_count, payment.change_count_after,
                      ctx + ".state.change_count");
            expect_eq(state.change_epoch_cache, payment.change_epoch_after,
                      ctx + ".state.change_epoch");
          } else {
            bad_json("unknown rule step op '" + op + "'");
          }
          ++steps_checked;
        }
      }
      std::cout << "rule_change_sequences: " << group.array_items.size()
                << " sequences / " << steps_checked << " steps\n";
    }

    // ---- HUD snapshots --------------------------------------------------
    {
      const JsonValue& group = member(vectors, "hud_snapshots");
      for (std::size_t i = 0; i < group.array_items.size(); ++i) {
        const JsonValue& v = group.array_items[i];
        const std::string name = jstr(member(v, "name"));
        const int reroll_count = jint(member(v, "reroll_count"));
        ns::LevelRuntimeState state = parse_state(member(v, "state"));
        const ns::LevelRuntimeState before = state;
        const ns::LevelHudSnapshot snap =
            ns::make_hud_snapshot(state, reroll_count);
        const JsonValue& exp = member(v, "expected");
        const std::string ctx = ctx_of("hud_snapshots", name, i);
        expect_eq(snap.game_level_index,
                  jint(member(exp, "game_level_index")),
                  ctx + ".game_level_index");
        expect_eq(snap.round_index, jint(member(exp, "round_index")),
                  ctx + ".round_index");
        expect_eq(snap.round_number, jint(member(exp, "round_number")),
                  ctx + ".round_number");
        expect_eq(snap.level_round_count,
                  jint(member(exp, "level_round_count")),
                  ctx + ".level_round_count");
        expect_eq(snap.level_name, jstr(member(exp, "level_name")),
                  ctx + ".level_name");
        expect_eq(snap.internal_level, jint(member(exp, "internal_level")),
                  ctx + ".internal_level");
        expect_eq(snap.fam_table_level,
                  jint(member(exp, "fam_table_level")),
                  ctx + ".fam_table_level");
        expect_eq(snap.resolved_fam_table_level,
                  jint(member(exp, "resolved_fam_table_level")),
                  ctx + ".resolved_fam_table_level");
        expect_eq(snap.fam_alcohol_max,
                  jint(member(exp, "fam_alcohol_max")),
                  ctx + ".fam_alcohol_max");
        expect_eq(snap.hard_modifiers_active,
                  jbool(member(exp, "hard_modifiers_active")),
                  ctx + ".hard_modifiers_active");
        expect_eq(snap.reroll_cost_base,
                  jint(member(exp, "reroll_cost_base")),
                  ctx + ".reroll_cost_base");
        expect_eq(snap.reroll_count, jint(member(exp, "reroll_count")),
                  ctx + ".reroll_count");
        expect_eq(snap.reroll_cost_preview,
                  jint(member(exp, "reroll_cost_preview")),
                  ctx + ".reroll_cost_preview");
        expect_eq(snap.change_count, jint(member(exp, "change_count")),
                  ctx + ".change_count");
        expect_eq(snap.rule_change_cost_preview,
                  jint(member(exp, "rule_change_cost_preview")),
                  ctx + ".rule_change_cost_preview");
        expect_eq(snap.free_reroll_count,
                  jint(member(exp, "free_reroll_count")),
                  ctx + ".free_reroll_count");
        check_state_mutations_equal(state, before, ctx + ".state");
      }
      std::cout << "hud_snapshots: " << group.array_items.size() << "\n";
    }

    check_extra_native_edges();

    std::cout << "checks=" << g_checks << " failures=" << g_failures << "\n";
    if (g_failures != 0) {
      std::cerr << "p87 agent-43 level-state test FAILED\n";
      return 1;
    }
    std::cout << "p87 agent-43 level-state test PASSED\n";
    return 0;
  } catch (const std::exception& e) {
    std::cerr << "p87 agent-43 level-state test error: " << e.what() << "\n";
    return 1;
  }
}
