// Recovered p09 core EventScript command semantics (task p17 helper slice, agent-27).
#include "dg/story/recovered_core_handlers.hpp"

#include <cmath>
#include <utility>

namespace dg {
namespace story {
namespace recovered {

namespace {

std::string trim_copy(std::string_view value) {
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
  return std::string(value.substr(begin, end - begin));
}

bool same_asset_path(std::string_view a, std::string_view b) {
  if (a.empty() || b.empty()) {
    return false;
  }
  return normalize_script_path(a) == normalize_script_path(b);
}

BpProgram make_add_coin_battle_win() {
  BpProgram p;
  p.class_name = "BP_ChobiCommand_AddCoinBattleWin_C";
  p.package_short = "BP_ChobiCommand_AddCoinBattleWin";
  p.entry_offset = 182;
  p.ubergraph_expr_count = 18;
  p.parent_execute_call = "Class'CBS_Command:Execute'";
  p.finish_call = "Class'CBS_Command:FinishExecute'";
  p.array_is_not_empty_guard = false;
  p.unguarded_array_get = true;
  p.widget_class = "WB_MainGame_C";
  p.widget_action = BpWidgetAction::PopCoinUI;
  p.has_latent_delay = true;
  p.delay_seconds = 0.5f;
  p.delay_linkage = 26;
  p.delay_uid = 1224517412;
  p.delay_execution_function =
      "ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin";
  p.world_subsystem = "BCS_MainGameSubsystem";
  p.game_instance_subsystem = "BCS_PlayerProgressSubsystem";
  p.reward_method = "CalcVictoryCoinReward";
  p.add_coin_method = "AddCoin";
  p.steps = {
      {182, "call parent Class'CBS_Command:Execute'", false},
      {192, "SetArray FoundWidgets = []", false},
      {203,
       "WidgetBlueprintLibrary:GetAllWidgetsOfClass(self, FoundWidgets, WB_MainGame_C, true)",
       false},
      {255,
       "KismetArrayLibrary:Array_Get(FoundWidgets, 0, Item) - unguarded; no Array_IsNotEmpty check",
       false},
      {310, "local virtual Item.Pop Coin UI()", false},
      {346,
       "KismetSystemLibrary:Delay(self, 0.5, LatentActionInfo{Linkage=SkipOffsetConst(26), Uid=1224517412, ExecutionFunction=ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin, CallbackTarget=self})",
       false},
      {400, "PopExecutionFlow -> 401", false},
      {401, "Return", false},
      {26, "SubsystemBlueprintLibrary:GetWorldSubsystem(self, BCS_MainGameSubsystem)",
       true},
      {56, "BCS_MainGameSubsystem:CalcVictoryCoinReward() -> reward", true},
      {106,
       "SubsystemBlueprintLibrary:GetGameInstanceSubsystem(self, BCS_PlayerProgressSubsystem)",
       true},
      {136, "BCS_PlayerProgressSubsystem:AddCoin(reward)", true},
      {177, "Jump(15) -> Class CBS_Command:FinishExecute @15", true},
      {15, "call parent Class'CBS_Command:FinishExecute'", true},
      {25, "PopExecutionFlow -> 401 Return", true},
  };
  p.call_sequence = {"Execute", "GetAllWidgetsOfClass", "Array_Get",
                     "Pop Coin UI", "Delay", "CalcVictoryCoinReward",
                     "AddCoin", "FinishExecute"};
  return p;
}

BpProgram make_hide_coin_ui() {
  BpProgram p;
  p.class_name = "BP_ChobiCommand_HideCoinUI_C";
  p.package_short = "BP_ChobiCommand_HideCoinUI";
  p.entry_offset = 279;
  p.ubergraph_expr_count = 17;
  p.parent_execute_call = "Class'CBS_Command:Execute'";
  p.finish_call = "Class'CBS_Command:FinishExecute'";
  p.array_is_not_empty_guard = true;
  p.unguarded_array_get = false;
  p.widget_class = "WB_MainGame_C";
  p.widget_action = BpWidgetAction::OutCoinUI;
  p.steps = {
      {279, "Jump(264)", false},
      {264, "call parent Class'CBS_Command:Execute'", false},
      {274, "Jump(25)", false},
      {25, "SetArray FoundWidgets = []", false},
      {36,
       "WidgetBlueprintLibrary:GetAllWidgetsOfClass(self, FoundWidgets, WB_MainGame_C, true)",
       false},
      {88, "Array_IsNotEmpty(FoundWidgets) -> bool", false},
      {139, "JumpIfNot(249, IsNotEmpty)", false},
      {153, "Array_Get(FoundWidgets, 0, Item)", false},
      {208, "local virtual Item.Out Coin UI()", false},
      {244, "Jump(10)", false},
      {10, "call parent Class'CBS_Command:FinishExecute'", false},
      {259, "Jump(284) -> Return", false},
      {249, "empty path: call parent Class'CBS_Command:FinishExecute'", false},
      {284, "Return", false},
  };
  p.call_sequence = {"Execute", "GetAllWidgetsOfClass", "Array_IsNotEmpty",
                     "Out Coin UI", "FinishExecute"};
  return p;
}

BpProgram make_select_glass_guide(bool show) {
  BpProgram p;
  p.class_name = show ? "BP_ChobiCommand_ShowSelectGlassGuide_C"
                      : "BP_ChobiCommand_HideSelectGlassGuide_C";
  p.package_short =
      show ? "BP_ChobiCommand_ShowSelectGlassGuide" : "BP_ChobiCommand_HideSelectGlassGuide";
  p.entry_offset = 301;
  p.ubergraph_expr_count = 17;
  p.parent_execute_call = "Class'CBS_Command:Execute'";
  p.finish_call = "Class'CBS_Command:FinishExecute'";
  p.array_is_not_empty_guard = true;
  p.unguarded_array_get = false;
  p.widget_class = "WB_MainGame_C";
  p.widget_action = show ? BpWidgetAction::StartIn : BpWidgetAction::StartOut;
  p.select_glass_property = "SelectGlassGuide";
  p.steps = {
      {301, "Jump(286)", false},
      {286, "call parent Class'CBS_Command:Execute'", false},
      {296, "Jump(25)", false},
      {25, "SetArray FoundWidgets = []", false},
      {36,
       "WidgetBlueprintLibrary:GetAllWidgetsOfClass(self, FoundWidgets, WB_MainGame_C, true)",
       false},
      {88, "Array_IsNotEmpty(FoundWidgets) -> bool", false},
      {139, "JumpIfNot(271, IsNotEmpty)", false},
      {153, "Array_Get(FoundWidgets, 0, Item)", false},
      {208,
       show ? "local virtual Item.SelectGlassGuide.StartIn() (instance property SelectGlassGuide, then local virtual StartIn)"
            : "local virtual Item.SelectGlassGuide.StartOut() (instance property SelectGlassGuide, then local virtual StartOut)",
       false},
      {266, "Jump(10)", false},
      {10, "call parent Class'CBS_Command:FinishExecute'", false},
      {271, "empty path: call parent Class'CBS_Command:FinishExecute'", false},
      {306, "Return", false},
  };
  p.call_sequence = {"Execute", "GetAllWidgetsOfClass", "Array_IsNotEmpty",
                     show ? "StartIn" : "StartOut", "FinishExecute"};
  return p;
}

std::vector<BpProgram> build_bp_programs() {
  std::vector<BpProgram> programs;
  programs.push_back(make_add_coin_battle_win());
  programs.push_back(make_hide_coin_ui());
  programs.push_back(make_select_glass_guide(false));
  programs.push_back(make_select_glass_guide(true));
  return programs;
}

void push_bp_event(BpExecutionResult& result, BpEventKind kind, int pc,
                   bool latent, std::string detail) {
  result.events.push_back(
      BpEvent{kind, pc, latent, std::move(detail)});
  if (latent) {
    result.latent_pcs.push_back(pc);
  } else {
    result.executed_pcs.push_back(pc);
  }
}

BpExecutionResult execute_add_coin(const BpProgram& program,
                                   const BpExecutionContext& context) {
  BpExecutionResult result;
  result.known_class = true;
  result.program = &program;
  result.execute_return = true;
  result.widget_action = program.widget_action;
  result.array_get_unguarded = true;

  // Synchronous path (pc 182..401).
  result.parent_execute_called = true;
  push_bp_event(result, BpEventKind::ParentExecute, 182, false,
                "CBS_Command:Execute");
  push_bp_event(result, BpEventKind::ResetFoundWidgets, 192, false,
                "FoundWidgets=[]");
  push_bp_event(result, BpEventKind::GetAllWidgetsOfClass, 203, false,
                "WB_MainGame_C count=" +
                    std::to_string(context.main_game_widget_count));
  if (context.main_game_widget_count > 0) {
    push_bp_event(result, BpEventKind::ArrayGet, 255, false,
                  "FoundWidgets[0]");
    result.widget_action_invoked = true;
    push_bp_event(result, BpEventKind::WidgetAction, 310, false,
                  std::string("Item.") +
                      bp_widget_action_name(program.widget_action) + "()");
  } else {
    // Unguarded Array_Get(FoundWidgets, 0): there is no Array_IsNotEmpty
    // branch in this ubergraph. The out-of-bounds get yields a null Item, so
    // the local virtual call at pc 310 has no widget to invoke.
    result.array_get_out_of_bounds = true;
    push_bp_event(result, BpEventKind::ArrayGetOutOfBounds, 255, false,
                  "FoundWidgets[0] out of bounds (0 WB_MainGame_C widgets); "
                  "unguarded Array_Get");
    push_bp_event(result, BpEventKind::WidgetActionSkipped, 310, false,
                  "Item is null after out-of-bounds Array_Get; Pop Coin UI "
                  "not invoked");
  }
  result.latent_delay_scheduled = true;
  result.delay_seconds = static_cast<double>(program.delay_seconds);
  result.delay_linkage = program.delay_linkage;
  push_bp_event(result, BpEventKind::DelayScheduled, 346, false,
                "KismetSystemLibrary:Delay(0.5, Linkage=SkipOffsetConst(26), "
                "Uid=1224517412, CallbackTarget=self)");
  push_bp_event(result, BpEventKind::PopExecutionFlow, 400, false, "-> 401");
  push_bp_event(result, BpEventKind::Return, 401, false, "");

  // Latent continuation entered at bytecode offset 26 (pc 26..25).
  result.latent_resume_ran = true;
  result.latent_resume_pc = program.delay_linkage;
  push_bp_event(result, BpEventKind::GetWorldSubsystem, 26, true,
                "BCS_MainGameSubsystem");
  if (context.world_subsystem_available) {
    result.world_subsystem_resolved = true;
    result.reward_computed = true;
    result.reward = context.victory_coin_reward;
    push_bp_event(result, BpEventKind::CalcVictoryCoinReward, 56, true,
                  "reward=" + std::to_string(result.reward));
  } else {
    push_bp_event(result, BpEventKind::CalcVictoryCoinReward, 56, true,
                  "skipped: BCS_MainGameSubsystem is null; reward remains 0");
  }
  push_bp_event(result, BpEventKind::GetGameInstanceSubsystem, 106, true,
                "BCS_PlayerProgressSubsystem");
  if (context.game_instance_subsystem_available) {
    result.game_instance_subsystem_resolved = true;
    result.add_coin_invoked = true;
    result.coin_balance_delta = result.reward;
    push_bp_event(result, BpEventKind::AddCoin, 136, true,
                  "AddCoin(" + std::to_string(result.reward) + ")");
  } else {
    push_bp_event(result, BpEventKind::AddCoin, 136, true,
                  "skipped: BCS_PlayerProgressSubsystem is null");
  }
  push_bp_event(result, BpEventKind::Jump, 177, true,
                "Jump(15) -> CBS_Command:FinishExecute @15");
  result.parent_finish_execute_called = true;
  push_bp_event(result, BpEventKind::ParentFinishExecute, 15, true,
                "CBS_Command:FinishExecute");
  push_bp_event(result, BpEventKind::PopExecutionFlow, 25, true,
                "-> 401 Return");
  result.completes_synchronously = false;
  return result;
}

BpExecutionResult execute_hide_coin_ui(const BpProgram& program,
                                       const BpExecutionContext& context) {
  BpExecutionResult result;
  result.known_class = true;
  result.program = &program;
  result.execute_return = true;
  result.widget_action = program.widget_action;
  result.array_is_not_empty_guarded = true;
  const bool non_empty = context.main_game_widget_count > 0;
  result.array_is_not_empty = non_empty;

  push_bp_event(result, BpEventKind::Jump, 279, false, "Jump(264)");
  result.parent_execute_called = true;
  push_bp_event(result, BpEventKind::ParentExecute, 264, false,
                "CBS_Command:Execute");
  push_bp_event(result, BpEventKind::Jump, 274, false, "Jump(25)");
  push_bp_event(result, BpEventKind::ResetFoundWidgets, 25, false,
                "FoundWidgets=[]");
  push_bp_event(result, BpEventKind::GetAllWidgetsOfClass, 36, false,
                "WB_MainGame_C count=" +
                    std::to_string(context.main_game_widget_count));
  push_bp_event(result, BpEventKind::ArrayIsNotEmpty, 88, false,
                non_empty ? "true" : "false");
  push_bp_event(result, BpEventKind::Branch, 139, false,
                non_empty ? "JumpIfNot(249, true) -> fallthrough"
                          : "JumpIfNot(249, false) -> 249");
  if (non_empty) {
    push_bp_event(result, BpEventKind::ArrayGet, 153, false,
                  "FoundWidgets[0]");
    result.widget_action_invoked = true;
    push_bp_event(result, BpEventKind::WidgetAction, 208, false,
                  "Item.Out Coin UI()");
    push_bp_event(result, BpEventKind::Jump, 244, false, "Jump(10)");
    result.parent_finish_execute_called = true;
    push_bp_event(result, BpEventKind::ParentFinishExecute, 10, false,
                  "CBS_Command:FinishExecute");
    // Raw Kismet @20 (fallthrough after pc 10), merged out of the p09 CFG
    // step table but present in section 7.2.
    push_bp_event(result, BpEventKind::Jump, 20, false, "Jump(284)");
  } else {
    result.parent_finish_execute_called = true;
    push_bp_event(result, BpEventKind::ParentFinishExecute, 249, false,
                  "CBS_Command:FinishExecute (empty path)");
    push_bp_event(result, BpEventKind::Jump, 259, false, "Jump(284)");
  }
  push_bp_event(result, BpEventKind::Return, 284, false, "");
  result.completes_synchronously = true;
  return result;
}

BpExecutionResult execute_select_glass_guide(
    const BpProgram& program, const BpExecutionContext& context) {
  BpExecutionResult result;
  result.known_class = true;
  result.program = &program;
  result.execute_return = true;
  result.widget_action = program.widget_action;
  result.array_is_not_empty_guarded = true;
  const bool non_empty = context.main_game_widget_count > 0;
  result.array_is_not_empty = non_empty;
  const char* action_name = bp_widget_action_name(program.widget_action);

  push_bp_event(result, BpEventKind::Jump, 301, false, "Jump(286)");
  result.parent_execute_called = true;
  push_bp_event(result, BpEventKind::ParentExecute, 286, false,
                "CBS_Command:Execute");
  push_bp_event(result, BpEventKind::Jump, 296, false, "Jump(25)");
  push_bp_event(result, BpEventKind::ResetFoundWidgets, 25, false,
                "FoundWidgets=[]");
  push_bp_event(result, BpEventKind::GetAllWidgetsOfClass, 36, false,
                "WB_MainGame_C count=" +
                    std::to_string(context.main_game_widget_count));
  push_bp_event(result, BpEventKind::ArrayIsNotEmpty, 88, false,
                non_empty ? "true" : "false");
  push_bp_event(result, BpEventKind::Branch, 139, false,
                non_empty ? "JumpIfNot(271, true) -> fallthrough"
                          : "JumpIfNot(271, false) -> 271");
  if (non_empty) {
    push_bp_event(result, BpEventKind::ArrayGet, 153, false,
                  "FoundWidgets[0]");
    result.select_glass_property_read = true;
    result.select_glass_property_valid = context.select_glass_guide_valid;
    if (context.select_glass_guide_valid) {
      result.widget_action_invoked = true;
      push_bp_event(result, BpEventKind::WidgetAction, 208, false,
                    std::string("SelectGlassGuide.") + action_name + "()");
    } else {
      push_bp_event(result, BpEventKind::WidgetActionSkipped, 208, false,
                    std::string("SelectGlassGuide is null; ") + action_name +
                        " not invoked");
    }
    push_bp_event(result, BpEventKind::Jump, 266, false, "Jump(10)");
    result.parent_finish_execute_called = true;
    push_bp_event(result, BpEventKind::ParentFinishExecute, 10, false,
                  "CBS_Command:FinishExecute");
    // Raw Kismet @20 (fallthrough after pc 10), merged out of the p09 CFG
    // step table but present in section 7.2.
    push_bp_event(result, BpEventKind::Jump, 20, false, "Jump(306)");
  } else {
    result.parent_finish_execute_called = true;
    push_bp_event(result, BpEventKind::ParentFinishExecute, 271, false,
                  "CBS_Command:FinishExecute (empty path)");
    // Raw Kismet @281 (fallthrough after pc 271).
    push_bp_event(result, BpEventKind::Jump, 281, false, "Jump(306)");
  }
  push_bp_event(result, BpEventKind::Return, 306, false, "");
  result.completes_synchronously = true;
  return result;
}

}  // namespace

// ===========================================================================
// Blueprint program table
// ===========================================================================
const char* bp_widget_action_name(BpWidgetAction action) {
  switch (action) {
    case BpWidgetAction::None:
      return "None";
    case BpWidgetAction::PopCoinUI:
      return "Pop Coin UI";
    case BpWidgetAction::OutCoinUI:
      return "Out Coin UI";
    case BpWidgetAction::StartIn:
      return "StartIn";
    case BpWidgetAction::StartOut:
      return "StartOut";
  }
  return "None";
}

const char* bp_event_kind_name(BpEventKind kind) {
  switch (kind) {
    case BpEventKind::ParentExecute:
      return "ParentExecute";
    case BpEventKind::ResetFoundWidgets:
      return "ResetFoundWidgets";
    case BpEventKind::GetAllWidgetsOfClass:
      return "GetAllWidgetsOfClass";
    case BpEventKind::ArrayIsNotEmpty:
      return "ArrayIsNotEmpty";
    case BpEventKind::ArrayGet:
      return "ArrayGet";
    case BpEventKind::ArrayGetOutOfBounds:
      return "ArrayGetOutOfBounds";
    case BpEventKind::Branch:
      return "Branch";
    case BpEventKind::WidgetAction:
      return "WidgetAction";
    case BpEventKind::WidgetActionSkipped:
      return "WidgetActionSkipped";
    case BpEventKind::DelayScheduled:
      return "DelayScheduled";
    case BpEventKind::Jump:
      return "Jump";
    case BpEventKind::GetWorldSubsystem:
      return "GetWorldSubsystem";
    case BpEventKind::CalcVictoryCoinReward:
      return "CalcVictoryCoinReward";
    case BpEventKind::GetGameInstanceSubsystem:
      return "GetGameInstanceSubsystem";
    case BpEventKind::AddCoin:
      return "AddCoin";
    case BpEventKind::ParentFinishExecute:
      return "ParentFinishExecute";
    case BpEventKind::PopExecutionFlow:
      return "PopExecutionFlow";
    case BpEventKind::Return:
      return "Return";
  }
  return "Return";
}

const std::vector<BpProgram>& bp_programs() {
  static const std::vector<BpProgram> programs = build_bp_programs();
  return programs;
}

const BpProgram* find_bp_program(std::string_view class_name) {
  for (const BpProgram& program : bp_programs()) {
    if (class_name == program.class_name) {
      return &program;
    }
  }
  return nullptr;
}

BpExecutionResult execute_bp_program(std::string_view class_name,
                                     const BpExecutionContext& context) {
  const BpProgram* program = find_bp_program(class_name);
  if (program == nullptr) {
    return BpExecutionResult{};
  }
  if (class_name == "BP_ChobiCommand_AddCoinBattleWin_C") {
    return execute_add_coin(*program, context);
  }
  if (class_name == "BP_ChobiCommand_HideCoinUI_C") {
    return execute_hide_coin_ui(*program, context);
  }
  return execute_select_glass_guide(*program, context);
}

// ===========================================================================
// RunScript
// ===========================================================================
const char* run_script_status_name(RunScriptStatus status) {
  switch (status) {
    case RunScriptStatus::Resolved:
      return "Resolved";
    case RunScriptStatus::AssetUnresolved:
      return "AssetUnresolved";
    case RunScriptStatus::NotCompiled:
      return "NotCompiled";
    case RunScriptStatus::RecursiveOrigin:
      return "RecursiveOrigin";
    case RunScriptStatus::RecursiveCaller:
      return "RecursiveCaller";
    case RunScriptStatus::NestedDepthLimit:
      return "NestedDepthLimit";
  }
  return "AssetUnresolved";
}

std::string run_script_raw_target_path(const Export& command) {
  return instanced_property_summary(command, "Script");
}

std::string run_script_asset_path(std::string_view raw_target_path) {
  std::string normalized = normalize_script_path(raw_target_path);
  const std::size_t slash = normalized.rfind('/');
  const std::size_t dot = normalized.rfind('.');
  if (dot != std::string::npos &&
      (slash == std::string::npos || dot > slash)) {
    normalized = normalized.substr(0, dot);
  }
  return trim_copy(normalized);
}

std::string run_script_export_name(std::string_view raw_target_path) {
  const std::string trimmed = trim_copy(raw_target_path);
  const std::size_t slash = trimmed.rfind('/');
  const std::size_t dot = trimmed.rfind('.');
  if (dot != std::string::npos &&
      (slash == std::string::npos || dot > slash) &&
      dot + 1 < trimmed.size()) {
    return trimmed.substr(dot + 1);
  }
  return script_basename(trimmed);
}

const Script* find_script_exact(const ScriptLibrary& library,
                                std::string_view asset_path) {
  const std::string wanted = normalize_script_path(asset_path);
  if (wanted.empty()) {
    return nullptr;
  }
  for (const Script& script : library.scripts()) {
    if (normalize_script_path(script.asset_path) == wanted) {
      return &script;
    }
  }
  return nullptr;
}

std::vector<int> script_root_commands(const Script& script) {
  const Export* root = script.find_export(script.root_export_index);
  if (root == nullptr) {
    return {};
  }
  return property_refs(*root, "Commands");
}

RunScriptTarget make_library_run_script_target(const ScriptLibrary& library,
                                               std::string_view raw_path,
                                               std::string_view asset_path) {
  RunScriptTarget target;
  target.asset_path = normalize_script_path(asset_path);
  target.export_name = run_script_export_name(raw_path);
  const Script* script = find_script_exact(library, asset_path);
  if (script == nullptr) {
    target.lookup = RunScriptLookup::NotFound;
    return target;
  }
  target.lookup = RunScriptLookup::Compiled;
  target.asset_path = script->asset_path;
  target.export_name =
      target.export_name.empty() ? script_basename(script->asset_path)
                                 : target.export_name;
  target.commands = script_root_commands(*script);
  const Export* root = script->find_export(script->root_export_index);
  if (root != nullptr) {
    const Json* fingerprint = root->property("Fingerprint");
    if (fingerprint != nullptr && fingerprint->is_object()) {
      const Json* version = fingerprint->find("CompilerVersion");
      if (version != nullptr && version->is_integer()) {
        target.asset_version = static_cast<int>(version->as_int());
      }
    }
  }
  // cmd+0xd0 timestamp is not represented in the decoded asset JSON.
  target.asset_timestamp = 0;
  return target;
}

RunScriptDecision evaluate_run_script(const Export& command,
                                      const RunScriptState& state,
                                      const RunScriptResolver& resolver) {
  RunScriptDecision decision;
  // Reference semantics: count active chain entries that are not the root
  // script chain[0] (sum(1 for a in chain if a != chain[0])).
  if (!state.call_chain.empty()) {
    for (std::size_t i = 0; i < state.call_chain.size(); ++i) {
      if (!same_asset_path(state.call_chain[i], state.call_chain[0])) {
        ++decision.nested_depth;
      }
    }
  }
  decision.nested_depth_limit = state.nested_depth_limit;

  const std::string raw = run_script_raw_target_path(command);
  decision.raw_target_path = raw;
  if (raw.empty()) {
    decision.status = RunScriptStatus::AssetUnresolved;
    decision.diagnostic = kRunScriptDiagnosticAssetUnresolved;
    decision.diagnostic_va = kRunScriptVaAssetUnresolved;
    return decision;
  }

  const std::string asset_path = run_script_asset_path(raw);
  decision.target_asset_path = asset_path;
  decision.target_export_name = run_script_export_name(raw);

  RunScriptTarget target;
  if (resolver) {
    target = resolver(raw, asset_path);
  }
  if (target.asset_path.empty()) {
    target.asset_path = asset_path;
  }
  if (target.export_name.empty()) {
    target.export_name = decision.target_export_name;
  }
  decision.target_asset_path = target.asset_path;
  decision.target_export_name = target.export_name;

  if (target.lookup == RunScriptLookup::NotFound) {
    decision.status = RunScriptStatus::AssetUnresolved;
    decision.diagnostic = kRunScriptDiagnosticAssetUnresolved;
    decision.diagnostic_va = kRunScriptVaAssetUnresolved;
    return decision;
  }
  if (target.lookup == RunScriptLookup::NotCompiled) {
    decision.status = RunScriptStatus::NotCompiled;
    // p09 recovered the literal and "%s" format (0x14756c360) but not the
    // formatted field; the decoded target reference is used here.
    decision.diagnostic =
        std::string(kRunScriptDiagnosticNotCompiledPrefix) + raw;
    decision.diagnostic_va = kRunScriptVaNotCompiled;
    return decision;
  }

  // Recursion rejection against active call chain: chain[0] is the script that
  // started this run (0x14756c430); later entries are callers further up
  // (0x14756c3b0).
  if (!state.call_chain.empty() &&
      same_asset_path(state.call_chain.front(), target.asset_path)) {
    decision.status = RunScriptStatus::RecursiveOrigin;
    decision.diagnostic = kRunScriptDiagnosticRecursiveOrigin;
    decision.diagnostic_va = kRunScriptVaRecursiveOrigin;
    return decision;
  }
  for (std::size_t i = 1; i < state.call_chain.size(); ++i) {
    if (same_asset_path(state.call_chain[i], target.asset_path)) {
      decision.status = RunScriptStatus::RecursiveCaller;
      decision.diagnostic = kRunScriptDiagnosticRecursiveCaller;
      decision.diagnostic_va = kRunScriptVaRecursiveCaller;
      return decision;
    }
  }

  if (decision.nested_depth >= state.nested_depth_limit) {
    decision.status = RunScriptStatus::NestedDepthLimit;
    decision.diagnostic = "the nested script depth limit of " +
                          std::to_string(state.nested_depth_limit) +
                          " was reached";
    decision.diagnostic_va = kRunScriptVaDepthLimit;
    return decision;
  }

  // Success: asset commands copied into SubCommands, version/timestamp/ctx
  // stored, frame pushed on SubCommands, AL = 1.
  decision.status = RunScriptStatus::Resolved;
  decision.execute_return = true;
  decision.frame_pushed = true;
  decision.frame_property = "SubCommands";
  decision.context_bound = true;
  decision.sub_commands_copied = true;
  decision.parent_continues_immediately = false;
  decision.sub_commands = target.commands;
  decision.asset_version = target.asset_version;
  decision.asset_timestamp = target.asset_timestamp;
  return decision;
}

RunScriptDecision evaluate_run_script(const Export& command,
                                      const ScriptLibrary& library,
                                      const RunScriptState& state) {
  RunScriptResolver resolver =
      [&library](std::string_view raw_path,
                 std::string_view asset_path) {
        return make_library_run_script_target(library, raw_path, asset_path);
      };
  return evaluate_run_script(command, state, resolver);
}

RunScriptState run_script_state(std::vector<std::string> call_chain,
                                std::size_t nested_depth_limit) {
  RunScriptState state;
  state.call_chain = std::move(call_chain);
  state.nested_depth_limit = nested_depth_limit;
  return state;
}

// ===========================================================================
// Jump
// ===========================================================================
JumpData parse_jump(const Export& command) {
  JumpData data;
  data.label = property_string(command, "Label");
  data.backward = property_bool(command, "bBackward", false);
  const Json* target_path = command.property("TargetPath");
  if (target_path != nullptr && target_path->is_array()) {
    for (const Json& entry : target_path->as_array()) {
      if (entry.is_object()) {
        JumpTargetPathEntry parsed;
        const Json* section = entry.find("Section");
        if (section != nullptr && section->is_string()) {
          parsed.section = section->as_string();
        }
        const Json* index = entry.find("Index");
        if (index != nullptr && index->is_integer()) {
          parsed.index = static_cast<int>(index->as_int());
        }
        data.target_path.push_back(std::move(parsed));
      } else if (entry.is_integer()) {
        JumpTargetPathEntry parsed;
        parsed.index = static_cast<int>(entry.as_int());
        data.target_path.push_back(std::move(parsed));
      }
    }
  }
  return data;
}

JumpExecuteResult execute_jump(const Export& command, bool ctx_present) {
  JumpExecuteResult result;
  result.execute_return = false;
  result.ctx_present = ctx_present;
  result.registered = ctx_present;
  result.jump = parse_jump(command);
  return result;
}

JumpResolution resolve_jump(const Export& command, const Script& script,
                            bool ctx_present) {
  JumpResolution resolution;
  resolution.execute_return = false;
  resolution.jump = parse_jump(command);
  resolution.registered = ctx_present;
  resolution.backward = resolution.jump.backward;
  resolution.root_commands = script_root_commands(script);
  if (!ctx_present || resolution.jump.target_path.empty()) {
    return resolution;
  }
  resolution.target_execution_index = resolution.jump.target_path.front().index;
  if (resolution.target_execution_index < 0 ||
      static_cast<std::size_t>(resolution.target_execution_index) >=
          script.execution_order.size()) {
    return resolution;
  }
  resolution.target_export_index =
      script.execution_order[static_cast<std::size_t>(
          resolution.target_execution_index)];
  for (std::size_t i = 0; i < resolution.root_commands.size(); ++i) {
    if (resolution.root_commands[i] == resolution.target_export_index) {
      resolution.root_cursor = static_cast<int>(i);
      resolution.target_in_root_commands = true;
      resolution.resolved = true;
      resolution.relocates_root_frame = true;
      break;
    }
  }
  return resolution;
}

// ===========================================================================
// Random
// ===========================================================================
double random_roll_from_rand15(uint32_t rand_value) {
  const uint32_t rand15 = rand_value & kRandomRollMask;
  double roll = static_cast<double>(rand15) * kRandomRollScale;
  if (!(roll > 0.0)) {
    roll = 0.0;
  }
  if (roll > 1.0) {
    roll = 1.0;
  }
  return roll;
}

float candidate_weight(const Export& candidate, bool candidate_present) {
  if (!candidate_present) {
    return 0.0f;
  }
  if (!candidate.has_property("Weight")) {
    // Weight ctor 0x14448f210: Weight (+0x80) = 1.0f.
    return kWeightCtorDefault;
  }
  const Json* value = candidate.property("Weight");
  if (value == nullptr || !value->is_number()) {
    return 0.0f;
  }
  const double raw = value->as_double();
  if (!std::isfinite(raw) || !(raw > 0.0)) {
    return 0.0f;
  }
  const float as_float = static_cast<float>(raw);
  if (!std::isfinite(as_float) || !(as_float > 0.0f)) {
    return 0.0f;
  }
  return as_float;
}

float command_weight_property(const Export& command) {
  const Json* value = command.property("Weight");
  if (value == nullptr) {
    return kWeightCtorDefault;
  }
  if (!value->is_number()) {
    return 0.0f;
  }
  return static_cast<float>(value->as_double());
}

RandomSelection execute_random(const Export& command, const Script& script,
                               uint32_t rand_value) {
  RandomSelection selection;
  const std::vector<int> candidate_refs =
      property_refs(command, "Candidates");
  selection.candidates.reserve(candidate_refs.size());
  for (int candidate_ref : candidate_refs) {
    RandomCandidateInfo info;
    info.export_index = candidate_ref;
    const Export* candidate = script.find_export(candidate_ref);
    info.present = candidate != nullptr;
    if (candidate != nullptr) {
      info.class_name = candidate->class_name;
      info.raw_weight = candidate->has_property("Weight")
                            ? command_weight_property(*candidate)
                            : kWeightCtorDefault;
      info.weight = static_cast<double>(candidate_weight(*candidate, true));
    }
    selection.total_weight += info.weight;
    selection.candidates.push_back(std::move(info));
  }

  selection.rand15 = rand_value & kRandomRollMask;
  selection.raw_roll =
      static_cast<double>(selection.rand15) * kRandomRollScale;
  selection.roll = random_roll_from_rand15(rand_value);
  selection.roll_clamped = (selection.roll != selection.raw_roll);

  if (selection.candidates.empty() || !(selection.total_weight > 0.0)) {
    return selection;
  }

  int pick = -1;
  double cumulative = 0.0;
  const double target = selection.roll * selection.total_weight;
  for (std::size_t i = 0; i < selection.candidates.size(); ++i) {
    const double weight = selection.candidates[i].weight;
    if (!(weight > 0.0)) {
      continue;
    }
    pick = static_cast<int>(i);
    cumulative += weight;
    if (target < cumulative) {
      break;
    }
  }
  if (pick < 0) {
    return selection;
  }

  const RandomCandidateInfo& selected =
      selection.candidates[static_cast<std::size_t>(pick)];
  selection.selected = true;
  selection.execute_return = true;
  selection.frame_pushed = true;
  selection.frame_key = "SelectedCandidate";
  selection.selected_ordinal = pick;
  selection.selected_export_index = selected.export_index;
  selection.selected_weight = selected.weight;
  selection.selected_candidate_array = {selected.export_index};
  selection.frame_commands = {selected.export_index};
  if (const Export* selected_export = script.find_export(selected.export_index);
      selected_export != nullptr) {
    selection.selected_weight_commands =
        property_refs(*selected_export, "Commands");
  }
  return selection;
}

// ===========================================================================
// Case / Weight shared Execute
// ===========================================================================
CommandsFrameRequest execute_case_or_weight(const Export& command) {
  CommandsFrameRequest request;
  request.execute_return = true;
  request.frame_property = "Commands";
  request.frame_push_requested = true;
  request.conditions_evaluated = false;
  request.weight_read = false;
  request.commands = property_refs(command, "Commands");
  return request;
}

// ===========================================================================
// Wait
// ===========================================================================
WaitExecution execute_wait(const Export& command, bool ctx_present,
                           bool ctx_aborting) {
  WaitExecution execution;
  execution.execute_return = true;
  execution.wait_flag_set = true;
  execution.timer_scheduled = true;
  execution.reads_max_wait_seconds = false;
  // Execute 0x14448f1f0 loads the float at cmd+0x80; the decoded FloatProperty
  // is narrowed to float32 to mirror the native field.
  execution.seconds =
      static_cast<float>(property_number(command, "Seconds", 0.0));
  execution.forced_zero_by_aborting = ctx_present && ctx_aborting;
  execution.clamped_negative = execution.seconds < 0.0f;
  if (execution.forced_zero_by_aborting || execution.clamped_negative) {
    execution.scheduled_delay = 0.0;
  } else {
    execution.scheduled_delay = static_cast<double>(execution.seconds);
  }
  return execution;
}

}  // namespace recovered
}  // namespace story
}  // namespace dg
