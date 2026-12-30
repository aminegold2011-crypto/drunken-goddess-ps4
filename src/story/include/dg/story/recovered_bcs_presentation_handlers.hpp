// Recovered Execute semantics for 20 unique BCS_ChobiCommand_* presentation /
// UI / fade / effect / sublevel / stop-effect handlers (task p17, agent-10
// helper slice).  Every handler was disassembled from the original Windows UE
// 5.8 shipping executable
// (PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe, SHA256 9c657b78...5aa082).
// Four further presentation classes (SetScreenDark, ResetScreenDark,
// SetVignette, ResetVignette) are already modeled by agent-36 in
// recovered_bcs_state_handlers.
//
// Host convention for calls: arguments are emitted in Win64 register order
// (rcx, rdx, r8, r9), followed by meaningful XMM arguments (xmm0..xmm3), then
// explicit stack arguments.  Unused registers are omitted.  A LocalPtr
// denotes an address-only pointer argument; InlineBytes denotes a pointer to
// a by-value stack copy of 16/24 bytes; FieldPtr denotes `handle + offset`.
// Inline weak-object checks (the `weakarray.count / array[count-1] ==
// candidate+0x30` sequence) are exposed as weak_object_matches(target,
// candidate) with candidate==0 handled by the caller exactly as in the exe.
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

namespace dg {
namespace story {
namespace recovered_bcs_presentation {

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
  Handle,
  Command,
  CmdPtr,
  LocalPtr,
  U8,
  U32,
  I32,
  U64,
  F32,
  FName,
  StringLiteral,
  FieldPtr,   // u = handle, aux = offset
  Bytes,      // inline 16/24-byte struct copy (pointer argument)
};

struct Arg {
  ArgKind kind = ArgKind::Handle;
  uint64_t u = 0;
  uint32_t aux = 0;
  std::string text;
  std::array<uint8_t, 24> data{};
  uint32_t size = 0;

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
  static Arg field_ptr(Handle object, uint32_t offset);
  static Arg bytes(const uint8_t* data, uint32_t size);
};

struct Result {
  uint64_t u = 0;

  static Result from_handle(Handle value) { return {value}; }
  static Result from_bool(bool value) { return {value ? uint64_t{1} : uint64_t{0}}; }
  static Result from_u32(uint32_t value) { return {value}; }

  bool as_bool() const { return (u & 0xFFu) != 0; }
  Handle as_handle() const { return u; }
  uint32_t as_u32() const { return static_cast<uint32_t>(u); }
};

class Host {
 public:
  virtual ~Host() = default;
  virtual Result call(uint64_t va, const std::vector<Arg>& args) = 0;
  virtual Result virtual_call(Handle object, uint32_t vtable_slot,
                              const std::vector<Arg>& args) = 0;
  virtual Result virtual_call_on_command(const CommandBytes& cmd,
                                         uint32_t vtable_slot,
                                         const std::vector<Arg>& args) = 0;
  virtual bool weak_object_matches(Handle target, Handle candidate) = 0;
  virtual uint8_t load_u8(Handle object, uint32_t offset) = 0;
  virtual uint32_t load_u32(Handle object, uint32_t offset) = 0;
  virtual uint64_t load_u64(Handle object, uint32_t offset) = 0;
  virtual void store_u64(Handle object, uint32_t offset, uint64_t value) = 0;
  virtual uint32_t fname_flags(uint32_t index) = 0;
  virtual uint64_t stack_load_u64(uint32_t offset) = 0;
  virtual uint32_t stack_load_u32(uint32_t offset) = 0;
  virtual void stack_store_u32(uint32_t offset, uint32_t value) = 0;
  virtual uint64_t array_load_u64(Handle array, uint32_t index) = 0;
};

enum class ReturnContract : uint8_t {
  ConstantFalse,     // AL=0 on every path
  ConditionalYield,  // AL=1 only on the Wait/timer path (WhiteOut, SubLevel)
  DynamicBool,       // AL returned by an inner helper
};

struct HandlerInfo {
  const char* class_name;
  const char* short_name;
  const char* semantics_id;
  uint64_t execute_va;
  uint32_t execute_size;
  uint64_t ctor_va;
  ReturnContract return_contract;
};

// The 20 modeled handlers, sorted by class name.
const std::vector<HandlerInfo>& handlers();
const HandlerInfo* find_handler(std::string_view class_name);

// Writes recovered ctor defaults (zeroes the struct first, applies observed
// ctor stores, including base-ctor defaults).  False for unmodeled classes.
bool initialize_command(std::string_view class_name, CommandBytes& cmd);

struct ExecResult {
  bool found = false;
  bool modeled = true;
  bool yield = false;
};

ExecResult execute_handler(std::string_view class_name,
                           const CommandBytes& cmd, Host& host);

}  // namespace recovered_bcs_presentation
}  // namespace story
}  // namespace dg
