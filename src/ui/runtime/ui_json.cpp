#include "ui/runtime/ui_json.h"

#include <cerrno>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <sstream>

namespace dg::ui {

const JsonValue* JsonValue::find(const std::string& key) const
{
    if (type != JsonType::Object) {
        return nullptr;
    }
    for (const auto& item : object_items) {
        if (item.first == key) {
            return &item.second;
        }
    }
    return nullptr;
}

const JsonValue* JsonValue::find_any(std::initializer_list<const char*> keys) const
{
    for (const char* key : keys) {
        if (const JsonValue* value = find(key)) {
            return value;
        }
    }
    return nullptr;
}

std::string JsonValue::get_string(const std::string& key, const std::string& def) const
{
    const JsonValue* v = find(key);
    return (v && v->is_string()) ? v->string_value : def;
}

double JsonValue::get_number(const std::string& key, double def) const
{
    const JsonValue* v = find(key);
    return (v && v->is_number()) ? v->number_value : def;
}

int JsonValue::get_int(const std::string& key, int def) const
{
    const JsonValue* v = find(key);
    if (!v || !v->is_number()) {
        return def;
    }
    return static_cast<int>(std::llround(v->number_value));
}

bool JsonValue::get_bool(const std::string& key, bool def) const
{
    const JsonValue* v = find(key);
    return (v && v->is_bool()) ? v->bool_value : def;
}

namespace {

constexpr int kMaxJsonDepth = 200;

void append_utf8(std::string& out, uint32_t cp)
{
    if (cp <= 0x7Fu) {
        out.push_back(static_cast<char>(cp));
    } else if (cp <= 0x7FFu) {
        out.push_back(static_cast<char>(0xC0u | (cp >> 6)));
        out.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
    } else if (cp <= 0xFFFFu) {
        out.push_back(static_cast<char>(0xE0u | (cp >> 12)));
        out.push_back(static_cast<char>(0x80u | ((cp >> 6) & 0x3Fu)));
        out.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
    } else {
        out.push_back(static_cast<char>(0xF0u | (cp >> 18)));
        out.push_back(static_cast<char>(0x80u | ((cp >> 12) & 0x3Fu)));
        out.push_back(static_cast<char>(0x80u | ((cp >> 6) & 0x3Fu)));
        out.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
    }
}

class Parser {
public:
    explicit Parser(const std::string& text) : s_(text) {}

    bool parse(JsonValue* out, std::string* error)
    {
        // Skip an optional UTF-8 BOM.
        if (s_.size() >= 3 && static_cast<unsigned char>(s_[0]) == 0xEF &&
            static_cast<unsigned char>(s_[1]) == 0xBB &&
            static_cast<unsigned char>(s_[2]) == 0xBF) {
            pos_ = 3;
        }
        skip_ws();
        if (!parse_value(out, 0)) {
            if (error) {
                *error = format_error();
            }
            return false;
        }
        skip_ws();
        if (pos_ != s_.size()) {
            fail("trailing characters after JSON document");
            if (error) {
                *error = format_error();
            }
            return false;
        }
        return true;
    }

private:
    bool fail(const std::string& message)
    {
        if (error_.empty()) {
            error_ = message;
            error_pos_ = pos_;
        }
        return false;
    }

    std::string format_error() const
    {
        return "offset " + std::to_string(error_pos_) + ": " + error_;
    }

    void skip_ws()
    {
        while (pos_ < s_.size()) {
            const char c = s_[pos_];
            if (c == ' ' || c == '\t' || c == '\r' || c == '\n') {
                ++pos_;
            } else {
                break;
            }
        }
    }

    bool consume(char c)
    {
        if (pos_ < s_.size() && s_[pos_] == c) {
            ++pos_;
            return true;
        }
        return false;
    }

    bool parse_value(JsonValue* out, int depth)
    {
        if (depth > kMaxJsonDepth) {
            return fail("JSON nesting too deep");
        }
        if (pos_ >= s_.size()) {
            return fail("unexpected end of input");
        }
        const char c = s_[pos_];
        if (c == '{') {
            return parse_object(out, depth);
        }
        if (c == '[') {
            return parse_array(out, depth);
        }
        if (c == '"') {
            out->type = JsonType::String;
            return parse_string(&out->string_value);
        }
        if (c == 't') {
            return parse_literal("true", out, JsonType::Bool, true);
        }
        if (c == 'f') {
            return parse_literal("false", out, JsonType::Bool, false);
        }
        if (c == 'n') {
            return parse_literal("null", out, JsonType::Null, false);
        }
        if (c == '-' || (c >= '0' && c <= '9')) {
            return parse_number(out);
        }
        return fail("unexpected character");
    }

    bool parse_literal(const char* lit, JsonValue* out, JsonType type, bool bool_value)
    {
        std::size_t i = 0;
        while (lit[i] != '\0') {
            if (pos_ + i >= s_.size() || s_[pos_ + i] != lit[i]) {
                return fail(std::string("invalid literal, expected ") + lit);
            }
            ++i;
        }
        pos_ += i;
        out->type = type;
        out->bool_value = bool_value;
        return true;
    }

    bool parse_number(JsonValue* out)
    {
        const std::size_t start = pos_;
        if (consume('-')) {
        }
        if (pos_ >= s_.size()) {
            return fail("invalid number");
        }
        if (s_[pos_] == '0') {
            ++pos_;
        } else if (s_[pos_] >= '1' && s_[pos_] <= '9') {
            while (pos_ < s_.size() && s_[pos_] >= '0' && s_[pos_] <= '9') {
                ++pos_;
            }
        } else {
            return fail("invalid number");
        }
        if (pos_ < s_.size() && s_[pos_] == '.') {
            ++pos_;
            if (pos_ >= s_.size() || s_[pos_] < '0' || s_[pos_] > '9') {
                return fail("invalid number fraction");
            }
            while (pos_ < s_.size() && s_[pos_] >= '0' && s_[pos_] <= '9') {
                ++pos_;
            }
        }
        if (pos_ < s_.size() && (s_[pos_] == 'e' || s_[pos_] == 'E')) {
            ++pos_;
            if (pos_ < s_.size() && (s_[pos_] == '+' || s_[pos_] == '-')) {
                ++pos_;
            }
            if (pos_ >= s_.size() || s_[pos_] < '0' || s_[pos_] > '9') {
                return fail("invalid number exponent");
            }
            while (pos_ < s_.size() && s_[pos_] >= '0' && s_[pos_] <= '9') {
                ++pos_;
            }
        }
        const std::string token = s_.substr(start, pos_ - start);
        errno = 0;
        char* end = nullptr;
        const double value = std::strtod(token.c_str(), &end);
        if (end == token.c_str() || errno == ERANGE || !std::isfinite(value)) {
            return fail("number out of range");
        }
        out->type = JsonType::Number;
        out->number_value = value;
        return true;
    }

    bool parse_hex4(uint32_t* out)
    {
        if (pos_ + 4 > s_.size()) {
            return fail("truncated \\u escape");
        }
        uint32_t v = 0;
        for (int i = 0; i < 4; ++i) {
            const char c = s_[pos_++];
            v <<= 4;
            if (c >= '0' && c <= '9') {
                v |= static_cast<uint32_t>(c - '0');
            } else if (c >= 'a' && c <= 'f') {
                v |= static_cast<uint32_t>(c - 'a' + 10);
            } else if (c >= 'A' && c <= 'F') {
                v |= static_cast<uint32_t>(c - 'A' + 10);
            } else {
                return fail("invalid hex digit in \\u escape");
            }
        }
        *out = v;
        return true;
    }

    bool parse_string(std::string* out)
    {
        if (!consume('"')) {
            return fail("expected string");
        }
        out->clear();
        while (pos_ < s_.size()) {
            const unsigned char c = static_cast<unsigned char>(s_[pos_++]);
            if (c == '"') {
                return true;
            }
            if (c < 0x20u) {
                return fail("control character in string");
            }
            if (c != '\\') {
                out->push_back(static_cast<char>(c));
                continue;
            }
            if (pos_ >= s_.size()) {
                return fail("truncated escape");
            }
            const char esc = s_[pos_++];
            switch (esc) {
            case '"': out->push_back('"'); break;
            case '\\': out->push_back('\\'); break;
            case '/': out->push_back('/'); break;
            case 'b': out->push_back('\b'); break;
            case 'f': out->push_back('\f'); break;
            case 'n': out->push_back('\n'); break;
            case 'r': out->push_back('\r'); break;
            case 't': out->push_back('\t'); break;
            case 'u': {
                uint32_t cp = 0;
                if (!parse_hex4(&cp)) {
                    return false;
                }
                if (cp >= 0xD800u && cp <= 0xDBFFu) {
                    if (pos_ + 2 <= s_.size() && s_[pos_] == '\\' && s_[pos_ + 1] == 'u') {
                        pos_ += 2;
                        uint32_t low = 0;
                        if (!parse_hex4(&low)) {
                            return false;
                        }
                        if (low < 0xDC00u || low > 0xDFFFu) {
                            return fail("invalid low surrogate");
                        }
                        cp = 0x10000u + ((cp - 0xD800u) << 10) + (low - 0xDC00u);
                    } else {
                        return fail("unpaired high surrogate");
                    }
                } else if (cp >= 0xDC00u && cp <= 0xDFFFu) {
                    return fail("unpaired low surrogate");
                }
                append_utf8(*out, cp);
                break;
            }
            default:
                return fail("invalid escape character");
            }
        }
        return fail("unterminated string");
    }

    bool parse_array(JsonValue* out, int depth)
    {
        consume('[');
        out->type = JsonType::Array;
        skip_ws();
        if (consume(']')) {
            return true;
        }
        while (true) {
            JsonValue item;
            skip_ws();
            if (!parse_value(&item, depth + 1)) {
                return false;
            }
            out->array_items.push_back(std::move(item));
            skip_ws();
            if (consume(',')) {
                continue;
            }
            if (consume(']')) {
                return true;
            }
            return fail("expected ',' or ']' in array");
        }
    }

    bool parse_object(JsonValue* out, int depth)
    {
        consume('{');
        out->type = JsonType::Object;
        skip_ws();
        if (consume('}')) {
            return true;
        }
        while (true) {
            skip_ws();
            std::string key;
            if (pos_ >= s_.size() || s_[pos_] != '"') {
                return fail("expected object key string");
            }
            if (!parse_string(&key)) {
                return false;
            }
            skip_ws();
            if (!consume(':')) {
                return fail("expected ':' after object key");
            }
            skip_ws();
            JsonValue value;
            if (!parse_value(&value, depth + 1)) {
                return false;
            }
            out->object_items.emplace_back(std::move(key), std::move(value));
            skip_ws();
            if (consume(',')) {
                continue;
            }
            if (consume('}')) {
                return true;
            }
            return fail("expected ',' or '}' in object");
        }
    }

    const std::string& s_;
    std::size_t pos_ = 0;
    std::string error_;
    std::size_t error_pos_ = 0;
};

}  // namespace

bool parse_json(const std::string& text, JsonValue* out, std::string* error)
{
    if (!out) {
        if (error) {
            *error = "null output";
        }
        return false;
    }
    *out = JsonValue();
    Parser parser(text);
    return parser.parse(out, error);
}

bool load_json_file(const std::string& path, JsonValue* out, std::string* error)
{
    std::ifstream in(path, std::ios::binary);
    if (!in) {
        if (error) {
            *error = "cannot open file: " + path;
        }
        return false;
    }
    std::ostringstream ss;
    ss << in.rdbuf();
    if (!in.good() && !in.eof()) {
        if (error) {
            *error = "cannot read file: " + path;
        }
        return false;
    }
    std::string parse_error;
    if (!parse_json(ss.str(), out, &parse_error)) {
        if (error) {
            *error = path + ": " + parse_error;
        }
        return false;
    }
    return true;
}

}  // namespace dg::ui
