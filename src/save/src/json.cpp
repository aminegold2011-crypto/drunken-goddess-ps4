#include "dg/save/json.hpp"

#include <cerrno>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <utility>

namespace dg {
namespace save {

Json::Type Json::type() const {
    switch (data_.index()) {
        case 0: return Type::Null;
        case 1: return Type::Bool;
        case 2: return Type::Integer;
        case 3: return Type::Real;
        case 4: return Type::String;
        case 5: return Type::Array;
        case 6: return Type::Object;
    }
    return Type::Null;
}

bool Json::as_bool(bool fallback) const {
    if (const auto* p = std::get_if<bool>(&data_)) return *p;
    return fallback;
}

int64_t Json::as_int(int64_t fallback) const {
    if (const auto* p = std::get_if<int64_t>(&data_)) return *p;
    return fallback;
}

double Json::as_double(double fallback) const {
    if (const auto* p = std::get_if<double>(&data_)) return *p;
    if (const auto* p = std::get_if<int64_t>(&data_)) return static_cast<double>(*p);
    return fallback;
}

const std::string& Json::as_string() const {
    static const std::string empty;
    if (const auto* p = std::get_if<std::string>(&data_)) return *p;
    return empty;
}

const Json::Array& Json::as_array() const {
    static const Array empty;
    if (const auto* p = std::get_if<Array>(&data_)) return *p;
    return empty;
}

const Json::Object& Json::as_object() const {
    static const Object empty;
    if (const auto* p = std::get_if<Object>(&data_)) return *p;
    return empty;
}

bool Json::contains(std::string_view key) const {
    return find(key) != nullptr;
}

const Json* Json::find(std::string_view key) const {
    const auto* obj = std::get_if<Object>(&data_);
    if (!obj) return nullptr;
    auto it = obj->find(key);
    return it == obj->end() ? nullptr : &it->second;
}

Json* Json::find(std::string_view key) {
    auto* obj = std::get_if<Object>(&data_);
    if (!obj) return nullptr;
    auto it = obj->find(key);
    return it == obj->end() ? nullptr : &it->second;
}

Json& Json::set(std::string key, Json value) {
    if (!is_object()) data_ = Object{};
    std::get<Object>(data_)[std::move(key)] = std::move(value);
    return *this;
}

Json& Json::push(Json value) {
    if (!is_array()) data_ = Array{};
    std::get<Array>(data_).push_back(std::move(value));
    return *this;
}

size_t Json::size() const {
    switch (type()) {
        case Type::String: return std::get<std::string>(data_).size();
        case Type::Array: return std::get<Array>(data_).size();
        case Type::Object: return std::get<Object>(data_).size();
        default: return 0;
    }
}

namespace {

constexpr int kMaxDepth = 64;

bool is_digit(char c) { return c >= '0' && c <= '9'; }

void append_utf8(std::string& out, uint32_t cp) {
    if (cp <= 0x7F) {
        out.push_back(static_cast<char>(cp));
    } else if (cp <= 0x7FF) {
        out.push_back(static_cast<char>(0xC0 | (cp >> 6)));
        out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
    } else if (cp <= 0xFFFF) {
        out.push_back(static_cast<char>(0xE0 | (cp >> 12)));
        out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
        out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
    } else {
        out.push_back(static_cast<char>(0xF0 | (cp >> 18)));
        out.push_back(static_cast<char>(0x80 | ((cp >> 12) & 0x3F)));
        out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
        out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
    }
}

class Parser {
public:
    explicit Parser(std::string_view text) : text_(text) {}

    Result<Json> parse() {
        skip_ws();
        if (pos_ >= text_.size()) {
            return fail("unexpected end of input: expected JSON value");
        }
        Json value;
        Error err;
        if (!parse_value(value, 0, err)) {
            return Result<Json>::failure(err);
        }
        skip_ws();
        if (pos_ != text_.size()) {
            return fail("trailing characters after JSON value");
        }
        return Result<Json>::success(std::move(value));
    }

private:
    void skip_ws() {
        while (pos_ < text_.size()) {
            char c = text_[pos_];
            if (c == ' ' || c == '\t' || c == '\n' || c == '\r') {
                ++pos_;
            } else {
                break;
            }
        }
    }

    Result<Json> fail(const std::string& message) const {
        return Result<Json>::failure(
            ErrorCode::ParseError,
            message + " at offset " + std::to_string(pos_));
    }

    bool fail_err(const std::string& message, Error& err) const {
        err.code = ErrorCode::ParseError;
        err.message = message + " at offset " + std::to_string(pos_);
        return false;
    }

    bool parse_value(Json& out, int depth, Error& err) {
        if (depth > kMaxDepth) {
            return fail_err("maximum nesting depth exceeded", err);
        }
        if (pos_ >= text_.size()) {
            return fail_err("unexpected end of input while expecting a value", err);
        }
        char c = text_[pos_];
        switch (c) {
            case 'n':
                if (!match_literal("null", err)) return false;
                out = Json();
                return true;
            case 't':
                if (!match_literal("true", err)) return false;
                out = Json(true);
                return true;
            case 'f':
                if (!match_literal("false", err)) return false;
                out = Json(false);
                return true;
            case '"': {
                std::string s;
                if (!parse_string(s, err)) return false;
                out = Json(std::move(s));
                return true;
            }
            case '[': return parse_array(out, depth, err);
            case '{': return parse_object(out, depth, err);
            default:
                if (c == '-' || is_digit(c)) return parse_number(out, err);
                return fail_err(std::string("unexpected character '") + c + "'", err);
        }
    }

    bool match_literal(std::string_view lit, Error& err) {
        if (text_.substr(pos_, lit.size()) != lit) {
            return fail_err("invalid literal", err);
        }
        pos_ += lit.size();
        return true;
    }

    bool parse_hex4(uint32_t& cp, Error& err) {
        if (pos_ + 4 > text_.size()) {
            return fail_err("unexpected end of input in \\u escape", err);
        }
        cp = 0;
        for (int i = 0; i < 4; ++i) {
            char c = text_[pos_++];
            cp <<= 4;
            if (c >= '0' && c <= '9') {
                cp |= static_cast<uint32_t>(c - '0');
            } else if (c >= 'a' && c <= 'f') {
                cp |= static_cast<uint32_t>(c - 'a' + 10);
            } else if (c >= 'A' && c <= 'F') {
                cp |= static_cast<uint32_t>(c - 'A' + 10);
            } else {
                return fail_err("invalid hex digit in \\u escape", err);
            }
        }
        return true;
    }

    bool parse_string(std::string& out, Error& err) {
        // Caller guarantees text_[pos_] == '"'.
        ++pos_;
        out.clear();
        while (true) {
            if (pos_ >= text_.size()) {
                return fail_err("unterminated string: unexpected end of input", err);
            }
            unsigned char c = static_cast<unsigned char>(text_[pos_++]);
            if (c == '"') return true;
            if (c == '\\') {
                if (pos_ >= text_.size()) {
                    return fail_err("unterminated escape sequence", err);
                }
                char esc = text_[pos_++];
                switch (esc) {
                    case '"': out.push_back('"'); break;
                    case '\\': out.push_back('\\'); break;
                    case '/': out.push_back('/'); break;
                    case 'b': out.push_back('\b'); break;
                    case 'f': out.push_back('\f'); break;
                    case 'n': out.push_back('\n'); break;
                    case 'r': out.push_back('\r'); break;
                    case 't': out.push_back('\t'); break;
                    case 'u': {
                        uint32_t cp = 0;
                        if (!parse_hex4(cp, err)) return false;
                        if (cp >= 0xD800 && cp <= 0xDBFF) {
                            if (pos_ + 2 > text_.size() || text_[pos_] != '\\' ||
                                text_[pos_ + 1] != 'u') {
                                return fail_err("unpaired high surrogate in string", err);
                            }
                            pos_ += 2;
                            uint32_t low = 0;
                            if (!parse_hex4(low, err)) return false;
                            if (low < 0xDC00 || low > 0xDFFF) {
                                return fail_err("invalid low surrogate in string", err);
                            }
                            cp = 0x10000u + ((cp - 0xD800u) << 10) + (low - 0xDC00u);
                        } else if (cp >= 0xDC00 && cp <= 0xDFFF) {
                            return fail_err("unpaired low surrogate in string", err);
                        }
                        append_utf8(out, cp);
                        break;
                    }
                    default:
                        return fail_err("invalid escape sequence", err);
                }
            } else if (c < 0x20) {
                return fail_err("raw control character in string", err);
            } else {
                out.push_back(static_cast<char>(c));
            }
        }
    }

    bool parse_number(Json& out, Error& err) {
        size_t start = pos_;
        if (text_[pos_] == '-') {
            ++pos_;
            if (pos_ >= text_.size()) {
                return fail_err("unexpected end of input in number", err);
            }
        }
        if (text_[pos_] == '0') {
            ++pos_;
            if (pos_ < text_.size() && is_digit(text_[pos_])) {
                return fail_err("leading zeros are not allowed in numbers", err);
            }
        } else if (text_[pos_] >= '1' && text_[pos_] <= '9') {
            while (pos_ < text_.size() && is_digit(text_[pos_])) ++pos_;
        } else {
            return fail_err("invalid number", err);
        }
        bool is_real = false;
        if (pos_ < text_.size() && text_[pos_] == '.') {
            is_real = true;
            ++pos_;
            if (pos_ >= text_.size() || !is_digit(text_[pos_])) {
                return fail_err("expected digit after decimal point", err);
            }
            while (pos_ < text_.size() && is_digit(text_[pos_])) ++pos_;
        }
        if (pos_ < text_.size() && (text_[pos_] == 'e' || text_[pos_] == 'E')) {
            is_real = true;
            ++pos_;
            if (pos_ < text_.size() && (text_[pos_] == '+' || text_[pos_] == '-')) ++pos_;
            if (pos_ >= text_.size() || !is_digit(text_[pos_])) {
                return fail_err("expected digit in exponent", err);
            }
            while (pos_ < text_.size() && is_digit(text_[pos_])) ++pos_;
        }

        std::string token(text_.substr(start, pos_ - start));
        if (!is_real) {
            errno = 0;
            char* end = nullptr;
            long long v = std::strtoll(token.c_str(), &end, 10);
            if (errno == 0 && end == token.c_str() + token.size()) {
                out = Json(static_cast<int64_t>(v));
                return true;
            }
            // Integer literal outside int64 range: fall back to a double.
        }
        errno = 0;
        char* end = nullptr;
        double d = std::strtod(token.c_str(), &end);
        if (end != token.c_str() + token.size() || !std::isfinite(d)) {
            return fail_err("number is out of range", err);
        }
        out = Json(d);
        return true;
    }

    bool parse_array(Json& out, int depth, Error& err) {
        ++pos_;  // '['
        Json::Array arr;
        skip_ws();
        if (pos_ >= text_.size()) {
            return fail_err("unexpected end of input in array", err);
        }
        if (text_[pos_] == ']') {
            ++pos_;
            out = Json(std::move(arr));
            return true;
        }
        while (true) {
            skip_ws();
            Json v;
            if (!parse_value(v, depth + 1, err)) return false;
            arr.push_back(std::move(v));
            skip_ws();
            if (pos_ >= text_.size()) {
                return fail_err("unexpected end of input in array", err);
            }
            if (text_[pos_] == ',') {
                ++pos_;
                skip_ws();
                continue;
            }
            if (text_[pos_] == ']') {
                ++pos_;
                out = Json(std::move(arr));
                return true;
            }
            return fail_err("expected ',' or ']' in array", err);
        }
    }

    bool parse_object(Json& out, int depth, Error& err) {
        ++pos_;  // '{'
        Json::Object obj;
        skip_ws();
        if (pos_ >= text_.size()) {
            return fail_err("unexpected end of input in object", err);
        }
        if (text_[pos_] == '}') {
            ++pos_;
            out = Json(std::move(obj));
            return true;
        }
        while (true) {
            skip_ws();
            if (pos_ >= text_.size()) {
                return fail_err("unexpected end of input in object", err);
            }
            if (text_[pos_] != '"') {
                return fail_err("expected string key in object", err);
            }
            std::string key;
            if (!parse_string(key, err)) return false;
            skip_ws();
            if (pos_ >= text_.size() || text_[pos_] != ':') {
                return fail_err("expected ':' after object key", err);
            }
            ++pos_;
            skip_ws();
            Json v;
            if (!parse_value(v, depth + 1, err)) return false;
            if (!obj.emplace(std::move(key), std::move(v)).second) {
                return fail_err("duplicate object key", err);
            }
            skip_ws();
            if (pos_ >= text_.size()) {
                return fail_err("unexpected end of input in object", err);
            }
            if (text_[pos_] == ',') {
                ++pos_;
                continue;
            }
            if (text_[pos_] == '}') {
                ++pos_;
                out = Json(std::move(obj));
                return true;
            }
            return fail_err("expected ',' or '}' in object", err);
        }
    }

    std::string_view text_;
    size_t pos_ = 0;
};

void append_indent(std::string& out, int indent, int level) {
    if (indent > 0 && level > 0) {
        out.append(static_cast<size_t>(indent) * static_cast<size_t>(level), ' ');
    }
}

void dump_string(std::string& out, const std::string& s) {
    static const char* kHex = "0123456789abcdef";
    out.push_back('"');
    for (unsigned char c : s) {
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
                    out += "\\u00";
                    out.push_back(kHex[(c >> 4) & 0x0F]);
                    out.push_back(kHex[c & 0x0F]);
                } else {
                    out.push_back(static_cast<char>(c));
                }
        }
    }
    out.push_back('"');
}

std::string format_real(double value) {
    if (!std::isfinite(value)) return "null";
    char buf[64];
    for (int precision = 15; precision <= 17; ++precision) {
        std::snprintf(buf, sizeof(buf), "%.*g", precision, value);
        char* end = nullptr;
        double parsed = std::strtod(buf, &end);
        if (end && *end == '\0' && parsed == value) break;
    }
    std::string s(buf);
    if (s.find_first_of(".eE") == std::string::npos) s += ".0";
    return s;
}

void dump_value(const Json& v, bool pretty, int indent, int level, std::string& out) {
    switch (v.type()) {
        case Json::Type::Null:
            out += "null";
            break;
        case Json::Type::Bool:
            out += v.as_bool() ? "true" : "false";
            break;
        case Json::Type::Integer:
            out += std::to_string(v.as_int());
            break;
        case Json::Type::Real:
            out += format_real(v.as_double());
            break;
        case Json::Type::String:
            dump_string(out, v.as_string());
            break;
        case Json::Type::Array: {
            const auto& arr = v.as_array();
            if (arr.empty()) {
                out += "[]";
                break;
            }
            out.push_back('[');
            for (size_t i = 0; i < arr.size(); ++i) {
                if (i > 0) out.push_back(',');
                if (pretty) {
                    out.push_back('\n');
                    append_indent(out, indent, level + 1);
                }
                dump_value(arr[i], pretty, indent, level + 1, out);
            }
            if (pretty) {
                out.push_back('\n');
                append_indent(out, indent, level);
            }
            out.push_back(']');
            break;
        }
        case Json::Type::Object: {
            const auto& obj = v.as_object();
            if (obj.empty()) {
                out += "{}";
                break;
            }
            out.push_back('{');
            bool first = true;
            for (const auto& kv : obj) {
                if (!first) out.push_back(',');
                first = false;
                if (pretty) {
                    out.push_back('\n');
                    append_indent(out, indent, level + 1);
                }
                dump_string(out, kv.first);
                out.push_back(':');
                if (pretty) out.push_back(' ');
                dump_value(kv.second, pretty, indent, level + 1, out);
            }
            if (pretty) {
                out.push_back('\n');
                append_indent(out, indent, level);
            }
            out.push_back('}');
            break;
        }
    }
}

}  // namespace

Result<Json> parse_json(std::string_view text) {
    Parser parser(text);
    return parser.parse();
}

std::string dump_json(const Json& value, bool pretty, int indent) {
    std::string out;
    dump_value(value, pretty, indent, 0, out);
    return out;
}

}  // namespace save
}  // namespace dg
