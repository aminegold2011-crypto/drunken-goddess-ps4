#include "src/text/utf8.h"

namespace dg::text {
namespace {

inline unsigned char byte_at(std::string_view text, size_t pos) {
  return static_cast<unsigned char>(text[pos]);
}

inline bool is_continuation(std::string_view text, size_t pos) {
  return pos < text.size() && (byte_at(text, pos) & 0xC0u) == 0x80u;
}

}  // namespace

bool utf8_next(std::string_view text, size_t& pos, char32_t& out) {
  if (pos >= text.size()) {
    return false;
  }
  const unsigned char b0 = byte_at(text, pos);

  if (b0 < 0x80u) {
    out = static_cast<char32_t>(b0);
    ++pos;
    return true;
  }

  if (b0 >= 0xC2u && b0 <= 0xDFu) {
    if (!is_continuation(text, pos + 1)) {
      out = kReplacementCodepoint;
      ++pos;
      return false;
    }
    const unsigned char b1 = byte_at(text, pos + 1);
    out = static_cast<char32_t>(((b0 & 0x1Fu) << 6) | (b1 & 0x3Fu));
    pos += 2;
    return true;
  }

  if (b0 >= 0xE0u && b0 <= 0xEFu) {
    if (!is_continuation(text, pos + 1) || !is_continuation(text, pos + 2)) {
      out = kReplacementCodepoint;
      ++pos;
      return false;
    }
    const unsigned char b1 = byte_at(text, pos + 1);
    const unsigned char b2 = byte_at(text, pos + 2);
    // Reject overlong encodings (E0 80..9F) and UTF-16 surrogate halves
    // (ED A0..BF).
    if ((b0 == 0xE0u && b1 < 0xA0u) || (b0 == 0xEDu && b1 > 0x9Fu)) {
      out = kReplacementCodepoint;
      ++pos;
      return false;
    }
    out = static_cast<char32_t>(((b0 & 0x0Fu) << 12) | ((b1 & 0x3Fu) << 6) |
                                (b2 & 0x3Fu));
    pos += 3;
    return true;
  }

  if (b0 >= 0xF0u && b0 <= 0xF4u) {
    if (!is_continuation(text, pos + 1) || !is_continuation(text, pos + 2) ||
        !is_continuation(text, pos + 3)) {
      out = kReplacementCodepoint;
      ++pos;
      return false;
    }
    const unsigned char b1 = byte_at(text, pos + 1);
    const unsigned char b2 = byte_at(text, pos + 2);
    const unsigned char b3 = byte_at(text, pos + 3);
    // Reject overlong forms (F0 80..8F) and code points above U+10FFFF
    // (F4 90..BF).
    if ((b0 == 0xF0u && b1 < 0x90u) || (b0 == 0xF4u && b1 > 0x8Fu)) {
      out = kReplacementCodepoint;
      ++pos;
      return false;
    }
    out = static_cast<char32_t>(((b0 & 0x07u) << 18) | ((b1 & 0x3Fu) << 12) |
                                ((b2 & 0x3Fu) << 6) | (b3 & 0x3Fu));
    pos += 4;
    return true;
  }

  out = kReplacementCodepoint;
  ++pos;
  return false;
}

bool utf8_valid(std::string_view text) {
  size_t pos = 0;
  char32_t cp = 0;
  while (pos < text.size()) {
    if (!utf8_next(text, pos, cp)) {
      return false;
    }
  }
  return true;
}

std::vector<char32_t> utf8_decode(std::string_view text, bool* valid) {
  std::vector<char32_t> out;
  out.reserve(text.size());
  bool all_valid = true;
  size_t pos = 0;
  while (pos < text.size()) {
    char32_t cp = 0;
    if (!utf8_next(text, pos, cp)) {
      all_valid = false;
    }
    out.push_back(cp);
  }
  if (valid != nullptr) {
    *valid = all_valid;
  }
  return out;
}

void utf8_append(std::string& out, char32_t codepoint) {
  if (codepoint > 0x10FFFFu || (codepoint >= 0xD800u && codepoint <= 0xDFFFu)) {
    codepoint = kReplacementCodepoint;
  }
  if (codepoint <= 0x7Fu) {
    out.push_back(static_cast<char>(codepoint));
  } else if (codepoint <= 0x7FFu) {
    out.push_back(static_cast<char>(0xC0u | (codepoint >> 6)));
    out.push_back(static_cast<char>(0x80u | (codepoint & 0x3Fu)));
  } else if (codepoint <= 0xFFFFu) {
    out.push_back(static_cast<char>(0xE0u | (codepoint >> 12)));
    out.push_back(static_cast<char>(0x80u | ((codepoint >> 6) & 0x3Fu)));
    out.push_back(static_cast<char>(0x80u | (codepoint & 0x3Fu)));
  } else {
    out.push_back(static_cast<char>(0xF0u | (codepoint >> 18)));
    out.push_back(static_cast<char>(0x80u | ((codepoint >> 12) & 0x3Fu)));
    out.push_back(static_cast<char>(0x80u | ((codepoint >> 6) & 0x3Fu)));
    out.push_back(static_cast<char>(0x80u | (codepoint & 0x3Fu)));
  }
}

std::string utf8_encode(std::u32string_view codepoints) {
  std::string out;
  out.reserve(codepoints.size());
  for (char32_t cp : codepoints) {
    utf8_append(out, cp);
  }
  return out;
}

size_t utf8_length(std::string_view text) {
  size_t count = 0;
  size_t pos = 0;
  char32_t cp = 0;
  while (pos < text.size()) {
    utf8_next(text, pos, cp);
    ++count;
  }
  return count;
}

}  // namespace dg::text
