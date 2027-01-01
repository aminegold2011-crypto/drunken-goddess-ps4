#include "src/text/loc_language.h"

#include "src/text/loc_error.h"

namespace dg::text {
namespace {

bool is_alpha(char c) {
  return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z');
}

bool is_digit(char c) { return c >= '0' && c <= '9'; }

bool is_alnum(char c) { return is_alpha(c) || is_digit(c); }

std::string lower_ascii(std::string_view s) {
  std::string out(s);
  for (char& c : out) {
    if (c >= 'A' && c <= 'Z') {
      c = static_cast<char>(c - 'A' + 'a');
    }
  }
  return out;
}

std::string title_ascii(std::string_view s) {
  std::string out = lower_ascii(s);
  if (!out.empty() && out[0] >= 'a' && out[0] <= 'z') {
    out[0] = static_cast<char>(out[0] - 'a' + 'A');
  }
  return out;
}

std::string upper_ascii(std::string_view s) {
  std::string out(s);
  for (char& c : out) {
    if (c >= 'a' && c <= 'z') {
      c = static_cast<char>(c - 'a' + 'A');
    }
  }
  return out;
}

bool split_and_validate(std::string_view input, std::string* reason,
                        std::vector<std::string>* subtags) {
  if (input.empty()) {
    *reason = "empty language tag";
    return false;
  }
  if (input.size() > 64) {
    *reason = "language tag is too long";
    return false;
  }
  std::string normalized;
  normalized.reserve(input.size());
  for (char c : input) {
    if (c == '_') {
      normalized.push_back('-');
    } else if (is_alnum(c) || c == '-') {
      normalized.push_back(c);
    } else {
      *reason = "language tag contains invalid character";
      return false;
    }
  }
  size_t start = 0;
  while (start <= normalized.size()) {
    size_t dash = normalized.find('-', start);
    if (dash == std::string::npos) {
      dash = normalized.size();
    }
    if (dash == start) {
      *reason = "empty language subtag";
      return false;
    }
    std::string subtag = normalized.substr(start, dash - start);
    if (subtag.size() > 8) {
      *reason = "language subtag is longer than 8 characters";
      return false;
    }
    subtags->push_back(std::move(subtag));
    if (dash == normalized.size()) {
      break;
    }
    start = dash + 1;
  }
  if (subtags->empty()) {
    *reason = "empty language tag";
    return false;
  }
  const std::string& primary = subtags->front();
  if (primary.size() < 2 || primary.size() > 8) {
    *reason = "primary language subtag must be 2-8 letters";
    return false;
  }
  for (char c : primary) {
    if (!is_alpha(c)) {
      *reason = "primary language subtag must be alphabetic";
      return false;
    }
  }
  return true;
}

}  // namespace

bool try_normalize_language_tag(std::string_view input, std::string* out) {
  std::vector<std::string> subtags;
  std::string reason;
  if (!split_and_validate(input, &reason, &subtags)) {
    return false;
  }
  std::string result = lower_ascii(subtags[0]);
  bool after_singleton = false;
  for (size_t i = 1; i < subtags.size(); ++i) {
    const std::string& part = subtags[i];
    bool all_alpha = true;
    for (char c : part) {
      if (!is_alpha(c)) {
        all_alpha = false;
        break;
      }
    }
    std::string canonical;
    if (after_singleton) {
      canonical = lower_ascii(part);
    } else if (part.size() == 1) {
      after_singleton = true;
      canonical = lower_ascii(part);
    } else if (all_alpha && part.size() == 4) {
      canonical = title_ascii(part);  // script
    } else if (all_alpha && part.size() == 2) {
      canonical = upper_ascii(part);  // region
    } else {
      canonical = lower_ascii(part);
    }
    result.push_back('-');
    result += canonical;
  }
  if (out != nullptr) {
    *out = std::move(result);
  }
  return true;
}

std::string normalize_language_tag(std::string_view input) {
  std::string out;
  if (!try_normalize_language_tag(input, &out)) {
    std::vector<std::string> subtags;
    std::string reason;
    split_and_validate(input, &reason, &subtags);
    throw LocError("invalid language tag \"" + std::string(input) + "\": " +
                   reason);
  }
  return out;
}

std::vector<std::string> language_truncation_chain(
    std::string_view normalized) {
  std::vector<std::string> subtags;
  size_t start = 0;
  while (start <= normalized.size()) {
    size_t dash = normalized.find('-', start);
    if (dash == std::string_view::npos) {
      dash = normalized.size();
    }
    if (dash > start) {
      subtags.emplace_back(normalized.substr(start, dash - start));
    }
    if (dash == normalized.size()) {
      break;
    }
    start = dash + 1;
  }
  std::vector<std::string> chain;
  if (subtags.empty()) {
    return chain;
  }
  auto join = [&subtags](size_t count) {
    std::string tag;
    for (size_t i = 0; i < count; ++i) {
      if (i > 0) {
        tag.push_back('-');
      }
      tag += subtags[i];
    }
    return tag;
  };
  // Full tag first (including extensions), then the base tag without any
  // single-letter extensions, truncated one subtag at a time.
  chain.push_back(join(subtags.size()));
  size_t base_count = subtags.size();
  for (size_t i = 1; i < subtags.size(); ++i) {
    if (subtags[i].size() == 1) {
      base_count = i;
      break;
    }
  }
  for (size_t count = base_count; count >= 1; --count) {
    std::string tag = join(count);
    if (chain.front() != tag) {
      chain.push_back(tag);
    }
    if (count == 1) {
      break;
    }
  }
  return chain;
}

}  // namespace dg::text
