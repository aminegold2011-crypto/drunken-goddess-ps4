#include "loc_ui/loc_ui_report.h"

#include <algorithm>
#include <cstdint>
#include <map>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "loc_ui/loc_ui_boot.h"
#include "loc_ui/loc_ui_runtime.h"
#include "src/text/json_lite.h"
#include "src/text/loc_language.h"
#include "src/text/loc_validation.h"
#include "src/text/utf8.h"

namespace dg::loc_ui {
namespace {

// ---------------------------------------------------------------------------
// Minimal deterministic pretty JSON writer (2-space indent, LF newlines).
// ---------------------------------------------------------------------------

class JsonOut {
 public:
  void begin_object() {
    before_value();
    out_ += '{';
    stack_.push_back(Frame{true, true});
  }
  void end_object() { end_container('}'); }
  void begin_array() {
    before_value();
    out_ += '[';
    stack_.push_back(Frame{false, true});
  }
  void end_array() { end_container(']'); }

  void key(std::string_view name) {
    Frame& frame = stack_.back();
    if (frame.first) {
      frame.first = false;
    } else {
      out_ += ',';
    }
    out_ += '\n';
    indent();
    out_ += dg::text::json_quote(name);
    out_ += ": ";
    after_key_ = true;
  }

  void value_string(std::string_view value) {
    before_value();
    out_ += dg::text::json_quote(value);
  }
  void value_bool(bool value) {
    before_value();
    out_ += value ? "true" : "false";
  }
  void value_uint(uint64_t value) {
    before_value();
    out_ += std::to_string(value);
  }
  void value_int(int64_t value) {
    before_value();
    out_ += std::to_string(value);
  }
  void value_null() {
    before_value();
    out_ += "null";
  }

  void field_string(std::string_view name, std::string_view value) {
    key(name);
    value_string(value);
  }
  void field_bool(std::string_view name, bool value) {
    key(name);
    value_bool(value);
  }
  void field_uint(std::string_view name, uint64_t value) {
    key(name);
    value_uint(value);
  }
  void field_int(std::string_view name, int64_t value) {
    key(name);
    value_int(value);
  }

  std::string finish() {
    out_ += '\n';
    return out_;
  }

 private:
  struct Frame {
    bool is_object = true;
    bool first = true;
  };

  void indent() {
    out_.append(stack_.size() * 2, ' ');
  }
  void before_value() {
    if (after_key_) {
      after_key_ = false;
      return;
    }
    if (stack_.empty()) {
      return;
    }
    Frame& frame = stack_.back();
    if (frame.first) {
      frame.first = false;
    } else {
      out_ += ',';
    }
    out_ += '\n';
    indent();
  }
  void end_container(char close) {
    const bool empty = stack_.back().first;
    stack_.pop_back();
    if (!empty) {
      out_ += '\n';
      indent();
    }
    out_ += close;
  }

  std::string out_;
  std::vector<Frame> stack_;
  bool after_key_ = false;
};

std::string preview_text(std::string_view text, size_t max_codepoints,
                         size_t* total_out = nullptr) {
  std::string out;
  size_t count = 0;
  size_t pos = 0;
  bool truncated = false;
  while (pos < text.size()) {
    const size_t before = pos;
    char32_t cp = 0;
    const bool ok = dg::text::utf8_next(text, pos, cp);
    (void)ok;
    (void)before;
    ++count;
    if (count <= max_codepoints) {
      dg::text::utf8_append(out, cp);
    } else {
      truncated = true;
    }
  }
  if (total_out != nullptr) {
    *total_out = count;
  }
  if (truncated) {
    out += "...";
  }
  return out;
}

void write_plan_summary(JsonOut& j, const LocUiRuntime::PlanSummary& s) {
  j.begin_object();
  j.field_bool("valid", s.valid);
  j.field_bool("ok", s.ok());
  j.field_bool("all_direct", s.all_direct());
  j.field_bool("has_fallback", s.has_fallback());
  j.field_int("requested_size_q4", s.requested_size_q4);
  j.field_int("snapped_size_q4", s.snapped_size_q4);
  j.field_uint("codepoints", s.codepoints);
  j.field_uint("direct", s.direct);
  j.field_uint("replacement", s.replacement);
  j.field_uint("missing_box", s.missing_box);
  j.field_uint("control", s.control);
  j.field_uint("failure", s.failure);
  j.end_object();
}

void write_role_coverage(JsonOut& j, const LocUiRuntime::RoleCoverage& c) {
  j.begin_object();
  j.field_string("role", c.role);
  j.field_int("requested_size_q4", c.requested_size_q4);
  j.field_int("snapped_size_q4", c.snapped_size_q4);
  j.field_uint("keys", c.keys);
  j.field_uint("codepoints", c.codepoints);
  j.field_uint("direct", c.direct);
  j.field_uint("replacement", c.replacement);
  j.field_uint("missing_box", c.missing_box);
  j.field_uint("control", c.control);
  j.field_uint("failure", c.failure);
  j.field_uint("keys_with_missing", c.keys_with_missing);
  j.field_uint("missing_lookups", c.missing_lookups);
  j.field_uint("fallback_lookups", c.fallback_lookups);
  j.field_bool("ok", c.ok());
  j.key("face_usage");
  j.begin_object();
  for (const auto& kv : c.face_usage) {
    j.field_uint(kv.first, kv.second);
  }
  j.end_object();
  j.key("missing_keys");
  j.begin_array();
  for (const std::string& key : c.missing_keys) {
    j.value_string(key);
  }
  j.end_array();
  j.end_object();
}

void write_string_array(JsonOut& j, const std::vector<std::string>& values) {
  j.begin_array();
  for (const std::string& v : values) {
    j.value_string(v);
  }
  j.end_array();
}

std::string make_patch_json(const std::vector<std::string>& languages) {
  std::string out =
      "{\"format\":\"dg-loc\",\"version\":1,\"default_language\":\"en\","
      "\"languages\":[";
  for (size_t i = 0; i < languages.size(); ++i) {
    if (i != 0) {
      out += ',';
    }
    out += dg::text::json_quote(languages[i]);
  }
  out +=
      "],\"entries\":{\"R22.FALLBACK_PROBE\":{\"en\":\"Fallback probe "
      "(en)\"}}}";
  return out;
}

struct Checks {
  std::vector<std::pair<std::string, bool>> items;

  void add(std::string name, bool value) {
    items.emplace_back(std::move(name), value);
  }
  bool all_ok() const {
    for (const auto& item : items) {
      if (!item.second) {
        return false;
      }
    }
    return true;
  }
  std::string failed_joined() const {
    std::string out;
    for (const auto& item : items) {
      if (!item.second) {
        if (!out.empty()) {
          out += ", ";
        }
        out += item.first;
      }
    }
    return out;
  }
};

}  // namespace

IntegrationReportResult build_integration_report(
    const IntegrationReportOptions& options) {
  IntegrationReportResult result;

  LocUiRuntime runtime;
  RuntimeOptions runtime_options;
  runtime_options.repo_root = options.repo_root;
  runtime_options.atlas_pages_dir = options.atlas_pages_dir;
  runtime_options.verify_dataset = true;
  std::string load_error;
  if (!runtime.load(runtime_options, &load_error)) {
    result.error = "failed to load loc_ui runtime: " + load_error;
    return result;
  }

  const LocalizationIndex& index = runtime.index();
  const DatasetStats& stats = runtime.stats();
  const CoverageCrosscheck& coverage = runtime.coverage_crosscheck();
  const FontCatalog& fonts = runtime.fonts();
  const AtlasManifest& atlas = runtime.atlas();

  // -- label cross-check: every native label resolves identically in every
  //    table language column (the dataset stores native names in all columns).
  bool labels_native_in_all_languages = true;
  for (const UiLanguage& label_lang : runtime.languages()) {
    for (const UiLanguage& column : runtime.languages()) {
      const dg::text::LookupResult res =
          runtime.localizer().lookup(label_lang.key, column.table_code);
      if (!res.found || res.text != label_lang.ui_label ||
          res.resolved_language != column.table_code ||
          res.fallback_index != 0) {
        labels_native_in_all_languages = false;
      }
    }
  }

  // -- UI language menu resolved in the currently selected language (en).
  const std::vector<LocUiRuntime::LanguageMenuEntry> menu =
      runtime.language_menu();
  const std::string menu_selected_language = runtime.selected_language();
  const std::string menu_selected_table = runtime.selected_table_code();
  bool menu_ok = menu.size() == runtime.languages().size();
  for (const auto& entry : menu) {
    if (!entry.found || entry.label != entry.ui_label ||
        entry.fallback_index != 0 ||
        entry.resolved_language != menu_selected_table) {
      menu_ok = false;
    }
  }

  // -- Font stack plans (all 5 roles x 15 languages).
  const std::vector<FontStackPlan> stack_plans = runtime.all_stack_plans();
  const size_t expected_plans =
      runtime.languages().size() * all_font_roles().size();
  bool stack_plans_ok = stack_plans.size() == expected_plans && expected_plans > 0;
  size_t stack_entries_total = 0;
  size_t stack_entries_baked = 0;
  size_t stack_entries_unbaked = 0;
  size_t stack_entries_unknown = 0;
  for (const FontStackPlan& plan : stack_plans) {
    if (plan.language_id.empty() || plan.table_code.empty() ||
        plan.role.empty() || plan.entries.empty()) {
      stack_plans_ok = false;
    }
    for (const FontStackPlanEntry& entry : plan.entries) {
      ++stack_entries_total;
      const bool known_face = fonts.find_face(entry.face_id) != nullptr;
      const bool baked = atlas.is_baked(entry.face_id);
      const bool unbaked = atlas.unbaked_faces().count(entry.face_id) != 0;
      if (!known_face || (!baked && !unbaked) || entry.baked != baked) {
        stack_plans_ok = false;
        ++stack_entries_unknown;
      }
      if (entry.baked) {
        ++stack_entries_baked;
      } else {
        ++stack_entries_unbaked;
      }
    }
  }
  const bool all_faces_accounted =
      stack_entries_unknown == 0 &&
      stats.atlas_faces_baked + stats.atlas_faces_unbaked == fonts.faces().size() &&
      stats.atlas_faces_baked == 15 && stats.atlas_faces_unbaked == 2;

  // -- Baked glyph audits (main @ 96 q4, heading @ 128 q4).
  const LocUiRuntime::GlyphAudit glyph_audit = runtime.audit_glyphs(96, 128);
  uint64_t total_keys_with_missing = 0;
  uint64_t total_missing_lookups = 0;
  uint64_t total_fallback_lookups = 0;
  for (const LocUiRuntime::LanguageCoverage& row : glyph_audit.language_rows) {
    total_keys_with_missing +=
        row.main.keys_with_missing + row.heading.keys_with_missing;
    total_missing_lookups += row.main.missing_lookups + row.heading.missing_lookups;
    total_fallback_lookups +=
        row.main.fallback_lookups + row.heading.fallback_lookups;
  }

  // -- Single-face role audits (accent, prompt, emphasis).
  const std::vector<LocUiRuntime::SingleRoleAudit> single_audits =
      runtime.audit_single_roles();
  size_t expected_single_roles = 0;
  for (const FontRoleInfo& role : fonts.roles()) {
    if (!role.is_composite()) {
      ++expected_single_roles;
    }
  }
  bool single_audits_ok = single_audits.size() == expected_single_roles &&
                          expected_single_roles > 0;
  for (const LocUiRuntime::SingleRoleAudit& audit : single_audits) {
    if (!audit.ok() || !audit.all_direct() || audit.summary.codepoints == 0) {
      single_audits_ok = false;
    }
  }

  // -- Per-language sample keys + smoke text.
  std::vector<LocUiRuntime::LanguageSampleAudit> samples;
  samples.reserve(runtime.languages().size());
  size_t sample_rows = 0;
  bool samples_ok = true;
  bool samples_all_direct = true;
  bool smoke_ok = true;
  for (const UiLanguage& lang : runtime.languages()) {
    LocUiRuntime::LanguageSampleAudit audit = runtime.audit_samples(lang, 96, 128);
    sample_rows += audit.samples.size();
    samples_ok = samples_ok && audit.ok();
    samples_all_direct = samples_all_direct && audit.all_direct();
    smoke_ok = smoke_ok && audit.smoke_main.ok() && audit.smoke_heading.ok() &&
               audit.smoke_main.all_direct() && audit.smoke_heading.all_direct();
    samples.push_back(std::move(audit));
  }
  const bool samples_check_ok =
      samples.size() == runtime.languages().size() &&
      samples.size() == 15 && samples_ok && samples_all_direct && smoke_ok;

  // -- Placeholder + format audits.
  const dg::text::PlaceholderAudit placeholder_audit = runtime.audit_placeholders();
  const LocUiRuntime::FormatSampleAudit format_audit = runtime.audit_format_samples();
  const std::string format_probe_key =
      index.placeholder_key_list.empty() ? std::string()
                                         : index.placeholder_key_list.front();
  size_t format_probe_languages_ok = 0;
  for (const UiLanguage& lang : runtime.languages()) {
    dg::text::FormatArgs args;
    args.positional.push_back("42");
    const LocUiRuntime::FormatOutcome out =
        runtime.format_in(format_probe_key, lang.id, args);
    if (out.lookup.found && out.format_ok &&
        out.lookup.resolved_language == lang.table_code &&
        out.lookup.fallback_index == 0 && out.text.find("{0}") == std::string::npos &&
        out.text != out.lookup.text) {
      ++format_probe_languages_ok;
    }
  }
  const bool placeholders_ok =
      placeholder_audit.ok() && placeholder_audit.syntax_error_count == 0 &&
      placeholder_audit.mismatch_count == 0 &&
      placeholder_audit.keys_checked == stats.table_keys &&
      placeholder_audit.values_checked == stats.table_values &&
      placeholder_audit.keys_with_placeholders == index.placeholder_keys &&
      placeholder_audit.placeholder_occurrences == index.placeholder_values &&
      format_audit.values_checked == stats.table_values &&
      format_audit.values_with_placeholders == index.placeholder_values &&
      format_audit.formatted_ok == format_audit.values_with_placeholders &&
      format_audit.format_failures == 0 &&
      format_probe_languages_ok == runtime.languages().size() && !format_probe_key.empty();

  // -- Boot bridge checks.
  const std::vector<BootLanguageBinding> boot_bindings =
      boot_language_bindings(runtime);
  const bool boot_match = boot_languages_match(runtime);
  bool boot_bindings_ok = boot_bindings.size() == 15 && boot_match;
  for (const BootLanguageBinding& binding : boot_bindings) {
    if (!binding.matches_boot) {
      boot_bindings_ok = false;
    }
  }
  std::vector<BootNotice> boot_notices;
  boot_notices.reserve(runtime.languages().size());
  bool boot_notices_ok = true;
  for (const UiLanguage& lang : runtime.languages()) {
    BootNotice notice = resolve_boot_notice(runtime, "SYS_STARTUP_000", lang.id);
    if (!notice.found ||
        notice.resolved_key != "SYS_STARTUP.SYS_STARTUP_000" ||
        notice.resolved_language != lang.table_code ||
        notice.fallback_index != 0 || notice.text.empty() ||
        notice.ui_language_id != lang.id || notice.table_code != lang.table_code) {
      boot_notices_ok = false;
    }
    boot_notices.push_back(std::move(notice));
  }

  dg::gameplay::boot::BootConfig boot_config;
  dg::gameplay::boot::BootOptions boot_options_es;
  boot_options_es.system_language_code = "es-ES";
  const BootRuntimeBinding boot_cfg_es =
      configure_boot_runtime(runtime, &boot_options_es, &boot_config);
  dg::gameplay::boot::BootOptions boot_options_unknown;
  boot_options_unknown.system_language_code = "zz-ZZ";
  const BootRuntimeBinding boot_cfg_unknown =
      configure_boot_runtime(runtime, &boot_options_unknown, &boot_config);
  dg::gameplay::boot::BootSystemData boot_saved;
  const bool boot_saved_set = set_boot_saved_language(runtime, "es", &boot_saved);
  const std::string boot_saved_back =
      boot_saved_language_ui_id(runtime, boot_saved);
  const bool boot_configure_ok =
      boot_cfg_es.ok && boot_cfg_es.initial_ui_language == "es" &&
      boot_cfg_es.initial_boot_code == "es-ES" &&
      boot_cfg_es.notice.found &&
      boot_cfg_es.notice.resolved_language == "es" &&
      boot_options_es.notice_text == boot_cfg_es.notice.text &&
      boot_cfg_unknown.ok && boot_cfg_unknown.initial_ui_language == "en" &&
      boot_cfg_unknown.initial_boot_code == "en" &&
      boot_cfg_unknown.notice.found &&
      boot_options_unknown.notice_text == boot_cfg_unknown.notice.text &&
      boot_saved_set && boot_saved.has_saved_language &&
      boot_saved.language_code == "es-ES" && boot_saved_back == "es" &&
      boot_language_code_for(runtime, "zh-Hans") == "zh-Hans" &&
      boot_language_code_for(runtime, "es") == "es-ES" &&
      boot_language_code_for(runtime, "unknown") == "";

  // -- Scripted diagnostics / missing-key / fallback / patch scenarios.
  runtime.clear_diagnostics();
  runtime.clear_missing_keys();
  const bool switch_ok = runtime.select_language("es-ES");
  const std::string switch_selected = runtime.selected_language();
  const std::string switch_table = runtime.selected_table_code();
  const Lookup bare_lookup = runtime.lookup_in("SYS_STARTUP_000", "de");
  const Lookup missing_lookup =
      runtime.lookup_in("__R22_MISSING_KEY__", "fr");
  const bool missing_recorded =
      runtime.missing_keys().count("__R22_MISSING_KEY__") != 0;
  const bool unknown_ok = runtime.select_language("xx-YY");
  const std::string selected_after_unknown = runtime.selected_language();

  std::vector<std::string> patch_languages = index.table_languages;
  std::sort(patch_languages.begin(), patch_languages.end());
  const std::string patch_json = make_patch_json(patch_languages);
  std::string patch_error;
  const bool patch_ok =
      runtime.load_patch_json(patch_json, "r22-fallback-probe", &patch_error);
  const Lookup fallback_ja = runtime.lookup_in("R22.FALLBACK_PROBE", "ja");
  const Lookup fallback_es419 =
      runtime.lookup_in("R22.FALLBACK_PROBE", "es-419");
  const size_t diagnostics_before_bad = runtime.diagnostics().size();
  std::string bad_patch_error;
  const bool bad_patch_ok =
      runtime.load_patch_json("{ this is not json", "r22-bad-patch",
                              &bad_patch_error);
  const bool bad_patch_rejected =
      !bad_patch_ok && runtime.diagnostics().size() == diagnostics_before_bad &&
      !bad_patch_error.empty();

  const LocUiRuntime::FormatOutcome format_error =
      runtime.format_in(format_probe_key, "en", dg::text::FormatArgs{});

  const bool fallback_ja_ok =
      patch_ok && fallback_ja.found && fallback_ja.resolved_language == "en" &&
      fallback_ja.fallback_index == 1 &&
      fallback_ja.text == "Fallback probe (en)" &&
      fallback_ja.requested_language == "ja";
  const bool fallback_es419_ok =
      patch_ok && fallback_es419.found &&
      fallback_es419.resolved_language == "en" &&
      fallback_es419.fallback_index == 2 &&
      fallback_es419.requested_language == "es-419" &&
      fallback_es419.text == "Fallback probe (en)";
  const bool bare_ok =
      bare_lookup.found && bare_lookup.resolved_key == "SYS_STARTUP.SYS_STARTUP_000" &&
      bare_lookup.resolved_language == "de" && bare_lookup.fallback_index == 0 &&
      !bare_lookup.text.empty();
  const bool missing_ok =
      !missing_lookup.found && missing_lookup.text == "__R22_MISSING_KEY__" &&
      missing_recorded && missing_lookup.fallback_index == 0;
  const bool switch_scenario_ok =
      switch_ok && switch_selected == "es" && switch_table == "es";
  const bool unknown_scenario_ok =
      !unknown_ok && selected_after_unknown == "en";
  const bool format_error_ok =
      format_error.lookup.found && !format_error.format_ok &&
      !format_error.errors.empty();

  std::map<std::string, uint64_t> event_counts;
  for (const DiagnosticEvent& event : runtime.diagnostics()) {
    ++event_counts[diagnostic_kind_name(event.kind)];
  }
  const bool events_ok =
      runtime.diagnostics().size() == 6 &&
      event_counts["language_selected"] == 1 &&
      event_counts["bare_key_resolved"] == 1 &&
      event_counts["missing_key"] == 1 &&
      event_counts["language_fallback"] == 1 &&
      event_counts["patch_loaded"] == 1 && event_counts["format_error"] == 1;

  const bool diagnostics_ok =
      switch_scenario_ok && bare_ok && missing_ok && unknown_scenario_ok &&
      patch_ok && fallback_ja_ok && fallback_es419_ok && bad_patch_rejected &&
      format_error_ok && events_ok && patch_error.empty();

  // -- Aggregate checks.
  Checks checks;
  const bool localization_integrity =
      stats.artifact_size_match && stats.fallback_map_match &&
      stats.labels_match && stats.chains_match && stats.coverage_match &&
      coverage.loaded && index.coverage_complete &&
      index.coverage_missing == 0 && index.coverage_empty == 0 &&
      stats.empty_values == 0 && index.validation_no_missing &&
      index.validation_no_empty && runtime.languages().size() == 15 &&
      stats.table_languages == 15 && stats.table_keys > 0 &&
      stats.table_values == stats.table_keys * stats.table_languages &&
      stats.table_languages == index.languages &&
      stats.table_keys == index.keys && stats.table_values == index.values &&
      stats.characters == index.characters &&
      stats.newline_occurrences == index.newline_occurrences &&
      labels_native_in_all_languages && menu_ok;
  checks.add("localization_integrity", localization_integrity);
  checks.add("coverage_report_crosscheck",
             coverage.loaded && coverage.all_ok && coverage.checks_all_true &&
                 stats.coverage_match && coverage.resolved == coverage.required_resolutions &&
                 coverage.baked_glyph_misses == 0 && coverage.single_baked_misses == 0 &&
                 coverage.unexplained_misses == 0 &&
                 coverage.unresolved_from_stacks == 0);
  checks.add("font_catalog_binding",
             fonts.languages().size() == 15 && fonts.roles().size() == 5 &&
                 fonts.faces().size() == 17 && stack_plans_ok &&
                 all_faces_accounted);
  const bool glyph_coverage_ok =
      glyph_audit.all_ok() && glyph_audit.languages == 15 &&
      glyph_audit.keys_per_language == stats.table_keys &&
      glyph_audit.total_keys_main == 15 * stats.table_keys &&
      glyph_audit.total_keys_heading == 15 * stats.table_keys &&
      glyph_audit.total_replacement == 0 && glyph_audit.total_missing_box == 0 &&
      glyph_audit.total_failure == 0 && glyph_audit.total_control > 0 &&
      total_keys_with_missing == 0 && total_missing_lookups == 0 &&
      glyph_audit.distinct_printable_codepoints ==
          stats.printable_distinct_codepoints;
  checks.add("glyph_coverage", glyph_coverage_ok);
  checks.add("single_role_glyphs", single_audits_ok);
  checks.add("language_samples", samples_check_ok);
  checks.add("placeholders_and_format", placeholders_ok);
  checks.add("boot_bridge",
             boot_bindings_ok && boot_notices_ok && boot_configure_ok);
  checks.add("diagnostics_and_fallback", diagnostics_ok);

  const bool all_ok = checks.all_ok();

  // -------------------------------------------------------------------------
  // Emit report JSON
  // -------------------------------------------------------------------------
  JsonOut j;
  j.begin_object();
  j.field_string("schema", "dg.loc-ui-integration-report/1");
  j.field_string("generator", "loc_ui_audit (r22)");

  j.key("summary");
  j.begin_object();
  j.field_bool("all_ok", all_ok);
  j.key("checks");
  j.begin_object();
  for (const auto& item : checks.items) {
    j.field_bool(item.first, item.second);
  }
  j.end_object();
  j.key("failed_checks");
  j.begin_array();
  for (const auto& item : checks.items) {
    if (!item.second) {
      j.value_string(item.first);
    }
  }
  j.end_array();
  j.key("dataset");
  j.begin_object();
  j.field_uint("keys", stats.table_keys);
  j.field_uint("languages", stats.table_languages);
  j.field_uint("values", stats.table_values);
  j.field_uint("characters", stats.characters);
  j.field_uint("placeholder_keys", index.placeholder_keys);
  j.field_uint("placeholder_values", index.placeholder_values);
  j.field_uint("font_languages", fonts.languages().size());
  j.field_uint("font_roles", fonts.roles().size());
  j.field_uint("font_faces", fonts.faces().size());
  j.field_uint("atlas_faces_baked", stats.atlas_faces_baked);
  j.field_uint("atlas_faces_unbaked", stats.atlas_faces_unbaked);
  j.field_uint("atlas_pages", stats.atlas_pages_total);
  j.field_uint("atlas_glyph_records", stats.atlas_glyph_records);
  j.field_uint("stack_plans", stack_plans.size());
  j.field_uint("glyph_plan_keys",
               glyph_audit.total_keys_main + glyph_audit.total_keys_heading);
  j.field_uint("sample_rows", sample_rows);
  j.end_object();
  j.end_object();

  j.key("inputs");
  j.begin_object();
  j.field_string("index_path", runtime_options.index_path);
  j.field_string("table_path", runtime_options.table_path);
  j.field_string("font_manifest_path", runtime_options.font_manifest_path);
  j.field_string("cmap_ranges_path", runtime_options.cmap_ranges_path);
  j.field_string("atlas_manifest_path", runtime_options.atlas_manifest_path);
  j.field_string("coverage_path", runtime_options.coverage_path);
  j.key("table_artifact");
  j.begin_object();
  j.field_string("path", index.artifact_path);
  j.field_string("sha256", index.artifact_sha256);
  j.field_uint("bytes", index.artifact_bytes);
  j.end_object();
  j.key("atlas_pages");
  j.begin_object();
  j.field_bool("checked", stats.atlas_pages_checked);
  j.field_uint("present", stats.atlas_pages_present);
  j.field_uint("total", stats.atlas_pages_total);
  j.end_object();
  j.end_object();

  j.key("localization");
  j.begin_object();
  j.field_string("index_schema", index.schema);
  j.field_string("default_language", index.default_language);
  j.field_uint("keys", stats.table_keys);
  j.field_uint("languages", stats.table_languages);
  j.field_uint("values", stats.table_values);
  j.field_uint("tables", index.tables);
  j.field_uint("namespaces", index.namespaces);
  j.field_uint("characters", stats.characters);
  j.field_uint("newline_occurrences", stats.newline_occurrences);
  j.field_uint("newline_values", index.newline_values);
  j.field_uint("empty_values", stats.empty_values);
  j.field_uint("printable_distinct_codepoints",
               stats.printable_distinct_codepoints);
  j.field_uint("unique_glyph_codepoints_index", index.unique_glyph_codepoints);
  j.field_uint("trailing_whitespace_values", index.trailing_whitespace_values);
  j.field_uint("nfc_violations", index.nfc_violations);
  j.field_uint("placeholder_keys", index.placeholder_keys);
  j.field_uint("placeholder_values", index.placeholder_values);
  j.key("placeholder_tokens");
  write_string_array(j, index.placeholder_tokens);
  j.key("integrity");
  j.begin_object();
  j.field_bool("artifact_size_match", stats.artifact_size_match);
  j.field_uint("artifact_bytes_index", index.artifact_bytes);
  j.field_string("artifact_sha256_index", index.artifact_sha256);
  j.field_bool("fallback_map_match", stats.fallback_map_match);
  j.field_bool("labels_match", stats.labels_match);
  j.field_bool("chains_match", stats.chains_match);
  j.field_bool("labels_native_in_all_languages",
               labels_native_in_all_languages);
  j.field_bool("language_menu_ok", menu_ok);
  j.field_uint("language_menu_entries", menu.size());
  j.field_string("language_menu_selected_language", menu_selected_language);
  j.field_bool("coverage_complete", index.coverage_complete);
  j.field_uint("coverage_slots", index.coverage_slots);
  j.field_uint("coverage_present", index.coverage_present);
  j.field_uint("coverage_missing", index.coverage_missing);
  j.field_uint("coverage_empty", index.coverage_empty);
  j.field_bool("validation_no_missing", index.validation_no_missing);
  j.field_bool("validation_no_empty", index.validation_no_empty);
  j.field_bool("coverage_report_loaded", coverage.loaded);
  j.field_bool("coverage_report_match", stats.coverage_match);
  j.field_bool("coverage_report_all_ok", coverage.all_ok);
  j.field_bool("coverage_report_checks_all_true", coverage.checks_all_true);
  j.field_uint("coverage_required_resolutions", coverage.required_resolutions);
  j.field_uint("coverage_resolved", coverage.resolved);
  j.field_uint("coverage_baked_glyph_misses", coverage.baked_glyph_misses);
  j.field_uint("coverage_single_baked_misses", coverage.single_baked_misses);
  j.field_uint("coverage_unexplained_misses", coverage.unexplained_misses);
  j.field_uint("coverage_unresolved_from_stacks", coverage.unresolved_from_stacks);
  j.end_object();
  j.end_object();

  j.key("languages");
  j.begin_array();
  for (const UiLanguage& lang : runtime.languages()) {
    j.begin_object();
    j.field_int("order", lang.order);
    j.field_string("id", lang.id);
    j.field_string("table_code", lang.table_code);
    j.field_string("supported_language_culture",
                   lang.supported_language_culture);
    j.field_string("font_language_id", lang.font_language_id);
    j.field_string("stack_key", lang.stack_key);
    j.field_string("analysis_id", lang.analysis_id);
    j.field_string("label_key", lang.key);
    j.field_string("bare_key", lang.bare_key);
    j.field_string("ui_label", lang.ui_label);
    j.key("fallback_targets");
    write_string_array(j, lang.fallback_targets);
    j.key("lookup_chain");
    write_string_array(j, lang.lookup_chain);
    j.end_object();
  }
  j.end_array();

  j.key("fallback");
  j.begin_object();
  j.field_string("default_language", index.default_language);
  j.key("map");
  j.begin_object();
  for (const auto& kv : index.fallback_map) {
    j.key(kv.first);
    write_string_array(j, kv.second);
  }
  j.end_object();
  j.key("lookup_chains");
  j.begin_object();
  for (const auto& kv : index.lookup_chains) {
    j.key(kv.first);
    write_string_array(j, kv.second);
  }
  j.end_object();
  j.field_bool("chains_match_localizer", stats.chains_match);
  j.end_object();

  j.key("placeholders");
  j.begin_object();
  j.field_uint("keys_checked", placeholder_audit.keys_checked);
  j.field_uint("values_checked", placeholder_audit.values_checked);
  j.field_uint("keys_with_placeholders",
               placeholder_audit.keys_with_placeholders);
  j.field_uint("placeholder_occurrences",
               placeholder_audit.placeholder_occurrences);
  j.field_uint("syntax_errors", placeholder_audit.syntax_error_count);
  j.field_uint("mismatches", placeholder_audit.mismatch_count);
  j.field_uint("issues", placeholder_audit.issues.size());
  j.field_bool("ok", placeholder_audit.ok());
  j.field_uint("format_samples_checked", format_audit.values_checked);
  j.field_uint("format_samples_with_placeholders",
               format_audit.values_with_placeholders);
  j.field_uint("format_samples_ok", format_audit.formatted_ok);
  j.field_uint("format_failures", format_audit.format_failures);
  j.field_string("format_probe_key", format_probe_key);
  j.field_uint("format_probe_languages_ok", format_probe_languages_ok);
  j.field_uint("format_probe_languages", runtime.languages().size());
  j.end_object();

  j.key("font_stacks");
  j.begin_object();
  j.key("catalog");
  j.begin_object();
  j.field_uint("languages", fonts.languages().size());
  j.field_uint("roles", fonts.roles().size());
  j.field_uint("faces", fonts.faces().size());
  j.field_uint("cmap_codepoints", fonts.total_cmap_codepoints());
  j.end_object();
  j.field_uint("plans_checked", stack_plans.size());
  j.field_bool("plans_ok", stack_plans_ok);
  j.field_bool("all_faces_accounted", all_faces_accounted);
  j.field_uint("entries_total", stack_entries_total);
  j.field_uint("entries_baked", stack_entries_baked);
  j.field_uint("entries_unbaked", stack_entries_unbaked);
  j.field_uint("entries_unknown", stack_entries_unknown);
  j.key("glyph_policy");
  j.begin_object();
  j.field_string(
      "stack_resolution",
      "walk composite stack entries in manifest order; first baked face at "
      "the snapped size tier with a direct glyph record wins; otherwise the "
      "first baked stack face whose cmap contains the codepoint, else the "
      "first baked stack face; draw that face's replacement codepoint when "
      "baked, otherwise its .notdef missing box");
  j.field_string("tier_snapping",
                 "nearest baked tier in quarter-pixels; ties prefer the "
                 "smaller tier");
  j.field_string("controls", "U+000A, U+000D, U+0009 are layout controls");
  j.field_string("invalid_utf8", "malformed UTF-8 is reported as failure");
  j.key("tiers");
  j.begin_object();
  j.key("main_q4");
  j.begin_array();
  for (int32_t tier : atlas.tiers().main_q4) {
    j.value_int(tier);
  }
  j.end_array();
  j.key("heading_q4");
  j.begin_array();
  for (int32_t tier : atlas.tiers().heading_q4) {
    j.value_int(tier);
  }
  j.end_array();
  j.key("single_q4");
  j.begin_object();
  for (const auto& kv : atlas.tiers().single_q4) {
    j.key(kv.first);
    j.begin_array();
    for (int32_t tier : kv.second) {
      j.value_int(tier);
    }
    j.end_array();
  }
  j.end_object();
  j.end_object();
  j.key("replacement_codepoints");
  j.begin_object();
  for (const auto& kv : atlas.faces()) {
    j.key(kv.first);
    if (kv.second.has_replacement) {
      j.value_uint(kv.second.replacement_codepoint);
    } else {
      j.value_null();
    }
  }
  j.end_object();
  j.key("unbaked_faces");
  j.begin_object();
  for (const auto& kv : atlas.unbaked_faces()) {
    j.field_string(kv.first, kv.second);
  }
  j.end_object();
  j.end_object();
  j.key("role_definitions");
  j.begin_array();
  for (const FontRoleInfo& role : fonts.roles()) {
    j.begin_object();
    j.field_string("role", role.name);
    j.field_string("kind", role.kind);
    j.field_string("default_face", role.default_face);
    j.key("stacks");
    j.begin_object();
    if (role.is_composite()) {
      for (const auto& kv : role.stacks) {
        j.key(kv.first);
        j.begin_array();
        for (const FontStackEntryInfo& entry : kv.second) {
          j.begin_object();
          j.field_string("face_id", entry.face);
          j.field_string("origin", entry.origin);
          j.field_string("load", entry.load);
          j.field_bool("baked", atlas.is_baked(entry.face));
          j.end_object();
        }
        j.end_array();
      }
    } else {
      j.key("default");
      j.begin_array();
      const FontFaceInfo* face = fonts.find_face(role.default_face);
      j.begin_object();
      j.field_string("face_id", role.default_face);
      j.field_string("origin", "default");
      j.field_string("load", face != nullptr ? face->residency : std::string());
      j.field_bool("baked", atlas.is_baked(role.default_face));
      j.end_object();
      j.end_array();
    }
    j.end_object();
    j.end_object();
  }
  j.end_array();
  j.key("language_bindings");
  j.begin_array();
  for (const UiLanguage& lang : runtime.languages()) {
    j.begin_object();
    j.field_int("order", lang.order);
    j.field_string("language_id", lang.id);
    j.field_string("table_code", lang.table_code);
    j.field_string("supported_language_culture",
                   lang.supported_language_culture);
    j.field_string("font_language_id", lang.font_language_id);
    j.field_string("stack_key", lang.stack_key);
    j.end_object();
  }
  j.end_array();
  j.end_object();

  j.key("glyph_coverage");
  j.begin_object();
  j.field_int("main_size_q4", glyph_audit.main_size_q4);
  j.field_int("heading_size_q4", glyph_audit.heading_size_q4);
  j.field_uint("language_count", glyph_audit.languages);
  j.field_uint("keys_per_language", glyph_audit.keys_per_language);
  j.field_uint("plans",
               glyph_audit.total_keys_main + glyph_audit.total_keys_heading);
  j.key("totals");
  j.begin_object();
  j.field_uint("keys_main", glyph_audit.total_keys_main);
  j.field_uint("keys_heading", glyph_audit.total_keys_heading);
  j.field_uint("codepoints_main", glyph_audit.total_codepoints_main);
  j.field_uint("codepoints_heading", glyph_audit.total_codepoints_heading);
  j.field_uint("direct", glyph_audit.total_direct);
  j.field_uint("replacement", glyph_audit.total_replacement);
  j.field_uint("missing_box", glyph_audit.total_missing_box);
  j.field_uint("control", glyph_audit.total_control);
  j.field_uint("failure", glyph_audit.total_failure);
  j.field_uint("keys_with_missing", total_keys_with_missing);
  j.field_uint("missing_lookups", total_missing_lookups);
  j.field_uint("fallback_lookups", total_fallback_lookups);
  j.field_uint("distinct_printable_codepoints",
               glyph_audit.distinct_printable_codepoints);
  j.field_bool("all_ok", glyph_audit.all_ok());
  j.end_object();
  j.key("languages");
  j.begin_array();
  for (const LocUiRuntime::LanguageCoverage& row : glyph_audit.language_rows) {
    j.begin_object();
    j.field_string("language_id", row.language_id);
    j.field_string("table_code", row.table_code);
    j.field_uint("distinct_printable_codepoints",
                 row.distinct_printable_codepoints);
    j.field_bool("ok", row.ok());
    j.key("main");
    write_role_coverage(j, row.main);
    j.key("heading");
    write_role_coverage(j, row.heading);
    j.end_object();
  }
  j.end_array();
  j.end_object();

  j.key("single_role_audits");
  j.begin_array();
  for (const LocUiRuntime::SingleRoleAudit& audit : single_audits) {
    j.begin_object();
    j.field_string("role", audit.role);
    j.field_string("face_id", audit.face_id);
    j.field_string("sample_kind", "all_baked_face_glyphs_at_snapped_tier");
    j.field_int("requested_size_q4", audit.requested_size_q4);
    j.field_int("snapped_size_q4", audit.snapped_size_q4);
    j.field_bool("valid", audit.summary.valid);
    j.field_bool("ok", audit.ok());
    j.field_bool("all_direct", audit.all_direct());
    j.field_uint("codepoints", audit.summary.codepoints);
    j.field_uint("direct", audit.summary.direct);
    j.field_uint("replacement", audit.summary.replacement);
    j.field_uint("missing_box", audit.summary.missing_box);
    j.field_uint("control", audit.summary.control);
    j.field_uint("failure", audit.summary.failure);
    j.end_object();
  }
  j.end_array();

  j.key("samples");
  j.begin_object();
  j.field_uint("languages", samples.size());
  j.field_bool("all_ok", samples_ok);
  j.field_bool("all_direct", samples_all_direct);
  j.field_bool("smoke_all_ok", smoke_ok);
  j.field_uint("total_sample_keys", sample_rows);
  j.key("rows");
  j.begin_array();
  for (const LocUiRuntime::LanguageSampleAudit& audit : samples) {
    j.begin_object();
    j.field_string("language_id", audit.language_id);
    j.field_string("table_code", audit.table_code);
    j.field_bool("ok", audit.ok());
    j.field_bool("all_direct", audit.all_direct());
    j.key("smoke_main");
    write_plan_summary(j, audit.smoke_main);
    j.key("smoke_heading");
    write_plan_summary(j, audit.smoke_heading);
    j.key("samples");
    j.begin_array();
    for (const LocUiRuntime::SampleKeyAudit& sample : audit.samples) {
      j.begin_object();
      j.field_string("key", sample.key);
      j.field_string("resolved_key", sample.resolved_key);
      j.field_bool("found", sample.found);
      j.field_string("resolved_language", sample.resolved_language);
      j.field_uint("fallback_index", sample.fallback_index);
      j.field_uint("text_codepoints", sample.text_codepoints);
      j.field_string("text_preview", preview_text(sample.text, 40));
      j.field_bool("ok", sample.ok());
      j.field_bool("all_direct", sample.all_direct());
      j.key("main");
      write_plan_summary(j, sample.main);
      j.key("heading");
      write_plan_summary(j, sample.heading);
      j.end_object();
    }
    j.end_array();
    j.end_object();
  }
  j.end_array();
  j.end_object();

  j.key("boot");
  j.begin_object();
  j.field_bool("languages_match", boot_match);
  j.field_uint("language_count", boot_bindings.size());
  j.field_string("notice_key", "SYS_STARTUP_000");
  j.field_string("notice_resolved_key", "SYS_STARTUP.SYS_STARTUP_000");
  j.field_bool("notices_all_found", boot_notices_ok);
  j.key("bindings");
  j.begin_array();
  for (const BootLanguageBinding& binding : boot_bindings) {
    j.begin_object();
    j.field_int("order", binding.order);
    j.field_string("ui_language_id", binding.ui_language_id);
    j.field_string("boot_code", binding.boot_code);
    j.field_string("display_key", binding.display_key);
    j.field_string("table_key", binding.table_key);
    j.field_bool("label_found", binding.label_found);
    j.field_string("resolved_language", binding.resolved_language);
    j.field_uint("fallback_index", binding.fallback_index);
    j.field_bool("boot_language_found", binding.boot_language_found);
    j.field_bool("matches_boot", binding.matches_boot);
    j.end_object();
  }
  j.end_array();
  j.key("notices");
  j.begin_array();
  for (const BootNotice& notice : boot_notices) {
    j.begin_object();
    j.field_string("language_id", notice.ui_language_id);
    j.field_string("table_code", notice.table_code);
    j.field_bool("found", notice.found);
    j.field_string("resolved_key", notice.resolved_key);
    j.field_string("resolved_language", notice.resolved_language);
    j.field_uint("fallback_index", notice.fallback_index);
    j.field_uint("text_codepoints", dg::text::utf8_length(notice.text));
    j.field_string("text_preview", preview_text(notice.text, 40));
    j.end_object();
  }
  j.end_array();
  j.key("configure_checks");
  j.begin_object();
  j.key("system_es_ES");
  j.begin_object();
  j.field_bool("ok", boot_cfg_es.ok);
  j.field_string("initial_ui_language", boot_cfg_es.initial_ui_language);
  j.field_string("initial_boot_code", boot_cfg_es.initial_boot_code);
  j.field_bool("notice_found", boot_cfg_es.notice.found);
  j.field_string("notice_resolved_language",
                 boot_cfg_es.notice.resolved_language);
  j.field_uint("notice_text_codepoints",
               dg::text::utf8_length(boot_cfg_es.notice.text));
  j.end_object();
  j.key("unsupported_system_falls_back_to_default");
  j.begin_object();
  j.field_bool("ok", boot_cfg_unknown.ok);
  j.field_string("initial_ui_language", boot_cfg_unknown.initial_ui_language);
  j.field_string("initial_boot_code", boot_cfg_unknown.initial_boot_code);
  j.field_bool("notice_found", boot_cfg_unknown.notice.found);
  j.end_object();
  j.key("saved_language_roundtrip");
  j.begin_object();
  j.field_bool("set_ok", boot_saved_set);
  j.field_string("saved_code", boot_saved.language_code);
  j.field_string("resolved_ui_language", boot_saved_back);
  j.end_object();
  j.end_object();
  j.end_object();

  j.key("diagnostics");
  j.begin_object();
  j.key("scenarios");
  j.begin_object();
  j.key("language_switch");
  j.begin_object();
  j.field_bool("ok", switch_scenario_ok);
  j.field_string("requested", "es-ES");
  j.field_string("selected_language", switch_selected);
  j.field_string("selected_table_code", switch_table);
  j.end_object();
  j.key("bare_key_lookup");
  j.begin_object();
  j.field_bool("ok", bare_ok);
  j.field_string("requested_key", "SYS_STARTUP_000");
  j.field_string("resolved_key", bare_lookup.resolved_key);
  j.field_bool("found", bare_lookup.found);
  j.field_string("resolved_language", bare_lookup.resolved_language);
  j.field_uint("fallback_index", bare_lookup.fallback_index);
  j.end_object();
  j.key("missing_key");
  j.begin_object();
  j.field_bool("ok", missing_ok);
  j.field_string("key", "__R22_MISSING_KEY__");
  j.field_string("language", "fr");
  j.field_bool("found", missing_lookup.found);
  j.field_bool("returned_text_is_key",
               missing_lookup.text == "__R22_MISSING_KEY__");
  j.field_bool("recorded_in_missing_keys", missing_recorded);
  j.end_object();
  j.key("unsupported_language");
  j.begin_object();
  j.field_bool("ok", unknown_scenario_ok);
  j.field_string("requested", "xx-YY");
  j.field_bool("accepted", unknown_ok);
  j.field_string("selected_after_fallback", selected_after_unknown);
  j.end_object();
  j.key("patch_load");
  j.begin_object();
  j.field_bool("ok", patch_ok);
  j.field_string("source", "r22-fallback-probe");
  j.field_string("error", patch_error);
  j.end_object();
  j.key("invalid_patch_rejected");
  j.begin_object();
  j.field_bool("ok", bad_patch_rejected);
  j.field_string("source", "r22-bad-patch");
  j.field_bool("error_reported", !bad_patch_error.empty());
  j.end_object();
  j.key("fallback_lookup_ja");
  j.begin_object();
  j.field_bool("ok", fallback_ja_ok);
  j.field_string("key", "R22.FALLBACK_PROBE");
  j.field_string("requested_language", fallback_ja.requested_language);
  j.field_bool("found", fallback_ja.found);
  j.field_string("resolved_language", fallback_ja.resolved_language);
  j.field_uint("fallback_index", fallback_ja.fallback_index);
  j.field_string("text", fallback_ja.text);
  j.end_object();
  j.key("fallback_lookup_es_419");
  j.begin_object();
  j.field_bool("ok", fallback_es419_ok);
  j.field_string("key", "R22.FALLBACK_PROBE");
  j.field_string("requested_language", fallback_es419.requested_language);
  j.field_bool("found", fallback_es419.found);
  j.field_string("resolved_language", fallback_es419.resolved_language);
  j.field_uint("fallback_index", fallback_es419.fallback_index);
  j.field_string("text", fallback_es419.text);
  j.end_object();
  j.key("format_error");
  j.begin_object();
  j.field_bool("ok", format_error_ok);
  j.field_string("key", format_probe_key);
  j.field_string("language", "en");
  j.field_bool("lookup_found", format_error.lookup.found);
  j.field_bool("format_ok", format_error.format_ok);
  j.field_uint("error_count", format_error.errors.size());
  j.end_object();
  j.end_object();
  j.key("event_counts");
  j.begin_object();
  for (const auto& kv : event_counts) {
    j.field_uint(kv.first, kv.second);
  }
  j.end_object();
  j.field_uint("events_total", runtime.diagnostics().size());
  j.key("events");
  j.begin_array();
  for (const DiagnosticEvent& event : runtime.diagnostics()) {
    j.begin_object();
    j.field_string("kind", diagnostic_kind_name(event.kind));
    j.field_bool("ok", event.ok);
    j.field_string("language", event.language);
    j.field_string("table_code", event.table_code);
    j.field_string("key", event.key);
    j.field_string("detail", event.detail);
    j.key("errors");
    write_string_array(j, event.errors);
    j.end_object();
  }
  j.end_array();
  j.end_object();

  j.end_object();

  result.json = j.finish();
  result.all_checks = all_ok;
  result.ok = all_ok;
  if (!all_ok) {
    result.error = "failed checks: " + checks.failed_joined();
  }
  return result;
}

}  // namespace dg::loc_ui
