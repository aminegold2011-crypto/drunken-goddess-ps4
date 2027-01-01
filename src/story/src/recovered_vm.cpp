// Standalone EventScript VM driven by the p09 recovered contract (task p17,
// helper agent-29). See recovered_vm.hpp for the recovered semantics summary.
#include "dg/story/recovered_vm.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <deque>
#include <map>
#include <optional>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "dg/story/recovered_cbs_control.hpp"

namespace dg {
namespace story {
namespace recovered_vm {

#include "recovered_vm_table.inc"

namespace {

// Native Random 0x14448e6b0 and CBS_Condition_Random 0x14448f6a0 load the
// scale constant as float32 bits 0x38000100 (3.0518509447574615e-05) at
// 0x146952cb4 and multiply (rand() & 0x7fff) with mulss in single precision,
// then minss 1.0f (0x146926338) and maxss 0.0f. At r=32767 the float32 product
// rounds to exactly 1.0f (unlike a double-precision product).
constexpr float kRandScaleFloat = 3.0518509447574615e-05f;

// 0x14448e6b0 uses rand() (IAT 0x1468f2e28) & 0x7fff. Kept as a helper so the
// float32 roll is shared with CBS_Condition_Random 0x14448f6a0.
float rand_roll_unit(const VmConfig& config) {
  const int raw = config.rand_source ? config.rand_source() : 0;
  float roll = static_cast<float>(raw & 0x7fff) * kRandScaleFloat;
  roll = std::min(roll, 1.0f);  // minss xmm10, [0x146926338]
  roll = std::max(roll, 0.0f);  // maxss xmm10, xmm9
  return roll;
}

bool starts_with(std::string_view text, std::string_view prefix) {
  return text.size() >= prefix.size() && text.substr(0, prefix.size()) == prefix;
}

bool is_condition_class(std::string_view class_name) {
  return starts_with(class_name, "CBS_Condition_") ||
         starts_with(class_name, "BCS_ChobiCondition_");
}

int parse_compare_enum(std::string_view suffix) {
  if (suffix == "Equal") {
    return 0;
  }
  if (suffix == "NotEqual" || suffix == "NotEquals") {
    return 1;
  }
  if (suffix == "Less") {
    return 2;
  }
  if (suffix == "LessOrEqual") {
    return 3;
  }
  if (suffix == "Greater") {
    return 4;
  }
  if (suffix == "GreaterOrEqual") {
    return 5;
  }
  return -1;
}

bool json_truthy(const Json& value) {
  switch (value.type()) {
    case Json::Type::Null:
      return false;
    case Json::Type::Bool:
      return value.as_bool();
    case Json::Type::Integer:
      return value.as_int() != 0;
    case Json::Type::Real:
      return value.as_double() != 0.0;
    case Json::Type::String:
      return !value.as_string().empty();
    case Json::Type::Array:
      return !value.as_array().empty();
    case Json::Type::Object:
      return !value.as_object().empty();
  }
  return false;
}

double json_number(const Json& value) {
  if (value.is_bool()) {
    return value.as_bool() ? 1.0 : 0.0;
  }
  if (value.is_number()) {
    return value.as_double();
  }
  return 0.0;
}

std::string json_display(const Json& value) {
  switch (value.type()) {
    case Json::Type::Null:
      return "None";
    case Json::Type::Bool:
      return value.as_bool() ? "True" : "False";
    case Json::Type::Integer:
      return std::to_string(value.as_int());
    case Json::Type::Real: {
      double number = value.as_double();
      if (std::floor(number) == number && std::fabs(number) < 1e15) {
        return std::to_string(static_cast<int64_t>(number));
      }
      return std::to_string(number);
    }
    case Json::Type::String:
      return value.as_string();
    case Json::Type::Array:
    case Json::Type::Object:
      return save::dump_json(value);
  }
  return {};
}

// props.get(key, fallback) equivalent for tag comparisons where non-string
// values are converted to their Python str() representation by the reference.
std::string tag_property_display(const Export& export_value,
                                 std::string_view tag_key,
                                 std::string_view value_key,
                                 const char* fallback) {
  const Json* tag = export_value.property(tag_key);
  if (tag != nullptr) {
    return json_display(*tag);
  }
  const Json* value = export_value.property(value_key);
  if (value != nullptr) {
    return json_display(*value);
  }
  return std::string(fallback);
}

}  // namespace

ContractRange<CommandContract> command_contracts() {
  return ContractRange<CommandContract>{table::kCommandContracts,
                                        table::kCommandContractCount};
}

ContractRange<ConditionContract> condition_contracts() {
  return ContractRange<ConditionContract>{table::kConditionContracts,
                                          table::kConditionContractCount};
}

ContractRange<CtorDefault> ctor_defaults() {
  return ContractRange<CtorDefault>{table::kCtorDefaults,
                                    table::kCtorDefaultCount};
}

const CommandContract* find_command_contract(std::string_view class_name) {
  for (std::size_t i = 0; i < table::kCommandContractCount; ++i) {
    const CommandContract& contract = table::kCommandContracts[i];
    if (class_name == contract.name) {
      return &contract;
    }
  }
  return nullptr;
}

const ConditionContract* find_condition_contract(std::string_view class_name) {
  for (std::size_t i = 0; i < table::kConditionContractCount; ++i) {
    const ConditionContract& contract = table::kConditionContracts[i];
    if (class_name == contract.name) {
      return &contract;
    }
  }
  return nullptr;
}

const CtorDefault* find_ctor_default(std::string_view class_name,
                                     std::string_view property) {
  for (std::size_t i = 0; i < table::kCtorDefaultCount; ++i) {
    const CtorDefault& entry = table::kCtorDefaults[i];
    if (class_name == entry.class_name && property == entry.property) {
      return &entry;
    }
  }
  return nullptr;
}

RecoveredVm::RecoveredVm(const ScriptLibrary& library, VmConfig config)
    : library_(library), config_(std::move(config)) {
  for (const Script& script : library_.scripts()) {
    scripts_by_path_.emplace(script.asset_path, &script);
  }
}

const Script* RecoveredVm::script_exact(std::string_view asset_path) const {
  const auto it = scripts_by_path_.find(std::string(asset_path));
  if (it == scripts_by_path_.end()) {
    return nullptr;
  }
  return it->second;
}

const Export* RecoveredVm::lookup_export(std::string_view asset_path,
                                         int export_index) const {
  const Script* script = script_exact(asset_path);
  if (script == nullptr) {
    return nullptr;
  }
  return script->find_export(export_index);
}

std::vector<int> RecoveredVm::asset_root(std::string_view asset_path) const {
  const Script* script = script_exact(asset_path);
  if (script == nullptr) {
    return {};
  }
  const Export* root = script->find_export(script->root_export_index);
  if (root == nullptr) {
    return {};
  }
  return property_refs(*root, "Commands");
}

std::pair<std::string, std::string> RecoveredVm::resolve_run_script_target(
    const Export& export_value) const {
  const Json* script_value = export_value.property("Script");
  if (script_value == nullptr || !script_value->is_object()) {
    return {};
  }
  const Json* instanced = script_value->find("instanced_struct");
  if (instanced == nullptr || !instanced->is_object()) {
    return {};
  }
  const Json* properties = instanced->find("properties");
  if (properties == nullptr || !properties->is_object()) {
    return {};
  }
  const Json* path = properties->find("Path");
  if (path == nullptr || !path->is_string()) {
    return {};
  }
  std::string full_path = path->as_string();
  const std::size_t dot = full_path.find('.');
  std::string target =
      dot == std::string::npos ? full_path : full_path.substr(0, dot);
  return {std::move(full_path), std::move(target)};
}

std::optional<int64_t> RecoveredVm::source_version(
    std::string_view asset_path) const {
  const Script* script = script_exact(asset_path);
  if (script == nullptr) {
    return std::nullopt;
  }
  const Export* root = script->find_export(script->root_export_index);
  if (root == nullptr) {
    return std::nullopt;
  }
  const Json* fingerprint = root->property("Fingerprint");
  if (fingerprint == nullptr || !fingerprint->is_object()) {
    return std::nullopt;
  }
  const Json* version = fingerprint->find("CompilerVersion");
  if (version == nullptr || !version->is_integer()) {
    return std::nullopt;
  }
  return version->as_int();
}

void RecoveredVm::set_error(std::string message) {
  if (error_.empty()) {
    error_ = std::move(message);
  }
  status_ = "error";
  state_ = VmState::Aborting;
}

std::string RecoveredVm::start(std::string_view asset_path) {
  if (state_ != VmState::Idle) {
    set_error("start requires idle state");
    return status_;
  }
  const Script* script = script_exact(asset_path);
  if (script == nullptr) {
    set_error("unknown script asset: " + std::string(asset_path));
    return status_;
  }
  ++generation_;
  ++run_depth_;
  run_stack_.clear();
  run_stack_.push_back(script->asset_path);
  state_ = VmState::Active;
  frames_.clear();
  frames_.emplace_back(script->asset_path, asset_root(script->asset_path), 0,
                       "root");
  callbacks_.clear();
  current_cmd_ = nullptr;
  jump_target_ = nullptr;
  status_ = "running";
  return loop();
}

std::string RecoveredVm::loop() {
  if (in_loop_) {
    reenter_ = true;
    return status_;
  }
  in_loop_ = true;
  reenter_ = false;
  while (true) {
    while (state_ == VmState::Active) {
      if (ticks_ >= config_.max_ticks) {
        status_ = "tick_budget_exceeded";
        state_ = VmState::Aborting;
        stop_run(true);
        in_loop_ = false;
        return status_;
      }
      pump();
      if (!error_.empty()) {
        break;
      }
    }
    if (!error_.empty()) {
      break;
    }
    if (reenter_ && state_ == VmState::Active) {
      reenter_ = false;
      continue;
    }
    if (state_ == VmState::Waiting && config_.auto_resume &&
        !callbacks_.empty()) {
      const PendingCallback callback = callbacks_.back();
      callbacks_.pop_back();
      if (callback.cmd != nullptr && callback.cmd->finished == 0 &&
          callback.generation == generation_ &&
          callback.sequence == sequence_) {
        callback.cmd->finished = 1;
        state_ = VmState::Active;
        post_exec(*callback.cmd);
        continue;
      }
      continue;
    }
    break;
  }
  in_loop_ = false;
  if (status_ == "running") {
    if (state_ == VmState::Stopped) {
      status_ = "stopped";
    } else if (state_ == VmState::Active) {
      status_ = "running";
    } else {
      status_ = "stopped";
    }
  }
  return status_;
}

void RecoveredVm::stop_run(bool forced) {
  if (stopped_) {
    return;
  }
  stopped_ = true;
  state_ = VmState::Stopped;
  current_cmd_ = nullptr;
  frames_.clear();
  callbacks_.clear();
  jump_target_ = nullptr;
  status_ = forced ? "tick_budget_exceeded" : "stopped";
}

void RecoveredVm::pump() {
  if (frames_.empty()) {
    stop_run();
    return;
  }
  Frame& frame = frames_.back();
  if (frame.cursor >= frame.commands.size()) {
    frames_.pop_back();
    if (frames_.empty()) {
      stop_run();
    }
    return;
  }
  const int export_index = frame.commands[frame.cursor];
  frame.cursor += 1;
  const std::string asset_path = frame.asset_path;
  const std::size_t frame_index = frame.cursor - 1;
  const Export* export_value = lookup_export(asset_path, export_index);
  if (export_value == nullptr) {
    set_error("unknown command export " + std::to_string(export_index) +
              " in " + asset_path);
    return;
  }

  command_pool_.emplace_back();
  RuntimeCommand& cmd = command_pool_.back();
  cmd.asset_path = asset_path;
  cmd.export_index = export_index;
  cmd.class_name = export_value->class_name;
  cmd.export_value = export_value;
  current_cmd_ = &cmd;
  last_cmd_ = &cmd;
  ++sequence_;
  cmd.generation = generation_;
  cmd.sequence = sequence_;
  cmd.frame_index = frame_index;
  cmd.finished = 0;
  cmd.wait_flag = 0;
  nested_frame_pushed_ = false;
  dispatched_commands_.push_back(cmd.class_name);
  ++ticks_;
  if (starts_with(cmd.class_name, "BP_") ||
      starts_with(cmd.class_name, "CBS_Command_") ||
      starts_with(cmd.class_name, "BCS_ChobiCommand_")) {
    RunEvent event;
    event.tick = ticks_;
    event.kind = "command_enter";
    event.class_name = cmd.class_name;
    event.asset_path = cmd.asset_path;
    event.export_index = cmd.export_index;
    events_.push_back(std::move(event));
  }
  const bool result = execute_command(cmd);
  if (!error_.empty()) {
    return;
  }
  if (!result) {
    post_exec(cmd);
  } else if (nested_frame_pushed_) {
    state_ = VmState::Active;
  } else {
    state_ = VmState::Waiting;
    PendingCallback callback;
    callback.cmd = &cmd;
    callback.generation = cmd.generation;
    callback.sequence = cmd.sequence;
    callbacks_.push_back(callback);
  }
}

bool RecoveredVm::post_exec(RuntimeCommand& cmd) {
  if (&cmd != current_cmd_) {
    return false;
  }
  if (cmd.generation != generation_ || cmd.sequence != sequence_) {
    return false;
  }
  cmd.finished = 1;
  current_cmd_ = nullptr;
  state_ = VmState::Active;
  if (jump_target_ != nullptr) {
    RuntimeCommand* target = jump_target_;
    jump_target_ = nullptr;
    if (!jump_handler(*target)) {
      return false;
    }
  }
  return true;
}

bool RecoveredVm::jump_register(RuntimeCommand& cmd) {
  // 0x14448aa80(ctx=rcx, cmd=rdx), called by CBS_Command_Jump 0x14448e4d0 after
  // resolving the weak context (0x141504aa0 on cmd+0x30). It only writes the
  // pending Jump target at ctx+0xb8 when every guard passes:
  //   ctx+0xc8 == cmd            (currently executing command; host current_cmd_)
  //   ctx+0x114 == cmd+0x40      (generation)
  //   ctx state byte != 3, 4     (not aborting/stopped)
  //   ctx+0x118 == cmd+0x44      (per-dispatch token: pump 0x14448b447
  //                               increments ctx+0x118 and copies it to cmd+0x44;
  //                               host sequence_ / cmd.sequence)
  // The optional 0x1489189c0 global notify call (0x14141a2a0) is a debugger/
  // telemetry hook and is not modeled.
  if (current_cmd_ == nullptr || current_cmd_ != &cmd) {
    return false;
  }
  if (cmd.generation != generation_) {
    return false;
  }
  if (state_ == VmState::Aborting || state_ == VmState::Stopped) {
    return false;
  }
  if (cmd.sequence != sequence_) {
    return false;
  }
  jump_target_ = &cmd;
  return true;
}

bool RecoveredVm::jump_handler(const RuntimeCommand& cmd) {
  // Original jump_handler 0x144488c50 (3144 bytes) starts by loading
  // ctx+0xb8 (the pending Jump target) and clearing it to 0 (0x144488c8d),
  // then validates generation ctx+0x114 and state 3/4 before relocating to the
  // resolved FName target (FName globals 0x147560120 SubCommands /
  // 0x14891bb00). The decoded library has no cooked FName command table, so
  // the destination relocation is isolated in relocate_jump_target() as a
  // documented host abstraction of the same operation.
  jump_target_ = nullptr;
  if (cmd.generation != generation_ || state_ == VmState::Aborting ||
      state_ == VmState::Stopped) {
    return false;
  }
  return relocate_jump_target(cmd);
}

bool RecoveredVm::relocate_jump_target(const RuntimeCommand& cmd) {
  // Host abstraction of 0x144488c50's FName destination lookup: TargetPath
  // {Section,Index} selects an export through execution_order_export_indices
  // and relocates the root frame cursor to that export. Native relocation
  // resolves the decoded SubCommands FName list (0x147560120 / 0x14891bb00);
  // the cooked FName table is not reconstructed in the decoded library.
  if (cmd.export_value == nullptr) {
    return false;
  }
  const Json* target_path = cmd.export_value->property("TargetPath");
  if (target_path == nullptr || !target_path->is_array() ||
      target_path->as_array().empty()) {
    return false;
  }
  const Json& first = target_path->as_array().front();
  if (!first.is_object()) {
    return false;
  }
  const Json* index_value = first.find("Index");
  if (index_value == nullptr || !index_value->is_integer()) {
    return false;
  }
  const int64_t target_index = index_value->as_int();
  const Script* script = script_exact(cmd.asset_path);
  if (script == nullptr) {
    return false;
  }
  const std::vector<int>& order = script->execution_order;
  if (target_index < 0 ||
      target_index >= static_cast<int64_t>(order.size())) {
    return false;
  }
  const int target_export = order[static_cast<std::size_t>(target_index)];
  const std::vector<int> root_commands = asset_root(cmd.asset_path);
  const auto found =
      std::find(root_commands.begin(), root_commands.end(), target_export);
  if (found == root_commands.end()) {
    return false;
  }
  const std::size_t position =
      static_cast<std::size_t>(found - root_commands.begin());
  frames_.clear();
  frames_.emplace_back(cmd.asset_path, root_commands, position, "jump_target");
  callbacks_.clear();
  state_ = VmState::Active;
  return true;
}

bool RecoveredVm::abort() {
  if (state_ == VmState::Idle || state_ == VmState::Aborting ||
      state_ == VmState::Stopped) {
    return false;
  }
  ++generation_;
  state_ = VmState::Aborting;
  jump_target_ = nullptr;
  stop_run();
  return true;
}

bool RecoveredVm::compare_op(int op, double lhs, double rhs) {
  switch (op) {
    case 0:
      return lhs == rhs;
    case 1:
      return lhs != rhs;
    case 2:
      return lhs < rhs;
    case 3:
      return lhs <= rhs;
    case 4:
      return lhs > rhs;
    case 5:
      return lhs >= rhs;
    default:
      return false;
  }
}

int RecoveredVm::compare_op_code(const Export& export_value,
                                 std::string_view key, int fallback) {
  const Json* value = export_value.property(key);
  if (value == nullptr) {
    return fallback;
  }
  if (value->is_integer()) {
    return static_cast<int>(value->as_int());
  }
  if (value->is_real()) {
    return static_cast<int>(value->as_double());
  }
  if (value->is_bool()) {
    return value->as_bool() ? 1 : 0;
  }
  if (value->is_string()) {
    const std::string& text = value->as_string();
    std::string suffix = text;
    const std::size_t separator = suffix.rfind("::");
    if (separator != std::string::npos) {
      suffix = suffix.substr(separator + 2);
    }
    const int parsed = parse_compare_enum(suffix);
    if (parsed >= 0) {
      return parsed;
    }
    try {
      return std::stoi(text);
    } catch (...) {
      return -1;
    }
  }
  return -1;
}

bool RecoveredVm::eval_condition_raw(std::string_view class_name,
                                     const Export& export_value) {
  const ConditionContract* contract = find_condition_contract(class_name);
  if (contract == nullptr) {
    set_error("unknown condition class: " + std::string(class_name));
    return false;
  }
  const std::string cls(class_name);
  if (cls == "CBS_Condition_Bool") {
    const Json* value = export_value.property("Value");
    if (value == nullptr) {
      value = export_value.property("bValue");
    }
    return value != nullptr && json_truthy(*value);
  }
  if (cls == "CBS_Condition_ArgBool") {
    const std::string key = property_string(export_value, "Key", "");
    if (!config_.args.has_value()) {
      return config_.condition_policy == ConditionPolicy::AllTrue;
    }
    if (!config_.args->is_object()) {
      return false;
    }
    const Json* value = config_.args->find(key);
    return value != nullptr && value->is_bool() && value->as_bool();
  }
  if (cls == "CBS_Condition_ArgInt") {
    const std::string key = property_string(export_value, "Key", "");
    if (!config_.args.has_value()) {
      return config_.condition_policy == ConditionPolicy::AllTrue;
    }
    double actual = 0.0;
    if (config_.args->is_object()) {
      const Json* value = config_.args->find(key);
      if (value != nullptr) {
        actual = json_number(*value);
      }
    }
    const int op = compare_op_code(export_value, "Op", 0);
    const double expected =
        static_cast<double>(property_int(export_value, "Value", 0));
    return compare_op(op, actual, expected);
  }
  if (cls == "CBS_Condition_ResultIndex") {
    const int op = compare_op_code(export_value, "Op", 0);
    const double expected =
        static_cast<double>(property_int(export_value, "Value", 1));
    return compare_op(op, static_cast<double>(config_.result_index), expected);
  }
  if (cls == "CBS_Condition_ResultTag") {
    const std::string expected =
        tag_property_display(export_value, "Tag", "Value", "None");
    return config_.result_tag == expected;
  }
  if (cls == "CBS_Condition_ArgTag") {
    const std::string key = property_string(export_value, "Key", "");
    if (!config_.args.has_value()) {
      return config_.condition_policy == ConditionPolicy::AllTrue;
    }
    const std::string expected =
        tag_property_display(export_value, "Tag", "Value", "None");
    const Json* value = nullptr;
    if (config_.args->is_object()) {
      value = config_.args->find(key);
    }
    if (value == nullptr || value->is_null()) {
      // Recovered absent-tag path returns !(expected == "None").
      return expected != "None";
    }
    return json_display(*value) == expected;
  }
  if (cls == "CBS_Condition_Random") {
    double probability = 0.5;
    const Json* probability_value = export_value.property("Probability");
    if (probability_value == nullptr) {
      probability_value = export_value.property("Value");
    }
    if (probability_value != nullptr) {
      probability = json_number(*probability_value);
    }
    // 0x14448f6a0: movss xmm1,[rbx+0x38] (float32 Probability); minss xmm1,
    // 1.0f (0x146926338); maxss xmm1,0.0f; roll = mulss((rand()&0x7fff),
    // 0x38000100); comiss xmm1,xmm2; seta = probability > roll (strict).
    float probability32 = static_cast<float>(probability);
    if (!(probability32 < 1.0f)) {  // minss: NaN yields the 1.0f operand
      probability32 = 1.0f;
    }
    if (!(probability32 > 0.0f)) {  // maxss against 0.0f
      probability32 = 0.0f;
    }
    const float roll = rand_roll_unit(config_);
    return probability32 > roll;
  }
  if (cls == "BCS_ChobiCondition_DemoBuild") {
    return false;
  }
  if (config_.bcs_condition_resolver) {
    const std::optional<bool> override_value =
        config_.bcs_condition_resolver(class_name, export_value, *this);
    if (override_value.has_value()) {
      return *override_value;
    }
  }
  return config_.condition_policy == ConditionPolicy::AllTrue;
}

ConditionResult RecoveredVm::evaluate_condition_export(
    std::string_view asset_path, int export_index) {
  const Export* export_value = lookup_export(asset_path, export_index);
  const std::string class_name =
      export_value != nullptr ? export_value->class_name : std::string();
  dispatched_conditions_.push_back(class_name);
  ++ticks_;
  if (export_value == nullptr) {
    set_error("unknown condition export " + std::to_string(export_index) +
              " in " + std::string(asset_path));
    return {};
  }
  if (config_.condition_resolver) {
    const std::optional<bool> override_value =
        config_.condition_resolver(class_name, *export_value, *this);
    if (override_value.has_value()) {
      return {*override_value, export_value};
    }
  }
  const bool raw = eval_condition_raw(class_name, *export_value);
  const bool negate = property_bool(*export_value, "bNegate", false);
  return {static_cast<bool>(raw != negate), export_value};
}

bool RecoveredVm::eval_condition_refs(std::string_view asset_path,
                                      const std::vector<int>& refs) {
  for (int index : refs) {
    const ConditionResult result =
        evaluate_condition_export(asset_path, index);
    if (!result.value) {
      return false;
    }
  }
  return true;
}

bool RecoveredVm::cond_array(std::string_view asset_path,
                             const std::vector<int>& refs) {
  // 0x1444afbb0: empty pointer array sets AL=0 (xor al,al). Every slot is
  // evaluated through cond_wrap [reg+0x2a0] (called for element 0 before the
  // i=1..count-1 loop at 0x1444afc00) and the minimum AL byte is kept
  // (cmp al,dil; movzx ecx,al; cmovb edx,ecx). There is no early exit: a false
  // slot does not skip evaluating the remaining conditions.
  if (refs.empty()) {
    return false;
  }
  bool all_true = true;
  for (int index : refs) {
    const ConditionResult result =
        evaluate_condition_export(asset_path, index);
    if (!result.value) {
      all_true = false;
    }
  }
  return all_true;
}

SwitchMatchResult RecoveredVm::switch_case_match(
    std::string_view asset_path, int case_export_index) {
  // 0x14448e290 (163 bytes):
  //   * out byte is initialized to 1 at 0x14448e2aa (mov byte ptr [r8],1).
  //   * For every Conditions slot: a null pointer slot sets AL=1 without
  //     calling cond_wrap; a non-null slot calls cond_wrap 0x144486ff0.
  //   * After each slot (null or evaluated) the single in-loop guard checks
  //     generation ctx+0x114 and state byte ctx+0x110: state 3 (aborting) or
  //     4 (stopped) or a generation mismatch jumps to 0x14448e32f
  //     (xor al,al) and returns ret=0 while the out byte is left untouched.
  //   * A false slot jumps to 0x14448e329 (mov byte ptr [r14],0) and returns
  //     ret=1 with matched=false.
  //   * An empty Conditions array jumps straight to 0x14448e30c (mov al,1)
  //     with no guard check: ret=1, matched=true.
  const int expected_generation = generation_;
  const Export* export_value = lookup_export(asset_path, case_export_index);
  if (export_value == nullptr) {
    set_error("unknown switch case export " +
              std::to_string(case_export_index) + " in " +
              std::string(asset_path));
    return {0, false};
  }
  bool matched = true;  // out=1 at 0x14448e2aa
  const std::vector<int> cond_refs =
      property_refs(*export_value, "Conditions");
  for (int index : cond_refs) {
    bool slot_value = true;
    const Export* cond_export = lookup_export(asset_path, index);
    if (cond_export != nullptr) {
      const ConditionResult result =
          evaluate_condition_export(asset_path, index);
      slot_value = result.value;
    }
    if (generation_ != expected_generation ||
        state_ == VmState::Aborting || state_ == VmState::Stopped) {
      return {0, matched};  // abort keeps out byte untouched (still 1)
    }
    if (!slot_value) {
      return {1, false};  // out=0 at 0x14448e329
    }
  }
  return {1, matched};
}

bool RecoveredVm::push_property(RuntimeCommand& cmd,
                                std::string_view property,
                                std::string_view kind) {
  if (cmd.export_value == nullptr) {
    set_error("command export missing for " + cmd.class_name);
    return false;
  }
  const std::vector<int> refs =
      property_refs(*cmd.export_value, property);
  frames_.emplace_back(cmd.asset_path, refs, 0, std::string(kind));
  nested_frame_pushed_ = true;
  return true;
}

bool RecoveredVm::exec_if(RuntimeCommand& cmd) {
  if (cmd.export_value == nullptr) {
    set_error("command export missing for " + cmd.class_name);
    return false;
  }
  const std::vector<int> cond_refs =
      property_refs(*cmd.export_value, "Conditions");
  const int expected_generation = generation_;
  bool matched = true;
  if (cond_refs.empty()) {
    // Recovered If note: empty conditions evaluate true.
    matched = true;
  } else {
    for (int index : cond_refs) {
      const ConditionResult result =
          evaluate_condition_export(cmd.asset_path, index);
      if (!result.value) {
        matched = false;
        break;
      }
      if (generation_ != expected_generation ||
          state_ == VmState::Aborting || state_ == VmState::Stopped) {
        return true;
      }
    }
  }
  if (generation_ != expected_generation || state_ == VmState::Aborting ||
      state_ == VmState::Stopped) {
    return true;
  }
  if (matched) {
    return push_property(cmd, "ThenCommands", "if_then");
  }
  return push_property(cmd, "ElseCommands", "if_else");
}

bool RecoveredVm::exec_switch(RuntimeCommand& cmd) {
  if (cmd.export_value == nullptr) {
    set_error("command export missing for " + cmd.class_name);
    return false;
  }
  const std::vector<int> case_refs =
      property_refs(*cmd.export_value, "Cases");
  for (int case_index : case_refs) {
    const SwitchMatchResult match =
        switch_case_match(cmd.asset_path, case_index);
    if (match.ret == 0) {
      return true;  // abort -> handler returns 1 without pushing
    }
    if (match.matched) {
      cmd.selected_case.assign(1, case_index);
      frames_.emplace_back(cmd.asset_path, std::vector<int>{case_index}, 0,
                           "selected_case");
      nested_frame_pushed_ = true;
      return true;
    }
  }
  return false;
}

bool RecoveredVm::exec_random(RuntimeCommand& cmd) {
  // 0x14448e6b0 (884 bytes):
  //  1. First pass over Candidates (cmd+0x80 ptr / +0x88 count): a null
  //     candidate yields weight 0.0f; otherwise movss weight = [cand+0x80]
  //     (float32) is stored into the float array (a positive weight also calls
  //     _finite 0x1468f2910, result unused on this path).
  //  2. rand() (IAT 0x1468f2e28) is called once at 0x14448e7e8 after the
  //     weight array is built and BEFORE validation: even an empty, all-zero
  //     or all-non-finite candidate list consumes one RNG draw. (rand() &
  //     0x7fff) is converted to float32 (cvtdq2ps) and multiplied with mulss
  //     by float32 3.051851e-05 (0x38000100) at 0x14448e821.
  //  3. Sum loop 0x14448e832: comiss weight,0 + jbe skips non-positive/NaN;
  //     _finite rejects infinities; positive finite weights are summed in
  //     double (xmm8) and the last positive finite index is tracked in r14d.
  //     total <= 0 or r14d == -1 fails (xor bl,bl -> AL=0, no diagnostic).
  //  4. The float32 roll is clamped (minss 1.0f 0x146926338 / maxss 0.0f at
  //     0x14448e879..0x14448e882), converted with cvtss2sd, and
  //     threshold = roll * total (mulsd 0x14448e88c).
  //  5. Second pass recomputes the same positive finite weights in double
  //     cumulative sum (xmm7); picks the first index where cumulative >
  //     threshold (comisd/ja). If the loop finishes without breaking the
  //     pick falls back to r14d (last positive index).
  //  6. Negative/out-of-range pick or a null chosen candidate fails (AL=0).
  //     Otherwise SelectedCandidate (cmd+0x90) is reset+appended with the
  //     chosen candidate, frame_push 0x144486e60 is called with FName
  //     SelectedCandidate 0x14755f980, and AL=1 (mov bl,1) is returned.
  if (cmd.export_value == nullptr) {
    set_error("command export missing for " + cmd.class_name);
    return false;
  }
  const std::vector<int> candidate_refs =
      property_refs(*cmd.export_value, "Candidates");
  std::vector<float> weights;
  weights.reserve(candidate_refs.size());
  for (int candidate_index : candidate_refs) {
    const Export* candidate =
        lookup_export(cmd.asset_path, candidate_index);
    if (candidate == nullptr) {
      // Null candidate pointer: weight 0.0f (movaps xmm6,xmm9), not an error.
      weights.push_back(0.0f);
      continue;
    }
    // CBS_Command_Weight ctor default Weight = 1.0f (0x3f800000) when the
    // property is not serialized; the native field is float32 at cand+0x80.
    float weight = 1.0f;
    if (const Json* raw_weight = candidate->property("Weight")) {
      if (raw_weight->is_number()) {
        weight = static_cast<float>(raw_weight->as_double());
      } else if (raw_weight->is_bool()) {
        weight = raw_weight->as_bool() ? 1.0f : 0.0f;
      } else {
        weight = 0.0f;
      }
    }
    weights.push_back(weight);
  }
  // 0x14448e7e8: rand() is consumed once after the weight array is built and
  // before the sum/validation loop, so failing Randoms still advance the RNG.
  const float roll32 = rand_roll_unit(config_);
  double total = 0.0;
  int last_positive = -1;
  for (std::size_t i = 0; i < weights.size(); ++i) {
    const float weight = weights[i];
    if (!(weight > 0.0f)) {  // comiss + jbe: skips <=0 and NaN
      continue;
    }
    const double wide = static_cast<double>(weight);
    if (!std::isfinite(wide)) {  // _finite 0x1468f2910
      continue;
    }
    total += wide;
    last_positive = static_cast<int>(i);
  }
  if (!(total > 0.0) || last_positive < 0) {
    return false;  // xor bl,bl at 0x14448e99e
  }
  // Clamped [0,1] float32 roll -> double; threshold = roll * total.
  const double roll = static_cast<double>(roll32);
  const double threshold = roll * total;
  int pick = -1;
  double cumulative = 0.0;
  for (std::size_t i = 0; i < weights.size(); ++i) {
    const float weight = weights[i];
    if (!(weight > 0.0f)) {
      continue;
    }
    const double wide = static_cast<double>(weight);
    if (!std::isfinite(wide)) {
      continue;
    }
    cumulative += wide;
    if (cumulative > threshold) {  // comisd xmm7,xmm10; ja
      pick = static_cast<int>(i);
      break;
    }
  }
  if (pick < 0) {
    pick = last_positive;  // mov ebx,r14d at 0x14448e8c4
  }
  if (pick < 0 || pick >= static_cast<int>(candidate_refs.size())) {
    return false;
  }
  const int chosen = candidate_refs[static_cast<std::size_t>(pick)];
  if (lookup_export(cmd.asset_path, chosen) == nullptr) {
    return false;  // test rdi,rdi; je fail at 0x14448e8ed
  }
  cmd.selected_candidate.assign(1, chosen);
  frames_.emplace_back(cmd.asset_path, std::vector<int>{chosen}, 0,
                       "selected_candidate");
  nested_frame_pushed_ = true;
  return true;
}

bool RecoveredVm::exec_run_script(RuntimeCommand& cmd) {
  if (cmd.export_value == nullptr) {
    set_error("command export missing for " + cmd.class_name);
    return false;
  }
  const std::pair<std::string, std::string> resolved =
      resolve_run_script_target(*cmd.export_value);
  const std::string& path = resolved.first;
  const std::string& target = resolved.second;
  std::vector<std::string> chain;
  chain.reserve(frames_.size());
  for (const Frame& frame : frames_) {
    chain.push_back(frame.asset_path);
  }

  auto append_diagnostic = [&](const std::string& reason,
                               const char* string_va) {
    Diagnostic diagnostic;
    diagnostic.tick = ticks_;
    diagnostic.command = "CBS_Command_RunScript";
    diagnostic.source_asset = cmd.asset_path;
    diagnostic.export_index = cmd.export_index;
    diagnostic.target_path = path;
    diagnostic.target_asset = target;
    diagnostic.reason = reason;
    diagnostic.string_va = string_va;
    diagnostic.return_value = 0;
    diagnostic.frame_pushed = false;
    diagnostics_.push_back(std::move(diagnostic));
  };

  const Script* target_script =
      target.empty() ? nullptr : script_exact(target);
  if (target_script == nullptr) {
    // 0x14756c310 "the script asset could not be resolved".
    append_diagnostic("the script asset could not be resolved", "0x14756c310");
    return false;
  }
  // 0x144487d30(target) called at 0x14448ebf1 before the call-chain walk:
  //   state = [target+0x40]; state == 4 -> compiled (AL=1);
  //   state <= 0 -> 0x14756c180 "The script has never been compiled";
  //   state > 0 && state != 4 -> 0x14756c1d0 "The compiled command cache is stale".
  // On failure the handler formats 0x14756c360 "the target script is not
  // compiled: %s" with that reason, logs it and returns 0. The compiled state
  // lives on the cooked script object; config_.script_compile_state is the
  // host substitute (default 4 for decoded library scripts).
  const int compile_state = config_.script_compile_state
                                ? config_.script_compile_state(target)
                                : 4;
  if (compile_state != 4) {
    const char* detail = compile_state <= 0
                             ? "The script has never been compiled"    // 0x14756c180
                             : "The compiled command cache is stale";  // 0x14756c1d0
    std::string reason = "the target script is not compiled: ";
    reason += detail;
    append_diagnostic(reason, "0x14756c360");
    return false;
  }
  bool already_running = false;
  for (const std::string& active : chain) {
    if (active == target) {
      already_running = true;
      break;
    }
  }
  if (already_running) {
    const bool is_origin = !chain.empty() && target == chain[0];
    if (is_origin) {
      append_diagnostic("the target script is the one that started this run",
                        "0x14756c430");
    } else {
      append_diagnostic(
          "the target script is already running further up the call chain",
          "0x14756c3b0");
    }
    return false;
  }
  // Depth check 0x14448ed61..0x14448edb6: limit = [0x14447a580(0)+0x118]->
  // [0xa8] (CBS_Settings CDO MaxNestedScriptDepth; cooked DefaultGame.ini
  // value 8 per analysis/metadata/engine.json); negative limits are clamped
  // to 0 (test r8d,r8d; cmovs r8d,r12d) and therefore reject every RunScript.
  // The walk counter (esi) is the number of active frames in the call chain;
  // the host maps it to the frames whose script differs from the run origin.
  int depth_limit = config_.nested_script_depth_limit;
  if (depth_limit < 0) {
    depth_limit = 0;  // cmovs r8d,r12d at 0x14448ed8d
  }
  std::size_t nested_depth = 0;
  if (!chain.empty()) {
    for (std::size_t i = 1; i < chain.size(); ++i) {
      if (chain[i] != chain[0]) {
        ++nested_depth;
      }
    }
  }
  if (static_cast<int>(nested_depth) >= depth_limit) {
    // 0x14756c4a0 "the nested script depth limit of %d was reached", formatted
    // with the clamped limit r8d.
    char message[160];
    std::snprintf(message, sizeof(message),
                  "the nested script depth limit of %d was reached",
                  depth_limit);
    append_diagnostic(message, "0x14756c4a0");
    return false;
  }

  // Success: copies target root command array into SubCommands, stores the
  // target asset version, binds ctx and pushes the nested SubCommands frame.
  const std::vector<int> sub_commands = asset_root(target);
  cmd.sub_commands = sub_commands;
  cmd.ctx_bound = true;
  const std::optional<int64_t> version = source_version(target);
  if (version.has_value()) {
    cmd.has_run_script_version = true;
    cmd.run_script_version = *version;
  }
  frames_.emplace_back(target, sub_commands, 0, "run_script");
  nested_frame_pushed_ = true;
  run_stack_ = chain;
  run_stack_.push_back(target);
  RunEvent event;
  event.tick = ticks_;
  event.kind = "run_script";
  event.asset_path = cmd.asset_path;
  event.export_index = cmd.export_index;
  event.target_asset = target;
  event.frame_pushed = true;
  events_.push_back(std::move(event));
  return true;
}

bool RecoveredVm::exec_wait(RuntimeCommand& cmd) {
  if (cmd.export_value == nullptr) {
    set_error("command export missing for " + cmd.class_name);
    return false;
  }
  // 0x14448f1f0: movss xmm1, dword ptr [rcx+0x80] loads float Seconds and
  // calls wait_helper 0x144486710; ctor 0x14448f1b0 defaults Seconds=0.0f.
  // MaxWaitSeconds is not read by this command. AL=1 (mov al,1) after the
  // call. The float is kept as float32, matching the native field.
  const float seconds = static_cast<float>(
      property_number(*cmd.export_value, "Seconds", 0.0));
  cmd.wait_seconds = seconds;
  wait_helper(cmd, seconds);
  return true;
}

void RecoveredVm::wait_helper(RuntimeCommand& cmd, float seconds) {
  // 0x144486710 (623 bytes) wait_helper(rcx=cmd, xmm1=float delay):
  //  * 0x14448672a calls cmd_init 0x144486310, which clears cmd+0x4d and
  //    cancels any previous timer (cmd+0x50 handle, callback at cmd+0x38,
  //    0x142f3cdc0/0x142f42cc0).
  //  * 0x144486733 sets cmd+0x4d = 1 (wait flag).
  //  * 0x144486737 resolves the weak context cmd+0x30 via 0x141504aa0; when
  //    ctx is non-null and ctx+0x135 (aborting) is non-zero (0x144486744
  //    cmp byte ptr [rax+0x135],0), xorps xmm6,xmm6 forces delay 0.0f.
  //  * 0x14448675e calls [cmd->vtable+0x170](cmd) to obtain the timer manager.
  //    - Manager non-null (0x144486770): delay > 0.0f (comiss xmm6,xmm7 ; ja)
  //      calls 0x144485d00(callback=0x144486980 [lea r9 at 0x1444867a5],
  //      cmd, delay); delay <= 0 calls 0x144485fc0 and stores the handle at
  //      cmd+0x50.
  //    - Manager null (0x1444867f4): maxss xmm6,0 clamps delay to >= 0,
  //      allocates a 0x28-byte closure via 0x141166460, installs callback
  //      0x144486cf0 at closure+0x20 ([rip+0x459] at 0x144486890), calls
  //      0x141161720(..., delay, ...) and stores the handle at cmd+0x58.
  //  Host model: no timer manager object exists, so config_.wait_timer_manager_available
  //  selects the normal manager path (default) or the allocation fallback.
  cmd.wait_flag = 0;  // cmd_init 0x144486310 clears cmd+0x4d
  cmd.wait_delay_seconds = 0.0f;
  cmd.wait_aborted = false;
  cmd.wait_timer_allocated = false;
  cmd.wait_callback_registered = false;
  cmd.wait_flag = 1;  // 0x144486733 mov byte ptr [rbx+0x4d],1
  const bool context_aborting =
      state_ == VmState::Aborting || state_ == VmState::Stopped;
  if (context_aborting) {
    // ctx+0x135 aborting -> xorps xmm6,xmm6
    cmd.wait_aborted = true;
    seconds = 0.0f;
  }
  cmd.wait_delay_seconds = seconds;
  if (config_.wait_timer_manager_available) {
    // Both manager sub-paths pass callback 0x144486980 (lea r9 at 0x1444867a5)
    // and store the timer handle at cmd+0x50.
    cmd.wait_callback_registered = true;
    if (seconds > 0.0f) {
      // 0x144485d00(manager, ..., cmd, callback 0x144486980, delay, loop=0)
    } else {
      // 0x144485fc0(manager, ..., cmd, callback 0x144486980)
    }
  } else {
    // 0x144486820 maxss xmm6,xmm7 (delay clamped to >= 0)
    if (!(seconds > 0.0f)) {
      seconds = 0.0f;
    }
    cmd.wait_delay_seconds = seconds;
    // 0x141166460(size 0x28): timer closure; callback 0x144486cf0 at +0x20;
    // 0x141161720(manager, ..., delay, ...); handle stored at cmd+0x58.
    cmd.wait_timer_allocated = true;
    cmd.wait_callback_registered = true;
  }
}

bool RecoveredVm::exec_call_function(RuntimeCommand& cmd) {
  if (cmd.export_value == nullptr) {
    set_error("command export missing for " + cmd.class_name);
    return false;
  }
  // 0x14448da90 (1245 bytes) CBS_Command_CallFunction::Execute:
  //  * 0x144486a90(cmd, &out) resolves the active context (fail -> AL=0).
  //  * 0x141504aa0(active_context+0x80) resolves the weak target object.
  //  * 0x1414ca610(target, FunctionName) finds the UFunction.
  //  * Parameter metadata is collected/validated, Args are converted by
  //    0x14448d3f0, ProcessEvent is invoked through vtable slot +0x250 at
  //    0x14448dd45 / 0x14448deb2, and the post-call destructor loop calls
  //    vtable +0x138 (0x14448df06). The handler always returns AL=0
  //    (xor al,al at 0x14448df42), so pump runs post_exec synchronously.
  // The full recovered body is implemented in recovered_cbs_control.cpp
  // (cbs_command_call_function_execute) and wired here.
  const std::string function_name =
      property_string(*cmd.export_value, "FunctionName", "");
  const Json* args = cmd.export_value->property("Args");
  recovered::CallFunctionCommandView view;
  view.function_name_nonzero = !function_name.empty();
  view.function_name = function_name;
  if (args != nullptr && args->is_array()) {
    for (const Json& raw_arg : args->as_array()) {
      recovered::CallArgument arg;
      const Json* kind_value = nullptr;
      const Json* text_value = nullptr;
      if (raw_arg.is_object()) {
        kind_value = raw_arg.find("Kind");
        text_value = raw_arg.find("Text");
        if (kind_value == nullptr || text_value == nullptr) {
          const Json* props = raw_arg.find("properties");
          if (props != nullptr && props->is_object()) {
            kind_value = props->find("Kind");
            text_value = props->find("Text");
          }
        }
      }
      if (kind_value != nullptr) {
        if (kind_value->is_string()) {
          recovered::CallArgumentKind parsed = recovered::CallArgumentKind::Bool;
          if (recovered::parse_call_argument_kind(kind_value->as_string(), parsed)) {
            arg.kind = parsed;
          }
        } else if (kind_value->is_integer()) {
          const int64_t raw_kind = kind_value->as_int();
          if (raw_kind >= 0 && raw_kind <= 3) {
            arg.kind = static_cast<recovered::CallArgumentKind>(raw_kind);
          }
        }
      }
      if (text_value != nullptr && text_value->is_string()) {
        arg.text = text_value->as_string();
      }
      view.args.push_back(std::move(arg));
    }
  }
  recovered::CallFunctionEnvironment env;
  if (config_.call_function_env) {
    env = config_.call_function_env(function_name, args, *this);
  } else {
    // Default host environment: resolved active context and target object, a
    // UFunction named FunctionName with no parameters.
    env.active_context_resolved = true;
    env.target_object_resolved = true;
    env.function_found = true;
    env.function.name = function_name;
    env.function.parms_size = 0;
  }
  last_call_function_result_ =
      recovered::cbs_command_call_function_execute(view, env);
  RunEvent event;
  event.tick = ticks_;
  event.kind = "call_function";
  event.asset_path = cmd.asset_path;
  event.export_index = cmd.export_index;
  event.function_name = function_name;
  event.args_count = static_cast<int>(view.args.size());
  events_.push_back(std::move(event));
  return false;  // xor al,al at 0x14448df42
}

bool RecoveredVm::default_native_outcome(
    const std::string& class_name, const CommandContract& contract) const {
  if (config_.native_yield_policy == NativeYieldPolicy::Yield) {
    return true;
  }
  if (config_.native_yield_policy == NativeYieldPolicy::Complete) {
    return false;
  }
  if (class_name == "CBS_Command_Dialogue") {
    return true;
  }
  if (class_name == "BCS_ChobiCommand_Dialogue" ||
      class_name == "BCS_ChobiCommand_DialogueNoVoice" ||
      class_name == "BCS_ChobiCommand_VoiceSyncDialogue") {
    return true;
  }
  if (class_name == "BCS_ChobiCommand_AcceptDialogue" ||
      class_name == "BCS_ChobiCommand_ChoiceDialogue" ||
      class_name == "BCS_ChobiCommand_WaitChoice" ||
      class_name == "BCS_ChobiCommand_WaitChoiceWithHelp" ||
      class_name == "BCS_ChobiCommand_WaitNext") {
    return true;
  }
  const std::string_view return_class(contract.return_class);
  if (return_class == "returns_false") {
    return false;
  }
  if (return_class == "returns_true") {
    return true;
  }
  // Dynamic / true-and-false native handlers choose the deterministic yield
  // policy and auto-resume through the async callback path.
  return true;
}

bool RecoveredVm::execute_command(RuntimeCommand& cmd) {
  const std::string& class_name = cmd.class_name;
  if (is_condition_class(class_name)) {
    set_error("condition used as command: " + class_name);
    return false;
  }
  const CommandContract* contract = find_command_contract(class_name);
  if (contract == nullptr) {
    set_error("unknown command class: " + class_name);
    return false;
  }
  if (class_name == "CBS_Command_If") {
    return exec_if(cmd);
  }
  if (class_name == "CBS_Command_Switch") {
    return exec_switch(cmd);
  }
  if (class_name == "CBS_Command_Case" || class_name == "CBS_Command_Weight") {
    return push_property(cmd, "Commands", "nested");
  }
  if (class_name == "CBS_Command_Random") {
    return exec_random(cmd);
  }
  if (class_name == "CBS_Command_RunScript") {
    return exec_run_script(cmd);
  }
  if (class_name == "CBS_Command_Jump") {
    // CBS_Command_Jump Execute 0x14448e4d0: resolves the weak context at
    // cmd+0x30 (0x141504aa0); if non-null calls jump_register 0x14448aa80
    // (ctx, cmd) which stores ctx+0xb8 = cmd only when its guards pass. The
    // handler returns AL=0 so the pump runs post_exec, which consumes
    // ctx+0xb8 through jump_handler 0x144488c50.
    (void)jump_register(cmd);
    return false;
  }
  if (class_name == "CBS_Command_Comment" ||
      class_name == "CBS_Command_Label" ||
      class_name == "CBS_Command_Log") {
    // Shared no-op leaf (xor al,al; ret, 3 bytes): completes synchronously.
    return false;
  }
  if (class_name == "CBS_Command_Wait") {
    return exec_wait(cmd);
  }
  if (class_name == "CBS_Command_CallFunction") {
    return exec_call_function(cmd);
  }
  if (std::string_view(contract->family) == "BP") {
    // Base slot84 thunk 0x144486700 -> 0x1444807a0 dispatches the Blueprint
    // ImplementableEvent through ProcessEvent and returns 1 (yield). The
    // decoded ubergraph program metadata is recorded for trace/regression use.
    BpExecution execution;
    execution.class_name = class_name;
    execution.asset_path = cmd.asset_path;
    execution.export_index = cmd.export_index;
    execution.entry_offset = contract->bp_entry_offset;
    execution.step_count = contract->bp_steps;
    execution.latent_resume_pc = contract->bp_latent_resume_pc;
    bp_executions_.push_back(std::move(execution));
    return true;
  }
  return default_native_outcome(class_name, *contract);
}

}  // namespace recovered_vm
}  // namespace story
}  // namespace dg
