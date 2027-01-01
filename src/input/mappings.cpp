#include "input/mappings.hpp"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <utility>

#include "input/deadzone.hpp"

namespace dg::input {
namespace {

bool same_name(const char* a, const char* b) {
  return a != nullptr && b != nullptr && std::strcmp(a, b) == 0;
}

std::uint32_t source_to_pad_button(generated::BindingSource source) {
  switch (source) {
    case generated::BindingSource::ButtonA:
      return pad_button_mask(PadButton::ButtonA);
    case generated::BindingSource::ButtonB:
      return pad_button_mask(PadButton::ButtonB);
    case generated::BindingSource::DpadNorth:
      return pad_button_mask(PadButton::DpadNorth);
    case generated::BindingSource::DpadSouth:
      return pad_button_mask(PadButton::DpadSouth);
    case generated::BindingSource::DpadEast:
      return pad_button_mask(PadButton::DpadEast);
    case generated::BindingSource::DpadWest:
      return pad_button_mask(PadButton::DpadWest);
    case generated::BindingSource::LeftBumper:
      return pad_button_mask(PadButton::LeftBumper);
    case generated::BindingSource::RightBumper:
      return pad_button_mask(PadButton::RightBumper);
    case generated::BindingSource::ButtonEscape:
      return pad_button_mask(PadButton::ButtonEscape);
    case generated::BindingSource::LeftStick:
    case generated::BindingSource::RightStick:
      return 0u;
  }
  return 0u;
}

std::optional<VdfAction> find_vdf_action(ActionSetId set, const char* set_name,
                                         const char* action_name) {
  const char* active_set_name = action_set_name(set);
  for (std::size_t i = 0; i < generated::kVdfActionCount; ++i) {
    const auto& info = generated::kVdfActions[i];
    if (same_name(info.set_name, active_set_name) && same_name(info.set_name, set_name) &&
        same_name(info.name, action_name)) {
      return static_cast<VdfAction>(i);
    }
  }
  return std::nullopt;
}

}  // namespace

Stick process_stick(const Stick& raw, const InputConfig& config) {
  return apply_radial_deadzone(raw, config.stick_deadzone, config.stick_outer_deadzone);
}

KeyboardConfig default_keyboard_config() {
  return KeyboardConfig{{
      // Directions (D-pad)
      {Key::Up, PadControl::DpadNorth},
      {Key::Down, PadControl::DpadSouth},
      {Key::Left, PadControl::DpadWest},
      {Key::Right, PadControl::DpadEast},
      // Left stick / movement
      {Key::W, PadControl::LeftStickUp},
      {Key::S, PadControl::LeftStickDown},
      {Key::A, PadControl::LeftStickLeft},
      {Key::D, PadControl::LeftStickRight},
      // Right stick / camera
      {Key::I, PadControl::RightStickUp},
      {Key::K, PadControl::RightStickDown},
      {Key::J, PadControl::RightStickLeft},
      {Key::L, PadControl::RightStickRight},
      // Interact / Confirm
      {Key::Enter, PadControl::ButtonA},
      {Key::Space, PadControl::ButtonA},
      {Key::E, PadControl::ButtonA},
      // Back / Cancel
      {Key::Backspace, PadControl::ButtonB},
      {Key::X, PadControl::ButtonB},
      // Menu
      {Key::Escape, PadControl::ButtonEscape},
      {Key::M, PadControl::ButtonEscape},
      // Previous tab
      {Key::Q, PadControl::LeftBumper},
      {Key::PageUp, PadControl::LeftBumper},
      // Next tab
      {Key::R, PadControl::RightBumper},
      {Key::PageDown, PadControl::RightBumper},
  }};
}

const char* key_name(Key key) {
  switch (key) {
    case Key::A: return "A";
    case Key::B: return "B";
    case Key::C: return "C";
    case Key::D: return "D";
    case Key::E: return "E";
    case Key::F: return "F";
    case Key::G: return "G";
    case Key::H: return "H";
    case Key::I: return "I";
    case Key::J: return "J";
    case Key::K: return "K";
    case Key::L: return "L";
    case Key::M: return "M";
    case Key::N: return "N";
    case Key::O: return "O";
    case Key::P: return "P";
    case Key::Q: return "Q";
    case Key::R: return "R";
    case Key::S: return "S";
    case Key::T: return "T";
    case Key::U: return "U";
    case Key::V: return "V";
    case Key::W: return "W";
    case Key::X: return "X";
    case Key::Y: return "Y";
    case Key::Z: return "Z";
    case Key::Up: return "Up";
    case Key::Down: return "Down";
    case Key::Left: return "Left";
    case Key::Right: return "Right";
    case Key::Enter: return "Enter";
    case Key::Escape: return "Escape";
    case Key::Backspace: return "Backspace";
    case Key::Space: return "Space";
    case Key::Tab: return "Tab";
    case Key::PageUp: return "PageUp";
    case Key::PageDown: return "PageDown";
    case Key::Count: break;
  }
  return "Unknown";
}

const char* pad_control_name(PadControl control) {
  switch (control) {
    case PadControl::ButtonA: return "ButtonA";
    case PadControl::ButtonB: return "ButtonB";
    case PadControl::ButtonEscape: return "ButtonEscape";
    case PadControl::LeftBumper: return "LeftBumper";
    case PadControl::RightBumper: return "RightBumper";
    case PadControl::DpadNorth: return "DpadNorth";
    case PadControl::DpadSouth: return "DpadSouth";
    case PadControl::DpadEast: return "DpadEast";
    case PadControl::DpadWest: return "DpadWest";
    case PadControl::LeftStickUp: return "LeftStickUp";
    case PadControl::LeftStickDown: return "LeftStickDown";
    case PadControl::LeftStickLeft: return "LeftStickLeft";
    case PadControl::LeftStickRight: return "LeftStickRight";
    case PadControl::RightStickUp: return "RightStickUp";
    case PadControl::RightStickDown: return "RightStickDown";
    case PadControl::RightStickLeft: return "RightStickLeft";
    case PadControl::RightStickRight: return "RightStickRight";
    case PadControl::Count: break;
  }
  return "Unknown";
}

KeyboardMapper::KeyboardMapper(KeyboardConfig config) : config_(std::move(config)) {}

GamepadState KeyboardMapper::map(const KeyboardState& keys) const {
  GamepadState pad;
  bool active = false;
  float left_x_pos = 0.0f, left_x_neg = 0.0f, left_y_pos = 0.0f, left_y_neg = 0.0f;
  float right_x_pos = 0.0f, right_x_neg = 0.0f, right_y_pos = 0.0f, right_y_neg = 0.0f;

  for (const KeyboardBinding& binding : config_.bindings) {
    if (!keys.is_down(binding.key)) {
      continue;
    }
    active = true;
    switch (binding.control) {
      case PadControl::ButtonA: pad.buttons |= pad_button_mask(PadButton::ButtonA); break;
      case PadControl::ButtonB: pad.buttons |= pad_button_mask(PadButton::ButtonB); break;
      case PadControl::ButtonEscape: pad.buttons |= pad_button_mask(PadButton::ButtonEscape); break;
      case PadControl::LeftBumper: pad.buttons |= pad_button_mask(PadButton::LeftBumper); break;
      case PadControl::RightBumper: pad.buttons |= pad_button_mask(PadButton::RightBumper); break;
      case PadControl::DpadNorth: pad.buttons |= pad_button_mask(PadButton::DpadNorth); break;
      case PadControl::DpadSouth: pad.buttons |= pad_button_mask(PadButton::DpadSouth); break;
      case PadControl::DpadEast: pad.buttons |= pad_button_mask(PadButton::DpadEast); break;
      case PadControl::DpadWest: pad.buttons |= pad_button_mask(PadButton::DpadWest); break;
      case PadControl::LeftStickUp: left_y_pos += 1.0f; break;
      case PadControl::LeftStickDown: left_y_neg += 1.0f; break;
      case PadControl::LeftStickLeft: left_x_neg += 1.0f; break;
      case PadControl::LeftStickRight: left_x_pos += 1.0f; break;
      case PadControl::RightStickUp: right_y_pos += 1.0f; break;
      case PadControl::RightStickDown: right_y_neg += 1.0f; break;
      case PadControl::RightStickLeft: right_x_neg += 1.0f; break;
      case PadControl::RightStickRight: right_x_pos += 1.0f; break;
      case PadControl::Count: break;
    }
  }

  auto axis = [](float pos, float neg) { return std::clamp(pos - neg, -1.0f, 1.0f); };
  pad.left_stick = Stick{axis(left_x_pos, left_x_neg), axis(left_y_pos, left_y_neg)};
  pad.right_stick = Stick{axis(right_x_pos, right_x_neg), axis(right_y_pos, right_y_neg)};
  pad.connected = active;
  return pad;
}

GamepadMapper::GamepadMapper(InputConfig config) : config_(config) {}

MappedInput GamepadMapper::map(const GamepadState& pad, ActionSetId set) const {
  MappedInput out;
  if (!pad.connected) {
    return out;
  }

  const Stick left = process_stick(pad.left_stick, config_);
  const Stick right = process_stick(pad.right_stick, config_);
  const char* active_set_name = action_set_name(set);

  for (std::size_t i = 0; i < generated::kPadBindingCount; ++i) {
    const generated::PadBinding& binding = generated::kPadBindings[i];
    if (!same_name(binding.preset, active_set_name) || !same_name(binding.set_name, active_set_name)) {
      continue;
    }
    const std::optional<VdfAction> action =
        find_vdf_action(set, binding.set_name, binding.action_name);
    if (!action.has_value()) {
      continue;
    }

    switch (binding.kind) {
      case generated::BindingKind::Button: {
        const std::uint32_t mask = source_to_pad_button(binding.source);
        if (mask != 0u && (pad.buttons & mask) != 0u) {
          out.vdf_action_bits |= vdf_action_bit(*action);
        }
        break;
      }
      case generated::BindingKind::StickDigital: {
        const Stick stick =
            binding.source == generated::BindingSource::RightStick ? right : left;
        bool active = false;
        switch (binding.direction) {
          case generated::BindingDirection::Up:
            active = stick.y >= config_.stick_as_dpad_threshold;
            break;
          case generated::BindingDirection::Down:
            active = stick.y <= -config_.stick_as_dpad_threshold;
            break;
          case generated::BindingDirection::Left:
            active = stick.x <= -config_.stick_as_dpad_threshold;
            break;
          case generated::BindingDirection::Right:
            active = stick.x >= config_.stick_as_dpad_threshold;
            break;
          case generated::BindingDirection::None:
            break;
        }
        if (active) {
          out.vdf_action_bits |= vdf_action_bit(*action);
        }
        break;
      }
      case generated::BindingKind::StickAnalog: {
        const std::optional<LogicalAction> logical = logical_action_for(set, *action);
        if (!logical.has_value()) {
          break;
        }
        const Stick stick =
            binding.source == generated::BindingSource::RightStick ? right : left;
        if (*logical == LogicalAction::CameraStick) {
          out.camera_stick = stick;
        } else if (*logical == LogicalAction::MoveStick) {
          out.move_stick = stick;
        }
        if (stick.x != 0.0f || stick.y != 0.0f) {
          out.vdf_action_bits |= vdf_action_bit(*action);
        }
        break;
      }
    }
  }
  return out;
}

GamepadState merge_gamepad_inputs(const GamepadState& hardware,
                                  const GamepadState& keyboard_virtual) {
  GamepadState merged;
  const bool hw = hardware.connected;
  merged.connected = hw || keyboard_virtual.connected;
  merged.buttons = (hw ? hardware.buttons : 0u) | keyboard_virtual.buttons;
  merged.left_trigger = hw ? hardware.left_trigger : 0.0f;
  merged.right_trigger = hw ? hardware.right_trigger : 0.0f;

  const bool hw_left =
      hw && (hardware.left_stick.x != 0.0f || hardware.left_stick.y != 0.0f);
  merged.left_stick = hw_left ? hardware.left_stick : keyboard_virtual.left_stick;
  const bool hw_right =
      hw && (hardware.right_stick.x != 0.0f || hardware.right_stick.y != 0.0f);
  merged.right_stick = hw_right ? hardware.right_stick : keyboard_virtual.right_stick;
  return merged;
}

}  // namespace dg::input
