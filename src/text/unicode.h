// Lightweight Unicode character properties used by the text runtime.
//
// This is intentionally a compact, dependency-free subset of Unicode data
// (East Asian Width, combining marks, CJK punctuation/kinsoku). It covers the
// scripts the game ships (Latin, Japanese, Simplified/Traditional Chinese,
// Korean, Cyrillic/Greek, emoji) and is documented as an approximation rather
// than a full ICU/UAX implementation.
#pragma once

#include <cstdint>

namespace dg::text {

// Combining / zero-width marks that must stay attached to their base glyph.
bool is_combining_mark(char32_t cp);
bool is_variation_selector(char32_t cp);
bool is_zero_width(char32_t cp);

// Terminal column width: 0 (combining/zero-width/control), 1 (narrow),
// 2 (wide/fullwidth). `ambiguous_wide` selects the East Asian "CJK context"
// width for ambiguous characters such as Greek/Cyrillic/typographic quotes.
int codepoint_width(char32_t cp, bool ambiguous_wide = false);

// Script/block helpers.
bool is_cjk_ideograph(char32_t cp);
bool is_kana(char32_t cp);
bool is_hangul(char32_t cp);
bool is_cjk_punctuation(char32_t cp);
bool is_fullwidth_form(char32_t cp);
bool is_cjk_char(char32_t cp);

// True when a break is allowed around this code point without spaces
// (CJK/kana/hangul/fullwidth and wide emoji-like symbols).
bool is_wide_breakable(char32_t cp, bool ambiguous_wide = false);

// Breakable space characters: ASCII space, tab, ideographic space U+3000.
bool is_space_break(char32_t cp);

// Non-breaking glue characters (NBSP, word joiner, BOM).
bool is_glue_char(char32_t cp);

// Kinsoku helpers.
bool is_no_line_start(char32_t cp);  // closing brackets, terminal punctuation, small kana, ...
bool is_no_line_end(char32_t cp);    // opening brackets / prefixes

// Hyphen characters after which a line break is allowed.
bool is_hyphen_break(char32_t cp);

}  // namespace dg::text
