#include <cmath>

#include "input/input.hpp"
#include "test_framework.hpp"

using namespace dg::input;

namespace {

GamepadState make_pad(std::uint32_t buttons, Stick left = {}, Stick right = {}) {
  GamepadState pad;
  pad.buttons = buttons;
  pad.left_stick = left;
  pad.right_stick = right;
  pad.connected = true;
  return pad;
}

RawInputFrame pad_frame(const GamepadState& pad) {
  RawInputFrame frame;
  frame.gamepad = pad;
  return frame;
}

std::uint32_t btn(PadButton b) { return pad_button_mask(b); }

}  // namespace

TEST(Gamepad, GameControlsVdfBindings) {
  InputManager manager;  // GameControls
  CHECK(manager.action_set() == ActionSetId::GameControls);

  manager.update(pad_frame(make_pad(btn(PadButton::ButtonA))));
  CHECK(manager.action_held(LogicalAction::Confirm));
  CHECK(manager.action_just_pressed(LogicalAction::Confirm));
  CHECK(manager.state().vdf_action_active(VdfAction::GameInteract));

  manager.update(pad_frame(make_pad(btn(PadButton::ButtonB))));
  CHECK(manager.action_held(LogicalAction::Cancel));
  CHECK(manager.action_just_pressed(LogicalAction::Cancel));
  CHECK(manager.action_just_released(LogicalAction::Confirm));
  CHECK(manager.state().vdf_action_active(VdfAction::GameBack));

  manager.update(pad_frame(make_pad(btn(PadButton::ButtonEscape))));
  CHECK(manager.action_held(LogicalAction::Menu));
  CHECK(manager.state().vdf_action_active(VdfAction::GameMenu));

  manager.update(pad_frame(make_pad(btn(PadButton::LeftBumper))));
  CHECK(manager.action_held(LogicalAction::TabLeft));
  manager.update(pad_frame(make_pad(btn(PadButton::RightBumper))));
  CHECK(manager.action_held(LogicalAction::TabRight));

  manager.update(pad_frame(make_pad(btn(PadButton::DpadNorth))));
  CHECK(manager.action_held(LogicalAction::Up));
  manager.update(pad_frame(make_pad(btn(PadButton::DpadSouth))));
  CHECK(manager.action_held(LogicalAction::Down));
  manager.update(pad_frame(make_pad(btn(PadButton::DpadWest))));
  CHECK(manager.action_held(LogicalAction::Left));
  manager.update(pad_frame(make_pad(btn(PadButton::DpadEast))));
  CHECK(manager.action_held(LogicalAction::Right));

  // Unbound buttons produce nothing.
  const std::uint32_t unbound = btn(PadButton::ButtonX) | btn(PadButton::ButtonY) |
                                btn(PadButton::ButtonBack) | btn(PadButton::LeftStickClick) |
                                btn(PadButton::RightStickClick) | btn(PadButton::Guide);
  manager.update(pad_frame(make_pad(unbound)));
  for (LogicalAction action : kAllLogicalActions) {
    CHECK(!manager.action_held(action));
  }
  CHECK_EQ(manager.state().vdf_action_bits, 0u);
}

TEST(Gamepad, LeftStickAsDpadInGameControls) {
  InputManager manager;

  // Above deadzone + threshold -> Up.
  manager.update(pad_frame(make_pad(0u, Stick{0.0f, 0.8f})));
  CHECK(manager.action_held(LogicalAction::Up));
  CHECK(manager.state().vdf_action_active(VdfAction::GameUp));
  // Left stick is not an analog action in GameControls.
  CHECK(!manager.action_held(LogicalAction::MoveStick));
  CHECK_NEAR(manager.state().action(LogicalAction::CameraStick).magnitude, 0.0, 1e-6);

  // After deadzone 0.4 -> (0.4 - 0.2) / 0.75 = 0.2667 < 0.5 -> no direction.
  manager.update(pad_frame(make_pad(0u, Stick{0.4f, 0.0f})));
  for (LogicalAction action : kAllLogicalActions) {
    CHECK(!manager.action_held(action));
  }

  // 0.6 -> (0.4 / 0.75) = 0.5333 >= 0.5 -> Right.
  manager.update(pad_frame(make_pad(0u, Stick{0.6f, 0.0f})));
  CHECK(manager.action_held(LogicalAction::Right));

  manager.update(pad_frame(make_pad(0u, Stick{0.0f, -1.0f})));
  CHECK(manager.action_held(LogicalAction::Down));
  manager.update(pad_frame(make_pad(0u, Stick{-0.9f, 0.0f})));
  CHECK(manager.action_held(LogicalAction::Left));

  // Inside deadzone -> nothing.
  manager.update(pad_frame(make_pad(0u, Stick{0.1f, 0.1f})));
  for (LogicalAction action : kAllLogicalActions) {
    CHECK(!manager.action_held(action));
  }

  // Diagonal at threshold triggers both axes (dpad mode has no angle gating).
  manager.update(pad_frame(make_pad(0u, Stick{0.8f, 0.8f})));
  CHECK(manager.action_held(LogicalAction::Right));
  CHECK(manager.action_held(LogicalAction::Up));
}

TEST(Gamepad, CameraStickDeadzoneAndRescale) {
  InputManager manager;

  // (0.5, 0.25): magnitude 0.559017 -> scaled (0.359017 / 0.75) = 0.478689.
  manager.update(pad_frame(make_pad(0u, Stick{}, Stick{0.5f, 0.25f})));
  const ActionState& cam = manager.state().action(LogicalAction::CameraStick);
  CHECK(cam.held);
  CHECK(cam.just_pressed);
  CHECK_NEAR(cam.magnitude, 0.478689, 1e-4);
  CHECK_NEAR(cam.x, 0.428133, 1e-4);
  CHECK_NEAR(cam.y, 0.214066, 1e-4);
  CHECK_EQ(manager.state().action(LogicalAction::CameraStick).held_frames, 1u);

  // Inside deadzone -> released.
  manager.update(pad_frame(make_pad(0u, Stick{}, Stick{0.1f, 0.1f})));
  const ActionState& released = manager.state().action(LogicalAction::CameraStick);
  CHECK(!released.held);
  CHECK(released.just_released);
  CHECK_NEAR(released.magnitude, 0.0, 1e-6);

  // Full deflection -> unit vector.
  manager.update(pad_frame(make_pad(0u, Stick{}, Stick{0.0f, 1.0f})));
  CHECK_NEAR(manager.state().action(LogicalAction::CameraStick).y, 1.0, 1e-5);
  CHECK(manager.state().action(LogicalAction::CameraStick).just_pressed);
}

TEST(Gamepad, SearchControlsVdfBindings) {
  InputManager manager;
  manager.set_action_set(ActionSetId::SearchControls);

  manager.update(pad_frame(make_pad(btn(PadButton::ButtonA))));
  CHECK(manager.action_held(LogicalAction::Confirm));
  CHECK(manager.state().vdf_action_active(VdfAction::SearchInteract));
  CHECK(!manager.state().vdf_action_active(VdfAction::GameInteract));

  manager.update(pad_frame(make_pad(btn(PadButton::ButtonB))));
  CHECK(manager.action_held(LogicalAction::Cancel));
  CHECK(manager.state().vdf_action_active(VdfAction::SearchBack));

  manager.update(pad_frame(make_pad(btn(PadButton::ButtonEscape))));
  CHECK(manager.action_held(LogicalAction::Menu));
  CHECK(manager.state().vdf_action_active(VdfAction::SearchMenu));
  manager.update(pad_frame(make_pad(btn(PadButton::LeftBumper))));
  CHECK(manager.action_held(LogicalAction::TabLeft));
  manager.update(pad_frame(make_pad(btn(PadButton::RightBumper))));
  CHECK(manager.action_held(LogicalAction::TabRight));

  manager.update(pad_frame(make_pad(btn(PadButton::DpadNorth))));
  CHECK(manager.action_held(LogicalAction::Up));
  CHECK(manager.state().vdf_action_active(VdfAction::SearchUp));
  manager.update(pad_frame(make_pad(btn(PadButton::DpadSouth))));
  CHECK(manager.action_held(LogicalAction::Down));
  manager.update(pad_frame(make_pad(btn(PadButton::DpadWest))));
  CHECK(manager.action_held(LogicalAction::Left));
  manager.update(pad_frame(make_pad(btn(PadButton::DpadEast))));
  CHECK(manager.action_held(LogicalAction::Right));

  // Left stick is analog Move in SearchControls, not digital directions.
  manager.update(pad_frame(make_pad(0u, Stick{0.0f, 0.8f}, Stick{})));
  CHECK(manager.action_held(LogicalAction::MoveStick));
  CHECK_NEAR(manager.state().action(LogicalAction::MoveStick).y, 0.8, 1e-5);
  CHECK(!manager.action_held(LogicalAction::Up));
  CHECK(!manager.state().vdf_action_active(VdfAction::SearchUp));
  CHECK(!manager.action_held(LogicalAction::CameraStick));

  // Right stick is Search_Camera -> logical CameraStick.
  manager.update(pad_frame(make_pad(0u, Stick{}, Stick{0.6f, 0.0f})));
  CHECK(manager.action_held(LogicalAction::CameraStick));
  CHECK_NEAR(manager.state().action(LogicalAction::CameraStick).x, 0.533333, 1e-4);
  CHECK(!manager.action_held(LogicalAction::MoveStick));
  CHECK(manager.state().vdf_action_active(VdfAction::SearchCamera));

  // Unbound buttons and triggers do nothing.
  manager.update(pad_frame(make_pad(btn(PadButton::ButtonX) | btn(PadButton::ButtonY) |
                                        btn(PadButton::LeftStickClick) |
                                        btn(PadButton::RightStickClick))));
  GamepadState triggers = make_pad(0u);
  triggers.left_trigger = 1.0f;
  triggers.right_trigger = 1.0f;
  manager.update(pad_frame(triggers));
  CHECK_EQ(manager.state().vdf_action_bits, 0u);
}

TEST(Gamepad, DisconnectedAndConfigTuning) {
  InputManager manager;
  GamepadState disconnected = make_pad(btn(PadButton::ButtonA), Stick{0.0f, 1.0f},
                                       Stick{0.0f, 1.0f});
  disconnected.connected = false;
  manager.update(pad_frame(disconnected));
  for (LogicalAction action : kAllLogicalActions) {
    CHECK(!manager.action_held(action));
  }

  // Standalone mapper returns idle when disconnected or idle.
  GamepadMapper mapper;
  CHECK_EQ(mapper.map(GamepadState{}, ActionSetId::GameControls).vdf_action_bits, 0u);
  CHECK_EQ(mapper.map(disconnected, ActionSetId::GameControls).vdf_action_bits, 0u);

  // Lower deadzone and threshold so a small deflection becomes Right.
  InputConfig config;
  config.stick_deadzone = 0.0f;
  config.stick_outer_deadzone = 0.95f;
  config.stick_as_dpad_threshold = 0.1f;
  manager.set_config(config);
  manager.update(pad_frame(make_pad(0u, Stick{0.1f, 0.0f})));
  CHECK(manager.action_held(LogicalAction::Right));

  // Threshold is applied to the post-deadzone (rescaled) value.
  InputConfig strict;
  strict.stick_deadzone = 0.2f;
  strict.stick_outer_deadzone = 0.95f;
  strict.stick_as_dpad_threshold = 0.9f;
  manager.set_config(strict);
  manager.update(pad_frame(make_pad(0u, Stick{0.8f, 0.0f})));
  CHECK(!manager.action_held(LogicalAction::Right));
  manager.update(pad_frame(make_pad(0u, Stick{0.99f, 0.0f})));
  CHECK_NEAR((0.99f - 0.2f) / 0.75f, 1.0533, 1e-3);
  CHECK(manager.action_held(LogicalAction::Right));
}

TEST(Gamepad, MergeHardwareAndKeyboardVirtual) {
  GamepadState hardware = make_pad(btn(PadButton::ButtonB));
  GamepadState keyboard;
  keyboard.buttons = btn(PadButton::ButtonA) | btn(PadButton::LeftBumper);
  keyboard.left_stick = Stick{-1.0f, 0.0f};
  keyboard.right_stick = Stick{0.0f, 1.0f};
  keyboard.connected = true;

  // Hardware has no stick deflection -> keyboard sticks are used.
  GamepadState merged = merge_gamepad_inputs(hardware, keyboard);
  CHECK(merged.connected);
  CHECK_EQ(merged.buttons, btn(PadButton::ButtonA) | btn(PadButton::ButtonB) |
                               btn(PadButton::LeftBumper));
  CHECK_NEAR(merged.left_stick.x, -1.0, 1e-6);
  CHECK_NEAR(merged.right_stick.y, 1.0, 1e-6);

  // Hardware stick deflection wins on its side.
  hardware.left_stick = Stick{0.0f, 1.0f};
  merged = merge_gamepad_inputs(hardware, keyboard);
  CHECK_NEAR(merged.left_stick.x, 0.0, 1e-6);
  CHECK_NEAR(merged.left_stick.y, 1.0, 1e-6);
  CHECK_NEAR(merged.right_stick.y, 1.0, 1e-6);  // hardware right stick still zero

  // Disconnected hardware contributes nothing.
  hardware.connected = false;
  merged = merge_gamepad_inputs(hardware, keyboard);
  CHECK_EQ(merged.buttons, keyboard.buttons);
  CHECK_NEAR(merged.left_stick.x, -1.0, 1e-6);
  CHECK(merged.connected);

  // End-to-end: pad Cancel + keyboard Confirm both fire.
  InputManager manager;
  RawInputFrame frame;
  frame.gamepad = make_pad(btn(PadButton::ButtonB));
  frame.keyboard.set(Key::Enter);
  manager.update(frame);
  CHECK(manager.action_held(LogicalAction::Cancel));
  CHECK(manager.action_held(LogicalAction::Confirm));

  // Hardware left stick up overrides keyboard right; in GameControls -> Up only.
  RawInputFrame frame2;
  frame2.gamepad = make_pad(0u, Stick{0.0f, 1.0f});
  frame2.keyboard.set(Key::D);
  manager.update(frame2);
  CHECK(manager.action_held(LogicalAction::Up));
  CHECK(!manager.action_held(LogicalAction::Right));
}
