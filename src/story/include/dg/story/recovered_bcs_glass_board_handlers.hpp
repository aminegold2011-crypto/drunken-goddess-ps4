// Recovered Execute semantics for 9 glass/board BCS_ChobiCommand_* handlers
// (task p17, agent-18 helper slice).  Every handler below was disassembled
// from the original Windows UE 5.8 shipping executable
// (PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe, SHA256
// 9c657b78...5aa082) and is independently re-verified by
// tools/gameplay/p17_agent18_glass_board_probe.py.
//
// Slice:
//   AddGlass, ArrangeGlassesSymmetric, BreakAllGlasses, RemoveAllGlasses,
//   SetGlassLabel, HideBoard, ShowBoard, CountUpFamAlcoholMax,
//   ShowBoardPlayerAlcoholMaxPreview.
//
// The Host interface models the exact original calls/accesses made by Execute:
//   call(va, args)                    direct `call rel32` in the shipping exe
//   call_with_context(va, args, cmd)  direct call with a CommandBytes out-param
//                                     (0x144e17910 writes *cmd+0xd0 / *cmd+0xd4)
//   virtual_call(obj, slot, args)     `call [obj_vtable + slot]`
//   virtual_call_on_command(cmd, slot, args)
//                                     `call [cmd_vtable + slot]` (0x170 / 0x2e8);
//                                     slot 0x2e8 helper 0x144d697b0 writes the
//                                     out i32s at cmd+0xec and cmd+0xf0
//   global_retain_gate()             byte at 0x1489189c0 guarding GC retain
//   weak_object_valid(obj)           inline weak-object-array validity check:
//                                     global[0x14891bb08/0x14891bb00] lookup of
//                                     obj+0xc, flags = (entry64 >> 32),
//                                     valid iff (flags & 0x10200000) == 0
//   load_u8/u32/u64/f64              inline field reads on host objects
//   store_u64/store_f64              inline field writes on host objects
//
// Direct command-field writes (cmd+0xd0/0xd4/0xd8/0xdc/0xe0/0xe8/0xec/0xf0/
// 0xf4/0xf8/0x100 and 0xb8/0xc0) mutate the CommandBytes supplied to
// execute_handler; the probe's vectors carry an explicit `cmd_writes` list.
//
// Stack-scope destruction of the BreakAllGlasses spawn-parameter temporary
// ([rbp+0x70] branch at 0x144d6d2d2) is an engine-local teardown with no game
// state effect and is documented but not modeled as a Host interaction.
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

namespace dg {
namespace story {
namespace recovered_bcs_glass_board {

// Raw command-object bytes (offsets 0x00..0x11F).  Execute reads fields at
// 0x98..0xc0 and writes CountUpFamAlcoholMax fields up to 0x100..0x107.
struct CommandBytes {
  static constexpr std::size_t kSize = 0x120;
  std::array<uint8_t, kSize> bytes{};

  uint8_t u8(std::size_t offset) const;
  uint32_t u32(std::size_t offset) const;
  int32_t i32(std::size_t offset) const;
  uint64_t u64(std::size_t offset) const;
  float f32(std::size_t offset) const;
  double f64(std::size_t offset) const;

  void set_u8(std::size_t offset, uint8_t value);
  void set_u32(std::size_t offset, uint32_t value);
  void set_i32(std::size_t offset, int32_t value);
  void set_u64(std::size_t offset, uint64_t value);
  void set_f32(std::size_t offset, float value);
  void set_f64(std::size_t offset, double value);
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
  StringLiteral,  // NUL-terminated ASCII/UTF-16 literal at VA u; text decoded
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
  // Direct call that receives a CommandBytes out-parameter.  Only
  // 0x144e17910 uses this path (it writes the resolved [min,max] pair).
  virtual Result call_with_context(uint64_t va, const std::vector<Arg>& args,
                                   CommandBytes& cmd) {
    (void)cmd;
    return call(va, args);
  }
  virtual Result virtual_call(Handle object, uint32_t vtable_slot,
                              const std::vector<Arg>& args) = 0;
  virtual Result virtual_call_on_command(CommandBytes& cmd,
                                         uint32_t vtable_slot,
                                         const std::vector<Arg>& args) = 0;
  virtual bool global_retain_gate() = 0;
  virtual bool weak_object_valid(Handle object) = 0;
  virtual uint8_t load_u8(Handle object, uint32_t offset) = 0;
  virtual uint32_t load_u32(Handle object, uint32_t offset) = 0;
  virtual uint64_t load_u64(Handle object, uint32_t offset) = 0;
  virtual double load_f64(Handle object, uint32_t offset) = 0;
  virtual void store_u64(Handle object, uint32_t offset, uint64_t value) = 0;
  virtual void store_f64(Handle object, uint32_t offset, double value) = 0;
};

enum class ReturnContract : uint8_t {
  ConstantFalse,     // AL=0 on every return path -> synchronous completion
  ConditionalYield,  // AL=1 after arming the wait timer and starting tick
};

struct HandlerInfo {
  const char* class_name;
  const char* short_name;
  const char* semantics_id;
  uint64_t execute_va;
  uint32_t execute_size;  // CFG-verified Execute extent
  uint64_t ctor_va;
  ReturnContract return_contract;
};

// The 9 modeled handlers, sorted by class name.
const std::vector<HandlerInfo>& handlers();
const HandlerInfo* find_handler(std::string_view class_name);

// Writes recovered ctor defaults for a modeled command (zeroes all bytes
// first, then applies the initial field stores observed in ctor_va, including
// the inline empty-instanced-struct/FText helper effects).  Returns false for
// unknown classes without modifying `cmd`.
bool initialize_command(std::string_view class_name, CommandBytes& cmd);

struct ExecResult {
  bool found = false;    // class is in the modeled handler table
  bool modeled = true;   // always true when found
  bool yield = false;    // AL returned by Execute (nonzero => VM waits/yields)
};

// Dispatches to the exact recovered Execute semantics and applies direct
// command-object writes to `cmd`.  For unknown classes returns
// {found=false, modeled=false, yield=false} without touching host or cmd.
ExecResult execute_handler(std::string_view class_name, CommandBytes& cmd,
                           Host& host);

}  // namespace recovered_bcs_glass_board
}  // namespace story
}  // namespace dg
