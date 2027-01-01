// High-level localization runtime facade: table loading + language fallback +
// placeholder formatting + missing-key policy.
#pragma once

#include <map>
#include <set>
#include <string>
#include <string_view>
#include <vector>

#include "src/text/loc_formatter.h"
#include "src/text/loc_table.h"

namespace dg::text {

enum class MissingKeyPolicy {
  ReturnKey,    // missing key resolves to the key string itself
  EmptyString,  // missing key resolves to ""
};

struct LocalizerOptions {
  // Empty means "adopt the default_language of the first loaded table"
  // (falling back to "en" when no table is loaded).
  std::string default_language;
  // Extra explicit fallback chains (canonicalised on construction). They take
  // precedence over chains declared inside loaded tables.
  std::map<std::string, std::vector<std::string>> fallbacks;
  MissingKeyPolicy missing_policy = MissingKeyPolicy::ReturnKey;
  bool record_missing_keys = true;
  // When true, a requested key that contains no '.' and is not present
  // verbatim is resolved to a unique table key whose suffix after the first
  // '.' equals the requested key (e.g. e07 "SYS_STARTUP.SYS_STARTUP_000" is
  // reachable as "SYS_STARTUP_000", the raw key used by boot/original UI
  // metadata). Exact matches always win; ambiguous bare keys are not resolved.
  bool resolve_bare_keys = false;
};

struct LookupResult {
  bool found = false;
  // Requested key as passed by the caller.
  std::string key;
  // Table key actually queried for the lookup. Differs from `key` only when
  // resolve_bare_keys mapped an unqualified key to a unique qualified entry.
  std::string resolved_key;
  // Canonical requested tag, or the raw string when the tag was invalid.
  // Equals the effective default language when `language` was empty.
  std::string requested_language;
  // Language that supplied the text; empty when not found.
  std::string resolved_language;
  // Translation text, or the missing-key policy result when not found.
  std::string text;
  // Position in lookup_chain() where the translation was found.
  size_t fallback_index = 0;
};

struct FormatKeyResult {
  LookupResult lookup;
  // When lookup.found is false, format.ok is true, format.errors is empty and
  // format.text equals lookup.text (no placeholder expansion is attempted on
  // the missing-key fallback).
  FormatResult format;
};

// Resolution order for lookup(key, language):
//   1. Normalise `language` (empty -> default language; invalid -> default
//      language). Walk its truncation chain: zh-Hans-CN, zh-Hans, zh.
//   2. After each tag, append its explicit fallback targets (options first,
//      then table declarations) recursively, skipping already-seen tags.
//   3. Append the default language and its truncation/fallback chain.
// A language "has" a key only when a translation entry exists (an empty string
// is present; JSON null or an absent language is missing).
class Localizer {
 public:
  explicit Localizer(const LocalizerOptions& options = {});

  // All loaders validate completely before merging. DuplicatePolicy applies
  // against translations already loaded (default Overwrite = patch semantics).
  void load_json(std::string_view text, const std::string& source = "<json>",
                 DuplicatePolicy duplicates = DuplicatePolicy::Overwrite);
  // `default_language` is only used to interpret the CSV columns as a table
  // default when no explicit LocalizerOptions::default_language or earlier
  // table provides one; the CSV itself carries no default-language metadata.
  void load_csv(std::string_view text, const std::string& source = "<csv>",
                DuplicatePolicy duplicates = DuplicatePolicy::Overwrite,
                std::string_view default_language = "");
  void load_json_file(const std::string& path,
                      DuplicatePolicy duplicates = DuplicatePolicy::Overwrite);
  // Compact pooled table ("dg-loc-compact" v1).
  void load_compact_json(
      std::string_view text, const std::string& source = "<json>",
      DuplicatePolicy duplicates = DuplicatePolicy::Overwrite);
  void load_compact_json_file(
      const std::string& path,
      DuplicatePolicy duplicates = DuplicatePolicy::Overwrite);
  void load_csv_file(const std::string& path,
                     DuplicatePolicy duplicates = DuplicatePolicy::Overwrite,
                     std::string_view default_language = "");
  void add_table(const LocTable& table,
                 DuplicatePolicy duplicates = DuplicatePolicy::Overwrite,
                 const std::string& source = "");

  const std::string& default_language() const;
  const LocTable& table() const { return table_; }
  bool has_key(std::string_view key) const;

  // Ordered, de-duplicated candidate languages for a requested language.
  std::vector<std::string> lookup_chain(std::string_view language = "") const;

  LookupResult lookup(std::string_view key,
                      std::string_view language = "") const;

  FormatKeyResult format_key(std::string_view key, const FormatArgs& args,
                             std::string_view language = "",
                             const FormatOptions& format_options = {}) const;

  // Keys looked up while missing (only populated when
  // LocalizerOptions::record_missing_keys is true and lookup misses).
  const std::set<std::string>& missing_keys() const { return missing_keys_; }
  void clear_missing_keys() { missing_keys_.clear(); }
  MissingKeyPolicy missing_policy() const { return options_.missing_policy; }

 private:
  std::string resolve_key(std::string_view key) const;
  void rebuild_bare_aliases() const;

  LocalizerOptions options_;
  std::map<std::string, std::vector<std::string>> option_fallbacks_;
  LocTable table_;
  std::string adopted_default_;
  bool has_table_ = false;
  mutable std::set<std::string> missing_keys_;
  mutable std::map<std::string, std::string> bare_aliases_;
  mutable bool bare_aliases_dirty_ = true;
};

}  // namespace dg::text
