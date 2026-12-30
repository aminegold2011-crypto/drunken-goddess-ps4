#include "src/text/loc_formatter.h"

#include <algorithm>
#include <cstddef>

namespace dg::text {
namespace {

bool is_ascii_letter(char c) {
  return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z');
}

bool is_ascii_digit(char c) { return c >= '0' && c <= '9'; }

bool is_name_start(char c) { return is_ascii_letter(c) || c == '_'; }

bool is_name_char(char c) {
  return is_ascii_letter(c) || is_ascii_digit(c) || c == '_' || c == '.' ||
         c == '-';
}

std::string trim_spaces_tabs(std::string_view s) {
  size_t begin = 0;
  size_t end = s.size();
  while (begin < end && (s[begin] == ' ' || s[begin] == '\t')) {
    ++begin;
  }
  while (end > begin && (s[end - 1] == ' ' || s[end - 1] == '\t')) {
    --end;
  }
  return std::string(s.substr(begin, end - begin));
}

void record_error(FormatResult& result, const FormatOptions& options,
                  const std::string& message) {
  if (options.strict) {
    result.errors.push_back(message);
  }
}

}  // namespace

FormatResult format_text(std::string_view pattern, const FormatArgs& args,
                         const FormatOptions& options) {
  FormatResult result;
  result.text.reserve(pattern.size());
  size_t pos = 0;
  while (pos < pattern.size()) {
    const char c = pattern[pos];
    if (c == '{') {
      if (pos + 1 < pattern.size() && pattern[pos + 1] == '{') {
        result.text.push_back('{');
        pos += 2;
        continue;
      }
      size_t close = pos + 1;
      while (close < pattern.size() && pattern[close] != '}' &&
             pattern[close] != '{') {
        ++close;
      }
      if (close >= pattern.size() || pattern[close] == '{') {
        record_error(result, options,
                     "unclosed or nested placeholder starting at byte offset " +
                         std::to_string(pos));
        result.text.push_back('{');
        ++pos;
        continue;
      }
      const std::string raw(pattern.substr(pos, close - pos + 1));
      const std::string inner = trim_spaces_tabs(
          pattern.substr(pos + 1, close - pos - 1));
      if (inner.empty()) {
        record_error(result, options,
                     "empty placeholder at byte offset " + std::to_string(pos));
        result.text += raw;
        pos = close + 1;
        continue;
      }
      bool all_digits = true;
      for (char ch : inner) {
        if (!is_ascii_digit(ch)) {
          all_digits = false;
          break;
        }
      }
      if (all_digits) {
        const bool canonical =
            inner == "0" || (!inner.empty() && inner[0] != '0');
        size_t index = 0;
        bool overflow = false;
        if (canonical && inner.size() <= 18) {
          for (char ch : inner) {
            index = index * 10 + static_cast<size_t>(ch - '0');
          }
        } else if (canonical) {
          overflow = true;
        }
        if (!canonical) {
          record_error(result, options,
                       "invalid positional placeholder {" + inner +
                           "} at byte offset " + std::to_string(pos));
          result.text += raw;
        } else if (overflow || index >= args.positional.size()) {
          record_error(result, options,
                       "missing positional placeholder {" + inner +
                           "} at byte offset " + std::to_string(pos));
          result.text += raw;
        } else {
          result.text += args.positional[index];
        }
        pos = close + 1;
        continue;
      }
      bool valid_name = is_name_start(inner[0]);
      for (size_t i = 1; valid_name && i < inner.size(); ++i) {
        if (!is_name_char(inner[i])) {
          valid_name = false;
        }
      }
      if (!valid_name) {
        record_error(result, options,
                     "invalid placeholder name {" + inner +
                         "} at byte offset " + std::to_string(pos));
        result.text += raw;
        pos = close + 1;
        continue;
      }
      auto it = args.named.find(inner);
      if (it == args.named.end()) {
        record_error(result, options,
                     "missing named placeholder {" + inner +
                         "} at byte offset " + std::to_string(pos));
        result.text += raw;
      } else {
        result.text += it->second;
      }
      pos = close + 1;
      continue;
    }
    if (c == '}') {
      if (pos + 1 < pattern.size() && pattern[pos + 1] == '}') {
        result.text.push_back('}');
        pos += 2;
        continue;
      }
      record_error(result, options,
                   "unmatched '}' at byte offset " + std::to_string(pos));
      result.text.push_back('}');
      ++pos;
      continue;
    }
    result.text.push_back(c);
    ++pos;
  }
  result.ok = result.errors.empty();
  return result;
}

PlaceholderScan scan_placeholders(std::string_view pattern) {
  PlaceholderScan result;
  size_t pos = 0;
  while (pos < pattern.size()) {
    const char c = pattern[pos];
    if (c == '{') {
      if (pos + 1 < pattern.size() && pattern[pos + 1] == '{') {
        pos += 2;
        continue;
      }
      size_t close = pos + 1;
      while (close < pattern.size() && pattern[close] != '}' &&
             pattern[close] != '{') {
        ++close;
      }
      if (close >= pattern.size() || pattern[close] == '{') {
        result.errors.push_back(
            "unclosed or nested placeholder starting at byte offset " +
            std::to_string(pos));
        ++pos;
        continue;
      }
      const std::string inner = trim_spaces_tabs(
          pattern.substr(pos + 1, close - pos - 1));
      if (inner.empty()) {
        result.errors.push_back("empty placeholder at byte offset " +
                                std::to_string(pos));
        pos = close + 1;
        continue;
      }
      bool all_digits = true;
      for (char ch : inner) {
        if (!is_ascii_digit(ch)) {
          all_digits = false;
          break;
        }
      }
      if (all_digits) {
        const bool canonical =
            inner == "0" || (!inner.empty() && inner[0] != '0');
        if (!canonical) {
          result.errors.push_back("invalid positional placeholder {" + inner +
                                  "} at byte offset " + std::to_string(pos));
        } else {
          result.placeholders.push_back("{" + inner + "}");
          ++result.occurrences;
        }
        pos = close + 1;
        continue;
      }
      bool valid_name = is_name_start(inner[0]);
      for (size_t i = 1; valid_name && i < inner.size(); ++i) {
        if (!is_name_char(inner[i])) {
          valid_name = false;
        }
      }
      if (!valid_name) {
        result.errors.push_back("invalid placeholder name {" + inner +
                                "} at byte offset " + std::to_string(pos));
      } else {
        result.placeholders.push_back("{" + inner + "}");
        ++result.occurrences;
      }
      pos = close + 1;
      continue;
    }
    if (c == '}') {
      if (pos + 1 < pattern.size() && pattern[pos + 1] == '}') {
        pos += 2;
        continue;
      }
      result.errors.push_back("unmatched '}' at byte offset " +
                              std::to_string(pos));
      ++pos;
      continue;
    }
    ++pos;
  }
  std::sort(result.placeholders.begin(), result.placeholders.end());
  result.placeholders.erase(
      std::unique(result.placeholders.begin(), result.placeholders.end()),
      result.placeholders.end());
  result.ok = result.errors.empty();
  return result;
}

}  // namespace dg::text
