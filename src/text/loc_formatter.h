// Placeholder formatting for localized strings.
//
// Grammar (brace-delimited, single pass):
//   {{            -> literal '{'
//   }}            -> literal '}'
//   {name}        -> named argument (letters/digits/_/./-, must start with a
//                    letter or '_')
//   {0}, {1}, ... -> positional argument (canonical non-negative decimal)
// Whitespace (spaces/tabs) immediately inside the braces is ignored:
// "{ player }" is equivalent to "{player}".
//
// Substituted values are inserted literally and are never re-scanned, so a
// value containing "{score}" stays "{score}".
//
// Strict mode (default) records an error for every missing argument, invalid
// placeholder name, empty placeholder, or malformed brace and still produces a
// best-effort text where the offending construct is kept literally. Non-strict
// mode never fails: missing/malformed placeholders are kept literally and
// `errors` stays empty.
#pragma once

#include <map>
#include <string>
#include <string_view>
#include <vector>

namespace dg::text {

struct FormatArgs {
  std::map<std::string, std::string> named;
  std::vector<std::string> positional;

  FormatArgs& set(std::string_view name, std::string_view value) {
    named[std::string(name)] = std::string(value);
    return *this;
  }
  FormatArgs& add(std::string_view value) {
    positional.emplace_back(value);
    return *this;
  }
};

struct FormatOptions {
  bool strict = true;
};

struct FormatResult {
  bool ok = true;  // true iff errors is empty
  std::string text;
  std::vector<std::string> errors;
};

// Formats `pattern` using `args`. Error strings are human readable and include
// the byte offset of the offending construct in `pattern`.
FormatResult format_text(std::string_view pattern, const FormatArgs& args,
                         const FormatOptions& options = {});

}  // namespace dg::text
