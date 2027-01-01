// Minimal dependency-free JSON DOM parser used by the scene3d runtime.
//
// Supports the complete JSON grammar needed by the converted asset metadata:
// objects, arrays, strings (including \uXXXX surrogate pairs), numbers,
// booleans and null. Parsing is iterative-safe for the shallow documents we
// consume (GLB JSON chunks, scene manifests, material params, flipbook
// descriptors) and rejects trailing garbage.
#pragma once

#include <cstdint>
#include <map>
#include <string>
#include <string_view>
#include <vector>

namespace dg::render::scene3d {

class Json {
 public:
  enum class Type : std::uint8_t { Null, Bool, Number, String, Array, Object };

  Json() = default;

  Type type() const noexcept { return type_; }
  bool is_null() const noexcept { return type_ == Type::Null; }
  bool is_bool() const noexcept { return type_ == Type::Bool; }
  bool is_number() const noexcept { return type_ == Type::Number; }
  bool is_string() const noexcept { return type_ == Type::String; }
  bool is_array() const noexcept { return type_ == Type::Array; }
  bool is_object() const noexcept { return type_ == Type::Object; }

  bool as_bool(bool fallback = false) const noexcept {
    return type_ == Type::Bool ? bool_ : fallback;
  }
  double as_number(double fallback = 0.0) const noexcept {
    return type_ == Type::Number ? number_ : fallback;
  }
  float as_float(float fallback = 0.0f) const noexcept {
    return type_ == Type::Number ? static_cast<float>(number_) : fallback;
  }
  std::int64_t as_int(std::int64_t fallback = 0) const noexcept {
    return type_ == Type::Number ? static_cast<std::int64_t>(number_) : fallback;
  }
  const std::string& as_string() const noexcept { return string_; }
  const std::vector<Json>& items() const noexcept { return array_; }
  const std::map<std::string, Json>& members() const noexcept { return object_; }

  // Lookup helpers; return a static null value when absent or of wrong type.
  const Json& operator[](std::string_view key) const;
  const Json& at(std::size_t index) const;
  std::size_t size() const noexcept {
    if (type_ == Type::Array) return array_.size();
    if (type_ == Type::Object) return object_.size();
    return 0;
  }
  bool contains(std::string_view key) const;

  std::string get_string(std::string_view key, const std::string& fallback = {}) const {
    const Json& v = (*this)[key];
    return v.is_string() ? v.string_ : fallback;
  }
  double get_number(std::string_view key, double fallback = 0.0) const {
    const Json& v = (*this)[key];
    return v.is_number() ? v.number_ : fallback;
  }
  bool get_bool(std::string_view key, bool fallback = false) const {
    const Json& v = (*this)[key];
    return v.is_bool() ? v.bool_ : fallback;
  }
  const Json& get_array(std::string_view key) const;

  static bool parse(std::string_view text, Json* out, std::string* error = nullptr);
  static bool parse_file(const std::string& path, Json* out, std::string* error = nullptr);

 private:
  friend class JsonParser;
  Type type_ = Type::Null;
  bool bool_ = false;
  double number_ = 0.0;
  std::string string_;
  std::vector<Json> array_;
  std::map<std::string, Json> object_;
};

}  // namespace dg::render::scene3d
