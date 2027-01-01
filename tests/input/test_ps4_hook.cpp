#include <cmath>

#include "input/input.hpp"
#include "test_framework.hpp"

using namespace dg::input;

namespace {

Ps4PadSample make_sample(std::uint32_t buttons) {
  Ps4PadSample sample;
  sample.buttons = buttons;
  sample.left_x = 128;
  sample.left_y = 128;
  sample.right_x = 128;
  sample.right_y = 128;
  sample.connected = true;
  return sample;
}

RawInputFrame ps4_frame(const Ps4PadSample& sample) {
  RawInputFrame frame;
  frame.gamepad = ps4_pad_sample_to_gamepad(sample);
  return frame;
}

}  // namespace

TEST(Ps4Hook, DefaultLayoutMatchesPublicScePadButtonOffsets) {
  const Ps4PadLayout& layout = ps4_default_layout();
  CHECK_EQ(layout.cross, 0x00004000u);
  CHECK_EQ(layout.circle, 0x00002000u);
  CHECK_EQ(layout.square, 0x00008000u);
  CHECK_EQ(layout.triangle, 0x00001000u);
  CHECK_EQ(layout.up, 0x00000010u);
  CHECK_EQ(layout.right, 0x00000020u);
  CHECK_EQ(layout.down, 0x00000040u);
  CHECK_EQ(layout.left, 0x00000080u);
  CHECK_EQ(layout.l1, 0x00000400u);
  CHECK_EQ(layout.r1, 0x00000800u);
  CHECK_EQ(layout.l2, 0x00000100u);
  CHECK_EQ(layout.r2, 0x00000200u);
  CHECK_EQ(layout.l3, 0x00000002u);
  CHECK_EQ(layout.r3, 0x00000004u);
  CHECK_EQ(layout.options, 0x00000008u);
  CHECK_EQ(layout.touchpad, 0x00100000u);
}

TEST(Ps4Hook, DisconnectedSampleIsIdle) {
  Ps4PadSample sample = make_sample(ps4_default_layout().cross);
  sample.left_x = 0;
  sample.right_y = 255;
  sample.connected = false;
  const GamepadState pad = ps4_pad_sample_to_gamepad(sample);
  CHECK(!pad.connected);
  CHECK(!pad.has_any_input());
  CHECK_EQ(pad.buttons, 0u);
}

TEST(Ps4Hook, ButtonAndStickConversion) {
  const Ps4PadLayout& layout = ps4_default_layout();

  GamepadState pad = ps4_pad_sample_to_gamepad(make_sample(layout.cross));
  CHECK(pad.connected);
  CHECK(pad.is_down(PadButton::ButtonA));
  CHECK_EQ(pad.buttons, pad_button_mask(PadButton::ButtonA));

  pad = ps4_pad_sample_to_gamepad(make_sample(layout.circle));
  CHECK(pad.is_down(PadButton::ButtonB));
  pad = ps4_pad_sample_to_gamepad(make_sample(layout.square));
  CHECK(pad.is_down(PadButton::ButtonX));
  pad = ps4_pad_sample_to_gamepad(make_sample(layout.triangle));
  CHECK(pad.is_down(PadButton::ButtonY));

  pad = ps4_pad_sample_to_gamepad(make_sample(layout.up));
  CHECK(pad.is_down(PadButton::DpadNorth));
  pad = ps4_pad_sample_to_gamepad(make_sample(layout.down));
  CHECK(pad.is_down(PadButton::DpadSouth));
  pad = ps4_pad_sample_to_gamepad(make_sample(layout.left));
  CHECK(pad.is_down(PadButton::DpadWest));
  pad = ps4_pad_sample_to_gamepad(make_sample(layout.right));
  CHECK(pad.is_down(PadButton::DpadEast));

  pad = ps4_pad_sample_to_gamepad(make_sample(layout.l1));
  CHECK(pad.is_down(PadButton::LeftBumper));
  pad = ps4_pad_sample_to_gamepad(make_sample(layout.r1));
  CHECK(pad.is_down(PadButton::RightBumper));
  pad = ps4_pad_sample_to_gamepad(make_sample(layout.options));
  CHECK(pad.is_down(PadButton::ButtonEscape));
  pad = ps4_pad_sample_to_gamepad(make_sample(layout.l3));
  CHECK(pad.is_down(PadButton::LeftStickClick));
  pad = ps4_pad_sample_to_gamepad(make_sample(layout.r3));
  CHECK(pad.is_down(PadButton::RightStickClick));

  // Touchpad bit is accepted in the raw mask but has no neutral button.
  pad = ps4_pad_sample_to_gamepad(make_sample(layout.touchpad));
  CHECK_EQ(pad.buttons, 0u);

  // Sticks: 128 center, 0 left/up, 255 right/down; +y is up.
  Ps4PadSample sample = make_sample(0u);
  pad = ps4_pad_sample_to_gamepad(sample);
  CHECK_NEAR(pad.left_stick.x, 0.0, 1e-6);
  CHECK_NEAR(pad.left_stick.y, 0.0, 1e-6);
  CHECK_NEAR(pad.right_stick.x, 0.0, 1e-6);
  CHECK_NEAR(pad.right_stick.y, 0.0, 1e-6);

  sample.left_x = 255;
  sample.left_y = 0;  // up
  sample.right_x = 0;
  sample.right_y = 255;  // down
  pad = ps4_pad_sample_to_gamepad(sample);
  CHECK_NEAR(pad.left_stick.x, 1.0, 1e-6);
  CHECK_NEAR(pad.left_stick.y, 1.0, 1e-6);
  CHECK_NEAR(pad.right_stick.x, -1.0, 1e-6);
  CHECK_NEAR(pad.right_stick.y, -1.0, 1e-6);

  sample.left_x = 0;
  sample.left_y = 255;
  pad = ps4_pad_sample_to_gamepad(sample);
  CHECK_NEAR(pad.left_stick.x, -1.0, 1e-6);
  CHECK_NEAR(pad.left_stick.y, -1.0, 1e-6);

  // Triggers: byte -> [0, 1].
  sample = make_sample(0u);
  sample.l2 = 0;
  sample.r2 = 255;
  pad = ps4_pad_sample_to_gamepad(sample);
  CHECK_NEAR(pad.left_trigger, 0.0, 1e-6);
  CHECK_NEAR(pad.right_trigger, 1.0, 1e-6);
  sample.l2 = 128;
  pad = ps4_pad_sample_to_gamepad(sample);
  CHECK_NEAR(pad.left_trigger, 128.0 / 255.0, 1e-5);
}

TEST(Ps4Hook, CustomLayoutOverride) {
  Ps4PadLayout custom = ps4_default_layout();
  custom.cross = 0x00000001u;
  custom.circle = 0x00000002u;
  Ps4PadSample sample = make_sample(0x00000001u);
  GamepadState pad = ps4_pad_sample_to_gamepad(sample, custom);
  CHECK(pad.is_down(PadButton::ButtonA));
  CHECK(!pad.is_down(PadButton::ButtonB));
  // Default layout does not know bit 0x1 as a mapped face button.
  pad = ps4_pad_sample_to_gamepad(sample);
  CHECK_EQ(pad.buttons, 0u);
}

TEST(Ps4Hook, ThroughInputManagerGameControlsAndSearch) {
  const Ps4PadLayout& layout = ps4_default_layout();
  InputManager manager;  // GameControls

  Ps4PadSample sample = make_sample(layout.cross);
  manager.update(ps4_frame(sample));
  CHECK(manager.action_held(LogicalAction::Confirm));
  CHECK(manager.action_just_pressed(LogicalAction::Confirm));

  sample = make_sample(layout.circle);
  manager.update(ps4_frame(sample));
  CHECK(manager.action_held(LogicalAction::Cancel));
  CHECK(manager.action_just_released(LogicalAction::Confirm));

  sample = make_sample(layout.options);
  manager.update(ps4_frame(sample));
  CHECK(manager.action_held(LogicalAction::Menu));

  sample = make_sample(layout.l1);
  manager.update(ps4_frame(sample));
  CHECK(manager.action_held(LogicalAction::TabLeft));
  sample = make_sample(layout.r1);
  manager.update(ps4_frame(sample));
  CHECK(manager.action_held(LogicalAction::TabRight));

  sample = make_sample(layout.up);
  manager.update(ps4_frame(sample));
  CHECK(manager.action_held(LogicalAction::Up));

  // Right stick -> Camera in GameControls.
  sample = make_sample(0u);
  sample.right_x = 255;
  sample.right_y = 128;
  manager.update(ps4_frame(sample));
  CHECK(manager.action_held(LogicalAction::CameraStick));
  CHECK_NEAR(manager.state().action(LogicalAction::CameraStick).x, 1.0, 1e-5);

  // PS4 controller has no analog Move in GameControls; left stick acts as D-pad.
  sample = make_sample(0u);
  sample.left_y = 0;  // fully up
  manager.update(ps4_frame(sample));
  CHECK(manager.action_held(LogicalAction::Up));
  CHECK(!manager.action_held(LogicalAction::MoveStick));

  // Switch to SearchControls: left stick -> Move, right stick -> Camera.
  manager.set_action_set(ActionSetId::SearchControls);
  sample = make_sample(0u);
  sample.left_x = 255;
  sample.left_y = 128;
  manager.update(ps4_frame(sample));
  CHECK(manager.action_held(LogicalAction::MoveStick));
  CHECK_NEAR(manager.state().action(LogicalAction::MoveStick).x, 1.0, 1e-5);
  CHECK(!manager.action_held(LogicalAction::Right));

  sample = make_sample(layout.cross);
  manager.update(ps4_frame(sample));
  CHECK(manager.action_held(LogicalAction::Confirm));
  CHECK(manager.state().vdf_action_active(VdfAction::SearchInteract));

  // Disconnected sample in SearchControls has no effect.
  sample.connected = false;
  manager.update(ps4_frame(sample));
  CHECK(!manager.action_held(LogicalAction::Confirm));
  CHECK(manager.action_just_released(LogicalAction::Confirm));
}
