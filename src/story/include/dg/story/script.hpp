// Clean-room EventScript data model and decoded-JSON loader (task r02).
//
// The model mirrors the derived schema / decoded payload format produced by
// tools/gameplay/event_script_decoder.py. Property values are kept as the
// dependency-free dg::save::Json DOM so callers can inspect raw decoded
// properties without a second serialization layer.
#pragma once

#include <cstddef>
#include <cstdint>
#include <map>
#include <optional>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>

#include "dg/save/error.hpp"
#include "dg/save/json.hpp"

namespace dg {
namespace story {

using Json = save::Json;

struct Export {
  int export_index = -1;
  std::string name;
  std::string class_name;
  int outer_export_index = -1;
  int top_level_order = -1;
  Json properties = Json::object();
  std::map<std::string, std::string, std::less<>> property_types;

  const Json* property(std::string_view key) const {
    return properties.find(key);
  }
  bool has_property(std::string_view key) const {
    return properties.contains(key);
  }
};

struct Script {
  std::string asset_path;
  std::string category;
  int root_export_index = -1;
  std::vector<int> execution_order;
  std::vector<Export> exports;
  std::unordered_map<int, std::size_t> export_index_to_slot;

  void rebuild_index();
  const Export* find_export(int export_index) const;
  const Export* find_export_by_name(std::string_view name) const;
  std::optional<std::size_t> execution_position(int export_index) const;
};

// `/Game/A/B/CS_X.CS_X` -> `/Game/A/B/CS_X` when the suffix after the last
// dot equals the basename. Other strings are returned trimmed of whitespace.
std::string normalize_script_path(std::string_view path);
std::string script_basename(std::string_view path);

bool property_bool(const Export& export_value, std::string_view key,
                   bool fallback = false);
int64_t property_int(const Export& export_value, std::string_view key,
                     int64_t fallback = 0);
double property_number(const Export& export_value, std::string_view key,
                       double fallback = 0.0);
std::string property_string(const Export& export_value, std::string_view key,
                            std::string_view fallback = {});
std::string property_enum_suffix(const Export& export_value,
                                 std::string_view key,
                                 std::string_view fallback = {});

// Resolves an array of `{package_index, name}` references. The decoded format
// uses 1-based package_index values that map to export_index = package_index-1
// (verified by the Python decoder against every decoded export). For
// convenience a bare integer or `{export_index: N}` reference is also accepted
// when constructing synthetic scripts.
std::vector<int> property_refs(const Export& export_value, std::string_view key);

// Extracts a human-readable identity from decoded struct values:
// `instanced_struct.properties.Path`, `Path`, `TagName`, or `Name`.
std::string struct_value_summary(const Json& value);
std::string instanced_property_summary(const Export& export_value,
                                       std::string_view key);
std::string text_key(const Json& value);

class ScriptLibrary {
 public:
  static save::Result<ScriptLibrary> load_from_file(const std::string& path);
  static save::Result<ScriptLibrary> load_from_json_text(std::string_view text);

  // Rebuilds the export index and registers the script under its asset path,
  // normalized path and (when unambiguous) basename. Returns false when the
  // asset path is empty or already registered.
  bool add_script(Script script);

  const Script* find(std::string_view path_or_alias) const;
  std::size_t size() const { return scripts_.size(); }
  bool empty() const { return scripts_.empty(); }
  const std::vector<Script>& scripts() const { return scripts_; }
  void clear();

 private:
  void index_aliases(std::size_t slot);

  std::vector<Script> scripts_;
  std::unordered_map<std::string, std::size_t> by_alias_;
};

}  // namespace story
}  // namespace dg
