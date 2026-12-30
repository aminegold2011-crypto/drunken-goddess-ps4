// Catalog of the x03 font manifest (`dg.font-manifest/1`) and cmap range
// manifest (`dg.font-cmaps/1`).
//
// Provides the 15-language -> stack-key mapping, per-role face stacks and
// codepoint membership queries without loading any sfnt binaries. The baked
// atlas side (`dg.font-atlas/1`) is handled by font_atlas_reader.h.
#pragma once

#include <cstdint>
#include <map>
#include <string>
#include <string_view>
#include <vector>

namespace dg::loc_ui {

enum class FontRole { Main, Heading, Accent, Prompt, Emphasis };

const char* font_role_name(FontRole role);
bool try_parse_font_role(std::string_view name, FontRole* out);
std::vector<FontRole> all_font_roles();

struct FontCmapRange {
  uint32_t first = 0;
  uint32_t last = 0;
};

struct FontFaceInfo {
  std::string id;
  std::string stem;
  std::string format;
  std::string kind;
  std::string family;
  std::string style;
  std::string asset_path;
  std::string residency;
  uint32_t priority = 0;
  uint32_t glyph_count = 0;
  uint32_t cmap_codepoints = 0;
  uint32_t bytes = 0;
  std::string sha256;
  std::vector<std::string> roles;
  std::vector<FontCmapRange> cmap_ranges;

  bool has_cmap() const { return !cmap_ranges.empty(); }
  bool cmap_contains(uint32_t codepoint) const;
};

struct FontStackEntryInfo {
  std::string face;
  std::string origin;
  std::string load;
};

struct FontRoleInfo {
  std::string name;
  std::string kind;  // "composite" or "single_face"
  std::string default_face;
  std::vector<std::string> fallback_faces;
  std::string asset_path;
  std::map<std::string, std::vector<FontStackEntryInfo>> stacks;

  bool is_composite() const { return kind == "composite"; }
};

struct FontLanguageInfo {
  std::string id;            // UI culture id, e.g. "es-ES", "zh-Hans"
  std::string table_code_raw;
  std::string table_code;    // canonical BCP 47 tag, e.g. "es", "zh-Hans"
  int order = 0;
  bool has_composite_culture = false;
  std::string composite_culture;
  std::string stack_key;
  std::string smoke_text;
};

struct FontStackPlanEntry {
  std::string face_id;
  std::string origin;
  std::string load;
  bool baked = false;  // filled by LocUiRuntime; catalog leaves false
};

struct FontStackPlan {
  std::string role;
  std::string language_id;
  std::string table_code;
  std::string kind;  // "composite" or "single_face"
  std::string stack_key;
  std::vector<FontStackPlanEntry> entries;
};

class FontCatalog {
 public:
  bool load(std::string_view font_manifest_json,
            std::string_view cmap_ranges_json,
            const std::string& source_prefix = {},
            std::string* error = nullptr);
  bool load_files(const std::string& font_manifest_path,
                  const std::string& cmap_ranges_path,
                  std::string* error = nullptr);

  bool loaded() const { return loaded_; }
  const std::string& schema() const { return schema_; }
  const std::string& cmap_schema() const { return cmap_schema_; }
  const std::vector<FontLanguageInfo>& languages() const { return languages_; }
  const std::vector<FontRoleInfo>& roles() const { return roles_; }
  const std::map<std::string, FontFaceInfo>& faces() const { return faces_; }

  const FontLanguageInfo* find_language(std::string_view ui_language_id) const;
  const FontLanguageInfo* find_language_by_table(std::string_view table_code) const;
  const FontRoleInfo* find_role(std::string_view role_name) const;
  const FontFaceInfo* find_face(std::string_view face_id) const;

  // Ordered face stack for (role, UI language id). Composite roles pick
  // stacks[role][language.stack_key]; single-face roles yield one entry for
  // role.default_face. Returns false with *error when inputs are invalid.
  bool stack_plan(FontRole role, std::string_view ui_language_id,
                  FontStackPlan* out, std::string* error = nullptr) const;

  // Total declared cmap codepoints across all faces (computed from ranges).
  uint64_t total_cmap_codepoints() const;

 private:
  bool loaded_ = false;
  std::string schema_;
  std::string cmap_schema_;
  std::vector<FontLanguageInfo> languages_;
  std::vector<FontRoleInfo> roles_;
  std::map<std::string, FontFaceInfo> faces_;
};

}  // namespace dg::loc_ui
