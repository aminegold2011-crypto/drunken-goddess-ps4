#include "input/ps4_pad_hook.hpp"

#include <algorithm>

namespace dg::input {
namespace {

float stick_axis_x(std::uint8_t raw) {
  return std::clamp((static_cast<float>(raw) - 128.0f) / 127.0f, -1.0f, 1.0f);
}

float stick_axis_y(std::uint8_t raw) {
  // PS4 raw Y grows downward (0 = up); neutral GamepadState +y is up.
  return std::clamp((128.0f - static_cast<float>(raw)) / 127.0f, -1.0f, 1.0f);
}

float trigger_axis(std::uint8_t raw) {
  return static_cast<float>(raw) / 255.0f;
}

}  // namespace

const Ps4PadLayout& ps4_default_layout() {
  static constexpr Ps4PadLayout kLayout{};
  return kLayout;
}

GamepadState ps4_pad_sample_to_gamepad(const Ps4PadSample& sample,
                                       const Ps4PadLayout& layout) {
  GamepadState pad;
  if (!sample.connected) {
    return pad;
  }
  pad.connected = true;
  const std::uint32_t b = sample.buttons;

  if ((b & layout.cross) != 0u) pad.buttons |= pad_button_mask(PadButton::ButtonA);
  if ((b & layout.circle) != 0u) pad.buttons |= pad_button_mask(PadButton::ButtonB);
  if ((b & layout.square) != 0u) pad.buttons |= pad_button_mask(PadButton::ButtonX);
  if ((b & layout.triangle) != 0u) pad.buttons |= pad_button_mask(PadButton::ButtonY);
  if ((b & layout.up) != 0u) pad.buttons |= pad_button_mask(PadButton::DpadNorth);
  if ((b & layout.down) != 0u) pad.buttons |= pad_button_mask(PadButton::DpadSouth);
  if ((b & layout.left) != 0u) pad.buttons |= pad_button_mask(PadButton::DpadWest);
  if ((b & layout.right) != 0u) pad.buttons |= pad_button_mask(PadButton::DpadEast);
  if ((b & layout.l1) != 0u) pad.buttons |= pad_button_mask(PadButton::LeftBumper);
  if ((b & layout.r1) != 0u) pad.buttons |= pad_button_mask(PadButton::RightBumper);
  if ((b & layout.options) != 0u) pad.buttons |= pad_button_mask(PadButton::ButtonEscape);
  if ((b & layout.l3) != 0u) pad.buttons |= pad_button_mask(PadButton::LeftStickClick);
  if ((b & layout.r3) != 0u) pad.buttons |= pad_button_mask(PadButton::RightStickClick);

  pad.left_stick = Stick{stick_axis_x(sample.left_x), stick_axis_y(sample.left_y)};
  pad.right_stick = Stick{stick_axis_x(sample.right_x), stick_axis_y(sample.right_y)};
  pad.left_trigger = trigger_axis(sample.l2);
  pad.right_trigger = trigger_axis(sample.r2);
  return pad;
}

}  // namespace dg::input
