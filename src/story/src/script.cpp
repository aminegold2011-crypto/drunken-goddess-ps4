#include "dg/story/script.hpp"

#include <fstream>
#include <sstream>
#include <utility>

namespace dg {
namespace story {

namespace {

std::string_view trim_view(std::string_view value) {
  std::size_t begin = 0;
  while (begin < value.size() &&
         (value[begin] == ' ' || value[begin] == '\t' ||
          value[begin] == '\r' || value[begin] == '\n')) {
    ++begin;
  }
  std::size_t end = value.size();
  while (end > begin &&
         (value[end - 1] == ' ' || value[end - 1] == '\t' ||
          value[end - 1] == '\r' || value[end - 1] == '\n')) {
    --end;
  }
  return value.substr(begin, end - begin);
}

std::string_view after_last_colon(std::string_view value) {
  const std::size_t pos = value.rfind(':');
  if (pos == std::string_view::npos) {
    return value;
  }
  return value.substr(pos + 1);
}

std::string extract_summary(const Json& value) {
  if (value.is_string()) {
    return value.as_string();
  }
  if (!value.is_object()) {
    return {};
  }
  const Json* instanced = value.find("instanced_struct");
  if (instanced != nullptr && instanced->is_object()) {
    const Json* properties = instanced->find("properties");
    if (properties != nullptr && properties->is_object()) {
      for (const char* key : {"Path", "Tag", "TagName", "Name"}) {
        const Json* candidate = properties->find(key);
        if (candidate == nullptr) {
          continue;
        }
        std::string summary = extract_summary(*candidate);
        if (!summary.empty()) {
          return summary;
        }
      }
    }
  }
  for (const char* key : {"Path", "TagName", "Tag", "Name"}) {
    const Json* candidate = value.find(key);
    if (candidate == nullptr) {
      continue;
    }
    std::string summary = extract_summary(*candidate);
    if (!summary.empty()) {
      return summary;
    }
  }
  return {};
}

save::Error validation_error(const std::string& message) {
  return save::Error::make(save::ErrorCode::ValidationFailed, message);
}

bool read_optional_int(const Json& object, std::string_view key, int& out) {
  const Json* value = object.find(key);
  if (value == nullptr || value->is_null()) {
    out = -1;
    return true;
  }
  if (!value->is_integer()) {
    return false;
  }
  out = static_cast<int>(value->as_int());
  return true;
}

}  // namespace

void Script::rebuild_index() {
  export_index_to_slot.clear();
  export_index_to_slot.reserve(exports.size());
  for (std::size_t i = 0; i < exports.size(); ++i) {
    if (exports[i].export_index >= 0) {
      export_index_to_slot[exports[i].export_index] = i;
    }
  }
}

const Export* Script::find_export(int export_index) const {
  const auto it = export_index_to_slot.find(export_index);
  if (it == export_index_to_slot.end()) {
    return nullptr;
  }
  return &exports[it->second];
}

const Export* Script::find_export_by_name(std::string_view name) const {
  for (const Export& export_value : exports) {
    if (export_value.name == name) {
      return &export_value;
    }
  }
  return nullptr;
}

std::optional<std::size_t> Script::execution_position(int export_index) const {
  for (std::size_t i = 0; i < execution_order.size(); ++i) {
    if (execution_order[i] == export_index) {
      return i;
    }
  }
  return std::nullopt;
}

std::string normalize_script_path(std::string_view path) {
  const std::string_view trimmed = trim_view(path);
  const std::size_t slash = trimmed.rfind('/');
  const std::size_t dot = trimmed.rfind('.');
  if (dot != std::string_view::npos &&
      (slash == std::string_view::npos || dot > slash) &&
      dot + 1 < trimmed.size()) {
    const std::string_view suffix = trimmed.substr(dot + 1);
    const std::string_view basename =
        slash == std::string_view::npos
            ? trimmed.substr(0, dot)
            : trimmed.substr(slash + 1, dot - slash - 1);
    if (basename == suffix) {
      return std::string(trimmed.substr(0, dot));
    }
  }
  return std::string(trimmed);
}

std::string script_basename(std::string_view path) {
  const std::string normalized = normalize_script_path(path);
  const std::size_t slash = normalized.rfind('/');
  if (slash == std::string::npos) {
    return normalized;
  }
  return normalized.substr(slash + 1);
}

bool property_bool(const Export& export_value, std::string_view key,
                   bool fallback) {
  const Json* value = export_value.property(key);
  if (value == nullptr) {
    return fallback;
  }
  if (value->is_bool()) {
    return value->as_bool();
  }
  if (value->is_integer()) {
    return value->as_int() != 0;
  }
  return fallback;
}

int64_t property_int(const Export& export_value, std::string_view key,
                     int64_t fallback) {
  const Json* value = export_value.property(key);
  if (value == nullptr) {
    return fallback;
  }
  if (value->is_integer()) {
    return value->as_int();
  }
  if (value->is_real()) {
    return static_cast<int64_t>(value->as_double());
  }
  return fallback;
}

double property_number(const Export& export_value, std::string_view key,
                       double fallback) {
  const Json* value = export_value.property(key);
  if (value == nullptr) {
    return fallback;
  }
  if (value->is_number()) {
    return value->as_double();
  }
  return fallback;
}

std::string property_string(const Export& export_value, std::string_view key,
                            std::string_view fallback) {
  const Json* value = export_value.property(key);
  if (value == nullptr || !value->is_string()) {
    return std::string(fallback);
  }
  return value->as_string();
}

std::string property_enum_suffix(const Export& export_value,
                                 std::string_view key,
                                 std::string_view fallback) {
  const std::string text = property_string(export_value, key, fallback);
  return std::string(after_last_colon(text));
}

std::vector<int> property_refs(const Export& export_value, std::string_view key) {
  std::vector<int> refs;
  const Json* value = export_value.property(key);
  if (value == nullptr || !value->is_array()) {
    return refs;
  }
  for (const Json& item : value->as_array()) {
    if (item.is_integer()) {
      const int64_t raw = item.as_int();
      if (raw >= 0) {
        refs.push_back(static_cast<int>(raw));
      }
      continue;
    }
    if (!item.is_object()) {
      continue;
    }
    const Json* package_index = item.find("package_index");
    if (package_index != nullptr && package_index->is_integer()) {
      const int64_t raw = package_index->as_int();
      if (raw > 0) {
        refs.push_back(static_cast<int>(raw - 1));
      }
      continue;
    }
    const Json* export_index = item.find("export_index");
    if (export_index != nullptr && export_index->is_integer()) {
      const int64_t raw = export_index->as_int();
      if (raw >= 0) {
        refs.push_back(static_cast<int>(raw));
      }
    }
  }
  return refs;
}

std::string struct_value_summary(const Json& value) {
  return extract_summary(value);
}

std::string instanced_property_summary(const Export& export_value,
                                       std::string_view key) {
  const Json* value = export_value.property(key);
  if (value == nullptr) {
    return {};
  }
  return extract_summary(*value);
}

std::string text_key(const Json& value) {
  if (value.is_string()) {
    return value.as_string();
  }
  if (!value.is_object()) {
    return {};
  }
  const Json* key = value.find("key");
  if (key != nullptr && key->is_string() && !key->as_string().empty()) {
    return key->as_string();
  }
  const Json* source = value.find("source_string");
  if (source != nullptr && source->is_string()) {
    return source->as_string();
  }
  return {};
}

save::Result<ScriptLibrary> ScriptLibrary::load_from_file(
    const std::string& path) {
  std::ifstream input(path, std::ios::binary);
  if (!input) {
    return save::Result<ScriptLibrary>::failure(
        save::ErrorCode::IoError, "cannot open decoded EventScript JSON: " + path);
  }
  std::ostringstream buffer;
  buffer << input.rdbuf();
  if (input.bad()) {
    return save::Result<ScriptLibrary>::failure(
        save::ErrorCode::IoError, "failed while reading: " + path);
  }
  return load_from_json_text(buffer.str());
}

save::Result<ScriptLibrary> ScriptLibrary::load_from_json_text(
    std::string_view text) {
  save::Result<Json> parsed = save::parse_json(text);
  if (!parsed.ok()) {
    return save::Result<ScriptLibrary>::failure(
        save::ErrorCode::ParseError,
        "EventScript JSON parse error: " + parsed.error().message);
  }
  const Json& root = parsed.value();
  if (!root.is_object()) {
    return save::Result<ScriptLibrary>::failure(
        validation_error("decoded EventScript root must be a JSON object"));
  }
  const Json* assets = root.find("assets");
  if (assets == nullptr || !assets->is_array()) {
    return save::Result<ScriptLibrary>::failure(
        validation_error("decoded EventScript JSON is missing an assets array"));
  }

  ScriptLibrary library;
  std::size_t asset_index = 0;
  for (const Json& asset : assets->as_array()) {
    const std::string prefix = "assets[" + std::to_string(asset_index) + "]: ";
    ++asset_index;
    if (!asset.is_object()) {
      return save::Result<ScriptLibrary>::failure(
          validation_error(prefix + "expected object"));
    }
    const Json* asset_path = asset.find("asset_path");
    if (asset_path == nullptr || !asset_path->is_string() ||
        asset_path->as_string().empty()) {
      return save::Result<ScriptLibrary>::failure(
          validation_error(prefix + "missing string asset_path"));
    }
    const Json* exports = asset.find("exports");
    if (exports == nullptr || !exports->is_array()) {
      return save::Result<ScriptLibrary>::failure(
          validation_error(prefix + "missing exports array"));
    }
    const Json* order = asset.find("execution_order_export_indices");
    if (order == nullptr || !order->is_array()) {
      return save::Result<ScriptLibrary>::failure(
          validation_error(prefix + "missing execution_order_export_indices array"));
    }

    Script script;
    script.asset_path = asset_path->as_string();
    const Json* category = asset.find("event_script_category");
    if (category != nullptr && category->is_string()) {
      script.category = category->as_string();
    }
    const Json* root_index = asset.find("root_export_index");
    if (root_index == nullptr || !root_index->is_integer()) {
      return save::Result<ScriptLibrary>::failure(
          validation_error(prefix + "missing integer root_export_index"));
    }
    script.root_export_index = static_cast<int>(root_index->as_int());

    script.exports.reserve(exports->as_array().size());
    for (const Json& export_json : exports->as_array()) {
      if (!export_json.is_object()) {
        return save::Result<ScriptLibrary>::failure(
            validation_error(prefix + "export entry must be an object"));
      }
      const Json* export_index = export_json.find("export_index");
      const Json* name = export_json.find("name");
      const Json* class_name = export_json.find("class_name");
      if (export_index == nullptr || !export_index->is_integer() ||
          name == nullptr || !name->is_string() || class_name == nullptr ||
          !class_name->is_string()) {
        return save::Result<ScriptLibrary>::failure(validation_error(
            prefix + "export is missing export_index/name/class_name"));
      }
      Export export_value;
      export_value.export_index = static_cast<int>(export_index->as_int());
      export_value.name = name->as_string();
      export_value.class_name = class_name->as_string();
      if (!read_optional_int(export_json, "outer_export_index",
                             export_value.outer_export_index)) {
        return save::Result<ScriptLibrary>::failure(
            validation_error(prefix + "outer_export_index must be integer or null"));
      }
      if (!read_optional_int(export_json, "top_level_order",
                             export_value.top_level_order)) {
        return save::Result<ScriptLibrary>::failure(
            validation_error(prefix + "top_level_order must be integer or null"));
      }
      const Json* properties = export_json.find("properties");
      if (properties != nullptr) {
        if (!properties->is_array()) {
          return save::Result<ScriptLibrary>::failure(
              validation_error(prefix + "properties must be an array"));
        }
        for (const Json& property : properties->as_array()) {
          if (!property.is_object()) {
            return save::Result<ScriptLibrary>::failure(
                validation_error(prefix + "property entry must be an object"));
          }
          const Json* property_name = property.find("name");
          if (property_name == nullptr || !property_name->is_string()) {
            return save::Result<ScriptLibrary>::failure(
                validation_error(prefix + "property is missing name"));
          }
          const Json* property_value = property.find("value");
          if (property_value == nullptr) {
            return save::Result<ScriptLibrary>::failure(
                validation_error(prefix + "property is missing value"));
          }
          const Json* property_type = property.find("type");
          const std::string key = property_name->as_string();
          export_value.property_types[key] =
              property_type != nullptr && property_type->is_string()
                  ? property_type->as_string()
                  : std::string();
          export_value.properties.set(key, *property_value);
        }
      }
      script.exports.push_back(std::move(export_value));
    }

    for (const Json& item : order->as_array()) {
      if (!item.is_integer()) {
        return save::Result<ScriptLibrary>::failure(
            validation_error(prefix + "execution order entry must be integer"));
      }
      script.execution_order.push_back(static_cast<int>(item.as_int()));
    }
    script.rebuild_index();

    if (script.find_export(script.root_export_index) == nullptr) {
      return save::Result<ScriptLibrary>::failure(
          validation_error(prefix + "root_export_index not present in exports"));
    }
    for (int export_index : script.execution_order) {
      if (script.find_export(export_index) == nullptr) {
        return save::Result<ScriptLibrary>::failure(validation_error(
            prefix + "execution order references missing export " +
            std::to_string(export_index)));
      }
    }
    if (!library.add_script(std::move(script))) {
      return save::Result<ScriptLibrary>::failure(
          validation_error(prefix + "duplicate or empty asset_path"));
    }
  }
  return save::Result<ScriptLibrary>::success(std::move(library));
}

bool ScriptLibrary::add_script(Script script) {
  if (script.asset_path.empty()) {
    return false;
  }
  const std::string normalized = normalize_script_path(script.asset_path);
  if (by_alias_.find(normalized) != by_alias_.end()) {
    return false;
  }
  script.rebuild_index();
  const std::size_t slot = scripts_.size();
  scripts_.push_back(std::move(script));
  index_aliases(slot);
  return true;
}

void ScriptLibrary::index_aliases(std::size_t slot) {
  const Script& script = scripts_[slot];
  const std::string normalized = normalize_script_path(script.asset_path);
  by_alias_.emplace(script.asset_path, slot);
  by_alias_.emplace(normalized, slot);
  const std::string basename = script_basename(normalized);
  if (!basename.empty()) {
    by_alias_.emplace(basename, slot);
  }
}

const Script* ScriptLibrary::find(std::string_view path_or_alias) const {
  if (path_or_alias.empty()) {
    return nullptr;
  }
  auto lookup = [this](const std::string& key) -> const Script* {
    const auto it = by_alias_.find(key);
    if (it == by_alias_.end()) {
      return nullptr;
    }
    return &scripts_[it->second];
  };
  if (const Script* found = lookup(std::string(path_or_alias))) {
    return found;
  }
  const std::string normalized = normalize_script_path(path_or_alias);
  if (normalized != path_or_alias) {
    if (const Script* found = lookup(normalized)) {
      return found;
    }
  }
  return lookup(script_basename(normalized));
}

void ScriptLibrary::clear() {
  scripts_.clear();
  by_alias_.clear();
}

}  // namespace story
}  // namespace dg
