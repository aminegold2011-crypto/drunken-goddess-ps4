#include "loc_ui/loc_ui_runtime.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <fstream>
#include <limits>
#include <set>
#include <sstream>
#include <stdexcept>
#include <utility>

#include "src/text/json_lite.h"
#include "src/text/loc_formatter.h"
#include "src/text/loc_language.h"
#include "src/text/utf8.h"

namespace dg::loc_ui {
namespace {

using dg::text::JsonValue;

// ---------------------------------------------------------------------------
// Generic filesystem / string helpers
// ---------------------------------------------------------------------------

bool read_file(const std::string& path, std::string* out) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    return false;
  }
  std::ostringstream buffer;
  buffer << in.rdbuf();
  if (!in.good() && !in.eof()) {
    return false;
  }
  *out = buffer.str();
  return true;
}

bool file_exists(const std::string& path) {
  std::ifstream in(path, std::ios::binary);
  return in.good();
}

bool file_size(const std::string& path, uint64_t* out) {
  std::ifstream in(path, std::ios::binary | std::ios::ate);
  if (!in) {
    return false;
  }
  const std::streampos end = in.tellg();
  if (end < 0) {
    return false;
  }
  *out = static_cast<uint64_t>(end);
  return true;
}

bool is_absolute_path(const std::string& path) {
  if (path.empty()) {
    return false;
  }
  if (path[0] == '/' || path[0] == '\\') {
    return true;
  }
  return path.size() >= 2 && std::isalpha(static_cast<unsigned char>(path[0])) &&
         path[1] == ':';
}

std::string resolve_under(const std::string& root, const std::string& path) {
  if (root.empty() || path.empty() || is_absolute_path(path)) {
    return path;
  }
  if (root.back() == '/' || root.back() == '\\') {
    return root + path;
  }
  return root + "/" + path;
}

std::string ascii_lower(std::string value) {
  for (char& c : value) {
    if (c >= 'A' && c <= 'Z') {
      c = static_cast<char>(c - 'A' + 'a');
    }
  }
  return value;
}

std::string normalize_tag_or_raw(const std::string& value) {
  std::string normalized;
  if (dg::text::try_normalize_language_tag(value, &normalized)) {
    return normalized;
  }
  return value;
}

bool utf8_append_checked(std::string& out, char32_t cp) {
  if (cp > 0x10FFFF || (cp >= 0xD800 && cp <= 0xDFFF)) {
    return false;
  }
  dg::text::utf8_append(out, cp);
  return true;
}

bool is_printable_codepoint(uint32_t cp) {
  if (cp < 0x20 || cp == 0x7F) {
    return false;
  }
  if (cp >= 0x80 && cp <= 0x9F) {
    return false;
  }
  return true;
}

const UiLanguage* find_ui_by_id(const std::vector<UiLanguage>& languages,
                                std::string_view id) {
  for (const UiLanguage& lang : languages) {
    if (lang.id == id) {
      return &lang;
    }
  }
  return nullptr;
}

const UiLanguage* find_ui_by_table(const std::vector<UiLanguage>& languages,
                                   std::string_view table_code) {
  const std::string wanted = normalize_tag_or_raw(std::string(table_code));
  for (const UiLanguage& lang : languages) {
    if (normalize_tag_or_raw(lang.table_code) == wanted) {
      return &lang;
    }
  }
  return nullptr;
}

// ---------------------------------------------------------------------------
// Strict JSON extraction helpers
// ---------------------------------------------------------------------------

const JsonValue& require_member(const JsonValue& object, std::string_view key,
                                const std::string& source) {
  if (!object.is_object()) {
    throw std::runtime_error(source + ": expected JSON object");
  }
  const JsonValue* value = object.find(key);
  if (value == nullptr) {
    throw std::runtime_error(source + ": missing field \"" +
                             std::string(key) + "\"");
  }
  return *value;
}

std::string require_string(const JsonValue& object, std::string_view key,
                           const std::string& source) {
  const JsonValue& value = require_member(object, key, source);
  if (!value.is_string()) {
    throw std::runtime_error(source + ": field \"" + std::string(key) +
                             "\" must be a string");
  }
  return value.string_value;
}

std::string optional_string(const JsonValue& object, std::string_view key,
                            const std::string& source,
                            const std::string& fallback = {}) {
  if (!object.is_object()) {
    throw std::runtime_error(source + ": expected JSON object");
  }
  const JsonValue* value = object.find(key);
  if (value == nullptr || value->is_null()) {
    return fallback;
  }
  if (!value->is_string()) {
    throw std::runtime_error(source + ": field \"" + std::string(key) +
                             "\" must be a string");
  }
  return value->string_value;
}

bool require_bool(const JsonValue& object, std::string_view key,
                  const std::string& source) {
  const JsonValue& value = require_member(object, key, source);
  if (!value.is_bool()) {
    throw std::runtime_error(source + ": field \"" + std::string(key) +
                             "\" must be a boolean");
  }
  return value.bool_value;
}

uint64_t require_uint(const JsonValue& object, std::string_view key,
                      const std::string& source) {
  const JsonValue& value = require_member(object, key, source);
  if (!value.is_number()) {
    throw std::runtime_error(source + ": field \"" + std::string(key) +
                             "\" must be an integer");
  }
  const double d = value.number_value;
  if (!(d >= 0.0) || d > 9007199254740992.0 || std::floor(d) != d) {
    throw std::runtime_error(source + ": field \"" + std::string(key) +
                             "\" must be a non-negative integer");
  }
  return static_cast<uint64_t>(d);
}

uint64_t optional_uint(const JsonValue& object, std::string_view key,
                       const std::string& source, uint64_t fallback) {
  if (!object.is_object()) {
    return fallback;
  }
  const JsonValue* value = object.find(key);
  if (value == nullptr || value->is_null()) {
    return fallback;
  }
  if (!value->is_number()) {
    throw std::runtime_error(source + ": field \"" + std::string(key) +
                             "\" must be an integer");
  }
  const double d = value->number_value;
  if (!(d >= 0.0) || d > 9007199254740992.0 || std::floor(d) != d) {
    throw std::runtime_error(source + ": field \"" + std::string(key) +
                             "\" must be a non-negative integer");
  }
  return static_cast<uint64_t>(d);
}

int require_int(const JsonValue& object, std::string_view key,
                const std::string& source) {
  const JsonValue& value = require_member(object, key, source);
  if (!value.is_number()) {
    throw std::runtime_error(source + ": field \"" + std::string(key) +
                             "\" must be an integer");
  }
  const double d = value.number_value;
  if (std::floor(d) != d || d < -2147483648.0 || d > 2147483647.0) {
    throw std::runtime_error(source + ": field \"" + std::string(key) +
                             "\" must be a 32-bit integer");
  }
  return static_cast<int>(d);
}

std::vector<std::string> parse_string_array(const JsonValue& object,
                                            std::string_view key,
                                            const std::string& source) {
  const JsonValue& value = require_member(object, key, source);
  if (!value.is_array()) {
    throw std::runtime_error(source + ": field \"" + std::string(key) +
                             "\" must be an array");
  }
  std::vector<std::string> out;
  for (const JsonValue& item : value.array_items) {
    if (!item.is_string()) {
      throw std::runtime_error(source + ": field \"" + std::string(key) +
                               "\" must contain only strings");
    }
    out.push_back(item.string_value);
  }
  return out;
}

std::map<std::string, std::vector<std::string>> parse_string_list_map(
    const JsonValue& object, std::string_view key, const std::string& source) {
  const JsonValue& value = require_member(object, key, source);
  if (!value.is_object()) {
    throw std::runtime_error(source + ": field \"" + std::string(key) +
                             "\" must be an object");
  }
  std::map<std::string, std::vector<std::string>> out;
  for (const auto& kv : value.object_items) {
    if (!kv.second.is_array()) {
      throw std::runtime_error(source + ": field \"" + std::string(key) +
                               "." + kv.first + "\" must be an array");
    }
    std::string canonical_key;
    if (!dg::text::try_normalize_language_tag(kv.first, &canonical_key)) {
      throw std::runtime_error(source + ": invalid language tag \"" + kv.first +
                               "\" in " + std::string(key));
    }
    std::vector<std::string> targets;
    for (const JsonValue& item : kv.second.array_items) {
      if (!item.is_string()) {
        throw std::runtime_error(source + ": field \"" + std::string(key) +
                                 "." + kv.first + "\" must contain only strings");
      }
      std::string target;
      if (!dg::text::try_normalize_language_tag(item.string_value, &target)) {
        throw std::runtime_error(source + ": invalid fallback tag \"" +
                                 item.string_value + "\" in " +
                                 std::string(key));
      }
      targets.push_back(target);
    }
    if (!out.emplace(canonical_key, std::move(targets)).second) {
      throw std::runtime_error(source + ": duplicate language \"" +
                               canonical_key + "\" in " + std::string(key));
    }
  }
  return out;
}

// ---------------------------------------------------------------------------
// Localization index parsing
// ---------------------------------------------------------------------------

bool parse_index_json(std::string_view json, const std::string& source,
                      LocalizationIndex* out, std::string* error) {
  if (out == nullptr) {
    if (error != nullptr) {
      *error = "LocalizationIndex::load_json: null output";
    }
    return false;
  }
  try {
    const JsonValue root = dg::text::parse_json(json, source);
    if (!root.is_object()) {
      throw std::runtime_error(source + ": root must be a JSON object");
    }
    LocalizationIndex idx;
    idx.schema = require_string(root, "schema", source);
    if (idx.schema != "dg.localization.index/1") {
      throw std::runtime_error(source + ": unsupported schema \"" + idx.schema +
                               "\"");
    }
    idx.producer = optional_string(root, "producer", source);
    idx.default_language =
        normalize_tag_or_raw(require_string(root, "default_language", source));

    // Table languages.
    for (std::string& lang :
         parse_string_array(root, "languages", source)) {
      std::string canonical;
      if (!dg::text::try_normalize_language_tag(lang, &canonical)) {
        throw std::runtime_error(source + ": invalid language tag \"" + lang +
                                 "\" in languages");
      }
      idx.table_languages.push_back(canonical);
    }
    if (idx.table_languages.empty()) {
      throw std::runtime_error(source + ": languages must not be empty");
    }

    // Language aliases (normalized alias -> canonical table code).
    if (const JsonValue* aliases = root.find("language_aliases")) {
      if (!aliases->is_object()) {
        throw std::runtime_error(source +
                                 ": language_aliases must be an object");
      }
      for (const auto& kv : aliases->object_items) {
        if (!kv.second.is_string()) {
          throw std::runtime_error(source +
                                   ": language_aliases values must be strings");
        }
        std::string alias_key;
        if (!dg::text::try_normalize_language_tag(kv.first, &alias_key)) {
          throw std::runtime_error(source + ": invalid alias tag \"" + kv.first +
                                   "\" in language_aliases");
        }
        std::string alias_value = kv.second.string_value;
        std::string alias_target;
        if (dg::text::try_normalize_language_tag(alias_value, &alias_target)) {
          alias_value = alias_target;
        }
        if (!idx.language_aliases.emplace(alias_key, alias_value).second) {
          throw std::runtime_error(source + ": duplicate alias \"" + alias_key +
                                   "\"");
        }
      }
    }

    // UI languages.
    const JsonValue& ui_langs = require_member(root, "ui_languages", source);
    if (!ui_langs.is_array()) {
      throw std::runtime_error(source + ": ui_languages must be an array");
    }
    std::set<int> seen_orders;
    std::set<std::string> seen_ids;
    std::set<std::string> seen_keys;
    for (const JsonValue& item : ui_langs.array_items) {
      if (!item.is_object()) {
        throw std::runtime_error(source +
                                 ": ui_languages entries must be objects");
      }
      UiLanguage lang;
      lang.id = require_string(item, "id", source);
      lang.key = require_string(item, "key", source);
      lang.order = require_int(item, "order", source);
      lang.ui_label = require_string(item, "ui_label", source);
      lang.supported_language_culture =
          require_string(item, "supported_language_culture", source);
      lang.analysis_id = optional_string(item, "analysis_id", source);
      if (lang.id.empty() || lang.key.empty()) {
        throw std::runtime_error(source +
                                 ": ui_languages id and key must be non-empty");
      }
      const size_t dot = lang.key.find('.');
      lang.bare_key = dot == std::string::npos ? lang.key : lang.key.substr(dot + 1);
      if (lang.bare_key.empty()) {
        throw std::runtime_error(source + ": empty bare key for \"" + lang.key +
                                 "\"");
      }
      if (!seen_ids.insert(lang.id).second) {
        throw std::runtime_error(source + ": duplicate UI language id \"" +
                                 lang.id + "\"");
      }
      if (!seen_keys.insert(lang.key).second) {
        throw std::runtime_error(source + ": duplicate UI label key \"" +
                                 lang.key + "\"");
      }
      if (!seen_orders.insert(lang.order).second) {
        throw std::runtime_error(source + ": duplicate ui_languages order");
      }
      // Table code: apply the declared alias (es-ES -> es) to the culture.
      std::string culture_tag =
          normalize_tag_or_raw(lang.supported_language_culture);
      std::string table_code = culture_tag;
      const auto alias_it = idx.language_aliases.find(culture_tag);
      if (alias_it != idx.language_aliases.end()) {
        table_code = alias_it->second;
      }
      lang.table_code = normalize_tag_or_raw(table_code);
      idx.ui_languages.push_back(std::move(lang));
    }
    if (idx.ui_languages.empty()) {
      throw std::runtime_error(source + ": ui_languages must not be empty");
    }
    std::sort(idx.ui_languages.begin(), idx.ui_languages.end(),
              [](const UiLanguage& a, const UiLanguage& b) {
                return a.order < b.order;
              });
    for (size_t i = 0; i < idx.ui_languages.size(); ++i) {
      if (idx.ui_languages[i].order != static_cast<int>(i)) {
        throw std::runtime_error(source +
                                 ": ui_languages order must be contiguous from 0");
      }
    }
    std::set<std::string> table_set(idx.table_languages.begin(),
                                    idx.table_languages.end());
    std::set<std::string> ui_table_codes;
    for (const UiLanguage& lang : idx.ui_languages) {
      if (table_set.find(lang.table_code) == table_set.end()) {
        throw std::runtime_error(source + ": UI language \"" + lang.id +
                                 "\" table code \"" + lang.table_code +
                                 "\" is not in languages");
      }
      if (!ui_table_codes.insert(lang.table_code).second) {
        throw std::runtime_error(source + ": duplicate table code \"" +
                                 lang.table_code + "\" among ui_languages");
      }
    }
    if (ui_table_codes != table_set) {
      throw std::runtime_error(source +
                               ": ui_languages table codes do not cover languages");
    }
    if (find_ui_by_table(idx.ui_languages, idx.default_language) == nullptr &&
        find_ui_by_id(idx.ui_languages, idx.default_language) == nullptr) {
      throw std::runtime_error(source + ": default_language \"" +
                               idx.default_language +
                               "\" is not a supported UI language");
    }

    // Fallback map and precomputed lookup chains.
    const JsonValue& fallback = require_member(root, "fallback", source);
    if (!fallback.is_object()) {
      throw std::runtime_error(source + ": fallback must be an object");
    }
    const std::string fallback_default =
        normalize_tag_or_raw(require_string(fallback, "default", source));
    if (fallback_default != idx.default_language) {
      throw std::runtime_error(source +
                               ": fallback.default differs from default_language");
    }
    idx.fallback_map = parse_string_list_map(fallback, "map", source);
    idx.lookup_chains = parse_string_list_map(fallback, "lookup_chains", source);
    for (UiLanguage& lang : idx.ui_languages) {
      const auto mit = idx.fallback_map.find(lang.table_code);
      if (mit != idx.fallback_map.end()) {
        lang.fallback_targets = mit->second;
      }
      const auto cit = idx.lookup_chains.find(lang.table_code);
      if (cit == idx.lookup_chains.end()) {
        throw std::runtime_error(source + ": lookup_chains missing table code \"" +
                                 lang.table_code + "\"");
      }
      lang.lookup_chain = cit->second;
    }

    // Totals.
    const JsonValue& totals = require_member(root, "totals", source);
    if (!totals.is_object()) {
      throw std::runtime_error(source + ": totals must be an object");
    }
    idx.keys = require_uint(totals, "keys", source);
    idx.languages = require_uint(totals, "languages", source);
    idx.values = require_uint(totals, "values", source);
    idx.tables = require_uint(totals, "tables", source);
    idx.namespaces = require_uint(totals, "namespaces", source);
    idx.characters = require_uint(totals, "characters", source);
    idx.unique_glyph_codepoints =
        require_uint(totals, "unique_glyph_codepoints", source);
    idx.newline_occurrences =
        require_uint(totals, "newline_occurrences", source);
    idx.newline_values = require_uint(totals, "newline_values", source);

    // Coverage.
    const JsonValue& coverage = require_member(root, "coverage", source);
    if (!coverage.is_object()) {
      throw std::runtime_error(source + ": coverage must be an object");
    }
    idx.coverage_complete = require_bool(coverage, "complete", source);
    idx.coverage_slots = require_uint(coverage, "slots", source);
    idx.coverage_present = require_uint(coverage, "present", source);
    idx.coverage_missing = require_uint(coverage, "missing", source);
    idx.coverage_empty = require_uint(coverage, "empty", source);

    // Placeholders.
    const JsonValue& placeholders = require_member(root, "placeholders", source);
    if (!placeholders.is_object()) {
      throw std::runtime_error(source + ": placeholders must be an object");
    }
    idx.placeholder_key_list =
        parse_string_array(placeholders, "keys", source);
    idx.placeholder_tokens =
        parse_string_array(placeholders, "tokens", source);
    idx.placeholder_values =
        require_uint(placeholders, "value_count", source);
    idx.placeholder_keys = idx.placeholder_key_list.size();

    // Artifact (data/localization/localization.json metadata).
    const JsonValue& artifact = require_member(root, "artifact", source);
    if (!artifact.is_object()) {
      throw std::runtime_error(source + ": artifact must be an object");
    }
    idx.artifact_path = require_string(artifact, "path", source);
    idx.artifact_sha256 = require_string(artifact, "sha256", source);
    idx.artifact_bytes = require_uint(artifact, "bytes", source);
    idx.artifact_keys = require_uint(artifact, "keys", source);
    idx.artifact_values = require_uint(artifact, "values", source);
    idx.artifact_languages = require_uint(artifact, "languages", source);
    idx.artifact_fallback_entries =
        require_uint(artifact, "fallback_entries", source);

    // Validation flags.
    const JsonValue& validation = require_member(root, "validation", source);
    if (!validation.is_object()) {
      throw std::runtime_error(source + ": validation must be an object");
    }
    idx.validation_no_missing = require_bool(validation, "no_missing_entries", source);
    idx.validation_no_empty = require_bool(validation, "no_empty_entries", source);

    // Sources (optional array).
    if (const JsonValue* sources = root.find("sources")) {
      if (!sources->is_array()) {
        throw std::runtime_error(source + ": sources must be an array");
      }
      for (const JsonValue& item : sources->array_items) {
        if (!item.is_object()) {
          throw std::runtime_error(source + ": sources entries must be objects");
        }
        idx.source_paths.push_back(require_string(item, "path", source));
      }
    }

    // Anomaly counters (optional).
    if (const JsonValue* anomalies = root.find("anomalies")) {
      if (!anomalies->is_object()) {
        throw std::runtime_error(source + ": anomalies must be an object");
      }
      idx.trailing_whitespace_values =
          optional_uint(*anomalies, "trailing_whitespace_values", source, 0);
      idx.nfc_violations = optional_uint(*anomalies, "nfc_violations", source, 0);
    }

    idx.loaded = true;
    *out = std::move(idx);
    return true;
  } catch (const std::exception& e) {
    if (error != nullptr) {
      *error = e.what();
    }
    return false;
  }
}

}  // namespace

// ---------------------------------------------------------------------------
// LocalizationIndex static loaders
// ---------------------------------------------------------------------------

bool LocalizationIndex::load_json(std::string_view json,
                                  const std::string& source,
                                  LocalizationIndex* out, std::string* error) {
  return parse_index_json(json, source, out, error);
}

bool LocalizationIndex::load_file(const std::string& path, LocalizationIndex* out,
                                  std::string* error) {
  std::string text;
  if (!read_file(path, &text)) {
    if (error != nullptr) {
      *error = "cannot read localization index: " + path;
    }
    return false;
  }
  return parse_index_json(text, path, out, error);
}

const char* diagnostic_kind_name(DiagnosticKind kind) {
  switch (kind) {
    case DiagnosticKind::LanguageSelected: return "language_selected";
    case DiagnosticKind::LanguageFallback: return "language_fallback";
    case DiagnosticKind::BareKeyResolved: return "bare_key_resolved";
    case DiagnosticKind::MissingKey: return "missing_key";
    case DiagnosticKind::FormatError: return "format_error";
    case DiagnosticKind::PatchLoaded: return "patch_loaded";
  }
  return "unknown";
}

const char* glyph_outcome_name(GlyphOutcome outcome) {
  switch (outcome) {
    case GlyphOutcome::Direct: return "direct";
    case GlyphOutcome::Replacement: return "replacement";
    case GlyphOutcome::MissingBox: return "missing_box";
    case GlyphOutcome::Control: return "control";
    case GlyphOutcome::Failure: return "failure";
  }
  return "unknown";
}

// ---------------------------------------------------------------------------
// Private resolved stack records
// ---------------------------------------------------------------------------

struct LocUiRuntime::ResolvedStackFace {
  std::string id;
  const FontFaceInfo* info = nullptr;
  const AtlasFaceRecord* atlas_face = nullptr;
  const AtlasSizeRecord* size = nullptr;
  bool baked = false;   // atlas face record present
  bool usable = false;  // atlas face + glyph size record at snapped tier
};

struct LocUiRuntime::ResolvedStack {
  bool valid = false;
  std::string error;
  std::string role;
  std::string language_id;
  std::string table_code;
  std::string stack_key;
  int32_t requested_size_q4 = 0;
  int32_t snapped_size_q4 = 0;
  bool size_snapped = false;
  std::string primary_face;
  bool has_line_metrics = false;
  AtlasLineMetrics line;
  std::vector<ResolvedStackFace> faces;
  std::vector<size_t> usable_indices;
};

namespace {

LocUiRuntime::PlanSummary summarize_plan(const GlyphPlan& plan) {
  LocUiRuntime::PlanSummary summary;
  summary.valid = plan.valid;
  summary.requested_size_q4 = plan.requested_size_q4;
  summary.snapped_size_q4 = plan.snapped_size_q4;
  summary.codepoints = plan.total_codepoints();
  summary.direct = plan.direct;
  summary.replacement = plan.replacement;
  summary.missing_box = plan.missing_box;
  summary.control = plan.control;
  summary.failure = plan.failure;
  return summary;
}

}  // namespace

// ---------------------------------------------------------------------------
// Load / verify
// ---------------------------------------------------------------------------

bool LocUiRuntime::load(const RuntimeOptions& options, std::string* error) {
  loaded_ = false;
  diagnostics_.clear();
  selected_language_id_.clear();
  selected_table_code_.clear();
  options_ = options;
  index_ = LocalizationIndex{};
  localizer_ = dg::text::Localizer();
  fonts_ = FontCatalog{};
  atlas_ = AtlasManifest{};
  coverage_ = CoverageCrosscheck{};
  stats_ = DatasetStats{};
  stats_.coverage_match = true;

  const std::string index_path =
      resolve_under(options_.repo_root, options_.index_path);
  const std::string table_path =
      resolve_under(options_.repo_root, options_.table_path);
  const std::string font_manifest_path =
      resolve_under(options_.repo_root, options_.font_manifest_path);
  const std::string cmap_ranges_path =
      resolve_under(options_.repo_root, options_.cmap_ranges_path);
  const std::string atlas_manifest_path =
      resolve_under(options_.repo_root, options_.atlas_manifest_path);

  if (!LocalizationIndex::load_file(index_path, &index_, error)) {
    return false;
  }
  if (!fonts_.load_files(font_manifest_path, cmap_ranges_path, error)) {
    return false;
  }
  if (!AtlasManifest::load_file(atlas_manifest_path, &atlas_, error)) {
    return false;
  }

  try {
    dg::text::LocalizerOptions localizer_options;
    localizer_options.default_language = index_.default_language;
    localizer_options.missing_policy = options_.missing_policy;
    localizer_options.record_missing_keys = options_.record_missing_keys;
    localizer_options.resolve_bare_keys = options_.resolve_bare_keys;
    localizer_ = dg::text::Localizer(localizer_options);
    localizer_.load_json_file(table_path);
  } catch (const std::exception& e) {
    if (error != nullptr) {
      *error = std::string("failed to load localization table: ") + e.what();
    }
    return false;
  }

  // Mark loaded while verifying so stack_plan()/snap_size() can run against
  // the freshly populated index; cleared again on failure.
  loaded_ = true;
  if (options_.verify_dataset) {
    if (!verify_loaded_datasets(table_path, error)) {
      loaded_ = false;
      return false;
    }
  } else {
    std::string ignored;
    verify_loaded_datasets(table_path, &ignored);
  }

  const UiLanguage& def = default_language_info();
  selected_language_id_ = def.id;
  selected_table_code_ = def.table_code;
  return true;
}

bool LocUiRuntime::load_repo(const std::string& repo_root, std::string* error) {
  RuntimeOptions options;
  options.repo_root = repo_root;
  return load(options, error);
}

bool LocUiRuntime::verify_loaded_datasets(const std::string& table_path,
                                          std::string* error) {
  std::string first_error;
  auto fail = [&](const std::string& message) {
    if (first_error.empty()) {
      first_error = message;
    }
  };

  const auto& table = localizer_.table();
  const auto& entries = table.entries();

  if (index_.ui_languages.size() != 15) {
    fail("expected 15 UI languages, got " +
         std::to_string(index_.ui_languages.size()));
  }
  if (index_.table_languages.size() != 15) {
    fail("expected 15 table languages, got " +
         std::to_string(index_.table_languages.size()));
  }

  // Table vs index language set.
  std::vector<std::string> sorted_index_langs = index_.table_languages;
  std::sort(sorted_index_langs.begin(), sorted_index_langs.end());
  const std::vector<std::string>& table_langs = table.languages();
  if (sorted_index_langs != table_langs) {
    fail("index languages do not match localization table languages (index=" +
         std::to_string(sorted_index_langs.size()) + " table=" +
         std::to_string(table_langs.size()) + ")");
  }
  if (table.default_language() != index_.default_language) {
    fail("table default_language \"" + table.default_language() +
         "\" differs from index default \"" + index_.default_language + "\"");
  }

  // Table aggregate stats.
  uint64_t values = 0;
  uint64_t empty_values = 0;
  uint64_t characters = 0;
  uint64_t newlines = 0;
  std::set<uint32_t> printable;
  for (const auto& kv : entries) {
    for (const auto& translation : kv.second.translations) {
      ++values;
      const std::string& text = translation.second;
      if (text.empty()) {
        ++empty_values;
      }
      characters += dg::text::utf8_length(text);
      size_t pos = 0;
      while (pos < text.size()) {
        char32_t cp = 0;
        const bool ok = dg::text::utf8_next(text, pos, cp);
        (void)ok;
        const uint32_t u = static_cast<uint32_t>(cp);
        if (u == 0x0Au) {
          ++newlines;
        }
        if (is_printable_codepoint(u)) {
          printable.insert(u);
        }
      }
    }
  }
  stats_.table_keys = entries.size();
  stats_.table_values = values;
  stats_.table_languages = table_langs.size();
  stats_.empty_values = empty_values;
  stats_.characters = characters;
  stats_.newline_occurrences = newlines;
  stats_.printable_distinct_codepoints = printable.size();
  stats_.fallback_map_entries = table.fallbacks().size();

  if (stats_.table_keys != index_.keys) {
    fail("table key count " + std::to_string(stats_.table_keys) +
         " differs from index " + std::to_string(index_.keys));
  }
  if (stats_.table_values != index_.values) {
    fail("table value count " + std::to_string(stats_.table_values) +
         " differs from index " + std::to_string(index_.values));
  }
  if (stats_.table_languages != index_.languages) {
    fail("table language count differs from index.languages");
  }
  if (stats_.characters != index_.characters) {
    fail("table character count " + std::to_string(stats_.characters) +
         " differs from index " + std::to_string(index_.characters));
  }
  if (stats_.newline_occurrences != index_.newline_occurrences) {
    fail("table newline count differs from index");
  }
  if (stats_.empty_values != 0 || index_.coverage_empty != 0) {
    // The committed dataset has no empty values; record the mismatch but do
    // not treat empty values as a schema error when index agrees.
    if (stats_.empty_values != index_.coverage_empty) {
      fail("table empty value count differs from index.coverage.empty");
    }
  }
  if (!index_.coverage_complete) {
    fail("index coverage is not complete");
  }
  if (index_.coverage_slots != stats_.table_keys * stats_.table_languages ||
      index_.coverage_present != stats_.table_values ||
      index_.coverage_missing != 0) {
    fail("index coverage counters are inconsistent with the loaded table");
  }
  if (!index_.validation_no_missing || !index_.validation_no_empty) {
    fail("index validation flags report missing or empty entries");
  }
  if (index_.artifact_keys != stats_.table_keys ||
      index_.artifact_values != stats_.table_values ||
      index_.artifact_languages != stats_.table_languages) {
    fail("index artifact counters are inconsistent with the loaded table");
  }
  uint64_t table_bytes = 0;
  if (!file_size(table_path, &table_bytes)) {
    fail("cannot stat localization table file: " + table_path);
  } else {
    stats_.artifact_size_match = table_bytes == index_.artifact_bytes;
    if (!stats_.artifact_size_match) {
      fail("localization table size " + std::to_string(table_bytes) +
           " differs from index artifact bytes " +
           std::to_string(index_.artifact_bytes));
    }
  }

  // Fallback map agreement.
  stats_.fallback_map_match = table.fallbacks() == index_.fallback_map;
  if (!stats_.fallback_map_match) {
    fail("index fallback.map differs from Localizer table fallbacks");
  }

  // UI label agreement (every index ui_languages key resolves in its own
  // table language to ui_label).
  stats_.labels_match = true;
  for (const UiLanguage& lang : index_.ui_languages) {
    const dg::text::LookupResult result =
        localizer_.lookup(lang.key, lang.table_code);
    if (!result.found || result.resolved_language != lang.table_code ||
        result.fallback_index != 0 || result.text != lang.ui_label) {
      stats_.labels_match = false;
      fail("UI label mismatch for language \"" + lang.id + "\" key \"" +
           lang.key + "\"");
    }
  }

  // Lookup chains agreement.
  stats_.chains_match = true;
  for (const UiLanguage& lang : index_.ui_languages) {
    const std::vector<std::string> actual =
        localizer_.lookup_chain(lang.table_code);
    const auto expected_it = index_.lookup_chains.find(lang.table_code);
    if (expected_it == index_.lookup_chains.end() ||
        actual != expected_it->second) {
      stats_.chains_match = false;
      fail("lookup chain mismatch for language \"" + lang.id + "\"");
    }
  }

  // Font manifest mapping (order is the stable join key; ids differ only for
  // es/ES: index id "es" vs font manifest id "es-ES").
  FontCatalog& fonts_mut = fonts_;
  std::map<int, const FontLanguageInfo*> font_by_order;
  for (const FontLanguageInfo& font_lang : fonts_mut.languages()) {
    font_by_order[font_lang.order] = &font_lang;
  }
  if (fonts_mut.languages().size() != index_.ui_languages.size()) {
    fail("font manifest language count differs from localization index");
  }
  for (UiLanguage& lang : index_.ui_languages) {
    const auto it = font_by_order.find(lang.order);
    if (it == font_by_order.end()) {
      fail("font manifest has no language at order " +
           std::to_string(lang.order));
      continue;
    }
    const FontLanguageInfo& fl = *it->second;
    const std::string fl_table = normalize_tag_or_raw(fl.table_code);
    if (fl_table != normalize_tag_or_raw(lang.table_code)) {
      fail("font manifest language \"" + fl.id + "\" table code \"" +
           fl.table_code + "\" differs from index table code \"" +
           lang.table_code + "\"");
    }
    const std::string fl_id = normalize_tag_or_raw(fl.id);
    const std::string ui_id = normalize_tag_or_raw(lang.id);
    const std::string culture =
        normalize_tag_or_raw(lang.supported_language_culture);
    if (fl_id != ui_id && fl_id != culture) {
      fail("font manifest language id \"" + fl.id +
           "\" does not match index id/culture for \"" + lang.id + "\"");
    }
    lang.font_language_id = fl.id;
    lang.stack_key = fl.stack_key;
    lang.has_composite_culture = fl.has_composite_culture;
    lang.composite_culture = fl.composite_culture;
    lang.smoke_text = fl.smoke_text;
    if (lang.stack_key.empty()) {
      fail("font manifest language \"" + fl.id + "\" has empty stack_key");
    }
    if (lang.smoke_text.empty()) {
      fail("font manifest language \"" + fl.id + "\" has empty smoke_text");
    }
  }

  // Atlas/catalog accounting and stack plan validation.
  stats_.atlas_faces_baked = atlas_.faces().size();
  stats_.atlas_faces_unbaked = atlas_.unbaked_faces().size();
  stats_.atlas_size_records = 0;
  stats_.atlas_glyph_records = 0;
  stats_.atlas_nonempty_glyphs = 0;
  stats_.atlas_kerning_pairs = 0;
  for (const auto& kv : atlas_.faces()) {
    const AtlasFaceRecord& face = kv.second;
    if (fonts_mut.find_face(face.id) == nullptr) {
      fail("atlas face \"" + face.id + "\" is missing from font manifest");
    }
    if (atlas_.unbaked_faces().count(face.id) != 0) {
      fail("face \"" + face.id + "\" is listed as both baked and unbaked");
    }
    stats_.atlas_size_records += face.sizes.size();
    stats_.atlas_kerning_pairs += face.kerning.size();
    for (const AtlasSizeRecord& size : face.sizes) {
      stats_.atlas_glyph_records += size.glyphs.size();
      for (const AtlasGlyph& glyph : size.glyphs) {
        if (glyph.has_bitmap()) {
          ++stats_.atlas_nonempty_glyphs;
        }
      }
    }
  }
  for (const auto& kv : atlas_.unbaked_faces()) {
    if (fonts_mut.find_face(kv.first) == nullptr) {
      fail("unbaked atlas face \"" + kv.first +
           "\" is missing from font manifest");
    }
  }
  for (const auto& kv : fonts_mut.faces()) {
    if (!atlas_.is_baked(kv.first) && atlas_.unbaked_faces().count(kv.first) == 0) {
      fail("font face \"" + kv.first +
           "\" is neither baked nor listed in unbaked_faces");
    }
  }
  stats_.atlas_pages_total = atlas_.pages().size();
  if (static_cast<int32_t>(atlas_.pages().size()) != atlas_.page_count()) {
    fail("atlas pages array length differs from page_count");
  }
  if (!options_.atlas_pages_dir.empty()) {
    stats_.atlas_pages_checked = true;
    const std::string pages_dir =
        resolve_under(options_.repo_root, options_.atlas_pages_dir);
    for (const AtlasPageRecord& page : atlas_.pages()) {
      const std::string page_path = resolve_under(pages_dir, page.file);
      if (file_exists(page_path)) {
        ++stats_.atlas_pages_present;
      }
    }
  }

  // Every (role, language) stack must resolve and every face must be known.
  for (FontRole role : all_font_roles()) {
    for (const UiLanguage& lang : index_.ui_languages) {
      if (lang.font_language_id.empty()) {
        continue;
      }
      FontStackPlan plan;
      std::string stack_error;
      if (!stack_plan(role, lang.id, &plan, &stack_error)) {
        fail("stack plan failed for role " + std::string(font_role_name(role)) +
             " language " + lang.id + ": " + stack_error);
        continue;
      }
      for (const FontStackPlanEntry& entry : plan.entries) {
        if ((fonts_.find_face(entry.face_id) == nullptr) ||
            (!atlas_.is_baked(entry.face_id) &&
             atlas_.unbaked_faces().count(entry.face_id) == 0)) {
          fail("stack entry face \"" + entry.face_id + "\" is not accounted for");
        }
      }
    }
  }

  // Optional coverage report cross-check (x13 analysis/fonts/font_atlas_coverage.json).
  coverage_ = CoverageCrosscheck{};
  stats_.coverage_match = true;
  const std::string coverage_path =
      resolve_under(options_.repo_root, options_.coverage_path);
  if (!options_.coverage_path.empty() && file_exists(coverage_path)) {
    try {
      std::string coverage_text;
      if (!read_file(coverage_path, &coverage_text)) {
        throw std::runtime_error("cannot read coverage file");
      }
      const JsonValue root =
          dg::text::parse_json(coverage_text, coverage_path);
      const JsonValue& summary = require_member(root, "summary", coverage_path);
      const JsonValue& checks = require_member(root, "checks", coverage_path);
      if (!summary.is_object() || !checks.is_object()) {
        throw std::runtime_error("summary/checks must be objects");
      }
      CoverageCrosscheck cc;
      cc.loaded = true;
      cc.all_ok = require_bool(summary, "all_ok", coverage_path);
      cc.faces_baked = require_uint(summary, "faces_baked", coverage_path);
      cc.faces_unbaked = require_uint(summary, "faces_unbaked", coverage_path);
      const uint64_t faces_selected =
          require_uint(summary, "faces_selected", coverage_path);
      cc.glyph_records = require_uint(summary, "glyph_records", coverage_path);
      const uint64_t nonempty_glyphs =
          require_uint(summary, "nonempty_glyphs", coverage_path);
      cc.kerning_pairs = require_uint(summary, "kerning_pairs", coverage_path);
      cc.size_records = require_uint(summary, "size_records", coverage_path);
      cc.pages = require_uint(summary, "pages", coverage_path);
      cc.languages = require_uint(summary, "languages", coverage_path);
      cc.roles_checked = require_uint(summary, "roles_checked", coverage_path);
      cc.required_resolutions =
          require_uint(summary, "required_resolutions", coverage_path);
      cc.resolved = require_uint(summary, "resolved", coverage_path);
      cc.baked_glyph_misses =
          require_uint(summary, "baked_glyph_misses", coverage_path);
      cc.single_baked_misses =
          require_uint(summary, "single_baked_misses", coverage_path);
      cc.unexplained_misses =
          require_uint(summary, "unexplained_misses", coverage_path);
      cc.unresolved_from_stacks =
          require_uint(summary, "unresolved_from_stacks", coverage_path);
      const uint64_t manifest_bytes =
          require_uint(summary, "manifest_bytes", coverage_path);
      const uint64_t page_bytes =
          require_uint(summary, "page_bytes", coverage_path);
      const std::string pixel_format =
          require_string(summary, "pixel_format", coverage_path);
      const JsonValue& page_size =
          require_member(summary, "page_size", coverage_path);
      if (!page_size.is_array() || page_size.array_items.size() != 2) {
        throw std::runtime_error("summary.page_size must be [w, h]");
      }
      cc.checks_all_true = !checks.object_items.empty();
      for (const auto& kv : checks.object_items) {
        if (!kv.second.is_bool() || !kv.second.bool_value) {
          cc.checks_all_true = false;
        }
      }
      bool mismatch = false;
      if (!cc.all_ok || !cc.checks_all_true) mismatch = true;
      if (cc.faces_baked != stats_.atlas_faces_baked ||
          cc.faces_unbaked != stats_.atlas_faces_unbaked ||
          faces_selected != fonts_mut.faces().size() ||
          cc.glyph_records != stats_.atlas_glyph_records ||
          nonempty_glyphs != stats_.atlas_nonempty_glyphs ||
          cc.kerning_pairs != stats_.atlas_kerning_pairs ||
          cc.size_records != stats_.atlas_size_records ||
          cc.pages != stats_.atlas_pages_total ||
          cc.languages != index_.ui_languages.size() ||
          cc.roles_checked != index_.ui_languages.size() * 2) {
        mismatch = true;
      }
      if (cc.required_resolutions != cc.resolved ||
          cc.baked_glyph_misses != 0 || cc.single_baked_misses != 0 ||
          cc.unexplained_misses != 0 || cc.unresolved_from_stacks != 0) {
        mismatch = true;
      }
      const std::string atlas_path =
          resolve_under(options_.repo_root, options_.atlas_manifest_path);
      uint64_t atlas_bytes = 0;
      if (!file_size(atlas_path, &atlas_bytes) || manifest_bytes != atlas_bytes) {
        mismatch = true;
      }
      if (page_bytes != atlas_.total_page_bytes() ||
          pixel_format != atlas_.pixel_format() ||
          static_cast<uint32_t>(page_size.array_items[0].number_value) !=
              static_cast<uint32_t>(atlas_.page_width()) ||
          static_cast<uint32_t>(page_size.array_items[1].number_value) !=
              static_cast<uint32_t>(atlas_.page_height())) {
        mismatch = true;
      }
      coverage_ = cc;
      stats_.coverage_match = !mismatch;
      if (mismatch) {
        fail("coverage report " + coverage_path +
             " disagrees with loaded atlas/catalog data");
      }
    } catch (const std::exception& e) {
      coverage_.loaded = true;
      stats_.coverage_match = false;
      fail(std::string("coverage cross-check failed: ") + e.what());
    }
  }

  if (!first_error.empty()) {
    if (error != nullptr) {
      *error = first_error;
    }
    return false;
  }
  return true;
}

// ---------------------------------------------------------------------------
// Language selection / resolution
// ---------------------------------------------------------------------------

const UiLanguage& LocUiRuntime::default_language_info() const {
  static const UiLanguage kEmpty;
  if (index_.ui_languages.empty()) {
    return kEmpty;
  }
  const std::string default_norm =
      normalize_tag_or_raw(index_.default_language);
  for (const UiLanguage& lang : index_.ui_languages) {
    if (normalize_tag_or_raw(lang.id) == default_norm ||
        normalize_tag_or_raw(lang.table_code) == default_norm) {
      return lang;
    }
  }
  return index_.ui_languages.front();
}

const UiLanguage& LocUiRuntime::selected_language_info() const {
  static const UiLanguage kEmpty;
  if (const UiLanguage* found =
          find_ui_by_id(index_.ui_languages, selected_language_id_)) {
    return *found;
  }
  const UiLanguage& def = default_language_info();
  if (&def == &kEmpty && !index_.ui_languages.empty()) {
    return index_.ui_languages.front();
  }
  return def;
}

std::string LocUiRuntime::resolve_language_id(std::string_view requested) const {
  std::string normalized;
  if (!dg::text::try_normalize_language_tag(requested, &normalized)) {
    return std::string();
  }
  // 1. Canonical index UI ids (en, ja, zh-Hans, ..., es, es-419, ..., pt-BR).
  for (const UiLanguage& lang : index_.ui_languages) {
    if (normalize_tag_or_raw(lang.id) == normalized) {
      return lang.id;
    }
  }
  // 2. Declared aliases (es-ES -> es) resolved to a UI language.
  const auto alias_it = index_.language_aliases.find(normalized);
  if (alias_it != index_.language_aliases.end()) {
    const std::string target = normalize_tag_or_raw(alias_it->second);
    for (const UiLanguage& lang : index_.ui_languages) {
      if (normalize_tag_or_raw(lang.table_code) == target ||
          normalize_tag_or_raw(lang.id) == target) {
        return lang.id;
      }
    }
  }
  // 3. Supported language cultures / boot codes / font manifest ids
  //    (es-ES -> es, zh-Hans -> zh-Hans, pt-BR -> pt-BR, ...).
  for (const UiLanguage& lang : index_.ui_languages) {
    if (normalize_tag_or_raw(lang.supported_language_culture) == normalized ||
        normalize_tag_or_raw(lang.font_language_id) == normalized) {
      return lang.id;
    }
  }
  // 4. Table codes.
  for (const UiLanguage& lang : index_.ui_languages) {
    if (normalize_tag_or_raw(lang.table_code) == normalized) {
      return lang.id;
    }
  }
  return std::string();
}

std::string LocUiRuntime::to_save_language(
    std::string_view ui_language_id) const {
  const std::string ui_id = resolve_language_id(ui_language_id);
  if (ui_id.empty()) {
    return std::string();
  }
  const UiLanguage* lang = find_ui_by_id(index_.ui_languages, ui_id);
  if (lang == nullptr) {
    return std::string();
  }
  const std::string& culture = lang->supported_language_culture.empty()
                                   ? lang->id
                                   : lang->supported_language_culture;
  return ascii_lower(culture);
}

std::string LocUiRuntime::from_save_language(std::string_view save_tag) const {
  return resolve_language_id(save_tag);
}

bool LocUiRuntime::select_language(std::string_view requested) {
  const std::string raw(requested);
  const std::string resolved = resolve_language_id(requested);
  if (resolved.empty()) {
    DiagnosticEvent event;
    event.kind = DiagnosticKind::LanguageFallback;
    event.ok = false;
    event.language = raw;
    if (options_.fallback_on_unsupported_language) {
      const UiLanguage& def = default_language_info();
      selected_language_id_ = def.id;
      selected_table_code_ = def.table_code;
      event.detail = "unsupported language; fell back to " + def.id;
    } else {
      event.detail = "unsupported language; kept " + selected_language_id_;
    }
    record_event(std::move(event));
    return false;
  }
  const UiLanguage* lang = find_ui_by_id(index_.ui_languages, resolved);
  if (lang == nullptr) {
    return false;
  }
  const bool changed = selected_language_id_ != lang->id;
  selected_language_id_ = lang->id;
  selected_table_code_ = lang->table_code;
  DiagnosticEvent event;
  event.kind = DiagnosticKind::LanguageSelected;
  event.ok = true;
  event.language = lang->id;
  event.table_code = lang->table_code;
  std::string detail = changed ? "changed" : "unchanged";
  if (raw != lang->id) {
    detail += " requested=" + raw;
  }
  event.detail = std::move(detail);
  record_event(std::move(event));
  return true;
}

std::vector<std::string> LocUiRuntime::lookup_chain(
    std::string_view ui_language_id) const {
  if (!loaded_) {
    return {};
  }
  std::string ui_id;
  if (ui_language_id.empty()) {
    ui_id = selected_language_id_;
  } else {
    ui_id = resolve_language_id(ui_language_id);
  }
  if (ui_id.empty()) {
    return {};
  }
  const UiLanguage* lang = find_ui_by_id(index_.ui_languages, ui_id);
  if (lang == nullptr) {
    return {};
  }
  return localizer_.lookup_chain(lang->table_code);
}

// ---------------------------------------------------------------------------
// Lookup / format / diagnostics
// ---------------------------------------------------------------------------

Lookup LocUiRuntime::enrich_lookup(const dg::text::LookupResult& result,
                                   const UiLanguage& language,
                                   const std::string& requested_raw) {
  Lookup out;
  out.found = result.found;
  out.key = result.key;
  out.resolved_key = result.resolved_key;
  out.requested_language = result.requested_language;
  out.resolved_language = result.resolved_language;
  out.text = result.text;
  out.fallback_index = result.fallback_index;
  out.ui_language = language.id;
  out.table_code = language.table_code;

  if (result.found && result.resolved_key != result.key) {
    DiagnosticEvent event;
    event.kind = DiagnosticKind::BareKeyResolved;
    event.ok = true;
    event.language = language.id;
    event.table_code = language.table_code;
    event.key = result.key;
    event.detail = result.key + " -> " + result.resolved_key;
    record_event(std::move(event));
  }
  if (!result.found) {
    DiagnosticEvent event;
    event.kind = DiagnosticKind::MissingKey;
    event.ok = false;
    event.language = language.id;
    event.table_code = language.table_code;
    event.key = result.key;
    event.detail = options_.missing_policy == dg::text::MissingKeyPolicy::ReturnKey
                       ? "policy=return_key"
                       : "policy=empty_string";
    if (!requested_raw.empty()) {
      event.detail += " requested=" + requested_raw;
    }
    record_event(std::move(event));
  }
  return out;
}

Lookup LocUiRuntime::lookup_impl(std::string_view key,
                                  const UiLanguage& language,
                                  const std::string& requested_raw) {
  const dg::text::LookupResult result =
      localizer_.lookup(key, language.table_code);
  return enrich_lookup(result, language, requested_raw);
}

Lookup LocUiRuntime::lookup(std::string_view key) {
  return lookup_impl(key, selected_language_info(), selected_language_id_);
}

Lookup LocUiRuntime::lookup_in(std::string_view key,
                               std::string_view ui_language) {
  if (ui_language.empty()) {
    return lookup(key);
  }
  const std::string raw(ui_language);
  const std::string resolved = resolve_language_id(raw);
  const UiLanguage* lang =
      resolved.empty() ? nullptr : find_ui_by_id(index_.ui_languages, resolved);
  if (lang == nullptr) {
    const UiLanguage& def = default_language_info();
    DiagnosticEvent event;
    event.kind = DiagnosticKind::LanguageFallback;
    event.ok = false;
    event.language = raw;
    event.table_code = def.table_code;
    event.key = std::string(key);
    event.detail = "unsupported lookup language; using " + def.id;
    record_event(std::move(event));
    return lookup_impl(key, def, raw);
  }
  return lookup_impl(key, *lang, raw);
}

LocUiRuntime::FormatOutcome LocUiRuntime::format_impl(
    std::string_view key, const UiLanguage& language,
    const std::string& requested_raw, const dg::text::FormatArgs& args,
    const dg::text::FormatOptions& options) {
  const dg::text::FormatKeyResult result =
      localizer_.format_key(key, args, language.table_code, options);
  FormatOutcome out;
  out.lookup = enrich_lookup(result.lookup, language, requested_raw);
  out.text = result.format.text;
  out.format_ok = result.format.ok;
  out.errors = result.format.errors;
  if (result.lookup.found && !result.format.ok) {
    DiagnosticEvent event;
    event.kind = DiagnosticKind::FormatError;
    event.ok = false;
    event.language = language.id;
    event.table_code = language.table_code;
    event.key = result.lookup.key;
    event.detail = "placeholder format errors";
    event.errors = result.format.errors;
    record_event(std::move(event));
  }
  return out;
}

LocUiRuntime::FormatOutcome LocUiRuntime::format(
    std::string_view key, const dg::text::FormatArgs& args,
    const dg::text::FormatOptions& options) {
  return format_impl(key, selected_language_info(), selected_language_id_, args,
                     options);
}

LocUiRuntime::FormatOutcome LocUiRuntime::format_in(
    std::string_view key, std::string_view ui_language,
    const dg::text::FormatArgs& args,
    const dg::text::FormatOptions& options) {
  if (ui_language.empty()) {
    return format(key, args, options);
  }
  const std::string raw(ui_language);
  const std::string resolved = resolve_language_id(raw);
  const UiLanguage* lang =
      resolved.empty() ? nullptr : find_ui_by_id(index_.ui_languages, resolved);
  if (lang == nullptr) {
    const UiLanguage& def = default_language_info();
    DiagnosticEvent event;
    event.kind = DiagnosticKind::LanguageFallback;
    event.ok = false;
    event.language = raw;
    event.table_code = def.table_code;
    event.key = std::string(key);
    event.detail = "unsupported format language; using " + def.id;
    record_event(std::move(event));
    return format_impl(key, def, raw, args, options);
  }
  return format_impl(key, *lang, raw, args, options);
}

bool LocUiRuntime::load_patch_json(std::string_view text,
                                   const std::string& source,
                                   std::string* error) {
  try {
    const dg::text::LocTable patch =
        dg::text::LocTable::parse_json(text, source);
    localizer_.add_table(patch, dg::text::DuplicatePolicy::Overwrite, source);
    uint64_t value_count = 0;
    for (const auto& kv : patch.entries()) {
      value_count += kv.second.translations.size();
    }
    DiagnosticEvent event;
    event.kind = DiagnosticKind::PatchLoaded;
    event.ok = true;
    event.detail = "keys=" + std::to_string(patch.entries().size()) +
                   " values=" + std::to_string(value_count);
    record_event(std::move(event));
    return true;
  } catch (const std::exception& e) {
    if (error != nullptr) {
      *error = e.what();
    }
    return false;
  }
}

dg::text::PlaceholderAudit LocUiRuntime::audit_placeholders() const {
  return dg::text::audit_placeholders(localizer_.table());
}

LocUiRuntime::FormatSampleAudit LocUiRuntime::audit_format_samples() const {
  FormatSampleAudit out;
  const auto& entries = localizer_.table().entries();
  for (const auto& kv : entries) {
    for (const auto& translation : kv.second.translations) {
      ++out.values_checked;
      const std::string& value = translation.second;
      if (value.empty()) {
        continue;
      }
      const dg::text::PlaceholderScan scan =
          dg::text::scan_placeholders(value);
      if (scan.placeholders.empty() && scan.occurrences == 0 &&
          scan.errors.empty()) {
        continue;
      }
      ++out.values_with_placeholders;
      dg::text::FormatArgs args;
      bool any_positional = false;
      size_t max_positional = 0;
      for (const std::string& token : scan.placeholders) {
        if (token.size() < 2 || token.front() != '{' || token.back() != '}') {
          continue;
        }
        std::string inner = token.substr(1, token.size() - 2);
        size_t begin = 0;
        size_t end = inner.size();
        while (begin < end &&
               std::isspace(static_cast<unsigned char>(inner[begin]))) {
          ++begin;
        }
        while (end > begin &&
               std::isspace(static_cast<unsigned char>(inner[end - 1]))) {
          --end;
        }
        inner = inner.substr(begin, end - begin);
        bool digits = !inner.empty();
        for (char c : inner) {
          if (c < '0' || c > '9') {
            digits = false;
            break;
          }
        }
        if (digits) {
          any_positional = true;
          const size_t index =
              static_cast<size_t>(std::stoull(inner.substr(0, 9)));
          if (index + 1 > max_positional) {
            max_positional = index + 1;
          }
        } else if (!inner.empty()) {
          args.named[inner] = "42";
        }
      }
      if (any_positional) {
        args.positional.resize(max_positional);
        for (size_t i = 0; i < max_positional; ++i) {
          args.positional[i] = std::to_string(42 + i);
        }
      }
      const dg::text::FormatResult formatted =
          dg::text::format_text(value, args, dg::text::FormatOptions{});
      if (formatted.ok) {
        ++out.formatted_ok;
      } else {
        ++out.format_failures;
        out.failures.push_back(
            kv.first + " [" + translation.first + "]: " +
            (formatted.errors.empty() ? std::string("format failed")
                                      : formatted.errors.front()));
      }
    }
  }
  return out;
}

std::vector<LocUiRuntime::LanguageMenuEntry> LocUiRuntime::language_menu() {
  std::vector<LanguageMenuEntry> out;
  if (!loaded_) {
    return out;
  }
  for (const UiLanguage& lang : index_.ui_languages) {
    const Lookup result = lookup(lang.key);
    LanguageMenuEntry entry;
    entry.id = lang.id;
    entry.key = lang.key;
    entry.bare_key = lang.bare_key;
    entry.table_code = lang.table_code;
    entry.ui_label = lang.ui_label;
    entry.label = result.text;
    entry.resolved_language = result.resolved_language;
    entry.found = result.found;
    entry.fallback_index = result.fallback_index;
    out.push_back(std::move(entry));
  }
  return out;
}

// ---------------------------------------------------------------------------
// Font stack plans and snapping
// ---------------------------------------------------------------------------

bool LocUiRuntime::stack_plan(FontRole role, std::string_view ui_language_id,
                              FontStackPlan* out, std::string* error) const {
  if (out == nullptr) {
    if (error != nullptr) {
      *error = "LocUiRuntime::stack_plan: null output";
    }
    return false;
  }
  if (!loaded_) {
    if (error != nullptr) {
      *error = "LocUiRuntime is not loaded";
    }
    return false;
  }
  const std::string ui_id = resolve_language_id(ui_language_id);
  if (ui_id.empty()) {
    if (error != nullptr) {
      *error = "unknown UI language: " + std::string(ui_language_id);
    }
    return false;
  }
  const UiLanguage* lang = find_ui_by_id(index_.ui_languages, ui_id);
  if (lang == nullptr) {
    if (error != nullptr) {
      *error = "unknown UI language: " + ui_id;
    }
    return false;
  }
  FontStackPlan plan;
  if (!fonts_.stack_plan(role, lang->font_language_id, &plan, error)) {
    return false;
  }
  plan.language_id = lang->id;
  plan.table_code = lang->table_code;
  for (FontStackPlanEntry& entry : plan.entries) {
    entry.baked = atlas_.is_baked(entry.face_id);
  }
  *out = std::move(plan);
  return true;
}

std::vector<FontStackPlan> LocUiRuntime::all_stack_plans() const {
  std::vector<FontStackPlan> out;
  if (!loaded_) {
    return out;
  }
  for (FontRole role : all_font_roles()) {
    for (const UiLanguage& lang : index_.ui_languages) {
      FontStackPlan plan;
      if (stack_plan(role, lang.id, &plan, nullptr)) {
        out.push_back(std::move(plan));
      }
    }
  }
  return out;
}

std::string LocUiRuntime::unbaked_face_reason(std::string_view face_id) const {
  const auto it = atlas_.unbaked_faces().find(std::string(face_id));
  return it == atlas_.unbaked_faces().end() ? std::string() : it->second;
}

bool LocUiRuntime::snap_size(FontRole role, std::string_view ui_language_id,
                             int32_t requested_size_q4,
                             int32_t* snapped_size_q4,
                             std::string* error) const {
  if (!loaded_) {
    if (error != nullptr) {
      *error = "LocUiRuntime is not loaded";
    }
    return false;
  }
  const std::string ui_id = resolve_language_id(ui_language_id);
  if (ui_id.empty()) {
    if (error != nullptr) {
      *error = "unknown UI language: " + std::string(ui_language_id);
    }
    return false;
  }
  if (requested_size_q4 <= 0) {
    if (error != nullptr) {
      *error = "requested font size must be positive (got " +
               std::to_string(requested_size_q4) + " quarter-pixels)";
    }
    return false;
  }
  const FontRoleInfo* role_info = fonts_.find_role(font_role_name(role));
  if (role_info == nullptr) {
    if (error != nullptr) {
      *error = "unknown font role: " + std::string(font_role_name(role));
    }
    return false;
  }
  const std::vector<int32_t>* tiers = nullptr;
  if (role_info->is_composite()) {
    if (role == FontRole::Main) {
      tiers = &atlas_.tiers().main_q4;
    } else if (role == FontRole::Heading) {
      tiers = &atlas_.tiers().heading_q4;
    } else {
      if (error != nullptr) {
        *error = "composite role has no baked tier ladder: " + role_info->name;
      }
      return false;
    }
  } else {
    const auto it = atlas_.tiers().single_q4.find(role_info->default_face);
    if (it == atlas_.tiers().single_q4.end()) {
      if (error != nullptr) {
        *error = "no baked tier ladder for single-face role \"" +
                 role_info->name + "\" (face " + role_info->default_face + ")";
      }
      return false;
    }
    tiers = &it->second;
  }
  if (tiers == nullptr || tiers->empty()) {
    if (error != nullptr) {
      *error = "empty baked tier ladder for role " + role_info->name;
    }
    return false;
  }
  if (snapped_size_q4 != nullptr) {
    *snapped_size_q4 = AtlasManifest::snap_to_tier(*tiers, requested_size_q4);
  }
  return true;
}

bool LocUiRuntime::resolve_stack(FontRole role, std::string_view ui_language_id,
                                 int32_t requested_size_q4, ResolvedStack* out,
                                 std::string* error) const {
  if (out == nullptr) {
    if (error != nullptr) {
      *error = "resolve_stack: null output";
    }
    return false;
  }
  ResolvedStack stack;
  FontStackPlan plan;
  std::string stack_error;
  if (!stack_plan(role, ui_language_id, &plan, &stack_error)) {
    if (error != nullptr) {
      *error = stack_error;
    }
    return false;
  }
  int32_t snapped = 0;
  if (!snap_size(role, plan.language_id, requested_size_q4, &snapped,
                 &stack_error)) {
    if (error != nullptr) {
      *error = stack_error;
    }
    return false;
  }
  stack.valid = true;
  stack.role = plan.role;
  stack.language_id = plan.language_id;
  stack.table_code = plan.table_code;
  stack.stack_key = plan.stack_key;
  stack.requested_size_q4 = requested_size_q4;
  stack.snapped_size_q4 = snapped;
  stack.size_snapped = snapped != requested_size_q4;
  stack.faces.reserve(plan.entries.size());
  for (const FontStackPlanEntry& entry : plan.entries) {
    ResolvedStackFace face;
    face.id = entry.face_id;
    face.info = fonts_.find_face(entry.face_id);
    face.atlas_face = atlas_.find_face(entry.face_id);
    face.baked = face.atlas_face != nullptr;
    if (face.atlas_face != nullptr) {
      face.size = face.atlas_face->find_size(snapped);
    }
    face.usable = face.baked && face.size != nullptr;
    stack.faces.push_back(face);
  }
  for (size_t i = 0; i < stack.faces.size(); ++i) {
    const ResolvedStackFace& face = stack.faces[i];
    if (!face.usable) {
      continue;
    }
    stack.usable_indices.push_back(i);
    if (stack.primary_face.empty()) {
      stack.primary_face = face.id;
      stack.has_line_metrics = true;
      stack.line = face.size->line;
    }
  }
  *out = std::move(stack);
  return true;
}

LocUiRuntime::FontStackBuildResult LocUiRuntime::build_ui_font_stack(
    FontRole role, std::string_view ui_language_id,
    const FaceFileResolver& resolver) const {
  FontStackBuildResult out;
  if (!stack_plan(role, ui_language_id, &out.plan, &out.error)) {
    out.plan_ok = false;
    return out;
  }
  out.plan_ok = true;
  if (!resolver) {
    out.error = "face file resolver is empty";
    return out;
  }
  for (const FontStackPlanEntry& entry : out.plan.entries) {
    const FontFaceInfo* info = fonts_.find_face(entry.face_id);
    if (info == nullptr) {
      ++out.failed;
      out.failed_faces.push_back(entry.face_id);
      out.errors.push_back("face not in font catalog: " + entry.face_id);
      continue;
    }
    const std::string path = resolver(*info);
    if (path.empty()) {
      ++out.skipped;
      out.skipped_faces.push_back(entry.face_id);
      continue;
    }
    // Original missing-glyph policy (`replacement_policy` in
    // analysis/fonts/font_atlas_manifest.json): per-face replacement
    // codepoint, or null for the face's .notdef missing box. Faces without an
    // atlas record (unbaked faces) keep the derived bake candidate order.
    dg::ui::FontReplacementPolicy replacement;
    if (const AtlasFaceRecord* atlas_face = atlas_.find_face(entry.face_id)) {
      replacement.explicit_policy = true;
      replacement.has_replacement = atlas_face->has_replacement;
      replacement.replacement_codepoint =
          atlas_face->has_replacement ? static_cast<char32_t>(atlas_face->replacement_codepoint)
                                      : 0;
    }
    std::string parse_error;
    if (out.stack.add_file(path, 0, &parse_error, replacement)) {
      ++out.added;
      out.added_faces.push_back(entry.face_id);
    } else {
      ++out.failed;
      out.failed_faces.push_back(entry.face_id);
      out.errors.push_back(entry.face_id + ": " + parse_error);
    }
  }
  return out;
}

// ---------------------------------------------------------------------------
// Baked glyph planning
// ---------------------------------------------------------------------------

GlyphPlan LocUiRuntime::plan_with_stack(const ResolvedStack& stack,
                                        std::string_view utf8) const {
  GlyphPlan plan;
  plan.valid = true;
  plan.role = stack.role;
  plan.language_id = stack.language_id;
  plan.table_code = stack.table_code;
  plan.stack_key = stack.stack_key;
  plan.requested_size_q4 = stack.requested_size_q4;
  plan.snapped_size_q4 = stack.snapped_size_q4;
  plan.size_snapped = stack.size_snapped;
  plan.primary_face = stack.primary_face;
  plan.has_line_metrics = stack.has_line_metrics;
  plan.line = stack.line;

  const auto apply_glyph = [](GlyphPlacement* placement,
                              const AtlasGlyph& glyph) {
    placement->has_glyph = true;
    placement->glyph = glyph;
    placement->has_bitmap = glyph.has_bitmap();
    placement->page = glyph.page;
    placement->x = glyph.x;
    placement->y = glyph.y;
    placement->w = glyph.w;
    placement->h = glyph.h;
    placement->advance_q6 = glyph.advance_q6;
    placement->lsb_q6 = glyph.lsb_q6;
    placement->bearing_x = glyph.bearing_x;
    placement->bearing_y = glyph.bearing_y;
  };
  const auto apply_missing_box = [](GlyphPlacement* placement,
                                    const AtlasMissingBox& box) {
    placement->has_glyph = false;
    placement->has_bitmap = box.page >= 0 && box.w > 0 && box.h > 0;
    placement->page = box.page;
    placement->x = box.x;
    placement->y = box.y;
    placement->w = box.w;
    placement->h = box.h;
    placement->advance_q6 = box.advance_q6;
    placement->lsb_q6 = box.lsb_q6;
    placement->bearing_x = box.bearing_x;
    placement->bearing_y = box.bearing_y;
  };

  size_t pos = 0;
  while (pos < utf8.size()) {
    const size_t before = pos;
    char32_t decoded = 0;
    const bool decode_ok = dg::text::utf8_next(utf8, pos, decoded);
    GlyphPlacement placement;
    placement.size_q4 = stack.snapped_size_q4;
    if (!decode_ok) {
      placement.codepoint = 0xFFFDu;
      placement.outcome = GlyphOutcome::Failure;
      placement.fallback_reason = "invalid_utf8";
      placement.detail =
          "malformed UTF-8 at byte offset " + std::to_string(before);
      ++plan.failure;
      plan.glyphs.push_back(std::move(placement));
      continue;
    }
    const uint32_t cp = static_cast<uint32_t>(decoded);
    placement.codepoint = cp;
    if (cp == 0x0Au || cp == 0x0Du || cp == 0x09u) {
      placement.outcome = GlyphOutcome::Control;
      placement.page = -1;
      placement.render_codepoint = cp;
      placement.fallback_reason = "layout_control";
      placement.detail = cp == 0x0Au   ? "newline"
                         : cp == 0x0Du ? "carriage return"
                                       : "tab";
      ++plan.control;
      plan.glyphs.push_back(std::move(placement));
      continue;
    }
    if (stack.usable_indices.empty()) {
      placement.outcome = GlyphOutcome::Failure;
      placement.fallback_reason = "no_baked_face_at_size";
      placement.detail = "no baked face at size_q4=" +
                         std::to_string(stack.snapped_size_q4);
      ++plan.failure;
      plan.glyphs.push_back(std::move(placement));
      continue;
    }

    // 1. First baked stack face carrying a direct glyph record.
    const ResolvedStackFace* direct_face = nullptr;
    const AtlasGlyph* direct_glyph = nullptr;
    for (size_t idx : stack.usable_indices) {
      const ResolvedStackFace& face = stack.faces[idx];
      const AtlasGlyph* glyph = face.size->find_glyph(cp);
      if (glyph != nullptr) {
        direct_face = &face;
        direct_glyph = glyph;
        break;
      }
    }
    if (direct_face != nullptr) {
      placement.outcome = GlyphOutcome::Direct;
      placement.face_id = direct_face->id;
      placement.render_codepoint = cp;
      apply_glyph(&placement, *direct_glyph);
      ++plan.direct;
      plan.glyphs.push_back(std::move(placement));
      continue;
    }

    // 2. Fallback: first baked stack face whose cmap contains cp, else the
    //    first baked stack face. Draw its replacement codepoint, or its
    //    .notdef missing box when the face has no replacement (or the
    //    replacement itself is not baked at this tier).
    const ResolvedStackFace* fallback_face = nullptr;
    bool cmap_contains = false;
    for (size_t idx : stack.usable_indices) {
      const ResolvedStackFace& face = stack.faces[idx];
      if (face.info != nullptr && face.info->cmap_contains(cp)) {
        fallback_face = &face;
        cmap_contains = true;
        break;
      }
    }
    if (fallback_face == nullptr) {
      fallback_face = &stack.faces[stack.usable_indices.front()];
    }
    const std::string reason =
        cmap_contains ? "cp_not_baked_in_stack" : "cp_not_in_stack_cmap";
    placement.face_id = fallback_face->id;
    if (fallback_face->atlas_face->has_replacement) {
      const uint32_t repl = fallback_face->atlas_face->replacement_codepoint;
      const AtlasGlyph* repl_glyph =
          fallback_face->size->find_glyph(repl);
      if (repl_glyph != nullptr) {
        placement.outcome = GlyphOutcome::Replacement;
        placement.render_codepoint = repl;
        placement.fallback_reason = reason;
        placement.detail = "replacement for U+" + std::to_string(cp) +
                           " via face " + fallback_face->id;
        apply_glyph(&placement, *repl_glyph);
        ++plan.replacement;
        plan.glyphs.push_back(std::move(placement));
        continue;
      }
      placement.outcome = GlyphOutcome::MissingBox;
      placement.render_codepoint = 0;
      placement.fallback_reason = "replacement_not_baked";
      placement.detail = "replacement codepoint not baked in face " +
                         fallback_face->id;
    } else {
      placement.outcome = GlyphOutcome::MissingBox;
      placement.render_codepoint = 0;
      placement.fallback_reason = reason;
      placement.detail = "face " + fallback_face->id +
                         " has no replacement codepoint; using missing box";
    }
    apply_missing_box(&placement, fallback_face->size->missing);
    ++plan.missing_box;
    plan.glyphs.push_back(std::move(placement));
  }
  return plan;
}

GlyphPlan LocUiRuntime::plan_text(FontRole role, std::string_view ui_language_id,
                                  int32_t requested_size_q4,
                                  std::string_view utf8) const {
  ResolvedStack stack;
  std::string stack_error;
  if (!resolve_stack(role, ui_language_id, requested_size_q4, &stack,
                     &stack_error)) {
    GlyphPlan invalid;
    invalid.valid = false;
    invalid.error = stack_error;
    invalid.role = font_role_name(role);
    invalid.language_id = resolve_language_id(ui_language_id);
    if (!invalid.language_id.empty()) {
      if (const UiLanguage* lang =
              find_ui_by_id(index_.ui_languages, invalid.language_id)) {
        invalid.table_code = lang->table_code;
      }
    }
    invalid.requested_size_q4 = requested_size_q4;
    return invalid;
  }
  return plan_with_stack(stack, utf8);
}

GlyphPlan LocUiRuntime::plan_key(FontRole role, std::string_view ui_language_id,
                                 std::string_view key,
                                 int32_t requested_size_q4) const {
  const std::string ui_id = resolve_language_id(ui_language_id);
  const UiLanguage* lang =
      ui_id.empty() ? nullptr : find_ui_by_id(index_.ui_languages, ui_id);
  if (lang == nullptr) {
    GlyphPlan invalid;
    invalid.valid = false;
    invalid.error = "unknown UI language: " + std::string(ui_language_id);
    invalid.role = font_role_name(role);
    invalid.requested_size_q4 = requested_size_q4;
    return invalid;
  }
  const dg::text::LookupResult lookup =
      localizer_.lookup(key, lang->table_code);
  ResolvedStack stack;
  std::string stack_error;
  GlyphPlan plan;
  if (!resolve_stack(role, lang->id, requested_size_q4, &stack, &stack_error)) {
    plan.valid = false;
    plan.error = stack_error;
    plan.role = font_role_name(role);
    plan.language_id = lang->id;
    plan.table_code = lang->table_code;
    plan.requested_size_q4 = requested_size_q4;
  } else {
    plan = plan_with_stack(stack, lookup.text);
  }
  plan.key = std::string(key);
  plan.key_found = lookup.found;
  plan.resolved_language = lookup.resolved_language;
  plan.fallback_index = lookup.fallback_index;
  return plan;
}

// ---------------------------------------------------------------------------
// Audits
// ---------------------------------------------------------------------------

LocUiRuntime::GlyphAudit LocUiRuntime::audit_glyphs(int32_t main_size_q4,
                                                    int32_t heading_size_q4) const {
  GlyphAudit audit;
  audit.main_size_q4 = main_size_q4;
  audit.heading_size_q4 = heading_size_q4;
  if (!loaded_) {
    return audit;
  }
  const auto& entries = localizer_.table().entries();
  audit.languages = index_.ui_languages.size();
  audit.keys_per_language = entries.size();

  std::set<uint32_t> global_printable;
  for (const UiLanguage& lang : index_.ui_languages) {
    LanguageCoverage row;
    row.language_id = lang.id;
    row.table_code = lang.table_code;

    std::set<uint32_t> lang_printable;
    for (const auto& kv : entries) {
      const auto it = kv.second.translations.find(lang.table_code);
      if (it == kv.second.translations.end()) {
        continue;
      }
      const std::string& text = it->second;
      size_t pos = 0;
      while (pos < text.size()) {
        char32_t cp = 0;
        const bool ok = dg::text::utf8_next(text, pos, cp);
        (void)ok;
        const uint32_t u = static_cast<uint32_t>(cp);
        if (is_printable_codepoint(u)) {
          lang_printable.insert(u);
          global_printable.insert(u);
        }
      }
    }
    row.distinct_printable_codepoints = lang_printable.size();

    const auto run_role = [&](FontRole role, int32_t requested,
                              RoleCoverage* coverage) {
      coverage->role = font_role_name(role);
      coverage->requested_size_q4 = requested;
      ResolvedStack stack;
      std::string stack_error;
      const bool stack_ok =
          resolve_stack(role, lang.id, requested, &stack, &stack_error);
      if (stack_ok) {
        coverage->snapped_size_q4 = stack.snapped_size_q4;
      }
      for (const auto& kv : entries) {
        const dg::text::LookupResult lookup =
            localizer_.lookup(kv.first, lang.table_code);
        GlyphPlan plan;
        if (stack_ok) {
          plan = plan_with_stack(stack, lookup.text);
          plan.key = kv.first;
          plan.key_found = lookup.found;
          plan.resolved_language = lookup.resolved_language;
          plan.fallback_index = lookup.fallback_index;
        } else {
          plan.valid = false;
          plan.error = stack_error;
          plan.role = font_role_name(role);
          plan.language_id = lang.id;
          plan.table_code = lang.table_code;
          plan.requested_size_q4 = requested;
        }
        ++coverage->keys;
        if (!lookup.found) {
          ++coverage->missing_lookups;
        } else if (lookup.fallback_index > 0) {
          ++coverage->fallback_lookups;
        }
        if (!plan.valid) {
          ++coverage->failure;
          ++coverage->keys_with_missing;
          if (coverage->missing_keys.size() < 64) {
            coverage->missing_keys.push_back(kv.first);
          }
          continue;
        }
        coverage->codepoints += plan.total_codepoints();
        coverage->direct += plan.direct;
        coverage->replacement += plan.replacement;
        coverage->missing_box += plan.missing_box;
        coverage->control += plan.control;
        coverage->failure += plan.failure;
        if (plan.replacement + plan.missing_box + plan.failure > 0) {
          ++coverage->keys_with_missing;
          if (coverage->missing_keys.size() < 64) {
            coverage->missing_keys.push_back(kv.first);
          }
        }
        for (const GlyphPlacement& placement : plan.glyphs) {
          if ((placement.outcome == GlyphOutcome::Direct ||
               placement.outcome == GlyphOutcome::Replacement ||
               placement.outcome == GlyphOutcome::MissingBox) &&
              !placement.face_id.empty()) {
            ++coverage->face_usage[placement.face_id];
          }
        }
      }
    };

    run_role(FontRole::Main, main_size_q4, &row.main);
    run_role(FontRole::Heading, heading_size_q4, &row.heading);

    audit.total_keys_main += row.main.keys;
    audit.total_keys_heading += row.heading.keys;
    audit.total_codepoints_main += row.main.codepoints;
    audit.total_codepoints_heading += row.heading.codepoints;
    audit.total_direct += row.main.direct + row.heading.direct;
    audit.total_replacement += row.main.replacement + row.heading.replacement;
    audit.total_missing_box += row.main.missing_box + row.heading.missing_box;
    audit.total_control += row.main.control + row.heading.control;
    audit.total_failure += row.main.failure + row.heading.failure;
    audit.language_rows.push_back(std::move(row));
  }
  audit.distinct_printable_codepoints = global_printable.size();
  return audit;
}

std::vector<std::string> LocUiRuntime::sample_keys_for_language(
    const UiLanguage& language) const {
  std::vector<std::string> keys;
  const auto add = [&](const std::string& key) {
    if (!key.empty() &&
        std::find(keys.begin(), keys.end(), key) == keys.end()) {
      keys.push_back(key);
    }
  };
  add(language.key);
  const auto& entries = localizer_.table().entries();
  if (!entries.empty()) {
    add(entries.begin()->first);
    add(entries.rbegin()->first);
  }
  // Bare boot notice key (reachable through resolve_bare_keys=true).
  add("SYS_STARTUP_000");
  for (const std::string& key : index_.placeholder_key_list) {
    add(key);
  }
  std::string longest_key;
  size_t longest_length = 0;
  for (const auto& kv : entries) {
    const auto it = kv.second.translations.find(language.table_code);
    if (it == kv.second.translations.end()) {
      continue;
    }
    const size_t length = dg::text::utf8_length(it->second);
    if (longest_key.empty() || length > longest_length) {
      longest_key = kv.first;
      longest_length = length;
    }
  }
  add(longest_key);
  return keys;
}

LocUiRuntime::LanguageSampleAudit LocUiRuntime::audit_samples(
    const UiLanguage& language, int32_t main_size_q4,
    int32_t heading_size_q4) const {
  LanguageSampleAudit audit;
  audit.language_id = language.id;
  audit.table_code = language.table_code;
  for (const std::string& key : sample_keys_for_language(language)) {
    const dg::text::LookupResult lookup =
        localizer_.lookup(key, language.table_code);
    SampleKeyAudit sample;
    sample.key = key;
    sample.resolved_key = lookup.resolved_key;
    sample.text = lookup.text;
    sample.text_codepoints = dg::text::utf8_length(lookup.text);
    sample.found = lookup.found;
    sample.resolved_language = lookup.resolved_language;
    sample.fallback_index = lookup.fallback_index;
    sample.main = summarize_plan(
        plan_text(FontRole::Main, language.id, main_size_q4, lookup.text));
    sample.heading = summarize_plan(
        plan_text(FontRole::Heading, language.id, heading_size_q4, lookup.text));
    audit.samples.push_back(std::move(sample));
  }
  audit.smoke_main = summarize_plan(plan_text(
      FontRole::Main, language.id, main_size_q4, language.smoke_text));
  audit.smoke_heading = summarize_plan(plan_text(
      FontRole::Heading, language.id, heading_size_q4, language.smoke_text));
  return audit;
}

std::vector<LocUiRuntime::SingleRoleAudit>
LocUiRuntime::audit_single_roles() const {
  std::vector<SingleRoleAudit> out;
  if (!loaded_) {
    return out;
  }
  const UiLanguage& default_lang = default_language_info();
  for (FontRole role : all_font_roles()) {
    const FontRoleInfo* info = fonts_.find_role(font_role_name(role));
    if (info == nullptr || info->is_composite()) {
      continue;
    }
    SingleRoleAudit row;
    row.role = info->name;
    row.face_id = info->default_face;
    int32_t requested = 112;
    if (role == FontRole::Accent) {
      requested = 192;
    } else if (role == FontRole::Prompt) {
      requested = 112;
    } else if (role == FontRole::Emphasis) {
      requested = 112;
    }
    row.requested_size_q4 = requested;
    int32_t snapped = 0;
    std::string snap_error;
    const bool snapped_ok =
        snap_size(role, default_lang.id, requested, &snapped, &snap_error);
    const AtlasFaceRecord* face = atlas_.find_face(row.face_id);
    const AtlasSizeRecord* size =
        (snapped_ok && face != nullptr) ? face->find_size(snapped) : nullptr;
    if (size != nullptr) {
      row.snapped_size_q4 = snapped;
      // Cover every baked glyph record of the single face at this tier.
      for (const AtlasGlyph& glyph : size->glyphs) {
        utf8_append_checked(row.sample, static_cast<char32_t>(glyph.codepoint));
      }
    } else {
      // Force an explicit failure entry so an unbaked single face is visible.
      row.snapped_size_q4 = snapped;
      row.sample = "\xEF\xBF\xBD";
    }
    const GlyphPlan plan =
        plan_text(role, default_lang.id, requested, row.sample);
    row.snapped_size_q4 = plan.snapped_size_q4;
    row.summary = summarize_plan(plan);
    out.push_back(std::move(row));
  }
  return out;
}

}  // namespace dg::loc_ui
