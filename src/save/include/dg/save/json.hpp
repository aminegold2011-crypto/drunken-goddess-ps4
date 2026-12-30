// Small dependency-free JSON DOM, strict parser and deterministic serializer.
// Part of the clean-room PS4 port persistence layer (task d09).
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <map>
#include <string>
#include <string_view>
#include <variant>
#include <vector>

#include "dg/save/error.hpp"

namespace dg {
namespace save {

class Json {
public:
    enum class Type { Null, Bool, Integer, Real, String, Array, Object };
    using Array = std::vector<Json>;
    using Object = std::map<std::string, Json, std::less<>>;

    Json() = default;
    Json(std::nullptr_t) {}
    Json(bool value) : data_(value) {}
    Json(int value) : data_(static_cast<int64_t>(value)) {}
    Json(int64_t value) : data_(value) {}
    Json(double value) : data_(value) {}
    Json(const char* value) : data_(std::string(value ? value : "")) {}
    Json(std::string value) : data_(std::move(value)) {}
    Json(Array value) : data_(std::move(value)) {}
    Json(Object value) : data_(std::move(value)) {}

    static Json array(Array items = {}) { return Json(std::move(items)); }
    static Json object(Object items = {}) { return Json(std::move(items)); }

    Type type() const;
    bool is_null() const { return type() == Type::Null; }
    bool is_bool() const { return type() == Type::Bool; }
    bool is_integer() const { return type() == Type::Integer; }
    bool is_real() const { return type() == Type::Real; }
    bool is_number() const { return is_integer() || is_real(); }
    bool is_string() const { return type() == Type::String; }
    bool is_array() const { return type() == Type::Array; }
    bool is_object() const { return type() == Type::Object; }

    // Accessors return the supplied fallback (or an empty object) on type
    // mismatch instead of throwing. Callers validate types before reading.
    bool as_bool(bool fallback = false) const;
    int64_t as_int(int64_t fallback = 0) const;
    double as_double(double fallback = 0.0) const;
    const std::string& as_string() const;
    const Array& as_array() const;
    const Object& as_object() const;

    bool contains(std::string_view key) const;
    const Json* find(std::string_view key) const;
    Json* find(std::string_view key);

    // Builder helpers used by settings/codec code and tests.
    Json& set(std::string key, Json value);
    Json& push(Json value);

    size_t size() const;
    bool empty() const { return size() == 0; }

private:
    std::variant<std::nullptr_t, bool, int64_t, double, std::string, Array, Object> data_{nullptr};
};

// Strict RFC 8259 parser. Rejects duplicate object keys, trailing data,
// leading zeros, raw control characters in strings, lone surrogates and
// nesting deeper than 64 levels. Errors carry a byte offset in message.
Result<Json> parse_json(std::string_view text);

// Deterministic serializer: object keys are sorted (std::map), compact mode has
// no insignificant whitespace, pretty mode uses fixed 2-space indentation and
// no trailing newline. Non-finite doubles are emitted as null.
std::string dump_json(const Json& value, bool pretty = false, int indent = 2);

}  // namespace save
}  // namespace dg
