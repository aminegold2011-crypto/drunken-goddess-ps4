#include "gameplay/data/json.h"

#include <cerrno>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <limits>
#include <utility>

namespace dg::gameplay::data {

JsonValue JsonValue::make_bool(bool value) {
    JsonValue out;
    out.type_ = Type::Bool;
    out.bool_ = value;
    return out;
}

JsonValue JsonValue::make_number(double value) {
    JsonValue out;
    out.type_ = Type::Number;
    out.number_ = value;
    return out;
}

JsonValue JsonValue::make_string(std::string value) {
    JsonValue out;
    out.type_ = Type::String;
    out.string_ = std::move(value);
    return out;
}

JsonValue JsonValue::make_array(Array value) {
    JsonValue out;
    out.type_ = Type::Array;
    out.array_ = std::move(value);
    return out;
}

JsonValue JsonValue::make_object(Object value) {
    JsonValue out;
    out.type_ = Type::Object;
    out.object_ = std::move(value);
    return out;
}

const JsonValue* JsonValue::find(std::string_view key) const {
    if (type_ != Type::Object) {
        return nullptr;
    }
    const auto it = object_.find(std::string(key));
    if (it == object_.end()) {
        return nullptr;
    }
    return &it->second;
}

bool JsonValue::as_int(int& out) const {
    if (type_ != Type::Number || !std::isfinite(number_)) {
        return false;
    }
    if (number_ < static_cast<double>(std::numeric_limits<int>::min()) ||
        number_ > static_cast<double>(std::numeric_limits<int>::max())) {
        return false;
    }
    const double truncated = std::trunc(number_);
    if (truncated != number_) {
        return false;
    }
    out = static_cast<int>(number_);
    return true;
}

namespace {

constexpr int kMaxDepth = 96;

class Parser {
public:
    explicit Parser(std::string_view text) : text_(text) {}

    bool parse(JsonValue& out, JsonParseError* error) {
        skip_ws();
        if (!parse_value(out, 0)) {
            if (error) {
                *error = error_;
            }
            return false;
        }
        skip_ws();
        if (pos_ != text_.size()) {
            fail("unexpected trailing characters after JSON value");
            if (error) {
                *error = error_;
            }
            return false;
        }
        return true;
    }

private:
    bool fail(const std::string& message) {
        if (error_.message.empty()) {
            error_.offset = pos_;
            error_.message = message;
        }
        return false;
    }

    void skip_ws() {
        while (pos_ < text_.size()) {
            const char c = text_[pos_];
            if (c == ' ' || c == '\t' || c == '\n' || c == '\r') {
                ++pos_;
            } else {
                break;
            }
        }
    }

    bool consume_literal(std::string_view literal) {
        if (text_.substr(pos_, literal.size()) != literal) {
            return fail("invalid literal");
        }
        pos_ += literal.size();
        return true;
    }

    bool parse_value(JsonValue& out, int depth) {
        if (depth > kMaxDepth) {
            return fail("maximum nesting depth exceeded");
        }
        skip_ws();
        if (pos_ >= text_.size()) {
            return fail("unexpected end of input");
        }
        const char c = text_[pos_];
        switch (c) {
        case 'n':
            if (!consume_literal("null")) {
                return false;
            }
            out = JsonValue();
            return true;
        case 't':
            if (!consume_literal("true")) {
                return false;
            }
            out = JsonValue::make_bool(true);
            return true;
        case 'f':
            if (!consume_literal("false")) {
                return false;
            }
            out = JsonValue::make_bool(false);
            return true;
        case '"': {
            std::string value;
            if (!parse_string(value)) {
                return false;
            }
            out = JsonValue::make_string(std::move(value));
            return true;
        }
        case '[':
            return parse_array(out, depth);
        case '{':
            return parse_object(out, depth);
        default:
            if (c == '-' || (c >= '0' && c <= '9')) {
                return parse_number(out);
            }
            return fail("unexpected character");
        }
    }

    static bool is_digit(char c) { return c >= '0' && c <= '9'; }

    static int hex_value(char c) {
        if (c >= '0' && c <= '9') {
            return c - '0';
        }
        if (c >= 'a' && c <= 'f') {
            return 10 + (c - 'a');
        }
        if (c >= 'A' && c <= 'F') {
            return 10 + (c - 'A');
        }
        return -1;
    }

    bool parse_hex4(std::uint32_t& out) {
        if (pos_ + 4 > text_.size()) {
            return fail("truncated \\u escape");
        }
        std::uint32_t value = 0;
        for (int i = 0; i < 4; ++i) {
            const int digit = hex_value(text_[pos_ + static_cast<std::size_t>(i)]);
            if (digit < 0) {
                return fail("invalid hex digit in \\u escape");
            }
            value = (value << 4) | static_cast<std::uint32_t>(digit);
        }
        pos_ += 4;
        out = value;
        return true;
    }

    static void append_utf8(std::string& out, std::uint32_t cp) {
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

    bool parse_string(std::string& out) {
        if (pos_ >= text_.size() || text_[pos_] != '"') {
            return fail("expected string");
        }
        ++pos_;
        out.clear();
        while (pos_ < text_.size()) {
            const unsigned char c = static_cast<unsigned char>(text_[pos_]);
            ++pos_;
            if (c == '"') {
                return true;
            }
            if (c < 0x20) {
                return fail("unescaped control character in string");
            }
            if (c != '\\') {
                out.push_back(static_cast<char>(c));
                continue;
            }
            if (pos_ >= text_.size()) {
                return fail("unterminated escape at end of input");
            }
            const char esc = text_[pos_++];
            switch (esc) {
            case '"':
                out.push_back('"');
                break;
            case '\\':
                out.push_back('\\');
                break;
            case '/':
                out.push_back('/');
                break;
            case 'b':
                out.push_back('\b');
                break;
            case 'f':
                out.push_back('\f');
                break;
            case 'n':
                out.push_back('\n');
                break;
            case 'r':
                out.push_back('\r');
                break;
            case 't':
                out.push_back('\t');
                break;
            case 'u': {
                std::uint32_t cp = 0;
                if (!parse_hex4(cp)) {
                    return false;
                }
                if (cp >= 0xD800 && cp <= 0xDBFF) {
                    if (pos_ + 2 > text_.size() || text_[pos_] != '\\' ||
                        text_[pos_ + 1] != 'u') {
                        return fail("high surrogate without low surrogate");
                    }
                    pos_ += 2;
                    std::uint32_t low = 0;
                    if (!parse_hex4(low)) {
                        return false;
                    }
                    if (low < 0xDC00 || low > 0xDFFF) {
                        return fail("invalid low surrogate");
                    }
                    cp = 0x10000 + ((cp - 0xD800) << 10) + (low - 0xDC00);
                } else if (cp >= 0xDC00 && cp <= 0xDFFF) {
                    return fail("unexpected low surrogate");
                }
                append_utf8(out, cp);
                break;
            }
            default:
                return fail("invalid escape sequence");
            }
        }
        return fail("unterminated string");
    }

    bool parse_number(JsonValue& out) {
        const std::size_t start = pos_;
        if (text_[pos_] == '-') {
            ++pos_;
        }
        if (pos_ >= text_.size()) {
            return fail("invalid number");
        }
        if (text_[pos_] == '0') {
            ++pos_;
            if (pos_ < text_.size() && is_digit(text_[pos_])) {
                return fail("leading zeros are not allowed");
            }
        } else if (text_[pos_] >= '1' && text_[pos_] <= '9') {
            while (pos_ < text_.size() && is_digit(text_[pos_])) {
                ++pos_;
            }
        } else {
            return fail("invalid number");
        }
        if (pos_ < text_.size() && text_[pos_] == '.') {
            ++pos_;
            if (pos_ >= text_.size() || !is_digit(text_[pos_])) {
                return fail("fraction requires at least one digit");
            }
            while (pos_ < text_.size() && is_digit(text_[pos_])) {
                ++pos_;
            }
        }
        if (pos_ < text_.size() && (text_[pos_] == 'e' || text_[pos_] == 'E')) {
            ++pos_;
            if (pos_ < text_.size() && (text_[pos_] == '+' || text_[pos_] == '-')) {
                ++pos_;
            }
            if (pos_ >= text_.size() || !is_digit(text_[pos_])) {
                return fail("exponent requires at least one digit");
            }
            while (pos_ < text_.size() && is_digit(text_[pos_])) {
                ++pos_;
            }
        }
        const std::string token(text_.substr(start, pos_ - start));
        errno = 0;
        char* end = nullptr;
        const double value = std::strtod(token.c_str(), &end);
        if (end == token.c_str() || *end != '\0' || !std::isfinite(value)) {
            return fail("number is out of range");
        }
        out = JsonValue::make_number(value);
        return true;
    }

    bool parse_array(JsonValue& out, int depth) {
        ++pos_; // '['
        JsonValue::Array items;
        skip_ws();
        if (pos_ < text_.size() && text_[pos_] == ']') {
            ++pos_;
            out = JsonValue::make_array(std::move(items));
            return true;
        }
        for (;;) {
            JsonValue item;
            if (!parse_value(item, depth + 1)) {
                return false;
            }
            items.push_back(std::move(item));
            skip_ws();
            if (pos_ >= text_.size()) {
                return fail("unterminated array");
            }
            if (text_[pos_] == ',') {
                ++pos_;
                continue;
            }
            if (text_[pos_] == ']') {
                ++pos_;
                out = JsonValue::make_array(std::move(items));
                return true;
            }
            return fail("expected ',' or ']' in array");
        }
    }

    bool parse_object(JsonValue& out, int depth) {
        ++pos_; // '{'
        JsonValue::Object object;
        skip_ws();
        if (pos_ < text_.size() && text_[pos_] == '}') {
            ++pos_;
            out = JsonValue::make_object(std::move(object));
            return true;
        }
        for (;;) {
            skip_ws();
            if (pos_ >= text_.size() || text_[pos_] != '"') {
                return fail("expected string key in object");
            }
            const std::size_t key_offset = pos_;
            std::string key;
            if (!parse_string(key)) {
                return false;
            }
            skip_ws();
            if (pos_ >= text_.size() || text_[pos_] != ':') {
                return fail("expected ':' after object key");
            }
            ++pos_;
            JsonValue value;
            if (!parse_value(value, depth + 1)) {
                return false;
            }
            if (!object.emplace(std::move(key), std::move(value)).second) {
                pos_ = key_offset;
                return fail("duplicate object key");
            }
            skip_ws();
            if (pos_ >= text_.size()) {
                return fail("unterminated object");
            }
            if (text_[pos_] == ',') {
                ++pos_;
                continue;
            }
            if (text_[pos_] == '}') {
                ++pos_;
                out = JsonValue::make_object(std::move(object));
                return true;
            }
            return fail("expected ',' or '}' in object");
        }
    }

    std::string_view text_;
    std::size_t pos_ = 0;
    JsonParseError error_;
};

} // namespace

bool parse_json(std::string_view text, JsonValue& out, JsonParseError* error) {
    Parser parser(text);
    return parser.parse(out, error);
}

bool read_text_file(const std::string& path, std::string& out, std::string* error) {
    std::ifstream stream(path, std::ios::binary);
    if (!stream) {
        if (error) {
            *error = "unable to open file: " + path;
        }
        return false;
    }
    std::string data((std::istreambuf_iterator<char>(stream)),
                     std::istreambuf_iterator<char>());
    if (stream.bad()) {
        if (error) {
            *error = "failed while reading file: " + path;
        }
        return false;
    }
    out = std::move(data);
    return true;
}

} // namespace dg::gameplay::data
