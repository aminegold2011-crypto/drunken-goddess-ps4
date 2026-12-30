// Clean-room UTF-8 helpers for the Drunken Goddess localization/text runtime.
//
// The runtime stores all text as UTF-8 bytes in std::string. No platform or
// ICU dependency is used so the same code compiles for Windows/Linux hosts and
// the PS4 homebrew target.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

namespace dg::text {

constexpr char32_t kReplacementCodepoint = 0xFFFDu;

// Decodes one UTF-8 code point starting at `pos`.
// - On success: writes the code point to `out`, advances `pos` by the sequence
//   length and returns true.
// - On malformed input: writes U+FFFD to `out`, advances `pos` by exactly one
//   byte (resynchronising at the next byte) and returns false.
// - At end of input: leaves `pos` unchanged and returns false with out unchanged.
bool utf8_next(std::string_view text, size_t& pos, char32_t& out);

// True when the whole string is well-formed UTF-8 (no overlong forms, no
// surrogate code points, nothing above U+10FFFF).
bool utf8_valid(std::string_view text);

// Decodes the whole string. Invalid bytes become U+FFFD. If `valid` is not
// null it receives whether every byte decoded cleanly.
std::vector<char32_t> utf8_decode(std::string_view text, bool* valid = nullptr);

// Appends one code point as UTF-8. Surrogates and values above U+10FFFF are
// encoded as U+FFFD rather than producing invalid UTF-8.
void utf8_append(std::string& out, char32_t codepoint);

std::string utf8_encode(std::u32string_view codepoints);

// Number of code points; malformed bytes count as one code point each.
size_t utf8_length(std::string_view text);

}  // namespace dg::text
