#include "gameplay/bar_runtime_parse_util.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <map>
#include <set>
#include <sstream>

namespace dg::gameplay::bar_runtime::internal {

namespace data = ::dg::gameplay::data;
using data::JsonValue;

bool Reader::fail(const std::string& path, const std::string& message) const {
  if (error != nullptr) {
    *error = file + ": ";
    if (!path.empty()) {
      *error += path + ": ";
    }
    *error += message;
  }
  return false;
}

bool Reader::obj(const JsonValue& v, const std::string& path,
                 const JsonValue*& out) const {
  if (!v.is_object()) {
    return fail(path, "expected object");
  }
  out = &v;
  return true;
}

bool Reader::arr(const JsonValue& v, const std::string& path,
                 const JsonValue::Array*& out) const {
  if (!v.is_array()) {
    return fail(path, "expected array");
  }
  out = &v.as_array();
  return true;
}

bool Reader::expect_keys(const JsonValue& v, const std::string& path,
                         std::initializer_list<std::string_view> keys) const {
  if (!v.is_object()) {
    return fail(path, "expected object");
  }
  std::set<std::string> expected;
  for (std::string_view key : keys) {
    expected.emplace(key);
  }
  std::vector<std::string> missing;
  std::vector<std::string> unexpected;
  for (const std::string& key : expected) {
    if (v.find(key) == nullptr) {
      missing.push_back(key);
    }
  }
  for (const auto& entry : v.as_object()) {
    if (expected.find(entry.first) == expected.end()) {
      unexpected.push_back(entry.first);
    }
  }
  if (!missing.empty() || !unexpected.empty()) {
    std::ostringstream os;
    os << "unexpected key set";
    if (!missing.empty()) {
      os << "; missing:";
      for (const std::string& key : missing) {
        os << " " << key;
      }
    }
    if (!unexpected.empty()) {
      os << "; unexpected:";
      for (const std::string& key : unexpected) {
        os << " " << key;
      }
    }
    return fail(path, os.str());
  }
  return true;
}

const JsonValue* find_field(const JsonValue& parent, std::string_view key) {
  return parent.find(key);
}

bool Reader::field_obj(const JsonValue& parent, std::string_view key,
                       const std::string& path, const JsonValue*& out) const {
  const JsonValue* value = parent.find(key);
  const std::string child = path + "." + std::string(key);
  if (value == nullptr) {
    return fail(child, "missing field");
  }
  return obj(*value, child, out);
}

bool Reader::field_arr(const JsonValue& parent, std::string_view key,
                       const std::string& path, const JsonValue::Array*& out) const {
  const JsonValue* value = parent.find(key);
  const std::string child = path + "." + std::string(key);
  if (value == nullptr) {
    return fail(child, "missing field");
  }
  return arr(*value, child, out);
}

bool Reader::get_string(const JsonValue& obj, std::string_view key,
                        const std::string& path, std::string& out) const {
  if (!obj.is_object()) {
    return fail(path, "expected object");
  }
  const JsonValue* value = obj.find(key);
  const std::string child = path + "." + std::string(key);
  if (value == nullptr) {
    return fail(child, "missing field");
  }
  if (!value->is_string()) {
    return fail(child, "expected string");
  }
  out = value->as_string();
  return true;
}

bool Reader::get_bool(const JsonValue& obj, std::string_view key,
                      const std::string& path, bool& out) const {
  const JsonValue* value = obj.find(key);
  const std::string child = path + "." + std::string(key);
  if (value == nullptr) {
    return fail(child, "missing field");
  }
  if (!value->is_bool()) {
    return fail(child, "expected bool");
  }
  out = value->as_bool();
  return true;
}

bool Reader::get_int(const JsonValue& obj, std::string_view key,
                     const std::string& path, int& out) const {
  const JsonValue* value = obj.find(key);
  const std::string child = path + "." + std::string(key);
  if (value == nullptr) {
    return fail(child, "missing field");
  }
  if (!value->is_number() || !value->as_int(out)) {
    return fail(child, "expected int32");
  }
  return true;
}

bool Reader::get_number(const JsonValue& obj, std::string_view key,
                        const std::string& path, double& out) const {
  const JsonValue* value = obj.find(key);
  const std::string child = path + "." + std::string(key);
  if (value == nullptr) {
    return fail(child, "missing field");
  }
  if (!value->is_number() || !std::isfinite(value->as_number())) {
    return fail(child, "expected finite number");
  }
  out = value->as_number();
  return true;
}

bool Reader::get_nullable_string(const JsonValue& obj, std::string_view key,
                                 const std::string& path, bool& has,
                                 std::string& out) const {
  const JsonValue* value = obj.find(key);
  const std::string child = path + "." + std::string(key);
  if (value == nullptr) {
    return fail(child, "missing field");
  }
  if (value->is_null()) {
    has = false;
    out.clear();
    return true;
  }
  if (!value->is_string()) {
    return fail(child, "expected string or null");
  }
  has = true;
  out = value->as_string();
  return true;
}

bool Reader::get_nullable_int(const JsonValue& obj, std::string_view key,
                              const std::string& path, bool& has, int& out) const {
  const JsonValue* value = obj.find(key);
  const std::string child = path + "." + std::string(key);
  if (value == nullptr) {
    return fail(child, "missing field");
  }
  if (value->is_null()) {
    has = false;
    out = 0;
    return true;
  }
  int parsed = 0;
  if (!value->is_number() || !value->as_int(parsed)) {
    return fail(child, "expected int32 or null");
  }
  has = true;
  out = parsed;
  return true;
}

bool Reader::get_nullable_number(const JsonValue& obj, std::string_view key,
                                 const std::string& path, bool& has,
                                 double& out) const {
  const JsonValue* value = obj.find(key);
  const std::string child = path + "." + std::string(key);
  if (value == nullptr) {
    return fail(child, "missing field");
  }
  if (value->is_null()) {
    has = false;
    out = 0.0;
    return true;
  }
  if (!value->is_number() || !std::isfinite(value->as_number())) {
    return fail(child, "expected finite number or null");
  }
  has = true;
  out = value->as_number();
  return true;
}

bool Reader::loc_ref(const JsonValue& v, const std::string& path, LocRef& out) const {
  if (!expect_keys(v, path, {"key", "table"})) {
    return false;
  }
  if (!get_string(v, "key", path, out.key) ||
      !get_string(v, "table", path, out.table)) {
    return false;
  }
  if (out.key.empty() || out.table.empty()) {
    return fail(path, "localization key/table must be non-empty");
  }
  return true;
}

bool Reader::widget_ref(const JsonValue& v, const std::string& path,
                        WidgetRef& out) const {
  if (!expect_keys(v, path, {"asset", "class", "export", "name"})) {
    return false;
  }
  if (!get_string(v, "asset", path, out.asset) ||
      !get_string(v, "class", path, out.cls) ||
      !get_int(v, "export", path, out.export_index) ||
      !get_string(v, "name", path, out.name)) {
    return false;
  }
  if (out.asset.empty() || out.cls.empty() || out.name.empty()) {
    return fail(path, "widget reference fields must be non-empty");
  }
  return true;
}

bool Reader::script_ref(const JsonValue& v, const std::string& path,
                        std::string& asset, std::string& cls, int& export_index) const {
  if (!expect_keys(v, path, {"asset", "class", "export"})) {
    return false;
  }
  return get_string(v, "asset", path, asset) &&
         get_string(v, "class", path, cls) &&
         get_int(v, "export", path, export_index);
}

bool Reader::video_ref(const JsonValue& v, const std::string& path,
                       std::string& asset) const {
  if (!expect_keys(v, path, {"asset"})) {
    return false;
  }
  return get_string(v, "asset", path, asset);
}

bool Reader::string_array(const JsonValue& v, const std::string& path,
                          std::vector<std::string>& out) const {
  const JsonValue::Array* arr_value = nullptr;
  if (!arr(v, path, arr_value)) {
    return false;
  }
  out.clear();
  out.reserve(arr_value->size());
  for (std::size_t i = 0; i < arr_value->size(); ++i) {
    const JsonValue& item = (*arr_value)[i];
    const std::string child = path + "[" + std::to_string(i) + "]";
    if (!item.is_string()) {
      return fail(child, "expected string");
    }
    out.push_back(item.as_string());
  }
  return true;
}

bool Reader::string_array(const JsonValue::Array& v, const std::string& path,
                          std::vector<std::string>& out) const {
  out.clear();
  out.reserve(v.size());
  for (std::size_t i = 0; i < v.size(); ++i) {
    const JsonValue& item = v[i];
    const std::string child = path + "[" + std::to_string(i) + "]";
    if (!item.is_string()) {
      return fail(child, "expected string");
    }
    out.push_back(item.as_string());
  }
  return true;
}

bool Reader::int_array(const JsonValue::Array& v, const std::string& path,
                       std::vector<int>& out) const {
  out.clear();
  out.reserve(v.size());
  for (std::size_t i = 0; i < v.size(); ++i) {
    const JsonValue& item = v[i];
    const std::string child = path + "[" + std::to_string(i) + "]";
    int parsed = 0;
    if (!item.is_number() || !item.as_int(parsed)) {
      return fail(child, "expected int32");
    }
    out.push_back(parsed);
  }
  return true;
}

bool Reader::int_array(const JsonValue& v, const std::string& path,
                       std::vector<int>& out) const {
  const JsonValue::Array* arr_value = nullptr;
  if (!arr(v, path, arr_value)) {
    return false;
  }
  out.clear();
  out.reserve(arr_value->size());
  for (std::size_t i = 0; i < arr_value->size(); ++i) {
    const JsonValue& item = (*arr_value)[i];
    const std::string child = path + "[" + std::to_string(i) + "]";
    int parsed = 0;
    if (!item.is_number() || !item.as_int(parsed)) {
      return fail(child, "expected int32");
    }
    out.push_back(parsed);
  }
  return true;
}

bool Reader::get_nullable_string_array(const JsonValue& obj, std::string_view key,
                                       const std::string& path, bool& has,
                                       std::vector<std::string>& out) const {
  const JsonValue* value = obj.find(key);
  const std::string child = path + "." + std::string(key);
  if (value == nullptr) {
    return fail(child, "missing field");
  }
  if (value->is_null()) {
    has = false;
    out.clear();
    return true;
  }
  has = true;
  return string_array(*value, child, out);
}

bool Reader::get_nullable_int_array(const JsonValue& obj, std::string_view key,
                                    const std::string& path, bool& has,
                                    std::vector<int>& out) const {
  const JsonValue* value = obj.find(key);
  const std::string child = path + "." + std::string(key);
  if (value == nullptr) {
    return fail(child, "missing field");
  }
  if (value->is_null()) {
    has = false;
    out.clear();
    return true;
  }
  has = true;
  return int_array(*value, child, out);
}

namespace {

bool is_sha256_hex(const std::string& value) {
  if (value.size() != 64) {
    return false;
  }
  for (char ch : value) {
    const bool digit = ch >= '0' && ch <= '9';
    const bool lower = ch >= 'a' && ch <= 'f';
    if (!digit && !lower) {
      return false;
    }
  }
  return true;
}

bool first_json_diff(const JsonValue& declared, const JsonValue& computed,
                     const std::string& path, std::string& out) {
  if (computed.is_object()) {
    if (!declared.is_object()) {
      out = path + " (expected object)";
      return true;
    }
    std::set<std::string> keys;
    for (const auto& e : computed.as_object()) keys.insert(e.first);
    for (const auto& e : declared.as_object()) keys.insert(e.first);
    for (const std::string& key : keys) {
      const JsonValue* a = declared.find(key);
      const JsonValue* b = computed.find(key);
      const std::string child = path + "." + key;
      if (a == nullptr || b == nullptr) {
        out = child + " (missing)";
        return true;
      }
      if (first_json_diff(*a, *b, child, out)) {
        return true;
      }
    }
    return false;
  }
  if (!json_equal(declared, computed)) {
    out = path + " (declared " + json_brief(declared) + ", payload " +
          json_brief(computed) + ")";
    return true;
  }
  return false;
}

} // namespace

bool json_equal(const JsonValue& a, const JsonValue& b) {
  if (a.type() != b.type()) {
    return false;
  }
  switch (a.type()) {
    case JsonValue::Type::Null:
      return true;
    case JsonValue::Type::Bool:
      return a.as_bool() == b.as_bool();
    case JsonValue::Type::Number:
      return a.as_number() == b.as_number();
    case JsonValue::Type::String:
      return a.as_string() == b.as_string();
    case JsonValue::Type::Array: {
      if (a.as_array().size() != b.as_array().size()) {
        return false;
      }
      for (std::size_t i = 0; i < a.as_array().size(); ++i) {
        if (!json_equal(a.as_array()[i], b.as_array()[i])) {
          return false;
        }
      }
      return true;
    }
    case JsonValue::Type::Object: {
      if (a.as_object().size() != b.as_object().size()) {
        return false;
      }
      auto it_a = a.as_object().begin();
      auto it_b = b.as_object().begin();
      for (; it_a != a.as_object().end(); ++it_a, ++it_b) {
        if (it_a->first != it_b->first || !json_equal(it_a->second, it_b->second)) {
          return false;
        }
      }
      return true;
    }
  }
  return false;
}

std::string json_brief(const JsonValue& v) {
  switch (v.type()) {
    case JsonValue::Type::Null:
      return "null";
    case JsonValue::Type::Bool:
      return v.as_bool() ? "true" : "false";
    case JsonValue::Type::Number: {
      std::ostringstream os;
      os << v.as_number();
      return os.str();
    }
    case JsonValue::Type::String:
      return "\"" + v.as_string() + "\"";
    case JsonValue::Type::Array:
      return "array[" + std::to_string(v.as_array().size()) + "]";
    case JsonValue::Type::Object:
      return "object{" + std::to_string(v.as_object().size()) + "}";
  }
  return "?";
}

bool open_dataset(const std::string& data_dir, const std::string& name,
                  const std::string& schema, SourceDigests& sources,
                  JsonValue& root, const JsonValue*& data, std::string* error) {
  std::string path = data_dir;
  if (!path.empty() && path.back() != '/' && path.back() != '\\') {
    path += "/";
  }
  path += name + ".json";
  std::string text;
  std::string read_error;
  if (!data::read_text_file(path, text, &read_error)) {
    if (error != nullptr) {
      *error = name + ".json: cannot read " + path + ": " + read_error;
    }
    return false;
  }
  data::JsonParseError parse_error;
  if (!data::parse_json(text, root, &parse_error)) {
    if (error != nullptr) {
      *error = name + ".json: parse error at byte " +
               std::to_string(parse_error.offset) + ": " + parse_error.message;
    }
    return false;
  }
  Reader r{name + ".json", error};
  if (!r.expect_keys(root, "envelope",
                     {"counts", "data", "generator", "schema", "schemaVersion",
                      "source"})) {
    return false;
  }
  std::string generator;
  std::string schema_value;
  int schema_version = 0;
  if (!r.get_string(root, "generator", "envelope", generator) ||
      !r.get_string(root, "schema", "envelope", schema_value) ||
      !r.get_int(root, "schemaVersion", "envelope", schema_version)) {
    return false;
  }
  if (generator != "x05-gameplay-data/1.0") {
    return r.fail("envelope.generator", "unsupported generator '" + generator + "'");
  }
  if (schema_value != schema) {
    return r.fail("envelope.schema",
                  "expected schema '" + schema + "' but got '" + schema_value + "'");
  }
  if (schema_version != 1) {
    return r.fail("envelope.schemaVersion", "expected 1");
  }

  const JsonValue* source = nullptr;
  if (!r.field_obj(root, "source", "envelope", source) ||
      !r.expect_keys(*source, "envelope.source",
                     {"censusSha256", "extractedIndexSha256"})) {
    return false;
  }
  std::string census;
  std::string index;
  if (!r.get_string(*source, "censusSha256", "envelope.source", census) ||
      !r.get_string(*source, "extractedIndexSha256", "envelope.source", index)) {
    return false;
  }
  if (!is_sha256_hex(census)) {
    return r.fail("envelope.source.censusSha256", "expected 64 lowercase hex digits");
  }
  if (!is_sha256_hex(index)) {
    return r.fail("envelope.source.extractedIndexSha256",
                  "expected 64 lowercase hex digits");
  }
  if (!sources.have) {
    sources.have = true;
    sources.census_sha256 = census;
    sources.extracted_index_sha256 = index;
  } else if (sources.census_sha256 != census ||
             sources.extracted_index_sha256 != index) {
    return r.fail("envelope.source", "source digests differ from other datasets");
  }

  const JsonValue* counts = nullptr;
  if (!r.field_obj(root, "counts", "envelope", counts)) {
    return false;
  }
  (void)counts;
  const JsonValue* data_value = nullptr;
  if (!r.field_obj(root, "data", "envelope", data_value)) {
    return false;
  }
  data = data_value;
  return true;
}

bool verify_counts(const Reader& r, const JsonValue& root,
                   const JsonValue& computed) {
  const JsonValue* declared = root.find("counts");
  if (declared == nullptr || !declared->is_object()) {
    return r.fail("counts", "missing counts object");
  }
  if (!json_equal(*declared, computed)) {
    std::string diff;
    first_json_diff(*declared, computed, "counts", diff);
    return r.fail("counts", "declared counts do not match payload: " + diff);
  }
  return true;
}

bool asset_suffix_id(const std::string& asset, int& out) {
  const std::size_t slash = asset.find_last_of('/');
  const std::string name =
      slash == std::string::npos ? asset : asset.substr(slash + 1);
  const std::size_t underscore = name.find_last_of('_');
  if (underscore == std::string::npos || underscore + 1 >= name.size()) {
    return false;
  }
  const std::string digits = name.substr(underscore + 1);
  for (char ch : digits) {
    if (ch < '0' || ch > '9') {
      return false;
    }
  }
  std::uint64_t value = 0;
  for (char ch : digits) {
    value = value * 10 + static_cast<std::uint64_t>(ch - '0');
    if (value > static_cast<std::uint64_t>(std::numeric_limits<int>::max())) {
      return false;
    }
  }
  out = static_cast<int>(value);
  return true;
}

bool parse_transform_source(const std::string& value, bar::TransformSource& out) {
  if (value == "EBCS_DrinkTransformSourceType::SpecificDrink") {
    out = bar::TransformSource::SpecificDrink;
    return true;
  }
  if (value == "EBCS_DrinkTransformSourceType::AlcoholType") {
    out = bar::TransformSource::AlcoholType;
    return true;
  }
  return false;
}

bool parse_alcohol_type(const std::string& value, bar::AlcoholType& out) {
  if (value == "EBCS_DrinkAlcoholType::Weak") {
    out = bar::AlcoholType::Weak;
    return true;
  }
  if (value == "EBCS_DrinkAlcoholType::Strong") {
    out = bar::AlcoholType::Strong;
    return true;
  }
  return false;
}

bool parse_cut_in_category(const std::string& value, bar::CutInCategory& out) {
  if (value == "EBCS_FamTrickCategory::Rule") {
    out = bar::CutInCategory::Rule;
    return true;
  }
  if (value == "EBCS_FamTrickCategory::Bottle") {
    out = bar::CutInCategory::Bottle;
    return true;
  }
  if (value == "EBCS_FamTrickCategory::Card") {
    out = bar::CutInCategory::Card;
    return true;
  }
  return false;
}

bool parse_effect_class(const std::string& value, bar::EffectClass& out) {
  static const std::map<std::string, bar::EffectClass> kMap = {
      {"BP_SkillEffect_SelectGlass_CheckGlassAlcohol_C",
       bar::EffectClass::CheckGlassAlcohol},
      {"BP_SkillEffect_SelectGlassTwice_C", bar::EffectClass::SelectGlassTwice},
      {"BP_SkillEffect_ReduceAlcoholResultRandom_C",
       bar::EffectClass::ReduceAlcoholResultRandom},
      {"BP_SkillEffect_AddAlcoholToPlayer_C", bar::EffectClass::AddAlcoholToPlayer},
      {"BP_SkillEffect_AddAlcoholMax_C", bar::EffectClass::AddAlcoholMax},
      {"BP_SkillEffect_SelectGlass_MultiplyAlcohol_C",
       bar::EffectClass::MultiplyAlcohol},
      {"BP_SkillEffect_SelectGlassTwice_Fam_C",
       bar::EffectClass::SelectGlassTwiceFam},
      {"BP_SkillEffect_RemoveGlass_C", bar::EffectClass::RemoveGlass},
      {"BP_SkillEffect_AddDrawCard_C", bar::EffectClass::AddDrawCard},
      {"BP_SkillEffect_AddDrawCardByAlcoh_C", bar::EffectClass::AddDrawCardByAlcohol},
      {"BP_SkillEffect_SelectGlass_ChangeDrink_CoinFlip_C",
       bar::EffectClass::ChangeDrinkCoinFlip},
      {"BP_SkillEffect_GiveDeltaAlcohol_C", bar::EffectClass::GiveDeltaAlcohol},
      {"BP_SkillEffect_ClearCards_C", bar::EffectClass::ClearCards},
      {"BP_SkillEffect_ChangeOtherCardRandom_C",
       bar::EffectClass::ChangeOtherCardRandom},
      {"BP_SkillEffect_OffsetAlcoholResult_C", bar::EffectClass::OffsetAlcoholResult},
  };
  auto it = kMap.find(value);
  if (it == kMap.end()) {
    return false;
  }
  out = it->second;
  return true;
}

bool parse_rank_alcohol_mode(const std::string& value, bar::RankAlcoholMode& out) {
  if (value == "EBCS_RankRequiredAlcoholMode::OffsetFromAlcoholMax") {
    out = bar::RankAlcoholMode::OffsetFromAlcoholMax;
    return true;
  }
  if (value == "EBCS_RankRequiredAlcoholMode::Absolute") {
    out = bar::RankAlcoholMode::Absolute;
    return true;
  }
  return false;
}

} // namespace dg::gameplay::bar_runtime::internal
