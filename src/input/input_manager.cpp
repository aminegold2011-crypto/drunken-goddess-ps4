#include "input/input_manager.hpp"

#include <cmath>
#include <utility>

namespace dg::input {

InputManager::InputManager(InputConfig config, KeyboardConfig keyboard)
    : config_(config),
      keyboard_mapper_(std::move(keyboard)),
      gamepad_mapper_(config) {
  state_.action_set = action_set_;
}

void InputManager::reset() {
  frame_index_ = 0;
  suppress_edges_next_ = false;
  state_ = FrameState{};
  state_.action_set = action_set_;
  prev_held_.fill(false);
  prev_held_frames_.fill(0);
  repeat_timers_.fill(0.0f);
  repeat_state_.fill(0);
}

void InputManager::set_action_set(ActionSetId set) {
  if (set == action_set_) {
    return;
  }
  action_set_ = set;
  // Only suppress edges if there is prior frame history to compare against.
  suppress_edges_next_ = frame_index_ > 0;
}

void InputManager::set_config(const InputConfig& config) {
  config_ = config;
  gamepad_mapper_.set_config(config);
}

void InputManager::update(const RawInputFrame& raw) {
  update_impl(raw, false, 0.0);
}

void InputManager::update(const RawInputFrame& raw, double dt_seconds) {
  update_impl(raw, true, dt_seconds);
}

void InputManager::update_impl(const RawInputFrame& raw, bool timed, double dt_seconds) {
  ++frame_index_;

  const GamepadState keyboard_virtual = keyboard_mapper_.map(raw.keyboard);
  const GamepadState merged = merge_gamepad_inputs(raw.gamepad, keyboard_virtual);
  const MappedInput mapped = gamepad_mapper_.map(merged, action_set_);

  const bool suppress = suppress_edges_next_;
  const bool frame_repeat_enabled =
      config_.repeat_delay_frames > 0 && config_.repeat_interval_frames > 0;
  const float delay_seconds = config_.repeat_delay_seconds;
  const float interval_seconds = config_.repeat_interval_seconds;
  const bool timed_repeat_enabled = delay_seconds > 0.0f && interval_seconds > 0.0f;
  const float dt = static_cast<float>(dt_seconds);

  FrameState next_state;
  next_state.action_set = action_set_;
  next_state.frame_index = frame_index_;
  next_state.vdf_action_bits = mapped.vdf_action_bits;

  for (LogicalAction action : kAllLogicalActions) {
    const std::size_t index = logical_action_index(action);
    ActionState out{};
    const std::optional<VdfAction> vdf = vdf_action_for(action_set_, action);
    const bool analog = logical_action_is_analog(action);

    if (vdf.has_value()) {
      if (analog) {
        const Stick vector =
            (action == LogicalAction::CameraStick) ? mapped.camera_stick : mapped.move_stick;
        out.x = vector.x;
        out.y = vector.y;
        out.magnitude = std::sqrt(vector.x * vector.x + vector.y * vector.y);
        out.held = out.magnitude > 0.0f;
      } else {
        out.held = (mapped.vdf_action_bits & vdf_action_bit(*vdf)) != 0u;
      }
    }

    const bool prev_held = prev_held_[index];
    const std::uint32_t prev_frames = prev_held_frames_[index];

    if (suppress) {
      out.just_pressed = false;
      out.just_released = false;
      out.repeated = false;
      out.held_frames = out.held ? 1u : 0u;
      // Enter the hold-wait state so a still-held action can repeat after the
      // normal delay instead of being stuck without a press edge.
      if (timed) {
        repeat_state_[index] = out.held ? 1u : 0u;
        repeat_timers_[index] = 0.0f;
      }
    } else {
      out.just_pressed = out.held && !prev_held;
      out.just_released = !out.held && prev_held;
      out.held_frames = out.held ? prev_frames + 1u : 0u;
      if (analog) {
        if (timed) {
          repeat_state_[index] = 0u;
          repeat_timers_[index] = 0.0f;
        }
      } else if (!out.held) {
        if (timed) {
          repeat_state_[index] = 0u;
          repeat_timers_[index] = 0.0f;
        }
      } else if (timed) {
        // Native UINavPCComponent::Tick float32 repeat chain:
        //   0 idle -> 1 on press; accumulate dt until >= delay then fire,
        //   subtract delay, state = 2; state 2 accumulates dt until >= interval
        //   then fire and subtract interval (stays in state 2).
        if (timed_repeat_enabled && out.just_pressed) {
          repeat_state_[index] = 1u;
          repeat_timers_[index] = 0.0f;
        }
        if (timed_repeat_enabled) {
          if (repeat_state_[index] == 1u) {
            repeat_timers_[index] = repeat_timers_[index] + dt;
            if (repeat_timers_[index] >= delay_seconds) {
              repeat_timers_[index] = repeat_timers_[index] - delay_seconds;
              repeat_state_[index] = 2u;
              out.repeated = true;
            }
          } else if (repeat_state_[index] == 2u) {
            repeat_timers_[index] = repeat_timers_[index] + dt;
            if (repeat_timers_[index] >= interval_seconds) {
              repeat_timers_[index] = repeat_timers_[index] - interval_seconds;
              out.repeated = true;
            }
          } else if (out.just_pressed) {
            repeat_state_[index] = 1u;
            repeat_timers_[index] = 0.0f;
          }
        }
      } else if (frame_repeat_enabled && !out.just_pressed &&
                 out.held_frames > config_.repeat_delay_frames) {
        const std::uint32_t offset =
            out.held_frames - config_.repeat_delay_frames - 1u;
        if (offset % config_.repeat_interval_frames == 0u) {
          out.repeated = true;
        }
      }
    }

    prev_held_[index] = out.held;
    prev_held_frames_[index] = out.held_frames;
    next_state.actions[index] = out;
  }

  suppress_edges_next_ = false;
  state_ = next_state;
}

bool InputManager::update_from(InputBackend& backend) {
  RawInputFrame raw;
  const bool fresh = backend.poll(raw);
  update(raw);
  return fresh;
}

}  // namespace dg::input
