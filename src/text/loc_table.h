// Localization table model and canonical JSON/CSV loaders.
//
// See docs/text/localization.md for the full schema. In short:
//   JSON (format "dg-loc", version 1): metadata + entries{key:{lang:text|null}}
//   Compact JSON (format "dg-loc-compact", version 1): string pool + entries
//         aligned to the declared language order (-1 means missing).
//   CSV : header row "key,<lang>,<lang>..." followed by rows; empty cell means
//         the translation is absent (use JSON if an empty string is needed).
#pragma once

#include <cstddef>
#include <map>
#include <set>
#include <string>
#include <string_view>
#include <vector>

#include "src/text/loc_language.h"
#include "src/text/loc_error.h"

namespace dg::text {

enum class DuplicatePolicy {
  Error,        // reject duplicate key+language (default for in-table loaders)
  KeepExisting, // keep first value, ignore later duplicate
  Overwrite     // later value replaces earlier one (patch/merge default)
};

// A key is valid when it is non-empty valid UTF-8, free of ASCII control
// characters, and has no leading or trailing ASCII whitespace. Keys are
// case-sensitive. Recommended charset is [A-Za-z0-9_.-]+ with '.' or '/'
// separating namespaces.
bool is_valid_key(std::string_view key);
void validate_key(std::string_view key, const std::string& source = "",
                  size_t line = 0, size_t column = 0);

struct LocEntry {
  // Canonical language tag -> UTF-8 translation. An absent language is
  // "missing" and triggers fallback; an empty string is a present translation.
  std::map<std::string, std::string> translations;

  bool operator==(const LocEntry& other) const {
    return translations == other.translations;
  }
  bool operator!=(const LocEntry& other) const { return !(*this == other); }
};

class LocTable {
 public:
  LocTable();

  // -- metadata -----------------------------------------------------------
  const std::string& default_language() const { return default_language_; }
  // Canonicalises and stores the default language. Throws LocError on a
  // malformed tag.
  void set_default_language(std::string_view language);

  // Sorted union of declared languages, entry languages, fallback languages
  // and the default language.
  const std::vector<std::string>& languages() const;

  // language -> ordered explicit fallback targets (canonical tags).
  const std::map<std::string, std::vector<std::string>>& fallbacks() const {
    return fallbacks_;
  }
  // Throws LocError on malformed tags, duplicates, self-reference, or cycles.
  void set_fallback(std::string_view language,
                    const std::vector<std::string>& chain);
  void clear_fallbacks();

  // -- entries ------------------------------------------------------------
  const std::map<std::string, LocEntry>& entries() const { return entries_; }
  const LocEntry* find_entry(std::string_view key) const;
  bool has_key(std::string_view key) const;
  // Exact-language lookup; returns nullptr when key or language is absent.
  // An empty string translation returns a pointer to "".
  const std::string* find_translation(std::string_view key,
                                      std::string_view language) const;

  // Inserts/updates one translation. Returns true if stored, false when the
  // entry existed and policy is KeepExisting. Throws LocError on invalid
  // key/language/text or duplicate under DuplicatePolicy::Error.
  bool set_translation(std::string_view key, std::string_view language,
                       std::string_view text,
                       DuplicatePolicy duplicates = DuplicatePolicy::Error);

  // Removes all translations for a key. Returns true if the key existed.
  bool remove_key(std::string_view key);

  // Returns keys starting with `prefix`. If prefix is empty all keys are
  // returned. Matching respects namespace boundaries when prefix does not end
  // with '.', '/' or ':': prefix "UI" matches "UI" and "UI.Start" but not
  // "UIMain". Output is sorted.
  std::vector<std::string> keys_with_prefix(std::string_view prefix) const;

  // Merges entries/fallbacks/languages from `other`. The receiver's default
  // language is kept. Fallback chains are concatenated with duplicates
  // removed. `source` is used in error messages under DuplicatePolicy::Error.
  void merge(const LocTable& other,
             DuplicatePolicy duplicates = DuplicatePolicy::Overwrite,
             const std::string& source = "");

  // -- loading ------------------------------------------------------------
  // Canonical JSON table ("dg-loc" v1). Throws LocError / JsonParseError.
  static LocTable parse_json(std::string_view text,
                             const std::string& source_name = "<json>");
  // Compact pooled JSON table ("dg-loc-compact" v1).
  static LocTable parse_compact_json(
      std::string_view text, const std::string& source_name = "<json>");
  // Wide CSV table. Throws LocError on malformed input. Empty cells mean the
  // language is absent for that key.
  static LocTable parse_csv(std::string_view text,
                            std::string_view default_language = "en",
                            const std::string& source_name = "<csv>");
  static LocTable load_json_file(const std::string& path);
  static LocTable load_compact_json_file(const std::string& path);
  static LocTable load_csv_file(const std::string& path,
                                std::string_view default_language = "en");
  // Dispatches on ".csv" (case-insensitive) vs everything else as canonical
  // dg-loc JSON. Use load_compact_json_file for dg-loc-compact tables.
  static LocTable load_file(const std::string& path,
                            std::string_view default_language = "en");

  // -- serialisation ------------------------------------------------------
  // Deterministic canonical JSON (UTF-8, sorted keys/languages, 2-space
  // indent, trailing newline). Preserves present empty strings.
  std::string to_json() const;
  // Deterministic compact pooled JSON ("dg-loc-compact" v1), byte-compatible
  // with tools/text/loc_compile.py. Preserves present empty strings.
  std::string to_compact_json() const;
  // Deterministic wide CSV with default language as the first data column.
  // NOTE: present empty-string translations serialise as empty cells and will
  // reload as missing; use JSON when empty-string values matter.
  std::string to_csv() const;

  bool operator==(const LocTable& other) const;
  bool operator!=(const LocTable& other) const { return !(*this == other); }

 private:
  void register_language(const std::string& canonical);
  void invalidate_language_cache() const;

  std::string default_language_;
  std::map<std::string, LocEntry> entries_;
  std::map<std::string, std::vector<std::string>> fallbacks_;
  std::set<std::string> declared_languages_;
  mutable std::vector<std::string> languages_cache_;
  mutable bool languages_dirty_ = true;
};

}  // namespace dg::text
