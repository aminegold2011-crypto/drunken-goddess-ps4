// Recovered scoring / difficulty / rank / result-flow runtime (p16 / p07).
// 1:1 C++17 port of tools/gameplay/p07_scoring_model.py.  See the header for
// provenance; every formula cites the recovered native VA family in the p07
// dossier and docs/gameplay/scoring_recovered.md.
#include "gameplay/scoring_recovered.h"
#include "gameplay/scoring_recovered_data.inc"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <limits>
#include <map>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace dg::gameplay::scoring::recovered {

namespace {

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

JsonValue event2(const char* name, JsonValue arg) {
  JsonValue::Array a;
  a.push_back(jstr(name));
  a.push_back(std::move(arg));
  return jarr(std::move(a));
}

JsonValue pair_num(long long a, long long b) {
  JsonValue::Array arr;
  arr.push_back(jint(a));
  arr.push_back(jint(b));
  return jarr(std::move(arr));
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

long long to_ll(const JsonValue* v, long long def = 0) {
  if (v == nullptr || v->is_null()) return def;
  if (v->is_number()) {
    const double n = v->as_number();
    if (!std::isfinite(n)) return def;
    return static_cast<long long>(std::trunc(n));
  }
  if (v->is_bool()) return v->as_bool() ? 1 : 0;
  if (v->is_string()) {
    try {
      return std::stoll(v->as_string());
    } catch (...) {
      return def;
    }
  }
  return def;
}

long long field_ll(const JsonValue& obj, const char* key, long long def = 0) {
  return to_ll(obj.find(key), def);
}

std::string field_str(const JsonValue& obj, const char* key,
                      const std::string& def = "") {
  const JsonValue* v = obj.find(key);
  if (v != nullptr && v->is_string()) return v->as_string();
  return def;
}

JsonValue parse_const(const char* text) {
  JsonValue value;
  ::dg::gameplay::data::JsonParseError error;
  if (!::dg::gameplay::data::parse_json(text, value, &error)) {
    throw std::runtime_error("generated scoring data JSON invalid: " +
                             error.message);
  }
  return value;
}

int parse_hex_key(const std::string& key) {
  if (key.size() > 2 && key[0] == '0' &&
      (key[1] == 'x' || key[1] == 'X')) {
    return static_cast<int>(std::stoll(key.substr(2), nullptr, 16));
  }
  return static_cast<int>(std::stoll(key, nullptr, 10));
}

const std::map<std::string, int>& modifier_float_offsets_map() {
  static const std::map<std::string, int> value = [] {
    std::map<std::string, int> out;
    const JsonValue& doc = modifier_float_offsets_json();
    for (const auto& kv : doc.as_object()) {
      out[kv.first] = static_cast<int>(to_ll(&kv.second));
    }
    return out;
  }();
  return value;
}

const std::map<std::string, int>& modifier_rule_offsets_map() {
  static const std::map<std::string, int> value = [] {
    std::map<std::string, int> out;
    const JsonValue& doc = modifier_rule_offsets_json();
    for (const auto& kv : doc.as_object()) {
      out[kv.first] = static_cast<int>(to_ll(&kv.second));
    }
    return out;
  }();
  return value;
}

double minss(double a, double b) {
  // x86 MINSS dst, src: NaN in either operand yields src.
  if (std::isnan(a) || std::isnan(b)) return b;
  return a < b ? a : b;
}

double maxss(double a, double b) {
  // x86 MAXSS dst, src: NaN in either operand yields src.
  if (std::isnan(a) || std::isnan(b)) return b;
  return a > b ? a : b;
}

double divss(double a, double b) {
  // IEEE-754 binary32 DIVSS without C++ FP exceptions / double rounding.
  const float fa = static_cast<float>(a);
  const float fb = static_cast<float>(b);
  if (std::isnan(fa) || std::isnan(fb)) {
    return std::numeric_limits<double>::quiet_NaN();
  }
  if (fb == 0.0f) {
    if (fa == 0.0f) return std::numeric_limits<double>::quiet_NaN();
    return std::copysign(std::numeric_limits<double>::infinity(), static_cast<double>(fa)) *
           std::copysign(1.0, static_cast<double>(fb));
  }
  if (std::isinf(fa) && std::isinf(fb)) {
    return std::numeric_limits<double>::quiet_NaN();
  }
  if (std::isinf(fa)) {
    return std::copysign(std::numeric_limits<double>::infinity(), static_cast<double>(fa)) *
           std::copysign(1.0, static_cast<double>(fb));
  }
  if (std::isinf(fb)) {
    return std::copysign(0.0, static_cast<double>(fa)) *
           std::copysign(1.0, static_cast<double>(fb));
  }
  const float quotient = fa / fb;
  return static_cast<double>(quotient);
}

}  // namespace

// ---------------------------------------------------------------------------
// Numeric helpers
// ---------------------------------------------------------------------------

double f32(double x) {
  const float f = static_cast<float>(x);
  return static_cast<double>(f);
}

double f32_finite_nonneg_or_one(double x) {
  const double v = f32(x);
  if (!std::isfinite(v) || v < 0.0) return 1.0;
  return v;
}

int floor_clamp_i32(double x) {
  if (std::isnan(x)) return 0;
  if (x <= 0.0) return 0;
  if (x >= static_cast<double>(kIntMax)) return kIntMax;
  return static_cast<int>(std::floor(x));
}

int clamp_i32(long long x) {
  if (x < static_cast<long long>(kIntMin)) return kIntMin;
  if (x > static_cast<long long>(kIntMax)) return kIntMax;
  return static_cast<int>(x);
}

int s32(long long x) {
  const std::uint32_t lo = static_cast<std::uint32_t>(x);
  if (lo & 0x80000000u) {
    return static_cast<int>(static_cast<std::int64_t>(lo) - 0x100000000LL);
  }
  return static_cast<int>(lo);
}

long long s64(long long x) {
  const std::uint64_t lo = static_cast<std::uint64_t>(x);
  if (lo & 0x8000000000000000ULL) {
    return static_cast<long long>(lo - 0x8000000000000000ULL) +
           std::numeric_limits<long long>::min();
  }
  return static_cast<long long>(lo);
}

long long round_half_even_f32(double x) {
  const double v = f32(x);
  if (!std::isfinite(v)) {
    throw std::runtime_error("round_half_even_f32 non-finite");
  }
  const double fl = std::floor(v);
  const double diff = v - fl;
  const long long base = static_cast<long long>(fl);
  if (diff < 0.5) return base;
  if (diff > 0.5) return base + 1;
  return (base % 2 == 0) ? base : base + 1;
}

int trunc_i32_from_double(double x) {
  if (std::isnan(x) || x >= 2147483648.0 || x <= -2147483649.0) {
    return kIntMin;
  }
  return static_cast<int>(std::trunc(x));
}

int sar32(int x, int n) {
  if (n <= 0) return x;
  if (n >= 32) return x < 0 ? -1 : 0;
  if (x >= 0) return x >> n;
  return ~((~x) >> n);
}

long long sar64(long long x, int n) {
  if (n <= 0) return x;
  if (n >= 64) return x < 0 ? -1 : 0;
  if (x >= 0) return x >> n;
  return ~((~x) >> n);
}

// ---------------------------------------------------------------------------
// Metadata getters
// ---------------------------------------------------------------------------

const JsonValue& rows_json() {
  static const JsonValue v = parse_const(data::kRowsJson);
  return v;
}
const JsonValue& skills_json() {
  static const JsonValue v = parse_const(data::kSkillsJson);
  return v;
}
const JsonValue& normalized_levels_json() {
  static const JsonValue v = parse_const(data::kLevelsJson);
  return v;
}
const JsonValue& rule_asset_json() {
  static const JsonValue v = parse_const(data::kRuleAssetJson);
  return v;
}
const JsonValue& rule_cdo_defaults_json() {
  static const JsonValue v = parse_const(data::kRuleCdoDefaultsJson);
  return v;
}
const JsonValue& default_modifiers_json() {
  static const JsonValue v = parse_const(data::kDefaultModifiersJson);
  return v;
}
const JsonValue& modifier_float_offsets_json() {
  static const JsonValue v = parse_const(data::kModifierFloatOffsetsJson);
  return v;
}
const JsonValue& modifier_rule_offsets_json() {
  static const JsonValue v = parse_const(data::kModifierRuleOffsetsJson);
  return v;
}
const JsonValue& default_modifiers_offsets_json() {
  static const JsonValue v = parse_const(data::kDefaultModifiersOffsetsJson);
  return v;
}
const JsonValue& level_param_descriptors_json() {
  static const JsonValue v = parse_const(data::kLevelParamDescriptorsJson);
  return v;
}
const JsonValue& overkill_widget_defaults_json() {
  static const JsonValue v = parse_const(data::kOverkillWidgetDefaultsJson);
  return v;
}
const JsonValue& result_flow_json() {
  static const JsonValue v = parse_const(data::kResultFlowJson);
  return v;
}
const JsonValue& data_source_sha256_json() {
  static const JsonValue v = parse_const(data::kDataSourceSha256Json);
  return v;
}
const char* shipping_exe_sha256() { return data::kShippingExeSha256; }
long long shipping_exe_size() { return data::kShippingExeSize; }
int game_level_victory_coin_multiplier_offset() {
  return data::kGameLevelVictoryCoinMultiplierOffset;
}
int game_level_victory_coin_multiplier_fallback() {
  return data::kGameLevelVictoryCoinMultiplierFallback;
}

// ---------------------------------------------------------------------------
// Rule
// ---------------------------------------------------------------------------

Rule::Rule() {
  const JsonValue& doc = rule_cdo_defaults_json();
  for (const auto& kv : doc.as_object()) {
    values[parse_hex_key(kv.first)] = kv.second.as_number();
  }
  values[0xF4] = 14;
  // DEFAULT_MODIFIERS mirrors 1.0 for all seven float modifiers into
  // rule+0x70..0x88 (overwrites the CDO 0x88=1.5 FamAlcoholMax default).
  for (const auto& kv : modifier_float_offsets_map()) {
    float_modifiers[kv.first] = 1.0;
    values[0x40 + kv.second] = 1.0;
  }
}

namespace {

// Numeric JSON override value: numbers, bools, and "nan"/"inf"/"-inf" strings
// (the vector corpus encodes non-finite floats as strings to stay strict JSON).
bool rule_override_number(const JsonValue& v, double& out) {
  if (v.is_number()) {
    out = v.as_number();
    return true;
  }
  if (v.is_bool()) {
    out = v.as_bool() ? 1.0 : 0.0;
    return true;
  }
  if (v.is_string()) {
    const std::string& s = v.as_string();
    if (s == "nan") {
      out = std::numeric_limits<double>::quiet_NaN();
      return true;
    }
    if (s == "inf") {
      out = std::numeric_limits<double>::infinity();
      return true;
    }
    if (s == "-inf") {
      out = -std::numeric_limits<double>::infinity();
      return true;
    }
  }
  return false;
}

}  // namespace

Rule::Rule(const JsonValue& overrides) : Rule() {
  if (overrides.is_null()) return;
  if (!overrides.is_object()) {
    throw std::runtime_error("Rule overrides must be an object");
  }
  for (const auto& kv : overrides.as_object()) {
    const std::string& key = kv.first;
    const JsonValue& v = kv.second;
    if (key == "modifiers") {
      if (v.is_object()) {
        for (const auto& mkv : v.as_object()) {
          const auto it = modifier_float_offsets_map().find(mkv.first);
          if (it != modifier_float_offsets_map().end()) {
            double val = 0.0;
            rule_override_number(mkv.second, val);
            float_modifiers[mkv.first] = val;
            values[0x40 + it->second] = val;
          }
        }
      }
      continue;
    }
    double val = 0.0;
    if (!rule_override_number(v, val)) {
      if (!v.is_null()) {
        throw std::runtime_error("Rule override value must be numeric: " + key);
      }
      val = 0.0;
    }
    if (key.size() > 2 && key[0] == '0' &&
        (key[1] == 'x' || key[1] == 'X')) {
      values[parse_hex_key(key)] = val;
      continue;
    }
    const auto r_it = modifier_rule_offsets_map().find(key);
    if (r_it != modifier_rule_offsets_map().end()) {
      values[r_it->second] = val;
      continue;
    }
    const auto f_it = modifier_float_offsets_map().find(key);
    if (f_it != modifier_float_offsets_map().end()) {
      float_modifiers[key] = val;
      values[0x40 + f_it->second] = val;
      continue;
    }
    if (v.is_number()) float_modifiers[key] = val;
  }
}

bool Rule::has(int offset) const { return values.count(offset) != 0; }

long long Rule::i32(int offset) const {
  const auto it = values.find(offset);
  if (it == values.end()) {
    throw std::out_of_range("Rule missing offset " + std::to_string(offset));
  }
  return static_cast<long long>(std::trunc(it->second));
}

double Rule::f(int offset) const { return f32(values.at(offset)); }
long long Rule::max_coins() const { return i32(0xE4); }
long long Rule::overkill_margin() const { return i32(0xEC); }
long long Rule::overkill_coin_per_alcohol() const { return i32(0xF0); }
long long Rule::max_alcohol_max() const { return i32(0xF8); }
long long Rule::max_player_level_override() const { return i32(0x180); }
long long Rule::initial_alcohol_max() const { return i32(0xF4); }
long long Rule::game_level_count() const {
  return has(0x120) ? i32(0x120) : 5;
}
double Rule::xp_multiplier() const { return f(0x84); }

// ---------------------------------------------------------------------------
// Data parsing
// ---------------------------------------------------------------------------

PlayerLevelRow parse_level_row(const JsonValue& obj) {
  if (!obj.is_object()) throw std::runtime_error("level row must be object");
  PlayerLevelRow row;
  row.xp_to_this_level = field_ll(obj, "XPToThisLevel");
  row.xp_to_this_level_hard = field_ll(obj, "XPToThisLevelHard");
  row.alcohol_max = field_ll(obj, "AlcoholMax");
  row.trick_count = field_ll(obj, "TrickCount");
  row.hand_limit = field_ll(obj, "HandLimit");
  row.lp = field_ll(obj, "LP");
  row.soul_capacity = field_ll(obj, "SoulCapacity");
  row.soul_variety = field_ll(obj, "SoulVariety");
  return row;
}

std::vector<PlayerLevelRow> parse_level_rows(const JsonValue& array) {
  if (!array.is_array()) throw std::runtime_error("rows must be array");
  std::vector<PlayerLevelRow> out;
  out.reserve(array.as_array().size());
  for (const auto& item : array.as_array()) {
    out.push_back(parse_level_row(item));
  }
  return out;
}

const std::vector<PlayerLevelRow>& default_level_rows() {
  static const std::vector<PlayerLevelRow> rows = parse_level_rows(rows_json());
  return rows;
}

int parse_rank_mode(const JsonValue* value) {
  if (value == nullptr || value->is_null()) return 0;
  if (value->is_bool()) return value->as_bool() ? 1 : 0;
  if (value->is_number()) {
    return static_cast<int>(to_ll(value) & 0xFF);
  }
  if (value->is_string()) {
    const std::string& s = value->as_string();
    const std::string suffix = "OffsetFromAlcoholMax";
    if (s.size() >= suffix.size() &&
        s.compare(s.size() - suffix.size(), suffix.size(), suffix) == 0) {
      return 1;
    }
    if (s == "1") return 1;
  }
  return 0;
}

SkillItem parse_skill_item(const JsonValue& obj) {
  if (!obj.is_object()) throw std::runtime_error("skill item must be object");
  SkillItem item;
  item.asset = field_str(obj, "asset");
  item.skill_item_id = field_ll(obj, "skill_item_id", 0);
  item.required_alcohol = field_ll(obj, "required_alcohol", 0);
  const JsonValue* arr = obj.find("rank_required_alcohol");
  if (arr != nullptr && arr->is_array()) {
    for (const auto& v : arr->as_array()) {
      item.rank_required_alcohol.push_back(to_ll(&v));
    }
  }
  item.rank_required_alcohol_percent = truthy(obj.find(
      "rank_required_alcohol_percent"));
  const JsonValue* mode = obj.find("mode");
  item.mode = parse_rank_mode(mode != nullptr ? mode : nullptr);
  item.mode_name = field_str(obj, "mode_name");
  return item;
}

const std::vector<SkillItem>& default_skill_items() {
  static const std::vector<SkillItem> items = [] {
    std::vector<std::pair<int, SkillItem>> keyed;
    const JsonValue& doc = skills_json();
    for (const auto& kv : doc.as_object()) {
      SkillItem item = parse_skill_item(kv.second);
      keyed.emplace_back(static_cast<int>(std::stoll(kv.first)), item);
    }
    std::sort(keyed.begin(), keyed.end(),
              [](const auto& a, const auto& b) { return a.first < b.first; });
    std::vector<SkillItem> out;
    out.reserve(keyed.size());
    for (auto& entry : keyed) {
      SkillItem item = entry.second;
      if (item.skill_item_id == 0) item.skill_item_id = entry.first;
      out.push_back(std::move(item));
    }
    return out;
  }();
  return items;
}

const SkillItem* default_skill_item(int skill_id) {
  for (const auto& item : default_skill_items()) {
    if (item.skill_item_id == skill_id) return &item;
  }
  return nullptr;
}

static std::vector<std::string> string_array(const JsonValue* v) {
  std::vector<std::string> out;
  if (v == nullptr || !v->is_array()) return out;
  for (const auto& item : v->as_array()) {
    if (item.is_string()) out.push_back(item.as_string());
  }
  return out;
}

GameLevelAsset parse_game_level_normalized(const JsonValue& obj) {
  if (!obj.is_object()) throw std::runtime_error("game level must be object");
  GameLevelAsset level;
  level.name = field_str(obj, "name");
  level.level_index = field_ll(obj, "level_index", 1);
  const JsonValue* vcm = obj.find("victory_coin_multiplier");
  if (vcm != nullptr && !vcm->is_null()) {
    level.has_victory_coin_multiplier = true;
    level.victory_coin_multiplier = to_ll(vcm);
  }
  const JsonValue* norm = obj.find("norm");
  if (norm == nullptr || !norm->is_object()) {
    throw std::runtime_error("game level missing norm");
  }
  const JsonValue* ac = norm->find("advance_condition");
  if (ac != nullptr && ac->is_object()) {
    level.advance_condition.enabled = truthy(ac->find("bEnabled"));
    level.advance_condition.require_script_approval =
        truthy(ac->find("bRequireScriptApproval"));
    level.advance_condition.required_level_win_count =
        field_ll(*ac, "RequiredLevelWinCount", 0);
    level.advance_condition.required_key_items =
        string_array(ac->find("RequiredKeyItems"));
  }
  const JsonValue* skips = norm->find("challenge_skip_options");
  if (skips != nullptr && skips->is_array()) {
    for (const auto& entry : skips->as_array()) {
      if (entry.is_array() && entry.as_array().size() >= 2) {
        level.challenge_skip_options.emplace_back(
            to_ll(&entry.as_array()[0]), to_ll(&entry.as_array()[1]));
      }
    }
  }
  level.key_items_lost_on_level_start =
      string_array(norm->find("key_items_lost_on_level_start"));
  const JsonValue* returns = norm->find("key_items_returned_on_win");
  if (returns != nullptr && returns->is_array()) {
    for (const auto& entry : returns->as_array()) {
      if (!entry.is_object()) continue;
      KeyItemsReturnedEntry e;
      e.level_win_count = field_ll(entry, "level_win_count", 0);
      e.key_items = string_array(entry.find("key_items"));
      level.key_items_returned_on_win.push_back(std::move(e));
    }
  }
  const JsonValue* rounds = norm->find("rounds");
  if (rounds != nullptr && rounds->is_array()) {
    for (const auto& entry : rounds->as_array()) {
      if (!entry.is_object()) continue;
      RoundData r;
      r.internal_level = field_ll(entry, "InternalLevel", 0);
      r.fam_table_level = field_ll(entry, "FamTableLevel", 0);
      r.fam_alcohol_max = field_ll(entry, "FamAlcoholMax", 0);
      r.reroll_cost_base_override =
          field_ll(entry, "RerollCostBaseOverride", 0);
      level.rounds.push_back(r);
    }
  }
  return level;
}

const std::vector<GameLevelAsset>& default_levels() {
  static const std::vector<GameLevelAsset> levels = [] {
    std::vector<GameLevelAsset> out;
    const JsonValue& doc = normalized_levels_json();
    if (doc.is_array()) {
      for (const auto& lv : doc.as_array()) {
        out.push_back(parse_game_level_normalized(lv));
      }
    }
    return out;
  }();
  return levels;
}

// ---------------------------------------------------------------------------
// State containers
// ---------------------------------------------------------------------------

JsonValue PlayerState::as_json() const {
  JsonValue::Object o;
  o["total_xp"] = jint(total_xp);
  o["level"] = jint(level);
  o["coin"] = jint(coin);
  o["lp"] = jint(lp);
  o["max_lp"] = jint(max_lp);
  o["alcohol_max"] = jint(alcohol_max);
  o["trick_count"] = jint(trick_count);
  o["hand_limit"] = jint(hand_limit);
  o["soul_capacity"] = jint(soul_capacity);
  o["soul_variety"] = jint(soul_variety);
  o["difficulty"] = jint(difficulty);
  o["current_game_level"] = jint(current_game_level);
  o["run_alcohol_consumed"] = jint(run_alcohol_consumed);
  o["broadcast_flag"] = jint(broadcast_flag);
  o["cached_alcohol_flag"] = jint(cached_alcohol_flag);
  o["cached_alcohol"] = jint(cached_alcohol);
  o["alcohol_max_base"] = jint(alcohol_max_base);
  return jobj(std::move(o));
}

JsonValue GameProgress::to_json() const {
  JsonValue::Object o;
  o["current_level"] = jint(current_level);
  o["win_count"] = jint(win_count);
  o["round_index"] = jint(round_index);
  o["cleared_round"] = jint(cleared_round);
  o["skip_resource"] = jint(skip_resource);
  o["disable_auto_advance"] = jbool(disable_auto_advance);
  o["pending_win"] = jint(pending_win);
  o["pending_flag"] = jbool(pending_flag);
  o["retry_continue_level"] = jint(retry_continue_level);
  o["challenge_bgm_level"] = jint(challenge_bgm_level);
  o["upcoming_level_hint"] = jint(upcoming_level_hint);
  o["level_advanced_this_start"] = jbool(level_advanced_this_start);
  JsonValue::Object rw;
  for (const auto& kv : round_wins) {
    rw[std::to_string(kv.first)] = jint(kv.second);
  }
  o["round_wins"] = jobj(std::move(rw));
  JsonValue::Array ev;
  ev.reserve(events.size());
  for (const auto& e : events) ev.push_back(jstr(e));
  o["events"] = jarr(std::move(ev));
  return jobj(std::move(o));
}

// ---------------------------------------------------------------------------
// Level / XP functions
// ---------------------------------------------------------------------------

const PlayerLevelRow* get_level_row(const std::vector<PlayerLevelRow>* rows,
                                    long long level) {
  if (rows == nullptr) return nullptr;
  if (level < 1 || level > static_cast<long long>(rows->size())) return nullptr;
  return &(*rows)[static_cast<std::size_t>(level - 1)];
}

long long max_player_level(const std::vector<PlayerLevelRow>* rows,
                           const Rule* rule) {
  long long count = rows != nullptr ? static_cast<long long>(rows->size()) : 20;
  count = std::max(count, 1LL);
  if (rule != nullptr) {
    const long long override = rule->max_player_level_override();
    if (override >= 1) return std::min(override, count);
  }
  return count;
}

std::vector<long long> get_cumulative_xp_table(
    const std::vector<PlayerLevelRow>* rows, long long difficulty,
    const Rule* rule) {
  std::vector<long long> out;
  if (rows == nullptr) return out;
  const bool hard = (static_cast<int>(difficulty) & 0xFF) == 1;  // movzx r8b
  const long long max_level = max_player_level(rows, rule);
  long long acc = 0;
  for (long long i = 1; i <= max_level; ++i) {
    const PlayerLevelRow* row = get_level_row(rows, i);
    if (row == nullptr) break;
    const long long inc =
        (hard && row->xp_to_this_level_hard >= 0) ? row->xp_to_this_level_hard
                                                  : row->xp_to_this_level;
    // 0x144e0a828 add edi, ecx (int32 wrap); 0x144e0a84e stores the dword.
    acc = s32(acc + inc);
    out.push_back(acc);
  }
  return out;
}

long long effective_total_xp(long long total_xp, long long difficulty,
                             const Rule* rule) {
  // 0x144e07f17 movzx ebx, dl. 0x144e07f57 call qword ptr [rip+0x1aea9b3]
  // -> IAT 0x1468f2910 = api-ms-win-crt-math-l1-1-0.dll!_finite(double(m));
  // 0x144e07f5d test eax,eax; je 0x144e07f69 replaces non-finite values
  // (+inf, -inf, NaN) with 1.0f (0x146926338). Otherwise 0x144e07f61 xorps
  // xmm0,xmm0; comiss xmm6,xmm0; jae keeps finite values >= 0.0 (-0.0
  // included); negative finite values fall through to 1.0f.
  const int diff = static_cast<int>(difficulty) & 0xFF;
  double m = 1.0;
  if (diff == 1 && rule != nullptr) m = rule->xp_multiplier();
  m = f32_finite_nonneg_or_one(m);
  const double raw = total_xp >= 0 ? static_cast<double>(total_xp) : 0.0;
  const double prod = raw * m;  // double(raw) * cvtps2pd(m); 0 * +inf = NaN
  // 0x144e07f91 roundpd floor; minsd(_, 2147483647.0) returns src on NaN and
  // caps +inf; maxsd(_, 0.0); cvttsd2si.
  if (std::isnan(prod) || std::isinf(prod) ||
      prod >= static_cast<double>(kIntMax)) {
    return kIntMax;
  }
  if (prod <= 0.0) return 0;
  return static_cast<long long>(std::floor(prod));
}

long long calc_level_for_xp(long long xp, long long difficulty,
                            const std::vector<PlayerLevelRow>* rows,
                            const Rule* rule) {
  if (rows == nullptr) return 1;
  const int diff = static_cast<int>(difficulty) & 0xFF;  // movzx r8b
  const long long max_level = max_player_level(rows, rule);
  // xp is the stored int32 argument (0x144e080c5 compares [rsp+0x88] with esi).
  xp = s32(xp);
  long long acc = 0;
  for (long long i = 1; i <= max_level; ++i) {
    const PlayerLevelRow* row = get_level_row(rows, i);
    if (row == nullptr) break;
    const long long inc =
        (diff == 1 && row->xp_to_this_level_hard >= 0)
            ? row->xp_to_this_level_hard
            : row->xp_to_this_level;
    // 0x144e080c3 add esi, eax (int32 wrap); 0x144e080c5 cmp/jl signed 32-bit.
    acc = s32(acc + inc);
    if (xp < acc) return std::max(1LL, i - 1);
  }
  return max_level;
}

long long calc_cached_alcohol(const PlayerState& state, const Rule* rule,
                              long long progress_2b0, long long progress_248) {
  // 0x144e07e80: int64 sum = sext32[+0x240] + sext32[+0x23c] + optional
  // sext32[progress+0x2b0] + sext32[progress+0x248]; cap = s32[rule+0xf8] or
  // INT_MAX, negative cap -> 0; result = max(0, min(sum, cap)).
  long long total = static_cast<long long>(s32(state.alcohol_max_base)) +
                    s32(state.alcohol_max);
  total += static_cast<long long>(s32(progress_2b0)) + s32(progress_248);
  long long cap = rule != nullptr
                      ? static_cast<long long>(s32(rule->max_alcohol_max()))
                      : static_cast<long long>(kIntMax);
  if (cap < 0) cap = 0;
  if (total > cap) total = cap;
  return total > 0 ? total : 0;
}

void apply_level_row(PlayerState& state, const PlayerLevelRow& row,
                     const Rule* rule, long long progress_2b0,
                     long long progress_248) {
  // 0x144e05e50 ApplyLevelRow.
  const long long cap = rule != nullptr
                            ? static_cast<long long>(s32(rule->max_alcohol_max()))
                            : static_cast<long long>(kIntMax);
  const long long new_alcohol_max =
      std::max(0LL, std::min(cap, static_cast<long long>(row.alcohol_max)));
  if (state.alcohol_max != new_alcohol_max) {
    state.alcohol_max = new_alcohol_max;
    if (state.broadcast_flag == 0) {
      state.broadcast_flag = 1;
      state.events.push_back(event2("one_shot_flag_broadcast", jbool(true)));
    }
  }
  if (state.cached_alcohol_flag == 0) {
    const long long old_cached = state.cached_alcohol;
    const long long new_cached =
        calc_cached_alcohol(state, rule, progress_2b0, progress_248);
    if (old_cached != new_cached) {
      state.cached_alcohol = new_cached;
      state.events.push_back(
          event2("cached_alcohol_changed", pair_num(old_cached, new_cached)));
    }
  }
  state.max_lp = row.lp;
  state.lp = row.lp;
  state.trick_count = std::max(0LL, std::min(5LL, row.trick_count));
  if (state.broadcast_flag == 0) {
    state.broadcast_flag = 1;
    state.events.push_back(event2("one_shot_flag_broadcast", jbool(true)));
  }
  state.hand_limit = std::max(0LL, row.hand_limit);
  state.soul_capacity = row.soul_capacity;
  state.soul_variety = row.soul_variety;
}

namespace {

long long row_value_by_field(const PlayerLevelRow& row,
                             const std::string& field) {
  if (field == "AlcoholMax") return row.alcohol_max;
  if (field == "TrickCount") return row.trick_count;
  if (field == "HandLimit") return row.hand_limit;
  if (field == "LP") return row.lp;
  throw std::runtime_error("unknown level param descriptor field: " + field);
}

JsonValue level_param_element(const JsonValue& desc, long long old_v,
                              long long new_v) {
  JsonValue::Object o;
  o["field"] = *desc.find("field");
  o["row_offset"] = *desc.find("row_offset");
  o["parameter_name"] = *desc.find("fallback");
  o["parameter_name_va"] = *desc.find("fallback_va");
  o["display_key"] = *desc.find("key");
  o["display_key_va"] = *desc.find("key_va");
  o["display_fallback"] = *desc.find("fallback");
  o["old_value"] = jint(old_v);
  o["new_value"] = jint(new_v);
  return jobj(std::move(o));
}

}  // namespace

JsonValue make_level_params_from_row(const PlayerLevelRow& row) {
  JsonValue::Array out;
  for (const auto& desc : level_param_descriptors_json().as_array()) {
    const long long v =
        row_value_by_field(row, desc.find("field")->as_string());
    out.push_back(level_param_element(desc, v, v));
  }
  return jarr(std::move(out));
}

JsonValue make_level_up_param_diff(const PlayerLevelRow& old_row,
                                   const PlayerLevelRow& new_row) {
  JsonValue::Array out;
  for (const auto& desc : level_param_descriptors_json().as_array()) {
    const std::string& field = desc.find("field")->as_string();
    const long long old_v = row_value_by_field(old_row, field);
    const long long new_v = row_value_by_field(new_row, field);
    if (old_v != new_v) out.push_back(level_param_element(desc, old_v, new_v));
  }
  return jarr(std::move(out));
}

JsonValue BattleXpResult::to_json() const {
  JsonValue::Object o;
  o["total_xp"] = jint(total_xp);
  o["effective_xp"] =
      has_effective_xp ? jint(effective_xp) : JsonValue();
  o["level"] = jint(level);
  o["leveled_up"] = jbool(leveled_up);
  o["level_up_params"] = level_up_params;
  return jobj(std::move(o));
}

BattleXpResult add_battle_xp(PlayerState& state, long long amount,
                             const std::vector<PlayerLevelRow>* rows,
                             const Rule* rule, bool /*has_difficulty_arg*/,
                             long long /*difficulty_arg*/) {
  BattleXpResult result;
  result.level_up_params = jarr();
  const long long old_run = state.run_alcohol_consumed;
  state.run_alcohol_consumed = 0;
  if (amount < 0) amount = 0;
  if (amount <= 0 || rows == nullptr) {
    if (old_run != 0 && state.broadcast_flag == 0) {
      state.broadcast_flag = 1;
      state.events.push_back(event2("one_shot_flag_broadcast", jbool(true)));
    }
    result.total_xp = state.total_xp;
    result.has_effective_xp = false;
    result.level = state.level;
    result.leveled_up = false;
    return result;
  }
  const long long sum64 = state.total_xp + amount;
  const long long raw =
      sum64 < static_cast<long long>(kIntMax) ? s32(sum64) : kIntMax;
  state.total_xp = raw;
  const long long diff_level = get_difficulty(state, rule, false);
  const long long eff = effective_total_xp(raw, diff_level, rule);
  state.events.push_back(event2("effective_xp_changed", jint(eff)));
  const long long new_level = calc_level_for_xp(eff, diff_level, rows, rule);
  const long long old_level = state.level;
  const bool leveled = new_level > old_level;
  if (leveled) {
    const PlayerLevelRow* old_row = get_level_row(rows, old_level);
    const long long old_lp = s32(state.lp);  // r8d = [state+0x244]
    state.level = new_level;
    const PlayerLevelRow* new_row = get_level_row(rows, new_level);
    if (new_row != nullptr) {
      const long long old_max_lp = s32(state.max_lp);  // ebx = [state+0x248]
      apply_level_row(state, *new_row, rule);
      const long long new_max_lp = s32(state.max_lp);  // edx after ApplyLevelRow
      // 0x144e05691 sub eax, ebx; 0x144e05693 cmovs eax, 0 (wrap then floor).
      const long long gain =
          std::max(0LL, static_cast<long long>(s32(new_max_lp - old_max_lp)));
      // 0x144e05697 add eax, r8d (wrap); 0x144e0569a cmp/cmovl signed min with
      // new_max_lp; 0x144e056a2 test/cmovg floor at 0.
      long long lp = s32(old_lp + gain);
      lp = std::min(lp, new_max_lp);
      if (lp < 0) lp = 0;
      if (lp != old_lp) {
        state.events.push_back(event2("lp_changed", pair_num(old_lp, lp)));
      }
      state.lp = lp;
      if (old_row != nullptr) {
        result.level_up_params = make_level_up_param_diff(*old_row, *new_row);
      }
    }
    state.events.push_back(
        event2("level_changed", pair_num(old_level, new_level)));
  }
  if (state.broadcast_flag == 0) {
    state.broadcast_flag = 1;
    state.events.push_back(event2("one_shot_flag_broadcast", jbool(true)));
  }
  result.total_xp = state.total_xp;
  result.has_effective_xp = true;
  result.effective_xp = eff;
  result.level = state.level;
  result.leveled_up = leveled;
  return result;
}

std::array<long long, 12> get_difficulty_preview(
    const PlayerState& state, long long difficulty,
    const std::vector<PlayerLevelRow>* rows, const Rule* rule) {
  const long long cap = rule != nullptr ? rule->max_alcohol_max() : kIntMax;
  const long long max_level = max_player_level(rows, rule);
  const long long eff = effective_total_xp(state.total_xp, difficulty, rule);
  const long long coin = state.coin;
  long long raw_level = state.level;
  if (rows != nullptr) raw_level = calc_level_for_xp(eff, difficulty, rows, rule);
  const long long level = std::max(1LL, std::min(raw_level, max_level));
  std::array<long long, 12> out{};
  out[0] = level;
  out[1] = max_level;
  out[2] = eff;
  out[3] = coin;
  const PlayerLevelRow* row = get_level_row(rows, level);
  if (row == nullptr) return out;
  const long long alcohol_max =
      std::max(0LL, std::min(cap, row->alcohol_max));
  out[4] = alcohol_max;
  out[5] = row->lp;
  out[6] = row->trick_count;
  out[7] = std::max(0LL, row->hand_limit);
  const PlayerLevelRow* row1 = get_level_row(rows, 1);
  if (row1 == nullptr) return out;
  const long long base_alc =
      std::max(0LL, std::min(cap, row1->alcohol_max));
  // 32-bit sub + cmovs (0x144e0acc6/0x144e0accb, 0x144e0acce/0x144e0acd5,
  // 0x144e0acde/0x144e0ace2, 0x144e0acf1/0x144e0acf3): wrap first, then
  // replace a negative sign bit with 0.
  out[8] = std::max(0LL, static_cast<long long>(s32(out[4] - base_alc)));
  out[9] = std::max(0LL, static_cast<long long>(s32(out[5] - row1->lp)));
  out[10] = std::max(0LL, static_cast<long long>(s32(out[6] - row1->trick_count)));
  out[11] = std::max(
      0LL, static_cast<long long>(s32(out[7] - std::max(0LL, row1->hand_limit))));
  return out;
}

// ---------------------------------------------------------------------------
// Coin functions
// ---------------------------------------------------------------------------

namespace {

int add_coin_helper(PlayerState& state, long long edx, const Rule* rule,
                    bool broadcast_gain) {
  const long long old = state.coin;
  const long long cap = rule != nullptr ? rule->max_coins() : kIntMax;
  const long long new_coin = std::max(0LL, std::min(cap, edx));
  if (new_coin == old) return static_cast<int>(new_coin);
  state.coin = new_coin;
  state.events.push_back(
      event2("coin_changed_0x40", pair_num(old, new_coin)));
  if (old > 0 && new_coin == 0) {
    JsonValue::Object o;
    o["fname_va"] = jint(0x14793CBD8LL);
    // 0x144e128c6 mov r8d,1 (AddSaveStat value); SetCoin wrapper
    // 0x144e12810 also sets r8b=1.
    o["value"] = jint(1);
    state.events.push_back(event2("COIN_ZERO", jobj(std::move(o))));
  }
  if (broadcast_gain && new_coin > old) {
    JsonValue::Object o;
    o["fname_va"] = jint(0x14793CBF0LL);
    o["amount"] = jint(new_coin - old);
    state.events.push_back(event2("COIN_EARNED", jobj(std::move(o))));
  }
  if (state.broadcast_flag == 0) {
    state.broadcast_flag = 1;
    state.events.push_back(event2("one_shot_flag_broadcast", jbool(true)));
  }
  return static_cast<int>(new_coin);
}

}  // namespace

int add_coin(PlayerState& state, long long delta, const Rule* rule,
             bool broadcast_gain) {
  const int d = s32(delta);
  const int coin = s32(state.coin);
  const int pre = clamp_i32(static_cast<long long>(coin) + d);
  return add_coin_helper(state, pre, rule, broadcast_gain);
}

int set_coin(PlayerState& state, long long value, const Rule* rule) {
  const int v = s32(value);
  return add_coin_helper(state, v, rule, true);
}

long long get_excess_alcohol(const JsonValue* fam) {
  if (fam == nullptr || fam->is_null()) return 0;
  if (!fam->is_object()) throw std::runtime_error("fam must be object");
  const int alcohol = s32(to_ll(fam->find("alcohol")));
  const int alcohol_max = s32(to_ll(fam->find("alcohol_max")));
  const int d = s32(static_cast<long long>(alcohol) - alcohol_max);
  return d > 0 ? d : 0;
}

bool is_fam_overkill(const JsonValue* fam, const JsonValue* player_status,
                     const Rule* rule) {
  if (fam == nullptr || fam->is_null() || player_status == nullptr ||
      player_status->is_null()) {
    return false;
  }
  const long long excess = get_excess_alcohol(fam);
  const long long margin =
      rule != nullptr ? std::max(1LL, rule->overkill_margin()) : 10;
  const JsonValue* byte = player_status->find("byte_0x120");
  if (byte == nullptr) throw std::runtime_error("player_status missing byte_0x120");
  return excess >= margin && to_ll(byte) == 0;
}

long long apply_coin_gained_multiplier(long long reward, double mult_a,
                                       double mult_b) {
  const int reward32 = s32(reward);
  if (reward32 <= 0) return reward32;
  const double a = f32_finite_nonneg_or_one(mult_a);
  const double b = f32_finite_nonneg_or_one(mult_b);
  return floor_clamp_i32((static_cast<double>(reward32) * a) * b);
}

JsonValue VictoryCoinReward::to_json() const {
  JsonValue::Object o;
  o["multiplier"] = jint(multiplier);
  o["alcohol_sum"] = jint(alcohol_sum);
  o["base"] = jint(base);
  o["overkill"] = jbool(overkill);
  o["pre_multiplier_reward"] = jint(pre_multiplier_reward);
  o["reward"] = jint(reward);
  return jobj(std::move(o));
}

VictoryCoinReward calc_victory_coin_reward(
    const JsonValue* fam, const JsonValue* player,
    const JsonValue* level_multiplier, const Rule* rule, double mult_a,
    double mult_b, const JsonValue* player_status) {
  const long long fam_alc =
      (fam != nullptr && !fam->is_null()) ? s32(to_ll(fam->find("alcohol"))) : 0;
  const long long player_alc =
      (player != nullptr && !player->is_null())
          ? s32(to_ll(player->find("alcohol")))
          : 0;
  long long mult = game_level_victory_coin_multiplier_fallback();
  if (level_multiplier != nullptr && !level_multiplier->is_null()) {
    mult = s32(to_ll(level_multiplier));
    if (mult < 0) mult = 0;
  }
  const long long alc_sum = s32(player_alc + fam_alc);
  long long base = s64(mult * alc_sum);
  const bool overkill = is_fam_overkill(fam, player_status, rule);
  if (overkill) {
    const long long excess = get_excess_alcohol(fam);
    long long per = 5;
    if (rule != nullptr) {
      per = s32(rule->overkill_coin_per_alcohol());
      if (per < 0) per = 0;
    }
    base = s64(base + s64(per * excess));
  }
  const long long floored = floor_clamp_i32(static_cast<double>(base));
  const long long final_reward =
      apply_coin_gained_multiplier(floored, mult_a, mult_b);
  VictoryCoinReward out;
  out.multiplier = mult;
  out.alcohol_sum = alc_sum;
  out.base = base;
  out.overkill = overkill;
  out.pre_multiplier_reward = floored;
  out.reward = final_reward;
  return out;
}

JsonValue DrinkDeckBonus::to_json() const {
  JsonValue::Object o;
  o["sum_alcohol"] = jint(sum_alcohol);
  o["special_count"] = jint(special_count);
  o["same_alcohol_count"] = jint(same_alcohol_count);
  o["bonus"] = jint(bonus);
  return jobj(std::move(o));
}

DrinkDeckBonus calc_drink_deck_bonus(const JsonValue& components, double mult_a,
                                     double mult_b) {
  long long total = 0;
  long long special = 0;
  std::map<long long, long long> counts;
  if (components.is_array()) {
    for (const auto& comp : components.as_array()) {
      if (comp.is_null()) continue;
      if (!comp.is_object()) throw std::runtime_error("component must be object");
      const int alc = s32(to_ll(comp.find("alcohol")));
      total = s32(total + alc);
      long long special_v = 0;
      const JsonValue* is_special = comp.find("is_special");
      if (is_special != nullptr && !is_special->is_null()) {
        special_v = to_ll(is_special);
      }
      // 0x144deceb6 cmp byte ptr [rsi+0x48], 0: only the low 8 bits count
      // (256/512/0x10000 -> 0, 257 -> 1).
      if ((special_v & 0xFF) != 0) ++special;
      counts[alc] += 1;
    }
  }
  long long same = 0;
  for (const auto& kv : counts) same = std::max(same, kv.second);
  long long base = s32(total + 5 * special);
  long long scaled = base;
  if (same == 2) {
    scaled = trunc_i32_from_double(static_cast<double>(base) * 1.5);
  } else if (same == 3) {
    scaled = s32(base + base);
  }
  long long bonus = scaled > 0 ? scaled : 0;
  if (bonus > 0) {
    const double a = f32_finite_nonneg_or_one(mult_a);
    const double b = f32_finite_nonneg_or_one(mult_b);
    bonus = floor_clamp_i32((static_cast<double>(bonus) * a) * b);
  }
  DrinkDeckBonus out;
  out.sum_alcohol = total;
  out.special_count = special;
  out.same_alcohol_count = same;
  out.bonus = bonus;
  return out;
}

std::string make_signed_number_text(long long value, bool leading_space) {
  unsigned long long magnitude = 0;
  if (value < 0) {
    magnitude = static_cast<unsigned long long>(-(value + 1)) + 1ULL;
  } else {
    magnitude = static_cast<unsigned long long>(value);
  }
  const std::string digits = std::to_string(magnitude);
  // FText::AsNumber(abs(value), Options=nullptr, TargetCulture=empty) at
  // 0x1411f23c0 copies the default culture formatter's
  // FNumberFormattingOptions at +0x8c, installed by 0x1411b7960 ->
  // 0x1411e52f0 with UseGrouping=1. NumberBuilder 0x1411ccb50 then inserts
  // the en/invariant group separator ',' every 3 digits for |N| >= 1000
  // (probe: tools/rev/p16_agent45_signed_number_exe_probe.py).
  std::string grouped;
  grouped.reserve(digits.size() + digits.size() / 3);
  const std::size_t n = digits.size();
  for (std::size_t i = 0; i < n; ++i) {
    if (i != 0 && (n - i) % 3 == 0) {
      grouped.push_back(',');
    }
    grouped.push_back(digits[i]);
  }
  const char* sign = value >= 0 ? "+" : "-";
  const char* prefix = leading_space ? " " : "";
  return std::string(sign) + prefix + grouped;
}

// ---------------------------------------------------------------------------
// Rank functions
// ---------------------------------------------------------------------------

std::array<long long, 4> build_rank_thresholds(const SkillItem& item,
                                               long long max_alcohol) {
  const std::size_t count = item.rank_required_alcohol.size();
  const long long max_alc = s32(max_alcohol);
  if (count == 0) {
    const long long base = s32(item.required_alcohol);
    if (!item.rank_required_alcohol_percent) {
      return {base, base, base, base};
    }
    if (max_alc <= 0) return {0, 0, 0, 0};
    const double x =
        f32(f32(f32(static_cast<double>(max_alc)) * f32(0.02)) *
             f32(static_cast<double>(base)));
    const double y = f32(f32(-0.5) - x);
    const long long r = round_half_even_f32(y);
    const long long v = -sar64(r, 1);
    return {v, v, v, v};
  }
  const bool offset_mode = (item.mode & 0xFF) == 1;
  auto raw_val = [&](std::size_t idx) -> long long {
    long long v = s32(item.rank_required_alcohol[idx]);
    if (offset_mode) {
      if (max_alc <= 0) return 0;
      v = s32(v + max_alc);
    }
    return v < 0 ? 0 : v;
  };
  std::array<long long, 4> out{};
  out[0] = raw_val(0);
  for (std::size_t i = 1; i < 4; ++i) {
    const std::size_t idx = std::min(count - 1, i);
    out[i] = std::max(out[i - 1], raw_val(idx));
  }
  return out;
}

int is_pct_or_offset_mode(const SkillItem& item) {
  if (item.rank_required_alcohol.empty()) {
    return item.rank_required_alcohol_percent ? 1 : 0;
  }
  return (item.mode & 0xFF) == 1 ? 1 : 0;
}

long long rank_req_value(long long thr, double scale, long long base,
                         long long adj) {
  const double scale32 = f32(scale);
  const double two_scale = f32(scale32 + scale32);
  const double prod =
      f32(f32(static_cast<double>(s32(thr))) * two_scale);
  const double x = f32(f32(-0.5) - prod);
  const long long rnd = round_half_even_f32(x);
  const long long eax = sar64(rnd, 1);
  const long long ecx = s32(static_cast<long long>(s32(base)) - eax);
  const long long adj32 = s32(adj);
  if (adj32 != 0) {
    const long long e = s32(ecx + adj32);
    return e < 0 ? 0 : e;
  }
  return ecx;
}

long long rank_adjustment_helper(bool this_present, const SkillItem* item,
                                 bool owner_present, bool owner_228_present,
                                 bool soul_subsystem_present,
                                 long long soul_field_2bc,
                                 bool is_fam_skill) {
  if (!this_present || item == nullptr) return 0;
  if (is_pct_or_offset_mode(*item) != 0) return 0;
  if (is_fam_skill) return 0;
  if (!owner_present || !owner_228_present) return 0;
  if (!soul_subsystem_present) return 0;
  return s32(soul_field_2bc);
}

long long get_effective_trick_rank(
    bool this_present, const SkillItem* item, long long stored_rank,
    bool progress_present, bool owner_present, bool owner_228_present,
    bool main_present, bool player_present, bool status_present,
    long long current_alcohol, long long max_alcohol, double scale,
    long long sign_base, bool soul_subsystem_present,
    long long soul_field_2bc, bool is_fam_skill) {
  if (!this_present || item == nullptr) return 0;
  const long long stored =
      (owner_present && owner_228_present && progress_present)
          ? s32(stored_rank)
          : 0;
  if (is_fam_skill) return stored;
  if (!owner_present) return stored;
  if (!main_present || !player_present || !status_present) return stored;
  const long long adj = rank_adjustment_helper(
      this_present, item, owner_present, owner_228_present,
      soul_subsystem_present, soul_field_2bc, is_fam_skill);
  const auto thresholds = build_rank_thresholds(*item, max_alcohol);
  long long r = std::min(3LL, stored);
  if (r < 0) r = 0;
  if (r <= 0) return 0;
  const long long current = s32(current_alcohol);
  while (r > 0) {
    const long long req = rank_req_value(
        thresholds[static_cast<std::size_t>(std::min(3LL, r))], scale,
        sign_base, adj);
    if (current >= req) return r;
    --r;
  }
  return 0;
}

long long get_effective_trick_required_alcohol(
    bool this_present, const SkillItem* item, long long stored_rank,
    bool progress_present, bool owner_present, bool owner_228_present,
    bool main_present, bool player_present, bool status_present,
    long long current_alcohol, long long max_alcohol, double scale,
    long long sign_base, bool soul_subsystem_present,
    long long soul_field_2bc, bool is_fam_skill) {
  if (item == nullptr) return 0;
  const long long rank = get_effective_trick_rank(
      this_present, item, stored_rank, progress_present, owner_present,
      owner_228_present, main_present, player_present, status_present,
      current_alcohol, max_alcohol, scale, sign_base, soul_subsystem_present,
      soul_field_2bc, is_fam_skill);
  const bool main_resolved = this_present && owner_present && main_present;
  const bool live = main_resolved && player_present && status_present;
  std::array<long long, 4> thresholds{};
  double sc = 1.0;
  long long base = 0;
  if (live) {
    thresholds = build_rank_thresholds(*item, max_alcohol);
    sc = scale;
    base = sign_base;
  } else if (main_resolved) {
    thresholds = build_rank_thresholds(*item, 0);
    sc = scale;
    base = sign_base;
  } else {
    thresholds = build_rank_thresholds(*item, 0);
    sc = 1.0;
    base = 0;
  }
  const long long adj = rank_adjustment_helper(
      this_present, item, owner_present, owner_228_present,
      soul_subsystem_present, soul_field_2bc, is_fam_skill);
  long long idx = std::min(3LL, static_cast<long long>(s32(rank)));
  if (idx < 0) idx = 0;
  return rank_req_value(thresholds[static_cast<std::size_t>(idx)], sc, base,
                        adj);
}

int get_skill_rank_from_map(const std::map<int, int>& rank_map, int skill_id) {
  const auto it = rank_map.find(skill_id);
  return it == rank_map.end() ? 0 : it->second;
}

int rank_up_skill(std::map<int, int>& rank_map, int skill_id) {
  if (skill_id == 0) return 0;
  const int old = get_skill_rank_from_map(rank_map, skill_id);
  const int new_rank = std::max(0, std::min(3, old + 1));
  if (new_rank != old) {
    if (new_rank == 0) {
      rank_map.erase(skill_id);
    } else {
      rank_map[skill_id] = new_rank;
    }
  }
  return new_rank;
}

int reset_skill_rank(std::map<int, int>& rank_map, int skill_id) {
  if (skill_id == 0) return 0;
  rank_map.erase(skill_id);
  return 0;
}

int set_skill_rank(std::map<int, int>& rank_map, int skill_id, int rank) {
  if (skill_id == 0) return 0;
  const int new_rank = std::max(0, std::min(3, rank));
  const int old = get_skill_rank_from_map(rank_map, skill_id);
  if (new_rank == old) return new_rank;
  if (new_rank == 0) {
    rank_map.erase(skill_id);
  } else {
    rank_map[skill_id] = new_rank;
  }
  return new_rank;
}

// ---------------------------------------------------------------------------
// Difficulty / growth-screen result flow
// ---------------------------------------------------------------------------

long long get_difficulty(const PlayerState& state, const Rule* rule,
                         bool demo_build) {
  if (demo_build) return 0;
  if (rule != nullptr) {
    const long long count = rule->game_level_count();
    if (count > 1 && state.current_game_level == count) return 1;
  }
  return static_cast<long long>(state.difficulty) & 0xFF;
}

std::string resolve_retry_button_text(bool hide_retry_button,
                                      const std::string* override_text,
                                      const std::string& default_text) {
  if (hide_retry_button) return "";
  if (override_text != nullptr && !override_text->empty()) {
    return *override_text;
  }
  return default_text;
}

bool is_level_up_only(long long flag_byte_0x328) {
  return (flag_byte_0x328 & 0xFF) != 0;
}

long long set_level_up_only(long long flag_byte_0x328, bool value) {
  return (flag_byte_0x328 & ~0xFFLL) | (value ? 1LL : 0LL);
}

bool challenge_check(bool subsystem_present, long long challenge_flag_3f0,
                     bool demo_build) {
  if (demo_build || !subsystem_present) return false;
  return (challenge_flag_3f0 & 0xFF) == 1;
}

std::string get_retry_open_level_options(
    bool has_gi, bool has_subsystem, long long challenge_flag_3f0,
    long long continue_flag_1b7, long long flag_1d4, long long flag_1b5,
    bool demo_build) {
  if (!has_gi || !has_subsystem) return "From=NewGame?";
  if (challenge_check(has_subsystem, challenge_flag_3f0, demo_build)) return "";
  if (continue_flag_1b7 & 0xFF) return "From=Continue?";
  if ((flag_1d4 & 0xFF) || (flag_1b5 & 0xFF)) return "";
  return "From=NewGame?";
}

JsonValue ChallengeGameOverSetup::to_json() const {
  JsonValue::Object o;
  o["flag_after"] = jbool(flag_after);
  o["return"] = jbool(return_value);
  o["post_action_invoked"] = jbool(post_action_invoked);
  return jobj(std::move(o));
}

ChallengeGameOverSetup setup_challenge_game_over(
    bool has_gi, bool has_subsystem, long long challenge_flag_3f0,
    bool has_post_action_fn, bool post_action_fn_returns,
    bool post_action_returns, bool demo_build, bool flag_0x341) {
  ChallengeGameOverSetup out;
  bool flag = flag_0x341;
  if (!has_gi || !has_subsystem) {
    out.flag_after = flag;
    out.return_value = false;
    out.post_action_invoked = false;
    return out;
  }
  if (!challenge_check(has_subsystem, challenge_flag_3f0, demo_build)) {
    out.flag_after = flag;
    out.return_value = false;
    out.post_action_invoked = false;
    return out;
  }
  flag = true;
  bool reset = false;
  if (has_post_action_fn) {
    reset = post_action_fn_returns;
  } else {
    reset = post_action_returns;
  }
  out.flag_after = flag;
  out.return_value = true;
  out.post_action_invoked = reset;
  return out;
}

JsonValue notify_growth_finished(bool already_notified,
                                 const JsonValue& delegates) {
  JsonValue::Object o;
  o["notified"] = jbool(true);
  JsonValue::Array invoked;
  if (!already_notified && delegates.is_array()) {
    for (const auto& d : delegates.as_array()) {
      if (!d.is_null()) invoked.push_back(d);
    }
  }
  o["invoked"] = jarr(std::move(invoked));
  o["delegate_cleared"] = jbool(!already_notified);
  o["array_cleared"] = jbool(!already_notified);
  return jobj(std::move(o));
}

JsonValue apply_game_over_growth(const std::vector<bool>& conds_in) {
  std::vector<bool> c = conds_in;
  while (c.size() < 5) c.push_back(false);
  std::string path;
  if (c[0] && c[1] && c[2] && c[3] && c[4]) {
    path = "copy_0x100_from_1c8_plus_0x280_to_3d8_plus_0x280";
  } else if (c[4]) {
    path = "reset_zero_0x100_at_3d8_plus_0x280";
  } else {
    path = "no_widget";
  }
  JsonValue::Object o;
  o["path"] = jstr(path);
  o["sets_0x41c"] = jbool(true);
  o["status_0x2c"] = jint(128);
  o["status_0x30"] = jint(-1);
  return jobj(std::move(o));
}

// ---------------------------------------------------------------------------
// U15 GameLevel advance chain
// ---------------------------------------------------------------------------

long long get_max_game_level(const Rule* rule) {
  if (rule == nullptr) return 1;
  return std::max(1LL, rule->game_level_count());
}

const GameLevelAsset* get_game_level_data(
    const std::vector<GameLevelAsset>& levels, long long level) {
  if (level < 1 || level > static_cast<long long>(levels.size())) {
    return nullptr;
  }
  return &levels[static_cast<std::size_t>(level - 1)];
}

static bool contains(const std::vector<std::string>& list,
                     const std::string& value) {
  return std::find(list.begin(), list.end(), value) != list.end();
}

bool evaluate_advance_condition(const std::vector<GameLevelAsset>& levels,
                                const SearchState& sm, const GameProgress& prog,
                                long long extra_wins) {
  const long long level = std::min(
      prog.current_level, static_cast<long long>(levels.size()));
  const GameLevelAsset* asset = get_game_level_data(levels, level);
  if (asset == nullptr) return false;
  const AdvanceCondition& ac = asset->advance_condition;
  if (!ac.enabled) return false;
  if (!ac.require_script_approval) {
    if (ac.required_level_win_count > prog.win_count + extra_wins) return false;
  } else {
    if (!sm.script_approval) return false;
  }
  for (const auto& key : ac.required_key_items) {
    if (!contains(sm.owned, key)) return false;
  }
  return true;
}

bool is_final_level_cleared(const std::vector<GameLevelAsset>& levels,
                            const SearchState& sm, const GameProgress& prog) {
  const long long max_level = static_cast<long long>(levels.size());
  if (max_level <= 0) return false;
  if (prog.current_level < max_level) return false;
  return evaluate_advance_condition(levels, sm, prog, 0);
}

bool set_current_game_level(const std::vector<GameLevelAsset>& levels,
                            GameProgress& prog, long long n) {
  const long long limit = std::max(1LL, static_cast<long long>(levels.size()));
  n = std::max(1LL, std::min(n, limit));
  if (n == prog.current_level) return false;
  const long long old = prog.current_level;
  prog.current_level = n;
  prog.win_count = 0;
  prog.events.push_back("broadcast +0x120 {" + std::to_string(old) + "," +
                        std::to_string(n) + "}");
  prog.events.push_back("mark_dirty +0xb0");
  return true;
}

bool remove_key_item(SearchState& sm, const std::string& key) {
  const std::size_t before = sm.owned.size();
  sm.owned.erase(std::remove(sm.owned.begin(), sm.owned.end(), key),
                 sm.owned.end());
  if (sm.owned.size() != before) {
    sm.events.push_back("broadcast +0x58 key=" + key + " removed");
    return true;
  }
  return false;
}

int try_advance_game_level_on_round_start(
    const std::vector<GameLevelAsset>& levels, SearchState& sm,
    GameProgress& prog) {
  if (prog.disable_auto_advance) return 0;
  const long long old = prog.current_level;
  if (old < static_cast<long long>(levels.size()) &&
      evaluate_advance_condition(levels, sm, prog, 0)) {
    set_current_game_level(levels, prog, old + 1);
  }
  if (prog.current_level != old) {
    const GameLevelAsset* asset =
        get_game_level_data(levels, prog.current_level);
    if (asset == nullptr) throw std::runtime_error("advanced level missing");
    for (const auto& key : asset->key_items_lost_on_level_start) {
      remove_key_item(sm, key);
    }
    sm.script_approval = false;
    prog.level_advanced_this_start = true;
    prog.events.push_back("level_advanced " + std::to_string(old) + "->" +
                          std::to_string(prog.current_level) +
                          " clear_script_approval");
    return 1;
  }
  sm.script_approval = false;
  return 0;
}

std::vector<std::string> get_returnable_key_items_on_current_win(
    const std::vector<GameLevelAsset>& levels, const GameProgress& prog) {
  const GameLevelAsset* asset =
      get_game_level_data(levels, prog.current_level);
  std::vector<std::string> out;
  if (asset == nullptr) return out;
  const long long target =
      prog.win_count + (prog.cleared_round < prog.round_index ? 1 : 0);
  for (const auto& entry : asset->key_items_returned_on_win) {
    if (entry.level_win_count != target) continue;
    for (const auto& key : entry.key_items) {
      if (!key.empty() && !contains(out, key)) out.push_back(key);
    }
  }
  return out;
}

int grant_key_item(const std::vector<GameLevelAsset>& levels, SearchState& sm,
                   const GameProgress& prog, const std::string& key) {
  if (levels.size() > 1 &&
      prog.current_level == static_cast<long long>(levels.size())) {
    return 0;
  }
  if (!contains(sm.known_keys, key)) return 0;
  const bool first = !contains(sm.ever, key);
  if (!contains(sm.owned, key)) sm.owned.push_back(key);
  sm.ever.push_back(key);
  sm.events.push_back("broadcast +0x58 key=" + key +
                      " first=" + (first ? "True" : "False"));
  return 1;
}

int return_key_item_on_current_win(
    const std::vector<GameLevelAsset>& levels, SearchState& sm,
    const GameProgress& prog, const std::string& key) {
  if (key.empty()) return 0;
  const auto returnable =
      get_returnable_key_items_on_current_win(levels, prog);
  if (!contains(returnable, key)) return 0;
  if (contains(sm.owned, key)) return 1;
  grant_key_item(levels, sm, prog, key);
  sm.pending.push_back(key);
  return 1;
}

RoundData get_round_data(const std::vector<GameLevelAsset>& levels,
                         const GameProgress& prog, long long idx_1based) {
  RoundData def;
  def.fam_alcohol_max = 10;
  const GameLevelAsset* asset =
      get_game_level_data(levels, prog.current_level);
  if (asset == nullptr) return def;
  const auto& rounds = asset->rounds;
  if (rounds.empty()) return def;
  const long long n = static_cast<long long>(rounds.size());
  const long long i = std::min(std::max(idx_1based, 1LL), n);
  return rounds[static_cast<std::size_t>(i - 1)];
}

long long challenge_skip_lookup(const std::vector<GameLevelAsset>& levels,
                                const GameProgress& prog, long long n) {
  const GameLevelAsset* asset =
      get_game_level_data(levels, prog.current_level);
  if (asset == nullptr) return -1;
  for (const auto& opt : asset->challenge_skip_options) {
    if (opt.first == n) return opt.second;
  }
  return -1;
}

bool can_advance_challenge_rounds(const std::vector<GameLevelAsset>& levels,
                                  const GameProgress& prog, long long n,
                                  bool client) {
  if (client) return false;
  if (levels.size() <= 1 ||
      prog.current_level != static_cast<long long>(levels.size())) {
    return false;
  }
  const GameLevelAsset* asset =
      get_game_level_data(levels, prog.current_level);
  if (asset == nullptr) return false;
  const long long cost = challenge_skip_lookup(levels, prog, n);
  if (cost < 0) return false;
  const AdvanceCondition& ac = asset->advance_condition;
  if (!ac.enabled) return false;
  const long long win = prog.win_count + 1;
  if (win <= 0 || n <= 0) return false;
  if (cost > prog.skip_resource) return false;
  if (ac.required_level_win_count <= 0) return false;
  if (win + n > ac.required_level_win_count) return false;
  return true;
}

int try_advance_challenge_rounds(const std::vector<GameLevelAsset>& levels,
                                 GameProgress& prog, long long a, long long b,
                                 bool client) {
  if (client) return 0;
  if (levels.size() <= 1 ||
      prog.current_level != static_cast<long long>(levels.size())) {
    return 0;
  }
  const GameLevelAsset* asset =
      get_game_level_data(levels, prog.current_level);
  if (asset == nullptr) return 0;
  const AdvanceCondition& ac = asset->advance_condition;
  if (!ac.enabled) return 0;
  if (challenge_skip_lookup(levels, prog, a) != b) return 0;
  const long long win = prog.win_count + 1;
  if (win <= 0 || a <= 0 || b < 0 || b > prog.skip_resource) return 0;
  if (ac.required_level_win_count <= 0 ||
      win + a > ac.required_level_win_count) {
    return 0;
  }
  const long long old_res = prog.skip_resource;
  prog.skip_resource -= b;
  if (prog.skip_resource != old_res) {
    prog.events.push_back("broadcast +0x40 {" + std::to_string(old_res) + "," +
                          std::to_string(prog.skip_resource) + "}");
  }
  prog.win_count = win + a - 1;
  prog.pending_win = 0;
  prog.pending_flag = false;
  prog.events.push_back("mark_dirty +0xb0");
  return 1;
}

int advance_challenge_rounds(const std::vector<GameLevelAsset>& levels,
                             GameProgress& prog, long long count) {
  const long long b = challenge_skip_lookup(levels, prog, count);
  return try_advance_challenge_rounds(levels, prog, count, b, false);
}

void advance_cleared_round_index(GameProgress& prog) {
  prog.pending_win = 0;
  prog.pending_flag = false;
  if (prog.cleared_round < prog.round_index) {
    prog.round_wins[prog.cleared_round] += 1;
    prog.win_count += 1;
    const long long old = prog.cleared_round;
    prog.cleared_round += 1;
    prog.events.push_back("broadcast +0x110 {" + std::to_string(old) + "," +
                          std::to_string(prog.cleared_round) + "}");
    prog.events.push_back("mark_dirty +0xb0");
  }
}

void reset_cleared_round_index(GameProgress& prog) {
  prog.round_wins.clear();
  prog.win_count = 0;
  prog.cleared_round = 0;
  prog.events.push_back("mark_dirty +0xb0");
}

long long get_fam_table_game_level(
    const std::vector<GameLevelAsset>& levels, const GameProgress& prog) {
  if (levels.size() <= 1 ||
      prog.current_level != static_cast<long long>(levels.size())) {
    return 0;
  }
  if (prog.pending_win == prog.win_count + 1 && prog.pending_flag) return 4;
  const RoundData row = get_round_data(levels, prog, prog.win_count + 1);
  return row.fam_table_level > 0 ? row.fam_table_level : prog.current_level;
}

long long get_upcoming_fam_table_game_level(
    const std::vector<GameLevelAsset>& levels, const GameProgress& prog) {
  if (levels.size() <= 1 ||
      prog.current_level != static_cast<long long>(levels.size())) {
    return 0;
  }
  if (prog.pending_win != prog.win_count + 1) {
    const RoundData row = get_round_data(levels, prog, prog.win_count + 1);
    if (row.internal_level > 1 &&
        prog.upcoming_level_hint < row.internal_level) {
      return 4;
    }
  }
  return 0;
}

long long get_challenge_bgm_game_level(
    const std::vector<GameLevelAsset>& levels, const GameProgress& prog) {
  if (levels.size() > 1 &&
      prog.current_level == static_cast<long long>(levels.size()) &&
      prog.challenge_bgm_level >= 1 &&
      prog.challenge_bgm_level <= static_cast<long long>(levels.size())) {
    return prog.challenge_bgm_level;
  }
  return 0;
}

bool chobi_game_level_condition(long long op, long long value,
                                long long current) {
  switch (op) {
    case 0: return value == current;
    case 1: return value != current;
    case 2: return current < value;
    case 3: return current <= value;
    case 4: return current > value;
    case 5: return current >= value;
    default: return false;
  }
}

bool approve_level_advance(SearchState& sm) {
  sm.script_approval = true;
  return true;
}

// ---------------------------------------------------------------------------
// BCS_OverkillBonusWidget + WB_Coin
// ---------------------------------------------------------------------------

OverkillWidgetState::OverkillWidgetState(double slide_duration_in,
                                         double slide_offset_x_in,
                                         double fade_duration_in)
    : slide_duration(f32(slide_duration_in)),
      slide_offset_x(f32(slide_offset_x_in)),
      fade_duration(f32(fade_duration_in)) {}

bool OverkillWidgetState::slide_active() const {
  return (state_word & 0xFF) != 0;
}

bool OverkillWidgetState::fade_active() const {
  return ((state_word >> 8) & 0xFF) != 0;
}

void OverkillWidgetState::show_start() {
  state_word = 0x0001;
  elapsed = 0.0;
  opacity = 0.0;
  x = slide_offset_x;
  y = 0.0;
  removed = false;
}

void OverkillWidgetState::hide() {
  state_word = 0x0100;
  elapsed = 0.0;
  saved_opacity = opacity;
  saved_x = x;
  saved_y = y;
  if (fade_duration <= 0.0) {
    state_word = 0;
    removed = true;
  }
}

void OverkillWidgetState::tick(double dt_in) {
  // Overkill_Tick 0x144e76130, exact SSE instruction order (see p07 dossier).
  const float dt = static_cast<float>(dt_in);
  if (slide_active()) {
    // 0x144e76229: addss xmm7,[+0x488]; movss elapsed.
    const float elapsed_f = dt + static_cast<float>(elapsed);
    elapsed = static_cast<double>(elapsed_f);
    double alpha = 1.0;
    // 0x144e7623c: comiss dur,0; jbe -> alpha = 1.0 (dur<=0 or NaN).
    if (slide_duration > 0.0) {
      alpha = minss(divss(elapsed, slide_duration), 1.0);
      alpha = maxss(alpha, 0.0);
    }
    opacity = alpha;
    // 0x144e76280: mulss xmm0(offset), alpha; subss offset, product.
    const float offset = static_cast<float>(slide_offset_x);
    const float alpha_f = static_cast<float>(alpha);
    const float scaled = offset * alpha_f;
    x = static_cast<double>(offset - scaled);
    y = 0.0;
    if (alpha >= 1.0) state_word &= ~0x00FFLL;
  } else if (fade_active()) {
    // 0x144e76165: addss xmm7,[+0x488]; movss elapsed.
    const float elapsed_f = dt + static_cast<float>(elapsed);
    elapsed = static_cast<double>(elapsed_f);
    // 0x144e7617b: divss xmm7,[+0x478]; minss 1.0; maxss 0.0.
    // Note: no fade_duration<=0 guard in native; NaN/0 clamps to 1.0.
    double alpha = minss(divss(elapsed, fade_duration), 1.0);
    alpha = maxss(alpha, 0.0);
    // 0x144e76197: mulss(saved_opacity, alpha); subss saved_opacity, product.
    const float saved_op = static_cast<float>(saved_opacity);
    const float alpha_f = static_cast<float>(alpha);
    opacity = static_cast<double>(saved_op - (saved_op * alpha_f));
    // 0x144e761a7..0x144e761ee: translation interpolated in double precision.
    const double a_d = alpha;
    x = ((slide_offset_x - saved_x) * a_d) + saved_x;
    y = saved_y - (saved_y * a_d);
    if (alpha >= 1.0) {
      state_word &= ~0xFF00LL;
      removed = true;
    }
  }
}

bool OverkillWidgetState::set_text(const std::string& text) {
  if (!bonus_text_present) return false;
  bonus_text = text;
  return true;
}

JsonValue OverkillWidgetState::as_json() const {
  JsonValue::Object o;
  o["slide_active"] = jbool(slide_active());
  o["fade_active"] = jbool(fade_active());
  o["state_word"] = jint(state_word);
  o["elapsed"] = jnum(elapsed);
  o["opacity"] = jnum(opacity);
  o["translation_x"] = jnum(x);
  o["translation_y"] = jnum(y);
  o["removed"] = jbool(removed);
  o["saved_opacity"] = jnum(saved_opacity);
  o["saved_x"] = jnum(saved_x);
  o["saved_y"] = jnum(saved_y);
  return jobj(std::move(o));
}

JsonValue plan_show_overkill_bonus(bool widget_exists, bool fade_active) {
  JsonValue::Object o;
  if (!widget_exists) {
    o["create_widget"] = jbool(true);
    o["call_show"] = jbool(true);
    o["restart_slide"] = jbool(true);
    o["set_text"] = jbool(true);
  } else if (fade_active) {
    o["create_widget"] = jbool(false);
    o["call_show"] = jbool(false);
    o["restart_slide"] = jbool(true);
    o["set_text"] = jbool(true);
  } else {
    o["create_widget"] = jbool(false);
    o["call_show"] = jbool(false);
    o["restart_slide"] = jbool(false);
    o["set_text"] = jbool(true);
  }
  return jobj(std::move(o));
}

long long wb_coin_step(long long current, long long goal) {
  const long long diff = goal >= current ? goal - current : current - goal;
  return std::max(1LL, (diff + 24) / 25);
}

long long wb_coin_tick(long long current, long long goal) {
  const long long step = wb_coin_step(current, goal);
  const long long lo = current - step;
  const long long hi = current + step;
  return std::max(lo, std::min(hi, goal));
}

}  // namespace dg::gameplay::scoring::recovered
