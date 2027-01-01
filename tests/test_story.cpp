#include "dg/story/command_handlers.hpp"
#include "dg/story/bundle.hpp"
#include "dg/story/script.hpp"
#include "dg/story/vm.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <map>
#include <sstream>
#include <optional>
#include <set>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

#include "test_framework.h"

#ifndef DG_STORY_SOURCE_DIR
#define DG_STORY_SOURCE_DIR "."
#endif

namespace {

using namespace dg::story;

const dg::save::Result<ScriptLibrary>& decoded_library_result() {
  static const dg::save::Result<ScriptLibrary> result =
      ScriptLibrary::load_from_file(
          std::string(DG_STORY_SOURCE_DIR) +
          "/analysis/gameplay/event_scripts_decoded.json");
  return result;
}

const dg::save::Result<Json>& command_handler_catalog_result() {
  static const dg::save::Result<Json> result = [] {
    const std::string path =
        std::string(DG_STORY_SOURCE_DIR) +
        "/analysis/gameplay/event_command_handlers.json";
    std::ifstream input(path, std::ios::binary);
    if (!input) {
      return dg::save::Result<Json>::failure(
          dg::save::ErrorCode::IoError,
          "cannot open event command catalog: " + path);
    }
    std::ostringstream buffer;
    buffer << input.rdbuf();
    if (input.bad()) {
      return dg::save::Result<Json>::failure(
          dg::save::ErrorCode::IoError,
          "failed while reading event command catalog: " + path);
    }
    return dg::save::parse_json(buffer.str());
  }();
  return result;
}

std::string story_source_path(const char* relative) {
  return std::string(DG_STORY_SOURCE_DIR) + "/" + relative;
}

std::string read_text_file(const std::string& path) {
  std::ifstream input(path, std::ios::binary);
  std::ostringstream buffer;
  buffer << input.rdbuf();
  return buffer.str();
}

bool has_error_containing(const BundleReport& report,
                          std::string_view needle) {
  for (const std::string& error : report.errors) {
    if (error.find(needle) != std::string::npos) {
      return true;
    }
  }
  return false;
}

Json make_props(std::initializer_list<std::pair<const char*, Json>> items) {
  Json::Object object;
  for (const auto& item : items) {
    object.emplace(std::string(item.first), item.second);
  }
  return Json(std::move(object));
}

Json make_ref(int export_id, const std::string& name) {
  Json::Object object;
  object.emplace("package_index", Json(export_id + 1));
  object.emplace("name", Json(name));
  return Json(std::move(object));
}

Json make_array(std::initializer_list<Json> items) {
  Json::Array array;
  for (const Json& item : items) {
    array.push_back(item);
  }
  return Json(std::move(array));
}

Json ftext(const std::string& key, const std::string& table = "TestTable") {
  Json::Object object;
  object.emplace("flags", Json(0));
  object.emplace("history_type", Json("StringTableEntry"));
  object.emplace("table_id", Json(table));
  object.emplace("key", Json(key));
  object.emplace("source_string", Json(""));
  object.emplace("localized_string", Json(""));
  return Json(std::move(object));
}

Json tag_value(const std::string& tag) {
  Json::Object object;
  object.emplace("TagName", Json(tag));
  return Json(std::move(object));
}

Json instanced_properties(const std::string& key, const Json& value) {
  Json::Object properties;
  properties.emplace(key, value);
  Json::Object instanced;
  instanced.emplace("properties", Json(std::move(properties)));
  Json::Object root;
  root.emplace("instanced_struct", Json(std::move(instanced)));
  return Json(std::move(root));
}

Json instanced_path(const std::string& path) {
  return instanced_properties("Path", Json(path));
}

Json instanced_tag(const std::string& tag) {
  return instanced_properties("Tag", tag_value(tag));
}

Json vector3(double x, double y, double z) {
  Json::Object object;
  object.emplace("x", Json(x));
  object.emplace("y", Json(y));
  object.emplace("z", Json(z));
  return Json(std::move(object));
}

Json vector2(double x, double y) {
  Json::Object object;
  object.emplace("x", Json(x));
  object.emplace("y", Json(y));
  return Json(std::move(object));
}

Json rotator(double pitch, double yaw, double roll) {
  Json::Object object;
  object.emplace("pitch", Json(pitch));
  object.emplace("yaw", Json(yaw));
  object.emplace("roll", Json(roll));
  return Json(std::move(object));
}

Json color(double r, double g, double b, double a) {
  Json::Object object;
  object.emplace("r", Json(r));
  object.emplace("g", Json(g));
  object.emplace("b", Json(b));
  object.emplace("a", Json(a));
  return Json(std::move(object));
}

bool json_equal(const Json& lhs, const Json& rhs) {
  return dg::save::dump_json(lhs, false) == dg::save::dump_json(rhs, false);
}

std::string independent_struct_summary(const Json& value) {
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
        if (candidate != nullptr) {
          const std::string nested = independent_struct_summary(*candidate);
          if (!nested.empty()) {
            return nested;
          }
        }
      }
    }
  }
  for (const char* key : {"Path", "TagName", "Tag", "Name"}) {
    const Json* candidate = value.find(key);
    if (candidate != nullptr) {
      const std::string nested = independent_struct_summary(*candidate);
      if (!nested.empty()) {
        return nested;
      }
    }
  }
  return {};
}

std::string independent_text_key(const Json& value) {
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

std::string normalized_enum_suffix(const Json& value) {
  if (!value.is_string()) {
    return {};
  }
  const std::string text = value.as_string();
  const std::size_t colon = text.rfind(':');
  return colon == std::string::npos ? text : text.substr(colon + 1);
}

double independent_wait_duration(const Json& properties) {
  const Json* wait = properties.find("Wait");
  if (wait == nullptr || !wait->is_bool() || !wait->as_bool()) {
    return 0.0;
  }
  for (const char* key :
       {"Duration", "FadeSeconds", "MaxWaitSeconds", "Seconds"}) {
    const Json* value = properties.find(key);
    if (value != nullptr && value->is_number() && value->as_double() > 0.0) {
      return value->as_double();
    }
  }
  return 0.0;
}

Json synthetic_field_value(const Json& field, std::size_t index) {
  const Json* source_json = field.find("source");
  const Json* target_json = field.find("target");
  const Json* normalization_json = field.find("normalization");
  const Json* schema_type_json = field.find("schema_type");
  const Json* struct_type_json = field.find("struct_type");
  const std::string source =
      source_json != nullptr ? source_json->as_string() : "";
  const std::string target =
      target_json != nullptr ? target_json->as_string() : "";
  const std::string normalization =
      normalization_json != nullptr ? normalization_json->as_string() : "raw";
  const std::string schema_type =
      schema_type_json != nullptr ? schema_type_json->as_string() : "";
  const std::string struct_type =
      struct_type_json != nullptr ? struct_type_json->as_string() : "";

  if (normalization == "text") {
    return ftext("SYNTH_" + target + "_KEY", "SyntheticTable");
  }
  if (normalization == "enum_suffix") {
    return Json("EBCS_Synthetic::Synthetic_" + target);
  }
  if (normalization == "struct_summary") {
    if (struct_type == "GameplayTag") {
      return tag_value("Synthetic.Tag." + target);
    }
    return instanced_path("/Game/Test/Synthetic_" + target);
  }
  if (schema_type == "BoolProperty") {
    return Json(source == "Wait" || (index % 2 == 0));
  }
  if (schema_type == "FloatProperty") {
    if (source == "Duration") {
      return Json(1.5);
    }
    if (source == "FadeSeconds") {
      return Json(2.5);
    }
    if (source == "MaxWaitSeconds") {
      return Json(3.5);
    }
    if (source == "Seconds") {
      return Json(4.5);
    }
    return Json(0.75 + 0.25 * static_cast<double>(index));
  }
  if (schema_type == "IntProperty") {
    return Json(static_cast<int64_t>(10 + index));
  }
  if (schema_type == "ArrayProperty") {
    return make_array({Json("SyntheticItem"), Json(static_cast<int64_t>(index))});
  }
  if (schema_type == "StructProperty") {
    if (struct_type == "Vector") {
      return vector3(1.25, -2.5, 3.75);
    }
    if (struct_type == "Vector2D") {
      return vector2(4.5, -5.25);
    }
    if (struct_type == "Rotator") {
      return rotator(10.0, 20.0, 30.0);
    }
    if (struct_type == "Color" || struct_type == "LinearColor") {
      return color(0.1, 0.2, 0.3, 0.4);
    }
  }
  return Json("Synthetic_" + target);
}

void check_typed_event_payload(dg::test::CheckContext& dg_ctx,
                               const OutputEvent& event,
                               const Json& expected_properties,
                               const Json& fields) {
  CHECK(fields.is_array());
  if (!fields.is_array()) {
    return;
  }
  const Json* raw_properties = event.payload.find("properties");
  CHECK(raw_properties != nullptr);
  if (raw_properties != nullptr) {
    CHECK(json_equal(*raw_properties, expected_properties));
  }
  for (const Json& field : fields.as_array()) {
    const Json* source_json = field.find("source");
    const Json* target_json = field.find("target");
    const Json* normalization_json = field.find("normalization");
    CHECK(source_json != nullptr);
    CHECK(target_json != nullptr);
    CHECK(normalization_json != nullptr);
    if (source_json == nullptr || target_json == nullptr ||
        normalization_json == nullptr) {
      continue;
    }
    const std::string source = source_json->as_string();
    const std::string target = target_json->as_string();
    const std::string normalization = normalization_json->as_string();
    const Json* raw = expected_properties.find(source);
    const Json* actual = event.payload.find(target);
    if (raw == nullptr) {
      CHECK(actual == nullptr);
      if (normalization == "text") {
        CHECK(event.payload.find(target + "_key") == nullptr);
      }
      continue;
    }
    CHECK(actual != nullptr);
    if (actual == nullptr) {
      continue;
    }
    if (normalization == "raw") {
      CHECK(json_equal(*actual, *raw));
    } else if (normalization == "struct_summary") {
      CHECK(actual->is_string());
      if (actual->is_string()) {
        CHECK_EQ(actual->as_string(), independent_struct_summary(*raw));
      }
    } else if (normalization == "text") {
      CHECK(json_equal(*actual, *raw));
      const Json* key = event.payload.find(target + "_key");
      CHECK(key != nullptr);
      if (key != nullptr) {
        CHECK(key->is_string());
        if (key->is_string()) {
          CHECK_EQ(key->as_string(), independent_text_key(*raw));
        }
      }
    } else if (normalization == "enum_suffix") {
      if (raw->is_string()) {
        CHECK(actual->is_string());
        if (actual->is_string()) {
          CHECK_EQ(actual->as_string(), normalized_enum_suffix(*raw));
        }
      } else {
        CHECK(json_equal(*actual, *raw));
      }
    } else {
      CHECK(false);
    }
  }
}

Export make_export(const std::string& class_name,
                   Json properties = Json::object()) {
  Export export_value;
  export_value.class_name = class_name;
  export_value.name = class_name + "_0";
  export_value.properties = std::move(properties);
  return export_value;
}

struct Builder {
  Script script;

  int add(const std::string& class_name, Json properties = Json::object(),
          const std::string& name = "") {
    Export export_value;
    export_value.export_index = static_cast<int>(script.exports.size());
    export_value.class_name = class_name;
    export_value.name = name.empty()
                            ? class_name + "_" +
                                  std::to_string(export_value.export_index)
                            : name;
    export_value.properties = std::move(properties);
    script.exports.push_back(std::move(export_value));
    return script.exports.back().export_index;
  }

  Json ref(int export_id) const {
    const Export& export_value =
        script.exports[static_cast<std::size_t>(export_id)];
    return make_ref(export_id, export_value.name);
  }

  Json refs(std::initializer_list<int> export_ids) const {
    Json::Array array;
    for (int export_id : export_ids) {
      array.push_back(ref(export_id));
    }
    return Json(std::move(array));
  }

  void finish(const std::string& path, std::vector<int> order) {
    Json::Array commands;
    for (int export_id : order) {
      commands.push_back(ref(export_id));
    }
    Json root_props = make_props({{"Commands", Json(std::move(commands))}});
    const int root_id = add("CBS_ScriptAsset", std::move(root_props), "Root");
    script.asset_path = path;
    script.root_export_index = root_id;
    script.execution_order = std::move(order);
    script.rebuild_index();
  }
};

bool has_event(const ScriptVm& vm, const std::string& kind) {
  for (const OutputEvent& event : vm.events()) {
    if (event.kind == kind) {
      return true;
    }
  }
  return false;
}

const OutputEvent* find_event(const ScriptVm& vm, const std::string& kind) {
  for (const OutputEvent& event : vm.events()) {
    if (event.kind == kind) {
      return &event;
    }
  }
  return nullptr;
}

std::vector<std::string> event_kinds(const ScriptVm& vm) {
  std::vector<std::string> kinds;
  for (const OutputEvent& event : vm.events()) {
    kinds.push_back(event.kind);
  }
  return kinds;
}

const Json* payload_field(const OutputEvent* event, const char* key) {
  if (event == nullptr) {
    return nullptr;
  }
  return event->payload.find(key);
}

std::string log_verbosity(const OutputEvent& event) {
  const Json* value = payload_field(&event, "verbosity");
  return value != nullptr && value->is_string() ? value->as_string() : "";
}

uint64_t fnv1a_update(uint64_t hash, std::string_view data) {
  for (unsigned char byte : data) {
    hash ^= static_cast<uint64_t>(byte);
    hash *= 1099511628211ULL;
  }
  return hash;
}

std::string join_strings(const std::vector<std::string>& values) {
  std::string joined;
  for (const std::string& value : values) {
    if (!joined.empty()) {
      joined += ",";
    }
    joined += value;
  }
  return joined;
}

}  // namespace

TEST_CASE("story.script_library_parses_decoded_library") {
  const dg::save::Result<ScriptLibrary>& result = decoded_library_result();
  REQUIRE(result.ok());
  const ScriptLibrary& library = result.value();
  CHECK_EQ(library.size(), std::size_t(126));

  const Script* script = library.find(
      "/Game/Bacchus/EventScript/Event/EVENT_000/CS_EVENT_000_01");
  REQUIRE(script != nullptr);
  CHECK_EQ(script->asset_path,
           std::string("/Game/Bacchus/EventScript/Event/EVENT_000/"
                       "CS_EVENT_000_01"));
  CHECK(library.find("/Game/Bacchus/EventScript/Event/EVENT_000/"
                     "CS_EVENT_000_01.CS_EVENT_000_01") == script);
  CHECK(library.find("CS_EVENT_000_01") == script);
  CHECK_EQ(normalize_script_path("/Game/A/CS_X.CS_X"),
           std::string("/Game/A/CS_X"));
  CHECK_EQ(normalize_script_path("/Game/A/CS_X"),
           std::string("/Game/A/CS_X"));

  std::size_t exports = 0;
  std::size_t properties = 0;
  std::set<std::string> classes;
  for (const Script& entry : library.scripts()) {
    const Export* root = entry.find_export(entry.root_export_index);
    REQUIRE(root != nullptr);
    CHECK_EQ(root->class_name, std::string("CBS_ScriptAsset"));
    exports += entry.exports.size();
    for (const Export& export_value : entry.exports) {
      classes.insert(export_value.class_name);
      properties += export_value.properties.size();
    }
  }
  CHECK_EQ(exports, std::size_t(6547));
  CHECK_EQ(properties, std::size_t(6541));
  CHECK_EQ(classes.size(), std::size_t(215));

  const Script* battle_win = library.find("CS_Battle_Win");
  REQUIRE(battle_win != nullptr);
  const Export* run_script = battle_win->find_export(268);
  REQUIRE(run_script != nullptr);
  CHECK_EQ(run_script->class_name, std::string("CBS_Command_RunScript"));
  const std::string target = instanced_property_summary(*run_script, "Script");
  CHECK_EQ(target, std::string("/Game/Bacchus/EventScript/Event/EVENT_110/"
                               "CS_EVENT_110_01.CS_EVENT_110_01"));
  CHECK(library.find(target) != nullptr);

  const dg::save::Result<ScriptLibrary> bad_root =
      ScriptLibrary::load_from_json_text("{}");
  CHECK(!bad_root.ok());
  CHECK_EQ(static_cast<int>(bad_root.error().code),
           static_cast<int>(dg::save::ErrorCode::ValidationFailed));
  const dg::save::Result<ScriptLibrary> bad_json =
      ScriptLibrary::load_from_json_text("{");
  CHECK(!bad_json.ok());
  CHECK_EQ(static_cast<int>(bad_json.error().code),
           static_cast<int>(dg::save::ErrorCode::ParseError));
}

TEST_CASE("story.control_flow_if_switch") {
  {
    Builder builder;
    const int condition =
        builder.add("CBS_Condition_ArgBool", make_props({{"Key", Json("Flag")}}));
    const int play_se = builder.add(
        "BCS_ChobiCommand_PlaySE",
        make_props({{"Sound", instanced_path("/Game/Test/SE.SE")}}));
    const int wait =
        builder.add("CBS_Command_Wait", make_props({{"Seconds", Json(0.25)}}));
    const int play_bgm = builder.add(
        "BCS_ChobiCommand_PlayBGM",
        make_props({{"Sound", instanced_path("/Game/Test/BGM.BGM")}}));
    const int if_id = builder.add(
        "CBS_Command_If",
        make_props({{"Conditions", builder.refs({condition})},
                    {"ThenCommands", builder.refs({play_se, wait})},
                    {"ElseCommands", builder.refs({play_bgm})}}));
    builder.finish("/Game/Test/S_If", {if_id});
    ScriptLibrary library;
    REQUIRE(library.add_script(std::move(builder.script)));

    ScriptVm then_vm(library);
    then_vm.conditions().set_bool("Flag", true);
    CHECK(then_vm.run("/Game/Test/S_If") == VmStatus::WaitingTimer);
    CHECK(std::fabs(then_vm.timer_remaining() - 0.25) < 1e-9);
    CHECK(has_event(then_vm, "if"));
    CHECK(has_event(then_vm, "play_se"));
    CHECK(has_event(then_vm, "wait"));
    CHECK(!has_event(then_vm, "play_bgm"));
    const OutputEvent* if_event = find_event(then_vm, "if");
    REQUIRE(if_event != nullptr);
    CHECK(payload_field(if_event, "condition_result") != nullptr);
    CHECK(payload_field(if_event, "condition_result")->as_bool());
    CHECK_EQ(payload_field(if_event, "branch")->as_string(),
             std::string("then"));
    CHECK(then_vm.step(0.25) == VmStatus::Finished);
    CHECK(has_event(then_vm, "script_finished"));

    ScriptVm else_vm(library);
    else_vm.conditions().set_bool("Flag", false);
    CHECK(else_vm.run("/Game/Test/S_If") == VmStatus::Finished);
    CHECK(has_event(else_vm, "play_bgm"));
    CHECK(!has_event(else_vm, "play_se"));
    CHECK(!has_event(else_vm, "wait"));
    const OutputEvent* else_if = find_event(else_vm, "if");
    REQUIRE(else_if != nullptr);
    CHECK(!payload_field(else_if, "condition_result")->as_bool());
    CHECK_EQ(payload_field(else_if, "branch")->as_string(),
             std::string("else"));
  }

  {
    Builder builder;
    const int choice = builder.add(
        "BCS_ChobiCommand_WaitChoiceWithHelp",
        make_props({{"Choices", make_array({ftext("CHOICE_0"),
                                            ftext("CHOICE_1"),
                                            ftext("CHOICE_2")})},
                    {"Help", make_array({Json("EBCS_HelpKind::None"),
                                         Json("EBCS_HelpKind::BarDrink"),
                                         Json("EBCS_HelpKind::None")})}}));
    const int cond_default =
        builder.add("CBS_Condition_ResultIndex", Json::object());
    const int cond_two = builder.add(
        "CBS_Condition_ResultIndex", make_props({{"Value", Json(2)}}));
    const int play_se = builder.add(
        "BCS_ChobiCommand_PlaySE",
        make_props({{"Sound", instanced_path("/Game/Test/SE2.SE2")}}));
    const int play_bgm = builder.add(
        "BCS_ChobiCommand_PlayBGM",
        make_props({{"Sound", instanced_path("/Game/Test/BGM2.BGM2")}}));
    const int fade_out = builder.add(
        "BCS_ChobiCommand_FadeOut",
        make_props({{"Duration", Json(0.2)}, {"Wait", Json(false)}}));
    const int case0 = builder.add(
        "CBS_Command_Case",
        make_props({{"Conditions", builder.refs({cond_default})},
                    {"Commands", builder.refs({play_se})}}));
    const int case1 = builder.add(
        "CBS_Command_Case",
        make_props({{"Conditions", builder.refs({cond_two})},
                    {"Commands", builder.refs({play_bgm})}}));
    const int case2 = builder.add(
        "CBS_Command_Case",
        make_props({{"Commands", builder.refs({fade_out})}}));
    const int switch_id = builder.add(
        "CBS_Command_Switch",
        make_props({{"Cases", builder.refs({case0, case1, case2})}}));
    builder.finish("/Game/Test/S_Switch", {choice, switch_id});
    ScriptLibrary library;
    REQUIRE(library.add_script(std::move(builder.script)));

    ScriptVm vm(library);
    CHECK(vm.run("/Game/Test/S_Switch") == VmStatus::WaitingChoice);
    CHECK_EQ(vm.choice_count(), 3);
    CHECK_EQ(vm.last_result_index(), int64_t(0));
    const OutputEvent* wait_choice = find_event(vm, "wait_choice");
    REQUIRE(wait_choice != nullptr);
    CHECK_EQ(payload_field(wait_choice, "choice_count")->as_int(), int64_t(3));
    CHECK_EQ(payload_field(wait_choice, "choices")->size(), std::size_t(3));
    CHECK_EQ(payload_field(wait_choice, "help")->size(), std::size_t(3));
    CHECK(vm.choose(0) == VmStatus::WaitingChoice);
    CHECK(!vm.diagnostics().empty());
    CHECK(vm.choose(4) == VmStatus::WaitingChoice);
    CHECK(vm.choose(2) == VmStatus::Finished);
    CHECK_EQ(vm.last_result_index(), int64_t(2));
    CHECK(has_event(vm, "play_bgm"));
    CHECK(!has_event(vm, "play_se"));
    CHECK(!has_event(vm, "fade_out"));
    const OutputEvent* switch_event = find_event(vm, "switch");
    REQUIRE(switch_event != nullptr);
    CHECK_EQ(payload_field(switch_event, "case_count")->as_int(), int64_t(3));
    CHECK_EQ(payload_field(switch_event, "selected_case_index")->as_int(),
             int64_t(1));
    CHECK_EQ(payload_field(switch_event, "selected_export_index")->as_int(),
             int64_t(case1));

    ScriptVm first_vm(library);
    CHECK(first_vm.run("/Game/Test/S_Switch") == VmStatus::WaitingChoice);
    CHECK(first_vm.choose(1) == VmStatus::Finished);
    CHECK(has_event(first_vm, "play_se"));
    CHECK(!has_event(first_vm, "play_bgm"));
    CHECK_EQ(payload_field(find_event(first_vm, "switch"),
                           "selected_case_index")->as_int(),
             int64_t(0));

    ScriptVm default_vm(library);
    CHECK(default_vm.run("/Game/Test/S_Switch") == VmStatus::WaitingChoice);
    CHECK(default_vm.choose(3) == VmStatus::Finished);
    CHECK(has_event(default_vm, "fade_out"));
    CHECK_EQ(payload_field(find_event(default_vm, "switch"),
                           "selected_case_index")->as_int(),
             int64_t(2));
  }

  {
    Builder builder;
    const int cond_two = builder.add(
        "CBS_Condition_ResultIndex", make_props({{"Value", Json(2)}}));
    const int play_se = builder.add(
        "BCS_ChobiCommand_PlaySE",
        make_props({{"Sound", instanced_path("/Game/Test/SE3.SE3")}}));
    const int play_bgm = builder.add(
        "BCS_ChobiCommand_PlayBGM",
        make_props({{"Sound", instanced_path("/Game/Test/BGM3.BGM3")}}));
    const int case0 = builder.add(
        "CBS_Command_Case",
        make_props({{"Conditions", builder.refs({cond_two})},
                    {"Commands", builder.refs({play_se})}}));
    const int default_case = builder.add(
        "CBS_Command_Case",
        make_props({{"Commands", builder.refs({play_bgm})}}));
    const int switch_id = builder.add(
        "CBS_Command_Switch",
        make_props({{"Cases", builder.refs({case0, default_case})}}));
    builder.finish("/Game/Test/S_SwitchDefault", {switch_id});
    ScriptLibrary library;
    REQUIRE(library.add_script(std::move(builder.script)));
    ScriptVm vm(library);
    CHECK(vm.run("/Game/Test/S_SwitchDefault") == VmStatus::Finished);
    CHECK(has_event(vm, "play_bgm"));
    CHECK(!has_event(vm, "play_se"));
    CHECK_EQ(payload_field(find_event(vm, "switch"),
                           "selected_case_index")->as_int(),
             int64_t(1));
  }
}

TEST_CASE("story.random_weighted_and_uniform_deterministic") {
  Builder builder;
  const int log_a = builder.add(
      "CBS_Command_Log", make_props({{"Verbosity", Json("A")}}));
  const int log_b = builder.add(
      "CBS_Command_Log", make_props({{"Verbosity", Json("B")}}));
  const int log_c = builder.add(
      "CBS_Command_Log", make_props({{"Verbosity", Json("C")}}));
  const int weight0 = builder.add(
      "CBS_Command_Weight",
      make_props({{"Weight", Json(1.0)}, {"Commands", builder.refs({log_a})}}));
  const int weight1 = builder.add(
      "CBS_Command_Weight",
      make_props({{"Weight", Json(3.0)}, {"Commands", builder.refs({log_b})}}));
  const int weight2 = builder.add(
      "CBS_Command_Weight",
      make_props({{"Weight", Json(0.0)}, {"Commands", builder.refs({log_c})}}));
  const int random_id = builder.add(
      "CBS_Command_Random",
      make_props({{"Candidates", builder.refs({weight0, weight1, weight2})}}));
  builder.finish("/Game/Test/S_Random", {random_id});

  Builder uniform_builder;
  const int ulog_a = uniform_builder.add(
      "CBS_Command_Log", make_props({{"Verbosity", Json("UA")}}));
  const int ulog_b = uniform_builder.add(
      "CBS_Command_Log", make_props({{"Verbosity", Json("UB")}}));
  const int ulog_c = uniform_builder.add(
      "CBS_Command_Log", make_props({{"Verbosity", Json("UC")}}));
  const int uweight0 = uniform_builder.add(
      "CBS_Command_Weight", make_props({{"Weight", Json(0.0)},
                                        {"Commands", uniform_builder.refs({ulog_a})}}));
  const int uweight1 = uniform_builder.add(
      "CBS_Command_Weight", make_props({{"Weight", Json(0.0)},
                                        {"Commands", uniform_builder.refs({ulog_b})}}));
  const int uweight2 = uniform_builder.add(
      "CBS_Command_Weight", make_props({{"Weight", Json(0.0)},
                                        {"Commands", uniform_builder.refs({ulog_c})}}));
  const int urandom = uniform_builder.add(
      "CBS_Command_Random",
      make_props({{"Candidates", uniform_builder.refs(
                       {uweight0, uweight1, uweight2})}}));
  uniform_builder.finish("/Game/Test/S_RandomUniform", {urandom});

  ScriptLibrary library;
  REQUIRE(library.add_script(std::move(builder.script)));
  REQUIRE(library.add_script(std::move(uniform_builder.script)));

  VmConfig config;
  config.random_seed = 12345;
  std::set<int64_t> distinct_weighted;
  bool saw_zero_weight = false;
  for (uint64_t seed = 1; seed <= 64; ++seed) {
    config.random_seed = seed;
    ScriptVm vm(library, config);
    CHECK(vm.run("/Game/Test/S_Random") == VmStatus::Finished);
    const OutputEvent* random_event = find_event(vm, "random");
    REQUIRE(random_event != nullptr);
    CHECK_EQ(payload_field(random_event, "candidate_count")->as_int(),
             int64_t(3));
    CHECK(payload_field(random_event, "selected")->as_bool());
    const int64_t selected =
        payload_field(random_event, "selected_index")->as_int();
    distinct_weighted.insert(selected);
    if (selected == 2) {
      saw_zero_weight = true;
    }
    const int64_t selected_export =
        payload_field(random_event, "selected_export_index")->as_int();
    CHECK(selected_export == (selected == 0 ? weight0 : weight1));
    const int64_t selected_weight = static_cast<int64_t>(
        payload_field(random_event, "weight")->as_double());
    CHECK(selected_weight == (selected == 0 ? 1 : 3));
    const OutputEvent* log_event = find_event(vm, "log");
    REQUIRE(log_event != nullptr);
    CHECK_EQ(log_verbosity(*log_event), std::string(selected == 0 ? "A" : "B"));
  }
  CHECK(!saw_zero_weight);
  CHECK(distinct_weighted.size() >= 2);

  // Recovered p09 Execute 0x14448e6b0: when the total candidate weight is not
  // positive, no candidate is selected, no frame is pushed and AL=0. There is
  // no uniform fallback and no candidate command runs.
  config.random_seed = 777;
  ScriptVm first(library, config);
  CHECK(first.run("/Game/Test/S_RandomUniform") == VmStatus::Finished);
  const OutputEvent* first_random = find_event(first, "random");
  REQUIRE(first_random != nullptr);
  CHECK(!payload_field(first_random, "selected")->as_bool());
  CHECK_EQ(payload_field(first_random, "total_weight")->as_double(), 0.0);
  CHECK_EQ(payload_field(first_random, "selected_index")->as_int(), int64_t(-1));
  CHECK_EQ(payload_field(first_random, "selected_export_index")->as_int(),
           int64_t(-1));
  CHECK(find_event(first, "log") == nullptr);
  ScriptVm second(library, config);
  CHECK(second.run("/Game/Test/S_RandomUniform") == VmStatus::Finished);
  CHECK_EQ(payload_field(find_event(second, "random"), "selected_index")->as_int(),
           int64_t(-1));
  CHECK_EQ(payload_field(find_event(second, "random"), "rand15")->as_int(),
           payload_field(first_random, "rand15")->as_int());
}

TEST_CASE("story.run_script_nested_and_missing") {
  ScriptLibrary library;
  {
    Builder child;
    const int play_se = child.add(
        "BCS_ChobiCommand_PlaySE",
        make_props({{"Sound", instanced_path("/Game/Test/ChildSE.SE")}}));
    const int wait = child.add(
        "BCS_ChobiCommand_WaitScriptTime", make_props({{"Seconds", Json(0.25)}}));
    child.finish("/Game/Test/Child/CS_Child", {play_se, wait});
    REQUIRE(library.add_script(std::move(child.script)));
  }
  {
    Builder parent;
    const int run = parent.add(
        "CBS_Command_RunScript",
        make_props({{"Script",
                     instanced_path("/Game/Test/Child/CS_Child.CS_Child")}}));
    const int log = parent.add(
        "CBS_Command_Log", make_props({{"Verbosity", Json("parent")}}));
    parent.finish("/Game/Test/Parent/CS_Parent", {run, log});
    REQUIRE(library.add_script(std::move(parent.script)));
  }

  ScriptVm vm(library);
  CHECK(vm.run("CS_Parent") == VmStatus::WaitingTimer);
  CHECK(std::fabs(vm.timer_remaining() - 0.25) < 1e-9);
  CHECK(has_event(vm, "run_script"));
  CHECK(has_event(vm, "play_se"));
  CHECK(has_event(vm, "wait_script_time"));
  CHECK(!has_event(vm, "log"));
  CHECK(!has_event(vm, "script_finished"));
  const OutputEvent* run_event = find_event(vm, "run_script");
  REQUIRE(run_event != nullptr);
  CHECK(payload_field(run_event, "resolved")->as_bool());
  CHECK_EQ(payload_field(run_event, "script_path")->as_string(),
           std::string("/Game/Test/Child/CS_Child.CS_Child"));
  CHECK_EQ(payload_field(run_event, "target_asset_path")->as_string(),
           std::string("/Game/Test/Child/CS_Child"));
  const OutputEvent* play_event = find_event(vm, "play_se");
  REQUIRE(play_event != nullptr);
  CHECK_EQ(play_event->script_path, std::string("/Game/Test/Child/CS_Child"));

  CHECK(vm.step(0.25) == VmStatus::Finished);
  CHECK_EQ(join_strings(event_kinds(vm)),
           std::string("script_started,run_script,script_started,play_se,"
                       "wait_script_time,script_finished,log,script_finished"));
  const OutputEvent* log_event = find_event(vm, "log");
  REQUIRE(log_event != nullptr);
  CHECK_EQ(log_event->script_path, std::string("/Game/Test/Parent/CS_Parent"));
  CHECK_EQ(log_verbosity(*log_event), std::string("parent"));
  CHECK_EQ(vm.executed_command_count(), uint64_t(4));

  Builder missing_builder;
  const int missing_run = missing_builder.add(
      "CBS_Command_RunScript",
      make_props({{"Script",
                   instanced_path("/Game/Test/Child/CS_Missing.CS_Missing")},
                  {"SubCommands", missing_builder.refs({})}}));
  const int fallback_log = missing_builder.add(
      "CBS_Command_Log", make_props({{"Verbosity", Json("fallback")}}));
  const int after_log = missing_builder.add(
      "CBS_Command_Log", make_props({{"Verbosity", Json("after")}}));
  missing_builder.finish("/Game/Test/Missing", {missing_run, fallback_log, after_log});
  ScriptLibrary missing_library;
  REQUIRE(missing_library.add_script(std::move(missing_builder.script)));

  ScriptVm missing_vm(missing_library);
  CHECK(missing_vm.run("/Game/Test/Missing") == VmStatus::Finished);
  const OutputEvent* missing_event = find_event(missing_vm, "run_script");
  REQUIRE(missing_event != nullptr);
  CHECK(!payload_field(missing_event, "resolved")->as_bool());
  CHECK(!missing_vm.diagnostics().empty());

  VmConfig strict_config;
  strict_config.stop_on_missing_script = true;
  ScriptVm strict_vm(missing_library, strict_config);
  CHECK(strict_vm.run("/Game/Test/Missing") == VmStatus::Fault);
  CHECK(strict_vm.faulted());
  CHECK_EQ(strict_vm.last_error(),
           std::string("the script asset could not be resolved"));
  CHECK(!has_event(strict_vm, "log"));
}

TEST_CASE("story.jump_and_label") {
  {
    Builder builder;
    const int log_start = builder.add(
        "CBS_Command_Log", make_props({{"Verbosity", Json("start")}}));
    Json::Object step;
    step.emplace("Section", Json("None"));
    step.emplace("Index", Json(3));
    const int jump_id = builder.add(
        "CBS_Command_Jump",
        make_props({{"Label", Json("skip")},
                    {"TargetPath", make_array({Json(std::move(step))})},
                    {"bBackward", Json(false)}}));
    const int log_skipped = builder.add(
        "CBS_Command_Log", make_props({{"Verbosity", Json("skipped")}}));
    const int label_id =
        builder.add("CBS_Command_Label", make_props({{"Name", Json("skip")}}));
    const int log_after = builder.add(
        "CBS_Command_Log", make_props({{"Verbosity", Json("after")}}));
    builder.finish("/Game/Test/S_Jump",
                   {log_start, jump_id, log_skipped, label_id, log_after});
    ScriptLibrary library;
    REQUIRE(library.add_script(std::move(builder.script)));

    ScriptVm vm(library);
    CHECK(vm.run("/Game/Test/S_Jump") == VmStatus::Finished);
    std::vector<std::string> logs;
    for (const OutputEvent& event : vm.events()) {
      if (event.kind == "log") {
        logs.push_back(log_verbosity(event));
      }
    }
    CHECK_EQ(join_strings(logs), std::string("start,after"));
    const OutputEvent* jump_event = find_event(vm, "jump");
    REQUIRE(jump_event != nullptr);
    CHECK(payload_field(jump_event, "resolved")->as_bool());
    CHECK_EQ(payload_field(jump_event, "target_index")->as_int(), int64_t(3));
    CHECK_EQ(payload_field(jump_event, "label")->as_string(),
             std::string("skip"));
    CHECK(!payload_field(jump_event, "backward")->as_bool());
    CHECK_EQ(vm.executed_command_count(), uint64_t(4));
  }

  {
    Builder builder;
    const int condition =
        builder.add("CBS_Condition_ArgBool", make_props({{"Key", Json("Go")}}));
    // Recovered jump_handler 0x144488c50 resolves the first TargetPath entry's
    // execution index; index 2 in the root order is the Label export below.
    Json::Object jump_step;
    jump_step.emplace("Section", Json("None"));
    jump_step.emplace("Index", Json(2));
    const int jump_id = builder.add(
        "CBS_Command_Jump",
        make_props({{"Label", Json("dst")},
                    {"TargetPath", make_array({Json(std::move(jump_step))})}}));
    const int log_skipped = builder.add(
        "CBS_Command_Log", make_props({{"Verbosity", Json("nested-skipped")}}));
    const int if_id = builder.add(
        "CBS_Command_If",
        make_props({{"Conditions", builder.refs({condition})},
                    {"ThenCommands", builder.refs({jump_id})}}));
    const int label_id =
        builder.add("CBS_Command_Label", make_props({{"Name", Json("dst")}}));
    const int log_done = builder.add(
        "CBS_Command_Log", make_props({{"Verbosity", Json("nested-done")}}));
    builder.finish("/Game/Test/S_NestedJump",
                   {if_id, log_skipped, label_id, log_done});
    ScriptLibrary library;
    REQUIRE(library.add_script(std::move(builder.script)));

    ScriptVm vm(library);
    vm.conditions().set_bool("Go", true);
    CHECK(vm.run("/Game/Test/S_NestedJump") == VmStatus::Finished);
    std::vector<std::string> logs;
    for (const OutputEvent& event : vm.events()) {
      if (event.kind == "log") {
        logs.push_back(log_verbosity(event));
      }
    }
    CHECK_EQ(join_strings(logs), std::string("nested-done"));
    const OutputEvent* jump_event = find_event(vm, "jump");
    REQUIRE(jump_event != nullptr);
    CHECK(payload_field(jump_event, "resolved")->as_bool());
    CHECK_EQ(payload_field(jump_event, "target_index")->as_int(), int64_t(2));
  }
}

TEST_CASE("story.waits_timer_and_advance") {
  Builder builder;
  const int wait =
      builder.add("CBS_Command_Wait", make_props({{"Seconds", Json(1.5)}}));
  const int dialogue_manual = builder.add(
      "BCS_ChobiCommand_Dialogue",
      make_props({{"Auto", Json(false)},
                  {"Speaker", Json("A")},
                  {"Text", ftext("DLG1")}}));
  const int dialogue_auto = builder.add(
      "BCS_ChobiCommand_Dialogue",
      make_props({{"Auto", Json(true)}, {"Text", ftext("DLG2")}}));
  const int wait_next = builder.add("BCS_ChobiCommand_WaitNext");
  const int play_se = builder.add(
      "BCS_ChobiCommand_PlaySE",
      make_props({{"Sound", instanced_path("/Game/Test/SE2.SE2")}}));
  builder.finish("/Game/Test/S_Waits",
                 {wait, dialogue_manual, dialogue_auto, wait_next, play_se});
  ScriptLibrary library;
  REQUIRE(library.add_script(std::move(builder.script)));

  ScriptVm vm(library);
  CHECK(vm.run("/Game/Test/S_Waits") == VmStatus::WaitingTimer);
  CHECK_EQ(std::string(status_name(vm.status())), std::string("WaitingTimer"));
  CHECK(std::fabs(vm.timer_remaining() - 1.5) < 1e-9);
  const OutputEvent* wait_event = find_event(vm, "wait");
  REQUIRE(wait_event != nullptr);
  CHECK(std::fabs(payload_field(wait_event, "seconds")->as_double() - 1.5) <
        1e-9);
  CHECK(!has_event(vm, "dialogue"));

  CHECK(vm.step(0.5) == VmStatus::WaitingTimer);
  CHECK(std::fabs(vm.timer_remaining() - 1.0) < 1e-9);
  CHECK(vm.step(-1.0) == VmStatus::WaitingTimer);
  CHECK(std::fabs(vm.timer_remaining() - 1.0) < 1e-9);
  CHECK(vm.step(0.5) == VmStatus::WaitingTimer);
  CHECK(std::fabs(vm.timer_remaining() - 0.5) < 1e-9);
  CHECK(vm.step(0.49) == VmStatus::WaitingTimer);
  CHECK(std::fabs(vm.timer_remaining() - 0.01) < 1e-9);
  CHECK(vm.step(0.01) == VmStatus::WaitingAdvance);
  CHECK_EQ(vm.wait_reason(), std::string("dialogue"));
  CHECK(has_event(vm, "dialogue"));
  CHECK(!has_event(vm, "wait_next"));
  const OutputEvent* first_dialogue = find_event(vm, "dialogue");
  REQUIRE(first_dialogue != nullptr);
  CHECK_EQ(payload_field(first_dialogue, "text_key")->as_string(),
           std::string("DLG1"));
  CHECK_EQ(payload_field(first_dialogue, "speaker")->as_string(),
           std::string("A"));
  CHECK(!payload_field(first_dialogue, "auto")->as_bool());

  CHECK(vm.advance() == VmStatus::WaitingAdvance);
  CHECK_EQ(vm.wait_reason(), std::string("wait_next"));
  CHECK(has_event(vm, "wait_next"));
  std::size_t dialogue_count = 0;
  for (const OutputEvent& event : vm.events()) {
    if (event.kind == "dialogue") {
      ++dialogue_count;
    }
  }
  CHECK_EQ(dialogue_count, std::size_t(2));
  CHECK(!has_event(vm, "play_se"));

  CHECK(vm.advance() == VmStatus::Finished);
  CHECK(has_event(vm, "play_se"));
  CHECK_EQ(vm.executed_command_count(), uint64_t(5));
  CHECK(vm.step(1.0) == VmStatus::Finished);
}

TEST_CASE("story.choice_and_result_index") {
  Builder builder;
  const int choice = builder.add(
      "BCS_ChobiCommand_WaitChoiceWithHelp",
      make_props({{"Choices", make_array({ftext("C0"), ftext("C1"), ftext("C2")})},
                  {"Help", make_array({Json("EBCS_HelpKind::None"),
                                       Json("EBCS_HelpKind::BarDrink"),
                                       Json("EBCS_HelpKind::None")})},
                  {"MaxWaitSeconds", Json(0.0)}}));
  const int cond_default =
      builder.add("CBS_Condition_ResultIndex", Json::object());
  const int cond_two =
      builder.add("CBS_Condition_ResultIndex", make_props({{"Value", Json(2)}}));
  const int play_se = builder.add(
      "BCS_ChobiCommand_PlaySE",
      make_props({{"Sound", instanced_path("/Game/Test/SE.SE")}}));
  const int play_bgm = builder.add(
      "BCS_ChobiCommand_PlayBGM",
      make_props({{"Sound", instanced_path("/Game/Test/BGM.BGM")}}));
  const int fade_out = builder.add(
      "BCS_ChobiCommand_FadeOut",
      make_props({{"Duration", Json(0.1)}, {"Wait", Json(false)}}));
  const int case0 = builder.add(
      "CBS_Command_Case",
      make_props({{"Conditions", builder.refs({cond_default})},
                  {"Commands", builder.refs({play_se})}}));
  const int case1 = builder.add(
      "CBS_Command_Case",
      make_props({{"Conditions", builder.refs({cond_two})},
                  {"Commands", builder.refs({play_bgm})}}));
  const int case2 = builder.add(
      "CBS_Command_Case",
      make_props({{"Commands", builder.refs({fade_out})}}));
  const int switch_id = builder.add(
      "CBS_Command_Switch",
      make_props({{"Cases", builder.refs({case0, case1, case2})}}));
  builder.finish("/Game/Test/S_Choice", {choice, switch_id});
  ScriptLibrary library;
  REQUIRE(library.add_script(std::move(builder.script)));

  ScriptVm vm(library);
  CHECK(vm.run("/Game/Test/S_Choice") == VmStatus::WaitingChoice);
  CHECK_EQ(vm.choice_count(), 3);
  CHECK_EQ(vm.last_result_index(), int64_t(0));
  CHECK(vm.choose(0) == VmStatus::WaitingChoice);
  CHECK(vm.choose(4) == VmStatus::WaitingChoice);
  CHECK_EQ(vm.choice_count(), 3);
  CHECK(vm.diagnostics().size() >= 2);
  CHECK(vm.choose(2) == VmStatus::Finished);
  CHECK_EQ(vm.last_result_index(), int64_t(2));
  CHECK(has_event(vm, "choice_selected"));
  CHECK(has_event(vm, "play_bgm"));
  CHECK(!has_event(vm, "play_se"));
  CHECK(!has_event(vm, "fade_out"));
  const OutputEvent* choice_event = find_event(vm, "choice_selected");
  REQUIRE(choice_event != nullptr);
  CHECK_EQ(payload_field(choice_event, "choice_index")->as_int(), int64_t(2));

  ScriptVm vm_one(library);
  CHECK(vm_one.run("/Game/Test/S_Choice") == VmStatus::WaitingChoice);
  CHECK(vm_one.choose(1) == VmStatus::Finished);
  CHECK_EQ(vm_one.last_result_index(), int64_t(1));
  CHECK(has_event(vm_one, "play_se"));
  CHECK(!has_event(vm_one, "play_bgm"));
  CHECK_EQ(payload_field(find_event(vm_one, "switch"),
                         "selected_case_index")->as_int(),
           int64_t(0));

  ScriptVm vm_three(library);
  CHECK(vm_three.run("/Game/Test/S_Choice") == VmStatus::WaitingChoice);
  CHECK(vm_three.choose(3) == VmStatus::Finished);
  CHECK_EQ(vm_three.last_result_index(), int64_t(3));
  CHECK(has_event(vm_three, "fade_out"));
  CHECK_EQ(payload_field(find_event(vm_three, "switch"),
                         "selected_case_index")->as_int(),
           int64_t(2));
}

TEST_CASE("story.wait_event_external") {
  Builder builder;
  const int wait_event = builder.add(
      "BCS_ChobiCommand_WaitEvent",
      make_props({{"Tag", tag_value("Bacchus.Event.Script.Test")},
                  {"MaxWaitSeconds", Json(5.0)}}));
  const int play_se = builder.add(
      "BCS_ChobiCommand_PlaySE",
      make_props({{"Sound", instanced_path("/Game/Test/SE.SE")}}));
  const int wait_pick = builder.add(
      "BCS_ChobiCommand_WaitPickKeyItems",
      make_props({{"Items", make_array({make_props(
                       {{"Name", Json("KeyA")}, {"KeyItemID", Json("KEY_A")}})})},
                  {"DropTime", Json(0.5)}}));
  const int log = builder.add(
      "CBS_Command_Log", make_props({{"Verbosity", Json("after-pick")}}));
  builder.finish("/Game/Test/S_Event",
                 {wait_event, play_se, wait_pick, log});
  ScriptLibrary library;
  REQUIRE(library.add_script(std::move(builder.script)));

  ScriptVm vm(library);
  CHECK(vm.run("/Game/Test/S_Event") == VmStatus::WaitingExternal);
  CHECK_EQ(vm.waiting_tag(), std::string("Bacchus.Event.Script.Test"));
  CHECK_EQ(vm.wait_reason(), std::string("wait_event"));
  const OutputEvent* wait = find_event(vm, "wait_event");
  REQUIRE(wait != nullptr);
  CHECK_EQ(payload_field(wait, "tag")->as_string(),
           std::string("Bacchus.Event.Script.Test"));
  CHECK(!has_event(vm, "play_se"));

  CHECK(vm.deliver_event("wrong.tag") == VmStatus::WaitingExternal);
  CHECK(!has_event(vm, "external_event"));
  CHECK(!vm.diagnostics().empty());
  CHECK(vm.deliver_event("Bacchus.Event.Script.Test") ==
        VmStatus::WaitingExternal);
  CHECK_EQ(vm.waiting_tag(), std::string());
  CHECK_EQ(vm.wait_reason(), std::string("wait_pick_key_items"));
  CHECK(has_event(vm, "external_event"));
  CHECK(has_event(vm, "play_se"));
  CHECK(has_event(vm, "wait_pick_key_items"));
  CHECK(!has_event(vm, "log"));
  const OutputEvent* external = find_event(vm, "external_event");
  REQUIRE(external != nullptr);
  CHECK_EQ(payload_field(external, "tag")->as_string(),
           std::string("Bacchus.Event.Script.Test"));

  CHECK(vm.resume_external() == VmStatus::Finished);
  CHECK(has_event(vm, "external_resume"));
  CHECK(has_event(vm, "log"));
  const OutputEvent* resume = find_event(vm, "external_resume");
  REQUIRE(resume != nullptr);
  CHECK_EQ(payload_field(resume, "reason")->as_string(),
           std::string("wait_pick_key_items"));
}

TEST_CASE("story.conditions_core_and_chobi") {
  ConditionContext context;
  std::string error;

  context.set_bool("HasKey", true);
  const Export arg_bool = make_export(
      "CBS_Condition_ArgBool", make_props({{"Key", Json("HasKey")}}));
  CHECK(evaluate_condition(arg_bool, context, &error));
  CHECK(error.empty());
  context.set_bool("HasKey", false);
  CHECK(!evaluate_condition(arg_bool, context, &error));
  const Export arg_bool_negated = make_export(
      "CBS_Condition_ArgBool",
      make_props({{"Key", Json("HasKey")}, {"bNegate", Json(true)}}));
  CHECK(evaluate_condition(arg_bool_negated, context, &error));
  const Export arg_bool_missing = make_export(
      "CBS_Condition_ArgBool", make_props({{"Key", Json("NotSet")}}));
  CHECK(!evaluate_condition(arg_bool_missing, context, &error));
  CHECK(!error.empty());

  context.set_int("Rank", 3);
  const Export arg_int_ge = make_export(
      "CBS_Condition_ArgInt",
      make_props({{"Key", Json("Rank")},
                  {"Op", Json("ECBS_CompareOp::GreaterOrEqual")},
                  {"Value", Json(2)}}));
  CHECK(evaluate_condition(arg_int_ge, context, &error));
  const Export arg_int_lt = make_export(
      "CBS_Condition_ArgInt",
      make_props({{"Key", Json("Rank")},
                  {"Op", Json("ECBS_CompareOp::Less")},
                  {"Value", Json(3)}}));
  CHECK(!evaluate_condition(arg_int_lt, context, &error));
  context.set_int("Rank", 0);
  const Export arg_int_default = make_export(
      "CBS_Condition_ArgInt", make_props({{"Key", Json("Rank")}}));
  CHECK(evaluate_condition(arg_int_default, context, &error));
  context.set_int("Rank", 3);

  context.result_index = 1;
  const Export result_default =
      make_export("CBS_Condition_ResultIndex", Json::object());
  CHECK(evaluate_condition(result_default, context, &error));
  context.result_index = 2;
  CHECK(!evaluate_condition(result_default, context, &error));
  const Export result_two = make_export(
      "CBS_Condition_ResultIndex", make_props({{"Value", Json(2)}}));
  CHECK(evaluate_condition(result_two, context, &error));
  context.result_index = 3;
  const Export result_ge = make_export(
      "CBS_Condition_ResultIndex",
      make_props({{"Op", Json("ECBS_CompareOp::GreaterOrEqual")},
                  {"Value", Json(2)}}));
  CHECK(evaluate_condition(result_ge, context, &error));
  const Export result_negated = make_export(
      "CBS_Condition_ResultIndex",
      make_props({{"Value", Json(2)}, {"bNegate", Json(true)}}));
  CHECK(evaluate_condition(result_negated, context, &error));
  context.result_index = 0;

  // BCS_ChobiCondition_* predicates are host-supplied game state via the
  // ConditionContext evaluator (the VM only applies common bNegate). DemoBuild
  // is the one native BCS condition that is hard-wired false (0x144d90f80
  // tail-call to the 3-byte false leaf 0x144480680).
  context.evaluator = [](const std::string& class_name, const Json& properties)
      -> std::optional<bool> {
    if (class_name == "BCS_ChobiCondition_ChallengeMode") {
      return true;
    }
    if (class_name == "BCS_ChobiCondition_AfterRetry") {
      return false;
    }
    if (class_name == "BCS_ChobiCondition_CurrentPhase") {
      const double phase = 2.0;
      const Json* value = properties.find("Value");
      const double expected =
          value != nullptr && value->is_number() ? value->as_double() : 1.0;
      const Json* op = properties.find("Op");
      const std::string op_text =
          op != nullptr && op->is_string() ? op->as_string() : "Equal";
      if (op_text.find("NotEqual") != std::string::npos) {
        return phase != expected;
      }
      if (op_text.find("LessOrEqual") != std::string::npos) {
        return phase <= expected;
      }
      if (op_text.find("Less") != std::string::npos) {
        return phase < expected;
      }
      if (op_text.find("GreaterOrEqual") != std::string::npos) {
        return phase >= expected;
      }
      if (op_text.find("Greater") != std::string::npos) {
        return phase > expected;
      }
      return phase == expected;
    }
    if (class_name == "BCS_ChobiCondition_FamTrickCutIn") {
      const Json* value = properties.find("Value");
      return value != nullptr && value->is_string() &&
             value->as_string() == "EBCS_FamTrickCutIn::Bottle";
    }
    if (class_name == "BCS_ChobiCondition_EndingAchieved") {
      const Json* ending = properties.find("EndingID");
      return ending != nullptr && ending->as_int() == 7;
    }
    return std::nullopt;
  };
  const Export challenge = make_export("BCS_ChobiCondition_ChallengeMode");
  CHECK(evaluate_condition(challenge, context, &error));
  CHECK(error.empty());
  const Export challenge_negated = make_export(
      "BCS_ChobiCondition_ChallengeMode",
      make_props({{"bNegate", Json(true)}}));
  CHECK(!evaluate_condition(challenge_negated, context, &error));
  const Export unset_condition = make_export("BCS_ChobiCondition_AfterRetry");
  CHECK(!evaluate_condition(unset_condition, context, &error));
  CHECK(error.empty());
  const Export demo_build = make_export("BCS_ChobiCondition_DemoBuild");
  CHECK(!evaluate_condition(demo_build, context, &error));
  const Export demo_build_negated = make_export(
      "BCS_ChobiCondition_DemoBuild", make_props({{"bNegate", Json(true)}}));
  CHECK(evaluate_condition(demo_build_negated, context, &error));

  const Export phase_eq = make_export(
      "BCS_ChobiCondition_CurrentPhase", make_props({{"Value", Json(2)}}));
  CHECK(evaluate_condition(phase_eq, context, &error));
  const Export phase_le = make_export(
      "BCS_ChobiCondition_CurrentPhase",
      make_props({{"Op", Json("ECBS_CompareOp::LessOrEqual")},
                  {"Value", Json(3)}}));
  CHECK(evaluate_condition(phase_le, context, &error));
  const Export phase_ne = make_export(
      "BCS_ChobiCondition_CurrentPhase", make_props({{"Value", Json(4)}}));
  CHECK(!evaluate_condition(phase_ne, context, &error));

  const Export cutin_match = make_export(
      "BCS_ChobiCondition_FamTrickCutIn",
      make_props({{"Value", Json("EBCS_FamTrickCutIn::Bottle")}}));
  CHECK(evaluate_condition(cutin_match, context, &error));
  const Export cutin_other = make_export(
      "BCS_ChobiCondition_FamTrickCutIn",
      make_props({{"Value", Json("EBCS_FamTrickCutIn::Rule")}}));
  CHECK(!evaluate_condition(cutin_other, context, &error));
  const Export ending_ok = make_export(
      "BCS_ChobiCondition_EndingAchieved",
      make_props({{"EndingID", Json(7)}}));
  CHECK(evaluate_condition(ending_ok, context, &error));
  CHECK(error.empty());
  const Export ending_no = make_export(
      "BCS_ChobiCondition_EndingAchieved",
      make_props({{"EndingID", Json(8)}}));
  CHECK(!evaluate_condition(ending_no, context, &error));
  const Export ending_no_negated = make_export(
      "BCS_ChobiCondition_EndingAchieved",
      make_props({{"EndingID", Json(8)}, {"bNegate", Json(true)}}));
  CHECK(evaluate_condition(ending_no_negated, context, &error));

  Builder builder;
  const int cond_bool =
      builder.add("CBS_Condition_ArgBool", make_props({{"Key", Json("Flag")}}));
  const int cond_int = builder.add(
      "CBS_Condition_ArgInt",
      make_props({{"Key", Json("Rank")},
                  {"Op", Json("ECBS_CompareOp::GreaterOrEqual")},
                  {"Value", Json(4)}}));
  const int log_then = builder.add(
      "CBS_Command_Log", make_props({{"Verbosity", Json("then")}}));
  const int log_else = builder.add(
      "CBS_Command_Log", make_props({{"Verbosity", Json("else")}}));
  const int if_id = builder.add(
      "CBS_Command_If",
      make_props({{"Conditions", builder.refs({cond_bool, cond_int})},
                  {"ThenCommands", builder.refs({log_then})},
                  {"ElseCommands", builder.refs({log_else})}}));
  builder.finish("/Game/Test/S_IfAnd", {if_id});
  ScriptLibrary library;
  REQUIRE(library.add_script(std::move(builder.script)));

  ScriptVm then_vm(library);
  then_vm.conditions().set_bool("Flag", true);
  then_vm.conditions().set_int("Rank", 5);
  CHECK(then_vm.run("/Game/Test/S_IfAnd") == VmStatus::Finished);
  const OutputEvent* then_log = find_event(then_vm, "log");
  REQUIRE(then_log != nullptr);
  CHECK_EQ(log_verbosity(*then_log), std::string("then"));

  ScriptVm else_vm(library);
  else_vm.conditions().set_bool("Flag", true);
  else_vm.conditions().set_int("Rank", 3);
  CHECK(else_vm.run("/Game/Test/S_IfAnd") == VmStatus::Finished);
  const OutputEvent* else_log = find_event(else_vm, "log");
  REQUIRE(else_log != nullptr);
  CHECK_EQ(log_verbosity(*else_log), std::string("else"));
}

TEST_CASE("story.command_events_and_generic_dispatch") {
  Builder builder;
  const int dialogue = builder.add(
      "BCS_ChobiCommand_Dialogue",
      make_props({{"Auto", Json(true)},
                  {"Speaker", Json("SpeakerA")},
                  {"Text", ftext("DLG_KEY", "TableA")}}));
  const int play_se = builder.add(
      "BCS_ChobiCommand_PlaySE",
      make_props({{"Sound", instanced_path("/Game/Test/SE.Test")},
                  {"Volume", Json(0.5)},
                  {"Loop", Json(true)}}));
  const int play_bgm = builder.add(
      "BCS_ChobiCommand_PlayBGM",
      make_props({{"Sound", instanced_path("/Game/Test/BGM.Test")},
                  {"FadeInTime", Json(1.2)},
                  {"FadeOutTime", Json(0.4)},
                  {"bKeepAfterScriptEnd", Json(true)}}));
  const int stop_bgm = builder.add(
      "BCS_ChobiCommand_StopBGM", make_props({{"FadeOutTime", Json(0.3)}}));
  const int set_bgm = builder.add(
      "BCS_ChobiCommand_SetBGMVolume",
      make_props({{"Volume", Json(0.25)},
                  {"Duration", Json(0.5)},
                  {"Wait", Json(true)}}));
  const int play_fam = builder.add(
      "BCS_ChobiCommand_PlayFamAnim",
      make_props({{"Anim", instanced_tag("Bacchus.Anim.Test")},
                  {"Wait", Json(false)}}));
  const int fade_in = builder.add(
      "BCS_ChobiCommand_FadeIn",
      make_props({{"Duration", Json(0.4)}, {"Wait", Json(true)}}));
  const int fade_out = builder.add(
      "BCS_ChobiCommand_FadeOut",
      make_props({{"Duration", Json(0.2)}, {"Wait", Json(false)}}));
  const int start_main = builder.add(
      "BCS_ChobiCommand_StartMainGame", make_props({{"EventScene", Json(true)}}));
  const int change_comic = builder.add(
      "BCS_ChobiCommand_ChangeComicImage",
      make_props({{"Image", instanced_path("/Game/Test/Img.Img")},
                  {"FullMode", Json(true)},
                  {"Transition", Json("EBCS_ChobiComicTransition::CrossFade")},
                  {"Duration", Json(0.8)},
                  {"Wait", Json(true)}}));
  const int log = builder.add(
      "CBS_Command_Log", make_props({{"Verbosity", Json("V")}}));
  const int call = builder.add(
      "CBS_Command_CallFunction", make_props({{"FunctionName", Json("PlayVanish")}}));
  const int comment = builder.add("CBS_Command_Comment");
  const int start_search = builder.add(
      "BCS_ChobiCommand_StartSearchMode",
      make_props({{"Win", Json(true)}, {"EventScene", Json(false)}}));
  const int unknown_bp = builder.add(
      "BP_ChobiCommand_HideCoinUI_C",
      make_props({{"RequiredContextClass", Json("BCS_ChobiCommand")}}));
  builder.finish("/Game/Test/S_Events",
                 {dialogue, play_se, play_bgm, stop_bgm, set_bgm, play_fam,
                  fade_in, fade_out, start_main, change_comic, log, call,
                  comment, start_search, unknown_bp});
  ScriptLibrary library;
  REQUIRE(library.add_script(std::move(builder.script)));

  ScriptVm vm(library);
  std::size_t sink_count = 0;
  vm.set_event_sink([&sink_count](const OutputEvent&) { ++sink_count; });
  CHECK(vm.run("/Game/Test/S_Events") == VmStatus::WaitingTimer);
  CHECK(std::fabs(vm.timer_remaining() - 0.5) < 1e-9);
  CHECK(has_event(vm, "dialogue"));
  CHECK(has_event(vm, "play_se"));
  CHECK(has_event(vm, "play_bgm"));
  CHECK(has_event(vm, "stop_bgm"));
  CHECK(has_event(vm, "set_bgm_volume"));
  CHECK(!has_event(vm, "play_fam_anim"));
  CHECK(vm.step(0.5) == VmStatus::WaitingTimer);
  CHECK(std::fabs(vm.timer_remaining() - 0.4) < 1e-9);
  CHECK(has_event(vm, "play_fam_anim"));
  CHECK(has_event(vm, "fade_in"));
  CHECK(!has_event(vm, "fade_out"));
  CHECK(vm.step(0.4) == VmStatus::WaitingTimer);
  CHECK(std::fabs(vm.timer_remaining() - 0.8) < 1e-9);
  CHECK(has_event(vm, "fade_out"));
  CHECK(has_event(vm, "start_main_game"));
  CHECK(has_event(vm, "change_comic_image"));
  CHECK(!has_event(vm, "command"));
  CHECK(!has_event(vm, "log"));
  CHECK(vm.step(0.8) == VmStatus::Finished);
  CHECK(has_event(vm, "log"));
  CHECK(has_event(vm, "call_function"));
  CHECK(has_event(vm, "start_search_mode"));
  // The formerly unknown BP_ChobiCommand_HideCoinUI_C is recovered from its
  // decoded Kismet ubergraph and emits a typed bp_hidecoinui event.
  CHECK(has_event(vm, "bp_hidecoinui"));
  CHECK(!has_event(vm, "command"));
  CHECK_EQ(sink_count, vm.events().size());
  CHECK(!vm.events().empty());
  for (std::size_t i = 0; i < vm.events().size(); ++i) {
    CHECK_EQ(vm.events()[i].sequence, static_cast<uint64_t>(i + 1));
    if (!vm.events()[i].command_class.empty()) {
      const Json* props = vm.events()[i].payload.find("properties");
      CHECK(props != nullptr);
      if (props != nullptr) {
        CHECK(props->is_object());
      }
    }
  }
  for (const OutputEvent& event : vm.events()) {
    CHECK_NE(event.command_class, std::string("CBS_Command_Comment"));
  }

  const OutputEvent* dialogue_event = find_event(vm, "dialogue");
  REQUIRE(dialogue_event != nullptr);
  CHECK_EQ(payload_field(dialogue_event, "text_key")->as_string(),
           std::string("DLG_KEY"));
  CHECK_EQ(payload_field(dialogue_event, "speaker")->as_string(),
           std::string("SpeakerA"));
  CHECK(payload_field(dialogue_event, "auto")->as_bool());
  CHECK_EQ(payload_field(dialogue_event, "text")->find("table_id")->as_string(),
           std::string("TableA"));

  const OutputEvent* se_event = find_event(vm, "play_se");
  REQUIRE(se_event != nullptr);
  CHECK_EQ(payload_field(se_event, "sound_path")->as_string(),
           std::string("/Game/Test/SE.Test"));
  CHECK(std::fabs(payload_field(se_event, "volume")->as_double() - 0.5) < 1e-9);
  CHECK(payload_field(se_event, "loop")->as_bool());

  const OutputEvent* bgm_event = find_event(vm, "play_bgm");
  REQUIRE(bgm_event != nullptr);
  CHECK_EQ(payload_field(bgm_event, "sound_path")->as_string(),
           std::string("/Game/Test/BGM.Test"));
  CHECK(std::fabs(payload_field(bgm_event, "fade_in_time")->as_double() - 1.2) <
        1e-9);
  CHECK(payload_field(bgm_event, "keep_after_script_end")->as_bool());
  const OutputEvent* stop_bgm_event = find_event(vm, "stop_bgm");
  REQUIRE(stop_bgm_event != nullptr);
  CHECK(std::fabs(payload_field(stop_bgm_event, "fade_out_time")->as_double() -
                  0.3) < 1e-9);

  const OutputEvent* set_bgm_event = find_event(vm, "set_bgm_volume");
  REQUIRE(set_bgm_event != nullptr);
  CHECK(std::fabs(payload_field(set_bgm_event, "volume")->as_double() - 0.25) <
        1e-9);
  CHECK(std::fabs(payload_field(set_bgm_event, "duration")->as_double() - 0.5) <
        1e-9);
  CHECK(payload_field(set_bgm_event, "wait")->as_bool());

  const OutputEvent* fam_event = find_event(vm, "play_fam_anim");
  REQUIRE(fam_event != nullptr);
  CHECK_EQ(payload_field(fam_event, "anim")->as_string(),
           std::string("Bacchus.Anim.Test"));
  CHECK(!payload_field(fam_event, "wait")->as_bool());

  const OutputEvent* fade_in_event = find_event(vm, "fade_in");
  REQUIRE(fade_in_event != nullptr);
  CHECK(std::fabs(payload_field(fade_in_event, "duration")->as_double() - 0.4) <
        1e-9);
  CHECK(payload_field(fade_in_event, "wait")->as_bool());
  const OutputEvent* fade_out_event = find_event(vm, "fade_out");
  REQUIRE(fade_out_event != nullptr);
  CHECK(!payload_field(fade_out_event, "wait")->as_bool());

  const OutputEvent* start_main_event = find_event(vm, "start_main_game");
  REQUIRE(start_main_event != nullptr);
  CHECK(payload_field(start_main_event, "event_scene")->as_bool());

  const OutputEvent* change_comic_event =
      find_event(vm, "change_comic_image");
  REQUIRE(change_comic_event != nullptr);
  CHECK_EQ(change_comic_event->command_class,
           std::string("BCS_ChobiCommand_ChangeComicImage"));
  CHECK_EQ(payload_field(change_comic_event, "category")->as_string(),
           std::string("comic"));
  CHECK_EQ(payload_field(change_comic_event, "image")->as_string(),
           std::string("/Game/Test/Img.Img"));
  CHECK(payload_field(change_comic_event, "full_mode")->as_bool());
  CHECK_EQ(payload_field(change_comic_event, "transition")->as_string(),
           std::string("CrossFade"));
  CHECK(std::fabs(payload_field(change_comic_event, "duration")->as_double() -
                  0.8) < 1e-9);
  CHECK(payload_field(change_comic_event, "wait")->as_bool());
  CHECK(change_comic_event->payload.find("properties") != nullptr);
  CHECK(change_comic_event->payload.find("properties")->find("Image") !=
        nullptr);
  CHECK(std::fabs(change_comic_event->payload.find("properties")
                      ->find("Duration")
                      ->as_double() -
                  0.8) < 1e-9);

  const OutputEvent* generic_event = find_event(vm, "bp_hidecoinui");
  REQUIRE(generic_event != nullptr);
  CHECK_EQ(generic_event->command_class,
           std::string("BP_ChobiCommand_HideCoinUI_C"));
  CHECK_EQ(payload_field(generic_event, "category")->as_string(),
           std::string("ui"));
  CHECK(payload_field(generic_event, "schema_mapped") == nullptr);
  CHECK(payload_field(generic_event, "program_package") != nullptr);
  CHECK(payload_field(generic_event, "step_count") != nullptr);
  CHECK(generic_event->payload.find("properties") != nullptr);
  CHECK(generic_event->payload.find("properties")
            ->find("RequiredContextClass") != nullptr);

  const OutputEvent* log_event = find_event(vm, "log");
  REQUIRE(log_event != nullptr);
  CHECK_EQ(log_verbosity(*log_event), std::string("V"));
  const OutputEvent* call_event = find_event(vm, "call_function");
  REQUIRE(call_event != nullptr);
  CHECK_EQ(payload_field(call_event, "function_name")->as_string(),
           std::string("PlayVanish"));
  const OutputEvent* search_event = find_event(vm, "start_search_mode");
  REQUIRE(search_event != nullptr);
  CHECK(payload_field(search_event, "win")->as_bool());
  CHECK(!payload_field(search_event, "event_scene")->as_bool());
}

TEST_CASE("story.all_decoded_classes_dispatch_coverage") {
  const dg::save::Result<ScriptLibrary>& result = decoded_library_result();
  REQUIRE(result.ok());
  const ScriptLibrary& library = result.value();

  std::set<std::string> command_classes;
  std::set<std::string> condition_classes;
  std::set<std::string> all_classes;
  std::map<std::string, Export> condition_samples;
  for (const Script& script : library.scripts()) {
    for (const Export& export_value : script.exports) {
      all_classes.insert(export_value.class_name);
      const std::string& cls = export_value.class_name;
      if (cls.rfind("CBS_Command_", 0) == 0 ||
          cls.rfind("BCS_ChobiCommand_", 0) == 0 ||
          cls.rfind("BP_ChobiCommand_", 0) == 0) {
        command_classes.insert(cls);
      } else if (cls.find("Condition") != std::string::npos) {
        condition_classes.insert(cls);
        if (condition_samples.find(cls) == condition_samples.end()) {
          condition_samples.emplace(cls, export_value);
        }
      }
    }
  }
  CHECK_EQ(command_classes.size(), std::size_t(173));
  CHECK_EQ(condition_classes.size(), std::size_t(41));
  CHECK_EQ(all_classes.size(), std::size_t(215));
  CHECK(all_classes.count("CBS_ScriptAsset") == 1);

  Builder builder;
  std::vector<int> order;
  for (const std::string& cls : command_classes) {
    order.push_back(builder.add(cls));
  }
  builder.finish("/Game/Test/Coverage", order);
  ScriptLibrary coverage_library;
  REQUIRE(coverage_library.add_script(std::move(builder.script)));

  ScriptVm vm(coverage_library);
  VmStatus status = vm.run("/Game/Test/Coverage");
  int iterations = 0;
  while (status != VmStatus::Finished && status != VmStatus::Fault &&
         iterations < 2000) {
    ++iterations;
    switch (status) {
      case VmStatus::WaitingAdvance:
        status = vm.advance();
        break;
      case VmStatus::WaitingTimer:
        status = vm.step(1.0);
        break;
      case VmStatus::WaitingExternal:
        status = vm.resume_external();
        break;
      case VmStatus::WaitingChoice:
        status = vm.choose(1);
        break;
      case VmStatus::Running:
        status = vm.step(0.0);
        break;
      default:
        break;
    }
  }
  CHECK(!vm.faulted());
  CHECK_EQ(static_cast<int>(status), static_cast<int>(VmStatus::Finished));
  CHECK_EQ(vm.executed_command_count(), uint64_t(173));
  CHECK(vm.diagnostics().size() > 0);

  std::set<std::string> emitted_classes;
  std::set<std::string> generic_classes;
  std::set<std::string> typed_event_classes;
  for (const OutputEvent& event : vm.events()) {
    if (event.command_class.empty()) {
      continue;
    }
    emitted_classes.insert(event.command_class);
    if (event.kind == "command") {
      generic_classes.insert(event.command_class);
    } else {
      typed_event_classes.insert(event.command_class);
    }
  }
  const std::set<std::string> control_no_event = {
      "CBS_Command_Comment", "CBS_Command_Label", "CBS_Command_Case",
      "CBS_Command_Weight"};
  std::set<std::string> typed_all = typed_event_classes;
  for (const std::string& cls : control_no_event) {
    typed_all.insert(cls);
    CHECK(command_classes.count(cls) == 1);
  }
  // All 173 command classes are recovered: 169 emit typed events (including the
  // 4 BP classes via bp_* events) and 4 silent controls emit none.
  CHECK(generic_classes.empty());
  CHECK_EQ(typed_event_classes.size(), std::size_t(169));
  CHECK_EQ(typed_all.size(), std::size_t(173));
  CHECK_EQ(emitted_classes.size(), std::size_t(169));
  for (const std::string& cls : command_classes) {
    CHECK(typed_all.count(cls) == 1);
  }

  int evaluated = 0;
  ConditionContext context;
  context.evaluator = [](const std::string& class_name,
                         const Json&) -> std::optional<bool> {
    if (class_name.rfind("BCS_ChobiCondition_", 0) == 0) {
      return true;
    }
    return std::nullopt;
  };
  for (const std::string& cls : condition_classes) {
    const Export& sample = condition_samples.at(cls);
    Export test_export = sample;
    std::string error;
    bool expected = true;
    if (cls == "CBS_Condition_ArgBool") {
      test_export = make_export(cls, make_props({{"Key", Json("CoverageKey")}}));
      context.set_bool("CoverageKey", true);
    } else if (cls == "CBS_Condition_ArgInt") {
      test_export = make_export(
          cls, make_props({{"Key", Json("CoverageInt")}, {"Value", Json(5)}}));
      context.set_int("CoverageInt", 5);
    } else if (cls == "CBS_Condition_ResultIndex") {
      test_export = make_export(cls, make_props({{"Value", Json(4)}}));
      context.result_index = 4;
    } else if (cls == "BCS_ChobiCondition_DemoBuild") {
      expected = property_bool(test_export, "bNegate", false);
    } else {
      expected = !property_bool(test_export, "bNegate", false);
    }
    const bool actual = evaluate_condition(test_export, context, &error);
    CHECK_EQ(actual, expected);
    CHECK(error.empty());
    ++evaluated;
  }
  CHECK_EQ(evaluated, 41);
}

TEST_CASE("story.typed_command_catalog_and_descriptor_table") {
  const dg::save::Result<Json>& catalog_result =
      command_handler_catalog_result();
  REQUIRE(catalog_result.ok());
  const Json& catalog = catalog_result.value();
  REQUIRE(catalog.is_object());

  const Json* schema = catalog.find("schema");
  REQUIRE(schema != nullptr);
  CHECK_EQ(schema->as_string(),
           std::string("dgps4.event_command_handlers/1"));
  const Json* summary = catalog.find("summary");
  REQUIRE(summary != nullptr);
  REQUIRE(summary->is_object());
  const Json* before = summary->find("before_r27");
  const Json* after = summary->find("after_r27");
  REQUIRE(before != nullptr && before->is_object());
  REQUIRE(after != nullptr && after->is_object());
  auto summary_int = [](const Json& group, const char* key) -> int64_t {
    const Json* value = group.find(key);
    return value != nullptr && value->is_integer() ? value->as_int() : -1;
  };
  CHECK_EQ(summary_int(*before, "typed_event_classes"), int64_t(37));
  CHECK_EQ(summary_int(*before, "silent_control_classes"), int64_t(4));
  CHECK_EQ(summary_int(*before, "typed_classes_total"), int64_t(41));
  CHECK_EQ(summary_int(*before, "generic_classes"), int64_t(132));
  CHECK_EQ(summary_int(*before, "generic_exports"), int64_t(741));
  CHECK_EQ(summary_int(*after, "typed_event_classes"), int64_t(165));
  CHECK_EQ(summary_int(*after, "silent_control_classes"), int64_t(4));
  CHECK_EQ(summary_int(*after, "typed_classes_total"), int64_t(169));
  CHECK_EQ(summary_int(*after, "r27_new_typed_classes"), int64_t(128));
  CHECK_EQ(summary_int(*after, "r27_new_typed_exports"), int64_t(724));
  CHECK_EQ(summary_int(*after, "r27_new_typed_fields"), int64_t(285));
  CHECK_EQ(summary_int(*after, "generic_unknown_classes"), int64_t(4));
  CHECK_EQ(summary_int(*after, "generic_unknown_exports"), int64_t(17));

  const Json* classes_json = catalog.find("classes");
  REQUIRE(classes_json != nullptr);
  REQUIRE(classes_json->is_object());
  const auto& classes = classes_json->as_object();
  CHECK_EQ(classes.size(), std::size_t(173));

  int typed_events = 0;
  int silent_controls = 0;
  int r27_typed = 0;
  int generic_unknown = 0;
  int total_exports = 0;
  for (const auto& item : classes) {
    const std::string& cls = item.first;
    const Json& entry = item.second;
    const Json* origin = entry.find("origin");
    const Json* status = entry.find("status");
    const Json* decoded_exports = entry.find("decoded_exports");
    REQUIRE(origin != nullptr && origin->is_string());
    REQUIRE(status != nullptr && status->is_string());
    REQUIRE(decoded_exports != nullptr && decoded_exports->is_integer());
    total_exports += static_cast<int>(decoded_exports->as_int());
    const std::string origin_text = origin->as_string();
    const std::string status_text = status->as_string();
    if (status_text == "typed_event") {
      ++typed_events;
      if (origin_text == "r27") {
        ++r27_typed;
        const Json* mapped = entry.find("schema_mapped");
        const Json* fields = entry.find("fields");
        const Json* evidence = entry.find("evidence");
        const Json* event_kind = entry.find("event_kind");
        REQUIRE(mapped != nullptr && mapped->is_bool());
        REQUIRE(fields != nullptr && fields->is_array());
        REQUIRE(evidence != nullptr && evidence->is_string());
        REQUIRE(event_kind != nullptr && event_kind->is_string());
        CHECK(mapped->as_bool());
        CHECK(event_kind->as_string() != "command");
        CHECK(!evidence->as_string().empty());
        std::set<std::string> targets;
        for (const Json& field : fields->as_array()) {
          const Json* source = field.find("source");
          const Json* target = field.find("target");
          REQUIRE(source != nullptr && target != nullptr);
          CHECK(!source->as_string().empty());
          CHECK(!target->as_string().empty());
          CHECK(targets.insert(target->as_string()).second);
        }
      }
    } else if (status_text == "silent_control") {
      ++silent_controls;
    } else if (status_text == "generic_unknown") {
      ++generic_unknown;
      CHECK_EQ(origin_text, std::string("r27"));
      const Json* reason = entry.find("reason");
      const Json* fields = entry.find("fields");
      REQUIRE(reason != nullptr && reason->is_string());
      REQUIRE(fields != nullptr && fields->is_array());
      CHECK(!reason->as_string().empty());
      CHECK(fields->empty());
    } else {
      CHECK(false);
    }
    CHECK(!cls.empty());
  }
  CHECK_EQ(typed_events, 165);
  CHECK_EQ(silent_controls, 4);
  CHECK_EQ(r27_typed, 128);
  CHECK_EQ(generic_unknown, 4);
  CHECK_EQ(total_exports, 6054);

  auto normalization_name = [](FieldNormalization normalization) {
    switch (normalization) {
      case FieldNormalization::Raw:
        return "raw";
      case FieldNormalization::StructSummary:
        return "struct_summary";
      case FieldNormalization::Text:
        return "text";
      case FieldNormalization::EnumSuffix:
        return "enum_suffix";
    }
    return "";
  };

  std::size_t handler_count = 0;
  const CommandHandlerSpec* handlers = command_handlers(handler_count);
  REQUIRE(handlers != nullptr);
  CHECK_EQ(handler_count, std::size_t(132));
  std::set<std::string> table_classes;
  int table_typed = 0;
  int table_generic = 0;
  for (std::size_t i = 0; i < handler_count; ++i) {
    const CommandHandlerSpec& handler = handlers[i];
    REQUIRE(handler.class_name != nullptr);
    REQUIRE(handler.event_kind != nullptr);
    REQUIRE(handler.category != nullptr);
    REQUIRE(handler.reason != nullptr);
    table_classes.insert(handler.class_name);
    const auto it = classes.find(handler.class_name);
    CHECK(it != classes.end());
    if (it == classes.end()) {
      continue;
    }
    const Json& entry = it->second;
    const Json* event_kind = entry.find("event_kind");
    const Json* category = entry.find("category");
    const Json* status = entry.find("status");
    REQUIRE(event_kind != nullptr && event_kind->is_string());
    REQUIRE(category != nullptr && category->is_string());
    REQUIRE(status != nullptr && status->is_string());
    CHECK_EQ(std::string(handler.event_kind), event_kind->as_string());
    CHECK_EQ(std::string(handler.category), category->as_string());
    const bool manifest_typed = status->as_string() == "typed_event";
    CHECK_EQ(handler.typed, manifest_typed);
    const CommandHandlerSpec* found = find_command_handler(handler.class_name);
    CHECK(found == &handlers[i]);
    if (handler.typed) {
      ++table_typed;
      const Json* fields = entry.find("fields");
      REQUIRE(fields != nullptr && fields->is_array());
      CHECK_EQ(handler.field_count, fields->size());
      const CommandFieldSpec* field_specs = command_fields(handler);
      REQUIRE(field_specs != nullptr);
      const std::size_t shared = std::min(handler.field_count, fields->size());
      for (std::size_t j = 0; j < shared; ++j) {
        const Json& field = fields->as_array()[j];
        const Json* source = field.find("source");
        const Json* target = field.find("target");
        const Json* normalization = field.find("normalization");
        REQUIRE(source != nullptr && target != nullptr &&
                normalization != nullptr);
        CHECK_EQ(std::string(field_specs[j].property),
                 source->as_string());
        CHECK_EQ(std::string(field_specs[j].field), target->as_string());
        CHECK_EQ(std::string(normalization_name(field_specs[j].normalization)),
                 normalization->as_string());
      }
    } else {
      ++table_generic;
      CHECK_EQ(std::string(handler.event_kind), std::string("command"));
      CHECK_EQ(std::string(handler.category), std::string("unknown"));
      CHECK_EQ(handler.field_count, std::size_t(0));
      const Json* reason = entry.find("reason");
      REQUIRE(reason != nullptr && reason->is_string());
      CHECK_EQ(std::string(handler.reason), reason->as_string());
    }
  }
  CHECK_EQ(table_typed, 128);
  CHECK_EQ(table_generic, 4);
  CHECK_EQ(table_classes.size(), std::size_t(132));
  for (const auto& item : classes) {
    const Json* origin = item.second.find("origin");
    if (origin != nullptr && origin->as_string() == "r27") {
      CHECK(table_classes.count(item.first) == 1);
    }
  }
  CHECK(find_command_handler("CBS_Command_Log") == nullptr);
  CHECK(find_command_handler("BCS_ChobiCommand_Dialogue") == nullptr);
  CHECK(find_command_handler("BP_ChobiCommand_Unlisted_C") == nullptr);
}

TEST_CASE("story.typed_commands_synthetic_per_class") {
  const dg::save::Result<Json>& catalog_result =
      command_handler_catalog_result();
  REQUIRE(catalog_result.ok());
  const Json* classes_json = catalog_result.value().find("classes");
  REQUIRE(classes_json != nullptr && classes_json->is_object());

  int tested = 0;
  for (const auto& item : classes_json->as_object()) {
    const std::string& cls = item.first;
    const Json& entry = item.second;
    const Json* origin = entry.find("origin");
    const Json* status = entry.find("status");
    REQUIRE(origin != nullptr && status != nullptr);
    if (origin->as_string() != "r27" ||
        status->as_string() != "typed_event") {
      continue;
    }
    const Json* event_kind_json = entry.find("event_kind");
    const Json* category_json = entry.find("category");
    const Json* fields_json = entry.find("fields");
    REQUIRE(event_kind_json != nullptr && category_json != nullptr &&
            fields_json != nullptr);
    REQUIRE(fields_json->is_array());
    const std::string event_kind = event_kind_json->as_string();
    const std::string category = category_json->as_string();
    Json::Object properties_object;
    std::size_t field_index = 0;
    for (const Json& field : fields_json->as_array()) {
      const Json* source = field.find("source");
      REQUIRE(source != nullptr);
      CHECK(properties_object
                .emplace(source->as_string(),
                         synthetic_field_value(field, field_index))
                .second);
      ++field_index;
    }
    const Json properties(std::move(properties_object));
    Builder builder;
    const int command_id = builder.add(cls, properties);
    const std::string path = "/Game/Test/Synthetic/" + cls;
    builder.finish(path, {command_id});
    ScriptLibrary library;
    REQUIRE(library.add_script(std::move(builder.script)));
    ScriptVm vm(library);
    const double expected_wait = independent_wait_duration(properties);
    const VmStatus run_status = vm.run(path);
    CHECK(!has_event(vm, "command"));
    const OutputEvent* typed_event = find_event(vm, event_kind);
    CHECK(typed_event != nullptr);
    if (typed_event != nullptr) {
      CHECK_EQ(typed_event->command_class, cls);
      CHECK_EQ(typed_event->kind, event_kind);
      const Json* category_value = payload_field(typed_event, "category");
      CHECK(category_value != nullptr && category_value->is_string());
      if (category_value != nullptr && category_value->is_string()) {
        CHECK_EQ(category_value->as_string(), category);
      }
      const Json* class_name = payload_field(typed_event, "class_name");
      CHECK(class_name != nullptr && class_name->is_string());
      if (class_name != nullptr && class_name->is_string()) {
        CHECK_EQ(class_name->as_string(), cls);
      }
      check_typed_event_payload(dg_ctx, *typed_event, properties,
                                *fields_json);
    }
    if (expected_wait > 0.0) {
      CHECK(run_status == VmStatus::WaitingTimer);
      CHECK(std::fabs(vm.timer_remaining() - expected_wait) < 1e-9);
      if (run_status == VmStatus::WaitingTimer) {
        CHECK(vm.step(expected_wait) == VmStatus::Finished);
      }
    } else {
      CHECK(run_status == VmStatus::Finished);
    }
    ++tested;
  }
  CHECK_EQ(tested, 128);
}

TEST_CASE("story.typed_commands_replay_decoded_exports_per_class") {
  const dg::save::Result<ScriptLibrary>& library_result =
      decoded_library_result();
  REQUIRE(library_result.ok());
  const dg::save::Result<Json>& catalog_result =
      command_handler_catalog_result();
  REQUIRE(catalog_result.ok());
  const Json* classes_json = catalog_result.value().find("classes");
  REQUIRE(classes_json != nullptr && classes_json->is_object());

  std::map<std::string, const Export*> first_exports;
  for (const Script& script : library_result.value().scripts()) {
    for (const Export& export_value : script.exports) {
      if (first_exports.find(export_value.class_name) ==
          first_exports.end()) {
        first_exports.emplace(export_value.class_name, &export_value);
      }
    }
  }

  int replayed = 0;
  std::set<std::string> replayed_classes;
  for (const auto& item : classes_json->as_object()) {
    const std::string& cls = item.first;
    const Json& entry = item.second;
    const Json* origin = entry.find("origin");
    const Json* status = entry.find("status");
    REQUIRE(origin != nullptr && status != nullptr);
    if (origin->as_string() != "r27" ||
        status->as_string() != "typed_event") {
      continue;
    }
    const Json* event_kind_json = entry.find("event_kind");
    const Json* category_json = entry.find("category");
    const Json* fields_json = entry.find("fields");
    REQUIRE(event_kind_json != nullptr && category_json != nullptr &&
            fields_json != nullptr);
    REQUIRE(fields_json->is_array());
    const std::string event_kind = event_kind_json->as_string();
    const std::string category = category_json->as_string();
    const auto export_it = first_exports.find(cls);
    CHECK(export_it != first_exports.end());
    if (export_it == first_exports.end()) {
      continue;
    }
    const Export& decoded_export = *export_it->second;
    Builder builder;
    const int command_id =
        builder.add(cls, decoded_export.properties);
    const std::string path = "/Game/Test/Replay/" + cls;
    builder.finish(path, {command_id});
    ScriptLibrary library;
    REQUIRE(library.add_script(std::move(builder.script)));
    ScriptVm vm(library);
    VmStatus vm_status = vm.run(path);
    int timer_steps = 0;
    while (vm_status == VmStatus::WaitingTimer && timer_steps < 8) {
      vm_status = vm.step(vm.timer_remaining() > 0.0
                              ? vm.timer_remaining()
                              : 1.0);
      ++timer_steps;
    }
    CHECK(vm_status == VmStatus::Finished);
    const OutputEvent* typed_event = find_event(vm, event_kind);
    CHECK(typed_event != nullptr);
    if (typed_event != nullptr) {
      CHECK_EQ(typed_event->command_class, cls);
      CHECK_NE(typed_event->kind, std::string("command"));
      const Json* category_value = payload_field(typed_event, "category");
      CHECK(category_value != nullptr && category_value->is_string());
      if (category_value != nullptr && category_value->is_string()) {
        CHECK_EQ(category_value->as_string(), category);
      }
      const Json* class_name = payload_field(typed_event, "class_name");
      CHECK(class_name != nullptr && class_name->is_string());
      if (class_name != nullptr && class_name->is_string()) {
        CHECK_EQ(class_name->as_string(), cls);
      }
      check_typed_event_payload(dg_ctx, *typed_event,
                                decoded_export.properties, *fields_json);
    }
    ++replayed;
    replayed_classes.insert(cls);
  }
  CHECK_EQ(replayed, 128);
  CHECK_EQ(replayed_classes.size(), std::size_t(128));
}

TEST_CASE("story.typed_command_waits_unknown_generic_and_real_wait_export") {
  {
    Builder builder;
    const int command_id = builder.add(
        "BCS_ChobiCommand_ChangeComicImage",
        make_props({{"Image", instanced_path("/Game/Test/Img.Img")},
                    {"Duration", Json(2.0)},
                    {"Wait", Json(false)}}));
    builder.finish("/Game/Test/S_TypedWaitFalse", {command_id});
    ScriptLibrary library;
    REQUIRE(library.add_script(std::move(builder.script)));
    ScriptVm vm(library);
    CHECK(vm.run("/Game/Test/S_TypedWaitFalse") == VmStatus::Finished);
    const OutputEvent* event = find_event(vm, "change_comic_image");
    REQUIRE(event != nullptr);
    CHECK(std::fabs(payload_field(event, "duration")->as_double() - 2.0) <
          1e-9);
    CHECK(!payload_field(event, "wait")->as_bool());
  }
  {
    Builder builder;
    const int command_id = builder.add(
        "BCS_ChobiCommand_ShowEnding",
        make_props({{"Image", instanced_path("/Game/Test/Ending.Img")},
                    {"Heading", ftext("END_H")},
                    {"FadeSeconds", Json(0.75)},
                    {"MaxWaitSeconds", Json(3.0)},
                    {"Wait", Json(true)}}));
    builder.finish("/Game/Test/S_TypedWaitPriority", {command_id});
    ScriptLibrary library;
    REQUIRE(library.add_script(std::move(builder.script)));
    ScriptVm vm(library);
    CHECK(vm.run("/Game/Test/S_TypedWaitPriority") ==
          VmStatus::WaitingTimer);
    CHECK(std::fabs(vm.timer_remaining() - 0.75) < 1e-9);
    REQUIRE(find_event(vm, "show_ending") != nullptr);
    CHECK(vm.step(0.75) == VmStatus::Finished);
  }
  {
    Builder builder;
    const int command_id = builder.add(
        "BCS_ChobiCommand_HideSubLevel",
        make_props({{"Level", instanced_path("/Game/Test/Map/Sub")},
                    {"Wait", Json(true)},
                    {"MaxWaitSeconds", Json(1.25)}}));
    builder.finish("/Game/Test/S_TypedMaxWait", {command_id});
    ScriptLibrary library;
    REQUIRE(library.add_script(std::move(builder.script)));
    ScriptVm vm(library);
    CHECK(vm.run("/Game/Test/S_TypedMaxWait") == VmStatus::WaitingTimer);
    CHECK(std::fabs(vm.timer_remaining() - 1.25) < 1e-9);
    const OutputEvent* event = find_event(vm, "hide_sub_level");
    REQUIRE(event != nullptr);
    CHECK_EQ(payload_field(event, "level")->as_string(),
             std::string("/Game/Test/Map/Sub"));
    CHECK(vm.step(1.25) == VmStatus::Finished);
  }
  {
    Builder builder;
    const int command_id = builder.add(
        "BCS_ChobiCommand_HideComicBlackOut",
        make_props({{"Duration", Json(0.0)}, {"Wait", Json(true)}}));
    builder.finish("/Game/Test/S_TypedZeroDuration", {command_id});
    ScriptLibrary library;
    REQUIRE(library.add_script(std::move(builder.script)));
    ScriptVm vm(library);
    CHECK(vm.run("/Game/Test/S_TypedZeroDuration") == VmStatus::Finished);
    CHECK(find_event(vm, "hide_comic_black_out") != nullptr);
  }
  {
    const dg::save::Result<ScriptLibrary>& result =
        decoded_library_result();
    REQUIRE(result.ok());
    const Script* script = result.value().find(
        "/Game/Bacchus/EventScript/Event/EVENT_090/CS_EVENT_090_00");
    REQUIRE(script != nullptr);
    const Export* export18 = script->find_export(18);
    const Export* export19 = script->find_export(19);
    REQUIRE(export18 != nullptr);
    REQUIRE(export19 != nullptr);
    CHECK_EQ(export18->class_name,
             std::string("BCS_ChobiCommand_HideComicBlackOut"));
    CHECK_EQ(export19->class_name,
             std::string("BCS_ChobiCommand_HideComicBlackOut"));

    Builder builder;
    const int command_id =
        builder.add(export18->class_name, export18->properties);
    builder.finish("/Game/Test/S_RealHideComicWait", {command_id});
    ScriptLibrary library;
    REQUIRE(library.add_script(std::move(builder.script)));
    ScriptVm vm(library);
    const double expected_duration =
        property_number(*export18, "Duration", 0.0);
    CHECK(vm.run("/Game/Test/S_RealHideComicWait") ==
          VmStatus::WaitingTimer);
    CHECK(std::fabs(vm.timer_remaining() - expected_duration) < 1e-9);
    const OutputEvent* event = find_event(vm, "hide_comic_black_out");
    REQUIRE(event != nullptr);
    CHECK(std::fabs(payload_field(event, "duration")->as_double() -
                    expected_duration) < 1e-9);
    CHECK(payload_field(event, "wait")->as_bool());
    CHECK(vm.step(vm.timer_remaining()) == VmStatus::Finished);

    Builder builder19;
    const int command19 =
        builder19.add(export19->class_name, export19->properties);
    builder19.finish("/Game/Test/S_RealHideComicWaitNoDuration",
                     {command19});
    ScriptLibrary library19;
    REQUIRE(library19.add_script(std::move(builder19.script)));
    ScriptVm vm19(library19);
    CHECK(vm19.run("/Game/Test/S_RealHideComicWaitNoDuration") ==
          VmStatus::Finished);
    const OutputEvent* event19 = find_event(vm19, "hide_comic_black_out");
    REQUIRE(event19 != nullptr);
    CHECK(payload_field(event19, "wait")->as_bool());
    CHECK(payload_field(event19, "duration") == nullptr);
  }

  const dg::save::Result<Json>& catalog_result =
      command_handler_catalog_result();
  REQUIRE(catalog_result.ok());
  const Json* classes_json = catalog_result.value().find("classes");
  REQUIRE(classes_json != nullptr && classes_json->is_object());
  // The legacy handler catalog still lists the 4 BP classes as generic_unknown,
  // but the recovered p09 VM dispatches them to handle_bp_command before the
  // table lookup and emits typed bp_* events with no unknown_commands.
  int recovered_bp_count = 0;
  for (const auto& item : classes_json->as_object()) {
    const Json& entry = item.second;
    const Json* status = entry.find("status");
    REQUIRE(status != nullptr);
    if (status->as_string() != "generic_unknown") {
      continue;
    }
    const std::string cls = item.first;
    CHECK(cls.rfind("BP_ChobiCommand_", 0) == 0);
    const Json properties = make_props(
        {{"RequiredContextClass", Json("SyntheticUnknown")},
         {"ProbeValue", Json(1.25)}});
    Builder builder;
    const int command_id = builder.add(cls, properties);
    const std::string path = "/Game/Test/RecoveredBP/" + cls;
    builder.finish(path, {command_id});
    ScriptLibrary library;
    REQUIRE(library.add_script(std::move(builder.script)));
    ScriptVm vm(library);
    VmStatus st = vm.run(path);
    int guard = 0;
    while (st == VmStatus::WaitingTimer && guard++ < 16) {
      st = vm.step(vm.timer_remaining() > 0.0 ? vm.timer_remaining() : 1.0);
    }
    CHECK(st == VmStatus::Finished);
    CHECK_EQ(vm.unknown_command_count(), uint64_t(0));
    const OutputEvent* event = nullptr;
    for (const OutputEvent& candidate : vm.events()) {
      if (candidate.command_class == cls &&
          candidate.kind.rfind("bp_", 0) == 0) {
        event = &candidate;
        break;
      }
    }
    REQUIRE(event != nullptr);
    CHECK(find_event(vm, "command") == nullptr);
    CHECK_EQ(payload_field(event, "category")->as_string(),
             std::string("ui"));
    CHECK(event->payload.find("schema_mapped") == nullptr);
    const Json* raw_properties = payload_field(event, "properties");
    CHECK(raw_properties != nullptr);
    if (raw_properties != nullptr) {
      CHECK(json_equal(*raw_properties, properties));
    }
    ++recovered_bp_count;
  }
  CHECK_EQ(recovered_bp_count, 4);
  {
    Builder builder;
    const int command_id = builder.add(
        "BP_ChobiCommand_NotInCatalog_C",
        make_props({{"Duration", Json(0.35)}, {"Wait", Json(true)}}));
    builder.finish("/Game/Test/S_GenericFallbackWait", {command_id});
    ScriptLibrary library;
    REQUIRE(library.add_script(std::move(builder.script)));
    ScriptVm vm(library);
    CHECK(vm.run("/Game/Test/S_GenericFallbackWait") ==
          VmStatus::WaitingTimer);
    CHECK(std::fabs(vm.timer_remaining() - 0.35) < 1e-9);
    const OutputEvent* event = find_event(vm, "command");
    REQUIRE(event != nullptr);
    // p70: unlisted command classes are explicit unknowns too.
    const Json* category = payload_field(event, "category");
    CHECK(category != nullptr && category->is_string() &&
          category->as_string() == "unknown");
    const Json* schema_mapped = payload_field(event, "schema_mapped");
    CHECK(schema_mapped != nullptr && schema_mapped->is_bool() &&
          !schema_mapped->as_bool());
    const Json* unknown_reason = payload_field(event, "unknown_reason");
    CHECK(unknown_reason != nullptr && unknown_reason->is_string() &&
          !unknown_reason->as_string().empty());
    CHECK_EQ(vm.unknown_command_count(), uint64_t(1));
    CHECK(vm.step(0.35) == VmStatus::Finished);
  }
}

namespace {

struct SmokeSummary {
  int finished = 0;
  int faulted = 0;
  int stuck = 0;
  std::size_t events = 0;
  std::size_t commands = 0;
  std::size_t diagnostics = 0;
  // Order-independent (XOR) combination of per-script FNV-1a trace hashes.
  uint64_t trace_hash = 0;
};

SmokeSummary run_decoded_library_smoke(const ScriptLibrary& library,
                                       const std::vector<std::string>& order) {
  SmokeSummary summary;
  for (const std::string& asset_path : order) {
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
    if (status == VmStatus::Finished) {
      ++summary.finished;
    } else if (status == VmStatus::Fault) {
      ++summary.faulted;
    } else {
      ++summary.stuck;
    }
    summary.events += vm.events().size();
    summary.commands += static_cast<std::size_t>(vm.executed_command_count());
    summary.diagnostics += vm.diagnostics().size();
    uint64_t script_hash = 1469598103934665603ULL;
    script_hash = fnv1a_update(script_hash, asset_path);
    script_hash = fnv1a_update(script_hash, status_name(status));
    for (const OutputEvent& event : vm.events()) {
      script_hash = fnv1a_update(script_hash, event.kind);
      script_hash = fnv1a_update(script_hash, event.command_class);
      script_hash = fnv1a_update(script_hash, event.command_name);
      script_hash = fnv1a_update(script_hash,
                                 std::to_string(event.export_index));
      script_hash =
          fnv1a_update(script_hash, dg::save::dump_json(event.payload, false));
    }
    summary.trace_hash ^= script_hash;
  }
  return summary;
}

}  // namespace

TEST_CASE("story.decoded_library_smoke_executes_all_scripts") {
  const dg::save::Result<ScriptLibrary>& result = decoded_library_result();
  REQUIRE(result.ok());
  const ScriptLibrary& library = result.value();

  std::vector<std::string> order;
  order.reserve(library.scripts().size());
  for (const Script& script : library.scripts()) {
    order.push_back(script.asset_path);
  }
  // The VM trace must be independent of the library enumeration order.
  std::vector<std::string> reversed(order.rbegin(), order.rend());

  const SmokeSummary first = run_decoded_library_smoke(library, order);
  CHECK_EQ(first.finished, 126);
  CHECK_EQ(first.faulted, 0);
  CHECK_EQ(first.stuck, 0);
  CHECK_EQ(first.events, std::size_t(3200));
  CHECK_EQ(first.commands, std::size_t(4784));
  CHECK(first.diagnostics > 0);
  CHECK(std::string(status_name(VmStatus::Fault)) == "Fault");

  const SmokeSummary second = run_decoded_library_smoke(library, reversed);
  CHECK_EQ(second.finished, 126);
  CHECK_EQ(second.faulted, 0);
  CHECK_EQ(second.stuck, 0);
  CHECK_EQ(first.trace_hash, second.trace_hash);
}

TEST_CASE("story.determinism_same_seed") {
  Builder builder;
  const int log_a = builder.add(
      "CBS_Command_Log", make_props({{"Verbosity", Json("A")}}));
  const int log_b = builder.add(
      "CBS_Command_Log", make_props({{"Verbosity", Json("B")}}));
  const int weight_a = builder.add(
      "CBS_Command_Weight",
      make_props({{"Weight", Json(1.0)}, {"Commands", builder.refs({log_a})}}));
  const int weight_b = builder.add(
      "CBS_Command_Weight",
      make_props({{"Weight", Json(1.0)}, {"Commands", builder.refs({log_b})}}));
  const int random_id = builder.add(
      "CBS_Command_Random",
      make_props({{"Candidates", builder.refs({weight_a, weight_b})}}));
  builder.finish("/Game/Test/S_Determinism", {random_id});
  ScriptLibrary library;
  REQUIRE(library.add_script(std::move(builder.script)));

  auto trace_for_seed = [&library, &dg_ctx](uint64_t seed) {
    VmConfig config;
    config.random_seed = seed;
    ScriptVm vm(library, config);
    CHECK(vm.run("/Game/Test/S_Determinism") == VmStatus::Finished);
    std::vector<std::string> trace;
    for (const OutputEvent& event : vm.events()) {
      trace.push_back(event.kind + "|" + event.command_class + "|" +
                      dg::save::dump_json(event.payload, false));
    }
    return trace;
  };

  const std::vector<std::string> first_trace = trace_for_seed(42);
  const std::vector<std::string> second_trace = trace_for_seed(42);
  CHECK(first_trace == second_trace);
  CHECK(!first_trace.empty());

  std::set<int64_t> chosen;
  for (uint64_t seed = 100; seed < 132; ++seed) {
    VmConfig config;
    config.random_seed = seed;
    ScriptVm vm(library, config);
    CHECK(vm.run("/Game/Test/S_Determinism") == VmStatus::Finished);
    const OutputEvent* random_event = find_event(vm, "random");
    REQUIRE(random_event != nullptr);
    chosen.insert(payload_field(random_event, "selected_index")->as_int());
  }
  CHECK(chosen.size() >= 2);
}

TEST_CASE("story.bundle_verifies_packaged_scripts") {
  const std::string bundle_path =
      story_source_path("analysis/gameplay/story_bundle.json");
  const std::string index_path =
      story_source_path("analysis/gameplay/story_index.json");
  const BundleReport report =
      verify_story_bundle_file(bundle_path, index_path);
  CHECK(report.ok);
  CHECK(report.errors.empty());
  CHECK_EQ(report.schema, std::string("dgps4.story_bundle/1"));
  CHECK(report.bundle_bytes > 0);
  CHECK_EQ(report.bundle_sha256.size(), std::size_t(64));

  CHECK_EQ(report.scripts, std::size_t(126));
  CHECK_EQ(report.nodes, std::size_t(6547));
  CHECK_EQ(report.roots, std::size_t(126));
  CHECK_EQ(report.commands, std::size_t(6054));
  CHECK_EQ(report.conditions, std::size_t(367));
  CHECK_EQ(report.entry_nodes, std::size_t(3057));
  CHECK_EQ(report.properties, std::size_t(6541));
  CHECK_EQ(report.command_classes, std::size_t(173));
  CHECK_EQ(report.specialized_command_classes, std::size_t(41));
  CHECK_EQ(report.typed_event_command_classes, std::size_t(37));
  CHECK_EQ(report.silent_command_classes, std::size_t(4));
  CHECK_EQ(report.generic_command_classes, std::size_t(132));
  CHECK_EQ(report.generic_command_exports, std::size_t(741));
  CHECK_EQ(report.condition_classes, std::size_t(41));
  CHECK_EQ(report.references, std::size_t(6421));
  CHECK_EQ(report.run_script_targets, std::size_t(153));
  CHECK_EQ(report.run_script_targets_resolved, std::size_t(152));
  CHECK_EQ(report.missing_run_script_targets, std::size_t(1));
  CHECK_EQ(report.jump_targets, std::size_t(65));
  CHECK_EQ(report.jump_targets_resolved, std::size_t(65));
  CHECK_EQ(report.localization_refs, std::size_t(1108));
  CHECK_EQ(report.localization_keys, std::size_t(774));
  CHECK_EQ(report.localization_tables, std::size_t(9));
  CHECK_EQ(report.localization_base_refs, std::size_t(1));

  CHECK(report.index_checked);
  CHECK_EQ(report.index_sha256.size(), std::size_t(64));
  CHECK(!report.split_dir_checked);

  CHECK_EQ(report.forward.scripts, std::size_t(126));
  CHECK_EQ(report.forward.finished, 126);
  CHECK_EQ(report.forward.faulted, 0);
  CHECK_EQ(report.forward.stuck, 0);
  CHECK_EQ(report.forward.events, std::size_t(3200));
  CHECK_EQ(report.forward.commands, std::size_t(4784));
  CHECK(report.forward.diagnostics > 0);
  CHECK(report.forward.trace_hash != 0);
  CHECK_EQ(report.reverse.scripts, std::size_t(126));
  CHECK_EQ(report.reverse.finished, 126);
  CHECK_EQ(report.reverse.faulted, 0);
  CHECK_EQ(report.reverse.stuck, 0);
  CHECK_EQ(report.reverse.events, std::size_t(3200));
  CHECK_EQ(report.reverse.commands, std::size_t(4784));
  CHECK_EQ(report.reverse.trace_hash, report.forward.trace_hash);

  // Text-level API verifies the same bundle with and without the index.
  const std::string bundle_text = read_text_file(bundle_path);
  const std::string index_text = read_text_file(index_path);
  REQUIRE(!bundle_text.empty());
  REQUIRE(!index_text.empty());
  const BundleReport from_text =
      verify_story_bundle_text(bundle_text, index_text);
  CHECK(from_text.ok);
  CHECK_EQ(from_text.bundle_sha256, report.bundle_sha256);
  CHECK_EQ(from_text.index_sha256, report.index_sha256);
  CHECK_EQ(from_text.forward.trace_hash, report.forward.trace_hash);
  const BundleReport bundle_only = verify_story_bundle_text(bundle_text);
  CHECK(bundle_only.ok);
  CHECK(!bundle_only.index_checked);
  CHECK(bundle_only.index_sha256.empty());
  CHECK_EQ(bundle_only.forward.trace_hash, report.forward.trace_hash);

  // Every one of the 126 packaged scripts loads and runs to completion on its
  // own; per-script trace hashes combine to the library trace hash.
  dg::save::Result<ScriptLibrary> loaded =
      ScriptLibrary::load_from_file(bundle_path);
  REQUIRE(loaded.ok());
  const ScriptLibrary& library = loaded.value();
  CHECK_EQ(library.size(), std::size_t(126));
  std::size_t finished = 0;
  std::size_t events = 0;
  std::size_t executed_commands = 0;
  uint64_t combined_trace = 0;
  for (const Script& script : library.scripts()) {
    CHECK(script.asset_path.rfind("/Game/Bacchus/EventScript/", 0) == 0);
    const ScriptSmoke smoke = run_script_smoke(library, script.asset_path);
    if (smoke.status == "Finished") {
      ++finished;
    }
    events += smoke.events;
    executed_commands += smoke.commands;
    combined_trace ^= smoke.trace_hash;
  }
  CHECK_EQ(finished, std::size_t(126));
  CHECK_EQ(events, std::size_t(3200));
  CHECK_EQ(executed_commands, std::size_t(4784));
  CHECK_EQ(combined_trace, report.forward.trace_hash);
}

TEST_CASE("story.bundle_rejects_missing_and_malformed_scripts") {
  const std::string bundle_path =
      story_source_path("analysis/gameplay/story_bundle.json");
  const std::string index_path =
      story_source_path("analysis/gameplay/story_index.json");
  const std::string bundle_text = read_text_file(bundle_path);
  const std::string index_text = read_text_file(index_path);
  REQUIRE(!bundle_text.empty());
  REQUIRE(!index_text.empty());

  dg::save::Result<Json> parsed_bundle = dg::save::parse_json(bundle_text);
  REQUIRE(parsed_bundle.ok());
  REQUIRE(parsed_bundle.value().is_object());
  const Json& root = parsed_bundle.value();

  // Truncated JSON is rejected without throwing.
  {
    const BundleReport report = verify_story_bundle_text(
        std::string_view(bundle_text).substr(0, bundle_text.size() / 2));
    CHECK(!report.ok);
    CHECK(has_error_containing(report, "bundle JSON parse error"));
  }

  // Wrong schema and oracle hash mismatches are rejected.
  {
    Json mutated = root;
    mutated.set("schema", Json("dgps4.story_bundle/999"));
    const BundleReport report =
        verify_story_bundle_text(dg::save::dump_json(mutated, false));
    CHECK(!report.ok);
    CHECK(has_error_containing(report, "bundle schema must be"));
  }
  {
    Json mutated = root;
    Json source = *mutated.find("source");
    source.set("decoded_sha256", Json(std::string(64, '0')));
    mutated.set("source", std::move(source));
    const BundleReport report =
        verify_story_bundle_text(dg::save::dump_json(mutated, false));
    CHECK(!report.ok);
    CHECK(has_error_containing(report, "source.decoded_sha256 mismatch"));
  }

  // Missing script: drop one asset from the package.
  {
    Json mutated = root;
    Json::Array assets = mutated.find("assets")->as_array();
    REQUIRE(assets.size() == 126);
    assets.erase(assets.begin());
    mutated.set("assets", Json(std::move(assets)));
    const BundleReport report =
        verify_story_bundle_text(dg::save::dump_json(mutated, false));
    CHECK(!report.ok);
    CHECK(has_error_containing(report, "valid asset entries 125 != 126"));
    CHECK(has_error_containing(report, "library script count 125 != 126"));
    CHECK(has_error_containing(report, "computed scripts = 125, expected 126"));
  }

  // Malformed script: empty export list is rejected by the runtime loader.
  {
    Json mutated = root;
    Json::Array assets = mutated.find("assets")->as_array();
    REQUIRE(assets.size() == 126);
    Json first = assets.front();
    first.set("exports", Json::array());
    assets.front() = std::move(first);
    mutated.set("assets", Json(std::move(assets)));
    const BundleReport report =
        verify_story_bundle_text(dg::save::dump_json(mutated, false));
    CHECK(!report.ok);
    CHECK(has_error_containing(report, "ScriptLibrary load failed"));
  }

  // Malformed identifier: wrong root node id for an otherwise valid script.
  {
    Json mutated = root;
    Json::Array assets = mutated.find("assets")->as_array();
    REQUIRE(assets.size() == 126);
    Json first = assets.front();
    first.set("root_node", Json("cs_missing#999"));
    assets.front() = std::move(first);
    mutated.set("assets", Json(std::move(assets)));
    const BundleReport report =
        verify_story_bundle_text(dg::save::dump_json(mutated, false));
    CHECK(!report.ok);
    CHECK(has_error_containing(report, "root_node mismatch"));
  }

  // Tampered index (bundle sha256 mismatch) is rejected.
  {
    dg::save::Result<Json> parsed_index = dg::save::parse_json(index_text);
    REQUIRE(parsed_index.ok());
    REQUIRE(parsed_index.value().is_object());
    Json mutated_index = parsed_index.value();
    REQUIRE(mutated_index.find("bundle") != nullptr);
    Json bundle_ref = *mutated_index.find("bundle");
    bundle_ref.set("sha256", Json(std::string(64, '0')));
    mutated_index.set("bundle", std::move(bundle_ref));
    const BundleReport report = verify_story_bundle_text(
        bundle_text, dg::save::dump_json(mutated_index, false));
    CHECK(!report.ok);
    CHECK(has_error_containing(report, "index.bundle.sha256 mismatch"));
  }

  // Missing bundle file is reported cleanly.
  {
    const BundleReport report = verify_story_bundle_file(
        story_source_path("analysis/gameplay/does_not_exist.json"));
    CHECK(!report.ok);
    CHECK(has_error_containing(report, "cannot read bundle file"));
  }
}
