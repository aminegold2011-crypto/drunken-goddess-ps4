// Deterministic scripted input backend for unit tests and host demos.
#pragma once

#include <cstddef>
#include <initializer_list>
#include <vector>

#include "input/backend.hpp"

namespace dg::input {

class ScriptedInputBackend final : public InputBackend {
 public:
  ScriptedInputBackend() = default;
  explicit ScriptedInputBackend(std::vector<RawInputFrame> frames);

  void push_frame(const RawInputFrame& frame);
  void push_idle(std::size_t count = 1);
  void push_keys(std::initializer_list<Key> keys);
  void push_key(Key key) { push_keys({key}); }
  void push_gamepad(const GamepadState& gamepad);
  void push_button(PadButton button, Stick left_stick = {}, Stick right_stick = {});
  void push_buttons(std::uint32_t buttons, Stick left_stick = {}, Stick right_stick = {});

  // Rewind to the first frame.
  void reset();

  // When enabled, poll() wraps to frame 0 instead of reporting exhaustion.
  void set_loop(bool loop) { loop_ = loop; }
  bool loop() const { return loop_; }

  std::size_t frame_count() const { return frames_.size(); }
  std::size_t cursor() const { return cursor_; }
  std::size_t remaining() const {
    return cursor_ >= frames_.size() ? 0u : frames_.size() - cursor_;
  }
  bool exhausted() const { return !loop_ && cursor_ >= frames_.size(); }
  const std::vector<RawInputFrame>& frames() const { return frames_; }

  // InputBackend: returns frames in order, then false with an idle frame.
  bool poll(RawInputFrame& out) override;

 private:
  std::vector<RawInputFrame> frames_;
  std::size_t cursor_ = 0;
  bool loop_ = false;
};

}  // namespace dg::input
