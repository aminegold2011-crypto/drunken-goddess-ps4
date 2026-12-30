// Recovered UE 5.8 UINavPCComponent chain-navigation repeat timer.
//
// Source of truth (p11 / p46, confirmed_exe):
//   UINavPCComponent ctor 0x144ca7090:
//     +0x37a bChainNavigation         = true  (mov byte [rbx+0x37a],1)
//     +0x37c InputHeldWaitTime        = 0.5f  (mov dword [rbx+0x37c],0x3f000000)
//     +0x380 NavigationChainFrequency = 0.15f (mov dword [rbx+0x380],0x3e19999a)
//   UINavPCComponent::Tick 0x144cb3780, chain block 0x144cb37a9-0x144cb3993:
//     +0x110 u8 state (0 idle, 1 initial hold wait, 2 chain repeat)
//     +0x120 u8 direction/action byte passed to FUN_144cb06f0(this, byte, 0)
//     +0x124 f32 timer (seconds)
//     gate: cmp byte ptr [r14+0x37a], r15b; je exit  (bChainNavigation)
//   State 1: timer = f32(timer + dt); when timer >= 0.5f:
//            fire phase 1; timer = f32(timer - 0.5f); state = 2
//   State 2: timer = f32(timer + dt); when timer >= 0.15f:
//            fire phase 2; timer = f32(timer - 0.15f); state stays 2
//
// Scope / limits (stated explicitly so callers do not over-claim):
//   - This module models only the confirmed Tick timer block. The recovery
//     fixtures (tests/input/fixtures/uinav_repeat_vectors.json, p46) start in
//     state 1 with timer 0. Entry into state 1 from a press/held edge and the
//     fire consumer FUN_144cb06f0 are outside the confirmed block; callers use
//     begin_hold(direction) to enter state 1 and act on each returned fire.
//   - UINavSettings.WidgetTransitionInputCooldown (+0x30 = 0.2s, cached at
//     +0x128 by FUN_144cb0b00) and AnalogInputChangeThreshold (+0x48 = 0.1,
//     FUN_144cadff0) belong to separate functions and are not modeled here.
#pragma once

#include <cstdint>
#include <cstring>
#include <optional>

namespace dg::input {

// Recovered UINavPCComponent CDO defaults as IEEE-754 float32 bit patterns.
inline constexpr std::uint32_t kUinavInputHeldWaitTimeBits = 0x3f000000u;
inline constexpr std::uint32_t kUinavNavigationChainFrequencyBits = 0x3e19999au;

// Exact float32 values for the bit patterns above (hex float literals keep
// the literal value identical to the 32-bit pattern without double rounding).
inline constexpr float kUinavInputHeldWaitTime = 0x1p-1f;             // 0.5f
inline constexpr float kUinavNavigationChainFrequency = 0x1.333334p-3f;  // 0.15000000596046448f

// Bit-exact float32 helpers (C++17 has no std::bit_cast).
inline std::uint32_t uinav_float_bits(float value) noexcept {
  std::uint32_t bits = 0;
  std::memcpy(&bits, &value, sizeof(bits));
  return bits;
}

inline float uinav_bits_float(std::uint32_t bits) noexcept {
  float value = 0.0f;
  std::memcpy(&value, &bits, sizeof(value));
  return value;
}

// Mirrors the recovered +0x110 state byte.
enum class UinavRepeatPhase : std::uint8_t {
  Idle = 0,
  InitialHold = 1,
  ChainRepeat = 2,
};

struct UinavRepeatFire {
  UinavRepeatPhase phase = UinavRepeatPhase::Idle;  // 1 or 2
  std::uint8_t direction = 0;                       // +0x120 byte
  float timer_before = 0.0f;                        // timer after adding dt
  float timer_after = 0.0f;                         // timer after remainder subtraction
  std::uint32_t timer_before_bits = 0;
  std::uint32_t timer_after_bits = 0;
};

class UinavRepeat {
 public:
  static constexpr std::uint32_t kInputHeldWaitTimeBits = kUinavInputHeldWaitTimeBits;
  static constexpr std::uint32_t kNavigationChainFrequencyBits =
      kUinavNavigationChainFrequencyBits;
  static constexpr float kInputHeldWaitTime = kUinavInputHeldWaitTime;
  static constexpr float kNavigationChainFrequency = kUinavNavigationChainFrequency;

  // Recovered component fields at their exe offsets.
  bool chain_navigation = true;                            // +0x37a bChainNavigation
  float input_held_wait_time = kInputHeldWaitTime;         // +0x37c InputHeldWaitTime
  float navigation_chain_frequency = kNavigationChainFrequency;  // +0x380
  UinavRepeatPhase state = UinavRepeatPhase::Idle;         // +0x110
  std::uint8_t direction = 0;                              // +0x120
  float timer = 0.0f;                                      // +0x124

  // Return to the idle state (state 0, direction 0, timer 0).
  void reset() noexcept;

  // Enter the initial hold-wait state (state 1, timer 0, direction byte).
  // The press/held edge code that writes state 1 is outside the confirmed
  // tick block; callers use this to start a hold chain.
  void begin_hold(std::uint8_t direction_byte) noexcept;

  // Advance one Tick with frame delta dt (float32 seconds). Returns the single
  // fire emitted by this tick, if any. With bChainNavigation false the exe
  // exits the chain block before any timer mutation, so tick() is a no-op.
  // With state 0 (idle) the block does not run either, so tick() is a no-op.
  std::optional<UinavRepeatFire> tick(float dt) noexcept;

  bool idle() const noexcept { return state == UinavRepeatPhase::Idle; }
};

}  // namespace dg::input
