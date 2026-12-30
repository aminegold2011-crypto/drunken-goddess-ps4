// Task p17 helper (agent-29): independent C++ vector + 126-script regression
// tests driving the PUBLIC ScriptVm / run_trace_scripts API against the p09
// recovered behavioural vectors (tests/vectors/eventscript_vm_vectors.json).
//
// This file is NEW-files-only: it does not modify vm.cpp / vm.hpp /
// command_table.cpp / command_handlers.hpp / owner tests.  It intentionally
// records the recovered expectations that FAIL on base origin/agent-3/p17
// @8018511 (pre-integration) and must PASS once the owner lands the recovered
// handlers in ScriptVm:
//
//   * 4 BP_ChobiCommand_*_C classes are dispatched (not unknown; strict mode
//     does not fault)                                   [base: 18 unknown cmds]
//   * CBS_Command_Wait never falls back to MaxWaitSeconds (Seconds default 0,
//     negative clamps to 0)                              [base: waits MaxWait]
//   * CBS_Command_RunScript diagnostics use the 4 recovered native literals
//     (missing asset / self recursion / indirect recursion / nested depth)
//                                                         [base: 1 generic msg]
//   * CBS_Command_Jump uses TargetPath[0].Index, not .back()
//                                                         [base: last entry]
//   * CBS_Command_Random: Weight ctor default 1.0, no selection (no frame)
//     when total weight <= 0                              [base: fallback picks]
//   * CBS_Command_Case pushes Commands unconditionally without evaluating
//     Conditions                                           [base: evaluates]
//   * 126-script strict run finishes 126/126 with 0 unknown classes and is
//     deterministic                                        [base: 116/10 fault]
//
// Register it in tests/event_runtime/CMakeLists.txt after owner integration
// (or compile manually; see reports/helpers/p17-agent-29.md for the exact
// g++ command used to validate the expected base failures).
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "dg/event_runtime/trace_harness.hpp"
#include "dg/save/json.hpp"
#include "dg/story/script.hpp"
#include "dg/story/vm.hpp"
#include "test_framework.h"

#ifndef DG_EVENT_RUNTIME_SOURCE_DIR
#define DG_EVENT_RUNTIME_SOURCE_DIR "."
#endif

namespace {

namespace er = dg::event_runtime;
namespace save = dg::save;
namespace story = dg::story;
using Json = save::Json;

constexpr const char* kMissingRunScriptLiteral =
    "the script asset could not be resolved";
constexpr const char* kSelfRecursionLiteral =
    "the target script is the one that started this run";
constexpr const char* kIndirectRecursionLiteral =
    "the target script is already running further up the call chain";
constexpr const char* kDepthLimitLiteral = "the nested script depth limit";

std::string source_path(const char* relative) {
  return std::string(DG_EVENT_RUNTIME_SOURCE_DIR) + "/" + relative;
}

bool read_text_file(const std::string& path, std::string& out) {
  std::ifstream input(path, std::ios::binary);
  if (!input) {
    return false;
  }
  std::ostringstream buffer;
  buffer << input.rdbuf();
  out = buffer.str();
  return input.good() || input.eof();
}

Json parse_json_file(const std::string& path) {
  std::string text;
  if (!read_text_file(path, text)) {
    return Json();
  }
  save::Result<Json> parsed = save::parse_json(text);
  return parsed.ok() ? parsed.take() : Json();
}

// ---- decoded-JSON synthetic script builders -------------------------------

Json make_prop(const char* name, const char* type, Json value) {
  Json::Object object;
  object["name"] = name;
  object["type"] = type;
  object["value"] = std::move(value);
  return Json(std::move(object));
}

Json make_ref(int export_id, const std::string& name) {
  Json::Object object;
  object["package_index"] = Json(static_cast<int64_t>(export_id + 1));
  object["name"] = name;
  return Json(std::move(object));
}

Json instanced_path(const std::string& path) {
  Json::Object path_properties;
  path_properties["Path"] = Json(path);
  Json::Object instanced;
  instanced["properties"] = Json(std::move(path_properties));
  Json::Object root;
  root["instanced_struct"] = Json(std::move(instanced));
  return Json(std::move(root));
}

// Builds one decoded-JSON asset: command exports are added at sequential
// export indexes 0..n-1, the CBS_ScriptAsset root export is appended last, and
// root Commands + execution_order_export_indices list the requested order.
struct AssetBuilder {
  Json::Array exports;

  int add(const char* class_name, const Json::Array& properties) {
    const int index = static_cast<int>(exports.size());
    Json::Array property_array;
    for (const Json& property : properties) {
      property_array.push_back(property);
    }
    Json::Object object;
    object["export_index"] = Json(static_cast<int64_t>(index));
    object["name"] = std::string(class_name) + "_" + std::to_string(index);
    object["class_name"] = class_name;
    object["outer_export_index"] = nullptr;
    object["top_level_order"] = nullptr;
    object["properties"] = Json(std::move(property_array));
    exports.push_back(Json(std::move(object)));
    return index;
  }

  Json ref(int id) const {
    const Json& export_json = exports[static_cast<std::size_t>(id)];
    const Json* name = export_json.find("name");
    return make_ref(id, name != nullptr && name->is_string()
                            ? name->as_string()
                            : std::string());
  }

  Json ref_array(std::initializer_list<int> ids) const {
    Json::Array array;
    for (int id : ids) {
      array.push_back(ref(id));
    }
    return Json(std::move(array));
  }

  int add_call_function(const std::string& function_name) {
    return add("CBS_Command_CallFunction",
               {make_prop("FunctionName", "StrProperty", Json(function_name))});
  }

  int add_run_script(const std::string& target_path) {
    return add("CBS_Command_RunScript",
               {make_prop("Script", "StructProperty",
                          instanced_path(target_path))});
  }

  Json finish(const std::string& path, std::initializer_list<int> order) {
    Json::Array commands;
    Json::Array order_array;
    for (int id : order) {
      commands.push_back(ref(id));
      order_array.push_back(Json(static_cast<int64_t>(id)));
    }
    const int root_id = static_cast<int>(exports.size());
    Json::Object root;
    root["export_index"] = Json(static_cast<int64_t>(root_id));
    root["name"] = Json("CBS_ScriptAsset_Root");
    root["class_name"] = Json("CBS_ScriptAsset");
    root["outer_export_index"] = nullptr;
    root["top_level_order"] = nullptr;
    Json::Array root_properties;
    root_properties.push_back(
        make_prop("Commands", "ArrayProperty", Json(std::move(commands))));
    Json::Object fingerprint;
    fingerprint["CompilerVersion"] = Json(static_cast<int64_t>(4));
    root_properties.push_back(
        make_prop("Fingerprint", "StructProperty", Json(std::move(fingerprint))));
    root["properties"] = Json(std::move(root_properties));
    exports.push_back(Json(std::move(root)));

    Json::Object asset;
    asset["asset_path"] = Json(path);
    asset["event_script_category"] = Json("Test");
    asset["root_export_index"] = Json(static_cast<int64_t>(root_id));
    asset["execution_order_export_indices"] = Json(std::move(order_array));
    asset["exports"] = Json(std::move(exports));
    return Json(std::move(asset));
  }
};

story::ScriptLibrary make_library(Json::Array assets) {
  Json::Object root;
  root["assets"] = Json(std::move(assets));
  save::Result<story::ScriptLibrary> loaded =
      story::ScriptLibrary::load_from_json_text(
          save::dump_json(Json(std::move(root))));
  return loaded.ok() ? loaded.take() : story::ScriptLibrary();
}

const story::ScriptLibrary& decoded_corpus() {
  static const save::Result<story::ScriptLibrary> loaded =
      story::ScriptLibrary::load_from_file(
          source_path("analysis/gameplay/story_bundle.json"));
  static const story::ScriptLibrary empty;
  return loaded.ok() ? loaded.value() : empty;
}

const story::OutputEvent* find_call_function(const story::ScriptVm& vm,
                                             const std::string& name) {
  for (const story::OutputEvent& event : vm.events()) {
    if (event.kind != "call_function") {
      continue;
    }
    const Json* value = event.payload.find("function_name");
    if (value != nullptr && value->is_string() &&
        value->as_string() == name) {
      return &event;
    }
  }
  return nullptr;
}

bool has_diagnostic_containing(const story::ScriptVm& vm,
                               const std::string& needle) {
  for (const std::string& diagnostic : vm.diagnostics()) {
    if (diagnostic.find(needle) != std::string::npos) {
      return true;
    }
  }
  return false;
}

const Json* find_behavioral(const Json& vectors, const char* id) {
  const Json* list = vectors.find("behavioral_vectors");
  if (list == nullptr || !list->is_array()) {
    return nullptr;
  }
  for (const Json& entry : list->as_array()) {
    const Json* entry_id = entry.find("id");
    if (entry_id != nullptr && entry_id->is_string() &&
        entry_id->as_string() == id) {
      return &entry;
    }
  }
  return nullptr;
}

std::string json_string_or(const Json* value, const char* fallback) {
  return value != nullptr && value->is_string() ? value->as_string()
                                                : std::string(fallback);
}

}  // namespace

// ---------------------------------------------------------------------------
// 0. Vector manifest + decoded corpus sanity (passes on base; guards drift).
// ---------------------------------------------------------------------------
TEST_CASE("event_p17_agent29_vectors.vector_manifest_matches_decoded_corpus") {
  const Json vectors =
      parse_json_file(source_path("tests/vectors/eventscript_vm_vectors.json"));
  REQUIRE(vectors.is_object());
  const Json* counts = vectors.find("counts");
  REQUIRE(counts != nullptr);
  REQUIRE(counts->is_object());
  auto count_of = [&](const char* key) -> int64_t {
    const Json* value = counts->find(key);
    if (value == nullptr || !value->is_integer()) {
      return -1;
    }
    return value->as_int();
  };
  CHECK_EQ(count_of("vm_core_vectors"), int64_t(39));
  CHECK_EQ(count_of("command_vectors"), int64_t(173));
  CHECK_EQ(count_of("condition_vectors"), int64_t(53));
  CHECK_EQ(count_of("opcode_vectors_total"), int64_t(226));
  CHECK_EQ(count_of("serialization_vectors"), int64_t(42));
  CHECK_EQ(count_of("behavioral_vectors"), int64_t(48));
  CHECK_EQ(count_of("script_vectors"), int64_t(126));
  CHECK_EQ(count_of("total_vectors"), int64_t(481));

  const Json* opcode = vectors.find("opcode_vectors");
  REQUIRE(opcode != nullptr);
  const Json* cmd_vectors = opcode->find("commands");
  const Json* cond_vectors = opcode->find("conditions");
  REQUIRE(cmd_vectors != nullptr && cmd_vectors->is_array());
  REQUIRE(cond_vectors != nullptr && cond_vectors->is_array());
  CHECK_EQ(cmd_vectors->as_array().size(), std::size_t(173));
  CHECK_EQ(cond_vectors->as_array().size(), std::size_t(53));

  const Json* script_vectors = vectors.find("script_vectors");
  REQUIRE(script_vectors != nullptr && script_vectors->is_array());
  CHECK_EQ(script_vectors->as_array().size(), std::size_t(126));
  std::map<std::string, int> status_counts;
  int64_t bd_exports = 0;
  int64_t unresolved_run_scripts = 0;
  for (const Json& entry : script_vectors->as_array()) {
    const Json* status = entry.find("status");
    status_counts[json_string_or(status, "")] += 1;
    const Json* unknown_bp = entry.find("unknown_bp_command_exports");
    const Json* unresolved = entry.find("unresolved_run_script_exports");
    if (unknown_bp != nullptr && unknown_bp->is_integer()) {
      bd_exports += unknown_bp->as_int();
    }
    if (unresolved != nullptr && unresolved->is_integer()) {
      unresolved_run_scripts += unresolved->as_int();
    }
  }
  CHECK_EQ(status_counts["valid"], 115);
  CHECK_EQ(status_counts["valid_with_resolved_bp_command"], 10);
  CHECK_EQ(status_counts["valid_with_dangling_run_script_target"], 1);
  CHECK_EQ(bd_exports, int64_t(17));
  CHECK_EQ(unresolved_run_scripts, int64_t(1));

  // Decoded source manifest agrees with the checked-in corpus.
  const Json decoded =
      parse_json_file(source_path("analysis/gameplay/event_scripts_decoded.json"));
  REQUIRE(decoded.is_object());
  const Json* assets = decoded.find("assets");
  REQUIRE(assets != nullptr && assets->is_array());
  CHECK_EQ(assets->as_array().size(), std::size_t(126));
  int64_t export_total = 0;
  for (const Json& asset : assets->as_array()) {
    const Json* exports = asset.find("exports");
    if (exports != nullptr && exports->is_array()) {
      export_total += static_cast<int64_t>(exports->as_array().size());
    }
  }
  CHECK_EQ(export_total, int64_t(6547));

  // Key recovered behavioural expectations that the C++ tests below drive.
  const Json* wait_vec = find_behavioral(vectors, "vm.wait_helper_sets_wait_flag");
  REQUIRE(wait_vec != nullptr);
  const Json* wait_input = wait_vec->find("input");
  REQUIRE(wait_input != nullptr);
  const Json* wait_seconds = wait_input->find("Seconds");
  REQUIRE(wait_seconds != nullptr && wait_seconds->is_number());
  CHECK_EQ(wait_seconds->as_double(), 0.0);

  const Json* missing_vec =
      find_behavioral(vectors, "cbs.runscript_missing_target_defect");
  REQUIRE(missing_vec != nullptr);
  const Json* missing_expected = missing_vec->find("expected");
  REQUIRE(missing_expected != nullptr);
  CHECK_EQ(json_string_or(missing_expected->find("diagnostic"), ""),
           std::string(kMissingRunScriptLiteral));
  CHECK_EQ(json_string_or(missing_expected->find("diagnostic_va"), ""),
           std::string("0x14756c310"));
  const Json* aliased = missing_expected->find("aliased_to_060_01");
  REQUIRE(aliased != nullptr && aliased->is_bool());
  CHECK(!aliased->as_bool());

  const Json* self_vec =
      find_behavioral(vectors, "cbs.runscript_self_recursion_guard");
  REQUIRE(self_vec != nullptr);
  const Json* self_expected = self_vec->find("expected");
  REQUIRE(self_expected != nullptr);
  CHECK_EQ(json_string_or(self_expected->find("diagnostic"), ""),
           std::string(kSelfRecursionLiteral));

  const Json* random_vec = find_behavioral(vectors, "cbs.random_weighted_selection");
  REQUIRE(random_vec != nullptr);
  const Json* random_expected = random_vec->find("expected");
  REQUIRE(random_expected != nullptr);
  const Json* selected = random_expected->find("selected_ordinal");
  REQUIRE(selected != nullptr && selected->is_integer());
  CHECK_EQ(selected->as_int(), int64_t(0));
}

// ---------------------------------------------------------------------------
// 1. BP 4-class recovery: recognised commands, never counted as unknown and
//    never faulted even under strict_unknown_commands.
// ---------------------------------------------------------------------------
TEST_CASE("event_p17_agent29_vectors.bp_commands_not_unknown") {
  AssetBuilder builder;
  const char* kClasses[] = {
      "BP_ChobiCommand_AddCoinBattleWin_C",
      "BP_ChobiCommand_HideCoinUI_C",
      "BP_ChobiCommand_HideSelectGlassGuide_C",
      "BP_ChobiCommand_ShowSelectGlassGuide_C",
  };
  for (const char* class_name : kClasses) {
    builder.add(class_name, {});
  }
  Json::Array assets;
  assets.push_back(builder.finish("/Game/Test/CS_BpCommands", {0, 1, 2, 3}));
  const story::ScriptLibrary library = make_library(std::move(assets));
  REQUIRE(library.size() == 1);

  story::VmConfig config;
  config.strict_unknown_commands = true;
  story::ScriptVm vm(library, config);
  const story::VmStatus status = vm.run("/Game/Test/CS_BpCommands");
  CHECK(status != story::VmStatus::Fault);
  // AddCoinBattleWin suspends on the recovered 0.5 s Kismet Delay latent
  // continuation; advance the timer so the remaining BP command classes run.
  if (vm.status() == story::VmStatus::WaitingTimer) {
    vm.step(10.0);
  }
  CHECK(!vm.faulted());
  CHECK_EQ(vm.unknown_command_count(), uint64_t(0));
  CHECK(vm.diagnostics().empty());
  for (const char* class_name : kClasses) {
    bool seen = false;
    for (const story::OutputEvent& event : vm.events()) {
      if (event.command_class == class_name && event.kind != "command") {
        seen = true;
        break;
      }
    }
    CHECK(seen);
  }
}

// ---------------------------------------------------------------------------
// 2. Wait.Seconds is authoritative: missing Seconds uses ctor default 0.0 and
//    negative clamps to 0; MaxWaitSeconds is never consulted.
// ---------------------------------------------------------------------------
TEST_CASE("event_p17_agent29_vectors.wait_ignores_max_wait_seconds") {
  auto run_wait = [](Json::Array wait_properties,
                     story::VmStatus& status, double& remaining) {
    AssetBuilder builder;
    builder.add("CBS_Command_Wait", wait_properties);
    builder.add_call_function("AfterWait");
    Json::Array assets;
    assets.push_back(builder.finish("/Game/Test/CS_Wait", {0, 1}));
    const story::ScriptLibrary library = make_library(std::move(assets));
    story::ScriptVm vm(library);
    status = vm.run("/Game/Test/CS_Wait");
    remaining = vm.timer_remaining();
    return find_call_function(vm, "AfterWait") != nullptr;
  };

  story::VmStatus status = story::VmStatus::Idle;
  double remaining = -1.0;
  // Missing Seconds (default 0.0f) with MaxWaitSeconds=5: completes now.
  bool after = run_wait(
      {make_prop("MaxWaitSeconds", "FloatProperty", Json(5.0))}, status,
      remaining);
  CHECK(status == story::VmStatus::Finished);
  CHECK_EQ(remaining, 0.0);
  CHECK(after);

  // Negative Seconds clamps to 0: completes now, MaxWaitSeconds ignored.
  after = run_wait(
      {make_prop("Seconds", "FloatProperty", Json(-2.0)),
       make_prop("MaxWaitSeconds", "FloatProperty", Json(5.0))},
      status, remaining);
  CHECK(status == story::VmStatus::Finished);
  CHECK_EQ(remaining, 0.0);
  CHECK(after);

  // Positive Seconds still suspends the VM on the timer wait.
  after = run_wait(
      {make_prop("Seconds", "FloatProperty", Json(0.25)),
       make_prop("MaxWaitSeconds", "FloatProperty", Json(5.0))},
      status, remaining);
  CHECK(status == story::VmStatus::WaitingTimer);
  CHECK(std::fabs(remaining - 0.25) < 1e-6);
  CHECK(!after);
}

// ---------------------------------------------------------------------------
// 3. RunScript missing target: exact 0x14756c310 diagnostic literal, no
//    sibling alias, parent frame continues after the rejected call.
// ---------------------------------------------------------------------------
TEST_CASE("event_p17_agent29_vectors.run_script_missing_target_literal") {
  AssetBuilder builder;
  builder.add_run_script("/Game/Test/CS_Missing_00");
  builder.add_call_function("AfterMissing");
  Json::Array assets;
  assets.push_back(builder.finish("/Game/Test/CS_Caller", {0, 1}));
  const story::ScriptLibrary library = make_library(std::move(assets));
  REQUIRE(library.size() == 1);

  story::VmConfig config;
  config.stop_on_missing_script = false;
  story::ScriptVm vm(library, config);
  const story::VmStatus status = vm.run("/Game/Test/CS_Caller");
  CHECK(status == story::VmStatus::Finished);
  CHECK(has_diagnostic_containing(vm, kMissingRunScriptLiteral));
  CHECK(!has_diagnostic_containing(vm, "RunScript target not found"));
  CHECK(find_call_function(vm, "AfterMissing") != nullptr);
  for (const story::OutputEvent& event : vm.events()) {
    if (event.kind == "script_started") {
      CHECK(event.script_path.find("CS_Missing_01") == std::string::npos);
    }
  }
}

// ---------------------------------------------------------------------------
// 4. RunScript recursion guards: self (0x14756c430), indirect caller
//    (0x14756c3b0) and nested depth limit (0x14756c4a0). Rejections are
//    diagnostics, not faults, and the containing frame continues.
// ---------------------------------------------------------------------------
TEST_CASE("event_p17_agent29_vectors.run_script_self_recursion_literal") {
  AssetBuilder builder;
  builder.add_run_script("/Game/Test/CS_Self");
  builder.add_call_function("AfterSelf");
  Json::Array assets;
  assets.push_back(builder.finish("/Game/Test/CS_Self", {0, 1}));
  const story::ScriptLibrary library = make_library(std::move(assets));

  story::VmConfig config;
  config.max_call_depth = 4;
  story::ScriptVm vm(library, config);
  const story::VmStatus status = vm.run("/Game/Test/CS_Self");
  CHECK(status == story::VmStatus::Finished);
  CHECK(!vm.faulted());
  CHECK(has_diagnostic_containing(vm, kSelfRecursionLiteral));
  CHECK(!has_diagnostic_containing(vm, "RunScript call depth exceeded"));
  CHECK(find_call_function(vm, "AfterSelf") != nullptr);
}

TEST_CASE("event_p17_agent29_vectors.run_script_indirect_recursion_literal") {
  auto make_stage = [](const std::string& path, const std::string& target,
                       const std::string& after) {
    AssetBuilder builder;
    builder.add_run_script(target);
    builder.add_call_function(after);
    return builder.finish(path, {0, 1});
  };
  Json::Array assets;
  assets.push_back(
      make_stage("/Game/Test/CS_A", "/Game/Test/CS_B", "AfterA"));
  assets.push_back(
      make_stage("/Game/Test/CS_B", "/Game/Test/CS_C", "AfterB"));
  assets.push_back(
      make_stage("/Game/Test/CS_C", "/Game/Test/CS_B", "AfterC"));
  const story::ScriptLibrary library = make_library(std::move(assets));

  story::VmConfig config;
  config.max_call_depth = 8;
  story::ScriptVm vm(library, config);
  const story::VmStatus status = vm.run("/Game/Test/CS_A");
  CHECK(status == story::VmStatus::Finished);
  CHECK(!vm.faulted());
  CHECK(has_diagnostic_containing(vm, kIndirectRecursionLiteral));
  CHECK(!has_diagnostic_containing(vm, kSelfRecursionLiteral));
  CHECK(find_call_function(vm, "AfterC") != nullptr);
  CHECK(find_call_function(vm, "AfterB") != nullptr);
  CHECK(find_call_function(vm, "AfterA") != nullptr);
}

TEST_CASE("event_p17_agent29_vectors.run_script_nested_depth_limit_literal") {
  auto make_stage = [](const std::string& path, const std::string& target,
                       const std::string& after) {
    AssetBuilder builder;
    builder.add_run_script(target);
    builder.add_call_function(after);
    return builder.finish(path, {0, 1});
  };
  Json::Array assets;
  assets.push_back(
      make_stage("/Game/Test/CS_D1", "/Game/Test/CS_D2", "AfterD1"));
  assets.push_back(
      make_stage("/Game/Test/CS_D2", "/Game/Test/CS_D3", "AfterD2"));
  assets.push_back(
      make_stage("/Game/Test/CS_D3", "/Game/Test/CS_D4", "AfterD3"));
  AssetBuilder leaf;
  leaf.add_call_function("AtLeaf");
  assets.push_back(leaf.finish("/Game/Test/CS_D4", {0}));
  const story::ScriptLibrary library = make_library(std::move(assets));

  story::VmConfig config;
  config.max_call_depth = 2;
  story::ScriptVm vm(library, config);
  const story::VmStatus status = vm.run("/Game/Test/CS_D1");
  CHECK(status == story::VmStatus::Finished);
  CHECK(!vm.faulted());
  CHECK(has_diagnostic_containing(vm, kDepthLimitLiteral));
  CHECK(!has_diagnostic_containing(vm, "RunScript call depth exceeded"));
}

// ---------------------------------------------------------------------------
// 5. Jump uses TargetPath[0].Index (0x14448e4d0 / post_exec 0x144488c50), not
//    the last TargetPath entry.
// ---------------------------------------------------------------------------
TEST_CASE("event_p17_agent29_vectors.jump_uses_first_target_path_entry") {
  // execution_order [Jump(0), Skipped(1), Wrong(2), First(3)]:
  // TargetPath[0].Index = 3 (FirstTarget, last command) and TargetPath[1] = 2
  // (WrongSecondTarget, base vm.cpp reads .back()).
  AssetBuilder builder;
  Json::Object Section_none{{"Section", Json("None")},
                            {"Index", Json(static_cast<int64_t>(3))}};
  Json::Object Section_decoy{{"Section", Json("None")},
                             {"Index", Json(static_cast<int64_t>(2))}};
  const int jump_id = builder.add(
      "CBS_Command_Jump",
      {make_prop("Label", "NameProperty", Json("")),
       make_prop("TargetPath", "ArrayProperty",
                 Json::Array{Json(std::move(Section_none)),
                             Json(std::move(Section_decoy))}),
       make_prop("bBackward", "BoolProperty", Json(false))});
  const int skipped_id = builder.add_call_function("SkippedFallthrough");
  const int wrong_second_id = builder.add_call_function("WrongSecondTarget");
  const int first_target_id = builder.add_call_function("FirstTarget");
  CHECK_EQ(jump_id, 0);
  Json::Array assets;
  assets.push_back(builder.finish("/Game/Test/CS_Jump", {jump_id, skipped_id,
                                                          wrong_second_id,
                                                          first_target_id}));
  const story::ScriptLibrary library = make_library(std::move(assets));

  story::ScriptVm vm(library);
  const story::VmStatus status = vm.run("/Game/Test/CS_Jump");
  CHECK(status == story::VmStatus::Finished);
  CHECK(find_call_function(vm, "FirstTarget") != nullptr);
  CHECK(find_call_function(vm, "WrongSecondTarget") == nullptr);
  CHECK(find_call_function(vm, "SkippedFallthrough") == nullptr);
}

// ---------------------------------------------------------------------------
// 6. Random: no candidate selected (no frame pushed) when total weight <= 0;
//    omitted Weight uses ctor default 1.0 (not the old uniform_fallback 0.0).
// ---------------------------------------------------------------------------
TEST_CASE("event_p17_agent29_vectors.random_no_positive_weights_no_frame") {
  AssetBuilder builder;
  const int zero_a = builder.add_call_function("PickedZeroA");
  const int zero_b = builder.add_call_function("PickedZeroB");
  const int weight_a = builder.add(
      "CBS_Command_Weight",
      {make_prop("Weight", "FloatProperty", Json(0.0)),
       make_prop("Commands", "ArrayProperty", builder.ref_array({zero_a}))});
  const int weight_b = builder.add(
      "CBS_Command_Weight",
      {make_prop("Weight", "FloatProperty", Json(0.0)),
       make_prop("Commands", "ArrayProperty", builder.ref_array({zero_b}))});
  const int random_id = builder.add(
      "CBS_Command_Random",
      {make_prop("Candidates", "ArrayProperty",
                 builder.ref_array({weight_a, weight_b}))});
  const int after_id = builder.add_call_function("AfterRandom");
  Json::Array assets;
  assets.push_back(
      builder.finish("/Game/Test/CS_RandomZero", {random_id, after_id}));
  const story::ScriptLibrary library = make_library(std::move(assets));

  story::ScriptVm vm(library);
  const story::VmStatus status = vm.run("/Game/Test/CS_RandomZero");
  CHECK(status == story::VmStatus::Finished);
  CHECK(find_call_function(vm, "AfterRandom") != nullptr);
  CHECK(find_call_function(vm, "PickedZeroA") == nullptr);
  CHECK(find_call_function(vm, "PickedZeroB") == nullptr);
}

TEST_CASE("event_p17_agent29_vectors.random_omitted_weight_defaults_to_one") {
  AssetBuilder builder;
  const int pick_a = builder.add_call_function("PickedDefaultA");
  const int pick_b = builder.add_call_function("PickedDefaultB");
  const int weight_a = builder.add(
      "CBS_Command_Weight",
      {make_prop("Commands", "ArrayProperty", builder.ref_array({pick_a}))});
  const int weight_b = builder.add(
      "CBS_Command_Weight",
      {make_prop("Commands", "ArrayProperty", builder.ref_array({pick_b}))});
  const int random_id = builder.add(
      "CBS_Command_Random",
      {make_prop("Candidates", "ArrayProperty",
                 builder.ref_array({weight_a, weight_b}))});
  const int after_id = builder.add_call_function("AfterRandom");
  Json::Array assets;
  assets.push_back(builder.finish("/Game/Test/CS_RandomDefault",
                                  {random_id, after_id}));
  const story::ScriptLibrary library = make_library(std::move(assets));

  story::ScriptVm vm(library);
  const story::VmStatus status = vm.run("/Game/Test/CS_RandomDefault");
  CHECK(status == story::VmStatus::Finished);
  CHECK(find_call_function(vm, "AfterRandom") != nullptr);
  const bool picked_a = find_call_function(vm, "PickedDefaultA") != nullptr;
  const bool picked_b = find_call_function(vm, "PickedDefaultB") != nullptr;
  CHECK(picked_a != picked_b);

  const story::OutputEvent* random_event = nullptr;
  for (const story::OutputEvent& event : vm.events()) {
    if (event.kind == "random") {
      random_event = &event;
      break;
    }
  }
  REQUIRE(random_event != nullptr);
  const Json* weight = random_event->payload.find("weight");
  CHECK(weight != nullptr && weight->is_number());
  if (weight != nullptr && weight->is_number()) {
    CHECK(std::fabs(weight->as_double() - 1.0) < 1e-6);
  }
  const Json* fallback = random_event->payload.find("uniform_fallback");
  CHECK(fallback == nullptr ||
        (fallback->is_bool() && !fallback->as_bool()));
}

// ---------------------------------------------------------------------------
// 7. Case (shared CBS_Command_Case/Weight Execute 0x14448e150) pushes Commands
//    unconditionally: its Conditions are evaluated by Switch, never by Case.
// ---------------------------------------------------------------------------
TEST_CASE("event_p17_agent29_vectors.case_pushes_commands_ignoring_conditions") {
  AssetBuilder builder;
  const int condition_id = builder.add(
      "CBS_Condition_Bool",
      {make_prop("Value", "BoolProperty", Json(false))});
  const int body_id = builder.add_call_function("CaseBody");
  const int case_id = builder.add(
      "CBS_Command_Case",
      {make_prop("Conditions", "ArrayProperty",
                 builder.ref_array({condition_id})),
       make_prop("Commands", "ArrayProperty", builder.ref_array({body_id}))});
  const int after_id = builder.add_call_function("AfterCase");
  Json::Array assets;
  assets.push_back(builder.finish("/Game/Test/CS_Case", {case_id, after_id}));
  const story::ScriptLibrary library = make_library(std::move(assets));

  story::ScriptVm vm(library);
  const story::VmStatus status = vm.run("/Game/Test/CS_Case");
  CHECK(status == story::VmStatus::Finished);
  CHECK(find_call_function(vm, "CaseBody") != nullptr);
  CHECK(find_call_function(vm, "AfterCase") != nullptr);
}

// ---------------------------------------------------------------------------
// 8. 126-script corpus regression through the public run_trace_scripts /
//    run_trace_suite harness: strict run finishes 126/126 with zero unknown
//    commands/classes, and repeated runs are byte-for-byte deterministic.
// ---------------------------------------------------------------------------
TEST_CASE("event_p17_agent29_vectors.corpus_126_strict_and_deterministic") {
  const story::ScriptLibrary& library = decoded_corpus();
  REQUIRE(library.size() == 126);

  er::HarnessOptions options;
  options.isolated = true;
  options.vm.strict_unknown_commands = true;

  std::ostringstream strict_first;
  const er::HarnessResult first =
      er::run_trace_suite(library, options, strict_first);
  CHECK(first.error.empty());
  CHECK_EQ(first.scripts, 126);
  CHECK_EQ(first.finished, 126);
  CHECK_EQ(first.faulted, 0);
  CHECK_EQ(first.unknown_commands, 0);
  CHECK(first.unknown_classes.empty());
  CHECK(first.ok);

  std::ostringstream strict_second;
  const er::HarnessResult second =
      er::run_trace_suite(library, options, strict_second);
  CHECK_EQ(second.records_sha256, first.records_sha256);
  CHECK_EQ(second.suite_trace_hash, first.suite_trace_hash);
  CHECK_EQ(strict_second.str(), strict_first.str());

  // Default (non-strict) mode must also report zero unknown BP commands.
  er::HarnessOptions default_options;
  default_options.isolated = true;
  std::ostringstream default_out;
  const er::HarnessResult default_result =
      er::run_trace_suite(library, default_options, default_out);
  CHECK_EQ(default_result.scripts, 126);
  CHECK_EQ(default_result.finished, 126);
  CHECK_EQ(default_result.faulted, 0);
  CHECK_EQ(default_result.unknown_commands, 0);
  CHECK(default_result.unknown_classes.empty());
  CHECK(default_result.ok);
}
