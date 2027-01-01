// r22 localization + font atlas runtime integration.
//
// Joins three committed datasets into one runtime facade:
//   * data/localization/index.json + localization.json  (x04 compiled tables)
//   * data/ui/font_manifest.json + font_cmap_ranges.json (x03 font catalog)
//   * analysis/fonts/font_atlas_manifest.json            (x13 baked atlas)
//
// It uses the d10/r05 `dg::text::Localizer` for lookup/fallback/formatting and
// exposes deterministic per-language/per-role font stack plans plus baked glyph
// planning for the 15 UI languages. No sfnt binaries or atlas page bitmaps are
// required to resolve glyph metrics: the atlas manifest carries the glyph
// records needed for coverage checks and layout planning. Optional d05 `FontStack`
// binding is provided for hosts that do have sfnt files.
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <map>
#include <set>
#include <string>
#include <string_view>
#include <vector>

#include "loc_ui/font_atlas_reader.h"
#include "loc_ui/font_catalog.h"
#include "src/text/loc_runtime.h"
#include "src/text/loc_validation.h"
#include "ui/font_stack.h"

namespace dg::loc_ui {

// ---------------------------------------------------------------------------
// Localization index (data/localization/index.json, dg.localization.index/1)
// ---------------------------------------------------------------------------

struct UiLanguage {
  std::string id;                        // UI culture id, e.g. "es-ES", "zh-Hans"
  std::string table_code;                // localization table code (alias applied), e.g. "es"
  std::string key;                       // qualified menu label key in the table
  std::string bare_key;                  // key suffix used by boot/UI metadata
  int order = 0;
  std::string ui_label;                  // native label recorded in index.json
  std::string supported_language_culture;
  std::string analysis_id;
  std::vector<std::string> fallback_targets;  // index fallback.map[table_code]
  std::vector<std::string> lookup_chain;      // index fallback.lookup_chains[table_code]
  // Font mapping merged from data/ui/font_manifest.json.
  std::string font_language_id;          // id in font_manifest (e.g. "es-ES")
  std::string stack_key;
  bool has_composite_culture = false;
  std::string composite_culture;
  std::string smoke_text;
};

struct LocalizationIndex {
  bool loaded = false;
  std::string schema;
  std::string producer;
  std::string default_language;
  std::map<std::string, std::string> language_aliases;  // normalized tag -> table code
  std::vector<std::string> table_languages;
  std::vector<UiLanguage> ui_languages;  // sorted by `order` (0..14)
  std::map<std::string, std::vector<std::string>> fallback_map;
  std::map<std::string, std::vector<std::string>> lookup_chains;

  // Aggregate counters copied from index.json for integrity checks/reporting.
  uint64_t keys = 0;
  uint64_t languages = 0;
  uint64_t values = 0;
  uint64_t tables = 0;
  uint64_t namespaces = 0;
  uint64_t characters = 0;
  uint64_t unique_glyph_codepoints = 0;
  uint64_t newline_occurrences = 0;
  uint64_t newline_values = 0;
  uint64_t trailing_whitespace_values = 0;
  uint64_t nfc_violations = 0;
  uint64_t placeholder_keys = 0;
  uint64_t placeholder_values = 0;
  std::vector<std::string> placeholder_key_list;
  std::vector<std::string> placeholder_tokens;
  bool coverage_complete = false;
  uint64_t coverage_slots = 0;
  uint64_t coverage_present = 0;
  uint64_t coverage_missing = 0;
  uint64_t coverage_empty = 0;
  bool validation_no_missing = false;
  bool validation_no_empty = false;
  std::string artifact_path;
  std::string artifact_sha256;
  uint64_t artifact_bytes = 0;
  uint64_t artifact_keys = 0;
  uint64_t artifact_values = 0;
  uint64_t artifact_languages = 0;
  uint64_t artifact_fallback_entries = 0;
  std::vector<std::string> source_paths;

  static bool load_json(std::string_view json, const std::string& source,
                        LocalizationIndex* out, std::string* error = nullptr);
  static bool load_file(const std::string& path, LocalizationIndex* out,
                        std::string* error = nullptr);
};

// Diagnostic events recorded by runtime actions (language switch, missing key,
// format error, patch load). Lookup/format calls only append events when the
// action is noteworthy; clean successful lookups do not allocate events.
enum class DiagnosticKind {
  LanguageSelected,
  LanguageFallback,
  BareKeyResolved,
  MissingKey,
  FormatError,
  PatchLoaded,
};
const char* diagnostic_kind_name(DiagnosticKind kind);

struct DiagnosticEvent {
  DiagnosticKind kind = DiagnosticKind::LanguageSelected;
  bool ok = true;
  std::string language;    // UI language id when known (else requested tag)
  std::string table_code;  // localization table code
  std::string key;
  std::string detail;
  std::vector<std::string> errors;
};

// ---------------------------------------------------------------------------
// Runtime options and dataset cross-check records
// ---------------------------------------------------------------------------

struct RuntimeOptions {
  // Relative paths are resolved against repo_root (when repo_root is empty,
  // paths are used as supplied).
  std::string repo_root;
  std::string index_path = "data/localization/index.json";
  std::string table_path = "data/localization/localization.json";
  std::string font_manifest_path = "data/ui/font_manifest.json";
  std::string cmap_ranges_path = "data/ui/font_cmap_ranges.json";
  std::string atlas_manifest_path = "analysis/fonts/font_atlas_manifest.json";
  // Optional cross-check against the committed x13 coverage report. When the
  // file exists its summary/checks must agree with the loaded atlas manifest.
  std::string coverage_path = "analysis/fonts/font_atlas_coverage.json";
  // Optional directory containing font_atlas_NNN.r8 pages. When empty the
  // manifest is validated without probing binary pages.
  std::string atlas_pages_dir;

  dg::text::MissingKeyPolicy missing_policy = dg::text::MissingKeyPolicy::ReturnKey;
  bool record_missing_keys = true;
  bool resolve_bare_keys = true;
  // When false, selecting an unknown language returns false and keeps the
  // previous selection; when true (default) it falls back to default ("en").
  bool fallback_on_unsupported_language = true;
  bool verify_dataset = true;
};

struct CoverageCrosscheck {
  bool loaded = false;
  bool all_ok = false;
  bool checks_all_true = false;
  uint64_t faces_baked = 0;
  uint64_t faces_unbaked = 0;
  uint64_t glyph_records = 0;
  uint64_t kerning_pairs = 0;
  uint64_t size_records = 0;
  uint64_t pages = 0;
  uint64_t languages = 0;
  uint64_t roles_checked = 0;
  uint64_t required_resolutions = 0;
  uint64_t resolved = 0;
  uint64_t baked_glyph_misses = 0;
  uint64_t single_baked_misses = 0;
  uint64_t unexplained_misses = 0;
  uint64_t unresolved_from_stacks = 0;
};

struct DatasetStats {
  uint64_t table_keys = 0;
  uint64_t table_values = 0;
  uint64_t table_languages = 0;
  uint64_t empty_values = 0;
  uint64_t characters = 0;
  uint64_t newline_occurrences = 0;
  uint64_t printable_distinct_codepoints = 0;
  uint64_t fallback_map_entries = 0;
  bool artifact_size_match = false;
  bool fallback_map_match = false;
  bool labels_match = false;
  bool chains_match = false;
  bool coverage_match = true;
  uint64_t atlas_faces_baked = 0;
  uint64_t atlas_faces_unbaked = 0;
  uint64_t atlas_size_records = 0;
  uint64_t atlas_glyph_records = 0;
  uint64_t atlas_nonempty_glyphs = 0;
  uint64_t atlas_kerning_pairs = 0;
  uint64_t atlas_pages_total = 0;
  uint64_t atlas_pages_present = 0;
  bool atlas_pages_checked = false;
};

// ---------------------------------------------------------------------------
// Glyph planning
// ---------------------------------------------------------------------------

enum class GlyphOutcome {
  Direct,       // glyph record found in a baked stack face at the snapped tier
  Replacement,  // not baked; face replacement_codepoint drawn instead
  MissingBox,   // not baked; face has no replacement -> .notdef missing box
  Control,      // \n, \r or \t layout control (no glyph)
  Failure,      // invalid UTF-8 or no baked face at the snapped tier
};
const char* glyph_outcome_name(GlyphOutcome outcome);

struct GlyphPlacement {
  uint32_t codepoint = 0;        // requested Unicode scalar
  GlyphOutcome outcome = GlyphOutcome::Direct;
  std::string face_id;           // baked face used (empty for Control/Failure)
  int32_t size_q4 = 0;           // snapped atlas size tier
  bool has_glyph = false;        // true for Direct/Replacement
  AtlasGlyph glyph;              // valid when has_glyph
  bool has_bitmap = false;
  int32_t page = -1;             // -1 = advance only (whitespace) or control
  int32_t x = 0;
  int32_t y = 0;
  int32_t w = 0;
  int32_t h = 0;
  int32_t advance_q6 = 0;
  int32_t lsb_q6 = 0;
  int32_t bearing_x = 0;
  int32_t bearing_y = 0;
  uint32_t render_codepoint = 0; // Direct: codepoint; Replacement: replacement cp
  std::string fallback_reason;   // "", cp_not_baked_in_stack, cp_not_in_stack_cmap,
                                 // replacement_not_baked, layout_control, invalid_utf8,
                                 // no_baked_face_at_size, ...
  std::string detail;            // human-readable note for Failure/Control
};

struct GlyphPlan {
  bool valid = true;             // false when role/language/size tiers are invalid
  std::string error;             // reason when valid == false
  std::string role;              // "main", "heading", "accent", ...
  std::string language_id;       // canonical UI language id
  std::string table_code;
  std::string stack_key;
  std::string key;               // set by plan_key()
  bool key_found = true;         // set by plan_key()
  std::string resolved_language; // set by plan_key()
  size_t fallback_index = 0;     // set by plan_key()
  int32_t requested_size_q4 = 0;
  int32_t snapped_size_q4 = 0;
  bool size_snapped = false;
  std::string primary_face;      // first baked stack face at snapped tier
  bool has_line_metrics = false;
  AtlasLineMetrics line;
  std::vector<GlyphPlacement> glyphs;
  // Aggregate counters (also valid when `valid == false`; all zero then).
  size_t direct = 0;
  size_t replacement = 0;
  size_t missing_box = 0;
  size_t control = 0;
  size_t failure = 0;

  bool ok() const { return valid && failure == 0; }
  bool all_direct() const {
    return valid && failure == 0 && replacement == 0 && missing_box == 0;
  }
  bool has_fallback() const { return replacement > 0 || missing_box > 0; }
  size_t total_codepoints() const { return glyphs.size(); }
};

// One lookup result enriched with runtime language context.
struct Lookup {
  bool found = false;
  std::string key;
  std::string resolved_key;
  std::string requested_language;
  std::string resolved_language;
  std::string text;
  size_t fallback_index = 0;
  std::string ui_language;
  std::string table_code;

  bool used_fallback() const { return found && fallback_index > 0; }
};

// ---------------------------------------------------------------------------
// Runtime
// ---------------------------------------------------------------------------

class LocUiRuntime {
 public:
  LocUiRuntime() = default;

  bool load(const RuntimeOptions& options, std::string* error = nullptr);
  bool load_repo(const std::string& repo_root, std::string* error = nullptr);

  bool loaded() const { return loaded_; }
  const RuntimeOptions& options() const { return options_; }
  const LocalizationIndex& index() const { return index_; }
  const dg::text::Localizer& localizer() const { return localizer_; }
  const FontCatalog& fonts() const { return fonts_; }
  const AtlasManifest& atlas() const { return atlas_; }
  const DatasetStats& stats() const { return stats_; }
  const CoverageCrosscheck& coverage_crosscheck() const { return coverage_; }

  const std::vector<UiLanguage>& languages() const { return index_.ui_languages; }
  const UiLanguage& default_language_info() const;
  const UiLanguage& selected_language_info() const;
  const std::string& selected_language() const { return selected_language_id_; }
  const std::string& selected_table_code() const { return selected_table_code_; }

  // Resolves a UI id, table code (es -> es-ES) or alias (es-ES -> es -> es-ES).
  // Returns "" when the input is not one of the 15 supported UI languages.
  std::string resolve_language_id(std::string_view requested) const;
  // Lowercase settings/save tag (e.g. "zh-Hans" -> "zh-hans"); "" when unknown.
  std::string to_save_language(std::string_view ui_language_id) const;
  // Canonical UI id from a lowercase settings/save tag; "" when unknown.
  std::string from_save_language(std::string_view save_tag) const;

  // Switches the selected language. Returns true when recognized. Unknown or
  // malformed tags record a LanguageFallback diagnostic and, when
  // options.fallback_on_unsupported_language is true, select the default
  // language ("en"); otherwise the previous selection is kept.
  bool select_language(std::string_view requested);

  // Localizer lookup chain for a UI language (empty = selected language).
  std::vector<std::string> lookup_chain(std::string_view ui_language_id = "") const;

  // Lookup/format in the selected (or explicit) UI language; diagnostics are
  // appended for missing keys and format errors.
  Lookup lookup(std::string_view key);
  Lookup lookup_in(std::string_view key, std::string_view ui_language);
  struct FormatOutcome {
    Lookup lookup;
    std::string text;
    bool format_ok = true;
    std::vector<std::string> errors;
  };
  FormatOutcome format(std::string_view key, const dg::text::FormatArgs& args,
                       const dg::text::FormatOptions& options = {});
  FormatOutcome format_in(std::string_view key, std::string_view ui_language,
                          const dg::text::FormatArgs& args,
                          const dg::text::FormatOptions& options = {});

  const std::set<std::string>& missing_keys() const { return localizer_.missing_keys(); }
  void clear_missing_keys() { localizer_.clear_missing_keys(); }
  const std::vector<DiagnosticEvent>& diagnostics() const { return diagnostics_; }
  void clear_diagnostics() { diagnostics_.clear(); }

  // Applies a dg-loc patch table (DuplicatePolicy::Overwrite). On failure the
  // localizer is left unchanged and `error` describes the parse/schema error.
  bool load_patch_json(std::string_view text, const std::string& source = "<patch>",
                       std::string* error = nullptr);

  // Whole-table placeholder audit (dg::text::audit_placeholders) plus a format
  // smoke test of every value that contains placeholders.
  dg::text::PlaceholderAudit audit_placeholders() const;
  struct FormatSampleAudit {
    uint64_t values_checked = 0;
    uint64_t values_with_placeholders = 0;
    uint64_t formatted_ok = 0;
    uint64_t format_failures = 0;
    std::vector<std::string> failures;
  };
  FormatSampleAudit audit_format_samples() const;

  // Language select menu: every language label key resolved in the selected
  // UI language (native names are stored in all table languages).
  struct LanguageMenuEntry {
    std::string id;
    std::string key;
    std::string bare_key;
    std::string table_code;
    std::string ui_label;
    std::string label;
    std::string resolved_language;
    bool found = false;
    size_t fallback_index = 0;
  };
  std::vector<LanguageMenuEntry> language_menu();

  // -- font stacks ---------------------------------------------------------
  bool stack_plan(FontRole role, std::string_view ui_language_id,
                  FontStackPlan* out, std::string* error = nullptr) const;
  std::vector<FontStackPlan> all_stack_plans() const;
  bool is_face_baked(std::string_view face_id) const { return atlas_.is_baked(face_id); }
  std::string unbaked_face_reason(std::string_view face_id) const;
  // Snaps a requested size (1/4 px) to the role/language baked tier ladder.
  bool snap_size(FontRole role, std::string_view ui_language_id,
                 int32_t requested_size_q4, int32_t* snapped_size_q4,
                 std::string* error = nullptr) const;

  // Optional d05 bridge: resolves face files (e.g. from system fonts or a
  // converted font directory) and builds a dg::ui::FontStack in manifest order.
  // Faces whose resolver returns an empty path are skipped; faces whose file
  // fails to parse are recorded in failed_faces.
  using FaceFileResolver = std::function<std::string(const FontFaceInfo&)>;
  struct FontStackBuildResult {
    bool plan_ok = false;
    std::string error;
    FontStackPlan plan;
    dg::ui::FontStack stack;
    std::size_t added = 0;
    std::size_t skipped = 0;
    std::size_t failed = 0;
    std::vector<std::string> added_faces;
    std::vector<std::string> skipped_faces;
    std::vector<std::string> failed_faces;
    std::vector<std::string> errors;
  };
  FontStackBuildResult build_ui_font_stack(FontRole role,
                                           std::string_view ui_language_id,
                                           const FaceFileResolver& resolver) const;

  // -- baked glyph planning ------------------------------------------------
  GlyphPlan plan_text(FontRole role, std::string_view ui_language_id,
                      int32_t requested_size_q4, std::string_view utf8) const;
  GlyphPlan plan_key(FontRole role, std::string_view ui_language_id,
                     std::string_view key, int32_t requested_size_q4) const;

  // -- audit helpers -------------------------------------------------------
  struct RoleCoverage {
    std::string role;
    int32_t requested_size_q4 = 0;
    int32_t snapped_size_q4 = 0;
    uint64_t keys = 0;
    uint64_t codepoints = 0;
    uint64_t direct = 0;
    uint64_t replacement = 0;
    uint64_t missing_box = 0;
    uint64_t control = 0;
    uint64_t failure = 0;
    uint64_t keys_with_missing = 0;
    uint64_t missing_lookups = 0;
    uint64_t fallback_lookups = 0;
    std::map<std::string, uint64_t> face_usage;
    std::vector<std::string> missing_keys;
    bool ok() const {
      return key_lookup_ok() && failure == 0 && replacement == 0 && missing_box == 0 &&
             keys_with_missing == 0;
    }
    bool key_lookup_ok() const { return missing_lookups == 0; }
  };
  struct LanguageCoverage {
    std::string language_id;
    std::string table_code;
    RoleCoverage main;
    RoleCoverage heading;
    uint64_t distinct_printable_codepoints = 0;
    bool ok() const { return main.ok() && heading.ok(); }
  };
  struct GlyphAudit {
    int32_t main_size_q4 = 96;
    int32_t heading_size_q4 = 128;
    uint64_t languages = 0;
    uint64_t keys_per_language = 0;
    uint64_t total_keys_main = 0;
    uint64_t total_keys_heading = 0;
    uint64_t total_codepoints_main = 0;
    uint64_t total_codepoints_heading = 0;
    uint64_t total_direct = 0;
    uint64_t total_replacement = 0;
    uint64_t total_missing_box = 0;
    uint64_t total_control = 0;
    uint64_t total_failure = 0;
    uint64_t distinct_printable_codepoints = 0;
    std::vector<LanguageCoverage> language_rows;
    bool all_ok() const {
      if (language_rows.size() != languages) return false;
      for (const LanguageCoverage& row : language_rows) {
        if (!row.ok()) return false;
      }
      return total_replacement == 0 && total_missing_box == 0 && total_failure == 0;
    }
  };
  GlyphAudit audit_glyphs(int32_t main_size_q4 = 96,
                          int32_t heading_size_q4 = 128) const;

  struct PlanSummary {
    bool valid = true;
    int32_t requested_size_q4 = 0;
    int32_t snapped_size_q4 = 0;
    uint64_t codepoints = 0;
    uint64_t direct = 0;
    uint64_t replacement = 0;
    uint64_t missing_box = 0;
    uint64_t control = 0;
    uint64_t failure = 0;
    bool ok() const { return valid && failure == 0; }
    bool all_direct() const {
      return valid && failure == 0 && replacement == 0 && missing_box == 0;
    }
    bool has_fallback() const { return replacement > 0 || missing_box > 0; }
  };
  struct SampleKeyAudit {
    std::string key;
    std::string resolved_key;
    std::string text;
    uint64_t text_codepoints = 0;
    bool found = false;
    std::string resolved_language;
    size_t fallback_index = 0;
    PlanSummary main;
    PlanSummary heading;
    bool ok() const { return found && main.ok() && heading.ok(); }
    bool all_direct() const { return found && main.all_direct() && heading.all_direct(); }
  };
  struct LanguageSampleAudit {
    std::string language_id;
    std::string table_code;
    std::vector<SampleKeyAudit> samples;
    PlanSummary smoke_main;
    PlanSummary smoke_heading;
    bool ok() const {
      for (const SampleKeyAudit& sample : samples) {
        if (!sample.ok()) return false;
      }
      return smoke_main.ok() && smoke_heading.ok();
    }
    bool all_direct() const {
      for (const SampleKeyAudit& sample : samples) {
        if (!sample.all_direct()) return false;
      }
      return smoke_main.all_direct() && smoke_heading.all_direct();
    }
  };
  struct SingleRoleAudit {
    std::string role;
    std::string face_id;
    int32_t requested_size_q4 = 0;
    int32_t snapped_size_q4 = 0;
    std::string sample;
    PlanSummary summary;
    bool ok() const { return summary.ok(); }
    bool all_direct() const { return summary.all_direct(); }
  };

  std::vector<std::string> sample_keys_for_language(const UiLanguage& language) const;
  LanguageSampleAudit audit_samples(const UiLanguage& language,
                                    int32_t main_size_q4 = 96,
                                    int32_t heading_size_q4 = 128) const;
  std::vector<SingleRoleAudit> audit_single_roles() const;

 private:
  struct ResolvedStackFace;
  struct ResolvedStack;
  bool resolve_stack(FontRole role, std::string_view ui_language_id,
                     int32_t requested_size_q4, ResolvedStack* out,
                     std::string* error) const;
  GlyphPlan plan_with_stack(const ResolvedStack& stack, std::string_view utf8) const;
  Lookup enrich_lookup(const dg::text::LookupResult& result,
                       const UiLanguage& language,
                       const std::string& requested_raw);
  Lookup lookup_impl(std::string_view key, const UiLanguage& language,
                     const std::string& requested_raw);
  FormatOutcome format_impl(std::string_view key, const UiLanguage& language,
                            const std::string& requested_raw,
                            const dg::text::FormatArgs& args,
                            const dg::text::FormatOptions& options);
  void record_event(DiagnosticEvent event) { diagnostics_.push_back(std::move(event)); }
  bool verify_loaded_datasets(const std::string& table_path, std::string* error);

  bool loaded_ = false;
  RuntimeOptions options_;
  LocalizationIndex index_;
  dg::text::Localizer localizer_;
  FontCatalog fonts_;
  AtlasManifest atlas_;
  CoverageCrosscheck coverage_;
  DatasetStats stats_;
  std::string selected_language_id_;
  std::string selected_table_code_;
  std::vector<DiagnosticEvent> diagnostics_;
};

}  // namespace dg::loc_ui
