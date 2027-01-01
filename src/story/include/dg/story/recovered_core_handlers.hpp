// Recovered p09 core EventScript command semantics (task p17 helper slice, agent-27).
//
// Self-contained, host-testable encodings of the p09-recovered native behaviour
// for the command classes that the clean-room host VM (src/story/src/vm.cpp)
// previously approximated or left unknown:
//
//   * BP_ChobiCommand_AddCoinBattleWin_C / HideCoinUI_C /
//     HideSelectGlassGuide_C / ShowSelectGlassGuide_C
//       - cooked Blueprint ubergraphs decoded from Kismet bytecode; dispatched
//         through inherited base slot84 thunk 0x144486700 -> helper
//         0x1444807a0 -> ProcessEvent slot74 0x1414cf160; the leaf returns 1.
//   * CBS_Command_RunScript (Execute 0x14448eb60, resolve 0x144484390,
//     frame_push 0x144486e60, nested_run 0x14448a790)
//       - missing / not-compiled diagnostics, recursion guards, nested depth
//         limit, target command copy into SubCommands, returns 1 only on
//         success (frame pushed); rejects return 0 and push NO frame so the
//         containing script continues through post_exec 0x14448a1d0.
//   * CBS_Command_Jump (Execute 0x14448e4d0, jump_register 0x14448aa80,
//     post_exec jump handler 0x144488c50)
//       - Execute always returns 0; ctx+0xb8 is registered when the context
//         weakptr at cmd+0x30 resolves; the jump handler relocates the root
//         frame cursor to the top-level target selected by TargetPath[0].Index.
//   * CBS_Command_Random (Execute 0x14448e6b0, ctor 0x14448e5d0)
//       - exact weighted candidate selection with Weight ctor default 1.0f,
//         roll = (rand() & 0x7fff) * 3.051851e-05 clamped to [0,1], positive
//         finite weights only, SelectedCandidate reset/append/frame push, and
//         AL = 1 when a candidate was selected else AL = 0.
//   * CBS_Command_Case / CBS_Command_Weight shared Execute 0x14448e150
//       - unconditionally frame_push on FName "Commands" and returns 1; reads
//         no Weight value and evaluates no Conditions (Switch 0x14448f070
//         evaluates each Case's Conditions array).
//   * CBS_Command_Wait (Execute 0x14448f1f0, wait_helper 0x144486710, ctor
//     0x14448f1b0)
//       - reads only the float32 Seconds at cmd+0x80 (default 0.0f), sets the
//         wait flag cmd+0x4d, forces delay 0 when ctx+0x135 (aborting) is set,
//         clamps negative delays to 0 and returns 1.
//
// Evidence: docs/gameplay/eventscript_vm_recovered.md and
// analysis/gameplay/eventscript_vm_recovered.json (p09, exe image base
// 0x140000000) plus the decoded corpus analysis/gameplay/event_scripts_decoded.json.
//
// The module is deliberately additive: the owner of p17 integrates these
// functions into ScriptVm / command dispatch. No existing VM file is modified.
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <string>
#include <string_view>
#include <vector>

#include "dg/story/script.hpp"

namespace dg {
namespace story {
namespace recovered {

// ===========================================================================
// Shared execute contract
// ===========================================================================
// Native pump 0x14448b2d0:
//   Execute returns bool in AL (slot84).
//   AL == 0 -> pump calls post_exec 0x14448a1d0; the command completes and the
//              containing frame advances (post_exec also consumes a pending
//              Jump at ctx+0xb8 via jump_handler 0x144488c50).
//   AL != 0 -> pump sets state = 1 (active) when a nested frame was pushed
//              (ctx+0x133 == 1), otherwise state = 2 (waiting) with a callback
//              entry for async completion (Wait timer callback 0x144486980 or
//              BP CBS_Command:FinishExecute).
// `execute_return` fields below mirror the raw AL value; `frame_pushed`
// mirrors whether the handler pushed a nested command frame.

// ===========================================================================
// Constants with exe evidence
// ===========================================================================
// rand() & 0x7fff multiplied by the double constant materialized from float32
// 0x38000100 (3.0518509447574615e-05 ~= 3.051851e-05); 32767 * scale =
// 0.9999999990686774. The same constant is used by CBS_Condition_Random.
inline constexpr uint32_t kRandomRollMask = 0x7fffu;
inline constexpr double kRandomRollScale = 3.0518509447574615e-05;

// Weight ctor 0x14448f210: mov dword [rbx+0x80], 0x3f800000 (1.0f); all 475
// decoded Weight exports omit Weight, so the ctor default applies.
inline constexpr float kWeightCtorDefault = 1.0f;

// Wait ctor 0x14448f1b0: zeroes +0x80 (Seconds default 0.0f).
inline constexpr float kWaitCtorDefaultSeconds = 0.0f;

// RunScript nested-depth limit: 0x14448eb60..0x14448edb6 reads
// [uclass+0x118]->[cdo+0xa8] from /Script/ChobiScript.CBS_Settings; the cooked
// setting is MaxNestedScriptDepth=8 in DefaultGame.ini
// (analysis/metadata/engine.json
// configs.default_game_ini.chobi_script_settings.MaxNestedScriptDepth).
// The format string is "the nested script depth limit of %d was reached"
// (0x14756c4a0). Host callers may override it in RunScriptState.
inline constexpr std::size_t kRunScriptNestedDepthLimit = 8;

// ===========================================================================
// Blueprint command classes (decoded Kismet ubergraphs)
// ===========================================================================
enum class BpWidgetAction {
  None,
  PopCoinUI,
  OutCoinUI,
  StartIn,
  StartOut,
};

const char* bp_widget_action_name(BpWidgetAction action);

struct BpStep {
  int pc = -1;
  const char* op = "";
  bool latent_resume = false;
};

struct BpProgram {
  const char* class_name = "";
  const char* package_short = "";
  int entry_offset = -1;
  int ubergraph_expr_count = 0;
  const char* parent_execute_call = "";
  const char* finish_call = "";
  bool array_is_not_empty_guard = false;
  bool unguarded_array_get = false;
  const char* widget_class = "";
  BpWidgetAction widget_action = BpWidgetAction::None;
  const char* select_glass_property = "";
  bool has_latent_delay = false;
  float delay_seconds = 0.0f;
  int delay_linkage = -1;
  int delay_uid = 0;
  const char* delay_execution_function = "";
  const char* world_subsystem = "";
  const char* game_instance_subsystem = "";
  const char* reward_method = "";
  const char* add_coin_method = "";
  // Steps follow the p09 dossier table (analysis/gameplay/eventscript_vm_recovered.json
  // bp_resolution.resolved[class].steps). Raw Kismet (doc section 7.2) also
  // contains unconditional jump-to-Return instructions merged out of that CFG
  // table: pc 20 in HideCoinUI and pc 20/pc 281 in Hide/ShowSelectGlassGuide.
  // execute_bp_program emits those raw pcs in executed_pcs.
  std::vector<BpStep> steps;
  std::vector<const char*> call_sequence;
};

// The 4 BP command classes instantiated in the 126 shipped scripts. The two
// unused cooked letterbox packages (ShowLetterBox_C / HideLetterBox_C, 0
// shipped exports) are documented in p09 but outside this 4-class slice.
const std::vector<BpProgram>& bp_programs();
const BpProgram* find_bp_program(std::string_view class_name);

enum class BpEventKind {
  ParentExecute,
  ResetFoundWidgets,
  GetAllWidgetsOfClass,
  ArrayIsNotEmpty,
  ArrayGet,
  ArrayGetOutOfBounds,
  Branch,
  WidgetAction,
  WidgetActionSkipped,
  DelayScheduled,
  Jump,
  GetWorldSubsystem,
  CalcVictoryCoinReward,
  GetGameInstanceSubsystem,
  AddCoin,
  ParentFinishExecute,
  PopExecutionFlow,
  Return,
};

const char* bp_event_kind_name(BpEventKind kind);

struct BpEvent {
  BpEventKind kind = BpEventKind::Return;
  int pc = -1;
  bool latent_resume = false;
  std::string detail;
};

struct BpExecutionContext {
  // Results of WidgetBlueprintLibrary:GetAllWidgetsOfClass(self, FoundWidgets,
  // WB_MainGame_C, true). Only element 0 is ever read.
  int main_game_widget_count = 0;
  // WB_MainGame_C[0].SelectGlassGuide (instance object property) non-null.
  bool select_glass_guide_valid = true;
  // SubsystemBlueprintLibrary lookups during the AddCoin latent resume.
  bool world_subsystem_available = true;
  bool game_instance_subsystem_available = true;
  // Return value of BCS_MainGameSubsystem::CalcVictoryCoinReward().
  int64_t victory_coin_reward = 0;
};

struct BpExecutionResult {
  bool known_class = false;
  const BpProgram* program = nullptr;
  // slot84 0x144486700 leaf calls helper 0x1444807a0 and returns 1.
  bool execute_return = false;
  bool parent_execute_called = false;
  bool parent_finish_execute_called = false;
  bool array_is_not_empty_guarded = false;
  bool array_is_not_empty = false;
  bool array_get_unguarded = false;
  bool array_get_out_of_bounds = false;
  bool widget_action_invoked = false;
  BpWidgetAction widget_action = BpWidgetAction::None;
  bool select_glass_property_read = false;
  bool select_glass_property_valid = false;
  bool latent_delay_scheduled = false;
  double delay_seconds = 0.0;
  int delay_linkage = -1;
  bool latent_resume_ran = false;
  int latent_resume_pc = -1;
  bool world_subsystem_resolved = false;
  bool game_instance_subsystem_resolved = false;
  bool reward_computed = false;
  int64_t reward = 0;
  bool add_coin_invoked = false;
  int64_t coin_balance_delta = 0;
  // True when the whole program (including FinishExecute) runs in the initial
  // Execute call. False when KismetSystemLibrary:Delay suspends the ubergraph
  // until the latent resume at pc 26 (AddCoinBattleWin only).
  bool completes_synchronously = false;
  // Bytecode pcs executed on the synchronous path and (for AddCoinBattleWin)
  // on the latent-resume path. The latent path only runs after delay_seconds
  // elapsed natively; this result models the full program in one call.
  std::vector<int> executed_pcs;
  std::vector<int> latent_pcs;
  std::vector<BpEvent> events;
};

// Executes a decoded BP ubergraph program against host widget/subsystem state.
// Unknown classes return known_class=false, execute_return=false, no events.
// For AddCoinBattleWin the latent continuation is modelled in the same result
// after the Delay event; callers scheduling a timer should apply the events
// with latent_resume=true (and reward/add_coin fields) when 0.5 s elapses.
BpExecutionResult execute_bp_program(
    std::string_view class_name,
    const BpExecutionContext& context = BpExecutionContext{});

// ===========================================================================
// CBS_Command_RunScript (Execute 0x14448eb60)
// ===========================================================================
inline constexpr const char* kRunScriptDiagnosticAssetUnresolved =
    "the script asset could not be resolved";
inline constexpr const char* kRunScriptDiagnosticNotCompiledPrefix =
    "the target script is not compiled: ";
inline constexpr const char* kRunScriptDiagnosticRecursiveCaller =
    "the target script is already running further up the call chain";
inline constexpr const char* kRunScriptDiagnosticRecursiveOrigin =
    "the target script is the one that started this run";
inline constexpr const char* kRunScriptDiagnosticDepthLimitFmt =
    "the nested script depth limit of %d was reached";

inline constexpr const char* kRunScriptVaAssetUnresolved = "0x14756c310";
inline constexpr const char* kRunScriptVaNotCompiled = "0x14756c360";
inline constexpr const char* kRunScriptVaRecursiveCaller = "0x14756c3b0";
inline constexpr const char* kRunScriptVaRecursiveOrigin = "0x14756c430";
inline constexpr const char* kRunScriptVaDepthLimit = "0x14756c4a0";

enum class RunScriptLookup {
  NotFound,     // asset weakptr resolves null -> "the script asset could not be resolved"
  NotCompiled,  // asset exists but carries no compiled script -> "the target script is not compiled: %s"
  Compiled,     // compiled target available
};

struct RunScriptTarget {
  RunScriptLookup lookup = RunScriptLookup::NotFound;
  std::string asset_path;  // canonical asset path (no .ExportName suffix)
  std::string export_name;
  std::vector<int> commands;  // compiled target commands copied to SubCommands
  int asset_version = 0;      // asset version stored at cmd+0xc8
  int asset_timestamp = 0;    // timestamp stored at cmd+0xd0 (not in decoded JSON)
};

// Native order: asset resolve 0x144484390 -> null/not-compiled diagnostics ->
// recursion check against the active call chain (0x14447c740 / 0x14447c820) ->
// nested depth limit -> copy asset command array into cmd+0x90/+0x98/+0x9c,
// store asset version/timestamp/ctx, frame_push on FName "SubCommands"
// (0x147560120), return 1.
using RunScriptResolver = std::function<RunScriptTarget(
    std::string_view raw_path, std::string_view asset_path)>;

struct RunScriptState {
  // Active script asset paths, outermost root first. call_chain[0] is the
  // script that started this run; later entries are nested RunScript frames
  // further up the call chain. Entries are compared with normalize_script_path.
  std::vector<std::string> call_chain;
  // Host-configured nested depth limit (see kRunScriptNestedDepthLimit).
  std::size_t nested_depth_limit = kRunScriptNestedDepthLimit;
};

enum class RunScriptStatus {
  Resolved,
  AssetUnresolved,
  NotCompiled,
  RecursiveOrigin,
  RecursiveCaller,
  NestedDepthLimit,
};

const char* run_script_status_name(RunScriptStatus status);

struct RunScriptDecision {
  RunScriptStatus status = RunScriptStatus::AssetUnresolved;
  // AL returned by Execute 0x14448eb60: 1 only for Resolved.
  bool execute_return = false;
  // True only for Resolved (frame_push on SubCommands).
  bool frame_pushed = false;
  // FName "SubCommands" (0x147560120) resolved by frame_push on success.
  std::string frame_property;
  // Native stores the active ctx weakptr at cmd+0xc0 on success.
  bool context_bound = false;
  bool sub_commands_copied = false;
  // True for every rejection: Execute returns 0, pump calls post_exec
  // 0x14448a1d0 and the next command of the containing frame runs (no fault,
  // no frame pushed). False for Resolved (target frame runs first).
  bool parent_continues_immediately = true;
  std::string raw_target_path;
  std::string target_asset_path;
  std::string target_export_name;
  // Exact native log string (empty on success). For NotCompiled, p09
  // recovered the literal/format "the target script is not compiled: %s" at
  // 0x14756c360 but not which field fills %s; this model inserts the decoded
  // raw target path.
  std::string diagnostic;
  const char* diagnostic_va = "";
  // CS_EVENT_060_00 must never be substituted with sibling CS_EVENT_060_01.
  // Always false; asserted by tests for the real missing target.
  bool aliased_to_sibling = false;
  std::vector<int> sub_commands;
  int asset_version = 0;
  int asset_timestamp = 0;
  std::size_t nested_depth = 0;
  std::size_t nested_depth_limit = 0;
};

std::string run_script_raw_target_path(const Export& command);
std::string run_script_asset_path(std::string_view raw_target_path);
std::string run_script_export_name(std::string_view raw_target_path);

// Exact normalized asset-path lookup in a decoded ScriptLibrary. Does not use
// the ScriptLibrary basename fallback alias.
const Script* find_script_exact(const ScriptLibrary& library,
                                std::string_view asset_path);

// Root export "Commands" array (== execution_order_export_indices for all 126
// decoded assets). Empty when the root or its Commands property is absent.
std::vector<int> script_root_commands(const Script& script);

// Resolver target for a decoded library: exact asset match -> Compiled, else
// NotFound. A package missing from the 126 decoded assets is NotFound (the
// native asset_resolve 0x144484390 returns null); sibling packages are never
// substituted.
RunScriptTarget make_library_run_script_target(const ScriptLibrary& library,
                                               std::string_view raw_path,
                                               std::string_view asset_path);

RunScriptDecision evaluate_run_script(const Export& command,
                                      const RunScriptState& state,
                                      const RunScriptResolver& resolver);

RunScriptDecision evaluate_run_script(const Export& command,
                                      const ScriptLibrary& library,
                                      const RunScriptState& state);

RunScriptState run_script_state(
    std::vector<std::string> call_chain,
    std::size_t nested_depth_limit = kRunScriptNestedDepthLimit);

// ===========================================================================
// CBS_Command_Jump (Execute 0x14448e4d0, jump_register 0x14448aa80,
// post_exec jump handler 0x144488c50)
// ===========================================================================
struct JumpTargetPathEntry {
  std::string section = "None";
  int index = -1;
};

struct JumpData {
  std::string label;  // Label @+0x80, ctor default FName None ("")
  std::vector<JumpTargetPathEntry> target_path;  // TargetPath @+0x88, default []
  bool backward = false;  // bBackward @+0x98, ctor default false
};

JumpData parse_jump(const Export& command);

struct JumpExecuteResult {
  // Execute 0x14448e4d0 always returns 0 (AL=0 -> pump calls post_exec).
  bool execute_return = false;
  bool ctx_present = false;
  // jump_register 0x14448aa80 stored cmd at ctx+0xb8 (only when ctx resolves).
  bool registered = false;
  JumpData jump;
};

JumpExecuteResult execute_jump(const Export& command, bool ctx_present);

struct JumpResolution {
  bool execute_return = false;  // always false
  bool registered = false;
  bool resolved = false;
  JumpData jump;
  int target_execution_index = -1;  // TargetPath[0].Index into execution_order
  int target_export_index = -1;     // script.execution_order[target_execution_index]
  int root_cursor = -1;             // position of target export in root Commands
  bool target_in_root_commands = false;
  bool backward = false;            // explicit bBackward property value
  bool relocates_root_frame = false;
  std::vector<int> root_commands;
};

// Models jump_register + post_exec jump_handler relocation. The target is the
// top-level command at execution_order[TargetPath[0].Index]; the root frame
// cursor is relocated to that command in the root Commands array (all 65
// decoded Jump exports resolve this way). Missing/invalid TargetPath or a
// target outside the root Commands array leaves resolved=false. Assumes the
// caller's VM has validated the jump_register gates at 0x14448aa80
// (ctx+0xc8==cmd, generation at cmd+0x40, ctx state not 3/4, sequence
// ctx+0x118); ctx_present models whether cmd+0x30 weakly resolves a context.
// On success jump_handler unwinds nested frames/callbacks and installs the
// relocated root frame (modelled by relocates_root_frame).
JumpResolution resolve_jump(const Export& command, const Script& script,
                            bool ctx_present = true);

// ===========================================================================
// CBS_Command_Random (Execute 0x14448e6b0, ctor 0x14448e5d0)
// ===========================================================================
// Masks rand_value to 15 bits (rand() & 0x7fff), multiplies by
// kRandomRollScale and clamps the result to [0,1].
double random_roll_from_rand15(uint32_t rand_value);

// Weight property of a candidate Weight command: ctor default 1.0f when the
// property is omitted; invalid/negative/zero/non-finite values sanitize to 0.
float candidate_weight(const Export& candidate, bool candidate_present = true);

// Raw float32 Weight accessor for Weight commands (default 1.0f when omitted).
float command_weight_property(const Export& command);

struct RandomCandidateInfo {
  int export_index = -1;
  bool present = false;
  std::string class_name;
  float raw_weight = 0.0f;
  double weight = 0.0;  // sanitized positive finite weight, else 0.0
};

struct RandomSelection {
  bool execute_return = false;  // mov bl,1 at 0x14448e99a if selected else xor bl,bl
  bool selected = false;
  bool frame_pushed = false;
  // FName SelectedCandidate (0x14755f980) when selected; empty otherwise.
  std::string frame_key;
  int selected_ordinal = -1;
  int selected_export_index = -1;
  double selected_weight = 0.0;
  double total_weight = 0.0;
  uint32_t rand15 = 0;
  double raw_roll = 0.0;
  double roll = 0.0;
  bool roll_clamped = false;
  std::vector<RandomCandidateInfo> candidates;
  // Native reset (+0x90/+0x98/+0x9c) then append of the selected candidate.
  // Empty when no candidate was selected (array is not touched then).
  std::vector<int> selected_candidate_array;
  // Frame commands pushed on SelectedCandidate: the selected Weight command.
  std::vector<int> frame_commands;
  // Commands property of the selected Weight command (next nested frame).
  std::vector<int> selected_weight_commands;
};

RandomSelection execute_random(const Export& command, const Script& script,
                               uint32_t rand_value);

// ===========================================================================
// CBS_Command_Case / CBS_Command_Weight shared Execute 0x14448e150
// ===========================================================================
struct CommandsFrameRequest {
  // AL = 1 unconditionally after frame_push(cmd, FName "Commands").
  bool execute_return = true;
  // FName resolved via 0x141303e40 from FName "Commands" (0x14755b250).
  std::string frame_property;
  bool frame_push_requested = true;
  // Execute evaluates no conditions (Switch 0x14448f070 does that) and reads
  // no Weight value (0x14448e150 is only 56 bytes).
  bool conditions_evaluated = false;
  bool weight_read = false;
  std::vector<int> commands;  // resolved Commands property refs (may be empty)
};

CommandsFrameRequest execute_case_or_weight(const Export& command);

// ===========================================================================
// CBS_Command_Wait (Execute 0x14448f1f0, wait_helper 0x144486710, ctor
// 0x14448f1b0)
// ===========================================================================
struct WaitExecution {
  bool execute_return = true;  // 0x14448f1f0 returns 1
  bool wait_flag_set = true;   // wait_helper sets cmd+0x4d = 1
  // Float32 Seconds at cmd+0x80 (ctor default 0.0f). Wait never falls back to
  // MaxWaitSeconds.
  float seconds = 0.0f;
  double scheduled_delay = 0.0;  // delay passed to wait_helper after clamping
  bool clamped_negative = false;
  // ctx+0x135 (aborting) forces the delivered delay to 0.
  bool forced_zero_by_aborting = false;
  bool timer_scheduled = true;
  bool reads_max_wait_seconds = false;
};

WaitExecution execute_wait(const Export& command, bool ctx_present = true,
                           bool ctx_aborting = false);

}  // namespace recovered
}  // namespace story
}  // namespace dg
