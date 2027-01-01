// Tests for the standalone p09-recovered EventScript VM (task p17, helper
// agent-29):
//   * generated p09 contract table (173 commands / 53 conditions / 18 ctor
//     classes / 37 ctor fields) and its lookup helpers,
//   * recovered VM core dispatch: slot84 false -> post_exec, true -> waiting +
//     async callback, nested frame push stays active, generation/sequence
//     guards, abort/stop_run, tick budget,
//   * recovered handlers/conditions: Wait, CallFunction, Jump (+post_exec
//     relocation), RunScript (success copy/frame, missing target, recursion,
//     depth limit), If/Switch/Case/Weight, Random, the 7 CBS conditions and the
//     BCS policy/resolver hooks, BP 4-class dispatch,
//   * 126-script corpus dry-run parity with the p09 Python reference model
//     (exact tick/count/histogram/per-script trace FNV-1a digests for both
//     all_false and all_true condition policies).
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <initializer_list>
#include <map>
#include <set>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "dg/save/json.hpp"
#include "dg/story/recovered_vm.hpp"
#include "dg/story/script.hpp"
#include "test_framework.h"

#ifndef DG_EVENT_RUNTIME_SOURCE_DIR
#define DG_EVENT_RUNTIME_SOURCE_DIR "."
#endif

namespace {

namespace save = dg::save;
namespace story = dg::story;
namespace rv = dg::story::recovered_vm;
using Json = save::Json;

std::string source_path(const char* relative) {
  return std::string(DG_EVENT_RUNTIME_SOURCE_DIR) + "/" + relative;
}

uint64_t fnv1a_update(uint64_t hash, std::string_view data) {
  for (unsigned char byte : data) {
    hash ^= static_cast<uint64_t>(byte);
    hash *= 0x100000001b3ULL;
  }
  return hash;
}

std::string hex64(uint64_t value) {
  static const char* digits = "0123456789abcdef";
  std::string out(16, '0');
  for (int i = 15; i >= 0; --i) {
    out[static_cast<std::size_t>(i)] = digits[value & 0xf];
    value >>= 4;
  }
  return out;
}

std::string join(const std::vector<std::string>& items,
                 std::string_view separator) {
  std::string out;
  for (std::size_t i = 0; i < items.size(); ++i) {
    if (i != 0) {
      out.append(separator);
    }
    out.append(items[i]);
  }
  return out;
}

// ---- synthetic decoded-JSON builders ---------------------------------------

Json make_prop(const char* name, const char* type, Json value) {
  Json::Object object;
  object["name"] = name;
  object["type"] = type;
  object["value"] = std::move(value);
  return Json(std::move(object));
}

Json make_export(int index, const char* class_name,
                 Json properties = Json::array()) {
  Json::Object object;
  object["export_index"] = index;
  object["name"] = std::string(class_name) + "_" + std::to_string(index);
  object["class_name"] = class_name;
  object["outer_export_index"] = nullptr;
  object["top_level_order"] = nullptr;
  object["properties"] = std::move(properties);
  return Json(std::move(object));
}

Json make_export_with_props(int index, const char* class_name,
                            std::initializer_list<Json> properties) {
  Json::Array array;
  for (const Json& property : properties) {
    array.push_back(property);
  }
  return make_export(index, class_name, Json(std::move(array)));
}

Json ints(std::initializer_list<int> values) {
  Json::Array array;
  for (int value : values) {
    array.emplace_back(static_cast<int64_t>(value));
  }
  return Json(std::move(array));
}

Json make_asset(const char* path, int root_index, Json::Array exports,
                Json order) {
  Json::Object object;
  object["asset_path"] = path;
  object["event_script_category"] = "Test";
  object["root_export_index"] = root_index;
  object["execution_order_export_indices"] = std::move(order);
  object["exports"] = Json(std::move(exports));
  return Json(std::move(object));
}

story::ScriptLibrary make_library_from_assets(Json::Array assets) {
  Json::Object root;
  root["assets"] = Json(std::move(assets));
  save::Result<story::ScriptLibrary> loaded =
      story::ScriptLibrary::load_from_json_text(
          save::dump_json(Json(std::move(root))));
  if (!loaded.ok()) {
    return story::ScriptLibrary();
  }
  return loaded.take();
}

story::ScriptLibrary make_library(Json asset) {
  Json::Array assets;
  assets.push_back(std::move(asset));
  return make_library_from_assets(std::move(assets));
}

// Root script asset with Commands pointing directly at export indexes.
Json simple_asset(const char* path, Json commands,
                  Json::Array extra_exports = Json::Array()) {
  Json::Array exports;
  Json::Array order;
  Json::Array root_props;
  root_props.push_back(
      make_prop("Commands", "ArrayProperty", std::move(commands)));
  Json fingerprint = Json::object();
  fingerprint.set("CompilerVersion", Json(static_cast<int64_t>(4)));
  root_props.push_back(
      make_prop("Fingerprint", "StructProperty", std::move(fingerprint)));
  exports.push_back(make_export(0, "CBS_ScriptAsset", Json(std::move(root_props))));
  order.push_back(Json(static_cast<int64_t>(0)));
  for (Json& extra : extra_exports) {
    const Json* index_value = extra.find("export_index");
    if (index_value != nullptr && index_value->is_integer()) {
      order.emplace_back(index_value->as_int());
    }
    exports.push_back(std::move(extra));
  }
  return make_asset(path, 0, std::move(exports), Json(std::move(order)));
}

// A script with no commands plus arbitrary extra exports: convenient fixture
// for direct condition evaluation through RecoveredVm::evaluate_condition_export.
story::ScriptLibrary condition_library(Json::Array exports) {
  Json::Array all;
  all.push_back(make_export(0, "CBS_ScriptAsset",
                            Json::array({make_prop("Commands", "ArrayProperty",
                                                   Json::array())})));
  for (Json& item : exports) {
    all.push_back(std::move(item));
  }
  return make_library(make_asset("/Game/Test/CS_Conditions", 0,
                                 std::move(all), ints({0})));
}

const story::Export* find_export(const story::ScriptLibrary& library,
                                 const char* asset_path, int export_index) {
  const story::Script* script = library.find(asset_path);
  return script != nullptr ? script->find_export(export_index) : nullptr;
}

}  // namespace

// ---------------------------------------------------------------------------
// Contract table generated from analysis/gameplay/eventscript_vm_recovered.json
// ---------------------------------------------------------------------------
TEST_CASE("event_recovered_vm_agent29.contract_table") {
  const rv::ContractRange<rv::CommandContract> commands =
      rv::command_contracts();
  const rv::ContractRange<rv::ConditionContract> conditions =
      rv::condition_contracts();
  const rv::ContractRange<rv::CtorDefault> defaults = rv::ctor_defaults();

  REQUIRE(commands.size == 173);
  REQUIRE(conditions.size == 53);
  REQUIRE(defaults.size == 37);

  std::map<std::string, int> families;
  int curated_commands = 0;
  int mapped_commands = 0;
  int schema_properties = 0;
  int own_properties = 0;
  std::map<std::string, int> return_classes;
  std::set<std::string> names;
  std::string previous;
  for (const rv::CommandContract& contract : commands) {
    const std::string name = contract.name;
    CHECK(!name.empty());
    CHECK(names.insert(name).second);
    if (!previous.empty()) {
      CHECK(previous < name);
    }
    previous = name;
    families[contract.family] += 1;
    curated_commands += contract.curated ? 1 : 0;
    mapped_commands += contract.schema_mapped ? 1 : 0;
    schema_properties += contract.schema_properties;
    own_properties += contract.own_properties;
    return_classes[contract.return_class] += 1;
  }
  CHECK_EQ(families["BCS"], 157);
  CHECK_EQ(families["CBS"], 12);
  CHECK_EQ(families["BP"], 4);
  CHECK_EQ(curated_commands, 35);
  CHECK_EQ(mapped_commands, 169);
  CHECK_EQ(schema_properties, 962);
  CHECK_EQ(own_properties, 377);
  CHECK_EQ(return_classes["returns_false"], 91);
  CHECK_EQ(return_classes["returns_true_and_false"], 54);
  CHECK_EQ(return_classes["void_or_unspecified"], 13);
  CHECK_EQ(return_classes["returns_false_or_dynamic"], 6);
  CHECK_EQ(return_classes["blueprint_ubergraph_event"], 4);
  CHECK_EQ(return_classes["returns_true"], 3);
  CHECK_EQ(return_classes["returns_dynamic_bool"], 2);

  const rv::CommandContract* wait = rv::find_command_contract("CBS_Command_Wait");
  REQUIRE(wait != nullptr);
  CHECK_EQ(std::string(wait->family), std::string("CBS"));
  CHECK_EQ(std::string(wait->category), std::string("control"));
  CHECK_EQ(std::string(wait->event_kind), std::string("wait"));
  CHECK_EQ(std::string(wait->execute_va), std::string("0x14448f1f0"));
  CHECK_EQ(std::string(wait->slot84_va), std::string("0x147564cc0"));
  CHECK_EQ(std::string(wait->return_class), std::string("returns_true"));
  CHECK(wait->curated);
  CHECK(wait->schema_mapped);
  CHECK_EQ(wait->schema_properties, 4);
  CHECK_EQ(wait->own_properties, 1);
  CHECK_EQ(wait->bp_entry_offset, -1);
  CHECK_EQ(wait->bp_steps, 0);
  CHECK_EQ(wait->bp_latent_resume_pc, -1);

  const rv::CommandContract* jump = rv::find_command_contract("CBS_Command_Jump");
  REQUIRE(jump != nullptr);
  CHECK_EQ(std::string(jump->execute_va), std::string("0x14448e4d0"));
  CHECK_EQ(std::string(jump->return_class), std::string("returns_false"));
  CHECK_EQ(jump->schema_properties, 6);
  CHECK_EQ(jump->own_properties, 3);

  const rv::CommandContract* run_script =
      rv::find_command_contract("CBS_Command_RunScript");
  REQUIRE(run_script != nullptr);
  CHECK_EQ(std::string(run_script->event_kind), std::string("run_script"));
  CHECK_EQ(std::string(run_script->execute_va), std::string("0x14448eb60"));
  CHECK_EQ(std::string(run_script->return_class),
           std::string("returns_false_or_dynamic"));
  CHECK_EQ(run_script->schema_properties, 5);
  CHECK_EQ(run_script->own_properties, 2);

  const rv::CommandContract* dialogue =
      rv::find_command_contract("BCS_ChobiCommand_Dialogue");
  REQUIRE(dialogue != nullptr);
  CHECK_EQ(std::string(dialogue->event_kind), std::string("dialogue"));
  CHECK_EQ(std::string(dialogue->execute_va), std::string("0x144d7c790"));
  CHECK_EQ(std::string(dialogue->return_class), std::string("void_or_unspecified"));
  CHECK(dialogue->curated);
  CHECK_EQ(dialogue->schema_properties, 12);
  CHECK_EQ(dialogue->own_properties, 7);

  struct BpExpectation {
    const char* name;
    int entry;
    int steps;
    int latent_pc;
  };
  const BpExpectation bp_expectations[] = {
      {"BP_ChobiCommand_AddCoinBattleWin_C", 182, 15, 26},
      {"BP_ChobiCommand_HideCoinUI_C", 279, 14, -1},
      {"BP_ChobiCommand_HideSelectGlassGuide_C", 301, 13, -1},
      {"BP_ChobiCommand_ShowSelectGlassGuide_C", 301, 13, -1},
  };
  for (const BpExpectation& expectation : bp_expectations) {
    const rv::CommandContract* contract =
        rv::find_command_contract(expectation.name);
    REQUIRE(contract != nullptr);
    CHECK_EQ(std::string(contract->family), std::string("BP"));
    CHECK_EQ(std::string(contract->execute_va), std::string(""));
    CHECK_EQ(std::string(contract->slot84_va), std::string("0x144486700"));
    CHECK_EQ(std::string(contract->return_class),
             std::string("blueprint_ubergraph_event"));
    CHECK(contract->curated);
    CHECK(!contract->schema_mapped);
    CHECK_EQ(contract->schema_properties, 0);
    CHECK_EQ(contract->bp_entry_offset, expectation.entry);
    CHECK_EQ(contract->bp_steps, expectation.steps);
    CHECK_EQ(contract->bp_latent_resume_pc, expectation.latent_pc);
  }

  int curated_conditions = 0;
  int mapped_conditions = 0;
  int condition_properties = 0;
  int decoded_exports = 0;
  std::map<std::string, int> condition_families;
  std::set<std::string> condition_names;
  previous.clear();
  for (const rv::ConditionContract& contract : conditions) {
    const std::string name = contract.name;
    CHECK(condition_names.insert(name).second);
    if (!previous.empty()) {
      CHECK(previous < name);
    }
    previous = name;
    condition_families[contract.family] += 1;
    curated_conditions += contract.curated ? 1 : 0;
    mapped_conditions += contract.schema_mapped ? 1 : 0;
    condition_properties += contract.schema_properties;
    decoded_exports += contract.decoded_exports;
  }
  CHECK_EQ(condition_families["BCS"], 46);
  CHECK_EQ(condition_families["CBS"], 7);
  CHECK_EQ(curated_conditions, 27);
  CHECK_EQ(mapped_conditions, 41);
  CHECK_EQ(condition_properties, 109);
  CHECK_EQ(decoded_exports, 367);

  const rv::ConditionContract* arg_int =
      rv::find_condition_contract("CBS_Condition_ArgInt");
  REQUIRE(arg_int != nullptr);
  CHECK_EQ(std::string(arg_int->family), std::string("CBS"));
  CHECK_EQ(std::string(arg_int->evaluate_va), std::string("0x14448f3d0"));
  CHECK_EQ(std::string(arg_int->slot84_va), std::string("0x1475658b0"));
  CHECK_EQ(std::string(arg_int->return_class),
           std::string("boolean_condition"));
  CHECK(arg_int->curated);
  CHECK(arg_int->schema_mapped);
  CHECK_EQ(arg_int->schema_properties, 5);
  CHECK_EQ(arg_int->decoded_exports, 59);

  const rv::ConditionContract* result_index =
      rv::find_condition_contract("CBS_Condition_ResultIndex");
  REQUIRE(result_index != nullptr);
  CHECK_EQ(result_index->decoded_exports, 70);
  const rv::ConditionContract* demo_build =
      rv::find_condition_contract("BCS_ChobiCondition_DemoBuild");
  REQUIRE(demo_build != nullptr);
  CHECK_EQ(std::string(demo_build->family), std::string("BCS"));
  CHECK_EQ(std::string(demo_build->return_class),
           std::string("boolean_condition"));
  CHECK_EQ(demo_build->decoded_exports, 13);
  const rv::ConditionContract* game_level =
      rv::find_condition_contract("BCS_ChobiCondition_GameLevel");
  REQUIRE(game_level != nullptr);
  CHECK_EQ(game_level->decoded_exports, 31);

  CHECK(rv::find_command_contract("CBS_Command_DoesNotExist") == nullptr);
  CHECK(rv::find_condition_contract("CBS_Condition_DoesNotExist") == nullptr);
  CHECK(rv::find_command_contract("CBS_Condition_ArgInt") == nullptr);
  CHECK(rv::find_condition_contract("CBS_Command_Wait") == nullptr);

  std::set<std::string> ctor_classes;
  for (const rv::CtorDefault& entry : defaults) {
    ctor_classes.insert(entry.class_name);
  }
  CHECK_EQ(ctor_classes.size(), std::size_t(18));

  const rv::CtorDefault* seconds =
      rv::find_ctor_default("CBS_Command_Wait", "Seconds");
  REQUIRE(seconds != nullptr);
  CHECK(seconds->kind == rv::DefaultKind::Float);
  CHECK_EQ(seconds->float_value, 0.0);

  const rv::CtorDefault* weight =
      rv::find_ctor_default("CBS_Command_Weight", "Weight");
  REQUIRE(weight != nullptr);
  CHECK(weight->kind == rv::DefaultKind::Float);
  CHECK_EQ(weight->float_value, 1.0);

  const rv::CtorDefault* weight_commands =
      rv::find_ctor_default("CBS_Command_Weight", "Commands");
  REQUIRE(weight_commands != nullptr);
  CHECK(weight_commands->kind == rv::DefaultKind::EmptyArray);

  const rv::CtorDefault* result_value =
      rv::find_ctor_default("CBS_Condition_ResultIndex", "Value");
  REQUIRE(result_value != nullptr);
  CHECK(result_value->kind == rv::DefaultKind::Int);
  CHECK_EQ(result_value->int_value, int64_t(1));
  const rv::CtorDefault* result_op =
      rv::find_ctor_default("CBS_Condition_ResultIndex", "Op");
  REQUIRE(result_op != nullptr);
  CHECK(result_op->kind == rv::DefaultKind::Int);
  CHECK_EQ(result_op->int_value, int64_t(0));
  const rv::CtorDefault* arg_int_value =
      rv::find_ctor_default("CBS_Condition_ArgInt", "Value");
  REQUIRE(arg_int_value != nullptr);
  CHECK_EQ(arg_int_value->int_value, int64_t(0));
  const rv::CtorDefault* arg_int_op =
      rv::find_ctor_default("CBS_Condition_ArgInt", "Op");
  REQUIRE(arg_int_op != nullptr);
  CHECK_EQ(arg_int_op->int_value, int64_t(0));

  const rv::CtorDefault* run_script_script =
      rv::find_ctor_default("CBS_Command_RunScript", "Script");
  REQUIRE(run_script_script != nullptr);
  CHECK(run_script_script->kind == rv::DefaultKind::Null);

  const rv::CtorDefault* jump_backward =
      rv::find_ctor_default("CBS_Command_Jump", "bBackward");
  REQUIRE(jump_backward != nullptr);
  CHECK(jump_backward->kind == rv::DefaultKind::Bool);
  CHECK(!jump_backward->bool_value);

  const rv::CtorDefault* fade_in_wait =
      rv::find_ctor_default("BCS_ChobiCommand_FadeIn", "Wait");
  REQUIRE(fade_in_wait != nullptr);
  CHECK(fade_in_wait->kind == rv::DefaultKind::Bool);
  CHECK(fade_in_wait->bool_value);
  const rv::CtorDefault* fade_in_duration =
      rv::find_ctor_default("BCS_ChobiCommand_FadeIn", "Duration");
  REQUIRE(fade_in_duration != nullptr);
  CHECK_EQ(fade_in_duration->float_value, 1.0);

  const rv::CtorDefault* fade_out_color =
      rv::find_ctor_default("BCS_ChobiCommand_FadeOut", "Color");
  REQUIRE(fade_out_color != nullptr);
  CHECK(fade_out_color->kind == rv::DefaultKind::Int);
  CHECK_EQ(fade_out_color->int_value, int64_t(4278190080LL));
  const rv::CtorDefault* fade_out_wait =
      rv::find_ctor_default("BCS_ChobiCommand_FadeOut", "Wait");
  REQUIRE(fade_out_wait != nullptr);
  CHECK(fade_out_wait->bool_value);

  const rv::CtorDefault* hide_blackout_duration =
      rv::find_ctor_default("BCS_ChobiCommand_HideComicBlackOut", "Duration");
  REQUIRE(hide_blackout_duration != nullptr);
  CHECK_EQ(hide_blackout_duration->float_value, 0.5);
  const rv::CtorDefault* hide_blackout_wait =
      rv::find_ctor_default("BCS_ChobiCommand_HideComicBlackOut", "Wait");
  REQUIRE(hide_blackout_wait != nullptr);
  CHECK(!hide_blackout_wait->bool_value);

  const rv::CtorDefault* bgm_keep =
      rv::find_ctor_default("BCS_ChobiCommand_PlayBGM", "bKeepAfterScriptEnd");
  REQUIRE(bgm_keep != nullptr);
  CHECK(bgm_keep->kind == rv::DefaultKind::Bool);
  CHECK(!bgm_keep->bool_value);
  const rv::CtorDefault* bgm_fade_in =
      rv::find_ctor_default("BCS_ChobiCommand_PlayBGM", "FadeInTime");
  REQUIRE(bgm_fade_in != nullptr);
  CHECK_EQ(bgm_fade_in->float_value, 1.0);
  const rv::CtorDefault* bgm_fade_out =
      rv::find_ctor_default("BCS_ChobiCommand_PlayBGM", "FadeOutTime");
  REQUIRE(bgm_fade_out != nullptr);
  CHECK_EQ(bgm_fade_out->float_value, 1.0);

  CHECK(rv::find_ctor_default("CBS_Command_Wait", "Missing") == nullptr);
  CHECK(rv::find_ctor_default("Missing", "Seconds") == nullptr);
}

// ---------------------------------------------------------------------------
// VM core state machine
// ---------------------------------------------------------------------------
TEST_CASE("event_recovered_vm_agent29.core_state_machine") {
  const story::ScriptLibrary lib = make_library(simple_asset(
      "/Game/Test/CS_Comments", ints({1, 2}),
      Json::Array{make_export(1, "CBS_Command_Comment"),
                  make_export(2, "CBS_Command_Label")}));
  REQUIRE(lib.size() == 1);

  rv::RecoveredVm vm(lib, {});
  CHECK_EQ(vm.start("/Game/Test/CS_Comments"), std::string("stopped"));
  CHECK(vm.state() == rv::VmState::Stopped);
  CHECK_EQ(vm.ticks(), 2);
  CHECK_EQ(vm.dispatched_commands().size(), std::size_t(2));
  CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_Comment"));
  CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_Label"));
  CHECK_EQ(vm.dispatched_conditions().size(), std::size_t(0));
  CHECK_EQ(vm.diagnostics().size(), std::size_t(0));
  CHECK_EQ(vm.bp_executions().size(), std::size_t(0));
  REQUIRE(vm.events().size() == 2);
  CHECK_EQ(vm.events()[0].kind, std::string("command_enter"));
  CHECK_EQ(vm.events()[0].class_name, std::string("CBS_Command_Comment"));
  CHECK_EQ(vm.events()[0].asset_path, std::string("/Game/Test/CS_Comments"));
  CHECK_EQ(vm.events()[0].export_index, 1);
  CHECK_EQ(vm.events()[0].tick, 1);
  CHECK_EQ(vm.events()[1].class_name, std::string("CBS_Command_Label"));
  CHECK_EQ(vm.events()[1].tick, 2);
  CHECK(vm.frames().empty());
  CHECK(vm.callbacks().empty());
  CHECK_EQ(vm.generation(), 1);
  CHECK_EQ(vm.sequence(), 2);
  CHECK_EQ(vm.run_depth(), 1);
  REQUIRE(vm.run_stack().size() == std::size_t(1));
  CHECK_EQ(vm.run_stack()[0], std::string("/Game/Test/CS_Comments"));
  CHECK(vm.current_command() == nullptr);
  REQUIRE(vm.last_command() != nullptr);
  CHECK_EQ(vm.last_command()->class_name, std::string("CBS_Command_Label"));
  CHECK_EQ(vm.last_command()->finished, 1);
  CHECK_EQ(vm.commands().size(), std::size_t(2));
  CHECK_EQ(vm.commands()[0].export_index, 1);
  CHECK_EQ(vm.commands()[1].export_index, 2);
  CHECK_EQ(vm.commands()[0].generation, 1);
  CHECK_EQ(vm.commands()[0].sequence, 1);
  CHECK_EQ(vm.commands()[1].sequence, 2);
  CHECK(!vm.has_error());

  // post_exec only accepts the current command; after completion the command
  // is no longer current. jump_handler also rejects stopped state.
  rv::RuntimeCommand& last =
      const_cast<rv::RuntimeCommand&>(*vm.last_command());
  CHECK(!vm.post_exec(last));
  CHECK(!vm.jump_handler(*vm.last_command()));

  // start requires idle state (second start records an error).
  CHECK_EQ(vm.start("/Game/Test/CS_Comments"), std::string("error"));
  CHECK(vm.has_error());
  CHECK_EQ(vm.status(), std::string("error"));

  rv::RecoveredVm missing_start(lib, {});
  CHECK_EQ(missing_start.start("/Game/Test/CS_Nope"), std::string("error"));
  CHECK(missing_start.error().find("unknown script asset") !=
        std::string::npos);
  CHECK(missing_start.state() == rv::VmState::Aborting);

  // Tick budget: aborts through stop_run(forced=true) and is one-shot.
  rv::VmConfig budget_config;
  budget_config.max_ticks = 1;
  rv::RecoveredVm budget_vm(lib, budget_config);
  CHECK_EQ(budget_vm.start("/Game/Test/CS_Comments"),
           std::string("tick_budget_exceeded"));
  CHECK_EQ(budget_vm.ticks(), 1);
  CHECK_EQ(budget_vm.dispatched_commands().size(), std::size_t(1));
  CHECK(budget_vm.state() == rv::VmState::Stopped);
  budget_vm.stop_run(false);
  CHECK_EQ(budget_vm.status(), std::string("tick_budget_exceeded"));
  CHECK_EQ(budget_vm.start("/Game/Test/CS_Comments"), std::string("error"));

  // stop_run is idempotent: once the VM has stopped naturally, a later
  // forced stop is ignored (mirrors the reference _stopped one-shot guard).
  rv::RecoveredVm stop_vm(lib, {});
  CHECK_EQ(stop_vm.start("/Game/Test/CS_Comments"), std::string("stopped"));
  stop_vm.stop_run(true);
  CHECK_EQ(stop_vm.status(), std::string("stopped"));
  CHECK(stop_vm.state() == rv::VmState::Stopped);
}

TEST_CASE("event_recovered_vm_agent29.wait_and_async_resume") {
  const story::ScriptLibrary wait_lib = make_library(simple_asset(
      "/Game/Test/CS_Wait", ints({1, 2, 4}),
      Json::Array{
          make_export_with_props(
              1, "CBS_Command_Wait",
              {make_prop("Seconds", "FloatProperty", Json(0.25))}),
          make_export(2, "CBS_Command_Comment"),
          make_export_with_props(
              4, "CBS_Command_Wait",
              {make_prop("Seconds", "FloatProperty", Json(-3.0))})}));
  REQUIRE(wait_lib.size() == 1);

  // Auto-resume (default): Wait returns true -> waiting + callback; loop pops
  // the matching callback, marks finished and post_exec -> next command runs.
  rv::RecoveredVm auto_vm(wait_lib, {});
  CHECK_EQ(auto_vm.start("/Game/Test/CS_Wait"), std::string("stopped"));
  CHECK_EQ(auto_vm.ticks(), 3);
  REQUIRE(auto_vm.dispatched_commands().size() == std::size_t(3));
  CHECK_EQ(auto_vm.dispatched_commands()[0], std::string("CBS_Command_Wait"));
  CHECK_EQ(auto_vm.dispatched_commands()[1], std::string("CBS_Command_Comment"));
  CHECK_EQ(auto_vm.dispatched_commands()[2], std::string("CBS_Command_Wait"));
  REQUIRE(auto_vm.commands().size() == std::size_t(3));
  CHECK_EQ(auto_vm.commands()[0].wait_flag, 1);
  CHECK_EQ(auto_vm.commands()[0].wait_seconds, 0.25f);
  CHECK_EQ(auto_vm.commands()[0].wait_delay_seconds, 0.25f);
  CHECK(!auto_vm.commands()[0].wait_aborted);
  CHECK(auto_vm.commands()[0].wait_callback_registered);
  CHECK(!auto_vm.commands()[0].wait_timer_allocated);
  CHECK_EQ(auto_vm.commands()[0].finished, 1);
  // Seconds is loaded as float32 at cmd+0x80 and passed unchanged to
  // wait_helper; only ctx+0x135 (aborting) forces the delay to zero.
  CHECK_EQ(auto_vm.commands()[2].wait_seconds, -3.0f);
  CHECK_EQ(auto_vm.commands()[2].wait_delay_seconds, -3.0f);
  CHECK(!auto_vm.commands()[2].wait_aborted);
  CHECK(auto_vm.commands()[2].wait_callback_registered);
  CHECK_EQ(auto_vm.commands()[2].finished, 1);
  CHECK(auto_vm.state() == rv::VmState::Stopped);
  CHECK(auto_vm.callbacks().empty());

  // Omitted Seconds materialises the recovered ctor default 0.0.
  const story::ScriptLibrary default_wait = make_library(simple_asset(
      "/Game/Test/CS_WaitDefault", ints({1}),
      Json::Array{make_export(1, "CBS_Command_Wait")}));
  rv::RecoveredVm default_vm(default_wait, {});
  CHECK_EQ(default_vm.start("/Game/Test/CS_WaitDefault"),
           std::string("stopped"));
  REQUIRE(default_vm.commands().size() == std::size_t(1));
  CHECK_EQ(default_vm.commands()[0].wait_flag, 1);
  CHECK_EQ(default_vm.commands()[0].wait_seconds, 0.0f);
  CHECK_EQ(default_vm.commands()[0].wait_delay_seconds, 0.0f);
  CHECK(default_vm.commands()[0].wait_callback_registered);

  // auto_resume=false: Wait leaves the VM in Waiting with one pending callback
  // and a live current command. loop() maps running+Waiting to status
  // "stopped" exactly like the reference model.
  rv::VmConfig manual_config;
  manual_config.auto_resume = false;
  rv::RecoveredVm manual_vm(wait_lib, manual_config);
  CHECK_EQ(manual_vm.start("/Game/Test/CS_Wait"), std::string("stopped"));
  CHECK(manual_vm.state() == rv::VmState::Waiting);
  CHECK_EQ(manual_vm.ticks(), 1);
  CHECK_EQ(manual_vm.dispatched_commands().size(), std::size_t(1));
  REQUIRE(manual_vm.callbacks().size() == std::size_t(1));
  CHECK(manual_vm.callbacks()[0].cmd == manual_vm.current_command());
  CHECK_EQ(manual_vm.callbacks()[0].generation, manual_vm.generation());
  CHECK_EQ(manual_vm.callbacks()[0].sequence, manual_vm.sequence());
  REQUIRE(manual_vm.current_command() != nullptr);
  CHECK_EQ(manual_vm.current_command()->class_name,
           std::string("CBS_Command_Wait"));
  CHECK_EQ(manual_vm.current_command()->wait_flag, 1);
  CHECK_EQ(manual_vm.current_command()->wait_seconds, 0.25f);
  CHECK_EQ(manual_vm.current_command()->wait_delay_seconds, 0.25f);
  CHECK(manual_vm.current_command()->wait_callback_registered);
  CHECK_EQ(manual_vm.current_command()->finished, 0);
  CHECK_EQ(manual_vm.status(), std::string("stopped"));
  CHECK_EQ(manual_vm.loop(), std::string("stopped"));
  CHECK(manual_vm.state() == rv::VmState::Waiting);
  CHECK_EQ(manual_vm.ticks(), 1);

  // Manual resume: post_exec on the current command flips it finished, sets
  // state Active, consumes post_exec; the next loop() executes the Comment and
  // then parks on the second Wait because auto_resume is false.
  CHECK(manual_vm.post_exec(*manual_vm.current_command()));
  CHECK(manual_vm.state() == rv::VmState::Active);
  CHECK(manual_vm.current_command() == nullptr);
  CHECK_EQ(manual_vm.commands()[0].finished, 1);
  CHECK_EQ(manual_vm.loop(), std::string("stopped"));
  CHECK(manual_vm.state() == rv::VmState::Waiting);
  CHECK_EQ(manual_vm.ticks(), 3);
  REQUIRE(manual_vm.dispatched_commands().size() == std::size_t(3));
  CHECK_EQ(manual_vm.dispatched_commands()[1],
           std::string("CBS_Command_Comment"));
  CHECK_EQ(manual_vm.dispatched_commands()[2],
           std::string("CBS_Command_Wait"));
  // Manual post_exec does not pop the queued callback (reference quirk:
  // post_exec only clears current_cmd/state), so the stale callback for the
  // first Wait remains ahead of the fresh callback for the second Wait.
  REQUIRE(manual_vm.callbacks().size() == std::size_t(2));
  CHECK(manual_vm.callbacks()[0].cmd == &manual_vm.commands()[0]);
  CHECK_EQ(manual_vm.callbacks()[0].generation, manual_vm.generation());
  CHECK_EQ(manual_vm.callbacks()[0].sequence, 1);
  CHECK_EQ(manual_vm.commands()[0].finished, 1);
  REQUIRE(manual_vm.current_command() != nullptr);
  CHECK(manual_vm.callbacks()[1].cmd == manual_vm.current_command());
  CHECK_EQ(manual_vm.callbacks()[1].generation, manual_vm.generation());
  CHECK_EQ(manual_vm.callbacks()[1].sequence, 3);
  CHECK_EQ(manual_vm.current_command()->wait_seconds, -3.0f);
  CHECK_EQ(manual_vm.current_command()->wait_delay_seconds, -3.0f);
  CHECK_EQ(manual_vm.current_command()->finished, 0);
  // Resume the final Wait manually and drain the script.
  CHECK(manual_vm.post_exec(*manual_vm.current_command()));
  CHECK_EQ(manual_vm.loop(), std::string("stopped"));
  CHECK(manual_vm.state() == rv::VmState::Stopped);
  CHECK_EQ(manual_vm.ticks(), 3);
  REQUIRE(manual_vm.dispatched_commands().size() == std::size_t(3));
  CHECK(manual_vm.callbacks().empty());
  CHECK_EQ(manual_vm.commands()[2].finished, 1);

  // Abort while Waiting increments the generation first, so queued callbacks
  // and pending commands are invalidated; stop_run is called without force.
  rv::RecoveredVm abort_vm(wait_lib, manual_config);
  CHECK_EQ(abort_vm.start("/Game/Test/CS_Wait"), std::string("stopped"));
  CHECK(abort_vm.state() == rv::VmState::Waiting);
  CHECK_EQ(abort_vm.generation(), 1);
  CHECK(abort_vm.abort());
  CHECK_EQ(abort_vm.generation(), 2);
  CHECK(abort_vm.state() == rv::VmState::Stopped);
  CHECK_EQ(abort_vm.status(), std::string("stopped"));
  CHECK(abort_vm.frames().empty());
  CHECK(abort_vm.callbacks().empty());
  CHECK(abort_vm.current_command() == nullptr);
  CHECK(abort_vm.jump_target() == nullptr);
  CHECK(!abort_vm.abort());
  CHECK_EQ(abort_vm.generation(), 2);
  CHECK_EQ(abort_vm.ticks(), 1);

  // abort() on an idle VM is rejected.
  rv::RecoveredVm idle_vm(wait_lib, manual_config);
  CHECK(idle_vm.state() == rv::VmState::Idle);
  CHECK(!idle_vm.abort());
  CHECK_EQ(idle_vm.generation(), 0);
}

TEST_CASE("event_recovered_vm_agent29.errors_fail_loudly") {
  // Unknown command class.
  const story::ScriptLibrary unknown_command = make_library(simple_asset(
      "/Game/Test/CS_UnknownCommand", ints({1}),
      Json::Array{make_export(1, "BCS_ChobiCommand_NotARealClass")}));
  rv::RecoveredVm vm(unknown_command, {});
  CHECK_EQ(vm.start("/Game/Test/CS_UnknownCommand"), std::string("error"));
  CHECK(vm.has_error());
  CHECK(vm.error().find("unknown command class") != std::string::npos);
  CHECK(vm.error().find("BCS_ChobiCommand_NotARealClass") != std::string::npos);
  CHECK_EQ(vm.status(), std::string("error"));
  CHECK(vm.state() == rv::VmState::Aborting);
  CHECK_EQ(vm.ticks(), 1);
  CHECK_EQ(vm.dispatched_commands().size(), std::size_t(1));

  // Condition class used as a command.
  const story::ScriptLibrary condition_as_command = make_library(simple_asset(
      "/Game/Test/CS_ConditionAsCommand", ints({1}),
      Json::Array{make_export(1, "CBS_Condition_ArgInt")}));
  rv::RecoveredVm cond_cmd_vm(condition_as_command, {});
  CHECK_EQ(cond_cmd_vm.start("/Game/Test/CS_ConditionAsCommand"),
           std::string("error"));
  CHECK(cond_cmd_vm.error().find("condition used as command") !=
        std::string::npos);
  CHECK_EQ(cond_cmd_vm.ticks(), 1);

  // Unknown command export referenced from a frame.
  const story::ScriptLibrary unknown_export = make_library(simple_asset(
      "/Game/Test/CS_UnknownExport", ints({7})));
  rv::RecoveredVm export_vm(unknown_export, {});
  CHECK_EQ(export_vm.start("/Game/Test/CS_UnknownExport"),
           std::string("error"));
  CHECK(export_vm.error().find("unknown command export 7") !=
        std::string::npos);
  CHECK_EQ(export_vm.ticks(), 0);

  // If with a condition export whose class is unknown.
  const story::ScriptLibrary unknown_condition = make_library(simple_asset(
      "/Game/Test/CS_UnknownCondition", ints({1}),
      Json::Array{
          make_export_with_props(1, "CBS_Command_If",
                                 {make_prop("Conditions", "ArrayProperty",
                                            ints({2})),
                                  make_prop("ThenCommands", "ArrayProperty",
                                            ints({3}))}),
          make_export(2, "BCS_ChobiCondition_NotARealClass"),
          make_export(3, "CBS_Command_Comment")}));
  rv::RecoveredVm cond_vm(unknown_condition, {});
  CHECK_EQ(cond_vm.start("/Game/Test/CS_UnknownCondition"),
           std::string("error"));
  CHECK(cond_vm.error().find("unknown condition class") != std::string::npos);
  CHECK_EQ(cond_vm.dispatched_conditions().size(), std::size_t(1));
  CHECK_EQ(cond_vm.dispatched_conditions()[0],
           std::string("BCS_ChobiCondition_NotARealClass"));
  CHECK_EQ(cond_vm.ticks(), 2);
  CHECK_EQ(cond_vm.dispatched_commands().size(), std::size_t(1));

  // Evaluating an unknown condition export index records an error.
  rv::RecoveredVm missing_cond(unknown_condition, {});
  const rv::ConditionResult missing_result =
      missing_cond.evaluate_condition_export("/Game/Test/CS_UnknownCondition",
                                             999);
  CHECK(!missing_result.value);
  CHECK(missing_result.export_value == nullptr);
  CHECK(missing_cond.has_error());
  CHECK(missing_cond.error().find("unknown condition export 999") !=
        std::string::npos);
  CHECK_EQ(missing_cond.ticks(), 1);
  REQUIRE(missing_cond.dispatched_conditions().size() == std::size_t(1));
  CHECK_EQ(missing_cond.dispatched_conditions()[0], std::string(""));
}

namespace {

Json obj(std::initializer_list<std::pair<const char*, Json>> items) {
  Json::Object object;
  for (const auto& item : items) {
    object[item.first] = item.second;
  }
  return Json(std::move(object));
}

constexpr const char* kConditionAsset = "/Game/Test/CS_Conditions";

constexpr int kBoolTrue = 1;
constexpr int kBoolFalse = 2;
constexpr int kBoolBValueTrue = 3;
constexpr int kBoolValueTrueNegated = 4;
constexpr int kArgBool = 5;
constexpr int kArgIntEq2 = 6;
constexpr int kArgIntLe2 = 7;
constexpr int kArgIntGe2 = 8;
constexpr int kArgIntGt2 = 9;
constexpr int kArgIntNe2 = 10;
constexpr int kArgIntDefaultZero = 11;
constexpr int kResultDefault = 12;
constexpr int kResultGe2 = 13;
constexpr int kResultGt2 = 14;
constexpr int kResultNe1 = 15;
constexpr int kResultTagWin = 16;
constexpr int kResultTagValueLose = 17;
constexpr int kResultTagDefault = 18;
constexpr int kArgTagKey = 19;
constexpr int kArgTagNone = 20;
constexpr int kArgTagValueAlt = 21;
constexpr int kRandomHalf = 22;
constexpr int kRandomSixTenths = 23;
constexpr int kRandomZero = 24;
constexpr int kRandomOne = 25;
constexpr int kRandomValueQuarter = 26;
constexpr int kRandomOverOne = 27;
constexpr int kRandomNegative = 28;
constexpr int kDemoBuild = 29;
constexpr int kDemoBuildNegated = 30;
constexpr int kGameLevel = 31;
constexpr int kGameLevelNegated = 32;
constexpr int kArgIntZeroNegated = 33;
constexpr int kResultEqualEnum = 34;
constexpr int kArgIntLtEnum = 35;
constexpr int kArgIntNeEnum = 36;
constexpr int kArgIntGtEnum = 37;
constexpr int kArgIntBadOp = 38;
constexpr int kArgTagAlt = 39;
constexpr int kArgIntEqEnum = 40;
constexpr int kBoolBValueFalse = 41;
constexpr int kChallengeMode = 42;
constexpr int kRandomDefault = 43;
constexpr int kCommandAsCondition = 44;
constexpr int kCaseTrueTrue = 50;
constexpr int kCaseTrueFalse = 51;
constexpr int kCaseEmpty = 52;
constexpr int kCaseEmptyStopped = 53;
constexpr int kCaseOneTrue = 54;

story::ScriptLibrary condition_test_library() {
  return condition_library(Json::Array{
      make_export_with_props(
          kBoolTrue, "CBS_Condition_Bool",
          {make_prop("Value", "BoolProperty", Json(true))}),
      make_export_with_props(
          kBoolFalse, "CBS_Condition_Bool",
          {make_prop("Value", "BoolProperty", Json(false))}),
      make_export_with_props(
          kBoolBValueTrue, "CBS_Condition_Bool",
          {make_prop("bValue", "BoolProperty", Json(true))}),
      make_export_with_props(
          kBoolValueTrueNegated, "CBS_Condition_Bool",
          {make_prop("Value", "BoolProperty", Json(true)),
           make_prop("bNegate", "BoolProperty", Json(true))}),
      make_export_with_props(
          kArgBool, "CBS_Condition_ArgBool",
          {make_prop("Key", "NameProperty", Json("IsFirst"))}),
      make_export_with_props(
          kArgIntEq2, "CBS_Condition_ArgInt",
          {make_prop("Key", "NameProperty", Json("FamSkillID")),
           make_prop("Value", "IntProperty", Json(2))}),
      make_export_with_props(
          kArgIntLe2, "CBS_Condition_ArgInt",
          {make_prop("Key", "NameProperty", Json("FamSkillID")),
           make_prop("Value", "IntProperty", Json(2)),
           make_prop("Op", "EnumProperty",
                     Json("ECBS_CompareOp::LessOrEqual"))}),
      make_export_with_props(
          kArgIntGe2, "CBS_Condition_ArgInt",
          {make_prop("Key", "NameProperty", Json("FamSkillID")),
           make_prop("Value", "IntProperty", Json(2)),
           make_prop("Op", "EnumProperty",
                     Json("ECBS_CompareOp::GreaterOrEqual"))}),
      make_export_with_props(
          kArgIntGt2, "CBS_Condition_ArgInt",
          {make_prop("Key", "NameProperty", Json("FamSkillID")),
           make_prop("Value", "IntProperty", Json(2)),
           make_prop("Op", "IntProperty", Json(4))}),
      make_export_with_props(
          kArgIntNe2, "CBS_Condition_ArgInt",
          {make_prop("Key", "NameProperty", Json("FamSkillID")),
           make_prop("Value", "IntProperty", Json(2)),
           make_prop("Op", "IntProperty", Json(1))}),
      make_export_with_props(
          kArgIntDefaultZero, "CBS_Condition_ArgInt",
          {make_prop("Key", "NameProperty", Json("FamSkillID"))}),
      make_export(kResultDefault, "CBS_Condition_ResultIndex"),
      make_export_with_props(
          kResultGe2, "CBS_Condition_ResultIndex",
          {make_prop("Value", "IntProperty", Json(2)),
           make_prop("Op", "EnumProperty",
                     Json("ECBS_CompareOp::GreaterOrEqual"))}),
      make_export_with_props(
          kResultGt2, "CBS_Condition_ResultIndex",
          {make_prop("Value", "IntProperty", Json(2)),
           make_prop("Op", "IntProperty", Json(4))}),
      make_export_with_props(
          kResultNe1, "CBS_Condition_ResultIndex",
          {make_prop("Value", "IntProperty", Json(1)),
           make_prop("Op", "IntProperty", Json(1))}),
      make_export_with_props(
          kResultTagWin, "CBS_Condition_ResultTag",
          {make_prop("Tag", "NameProperty", Json("Win"))}),
      make_export_with_props(
          kResultTagValueLose, "CBS_Condition_ResultTag",
          {make_prop("Value", "NameProperty", Json("Lose"))}),
      make_export(kResultTagDefault, "CBS_Condition_ResultTag"),
      make_export_with_props(
          kArgTagKey, "CBS_Condition_ArgTag",
          {make_prop("Key", "NameProperty", Json("Item")),
           make_prop("Tag", "NameProperty", Json("Key"))}),
      make_export_with_props(
          kArgTagNone, "CBS_Condition_ArgTag",
          {make_prop("Key", "NameProperty", Json("Item")),
           make_prop("Tag", "NameProperty", Json("None"))}),
      make_export_with_props(
          kArgTagValueAlt, "CBS_Condition_ArgTag",
          {make_prop("Key", "NameProperty", Json("Item")),
           make_prop("Value", "NameProperty", Json("Alt"))}),
      make_export_with_props(
          kRandomHalf, "CBS_Condition_Random",
          {make_prop("Probability", "FloatProperty", Json(0.5))}),
      make_export_with_props(
          kRandomSixTenths, "CBS_Condition_Random",
          {make_prop("Probability", "FloatProperty", Json(0.6))}),
      make_export_with_props(
          kRandomZero, "CBS_Condition_Random",
          {make_prop("Probability", "FloatProperty", Json(0))}),
      make_export_with_props(
          kRandomOne, "CBS_Condition_Random",
          {make_prop("Probability", "FloatProperty", Json(1))}),
      make_export_with_props(
          kRandomValueQuarter, "CBS_Condition_Random",
          {make_prop("Value", "FloatProperty", Json(0.25))}),
      make_export_with_props(
          kRandomOverOne, "CBS_Condition_Random",
          {make_prop("Probability", "FloatProperty", Json(1.5))}),
      make_export_with_props(
          kRandomNegative, "CBS_Condition_Random",
          {make_prop("Probability", "FloatProperty", Json(-1.0))}),
      make_export(kDemoBuild, "BCS_ChobiCondition_DemoBuild"),
      make_export_with_props(
          kDemoBuildNegated, "BCS_ChobiCondition_DemoBuild",
          {make_prop("bNegate", "BoolProperty", Json(true))}),
      make_export(kGameLevel, "BCS_ChobiCondition_GameLevel"),
      make_export_with_props(
          kGameLevelNegated, "BCS_ChobiCondition_GameLevel",
          {make_prop("bNegate", "BoolProperty", Json(true))}),
      make_export_with_props(
          kArgIntZeroNegated, "CBS_Condition_ArgInt",
          {make_prop("Key", "NameProperty", Json("FamSkillID")),
           make_prop("Value", "IntProperty", Json(0)),
           make_prop("bNegate", "BoolProperty", Json(true))}),
      make_export_with_props(
          kResultEqualEnum, "CBS_Condition_ResultIndex",
          {make_prop("Value", "IntProperty", Json(1)),
           make_prop("Op", "EnumProperty", Json("ECBS_CompareOp::Equal"))}),
      make_export_with_props(
          kArgIntLtEnum, "CBS_Condition_ArgInt",
          {make_prop("Key", "NameProperty", Json("FamSkillID")),
           make_prop("Value", "IntProperty", Json(2)),
           make_prop("Op", "EnumProperty", Json("ECBS_CompareOp::Less"))}),
      make_export_with_props(
          kArgIntNeEnum, "CBS_Condition_ArgInt",
          {make_prop("Key", "NameProperty", Json("FamSkillID")),
           make_prop("Value", "IntProperty", Json(2)),
           make_prop("Op", "EnumProperty", Json("ECBS_CompareOp::NotEqual"))}),
      make_export_with_props(
          kArgIntGtEnum, "CBS_Condition_ArgInt",
          {make_prop("Key", "NameProperty", Json("FamSkillID")),
           make_prop("Value", "IntProperty", Json(2)),
           make_prop("Op", "EnumProperty", Json("ECBS_CompareOp::Greater"))}),
      make_export_with_props(
          kArgIntBadOp, "CBS_Condition_ArgInt",
          {make_prop("Key", "NameProperty", Json("FamSkillID")),
           make_prop("Value", "IntProperty", Json(0)),
           make_prop("Op", "IntProperty", Json(-1))}),
      make_export_with_props(
          kArgTagAlt, "CBS_Condition_ArgTag",
          {make_prop("Key", "NameProperty", Json("Item")),
           make_prop("Tag", "NameProperty", Json("Alt"))}),
      make_export_with_props(
          kArgIntEqEnum, "CBS_Condition_ArgInt",
          {make_prop("Key", "NameProperty", Json("FamSkillID")),
           make_prop("Value", "IntProperty", Json(2)),
           make_prop("Op", "IntProperty", Json(0))}),
      make_export_with_props(
          kBoolBValueFalse, "CBS_Condition_Bool",
          {make_prop("bValue", "BoolProperty", Json(false))}),
      make_export(kChallengeMode, "BCS_ChobiCondition_ChallengeMode"),
      make_export(kRandomDefault, "CBS_Condition_Random"),
      make_export(kCommandAsCondition, "CBS_Command_Comment"),
      make_export_with_props(
          kCaseTrueTrue, "CBS_Command_Case",
          {make_prop("Conditions", "ArrayProperty",
                     ints({kBoolTrue, kBoolBValueTrue})),
           make_prop("Commands", "ArrayProperty", ints({kCommandAsCondition}))}),
      make_export_with_props(
          kCaseTrueFalse, "CBS_Command_Case",
          {make_prop("Conditions", "ArrayProperty",
                     ints({kBoolTrue, kBoolFalse})),
           make_prop("Commands", "ArrayProperty", ints({kCommandAsCondition}))}),
      make_export_with_props(kCaseEmpty, "CBS_Command_Case",
                             {make_prop("Conditions", "ArrayProperty",
                                        Json::array())}),
      make_export_with_props(kCaseEmptyStopped, "CBS_Command_Case",
                             {make_prop("Conditions", "ArrayProperty",
                                        Json::array())}),
      make_export_with_props(
          kCaseOneTrue, "CBS_Command_Case",
          {make_prop("Conditions", "ArrayProperty", ints({kBoolTrue}))}),
  });
}

rv::VmConfig make_args_config(Json args) {
  rv::VmConfig config;
  config.args = std::move(args);
  return config;
}

}  // namespace

// ---------------------------------------------------------------------------
// Conditions: 7 CBS condition classes, BCS policy/negation and hooks
// ---------------------------------------------------------------------------
TEST_CASE("event_recovered_vm_agent29.conditions_cbs_and_policy") {
  const story::ScriptLibrary lib = condition_test_library();
  REQUIRE(lib.size() == 1);

  auto ev = [](rv::RecoveredVm& vm, int index) {
    return vm.evaluate_condition_export(kConditionAsset, index).value;
  };

  // ---- default policy all_false, no args, rng=0, result_index=0,
  // result_tag="None" ------------------------------------------------------
  {
    rv::VmConfig default_config;
    default_config.rand_source = []() { return 0; };
    rv::RecoveredVm vm(lib, default_config);
    const rv::ConditionResult first =
        vm.evaluate_condition_export(kConditionAsset, kBoolTrue);
    CHECK(first.value);
    REQUIRE(first.export_value != nullptr);
    CHECK_EQ(first.export_value->export_index, kBoolTrue);
    CHECK_EQ(first.export_value->class_name, std::string("CBS_Condition_Bool"));
    int evals = 1;
    auto check = [&](int index, bool expected) {
      CHECK_EQ(ev(vm, index), expected);
      ++evals;
    };
    check(kBoolFalse, false);
    check(kBoolBValueTrue, true);
    check(kBoolBValueFalse, false);
    check(kBoolValueTrueNegated, false);
    check(kArgBool, false);
    check(kArgIntEq2, false);
    check(kArgIntZeroNegated, true);
    check(kArgIntBadOp, false);
    check(kDemoBuild, false);
    check(kDemoBuildNegated, true);
    check(kGameLevel, false);
    check(kGameLevelNegated, true);
    check(kChallengeMode, false);
    // ResultIndex defaults Op=0 (Equal), Value=1; result_index=0.
    check(kResultDefault, false);
    check(kResultGe2, false);
    check(kResultGt2, false);
    check(kResultNe1, true);
    check(kResultTagWin, false);
    check(kResultTagValueLose, false);
    check(kResultTagDefault, true);
    check(kArgTagKey, false);
    check(kArgTagNone, false);
    check(kArgTagValueAlt, false);
    check(kArgTagAlt, false);
    // Random with rand()=0 -> float32 roll = 0.0f; strict probability > roll.
    check(kRandomHalf, true);
    check(kRandomSixTenths, true);
    check(kRandomZero, false);
    check(kRandomOne, true);
    check(kRandomValueQuarter, true);
    check(kRandomOverOne, true);
    check(kRandomNegative, false);
    check(kRandomDefault, true);
    check(kCommandAsCondition, false);
    CHECK(vm.has_error());
    CHECK(vm.error().find("unknown condition class") != std::string::npos);
    CHECK_EQ(vm.ticks(), evals);
    CHECK_EQ(vm.dispatched_conditions().size(),
             static_cast<std::size_t>(evals));
    CHECK_EQ(vm.dispatched_conditions().back(),
             std::string("CBS_Command_Comment"));
  }

  // ---- policy all_true, no args -----------------------------------------
  {
    rv::VmConfig config;
    config.condition_policy = rv::ConditionPolicy::AllTrue;
    rv::RecoveredVm vm(lib, config);
    CHECK(ev(vm, kArgBool));
    CHECK(ev(vm, kArgIntEq2));
    CHECK(ev(vm, kArgIntDefaultZero));
    CHECK(ev(vm, kArgTagKey));
    CHECK(!ev(vm, kArgIntZeroNegated));  // raw true XOR bNegate true
    CHECK(!ev(vm, kDemoBuild));          // DemoBuild raw is always false
    CHECK(ev(vm, kDemoBuildNegated));    // false XOR true
    CHECK(ev(vm, kGameLevel));
    CHECK(!ev(vm, kGameLevelNegated));
    CHECK(ev(vm, kChallengeMode));
    CHECK(ev(vm, kBoolTrue));
    CHECK(!ev(vm, kBoolFalse));
    CHECK(!ev(vm, kBoolValueTrueNegated));
    CHECK(ev(vm, kResultNe1));           // 0 != 1 regardless of policy
    CHECK(!ev(vm, kResultDefault));      // 0 == 1 false
    CHECK(ev(vm, kRandomDefault));
  }

  // ---- arguments object: ArgBool / ArgInt / ArgTag ----------------------
  {
    rv::RecoveredVm vm(lib, make_args_config(obj({
                          {"IsFirst", Json(true)},
                          {"FamSkillID", Json(2)},
                          {"Item", Json("Key")},
                      })));
    CHECK(ev(vm, kArgBool));
    CHECK(ev(vm, kArgIntEq2));
    CHECK(ev(vm, kArgIntLe2));       // enum ECBS_CompareOp::LessOrEqual, 2<=2
    CHECK(ev(vm, kArgIntGe2));       // enum GreaterOrEqual, 2>=2
    CHECK(!ev(vm, kArgIntGt2));      // raw op 4, 2>2 false
    CHECK(!ev(vm, kArgIntNe2));      // raw op 1, 2!=2 false
    CHECK(!ev(vm, kArgIntDefaultZero));
    CHECK(!ev(vm, kArgIntLtEnum));   // enum Less, 2<2 false
    CHECK(!ev(vm, kArgIntNeEnum));   // enum NotEqual, 2!=2 false
    CHECK(!ev(vm, kArgIntGtEnum));   // enum Greater, 2>2 false
    CHECK(ev(vm, kArgIntEqEnum));
    CHECK(!ev(vm, kArgIntBadOp));
    CHECK(ev(vm, kArgTagKey));
    CHECK(!ev(vm, kArgTagNone));
    CHECK(!ev(vm, kArgTagValueAlt));
    CHECK(!ev(vm, kArgTagAlt));
  }
  {
    rv::RecoveredVm vm(lib, make_args_config(obj({
                          {"IsFirst", Json(false)},
                          {"FamSkillID", Json(1)},
                          {"Item", Json("Alt")},
                      })));
    CHECK(!ev(vm, kArgBool));
    CHECK(!ev(vm, kArgIntEq2));
    CHECK(ev(vm, kArgIntLe2));
    CHECK(!ev(vm, kArgIntGe2));
    CHECK(!ev(vm, kArgIntGt2));
    CHECK(ev(vm, kArgIntNe2));
    CHECK(!ev(vm, kArgIntDefaultZero));
    CHECK(ev(vm, kArgIntLtEnum));
    CHECK(ev(vm, kArgIntNeEnum));
    CHECK(!ev(vm, kArgIntGtEnum));
    CHECK(!ev(vm, kArgIntEqEnum));
    CHECK(!ev(vm, kArgTagKey));
    CHECK(!ev(vm, kArgTagNone));
    CHECK(ev(vm, kArgTagValueAlt));
    CHECK(ev(vm, kArgTagAlt));
  }
  {
    // ArgBool only accepts JSON boolean true (Python `is True`); int 1 fails.
    rv::RecoveredVm vm(lib, make_args_config(obj({
                          {"IsFirst", Json(1)},
                          {"FamSkillID", Json(3)},
                          {"Item", Json("Other")},
                      })));
    CHECK(!ev(vm, kArgBool));
    CHECK(!ev(vm, kArgIntEq2));
    CHECK(!ev(vm, kArgIntLe2));
    CHECK(ev(vm, kArgIntGe2));
    CHECK(ev(vm, kArgIntGt2));
    CHECK(ev(vm, kArgIntNe2));
    CHECK(ev(vm, kArgIntGtEnum));
    CHECK(ev(vm, kArgIntNeEnum));
    CHECK(!ev(vm, kArgIntLtEnum));
    CHECK(!ev(vm, kArgIntEqEnum));
    CHECK(!ev(vm, kArgIntBadOp));
    CHECK(!ev(vm, kArgTagKey));
    CHECK(!ev(vm, kArgTagAlt));
  }
  {
    // Empty object: ArgInt actual defaults to 0, ArgTag absent key returns
    // !(expected == "None").
    rv::RecoveredVm vm(lib, make_args_config(Json::object()));
    CHECK(!ev(vm, kArgBool));
    CHECK(!ev(vm, kArgIntEq2));
    CHECK(ev(vm, kArgIntDefaultZero));
    CHECK(ev(vm, kArgIntLe2));
    CHECK(!ev(vm, kArgIntGt2));
    CHECK(ev(vm, kArgTagKey));
    CHECK(!ev(vm, kArgTagNone));
    CHECK(ev(vm, kArgTagValueAlt));
    CHECK(ev(vm, kArgTagAlt));  // absent key != "None" -> inverted true
  }
  {
    // Explicit 0 for FamSkillID: default Value 0 compares equal.
    rv::RecoveredVm vm(lib, make_args_config(obj({{"FamSkillID", Json(0)}})));
    CHECK(ev(vm, kArgIntDefaultZero));
    CHECK(!ev(vm, kArgIntEq2));
    CHECK(ev(vm, kArgIntLe2));
  }
  {
    // Non-object args: ArgBool false, ArgInt actual 0, ArgTag key absent.
    rv::RecoveredVm vm(lib, make_args_config(Json::array({Json(1)})));
    CHECK(!ev(vm, kArgBool));
    CHECK(!ev(vm, kArgIntEq2));
    CHECK(ev(vm, kArgIntDefaultZero));
    CHECK(ev(vm, kArgTagKey));
    CHECK(!ev(vm, kArgTagNone));
  }

  // ---- result_index / result_tag ----------------------------------------
  {
    rv::VmConfig config;
    config.result_index = 1;
    config.result_tag = "Win";
    rv::RecoveredVm vm(lib, config);
    CHECK(ev(vm, kResultDefault));
    CHECK(ev(vm, kResultEqualEnum));
    CHECK(!ev(vm, kResultGe2));
    CHECK(!ev(vm, kResultGt2));
    CHECK(!ev(vm, kResultNe1));
    CHECK(ev(vm, kResultTagWin));
    CHECK(!ev(vm, kResultTagValueLose));
    CHECK(!ev(vm, kResultTagDefault));
  }
  {
    rv::VmConfig config;
    config.result_index = 3;
    config.result_tag = "Win";
    rv::RecoveredVm vm(lib, config);
    CHECK(!ev(vm, kResultDefault));
    CHECK(!ev(vm, kResultEqualEnum));
    CHECK(ev(vm, kResultGe2));
    CHECK(ev(vm, kResultGt2));
    CHECK(ev(vm, kResultNe1));
    CHECK(ev(vm, kResultTagWin));
  }
  {
    rv::VmConfig config;
    config.result_index = 2;
    config.result_tag = "None";
    rv::RecoveredVm vm(lib, config);
    CHECK(!ev(vm, kResultDefault));
    CHECK(ev(vm, kResultGe2));
    CHECK(!ev(vm, kResultGt2));
    CHECK(ev(vm, kResultNe1));
    CHECK(!ev(vm, kResultTagWin));
    CHECK(!ev(vm, kResultTagValueLose));
    CHECK(ev(vm, kResultTagDefault));
  }

  // ---- Random probability + rand() masking/clamping ----------------------
  {
    rv::VmConfig config;
    config.rand_source = []() { return 0x4000; };
    // roll = float32(16384 * float32(0x38000100)) = 0.5000152587890625;
    // comiss prob,roll; seta => strict prob > roll.
    rv::RecoveredVm vm(lib, config);
    CHECK(!ev(vm, kRandomHalf));         // 0.5 > 0.5000153 is false
    CHECK(ev(vm, kRandomSixTenths));
    CHECK(!ev(vm, kRandomValueQuarter));
    CHECK(ev(vm, kRandomOne));
    CHECK(!ev(vm, kRandomDefault));
  }
  {
    rv::VmConfig config;
    config.rand_source = []() { return 0x7fff; };
    // mulss rounds 32767 * 3.051851e-05f to exactly 1.0f; minss keeps 1.0f.
    rv::RecoveredVm vm(lib, config);
    CHECK(!ev(vm, kRandomOne));      // 1.0 > 1.0 is false (strict)
    CHECK(!ev(vm, kRandomSixTenths));
    CHECK(!ev(vm, kRandomHalf));
  }
  {
    rv::VmConfig config;
    config.rand_source = []() { return -1; };  // (-1 & 0x7fff) == 0x7fff
    rv::RecoveredVm vm(lib, config);
    CHECK(!ev(vm, kRandomOne));
    CHECK(!ev(vm, kRandomHalf));
  }
  {
    // Values above 0x7fff are masked before cvtdq2ps.
    rv::VmConfig config;
    config.rand_source = []() { return 0x10000 + 0x4000; };
    rv::RecoveredVm vm(lib, config);
    CHECK(!ev(vm, kRandomHalf));
    CHECK(ev(vm, kRandomSixTenths));
  }

  // ---- compare_op / compare_op_code helpers -----------------------------
  CHECK(rv::RecoveredVm::compare_op(0, 2.0, 2.0));
  CHECK(!rv::RecoveredVm::compare_op(1, 2.0, 2.0));
  CHECK(rv::RecoveredVm::compare_op(2, 1.0, 2.0));
  CHECK(rv::RecoveredVm::compare_op(3, 2.0, 2.0));
  CHECK(rv::RecoveredVm::compare_op(4, 3.0, 2.0));
  CHECK(rv::RecoveredVm::compare_op(5, 2.0, 2.0));
  CHECK(!rv::RecoveredVm::compare_op(6, 2.0, 2.0));
  CHECK(!rv::RecoveredVm::compare_op(-1, 2.0, 2.0));
  const story::Export* arg_int_le = find_export(lib, kConditionAsset, kArgIntLe2);
  REQUIRE(arg_int_le != nullptr);
  CHECK_EQ(rv::RecoveredVm::compare_op_code(*arg_int_le, "Op"), 3);
  CHECK_EQ(rv::RecoveredVm::compare_op_code(*arg_int_le, "Missing", 7), 7);
  const story::Export* arg_int_gt = find_export(lib, kConditionAsset, kArgIntGt2);
  REQUIRE(arg_int_gt != nullptr);
  CHECK_EQ(rv::RecoveredVm::compare_op_code(*arg_int_gt, "Op"), 4);
  const story::Export* arg_int_bad = find_export(lib, kConditionAsset, kArgIntBadOp);
  REQUIRE(arg_int_bad != nullptr);
  CHECK_EQ(rv::RecoveredVm::compare_op_code(*arg_int_bad, "Op"), -1);
}

TEST_CASE("event_recovered_vm_agent29.condition_resolver_hooks") {
  const story::ScriptLibrary lib = condition_test_library();
  auto ev = [](rv::RecoveredVm& vm, int index) {
    return vm.evaluate_condition_export(kConditionAsset, index).value;
  };

  // condition_resolver returns the wrapped result directly and bypasses the
  // bNegate XOR (reference override quirk).
  {
    rv::VmConfig config;
    config.condition_resolver = [](std::string_view class_name,
                                   const story::Export&, rv::RecoveredVm&)
        -> std::optional<bool> {
      if (class_name == "BCS_ChobiCondition_GameLevel") {
        return true;
      }
      return std::nullopt;
    };
    rv::RecoveredVm vm(lib, config);
    CHECK(ev(vm, kGameLevel));
    CHECK(ev(vm, kGameLevelNegated));  // bNegate is bypassed
    CHECK(!ev(vm, kChallengeMode));    // nullopt -> policy all_false
    CHECK(!ev(vm, kDemoBuild));        // no override -> raw false
    CHECK(ev(vm, kDemoBuildNegated));
    CHECK(ev(vm, kBoolTrue));          // CBS fallback not overridden
  }
  {
    rv::VmConfig config;
    config.condition_resolver = [](std::string_view class_name,
                                   const story::Export&, rv::RecoveredVm&)
        -> std::optional<bool> {
      if (class_name == "BCS_ChobiCondition_GameLevel") {
        return false;
      }
      return std::nullopt;
    };
    rv::RecoveredVm vm(lib, config);
    CHECK(!ev(vm, kGameLevel));
    CHECK(!ev(vm, kGameLevelNegated));  // false bypasses bNegate too
  }

  // bcs_condition_resolver runs inside raw BCS evaluation; the outer bNegate
  // wrapper still applies and DemoBuild short-circuits before the resolver.
  {
    std::vector<std::string> seen;
    rv::VmConfig config;
    config.bcs_condition_resolver =
        [&seen](std::string_view class_name, const story::Export&,
                rv::RecoveredVm&) -> std::optional<bool> {
      seen.push_back(std::string(class_name));
      if (class_name == "BCS_ChobiCondition_GameLevel") {
        return true;
      }
      return std::nullopt;
    };
    rv::RecoveredVm vm(lib, config);
    CHECK(ev(vm, kGameLevel));
    CHECK(!ev(vm, kGameLevelNegated));  // true XOR bNegate true -> false
    CHECK(!ev(vm, kDemoBuild));         // DemoBuild never reaches resolver
    CHECK(!ev(vm, kChallengeMode));     // resolver returns nullopt -> policy
    CHECK_EQ(seen.size(), std::size_t(3));
    CHECK_EQ(seen[0], std::string("BCS_ChobiCondition_GameLevel"));
    CHECK_EQ(seen[1], std::string("BCS_ChobiCondition_GameLevel"));
    CHECK_EQ(seen[2], std::string("BCS_ChobiCondition_ChallengeMode"));
    CHECK(ev(vm, kBoolTrue));
  }
}

TEST_CASE("event_recovered_vm_agent29.cond_array_and_switch_case_match") {
  const story::ScriptLibrary lib = condition_test_library();
  REQUIRE(lib.size() == 1);

  // cond_array 0x1444afbb0: empty -> false; slot84 is called for EVERY entry
  // with no early exit; the minimum AL byte is combined into the result.
  rv::RecoveredVm arr_vm(lib, {});
  CHECK(!arr_vm.cond_array(kConditionAsset, {}));
  CHECK_EQ(arr_vm.ticks(), 0);
  CHECK(arr_vm.cond_array(kConditionAsset, {kBoolTrue}));
  CHECK_EQ(arr_vm.ticks(), 1);
  CHECK(!arr_vm.cond_array(kConditionAsset,
                           {kBoolTrue, kBoolFalse, kBoolTrue}));
  CHECK_EQ(arr_vm.ticks(), 4);  // all 3 evaluated
  CHECK(!arr_vm.cond_array(kConditionAsset, {kBoolFalse, kBoolTrue}));
  CHECK_EQ(arr_vm.ticks(), 6);  // both evaluated despite first false
  CHECK(arr_vm.eval_condition_refs(kConditionAsset, {}));
  CHECK(arr_vm.eval_condition_refs(kConditionAsset,
                                   {kBoolTrue, kBoolBValueTrue}));
  CHECK_EQ(arr_vm.ticks(), 8);
  // eval_condition_refs is the separate host helper (early exit on false).
  CHECK(!arr_vm.eval_condition_refs(kConditionAsset,
                                    {kBoolTrue, kBoolFalse, kBoolTrue}));
  CHECK_EQ(arr_vm.ticks(), 10);

  // switch_case_match 0x14448e290: out=1 initialized before the loop; per
  // slot eval then one guard (abort -> ret 0, out untouched=1); false sets
  // out=0 and returns ret 1; empty list returns ret 1/out 1 with no guard.
  rv::RecoveredVm sw_vm(lib, {});
  const rv::SwitchMatchResult empty_match =
      sw_vm.switch_case_match(kConditionAsset, kCaseEmpty);
  CHECK_EQ(empty_match.ret, 1);
  CHECK(empty_match.matched);
  CHECK_EQ(sw_vm.ticks(), 0);

  const rv::SwitchMatchResult true_true =
      sw_vm.switch_case_match(kConditionAsset, kCaseTrueTrue);
  CHECK_EQ(true_true.ret, 1);
  CHECK(true_true.matched);
  CHECK_EQ(sw_vm.ticks(), 2);

  const rv::SwitchMatchResult true_false =
      sw_vm.switch_case_match(kConditionAsset, kCaseTrueFalse);
  CHECK_EQ(true_false.ret, 1);
  CHECK(!true_false.matched);
  CHECK_EQ(sw_vm.ticks(), 4);  // stops after the false condition

  const rv::SwitchMatchResult fresh_true =
      sw_vm.switch_case_match(kConditionAsset, kCaseOneTrue);
  CHECK_EQ(fresh_true.ret, 1);
  CHECK(fresh_true.matched);
  CHECK_EQ(sw_vm.ticks(), 5);

  // Unknown case export fails loudly.
  const rv::SwitchMatchResult missing =
      sw_vm.switch_case_match(kConditionAsset, 999);
  CHECK_EQ(missing.ret, 0);
  CHECK(!missing.matched);
  CHECK(sw_vm.has_error());
  CHECK(sw_vm.error().find("unknown switch case export 999") !=
        std::string::npos);

  // Stopped state: a non-empty case evaluates its first slot and is then
  // aborted by the in-loop guard (ret=0, out untouched=1, matched=true). An
  // empty Conditions list skips the loop entirely and returns ret=1/out=1
  // without consulting the guard (0x14448e2c8 -> 0x14448e30c).
  const story::ScriptLibrary wait_lib = make_library(simple_asset(
      "/Game/Test/CS_WaitCond", ints({1}),
      Json::Array{
          make_export(1, "CBS_Command_Wait"),
          make_export_with_props(
              2, "CBS_Command_Case",
              {make_prop("Conditions", "ArrayProperty", ints({3}))}),
          make_export(3, "BCS_ChobiCondition_GameLevel"),
          make_export_with_props(4, "CBS_Command_Case",
                                 {make_prop("Conditions", "ArrayProperty",
                                            Json::array())})}));
  rv::RecoveredVm stopped_vm(wait_lib, {});
  CHECK_EQ(stopped_vm.start("/Game/Test/CS_WaitCond"), std::string("stopped"));
  CHECK(stopped_vm.state() == rv::VmState::Stopped);
  const int ticks_before = stopped_vm.ticks();
  const rv::SwitchMatchResult stopped_cond =
      stopped_vm.switch_case_match("/Game/Test/CS_WaitCond", 2);
  CHECK_EQ(stopped_cond.ret, 0);
  CHECK(stopped_cond.matched);  // *out initialized to 1, untouched on abort
  CHECK_EQ(stopped_vm.ticks(), ticks_before + 1);
  const rv::SwitchMatchResult stopped_empty =
      stopped_vm.switch_case_match("/Game/Test/CS_WaitCond", 4);
  CHECK_EQ(stopped_empty.ret, 1);
  CHECK(stopped_empty.matched);
  CHECK_EQ(stopped_vm.ticks(), ticks_before + 1);

  // Abort inside a condition (via condition_resolver calling vm.abort())
  // increments the generation, so switch_case_match returns ret=0 after the
  // loop even though the condition itself evaluated true.
  auto abort_lib = make_library(simple_asset(
      "/Game/Test/CS_AbortCond", ints({1}),
      Json::Array{
          make_export(1, "CBS_Command_Wait"),
          make_export_with_props(
              2, "CBS_Command_Case",
              {make_prop("Conditions", "ArrayProperty", ints({3}))}),
          make_export(3, "CBS_Condition_Bool"),  // Value missing -> false raw
          make_export(4, "BCS_ChobiCondition_GameLevel")}));
  rv::VmConfig abort_config;
  abort_config.auto_resume = false;
  abort_config.condition_resolver = [](std::string_view class_name,
                                       const story::Export&,
                                       rv::RecoveredVm& vm)
      -> std::optional<bool> {
    if (class_name == "CBS_Condition_Bool") {
      vm.abort();
      return true;
    }
    return std::nullopt;
  };
  rv::RecoveredVm abort_vm(abort_lib, abort_config);
  CHECK_EQ(abort_vm.start("/Game/Test/CS_AbortCond"), std::string("stopped"));
  CHECK(abort_vm.state() == rv::VmState::Waiting);
  CHECK_EQ(abort_vm.generation(), 1);
  const rv::SwitchMatchResult aborted =
      abort_vm.switch_case_match("/Game/Test/CS_AbortCond", 2);
  CHECK_EQ(aborted.ret, 0);
  CHECK(aborted.matched);  // out byte stays 1 on abort
  CHECK_EQ(abort_vm.generation(), 2);
  CHECK(abort_vm.state() == rv::VmState::Stopped);
  CHECK_EQ(abort_vm.ticks(), 2);
  CHECK_EQ(abort_vm.dispatched_conditions().size(), std::size_t(1));
}

// ---------------------------------------------------------------------------
// Control-flow commands: If / Switch / Case / Weight / Random
// ---------------------------------------------------------------------------
TEST_CASE("event_recovered_vm_agent29.if_semantics") {
  // True condition -> ThenCommands frame pushed; ElseCommands skipped.
  {
    const story::ScriptLibrary lib = make_library(simple_asset(
        "/Game/Test/CS_IfTrue", ints({1, 5}),
        Json::Array{
            make_export_with_props(
                1, "CBS_Command_If",
                {make_prop("Conditions", "ArrayProperty", ints({2})),
                 make_prop("ThenCommands", "ArrayProperty", ints({3})),
                 make_prop("ElseCommands", "ArrayProperty", ints({4}))}),
            make_export_with_props(
                2, "CBS_Condition_Bool",
                {make_prop("Value", "BoolProperty", Json(true))}),
            make_export(3, "CBS_Command_Comment"),
            make_export(4, "CBS_Command_Comment"),
            make_export(5, "CBS_Command_Comment")}));
    REQUIRE(lib.size() == 1);
    rv::RecoveredVm vm(lib, {});
    CHECK_EQ(vm.start("/Game/Test/CS_IfTrue"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 4);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(3));
    CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_If"));
    CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_Comment"));
    CHECK_EQ(vm.dispatched_commands()[2], std::string("CBS_Command_Comment"));
    REQUIRE(vm.commands().size() == std::size_t(3));
    CHECK_EQ(vm.commands()[0].export_index, 1);
    CHECK_EQ(vm.commands()[1].export_index, 3);
    CHECK_EQ(vm.commands()[2].export_index, 5);
    CHECK_EQ(vm.dispatched_conditions().size(), std::size_t(1));
    CHECK_EQ(vm.dispatched_conditions()[0], std::string("CBS_Condition_Bool"));
    CHECK(vm.frames().empty());
    CHECK(!vm.has_error());
  }

  // False condition short-circuits the remaining conditions and takes Else.
  {
    const story::ScriptLibrary lib = make_library(simple_asset(
        "/Game/Test/CS_IfFalse", ints({1, 5}),
        Json::Array{
            make_export_with_props(
                1, "CBS_Command_If",
                {make_prop("Conditions", "ArrayProperty", ints({2, 6})),
                 make_prop("ThenCommands", "ArrayProperty", ints({3})),
                 make_prop("ElseCommands", "ArrayProperty", ints({4}))}),
            make_export_with_props(
                2, "CBS_Condition_Bool",
                {make_prop("Value", "BoolProperty", Json(false))}),
            make_export(3, "CBS_Command_Comment"),
            make_export(4, "CBS_Command_Comment"),
            make_export(5, "CBS_Command_Comment"),
            make_export_with_props(
                6, "CBS_Condition_Bool",
                {make_prop("Value", "BoolProperty", Json(true))})}));
    rv::RecoveredVm vm(lib, {});
    CHECK_EQ(vm.start("/Game/Test/CS_IfFalse"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 4);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(3));
    CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_If"));
    CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_Comment"));
    CHECK_EQ(vm.dispatched_commands()[2], std::string("CBS_Command_Comment"));
    REQUIRE(vm.commands().size() == std::size_t(3));
    CHECK_EQ(vm.commands()[1].export_index, 4);
    CHECK_EQ(vm.commands()[2].export_index, 5);
    CHECK_EQ(vm.dispatched_conditions().size(), std::size_t(1));
  }

  // Empty Conditions evaluate true (recovered If note).
  {
    const story::ScriptLibrary lib = make_library(simple_asset(
        "/Game/Test/CS_IfEmpty", ints({1, 5}),
        Json::Array{
            make_export_with_props(
                1, "CBS_Command_If",
                {make_prop("ThenCommands", "ArrayProperty", ints({3})),
                 make_prop("ElseCommands", "ArrayProperty", ints({4}))}),
            make_export(3, "CBS_Command_Comment"),
            make_export(4, "CBS_Command_Comment"),
            make_export(5, "CBS_Command_Comment")}));
    rv::RecoveredVm vm(lib, {});
    CHECK_EQ(vm.start("/Game/Test/CS_IfEmpty"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 3);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(3));
    CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_If"));
    REQUIRE(vm.commands().size() == std::size_t(3));
    CHECK_EQ(vm.commands()[1].export_index, 3);
    CHECK_EQ(vm.commands()[2].export_index, 5);
    CHECK_EQ(vm.dispatched_conditions().size(), std::size_t(0));
  }

  // Missing ThenCommands pushes an empty frame (nested_frame_pushed=true);
  // the pump pops it and continues with the root frame.
  {
    const story::ScriptLibrary lib = make_library(simple_asset(
        "/Game/Test/CS_IfNoThen", ints({1, 5}),
        Json::Array{
            make_export_with_props(
                1, "CBS_Command_If",
                {make_prop("Conditions", "ArrayProperty", ints({2})),
                 make_prop("ElseCommands", "ArrayProperty", ints({4}))}),
            make_export_with_props(
                2, "CBS_Condition_Bool",
                {make_prop("Value", "BoolProperty", Json(true))}),
            make_export(4, "CBS_Command_Comment"),
            make_export(5, "CBS_Command_Comment")}));
    rv::RecoveredVm vm(lib, {});
    CHECK_EQ(vm.start("/Game/Test/CS_IfNoThen"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 3);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(2));
    CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_If"));
    CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_Comment"));
    REQUIRE(vm.commands().size() == std::size_t(2));
    CHECK_EQ(vm.commands()[1].export_index, 5);
    CHECK(vm.frames().empty());
  }

  // Abort inside a condition: handler returns 1 without pushing Then/Else;
  // the pump then parks in Waiting with a stale-generation callback, the loop
  // discards it and status stays stopped (reference quirk).
  {
    const story::ScriptLibrary lib = make_library(simple_asset(
        "/Game/Test/CS_IfAbort", ints({1}),
        Json::Array{
            make_export_with_props(
                1, "CBS_Command_If",
                {make_prop("Conditions", "ArrayProperty", ints({2})),
                 make_prop("ThenCommands", "ArrayProperty", ints({3}))}),
            make_export(2, "CBS_Condition_Bool"),
            make_export(3, "CBS_Command_Comment")}));
    rv::VmConfig config;
    config.condition_resolver = [](std::string_view class_name,
                                   const story::Export&, rv::RecoveredVm& vm)
        -> std::optional<bool> {
      if (class_name == "CBS_Condition_Bool") {
        vm.abort();
        return true;
      }
      return std::nullopt;
    };
    rv::RecoveredVm vm(lib, config);
    CHECK_EQ(vm.start("/Game/Test/CS_IfAbort"), std::string("stopped"));
    CHECK_EQ(vm.generation(), 2);
    CHECK_EQ(vm.ticks(), 2);
    CHECK_EQ(vm.dispatched_commands().size(), std::size_t(1));
    CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_If"));
    CHECK_EQ(vm.dispatched_conditions().size(), std::size_t(1));
    CHECK(vm.frames().empty());
    CHECK(vm.callbacks().empty());
    CHECK(vm.state() == rv::VmState::Waiting);
    CHECK_EQ(vm.status(), std::string("stopped"));
  }
}

TEST_CASE("event_recovered_vm_agent29.switch_case_weight") {
  const story::ScriptLibrary lib = make_library(simple_asset(
      "/Game/Test/CS_Switch", ints({1, 8}),
      Json::Array{
          make_export_with_props(
              1, "CBS_Command_Switch",
              {make_prop("Cases", "ArrayProperty", ints({2, 4, 6}))}),
          make_export_with_props(
              2, "CBS_Command_Case",
              {make_prop("Conditions", "ArrayProperty", ints({3})),
               make_prop("Commands", "ArrayProperty", ints({10}))}),
          make_export_with_props(
              3, "CBS_Condition_Bool",
              {make_prop("Value", "BoolProperty", Json(false))}),
          make_export_with_props(
              4, "CBS_Command_Case",
              {make_prop("Conditions", "ArrayProperty", ints({5})),
               make_prop("Commands", "ArrayProperty", ints({11}))}),
          make_export_with_props(
              5, "CBS_Condition_Bool",
              {make_prop("Value", "BoolProperty", Json(true))}),
          make_export_with_props(
              6, "CBS_Command_Case",
              {make_prop("Conditions", "ArrayProperty", ints({7})),
               make_prop("Commands", "ArrayProperty", ints({12}))}),
          make_export_with_props(
              7, "CBS_Condition_Bool",
              {make_prop("Value", "BoolProperty", Json(true))}),
          make_export(8, "CBS_Command_Comment"),
          make_export(10, "CBS_Command_Comment"),
          make_export(11, "CBS_Command_Comment"),
          make_export(12, "CBS_Command_Comment")}));
  REQUIRE(lib.size() == 1);

  // First matching case wins; later cases are not evaluated.
  {
    rv::RecoveredVm vm(lib, {});
    CHECK_EQ(vm.start("/Game/Test/CS_Switch"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 6);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(4));
    CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_Switch"));
    CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_Case"));
    CHECK_EQ(vm.dispatched_commands()[2], std::string("CBS_Command_Comment"));
    CHECK_EQ(vm.dispatched_commands()[3], std::string("CBS_Command_Comment"));
    REQUIRE(vm.commands().size() == std::size_t(4));
    CHECK_EQ(vm.commands()[0].export_index, 1);
    CHECK(vm.commands()[0].selected_case == std::vector<int>({4}));
    CHECK_EQ(vm.commands()[1].export_index, 4);
    CHECK_EQ(vm.commands()[2].export_index, 11);
    CHECK_EQ(vm.commands()[3].export_index, 8);
    CHECK_EQ(vm.dispatched_conditions().size(), std::size_t(2));
    CHECK(vm.frames().empty());
  }

  // No matching case -> Switch returns 0 and completes synchronously.
  {
    const story::ScriptLibrary no_match = make_library(simple_asset(
        "/Game/Test/CS_SwitchNoMatch", ints({1, 8}),
        Json::Array{
            make_export_with_props(
                1, "CBS_Command_Switch",
                {make_prop("Cases", "ArrayProperty", ints({2}))}),
            make_export_with_props(
                2, "CBS_Command_Case",
                {make_prop("Conditions", "ArrayProperty", ints({3})),
                 make_prop("Commands", "ArrayProperty", ints({10}))}),
            make_export_with_props(
                3, "CBS_Condition_Bool",
                {make_prop("Value", "BoolProperty", Json(false))}),
            make_export(8, "CBS_Command_Comment"),
            make_export(10, "CBS_Command_Comment")}));
    rv::RecoveredVm vm(no_match, {});
    CHECK_EQ(vm.start("/Game/Test/CS_SwitchNoMatch"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 3);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(2));
    CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_Switch"));
    CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_Comment"));
    REQUIRE(vm.commands().size() == std::size_t(2));
    CHECK(vm.commands()[0].selected_case.empty());
    CHECK_EQ(vm.commands()[1].export_index, 8);
  }

  // Empty case conditions match immediately (empty cond array for Case is
  // all-true, unlike CBS cond_array).
  {
    const story::ScriptLibrary empty_case = make_library(simple_asset(
        "/Game/Test/CS_SwitchEmptyCase", ints({1, 8}),
        Json::Array{
            make_export_with_props(
                1, "CBS_Command_Switch",
                {make_prop("Cases", "ArrayProperty", ints({2}))}),
            make_export_with_props(
                2, "CBS_Command_Case",
                {make_prop("Commands", "ArrayProperty", ints({3}))}),
            make_export(3, "CBS_Command_Comment"),
            make_export(8, "CBS_Command_Comment")}));
    rv::RecoveredVm vm(empty_case, {});
    CHECK_EQ(vm.start("/Game/Test/CS_SwitchEmptyCase"),
             std::string("stopped"));
    CHECK_EQ(vm.ticks(), 4);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(4));
    CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_Switch"));
    CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_Case"));
    CHECK_EQ(vm.dispatched_commands()[2], std::string("CBS_Command_Comment"));
    REQUIRE(vm.commands().size() == std::size_t(4));
    CHECK(vm.commands()[0].selected_case == std::vector<int>({2}));
    CHECK_EQ(vm.commands()[1].export_index, 2);
    CHECK_EQ(vm.commands()[2].export_index, 3);
  }

  // Case / Weight push their Commands frame; omitted Commands pushes an empty
  // frame and still completes cleanly.
  {
    const story::ScriptLibrary case_lib = make_library(simple_asset(
        "/Game/Test/CS_CaseDirect", ints({1}),
        Json::Array{
            make_export_with_props(
                1, "CBS_Command_Case",
                {make_prop("Commands", "ArrayProperty", ints({2}))}),
            make_export(2, "CBS_Command_Comment")}));
    rv::RecoveredVm vm(case_lib, {});
    CHECK_EQ(vm.start("/Game/Test/CS_CaseDirect"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 2);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(2));
    CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_Case"));
    CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_Comment"));
    CHECK(vm.frames().empty());
  }
  for (const char* class_name : {"CBS_Command_Case", "CBS_Command_Weight"}) {
    const story::ScriptLibrary empty_lib = make_library(simple_asset(
        "/Game/Test/CS_EmptyNested", ints({1}),
        Json::Array{make_export(1, class_name)}));
    rv::RecoveredVm vm(empty_lib, {});
    CHECK_EQ(vm.start("/Game/Test/CS_EmptyNested"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 1);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(1));
    CHECK_EQ(vm.dispatched_commands()[0], std::string(class_name));
    CHECK(vm.frames().empty());
    CHECK(!vm.has_error());
  }
}

TEST_CASE("event_recovered_vm_agent29.random_weighted_selection") {
  auto make_weight_asset = [](Json candidates, Json weight_a,
                              Json commands_a, Json weight_b,
                              Json commands_b) {
    Json::Array props_a;
    if (!weight_a.is_null()) {
      props_a.push_back(
          make_prop("Weight", "FloatProperty", std::move(weight_a)));
    }
    props_a.push_back(
        make_prop("Commands", "ArrayProperty", std::move(commands_a)));
    Json::Array props_b;
    if (!weight_b.is_null()) {
      props_b.push_back(
          make_prop("Weight", "FloatProperty", std::move(weight_b)));
    }
    props_b.push_back(
        make_prop("Commands", "ArrayProperty", std::move(commands_b)));
    return simple_asset(
        "/Game/Test/CS_Random", ints({1, 20}),
        Json::Array{
            make_export_with_props(
                1, "CBS_Command_Random",
                {make_prop("Candidates", "ArrayProperty",
                           std::move(candidates))}),
            make_export(2, "CBS_Command_Weight", Json(std::move(props_a))),
            make_export(4, "CBS_Command_Weight", Json(std::move(props_b))),
            make_export(10, "CBS_Command_Comment"),
            make_export(11, "CBS_Command_Comment"),
            make_export(20, "CBS_Command_Comment")});
  };

  // Weights 0.25 / 0.75.
  const story::ScriptLibrary weighted = make_library(make_weight_asset(
      ints({2, 4}), Json(0.25), ints({10}), Json(0.75), ints({11})));
  REQUIRE(weighted.size() == 1);
  {
    rv::VmConfig config;
    config.rand_source = []() { return 0; };  // roll 0 -> first positive candidate
    rv::RecoveredVm vm(weighted, config);
    CHECK_EQ(vm.start("/Game/Test/CS_Random"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 4);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(4));
    CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_Random"));
    CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_Weight"));
    CHECK_EQ(vm.dispatched_commands()[2], std::string("CBS_Command_Comment"));
    CHECK_EQ(vm.dispatched_commands()[3], std::string("CBS_Command_Comment"));
    REQUIRE(vm.commands().size() == std::size_t(4));
    CHECK(vm.commands()[0].selected_candidate == std::vector<int>({2}));
    CHECK_EQ(vm.commands()[1].export_index, 2);
    CHECK_EQ(vm.commands()[2].export_index, 10);
    CHECK_EQ(vm.commands()[3].export_index, 20);
  }
  {
    rv::VmConfig config;
    config.rand_source = []() { return 0x4000; };  // roll 0.500015... > 0.25 -> second candidate
    rv::RecoveredVm vm(weighted, config);
    CHECK_EQ(vm.start("/Game/Test/CS_Random"), std::string("stopped"));
    REQUIRE(vm.commands().size() == std::size_t(4));
    CHECK(vm.commands()[0].selected_candidate == std::vector<int>({4}));
    CHECK_EQ(vm.commands()[1].export_index, 4);
    CHECK_EQ(vm.commands()[2].export_index, 11);
    CHECK_EQ(vm.commands()[3].export_index, 20);
  }

  // Omitted Weight defaults to 1.0 (candidate ctor default).
  const story::ScriptLibrary defaults = make_library(make_weight_asset(
      ints({2, 4}), Json(), ints({10}), Json(), ints({11})));
  {
    rv::VmConfig config;
    config.rand_source = []() { return 0; };
    rv::RecoveredVm vm(defaults, config);
    CHECK_EQ(vm.start("/Game/Test/CS_Random"), std::string("stopped"));
    REQUIRE(vm.commands().size() == std::size_t(4));
    CHECK(vm.commands()[0].selected_candidate == std::vector<int>({2}));
  }
  {
    rv::VmConfig config;
    config.rand_source = []() { return 0x7fff; };  // float32 roll = 1.0f; threshold=2.0
    rv::RecoveredVm vm(defaults, config);
    CHECK_EQ(vm.start("/Game/Test/CS_Random"), std::string("stopped"));
    REQUIRE(vm.commands().size() == std::size_t(4));
    CHECK(vm.commands()[0].selected_candidate == std::vector<int>({4}));
  }

  // Non-positive / non-numeric weights are ignored: all zero -> total <= 0 ->
  // Random returns 0 and execution continues after it.
  {
    const story::ScriptLibrary zero_three = make_library(simple_asset(
        "/Game/Test/CS_RandomZero", ints({1, 20}),
        Json::Array{
            make_export_with_props(
                1, "CBS_Command_Random",
                {make_prop("Candidates", "ArrayProperty", ints({2, 4, 6}))}),
            make_export_with_props(2, "CBS_Command_Weight",
                                   {make_prop("Weight", "FloatProperty",
                                              Json(0.0))}),
            make_export_with_props(4, "CBS_Command_Weight",
                                   {make_prop("Weight", "FloatProperty",
                                              Json(-1.0))}),
            make_export_with_props(6, "CBS_Command_Weight",
                                   {make_prop("Weight", "StringProperty",
                                              Json("not-a-weight"))}),
            make_export(20, "CBS_Command_Comment")}));
    int rand_calls = 0;
    rv::VmConfig zero_config;
    zero_config.rand_source = [&rand_calls]() {
      ++rand_calls;
      return 0x7fff;
    };
    rv::RecoveredVm vm(zero_three, zero_config);
    CHECK_EQ(vm.start("/Game/Test/CS_RandomZero"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 2);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(2));
    CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_Random"));
    CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_Comment"));
    REQUIRE(vm.commands().size() == std::size_t(2));
    CHECK(vm.commands()[0].selected_candidate.empty());
    CHECK_EQ(vm.commands()[1].export_index, 20);
    // 0x14448e7e8: rand() is drawn before the sum/validation loop, so even a
    // failing all-zero Random consumes exactly one draw.
    CHECK_EQ(rand_calls, 1);
  }

  // Zero weight is skipped even when other candidates are positive.
  {
    const story::ScriptLibrary skip_zero = make_library(simple_asset(
        "/Game/Test/CS_RandomSkip", ints({1, 20}),
        Json::Array{
            make_export_with_props(
                1, "CBS_Command_Random",
                {make_prop("Candidates", "ArrayProperty", ints({2, 4, 6}))}),
            make_export_with_props(
                2, "CBS_Command_Weight",
                {make_prop("Weight", "FloatProperty", Json(0.0)),
                 make_prop("Commands", "ArrayProperty", ints({10}))}),
            make_export_with_props(
                4, "CBS_Command_Weight",
                {make_prop("Weight", "FloatProperty", Json(0.5)),
                 make_prop("Commands", "ArrayProperty", ints({11}))}),
            make_export_with_props(
                6, "CBS_Command_Weight",
                {make_prop("Weight", "FloatProperty", Json(0.5)),
                 make_prop("Commands", "ArrayProperty", ints({12}))}),
            make_export(10, "CBS_Command_Comment"),
            make_export(11, "CBS_Command_Comment"),
            make_export(12, "CBS_Command_Comment"),
            make_export(20, "CBS_Command_Comment")}));
    rv::VmConfig low_config;
    low_config.rand_source = []() { return 0; };  // roll 0 -> first positive (4)
    rv::RecoveredVm low(skip_zero, low_config);
    CHECK_EQ(low.start("/Game/Test/CS_RandomSkip"), std::string("stopped"));
    REQUIRE(low.commands().size() == std::size_t(4));
    CHECK(low.commands()[0].selected_candidate == std::vector<int>({4}));
    CHECK_EQ(low.commands()[1].export_index, 4);
    CHECK_EQ(low.commands()[2].export_index, 11);
    rv::VmConfig config;
    config.rand_source = []() { return 0x4000; };
    rv::RecoveredVm high(skip_zero, config);
    CHECK_EQ(high.start("/Game/Test/CS_RandomSkip"), std::string("stopped"));
    REQUIRE(high.commands().size() == std::size_t(4));
    CHECK(high.commands()[0].selected_candidate == std::vector<int>({6}));
    CHECK_EQ(high.commands()[1].export_index, 6);
    CHECK_EQ(high.commands()[2].export_index, 12);
  }

  // Null candidate pointer: weight 0.0f (movaps xmm6,xmm9), no error. With
  // no positive weight total<=0 -> Random returns 0 and falls through.
  {
    const story::ScriptLibrary bad = make_library(simple_asset(
        "/Game/Test/CS_RandomNull", ints({1, 20}),
        Json::Array{
            make_export_with_props(
                1, "CBS_Command_Random",
                {make_prop("Candidates", "ArrayProperty", ints({99}))}),
            make_export(20, "CBS_Command_Comment")}));
    rv::RecoveredVm vm(bad, {});
    CHECK_EQ(vm.start("/Game/Test/CS_RandomNull"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 2);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(2));
    CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_Random"));
    CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_Comment"));
    REQUIRE(vm.commands().size() == std::size_t(2));
    CHECK(vm.commands()[0].selected_candidate.empty());
    CHECK_EQ(vm.commands()[1].export_index, 20);
    CHECK(!vm.has_error());
  }

  // A null candidate mixed with a positive one is ignored (weight 0), the
  // positive candidate is selected without error.
  {
    const story::ScriptLibrary mixed = make_library(simple_asset(
        "/Game/Test/CS_RandomNullMix", ints({1, 20}),
        Json::Array{
            make_export_with_props(
                1, "CBS_Command_Random",
                {make_prop("Candidates", "ArrayProperty", ints({99, 4}))}),
            make_export_with_props(
                4, "CBS_Command_Weight",
                {make_prop("Weight", "FloatProperty", Json(0.5)),
                 make_prop("Commands", "ArrayProperty", ints({11}))}),
            make_export(11, "CBS_Command_Comment"),
            make_export(20, "CBS_Command_Comment")}));
    rv::VmConfig config;
    config.rand_source = []() { return 0x7fff; };
    rv::RecoveredVm vm(mixed, config);
    CHECK_EQ(vm.start("/Game/Test/CS_RandomNullMix"), std::string("stopped"));
    REQUIRE(vm.commands().size() == std::size_t(4));
    // roll=1.0, cumulative 0.5 is not > 0.5; loop ends -> fallback last
    // positive candidate 4.
    CHECK(vm.commands()[0].selected_candidate == std::vector<int>({4}));
    CHECK_EQ(vm.commands()[1].export_index, 4);
    CHECK_EQ(vm.commands()[2].export_index, 11);
    CHECK_EQ(vm.commands()[3].export_index, 20);
    CHECK_EQ(vm.ticks(), 4);
    CHECK(!vm.has_error());
  }
}

// 0x14448e7e8: Random calls rand() after building the weight array and before
// the sum/validation loop (0x14448e832). A failing Random (all-zero weights)
// still consumes exactly one draw, so a following Condition_Random sees the
// next value from a stateful rand_source() sequence.
TEST_CASE("event_recovered_vm_agent29.random_rng_consumption_order") {
  const story::ScriptLibrary zero_lib = make_library(simple_asset(
      "/Game/Test/CS_RandomZeroOrder", ints({1, 20}),
      Json::Array{
          make_export_with_props(
              1, "CBS_Command_Random",
              {make_prop("Candidates", "ArrayProperty", ints({2}))}),
          make_export_with_props(2, "CBS_Command_Weight",
                                 {make_prop("Weight", "FloatProperty",
                                            Json(0.0))}),
          make_export(20, "CBS_Command_Comment")}));
  std::vector<int> draws = {0x7fff, 0x0000};
  std::size_t next_draw = 0;
  auto rand_source = [&draws, &next_draw]() {
    return draws[next_draw++ % draws.size()];
  };
  {
    rv::VmConfig config;
    config.rand_source = rand_source;
    rv::RecoveredVm vm(zero_lib, config);
    CHECK_EQ(vm.start("/Game/Test/CS_RandomZeroOrder"),
             std::string("stopped"));
    CHECK_EQ(next_draw, std::size_t(1));
    REQUIRE(vm.commands().size() == std::size_t(2));
    CHECK(vm.commands()[0].selected_candidate.empty());
  }
  // The failed Random consumed 0x7fff, so Condition_Random(0.5) draws 0x0000
  // (roll 0.0f -> 0.5 > 0.0 true). If Random validated first and skipped
  // rand(), the condition would draw 0x7fff (roll 1.0f) and be false.
  {
    REQUIRE(next_draw == std::size_t(1));
    const story::ScriptLibrary cond_lib = condition_test_library();
    rv::VmConfig config;
    config.rand_source = rand_source;
    rv::RecoveredVm vm(cond_lib, config);
    const rv::ConditionResult result =
        vm.evaluate_condition_export(kConditionAsset, kRandomHalf);
    CHECK(result.value);
    CHECK_EQ(next_draw, std::size_t(2));
  }
}

// ---------------------------------------------------------------------------
// CallFunction / Jump / native policy / BP dispatch
// ---------------------------------------------------------------------------
TEST_CASE("event_recovered_vm_agent29.call_function_and_noop_commands") {
  const story::ScriptLibrary lib = make_library(simple_asset(
      "/Game/Test/CS_CallFunction", ints({1, 2, 3, 4, 5}),
      Json::Array{
          make_export_with_props(
              1, "CBS_Command_CallFunction",
              {make_prop("FunctionName", "NameProperty",
                         Json("HideDialogueForSearch"))}),
          make_export_with_props(
              2, "CBS_Command_CallFunction",
              {make_prop("FunctionName", "NameProperty", Json("PlaySE")),
               make_prop("Args", "ArrayProperty", ints({1, 2, 3}))}),
          make_export_with_props(
              3, "CBS_Command_Label",
              {make_prop("Name", "NameProperty", Json("lbl"))}),
          make_export_with_props(
              4, "CBS_Command_Log",
              {make_prop("Verbosity", "IntProperty", Json(0))}),
          make_export(5, "CBS_Command_Comment")}));
  REQUIRE(lib.size() == 1);
  rv::RecoveredVm vm(lib, {});
  CHECK_EQ(vm.start("/Game/Test/CS_CallFunction"), std::string("stopped"));
  CHECK_EQ(vm.ticks(), 5);
  REQUIRE(vm.dispatched_commands().size() == std::size_t(5));
  CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_CallFunction"));
  CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_CallFunction"));
  CHECK_EQ(vm.dispatched_commands()[2], std::string("CBS_Command_Label"));
  CHECK_EQ(vm.dispatched_commands()[3], std::string("CBS_Command_Log"));
  CHECK_EQ(vm.dispatched_commands()[4], std::string("CBS_Command_Comment"));
  // 5 command_enter events + 2 call_function events (void return -> post_exec).
  REQUIRE(vm.events().size() == std::size_t(7));
  CHECK_EQ(vm.events()[0].kind, std::string("command_enter"));
  CHECK_EQ(vm.events()[0].tick, 1);
  CHECK_EQ(vm.events()[1].kind, std::string("call_function"));
  CHECK_EQ(vm.events()[1].tick, 1);
  CHECK_EQ(vm.events()[1].function_name, std::string("HideDialogueForSearch"));
  CHECK_EQ(vm.events()[1].args_count, 0);
  CHECK_EQ(vm.events()[1].asset_path, std::string("/Game/Test/CS_CallFunction"));
  CHECK_EQ(vm.events()[1].export_index, 1);
  CHECK_EQ(vm.events()[2].kind, std::string("command_enter"));
  CHECK_EQ(vm.events()[2].tick, 2);
  CHECK_EQ(vm.events()[3].kind, std::string("call_function"));
  CHECK_EQ(vm.events()[3].tick, 2);
  CHECK_EQ(vm.events()[3].function_name, std::string("PlaySE"));
  CHECK_EQ(vm.events()[3].args_count, 3);
  CHECK_EQ(vm.events()[4].kind, std::string("command_enter"));
  CHECK_EQ(vm.events()[4].class_name, std::string("CBS_Command_Label"));
  CHECK_EQ(vm.events()[5].class_name, std::string("CBS_Command_Log"));
  CHECK_EQ(vm.events()[6].class_name, std::string("CBS_Command_Comment"));
  // CallFunction wires recovered::cbs_command_call_function_execute with the
  // host environment; the last call is PlaySE with 3 args against a default
  // UFunction with 0 params -> param count mismatch, no ProcessEvent.
  const dg::story::recovered::CallFunctionResult& cf =
      vm.last_call_function_result();
  CHECK_EQ(cf.execute_return, 0);
  CHECK(cf.function_name_nonzero);
  CHECK_EQ(cf.function_name, std::string("PlaySE"));
  CHECK(cf.active_context_resolved);
  CHECK(cf.target_object_resolved);
  CHECK(cf.function_found);
  CHECK_EQ(cf.arg_count, 3);
  CHECK_EQ(cf.collected_param_count, 0);
  CHECK(!cf.param_count_match);
  CHECK(!cf.process_event_invoked);
  CHECK(vm.frames().empty());
  CHECK(vm.bp_executions().empty());
  CHECK(vm.diagnostics().empty());
  CHECK(!vm.has_error());
  for (const rv::RuntimeCommand& cmd : vm.commands()) {
    CHECK_EQ(cmd.finished, 1);
  }
}

TEST_CASE("event_recovered_vm_agent29.jump_semantics") {
  auto jump_prop = [](Json target_path) {
    return make_prop("TargetPath", "ArrayProperty", std::move(target_path));
  };
  auto jump_target = [](int index) {
    Json entry = Json::object();
    entry.set("Section", Json("None"));
    entry.set("Index", Json(index));
    return Json::array({std::move(entry)});
  };

  // Forward jump: TargetPath.Index indexes execution_order (3 -> export 3
  // Comment1, root position 2); frames are replaced with a jump_target frame.
  {
    const story::ScriptLibrary lib = make_library(simple_asset(
        "/Game/Test/CS_Jump", ints({1, 2, 3, 4}),
        Json::Array{
            make_export(1, "CBS_Command_Comment"),
            make_export_with_props(2, "CBS_Command_Jump",
                                   {jump_prop(jump_target(3))}),
            make_export(3, "CBS_Command_Comment"),
            make_export(4, "CBS_Command_Comment")}));
    REQUIRE(lib.size() == 1);
    rv::RecoveredVm vm(lib, {});
    CHECK_EQ(vm.start("/Game/Test/CS_Jump"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 4);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(4));
    CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_Comment"));
    CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_Jump"));
    CHECK_EQ(vm.dispatched_commands()[2], std::string("CBS_Command_Comment"));
    CHECK_EQ(vm.dispatched_commands()[3], std::string("CBS_Command_Comment"));
    REQUIRE(vm.commands().size() == std::size_t(4));
    CHECK_EQ(vm.commands()[0].export_index, 1);
    CHECK_EQ(vm.commands()[1].export_index, 2);
    CHECK_EQ(vm.commands()[1].finished, 1);
    CHECK_EQ(vm.commands()[2].export_index, 3);
    CHECK_EQ(vm.commands()[3].export_index, 4);
    CHECK(vm.frames().empty());
    CHECK(vm.jump_target() == nullptr);
    CHECK(!vm.has_error());
    // The jump command stays in the pool; calling jump_handler on it once the
    // VM is stopped fails the state guard.
    CHECK(!vm.jump_handler(vm.commands()[1]));
  }

  // Out-of-range TargetPath index: jump_handler returns false, the Jump
  // command completes through post_exec and execution falls through.
  {
    const story::ScriptLibrary lib = make_library(simple_asset(
        "/Game/Test/CS_JumpBadIndex", ints({1, 2, 3, 4}),
        Json::Array{
            make_export(1, "CBS_Command_Comment"),
            make_export_with_props(2, "CBS_Command_Jump",
                                   {jump_prop(jump_target(99))}),
            make_export(3, "CBS_Command_Comment"),
            make_export(4, "CBS_Command_Comment")}));
    rv::RecoveredVm vm(lib, {});
    CHECK_EQ(vm.start("/Game/Test/CS_JumpBadIndex"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 4);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(4));
    CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_Jump"));
    REQUIRE(vm.commands().size() == std::size_t(4));
    CHECK_EQ(vm.commands()[2].export_index, 3);
    CHECK_EQ(vm.commands()[3].export_index, 4);
    CHECK(!vm.has_error());
  }

  // Jump target export is in execution_order but not in the root Commands
  // array: no relocation, execution falls through.
  {
    const story::ScriptLibrary lib = make_library(simple_asset(
        "/Game/Test/CS_JumpNotInRoot", ints({1, 2, 3, 4}),
        Json::Array{
            make_export(1, "CBS_Command_Comment"),
            make_export_with_props(2, "CBS_Command_Jump",
                                   {jump_prop(jump_target(0))}),
            make_export(3, "CBS_Command_Comment"),
            make_export(4, "CBS_Command_Comment")}));
    // TargetPath.Index 0 -> execution_order[0] == 0 (the root asset export),
    // which is not in root Commands [1,2,3,4].
    rv::RecoveredVm vm(lib, {});
    CHECK_EQ(vm.start("/Game/Test/CS_JumpNotInRoot"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 4);
    REQUIRE(vm.commands().size() == std::size_t(4));
    CHECK_EQ(vm.commands()[1].class_name, std::string("CBS_Command_Jump"));
    CHECK_EQ(vm.commands()[2].export_index, 3);
    CHECK_EQ(vm.commands()[3].export_index, 4);
  }

  // Missing TargetPath: jump_handler returns false; Jump completes through
  // post_exec normally.
  {
    const story::ScriptLibrary lib = make_library(simple_asset(
        "/Game/Test/CS_JumpNoTarget", ints({1, 2}),
        Json::Array{make_export(1, "CBS_Command_Jump"),
                    make_export(2, "CBS_Command_Comment")}));
    rv::RecoveredVm vm(lib, {});
    CHECK_EQ(vm.start("/Game/Test/CS_JumpNoTarget"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 2);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(2));
    CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_Jump"));
    CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_Comment"));
    REQUIRE(vm.commands().size() == std::size_t(2));
    CHECK_EQ(vm.commands()[1].export_index, 2);
    CHECK(!vm.has_error());
  }

  // Backward jump loops until the tick budget aborts the run. execution_order
  // [0,1,2]: TargetPath.Index 1 -> order[1] == 1 (Comment at root position 0).
  {
    const story::ScriptLibrary lib = make_library(simple_asset(
        "/Game/Test/CS_JumpLoop", ints({1, 2}),
        Json::Array{
            make_export(1, "CBS_Command_Comment"),
            make_export_with_props(2, "CBS_Command_Jump",
                                   {jump_prop(jump_target(1))})}));
    rv::VmConfig config;
    config.max_ticks = 10;
    rv::RecoveredVm vm(lib, config);
    CHECK_EQ(vm.start("/Game/Test/CS_JumpLoop"),
             std::string("tick_budget_exceeded"));
    CHECK_EQ(vm.ticks(), 10);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(10));
    for (std::size_t i = 0; i < vm.dispatched_commands().size(); ++i) {
      const std::string expected = (i % 2 == 0) ? "CBS_Command_Comment"
                                                : "CBS_Command_Jump";
      CHECK_EQ(vm.dispatched_commands()[i], expected);
    }
    CHECK(vm.state() == rv::VmState::Stopped);
    CHECK_EQ(vm.status(), std::string("tick_budget_exceeded"));
    CHECK(vm.frames().empty());
    CHECK(vm.jump_target() == nullptr);
    CHECK_EQ(vm.sequence(), 10);
  }
}

TEST_CASE("event_recovered_vm_agent29.native_yield_policies") {
  auto two_step_asset = [](const char* path, const char* class_name) {
    return simple_asset(
        path, ints({1, 2}),
        Json::Array{make_export(1, class_name),
                    make_export(2, "CBS_Command_Comment")});
  };
  const story::ScriptLibrary returns_false_lib = make_library(
      two_step_asset("/Game/Test/CS_ReturnsFalse",
                     "BCS_ChobiCommand_AchieveEnding"));
  const story::ScriptLibrary dynamic_lib = make_library(
      two_step_asset("/Game/Test/CS_Dynamic", "BCS_ChobiCommand_FadeIn"));
  const story::ScriptLibrary dialogue_lib = make_library(
      two_step_asset("/Game/Test/CS_Dialogue", "BCS_ChobiCommand_Dialogue"));
  const story::ScriptLibrary accept_lib = make_library(
      two_step_asset("/Game/Test/CS_Accept", "BCS_ChobiCommand_AcceptDialogue"));
  const story::ScriptLibrary play_se_lib = make_library(
      two_step_asset("/Game/Test/CS_PlaySE", "BCS_ChobiCommand_PlaySE"));
  REQUIRE(returns_false_lib.size() == 1);
  REQUIRE(dynamic_lib.size() == 1);
  REQUIRE(dialogue_lib.size() == 1);
  REQUIRE(accept_lib.size() == 1);
  REQUIRE(play_se_lib.size() == 1);

  rv::VmConfig classify_once;
  classify_once.auto_resume = false;

  // returns_false class: Classify completes synchronously; Yield yields.
  {
    rv::RecoveredVm classify(returns_false_lib, classify_once);
    CHECK_EQ(classify.start("/Game/Test/CS_ReturnsFalse"),
             std::string("stopped"));
    CHECK_EQ(classify.ticks(), 2);
    CHECK_EQ(classify.dispatched_commands().size(), std::size_t(2));
    CHECK(classify.state() == rv::VmState::Stopped);

    rv::VmConfig yield_config = classify_once;
    yield_config.native_yield_policy = rv::NativeYieldPolicy::Yield;
    rv::RecoveredVm yield(returns_false_lib, yield_config);
    CHECK_EQ(yield.start("/Game/Test/CS_ReturnsFalse"), std::string("stopped"));
    CHECK_EQ(yield.ticks(), 1);
    CHECK_EQ(yield.dispatched_commands().size(), std::size_t(1));
    CHECK(yield.state() == rv::VmState::Waiting);

    rv::VmConfig complete_config = classify_once;
    complete_config.native_yield_policy = rv::NativeYieldPolicy::Complete;
    rv::RecoveredVm complete(returns_false_lib, complete_config);
    CHECK_EQ(complete.start("/Game/Test/CS_ReturnsFalse"),
             std::string("stopped"));
    CHECK_EQ(complete.ticks(), 2);
    CHECK(complete.state() == rv::VmState::Stopped);
  }

  // Dynamic returns_true_and_false class: Classify chooses yield; Complete
  // returns false; auto-resume finishes the script under Classify.
  {
    rv::RecoveredVm classify(dynamic_lib, classify_once);
    CHECK_EQ(classify.start("/Game/Test/CS_Dynamic"), std::string("stopped"));
    CHECK_EQ(classify.ticks(), 1);
    CHECK(classify.state() == rv::VmState::Waiting);

    rv::RecoveredVm classify_resume(dynamic_lib, {});
    CHECK_EQ(classify_resume.start("/Game/Test/CS_Dynamic"),
             std::string("stopped"));
    CHECK_EQ(classify_resume.ticks(), 2);
    REQUIRE(classify_resume.commands().size() == std::size_t(2));
    CHECK_EQ(classify_resume.commands()[0].class_name,
             std::string("BCS_ChobiCommand_FadeIn"));
    CHECK_EQ(classify_resume.commands()[0].finished, 1);
    CHECK_EQ(classify_resume.commands()[1].export_index, 2);
    CHECK(classify_resume.state() == rv::VmState::Stopped);

    rv::VmConfig complete_config = classify_once;
    complete_config.native_yield_policy = rv::NativeYieldPolicy::Complete;
    rv::RecoveredVm complete(dynamic_lib, complete_config);
    CHECK_EQ(complete.start("/Game/Test/CS_Dynamic"), std::string("stopped"));
    CHECK_EQ(complete.ticks(), 2);
    CHECK(complete.state() == rv::VmState::Stopped);
  }

  // Dialogue classes return true under Classify even with auto_resume=false.
  {
    rv::RecoveredVm dialogue(dialogue_lib, classify_once);
    CHECK_EQ(dialogue.start("/Game/Test/CS_Dialogue"), std::string("stopped"));
    CHECK_EQ(dialogue.ticks(), 1);
    CHECK(dialogue.state() == rv::VmState::Waiting);
    CHECK_EQ(dialogue.dispatched_commands()[0],
             std::string("BCS_ChobiCommand_Dialogue"));

    rv::RecoveredVm accept(accept_lib, classify_once);
    CHECK_EQ(accept.start("/Game/Test/CS_Accept"), std::string("stopped"));
    CHECK_EQ(accept.ticks(), 1);
    CHECK(accept.state() == rv::VmState::Waiting);

    // Yield policy forces even returns_false commands to yield.
    rv::VmConfig yield_config = classify_once;
    yield_config.native_yield_policy = rv::NativeYieldPolicy::Yield;
    rv::RecoveredVm play_se(play_se_lib, yield_config);
    CHECK_EQ(play_se.start("/Game/Test/CS_PlaySE"), std::string("stopped"));
    CHECK_EQ(play_se.ticks(), 1);
    CHECK(play_se.state() == rv::VmState::Waiting);

    // Complete policy lets the Dialogue/Accept list return false.
    rv::VmConfig complete_config = classify_once;
    complete_config.native_yield_policy = rv::NativeYieldPolicy::Complete;
    rv::RecoveredVm accept_complete(accept_lib, complete_config);
    CHECK_EQ(accept_complete.start("/Game/Test/CS_Accept"),
             std::string("stopped"));
    CHECK_EQ(accept_complete.ticks(), 2);
    CHECK(accept_complete.state() == rv::VmState::Stopped);
  }
}

TEST_CASE("event_recovered_vm_agent29.bp_command_dispatch") {
  const story::ScriptLibrary lib = make_library(simple_asset(
      "/Game/Test/CS_Bp", ints({1, 2, 3, 4, 5}),
      Json::Array{
          make_export(1, "BP_ChobiCommand_AddCoinBattleWin_C"),
          make_export(2, "BP_ChobiCommand_HideCoinUI_C"),
          make_export(3, "BP_ChobiCommand_ShowSelectGlassGuide_C"),
          make_export(4, "BP_ChobiCommand_HideSelectGlassGuide_C"),
          make_export(5, "CBS_Command_Comment")}));
  REQUIRE(lib.size() == 1);
  rv::RecoveredVm vm(lib, {});
  CHECK_EQ(vm.start("/Game/Test/CS_Bp"), std::string("stopped"));
  CHECK_EQ(vm.ticks(), 5);
  REQUIRE(vm.dispatched_commands().size() == std::size_t(5));
  CHECK_EQ(vm.dispatched_commands()[0],
           std::string("BP_ChobiCommand_AddCoinBattleWin_C"));
  CHECK_EQ(vm.dispatched_commands()[1],
           std::string("BP_ChobiCommand_HideCoinUI_C"));
  CHECK_EQ(vm.dispatched_commands()[2],
           std::string("BP_ChobiCommand_ShowSelectGlassGuide_C"));
  CHECK_EQ(vm.dispatched_commands()[3],
           std::string("BP_ChobiCommand_HideSelectGlassGuide_C"));
  CHECK_EQ(vm.dispatched_commands()[4], std::string("CBS_Command_Comment"));
  REQUIRE(vm.bp_executions().size() == std::size_t(4));
  CHECK_EQ(vm.bp_executions()[0].class_name,
           std::string("BP_ChobiCommand_AddCoinBattleWin_C"));
  CHECK_EQ(vm.bp_executions()[0].asset_path, std::string("/Game/Test/CS_Bp"));
  CHECK_EQ(vm.bp_executions()[0].export_index, 1);
  CHECK_EQ(vm.bp_executions()[0].entry_offset, 182);
  CHECK_EQ(vm.bp_executions()[0].step_count, 15);
  CHECK_EQ(vm.bp_executions()[0].latent_resume_pc, 26);
  CHECK_EQ(vm.bp_executions()[1].class_name,
           std::string("BP_ChobiCommand_HideCoinUI_C"));
  CHECK_EQ(vm.bp_executions()[1].export_index, 2);
  CHECK_EQ(vm.bp_executions()[1].entry_offset, 279);
  CHECK_EQ(vm.bp_executions()[1].step_count, 14);
  CHECK_EQ(vm.bp_executions()[1].latent_resume_pc, -1);
  CHECK_EQ(vm.bp_executions()[2].class_name,
           std::string("BP_ChobiCommand_ShowSelectGlassGuide_C"));
  CHECK_EQ(vm.bp_executions()[2].export_index, 3);
  CHECK_EQ(vm.bp_executions()[2].entry_offset, 301);
  CHECK_EQ(vm.bp_executions()[2].step_count, 13);
  CHECK_EQ(vm.bp_executions()[2].latent_resume_pc, -1);
  CHECK_EQ(vm.bp_executions()[3].class_name,
           std::string("BP_ChobiCommand_HideSelectGlassGuide_C"));
  CHECK_EQ(vm.bp_executions()[3].export_index, 4);
  CHECK_EQ(vm.bp_executions()[3].entry_offset, 301);
  CHECK_EQ(vm.bp_executions()[3].step_count, 13);
  CHECK_EQ(vm.bp_executions()[3].latent_resume_pc, -1);
  CHECK_EQ(vm.events().size(), std::size_t(5));
  for (const rv::RunEvent& event : vm.events()) {
    CHECK_EQ(event.kind, std::string("command_enter"));
  }
  for (const rv::RuntimeCommand& cmd : vm.commands()) {
    CHECK_EQ(cmd.finished, 1);
  }

  // Each BP base thunk returns 1 (yield): with auto_resume=false the VM parks
  // after the first BP command.
  rv::VmConfig manual;
  manual.auto_resume = false;
  rv::RecoveredVm parked(lib, manual);
  CHECK_EQ(parked.start("/Game/Test/CS_Bp"), std::string("stopped"));
  CHECK_EQ(parked.ticks(), 1);
  CHECK(parked.state() == rv::VmState::Waiting);
  REQUIRE(parked.bp_executions().size() == std::size_t(1));
  CHECK_EQ(parked.dispatched_commands().size(), std::size_t(1));
}

namespace {

Json script_ref(const char* path) {
  Json path_properties = Json::object();
  path_properties.set("Path", Json(path));
  Json instanced = Json::object();
  instanced.set("properties", std::move(path_properties));
  Json value = Json::object();
  value.set("instanced_struct", std::move(instanced));
  return value;
}

Json run_script_asset(const char* asset_path, const char* target_path) {
  return simple_asset(
      asset_path, ints({1, 2}),
      Json::Array{
          make_export_with_props(
              1, "CBS_Command_RunScript",
              {make_prop("Script", "StructProperty",
                         script_ref(target_path))}),
          make_export(2, "CBS_Command_Comment")});
}

}  // namespace

// ---------------------------------------------------------------------------
// RunScript: success copy/frame/version, missing target, recursion, depth
// ---------------------------------------------------------------------------
TEST_CASE("event_recovered_vm_agent29.run_script_success") {
  Json::Array assets;
  assets.push_back(run_script_asset("/Game/Test/CS_RootA",
                                    "/Game/Test/CS_TargetB.CS_TargetB"));
  assets.push_back(simple_asset(
      "/Game/Test/CS_TargetB", ints({1, 2}),
      Json::Array{make_export(1, "CBS_Command_Comment"),
                  make_export(2, "CBS_Command_Comment")}));
  const story::ScriptLibrary lib = make_library_from_assets(std::move(assets));
  REQUIRE(lib.size() == std::size_t(2));

  rv::RecoveredVm vm(lib, {});
  CHECK_EQ(vm.start("/Game/Test/CS_RootA"), std::string("stopped"));
  CHECK_EQ(vm.ticks(), 4);
  REQUIRE(vm.dispatched_commands().size() == std::size_t(4));
  CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_RunScript"));
  CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_Comment"));
  CHECK_EQ(vm.dispatched_commands()[2], std::string("CBS_Command_Comment"));
  CHECK_EQ(vm.dispatched_commands()[3], std::string("CBS_Command_Comment"));

  REQUIRE(vm.commands().size() == std::size_t(4));
  const rv::RuntimeCommand& run = vm.commands()[0];
  CHECK_EQ(run.asset_path, std::string("/Game/Test/CS_RootA"));
  CHECK_EQ(run.export_index, 1);
  CHECK_EQ(run.class_name, std::string("CBS_Command_RunScript"));
  CHECK(run.sub_commands == std::vector<int>({1, 2}));
  CHECK(run.has_run_script_version);
  CHECK_EQ(run.run_script_version, int64_t(4));
  CHECK(run.ctx_bound);
  // Nested frame push keeps the VM active without post_exec/callback, so the
  // RunScript command itself stays finished=0 (reference pump semantics).
  CHECK_EQ(run.finished, 0);
  CHECK_EQ(run.generation, 1);
  CHECK_EQ(run.sequence, 1);
  CHECK_EQ(vm.commands()[1].asset_path, std::string("/Game/Test/CS_TargetB"));
  CHECK_EQ(vm.commands()[1].export_index, 1);
  CHECK_EQ(vm.commands()[2].asset_path, std::string("/Game/Test/CS_TargetB"));
  CHECK_EQ(vm.commands()[2].export_index, 2);
  CHECK_EQ(vm.commands()[3].asset_path, std::string("/Game/Test/CS_RootA"));
  CHECK_EQ(vm.commands()[3].export_index, 2);

  REQUIRE(vm.events().size() == std::size_t(5));
  CHECK_EQ(vm.events()[0].kind, std::string("command_enter"));
  CHECK_EQ(vm.events()[0].tick, 1);
  CHECK_EQ(vm.events()[0].class_name, std::string("CBS_Command_RunScript"));
  CHECK_EQ(vm.events()[1].kind, std::string("run_script"));
  CHECK_EQ(vm.events()[1].tick, 1);
  CHECK_EQ(vm.events()[1].asset_path, std::string("/Game/Test/CS_RootA"));
  CHECK_EQ(vm.events()[1].export_index, 1);
  CHECK_EQ(vm.events()[1].target_asset, std::string("/Game/Test/CS_TargetB"));
  CHECK(vm.events()[1].frame_pushed);
  CHECK_EQ(vm.events()[2].kind, std::string("command_enter"));
  CHECK_EQ(vm.events()[2].tick, 2);
  CHECK_EQ(vm.events()[2].asset_path, std::string("/Game/Test/CS_TargetB"));
  CHECK_EQ(vm.events()[2].export_index, 1);
  CHECK_EQ(vm.events()[3].tick, 3);
  CHECK_EQ(vm.events()[3].asset_path, std::string("/Game/Test/CS_TargetB"));
  CHECK_EQ(vm.events()[3].export_index, 2);
  CHECK_EQ(vm.events()[4].tick, 4);
  CHECK_EQ(vm.events()[4].asset_path, std::string("/Game/Test/CS_RootA"));
  CHECK_EQ(vm.events()[4].export_index, 2);

  REQUIRE(vm.run_stack().size() == std::size_t(2));
  CHECK_EQ(vm.run_stack()[0], std::string("/Game/Test/CS_RootA"));
  CHECK_EQ(vm.run_stack()[1], std::string("/Game/Test/CS_TargetB"));
  CHECK_EQ(vm.run_depth(), 1);
  CHECK(vm.diagnostics().empty());
  CHECK(vm.bp_executions().empty());
  CHECK(vm.frames().empty());
  CHECK(!vm.has_error());
}

TEST_CASE("event_recovered_vm_agent29.run_script_missing_target") {
  // Synthetic missing target keeps running after the failed RunScript.
  {
    const story::ScriptLibrary lib = make_library(run_script_asset(
        "/Game/Test/CS_MissingRoot", "/Game/Test/CS_Missing.CS_Missing"));
    REQUIRE(lib.size() == 1);
    rv::RecoveredVm vm(lib, {});
    CHECK_EQ(vm.start("/Game/Test/CS_MissingRoot"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 2);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(2));
    CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_RunScript"));
    CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_Comment"));
    REQUIRE(vm.commands().size() == std::size_t(2));
    CHECK(vm.commands()[0].sub_commands.empty());
    CHECK(!vm.commands()[0].has_run_script_version);
    CHECK(!vm.commands()[0].ctx_bound);
    CHECK_EQ(vm.commands()[0].finished, 1);
    REQUIRE(vm.diagnostics().size() == std::size_t(1));
    const rv::Diagnostic& diagnostic = vm.diagnostics()[0];
    CHECK_EQ(diagnostic.tick, 1);
    CHECK_EQ(diagnostic.command, std::string("CBS_Command_RunScript"));
    CHECK_EQ(diagnostic.source_asset, std::string("/Game/Test/CS_MissingRoot"));
    CHECK_EQ(diagnostic.export_index, 1);
    CHECK_EQ(diagnostic.target_path, std::string("/Game/Test/CS_Missing.CS_Missing"));
    CHECK_EQ(diagnostic.target_asset, std::string("/Game/Test/CS_Missing"));
    CHECK_EQ(diagnostic.reason, std::string("the script asset could not be resolved"));
    CHECK_EQ(diagnostic.string_va, std::string("0x14756c310"));
    CHECK_EQ(diagnostic.return_value, 0);
    CHECK(!diagnostic.frame_pushed);
    REQUIRE(vm.run_stack().size() == std::size_t(1));
    CHECK_EQ(vm.run_stack()[0], std::string("/Game/Test/CS_MissingRoot"));
    int run_script_events = 0;
    for (const rv::RunEvent& event : vm.events()) {
      if (event.kind == "run_script") {
        ++run_script_events;
      }
    }
    CHECK_EQ(run_script_events, 0);
    CHECK(!vm.has_error());
  }

  // Missing/empty Path in the Script struct resolves to an empty target and
  // still records the unresolved-script diagnostic.
  {
    Json empty_script = Json::object();
    Json empty_props = Json::object();
    Json instanced = Json::object();
    instanced.set("properties", std::move(empty_props));
    empty_script.set("instanced_struct", std::move(instanced));
    const story::ScriptLibrary lib = make_library(simple_asset(
        "/Game/Test/CS_EmptyScriptPath", ints({1, 2}),
        Json::Array{
            make_export_with_props(
                1, "CBS_Command_RunScript",
                {make_prop("Script", "StructProperty", std::move(empty_script))}),
            make_export(2, "CBS_Command_Comment")}));
    rv::RecoveredVm vm(lib, {});
    CHECK_EQ(vm.start("/Game/Test/CS_EmptyScriptPath"), std::string("stopped"));
    REQUIRE(vm.diagnostics().size() == std::size_t(1));
    CHECK_EQ(vm.diagnostics()[0].reason,
             std::string("the script asset could not be resolved"));
    CHECK_EQ(vm.diagnostics()[0].string_va, std::string("0x14756c310"));
    CHECK_EQ(vm.diagnostics()[0].target_path, std::string(""));
    CHECK_EQ(vm.diagnostics()[0].target_asset, std::string(""));
    CHECK_EQ(vm.ticks(), 2);
  }

  // Real corpus defect: CS_Serach_ConfirmFinishSearch export 44 (RunScript)
  // targets EVENT_060/CS_EVENT_060_00 which is absent from the decoded
  // library (only CS_EVENT_060_01 exists). A root pointing at that export
  // reproduces the unresolved-script path with the real corpus properties.
  {
    const char* corpus_defect_json = R"json({
      "assets": [{
        "asset_path": "/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch",
        "event_script_category": "Search",
        "root_export_index": 50,
        "execution_order_export_indices": [50, 44],
        "exports": [
          {"export_index": 50, "name": "CBS_ScriptAsset_35", "class_name": "CBS_ScriptAsset",
           "properties": [
             {"name": "Commands", "type": "ArrayProperty", "value": [44]},
             {"name": "Fingerprint", "type": "StructProperty",
              "value": {"CompilerVersion": 4}}
           ]},
          {"export_index": 44, "name": "CBS_Command_RunScript_4", "outer_export_index": 20,
           "top_level_order": 44, "class_name": "CBS_Command_RunScript",
           "properties": [
             {"name": "Script", "type": "StructProperty",
              "value": {"instanced_struct": {"properties": {
                "Path": "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00.CS_EVENT_060_00"}}}}
           ]}
        ]
      }]
    })json";
    save::Result<story::ScriptLibrary> loaded =
        story::ScriptLibrary::load_from_json_text(corpus_defect_json);
    REQUIRE(loaded.ok());
    const story::ScriptLibrary lib = loaded.take();
    REQUIRE(lib.size() == std::size_t(1));
    rv::RecoveredVm vm(lib, {});
    CHECK_EQ(vm.start("/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch"),
             std::string("stopped"));
    CHECK_EQ(vm.ticks(), 1);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(1));
    CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_RunScript"));
    REQUIRE(vm.diagnostics().size() == std::size_t(1));
    const rv::Diagnostic& diagnostic = vm.diagnostics()[0];
    CHECK_EQ(diagnostic.tick, 1);
    CHECK_EQ(diagnostic.source_asset,
             std::string("/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch"));
    CHECK_EQ(diagnostic.export_index, 44);
    CHECK_EQ(diagnostic.target_path,
             std::string("/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00.CS_EVENT_060_00"));
    CHECK_EQ(diagnostic.target_asset,
             std::string("/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00"));
    CHECK_EQ(diagnostic.reason,
             std::string("the script asset could not be resolved"));
    CHECK_EQ(diagnostic.string_va, std::string("0x14756c310"));
    CHECK_EQ(diagnostic.return_value, 0);
    CHECK(!diagnostic.frame_pushed);
    REQUIRE(vm.commands().size() == std::size_t(1));
    CHECK(vm.commands()[0].finished == 1);
    CHECK(vm.commands()[0].sub_commands.empty());
    CHECK(!vm.has_error());
  }
}

TEST_CASE("event_recovered_vm_agent29.run_script_recursion_and_depth") {
  // Direct self-recursion: target equals the root that started this run.
  {
    const story::ScriptLibrary lib = make_library(run_script_asset(
        "/Game/Test/CS_Self", "/Game/Test/CS_Self.CS_Self"));
    REQUIRE(lib.size() == 1);
    rv::RecoveredVm vm(lib, {});
    CHECK_EQ(vm.start("/Game/Test/CS_Self"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 2);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(2));
    CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_RunScript"));
    CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_Comment"));
    REQUIRE(vm.diagnostics().size() == std::size_t(1));
    CHECK_EQ(vm.diagnostics()[0].reason,
             std::string("the target script is the one that started this run"));
    CHECK_EQ(vm.diagnostics()[0].string_va, std::string("0x14756c430"));
    CHECK_EQ(vm.diagnostics()[0].target_asset,
             std::string("/Game/Test/CS_Self"));
    REQUIRE(vm.run_stack().size() == std::size_t(1));
    CHECK_EQ(vm.run_stack()[0], std::string("/Game/Test/CS_Self"));
    CHECK(!vm.has_error());
  }

  // Indirect recursion A -> B -> C -> B: target B is already further up the
  // call chain (not the origin A).
  {
    Json::Array assets;
    assets.push_back(run_script_asset("/Game/Test/CS_IndA", "/Game/Test/CS_IndB"));
    assets.push_back(run_script_asset("/Game/Test/CS_IndB", "/Game/Test/CS_IndC"));
    assets.push_back(run_script_asset("/Game/Test/CS_IndC", "/Game/Test/CS_IndB"));
    const story::ScriptLibrary lib = make_library_from_assets(std::move(assets));
    REQUIRE(lib.size() == std::size_t(3));
    rv::RecoveredVm vm(lib, {});
    CHECK_EQ(vm.start("/Game/Test/CS_IndA"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 6);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(6));
    CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_RunScript"));
    CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_RunScript"));
    CHECK_EQ(vm.dispatched_commands()[2], std::string("CBS_Command_RunScript"));
    CHECK_EQ(vm.dispatched_commands()[3], std::string("CBS_Command_Comment"));
    CHECK_EQ(vm.dispatched_commands()[4], std::string("CBS_Command_Comment"));
    CHECK_EQ(vm.dispatched_commands()[5], std::string("CBS_Command_Comment"));
    REQUIRE(vm.commands().size() == std::size_t(6));
    CHECK(vm.commands()[0].sub_commands == std::vector<int>({1, 2}));
    CHECK(vm.commands()[1].sub_commands == std::vector<int>({1, 2}));
    CHECK(vm.commands()[2].sub_commands.empty());
    CHECK(!vm.commands()[2].has_run_script_version);
    CHECK_EQ(vm.commands()[3].asset_path, std::string("/Game/Test/CS_IndC"));
    CHECK_EQ(vm.commands()[3].export_index, 2);
    CHECK_EQ(vm.commands()[4].asset_path, std::string("/Game/Test/CS_IndB"));
    CHECK_EQ(vm.commands()[4].export_index, 2);
    CHECK_EQ(vm.commands()[5].asset_path, std::string("/Game/Test/CS_IndA"));
    CHECK_EQ(vm.commands()[5].export_index, 2);
    REQUIRE(vm.diagnostics().size() == std::size_t(1));
    const rv::Diagnostic& diagnostic = vm.diagnostics()[0];
    CHECK_EQ(diagnostic.tick, 3);
    CHECK_EQ(diagnostic.source_asset, std::string("/Game/Test/CS_IndC"));
    CHECK_EQ(diagnostic.export_index, 1);
    CHECK_EQ(diagnostic.target_asset, std::string("/Game/Test/CS_IndB"));
    CHECK_EQ(diagnostic.reason,
             std::string("the target script is already running further up the call chain"));
    CHECK_EQ(diagnostic.string_va, std::string("0x14756c3b0"));
    int command_enter_events = 0;
    int run_script_events = 0;
    for (const rv::RunEvent& event : vm.events()) {
      if (event.kind == "command_enter") {
        ++command_enter_events;
      } else if (event.kind == "run_script") {
        ++run_script_events;
        CHECK(event.frame_pushed);
      }
    }
    CHECK_EQ(command_enter_events, 6);
    CHECK_EQ(run_script_events, 2);
    REQUIRE(vm.run_stack().size() == std::size_t(3));
    CHECK_EQ(vm.run_stack()[0], std::string("/Game/Test/CS_IndA"));
    CHECK_EQ(vm.run_stack()[1], std::string("/Game/Test/CS_IndB"));
    CHECK_EQ(vm.run_stack()[2], std::string("/Game/Test/CS_IndC"));
    CHECK(!vm.has_error());
  }

  // Linear chain A -> B -> C for nested depth-limit checks (C has no
  // RunScript).
  Json::Array chain_assets;
  chain_assets.push_back(run_script_asset("/Game/Test/CS_ChainA", "/Game/Test/CS_ChainB"));
  chain_assets.push_back(run_script_asset("/Game/Test/CS_ChainB", "/Game/Test/CS_ChainC"));
  chain_assets.push_back(simple_asset(
      "/Game/Test/CS_ChainC", ints({1}),
      Json::Array{make_export(1, "CBS_Command_Comment")}));
  const story::ScriptLibrary chain_lib =
      make_library_from_assets(std::move(chain_assets));
  REQUIRE(chain_lib.size() == std::size_t(3));

  // limit 1: A->B allowed (one nested frame), B->C rejected.
  {
    rv::VmConfig config;
    config.nested_script_depth_limit = 1;
    rv::RecoveredVm vm(chain_lib, config);
    CHECK_EQ(vm.start("/Game/Test/CS_ChainA"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 4);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(4));
    CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_RunScript"));
    CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_RunScript"));
    CHECK_EQ(vm.dispatched_commands()[2], std::string("CBS_Command_Comment"));
    CHECK_EQ(vm.dispatched_commands()[3], std::string("CBS_Command_Comment"));
    REQUIRE(vm.commands().size() == std::size_t(4));
    CHECK(vm.commands()[0].sub_commands == std::vector<int>({1, 2}));
    CHECK(vm.commands()[1].sub_commands.empty());
    REQUIRE(vm.diagnostics().size() == std::size_t(1));
    CHECK_EQ(vm.diagnostics()[0].tick, 2);
    CHECK_EQ(vm.diagnostics()[0].source_asset, std::string("/Game/Test/CS_ChainB"));
    CHECK_EQ(vm.diagnostics()[0].export_index, 1);
    CHECK_EQ(vm.diagnostics()[0].target_asset, std::string("/Game/Test/CS_ChainC"));
    CHECK_EQ(vm.diagnostics()[0].reason,
             std::string("the nested script depth limit of 1 was reached"));
    CHECK_EQ(vm.diagnostics()[0].string_va, std::string("0x14756c4a0"));
    REQUIRE(vm.run_stack().size() == std::size_t(2));
    CHECK_EQ(vm.run_stack()[0], std::string("/Game/Test/CS_ChainA"));
    CHECK_EQ(vm.run_stack()[1], std::string("/Game/Test/CS_ChainB"));
    int run_script_events = 0;
    for (const rv::RunEvent& event : vm.events()) {
      if (event.kind == "run_script") {
        ++run_script_events;
      }
    }
    CHECK_EQ(run_script_events, 1);
  }

  // limit 0: even the first nested RunScript is rejected at the root.
  {
    rv::VmConfig config;
    config.nested_script_depth_limit = 0;
    rv::RecoveredVm vm(chain_lib, config);
    CHECK_EQ(vm.start("/Game/Test/CS_ChainA"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 2);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(2));
    CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_RunScript"));
    CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_Comment"));
    REQUIRE(vm.diagnostics().size() == std::size_t(1));
    CHECK_EQ(vm.diagnostics()[0].tick, 1);
    CHECK_EQ(vm.diagnostics()[0].source_asset, std::string("/Game/Test/CS_ChainA"));
    CHECK_EQ(vm.diagnostics()[0].target_asset, std::string("/Game/Test/CS_ChainB"));
    CHECK_EQ(vm.diagnostics()[0].reason,
             std::string("the nested script depth limit of 0 was reached"));
    CHECK_EQ(vm.diagnostics()[0].string_va, std::string("0x14756c4a0"));
    REQUIRE(vm.run_stack().size() == std::size_t(1));
    CHECK_EQ(vm.run_stack()[0], std::string("/Game/Test/CS_ChainA"));
  }

  // Negative limit is cmovs-clamped to 0 (0x14448ed8d), so it rejects every
  // RunScript and the %d message formats the clamped limit 0.
  {
    rv::VmConfig config;
    config.nested_script_depth_limit = -5;
    rv::RecoveredVm vm(chain_lib, config);
    CHECK_EQ(vm.start("/Game/Test/CS_ChainA"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 2);
    REQUIRE(vm.diagnostics().size() == std::size_t(1));
    CHECK_EQ(vm.diagnostics()[0].tick, 1);
    CHECK_EQ(vm.diagnostics()[0].reason,
             std::string("the nested script depth limit of 0 was reached"));
    CHECK_EQ(vm.diagnostics()[0].string_va, std::string("0x14756c4a0"));
    REQUIRE(vm.run_stack().size() == std::size_t(1));
    CHECK_EQ(vm.run_stack()[0], std::string("/Game/Test/CS_ChainA"));
  }

  // Default limit is 8: cooked [/Script/ChobiScript.CBS_Settings]
  // MaxNestedScriptDepth=8 from DefaultGame.ini (analysis/metadata/engine.json);
  // the 3-script chain is within it and fully executes.
  {
    rv::VmConfig config;
    config.rand_source = []() { return 0; };
    rv::RecoveredVm vm(chain_lib, config);
    CHECK_EQ(vm.start("/Game/Test/CS_ChainA"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 5);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(5));
    CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_RunScript"));
    CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_RunScript"));
    CHECK_EQ(vm.dispatched_commands()[2], std::string("CBS_Command_Comment"));
    CHECK_EQ(vm.dispatched_commands()[3], std::string("CBS_Command_Comment"));
    CHECK_EQ(vm.dispatched_commands()[4], std::string("CBS_Command_Comment"));
    REQUIRE(vm.commands().size() == std::size_t(5));
    CHECK_EQ(vm.commands()[0].asset_path, std::string("/Game/Test/CS_ChainA"));
    CHECK_EQ(vm.commands()[1].asset_path, std::string("/Game/Test/CS_ChainB"));
    CHECK_EQ(vm.commands()[2].asset_path, std::string("/Game/Test/CS_ChainC"));
    CHECK_EQ(vm.commands()[3].asset_path, std::string("/Game/Test/CS_ChainB"));
    CHECK_EQ(vm.commands()[4].asset_path, std::string("/Game/Test/CS_ChainA"));
    CHECK(vm.diagnostics().empty());
    REQUIRE(vm.run_stack().size() == std::size_t(3));
    CHECK_EQ(vm.run_stack()[0], std::string("/Game/Test/CS_ChainA"));
    CHECK_EQ(vm.run_stack()[1], std::string("/Game/Test/CS_ChainB"));
    CHECK_EQ(vm.run_stack()[2], std::string("/Game/Test/CS_ChainC"));
    int run_script_events = 0;
    for (const rv::RunEvent& event : vm.events()) {
      if (event.kind == "run_script") {
        ++run_script_events;
        CHECK(event.frame_pushed);
      }
    }
    CHECK_EQ(run_script_events, 2);
  }

  // Cooked default limit 8 boundary: chain Deep0->Deep1->...->Deep10 allows
  // 9 active frames (Deep0 root + 8 nested, Deep0..Deep8); the RunScript in
  // Deep8 targeting Deep9 is rejected with the %d message formatting 8.
  {
    Json::Array deep_assets;
    for (int i = 0; i <= 10; ++i) {
      const std::string path = "/Game/Test/CS_Deep" + std::to_string(i);
      if (i == 10) {
        deep_assets.push_back(simple_asset(
            path.c_str(), ints({1}),
            Json::Array{make_export(1, "CBS_Command_Comment")}));
      } else {
        const std::string target =
            "/Game/Test/CS_Deep" + std::to_string(i + 1);
        deep_assets.push_back(
            run_script_asset(path.c_str(), target.c_str()));
      }
    }
    const story::ScriptLibrary deep_lib =
        make_library_from_assets(std::move(deep_assets));
    REQUIRE(deep_lib.size() == std::size_t(11));
    rv::RecoveredVm vm(deep_lib, {});
    CHECK_EQ(vm.start("/Game/Test/CS_Deep0"), std::string("stopped"));
    CHECK_EQ(vm.ticks(), 18);
    REQUIRE(vm.dispatched_commands().size() == std::size_t(18));
    for (int i = 0; i < 9; ++i) {
      CHECK_EQ(vm.dispatched_commands()[static_cast<std::size_t>(i)],
               std::string("CBS_Command_RunScript"));
    }
    REQUIRE(vm.diagnostics().size() == std::size_t(1));
    CHECK_EQ(vm.diagnostics()[0].tick, 9);
    CHECK_EQ(vm.diagnostics()[0].source_asset,
             std::string("/Game/Test/CS_Deep8"));
    CHECK_EQ(vm.diagnostics()[0].target_asset,
             std::string("/Game/Test/CS_Deep9"));
    CHECK_EQ(vm.diagnostics()[0].reason,
             std::string("the nested script depth limit of 8 was reached"));
    CHECK_EQ(vm.diagnostics()[0].string_va, std::string("0x14756c4a0"));
    REQUIRE(vm.run_stack().size() == std::size_t(9));
    CHECK_EQ(vm.run_stack()[0], std::string("/Game/Test/CS_Deep0"));
    CHECK_EQ(vm.run_stack()[8], std::string("/Game/Test/CS_Deep8"));
  }

  // 0x144487d30 compiled-cache state check runs before the call-chain walk:
  // state <=0 -> "The script has never been compiled" and state >0 != 4 ->
  // "The compiled command cache is stale"; both are formatted into
  // 0x14756c360 "the target script is not compiled: %s" and fall through.
  {
    Json::Array assets;
    assets.push_back(run_script_asset("/Game/Test/CS_CompileRoot",
                                      "/Game/Test/CS_CompileTarget"));
    assets.push_back(simple_asset(
        "/Game/Test/CS_CompileTarget", ints({1}),
        Json::Array{make_export(1, "CBS_Command_Comment")}));
    const story::ScriptLibrary lib = make_library_from_assets(std::move(assets));
    REQUIRE(lib.size() == std::size_t(2));

    for (const std::pair<int, const char*> expectation :
         {std::make_pair(0, "the target script is not compiled: The script has never been compiled"),
          std::make_pair(-1, "the target script is not compiled: The script has never been compiled"),
          std::make_pair(3, "the target script is not compiled: The compiled command cache is stale")}) {
      rv::VmConfig config;
      config.script_compile_state =
          [state = expectation.first](std::string_view) { return state; };
      rv::RecoveredVm vm(lib, config);
      CHECK_EQ(vm.start("/Game/Test/CS_CompileRoot"), std::string("stopped"));
      CHECK_EQ(vm.ticks(), 2);
      REQUIRE(vm.dispatched_commands().size() == std::size_t(2));
      CHECK_EQ(vm.dispatched_commands()[0], std::string("CBS_Command_RunScript"));
      CHECK_EQ(vm.dispatched_commands()[1], std::string("CBS_Command_Comment"));
      REQUIRE(vm.diagnostics().size() == std::size_t(1));
      CHECK_EQ(vm.diagnostics()[0].tick, 1);
      CHECK_EQ(vm.diagnostics()[0].source_asset,
               std::string("/Game/Test/CS_CompileRoot"));
      CHECK_EQ(vm.diagnostics()[0].target_asset,
               std::string("/Game/Test/CS_CompileTarget"));
      CHECK_EQ(vm.diagnostics()[0].reason, std::string(expectation.second));
      CHECK_EQ(vm.diagnostics()[0].string_va, std::string("0x14756c360"));
      CHECK_EQ(vm.diagnostics()[0].return_value, 0);
      CHECK(!vm.diagnostics()[0].frame_pushed);
      CHECK(vm.commands()[0].sub_commands.empty());
      CHECK_EQ(vm.commands()[0].finished, 1);
      CHECK(!vm.has_error());
    }
  }
}

// ---------------------------------------------------------------------------
// 126-script corpus dry-run parity with tools/gameplay/eventscript_vm_reference.py
// (all_false and all_true condition policies, default config)
// ---------------------------------------------------------------------------
namespace {

struct DryRunResult {
  int ticks = 0;
  int command_dispatches = 0;
  int condition_dispatches = 0;
  int bp_executions = 0;
  int diagnostics = 0;
  int command_enter_events = 0;
  int run_script_events = 0;
  int call_function_events = 0;
  int contract_failures = 0;
  std::map<std::string, int> command_histogram;
  std::map<std::string, int> condition_histogram;
  std::map<std::string, int> bp_by_class;
  std::string command_histogram_text;
  std::string condition_histogram_text;
  std::string trace_text;
  uint64_t command_histogram_hash = 0;
  uint64_t condition_histogram_hash = 0;
  uint64_t trace_hash = 0;
};

std::string serialize_histogram(const std::map<std::string, int>& histogram) {
  std::string out;
  for (const auto& entry : histogram) {
    out += entry.first;
    out += '=';
    out += std::to_string(entry.second);
    out += ';';
  }
  return out;
}

DryRunResult run_corpus_dry_run(const story::ScriptLibrary& library,
                                rv::ConditionPolicy policy) {
  DryRunResult result;
  rv::VmConfig config;
  config.condition_policy = policy;
  // Match the Python reference structural dry-run default (rand_source None
  // behaves like rand()==0 so repeat runs are deterministic).
  config.rand_source = []() { return 0; };
  std::string trace;
  for (const story::Script& script : library.scripts()) {
    rv::RecoveredVm vm(library, config);
    const std::string status = vm.start(script.asset_path);
    if (status != "stopped" || vm.has_error() ||
        vm.state() != rv::VmState::Stopped || !vm.frames().empty() ||
        !vm.callbacks().empty()) {
      ++result.contract_failures;
    }

    result.ticks += vm.ticks();
    result.command_dispatches += static_cast<int>(vm.dispatched_commands().size());
    result.condition_dispatches +=
        static_cast<int>(vm.dispatched_conditions().size());
    result.bp_executions += static_cast<int>(vm.bp_executions().size());
    result.diagnostics += static_cast<int>(vm.diagnostics().size());
    for (const std::string& name : vm.dispatched_commands()) {
      result.command_histogram[name] += 1;
    }
    for (const std::string& name : vm.dispatched_conditions()) {
      result.condition_histogram[name] += 1;
    }
    for (const rv::BpExecution& bp : vm.bp_executions()) {
      result.bp_by_class[bp.class_name] += 1;
    }

    int command_enter = 0;
    int run_script = 0;
    int call_function = 0;
    for (const rv::RunEvent& event : vm.events()) {
      if (event.kind == "command_enter") {
        ++command_enter;
      } else if (event.kind == "run_script") {
        ++run_script;
      } else if (event.kind == "call_function") {
        ++call_function;
      }
    }
    result.command_enter_events += command_enter;
    result.run_script_events += run_script;
    result.call_function_events += call_function;

    trace += script.asset_path;
    trace += '|';
    trace += status;
    trace += '|';
    trace += std::to_string(vm.ticks());
    trace += '|';
    trace += std::to_string(vm.dispatched_commands().size());
    trace += '|';
    trace += std::to_string(vm.dispatched_conditions().size());
    trace += '|';
    trace += std::to_string(vm.bp_executions().size());
    trace += '|';
    trace += std::to_string(vm.diagnostics().size());
    trace += '|';
    trace += std::to_string(command_enter);
    trace += '|';
    trace += std::to_string(run_script);
    trace += '|';
    trace += std::to_string(call_function);
    trace += '|';
    trace += join(vm.dispatched_commands(), ",");
    trace += '|';
    trace += join(vm.dispatched_conditions(), ",");
    trace += ';';
  }
  result.trace_text = std::move(trace);
  result.command_histogram_text = serialize_histogram(result.command_histogram);
  result.condition_histogram_text =
      serialize_histogram(result.condition_histogram);
  const uint64_t fnv_offset = 0xcbf29ce484222325ULL;
  result.command_histogram_hash =
      fnv1a_update(fnv_offset, result.command_histogram_text);
  result.condition_histogram_hash =
      fnv1a_update(fnv_offset, result.condition_histogram_text);
  result.trace_hash = fnv1a_update(fnv_offset, result.trace_text);
  return result;
}

}  // namespace

TEST_CASE("event_recovered_vm_agent29.corpus_all_false_parity") {
  save::Result<story::ScriptLibrary> loaded = story::ScriptLibrary::load_from_file(
      source_path("analysis/gameplay/event_scripts_decoded.json"));
  REQUIRE(loaded.ok());
  const story::ScriptLibrary library = loaded.take();
  REQUIRE(library.size() == std::size_t(126));

  DryRunResult result =
      run_corpus_dry_run(library, rv::ConditionPolicy::AllFalse);

  // Precomputed with tools/gameplay/eventscript_vm_reference.py
  // (condition_policy='all_false', default config).
  CHECK_EQ(result.contract_failures, 0);
  CHECK_EQ(result.ticks, 4864);
  CHECK_EQ(result.command_dispatches, 4582);
  CHECK_EQ(result.command_histogram.size(), std::size_t(163));
  CHECK_EQ(result.condition_dispatches, 282);
  CHECK_EQ(result.condition_histogram.size(), std::size_t(34));
  CHECK_EQ(result.bp_executions, 18);
  CHECK_EQ(result.diagnostics, 0);
  CHECK_EQ(result.command_enter_events, 4582);
  CHECK_EQ(result.run_script_events, 143);
  CHECK_EQ(result.call_function_events, 13);

  CHECK_EQ(result.bp_by_class["BP_ChobiCommand_AddCoinBattleWin_C"], 3);
  CHECK_EQ(result.bp_by_class["BP_ChobiCommand_HideCoinUI_C"], 6);
  CHECK_EQ(result.bp_by_class["BP_ChobiCommand_ShowSelectGlassGuide_C"], 4);
  CHECK_EQ(result.bp_by_class["BP_ChobiCommand_HideSelectGlassGuide_C"], 5);

  CHECK_EQ(result.command_histogram["CBS_Command_Comment"], 2013);
  CHECK_EQ(result.command_histogram["BCS_ChobiCommand_Dialogue"], 340);
  CHECK_EQ(result.command_histogram["CBS_Command_Wait"], 336);
  CHECK_EQ(result.command_histogram["CBS_Command_RunScript"], 143);
  CHECK_EQ(result.command_histogram["BCS_ChobiCommand_PlaySE"], 107);
  CHECK_EQ(result.command_histogram["BCS_ChobiCommand_FadeOut"], 95);
  CHECK_EQ(result.command_histogram["BCS_ChobiCommand_ChangeComicImage"], 84);
  CHECK_EQ(result.command_histogram["BCS_ChobiCommand_PlayFamAnim"], 81);
  CHECK_EQ(result.command_histogram["BCS_ChobiCommand_ComicBlackOut"], 74);
  CHECK_EQ(result.command_histogram["BCS_ChobiCommand_FadeIn"], 68);
  CHECK_EQ(result.command_histogram["BCS_ChobiCommand_HideComicBlackOut"], 67);
  CHECK_EQ(result.command_histogram["CBS_Command_Switch"], 59);

  CHECK_EQ(result.condition_histogram["CBS_Condition_ArgInt"], 59);
  CHECK_EQ(result.condition_histogram["BCS_ChobiCondition_CurrentPhase"], 42);
  CHECK_EQ(result.condition_histogram["BCS_ChobiCondition_GameLevel"], 31);
  CHECK_EQ(result.condition_histogram["CBS_Condition_ResultIndex"], 31);
  CHECK_EQ(result.condition_histogram["BCS_ChobiCondition_ChallengeMode"], 28);
  CHECK_EQ(result.condition_histogram["BCS_ChobiCondition_DemoBuild"], 12);
  CHECK_EQ(result.condition_histogram["BCS_ChobiCondition_FamTableLevel"], 7);
  CHECK_EQ(result.condition_histogram["BCS_ChobiCondition_RemainLife"], 6);

  CHECK_EQ(hex64(result.command_histogram_hash),
           std::string("b4dcf3bccabd897e"));
  CHECK_EQ(hex64(result.condition_histogram_hash),
           std::string("d3d69d371104a5b8"));
  CHECK_EQ(hex64(result.trace_hash), std::string("a38b43eec2997496"));
}

TEST_CASE("event_recovered_vm_agent29.corpus_all_true_parity") {
  save::Result<story::ScriptLibrary> loaded = story::ScriptLibrary::load_from_file(
      source_path("analysis/gameplay/event_scripts_decoded.json"));
  REQUIRE(loaded.ok());
  const story::ScriptLibrary library = loaded.take();
  REQUIRE(library.size() == std::size_t(126));

  DryRunResult result =
      run_corpus_dry_run(library, rv::ConditionPolicy::AllTrue);

  // Precomputed with tools/gameplay/eventscript_vm_reference.py
  // (condition_policy='all_true', default config).
  CHECK_EQ(result.contract_failures, 0);
  CHECK_EQ(result.ticks, 5074);
  CHECK_EQ(result.command_dispatches, 4911);
  CHECK_EQ(result.command_histogram.size(), std::size_t(165));
  CHECK_EQ(result.condition_dispatches, 163);
  CHECK_EQ(result.condition_histogram.size(), std::size_t(36));
  CHECK_EQ(result.bp_executions, 21);
  CHECK_EQ(result.diagnostics, 0);
  CHECK_EQ(result.command_enter_events, 4911);
  CHECK_EQ(result.run_script_events, 155);
  CHECK_EQ(result.call_function_events, 13);

  CHECK_EQ(result.bp_by_class["BP_ChobiCommand_AddCoinBattleWin_C"], 4);
  CHECK_EQ(result.bp_by_class["BP_ChobiCommand_HideCoinUI_C"], 5);
  CHECK_EQ(result.bp_by_class["BP_ChobiCommand_ShowSelectGlassGuide_C"], 5);
  CHECK_EQ(result.bp_by_class["BP_ChobiCommand_HideSelectGlassGuide_C"], 7);

  CHECK_EQ(result.command_histogram["CBS_Command_Comment"], 2158);
  CHECK_EQ(result.command_histogram["BCS_ChobiCommand_Dialogue"], 417);
  CHECK_EQ(result.command_histogram["CBS_Command_Wait"], 344);
  CHECK_EQ(result.command_histogram["CBS_Command_RunScript"], 155);
  CHECK_EQ(result.command_histogram["BCS_ChobiCommand_PlaySE"], 107);
  CHECK_EQ(result.command_histogram["BCS_ChobiCommand_PlayFamAnim"], 106);
  CHECK_EQ(result.command_histogram["BCS_ChobiCommand_FadeOut"], 98);
  CHECK_EQ(result.command_histogram["BCS_ChobiCommand_ChangeComicImage"], 83);
  CHECK_EQ(result.command_histogram["BCS_ChobiCommand_ComicBlackOut"], 73);
  CHECK_EQ(result.command_histogram["BCS_ChobiCommand_FadeIn"], 69);
  CHECK_EQ(result.command_histogram["BCS_ChobiCommand_HideComicBlackOut"], 68);
  CHECK_EQ(result.command_histogram["BCS_ChobiCommand_SetBGMVolume"], 67);

  CHECK_EQ(result.condition_histogram["CBS_Condition_ResultIndex"], 41);
  CHECK_EQ(result.condition_histogram["BCS_ChobiCondition_ChallengeMode"], 14);
  CHECK_EQ(result.condition_histogram["BCS_ChobiCondition_CurrentPhase"], 12);
  CHECK_EQ(result.condition_histogram["CBS_Condition_ArgInt"], 11);
  CHECK_EQ(result.condition_histogram["BCS_ChobiCondition_GameLevel"], 10);
  CHECK_EQ(result.condition_histogram["BCS_ChobiCondition_DemoBuild"], 8);
  CHECK_EQ(result.condition_histogram["BCS_ChobiCondition_FamTableLevel"], 7);
  CHECK_EQ(result.condition_histogram["BCS_ChobiCondition_HasEscapeSpecialSoul"], 5);

  CHECK_EQ(hex64(result.command_histogram_hash),
           std::string("3a99460d55f83afa"));
  CHECK_EQ(hex64(result.condition_histogram_hash),
           std::string("00e1ddfc7e07b2a1"));
  CHECK_EQ(hex64(result.trace_hash), std::string("02eed59c118e13a7"));
}
