// Keyboard and gamepad mapping onto VDF-derived actions.
#pragma once

#include <cstdint>
#include <vector>

#include "input/actions.hpp"
#include "input/raw_input.hpp"

namespace dg::input {

// Runtime tuning parameters shared by mappers and InputManager.
struct InputConfig {
  // Radial deadzone applied per stick: |raw| <= stick_deadzone -> 0;
  // |raw| >= stick_outer_deadzone -> unit magnitude; linear rescale between.
  float stick_deadzone = 0.20f;
  float stick_outer_deadzone = 0.95f;
  // Digital direction gate used after deadzone for VDF stick-in-dpad-mode
  // groups (GameControls preset maps joystick -> dpad groups 1/3).
  float stick_as_dpad_threshold = 0.50f;
  // Trigger deadzone (triggers are not bound by the shipped VDFs; kept for
  // host/gameplay consumers that read analog triggers directly).
  float trigger_deadzone = 0.10f;
  // Legacy frame-counted auto-repeat used by the frame-only update(raw) path
  // and encoded in DGRP v1 replays (repeat_delay_frames/repeat_interval_frames).
  // 0 disables repeating on that path. Retained for replay byte compatibility.
  std::uint32_t repeat_delay_frames = 12;
  std::uint32_t repeat_interval_frames = 4;
  // Recovered native UINavPCComponent auto-repeat timing (p46/p11):
  // InputHeldWaitTime = 0.5f (0x3f000000) before the first repeat and
  // NavigationChainFrequency = 0.15f (0x3e19999a) between chained repeats.
  // Used by the timed update(raw, dt) path (the host runtime loop). <= 0
  // disables repeating on that path. The accumulator is float32 like the
  // native component so the fixtures in analysis/rev/input_vectors.json match
  // bit for bit.
  float repeat_delay_seconds = 0.5f;
  float repeat_interval_seconds = 0.15f;
};

// Physical controls that host keyboard keys can synthesize. The keyboard
// mapping feeds the same VDF-derived binding table as a gamepad.
enum class PadControl : std::uint8_t {
  ButtonA = 0,
  ButtonB,
  ButtonEscape,
  LeftBumper,
  RightBumper,
  DpadNorth,
  DpadSouth,
  DpadEast,
  DpadWest,
  LeftStickUp,
  LeftStickDown,
  LeftStickLeft,
  LeftStickRight,
  RightStickUp,
  RightStickDown,
  RightStickLeft,
  RightStickRight,
  Count
};

struct KeyboardBinding {
  Key key;
  PadControl control;
};

struct KeyboardConfig {
  std::vector<KeyboardBinding> bindings;
};

// Host-testing defaults (NOT extracted from the original game, whose loose
// cache contains only SteamInput VDFs):
//   Arrows -> D-pad, WASD -> left stick, IJKL -> right stick,
//   Enter/Space/E -> button_a (Interact/Confirm),
//   Backspace/X -> button_b (Back), Escape/M -> button_escape (Menu),
//   Q/PageUp -> left_bumper (TabLeft), R/PageDown -> right_bumper (TabRight).
KeyboardConfig default_keyboard_config();
const char* key_name(Key key);
const char* pad_control_name(PadControl control);

// Converts keyboard state into a virtual neutral gamepad state.
class KeyboardMapper {
 public:
  explicit KeyboardMapper(KeyboardConfig config = default_keyboard_config());

  GamepadState map(const KeyboardState& keys) const;
  const KeyboardConfig& config() const { return config_; }

 private:
  KeyboardConfig config_;
};

// Result of applying VDF-derived pad bindings for one action set.
struct MappedInput {
  std::uint32_t vdf_action_bits = 0;
  Stick camera_stick{};
  Stick move_stick{};

  bool is_active(VdfAction action) const {
    return (vdf_action_bits & vdf_action_bit(action)) != 0;
  }
};

// Applies deadzones to a neutral pad state and resolves the VDF bindings for
// the selected action set. `pad.connected == false` yields an idle result.
class GamepadMapper {
 public:
  explicit GamepadMapper(InputConfig config = {});

  void set_config(const InputConfig& config) { config_ = config; }
  const InputConfig& config() const { return config_; }

  MappedInput map(const GamepadState& pad, ActionSetId set) const;

 private:
  InputConfig config_;
};

// Merge hardware gamepad state with keyboard-derived virtual pad state:
// buttons are OR-ed; a non-zero hardware stick takes precedence over the
// keyboard stick on that side. Disconnected hardware contributes nothing.
GamepadState merge_gamepad_inputs(const GamepadState& hardware,
                                  const GamepadState& keyboard_virtual);

// Expose processed stick values for callers/tests.
Stick process_stick(const Stick& raw, const InputConfig& config);

}  // namespace dg::input
