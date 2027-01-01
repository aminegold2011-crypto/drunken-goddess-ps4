// Minimal dependency-free JSON reader for the r06 UI runtime.
//
// Kept inside src/ui so the standalone d05/r06 UI build has no dependency on
// src/text. The DOM keeps object members in source order (layout extraction
// relies on widget and child ordering) and preserves UTF-8 strings after
// escape decoding.
#pragma once

#include <initializer_list>
#include <string>
#include <utility>
#include <vector>

namespace dg::ui {

enum class JsonType { Null, Bool, Number, String, Array, Object };

struct JsonValue {
    JsonType type = JsonType::Null;
    bool bool_value = false;
    double number_value = 0.0;
    std::string string_value;
    std::vector<JsonValue> array_items;
    std::vector<std::pair<std::string, JsonValue>> object_items;

    bool is_null() const { return type == JsonType::Null; }
    bool is_bool() const { return type == JsonType::Bool; }
    bool is_number() const { return type == JsonType::Number; }
    bool is_string() const { return type == JsonType::String; }
    bool is_array() const { return type == JsonType::Array; }
    bool is_object() const { return type == JsonType::Object; }

    const JsonValue* find(const std::string& key) const;
    const JsonValue* find_any(std::initializer_list<const char*> keys) const;
    bool has(const std::string& key) const { return find(key) != nullptr; }

    std::string get_string(const std::string& key, const std::string& def = {}) const;
    double get_number(const std::string& key, double def = 0.0) const;
    int get_int(const std::string& key, int def = 0) const;
    bool get_bool(const std::string& key, bool def = false) const;
};

// Parses one complete JSON document. Returns false and fills `error` with
// "<offset>: message" on malformed input.
bool parse_json(const std::string& text, JsonValue* out, std::string* error);

// Reads a UTF-8 JSON file from disk and parses it.
bool load_json_file(const std::string& path, JsonValue* out, std::string* error);

}  // namespace dg::ui
