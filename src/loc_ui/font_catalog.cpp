#include "loc_ui/font_catalog.h"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <limits>
#include <set>
#include <sstream>
#include <stdexcept>

#include "src/text/json_lite.h"
#include "src/text/loc_language.h"

namespace dg::loc_ui {
namespace {

std::string read_text_file(const std::string& path) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    throw std::runtime_error("cannot open file: " + path);
  }
  std::ostringstream buffer;
  buffer << in.rdbuf();
  if (!in.good() && !in.eof()) {
    throw std::runtime_error("failed to read file: " + path);
  }
  return buffer.str();
}

std::string join_source(const std::string& prefix, const std::string& file) {
  if (prefix.empty()) {
    return file;
  }
  if (prefix.back() == '/' || prefix.back() == '\\') {
    return prefix + file;
  }
  return prefix + "/" + file;
}

const dg::text::JsonValue& require_member(const dg::text::JsonValue& object,
                                          std::string_view key,
                                          const std::string& source) {
  if (!object.is_object()) {
    throw std::runtime_error(source + ": expected JSON object");
  }
  const dg::text::JsonValue* value = object.find(key);
  if (value == nullptr) {
    throw std::runtime_error(source + ": missing field \"" + std::string(key) + "\"");
  }
  return *value;
}

std::string require_string(const dg::text::JsonValue& object, std::string_view key,
                           const std::string& source) {
  const dg::text::JsonValue& value = require_member(object, key, source);
  if (!value.is_string()) {
    throw std::runtime_error(source + ": field \"" + std::string(key) +
                             "\" must be a string");
  }
  return value.string_value;
}

std::string optional_string(const dg::text::JsonValue& object, std::string_view key,
                            const std::string& source, const std::string& fallback = {}) {
  if (!object.is_object()) {
    throw std::runtime_error(source + ": expected JSON object");
  }
  const dg::text::JsonValue* value = object.find(key);
  if (value == nullptr || value->is_null()) {
    return fallback;
  }
  if (!value->is_string()) {
    throw std::runtime_error(source + ": field \"" + std::string(key) +
                             "\" must be a string");
  }
  return value->string_value;
}

uint64_t require_uint(const dg::text::JsonValue& object, std::string_view key,
                      const std::string& source) {
  const dg::text::JsonValue& value = require_member(object, key, source);
  if (!value.is_number()) {
    throw std::runtime_error(source + ": field \"" + std::string(key) +
                             "\" must be a number");
  }
  const double d = value.number_value;
  if (!std::isfinite(d) || d < 0.0 || d > 9007199254740992.0 ||
      std::floor(d) != d) {
    throw std::runtime_error(source + ": field \"" + std::string(key) +
                             "\" must be a non-negative integer");
  }
  return static_cast<uint64_t>(d);
}

std::string canonical_tag(const std::string& raw, const std::string& source,
                          const char* field) {
  std::string canonical;
  if (!dg::text::try_normalize_language_tag(raw, &canonical)) {
    throw std::runtime_error(source + ": field \"" + field +
                             "\" has an invalid language tag \"" + raw + "\"");
  }
  return canonical;
}

uint32_t parse_hex_codepoint(const std::string& token, const std::string& source) {
  if (token.empty() || token.size() > 6) {
    throw std::runtime_error(source + ": invalid hex codepoint \"" + token + "\"");
  }
  uint32_t value = 0;
  for (char c : token) {
    value <<= 4;
    if (c >= '0' && c <= '9') {
      value |= static_cast<uint32_t>(c - '0');
    } else if (c >= 'a' && c <= 'f') {
      value |= static_cast<uint32_t>(c - 'a' + 10);
    } else if (c >= 'A' && c <= 'F') {
      value |= static_cast<uint32_t>(c - 'A' + 10);
    } else {
      throw std::runtime_error(source + ": invalid hex codepoint \"" + token + "\"");
    }
  }
  if (value > 0x10FFFFu) {
    throw std::runtime_error(source + ": codepoint out of Unicode range \"" + token + "\"");
  }
  return value;
}

std::vector<FontCmapRange> parse_cmap_ranges(const std::string& ranges,
                                             const std::string& source) {
  std::vector<FontCmapRange> out;
  if (ranges.empty()) {
    return out;
  }
  size_t pos = 0;
  while (pos <= ranges.size()) {
    const size_t comma = ranges.find(',', pos);
    const std::string token =
        comma == std::string::npos ? ranges.substr(pos) : ranges.substr(pos, comma - pos);
    if (token.empty()) {
      throw std::runtime_error(source + ": empty range token");
    }
    const size_t dots = token.find("..");
    FontCmapRange range;
    if (dots == std::string::npos) {
      range.first = range.last = parse_hex_codepoint(token, source);
    } else {
      if (token.find("..", dots + 2) != std::string::npos) {
        throw std::runtime_error(source + ": malformed range \"" + token + "\"");
      }
      range.first = parse_hex_codepoint(token.substr(0, dots), source);
      range.last = parse_hex_codepoint(token.substr(dots + 2), source);
    }
    if (range.first > range.last) {
      throw std::runtime_error(source + ": descending range \"" + token + "\"");
    }
    if (!out.empty() && range.first <= out.back().last) {
      throw std::runtime_error(source + ": overlapping or unsorted ranges near \"" +
                               token + "\"");
    }
    out.push_back(range);
    if (comma == std::string::npos) {
      break;
    }
    pos = comma + 1;
  }
  return out;
}

}  // namespace

const char* font_role_name(FontRole role) {
  switch (role) {
    case FontRole::Main: return "main";
    case FontRole::Heading: return "heading";
    case FontRole::Accent: return "accent";
    case FontRole::Prompt: return "prompt";
    case FontRole::Emphasis: return "emphasis";
  }
  return "main";
}

bool try_parse_font_role(std::string_view name, FontRole* out) {
  if (name == "main") {
    if (out) *out = FontRole::Main;
    return true;
  }
  if (name == "heading") {
    if (out) *out = FontRole::Heading;
    return true;
  }
  if (name == "accent") {
    if (out) *out = FontRole::Accent;
    return true;
  }
  if (name == "prompt") {
    if (out) *out = FontRole::Prompt;
    return true;
  }
  if (name == "emphasis") {
    if (out) *out = FontRole::Emphasis;
    return true;
  }
  return false;
}

std::vector<FontRole> all_font_roles() {
  return {FontRole::Main, FontRole::Heading, FontRole::Accent, FontRole::Prompt,
          FontRole::Emphasis};
}

bool FontFaceInfo::cmap_contains(uint32_t codepoint) const {
  if (cmap_ranges.empty()) {
    return false;
  }
  const auto it = std::upper_bound(
      cmap_ranges.begin(), cmap_ranges.end(), codepoint,
      [](uint32_t cp, const FontCmapRange& range) { return cp < range.first; });
  if (it == cmap_ranges.begin()) {
    return false;
  }
  const FontCmapRange& range = *(it - 1);
  return codepoint >= range.first && codepoint <= range.last;
}

bool FontCatalog::load(std::string_view font_manifest_json,
                       std::string_view cmap_ranges_json,
                       const std::string& source_prefix,
                       std::string* error) {
  try {
    const std::string manifest_source =
        join_source(source_prefix, "data/ui/font_manifest.json");
    const std::string cmap_source =
        join_source(source_prefix, "data/ui/font_cmap_ranges.json");
    const dg::text::JsonValue manifest =
        dg::text::parse_json(font_manifest_json, manifest_source);
    const dg::text::JsonValue cmap =
        dg::text::parse_json(cmap_ranges_json, cmap_source);
    if (!manifest.is_object()) {
      throw std::runtime_error(manifest_source + ": expected top-level object");
    }
    if (!cmap.is_object()) {
      throw std::runtime_error(cmap_source + ": expected top-level object");
    }

    FontCatalog parsed;
    parsed.schema_ = require_string(manifest, "schema", manifest_source);
    if (parsed.schema_ != "dg.font-manifest/1") {
      throw std::runtime_error(manifest_source + ": unsupported schema \"" +
                               parsed.schema_ + "\"");
    }
    parsed.cmap_schema_ = require_string(cmap, "schema", cmap_source);
    if (parsed.cmap_schema_ != "dg.font-cmaps/1") {
      throw std::runtime_error(cmap_source + ": unsupported schema \"" +
                               parsed.cmap_schema_ + "\"");
    }

    const dg::text::JsonValue& faces = require_member(manifest, "faces", manifest_source);
    if (!faces.is_object() || faces.object_items.empty()) {
      throw std::runtime_error(manifest_source + ": \"faces\" must be a non-empty object");
    }
    for (const auto& kv : faces.object_items) {
      const dg::text::JsonValue& value = kv.second;
      if (!value.is_object()) {
        throw std::runtime_error(manifest_source + ": face \"" + kv.first +
                                 "\" must be an object");
      }
      FontFaceInfo face;
      face.id = kv.first;
      face.stem = optional_string(value, "stem", manifest_source);
      face.format = optional_string(value, "format", manifest_source);
      face.kind = optional_string(value, "kind", manifest_source);
      face.family = optional_string(value, "family", manifest_source);
      face.style = optional_string(value, "style", manifest_source);
      face.asset_path = optional_string(value, "asset_path", manifest_source);
      face.residency = optional_string(value, "residency", manifest_source);
      face.sha256 = optional_string(value, "sha256", manifest_source);
      if (value.find("priority") != nullptr) {
        face.priority = static_cast<uint32_t>(require_uint(value, "priority", manifest_source));
      }
      if (value.find("glyph_count") != nullptr) {
        face.glyph_count =
            static_cast<uint32_t>(require_uint(value, "glyph_count", manifest_source));
      }
      if (value.find("cmap_codepoints") != nullptr) {
        face.cmap_codepoints =
            static_cast<uint32_t>(require_uint(value, "cmap_codepoints", manifest_source));
      }
      if (value.find("bytes") != nullptr) {
        face.bytes = static_cast<uint32_t>(require_uint(value, "bytes", manifest_source));
      }
      const dg::text::JsonValue* roles = value.find("roles");
      if (roles != nullptr) {
        if (!roles->is_array()) {
          throw std::runtime_error(manifest_source + ": face \"" + kv.first +
                                   "\" roles must be an array");
        }
        for (const dg::text::JsonValue& item : roles->array_items) {
          if (!item.is_string()) {
            throw std::runtime_error(manifest_source + ": face \"" + kv.first +
                                     "\" roles must contain strings");
          }
          face.roles.push_back(item.string_value);
        }
      }
      parsed.faces_.emplace(face.id, std::move(face));
    }

    const dg::text::JsonValue& roles = require_member(manifest, "roles", manifest_source);
    if (!roles.is_object() || roles.object_items.empty()) {
      throw std::runtime_error(manifest_source + ": \"roles\" must be a non-empty object");
    }
    for (const auto& kv : roles.object_items) {
      const dg::text::JsonValue& value = kv.second;
      FontRoleInfo role;
      role.name = kv.first;
      if (!value.is_object()) {
        throw std::runtime_error(manifest_source + ": role \"" + kv.first +
                                 "\" must be an object");
      }
      role.kind = optional_string(value, "kind", manifest_source);
      if (role.kind != "composite" && role.kind != "single_face") {
        throw std::runtime_error(manifest_source + ": role \"" + kv.first +
                                 "\" has unsupported kind \"" + role.kind + "\"");
      }
      role.default_face = optional_string(value, "default_face", manifest_source);
      role.asset_path = optional_string(value, "asset_path", manifest_source);
      const dg::text::JsonValue* fallbacks = value.find("fallback_faces");
      if (fallbacks != nullptr) {
        if (!fallbacks->is_array()) {
          throw std::runtime_error(manifest_source + ": role \"" + kv.first +
                                   "\" fallback_faces must be an array");
        }
        for (const dg::text::JsonValue& item : fallbacks->array_items) {
          if (!item.is_string()) {
            throw std::runtime_error(manifest_source + ": role \"" + kv.first +
                                     "\" fallback_faces must contain strings");
          }
          role.fallback_faces.push_back(item.string_value);
        }
      }
      if (role.default_face.empty() || parsed.faces_.count(role.default_face) == 0) {
        throw std::runtime_error(manifest_source + ": role \"" + kv.first +
                                 "\" default_face is missing from faces");
      }
      for (const std::string& fallback : role.fallback_faces) {
        if (parsed.faces_.count(fallback) == 0) {
          throw std::runtime_error(manifest_source + ": role \"" + kv.first +
                                   "\" fallback face \"" + fallback + "\" is unknown");
        }
      }
      parsed.roles_.push_back(std::move(role));
    }

    const dg::text::JsonValue& stacks = require_member(manifest, "stacks", manifest_source);
    if (!stacks.is_object()) {
      throw std::runtime_error(manifest_source + ": \"stacks\" must be an object");
    }
    for (const auto& stack_role_kv : stacks.object_items) {
      FontRoleInfo* role = nullptr;
      for (FontRoleInfo& candidate : parsed.roles_) {
        if (candidate.name == stack_role_kv.first) {
          role = &candidate;
          break;
        }
      }
      if (role == nullptr) {
        throw std::runtime_error(manifest_source + ": stacks for unknown role \"" +
                                 stack_role_kv.first + "\"");
      }
      if (!stack_role_kv.second.is_object()) {
        throw std::runtime_error(manifest_source + ": stacks for role \"" +
                                 stack_role_kv.first + "\" must be an object");
      }
      for (const auto& key_kv : stack_role_kv.second.object_items) {
        if (!key_kv.second.is_array()) {
          throw std::runtime_error(manifest_source + ": stack \"" + stack_role_kv.first +
                                   "/" + key_kv.first + "\" must be an array");
        }
        std::vector<FontStackEntryInfo> entries;
        std::set<std::string> seen;
        for (const dg::text::JsonValue& item : key_kv.second.array_items) {
          if (!item.is_object()) {
            throw std::runtime_error(manifest_source + ": stack entries must be objects");
          }
          FontStackEntryInfo entry;
          entry.face = require_string(item, "face", manifest_source);
          entry.origin = optional_string(item, "origin", manifest_source);
          entry.load = optional_string(item, "load", manifest_source);
          if (parsed.faces_.count(entry.face) == 0) {
            throw std::runtime_error(manifest_source + ": stack \"" +
                                     stack_role_kv.first + "/" + key_kv.first +
                                     "\" references unknown face \"" + entry.face + "\"");
          }
          if (!seen.insert(entry.face).second) {
            throw std::runtime_error(manifest_source + ": stack \"" +
                                     stack_role_kv.first + "/" + key_kv.first +
                                     "\" repeats face \"" + entry.face + "\"");
          }
          entries.push_back(std::move(entry));
        }
        if (entries.empty()) {
          throw std::runtime_error(manifest_source + ": stack \"" +
                                   stack_role_kv.first + "/" + key_kv.first +
                                   "\" is empty");
        }
        role->stacks.emplace(key_kv.first, std::move(entries));
      }
    }

    const dg::text::JsonValue& languages =
        require_member(manifest, "languages", manifest_source);
    if (!languages.is_array() || languages.array_items.empty()) {
      throw std::runtime_error(manifest_source + ": \"languages\" must be a non-empty array");
    }
    std::set<std::string> seen_ids;
    std::set<int> seen_orders;
    for (const dg::text::JsonValue& item : languages.array_items) {
      if (!item.is_object()) {
        throw std::runtime_error(manifest_source + ": language entries must be objects");
      }
      FontLanguageInfo lang;
      lang.id = require_string(item, "id", manifest_source);
      lang.table_code_raw = require_string(item, "table_code", manifest_source);
      lang.table_code = canonical_tag(lang.table_code_raw, manifest_source, "table_code");
      lang.order = static_cast<int>(require_uint(item, "order", manifest_source));
      const dg::text::JsonValue* composite = item.find("composite_culture");
      if (composite != nullptr && !composite->is_null()) {
        if (!composite->is_string()) {
          throw std::runtime_error(manifest_source + ": composite_culture must be a string or null");
        }
        lang.has_composite_culture = !composite->string_value.empty();
        lang.composite_culture = composite->string_value;
      }
      lang.stack_key = require_string(item, "stack_key", manifest_source);
      lang.smoke_text = optional_string(item, "smoke_text", manifest_source);
      if (!seen_ids.insert(lang.id).second) {
        throw std::runtime_error(manifest_source + ": duplicate language id \"" +
                                 lang.id + "\"");
      }
      if (!seen_orders.insert(lang.order).second) {
        throw std::runtime_error(manifest_source + ": duplicate language order");
      }
      parsed.languages_.push_back(std::move(lang));
    }
    std::sort(parsed.languages_.begin(), parsed.languages_.end(),
              [](const FontLanguageInfo& a, const FontLanguageInfo& b) {
                return a.order < b.order;
              });

    // Validate that every composite role has a stack for every language's
    // stack_key, and every single-face role references an existing face.
    for (const FontLanguageInfo& lang : parsed.languages_) {
      for (const FontRoleInfo& role : parsed.roles_) {
        if (role.kind == "composite") {
          if (role.stacks.count(lang.stack_key) == 0) {
            throw std::runtime_error(manifest_source + ": role \"" + role.name +
                                     "\" has no stack \"" + lang.stack_key +
                                     "\" for language \"" + lang.id + "\"");
          }
        }
      }
    }

    // Parse the cmap range manifest and attach intervals to faces.
    const dg::text::JsonValue& cmap_faces = require_member(cmap, "faces", cmap_source);
    if (!cmap_faces.is_object()) {
      throw std::runtime_error(cmap_source + ": \"faces\" must be an object");
    }
    if (cmap_faces.object_items.size() != parsed.faces_.size()) {
      throw std::runtime_error(cmap_source + ": faces count does not match font_manifest");
    }
    for (const auto& kv : cmap_faces.object_items) {
      auto face_it = parsed.faces_.find(kv.first);
      if (face_it == parsed.faces_.end()) {
        throw std::runtime_error(cmap_source + ": face \"" + kv.first +
                                 "\" is not present in font_manifest");
      }
      const dg::text::JsonValue& value = kv.second;
      if (!value.is_object()) {
        throw std::runtime_error(cmap_source + ": face \"" + kv.first +
                                 "\" must be an object");
      }
      FontFaceInfo& face = face_it->second;
      const std::string stem = optional_string(value, "stem", cmap_source);
      if (!stem.empty() && !face.stem.empty() && stem != face.stem) {
        throw std::runtime_error(cmap_source + ": face \"" + kv.first +
                                 "\" stem mismatch with font_manifest");
      }
      const std::string sha = optional_string(value, "sha256", cmap_source);
      if (!sha.empty() && !face.sha256.empty() && sha != face.sha256) {
        throw std::runtime_error(cmap_source + ": face \"" + kv.first +
                                 "\" sha256 mismatch with font_manifest");
      }
      const uint64_t declared_count = require_uint(value, "codepoint_count", cmap_source);
      const std::string ranges_text = require_string(value, "ranges", cmap_source);
      face.cmap_ranges = parse_cmap_ranges(
          ranges_text, cmap_source + ": face \"" + kv.first + "\"");
      uint64_t computed = 0;
      for (const FontCmapRange& range : face.cmap_ranges) {
        computed += static_cast<uint64_t>(range.last - range.first) + 1u;
      }
      if (computed != declared_count) {
        throw std::runtime_error(cmap_source + ": face \"" + kv.first +
                                 "\" codepoint_count mismatch (" +
                                 std::to_string(computed) + " vs " +
                                 std::to_string(declared_count) + ")");
      }
      if (face.cmap_codepoints != 0 && computed != face.cmap_codepoints) {
        throw std::runtime_error(manifest_source + ": face \"" + kv.first +
                                 "\" cmap_codepoints does not match cmap_ranges");
      }
      face.cmap_codepoints = static_cast<uint32_t>(computed);
    }
    for (const auto& kv : parsed.faces_) {
      if (kv.second.cmap_ranges.empty()) {
        throw std::runtime_error(cmap_source + ": missing cmap ranges for face \"" +
                                 kv.first + "\"");
      }
    }

    parsed.loaded_ = true;
    *this = std::move(parsed);
    return true;
  } catch (const std::exception& e) {
    if (error != nullptr) {
      *error = e.what();
    }
    return false;
  }
}

bool FontCatalog::load_files(const std::string& font_manifest_path,
                             const std::string& cmap_ranges_path,
                             std::string* error) {
  try {
    const std::string manifest_text = read_text_file(font_manifest_path);
    const std::string cmap_text = read_text_file(cmap_ranges_path);
    return load(manifest_text, cmap_text, {}, error);
  } catch (const std::exception& e) {
    if (error != nullptr) {
      *error = e.what();
    }
    return false;
  }
}

const FontLanguageInfo* FontCatalog::find_language(std::string_view ui_language_id) const {
  std::string canonical;
  if (dg::text::try_normalize_language_tag(ui_language_id, &canonical)) {
    for (const FontLanguageInfo& lang : languages_) {
      std::string lang_canonical;
      if (dg::text::try_normalize_language_tag(lang.id, &lang_canonical) &&
          lang_canonical == canonical) {
        return &lang;
      }
    }
  }
  for (const FontLanguageInfo& lang : languages_) {
    if (lang.id == ui_language_id) {
      return &lang;
    }
  }
  return nullptr;
}

const FontLanguageInfo* FontCatalog::find_language_by_table(
    std::string_view table_code) const {
  std::string canonical;
  if (!dg::text::try_normalize_language_tag(table_code, &canonical)) {
    canonical = std::string(table_code);
  }
  const FontLanguageInfo* found = nullptr;
  for (const FontLanguageInfo& lang : languages_) {
    if (lang.table_code == canonical) {
      if (found != nullptr) {
        return nullptr;  // ambiguous
      }
      found = &lang;
    }
  }
  return found;
}

const FontRoleInfo* FontCatalog::find_role(std::string_view role_name) const {
  for (const FontRoleInfo& role : roles_) {
    if (role.name == role_name) {
      return &role;
    }
  }
  return nullptr;
}

const FontFaceInfo* FontCatalog::find_face(std::string_view face_id) const {
  const auto it = faces_.find(std::string(face_id));
  return it == faces_.end() ? nullptr : &it->second;
}

bool FontCatalog::stack_plan(FontRole role, std::string_view ui_language_id,
                             FontStackPlan* out, std::string* error) const {
  if (!loaded_) {
    if (error) *error = "FontCatalog is not loaded";
    return false;
  }
  if (out == nullptr) {
    if (error) *error = "FontCatalog::stack_plan: null output";
    return false;
  }
  const FontRoleInfo* role_info = find_role(font_role_name(role));
  if (role_info == nullptr) {
    if (error) *error = std::string("unknown font role: ") + font_role_name(role);
    return false;
  }
  const FontLanguageInfo* lang = find_language(ui_language_id);
  if (lang == nullptr) {
    if (error) *error = "unknown UI language: " + std::string(ui_language_id);
    return false;
  }
  FontStackPlan plan;
  plan.role = role_info->name;
  plan.language_id = lang->id;
  plan.table_code = lang->table_code;
  plan.kind = role_info->kind;
  if (role_info->kind == "composite") {
    plan.stack_key = lang->stack_key;
    const auto it = role_info->stacks.find(lang->stack_key);
    if (it == role_info->stacks.end()) {
      if (error) {
        *error = "role \"" + role_info->name + "\" has no stack \"" +
                 lang->stack_key + "\" for language \"" + lang->id + "\"";
      }
      return false;
    }
    for (const FontStackEntryInfo& entry : it->second) {
      FontStackPlanEntry planned;
      planned.face_id = entry.face;
      planned.origin = entry.origin;
      planned.load = entry.load;
      plan.entries.push_back(std::move(planned));
    }
  } else {
    plan.stack_key.clear();
    FontStackPlanEntry planned;
    planned.face_id = role_info->default_face;
    planned.origin = "default";
    const FontFaceInfo* face = find_face(role_info->default_face);
    planned.load = face != nullptr ? face->residency : std::string();
    plan.entries.push_back(std::move(planned));
  }
  if (plan.entries.empty()) {
    if (error) *error = "empty stack for role " + role_info->name;
    return false;
  }
  *out = std::move(plan);
  return true;
}

uint64_t FontCatalog::total_cmap_codepoints() const {
  uint64_t total = 0;
  for (const auto& kv : faces_) {
    total += kv.second.cmap_codepoints;
  }
  return total;
}

}  // namespace dg::loc_ui
