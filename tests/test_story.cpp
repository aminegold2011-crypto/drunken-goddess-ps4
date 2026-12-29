#include "dg/story/bundle.hpp"
#include "dg/story/script.hpp"
#include "dg/story/vm.hpp"

#include <cmath>
#include <cstdint>
#include <fstream>
#include <map>
#include <sstream>
#include <optional>
#include <set>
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
    CHECK(!payload_field(random_event, "uniform_fallback")->as_bool());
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

  config.random_seed = 777;
  ScriptVm first(library, config);
  CHECK(first.run("/Game/Test/S_RandomUniform") == VmStatus::Finished);
  const OutputEvent* first_random = find_event(first, "random");
  REQUIRE(first_random != nullptr);
  CHECK(payload_field(first_random, "uniform_fallback")->as_bool());
  const int64_t first_selected =
      payload_field(first_random, "selected_index")->as_int();
  CHECK(first_selected >= 0);
  CHECK(first_selected <= 2);
  ScriptVm second(library, config);
  CHECK(second.run("/Game/Test/S_RandomUniform") == VmStatus::Finished);
  CHECK_EQ(payload_field(find_event(second, "random"), "selected_index")->as_int(),
           first_selected);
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
  CHECK(strict_vm.last_error().find("RunScript target not found") !=
        std::string::npos);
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
    const int jump_id = builder.add(
        "CBS_Command_Jump",
        make_props({{"Label", Json("dst")},
                    {"TargetPath", Json::array()}}));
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

  context.set_bool("ChallengeMode", true);
  const Export challenge = make_export("BCS_ChobiCondition_ChallengeMode");
  CHECK(evaluate_condition(challenge, context, &error));
  CHECK(error.empty());
  const Export challenge_negated = make_export(
      "BCS_ChobiCondition_ChallengeMode",
      make_props({{"bNegate", Json(true)}}));
  CHECK(!evaluate_condition(challenge_negated, context, &error));
  const Export unset_condition = make_export("BCS_ChobiCondition_AfterRetry");
  CHECK(!evaluate_condition(unset_condition, context, &error));
  CHECK(!error.empty());

  context.set_int("CurrentPhase", 2);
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

  context.set_string("FamTrickCutIn", "EBCS_FamTrickCutIn::Bottle");
  const Export cutin_match = make_export(
      "BCS_ChobiCondition_FamTrickCutIn",
      make_props({{"Value", Json("EBCS_FamTrickCutIn::Bottle")}}));
  CHECK(evaluate_condition(cutin_match, context, &error));
  const Export cutin_other = make_export(
      "BCS_ChobiCondition_FamTrickCutIn",
      make_props({{"Value", Json("EBCS_FamTrickCutIn::Rule")}}));
  CHECK(!evaluate_condition(cutin_other, context, &error));

  context.evaluator = [](const std::string& class_name, const Json& properties)
      -> std::optional<bool> {
    if (class_name == "BCS_ChobiCondition_EndingAchieved") {
      const Json* ending = properties.find("EndingID");
      return ending != nullptr && ending->as_int() == 7;
    }
    return std::nullopt;
  };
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
  const int generic = builder.add(
      "BCS_ChobiCommand_ChangeComicImage",
      make_props({{"Image", instanced_path("/Game/Test/Img.Img")},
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
  builder.finish("/Game/Test/S_Events",
                 {dialogue, play_se, play_bgm, stop_bgm, set_bgm, play_fam,
                  fade_in, fade_out, start_main, generic, log, call, comment,
                  start_search});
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
  CHECK(has_event(vm, "command"));
  CHECK(!has_event(vm, "log"));
  CHECK(vm.step(0.8) == VmStatus::Finished);
  CHECK(has_event(vm, "log"));
  CHECK(has_event(vm, "call_function"));
  CHECK(has_event(vm, "start_search_mode"));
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

  const OutputEvent* generic_event = find_event(vm, "command");
  REQUIRE(generic_event != nullptr);
  CHECK_EQ(generic_event->command_class,
           std::string("BCS_ChobiCommand_ChangeComicImage"));
  CHECK(generic_event->payload.find("properties") != nullptr);
  CHECK(generic_event->payload.find("properties")->find("Image") != nullptr);
  CHECK(std::fabs(generic_event->payload.find("properties")
                      ->find("Duration")
                      ->as_double() -
                  0.8) < 1e-9);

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
  CHECK_EQ(generic_classes.size(), std::size_t(132));
  CHECK_EQ(typed_all.size(), std::size_t(41));
  CHECK_EQ(emitted_classes.size(), std::size_t(169));
  for (const std::string& cls : generic_classes) {
    CHECK(typed_all.count(cls) == 0);
  }
  for (const std::string& cls : command_classes) {
    CHECK(generic_classes.count(cls) == 1 || typed_all.count(cls) == 1);
  }

  int evaluated = 0;
  ConditionContext context;
  for (const std::string& cls : condition_classes) {
    const Export& sample = condition_samples.at(cls);
    context = ConditionContext();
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
    } else {
      const std::string prefix = "BCS_ChobiCondition_";
      const std::string short_name =
          cls.rfind(prefix, 0) == 0 ? cls.substr(prefix.size()) : cls;
      context.set_bool(short_name, true);
      expected = !property_bool(test_export, "bNegate", false);
    }
    const bool actual = evaluate_condition(test_export, context, &error);
    CHECK_EQ(actual, expected);
    CHECK(error.empty());
    ++evaluated;
  }
  CHECK_EQ(evaluated, 41);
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
  CHECK_EQ(first.events, std::size_t(3182));
  CHECK_EQ(first.commands, std::size_t(4699));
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
  CHECK_EQ(report.forward.events, std::size_t(3182));
  CHECK_EQ(report.forward.commands, std::size_t(4699));
  CHECK(report.forward.diagnostics > 0);
  CHECK(report.forward.trace_hash != 0);
  CHECK_EQ(report.reverse.scripts, std::size_t(126));
  CHECK_EQ(report.reverse.finished, 126);
  CHECK_EQ(report.reverse.faulted, 0);
  CHECK_EQ(report.reverse.stuck, 0);
  CHECK_EQ(report.reverse.events, std::size_t(3182));
  CHECK_EQ(report.reverse.commands, std::size_t(4699));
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
  CHECK_EQ(events, std::size_t(3182));
  CHECK_EQ(executed_commands, std::size_t(4699));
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
