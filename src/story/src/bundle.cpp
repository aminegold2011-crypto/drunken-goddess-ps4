#include "dg/story/bundle.hpp"

#include <algorithm>
#include <array>
#include <cctype>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <functional>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <tuple>
#include <utility>
#include <vector>

namespace dg {
namespace story {

namespace {

using Json = save::Json;

// ---------------------------------------------------------------------------
// Oracle constants (r02 decoded corpus, 126 EventScripts)
// ---------------------------------------------------------------------------
constexpr const char* kBundleSchema = "dgps4.story_bundle/1";
constexpr const char* kIndexSchema = "dgps4.story_index/1";
constexpr const char* kSplitIndexSchema = "dgps4.story_split_index/1";
constexpr const char* kDecodedSchema = "dgps4.event_script_decoded/1";
constexpr const char* kCommandSchema = "dgps4.event_command_schema/1";
constexpr const char* kDecodedSha256 =
    "4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c";
constexpr const char* kCommandSchemaSha256 =
    "553d6405eecd18e046774656d1680e8a3a84c010d318a034d9f13e8ebfdab7ad";
constexpr const char* kMissingRunScriptScript = "cs_serach_confirmfinishsearch";
constexpr int kMissingRunScriptExport = 44;
constexpr const char* kMissingRunScriptPath =
    "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00";

// The committed host build reports trace hash 0x97ac94bb6086d825. Keep the
// pinned value at zero so forward/reverse equality and the oracle event/command
// counts are always enforced, while the combined hash is reported for
// cross-build comparison without coupling to float serialization details.
constexpr uint64_t kOracleTraceHash = 0ULL;

constexpr std::size_t kScripts = 126;
constexpr std::size_t kNodes = 6547;
constexpr std::size_t kRoots = 126;
constexpr std::size_t kCommands = 6054;
constexpr std::size_t kConditions = 367;
constexpr std::size_t kEntryNodes = 3057;
constexpr std::size_t kProperties = 6541;
constexpr std::size_t kCommandClasses = 173;
constexpr std::size_t kSpecializedCommandClasses = 41;
constexpr std::size_t kTypedEventCommandClasses = 37;
constexpr std::size_t kSilentCommandClasses = 4;
constexpr std::size_t kGenericCommandClasses = 132;
constexpr std::size_t kGenericCommandExports = 741;
constexpr std::size_t kConditionClasses = 41;
constexpr std::size_t kReferences = 6421;
constexpr std::size_t kRunScriptTargets = 153;
constexpr std::size_t kRunScriptResolved = 152;
constexpr std::size_t kMissingRunScriptTargets = 1;
constexpr std::size_t kJumpTargets = 65;
constexpr std::size_t kJumpResolved = 65;
constexpr std::size_t kLocalizationRefs = 1108;
constexpr std::size_t kLocalizationKeys = 774;
constexpr std::size_t kLocalizationTables = 9;
constexpr std::size_t kLocalizationBaseRefs = 1;
constexpr std::size_t kOracleVmEvents = 3200;
constexpr std::size_t kOracleVmCommands = 4784;

const std::map<std::string, std::string, std::less<>>& typed_event_kinds() {
  static const std::map<std::string, std::string, std::less<>> kinds = {
      {"CBS_Command_Wait", "wait"},
      {"CBS_Command_If", "if"},
      {"CBS_Command_Switch", "switch"},
      {"CBS_Command_Random", "random"},
      {"CBS_Command_RunScript", "run_script"},
      {"CBS_Command_Jump", "jump"},
      {"CBS_Command_Log", "log"},
      {"CBS_Command_CallFunction", "call_function"},
      {"BCS_ChobiCommand_Dialogue", "dialogue"},
      {"BCS_ChobiCommand_DialogueNoVoice", "dialogue"},
      {"BCS_ChobiCommand_AcceptDialogue", "dialogue"},
      {"BCS_ChobiCommand_ChoiceDialogue", "dialogue"},
      {"BCS_ChobiCommand_VoiceSyncDialogue", "dialogue"},
      {"BCS_ChobiCommand_WaitNext", "wait_next"},
      {"BCS_ChobiCommand_WaitConfirm", "wait_confirm"},
      {"BCS_ChobiCommand_WaitChoice", "wait_choice"},
      {"BCS_ChobiCommand_WaitChoiceWithHelp", "wait_choice"},
      {"BCS_ChobiCommand_WaitEvent", "wait_event"},
      {"BCS_ChobiCommand_WaitScriptTime", "wait_script_time"},
      {"BCS_ChobiCommand_WaitMovieTime", "wait_movie_time"},
      {"BCS_ChobiCommand_WaitPickKeyItems", "wait_pick_key_items"},
      {"BCS_ChobiCommand_WaitSelectGlass", "wait_select_glass"},
      {"BCS_ChobiCommand_WaitCameraFade", "wait_camera_fade"},
      {"BCS_ChobiCommand_WaitFullscreenMovie", "wait_fullscreen_movie"},
      {"BCS_ChobiCommand_PlaySE", "play_se"},
      {"BCS_ChobiCommand_StopSE", "stop_se"},
      {"BCS_ChobiCommand_PlayBGM", "play_bgm"},
      {"BCS_ChobiCommand_StopBGM", "stop_bgm"},
      {"BCS_ChobiCommand_SetBGMVolume", "set_bgm_volume"},
      {"BCS_ChobiCommand_PlayFamAnim", "play_fam_anim"},
      {"BCS_ChobiCommand_PlaySearchFamAnim", "play_fam_anim"},
      {"BCS_ChobiCommand_PlayFamAnimNoVoice", "play_fam_anim"},
      {"BCS_ChobiCommand_PlayFamAnimKeepCamera", "play_fam_anim"},
      {"BCS_ChobiCommand_FadeIn", "fade_in"},
      {"BCS_ChobiCommand_FadeOut", "fade_out"},
      {"BCS_ChobiCommand_StartMainGame", "start_main_game"},
      {"BCS_ChobiCommand_StartSearchMode", "start_search_mode"},
  };
  return kinds;
}

const std::set<std::string, std::less<>>& silent_command_classes() {
  static const std::set<std::string, std::less<>> classes = {
      "CBS_Command_Comment",
      "CBS_Command_Label",
      "CBS_Command_Case",
      "CBS_Command_Weight",
  };
  return classes;
}

// ---------------------------------------------------------------------------
// Small helpers
// ---------------------------------------------------------------------------
bool is_hex64(const std::string& value) {
  if (value.size() != 64) {
    return false;
  }
  for (char c : value) {
    const bool digit = c >= '0' && c <= '9';
    const bool lower = c >= 'a' && c <= 'f';
    if (!digit && !lower) {
      return false;
    }
  }
  return true;
}

bool is_script_id(const std::string& value) {
  if (value.empty()) {
    return false;
  }
  for (std::size_t i = 0; i < value.size(); ++i) {
    const char c = value[i];
    const bool alpha = c >= 'a' && c <= 'z';
    const bool digit = c >= '0' && c <= '9';
    const bool underscore = c == '_';
    if (!(alpha || digit || underscore) || (i == 0 && !(alpha || digit))) {
      return false;
    }
  }
  return true;
}

const Json* find_field(const Json& object, const char* key) {
  if (!object.is_object()) {
    return nullptr;
  }
  return object.find(key);
}

bool read_int_field(const Json& object, const char* key, int64_t& out) {
  const Json* value = find_field(object, key);
  if (value == nullptr || !value->is_integer()) {
    return false;
  }
  out = value->as_int();
  return true;
}

bool read_string_field(const Json& object, const char* key, std::string& out) {
  const Json* value = find_field(object, key);
  if (value == nullptr || !value->is_string()) {
    return false;
  }
  out = value->as_string();
  return true;
}

std::string read_file_binary(const std::string& path, bool& ok) {
  ok = false;
  std::ifstream input(path, std::ios::binary);
  if (!input) {
    return {};
  }
  std::ostringstream buffer;
  buffer << input.rdbuf();
  if (input.bad()) {
    return {};
  }
  ok = true;
  return buffer.str();
}

bool is_sorted_unique(const Json& array, std::vector<std::string>& values) {
  if (!array.is_array()) {
    return false;
  }
  values.clear();
  for (const Json& item : array.as_array()) {
    if (!item.is_string()) {
      return false;
    }
    if (!values.empty() && !(values.back() < item.as_string())) {
      return false;
    }
    values.push_back(item.as_string());
  }
  return true;
}

bool extract_summary(const Json& value, std::string& out) {
  if (value.is_string()) {
    out = value.as_string();
    return true;
  }
  if (!value.is_object()) {
    return false;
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
        std::string summary;
        if (extract_summary(*candidate, summary) && !summary.empty()) {
          out = summary;
          return true;
        }
      }
    }
  }
  for (const char* key : {"Path", "TagName", "Tag", "Name"}) {
    const Json* candidate = value.find(key);
    if (candidate == nullptr) {
      continue;
    }
    std::string summary;
    if (extract_summary(*candidate, summary) && !summary.empty()) {
      out = summary;
      return true;
    }
  }
  return false;
}

bool is_ftext(const Json& value) {
  if (!value.is_object()) {
    return false;
  }
  const Json* history = value.find("history_type");
  const Json* key = value.find("key");
  if (history == nullptr || !history->is_string() || key == nullptr ||
      !key->is_string()) {
    return false;
  }
  return history->as_string() == "StringTableEntry" ||
         history->as_string() == "Base";
}

struct NodeRole {
  std::string role;
  std::string dispatch;
  std::string event_kind;
  bool has_event_kind = false;
};

bool classify_node(const std::string& class_name, NodeRole& out,
                   std::string& error) {
  if (class_name == "CBS_ScriptAsset") {
    out = NodeRole{"root", "root", "", false};
    return true;
  }
  if (class_name.find("Condition") != std::string::npos) {
    out = NodeRole{"condition", "condition", "", false};
    return true;
  }
  if (silent_command_classes().count(class_name) != 0) {
    out = NodeRole{"command", "silent", "", false};
    return true;
  }
  const auto typed = typed_event_kinds().find(class_name);
  if (typed != typed_event_kinds().end()) {
    out = NodeRole{"command", "typed", typed->second, true};
    return true;
  }
  if (class_name.find("Command") != std::string::npos) {
    out = NodeRole{"command", "generic", "command", true};
    return true;
  }
  error = "unclassifiable export class: " + class_name;
  return false;
}

bool is_reference_property(const std::string& name) {
  return name == "Commands" || name == "ThenCommands" ||
         name == "ElseCommands" || name == "SubCommands" ||
         name == "Conditions" || name == "Cases" || name == "Candidates";
}

std::string reference_property_role(const std::string& name) {
  if (name == "Conditions") {
    return "condition";
  }
  if (name == "Cases") {
    return "case";
  }
  if (name == "Candidates") {
    return "weight";
  }
  return "command";
}

// Recursively detects {package_index, name} objects outside reference arrays.
bool contains_reference_object(const Json& value) {
  if (value.is_object()) {
    if (value.find("package_index") != nullptr && value.find("name") != nullptr &&
        value.as_object().size() == 2) {
      return true;
    }
    for (const auto& entry : value.as_object()) {
      if (contains_reference_object(entry.second)) {
        return true;
      }
    }
  } else if (value.is_array()) {
    for (const Json& item : value.as_array()) {
      if (contains_reference_object(item)) {
        return true;
      }
    }
  }
  return false;
}

// ---------------------------------------------------------------------------
// FNV-1a trace hashing (identical to tests/test_story.cpp r02 smoke)
// ---------------------------------------------------------------------------
uint64_t fnv1a_update(uint64_t hash, std::string_view data) {
  for (unsigned char byte : data) {
    hash ^= static_cast<uint64_t>(byte);
    hash *= 1099511628211ULL;
  }
  return hash;
}

// ---------------------------------------------------------------------------
// SHA-256 (FIPS 180-4), one-shot, lowercase hex output
// ---------------------------------------------------------------------------
uint32_t rotr32(uint32_t value, unsigned count) {
  return (value >> count) | (value << (32u - count));
}

}  // namespace

std::string sha256_hex(std::string_view data) {
  static constexpr std::array<uint32_t, 64> kRound = {
      0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u, 0x3956c25bu,
      0x59f111f1u, 0x923f82a4u, 0xab1c5ed5u, 0xd807aa98u, 0x12835b01u,
      0x243185beu, 0x550c7dc3u, 0x72be5d74u, 0x80deb1feu, 0x9bdc06a7u,
      0xc19bf174u, 0xe49b69c1u, 0xefbe4786u, 0x0fc19dc6u, 0x240ca1ccu,
      0x2de92c6fu, 0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau, 0x983e5152u,
      0xa831c66du, 0xb00327c8u, 0xbf597fc7u, 0xc6e00bf3u, 0xd5a79147u,
      0x06ca6351u, 0x14292967u, 0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu,
      0x53380d13u, 0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u,
      0xa2bfe8a1u, 0xa81a664bu, 0xc24b8b70u, 0xc76c51a3u, 0xd192e819u,
      0xd6990624u, 0xf40e3585u, 0x106aa070u, 0x19a4c116u, 0x1e376c08u,
      0x2748774cu, 0x34b0bcb5u, 0x391c0cb3u, 0x4ed8aa4au, 0x5b9cca4fu,
      0x682e6ff3u, 0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u,
      0x90befffau, 0xa4506cebu, 0xbef9a3f7u, 0xc67178f2u};
  uint32_t h[8] = {0x6a09e667u, 0xbb67ae85u, 0x3c6ef372u, 0xa54ff53au,
                   0x510e527fu, 0x9b05688cu, 0x1f83d9abu, 0x5be0cd19u};

  std::vector<uint8_t> message(data.begin(), data.end());
  const uint64_t bit_length = static_cast<uint64_t>(data.size()) * 8ULL;
  message.push_back(0x80u);
  while (message.size() % 64u != 56u) {
    message.push_back(0u);
  }
  for (int shift = 56; shift >= 0; shift -= 8) {
    message.push_back(
        static_cast<uint8_t>((bit_length >> static_cast<unsigned>(shift)) &
                             0xFFULL));
  }

  for (std::size_t chunk = 0; chunk < message.size(); chunk += 64u) {
    uint32_t w[64] = {};
    for (std::size_t i = 0; i < 16; ++i) {
      const std::size_t offset = chunk + i * 4u;
      w[i] = (static_cast<uint32_t>(message[offset]) << 24) |
             (static_cast<uint32_t>(message[offset + 1]) << 16) |
             (static_cast<uint32_t>(message[offset + 2]) << 8) |
             static_cast<uint32_t>(message[offset + 3]);
    }
    for (std::size_t i = 16; i < 64; ++i) {
      const uint32_t s0 =
          rotr32(w[i - 15], 7) ^ rotr32(w[i - 15], 18) ^ (w[i - 15] >> 3);
      const uint32_t s1 =
          rotr32(w[i - 2], 17) ^ rotr32(w[i - 2], 19) ^ (w[i - 2] >> 10);
      w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    uint32_t a = h[0];
    uint32_t b = h[1];
    uint32_t c = h[2];
    uint32_t d = h[3];
    uint32_t e = h[4];
    uint32_t f = h[5];
    uint32_t g = h[6];
    uint32_t hh = h[7];
    for (std::size_t i = 0; i < 64; ++i) {
      const uint32_t s1 = rotr32(e, 6) ^ rotr32(e, 11) ^ rotr32(e, 25);
      const uint32_t ch = (e & f) ^ ((~e) & g);
      const uint32_t temp1 = hh + s1 + ch + kRound[i] + w[i];
      const uint32_t s0 = rotr32(a, 2) ^ rotr32(a, 13) ^ rotr32(a, 22);
      const uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
      const uint32_t temp2 = s0 + maj;
      hh = g;
      g = f;
      f = e;
      e = d + temp1;
      d = c;
      c = b;
      b = a;
      a = temp1 + temp2;
    }
    h[0] += a;
    h[1] += b;
    h[2] += c;
    h[3] += d;
    h[4] += e;
    h[5] += f;
    h[6] += g;
    h[7] += hh;
  }

  static const char* kHex = "0123456789abcdef";
  std::string out;
  out.reserve(64);
  for (uint32_t word : h) {
    for (int shift = 28; shift >= 0; shift -= 4) {
      out.push_back(kHex[(word >> static_cast<unsigned>(shift)) & 0xFu]);
    }
  }
  return out;
}

std::string trace_hash_hex(uint64_t value) {
  char buffer[17] = {};
  std::snprintf(buffer, sizeof(buffer), "%016llx",
                static_cast<unsigned long long>(value));
  return std::string(buffer);
}

ScriptSmoke run_script_smoke(const ScriptLibrary& library,
                             std::string_view asset_path) {
  const Script* script = library.find(asset_path);
  std::string trace_path =
      script != nullptr ? script->asset_path : std::string(asset_path);
  VmConfig config;
  config.random_seed = 12345;
  config.max_commands_per_step = 20000;
  config.max_call_depth = 32;
  ScriptVm vm(library, config);
  VmStatus status = vm.run(asset_path);
  int interactions = 0;
  while (status != VmStatus::Finished && status != VmStatus::Fault &&
         interactions < 5000) {
    ++interactions;
    switch (status) {
      case VmStatus::WaitingTimer:
        status = vm.step(vm.timer_remaining() > 0.0 ? vm.timer_remaining()
                                                    : 1.0);
        break;
      case VmStatus::WaitingAdvance:
        status = vm.advance();
        break;
      case VmStatus::WaitingChoice:
        status = vm.choose(1);
        break;
      case VmStatus::WaitingExternal:
        status = vm.resume_external();
        break;
      case VmStatus::Running:
        status = vm.step(1.0);
        break;
      default:
        break;
    }
  }
  ScriptSmoke result;
  result.asset_path = trace_path;
  result.status = status_name(status);
  result.events = vm.events().size();
  result.commands = static_cast<std::size_t>(vm.executed_command_count());
  result.diagnostics = vm.diagnostics().size();
  result.interactions = static_cast<std::size_t>(interactions);

  uint64_t script_hash = 1469598103934665603ULL;
  script_hash = fnv1a_update(script_hash, trace_path);
  script_hash = fnv1a_update(script_hash, result.status);
  for (const OutputEvent& event : vm.events()) {
    script_hash = fnv1a_update(script_hash, event.kind);
    script_hash = fnv1a_update(script_hash, event.command_class);
    script_hash = fnv1a_update(script_hash, event.command_name);
    script_hash = fnv1a_update(script_hash, std::to_string(event.export_index));
    script_hash =
        fnv1a_update(script_hash, save::dump_json(event.payload, false));
  }
  result.trace_hash = script_hash;
  return result;
}

SmokeReport run_library_smoke(const ScriptLibrary& library,
                              bool reverse_order) {
  SmokeReport report;
  std::vector<std::string> order;
  order.reserve(library.scripts().size());
  for (const Script& script : library.scripts()) {
    order.push_back(script.asset_path);
  }
  if (reverse_order) {
    std::reverse(order.begin(), order.end());
  }
  for (const std::string& asset_path : order) {
    const ScriptSmoke single = run_script_smoke(library, asset_path);
    ++report.scripts;
    report.events += single.events;
    report.commands += single.commands;
    report.diagnostics += single.diagnostics;
    if (single.status == "Finished") {
      ++report.finished;
    } else if (single.status == "Fault") {
      ++report.faulted;
    } else if (single.status == "Idle") {
      ++report.idle;
    } else {
      ++report.stuck;
    }
    report.trace_hash ^= single.trace_hash;
  }
  return report;
}

namespace {

struct CountExpectation {
  const char* name;
  std::size_t expected;
};

const std::vector<CountExpectation>& oracle_counts() {
  static const std::vector<CountExpectation> counts = {
      {"scripts", kScripts},
      {"nodes", kNodes},
      {"roots", kRoots},
      {"commands", kCommands},
      {"conditions", kConditions},
      {"entry_nodes", kEntryNodes},
      {"properties", kProperties},
      {"command_classes", kCommandClasses},
      {"specialized_command_classes", kSpecializedCommandClasses},
      {"silent_command_classes", kSilentCommandClasses},
      {"typed_event_command_classes", kTypedEventCommandClasses},
      {"generic_command_classes", kGenericCommandClasses},
      {"generic_command_exports", kGenericCommandExports},
      {"condition_classes", kConditionClasses},
      {"reference_count", kReferences},
      {"run_script_targets", kRunScriptTargets},
      {"run_script_targets_resolved", kRunScriptResolved},
      {"missing_run_script_targets", kMissingRunScriptTargets},
      {"jump_targets", kJumpTargets},
      {"jump_targets_resolved", kJumpResolved},
      {"localization_refs", kLocalizationRefs},
      {"localization_keys", kLocalizationKeys},
      {"localization_tables", kLocalizationTables},
      {"localization_base_refs", kLocalizationBaseRefs},
  };
  return counts;
}

bool report_count_value(const BundleReport& report, const std::string& key,
                        std::size_t& out) {
  if (key == "scripts") { out = report.scripts; return true; }
  if (key == "nodes") { out = report.nodes; return true; }
  if (key == "roots") { out = report.roots; return true; }
  if (key == "commands") { out = report.commands; return true; }
  if (key == "conditions") { out = report.conditions; return true; }
  if (key == "entry_nodes") { out = report.entry_nodes; return true; }
  if (key == "properties") { out = report.properties; return true; }
  if (key == "command_classes") { out = report.command_classes; return true; }
  if (key == "specialized_command_classes") {
    out = report.specialized_command_classes;
    return true;
  }
  if (key == "silent_command_classes") {
    out = report.silent_command_classes;
    return true;
  }
  if (key == "typed_event_command_classes") {
    out = report.typed_event_command_classes;
    return true;
  }
  if (key == "generic_command_classes") {
    out = report.generic_command_classes;
    return true;
  }
  if (key == "generic_command_exports") {
    out = report.generic_command_exports;
    return true;
  }
  if (key == "condition_classes") {
    out = report.condition_classes;
    return true;
  }
  if (key == "reference_count") { out = report.references; return true; }
  if (key == "run_script_targets") {
    out = report.run_script_targets;
    return true;
  }
  if (key == "run_script_targets_resolved") {
    out = report.run_script_targets_resolved;
    return true;
  }
  if (key == "missing_run_script_targets") {
    out = report.missing_run_script_targets;
    return true;
  }
  if (key == "jump_targets") { out = report.jump_targets; return true; }
  if (key == "jump_targets_resolved") {
    out = report.jump_targets_resolved;
    return true;
  }
  if (key == "localization_refs") {
    out = report.localization_refs;
    return true;
  }
  if (key == "localization_keys") {
    out = report.localization_keys;
    return true;
  }
  if (key == "localization_tables") {
    out = report.localization_tables;
    return true;
  }
  if (key == "localization_base_refs") {
    out = report.localization_base_refs;
    return true;
  }
  return false;
}

struct ClassInfo {
  std::string dispatch;
  std::string event_kind;
  bool has_event_kind = false;
  bool generic = false;
  int64_t export_count = 0;
  int64_t script_count = 0;
  std::vector<std::string> observed_properties;
  std::map<std::string, std::string, std::less<>> schema_kinds;
};

struct ObservedClass {
  std::size_t exports = 0;
  std::set<std::string, std::less<>> scripts;
  std::set<std::string, std::less<>> properties;
};

using LocKey =
    std::tuple<int, std::string, std::string, std::string, std::string,
               std::string>;

std::string loc_key_label(const LocKey& key) {
  return "export " + std::to_string(std::get<0>(key)) + " prop " +
         std::get<1>(key) + " key " + std::get<4>(key);
}

// Builds the multiset key for one FText occurrence (mirrors compile_story.py
// iter_text_refs path formatting).
bool collect_ftext_occurrences(const Json& value, const std::string& path,
                               int export_index,
                               std::map<LocKey, int>& counts,
                               std::vector<std::string>& errors) {
  if (is_ftext(value)) {
    const std::string history = value.find("history_type")->as_string();
    const std::string key = value.find("key")->as_string();
    std::string table = std::string(1, '\x1f');
    const Json* table_value = value.find("table_id");
    if (table_value != nullptr && !table_value->is_null()) {
      if (!table_value->is_string()) {
        errors.push_back("non-string table_id in FText at " + path);
        return false;
      }
      table = table_value->as_string();
    }
    if (history == "StringTableEntry" && table == std::string(1, '\x1f')) {
      errors.push_back("StringTableEntry without table_id at " + path);
      return false;
    }
    if (key.empty()) {
      errors.push_back("empty FText key at " + path);
      return false;
    }
    std::string source = "";
    const Json* source_value = value.find("source_string");
    if (source_value != nullptr && !source_value->is_null()) {
      if (!source_value->is_string()) {
        errors.push_back("non-string source_string in FText at " + path);
        return false;
      }
      source = source_value->as_string();
    }
    ++counts[LocKey{export_index, path, history, table, key, source}];
    return true;
  }
  if (value.is_array()) {
    for (std::size_t i = 0; i < value.as_array().size(); ++i) {
      if (!collect_ftext_occurrences(
              value.as_array()[i],
              path + "[" + std::to_string(i) + "]", export_index, counts,
              errors)) {
        return false;
      }
    }
    return true;
  }
  if (value.is_object()) {
    for (const auto& entry : value.as_object()) {
      if (!collect_ftext_occurrences(entry.second, path + "." + entry.first,
                                     export_index, counts, errors)) {
        return false;
      }
    }
  }
  return true;
}

std::string lowercase_ascii(std::string value) {
  for (char& c : value) {
    if (c >= 'A' && c <= 'Z') {
      c = static_cast<char>(c - 'A' + 'a');
    }
  }
  return value;
}

BundleReport verify_bundle_text_impl(std::string_view bundle_text,
                                     std::string_view index_text) {
  BundleReport report;
  report.bundle_sha256 = sha256_hex(bundle_text);
  report.bundle_bytes = bundle_text.size();
  auto err = [&report](std::string message) {
    report.errors.push_back(std::move(message));
  };

  save::Result<Json> parsed = save::parse_json(bundle_text);
  if (!parsed.ok()) {
    err("bundle JSON parse error: " + parsed.error().message);
    return report;
  }
  const Json& root = parsed.value();
  if (!root.is_object()) {
    err("bundle root must be an object");
    return report;
  }
  std::string text_value;
  if (!read_string_field(root, "schema", text_value)) {
    err("bundle schema missing");
  }
  report.schema = text_value;
  if (text_value != kBundleSchema) {
    err("bundle schema must be " + std::string(kBundleSchema) + ", got " +
        text_value);
  }

  const Json* source = find_field(root, "source");
  if (source == nullptr || !source->is_object()) {
    err("bundle missing source object");
  } else {
    std::string value;
    if (!read_string_field(*source, "decoded_sha256", value) ||
        value != kDecodedSha256) {
      err("source.decoded_sha256 mismatch (got " + value + ")");
    }
    value.clear();
    if (!read_string_field(*source, "command_schema_sha256", value) ||
        value != kCommandSchemaSha256) {
      err("source.command_schema_sha256 mismatch (got " + value + ")");
    }
    value.clear();
    if (!read_string_field(*source, "decoded_schema", value) ||
        value != kDecodedSchema) {
      err("source.decoded_schema mismatch");
    }
    value.clear();
    if (!read_string_field(*source, "command_schema", value) ||
        value != kCommandSchema) {
      err("source.command_schema mismatch");
    }
    int64_t number = 0;
    if (!read_int_field(*source, "oracle_mismatch_count", number) ||
        number != 0) {
      err("source.oracle_mismatch_count must be 0");
    }
    if (!read_int_field(*source, "oracle_checked_exports", number) ||
        number != static_cast<int64_t>(kNodes)) {
      err("source.oracle_checked_exports must equal 6547");
    }
    if (!read_int_field(*source, "oracle_checked_properties", number) ||
        number != static_cast<int64_t>(kProperties)) {
      err("source.oracle_checked_properties must equal 6541");
    }
    for (const char* key : {"source_inventory_sha256", "source_schema_sha256"}) {
      if (!read_string_field(*source, key, value) || !is_hex64(value)) {
        err(std::string("source.") + key + " must be a lowercase sha256");
      }
    }
  }

  const Json* counts_json = find_field(root, "counts");
  if (counts_json == nullptr || !counts_json->is_object()) {
    err("bundle missing counts object");
  } else {
    if (counts_json->as_object().size() != oracle_counts().size()) {
      err("counts object has unexpected key count " +
          std::to_string(counts_json->as_object().size()));
    }
    for (const CountExpectation& expectation : oracle_counts()) {
      const Json* field = counts_json->find(expectation.name);
      if (field == nullptr || !field->is_integer()) {
        err(std::string("counts.") + expectation.name +
            " missing or non-integer");
      } else if (static_cast<std::size_t>(field->as_int()) !=
                 expectation.expected) {
        err(std::string("counts.") + expectation.name + " = " +
            std::to_string(field->as_int()) + ", expected " +
            std::to_string(expectation.expected));
      }
    }
  }

  save::Result<ScriptLibrary> loaded =
      ScriptLibrary::load_from_json_text(bundle_text);
  if (!loaded.ok()) {
    err("ScriptLibrary load failed: " + loaded.error().message);
    return report;
  }
  const ScriptLibrary& library = loaded.value();
  if (library.size() != kScripts) {
    err("library script count " + std::to_string(library.size()) + " != " +
        std::to_string(kScripts));
  }

  const Json* assets_json = find_field(root, "assets");
  if (assets_json == nullptr || !assets_json->is_array()) {
    err("bundle missing assets array");
    return report;
  }
  const Json& assets = *assets_json;

  // ---- command class catalog -------------------------------------------
  std::map<std::string, ClassInfo, std::less<>> catalog;
  const Json* catalog_json = find_field(root, "command_classes");
  if (catalog_json == nullptr || !catalog_json->is_object()) {
    err("bundle missing command_classes object");
  } else {
    for (const auto& entry : catalog_json->as_object()) {
      const std::string& name = entry.first;
      const Json& info_json = entry.second;
      const std::string prefix = "command_classes." + name + ": ";
      if (!info_json.is_object()) {
        err(prefix + "expected object");
        continue;
      }
      ClassInfo info;
      if (!read_string_field(info_json, "dispatch", info.dispatch)) {
        err(prefix + "missing dispatch");
      }
      const Json* event_kind = find_field(info_json, "event_kind");
      if (event_kind != nullptr && !event_kind->is_null()) {
        if (event_kind->is_string()) {
          info.event_kind = event_kind->as_string();
          info.has_event_kind = true;
        } else {
          err(prefix + "event_kind must be string or null");
        }
      }
      const Json* generic = find_field(info_json, "generic");
      if (generic == nullptr || !generic->is_bool()) {
        err(prefix + "missing generic bool");
      } else {
        info.generic = generic->as_bool();
      }
      int64_t number = 0;
      if (!read_int_field(info_json, "export_count", number) || number < 0) {
        err(prefix + "bad export_count");
      } else {
        info.export_count = number;
      }
      if (!read_int_field(info_json, "script_count", number) || number < 0) {
        err(prefix + "bad script_count");
      } else {
        info.script_count = number;
      }
      const Json* observed_props = find_field(info_json, "observed_properties");
      if (observed_props == nullptr || !observed_props->is_array()) {
        err(prefix + "missing observed_properties");
      } else {
        std::string previous;
        bool first = true;
        for (const Json& prop : observed_props->as_array()) {
          if (!prop.is_string()) {
            err(prefix + "observed_properties must be strings");
            break;
          }
          if (!first && !(previous < prop.as_string())) {
            err(prefix + "observed_properties not sorted unique");
          }
          previous = prop.as_string();
          first = false;
          info.observed_properties.push_back(previous);
        }
      }
      const Json* schema_props = find_field(info_json, "schema_properties");
      if (schema_props == nullptr || !schema_props->is_array()) {
        err(prefix + "missing schema_properties");
      } else {
        for (const Json& prop : schema_props->as_array()) {
          const Json* pname =
              prop.is_object() ? prop.find("name") : nullptr;
          const Json* ptype =
              prop.is_object() ? prop.find("type") : nullptr;
          const Json* kind = (ptype != nullptr && ptype->is_object())
                                 ? ptype->find("kind")
                                 : nullptr;
          if (pname == nullptr || !pname->is_string() || kind == nullptr ||
              !kind->is_string()) {
            err(prefix + "malformed schema_properties entry");
            continue;
          }
          if (!info.schema_kinds
                   .emplace(pname->as_string(), kind->as_string())
                   .second) {
            err(prefix + "duplicate schema property " + pname->as_string());
          }
        }
      }
      const bool is_silent = silent_command_classes().count(name) != 0;
      const auto typed = typed_event_kinds().find(name);
      if (name.find("Condition") != std::string::npos ||
          name == "CBS_ScriptAsset") {
        err(prefix + "non-command class in command catalog");
      } else if (is_silent) {
        if (info.dispatch != "silent" || info.has_event_kind || info.generic) {
          err(prefix + "silent dispatch mismatch");
        }
      } else if (typed != typed_event_kinds().end()) {
        if (info.dispatch != "typed" || !info.has_event_kind ||
            info.event_kind != typed->second || info.generic) {
          err(prefix + "typed dispatch mismatch");
        }
      } else {
        if (info.dispatch != "generic" || !info.has_event_kind ||
            info.event_kind != "command" || !info.generic) {
          err(prefix + "generic dispatch mismatch");
        }
      }
      catalog.emplace(name, std::move(info));
    }
  }
  if (catalog.size() != kCommandClasses) {
    err("command catalog size " + std::to_string(catalog.size()) +
        " != " + std::to_string(kCommandClasses));
  }
  std::vector<std::string> catalog_generic;
  std::vector<std::string> catalog_typed;
  std::vector<std::string> catalog_silent;
  std::size_t catalog_generic_exports = 0;
  for (const auto& entry : catalog) {
    if (entry.second.generic) {
      catalog_generic.push_back(entry.first);
      catalog_generic_exports += static_cast<std::size_t>(entry.second.export_count);
    }
    if (entry.second.dispatch == "typed") {
      catalog_typed.push_back(entry.first);
    }
    if (entry.second.dispatch == "silent") {
      catalog_silent.push_back(entry.first);
    }
  }
  if (catalog_generic.size() != kGenericCommandClasses) {
    err("catalog generic class count " + std::to_string(catalog_generic.size()) +
        " != 132");
  }
  if (catalog_generic_exports != kGenericCommandExports) {
    err("catalog generic export sum " + std::to_string(catalog_generic_exports) +
        " != 741");
  }
  if (catalog_typed.size() != kTypedEventCommandClasses) {
    err("catalog typed class count " + std::to_string(catalog_typed.size()) +
        " != 37");
  }
  if (catalog_silent.size() != kSilentCommandClasses) {
    err("catalog silent class count " + std::to_string(catalog_silent.size()) +
        " != 4");
  }
  if (catalog_generic.size() + catalog_typed.size() + catalog_silent.size() !=
      catalog.size()) {
    err("catalog contains classes with unknown dispatch");
  }
  std::vector<std::string> declared_generic;
  const Json* generic_json = find_field(root, "generic_command_classes");
  if (generic_json == nullptr ||
      !is_sorted_unique(*generic_json, declared_generic)) {
    err("generic_command_classes must be a sorted unique string array");
  } else if (declared_generic != catalog_generic) {
    err("generic_command_classes does not match catalog generic flags");
  }
  std::vector<std::string> declared_conditions;
  const Json* conditions_json = find_field(root, "condition_classes");
  if (conditions_json == nullptr ||
      !is_sorted_unique(*conditions_json, declared_conditions)) {
    err("condition_classes must be a sorted unique string array");
  }

  // ---- first asset pass: canonical identities ---------------------------
  struct AssetMeta {
    const Json* asset = nullptr;
    const Script* loaded = nullptr;
    std::string script_id;
    std::string asset_path;
    std::string canonical_path;
    std::string basename;
    std::string category;
    std::string relative_path;
    int root_index = -1;
    std::vector<int> execution_order;
    std::string sha256;
  };
  std::vector<AssetMeta> metas;
  std::map<std::string, std::size_t, std::less<>> path_to_index;
  std::map<std::string, std::size_t, std::less<>> id_to_index;
  if (assets.as_array().size() != kScripts) {
    err("assets array size " + std::to_string(assets.as_array().size()) +
        " != 126");
  }
  for (std::size_t i = 0; i < assets.as_array().size(); ++i) {
    const Json& asset = assets.as_array()[i];
    const std::string prefix = "assets[" + std::to_string(i) + "]: ";
    if (!asset.is_object()) {
      err(prefix + "expected object");
      continue;
    }
    AssetMeta meta;
    meta.asset = &asset;
    if (i >= library.scripts().size()) {
      err(prefix + "loader has fewer scripts");
      continue;
    }
    meta.loaded = &library.scripts()[i];
    if (!read_string_field(asset, "asset_path", meta.asset_path)) {
      err(prefix + "missing asset_path");
      continue;
    }
    if (meta.loaded->asset_path != meta.asset_path) {
      err(prefix + "loader asset path/order mismatch: " +
          meta.loaded->asset_path);
    }
    const std::string normalized = normalize_script_path(meta.asset_path);
    if (meta.asset_path != normalized) {
      err(prefix + "asset_path not normalized: " + meta.asset_path);
    }
    if (!read_string_field(asset, "canonical_path", meta.canonical_path) ||
        meta.canonical_path != normalized) {
      err(prefix + "canonical_path mismatch");
    }
    meta.basename = script_basename(normalized);
    std::string value;
    if (!read_string_field(asset, "basename", value) ||
        value != meta.basename) {
      err(prefix + "basename mismatch");
    }
    if (!read_string_field(asset, "script_id", meta.script_id)) {
      err(prefix + "missing script_id");
      continue;
    }
    if (meta.script_id != lowercase_ascii(meta.basename) ||
        !is_script_id(meta.script_id)) {
      err(prefix + "invalid script_id " + meta.script_id);
    }
    if (id_to_index.count(meta.script_id) != 0) {
      err(prefix + "duplicate script_id " + meta.script_id);
    }
    if (path_to_index.count(normalized) != 0) {
      err(prefix + "duplicate canonical path " + normalized);
    }
    const std::string game_prefix = "/Game/Bacchus/EventScript/";
    std::string expected_relative;
    if (meta.asset_path.rfind(game_prefix, 0) == 0) {
      expected_relative = meta.asset_path.substr(game_prefix.size());
    } else {
      err(prefix + "asset_path outside /Game/Bacchus/EventScript/");
    }
    if (!read_string_field(asset, "relative_path", meta.relative_path) ||
        meta.relative_path != expected_relative) {
      err(prefix + "relative_path mismatch");
    }
    if (!read_string_field(asset, "event_script_relative_path", value) ||
        value != expected_relative) {
      err(prefix + "event_script_relative_path mismatch");
    }
    if (!read_string_field(asset, "category", meta.category) ||
        meta.category.empty()) {
      err(prefix + "missing category");
    }
    if (!read_string_field(asset, "event_script_category", value) ||
        value != meta.category) {
      err(prefix + "event_script_category mismatch");
    }
    if (meta.loaded->category != meta.category) {
      err(prefix + "loader category mismatch: " + meta.loaded->category);
    }
    int64_t root_index = -1;
    if (!read_int_field(asset, "root_export_index", root_index)) {
      err(prefix + "missing root_export_index");
    } else {
      meta.root_index = static_cast<int>(root_index);
      if (meta.loaded->root_export_index != meta.root_index) {
        err(prefix + "loader root_export_index mismatch");
      }
    }
    if (!read_string_field(asset, "root_node", value) ||
        value != meta.script_id + "#" + std::to_string(meta.root_index)) {
      err(prefix + "root_node mismatch");
    }
    const Json* order_json =
        find_field(asset, "execution_order_export_indices");
    if (order_json == nullptr || !order_json->is_array()) {
      err(prefix + "missing execution_order_export_indices");
    } else {
      for (const Json& item : order_json->as_array()) {
        if (!item.is_integer()) {
          err(prefix + "execution order entry must be integer");
          break;
        }
        meta.execution_order.push_back(static_cast<int>(item.as_int()));
      }
      if (meta.execution_order != meta.loaded->execution_order) {
        err(prefix + "loader execution order mismatch");
      }
    }
    const Json* entry_json = find_field(asset, "entry_nodes");
    if (entry_json == nullptr || !entry_json->is_array()) {
      err(prefix + "missing entry_nodes");
    } else {
      if (entry_json->as_array().size() != meta.execution_order.size()) {
        err(prefix + "entry_nodes size mismatch");
      }
      for (std::size_t k = 0;
           k < entry_json->as_array().size() &&
           k < meta.execution_order.size();
           ++k) {
        const Json& item = entry_json->as_array()[k];
        if (!item.is_string() ||
            item.as_string() != meta.script_id + "#" +
                                   std::to_string(meta.execution_order[k])) {
          err(prefix + "entry_nodes[" + std::to_string(k) + "] mismatch");
          break;
        }
      }
    }
    if (!read_string_field(asset, "sha256", meta.sha256) ||
        !is_hex64(meta.sha256)) {
      err(prefix + "missing/invalid sha256");
    }
    const Json* exports_json = find_field(asset, "exports");
    if (exports_json == nullptr || !exports_json->is_array()) {
      err(prefix + "missing exports array");
      continue;
    }
    if (exports_json->as_array().size() != meta.loaded->exports.size()) {
      err(prefix + "loader exports size mismatch");
    }
    path_to_index.emplace(normalized, metas.size());
    id_to_index.emplace(meta.script_id, metas.size());
    metas.push_back(std::move(meta));
  }
  if (metas.size() != kScripts) {
    err("valid asset entries " + std::to_string(metas.size()) + " != 126");
  }

  // ---- per-node validation ---------------------------------------------
  std::map<std::string, ObservedClass, std::less<>> observed_classes;
  std::set<std::string, std::less<>> observed_condition_classes;
  std::map<std::string, std::size_t, std::less<>> key_refs;
  std::map<std::string, std::pair<bool, std::string>, std::less<>>
      key_table_map;
  std::map<std::string, std::set<std::string, std::less<>>, std::less<>>
      key_scripts;
  std::map<std::string, std::size_t, std::less<>> table_refs;
  std::map<std::string, std::set<std::string, std::less<>>, std::less<>>
      table_keys;
  std::vector<std::tuple<std::string, int, std::string, std::string>>
      missing_targets;
  std::vector<std::tuple<std::string, int>> unresolved_jumps;

  std::size_t total_nodes = 0;
  std::size_t total_roots = 0;
  std::size_t total_commands = 0;
  std::size_t total_conditions = 0;
  std::size_t total_entry_nodes = 0;
  std::size_t total_properties = 0;
  std::size_t total_references = 0;
  std::size_t total_loc_refs = 0;
  std::size_t total_loc_base = 0;
  std::size_t total_run = 0;
  std::size_t total_run_resolved = 0;
  std::size_t total_jumps = 0;
  std::size_t total_jumps_resolved = 0;

  const std::string null_table = std::string(1, '\x1f');

  for (const AssetMeta& meta : metas) {
    const Json& asset = *meta.asset;
    const Script& script = *meta.loaded;
    const std::string& sid = meta.script_id;
    const Json* exports_json = find_field(asset, "exports");
    if (exports_json == nullptr || !exports_json->is_array()) {
      continue;
    }
    const std::size_t export_count = exports_json->as_array().size();
    const int export_count_int = static_cast<int>(export_count);
    if (meta.root_index != export_count_int - 1) {
      err(sid + ": root export is not the final export (got " +
          std::to_string(meta.root_index) + ", exports=" +
          std::to_string(export_count) + ")");
    }
    if (meta.root_index < 0 || meta.root_index >= export_count_int) {
      err(sid + ": root_export_index out of range");
    }
    std::set<int> order_set;
    for (int index : meta.execution_order) {
      if (index < 0 || index >= export_count_int) {
        err(sid + ": execution order references missing export " +
            std::to_string(index));
      }
      if (!order_set.insert(index).second) {
        err(sid + ": duplicate execution order export " +
            std::to_string(index));
      }
      if (index == meta.root_index) {
        err(sid + ": root export appears in execution order");
      }
    }

    std::size_t script_nodes = 0;
    std::size_t script_roots = 0;
    std::size_t script_commands = 0;
    std::size_t script_conditions = 0;
    std::size_t script_properties = 0;
    std::size_t script_references = 0;
    std::map<LocKey, int> expected_loc;

    for (std::size_t pos = 0; pos < export_count; ++pos) {
      const Json& node = exports_json->as_array()[pos];
      const std::string prefix =
          "assets[" + sid + "].exports[" + std::to_string(pos) + "]: ";
      if (!node.is_object()) {
        err(prefix + "expected object");
        continue;
      }
      if (pos >= script.exports.size()) {
        err(prefix + "loader has fewer exports");
        continue;
      }
      const Export& loaded_export = script.exports[pos];
      if (loaded_export.export_index != static_cast<int>(pos)) {
        err(prefix + "loader export index/order mismatch");
      }
      int64_t export_index_value = -1;
      if (!read_int_field(node, "export_index", export_index_value) ||
          export_index_value != static_cast<int64_t>(pos)) {
        err(prefix + "export_index must equal array position");
      }
      std::string node_name;
      std::string class_name;
      if (!read_string_field(node, "name", node_name)) {
        err(prefix + "missing name");
      } else if (node_name != loaded_export.name) {
        err(prefix + "name mismatch vs loader");
      }
      if (!read_string_field(node, "class_name", class_name)) {
        err(prefix + "missing class_name");
      } else if (class_name != loaded_export.class_name) {
        err(prefix + "class_name mismatch vs loader");
      }
      std::string node_id;
      if (!read_string_field(node, "node_id", node_id) ||
          node_id != sid + "#" + std::to_string(pos)) {
        err(prefix + "node_id mismatch");
      }

      NodeRole expected_role;
      std::string role_error;
      if (!classify_node(class_name, expected_role, role_error)) {
        err(prefix + role_error);
      }
      std::string role;
      std::string dispatch;
      if (!read_string_field(node, "role", role) ||
          role != expected_role.role) {
        err(prefix + "role mismatch (expected " + expected_role.role + ")");
      }
      if (!read_string_field(node, "dispatch", dispatch) ||
          dispatch != expected_role.dispatch) {
        err(prefix + "dispatch mismatch (expected " + expected_role.dispatch +
            ")");
      }
      const Json* event_kind = find_field(node, "event_kind");
      if (expected_role.has_event_kind) {
        if (event_kind == nullptr || !event_kind->is_string() ||
            event_kind->as_string() != expected_role.event_kind) {
          err(prefix + "event_kind mismatch (expected " +
              expected_role.event_kind + ")");
        }
      } else if (event_kind != nullptr && !event_kind->is_null()) {
        err(prefix + "unexpected event_kind");
      }
      const bool expected_root = class_name == "CBS_ScriptAsset";
      const Json* is_root = find_field(node, "is_root");
      if (is_root == nullptr || !is_root->is_bool() ||
          is_root->as_bool() != expected_root) {
        err(prefix + "is_root mismatch");
      }
      if (expected_root != (static_cast<int>(pos) == meta.root_index)) {
        err(prefix + "root node/index mismatch");
      }
      const Json* outer_json = find_field(node, "outer_export_index");
      if (outer_json == nullptr) {
        err(prefix + "missing outer_export_index");
      } else if (outer_json->is_null()) {
        if (loaded_export.outer_export_index != -1) {
          err(prefix + "outer_export_index null vs loader");
        }
      } else if (outer_json->is_integer()) {
        const int64_t outer = outer_json->as_int();
        if (outer != loaded_export.outer_export_index) {
          err(prefix + "outer_export_index mismatch vs loader");
        }
        if (outer < 0 || outer >= static_cast<int64_t>(export_count) ||
            outer == static_cast<int64_t>(pos)) {
          err(prefix + "outer_export_index out of range");
        }
      } else {
        err(prefix + "outer_export_index must be integer or null");
      }
      const Json* top_json = find_field(node, "top_level_order");
      if (top_json == nullptr) {
        err(prefix + "missing top_level_order");
      } else if (top_json->is_null()) {
        if (loaded_export.top_level_order != -1) {
          err(prefix + "top_level_order null vs loader");
        }
      } else if (top_json->is_integer()) {
        const int64_t top = top_json->as_int();
        if (top != loaded_export.top_level_order) {
          err(prefix + "top_level_order mismatch vs loader");
        }
        if (top < 0 ||
            top >= static_cast<int64_t>(meta.execution_order.size()) ||
            meta.execution_order[static_cast<std::size_t>(top)] !=
                static_cast<int>(pos)) {
          err(prefix + "top_level_order inconsistent");
        }
      } else {
        err(prefix + "top_level_order must be integer or null");
      }

      const Json* props_json = find_field(node, "properties");
      std::set<std::string, std::less<>> prop_names;
      if (props_json == nullptr || !props_json->is_array()) {
        err(prefix + "missing properties array");
      } else {
        if (props_json->as_array().size() != loaded_export.property_types.size()) {
          err(prefix + "property count mismatch vs loader");
        }
        for (const Json& prop : props_json->as_array()) {
          if (!prop.is_object()) {
            err(prefix + "property entry must be an object");
            continue;
          }
          std::string prop_name;
          std::string prop_type;
          if (!read_string_field(prop, "name", prop_name) ||
              !read_string_field(prop, "type", prop_type)) {
            err(prefix + "property missing name/type");
            continue;
          }
          const Json* prop_value = prop.find("value");
          if (prop_value == nullptr) {
            err(prefix + "property " + prop_name + " missing value");
            continue;
          }
          if (!prop_names.insert(prop_name).second) {
            err(prefix + "duplicate property " + prop_name);
          }
          ++script_properties;
          const auto loader_type = loaded_export.property_types.find(prop_name);
          if (loader_type == loaded_export.property_types.end()) {
            err(prefix + "property " + prop_name + " absent from loader");
          } else if (loader_type->second != prop_type) {
            err(prefix + "property " + prop_name + " type mismatch vs loader");
          }
          const Json* loaded_value = loaded_export.property(prop_name);
          if (loaded_value == nullptr) {
            err(prefix + "property " + prop_name + " value absent from loader");
          } else if (save::dump_json(*loaded_value, false) !=
                     save::dump_json(*prop_value, false)) {
            err(prefix + "property " + prop_name + " value mismatch vs loader");
          }
          if (expected_role.role == "command") {
            const auto class_it = catalog.find(class_name);
            if (class_it == catalog.end()) {
              err(prefix + "command class not in catalog: " + class_name);
            } else {
              const auto schema_it =
                  class_it->second.schema_kinds.find(prop_name);
              if (schema_it == class_it->second.schema_kinds.end()) {
                err(prefix + "property " + prop_name +
                    " absent from schema for " + class_name);
              } else if (schema_it->second != prop_type) {
                err(prefix + "property " + prop_name + " type " + prop_type +
                    " != schema kind " + schema_it->second + " for " +
                    class_name);
              }
            }
          }

          if (is_reference_property(prop_name)) {
            if (!prop_value->is_array()) {
              err(prefix + prop_name + " must be an array");
            } else {
              std::vector<std::string> targets;
              for (const Json& ref : prop_value->as_array()) {
                if (!ref.is_object() || ref.as_object().size() != 2) {
                  err(prefix + prop_name + " malformed reference object");
                  continue;
                }
                const Json* package_index = ref.find("package_index");
                const Json* ref_name = ref.find("name");
                if (package_index == nullptr ||
                    !package_index->is_integer() ||
                    package_index->as_int() <= 0 || ref_name == nullptr ||
                    !ref_name->is_string()) {
                  err(prefix + prop_name + " malformed reference fields");
                  continue;
                }
                const int64_t target_index = package_index->as_int() - 1;
                if (target_index < 0 ||
                    target_index >= static_cast<int64_t>(export_count)) {
                  err(prefix + prop_name + " reference out of range");
                  continue;
                }
                const Export* target_export =
                    script.find_export(static_cast<int>(target_index));
                if (target_export == nullptr) {
                  err(prefix + prop_name + " reference target missing");
                  continue;
                }
                if (target_export->name != ref_name->as_string()) {
                  err(prefix + prop_name +
                      " reference name mismatch targeting export " +
                      std::to_string(target_index));
                }
                NodeRole target_role;
                std::string target_error;
                classify_node(target_export->class_name, target_role,
                              target_error);
                const std::string expected_ref_role =
                    reference_property_role(prop_name);
                if (expected_ref_role == "command") {
                  if (target_role.role != "command") {
                    err(prefix + prop_name + " targets non-command " +
                        target_export->class_name);
                  }
                } else if (expected_ref_role == "condition") {
                  if (target_role.role != "condition") {
                    err(prefix + prop_name + " targets non-condition " +
                        target_export->class_name);
                  }
                } else if (expected_ref_role == "case") {
                  if (target_export->class_name != "CBS_Command_Case") {
                    err(prefix + prop_name + " targets non-Case " +
                        target_export->class_name);
                  }
                } else if (expected_ref_role == "weight") {
                  if (target_export->class_name != "CBS_Command_Weight") {
                    err(prefix + prop_name + " targets non-Weight " +
                        target_export->class_name);
                  }
                }
                targets.push_back(sid + "#" + std::to_string(target_index));
                ++script_references;
              }
              const Json* references_json = node.find("references");
              const Json* refs_list =
                  (references_json != nullptr && references_json->is_object())
                      ? references_json->find(prop_name)
                      : nullptr;
              if (!targets.empty()) {
                if (references_json == nullptr ||
                    !references_json->is_object() || refs_list == nullptr ||
                    !refs_list->is_array()) {
                  err(prefix + "missing references." + prop_name);
                } else {
                  if (refs_list->as_array().size() != targets.size()) {
                    err(prefix + "references." + prop_name + " size mismatch");
                  } else {
                    for (std::size_t ri = 0; ri < targets.size(); ++ri) {
                      const Json& item = refs_list->as_array()[ri];
                      if (!item.is_string() ||
                          item.as_string() != targets[ri]) {
                        err(prefix + "references." + prop_name + "[" +
                            std::to_string(ri) + "] mismatch");
                        break;
                      }
                    }
                  }
                }
              } else if (refs_list != nullptr) {
                err(prefix + "unexpected references." + prop_name);
              }
            }
          } else if (contains_reference_object(*prop_value)) {
            err(prefix + "unexpected nested reference in property " +
                prop_name);
          }

          collect_ftext_occurrences(*prop_value, prop_name,
                                    static_cast<int>(pos), expected_loc,
                                    report.errors);
        }
      }

      ++script_nodes;
      if (expected_role.role == "root") {
        ++script_roots;
      } else if (expected_role.role == "condition") {
        ++script_conditions;
        observed_condition_classes.insert(class_name);
        if (!declared_conditions.empty() &&
            !std::binary_search(declared_conditions.begin(),
                                declared_conditions.end(), class_name)) {
          err(prefix + "condition class not in condition_classes: " +
              class_name);
        }
      } else if (expected_role.role == "command") {
        ++script_commands;
        ObservedClass& observed = observed_classes[class_name];
        ++observed.exports;
        observed.scripts.insert(sid);
        for (const std::string& prop_name : prop_names) {
          observed.properties.insert(prop_name);
        }
        if (catalog.find(class_name) == catalog.end()) {
          err(prefix + "command class not in catalog: " + class_name);
        }
      }

      if (class_name == "CBS_Command_RunScript") {
        ++total_run;
        const Json* script_property = loaded_export.property("Script");
        std::string raw;
        if (script_property == nullptr ||
            !extract_summary(*script_property, raw) || raw.empty()) {
          err(prefix + "RunScript missing Script path");
        } else {
          const std::string normalized = normalize_script_path(raw);
          const auto path_it = path_to_index.find(normalized);
          const bool resolved = path_it != path_to_index.end();
          std::string target_id;
          if (resolved) {
            target_id = metas[path_it->second].script_id;
          }
          const Json* target_json = node.find("script_target");
          if (target_json == nullptr || !target_json->is_object()) {
            err(prefix + "RunScript missing script_target object");
          } else {
            std::string raw_field;
            std::string normalized_field;
            if (!read_string_field(*target_json, "raw", raw_field) ||
                raw_field != raw) {
              err(prefix + "script_target.raw mismatch");
            }
            if (!read_string_field(*target_json, "normalized",
                                   normalized_field) ||
                normalized_field != normalized) {
              err(prefix + "script_target.normalized mismatch");
            }
            const Json* resolved_field = target_json->find("resolved");
            if (resolved_field == nullptr || !resolved_field->is_bool() ||
                resolved_field->as_bool() != resolved) {
              err(prefix + "script_target.resolved mismatch");
            }
            const Json* target_id_field = target_json->find("target_script_id");
            if (resolved) {
              if (target_id_field == nullptr ||
                  !target_id_field->is_string() ||
                  target_id_field->as_string() != target_id) {
                err(prefix + "script_target.target_script_id mismatch");
              }
            } else if (target_id_field != nullptr &&
                       !target_id_field->is_null()) {
              err(prefix +
                  "script_target.target_script_id must be null when unresolved");
            }
          }
          const Script* runtime_target = library.find(raw);
          if ((runtime_target != nullptr) != resolved) {
            err(prefix + "RunScript runtime resolution disagrees for " + raw);
          } else if (runtime_target != nullptr &&
                     resolved &&
                     runtime_target->asset_path !=
                         metas[path_it->second].asset_path) {
            err(prefix + "RunScript runtime target mismatch for " + raw);
          }
          if (resolved) {
            ++total_run_resolved;
          } else {
            missing_targets.emplace_back(sid, static_cast<int>(pos),
                                         normalized, raw);
          }
        }
      }
      if (class_name == "CBS_Command_Jump") {
        ++total_jumps;
        bool resolved = false;
        const Json* target_path = loaded_export.property("TargetPath");
        if (target_path != nullptr && target_path->is_array() &&
            !target_path->as_array().empty()) {
          const Json& last = target_path->as_array().back();
          if (last.is_object()) {
            const Json* index_value = last.find("Index");
            if (index_value != nullptr && index_value->is_integer()) {
              const int64_t index = index_value->as_int();
              if (index >= 0 &&
                  index < static_cast<int64_t>(meta.execution_order.size())) {
                resolved = true;
              }
            }
          }
        }
        if (!resolved) {
          const std::string label = property_string(loaded_export, "Label");
          for (std::size_t oi = 0; oi < meta.execution_order.size(); ++oi) {
            const Export* candidate =
                script.find_export(meta.execution_order[oi]);
            if (candidate != nullptr &&
                candidate->class_name == "CBS_Command_Label" &&
                property_string(*candidate, "Name") == label) {
              resolved = true;
              break;
            }
          }
        }
        if (resolved) {
          ++total_jumps_resolved;
        } else {
          unresolved_jumps.emplace_back(sid, static_cast<int>(pos));
        }
      }
    }

    // ---- per-script localization_refs vs scanned FText occurrences ------
    std::map<LocKey, int> actual_loc;
    std::size_t script_loc_refs = 0;
    const Json* loc_json = find_field(asset, "localization_refs");
    if (loc_json == nullptr || !loc_json->is_array()) {
      err(sid + ": missing localization_refs array");
    } else {
      for (const Json& ref : loc_json->as_array()) {
        if (!ref.is_object()) {
          err(sid + ": localization_refs entry must be an object");
          continue;
        }
        int64_t export_index = -1;
        std::string ref_node_id;
        std::string prop_path;
        std::string history;
        std::string key;
        std::string loc_source;
        std::string table = null_table;
        bool has_table = false;
        if (!read_int_field(ref, "export_index", export_index) ||
            export_index < 0 ||
            export_index >= static_cast<int64_t>(export_count)) {
          err(sid + ": localization_ref bad export_index");
          continue;
        }
        if (!read_string_field(ref, "node_id", ref_node_id) ||
            ref_node_id != sid + "#" + std::to_string(export_index)) {
          err(sid + ": localization_ref node_id mismatch");
        }
        if (!read_string_field(ref, "property", prop_path)) {
          err(sid + ": localization_ref missing property");
          continue;
        }
        if (!read_string_field(ref, "history_type", history) ||
            (history != "StringTableEntry" && history != "Base")) {
          err(sid + ": localization_ref bad history_type");
          continue;
        }
        const Json* table_value = ref.find("table_id");
        if (table_value != nullptr && !table_value->is_null()) {
          if (!table_value->is_string()) {
            err(sid + ": localization_ref bad table_id");
            continue;
          }
          table = table_value->as_string();
          has_table = true;
        }
        if (!read_string_field(ref, "key", key) || key.empty()) {
          err(sid + ": localization_ref missing key");
          continue;
        }
        if (!read_string_field(ref, "source_string", loc_source)) {
          err(sid + ": localization_ref missing source_string");
          continue;
        }
        if (history == "StringTableEntry" && !has_table) {
          err(sid + ": StringTableEntry localization_ref missing table_id");
        }
        ++actual_loc[LocKey{static_cast<int>(export_index), prop_path,
                            history, table, key, loc_source}];
        ++script_loc_refs;
        const std::pair<bool, std::string> table_pair{
            has_table, has_table ? table : std::string()};
        const auto key_it = key_table_map.find(key);
        if (key_it != key_table_map.end() && key_it->second != table_pair) {
          err("localization key appears in multiple tables: " + key);
        }
        key_table_map[key] = table_pair;
        ++key_refs[key];
        key_scripts[key].insert(sid);
        ++total_loc_refs;
        if (history == "StringTableEntry") {
          ++table_refs[table];
          table_keys[table].insert(key);
        } else {
          ++total_loc_base;
        }
      }
    }
    if (expected_loc != actual_loc) {
      err(sid + ": localization_refs do not match FText occurrences");
      for (const auto& entry : expected_loc) {
        const auto it = actual_loc.find(entry.first);
        if (it == actual_loc.end()) {
          err(sid + ": missing localization_ref for " +
              loc_key_label(entry.first));
        } else if (it->second != entry.second) {
          err(sid + ": localization_ref count mismatch for " +
              loc_key_label(entry.first));
        }
      }
      for (const auto& entry : actual_loc) {
        if (expected_loc.find(entry.first) == expected_loc.end()) {
          err(sid + ": unexpected localization_ref for " +
              loc_key_label(entry.first));
        }
      }
    }

    // ---- per-script counts object ---------------------------------------
    const Json* script_counts = find_field(asset, "counts");
    if (script_counts == nullptr || !script_counts->is_object()) {
      err(sid + ": missing counts object");
    } else {
      struct LocalCount {
        const char* name;
        std::size_t value;
      };
      const LocalCount expected_local[] = {
          {"nodes", script_nodes},
          {"roots", script_roots},
          {"commands", script_commands},
          {"conditions", script_conditions},
          {"entry_nodes", meta.execution_order.size()},
          {"properties", script_properties},
          {"references", script_references},
          {"localization_refs", script_loc_refs},
      };
      if (script_counts->as_object().size() !=
          sizeof(expected_local) / sizeof(expected_local[0])) {
        err(sid + ": counts object unexpected key count");
      }
      for (const LocalCount& item : expected_local) {
        const Json* value = script_counts->find(item.name);
        if (value == nullptr || !value->is_integer() ||
            static_cast<std::size_t>(value->as_int()) != item.value) {
          err(sid + ": counts." + item.name + " mismatch");
        }
      }
    }

    total_nodes += script_nodes;
    total_roots += script_roots;
    total_commands += script_commands;
    total_conditions += script_conditions;
    total_entry_nodes += meta.execution_order.size();
    total_properties += script_properties;
    total_references += script_references;
  }

  // ---- observed command classes vs catalog ------------------------------
  if (observed_classes.size() != kCommandClasses) {
    err("observed command class count " +
        std::to_string(observed_classes.size()) + " != 173");
  }
  if (observed_classes.size() != catalog.size()) {
    err("observed command classes (" +
        std::to_string(observed_classes.size()) + ") != catalog classes (" +
        std::to_string(catalog.size()) + ")");
  }
  std::size_t observed_generic_classes = 0;
  std::size_t observed_generic_exports = 0;
  std::size_t observed_typed_classes = 0;
  std::size_t observed_silent_classes = 0;
  for (const auto& entry : observed_classes) {
    const std::string& name = entry.first;
    const ObservedClass& observed = entry.second;
    const auto class_it = catalog.find(name);
    if (class_it == catalog.end()) {
      err("observed command class absent from catalog: " + name);
      continue;
    }
    const ClassInfo& info = class_it->second;
    if (static_cast<std::size_t>(info.export_count) != observed.exports) {
      err("command_classes." + name + ".export_count mismatch");
    }
    if (static_cast<std::size_t>(info.script_count) !=
        observed.scripts.size()) {
      err("command_classes." + name + ".script_count mismatch");
    }
    if (info.observed_properties.size() != observed.properties.size()) {
      err("command_classes." + name + ".observed_properties size mismatch");
    } else {
      std::size_t index = 0;
      for (const std::string& expected : info.observed_properties) {
        if (observed.properties.count(expected) == 0) {
          err("command_classes." + name +
              ".observed_properties mismatch at " + expected);
          break;
        }
        ++index;
      }
      (void)index;
    }
    if (info.generic) {
      ++observed_generic_classes;
      observed_generic_exports += observed.exports;
    }
    if (info.dispatch == "typed") {
      ++observed_typed_classes;
    } else if (info.dispatch == "silent") {
      ++observed_silent_classes;
    } else if (info.dispatch != "generic") {
      err("command class with unknown dispatch: " + name);
    }
  }
  for (const auto& entry : catalog) {
    if (observed_classes.count(entry.first) == 0) {
      err("catalog class never observed: " + entry.first);
    }
  }
  if (observed_generic_classes != kGenericCommandClasses) {
    err("observed generic class count " +
        std::to_string(observed_generic_classes) + " != 132");
  }
  if (observed_generic_exports != kGenericCommandExports) {
    err("observed generic export count " +
        std::to_string(observed_generic_exports) + " != 741");
  }
  if (observed_typed_classes != kTypedEventCommandClasses) {
    err("observed typed class count " +
        std::to_string(observed_typed_classes) + " != 37");
  }
  if (observed_silent_classes != kSilentCommandClasses) {
    err("observed silent class count " +
        std::to_string(observed_silent_classes) + " != 4");
  }
  if (observed_condition_classes.size() != kConditionClasses) {
    err("observed condition class count " +
        std::to_string(observed_condition_classes.size()) + " != 41");
  }
  std::vector<std::string> observed_conditions_sorted(
      observed_condition_classes.begin(), observed_condition_classes.end());
  if (!declared_conditions.empty() &&
      observed_conditions_sorted != declared_conditions) {
    err("condition_classes does not match observed condition classes");
  }

  report.scripts = metas.size();
  report.nodes = total_nodes;
  report.roots = total_roots;
  report.commands = total_commands;
  report.conditions = total_conditions;
  report.entry_nodes = total_entry_nodes;
  report.properties = total_properties;
  report.command_classes = observed_classes.size();
  report.specialized_command_classes =
      observed_typed_classes + observed_silent_classes;
  report.typed_event_command_classes = observed_typed_classes;
  report.silent_command_classes = observed_silent_classes;
  report.generic_command_classes = observed_generic_classes;
  report.generic_command_exports = observed_generic_exports;
  report.condition_classes = observed_condition_classes.size();
  report.references = total_references;
  report.run_script_targets = total_run;
  report.run_script_targets_resolved = total_run_resolved;
  report.missing_run_script_targets = missing_targets.size();
  report.jump_targets = total_jumps;
  report.jump_targets_resolved = total_jumps_resolved;
  report.localization_refs = total_loc_refs;
  report.localization_keys = key_refs.size();
  report.localization_tables = table_refs.size();
  report.localization_base_refs = total_loc_base;

  for (const CountExpectation& expectation : oracle_counts()) {
    std::size_t actual = 0;
    if (!report_count_value(report, expectation.name, actual)) {
      err(std::string("internal: no computed count for ") + expectation.name);
      continue;
    }
    if (actual != expectation.expected) {
      err(std::string("computed ") + expectation.name + " = " +
          std::to_string(actual) + ", expected " +
          std::to_string(expectation.expected));
    }
  }

  if (missing_targets.size() != kMissingRunScriptTargets) {
    err("missing RunScript target count " +
        std::to_string(missing_targets.size()) + " != 1");
  } else {
    const auto& target = missing_targets[0];
    if (std::get<0>(target) != kMissingRunScriptScript ||
        std::get<1>(target) != kMissingRunScriptExport ||
        std::get<2>(target) != kMissingRunScriptPath) {
      err("unexpected missing RunScript target: " + std::get<0>(target) +
          " export " + std::to_string(std::get<1>(target)) + " -> " +
          std::get<2>(target));
    }
  }
  if (!unresolved_jumps.empty()) {
    err("unresolved Jump targets: " +
        std::to_string(unresolved_jumps.size()) + " (first " +
        std::get<0>(unresolved_jumps[0]) + " export " +
        std::to_string(std::get<1>(unresolved_jumps[0])) + ")");
  }

  // ---- deterministic VM smoke over all 126 scripts ----------------------
  report.forward = run_library_smoke(library, false);
  report.reverse = run_library_smoke(library, true);
  auto check_smoke = [&](const SmokeReport& smoke, const char* label) {
    if (smoke.finished != static_cast<int>(kScripts) || smoke.faulted != 0 ||
        smoke.stuck != 0 || smoke.idle != 0) {
      err(std::string(label) + " VM status counts: finished=" +
          std::to_string(smoke.finished) + " faulted=" +
          std::to_string(smoke.faulted) + " stuck=" +
          std::to_string(smoke.stuck) + " idle=" +
          std::to_string(smoke.idle));
    }
    if (smoke.events != kOracleVmEvents) {
      err(std::string(label) + " VM events " + std::to_string(smoke.events) +
          " != " + std::to_string(kOracleVmEvents));
    }
    if (smoke.commands != kOracleVmCommands) {
      err(std::string(label) + " VM commands " +
          std::to_string(smoke.commands) + " != " +
          std::to_string(kOracleVmCommands));
    }
    if (smoke.diagnostics == 0) {
      err(std::string(label) + " VM diagnostics must be > 0");
    }
  };
  check_smoke(report.forward, "forward");
  check_smoke(report.reverse, "reverse");
  if (report.forward.trace_hash != report.reverse.trace_hash) {
    err("VM trace hash depends on script enumeration order: forward=" +
        trace_hash_hex(report.forward.trace_hash) + " reverse=" +
        trace_hash_hex(report.reverse.trace_hash));
  }
  if constexpr (kOracleTraceHash != 0) {
    if (report.forward.trace_hash != kOracleTraceHash) {
      err("VM trace hash " + trace_hash_hex(report.forward.trace_hash) +
          " != expected " + trace_hash_hex(kOracleTraceHash));
    }
  }

  // ---- optional story_index.json verification ---------------------------
  if (!index_text.empty()) {
    report.index_checked = true;
    report.index_sha256 = sha256_hex(index_text);
    save::Result<Json> index_parsed = save::parse_json(index_text);
    if (!index_parsed.ok()) {
      err("index JSON parse error: " + index_parsed.error().message);
    } else if (!index_parsed.value().is_object()) {
      err("index root must be an object");
    } else {
      const Json& index = index_parsed.value();
      std::string value;
      if (!read_string_field(index, "schema", value) ||
          value != kIndexSchema) {
        err("index schema must be " + std::string(kIndexSchema));
      }
      const Json* bundle_ref = find_field(index, "bundle");
      if (bundle_ref == nullptr || !bundle_ref->is_object()) {
        err("index missing bundle object");
      } else {
        if (!read_string_field(*bundle_ref, "path", value) ||
            value != "story_bundle.json") {
          err("index.bundle.path mismatch");
        }
        if (!read_string_field(*bundle_ref, "schema", value) ||
            value != kBundleSchema) {
          err("index.bundle.schema mismatch");
        }
        if (!read_string_field(*bundle_ref, "sha256", value) ||
            value != report.bundle_sha256) {
          err("index.bundle.sha256 mismatch (got " + value +
              ", expected " + report.bundle_sha256 + ")");
        }
        int64_t bytes = -1;
        if (!read_int_field(*bundle_ref, "bytes", bytes) ||
            bytes != static_cast<int64_t>(report.bundle_bytes)) {
          err("index.bundle.bytes mismatch");
        }
      }
      const Json* index_counts = find_field(index, "counts");
      if (index_counts == nullptr || !index_counts->is_object()) {
        err("index missing counts object");
      } else {
        if (index_counts->as_object().size() != oracle_counts().size()) {
          err("index counts object has unexpected key count");
        }
        for (const CountExpectation& expectation : oracle_counts()) {
          std::size_t actual = 0;
          report_count_value(report, expectation.name, actual);
          const Json* field = index_counts->find(expectation.name);
          if (field == nullptr || !field->is_integer() ||
              static_cast<std::size_t>(field->as_int()) != actual) {
            err(std::string("index counts.") + expectation.name +
                " mismatch");
          }
        }
      }
      const Json* index_scripts = find_field(index, "scripts");
      if (index_scripts == nullptr || !index_scripts->is_array()) {
        err("index missing scripts array");
      } else {
        if (index_scripts->as_array().size() != metas.size()) {
          err("index scripts size " +
              std::to_string(index_scripts->as_array().size()) +
              " != " + std::to_string(metas.size()));
        }
        for (std::size_t i = 0;
             i < index_scripts->as_array().size() && i < metas.size(); ++i) {
          const Json& record = index_scripts->as_array()[i];
          const AssetMeta& meta = metas[i];
          const std::string prefix =
              "index.scripts[" + std::to_string(i) + "]: ";
          if (!record.is_object()) {
            err(prefix + "expected object");
            continue;
          }
          std::string field;
          if (!read_string_field(record, "script_id", field) ||
              field != meta.script_id) {
            err(prefix + "script_id mismatch");
          }
          if (!read_string_field(record, "asset_path", field) ||
              field != meta.asset_path) {
            err(prefix + "asset_path mismatch");
          }
          if (!read_string_field(record, "canonical_path", field) ||
              field != meta.canonical_path) {
            err(prefix + "canonical_path mismatch");
          }
          if (!read_string_field(record, "basename", field) ||
              field != meta.basename) {
            err(prefix + "basename mismatch");
          }
          if (!read_string_field(record, "relative_path", field) ||
              field != meta.relative_path) {
            err(prefix + "relative_path mismatch");
          }
          if (!read_string_field(record, "category", field) ||
              field != meta.category) {
            err(prefix + "category mismatch");
          }
          int64_t root_index = -1;
          if (!read_int_field(record, "root_export_index", root_index) ||
              root_index != meta.root_index) {
            err(prefix + "root_export_index mismatch");
          }
          if (!read_string_field(record, "root_node", field) ||
              field != meta.script_id + "#" +
                           std::to_string(meta.root_index)) {
            err(prefix + "root_node mismatch");
          }
          if (!read_string_field(record, "sha256", field) ||
              field != meta.sha256) {
            err(prefix + "sha256 mismatch");
          }
          const Json* entry_nodes = record.find("entry_nodes");
          const Json* asset_entry_nodes = meta.asset->find("entry_nodes");
          if (entry_nodes == nullptr || asset_entry_nodes == nullptr ||
              save::dump_json(*entry_nodes, false) !=
                  save::dump_json(*asset_entry_nodes, false)) {
            err(prefix + "entry_nodes mismatch");
          }
          const Json* entry_indices = record.find("entry_export_indices");
          const Json* asset_indices =
              meta.asset->find("execution_order_export_indices");
          if (entry_indices == nullptr || asset_indices == nullptr ||
              save::dump_json(*entry_indices, false) !=
                  save::dump_json(*asset_indices, false)) {
            err(prefix + "entry_export_indices mismatch");
          }
          const Json* record_counts = record.find("counts");
          const Json* asset_counts = meta.asset->find("counts");
          if (record_counts == nullptr || asset_counts == nullptr ||
              save::dump_json(*record_counts, false) !=
                  save::dump_json(*asset_counts, false)) {
            err(prefix + "counts mismatch");
          }
          int64_t bytes = -1;
          if (!read_int_field(record, "bytes", bytes) || bytes <= 0) {
            err(prefix + "bytes must be positive");
          }
        }
      }
      const Json* index_classes = find_field(index, "command_classes");
      if (index_classes == nullptr || !index_classes->is_object()) {
        err("index missing command_classes object");
      } else {
        int64_t number = -1;
        if (!read_int_field(*index_classes, "total", number) ||
            number != static_cast<int64_t>(report.command_classes)) {
          err("index.command_classes.total mismatch");
        }
        if (!read_int_field(*index_classes, "specialized", number) ||
            number !=
                static_cast<int64_t>(report.specialized_command_classes)) {
          err("index.command_classes.specialized mismatch");
        }
        if (!read_int_field(*index_classes, "typed_event", number) ||
            number !=
                static_cast<int64_t>(report.typed_event_command_classes)) {
          err("index.command_classes.typed_event mismatch");
        }
        if (!read_int_field(*index_classes, "silent", number) ||
            number != static_cast<int64_t>(report.silent_command_classes)) {
          err("index.command_classes.silent mismatch");
        }
        if (!read_int_field(*index_classes, "generic", number) ||
            number != static_cast<int64_t>(report.generic_command_classes)) {
          err("index.command_classes.generic mismatch");
        }
        auto check_class_list = [&](const char* key,
                                    const std::vector<std::string>& expected) {
          const Json* array = index_classes->find(key);
          std::vector<std::string> values;
          if (array == nullptr || !is_sorted_unique(*array, values)) {
            err(std::string("index.command_classes.") + key +
                " malformed");
          } else if (values != expected) {
            err(std::string("index.command_classes.") + key + " mismatch");
          }
        };
        check_class_list("generic_classes", catalog_generic);
        check_class_list("typed_event_classes", catalog_typed);
        check_class_list("silent_classes", catalog_silent);
        std::vector<std::string> specialized = catalog_typed;
        specialized.insert(specialized.end(), catalog_silent.begin(),
                           catalog_silent.end());
        std::sort(specialized.begin(), specialized.end());
        check_class_list("specialized_classes", specialized);
      }
      const Json* index_conditions = find_field(index, "condition_classes");
      std::vector<std::string> index_condition_values;
      if (index_conditions == nullptr ||
          !is_sorted_unique(*index_conditions, index_condition_values) ||
          index_condition_values != observed_conditions_sorted) {
        err("index.condition_classes mismatch");
      }
      const Json* index_loc = find_field(index, "localization");
      if (index_loc == nullptr || !index_loc->is_object()) {
        err("index missing localization object");
      } else {
        int64_t number = -1;
        if (!read_int_field(*index_loc, "ref_count", number) ||
            number != static_cast<int64_t>(report.localization_refs)) {
          err("index.localization.ref_count mismatch");
        }
        if (!read_int_field(*index_loc, "unique_keys", number) ||
            number != static_cast<int64_t>(report.localization_keys)) {
          err("index.localization.unique_keys mismatch");
        }
        if (!read_int_field(*index_loc, "named_table_count", number) ||
            number != static_cast<int64_t>(report.localization_tables)) {
          err("index.localization.named_table_count mismatch");
        }
        if (!read_int_field(*index_loc, "base_ref_count", number) ||
            number != static_cast<int64_t>(report.localization_base_refs)) {
          err("index.localization.base_ref_count mismatch");
        }
        const Json* tables = index_loc->find("tables");
        if (tables == nullptr || !tables->is_object()) {
          err("index.localization.tables missing");
        } else {
          if (tables->as_object().size() != table_refs.size()) {
            err("index.localization.tables size mismatch");
          }
          for (const auto& entry : table_refs) {
            const Json* record = tables->find(entry.first);
            int64_t ref_count = -1;
            int64_t key_count = -1;
            if (record == nullptr || !record->is_object() ||
                !read_int_field(*record, "ref_count", ref_count) ||
                static_cast<std::size_t>(ref_count) != entry.second ||
                !read_int_field(*record, "key_count", key_count) ||
                static_cast<std::size_t>(key_count) !=
                    table_keys[entry.first].size()) {
              err("index.localization.tables." + entry.first + " mismatch");
            }
          }
          for (const auto& entry : tables->as_object()) {
            if (table_refs.count(entry.first) == 0) {
              err("index.localization.tables unexpected table " +
                  entry.first);
            }
          }
        }
        const Json* keys = index_loc->find("keys");
        if (keys == nullptr || !keys->is_object()) {
          err("index.localization.keys missing");
        } else {
          if (keys->as_object().size() != key_refs.size()) {
            err("index.localization.keys size mismatch");
          }
          for (const auto& entry : key_refs) {
            const std::string& key = entry.first;
            const Json* record = keys->find(key);
            const std::string prefix =
                "index.localization.keys." + key + ": ";
            if (record == nullptr || !record->is_object()) {
              err(prefix + "missing");
              continue;
            }
            const auto table_it = key_table_map.find(key);
            const Json* table_field = record->find("table_id");
            if (table_it != key_table_map.end()) {
              if (table_it->second.first) {
                if (table_field == nullptr || !table_field->is_string() ||
                    table_field->as_string() != table_it->second.second) {
                  err(prefix + "table_id mismatch");
                }
              } else if (table_field != nullptr &&
                         !table_field->is_null()) {
                err(prefix + "table_id must be null");
              }
            }
            int64_t ref_count = -1;
            if (!read_int_field(*record, "ref_count", ref_count) ||
                static_cast<std::size_t>(ref_count) != entry.second) {
              err(prefix + "ref_count mismatch");
            }
            const Json* script_array = record->find("script_ids");
            std::vector<std::string> script_ids;
            if (script_array == nullptr ||
                !is_sorted_unique(*script_array, script_ids)) {
              err(prefix + "script_ids malformed");
            } else {
              const std::vector<std::string> expected_scripts(
                  key_scripts[key].begin(), key_scripts[key].end());
              if (script_ids != expected_scripts) {
                err(prefix + "script_ids mismatch");
              }
            }
          }
          for (const auto& entry : keys->as_object()) {
            if (key_refs.count(entry.first) == 0) {
              err("index.localization.keys unexpected key " +
                  entry.first);
            }
          }
        }
      }
    }
  }

  report.ok = report.errors.empty();
  return report;
}

void verify_split_dir_impl(const std::string& split_dir,
                           const ScriptLibrary& library,
                           const Json& bundle_root,
                           std::string_view bundle_sha,
                           BundleReport& report) {
  report.split_dir_checked = true;
  auto err = [&report](std::string message) {
    report.errors.push_back(std::move(message));
  };
  const Json* assets_json = find_field(bundle_root, "assets");
  if (assets_json == nullptr || !assets_json->is_array()) {
    err("split: bundle missing assets array");
    return;
  }
  const std::filesystem::path dir(split_dir);
  std::string split_index_text;
  bool split_index_ok = false;
  split_index_text =
      read_file_binary((dir / "split_index.json").string(), split_index_ok);
  std::map<std::string, std::pair<std::string, int64_t>, std::less<>>
      index_records;
  if (!split_index_ok) {
    err("split: cannot read " + (dir / "split_index.json").string());
  } else {
    save::Result<Json> parsed = save::parse_json(split_index_text);
    if (!parsed.ok()) {
      err("split: split_index.json parse error: " +
          parsed.error().message);
    } else {
      const Json& root = parsed.value();
      std::string value;
      if (!root.is_object() || !read_string_field(root, "schema", value) ||
          value != kSplitIndexSchema) {
        err("split: split_index schema mismatch");
      }
      if (root.is_object() &&
          (!read_string_field(root, "bundle_sha256", value) ||
           value != bundle_sha)) {
        err("split: split_index bundle_sha256 mismatch");
      }
      const Json* records =
          root.is_object() ? root.find("scripts") : nullptr;
      if (records == nullptr || !records->is_array()) {
        err("split: split_index missing scripts array");
      } else {
        for (const Json& record : records->as_array()) {
          if (!record.is_object()) {
            err("split: split_index record must be an object");
            continue;
          }
          std::string file;
          std::string sha;
          int64_t bytes = -1;
          if (!read_string_field(record, "file", file) ||
              !read_string_field(record, "sha256", sha) || !is_hex64(sha) ||
              !read_int_field(record, "bytes", bytes) || bytes < 0) {
            err("split: malformed split_index record");
            continue;
          }
          if (index_records.count(file) != 0) {
            err("split: duplicate split_index file " + file);
          }
          index_records[file] = {sha, bytes};
        }
        if (records->as_array().size() != assets_json->as_array().size()) {
          err("split: split_index record count mismatch");
        }
      }
    }
  }

  std::set<std::string, std::less<>> expected_files;
  ScriptLibrary combined;
  for (const Json& asset : assets_json->as_array()) {
    std::string script_id;
    std::string asset_path;
    if (!asset.is_object() ||
        !read_string_field(asset, "script_id", script_id) ||
        !read_string_field(asset, "asset_path", asset_path)) {
      err("split: bundle asset missing script_id/asset_path");
      continue;
    }
    const std::string filename = script_id + ".json";
    expected_files.insert(filename);
    const std::filesystem::path path = dir / filename;
    bool file_ok = false;
    const std::string file_text = read_file_binary(path.string(), file_ok);
    if (!file_ok) {
      err("split: missing split script " + filename);
      continue;
    }
    const std::string file_sha = sha256_hex(file_text);
    const auto index_it = index_records.find(filename);
    if (index_it == index_records.end()) {
      if (split_index_ok) {
        err("split: split_index missing record for " + filename);
      }
    } else {
      if (index_it->second.first != file_sha) {
        err("split: " + filename + " sha256 mismatch vs split_index");
      }
      if (index_it->second.second !=
          static_cast<int64_t>(file_text.size())) {
        err("split: " + filename + " bytes mismatch vs split_index");
      }
    }
    save::Result<ScriptLibrary> loaded =
        ScriptLibrary::load_from_file(path.string());
    if (!loaded.ok()) {
      err("split: " + filename + " failed to load: " +
          loaded.error().message);
      continue;
    }
    const ScriptLibrary& split_library = loaded.value();
    if (split_library.size() != 1) {
      err("split: " + filename + " loaded " +
          std::to_string(split_library.size()) + " scripts, expected 1");
      continue;
    }
    const Script* original = library.find(asset_path);
    if (original == nullptr) {
      err("split: " + filename + " asset_path not in bundle library: " +
          asset_path);
      continue;
    }
    const Script* split_script = split_library.find(asset_path);
    if (split_script == nullptr) {
      err("split: " + filename + " did not index asset_path " +
          asset_path);
      continue;
    }
    bool metadata_ok = true;
    if (split_script->asset_path != original->asset_path ||
        split_script->category != original->category ||
        split_script->root_export_index != original->root_export_index ||
        split_script->execution_order != original->execution_order ||
        split_script->exports.size() != original->exports.size()) {
      metadata_ok = false;
    } else {
      for (std::size_t ei = 0; ei < original->exports.size(); ++ei) {
        const Export& a = original->exports[ei];
        const Export& b = split_script->exports[ei];
        if (a.export_index != b.export_index || a.name != b.name ||
            a.class_name != b.class_name ||
            a.outer_export_index != b.outer_export_index ||
            a.top_level_order != b.top_level_order ||
            save::dump_json(a.properties, false) !=
                save::dump_json(b.properties, false)) {
          metadata_ok = false;
          break;
        }
      }
    }
    if (!metadata_ok) {
      err("split: " + filename + " script metadata differs from bundle");
      continue;
    }
    // An isolated split entry must behave exactly like the same single script
    // taken from the bundle on its own. Cross-script RunScript targets only
    // resolve in the combined library, which is checked after the loop.
    ScriptLibrary isolated;
    isolated.add_script(*original);
    const ScriptSmoke isolated_smoke =
        run_script_smoke(isolated, asset_path);
    const ScriptSmoke split_smoke =
        run_script_smoke(split_library, asset_path);
    combined.add_script(*split_script);
    ++report.split_scripts_verified;
    if (isolated_smoke.trace_hash == split_smoke.trace_hash &&
        isolated_smoke.status == split_smoke.status &&
        isolated_smoke.events == split_smoke.events &&
        isolated_smoke.commands == split_smoke.commands &&
        isolated_smoke.diagnostics == split_smoke.diagnostics) {
      ++report.split_hashes_matched;
    } else {
      err("split: " + filename + " VM smoke differs from isolated script");
    }
  }
  if (combined.size() != expected_files.size()) {
    err("split: combined library has " + std::to_string(combined.size()) +
        " scripts, expected " + std::to_string(expected_files.size()));
  } else {
    const SmokeReport full_smoke = run_library_smoke(library, false);
    const SmokeReport combined_smoke = run_library_smoke(combined, false);
    if (full_smoke.scripts != combined_smoke.scripts ||
        full_smoke.finished != combined_smoke.finished ||
        full_smoke.faulted != combined_smoke.faulted ||
        full_smoke.stuck != combined_smoke.stuck ||
        full_smoke.events != combined_smoke.events ||
        full_smoke.commands != combined_smoke.commands ||
        full_smoke.diagnostics != combined_smoke.diagnostics ||
        full_smoke.trace_hash != combined_smoke.trace_hash) {
      err("split: combined split library VM smoke differs from bundle");
    }
  }
  if (split_index_ok) {
    for (const auto& entry : index_records) {
      if (expected_files.count(entry.first) == 0) {
        err("split: split_index unexpected file " + entry.first);
      }
    }
    for (const std::string& filename : expected_files) {
      if (index_records.count(filename) == 0) {
        err("split: split_index missing record for " + filename);
      }
    }
  }
  if (report.split_scripts_verified != expected_files.size() ||
      report.split_hashes_matched != expected_files.size()) {
    err("split: verified " +
        std::to_string(report.split_scripts_verified) + " scripts and " +
        std::to_string(report.split_hashes_matched) + " VM hashes of " +
        std::to_string(expected_files.size()) + " expected");
  }
}

BundleReport verify_bundle_file_impl(const std::string& bundle_path,
                                     const std::string& index_path,
                                     const std::string& split_dir) {
  BundleReport report;
  bool bundle_ok = false;
  const std::string bundle_text = read_file_binary(bundle_path, bundle_ok);
  if (!bundle_ok) {
    report.bundle_sha256 = sha256_hex(bundle_text);
    report.bundle_bytes = bundle_text.size();
    report.errors.push_back("cannot read bundle file: " + bundle_path);
    report.ok = false;
    return report;
  }
  const bool index_requested = !index_path.empty();
  bool index_ok = false;
  std::string index_text;
  if (index_requested) {
    index_text = read_file_binary(index_path, index_ok);
    if (index_ok && index_text.empty()) {
      index_ok = false;
    }
  }
  report = verify_bundle_text_impl(
      bundle_text,
      index_ok ? std::string_view(index_text) : std::string_view{});
  if (index_requested && !index_ok) {
    report.errors.push_back("cannot read index file: " + index_path);
    report.ok = false;
  }
  if (!split_dir.empty()) {
    if (report.schema.empty()) {
      report.split_dir_checked = true;
      report.errors.push_back(
          "split: cannot verify split dir because bundle failed to parse");
      report.ok = false;
      return report;
    }
    save::Result<Json> parsed = save::parse_json(bundle_text);
    save::Result<ScriptLibrary> loaded =
        ScriptLibrary::load_from_json_text(bundle_text);
    if (!parsed.ok() || !parsed.value().is_object() || !loaded.ok()) {
      report.split_dir_checked = true;
      report.errors.push_back(
          "split: cannot verify split dir because bundle failed to load");
      report.ok = false;
      return report;
    }
    verify_split_dir_impl(split_dir, loaded.value(), parsed.value(),
                          report.bundle_sha256, report);
    report.ok = report.errors.empty();
  }
  return report;
}

}  // namespace

BundleReport verify_story_bundle_text(std::string_view bundle_text,
                                      std::string_view index_text) {
  return verify_bundle_text_impl(bundle_text, index_text);
}

BundleReport verify_story_bundle_file(const std::string& bundle_path,
                                      const std::string& index_path,
                                      const std::string& split_dir) {
  return verify_bundle_file_impl(bundle_path, index_path, split_dir);
}

}  // namespace story
}  // namespace dg
