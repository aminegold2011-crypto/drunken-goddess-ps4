// Per-frame action state, edge detection, deadzones and auto-repeat.
#pragma once

#include <array>
#include <cstdint>

#include "input/actions.hpp"
#include "input/backend.hpp"
#include "input/mappings.hpp"

namespace dg::input {

struct ActionState {
  bool held = false;
  bool just_pressed = false;
  bool just_released = false;
  bool repeated = false;  // auto-repeat pulse for digital actions
  std::uint32_t held_frames = 0;
  float x = 0.0f;         // analog stick actions only
  float y = 0.0f;
  float magnitude = 0.0f;
};

struct FrameState {
  ActionSetId action_set = ActionSetId::GameControls;
  std::uint64_t frame_index = 0;
  std::uint32_t vdf_action_bits = 0;
  std::array<ActionState, kLogicalActionCount> actions{};

  const ActionState& action(LogicalAction action) const {
    return actions[logical_action_index(action)];
  }
  bool vdf_action_active(VdfAction action) const {
    return (vdf_action_bits & vdf_action_bit(action)) != 0;
  }
};

class InputManager {
 public:
  explicit InputManager(InputConfig config = {},
                        KeyboardConfig keyboard = default_keyboard_config());

  // Clear frame history and state; action set and config are preserved.
  void reset();

  // Switch active action set (GameControls <-> SearchControls). The first
  // update after a switch suppresses press/release/repeat edges so a held
  // button does not retrigger during the transition.
  void set_action_set(ActionSetId set);
  ActionSetId action_set() const { return action_set_; }

  void set_config(const InputConfig& config);
  const InputConfig& config() const { return config_; }

  // Frame-only update: uses the legacy frame-counted repeat timing
  // (repeat_delay_frames/repeat_interval_frames) for DGRP v1 compatibility.
  void update(const RawInputFrame& raw);
  // Timed update: uses the recovered native UINavPCComponent seconds-based
  // repeat state machine (float32 accumulator; 0.5 s hold wait, 0.15 s chain
  // interval) for digital actions. The host runtime loop calls this with the
  // fixed timestep.
  void update(const RawInputFrame& raw, double dt_seconds);
  // Poll a backend and update. Returns the backend's poll() result.
  bool update_from(InputBackend& backend);

  const FrameState& state() const { return state_; }

  bool action_held(LogicalAction action) const {
    return state_.action(action).held;
  }
  bool action_just_pressed(LogicalAction action) const {
    return state_.action(action).just_pressed;
  }
  bool action_just_released(LogicalAction action) const {
    return state_.action(action).just_released;
  }
  bool action_repeated(LogicalAction action) const {
    return state_.action(action).repeated;
  }

  // Recovered native repeat state per digital action after a timed update:
  // 0 = idle, 1 = hold-wait (accumulating toward repeat_delay_seconds),
  // 2 = chain (accumulating toward repeat_interval_seconds).
  std::uint8_t repeat_state(LogicalAction action) const {
    return repeat_state_[logical_action_index(action)];
  }
  float repeat_timer_seconds(LogicalAction action) const {
    return repeat_timers_[logical_action_index(action)];
  }

 private:
  void update_impl(const RawInputFrame& raw, bool timed, double dt_seconds);
  InputConfig config_;
  KeyboardMapper keyboard_mapper_;
  GamepadMapper gamepad_mapper_;
  ActionSetId action_set_ = ActionSetId::GameControls;
  bool suppress_edges_next_ = false;
  std::uint64_t frame_index_ = 0;
  FrameState state_{};
  std::array<bool, kLogicalActionCount> prev_held_{};
  std::array<std::uint32_t, kLogicalActionCount> prev_held_frames_{};
  std::array<float, kLogicalActionCount> repeat_timers_{};
  std::array<std::uint8_t, kLogicalActionCount> repeat_state_{};
};

}  // namespace dg::input
