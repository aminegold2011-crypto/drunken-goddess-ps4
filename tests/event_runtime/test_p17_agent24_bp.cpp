// Tests for the p17 helper agent-24 Blueprint command Kismet verification
// slice:
//   * raw decoded Kismet ubergraphs for the 4 used BP_ChobiCommand_*_C classes
//     (AddCoinBattleWin, HideCoinUI, ShowSelectGlassGuide,
//     HideSelectGlassGuide) and the 2 unused cooked letterbox packages
//     (ShowLetterBox / HideLetterBox), independently parsed from
//     analysis/gameplay/eventscript_vm_inputs.json bp_program_text by
//     tools/gameplay/p17_agent24_bp_vectors.py;
//   * cross-checks against the p09 dossier step tables
//     (analysis/gameplay/eventscript_vm_recovered.json bp_resolution) and the
//     p09 BP behavioral vectors;
//   * golden context-matrix vectors (analysis/gameplay/p17_agent24_bp.json):
//     widget count 0/1/2, SelectGlassGuide valid/null, subsystem
//     available/missing, reward values (0, positive, int32 max, negative),
//     latent Delay 0.5 s resume (Linkage=SkipOffsetConst(26), Uid=1224517412)
//     vs synchronous completion;
//   * assertions against dg::story::recovered::execute_bp_program from
//     src/story/.../recovered_core_handlers.{hpp,cpp} (agent-27 helper slice).
#include <cmath>
#include <cstdint>
#include <fstream>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "dg/save/json.hpp"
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

std::string& bp_vectors_load_error() {
  static std::string error;
  return error;
}

const Json& bp_vectors_root() {
  static const Json root = []() -> Json {
    const std::string path =
        source_path("analysis/gameplay/p17_agent24_bp.json");
    std::ifstream input(path, std::ios::binary);
    if (!input) {
      bp_vectors_load_error() = "cannot open " + path;
      return Json();
    }
    std::ostringstream buffer;
    buffer << input.rdbuf();
    save::Result<Json> parsed = save::parse_json(buffer.str());
    if (!parsed.ok()) {
      bp_vectors_load_error() = "parse error in " + path + ": " +
                                parsed.error().message;
      return Json();
    }
    return parsed.take();
  }();
  return root;
}

bool json_bool(const Json& object, const char* key, bool fallback = false) {
  const Json* value = object.find(key);
  return value != nullptr && value->is_bool() ? value->as_bool() : fallback;
}

int64_t json_int(const Json& object, const char* key, int64_t fallback = 0) {
  const Json* value = object.find(key);
  if (value == nullptr) {
    return fallback;
  }
  if (value->is_integer()) {
    return value->as_int();
  }
  if (value->is_real()) {
    return static_cast<int64_t>(value->as_double());
  }
  return fallback;
}

double json_number(const Json& object, const char* key,
                   double fallback = 0.0) {
  const Json* value = object.find(key);
  if (value == nullptr) {
    return fallback;
  }
  if (value->is_real()) {
    return value->as_double();
  }
  if (value->is_integer()) {
    return static_cast<double>(value->as_int());
  }
  return fallback;
}

std::string json_string(const Json& object, const char* key,
                        const std::string& fallback = std::string()) {
  const Json* value = object.find(key);
  return value != nullptr && value->is_string() ? value->as_string()
                                                : fallback;
}

bool is_null_or_missing(const Json& object, const char* key) {
  const Json* value = object.find(key);
  return value == nullptr || value->is_null();
}

bool event_kind_from_name(const std::string& name, rec::BpEventKind& out) {
  static const rec::BpEventKind kinds[] = {
      rec::BpEventKind::ParentExecute,
      rec::BpEventKind::ResetFoundWidgets,
      rec::BpEventKind::GetAllWidgetsOfClass,
      rec::BpEventKind::ArrayIsNotEmpty,
      rec::BpEventKind::ArrayGet,
      rec::BpEventKind::ArrayGetOutOfBounds,
      rec::BpEventKind::Branch,
      rec::BpEventKind::WidgetAction,
      rec::BpEventKind::WidgetActionSkipped,
      rec::BpEventKind::DelayScheduled,
      rec::BpEventKind::Jump,
      rec::BpEventKind::GetWorldSubsystem,
      rec::BpEventKind::CalcVictoryCoinReward,
      rec::BpEventKind::GetGameInstanceSubsystem,
      rec::BpEventKind::AddCoin,
      rec::BpEventKind::ParentFinishExecute,
      rec::BpEventKind::PopExecutionFlow,
      rec::BpEventKind::Return,
  };
  for (rec::BpEventKind kind : kinds) {
    if (name == rec::bp_event_kind_name(kind)) {
      out = kind;
      return true;
    }
  }
  return false;
}

bool widget_action_from_name(const std::string& name,
                             rec::BpWidgetAction& out) {
  static const std::pair<const char*, rec::BpWidgetAction> table[] = {
      {"None", rec::BpWidgetAction::None},
      {"PopCoinUI", rec::BpWidgetAction::PopCoinUI},
      {"OutCoinUI", rec::BpWidgetAction::OutCoinUI},
      {"StartIn", rec::BpWidgetAction::StartIn},
      {"StartOut", rec::BpWidgetAction::StartOut},
  };
  for (const auto& entry : table) {
    if (name == entry.first) {
      out = entry.second;
      return true;
    }
  }
  return false;
}

bool widget_action_kind_matches(rec::BpWidgetAction action,
                                const std::string& kind_name) {
  switch (action) {
    case rec::BpWidgetAction::None:
      return kind_name == "None";
    case rec::BpWidgetAction::PopCoinUI:
      return kind_name == "PopCoinUI";
    case rec::BpWidgetAction::OutCoinUI:
      return kind_name == "OutCoinUI";
    case rec::BpWidgetAction::StartIn:
      return kind_name == "StartIn";
    case rec::BpWidgetAction::StartOut:
      return kind_name == "StartOut";
  }
  return false;
}

std::string vector_label(const Json& vec) {
  std::string id = json_string(vec, "id");
  if (id.empty()) {
    id = "<unnamed>";
  }
  return id + " [" + json_string(vec, "class") + "]";
}

std::string join_pcs(const std::vector<int>& pcs) {
  std::string out;
  for (std::size_t i = 0; i < pcs.size(); ++i) {
    if (i != 0) {
      out += ",";
    }
    out += std::to_string(pcs[i]);
  }
  return "[" + out + "]";
}

void expect_bool(::dg::test::CheckContext& dg_ctx, const std::string& label,
                 const char* key, bool actual, const Json& expected) {
  const Json* value = expected.find(key);
  if (value == nullptr || !value->is_bool()) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": expected." + key + " missing or not bool");
    return;
  }
  if (actual != value->as_bool()) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": " + key + " expected " +
                    (value->as_bool() ? "true" : "false") + " got " +
                    (actual ? "true" : "false"));
  }
}

void expect_int(::dg::test::CheckContext& dg_ctx, const std::string& label,
                const char* key, int64_t actual, const Json& expected) {
  const Json* value = expected.find(key);
  if (value == nullptr || !value->is_integer()) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": expected." + key + " missing or not integer");
    return;
  }
  if (actual != value->as_int()) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": " + key + " expected " +
                    std::to_string(value->as_int()) + " got " +
                    std::to_string(actual));
  }
}

void expect_number(::dg::test::CheckContext& dg_ctx, const std::string& label,
                   const char* key, double actual, const Json& expected) {
  const Json* value = expected.find(key);
  if (value == nullptr || !value->is_number()) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": expected." + key + " missing or not numeric");
    return;
  }
  const double wanted = json_number(expected, key);
  if (std::fabs(actual - wanted) > 1e-12) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": " + key + " expected " + std::to_string(wanted) +
                    " got " + std::to_string(actual));
  }
}

void expect_optional_string(::dg::test::CheckContext& dg_ctx,
                            const std::string& label, const char* key,
                            const std::string& actual, const Json& expected) {
  const Json* value = expected.find(key);
  if (value == nullptr) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": expected." + key + " missing");
    return;
  }
  if (value->is_null()) {
    if (!actual.empty()) {
      dg_ctx.fail(__FILE__, __LINE__,
                  label + ": " + key + " expected null/empty got \"" + actual +
                      "\"");
    }
    return;
  }
  if (!value->is_string()) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": expected." + key + " is not a string");
    return;
  }
  if (actual != value->as_string()) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": " + key + " expected \"" + value->as_string() +
                    "\" got \"" + actual + "\"");
  }
}

void check_pc_list(::dg::test::CheckContext& dg_ctx, const std::string& label,
                   const char* key, const std::vector<int>& actual,
                   const Json& expected) {
  const Json* value = expected.find(key);
  if (value == nullptr || !value->is_array()) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": expected." + key + " missing or not array");
    return;
  }
  const Json::Array& items = value->as_array();
  if (actual.size() != items.size()) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": " + key + " size expected " +
                    std::to_string(items.size()) + " got " +
                    std::to_string(actual.size()) + " (" + join_pcs(actual) +
                    ")");
    return;
  }
  for (std::size_t i = 0; i < items.size(); ++i) {
    if (!items[i].is_integer()) {
      dg_ctx.fail(__FILE__, __LINE__,
                  label + ": " + key + "[" + std::to_string(i) +
                      "] is not an integer");
      continue;
    }
    const int64_t wanted = items[i].as_int();
    if (static_cast<int64_t>(actual[i]) != wanted) {
      dg_ctx.fail(__FILE__, __LINE__,
                  label + ": " + key + "[" + std::to_string(i) +
                      "] expected " + std::to_string(wanted) + " got " +
                      std::to_string(actual[i]) + " (" + join_pcs(actual) +
                      ")");
    }
  }
}

void check_detail_contains(::dg::test::CheckContext& dg_ctx,
                           const std::string& label, std::size_t event_index,
                           const std::string& detail, const std::string& needle) {
  if (detail.find(needle) == std::string::npos) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": event[" + std::to_string(event_index) +
                    "] detail \"" + detail + "\" does not contain \"" + needle +
                    "\"");
  }
}

void check_events(::dg::test::CheckContext& dg_ctx, const std::string& label,
                  const rec::BpExecutionResult& result, const Json& expected) {
  const Json* events_value = expected.find("events");
  if (events_value == nullptr || !events_value->is_array()) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": expected.events missing or not array");
    return;
  }
  const Json::Array& events = events_value->as_array();
  if (result.events.size() != events.size()) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": event count expected " +
                    std::to_string(events.size()) + " got " +
                    std::to_string(result.events.size()));
    return;
  }
  const std::string action_name = json_string(expected, "widget_action_name");
  for (std::size_t i = 0; i < events.size(); ++i) {
    const Json& item = events[i];
    if (!item.is_object()) {
      dg_ctx.fail(__FILE__, __LINE__,
                  label + ": expected.events[" + std::to_string(i) +
                      "] is not an object");
      continue;
    }
    const std::string kind_name = json_string(item, "kind");
    rec::BpEventKind expected_kind = rec::BpEventKind::Return;
    if (!event_kind_from_name(kind_name, expected_kind)) {
      dg_ctx.fail(__FILE__, __LINE__,
                  label + ": events[" + std::to_string(i) +
                      "] unknown kind \"" + kind_name + "\"");
      continue;
    }
    const rec::BpEvent& actual = result.events[i];
    if (actual.kind != expected_kind) {
      dg_ctx.fail(__FILE__, __LINE__,
                  label + ": events[" + std::to_string(i) +
                      "].kind expected " + kind_name + " got " +
                      rec::bp_event_kind_name(actual.kind));
    }
    const int64_t wanted_pc = json_int(item, "pc", -1);
    if (static_cast<int64_t>(actual.pc) != wanted_pc) {
      dg_ctx.fail(__FILE__, __LINE__,
                  label + ": events[" + std::to_string(i) +
                      "].pc expected " + std::to_string(wanted_pc) + " got " +
                      std::to_string(actual.pc));
    }
    const bool wanted_latent = json_bool(item, "latent", false);
    if (actual.latent_resume != wanted_latent) {
      dg_ctx.fail(__FILE__, __LINE__,
                  label + ": events[" + std::to_string(i) +
                      "].latent expected " +
                      (wanted_latent ? "true" : "false") + " got " +
                      (actual.latent_resume ? "true" : "false"));
    }

    switch (actual.kind) {
      case rec::BpEventKind::DelayScheduled:
        check_detail_contains(dg_ctx, label, i, actual.detail, "0.5");
        check_detail_contains(dg_ctx, label, i, actual.detail,
                              "Linkage=SkipOffsetConst(26)");
        check_detail_contains(dg_ctx, label, i, actual.detail,
                              "Uid=1224517412");
        break;
      case rec::BpEventKind::WidgetAction:
      case rec::BpEventKind::WidgetActionSkipped:
        if (!action_name.empty()) {
          check_detail_contains(dg_ctx, label, i, actual.detail, action_name);
        }
        break;
      case rec::BpEventKind::GetWorldSubsystem:
        check_detail_contains(dg_ctx, label, i, actual.detail,
                              "BCS_MainGameSubsystem");
        break;
      case rec::BpEventKind::GetGameInstanceSubsystem:
        check_detail_contains(dg_ctx, label, i, actual.detail,
                              "BCS_PlayerProgressSubsystem");
        break;
      case rec::BpEventKind::CalcVictoryCoinReward:
        if (result.reward_computed) {
          check_detail_contains(dg_ctx, label, i, actual.detail, "reward=");
        } else {
          check_detail_contains(dg_ctx, label, i, actual.detail, "skipped");
        }
        break;
      case rec::BpEventKind::AddCoin:
        if (result.add_coin_invoked) {
          check_detail_contains(
              dg_ctx, label, i, actual.detail,
              "AddCoin(" + std::to_string(result.reward) + ")");
        } else {
          check_detail_contains(dg_ctx, label, i, actual.detail, "skipped");
        }
        break;
      case rec::BpEventKind::ParentExecute:
      case rec::BpEventKind::ParentFinishExecute:
        check_detail_contains(dg_ctx, label, i, actual.detail, "Execute");
        break;
      default:
        break;
    }
  }
}

void check_host_int(::dg::test::CheckContext& dg_ctx, const std::string& label,
                    const Json& host_state, const char* key, int64_t actual) {
  const Json* value = host_state.find(key);
  if (value == nullptr || !value->is_integer()) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": host_state." + key + " missing or not integer");
    return;
  }
  if (value->as_int() != actual) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": host_state." + key + " expected " +
                    std::to_string(actual) + " got " +
                    std::to_string(value->as_int()));
  }
}

void check_host_state(::dg::test::CheckContext& dg_ctx,
                      const std::string& label, const Json& vec,
                      const rec::BpExecutionResult& result) {
  const Json* host_ptr = vec.find("host_state");
  if (host_ptr == nullptr || !host_ptr->is_object()) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": host_state missing or not object");
    return;
  }
  const Json& host = *host_ptr;
  check_host_int(dg_ctx, label, host, "parent_execute_calls",
                 result.parent_execute_called ? 1 : 0);
  check_host_int(dg_ctx, label, host, "parent_finish_execute_calls",
                 result.parent_finish_execute_called ? 1 : 0);
  check_host_int(dg_ctx, label, host, "widget_action_calls",
                 result.widget_action_invoked ? 1 : 0);
  check_host_int(dg_ctx, label, host, "array_get_oob_events",
                 result.array_get_out_of_bounds ? 1 : 0);
  check_host_int(dg_ctx, label, host, "delay_timers_scheduled",
                 result.latent_delay_scheduled ? 1 : 0);
  check_host_int(dg_ctx, label, host, "calc_reward_calls",
                 result.reward_computed ? 1 : 0);
  check_host_int(dg_ctx, label, host, "add_coin_calls",
                 result.add_coin_invoked ? 1 : 0);
  check_host_int(dg_ctx, label, host, "coin_balance_delta",
                 result.coin_balance_delta);

  const Json* method = host.find("widget_action_method");
  if (method == nullptr) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": host_state.widget_action_method missing");
  } else if (result.widget_action_invoked) {
    const std::string wanted =
        rec::bp_widget_action_name(result.widget_action);
    if (!method->is_string() || method->as_string() != wanted) {
      dg_ctx.fail(__FILE__, __LINE__,
                  label + ": host_state.widget_action_method expected \"" +
                      wanted + "\" got " +
                      (method->is_string() ? "\"" + method->as_string() + "\""
                                           : std::string("non-string")));
    }
  } else if (!method->is_null()) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": host_state.widget_action_method expected null");
  }
}

rec::BpExecutionContext context_from_json(const Json& context) {
  rec::BpExecutionContext out;
  out.main_game_widget_count =
      static_cast<int>(json_int(context, "main_game_widget_count", 0));
  out.select_glass_guide_valid =
      json_bool(context, "select_glass_guide_valid", false);
  out.world_subsystem_available =
      json_bool(context, "world_subsystem_available", false);
  out.game_instance_subsystem_available =
      json_bool(context, "game_instance_subsystem_available", false);
  out.victory_coin_reward = json_int(context, "victory_coin_reward", 0);
  return out;
}

void check_used_vector(::dg::test::CheckContext& dg_ctx, const Json& vec) {
  const std::string label = vector_label(vec);
  const Json* context_ptr = vec.find("context");
  const Json* expected_ptr = vec.find("expected");
  if (context_ptr == nullptr || !context_ptr->is_object() ||
      expected_ptr == nullptr || !expected_ptr->is_object()) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": context or expected missing/not object");
    return;
  }
  const Json& context = *context_ptr;
  const Json& expected = *expected_ptr;
  const std::string class_name = json_string(vec, "class");
  const rec::BpExecutionContext execution_context =
      context_from_json(context);
  const rec::BpExecutionResult result =
      rec::execute_bp_program(class_name, execution_context);

  const rec::BpProgram* expected_program = rec::find_bp_program(class_name);
  if (expected_program == nullptr) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": find_bp_program returned nullptr");
    return;
  }
  if (result.program != expected_program) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": result.program does not point at find_bp_program");
  }

  expect_bool(dg_ctx, label, "known_class", result.known_class, expected);
  expect_bool(dg_ctx, label, "execute_return", result.execute_return,
              expected);
  expect_bool(dg_ctx, label, "completes_synchronously",
              result.completes_synchronously, expected);
  expect_bool(dg_ctx, label, "parent_execute_called",
              result.parent_execute_called, expected);
  expect_bool(dg_ctx, label, "parent_finish_execute_called",
              result.parent_finish_execute_called, expected);
  expect_bool(dg_ctx, label, "array_is_not_empty_guarded",
              result.array_is_not_empty_guarded, expected);
  expect_bool(dg_ctx, label, "array_is_not_empty", result.array_is_not_empty,
              expected);
  expect_bool(dg_ctx, label, "array_get_unguarded", result.array_get_unguarded,
              expected);
  expect_bool(dg_ctx, label, "array_get_out_of_bounds",
              result.array_get_out_of_bounds, expected);
  expect_bool(dg_ctx, label, "widget_action_invoked",
              result.widget_action_invoked, expected);
  expect_bool(dg_ctx, label, "select_glass_property_read",
              result.select_glass_property_read, expected);
  expect_bool(dg_ctx, label, "select_glass_property_valid",
              result.select_glass_property_valid, expected);
  expect_bool(dg_ctx, label, "latent_delay_scheduled",
              result.latent_delay_scheduled, expected);
  expect_bool(dg_ctx, label, "latent_resume_ran", result.latent_resume_ran,
              expected);
  expect_bool(dg_ctx, label, "world_subsystem_resolved",
              result.world_subsystem_resolved, expected);
  expect_bool(dg_ctx, label, "game_instance_subsystem_resolved",
              result.game_instance_subsystem_resolved, expected);
  expect_bool(dg_ctx, label, "reward_computed", result.reward_computed,
              expected);
  expect_bool(dg_ctx, label, "add_coin_invoked", result.add_coin_invoked,
              expected);
  expect_number(dg_ctx, label, "delay_seconds", result.delay_seconds,
                expected);
  expect_int(dg_ctx, label, "delay_linkage", result.delay_linkage, expected);
  expect_int(dg_ctx, label, "latent_resume_pc", result.latent_resume_pc,
             expected);
  expect_int(dg_ctx, label, "reward", result.reward, expected);
  expect_int(dg_ctx, label, "coin_balance_delta", result.coin_balance_delta,
             expected);

  // Program-level delay/timer metadata must agree with the parsed raw facts.
  expect_int(dg_ctx, label, "delay_linkage",
             expected_program->delay_linkage, expected);
  const int64_t expected_delay_uid = json_int(expected, "delay_uid", -999);
  if (static_cast<int64_t>(expected_program->delay_uid) != expected_delay_uid) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": program.delay_uid expected " +
                    std::to_string(expected_delay_uid) + " got " +
                    std::to_string(expected_program->delay_uid));
  }
  const std::string expected_delay_fn =
      json_string(expected, "delay_execution_function");
  if (std::string(expected_program->delay_execution_function) !=
      expected_delay_fn) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": program.delay_execution_function expected \"" +
                    expected_delay_fn + "\" got \"" +
                    std::string(expected_program->delay_execution_function) +
                    "\"");
  }
  if (std::fabs(static_cast<double>(expected_program->delay_seconds) -
                json_number(expected, "delay_seconds")) > 1e-6) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": program.delay_seconds mismatch");
  }

  const std::string expected_action = json_string(expected, "widget_action");
  rec::BpWidgetAction expected_widget_action = rec::BpWidgetAction::None;
  if (!widget_action_from_name(expected_action, expected_widget_action)) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": unknown expected widget_action \"" +
                    expected_action + "\"");
  } else if (result.widget_action != expected_widget_action) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": widget_action expected " + expected_action +
                    " got " +
                    rec::bp_widget_action_name(result.widget_action));
  }
  if (!widget_action_kind_matches(result.widget_action, expected_action)) {
    dg_ctx.fail(__FILE__, __LINE__,
                label + ": widget_action enum/kind mismatch");
  }
  if (const Json* action_name = expected.find("widget_action_name");
      action_name != nullptr && action_name->is_string()) {
    const std::string actual_name =
        rec::bp_widget_action_name(result.widget_action);
    if (actual_name != action_name->as_string()) {
      dg_ctx.fail(__FILE__, __LINE__,
                  label + ": widget_action_name expected \"" +
                      action_name->as_string() + "\" got \"" + actual_name +
                      "\"");
    }
  }

  check_pc_list(dg_ctx, label, "executed_pcs", result.executed_pcs, expected);
  check_pc_list(dg_ctx, label, "latent_pcs", result.latent_pcs, expected);
  check_events(dg_ctx, label, result, expected);
  check_host_state(dg_ctx, label, vec, result);
}

const Json* find_by_class(const Json::Array& items, const std::string& cls) {
  for (const Json& item : items) {
    if (item.is_object() && json_string(item, "class") == cls) {
      return &item;
    }
  }
  return nullptr;
}

const Json* find_package_check(const Json::Array& items,
                               const std::string& package_short) {
  for (const Json& item : items) {
    if (item.is_object() &&
        json_string(item, "package_short") == package_short) {
      return &item;
    }
  }
  return nullptr;
}

struct PackageExpectation {
  const char* package_short;
  const char* class_name;
  const char* package_file_short;
  int entry_offset;
  int expression_count;
  int execute_count;
  int export_count;
  bool used;
};

const PackageExpectation kPackageExpectations[] = {
    {"BP_ChobiCommand_AddCoinBattleWin",
     "BP_ChobiCommand_AddCoinBattleWin_C",
     "BP_ChobiCommand_AddCoinBattleWin.uasset", 182, 18, 3, 4, true},
    {"BP_ChobiCommand_HideCoinUI", "BP_ChobiCommand_HideCoinUI_C",
     "BP_ChobiCommand_HideCoinUI.uasset", 279, 17, 3, 6, true},
    {"BP_ChobiCommand_HideSelectGlassGuide",
     "BP_ChobiCommand_HideSelectGlassGuide_C",
     "BP_ChobiCommand_HideSelectGlassGuide.uasset", 301, 17, 3, 4, true},
    {"BP_ChobiCommand_ShowSelectGlassGuide",
     "BP_ChobiCommand_ShowSelectGlassGuide_C",
     "BP_ChobiCommand_ShowSelectGlassGuide.uasset", 301, 17, 3, 3, true},
    {"BP_ChobiCommand_ShowLetterBox", "BP_ChobiCommand_ShowLetterBox_C",
     "BP_ChobiCommand_ShowLetterBox.uasset", 262, 17, 3, 0, false},
    {"BP_ChobiCommand_HideLetterBox", "BP_ChobiCommand_HideLetterBox_C",
     "BP_ChobiCommand_HideLetterBox.uasset", 262, 17, 3, 0, false},
};

int pc_list_equal(const Json& array, const std::vector<int>& wanted) {
  if (!array.is_array() || array.as_array().size() != wanted.size()) {
    return 0;
  }
  for (std::size_t i = 0; i < wanted.size(); ++i) {
    if (!array.as_array()[i].is_integer() ||
        array.as_array()[i].as_int() != wanted[i]) {
      return 0;
    }
  }
  return 1;
}

}  // namespace

TEST_CASE("event_p17_agent24_bp.golden_document_contract") {
  const Json& root = bp_vectors_root();
  if (!root.is_object()) {
    dg_ctx.fail(__FILE__, __LINE__,
                "failed to load p17_agent24_bp.json: " +
                    bp_vectors_load_error());
    return;
  }
  CHECK_EQ(json_string(root, "schema"),
           std::string("dgps4.p17_agent24_bp/1"));
  CHECK_EQ(json_string(root, "generator"),
           std::string("tools/gameplay/p17_agent24_bp_vectors.py"));

  const Json* checks = root.find("checks");
  REQUIRE(checks != nullptr && checks->is_object());
  CHECK(checks->as_object().size() >= 20);
  for (const auto& entry : checks->as_object()) {
    if (!entry.second.is_bool() || !entry.second.as_bool()) {
      dg_ctx.fail(__FILE__, __LINE__,
                  "golden self-check failed: " + entry.first);
    }
  }

  const Json* base_dispatch = root.find("base_dispatch");
  REQUIRE(base_dispatch != nullptr && base_dispatch->is_object());
  CHECK_EQ(json_string(*base_dispatch, "slot84_thunk"),
           std::string("0x144486700"));
  CHECK_EQ(json_string(*base_dispatch, "helper"),
           std::string("0x1444807a0"));
  CHECK_EQ(json_string(*base_dispatch, "execute_fname"),
           std::string("0x148ad2218"));
  CHECK_EQ(json_string(*base_dispatch, "process_event_slot74"),
           std::string("0x1414cf160"));
  CHECK_EQ(json_int(*base_dispatch, "return_value"), int64_t(1));

  // Used 4 vs unused 2 BP classes.
  const Json* used_classes = root.find("used_classes");
  const Json* unused_classes = root.find("unused_classes");
  REQUIRE(used_classes != nullptr && used_classes->is_array());
  REQUIRE(unused_classes != nullptr && unused_classes->is_array());
  CHECK_EQ(static_cast<int64_t>(used_classes->as_array().size()), int64_t(4));
  CHECK_EQ(static_cast<int64_t>(unused_classes->as_array().size()),
           int64_t(2));

  // Raw package/function bytecode budgets match the CUE4Parse inputs.
  const Json* raw_checks = root.find("raw_package_checks");
  REQUIRE(raw_checks != nullptr && raw_checks->is_array());
  CHECK_EQ(static_cast<int64_t>(raw_checks->as_array().size()), int64_t(6));
  for (const PackageExpectation& expectation : kPackageExpectations) {
    const Json* item =
        find_package_check(raw_checks->as_array(), expectation.package_short);
    if (item == nullptr) {
      dg_ctx.fail(__FILE__, __LINE__,
                  std::string("raw_package_checks missing ") +
                      expectation.package_short);
      continue;
    }
    CHECK_EQ(json_string(*item, "class_name"),
             std::string(expectation.class_name));
    CHECK_EQ(json_int(*item, "entry_offset_inputs"),
             int64_t(expectation.entry_offset));
    CHECK_EQ(json_int(*item, "entry_offset_raw_execute"),
             int64_t(expectation.entry_offset));
    CHECK_EQ(json_int(*item, "execute_bytecode_count_inputs"),
             int64_t(expectation.execute_count));
    CHECK_EQ(json_int(*item, "execute_bytecode_count_raw"),
             int64_t(expectation.execute_count));
    CHECK_EQ(json_int(*item, "ubergraph_bytecode_count_inputs"),
             int64_t(expectation.expression_count));
    CHECK_EQ(json_int(*item, "ubergraph_expression_count_raw"),
             int64_t(expectation.expression_count));
    CHECK_EQ(json_int(*item, "observed_export_count"),
             int64_t(expectation.export_count));
    CHECK_EQ(json_int(*item, "bytecode_expression_count_inputs"),
             int64_t(expectation.execute_count +
                     expectation.expression_count));
    CHECK_EQ(json_int(*item, "sum_of_function_bytecode_counts"),
             int64_t(expectation.execute_count +
                     expectation.expression_count));
    CHECK(json_bool(*item, "entry_offset_match"));
    CHECK(json_bool(*item, "execute_bytecode_count_match"));
    CHECK(json_bool(*item, "expression_count_match"));
    CHECK(json_bool(*item, "sum_matches_inputs_total"));
    CHECK(json_bool(*item, "wrapped_instruction_elsewhere"));
    CHECK(json_bool(*item, "used_in_scripts") == expectation.used);
    const Json* unclassified = item->find("unclassified_instructions");
    CHECK(unclassified != nullptr && unclassified->is_array() &&
          unclassified->as_array().empty());
  }

  // Dossier step-table agreement with raw bytecode.
  const Json* dossier_rows = root.find("dossier_step_checks");
  REQUIRE(dossier_rows != nullptr && dossier_rows->is_array());
  CHECK_EQ(static_cast<int64_t>(dossier_rows->as_array().size()),
           int64_t(6));
  struct StepExpectation {
    const char* class_name;
    int entry_offset;
    int step_count;
    int body_count;
    std::vector<int> omitted_pcs;
  };
  const StepExpectation kStepExpectations[] = {
      {"BP_ChobiCommand_AddCoinBattleWin_C", 182, 15, 15, {}},
      {"BP_ChobiCommand_HideCoinUI_C", 279, 14, 15, {20}},
      {"BP_ChobiCommand_HideSelectGlassGuide_C", 301, 13, 15, {20, 281}},
      {"BP_ChobiCommand_ShowSelectGlassGuide_C", 301, 13, 15, {20, 281}},
      {"BP_ChobiCommand_ShowLetterBox_C", 262, 13, 14, {246}},
      {"BP_ChobiCommand_HideLetterBox_C", 262, 14, 14, {}},
  };
  const Json* interpreter_checks = root.find("interpreter_checks");
  REQUIRE(interpreter_checks != nullptr && interpreter_checks->is_object());
  CHECK_EQ(static_cast<int64_t>(interpreter_checks->as_object().size()),
           int64_t(6));
  for (const StepExpectation& expectation : kStepExpectations) {
    const Json* row =
        find_by_class(dossier_rows->as_array(), expectation.class_name);
    if (row == nullptr) {
      dg_ctx.fail(__FILE__, __LINE__,
                  std::string("dossier_step_checks missing ") +
                      expectation.class_name);
      continue;
    }
    CHECK_EQ(json_int(*row, "entry_offset_dossier"),
             int64_t(expectation.entry_offset));
    CHECK_EQ(json_int(*row, "entry_offset_raw_execute"),
             int64_t(expectation.entry_offset));
    CHECK_EQ(json_int(*row, "dossier_step_count"),
             int64_t(expectation.step_count));
    CHECK_EQ(json_int(*row, "raw_body_instruction_count"),
             int64_t(expectation.body_count));
    CHECK(json_bool(*row, "entry_offset_match"));
    CHECK(json_bool(*row, "all_dossier_pcs_present_in_raw"));
    CHECK(json_bool(*row, "raw_body_instruction_count_matches_expression_count"));
    const Json* omitted = row->find("raw_body_pcs_omitted_from_dossier");
    CHECK(omitted != nullptr &&
          pc_list_equal(*omitted, expectation.omitted_pcs) == 1);
    const Json* absent = row->find("dossier_pcs_absent_from_raw");
    CHECK(absent != nullptr && absent->is_array() &&
          absent->as_array().empty());
    const Json* steps = row->find("dossier_steps");
    CHECK(steps != nullptr && steps->is_array() &&
          static_cast<int>(steps->as_array().size()) ==
              expectation.step_count);
    const Json* agreement = row->find("fact_agreement");
    if (agreement == nullptr || !agreement->is_object()) {
      dg_ctx.fail(__FILE__, __LINE__,
                  std::string("fact_agreement missing for ") +
                      expectation.class_name);
    } else {
      for (const auto& item : agreement->as_object()) {
        if (!item.second.is_bool() || !item.second.as_bool()) {
          dg_ctx.fail(__FILE__, __LINE__,
                      std::string("fact_agreement false for ") +
                          expectation.class_name + ": " + item.first);
        }
      }
    }

    const Json* run = interpreter_checks->find(expectation.class_name);
    if (run == nullptr || !run->is_object()) {
      dg_ctx.fail(__FILE__, __LINE__,
                  std::string("interpreter_checks missing ") +
                      expectation.class_name);
      continue;
    }
    CHECK_EQ(json_int(*run, "dossier_step_count"),
             int64_t(expectation.step_count));
    CHECK(json_bool(*run, "dossier_pcs_all_executed"));
    CHECK(json_bool(*run, "latent_flag_agreement"));
    const Json* missing = run->find("missing_dossier_pcs");
    CHECK(missing != nullptr && missing->is_array() &&
          missing->as_array().empty());
    const Json* run_omitted = run->find("raw_body_pcs_omitted_from_dossier");
    CHECK(run_omitted != nullptr &&
          pc_list_equal(*run_omitted, expectation.omitted_pcs) == 1);
    CHECK(json_int(*run, "vectors", 0) >= 1);
  }

  // 17 shipped BP exports: 4/6/4/3, all propertyless, across 10 scripts.
  const Json* decoded = root.find("decoded_export_checks");
  REQUIRE(decoded != nullptr && decoded->is_object());
  CHECK_EQ(json_int(*decoded, "total_exports"), int64_t(17));
  CHECK_EQ(json_int(*decoded, "distinct_scripts"), int64_t(10));
  CHECK(json_bool(*decoded, "counts_match_dossier"));
  CHECK(json_bool(*decoded, "all_exports_propertyless"));
  const Json* counts = decoded->find("counts_by_class");
  REQUIRE(counts != nullptr && counts->is_object());
  CHECK_EQ(json_int(*counts, "BP_ChobiCommand_AddCoinBattleWin_C"),
           int64_t(4));
  CHECK_EQ(json_int(*counts, "BP_ChobiCommand_HideCoinUI_C"), int64_t(6));
  CHECK_EQ(json_int(*counts, "BP_ChobiCommand_HideSelectGlassGuide_C"),
           int64_t(4));
  CHECK_EQ(json_int(*counts, "BP_ChobiCommand_ShowSelectGlassGuide_C"),
           int64_t(3));
  CHECK_EQ(static_cast<int64_t>(counts->as_object().size()), int64_t(4));
  const Json* occurrences = decoded->find("occurrences");
  REQUIRE(occurrences != nullptr && occurrences->is_array());
  CHECK_EQ(static_cast<int64_t>(occurrences->as_array().size()),
           int64_t(17));
  for (const Json& occurrence : occurrences->as_array()) {
    CHECK_EQ(json_int(occurrence, "property_count"), int64_t(0));
    const std::string cls = json_string(occurrence, "class");
    CHECK(cls == "BP_ChobiCommand_AddCoinBattleWin_C" ||
          cls == "BP_ChobiCommand_HideCoinUI_C" ||
          cls == "BP_ChobiCommand_HideSelectGlassGuide_C" ||
          cls == "BP_ChobiCommand_ShowSelectGlassGuide_C");
  }

  // p09 behavioral vector file cross-check.
  const Json* p09 = root.find("p09_vector_file_checks");
  REQUIRE(p09 != nullptr && p09->is_object());
  CHECK_EQ(json_int(*p09, "count"), int64_t(4));
  CHECK(json_bool(*p09, "match"));
  const Json* p09_ids = p09->find("bp_behavioral_vector_ids");
  REQUIRE(p09_ids != nullptr && p09_ids->is_array());
  CHECK_EQ(static_cast<int64_t>(p09_ids->as_array().size()), int64_t(4));
  const Json* p09_call_sequences = p09->find("call_sequence_by_class");
  REQUIRE(p09_call_sequences != nullptr &&
          p09_call_sequences->is_object());
  CHECK_EQ(static_cast<int64_t>(p09_call_sequences->as_object().size()),
           int64_t(4));
}

TEST_CASE("event_p17_agent24_bp.decoded_exports_independent") {
  const Json& root = bp_vectors_root();
  if (!root.is_object()) {
    dg_ctx.fail(__FILE__, __LINE__,
                "failed to load p17_agent24_bp.json: " +
                    bp_vectors_load_error());
    return;
  }
  const save::Result<story::ScriptLibrary> loaded =
      story::ScriptLibrary::load_from_file(
          source_path("analysis/gameplay/event_scripts_decoded.json"));
  REQUIRE(loaded.ok());
  const story::ScriptLibrary& library = loaded.value();
  CHECK_EQ(static_cast<int64_t>(library.scripts().size()), int64_t(126));

  int64_t add_coin = 0;
  int64_t hide_coin = 0;
  int64_t show_glass = 0;
  int64_t hide_glass = 0;
  int64_t other_bp = 0;
  int64_t propertyful = 0;
  int64_t total_bp = 0;
  std::vector<std::string> asset_paths;
  for (const story::Script& script : library.scripts()) {
    bool script_has_bp = false;
    for (const story::Export& export_value : script.exports) {
      const std::string& cls = export_value.class_name;
      if (cls.rfind("BP_ChobiCommand_", 0) != 0) {
        continue;
      }
      ++total_bp;
      script_has_bp = true;
      if (cls == "BP_ChobiCommand_AddCoinBattleWin_C") {
        ++add_coin;
      } else if (cls == "BP_ChobiCommand_HideCoinUI_C") {
        ++hide_coin;
      } else if (cls == "BP_ChobiCommand_ShowSelectGlassGuide_C") {
        ++show_glass;
      } else if (cls == "BP_ChobiCommand_HideSelectGlassGuide_C") {
        ++hide_glass;
      } else {
        ++other_bp;
      }
      if (!export_value.properties.is_object() ||
          !export_value.properties.empty()) {
        ++propertyful;
      }
    }
    if (script_has_bp) {
      asset_paths.push_back(script.asset_path);
    }
  }
  CHECK_EQ(add_coin, int64_t(4));
  CHECK_EQ(hide_coin, int64_t(6));
  CHECK_EQ(show_glass, int64_t(3));
  CHECK_EQ(hide_glass, int64_t(4));
  CHECK_EQ(other_bp, int64_t(0));
  CHECK_EQ(total_bp, int64_t(17));
  CHECK_EQ(propertyful, int64_t(0));
  CHECK_EQ(static_cast<int64_t>(asset_paths.size()), int64_t(10));

  // The generator's decoded-export table must agree with this independent
  // ScriptLibrary walk.
  const Json* decoded = root.find("decoded_export_checks");
  REQUIRE(decoded != nullptr && decoded->is_object());
  CHECK_EQ(json_int(*decoded, "total_exports"), total_bp);
  CHECK_EQ(json_int(*decoded, "distinct_scripts"),
           static_cast<int64_t>(asset_paths.size()));
  const Json* counts = decoded->find("counts_by_class");
  REQUIRE(counts != nullptr && counts->is_object());
  CHECK_EQ(json_int(*counts, "BP_ChobiCommand_AddCoinBattleWin_C"),
           add_coin);
  CHECK_EQ(json_int(*counts, "BP_ChobiCommand_HideCoinUI_C"), hide_coin);
  CHECK_EQ(json_int(*counts, "BP_ChobiCommand_ShowSelectGlassGuide_C"),
           show_glass);
  CHECK_EQ(json_int(*counts, "BP_ChobiCommand_HideSelectGlassGuide_C"),
           hide_glass);
  CHECK(counts->find("BP_ChobiCommand_ShowLetterBox_C") == nullptr);
  CHECK(counts->find("BP_ChobiCommand_HideLetterBox_C") == nullptr);
}

TEST_CASE("event_p17_agent24_bp.programs_and_dossier_steps") {
  const Json& root = bp_vectors_root();
  if (!root.is_object()) {
    dg_ctx.fail(__FILE__, __LINE__,
                "failed to load p17_agent24_bp.json: " +
                    bp_vectors_load_error());
    return;
  }
  const Json* programs = root.find("programs");
  REQUIRE(programs != nullptr && programs->is_object());
  CHECK_EQ(static_cast<int64_t>(programs->as_object().size()), int64_t(6));
  const Json* dossier_rows = root.find("dossier_step_checks");
  REQUIRE(dossier_rows != nullptr && dossier_rows->is_array());
  const Json* p09 = root.find("p09_vector_file_checks");
  REQUIRE(p09 != nullptr && p09->is_object());
  const Json* p09_sequences = p09->find("call_sequence_by_class");
  REQUIRE(p09_sequences != nullptr && p09_sequences->is_object());

  CHECK_EQ(static_cast<int64_t>(rec::bp_programs().size()), int64_t(4));

  for (const PackageExpectation& expectation : kPackageExpectations) {
    const std::string cls = expectation.class_name;
    const Json* program = programs->find(cls);
    if (program == nullptr || !program->is_object()) {
      dg_ctx.fail(__FILE__, __LINE__,
                  std::string("programs missing ") + cls);
      continue;
    }
    CHECK_EQ(json_string(*program, "package_short"),
             std::string(expectation.package_short));
    CHECK_EQ(json_string(*program, "entry_function"),
             std::string("Execute"));
    const std::string expected_ubergraph =
        std::string("ExecuteUbergraph_") + expectation.package_short;
    CHECK_EQ(json_string(*program, "ubergraph_name"), expected_ubergraph);
    CHECK_EQ(json_string(*program, "ubergraph_called"), expected_ubergraph);
    CHECK_EQ(json_int(*program, "entry_offset"),
             int64_t(expectation.entry_offset));
    CHECK_EQ(json_bool(*program, "used_in_scripts"), expectation.used);
    const Json* instructions = program->find("instructions");
    REQUIRE(instructions != nullptr && instructions->is_array());
    CHECK_EQ(static_cast<int64_t>(instructions->as_array().size()),
             int64_t(expectation.expression_count));
    int64_t previous_pc = -1;
    for (const Json& instruction : instructions->as_array()) {
      const int64_t pc = json_int(instruction, "pc", -1);
      CHECK(pc > previous_pc);
      previous_pc = pc;
      CHECK(!json_string(instruction, "raw").empty());
    }

    const Json* facts = program->find("facts");
    if (facts == nullptr || !facts->is_object()) {
      dg_ctx.fail(__FILE__, __LINE__,
                  std::string("facts missing for ") + cls);
      continue;
    }
    CHECK_EQ(json_int(*facts, "entry_offset"),
             int64_t(expectation.entry_offset));
    CHECK_EQ(json_int(*facts, "ubergraph_expression_count"),
             int64_t(expectation.expression_count));
    CHECK_EQ(json_int(*facts, "array_get_pc"),
             int64_t(expectation.package_short ==
                             std::string("BP_ChobiCommand_AddCoinBattleWin")
                         ? 255
                         : (expectation.package_short ==
                                    std::string("BP_ChobiCommand_HideLetterBox")
                                ? 144
                                : (expectation.package_short ==
                                           std::string("BP_ChobiCommand_ShowLetterBox")
                                       ? 139
                                       : 153))));
    const Json* unclassified = facts->find("unclassified_pcs");
    CHECK(unclassified != nullptr && unclassified->is_array() &&
          unclassified->as_array().empty());

    const bool has_delay =
        expectation.package_short ==
        std::string("BP_ChobiCommand_AddCoinBattleWin");
    CHECK_EQ(json_bool(*facts, "has_latent_delay"), has_delay);
    const Json* delay = facts->find("delay");
    if (has_delay) {
      REQUIRE(delay != nullptr && delay->is_object());
      CHECK_EQ(json_int(*delay, "pc"), int64_t(346));
      CHECK_EQ(json_number(*delay, "seconds"), 0.5);
      CHECK_EQ(json_int(*delay, "linkage"), int64_t(26));
      CHECK_EQ(json_int(*delay, "uid"), int64_t(1224517412));
      CHECK_EQ(json_string(*delay, "execution_function"),
               std::string(
                   "ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin"));
      CHECK_EQ(json_string(*delay, "callback_target"), std::string("self"));
      CHECK_EQ(json_bool(*facts, "array_is_not_empty_guard"), false);
      CHECK_EQ(json_bool(*facts, "array_get_unguarded"), true);
      CHECK_EQ(json_string(*facts, "widget_class"),
               std::string("WB_MainGame_C"));
      CHECK_EQ(json_string(*facts, "widget_action_method"),
               std::string("Pop Coin UI"));
      CHECK_EQ(json_string(*facts, "widget_action_kind"),
               std::string("PopCoinUI"));
      CHECK(is_null_or_missing(*facts, "select_glass_property"));
      const Json* subsystems = facts->find("subsystem_classes");
      REQUIRE(subsystems != nullptr && subsystems->is_object());
      CHECK_EQ(json_string(*subsystems, "world"),
               std::string("BCS_MainGameSubsystem"));
      CHECK_EQ(json_string(*subsystems, "game_instance"),
               std::string("BCS_PlayerProgressSubsystem"));
      CHECK_EQ(json_string(*facts, "reward_method"),
               std::string("CalcVictoryCoinReward"));
      CHECK_EQ(json_string(*facts, "reward_owner_class"),
               std::string("BCS_MainGameSubsystem"));
      CHECK_EQ(json_string(*facts, "add_coin_method"), std::string("AddCoin"));
      CHECK_EQ(json_string(*facts, "add_coin_owner_class"),
               std::string("BCS_PlayerProgressSubsystem"));
    } else {
      CHECK(delay == nullptr || delay->is_null());
      CHECK_EQ(json_number(*facts, "delay", 0.0), 0.0);
      const bool letterbox =
          cls == "BP_ChobiCommand_ShowLetterBox_C" ||
          cls == "BP_ChobiCommand_HideLetterBox_C";
      if (letterbox) {
        CHECK_EQ(json_bool(*facts, "array_is_not_empty_guard"), true);
        CHECK_EQ(json_bool(*facts, "array_get_unguarded"), false);
        CHECK_EQ(json_string(*facts, "widget_class"),
                 std::string("WB_SharedDialogue_C"));
        CHECK_EQ(json_string(*facts, "widget_action_method"),
                 cls == "BP_ChobiCommand_ShowLetterBox_C"
                     ? std::string("ShowLetterBox")
                     : std::string("HideLetterBox"));
        CHECK_EQ(json_string(*facts, "widget_action_kind"),
                 cls == "BP_ChobiCommand_ShowLetterBox_C"
                     ? std::string("ShowLetterBox")
                     : std::string("HideLetterBox"));
        CHECK(is_null_or_missing(*facts, "select_glass_property"));
      } else {
        CHECK_EQ(json_bool(*facts, "array_is_not_empty_guard"), true);
        CHECK_EQ(json_bool(*facts, "array_get_unguarded"), false);
        CHECK_EQ(json_string(*facts, "widget_class"),
                 std::string("WB_MainGame_C"));
        const bool glass =
            cls == "BP_ChobiCommand_ShowSelectGlassGuide_C" ||
            cls == "BP_ChobiCommand_HideSelectGlassGuide_C";
        if (glass) {
          CHECK_EQ(json_string(*facts, "widget_action_method"),
                   cls == "BP_ChobiCommand_ShowSelectGlassGuide_C"
                       ? std::string("StartIn")
                       : std::string("StartOut"));
          CHECK_EQ(json_string(*facts, "widget_action_kind"),
                   cls == "BP_ChobiCommand_ShowSelectGlassGuide_C"
                       ? std::string("StartIn")
                       : std::string("StartOut"));
          CHECK_EQ(json_string(*facts, "select_glass_property"),
                   std::string("SelectGlassGuide"));
        } else {
          CHECK_EQ(json_string(*facts, "widget_action_method"),
                   std::string("Out Coin UI"));
          CHECK_EQ(json_string(*facts, "widget_action_kind"),
                   std::string("OutCoinUI"));
          CHECK(is_null_or_missing(*facts, "select_glass_property"));
        }
      }
      const Json* subsystems = facts->find("subsystem_classes");
      CHECK(subsystems != nullptr && subsystems->is_object() &&
            is_null_or_missing(*subsystems, "world") &&
            is_null_or_missing(*subsystems, "game_instance"));
      CHECK(is_null_or_missing(*facts, "reward_method"));
      CHECK(is_null_or_missing(*facts, "reward_owner_class"));
      CHECK(is_null_or_missing(*facts, "add_coin_method"));
      CHECK(is_null_or_missing(*facts, "add_coin_owner_class"));
    }

    // Host program table vs raw parsed facts.
    const rec::BpProgram* host_program = rec::find_bp_program(cls);
    if (!expectation.used) {
      CHECK(host_program == nullptr);
      continue;
    }
    REQUIRE(host_program != nullptr);
    CHECK_EQ(host_program->package_short,
             std::string(expectation.package_short));
    CHECK_EQ(host_program->entry_offset,
             json_int(*facts, "entry_offset"));
    CHECK_EQ(host_program->ubergraph_expr_count,
             json_int(*facts, "ubergraph_expression_count"));
    CHECK_EQ(host_program->array_is_not_empty_guard,
             json_bool(*facts, "array_is_not_empty_guard"));
    CHECK_EQ(host_program->unguarded_array_get,
             json_bool(*facts, "array_get_unguarded"));
    CHECK_EQ(std::string(host_program->widget_class),
             json_string(*facts, "widget_class"));
    CHECK_EQ(std::string(rec::bp_widget_action_name(
                 host_program->widget_action)),
             json_string(*facts, "widget_action_method"));
    CHECK(widget_action_kind_matches(
        host_program->widget_action,
        json_string(*facts, "widget_action_kind")));
    expect_optional_string(dg_ctx, cls, "select_glass_property",
                           std::string(host_program->select_glass_property),
                           *facts);
    CHECK_EQ(host_program->has_latent_delay,
             json_bool(*facts, "has_latent_delay"));
    if (has_delay) {
      REQUIRE(delay != nullptr && delay->is_object());
      CHECK_EQ(json_number(*delay, "seconds", 0.0), 0.5);
      CHECK(std::fabs(host_program->delay_seconds - 0.5f) < 1e-6f);
      CHECK_EQ(host_program->delay_linkage, int64_t(26));
      CHECK_EQ(host_program->delay_uid, int64_t(1224517412));
      CHECK_EQ(std::string(host_program->delay_execution_function),
               std::string(
                   "ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin"));
    } else {
      CHECK_EQ(host_program->delay_seconds, 0.0f);
      CHECK_EQ(host_program->delay_linkage, int64_t(-1));
      CHECK_EQ(host_program->delay_uid, int64_t(0));
      CHECK(std::string(host_program->delay_execution_function).empty());
    }
    CHECK_EQ(std::string(host_program->parent_execute_call),
             std::string("Class'CBS_Command:Execute'"));
    CHECK_EQ(std::string(host_program->finish_call),
             std::string("Class'CBS_Command:FinishExecute'"));

    const Json* subsystems = facts->find("subsystem_classes");
    REQUIRE(subsystems != nullptr && subsystems->is_object());
    // subsystem_classes uses "world"/"game_instance" while BpProgram fields
    // are world_subsystem/game_instance_subsystem; compare manually.
    const bool world_null = is_null_or_missing(*subsystems, "world");
    const std::string world_class =
        world_null ? std::string() : json_string(*subsystems, "world");
    if (world_class != std::string(host_program->world_subsystem)) {
      dg_ctx.fail(__FILE__, __LINE__,
                  cls + ": host world_subsystem \"" +
                      host_program->world_subsystem + "\" != raw \"" +
                      world_class + "\"");
    }
    const bool gi_null = is_null_or_missing(*subsystems, "game_instance");
    const std::string gi_class =
        gi_null ? std::string() : json_string(*subsystems, "game_instance");
    if (gi_class != std::string(host_program->game_instance_subsystem)) {
      dg_ctx.fail(__FILE__, __LINE__,
                  cls + ": host game_instance_subsystem \"" +
                      host_program->game_instance_subsystem +
                      "\" != raw \"" + gi_class + "\"");
    }
    expect_optional_string(dg_ctx, cls, "reward_method",
                           std::string(host_program->reward_method), *facts);
    expect_optional_string(dg_ctx, cls, "add_coin_method",
                           std::string(host_program->add_coin_method), *facts);
    expect_optional_string(dg_ctx, cls, "reward_owner_class",
                           std::string(host_program->world_subsystem), *facts);
    expect_optional_string(dg_ctx, cls, "add_coin_owner_class",
                           std::string(host_program->game_instance_subsystem),
                           *facts);

    // Host call_sequence is the curated p09 vector list; raw execution
    // sequence is recoverable from facts.call_sequence.
    if (const Json* p09_seq = p09_sequences->find(cls);
        p09_seq != nullptr && p09_seq->is_array()) {
      CHECK_EQ(static_cast<std::size_t>(host_program->call_sequence.size()),
               p09_seq->as_array().size());
      for (std::size_t i = 0;
           i < host_program->call_sequence.size() &&
           i < p09_seq->as_array().size();
           ++i) {
        const Json& entry = p09_seq->as_array()[i];
        CHECK(entry.is_string());
        if (entry.is_string()) {
          CHECK_EQ(std::string(host_program->call_sequence[i]),
                   entry.as_string());
        }
      }
    } else {
      dg_ctx.fail(__FILE__, __LINE__,
                  cls + ": missing p09 call_sequence_by_class entry");
    }
    const Json* raw_seq = facts->find("call_sequence");
    CHECK(raw_seq != nullptr && raw_seq->is_array() &&
          !raw_seq->as_array().empty());

    // Host dossier step table vs raw-verified dossier steps embedded in JSON.
    const Json* row = find_by_class(dossier_rows->as_array(), cls);
    REQUIRE(row != nullptr);
    const Json* steps = row->find("dossier_steps");
    REQUIRE(steps != nullptr && steps->is_array());
    CHECK_EQ(host_program->steps.size(), steps->as_array().size());
    for (std::size_t i = 0;
         i < host_program->steps.size() && i < steps->as_array().size();
         ++i) {
      const Json& step = steps->as_array()[i];
      CHECK_EQ(host_program->steps[i].pc, json_int(step, "pc"));
      CHECK_EQ(host_program->steps[i].latent_resume,
               json_bool(step, "latent_resume"));
      CHECK(std::string(host_program->steps[i].op).size() > 0);
    }
  }
}

TEST_CASE("event_p17_agent24_bp.context_matrix_vectors") {
  const Json& root = bp_vectors_root();
  if (!root.is_object()) {
    dg_ctx.fail(__FILE__, __LINE__,
                "failed to load p17_agent24_bp.json: " +
                    bp_vectors_load_error());
    return;
  }
  const Json* vectors = root.find("vectors");
  REQUIRE(vectors != nullptr && vectors->is_array());
  const Json::Array& items = vectors->as_array();
  CHECK_EQ(static_cast<int64_t>(items.size()), int64_t(32));

  int64_t add_coin = 0;
  int64_t hide_coin = 0;
  int64_t show_glass = 0;
  int64_t hide_glass = 0;
  bool saw_widget_0 = false;
  bool saw_widget_1 = false;
  bool saw_widget_2 = false;
  bool saw_glass_true = false;
  bool saw_glass_false = false;
  bool saw_world_true = false;
  bool saw_world_false = false;
  bool saw_gi_true = false;
  bool saw_gi_false = false;
  bool saw_reward_zero = false;
  bool saw_reward_positive = false;
  bool saw_reward_int32_max = false;
  bool saw_reward_negative = false;
  bool saw_latent_completion = false;
  bool saw_sync_completion = false;

  std::vector<std::string> ids;
  for (const Json& vec : items) {
    if (!vec.is_object()) {
      dg_ctx.fail(__FILE__, __LINE__, "vector entry is not an object");
      continue;
    }
    ids.push_back(json_string(vec, "id"));
    const std::string cls = json_string(vec, "class");
    if (cls == "BP_ChobiCommand_AddCoinBattleWin_C") {
      ++add_coin;
    } else if (cls == "BP_ChobiCommand_HideCoinUI_C") {
      ++hide_coin;
    } else if (cls == "BP_ChobiCommand_ShowSelectGlassGuide_C") {
      ++show_glass;
    } else if (cls == "BP_ChobiCommand_HideSelectGlassGuide_C") {
      ++hide_glass;
    } else {
      dg_ctx.fail(__FILE__, __LINE__,
                  vector_label(vec) + ": unexpected class");
    }
    const Json* context_ptr = vec.find("context");
    if (context_ptr != nullptr && context_ptr->is_object()) {
      const int64_t widget_count =
          json_int(*context_ptr, "main_game_widget_count", -1);
      saw_widget_0 = saw_widget_0 || widget_count == 0;
      saw_widget_1 = saw_widget_1 || widget_count == 1;
      saw_widget_2 = saw_widget_2 || widget_count == 2;
      const bool glass_valid =
          json_bool(*context_ptr, "select_glass_guide_valid", false);
      saw_glass_true = saw_glass_true || glass_valid;
      saw_glass_false = saw_glass_false || !glass_valid;
      const bool world =
          json_bool(*context_ptr, "world_subsystem_available", false);
      saw_world_true = saw_world_true || world;
      saw_world_false = saw_world_false || !world;
      const bool gi = json_bool(
          *context_ptr, "game_instance_subsystem_available", false);
      saw_gi_true = saw_gi_true || gi;
      saw_gi_false = saw_gi_false || !gi;
      const int64_t reward = json_int(*context_ptr, "victory_coin_reward", 0);
      saw_reward_zero = saw_reward_zero || reward == 0;
      saw_reward_positive = saw_reward_positive || reward > 0;
      saw_reward_int32_max =
          saw_reward_int32_max || reward == 2147483647;
      saw_reward_negative = saw_reward_negative || reward < 0;
    }
    const Json* expected_ptr = vec.find("expected");
    if (expected_ptr != nullptr && expected_ptr->is_object()) {
      const bool completes_sync =
          json_bool(*expected_ptr, "completes_synchronously", false);
      saw_sync_completion = saw_sync_completion || completes_sync;
      saw_latent_completion = saw_latent_completion || !completes_sync;
    }
    check_used_vector(dg_ctx, vec);
  }
  CHECK_EQ(add_coin, int64_t(21));
  CHECK_EQ(hide_coin, int64_t(3));
  CHECK_EQ(show_glass, int64_t(4));
  CHECK_EQ(hide_glass, int64_t(4));
  CHECK(saw_widget_0);
  CHECK(saw_widget_1);
  CHECK(saw_widget_2);
  CHECK(saw_glass_true);
  CHECK(saw_glass_false);
  CHECK(saw_world_true);
  CHECK(saw_world_false);
  CHECK(saw_gi_true);
  CHECK(saw_gi_false);
  CHECK(saw_reward_zero);
  CHECK(saw_reward_positive);
  CHECK(saw_reward_int32_max);
  CHECK(saw_reward_negative);
  CHECK(saw_latent_completion);
  CHECK(saw_sync_completion);

  // Every vector id must be unique.
  for (std::size_t i = 0; i < ids.size(); ++i) {
    for (std::size_t j = i + 1; j < ids.size(); ++j) {
      if (ids[i] == ids[j]) {
        dg_ctx.fail(__FILE__, __LINE__, "duplicate vector id " + ids[i]);
      }
    }
  }

  const Json* matrix = root.find("context_matrix");
  REQUIRE(matrix != nullptr && matrix->is_object());
  CHECK_EQ(json_int(*matrix, "used_vector_count"), int64_t(32));
  CHECK_EQ(json_int(*matrix, "unused_vector_count"), int64_t(6));
  CHECK_EQ(json_int(*matrix, "addcoin_vector_count"), int64_t(21));
}

TEST_CASE("event_p17_agent24_bp.unused_letterbox_sim_and_rejection") {
  const Json& root = bp_vectors_root();
  if (!root.is_object()) {
    dg_ctx.fail(__FILE__, __LINE__,
                "failed to load p17_agent24_bp.json: " +
                    bp_vectors_load_error());
    return;
  }
  const Json* unused = root.find("unused_letterbox_vectors");
  REQUIRE(unused != nullptr && unused->is_array());
  const Json::Array& items = unused->as_array();
  CHECK_EQ(static_cast<int64_t>(items.size()), int64_t(6));

  const std::vector<int> show_empty_path = {
      262, 231, 241, 246, 15, 26, 78, 129, 251, 261, 267};
  const std::vector<int> show_non_empty_path = {
      262, 231, 241, 246, 15, 26, 78, 129, 139, 194, 230, 251, 261, 267};
  const std::vector<int> hide_empty_path = {
      262, 247, 257, 15, 20, 31, 83, 134, 236, 246, 267};
  const std::vector<int> hide_non_empty_path = {
      262, 247, 257, 15, 20, 31, 83, 134, 144, 199, 235, 236, 246, 267};

  for (const Json& vec : items) {
    const std::string label = vector_label(vec);
    const std::string cls = json_string(vec, "class");
    const bool show = cls == "BP_ChobiCommand_ShowLetterBox_C";
    const bool hide = cls == "BP_ChobiCommand_HideLetterBox_C";
    if (!show && !hide) {
      dg_ctx.fail(__FILE__, __LINE__,
                  label + ": unexpected unused class");
      continue;
    }
    const Json* context_ptr = vec.find("context");
    const Json* expected_ptr = vec.find("expected");
    if (context_ptr == nullptr || expected_ptr == nullptr) {
      dg_ctx.fail(__FILE__, __LINE__,
                  label + ": missing context/expected");
      continue;
    }
    const rec::BpExecutionContext context = context_from_json(*context_ptr);
    const rec::BpExecutionResult result =
        rec::execute_bp_program(cls, context);
    // Host model covers the 4 shipped classes only; unused cooked packages
    // and unlisted classes are explicitly unknown.
    CHECK(!result.known_class);
    CHECK(!result.execute_return);
    CHECK(result.program == nullptr);
    CHECK(result.events.empty());
    CHECK(result.executed_pcs.empty());
    CHECK(result.latent_pcs.empty());
    CHECK(!result.parent_execute_called);
    CHECK(!result.parent_finish_execute_called);
    CHECK(!result.array_is_not_empty_guarded);
    CHECK(!result.array_is_not_empty);
    CHECK(!result.array_get_unguarded);
    CHECK(!result.array_get_out_of_bounds);
    CHECK(!result.widget_action_invoked);
    CHECK(result.widget_action == rec::BpWidgetAction::None);
    CHECK(!result.select_glass_property_read);
    CHECK(!result.select_glass_property_valid);
    CHECK(!result.latent_delay_scheduled);
    CHECK(!result.latent_resume_ran);
    CHECK_EQ(result.latent_resume_pc, int64_t(-1));
    CHECK_EQ(result.delay_linkage, int64_t(-1));
    CHECK_EQ(result.delay_seconds, 0.0);
    CHECK(!result.world_subsystem_resolved);
    CHECK(!result.game_instance_subsystem_resolved);
    CHECK(!result.reward_computed);
    CHECK_EQ(result.reward, int64_t(0));
    CHECK(!result.add_coin_invoked);
    CHECK_EQ(result.coin_balance_delta, int64_t(0));
    CHECK(!result.completes_synchronously);

    // The independent raw-bytecode simulation still models the unused
    // packages faithfully (guarded POPIFNOT path + flow stack).
    const Json& expected = *expected_ptr;
    expect_bool(dg_ctx, label, "known_class", true, expected);
    expect_bool(dg_ctx, label, "execute_return", true, expected);
    expect_bool(dg_ctx, label, "completes_synchronously", true, expected);
    expect_bool(dg_ctx, label, "array_is_not_empty_guarded", true, expected);
    expect_bool(dg_ctx, label, "array_get_unguarded", false, expected);
    expect_bool(dg_ctx, label, "array_get_out_of_bounds", false, expected);
    expect_bool(dg_ctx, label, "latent_resume_ran", false, expected);
    expect_bool(dg_ctx, label, "parent_execute_called", true, expected);
    expect_bool(dg_ctx, label, "parent_finish_execute_called", true,
                expected);
    const bool non_empty = context.main_game_widget_count > 0;
    expect_bool(dg_ctx, label, "array_is_not_empty", non_empty, expected);
    expect_bool(dg_ctx, label, "widget_action_invoked", non_empty, expected);
    expect_bool(dg_ctx, label, "select_glass_property_read", false, expected);
    const std::vector<int>& wanted_pcs =
        show ? (non_empty ? show_non_empty_path : show_empty_path)
             : (non_empty ? hide_non_empty_path : hide_empty_path);
    const Json* pcs = expected.find("executed_pcs");
    if (pcs == nullptr || pc_list_equal(*pcs, wanted_pcs) != 1) {
      dg_ctx.fail(__FILE__, __LINE__,
                  label + ": simulator executed_pcs mismatch");
    }
    const Json* latent = expected.find("latent_pcs");
    CHECK(latent != nullptr && latent->is_array() &&
          latent->as_array().empty());
    // Expected events exclude raw local flow-control steps that have no host
    // event kind (prologue push_flow/computed_jump_entry, pop_if_not).
    const Json* trace = vec.find("trace");
    REQUIRE(trace != nullptr && trace->is_object());
    const Json* trace_sync = trace->find("sync");
    REQUIRE(trace_sync != nullptr && trace_sync->is_array());
    std::vector<int> event_pcs_from_trace;
    for (const Json& step : trace_sync->as_array()) {
      const std::string raw_kind = json_string(step, "raw_kind");
      if (raw_kind == "push_flow" || raw_kind == "computed_jump_entry" ||
          raw_kind == "pop_if_not" || raw_kind == "jump_if_not" ||
          raw_kind == "end_of_script") {
        continue;
      }
      event_pcs_from_trace.push_back(static_cast<int>(json_int(step, "pc", -1)));
    }
    const Json* events = expected.find("events");
    REQUIRE(events != nullptr && events->is_array());
    CHECK_EQ(static_cast<int64_t>(events->as_array().size()),
             static_cast<int64_t>(event_pcs_from_trace.size()));
    for (std::size_t i = 0;
         i < events->as_array().size() && i < event_pcs_from_trace.size();
         ++i) {
      const Json& event = events->as_array()[i];
      rec::BpEventKind kind = rec::BpEventKind::Return;
      const std::string kind_name = json_string(event, "kind");
      if (!event_kind_from_name(kind_name, kind)) {
        dg_ctx.fail(__FILE__, __LINE__,
                    label + ": simulator emitted unknown event kind \"" +
                        kind_name + "\"");
      }
      CHECK_EQ(json_int(event, "pc", -1),
               static_cast<int64_t>(event_pcs_from_trace[i]));
      CHECK(!json_bool(event, "latent", false));
    }
  }

  const rec::BpExecutionResult unlisted = rec::execute_bp_program(
      "BP_ChobiCommand_Unlisted_C", rec::BpExecutionContext{});
  CHECK(!unlisted.known_class);
  CHECK(!unlisted.execute_return);
  CHECK(unlisted.program == nullptr);
  CHECK(unlisted.events.empty());
  CHECK(unlisted.executed_pcs.empty());
  CHECK(rec::find_bp_program("BP_ChobiCommand_ShowLetterBox_C") == nullptr);
  CHECK(rec::find_bp_program("BP_ChobiCommand_HideLetterBox_C") == nullptr);
}

TEST_CASE("event_p17_agent24_bp.delay_and_reward_semantics") {
  rec::BpExecutionContext context;
  context.main_game_widget_count = 1;
  context.world_subsystem_available = true;
  context.game_instance_subsystem_available = true;
  context.victory_coin_reward = 250;
  const rec::BpExecutionResult result =
      rec::execute_bp_program("BP_ChobiCommand_AddCoinBattleWin_C", context);
  REQUIRE(result.program != nullptr);
  CHECK(result.known_class);
  CHECK(result.execute_return);
  CHECK(!result.completes_synchronously);
  CHECK(!result.array_is_not_empty_guarded);
  CHECK(result.array_get_unguarded);
  CHECK(!result.array_get_out_of_bounds);
  CHECK(result.widget_action_invoked);
  CHECK(result.widget_action == rec::BpWidgetAction::PopCoinUI);
  CHECK(result.latent_delay_scheduled);
  CHECK(result.latent_resume_ran);
  CHECK_EQ(result.latent_resume_pc, int64_t(26));
  CHECK_EQ(result.delay_linkage, int64_t(26));
  CHECK_EQ(result.delay_seconds, 0.5);
  CHECK_EQ(result.program->delay_uid, int64_t(1224517412));
  CHECK_EQ(std::string(result.program->delay_execution_function),
           std::string("ExecuteUbergraph_BP_ChobiCommand_AddCoinBattleWin"));
  CHECK(result.world_subsystem_resolved);
  CHECK(result.game_instance_subsystem_resolved);
  CHECK(result.reward_computed);
  CHECK_EQ(result.reward, int64_t(250));
  CHECK(result.add_coin_invoked);
  CHECK_EQ(result.coin_balance_delta, int64_t(250));

  const std::vector<int> expected_sync = {182, 192, 203, 255,
                                          310, 346, 400, 401};
  const std::vector<int> expected_latent = {26, 56, 106, 136, 177, 15, 25};
  CHECK(result.executed_pcs == expected_sync);
  CHECK(result.latent_pcs == expected_latent);
  REQUIRE(result.events.size() == 15);
  for (std::size_t i = 0; i < 8; ++i) {
    CHECK(!result.events[i].latent_resume);
  }
  for (std::size_t i = 8; i < 15; ++i) {
    CHECK(result.events[i].latent_resume);
  }
  CHECK(result.events[5].kind == rec::BpEventKind::DelayScheduled);
  CHECK_EQ(result.events[5].pc, int64_t(346));
  CHECK(result.events[5].detail.find("Linkage=SkipOffsetConst(26)") !=
        std::string::npos);
  CHECK(result.events[5].detail.find("Uid=1224517412") !=
        std::string::npos);
  CHECK(result.events[13].kind == rec::BpEventKind::ParentFinishExecute);
  CHECK_EQ(result.events[13].pc, int64_t(15));
  CHECK(result.events[14].kind == rec::BpEventKind::PopExecutionFlow);
  CHECK_EQ(result.events[14].pc, int64_t(25));

  // Reward values: zero, one, positive, int32 max, negative, int32 min.
  const int64_t rewards[] = {0, 1, 42, 2147483647, -7, -2147483648LL};
  for (int64_t reward : rewards) {
    rec::BpExecutionContext reward_context = context;
    reward_context.victory_coin_reward = reward;
    const rec::BpExecutionResult reward_result = rec::execute_bp_program(
        "BP_ChobiCommand_AddCoinBattleWin_C", reward_context);
    CHECK(reward_result.reward_computed);
    CHECK_EQ(reward_result.reward, reward);
    CHECK(reward_result.add_coin_invoked);
    CHECK_EQ(reward_result.coin_balance_delta, reward);
    CHECK(reward_result.events[9].kind ==
          rec::BpEventKind::CalcVictoryCoinReward);
    CHECK(reward_result.events[11].kind == rec::BpEventKind::AddCoin);
    CHECK(reward_result.events[11].detail.find(
              "AddCoin(" + std::to_string(reward) + ")") !=
          std::string::npos);
  }

  // Missing world subsystem: CalcVictoryCoinReward skipped, reward stays 0,
  // AddCoin still called with 0 because game instance subsystem is available.
  {
    rec::BpExecutionContext missing_world = context;
    missing_world.world_subsystem_available = false;
    missing_world.victory_coin_reward = 250;
    const rec::BpExecutionResult r = rec::execute_bp_program(
        "BP_ChobiCommand_AddCoinBattleWin_C", missing_world);
    CHECK(!r.world_subsystem_resolved);
    CHECK(!r.reward_computed);
    CHECK_EQ(r.reward, int64_t(0));
    CHECK(r.game_instance_subsystem_resolved);
    CHECK(r.add_coin_invoked);
    CHECK_EQ(r.coin_balance_delta, int64_t(0));
    CHECK(r.events[9].detail.find("skipped") != std::string::npos);
    CHECK(r.events[11].detail.find("AddCoin(0)") != std::string::npos);
    CHECK(r.latent_resume_ran);
  }
  // Missing game-instance subsystem: reward computed, AddCoin skipped.
  {
    rec::BpExecutionContext missing_gi = context;
    missing_gi.game_instance_subsystem_available = false;
    missing_gi.victory_coin_reward = 250;
    const rec::BpExecutionResult r = rec::execute_bp_program(
        "BP_ChobiCommand_AddCoinBattleWin_C", missing_gi);
    CHECK(r.world_subsystem_resolved);
    CHECK(r.reward_computed);
    CHECK_EQ(r.reward, int64_t(250));
    CHECK(!r.game_instance_subsystem_resolved);
    CHECK(!r.add_coin_invoked);
    CHECK_EQ(r.coin_balance_delta, int64_t(0));
    CHECK(r.events[11].kind == rec::BpEventKind::AddCoin);
    CHECK(r.events[11].detail.find("skipped") != std::string::npos);
  }
  // Both subsystems missing: reward 0, AddCoin skipped.
  {
    rec::BpExecutionContext missing_both = context;
    missing_both.world_subsystem_available = false;
    missing_both.game_instance_subsystem_available = false;
    const rec::BpExecutionResult r = rec::execute_bp_program(
        "BP_ChobiCommand_AddCoinBattleWin_C", missing_both);
    CHECK(!r.reward_computed);
    CHECK_EQ(r.reward, int64_t(0));
    CHECK(!r.add_coin_invoked);
    CHECK_EQ(r.coin_balance_delta, int64_t(0));
  }
  // Widget count 0: unguarded Array_Get OOB, skipped Pop Coin UI, Delay and
  // latent reward/AddCoin still run.
  {
    rec::BpExecutionContext no_widgets = context;
    no_widgets.main_game_widget_count = 0;
    no_widgets.victory_coin_reward = 80;
    const rec::BpExecutionResult r = rec::execute_bp_program(
        "BP_ChobiCommand_AddCoinBattleWin_C", no_widgets);
    CHECK(r.array_get_out_of_bounds);
    CHECK(!r.widget_action_invoked);
    CHECK(r.events[3].kind == rec::BpEventKind::ArrayGetOutOfBounds);
    CHECK_EQ(r.events[3].pc, int64_t(255));
    CHECK(r.events[4].kind == rec::BpEventKind::WidgetActionSkipped);
    CHECK_EQ(r.events[4].pc, int64_t(310));
    CHECK(r.latent_delay_scheduled);
    CHECK(r.latent_resume_ran);
    CHECK(r.reward_computed);
    CHECK_EQ(r.reward, int64_t(80));
    CHECK(r.add_coin_invoked);
    CHECK_EQ(r.coin_balance_delta, int64_t(80));
    CHECK(r.executed_pcs == expected_sync);
    CHECK(r.latent_pcs == expected_latent);
  }
  // Widget count 2: only FoundWidgets[0] is read, no OOB.
  {
    rec::BpExecutionContext two_widgets = context;
    two_widgets.main_game_widget_count = 2;
    two_widgets.victory_coin_reward = 100;
    const rec::BpExecutionResult r = rec::execute_bp_program(
        "BP_ChobiCommand_AddCoinBattleWin_C", two_widgets);
    CHECK(!r.array_get_out_of_bounds);
    CHECK(r.widget_action_invoked);
    CHECK_EQ(r.reward, int64_t(100));
    CHECK_EQ(r.coin_balance_delta, int64_t(100));
  }
}

TEST_CASE("event_p17_agent24_bp.sync_widget_guards_and_property") {
  // HideCoinUI: guarded Array_IsNotEmpty, raw pc20 Jump(284) included.
  {
    rec::BpExecutionContext non_empty;
    non_empty.main_game_widget_count = 1;
    const rec::BpExecutionResult r =
        rec::execute_bp_program("BP_ChobiCommand_HideCoinUI_C", non_empty);
    CHECK(r.known_class);
    CHECK(r.execute_return);
    CHECK(r.completes_synchronously);
    CHECK(r.array_is_not_empty_guarded);
    CHECK(r.array_is_not_empty);
    CHECK(!r.array_get_unguarded);
    CHECK(!r.array_get_out_of_bounds);
    CHECK(r.widget_action_invoked);
    CHECK(r.widget_action == rec::BpWidgetAction::OutCoinUI);
    CHECK_EQ(std::string(rec::bp_widget_action_name(r.widget_action)),
             std::string("Out Coin UI"));
    CHECK(!r.latent_delay_scheduled);
    CHECK(!r.latent_resume_ran);
    CHECK_EQ(r.delay_linkage, int64_t(-1));
    CHECK_EQ(r.latent_resume_pc, int64_t(-1));
    const std::vector<int> expected_path = {279, 264, 274, 25,  36,
                                            88,  139, 153, 208, 244,
                                            10,  20,  284};
    CHECK(r.executed_pcs == expected_path);
    CHECK(r.latent_pcs.empty());
    REQUIRE(r.events.size() == expected_path.size());
    CHECK(r.events[11].kind == rec::BpEventKind::Jump);
    CHECK_EQ(r.events[11].pc, int64_t(20));
    CHECK(r.events[11].detail.find("Jump(284)") != std::string::npos);
    CHECK(r.events.back().kind == rec::BpEventKind::Return);
    CHECK_EQ(r.events.back().pc, int64_t(284));
  }
  {
    rec::BpExecutionContext empty;
    empty.main_game_widget_count = 0;
    const rec::BpExecutionResult r =
        rec::execute_bp_program("BP_ChobiCommand_HideCoinUI_C", empty);
    CHECK(r.execute_return);
    CHECK(r.completes_synchronously);
    CHECK(r.array_is_not_empty_guarded);
    CHECK(!r.array_is_not_empty);
    CHECK(!r.array_get_out_of_bounds);
    CHECK(!r.widget_action_invoked);
    CHECK(r.parent_execute_called);
    CHECK(r.parent_finish_execute_called);
    const std::vector<int> expected_path = {279, 264, 274, 25,  36,
                                            88,  139, 249, 259, 284};
    CHECK(r.executed_pcs == expected_path);
    REQUIRE(r.events.size() == expected_path.size());
    CHECK(r.events[7].kind == rec::BpEventKind::ParentFinishExecute);
    CHECK_EQ(r.events[7].pc, int64_t(249));
    CHECK(r.events[8].kind == rec::BpEventKind::Jump);
    CHECK_EQ(r.events[8].pc, int64_t(259));
    CHECK(r.events[8].detail.find("Jump(284)") != std::string::npos);
  }

  // Show/HideSelectGlassGuide: instance property SelectGlassGuide + StartIn/
  // StartOut; null property attempts the read but skips the call.
  const std::vector<int> glass_non_empty_path = {
      301, 286, 296, 25,  36,  88,  139,
      153, 208, 266, 10,  20,  306};
  const std::vector<int> glass_empty_path = {
      301, 286, 296, 25, 36, 88, 139, 271, 281, 306};
  struct GlassExpectation {
    const char* class_name;
    rec::BpWidgetAction action;
    const char* action_name;
  };
  const GlassExpectation glass_cases[] = {
      {"BP_ChobiCommand_ShowSelectGlassGuide_C",
       rec::BpWidgetAction::StartIn, "StartIn"},
      {"BP_ChobiCommand_HideSelectGlassGuide_C",
       rec::BpWidgetAction::StartOut, "StartOut"},
  };
  for (const GlassExpectation& expectation : glass_cases) {
    CHECK_EQ(std::string(rec::find_bp_program(expectation.class_name)
                             ->select_glass_property),
             std::string("SelectGlassGuide"));
    {
      rec::BpExecutionContext valid;
      valid.main_game_widget_count = 1;
      valid.select_glass_guide_valid = true;
      const rec::BpExecutionResult r =
          rec::execute_bp_program(expectation.class_name, valid);
      CHECK(r.known_class);
      CHECK(r.execute_return);
      CHECK(r.completes_synchronously);
      CHECK(r.array_is_not_empty_guarded);
      CHECK(r.array_is_not_empty);
      CHECK(!r.array_get_unguarded);
      CHECK(r.select_glass_property_read);
      CHECK(r.select_glass_property_valid);
      CHECK(r.widget_action_invoked);
      CHECK(r.widget_action == expectation.action);
      CHECK_EQ(std::string(rec::bp_widget_action_name(r.widget_action)),
               std::string(expectation.action_name));
      CHECK(r.executed_pcs == glass_non_empty_path);
      REQUIRE(r.events.size() == glass_non_empty_path.size());
      CHECK(r.events[8].kind == rec::BpEventKind::WidgetAction);
      CHECK_EQ(r.events[8].pc, int64_t(208));
      CHECK(r.events[8].detail.find(expectation.action_name) !=
            std::string::npos);
      CHECK(r.events[11].kind == rec::BpEventKind::Jump);
      CHECK_EQ(r.events[11].pc, int64_t(20));
      CHECK(r.events[11].detail.find("Jump(306)") != std::string::npos);
    }
    {
      rec::BpExecutionContext null_property;
      null_property.main_game_widget_count = 1;
      null_property.select_glass_guide_valid = false;
      const rec::BpExecutionResult r =
          rec::execute_bp_program(expectation.class_name, null_property);
      CHECK(r.select_glass_property_read);
      CHECK(!r.select_glass_property_valid);
      CHECK(!r.widget_action_invoked);
      CHECK(r.parent_finish_execute_called);
      CHECK(r.executed_pcs == glass_non_empty_path);
      REQUIRE(r.events.size() == glass_non_empty_path.size());
      CHECK(r.events[8].kind == rec::BpEventKind::WidgetActionSkipped);
      CHECK_EQ(r.events[8].pc, int64_t(208));
      CHECK(r.events[8].detail.find("null") != std::string::npos);
    }
    {
      rec::BpExecutionContext no_widgets;
      no_widgets.main_game_widget_count = 0;
      no_widgets.select_glass_guide_valid = true;
      const rec::BpExecutionResult r =
          rec::execute_bp_program(expectation.class_name, no_widgets);
      CHECK(!r.array_is_not_empty);
      CHECK(!r.array_get_out_of_bounds);
      CHECK(!r.select_glass_property_read);
      CHECK(!r.select_glass_property_valid);
      CHECK(!r.widget_action_invoked);
      CHECK(r.executed_pcs == glass_empty_path);
      REQUIRE(r.events.size() == glass_empty_path.size());
      CHECK(r.events[7].kind == rec::BpEventKind::ParentFinishExecute);
      CHECK_EQ(r.events[7].pc, int64_t(271));
      CHECK(r.events[8].kind == rec::BpEventKind::Jump);
      CHECK_EQ(r.events[8].pc, int64_t(281));
      CHECK(r.events[8].detail.find("Jump(306)") != std::string::npos);
    }
  }

  // Unused letterbox packages / unknown classes are not in the host table.
  const rec::BpExecutionContext default_context;
  for (const char* cls : {"BP_ChobiCommand_ShowLetterBox_C",
                          "BP_ChobiCommand_HideLetterBox_C",
                          "BP_ChobiCommand_Unlisted_C"}) {
    const rec::BpExecutionResult r =
        rec::execute_bp_program(cls, default_context);
    CHECK(!r.known_class);
    CHECK(!r.execute_return);
    CHECK(r.program == nullptr);
    CHECK(r.events.empty());
    CHECK(r.executed_pcs.empty());
    CHECK(r.latent_pcs.empty());
  }
}
