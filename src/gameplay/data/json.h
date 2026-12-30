// Minimal dependency-free strict JSON reader for the gameplay data loader.
//
// Only what the r03 loader needs is implemented (RFC 8259 value grammar,
// UTF-8 passthrough, \uXXXX + surrogate pairs, duplicate-key rejection,
// nesting limit).  The parser never throws and reports byte offsets.
#pragma once

#include <cstddef>
#include <cstdint>
#include <map>
#include <string>
#include <string_view>
#include <vector>

namespace dg::gameplay::data {

class JsonValue {
public:
    enum class Type { Null, Bool, Number, String, Array, Object };
    using Array = std::vector<JsonValue>;
    using Object = std::map<std::string, JsonValue>;

    JsonValue() = default;

    static JsonValue make_bool(bool value);
    static JsonValue make_number(double value);
    static JsonValue make_string(std::string value);
    static JsonValue make_array(Array value = {});
    static JsonValue make_object(Object value = {});

    Type type() const { return type_; }
    bool is_null() const { return type_ == Type::Null; }
    bool is_bool() const { return type_ == Type::Bool; }
    bool is_number() const { return type_ == Type::Number; }
    bool is_string() const { return type_ == Type::String; }
    bool is_array() const { return type_ == Type::Array; }
    bool is_object() const { return type_ == Type::Object; }

    bool as_bool() const { return bool_; }
    double as_number() const { return number_; }
    const std::string& as_string() const { return string_; }
    const Array& as_array() const { return array_; }
    Array& as_array() { return array_; }
    const Object& as_object() const { return object_; }
    Object& as_object() { return object_; }

    // Returns nullptr when this is not an object or the key is absent.
    const JsonValue* find(std::string_view key) const;

    // True when this is a finite number with an exact int32 value.
    bool as_int(int& out) const;

private:
    Type type_ = Type::Null;
    bool bool_ = false;
    double number_ = 0.0;
    std::string string_;
    Array array_;
    Object object_;
};

struct JsonParseError {
    std::size_t offset = 0;
    std::string message;
};

// Parses exactly one JSON value from text (trailing JSON whitespace allowed).
// On failure returns false and fills *error when non-null.
bool parse_json(std::string_view text, JsonValue& out, JsonParseError* error = nullptr);

// Reads a whole file as bytes.  Returns false and fills *error on failure.
bool read_text_file(const std::string& path, std::string& out, std::string* error = nullptr);

} // namespace dg::gameplay::data
