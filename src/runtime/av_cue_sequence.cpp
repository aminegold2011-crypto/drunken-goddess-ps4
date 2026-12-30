// AV cue sequence runtime (see runtime/av_cue_sequence.h).
#include "runtime/av_cue_sequence.h"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <locale>
#include <set>
#include <sstream>
#include <stdexcept>
#include <utility>

#include "runtime/sha256.h"
#include "text/json_lite.h"

namespace dg::runtime {
namespace {

void appendJson(const AvValue& value, std::string& out);
void appendJsonString(const std::string& text, std::string& out);
void appendJsonNumber(double number, std::string& out);

AvValue fromJson(const dg::text::JsonValue& value) {
  switch (value.type) {
    case dg::text::JsonType::Null:
      return AvValue::null();
    case dg::text::JsonType::Bool:
      return AvValue::boolean(value.bool_value);
    case dg::text::JsonType::Number:
      return AvValue::number(value.number_value);
    case dg::text::JsonType::String:
      return AvValue::string(value.string_value);
    case dg::text::JsonType::Array: {
      std::vector<AvValue> items;
      items.reserve(value.array_items.size());
      for (const auto& item : value.array_items) {
        items.push_back(fromJson(item));
      }
      return AvValue::array(std::move(items));
    }
    case dg::text::JsonType::Object: {
      std::vector<std::pair<std::string, AvValue>> members;
      members.reserve(value.object_items.size());
      for (const auto& item : value.object_items) {
        members.emplace_back(item.first, fromJson(item.second));
      }
      return AvValue::object(std::move(members));
    }
  }
  return AvValue::null();
}

AvPropertyMap parseObjectMap(const dg::text::JsonValue& value) {
  AvPropertyMap map;
  for (const auto& item : value.object_items) {
    map.emplace(item.first, fromJson(item.second));
  }
  return map;
}

bool fail(std::string* error, const std::string& sourceName,
          const std::string& message) {
  if (error != nullptr) {
    *error = sourceName.empty() ? message : sourceName + ": " + message;
  }
  return false;
}

std::string optString(const dg::text::JsonValue& obj, const char* key,
                      const std::string& fallback = {}) {
  const dg::text::JsonValue* value = obj.find(key);
  if (value != nullptr && value->is_string()) {
    return value->string_value;
  }
  return fallback;
}

bool optBool(const dg::text::JsonValue& obj, const char* key,
             bool fallback = false) {
  const dg::text::JsonValue* value = obj.find(key);
  if (value != nullptr && value->is_bool()) {
    return value->bool_value;
  }
  return fallback;
}

double optNumber(const dg::text::JsonValue& obj, const char* key,
                 double fallback = 0.0) {
  const dg::text::JsonValue* value = obj.find(key);
  if (value != nullptr && value->is_number()) {
    return value->number_value;
  }
  return fallback;
}

bool requireString(const dg::text::JsonValue& obj, const char* key,
                   std::string* out, const std::string& context,
                   const std::string& sourceName, std::string* error) {
  const dg::text::JsonValue* value = obj.find(key);
  if (value == nullptr || !value->is_string()) {
    return fail(error, sourceName,
                context + "." + key + " must be a string");
  }
  *out = value->string_value;
  return true;
}

bool requireInt(const dg::text::JsonValue& obj, const char* key, int* out,
                const std::string& context, const std::string& sourceName,
                std::string* error) {
  const dg::text::JsonValue* value = obj.find(key);
  if (value == nullptr || !value->is_number() ||
      std::floor(value->number_value) != value->number_value ||
      value->number_value < -2147483648.0 ||
      value->number_value > 2147483647.0) {
    return fail(error, sourceName,
                context + "." + key + " must be a 32-bit integer");
  }
  *out = static_cast<int>(value->number_value);
  return true;
}

bool requireObject(const dg::text::JsonValue& obj, const char* key,
                   const dg::text::JsonValue** out, const std::string& context,
                   const std::string& sourceName, std::string* error) {
  const dg::text::JsonValue* value = obj.find(key);
  if (value == nullptr || !value->is_object()) {
    return fail(error, sourceName,
                context + "." + key + " must be an object");
  }
  *out = value;
  return true;
}

bool requireArray(const dg::text::JsonValue& obj, const char* key,
                  const dg::text::JsonValue** out, const std::string& context,
                  const std::string& sourceName, std::string* error) {
  const dg::text::JsonValue* value = obj.find(key);
  if (value == nullptr || !value->is_array()) {
    return fail(error, sourceName,
                context + "." + key + " must be an array");
  }
  *out = value;
  return true;
}

bool stringArray(const dg::text::JsonValue& obj, const char* key,
                 std::vector<std::string>* out, const std::string& context,
                 const std::string& sourceName, std::string* error) {
  const dg::text::JsonValue* value = nullptr;
  if (!requireArray(obj, key, &value, context, sourceName, error)) {
    return false;
  }
  out->clear();
  for (const auto& item : value->array_items) {
    if (!item.is_string()) {
      return fail(error, sourceName,
                  context + "." + key + " must contain only strings");
    }
    out->push_back(item.string_value);
  }
  return true;
}

bool intMap(const dg::text::JsonValue& obj, const char* key,
            std::map<std::string, int>* out, const std::string& context,
            const std::string& sourceName, std::string* error) {
  const dg::text::JsonValue* value = nullptr;
  if (!requireObject(obj, key, &value, context, sourceName, error)) {
    return false;
  }
  out->clear();
  for (const auto& item : value->object_items) {
    if (!item.second.is_number() ||
        std::floor(item.second.number_value) != item.second.number_value) {
      return fail(error, sourceName,
                  context + "." + key + "." + item.first +
                      " must be an integer");
    }
    (*out)[item.first] = static_cast<int>(item.second.number_value);
  }
  return true;
}

bool parseIntArray(const dg::text::JsonValue& value, std::vector<int>* out,
                   const std::string& context, const std::string& sourceName,
                   std::string* error) {
  out->clear();
  if (!value.is_array()) {
    return fail(error, sourceName, context + " must be an array");
  }
  for (const auto& item : value.array_items) {
    if (!item.is_number() ||
        std::floor(item.number_value) != item.number_value ||
        item.number_value < -2147483648.0 ||
        item.number_value > 2147483647.0) {
      return fail(error, sourceName,
                  context + " must contain only 32-bit integers");
    }
    out->push_back(static_cast<int>(item.number_value));
  }
  return true;
}

}  // namespace

// ---------------------------------------------------------------------------
// AvValue
// ---------------------------------------------------------------------------

AvValue AvValue::boolean(bool value) {
  AvValue out;
  out.type_ = Type::Bool;
  out.bool_ = value;
  return out;
}

AvValue AvValue::number(double value) {
  AvValue out;
  out.type_ = Type::Number;
  out.number_ = value;
  return out;
}

AvValue AvValue::string(std::string value) {
  AvValue out;
  out.type_ = Type::String;
  out.string_ = std::move(value);
  return out;
}

AvValue AvValue::array(std::vector<AvValue> items) {
  AvValue out;
  out.type_ = Type::Array;
  out.array_ = std::move(items);
  return out;
}

AvValue AvValue::object(
    std::vector<std::pair<std::string, AvValue>> members) {
  AvValue out;
  out.type_ = Type::Object;
  out.object_ = std::move(members);
  return out;
}

bool AvValue::asBool(bool fallback) const noexcept {
  return type_ == Type::Bool ? bool_ : fallback;
}

double AvValue::asNumber(double fallback) const noexcept {
  return type_ == Type::Number ? number_ : fallback;
}

const std::string& AvValue::asString() const noexcept {
  static const std::string empty;
  return type_ == Type::String ? string_ : empty;
}

const std::vector<AvValue>& AvValue::arrayItems() const noexcept {
  static const std::vector<AvValue> empty;
  return type_ == Type::Array ? array_ : empty;
}

const std::vector<std::pair<std::string, AvValue>>& AvValue::objectMembers()
    const noexcept {
  static const std::vector<std::pair<std::string, AvValue>> empty;
  return type_ == Type::Object ? object_ : empty;
}

const AvValue* AvValue::find(std::string_view key) const noexcept {
  if (type_ != Type::Object) {
    return nullptr;
  }
  for (const auto& member : object_) {
    if (member.first == key) {
      return &member.second;
    }
  }
  return nullptr;
}

std::string AvValue::toJson() const {
  std::string out;
  appendJson(*this, out);
  return out;
}

namespace {

void appendJsonString(const std::string& text, std::string& out) {
  out.push_back('"');
  for (unsigned char c : text) {
    switch (c) {
      case '"':
        out += "\\\"";
        break;
      case '\\':
        out += "\\\\";
        break;
      case '\b':
        out += "\\b";
        break;
      case '\f':
        out += "\\f";
        break;
      case '\n':
        out += "\\n";
        break;
      case '\r':
        out += "\\r";
        break;
      case '\t':
        out += "\\t";
        break;
      default:
        if (c < 0x20) {
          static const char* kHex = "0123456789abcdef";
          out += "\\u00";
          out.push_back(kHex[(c >> 4) & 0xF]);
          out.push_back(kHex[c & 0xF]);
        } else {
          out.push_back(static_cast<char>(c));
        }
        break;
    }
  }
  out.push_back('"');
}

void appendJsonNumber(double number, std::string& out) {
  if (!std::isfinite(number)) {
    out += "null";
    return;
  }
  if (number == 0.0) {
    out.push_back('0');
    return;
  }
  if (number == std::floor(number) && std::fabs(number) < 1e15) {
    out += std::to_string(static_cast<long long>(number));
    return;
  }
  std::ostringstream oss;
  oss.imbue(std::locale::classic());
  oss << std::setprecision(17) << number;
  out += oss.str();
}

void appendJson(const AvValue& value, std::string& out) {
  switch (value.type()) {
    case AvValue::Type::Null:
      out += "null";
      break;
    case AvValue::Type::Bool:
      out += value.asBool() ? "true" : "false";
      break;
    case AvValue::Type::Number:
      appendJsonNumber(value.asNumber(), out);
      break;
    case AvValue::Type::String:
      appendJsonString(value.asString(), out);
      break;
    case AvValue::Type::Array: {
      out.push_back('[');
      const auto& items = value.arrayItems();
      for (std::size_t i = 0; i < items.size(); ++i) {
        if (i != 0) {
          out.push_back(',');
        }
        appendJson(items[i], out);
      }
      out.push_back(']');
      break;
    }
    case AvValue::Type::Object: {
      out.push_back('{');
      const auto& members = value.objectMembers();
      for (std::size_t i = 0; i < members.size(); ++i) {
        if (i != 0) {
          out.push_back(',');
        }
        appendJsonString(members[i].first, out);
        out.push_back(':');
        appendJson(members[i].second, out);
      }
      out.push_back('}');
      break;
    }
  }
}

}  // namespace

// ---------------------------------------------------------------------------
// Accessors
// ---------------------------------------------------------------------------

const AvValue* AvAsset::find(std::string_view key) const {
  auto it = fields.find(std::string(key));
  return it == fields.end() ? nullptr : &it->second;
}

bool AvAsset::has(std::string_view key) const { return find(key) != nullptr; }

std::string AvAsset::stringField(std::string_view key,
                                 const std::string& fallback) const {
  const AvValue* value = find(key);
  return value != nullptr && value->isString() ? value->asString() : fallback;
}

bool AvAsset::boolField(std::string_view key, bool fallback) const {
  const AvValue* value = find(key);
  return value != nullptr && value->isBool() ? value->asBool() : fallback;
}

double AvAsset::numberField(std::string_view key, double fallback) const {
  const AvValue* value = find(key);
  return value != nullptr && value->isNumber() ? value->asNumber() : fallback;
}

const std::vector<AvValue>* AvAsset::members() const {
  const AvValue* value = find("members");
  return value != nullptr && value->isArray() ? &value->arrayItems() : nullptr;
}

const AvValue* AvCueEvent::findProperty(std::string_view key) const {
  auto it = properties.find(std::string(key));
  return it == properties.end() ? nullptr : &it->second;
}

bool AvCueEvent::hasProperty(std::string_view key) const {
  return findProperty(key) != nullptr;
}

const AvValue* AvCueDecision::find(std::string_view key) const {
  auto it = fields.find(std::string(key));
  return it == fields.end() ? nullptr : &it->second;
}

bool AvCueDecision::has(std::string_view key) const {
  return find(key) != nullptr;
}

std::string AvCueDecision::stringField(std::string_view key,
                                       const std::string& fallback) const {
  const AvValue* value = find(key);
  return value != nullptr && value->isString() ? value->asString() : fallback;
}

bool AvCueDecision::boolField(std::string_view key, bool fallback) const {
  const AvValue* value = find(key);
  return value != nullptr && value->isBool() ? value->asBool() : fallback;
}

double AvCueDecision::numberField(std::string_view key, double fallback) const {
  const AvValue* value = find(key);
  return value != nullptr && value->isNumber() ? value->asNumber() : fallback;
}

std::string AvCueDecision::outcome() const { return stringField("outcome"); }

std::string AvCueDecision::reason() const { return stringField("reason"); }

std::string AvCueDecision::confidence() const {
  return stringField("confidence");
}

const AvCommandSemantics* AvCueTable::findCommand(
    std::string_view name) const {
  auto it = commands_.find(std::string(name));
  return it == commands_.end() ? nullptr : &it->second;
}

const AvAsset* AvCueTable::findAsset(int id) const {
  return id >= 0 && static_cast<std::size_t>(id) < assets_.size()
             ? &assets_[static_cast<std::size_t>(id)]
             : nullptr;
}

const AvCueScript* AvCueTable::findScript(
    std::string_view scriptIdOrBasename) const {
  for (const auto& script : scripts_) {
    if (script.scriptId == scriptIdOrBasename ||
        script.basename == scriptIdOrBasename) {
      return &script;
    }
  }
  return nullptr;
}

const AvCueEvent* AvCueTable::findEvent(std::string_view nodeId) const {
  for (const auto& script : scripts_) {
    for (const auto& event : script.events) {
      if (event.nodeId == nodeId) {
        return &event;
      }
    }
  }
  return nullptr;
}

// ---------------------------------------------------------------------------
// Loader
// ---------------------------------------------------------------------------

bool AvCueTable::loadFromFile(const std::string& path, AvCueTable* out,
                              std::string* error) {
  if (out == nullptr) {
    return fail(error, path, "null output table");
  }
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    return fail(error, path, "cannot open AV cue table");
  }
  std::ostringstream buffer;
  buffer << in.rdbuf();
  if (in.bad()) {
    return fail(error, path, "failed reading AV cue table");
  }
  return parseFromJson(buffer.str(), path, out, error);
}

bool AvCueTable::parseFromJson(std::string_view json,
                               const std::string& sourceName, AvCueTable* out,
                               std::string* error) {
  if (out == nullptr) {
    return fail(error, sourceName, "null output table");
  }
  dg::text::JsonValue root;
  try {
    root = dg::text::parse_json(json, sourceName);
  } catch (const dg::text::JsonParseError& exc) {
    return fail(error, sourceName,
                "JSON parse error at line " + std::to_string(exc.line()) +
                    ", column " + std::to_string(exc.column()) + ": " +
                    exc.what());
  } catch (const std::exception& exc) {
    return fail(error, sourceName,
                std::string("JSON parse error: ") + exc.what());
  }
  if (!root.is_object()) {
    return fail(error, sourceName, "top-level JSON value must be an object");
  }

  AvCueTable table;
  if (!requireString(root, "schema", &table.schema_, "table", sourceName,
                     error)) {
    return false;
  }
  if (table.schema_ != kAvCueTableSchema) {
    return fail(error, sourceName,
                "unexpected schema '" + table.schema_ + "' (expected '" +
                    kAvCueTableSchema + "')");
  }
  table.description_ = optString(root, "description");
  if (!requireString(root, "generator", &table.generator_, "table",
                     sourceName, error)) {
    return false;
  }

  const dg::text::JsonValue* source = nullptr;
  if (!requireObject(root, "source", &source, "table", sourceName, error)) {
    return false;
  }
  {
    table.source_.schema = optString(*source, "schema");
    table.source_.task = optString(*source, "task");
    if (!requireString(*source, "sha256", &table.source_.sha256, "source",
                       sourceName, error)) {
      return false;
    }
    table.source_.canonicalSha256 = optString(*source, "canonical_sha256");
    table.source_.bytes =
        static_cast<std::int64_t>(optNumber(*source, "bytes", 0.0));
    table.source_.canonicalBytes =
        static_cast<std::int64_t>(optNumber(*source, "canonical_bytes", 0.0));
    table.source_.generator = optString(*source, "generator");
    table.source_.generatorVersion = optString(*source, "generator_version");
    table.source_.label = optString(*source, "label");
    table.source_.voiceLinkHypothesisNote =
        optString(*source, "voice_link_hypothesis_note");
  }

  const dg::text::JsonValue* summary = nullptr;
  if (!requireObject(root, "summary", &summary, "table", sourceName, error)) {
    return false;
  }
  {
    AvSummary& s = table.summary_;
    const char* intKeys[] = {
        "scripts_total",
        "scripts_with_cue_events",
        "scripts_without_cue_events",
        "cue_events_total",
        "commands_total",
        "commands_modelled",
        "commands_recorded_only",
        "asset_entries",
        "asset_refs_total",
        "branch_trail_steps_total",
    };
    int* intTargets[] = {
        &s.scriptsTotal,        &s.scriptsWithCueEvents,
        &s.scriptsWithoutCueEvents, &s.cueEventsTotal,
        &s.commandsTotal,       &s.commandsModelled,
        &s.commandsRecordedOnly, &s.assetEntries,
        &s.assetRefsTotal,      &s.branchTrailStepsTotal,
    };
    for (std::size_t i = 0; i < sizeof(intKeys) / sizeof(intKeys[0]); ++i) {
      if (!requireInt(*summary, intKeys[i], intTargets[i], "summary",
                      sourceName, error)) {
        return false;
      }
    }
    if (!stringArray(*summary, "modelled_commands", &s.modelledCommands,
                     "summary", sourceName, error)) {
      return false;
    }
    if (!stringArray(*summary, "recorded_only_commands",
                     &s.recordedOnlyCommands, "summary", sourceName, error)) {
      return false;
    }
    if (!intMap(*summary, "counts_by_command", &s.countsByCommand, "summary",
                sourceName, error) ||
        !intMap(*summary, "counts_by_action", &s.countsByAction, "summary",
                sourceName, error) ||
        !intMap(*summary, "counts_by_av_kind", &s.countsByAvKind, "summary",
                sourceName, error) ||
        !intMap(*summary, "asset_refs_by_kind", &s.assetRefsByKind, "summary",
                sourceName, error) ||
        !intMap(*summary, "asset_refs_by_status", &s.assetRefsByStatus,
                "summary", sourceName, error)) {
      return false;
    }
  }

  // ---- commands -----------------------------------------------------------
  const dg::text::JsonValue* commands = nullptr;
  if (!requireObject(root, "commands", &commands, "table", sourceName,
                     error)) {
    return false;
  }
  std::set<std::string> modelledSet(table.summary_.modelledCommands.begin(),
                                    table.summary_.modelledCommands.end());
  std::set<std::string> recordedSet(
      table.summary_.recordedOnlyCommands.begin(),
      table.summary_.recordedOnlyCommands.end());
  if (modelledSet.size() != table.summary_.modelledCommands.size() ||
      recordedSet.size() != table.summary_.recordedOnlyCommands.size()) {
    return fail(error, sourceName,
                "summary command lists contain duplicate names");
  }
  for (const auto& name : modelledSet) {
    if (recordedSet.count(name) != 0) {
      return fail(error, sourceName,
                  "command '" + name +
                      "' listed as both modelled and recorded_only");
    }
  }
  for (const auto& item : commands->object_items) {
    const dg::text::JsonValue& cmd = item.second;
    const std::string context = "commands." + item.first;
    if (!cmd.is_object()) {
      return fail(error, sourceName, context + " must be an object");
    }
    AvCommandSemantics sem;
    sem.name = item.first;
    if (!requireString(cmd, "av_kind", &sem.avKind, context, sourceName,
                       error) ||
        !requireString(cmd, "action", &sem.action, context, sourceName,
                       error) ||
        !requireString(cmd, "confidence", &sem.confidence, context,
                       sourceName, error)) {
      return false;
    }
    if (!stringArray(cmd, "channels", &sem.channels, context, sourceName,
                     error)) {
      return false;
    }
    sem.ctor = optString(cmd, "ctor");
    sem.execute = optString(cmd, "execute");
    const dg::text::JsonValue* defaults = nullptr;
    if (!requireObject(cmd, "defaults", &defaults, context, sourceName,
                       error)) {
      return false;
    }
    sem.defaults = parseObjectMap(*defaults);
    if (!stringArray(cmd, "rules", &sem.rules, context, sourceName, error)) {
      return false;
    }
    if (modelledSet.count(item.first) != 0) {
      sem.modelled = true;
    } else if (recordedSet.count(item.first) == 0) {
      return fail(error, sourceName,
                  "command '" + item.first +
                      "' missing from summary modelled/recorded_only lists");
    }
    table.commands_.emplace(item.first, std::move(sem));
  }
  if (static_cast<int>(table.commands_.size()) !=
      table.summary_.commandsTotal) {
    return fail(error, sourceName,
                "summary.commands_total does not match commands object");
  }
  if (table.summary_.commandsModelled !=
          static_cast<int>(table.summary_.modelledCommands.size()) ||
      table.summary_.commandsRecordedOnly !=
          static_cast<int>(table.summary_.recordedOnlyCommands.size())) {
    return fail(error, sourceName,
                "summary command counts do not match command name lists");
  }
  for (const auto& name : modelledSet) {
    if (table.commands_.count(name) == 0) {
      return fail(error, sourceName,
                  "modelled command '" + name + "' absent from commands");
    }
  }
  for (const auto& name : recordedSet) {
    if (table.commands_.count(name) == 0) {
      return fail(error, sourceName,
                  "recorded-only command '" + name +
                      "' absent from commands");
    }
  }

  // ---- assets -------------------------------------------------------------
  const dg::text::JsonValue* assets = nullptr;
  if (!requireArray(root, "assets", &assets, "table", sourceName, error)) {
    return false;
  }
  table.assets_.reserve(assets->array_items.size());
  for (std::size_t index = 0; index < assets->array_items.size(); ++index) {
    const dg::text::JsonValue& raw = assets->array_items[index];
    const std::string context =
        "assets[" + std::to_string(index) + "]";
    if (!raw.is_object()) {
      return fail(error, sourceName, context + " must be an object");
    }
    AvAsset asset;
    if (!requireInt(raw, "id", &asset.id, context, sourceName, error)) {
      return false;
    }
    if (asset.id != static_cast<int>(index)) {
      return fail(error, sourceName,
                  context + ".id must equal its array index");
    }
    if (!requireString(raw, "kind", &asset.kind, context, sourceName,
                       error) ||
        !requireString(raw, "status", &asset.status, context, sourceName,
                       error) ||
        !requireString(raw, "confidence", &asset.confidence, context,
                       sourceName, error) ||
        !requireString(raw, "logical_path", &asset.logicalPath, context,
                       sourceName, error) ||
        !requireString(raw, "role", &asset.role, context, sourceName,
                       error)) {
      return false;
    }
    asset.fields = parseObjectMap(raw);
    table.assets_.push_back(std::move(asset));
  }
  if (static_cast<int>(table.assets_.size()) != table.summary_.assetEntries) {
    return fail(error, sourceName,
                "summary.asset_entries does not match assets array");
  }

  // ---- scripts + events ---------------------------------------------------
  const dg::text::JsonValue* scripts = nullptr;
  if (!requireArray(root, "scripts", &scripts, "table", sourceName, error)) {
    return false;
  }
  std::set<std::string> scriptIds;
  std::set<std::string> nodeIds;
  int eventCursor = 0;
  int totalEvents = 0;
  int totalAssetRefs = 0;
  int totalBranchSteps = 0;
  int scriptsWithEvents = 0;
  int scriptsWithoutEvents = 0;
  std::map<std::string, int> countsByCommand;
  std::map<std::string, int> countsByAction;
  std::map<std::string, int> countsByAvKind;
  std::map<std::string, int> refsByKind;
  std::map<std::string, int> refsByStatus;

  table.scripts_.reserve(scripts->array_items.size());
  for (std::size_t index = 0; index < scripts->array_items.size(); ++index) {
    const dg::text::JsonValue& raw = scripts->array_items[index];
    const std::string context =
        "scripts[" + std::to_string(index) + "]";
    if (!raw.is_object()) {
      return fail(error, sourceName, context + " must be an object");
    }
    AvCueScript script;
    if (!requireString(raw, "script_id", &script.scriptId, context,
                       sourceName, error) ||
        !requireString(raw, "basename", &script.basename, context, sourceName,
                       error) ||
        !requireString(raw, "category", &script.category, context, sourceName,
                       error) ||
        !requireString(raw, "relative_path", &script.relativePath, context,
                       sourceName, error) ||
        !requireString(raw, "asset_path", &script.assetPath, context,
                       sourceName, error) ||
        !requireString(raw, "sha256", &script.sha256, context, sourceName,
                       error)) {
      return false;
    }
    if (!scriptIds.insert(script.scriptId).second) {
      return fail(error, sourceName,
                  "duplicate script_id '" + script.scriptId + "'");
    }
    if (!requireInt(raw, "export_count", &script.exportCount, context,
                    sourceName, error) ||
        !requireInt(raw, "root_export_index", &script.rootExportIndex,
                    context, sourceName, error) ||
        !requireInt(raw, "first_event", &script.firstEvent, context,
                    sourceName, error) ||
        !requireInt(raw, "cue_event_count", &script.cueEventCount, context,
                    sourceName, error) ||
        !requireInt(raw, "unresolved_ref_count", &script.unresolvedRefCount,
                    context, sourceName, error) ||
        !requireInt(raw, "context_dependent_ref_count",
                    &script.contextDependentRefCount, context, sourceName,
                    error)) {
      return false;
    }
    const dg::text::JsonValue* execOrder = nullptr;
    if (!requireArray(raw, "execution_order_export_indices", &execOrder,
                      context, sourceName, error) ||
        !parseIntArray(*execOrder, &script.executionOrderExportIndices,
                       context + ".execution_order_export_indices", sourceName,
                       error)) {
      return false;
    }
    if (!stringArray(raw, "channels", &script.channels, context, sourceName,
                     error) ||
        !intMap(raw, "cue_counts_by_command", &script.cueCountsByCommand,
                context, sourceName, error) ||
        !intMap(raw, "cue_counts_by_kind", &script.cueCountsByKind, context,
                sourceName, error)) {
      return false;
    }
    script.hasAudioCues = optBool(raw, "has_audio_cues");
    script.hasFamCues = optBool(raw, "has_fam_cues");
    script.hasVideoCues = optBool(raw, "has_video_cues");
    script.hasTextOnlyDialogue = optBool(raw, "has_text_only_dialogue");

    const dg::text::JsonValue* events = nullptr;
    if (!requireArray(raw, "events", &events, context, sourceName, error)) {
      return false;
    }
    if (script.firstEvent != eventCursor) {
      return fail(error, sourceName,
                  context + ".first_event is not contiguous (" +
                      std::to_string(script.firstEvent) + " vs " +
                      std::to_string(eventCursor) + ")");
    }
    if (script.cueEventCount !=
        static_cast<int>(events->array_items.size())) {
      return fail(error, sourceName,
                  context + ".cue_event_count does not match events array");
    }
    int scriptCommandSum = 0;
    for (const auto& count : script.cueCountsByCommand) {
      scriptCommandSum += count.second;
    }
    if (scriptCommandSum != script.cueEventCount) {
      return fail(error, sourceName,
                  context + ".cue_counts_by_command sum does not match "
                            "cue_event_count");
    }
    if (script.cueEventCount > 0) {
      ++scriptsWithEvents;
    } else {
      ++scriptsWithoutEvents;
    }

    script.events.reserve(events->array_items.size());
    for (std::size_t eidx = 0; eidx < events->array_items.size(); ++eidx) {
      const dg::text::JsonValue& re = events->array_items[eidx];
      const std::string ectx =
          context + ".events[" + std::to_string(eidx) + "]";
      if (!re.is_object()) {
        return fail(error, sourceName, ectx + " must be an object");
      }
      AvCueEvent event;
      if (!requireString(re, "node_id", &event.nodeId, ectx, sourceName,
                         error) ||
          !requireString(re, "command", &event.command, ectx, sourceName,
                         error) ||
          !requireString(re, "handler_confidence", &event.handlerConfidence,
                         ectx, sourceName, error)) {
        return false;
      }
      event.category = optString(re, "category");
      event.class_name = optString(re, "class_name");
      event.name = optString(re, "name");
      if (!requireInt(re, "export_index", &event.exportIndex, ectx,
                      sourceName, error) ||
          !requireInt(re, "top_level_export_index",
                      &event.topLevelExportIndex, ectx, sourceName, error) ||
          !requireInt(re, "top_level_order_index", &event.topLevelOrderIndex,
                      ectx, sourceName, error) ||
          !requireInt(re, "occurrence_index", &event.occurrenceIndex, ectx,
                      sourceName, error)) {
        return false;
      }
      if (!nodeIds.insert(event.nodeId).second) {
        return fail(error, sourceName,
                    "duplicate node_id '" + event.nodeId + "'");
      }
      const dg::text::JsonValue* pathIndices = nullptr;
      if (!requireArray(re, "path_export_indices", &pathIndices, ectx,
                        sourceName, error) ||
          !parseIntArray(*pathIndices, &event.pathExportIndices,
                         ectx + ".path_export_indices", sourceName, error)) {
        return false;
      }
      const dg::text::JsonValue* trail = nullptr;
      if (!requireArray(re, "branch_trail", &trail, ectx, sourceName,
                        error)) {
        return false;
      }
      event.branchTrail.reserve(trail->array_items.size());
      for (const auto& step : trail->array_items) {
        if (!step.is_array() || step.array_items.size() != 3 ||
            !step.array_items[0].is_number() ||
            !step.array_items[1].is_string() ||
            !step.array_items[2].is_string()) {
          return fail(error, sourceName,
                      ectx + ".branch_trail entries must be "
                             "[export_index, branch_key, class_name]");
        }
        AvBranchStep branch;
        branch.exportIndex =
            static_cast<int>(step.array_items[0].number_value);
        branch.branchKey = step.array_items[1].string_value;
        branch.className = step.array_items[2].string_value;
        event.branchTrail.push_back(std::move(branch));
        ++totalBranchSteps;
      }
      const dg::text::JsonValue* props = nullptr;
      if (!requireObject(re, "effective_properties", &props, ectx,
                         sourceName, error)) {
        return false;
      }
      event.properties = parseObjectMap(*props);
      const dg::text::JsonValue* refs = nullptr;
      if (!requireArray(re, "asset_refs", &refs, ectx, sourceName, error)) {
        return false;
      }
      for (const auto& ref : refs->array_items) {
        if (!ref.is_number() ||
            std::floor(ref.number_value) != ref.number_value ||
            ref.number_value < 0.0 ||
            ref.number_value >= static_cast<double>(table.assets_.size())) {
          return fail(error, sourceName,
                      ectx + ".asset_refs contains an out-of-range index");
        }
        const int assetId = static_cast<int>(ref.number_value);
        event.assetRefs.push_back(assetId);
        const AvAsset& asset = table.assets_[static_cast<std::size_t>(assetId)];
        ++refsByKind[asset.kind];
        ++refsByStatus[asset.status];
        ++totalAssetRefs;
      }
      if (const dg::text::JsonValue* blockers = re.find("blockers");
          blockers != nullptr) {
        if (!blockers->is_array()) {
          return fail(error, sourceName,
                      ectx + ".blockers must be an array");
        }
        for (const auto& blocker : blockers->array_items) {
          if (!blocker.is_string()) {
            return fail(error, sourceName,
                        ectx + ".blockers must contain strings");
          }
          event.blockers.push_back(blocker.string_value);
        }
      }
      const auto cmdIt = table.commands_.find(event.command);
      if (cmdIt == table.commands_.end()) {
        return fail(error, sourceName,
                    ectx + " references unknown command '" + event.command +
                        "'");
      }
      ++countsByCommand[event.command];
      ++countsByAction[cmdIt->second.action];
      ++countsByAvKind[cmdIt->second.avKind];
      ++totalEvents;
      ++eventCursor;
      script.events.push_back(std::move(event));
    }
    table.scripts_.push_back(std::move(script));
  }

  // ---- cross-check summary against parsed content -------------------------
  const AvSummary& s = table.summary_;
  if (s.scriptsTotal != static_cast<int>(table.scripts_.size()) ||
      s.scriptsWithCueEvents != scriptsWithEvents ||
      s.scriptsWithoutCueEvents != scriptsWithoutEvents ||
      s.cueEventsTotal != totalEvents || s.assetRefsTotal != totalAssetRefs ||
      s.branchTrailStepsTotal != totalBranchSteps) {
    return fail(error, sourceName,
                "summary counts do not match parsed scripts/events");
  }
  if (s.countsByCommand != countsByCommand ||
      s.countsByAction != countsByAction ||
      s.countsByAvKind != countsByAvKind ||
      s.assetRefsByKind != refsByKind ||
      s.assetRefsByStatus != refsByStatus) {
    return fail(error, sourceName,
                "summary breakdown maps do not match parsed content");
  }

  *out = std::move(table);
  return true;
}

// ---------------------------------------------------------------------------
// Recovered selection rules
// ---------------------------------------------------------------------------

namespace {

AvCueDecision modelledDecision(const char* command) {
  AvCueDecision decision;
  decision.modelled = true;
  decision.recordedOnly = false;
  decision.command = command;
  return decision;
}

struct PropertyResolver {
  const AvCueEvent& event;
  const AvCommandSemantics* semantics;

  const AvValue* find(const char* key) const {
    if (const AvValue* value = event.findProperty(key);
        value != nullptr) {
      return value;
    }
    if (semantics != nullptr) {
      auto it = semantics->defaults.find(key);
      if (it != semantics->defaults.end()) {
        return &it->second;
      }
    }
    return nullptr;
  }

  bool boolean(const char* key, bool fallback) const {
    const AvValue* value = find(key);
    if (value == nullptr || value->isNull()) {
      return fallback;
    }
    if (value->isBool()) {
      return value->asBool();
    }
    if (value->isNumber()) {
      return value->asNumber() != 0.0;
    }
    return fallback;
  }

  double number(const char* key, double fallback) const {
    const AvValue* value = find(key);
    return value != nullptr && value->isNumber() ? value->asNumber()
                                                 : fallback;
  }

  std::string string(const char* key, const std::string& fallback = {}) const {
    const AvValue* value = find(key);
    return value != nullptr && value->isString() ? value->asString()
                                                 : fallback;
  }
};

bool assetRefsExplicitVoice(const AvCueTable& table, const AvCueEvent& event) {
  for (const int id : event.assetRefs) {
    const AvAsset* asset = table.findAsset(id);
    if (asset != nullptr && asset->boolField("explicit_voice", false)) {
      return true;
    }
  }
  return false;
}

std::string dialogueTextKey(const AvCueTable& table,
                            const AvCueEvent& event) {
  const AvValue* text = event.findProperty("Text");
  if (text != nullptr && text->isObject()) {
    const AvValue* key = text->find("key");
    if (key != nullptr && key->isString() && !key->asString().empty()) {
      return key->asString();
    }
  }
  for (const int id : event.assetRefs) {
    const AvAsset* asset = table.findAsset(id);
    if (asset == nullptr) {
      continue;
    }
    const AvValue* link = asset->find("voice_link");
    if (link != nullptr && link->isObject()) {
      const AvValue* key = link->find("text_key");
      if (key != nullptr && key->isString() && !key->asString().empty()) {
        return key->asString();
      }
    }
    static const std::string kPrefix = "/Game/Bacchus/Audio/Voice/";
    if (asset->kind == "voice_key_candidate" &&
        asset->logicalPath.rfind(kPrefix, 0) == 0) {
      return asset->logicalPath.substr(kPrefix.size());
    }
  }
  return {};
}

std::string canonicalDecisionFields(const AvDecisionFields& fields) {
  std::vector<std::pair<std::string, AvValue>> members;
  members.reserve(fields.size());
  for (const auto& item : fields) {
    members.push_back(item);
  }
  return AvValue::object(std::move(members)).toJson();
}

}  // namespace

AvCueDecision selectPlayBgm(const PlayBgmArgs& args) {
  AvCueDecision d = modelledDecision("PlayBGM");
  auto& f = d.fields;
  if (!args.keepAfterScriptEnd && !args.ownerPresent) {
    f["outcome"] = AvValue::string("no_play");
    f["reason"] = AvValue::string("missing_script_owner");
    f["channel"] = AvValue::number(1);
    f["fade_in_effective"] = AvValue::null();
    f["fade_out_effective"] = AvValue::null();
    f["lifetime_bound"] = AvValue::boolean(false);
    f["returns"] = AvValue::boolean(false);
    f["confidence"] = AvValue::string(kConfirmedExe);
    return d;
  }
  double fadeIn = 0.0;
  double fadeOut = 0.0;
  if (args.skip) {
    fadeIn = 0.0;
    fadeOut = 0.0;
  } else {
    fadeIn = std::max(0.0, args.fadeInTime);
    fadeOut = std::max(0.0, args.fadeOutTime);
  }
  f["outcome"] = AvValue::string("play_bgm");
  f["channel"] = AvValue::number(1);
  f["fade_in_effective"] = AvValue::number(fadeIn);
  f["fade_out_effective"] = AvValue::number(fadeOut);
  f["lifetime_bound"] = AvValue::boolean(!args.keepAfterScriptEnd);
  f["audio_director_call"] = AvValue::string("0x144d4f700");
  f["returns"] = AvValue::boolean(false);
  f["confidence"] = AvValue::string(kConfirmedExe);
  return d;
}

AvCueDecision selectPlaySe(const PlaySeArgs& args) {
  AvCueDecision d = modelledDecision("PlaySE");
  auto& f = d.fields;
  double fadeIn = 0.0;
  std::string route;
  if (args.skip) {
    if (!args.loop && !args.soundCueLoop && args.name.empty() &&
        !args.keepAfterScriptEnd) {
      f["outcome"] = AvValue::string("no_play");
      f["reason"] = AvValue::string("skip_plain_oneshot");
      f["fade_in_effective"] = AvValue::number(0.0);
      f["route"] = AvValue::string("skip_drop");
      f["confidence"] = AvValue::string(kConfirmedExe);
      return d;
    }
    fadeIn = 0.0;
    route = "skip_continue_forced_fade_zero";
  } else {
    fadeIn = args.fadeInTime;
    route = "normal";
  }
  if (!args.keepAfterScriptEnd && !args.ownerPresent) {
    f["outcome"] = AvValue::string("no_play");
    f["reason"] = AvValue::string("missing_script_owner");
    f["fade_in_effective"] = AvValue::null();
    f["route"] = AvValue::string(route);
    f["confidence"] = AvValue::string(kConfirmedExe);
    return d;
  }
  const bool simple = args.name.empty() && fadeIn <= 0.0 &&
                      !args.soundCueLoop && !args.keepAfterScriptEnd;
  f["outcome"] =
      AvValue::string(simple ? "simple_oneshot" : "extended");
  f["route"] = AvValue::string(route);
  f["play_api"] =
      AvValue::string(simple ? "0x144d4ec80" : "0x144d4e820");
  f["fade_in_effective"] = AvValue::number(fadeIn);
  f["volume"] = AvValue::number(args.volume);
  f["loop"] = AvValue::boolean(args.loop);
  f["sound_cue_loop"] = AvValue::boolean(args.soundCueLoop);
  f["name"] = AvValue::string(args.name);
  f["keep_after_script_end"] = AvValue::boolean(args.keepAfterScriptEnd);
  f["lifetime_bound"] = AvValue::boolean(!args.keepAfterScriptEnd);
  f["confidence"] = AvValue::string(kConfirmedExe);
  return d;
}

AvCueDecision selectStopBgm(const StopBgmArgs& args) {
  AvCueDecision d = modelledDecision("StopBGM");
  auto& f = d.fields;
  if (!args.directorPresent) {
    f["outcome"] = AvValue::string("noop");
    f["reason"] = AvValue::string("missing_audio_director");
    f["returns"] = AvValue::boolean(false);
    f["confidence"] = AvValue::string(kConfirmedExe);
    return d;
  }
  std::vector<std::pair<std::string, AvValue>> callArgs;
  callArgs.emplace_back("tag", AvValue::number(1));
  callArgs.emplace_back("immediate", AvValue::boolean(false));
  f["outcome"] = AvValue::string("stop_bgm");
  f["fade_out_effective"] = AvValue::number(std::max(0.0, args.fadeOutTime));
  f["target"] = AvValue::string("current_bgm_track");
  f["audio_director_call"] = AvValue::string("0x144d4d070");
  f["args"] = AvValue::object(std::move(callArgs));
  f["returns"] = AvValue::boolean(false);
  f["confidence"] = AvValue::string(kConfirmedExe);
  return d;
}

AvCueDecision selectStopSe(const StopSeArgs& args) {
  AvCueDecision d = modelledDecision("StopSE");
  auto& f = d.fields;
  f["outcome"] = AvValue::string("stop_se");
  f["name"] = args.name.empty() ? AvValue::null()
                                : AvValue::string(args.name);
  f["targets_untagged_se"] = AvValue::boolean(args.name.empty());
  f["fade_out_time"] = AvValue::number(args.fadeOutTime);
  f["audio_director_call"] = AvValue::string("0x144d4fe20");
  f["confidence"] = AvValue::string(kConfirmedExe);
  return d;
}

AvCueDecision selectSetBgmVolume(const SetBgmVolumeArgs& args) {
  AvCueDecision d = modelledDecision("SetBGMVolume");
  auto& f = d.fields;
  const double eff = args.skip ? 0.0 : args.duration;
  const bool blocks = args.wait && eff > 0.0;
  f["outcome"] = AvValue::string("set_bgm_volume");
  f["audio_director_call"] = AvValue::string("0x144d4fae0");
  f["volume"] = AvValue::number(args.volume);
  f["duration_effective"] = AvValue::number(eff);
  f["blocks"] = AvValue::boolean(blocks);
  f["timer_seconds"] = blocks ? AvValue::number(eff) : AvValue::null();
  f["abort_cancels_timer"] = AvValue::boolean(blocks);
  f["confidence"] = AvValue::string(kConfirmedExe);
  return d;
}

AvCueDecision selectPlayFullscreenMovie(const PlayFullscreenMovieArgs& args) {
  AvCueDecision d = modelledDecision("PlayFullscreenMovie");
  auto& f = d.fields;
  const bool bind = !args.wait || args.keepOnEnd;
  f["outcome"] = AvValue::string("play_fullscreen_movie");
  f["replaces_active"] = AvValue::boolean(args.anotherMovieActive);
  f["replaced_reason"] =
      args.anotherMovieActive ? AvValue::string("Replaced") : AvValue::null();
  f["chroma_key"] = AvValue::boolean(args.chromaKey);
  f["chroma_material_path"] = AvValue::string(
      args.chromaKey ? "chroma_key_material" : "non_chroma");
  f["keep_on_end"] = AvValue::boolean(args.keepOnEnd);
  f["blocks"] = AvValue::boolean(args.wait);
  f["bind_script_delegate"] = AvValue::boolean(bind);
  f["script_delegate"] =
      bind ? AvValue::string("0x144d80dc0") : AvValue::null();
  f["finish_callback"] =
      args.wait ? AvValue::string("0x144d81550") : AvValue::null();
  f["timer_seconds"] =
      args.wait ? AvValue::number(args.maxWaitSeconds) : AvValue::null();
  f["timeout_reason"] =
      args.wait ? AvValue::string("Timeout") : AvValue::null();
  f["abort_reason"] = AvValue::string("Abort");
  f["hide_reason"] = AvValue::string("Hidden");
  f["confidence"] = AvValue::string(kConfirmedExe);
  return d;
}

AvCueDecision selectWaitFullscreenMovie(const WaitFullscreenMovieArgs& args) {
  AvCueDecision d = modelledDecision("WaitFullscreenMovie");
  auto& f = d.fields;
  if (!(args.active && args.handleId != 0)) {
    f["outcome"] = AvValue::string("immediate_return_false");
    f["blocks"] = AvValue::boolean(false);
    f["reason"] = AvValue::string("no_active_fullscreen_movie");
    f["confidence"] = AvValue::string(kConfirmedExe);
    return d;
  }
  f["outcome"] = AvValue::string("wait_fullscreen_movie");
  f["blocks"] = AvValue::boolean(true);
  f["returns"] = AvValue::boolean(true);
  f["timer_seconds"] = AvValue::number(args.maxWaitSeconds);
  f["timeout_reason"] = AvValue::string("Timeout");
  f["timeout_stop_api"] = AvValue::string("0x144d5a840");
  f["finish_callback"] = AvValue::string("0x144d8e800");
  f["confidence"] = AvValue::string(kConfirmedExe);
  return d;
}

AvCueDecision selectHideFullscreenMovie(const HideFullscreenMovieArgs& args) {
  AvCueDecision d = modelledDecision("HideFullscreenMovie");
  auto& f = d.fields;
  if (args.active) {
    f["outcome"] = AvValue::string("hide_active_movie");
    f["emit_reason"] = AvValue::string("Hidden");
    f["cleanup"] = AvValue::boolean(false);
    f["keeps_active_handle"] = AvValue::boolean(true);
    f["confidence"] = AvValue::string(kConfirmedExe);
    return d;
  }
  if (args.hidden) {
    f["outcome"] = AvValue::string("hide_already_hidden_movie");
    f["emit_reason"] = AvValue::null();
    f["cleanup"] = AvValue::boolean(false);
    f["keeps_active_handle"] = AvValue::boolean(true);
    f["confidence"] = AvValue::string(kConfirmedExe);
    return d;
  }
  f["outcome"] = AvValue::string("cleanup_no_active_movie");
  f["emit_reason"] = AvValue::null();
  f["cleanup"] = AvValue::boolean(true);
  f["cleanup_api"] = AvValue::string("0x144d5a750");
  f["keeps_active_handle"] = AvValue::boolean(false);
  f["confidence"] = AvValue::string(kConfirmedExe);
  return d;
}

AvCueDecision selectPreloadMovie(const PreloadMovieArgs& args) {
  AvCueDecision d = modelledDecision("PreloadMovie");
  auto& f = d.fields;
  if (!args.wait) {
    f["outcome"] = AvValue::string("preload_started_fire_and_forget");
    f["preload_call"] = AvValue::string("0x144d55af0");
    f["blocks"] = AvValue::boolean(false);
    f["returns"] = AvValue::boolean(false);
    f["confidence"] = AvValue::string(kConfirmedExe);
    return d;
  }
  if (args.alreadyOpenFinished) {
    f["outcome"] = AvValue::string("preload_already_finished");
    f["preload_call"] = AvValue::string("0x144d55af0");
    f["blocks"] = AvValue::boolean(false);
    f["returns"] = AvValue::boolean(false);
    f["confidence"] = AvValue::string(kConfirmedExe);
    return d;
  }
  f["outcome"] = AvValue::string("wait_for_open_finished");
  f["preload_call"] = AvValue::string("0x144d55af0");
  f["blocks"] = AvValue::boolean(true);
  f["returns"] = AvValue::boolean(true);
  f["bind_delegates"] =
      AvValue::array({AvValue::string("HandleOpenFinished")});
  f["timer_seconds"] = AvValue::number(args.maxWaitSeconds);
  f["timeout_cancels_and_finishes"] = AvValue::boolean(true);
  f["confidence"] = AvValue::string(kConfirmedExe);
  return d;
}

double movieTimeSeconds(std::int64_t ticks100ns) {
  return static_cast<double>(ticks100ns) * 1e-7;
}

AvCueDecision selectWaitMovieTime(const WaitMovieTimeArgs& args) {
  AvCueDecision d = modelledDecision("WaitMovieTime");
  auto& f = d.fields;
  if (args.skip) {
    f["outcome"] = AvValue::string("immediate_return_false");
    f["blocks"] = AvValue::boolean(false);
    f["reason"] = AvValue::string("skip_flag");
    f["confidence"] = AvValue::string(kConfirmedExe);
    return d;
  }
  if (!(args.playing || args.paused)) {
    f["outcome"] = AvValue::string("immediate_return_false");
    f["blocks"] = AvValue::boolean(false);
    f["reason"] = AvValue::string("player_not_playing_or_paused");
    f["confidence"] = AvValue::string(kConfirmedExe);
    return d;
  }
  if (args.currentSeconds >= args.seconds) {
    f["outcome"] = AvValue::string("immediate_return_false");
    f["blocks"] = AvValue::boolean(false);
    f["reason"] = AvValue::string("target_time_already_reached");
    f["confidence"] = AvValue::string(kConfirmedExe);
    return d;
  }
  f["outcome"] = AvValue::string("wait_media_time");
  f["blocks"] = AvValue::boolean(true);
  f["returns"] = AvValue::boolean(true);
  f["timer_seconds"] = AvValue::number(args.maxWaitSeconds);
  f["tick_callback"] = AvValue::string("0x144d8ec40");
  f["target_seconds"] = AvValue::number(args.seconds);
  f["current_seconds"] = AvValue::number(args.currentSeconds);
  f["confidence"] = AvValue::string(kConfirmedExe);
  return d;
}

bool waitMovieTimeTickDone(const WaitMovieTimeTickArgs& args) {
  if (!args.active) {
    return false;
  }
  return args.skip || args.currentSeconds >= args.seconds ||
         !(args.playing || args.paused);
}

AvCueDecision selectPauseMovie(const PauseMovieArgs& args) {
  AvCueDecision d = modelledDecision("PauseMovie");
  auto& f = d.fields;
  if (args.playing) {
    f["outcome"] = AvValue::string("pause");
    f["call"] = AvValue::string("0x143c2ef70");
    f["has_resume_command"] = AvValue::boolean(false);
    f["confidence"] = AvValue::string(kConfirmedExe);
    return d;
  }
  f["outcome"] = AvValue::string("noop");
  f["reason"] = AvValue::string("not_playing");
  f["has_resume_command"] = AvValue::boolean(false);
  f["confidence"] = AvValue::string(kConfirmedExe);
  return d;
}

AvCueDecision selectHideDeathCall(const HideDeathCallArgs& args) {
  AvCueDecision d = modelledDecision("HideDeathCall");
  auto& f = d.fields;
  if (!args.worldPresent || !args.handlePresent) {
    f["outcome"] = AvValue::string("noop");
    f["reason"] = AvValue::string("missing_world_or_death_call_handle");
    f["apply_fade"] = AvValue::boolean(false);
    f["blocks"] = AvValue::boolean(false);
    f["returns"] = AvValue::boolean(false);
    f["confidence"] = AvValue::string(kConfirmedExe);
    return d;
  }
  if (!args.entryFound) {
    f["outcome"] = AvValue::string("noop");
    f["reason"] = AvValue::string("death_call_entry_not_found");
    f["apply_fade"] = AvValue::boolean(false);
    f["blocks"] = AvValue::boolean(false);
    f["returns"] = AvValue::boolean(false);
    f["confidence"] = AvValue::string(kConfirmedExe);
    return d;
  }
  const double fade = args.skip ? 0.0 : args.fadeSeconds;
  const bool blocks = args.wait && fade > 0.0;
  f["outcome"] =
      AvValue::string(blocks ? "dismiss_and_wait" : "dismiss_immediately");
  f["entry_lookup"] = AvValue::string("0x142f072e0");
  f["apply_fade"] = AvValue::boolean(true);
  f["apply_fade_call"] = AvValue::string("0x144d57dc0");
  f["fade_effective"] = AvValue::number(fade);
  f["blocks"] = AvValue::boolean(blocks);
  f["returns"] = AvValue::boolean(blocks);
  f["timer_seconds"] = blocks ? AvValue::number(fade) : AvValue::null();
  f["abort_call"] = AvValue::string("0x144d563a0");
  f["confidence"] = AvValue::string(kConfirmedExe);
  return d;
}

AvCueDecision selectHideEnding(const HideEndingArgs& args) {
  AvCueDecision d = modelledDecision("HideEnding");
  auto& f = d.fields;
  if (!args.targetFound) {
    f["outcome"] = AvValue::string("noop");
    f["reason"] = AvValue::string("hide_ending_target_not_found");
    f["apply_hide"] = AvValue::boolean(false);
    f["blocks"] = AvValue::boolean(false);
    f["returns"] = AvValue::boolean(false);
    f["confidence"] = AvValue::string(kConfirmedExe);
    return d;
  }
  if (!args.objectFound) {
    f["outcome"] = AvValue::string("noop");
    f["reason"] = AvValue::string("hide_ending_world_object_not_found");
    f["apply_hide"] = AvValue::boolean(false);
    f["blocks"] = AvValue::boolean(false);
    f["returns"] = AvValue::boolean(false);
    f["confidence"] = AvValue::string(kConfirmedExe);
    return d;
  }
  const bool blocks = args.wait && !args.alreadyHiding;
  AvValue reason = AvValue::null();
  if (!blocks) {
    reason = AvValue::string(args.wait
                                 ? "ending_already_hiding_obj_flag_0x3b4"
                                 : "wait_false");
  }
  f["outcome"] = AvValue::string(
      blocks ? "apply_hide_and_wait" : "apply_hide_and_return_false");
  f["reason"] = std::move(reason);
  f["apply_hide"] = AvValue::boolean(true);
  f["apply_hide_call"] = AvValue::string("0x144d99770");
  f["fade_seconds"] = AvValue::number(args.fadeSeconds);
  f["keep_back_seconds"] = AvValue::number(args.keepBackSeconds);
  f["blocks"] = AvValue::boolean(blocks);
  f["returns"] = AvValue::boolean(blocks);
  f["timer_seconds"] = blocks ? AvValue::number(0.0) : AvValue::null();
  f["finish_callback"] =
      blocks ? AvValue::string("0x144d7f1f0") : AvValue::null();
  f["finish_jump"] = AvValue::string("0x144d56700");
  f["abort_call"] = AvValue::string("0x144d7efc0");
  f["base_cancel_call"] = AvValue::string("0x144d563a0");
  f["confidence"] = AvValue::string(kConfirmedExe);
  return d;
}

double famAnimWaitTimerSeconds(bool wait, double maxWaitSeconds,
                               double holdFirstFrame) {
  if (wait && maxWaitSeconds > 0.0) {
    return std::max(0.0, holdFirstFrame) + maxWaitSeconds;
  }
  return maxWaitSeconds;
}

AvCueDecision selectPlayFamAnim(const PlayFamAnimArgs& args) {
  AvCueDecision d = modelledDecision("PlayFamAnim");
  auto& f = d.fields;
  if (!args.hasAnimData) {
    f["outcome"] = AvValue::string("no_play");
    f["reason"] = AvValue::string("missing_anim_instanced_struct");
    f["returns"] = AvValue::boolean(false);
    f["confidence"] = AvValue::string(kConfirmedExe);
    return d;
  }
  if (!args.handleCreated) {
    f["outcome"] = AvValue::string("no_handle");
    f["returns"] = AvValue::boolean(false);
    f["confidence"] = AvValue::string(kConfirmedExe);
    return d;
  }
  const double timer = famAnimWaitTimerSeconds(
      args.wait, args.maxWaitSeconds, args.holdFirstFrame);
  f["outcome"] =
      AvValue::string(args.tagInstancedStruct ? "play_by_tag" : "play_by_asset");
  f["play_call"] = AvValue::string(args.tagInstancedStruct ? "0x144daf560"
                                                           : "0x144daf620");
  f["selector"] = AvValue::string(args.tagInstancedStruct
                                      ? "runtime_tag_chooser"
                                      : "direct_asset");
  f["returns"] = AvValue::boolean(true);
  f["active"] = AvValue::boolean(true);
  f["waiting"] = AvValue::boolean(args.wait);
  f["timer_seconds"] = AvValue::number(timer);
  f["callbacks"] = AvValue::array(
      {AvValue::string("HandlePlayed"), AvValue::string("HandleFinished")});
  f["confidence"] = AvValue::string(kConfirmedExe);
  return d;
}

AvCueDecision selectDialogueVoice(const DialogueVoiceArgs& args) {
  AvCueDecision d = modelledDecision("Dialogue");
  auto& f = d.fields;
  if (args.noVoiceFlag) {
    f["voice_route"] = AvValue::string("suppressed_no_voice");
    f["voice_asset"] = AvValue::null();
    f["confidence"] = AvValue::string(kConfirmedExe);
    return d;
  }
  if (!args.activeInstanceValid || args.outerSkip) {
    f["voice_route"] = AvValue::string("skipped_voice_branch");
    f["voice_asset"] = AvValue::null();
    f["confidence"] = AvValue::string(kConfirmedExe);
    return d;
  }
  if (args.explicitVoice) {
    f["voice_route"] = AvValue::string("explicit_voice_instanced_struct");
    f["voice_asset"] = AvValue::boolean(true);
    f["confidence"] = AvValue::string(kConfirmedExe);
    return d;
  }
  if (!args.textKey.empty()) {
    f["voice_route"] =
        AvValue::string("auto_voice_by_text_key_hypothesis");
    f["voice_asset"] =
        AvValue::string("/Game/Bacchus/Audio/Voice/" + args.textKey);
    f["confidence"] = AvValue::string(kHypothesisNameConvention);
    return d;
  }
  f["voice_route"] = AvValue::string("none");
  f["voice_asset"] = AvValue::null();
  f["confidence"] = AvValue::string(kConfirmedExe);
  return d;
}

// ---------------------------------------------------------------------------
// Event evaluation
// ---------------------------------------------------------------------------

AvCueDecision evaluateCueEvent(const AvCueTable& table,
                               const AvCueEvent& event,
                               const AvCueContext& context) {
  const AvCommandSemantics* semantics = table.findCommand(event.command);
  AvCueDecision decision;
  decision.command = event.command;
  if (semantics == nullptr || !semantics->modelled) {
    decision.modelled = false;
    decision.recordedOnly = true;
    decision.fields["outcome"] = AvValue::string("recorded_only");
    decision.fields["reason"] =
        semantics == nullptr ? AvValue::string("unknown_command")
                             : AvValue::string("handler_not_modelled");
    decision.fields["confidence"] = AvValue::string(
        semantics != nullptr ? semantics->confidence : event.handlerConfidence);
    if (semantics != nullptr) {
      decision.fields["av_kind"] = AvValue::string(semantics->avKind);
      decision.fields["action"] = AvValue::string(semantics->action);
    }
    return decision;
  }

  PropertyResolver props{event, semantics};
  const std::string& command = event.command;

  if (command == "PlayBGM") {
    PlayBgmArgs args;
    args.keepAfterScriptEnd = props.boolean("bKeepAfterScriptEnd", false);
    args.fadeInTime = props.number("FadeInTime", 1.0);
    args.fadeOutTime = props.number("FadeOutTime", 1.0);
    args.skip = context.skip;
    args.ownerPresent = context.ownerPresent;
    return selectPlayBgm(args);
  }
  if (command == "PlaySE") {
    PlaySeArgs args;
    args.loop = props.boolean("Loop", false);
    if (context.soundCueLoopOverride >= 0) {
      args.soundCueLoop = context.soundCueLoopOverride != 0;
    } else {
      bool cueLoop = false;
      for (const int id : event.assetRefs) {
        const AvAsset* asset = table.findAsset(id);
        if (asset != nullptr && asset->kind == "audio_wave" &&
            asset->boolField("loop", false)) {
          cueLoop = true;
          break;
        }
      }
      args.soundCueLoop = cueLoop;
    }
    args.name = props.string("Name");
    args.keepAfterScriptEnd = props.boolean("bKeepAfterScriptEnd", false);
    args.fadeInTime = props.number("FadeInTime", 0.0);
    args.volume = props.number("Volume", 1.0);
    args.skip = context.skip;
    args.ownerPresent = context.ownerPresent;
    return selectPlaySe(args);
  }
  if (command == "StopBGM") {
    StopBgmArgs args;
    args.fadeOutTime = props.number("FadeOutTime", 1.0);
    args.directorPresent = context.directorPresent;
    return selectStopBgm(args);
  }
  if (command == "StopSE") {
    StopSeArgs args;
    args.name = props.string("Name");
    args.fadeOutTime = props.number("FadeOutTime", 0.5);
    return selectStopSe(args);
  }
  if (command == "SetBGMVolume") {
    SetBgmVolumeArgs args;
    args.volume = props.number("Volume", 1.0);
    args.duration = props.number("Duration", 0.5);
    args.wait = props.boolean("Wait", false);
    args.skip = context.skip;
    return selectSetBgmVolume(args);
  }
  if (command == "PlayFullscreenMovie") {
    PlayFullscreenMovieArgs args;
    args.wait = props.boolean("Wait", true);
    args.keepOnEnd = props.boolean("KeepOnEnd", false);
    args.chromaKey = props.boolean("ChromaKey", false);
    args.maxWaitSeconds = props.number("MaxWaitSeconds", 15.0);
    args.anotherMovieActive = context.anotherMovieActive;
    return selectPlayFullscreenMovie(args);
  }
  if (command == "WaitFullscreenMovie") {
    WaitFullscreenMovieArgs args;
    args.active = context.movieActive;
    args.handleId = context.movieHandleId;
    args.maxWaitSeconds = props.number("MaxWaitSeconds", 15.0);
    return selectWaitFullscreenMovie(args);
  }
  if (command == "HideFullscreenMovie") {
    HideFullscreenMovieArgs args;
    args.active = context.movieActive;
    args.hidden = context.movieHidden;
    return selectHideFullscreenMovie(args);
  }
  if (command == "PreloadMovie") {
    PreloadMovieArgs args;
    args.wait = props.boolean("Wait", false);
    args.alreadyOpenFinished = context.movieOpenFinished;
    args.maxWaitSeconds = props.number("MaxWaitSeconds", 10.0);
    return selectPreloadMovie(args);
  }
  if (command == "WaitMovieTime") {
    WaitMovieTimeArgs args;
    args.skip = context.skip;
    args.playing = context.moviePlaying;
    args.paused = context.moviePaused;
    args.currentSeconds = context.movieCurrentSeconds;
    args.seconds = props.number("Seconds", 0.0);
    args.maxWaitSeconds = props.number("MaxWaitSeconds", 10.0);
    return selectWaitMovieTime(args);
  }
  if (command == "PauseMovie") {
    PauseMovieArgs args;
    args.playing = context.moviePlaying;
    return selectPauseMovie(args);
  }
  if (command == "HideDeathCall") {
    HideDeathCallArgs args;
    args.worldPresent = context.deathCallWorldPresent;
    args.handlePresent = context.deathCallHandlePresent;
    args.entryFound = context.deathCallEntryFound;
    args.skip = context.skip;
    args.fadeSeconds = props.number("FadeSeconds", 1.0);
    args.wait = props.boolean("Wait", true);
    return selectHideDeathCall(args);
  }
  if (command == "HideEnding") {
    HideEndingArgs args;
    args.targetFound = context.endingTargetFound;
    args.objectFound = context.endingObjectFound;
    args.wait = props.boolean("Wait", true);
    args.alreadyHiding = context.endingAlreadyHiding;
    args.fadeSeconds = props.number("FadeSeconds", 0.0);
    args.keepBackSeconds = props.number("KeepBackSeconds", 0.0);
    return selectHideEnding(args);
  }
  if (command == "PlayFamAnim" || command == "PlaySearchFamAnim" ||
      command == "PlayFamAnimNoVoice" ||
      command == "PlayFamAnimKeepCamera") {
    PlayFamAnimArgs args;
    const AvValue* anim = event.findProperty("Anim");
    const bool hasAnimProperty = anim != nullptr && !anim->isNull();
    bool hasAnimRef = false;
    bool tagRef = false;
    for (const int id : event.assetRefs) {
      const AvAsset* asset = table.findAsset(id);
      if (asset == nullptr) {
        continue;
      }
      if (asset->kind == "fam_animation" ||
          asset->kind == "fam_gameplay_tag") {
        hasAnimRef = true;
      }
      if (asset->kind == "fam_gameplay_tag") {
        tagRef = true;
      }
    }
    args.hasAnimData =
        context.famHasAnimData && (hasAnimProperty || hasAnimRef);
    bool tagStruct = false;
    if (anim != nullptr && anim->isObject() && anim->find("tag") != nullptr) {
      tagStruct = true;
    }
    args.tagInstancedStruct = tagStruct || tagRef;
    args.wait = props.boolean("Wait", true);
    args.maxWaitSeconds = props.number("MaxWaitSeconds", 30.0);
    args.holdFirstFrame = props.number("HoldFirstFrame", 0.0);
    args.handleCreated = context.famHandleCreated;
    return selectPlayFamAnim(args);
  }
  if (command == "Dialogue" || command == "DialogueNoVoice" ||
      command == "AcceptDialogue" || command == "ChoiceDialogue" ||
      command == "VoiceSyncDialogue") {
    DialogueVoiceArgs args;
    args.noVoiceFlag = command == "DialogueNoVoice";
    args.outerSkip = context.skip;
    args.activeInstanceValid = context.dialogueActiveInstanceValid;
    bool explicitVoice = false;
    const AvValue* voice = event.findProperty("Voice");
    if (voice != nullptr) {
      if (voice->isString() && !voice->asString().empty()) {
        explicitVoice = true;
      } else if (voice->isObject() && !voice->objectMembers().empty()) {
        explicitVoice = true;
      }
    }
    if (!explicitVoice) {
      explicitVoice = assetRefsExplicitVoice(table, event);
    }
    args.explicitVoice = explicitVoice;
    args.textKey = dialogueTextKey(table, event);
    AvCueDecision result = selectDialogueVoice(args);
    result.command = command;
    return result;
  }

  // Defensive: a command marked modelled without a selector implementation is
  // reported as recorded-only rather than fabricating behaviour.
  decision.modelled = false;
  decision.recordedOnly = true;
  decision.fields["outcome"] = AvValue::string("recorded_only");
  decision.fields["reason"] = AvValue::string("selector_not_implemented");
  decision.fields["confidence"] = AvValue::string(semantics->confidence);
  return decision;
}

// ---------------------------------------------------------------------------
// Sequence trace
// ---------------------------------------------------------------------------

AvCueSequenceTrace runAvCueSequence(const AvCueTable& table,
                                    const AvCueScript& script,
                                    const AvCueContext& context) {
  AvCueSequenceTrace trace;
  trace.scriptId = script.scriptId;
  trace.steps.reserve(script.events.size());
  std::string canonical;
  for (const auto& event : script.events) {
    AvCueSequenceStep step;
    step.nodeId = event.nodeId;
    step.command = event.command;
    step.decision = evaluateCueEvent(table, event, context);
    ++trace.eventCount;
    if (step.decision.modelled) {
      ++trace.modelledCount;
    } else {
      ++trace.recordedOnlyCount;
    }
    if (step.decision.boolField("blocks", false)) {
      ++trace.blockingCount;
    }
    canonical += event.nodeId;
    canonical.push_back('\t');
    canonical += event.command;
    canonical.push_back('\t');
    canonical += step.decision.modelled ? "modelled" : "recorded_only";
    canonical.push_back('\t');
    canonical += canonicalDecisionFields(step.decision.fields);
    canonical.push_back('\n');
    trace.steps.push_back(std::move(step));
  }
  trace.canonical = std::move(canonical);
  trace.digest = sha256Hex(trace.canonical);
  return trace;
}

}  // namespace dg::runtime
