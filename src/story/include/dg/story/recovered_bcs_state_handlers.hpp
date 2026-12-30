// Recovered Execute semantics for 33 remaining BCS_ChobiCommand_* state
// handlers (task p17, agent-36 slice).  Every handler below was disassembled
// from the original Windows UE 5.8 shipping executable
// (PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe, SHA256 9c657b78...5aa082).
// The remaining 95 BCS commands left after agent-39's 29 are catalogued in
// analysis/gameplay/p17_agent36_bcs_state_handlers.json (modeled=false); this
// module deliberately does not fake their semantics.
//
// The Host interface models the exact original calls/accesses made by Execute:
//   call(va, args)                 direct `call rel32` in the shipping exe
//   virtual_call(obj, slot, args)  `call [obj_vtable + slot]`
//   virtual_call_on_command(cmd, slot)  `call [cmd_vtable + slot]` (slot 0x170)
//   weak_object_matches(t, c)      inline weak-object-array alive check
//   load_u8/load_u32/load_u64      inline field reads on host objects
//   store_u8/store_f32             inline field writes on host objects
//
// Command field offsets are those of the native BCS_ChobiCommand_* layout
// (schema-confirmed in analysis/gameplay/eventscript_vm_recovered.json).
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

namespace dg {
namespace story {
namespace recovered_bcs_state {

// Raw command-object bytes (offsets 0x00..0xFF).  Execute reads only fields at
// offsets >= 0x98; Initialize writes the recovered ctor defaults there.
struct CommandBytes {
  static constexpr std::size_t kSize = 0x100;
  std::array<uint8_t, kSize> bytes{};

  uint8_t u8(std::size_t offset) const;
  uint32_t u32(std::size_t offset) const;
  int32_t i32(std::size_t offset) const;
  uint64_t u64(std::size_t offset) const;
  float f32(std::size_t offset) const;

  void set_u8(std::size_t offset, uint8_t value);
  void set_u32(std::size_t offset, uint32_t value);
  void set_i32(std::size_t offset, int32_t value);
  void set_u64(std::size_t offset, uint64_t value);
  void set_f32(std::size_t offset, float value);
  void write_zero(std::size_t offset, std::size_t count);
};

using Handle = uint64_t;
constexpr Handle kNull = 0;

enum class ArgKind : uint8_t {
  Handle,         // opaque pointer/handle returned by/for a host object
  Command,        // command `this` pointer (rcx)
  CmdPtr,         // lea rdx, [cmd + aux]  (u = offset)
  LocalPtr,       // lea rcx/rdx, [rsp + aux] (u = stack offset after prologue)
  U8,
  U32,
  I32,
  U64,
  F32,            // u holds IEEE-754 bits
  FName,          // 64-bit FName value (u)
  StringLiteral,  // UTF-16 string literal at VA u; text is the decoded string
};

struct Arg {
  ArgKind kind = ArgKind::Handle;
  uint64_t u = 0;
  uint32_t aux = 0;
  std::string text;

  static Arg handle(Handle value);
  static Arg command();
  static Arg cmd_ptr(uint32_t offset);
  static Arg local_ptr(uint32_t offset);
  static Arg u8(uint8_t value);
  static Arg u32(uint32_t value);
  static Arg i32(int32_t value);
  static Arg u64(uint64_t value);
  static Arg f32(float value);
  static Arg fname(uint64_t value);
  static Arg string_literal(uint64_t va, std::string_view value);
};

// Return register value (RAX / AL).  Boolean results are in the low byte.
struct Result {
  uint64_t u = 0;

  static Result from_handle(Handle value) { return {value}; }
  static Result from_bool(bool value) { return {value ? uint64_t{1} : uint64_t{0}}; }
  static Result from_u32(uint32_t value) { return {value}; }

  bool as_bool() const { return (u & 0xFFu) != 0; }
  Handle as_handle() const { return u; }
  uint32_t as_u32() const { return static_cast<uint32_t>(u); }
  int32_t as_i32() const { return static_cast<int32_t>(u); }
};

class Host {
 public:
  virtual ~Host() = default;
  virtual Result call(uint64_t va, const std::vector<Arg>& args) = 0;
  virtual Result virtual_call(Handle object, uint32_t vtable_slot,
                              const std::vector<Arg>& args) = 0;
  virtual Result virtual_call_on_command(const CommandBytes& cmd,
                                         uint32_t vtable_slot) = 0;
  virtual bool weak_object_matches(Handle target, Handle candidate) = 0;
  virtual uint8_t load_u8(Handle object, uint32_t offset) = 0;
  virtual uint32_t load_u32(Handle object, uint32_t offset) = 0;
  virtual uint64_t load_u64(Handle object, uint32_t offset) = 0;
  virtual void store_u8(Handle object, uint32_t offset, uint8_t value) = 0;
  virtual void store_f32(Handle object, uint32_t offset, float value) = 0;
};

enum class ReturnContract : uint8_t {
  ConstantFalse,     // AL=0 on every return path -> synchronous completion
  ConditionalYield,  // AL=1 only when Wait is set and Duration > 0 (after the
                     // host effect/timer call), otherwise AL=0
  DynamicBool,       // AL returned by an inner helper (StartComicNoSkip)
};

struct HandlerInfo {
  const char* class_name;
  const char* short_name;
  const char* semantics_id;
  uint64_t execute_va;
  uint32_t execute_size;  // CFG-verified Execute extent (not p09's overshoot)
  uint64_t ctor_va;
  ReturnContract return_contract;
};

// The 33 modeled handlers, sorted by class name.
const std::vector<HandlerInfo>& handlers();
const HandlerInfo* find_handler(std::string_view class_name);

// Writes recovered ctor defaults for a modeled command (zeroes all bytes
// first, then applies the explicit stores observed in ctor_va).  Returns false
// for unknown/unmodeled classes without modifying `cmd`.
bool initialize_command(std::string_view class_name, CommandBytes& cmd);

struct ExecResult {
  bool found = false;    // class is in the modeled handler table
  bool modeled = true;   // always true when found
  bool yield = false;    // AL returned by Execute (nonzero => VM waits/yields)
};

// Dispatches to the exact recovered Execute semantics.  For unknown classes
// returns {found=false, modeled=false, yield=false} without touching the host.
ExecResult execute_handler(std::string_view class_name,
                           const CommandBytes& cmd, Host& host);

}  // namespace recovered_bcs_state
}  // namespace story
}  // namespace dg
