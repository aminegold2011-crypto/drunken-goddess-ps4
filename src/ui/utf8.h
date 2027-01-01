// Clean-room UTF-8 helpers for the 2D UI text renderer (task d05).
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

namespace dg::ui {

// Result of decoding one UTF-8 scalar value at byte offset `pos`.
// Invalid, overlong, surrogate or truncated sequences yield U+FFFD and
// consume exactly one byte so callers always make progress.
struct Utf8DecodeResult {
    char32_t codepoint = 0xFFFD;
    uint8_t length = 0;
    bool valid = false;
};

Utf8DecodeResult utf8_decode(std::string_view text, std::size_t pos);

// Decode the whole string into Unicode scalar values. Invalid bytes become
// U+FFFD. The output always has at most `text.size()` entries.
std::vector<char32_t> utf8_to_codepoints(std::string_view text);

// Append one Unicode scalar value as UTF-8. Invalid scalar values are
// replaced with U+FFFD.
void append_utf8(std::string& out, char32_t codepoint);

std::string codepoint_to_utf8(char32_t codepoint);

}  // namespace dg::ui
