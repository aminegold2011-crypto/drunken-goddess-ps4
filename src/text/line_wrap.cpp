#include "src/text/line_wrap.h"

#include <algorithm>
#include <stdexcept>

#include "src/text/unicode.h"
#include "src/text/utf8.h"

namespace dg::text {
namespace {

struct Cluster {
  std::string text;
  char32_t base = 0;
  int width = 0;
  bool space = false;
};

// Splits a paragraph (no '\n') into base clusters: one base code point plus
// trailing combining marks / variation selectors / ZWJ sequences. Spaces are
// kept as single clusters flagged with space=true.
std::vector<Cluster> decode_clusters(std::string_view text, bool ambiguous_wide) {
  std::vector<Cluster> clusters;
  size_t pos = 0;
  while (pos < text.size()) {
    char32_t cp = 0;
    const bool ok = utf8_next(text, pos, cp);
    Cluster c;
    if (!ok) {
      c.base = kReplacementCodepoint;
      c.text = "\xEF\xBF\xBD";
      c.width = 1;
      clusters.push_back(std::move(c));
      continue;
    }
    c.base = cp;
    if (is_space_break(cp)) {
      c.space = true;
      c.width = (cp == 0x3000u) ? 2 : 1;
      if (cp == 0x3000u) {
        utf8_append(c.text, cp);
      } else {
        c.text.push_back(' ');
      }
      clusters.push_back(std::move(c));
      continue;
    }
    utf8_append(c.text, cp);
    c.width = codepoint_width(cp, ambiguous_wide);
    while (pos < text.size()) {
      const size_t save = pos;
      char32_t next = 0;
      if (!utf8_next(text, pos, next)) {
        pos = save;
        break;
      }
      if (next == 0x200Du) {  // zero-width joiner: attach next base too
        utf8_append(c.text, next);
        if (pos < text.size()) {
          const size_t save2 = pos;
          char32_t after = 0;
          if (utf8_next(text, pos, after)) {
            utf8_append(c.text, after);
            c.width = std::max(c.width, codepoint_width(after, ambiguous_wide));
          } else {
            pos = save2;
          }
        }
        continue;
      }
      // Only combining marks, variation selectors and format characters that
      // modify the preceding glyph attach to the cluster. Whitespace (notably
      // TAB) and control characters must start their own cluster so they can
      // be handled as break opportunities / zero-width controls.
      const bool attaches =
          is_combining_mark(next) || is_variation_selector(next) ||
          next == 0x200Bu || next == 0x200Cu || next == 0x2060u ||
          next == 0xFEFFu || next == 0x00ADu;
      if (attaches) {
        utf8_append(c.text, next);
        continue;
      }
      pos = save;
      break;
    }
    clusters.push_back(std::move(c));
  }
  return clusters;
}

struct Token {
  bool is_space = false;
  std::string text;
  int width = 0;
  char32_t first_cp = 0;
  char32_t last_cp = 0;
  bool wide = false;
  bool no_start = false;
  bool no_end = false;
  bool glue = false;
  bool ends_hyphen = false;
};

Token make_single_token(const Cluster& cluster, bool ambiguous_wide) {
  Token t;
  t.text = cluster.text;
  t.width = cluster.width;
  t.first_cp = cluster.base;
  t.last_cp = cluster.base;
  t.wide = is_wide_breakable(cluster.base, ambiguous_wide);
  t.no_start = is_no_line_start(cluster.base);
  t.no_end = is_no_line_end(cluster.base);
  t.glue = is_glue_char(cluster.base);
  t.ends_hyphen = is_hyphen_break(cluster.base);
  return t;
}

std::vector<Token> tokenize(const std::vector<Cluster>& clusters,
                            bool ambiguous_wide) {
  std::vector<Token> tokens;
  size_t i = 0;
  while (i < clusters.size()) {
    if (clusters[i].space) {
      Token space;
      space.is_space = true;
      while (i < clusters.size() && clusters[i].space) {
        space.text += clusters[i].text;
        space.width += clusters[i].width;
        ++i;
      }
      tokens.push_back(std::move(space));
      continue;
    }
    const char32_t cp = clusters[i].base;
    if (is_wide_breakable(cp, ambiguous_wide)) {
      tokens.push_back(make_single_token(clusters[i], ambiguous_wide));
      ++i;
      continue;
    }
    if (is_glue_char(cp)) {
      tokens.push_back(make_single_token(clusters[i], ambiguous_wide));
      ++i;
      continue;
    }
    if (is_hyphen_break(cp)) {
      Token t = make_single_token(clusters[i], ambiguous_wide);
      // Keep a bare hyphen attached to the preceding word so a line never
      // starts with "-"; a break is allowed after it (ends_hyphen).
      t.no_start = true;
      tokens.push_back(std::move(t));
      ++i;
      continue;
    }
    // Narrow word run: letters/digits/punctuation (and embedded glue) stay
    // together until whitespace, a wide character, or a hyphen.
    Token word;
    const size_t start = i;
    while (i < clusters.size()) {
      const Cluster& c = clusters[i];
      if (c.space) {
        break;
      }
      if (i > start) {
        if (is_wide_breakable(c.base, ambiguous_wide)) {
          break;
        }
        if (is_hyphen_break(c.base)) {
          break;
        }
      }
      word.text += c.text;
      word.width += c.width;
      ++i;
    }
    word.first_cp = clusters[start].base;
    word.last_cp = clusters[i - 1].base;
    word.wide = false;
    word.no_start = (i - start == 1) && is_no_line_start(word.first_cp);
    word.no_end = is_no_line_end(word.last_cp);
    word.glue = (i - start == 1) && is_glue_char(word.first_cp);
    word.ends_hyphen = is_hyphen_break(word.last_cp);
    tokens.push_back(std::move(word));
  }
  return tokens;
}

struct Segment {
  std::string text;
  int width = 0;
  std::string space_before;
  int space_width = 0;
};

struct ParagraphParts {
  std::vector<Segment> segments;
  std::string leading_space;
  int leading_width = 0;
  std::string trailing_space;
  int trailing_width = 0;
};

ParagraphParts build_segments(const std::vector<Token>& tokens) {
  ParagraphParts parts;
  std::string pending_space;
  int pending_width = 0;
  Token prev;
  bool has_segment = false;

  for (const Token& tok : tokens) {
    if (tok.is_space) {
      pending_space += tok.text;
      pending_width += tok.width;
      continue;
    }
    if (!has_segment) {
      parts.leading_space = pending_space;
      parts.leading_width = pending_width;
      pending_space.clear();
      pending_width = 0;
      Segment seg;
      seg.text = tok.text;
      seg.width = tok.width;
      parts.segments.push_back(std::move(seg));
      has_segment = true;
    } else {
      bool can_break = false;
      if (!pending_space.empty()) {
        // A whitespace run is a break opportunity unless kinsoku/glue forces
        // the next character to stay with the previous one.
        can_break = !(tok.no_start || tok.glue || prev.no_end);
      } else {
        if (prev.no_end) {
          can_break = false;
        } else if (tok.no_start || tok.glue) {
          can_break = false;
        } else if (prev.glue) {
          can_break = false;
        } else if (prev.ends_hyphen) {
          can_break = true;
        } else if (prev.wide || tok.wide) {
          can_break = true;
        } else {
          can_break = false;
        }
      }
      if (can_break) {
        Segment seg;
        seg.text = tok.text;
        seg.width = tok.width;
        seg.space_before = pending_space;
        seg.space_width = pending_width;
        parts.segments.push_back(std::move(seg));
      } else {
        Segment& cur = parts.segments.back();
        cur.text += pending_space;
        cur.width += pending_width;
        cur.text += tok.text;
        cur.width += tok.width;
      }
      pending_space.clear();
      pending_width = 0;
    }
    prev = tok;
  }
  if (!has_segment) {
    // All-space paragraph: treat the whitespace as leading indentation so
    // layout_paragraph can keep it when trim_trailing_spaces is false.
    parts.leading_space = pending_space;
    parts.leading_width = pending_width;
    pending_space.clear();
    pending_width = 0;
  }
  parts.trailing_space = pending_space;
  parts.trailing_width = pending_width;
  return parts;
}

// True when a hard break may be inserted between two adjacent clusters of the
// same segment. Spaces are breakable; glue characters and kinsoku pairs
// (no-line-start / no-line-end) are not. Hyphens may end a line but never
// start one.
bool can_break_between(const Cluster& prev, const Cluster& next) {
  if (is_glue_char(next.base) || is_no_line_start(next.base) ||
      is_hyphen_break(next.base)) {
    return false;
  }
  if (is_glue_char(prev.base) || is_no_line_end(prev.base)) {
    return false;
  }
  return true;
}

// Splits an over-long segment into chunks no wider than `width`, but never at
// a forbidden boundary. When the next cluster does not fit and breaking right
// before it is forbidden (kinsoku / hyphen / glue), the last legal boundary
// inside the current chunk is used instead (push-in, moving the tail of the
// line down together with the next cluster). If the whole chunk is a single
// unbreakable run (for example "あ。」" at width 4 or "あ\u00A0い" at width
// 2), the run stays together and the chunk is allowed to exceed `width`
// rather than violating kinsoku/glue.
std::vector<std::pair<std::string, int>> split_to_width(
    std::string_view text, int width, bool ambiguous_wide) {
  std::vector<std::pair<std::string, int>> chunks;
  const std::vector<Cluster> clusters = decode_clusters(text, ambiguous_wide);
  const size_t n = clusters.size();
  size_t start = 0;
  while (start < n) {
    size_t end = start + 1;
    int cur_w = clusters[start].width;
    while (end < n) {
      const Cluster& next = clusters[end];
      if (cur_w + next.width <= width) {
        cur_w += next.width;
        ++end;
        continue;
      }
      if (can_break_between(clusters[end - 1], next)) {
        break;  // normal break right before `next`
      }
      // Forbidden boundary before a cluster that does not fit: look for the
      // last legal boundary inside the current chunk and push the tail down.
      bool pushed = false;
      for (size_t k = end - 1; k > start; --k) {
        if (can_break_between(clusters[k - 1], clusters[k])) {
          end = k;
          pushed = true;
          break;
        }
      }
      if (pushed) {
        break;
      }
      // The chunk is an unbreakable run: keep `next` on it even though the
      // chunk now overflows, and keep scanning for a later legal boundary.
      cur_w += next.width;
      ++end;
    }
    std::string chunk;
    int chunk_w = 0;
    for (size_t k = start; k < end; ++k) {
      chunk += clusters[k].text;
      chunk_w += clusters[k].width;
    }
    chunks.emplace_back(std::move(chunk), chunk_w);
    start = end;
  }
  return chunks;
}

std::vector<std::string> layout_paragraph(const ParagraphParts& parts,
                                          const WrapOptions& opts,
                                          bool ambiguous_wide) {
  const int width = opts.width;
  std::vector<std::string> lines;
  if (parts.segments.empty()) {
    if (!opts.trim_trailing_spaces && !parts.leading_space.empty() &&
        parts.leading_width <= width) {
      lines.push_back(parts.leading_space);
    } else {
      lines.push_back(std::string());
    }
    return lines;
  }

  std::string cur;
  int cur_w = 0;
  auto place_when_empty = [&](const Segment& seg) {
    if (seg.width <= width) {
      cur = seg.text;
      cur_w = seg.width;
      return;
    }
    if (!opts.break_long_words) {
      cur = seg.text;
      cur_w = seg.width;
      return;
    }
    const auto chunks = split_to_width(seg.text, width, ambiguous_wide);
    for (size_t k = 0; k + 1 < chunks.size(); ++k) {
      lines.push_back(chunks[k].first);
    }
    cur = chunks.back().first;
    cur_w = chunks.back().second;
  };

  bool first = true;
  for (const Segment& seg : parts.segments) {
    if (first) {
      first = false;
      if (!parts.leading_space.empty() &&
          parts.leading_width + seg.width <= width) {
        cur = parts.leading_space + seg.text;
        cur_w = parts.leading_width + seg.width;
      } else {
        place_when_empty(seg);
      }
      continue;
    }
    if (cur_w + seg.space_width + seg.width <= width) {
      cur += seg.space_before;
      cur += seg.text;
      cur_w += seg.space_width + seg.width;
      continue;
    }
    if (!opts.trim_trailing_spaces && !seg.space_before.empty() &&
        !cur.empty() && cur_w + seg.space_width <= width) {
      cur += seg.space_before;
      cur_w += seg.space_width;
    }
    lines.push_back(cur);
    cur.clear();
    cur_w = 0;
    place_when_empty(seg);
  }
  if (!opts.trim_trailing_spaces && !parts.trailing_space.empty() &&
      !cur.empty() && cur_w + parts.trailing_width <= width) {
    cur += parts.trailing_space;
    cur_w += parts.trailing_width;
  }
  lines.push_back(cur);
  return lines;
}

std::string fit_with_ellipsis(const std::string& line,
                              const std::string& ellipsis, int width,
                              bool ambiguous_wide) {
  // First make sure the ellipsis itself fits within `width`.
  std::string ell;
  int ell_w = 0;
  for (const Cluster& c : decode_clusters(ellipsis, ambiguous_wide)) {
    if (ell_w + c.width > width) {
      break;
    }
    ell += c.text;
    ell_w += c.width;
  }
  std::vector<Cluster> clusters = decode_clusters(line, ambiguous_wide);
  int line_w = 0;
  for (const Cluster& c : clusters) {
    line_w += c.width;
  }
  while (!clusters.empty() && line_w + ell_w > width) {
    line_w -= clusters.back().width;
    clusters.pop_back();
  }
  std::string out;
  for (const Cluster& c : clusters) {
    out += c.text;
  }
  out += ell;
  return out;
}

std::vector<std::string_view> split_paragraphs(std::string_view text,
                                              std::string& normalized) {
  normalized.clear();
  normalized.reserve(text.size());
  for (size_t i = 0; i < text.size(); ++i) {
    const char c = text[i];
    if (c == '\r') {
      if (i + 1 < text.size() && text[i + 1] == '\n') {
        ++i;
      }
      normalized.push_back('\n');
    } else {
      normalized.push_back(c);
    }
  }
  std::vector<std::string_view> paragraphs;
  size_t start = 0;
  while (true) {
    const size_t nl = normalized.find('\n', start);
    if (nl == std::string::npos) {
      paragraphs.emplace_back(normalized.data() + start,
                              normalized.size() - start);
      break;
    }
    paragraphs.emplace_back(normalized.data() + start, nl - start);
    start = nl + 1;
  }
  // A single trailing newline terminates the last line rather than adding an
  // extra empty line; two trailing newlines still leave one blank line.
  if (!normalized.empty() && normalized.back() == '\n' && !paragraphs.empty() &&
      paragraphs.back().empty()) {
    paragraphs.pop_back();
  }
  if (paragraphs.empty()) {
    paragraphs.emplace_back();
  }
  return paragraphs;
}

}  // namespace

int measure_text_width(std::string_view text, AmbiguousWidth ambiguous_width) {
  const bool amb = ambiguous_width == AmbiguousWidth::Wide;
  // Reuse cluster decoding so that ZWJ emoji sequences, combining marks and
  // variation selectors are counted exactly as wrap_text counts them.
  int total = 0;
  for (const Cluster& c : decode_clusters(text, amb)) {
    if (c.base == '\n' || c.base == '\r') {
      continue;
    }
    total += c.width;
  }
  return total;
}

WrapResult wrap_text(std::string_view text, const WrapOptions& options) {
  if (options.width <= 0) {
    throw std::invalid_argument("WrapOptions::width must be greater than 0");
  }
  if (options.max_lines < 0) {
    throw std::invalid_argument("WrapOptions::max_lines must be >= 0");
  }
  const bool amb = options.ambiguous_width == AmbiguousWidth::Wide;
  std::string normalized;
  const std::vector<std::string_view> paragraphs =
      split_paragraphs(text, normalized);

  WrapResult result;
  for (std::string_view paragraph : paragraphs) {
    const std::vector<Cluster> clusters = decode_clusters(paragraph, amb);
    const std::vector<Token> tokens = tokenize(clusters, amb);
    const ParagraphParts parts = build_segments(tokens);
    const std::vector<std::string> lines =
        layout_paragraph(parts, options, amb);
    result.lines.insert(result.lines.end(), lines.begin(), lines.end());
  }

  if (options.max_lines > 0 &&
      result.lines.size() > static_cast<size_t>(options.max_lines)) {
    result.truncated = true;
    result.lines.resize(static_cast<size_t>(options.max_lines));
    if (!result.lines.empty()) {
      result.lines.back() =
          fit_with_ellipsis(result.lines.back(), options.ellipsis,
                            options.width, amb);
    }
  }
  return result;
}

std::string join_lines(const std::vector<std::string>& lines,
                       std::string_view separator) {
  std::string out;
  for (size_t i = 0; i < lines.size(); ++i) {
    if (i > 0) {
      out += separator;
    }
    out += lines[i];
  }
  return out;
}

std::string wrap_text_string(std::string_view text,
                             const WrapOptions& options) {
  return join_lines(wrap_text(text, options).lines);
}

}  // namespace dg::text
