#include "dg/story/vm.hpp"

#include <algorithm>
#include <cmath>
#include <utility>

#include "dg/story/command_handlers.hpp"
#include "dg/story/recovered_core_handlers.hpp"

namespace dg {
namespace story {

namespace {

// Native float32 0x38000100 materialized in double precision: the per-tick
// roll scale shared by CBS_Condition_Random (0x14448f6a0) and
// CBS_Command_Random (0x14448e6b0).
constexpr double kRandomRollScale = 3.0518509447574615e-05;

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

bool compare_with_condition_op(const Export& condition, int64_t actual,
                               int64_t expected) {
  CompareOp op = CompareOp::Equal;
  std::string op_error;
  if (!parse_compare_op(condition, op, op_error)) {
    return false;
  }
  return compare_int(actual, op, expected);
}

// ArgTag/ResultTag: Tag if present, else Value, else "None".
std::string condition_tag_value(const Export& condition) {
  if (condition.has_property("Tag")) {
    return property_string(condition, "Tag");
  }
  if (condition.has_property("Value")) {
    return property_string(condition, "Value");
  }
  return "None";
}

double clamp_unit(double value) {
  if (!(value > 0.0)) {
    return 0.0;
  }
  if (value > 1.0) {
    return 1.0;
  }
  return value;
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

// p09 event kinds for the 4 BlueprintImplementedEvent command classes.
const char* bp_event_kind_for_class(std::string_view class_name) {
  if (class_name == "BP_ChobiCommand_AddCoinBattleWin_C") {
    return "bp_addcoinbattlewin";
  }
  if (class_name == "BP_ChobiCommand_HideCoinUI_C") {
    return "bp_hidecoinui";
  }
  if (class_name == "BP_ChobiCommand_HideSelectGlassGuide_C") {
    return "bp_hideselectglassguide";
  }
  if (class_name == "BP_ChobiCommand_ShowSelectGlassGuide_C") {
    return "bp_showselectglassguide";
  }
  return "bp_command";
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
  const std::string& cls = condition.class_name;

  if (cls == "CBS_Condition_Bool") {
    // Native 0x14448f650: movzx eax, byte [rcx+0x38]; ret. Value (raw bool)
    // is the serialized field; bValue is the legacy alias used by older data.
    const Json* value = condition.property("Value");
    if (value == nullptr) {
      value = condition.property("bValue");
    }
    if (value != nullptr && value->is_bool()) {
      result = value->as_bool();
    } else if (value != nullptr && value->is_integer()) {
      result = value->as_int() != 0;
    }
  } else if (cls == "CBS_Condition_ArgBool") {
    const std::string key = property_string(condition, "Key");
    const auto it = context.bools.find(key);
    if (it == context.bools.end()) {
      // Missing key falls back to the "<unknown>" sentinel and returns false.
      local_error = "ArgBool key not set: " + key;
      result = false;
    } else {
      result = it->second;
    }
  } else if (cls == "CBS_Condition_ArgInt") {
    const std::string key = property_string(condition, "Key");
    const auto it = context.ints.find(key);
    int64_t actual = 0;
    if (it == context.ints.end()) {
      // Missing key resolves the sentinel integer 0; the comparison still runs.
      local_error = "ArgInt key not set: " + key;
    } else {
      actual = it->second;
    }
    result = compare_with_condition_op(condition, actual,
                                       property_int(condition, "Value", 0));
  } else if (cls == "CBS_Condition_ResultIndex") {
    result = compare_with_condition_op(condition, context.result_index,
                                       property_int(condition, "Value", 1));
  } else if (cls == "CBS_Condition_ResultTag") {
    result = context.result_tag == condition_tag_value(condition);
  } else if (cls == "CBS_Condition_ArgTag") {
    const std::string key = property_string(condition, "Key");
    const std::string expected = condition_tag_value(condition);
    const auto it = context.strings.find(key);
    if (it == context.strings.end()) {
      // Recovered note: absent tag returns inverted bool (!(expected == None)).
      result = !(expected == "None");
    } else {
      result = it->second == expected;
    }
  } else if (cls == "CBS_Condition_Random") {
    double probability = 0.5;
    if (condition.has_property("Probability")) {
      probability = property_number(condition, "Probability", 0.5);
    } else if (condition.has_property("Value")) {
      probability = property_number(condition, "Value", 0.5);
    }
    probability = clamp_unit(probability);
    const uint32_t rand15 =
        context.random15 ? (context.random15() & 0x7fffu) : 0u;
    const double roll =
        clamp_unit(static_cast<double>(rand15) * kRandomRollScale);
    result = roll < probability;
  } else if (cls == "BCS_ChobiCondition_DemoBuild") {
    // Native 0x144d90f80 decodes the DemoBuild argument and then tail-jumps
    // to the 3-byte `xor al,al; ret` leaf 0x144480680: always false.
    result = false;
  } else {
    // Remaining BCS Chobi conditions are host-provided game predicates; the
    // callback returns the raw predicate and bNegate is applied below.
    bool handled = false;
    if (context.evaluator) {
      const std::optional<bool> overridden =
          context.evaluator(cls, condition.properties);
      if (overridden.has_value()) {
        result = *overridden;
        handled = true;
      }
    }
    if (!handled) {
      result = false;
      if (cls.rfind("BCS_ChobiCondition_", 0) != 0) {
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
  conditions_.random15 = [this]() {
    return static_cast<uint32_t>(next_random() & 0x7fffu);
  };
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
  conditions_.random15 = [this]() {
    return static_cast<uint32_t>(next_random() & 0x7fffu);
  };
  rng_state_ = config_.random_seed;
  next_event_sequence_ = 1;
  executed_commands_ = 0;
  unknown_commands_ = 0;
  current_export_ = nullptr;
  pending_timer_event_ = nullptr;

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
    if (pending_timer_event_) {
      std::function<void()> callback = std::move(pending_timer_event_);
      pending_timer_event_ = nullptr;
      callback();
    }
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
  if (recovered::find_bp_program(cls) != nullptr) {
    return handle_bp_command(export_value);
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
  // Recovered 0x14448e340: empty Conditions evaluate true; otherwise AND over
  // the condition exports. The handler always pushes a nested frame for the
  // chosen branch (ThenCommands / ElseCommands) and returns 1 (AL=1).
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
    push_commands_frame(script, std::move(commands), false);
  }
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_case(const Export& export_value) {
  // Shared Execute 0x14448e150 (CBS_Command_Case): frame_push on FName
  // "Commands" unconditionally, returns 1. Evaluates no Conditions; Switch
  // 0x14448f070 evaluated the Case's Conditions before selecting it.
  const recovered::CommandsFrameRequest request =
      recovered::execute_case_or_weight(export_value);
  const Script* script = current_frame_script();
  if (script != nullptr) {
    push_commands_frame(script, request.commands, false);
  }
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_weight(const Export& export_value) {
  // Shared Execute 0x14448e150 (CBS_Command_Weight): frame_push on FName
  // "Commands" unconditionally, returns 1. Reads no Weight value here.
  const recovered::CommandsFrameRequest request =
      recovered::execute_case_or_weight(export_value);
  const Script* script = current_frame_script();
  if (script != nullptr) {
    push_commands_frame(script, request.commands, false);
  }
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_switch(const Export& export_value) {
  const Script* script = current_frame_script();
  const std::vector<int> cases = property_refs(export_value, "Cases");
  int selected_index = -1;
  int selected_export = -1;
  if (script != nullptr) {
    for (std::size_t i = 0; i < cases.size(); ++i) {
      const Export* case_export = script->find_export(cases[i]);
      if (case_export == nullptr) {
        add_diagnostic("switch case reference missing export " +
                       std::to_string(cases[i]));
        continue;
      }
      // switch_case_match 0x14448e290: AND over the Case's Conditions; a
      // Case with an empty Conditions array matches immediately.
      bool matched = true;
      evaluate_condition_refs(property_refs(*case_export, "Conditions"),
                              matched);
      if (matched) {
        selected_index = static_cast<int>(i);
        selected_export = cases[i];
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
  if (script != nullptr && selected_export >= 0) {
    // SelectedCase frame holds the Case export; the Case handler then pushes
    // its Commands frame (shared Execute 0x14448e150).
    std::vector<int> selected_case = {selected_export};
    push_commands_frame(script, std::move(selected_case), false);
  }
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_random(const Export& export_value) {
  const Script* script = current_frame_script();
  const std::vector<int> candidates =
      property_refs(export_value, "Candidates");
  const std::size_t count = candidates.size();

  recovered::RandomSelection selection;
  if (script != nullptr) {
    selection = recovered::execute_random(
        export_value, *script, static_cast<uint32_t>(next_random()));
  }

  Json payload = make_base_payload(export_value);
  payload.set("candidate_count", Json(static_cast<int64_t>(count)));
  if (count == 0) {
    add_diagnostic("Random command has no candidates: " + export_value.name);
  }
  payload.set("selected",
              Json(selection.selected));
  payload.set("selected_index",
              Json(static_cast<int64_t>(selection.selected_ordinal)));
  payload.set("selected_export_index",
              Json(static_cast<int64_t>(selection.selected_export_index)));
  payload.set("weight", Json(selection.selected_weight));
  payload.set("total_weight", Json(selection.total_weight));
  payload.set("rand15", Json(static_cast<int64_t>(selection.rand15)));
  payload.set("roll", Json(selection.roll));
  payload.set("roll_clamped", Json(selection.roll_clamped));
  emit_command_event("random", export_value, std::move(payload));

  if (script != nullptr && selection.selected && selection.frame_pushed) {
    // Execute 0x14448e6b0 appends the selected Weight command to
    // SelectedCandidate and frame_push(cmd, FName "SelectedCandidate"). The
    // Weight handler (shared Execute 0x14448e150) then pushes its Commands.
    push_commands_frame(script, selection.frame_commands, false);
  }
  return Flow::Continue;
}

ScriptVm::Flow ScriptVm::handle_run_script(const Export& export_value) {
  const std::string raw_path = recovered::run_script_raw_target_path(export_value);
  std::vector<std::string> call_chain;
  call_chain.reserve(frames_.size());
  for (const Frame& frame : frames_) {
    if (frame.script != nullptr) {
      call_chain.push_back(frame.script->asset_path);
    }
  }
  const recovered::RunScriptState state =
      recovered::run_script_state(std::move(call_chain),
                                  config_.max_call_depth);
  recovered::RunScriptDecision decision;
  if (library_ != nullptr) {
    decision = recovered::evaluate_run_script(export_value, *library_, state);
  } else {
    recovered::RunScriptState copy = state;
    decision = recovered::evaluate_run_script(
        export_value, copy, recovered::RunScriptResolver{});
  }

  Json payload = make_base_payload(export_value);
  payload.set("script_path", Json(raw_path));
  payload.set("status", Json(recovered::run_script_status_name(decision.status)));
  payload.set("target_asset_path", Json(decision.target_asset_path));
  payload.set("target_export_name", Json(decision.target_export_name));
  payload.set("resolved", Json(decision.status == recovered::RunScriptStatus::Resolved));
  payload.set("frame_pushed", Json(decision.frame_pushed));
  payload.set("execute_return", Json(decision.execute_return));
  if (!decision.diagnostic.empty()) {
    payload.set("diagnostic", Json(decision.diagnostic));
  }

  if (decision.status != recovered::RunScriptStatus::Resolved) {
    emit_command_event("run_script", export_value, std::move(payload));
    // Recovered 0x14448eb60: log the exact diagnostic, return 0 and push NO
    // frame; pump post_exec advances the containing frame.
    add_diagnostic(decision.diagnostic);
    if (config_.stop_on_missing_script) {
      fault(decision.diagnostic);
      return Flow::Stop;
    }
    return Flow::Continue;
  }

  const Script* target =
      library_ != nullptr
          ? recovered::find_script_exact(*library_, decision.target_asset_path)
          : nullptr;
  if (target == nullptr) {
    // Defensive: a Compiled decision always resolves to an exact library
    // script through make_library_run_script_target.
    payload.set("resolved", Json(false));
    emit_command_event("run_script", export_value, std::move(payload));
    add_diagnostic(recovered::kRunScriptDiagnosticAssetUnresolved);
    return Flow::Continue;
  }
  payload.set("asset_version", Json(static_cast<int64_t>(decision.asset_version)));
  emit_command_event("run_script", export_value, std::move(payload));

  Frame frame;
  frame.script = target;
  frame.commands = decision.sub_commands;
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

ScriptVm::Flow ScriptVm::handle_jump(const Export& export_value) {
  const Script* script = current_frame_script();
  if (script == nullptr) {
    return Flow::Continue;
  }
  // Register + post_exec jump handler modelled by recovered::resolve_jump.
  const recovered::JumpExecuteResult exec =
      recovered::execute_jump(export_value, true);
  const recovered::JumpResolution resolution =
      recovered::resolve_jump(export_value, *script, true);
  Json payload = make_base_payload(export_value);
  payload.set("label", Json(resolution.jump.label));
  payload.set("registered", Json(exec.registered));
  payload.set("resolved", Json(resolution.resolved));
  payload.set("target_execution_index",
              Json(static_cast<int64_t>(resolution.target_execution_index)));
  payload.set("target_export_index",
              Json(static_cast<int64_t>(resolution.target_export_index)));
  payload.set("target_index",
              Json(static_cast<int64_t>(resolution.resolved
                                            ? resolution.root_cursor
                                            : resolution.target_execution_index)));
  payload.set("root_cursor", Json(static_cast<int64_t>(resolution.root_cursor)));
  payload.set("backward", Json(resolution.backward));
  emit_command_event("jump", export_value, std::move(payload));

  if (!resolution.resolved) {
    add_diagnostic("Jump target not found: " + resolution.jump.label);
    return Flow::Continue;
  }
  // jump_handler 0x144488c50 unwinds nested frames and callbacks, then
  // installs the relocated root frame for the current script's root Commands.
  Frame relocated;
  relocated.script = script;
  relocated.commands = resolution.root_commands;
  relocated.pc = static_cast<std::size_t>(resolution.root_cursor);
  relocated.top_level = true;
  frames_.clear();
  frames_.push_back(std::move(relocated));
  current_export_ = nullptr;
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
  // Recovered CBS_Command_Wait Execute 0x14448f1f0 / wait_helper 0x144486710
  // reads only the float32 Seconds field (cmd+0x80, ctor default 0.0f).
  // WaitScriptTime / WaitMovieTime likewise serialize Seconds; no wait
  // handler ever reads the latent wait-cap field. execute_wait enforces the
  // recovered float32 narrowing, negative clamp and aborting zeroing.
  const recovered::WaitExecution execution =
      recovered::execute_wait(export_value, true, false);
  Json payload = make_base_payload(export_value);
  payload.set("category", Json("wait"));
  payload.set("seconds", Json(static_cast<double>(execution.seconds)));
  payload.set("scheduled_delay", Json(execution.scheduled_delay));
  payload.set("execute_return", Json(execution.execute_return));
  payload.set("wait_flag_set", Json(execution.wait_flag_set));
  payload.set("timer_scheduled", Json(execution.timer_scheduled));
  payload.set("clamped_negative", Json(execution.clamped_negative));
  payload.set("forced_zero_by_aborting", Json(execution.forced_zero_by_aborting));
  payload.set("reads_only_seconds", Json(true));
  emit_command_event(kind, export_value, std::move(payload));
  return enter_timer_wait(execution.scheduled_delay);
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

void ScriptVm::emit_bp_event(const Export& export_value,
                             const recovered::BpExecutionResult& result,
                             const recovered::BpExecutionContext& context,
                             bool latent_stage) {
  const recovered::BpProgram* program = result.program;
  const bool include_latent_fields = latent_stage || result.completes_synchronously;
  const bool latent_pending = !latent_stage && result.latent_delay_scheduled &&
                              !result.completes_synchronously &&
                              result.latent_resume_ran;

  Json payload = make_base_payload(export_value);
  payload.set("category", Json("ui"));
  if (program != nullptr) {
    payload.set("program_package", Json(program->package_short));
    payload.set("entry_offset",
                Json(static_cast<int64_t>(program->entry_offset)));
    payload.set("ubergraph_expr_count",
                Json(static_cast<int64_t>(program->ubergraph_expr_count)));
    payload.set("parent_execute_call", Json(program->parent_execute_call));
    payload.set("finish_call", Json(program->finish_call));
    payload.set("widget_class", Json(program->widget_class));
    payload.set("select_glass_property", Json(program->select_glass_property));
    Json::Array call_sequence;
    for (const char* step : program->call_sequence) {
      call_sequence.push_back(Json(step != nullptr ? step : ""));
    }
    payload.set("call_sequence", Json(std::move(call_sequence)));
    Json::Array program_steps;
    for (const recovered::BpStep& step : program->steps) {
      Json::Object entry;
      entry["pc"] = Json(static_cast<int64_t>(step.pc));
      entry["op"] = Json(step.op != nullptr ? step.op : "");
      entry["latent_resume"] = Json(step.latent_resume);
      program_steps.push_back(Json(std::move(entry)));
    }
    payload.set("program_steps", Json(std::move(program_steps)));
  }

  payload.set("execute_return", Json(result.execute_return));
  payload.set("completes_synchronously", Json(result.completes_synchronously));
  payload.set("parent_execute_called", Json(result.parent_execute_called));
  payload.set("parent_finish_execute_called",
              Json(result.parent_finish_execute_called));
  payload.set("array_is_not_empty_guarded",
              Json(result.array_is_not_empty_guarded));
  payload.set("array_is_not_empty", Json(result.array_is_not_empty));
  payload.set("array_get_unguarded", Json(result.array_get_unguarded));
  payload.set("array_get_out_of_bounds", Json(result.array_get_out_of_bounds));
  payload.set("widget_action_invoked", Json(result.widget_action_invoked));
  payload.set("widget_action",
              Json(recovered::bp_widget_action_name(result.widget_action)));
  payload.set("widget_action_id",
              Json(static_cast<int64_t>(
                  static_cast<int>(result.widget_action))));
  payload.set("select_glass_property_read",
              Json(result.select_glass_property_read));
  payload.set("select_glass_property_valid",
              Json(result.select_glass_property_valid));
  payload.set("latent_delay_scheduled", Json(result.latent_delay_scheduled));
  payload.set("delay_seconds", Json(result.delay_seconds));
  payload.set("delay_linkage", Json(static_cast<int64_t>(result.delay_linkage)));
  payload.set("latent_resume_pending", Json(latent_pending));
  payload.set("latent_resume_ran", Json(latent_stage));
  payload.set("latent_resume_pc",
              Json(static_cast<int64_t>(
                  (latent_stage || latent_pending) ? result.latent_resume_pc
                                                   : -1)));
  payload.set("world_subsystem_resolved",
              Json(include_latent_fields ? result.world_subsystem_resolved
                                         : false));
  payload.set("game_instance_subsystem_resolved",
              Json(include_latent_fields
                       ? result.game_instance_subsystem_resolved
                       : false));
  payload.set("reward_computed",
              Json(include_latent_fields ? result.reward_computed : false));
  payload.set("reward",
              Json(include_latent_fields ? result.reward : int64_t{0}));
  payload.set("add_coin_invoked",
              Json(include_latent_fields ? result.add_coin_invoked : false));
  payload.set("coin_balance_delta",
              Json(include_latent_fields ? result.coin_balance_delta
                                         : int64_t{0}));

  Json::Array executed_pcs;
  const std::vector<int>& pc_list =
      latent_stage ? result.latent_pcs : result.executed_pcs;
  for (int pc : pc_list) {
    executed_pcs.push_back(Json(static_cast<int64_t>(pc)));
  }
  payload.set("executed_pcs", Json(std::move(executed_pcs)));

  Json::Array latent_pcs;
  if (latent_stage) {
    for (int pc : result.latent_pcs) {
      latent_pcs.push_back(Json(static_cast<int64_t>(pc)));
    }
  }
  payload.set("latent_pcs", Json(std::move(latent_pcs)));

  Json::Array scheduled_latent_pcs;
  if (!latent_stage && latent_pending) {
    for (int pc : result.latent_pcs) {
      scheduled_latent_pcs.push_back(Json(static_cast<int64_t>(pc)));
    }
  }
  payload.set("scheduled_latent_pcs", Json(std::move(scheduled_latent_pcs)));

  Json::Array steps;
  for (const recovered::BpEvent& event : result.events) {
    if (event.latent_resume != latent_stage) {
      continue;
    }
    Json::Object entry;
    entry["kind"] = Json(recovered::bp_event_kind_name(event.kind));
    entry["pc"] = Json(static_cast<int64_t>(event.pc));
    entry["latent_resume"] = Json(event.latent_resume);
    entry["detail"] = Json(event.detail);
    steps.push_back(Json(std::move(entry)));
  }
  payload.set("step_count", Json(static_cast<int64_t>(steps.size())));
  payload.set("steps", Json(std::move(steps)));

  Json::Object host_context;
  host_context["main_game_widget_count"] =
      Json(static_cast<int64_t>(context.main_game_widget_count));
  host_context["select_glass_guide_valid"] =
      Json(context.select_glass_guide_valid);
  host_context["world_subsystem_available"] =
      Json(context.world_subsystem_available);
  host_context["game_instance_subsystem_available"] =
      Json(context.game_instance_subsystem_available);
  host_context["victory_coin_reward"] = Json(context.victory_coin_reward);
  payload.set("host_context", Json(std::move(host_context)));

  emit_command_event(bp_event_kind_for_class(export_value.class_name),
                     export_value, std::move(payload));
}

ScriptVm::Flow ScriptVm::handle_bp_command(const Export& export_value) {
  const std::string& cls = export_value.class_name;
  const recovered::BpProgram* program = recovered::find_bp_program(cls);
  if (program == nullptr) {
    return handle_generic(export_value);
  }
  // Host context defaults model the isolated runtime with no WB_MainGame_C
  // widgets, valid SelectGlassGuide object, available subsystems and a zero
  // victory-coin reward. Callers that know the live host context can supply
  // it through VmConfig (fix12 helper agent-55). execute_bp_program then
  // models the exact decoded Kismet step sequence and event decisions for
  // that context.
  recovered::BpExecutionContext context;
  context.main_game_widget_count = config_.bp_main_game_widget_count;
  context.select_glass_guide_valid = config_.bp_select_glass_guide_valid;
  context.world_subsystem_available = config_.bp_world_subsystem_available;
  context.game_instance_subsystem_available =
      config_.bp_game_instance_subsystem_available;
  context.victory_coin_reward = config_.bp_victory_coin_reward;
  const recovered::BpExecutionResult result =
      recovered::execute_bp_program(cls, context);
  if (!result.known_class) {
    add_diagnostic("BP program unavailable for " + cls);
    return handle_generic(export_value);
  }
  // Synchronous Execute path (all 4 classes call Parent Execute, enumerate
  // widgets, take the guarded/unguarded branch and call Pop/Out/StartIn/
  // StartOut when the target widget exists). AddCoinBattleWin then suspends
  // on KismetSystemLibrary:Delay(0.5) at pc 346 and resumes at linkage pc 26.
  emit_bp_event(export_value, result, context, false);
  if (result.latent_delay_scheduled && !result.completes_synchronously &&
      result.latent_resume_ran) {
    const Export* export_ptr = &export_value;
    const recovered::BpExecutionContext context_copy = context;
    const recovered::BpExecutionResult result_copy = result;
    pending_timer_event_ = [this, export_ptr, result_copy, context_copy]() {
      emit_bp_event(*export_ptr, result_copy, context_copy, true);
    };
    const Flow flow = enter_timer_wait(result.delay_seconds);
    if (flow == Flow::Continue) {
      std::function<void()> callback = std::move(pending_timer_event_);
      pending_timer_event_ = nullptr;
      callback();
    }
    return flow;
  }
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
