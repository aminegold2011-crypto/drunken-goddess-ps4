// Agent-5 helper tests for p17: recovered CBS control-flow command semantics.
//
// Covers the CBS_Command_If / switch_case_match / CBS_Command_Switch /
// CBS_Command_CallFunction handlers and the shared Comment/Label/Log no-op leaf
// (0x144480680) implemented in recovered_cbs_control.{hpp,cpp}. Replays every
// vector in tests/vectors/cbs_control_vectors.json, cross-checks the generated
// analysis artifact against the p09 recovered contract and the decoded
// 126-script corpus, and pins the native-code subtleties with direct assertions.
#include <cstdint>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

#include "dg/save/json.hpp"
#include "dg/story/recovered_cbs_control.hpp"
#include "test_framework.h"

#ifndef DG_EVENT_RUNTIME_SOURCE_DIR
#define DG_EVENT_RUNTIME_SOURCE_DIR "."
#endif

namespace {

using dg::save::Json;
using dg::save::parse_json;
using namespace dg::story::recovered;

bool load_json(const std::string& rel, Json& out) {
  const std::string path = std::string(DG_EVENT_RUNTIME_SOURCE_DIR) + "/" + rel;
  std::ifstream in(path, std::ios::binary);
  if (!in) return false;
  std::ostringstream ss;
  ss << in.rdbuf();
  auto parsed = parse_json(ss.str());
  if (!parsed.ok()) return false;
  out = parsed.take();
  return true;
}

std::string str_or(const Json& obj, const char* key, const char* fallback = "") {
  const Json* v = obj.find(key);
  return v != nullptr && v->is_string() ? v->as_string() : std::string(fallback);
}

bool bool_or(const Json& obj, const char* key, bool fallback = false) {
  const Json* v = obj.find(key);
  return v != nullptr && v->is_bool() ? v->as_bool() : fallback;
}

int64_t int_or(const Json& obj, const char* key, int64_t fallback = 0) {
  const Json* v = obj.find(key);
  return v != nullptr ? v->as_int(fallback) : fallback;
}

uint64_t hex_or(const Json& obj, const char* key) {
  const Json* v = obj.find(key);
  if (v == nullptr) return 0;
  if (v->is_string()) {
    const std::string s = v->as_string();
    if (s.empty()) return 0;
    return static_cast<uint64_t>(std::stoull(s, nullptr, 0));
  }
  return static_cast<uint64_t>(v->as_int());
}

std::uint64_t offset_or(const Json& obj, const char* key) {
  const Json* v = obj.find(key);
  if (v == nullptr) return 0;
  if (v->is_number()) return static_cast<uint64_t>(v->as_int());
  if (!v->is_string()) return 0;
  return static_cast<std::uint64_t>(std::stoull(v->as_string(), nullptr, 0));
}

std::string hex_encode(const std::vector<std::uint8_t>& bytes) {
  static const char* kHex = "0123456789abcdef";
  std::string out;
  out.reserve(bytes.size() * 2);
  for (std::uint8_t b : bytes) {
    out.push_back(kHex[(b >> 4) & 0xf]);
    out.push_back(kHex[b & 0xf]);
  }
  return out;
}

std::vector<std::uint8_t> hex_decode(const std::string& text) {
  std::vector<std::uint8_t> out;
  if (text.size() % 2 != 0) return out;
  out.reserve(text.size() / 2);
  for (std::size_t i = 0; i < text.size(); i += 2) {
    const std::string byte = text.substr(i, 2);
    out.push_back(static_cast<std::uint8_t>(std::stoul(byte, nullptr, 16)));
  }
  return out;
}

void add_err(std::string& err, const std::string& message) {
  if (!err.empty()) err += "; ";
  err += message;
}

bool expect_bool(const Json& exp, const char* key, bool actual, const std::string& id,
                 std::string& err) {
  const Json* v = exp.find(key);
  if (v == nullptr) {
    add_err(err, id + ": missing expected." + key);
    return false;
  }
  if (!v->is_bool() || v->as_bool() != actual) {
    add_err(err, id + ": expected." + key + "=" + (v->is_bool() && v->as_bool() ? "true" : "false") +
                     " actual=" + (actual ? "true" : "false"));
    return false;
  }
  return true;
}

bool expect_int(const Json& exp, const char* key, int64_t actual, const std::string& id,
                std::string& err) {
  const Json* v = exp.find(key);
  if (v == nullptr) {
    add_err(err, id + ": missing expected." + key);
    return false;
  }
  if (!v->is_integer() || v->as_int() != actual) {
    add_err(err, id + ": expected." + key + "=" + std::to_string(v->as_int()) +
                     " actual=" + std::to_string(actual));
    return false;
  }
  return true;
}

bool expect_hex(const Json& exp, const char* key, uint64_t actual, const std::string& id,
                std::string& err) {
  const Json* v = exp.find(key);
  if (v == nullptr) {
    add_err(err, id + ": missing expected." + key);
    return false;
  }
  if (hex_or(exp, key) != actual) {
    add_err(err, id + ": expected." + key + "=" + str_or(exp, key) + " actual=0x" +
                     std::to_string(actual));
    return false;
  }
  return true;
}

bool expect_str(const Json& exp, const char* key, const std::string& actual,
                const std::string& id, std::string& err) {
  const Json* v = exp.find(key);
  if (v == nullptr || !v->is_string()) {
    add_err(err, id + ": missing/non-string expected." + key);
    return false;
  }
  if (v->as_string() != actual) {
    add_err(err, id + ": expected." + key + "=\"" + v->as_string() + "\" actual=\"" + actual +
                     "\"");
    return false;
  }
  return true;
}

bool expect_strings(const Json& exp, const char* key,
                    const std::vector<std::string>& actual, const std::string& id,
                    std::string& err) {
  const Json* v = exp.find(key);
  if (v == nullptr || !v->is_array()) {
    add_err(err, id + ": missing/non-array expected." + key);
    return false;
  }
  std::vector<std::string> expected;
  for (const Json& item : v->as_array()) expected.push_back(item.as_string());
  if (expected != actual) {
    std::string msg = id + ": expected." + key + " mismatch [";
    for (std::size_t i = 0; i < expected.size(); ++i) {
      if (i != 0) msg += ",";
      msg += expected[i];
    }
    msg += "] vs [";
    for (std::size_t i = 0; i < actual.size(); ++i) {
      if (i != 0) msg += ",";
      msg += actual[i];
    }
    msg += "]";
    add_err(err, msg);
    return false;
  }
  return true;
}

bool expect_int_array(const Json& exp, const char* key, const std::vector<int>& actual,
                      const std::string& id, std::string& err) {
  const Json* v = exp.find(key);
  if (v == nullptr || !v->is_array()) {
    add_err(err, id + ": missing/non-array expected." + key);
    return false;
  }
  std::vector<int> expected;
  for (const Json& item : v->as_array()) expected.push_back(static_cast<int>(item.as_int()));
  if (expected != actual) {
    add_err(err, id + ": expected." + key + " mismatch");
    return false;
  }
  return true;
}

void check_no_error(dg::test::CheckContext& ctx, const char* file, int line,
                    const std::string& id, const std::string& err) {
  if (!err.empty()) ctx.fail(file, line, id + ": " + err);
}

#define CHECK_VEC(id, err) check_no_error(dg_ctx, __FILE__, __LINE__, (id), (err))

// ---------------------------------------------------------------------------
// Vector parsing
// ---------------------------------------------------------------------------
struct VectorCondition {
  bool null_pointer = false;
  bool value = true;
  bool has_set_generation = false;
  std::int32_t set_generation = 0;
  bool has_generation_delta = false;
  std::int32_t generation_delta = 0;
  bool has_set_state = false;
  std::uint8_t set_state = 0;

  void apply(VmHandlerContext& ctx) const {
    if (has_set_generation) {
      ctx.generation = set_generation;
    } else if (has_generation_delta) {
      ctx.generation += generation_delta;
    }
    if (has_set_state) ctx.state = static_cast<VmStateByte>(set_state);
  }
};

std::vector<VectorCondition> parse_conditions(const Json* arr) {
  std::vector<VectorCondition> out;
  if (arr == nullptr || !arr->is_array()) return out;
  for (const Json& item : arr->as_array()) {
    VectorCondition c;
    c.null_pointer = bool_or(item, "null_pointer", false);
    c.value = bool_or(item, "value", true);
    const Json* m = item.find("mutate");
    if (m != nullptr && m->is_object()) {
      if (const Json* v = m->find("set_generation"); v != nullptr && v->is_number()) {
        c.has_set_generation = true;
        c.set_generation = static_cast<std::int32_t>(v->as_int());
      }
      if (const Json* v = m->find("generation_delta"); v != nullptr && v->is_number()) {
        c.has_generation_delta = true;
        c.generation_delta = static_cast<std::int32_t>(v->as_int());
      }
      if (const Json* v = m->find("set_state"); v != nullptr && v->is_number()) {
        c.has_set_state = true;
        c.set_state = static_cast<std::uint8_t>(v->as_int());
      }
    }
    out.push_back(c);
  }
  return out;
}

void parse_context(const Json& vec, VmHandlerContext& ctx) {
  const Json* c = vec.find("context");
  if (c == nullptr || !c->is_object()) return;
  ctx.state = static_cast<VmStateByte>(int_or(*c, "state", 1));
  ctx.generation = static_cast<std::int32_t>(int_or(*c, "generation", 0));
  ctx.context_present = bool_or(*c, "context_present", true);
}

ConditionProbeFn make_probe(const std::vector<VectorCondition>& conditions) {
  return [&conditions](std::size_t index, VmHandlerContext& ctx) -> ConditionProbe {
    if (index >= conditions.size()) return ConditionProbe{false, false};
    const VectorCondition& c = conditions[index];
    c.apply(ctx);
    return ConditionProbe{c.value, c.null_pointer};
  };
}

// ---------------------------------------------------------------------------
// Replay: CBS_Command_If
// ---------------------------------------------------------------------------
bool replay_if(const Json& vec, IfResult* out, std::string& err) {
  const std::string id = str_or(vec, "id");
  VmHandlerContext ctx;
  parse_context(vec, ctx);
  const std::vector<VectorCondition> parsed = parse_conditions(vec.find("conditions"));
  IfCommandView cmd;
  cmd.then_command_count = static_cast<int>(int_or(vec, "then_command_count"));
  cmd.else_command_count = static_cast<int>(int_or(vec, "else_command_count"));
  cmd.has_else_property = bool_or(vec, "has_else_property", true);
  cmd.conditions.reserve(parsed.size());
  for (const VectorCondition& c : parsed) {
    cmd.conditions.push_back(ConditionSlot{c.null_pointer, c.value});
  }
  const IfResult res = cbs_command_if_execute(cmd, ctx, make_probe(parsed));
  if (out != nullptr) *out = res;
  const Json* exp = vec.find("expected");
  if (exp == nullptr || !exp->is_object()) {
    add_err(err, id + ": missing expected object");
    return false;
  }
  bool ok = true;
  ok &= expect_int(*exp, "execute_return", res.execute_return, id, err);
  ok &= expect_bool(*exp, "frame_pushed", res.frame_pushed, id, err);
  ok &= expect_str(*exp, "branch", if_branch_name(res.branch), id, err);
  ok &= expect_str(*exp, "pushed_fname", res.pushed_fname, id, err);
  ok &= expect_hex(*exp, "pushed_fname_va", res.pushed_fname_va, id, err);
  ok &= expect_bool(*exp, "aborted", res.aborted, id, err);
  ok &= expect_bool(*exp, "context_missing", res.context_missing, id, err);
  ok &= expect_int(*exp, "conditions_processed",
                   static_cast<int64_t>(res.conditions_processed), id, err);
  ok &= expect_int(*exp, "condition_evaluations",
                   static_cast<int64_t>(res.condition_evaluations), id, err);
  return ok;
}

// ---------------------------------------------------------------------------
// Replay: switch_case_match
// ---------------------------------------------------------------------------
bool replay_switch_match(const Json& vec, SwitchCaseMatchResult* out, std::string& err) {
  const std::string id = str_or(vec, "id");
  VmHandlerContext ctx;
  parse_context(vec, ctx);
  const std::vector<VectorCondition> parsed = parse_conditions(vec.find("conditions"));
  std::vector<ConditionSlot> slots;
  slots.reserve(parsed.size());
  for (const VectorCondition& c : parsed) slots.push_back(ConditionSlot{c.null_pointer, c.value});
  const SwitchCaseMatchResult res =
      cbs_switch_case_match(slots, ctx, make_probe(parsed));
  if (out != nullptr) *out = res;
  const Json* exp = vec.find("expected");
  if (exp == nullptr || !exp->is_object()) {
    add_err(err, id + ": missing expected object");
    return false;
  }
  bool ok = true;
  ok &= expect_int(*exp, "return_value", res.return_value, id, err);
  ok &= expect_bool(*exp, "out_flag", res.out_flag, id, err);
  ok &= expect_bool(*exp, "matched", res.matched, id, err);
  ok &= expect_bool(*exp, "aborted", res.aborted, id, err);
  ok &= expect_int(*exp, "conditions_processed",
                   static_cast<int64_t>(res.conditions_processed), id, err);
  ok &= expect_int(*exp, "condition_evaluations",
                   static_cast<int64_t>(res.condition_evaluations), id, err);
  return ok;
}

// ---------------------------------------------------------------------------
// Replay: CBS_Command_Switch
// ---------------------------------------------------------------------------
struct ParsedSwitchCase {
  std::vector<VectorCondition> conditions;
};

bool replay_switch(const Json& vec, SwitchResult* out, std::string& err) {
  const std::string id = str_or(vec, "id");
  VmHandlerContext ctx;
  parse_context(vec, ctx);
  SwitchCommandView cmd;
  std::vector<ParsedSwitchCase> parsed_cases;
  if (const Json* cases = vec.find("cases"); cases != nullptr && cases->is_array()) {
    for (const Json& c : cases->as_array()) {
      SwitchCaseView view;
      view.case_id = static_cast<int>(int_or(c, "case_id", -1));
      view.name = str_or(c, "name");
      view.null_pointer = bool_or(c, "null_pointer", false);
      ParsedSwitchCase parsed;
      parsed.conditions = parse_conditions(c.find("conditions"));
      for (const VectorCondition& vc : parsed.conditions) {
        view.conditions.push_back(ConditionSlot{vc.null_pointer, vc.value});
      }
      if (const Json* cmds = c.find("commands"); cmds != nullptr && cmds->is_array()) {
        for (const Json& cmd : cmds->as_array()) view.commands.push_back(cmd.as_string());
      }
      cmd.cases.push_back(view);
      parsed_cases.push_back(parsed);
    }
  }
  SwitchConditionProbeFn probe = [&parsed_cases](std::size_t case_index,
                                                std::size_t condition_index,
                                                VmHandlerContext& c) -> ConditionProbe {
    if (case_index >= parsed_cases.size()) return ConditionProbe{false, false};
    const auto& conditions = parsed_cases[case_index].conditions;
    if (condition_index >= conditions.size()) return ConditionProbe{false, false};
    const VectorCondition& vc = conditions[condition_index];
    vc.apply(c);
    return ConditionProbe{vc.value, vc.null_pointer};
  };
  const SwitchResult res = cbs_command_switch_execute(cmd, ctx, probe);
  if (out != nullptr) *out = res;
  const Json* exp = vec.find("expected");
  if (exp == nullptr || !exp->is_object()) {
    add_err(err, id + ": missing expected object");
    return false;
  }
  bool ok = true;
  ok &= expect_int(*exp, "execute_return", res.execute_return, id, err);
  ok &= expect_bool(*exp, "frame_pushed", res.frame_pushed, id, err);
  ok &= expect_bool(*exp, "aborted", res.aborted, id, err);
  ok &= expect_bool(*exp, "context_missing", res.context_missing, id, err);
  ok &= expect_int(*exp, "selected_case_index", res.selected_case_index, id, err);
  ok &= expect_int(*exp, "selected_case_id", res.selected_case_id, id, err);
  ok &= expect_int_array(*exp, "selected_case_array", res.selected_case_array, id, err);
  ok &= expect_strings(*exp, "selected_case_commands", res.selected_case_commands, id, err);
  ok &= expect_str(*exp, "pushed_fname", res.pushed_fname, id, err);
  ok &= expect_hex(*exp, "pushed_fname_va", res.pushed_fname_va, id, err);
  ok &= expect_int(*exp, "cases_examined", static_cast<int64_t>(res.cases_examined), id, err);
  ok &= expect_int(*exp, "conditions_processed",
                   static_cast<int64_t>(res.conditions_processed), id, err);
  ok &= expect_int(*exp, "condition_evaluations",
                   static_cast<int64_t>(res.condition_evaluations), id, err);
  return ok;
}

// ---------------------------------------------------------------------------
// Replay: CBS_Command_CallFunction
// ---------------------------------------------------------------------------
bool replay_callfunction(const Json& vec, CallFunctionResult* out, std::string& err) {
  const std::string id = str_or(vec, "id");
  CallFunctionCommandView cmd;
  if (const Json* c = vec.find("command"); c != nullptr && c->is_object()) {
    cmd.function_name_nonzero = bool_or(*c, "function_name_nonzero", true);
    cmd.function_name = str_or(*c, "function_name");
    if (const Json* args = c->find("args"); args != nullptr && args->is_array()) {
      for (const Json& a : args->as_array()) {
        CallArgument arg;
        arg.text = str_or(a, "text");
        if (!parse_call_argument_kind(str_or(a, "kind", "Bool"), arg.kind)) {
          add_err(err, id + ": unknown arg kind " + str_or(a, "kind"));
          return false;
        }
        cmd.args.push_back(arg);
      }
    }
  }
  CallFunctionEnvironment env;
  if (const Json* e = vec.find("env"); e != nullptr && e->is_object()) {
    env.active_context_resolved = bool_or(*e, "active_context_resolved", false);
    env.target_object_resolved = bool_or(*e, "target_object_resolved", false);
    env.function_found = bool_or(*e, "function_found", false);
    if (const Json* fn = e->find("function"); fn != nullptr && fn->is_object()) {
      env.function.name = str_or(*fn, "name");
      env.function.parms_size = static_cast<std::uint16_t>(int_or(*fn, "parms_size"));
      if (const Json* params = fn->find("params"); params != nullptr && params->is_array()) {
        for (const Json& p : params->as_array()) {
          CallParamSpec spec;
          spec.name = str_or(p, "name");
          spec.present = bool_or(p, "present", true);
          spec.offset = static_cast<std::uint32_t>(int_or(p, "offset"));
          spec.property_flags = hex_or(p, "property_flags");
          spec.class_cast_flags = hex_or(p, "class_cast_flags");
          spec.owner_tag_matches = bool_or(p, "owner_tag_matches", true);
          CallParamType type = CallParamType::Other;
          if (!parse_call_param_type(str_or(p, "type", "Other"), type)) {
            add_err(err, id + ": unknown param type " + str_or(p, "type"));
            return false;
          }
          spec.type = type;
          if (const Json* db = p.find("default_bytes");
              db != nullptr && db->is_string()) {
            spec.default_bytes = hex_decode(db->as_string());
          }
          env.function.params.push_back(spec);
        }
      }
    }
    const std::string mode = str_or(*e, "converter_mode", "default");
    if (mode == "custom_accept") {
      env.convert_argument = [](const CallArgument&, const CallParamSpec&,
                                std::vector<std::uint8_t>& buffer,
                                std::size_t offset) -> bool {
        if (offset >= buffer.size()) return false;
        buffer[offset] = 0xAB;
        return true;
      };
    } else if (mode == "custom_reject_second") {
      env.convert_argument = [count = 0](const CallArgument&, const CallParamSpec&,
                                         std::vector<std::uint8_t>&,
                                         std::size_t) mutable -> bool {
        const bool ok = (count == 0);
        ++count;
        return ok;
      };
    }
  }
  const CallFunctionResult res = cbs_command_call_function_execute(cmd, env);
  if (out != nullptr) *out = res;
  const Json* exp = vec.find("expected");
  if (exp == nullptr || !exp->is_object()) {
    add_err(err, id + ": missing expected object");
    return false;
  }
  bool ok = true;
  ok &= expect_int(*exp, "execute_return", res.execute_return, id, err);
  ok &= expect_bool(*exp, "function_name_nonzero", res.function_name_nonzero, id, err);
  ok &= expect_bool(*exp, "active_context_resolved", res.active_context_resolved, id, err);
  ok &= expect_bool(*exp, "target_object_resolved", res.target_object_resolved, id, err);
  ok &= expect_bool(*exp, "function_found", res.function_found, id, err);
  ok &= expect_int(*exp, "collected_param_count", res.collected_param_count, id, err);
  ok &= expect_int(*exp, "arg_count", res.arg_count, id, err);
  ok &= expect_bool(*exp, "param_count_match", res.param_count_match, id, err);
  ok &= expect_bool(*exp, "metadata_valid", res.metadata_valid, id, err);
  ok &= expect_int(*exp, "invalid_param_index", res.invalid_param_index, id, err);
  ok &= expect_bool(*exp, "buffer_allocated", res.buffer_allocated, id, err);
  ok &= expect_int(*exp, "parms_size", static_cast<int64_t>(res.parms_size), id, err);
  ok &= expect_bool(*exp, "defaults_initialized", res.defaults_initialized, id, err);
  ok &= expect_bool(*exp, "argument_conversion_ok", res.argument_conversion_ok, id, err);
  ok &= expect_int(*exp, "failed_argument_index", res.failed_argument_index, id, err);
  ok &= expect_bool(*exp, "process_event_invoked", res.process_event_invoked, id, err);
  ok &= expect_bool(*exp, "process_event_received_buffer",
                    res.process_event_received_buffer, id, err);
  ok &= expect_int(*exp, "post_call_destroy_calls", res.post_call_destroy_calls, id, err);
  ok &= expect_strings(*exp, "post_call_destroyed_params",
                       res.post_call_destroyed_params, id, err);
  ok &= expect_str(*exp, "function_name", res.function_name, id, err);
  ok &= expect_strings(*exp, "trace", res.trace, id, err);
  if (const Json* hex = exp->find("parameter_buffer_hex");
      hex != nullptr && hex->is_string()) {
    ok &= expect_str(*exp, "parameter_buffer_hex", hex_encode(res.parameter_buffer), id, err);
  }
  if (res.post_call_destroyed_params.size() !=
      static_cast<std::size_t>(res.post_call_destroy_calls)) {
    add_err(err, id + ": post_call_destroy_calls/trace size mismatch");
    ok = false;
  }
  return ok;
}

void replay_if_group(const Json& vectors, dg::test::CheckContext& ctx, const char* file,
                     int line, const char* key, const char* label, std::size_t* count_out) {
  const Json* arr = vectors.find(key);
  if (arr == nullptr || !arr->is_array()) {
    ctx.fail(file, line, std::string("missing vector array ") + key);
    return;
  }
  for (const Json& vec : arr->as_array()) {
    std::string err;
    const std::string id = str_or(vec, "id");
    replay_if(vec, nullptr, err);
    if (!err.empty()) ctx.fail(file, line, std::string(label) + " " + id + ": " + err);
    if (count_out != nullptr) ++(*count_out);
  }
}

void replay_switch_match_group(const Json& arr, dg::test::CheckContext& ctx, const char* file,
                               int line, std::size_t* count_out) {
  if (!arr.is_array()) {
    ctx.fail(file, line, "switch_match array missing");
    return;
  }
  for (const Json& vec : arr.as_array()) {
    std::string err;
    const std::string id = str_or(vec, "id");
    replay_switch_match(vec, nullptr, err);
    if (!err.empty()) ctx.fail(file, line, id + ": " + err);
    if (count_out != nullptr) ++(*count_out);
  }
}

void replay_switch_group(const Json& arr, dg::test::CheckContext& ctx, const char* file,
                         int line, const char* label, std::size_t* count_out) {
  if (!arr.is_array()) {
    ctx.fail(file, line, std::string(label) + ": switch vector array missing");
    return;
  }
  for (const Json& vec : arr.as_array()) {
    std::string err;
    const std::string id = str_or(vec, "id");
    replay_switch(vec, nullptr, err);
    if (!err.empty()) ctx.fail(file, line, std::string(label) + " " + id + ": " + err);
    if (count_out != nullptr) ++(*count_out);
  }
}

void replay_callfunction_group(const Json& arr, dg::test::CheckContext& ctx, const char* file,
                               int line, const char* label, std::size_t* count_out) {
  if (!arr.is_array()) {
    ctx.fail(file, line, std::string(label) + ": callfunction vector array missing");
    return;
  }
  for (const Json& vec : arr.as_array()) {
    std::string err;
    const std::string id = str_or(vec, "id");
    replay_callfunction(vec, nullptr, err);
    if (!err.empty()) ctx.fail(file, line, std::string(label) + " " + id + ": " + err);
    if (count_out != nullptr) ++(*count_out);
  }
}

void replay_noop_group(const Json& arr, dg::test::CheckContext& ctx, const char* file,
                       int line, std::size_t* count_out) {
  if (!arr.is_array()) {
    ctx.fail(file, line, "noop vector array missing");
    return;
  }
  for (const Json& vec : arr.as_array()) {
    const std::string id = str_or(vec, "id");
    const bool is_noop = bool_or(vec, "is_noop", false);
    const std::string cls = str_or(vec, "class_name");
    if (cbs_is_noop_command_class(cls) != is_noop) {
      ctx.fail(file, line, id + ": is_noop mismatch for " + cls);
    }
    if (const Json* er = vec.find("execute_return"); er != nullptr && er->is_integer()) {
      if (static_cast<int64_t>(cbs_noop_execute()) != er->as_int()) {
        ctx.fail(file, line, id + ": noop execute_return mismatch");
      }
    }
    if (count_out != nullptr) ++(*count_out);
  }
}

// ---------------------------------------------------------------------------
// Metadata / contract / corpus cross-checks
// ---------------------------------------------------------------------------
TEST_CASE("event_cbs_recovered_metadata_matches_contract") {
  Json meta;
  Json p09;
  Json vectors;
  REQUIRE(load_json("analysis/gameplay/cbs_control_recovered.json", meta));
  REQUIRE(load_json("analysis/gameplay/eventscript_vm_recovered.json", p09));
  REQUIRE(load_json("tests/vectors/cbs_control_vectors.json", vectors));
  CHECK_EQ(str_or(meta, "schema"), std::string("dgps4.cbs_control_recovered/1"));
  CHECK_EQ(str_or(meta, "task"), std::string("p17"));
  CHECK_EQ(int_or(meta, "helper_agent"), 5);

  // Header constants pinned against the native functions.
  CHECK_EQ(kCbsConditionWrapVa, 0x144486ff0u);
  CHECK_EQ(kCbsContextHelperVa, 0x144486a90u);
  CHECK_EQ(kCbsFramePushVa, 0x144486e60u);
  CHECK_EQ(kCbsFNameResolveVa, 0x141303e40u);
  CHECK_EQ(kCbsIfExecuteVa, 0x14448e340u);
  CHECK_EQ(kCbsIfExecuteSize, std::size_t{236});
  CHECK_EQ(kCbsIfCtorVa, 0x14448e230u);
  CHECK_EQ(kCbsIfVtableVa, 0x1475634f0u);
  CHECK_EQ(kSwitchCaseMatchVa, 0x14448e290u);
  CHECK_EQ(kSwitchCaseMatchSize, std::size_t{163});
  CHECK_EQ(kCbsSwitchExecuteVa, 0x14448f070u);
  CHECK_EQ(kCbsSwitchExecuteSize, std::size_t{311});
  CHECK_EQ(kCbsSwitchCtorVa, 0x14448efe0u);
  CHECK_EQ(kCbsSwitchVtableVa, 0x147564718u);
  CHECK_EQ(kCbsCallFunctionExecuteVa, 0x14448da90u);
  CHECK_EQ(kCbsCallFunctionExecuteSize, std::size_t{1245});
  CHECK_EQ(kCbsCallFunctionCtorVa, 0x14448d3a0u);
  CHECK_EQ(kCbsCallFunctionVtableVa, 0x1475628b8u);
  CHECK_EQ(kCbsCallArgumentConvertVa, 0x14448d3f0u);
  CHECK_EQ(kCbsNoopExecuteVa, 0x144480680u);
  CHECK_EQ(kCbsNoopExecuteSize, std::size_t{3});
  CHECK_EQ(static_cast<int>(kCbsNoopExecuteReturn), 0);
  CHECK_EQ(kThenCommandsFNameVa, 0x14755c360u);
  CHECK_EQ(kElseCommandsFNameVa, 0x14755c370u);
  CHECK_EQ(kSelectedCaseFNameVa, 0x147560508u);
  CHECK_EQ(std::string(kThenCommandsFName), std::string("ThenCommands"));
  CHECK_EQ(std::string(kElseCommandsFName), std::string("ElseCommands"));
  CHECK_EQ(std::string(kSelectedCaseFName), std::string("SelectedCase"));
  CHECK_EQ(kCbsCallArgumentSize, std::size_t{0x18});
  CHECK_EQ(kCbsContextWeakPtrOffset, std::size_t{0x30});
  CHECK_EQ(kCbsSwitchSelectedCaseOffset, std::size_t{0x90});
  CHECK_EQ(kCbsSwitchSelectedCaseNumOffset, std::size_t{0x98});
  CHECK_EQ(kCbsSwitchSelectedCaseMaxOffset, std::size_t{0x9c});

  // Exe verification evidence recorded by the generator.
  const Json* exe = meta.find("exe_verification");
  REQUIRE(exe != nullptr && exe->is_object());
  CHECK_EQ(bool_or(*exe, "exe_verified"), true);
  const Json* failures = exe->find("failures");
  CHECK(failures != nullptr && failures->is_array() && failures->as_array().empty());
  const Json* checks = exe->find("checks");
  REQUIRE(checks != nullptr && checks->is_array());
  CHECK_EQ(int_or(*exe, "check_count"), static_cast<int64_t>(checks->as_array().size()));
  CHECK(checks->as_array().size() >= 30);
  for (const Json& c : checks->as_array()) CHECK_EQ(bool_or(c, "ok", false), true);
  CHECK_EQ(str_or(*exe, "exe_sha256").size(), std::size_t{64});
  CHECK_EQ(int_or(*exe, "exe_size"), 151393064);

  // Recovered constants recorded in the analysis artifact.
  const Json* rc = meta.find("recovered_constants");
  REQUIRE(rc != nullptr && rc->is_object());
  CHECK_EQ(hex_or(*rc, "cbs_condition_wrap_va"), static_cast<uint64_t>(kCbsConditionWrapVa));
  CHECK_EQ(hex_or(*rc, "cbs_context_helper_va"), static_cast<uint64_t>(kCbsContextHelperVa));
  CHECK_EQ(hex_or(*rc, "cbs_frame_push_va"), static_cast<uint64_t>(kCbsFramePushVa));
  CHECK_EQ(hex_or(*rc, "cbs_context_resolve_weakptr_va"),
           static_cast<uint64_t>(kCbsContextResolveWeakPtrVa));
  CHECK_EQ(hex_or(*rc, "cbs_fname_resolve_va"), static_cast<uint64_t>(kCbsFNameResolveVa));
  CHECK_EQ(hex_or(*rc, "cbs_find_function_va"), static_cast<uint64_t>(kCbsFindFunctionVa));
  CHECK_EQ(hex_or(*rc, "cbs_process_event_slot_offset"),
           static_cast<uint64_t>(kCbsProcessEventSlotOffset));
  CHECK_EQ(hex_or(*rc, "if_execute_va"), static_cast<uint64_t>(kCbsIfExecuteVa));
  CHECK_EQ(int_or(*rc, "if_execute_size"), 236);
  CHECK_EQ(hex_or(*rc, "if_ctor_va"), static_cast<uint64_t>(kCbsIfCtorVa));
  CHECK_EQ(hex_or(*rc, "if_vtable_va"), static_cast<uint64_t>(kCbsIfVtableVa));
  CHECK_EQ(hex_or(*rc, "switch_case_match_va"), static_cast<uint64_t>(kSwitchCaseMatchVa));
  CHECK_EQ(int_or(*rc, "switch_case_match_size"), 163);
  CHECK_EQ(hex_or(*rc, "switch_execute_va"), static_cast<uint64_t>(kCbsSwitchExecuteVa));
  CHECK_EQ(int_or(*rc, "switch_execute_size"), 311);
  CHECK_EQ(hex_or(*rc, "switch_ctor_va"), static_cast<uint64_t>(kCbsSwitchCtorVa));
  CHECK_EQ(hex_or(*rc, "switch_vtable_va"), static_cast<uint64_t>(kCbsSwitchVtableVa));
  CHECK_EQ(hex_or(*rc, "callfunction_execute_va"),
           static_cast<uint64_t>(kCbsCallFunctionExecuteVa));
  CHECK_EQ(int_or(*rc, "callfunction_execute_size"), 1245);
  CHECK_EQ(hex_or(*rc, "callfunction_ctor_va"),
           static_cast<uint64_t>(kCbsCallFunctionCtorVa));
  CHECK_EQ(hex_or(*rc, "callfunction_vtable_va"),
           static_cast<uint64_t>(kCbsCallFunctionVtableVa));
  CHECK_EQ(hex_or(*rc, "callfunction_convert_va"),
           static_cast<uint64_t>(kCbsCallArgumentConvertVa));
  CHECK_EQ(int_or(*rc, "callfunction_convert_size"), 646);
  CHECK_EQ(hex_or(*rc, "noop_execute_va"), static_cast<uint64_t>(kCbsNoopExecuteVa));
  CHECK_EQ(int_or(*rc, "noop_execute_size"), 3);
  CHECK_EQ(str_or(*rc, "noop_execute_bytes"), std::string("32c0c3"));
  CHECK_EQ(int_or(*rc, "noop_execute_return"), 0);
  CHECK_EQ(hex_or(*rc, "then_commands_fname_va"),
           static_cast<uint64_t>(kThenCommandsFNameVa));
  CHECK_EQ(str_or(*rc, "then_commands_fname"), std::string(kThenCommandsFName));
  CHECK_EQ(hex_or(*rc, "else_commands_fname_va"),
           static_cast<uint64_t>(kElseCommandsFNameVa));
  CHECK_EQ(str_or(*rc, "else_commands_fname"), std::string(kElseCommandsFName));
  CHECK_EQ(hex_or(*rc, "selected_case_fname_va"),
           static_cast<uint64_t>(kSelectedCaseFNameVa));
  CHECK_EQ(str_or(*rc, "selected_case_fname"), std::string(kSelectedCaseFName));
  CHECK_EQ(offset_or(*rc, "context_weakptr_offset"), kCbsContextWeakPtrOffset);
  CHECK_EQ(offset_or(*rc, "if_conditions_offset"), kCbsIfConditionsOffset);
  CHECK_EQ(offset_or(*rc, "if_conditions_num_offset"), kCbsIfConditionsNumOffset);
  CHECK_EQ(offset_or(*rc, "if_then_commands_offset"), kCbsIfThenCommandsOffset);
  CHECK_EQ(offset_or(*rc, "if_else_commands_offset"), kCbsIfElseCommandsOffset);
  CHECK_EQ(offset_or(*rc, "switch_cases_offset"), kCbsSwitchCasesOffset);
  CHECK_EQ(offset_or(*rc, "switch_cases_num_offset"), kCbsSwitchCasesNumOffset);
  CHECK_EQ(offset_or(*rc, "switch_selected_case_offset"), kCbsSwitchSelectedCaseOffset);
  CHECK_EQ(offset_or(*rc, "switch_selected_case_num_offset"),
           kCbsSwitchSelectedCaseNumOffset);
  CHECK_EQ(offset_or(*rc, "switch_selected_case_max_offset"),
           kCbsSwitchSelectedCaseMaxOffset);
  CHECK_EQ(offset_or(*rc, "case_conditions_offset"), kCbsCaseConditionsOffset);
  CHECK_EQ(offset_or(*rc, "callfunction_name_offset"), kCbsCallFunctionNameOffset);
  CHECK_EQ(offset_or(*rc, "callfunction_args_offset"), kCbsCallFunctionArgsOffset);
  CHECK_EQ(offset_or(*rc, "callfunction_args_num_offset"),
           kCbsCallFunctionArgsNumOffset);
  CHECK_EQ(offset_or(*rc, "callfunction_args_max_offset"),
           kCbsCallFunctionArgsMaxOffset);
  CHECK_EQ(offset_or(*rc, "callargument_size"), kCbsCallArgumentSize);
  CHECK_EQ(offset_or(*rc, "callargument_kind_offset"), kCbsCallArgumentKindOffset);
  CHECK_EQ(offset_or(*rc, "callargument_text_offset"), kCbsCallArgumentTextOffset);
  CHECK_EQ(offset_or(*rc, "callargument_text_num_offset"),
           kCbsCallArgumentTextNumOffset);
  CHECK_EQ(offset_or(*rc, "function_parms_size_offset"), kCbsFunctionParmsSizeOffset);
  CHECK_EQ(offset_or(*rc, "property_flags_offset"), kCbsPropertyFlagsOffset);
  CHECK_EQ(offset_or(*rc, "property_offset_offset"), kCbsPropertyOffsetInternalOffset);
  CHECK_EQ(offset_or(*rc, "property_owner_tag_offset"), kCbsPropertyOwnerTagOffset);
  const Json* pc = rc->find("property_collection");
  REQUIRE(pc != nullptr && pc->is_object());
  CHECK_EQ(bool_or(*pc, "bit7_required"), true);
  CHECK_EQ(bool_or(*pc, "bit10_must_be_clear"), true);
  CHECK_EQ(bool_or(*pc, "bit8_or_bit27_required"), true);
  const Json* mv = rc->find("metadata_validation");
  REQUIRE(mv != nullptr && mv->is_object());
  CHECK_EQ(int_or(*mv, "required_bit"), 20);
  CHECK_EQ(hex_or(*mv, "owner_tag_compare_va"), 0x144385080ULL);
  const Json* kinds = rc->find("call_argument_kinds");
  REQUIRE(kinds != nullptr && kinds->is_array());
  CHECK_EQ(kinds->as_array().size(), std::size_t{5});
  const char* kind_names[5] = {"Bool", "Number", "String", "Identifier", "ECBS_MAX"};
  for (std::size_t i = 0; i < 5; ++i) {
    CHECK_EQ(int_or(kinds->as_array()[i], "value"), static_cast<int64_t>(i));
    CHECK_EQ(str_or(kinds->as_array()[i], "name"), std::string(kind_names[i]));
  }

  // Handlers match the p09 recovered contract and carry our verified constants.
  const Json* commands = p09.find("commands");
  REQUIRE(commands != nullptr && commands->is_object());
  const Json* handlers = meta.find("handlers");
  REQUIRE(handlers != nullptr && handlers->is_array());
  CHECK_EQ(handlers->as_array().size(), std::size_t{7});
  int if_h = 0, switch_h = 0, cf_h = 0, noop_h = 0;
  for (const Json& h : handlers->as_array()) {
    const std::string cls = str_or(h, "class_name");
    const Json* cmd = commands->find(cls);
    REQUIRE(cmd != nullptr);
    const Json* ph = cmd->find("handler");
    REQUIRE(ph != nullptr);
    CHECK_EQ(str_or(h, "execute_va"), str_or(*ph, "execute_va"));
    CHECK_EQ(int_or(h, "execute_size"), int_or(*ph, "execute_size"));
    CHECK_EQ(str_or(h, "ctor_va"), str_or(*ph, "ctor_va"));
    CHECK_EQ(str_or(h, "vtable_va"), str_or(*ph, "vtable"));
    CHECK_EQ(str_or(h, "slot84_va"), str_or(*ph, "slot84_va"));
    CHECK_EQ(str_or(h, "slot84_offset"), str_or(*ph, "slot84_offset"));
    CHECK_EQ(int_or(h, "decoded_exports"), int_or(*cmd, "decoded_exports"));
    if (cls == "CBS_Command_If") {
      ++if_h;
      CHECK_EQ(hex_or(h, "execute_va"), static_cast<uint64_t>(kCbsIfExecuteVa));
      CHECK_EQ(hex_or(h, "execute_size"), static_cast<uint64_t>(kCbsIfExecuteSize));
      CHECK_EQ(hex_or(h, "ctor_va"), static_cast<uint64_t>(kCbsIfCtorVa));
      CHECK_EQ(hex_or(h, "vtable_va"), static_cast<uint64_t>(kCbsIfVtableVa));
    } else if (cls == "CBS_Command_Switch") {
      ++switch_h;
      CHECK_EQ(hex_or(h, "execute_va"), static_cast<uint64_t>(kCbsSwitchExecuteVa));
      CHECK_EQ(hex_or(h, "execute_size"), static_cast<uint64_t>(kCbsSwitchExecuteSize));
      CHECK_EQ(hex_or(h, "ctor_va"), static_cast<uint64_t>(kCbsSwitchCtorVa));
      CHECK_EQ(hex_or(h, "vtable_va"), static_cast<uint64_t>(kCbsSwitchVtableVa));
    } else if (cls == "CBS_Command_CallFunction") {
      ++cf_h;
      CHECK_EQ(hex_or(h, "execute_va"), static_cast<uint64_t>(kCbsCallFunctionExecuteVa));
      CHECK_EQ(hex_or(h, "execute_size"),
               static_cast<uint64_t>(kCbsCallFunctionExecuteSize));
      CHECK_EQ(hex_or(h, "ctor_va"), static_cast<uint64_t>(kCbsCallFunctionCtorVa));
      CHECK_EQ(hex_or(h, "vtable_va"), static_cast<uint64_t>(kCbsCallFunctionVtableVa));
    } else if (cls == "CBS_Command_Comment" || cls == "CBS_Command_Label" ||
               cls == "CBS_Command_Log") {
      ++noop_h;
      CHECK_EQ(hex_or(h, "execute_va"), static_cast<uint64_t>(kCbsNoopExecuteVa));
      CHECK_EQ(hex_or(h, "execute_size"), static_cast<uint64_t>(kCbsNoopExecuteSize));
    } else if (cls == "CBS_Command_Case") {
      CHECK_EQ(hex_or(h, "execute_va"), static_cast<uint64_t>(0x14448e150u));
      CHECK_EQ(hex_or(h, "execute_size"), static_cast<uint64_t>(56));
    } else {
      dg_ctx.fail(__FILE__, __LINE__, "unexpected handler " + cls);
    }
  }
  CHECK_EQ(if_h, 1);
  CHECK_EQ(switch_h, 1);
  CHECK_EQ(cf_h, 1);
  CHECK_EQ(noop_h, 3);

  // Corpus usage extracted from the decoded 126 scripts.
  const Json* corpus = meta.find("corpus_usage");
  REQUIRE(corpus != nullptr && corpus->is_object());
  CHECK_EQ(int_or(*corpus, "total_assets"), 126);
  CHECK_EQ(int_or(*corpus, "total_exports"), 6547);
  const Json* counts = corpus->find("counts");
  REQUIRE(counts != nullptr && counts->is_object());
  CHECK_EQ(int_or(*counts, "CBS_Command_If"), 71);
  CHECK_EQ(int_or(*counts, "CBS_Command_Switch"), 57);
  CHECK_EQ(int_or(*counts, "CBS_Command_CallFunction"), 13);
  CHECK_EQ(int_or(*counts, "CBS_Command_Case"), 262);
  CHECK_EQ(int_or(*counts, "CBS_Command_Comment"), 1547);
  CHECK_EQ(int_or(*counts, "CBS_Command_Label"), 27);
  CHECK_EQ(int_or(*counts, "CBS_Command_Log"), 2);

  const Json* c_if = corpus->find("if");
  REQUIRE(c_if != nullptr && c_if->is_object());
  CHECK_EQ(int_or(*c_if, "exports"), 71);
  CHECK_EQ(bool_or(*c_if, "then_commands_never_empty"), true);
  CHECK_EQ(bool_or(*c_if, "explicit_else_never_empty"), true);
  CHECK_EQ(int_or(*c_if, "else_property_omitted"), 43);
  const Json* hist = c_if->find("conditions_length_histogram");
  REQUIRE(hist != nullptr && hist->is_object());
  CHECK_EQ(int_or(*hist, "1"), 50);
  CHECK_EQ(int_or(*hist, "2"), 19);
  CHECK_EQ(int_or(*hist, "3"), 2);
  const Json* if_detail = c_if->find("exports_detail");
  REQUIRE(if_detail != nullptr && if_detail->is_array());
  CHECK_EQ(if_detail->as_array().size(), std::size_t{71});
  int if_cond_total = 0;
  int if_else_omitted = 0;
  for (const Json& e : if_detail->as_array()) {
    const Json* conds = e.find("conditions");
    REQUIRE(conds != nullptr && conds->is_array());
    if_cond_total += static_cast<int>(conds->as_array().size());
    const bool has_else = bool_or(e, "has_else_property");
    if (!has_else) ++if_else_omitted;
    CHECK_EQ(int_or(e, "then_count") > 0, true);
    CHECK_EQ(int_or(e, "else_count") > 0, has_else);
    CHECK_EQ(int_or(e, "then_count"),
             static_cast<int64_t>(e.find("then_commands")->as_array().size()));
    CHECK_EQ(int_or(e, "else_count"),
             static_cast<int64_t>(e.find("else_commands")->as_array().size()));
    CHECK_EQ(static_cast<int64_t>(e.find("condition_classes")->as_array().size()),
             static_cast<int64_t>(conds->as_array().size()));
  }
  CHECK_EQ(if_cond_total, 50 * 1 + 19 * 2 + 2 * 3);
  CHECK_EQ(if_else_omitted, 43);

  const Json* c_sw = corpus->find("switch");
  REQUIRE(c_sw != nullptr && c_sw->is_object());
  CHECK_EQ(int_or(*c_sw, "exports"), 57);
  CHECK_EQ(int_or(*c_sw, "cases_total"), 262);
  CHECK_EQ(int_or(*c_sw, "cases_empty_conditions"), 43);
  CHECK_EQ(int_or(*c_sw, "cases_empty_commands"), 23);
  CHECK_EQ(int_or(*c_sw, "cases_per_switch_min"), 2);
  CHECK_EQ(int_or(*c_sw, "cases_per_switch_max"), 19);
  CHECK_EQ(bool_or(*c_sw, "all_cases_are_cbs_case"), true);
  const Json* sw_detail = c_sw->find("exports_detail");
  REQUIRE(sw_detail != nullptr && sw_detail->is_array());
  CHECK_EQ(sw_detail->as_array().size(), std::size_t{57});
  int sw_cases = 0;
  int sw_empty_conds = 0;
  int sw_empty_cmds = 0;
  for (const Json& s : sw_detail->as_array()) {
    const Json* cases = s.find("cases");
    REQUIRE(cases != nullptr && cases->is_array());
    CHECK_EQ(static_cast<int64_t>(cases->as_array().size()), int_or(s, "case_count"));
    for (const Json& c : cases->as_array()) {
      ++sw_cases;
      CHECK_EQ(str_or(c, "class_name"), std::string("CBS_Command_Case"));
      const Json* cc = c.find("conditions");
      const Json* cmds = c.find("commands");
      REQUIRE(cc != nullptr && cc->is_array());
      REQUIRE(cmds != nullptr && cmds->is_array());
      if (cc->as_array().empty()) ++sw_empty_conds;
      if (cmds->as_array().empty()) ++sw_empty_cmds;
    }
  }
  CHECK_EQ(sw_cases, 262);
  CHECK_EQ(sw_empty_conds, 43);
  CHECK_EQ(sw_empty_cmds, 23);

  const Json* c_cf = corpus->find("callfunction");
  REQUIRE(c_cf != nullptr && c_cf->is_object());
  CHECK_EQ(int_or(*c_cf, "exports"), 13);
  CHECK_EQ(int_or(*c_cf, "scripts_with_callfunction"), 5);
  CHECK_EQ(int_or(*c_cf, "args_property_omitted"), 13);
  const Json* fn_names = c_cf->find("function_names");
  REQUIRE(fn_names != nullptr && fn_names->is_object());
  const std::map<std::string, int64_t> expected_names = {
      {"HideCoinPanel", 1},         {"HideDialogueForSearch", 3},
      {"HideSoul", 3},              {"PlayVanish", 1},
      {"ShowChoiseWidget", 1},      {"ShowCoinPanel", 1},
      {"ShowDialogueForSearch", 1}, {"StopSoulLoopSE", 2},
  };
  CHECK_EQ(fn_names->as_object().size(), expected_names.size());
  for (const auto& kv : expected_names) {
    const Json* v = fn_names->find(kv.first);
    REQUIRE(v != nullptr);
    CHECK_EQ(v->as_int(), kv.second);
  }
  const Json* cf_detail = c_cf->find("exports_detail");
  REQUIRE(cf_detail != nullptr && cf_detail->is_array());
  CHECK_EQ(cf_detail->as_array().size(), std::size_t{13});
  for (const Json& e : cf_detail->as_array()) {
    CHECK(!str_or(e, "function_name").empty());
    CHECK_EQ(int_or(e, "args_count"), 0);
    CHECK_EQ(bool_or(e, "has_args_property"), false);
  }

  // Vector counts and p09 behavioral IDs agree between analysis and vectors.
  const Json* vmeta = meta.find("vectors");
  REQUIRE(vmeta != nullptr && vmeta->is_object());
  const Json* vcounts = vectors.find("counts");
  const Json* acounts = vmeta->find("counts");
  REQUIRE(vcounts != nullptr && vcounts->is_object());
  REQUIRE(acounts != nullptr && acounts->is_object());
  const char* count_keys[] = {
      "p09_behavioral", "if_synthetic", "switch_case_match_synthetic",
      "switch_synthetic", "callfunction_synthetic", "noop_synthetic",
      "corpus_if", "corpus_switch", "corpus_callfunction", "total_handler_vectors"};
  for (const char* key : count_keys) {
    CHECK_EQ(int_or(*vcounts, key), int_or(*acounts, key));
  }
  CHECK_EQ(int_or(*vcounts, "p09_behavioral"), 10);
  CHECK_EQ(int_or(*vcounts, "if_synthetic"), 15);
  CHECK_EQ(int_or(*vcounts, "switch_case_match_synthetic"), 10);
  CHECK_EQ(int_or(*vcounts, "switch_synthetic"), 13);
  CHECK_EQ(int_or(*vcounts, "callfunction_synthetic"), 30);
  CHECK_EQ(int_or(*vcounts, "noop_synthetic"), 8);
  CHECK_EQ(int_or(*vcounts, "corpus_if"), 142);
  CHECK_EQ(int_or(*vcounts, "corpus_switch"), 171);
  CHECK_EQ(int_or(*vcounts, "corpus_callfunction"), 13);
  CHECK_EQ(int_or(*vcounts, "total_handler_vectors"), 412);
  const Json* meta_ids = vmeta->find("p09_behavioral_ids");
  const Json* pb = vectors.find("p09_behavioral");
  REQUIRE(meta_ids != nullptr && meta_ids->is_array());
  REQUIRE(pb != nullptr && pb->is_array());
  CHECK_EQ(meta_ids->as_array().size(), pb->as_array().size());
  for (std::size_t i = 0; i < pb->as_array().size() && i < meta_ids->as_array().size(); ++i) {
    CHECK_EQ(str_or(pb->as_array()[i], "id"), meta_ids->as_array()[i].as_string());
  }
}

// ---------------------------------------------------------------------------
// Vector replay tests
// ---------------------------------------------------------------------------
TEST_CASE("event_cbs_recovered_p09_behavioral_vectors") {
  Json vectors;
  REQUIRE(load_json("tests/vectors/cbs_control_vectors.json", vectors));
  const Json* pb = vectors.find("p09_behavioral");
  REQUIRE(pb != nullptr && pb->is_array());
  REQUIRE(pb->as_array().size() == 10);
  int if_seen = 0, sm_seen = 0, sw_seen = 0, cf_seen = 0;
  for (const Json& entry : pb->as_array()) {
    const std::string id = str_or(entry, "id");
    const std::string kind = str_or(entry, "kind");
    const Json* vec = entry.find("vector");
    const Json* pexp = entry.find("p09_expected");
    REQUIRE(vec != nullptr && pexp != nullptr && pexp->is_object());
    std::string err;
    if (kind == "switch_match") {
      ++sm_seen;
      SwitchCaseMatchResult res;
      replay_switch_match(*vec, &res, err);
      expect_int(*pexp, "ret", res.return_value, id, err);
      // p09's switch_case_match second return value is the raw *out byte
      // (initialized true, untouched on abort), i.e. SwitchCaseMatchResult::
      // out_flag. The semantic `matched` field is return_value==1 && out_flag.
      expect_bool(*pexp, "matched", res.out_flag, id, err);
    } else if (kind == "if") {
      ++if_seen;
      IfResult res;
      replay_if(*vec, &res, err);
      if (pexp->find("branch") != nullptr) {
        expect_str(*pexp, "branch", if_branch_name(res.branch), id, err);
      }
      if (const Json* returns = pexp->find("returns"); returns != nullptr) {
        const int expected = returns->is_bool() ? (returns->as_bool() ? 1 : 0)
                                                : static_cast<int>(returns->as_int());
        if (static_cast<int>(res.execute_return) != expected) {
          add_err(err, id + ": p09 returns mismatch");
        }
      }
      if (pexp->find("frame_pushed") != nullptr) {
        expect_bool(*pexp, "frame_pushed", res.frame_pushed, id, err);
      }
    } else if (kind == "switch") {
      ++sw_seen;
      SwitchResult res;
      replay_switch(*vec, &res, err);
      if (pexp->find("selected_case_ordinal") != nullptr) {
        expect_int(*pexp, "selected_case_ordinal", res.selected_case_index, id, err);
      }
      if (pexp->find("executed_commands") != nullptr) {
        expect_strings(*pexp, "executed_commands", res.selected_case_commands, id, err);
      }
      if (const Json* returns = pexp->find("returns"); returns != nullptr) {
        const int expected = returns->is_bool() ? (returns->as_bool() ? 1 : 0)
                                                : static_cast<int>(returns->as_int());
        if (static_cast<int>(res.execute_return) != expected) {
          add_err(err, id + ": p09 returns mismatch");
        }
      }
      if (pexp->find("frame_pushed") != nullptr) {
        expect_bool(*pexp, "frame_pushed", res.frame_pushed, id, err);
      }
      if (bool_or(*pexp, "default_after_match_skipped", false)) {
        const Json* cases = vec->find("cases");
        const int case_count = cases != nullptr && cases->is_array()
                                   ? static_cast<int>(cases->as_array().size())
                                   : 0;
        if (!(res.selected_case_index >= 0 && res.selected_case_index + 1 < case_count)) {
          add_err(err, id + ": p09 default_after_match_skipped not observed");
        }
      }
    } else if (kind == "callfunction") {
      ++cf_seen;
      CallFunctionResult res;
      replay_callfunction(*vec, &res, err);
      if (const Json* returns = pexp->find("returns"); returns != nullptr) {
        const int expected = returns->is_bool() ? (returns->as_bool() ? 1 : 0)
                                                : static_cast<int>(returns->as_int());
        if (static_cast<int>(res.execute_return) != expected) {
          add_err(err, id + ": p09 returns mismatch");
        }
      }
      if (pexp->find("process_event_invoked") != nullptr) {
        expect_bool(*pexp, "process_event_invoked", res.process_event_invoked, id, err);
      }
    } else {
      add_err(err, id + ": unknown p09 vector kind " + kind);
    }
    CHECK_VEC(id, err);
  }
  CHECK_EQ(sm_seen, 3);
  CHECK_EQ(if_seen, 3);
  CHECK_EQ(sw_seen, 3);
  CHECK_EQ(cf_seen, 1);
}

TEST_CASE("event_cbs_recovered_if_vectors") {
  Json vectors;
  REQUIRE(load_json("tests/vectors/cbs_control_vectors.json", vectors));
  std::size_t synthetic = 0;
  std::size_t corpus = 0;
  replay_if_group(vectors, dg_ctx, __FILE__, __LINE__, "if_vectors", "if_vector", &synthetic);
  const Json* cv = vectors.find("corpus_vectors");
  REQUIRE(cv != nullptr && cv->is_object());
  const Json* cif = cv->find("if");
  REQUIRE(cif != nullptr && cif->is_array());
  for (const Json& vec : cif->as_array()) {
    std::string err;
    const std::string id = str_or(vec, "id");
    replay_if(vec, nullptr, err);
    CHECK_VEC(id, err);
    ++corpus;
  }
  CHECK_EQ(synthetic, std::size_t{15});
  CHECK_EQ(corpus, std::size_t{142});
}

TEST_CASE("event_cbs_recovered_switch_vectors") {
  Json vectors;
  REQUIRE(load_json("tests/vectors/cbs_control_vectors.json", vectors));
  std::size_t sm_syn = 0;
  std::size_t sw_syn = 0;
  std::size_t sw_corpus = 0;
  const Json* sm_vectors = vectors.find("switch_match_vectors");
  const Json* sw_vectors = vectors.find("switch_vectors");
  REQUIRE(sm_vectors != nullptr);
  REQUIRE(sw_vectors != nullptr);
  replay_switch_match_group(*sm_vectors, dg_ctx, __FILE__, __LINE__, &sm_syn);
  replay_switch_group(*sw_vectors, dg_ctx, __FILE__, __LINE__,
                      "switch_vector", &sw_syn);
  const Json* cv = vectors.find("corpus_vectors");
  REQUIRE(cv != nullptr && cv->is_object());
  const Json* csw = cv->find("switch");
  REQUIRE(csw != nullptr && csw->is_array());
  for (const Json& vec : csw->as_array()) {
    std::string err;
    const std::string id = str_or(vec, "id");
    replay_switch(vec, nullptr, err);
    CHECK_VEC(id, err);
    ++sw_corpus;
  }
  CHECK_EQ(sm_syn, std::size_t{10});
  CHECK_EQ(sw_syn, std::size_t{13});
  CHECK_EQ(sw_corpus, std::size_t{171});
}

TEST_CASE("event_cbs_recovered_callfunction_vectors") {
  Json vectors;
  REQUIRE(load_json("tests/vectors/cbs_control_vectors.json", vectors));
  std::size_t synthetic = 0;
  std::size_t corpus = 0;
  const Json* cf_vectors = vectors.find("callfunction_vectors");
  REQUIRE(cf_vectors != nullptr);
  replay_callfunction_group(*cf_vectors, dg_ctx, __FILE__, __LINE__,
                            "callfunction_vector", &synthetic);
  const Json* cv = vectors.find("corpus_vectors");
  REQUIRE(cv != nullptr && cv->is_object());
  const Json* ccf = cv->find("callfunction");
  REQUIRE(ccf != nullptr && ccf->is_array());
  for (const Json& vec : ccf->as_array()) {
    std::string err;
    const std::string id = str_or(vec, "id");
    replay_callfunction(vec, nullptr, err);
    CHECK_VEC(id, err);
    ++corpus;
  }
  CHECK_EQ(synthetic, std::size_t{30});
  CHECK_EQ(corpus, std::size_t{13});
}

TEST_CASE("event_cbs_recovered_noop_vectors") {
  Json vectors;
  REQUIRE(load_json("tests/vectors/cbs_control_vectors.json", vectors));
  std::size_t count = 0;
  const Json* noop_vectors = vectors.find("noop_vectors");
  REQUIRE(noop_vectors != nullptr);
  replay_noop_group(*noop_vectors, dg_ctx, __FILE__, __LINE__, &count);
  CHECK_EQ(count, std::size_t{8});
}

// ---------------------------------------------------------------------------
// Direct native-semantics regression assertions
// ---------------------------------------------------------------------------
TEST_CASE("event_cbs_recovered_native_semantics_regressions") {
  // Name helpers.
  CHECK_EQ(std::string(vm_state_byte_name(VmStateByte::Idle)), std::string("Idle"));
  CHECK_EQ(std::string(vm_state_byte_name(VmStateByte::Active)), std::string("Active"));
  CHECK_EQ(std::string(vm_state_byte_name(VmStateByte::Waiting)), std::string("Waiting"));
  CHECK_EQ(std::string(vm_state_byte_name(VmStateByte::Aborting)), std::string("Aborting"));
  CHECK_EQ(std::string(vm_state_byte_name(VmStateByte::Stopped)), std::string("Stopped"));
  CHECK_EQ(std::string(vm_state_byte_name(static_cast<VmStateByte>(9))),
           std::string("Unknown"));
  CHECK_EQ(std::string(if_branch_name(IfBranch::None)), std::string("none"));
  CHECK_EQ(std::string(if_branch_name(IfBranch::ThenCommands)), std::string("ThenCommands"));
  CHECK_EQ(std::string(if_branch_name(IfBranch::ElseCommands)), std::string("ElseCommands"));
  CHECK_EQ(std::string(if_branch_fname(IfBranch::ThenCommands)),
           std::string("ThenCommands"));
  CHECK_EQ(std::string(if_branch_fname(IfBranch::ElseCommands)),
           std::string("ElseCommands"));
  CHECK_EQ(std::string(if_branch_fname(IfBranch::None)), std::string(""));
  CHECK_EQ(if_branch_fname_va(IfBranch::ThenCommands), 0x14755c360u);
  CHECK_EQ(if_branch_fname_va(IfBranch::ElseCommands), 0x14755c370u);
  CHECK_EQ(if_branch_fname_va(IfBranch::None), 0u);

  struct KindCase {
    CallArgumentKind kind;
    const char* name;
  };
  const KindCase kind_cases[4] = {
      {CallArgumentKind::Bool, "Bool"},
      {CallArgumentKind::Number, "Number"},
      {CallArgumentKind::String, "String"},
      {CallArgumentKind::Identifier, "Identifier"},
  };
  for (const KindCase& kc : kind_cases) {
    CHECK_EQ(std::string(call_argument_kind_name(kc.kind)), std::string(kc.name));
    CallArgumentKind parsed = CallArgumentKind::Bool;
    CHECK_EQ(parse_call_argument_kind(kc.name, parsed), true);
    CHECK(parsed == kc.kind);
  }
  CallArgumentKind bad_kind = CallArgumentKind::Number;
  CHECK_EQ(parse_call_argument_kind("ECBS_MAX", bad_kind), false);
  CHECK_EQ(parse_call_argument_kind("bool", bad_kind), false);
  CHECK_EQ(parse_call_argument_kind("", bad_kind), false);
  CHECK(bad_kind == CallArgumentKind::Number);

  struct TypeCase {
    CallParamType type;
    const char* name;
  };
  const TypeCase type_cases[8] = {
      {CallParamType::Other, "Other"}, {CallParamType::Bool, "Bool"},
      {CallParamType::Int, "Int"},     {CallParamType::UInt, "UInt"},
      {CallParamType::Float, "Float"}, {CallParamType::Double, "Double"},
      {CallParamType::Name, "Name"},   {CallParamType::String, "String"},
  };
  for (const TypeCase& tc : type_cases) {
    CHECK_EQ(std::string(call_param_type_name(tc.type)), std::string(tc.name));
    CallParamType parsed = CallParamType::Other;
    CHECK_EQ(parse_call_param_type(tc.name, parsed), true);
    CHECK(parsed == tc.type);
  }
  CallParamType bad_type = CallParamType::Int;
  CHECK_EQ(parse_call_param_type("Object", bad_type), false);
  CHECK_EQ(parse_call_param_type("int", bad_type), false);
  CHECK_EQ(parse_call_param_type("", bad_type), false);
  CHECK(bad_type == CallParamType::Int);

  // No-op leaf.
  CHECK(cbs_is_noop_command_class("CBS_Command_Comment"));
  CHECK(cbs_is_noop_command_class("CBS_Command_Label"));
  CHECK(cbs_is_noop_command_class("CBS_Command_Log"));
  CHECK(!cbs_is_noop_command_class("CBS_Command_If"));
  CHECK(!cbs_is_noop_command_class("CBS_Command_Switch"));
  CHECK(!cbs_is_noop_command_class("CBS_Command_Case"));
  CHECK(!cbs_is_noop_command_class("CBS_Command_CallFunction"));
  CHECK(!cbs_is_noop_command_class(""));
  CHECK(!cbs_is_noop_command_class("CBS_Command_Comment_0"));
  CHECK_EQ(static_cast<int>(cbs_noop_execute()), 0);
  CHECK_EQ(static_cast<int>(kCbsNoopExecuteReturn), 0);

  // Static probe helper.
  {
    const auto probe = static_condition_probe({ConditionSlot{true, true}, ConditionSlot{false, true}});
    VmHandlerContext ctx;
    const ConditionProbe p0 = probe(0, ctx);
    const ConditionProbe p1 = probe(1, ctx);
    const ConditionProbe p2 = probe(2, ctx);
    CHECK_EQ(p0.null_pointer, true);
    CHECK_EQ(p0.value, true);
    CHECK_EQ(p1.null_pointer, false);
    CHECK_EQ(p1.value, true);
    CHECK_EQ(p2.value, false);
    CHECK_EQ(p2.null_pointer, false);
  }

  // If: empty Conditions skips the abort check entirely (state 3 still pushes
  // ThenCommands because the loop/abort check never runs).
  {
    VmHandlerContext ctx;
    ctx.state = VmStateByte::Aborting;
    ctx.generation = 5;
    const IfCommandView cmd;
    const IfResult r = cbs_command_if_execute(cmd, ctx, ConditionProbeFn{});
    CHECK_EQ(static_cast<int>(r.execute_return), 1);
    CHECK_EQ(r.frame_pushed, true);
    CHECK_EQ(r.aborted, false);
    CHECK(r.branch == IfBranch::ThenCommands);
    CHECK_EQ(std::string(r.pushed_fname), std::string("ThenCommands"));
    CHECK_EQ(r.pushed_fname_va, 0x14755c360u);
    CHECK_EQ(r.conditions_processed, std::size_t{0});
    CHECK_EQ(r.condition_evaluations, std::size_t{0});
  }
  // If: a null condition slot joins the abort check before continuing.
  {
    VmHandlerContext ctx;
    ctx.state = VmStateByte::Aborting;
    ctx.generation = 5;
    IfCommandView cmd;
    cmd.conditions.push_back(ConditionSlot{true, true});
    int probe_calls = 0;
    const ConditionProbeFn probe = [&probe_calls](std::size_t, VmHandlerContext&) {
      ++probe_calls;
      return ConditionProbe{true, false};
    };
    const IfResult r = cbs_command_if_execute(cmd, ctx, probe);
    CHECK_EQ(static_cast<int>(r.execute_return), 1);
    CHECK_EQ(r.frame_pushed, false);
    CHECK_EQ(r.aborted, true);
    CHECK(r.branch == IfBranch::None);
    CHECK_EQ(r.conditions_processed, std::size_t{1});
    CHECK_EQ(r.condition_evaluations, std::size_t{0});
    CHECK_EQ(probe_calls, 0);
  }
  // If: a false condition that also changes the generation aborts before the
  // false branch is taken (abort check precedes `test al,al`).
  {
    VmHandlerContext ctx;
    ctx.state = VmStateByte::Active;
    ctx.generation = 11;
    IfCommandView cmd;
    cmd.conditions.push_back(ConditionSlot{false, false});
    const ConditionProbeFn probe = [](std::size_t, VmHandlerContext& c) {
      c.generation += 1;
      return ConditionProbe{false, false};
    };
    const IfResult r = cbs_command_if_execute(cmd, ctx, probe);
    CHECK_EQ(static_cast<int>(r.execute_return), 1);
    CHECK_EQ(r.frame_pushed, false);
    CHECK_EQ(r.aborted, true);
    CHECK_EQ(r.conditions_processed, std::size_t{1});
    CHECK_EQ(r.condition_evaluations, std::size_t{1});
  }
  // If: null weak pointer returns AL=0 without evaluating anything.
  {
    VmHandlerContext ctx;
    ctx.context_present = false;
    IfCommandView cmd;
    cmd.conditions.push_back(ConditionSlot{false, false});
    const IfResult r = cbs_command_if_execute(cmd, ctx, ConditionProbeFn{});
    CHECK_EQ(static_cast<int>(r.execute_return), 0);
    CHECK_EQ(r.context_missing, true);
    CHECK_EQ(r.frame_pushed, false);
    CHECK_EQ(r.conditions_processed, std::size_t{0});
  }

  // switch_case_match: false condition + generation change aborts with AL=0 and
  // leaves *out untouched (true).
  {
    VmHandlerContext ctx;
    ctx.generation = 3;
    const std::vector<ConditionSlot> conds{ConditionSlot{false, false}};
    const ConditionProbeFn probe = [](std::size_t, VmHandlerContext& c) {
      c.generation = 4;
      return ConditionProbe{false, false};
    };
    const SwitchCaseMatchResult m = cbs_switch_case_match(conds, ctx, probe);
    CHECK_EQ(static_cast<int>(m.return_value), 0);
    CHECK_EQ(m.out_flag, true);
    CHECK_EQ(m.matched, false);
    CHECK_EQ(m.aborted, true);
    CHECK_EQ(m.conditions_processed, std::size_t{1});
  }
  // switch_case_match: empty Conditions returns matched without abort check.
  {
    VmHandlerContext ctx;
    ctx.state = VmStateByte::Aborting;
    const SwitchCaseMatchResult m = cbs_switch_case_match({}, ctx, ConditionProbeFn{});
    CHECK_EQ(static_cast<int>(m.return_value), 1);
    CHECK_EQ(m.out_flag, true);
    CHECK_EQ(m.matched, true);
    CHECK_EQ(m.aborted, false);
    CHECK_EQ(m.conditions_processed, std::size_t{0});
  }
  // switch_case_match: null condition slot still hits the abort check.
  {
    VmHandlerContext ctx;
    ctx.state = VmStateByte::Stopped;
    const std::vector<ConditionSlot> conds{ConditionSlot{true, true}};
    int probe_calls = 0;
    const ConditionProbeFn probe = [&probe_calls](std::size_t, VmHandlerContext&) {
      ++probe_calls;
      return ConditionProbe{true, false};
    };
    const SwitchCaseMatchResult m = cbs_switch_case_match(conds, ctx, probe);
    CHECK_EQ(static_cast<int>(m.return_value), 0);
    CHECK_EQ(m.out_flag, true);
    CHECK_EQ(m.matched, false);
    CHECK_EQ(m.aborted, true);
    CHECK_EQ(m.conditions_processed, std::size_t{1});
    CHECK_EQ(m.condition_evaluations, std::size_t{0});
    CHECK_EQ(probe_calls, 0);
  }

  // Switch: matcher abort -> handler returns AL=1, no push, next cases skipped.
  {
    VmHandlerContext ctx;
    ctx.generation = 1;
    SwitchCommandView cmd;
    SwitchCaseView c0;
    c0.case_id = 100;
    c0.name = "C0";
    c0.conditions.push_back(ConditionSlot{false, true});
    c0.commands.push_back("Comment");
    SwitchCaseView c1;
    c1.case_id = 101;
    c1.name = "C1";
    cmd.cases.push_back(c0);
    cmd.cases.push_back(c1);
    const SwitchConditionProbeFn probe = [](std::size_t, std::size_t,
                                            VmHandlerContext& c) {
      c.state = VmStateByte::Stopped;
      return ConditionProbe{true, false};
    };
    const SwitchResult r = cbs_command_switch_execute(cmd, ctx, probe);
    CHECK_EQ(static_cast<int>(r.execute_return), 1);
    CHECK_EQ(r.aborted, true);
    CHECK_EQ(r.frame_pushed, false);
    CHECK_EQ(r.selected_case_index, -1);
    CHECK_EQ(r.selected_case_id, -1);
    CHECK(r.selected_case_array.empty());
    CHECK(r.selected_case_commands.empty());
    CHECK_EQ(r.cases_examined, std::size_t{1});
    CHECK_EQ(r.conditions_processed, std::size_t{1});
    CHECK_EQ(std::string(r.pushed_fname), std::string(""));
    CHECK_EQ(r.pushed_fname_va, 0u);
  }
  // Switch: null weak pointer returns AL=0; empty Cases returns AL=0.
  {
    VmHandlerContext ctx;
    ctx.context_present = false;
    const SwitchResult r =
        cbs_command_switch_execute(SwitchCommandView{}, ctx, SwitchConditionProbeFn{});
    CHECK_EQ(static_cast<int>(r.execute_return), 0);
    CHECK_EQ(r.context_missing, true);
    CHECK_EQ(r.frame_pushed, false);
    CHECK_EQ(r.cases_examined, std::size_t{0});
  }
  {
    VmHandlerContext ctx;
    const SwitchResult r =
        cbs_command_switch_execute(SwitchCommandView{}, ctx, SwitchConditionProbeFn{});
    CHECK_EQ(static_cast<int>(r.execute_return), 0);
    CHECK_EQ(r.aborted, false);
    CHECK_EQ(r.frame_pushed, false);
    CHECK_EQ(r.selected_case_index, -1);
    CHECK_EQ(r.cases_examined, std::size_t{0});
  }

  // CallFunction: AL is always 0 on every early return.
  {
    CallFunctionCommandView cmd;
    cmd.function_name_nonzero = false;
    cmd.function_name = "";
    CallFunctionEnvironment env;
    const CallFunctionResult r = cbs_command_call_function_execute(cmd, env);
    CHECK_EQ(static_cast<int>(r.execute_return), 0);
    CHECK_EQ(r.function_name_nonzero, false);
    CHECK_EQ(r.process_event_invoked, false);
  }
  {
    CallFunctionCommandView cmd;
    cmd.function_name_nonzero = true;
    cmd.function_name = "F";
    CallFunctionEnvironment env;
    env.active_context_resolved = false;
    const CallFunctionResult r = cbs_command_call_function_execute(cmd, env);
    CHECK_EQ(static_cast<int>(r.execute_return), 0);
    CHECK_EQ(r.active_context_resolved, false);
    CHECK_EQ(r.process_event_invoked, false);
  }
  {
    CallFunctionCommandView cmd;
    cmd.function_name_nonzero = true;
    cmd.function_name = "F";
    CallFunctionEnvironment env;
    env.target_object_resolved = false;
    const CallFunctionResult r = cbs_command_call_function_execute(cmd, env);
    CHECK_EQ(static_cast<int>(r.execute_return), 0);
    CHECK_EQ(r.target_object_resolved, false);
    CHECK_EQ(r.process_event_invoked, false);
  }
  {
    CallFunctionCommandView cmd;
    cmd.function_name_nonzero = true;
    cmd.function_name = "F";
    CallFunctionEnvironment env;
    env.function_found = false;
    const CallFunctionResult r = cbs_command_call_function_execute(cmd, env);
    CHECK_EQ(static_cast<int>(r.execute_return), 0);
    CHECK_EQ(r.function_found, false);
    CHECK_EQ(r.process_event_invoked, false);
  }

  // CallFunction: ParmsSize==0 calls ProcessEvent with null buffer and skips
  // both argument conversion and the post-call destructor loop.
  {
    CallFunctionCommandView cmd;
    cmd.function_name_nonzero = true;
    cmd.function_name = "F0";
    cmd.args.push_back(CallArgument{CallArgumentKind::String, "x"});
    CallFunctionEnvironment env;
    env.function.name = "F0";
    env.function.parms_size = 0;
    CallParamSpec p;
    p.name = "P";
    p.offset = 0;
    p.property_flags = 0x80;
    p.class_cast_flags = std::uint64_t{1} << 20;
    p.owner_tag_matches = true;
    p.type = CallParamType::Other;
    env.function.params.push_back(p);
    bool converter_called = false;
    env.convert_argument = [&converter_called](const CallArgument&, const CallParamSpec&,
                                               std::vector<std::uint8_t>&,
                                               std::size_t) -> bool {
      converter_called = true;
      return true;
    };
    const CallFunctionResult r = cbs_command_call_function_execute(cmd, env);
    CHECK_EQ(static_cast<int>(r.execute_return), 0);
    CHECK_EQ(r.process_event_invoked, true);
    CHECK_EQ(r.process_event_received_buffer, false);
    CHECK_EQ(converter_called, false);
    CHECK_EQ(r.post_call_destroy_calls, 0);
    CHECK_EQ(r.buffer_allocated, false);
    CHECK_EQ(r.defaults_initialized, false);
    CHECK_EQ(r.metadata_valid, true);
    CHECK_EQ(r.param_count_match, true);
  }

  // CallFunction: argument conversion failure skips ProcessEvent but still runs
  // the post-call destructor loop (bit7 set, bit36 clear).
  {
    CallFunctionCommandView cmd;
    cmd.function_name_nonzero = true;
    cmd.function_name = "F1";
    cmd.args.push_back(CallArgument{CallArgumentKind::Number, "1"});
    cmd.args.push_back(CallArgument{CallArgumentKind::Number, "2"});
    CallFunctionEnvironment env;
    env.function.name = "F1";
    env.function.parms_size = 8;
    CallParamSpec a;
    a.name = "A";
    a.offset = 0;
    a.property_flags = 0x80;
    a.class_cast_flags = std::uint64_t{1} << 20;
    a.owner_tag_matches = true;
    a.type = CallParamType::Int;
    CallParamSpec b = a;
    b.name = "B";
    b.offset = 4;
    b.property_flags = 0x80 | (std::uint64_t{1} << 36);
    env.function.params.push_back(a);
    env.function.params.push_back(b);
    int calls = 0;
    env.convert_argument = [&calls](const CallArgument&, const CallParamSpec&,
                                    std::vector<std::uint8_t>& buf,
                                    std::size_t off) -> bool {
      ++calls;
      if (calls == 1) {
        buf[off] = 7;
        return true;
      }
      return false;
    };
    const CallFunctionResult r = cbs_command_call_function_execute(cmd, env);
    CHECK_EQ(static_cast<int>(r.execute_return), 0);
    CHECK_EQ(r.process_event_invoked, false);
    CHECK_EQ(r.argument_conversion_ok, false);
    CHECK_EQ(r.failed_argument_index, 1);
    CHECK_EQ(calls, 2);
    CHECK_EQ(r.post_call_destroy_calls, 1);
    CHECK_EQ(r.post_call_destroyed_params.size(), std::size_t{1});
    CHECK_EQ(r.post_call_destroyed_params[0], std::string("A"));
    CHECK_EQ(static_cast<int>(r.parameter_buffer.size()), 8);
    CHECK_EQ(static_cast<int>(r.parameter_buffer[0]), 7);
    CHECK_EQ(static_cast<int>(r.parameter_buffer[4]), 0);
  }

  // Property collection predicate (0x14448dc03..0x14448dc1e): collect iff
  // bit7 set, bit10 clear, and (bit8 clear or bit27 set).
  for (int mask = 0; mask < 16; ++mask) {
    const bool b7 = (mask & 1) != 0;
    const bool b8 = (mask & 2) != 0;
    const bool b10 = (mask & 4) != 0;
    const bool b27 = (mask & 8) != 0;
    std::uint64_t flags = 0;
    if (b7) flags |= std::uint64_t{1} << 7;
    if (b8) flags |= std::uint64_t{1} << 8;
    if (b10) flags |= std::uint64_t{1} << 10;
    if (b27) flags |= std::uint64_t{1} << 27;
    const bool expected = b7 && !b10 && (!b8 || b27);
    CHECK_EQ(cbs_call_param_collected(flags), expected);
    // Unrelated bits never change the verdict.
    CHECK_EQ(cbs_call_param_collected(flags | (std::uint64_t{1} << 3) |
                                      (std::uint64_t{1} << 62)),
             expected);
  }
  CHECK_EQ(cbs_call_param_collected(0x8000580ULL), false);  // bit10 set
  CHECK_EQ(cbs_call_param_collected(0), false);             // bit7 clear
  CHECK_EQ(cbs_call_param_collected(0x400ULL), false);      // bit10 set
  CHECK_EQ(cbs_call_param_collected(0x100ULL), false);      // bit7 clear
  CHECK_EQ(cbs_call_param_collected(0x180ULL), false);      // bit8 set, bit27 clear
  CHECK_EQ(cbs_call_param_collected(0x80ULL), true);        // parm
  CHECK_EQ(cbs_call_param_collected(0x08000180ULL), true);  // bit8+bit27
  CHECK_EQ(cbs_call_param_collected(0x08000080ULL), true);  // bit27, bit8 clear
  CHECK_EQ(cbs_call_param_collected(0x480ULL), false);      // bit7+bit10

  // Post-call destructor predicate: bit7 set and bit36 clear.
  const std::uint64_t bit7 = std::uint64_t{1} << 7;
  const std::uint64_t bit36 = std::uint64_t{1} << 36;
  CHECK_EQ(cbs_call_param_destroyed_after_call(bit7), true);
  CHECK_EQ(cbs_call_param_destroyed_after_call(bit7 | bit36), false);
  CHECK_EQ(cbs_call_param_destroyed_after_call(0), false);
  CHECK_EQ(cbs_call_param_destroyed_after_call(bit36), false);
  CHECK_EQ(cbs_call_param_destroyed_after_call(bit7 | (std::uint64_t{1} << 40)), true);

  // Metadata validator: bypass bits skip the bit20 + owner-tag checks, but a
  // null property pointer always fails first.
  {
    CallParamSpec base;
    base.present = true;
    base.class_cast_flags = 0;
    base.owner_tag_matches = true;
    CHECK_EQ(cbs_call_param_metadata_valid(base), false);
    base.class_cast_flags = std::uint64_t{1} << 20;
    CHECK_EQ(cbs_call_param_metadata_valid(base), true);
    base.owner_tag_matches = false;
    CHECK_EQ(cbs_call_param_metadata_valid(base), false);
    base.owner_tag_matches = true;
    base.present = false;
    CHECK_EQ(cbs_call_param_metadata_valid(base), false);
    const int bypass_bits[6] = {17, 24, 48, 14, 13, 30};
    for (int bit : bypass_bits) {
      CallParamSpec by;
      by.present = true;
      by.class_cast_flags = std::uint64_t{1} << bit;
      by.owner_tag_matches = false;
      CHECK_EQ(cbs_call_param_metadata_valid(by), true);
      by.present = false;
      CHECK_EQ(cbs_call_param_metadata_valid(by), false);
    }
  }

  // Default primitive argument binder.
  {
    CallParamSpec bool_param;
    bool_param.type = CallParamType::Bool;
    CallArgument bool_arg;
    bool_arg.kind = CallArgumentKind::Bool;
    std::vector<std::uint8_t> buf(1, 0);
    bool_arg.text = "true";
    CHECK_EQ(cbs_default_convert_call_argument(bool_arg, bool_param, buf, 0), true);
    CHECK_EQ(static_cast<int>(buf[0]), 1);
    bool_arg.text = "false";
    CHECK_EQ(cbs_default_convert_call_argument(bool_arg, bool_param, buf, 0), true);
    CHECK_EQ(static_cast<int>(buf[0]), 0);
    bool_arg.text = "True";
    CHECK_EQ(cbs_default_convert_call_argument(bool_arg, bool_param, buf, 0), false);
    bool_arg.text = "true";
    bool_arg.kind = CallArgumentKind::Number;
    CHECK_EQ(cbs_default_convert_call_argument(bool_arg, bool_param, buf, 0), false);

    CallParamSpec int_param;
    int_param.type = CallParamType::Int;
    CallArgument num;
    num.kind = CallArgumentKind::Number;
    std::vector<std::uint8_t> ibuf(4, 0);
    num.text = "-42";
    CHECK_EQ(cbs_default_convert_call_argument(num, int_param, ibuf, 0), true);
    CHECK_EQ(hex_encode(ibuf), std::string("d6ffffff"));
    num.text = "2147483647";
    CHECK_EQ(cbs_default_convert_call_argument(num, int_param, ibuf, 0), true);
    CHECK_EQ(hex_encode(ibuf), std::string("ffffff7f"));
    num.text = "-2147483648";
    CHECK_EQ(cbs_default_convert_call_argument(num, int_param, ibuf, 0), true);
    CHECK_EQ(hex_encode(ibuf), std::string("00000080"));
    for (const char* bad : {"2147483648", "", "+5", "--1", "1.5", " 1"}) {
      num.text = bad;
      CHECK_EQ(cbs_default_convert_call_argument(num, int_param, ibuf, 0), false);
    }

    CallParamSpec uint_param;
    uint_param.type = CallParamType::UInt;
    std::vector<std::uint8_t> ubuf(4, 0);
    num.text = "4294967295";
    CHECK_EQ(cbs_default_convert_call_argument(num, uint_param, ubuf, 0), true);
    CHECK_EQ(hex_encode(ubuf), std::string("ffffffff"));
    num.text = "-1";
    CHECK_EQ(cbs_default_convert_call_argument(num, uint_param, ubuf, 0), false);
    num.text = "4294967296";
    CHECK_EQ(cbs_default_convert_call_argument(num, uint_param, ubuf, 0), false);

    CallParamSpec float_param;
    float_param.type = CallParamType::Float;
    std::vector<std::uint8_t> fbuf(4, 0);
    num.text = "1.5";
    CHECK_EQ(cbs_default_convert_call_argument(num, float_param, fbuf, 0), true);
    CHECK_EQ(hex_encode(fbuf), std::string("0000c03f"));
    num.text = "-2.5";
    CHECK_EQ(cbs_default_convert_call_argument(num, float_param, fbuf, 0), true);
    CHECK_EQ(hex_encode(fbuf), std::string("000020c0"));
    for (const char* bad : {"", "nan", "inf", "1e3", "abc", "1.2.3", ".", "-"}) {
      num.text = bad;
      CHECK_EQ(cbs_default_convert_call_argument(num, float_param, fbuf, 0), false);
    }

    CallParamSpec double_param;
    double_param.type = CallParamType::Double;
    std::vector<std::uint8_t> dbuf(8, 0);
    num.text = "1.5";
    CHECK_EQ(cbs_default_convert_call_argument(num, double_param, dbuf, 0), true);
    CHECK_EQ(hex_encode(dbuf), std::string("000000000000f83f"));
    num.text = "-2.5";
    CHECK_EQ(cbs_default_convert_call_argument(num, double_param, dbuf, 0), true);
    CHECK_EQ(hex_encode(dbuf), std::string("00000000000004c0"));

    // Out-of-bounds offset is rejected without touching the buffer.
    std::vector<std::uint8_t> small(2, 0);
    num.text = "1";
    CHECK_EQ(cbs_default_convert_call_argument(num, int_param, small, 1), false);
    CHECK_EQ(hex_encode(small), std::string("0000"));

    for (CallParamType unsupported : {CallParamType::Name, CallParamType::String,
                                      CallParamType::Other}) {
      CallParamSpec p;
      p.type = unsupported;
      CallArgument s;
      s.kind = CallArgumentKind::String;
      s.text = "x";
      std::vector<std::uint8_t> b(8, 0);
      CHECK_EQ(cbs_default_convert_call_argument(s, p, b, 0), false);
    }
  }
}

}  // namespace
