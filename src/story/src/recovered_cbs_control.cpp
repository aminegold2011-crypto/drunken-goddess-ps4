// Recovered p09 CBS control-flow command semantics (task p17 helper slice, agent-5).
#include "dg/story/recovered_cbs_control.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <utility>

namespace dg {
namespace story {
namespace recovered {

namespace {

constexpr std::uint64_t flag_bit(unsigned index) {
  return std::uint64_t{1} << index;
}

bool abort_check(const VmHandlerContext& ctx, std::int32_t start_generation) {
  // If 0x14448e3b0..0x14448e3c7 and switch_case_match 0x14448e2e6..0x14448e2fd.
  return ctx.generation != start_generation || ctx.in_abort_state();
}

bool is_digit(char ch) { return ch >= '0' && ch <= '9'; }

bool write_le(std::vector<std::uint8_t>& buffer, std::size_t offset,
              std::uint64_t value, std::size_t bytes) {
  if (offset > buffer.size() || buffer.size() - offset < bytes) {
    return false;
  }
  for (std::size_t i = 0; i < bytes; ++i) {
    buffer[offset + i] = static_cast<std::uint8_t>((value >> (8 * i)) & 0xffu);
  }
  return true;
}

bool parse_decimal_magnitude(std::string_view digits, std::uint64_t limit,
                             std::uint64_t& out) {
  if (digits.empty()) {
    return false;
  }
  std::uint64_t magnitude = 0;
  for (char ch : digits) {
    if (!is_digit(ch)) {
      return false;
    }
    const std::uint64_t digit = static_cast<std::uint64_t>(ch - '0');
    if (magnitude > (limit - digit) / 10) {
      return false;
    }
    magnitude = magnitude * 10 + digit;
  }
  out = magnitude;
  return true;
}

bool is_decimal_float_text(std::string_view text) {
  if (text.empty()) {
    return false;
  }
  std::size_t pos = 0;
  if (text[pos] == '+' || text[pos] == '-') {
    ++pos;
  }
  bool saw_digit = false;
  while (pos < text.size() && is_digit(text[pos])) {
    saw_digit = true;
    ++pos;
  }
  if (pos < text.size() && text[pos] == '.') {
    ++pos;
    while (pos < text.size() && is_digit(text[pos])) {
      saw_digit = true;
      ++pos;
    }
  }
  return saw_digit && pos == text.size();
}

}  // namespace

const char* vm_state_byte_name(VmStateByte state) {
  switch (state) {
    case VmStateByte::Idle:
      return "Idle";
    case VmStateByte::Active:
      return "Active";
    case VmStateByte::Waiting:
      return "Waiting";
    case VmStateByte::Aborting:
      return "Aborting";
    case VmStateByte::Stopped:
      return "Stopped";
  }
  return "Unknown";
}

ConditionProbeFn static_condition_probe(std::vector<ConditionSlot> slots) {
  return [slots = std::move(slots)](std::size_t index, VmHandlerContext&) {
    if (index >= slots.size()) {
      return ConditionProbe{false, false};
    }
    return ConditionProbe{slots[index].value, slots[index].null_pointer};
  };
}

const char* if_branch_name(IfBranch branch) {
  switch (branch) {
    case IfBranch::None:
      return "none";
    case IfBranch::ThenCommands:
      return "ThenCommands";
    case IfBranch::ElseCommands:
      return "ElseCommands";
  }
  return "none";
}

const char* if_branch_fname(IfBranch branch) {
  switch (branch) {
    case IfBranch::ThenCommands:
      return kThenCommandsFName;
    case IfBranch::ElseCommands:
      return kElseCommandsFName;
    case IfBranch::None:
      return "";
  }
  return "";
}

std::uint64_t if_branch_fname_va(IfBranch branch) {
  switch (branch) {
    case IfBranch::ThenCommands:
      return kThenCommandsFNameVa;
    case IfBranch::ElseCommands:
      return kElseCommandsFNameVa;
    case IfBranch::None:
      return 0;
  }
  return 0;
}

// ---------------------------------------------------------------------------
// switch_case_match 0x14448e290
// ---------------------------------------------------------------------------
SwitchCaseMatchResult cbs_switch_case_match(
    const std::vector<ConditionSlot>& conditions, VmHandlerContext& ctx,
    const ConditionProbeFn& probe) {
  SwitchCaseMatchResult result;
  result.out_flag = true;  // 0x14448e2aa mov byte ptr [r8], 1
  // 0x14448e2bb mov ebp, dword ptr [rdx+0x114]
  const std::int32_t start_generation = ctx.generation;
  for (std::size_t i = 0; i < conditions.size(); ++i) {
    const ConditionSlot& slot = conditions[i];
    bool value = true;
    if (!slot.null_pointer) {
      ConditionProbe p;
      if (probe) {
        p = probe(i, ctx);
      } else {
        p = ConditionProbe{slot.value, false};
      }
      ++result.condition_evaluations;
      value = p.value;
    }
    ++result.conditions_processed;
    // 0x14448e2e6..0x14448e2fd abort check runs for null and non-null slots,
    // before the false-condition test at 0x14448e2ff.
    if (abort_check(ctx, start_generation)) {
      result.return_value = 0;  // 0x14448e32f xor al,al
      result.aborted = true;
      result.matched = false;
      // *out is untouched on abort (still true unless already cleared, which
      // cannot happen because a false condition returns immediately).
      return result;
    }
    if (!value) {
      result.out_flag = false;  // 0x14448e329 mov byte ptr [r14], 0
      result.return_value = 1;  // 0x14448e30c mov al,1
      result.matched = false;
      return result;
    }
  }
  // 0x14448e30c: loop exhausted (including empty Conditions) -> AL=1, *out=1.
  result.return_value = 1;
  result.matched = result.out_flag;
  return result;
}

// ---------------------------------------------------------------------------
// CBS_Command_If 0x14448e340
// ---------------------------------------------------------------------------
IfResult cbs_command_if_execute(const IfCommandView& cmd, VmHandlerContext& ctx,
                                const ConditionProbeFn& probe) {
  IfResult result;
  if (!ctx.context_present) {
    // 0x14448e357 test rax,rax; jne 0x14448e364; ret with AL=0.
    result.execute_return = 0;
    result.context_missing = true;
    return result;
  }
  const std::int32_t start_generation = ctx.generation;  // ebp = [rax+0x114]
  bool matched = true;  // r15b = 1 at 0x14448e38c
  for (std::size_t i = 0; i < cmd.conditions.size(); ++i) {
    const ConditionSlot& slot = cmd.conditions[i];
    bool value = true;
    if (!slot.null_pointer) {
      ConditionProbe p;
      if (probe) {
        p = probe(i, ctx);
      } else {
        p = ConditionProbe{slot.value, false};
      }
      ++result.condition_evaluations;
      value = p.value;
    }
    ++result.conditions_processed;
    // 0x14448e3b0..0x14448e3c7 abort check runs before the false test.
    if (abort_check(ctx, start_generation)) {
      result.execute_return = 1;  // 0x14448e413 mov al,1
      result.aborted = true;
      result.frame_pushed = false;
      return result;
    }
    if (!value) {
      matched = false;  // 0x14448e3d8 xor r15b,r15b
      break;
    }
  }
  result.branch = matched ? IfBranch::ThenCommands : IfBranch::ElseCommands;
  result.pushed_fname = if_branch_fname(result.branch);
  result.pushed_fname_va = if_branch_fname_va(result.branch);
  result.frame_pushed = true;  // 0x141303e40 + frame_push 0x144486e60
  result.execute_return = 1;   // 0x14448e413 mov al,1
  return result;
}

// ---------------------------------------------------------------------------
// CBS_Command_Switch 0x14448f070
// ---------------------------------------------------------------------------
SwitchResult cbs_command_switch_execute(const SwitchCommandView& cmd,
                                        VmHandlerContext& ctx,
                                        const SwitchConditionProbeFn& probe) {
  SwitchResult result;
  if (!ctx.context_present) {
    // 0x14448f091 test rax,rax; je 0x14448f0e9; xor al,al.
    result.execute_return = 0;
    result.context_missing = true;
    return result;
  }
  for (std::size_t i = 0; i < cmd.cases.size(); ++i) {
    const SwitchCaseView& case_view = cmd.cases[i];
    if (case_view.null_pointer) {
      // 0x14448f0b3 test rdi,rdi; je 0x14448f0e0 (next slot).
      continue;
    }
    ++result.cases_examined;
    ConditionProbeFn matcher_probe;
    if (probe) {
      matcher_probe = [&probe, i](std::size_t condition_index,
                                  VmHandlerContext& case_ctx) {
        return probe(i, condition_index, case_ctx);
      };
    } else {
      matcher_probe = [&case_view](std::size_t condition_index,
                                   VmHandlerContext&) {
        if (condition_index >= case_view.conditions.size()) {
          return ConditionProbe{false, false};
        }
        const ConditionSlot& slot = case_view.conditions[condition_index];
        return ConditionProbe{slot.value, slot.null_pointer};
      };
    }
    const SwitchCaseMatchResult match =
        cbs_switch_case_match(case_view.conditions, ctx, matcher_probe);
    result.conditions_processed += match.conditions_processed;
    result.condition_evaluations += match.condition_evaluations;
    if (match.return_value == 0) {
      // 0x14448f0d1 test al,al; je 0x14448f1a0 (mov al,1).
      result.aborted = true;
      result.frame_pushed = false;
      result.execute_return = 1;
      return result;
    }
    if (match.matched) {
      // 0x14448f0fe..0x14448f19b: reset SelectedCase, append the Case ptr,
      // resolve FName "SelectedCase" and frame_push(cmd, FName).
      const int case_id =
          case_view.case_id >= 0 ? case_view.case_id : static_cast<int>(i);
      result.selected_case_array.clear();
      result.selected_case_array.push_back(case_id);
      result.selected_case_index = static_cast<int>(i);
      result.selected_case_id = case_id;
      result.selected_case_commands = case_view.commands;
      result.pushed_fname = kSelectedCaseFName;
      result.pushed_fname_va = kSelectedCaseFNameVa;
      result.frame_pushed = true;
      result.execute_return = 1;
      return result;
    }
  }
  result.execute_return = 0;  // 0x14448f0e9 xor al,al
  return result;
}

// ---------------------------------------------------------------------------
// CBS_Command_CallFunction 0x14448da90
// ---------------------------------------------------------------------------
const char* call_argument_kind_name(CallArgumentKind kind) {
  switch (kind) {
    case CallArgumentKind::Bool:
      return "Bool";
    case CallArgumentKind::Number:
      return "Number";
    case CallArgumentKind::String:
      return "String";
    case CallArgumentKind::Identifier:
      return "Identifier";
  }
  return "Bool";
}

bool parse_call_argument_kind(std::string_view name, CallArgumentKind& out) {
  if (name == "Bool") {
    out = CallArgumentKind::Bool;
    return true;
  }
  if (name == "Number") {
    out = CallArgumentKind::Number;
    return true;
  }
  if (name == "String") {
    out = CallArgumentKind::String;
    return true;
  }
  if (name == "Identifier") {
    out = CallArgumentKind::Identifier;
    return true;
  }
  return false;
}

const char* call_param_type_name(CallParamType type) {
  switch (type) {
    case CallParamType::Other:
      return "Other";
    case CallParamType::Bool:
      return "Bool";
    case CallParamType::Int:
      return "Int";
    case CallParamType::UInt:
      return "UInt";
    case CallParamType::Float:
      return "Float";
    case CallParamType::Double:
      return "Double";
    case CallParamType::Name:
      return "Name";
    case CallParamType::String:
      return "String";
  }
  return "Other";
}

bool parse_call_param_type(std::string_view name, CallParamType& out) {
  if (name == "Other") {
    out = CallParamType::Other;
    return true;
  }
  if (name == "Bool") {
    out = CallParamType::Bool;
    return true;
  }
  if (name == "Int") {
    out = CallParamType::Int;
    return true;
  }
  if (name == "UInt") {
    out = CallParamType::UInt;
    return true;
  }
  if (name == "Float") {
    out = CallParamType::Float;
    return true;
  }
  if (name == "Double") {
    out = CallParamType::Double;
    return true;
  }
  if (name == "Name") {
    out = CallParamType::Name;
    return true;
  }
  if (name == "String") {
    out = CallParamType::String;
    return true;
  }
  return false;
}

bool cbs_call_param_collected(std::uint64_t property_flags) {
  // 0x14448dc03..0x14448dc1e:
  //   test al,al / jns next        -> bit7 clear: skip
  //   bt rax,0xa / jb next         -> bit10 set: skip
  //   bt rax,8 / jae collect       -> bit8 clear: collect
  //   bt rax,0x1b / jae next       -> bit27 clear: skip
  // collect iff bit7 set && bit10 clear && (!bit8 || bit27).
  if ((property_flags & flag_bit(7)) == 0) {
    return false;
  }
  if ((property_flags & flag_bit(10)) != 0) {
    return false;
  }
  if ((property_flags & flag_bit(8)) == 0) {
    return true;
  }
  return (property_flags & flag_bit(27)) != 0;
}

bool cbs_call_param_metadata_valid(const CallParamSpec& param) {
  if (!param.present) {
    return false;
  }
  const std::uint64_t flags = param.class_cast_flags;
  // 0x14448dca3..0x14448dce9: any of these bits passes the property without
  // the required-bit / owner-tag checks.
  if ((flags & (flag_bit(17) | flag_bit(24) | flag_bit(48) | flag_bit(14) |
                flag_bit(13) | flag_bit(30))) != 0) {
    return true;
  }
  // 0x14448dceb..0x14448dcf5: bit20 must be set else abort.
  if ((flags & flag_bit(20)) == 0) {
    return false;
  }
  // 0x14448dcfb..0x14448dd18: [prop+0x70] must equal 0x144385080(0).
  return param.owner_tag_matches;
}

bool cbs_call_param_destroyed_after_call(std::uint64_t property_flags) {
  // 0x14448dee7..0x14448df06: call slot+0x138 when bit7 set and bit36 clear.
  return (property_flags & flag_bit(7)) != 0 &&
         (property_flags & flag_bit(36)) == 0;
}

bool cbs_default_convert_call_argument(const CallArgument& arg,
                                       const CallParamSpec& param,
                                       std::vector<std::uint8_t>& buffer,
                                       std::size_t offset) {
  switch (param.type) {
    case CallParamType::Bool: {
      // 0x14448d429 cmp byte [arg], 0; jne fail; FString compare against
      // L"true" (0x14693a9f0) and L"false" (0x14693aa00).
      if (arg.kind != CallArgumentKind::Bool) {
        return false;
      }
      bool value = false;
      if (arg.text == "true") {
        value = true;
      } else if (arg.text == "false") {
        value = false;
      } else {
        return false;
      }
      return write_le(buffer, offset, value ? 1u : 0u, 1);
    }
    case CallParamType::Int: {
      if (arg.kind != CallArgumentKind::Number || arg.text.empty()) {
        return false;
      }
      std::string_view text = arg.text;
      bool negative = false;
      if (text.front() == '-') {
        negative = true;
        text.remove_prefix(1);
      }
      const std::uint64_t limit =
          negative ? 2147483648ULL : 2147483647ULL;
      std::uint64_t magnitude = 0;
      if (!parse_decimal_magnitude(text, limit, magnitude)) {
        return false;
      }
      std::int32_t value = 0;
      if (negative) {
        value = magnitude == 2147483648ULL
                    ? std::numeric_limits<std::int32_t>::min()
                    : -static_cast<std::int32_t>(magnitude);
      } else {
        value = static_cast<std::int32_t>(magnitude);
      }
      return write_le(buffer, offset, static_cast<std::uint32_t>(value), 4);
    }
    case CallParamType::UInt: {
      if (arg.kind != CallArgumentKind::Number || arg.text.empty()) {
        return false;
      }
      std::uint64_t magnitude = 0;
      if (!parse_decimal_magnitude(arg.text, 4294967295ULL, magnitude)) {
        return false;
      }
      return write_le(buffer, offset, magnitude, 4);
    }
    case CallParamType::Float: {
      if (arg.kind != CallArgumentKind::Number ||
          !is_decimal_float_text(arg.text)) {
        return false;
      }
      char* end = nullptr;
      const double parsed = std::strtod(arg.text.c_str(), &end);
      if (end != arg.text.c_str() + arg.text.size() ||
          !std::isfinite(parsed)) {
        return false;
      }
      const float value = static_cast<float>(parsed);
      if (!std::isfinite(value)) {
        return false;
      }
      std::uint32_t bits = 0;
      std::memcpy(&bits, &value, sizeof(bits));
      return write_le(buffer, offset, bits, 4);
    }
    case CallParamType::Double: {
      if (arg.kind != CallArgumentKind::Number ||
          !is_decimal_float_text(arg.text)) {
        return false;
      }
      char* end = nullptr;
      const double value = std::strtod(arg.text.c_str(), &end);
      if (end != arg.text.c_str() + arg.text.size() ||
          !std::isfinite(value)) {
        return false;
      }
      std::uint64_t bits = 0;
      std::memcpy(&bits, &value, sizeof(bits));
      return write_le(buffer, offset, bits, 8);
    }
    case CallParamType::Name:
    case CallParamType::String:
    case CallParamType::Other:
      // Reflection coercion for FString/FName/struct/object parameters in
      // 0x14448d3f0 is not modelled by the primitive binder; callers inject
      // CallFunctionEnvironment::convert_argument for those signatures.
      return false;
  }
  return false;
}

CallFunctionResult cbs_command_call_function_execute(
    const CallFunctionCommandView& cmd, const CallFunctionEnvironment& env) {
  CallFunctionResult result;
  result.function_name = cmd.function_name;
  result.arg_count = static_cast<int>(cmd.args.size());
  result.parms_size = env.function.parms_size;

  // 0x14448db73 cmp qword [r13+0x80], 0; je 0x14448df34.
  if (!cmd.function_name_nonzero) {
    result.function_name_nonzero = false;
    result.trace.push_back("function_name_none");
    result.execute_return = 0;
    return result;
  }
  result.function_name_nonzero = true;

  // 0x14448db8b call 0x144486a90(cmd,&out); test rax,rax; je cleanup.
  if (!env.active_context_resolved) {
    result.trace.push_back("active_context_null");
    return result;
  }
  result.active_context_resolved = true;

  // 0x14448db99..0x14448dbab weak pointer at active_context+0x80.
  if (!env.target_object_resolved) {
    result.trace.push_back("target_object_null");
    return result;
  }
  result.target_object_resolved = true;

  // 0x14448dbbb..0x14448dbc6 0x1414ca610(target, FunctionName).
  if (!env.function_found) {
    result.trace.push_back("function_not_found");
    return result;
  }
  result.function_found = true;

  const FunctionInfo& function = env.function;

  // Property collection loop 0x14448dbf5..0x14448dc65.
  std::vector<const CallParamSpec*> collected;
  collected.reserve(function.params.size());
  for (const CallParamSpec& param : function.params) {
    if (cbs_call_param_collected(param.property_flags)) {
      collected.push_back(&param);
    }
  }
  result.collected_param_count = static_cast<int>(collected.size());
  if (collected.size() != cmd.args.size()) {
    // 0x14448dc69 cmp eax, dword [r13+0x90]; jne 0x14448df26.
    result.param_count_match = false;
    result.trace.push_back("param_count_mismatch");
    return result;
  }
  result.param_count_match = true;

  // Metadata validation loop 0x14448dc76..0x14448dd25.
  for (std::size_t i = 0; i < collected.size(); ++i) {
    if (!cbs_call_param_metadata_valid(*collected[i])) {
      result.metadata_valid = false;
      result.invalid_param_index = static_cast<int>(i);
      result.trace.push_back("param_metadata_invalid");
      return result;
    }
  }
  result.metadata_valid = true;

  // 0x14448dd2b movzx edx, word [r15+0xb6]; test dx,dx; jne 0x14448dd50.
  if (function.parms_size == 0) {
    // 0x14448dd38..0x14448dd4b ProcessEvent(target, function, nullptr, nullptr)
    // then jmp 0x14448df26 (post-call destructor loop is skipped).
    result.process_event_invoked = true;
    result.process_event_received_buffer = false;
    result.trace.push_back("process_event_null_buffer");
    result.execute_return = 0;
    return result;
  }

  // 0x14448dd50..0x14448ddd2: stack buffer of ParmsSize bytes, memset 0.
  result.buffer_allocated = true;
  result.parameter_buffer.assign(function.parms_size, 0);

  // Default-initialisation loop 0x14448dddf..0x14448de68: iterates function
  // properties with bit7 (CPF_Parm) set; slot+0x150/memset abstracted through
  // CallParamSpec::default_bytes over the already-zeroed buffer.
  for (const CallParamSpec& param : function.params) {
    if (!param.present || param.default_bytes.empty()) {
      continue;
    }
    if ((param.property_flags & flag_bit(7)) == 0) {
      continue;
    }
    if (param.offset >= result.parameter_buffer.size()) {
      continue;
    }
    const std::size_t count =
        std::min(param.default_bytes.size(),
                 result.parameter_buffer.size() - param.offset);
    std::copy_n(param.default_bytes.begin(), count,
                result.parameter_buffer.begin() + param.offset);
  }
  result.defaults_initialized = true;

  // Argument bind loop 0x14448de68..0x14448dea3.
  for (std::size_t i = 0; i < collected.size(); ++i) {
    const CallParamSpec& param = *collected[i];
    const CallArgument& arg = cmd.args[i];
    bool ok = false;
    if (env.convert_argument) {
      ok = env.convert_argument(arg, param, result.parameter_buffer,
                                param.offset);
    } else {
      ok = cbs_default_convert_call_argument(arg, param,
                                             result.parameter_buffer,
                                             param.offset);
    }
    if (!ok) {
      // 0x14448de96 test al,al; je 0x14448deb8 (post-call cleanup loop).
      result.argument_conversion_ok = false;
      result.failed_argument_index = static_cast<int>(i);
      result.trace.push_back("argument_conversion_failed");
      break;
    }
  }

  if (result.argument_conversion_ok) {
    // 0x14448dea5..0x14448deb2 ProcessEvent(target, function, buffer, 0).
    result.process_event_invoked = true;
    result.process_event_received_buffer = true;
    result.trace.push_back("process_event_buffer");
  }

  // Post-call destructor loop 0x14448deb8..0x14448df24: runs after ProcessEvent
  // and also after an argument conversion failure (jump target is the loop).
  for (const CallParamSpec& param : function.params) {
    if (!param.present) {
      continue;
    }
    if (cbs_call_param_destroyed_after_call(param.property_flags)) {
      ++result.post_call_destroy_calls;
      result.post_call_destroyed_params.push_back(param.name);
    }
  }
  if (result.post_call_destroy_calls > 0) {
    result.trace.push_back("post_call_destroy");
  }

  // 0x14448df42 xor al,al (native function is void and returns 0 on all paths).
  result.execute_return = 0;
  return result;
}

// ---------------------------------------------------------------------------
// Shared no-op leaf 0x144480680
// ---------------------------------------------------------------------------
bool cbs_is_noop_command_class(std::string_view class_name) {
  return class_name == "CBS_Command_Comment" ||
         class_name == "CBS_Command_Label" ||
         class_name == "CBS_Command_Log";
}

std::uint8_t cbs_noop_execute() { return kCbsNoopExecuteReturn; }

}  // namespace recovered
}  // namespace story
}  // namespace dg
