#include "input/scripted_backend.hpp"

#include <utility>

namespace dg::input {

ScriptedInputBackend::ScriptedInputBackend(std::vector<RawInputFrame> frames)
    : frames_(std::move(frames)) {}

void ScriptedInputBackend::push_frame(const RawInputFrame& frame) {
  frames_.push_back(frame);
}

void ScriptedInputBackend::push_idle(std::size_t count) {
  for (std::size_t i = 0; i < count; ++i) {
    frames_.emplace_back();
  }
}

void ScriptedInputBackend::push_keys(std::initializer_list<Key> keys) {
  RawInputFrame frame;
  for (Key key : keys) {
    frame.keyboard.set(key);
  }
  frames_.push_back(frame);
}

void ScriptedInputBackend::push_gamepad(const GamepadState& gamepad) {
  RawInputFrame frame;
  frame.gamepad = gamepad;
  frame.gamepad.connected = true;
  frames_.push_back(frame);
}

void ScriptedInputBackend::push_button(PadButton button, Stick left_stick,
                                       Stick right_stick) {
  push_buttons(pad_button_mask(button), left_stick, right_stick);
}

void ScriptedInputBackend::push_buttons(std::uint32_t buttons, Stick left_stick,
                                        Stick right_stick) {
  GamepadState gamepad;
  gamepad.buttons = buttons;
  gamepad.left_stick = left_stick;
  gamepad.right_stick = right_stick;
  gamepad.connected = true;
  push_gamepad(gamepad);
}

void ScriptedInputBackend::reset() {
  cursor_ = 0;
}

bool ScriptedInputBackend::poll(RawInputFrame& out) {
  if (frames_.empty() || cursor_ >= frames_.size()) {
    if (loop_ && !frames_.empty()) {
      cursor_ = 0;
    } else {
      out = RawInputFrame{};
      return false;
    }
  }
  out = frames_[cursor_++];
  return true;
}

}  // namespace dg::input
