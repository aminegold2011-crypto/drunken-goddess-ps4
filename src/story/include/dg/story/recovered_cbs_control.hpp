// Recovered p09 CBS control-flow command semantics (task p17 helper slice, agent-5).
//
// Self-contained, host-testable encodings of the recovered native behaviour for
// the CBS control-flow built-ins and the shared no-op leaf that the clean-room
// host VM (src/story/src/vm.cpp) previously approximated with generic events:
//
//   * CBS_Command_If            Execute 0x14448e340 (236 bytes, ctor 0x14448e230)
//       Resolves the active VM context through the cmd+0x30 weak pointer. If the
//       weak pointer is null the handler returns 0 (AL=0) without pushing.
//       Otherwise it captures the context generation (ctx+0x114) and ANDs the
//       Conditions pointer array (cmd+0x80 Data / cmd+0x88 Num) through
//       cond_wrap 0x144486ff0. A null pointer slot passes without calling
//       cond_wrap; an empty Conditions array evaluates true. After every slot
//       (null or evaluated) it re-checks the generation and the state byte at
//       ctx+0x110; a generation change or state 3 (aborting) / 4 (stopped)
//       aborts immediately and returns 1 without pushing a frame. On a false
//       condition it stops and selects ElseCommands; on all true (or empty) it
//       selects ThenCommands. Selection resolves the FName through 0x141303e40
//       (ThenCommands at 0x14755c360, ElseCommands at 0x14755c370) and calls
//       frame_push 0x144486e60(cmd, FName). Execute always ends with AL=1 on
//       the resolved-context path (pushed or aborted).
//
//   * switch_case_match        0x14448e290 (163 bytes, callee of Switch)
//       Input: rcx = &Case->Conditions (TArray header: Data at [rcx], Num at
//       [rcx+8]), rdx = ctx, r8 = out bool pointer. Sets *out=1 up front,
//       captures ctx generation, iterates the pointer array calling cond_wrap
//       0x144486ff0 for each non-null condition (null slots pass). After every
//       slot it checks generation + state 3/4: on abort it returns AL=0 and
//       leaves *out untouched (still 1). A false condition sets *out=0 and
//       returns AL=1 immediately. If the loop is exhausted it returns AL=1
//       with *out=1. An empty Conditions array therefore matches (the
//       "default" case) without any abort-state check.
//
//   * CBS_Command_Switch        Execute 0x14448f070 (311 bytes, ctor 0x14448efe0)
//       Resolves the context through cmd+0x30; if null returns 0. Iterates the
//       Cases pointer array (cmd+0x80 / cmd+0x88); null case slots are skipped
//       (0x14448f0b3). For each non-null Case it calls switch_case_match on the
//       Case's Conditions array at case+0x80. If the matcher returns 0 (abort)
//       Switch returns 1 without pushing. If the matcher reports a match,
//       Switch resets SelectedCase (cmd+0x90 Data / +0x98 Num / +0x9c Max),
//       appends the Case pointer, resolves FName SelectedCase (0x147560508) and
//       calls frame_push 0x144486e60(cmd, FName), returning 1. First match wins;
//       if no case matches it returns 0 (no push). The selected Case executes
//       through the shared Case handler 0x14448e150 (agent-27 slice).
//
//   * CBS_Command_CallFunction  Execute 0x14448da90 (1245 bytes, ctor 0x14448d3a0)
//       Always returns AL=0 (0x14448df42 xor al,al) so the pump completes the
//       command synchronously and runs post_exec. Control flow:
//         - ctor zeroes FunctionName (FName at cmd+0x80) and the Args array
//           (cmd+0x88 Data / cmd+0x90 Num / cmd+0x94 Max); all 13 corpus
//           exports omit Args and only carry FunctionName.
//         - FunctionName == 0 (NAME_None) -> cleanup/return 0, no ProcessEvent.
//         - resolve active context via 0x144486a90(cmd,&out); null -> return 0.
//         - resolve weak pointer at active_context+0x80 via 0x141504aa0;
//           null -> return 0.
//         - find UFunction by FunctionName via 0x1414ca610(target, FName);
//           null -> return 0.
//         - iterate UFunction properties; collect those passing the flag filter
//           at 0x14448dc03..0x14448dc1e: collect iff flags bit7 is set, bit10
//           is clear, and (bit8 is clear OR bit27 is set). The collected count
//           must equal Args.Num (cmd+0x90) else return 0.
//         - validate every collected property (0x14448dc90..0x14448dd25):
//           non-null; property class flags bit17/24/48/14/13/30 skip the
//           remaining checks; otherwise bit20 must be set and the owner-tag
//           comparison at [prop+0x70] vs 0x144385080(0) must pass (pass iff
//           both are null or both are equal). Failure -> return 0.
//         - if UFunction ParmsSize word at UFunction+0xb6 == 0: call ProcessEvent
//           through target vtable slot 74 (+0x250) with a null buffer and jump
//           straight to cleanup (no post-call property destructor loop).
//         - else zero a stack buffer of ParmsSize bytes, default-initialise
//           properties (flags bit7 set), then for each collected property i
//           call 0x14448d3f0(Args[i], prop_i, buffer + prop_i.offset+0x44).
//           A conversion failure skips ProcessEvent but still runs the
//           post-call property cleanup loop.
//         - ProcessEvent via target vtable +0x250 with the buffer.
//         - post-call loop over UFunction properties: for flags with bit7 set
//           and bit36 clear call property vtable slot +0x138(prop, buffer+off).
//         - free temporaries; return 0.
//       The 0x14448d3f0 reflection argument converter is ~1.6 KB; this host
//       module implements the primitive Bool (kind 0, FString "true"/"false")
//       and Number (kind 1, decimal text) bindings and rejects other kinds
//       unless the caller supplies CallFunctionEnvironment::convert_argument.
//
//   * CBS_Command_Comment / Label / Log
//       Share the 3-byte leaf Execute 0x144480680: "xor al,al; ret" (returns
//       false so the pump runs post_exec 0x14448a1d0 and completes the command
//       immediately). No fields are read. Log's decoded event_kind is only a
//       schema annotation; the native Execute does nothing.
//
// Evidence: analysis/gameplay/eventscript_vm_recovered.json (p09 contract),
// docs/gameplay/eventscript_vm_recovered.md, and direct Capstone disassembly of
// PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe (image base 0x140000000).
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

namespace dg {
namespace story {
namespace recovered {

// ===========================================================================
// Exe addresses and recovered constants (image base 0x140000000)
// ===========================================================================
inline constexpr std::uint64_t kCbsConditionWrapVa = 0x144486ff0;
inline constexpr std::uint64_t kCbsContextHelperVa = 0x144486a90;
inline constexpr std::uint64_t kCbsFramePushVa = 0x144486e60;
inline constexpr std::uint64_t kCbsContextResolveWeakPtrVa = 0x141504aa0;
inline constexpr std::uint64_t kCbsFNameResolveVa = 0x141303e40;
inline constexpr std::uint64_t kCbsFindFunctionVa = 0x1414ca610;
inline constexpr std::uint64_t kCbsProcessEventSlotOffset = 0x250;

inline constexpr std::uint64_t kCbsIfExecuteVa = 0x14448e340;
inline constexpr std::size_t kCbsIfExecuteSize = 236;
inline constexpr std::uint64_t kCbsIfCtorVa = 0x14448e230;
inline constexpr std::uint64_t kCbsIfVtableVa = 0x1475634f0;

inline constexpr std::uint64_t kSwitchCaseMatchVa = 0x14448e290;
inline constexpr std::size_t kSwitchCaseMatchSize = 163;

inline constexpr std::uint64_t kCbsSwitchExecuteVa = 0x14448f070;
inline constexpr std::size_t kCbsSwitchExecuteSize = 311;
inline constexpr std::uint64_t kCbsSwitchCtorVa = 0x14448efe0;
inline constexpr std::uint64_t kCbsSwitchVtableVa = 0x147564718;

inline constexpr std::uint64_t kCbsCallFunctionExecuteVa = 0x14448da90;
inline constexpr std::size_t kCbsCallFunctionExecuteSize = 1245;
inline constexpr std::uint64_t kCbsCallFunctionCtorVa = 0x14448d3a0;
inline constexpr std::uint64_t kCbsCallFunctionVtableVa = 0x1475628b8;
inline constexpr std::uint64_t kCbsCallArgumentConvertVa = 0x14448d3f0;

inline constexpr std::uint64_t kCbsNoopExecuteVa = 0x144480680;
inline constexpr std::size_t kCbsNoopExecuteSize = 3;
inline constexpr std::uint8_t kCbsNoopExecuteReturn = 0;

// FName string literals resolved through 0x141303e40 (bytes verified in .rdata).
inline constexpr std::uint64_t kThenCommandsFNameVa = 0x14755c360;
inline constexpr std::uint64_t kElseCommandsFNameVa = 0x14755c370;
inline constexpr std::uint64_t kSelectedCaseFNameVa = 0x147560508;
inline constexpr const char* kThenCommandsFName = "ThenCommands";
inline constexpr const char* kElseCommandsFName = "ElseCommands";
inline constexpr const char* kSelectedCaseFName = "SelectedCase";

// Native field offsets (x64 shipping build).
inline constexpr std::size_t kCbsContextWeakPtrOffset = 0x30;
inline constexpr std::size_t kCbsIfConditionsOffset = 0x80;
inline constexpr std::size_t kCbsIfConditionsNumOffset = 0x88;
inline constexpr std::size_t kCbsIfThenCommandsOffset = 0x90;
inline constexpr std::size_t kCbsIfElseCommandsOffset = 0xa0;
inline constexpr std::size_t kCbsSwitchCasesOffset = 0x80;
inline constexpr std::size_t kCbsSwitchCasesNumOffset = 0x88;
inline constexpr std::size_t kCbsSwitchSelectedCaseOffset = 0x90;
inline constexpr std::size_t kCbsSwitchSelectedCaseNumOffset = 0x98;
inline constexpr std::size_t kCbsSwitchSelectedCaseMaxOffset = 0x9c;
inline constexpr std::size_t kCbsCaseConditionsOffset = 0x80;
inline constexpr std::size_t kCbsCallFunctionNameOffset = 0x80;
inline constexpr std::size_t kCbsCallFunctionArgsOffset = 0x88;
inline constexpr std::size_t kCbsCallFunctionArgsNumOffset = 0x90;
inline constexpr std::size_t kCbsCallFunctionArgsMaxOffset = 0x94;
inline constexpr std::size_t kCbsCallArgumentKindOffset = 0x00;
inline constexpr std::size_t kCbsCallArgumentTextOffset = 0x08;
inline constexpr std::size_t kCbsCallArgumentTextNumOffset = 0x10;
inline constexpr std::size_t kCbsCallArgumentSize = 0x18;
inline constexpr std::size_t kCbsFunctionParmsSizeOffset = 0xb6;
inline constexpr std::size_t kCbsPropertyFlagsOffset = 0x38;
inline constexpr std::size_t kCbsPropertyOffsetInternalOffset = 0x44;
inline constexpr std::size_t kCbsPropertyOwnerTagOffset = 0x70;

// Context state byte at ctx+0x110. Values 3 and 4 are the aborting/stopped
// states checked by If (0x14448e3b8) and switch_case_match (0x14448e2ee).
enum class VmStateByte : std::uint8_t {
  Idle = 0,
  Active = 1,
  Waiting = 2,
  Aborting = 3,
  Stopped = 4,
};

const char* vm_state_byte_name(VmStateByte state);

// Virtual VM context seen by these handlers.
struct VmHandlerContext {
  VmStateByte state = VmStateByte::Active;  // ctx+0x110 byte
  std::int32_t generation = 0;              // ctx+0x114 dword
  // cmd+0x30 weak pointer resolves through 0x141504aa0. If null, If and Switch
  // return 0 without pushing; switch_case_match takes ctx directly and never
  // performs this check itself.
  bool context_present = true;

  bool in_abort_state() const {
    return state == VmStateByte::Aborting || state == VmStateByte::Stopped;
  }
};

// ===========================================================================
// Condition pointer array slots and probe callback
// ===========================================================================
// Native TArray<UObject*> entries are condition object pointers. A null pointer
// slot is treated as passing (true) by both If (0x14448e39b) and the switch
// case matcher (0x14448e2d3); the native code still runs the generation/state
// abort check after a null slot because the null path joins the abort check
// before the loop-continue test.
struct ConditionSlot {
  bool null_pointer = false;
  // Result of cond_wrap 0x144486ff0 (cond_eval 0x144480730 XOR bNegate at
  // cond+0x28). Ignored when null_pointer is true.
  bool value = true;
};

// Result returned by a probe for one condition slot.
struct ConditionProbe {
  bool value = true;          // cond_wrap result (already XORed with bNegate)
  bool null_pointer = false;  // slot holds a null UObject pointer
};

// Probes one entry of a condition pointer array. The callback may mutate `ctx`
// (generation / state) to model an abort raised during condition evaluation;
// the handlers re-check ctx exactly where the native code does.
using ConditionProbeFn =
    std::function<ConditionProbe(std::size_t index, VmHandlerContext& ctx)>;

// Convenience probe backed by a static slot vector (null slots never reach it
// because the handlers short-circuit them before calling the probe).
ConditionProbeFn static_condition_probe(std::vector<ConditionSlot> slots);

// ===========================================================================
// switch_case_match 0x14448e290
// ===========================================================================
struct SwitchCaseMatchResult {
  std::uint8_t return_value = 1;  // AL: 1 completed, 0 aborted
  // Raw *out byte written by the matcher: true initially, false when a
  // condition evaluates false, untouched (true) when aborted.
  bool out_flag = true;
  // Semantic match used by Switch: return_value == 1 && out_flag.
  bool matched = false;
  bool aborted = false;
  std::size_t conditions_processed = 0;   // slots visited (incl. null slots)
  std::size_t condition_evaluations = 0;  // cond_wrap calls (non-null slots)
};

SwitchCaseMatchResult cbs_switch_case_match(const std::vector<ConditionSlot>& conditions,
                                            VmHandlerContext& ctx,
                                            const ConditionProbeFn& probe);

// ===========================================================================
// CBS_Command_If 0x14448e340
// ===========================================================================
enum class IfBranch : std::uint8_t {
  None = 0,
  ThenCommands = 1,
  ElseCommands = 2,
};

const char* if_branch_name(IfBranch branch);
const char* if_branch_fname(IfBranch branch);
std::uint64_t if_branch_fname_va(IfBranch branch);

struct IfCommandView {
  // Conditions pointer array (cmd+0x80 Data, cmd+0x88 Num).
  std::vector<ConditionSlot> conditions;
  // Diagnostics only: counts of resolved Then/Else command arrays. The native
  // handler never reads those arrays directly; it resolves the FName and calls
  // frame_push, which looks up the property array on the command object. 43 of
  // 71 corpus If exports omit ElseCommands entirely and the branch still pushes
  // FName "ElseCommands" (resolving to the ctor-empty array).
  int then_command_count = 0;
  int else_command_count = 0;
  bool has_else_property = false;
};

struct IfResult {
  std::uint8_t execute_return = 0;  // AL
  bool frame_pushed = false;
  IfBranch branch = IfBranch::None;
  const char* pushed_fname = "";
  std::uint64_t pushed_fname_va = 0;
  bool aborted = false;
  bool context_missing = false;
  std::size_t conditions_processed = 0;
  std::size_t condition_evaluations = 0;
};

IfResult cbs_command_if_execute(const IfCommandView& cmd, VmHandlerContext& ctx,
                                const ConditionProbeFn& probe);

// ===========================================================================
// CBS_Command_Switch 0x14448f070
// ===========================================================================
struct SwitchCaseView {
  int case_id = -1;          // decoded export index (diagnostic)
  std::string name;          // decoded export name (diagnostic)
  bool null_pointer = false; // null slot in Cases array -> skipped at 0x14448f0b3
  // Case Conditions pointer array (case+0x80). Empty => default match.
  std::vector<ConditionSlot> conditions;
  // Case Commands array as class names (diagnostic / trace). The Case handler
  // itself is the shared leaf 0x14448e150 (agent-27 slice).
  std::vector<std::string> commands;
};

struct SwitchCommandView {
  // Cases pointer array (cmd+0x80 Data, cmd+0x88 Num).
  std::vector<SwitchCaseView> cases;
};

// Probe for one slot of one case's Conditions array. May mutate `ctx`.
using SwitchConditionProbeFn =
    std::function<ConditionProbe(std::size_t case_index, std::size_t condition_index,
                                 VmHandlerContext& ctx)>;

struct SwitchResult {
  std::uint8_t execute_return = 0;  // AL
  bool frame_pushed = false;
  bool aborted = false;        // matcher returned 0 -> handler returned 1, no push
  bool context_missing = false;
  int selected_case_index = -1;  // index into SwitchCommandView::cases
  int selected_case_id = -1;
  // SelectedCase TArray (cmd+0x90/+0x98/+0x9c) after reset+append: 0 or 1 ids.
  std::vector<int> selected_case_array;
  std::vector<std::string> selected_case_commands;
  const char* pushed_fname = "";       // "SelectedCase" when pushed
  std::uint64_t pushed_fname_va = 0;   // 0x147560508
  std::size_t cases_examined = 0;       // non-null cases passed to matcher
  std::size_t conditions_processed = 0;
  std::size_t condition_evaluations = 0;
};

SwitchResult cbs_command_switch_execute(const SwitchCommandView& cmd,
                                        VmHandlerContext& ctx,
                                        const SwitchConditionProbeFn& probe);

// ===========================================================================
// CBS_Command_CallFunction 0x14448da90
// ===========================================================================
// ECBS_CallArgumentKind (event_command_schema.json): 0 Bool, 1 Number,
// 2 String, 3 Identifier. CBS_CallArgument is 24 bytes:
//   +0x00 Kind (byte enum), +0x08 Text (FString: +8 Data, +0x10 Num).
enum class CallArgumentKind : std::uint8_t {
  Bool = 0,
  Number = 1,
  String = 2,
  Identifier = 3,
};

const char* call_argument_kind_name(CallArgumentKind kind);
bool parse_call_argument_kind(std::string_view name, CallArgumentKind& out);

struct CallArgument {
  CallArgumentKind kind = CallArgumentKind::Bool;
  std::string text;
};

// Host classification of the FProperty type used by the primitive binder
// (see CallParamSpec::type).
enum class CallParamType : std::uint8_t {
  Other = 0,
  Bool,
  Int,
  UInt,
  Float,
  Double,
  Name,
  String,
};

const char* call_param_type_name(CallParamType type);
bool parse_call_param_type(std::string_view name, CallParamType& out);

struct CallParamSpec {
  std::string name;  // diagnostic only
  // Native property pointer non-null. A null property fails metadata validation.
  bool present = true;
  std::uint32_t offset = 0;  // prop+0x44 (offset into the parms buffer)
  // FProperty flags at prop+0x38. CPF_Parm is bit 7 (0x80); corpus UFUNCTION
  // properties are expected to carry it.
  std::uint64_t property_flags = 0x80;
  // 32-bit field at [prop+8]+0x20 plus byte [prop+8]+0x26 bit 0 (bit 48).
  // Bits checked by the collection filter and metadata validator.
  std::uint64_t class_cast_flags = 0;
  // [prop+0x70] == 0x144385080(0). 0x144385080 is not modelled natively; the
  // caller supplies the comparison outcome.
  bool owner_tag_matches = true;
  CallParamType type = CallParamType::Other;
  // Bytes default-initialised into the parms buffer at `offset` before argument
  // binding (abstracts the 0x14448de10..0x14448de4e default-copy loop:
  // memset for bit9-set/other properties and property vtable +0x150 otherwise).
  // Empty => leave zeroed. Applied only for properties with bit7 (0x80) set.
  std::vector<std::uint8_t> default_bytes;
};

// UFunction metadata (r15 in 0x14448da90).
struct FunctionInfo {
  std::string name;  // diagnostic
  // Word at UFunction+0xb6. Zero => ProcessEvent called with a null parms buffer
  // and the post-call property destructor loop is skipped.
  std::uint16_t parms_size = 0;
  // UFunction properties in linked-list iteration order.
  std::vector<CallParamSpec> params;
};

struct CallFunctionCommandView {
  // cmd+0x80 FName raw != 0. The ctor 0x14448d3a0 zeroes FunctionName so the
  // default is NAME_None (0) and CallFunction then completes with no effect.
  bool function_name_nonzero = true;
  std::string function_name;
  // Args TArray (cmd+0x88 Data / cmd+0x90 Num); each element is 24 bytes.
  std::vector<CallArgument> args;
};

struct CallFunctionEnvironment {
  // 0x144486a90(cmd,&out) returned non-null.
  bool active_context_resolved = true;
  // Weak pointer at active_context+0x80 (0x141504aa0) resolved non-null.
  bool target_object_resolved = true;
  // 0x1414ca610(target, FunctionName) returned non-null UFunction.
  bool function_found = true;
  FunctionInfo function;
  // Optional override for 0x14448d3f0(arg, prop, buffer+offset). Returning
  // false makes the handler skip ProcessEvent. When empty the built-in
  // primitive binder cbs_default_convert_call_argument is used.
  std::function<bool(const CallArgument&, const CallParamSpec&,
                     std::vector<std::uint8_t>&, std::size_t)>
      convert_argument;
};

struct CallFunctionResult {
  std::uint8_t execute_return = 0;  // always 0 (void native function)
  bool function_name_nonzero = false;
  bool active_context_resolved = false;
  bool target_object_resolved = false;
  bool function_found = false;
  int collected_param_count = 0;
  int arg_count = 0;
  bool param_count_match = false;
  bool metadata_valid = false;
  int invalid_param_index = -1;
  bool buffer_allocated = false;
  std::size_t parms_size = 0;
  std::vector<std::uint8_t> parameter_buffer;
  bool defaults_initialized = false;
  bool argument_conversion_ok = true;
  int failed_argument_index = -1;
  bool process_event_invoked = false;
  bool process_event_received_buffer = false;
  int post_call_destroy_calls = 0;
  std::vector<std::string> post_call_destroyed_params;
  std::string function_name;
  std::vector<std::string> trace;  // ordered handler decisions
};

CallFunctionResult cbs_command_call_function_execute(
    const CallFunctionCommandView& cmd, const CallFunctionEnvironment& env);

// Recovered property-flag predicates from 0x14448da90.
// Collection filter (0x14448dc03..0x14448dc1e): collected iff flags bit7 is
// set, bit10 is clear, and either bit8 is clear or bit27 is set.
bool cbs_call_param_collected(std::uint64_t property_flags);
// Metadata validator for one collected property (0x14448dc90..0x14448dd25).
bool cbs_call_param_metadata_valid(const CallParamSpec& param);
// Post-call destructor selector (0x14448dee7..0x14448df06): bit7 set and
// bit36 clear.
bool cbs_call_param_destroyed_after_call(std::uint64_t property_flags);

// Built-in primitive argument binder for 0x14448d3f0. Supports Bool params
// (kind Bool, text exactly "true" or "false" — literals verified at
// 0x14693a9f0 / 0x14693aa00) and Int/UInt/Float/Double params (kind Number,
// decimal text). Other parameter types/kinds return false; inject
// CallFunctionEnvironment::convert_argument for them.
bool cbs_default_convert_call_argument(const CallArgument& arg,
                                       const CallParamSpec& param,
                                       std::vector<std::uint8_t>& buffer,
                                       std::size_t offset);

// ===========================================================================
// CBS_Command_Comment / Label / Log shared no-op leaf 0x144480680
// ===========================================================================
// "xor al,al; ret": returns false (0) so the pump calls post_exec 0x14448a1d0.
bool cbs_is_noop_command_class(std::string_view class_name);
std::uint8_t cbs_noop_execute();

}  // namespace recovered
}  // namespace story
}  // namespace dg
