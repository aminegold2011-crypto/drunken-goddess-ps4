// PS4 DualShock 4 / pad backend boundary.
//
// This header deliberately does not include any PS4 SDK header. A PS4 input
// backend (OpenOrbis / ps4-kit `scePad` or OpenGNM pad API) fills Ps4PadSample
// from its pad state read and calls ps4_pad_sample_to_gamepad(); the result is
// an ordinary neutral GamepadState consumed by GamepadMapper/InputManager.
#pragma once

#include <cstdint>

#include "input/raw_input.hpp"

namespace dg::input {

// Raw DualShock 4 values as reported by the public PS4 pad API shape:
//   buttons    : 32-bit ScePadButtonDataOffset bitmask
//   *_x/*_y    : stick bytes 0..255 (0 = left/up, 128 = center, 255 = right/down)
//   l2/r2      : analog trigger bytes 0..255
struct Ps4PadSample {
  std::uint32_t buttons = 0;
  std::uint8_t left_x = 128;
  std::uint8_t left_y = 128;
  std::uint8_t right_x = 128;
  std::uint8_t right_y = 128;
  std::uint8_t l2 = 0;
  std::uint8_t r2 = 0;
  bool connected = false;
};

// Bit masks for the button field. The default layout below follows the public
// OpenOrbis/pad.h ScePadButtonDataOffset values; it is isolated here so it can
// be re-checked/replaced in one place once the PS4 toolchain task (c01/c03/c07)
// pins the SDK header actually compiled in CI.
struct Ps4PadLayout {
  std::uint32_t cross = 0x00004000u;
  std::uint32_t circle = 0x00002000u;
  std::uint32_t square = 0x00008000u;
  std::uint32_t triangle = 0x00001000u;
  std::uint32_t up = 0x00000010u;
  std::uint32_t right = 0x00000020u;
  std::uint32_t down = 0x00000040u;
  std::uint32_t left = 0x00000080u;
  std::uint32_t l1 = 0x00000400u;
  std::uint32_t r1 = 0x00000800u;
  std::uint32_t l2 = 0x00000100u;
  std::uint32_t r2 = 0x00000200u;
  std::uint32_t l3 = 0x00000002u;
  std::uint32_t r3 = 0x00000004u;
  std::uint32_t options = 0x00000008u;
  std::uint32_t touchpad = 0x00100000u;  // unbound by the game VDFs
};

const Ps4PadLayout& ps4_default_layout();

// Convert a raw PS4 pad sample to neutral GamepadState.
//   Cross  -> ButtonA     (VDF button_a  -> Interact / Confirm in both sets)
//   Circle -> ButtonB     (VDF button_b  -> Back / Cancel in both sets)
//   Square -> ButtonX, Triangle -> ButtonY (unbound by shipped VDFs)
//   D-pad  -> DpadNorth/South/East/West
//   L1/R1  -> LeftBumper/RightBumper (TabLeft / TabRight)
//   Options-> ButtonEscape (VDF button_escape -> Menu)
//   L3/R3  -> LeftStickClick/RightStickClick (unbound)
//   Sticks -> [-1, 1] with +x right, +y up (raw 0 = up/left, 255 = down/right)
//   L2/R2  -> [0, 1] (unbound by shipped VDFs)
// Touchpad, gyro and rumble are not part of GamepadState and are not bound by
// the shipped steam input presets.
GamepadState ps4_pad_sample_to_gamepad(const Ps4PadSample& sample,
                                       const Ps4PadLayout& layout = ps4_default_layout());

}  // namespace dg::input
