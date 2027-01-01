// Line wrapping for Latin and CJK text.
//
// Model:
//  - Width is measured in terminal columns: narrow characters = 1, wide
//    (CJK, fullwidth forms, emoji) = 2, combining marks/variation selectors =
//    0. Ambiguous-width characters can optionally count as 2.
//  - Latin words break at spaces and after hyphens; words longer than a line
//    are hard-split at cluster boundaries when break_long_words is true.
//  - CJK text breaks between characters (no spaces needed) with kinsoku rules:
//    closing/terminal punctuation and small kana never start a line; opening
//    brackets never end a line.
//  - Explicit '\n' (and CRLF / lone CR normalised to '\n') starts a new line;
//    empty paragraphs produce empty lines.
//  - Trailing spaces are dropped at wrap points when trim_trailing_spaces is
//    true. Leading spaces of a paragraph are kept as indentation when they fit.
//  - max_lines > 0 truncates the wrapped result and appends `ellipsis` to the
//    last kept line, trimming clusters as needed so it fits in `width`.
//
// This is a deterministic approximation of UAX #14 / kinsoku, not a full
// implementation of those specifications; see docs/text/localization.md.
#pragma once

#include <string>
#include <string_view>
#include <vector>

namespace dg::text {

enum class AmbiguousWidth { Narrow, Wide };

struct WrapOptions {
  int width = 20;  // maximum columns per line; must be > 0
  int max_lines = 0;  // 0 = unlimited; negative is invalid
  std::string ellipsis = "\xE2\x80\xA6";  // U+2026 HORIZONTAL ELLIPSIS
  bool break_long_words = true;
  bool trim_trailing_spaces = true;
  AmbiguousWidth ambiguous_width = AmbiguousWidth::Narrow;
};

struct WrapResult {
  std::vector<std::string> lines;
  bool truncated = false;
};

// Column width of `text` treated as a single line (newlines count as 0).
int measure_text_width(
    std::string_view text,
    AmbiguousWidth ambiguous_width = AmbiguousWidth::Narrow);

// Wraps `text`. Throws std::invalid_argument when options.width <= 0 or
// options.max_lines < 0.
WrapResult wrap_text(std::string_view text, const WrapOptions& options);

// Joins lines with `separator` (default "\n").
std::string join_lines(const std::vector<std::string>& lines,
                       std::string_view separator = "\n");

// Convenience wrapper returning the wrapped lines joined with '\n'.
std::string wrap_text_string(std::string_view text, const WrapOptions& options);

}  // namespace dg::text
