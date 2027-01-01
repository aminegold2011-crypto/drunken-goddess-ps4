// p15 parity test: every recovered p04 reference-model vector
// (analysis/gameplay/bar_rule_vectors.json, schema
// dgps4.rev.bar_rules_vectors.merged/1) is executed against the production C++
// rule functions in src/gameplay/bar_rules.* and compared to the expected
// output. Float outputs are compared within 1e-6 absolute tolerance (the
// committed JSON rounds display values; see float32_notes in the vector file).
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <exception>
#include <limits>
#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "gameplay/bar_rules.h"
#include "gameplay/data/json.h"
#include "test_harness.h"

using namespace dg::gameplay::bar;
using dg::gameplay::data::JsonValue;

#ifndef DG_BAR_RULE_VECTORS_PATH
#error "DG_BAR_RULE_VECTORS_PATH must be defined by the build"
#endif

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

JsonValue jnum(double value) { return JsonValue::make_number(value); }
JsonValue jbool(bool value) { return JsonValue::make_bool(value); }
JsonValue jstr(std::string value) { return JsonValue::make_string(std::move(value)); }
JsonValue jarr(JsonValue::Array values) { return JsonValue::make_array(std::move(values)); }
JsonValue jobj(JsonValue::Object values) { return JsonValue::make_object(std::move(values)); }

JsonValue jint_array(const std::vector<int>& values) {
  JsonValue::Array out;
  out.reserve(values.size());
  for (int v : values) {
    out.push_back(jnum(v));
  }
  return jarr(std::move(out));
}

std::string strength_text(DrinkStrength s) {
  return s == DrinkStrength::Strong ? "strong" : "weak";
}

JsonValue jstrength_array(const std::vector<DrinkStrength>& values) {
  JsonValue::Array out;
  out.reserve(values.size());
  for (DrinkStrength s : values) {
    out.push_back(jstr(strength_text(s)));
  }
  return jarr(std::move(out));
}

std::string json_text(const JsonValue& value);

std::string object_text(const JsonValue& value) {
  std::string out = "{";
  bool first = true;
  for (const auto& kv : value.as_object()) {
    if (!first) {
      out += ",";
    }
    first = false;
    out += "\"" + kv.first + "\":" + json_text(kv.second);
  }
  out += "}";
  return out;
}

std::string json_text(const JsonValue& value) {
  switch (value.type()) {
    case JsonValue::Type::Null: return "null";
    case JsonValue::Type::Bool: return value.as_bool() ? "true" : "false";
    case JsonValue::Type::Number: {
      char buf[64];
      std::snprintf(buf, sizeof(buf), "%.9g", value.as_number());
      return buf;
    }
    case JsonValue::Type::String: return "\"" + value.as_string() + "\"";
    case JsonValue::Type::Array: {
      std::string out = "[";
      for (std::size_t i = 0; i < value.as_array().size(); ++i) {
        if (i != 0) {
          out += ",";
        }
        out += json_text(value.as_array()[i]);
      }
      out += "]";
      return out;
    }
    case JsonValue::Type::Object: return object_text(value);
  }
  return "?";
}

bool json_equal(const JsonValue& expected, const JsonValue& actual) {
  if (expected.type() != actual.type()) {
    return false;
  }
  switch (expected.type()) {
    case JsonValue::Type::Null: return true;
    case JsonValue::Type::Bool: return expected.as_bool() == actual.as_bool();
    case JsonValue::Type::Number:
      return std::fabs(expected.as_number() - actual.as_number()) <= 1e-6;
    case JsonValue::Type::String: return expected.as_string() == actual.as_string();
    case JsonValue::Type::Array: {
      const auto& e = expected.as_array();
      const auto& a = actual.as_array();
      if (e.size() != a.size()) {
        return false;
      }
      for (std::size_t i = 0; i < e.size(); ++i) {
        if (!json_equal(e[i], a[i])) {
          return false;
        }
      }
      return true;
    }
    case JsonValue::Type::Object: {
      const auto& e = expected.as_object();
      const auto& a = actual.as_object();
      if (e.size() != a.size()) {
        return false;
      }
      for (const auto& kv : e) {
        const JsonValue* av = actual.find(kv.first);
        if (av == nullptr || !json_equal(kv.second, *av)) {
          return false;
        }
      }
      return true;
    }
  }
  return false;
}

int to_int(const JsonValue& v) {
  const double d = v.as_number();
  if (!(d >= -2147483648.0 && d <= 2147483647.0)) {
    throw std::runtime_error("integer argument out of int32 range");
  }
  return static_cast<int>(d);
}

bool to_bool(const JsonValue& v) {
  if (v.is_bool()) {
    return v.as_bool();
  }
  return v.as_number() != 0.0;
}

std::optional<double> to_opt_double(const JsonValue& v) {
  if (v.is_number()) {
    return v.as_number();
  }
  // Model's valid() treats null/invalid (e.g. "bad") as the 1.0 default.
  return std::nullopt;
}

std::vector<int> to_int_vec(const JsonValue& v) {
  std::vector<int> out;
  for (const JsonValue& item : v.as_array()) {
    out.push_back(to_int(item));
  }
  return out;
}

std::array<int, 4> to_int4(const JsonValue& v) {
  const auto& arr = v.as_array();
  std::array<int, 4> out{};
  for (std::size_t i = 0; i < 4 && i < arr.size(); ++i) {
    out[i] = to_int(arr[i]);
  }
  return out;
}

JsonValue eval(const std::string& fn, const std::vector<JsonValue>& a) {
  // ---- p04 reference-model functions (missing before p15) ----
  if (fn == "drink_strength") {
    return jstr(drink_strength(to_int(a.at(0))) == DrinkStrength::Strong ? "strong" : "weak");
  }
  if (fn == "state_from_percent") {
    return jnum(state_from_percent(static_cast<float>(a.at(0).as_number())));
  }
  if (fn == "max_floor_clamp") {
    return jnum(max_floor_clamp(to_int(a.at(0)), to_int(a.at(1))));
  }
  if (fn == "percent_value" || fn == "_percent_value") {
    return jnum(percent_value(to_int(a.at(0)), to_int(a.at(1))));
  }
  if (fn == "sdiv2") {
    return jnum(sdiv2(static_cast<float>(a.at(0).as_number())));
  }
  if (fn == "percent_roll_success") {
    return jbool(percent_roll_success(to_int(a.at(0)), to_int(a.at(1))));
  }
  if (fn == "reduce_alcohol_result_success") {
    return jbool(reduce_alcohol_result_success(to_int(a.at(0)), to_int(a.at(1))));
  }
  if (fn == "multiply_alco_apply") {
    return jnum(multiply_alco_apply(to_int(a.at(0)), a.at(1).as_number()));
  }
  if (fn == "blessing_apply_step") {
    const BlessingApplyStep r =
        blessing_apply_step(to_int(a.at(0)), to_int(a.at(1)), to_int(a.at(2)));
    return jarr({jnum(r.applied), jnum(r.alcohol)});
  }
  if (fn == "scale_round") {
    return jnum(scale_round(a.at(0).as_number(), to_opt_double(a.at(1)),
                            to_opt_double(a.at(2))));
  }
  if (fn == "gauge_reset") {
    const FamGaugeAddResult r =
        gauge_reset(to_int(a.at(0)), to_int(a.at(1)), to_int(a.at(2)));
    return jarr({jnum(r.gauge), jnum(r.overflow)});
  }
  if (fn == "fam_weight_scale") {
    return jnum(fam_weight_scale(to_int(a.at(0)), to_int(a.at(1)), to_int(a.at(2))));
  }
  if (fn == "effective_weight") {
    return jnum(effective_weight(to_int(a.at(0)), to_int(a.at(1)), to_int(a.at(2)),
                                 a.at(3).as_number()));
  }
  if (fn == "selector_chance") {
    return jnum(selector_chance(to_bool(a.at(0)), a.at(1).as_number(), to_int(a.at(2)),
                                to_int(a.at(3))));
  }
  if (fn == "selector_uses_weighted") {
    return jbool(selector_uses_weighted(to_bool(a.at(0)), a.at(1).as_number(),
                                        to_int(a.at(2)), to_int(a.at(3)), to_int(a.at(4))));
  }
  if (fn == "rand_range_inclusive") {
    return jnum(rand_range_inclusive(to_int(a.at(0)), to_int(a.at(1)), to_int(a.at(2))));
  }
  if (fn == "pattern_pick") {
    std::vector<std::array<int, 3>> patterns;
    for (const JsonValue& p : a.at(0).as_array()) {
      const auto& parr = p.as_array();
      patterns.push_back(std::array<int, 3>{to_int(parr.at(0)), to_int(parr.at(1)),
                                           to_int(parr.at(2))});
    }
    const auto picked = pattern_pick(patterns, to_int(a.at(1)));
    if (!picked.has_value()) {
      return JsonValue();
    }
    return jarr({jnum((*picked)[0]), jnum((*picked)[1]), jnum((*picked)[2])});
  }
  if (fn == "pattern_slots") {
    return jstrength_array(pattern_slots(to_int(a.at(0)), to_int(a.at(1))));
  }
  if (fn == "fallback_slot_strong") {
    return jbool(fallback_slot_strong(to_int(a.at(0))));
  }
  if (fn == "fallback_pattern") {
    return jstrength_array(fallback_pattern(to_int_vec(a.at(0))));
  }
  if (fn == "overkill_cost") {
    const bool row_present = a.size() > 3 ? to_bool(a.at(3)) : true;
    const bool is_overkill = a.size() > 4 ? to_bool(a.at(4)) : false;
    const int fam_overflow = a.size() > 5 ? to_int(a.at(5)) : 0;
    const bool item_present = a.size() > 6 ? to_bool(a.at(6)) : false;
    const int coin_per_alcohol = a.size() > 7 ? to_int(a.at(7)) : 5;
    return jnum(overkill_cost(to_int(a.at(0)), to_int(a.at(1)), to_int(a.at(2)),
                              row_present, is_overkill, fam_overflow, item_present,
                              coin_per_alcohol));
  }
  if (fn == "coin_cost") {
    return jnum(coin_cost(to_int(a.at(0)), to_opt_double(a.at(1)),
                          to_opt_double(a.at(2))));
  }
  if (fn == "trick_gate_reason") {
    const JsonValue& obj = a.at(0);
    TrickGateInput in;
    const auto set_bool = [&](const char* key, bool& field) {
      if (const JsonValue* v = obj.find(key)) {
        field = to_bool(*v);
      }
    };
    const auto set_int = [&](const char* key, int& field) {
      if (const JsonValue* v = obj.find(key)) {
        field = to_int(*v);
      }
    };
    set_bool("skill_present", in.skill_present);
    set_bool("a1_enabled", in.a1_enabled);
    set_bool("sealed", in.sealed);
    set_bool("other_blocked", in.other_blocked);
    set_bool("has_player_status", in.has_player_status);
    set_int("player_current", in.player_current);
    set_int("rank_required", in.rank_required);
    set_bool("fam_restriction", in.fam_restriction);
    set_bool("has_fam_status", in.has_fam_status);
    set_int("fam_current", in.fam_current);
    set_bool("single_restriction", in.single_restriction);
    set_int("restricted_id", in.restricted_id);
    set_int("skill_id", in.skill_id);
    set_int("coin_lock_count", in.coin_lock_count);
    set_bool("has_progress", in.has_progress);
    set_int("coin_balance", in.coin_balance);
    set_int("coins_spent", in.coins_spent);
    set_int("coin_cost", in.coin_cost);
    const TrickGateResult r = trick_gate_reason(in);
    return jarr({jbool(r.allowed), jnum(r.reason)});
  }
  if (fn == "base_alcohol_max") {
    const int p0 = to_int(a.at(0));
    const int p1 = to_int(a.at(1));
    const int p2 = a.size() > 2 ? to_int(a.at(2)) : 0;
    const int p3 = a.size() > 3 ? to_int(a.at(3)) : 0;
    const int cap = a.size() > 4 ? to_int(a.at(4)) : std::numeric_limits<int>::max();
    return jnum(base_alcohol_max(p0, p1, p2, p3, cap));
  }
  if (fn == "cumulative_xp_table") {
    return jint_array(cumulative_xp_table(to_int_vec(a.at(0)), to_int_vec(a.at(1)),
                                          to_bool(a.at(2))));
  }
  if (fn == "max_player_level") {
    const int rows = to_int(a.at(0));
    const bool has_table = a.size() > 1 ? to_bool(a.at(1)) : true;
    const int cap = a.size() > 2 ? to_int(a.at(2)) : 0;
    return jnum(max_player_level(rows, has_table, cap));
  }
  if (fn == "calc_level_for_xp") {
    return jnum(calc_level_for_xp(to_int(a.at(0)), to_int_vec(a.at(1)),
                                  to_int_vec(a.at(2)), to_bool(a.at(3)),
                                  to_int(a.at(4))));
  }
  if (fn == "init_deck_templates") {
    std::vector<std::string> incoming;
    for (const JsonValue& v : a.at(0).as_array()) {
      incoming.push_back(v.as_string());
    }
    const std::vector<std::string> out = init_deck_templates(incoming);
    JsonValue::Array arr;
    for (const std::string& s : out) {
      arr.push_back(jstr(s));
    }
    return jarr(std::move(arr));
  }
  if (fn == "lock_random_trick_filter") {
    std::vector<RandomTrickFilterEntry> entries;
    for (const JsonValue& e : a.at(0).as_array()) {
      RandomTrickFilterEntry entry;
      if (const JsonValue* v = e.find("present")) {
        entry.present = to_bool(*v);
      }
      if (const JsonValue* v = e.find("sealed")) {
        entry.sealed = to_bool(*v);
      }
      if (const JsonValue* v = e.find("valid")) {
        entry.valid = to_bool(*v);
      }
      entry.skill_id = to_int(*e.find("skill_id"));
      entries.push_back(entry);
    }
    const int locked_id = to_int(a.at(1));
    const bool gate = a.size() > 2 ? to_bool(a.at(2)) : true;
    const LockRandomTrickFilterResult r =
        lock_random_trick_filter(entries, locked_id, gate);
    JsonValue::Object out;
    out["seal_indices"] = jint_array(r.seal_indices);
    out["match_indices"] = jint_array(r.match_indices);
    return jobj(std::move(out));
  }
  if (fn == "clear_cards_replacement_count") {
    return jnum(clear_cards_replacement_count(to_int(a.at(0))));
  }
  if (fn == "doping_liver_item_id") {
    return jnum(doping_liver_item_id(to_int(a.at(0))));
  }
  if (fn == "doping_draw_count") {
    return jnum(doping_draw_count(to_int(a.at(0))));
  }
  if (fn == "multiply_alcohol_rank_multiplier") {
    return jnum(multiply_alcohol_rank_multiplier(to_int(a.at(0))));
  }
  if (fn == "coinflip_rotate_speed_percent") {
    return jnum(coinflip_rotate_speed_percent(to_int(a.at(0))));
  }
  if (fn == "coinflip_animation_enum") {
    return jnum(coinflip_animation_enum(to_int(a.at(0))));
  }
  if (fn == "confusion_success_percent") {
    return jnum(confusion_success_percent(to_int(a.at(0))));
  }
  if (fn == "breakthrough_check_count") {
    return jnum(breakthrough_check_count(to_int(a.at(0))));
  }
  if (fn == "breakthrough_chance_percent") {
    return jnum(breakthrough_chance_percent(to_int(a.at(0))));
  }
  if (fn == "cool_off_player_delta") {
    return jnum(cool_off_player_delta(to_int(a.at(0))));
  }
  if (fn == "cool_off_max_delta") {
    return jnum(cool_off_max_delta(to_int(a.at(0))));
  }
  if (fn == "check_bonus_chance_percent") {
    return jnum(check_bonus_chance_percent(to_int(a.at(0))));
  }
  if (fn == "fam_skill_percent_condition") {
    return jbool(fam_skill_percent_condition(to_int(a.at(0)), to_int(a.at(1)),
                                             to_int(a.at(2))));
  }
  if (fn == "follows_bartender_alcohol") {
    return jnum(follows_bartender_alcohol(to_int(a.at(0)), to_int(a.at(1))));
  }

  // ---- existing proven/p71 functions mapped to their model names ----
  if (fn == "can_drink") {
    return jbool(can_drink(to_int(a.at(0)), to_int(a.at(1))));
  }
  if (fn == "would_bust") {
    // Model order is (cur, max, delta); p71 order is (cur, delta, max).
    return jbool(would_bust_on_drink(to_int(a.at(0)), to_int(a.at(2)), to_int(a.at(1))));
  }
  if (fn == "is_bustable") {
    return jbool(is_bustable(to_int(a.at(0)), to_int(a.at(1))));
  }
  if (fn == "is_busted") {
    return jbool(is_busted(to_int(a.at(0))));
  }
  if (fn == "overflow") {
    return jnum(alcohol_overflow(to_int(a.at(0)), to_int(a.at(1))));
  }
  if (fn == "alcohol_percent") {
    return jnum(alcohol_percent(to_int(a.at(0)), to_int(a.at(1))));
  }
  if (fn == "pre_drink_delta") {
    std::optional<float> mult;
    if (a.at(1).is_number()) {
      mult = static_cast<float>(a.at(1).as_number());
    }
    return jnum(pre_drink_delta(to_int(a.at(0)), mult));
  }
  if (fn == "hydrate_current") {
    return jnum(hydrate_current(to_int(a.at(0)), to_int(a.at(1))));
  }
  if (fn == "preview_give_delta_add") {
    return jnum(preview_give_delta_add(to_int(a.at(0)), to_int_vec(a.at(1))));
  }
  if (fn == "drink_apply") {
    const DrinkApplyResult r = drink_apply(to_int(a.at(0)), to_int(a.at(1)),
                                           to_int(a.at(2)), to_bool(a.at(3)));
    JsonValue::Object out;
    out["new_current"] = jnum(r.new_current);
    out["ok"] = jbool(r.ok);
    out["busted"] = jbool(r.busted);
    out["percent"] = jnum(static_cast<double>(r.percent));
    out["state"] = jnum(r.state);
    return jobj(std::move(out));
  }
  if (fn == "blessing_multiplier") {
    return jnum(blessing_multiplier(to_int(a.at(0))));
  }
  if (fn == "blessed_alcohol") {
    return jnum(blessed_alcohol(to_int(a.at(0)), to_int(a.at(1)), to_int(a.at(2))));
  }
  if (fn == "gauge_max") {
    return jnum(fam_gauge_max(to_bool(a.at(0)), to_int(a.at(1))));
  }
  if (fn == "gauge_add") {
    const FamGaugeAddResult r =
        fam_gauge_add(to_int(a.at(0)), to_int(a.at(1)), to_int(a.at(2)), to_int(a.at(3)));
    return jarr({jnum(r.gauge), jnum(r.overflow)});
  }
  if (fn == "fam_combo_partner") {
    return jnum(fam_combo_partner(to_int(a.at(0)), to_int(a.at(1))));
  }
  if (fn == "is_fam_overkill") {
    return jbool(is_fam_overkill(to_int(a.at(0)), to_bool(a.at(1)), to_bool(a.at(2)),
                                 to_bool(a.at(3)), to_bool(a.at(4)), to_bool(a.at(5)),
                                 to_int(a.at(6))));
  }
  if (fn == "rank_table") {
    const RankAlcoholMode mode = a.at(1).as_string() == "OffsetFromAlcoholMax"
                                     ? RankAlcoholMode::OffsetFromAlcoholMax
                                     : RankAlcoholMode::Absolute;
    std::optional<int> required;
    if (!a.at(2).is_null()) {
      required = to_int(a.at(2));
    }
    const std::array<int, 4> out =
        fill_rank_required_alcohol(to_int_vec(a.at(0)), mode, required, to_bool(a.at(3)),
                                   to_int(a.at(4)));
    return jarr({jnum(out[0]), jnum(out[1]), jnum(out[2]), jnum(out[3])});
  }
  if (fn == "_rank_need") {
    return jnum(rank_requirement_need(to_int(a.at(0)), static_cast<float>(a.at(1).as_number()),
                                      to_int(a.at(2)), to_int(a.at(3))));
  }
  if (fn == "effective_rank") {
    return jnum(effective_trick_rank(to_int(a.at(0)), to_int(a.at(1)), to_int4(a.at(2)),
                                     static_cast<float>(a.at(3).as_number()),
                                     to_int(a.at(4)), to_int(a.at(5))));
  }
  if (fn == "effective_required") {
    return jnum(effective_trick_required(to_int(a.at(0)), to_int4(a.at(1)),
                                         static_cast<float>(a.at(2).as_number()),
                                         to_int(a.at(3)), to_int(a.at(4))));
  }
  if (fn == "femme_trigger") {
    return jbool(femme_trigger(to_int(a.at(0)), to_int(a.at(1))));
  }
  if (fn == "femme_bust") {
    return jbool(femme_bust(to_int(a.at(0)), to_bool(a.at(1)), to_bool(a.at(2)),
                            to_bool(a.at(3)), to_int(a.at(4)), to_int(a.at(5))));
  }
  if (fn == "femme_max_down") {
    return jnum(femme_max_down(to_int(a.at(0)), to_int(a.at(1)), to_int(a.at(2))));
  }
  throw std::runtime_error("unhandled model function: " + fn);
}

}  // namespace

DG_TEST(bar_rules_p04_vector_parity) {
  std::string text;
  std::string io_error;
  const bool read_ok =
      dg::gameplay::data::read_text_file(DG_BAR_RULE_VECTORS_PATH, text, &io_error);
  DG_REQUIRE(read_ok);
  JsonValue root;
  dg::gameplay::data::JsonParseError parse_error;
  DG_REQUIRE(dg::gameplay::data::parse_json(text, root, &parse_error));
  DG_REQUIRE(root.is_object());
  const JsonValue* schema = root.find("schema");
  DG_REQUIRE(schema != nullptr);
  DG_CHECK_EQ(schema->as_string(), std::string("dgps4.rev.bar_rules_vectors.merged/1"));
  const JsonValue* cases = root.find("cases");
  DG_REQUIRE(cases != nullptr);
  DG_REQUIRE(cases->is_array());
  DG_CHECK_EQ(cases->as_array().size(), 472u);

  // Track the distinct function names exercised so a missing dispatcher branch
  // or a shrunk vector set fails loudly.
  std::vector<std::string> functions;
  std::size_t checked = 0;
  for (const JsonValue& c : cases->as_array()) {
    const JsonValue* id = c.find("id");
    const JsonValue* fn = c.find("fn");
    const JsonValue* args = c.find("args");
    const JsonValue* expect = c.find("expect");
    DG_REQUIRE(id != nullptr && fn != nullptr && args != nullptr && expect != nullptr);
    DG_REQUIRE(args->is_array());
    const std::string& id_text = id->as_string();
    const std::string& fn_text = fn->as_string();
    if (std::find(functions.begin(), functions.end(), fn_text) == functions.end()) {
      functions.push_back(fn_text);
    }
    JsonValue actual;
    try {
      actual = eval(fn_text, args->as_array());
    } catch (const std::exception& ex) {
      ::dg::test::report_failure(__FILE__, __LINE__,
                                 id_text + " " + fn_text + " threw: " + ex.what());
      continue;
    }
    ++checked;
    if (!json_equal(*expect, actual)) {
      ::dg::test::report_failure(
          __FILE__, __LINE__,
          id_text + " " + fn_text + " expected " + json_text(*expect) + " got " +
              json_text(actual));
    }
  }
  DG_CHECK_EQ(checked, 472u);
  DG_CHECK_EQ(functions.size(), 66u);
  DG_CHECK_EQ(dg::test::failure_count(), 0);
}
