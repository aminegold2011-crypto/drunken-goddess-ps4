#include "src/text/json_lite.h"

#include <cmath>
#include <cstdint>
#include <unordered_set>

#include "src/text/utf8.h"

namespace dg::text {

const JsonValue* JsonValue::find(std::string_view key) const {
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

namespace {

std::string format_json_error(const std::string& message, size_t line,
                              size_t column, const std::string& source_name) {
  std::string out;
  if (!source_name.empty()) {
    out += source_name;
    out += ':';
  }
  out += std::to_string(line);
  out += ':';
  out += std::to_string(column);
  out += ": ";
  out += message;
  return out;
}

}  // namespace

JsonParseError::JsonParseError(const std::string& message, size_t line,
                               size_t column, size_t offset,
                               const std::string& source_name)
    : std::runtime_error(
          format_json_error(message, line, column, source_name)),
      line_(line),
      column_(column),
      offset_(offset),
      source_name_(source_name) {}

namespace {

class JsonParser {
 public:
  JsonParser(std::string_view text, const std::string& source_name)
      : text_(text), source_name_(source_name) {
    // Tolerate a UTF-8 BOM at the very start of a table file.
    if (text_.size() >= 3 && static_cast<unsigned char>(text_[0]) == 0xEF &&
        static_cast<unsigned char>(text_[1]) == 0xBB &&
        static_cast<unsigned char>(text_[2]) == 0xBF) {
      pos_ = 3;
    }
  }

  JsonValue parse_document() {
    skip_whitespace();
    if (pos_ >= text_.size()) {
      fail("empty JSON document");
    }
    JsonValue value = parse_value(0);
    skip_whitespace();
    if (pos_ != text_.size()) {
      fail("unexpected trailing characters after JSON value");
    }
    return value;
  }

 private:
  [[noreturn]] void fail(const std::string& message) const {
    throw JsonParseError(message, line_, column_, pos_, source_name_);
  }

  char peek() const { return pos_ < text_.size() ? text_[pos_] : '\0'; }

  char advance_byte() {
    char c = text_[pos_++];
    if (c == '\n') {
      ++line_;
      column_ = 1;
    } else {
      ++column_;
    }
    return c;
  }

  void skip_whitespace() {
    while (pos_ < text_.size()) {
      char c = text_[pos_];
      if (c == ' ' || c == '\t' || c == '\n' || c == '\r') {
        advance_byte();
      } else {
        break;
      }
    }
  }

  JsonValue parse_value(int depth) {
    if (depth > 128) {
      fail("JSON nesting too deep");
    }
    if (pos_ >= text_.size()) {
      fail("unexpected end of JSON input");
    }
    JsonValue value;
    value.offset = pos_;
    char c = peek();
    switch (c) {
      case '{':
        value = parse_object(depth);
        break;
      case '[':
        value = parse_array(depth);
        break;
      case '"':
        value.type = JsonType::String;
        value.string_value = parse_string();
        break;
      case 't':
        parse_literal("true");
        value.type = JsonType::Bool;
        value.bool_value = true;
        break;
      case 'f':
        parse_literal("false");
        value.type = JsonType::Bool;
        value.bool_value = false;
        break;
      case 'n':
        parse_literal("null");
        value.type = JsonType::Null;
        break;
      default:
        if (c == '-' || (c >= '0' && c <= '9')) {
          value.type = JsonType::Number;
          value.number_value = parse_number();
        } else {
          fail(std::string("unexpected character '") + c + "'");
        }
        break;
    }
    return value;
  }

  JsonValue parse_object(int depth) {
    JsonValue object;
    object.type = JsonType::Object;
    object.offset = pos_;
    advance_byte();  // '{'
    skip_whitespace();
    if (peek() == '}') {
      advance_byte();
      return object;
    }
    std::unordered_set<std::string> seen_keys;
    while (true) {
      skip_whitespace();
      if (peek() != '"') {
        fail("expected string key in JSON object");
      }
      const size_t key_offset = pos_;
      std::string key = parse_string();
      if (!seen_keys.insert(key).second) {
        throw JsonParseError("duplicate JSON object key \"" + key + "\"", line_,
                             column_, key_offset, source_name_);
      }
      skip_whitespace();
      if (peek() != ':') {
        fail("expected ':' after JSON object key");
      }
      advance_byte();
      skip_whitespace();
      JsonValue member = parse_value(depth + 1);
      object.object_items.emplace_back(std::move(key), std::move(member));
      skip_whitespace();
      if (peek() == ',') {
        advance_byte();
        skip_whitespace();
        if (peek() == '}') {
          fail("trailing comma in JSON object");
        }
        continue;
      }
      if (peek() == '}') {
        advance_byte();
        break;
      }
      fail("expected ',' or '}' in JSON object");
    }
    return object;
  }

  JsonValue parse_array(int depth) {
    JsonValue array;
    array.type = JsonType::Array;
    array.offset = pos_;
    advance_byte();  // '['
    skip_whitespace();
    if (peek() == ']') {
      advance_byte();
      return array;
    }
    while (true) {
      skip_whitespace();
      array.array_items.push_back(parse_value(depth + 1));
      skip_whitespace();
      if (peek() == ',') {
        advance_byte();
        skip_whitespace();
        if (peek() == ']') {
          fail("trailing comma in JSON array");
        }
        continue;
      }
      if (peek() == ']') {
        advance_byte();
        break;
      }
      fail("expected ',' or ']' in JSON array");
    }
    return array;
  }

  uint32_t parse_hex4() {
    uint32_t value = 0;
    for (int i = 0; i < 4; ++i) {
      if (pos_ >= text_.size()) {
        fail("unexpected end of input in \\u escape");
      }
      char c = advance_byte();
      value <<= 4;
      if (c >= '0' && c <= '9') {
        value |= static_cast<uint32_t>(c - '0');
      } else if (c >= 'a' && c <= 'f') {
        value |= static_cast<uint32_t>(c - 'a' + 10);
      } else if (c >= 'A' && c <= 'F') {
        value |= static_cast<uint32_t>(c - 'A' + 10);
      } else {
        fail("invalid hex digit in \\u escape");
      }
    }
    return value;
  }

  std::string parse_string() {
    advance_byte();  // opening quote
    std::string out;
    while (true) {
      if (pos_ >= text_.size()) {
        fail("unterminated JSON string");
      }
      const unsigned char b = static_cast<unsigned char>(text_[pos_]);
      if (b == '"') {
        advance_byte();
        return out;
      }
      if (b == '\\') {
        advance_byte();
        if (pos_ >= text_.size()) {
          fail("unterminated escape sequence in JSON string");
        }
        const char esc = advance_byte();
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
            uint32_t unit = parse_hex4();
            char32_t cp = 0;
            if (unit >= 0xD800u && unit <= 0xDBFFu) {
              if (pos_ + 1 >= text_.size() || text_[pos_] != '\\' ||
                  text_[pos_ + 1] != 'u') {
                fail("high surrogate not followed by low surrogate");
              }
              advance_byte();
              advance_byte();
              uint32_t low = parse_hex4();
              if (low < 0xDC00u || low > 0xDFFFu) {
                fail("invalid low surrogate in \\u escape");
              }
              cp = 0x10000u + ((unit - 0xD800u) << 10) + (low - 0xDC00u);
            } else if (unit >= 0xDC00u && unit <= 0xDFFFu) {
              fail("unpaired low surrogate in \\u escape");
            } else {
              cp = static_cast<char32_t>(unit);
            }
            utf8_append(out, cp);
            break;
          }
          default:
            fail("invalid escape sequence in JSON string");
        }
        continue;
      }
      if (b < 0x20u) {
        fail("unescaped control character in JSON string");
      }
      if (b < 0x80u) {
        out.push_back(static_cast<char>(b));
        advance_byte();
        continue;
      }
      // Validate and copy a raw multi-byte UTF-8 sequence.
      size_t next = pos_;
      char32_t cp = 0;
      if (!utf8_next(text_, next, cp)) {
        fail("invalid UTF-8 sequence in JSON string");
      }
      const size_t len = next - pos_;
      out.append(text_.data() + pos_, len);
      pos_ = next;
      column_ += len;
    }
  }

  void parse_literal(std::string_view literal) {
    if (text_.substr(pos_, literal.size()) != literal) {
      fail("invalid JSON literal");
    }
    for (size_t i = 0; i < literal.size(); ++i) {
      advance_byte();
    }
  }

  double parse_number() {
    const size_t start = pos_;
    bool negative = false;
    if (peek() == '-') {
      negative = true;
      advance_byte();
    }
    if (pos_ >= text_.size()) {
      fail("invalid JSON number");
    }
    double value = 0.0;
    if (peek() == '0') {
      advance_byte();
      if (peek() >= '0' && peek() <= '9') {
        fail("leading zeros are not allowed in JSON numbers");
      }
    } else if (peek() >= '1' && peek() <= '9') {
      while (peek() >= '0' && peek() <= '9') {
        value = value * 10.0 + static_cast<double>(advance_byte() - '0');
      }
    } else {
      fail("invalid JSON number");
    }
    if (peek() == '.') {
      advance_byte();
      if (!(peek() >= '0' && peek() <= '9')) {
        fail("expected digits after decimal point in JSON number");
      }
      double scale = 0.1;
      while (peek() >= '0' && peek() <= '9') {
        value += static_cast<double>(advance_byte() - '0') * scale;
        scale *= 0.1;
      }
    }
    if (peek() == 'e' || peek() == 'E') {
      advance_byte();
      bool exp_negative = false;
      if (peek() == '+' || peek() == '-') {
        exp_negative = peek() == '-';
        advance_byte();
      }
      if (!(peek() >= '0' && peek() <= '9')) {
        fail("expected digits in JSON number exponent");
      }
      int exponent = 0;
      while (peek() >= '0' && peek() <= '9') {
        int digit = advance_byte() - '0';
        if (exponent < 100000) {
          exponent = exponent * 10 + digit;
        }
      }
      value *= std::pow(10.0, exp_negative ? -exponent : exponent);
    }
    if (negative) {
      value = -value;
    }
    if (pos_ == start || !std::isfinite(value)) {
      fail("invalid JSON number");
    }
    return value;
  }

  std::string_view text_;
  std::string source_name_;
  size_t pos_ = 0;
  size_t line_ = 1;
  size_t column_ = 1;
};

}  // namespace

JsonValue parse_json(std::string_view text, const std::string& source_name) {
  JsonParser parser(text, source_name);
  return parser.parse_document();
}

std::string json_quote(std::string_view text) {
  static const char* kHex = "0123456789abcdef";
  std::string out;
  out.reserve(text.size() + 2);
  out.push_back('"');
  for (unsigned char c : text) {
    switch (c) {
      case '"':
        out += "\\\"";
        break;
      case '\\':
        out += "\\\\";
        break;
      case '\b':
        out += "\\b";
        break;
      case '\f':
        out += "\\f";
        break;
      case '\n':
        out += "\\n";
        break;
      case '\r':
        out += "\\r";
        break;
      case '\t':
        out += "\\t";
        break;
      default:
        if (c < 0x20u) {
          out += "\\u00";
          out.push_back(kHex[(c >> 4) & 0x0Fu]);
          out.push_back(kHex[c & 0x0Fu]);
        } else {
          out.push_back(static_cast<char>(c));
        }
        break;
    }
  }
  out.push_back('"');
  return out;
}

}  // namespace dg::text
