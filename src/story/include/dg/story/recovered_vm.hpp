// Standalone host-testable EventScript VM recovered from the p09 dossier
// (task p17, helper agent-29). This module is additive: it does not modify the
// clean-room ScriptVm in vm.hpp/vm.cpp and it is driven by the generated
// p09 contract table (recovered_vm_table.inc).
//
// Recovered execution model (analysis/gameplay/eventscript_vm_recovered.json):
//   * pump dispatches each command through vtable slot 84 Execute(cmd). False/0
//     completes synchronously via post_exec 0x14448a1d0 (which consumes a pending
//     Jump target at ctx+0xb8 through jump_handler 0x144488c50); True/1 yields
//     to state waiting(2) and queues an async callback unless the handler pushed
//     a nested frame (ctx+0x133==1), in which case the VM stays active(1).
//   * frames execute commands from the current script or from a pushed command
//     array (If Then/Else, Switch case, Random candidate, RunScript target,
//     Jump relocation).
//   * conditions wrap Evaluate (cond+0x2c ctx) and XOR bNegate at cond+0x28
//     (cond_wrap 0x144486ff0, cond_eval 0x144480730).
//   * all 173 command classes and 53 condition classes are resolved through the
//     generated contract table; unknown classes fail loudly (no silent
//     diagnostic-and-continue default).
//   * the 12 CBS commands / 7 CBS conditions implement the recovered exact
//     semantics; the 4 BP_* commands dispatch through their decoded ubergraph
//     entry and return 1 from the inherited base thunk; remaining native BCS
//     game-effect handlers follow their recovered AL return-contract class
//     (returns_false completes synchronously; void/dynamic classes yield under
//     the documented deterministic structural policy and auto-resume).
#pragma once

#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <deque>
#include <functional>
#include <map>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "dg/story/recovered_cbs_control.hpp"
#include "dg/story/script.hpp"

namespace dg {
namespace story {
namespace recovered_vm {

// Schema id of the p09 dossier consumed by tools/gameplay/gen_recovered_vm_table.py.
inline constexpr const char* kRecoveredContractSchema =
    "dgps4.eventscript_vm_recovered/1";

struct CommandContract {
  const char* name;
  const char* family;
  const char* kind;
  const char* category;
  const char* event_kind;
  const char* execute_va;   // recovered native Execute VA; empty for BP classes
  const char* slot84_va;    // recovered vtable slot 84 target / BP base thunk
  const char* return_class; // recovered AL return-contract class
  bool curated;
  bool schema_mapped;
  int schema_properties;    // total schema properties (incl. inherited)
  int own_properties;       // non-inherited schema properties
  int bp_entry_offset;      // BP ubergraph entry offset, -1 for native commands
  int bp_steps;             // decoded BP ubergraph expression steps, 0 for native
  int bp_latent_resume_pc;  // first latent resume bytecode pc, -1 when none
};

struct ConditionContract {
  const char* name;
  const char* family;
  const char* kind;
  const char* evaluate_va;
  const char* slot84_va;
  const char* return_class;
  bool curated;
  bool schema_mapped;
  int schema_properties;
  int decoded_exports;      // decoded instances across the 126-script corpus
};

enum class DefaultKind { Bool, Int, Float, String, EmptyArray, Null, Other };

struct CtorDefault {
  const char* class_name;
  const char* property;
  const char* offset;
  const char* encoding;
  DefaultKind kind;
  bool bool_value;
  int64_t int_value;
  double float_value;
  const char* string_value;
};

template <typename T>
struct ContractRange {
  const T* data = nullptr;
  std::size_t size = 0;
  const T* begin() const { return data; }
  const T* end() const { return data + size; }
  bool empty() const { return size == 0; }
  const T& operator[](std::size_t index) const { return data[index]; }
};

ContractRange<CommandContract> command_contracts();
ContractRange<ConditionContract> condition_contracts();
ContractRange<CtorDefault> ctor_defaults();
const CommandContract* find_command_contract(std::string_view class_name);
const ConditionContract* find_condition_contract(std::string_view class_name);
const CtorDefault* find_ctor_default(std::string_view class_name,
                                     std::string_view property);

enum class VmState : int {
  Idle = 0,
  Active = 1,
  Waiting = 2,
  Aborting = 3,
  Stopped = 4,
};

enum class ConditionPolicy { AllFalse, AllTrue };
enum class NativeYieldPolicy { Classify, Yield, Complete };

class RecoveredVm;

struct VmConfig {
  ConditionPolicy condition_policy = ConditionPolicy::AllFalse;
  NativeYieldPolicy native_yield_policy = NativeYieldPolicy::Classify;
  // Random / CBS_Condition_Random call rand() (IAT 0x1468f2e28) and mask the
  // 32-bit result with 0x7fff. Tests inject a deterministic source; production
  // uses the C runtime rand().
  std::function<int()> rand_source = []() { return std::rand(); };
  std::optional<Json> args;
  int result_index = 0;
  std::string result_tag = "None";
  int max_ticks = 20000;
  bool auto_resume = true;
  // 0x14448eb60..0x14448ed94: nested script depth limit read from the CBS
  // settings class-default object: 0x14448ed68 loads [uclass+0x118] (CDO via
  // 0x14447a580) then dword [cdo+0xa8]. The cooked setting is
  // [/Script/ChobiScript.CBS_Settings] MaxNestedScriptDepth=8
  // (analysis/metadata/engine.json configs.default_game_ini.
  // chobi_script_settings.MaxNestedScriptDepth, extracted from the original
  // DefaultGame.ini by tools/analyze_engine_metadata.py). Negative values are
  // clamped to 0 by cmovs r8d,r12d and therefore reject every RunScript.
  int nested_script_depth_limit = 8;
  // wait_helper 0x14448675e calls [cmd->vtable+0x170] to obtain the timer
  // manager. When the manager is present the normal timer paths are used
  // (0x144485d00 / 0x144485fc0); when absent the 0x1444867f4 slow path
  // allocates a 0x28-byte closure (0x141166460, callback 0x144486cf0).
  bool wait_timer_manager_available = true;

  // Optional host hooks. condition_resolver runs before the CBS/BCS raw
  // evaluation and returns the final wrapped result directly (it bypasses
  // bNegate, mirroring the p09 reference model override hook).
  // bcs_condition_resolver runs inside the raw BCS evaluation before the
  // all_false/all_true policy; the outer wrapper still XORs bNegate.
  std::function<std::optional<bool>(std::string_view, const Export&, RecoveredVm&)>
      condition_resolver;
  std::function<std::optional<bool>(std::string_view, const Export&, RecoveredVm&)>
      bcs_condition_resolver;
  // 0x144487d30 compiled-cache state of the RunScript target: 4 = the compiled
  // command cache is current; <=0 = never compiled; >0 and != 4 = stale.
  // Host substitute: decoded library scripts are treated as compiled (4)
  // unless a test injects another state.
  std::function<int(std::string_view)> script_compile_state =
      [](std::string_view) { return 4; };
  // 0x14448da90 CallFunction environment hook (active context, target object,
  // UFunction metadata and argument converter, see cbs_command_call_function_execute).
  std::function<recovered::CallFunctionEnvironment(
      const std::string& function_name, const Json* args, RecoveredVm&)>
      call_function_env;
};

struct Frame {
  std::string asset_path;
  std::vector<int> commands;
  std::size_t cursor = 0;
  std::string kind = "root";

  Frame() = default;
  Frame(std::string asset, std::vector<int> cmds, std::size_t cursor_position = 0,
        std::string frame_kind = "root")
      : asset_path(std::move(asset)),
        commands(std::move(cmds)),
        cursor(cursor_position),
        kind(std::move(frame_kind)) {}
};

struct RuntimeCommand {
  std::string asset_path;
  int export_index = -1;
  std::string class_name;
  const Export* export_value = nullptr;
  int generation = 0;
  int sequence = 0;
  std::size_t frame_index = 0;
  int finished = 0;
  int wait_flag = 0;
  // CBS_Command_Wait loads float Seconds at cmd+0x80 and passes it as float32
  // to wait_helper 0x144486710.
  float wait_seconds = 0.0f;
  // wait_helper side effects (0x144486310 cmd_init + 0x144486710 wait_helper):
  float wait_delay_seconds = 0.0f;   // elapsed delay passed to the timer (0 if aborted)
  bool wait_aborted = false;         // ctx+0x135 nonzero forced delay 0
  bool wait_timer_allocated = false; // null timer-manager path allocated 0x28B closure
  bool wait_callback_registered = false; // 0x144486980 / 0x144486cf0 callback scheduled
  std::vector<int> selected_case;
  std::vector<int> selected_candidate;
  std::vector<int> sub_commands;
  bool has_run_script_version = false;
  int64_t run_script_version = 0;
  bool ctx_bound = false;
};

struct PendingCallback {
  RuntimeCommand* cmd = nullptr;
  int generation = 0;
  int sequence = 0;
};

struct Diagnostic {
  int tick = 0;
  std::string command;
  std::string source_asset;
  int export_index = -1;
  std::string target_path;
  std::string target_asset;
  std::string reason;
  std::string string_va;
  int return_value = 0;
  bool frame_pushed = false;
};

struct BpExecution {
  std::string class_name;
  std::string asset_path;
  int export_index = -1;
  int entry_offset = -1;
  int step_count = 0;
  int latent_resume_pc = -1;
};

struct RunEvent {
  int tick = 0;
  std::string kind;          // command_enter | run_script | call_function
  std::string class_name;    // command_enter only
  std::string asset_path;    // source asset for command_enter/run_script/call
  int export_index = -1;
  std::string target_asset;  // run_script only
  std::string function_name; // call_function only
  int args_count = 0;        // call_function only
  bool frame_pushed = false; // run_script only
};

struct ConditionResult {
  bool value = false;
  const Export* export_value = nullptr;
};

struct SwitchMatchResult {
  int ret = 0;
  bool matched = false;
};

class RecoveredVm {
 public:
  explicit RecoveredVm(const ScriptLibrary& library, VmConfig config = {});
  RecoveredVm(const RecoveredVm&) = delete;
  RecoveredVm& operator=(const RecoveredVm&) = delete;

  // Mirrors the p09 reference VM API: start requires VmState::Idle and a
  // decoded script asset path; returns the loop status.
  std::string start(std::string_view asset_path);
  std::string loop();
  void stop_run(bool forced = false);
  void pump();
  bool post_exec(RuntimeCommand& cmd);
  // 0x144488c50: consumes and clears the pending ctx+0xb8 target, validates
  // generation/state, then relocates through relocate_jump_target().
  bool jump_handler(const RuntimeCommand& cmd);
  // 0x14448aa80(ctx, cmd): registers ctx+0xb8 = cmd only when ctx+0xc8 == cmd,
  // ctx generation == cmd+0x40, ctx state is not 3/4 and ctx+0x118 == cmd+0x44.
  bool jump_register(RuntimeCommand& cmd);
  bool abort();

  static bool compare_op(int op, double lhs, double rhs);
  static int compare_op_code(const Export& export_value, std::string_view key,
                             int fallback = 0);

  ConditionResult evaluate_condition_export(std::string_view asset_path,
                                            int export_index);
  bool eval_condition_refs(std::string_view asset_path,
                           const std::vector<int>& refs);
  bool cond_array(std::string_view asset_path, const std::vector<int>& refs);
  SwitchMatchResult switch_case_match(std::string_view asset_path,
                                      int case_export_index);
  bool execute_command(RuntimeCommand& cmd);

  VmState state() const { return state_; }
  int generation() const { return generation_; }
  int sequence() const { return sequence_; }
  int ticks() const { return ticks_; }
  const std::string& status() const { return status_; }
  const std::string& error() const { return error_; }
  bool has_error() const { return !error_.empty(); }
  const VmConfig& config() const { return config_; }
  const std::vector<Frame>& frames() const { return frames_; }
  const std::vector<PendingCallback>& callbacks() const { return callbacks_; }
  RuntimeCommand* current_command() { return current_cmd_; }
  const RuntimeCommand* current_command() const { return current_cmd_; }
  const RuntimeCommand* last_command() const { return last_cmd_; }
  const std::deque<RuntimeCommand>& commands() const { return command_pool_; }
  const std::vector<std::string>& dispatched_commands() const {
    return dispatched_commands_;
  }
  const std::vector<std::string>& dispatched_conditions() const {
    return dispatched_conditions_;
  }
  const std::vector<Diagnostic>& diagnostics() const { return diagnostics_; }
  const std::vector<BpExecution>& bp_executions() const {
    return bp_executions_;
  }
  const std::vector<RunEvent>& events() const { return events_; }
  const std::vector<std::string>& run_stack() const { return run_stack_; }
  int run_depth() const { return run_depth_; }
  const RuntimeCommand* jump_target() const { return jump_target_; }
  bool nested_frame_pushed() const { return nested_frame_pushed_; }
  const ScriptLibrary& library() const { return library_; }
  const recovered::CallFunctionResult& last_call_function_result() const {
    return last_call_function_result_;
  }

 private:
  const Script* script_exact(std::string_view asset_path) const;
  const Export* lookup_export(std::string_view asset_path, int export_index) const;
  std::vector<int> asset_root(std::string_view asset_path) const;
  std::pair<std::string, std::string> resolve_run_script_target(
      const Export& export_value) const;
  std::optional<int64_t> source_version(std::string_view asset_path) const;
  bool eval_condition_raw(std::string_view class_name,
                          const Export& export_value);
  // Host abstraction of 0x144488c50's FName command-list relocation: resolves
  // TargetPath {Section,Index} through execution_order_export_indices and
  // resets the root frame cursor (see the comment on the definition).
  bool relocate_jump_target(const RuntimeCommand& cmd);
  bool exec_if(RuntimeCommand& cmd);
  bool exec_switch(RuntimeCommand& cmd);
  bool exec_random(RuntimeCommand& cmd);
  bool exec_run_script(RuntimeCommand& cmd);
  bool exec_wait(RuntimeCommand& cmd);
  // 0x144486710 wait_helper(cmd, float seconds): sets cmd+0x4d=1, resolves the
  // weak context (ctx+0x135 aborting forces delay 0), obtains the timer manager
  // via vtable+0x170 and schedules/immediately triggers the timer callback.
  void wait_helper(RuntimeCommand& cmd, float seconds);
  bool exec_call_function(RuntimeCommand& cmd);
  bool push_property(RuntimeCommand& cmd, std::string_view property,
                     std::string_view kind);
  bool default_native_outcome(const std::string& class_name,
                              const CommandContract& contract) const;
  void set_error(std::string message);

  const ScriptLibrary& library_;
  VmConfig config_;
  std::map<std::string, const Script*, std::less<>> scripts_by_path_;

  VmState state_ = VmState::Idle;
  int generation_ = 0;
  int sequence_ = 0;
  recovered::CallFunctionResult last_call_function_result_;
  std::vector<Frame> frames_;
  std::vector<PendingCallback> callbacks_;
  std::deque<RuntimeCommand> command_pool_;
  RuntimeCommand* current_cmd_ = nullptr;
  RuntimeCommand* jump_target_ = nullptr;
  RuntimeCommand* last_cmd_ = nullptr;
  bool nested_frame_pushed_ = false;
  int run_depth_ = 0;
  std::vector<std::string> run_stack_;
  int ticks_ = 0;
  bool in_loop_ = false;
  bool reenter_ = false;
  bool stopped_ = false;
  std::string status_ = "not_started";
  std::string error_;
  std::vector<Diagnostic> diagnostics_;
  std::vector<std::string> dispatched_commands_;
  std::vector<std::string> dispatched_conditions_;
  std::vector<BpExecution> bp_executions_;
  std::vector<RunEvent> events_;
};

}  // namespace recovered_vm
}  // namespace story
}  // namespace dg
