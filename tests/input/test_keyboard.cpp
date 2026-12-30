#include <cmath>
#include <initializer_list>

#include "input/input.hpp"
#include "test_framework.hpp"

using namespace dg::input;

namespace {

RawInputFrame keys_frame(std::initializer_list<Key> keys) {
  RawInputFrame frame;
  for (Key key : keys) {
    frame.keyboard.set(key);
  }
  return frame;
}

bool control_active(const GamepadState& pad, PadControl control) {
  switch (control) {
    case PadControl::ButtonA: return pad.is_down(PadButton::ButtonA);
    case PadControl::ButtonB: return pad.is_down(PadButton::ButtonB);
    case PadControl::ButtonEscape: return pad.is_down(PadButton::ButtonEscape);
    case PadControl::LeftBumper: return pad.is_down(PadButton::LeftBumper);
    case PadControl::RightBumper: return pad.is_down(PadButton::RightBumper);
    case PadControl::DpadNorth: return pad.is_down(PadButton::DpadNorth);
    case PadControl::DpadSouth: return pad.is_down(PadButton::DpadSouth);
    case PadControl::DpadEast: return pad.is_down(PadButton::DpadEast);
    case PadControl::DpadWest: return pad.is_down(PadButton::DpadWest);
    case PadControl::LeftStickUp: return pad.left_stick.y > 0.99f && pad.left_stick.x == 0.0f;
    case PadControl::LeftStickDown: return pad.left_stick.y < -0.99f && pad.left_stick.x == 0.0f;
    case PadControl::LeftStickLeft: return pad.left_stick.x < -0.99f && pad.left_stick.y == 0.0f;
    case PadControl::LeftStickRight: return pad.left_stick.x > 0.99f && pad.left_stick.y == 0.0f;
    case PadControl::RightStickUp: return pad.right_stick.y > 0.99f && pad.right_stick.x == 0.0f;
    case PadControl::RightStickDown: return pad.right_stick.y < -0.99f && pad.right_stick.x == 0.0f;
    case PadControl::RightStickLeft: return pad.right_stick.x < -0.99f && pad.right_stick.y == 0.0f;
    case PadControl::RightStickRight: return pad.right_stick.x > 0.99f && pad.right_stick.y == 0.0f;
    case PadControl::Count: break;
  }
  return false;
}

}  // namespace

TEST(Keyboard, HostKeyCodeConversions) {
  CHECK(key_from_windows_vk('A') == Key::A);
  CHECK(key_from_windows_vk('W') == Key::W);
  CHECK(key_from_windows_vk('Z') == Key::Z);
  CHECK(key_from_windows_vk(0x26) == Key::Up);
  CHECK(key_from_windows_vk(0x28) == Key::Down);
  CHECK(key_from_windows_vk(0x25) == Key::Left);
  CHECK(key_from_windows_vk(0x27) == Key::Right);
  CHECK(key_from_windows_vk(0x0D) == Key::Enter);
  CHECK(key_from_windows_vk(0x1B) == Key::Escape);
  CHECK(key_from_windows_vk(0x08) == Key::Backspace);
  CHECK(key_from_windows_vk(0x20) == Key::Space);
  CHECK(key_from_windows_vk(0x09) == Key::Tab);
  CHECK(key_from_windows_vk(0x21) == Key::PageUp);
  CHECK(key_from_windows_vk(0x22) == Key::PageDown);
  CHECK(!key_from_windows_vk(0x70).has_value());  // VK_F1 unmapped
  CHECK(!key_from_windows_vk('1').has_value());
  CHECK(!key_from_windows_vk(0x00).has_value());

  CHECK(key_from_linux_evdev(30) == Key::A);
  CHECK(key_from_linux_evdev(17) == Key::W);
  CHECK(key_from_linux_evdev(31) == Key::S);
  CHECK(key_from_linux_evdev(32) == Key::D);
  CHECK(key_from_linux_evdev(23) == Key::I);
  CHECK(key_from_linux_evdev(36) == Key::J);
  CHECK(key_from_linux_evdev(37) == Key::K);
  CHECK(key_from_linux_evdev(38) == Key::L);
  CHECK(key_from_linux_evdev(28) == Key::Enter);
  CHECK(key_from_linux_evdev(1) == Key::Escape);
  CHECK(key_from_linux_evdev(14) == Key::Backspace);
  CHECK(key_from_linux_evdev(57) == Key::Space);
  CHECK(key_from_linux_evdev(15) == Key::Tab);
  CHECK(key_from_linux_evdev(104) == Key::PageUp);
  CHECK(key_from_linux_evdev(109) == Key::PageDown);
  CHECK(key_from_linux_evdev(103) == Key::Up);
  CHECK(key_from_linux_evdev(105) == Key::Left);
  CHECK(key_from_linux_evdev(106) == Key::Right);
  CHECK(key_from_linux_evdev(108) == Key::Down);
  CHECK(!key_from_linux_evdev(2).has_value());  // KEY_1 unmapped
  CHECK(!key_from_linux_evdev(0).has_value());

  // Round-trip through the virtual pad as a host backend would.
  KeyboardState win_keys;
  win_keys.set(*key_from_windows_vk('W'));
  const GamepadState pad = KeyboardMapper().map(win_keys);
  CHECK(pad.connected);
  CHECK(pad.left_stick.y > 0.99f);

  KeyboardState linux_keys;
  linux_keys.set(*key_from_linux_evdev(30));  // KEY_A
  const GamepadState pad2 = KeyboardMapper().map(linux_keys);
  CHECK(pad2.left_stick.x < -0.99f);
}

TEST(Keyboard, DefaultConfigCoversAllBindings) {
  const KeyboardConfig config = default_keyboard_config();
  CHECK_EQ(config.bindings.size(), 23u);
  KeyboardMapper mapper(config);
  std::uint64_t seen_keys = 0;
  for (const KeyboardBinding& binding : config.bindings) {
    CHECK((seen_keys & key_bit(binding.key)) == 0u);
    seen_keys |= key_bit(binding.key);
    KeyboardState keys;
    keys.set(binding.key);
    const GamepadState pad = mapper.map(keys);
    CHECK(pad.connected);
    CHECK(control_active(pad, binding.control));
  }
  std::size_t bit_count = 0;
  for (std::uint8_t i = 0; i < static_cast<std::uint8_t>(Key::Count); ++i) {
    if ((seen_keys & key_bit(static_cast<Key>(i))) != 0u) {
      ++bit_count;
    }
  }
  CHECK_EQ(bit_count, 23u);

  const GamepadState idle = mapper.map(KeyboardState{});
  CHECK(!idle.connected);
  CHECK_EQ(idle.buttons, 0u);
  CHECK_NEAR(idle.left_stick.x, 0.0, 1e-6);
  CHECK_NEAR(idle.right_stick.y, 0.0, 1e-6);

  // Labels exist for all enum values.
  for (std::uint8_t i = 0; i < static_cast<std::uint8_t>(Key::Count); ++i) {
    const char* name = key_name(static_cast<Key>(i));
    CHECK(name != nullptr && name[0] != '\0');
    CHECK(std::string(name) != "Unknown");
  }
  for (std::uint8_t i = 0; i < static_cast<std::uint8_t>(PadControl::Count); ++i) {
    const char* name = pad_control_name(static_cast<PadControl>(i));
    CHECK(name != nullptr && name[0] != '\0');
    CHECK(std::string(name) != "Unknown");
  }
}

TEST(Keyboard, GameControlsMapping) {
  InputManager manager;  // default GameControls

  manager.update(keys_frame({Key::Enter}));
  CHECK(manager.action_held(LogicalAction::Confirm));
  CHECK(manager.action_just_pressed(LogicalAction::Confirm));
  CHECK(!manager.action_held(LogicalAction::Cancel));

  manager.update(keys_frame({Key::Space}));
  CHECK(manager.action_held(LogicalAction::Confirm));
  CHECK(!manager.action_just_pressed(LogicalAction::Confirm));

  manager.update(keys_frame({Key::E}));
  CHECK(manager.action_held(LogicalAction::Confirm));

  manager.update(keys_frame({Key::Backspace}));
  CHECK(manager.action_held(LogicalAction::Cancel));
  CHECK(manager.action_just_released(LogicalAction::Confirm));

  manager.update(keys_frame({Key::X}));
  CHECK(manager.action_held(LogicalAction::Cancel));

  manager.update(keys_frame({Key::Escape}));
  CHECK(manager.action_held(LogicalAction::Menu));

  manager.update(keys_frame({Key::M}));
  CHECK(manager.action_held(LogicalAction::Menu));

  manager.update(keys_frame({Key::Q}));
  CHECK(manager.action_held(LogicalAction::TabLeft));
  manager.update(keys_frame({Key::PageUp}));
  CHECK(manager.action_held(LogicalAction::TabLeft));

  manager.update(keys_frame({Key::R}));
  CHECK(manager.action_held(LogicalAction::TabRight));
  manager.update(keys_frame({Key::PageDown}));
  CHECK(manager.action_held(LogicalAction::TabRight));

  // Arrows -> D-pad -> menu directions.
  manager.update(keys_frame({Key::Up}));
  CHECK(manager.action_held(LogicalAction::Up));
  manager.update(keys_frame({Key::Down}));
  CHECK(manager.action_held(LogicalAction::Down));
  manager.update(keys_frame({Key::Left}));
  CHECK(manager.action_held(LogicalAction::Left));
  manager.update(keys_frame({Key::Right}));
  CHECK(manager.action_held(LogicalAction::Right));

  // WASD -> left stick -> GameControls stick-in-dpad-mode directions.
  manager.update(keys_frame({Key::W}));
  CHECK(manager.action_held(LogicalAction::Up));
  manager.update(keys_frame({Key::S}));
  CHECK(manager.action_held(LogicalAction::Down));
  manager.update(keys_frame({Key::A}));
  CHECK(manager.action_held(LogicalAction::Left));
  manager.update(keys_frame({Key::D}));
  CHECK(manager.action_held(LogicalAction::Right));

  // MoveStick is not part of GameControls.
  manager.update(keys_frame({Key::W}));
  CHECK(!manager.action_held(LogicalAction::MoveStick));

  // IJKL -> right stick -> CameraStick.
  manager.update(keys_frame({Key::I}));
  CHECK(manager.action_held(LogicalAction::CameraStick));
  CHECK_NEAR(manager.state().action(LogicalAction::CameraStick).y, 1.0, 1e-5);
  manager.update(keys_frame({Key::K}));
  CHECK_NEAR(manager.state().action(LogicalAction::CameraStick).y, -1.0, 1e-5);
  manager.update(keys_frame({Key::J}));
  CHECK_NEAR(manager.state().action(LogicalAction::CameraStick).x, -1.0, 1e-5);
  manager.update(keys_frame({Key::L}));
  CHECK_NEAR(manager.state().action(LogicalAction::CameraStick).x, 1.0, 1e-5);
  manager.update(keys_frame({Key::I, Key::L}));
  CHECK_NEAR(manager.state().action(LogicalAction::CameraStick).magnitude, 1.0, 1e-5);
  CHECK(manager.state().action(LogicalAction::CameraStick).x > 0.7f);
  CHECK(manager.state().action(LogicalAction::CameraStick).y > 0.7f);

  // Combined keys preserve edges per action.
  manager.update(keys_frame({Key::Enter, Key::Q}));
  CHECK(manager.action_just_pressed(LogicalAction::Confirm));
  CHECK(manager.action_just_pressed(LogicalAction::TabLeft));
}

TEST(Keyboard, SearchControlsMapping) {
  InputManager manager;
  manager.set_action_set(ActionSetId::SearchControls);

  // WASD drives analog Move in SearchControls, not digital Search_Up.
  manager.update(keys_frame({Key::W}));
  CHECK(manager.action_held(LogicalAction::MoveStick));
  CHECK_NEAR(manager.state().action(LogicalAction::MoveStick).y, 1.0, 1e-5);
  CHECK_NEAR(manager.state().action(LogicalAction::MoveStick).x, 0.0, 1e-5);
  CHECK(!manager.action_held(LogicalAction::Up));
  CHECK(!manager.state().vdf_action_active(VdfAction::SearchUp));

  manager.update(keys_frame({Key::A}));
  CHECK_NEAR(manager.state().action(LogicalAction::MoveStick).x, -1.0, 1e-5);
  manager.update(keys_frame({Key::S}));
  CHECK_NEAR(manager.state().action(LogicalAction::MoveStick).y, -1.0, 1e-5);
  manager.update(keys_frame({Key::D}));
  CHECK_NEAR(manager.state().action(LogicalAction::MoveStick).x, 1.0, 1e-5);

  // Arrows drive D-pad directions in SearchControls.
  manager.update(keys_frame({Key::Up}));
  CHECK(manager.action_held(LogicalAction::Up));
  CHECK(!manager.action_held(LogicalAction::MoveStick));
  CHECK(manager.state().vdf_action_active(VdfAction::SearchUp));
  manager.update(keys_frame({Key::Down}));
  CHECK(manager.action_held(LogicalAction::Down));
  manager.update(keys_frame({Key::Left}));
  CHECK(manager.action_held(LogicalAction::Left));
  manager.update(keys_frame({Key::Right}));
  CHECK(manager.action_held(LogicalAction::Right));

  // IJKL -> CameraStick.
  manager.update(keys_frame({Key::I}));
  CHECK_NEAR(manager.state().action(LogicalAction::CameraStick).y, 1.0, 1e-5);

  // Face/switch mappings carry into SearchControls names.
  manager.update(keys_frame({Key::Enter}));
  CHECK(manager.action_held(LogicalAction::Confirm));
  CHECK(manager.state().vdf_action_active(VdfAction::SearchInteract));
  CHECK(!manager.state().vdf_action_active(VdfAction::GameInteract));
  manager.update(keys_frame({Key::Backspace}));
  CHECK(manager.action_held(LogicalAction::Cancel));
  CHECK(manager.state().vdf_action_active(VdfAction::SearchBack));
  manager.update(keys_frame({Key::Escape}));
  CHECK(manager.action_held(LogicalAction::Menu));
  manager.update(keys_frame({Key::PageDown}));
  CHECK(manager.action_held(LogicalAction::TabRight));
  manager.update(keys_frame({Key::PageUp}));
  CHECK(manager.action_held(LogicalAction::TabLeft));

  // Unmapped keys do nothing.
  manager.update(keys_frame({Key::Z, Key::Tab}));
  for (LogicalAction action : kAllLogicalActions) {
    CHECK(!manager.action_held(action));
  }
}

TEST(Keyboard, CustomKeyboardConfig) {
  KeyboardConfig config;
  config.bindings.push_back(KeyboardBinding{Key::Z, PadControl::ButtonA});
  config.bindings.push_back(KeyboardBinding{Key::C, PadControl::DpadEast});
  InputManager manager(InputConfig{}, config);

  manager.update(keys_frame({Key::Enter}));
  CHECK(!manager.action_held(LogicalAction::Confirm));
  manager.update(keys_frame({Key::Z}));
  CHECK(manager.action_held(LogicalAction::Confirm));
  manager.update(keys_frame({Key::C}));
  CHECK(manager.action_held(LogicalAction::Right));
  CHECK(!manager.action_held(LogicalAction::Confirm));
}
