// Vector adapter for the 440 committed p07 scoring vectors
// (analysis/gameplay/scoring_vectors.json).  Mirrors tools/gameplay/p07_vectors.py
// runner semantics on top of the recovered C++ scoring runtime.
#include "gameplay/scoring_vector_runner.h"
#include "gameplay/scoring_recovered.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <map>
#include <memory>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace dg::gameplay::scoring::recovered {

namespace {

using data::JsonValue;

constexpr int kIntMax = 2147483647;
constexpr int kIntMin = -2147483648;

JsonValue jnum(double value) { return JsonValue::make_number(value); }
JsonValue jint(long long value) {
  return JsonValue::make_number(static_cast<double>(value));
}
JsonValue jbool(bool value) { return JsonValue::make_bool(value); }
JsonValue jstr(std::string value) {
  return JsonValue::make_string(std::move(value));
}
JsonValue jarr(JsonValue::Array values = {}) {
  return JsonValue::make_array(std::move(values));
}
JsonValue jobj(JsonValue::Object values = {}) {
  return JsonValue::make_object(std::move(values));
}

bool truthy(const JsonValue* v) {
  if (v == nullptr) return false;
  switch (v->type()) {
    case JsonValue::Type::Null: return false;
    case JsonValue::Type::Bool: return v->as_bool();
    case JsonValue::Type::Number: return v->as_number() != 0.0;
    case JsonValue::Type::String: return !v->as_string().empty();
    case JsonValue::Type::Array: return !v->as_array().empty();
    case JsonValue::Type::Object: return !v->as_object().empty();
  }
  return false;
}

long long ll_of(const JsonValue& v) {
  switch (v.type()) {
    case JsonValue::Type::Number: {
      const double d = v.as_number();
      if (!std::isfinite(d)) return 0;
      return static_cast<long long>(std::trunc(d));
    }
    case JsonValue::Type::Bool:
      return v.as_bool() ? 1 : 0;
    case JsonValue::Type::String: {
      const std::string& s = v.as_string();
      try {
        std::size_t pos = 0;
        const long long out = std::stoll(s, &pos, 10);
        if (pos == s.size()) return out;
      } catch (...) {
      }
      if (s.rfind("0x", 0) == 0 || s.rfind("0X", 0) == 0) {
        try {
          return std::stoll(s, nullptr, 16);
        } catch (...) {
        }
      }
      throw std::runtime_error("cannot convert string to int: " + s);
    }
    case JsonValue::Type::Null:
      throw std::runtime_error("cannot convert null to int");
    default:
      throw std::runtime_error("cannot convert non-scalar to int");
  }
}

double num_of(const JsonValue& v) {
  switch (v.type()) {
    case JsonValue::Type::Number: return v.as_number();
    case JsonValue::Type::Bool: return v.as_bool() ? 1.0 : 0.0;
    case JsonValue::Type::String: {
      const std::string& s = v.as_string();
      if (s == "nan") return std::numeric_limits<double>::quiet_NaN();
      if (s == "inf") return std::numeric_limits<double>::infinity();
      if (s == "-inf") return -std::numeric_limits<double>::infinity();
      try {
        std::size_t pos = 0;
        const double d = std::stod(s, &pos);
        if (pos == s.size()) return d;
      } catch (...) {
      }
      throw std::runtime_error("cannot convert string to float: " + s);
    }
    case JsonValue::Type::Null:
      throw std::runtime_error("cannot convert null to float");
    default:
      throw std::runtime_error("cannot convert non-scalar to float");
  }
}

long long req_ll(const JsonValue& obj, const char* key) {
  const JsonValue* v = obj.find(key);
  if (v == nullptr) throw std::runtime_error(std::string("missing input key: ") + key);
  return ll_of(*v);
}

long long opt_ll(const JsonValue& obj, const char* key, long long def) {
  const JsonValue* v = obj.find(key);
  if (v == nullptr || v->is_null()) return def;
  return ll_of(*v);
}

bool req_bool(const JsonValue& obj, const char* key) {
  const JsonValue* v = obj.find(key);
  if (v == nullptr) throw std::runtime_error(std::string("missing input key: ") + key);
  return truthy(v);
}

bool opt_bool(const JsonValue& obj, const char* key, bool def) {
  const JsonValue* v = obj.find(key);
  if (v == nullptr || v->is_null()) return def;
  return truthy(v);
}

double req_num(const JsonValue& obj, const char* key) {
  const JsonValue* v = obj.find(key);
  if (v == nullptr) throw std::runtime_error(std::string("missing input key: ") + key);
  return num_of(*v);
}

double opt_num(const JsonValue& obj, const char* key, double def) {
  const JsonValue* v = obj.find(key);
  if (v == nullptr) return def;
  if (v->is_null()) throw std::runtime_error(std::string("null float input: ") + key);
  return num_of(*v);
}

std::string req_str(const JsonValue& obj, const char* key) {
  const JsonValue* v = obj.find(key);
  if (v == nullptr || !v->is_string()) {
    throw std::runtime_error(std::string("missing/string input key: ") + key);
  }
  return v->as_string();
}

JsonValue events_json(const std::vector<JsonValue>& events) {
  JsonValue::Array out;
  out.reserve(events.size());
  for (const auto& e : events) out.push_back(e);
  return jarr(std::move(out));
}

JsonValue strings_json(const std::vector<std::string>& list) {
  JsonValue::Array out;
  out.reserve(list.size());
  for (const auto& s : list) out.push_back(jstr(s));
  return jarr(std::move(out));
}

std::vector<std::string> string_list(const JsonValue* v) {
  std::vector<std::string> out;
  if (v == nullptr || v->is_null()) return out;
  if (!v->is_array()) throw std::runtime_error("expected string array");
  for (const auto& item : v->as_array()) {
    if (!item.is_string()) throw std::runtime_error("expected string element");
    out.push_back(item.as_string());
  }
  return out;
}

// ---------------------------------------------------------------------------
// Input constructors mirroring p07_vectors.py
// ---------------------------------------------------------------------------

std::unique_ptr<Rule> rule_from(const JsonValue& inp) {
  const JsonValue* v = inp.find("rule");
  if (v == nullptr || v->is_null()) return std::make_unique<Rule>();
  if (v->is_string() && v->as_string() == "null") return nullptr;
  if (!v->is_object()) throw std::runtime_error("rule must be object/null/\"null\"");
  return std::make_unique<Rule>(*v);
}

struct RowsHolder {
  bool present = false;
  std::vector<PlayerLevelRow> rows;
  const std::vector<PlayerLevelRow>* ptr() const { return present ? &rows : nullptr; }
};

RowsHolder rows_from(const JsonValue& inp) {
  RowsHolder out;
  const JsonValue* v = inp.find("rows");
  if (v == nullptr || v->is_null()) {
    out.present = true;
    out.rows = default_level_rows();
    return out;
  }
  if (v->is_string() && v->as_string() == "null") {
    out.present = false;
    return out;
  }
  if (!v->is_array()) throw std::runtime_error("rows must be array/null/\"null\"");
  out.present = true;
  out.rows = parse_level_rows(*v);
  return out;
}

PlayerState state_from(const JsonValue* obj) {
  PlayerState s;
  if (obj == nullptr || obj->is_null()) return s;
  if (!obj->is_object()) throw std::runtime_error("state must be object");
  if (auto v = obj->find("total_xp")) s.total_xp = ll_of(*v);
  if (auto v = obj->find("level")) s.level = ll_of(*v);
  if (auto v = obj->find("coin")) s.coin = ll_of(*v);
  if (auto v = obj->find("lp")) s.lp = ll_of(*v);
  if (auto v = obj->find("max_lp")) s.max_lp = ll_of(*v);
  if (auto v = obj->find("alcohol_max")) s.alcohol_max = ll_of(*v);
  if (auto v = obj->find("trick_count")) s.trick_count = ll_of(*v);
  if (auto v = obj->find("hand_limit")) s.hand_limit = ll_of(*v);
  if (auto v = obj->find("soul_capacity")) s.soul_capacity = ll_of(*v);
  if (auto v = obj->find("soul_variety")) s.soul_variety = ll_of(*v);
  if (auto v = obj->find("difficulty")) s.difficulty = ll_of(*v);
  if (auto v = obj->find("current_game_level")) s.current_game_level = ll_of(*v);
  if (auto v = obj->find("run_alcohol_consumed")) s.run_alcohol_consumed = ll_of(*v);
  if (auto v = obj->find("broadcast_flag")) s.broadcast_flag = ll_of(*v);
  return s;
}

PlayerState state_from_input(const JsonValue& inp) {
  return state_from(inp.find("state"));
}

SearchState sm_from(const JsonValue& inp) {
  SearchState s;
  s.owned = string_list(inp.find("owned"));
  s.ever = string_list(inp.find("ever"));
  s.known_keys = string_list(inp.find("known_keys"));
  if (truthy(inp.find("script_approval"))) s.script_approval = true;
  return s;
}

GameProgress prog_from(const JsonValue& inp) {
  GameProgress p;
  if (auto v = inp.find("current_level")) p.current_level = ll_of(*v);
  if (auto v = inp.find("win_count")) p.win_count = ll_of(*v);
  if (auto v = inp.find("round_index")) p.round_index = ll_of(*v);
  if (auto v = inp.find("cleared_round")) p.cleared_round = ll_of(*v);
  if (auto v = inp.find("skip_resource")) p.skip_resource = ll_of(*v);
  if (auto v = inp.find("disable_auto_advance")) p.disable_auto_advance = truthy(v);
  if (auto v = inp.find("pending_win")) p.pending_win = ll_of(*v);
  if (auto v = inp.find("pending_flag")) p.pending_flag = truthy(v);
  if (auto v = inp.find("retry_continue_level")) p.retry_continue_level = ll_of(*v);
  if (auto v = inp.find("challenge_bgm_level")) p.challenge_bgm_level = ll_of(*v);
  if (auto v = inp.find("upcoming_level_hint")) p.upcoming_level_hint = ll_of(*v);
  return p;
}

void load_round_wins(GameProgress& p, const JsonValue& inp) {
  p.round_wins.clear();
  const JsonValue* rw = inp.find("round_wins");
  if (rw == nullptr || rw->is_null()) return;
  if (!rw->is_object()) throw std::runtime_error("round_wins must be object");
  for (const auto& kv : rw->as_object()) {
    p.round_wins[std::stoll(kv.first)] = ll_of(kv.second);
  }
}

JsonValue make_synthetic_level_json(const JsonValue& spec) {
  if (!spec.is_object()) throw std::runtime_error("levels_spec entry must be object");
  JsonValue::Object base;
  const JsonValue* name = spec.find("name");
  base["name"] = name != nullptr ? *name : jstr("DA_SyntheticLevel");
  const JsonValue* level_index = spec.find("level_index");
  base["level_index"] = level_index != nullptr ? *level_index : jint(1);
  const JsonValue* vcm = spec.find("victory_coin_multiplier");
  base["victory_coin_multiplier"] = vcm != nullptr ? *vcm : JsonValue();
  JsonValue::Object ac;
  ac["bEnabled"] = jbool(true);
  ac["bRequireScriptApproval"] = jbool(false);
  ac["RequiredLevelWinCount"] = jint(0);
  ac["RequiredKeyItems"] = jarr();
  JsonValue::Object norm;
  norm["advance_condition"] = jobj(std::move(ac));
  norm["challenge_skip_options"] = jarr();
  norm["key_items_lost_on_level_start"] = jarr();
  norm["key_items_returned_on_win"] = jarr();
  norm["rounds"] = jarr();
  const JsonValue* norm_in = spec.find("norm");
  if (norm_in != nullptr && !norm_in->is_null()) {
    if (!norm_in->is_object()) throw std::runtime_error("norm must be object");
    for (const char* key : {"challenge_skip_options",
                            "key_items_lost_on_level_start",
                            "key_items_returned_on_win", "rounds"}) {
      if (const JsonValue* v = norm_in->find(key)) norm[key] = *v;
    }
  }
  const JsonValue* spec_ac = spec.find("advance_condition");
  const JsonValue* src_ac = nullptr;
  if (spec_ac != nullptr && truthy(spec_ac)) {
    src_ac = spec_ac;
  } else if (norm_in != nullptr && norm_in->is_object()) {
    const JsonValue* n_ac = norm_in->find("advance_condition");
    if (n_ac != nullptr && truthy(n_ac)) src_ac = n_ac;
  }
  if (src_ac != nullptr && src_ac->is_object()) {
    JsonValue::Object merged = norm["advance_condition"].as_object();
    for (const auto& kv : src_ac->as_object()) merged[kv.first] = kv.second;
    norm["advance_condition"] = jobj(std::move(merged));
  }
  base["norm"] = jobj(std::move(norm));
  return jobj(std::move(base));
}

std::vector<GameLevelAsset> levels_from(const JsonValue& inp) {
  const JsonValue* spec = inp.find("levels_spec");
  if (spec != nullptr) {
    if (!spec->is_array()) throw std::runtime_error("levels_spec must be array");
    std::vector<GameLevelAsset> out;
    for (const auto& s : spec->as_array()) {
      out.push_back(parse_game_level_normalized(make_synthetic_level_json(s)));
    }
    return out;
  }
  return default_levels();
}

struct ItemHolder {
  bool has = false;
  SkillItem item;
  const SkillItem* ptr() const { return has ? &item : nullptr; }
};

ItemHolder item_from(const JsonValue& inp) {
  ItemHolder out;
  const JsonValue* iv = inp.find("item");
  if (iv != nullptr) {
    if (iv->is_null()) return out;
    if (!iv->is_object()) throw std::runtime_error("item must be object/null");
    out.item = parse_skill_item(*iv);
    out.has = true;
    return out;
  }
  const JsonValue* idv = inp.find("item_id");
  if (idv != nullptr) {
    const int id = static_cast<int>(ll_of(*idv));
    const SkillItem* found = default_skill_item(id);
    if (found == nullptr) throw std::runtime_error("unknown item_id " + std::to_string(id));
    out.item = *found;
    out.has = true;
  }
  return out;
}

JsonValue round_to_json(const RoundData& r) {
  JsonValue::Object o;
  o["InternalLevel"] = jint(r.internal_level);
  o["FamTableLevel"] = jint(r.fam_table_level);
  o["FamAlcoholMax"] = jint(r.fam_alcohol_max);
  o["RerollCostBaseOverride"] = jint(r.reroll_cost_base_override);
  return jobj(std::move(o));
}

PlayerLevelRow resolve_row_ref(const JsonValue& v) {
  if (v.is_object()) return parse_level_row(v);
  const long long idx = ll_of(v);
  const auto& rows = default_level_rows();
  if (idx < 1 || idx > static_cast<long long>(rows.size())) {
    throw std::runtime_error("row index out of range");
  }
  return rows[static_cast<std::size_t>(idx - 1)];
}

struct TrickArgs {
  bool this_present = true;
  ItemHolder item;
  long long stored_rank = 0;
  bool progress_present = true;
  bool owner_present = true;
  bool owner_228_present = true;
  bool main_present = true;
  bool player_present = true;
  bool status_present = true;
  long long current_alcohol = 0;
  long long max_alcohol = 20;
  double scale = 1.0;
  long long sign_base = 0;
  bool soul_subsystem_present = false;
  long long soul_field_2bc = 0;
  bool is_fam_skill = false;
};

TrickArgs trick_args(const JsonValue& inp) {
  TrickArgs a;
  a.item = item_from(inp);
  a.this_present = opt_bool(inp, "this_present", true);
  a.stored_rank = opt_ll(inp, "stored_rank", 0);
  a.progress_present = opt_bool(inp, "progress_present", true);
  a.owner_present = opt_bool(inp, "owner_present", true);
  a.owner_228_present = opt_bool(inp, "owner_228_present", true);
  a.main_present = opt_bool(inp, "main_present", true);
  a.player_present = opt_bool(inp, "player_present", true);
  a.status_present = opt_bool(inp, "status_present", true);
  a.current_alcohol = opt_ll(inp, "current_alcohol", 0);
  a.max_alcohol = opt_ll(inp, "max_alcohol", 20);
  a.scale = opt_num(inp, "scale", 1.0);
  a.sign_base = opt_ll(inp, "sign_base", 0);
  a.soul_subsystem_present = opt_bool(inp, "soul_subsystem_present", false);
  a.soul_field_2bc = opt_ll(inp, "soul_field_2bc", 0);
  a.is_fam_skill = opt_bool(inp, "is_fam_skill", false);
  return a;
}

const JsonValue* optional_object(const JsonValue& inp, const char* key) {
  const JsonValue* v = inp.find(key);
  if (v == nullptr || v->is_null()) return nullptr;
  if (!v->is_object()) throw std::runtime_error(std::string(key) + " must be object/null");
  return v;
}

// ---------------------------------------------------------------------------
// Runners
// ---------------------------------------------------------------------------

JsonValue r_get_level_row(const JsonValue& inp) {
  const long long level = req_ll(inp, "level");
  const JsonValue* rows_v = inp.find("rows");
  const JsonValue* rows = nullptr;
  if (rows_v == nullptr || rows_v->is_null()) {
    rows = &rows_json();
  } else if (rows_v->is_string() && rows_v->as_string() == "null") {
    rows = nullptr;
  } else if (rows_v->is_array()) {
    rows = rows_v;
  } else {
    throw std::runtime_error("rows must be array/null/\"null\"");
  }
  if (rows == nullptr || level < 1 ||
      level > static_cast<long long>(rows->as_array().size())) {
    return JsonValue();
  }
  return rows->as_array()[static_cast<std::size_t>(level - 1)];
}

JsonValue r_max_player_level(const JsonValue& inp) {
  RowsHolder rows = rows_from(inp);
  auto rule = rule_from(inp);
  return jint(max_player_level(rows.ptr(), rule.get()));
}

JsonValue r_cumulative_xp_table(const JsonValue& inp) {
  RowsHolder rows = rows_from(inp);
  auto rule = rule_from(inp);
  const auto table =
      get_cumulative_xp_table(rows.ptr(), req_ll(inp, "difficulty"), rule.get());
  JsonValue::Array out;
  out.reserve(table.size());
  for (long long v : table) out.push_back(jint(v));
  return jarr(std::move(out));
}

JsonValue r_effective_total_xp(const JsonValue& inp) {
  auto rule = rule_from(inp);
  return jint(effective_total_xp(req_ll(inp, "total_xp"),
                                 req_ll(inp, "difficulty"), rule.get()));
}

JsonValue r_calc_level_for_xp(const JsonValue& inp) {
  RowsHolder rows = rows_from(inp);
  auto rule = rule_from(inp);
  return jint(calc_level_for_xp(req_ll(inp, "xp"), req_ll(inp, "difficulty"),
                                rows.ptr(), rule.get()));
}

JsonValue r_apply_level_row(const JsonValue& inp) {
  PlayerState st = state_from_input(inp);
  PlayerLevelRow row;
  const JsonValue* row_v = inp.find("row");
  if (row_v != nullptr) {
    row = parse_level_row(*row_v);
  } else {
    const long long idx = req_ll(inp, "row_index");
    const auto& rows = default_level_rows();
    if (idx < 1 || idx > static_cast<long long>(rows.size())) {
      throw std::runtime_error("row_index out of range");
    }
    row = rows[static_cast<std::size_t>(idx - 1)];
  }
  auto rule = rule_from(inp);
  apply_level_row(st, row, rule.get());
  JsonValue::Object out;
  out["state"] = st.as_json();
  out["events"] = events_json(st.events);
  return jobj(std::move(out));
}

JsonValue r_make_level_params_from_row(const JsonValue& inp) {
  PlayerLevelRow row;
  const JsonValue* row_v = inp.find("row");
  if (row_v != nullptr) {
    row = parse_level_row(*row_v);
  } else {
    const long long idx = req_ll(inp, "row_index");
    const auto& rows = default_level_rows();
    if (idx < 1 || idx > static_cast<long long>(rows.size())) {
      throw std::runtime_error("row_index out of range");
    }
    row = rows[static_cast<std::size_t>(idx - 1)];
  }
  return make_level_params_from_row(row);
}

JsonValue r_make_level_up_param_diff(const JsonValue& inp) {
  const JsonValue* old_v = inp.find("old_row");
  const JsonValue* new_v = inp.find("new_row");
  if (old_v == nullptr || new_v == nullptr) throw std::runtime_error("missing rows");
  return make_level_up_param_diff(resolve_row_ref(*old_v), resolve_row_ref(*new_v));
}

JsonValue r_add_battle_xp(const JsonValue& inp) {
  PlayerState st = state_from_input(inp);
  RowsHolder rows = rows_from(inp);
  auto rule = rule_from(inp);
  const long long amount = req_ll(inp, "amount");
  const long long before_run = st.run_alcohol_consumed;
  const BattleXpResult res = add_battle_xp(st, amount, rows.ptr(), rule.get());
  JsonValue::Object out;
  out["state"] = st.as_json();
  out["events"] = events_json(st.events);
  out["result"] = res.to_json();
  out["run_before"] = jint(before_run);
  return jobj(std::move(out));
}

JsonValue r_get_difficulty_preview(const JsonValue& inp) {
  PlayerState st = state_from_input(inp);
  RowsHolder rows = rows_from(inp);
  auto rule = rule_from(inp);
  const auto preview =
      get_difficulty_preview(st, req_ll(inp, "difficulty"), rows.ptr(), rule.get());
  JsonValue::Array out;
  out.reserve(preview.size());
  for (long long v : preview) out.push_back(jint(v));
  return jarr(std::move(out));
}

JsonValue r_add_coin(const JsonValue& inp) {
  PlayerState st = state_from_input(inp);
  auto rule = rule_from(inp);
  const int ret = add_coin(st, req_ll(inp, "delta"), rule.get(),
                           opt_bool(inp, "broadcast_gain", true));
  JsonValue::Object out;
  out["return"] = jint(ret);
  out["state"] = st.as_json();
  out["events"] = events_json(st.events);
  return jobj(std::move(out));
}

JsonValue r_set_coin(const JsonValue& inp) {
  PlayerState st = state_from_input(inp);
  auto rule = rule_from(inp);
  const int ret = set_coin(st, req_ll(inp, "value"), rule.get());
  JsonValue::Object out;
  out["return"] = jint(ret);
  out["state"] = st.as_json();
  out["events"] = events_json(st.events);
  return jobj(std::move(out));
}

JsonValue r_get_excess_alcohol(const JsonValue& inp) {
  const JsonValue* fam = optional_object(inp, "fam");
  return jint(get_excess_alcohol(fam));
}

JsonValue r_is_fam_overkill(const JsonValue& inp) {
  const JsonValue* fam = optional_object(inp, "fam");
  const JsonValue* status = optional_object(inp, "player_status");
  auto rule = rule_from(inp);
  return jbool(is_fam_overkill(fam, status, rule.get()));
}

JsonValue r_apply_coin_gained_multiplier(const JsonValue& inp) {
  const long long reward = req_ll(inp, "reward");
  const double a = req_num(inp, "mult_a");
  const double b = req_num(inp, "mult_b");
  return jint(apply_coin_gained_multiplier(reward, a, b));
}

JsonValue r_calc_victory_coin_reward(const JsonValue& inp) {
  const JsonValue* fam = optional_object(inp, "fam");
  const JsonValue* player = optional_object(inp, "player");
  const JsonValue* level_multiplier = inp.find("level_multiplier");
  if (level_multiplier != nullptr && level_multiplier->is_null()) {
    level_multiplier = nullptr;
  }
  const JsonValue* status = optional_object(inp, "player_status");
  auto rule = rule_from(inp);
  const double a = opt_num(inp, "mult_a", 1.0);
  const double b = opt_num(inp, "mult_b", 1.0);
  const VictoryCoinReward res = calc_victory_coin_reward(
      fam, player, level_multiplier, rule.get(), a, b, status);
  return res.to_json();
}

JsonValue r_calc_drink_deck_bonus(const JsonValue& inp) {
  JsonValue empty = jarr();
  const JsonValue* comps = inp.find("components");
  JsonValue fallback;
  const JsonValue* components = &empty;
  if (comps != nullptr && !comps->is_null() &&
      !(comps->is_array() && comps->as_array().empty())) {
    components = comps;
  } else if (comps != nullptr && comps->is_array()) {
    fallback = *comps;
    components = &fallback;
  }
  const double a = opt_num(inp, "mult_a", 1.0);
  const double b = opt_num(inp, "mult_b", 1.0);
  return calc_drink_deck_bonus(*components, a, b).to_json();
}

JsonValue r_make_signed_number_text(const JsonValue& inp) {
  return jstr(make_signed_number_text(req_ll(inp, "value"),
                                      req_bool(inp, "leading_space")));
}

JsonValue r_build_rank_thresholds(const JsonValue& inp) {
  ItemHolder item = item_from(inp);
  if (!item.has) throw std::runtime_error("build_rank_thresholds requires item");
  const auto out =
      build_rank_thresholds(item.item, req_ll(inp, "max_alcohol"));
  JsonValue::Array arr;
  for (long long v : out) arr.push_back(jint(v));
  return jarr(std::move(arr));
}

JsonValue r_is_pct_or_offset_mode(const JsonValue& inp) {
  ItemHolder item = item_from(inp);
  if (!item.has) throw std::runtime_error("is_pct_or_offset_mode requires item");
  return jint(is_pct_or_offset_mode(item.item));
}

JsonValue r_rank_req_value(const JsonValue& inp) {
  return jint(rank_req_value(req_ll(inp, "thr"), req_num(inp, "scale"),
                             req_ll(inp, "base"), req_ll(inp, "adj")));
}

JsonValue r_rank_adjustment_helper(const JsonValue& inp) {
  ItemHolder item = item_from(inp);
  const long long out = rank_adjustment_helper(
      req_bool(inp, "this_present"), item.ptr(), req_bool(inp, "owner_present"),
      req_bool(inp, "owner_228_present"),
      req_bool(inp, "soul_subsystem_present"), req_ll(inp, "soul_field_2bc"),
      req_bool(inp, "is_fam_skill"));
  return jint(out);
}

JsonValue r_get_effective_trick_rank(const JsonValue& inp) {
  const TrickArgs a = trick_args(inp);
  return jint(get_effective_trick_rank(
      a.this_present, a.item.ptr(), a.stored_rank, a.progress_present,
      a.owner_present, a.owner_228_present, a.main_present, a.player_present,
      a.status_present, a.current_alcohol, a.max_alcohol, a.scale, a.sign_base,
      a.soul_subsystem_present, a.soul_field_2bc, a.is_fam_skill));
}

JsonValue r_get_effective_trick_required_alcohol(const JsonValue& inp) {
  const TrickArgs a = trick_args(inp);
  return jint(get_effective_trick_required_alcohol(
      a.this_present, a.item.ptr(), a.stored_rank, a.progress_present,
      a.owner_present, a.owner_228_present, a.main_present, a.player_present,
      a.status_present, a.current_alcohol, a.max_alcohol, a.scale, a.sign_base,
      a.soul_subsystem_present, a.soul_field_2bc, a.is_fam_skill));
}

JsonValue r_skill_rank_ops(const JsonValue& inp) {
  std::map<int, int> rank_map;
  const JsonValue* initial = inp.find("initial");
  if (initial != nullptr && !initial->is_null()) {
    if (!initial->is_object()) throw std::runtime_error("initial must be object");
    for (const auto& kv : initial->as_object()) {
      rank_map[std::stoi(kv.first)] = static_cast<int>(ll_of(kv.second));
    }
  }
  const JsonValue* ops = inp.find("ops");
  if (ops == nullptr || !ops->is_array()) throw std::runtime_error("ops must be array");
  JsonValue::Array results;
  for (const auto& op : ops->as_array()) {
    if (!op.is_array() || op.as_array().empty() || !op.as_array()[0].is_string()) {
      throw std::runtime_error("bad skill rank op");
    }
    const auto& a = op.as_array();
    const std::string& kind = a[0].as_string();
    JsonValue::Array entry;
    if (kind == "get") {
      const int sid = static_cast<int>(ll_of(a[1]));
      entry.push_back(jstr("get"));
      entry.push_back(jint(sid));
      entry.push_back(jint(get_skill_rank_from_map(rank_map, sid)));
    } else if (kind == "set") {
      const int sid = static_cast<int>(ll_of(a[1]));
      const int rank = static_cast<int>(ll_of(a[2]));
      entry.push_back(jstr("set"));
      entry.push_back(jint(sid));
      entry.push_back(jint(rank));
      entry.push_back(jint(set_skill_rank(rank_map, sid, rank)));
    } else if (kind == "up") {
      const int sid = static_cast<int>(ll_of(a[1]));
      entry.push_back(jstr("up"));
      entry.push_back(jint(sid));
      entry.push_back(jint(rank_up_skill(rank_map, sid)));
    } else if (kind == "reset") {
      const int sid = static_cast<int>(ll_of(a[1]));
      entry.push_back(jstr("reset"));
      entry.push_back(jint(sid));
      entry.push_back(jint(reset_skill_rank(rank_map, sid)));
    } else {
      throw std::runtime_error("unknown skill rank op: " + kind);
    }
    results.push_back(jarr(std::move(entry)));
  }
  JsonValue::Array map_out;
  for (const auto& kv : rank_map) {
    JsonValue::Array pair;
    pair.push_back(jint(kv.first));
    pair.push_back(jint(kv.second));
    map_out.push_back(jarr(std::move(pair)));
  }
  JsonValue::Object out;
  out["results"] = jarr(std::move(results));
  out["map"] = jarr(std::move(map_out));
  return jobj(std::move(out));
}

JsonValue r_get_difficulty(const JsonValue& inp) {
  PlayerState st = state_from_input(inp);
  auto rule = rule_from(inp);
  return jint(get_difficulty(st, rule.get(), opt_bool(inp, "demo_build", false)));
}

JsonValue r_resolve_retry_button_text(const JsonValue& inp) {
  const bool hide = req_bool(inp, "hide_retry_button");
  const JsonValue* ov = inp.find("override_text");
  std::string override_text;
  const std::string* override_ptr = nullptr;
  if (ov != nullptr && !ov->is_null()) {
    if (!ov->is_string()) throw std::runtime_error("override_text must be string/null");
    override_text = ov->as_string();
    override_ptr = &override_text;
  }
  const std::string default_text = req_str(inp, "default_text");
  return jstr(resolve_retry_button_text(hide, override_ptr, default_text));
}

JsonValue r_is_level_up_only(const JsonValue& inp) {
  return jbool(is_level_up_only(req_ll(inp, "flag_byte_0x328")));
}

JsonValue r_set_level_up_only(const JsonValue& inp) {
  return jint(set_level_up_only(req_ll(inp, "flag_byte_0x328"),
                                req_bool(inp, "value")));
}

JsonValue r_challenge_check(const JsonValue& inp) {
  return jbool(challenge_check(req_bool(inp, "subsystem_present"),
                               req_ll(inp, "challenge_flag_3f0"),
                               opt_bool(inp, "demo_build", false)));
}

JsonValue r_get_retry_open_level_options(const JsonValue& inp) {
  return jstr(get_retry_open_level_options(
      opt_bool(inp, "has_gi", true), opt_bool(inp, "has_subsystem", true),
      opt_ll(inp, "challenge_flag_3f0", 0), opt_ll(inp, "continue_flag_1b7", 0),
      opt_ll(inp, "flag_1d4", 0), opt_ll(inp, "flag_1b5", 0),
      opt_bool(inp, "demo_build", false)));
}

JsonValue r_setup_challenge_game_over(const JsonValue& inp) {
  const JsonValue* mode = inp.find("post_action");
  const bool has_fn = mode != nullptr && !mode->is_null();
  const bool fn_ret = has_fn ? truthy(mode) : false;
  const ChallengeGameOverSetup out = setup_challenge_game_over(
      opt_bool(inp, "has_gi", true), opt_bool(inp, "has_subsystem", true),
      opt_ll(inp, "challenge_flag_3f0", 0), has_fn, fn_ret,
      opt_bool(inp, "post_action_returns", false),
      opt_bool(inp, "demo_build", false), opt_bool(inp, "flag_0x341", false));
  return out.to_json();
}

JsonValue r_notify_growth_finished(const JsonValue& inp) {
  JsonValue empty = jarr();
  const JsonValue* delegates = inp.find("delegates");
  const JsonValue* arr = &empty;
  if (delegates != nullptr && !delegates->is_null() &&
      !(delegates->is_array() && delegates->as_array().empty())) {
    arr = delegates;
  }
  return notify_growth_finished(req_bool(inp, "already_notified"), *arr);
}

JsonValue r_apply_game_over_growth(const JsonValue& inp) {
  const JsonValue* conds = inp.find("conds");
  if (conds == nullptr || !conds->is_array()) {
    throw std::runtime_error("conds must be array");
  }
  std::vector<bool> c;
  for (const auto& x : conds->as_array()) c.push_back(truthy(&x));
  return apply_game_over_growth(c);
}

JsonValue r_evaluate_advance_condition(const JsonValue& inp) {
  const auto levels = levels_from(inp);
  SearchState sm = sm_from(inp);
  GameProgress prog = prog_from(inp);
  return jbool(evaluate_advance_condition(levels, sm, prog,
                                          opt_ll(inp, "extra_wins", 0)));
}

JsonValue r_is_final_level_cleared(const JsonValue& inp) {
  const auto levels = levels_from(inp);
  SearchState sm = sm_from(inp);
  GameProgress prog = prog_from(inp);
  return jbool(is_final_level_cleared(levels, sm, prog));
}

JsonValue r_set_current_game_level(const JsonValue& inp) {
  const auto levels = levels_from(inp);
  GameProgress prog = prog_from(inp);
  const bool changed = set_current_game_level(levels, prog, req_ll(inp, "n"));
  JsonValue::Object out;
  out["changed"] = jbool(changed);
  out["prog"] = prog.to_json();
  return jobj(std::move(out));
}

JsonValue r_try_advance_game_level_on_round_start(const JsonValue& inp) {
  const auto levels = levels_from(inp);
  SearchState sm = sm_from(inp);
  GameProgress prog = prog_from(inp);
  const int ret = try_advance_game_level_on_round_start(levels, sm, prog);
  JsonValue::Object out;
  out["return"] = jint(ret);
  out["prog"] = prog.to_json();
  out["owned"] = strings_json(sm.owned);
  out["script_approval"] = jbool(sm.script_approval);
  out["sm_events"] = strings_json(sm.events);
  return jobj(std::move(out));
}

JsonValue r_remove_key_item(const JsonValue& inp) {
  SearchState sm = sm_from(inp);
  const bool ret = remove_key_item(sm, req_str(inp, "key"));
  JsonValue::Object out;
  out["return"] = jbool(ret);
  out["owned"] = strings_json(sm.owned);
  out["events"] = strings_json(sm.events);
  return jobj(std::move(out));
}

JsonValue r_get_returnable_key_items_on_current_win(const JsonValue& inp) {
  const auto levels = levels_from(inp);
  const GameProgress prog = prog_from(inp);
  return strings_json(get_returnable_key_items_on_current_win(levels, prog));
}

JsonValue r_grant_key_item(const JsonValue& inp) {
  const auto levels = levels_from(inp);
  SearchState sm = sm_from(inp);
  GameProgress prog = prog_from(inp);
  const int ret = grant_key_item(levels, sm, prog, req_str(inp, "key"));
  JsonValue::Object out;
  out["return"] = jint(ret);
  out["owned"] = strings_json(sm.owned);
  out["ever"] = strings_json(sm.ever);
  out["events"] = strings_json(sm.events);
  return jobj(std::move(out));
}

JsonValue r_return_key_item_on_current_win(const JsonValue& inp) {
  const auto levels = levels_from(inp);
  SearchState sm = sm_from(inp);
  GameProgress prog = prog_from(inp);
  const int ret = return_key_item_on_current_win(levels, sm, prog,
                                                 req_str(inp, "key"));
  JsonValue::Object out;
  out["return"] = jint(ret);
  out["owned"] = strings_json(sm.owned);
  out["ever"] = strings_json(sm.ever);
  out["pending"] = strings_json(sm.pending);
  out["events"] = strings_json(sm.events);
  return jobj(std::move(out));
}

JsonValue r_advance_cleared_round_index(const JsonValue& inp) {
  GameProgress prog = prog_from(inp);
  load_round_wins(prog, inp);
  advance_cleared_round_index(prog);
  return prog.to_json();
}

JsonValue r_reset_cleared_round_index(const JsonValue& inp) {
  GameProgress prog = prog_from(inp);
  load_round_wins(prog, inp);
  reset_cleared_round_index(prog);
  return prog.to_json();
}

JsonValue r_get_round_data(const JsonValue& inp) {
  const auto levels = levels_from(inp);
  const GameProgress prog = prog_from(inp);
  return round_to_json(get_round_data(levels, prog, req_ll(inp, "idx_1based")));
}

JsonValue r_fam_table_queries(const JsonValue& inp) {
  const auto levels = levels_from(inp);
  const GameProgress prog = prog_from(inp);
  JsonValue::Object out;
  out["fam_table_game_level"] = jint(get_fam_table_game_level(levels, prog));
  out["upcoming_fam_table_game_level"] =
      jint(get_upcoming_fam_table_game_level(levels, prog));
  out["challenge_bgm_game_level"] =
      jint(get_challenge_bgm_game_level(levels, prog));
  return jobj(std::move(out));
}

JsonValue r_challenge_skip_lookup(const JsonValue& inp) {
  const auto levels = levels_from(inp);
  const GameProgress prog = prog_from(inp);
  return jint(challenge_skip_lookup(levels, prog, req_ll(inp, "n")));
}

JsonValue r_can_advance_challenge_rounds(const JsonValue& inp) {
  const auto levels = levels_from(inp);
  const GameProgress prog = prog_from(inp);
  return jbool(can_advance_challenge_rounds(
      levels, prog, req_ll(inp, "n"), opt_bool(inp, "client", false)));
}

JsonValue r_try_advance_challenge_rounds(const JsonValue& inp) {
  const auto levels = levels_from(inp);
  GameProgress prog = prog_from(inp);
  const int ret = try_advance_challenge_rounds(
      levels, prog, req_ll(inp, "a"), req_ll(inp, "b"),
      opt_bool(inp, "client", false));
  JsonValue::Object out;
  out["return"] = jint(ret);
  out["prog"] = prog.to_json();
  return jobj(std::move(out));
}

JsonValue r_advance_challenge_rounds(const JsonValue& inp) {
  const auto levels = levels_from(inp);
  GameProgress prog = prog_from(inp);
  const int ret = advance_challenge_rounds(levels, prog,
                                           opt_ll(inp, "count", 5));
  JsonValue::Object out;
  out["return"] = jint(ret);
  out["prog"] = prog.to_json();
  return jobj(std::move(out));
}

JsonValue r_chobi_game_level_condition(const JsonValue& inp) {
  return jbool(chobi_game_level_condition(req_ll(inp, "op"),
                                          req_ll(inp, "value"),
                                          req_ll(inp, "current")));
}

JsonValue r_approve_level_advance(const JsonValue& inp) {
  SearchState sm = sm_from(inp);
  const bool ret = approve_level_advance(sm);
  JsonValue::Object out;
  out["return"] = jbool(ret);
  out["script_approval"] = jbool(sm.script_approval);
  return jobj(std::move(out));
}

JsonValue r_overkill_widget_sequence(const JsonValue& inp) {
  double slide_duration = 0.15;
  double slide_offset_x = -120.0;
  double fade_duration = 0.2;
  const JsonValue* d = inp.find("defaults");
  if (d != nullptr && !d->is_null()) {
    if (!d->is_object()) throw std::runtime_error("defaults must be object");
    if (auto v = d->find("slide_duration")) slide_duration = num_of(*v);
    if (auto v = d->find("slide_offset_x")) slide_offset_x = num_of(*v);
    if (auto v = d->find("fade_duration")) fade_duration = num_of(*v);
  }
  OverkillWidgetState w(slide_duration, slide_offset_x, fade_duration);
  if (opt_bool(inp, "has_bonus_text", false)) {
    const JsonValue* bt = inp.find("bonus_text");
    if (bt != nullptr && !bt->is_null()) {
      if (!bt->is_string()) throw std::runtime_error("bonus_text must be string");
      w.bonus_text = bt->as_string();
    } else {
      w.bonus_text = "Overkill Bonus";
    }
    w.bonus_text_present = true;
  }
  const JsonValue* ops = inp.find("ops");
  if (ops == nullptr || !ops->is_array()) throw std::runtime_error("ops must be array");
  JsonValue::Array steps;
  for (const auto& op : ops->as_array()) {
    if (!op.is_array() || op.as_array().empty() || !op.as_array()[0].is_string()) {
      throw std::runtime_error("bad overkill op");
    }
    const auto& a = op.as_array();
    const std::string& name = a[0].as_string();
    JsonValue::Object step;
    if (name == "show_start") {
      w.show_start();
      step["op"] = jstr("show_start");
      step["state"] = w.as_json();
    } else if (name == "hide") {
      w.hide();
      step["op"] = jstr("hide");
      step["state"] = w.as_json();
    } else if (name == "tick") {
      if (a.size() < 2) throw std::runtime_error("tick missing dt");
      const double dt = num_of(a[1]);
      w.tick(dt);
      step["op"] = jstr("tick");
      step["dt"] = jnum(dt);
      step["state"] = w.as_json();
    } else if (name == "set_text") {
      if (a.size() < 2 || !a[1].is_string()) {
        throw std::runtime_error("set_text missing text");
      }
      const std::string text = a[1].as_string();
      const bool ok = w.set_text(text);
      if (ok) w.bonus_text = text;
      step["op"] = jstr("set_text");
      step["text"] = jstr(text);
      step["return"] = jbool(ok);
      step["bonus_text"] = w.bonus_text_present ? jstr(w.bonus_text) : JsonValue();
    } else {
      throw std::runtime_error("unknown overkill op: " + name);
    }
    steps.push_back(jobj(std::move(step)));
  }
  JsonValue::Object out;
  out["steps"] = jarr(std::move(steps));
  out["final"] = w.as_json();
  return jobj(std::move(out));
}

JsonValue r_plan_show_overkill_bonus(const JsonValue& inp) {
  return plan_show_overkill_bonus(req_bool(inp, "widget_exists"),
                                  req_bool(inp, "fade_active"));
}

JsonValue r_wb_coin_step(const JsonValue& inp) {
  return jint(wb_coin_step(req_ll(inp, "current"), req_ll(inp, "goal")));
}

JsonValue r_wb_coin_tick_sequence(const JsonValue& inp) {
  const long long start_current = req_ll(inp, "current");
  const long long goal = req_ll(inp, "goal");
  const long long steps = req_ll(inp, "steps");
  long long current = start_current;
  JsonValue::Array trace;
  for (long long i = 0; i < steps; ++i) {
    current = wb_coin_tick(current, goal);
    trace.push_back(jint(current));
    if (current == goal) break;
  }
  JsonValue::Object out;
  out["trace"] = jarr(std::move(trace));
  out["final"] = jint(current);
  out["reached"] = jbool(current == goal);
  out["step_from_start"] = jint(wb_coin_step(start_current, goal));
  return jobj(std::move(out));
}

JsonValue r_alcohol_update_effect_duration(const JsonValue& inp) {
  const auto count = static_cast<std::int32_t>(req_ll(inp, "count_up_length"));
  const auto interval_min = static_cast<float>(opt_num(inp, "interval_min", 0.5));
  const auto interval_max = static_cast<float>(opt_num(inp, "interval_max", 1.0));
  const auto min_count = static_cast<std::int32_t>(opt_ll(inp, "min_count", 1));
  const auto max_count = static_cast<std::int32_t>(opt_ll(inp, "max_count", 5));
  return jnum(static_cast<double>(alcohol_update_effect_duration(
      count, interval_min, interval_max, min_count, max_count)));
}

JsonValue r_board_count_up_play_rate(const JsonValue& inp) {
  const auto count = static_cast<std::int32_t>(req_ll(inp, "count_up_length"));
  const auto end_time = static_cast<float>(req_num(inp, "end_time"));
  const auto duration = static_cast<float>(req_num(inp, "duration"));
  return jnum(board_count_up_play_rate(count, end_time, duration));
}

JsonValue r_rule_metadata(const JsonValue& inp) {
  std::vector<std::string> keys;
  const JsonValue* keys_v = inp.find("keys");
  if (keys_v != nullptr && !keys_v->is_null()) {
    if (!keys_v->is_array()) throw std::runtime_error("keys must be array");
    for (const auto& k : keys_v->as_array()) {
      if (!k.is_string()) throw std::runtime_error("key must be string");
      keys.push_back(k.as_string());
    }
  }
  if (keys.empty()) {
    keys = {"InitialAlcoholMax", "HardModifiers", "GameLevelDatas"};
  }
  const JsonValue& ra = rule_asset_json();
  JsonValue::Object shipped;
  for (const auto& k : keys) {
    const JsonValue* v = ra.is_object() ? ra.find(k) : nullptr;
    shipped[k] = v != nullptr ? *v : JsonValue();
  }
  JsonValue::Object out;
  out["rule_cdo_defaults"] = rule_cdo_defaults_json();
  out["default_modifiers"] = default_modifiers_json();
  out["modifier_float_offsets"] = modifier_float_offsets_json();
  out["modifier_rule_offsets"] = modifier_rule_offsets_json();
  out["default_modifiers_offsets"] = default_modifiers_offsets_json();
  out["shipped_rule_asset"] = jobj(std::move(shipped));
  out["shipped_rule_asset_key_count"] =
      jint(ra.is_object() ? static_cast<long long>(ra.as_object().size()) : 0);
  out["victory_coin_multiplier_offset"] =
      jint(game_level_victory_coin_multiplier_offset());
  out["victory_coin_multiplier_fallback"] =
      jint(game_level_victory_coin_multiplier_fallback());
  return jobj(std::move(out));
}

JsonValue r_level_descriptors(const JsonValue& /*inp*/) {
  const auto& rows = default_level_rows();
  JsonValue::Object out;
  out["descriptors"] = level_param_descriptors_json();
  out["row1_params"] = make_level_params_from_row(rows[0]);
  out["row1_to_row3_diff"] = make_level_up_param_diff(rows[0], rows[2]);
  return jobj(std::move(out));
}

JsonValue r_result_flow_snapshot(const JsonValue& inp) {
  const JsonValue& rf = result_flow_json();
  std::vector<std::string> keys;
  const JsonValue* keys_v = inp.find("keys");
  if (keys_v != nullptr && !keys_v->is_null()) {
    if (!keys_v->is_array()) throw std::runtime_error("keys must be array");
    for (const auto& k : keys_v->as_array()) {
      if (!k.is_string()) throw std::runtime_error("key must be string");
      keys.push_back(k.as_string());
    }
  }
  if (keys.empty()) {
    if (rf.is_object()) {
      for (const auto& kv : rf.as_object()) keys.push_back(kv.first);
    }
  }
  JsonValue::Object out;
  for (const auto& path : keys) {
    const JsonValue* cur = &rf;
    std::size_t start = 0;
    while (true) {
      const std::size_t dot = path.find('.', start);
      const std::string part =
          dot == std::string::npos ? path.substr(start) : path.substr(start, dot - start);
      if (cur == nullptr || !cur->is_object()) {
        throw std::runtime_error("result_flow path missing: " + path);
      }
      const JsonValue* next = cur->find(part);
      if (next == nullptr) throw std::runtime_error("result_flow path missing: " + path);
      cur = next;
      if (dot == std::string::npos) break;
      start = dot + 1;
    }
    out[path] = *cur;
  }
  return jobj(std::move(out));
}

JsonValue r_data_audit(const JsonValue& /*inp*/) {
  const JsonValue& rows = rows_json();
  const JsonValue& skills = skills_json();
  const JsonValue& levels = normalized_levels_json();

  JsonValue::Object out;
  out["player_level_rows"] = jint(static_cast<long long>(rows.as_array().size()));
  JsonValue::Array pk;
  if (!rows.as_array().empty() && rows.as_array()[0].is_object()) {
    for (const auto& kv : rows.as_array()[0].as_object()) {
      pk.push_back(jstr(kv.first));
    }
  }
  out["player_level_keys"] = jarr(std::move(pk));
  out["skill_item_count"] =
      jint(skills.is_object() ? static_cast<long long>(skills.as_object().size()) : 0);

  JsonValue::Array snapshot;
  if (skills.is_object()) {
    std::vector<int> sids;
    for (const auto& kv : skills.as_object()) sids.push_back(std::stoi(kv.first));
    std::sort(sids.begin(), sids.end());
    for (int sid : sids) {
      const JsonValue* item = skills.find(std::to_string(sid));
      if (item == nullptr || !item->is_object()) continue;
      JsonValue::Object obj = item->as_object();
      obj["skill_item_id"] = jint(sid);
      snapshot.push_back(jobj(std::move(obj)));
    }
  }
  out["skill_rank_snapshot"] = jarr(std::move(snapshot));

  JsonValue::Array game_levels;
  if (levels.is_array()) {
    for (const auto& lv : levels.as_array()) {
      if (!lv.is_object()) continue;
      const JsonValue* norm = lv.find("norm");
      if (norm == nullptr || !norm->is_object()) continue;
      JsonValue::Object entry;
      if (const JsonValue* v = lv.find("name")) entry["name"] = *v;
      if (const JsonValue* v = lv.find("level_index")) entry["level_index"] = *v;
      if (const JsonValue* v = lv.find("victory_coin_multiplier")) {
        entry["victory_coin_multiplier"] = *v;
      }
      if (const JsonValue* v = norm->find("advance_condition")) {
        entry["advance_condition"] = *v;
      }
      if (const JsonValue* v = norm->find("challenge_skip_options")) {
        entry["challenge_skip_options"] = *v;
      }
      if (const JsonValue* v = norm->find("key_items_lost_on_level_start")) {
        entry["key_items_lost_on_level_start"] = *v;
      }
      if (const JsonValue* v = norm->find("key_items_returned_on_win")) {
        entry["key_items_returned_on_win"] = *v;
      }
      const JsonValue* rounds = norm->find("rounds");
      if (rounds != nullptr && rounds->is_array()) {
        entry["round_count"] = jint(static_cast<long long>(rounds->as_array().size()));
        entry["first_round"] = rounds->as_array().empty()
                                   ? JsonValue()
                                   : rounds->as_array().front();
        entry["last_round"] =
            rounds->as_array().empty() ? JsonValue() : rounds->as_array().back();
      } else {
        entry["round_count"] = jint(0);
        entry["first_round"] = JsonValue();
        entry["last_round"] = JsonValue();
      }
      game_levels.push_back(jobj(std::move(entry)));
    }
  }
  out["game_levels"] = jarr(std::move(game_levels));
  out["overkill_widget_defaults"] = overkill_widget_defaults_json();
  return jobj(std::move(out));
}

}  // namespace

bool run_scoring_vector(const std::string& runner, const JsonValue& inputs,
                        JsonValue& out, std::string* error) {
  try {
    if (runner == "get_level_row") out = r_get_level_row(inputs);
    else if (runner == "max_player_level") out = r_max_player_level(inputs);
    else if (runner == "cumulative_xp_table") out = r_cumulative_xp_table(inputs);
    else if (runner == "effective_total_xp") out = r_effective_total_xp(inputs);
    else if (runner == "calc_level_for_xp") out = r_calc_level_for_xp(inputs);
    else if (runner == "apply_level_row") out = r_apply_level_row(inputs);
    else if (runner == "make_level_params_from_row") out = r_make_level_params_from_row(inputs);
    else if (runner == "make_level_up_param_diff") out = r_make_level_up_param_diff(inputs);
    else if (runner == "add_battle_xp") out = r_add_battle_xp(inputs);
    else if (runner == "get_difficulty_preview") out = r_get_difficulty_preview(inputs);
    else if (runner == "add_coin") out = r_add_coin(inputs);
    else if (runner == "set_coin") out = r_set_coin(inputs);
    else if (runner == "get_excess_alcohol") out = r_get_excess_alcohol(inputs);
    else if (runner == "is_fam_overkill") out = r_is_fam_overkill(inputs);
    else if (runner == "apply_coin_gained_multiplier") out = r_apply_coin_gained_multiplier(inputs);
    else if (runner == "calc_victory_coin_reward") out = r_calc_victory_coin_reward(inputs);
    else if (runner == "calc_drink_deck_bonus") out = r_calc_drink_deck_bonus(inputs);
    else if (runner == "make_signed_number_text") out = r_make_signed_number_text(inputs);
    else if (runner == "build_rank_thresholds") out = r_build_rank_thresholds(inputs);
    else if (runner == "is_pct_or_offset_mode") out = r_is_pct_or_offset_mode(inputs);
    else if (runner == "rank_req_value") out = r_rank_req_value(inputs);
    else if (runner == "rank_adjustment_helper") out = r_rank_adjustment_helper(inputs);
    else if (runner == "get_effective_trick_rank") out = r_get_effective_trick_rank(inputs);
    else if (runner == "get_effective_trick_required_alcohol") out = r_get_effective_trick_required_alcohol(inputs);
    else if (runner == "skill_rank_ops") out = r_skill_rank_ops(inputs);
    else if (runner == "get_difficulty") out = r_get_difficulty(inputs);
    else if (runner == "resolve_retry_button_text") out = r_resolve_retry_button_text(inputs);
    else if (runner == "is_level_up_only") out = r_is_level_up_only(inputs);
    else if (runner == "set_level_up_only") out = r_set_level_up_only(inputs);
    else if (runner == "challenge_check") out = r_challenge_check(inputs);
    else if (runner == "get_retry_open_level_options") out = r_get_retry_open_level_options(inputs);
    else if (runner == "setup_challenge_game_over") out = r_setup_challenge_game_over(inputs);
    else if (runner == "notify_growth_finished") out = r_notify_growth_finished(inputs);
    else if (runner == "apply_game_over_growth") out = r_apply_game_over_growth(inputs);
    else if (runner == "evaluate_advance_condition") out = r_evaluate_advance_condition(inputs);
    else if (runner == "is_final_level_cleared") out = r_is_final_level_cleared(inputs);
    else if (runner == "set_current_game_level") out = r_set_current_game_level(inputs);
    else if (runner == "try_advance_game_level_on_round_start") out = r_try_advance_game_level_on_round_start(inputs);
    else if (runner == "remove_key_item") out = r_remove_key_item(inputs);
    else if (runner == "get_returnable_key_items_on_current_win") out = r_get_returnable_key_items_on_current_win(inputs);
    else if (runner == "grant_key_item") out = r_grant_key_item(inputs);
    else if (runner == "return_key_item_on_current_win") out = r_return_key_item_on_current_win(inputs);
    else if (runner == "advance_cleared_round_index") out = r_advance_cleared_round_index(inputs);
    else if (runner == "reset_cleared_round_index") out = r_reset_cleared_round_index(inputs);
    else if (runner == "get_round_data") out = r_get_round_data(inputs);
    else if (runner == "fam_table_queries") out = r_fam_table_queries(inputs);
    else if (runner == "challenge_skip_lookup") out = r_challenge_skip_lookup(inputs);
    else if (runner == "can_advance_challenge_rounds") out = r_can_advance_challenge_rounds(inputs);
    else if (runner == "try_advance_challenge_rounds") out = r_try_advance_challenge_rounds(inputs);
    else if (runner == "advance_challenge_rounds") out = r_advance_challenge_rounds(inputs);
    else if (runner == "chobi_game_level_condition") out = r_chobi_game_level_condition(inputs);
    else if (runner == "approve_level_advance") out = r_approve_level_advance(inputs);
    else if (runner == "overkill_widget_sequence") out = r_overkill_widget_sequence(inputs);
    else if (runner == "plan_show_overkill_bonus") out = r_plan_show_overkill_bonus(inputs);
    else if (runner == "wb_coin_step") out = r_wb_coin_step(inputs);
    else if (runner == "wb_coin_tick_sequence") out = r_wb_coin_tick_sequence(inputs);
    else if (runner == "alcohol_update_effect_duration")
      out = r_alcohol_update_effect_duration(inputs);
    else if (runner == "board_count_up_play_rate")
      out = r_board_count_up_play_rate(inputs);
    else if (runner == "rule_metadata") out = r_rule_metadata(inputs);
    else if (runner == "level_descriptors") out = r_level_descriptors(inputs);
    else if (runner == "result_flow_snapshot") out = r_result_flow_snapshot(inputs);
    else if (runner == "data_audit") out = r_data_audit(inputs);
    else {
      if (error != nullptr) *error = "unknown runner: " + runner;
      return false;
    }
    return true;
  } catch (const std::exception& e) {
    if (error != nullptr) *error = e.what();
    return false;
  }
}

std::string json_to_string(const JsonValue& value) {
  switch (value.type()) {
    case JsonValue::Type::Null:
      return "null";
    case JsonValue::Type::Bool:
      return value.as_bool() ? "true" : "false";
    case JsonValue::Type::Number: {
      const double d = value.as_number();
      if (!std::isfinite(d)) {
        if (std::isnan(d)) return "\"nan\"";
        return d > 0 ? "\"inf\"" : "\"-inf\"";
      }
      char buf[64];
      std::snprintf(buf, sizeof(buf), "%.17g", d);
      return std::string(buf);
    }
    case JsonValue::Type::String: {
      std::string out = "\"";
      for (unsigned char c : value.as_string()) {
        switch (c) {
          case '"': out += "\\\""; break;
          case '\\': out += "\\\\"; break;
          case '\b': out += "\\b"; break;
          case '\f': out += "\\f"; break;
          case '\n': out += "\\n"; break;
          case '\r': out += "\\r"; break;
          case '\t': out += "\\t"; break;
          default:
            if (c < 0x20) {
              char buf[8];
              std::snprintf(buf, sizeof(buf), "\\u%04x", c);
              out += buf;
            } else {
              out.push_back(static_cast<char>(c));
            }
        }
      }
      out.push_back('"');
      return out;
    }
    case JsonValue::Type::Array: {
      std::string out = "[";
      bool first = true;
      for (const auto& item : value.as_array()) {
        if (!first) out.push_back(',');
        first = false;
        out += json_to_string(item);
      }
      out.push_back(']');
      return out;
    }
    case JsonValue::Type::Object: {
      std::string out = "{";
      bool first = true;
      for (const auto& kv : value.as_object()) {
        if (!first) out.push_back(',');
        first = false;
        out += json_to_string(JsonValue::make_string(kv.first));
        out.push_back(':');
        out += json_to_string(kv.second);
      }
      out.push_back('}');
      return out;
    }
  }
  return "null";
}

std::string run_scoring_vector_json(const std::string& runner,
                                    const std::string& inputs_json,
                                    std::string* error) {
  JsonValue inputs;
  data::JsonParseError perr;
  if (!data::parse_json(inputs_json, inputs, &perr)) {
    if (error != nullptr) *error = "inputs JSON parse error: " + perr.message;
    return {};
  }
  JsonValue out;
  if (!run_scoring_vector(runner, inputs, out, error)) return {};
  return json_to_string(out);
}

}  // namespace dg::gameplay::scoring::recovered
