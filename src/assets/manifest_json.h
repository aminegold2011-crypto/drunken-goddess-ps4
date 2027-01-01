// manifest_json.h - Strict RFC 8259 JSON DOM/parser used by the asset
// manifest loader. Internal to src/assets so the library stays standalone.
#pragma once

#include <cstdint>
#include <map>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace dg::assets::detail {

struct JsonValue {
  enum class Kind { Null, Bool, Integer, Real, String, Array, Object };
  using Array = std::vector<JsonValue>;
  using Object = std::map<std::string, JsonValue, std::less<>>;

  Kind kind = Kind::Null;
  bool bool_value = false;
  int64_t int_value = 0;
  double real_value = 0.0;
  std::string string_value;
  Array array_value;
  Object object_value;

  bool is_null() const noexcept { return kind == Kind::Null; }
  bool is_bool() const noexcept { return kind == Kind::Bool; }
  bool is_integer() const noexcept { return kind == Kind::Integer; }
  bool is_real() const noexcept { return kind == Kind::Real; }
  bool is_number() const noexcept {
    return kind == Kind::Integer || kind == Kind::Real;
  }
  bool is_string() const noexcept { return kind == Kind::String; }
  bool is_array() const noexcept { return kind == Kind::Array; }
  bool is_object() const noexcept { return kind == Kind::Object; }

  const JsonValue* find(std::string_view key) const {
    if (kind != Kind::Object) return nullptr;
    const auto it = object_value.find(key);
    return it == object_value.end() ? nullptr : &it->second;
  }
  bool contains(std::string_view key) const { return find(key) != nullptr; }
};

struct JsonParseResult {
  bool ok = false;
  JsonValue value;
  std::string error;
};

// Strict parser: rejects duplicate object keys, trailing data, leading zeros,
// raw control characters in strings, lone surrogates and nesting deeper than
// 64 levels. Numbers become Integer when they fit int64 and have no fraction
// or exponent, otherwise Real (finite only).
JsonParseResult parse_json_strict(std::string_view text);

}  // namespace dg::assets::detail
