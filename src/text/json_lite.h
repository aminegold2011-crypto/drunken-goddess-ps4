// Minimal strict JSON reader used by the localization table loader.
//
// Dependency-free, locale-independent, validates UTF-8 and rejects duplicate
// object keys / trailing commas / comments so malformed localization tables
// fail loudly with line and column information.
#pragma once

#include <cstddef>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace dg::text {

enum class JsonType { Null, Bool, Number, String, Array, Object };

struct JsonValue {
  JsonType type = JsonType::Null;
  bool bool_value = false;
  double number_value = 0.0;
  std::string string_value;
  std::vector<JsonValue> array_items;
  std::vector<std::pair<std::string, JsonValue>> object_items;
  size_t offset = 0;  // byte offset of the value start in the parsed source

  bool is_null() const { return type == JsonType::Null; }
  bool is_bool() const { return type == JsonType::Bool; }
  bool is_number() const { return type == JsonType::Number; }
  bool is_string() const { return type == JsonType::String; }
  bool is_array() const { return type == JsonType::Array; }
  bool is_object() const { return type == JsonType::Object; }

  // Object member lookup; returns nullptr when absent or when this is not an
  // object.
  const JsonValue* find(std::string_view key) const;
};

class JsonParseError : public std::runtime_error {
 public:
  JsonParseError(const std::string& message, size_t line, size_t column,
                 size_t offset, const std::string& source_name);
  size_t line() const { return line_; }
  size_t column() const { return column_; }
  size_t offset() const { return offset_; }
  const std::string& source_name() const { return source_name_; }

 private:
  size_t line_;
  size_t column_;
  size_t offset_;
  std::string source_name_;
};

// Parses one complete JSON document. Throws JsonParseError on malformed input.
JsonValue parse_json(std::string_view text, const std::string& source_name = "<json>");

// Returns a JSON string literal (including the surrounding double quotes) with
// standard escapes. Assumes input bytes are valid UTF-8.
std::string json_quote(std::string_view text);

}  // namespace dg::text
