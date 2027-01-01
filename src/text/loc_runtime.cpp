#include "src/text/loc_runtime.h"

#include <functional>
#include <set>

namespace dg::text {
namespace {

// Validates and canonicalises option fallback chains via LocTable::set_fallback
// (which rejects malformed tags, duplicates, self references and cycles).
std::map<std::string, std::vector<std::string>> canonical_option_fallbacks(
    const std::map<std::string, std::vector<std::string>>& raw) {
  LocTable scratch;
  for (const auto& kv : raw) {
    scratch.set_fallback(kv.first, kv.second);
  }
  return scratch.fallbacks();
}

}  // namespace

Localizer::Localizer(const LocalizerOptions& options) : options_(options) {
  if (!options_.default_language.empty()) {
    options_.default_language =
        normalize_language_tag(options_.default_language);
  }
  option_fallbacks_ = canonical_option_fallbacks(options_.fallbacks);
  options_.fallbacks.clear();
}

const std::string& Localizer::default_language() const {
  if (!options_.default_language.empty()) {
    return options_.default_language;
  }
  if (!adopted_default_.empty()) {
    return adopted_default_;
  }
  static const std::string kFallbackDefault = "en";
  return kFallbackDefault;
}

void Localizer::add_table(const LocTable& table, DuplicatePolicy duplicates,
                          const std::string& source) {
  if (!has_table_) {
    has_table_ = true;
    if (options_.default_language.empty()) {
      adopted_default_ = table.default_language();
      table_.set_default_language(adopted_default_);
    } else {
      table_.set_default_language(options_.default_language);
    }
  }
  // Merge into the localizer table. A table with duplicate default language
  // metadata is not an error: the localizer's default stays authoritative.
  table_.merge(table, duplicates, source);
  bare_aliases_dirty_ = true;
}

bool Localizer::has_key(std::string_view key) const {
  if (table_.has_key(key)) {
    return true;
  }
  if (!options_.resolve_bare_keys) {
    return false;
  }
  return table_.has_key(resolve_key(key));
}

void Localizer::rebuild_bare_aliases() const {
  bare_aliases_.clear();
  for (const auto& kv : table_.entries()) {
    const std::string& full = kv.first;
    const size_t dot = full.find('.');
    if (dot == std::string::npos || dot + 1 >= full.size()) {
      continue;
    }
    const std::string bare = full.substr(dot + 1);
    auto inserted = bare_aliases_.emplace(bare, full);
    if (!inserted.second) {
      // Ambiguous bare suffix: disable resolution for this suffix.
      inserted.first->second.clear();
    }
  }
  bare_aliases_dirty_ = false;
}

std::string Localizer::resolve_key(std::string_view key) const {
  if (!options_.resolve_bare_keys || key.empty() ||
      key.find('.') != std::string_view::npos || table_.has_key(key)) {
    return std::string(key);
  }
  if (bare_aliases_dirty_) {
    rebuild_bare_aliases();
  }
  auto it = bare_aliases_.find(std::string(key));
  if (it != bare_aliases_.end() && !it->second.empty()) {
    return it->second;
  }
  return std::string(key);
}

void Localizer::load_json(std::string_view text, const std::string& source,
                          DuplicatePolicy duplicates) {
  LocTable table = LocTable::parse_json(text, source);
  add_table(table, duplicates, source);
}

void Localizer::load_csv(std::string_view text, const std::string& source,
                         DuplicatePolicy duplicates,
                         std::string_view default_language) {
  std::string table_default;
  if (!default_language.empty()) {
    table_default = std::string(default_language);
  } else if (!options_.default_language.empty()) {
    table_default = options_.default_language;
  } else if (has_table_) {
    table_default = this->default_language();
  }
  // Note: when still empty, LocTable::parse_csv defaults to "en".
  LocTable table = LocTable::parse_csv(text, table_default, source);
  add_table(table, duplicates, source);
}

void Localizer::load_json_file(const std::string& path,
                               DuplicatePolicy duplicates) {
  LocTable table = LocTable::load_json_file(path);
  add_table(table, duplicates, path);
}

void Localizer::load_compact_json(std::string_view text,
                                  const std::string& source,
                                  DuplicatePolicy duplicates) {
  LocTable table = LocTable::parse_compact_json(text, source);
  add_table(table, duplicates, source);
}

void Localizer::load_compact_json_file(const std::string& path,
                                       DuplicatePolicy duplicates) {
  LocTable table = LocTable::load_compact_json_file(path);
  add_table(table, duplicates, path);
}

void Localizer::load_csv_file(const std::string& path,
                              DuplicatePolicy duplicates,
                              std::string_view default_language) {
  std::string table_default;
  if (!default_language.empty()) {
    table_default = std::string(default_language);
  } else if (!options_.default_language.empty()) {
    table_default = options_.default_language;
  } else if (has_table_) {
    table_default = this->default_language();
  }
  LocTable table = LocTable::load_csv_file(path, table_default);
  add_table(table, duplicates, path);
}

std::vector<std::string> Localizer::lookup_chain(
    std::string_view language) const {
  const std::string& def = default_language();
  std::string requested;
  bool requested_valid = false;
  if (language.empty()) {
    requested = def;
    requested_valid = true;
  } else {
    requested_valid = try_normalize_language_tag(language, &requested);
    if (!requested_valid) {
      requested = def;
    }
  }

  std::vector<std::string> chain;
  std::set<std::string> seen;
  std::set<std::string> expanded;

  std::function<void(const std::string&)> append_fallbacks =
      [&](const std::string& tag) {
        if (!expanded.insert(tag).second) {
          return;
        }
        const std::map<std::string, std::vector<std::string>>* sources[2] = {
            &option_fallbacks_, &table_.fallbacks()};
        for (const auto* source : sources) {
          auto it = source->find(tag);
          if (it == source->end()) {
            continue;
          }
          for (const std::string& target : it->second) {
            if (seen.insert(target).second) {
              chain.push_back(target);
            }
            append_fallbacks(target);
          }
        }
      };
  auto add_tag = [&](const std::string& tag) {
    if (seen.insert(tag).second) {
      chain.push_back(tag);
    }
    append_fallbacks(tag);
  };

  for (const std::string& tag : language_truncation_chain(requested)) {
    add_tag(tag);
  }
  // Always append the default language chain last so it acts as the final
  // safety net even when `requested` was an unknown or invalid language.
  for (const std::string& tag : language_truncation_chain(def)) {
    add_tag(tag);
  }
  return chain;
}

LookupResult Localizer::lookup(std::string_view key,
                               std::string_view language) const {
  LookupResult result;
  result.key = std::string(key);
  result.resolved_key = resolve_key(key);
  std::string requested_canonical;
  if (language.empty()) {
    result.requested_language = default_language();
  } else if (try_normalize_language_tag(language, &requested_canonical)) {
    result.requested_language = requested_canonical;
  } else {
    result.requested_language = std::string(language);
  }

  const std::vector<std::string> chain = lookup_chain(language);
  for (size_t i = 0; i < chain.size(); ++i) {
    const std::string* text =
        table_.find_translation(result.resolved_key, chain[i]);
    if (text != nullptr) {
      result.found = true;
      result.resolved_language = chain[i];
      result.text = *text;
      result.fallback_index = i;
      return result;
    }
  }
  result.found = false;
  if (options_.missing_policy == MissingKeyPolicy::ReturnKey) {
    result.text = std::string(key);
  } else {
    result.text.clear();
  }
  if (options_.record_missing_keys) {
    missing_keys_.insert(std::string(key));
  }
  return result;
}

FormatKeyResult Localizer::format_key(std::string_view key,
                                      const FormatArgs& args,
                                      std::string_view language,
                                      const FormatOptions& format_options) const {
  FormatKeyResult result;
  result.lookup = lookup(key, language);
  if (!result.lookup.found) {
    result.format.ok = true;
    result.format.text = result.lookup.text;
    return result;
  }
  result.format = format_text(result.lookup.text, args, format_options);
  return result;
}

}  // namespace dg::text
