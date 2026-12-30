// Isolated runtime-facing input hook for r11 (host runtime application shell).
//
// Task r26 deliberately keeps this SDK-free interface separate from r11's
// runtime main loop so the runtime can plug in PS4 DualShock 4 input (or a
// host adapter) without including any <orbis/*> header or rewriting its loop.
// Ps4InputIntegration implements this interface; see docs/input_runtime_hook.md.
#pragma once

#include "input/actions.hpp"
#include "input/input_manager.hpp"

namespace dg::input {

class RuntimeInput {
 public:
  virtual ~RuntimeInput() = default;

  // Start/stop the underlying backend and user-service flow. start() returns
  // true only when input is fully ready (user resolved and pad open); a
  // started service still accepts poll() and feeds idle frames while retrying.
  virtual bool start() = 0;
  virtual void stop() = 0;

  // Advance one simulation frame. Always updates state() with the returned
  // raw frame (idle on disconnect/retry) and returns true only when a fresh
  // hardware sample was consumed. poll() keeps the legacy frame-counted
  // InputManager::update(raw) path for callers that do not supply a delta.
  virtual bool poll() = 0;

  // Advance one simulation frame with the elapsed seconds since the previous
  // poll. Implementations that feed InputManager::update(raw, dt) use the
  // recovered native UINavPCComponent repeat timing (0.5 s hold wait, 0.15 s
  // chain; p46). The default forwards to poll() so existing frame-counted
  // backends keep their behavior.
  virtual bool poll(double dt_seconds) {
    (void)dt_seconds;
    return poll();
  }

  virtual void set_action_set(ActionSetId set) = 0;
  virtual void set_search_controls(bool enabled) = 0;
  virtual ActionSetId action_set() const = 0;

  // Per-frame mapped actions (GameControls or SearchControls).
  virtual const FrameState& state() const = 0;
  // True while a hardware pad handle is open.
  virtual bool connected() const = 0;

  bool action_held(LogicalAction action) const {
    return state().action(action).held;
  }
  bool action_just_pressed(LogicalAction action) const {
    return state().action(action).just_pressed;
  }
  bool action_just_released(LogicalAction action) const {
    return state().action(action).just_released;
  }
  bool action_repeated(LogicalAction action) const {
    return state().action(action).repeated;
  }
};

}  // namespace dg::input
