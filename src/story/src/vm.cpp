#include "dg/story/vm.hpp"

#include <algorithm>
#include <cmath>
#include <utility>

#include "dg/story/command_handlers.hpp"

namespace dg {
namespace story {

namespace {

enum class CompareOp {
  Equal,
  NotEqual,
  Less,
  LessOrEqual,
  Greater,
  GreaterOrEqual,
};

std::string_view after_colon(std::string_view text) {
  const std::size_t pos = text.rfind(':');
  if (pos == std::string_view::npos) {
    return text;
  }
  return text.substr(pos + 1);
}

std::string_view chobi_short_name(std::string_view class_name) {
  constexpr std::string_view prefix = "BCS_ChobiCondition_";
  if (class_name.size() > prefix.size() &&
      class_name.substr(0, prefix.size()) == prefix) {
    return class_name.substr(prefix.size());
  }
  return class_name;
}

bool parse_compare_op(const Export& condition, CompareOp& op,
                      std::string& error) {
  const Json* value = condition.property("Op");
  if (value == nullptr || value->is_null()) {
    op = CompareOp::Equal;
    return true;
  }
  if (value->is_integer()) {
    switch (value->as_int()) {
      case 0: op = CompareOp::Equal; return true;
      case 1: op = CompareOp::NotEqual; return true;
      case 2: op = CompareOp::Less; return true;
      case 3: op = CompareOp::LessOrEqual; return true;
      case 4: op = CompareOp::Greater; return true;
      case 5: op = CompareOp::GreaterOrEqual; return true;
      default: break;
    }
    error = "unknown ECBS_CompareOp value " + std::to_string(value->as_int());
    return false;
  }
  if (!value->is_string()) {
    error = "Op property must be enum string or integer";
    return false;
  }
  const std::string_view name = after_colon(value->as_string());
  if (name == "Equal") op = CompareOp::Equal;
  else if (name == "NotEqual") op = CompareOp::NotEqual;
  else if (name == "Less") op = CompareOp::Less;
  else if (name == "LessOrEqual") op = CompareOp::LessOrEqual;
  else if (name == "Greater") op = CompareOp::Greater;
  else if (name == "GreaterOrEqual") op = CompareOp::GreaterOrEqual;
  else {
    error = "unknown ECBS_CompareOp name: " + value->as_string();
    return false;
  }
  return true;
}

bool compare_int(int64_t lhs, CompareOp op, int64_t rhs) {
  switch (op) {
    case CompareOp::Equal: return lhs == rhs;
    case CompareOp::NotEqual: return lhs != rhs;
    case CompareOp::Less: return lhs < rhs;
    case CompareOp::LessOrEqual: return lhs <= rhs;
    case CompareOp::Greater: return lhs > rhs;
    case CompareOp::GreaterOrEqual: return lhs >= rhs;
  }
  return false;
}

template <typename Map>
bool lookup_string_or_short(const Map& map, const std::string& full_key,
                            std::string_view short_key,
                            typename Map::mapped_type& out) {
  auto it = map.find(full_key);
  if (it != map.end()) {
    out = it->second;
    return true;
  }
  if (short_key != std::string_view(full_key)) {
    it = map.find(std::string(short_key));
    if (it != map.end()) {
      out = it->second;
      return true;
    }
  }
  return false;
}

Json make_base_payload(const Export& export_value) {
  Json::Object object;
  object["class_name"] = Json(export_value.class_name);
  object["properties"] = export_value.properties;
  return Json(std::move(object));
}

void copy_property(Json& payload, const Export& export_value,
                   std::string_view source_key, std::string_view target_key) {
  const Json* value = export_value.property(source_key);
  if (value != nullptr) {
    payload.set(std::string(target_key), *value);
  }
}

}  // namespace

const char* status_name(VmStatus status) {
  switch (status) {
    case VmStatus::Idle: return "Idle";
    case VmStatus::Running: return "Running";
    case VmStatus::WaitingTimer: return "WaitingTimer";
    case VmStatus::WaitingAdvance: return "WaitingAdvance";
    case VmStatus::WaitingChoice: return "WaitingChoice";
    case VmStatus::WaitingExternal: return "WaitingExternal";
    case VmStatus::Finished: return "Finished";
    case VmStatus::Fault: return "Fault";
  }
  return "Unknown";
}

bool evaluate_condition(const Export& condition, const ConditionContext& context,
                        std::string* error) {
  if (error != nullptr) {
    error->clear();
  }
  std::string local_error;
  bool result = false;
  bool handled = false;
  const std::string& cls = condition.class_name;

  if (cls == "CBS_Condition_ArgBool") {
    const std::string key = property_string(condition, "Key");
    const auto it = context.bools.find(key);
    if (it == context.bools.end()) {
      local_error = "ArgBool key not set: " + key;
      result = false;
    } else {
      result = it->second;
    }
    handled = true;
  } else if (cls == "CBS_Condition_ArgInt") {
    const std::string key = property_string(condition, "Key");
    const auto it = context.ints.find(key);
    if (it == context.ints.end()) {
      local_error = "ArgInt key not set: " + key;
      result = false;
    } else {
      CompareOp op = CompareOp::Equal;
      std::string op_error;
      if (!parse_compare_op(condition, op, op_error)) {
        local_error = op_error;
        result = false;
      } else {
        const int64_t expected = property_int(condition, "Value", 0);
        result = compare_int(it->second, op, expected);
      }
    }
    handled = true;
  } else if (cls == "CBS_Condition_ResultIndex") {
    CompareOp op = CompareOp::Equal;
    std::string op_error;
    if (!parse_compare_op(condition, op, op_error)) {
      local_error = op_error;
      result = false;
    } else {
      // Inferred one-based option index default: WaitChoice result N matches
      // cases with Value omitted (=1), 2, ... N against WaitChoice counts.
      const int64_t expected = property_int(condition, "Value", 1);
      result = compare_int(context.result_index, op, expected);
    }
    handled = true;
  } else {
    // Host override for Chobi (or any custom) condition predicates.
    if (context.evaluator) {
      const std::optional<bool> overridden =
          context.evaluator(cls, condition.properties);
      if (overridden.has_value()) {
        result = *overridden;
        handled = true;
      }
    }
    if (!handled &&
        (cls.rfind("BCS_ChobiCondition_", 0) == 0 ||
         cls.find("Condition") != std::string::npos)) {
      const std::string_view short_name = chobi_short_name(cls);
      bool value = false;
      if (lookup_string_or_short(context.bools, cls, short_name, value)) {
        result = value;
        handled = true;
      } else {
        const Json* value_property = condition.property("Value");
        const Json* op_property = condition.property("Op");
        if (value_property != nullptr && value_property->is_string()) {
          std::string actual;
          if (lookup_string_or_short(context.strings, cls, short_name,
                                     actual)) {
            const std::string expected = value_property->as_string();
            result = (actual == expected) ||
                     (after_colon(actual) == after_colon(expected));
            handled = true;
          } else {
            local_error = "condition string input not set: " + cls;
          }
        } else {
          int64_t actual_int = 0;
          if (lookup_string_or_short(context.ints, cls, short_name,
                                     actual_int)) {
            if (value_property != nullptr || op_property != nullptr) {
              CompareOp op = CompareOp::Equal;
              std::string op_error;
              if (!parse_compare_op(condition, op, op_error)) {
                local_error = op_error;
                result = false;
              } else {
                const int64_t expected = property_int(condition, "Value", 0);
                result = compare_int(actual_int, op, expected);
              }
            } else {
              result = (actual_int != 0);
            }
            handled = true;
          } else {
            local_error = "condition int/bool input not set: " + cls;
          }
        }
      }
    }
    if (!handled) {
      if (local_error.empty()) {
        local_error = "unknown condition class: " + cls;
      }
    }
  }

  if (property_bool(condition, "bNegate", false)) {
    result = !result;
  }
  if (error != nullptr) {
    *error = local_error;
  }
  return result;
}

ScriptVm::ScriptVm(const ScriptLibrary& library, VmConfig config)
    : library_(&library), config_(config) {
  rng_state_ = config_.random_seed;
}

void ScriptVm::set_event_sink(EventSink sink) { sink_ = std::move(sink); }

bool ScriptVm::start(std::string_view script_path_or_alias) {
  const Script* script =
      library_ != nullptr ? library_->find(script_path_or_alias) : nullptr;
  frames_.clear();
  events_.clear();
  diagnostics_.clear();
  last_error_.clear();
  status_ = VmStatus::Idle;
  timer_remaining_ = 0.0;
  choice_count_ = 0;
  waiting_tag_.clear();
  wait_reason_.clear();
  conditions_.result_index = 0;
  rng_state_ = config_.random_seed;
  next_event_sequence_ = 1;
  executed_commands_ = 0;
  unknown_commands_ = 0;
  current_export_ = nullptr;

  if (script == nullptr) {
    status_ = VmStatus::Fault;
    last_error_ = "script not found: " + std::string(script_path_or_alias);
    diagnostics_.push_back(last_error_);
    return false;
  }
  Frame frame;
  frame.script = script;
  frame.commands = script->execution_order;
  frame.pc = 0;
  frame.top_level = true;
  frames_.push_back(std::move(frame));
  status_ = VmStatus::Running;
  Json::Object payload;
  payload["script_path"] = Json(script->asset_path);
  payload["root_export_index"] = Json(script->root_export_index);
  emit_event("script_started", script->asset_path, nullptr,
             Json(std::move(payload)));
  return true;
}

VmStatus ScriptVm::run(std::string_view script_path_or_alias,
                       double dt_seconds) {
  if (!start(script_path_or_alias)) {
    return status_;
  }
  return step(dt_seconds);
}

VmStatus ScriptVm::step(double dt_seconds) {
  if (dt_seconds < 0.0) {
    dt_seconds = 0.0;
  }
  if (status_ == VmStatus::WaitingTimer) {
    if (timer_remaining_ > 0.0) {
      if (dt_seconds + 1e-12 < timer_remaining_) {
        timer_remaining_ -= dt_seconds;
        return status_;
      }
      timer_remaining_ = 0.0;
    }
    status_ = VmStatus::Running;
    wait_reason_.clear();
    choice_count_ = 0;
    waiting_tag_.clear();
  }
  if (status_ != VmStatus::Running) {
    return status_;
  }

  uint64_t executed_this_step = 0;
  while (status_ == VmStatus::Running) {
    if (frames_.empty()) {
      status_ = VmStatus::Finished;
      current_export_ = nullptr;
      break;
    }
    Frame& frame = frames_.back();
    if (frame.pc >= frame.commands.size()) {
      const bool top = frame.top_level;
      const Script* script = frame.script;
      frames_.pop_back();
      current_export_ = nullptr;
      if (top && script != nullptr) {
        Json::Object payload;
        payload["script_path"] = Json(script->asset_path);
        payload["root_export_index"] = Json(script->root_export_index);
        emit_event("script_finished", script->asset_path, nullptr,
                   Json(std::move(payload)));
      }
      continue;
    }
    const int command_id = frame.commands[frame.pc++];
    const Script* script = frame.script;
    const Export* export_value =
        script != nullptr ? script->find_export(command_id) : nullptr;
    if (export_value == nullptr) {
      add_diagnostic("missing export reference " + std::to_string(command_id));
      continue;
    }
    current_export_ = export_value;
    ++executed_commands_;
    ++executed_this_step;
    if (executed_this_step > config_.max_commands_per_step) {
      fault("max_commands_per_step exceeded (possible infinite loop)");
      break;
    }
    const Flow flow = dispatch(*export_value);
    if (flow == Flow::Stop) {
      break;
    }
  }
  return status_;
}

VmStatus ScriptVm::advance() {
  if (status_ != VmStatus::WaitingAdvance) {
    return status_;
  }
  status_ = VmStatus::Running;
  wait_reason_.clear();
  choice_count_ = 0;
  waiting_tag_.clear();
  timer_remaining_ = 0.0;
  return step(0.0);
}

VmStatus ScriptVm::choose(int one_based_index) {
  if (status_ != VmStatus::WaitingChoice) {
    return status_;
  }
  if (one_based_index < 1 || one_based_index > choice_count_) {
    add_diagnostic("choice out of range: " + std::to_string(one_based_index) +
                   " (expected 1.." + std::to_string(choice_count_) + ")");
    return status_;
  }
  Json::Object payload;
  payload["choice_index"] = Json(one_based_index);
  payload["choice_count"] = Json(choice_count_);
  const Script* script = current_frame_script();
  emit_event("choice_selected", script != nullptr ? script->asset_path : "",
             nullptr, Json(std::move(payload)));
  conditions_.result_index = one_based_index;
  status_ = VmStatus::Running;
  wait_reason_.clear();
  choice_count_ = 0;
  waiting_tag_.clear();
  timer_remaining_ = 0.0;
  return step(0.0);
}

VmStatus ScriptVm::deliver_event(std::string_view tag) {
  if (status_ != VmStatus::WaitingExternal) {
    return status_;
  }
  if (!waiting_tag_.empty() && waiting_tag_ != tag) {
    add_diagnostic("event tag mismatch: got '" + std::string(tag) +
                   "', expected '" + waiting_tag_ + "'");
    return status_;
  }
  Json::Object payload;
  payload["tag"] = Json(std::string(tag));
  payload["expected"] = Json(waiting_tag_);
  const Script* script = current_frame_script();
  emit_event("external_event", script != nullptr ? script->asset_path : "",
             nullptr, Json(std::move(payload)));
  status_ = VmStatus::Running;
  waiting_tag_.clear();
  wait_reason_.clear();
  choice_count_ = 0;
  timer_remaining_ = 0.0;
  return step(0.0);
}

VmStatus ScriptVm::resume_external() {
  if (status_ != VmStatus::WaitingExternal) {
    return status_;
  }
  Json::Object payload;
  payload["reason"] = Json(wait_reason_);
  payload["expected"] = Json(waiting_tag_);
  const Script* script = current_frame_script();
  emit_event("external_resume", script != nullptr ? script->asset_path : "",
             nullptr, Json(std::move(payload)));
  status_ = VmStatus::Running;
  waiting_tag_.clear();
  wait_reason_.clear();
  choice_count_ = 0;
  timer_remaining_ = 0.0;
  return step(0.0);
}

const Script* ScriptVm::current_script() const {
  return current_frame_script();
}

const Export* ScriptVm::current_export() const { return current_export_; }

const Script* ScriptVm::current_frame_script() const {
  if (frames_.empty()) {
    return nullptr;
  }
  return frames_.back().script;
}

void ScriptVm::emit_event(std::string kind, const std::string& script_path,
                          const Export* export_value, Json payload) {
  OutputEvent event;
  event.sequence = next_event_sequence_++;
  event.kind = std::move(kind);
  event.script_path = script_path;
  if (export_value != nullptr) {
    event.command_class = export_value->class_name;
    event.command_name = export_value->name;
    event.export_index = export_value->export_index;
  }
  event.payload = std::move(payload);
  events_.push_back(std::move(event));
  if (sink_) {
    sink_(events_.back());
  }
}

void ScriptVm::emit_command_event(std::string kind,
                                  const Export& export_value, Json payload) {
  const Script* script = current_frame_script();
  emit_event(std::move(kind), script != nullptr ? script->asset_path : "",
             &export_value, std::move(payload));
}

void ScriptVm::add_diagnostic(std::string message) {
  diagnostics_.push_back(std::move(message));
}

void ScriptVm::fault(std::string message) {
  status_ = VmStatus::Fault;
  last_error_ = std::move(message);
  diagnostics_.push_back(last_error_);
}

void ScriptVm::push_commands_frame(const Script* script,
                                   std::vector<int> commands, bool top_level) {
  Frame frame;
  frame.script = script;
  frame.commands = std::move(commands);
  frame.pc = 0;
  frame.top_level = top_level;
  frames_.push_back(std::move(frame));
}

ScriptVm::Flow ScriptVm::enter_timer_wait(double seconds) {
  if (!(seconds > 0.0)) {
    return Flow::Continue;
  }
  timer_remaining_ = seconds;
  choice_count_ = 0;
  waiting_tag_.clear();
  wait_reason_ = "timer";
  status_ = VmStatus::WaitingTimer;
  return Flow::Stop;
}

uint64_t ScriptVm::next_random() {
  rng_state_ += 0x9E3779B97F4A7C15ULL;
  uint64_t z = rng_state_;
  z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
  z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
  return z ^ (z >> 31);
}

double ScriptVm::uniform01() {
  return static_cast<double>(next_random() >> 11) *
         (1.0 / 9007199254740992.0);
}

bool ScriptVm::evaluate_condition_refs(const std::vector<int>& refs,
                                       bool& result) {
  result = true;
  const Script* script = current_frame_script();
  if (script == nullptr) {
    result = false;
    return false;
  }
  for (int ref : refs) {
    const Export* condition = script->find_export(ref);
    if (condition == nullptr) {
      add_diagnostic("condition reference missing export " +
                     std::to_string(ref));
      result = false;
      continue;
    }
    std::string error;
    const bool value = evaluate_condition(*condition, conditions_, &error);
    if (!error.empty()) {
      add_diagnostic("condition " + condition->class_name + ": " + error);
    }
    if (!value) {
      result = false;
    }
  }
  return result;
}

ScriptVm::Flow ScriptVm::dispatch(const Export& export_value) {
  const std::string& cls = export_value.class_name;

  if (cls == "CBS_Command_Comment" || cls == "CBS_Command_Label") {
    return Flow::Continue;
  }
  if (cls == "CBS_Command_Case") {
    return handle_case(export_value);
  }
  if (cls == "CBS_Command_Weight") {
    return handle_weight(export_value);
  }
  if (cls == "CBS_Command_If") {
    return handle_if(export_value);
  }
  if (cls == "CBS_Command_Switch") {
    return handle_switch(export_value);
  }
  if (cls == "CBS_Command_Random") {
    return handle_random(export_value);
  }
  if (cls == "CBS_Command_RunScript") {
    return handle_run_script(export_value);
  }
  if (cls == "CBS_Command_Jump") {
    return handle_jump(export_value);
  }
  if (cls == "CBS_Command_Log") {
    return handle_log(export_value);
  }
  if (cls == "CBS_Command_CallFunction") {
    return handle_call_function(export_value);
  }
  if (cls == "CBS_Command_Wait") {
    return handle_wait_seconds(export_value, "wait");
  }

  if (cls == "BCS_ChobiCommand_Dialogue" ||
      cls == "BCS_ChobiCommand_DialogueNoVoice" ||
      cls == "BCS_ChobiCommand_AcceptDialogue" ||
      cls == "BCS_ChobiCommand_ChoiceDialogue" ||
      cls == "BCS_ChobiCommand_VoiceSyncDialogue") {
    return handle_dialogue(export_value);
  }
  if (cls == "BCS_ChobiCommand_WaitNext") {
    return handle_wait_next(export_value);
  }
  if (cls == "BCS_ChobiCommand_WaitConfirm") {
    return handle_wait_confirm(export_value);
  }
  if (cls == "BCS_ChobiCommand_WaitChoice" ||
      cls == "BCS_ChobiCommand_WaitChoiceWithHelp") {
    return handle_wait_choice(export_value);
  }
  if (cls == "BCS_ChobiCommand_WaitEvent") {
    return handle_wait_event(export_value);
  }
  if (cls == "BCS_ChobiCommand_WaitScriptTime") {
    return handle_wait_seconds(export_value, "wait_script_time");
  }
  if (cls == "BCS_ChobiCommand_WaitMovieTime") {
    return handle_wait_seconds(export_value, "wait_movie_time");
  }
  if (cls == "BCS_ChobiCommand_WaitPickKeyItems") {
    return handle_external(export_value, "wait_pick_key_items");
  }
  if (cls == "BCS_ChobiCommand_WaitSelectGlass") {
    return handle_external(export_value, "wait_select_glass");
  }
  if (cls == "BCS_ChobiCommand_WaitCameraFade") {
    return handle_external(export_value, "wait_camera_fade");
  }
  if (cls == "BCS_ChobiCommand_WaitFullscreenMovie") {
    return handle_external(export_value, "wait_fullscreen_movie");
  }
  if (cls == "BCS_ChobiCommand_PlaySE") {
    return handle_play_se(export_value);
  }
  if (cls == "BCS_ChobiCommand_StopSE") {
    return handle_stop_se(export_value);
  }
  if (cls == "BCS_ChobiCommand_PlayBGM") {
    return handle_play_bgm(export_value);
  }
  if (cls == "BCS_ChobiCommand_StopBGM") {
    return handle_stop_bgm(export_value);
  }
  if (cls == "BCS_ChobiCommand_SetBGMVolume") {
    return handle_set_bgm_volume(export_value);
  }
  if (cls == "BCS_ChobiCommand_PlayFamAnim" ||
      cls == "BCS_ChobiCommand_PlaySearchFamAnim" ||
      cls == "BCS_ChobiCommand_PlayFamAnimNoVoice" ||
      cls == "BCS_ChobiCommand_PlayFamAnimKeepCamera") {
    return handle_play_fam_anim(export_value);
  }
  if (cls == "BCS_ChobiCommand_FadeIn") {
    return handle_fade(export_value, true);
  }
  if (cls == "BCS_ChobiCommand_FadeOut") {
    return handle_fade(export_value, false);
  }
  if (cls == "BCS_ChobiCommand_StartMainGame") {
    return handle_start_main_game(export_value);
  }
  if (cls == "BCS_ChobiCommand_StartSearchMode") {
    return handle_start_search_mode(export_value);
  }
  if (const CommandHandlerSpec* handler = find_command_handler(cls);
      handler != nullptr) {
    if (handler->typed) {
      return handle_typed_command(export_value, *handler);
    }
    return handle_generic(export_value, handler);
  }
  return handle_generic(export_value);
}

ScriptVm::Flow ScriptVm::handle_if(const Export& export_value) {
  bool condition_result = true;
  evaluate_condition_refs(property_refs(export_value, "Conditions"),
                          condition_result);
  Json payload = make_base_payload(export_value);
  payload.set("condition_result", Json(condition_result));
  payload.set("branch", Json(condition_result ? "then" : "else"));
  emit_command_event("if", export_value, std::move(payload));
  const Script* script = current_frame_script();
  if (script != nullptr) {
    std::vector<int> commands = property_refs(
        export_value, condition_result ? "ThenCommands" : "ElseCommands");
    if (!commands.empty()) {
      push_commands_frame(script, std::move(commands), false);
    }
  }
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_case(const Export& export_value) {
  bool condition_result = true;
  evaluate_condition_refs(property_refs(export_value, "Conditions"),
                          condition_result);
  if (condition_result) {
    std::vector<int> commands = property_refs(export_value, "Commands");
    const Script* script = current_frame_script();
    if (script != nullptr && !commands.empty()) {
      push_commands_frame(script, std::move(commands), false);
    }
  }
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_weight(const Export& export_value) {
  std::vector<int> commands = property_refs(export_value, "Commands");
  const Script* script = current_frame_script();
  if (script != nullptr && !commands.empty()) {
    push_commands_frame(script, std::move(commands), false);
  }
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_switch(const Export& export_value) {
  const Script* script = current_frame_script();
  const std::vector<int> cases = property_refs(export_value, "Cases");
  int selected_index = -1;
  int selected_export = -1;
  std::vector<int> selected_commands;
  if (script != nullptr) {
    for (std::size_t i = 0; i < cases.size(); ++i) {
      const Export* case_export = script->find_export(cases[i]);
      if (case_export == nullptr) {
        add_diagnostic("switch case reference missing export " +
                       std::to_string(cases[i]));
        continue;
      }
      bool matched = true;
      evaluate_condition_refs(property_refs(*case_export, "Conditions"),
                              matched);
      if (matched) {
        selected_index = static_cast<int>(i);
        selected_export = cases[i];
        selected_commands = property_refs(*case_export, "Commands");
        break;
      }
    }
  }
  Json payload = make_base_payload(export_value);
  payload.set("case_count",
              Json(static_cast<int64_t>(cases.size())));
  payload.set("selected_case_index",
              Json(static_cast<int64_t>(selected_index)));
  payload.set("selected_export_index",
              Json(static_cast<int64_t>(selected_export)));
  emit_command_event("switch", export_value, std::move(payload));
  if (script != nullptr && !selected_commands.empty()) {
    push_commands_frame(script, std::move(selected_commands), false);
  }
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_random(const Export& export_value) {
  const Script* script = current_frame_script();
  const std::vector<int> candidates =
      property_refs(export_value, "Candidates");
  int selected_index = -1;
  int selected_export = -1;
  double selected_weight = 0.0;
  bool uniform_fallback = false;
  const std::size_t count = candidates.size();

  if (count > 0) {
    std::vector<double> weights;
    weights.reserve(count);
    double total = 0.0;
    for (int candidate_ref : candidates) {
      const Export* weight_export =
          script != nullptr ? script->find_export(candidate_ref) : nullptr;
      double weight = weight_export != nullptr
                          ? property_number(*weight_export, "Weight", 0.0)
                          : 0.0;
      if (!(weight > 0.0)) {
        weight = 0.0;
      }
      weights.push_back(weight);
      total += weight;
    }
    if (total > 0.0) {
      const double roll = uniform01() * total;
      double cumulative = 0.0;
      selected_index = static_cast<int>(count) - 1;
      for (std::size_t i = 0; i < count; ++i) {
        cumulative += weights[i];
        if (roll < cumulative) {
          selected_index = static_cast<int>(i);
          break;
        }
      }
    } else {
      // All 475 decoded CBS_Command_Weight exports omit the Weight property.
      // The native Weight constructor at exe 0x14448f210 (vtable 0x147564d28,
      // Execute 0x14448e150) initializes the float at +0x80 to 1.0f, so native
      // candidates effectively have equal default weight 1.0. The native
      // random draw algorithm is still unrecovered (p09/p38); until then use
      // the deterministic uniform fallback (payload weight=0.0,
      // uniform_fallback=true) so the r02/r14 trace oracle stays pinned.
      uniform_fallback = true;
      selected_index =
          static_cast<int>(next_random() % static_cast<uint64_t>(count));
    }
    selected_export = candidates[static_cast<std::size_t>(selected_index)];
    selected_weight = weights[static_cast<std::size_t>(selected_index)];
  } else {
    add_diagnostic("Random command has no candidates: " + export_value.name);
  }

  Json payload = make_base_payload(export_value);
  payload.set("candidate_count", Json(static_cast<int64_t>(count)));
  payload.set("selected_index", Json(static_cast<int64_t>(selected_index)));
  payload.set("selected_export_index",
              Json(static_cast<int64_t>(selected_export)));
  payload.set("weight", Json(selected_weight));
  payload.set("uniform_fallback", Json(uniform_fallback));
  emit_command_event("random", export_value, std::move(payload));

  if (script != nullptr && selected_export >= 0) {
    const Export* weight_export = script->find_export(selected_export);
    if (weight_export != nullptr) {
      std::vector<int> commands =
          property_refs(*weight_export, "Commands");
      if (!commands.empty()) {
        push_commands_frame(script, std::move(commands), false);
      }
    }
  }
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_run_script(const Export& export_value) {
  const Script* script = current_frame_script();
  const std::string script_path =
      instanced_property_summary(export_value, "Script");
  const Script* target =
      (library_ != nullptr && !script_path.empty())
          ? library_->find(script_path)
          : nullptr;
  std::vector<int> sub_commands =
      property_refs(export_value, "SubCommands");
  Json payload = make_base_payload(export_value);
  payload.set("script_path", Json(script_path));
  payload.set("resolved", Json(target != nullptr));

  if (target != nullptr) {
    std::size_t depth = 0;
    for (const Frame& frame : frames_) {
      if (frame.top_level) {
        ++depth;
      }
    }
    if (depth >= config_.max_call_depth) {
      emit_command_event("run_script", export_value, std::move(payload));
      fault("RunScript call depth exceeded");
      return Flow::Stop;
    }
    payload.set("target_asset_path", Json(target->asset_path));
    emit_command_event("run_script", export_value, std::move(payload));
    if (script != nullptr && !sub_commands.empty()) {
      push_commands_frame(script, std::move(sub_commands), false);
    }
    Frame frame;
    frame.script = target;
    frame.commands = target->execution_order;
    frame.pc = 0;
    frame.top_level = true;
    frames_.push_back(std::move(frame));
    Json::Object started;
    started["script_path"] = Json(target->asset_path);
    started["root_export_index"] = Json(target->root_export_index);
    emit_event("script_started", target->asset_path, nullptr,
               Json(std::move(started)));
    return Flow::Continue;
  }

  emit_command_event("run_script", export_value, std::move(payload));
  add_diagnostic("RunScript target not found: " + script_path);
  if (script != nullptr && !sub_commands.empty()) {
    push_commands_frame(script, std::move(sub_commands), false);
  }
  if (config_.stop_on_missing_script) {
    fault("RunScript target not found: " + script_path);
    return Flow::Stop;
  }
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_jump(const Export& export_value) {
  const Script* script = current_frame_script();
  const std::string label = property_string(export_value, "Label");
  int target_index = -1;
  const Json* target_path = export_value.property("TargetPath");
  if (target_path != nullptr && target_path->is_array() &&
      !target_path->as_array().empty()) {
    const Json& last = target_path->as_array().back();
    if (last.is_object()) {
      const Json* index_value = last.find("Index");
      if (index_value != nullptr && index_value->is_integer()) {
        target_index = static_cast<int>(index_value->as_int());
      }
    }
  }
  if (script != nullptr &&
      (target_index < 0 ||
       target_index >= static_cast<int>(script->execution_order.size()))) {
    target_index = -1;
    for (std::size_t i = 0; i < script->execution_order.size(); ++i) {
      const Export* candidate =
          script->find_export(script->execution_order[i]);
      if (candidate != nullptr &&
          candidate->class_name == "CBS_Command_Label" &&
          property_string(*candidate, "Name") == label) {
        target_index = static_cast<int>(i);
        break;
      }
    }
  }
  const bool resolved =
      script != nullptr && target_index >= 0 &&
      target_index < static_cast<int>(script->execution_order.size());
  Json payload = make_base_payload(export_value);
  payload.set("label", Json(label));
  payload.set("target_index", Json(static_cast<int64_t>(target_index)));
  payload.set("resolved", Json(resolved));
  if (!resolved) {
    emit_command_event("jump", export_value, std::move(payload));
    add_diagnostic("Jump target not found: " + label);
    return Flow::Continue;
  }

  int top_frame = -1;
  for (std::size_t i = frames_.size(); i-- > 0;) {
    if (frames_[i].top_level) {
      top_frame = static_cast<int>(i);
      break;
    }
  }
  bool backward = property_bool(export_value, "bBackward", false);
  if (top_frame >= 0 &&
      target_index < static_cast<int>(frames_[static_cast<std::size_t>(top_frame)].pc)) {
    backward = true;
  }
  payload.set("backward", Json(backward));
  emit_command_event("jump", export_value, std::move(payload));
  if (top_frame < 0) {
    add_diagnostic("Jump outside top-level frame");
    return Flow::Continue;
  }
  frames_.resize(static_cast<std::size_t>(top_frame) + 1);
  frames_[static_cast<std::size_t>(top_frame)].pc =
      static_cast<std::size_t>(target_index);
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_log(const Export& export_value) {
  Json payload = make_base_payload(export_value);
  payload.set("verbosity", Json(property_string(export_value, "Verbosity")));
  emit_command_event("log", export_value, std::move(payload));
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_call_function(const Export& export_value) {
  Json payload = make_base_payload(export_value);
  payload.set("function_name",
              Json(property_string(export_value, "FunctionName")));
  emit_command_event("call_function", export_value, std::move(payload));
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_dialogue(const Export& export_value) {
  Json payload = make_base_payload(export_value);
  copy_property(payload, export_value, "Speaker", "speaker");
  const Json* text = export_value.property("Text");
  if (text != nullptr) {
    payload.set("text", *text);
    payload.set("text_key", Json(text_key(*text)));
  }
  const bool auto_flag = property_bool(export_value, "Auto", false);
  payload.set("auto", Json(auto_flag));
  copy_property(payload, export_value, "MaxWaitSeconds", "max_wait_seconds");
  emit_command_event("dialogue", export_value, std::move(payload));
  if (!auto_flag) {
    status_ = VmStatus::WaitingAdvance;
    wait_reason_ = "dialogue";
    choice_count_ = 0;
    waiting_tag_.clear();
    timer_remaining_ = 0.0;
    return Flow::Stop;
  }
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_wait_next(const Export& export_value) {
  Json payload = make_base_payload(export_value);
  emit_command_event("wait_next", export_value, std::move(payload));
  status_ = VmStatus::WaitingAdvance;
  wait_reason_ = "wait_next";
  choice_count_ = 0;
  waiting_tag_.clear();
  timer_remaining_ = 0.0;
  return Flow::Stop;
}

ScriptVm::Flow ScriptVm::handle_wait_confirm(const Export& export_value) {
  Json payload = make_base_payload(export_value);
  copy_property(payload, export_value, "Message", "message");
  emit_command_event("wait_confirm", export_value, std::move(payload));
  status_ = VmStatus::WaitingAdvance;
  wait_reason_ = "wait_confirm";
  choice_count_ = 0;
  waiting_tag_.clear();
  timer_remaining_ = 0.0;
  return Flow::Stop;
}

ScriptVm::Flow ScriptVm::handle_wait_choice(const Export& export_value) {
  const Json* choices = export_value.property("Choices");
  const std::size_t count =
      (choices != nullptr && choices->is_array())
          ? choices->as_array().size()
          : 0;
  Json payload = make_base_payload(export_value);
  if (choices != nullptr) {
    payload.set("choices", *choices);
  }
  copy_property(payload, export_value, "Help", "help");
  payload.set("choice_count", Json(static_cast<int64_t>(count)));
  emit_command_event("wait_choice", export_value, std::move(payload));
  if (count == 0) {
    add_diagnostic("WaitChoice has no choices: " + export_value.name);
    return Flow::Continue;
  }
  choice_count_ = static_cast<int>(count);
  wait_reason_ = export_value.class_name;
  waiting_tag_.clear();
  timer_remaining_ = 0.0;
  status_ = VmStatus::WaitingChoice;
  return Flow::Stop;
}

ScriptVm::Flow ScriptVm::handle_wait_event(const Export& export_value) {
  const std::string tag =
      instanced_property_summary(export_value, "Tag");
  Json payload = make_base_payload(export_value);
  payload.set("tag", Json(tag));
  copy_property(payload, export_value, "MaxWaitSeconds", "max_wait_seconds");
  emit_command_event("wait_event", export_value, std::move(payload));
  waiting_tag_ = tag;
  wait_reason_ = "wait_event";
  choice_count_ = 0;
  timer_remaining_ = 0.0;
  status_ = VmStatus::WaitingExternal;
  return Flow::Stop;
}

ScriptVm::Flow ScriptVm::handle_wait_seconds(const Export& export_value,
                                             const char* kind) {
  double seconds = property_number(export_value, "Seconds", 0.0);
  if (!(seconds > 0.0)) {
    const double max_wait =
        property_number(export_value, "MaxWaitSeconds", 0.0);
    if (max_wait > 0.0) {
      seconds = max_wait;
    }
  }
  Json payload = make_base_payload(export_value);
  payload.set("seconds", Json(seconds));
  emit_command_event(kind, export_value, std::move(payload));
  return enter_timer_wait(seconds);
}

ScriptVm::Flow ScriptVm::handle_external(const Export& export_value,
                                         const char* kind) {
  Json payload = make_base_payload(export_value);
  emit_command_event(kind, export_value, std::move(payload));
  waiting_tag_.clear();
  wait_reason_ = kind;
  choice_count_ = 0;
  timer_remaining_ = 0.0;
  status_ = VmStatus::WaitingExternal;
  return Flow::Stop;
}

ScriptVm::Flow ScriptVm::handle_play_se(const Export& export_value) {
  Json payload = make_base_payload(export_value);
  payload.set("sound_path",
              Json(instanced_property_summary(export_value, "Sound")));
  copy_property(payload, export_value, "Volume", "volume");
  copy_property(payload, export_value, "Loop", "loop");
  copy_property(payload, export_value, "Name", "name");
  copy_property(payload, export_value, "FadeInTime", "fade_in_time");
  copy_property(payload, export_value, "bKeepAfterScriptEnd",
                "keep_after_script_end");
  emit_command_event("play_se", export_value, std::move(payload));
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_stop_se(const Export& export_value) {
  Json payload = make_base_payload(export_value);
  copy_property(payload, export_value, "Name", "name");
  copy_property(payload, export_value, "FadeOutTime", "fade_out_time");
  emit_command_event("stop_se", export_value, std::move(payload));
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_play_bgm(const Export& export_value) {
  Json payload = make_base_payload(export_value);
  payload.set("sound_path",
              Json(instanced_property_summary(export_value, "Sound")));
  copy_property(payload, export_value, "FadeInTime", "fade_in_time");
  copy_property(payload, export_value, "FadeOutTime", "fade_out_time");
  copy_property(payload, export_value, "bKeepAfterScriptEnd",
                "keep_after_script_end");
  emit_command_event("play_bgm", export_value, std::move(payload));
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_stop_bgm(const Export& export_value) {
  Json payload = make_base_payload(export_value);
  copy_property(payload, export_value, "FadeOutTime", "fade_out_time");
  emit_command_event("stop_bgm", export_value, std::move(payload));
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_set_bgm_volume(const Export& export_value) {
  const double duration = property_number(export_value, "Duration", 0.0);
  const bool wait = property_bool(export_value, "Wait", false);
  Json payload = make_base_payload(export_value);
  copy_property(payload, export_value, "Volume", "volume");
  payload.set("duration", Json(duration));
  payload.set("wait", Json(wait));
  emit_command_event("set_bgm_volume", export_value, std::move(payload));
  if (wait && duration > 0.0) {
    return enter_timer_wait(duration);
  }
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_play_fam_anim(const Export& export_value) {
  const bool wait = property_bool(export_value, "Wait", false);
  Json payload = make_base_payload(export_value);
  payload.set("anim",
              Json(instanced_property_summary(export_value, "Anim")));
  copy_property(payload, export_value, "Wait", "wait");
  copy_property(payload, export_value, "MaxWaitSeconds", "max_wait_seconds");
  emit_command_event("play_fam_anim", export_value, std::move(payload));
  if (wait) {
    const double max_wait =
        property_number(export_value, "MaxWaitSeconds", 0.0);
    if (max_wait > 0.0) {
      return enter_timer_wait(max_wait);
    }
  }
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_fade(const Export& export_value, bool is_in) {
  const double duration = property_number(export_value, "Duration", 0.0);
  const bool wait = property_bool(export_value, "Wait", false);
  Json payload = make_base_payload(export_value);
  payload.set("duration", Json(duration));
  payload.set("wait", Json(wait));
  copy_property(payload, export_value, "Color", "color");
  emit_command_event(is_in ? "fade_in" : "fade_out", export_value,
                     std::move(payload));
  if (wait && duration > 0.0) {
    return enter_timer_wait(duration);
  }
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_start_main_game(const Export& export_value) {
  Json payload = make_base_payload(export_value);
  copy_property(payload, export_value, "EventScene", "event_scene");
  emit_command_event("start_main_game", export_value, std::move(payload));
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_start_search_mode(const Export& export_value) {
  Json payload = make_base_payload(export_value);
  copy_property(payload, export_value, "Win", "win");
  copy_property(payload, export_value, "EventScene", "event_scene");
  emit_command_event("start_search_mode", export_value, std::move(payload));
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_typed_command(
    const Export& export_value, const CommandHandlerSpec& handler) {
  Json payload = make_base_payload(export_value);
  payload.set("category", Json(handler.category));
  const CommandFieldSpec* fields = command_fields(handler);
  for (std::size_t i = 0; i < handler.field_count; ++i) {
    const CommandFieldSpec& field = fields[i];
    const Json* value = export_value.property(field.property);
    if (value == nullptr) {
      continue;
    }
    switch (field.normalization) {
      case FieldNormalization::Raw:
        payload.set(field.field, *value);
        break;
      case FieldNormalization::StructSummary:
        payload.set(field.field, Json(struct_value_summary(*value)));
        break;
      case FieldNormalization::Text:
        payload.set(field.field, *value);
        payload.set(std::string(field.field) + "_key",
                    Json(text_key(*value)));
        break;
      case FieldNormalization::EnumSuffix:
        if (value->is_string()) {
          const std::string text = value->as_string();
          const std::size_t colon = text.rfind(':');
          payload.set(field.field,
                      Json(colon == std::string::npos
                               ? text
                               : text.substr(colon + 1)));
        } else {
          payload.set(field.field, *value);
        }
        break;
    }
  }
  emit_command_event(handler.event_kind, export_value, std::move(payload));
  return apply_wait_if_requested(export_value);
}

ScriptVm::Flow ScriptVm::apply_wait_if_requested(const Export& export_value) {
  if (!property_bool(export_value, "Wait", false)) {
    return Flow::Continue;
  }
  for (const char* key :
       {"Duration", "FadeSeconds", "MaxWaitSeconds", "Seconds"}) {
    const Json* value = export_value.property(key);
    if (value != nullptr && value->is_number()) {
      const double duration = value->as_double();
      if (duration > 0.0) {
        return enter_timer_wait(duration);
      }
    }
  }
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_generic(const Export& export_value,
                                        const CommandHandlerSpec* spec) {
  ++unknown_commands_;
  Json payload = make_base_payload(export_value);
  // Explicit unknown-command contract (task p70): every generic event carries
  // category/schema_mapped/unknown_reason, both for the 4 catalogued
  // BP_ChobiCommand_*_C classes (spec != nullptr) and for unlisted classes.
  payload.set("category", Json(spec != nullptr ? spec->category : "unknown"));
  payload.set("schema_mapped", Json(false));
  payload.set("unknown_reason",
              Json(spec != nullptr
                       ? std::string(spec->reason)
                       : std::string("command class not in decoded handler catalog")));
  emit_command_event("command", export_value, std::move(payload));
  if (config_.strict_unknown_commands) {
    fault("unknown command class: " + export_value.class_name);
    return Flow::Stop;
  }
  return apply_wait_if_requested(export_value);
}

}  // namespace story
}  // namespace dg
