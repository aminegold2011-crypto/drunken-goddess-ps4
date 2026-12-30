// Host integration tests for the r22 localization + font atlas runtime.
//
// Loads the committed datasets under data/localization, data/ui and
// analysis/fonts (never original game assets or atlas pages) and verifies:
//   * 15-language index/table identity, aliases, save tags and boot codes
//   * fallback chains, missing-key/bare-key/format diagnostics and patches
//   * per-language/role font stack selection and tier snapping
//   * glyph planning direct/replacement/missing-box/control/failure outcomes
//   * full 43,410-plan glyph coverage audit and single-face role audits
//   * placeholder/format validation across all 15 languages
//   * g06 boot bridge bindings, notices, saved language and BootFlow use
//   * deterministic integration report generation
#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <exception>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "core/event.h"
#include "core/state_machine.h"
#include "gameplay/boot_sequence.h"
#include "loc_ui/font_atlas_reader.h"
#include "loc_ui/font_catalog.h"
#include "loc_ui/loc_ui_runtime.h"
#include "src/text/json_lite.h"
#include "src/text/loc_formatter.h"
#include "src/text/loc_runtime.h"
#include "src/text/loc_validation.h"
#include "src/text/utf8.h"

#ifdef DG_LOC_UI_HAVE_BOOT
#include "loc_ui/loc_ui_boot.h"
#endif
#ifdef DG_LOC_UI_HAVE_REPORT
#include "loc_ui/loc_ui_report.h"
#endif
#ifdef DG_LOC_UI_HAVE_SAVE
#include "dg/save/game_user_settings.hpp"
#endif

namespace {

using namespace dg::loc_ui;

const std::string kRepoRoot = DG_LOC_UI_REPO_ROOT;

// Synthetic fixture fonts are generated at build time by
// tools/text/gen_test_fixture_font.py (CMake target dg_ui_fixture_fonts).
#ifndef DG_UI_FIXTURE_FONT_DIR
#define DG_UI_FIXTURE_FONT_DIR DG_LOC_UI_REPO_ROOT "/tests/fixtures/fonts"
#endif

int g_checks = 0;
int g_failures = 0;

void record_failure(const char* file, int line, const std::string& message) {
  ++g_failures;
  std::cout << "  FAIL " << file << ":" << line << ": " << message << "\n";
}

template <typename T>
std::string show(const T& value) {
  std::ostringstream os;
  os << value;
  return os.str();
}

inline std::string show(char32_t value) {
  std::ostringstream os;
  os << "U+" << std::hex << static_cast<std::uint32_t>(value);
  return os.str();
}

template <typename A, typename B>
void check_eq_impl(const A& actual, const B& expected, const char* actual_expr,
                   const char* expected_expr, const char* file, int line) {
  ++g_checks;
  if (!(actual == expected)) {
    record_failure(file, line,
                   std::string("CHECK_EQ(") + actual_expr + ", " +
                       expected_expr + ")\n    actual:   " + show(actual) +
                       "\n    expected: " + show(expected));
  }
}

#define CHECK(cond)                                                          \
  do {                                                                       \
    ++g_checks;                                                              \
    if (!(cond)) {                                                           \
      record_failure(__FILE__, __LINE__,                                     \
                     std::string("CHECK(") + #cond + ")");                   \
    }                                                                        \
  } while (0)

#define CHECK_EQ(actual, expected)                                           \
  check_eq_impl((actual), (expected), #actual, #expected, __FILE__, __LINE__)

bool load_default(LocUiRuntime* runtime) {
  std::string error;
  const bool ok = runtime->load_repo(kRepoRoot, &error);
  CHECK(ok);
  if (!ok) {
    std::cout << "  load error: " << error << "\n";
  }
  return ok;
}

std::string make_patch_json(const std::vector<std::string>& languages) {
  std::string out =
      "{\"format\":\"dg-loc\",\"version\":1,\"default_language\":\"en\","
      "\"languages\":[";
  for (std::size_t i = 0; i < languages.size(); ++i) {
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

// ---------------------------------------------------------------------------
// 1. Dataset load + integrity
// ---------------------------------------------------------------------------

void test_load_and_dataset_integrity() {
  {
    LocUiRuntime unloaded;
    CHECK(!unloaded.loaded());
    CHECK(!unloaded.select_language("en"));
    CHECK_EQ(unloaded.resolve_language_id("en"), std::string());
    CHECK(unloaded.lookup_chain().empty());
    CHECK(unloaded.plan_text(FontRole::Main, "en", 96, "A").valid == false);
    std::string ignored;
    CHECK(!unloaded.stack_plan(FontRole::Main, "en", nullptr, &ignored));
    std::string err;
    CHECK(!unloaded.load_repo(kRepoRoot + "/definitely-not-a-repo", &err));
    CHECK(!unloaded.loaded());
    CHECK(!err.empty());
  }

  LocUiRuntime rt;
  if (!load_default(&rt)) {
    return;
  }

  const std::array<const char*, 15> expected_ids = {
      "en",     "ja",   "zh-Hans", "zh-Hant", "ko",   "ru",     "fr",   "de",
      "es",     "es-419", "it",    "pt-BR",   "pl",   "tr",     "th"};
  const std::array<const char*, 15> expected_cultures = {
      "en",     "ja",   "zh-Hans", "zh-Hant", "ko",   "ru",     "fr",   "de",
      "es-ES",  "es-419", "it",    "pt-BR",   "pl",   "tr",     "th"};
  const std::array<const char*, 15> expected_stack_keys = {
      "en",   "ja",   "zh-Hans", "zh-Hant", "default", "default", "default",
      "default", "default", "default", "default", "default", "default",
      "default", "default"};
  const std::array<const char*, 15> expected_labels = {
      "English", "\xE6\x97\xA5\xE6\x9C\xAC\xE8\xAA\x9E",
      "\xE7\xAE\x80\xE4\xBD\x93\xE4\xB8\xAD\xE6\x96\x87",
      "\xE7\xB9\x81\xE9\xAB\x94\xE4\xB8\xAD\xE6\x96\x87",
      "\xED\x95\x9C\xEA\xB5\xAD\xEC\x96\xB4",
      "\xD0\xA0\xD1\x83\xD1\x81\xD1\x81\xD0\xBA\xD0\xB8\xD0\xB9",
      "Fran\xC3\xA7" "ais", "Deutsch",
      "Espa\xC3\xB1" "ol (Espa\xC3\xB1" "a)",
      "Espa\xC3\xB1" "ol (Latinoam\xC3\xA9" "rica)", "Italiano",
      "Portugu\xC3\xAA" "s (Brasil)", "Polski",
      "T\xC3\xBC" "rk\xC3\xA7" "e", "\xE0\xB9\x84\xE0\xB8\x97\xE0\xB8\xA2"};

  CHECK_EQ(rt.languages().size(), std::size_t{15});
  for (std::size_t i = 0; i < rt.languages().size() && i < 15; ++i) {
    const UiLanguage& lang = rt.languages()[i];
    CHECK_EQ(lang.order, static_cast<int>(i));
    CHECK_EQ(lang.id, std::string(expected_ids[i]));
    CHECK_EQ(lang.table_code, std::string(expected_ids[i]));
    CHECK_EQ(lang.supported_language_culture,
             std::string(expected_cultures[i]));
    CHECK_EQ(lang.font_language_id, std::string(expected_cultures[i]));
    CHECK_EQ(lang.stack_key, std::string(expected_stack_keys[i]));
    CHECK_EQ(lang.ui_label, std::string(expected_labels[i]));
    CHECK_EQ(lang.bare_key,
             std::string("SYS_05BTN_LNG_") +
                 (i == 0 ? "000" : i == 1 ? "010" : i == 2 ? "020" : i == 3 ? "030"
                  : i == 4 ? "040" : i == 5 ? "050" : i == 6 ? "060" : i == 7 ? "070"
                  : i == 8 ? "080" : i == 9 ? "090" : i == 10 ? "100" : i == 11 ? "110"
                  : i == 12 ? "120" : i == 13 ? "130" : "140"));
    CHECK_EQ(lang.key, std::string("SYS_05BTN_LNG.") + lang.bare_key);
    CHECK(!lang.smoke_text.empty());
  }
  CHECK_EQ(rt.default_language_info().id, std::string("en"));
  CHECK_EQ(rt.selected_language(), std::string("en"));
  CHECK_EQ(rt.selected_table_code(), std::string("en"));

  const LocalizationIndex& index = rt.index();
  CHECK_EQ(index.schema, std::string("dg.localization.index/1"));
  CHECK_EQ(index.default_language, std::string("en"));
  CHECK_EQ(index.keys, uint64_t{1447});
  CHECK_EQ(index.values, uint64_t{21705});
  CHECK_EQ(index.languages, uint64_t{15});
  CHECK_EQ(index.tables, uint64_t{17});
  CHECK_EQ(index.namespaces, uint64_t{105});
  CHECK_EQ(index.characters, uint64_t{863185});
  CHECK_EQ(index.unique_glyph_codepoints, uint64_t{3023});
  CHECK_EQ(index.newline_occurrences, uint64_t{7078});
  CHECK_EQ(index.newline_values, uint64_t{6219});
  CHECK_EQ(index.placeholder_keys, uint64_t{3});
  CHECK_EQ(index.placeholder_values, uint64_t{45});
  CHECK_EQ(index.placeholder_tokens.size(), std::size_t{1});
  CHECK(!index.placeholder_tokens.empty() &&
        index.placeholder_tokens[0] == "{0}");
  CHECK(index.coverage_complete);
  CHECK_EQ(index.coverage_slots, uint64_t{21705});
  CHECK_EQ(index.coverage_present, uint64_t{21705});
  CHECK_EQ(index.coverage_missing, uint64_t{0});
  CHECK_EQ(index.coverage_empty, uint64_t{0});
  CHECK(index.validation_no_missing);
  CHECK(index.validation_no_empty);
  CHECK_EQ(index.artifact_path, std::string("data/localization/localization.json"));
  CHECK_EQ(index.artifact_bytes, uint64_t{1489004});
  CHECK_EQ(index.artifact_sha256,
           std::string("ce6fbc26cec84b8ef32354f1510d23ee1ea0721ac9ffd322e95cd1050abfd854"));

  const DatasetStats& stats = rt.stats();
  CHECK_EQ(stats.table_keys, uint64_t{1447});
  CHECK_EQ(stats.table_values, uint64_t{21705});
  CHECK_EQ(stats.table_languages, uint64_t{15});
  CHECK_EQ(stats.empty_values, uint64_t{0});
  CHECK_EQ(stats.characters, uint64_t{863185});
  CHECK_EQ(stats.newline_occurrences, uint64_t{7078});
  CHECK_EQ(stats.printable_distinct_codepoints, uint64_t{3023});
  CHECK_EQ(stats.fallback_map_entries, uint64_t{14});
  CHECK(stats.artifact_size_match);
  CHECK(stats.fallback_map_match);
  CHECK(stats.labels_match);
  CHECK(stats.chains_match);
  CHECK(stats.coverage_match);
  CHECK_EQ(stats.atlas_faces_baked, uint64_t{15});
  CHECK_EQ(stats.atlas_faces_unbaked, uint64_t{2});
  CHECK_EQ(stats.atlas_size_records, uint64_t{145});
  CHECK_EQ(stats.atlas_glyph_records, uint64_t{92157});
  CHECK_EQ(stats.atlas_nonempty_glyphs, uint64_t{92011});
  CHECK_EQ(stats.atlas_kerning_pairs, uint64_t{11595});
  CHECK_EQ(stats.atlas_pages_total, uint64_t{47});
  CHECK_EQ(stats.atlas_pages_present, uint64_t{0});
  CHECK(!stats.atlas_pages_checked);

  const CoverageCrosscheck& cov = rt.coverage_crosscheck();
  CHECK(cov.loaded);
  CHECK(cov.all_ok);
  CHECK(cov.checks_all_true);
  CHECK_EQ(cov.faces_baked, uint64_t{15});
  CHECK_EQ(cov.faces_unbaked, uint64_t{2});
  CHECK_EQ(cov.glyph_records, uint64_t{92157});
  CHECK_EQ(cov.kerning_pairs, uint64_t{11595});
  CHECK_EQ(cov.size_records, uint64_t{145});
  CHECK_EQ(cov.pages, uint64_t{47});
  CHECK_EQ(cov.languages, uint64_t{15});
  CHECK_EQ(cov.roles_checked, uint64_t{30});
  CHECK_EQ(cov.required_resolutions, uint64_t{16064});
  CHECK_EQ(cov.resolved, uint64_t{16064});
  CHECK_EQ(cov.baked_glyph_misses, uint64_t{0});
  CHECK_EQ(cov.single_baked_misses, uint64_t{0});
  CHECK_EQ(cov.unexplained_misses, uint64_t{0});
  CHECK_EQ(cov.unresolved_from_stacks, uint64_t{0});

  const FontCatalog& fonts = rt.fonts();
  CHECK_EQ(fonts.languages().size(), std::size_t{15});
  CHECK_EQ(fonts.roles().size(), std::size_t{5});
  CHECK_EQ(fonts.faces().size(), std::size_t{17});
  CHECK_EQ(fonts.schema(), std::string("dg.font-manifest/1"));
  CHECK(fonts.find_face("oswald_medium") != nullptr);
  CHECK(fonts.find_face("noto_emoji") != nullptr);
  CHECK(fonts.find_language("es-ES") != nullptr);

  const AtlasManifest& atlas = rt.atlas();
  CHECK_EQ(atlas.faces().size(), std::size_t{15});
  CHECK_EQ(atlas.unbaked_faces().size(), std::size_t{2});
  CHECK_EQ(atlas.pages().size(), std::size_t{47});
  CHECK(atlas.is_baked("oswald_medium"));
  CHECK(!atlas.is_baked("noto_emoji"));
  CHECK(!atlas.is_baked("noto_serif_tibetan"));
  CHECK(rt.is_face_baked("oswald_medium"));
  CHECK(!rt.is_face_baked("noto_emoji"));
  CHECK(!rt.unbaked_face_reason("noto_emoji").empty());
  CHECK(!rt.unbaked_face_reason("noto_serif_tibetan").empty());
  CHECK(rt.unbaked_face_reason("oswald_medium").empty());

  // The map has one chain per non-default language; en maps to itself.
  CHECK_EQ(index.fallback_map.size(), std::size_t{14});
  CHECK(index.fallback_map.count("en") == 0);
  CHECK(index.fallback_map.count("es-419") == 1);
}

void test_runtime_options_variants() {
  // Missing key -> empty string, no missing-key recording, no bare resolution,
  // unsupported selection keeps the previous language.
  RuntimeOptions options;
  options.repo_root = kRepoRoot;
  options.missing_policy = dg::text::MissingKeyPolicy::EmptyString;
  options.record_missing_keys = false;
  options.resolve_bare_keys = false;
  options.fallback_on_unsupported_language = false;
  options.atlas_pages_dir = "analysis/fonts/atlas";
  LocUiRuntime rt;
  std::string error;
  CHECK(rt.load(options, &error));
  if (!rt.loaded()) {
    return;
  }
  CHECK(rt.stats().atlas_pages_checked);
  CHECK_EQ(rt.stats().atlas_pages_present, uint64_t{0});
  CHECK_EQ(rt.stats().atlas_pages_total, uint64_t{47});

  CHECK(rt.select_language("fr"));
  CHECK_EQ(rt.selected_language(), std::string("fr"));
  CHECK(!rt.select_language("xx-YY"));
  CHECK_EQ(rt.selected_language(), std::string("fr"));
  CHECK(!rt.diagnostics().empty());
  CHECK(rt.diagnostics().back().kind == DiagnosticKind::LanguageFallback);
  CHECK(!rt.diagnostics().back().ok);

  rt.clear_diagnostics();
  const Lookup missing = rt.lookup("__R22_MISSING_KEY__");
  CHECK(!missing.found);
  CHECK_EQ(missing.text, std::string());
  CHECK(rt.missing_keys().empty());
  CHECK(!rt.diagnostics().empty());
  CHECK(rt.diagnostics().back().kind == DiagnosticKind::MissingKey);
  CHECK(!rt.diagnostics().back().ok);

  rt.clear_diagnostics();
  // Bare keys are disabled -> "SYS_STARTUP_000" stays unresolved.
  const Lookup bare = rt.lookup("SYS_STARTUP_000");
  CHECK(!bare.found);
  CHECK_EQ(bare.resolved_key, std::string("SYS_STARTUP_000"));
}

// ---------------------------------------------------------------------------
// 2. Language switching, aliases and save/boot tags
// ---------------------------------------------------------------------------

void test_language_resolution_and_switching() {
  LocUiRuntime rt;
  if (!load_default(&rt)) {
    return;
  }

  const std::array<std::pair<const char*, const char*>, 15> cases = {{
      {"en", "en"},
      {"EN", "en"},
      {"ja", "ja"},
      {"zh-Hans", "zh-Hans"},
      {"zh-hans", "zh-Hans"},
      {"ZH-HANT", "zh-Hant"},
      {"ko", "ko"},
      {"ru", "ru"},
      {"fr", "fr"},
      {"de", "de"},
      {"es", "es"},
      {"es-ES", "es"},
      {"es-es", "es"},
      {"es-419", "es-419"},
      {"pt-br", "pt-BR"},
  }};
  for (const auto& item : cases) {
    CHECK_EQ(rt.resolve_language_id(item.first), std::string(item.second));
  }
  CHECK_EQ(rt.resolve_language_id("it"), std::string("it"));
  CHECK_EQ(rt.resolve_language_id("pt-BR"), std::string("pt-BR"));
  CHECK_EQ(rt.resolve_language_id("pl"), std::string("pl"));
  CHECK_EQ(rt.resolve_language_id("tr"), std::string("tr"));
  CHECK_EQ(rt.resolve_language_id("th"), std::string("th"));
  CHECK_EQ(rt.resolve_language_id("xx-YY"), std::string());
  CHECK_EQ(rt.resolve_language_id(""), std::string());
  CHECK_EQ(rt.resolve_language_id("!!!"), std::string());

  // Save tags are lowercase supported-language cultures and round-trip.
  const std::array<std::pair<const char*, const char*>, 15> save_cases = {{
      {"en", "en"},
      {"ja", "ja"},
      {"zh-Hans", "zh-hans"},
      {"zh-Hant", "zh-hant"},
      {"ko", "ko"},
      {"ru", "ru"},
      {"fr", "fr"},
      {"de", "de"},
      {"es", "es-es"},
      {"es-419", "es-419"},
      {"it", "it"},
      {"pt-BR", "pt-br"},
      {"pl", "pl"},
      {"tr", "tr"},
      {"th", "th"},
  }};
  for (const auto& item : save_cases) {
    const std::string tag = rt.to_save_language(item.first);
    CHECK_EQ(tag, std::string(item.second));
    CHECK_EQ(rt.from_save_language(tag), std::string(item.first));
    CHECK_EQ(rt.resolve_language_id(tag), std::string(item.first));
  }
  CHECK_EQ(rt.to_save_language("xx"), std::string());
  CHECK_EQ(rt.from_save_language("xx"), std::string());

#ifdef DG_LOC_UI_HAVE_SAVE
  const auto& cultures = dg::save::supported_culture_names();
  CHECK_EQ(cultures.size(), std::size_t{15});
  for (const char* culture : cultures) {
    const std::string ui_id = rt.resolve_language_id(culture);
    CHECK(!ui_id.empty());
    const std::string tag = rt.to_save_language(ui_id);
    CHECK_EQ(dg::save::canonical_culture_name(tag), std::string(culture));
    CHECK_EQ(rt.from_save_language(tag), ui_id);
  }
#endif

  // Diagnostic names.
  CHECK_EQ(std::string(diagnostic_kind_name(DiagnosticKind::LanguageSelected)),
           std::string("language_selected"));
  CHECK_EQ(std::string(diagnostic_kind_name(DiagnosticKind::LanguageFallback)),
           std::string("language_fallback"));
  CHECK_EQ(std::string(diagnostic_kind_name(DiagnosticKind::BareKeyResolved)),
           std::string("bare_key_resolved"));
  CHECK_EQ(std::string(diagnostic_kind_name(DiagnosticKind::MissingKey)),
           std::string("missing_key"));
  CHECK_EQ(std::string(diagnostic_kind_name(DiagnosticKind::FormatError)),
           std::string("format_error"));
  CHECK_EQ(std::string(diagnostic_kind_name(DiagnosticKind::PatchLoaded)),
           std::string("patch_loaded"));

  // Switch through all 15 languages and verify selection + lookup chains.
  rt.clear_diagnostics();
  for (const UiLanguage& lang : rt.languages()) {
    CHECK(rt.select_language(lang.id));
    CHECK_EQ(rt.selected_language(), lang.id);
    CHECK_EQ(rt.selected_table_code(), lang.table_code);
    CHECK_EQ(rt.resolve_language_id(lang.supported_language_culture), lang.id);
    if (rt.lookup_chain().empty()) {
      CHECK(!rt.lookup_chain(lang.table_code).empty());
    }
    CHECK(!rt.lookup_chain().empty());
    CHECK_EQ(rt.lookup_chain().size(), rt.index().lookup_chains.at(lang.table_code).size());
    CHECK_EQ(rt.lookup_chain(lang.table_code).size(),
             rt.index().lookup_chains.at(lang.table_code).size());
    for (std::size_t i = 0;
         i < rt.lookup_chain(lang.table_code).size() &&
         i < rt.index().lookup_chains.at(lang.table_code).size();
         ++i) {
      CHECK_EQ(rt.lookup_chain(lang.table_code)[i],
               rt.index().lookup_chains.at(lang.table_code)[i]);
    }
    CHECK(rt.diagnostics().back().kind == DiagnosticKind::LanguageSelected);
    CHECK(rt.diagnostics().back().ok);
    CHECK_EQ(rt.diagnostics().back().language, lang.id);
  }
  for (const UiLanguage& lang : rt.languages()) {
    CHECK(rt.lookup_chain(lang.id) == lang.lookup_chain);
    CHECK(rt.lookup_chain(lang.id) ==
          rt.index().lookup_chains.at(lang.table_code));
  }

  // Selecting by table code / culture alias selects the same canonical id.
  CHECK(rt.select_language("es-ES"));
  CHECK_EQ(rt.selected_language(), std::string("es"));
  CHECK_EQ(rt.selected_table_code(), std::string("es"));
  CHECK(rt.diagnostics().back().detail.find("requested=es-ES") !=
        std::string::npos);
  CHECK(rt.select_language("en"));

  // Unsupported language falls back to en and records a failed diagnostic.
  rt.clear_diagnostics();
  CHECK(rt.select_language("fr"));
  const std::size_t before = rt.diagnostics().size();
  CHECK(!rt.select_language("zz-ZZ"));
  CHECK_EQ(rt.selected_language(), std::string("en"));
  CHECK_EQ(rt.diagnostics().size(), before + 1);
  CHECK(rt.diagnostics().back().kind == DiagnosticKind::LanguageFallback);
  CHECK(!rt.diagnostics().back().ok);
  CHECK_EQ(rt.diagnostics().back().language, std::string("zz-ZZ"));
}

// ---------------------------------------------------------------------------
// 3. Language menu labels
// ---------------------------------------------------------------------------

void test_language_menu() {
  LocUiRuntime rt;
  if (!load_default(&rt)) {
    return;
  }

  // Labels are stored as native names in every table language column.
  for (const UiLanguage& selected : rt.languages()) {
    CHECK(rt.select_language(selected.id));
    const auto menu = rt.language_menu();
    CHECK_EQ(menu.size(), std::size_t{15});
    rt.clear_diagnostics();
    for (std::size_t i = 0; i < menu.size(); ++i) {
      const auto& entry = menu[i];
      CHECK_EQ(entry.id, rt.languages()[i].id);
      CHECK_EQ(entry.key, rt.languages()[i].key);
      CHECK_EQ(entry.bare_key, rt.languages()[i].bare_key);
      CHECK_EQ(entry.table_code, rt.languages()[i].table_code);
      CHECK_EQ(entry.ui_label, rt.languages()[i].ui_label);
      CHECK(entry.found);
      CHECK_EQ(entry.label, entry.ui_label);
      CHECK_EQ(entry.resolved_language, selected.table_code);
      CHECK_EQ(entry.fallback_index, std::size_t{0});
    }
    CHECK(rt.diagnostics().empty());
  }
}

// ---------------------------------------------------------------------------
// 4. Missing keys, bare keys, fallback chains, patches, diagnostics
// ---------------------------------------------------------------------------

void test_lookups_fallbacks_and_patches() {
  LocUiRuntime rt;
  if (!load_default(&rt)) {
    return;
  }
  rt.clear_diagnostics();
  rt.clear_missing_keys();

  // Existing key resolves in its own table language with no diagnostic.
  const std::string startup_key = "SYS_STARTUP.SYS_STARTUP_000";
  for (const UiLanguage& lang : rt.languages()) {
    const Lookup found = rt.lookup_in(startup_key, lang.id);
    CHECK(found.found);
    CHECK_EQ(found.resolved_key, startup_key);
    CHECK_EQ(found.resolved_language, lang.table_code);
    CHECK_EQ(found.fallback_index, std::size_t{0});
    CHECK_EQ(found.ui_language, lang.id);
    CHECK_EQ(found.table_code, lang.table_code);
    CHECK_EQ(found.requested_language, lang.table_code);
    CHECK(!found.text.empty());
    CHECK(!found.used_fallback());
  }
  CHECK(rt.diagnostics().empty());

  // Bare key alias resolves to the qualified table key + diagnostic.
  const Lookup bare = rt.lookup_in("SYS_STARTUP_000", "en");
  CHECK(bare.found);
  CHECK_EQ(bare.resolved_key, startup_key);
  CHECK_EQ(bare.resolved_language, std::string("en"));
  CHECK_EQ(bare.fallback_index, std::size_t{0});
  CHECK_EQ(bare.text, std::string("Pact sealed."));
  CHECK_EQ(rt.diagnostics().size(), std::size_t{1});
  CHECK(rt.diagnostics().back().kind == DiagnosticKind::BareKeyResolved);
  CHECK(rt.diagnostics().back().ok);
  CHECK_EQ(rt.diagnostics().back().key, std::string("SYS_STARTUP_000"));

  // Missing key returns the key, records it and emits MissingKey.
  rt.clear_diagnostics();
  const Lookup missing = rt.lookup_in("__R22_MISSING_KEY__", "fr");
  CHECK(!missing.found);
  CHECK_EQ(missing.text, std::string("__R22_MISSING_KEY__"));
  CHECK_EQ(missing.resolved_key, std::string("__R22_MISSING_KEY__"));
  CHECK_EQ(missing.fallback_index, std::size_t{0});
  CHECK(rt.missing_keys().count("__R22_MISSING_KEY__") == 1);
  CHECK_EQ(rt.diagnostics().size(), std::size_t{1});
  CHECK(rt.diagnostics().back().kind == DiagnosticKind::MissingKey);
  CHECK(!rt.diagnostics().back().ok);
  CHECK_EQ(rt.diagnostics().back().language, std::string("fr"));
  CHECK_EQ(rt.diagnostics().back().key, std::string("__R22_MISSING_KEY__"));
  rt.clear_missing_keys();
  CHECK(rt.missing_keys().empty());

  // Unsupported lookup language falls back to en + LanguageFallback.
  rt.clear_diagnostics();
  const Lookup unknown_lang = rt.lookup_in(startup_key, "zz-ZZ");
  CHECK(unknown_lang.found);
  CHECK_EQ(unknown_lang.resolved_language, std::string("en"));
  CHECK_EQ(unknown_lang.ui_language, std::string("en"));
  CHECK_EQ(rt.diagnostics().size(), std::size_t{1});
  CHECK(rt.diagnostics().back().kind == DiagnosticKind::LanguageFallback);
  CHECK(!rt.diagnostics().back().ok);
  CHECK_EQ(rt.diagnostics().back().language, std::string("zz-ZZ"));
  CHECK_EQ(rt.diagnostics().back().key, startup_key);

  // Patch table with only an English value: ja falls back to en (index 1),
  // es-419 falls through es to en (index 2), en resolves directly.
  std::vector<std::string> patch_languages = rt.index().table_languages;
  std::sort(patch_languages.begin(), patch_languages.end());
  const std::string patch_json = make_patch_json(patch_languages);
  rt.clear_diagnostics();
  std::string patch_error;
  CHECK(rt.load_patch_json(patch_json, "r22-test-patch", &patch_error));
  CHECK(patch_error.empty());
  CHECK_EQ(rt.diagnostics().size(), std::size_t{1});
  CHECK(rt.diagnostics().back().kind == DiagnosticKind::PatchLoaded);
  CHECK(rt.diagnostics().back().ok);

  const Lookup patch_en = rt.lookup_in("R22.FALLBACK_PROBE", "en");
  CHECK(patch_en.found);
  CHECK_EQ(patch_en.resolved_language, std::string("en"));
  CHECK_EQ(patch_en.fallback_index, std::size_t{0});
  CHECK_EQ(patch_en.text, std::string("Fallback probe (en)"));

  const Lookup patch_ja = rt.lookup_in("R22.FALLBACK_PROBE", "ja");
  CHECK(patch_ja.found);
  CHECK(patch_ja.used_fallback());
  CHECK_EQ(patch_ja.requested_language, std::string("ja"));
  CHECK_EQ(patch_ja.resolved_language, std::string("en"));
  CHECK_EQ(patch_ja.fallback_index, std::size_t{1});
  CHECK_EQ(patch_ja.text, std::string("Fallback probe (en)"));

  const Lookup patch_es419 = rt.lookup_in("R22.FALLBACK_PROBE", "es-419");
  CHECK(patch_es419.found);
  CHECK_EQ(patch_es419.resolved_language, std::string("en"));
  CHECK_EQ(patch_es419.fallback_index, std::size_t{2});
  CHECK_EQ(patch_es419.text, std::string("Fallback probe (en)"));

  const Lookup patch_ptbr = rt.lookup_in("R22.FALLBACK_PROBE", "pt-BR");
  CHECK(patch_ptbr.found);
  CHECK_EQ(patch_ptbr.resolved_language, std::string("en"));
  CHECK_EQ(patch_ptbr.fallback_index, std::size_t{1});

  const Lookup patch_zh = rt.lookup_in("R22.FALLBACK_PROBE", "zh-Hant");
  CHECK(patch_zh.found);
  CHECK_EQ(patch_zh.resolved_language, std::string("en"));
  CHECK_EQ(patch_zh.fallback_index, std::size_t{1});

  // Overwrite an existing key through a patch (DuplicatePolicy::Overwrite).
  const std::string overwrite_patch =
      "{\"format\":\"dg-loc\",\"version\":1,\"default_language\":\"en\","
      "\"languages\":[\"en\"],\"entries\":{\"SYS_STARTUP.SYS_STARTUP_000\":"
      "{\"en\":\"Patched notice\"}}}";
  CHECK(rt.load_patch_json(overwrite_patch, "r22-overwrite"));
  CHECK_EQ(rt.lookup_in(startup_key, "en").text, std::string("Patched notice"));
  // ja still has its own translation, unaffected by the en-only overwrite.
  CHECK_EQ(rt.lookup_in(startup_key, "ja").resolved_language, std::string("ja"));

  // Invalid patches are rejected without touching the localizer or events.
  const std::size_t events_before = rt.diagnostics().size();
  std::string bad_error;
  CHECK(!rt.load_patch_json("{ this is not json", "r22-bad-json", &bad_error));
  CHECK(!bad_error.empty());
  CHECK_EQ(rt.diagnostics().size(), events_before);
  CHECK_EQ(rt.lookup_in(startup_key, "en").text, std::string("Patched notice"));
  CHECK_EQ(rt.lookup_in("R22.FALLBACK_PROBE", "ja").text,
           std::string("Fallback probe (en)"));

  bad_error.clear();
  const std::string bad_schema =
      "{\"format\":\"not-dg-loc\",\"version\":99,\"languages\":[\"en\"],"
      "\"entries\":{\"X.Y\":{\"en\":\"z\"}}}";
  CHECK(!rt.load_patch_json(bad_schema, "r22-bad-schema", &bad_error));
  CHECK(!bad_error.empty());
  CHECK_EQ(rt.diagnostics().size(), events_before);
  const Lookup still_missing = rt.lookup_in("X.Y", "en");
  CHECK(!still_missing.found);
}

// ---------------------------------------------------------------------------
// 5. Placeholder + format validation
// ---------------------------------------------------------------------------

void test_placeholders_and_format() {
  LocUiRuntime rt;
  if (!load_default(&rt)) {
    return;
  }

  const dg::text::PlaceholderAudit ph = rt.audit_placeholders();
  CHECK(ph.ok());
  CHECK(ph.issues.empty());
  CHECK_EQ(ph.keys_checked, std::size_t{1447});
  CHECK_EQ(ph.values_checked, std::size_t{21705});
  CHECK_EQ(ph.keys_with_placeholders, std::size_t{3});
  CHECK_EQ(ph.placeholder_occurrences, std::size_t{45});
  CHECK_EQ(ph.syntax_error_count, std::size_t{0});
  CHECK_EQ(ph.mismatch_count, std::size_t{0});

  const LocUiRuntime::FormatSampleAudit fs = rt.audit_format_samples();
  CHECK_EQ(fs.values_checked, uint64_t{21705});
  CHECK_EQ(fs.values_with_placeholders, uint64_t{45});
  CHECK_EQ(fs.formatted_ok, uint64_t{45});
  CHECK_EQ(fs.format_failures, uint64_t{0});
  CHECK(fs.failures.empty());

  CHECK_EQ(rt.index().placeholder_key_list.size(), std::size_t{3});
  const std::string probe_key = rt.index().placeholder_key_list.front();
  for (const UiLanguage& lang : rt.languages()) {
    dg::text::FormatArgs args;
    args.positional.push_back("42");
    rt.clear_diagnostics();
    const LocUiRuntime::FormatOutcome out = rt.format_in(probe_key, lang.id, args);
    CHECK(out.lookup.found);
    CHECK(out.format_ok);
    CHECK(out.errors.empty());
    CHECK_EQ(out.lookup.resolved_language, lang.table_code);
    CHECK_EQ(out.lookup.fallback_index, std::size_t{0});
    CHECK(out.text.find("42") != std::string::npos);
    CHECK(out.text.find("{0}") == std::string::npos);
    CHECK(out.text != out.lookup.text);
    CHECK(rt.diagnostics().empty());

    // Named argument is rejected in strict mode with a FormatError diagnostic.
    dg::text::FormatArgs empty;
    rt.clear_diagnostics();
    const LocUiRuntime::FormatOutcome bad =
        rt.format_in(probe_key, lang.id, empty);
    CHECK(bad.lookup.found);
    CHECK(!bad.format_ok);
    CHECK(!bad.errors.empty());
    CHECK_EQ(rt.diagnostics().size(), std::size_t{1});
    CHECK(rt.diagnostics().back().kind == DiagnosticKind::FormatError);
    CHECK(!rt.diagnostics().back().ok);
    CHECK_EQ(rt.diagnostics().back().language, lang.id);
    CHECK_EQ(rt.diagnostics().back().errors.size(), bad.errors.size());
  }

  // Non-strict formatting of a missing placeholder keeps the text.
  rt.clear_diagnostics();
  const LocUiRuntime::FormatOutcome lenient =
      rt.format_in(probe_key, "en", dg::text::FormatArgs{},
                   dg::text::FormatOptions{false});
  CHECK(lenient.lookup.found);
  CHECK(rt.diagnostics().empty());

  // Formatting a missing key: lookup fails, no FormatError is recorded.
  rt.clear_diagnostics();
  const LocUiRuntime::FormatOutcome missing_format =
      rt.format_in("__R22_MISSING_KEY__", "en", dg::text::FormatArgs{});
  CHECK(!missing_format.lookup.found);
  CHECK_EQ(missing_format.text, std::string("__R22_MISSING_KEY__"));
  bool saw_format_error = false;
  for (const DiagnosticEvent& event : rt.diagnostics()) {
    if (event.kind == DiagnosticKind::FormatError) {
      saw_format_error = true;
    }
  }
  CHECK(!saw_format_error);

  // Unsupported format language falls back to en + LanguageFallback.
  rt.clear_diagnostics();
  dg::text::FormatArgs args;
  args.positional.push_back("7");
  const LocUiRuntime::FormatOutcome fb =
      rt.format_in(probe_key, "zz-ZZ", args);
  CHECK(fb.lookup.found);
  CHECK(fb.format_ok);
  CHECK_EQ(fb.lookup.resolved_language, std::string("en"));
  CHECK(rt.diagnostics().size() == 1);
  CHECK(rt.diagnostics().back().kind == DiagnosticKind::LanguageFallback);
}

// ---------------------------------------------------------------------------
// 6. Font stacks, snapping, glyph planning and full audits
// ---------------------------------------------------------------------------

void test_font_stacks() {
  LocUiRuntime rt;
  if (!load_default(&rt)) {
    return;
  }

  const std::vector<FontStackPlan> plans = rt.all_stack_plans();
  CHECK_EQ(plans.size(), std::size_t{75});
  std::set<std::string> seen;
  for (const FontStackPlan& plan : plans) {
    CHECK(!plan.role.empty());
    CHECK(!plan.language_id.empty());
    CHECK(!plan.table_code.empty());
    CHECK(!plan.kind.empty());
    CHECK(!plan.entries.empty());
    CHECK(seen.insert(plan.role + "/" + plan.language_id).second);
    for (const FontStackPlanEntry& entry : plan.entries) {
      CHECK(!entry.face_id.empty());
      CHECK_EQ(entry.baked, rt.is_face_baked(entry.face_id));
      CHECK_EQ(entry.baked, rt.atlas().is_baked(entry.face_id));
    }
  }
  CHECK_EQ(seen.size(), std::size_t{75});

  auto entry_ids = [](const FontStackPlan& plan) {
    std::vector<std::string> ids;
    for (const auto& entry : plan.entries) {
      ids.push_back(entry.face_id);
    }
    return ids;
  };

  FontStackPlan plan;
  std::string error;
  CHECK(rt.stack_plan(FontRole::Main, "en", &plan, &error));
  CHECK_EQ(plan.role, std::string("main"));
  CHECK_EQ(plan.language_id, std::string("en"));
  CHECK_EQ(plan.table_code, std::string("en"));
  CHECK_EQ(plan.kind, std::string("composite"));
  CHECK_EQ(plan.stack_key, std::string("en"));
  const std::vector<std::string> en_main = {
      "oswald_medium", "min_sans_semibold", "mi_sans_thai_demibold",
      "noto_sans_symbols", "noto_emoji", "noto_serif_tibetan",
      "noto_serif_sc_black", "shippori_antique_b1_regular",
      "mi_sans_demibold", "mi_sans_tc_demibold"};
  CHECK(entry_ids(plan) == en_main);
  CHECK_EQ(plan.entries[4].face_id, std::string("noto_emoji"));
  CHECK(!plan.entries[4].baked);
  CHECK_EQ(plan.entries[5].face_id, std::string("noto_serif_tibetan"));
  CHECK(!plan.entries[5].baked);

  CHECK(rt.stack_plan(FontRole::Main, "ja", &plan, &error));
  CHECK_EQ(plan.stack_key, std::string("ja"));
  CHECK(entry_ids(plan).size() == en_main.size());
  CHECK_EQ(plan.entries[0].face_id, std::string("oswald_medium"));
  CHECK_EQ(plan.entries[1].face_id, std::string("shippori_antique_b1_regular"));

  CHECK(rt.stack_plan(FontRole::Main, "zh-Hans", &plan, &error));
  CHECK_EQ(plan.stack_key, std::string("zh-Hans"));
  CHECK_EQ(plan.entries[1].face_id, std::string("mi_sans_demibold"));

  CHECK(rt.stack_plan(FontRole::Main, "zh-Hant", &plan, &error));
  CHECK_EQ(plan.stack_key, std::string("zh-Hant"));
  CHECK_EQ(plan.entries[1].face_id, std::string("mi_sans_tc_demibold"));

  // Spanish culture alias and table code resolve to the default stack.
  CHECK(rt.stack_plan(FontRole::Main, "es-ES", &plan, &error));
  CHECK_EQ(plan.language_id, std::string("es"));
  CHECK_EQ(plan.table_code, std::string("es"));
  CHECK_EQ(plan.stack_key, std::string("default"));
  const std::vector<std::string> es_main = entry_ids(plan);
  CHECK(rt.stack_plan(FontRole::Main, "es", &plan, &error));
  CHECK(entry_ids(plan) == es_main);
  for (const UiLanguage& lang : rt.languages()) {
    if (lang.id != "en" && lang.id != "ja" && lang.id != "zh-Hans" &&
        lang.id != "zh-Hant") {
      CHECK(rt.stack_plan(FontRole::Main, lang.id, &plan, &error));
      CHECK_EQ(plan.stack_key, std::string("default"));
      CHECK(entry_ids(plan) == es_main);
    }
  }

  // Heading stacks reorder the dedicated face to the front.
  CHECK(rt.stack_plan(FontRole::Heading, "en", &plan, &error));
  const std::vector<std::string> en_heading = {
      "noto_serif_black", "noto_serif_kr_black", "noto_serif_thai_black",
      "noto_serif_sc_black", "noto_serif_jp_black", "noto_serif_tc_black"};
  CHECK(entry_ids(plan) == en_heading);
  CHECK(rt.stack_plan(FontRole::Heading, "ja", &plan, &error));
  CHECK_EQ(plan.entries[0].face_id, std::string("noto_serif_black"));
  CHECK_EQ(plan.entries[1].face_id, std::string("noto_serif_jp_black"));
  CHECK(rt.stack_plan(FontRole::Heading, "zh-Hans", &plan, &error));
  CHECK_EQ(plan.entries[0].face_id, std::string("noto_serif_black"));
  CHECK_EQ(plan.entries[1].face_id, std::string("noto_serif_sc_black"));
  CHECK(rt.stack_plan(FontRole::Heading, "zh-Hant", &plan, &error));
  CHECK_EQ(plan.entries[0].face_id, std::string("noto_serif_black"));
  CHECK_EQ(plan.entries[1].face_id, std::string("noto_serif_tc_black"));
  CHECK_EQ(plan.entries[4].face_id, std::string("noto_serif_sc_black"));
  CHECK_EQ(plan.entries[5].face_id, std::string("noto_serif_jp_black"));

  // Single-face roles.
  CHECK(rt.stack_plan(FontRole::Accent, "en", &plan, &error));
  CHECK_EQ(plan.kind, std::string("single_face"));
  CHECK_EQ(plan.entries.size(), std::size_t{1});
  CHECK_EQ(plan.entries[0].face_id, std::string("amarante_regular"));
  CHECK(rt.stack_plan(FontRole::Prompt, "ja", &plan, &error));
  CHECK_EQ(plan.entries[0].face_id, std::string("promptfont"));
  CHECK(rt.stack_plan(FontRole::Emphasis, "zh-Hant", &plan, &error));
  CHECK_EQ(plan.entries[0].face_id, std::string("mi_sans_demibold"));

  // Errors.
  CHECK(!rt.stack_plan(FontRole::Main, "zz-ZZ", &plan, &error));
  CHECK(!error.empty());
  CHECK(!rt.stack_plan(FontRole::Main, "en", nullptr, &error));

  // Tier snapping ladders (ties prefer the smaller tier).
  int32_t snapped = 0;
  CHECK(rt.snap_size(FontRole::Main, "en", 96, &snapped, &error));
  CHECK_EQ(snapped, int32_t{96});
  CHECK(rt.snap_size(FontRole::Main, "en", 112, &snapped, &error));
  CHECK_EQ(snapped, int32_t{112});
  CHECK(rt.snap_size(FontRole::Main, "en", 52, &snapped, &error));
  CHECK_EQ(snapped, int32_t{48});
  CHECK(rt.snap_size(FontRole::Main, "en", 100, &snapped, &error));
  CHECK_EQ(snapped, int32_t{96});
  CHECK(rt.snap_size(FontRole::Heading, "en", 128, &snapped, &error));
  CHECK_EQ(snapped, int32_t{128});
  CHECK(rt.snap_size(FontRole::Heading, "en", 80, &snapped, &error));
  CHECK_EQ(snapped, int32_t{64});
  CHECK(rt.snap_size(FontRole::Heading, "en", 81, &snapped, &error));
  CHECK_EQ(snapped, int32_t{96});
  CHECK(rt.snap_size(FontRole::Accent, "en", 192, &snapped, &error));
  CHECK_EQ(snapped, int32_t{192});
  CHECK(rt.snap_size(FontRole::Accent, "en", 134, &snapped, &error));
  CHECK_EQ(snapped, int32_t{132});
  CHECK(rt.snap_size(FontRole::Prompt, "en", 116, &snapped, &error));
  CHECK_EQ(snapped, int32_t{112});
  CHECK(rt.snap_size(FontRole::Prompt, "en", 117, &snapped, &error));
  CHECK_EQ(snapped, int32_t{120});
  CHECK(rt.snap_size(FontRole::Emphasis, "en", 68, &snapped, &error));
  CHECK_EQ(snapped, int32_t{64});
  CHECK(!rt.snap_size(FontRole::Main, "zz-ZZ", 96, &snapped, &error));
  CHECK(!rt.snap_size(FontRole::Main, "en", 0, &snapped, &error));

  // d05 font stack bridge: empty resolver skips every face; bad paths fail
  // cleanly without adding anything.
  const auto none = rt.build_ui_font_stack(
      FontRole::Main, "en",
      [](const FontFaceInfo&) { return std::string(); });
  CHECK(none.plan_ok);
  CHECK(none.error.empty());
  CHECK_EQ(none.added, std::size_t{0});
  CHECK_EQ(none.skipped, none.plan.entries.size());
  CHECK_EQ(none.failed, std::size_t{0});
  CHECK_EQ(none.skipped_faces.size(), none.plan.entries.size());
  CHECK(none.stack.empty());

  const auto bad_paths = rt.build_ui_font_stack(
      FontRole::Heading, "en",
      [](const FontFaceInfo&) { return std::string("Z:/r22/does-not-exist.ttf"); });
  CHECK(bad_paths.plan_ok);
  CHECK_EQ(bad_paths.added, std::size_t{0});
  CHECK_EQ(bad_paths.failed, bad_paths.plan.entries.size());
  CHECK_EQ(bad_paths.failed_faces.size(), bad_paths.plan.entries.size());
  CHECK_EQ(bad_paths.errors.size(), bad_paths.plan.entries.size());
  CHECK(bad_paths.stack.empty());

  // Unbaked faces cannot be built even if a resolver returns a path.
  const auto unbaked = rt.build_ui_font_stack(
      FontRole::Main, "en",
      [](const FontFaceInfo& face) {
        return face.residency == "unbaked" ? std::string("X.ttf")
                                           : std::string();
      });
  CHECK(unbaked.skipped >= std::size_t{2});

  // p35: d05 font stacks carry the per-face manifest replacement policy
  // (analysis/fonts/font_atlas_manifest.json replacement_codepoints).
  const std::string fixture_dir = std::string(DG_UI_FIXTURE_FONT_DIR) + "/";
  const std::string fixture_primary = fixture_dir + "dg_fixture_primary.ttf";
  const std::string fixture_question = fixture_dir + "dg_fixture_question.ttf";
  const std::string fixture_notdef = fixture_dir + "dg_fixture_notdef.ttf";
  const auto all_fixture = [&](const FontFaceInfo&) { return fixture_primary; };
  {
    const auto main_stack = rt.build_ui_font_stack(FontRole::Main, "en", all_fixture);
    CHECK(main_stack.plan_ok);
    CHECK(main_stack.errors.empty());
    CHECK_EQ(main_stack.added, main_stack.plan.entries.size());
    CHECK_EQ(main_stack.stack.size(), main_stack.plan.entries.size());
    const auto& oswald = main_stack.stack.entry(0);
    CHECK_EQ(oswald.name, fixture_primary);
    CHECK(oswald.replacement.explicit_policy);
    CHECK(oswald.replacement.has_replacement);
    CHECK_EQ(oswald.replacement.replacement_codepoint, char32_t{63});
    const auto& thai = main_stack.stack.entry(2);
    CHECK(thai.replacement.explicit_policy);
    CHECK(!thai.replacement.has_replacement);
    CHECK_EQ(thai.replacement.replacement_codepoint, char32_t{0});
    // Unbaked faces have no atlas record -> derived candidate policy.
    const auto& emoji = main_stack.stack.entry(4);
    CHECK(!emoji.replacement.explicit_policy);
    const auto& tibetan = main_stack.stack.entry(5);
    CHECK(!tibetan.replacement.explicit_policy);
    // Missing codepoint resolves through explicit '?' policy of face 0.
    const dg::ui::ResolvedCodepoint missing = main_stack.stack.resolve(0x4E00);
    CHECK(missing.missing);
    CHECK(missing.replacement);
    CHECK(!missing.notdef);
    CHECK_EQ(missing.face_index, uint32_t{0});
    CHECK_EQ(missing.render_codepoint, char32_t{63});

    const auto heading_stack = rt.build_ui_font_stack(FontRole::Heading, "en", all_fixture);
    CHECK_EQ(heading_stack.added, heading_stack.plan.entries.size());
    const auto& noto_black = heading_stack.stack.entry(0);
    CHECK(noto_black.replacement.explicit_policy);
    CHECK(noto_black.replacement.has_replacement);
    CHECK_EQ(noto_black.replacement.replacement_codepoint, char32_t{0xFFFD});
    CHECK_EQ(heading_stack.stack.entry(1).replacement.replacement_codepoint, char32_t{63});

    const std::pair<FontRole, char32_t> single_roles[] = {
        {FontRole::Accent, 63},
        {FontRole::Prompt, 63},
        {FontRole::Emphasis, 63},
    };
    for (const auto& role_cp : single_roles) {
      const auto single = rt.build_ui_font_stack(role_cp.first, "en", all_fixture);
      CHECK_EQ(single.added, std::size_t{1});
      const auto& entry = single.stack.entry(0);
      CHECK(entry.replacement.explicit_policy);
      CHECK(entry.replacement.has_replacement);
      CHECK_EQ(entry.replacement.replacement_codepoint, role_cp.second);
    }
  }
  {
    // Explicit null policy (mi_sans_thai_demibold) forces .notdef even when
    // the face itself could provide derived candidates ('?' / U+FFFD).
    const auto thai_only = rt.build_ui_font_stack(
        FontRole::Main, "en", [&](const FontFaceInfo& face) {
          return face.id == "mi_sans_thai_demibold" ? fixture_question : std::string();
        });
    CHECK_EQ(thai_only.added, std::size_t{1});
    CHECK_EQ(thai_only.stack.size(), std::size_t{1});
    const auto& entry = thai_only.stack.entry(0);
    CHECK(entry.replacement.explicit_policy);
    CHECK(!entry.replacement.has_replacement);
    const dg::ui::ResolvedCodepoint missing = thai_only.stack.resolve(0x4E00);
    CHECK(missing.missing);
    CHECK(!missing.replacement);
    CHECK(missing.notdef);
    CHECK_EQ(missing.render_codepoint, char32_t{0});
  }
  {
    // Baked-face explicit policy is honored regardless of fixture cmap:
    // amarante_regular wants '?', noto_serif_black wants U+FFFD.
    const auto accent = rt.build_ui_font_stack(
        FontRole::Accent, "en", [&](const FontFaceInfo&) { return fixture_notdef; });
    CHECK_EQ(accent.added, std::size_t{1});
    const dg::ui::ResolvedCodepoint a_missing = accent.stack.resolve(0x4E00);
    CHECK(a_missing.missing && a_missing.replacement && !a_missing.notdef);
    CHECK_EQ(a_missing.render_codepoint, char32_t{63});
    const auto heading = rt.build_ui_font_stack(
        FontRole::Heading, "en", [&](const FontFaceInfo&) { return fixture_notdef; });
    CHECK_EQ(heading.stack.entry(0).replacement.replacement_codepoint, char32_t{0xFFFD});
    const dg::ui::ResolvedCodepoint h_missing = heading.stack.resolve(0x4E00);
    CHECK(h_missing.missing && h_missing.replacement && !h_missing.notdef);
    CHECK_EQ(h_missing.render_codepoint, char32_t{0xFFFD});
  }
}

void test_glyph_planning() {
  LocUiRuntime rt;
  if (!load_default(&rt)) {
    return;
  }

  // Direct glyph in the primary face.
  const GlyphPlan latin = rt.plan_text(FontRole::Main, "en", 96, "A");
  CHECK(latin.valid);
  CHECK(latin.ok());
  CHECK(latin.all_direct());
  CHECK(!latin.has_fallback());
  CHECK_EQ(latin.snapped_size_q4, int32_t{96});
  CHECK_EQ(latin.requested_size_q4, int32_t{96});
  CHECK(!latin.size_snapped);
  CHECK_EQ(latin.primary_face, std::string("oswald_medium"));
  CHECK(latin.has_line_metrics);
  CHECK_EQ(latin.line.line_height_q6,
           rt.atlas().find_face("oswald_medium")
               ->find_size(96)
               ->line.line_height_q6);
  CHECK_EQ(latin.glyphs.size(), std::size_t{1});
  CHECK_EQ(latin.direct, std::size_t{1});
  CHECK_EQ(latin.total_codepoints(), std::size_t{1});
  if (!latin.glyphs.empty()) {
    const GlyphPlacement& g = latin.glyphs[0];
    CHECK(g.outcome == GlyphOutcome::Direct);
    CHECK_EQ(std::string(glyph_outcome_name(g.outcome)), std::string("direct"));
    CHECK_EQ(g.codepoint, uint32_t{'A'});
    CHECK_EQ(g.face_id, std::string("oswald_medium"));
    CHECK(g.has_glyph);
    CHECK_EQ(g.render_codepoint, uint32_t{'A'});
    CHECK(g.fallback_reason.empty());
    CHECK(g.size_q4 == 96);
    if (const AtlasSizeRecord* size =
            rt.atlas().find_face("oswald_medium")->find_size(96)) {
      if (const AtlasGlyph* expected = size->find_glyph('A')) {
        CHECK_EQ(g.glyph.glyph_index, expected->glyph_index);
        CHECK_EQ(g.glyph.advance_q6, expected->advance_q6);
        CHECK_EQ(g.page, expected->page);
        CHECK_EQ(g.has_bitmap, expected->has_bitmap());
      }
    }
  }

  // Size snapping recorded on the plan.
  const GlyphPlan snapped = rt.plan_text(FontRole::Main, "en", 100, "A");
  CHECK(snapped.valid);
  CHECK_EQ(snapped.requested_size_q4, int32_t{100});
  CHECK_EQ(snapped.snapped_size_q4, int32_t{96});
  CHECK(snapped.size_snapped);

  // Multi-script coverage: each language's own label and smoke text plan with
  // direct glyphs only in main + heading roles.
  for (const UiLanguage& lang : rt.languages()) {
    const GlyphPlan label_main =
        rt.plan_key(FontRole::Main, lang.id, lang.key, 96);
    CHECK(label_main.valid);
    CHECK(label_main.key_found);
    CHECK_EQ(label_main.key, lang.key);
    CHECK_EQ(label_main.resolved_language, lang.table_code);
    CHECK_EQ(label_main.fallback_index, std::size_t{0});
    CHECK_EQ(label_main.language_id, lang.id);
    CHECK(label_main.ok());
    CHECK(label_main.all_direct());

    const GlyphPlan label_heading =
        rt.plan_key(FontRole::Heading, lang.id, lang.key, 128);
    CHECK(label_heading.valid);
    CHECK(label_heading.key_found);
    CHECK(label_heading.ok());
    CHECK(label_heading.all_direct());

    const GlyphPlan smoke_main =
        rt.plan_text(FontRole::Main, lang.id, 96, lang.smoke_text);
    CHECK(smoke_main.valid);
    CHECK(smoke_main.ok());
    CHECK(smoke_main.all_direct());
    CHECK(smoke_main.direct > 0);
    const GlyphPlan smoke_heading =
        rt.plan_text(FontRole::Heading, lang.id, 128, lang.smoke_text);
    CHECK(smoke_heading.valid);
    CHECK(smoke_heading.ok());
    CHECK(smoke_heading.all_direct());
    CHECK(smoke_heading.direct > 0);
  }

  // Missing key still plans the key text, flagged key_found=false.
  const std::string missing_key = "__R22_MISSING_KEY__";
  const GlyphPlan missing_plan =
      rt.plan_key(FontRole::Main, "en", missing_key, 96);
  CHECK(missing_plan.valid);
  CHECK(!missing_plan.key_found);
  CHECK_EQ(missing_plan.key, missing_key);
  CHECK(missing_plan.ok());
  CHECK_EQ(missing_plan.glyphs.size(),
           dg::text::utf8_length(missing_key));

  // Control characters: newline/tab/CR are layout controls, not glyphs.
  const GlyphPlan controls = rt.plan_text(FontRole::Main, "en", 96, "A\nB\rC\tD");
  CHECK(controls.valid);
  CHECK(controls.ok());
  CHECK(controls.all_direct());
  CHECK_EQ(controls.direct, std::size_t{4});
  CHECK_EQ(controls.control, std::size_t{3});
  CHECK_EQ(controls.glyphs.size(), std::size_t{7});
  if (controls.glyphs.size() == 7) {
    CHECK(controls.glyphs[0].outcome == GlyphOutcome::Direct);
    CHECK(controls.glyphs[1].outcome == GlyphOutcome::Control);
    CHECK_EQ(controls.glyphs[1].codepoint, uint32_t{10});
    CHECK_EQ(controls.glyphs[1].fallback_reason, std::string("layout_control"));
    CHECK(controls.glyphs[2].outcome == GlyphOutcome::Direct);
    CHECK(controls.glyphs[3].outcome == GlyphOutcome::Control);
    CHECK_EQ(controls.glyphs[3].codepoint, uint32_t{13});
    CHECK(controls.glyphs[4].outcome == GlyphOutcome::Direct);
    CHECK(controls.glyphs[5].outcome == GlyphOutcome::Control);
    CHECK_EQ(controls.glyphs[5].codepoint, uint32_t{9});
    CHECK(controls.glyphs[6].outcome == GlyphOutcome::Direct);
  }

  // -------------------------------------------------------------------------
  // Explicit fallback / replacement / missing-box / failure cases.
  // -------------------------------------------------------------------------
  // U+0E3F (THAI CURRENCY SYMBOL BAHT) in main/en: mi_sans_thai_demibold
  // declares the codepoint in its cmap but has no baked glyph and no
  // replacement codepoint -> explicit .notdef missing box.
  const std::string baht = "\xE0\xB8\xBF";
  const GlyphPlan baht_main = rt.plan_text(FontRole::Main, "en", 96, baht);
  CHECK(baht_main.valid);
  CHECK(baht_main.ok());
  CHECK(!baht_main.all_direct());
  CHECK(baht_main.has_fallback());
  CHECK_EQ(baht_main.direct, std::size_t{0});
  CHECK_EQ(baht_main.replacement, std::size_t{0});
  CHECK_EQ(baht_main.missing_box, std::size_t{1});
  CHECK_EQ(baht_main.primary_face, std::string("oswald_medium"));
  if (!baht_main.glyphs.empty()) {
    const GlyphPlacement& g = baht_main.glyphs[0];
    CHECK(g.outcome == GlyphOutcome::MissingBox);
    CHECK_EQ(std::string(glyph_outcome_name(g.outcome)),
             std::string("missing_box"));
    CHECK_EQ(g.face_id, std::string("mi_sans_thai_demibold"));
    CHECK(!g.has_glyph);
    CHECK_EQ(g.render_codepoint, uint32_t{0});
    CHECK_EQ(g.fallback_reason, std::string("cp_not_baked_in_stack"));
    CHECK_EQ(g.codepoint, uint32_t{0x0E3F});
  }

  // U+2190 (LEFTWARDS ARROW) in heading/en: not baked; noto_serif_kr_black
  // declares it in cmap -> replacement codepoint 63 ('?').
  const GlyphPlan arrow_heading =
      rt.plan_text(FontRole::Heading, "en", 128, "\xE2\x86\x90");
  CHECK(arrow_heading.valid);
  CHECK(arrow_heading.ok());
  CHECK(!arrow_heading.all_direct());
  CHECK(arrow_heading.has_fallback());
  CHECK_EQ(arrow_heading.replacement, std::size_t{1});
  if (!arrow_heading.glyphs.empty()) {
    const GlyphPlacement& g = arrow_heading.glyphs[0];
    CHECK(g.outcome == GlyphOutcome::Replacement);
    CHECK_EQ(std::string(glyph_outcome_name(g.outcome)),
             std::string("replacement"));
    CHECK_EQ(g.face_id, std::string("noto_serif_kr_black"));
    CHECK(g.has_glyph);
    CHECK_EQ(g.render_codepoint, uint32_t{63});
    CHECK_EQ(g.fallback_reason, std::string("cp_not_baked_in_stack"));
    CHECK_EQ(g.codepoint, uint32_t{0x2190});
  }

  // U+1F600 (GRINNING FACE) in main/en: only the unbaked noto_emoji face
  // declares it, so the first baked stack face (oswald_medium) reports a
  // replacement because the codepoint is not in the baked stack cmap.
  const GlyphPlan emoji_main =
      rt.plan_text(FontRole::Main, "en", 96, "\xF0\x9F\x98\x80");
  CHECK(emoji_main.valid);
  CHECK(emoji_main.ok());
  CHECK(!emoji_main.all_direct());
  CHECK_EQ(emoji_main.replacement, std::size_t{1});
  if (!emoji_main.glyphs.empty()) {
    const GlyphPlacement& g = emoji_main.glyphs[0];
    CHECK(g.outcome == GlyphOutcome::Replacement);
    CHECK_EQ(g.face_id, std::string("oswald_medium"));
    CHECK_EQ(g.render_codepoint, uint32_t{63});
    CHECK_EQ(g.fallback_reason, std::string("cp_not_in_stack_cmap"));
    CHECK_EQ(g.codepoint, uint32_t{0x1F600});
  }

  // U+10FFFF in heading/en: no cmap covers it -> noto_serif_black with its
  // FFFD replacement codepoint (65533).
  const GlyphPlan max_heading =
      rt.plan_text(FontRole::Heading, "en", 128, "\xF4\x8F\xBF\xBF");
  CHECK(max_heading.valid);
  CHECK(max_heading.ok());
  CHECK_EQ(max_heading.replacement, std::size_t{1});
  CHECK_EQ(max_heading.primary_face, std::string("noto_serif_black"));
  if (!max_heading.glyphs.empty()) {
    const GlyphPlacement& g = max_heading.glyphs[0];
    CHECK(g.outcome == GlyphOutcome::Replacement);
    CHECK_EQ(g.face_id, std::string("noto_serif_black"));
    CHECK_EQ(g.render_codepoint, uint32_t{65533});
    CHECK_EQ(g.fallback_reason, std::string("cp_not_in_stack_cmap"));
    CHECK_EQ(g.codepoint, uint32_t{0x10FFFF});
  }

  // U+0E3F in heading/en: noto_serif_thai_black declares it -> replacement '?'.
  const GlyphPlan baht_heading =
      rt.plan_text(FontRole::Heading, "en", 128, baht);
  CHECK(baht_heading.valid);
  CHECK(baht_heading.ok());
  CHECK_EQ(baht_heading.replacement, std::size_t{1});
  if (!baht_heading.glyphs.empty()) {
    const GlyphPlacement& g = baht_heading.glyphs[0];
    CHECK(g.outcome == GlyphOutcome::Replacement);
    CHECK_EQ(g.face_id, std::string("noto_serif_thai_black"));
    CHECK_EQ(g.render_codepoint, uint32_t{63});
    CHECK_EQ(g.fallback_reason, std::string("cp_not_baked_in_stack"));
  }

  // Malformed UTF-8 is an explicit Failure.
  const GlyphPlan invalid = rt.plan_text(FontRole::Main, "en", 96, "A\xFF" "B");
  CHECK(invalid.valid);
  CHECK(!invalid.ok());
  CHECK(!invalid.all_direct());
  CHECK_EQ(invalid.direct, std::size_t{2});
  CHECK_EQ(invalid.failure, std::size_t{1});
  CHECK_EQ(invalid.glyphs.size(), std::size_t{3});
  if (invalid.glyphs.size() == 3) {
    CHECK(invalid.glyphs[0].outcome == GlyphOutcome::Direct);
    CHECK(invalid.glyphs[1].outcome == GlyphOutcome::Failure);
    CHECK_EQ(std::string(glyph_outcome_name(invalid.glyphs[1].outcome)),
             std::string("failure"));
    CHECK_EQ(invalid.glyphs[1].fallback_reason, std::string("invalid_utf8"));
    CHECK_EQ(invalid.glyphs[1].face_id, std::string());
    CHECK(!invalid.glyphs[1].has_glyph);
    CHECK_EQ(invalid.glyphs[1].codepoint, uint32_t{0xFFFD});
    CHECK(invalid.glyphs[2].outcome == GlyphOutcome::Direct);
  }

  // Empty text is valid and empty.
  const GlyphPlan empty = rt.plan_text(FontRole::Main, "en", 96, "");
  CHECK(empty.valid);
  CHECK(empty.ok());
  CHECK(empty.all_direct());
  CHECK(empty.glyphs.empty());

  // Invalid inputs.
  const GlyphPlan bad_lang = rt.plan_text(FontRole::Main, "zz-ZZ", 96, "A");
  CHECK(!bad_lang.valid);
  CHECK(!bad_lang.ok());
  CHECK(!bad_lang.error.empty());
  const GlyphPlan bad_size = rt.plan_text(FontRole::Main, "en", 0, "A");
  CHECK(!bad_size.valid);
  CHECK(!bad_size.ok());
  CHECK(!bad_size.error.empty());
  const GlyphPlan bad_key = rt.plan_key(FontRole::Main, "zz-ZZ", "A.B", 96);
  CHECK(!bad_key.valid);
}

void test_glyph_audits_and_samples() {
  LocUiRuntime rt;
  if (!load_default(&rt)) {
    return;
  }

  const LocUiRuntime::GlyphAudit audit = rt.audit_glyphs(96, 128);
  CHECK(audit.all_ok());
  CHECK_EQ(audit.main_size_q4, int32_t{96});
  CHECK_EQ(audit.heading_size_q4, int32_t{128});
  CHECK_EQ(audit.languages, uint64_t{15});
  CHECK_EQ(audit.keys_per_language, uint64_t{1447});
  CHECK_EQ(audit.total_keys_main, uint64_t{21705});
  CHECK_EQ(audit.total_keys_heading, uint64_t{21705});
  CHECK_EQ(audit.total_codepoints_main, uint64_t{863185});
  CHECK_EQ(audit.total_codepoints_heading, uint64_t{863185});
  CHECK_EQ(audit.total_direct, uint64_t{1712214});
  CHECK_EQ(audit.total_replacement, uint64_t{0});
  CHECK_EQ(audit.total_missing_box, uint64_t{0});
  CHECK_EQ(audit.total_control, uint64_t{14156});
  CHECK_EQ(audit.total_failure, uint64_t{0});
  CHECK_EQ(audit.distinct_printable_codepoints, uint64_t{3023});
  CHECK_EQ(audit.language_rows.size(), std::size_t{15});

  uint64_t row_codepoints_sum = 0;
  for (std::size_t i = 0; i < audit.language_rows.size(); ++i) {
    const auto& row = audit.language_rows[i];
    const UiLanguage& lang = rt.languages()[i];
    CHECK_EQ(row.language_id, lang.id);
    CHECK_EQ(row.table_code, lang.table_code);
    CHECK(row.ok());
    CHECK(row.distinct_printable_codepoints > 0);
    CHECK(row.distinct_printable_codepoints <= uint64_t{3023});
    CHECK_EQ(row.main.role, std::string("main"));
    CHECK_EQ(row.heading.role, std::string("heading"));
    CHECK_EQ(row.main.requested_size_q4, int32_t{96});
    CHECK_EQ(row.main.snapped_size_q4, int32_t{96});
    CHECK_EQ(row.heading.requested_size_q4, int32_t{128});
    CHECK_EQ(row.heading.snapped_size_q4, int32_t{128});
    CHECK_EQ(row.main.keys, uint64_t{1447});
    CHECK_EQ(row.heading.keys, uint64_t{1447});
    CHECK(row.main.codepoints > 0);
    CHECK_EQ(row.main.codepoints, row.heading.codepoints);
    row_codepoints_sum += row.main.codepoints;
    CHECK_EQ(row.main.replacement, uint64_t{0});
    CHECK_EQ(row.main.missing_box, uint64_t{0});
    CHECK_EQ(row.main.failure, uint64_t{0});
    CHECK_EQ(row.heading.replacement, uint64_t{0});
    CHECK_EQ(row.heading.missing_box, uint64_t{0});
    CHECK_EQ(row.heading.failure, uint64_t{0});
    CHECK_EQ(row.main.keys_with_missing, uint64_t{0});
    CHECK_EQ(row.heading.keys_with_missing, uint64_t{0});
    CHECK_EQ(row.main.missing_lookups, uint64_t{0});
    CHECK_EQ(row.heading.missing_lookups, uint64_t{0});
    CHECK_EQ(row.main.fallback_lookups, uint64_t{0});
    CHECK_EQ(row.heading.fallback_lookups, uint64_t{0});
    CHECK(row.main.ok());
    CHECK(row.heading.ok());
    CHECK(row.main.missing_keys.empty());
    CHECK(row.heading.missing_keys.empty());
    uint64_t main_faces = 0;
    for (const auto& kv : row.main.face_usage) {
      CHECK(rt.is_face_baked(kv.first));
      CHECK(kv.second > 0);
      main_faces += kv.second;
    }
    uint64_t heading_faces = 0;
    for (const auto& kv : row.heading.face_usage) {
      CHECK(rt.is_face_baked(kv.first));
      CHECK(kv.second > 0);
      heading_faces += kv.second;
    }
    CHECK_EQ(main_faces, row.main.direct);
    CHECK_EQ(heading_faces, row.heading.direct);
    CHECK_EQ(row.main.direct + row.main.control, row.main.codepoints);
    CHECK_EQ(row.heading.direct + row.heading.control,
             row.heading.codepoints);
    CHECK(row.main.face_usage.count("oswald_medium") == 1);
  }
  CHECK_EQ(row_codepoints_sum, uint64_t{863185});

  // Every language's dedicated script face is exercised.
  CHECK(audit.language_rows[0].main.face_usage.at("oswald_medium") > 0);
  CHECK(audit.language_rows[1].main.face_usage.at("oswald_medium") > 0);
  CHECK(audit.language_rows[1].main.face_usage.at(
            "shippori_antique_b1_regular") > 0);
  CHECK(audit.language_rows[2].main.face_usage.at("mi_sans_demibold") > 0);
  CHECK(audit.language_rows[3].main.face_usage.at("mi_sans_tc_demibold") > 0);
  CHECK(audit.language_rows[4].main.face_usage.at("min_sans_semibold") > 0);
  CHECK(audit.language_rows[14].main.face_usage.at(
            "mi_sans_thai_demibold") > 0);
  CHECK(audit.language_rows[0].heading.face_usage.at("noto_serif_black") > 0);
  CHECK(audit.language_rows[1].heading.face_usage.at(
            "noto_serif_jp_black") > 0);
  CHECK(audit.language_rows[2].heading.face_usage.at(
            "noto_serif_sc_black") > 0);
  CHECK(audit.language_rows[3].heading.face_usage.at(
            "noto_serif_tc_black") > 0);
  CHECK(audit.language_rows[4].heading.face_usage.at(
            "noto_serif_kr_black") > 0);
  CHECK(audit.language_rows[14].heading.face_usage.at(
            "noto_serif_thai_black") > 0);

  // Single-face role audits cover every baked glyph of each face.
  const std::vector<LocUiRuntime::SingleRoleAudit> singles =
      rt.audit_single_roles();
  CHECK_EQ(singles.size(), std::size_t{3});
  std::map<std::string, LocUiRuntime::SingleRoleAudit> by_role;
  for (const auto& row : singles) {
    CHECK(row.ok());
    CHECK(row.all_direct());
    CHECK(row.summary.valid);
    CHECK(row.summary.failure == 0);
    CHECK(row.summary.replacement == 0);
    CHECK(row.summary.missing_box == 0);
    CHECK_EQ(row.summary.codepoints, row.summary.direct);
    by_role[row.role] = row;
  }
  CHECK_EQ(by_role.size(), std::size_t{3});
  if (by_role.size() == 3) {
    const auto& accent = by_role.at("accent");
    CHECK_EQ(accent.face_id, std::string("amarante_regular"));
    CHECK_EQ(accent.requested_size_q4, int32_t{192});
    CHECK_EQ(accent.snapped_size_q4, int32_t{192});
    CHECK_EQ(accent.summary.codepoints, uint64_t{95});
    CHECK_EQ(accent.summary.direct, uint64_t{95});
    const auto& prompt = by_role.at("prompt");
    CHECK_EQ(prompt.face_id, std::string("promptfont"));
    CHECK_EQ(prompt.requested_size_q4, int32_t{112});
    CHECK_EQ(prompt.snapped_size_q4, int32_t{112});
    CHECK_EQ(prompt.summary.codepoints, uint64_t{1339});
    const auto& emphasis = by_role.at("emphasis");
    CHECK_EQ(emphasis.face_id, std::string("mi_sans_demibold"));
    CHECK_EQ(emphasis.requested_size_q4, int32_t{112});
    CHECK_EQ(emphasis.snapped_size_q4, int32_t{112});
    CHECK_EQ(emphasis.summary.codepoints, uint64_t{1428});
  }

  // Per-language sample keys and smoke text.
  for (const UiLanguage& lang : rt.languages()) {
    const auto keys = rt.sample_keys_for_language(lang);
    CHECK(keys.size() >= 6);
    CHECK(std::find(keys.begin(), keys.end(), lang.key) != keys.end());
    CHECK(std::find(keys.begin(), keys.end(), "SYS_STARTUP_000") != keys.end());
    for (const std::string& pk : rt.index().placeholder_key_list) {
      CHECK(std::find(keys.begin(), keys.end(), pk) != keys.end());
    }
    const LocUiRuntime::LanguageSampleAudit samples =
        rt.audit_samples(lang, 96, 128);
    CHECK_EQ(samples.language_id, lang.id);
    CHECK_EQ(samples.table_code, lang.table_code);
    CHECK(samples.ok());
    CHECK(samples.all_direct());
    CHECK_EQ(samples.samples.size(), keys.size());
    CHECK(samples.smoke_main.ok());
    CHECK(samples.smoke_main.all_direct());
    CHECK(samples.smoke_main.direct > 0);
    CHECK(samples.smoke_heading.ok());
    CHECK(samples.smoke_heading.all_direct());
    CHECK(samples.smoke_heading.direct > 0);
    bool saw_startup_bare = false;
    for (const auto& sample : samples.samples) {
      CHECK(sample.found);
      CHECK(sample.ok());
      CHECK(sample.all_direct());
      CHECK_EQ(sample.resolved_language, lang.table_code);
      CHECK_EQ(sample.fallback_index, std::size_t{0});
      CHECK(sample.main.valid);
      CHECK(sample.heading.valid);
      CHECK_EQ(sample.main.codepoints, sample.text_codepoints);
      CHECK_EQ(sample.heading.codepoints, sample.text_codepoints);
      CHECK_EQ(sample.main.replacement, uint64_t{0});
      CHECK_EQ(sample.main.missing_box, uint64_t{0});
      CHECK_EQ(sample.main.failure, uint64_t{0});
      CHECK_EQ(sample.heading.replacement, uint64_t{0});
      CHECK_EQ(sample.heading.missing_box, uint64_t{0});
      CHECK_EQ(sample.heading.failure, uint64_t{0});
      if (sample.key == "SYS_STARTUP_000") {
        saw_startup_bare = true;
        CHECK_EQ(sample.resolved_key,
                 std::string("SYS_STARTUP.SYS_STARTUP_000"));
      }
    }
    CHECK(saw_startup_bare);
  }
}

// ---------------------------------------------------------------------------
// 7. Boot bridge
// ---------------------------------------------------------------------------

#ifdef DG_LOC_UI_HAVE_BOOT
void test_boot_bridge() {
  using namespace dg::gameplay::boot;

  LocUiRuntime rt;
  if (!load_default(&rt)) {
    return;
  }

  const auto bindings = boot_language_bindings(rt);
  CHECK_EQ(bindings.size(), std::size_t{15});
  const auto& boot_langs = supported_languages();
  CHECK_EQ(boot_langs.size(), std::size_t{15});
  for (std::size_t i = 0; i < bindings.size() && i < 15; ++i) {
    const BootLanguageBinding& row = bindings[i];
    const UiLanguage& lang = rt.languages()[i];
    CHECK_EQ(row.order, static_cast<int>(i));
    CHECK_EQ(row.ui_language_id, lang.id);
    CHECK_EQ(row.boot_code, std::string(boot_langs[i].code));
    CHECK_EQ(row.boot_code, lang.supported_language_culture);
    CHECK_EQ(row.display_key, std::string(boot_langs[i].display_key));
    CHECK_EQ(row.table_key, lang.key);
    CHECK_EQ(row.ui_label, lang.ui_label);
    CHECK(row.label_found);
    CHECK_EQ(row.resolved_label, lang.ui_label);
    CHECK_EQ(row.resolved_language, lang.table_code);
    CHECK_EQ(row.fallback_index, std::size_t{0});
    CHECK(row.boot_language_found);
    CHECK(row.matches_boot);
  }
  CHECK(boot_languages_match(rt));
  CHECK_EQ(rt.selected_language(), std::string("en"));

  // Boot/font/save code helpers.
  CHECK_EQ(boot_language_code_for(rt, "es"), std::string("es-ES"));
  CHECK_EQ(boot_language_code_for(rt, "es-ES"), std::string("es-ES"));
  CHECK_EQ(boot_language_code_for(rt, "zh-Hans"), std::string("zh-Hans"));
  CHECK_EQ(boot_language_code_for(rt, "pt-BR"), std::string("pt-BR"));
  CHECK_EQ(boot_language_code_for(rt, "unknown"), std::string());

  // Localized boot notice in all 15 languages.
  for (const UiLanguage& lang : rt.languages()) {
    const BootNotice notice = resolve_boot_notice(rt, "SYS_STARTUP_000", lang.id);
    CHECK(notice.found);
    CHECK_EQ(notice.requested_key, std::string("SYS_STARTUP_000"));
    CHECK_EQ(notice.resolved_key, std::string("SYS_STARTUP.SYS_STARTUP_000"));
    CHECK_EQ(notice.ui_language_id, lang.id);
    CHECK_EQ(notice.table_code, lang.table_code);
    CHECK_EQ(notice.resolved_language, lang.table_code);
    CHECK_EQ(notice.fallback_index, std::size_t{0});
    CHECK(!notice.text.empty());
    if (lang.id == "en") {
      CHECK_EQ(notice.text, std::string("Pact sealed."));
    }
  }
  const BootNotice direct =
      resolve_boot_notice(rt, "SYS_STARTUP.SYS_STARTUP_000", "ja");
  CHECK(direct.found);
  CHECK_EQ(direct.resolved_key, std::string("SYS_STARTUP.SYS_STARTUP_000"));
  CHECK_EQ(direct.resolved_language, std::string("ja"));
  CHECK_EQ(direct.ui_language_id, std::string("ja"));

  // Default key/language use the selected language.
  CHECK(rt.select_language("de"));
  const BootNotice selected_notice = resolve_boot_notice(rt);
  CHECK(selected_notice.found);
  CHECK_EQ(selected_notice.ui_language_id, std::string("de"));
  CHECK_EQ(selected_notice.resolved_language, std::string("de"));
  CHECK_EQ(selected_notice.resolved_key,
           std::string("SYS_STARTUP.SYS_STARTUP_000"));

  // Unknown notice key is reported as missing, not fabricated.
  const BootNotice unknown_notice =
      resolve_boot_notice(rt, "__R22_NO_SUCH_NOTICE__", "en");
  CHECK(!unknown_notice.found);
  CHECK_EQ(unknown_notice.text, std::string("__R22_NO_SUCH_NOTICE__"));

  // Applying boot/save/font codes selects the canonical runtime id.
  CHECK(apply_boot_language(rt, "es-ES"));
  CHECK_EQ(rt.selected_language(), std::string("es"));
  CHECK(apply_boot_language(rt, "zh-hans"));
  CHECK_EQ(rt.selected_language(), std::string("zh-Hans"));
  CHECK(apply_boot_language(rt, "pt-br"));
  CHECK_EQ(rt.selected_language(), std::string("pt-BR"));
  rt.clear_diagnostics();
  CHECK(!apply_boot_language(rt, "zz-ZZ"));
  CHECK_EQ(rt.selected_language(), std::string("pt-BR"));
  CHECK(rt.diagnostics().empty());

  // BootCallbacks wiring.
  BootCallbacks callbacks = make_boot_callbacks(rt);
  CHECK(static_cast<bool>(callbacks.apply_language));
  CHECK(callbacks.apply_language("fr"));
  CHECK_EQ(rt.selected_language(), std::string("fr"));
  CHECK(callbacks.apply_language("es-ES"));
  CHECK_EQ(rt.selected_language(), std::string("es"));
  CHECK(!callbacks.apply_language("zz-ZZ"));
  CHECK_EQ(rt.selected_language(), std::string("es"));

  // BootSystemData persistence helpers.
  BootSystemData data;
  CHECK(!set_boot_saved_language(rt, "es", nullptr));
  CHECK_EQ(boot_saved_language_ui_id(rt, data), std::string());
  CHECK(set_boot_saved_language(rt, "es", &data));
  CHECK(data.has_saved_language);
  CHECK_EQ(data.language_code, std::string("es-ES"));
  CHECK_EQ(boot_saved_language_ui_id(rt, data), std::string("es"));
  CHECK(!set_boot_saved_language(rt, "zz-ZZ", &data));
  CHECK_EQ(data.language_code, std::string("es-ES"));
  BootSystemData bad_data;
  bad_data.has_saved_language = true;
  bad_data.language_code = "zz-ZZ";
  CHECK_EQ(boot_saved_language_ui_id(rt, bad_data), std::string());

  // configure_boot_runtime validation and seeding.
  BootConfig config;
  BootOptions options;
  options.system_language_code = "es-ES";
  const BootRuntimeBinding seeded =
      configure_boot_runtime(rt, &options, &config);
  CHECK(seeded.ok);
  CHECK(seeded.error.empty());
  CHECK_EQ(seeded.initial_ui_language, std::string("es"));
  CHECK_EQ(seeded.initial_boot_code, std::string("es-ES"));
  CHECK(seeded.languages_match);
  CHECK_EQ(seeded.language_count, std::size_t{15});
  CHECK(seeded.notice.found);
  CHECK_EQ(seeded.notice.resolved_language, std::string("es"));
  CHECK_EQ(options.notice_text, seeded.notice.text);
  CHECK_EQ(rt.selected_language(), std::string("es"));

  // Unsupported system language falls back to config.default_language.
  config.default_language = "ja";
  BootOptions unknown_system;
  unknown_system.system_language_code = "zz-ZZ";
  const BootRuntimeBinding fallback =
      configure_boot_runtime(rt, &unknown_system, &config);
  CHECK(fallback.ok);
  CHECK_EQ(fallback.initial_ui_language, std::string("ja"));
  CHECK_EQ(fallback.initial_boot_code, std::string("ja"));
  CHECK(fallback.notice.found);
  CHECK_EQ(fallback.notice.resolved_language, std::string("ja"));
  CHECK_EQ(unknown_system.notice_text, fallback.notice.text);

  // Errors: null options, invalid config, unloaded runtime.
  BootRuntimeBinding bad = configure_boot_runtime(rt, nullptr, &config);
  CHECK(!bad.ok);
  CHECK(!bad.error.empty());
  BootConfig invalid_config = config;
  invalid_config.default_language = "zz-ZZ";
  BootOptions ok_options;
  bad = configure_boot_runtime(rt, &ok_options, &invalid_config);
  CHECK(!bad.ok);
  CHECK(bad.error.find("invalid boot config") != std::string::npos);
  LocUiRuntime unloaded;
  bad = configure_boot_runtime(unloaded, &ok_options, nullptr);
  CHECK(!bad.ok);
  CHECK(!bad.error.empty());

  // BootFlow integration: first run stops at LanguageSelect with the seed
  // language, localizes the notice, and confirm applies "es-ES" -> es.
  auto fast_config = []() {
    BootConfig cfg;
    cfg.timing.splash_seconds = 0.05;
    cfg.timing.min_loading_seconds = 0.05;
    cfg.timing.load_timeout_seconds = 1.0;
    cfg.timing.fade_in_seconds = 0.1;
    cfg.timing.hold_seconds = 0.1;
    cfg.timing.min_input_seconds = 0.2;
    cfg.timing.timeout_seconds = 0.5;
    cfg.timing.logo_fallback_duration_seconds = 0.1;
    return cfg;
  };
  auto run_until = [](dg::core::StateMachine& machine, auto predicate,
                      int max_steps = 2000) {
    int steps = 0;
    while (steps < max_steps && !predicate()) {
      machine.step(1.0 / 60.0);
      ++steps;
    }
    return steps;
  };

  rt.select_language("en");
  BootConfig flow_config = fast_config();
  BootOptions flow_options;
  flow_options.system_language_code = "es-ES";
  const BootRuntimeBinding flow_binding =
      configure_boot_runtime(rt, &flow_options, &flow_config);
  CHECK(flow_binding.ok);
  CHECK_EQ(rt.selected_language(), std::string("es"));

  auto assets = std::make_shared<MemoryBootAssetSource>(
      flow_config.required_assets);
  auto save = std::make_shared<MemoryBootSaveStore>();
  auto media = std::make_shared<SyntheticBootMediaPlayer>();
  BootDependencies deps;
  deps.assets = assets;
  deps.save_store = save;
  deps.media = media;
  deps.callbacks = make_boot_callbacks(rt);

  BootFlow flow(flow_config, flow_options, deps);
  auto ctx = flow.context();
  dg::core::StateMachine machine;
  flow.install(machine);
  const int to_language = run_until(machine, [&ctx]() {
    return ctx->phase == BootPhase::LanguageSelect;
  });
  CHECK(to_language > 0);
  CHECK(ctx->phase == BootPhase::LanguageSelect);
  CHECK(ctx->needs_language_select);
  CHECK_EQ(ctx->selected_language_index, 8);
  CHECK_EQ(ctx->active_language_code, std::string("es-ES"));
  CHECK_EQ(ctx->notice_text, flow_options.notice_text);
  CHECK_EQ(ctx->notice_text, flow_binding.notice.text);
  CHECK_EQ(std::string(machine.top_name()), std::string("language_select"));
  CHECK_EQ(rt.selected_language(), std::string("es"));

  // Confirm the seeded selection -> BootFlow calls apply_language("es-ES").
  machine.events().push(boot_events::kConfirm);
  machine.step(1.0 / 60.0);
  CHECK(ctx->phase == BootPhase::Title);
  CHECK(ctx->title_reached);
  CHECK(!ctx->needs_language_select);
  CHECK_EQ(ctx->active_language_code, std::string("es-ES"));
  CHECK_EQ(rt.selected_language(), std::string("es"));
  CHECK(save->stored_data().has_saved_language);
  CHECK_EQ(save->stored_data().language_code, std::string("es-ES"));
  CHECK_EQ(boot_saved_language_ui_id(rt, save->stored_data()),
           std::string("es"));

  // Saved-language BootFlow: "fr" is stored -> no picker, notice remains
  // localized for the configured language.
  BootSystemData saved_data;
  saved_data.has_played_boot_flow = true;
  saved_data.has_saved_language = true;
  saved_data.language_code = "fr";
  saved_data.has_game_save = true;
  auto saved_store = std::make_shared<MemoryBootSaveStore>(saved_data);
  auto saved_assets = std::make_shared<MemoryBootAssetSource>(
      flow_config.required_assets);
  auto saved_media = std::make_shared<SyntheticBootMediaPlayer>();
  BootConfig saved_config = fast_config();
  BootOptions saved_options;
  saved_options.system_language_code = "fr";
  const BootRuntimeBinding saved_binding =
      configure_boot_runtime(rt, &saved_options, &saved_config);
  CHECK(saved_binding.ok);
  CHECK_EQ(rt.selected_language(), std::string("fr"));
  BootDependencies saved_deps;
  saved_deps.assets = saved_assets;
  saved_deps.save_store = saved_store;
  saved_deps.media = saved_media;
  saved_deps.callbacks = make_boot_callbacks(rt);
  BootFlow saved_flow(saved_config, saved_options, saved_deps);
  auto saved_ctx = saved_flow.context();
  dg::core::StateMachine saved_machine;
  saved_flow.install(saved_machine);
  run_until(saved_machine, [&saved_ctx]() {
    return saved_ctx->phase == BootPhase::Title;
  }, 200);
  CHECK(saved_ctx->phase == BootPhase::Title);
  CHECK(saved_ctx->title_reached);
  CHECK(!saved_ctx->needs_language_select);
  CHECK_EQ(saved_ctx->active_language_code, std::string("fr"));
  CHECK_EQ(saved_ctx->selected_language_index, 6);
  CHECK_EQ(saved_ctx->notice_text, saved_binding.notice.text);
  CHECK_EQ(rt.selected_language(), std::string("fr"));
  CHECK(saved_ctx->title_continue_enabled);
}
#endif  // DG_LOC_UI_HAVE_BOOT

// ---------------------------------------------------------------------------
// 8. Deterministic report builder
// ---------------------------------------------------------------------------

#ifdef DG_LOC_UI_HAVE_REPORT
const dg::text::JsonValue* find_path(const dg::text::JsonValue& root,
                                     std::initializer_list<const char*> keys) {
  const dg::text::JsonValue* cur = &root;
  for (const char* key : keys) {
    if (cur == nullptr) {
      return nullptr;
    }
    cur = cur->find(key);
  }
  return cur;
}

bool json_bool(const dg::text::JsonValue& root,
               std::initializer_list<const char*> keys) {
  const auto* v = find_path(root, keys);
  return v != nullptr && v->is_bool() && v->bool_value;
}

double json_number(const dg::text::JsonValue& root,
                   std::initializer_list<const char*> keys) {
  const auto* v = find_path(root, keys);
  return (v != nullptr && v->is_number()) ? v->number_value : -1.0;
}

std::string json_string(const dg::text::JsonValue& root,
                        std::initializer_list<const char*> keys) {
  const auto* v = find_path(root, keys);
  return (v != nullptr && v->is_string()) ? v->string_value : std::string();
}

void test_report_builder() {
  IntegrationReportOptions options;
  options.repo_root = kRepoRoot;
  const IntegrationReportResult first = build_integration_report(options);
  CHECK(first.ok);
  CHECK(first.all_checks);
  CHECK(first.error.empty());
  CHECK(!first.json.empty());
  CHECK(first.json.back() == '\n');
  CHECK(first.json.find('\r') == std::string::npos);

  const IntegrationReportResult second = build_integration_report(options);
  CHECK(first.json == second.json);

  dg::text::JsonValue root;
  bool parsed = false;
  try {
    root = dg::text::parse_json(first.json, "loc_ui_integration_report.json");
    parsed = root.is_object();
  } catch (const std::exception& e) {
    std::cout << "  report parse error: " << e.what() << "\n";
  }
  CHECK(parsed);
  if (!parsed) {
    return;
  }
  CHECK_EQ(json_string(root, {"schema"}),
           std::string("dg.loc-ui-integration-report/1"));
  CHECK(json_bool(root, {"summary", "all_ok"}));
  CHECK_EQ(json_number(root, {"summary", "dataset", "keys"}), 1447.0);
  CHECK_EQ(json_number(root, {"summary", "dataset", "languages"}), 15.0);
  CHECK_EQ(json_number(root, {"summary", "dataset", "values"}), 21705.0);
  CHECK_EQ(json_number(root, {"summary", "dataset", "glyph_plan_keys"}),
           43410.0);
  CHECK_EQ(json_number(root, {"summary", "dataset", "stack_plans"}), 75.0);
  CHECK_EQ(json_number(root, {"summary", "dataset", "atlas_pages"}), 47.0);
  CHECK_EQ(json_number(root, {"summary", "dataset", "atlas_glyph_records"}),
           92157.0);
  CHECK_EQ(json_number(root, {"glyph_coverage", "totals", "direct"}),
           1712214.0);
  CHECK_EQ(json_number(root, {"glyph_coverage", "totals", "replacement"}), 0.0);
  CHECK_EQ(json_number(root, {"glyph_coverage", "totals", "missing_box"}), 0.0);
  CHECK_EQ(json_number(root, {"glyph_coverage", "totals", "failure"}), 0.0);
  CHECK_EQ(json_number(root, {"glyph_coverage", "totals", "control"}),
           14156.0);
  CHECK_EQ(json_number(root, {"glyph_coverage", "totals",
                              "distinct_printable_codepoints"}),
           3023.0);
  CHECK(json_bool(root, {"glyph_coverage", "totals", "all_ok"}));
  CHECK_EQ(json_number(root, {"placeholders", "issues"}), 0.0);
  CHECK_EQ(json_number(root, {"placeholders", "format_samples_ok"}), 45.0);
  CHECK_EQ(json_number(root, {"placeholders", "format_probe_languages_ok"}),
           15.0);
  CHECK(json_bool(root, {"boot", "languages_match"}));
  CHECK(json_bool(root, {"boot", "notices_all_found"}));
  CHECK(json_bool(root, {"diagnostics", "scenarios", "language_switch", "ok"}));
  CHECK(json_bool(root, {"diagnostics", "scenarios", "missing_key", "ok"}));
  CHECK(json_bool(root, {"diagnostics", "scenarios", "fallback_lookup_ja", "ok"}));
  CHECK(json_bool(
      root, {"diagnostics", "scenarios", "fallback_lookup_es_419", "ok"}));
  CHECK(json_bool(root, {"diagnostics", "scenarios", "invalid_patch_rejected",
                         "ok"}));
  CHECK(json_bool(root, {"diagnostics", "scenarios", "format_error", "ok"}));
  CHECK_EQ(json_number(root, {"diagnostics", "events_total"}), 6.0);

  const auto* checks = find_path(root, {"summary", "checks"});
  CHECK(checks != nullptr && checks->is_object());
  if (checks != nullptr && checks->is_object()) {
    CHECK_EQ(checks->object_items.size(), std::size_t{9});
    for (const auto& kv : checks->object_items) {
      CHECK(kv.second.is_bool() && kv.second.bool_value);
    }
  }
  const auto* failed = find_path(root, {"summary", "failed_checks"});
  CHECK(failed != nullptr && failed->is_array() && failed->array_items.empty());
  const auto* languages = find_path(root, {"languages"});
  CHECK(languages != nullptr && languages->is_array());
  if (languages != nullptr) {
    CHECK_EQ(languages->array_items.size(), std::size_t{15});
  }
  const auto* bindings = find_path(root, {"boot", "bindings"});
  CHECK(bindings != nullptr && bindings->is_array());
  if (bindings != nullptr) {
    CHECK_EQ(bindings->array_items.size(), std::size_t{15});
  }
}
#endif  // DG_LOC_UI_HAVE_REPORT

void run_test(const char* name, void (*fn)()) {
  const int before_checks = g_checks;
  const int before_failures = g_failures;
  try {
    fn();
  } catch (const std::exception& e) {
    ++g_failures;
    std::cout << "  UNCAUGHT EXCEPTION in " << name << ": " << e.what() << "\n";
  } catch (...) {
    ++g_failures;
    std::cout << "  UNCAUGHT UNKNOWN EXCEPTION in " << name << "\n";
  }
  const int checks = g_checks - before_checks;
  const int failures = g_failures - before_failures;
  std::cout << (failures == 0 ? "[ OK ] " : "[FAIL] ") << name << " ("
            << checks << " checks, " << failures << " failures)\n";
}

}  // namespace

int main() {
  run_test("load_and_dataset_integrity", test_load_and_dataset_integrity);
  run_test("runtime_options_variants", test_runtime_options_variants);
  run_test("language_resolution_and_switching",
           test_language_resolution_and_switching);
  run_test("language_menu", test_language_menu);
  run_test("lookups_fallbacks_and_patches",
           test_lookups_fallbacks_and_patches);
  run_test("placeholders_and_format", test_placeholders_and_format);
  run_test("font_stacks", test_font_stacks);
  run_test("glyph_planning", test_glyph_planning);
  run_test("glyph_audits_and_samples", test_glyph_audits_and_samples);
#ifdef DG_LOC_UI_HAVE_BOOT
  run_test("boot_bridge", test_boot_bridge);
#endif
#ifdef DG_LOC_UI_HAVE_REPORT
  run_test("report_builder", test_report_builder);
#endif
  std::cout << "TOTAL: " << g_checks << " checks, " << g_failures
            << " failure(s)\n";
  return g_failures == 0 ? 0 : 1;
}
