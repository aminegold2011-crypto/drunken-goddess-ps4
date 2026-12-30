// Standalone EventScript VM driven by the p09 recovered contract (task p17,
// helper agent-29). See recovered_vm.hpp for the recovered semantics summary.
#include "dg/story/recovered_vm.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <deque>
#include <map>
#include <optional>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace dg {
namespace story {
namespace recovered_vm {

#include "recovered_vm_table.inc"

namespace {

// Native Random / CBS_Condition_Random materialises 3.051851e-05 as float32
// 0x38000100 and multiplies in double precision: 32767 * c = 0.9999999990686774.
constexpr double kRandScale = 3.0518509447574615e-05;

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

bool RecoveredVm::jump_handler(const RuntimeCommand& cmd) {
  if (cmd.generation != generation_ || state_ == VmState::Aborting ||
      state_ == VmState::Stopped) {
    return false;
  }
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
    probability = std::max(0.0, std::min(1.0, probability));
    const double roll = std::max(
        0.0, std::min(1.0,
                      static_cast<double>(config_.rng_int & 0x7fff) *
                          kRandScale));
    return roll < probability;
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
  // 0x1444afbb0: empty condition array returns false; AND over entries with
  // early exit on the first false result.
  if (refs.empty()) {
    return false;
  }
  for (int index : refs) {
    const ConditionResult result =
        evaluate_condition_export(asset_path, index);
    if (!result.value) {
      return false;
    }
  }
  return true;
}

SwitchMatchResult RecoveredVm::switch_case_match(
    std::string_view asset_path, int case_export_index) {
  // 0x14448e290: generation/state guard returns ret=0 (abort); false condition
  // returns ret=1, matched=false; all true returns ret=1, matched=true.
  const int expected_generation = generation_;
  const Export* export_value = lookup_export(asset_path, case_export_index);
  if (export_value == nullptr) {
    set_error("unknown switch case export " +
              std::to_string(case_export_index) + " in " +
              std::string(asset_path));
    return {0, false};
  }
  const std::vector<int> cond_refs =
      property_refs(*export_value, "Conditions");
  for (int index : cond_refs) {
    if (generation_ != expected_generation ||
        state_ == VmState::Aborting || state_ == VmState::Stopped) {
      return {0, false};
    }
    const ConditionResult result =
        evaluate_condition_export(asset_path, index);
    if (!result.value) {
      return {1, false};
    }
  }
  if (generation_ != expected_generation || state_ == VmState::Aborting ||
      state_ == VmState::Stopped) {
    return {0, false};
  }
  return {1, true};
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
  if (cmd.export_value == nullptr) {
    set_error("command export missing for " + cmd.class_name);
    return false;
  }
  const std::vector<int> candidate_refs =
      property_refs(*cmd.export_value, "Candidates");
  std::vector<double> weights;
  weights.reserve(candidate_refs.size());
  for (int candidate_index : candidate_refs) {
    const Export* candidate =
        lookup_export(cmd.asset_path, candidate_index);
    if (candidate == nullptr) {
      set_error("unknown random candidate export " +
                std::to_string(candidate_index) + " in " + cmd.asset_path);
      return false;
    }
    // CBS_Command_Weight ctor default Weight = 1.0f (0x3f800000); omitted
    // Weight properties materialise that default. A present non-numeric value
    // fails the float() conversion and is treated as a zero weight, matching
    // the p09 reference model.
    double weight = 1.0;
    if (const Json* raw_weight = candidate->property("Weight")) {
      if (raw_weight->is_number()) {
        weight = raw_weight->as_double();
      } else if (raw_weight->is_bool()) {
        weight = raw_weight->as_bool() ? 1.0 : 0.0;
      } else {
        weight = 0.0;
      }
    }
    if (!(weight > 0.0) || std::isnan(weight) || std::isinf(weight)) {
      weight = 0.0;
    }
    weights.push_back(weight);
  }
  double total = 0.0;
  for (double weight : weights) {
    total += weight;
  }
  if (total <= 0.0) {
    return false;
  }
  const double roll = std::max(
      0.0, std::min(1.0,
                    static_cast<double>(config_.rng_int & 0x7fff) *
                        kRandScale));
  int pick = -1;
  double cumulative = 0.0;
  for (std::size_t i = 0; i < weights.size(); ++i) {
    const double weight = weights[i];
    if (weight <= 0.0) {
      continue;
    }
    pick = static_cast<int>(i);
    cumulative += weight;
    if (roll * total < cumulative) {
      break;
    }
  }
  if (pick < 0) {
    return false;
  }
  const int chosen = candidate_refs[static_cast<std::size_t>(pick)];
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
    // 0x14756c310 "the script asset could not be resolved". The distinct
    // 0x14756c360 "the target script is not compiled: %s" path belongs to the
    // resolve+not-compiled branch; every asset present in this decoded library
    // is already compiled, so only unresolved targets reach this diagnostic.
    append_diagnostic("the script asset could not be resolved", "0x14756c310");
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
  if (config_.nested_script_depth_limit >= 0) {
    std::size_t nested_depth = 0;
    if (!chain.empty()) {
      for (std::size_t i = 0; i < chain.size(); ++i) {
        if (chain[i] != chain[0]) {
          ++nested_depth;
        }
      }
    }
    if (nested_depth >=
        static_cast<std::size_t>(config_.nested_script_depth_limit)) {
      append_diagnostic("the nested script depth limit was reached",
                        "0x14756c4a0");
      return false;
    }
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
  // 0x14448f1f0: loads float Seconds (+0x80) and tail-calls wait_helper
  // 0x144486710; ctor 0x14448f1b0 defaults Seconds=0.0. MaxWaitSeconds is not
  // read by this command. The p09 reference model forwards the raw Seconds
  // value (ctx+0x135 aborting is what forces delay 0 in wait_helper).
  cmd.wait_flag = 1;
  cmd.wait_seconds = property_number(*cmd.export_value, "Seconds", 0.0);
  return true;
}

bool RecoveredVm::exec_call_function(RuntimeCommand& cmd) {
  if (cmd.export_value == nullptr) {
    set_error("command export missing for " + cmd.class_name);
    return false;
  }
  // 0x14448e030: resolves active context, UFunction by name, validates Args
  // against parameter metadata, calls ProcessEvent; decompiled return is void
  // so AL is zero and post_exec completes the command synchronously.
  RunEvent event;
  event.tick = ticks_;
  event.kind = "call_function";
  event.asset_path = cmd.asset_path;
  event.export_index = cmd.export_index;
  event.function_name = property_string(*cmd.export_value, "FunctionName", "");
  const Json* args = cmd.export_value->property("Args");
  event.args_count =
      (args != nullptr && args->is_array())
          ? static_cast<int>(args->as_array().size())
          : 0;
  events_.push_back(std::move(event));
  return false;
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
    // 0x14448e7a0 registers ctx+0xb8 and always returns 0 so the pump runs
    // post_exec, which consumes the registered Jump target.
    jump_target_ = &cmd;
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
