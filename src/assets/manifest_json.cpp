// manifest_json.cpp - Strict JSON parser for dg.asset-manifest/1 documents.
#include "manifest_json.h"

#include <cerrno>
#include <cmath>
#include <cstdlib>
#include <limits>
#include <utility>

namespace dg::assets::detail {
namespace {

constexpr int kMaxDepth = 64;

class Parser {
 public:
  explicit Parser(std::string_view text) : text_(text) {}

  JsonParseResult run() {
    JsonParseResult result;
    skip_ws();
    if (!parse_value(result.value, 0)) {
      result.ok = false;
      result.error = error_.empty() ? "invalid JSON" : error_;
      return result;
    }
    skip_ws();
    if (pos_ != text_.size()) {
      fail("trailing data after JSON value");
      result.ok = false;
      result.error = error_;
      return result;
    }
    result.ok = true;
    return result;
  }

 private:
  void fail(const std::string& message) {
    if (!error_.empty()) return;
    error_ = message + " at byte offset " + std::to_string(pos_);
  }

  bool eof() const noexcept { return pos_ >= text_.size(); }
  char peek() const noexcept { return text_[pos_]; }

  void skip_ws() {
    while (!eof()) {
      const char c = peek();
      if (c == ' ' || c == '\t' || c == '\n' || c == '\r') {
        ++pos_;
      } else {
        break;
      }
    }
  }

  bool consume_literal(std::string_view literal) {
    if (text_.substr(pos_, literal.size()) != literal) return false;
    pos_ += literal.size();
    return true;
  }

  bool parse_value(JsonValue& out, int depth) {
    if (depth > kMaxDepth) {
      fail("JSON nesting deeper than 64 levels");
      return false;
    }
    if (eof()) {
      fail("unexpected end of input");
      return false;
    }
    const char c = peek();
    switch (c) {
      case 'n':
        if (!consume_literal("null")) {
          fail("invalid literal");
          return false;
        }
        out.kind = JsonValue::Kind::Null;
        return true;
      case 't':
        if (!consume_literal("true")) {
          fail("invalid literal");
          return false;
        }
        out.kind = JsonValue::Kind::Bool;
        out.bool_value = true;
        return true;
      case 'f':
        if (!consume_literal("false")) {
          fail("invalid literal");
          return false;
        }
        out.kind = JsonValue::Kind::Bool;
        out.bool_value = false;
        return true;
      case '"':
        out.kind = JsonValue::Kind::String;
        return parse_string(out.string_value);
      case '[':
        return parse_array(out, depth);
      case '{':
        return parse_object(out, depth);
      default:
        if (c == '-' || (c >= '0' && c <= '9')) return parse_number(out);
        fail("unexpected character");
        return false;
    }
  }

  bool parse_hex4(uint32_t& out) {
    if (pos_ + 4 > text_.size()) {
      fail("truncated unicode escape");
      return false;
    }
    uint32_t value = 0;
    for (int i = 0; i < 4; ++i) {
      const char c = text_[pos_ + static_cast<size_t>(i)];
      value <<= 4;
      if (c >= '0' && c <= '9') {
        value |= static_cast<uint32_t>(c - '0');
      } else if (c >= 'a' && c <= 'f') {
        value |= static_cast<uint32_t>(c - 'a' + 10);
      } else if (c >= 'A' && c <= 'F') {
        value |= static_cast<uint32_t>(c - 'A' + 10);
      } else {
        fail("invalid unicode escape");
        return false;
      }
    }
    pos_ += 4;
    out = value;
    return true;
  }

  static void append_utf8(std::string& out, uint32_t cp) {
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

  bool parse_string(std::string& out) {
    if (eof() || peek() != '"') {
      fail("expected string");
      return false;
    }
    ++pos_;
    out.clear();
    while (!eof()) {
      const unsigned char c = static_cast<unsigned char>(text_[pos_]);
      if (c == '"') {
        ++pos_;
        return true;
      }
      if (c < 0x20u) {
        fail("raw control character in string");
        return false;
      }
      if (c == '\\') {
        ++pos_;
        if (eof()) {
          fail("unterminated escape sequence");
          return false;
        }
        const char esc = peek();
        ++pos_;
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
            if (!parse_hex4(cp)) return false;
            if (cp >= 0xD800u && cp <= 0xDBFFu) {
              if (pos_ + 2 > text_.size() || text_[pos_] != '\\' ||
                  text_[pos_ + 1] != 'u') {
                fail("lone high surrogate in string");
                return false;
              }
              pos_ += 2;
              uint32_t low = 0;
              if (!parse_hex4(low)) return false;
              if (low < 0xDC00u || low > 0xDFFFu) {
                fail("invalid low surrogate in string");
                return false;
              }
              cp = 0x10000u + ((cp - 0xD800u) << 10) + (low - 0xDC00u);
            } else if (cp >= 0xDC00u && cp <= 0xDFFFu) {
              fail("lone low surrogate in string");
              return false;
            }
            append_utf8(out, cp);
            break;
          }
          default:
            fail("invalid escape sequence in string");
            return false;
        }
        continue;
      }
      out.push_back(static_cast<char>(c));
      ++pos_;
    }
    fail("unterminated string");
    return false;
  }

  bool parse_number(JsonValue& out) {
    const size_t start = pos_;
    if (!eof() && peek() == '-') ++pos_;
    if (eof()) {
      fail("truncated number");
      return false;
    }
    if (peek() == '0') {
      ++pos_;
      if (!eof() && peek() >= '0' && peek() <= '9') {
        fail("leading zero in number");
        return false;
      }
    } else if (peek() >= '1' && peek() <= '9') {
      while (!eof() && peek() >= '0' && peek() <= '9') ++pos_;
    } else {
      fail("invalid number");
      return false;
    }

    bool is_real = false;
    if (!eof() && peek() == '.') {
      is_real = true;
      ++pos_;
      if (eof() || peek() < '0' || peek() > '9') {
        fail("invalid fraction in number");
        return false;
      }
      while (!eof() && peek() >= '0' && peek() <= '9') ++pos_;
    }
    if (!eof() && (peek() == 'e' || peek() == 'E')) {
      is_real = true;
      ++pos_;
      if (!eof() && (peek() == '+' || peek() == '-')) ++pos_;
      if (eof() || peek() < '0' || peek() > '9') {
        fail("invalid exponent in number");
        return false;
      }
      while (!eof() && peek() >= '0' && peek() <= '9') ++pos_;
    }

    const std::string token(text_.substr(start, pos_ - start));
    if (!is_real) {
      uint64_t magnitude = 0;
      bool negative = false;
      size_t i = 0;
      if (token[0] == '-') {
        negative = true;
        i = 1;
      }
      const uint64_t limit =
          negative ? (static_cast<uint64_t>(std::numeric_limits<int64_t>::max()) + 1u)
                   : static_cast<uint64_t>(std::numeric_limits<int64_t>::max());
      for (; i < token.size(); ++i) {
        const uint64_t digit = static_cast<uint64_t>(token[i] - '0');
        if (magnitude > (limit - digit) / 10u) {
          fail("integer out of range");
          return false;
        }
        magnitude = magnitude * 10u + digit;
      }
      out.kind = JsonValue::Kind::Integer;
      if (negative) {
        if (magnitude ==
            static_cast<uint64_t>(std::numeric_limits<int64_t>::max()) + 1u) {
          out.int_value = std::numeric_limits<int64_t>::min();
        } else {
          out.int_value = -static_cast<int64_t>(magnitude);
        }
      } else {
        out.int_value = static_cast<int64_t>(magnitude);
      }
      return true;
    }

    errno = 0;
    char* end = nullptr;
    const double value = std::strtod(token.c_str(), &end);
    if (end == nullptr ||
        static_cast<size_t>(end - token.c_str()) != token.size() ||
        errno == ERANGE || !std::isfinite(value)) {
      fail("invalid floating point number");
      return false;
    }
    out.kind = JsonValue::Kind::Real;
    out.real_value = value;
    return true;
  }

  bool parse_array(JsonValue& out, int depth) {
    ++pos_;  // '['
    out.kind = JsonValue::Kind::Array;
    out.array_value.clear();
    skip_ws();
    if (!eof() && peek() == ']') {
      ++pos_;
      return true;
    }
    for (;;) {
      skip_ws();
      JsonValue item;
      if (!parse_value(item, depth + 1)) return false;
      out.array_value.push_back(std::move(item));
      skip_ws();
      if (eof()) {
        fail("unterminated array");
        return false;
      }
      if (peek() == ',') {
        ++pos_;
        continue;
      }
      if (peek() == ']') {
        ++pos_;
        return true;
      }
      fail("expected ',' or ']' in array");
      return false;
    }
  }

  bool parse_object(JsonValue& out, int depth) {
    ++pos_;  // '{'
    out.kind = JsonValue::Kind::Object;
    out.object_value.clear();
    skip_ws();
    if (!eof() && peek() == '}') {
      ++pos_;
      return true;
    }
    for (;;) {
      skip_ws();
      std::string key;
      if (!parse_string(key)) return false;
      skip_ws();
      if (eof() || peek() != ':') {
        fail("expected ':' after object key");
        return false;
      }
      ++pos_;
      skip_ws();
      JsonValue value;
      if (!parse_value(value, depth + 1)) return false;
      if (out.object_value.find(key) != out.object_value.end()) {
        fail("duplicate object key '" + key + "'");
        return false;
      }
      out.object_value.emplace(std::move(key), std::move(value));
      skip_ws();
      if (eof()) {
        fail("unterminated object");
        return false;
      }
      if (peek() == ',') {
        ++pos_;
        continue;
      }
      if (peek() == '}') {
        ++pos_;
        return true;
      }
      fail("expected ',' or '}' in object");
      return false;
    }
  }

  std::string_view text_;
  size_t pos_ = 0;
  std::string error_;
};

}  // namespace

JsonParseResult parse_json_strict(std::string_view text) {
  Parser parser(text);
  return parser.run();
}

}  // namespace dg::assets::detail
