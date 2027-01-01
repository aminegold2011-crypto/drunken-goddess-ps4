#include "src/text/loc_table.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <fstream>
#include <functional>
#include <limits>
#include <sstream>
#include <utility>

#include "src/text/json_lite.h"
#include "src/text/utf8.h"

namespace dg::text {
namespace {

const char* key_error_reason(std::string_view key) {
  if (key.empty()) {
    return "key must not be empty";
  }
  if (!utf8_valid(key)) {
    return "key is not valid UTF-8";
  }
  auto is_ascii_space = [](unsigned char c) {
    return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\f' ||
           c == '\v';
  };
  if (is_ascii_space(static_cast<unsigned char>(key.front())) ||
      is_ascii_space(static_cast<unsigned char>(key.back()))) {
    return "key must not have leading or trailing whitespace";
  }
  for (unsigned char c : key) {
    if (c < 0x20u || c == 0x7Fu) {
      return "key must not contain ASCII control characters";
    }
  }
  return nullptr;
}

struct LineColumn {
  size_t line = 1;
  size_t column = 1;
};

LineColumn offset_to_line_column(std::string_view text, size_t offset) {
  LineColumn lc;
  const size_t limit = std::min(offset, text.size());
  for (size_t i = 0; i < limit; ++i) {
    if (text[i] == '\n') {
      ++lc.line;
      lc.column = 1;
    } else {
      ++lc.column;
    }
  }
  return lc;
}

[[noreturn]] void schema_error(std::string_view text, const std::string& source,
                               size_t offset, const std::string& message) {
  LineColumn lc = offset_to_line_column(text, offset);
  throw LocError(message, source, lc.line, lc.column);
}

void validate_utf8_with_location(std::string_view text,
                                 const std::string& source) {
  size_t pos = 0;
  char32_t cp = 0;
  while (pos < text.size()) {
    const size_t before = pos;
    if (!utf8_next(text, pos, cp)) {
      LineColumn lc = offset_to_line_column(text, before);
      throw LocError("invalid UTF-8 byte sequence", source, lc.line, lc.column);
    }
  }
}

// ---------------------------------------------------------------------------
// CSV record reader (RFC 4180 subset, UTF-8, BOM tolerant, newline
// normalisation inside quoted fields).
// ---------------------------------------------------------------------------
struct CsvRecord {
  std::vector<std::string> fields;
  size_t line = 1;
};

std::vector<CsvRecord> parse_csv_records(std::string_view text,
                                         const std::string& source) {
  validate_utf8_with_location(text, source);
  size_t pos = 0;
  if (text.size() >= 3 && static_cast<unsigned char>(text[0]) == 0xEF &&
      static_cast<unsigned char>(text[1]) == 0xBB &&
      static_cast<unsigned char>(text[2]) == 0xBF) {
    pos = 3;
  }
  size_t line = 1;
  std::vector<CsvRecord> records;
  while (pos < text.size()) {
    if (text[pos] == '\n' || text[pos] == '\r') {
      if (text[pos] == '\r' && pos + 1 < text.size() && text[pos + 1] == '\n') {
        pos += 2;
      } else {
        ++pos;
      }
      ++line;
      continue;
    }
    CsvRecord record;
    record.line = line;
    bool record_done = false;
    while (!record_done) {
      std::string field;
      if (pos < text.size() && text[pos] == '"') {
        const size_t quote_line = line;
        ++pos;
        bool closed = false;
        while (pos < text.size()) {
          const char c = text[pos];
          if (c == '"') {
            if (pos + 1 < text.size() && text[pos + 1] == '"') {
              field.push_back('"');
              pos += 2;
            } else {
              ++pos;
              closed = true;
              break;
            }
          } else if (c == '\r') {
            if (pos + 1 < text.size() && text[pos + 1] == '\n') {
              pos += 2;
            } else {
              ++pos;
            }
            field.push_back('\n');
            ++line;
          } else if (c == '\n') {
            ++pos;
            field.push_back('\n');
            ++line;
          } else {
            field.push_back(c);
            ++pos;
          }
        }
        if (!closed) {
          throw LocError("unterminated quoted CSV field", source, quote_line,
                         1);
        }
        if (pos < text.size() && text[pos] != ',' && text[pos] != '\r' &&
            text[pos] != '\n') {
          throw LocError("unexpected character after closing quote in CSV",
                         source, line, 1);
        }
      } else {
        while (pos < text.size() && text[pos] != ',' && text[pos] != '\r' &&
               text[pos] != '\n') {
          if (text[pos] == '"') {
            throw LocError("quote character inside unquoted CSV field", source,
                           line, 1);
          }
          field.push_back(text[pos]);
          ++pos;
        }
      }
      record.fields.push_back(std::move(field));
      if (pos < text.size() && text[pos] == ',') {
        ++pos;
        continue;  // next field (handles trailing empty field at line end)
      }
      if (pos < text.size()) {
        if (text[pos] == '\r') {
          if (pos + 1 < text.size() && text[pos + 1] == '\n') {
            pos += 2;
          } else {
            ++pos;
          }
          ++line;
        } else if (text[pos] == '\n') {
          ++pos;
          ++line;
        }
      }
      record_done = true;
    }
    records.push_back(std::move(record));
  }
  return records;
}

std::string csv_escape(std::string_view field) {
  bool needs_quotes = false;
  for (char c : field) {
    if (c == ',' || c == '"' || c == '\r' || c == '\n') {
      needs_quotes = true;
      break;
    }
  }
  if (!needs_quotes) {
    return std::string(field);
  }
  std::string out;
  out.reserve(field.size() + 2);
  out.push_back('"');
  for (char c : field) {
    if (c == '"') {
      out.push_back('"');
    }
    out.push_back(c);
  }
  out.push_back('"');
  return out;
}

std::string read_text_file(const std::string& path) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    throw LocError("cannot open localization file \"" + path + "\"");
  }
  std::ostringstream buffer;
  buffer << in.rdbuf();
  if (in.bad()) {
    throw LocError("failed to read localization file \"" + path + "\"");
  }
  return buffer.str();
}

bool ends_with_ignore_case(const std::string& s, const std::string& suffix) {
  if (s.size() < suffix.size()) {
    return false;
  }
  const size_t offset = s.size() - suffix.size();
  for (size_t i = 0; i < suffix.size(); ++i) {
    if (std::tolower(static_cast<unsigned char>(s[offset + i])) !=
        std::tolower(static_cast<unsigned char>(suffix[i]))) {
      return false;
    }
  }
  return true;
}

}  // namespace

bool is_valid_key(std::string_view key) {
  return key_error_reason(key) == nullptr;
}

void validate_key(std::string_view key, const std::string& source,
                  size_t line, size_t column) {
  const char* reason = key_error_reason(key);
  if (reason == nullptr) {
    return;
  }
  std::string message = std::string(reason) + " (key \"" + std::string(key) +
                        "\")";
  if (!source.empty() || line > 0) {
    throw LocError(message, source, line, column);
  }
  throw LocError(message);
}

LocTable::LocTable() : default_language_("en") {}

void LocTable::register_language(const std::string& canonical) {
  if (declared_languages_.insert(canonical).second) {
    invalidate_language_cache();
  }
}

void LocTable::invalidate_language_cache() const { languages_dirty_ = true; }

void LocTable::set_default_language(std::string_view language) {
  std::string canonical;
  if (!try_normalize_language_tag(language, &canonical)) {
    throw LocError("invalid default language tag \"" +
                   std::string(language) + "\"");
  }
  default_language_ = canonical;
  invalidate_language_cache();
}

const std::vector<std::string>& LocTable::languages() const {
  if (languages_dirty_) {
    std::set<std::string> all = declared_languages_;
    if (!default_language_.empty()) {
      all.insert(default_language_);
    }
    for (const auto& kv : entries_) {
      for (const auto& tr : kv.second.translations) {
        all.insert(tr.first);
      }
    }
    for (const auto& kv : fallbacks_) {
      all.insert(kv.first);
      for (const auto& target : kv.second) {
        all.insert(target);
      }
    }
    languages_cache_.assign(all.begin(), all.end());
    languages_dirty_ = false;
  }
  return languages_cache_;
}

void LocTable::set_fallback(std::string_view language,
                            const std::vector<std::string>& chain) {
  const std::string canonical_language = normalize_language_tag(language);
  if (chain.empty()) {
    fallbacks_.erase(canonical_language);
    invalidate_language_cache();
    return;
  }
  std::vector<std::string> canonical_chain;
  std::set<std::string> seen;
  for (const std::string& raw : chain) {
    const std::string target = normalize_language_tag(raw);
    if (target == canonical_language) {
      throw LocError("fallback chain for \"" + canonical_language +
                     "\" references itself");
    }
    if (!seen.insert(target).second) {
      throw LocError("fallback chain for \"" + canonical_language +
                     "\" lists \"" + target + "\" more than once");
    }
    canonical_chain.push_back(target);
  }
  // Reject cycles introduced through existing fallback entries.
  std::map<std::string, std::vector<std::string>> graph = fallbacks_;
  graph[canonical_language] = canonical_chain;
  std::set<std::string> visited;
  std::function<bool(const std::string&)> reaches_start =
      [&](const std::string& node) -> bool {
    if (node == canonical_language) {
      return true;
    }
    if (!visited.insert(node).second) {
      return false;
    }
    auto it = graph.find(node);
    if (it == graph.end()) {
      return false;
    }
    for (const std::string& next : it->second) {
      if (reaches_start(next)) {
        return true;
      }
    }
    return false;
  };
  for (const std::string& target : canonical_chain) {
    visited.clear();
    if (reaches_start(target)) {
      throw LocError("fallback chain for \"" + canonical_language +
                     "\" creates a cycle");
    }
  }
  fallbacks_[canonical_language] = canonical_chain;
  register_language(canonical_language);
  for (const std::string& target : canonical_chain) {
    register_language(target);
  }
}

void LocTable::clear_fallbacks() {
  fallbacks_.clear();
  invalidate_language_cache();
}

const LocEntry* LocTable::find_entry(std::string_view key) const {
  auto it = entries_.find(std::string(key));
  return it == entries_.end() ? nullptr : &it->second;
}

bool LocTable::has_key(std::string_view key) const {
  return entries_.find(std::string(key)) != entries_.end();
}

const std::string* LocTable::find_translation(std::string_view key,
                                              std::string_view language) const {
  auto it = entries_.find(std::string(key));
  if (it == entries_.end()) {
    return nullptr;
  }
  std::string canonical;
  if (!try_normalize_language_tag(language, &canonical)) {
    return nullptr;
  }
  auto tr = it->second.translations.find(canonical);
  return tr == it->second.translations.end() ? nullptr : &tr->second;
}

bool LocTable::set_translation(std::string_view key, std::string_view language,
                               std::string_view text,
                               DuplicatePolicy duplicates) {
  validate_key(key);
  std::string canonical;
  if (!try_normalize_language_tag(language, &canonical)) {
    throw LocError("invalid language tag \"" + std::string(language) +
                   "\" for key \"" + std::string(key) + "\"");
  }
  if (!utf8_valid(text)) {
    throw LocError("translation for key \"" + std::string(key) + "\" (" +
                   canonical + ") is not valid UTF-8");
  }
  LocEntry& entry = entries_[std::string(key)];
  auto it = entry.translations.find(canonical);
  if (it != entry.translations.end()) {
    switch (duplicates) {
      case DuplicatePolicy::Error: {
        // Remove an entry we just created if it was empty before the throw?
        // No: the existing translation stays untouched.
        throw LocError("duplicate translation for key \"" + std::string(key) +
                       "\" and language \"" + canonical + "\"");
      }
      case DuplicatePolicy::KeepExisting:
        return false;
      case DuplicatePolicy::Overwrite:
        it->second = std::string(text);
        register_language(canonical);
        return true;
    }
  }
  entry.translations.emplace(canonical, std::string(text));
  register_language(canonical);
  return true;
}

bool LocTable::remove_key(std::string_view key) {
  auto it = entries_.find(std::string(key));
  if (it == entries_.end()) {
    return false;
  }
  entries_.erase(it);
  invalidate_language_cache();
  return true;
}

std::vector<std::string> LocTable::keys_with_prefix(
    std::string_view prefix) const {
  std::vector<std::string> out;
  if (prefix.empty()) {
    out.reserve(entries_.size());
    for (const auto& kv : entries_) {
      out.push_back(kv.first);
    }
    return out;
  }
  const bool explicit_boundary =
      prefix.back() == '.' || prefix.back() == '/' || prefix.back() == ':';
  for (const auto& kv : entries_) {
    const std::string& key = kv.first;
    if (key.size() < prefix.size() ||
        key.compare(0, prefix.size(), prefix) != 0) {
      continue;
    }
    if (explicit_boundary || key.size() == prefix.size()) {
      out.push_back(key);
      continue;
    }
    const char next = key[prefix.size()];
    if (next == '.' || next == '/' || next == ':') {
      out.push_back(key);
    }
  }
  return out;
}

void LocTable::merge(const LocTable& other, DuplicatePolicy duplicates,
                     const std::string& source) {
  for (const auto& kv : other.entries_) {
    for (const auto& tr : kv.second.translations) {
      try {
        set_translation(kv.first, tr.first, tr.second, duplicates);
      } catch (const LocError& e) {
        if (!source.empty()) {
          throw LocError(std::string(e.what()) + " [merging " + source + "]");
        }
        throw;
      }
    }
  }
  for (const auto& kv : other.fallbacks_) {
    std::vector<std::string> combined;
    auto existing = fallbacks_.find(kv.first);
    if (existing != fallbacks_.end()) {
      combined = existing->second;
    }
    for (const std::string& target : kv.second) {
      if (std::find(combined.begin(), combined.end(), target) ==
          combined.end()) {
        combined.push_back(target);
      }
    }
    if (!combined.empty()) {
      set_fallback(kv.first, combined);
    }
  }
  for (const std::string& lang : other.declared_languages_) {
    register_language(lang);
  }
}

LocTable LocTable::parse_json(std::string_view text,
                              const std::string& source_name) {
  JsonValue root;
  try {
    root = dg::text::parse_json(text, source_name);
  } catch (const JsonParseError& e) {
    throw LocError(e.what());
  }
  if (!root.is_object()) {
    schema_error(text, source_name, root.offset,
                 "top-level JSON value must be an object");
  }
  static const std::set<std::string> kAllowedTopLevel = {
      "format", "version", "default_language", "languages",
      "fallback", "entries", "metadata", "description"};
  for (const auto& member : root.object_items) {
    if (kAllowedTopLevel.find(member.first) == kAllowedTopLevel.end()) {
      schema_error(text, source_name, member.second.offset,
                   "unknown top-level field \"" + member.first + "\"");
    }
  }
  auto require = [&](const char* name) -> const JsonValue& {
    const JsonValue* v = root.find(name);
    if (v == nullptr) {
      schema_error(text, source_name, root.offset,
                   std::string("missing required field \"") + name + "\"");
    }
    return *v;
  };

  const JsonValue& format = require("format");
  if (!format.is_string() || format.string_value != "dg-loc") {
    schema_error(text, source_name, format.offset,
                 "field \"format\" must be the string \"dg-loc\"");
  }
  const JsonValue& version = require("version");
  if (!version.is_number() || version.number_value != 1.0) {
    schema_error(text, source_name, version.offset,
                 "field \"version\" must be the number 1");
  }
  const JsonValue& default_language = require("default_language");
  if (!default_language.is_string()) {
    schema_error(text, source_name, default_language.offset,
                 "field \"default_language\" must be a string");
  }
  LocTable table;
  std::string default_lang_canonical;
  if (!try_normalize_language_tag(default_language.string_value,
                                  &default_lang_canonical)) {
    schema_error(text, source_name, default_language.offset,
                 "invalid default_language tag \"" +
                     default_language.string_value + "\"");
  }
  table.set_default_language(default_lang_canonical);

  bool has_declared_languages = false;
  std::set<std::string> declared;
  const JsonValue* languages = root.find("languages");
  if (languages != nullptr) {
    has_declared_languages = true;
    if (!languages->is_array()) {
      schema_error(text, source_name, languages->offset,
                   "field \"languages\" must be an array of strings");
    }
    for (const JsonValue& item : languages->array_items) {
      if (!item.is_string()) {
        schema_error(text, source_name, item.offset,
                     "field \"languages\" must contain only strings");
      }
      std::string canonical;
      if (!try_normalize_language_tag(item.string_value, &canonical)) {
        schema_error(text, source_name, item.offset,
                     "invalid language tag \"" + item.string_value +
                         "\" in \"languages\"");
      }
      if (!declared.insert(canonical).second) {
        schema_error(text, source_name, item.offset,
                     "duplicate language \"" + canonical + "\" in \"languages\"");
      }
      table.register_language(canonical);
    }
    if (declared.find(default_lang_canonical) == declared.end()) {
      schema_error(text, source_name, default_language.offset,
                   "default_language \"" + default_lang_canonical +
                       "\" is not listed in \"languages\"");
    }
  }

  // Validate entries first so fallback/declared-language checks can refer to
  // the languages actually used by entries.
  const JsonValue& entries = require("entries");
  if (!entries.is_object()) {
    schema_error(text, source_name, entries.offset,
                 "field \"entries\" must be an object");
  }
  for (const auto& key_member : entries.object_items) {
    const std::string& key = key_member.first;
    const JsonValue& value = key_member.second;
    const char* reason = key_error_reason(key);
    if (reason != nullptr) {
      schema_error(text, source_name, value.offset,
                   std::string(reason) + " (key \"" + key + "\")");
    }
    if (!value.is_object()) {
      schema_error(text, source_name, value.offset,
                   "entry \"" + key + "\" must be an object of language -> string");
    }
    LocEntry& entry = table.entries_[key];
    std::set<std::string> seen_languages;
    for (const auto& lang_member : value.object_items) {
      const std::string& raw_lang = lang_member.first;
      const JsonValue& text_value = lang_member.second;
      std::string canonical_lang;
      if (!try_normalize_language_tag(raw_lang, &canonical_lang)) {
        schema_error(text, source_name, text_value.offset,
                     "invalid language tag \"" + raw_lang + "\" in entry \"" +
                         key + "\"");
      }
      if (!seen_languages.insert(canonical_lang).second) {
        schema_error(text, source_name, text_value.offset,
                     "duplicate language \"" + canonical_lang +
                         "\" in entry \"" + key + "\"");
      }
      if (has_declared_languages &&
          declared.find(canonical_lang) == declared.end()) {
        schema_error(text, source_name, text_value.offset,
                     "language \"" + canonical_lang + "\" in entry \"" + key +
                         "\" is not listed in \"languages\"");
      }
      if (text_value.is_null()) {
        continue;  // null marks an explicitly missing translation
      }
      if (!text_value.is_string()) {
        schema_error(text, source_name, text_value.offset,
                     "translation for key \"" + key + "\" (" + canonical_lang +
                         ") must be a string or null");
      }
      entry.translations.emplace(canonical_lang, text_value.string_value);
      table.register_language(canonical_lang);
    }
  }

  const JsonValue* fallback = root.find("fallback");
  if (fallback != nullptr) {
    if (!fallback->is_object()) {
      schema_error(text, source_name, fallback->offset,
                   "field \"fallback\" must be an object");
    }
    for (const auto& fb_member : fallback->object_items) {
      const std::string& raw_base = fb_member.first;
      const JsonValue& chain_value = fb_member.second;
      std::string base;
      if (!try_normalize_language_tag(raw_base, &base)) {
        schema_error(text, source_name, chain_value.offset,
                     "invalid language tag \"" + raw_base + "\" in \"fallback\"");
      }
      if (!chain_value.is_array()) {
        schema_error(text, source_name, chain_value.offset,
                     "fallback chain for \"" + base +
                         "\" must be an array of language tags");
      }
      std::vector<std::string> chain;
      for (const JsonValue& target : chain_value.array_items) {
        if (!target.is_string()) {
          schema_error(text, source_name, target.offset,
                       "fallback chain for \"" + base +
                           "\" must contain only strings");
        }
        std::string canonical_target;
        if (!try_normalize_language_tag(target.string_value,
                                        &canonical_target)) {
          schema_error(text, source_name, target.offset,
                       "invalid fallback language tag \"" +
                           target.string_value + "\" for \"" + base + "\"");
        }
        if (has_declared_languages &&
            declared.find(canonical_target) == declared.end()) {
          schema_error(text, source_name, target.offset,
                       "fallback language \"" + canonical_target +
                           "\" for \"" + base + "\" is not listed in \"languages\"");
        }
        chain.push_back(canonical_target);
      }
      if (has_declared_languages && declared.find(base) == declared.end()) {
        schema_error(text, source_name, chain_value.offset,
                     "fallback base language \"" + base +
                         "\" is not listed in \"languages\"");
      }
      try {
        table.set_fallback(base, chain);
      } catch (const LocError& e) {
        schema_error(text, source_name, chain_value.offset, e.what());
      }
    }
  }
  return table;
}

LocTable LocTable::parse_compact_json(std::string_view text,
                                       const std::string& source_name) {
  JsonValue root;
  try {
    root = dg::text::parse_json(text, source_name);
  } catch (const JsonParseError& e) {
    throw LocError(e.what());
  }
  if (!root.is_object()) {
    schema_error(text, source_name, root.offset,
                 "top-level JSON value must be an object");
  }
  static const std::set<std::string> kAllowedTopLevel = {
      "format", "version", "default_language", "languages",
      "fallback", "strings", "entries", "metadata", "description"};
  for (const auto& member : root.object_items) {
    if (kAllowedTopLevel.find(member.first) == kAllowedTopLevel.end()) {
      schema_error(text, source_name, member.second.offset,
                   "unknown top-level field \"" + member.first + "\"");
    }
  }
  auto require = [&](const char* name) -> const JsonValue& {
    const JsonValue* v = root.find(name);
    if (v == nullptr) {
      schema_error(text, source_name, root.offset,
                   std::string("missing required field \"") + name + "\"");
    }
    return *v;
  };

  const JsonValue& format = require("format");
  if (!format.is_string() || format.string_value != "dg-loc-compact") {
    schema_error(text, source_name, format.offset,
                 "field \"format\" must be the string \"dg-loc-compact\"");
  }
  const JsonValue& version = require("version");
  if (!version.is_number() || version.number_value != 1.0) {
    schema_error(text, source_name, version.offset,
                 "field \"version\" must be the number 1");
  }
  const JsonValue& default_language = require("default_language");
  if (!default_language.is_string()) {
    schema_error(text, source_name, default_language.offset,
                 "field \"default_language\" must be a string");
  }
  LocTable table;
  std::string default_canonical;
  if (!try_normalize_language_tag(default_language.string_value,
                                  &default_canonical)) {
    schema_error(text, source_name, default_language.offset,
                 "invalid default_language tag \"" +
                     default_language.string_value + "\"");
  }
  table.set_default_language(default_canonical);

  const JsonValue& languages = require("languages");
  if (!languages.is_array()) {
    schema_error(text, source_name, languages.offset,
                 "field \"languages\" must be an array of strings");
  }
  std::vector<std::string> ordered_languages;
  std::set<std::string> declared;
  for (const JsonValue& item : languages.array_items) {
    if (!item.is_string()) {
      schema_error(text, source_name, item.offset,
                   "field \"languages\" must contain only strings");
    }
    std::string canonical;
    if (!try_normalize_language_tag(item.string_value, &canonical)) {
      schema_error(text, source_name, item.offset,
                   "invalid language tag \"" + item.string_value +
                       "\" in \"languages\"");
    }
    if (!declared.insert(canonical).second) {
      schema_error(text, source_name, item.offset,
                   "duplicate language \"" + canonical + "\" in \"languages\"");
    }
    ordered_languages.push_back(canonical);
    table.register_language(canonical);
  }
  if (declared.find(default_canonical) == declared.end()) {
    schema_error(text, source_name, default_language.offset,
                 "default_language \"" + default_canonical +
                     "\" is not listed in \"languages\"");
  }

  const JsonValue& strings = require("strings");
  if (!strings.is_array()) {
    schema_error(text, source_name, strings.offset,
                 "field \"strings\" must be an array of strings");
  }
  std::vector<std::string> string_pool;
  string_pool.reserve(strings.array_items.size());
  for (const JsonValue& item : strings.array_items) {
    if (!item.is_string()) {
      schema_error(text, source_name, item.offset,
                   "field \"strings\" must contain only strings");
    }
    if (!utf8_valid(item.string_value)) {
      schema_error(text, source_name, item.offset,
                   "string pool entry is not valid UTF-8");
    }
    string_pool.push_back(item.string_value);
  }

  const JsonValue& entries = require("entries");
  if (!entries.is_object()) {
    schema_error(text, source_name, entries.offset,
                 "field \"entries\" must be an object");
  }
  for (const auto& key_member : entries.object_items) {
    const std::string& key = key_member.first;
    const JsonValue& value = key_member.second;
    const char* reason = key_error_reason(key);
    if (reason != nullptr) {
      schema_error(text, source_name, value.offset,
                   std::string(reason) + " (key \"" + key + "\")");
    }
    if (!value.is_array()) {
      schema_error(text, source_name, value.offset,
                   "entry \"" + key +
                       "\" must be an array of string-pool indices aligned to \"languages\"");
    }
    if (value.array_items.size() != ordered_languages.size()) {
      schema_error(text, source_name, value.offset,
                   "entry \"" + key + "\" has " +
                       std::to_string(value.array_items.size()) +
                       " indices but \"languages\" has " +
                       std::to_string(ordered_languages.size()));
    }
    LocEntry& entry = table.entries_[key];
    for (size_t i = 0; i < ordered_languages.size(); ++i) {
      const JsonValue& item = value.array_items[i];
      if (!item.is_number()) {
        schema_error(text, source_name, item.offset,
                     "entry \"" + key +
                         "\" must contain only integer string-pool indices or -1");
      }
      const double number = item.number_value;
      if (!std::isfinite(number) || std::floor(number) != number) {
        schema_error(text, source_name, item.offset,
                     "entry \"" + key +
                         "\" must contain only integer string-pool indices or -1");
      }
      if (number == -1.0) {
        continue;  // missing translation
      }
      if (number < 0.0 ||
          number >= static_cast<double>(string_pool.size())) {
        schema_error(text, source_name, item.offset,
                     "entry \"" + key +
                         "\" string-pool index is out of range for " +
                         std::to_string(string_pool.size()) + " string(s)");
      }
      const size_t index = static_cast<size_t>(number);
      if (index >= string_pool.size()) {
        schema_error(text, source_name, item.offset,
                     "entry \"" + key + "\" index " +
                         std::to_string(index) + " is out of range for " +
                         std::to_string(string_pool.size()) + " string(s)");
      }
      entry.translations.emplace(ordered_languages[i], string_pool[index]);
      table.register_language(ordered_languages[i]);
    }
  }

  const JsonValue* fallback = root.find("fallback");
  if (fallback != nullptr) {
    if (!fallback->is_object()) {
      schema_error(text, source_name, fallback->offset,
                   "field \"fallback\" must be an object");
    }
    for (const auto& fb_member : fallback->object_items) {
      const std::string& raw_base = fb_member.first;
      const JsonValue& chain_value = fb_member.second;
      std::string base;
      if (!try_normalize_language_tag(raw_base, &base)) {
        schema_error(text, source_name, chain_value.offset,
                     "invalid language tag \"" + raw_base + "\" in \"fallback\"");
      }
      if (!chain_value.is_array()) {
        schema_error(text, source_name, chain_value.offset,
                     "fallback chain for \"" + base +
                         "\" must be an array of language tags");
      }
      std::vector<std::string> chain;
      for (const JsonValue& target : chain_value.array_items) {
        if (!target.is_string()) {
          schema_error(text, source_name, target.offset,
                       "fallback chain for \"" + base +
                           "\" must contain only strings");
        }
        std::string canonical_target;
        if (!try_normalize_language_tag(target.string_value,
                                        &canonical_target)) {
          schema_error(text, source_name, target.offset,
                       "invalid fallback language tag \"" +
                           target.string_value + "\" for \"" + base + "\"");
        }
        if (declared.find(canonical_target) == declared.end()) {
          schema_error(text, source_name, target.offset,
                       "fallback language \"" + canonical_target +
                           "\" for \"" + base + "\" is not listed in \"languages\"");
        }
        chain.push_back(canonical_target);
      }
      if (declared.find(base) == declared.end()) {
        schema_error(text, source_name, chain_value.offset,
                     "fallback base language \"" + base +
                         "\" is not listed in \"languages\"");
      }
      try {
        table.set_fallback(base, chain);
      } catch (const LocError& e) {
        schema_error(text, source_name, chain_value.offset, e.what());
      }
    }
  }
  return table;
}

LocTable LocTable::parse_csv(std::string_view text,
                             std::string_view default_language,
                             const std::string& source_name) {
  std::string default_canonical;
  if (!try_normalize_language_tag(default_language, &default_canonical)) {
    throw LocError("invalid default language tag \"" +
                   std::string(default_language) + "\"");
  }
  LocTable table;
  table.set_default_language(default_canonical);
  const std::vector<CsvRecord> records = parse_csv_records(text, source_name);
  if (records.empty()) {
    throw LocError("CSV table is empty (missing header row)", source_name, 1, 1);
  }
  const CsvRecord& header = records.front();
  if (header.fields.empty() || header.fields[0] != "key") {
    throw LocError("CSV header must start with the column \"key\"",
                   source_name, header.line, 1);
  }
  if (header.fields.size() < 2) {
    throw LocError("CSV header must contain at least one language column",
                   source_name, header.line, 1);
  }
  std::vector<std::string> column_languages;
  std::set<std::string> seen_languages;
  for (size_t i = 1; i < header.fields.size(); ++i) {
    const std::string& raw = header.fields[i];
    if (raw.empty()) {
      throw LocError("empty language column in CSV header", source_name,
                     header.line, 1);
    }
    std::string canonical;
    if (!try_normalize_language_tag(raw, &canonical)) {
      throw LocError("invalid language tag \"" + raw + "\" in CSV header",
                     source_name, header.line, 1);
    }
    if (!seen_languages.insert(canonical).second) {
      throw LocError("duplicate language column \"" + canonical +
                         "\" in CSV header",
                     source_name, header.line, 1);
    }
    column_languages.push_back(canonical);
    table.register_language(canonical);
  }
  for (size_t r = 1; r < records.size(); ++r) {
    const CsvRecord& record = records[r];
    if (record.fields.size() != header.fields.size()) {
      throw LocError("CSV row has " + std::to_string(record.fields.size()) +
                         " columns but header has " +
                         std::to_string(header.fields.size()),
                     source_name, record.line, 1);
    }
    const std::string& key = record.fields[0];
    const char* reason = key_error_reason(key);
    if (reason != nullptr) {
      throw LocError(std::string(reason) + " (key \"" + key + "\")",
                     source_name, record.line, 1);
    }
    if (table.has_key(key)) {
      throw LocError("duplicate key \"" + key + "\" in CSV", source_name,
                     record.line, 1);
    }
    LocEntry entry;
    for (size_t i = 1; i < header.fields.size(); ++i) {
      const std::string& cell = record.fields[i];
      if (cell.empty()) {
        continue;  // empty cell == missing translation
      }
      entry.translations.emplace(column_languages[i - 1], cell);
    }
    table.entries_.emplace(key, std::move(entry));
  }
  return table;
}

LocTable LocTable::load_json_file(const std::string& path) {
  return parse_json(read_text_file(path), path);
}

LocTable LocTable::load_compact_json_file(const std::string& path) {
  return parse_compact_json(read_text_file(path), path);
}

LocTable LocTable::load_csv_file(const std::string& path,
                                 std::string_view default_language) {
  return parse_csv(read_text_file(path), default_language, path);
}

LocTable LocTable::load_file(const std::string& path,
                             std::string_view default_language) {
  if (ends_with_ignore_case(path, ".csv")) {
    return load_csv_file(path, default_language);
  }
  return load_json_file(path);
}

std::string LocTable::to_json() const {
  std::string out;
  out += "{\n";
  out += "  \"format\": \"dg-loc\",\n";
  out += "  \"version\": 1,\n";
  out += "  \"default_language\": " + json_quote(default_language_) + ",\n";
  out += "  \"languages\": [\n";
  const std::vector<std::string>& langs = languages();
  for (size_t i = 0; i < langs.size(); ++i) {
    out += "    " + json_quote(langs[i]);
    out += (i + 1 < langs.size()) ? ",\n" : "\n";
  }
  out += "  ],\n";
  if (!fallbacks_.empty()) {
    out += "  \"fallback\": {\n";
    size_t fi = 0;
    for (const auto& kv : fallbacks_) {
      out += "    " + json_quote(kv.first) + ": [";
      for (size_t i = 0; i < kv.second.size(); ++i) {
        if (i > 0) {
          out += ", ";
        }
        out += json_quote(kv.second[i]);
      }
      out += "]";
      ++fi;
      out += (fi < fallbacks_.size()) ? ",\n" : "\n";
    }
    out += "  },\n";
  }
  out += "  \"entries\": {";
  if (!entries_.empty()) {
    out += "\n";
  }
  size_t ei = 0;
  for (const auto& kv : entries_) {
    out += "    " + json_quote(kv.first) + ": {";
    if (!kv.second.translations.empty()) {
      out += "\n";
    }
    size_t ti = 0;
    for (const auto& tr : kv.second.translations) {
      out += "      " + json_quote(tr.first) + ": " + json_quote(tr.second);
      ++ti;
      out += (ti < kv.second.translations.size()) ? ",\n" : "\n";
    }
    out += kv.second.translations.empty() ? "}" : "    }";
    ++ei;
    out += (ei < entries_.size()) ? ",\n" : "\n";
  }
  if (!entries_.empty()) {
    out += "  ";
  }
  out += "}\n";
  out += "}\n";
  return out;
}

std::string LocTable::to_compact_json() const {
  const std::vector<std::string>& langs = languages();
  std::vector<std::string> pool;
  std::map<std::string, size_t> pool_index;
  for (const auto& kv : entries_) {
    for (const auto& tr : kv.second.translations) {
      if (pool_index.find(tr.second) == pool_index.end()) {
        const size_t index = pool.size();
        pool.push_back(tr.second);
        pool_index.emplace(tr.second, index);
      }
    }
  }

  std::string out;
  out += "{\n";
  out += "  \"format\": \"dg-loc-compact\",\n";
  out += "  \"version\": 1,\n";
  out += "  \"default_language\": " + json_quote(default_language_) + ",\n";
  out += "  \"languages\": [";
  for (size_t i = 0; i < langs.size(); ++i) {
    if (i > 0) {
      out += ", ";
    }
    out += json_quote(langs[i]);
  }
  out += "],\n";
  if (!fallbacks_.empty()) {
    out += "  \"fallback\": {\n";
    size_t fi = 0;
    for (const auto& kv : fallbacks_) {
      out += "    " + json_quote(kv.first) + ": [";
      for (size_t i = 0; i < kv.second.size(); ++i) {
        if (i > 0) {
          out += ", ";
        }
        out += json_quote(kv.second[i]);
      }
      out += "]";
      ++fi;
      out += (fi < fallbacks_.size()) ? ",\n" : "\n";
    }
    out += "  },\n";
  }
  if (pool.empty()) {
    out += "  \"strings\": [],\n";
  } else {
    out += "  \"strings\": [\n";
    for (size_t i = 0; i < pool.size(); ++i) {
      out += "    " + json_quote(pool[i]);
      out += (i + 1 < pool.size()) ? ",\n" : "\n";
    }
    out += "  ],\n";
  }
  out += "  \"entries\": {";
  if (!entries_.empty()) {
    out += "\n";
  }
  size_t ei = 0;
  for (const auto& kv : entries_) {
    out += "    " + json_quote(kv.first) + ": [";
    for (size_t i = 0; i < langs.size(); ++i) {
      if (i > 0) {
        out += ", ";
      }
      auto tr = kv.second.translations.find(langs[i]);
      if (tr == kv.second.translations.end()) {
        out += "-1";
      } else {
        out += std::to_string(pool_index.at(tr->second));
      }
    }
    out += "]";
    ++ei;
    out += (ei < entries_.size()) ? ",\n" : "\n";
  }
  if (!entries_.empty()) {
    out += "  ";
  }
  out += "}\n";
  out += "}\n";
  return out;
}

std::string LocTable::to_csv() const {
  std::vector<std::string> langs = languages();
  // Default language first, then remaining languages sorted.
  std::vector<std::string> columns;
  if (std::find(langs.begin(), langs.end(), default_language_) != langs.end()) {
    columns.push_back(default_language_);
  }
  for (const std::string& lang : langs) {
    if (lang != default_language_) {
      columns.push_back(lang);
    }
  }
  std::string out;
  out += "key";
  for (const std::string& col : columns) {
    out += ',';
    out += csv_escape(col);
  }
  out += '\n';
  for (const auto& kv : entries_) {
    out += csv_escape(kv.first);
    for (const std::string& col : columns) {
      out += ',';
      auto it = kv.second.translations.find(col);
      if (it != kv.second.translations.end()) {
        out += csv_escape(it->second);
      }
    }
    out += '\n';
  }
  return out;
}

bool LocTable::operator==(const LocTable& other) const {
  return default_language_ == other.default_language_ &&
         entries_ == other.entries_ && fallbacks_ == other.fallbacks_ &&
         languages() == other.languages();
}

}  // namespace dg::text
