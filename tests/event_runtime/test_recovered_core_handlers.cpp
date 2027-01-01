// Tests for the p09-recovered core EventScript handler slice (task p17,
// helper agent-27):
//   * 4 BP command classes decoded from cooked Kismet ubergraphs
//   * CBS_Command_RunScript resolve/compiled/recursion/depth/copy/frame rules
//   * CBS_Command_Jump register + post_exec relocation
//   * CBS_Command_Random weighted selection roll/weights/frame/return
//   * CBS_Command_Case/Weight shared Execute (frame_push Commands, returns 1)
//   * CBS_Command_Wait Seconds/wait flag/aborting/negative clamp
//   * corpus regression over the 126 decoded EventScripts
#include <cmath>
#include <cstdint>
#include <limits>
#include <map>
#include <set>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "dg/story/recovered_core_handlers.hpp"
#include "dg/story/script.hpp"
#include "test_framework.h"

#ifndef DG_EVENT_RUNTIME_SOURCE_DIR
#define DG_EVENT_RUNTIME_SOURCE_DIR "."
#endif

namespace {

namespace save = dg::save;
namespace story = dg::story;
namespace rec = dg::story::recovered;
using Json = save::Json;

std::string source_path(const char* relative) {
  return std::string(DG_EVENT_RUNTIME_SOURCE_DIR) + "/" + relative;
}

const save::Result<story::ScriptLibrary>& decoded_library_result() {
  static const save::Result<story::ScriptLibrary> loaded =
      story::ScriptLibrary::load_from_file(
          source_path("analysis/gameplay/event_scripts_decoded.json"));
  return loaded;
}

Json props(std::initializer_list<std::pair<const char*, Json>> items) {
  Json::Object object;
  for (const auto& item : items) {
    object.emplace(std::string(item.first), item.second);
  }
  return Json(std::move(object));
}

Json ref_list(const std::vector<int>& export_indices) {
  Json::Array array;
  for (int export_index : export_indices) {
    array.push_back(props({{"package_index", Json(export_index + 1)},
                           {"name", Json("ref")}}));
  }
  return Json(std::move(array));
}

Json instanced_path(const std::string& path) {
  Json inner = props({{"Path", Json(path)}});
  Json instanced = props({{"properties", std::move(inner)}});
  return props({{"instanced_struct", std::move(instanced)}});
}

story::Export make_export(int export_index, std::string class_name,
                          Json properties = Json::object()) {
  story::Export value;
  value.export_index = export_index;
  value.name = class_name + "_" + std::to_string(export_index);
  value.class_name = std::move(class_name);
  value.properties = std::move(properties);
  return value;
}

story::Script make_script(std::string asset_path,
                          std::vector<story::Export> exports,
                          std::vector<int> execution_order, int root_index) {
  story::Script script;
  script.asset_path = std::move(asset_path);
  script.root_export_index = root_index;
  script.exports = std::move(exports);
  script.execution_order = std::move(execution_order);
  script.rebuild_index();
  return script;
}

story::Script make_run_script_target(std::string asset_path,
                                     std::vector<int> root_commands,
                                     int compiler_version = 4) {
  Json fingerprint =
      props({{"CompilerVersion", Json(compiler_version)},
             {"SourceHash", Json("1234567890123456789")}});
  std::vector<story::Export> exports;
  exports.push_back(make_export(
      0, "CBS_EventScript",
      props({{"Commands", ref_list(root_commands)},
             {"Fingerprint", std::move(fingerprint)}})));
  int next_index = 1;
  for (int command_index : root_commands) {
    if (command_index >= next_index) {
      next_index = command_index + 1;
    }
    exports.push_back(make_export(command_index, "CBS_Command_Wait",
                                  props({{"Seconds", Json(0.25)}})));
  }
  for (int index = 1; index < next_index; ++index) {
    bool present = false;
    for (const story::Export& existing : exports) {
      if (existing.export_index == index) {
        present = true;
        break;
      }
    }
    if (!present) {
      exports.push_back(make_export(index, "CBS_Command_Comment"));
    }
  }
  return make_script(std::move(asset_path), std::move(exports),
                     root_commands, 0);
}

story::Export run_script_command(int export_index, const std::string& path) {
  return make_export(
      export_index, "CBS_Command_RunScript",
      props({{"Script", instanced_path(path)}}));
}

story::Export jump_command(int export_index, const std::string& label,
                           std::vector<Json> target_path, bool backward) {
  Json::Array path_array;
  for (Json& entry : target_path) {
    path_array.push_back(std::move(entry));
  }
  Json properties = props({{"Label", Json(label)},
                           {"TargetPath", Json(std::move(path_array))}});
  if (backward) {
    properties.set("bBackward", Json(true));
  }
  return make_export(export_index, "CBS_Command_Jump", std::move(properties));
}

Json jump_target_entry(int index, const char* section = "None") {
  return props({{"Section", Json(section)}, {"Index", Json(index)}});
}

}  // namespace

TEST_CASE("event_recovered_core.bp_program_table") {
  const std::vector<rec::BpProgram>& programs = rec::bp_programs();
  REQUIRE(programs.size() == 4);

  const rec::BpProgram* add_coin =
      rec::find_bp_program("BP_ChobiCommand_AddCoinBattleWin_C");
  const rec::BpProgram* hide_coin =
      rec::find_bp_program("BP_ChobiCommand_HideCoinUI_C");
  const rec::BpProgram* hide_guide =
      rec::find_bp_program("BP_ChobiCommand_HideSelectGlassGuide_C");
  const rec::BpProgram* show_guide =
      rec::find_bp_program("BP_ChobiCommand_ShowSelectGlassGuide_C");
  REQUIRE(add_coin != nullptr);
  REQUIRE(hide_coin != nullptr);
  REQUIRE(hide_guide != nullptr);
  REQUIRE(show_guide != nullptr);
  CHECK(rec::find_bp_program("BP_ChobiCommand_ShowLetterBox_C") == nullptr);
  CHECK(rec::find_bp_program("BP_ChobiCommand_HideLetterBox_C") == nullptr);
  CHECK(rec::find_bp_program("CBS_Command_Wait") == nullptr);

  // p09 dossier table: entry offsets 182/279/301/301; CFG steps 15/14/13/13.
  CHECK_EQ(add_coin->entry_offset, 182);
  CHECK_EQ(add_coin->ubergraph_expr_count, 18);
  CHECK_EQ(add_coin->steps.size(), std::size_t(15));
  CHECK_EQ(hide_coin->entry_offset, 279);
  CHECK_EQ(hide_coin->ubergraph_expr_count, 17);
  CHECK_EQ(hide_coin->steps.size(), std::size_t(14));
  CHECK_EQ(hide_guide->entry_offset, 301);
  CHECK_EQ(hide_guide->ubergraph_expr_count, 17);
  CHECK_EQ(hide_guide->steps.size(), std::size_t(13));
  CHECK_EQ(show_guide->entry_offset, 301);
  CHECK_EQ(show_guide->ubergraph_expr_count, 17);
  CHECK_EQ(show_guide->steps.size(), std::size_t(13));

  CHECK(std::string(add_coin->parent_execute_call) ==
        "Class'CBS_Command:Execute'");
  CHECK(std::string(add_coin->finish_call) ==
        "Class'CBS_Command:FinishExecute'");
  CHECK(std::string(hide_coin->finish_call) ==
        "Class'CBS_Command:FinishExecute'");

  CHECK(add_coin->array_is_not_empty_guard == false);
  CHECK(add_coin->unguarded_array_get == true);
  CHECK(hide_coin->array_is_not_empty_guard == true);
  CHECK(hide_coin->unguarded_array_get == false);
  CHECK(hide_guide->array_is_not_empty_guard == true);
  CHECK(show_guide->array_is_not_empty_guard == true);
  CHECK(std::string(hide_guide->widget_class) == "WB_MainGame_C");
  CHECK(std::string(show_guide->widget_class) == "WB_MainGame_C");

  CHECK(add_coin->widget_action == rec::BpWidgetAction::PopCoinUI);
  CHECK(hide_coin->widget_action == rec::BpWidgetAction::OutCoinUI);
  CHECK(hide_guide->widget_action == rec::BpWidgetAction::StartOut);
  CHECK(show_guide->widget_action == rec::BpWidgetAction::StartIn);
  CHECK(std::string(rec::bp_widget_action_name(
                        rec::BpWidgetAction::PopCoinUI)) == "Pop Coin UI");
  CHECK(std::string(rec::bp_widget_action_name(
                        rec::BpWidgetAction::OutCoinUI)) == "Out Coin UI");
  CHECK(std::string(rec::bp_widget_action_name(
                        rec::BpWidgetAction::StartIn)) == "StartIn");
  CHECK(std::string(rec::bp_widget_action_name(
                        rec::BpWidgetAction::StartOut)) == "StartOut");

  CHECK(add_coin->has_latent_delay);
  CHECK_EQ(add_coin->delay_seconds, 0.5f);
  CHECK_EQ(add_coin->delay_linkage, 26);
  CHECK_EQ(add_coin->delay_uid, 1224517412);
  CHECK(std::string(add_coin->delay_execution_function) ==
        "ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin");
  CHECK(std::string(add_coin->world_subsystem) == "BCS_MainGameSubsystem");
  CHECK(std::string(add_coin->game_instance_subsystem) ==
        "BCS_PlayerProgressSubsystem");
  CHECK(std::string(add_coin->reward_method) == "CalcVictoryCoinReward");
  CHECK(std::string(add_coin->add_coin_method) == "AddCoin");
  CHECK(hide_coin->has_latent_delay == false);
  CHECK(hide_guide->has_latent_delay == false);
  CHECK(show_guide->has_latent_delay == false);

  CHECK(std::string(hide_guide->select_glass_property) == "SelectGlassGuide");
  CHECK(std::string(show_guide->select_glass_property) == "SelectGlassGuide");

  // First/last dossier steps pin the decoded entry and return points.
  CHECK_EQ(add_coin->steps.front().pc, 182);
  CHECK_EQ(add_coin->steps.front().latent_resume, false);
  CHECK_EQ(add_coin->steps.back().pc, 25);
  CHECK_EQ(add_coin->steps.back().latent_resume, true);
  CHECK_EQ(hide_coin->steps.front().pc, 279);
  CHECK_EQ(hide_coin->steps.back().pc, 284);
  CHECK_EQ(hide_guide->steps.front().pc, 301);
  CHECK_EQ(hide_guide->steps.back().pc, 306);
  CHECK_EQ(show_guide->steps.front().pc, 301);
  CHECK_EQ(show_guide->steps.back().pc, 306);
  for (const rec::BpProgram& program : programs) {
    CHECK(program.steps.size() == 13 || program.steps.size() == 14 ||
          program.steps.size() == 15);
  }
}

TEST_CASE("event_recovered_core.bp_execution_add_coin_battle_win") {
  rec::BpExecutionContext context;
  context.main_game_widget_count = 1;
  context.world_subsystem_available = true;
  context.game_instance_subsystem_available = true;
  context.victory_coin_reward = 250;
  const rec::BpExecutionResult result =
      rec::execute_bp_program("BP_ChobiCommand_AddCoinBattleWin_C", context);
  CHECK(result.known_class);
  REQUIRE(result.program != nullptr);
  CHECK(result.execute_return);
  CHECK(!result.completes_synchronously);
  CHECK(result.parent_execute_called);
  CHECK(result.parent_finish_execute_called);
  CHECK(!result.array_is_not_empty_guarded);
  CHECK(result.array_get_unguarded);
  CHECK(!result.array_get_out_of_bounds);
  CHECK(result.widget_action_invoked);
  CHECK(result.widget_action == rec::BpWidgetAction::PopCoinUI);
  CHECK(result.latent_delay_scheduled);
  CHECK_EQ(result.delay_seconds, 0.5);
  CHECK_EQ(result.delay_linkage, 26);
  CHECK(result.latent_resume_ran);
  CHECK_EQ(result.latent_resume_pc, 26);
  CHECK(result.world_subsystem_resolved);
  CHECK(result.game_instance_subsystem_resolved);
  CHECK(result.reward_computed);
  CHECK_EQ(result.reward, int64_t(250));
  CHECK(result.add_coin_invoked);
  CHECK_EQ(result.coin_balance_delta, int64_t(250));

  // Synchronous path pc 182..401; latent resume pc 26..25.
  CHECK_EQ(result.executed_pcs.size(), std::size_t(8));
  CHECK_EQ(result.executed_pcs[0], 182);
  CHECK_EQ(result.executed_pcs[1], 192);
  CHECK_EQ(result.executed_pcs[2], 203);
  CHECK_EQ(result.executed_pcs[3], 255);
  CHECK_EQ(result.executed_pcs[4], 310);
  CHECK_EQ(result.executed_pcs[5], 346);
  CHECK_EQ(result.executed_pcs[6], 400);
  CHECK_EQ(result.executed_pcs[7], 401);
  CHECK_EQ(result.latent_pcs.size(), std::size_t(7));
  CHECK_EQ(result.latent_pcs[0], 26);
  CHECK_EQ(result.latent_pcs[1], 56);
  CHECK_EQ(result.latent_pcs[2], 106);
  CHECK_EQ(result.latent_pcs[3], 136);
  CHECK_EQ(result.latent_pcs[4], 177);
  CHECK_EQ(result.latent_pcs[5], 15);
  CHECK_EQ(result.latent_pcs[6], 25);

  REQUIRE(result.events.size() == 15);
  CHECK(result.events[0].kind == rec::BpEventKind::ParentExecute);
  CHECK_EQ(result.events[0].pc, 182);
  CHECK(result.events[1].kind == rec::BpEventKind::ResetFoundWidgets);
  CHECK_EQ(result.events[1].pc, 192);
  CHECK(result.events[2].kind == rec::BpEventKind::GetAllWidgetsOfClass);
  CHECK_EQ(result.events[2].pc, 203);
  CHECK(result.events[3].kind == rec::BpEventKind::ArrayGet);
  CHECK_EQ(result.events[3].pc, 255);
  CHECK(result.events[4].kind == rec::BpEventKind::WidgetAction);
  CHECK_EQ(result.events[4].pc, 310);
  CHECK(result.events[5].kind == rec::BpEventKind::DelayScheduled);
  CHECK_EQ(result.events[5].pc, 346);
  CHECK(result.events[5].detail.find("Linkage=SkipOffsetConst(26)") !=
        std::string::npos);
  CHECK(result.events[5].detail.find("Uid=1224517412") != std::string::npos);
  CHECK(result.events[6].kind == rec::BpEventKind::PopExecutionFlow);
  CHECK_EQ(result.events[6].pc, 400);
  CHECK(result.events[7].kind == rec::BpEventKind::Return);
  CHECK_EQ(result.events[7].pc, 401);
  CHECK(result.events[8].kind == rec::BpEventKind::GetWorldSubsystem);
  CHECK_EQ(result.events[8].pc, 26);
  CHECK(result.events[8].latent_resume);
  CHECK(result.events[9].kind == rec::BpEventKind::CalcVictoryCoinReward);
  CHECK_EQ(result.events[9].pc, 56);
  CHECK(result.events[10].kind ==
        rec::BpEventKind::GetGameInstanceSubsystem);
  CHECK_EQ(result.events[10].pc, 106);
  CHECK(result.events[11].kind == rec::BpEventKind::AddCoin);
  CHECK_EQ(result.events[11].pc, 136);
  CHECK(result.events[12].kind == rec::BpEventKind::Jump);
  CHECK_EQ(result.events[12].pc, 177);
  CHECK(result.events[13].kind == rec::BpEventKind::ParentFinishExecute);
  CHECK_EQ(result.events[13].pc, 15);
  CHECK(result.events[14].kind == rec::BpEventKind::PopExecutionFlow);
  CHECK_EQ(result.events[14].pc, 25);
  CHECK(std::string(rec::bp_event_kind_name(rec::BpEventKind::DelayScheduled)) ==
        "DelayScheduled");

  // No WB_MainGame_C widget: unguarded Array_Get(FoundWidgets, 0) is out of
  // bounds; host model skips the null Item local virtual call and still follows
  // the Delay latent path.
  rec::BpExecutionContext empty_context;
  empty_context.main_game_widget_count = 0;
  empty_context.victory_coin_reward = 80;
  const rec::BpExecutionResult empty_result = rec::execute_bp_program(
      "BP_ChobiCommand_AddCoinBattleWin_C", empty_context);
  CHECK(empty_result.known_class);
  CHECK(empty_result.execute_return);
  CHECK(empty_result.array_get_unguarded);
  CHECK(empty_result.array_get_out_of_bounds);
  CHECK(!empty_result.widget_action_invoked);
  CHECK(empty_result.latent_delay_scheduled);
  CHECK(empty_result.add_coin_invoked);
  CHECK_EQ(empty_result.coin_balance_delta, int64_t(80));
  REQUIRE(empty_result.events.size() == 15);
  CHECK(empty_result.events[3].kind == rec::BpEventKind::ArrayGetOutOfBounds);
  CHECK_EQ(empty_result.events[3].pc, 255);
  CHECK(empty_result.events[4].kind == rec::BpEventKind::WidgetActionSkipped);
  CHECK_EQ(empty_result.events[4].pc, 310);

  // Missing game-instance subsystem: reward still computed, AddCoin skipped.
  rec::BpExecutionContext missing_subsystem;
  missing_subsystem.main_game_widget_count = 1;
  missing_subsystem.world_subsystem_available = true;
  missing_subsystem.game_instance_subsystem_available = false;
  missing_subsystem.victory_coin_reward = 30;
  const rec::BpExecutionResult missing_result = rec::execute_bp_program(
      "BP_ChobiCommand_AddCoinBattleWin_C", missing_subsystem);
  CHECK(missing_result.world_subsystem_resolved);
  CHECK(missing_result.reward_computed);
  CHECK_EQ(missing_result.reward, int64_t(30));
  CHECK(!missing_result.game_instance_subsystem_resolved);
  CHECK(!missing_result.add_coin_invoked);
  CHECK_EQ(missing_result.coin_balance_delta, int64_t(0));
}

TEST_CASE("event_recovered_core.bp_execution_hide_coin_ui") {
  rec::BpExecutionContext context;
  context.main_game_widget_count = 2;
  const rec::BpExecutionResult result =
      rec::execute_bp_program("BP_ChobiCommand_HideCoinUI_C", context);
  CHECK(result.known_class);
  REQUIRE(result.program != nullptr);
  CHECK(result.execute_return);
  CHECK(result.completes_synchronously);
  CHECK(result.parent_execute_called);
  CHECK(result.parent_finish_execute_called);
  CHECK(result.array_is_not_empty_guarded);
  CHECK(result.array_is_not_empty);
  CHECK(!result.array_get_unguarded);
  CHECK(!result.array_get_out_of_bounds);
  CHECK(result.widget_action_invoked);
  CHECK(result.widget_action == rec::BpWidgetAction::OutCoinUI);

  // Raw Kismet trace: pc 279 Jump(264), 264 Execute, 274 Jump(25), 25..139,
  // 153 Array_Get, 208 Out Coin UI, 244 Jump(10), 10 FinishExecute, 20
  // Jump(284) [merged out of p09 CFG table], 284 Return.
  const std::vector<int> expected_non_empty = {279, 264, 274, 25,  36,
                                               88,  139, 153, 208, 244,
                                               10,  20,  284};
  CHECK(result.executed_pcs == expected_non_empty);
  CHECK(result.latent_pcs.empty());
  CHECK(result.latent_resume_ran == false);
  REQUIRE(result.events.size() == expected_non_empty.size());
  CHECK(result.events.back().kind == rec::BpEventKind::Return);
  CHECK_EQ(result.events.back().pc, 284);
  // pc 20 is the fallthrough Jump(284) after pc 10.
  CHECK(result.events[11].kind == rec::BpEventKind::Jump);
  CHECK_EQ(result.events[11].pc, 20);

  rec::BpExecutionContext empty_context;
  empty_context.main_game_widget_count = 0;
  const rec::BpExecutionResult empty_result =
      rec::execute_bp_program("BP_ChobiCommand_HideCoinUI_C", empty_context);
  CHECK(empty_result.execute_return);
  CHECK(empty_result.completes_synchronously);
  CHECK(empty_result.array_is_not_empty_guarded);
  CHECK(!empty_result.array_is_not_empty);
  CHECK(!empty_result.widget_action_invoked);
  CHECK(empty_result.parent_execute_called);
  CHECK(empty_result.parent_finish_execute_called);
  const std::vector<int> expected_empty = {279, 264, 274, 25,  36,
                                           88,  139, 249, 259, 284};
  CHECK(empty_result.executed_pcs == expected_empty);
  REQUIRE(empty_result.events.size() == expected_empty.size());
  CHECK(empty_result.events[7].kind ==
        rec::BpEventKind::ParentFinishExecute);
  CHECK_EQ(empty_result.events[7].pc, 249);
  CHECK(empty_result.events[8].kind == rec::BpEventKind::Jump);
  CHECK_EQ(empty_result.events[8].pc, 259);
  CHECK(empty_result.events[9].kind == rec::BpEventKind::Return);
  CHECK_EQ(empty_result.events[9].pc, 284);
}

TEST_CASE("event_recovered_core.bp_execution_select_glass_guide") {
  const std::vector<int> expected_non_empty = {301, 286, 296, 25,  36,
                                               88,  139, 153, 208, 266,
                                               10,  20,  306};
  const std::vector<int> expected_empty = {301, 286, 296, 25,  36,
                                           88,  139, 271, 281, 306};

  rec::BpExecutionContext context;
  context.main_game_widget_count = 1;
  context.select_glass_guide_valid = true;

  for (const char* class_name :
       {"BP_ChobiCommand_HideSelectGlassGuide_C",
        "BP_ChobiCommand_ShowSelectGlassGuide_C"}) {
    const bool show =
        std::string_view(class_name) ==
        "BP_ChobiCommand_ShowSelectGlassGuide_C";
    const rec::BpExecutionResult result =
        rec::execute_bp_program(class_name, context);
    CHECK(result.known_class);
    CHECK(result.execute_return);
    CHECK(result.completes_synchronously);
    CHECK(result.parent_execute_called);
    CHECK(result.parent_finish_execute_called);
    CHECK(result.array_is_not_empty_guarded);
    CHECK(result.array_is_not_empty);
    CHECK(result.select_glass_property_read);
    CHECK(result.select_glass_property_valid);
    CHECK(result.widget_action_invoked);
    CHECK(result.widget_action ==
          (show ? rec::BpWidgetAction::StartIn : rec::BpWidgetAction::StartOut));
    CHECK(result.executed_pcs == expected_non_empty);
    REQUIRE(result.events.size() == expected_non_empty.size());
    CHECK(result.events[8].kind == rec::BpEventKind::WidgetAction);
    CHECK_EQ(result.events[8].pc, 208);
    CHECK(result.events[8].detail.find(show ? "StartIn" : "StartOut") !=
          std::string::npos);
    CHECK(result.events[10].kind == rec::BpEventKind::ParentFinishExecute);
    CHECK_EQ(result.events[10].pc, 10);
    CHECK(result.events[11].kind == rec::BpEventKind::Jump);
    CHECK_EQ(result.events[11].pc, 20);
    CHECK(result.events[12].kind == rec::BpEventKind::Return);
    CHECK_EQ(result.events[12].pc, 306);

    // Empty widget array jumps to FinishExecute at 271 then Jump(306) at 281.
    rec::BpExecutionContext empty_context;
    empty_context.main_game_widget_count = 0;
    const rec::BpExecutionResult empty_result =
        rec::execute_bp_program(class_name, empty_context);
    CHECK(empty_result.execute_return);
    CHECK(empty_result.completes_synchronously);
    CHECK(empty_result.array_is_not_empty_guarded);
    CHECK(!empty_result.array_is_not_empty);
    CHECK(!empty_result.widget_action_invoked);
    CHECK(!empty_result.select_glass_property_read);
    CHECK(empty_result.parent_finish_execute_called);
    CHECK(empty_result.executed_pcs == expected_empty);
    REQUIRE(empty_result.events.size() == expected_empty.size());
    CHECK(empty_result.events[7].kind ==
          rec::BpEventKind::ParentFinishExecute);
    CHECK_EQ(empty_result.events[7].pc, 271);
    CHECK(empty_result.events[8].kind == rec::BpEventKind::Jump);
    CHECK_EQ(empty_result.events[8].pc, 281);
    CHECK(empty_result.events[9].kind == rec::BpEventKind::Return);
    CHECK_EQ(empty_result.events[9].pc, 306);

    // Null SelectGlassGuide object property: property read is attempted but
    // StartIn/StartOut is not invoked; FinishExecute still runs.
    rec::BpExecutionContext null_property = context;
    null_property.select_glass_guide_valid = false;
    const rec::BpExecutionResult null_result =
        rec::execute_bp_program(class_name, null_property);
    CHECK(null_result.select_glass_property_read);
    CHECK(!null_result.select_glass_property_valid);
    CHECK(!null_result.widget_action_invoked);
    CHECK(null_result.parent_finish_execute_called);
    REQUIRE(null_result.events.size() == expected_non_empty.size());
    CHECK(null_result.events[8].kind ==
          rec::BpEventKind::WidgetActionSkipped);
  }

  const rec::BpExecutionResult unknown =
      rec::execute_bp_program("BP_ChobiCommand_ShowLetterBox_C", context);
  CHECK(!unknown.known_class);
  CHECK(!unknown.execute_return);
  CHECK(unknown.program == nullptr);
  CHECK(unknown.events.empty());
  CHECK(unknown.executed_pcs.empty());
}

TEST_CASE("event_recovered_core.run_script_success_and_copy") {
  story::Script target = make_run_script_target(
      "/Game/Test/Event/Target", {3, 4, 6}, 7);
  story::ScriptLibrary library;
  REQUIRE(library.add_script(std::move(target)));

  // Also present to prove exact lookup ignores the ScriptLibrary basename alias.
  story::Script sibling = make_run_script_target(
      "/Game/Test/Event/TargetSibling", {1}, 2);
  REQUIRE(library.add_script(std::move(sibling)));

  CHECK(rec::find_script_exact(library, "/Game/Test/Event/Target") != nullptr);
  CHECK(rec::find_script_exact(library, "/Game/Test/Event/Target.Target") !=
        nullptr);
  CHECK(rec::find_script_exact(library, "Target") == nullptr);
  CHECK(rec::find_script_exact(library, "TargetSibling") == nullptr);

  const story::Export command = run_script_command(
      10, "/Game/Test/Event/Target.Target");
  CHECK_EQ(rec::run_script_raw_target_path(command),
           std::string("/Game/Test/Event/Target.Target"));
  CHECK_EQ(rec::run_script_asset_path("/Game/Test/Event/Target.Target"),
           std::string("/Game/Test/Event/Target"));
  CHECK_EQ(rec::run_script_asset_path("/Game/Test/Event/Target"),
           std::string("/Game/Test/Event/Target"));
  CHECK_EQ(rec::run_script_export_name("/Game/Test/Event/Target.Target"),
           std::string("Target"));
  CHECK_EQ(rec::run_script_export_name("/Game/Test/Event/Target"),
           std::string("Target"));

  const rec::RunScriptState state = rec::run_script_state({});
  const rec::RunScriptDecision decision =
      rec::evaluate_run_script(command, library, state);
  CHECK(decision.status == rec::RunScriptStatus::Resolved);
  CHECK(decision.execute_return);
  CHECK(decision.frame_pushed);
  CHECK_EQ(decision.frame_property, std::string("SubCommands"));
  CHECK(decision.context_bound);
  CHECK(decision.sub_commands_copied);
  CHECK(!decision.parent_continues_immediately);
  CHECK(!decision.aliased_to_sibling);
  CHECK(decision.diagnostic.empty());
  CHECK(std::string(decision.diagnostic_va) == "");
  CHECK_EQ(decision.target_asset_path, std::string("/Game/Test/Event/Target"));
  CHECK_EQ(decision.target_export_name, std::string("Target"));
  CHECK(decision.sub_commands == std::vector<int>({3, 4, 6}));
  CHECK_EQ(decision.asset_version, 7);
  CHECK_EQ(decision.asset_timestamp, 0);
  CHECK_EQ(decision.nested_depth, std::size_t(0));
  CHECK_EQ(decision.nested_depth_limit, rec::kRunScriptNestedDepthLimit);

  const story::Script* target_script =
      library.find("/Game/Test/Event/Target");
  REQUIRE(target_script != nullptr);
  CHECK(rec::script_root_commands(*target_script) ==
        std::vector<int>({3, 4, 6}));

  // With a call chain, nested depth counts non-root entries and success is
  // unaffected when limit is larger.
  const rec::RunScriptDecision nested_decision = rec::evaluate_run_script(
      command, library,
      rec::run_script_state({"/Game/Test/Event/Source",
                             "/Game/Test/Event/Caller"},
                            3));
  CHECK(nested_decision.status == rec::RunScriptStatus::Resolved);
  CHECK(nested_decision.frame_pushed);
  CHECK_EQ(nested_decision.nested_depth, std::size_t(1));
  CHECK_EQ(nested_decision.nested_depth_limit, std::size_t(3));

  // A custom resolver returning Compiled with its own commands/version is
  // copied verbatim.
  rec::RunScriptResolver resolver =
      [](std::string_view raw_path, std::string_view asset_path) {
        rec::RunScriptTarget result;
        result.lookup = rec::RunScriptLookup::Compiled;
        result.asset_path = std::string(asset_path);
        result.export_name = rec::run_script_export_name(raw_path);
        result.commands = {9, 8};
        result.asset_version = 11;
        result.asset_timestamp = 22;
        return result;
      };
  const rec::RunScriptDecision custom =
      rec::evaluate_run_script(command, state, resolver);
  CHECK(custom.status == rec::RunScriptStatus::Resolved);
  CHECK(custom.frame_pushed);
  CHECK(custom.sub_commands == std::vector<int>({9, 8}));
  CHECK_EQ(custom.asset_version, 11);
  CHECK_EQ(custom.asset_timestamp, 22);
}

TEST_CASE("event_recovered_core.run_script_missing_and_not_compiled") {
  story::ScriptLibrary library;
  REQUIRE(library.add_script(make_run_script_target(
      "/Game/Test/Event/CS_EVENT_060_01", {1}, 1)));

  const story::Export missing = run_script_command(
      44,
      "/Game/Test/Event/CS_EVENT_060_00.CS_EVENT_060_00");
  const rec::RunScriptDecision unresolved = rec::evaluate_run_script(
      missing, library, rec::run_script_state({}));
  CHECK(unresolved.status == rec::RunScriptStatus::AssetUnresolved);
  CHECK(!unresolved.execute_return);
  CHECK(!unresolved.frame_pushed);
  CHECK(unresolved.frame_property.empty());
  CHECK(!unresolved.context_bound);
  CHECK(!unresolved.sub_commands_copied);
  CHECK(unresolved.parent_continues_immediately);
  CHECK(!unresolved.aliased_to_sibling);
  CHECK(unresolved.sub_commands.empty());
  CHECK_EQ(unresolved.raw_target_path,
           std::string("/Game/Test/Event/CS_EVENT_060_00.CS_EVENT_060_00"));
  CHECK_EQ(unresolved.target_asset_path,
           std::string("/Game/Test/Event/CS_EVENT_060_00"));
  CHECK_EQ(unresolved.target_export_name, std::string("CS_EVENT_060_00"));
  CHECK_EQ(unresolved.diagnostic,
           std::string("the script asset could not be resolved"));
  CHECK_EQ(std::string(unresolved.diagnostic_va),
           std::string("0x14756c310"));
  CHECK_EQ(std::string(rec::kRunScriptVaAssetUnresolved),
           std::string("0x14756c310"));
  CHECK_EQ(std::string(rec::run_script_status_name(
                           rec::RunScriptStatus::AssetUnresolved)),
           std::string("AssetUnresolved"));

  // An empty/missing Script instanced struct is also unresolved.
  const story::Export empty_script =
      make_export(1, "CBS_Command_RunScript");
  const rec::RunScriptDecision empty_decision = rec::evaluate_run_script(
      empty_script, library, rec::run_script_state({}));
  CHECK(empty_decision.status == rec::RunScriptStatus::AssetUnresolved);
  CHECK(!empty_decision.execute_return);
  CHECK(!empty_decision.frame_pushed);
  CHECK(empty_decision.parent_continues_immediately);
  CHECK_EQ(empty_decision.diagnostic,
           std::string("the script asset could not be resolved"));
  CHECK_EQ(std::string(empty_decision.diagnostic_va),
           std::string("0x14756c310"));

  // Resolver explicitly reporting NotFound also yields the unresolved path.
  rec::RunScriptResolver not_found =
      [](std::string_view, std::string_view asset_path) {
        rec::RunScriptTarget result;
        result.lookup = rec::RunScriptLookup::NotFound;
        result.asset_path = std::string(asset_path);
        return result;
      };
  const story::Export target = run_script_command(
      3, "/Game/Test/Event/Target.Target");
  const rec::RunScriptDecision nf =
      rec::evaluate_run_script(target, rec::run_script_state({}), not_found);
  CHECK(nf.status == rec::RunScriptStatus::AssetUnresolved);
  CHECK_EQ(nf.diagnostic,
           std::string("the script asset could not be resolved"));

  // Asset resolves but is not compiled: exact prefix + raw target, VA
  // 0x14756c360, returns 0, pushes no frame, parent continues.
  rec::RunScriptResolver not_compiled =
      [](std::string_view, std::string_view asset_path) {
        rec::RunScriptTarget result;
        result.lookup = rec::RunScriptLookup::NotCompiled;
        result.asset_path = std::string(asset_path);
        return result;
      };
  const rec::RunScriptDecision nc = rec::evaluate_run_script(
      target, rec::run_script_state({}), not_compiled);
  CHECK(nc.status == rec::RunScriptStatus::NotCompiled);
  CHECK(!nc.execute_return);
  CHECK(!nc.frame_pushed);
  CHECK(nc.frame_property.empty());
  CHECK(!nc.context_bound);
  CHECK(!nc.sub_commands_copied);
  CHECK(nc.parent_continues_immediately);
  CHECK(nc.sub_commands.empty());
  CHECK_EQ(nc.diagnostic,
           std::string("the target script is not compiled: "
                       "/Game/Test/Event/Target.Target"));
  CHECK_EQ(std::string(nc.diagnostic_va), std::string("0x14756c360"));
  CHECK_EQ(std::string(rec::kRunScriptVaNotCompiled),
           std::string("0x14756c360"));
}

TEST_CASE("event_recovered_core.run_script_recursion_and_depth_limit") {
  story::ScriptLibrary library;
  REQUIRE(library.add_script(
      make_run_script_target("/Game/Test/Event/Root", {1}, 1)));
  REQUIRE(library.add_script(
      make_run_script_target("/Game/Test/Event/Caller", {1}, 1)));
  REQUIRE(library.add_script(
      make_run_script_target("/Game/Test/Event/Deep", {1}, 1)));
  REQUIRE(library.add_script(
      make_run_script_target("/Game/Test/Event/Fresh", {1}, 1)));

  const story::Export to_root = run_script_command(
      1, "/Game/Test/Event/Root.Root");
  const story::Export to_caller = run_script_command(
      2, "/Game/Test/Event/Caller.Caller");
  const story::Export to_fresh = run_script_command(
      3, "/Game/Test/Event/Fresh.Fresh");

  const rec::RunScriptState chain =
      rec::run_script_state({"/Game/Test/Event/Root",
                             "/Game/Test/Event/Caller",
                             "/Game/Test/Event/Deep"},
                            8);

  // Target == chain[0] -> "the target script is the one that started this run".
  const rec::RunScriptDecision origin =
      rec::evaluate_run_script(to_root, library, chain);
  CHECK(origin.status == rec::RunScriptStatus::RecursiveOrigin);
  CHECK(!origin.execute_return);
  CHECK(!origin.frame_pushed);
  CHECK(!origin.sub_commands_copied);
  CHECK(origin.parent_continues_immediately);
  CHECK_EQ(origin.diagnostic,
           std::string("the target script is the one that started this run"));
  CHECK_EQ(std::string(origin.diagnostic_va), std::string("0x14756c430"));
  CHECK_EQ(std::string(rec::kRunScriptVaRecursiveOrigin),
           std::string("0x14756c430"));
  CHECK_EQ(origin.nested_depth, std::size_t(2));

  // Target == chain[1..] -> "already running further up the call chain".
  const rec::RunScriptDecision caller =
      rec::evaluate_run_script(to_caller, library, chain);
  CHECK(caller.status == rec::RunScriptStatus::RecursiveCaller);
  CHECK(!caller.execute_return);
  CHECK(!caller.frame_pushed);
  CHECK(caller.parent_continues_immediately);
  CHECK_EQ(
      caller.diagnostic,
      std::string("the target script is already running further up the call chain"));
  CHECK_EQ(std::string(caller.diagnostic_va), std::string("0x14756c3b0"));
  CHECK_EQ(std::string(rec::kRunScriptVaRecursiveCaller),
           std::string("0x14756c3b0"));

  // Normalization applies to chain comparison (`A.A` matches `A`).
  const rec::RunScriptDecision origin_variant = rec::evaluate_run_script(
      run_script_command(4, "/Game/Test/Event/Root.Root"), library,
      rec::run_script_state({"/Game/Test/Event/Root.Root",
                             "/Game/Test/Event/Caller"}));
  CHECK(origin_variant.status == rec::RunScriptStatus::RecursiveOrigin);
  CHECK_EQ(std::string(rec::run_script_status_name(
                           rec::RunScriptStatus::RecursiveOrigin)),
           std::string("RecursiveOrigin"));

  // Depth limit counts non-root active chain entries: {Root,Caller} => 1.
  const rec::RunScriptState one_deep =
      rec::run_script_state({"/Game/Test/Event/Root",
                             "/Game/Test/Event/Caller"},
                            1);
  const rec::RunScriptDecision over_limit =
      rec::evaluate_run_script(to_fresh, library, one_deep);
  CHECK(over_limit.status == rec::RunScriptStatus::NestedDepthLimit);
  CHECK(!over_limit.execute_return);
  CHECK(!over_limit.frame_pushed);
  CHECK(!over_limit.sub_commands_copied);
  CHECK(over_limit.parent_continues_immediately);
  CHECK_EQ(over_limit.diagnostic,
           std::string("the nested script depth limit of 1 was reached"));
  CHECK_EQ(std::string(over_limit.diagnostic_va),
           std::string("0x14756c4a0"));
  CHECK_EQ(std::string(rec::kRunScriptVaDepthLimit),
           std::string("0x14756c4a0"));
  CHECK_EQ(over_limit.nested_depth, std::size_t(1));
  CHECK_EQ(over_limit.nested_depth_limit, std::size_t(1));

  // Same chain with limit 2 resolves the fresh script.
  const rec::RunScriptDecision under_limit = rec::evaluate_run_script(
      to_fresh, library,
      rec::run_script_state({"/Game/Test/Event/Root",
                             "/Game/Test/Event/Caller"},
                            2));
  CHECK(under_limit.status == rec::RunScriptStatus::Resolved);
  CHECK(under_limit.frame_pushed);
  CHECK_EQ(under_limit.nested_depth, std::size_t(1));

  // Limit 0 rejects even a root-only chain (nested_depth 0 >= 0).
  const rec::RunScriptDecision zero_limit = rec::evaluate_run_script(
      to_fresh, library,
      rec::run_script_state({"/Game/Test/Event/Root"}, 0));
  CHECK(zero_limit.status == rec::RunScriptStatus::NestedDepthLimit);
  CHECK_EQ(zero_limit.nested_depth, std::size_t(0));
  CHECK_EQ(zero_limit.diagnostic,
           std::string("the nested script depth limit of 0 was reached"));

  // Recursion checks run before the depth limit: at the limit, recursive
  // targets still produce the recursion diagnostics, not NestedDepthLimit.
  const rec::RunScriptDecision recursive_at_limit_root =
      rec::evaluate_run_script(to_root, library, one_deep);
  CHECK(recursive_at_limit_root.status ==
        rec::RunScriptStatus::RecursiveOrigin);
  const rec::RunScriptDecision recursive_at_limit_caller =
      rec::evaluate_run_script(to_caller, library, one_deep);
  CHECK(recursive_at_limit_caller.status ==
        rec::RunScriptStatus::RecursiveCaller);

  // Unresolved assets win over recursion/depth checks (resolve comes first).
  const story::Export missing = run_script_command(
      5, "/Game/Test/Event/Missing.Missing");
  const rec::RunScriptDecision unresolved =
      rec::evaluate_run_script(missing, library, one_deep);
  CHECK(unresolved.status == rec::RunScriptStatus::AssetUnresolved);
  CHECK_EQ(std::string(rec::run_script_status_name(
                           rec::RunScriptStatus::NestedDepthLimit)),
           std::string("NestedDepthLimit"));
}

TEST_CASE("event_recovered_core.jump_execute_and_relocation") {
  // Synthetic script mirroring the 126-asset invariant root Commands ==
  // execution_order: root commands 1,2,3; nested Jump export 4 is not in root.
  std::vector<story::Export> exports;
  exports.push_back(make_export(
      0, "CBS_EventScript", props({{"Commands", ref_list({1, 2, 3})}})));
  exports.push_back(make_export(1, "CBS_Command_Wait",
                                props({{"Seconds", Json(1.0)}})));
  exports.push_back(make_export(2, "CBS_Command_Wait",
                                props({{"Seconds", Json(2.0)}})));
  exports.push_back(make_export(3, "CBS_Command_Wait",
                                props({{"Seconds", Json(3.0)}})));
  exports.push_back(jump_command(4, "ToThird", {jump_target_entry(2)}, true));
  const story::Script script = make_script(
      "/Game/Test/JumpScript", std::move(exports), {1, 2, 3}, 0);

  const story::Export* jump = script.find_export(4);
  REQUIRE(jump != nullptr);
  const rec::JumpData parsed = rec::parse_jump(*jump);
  CHECK_EQ(parsed.label, std::string("ToThird"));
  CHECK_EQ(parsed.target_path.size(), std::size_t(1));
  CHECK_EQ(parsed.target_path[0].section, std::string("None"));
  CHECK_EQ(parsed.target_path[0].index, 2);
  CHECK(parsed.backward);

  const rec::JumpExecuteResult executed = rec::execute_jump(*jump, true);
  CHECK(!executed.execute_return);
  CHECK(executed.ctx_present);
  CHECK(executed.registered);
  CHECK_EQ(executed.jump.label, std::string("ToThird"));
  const rec::JumpExecuteResult no_ctx = rec::execute_jump(*jump, false);
  CHECK(!no_ctx.execute_return);
  CHECK(!no_ctx.ctx_present);
  CHECK(!no_ctx.registered);

  const rec::JumpResolution resolved = rec::resolve_jump(*jump, script, true);
  CHECK(!resolved.execute_return);
  CHECK(resolved.registered);
  CHECK(resolved.resolved);
  CHECK_EQ(resolved.target_execution_index, 2);
  CHECK_EQ(resolved.target_export_index, 3);
  CHECK_EQ(resolved.root_cursor, 2);
  CHECK(resolved.target_in_root_commands);
  CHECK(resolved.backward);
  CHECK(resolved.relocates_root_frame);
  CHECK(resolved.root_commands == std::vector<int>({1, 2, 3}));

  // Without a context the jump cannot register, so post_exec cannot relocate.
  const rec::JumpResolution no_ctx_resolved =
      rec::resolve_jump(*jump, script, false);
  CHECK(!no_ctx_resolved.execute_return);
  CHECK(!no_ctx_resolved.registered);
  CHECK(!no_ctx_resolved.resolved);
  CHECK(!no_ctx_resolved.relocates_root_frame);
  CHECK_EQ(no_ctx_resolved.root_cursor, -1);

  // Empty TargetPath (ctor default) does not resolve.
  const story::Export empty_jump =
      make_export(9, "CBS_Command_Jump");
  const rec::JumpData defaults = rec::parse_jump(empty_jump);
  CHECK(defaults.label.empty());
  CHECK(defaults.target_path.empty());
  CHECK(!defaults.backward);
  const rec::JumpResolution empty_resolution =
      rec::resolve_jump(empty_jump, script, true);
  CHECK(!empty_resolution.execute_return);
  CHECK(empty_resolution.registered);
  CHECK(!empty_resolution.resolved);

  // Invalid target indexes (-1, size) and target missing from root Commands.
  const story::Export negative_jump =
      jump_command(10, "Neg", {jump_target_entry(-1)}, false);
  CHECK(!rec::resolve_jump(negative_jump, script, true).resolved);
  const story::Export high_jump =
      jump_command(11, "High", {jump_target_entry(3)}, false);
  CHECK(!rec::resolve_jump(high_jump, script, true).resolved);

  std::vector<story::Export> nested_exports;
  nested_exports.push_back(make_export(
      0, "CBS_EventScript", props({{"Commands", ref_list({1})}})));
  nested_exports.push_back(make_export(1, "CBS_Command_Wait"));
  nested_exports.push_back(make_export(2, "CBS_Command_Wait"));
  nested_exports.push_back(
      jump_command(3, "NotRoot", {jump_target_entry(1)}, false));
  const story::Script nested_script = make_script(
      "/Game/Test/JumpNotRoot", std::move(nested_exports), {1, 2}, 0);
  const story::Export* not_root = nested_script.find_export(3);
  REQUIRE(not_root != nullptr);
  // execution_order[1] == export 2, which is not in root Commands [1].
  const rec::JumpResolution not_root_resolution =
      rec::resolve_jump(*not_root, nested_script, true);
  CHECK(not_root_resolution.registered);
  CHECK_EQ(not_root_resolution.target_execution_index, 1);
  CHECK_EQ(not_root_resolution.target_export_index, 2);
  CHECK(!not_root_resolution.target_in_root_commands);
  CHECK(!not_root_resolution.resolved);
  CHECK_EQ(not_root_resolution.root_cursor, -1);
}

TEST_CASE("event_recovered_core.random_weighted_selection") {
  // Roll formula: (rand & 0x7fff) * 3.0518509447574615e-05 clamped [0,1].
  CHECK_EQ(rec::random_roll_from_rand15(0), 0.0);
  CHECK_EQ(rec::random_roll_from_rand15(1), rec::kRandomRollScale);
  CHECK_EQ(rec::random_roll_from_rand15(0x7fff),
           32767.0 * rec::kRandomRollScale);
  CHECK_EQ(rec::random_roll_from_rand15(0x8000), 0.0);
  CHECK_EQ(rec::random_roll_from_rand15(0xffff),
           32767.0 * rec::kRandomRollScale);
  CHECK(rec::random_roll_from_rand15(0x7fff) < 1.0);
  CHECK(rec::random_roll_from_rand15(0x7fff) > 0.99999999);
  CHECK_EQ(rec::kRandomRollMask, uint32_t(0x7fff));
  CHECK_EQ(rec::kWeightCtorDefault, 1.0f);

  // Weight property accessors: omitted -> 1.0f ctor default; explicit values
  // sanitize non-positive/non-finite to 0 for selection.
  const story::Export omitted_weight = make_export(8, "CBS_Command_Weight");
  CHECK_EQ(rec::command_weight_property(omitted_weight), 1.0f);
  CHECK_EQ(rec::candidate_weight(omitted_weight, true), 1.0f);
  CHECK_EQ(rec::candidate_weight(omitted_weight, false), 0.0f);
  const story::Export explicit_weight = make_export(
      9, "CBS_Command_Weight", props({{"Weight", Json(2.5)}}));
  CHECK_EQ(rec::command_weight_property(explicit_weight), 2.5f);
  CHECK_EQ(rec::candidate_weight(explicit_weight, true), 2.5f);
  const story::Export zero_weight = make_export(
      10, "CBS_Command_Weight", props({{"Weight", Json(0.0)}}));
  CHECK_EQ(rec::candidate_weight(zero_weight, true), 0.0f);
  const story::Export negative_weight = make_export(
      11, "CBS_Command_Weight", props({{"Weight", Json(-3.0)}}));
  CHECK_EQ(rec::candidate_weight(negative_weight, true), 0.0f);
  const story::Export nan_weight = make_export(
      12, "CBS_Command_Weight",
      props({{"Weight", Json(std::numeric_limits<double>::quiet_NaN())}}));
  CHECK_EQ(rec::candidate_weight(nan_weight, true), 0.0f);
  const story::Export inf_weight = make_export(
      13, "CBS_Command_Weight",
      props({{"Weight", Json(std::numeric_limits<double>::infinity())}}));
  CHECK_EQ(rec::candidate_weight(inf_weight, true), 0.0f);
  const story::Export non_numeric_weight = make_export(
      14, "CBS_Command_Weight", props({{"Weight", Json("heavy")}}));
  CHECK_EQ(rec::candidate_weight(non_numeric_weight, true), 0.0f);

  // Synthetic Random with weights 1.0, 3.0, 0.0 and missing Weight (1.0).
  std::vector<story::Export> exports;
  exports.push_back(make_export(
      0, "CBS_Command_Random",
      props({{"Candidates", ref_list({1, 2, 3, 4})}})));
  exports.push_back(make_export(
      1, "CBS_Command_Weight",
      props({{"Weight", Json(1.0)}, {"Commands", ref_list({10})}})));
  exports.push_back(make_export(
      2, "CBS_Command_Weight",
      props({{"Weight", Json(3.0)}, {"Commands", ref_list({11})}})));
  exports.push_back(make_export(
      3, "CBS_Command_Weight",
      props({{"Weight", Json(0.0)}, {"Commands", ref_list({12})}})));
  exports.push_back(make_export(
      4, "CBS_Command_Weight",
      props({{"Commands", ref_list({13})}})));
  for (int i = 10; i <= 13; ++i) {
    exports.push_back(make_export(i, "CBS_Command_Wait"));
  }
  const story::Script script =
      make_script("/Game/Test/Random", std::move(exports), {}, 0);
  const story::Export* random = script.find_export(0);
  REQUIRE(random != nullptr);

  // rand15 = 0 -> roll 0 -> first positive candidate (ordinal 0, export 1).
  const rec::RandomSelection first =
      rec::execute_random(*random, script, 0);
  CHECK(first.execute_return);
  CHECK(first.selected);
  CHECK(first.frame_pushed);
  CHECK_EQ(first.frame_key, std::string("SelectedCandidate"));
  CHECK_EQ(first.selected_ordinal, 0);
  CHECK_EQ(first.selected_export_index, 1);
  CHECK_EQ(first.selected_weight, 1.0);
  CHECK_EQ(first.total_weight, 5.0);
  CHECK_EQ(first.rand15, uint32_t(0));
  CHECK_EQ(first.roll, 0.0);
  CHECK(!first.roll_clamped);
  CHECK(first.selected_candidate_array == std::vector<int>({1}));
  CHECK(first.frame_commands == std::vector<int>({1}));
  CHECK(first.selected_weight_commands == std::vector<int>({10}));
  CHECK_EQ(first.candidates.size(), std::size_t(4));
  CHECK(first.candidates[2].present);
  CHECK_EQ(first.candidates[2].weight, 0.0);
  CHECK(first.candidates[3].present);
  CHECK_EQ(first.candidates[3].raw_weight, 1.0f);
  CHECK_EQ(first.candidates[3].weight, 1.0);

  // rand15 = 32767 -> roll ~0.999999999 * total 5 = 4.999999995; cumulative
  // 1, 4, 4, 5 -> picks ordinal 3 (missing Weight -> ctor default 1.0).
  const rec::RandomSelection last =
      rec::execute_random(*random, script, 0x7fff);
  CHECK(last.execute_return);
  CHECK(last.selected);
  CHECK(last.frame_pushed);
  CHECK_EQ(last.selected_ordinal, 3);
  CHECK_EQ(last.selected_export_index, 4);
  CHECK_EQ(last.selected_weight, 1.0);
  CHECK_EQ(last.rand15, uint32_t(0x7fff));
  CHECK(last.selected_candidate_array == std::vector<int>({4}));
  CHECK(last.frame_commands == std::vector<int>({4}));
  CHECK(last.selected_weight_commands == std::vector<int>({13}));
  // High bits are masked off: 0xffff behaves like 0x7fff.
  const rec::RandomSelection masked =
      rec::execute_random(*random, script, 0xffff);
  CHECK_EQ(masked.selected_ordinal, 3);
  CHECK_EQ(masked.rand15, uint32_t(0x7fff));

  // Boundary between first weight 1.0 and 3.0: target = roll * 5.
  // roll(16383)*5 = 2.4999 -> ordinal 1; roll(16384)*5 = 2.5001 -> ordinal 1.
  // Use weights 1,1 for the exact strict-< boundary:
  //   scale = 32769 / 2^30 exactly; rand15=16384 -> roll = 32769 / 2^16.
  //   w0 = 1 + 1/32768 (exact float32), w1 = 1 - 1/32768 (exact float32),
  //   total = 2.0 exactly, roll*total = 1 + 1/32768 == w0 exactly.
  //   Native condition is roll*total < cumulative (strict), so equality falls
  //   through to w1 (ordinal 1).
  std::vector<story::Export> boundary_exports;
  boundary_exports.push_back(make_export(
      0, "CBS_Command_Random", props({{"Candidates", ref_list({1, 2})}})));
  boundary_exports.push_back(make_export(
      1, "CBS_Command_Weight",
      props({{"Weight", Json(1.000030517578125)}})));
  boundary_exports.push_back(make_export(
      2, "CBS_Command_Weight",
      props({{"Weight", Json(0.999969482421875)}})));
  const story::Script boundary_script = make_script(
      "/Game/Test/RandomBoundary", std::move(boundary_exports), {}, 0);
  const story::Export* boundary_random = boundary_script.find_export(0);
  REQUIRE(boundary_random != nullptr);
  const rec::RandomSelection boundary =
      rec::execute_random(*boundary_random, boundary_script, 16384);
  CHECK_EQ(boundary.total_weight, 2.0);
  CHECK_EQ(boundary.roll * boundary.total_weight, 1.000030517578125);
  CHECK_EQ(boundary.selected_ordinal, 1);
  CHECK_EQ(boundary.selected_export_index, 2);
  // One rand step lower (16383) stays strictly below w0 -> ordinal 0.
  const rec::RandomSelection below_boundary =
      rec::execute_random(*boundary_random, boundary_script, 16383);
  CHECK_EQ(below_boundary.selected_ordinal, 0);
  CHECK_EQ(below_boundary.selected_export_index, 1);

  // No positive finite weights: returns 0 (xor bl,bl), pushes no frame, and
  // leaves SelectedCandidate untouched (empty in this model).
  std::vector<story::Export> zero_exports;
  zero_exports.push_back(make_export(
      0, "CBS_Command_Random", props({{"Candidates", ref_list({1, 2, 3, 4})}})));
  zero_exports.push_back(make_export(
      1, "CBS_Command_Weight", props({{"Weight", Json(0.0)}})));
  zero_exports.push_back(make_export(
      2, "CBS_Command_Weight", props({{"Weight", Json(-1.0)}})));
  zero_exports.push_back(make_export(
      3, "CBS_Command_Weight",
      props({{"Weight", Json(std::numeric_limits<double>::quiet_NaN())}})));
  zero_exports.push_back(make_export(
      4, "CBS_Command_Weight",
      props({{"Weight", Json(std::numeric_limits<double>::infinity())}})));
  const story::Script zero_script =
      make_script("/Game/Test/RandomZero", std::move(zero_exports), {}, 0);
  const story::Export* zero_random = zero_script.find_export(0);
  REQUIRE(zero_random != nullptr);
  const rec::RandomSelection none =
      rec::execute_random(*zero_random, zero_script, 0);
  CHECK(!none.execute_return);
  CHECK(!none.selected);
  CHECK(!none.frame_pushed);
  CHECK(none.frame_key.empty());
  CHECK_EQ(none.selected_ordinal, -1);
  CHECK_EQ(none.selected_export_index, -1);
  CHECK_EQ(none.total_weight, 0.0);
  CHECK(none.selected_candidate_array.empty());
  CHECK(none.frame_commands.empty());
  CHECK_EQ(none.candidates.size(), std::size_t(4));
  CHECK_EQ(none.candidates[0].weight, 0.0);
  CHECK_EQ(none.candidates[1].weight, 0.0);
  CHECK_EQ(none.candidates[2].weight, 0.0);
  CHECK_EQ(none.candidates[3].weight, 0.0);

  // Empty Candidates (ctor default []) also returns 0 without frame.
  const story::Export empty_random =
      make_export(0, "CBS_Command_Random");
  const rec::RandomSelection empty_selection =
      rec::execute_random(empty_random, zero_script, 12345);
  CHECK(!empty_selection.execute_return);
  CHECK(!empty_selection.selected);
  CHECK(!empty_selection.frame_pushed);
  CHECK_EQ(empty_selection.selected_ordinal, -1);

  // Dangling candidate reference contributes weight 0 (null candidate), so a
  // positive sibling is still selected.
  std::vector<story::Export> dangling_exports;
  dangling_exports.push_back(make_export(
      0, "CBS_Command_Random", props({{"Candidates", ref_list({7, 1})}})));
  dangling_exports.push_back(make_export(
      1, "CBS_Command_Weight", props({{"Weight", Json(2.0)}})));
  const story::Script dangling_script = make_script(
      "/Game/Test/RandomDangling", std::move(dangling_exports), {}, 0);
  const story::Export* dangling_random = dangling_script.find_export(0);
  REQUIRE(dangling_random != nullptr);
  const rec::RandomSelection dangling =
      rec::execute_random(*dangling_random, dangling_script, 0);
  CHECK(dangling.execute_return);
  CHECK(dangling.selected);
  CHECK_EQ(dangling.candidates.size(), std::size_t(2));
  CHECK(!dangling.candidates[0].present);
  CHECK_EQ(dangling.candidates[0].weight, 0.0);
  CHECK_EQ(dangling.candidates[1].weight, 2.0);
  CHECK_EQ(dangling.selected_ordinal, 1);
  CHECK_EQ(dangling.selected_export_index, 1);
}

TEST_CASE("event_recovered_core.case_weight_shared_execute") {
  // Case Execute 0x14448e150 ignores Conditions and returns 1 after
  // frame_push(Commands).
  const story::Export case_export = make_export(
      5, "CBS_Command_Case",
      props({{"Conditions", ref_list({1, 2})}, {"Commands", ref_list({3, 4})}}));
  const rec::CommandsFrameRequest case_request =
      rec::execute_case_or_weight(case_export);
  CHECK(case_request.execute_return);
  CHECK_EQ(case_request.frame_property, std::string("Commands"));
  CHECK(case_request.frame_push_requested);
  CHECK(!case_request.conditions_evaluated);
  CHECK(!case_request.weight_read);
  CHECK(case_request.commands == std::vector<int>({3, 4}));

  // Commands omitted (23 corpus Cases): still returns 1 and pushes an empty
  // Commands frame; Conditions are never read.
  const story::Export empty_case = make_export(
      6, "CBS_Command_Case", props({{"Conditions", ref_list({1})}}));
  const rec::CommandsFrameRequest empty_case_request =
      rec::execute_case_or_weight(empty_case);
  CHECK(empty_case_request.execute_return);
  CHECK(empty_case_request.frame_push_requested);
  CHECK(empty_case_request.commands.empty());
  CHECK(!empty_case_request.conditions_evaluated);

  // Weight Execute is the same shared function: returns 1, pushes Commands,
  // never reads Weight (even if explicitly present/non-positive).
  const story::Export weight_export = make_export(
      7, "CBS_Command_Weight",
      props({{"Weight", Json(-5.0)}, {"Commands", ref_list({8, 9})}}));
  const rec::CommandsFrameRequest weight_request =
      rec::execute_case_or_weight(weight_export);
  CHECK(weight_request.execute_return);
  CHECK(weight_request.frame_push_requested);
  CHECK(!weight_request.weight_read);
  CHECK(!weight_request.conditions_evaluated);
  CHECK(weight_request.commands == std::vector<int>({8, 9}));
  const story::Export default_weight = make_export(8, "CBS_Command_Weight");
  const rec::CommandsFrameRequest default_request =
      rec::execute_case_or_weight(default_weight);
  CHECK(default_request.execute_return);
  CHECK(default_request.frame_push_requested);
  CHECK(default_request.commands.empty());
}

TEST_CASE("event_recovered_core.wait_semantics") {
  // Seconds present: Execute reads float32 +0x80, sets wait flag, returns 1.
  const story::Export wait_export = make_export(
      5, "CBS_Command_Wait",
      props({{"Seconds", Json(0.9599999785423279)}}));
  const rec::WaitExecution wait =
      rec::execute_wait(wait_export, true, false);
  CHECK(wait.execute_return);
  CHECK(wait.wait_flag_set);
  CHECK(wait.timer_scheduled);
  CHECK(!wait.reads_max_wait_seconds);
  CHECK_EQ(wait.seconds, 0.9599999785423279f);
  CHECK(!wait.clamped_negative);
  CHECK(!wait.forced_zero_by_aborting);
  CHECK_EQ(wait.scheduled_delay, static_cast<double>(wait.seconds));

  // Ctor default Seconds=0.0 when omitted; MaxWaitSeconds is never read as a
  // fallback (Wait Execute only loads +0x80).
  const story::Export default_wait = make_export(6, "CBS_Command_Wait");
  const rec::WaitExecution defaulted =
      rec::execute_wait(default_wait, true, false);
  CHECK(defaulted.execute_return);
  CHECK(defaulted.wait_flag_set);
  CHECK_EQ(defaulted.seconds, 0.0f);
  CHECK_EQ(defaulted.scheduled_delay, 0.0);
  CHECK(!defaulted.clamped_negative);
  const story::Export max_wait_only = make_export(
      7, "CBS_Command_Wait", props({{"MaxWaitSeconds", Json(12.0)}}));
  const rec::WaitExecution max_only =
      rec::execute_wait(max_wait_only, true, false);
  CHECK_EQ(max_only.seconds, 0.0f);
  CHECK_EQ(max_only.scheduled_delay, 0.0);
  CHECK(!max_only.reads_max_wait_seconds);

  // Negative Seconds clamps the scheduled delay to 0 but Execute still returns 1.
  const story::Export negative_wait = make_export(
      8, "CBS_Command_Wait", props({{"Seconds", Json(-1.5)}}));
  const rec::WaitExecution negative =
      rec::execute_wait(negative_wait, true, false);
  CHECK(negative.execute_return);
  CHECK_EQ(negative.seconds, -1.5f);
  CHECK(negative.clamped_negative);
  CHECK_EQ(negative.scheduled_delay, 0.0);

  // ctx+0x135 (aborting) forces delay 0; requires a resolvable ctx.
  const story::Export positive_wait = make_export(
      9, "CBS_Command_Wait", props({{"Seconds", Json(2.25)}}));
  const rec::WaitExecution aborted =
      rec::execute_wait(positive_wait, true, true);
  CHECK(aborted.execute_return);
  CHECK_EQ(aborted.seconds, 2.25f);
  CHECK(aborted.forced_zero_by_aborting);
  CHECK_EQ(aborted.scheduled_delay, 0.0);
  CHECK(!aborted.clamped_negative);
  const rec::WaitExecution no_ctx_aborting =
      rec::execute_wait(positive_wait, false, true);
  CHECK(no_ctx_aborting.execute_return);
  CHECK(!no_ctx_aborting.forced_zero_by_aborting);
  CHECK_EQ(no_ctx_aborting.scheduled_delay, 2.25);

  // Wait ctor default constant documented as 0.0f.
  CHECK_EQ(rec::kWaitCtorDefaultSeconds, 0.0f);
}

TEST_CASE("event_recovered_core.corpus_126_scripts") {
  const save::Result<story::ScriptLibrary>& loaded = decoded_library_result();
  REQUIRE(loaded.ok());
  const story::ScriptLibrary& library = loaded.value();
  REQUIRE(library.size() == 126);

  int root_order_equal = 0;
  int root_order_mismatch = 0;
  int run_script_total = 0;
  int run_script_resolved = 0;
  int run_script_missing = 0;
  int run_script_missing_export44 = 0;
  std::set<std::string> run_script_target_paths;
  std::set<std::string> run_script_resolved_paths;
  int jump_total = 0;
  int jump_resolved = 0;
  int jump_backward = 0;
  int jump_backward_230 = 0;
  int random_total = 0;
  int random_candidates_zero = 0;
  int jump_ctx_absent_resolved = 0;
  int weight_total = 0;
  int weight_explicit_property = 0;
  int case_checked = 0;
  int case_empty_commands = 0;
  int case_empty_conditions = 0;
  int wait_total = 0;
  int wait_negative = 0;
  double wait_max_seconds = 0.0;
  std::map<std::string, int> bp_counts;
  int bp_total = 0;

  for (const story::Script& script : library.scripts()) {
    const std::vector<int> root_commands = rec::script_root_commands(script);
    if (root_commands == script.execution_order) {
      ++root_order_equal;
    } else {
      ++root_order_mismatch;
    }

    for (const story::Export& export_value : script.exports) {
      const std::string& class_name = export_value.class_name;

      if (class_name == "CBS_Command_RunScript") {
        ++run_script_total;
        const rec::RunScriptDecision decision = rec::evaluate_run_script(
            export_value, library, rec::run_script_state({}));
        run_script_target_paths.insert(decision.target_asset_path);
        CHECK(decision.nested_depth == 0);
        CHECK(!decision.aliased_to_sibling);
        if (decision.status == rec::RunScriptStatus::Resolved) {
          ++run_script_resolved;
          run_script_resolved_paths.insert(decision.target_asset_path);
          CHECK(decision.execute_return);
          CHECK(decision.frame_pushed);
          CHECK(decision.sub_commands_copied);
          CHECK(!decision.parent_continues_immediately);
          CHECK(decision.diagnostic.empty());
          const story::Script* target =
              rec::find_script_exact(library, decision.target_asset_path);
          REQUIRE(target != nullptr);
          CHECK(decision.sub_commands == rec::script_root_commands(*target));
          CHECK(!decision.sub_commands.empty());
        } else {
          ++run_script_missing;
          CHECK(decision.status == rec::RunScriptStatus::AssetUnresolved);
          CHECK(!decision.execute_return);
          CHECK(!decision.frame_pushed);
          CHECK(decision.sub_commands.empty());
          CHECK(decision.parent_continues_immediately);
          CHECK_EQ(decision.diagnostic,
                   std::string("the script asset could not be resolved"));
          CHECK_EQ(std::string(decision.diagnostic_va),
                   std::string("0x14756c310"));
          if (export_value.export_index == 44 &&
              script.asset_path.find("CS_Serach_ConfirmFinishSearch") !=
                  std::string::npos) {
            ++run_script_missing_export44;
            CHECK_EQ(decision.target_asset_path,
                     std::string("/Game/Bacchus/EventScript/Event/EVENT_060/"
                                 "CS_EVENT_060_00"));
            CHECK_EQ(decision.raw_target_path,
                     std::string("/Game/Bacchus/EventScript/Event/EVENT_060/"
                                 "CS_EVENT_060_00.CS_EVENT_060_00"));
            CHECK(rec::find_script_exact(
                      library,
                      "/Game/Bacchus/EventScript/Event/EVENT_060/"
                      "CS_EVENT_060_00") == nullptr);
            CHECK(rec::find_script_exact(
                      library,
                      "/Game/Bacchus/EventScript/Event/EVENT_060/"
                      "CS_EVENT_060_01") != nullptr);
          }
        }
      } else if (class_name == "CBS_Command_Jump") {
        ++jump_total;
        const rec::JumpResolution resolution =
            rec::resolve_jump(export_value, script, true);
        CHECK(!resolution.execute_return);
        CHECK(resolution.registered);
        if (resolution.resolved) {
          ++jump_resolved;
        }
        CHECK(resolution.resolved);
        CHECK(resolution.target_in_root_commands);
        CHECK(resolution.relocates_root_frame);
        CHECK(resolution.target_execution_index >= 0);
        CHECK(resolution.target_execution_index <
              static_cast<int>(script.execution_order.size()));
        CHECK(resolution.target_export_index ==
              script.execution_order[static_cast<std::size_t>(
                  resolution.target_execution_index)]);
        CHECK(resolution.root_cursor >= 0);
        CHECK(resolution.root_cursor <
              static_cast<int>(resolution.root_commands.size()));
        if (resolution.root_cursor >= 0) {
          CHECK_EQ(resolution.root_commands[static_cast<std::size_t>(
                       resolution.root_cursor)],
                   resolution.target_export_index);
        }
        CHECK_EQ(resolution.jump.target_path.size(), std::size_t(1));
        CHECK_EQ(resolution.jump.target_path[0].section,
                 std::string("None"));
        if (resolution.backward) {
          ++jump_backward;
          if (script.asset_path.find("EVENT_230/CS_EVENT_230_00") !=
              std::string::npos) {
            ++jump_backward_230;
            CHECK(export_value.export_index == 126 ||
                  export_value.export_index == 127);
            CHECK_EQ(resolution.target_execution_index, 75);
          }
        }
        const rec::JumpResolution no_ctx =
            rec::resolve_jump(export_value, script, false);
        CHECK(!no_ctx.execute_return);
        CHECK(!no_ctx.registered);
        if (no_ctx.resolved) {
          ++jump_ctx_absent_resolved;
        }
      } else if (class_name == "CBS_Command_Random") {
        ++random_total;
        const std::vector<int> candidates =
            story::property_refs(export_value, "Candidates");
        if (candidates.empty()) {
          ++random_candidates_zero;
        }
        for (int candidate_index : candidates) {
          const story::Export* candidate =
              script.find_export(candidate_index);
          REQUIRE(candidate != nullptr);
          CHECK_EQ(candidate->class_name, std::string("CBS_Command_Weight"));
          CHECK(!candidate->has_property("Weight"));
          CHECK_EQ(rec::command_weight_property(*candidate), 1.0f);
        }
        const rec::RandomSelection first =
            rec::execute_random(export_value, script, 0);
        CHECK(first.execute_return);
        CHECK(first.selected);
        CHECK(first.frame_pushed);
        CHECK_EQ(first.frame_key, std::string("SelectedCandidate"));
        CHECK_EQ(first.selected_ordinal, 0);
        CHECK_EQ(first.selected_export_index,
                 candidates.empty() ? -1 : candidates.front());
        CHECK_EQ(first.total_weight,
                 static_cast<double>(candidates.size()));
        if (!candidates.empty()) {
          CHECK(first.selected_weight_commands ==
                story::property_refs(
                    *script.find_export(candidates.front()), "Commands"));
        }
        const rec::RandomSelection last = rec::execute_random(
            export_value, script, 0x7fff);
        CHECK(last.execute_return);
        CHECK(last.selected);
        CHECK_EQ(last.selected_ordinal,
                 static_cast<int>(candidates.size()) - 1);
        if (!candidates.empty()) {
          CHECK_EQ(last.selected_export_index, candidates.back());
        }
      } else if (class_name == "CBS_Command_Case") {
        ++case_checked;
        const rec::CommandsFrameRequest request =
            rec::execute_case_or_weight(export_value);
        CHECK(request.execute_return);
        CHECK(request.frame_push_requested);
        CHECK_EQ(request.frame_property, std::string("Commands"));
        CHECK(!request.conditions_evaluated);
        CHECK(!request.weight_read);
        CHECK(request.commands ==
              story::property_refs(export_value, "Commands"));
        if (!export_value.has_property("Commands")) {
          ++case_empty_commands;
        }
        if (!export_value.has_property("Conditions")) {
          ++case_empty_conditions;
        }
      } else if (class_name == "CBS_Command_Weight") {
        ++weight_total;
        CHECK(!export_value.has_property("Weight"));
        CHECK_EQ(rec::command_weight_property(export_value), 1.0f);
        if (export_value.has_property("Weight")) {
          ++weight_explicit_property;
        }
        const rec::CommandsFrameRequest request =
            rec::execute_case_or_weight(export_value);
        CHECK(request.execute_return);
        CHECK(request.frame_push_requested);
        CHECK(!request.weight_read);
      } else if (class_name == "CBS_Command_Wait") {
        ++wait_total;
        CHECK(export_value.has_property("Seconds"));
        const rec::WaitExecution execution =
            rec::execute_wait(export_value, true, false);
        CHECK(execution.execute_return);
        CHECK(execution.wait_flag_set);
        CHECK(execution.timer_scheduled);
        CHECK(!execution.reads_max_wait_seconds);
        if (execution.seconds < 0.0f) {
          ++wait_negative;
        }
        CHECK(!execution.clamped_negative);
        CHECK_EQ(execution.scheduled_delay,
                 static_cast<double>(execution.seconds));
        const double seconds = static_cast<double>(execution.seconds);
        if (seconds > wait_max_seconds) {
          wait_max_seconds = seconds;
        }
      } else if (class_name.rfind("BP_ChobiCommand_", 0) == 0) {
        ++bp_total;
        ++bp_counts[class_name];
        const rec::BpProgram* program = rec::find_bp_program(class_name);
        REQUIRE(program != nullptr);
        CHECK_EQ(program->steps.size() == 13 || program->steps.size() == 14 ||
                     program->steps.size() == 15,
                 true);
        rec::BpExecutionContext context;
        context.main_game_widget_count = 1;
        context.select_glass_guide_valid = true;
        context.world_subsystem_available = true;
        context.game_instance_subsystem_available = true;
        context.victory_coin_reward = 40;
        const rec::BpExecutionResult result =
            rec::execute_bp_program(class_name, context);
        CHECK(result.known_class);
        CHECK(result.execute_return);
        CHECK(result.parent_execute_called);
        CHECK(result.parent_finish_execute_called);
        CHECK(result.widget_action_invoked);
        CHECK(result.widget_action == program->widget_action);
        CHECK(result.events.size() ==
              result.executed_pcs.size() + result.latent_pcs.size());
        const bool add_coin =
            class_name == "BP_ChobiCommand_AddCoinBattleWin_C";
        CHECK_EQ(result.completes_synchronously, !add_coin);
        CHECK_EQ(result.latent_delay_scheduled, add_coin);
        CHECK_EQ(result.latent_resume_ran, add_coin);
        if (add_coin) {
          CHECK_EQ(result.delay_linkage, 26);
          CHECK_EQ(result.latent_resume_pc, 26);
          CHECK_EQ(result.reward, int64_t(40));
          CHECK(result.add_coin_invoked);
          CHECK_EQ(result.coin_balance_delta, int64_t(40));
          CHECK_EQ(result.executed_pcs.back(), 401);
          CHECK_EQ(result.latent_pcs.back(), 25);
        } else if (class_name == "BP_ChobiCommand_HideCoinUI_C") {
          CHECK_EQ(result.executed_pcs.back(), 284);
        } else {
          CHECK_EQ(result.executed_pcs.back(), 306);
        }
      }
    }
  }

  CHECK_EQ(root_order_equal, 126);
  CHECK_EQ(root_order_mismatch, 0);

  // p09 RunScript corpus metrics: 153 exports, 152 resolved, 1 unresolved;
  // 49 distinct target asset paths (48 resolved), 0 sibling aliasing.
  CHECK_EQ(run_script_total, 153);
  CHECK_EQ(run_script_resolved, 152);
  CHECK_EQ(run_script_missing, 1);
  CHECK_EQ(run_script_missing_export44, 1);
  CHECK_EQ(run_script_target_paths.size(), std::size_t(49));
  CHECK_EQ(run_script_resolved_paths.size(), std::size_t(48));
  CHECK(!run_script_resolved_paths.count(
      "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00"));
  CHECK(run_script_resolved_paths.count(
      "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01") == 1);

  // Verify the real sibling reference resolves to CS_EVENT_060_01.
  const story::Script* event70 = rec::find_script_exact(
      library, "/Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_00");
  REQUIRE(event70 != nullptr);
  const story::Export* event70_runscript = event70->find_export(43);
  REQUIRE(event70_runscript != nullptr);
  CHECK_EQ(event70_runscript->class_name,
           std::string("CBS_Command_RunScript"));
  const rec::RunScriptDecision sibling_decision =
      rec::evaluate_run_script(*event70_runscript, library,
                               rec::run_script_state({}));
  CHECK(sibling_decision.status == rec::RunScriptStatus::Resolved);
  CHECK_EQ(sibling_decision.target_asset_path,
           std::string("/Game/Bacchus/EventScript/Event/EVENT_060/"
                       "CS_EVENT_060_01"));
  CHECK(sibling_decision.frame_pushed);
  CHECK(!sibling_decision.aliased_to_sibling);

  // p09 Jump corpus metrics: 65 exports all relocate to root commands; 2
  // backward jumps in EVENT_230/CS_EVENT_230_00 exports 126 and 127 -> index 75.
  CHECK_EQ(jump_total, 65);
  CHECK_EQ(jump_resolved, 65);
  CHECK_EQ(jump_backward, 2);
  CHECK_EQ(jump_backward_230, 2);
  CHECK_EQ(jump_ctx_absent_resolved, 0);

  // p09 Random corpus metrics: 82 Random exports, all candidates are Weight
  // commands with omitted Weight (ctor default 1.0), so uniform selection.
  CHECK_EQ(random_total, 82);
  CHECK_EQ(random_candidates_zero, 0);

  // Case / Weight / Wait counts and ctor-default invariants.
  CHECK_EQ(case_checked, 262);
  CHECK_EQ(case_empty_commands, 23);
  CHECK_EQ(case_empty_conditions, 43);
  CHECK_EQ(weight_total, 475);
  CHECK_EQ(weight_explicit_property, 0);
  CHECK_EQ(wait_total, 429);
  CHECK_EQ(wait_negative, 0);
  CHECK_EQ(wait_max_seconds, static_cast<double>(5.4f));

  // BP 4-class usage across the 126 scripts: 17 exports total.
  CHECK_EQ(bp_total, 17);
  CHECK_EQ(bp_counts.size(), std::size_t(4));
  CHECK_EQ(bp_counts["BP_ChobiCommand_AddCoinBattleWin_C"], 4);
  CHECK_EQ(bp_counts["BP_ChobiCommand_HideCoinUI_C"], 6);
  CHECK_EQ(bp_counts["BP_ChobiCommand_HideSelectGlassGuide_C"], 4);
  CHECK_EQ(bp_counts["BP_ChobiCommand_ShowSelectGlassGuide_C"], 3);
}
