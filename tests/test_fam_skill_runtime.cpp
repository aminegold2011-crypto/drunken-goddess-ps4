// Host tests for the recovered Fam skill runtime (task p08 recovery, p16
// integration):
//   * all 136 p08 test vectors across the 14 vector groups, loaded from the
//     committed JSON tests/vectors/p16_agent15_fam_vectors.json;
//   * the recovered cooked-data catalog (19 skills, main game rule, 5 game
//     levels, 12 drinks, 9 cut-in assets, empty 20-slot deck, rule 0010
//     disabled placeholder);
//   * integration with the manifest Fam model: recovered skill fields,
//     category combiner -> cut-in key, eligibility, selector enabled gate,
//     recovered cut-in condition evaluators.
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iostream>
#include <limits>
#include <map>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#include "fam_test_support.h"
#include "gameplay/fam_runtime.h"
#include "gameplay/fam_skill_runtime.h"
#include "test_framework.h"
#include "text/json_lite.h"

using namespace dg::gameplay::fam;
using dg::text::JsonValue;

namespace {

[[noreturn]] void bad_vectors(const std::string& message) {
  throw std::runtime_error("p16 fam vectors: " + message);
}

const JsonValue& member(const JsonValue& obj, const char* key) {
  const JsonValue* value = obj.find(key);
  if (value == nullptr) {
    bad_vectors(std::string("missing member '") + key + "'");
  }
  return *value;
}

std::string jstr(const JsonValue& value) {
  if (!value.is_string()) {
    bad_vectors("expected string");
  }
  return value.string_value;
}

bool jbool(const JsonValue& value) {
  if (!value.is_bool()) {
    bad_vectors("expected bool");
  }
  return value.bool_value;
}

double jdouble(const JsonValue& value) {
  if (!value.is_number()) {
    bad_vectors("expected number");
  }
  return value.number_value;
}

double jdouble_or_nan(const JsonValue& value) {
  if (value.is_null()) {
    return std::numeric_limits<double>::quiet_NaN();
  }
  return jdouble(value);
}

float jfloat(const JsonValue& value) {
  return static_cast<float>(jdouble(value));
}

std::int64_t jint64(const JsonValue& value) {
  const double n = jdouble(value);
  if (std::floor(n) != n || n < -9007199254740992.0 ||
      n > 9007199254740992.0) {
    bad_vectors("expected integer");
  }
  return static_cast<std::int64_t>(n);
}

int jint(const JsonValue& value) {
  const std::int64_t n = jint64(value);
  if (n < std::numeric_limits<int>::min() ||
      n > std::numeric_limits<int>::max()) {
    bad_vectors("expected 32-bit integer");
  }
  return static_cast<int>(n);
}

// JSON integers such as 3735928559 (0xDEADBEEF) are 32-bit bit patterns;
// convert through uint32 to obtain the signed int32 the native RNG uses.
std::int32_t jint32(const JsonValue& value) {
  const std::int64_t signed_value = jint64(value);
  const std::uint32_t bits =
      static_cast<std::uint32_t>(static_cast<std::uint64_t>(signed_value));
  std::int32_t out = 0;
  std::memcpy(&out, &bits, sizeof(out));
  return out;
}

bool jbool_or(const JsonValue& obj, const char* key, bool def) {
  const JsonValue* value = obj.find(key);
  if (value == nullptr || value->is_null()) {
    return def;
  }
  return jbool(*value);
}

int jint_or(const JsonValue& obj, const char* key, int def) {
  const JsonValue* value = obj.find(key);
  if (value == nullptr || value->is_null()) {
    return def;
  }
  return jint(*value);
}

template <typename T>
std::string str(const T& value) {
  std::ostringstream out;
  out << value;
  return out.str();
}

std::string vector_name(const JsonValue& v) {
  if (const JsonValue* name = v.find("name")) {
    if (name->is_string()) {
      return name->string_value;
    }
  }
  if (const JsonValue* name = v.find("item_name")) {
    if (name->is_string()) {
      return name->string_value;
    }
  }
  return {};
}

std::map<int, int> jcounts(const JsonValue& value) {
  if (!value.is_object()) {
    bad_vectors("expected counts object");
  }
  std::map<int, int> out;
  for (const auto& entry : value.object_items) {
    out[std::stoi(entry.first)] = jint(entry.second);
  }
  return out;
}

FamDrinkBlessingData parse_bless_drink(const JsonValue& value) {
  FamDrinkBlessingData drink;
  drink.drink_id = jint(member(value, "drink_id"));
  drink.alcohol = jint_or(value, "alcohol", 0);
  drink.applied_blessing_count =
      jint_or(value, "applied_blessing_count", 0);
  const JsonValue* flags = value.find("flags");
  if (flags != nullptr && !flags->is_null()) {
    drink.flags = static_cast<std::uint32_t>(jint64(*flags));
  }
  drink.skip_applied = jbool_or(value, "skip_applied", false);
  drink.owner_id = jint_or(value, "owner_id", 7);
  return drink;
}

bool same_drink(const FamDrinkBlessingData& a,
                const FamDrinkBlessingData& b) {
  return a.drink_id == b.drink_id && a.alcohol == b.alcohol &&
         a.applied_blessing_count == b.applied_blessing_count &&
         a.flags == b.flags && a.skip_applied == b.skip_applied &&
         a.owner_id == b.owner_id;
}

std::vector<FamSelectorItem> selector_fixture_items() {
  auto make_item = [](int id) {
    FamSelectorItem item;
    item.id = id;
    item.enabled = true;
    item.cutin_category = 0;
    item.weight = 1.0f;
    item.weight_scaling = 0;
    item.change_cost = 100;
    item.required_fam_alcohol_percent = 0;
    item.required_unlocked_special_drink_count = 0;
    item.required_unlocked_drink_ids.clear();
    return item;
  };
  std::vector<FamSelectorItem> items;
  items.push_back(make_item(1));
  items[0].cutin_category = 2;
  items.push_back(make_item(2));
  items[1].cutin_category = 1;
  items.push_back(make_item(3));
  items[2].cutin_category = 1;
  items.push_back(make_item(4));
  items[3].weight = 1.5f;
  items[3].cutin_category = 3;
  items.push_back(make_item(5));
  items[4].weight = 0.5f;
  items[4].cutin_category = 2;
  items.push_back(make_item(6));
  items[5].weight = 1.0f;
  items[5].weight_scaling = 1;
  items[5].required_fam_alcohol_percent = 50;
  return items;
}

std::string format_selector_result(const FamSelectorResult& result) {
  std::ostringstream out;
  out << "{item_id=";
  if (result.item_id.has_value()) {
    out << *result.item_id;
  } else {
    out << "null";
  }
  out << ", partner_id=";
  if (result.partner_id.has_value()) {
    out << *result.partner_id;
  } else {
    out << "null";
  }
  out << ", is_combo=" << (result.is_combo ? "true" : "false")
      << ", combo_cost=" << result.combo_cost << "}";
  return out.str();
}

struct VectorStats {
  std::size_t total = 0;
  std::size_t passed = 0;
  std::map<std::string, std::size_t> group_total;
  std::map<std::string, std::size_t> group_passed;
  std::vector<std::string> failures;
};

void record_vector(VectorStats& stats, const std::string& group,
                   std::size_t index, const std::string& name, bool ok,
                   const std::string& actual, const std::string& expected) {
  ++stats.total;
  ++stats.group_total[group];
  if (ok) {
    ++stats.passed;
    ++stats.group_passed[group];
    return;
  }
  std::ostringstream message;
  message << "vector " << group << "[" << index << "]";
  if (!name.empty()) {
    message << " (" << name << ")";
  }
  message << " expected=" << expected << " actual=" << actual;
  stats.failures.push_back(message.str());
}

int combine_manifest_categories(const std::vector<std::optional<int>>& cats) {
  return combine_cutin_categories(cats);
}

}  // namespace

TEST_CASE("fam.skill_runtime_p08_vectors_json_parity") {
  std::ifstream input(DG_FAM_VECTORS_PATH, std::ios::binary);
  REQUIRE(input.good());
  std::ostringstream buffer;
  buffer << input.rdbuf();
  const JsonValue doc =
      dg::text::parse_json(buffer.str(), DG_FAM_VECTORS_PATH);

  REQUIRE(jstr(member(doc, "schema")) ==
          std::string("dgps4.p16-agent15-fam-vectors.v1"));
  CHECK_EQ(jstr(member(doc, "source")),
           std::string("analysis/gameplay/fam_runtime_recovered.json"));
  CHECK_EQ(jstr(member(doc, "source_sha256")),
           std::string("86e603aac6f08e456c4cb07d07b152d1d7ec55aeabe93b5f65b2ea8eb6760d70"));
  CHECK_EQ(jint(member(doc, "total")), 136);

  const std::vector<std::string> groups = {
      "eligibility", "weight_scaling", "combine_categories", "compare_op",
      "cutin_evaluate", "table_level_evaluate", "weighted_pick", "gauge",
      "blessing", "blessed_alcohol", "cost_scaler", "change_cost",
      "reroll_cost", "selector",
  };
  const std::map<std::string, std::size_t> expected_counts = {
      {"eligibility", 13},       {"weight_scaling", 10},
      {"combine_categories", 23}, {"compare_op", 28},
      {"cutin_evaluate", 5},     {"table_level_evaluate", 5},
      {"weighted_pick", 7},      {"gauge", 6},
      {"blessing", 8},           {"blessed_alcohol", 4},
      {"cost_scaler", 9},        {"change_cost", 5},
      {"reroll_cost", 6},        {"selector", 7},
  };

  const JsonValue& tv = member(doc, "test_vectors");
  const JsonValue& group_counts = member(doc, "group_counts");
  VectorStats stats;
  for (const std::string& group : groups) {
    const JsonValue* vectors_value = tv.find(group.c_str());
    REQUIRE(vectors_value != nullptr);
    REQUIRE(vectors_value->is_array());
    const auto& vectors = vectors_value->array_items;
    const std::size_t expected_count = expected_counts.at(group);
    if (vectors.size() != expected_count) {
      stats.failures.push_back("group " + group + " size " +
                               str(vectors.size()) + " != " +
                               str(expected_count));
    }
    if (jint(member(group_counts, group.c_str())) !=
        static_cast<int>(vectors.size())) {
      stats.failures.push_back("group_counts mismatch for " + group);
    }

    for (std::size_t i = 0; i < vectors.size(); ++i) {
      const JsonValue& v = vectors[i];
      const std::string name = vector_name(v);
      if (group == "eligibility") {
        const JsonValue& item = member(v, "item");
        FamSkillEligibility elig;
        elig.required_unlocked_special_drink_count = jint_or(
            item, "required_unlocked_special_drink_count", 0);
        if (const JsonValue* ids = item.find("required_unlocked_drink_ids")) {
          if (!ids->is_array()) {
            bad_vectors("eligibility required_unlocked_drink_ids not array");
          }
          for (const JsonValue& id : ids->array_items) {
            elig.required_unlocked_drink_ids.push_back(jint(id));
          }
        }
        elig.required_fam_alcohol_percent =
            jint_or(item, "required_fam_alcohol_percent", 0);
        const JsonValue& drinks_value = member(v, "unlocked_drinks");
        if (!drinks_value.is_array()) {
          bad_vectors("unlocked_drinks not array");
        }
        std::vector<FamUnlockedDrink> unlocked;
        for (const JsonValue& dv : drinks_value.array_items) {
          FamUnlockedDrink drink;
          drink.drink_id = jint(member(dv, "drink_id"));
          drink.enabled = jbool_or(dv, "enabled", true);
          drink.is_special = jbool_or(dv, "is_special", false);
          drink.draw_only_by_transform =
              jbool_or(dv, "draw_only_by_transform", false);
          unlocked.push_back(drink);
        }
        const bool actual = fam_skill_item_eligible(
            elig, unlocked, jint(member(v, "fam_alcohol")),
            jint(member(v, "fam_alcohol_max")), jbool(member(v, "ignore")));
        const bool expected = jbool(member(v, "expected"));
        record_vector(stats, group, i, name, actual == expected,
                      str(actual), str(expected));
      } else if (group == "weight_scaling") {
        const float actual =
            fam_weight_scaling(jint(member(v, "mode")),
                               jint(member(v, "alcohol")),
                               jint(member(v, "max")));
        const float expected = jfloat(member(v, "expected"));
        record_vector(stats, group, i, name, actual == expected,
                      str(actual), str(expected));
      } else if (group == "combine_categories") {
        const JsonValue& cats_value = member(v, "categories");
        if (!cats_value.is_array()) {
          bad_vectors("categories not array");
        }
        std::vector<std::optional<int>> cats;
        for (const JsonValue& cv : cats_value.array_items) {
          if (cv.is_null()) {
            cats.push_back(std::nullopt);
          } else {
            cats.push_back(jint(cv));
          }
        }
        const int actual = combine_manifest_categories(cats);
        const int expected = jint(member(v, "expected"));
        record_vector(stats, group, i, name, actual == expected,
                      str(actual), str(expected));
      } else if (group == "compare_op") {
        const bool actual =
            fam_compare_op(jint(member(v, "op")),
                           jint64(member(v, "lhs")),
                           jint64(member(v, "rhs")));
        const bool expected = jbool(member(v, "expected"));
        record_vector(stats, group, i, name, actual == expected,
                      str(actual), str(expected));
      } else if (group == "cutin_evaluate") {
        const int category = jint(member(v, "category"));
        const bool actual =
            fam_trick_cutin_evaluate(category, jint(member(v, "op")),
                                     jint(member(v, "rhs")));
        const char* branch = fam_cutin_script_branch(category);
        const bool expected = jbool(member(v, "expected"));
        const std::string expected_branch = jstr(member(v, "branch"));
        const bool ok = actual == expected &&
                        std::string(branch) == expected_branch;
        record_vector(stats, group, i, name, ok,
                      "{value=" + str(actual) + ", branch=" + branch + "}",
                      "{value=" + str(expected) + ", branch=" +
                          expected_branch + "}");
      } else if (group == "table_level_evaluate") {
        const bool valid = jbool(member(v, "valid"));
        const bool actual =
            valid ? fam_table_level_evaluate(
                        jint(member(v, "level")), jint(member(v, "op")),
                        jint(member(v, "rhs")))
                  : false;
        const bool expected = jbool(member(v, "expected"));
        record_vector(stats, group, i, name, actual == expected,
                      str(actual), str(expected));
      } else if (group == "weighted_pick") {
        const JsonValue& items_value = member(v, "items");
        const JsonValue& raw_value = member(v, "raw_weights");
        const JsonValue& dm_value = member(v, "diff_multipliers");
        if (!items_value.is_array() || !raw_value.is_array() ||
            !dm_value.is_object() ||
            items_value.array_items.size() != raw_value.array_items.size()) {
          bad_vectors("weighted_pick shapes mismatch");
        }
        std::map<std::string, float> diff_mult;
        for (const auto& entry : dm_value.object_items) {
          diff_mult[entry.first] = jfloat(entry.second);
        }
        std::vector<std::string> labels;
        std::vector<float> raw_weights;
        std::vector<float> multipliers;
        for (std::size_t k = 0; k < items_value.array_items.size(); ++k) {
          const std::string label = jstr(items_value.array_items[k]);
          labels.push_back(label);
          raw_weights.push_back(jfloat(raw_value.array_items[k]));
          const auto it = diff_mult.find(label);
          multipliers.push_back(it == diff_mult.end() ? 1.0f : it->second);
        }
        std::optional<std::int32_t> rng_state;
        if (const JsonValue* rv = v.find("rng_state")) {
          if (!rv->is_null()) {
            rng_state = jint32(*rv);
          }
        }
        const FamWeightedPickResult actual = fam_weighted_pick(
            raw_weights, multipliers, rng_state, std::nullopt);
        const JsonValue& expected_item = member(v, "expected_item");
        bool item_ok = false;
        std::string actual_item = "(null)";
        if (expected_item.is_null()) {
          item_ok = !actual.found;
        } else {
          const std::string expected_label = jstr(expected_item);
          item_ok = actual.found && actual.index < labels.size() &&
                    labels[actual.index] == expected_label;
          if (actual.found && actual.index < labels.size()) {
            actual_item = labels[actual.index];
          }
        }
        const std::int32_t expected_state =
            jint32(member(v, "expected_state"));
        const bool ok = item_ok && actual.rng_state == expected_state;
        record_vector(stats, group, i, name, ok,
                      "{item=" + actual_item + ", state=" +
                          str(actual.rng_state) + "}",
                      "{item=" +
                          (expected_item.is_null() ? std::string("(null)")
                                                   : jstr(expected_item)) +
                          ", state=" + str(expected_state) + "}");
      } else if (group == "gauge") {
        const JsonValue& initial = member(v, "initial");
        FamRuleGauge gauge;
        gauge.gauge = jint_or(initial, "gauge", 0);
        gauge.overflow = jint_or(initial, "overflow", 0);
        gauge.max_field = jint_or(initial, "max_field", 3);
        const JsonValue& ops = member(v, "ops");
        const JsonValue& trace = member(v, "trace");
        if (!ops.is_array() || !trace.is_array() ||
            ops.array_items.size() != trace.array_items.size()) {
          bad_vectors("gauge ops/trace mismatch");
        }
        bool ok = true;
        std::string actual_detail;
        std::string expected_detail;
        for (std::size_t k = 0; k < ops.array_items.size(); ++k) {
          const JsonValue& op = ops.array_items[k];
          if (!op.is_array() || op.array_items.empty()) {
            bad_vectors("gauge op not array");
          }
          const std::string op_name = jstr(op.array_items[0]);
          bool supported = true;
          if (op_name == "add") {
            gauge.add(jint(op.array_items.at(1)));
          } else if (op_name == "reset") {
            gauge.reset();
          } else if (op_name == "set") {
            gauge.set(jint(op.array_items.at(1)));
          } else if (op_name == "is_full") {
            (void)gauge.is_full();
          } else {
            supported = false;
          }
          const JsonValue& tr = trace.array_items[k];
          const int want_gauge = jint(member(tr, "gauge"));
          const int want_overflow = jint(member(tr, "overflow"));
          const int want_broadcasts = jint(member(tr, "broadcasts"));
          if (!supported || gauge.gauge != want_gauge ||
              gauge.overflow != want_overflow ||
              static_cast<int>(gauge.broadcasts.size()) != want_broadcasts) {
            ok = false;
          }
          actual_detail += "[" + str(gauge.gauge) + "," +
                           str(gauge.overflow) + "," +
                           str(gauge.broadcasts.size()) + "]";
          expected_detail += "[" + str(want_gauge) + "," +
                             str(want_overflow) + "," +
                             str(want_broadcasts) + "]";
        }
        if (ok && !ops.array_items.empty() &&
            jstr(ops.array_items[0].array_items[0]) == "is_full") {
          if (const JsonValue* expected = v.find("expected")) {
            if (expected->is_array() && !expected->array_items.empty()) {
              if (gauge.is_full() != jbool(expected->array_items[0])) {
                ok = false;
              }
            }
          }
        }
        record_vector(stats, group, i, name, ok, actual_detail,
                      expected_detail);
      } else if (group == "blessing") {
        std::map<int, int> counts = jcounts(member(v, "counts_init"));
        const JsonValue& drinks_value = member(v, "drinks_init");
        if (!drinks_value.is_array()) {
          bad_vectors("drinks_init not array");
        }
        std::vector<FamDrinkBlessingData> drinks;
        for (const JsonValue& dv : drinks_value.array_items) {
          drinks.push_back(parse_bless_drink(dv));
        }
        const FamBlessDrinkResult actual = fam_bless_drink_by_id(
            counts, jint(member(v, "drink_id")), drinks, 7);
        bool ok =
            actual.updated_drink_count == jint(member(v, "expected_updated"));
        const std::map<int, int> expected_counts =
            jcounts(member(v, "expected_counts"));
        if (counts != expected_counts) {
          ok = false;
        }
        const JsonValue& expected_drinks = member(v, "expected_drinks");
        if (!expected_drinks.is_array() ||
            expected_drinks.array_items.size() != drinks.size()) {
          ok = false;
        } else {
          for (std::size_t k = 0; k < drinks.size(); ++k) {
            const FamDrinkBlessingData want =
                parse_bless_drink(expected_drinks.array_items[k]);
            if (!same_drink(drinks[k], want)) {
              ok = false;
            }
          }
        }
        record_vector(stats, group, i, name, ok,
                      "{updated=" + str(actual.updated_drink_count) +
                          ", counts=" + str(counts.size()) +
                          ", drinks=" + str(drinks.size()) + "}",
                      "{updated=" + str(jint(member(v, "expected_updated"))) +
                          ", counts=" + str(expected_counts.size()) +
                          ", drinks=" +
                          str(expected_drinks.array_items.size()) + "}");
      } else if (group == "blessed_alcohol") {
        const std::map<int, int> counts =
            jcounts(member(v, "counts"));
        const FamDrinkBlessingData drink =
            parse_bless_drink(member(v, "drink"));
        const int actual = fam_blessed_alcohol(counts, drink);
        const int expected = jint(member(v, "expected"));
        record_vector(stats, group, i, name, actual == expected,
                      str(actual), str(expected));
      } else if (group == "cost_scaler") {
        const int actual = fam_cost_scaler(
            jint64(member(v, "value")), jdouble_or_nan(member(v, "b")),
            jdouble_or_nan(member(v, "c")));
        const int expected = jint(member(v, "expected"));
        record_vector(stats, group, i, name, actual == expected,
                      str(actual), str(expected));
      } else if (group == "change_cost") {
        FamRuleChangeCostInput input;
        input.has_combo_or_partner =
            jbool(member(v, "has_combo_or_partner"));
        input.combo_cost_cached = jint(member(v, "combo_cost_cached"));
        input.level_has_combos = jbool(member(v, "level_has_combos"));
        input.combo_cost_lookup = jint(member(v, "combo_cost_lookup"));
        input.change_count = jint(member(v, "change_count"));
        input.base_change_cost = jint(member(v, "base_change_cost"));
        input.price_scale = jdouble_or_nan(member(v, "price_scale"));
        input.fam_rule_change_mult =
            jdouble_or_nan(member(v, "fam_rule_change_mult"));
        const int actual = fam_rule_change_cost(input);
        const int expected = jint(member(v, "expected"));
        record_vector(stats, group, i, name, actual == expected,
                      str(actual), str(expected));
      } else if (group == "reroll_cost") {
        FamRerollCostInput input;
        input.base_cost = jint(member(v, "base_cost"));
        input.change_count = jint(member(v, "change_count"));
        input.cache_epoch = jint(member(v, "cache_epoch"));
        input.current_epoch = jint(member(v, "current_epoch"));
        input.cached_max = jint(member(v, "cached_max"));
        input.free_count = jint(member(v, "free_count"));
        input.price_scale = jdouble_or_nan(member(v, "price_scale"));
        input.reroll_mult = jdouble_or_nan(member(v, "reroll_mult"));
        const FamRerollCostResult actual = fam_reroll_cost(input);
        const int expected_cost = jint(member(v, "expected_cost"));
        const int expected_epoch = jint(member(v, "expected_epoch"));
        const int expected_max = jint(member(v, "expected_max"));
        const bool ok = actual.cost == expected_cost &&
                        actual.cached_epoch == expected_epoch &&
                        actual.cached_max == expected_max;
        record_vector(stats, group, i, name, ok,
                      "{cost=" + str(actual.cost) + ", epoch=" +
                          str(actual.cached_epoch) + ", max=" +
                          str(actual.cached_max) + "}",
                      "{cost=" + str(expected_cost) + ", epoch=" +
                          str(expected_epoch) + ", max=" + str(expected_max) +
                          "}");
      } else if (group == "selector") {
        const std::vector<FamSelectorItem> items = selector_fixture_items();
        std::vector<FamSelectorCombo> combos;
        FamSelectorCombo combo;
        if (jbool(member(v, "random_pair_combo"))) {
          combo.b_random_pair = true;
          combo.weight = 1.0f;
          combo.weight_scaling = 0;
          combo.change_cost = -1;
        } else {
          combo.b_random_pair = false;
          combo.item_index = 0;
          combo.partner_index = 2;
          combo.weight = 1.0f;
          combo.weight_scaling = 0;
          combo.change_cost = 210;
        }
        combos.push_back(combo);
        const JsonValue& diff_value = member(v, "diff");
        FamSelectorDifficulty diff;
        const JsonValue& ignore_value = member(diff_value, "ignore_ids");
        if (!ignore_value.is_array()) {
          bad_vectors("ignore_ids not array");
        }
        for (const JsonValue& id : ignore_value.array_items) {
          diff.ignore_ids.push_back(jint(id));
        }
        const JsonValue& item_mult = member(diff_value, "item_weight_mult");
        if (!item_mult.is_object()) {
          bad_vectors("item_weight_mult not object");
        }
        for (const auto& entry : item_mult.object_items) {
          diff.item_weight_mult[std::stoi(entry.first)] =
              jfloat(entry.second);
        }
        const JsonValue& combo_mult =
            member(diff_value, "combo_weight_mult");
        if (!combo_mult.is_object()) {
          bad_vectors("combo_weight_mult not object");
        }
        for (const auto& entry : combo_mult.object_items) {
          diff.combo_weight_mult[std::stoi(entry.first)] =
              jfloat(entry.second);
        }
        diff.combo_chance = jdouble(member(diff_value, "combo_chance"));
        const JsonValue& params_value = member(v, "params");
        FamSelectorParams params;
        params.force_combo_attempt =
            jbool(member(params_value, "force_combo_attempt"));
        params.rand15_combo = jint(member(params_value, "rand15_combo"));
        params.rand15_single = jint(member(params_value, "rand15_single"));
        const FamSelectorResult actual = select_fam_skill(
            items, combos, std::vector<FamUnlockedDrink>{},
            jint(member(v, "fam_alcohol")),
            jint(member(v, "fam_alcohol_max")), diff, params);
        const JsonValue& expected = member(v, "expected");
        bool ok = true;
        const JsonValue& exp_item = member(expected, "item_id");
        if (exp_item.is_null()) {
          ok = ok && !actual.item_id.has_value();
        } else {
          ok = ok && actual.item_id.has_value() &&
               *actual.item_id == jint(exp_item);
        }
        const JsonValue& exp_partner = member(expected, "partner_id");
        if (exp_partner.is_null()) {
          ok = ok && !actual.partner_id.has_value();
        } else {
          ok = ok && actual.partner_id.has_value() &&
               *actual.partner_id == jint(exp_partner);
        }
        ok = ok && actual.is_combo == jbool(member(expected, "is_combo"));
        ok = ok && actual.combo_cost == jint(member(expected, "combo_cost"));
        record_vector(stats, group, i, name, ok,
                      format_selector_result(actual),
                      "{item_id=" +
                          (exp_item.is_null() ? std::string("null")
                                              : str(jint(exp_item))) +
                          ", partner_id=" +
                          (exp_partner.is_null() ? std::string("null")
                                                 : str(jint(exp_partner))) +
                          ", is_combo=" +
                          (jbool(member(expected, "is_combo")) ? "true"
                                                               : "false") +
                          ", combo_cost=" +
                          str(jint(member(expected, "combo_cost"))) + "}");
      } else {
        bad_vectors("unknown vector group " + group);
      }
    }
  }

  for (const std::string& group : groups) {
    if (stats.group_total[group] != expected_counts.at(group)) {
      stats.failures.push_back("group " + group + " total " +
                               str(stats.group_total[group]) + " != " +
                               str(expected_counts.at(group)));
    }
    if (stats.group_passed[group] != expected_counts.at(group)) {
      stats.failures.push_back("group " + group + " passed " +
                               str(stats.group_passed[group]) + "/" +
                               str(expected_counts.at(group)));
    }
  }
  for (const std::string& failure : stats.failures) {
    dg_ctx.fail(__FILE__, __LINE__, failure);
  }
  CHECK_EQ(stats.total, static_cast<std::size_t>(136));
  CHECK_EQ(stats.passed, static_cast<std::size_t>(136));
  CHECK_EQ(stats.failures.size(), static_cast<std::size_t>(0));
  if (stats.failures.empty()) {
    std::cout << "[ fam_skill_runtime ] p08 vectors total=" << stats.total
              << " passed=" << stats.passed << " groups=" << groups.size()
              << '\n';
  }
}

TEST_CASE("fam.skill_runtime_recovered_catalog_and_rule_0010") {
  const std::vector<RecoveredFamSkillItem>& skills =
      recovered_fam_skill_items();
  REQUIRE(skills.size() == 19u);
  const std::map<int, int> expected_categories = {
      {1, 2},  {2, 2},  {3, 1},  {4, 1},  {5, 0},  {6, 1},  {7, 3},
      {8, 1},  {9, 3},  {10, 0}, {11, 1}, {12, 3}, {13, 2}, {14, 2},
      {15, 3}, {16, 3}, {17, 2}, {18, 0}, {19, 2},
  };
  for (int id = 1; id <= 19; ++id) {
    const RecoveredFamSkillItem* item = find_recovered_fam_skill_item(id);
    REQUIRE(item != nullptr);
    CHECK_EQ(item->skill_item_id, id);
    CHECK_EQ(item->enabled, id != 5 && id != 10 && id != 16);
    CHECK_EQ(item->cutin_category, expected_categories.at(id));
    const std::string expected_name =
        "DA_FamSkillItem_00" + (id < 10 ? std::string("0") : std::string()) +
        std::to_string(id);
    CHECK_EQ(item->name, expected_name);
    CHECK_EQ(item->item_name_key,
             "SYS_01RUL_" + (id < 10 ? std::string("0") : std::string()) +
                 std::to_string(id) + "_00");
    CHECK_EQ(item->in_main_game_rule_list, id != 10);
    CHECK_EQ(item->in_suggest_switch, id != 10);
  }
  CHECK(find_recovered_fam_skill_item(0) == nullptr);
  CHECK(find_recovered_fam_skill_item(20) == nullptr);
  CHECK(find_recovered_fam_skill_item(99) == nullptr);
  CHECK(!recovered_fam_skill_enabled(99));
  CHECK(!recovered_fam_skill_in_main_rule(99));
  CHECK(!recovered_fam_skill_in_suggest_switch(99));

  const RecoveredFamSkillItem* item1 = find_recovered_fam_skill_item(1);
  REQUIRE(item1 != nullptr);
  CHECK_EQ(item1->cutin_category_raw,
           std::string("EBCS_FamTrickCategory::Rule"));
  REQUIRE(item1->effects.size() == 2u);
  CHECK_EQ(item1->effects[0].ability_class,
           std::string("BCS_FamSkillAbility_MultiplyGlassAlcohol"));
  CHECK(item1->effects[0].has_magnitude);
  CHECK(item1->effects[0].magnitude == 2.0);
  CHECK_EQ(item1->effects[1].ability_class,
           std::string("BCS_FamSkillAbility_MultiplyCostCoin"));
  CHECK(item1->effects[1].has_magnitude);
  CHECK(item1->effects[1].magnitude == 2.0);

  const RecoveredFamSkillItem* item2 = find_recovered_fam_skill_item(2);
  REQUIRE(item2 != nullptr);
  REQUIRE(item2->effects.size() == 2u);
  CHECK(item2->effects[0].magnitude == 3.0);
  CHECK(item2->effects[1].magnitude == 3.0);

  const RecoveredFamSkillItem* item5 = find_recovered_fam_skill_item(5);
  REQUIRE(item5 != nullptr);
  CHECK(!item5->enabled);
  CHECK_EQ(item5->cutin_category, 0);
  CHECK_EQ(item5->required_unlocked_special_drink_count, 1);
  CHECK(item5->required_unlocked_drink_ids.empty());
  CHECK_EQ(item5->required_fam_alcohol_percent, 0);
  REQUIRE(item5->effects.size() == 1u);
  CHECK_EQ(item5->effects[0].ability_class,
           std::string("GA_FamSkillEffect_InfernoSeven_C"));
  CHECK(!item5->effects[0].has_magnitude);

  const RecoveredFamSkillItem* item6 = find_recovered_fam_skill_item(6);
  REQUIRE(item6 != nullptr);
  CHECK(item6->enabled);
  CHECK_EQ(item6->cutin_category, 1);
  CHECK_EQ(item6->required_unlocked_special_drink_count, 0);
  CHECK(item6->required_unlocked_drink_ids ==
        std::vector<int>({120}));
  CHECK_EQ(item6->required_fam_alcohol_percent, 50);
  CHECK_EQ(item6->item_name_key, std::string("SYS_01RUL_06_00"));
  CHECK(item6->in_main_game_rule_list);
  CHECK(item6->in_suggest_switch);

  const RecoveredFamSkillItem* item7 = find_recovered_fam_skill_item(7);
  REQUIRE(item7 != nullptr);
  CHECK_EQ(item7->required_unlocked_special_drink_count, 2);
  CHECK_EQ(item7->cutin_category, 3);

  const RecoveredFamSkillItem* item10 = find_recovered_fam_skill_item(10);
  REQUIRE(item10 != nullptr);
  CHECK(!item10->enabled);
  CHECK_EQ(item10->cutin_category, 0);
  CHECK(item10->cutin_category_raw.empty());
  CHECK(item10->effects.empty());
  CHECK_EQ(item10->item_name_key, std::string("SYS_01RUL_10_00"));
  CHECK(!item10->in_main_game_rule_list);
  CHECK(!item10->in_suggest_switch);

  const RecoveredFamSkillItem* item16 = find_recovered_fam_skill_item(16);
  REQUIRE(item16 != nullptr);
  CHECK(!item16->enabled);
  CHECK_EQ(item16->cutin_category, 3);
  CHECK(item16->in_main_game_rule_list);

  const RecoveredFamSkillItem* item18 = find_recovered_fam_skill_item(18);
  REQUIRE(item18 != nullptr);
  CHECK(item18->enabled);
  CHECK_EQ(item18->cutin_category, 0);
  CHECK(item18->in_main_game_rule_list);
  REQUIRE(item18->effects.size() == 1u);
  CHECK_EQ(item18->effects[0].ability_class,
           std::string("BCS_FamSkillAbility_SealRandomTricks"));

  // Main game rule hard modifiers (b17 + p08 data_evidence).
  const RecoveredMainGameRule& rule = recovered_main_game_rule();
  CHECK_EQ(rule.fam_skill_item_ids.size(), 18u);
  CHECK(rule.fam_skill_item_ids ==
        std::vector<int>({1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 13, 14, 15, 16,
                          17, 18, 19}));
  CHECK(rule.ignore_alcohol_condition_ids == std::vector<int>({6}));
  REQUIRE(rule.combo_weight_multipliers.size() == 1u);
  CHECK_EQ(rule.combo_weight_multipliers[0].skill_item_id, 6);
  CHECK(rule.combo_weight_multipliers[0].multiplier == 2.0f);
  CHECK(rule.fam_alcohol_max_multiplier == 1.5f);
  CHECK_EQ(rule.initial_alcohol_max, 14);

  // Rule 0010 helper surfaces remain separate from enabled rule 0018.
  CHECK(!recovered_fam_skill_enabled(10));
  CHECK(!recovered_fam_skill_in_main_rule(10));
  CHECK(!recovered_fam_skill_in_suggest_switch(10));
  CHECK(recovered_fam_skill_enabled(18));
  CHECK(recovered_fam_skill_in_main_rule(18));
  CHECK(recovered_fam_skill_in_suggest_switch(18));
  CHECK(recovered_fam_suggest_switch_ids() == rule.fam_skill_item_ids);
  CHECK_EQ(recovered_fam_suggest_switch_ids().size(), 18u);

  // Game levels: 5 levels, 111 rounds total (level 5 has 99), reroll bases and
  // combo chances exactly as recovered.
  const std::vector<RecoveredGameLevel>& levels = recovered_game_levels();
  REQUIRE(levels.size() == 5u);
  const std::vector<int> expected_reroll_bases = {10, 20, 30, 40, 50};
  const std::vector<double> expected_combo_chances = {0.0, 0.4, 0.7, 1.0, 0.0};
  const std::vector<int> expected_random_pairs = {0, 1, 1, 1, 0};
  const std::vector<int> expected_item_counts = {5, 7, 11, 14, 14};
  const std::vector<int> expected_combo_counts = {0, 6, 9, 15, 0};
  std::size_t total_rounds = 0;
  for (std::size_t i = 0; i < levels.size(); ++i) {
    const RecoveredGameLevel& level = levels[i];
    CHECK_EQ(level.level_index, static_cast<int>(i) + 1);
    CHECK_EQ(level.reroll_cost_base, expected_reroll_bases[i]);
    CHECK(level.fam_skill_combo_base_chance == expected_combo_chances[i]);
    CHECK_EQ(level.fam_skill_item_ids.size(),
             static_cast<std::size_t>(expected_item_counts[i]));
    CHECK_EQ(level.fam_skill_combos_count, expected_combo_counts[i]);
    CHECK_EQ(level.random_pair_combos, expected_random_pairs[i]);
    CHECK_EQ(level.random_fam_skill_pair_cost_percent, 100);
    total_rounds += level.rounds.size();
    CHECK_EQ(level.name, "DA_GameLevel_0" + std::to_string(i + 1));
  }
  CHECK_EQ(total_rounds, 111u);
  const RecoveredGameLevel* level1 = find_recovered_game_level(1);
  REQUIRE(level1 != nullptr);
  CHECK(level1->fam_skill_item_ids == std::vector<int>({1, 3, 4, 5, 7}));
  const RecoveredGameLevel* level5 = find_recovered_game_level(5);
  REQUIRE(level5 != nullptr);
  CHECK_EQ(level5->rounds.size(), 99u);
  CHECK_EQ(level5->rounds.back().internal_level, 12);
  CHECK_EQ(level5->rounds.back().fam_table_level, 3);
  CHECK_EQ(level5->rounds.back().fam_alcohol_max, 258);
  CHECK_EQ(level5->rounds.back().reroll_cost_base_override, 60);
  CHECK(find_recovered_game_level(0) == nullptr);
  CHECK(find_recovered_game_level(6) == nullptr);

  // Drinks catalog: 12 drinks, ids 10..120.
  const std::vector<RecoveredDrink>& drinks = recovered_drinks();
  REQUIRE(drinks.size() == 12u);
  for (std::size_t i = 0; i < drinks.size(); ++i) {
    CHECK_EQ(drinks[i].drink_id, static_cast<int>((i + 1) * 10));
  }
  const RecoveredDrink* drink10 = find_recovered_drink(10);
  REQUIRE(drink10 != nullptr);
  CHECK_EQ(drink10->alcohol, 1);
  CHECK(!drink10->is_special);
  CHECK(!drink10->draw_only_by_transform);
  const RecoveredDrink* drink30 = find_recovered_drink(30);
  REQUIRE(drink30 != nullptr);
  CHECK_EQ(drink30->alcohol, -3);
  CHECK(!drink30->is_special);
  CHECK(drink30->draw_only_by_transform);
  const RecoveredDrink* drink40 = find_recovered_drink(40);
  REQUIRE(drink40 != nullptr);
  CHECK_EQ(drink40->alcohol, 9);
  CHECK(!drink40->is_special);
  CHECK(drink40->draw_only_by_transform);
  const RecoveredDrink* drink50 = find_recovered_drink(50);
  REQUIRE(drink50 != nullptr);
  CHECK(drink50->is_special);
  CHECK(!drink50->draw_only_by_transform);
  const RecoveredDrink* drink120 = find_recovered_drink(120);
  REQUIRE(drink120 != nullptr);
  CHECK_EQ(drink120->alcohol, 1);
  CHECK(drink120->is_special);
  CHECK(drink120->draw_only_by_transform);
  CHECK(find_recovered_drink(0) == nullptr);

  // Cut-in asset table: 9 entries in EBCS_FamTrickCutIn order.
  const std::vector<RecoveredTrickCutinAsset>& cutins =
      recovered_trick_cutins();
  REQUIRE(cutins.size() == 9u);
  const std::vector<std::string> expected_cutin_keys = {
      "EBCS_FamTrickCutIn::Bottle",      "EBCS_FamTrickCutIn::Rule",
      "EBCS_FamTrickCutIn::Card",        "EBCS_FamTrickCutIn::BottleBottle",
      "EBCS_FamTrickCutIn::BottleRule",  "EBCS_FamTrickCutIn::BottleCard",
      "EBCS_FamTrickCutIn::RuleRule",    "EBCS_FamTrickCutIn::RuleCard",
      "EBCS_FamTrickCutIn::CardCard",
  };
  for (std::size_t i = 0; i < cutins.size(); ++i) {
    CHECK_EQ(cutins[i].key, expected_cutin_keys[i]);
    CHECK(cutins[i].asset.rfind("/Game/Bacchus/Art/Character/Fam/Animation/"
                               "T_FAM_TRICK/",
                               0) == 0);
  }
  CHECK_EQ(cutins[0].asset,
           std::string("/Game/Bacchus/Art/Character/Fam/Animation/"
                       "T_FAM_TRICK/PF_FAM_TRICK_TYPE-BOTTLE"));

  // Deck template: 20 slots, all null.
  CHECK_EQ(recovered_fam_skill_deck_slots(), 20);
  CHECK_EQ(recovered_fam_skill_deck_null_slots(), 20);
}

TEST_CASE("fam.skill_runtime_manifest_and_cutin_integration") {
  const FamManifest manifest = load_fam_manifest_file(DG_FAM_MANIFEST_PATH);
  const FamTrickFlow& flow = manifest.trick;

  // Manifest skill items inherit recovered fields when the manifest omits
  // them (existing b17 manifest carries only id/name/category/effects).
  const FamSkillItem* item1 = flow.find_skill_item(1);
  REQUIRE(item1 != nullptr);
  CHECK_EQ(item1->cutin_category_value, 2);
  CHECK(item1->enabled);
  CHECK_EQ(item1->item_name_key, std::string("SYS_01RUL_01_00"));
  CHECK_EQ(item1->required_fam_alcohol_percent, 0);
  CHECK(item1->required_unlocked_drink_ids.empty());

  const FamSkillItem* item5 = flow.find_skill_item(5);
  REQUIRE(item5 != nullptr);
  CHECK_EQ(item5->cutin_category_value, 0);
  CHECK(!item5->enabled);
  CHECK_EQ(item5->required_unlocked_special_drink_count, 1);

  const FamSkillItem* item6 = flow.find_skill_item(6);
  REQUIRE(item6 != nullptr);
  CHECK_EQ(item6->cutin_category_value, 1);
  CHECK(item6->enabled);
  CHECK_EQ(item6->required_unlocked_special_drink_count, 0);
  CHECK(item6->required_unlocked_drink_ids == std::vector<int>({120}));
  CHECK_EQ(item6->required_fam_alcohol_percent, 50);
  CHECK_EQ(item6->item_name_key, std::string("SYS_01RUL_06_00"));

  const FamSkillItem* item7 = flow.find_skill_item(7);
  REQUIRE(item7 != nullptr);
  CHECK_EQ(item7->required_unlocked_special_drink_count, 2);
  CHECK_EQ(item7->cutin_category_value, 3);

  const FamSkillItem* item10 = flow.find_skill_item(10);
  REQUIRE(item10 != nullptr);
  CHECK(!item10->enabled);
  CHECK_EQ(item10->cutin_category_value, 0);
  CHECK_EQ(item10->item_name_key, std::string("SYS_01RUL_10_00"));

  const FamSkillItem* item16 = flow.find_skill_item(16);
  REQUIRE(item16 != nullptr);
  CHECK(!item16->enabled);
  CHECK_EQ(item16->cutin_category_value, 3);

  const FamSkillItem* item18 = flow.find_skill_item(18);
  REQUIRE(item18 != nullptr);
  CHECK(item18->enabled);
  CHECK_EQ(item18->cutin_category_value, 0);

  // Cut-in category combiner -> manifest enum keys.
  CHECK_EQ(fam_cutin_category_from_string("None"), 0);
  CHECK_EQ(fam_cutin_category_from_string("Bottle"), 1);
  CHECK_EQ(fam_cutin_category_from_string("Rule"), 2);
  CHECK_EQ(fam_cutin_category_from_string("Card"), 3);
  CHECK_EQ(fam_cutin_category_from_string("EBCS_FamTrickCategory::Card"), 3);
  CHECK_EQ(fam_cutin_category_from_string("Unknown"), 0);
  CHECK_EQ(std::string(fam_trick_category_name(0)), std::string("None"));
  CHECK_EQ(std::string(fam_trick_category_name(5)), std::string("Unknown"));
  const std::vector<std::string> expected_keys = {
      "",     "Bottle", "Rule",        "Card",     "BottleBottle",
      "BottleRule", "BottleCard", "RuleRule", "RuleCard", "CardCard",
  };
  for (int category = 0; category <= 9; ++category) {
    const std::string key = fam_cutin_key_for_category(category);
    CHECK_EQ(key, expected_keys[static_cast<std::size_t>(category)]);
    if (category >= 1) {
      CHECK(flow.find_cutin(key) != nullptr);
    }
  }
  CHECK_EQ(fam_cutin_key_for_category(10), std::string());
  CHECK_EQ(fam_cutin_key_for_category(255), std::string());

  CHECK_EQ(flow.combined_cutin_category({}), 0);
  CHECK_EQ(flow.combined_cutin_key({}), std::string());
  CHECK_EQ(flow.combined_cutin_category({1}), 2);
  CHECK_EQ(flow.combined_cutin_key({1}), std::string("Rule"));
  CHECK_EQ(flow.combined_cutin_category({3}), 1);
  CHECK_EQ(flow.combined_cutin_category({1, 3}), 5);
  CHECK_EQ(flow.combined_cutin_key({1, 3}), std::string("BottleRule"));
  CHECK_EQ(flow.combined_cutin_category({3, 1}), 5);
  CHECK_EQ(flow.combined_cutin_category({3, 3}), 4);
  CHECK_EQ(flow.combined_cutin_key({3, 3}), std::string("BottleBottle"));
  CHECK_EQ(flow.combined_cutin_category({1, 1}), 7);
  CHECK_EQ(flow.combined_cutin_category({7, 7}), 9);
  CHECK_EQ(flow.combined_cutin_key({7, 7}), std::string("CardCard"));
  CHECK_EQ(flow.combined_cutin_category({7, 9}), 9);
  CHECK_EQ(flow.combined_cutin_category({2, 9}), 8);
  CHECK_EQ(flow.combined_cutin_key({2, 9}), std::string("RuleCard"));
  CHECK_EQ(flow.combined_cutin_category({3, 7}), 6);
  CHECK_EQ(flow.combined_cutin_key({3, 7}), std::string("BottleCard"));
  CHECK_EQ(flow.combined_cutin_category({1, 0}), 2);  // null slot skipped
  CHECK_EQ(flow.combined_cutin_key({0, 3}), std::string("Bottle"));
  CHECK_EQ(flow.combined_cutin_category({0, 0}), 0);
  // Only the first two non-null items are combined.
  CHECK_EQ(flow.combined_cutin_category({1, 3, 7}), 5);
  CHECK_EQ(flow.combined_cutin_key({1, 3, 7}), std::string("BottleRule"));
  // Rule 0018 category None pairs with Bottle -> one zero category => 0.
  CHECK_EQ(flow.combined_cutin_category({18}), 0);
  CHECK_EQ(flow.combined_cutin_category({18, 3}), 0);
  CHECK_EQ(flow.combined_cutin_key({18, 3}), std::string());

  // Eligibility helper on manifest items.
  FamUnlockedDrink drink10;
  drink10.drink_id = 10;
  drink10.enabled = true;
  drink10.is_special = false;
  drink10.draw_only_by_transform = false;
  FamUnlockedDrink drink50 = drink10;
  drink50.drink_id = 50;
  drink50.is_special = true;
  FamUnlockedDrink drink60 = drink50;
  drink60.drink_id = 60;
  FamUnlockedDrink drink120 = drink50;
  drink120.drink_id = 120;
  drink120.draw_only_by_transform = true;

  CHECK(!skill_item_eligible(*item6, {}, 6, 12));
  CHECK(!skill_item_eligible(*item6, {drink10}, 6, 12));
  CHECK(skill_item_eligible(*item6, {drink120}, 6, 12));
  CHECK(!skill_item_eligible(*item6, {drink120}, 5, 12));
  CHECK(skill_item_eligible(*item6, {drink120}, 5, 12, true));
  CHECK(!skill_item_eligible(*item6, {drink120}, 6, 0));

  CHECK(!skill_item_eligible(*item5, {drink10}, 0, 12));
  CHECK(skill_item_eligible(*item5, {drink50}, 0, 12));
  CHECK(!skill_item_eligible(*item5, {drink120}, 0, 12));
  CHECK(skill_item_eligible(*item5, {drink120, drink50}, 0, 12));

  CHECK(!skill_item_eligible(*item7, {drink50, drink10}, 0, 12));
  CHECK(skill_item_eligible(*item7, {drink50, drink60}, 0, 12));
  CHECK(!skill_item_eligible(*item7, {drink50, drink120}, 0, 12));
  CHECK(skill_item_eligibility(*item6).required_unlocked_drink_ids ==
        std::vector<int>({120}));

  // Disabled selector gate for ids 5/10/16; enabled id 18 is selectable.
  const std::vector<FamUnlockedDrink> all_drinks = {drink10, drink50, drink60,
                                                    drink120};
  for (int disabled_id : {5, 10, 16}) {
    const FamSkillItem* item = flow.find_skill_item(disabled_id);
    REQUIRE(item != nullptr);
    FamSelectorItem selector_item;
    selector_item.id = item->id;
    selector_item.enabled = item->enabled;
    selector_item.weight = 100.0f;
    selector_item.weight_scaling = 0;
    selector_item.cutin_category = item->cutin_category_value;
    selector_item.required_fam_alcohol_percent =
        item->required_fam_alcohol_percent;
    selector_item.required_unlocked_special_drink_count =
        item->required_unlocked_special_drink_count;
    selector_item.required_unlocked_drink_ids =
        item->required_unlocked_drink_ids;
    const FamSelectorResult result = select_fam_skill(
        {selector_item}, {}, all_drinks, 6, 12, FamSelectorDifficulty{},
        FamSelectorParams{});
    CHECK(!result.item_id.has_value());
    CHECK(!result.partner_id.has_value());
    CHECK(!result.is_combo);
    CHECK_EQ(result.combo_cost, -1);
  }
  {
    const FamSkillItem* item18 = flow.find_skill_item(18);
    REQUIRE(item18 != nullptr);
    FamSelectorItem selector_item;
    selector_item.id = item18->id;
    selector_item.enabled = item18->enabled;
    selector_item.weight = 1.0f;
    const FamSelectorResult result = select_fam_skill(
        {selector_item}, {}, {}, 0, 12, FamSelectorDifficulty{},
        FamSelectorParams{});
    REQUIRE(result.item_id.has_value());
    CHECK_EQ(*result.item_id, 18);
    CHECK(!result.is_combo);
  }

  // Catalog built selector across all 19 manifest skills: only ids 1..9,
  // 11..19 (16 enabled items) can be selected.
  std::vector<FamSelectorItem> all_items;
  for (const FamSkillItem& item : flow.skill_items) {
    FamSelectorItem selector_item;
    selector_item.id = item.id;
    selector_item.enabled = item.enabled;
    selector_item.cutin_category = item.cutin_category_value;
    selector_item.weight = 1.0f;
    selector_item.weight_scaling = 0;
    selector_item.change_cost = 100;
    selector_item.required_fam_alcohol_percent =
        item.required_fam_alcohol_percent;
    selector_item.required_unlocked_special_drink_count =
        item.required_unlocked_special_drink_count;
    selector_item.required_unlocked_drink_ids =
        item.required_unlocked_drink_ids;
    all_items.push_back(selector_item);
  }
  {
    FamSelectorParams params;
    params.rand15_single = 0;
    const FamSelectorResult first = select_fam_skill(
        all_items, {}, all_drinks, 6, 12, FamSelectorDifficulty{}, params);
    REQUIRE(first.item_id.has_value());
    CHECK_EQ(*first.item_id, 1);
    CHECK(!first.is_combo);
    params.rand15_single = 32767;
    const FamSelectorResult last = select_fam_skill(
        all_items, {}, all_drinks, 6, 12, FamSelectorDifficulty{}, params);
    REQUIRE(last.item_id.has_value());
    CHECK_EQ(*last.item_id, 19);
  }
  {
    // Item 6 requires 50% alcohol and drink 120: without it the selector
    // falls through to the next eligible items and never selects disabled 5.
    std::vector<FamSelectorItem> restricted = all_items;
    FamSelectorParams params;
    params.rand15_single = 0;
    const FamSelectorResult without_drink = select_fam_skill(
        restricted, {}, {drink50, drink60}, 6, 12, FamSelectorDifficulty{},
        params);
    REQUIRE(without_drink.item_id.has_value());
    CHECK_EQ(*without_drink.item_id, 1);
    // Item 1..4 are all eligible; give only item 6 a positive weight and no
    // required drink: selection returns null (item 6 ineligible, 5 disabled).
    std::vector<FamSelectorItem> item6_only;
    for (const FamSelectorItem& item : restricted) {
      if (item.id == 6) {
        FamSelectorItem only = item;
        only.weight = 1.0f;
        // Drop the required drink override for this probe: still pct 50.
        only.required_unlocked_drink_ids.clear();
        item6_only.push_back(only);
      }
    }
    const FamSelectorResult half_alcohol = select_fam_skill(
        item6_only, {}, {}, 5, 12, FamSelectorDifficulty{}, params);
    CHECK(!half_alcohol.item_id.has_value());
    const FamSelectorResult full_alcohol = select_fam_skill(
        item6_only, {}, {}, 6, 12, FamSelectorDifficulty{}, params);
    REQUIRE(full_alcohol.item_id.has_value());
    CHECK_EQ(*full_alcohol.item_id, 6);
  }

  // GetCurrentFamAlcoholMax (0x144df0df0): missing -> 12; otherwise
  // max(1, round(FamAlcoholMax * FamAlcoholMaxMultiplier)).
  CHECK_EQ(fam_current_alcohol_max(std::nullopt, 1.5f), 12);
  CHECK_EQ(fam_current_alcohol_max(14, 1.5f), 21);
  CHECK_EQ(fam_current_alcohol_max(10, 1.5f), 15);
  CHECK_EQ(fam_current_alcohol_max(14, 1.0f), 14);
  CHECK_EQ(fam_current_alcohol_max(0, 1.5f), 1);
  CHECK_EQ(fam_current_alcohol_max(-4, 1.5f), 1);

  // Gauge broadcast payload check in addition to the vector counts.
  {
    FamRuleGauge gauge;
    gauge.add(2);
    REQUIRE(gauge.broadcasts.size() == 1u);
    CHECK_EQ(gauge.broadcasts[0].gauge, 2);
    CHECK_EQ(gauge.broadcasts[0].max, 3);
    gauge.add(2);
    gauge.add(2);  // total = 3 + 1 + 2 = 6 -> overflow 3, gauge unchanged
    CHECK_EQ(gauge.gauge, 3);
    CHECK_EQ(gauge.overflow, 3);
    CHECK_EQ(gauge.broadcasts.size(), 2u);
    gauge.add(2);  // total = 3 + 3 + 2 = 8 -> overflow 5, no new broadcast
    CHECK_EQ(gauge.gauge, 3);
    CHECK_EQ(gauge.overflow, 5);
    CHECK_EQ(gauge.broadcasts.size(), 2u);
    gauge.reset();  // carry min(3, 5) = 3 -> overflow 2, gauge stays 3
    CHECK_EQ(gauge.gauge, 3);
    CHECK_EQ(gauge.overflow, 2);
    CHECK_EQ(gauge.broadcasts.size(), 2u);
    gauge.reset();  // carry min(3, 2) = 2 -> overflow 0, gauge 2
    CHECK_EQ(gauge.gauge, 2);
    CHECK_EQ(gauge.overflow, 0);
    CHECK_EQ(gauge.broadcasts.size(), 3u);
    CHECK_EQ(gauge.broadcasts[2].gauge, 2);
    gauge.reset();
    CHECK_EQ(gauge.gauge, 0);
    CHECK_EQ(gauge.broadcasts.size(), 4u);
  }

  // Recovered condition routing in build_trick_cutin_sequence.
  FamTrickCutInRequest legacy;
  legacy.cutin_key = "Bottle";
  legacy.table_level = 4;
  const FamSequence legacy_seq = build_trick_cutin_sequence(manifest, legacy);
  CHECK(legacy_seq.valid);
  REQUIRE(legacy_seq.steps.size() == 4u);
  CHECK(legacy_seq.steps[2].kind == FamStepKind::PlayCutIn);
  CHECK(legacy_seq.steps[3].kind == FamStepKind::PlayAnimation);

  FamTrickCutInRequest recovered;
  recovered.cutin_key = "Bottle";
  recovered.table_level = 4;
  recovered.use_recovered_conditions = true;
  recovered.computed_cutin_category = 0;
  {
    // Script-exact ThenCommands: Wait -> FullscreenMovie -> trailing idle.
    // The sound switch lives in ElseCommands and is not emitted here.
    const FamSequence seq = build_trick_cutin_sequence(manifest, recovered);
    CHECK(seq.valid);
    REQUIRE(seq.steps.size() == 3u);
    CHECK(seq.steps[0].kind == FamStepKind::Wait);
    CHECK(seq.steps[1].kind == FamStepKind::FullscreenMovie);
    CHECK_EQ(seq.steps[1].asset, std::string("T_FAM_RULE_CUTIN"));
    CHECK(seq.steps[2].kind == FamStepKind::PlayAnimation);
  }
  // Movie branch does not require a cut-in key at all.
  {
    FamTrickCutInRequest empty_movie = recovered;
    empty_movie.cutin_key.clear();
    const FamSequence seq = build_trick_cutin_sequence(manifest, empty_movie);
    CHECK(seq.valid);
    CHECK_EQ(seq.steps.size(), 3u);
  }
  recovered.computed_cutin_category = 1;
  {
    const FamSequence seq = build_trick_cutin_sequence(manifest, recovered);
    CHECK(seq.valid);
    REQUIRE(seq.steps.size() == 4u);
    CHECK(seq.steps[1].kind == FamStepKind::PlaySound);
    CHECK_EQ(seq.steps[1].asset, std::string("FemmeTrick_Bottle"));
    CHECK(seq.steps[2].kind == FamStepKind::PlayCutIn);
    CHECK_EQ(seq.steps[2].flipbook,
             std::string("PF_FAM_TRICK_TYPE-BOTTLE"));
  }
  // Empty cutin_key is derived from the computed category.
  {
    FamTrickCutInRequest derived = recovered;
    derived.cutin_key.clear();
    derived.table_level = 3;
    derived.computed_cutin_category = 5;  // BottleRule
    const FamSequence seq = build_trick_cutin_sequence(manifest, derived);
    CHECK(seq.valid);
    REQUIRE(seq.steps.size() == 3u);
    CHECK_EQ(seq.steps[1].asset, std::string("FemmeTrick_Combo1"));
    CHECK_EQ(seq.steps[2].flipbook,
             std::string("PF_FAM_TRICK_TYPE-BOTTLE-RULE"));
    derived.table_level = 4;
    const FamSequence combo2 =
        build_trick_cutin_sequence(manifest, derived);
    CHECK(combo2.valid);
    REQUIRE(combo2.steps.size() == 4u);
    CHECK_EQ(combo2.steps[1].asset, std::string("FemmeTrick_Combo2"));
    CHECK(combo2.steps[3].kind == FamStepKind::PlayAnimation);
  }
  // Explicit key must agree with the recovered computed category.
  {
    FamTrickCutInRequest mismatch = recovered;
    mismatch.computed_cutin_category = 1;
    mismatch.cutin_key = "Rule";
    const FamSequence seq = build_trick_cutin_sequence(manifest, mismatch);
    CHECK(!seq.valid);
    CHECK(seq.error.find("does not match computed FamTrickCutIn category") !=
          std::string::npos);
  }
  // In-scene branch with category 0 has no key to derive from.
  {
    FamTrickCutInRequest no_key = recovered;
    no_key.computed_cutin_category = 0;
    no_key.cutin_condition_op = 1;  // Ne -> false for category 0
    no_key.cutin_key.clear();
    const FamSequence seq = build_trick_cutin_sequence(manifest, no_key);
    CHECK(!seq.valid);
    CHECK(seq.error.find("does not map to a cut-in enum key") !=
          std::string::npos);
  }
  // Non-default operator/rhs prove the evaluator is actually called.
  recovered.computed_cutin_category = 1;
  recovered.cutin_condition_op = 1;  // Ne -> 1 != 0 true -> movie branch
  recovered.cutin_condition_rhs = 0;
  {
    const FamSequence seq = build_trick_cutin_sequence(manifest, recovered);
    CHECK(seq.valid);
    REQUIRE(seq.steps.size() == 3u);
    CHECK(seq.steps[1].kind == FamStepKind::FullscreenMovie);
  }
  recovered.computed_cutin_category = 0;
  recovered.cutin_condition_op = 1;  // Ne -> 0 != 0 false -> in-scene
  {
    const FamSequence seq = build_trick_cutin_sequence(manifest, recovered);
    CHECK(seq.valid);
    REQUIRE(seq.steps.size() == 4u);
    CHECK(seq.steps[2].kind == FamStepKind::PlayCutIn);
    CHECK_EQ(seq.steps[2].flipbook,
             std::string("PF_FAM_TRICK_TYPE-BOTTLE"));
  }
  recovered.cutin_condition_op = 0;
  recovered.cutin_condition_rhs = 0;
  recovered.computed_cutin_category = 1;

  // Recovered trailing table-level condition.
  recovered.table_level = 3;
  {
    const FamSequence seq = build_trick_cutin_sequence(manifest, recovered);
    CHECK(seq.valid);
    CHECK_EQ(seq.steps.size(), 3u);  // default rhs 4 -> 3 == 4 false
  }
  recovered.trailing_level_op = 5;  // Ge
  recovered.trailing_level_rhs = 3;
  {
    const FamSequence seq = build_trick_cutin_sequence(manifest, recovered);
    CHECK(seq.valid);
    REQUIRE(seq.steps.size() == 4u);
    CHECK(seq.steps[3].kind == FamStepKind::PlayAnimation);
    CHECK_EQ(seq.steps[3].animation,
             std::string("DA_FamAnim_Idle_C_06_Loop"));
  }
  recovered.trailing_level_op = 0;  // Equal
  recovered.trailing_level_rhs = 3;
  {
    const FamSequence seq = build_trick_cutin_sequence(manifest, recovered);
    CHECK(seq.valid);
    CHECK_EQ(seq.steps.size(), 4u);
  }
  recovered.trailing_level_rhs = -1;  // falls back to manifest value 4
  {
    const FamSequence seq = build_trick_cutin_sequence(manifest, recovered);
    CHECK(seq.valid);
    CHECK_EQ(seq.steps.size(), 3u);
  }
  recovered.trailing_level_predicate = [](int) { return false; };
  recovered.trailing_level_rhs = 3;  // predicate still wins over evaluator
  {
    const FamSequence seq = build_trick_cutin_sequence(manifest, recovered);
    CHECK(seq.valid);
    CHECK_EQ(seq.steps.size(), 3u);
  }

  // Explicit manifest recovered fields override catalog defaults.
  const char* custom_manifest = R"JSON({
    "schema": "dgps4.fam-runtime.v1",
    "animations": [],
    "media_sources": [],
    "flipbooks": [],
    "trick": {
      "cutins": [],
      "skill_items": [
        {"id": 10, "name": "Custom10", "cutin_category": "Bottle",
         "cutin_category_value": 1, "enabled": true,
         "required_unlocked_special_drink_count": 2,
         "required_unlocked_drink_ids": [50, 60],
         "required_fam_alcohol_percent": 75,
         "item_name_key": "CUSTOM_KEY_10", "effects": []}
      ]
    },
    "chooser": {}
  })JSON";
  const FamManifest custom =
      parse_fam_manifest(custom_manifest, "custom-manifest.json");
  const FamSkillItem* custom10 = custom.trick.find_skill_item(10);
  REQUIRE(custom10 != nullptr);
  CHECK(custom10->enabled);
  CHECK_EQ(custom10->cutin_category_value, 1);
  CHECK_EQ(custom10->required_unlocked_special_drink_count, 2);
  CHECK(custom10->required_unlocked_drink_ids == std::vector<int>({50, 60}));
  CHECK_EQ(custom10->required_fam_alcohol_percent, 75);
  CHECK_EQ(custom10->item_name_key, std::string("CUSTOM_KEY_10"));
  CHECK_EQ(custom.trick.combined_cutin_category({10, 10}), 4);
}
