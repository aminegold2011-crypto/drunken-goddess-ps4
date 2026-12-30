#include <vector>

#include "input/input.hpp"
#include "test_framework.hpp"

using namespace dg::input;

namespace {

RawInputFrame pad_buttons_frame(std::uint32_t buttons) {
  RawInputFrame frame;
  frame.gamepad.buttons = buttons;
  frame.gamepad.connected = true;
  return frame;
}

}  // namespace

TEST(ScriptedBackend, DeterministicFrameSequence) {
  ScriptedInputBackend backend;
  CHECK_EQ(backend.frame_count(), 0u);
  CHECK(backend.exhausted());
  RawInputFrame out;
  out.keyboard.set(Key::Z);
  CHECK(!backend.poll(out));
  CHECK_EQ(out.keyboard.bits, 0u);

  backend.push_idle(2);
  backend.push_key(Key::Enter);
  backend.push_button(PadButton::ButtonA, Stick{0.5f, 0.0f}, Stick{0.0f, 0.25f});
  backend.push_keys({Key::W, Key::Space});
  CHECK_EQ(backend.frame_count(), 5u);
  CHECK_EQ(backend.remaining(), 5u);
  CHECK(!backend.exhausted());

  RawInputFrame frame;
  CHECK(backend.poll(frame));
  CHECK_EQ(frame.keyboard.bits, 0u);
  CHECK(!frame.gamepad.connected);
  CHECK(backend.poll(frame));
  CHECK_EQ(frame.keyboard.bits, 0u);
  CHECK(backend.poll(frame));
  CHECK(frame.keyboard.is_down(Key::Enter));
  CHECK(!frame.gamepad.connected);
  CHECK(backend.poll(frame));
  CHECK(frame.gamepad.connected);
  CHECK(frame.gamepad.is_down(PadButton::ButtonA));
  CHECK_NEAR(frame.gamepad.left_stick.x, 0.5, 1e-6);
  CHECK_NEAR(frame.gamepad.right_stick.y, 0.25, 1e-6);
  CHECK(backend.poll(frame));
  CHECK(frame.keyboard.is_down(Key::W));
  CHECK(frame.keyboard.is_down(Key::Space));
  CHECK_EQ(backend.remaining(), 0u);
  CHECK(backend.exhausted());

  // Exhausted poll returns false with an idle frame.
  out.keyboard.set(Key::Z);
  out.gamepad.connected = true;
  CHECK(!backend.poll(out));
  CHECK_EQ(out.keyboard.bits, 0u);
  CHECK(!out.gamepad.connected);

  // Reset rewinds deterministically.
  backend.reset();
  CHECK_EQ(backend.cursor(), 0u);
  CHECK_EQ(backend.remaining(), 5u);
  CHECK(backend.poll(frame));
  CHECK_EQ(frame.keyboard.bits, 0u);

  // Loop wraps to frame 0 once exhausted.
  backend.reset();
  backend.set_loop(true);
  CHECK(backend.loop());
  for (int i = 0; i < 5; ++i) {
    CHECK(backend.poll(frame));
  }
  CHECK(!backend.exhausted());
  CHECK(backend.poll(frame));  // wraps to idle frame 0
  CHECK_EQ(frame.keyboard.bits, 0u);
  CHECK(backend.poll(frame));  // idle frame 1
  CHECK_EQ(frame.keyboard.bits, 0u);
  CHECK(backend.poll(frame));  // Enter frame
  CHECK(frame.keyboard.is_down(Key::Enter));
}

TEST(ScriptedBackend, VectorConstructorMatchesPushedFrames) {
  std::vector<RawInputFrame> frames;
  frames.push_back(pad_buttons_frame(pad_button_mask(PadButton::ButtonA)));
  frames.push_back(RawInputFrame{});
  ScriptedInputBackend backend(frames);
  CHECK_EQ(backend.frame_count(), 2u);
  CHECK_EQ(backend.frames().size(), 2u);
  RawInputFrame out;
  CHECK(backend.poll(out));
  CHECK(out.gamepad.is_down(PadButton::ButtonA));
  CHECK(backend.poll(out));
  CHECK(!out.gamepad.connected);
  CHECK(!backend.poll(out));
}

TEST(ScriptedBackend, EdgesAndHeldFramesThroughInputManager) {
  ScriptedInputBackend backend;
  backend.push_key(Key::Enter);  // press
  backend.push_key(Key::Enter);  // hold
  backend.push_idle();           // release
  backend.push_idle();
  backend.push_key(Key::Space);  // press again

  InputManager manager;
  CHECK(manager.update_from(backend));
  CHECK(manager.action_held(LogicalAction::Confirm));
  CHECK(manager.action_just_pressed(LogicalAction::Confirm));
  CHECK(!manager.action_just_released(LogicalAction::Confirm));
  CHECK_EQ(manager.state().action(LogicalAction::Confirm).held_frames, 1u);
  CHECK_EQ(manager.state().frame_index, 1u);

  CHECK(manager.update_from(backend));
  CHECK(manager.action_held(LogicalAction::Confirm));
  CHECK(!manager.action_just_pressed(LogicalAction::Confirm));
  CHECK(!manager.action_just_released(LogicalAction::Confirm));
  CHECK_EQ(manager.state().action(LogicalAction::Confirm).held_frames, 2u);

  CHECK(manager.update_from(backend));
  CHECK(!manager.action_held(LogicalAction::Confirm));
  CHECK(!manager.action_just_pressed(LogicalAction::Confirm));
  CHECK(manager.action_just_released(LogicalAction::Confirm));
  CHECK_EQ(manager.state().action(LogicalAction::Confirm).held_frames, 0u);

  CHECK(manager.update_from(backend));
  CHECK(!manager.action_just_released(LogicalAction::Confirm));

  CHECK(manager.update_from(backend));
  CHECK(manager.action_held(LogicalAction::Confirm));
  CHECK(manager.action_just_pressed(LogicalAction::Confirm));
  CHECK_EQ(manager.state().frame_index, 5u);

  // Exhausted backend -> false, treated as idle frame -> release edge.
  CHECK(!manager.update_from(backend));
  CHECK(!manager.action_held(LogicalAction::Confirm));
  CHECK(manager.action_just_released(LogicalAction::Confirm));
  CHECK_EQ(manager.state().frame_index, 6u);
}

TEST(ScriptedBackend, AutoRepeatSchedule) {
  InputConfig config;
  config.repeat_delay_frames = 3;
  config.repeat_interval_frames = 2;
  ScriptedInputBackend backend;
  for (int i = 0; i < 10; ++i) {
    backend.push_button(PadButton::ButtonA);
  }
  InputManager manager(config);
  const bool expected_repeat[10] = {false, false, false, true, false,
                                    true,  false, true,  false, true};
  for (int i = 0; i < 10; ++i) {
    CHECK(manager.update_from(backend));
    const ActionState& state = manager.state().action(LogicalAction::Confirm);
    CHECK(state.held);
    CHECK_EQ(state.held_frames, static_cast<std::uint32_t>(i + 1));
    CHECK_EQ(state.just_pressed, i == 0);
    CHECK_EQ(state.repeated, expected_repeat[i]);
    CHECK(!state.just_released);
  }
}

TEST(ScriptedBackend, AutoRepeatDisabledAndReleaseStops) {
  InputConfig disabled_delay;
  disabled_delay.repeat_delay_frames = 0;
  disabled_delay.repeat_interval_frames = 2;
  ScriptedInputBackend backend;
  for (int i = 0; i < 8; ++i) {
    backend.push_button(PadButton::ButtonA);
  }
  InputManager manager(disabled_delay);
  for (int i = 0; i < 8; ++i) {
    manager.update_from(backend);
    CHECK(!manager.state().action(LogicalAction::Confirm).repeated);
  }
  // 9th frame idle -> release.
  manager.update(RawInputFrame{});
  CHECK(manager.action_just_released(LogicalAction::Confirm));

  InputConfig disabled_interval;
  disabled_interval.repeat_delay_frames = 2;
  disabled_interval.repeat_interval_frames = 0;
  InputManager manager2(disabled_interval);
  for (int i = 0; i < 6; ++i) {
    manager2.update(pad_buttons_frame(pad_button_mask(PadButton::ButtonA)));
    CHECK(!manager2.state().action(LogicalAction::Confirm).repeated);
  }

  // Auto-repeat stops after a release and restarts with a fresh delay.
  InputConfig config;
  config.repeat_delay_frames = 2;
  config.repeat_interval_frames = 1;
  InputManager manager3(config);
  for (int i = 0; i < 4; ++i) {
    manager3.update(pad_buttons_frame(pad_button_mask(PadButton::ButtonA)));
  }
  CHECK(manager3.state().action(LogicalAction::Confirm).repeated);  // held_frames 4
  manager3.update(RawInputFrame{});
  CHECK(manager3.action_just_released(LogicalAction::Confirm));
  manager3.update(pad_buttons_frame(pad_button_mask(PadButton::ButtonA)));
  CHECK(manager3.action_just_pressed(LogicalAction::Confirm));
  CHECK(!manager3.state().action(LogicalAction::Confirm).repeated);
  manager3.update(pad_buttons_frame(pad_button_mask(PadButton::ButtonA)));
  CHECK(!manager3.state().action(LogicalAction::Confirm).repeated);
  manager3.update(pad_buttons_frame(pad_button_mask(PadButton::ButtonA)));
  CHECK(manager3.state().action(LogicalAction::Confirm).repeated);
}

TEST(ScriptedBackend, TimedRepeatMatchesRecoveredUinavFixtures) {
  // Native UINavPCComponent float32 repeat chain (p46 analysis/rev/input_vectors
  // fixtures): 0.5 s hold wait (0x3f000000), 0.15 s chain (0x3e19999a).
  InputConfig recovered;
  CHECK_NEAR(recovered.repeat_delay_seconds, 0.5, 1e-7);
  CHECK_NEAR(recovered.repeat_interval_seconds, 0.15, 1e-7);
  struct Case {
    double dt;
    int ticks;
    int fires;
  };
  const Case cases[] = {
      {1.0 / 60.0, 120, 11}, {0.02, 120, 13}, {0.01, 120, 5},
      {1.0 / 30.0, 120, 24}, {0.05, 40, 11}, {0.5, 12, 12}, {0.15, 30, 27},
  };
  for (const Case& c : cases) {
    InputManager manager;
    RawInputFrame held = pad_buttons_frame(pad_button_mask(PadButton::DpadNorth));
    int fires = 0;
    int hold_wait_fires = 0;
    for (int i = 0; i < c.ticks; ++i) {
      const std::uint8_t before = manager.repeat_state(LogicalAction::Up);
      manager.update(held, c.dt);
      const ActionState& state = manager.state().action(LogicalAction::Up);
      CHECK(state.held);
      CHECK_EQ(state.just_pressed, i == 0);
      if (state.repeated) {
        ++fires;
        // The hold-wait phase emits the first repeat exactly once. With a
        // dt >= 0.5 s the press and first repeat happen in the same update, so
        // the pre-update state is still 0 (just pressed entering state 1).
        if (before != 2) {
          ++hold_wait_fires;
        }
        CHECK_EQ(manager.repeat_state(LogicalAction::Up), std::uint8_t{2});
      }
    }
    CHECK_EQ(fires, c.fires);
    if (fires > 0) {
      CHECK_EQ(manager.repeat_state(LogicalAction::Up), std::uint8_t{2});
      // Exactly the first repeat is emitted by the 0.5 s hold-wait phase; the
      // rest chain at the 0.15 s interval.
      CHECK_EQ(hold_wait_fires, 1);
    }
  }
  // Release resets the repeat chain, and a fresh press restarts the delay.
  InputManager manager;
  RawInputFrame held = pad_buttons_frame(pad_button_mask(PadButton::ButtonA));
  for (int i = 0; i < 29; ++i) {
    manager.update(held, 1.0 / 60.0);
    CHECK(!manager.state().action(LogicalAction::Confirm).repeated);
  }
  manager.update(held, 1.0 / 60.0);
  CHECK(manager.state().action(LogicalAction::Confirm).repeated);
  CHECK_EQ(manager.repeat_state(LogicalAction::Confirm), std::uint8_t{2});
  manager.update(RawInputFrame{}, 1.0 / 60.0);
  CHECK(manager.action_just_released(LogicalAction::Confirm));
  CHECK_EQ(manager.repeat_state(LogicalAction::Confirm), std::uint8_t{0});
  CHECK_NEAR(manager.repeat_timer_seconds(LogicalAction::Confirm), 0.0, 1e-9);
  manager.update(held, 1.0 / 60.0);
  CHECK(manager.action_just_pressed(LogicalAction::Confirm));
  CHECK(!manager.state().action(LogicalAction::Confirm).repeated);
  // Timed repeat can also be disabled by zero thresholds.
  InputConfig disabled;
  disabled.repeat_delay_seconds = 0.0f;
  InputManager manager2(disabled);
  for (int i = 0; i < 120; ++i) {
    manager2.update(held, 1.0 / 60.0);
    CHECK(!manager2.state().action(LogicalAction::Confirm).repeated);
  }
  // Keyboard mapping feeds the same timed repeat path (arrows -> D-pad).
  RawInputFrame arrow;
  arrow.keyboard.set(Key::Down);
  InputManager keyboard_manager;
  int nav_fires = 0;
  for (int i = 0; i < 120; ++i) {
    keyboard_manager.update(arrow, 1.0 / 60.0);
    if (keyboard_manager.action_repeated(LogicalAction::Down)) {
      ++nav_fires;
    }
  }
  CHECK_EQ(nav_fires, 11);
}

TEST(ScriptedBackend, ActionSetSwitchSuppressesEdges) {
  InputManager manager;
  // Press Confirm in GameControls.
  manager.update(pad_buttons_frame(pad_button_mask(PadButton::ButtonA)));
  CHECK(manager.action_held(LogicalAction::Confirm));
  CHECK(manager.action_just_pressed(LogicalAction::Confirm));
  CHECK(manager.state().vdf_action_active(VdfAction::GameInteract));

  // Switch set while button remains held: held in SearchControls, no edges.
  manager.set_action_set(ActionSetId::SearchControls);
  CHECK(manager.action_set() == ActionSetId::SearchControls);
  manager.update(pad_buttons_frame(pad_button_mask(PadButton::ButtonA)));
  CHECK(manager.action_held(LogicalAction::Confirm));
  CHECK(!manager.action_just_pressed(LogicalAction::Confirm));
  CHECK(!manager.action_just_released(LogicalAction::Confirm));
  CHECK(!manager.action_repeated(LogicalAction::Confirm));
  CHECK_EQ(manager.state().action(LogicalAction::Confirm).held_frames, 1u);
  CHECK(manager.state().vdf_action_active(VdfAction::SearchInteract));
  CHECK(!manager.state().vdf_action_active(VdfAction::GameInteract));

  // Next held frame keeps history.
  manager.update(pad_buttons_frame(pad_button_mask(PadButton::ButtonA)));
  CHECK(!manager.action_just_pressed(LogicalAction::Confirm));
  CHECK_EQ(manager.state().action(LogicalAction::Confirm).held_frames, 2u);

  // Release fires just_released normally.
  manager.update(RawInputFrame{});
  CHECK(manager.action_just_released(LogicalAction::Confirm));

  // Switching back while idle produces no spurious edges.
  manager.set_action_set(ActionSetId::GameControls);
  manager.update(RawInputFrame{});
  CHECK(!manager.action_just_pressed(LogicalAction::Confirm));
  CHECK(!manager.action_just_released(LogicalAction::Confirm));

  // Switch while held then release in the new set still reports release.
  manager.update(pad_buttons_frame(pad_button_mask(PadButton::ButtonA)));
  CHECK(manager.action_just_pressed(LogicalAction::Confirm));
  manager.set_action_set(ActionSetId::SearchControls);
  manager.update(pad_buttons_frame(pad_button_mask(PadButton::ButtonA)));
  CHECK(!manager.action_just_pressed(LogicalAction::Confirm));
  CHECK(manager.action_held(LogicalAction::Confirm));
  manager.update(RawInputFrame{});
  CHECK(manager.action_just_released(LogicalAction::Confirm));

  // Setting the same set does not suppress future edges.
  manager.set_action_set(ActionSetId::SearchControls);
  manager.update(pad_buttons_frame(pad_button_mask(PadButton::ButtonA)));
  CHECK(manager.action_just_pressed(LogicalAction::Confirm));

  // Switching before the first update does not suppress the first press.
  InputManager fresh;
  fresh.set_action_set(ActionSetId::SearchControls);
  fresh.update(pad_buttons_frame(pad_button_mask(PadButton::ButtonA)));
  CHECK(fresh.action_just_pressed(LogicalAction::Confirm));
}

TEST(ScriptedBackend, ResetRestartsHistory) {
  InputManager manager;
  manager.update(pad_buttons_frame(pad_button_mask(PadButton::ButtonA)));
  CHECK(manager.action_just_pressed(LogicalAction::Confirm));
  manager.update(pad_buttons_frame(pad_button_mask(PadButton::ButtonA)));
  CHECK(!manager.action_just_pressed(LogicalAction::Confirm));

  manager.reset();
  CHECK_EQ(manager.state().frame_index, 0u);
  CHECK(!manager.action_held(LogicalAction::Confirm));
  CHECK(manager.action_set() == ActionSetId::GameControls);

  manager.update(pad_buttons_frame(pad_button_mask(PadButton::ButtonA)));
  CHECK(manager.action_held(LogicalAction::Confirm));
  CHECK(manager.action_just_pressed(LogicalAction::Confirm));
  CHECK_EQ(manager.state().frame_index, 1u);
  CHECK_EQ(manager.state().action(LogicalAction::Confirm).held_frames, 1u);
}

TEST(ScriptedBackend, FullScriptedScenarioSequence) {
  // A deterministic mixed keyboard + gamepad scenario across both sets.
  ScriptedInputBackend backend;
  backend.push_keys({Key::Up});  // frame 1: Game Up
  backend.push_button(PadButton::ButtonA);  // frame 2: Game Confirm
  backend.push_button(PadButton::ButtonA);  // frame 3: hold
  backend.push_idle();                      // frame 4: release
  backend.push_keys({Key::W, Key::I});       // frame 5: Search Move + Camera
  backend.push_idle();                      // frame 6: idle

  InputManager manager;
  manager.set_action_set(ActionSetId::GameControls);

  CHECK(manager.update_from(backend));
  CHECK(manager.action_just_pressed(LogicalAction::Up));
  CHECK(!manager.action_held(LogicalAction::Confirm));

  CHECK(manager.update_from(backend));
  CHECK(manager.action_just_released(LogicalAction::Up));
  CHECK(manager.action_just_pressed(LogicalAction::Confirm));

  CHECK(manager.update_from(backend));
  CHECK(manager.action_held(LogicalAction::Confirm));
  CHECK(!manager.action_just_pressed(LogicalAction::Confirm));

  CHECK(manager.update_from(backend));
  CHECK(manager.action_just_released(LogicalAction::Confirm));

  manager.set_action_set(ActionSetId::SearchControls);
  CHECK(manager.update_from(backend));
  const ActionState& move = manager.state().action(LogicalAction::MoveStick);
  const ActionState& camera = manager.state().action(LogicalAction::CameraStick);
  CHECK(move.held);
  // Edges are suppressed on the set-switch frame, so held without just_pressed.
  CHECK(!move.just_pressed);
  CHECK_NEAR(move.y, 1.0, 1e-5);
  CHECK(camera.held);
  CHECK(!camera.just_pressed);
  CHECK_NEAR(camera.y, 1.0, 1e-5);
  CHECK(!manager.action_held(LogicalAction::Confirm));

  CHECK(manager.update_from(backend));
  CHECK(!manager.action_held(LogicalAction::MoveStick));
  CHECK(!manager.action_held(LogicalAction::CameraStick));
  CHECK(manager.action_just_released(LogicalAction::MoveStick));
  CHECK(manager.action_just_released(LogicalAction::CameraStick));
  CHECK(!manager.update_from(backend));
  CHECK_EQ(manager.state().frame_index, 7u);
}
