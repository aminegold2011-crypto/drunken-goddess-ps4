// Host tests for the PS4 DualShock 4 input backend (s04).
//
// The OpenOrbis calls live in src/input/ps4_input.cpp, compiled here against
// tests/input/fake_orbis/orbis/Pad.h + fake_sce_pad.cpp. Exercises the real
// ScePadSource field copy and call sequence, Ps4InputBackend lifecycle/retry
// logic, and the full OrbisPadData -> InputManager mapping path against the
// c07 action/value map in both GameControls and SearchControls.
#include <cstdint>
#include <memory>

#include "fake_sce_pad.hpp"
#include "input/input.hpp"
#include "input/ps4_input_sce.hpp"
#include "test_framework.hpp"

using namespace dg::input;

namespace {

OrbisPadData pad_data(std::uint32_t buttons = 0u) {
  OrbisPadData data{};
  data.buttons = buttons;
  data.leftStick.x = 128;
  data.leftStick.y = 128;
  data.rightStick.x = 128;
  data.rightStick.y = 128;
  data.connected = 1;
  return data;
}

void feed(Ps4InputSession& session, const OrbisPadData& data) {
  fake_sce::state().read_state_data = data;
  CHECK(session.poll());
}

bool no_action_held(const FrameState& state) {
  for (LogicalAction action : kAllLogicalActions) {
    if (state.action(action).held) {
      return false;
    }
  }
  return true;
}

bool only_action_held(const FrameState& state, LogicalAction expected) {
  for (LogicalAction action : kAllLogicalActions) {
    if (state.action(action).held != (action == expected)) {
      return false;
    }
  }
  return true;
}

struct ButtonMapping {
  const char* control;
  std::uint32_t mask;
  LogicalAction action;
  VdfAction game_vdf;
  VdfAction search_vdf;
};

// c07 verified DS4 button/value map (analysis/input/ps4_mapping.json on
// origin/agent-41/c07, SHA-256
// bf5fc7b252fc914a1cce62bce5fac2ffcfcf64a63afa1af1ce7ba3e0f7a2bd75).
// Masks come from OpenOrbis v0.5.4 include/orbis/_types/pad.h OrbisPadButton.
const ButtonMapping kButtonMappings[] = {
    {"cross", ORBIS_PAD_BUTTON_CROSS, LogicalAction::Confirm, VdfAction::GameInteract,
     VdfAction::SearchInteract},
    {"circle", ORBIS_PAD_BUTTON_CIRCLE, LogicalAction::Cancel, VdfAction::GameBack,
     VdfAction::SearchBack},
    {"dpad_up", ORBIS_PAD_BUTTON_UP, LogicalAction::Up, VdfAction::GameUp,
     VdfAction::SearchUp},
    {"dpad_down", ORBIS_PAD_BUTTON_DOWN, LogicalAction::Down, VdfAction::GameDown,
     VdfAction::SearchDown},
    {"dpad_right", ORBIS_PAD_BUTTON_RIGHT, LogicalAction::Right, VdfAction::GameRight,
     VdfAction::SearchRight},
    {"dpad_left", ORBIS_PAD_BUTTON_LEFT, LogicalAction::Left, VdfAction::GameLeft,
     VdfAction::SearchLeft},
    {"l1", ORBIS_PAD_BUTTON_L1, LogicalAction::TabLeft, VdfAction::GameTabLeft,
     VdfAction::SearchTabLeft},
    {"r1", ORBIS_PAD_BUTTON_R1, LogicalAction::TabRight, VdfAction::GameTabRight,
     VdfAction::SearchTabRight},
    {"options", ORBIS_PAD_BUTTON_OPTIONS, LogicalAction::Menu, VdfAction::GameMenu,
     VdfAction::SearchMenu},
};

}  // namespace

// ---------------------------------------------------------------------------
// OpenOrbis constants / layouts
// ---------------------------------------------------------------------------

TEST(Ps4Backend, ConstantsAndLayoutMatchFakeOpenOrbisHeader) {
  CHECK_EQ(kPs4PadPortTypeStandard, ORBIS_PAD_PORT_TYPE_STANDARD);
  CHECK_EQ(kPs4PadPortTypeStandard, 0);
  CHECK_EQ(kPs4PadPortTypeSpecial, ORBIS_PAD_PORT_TYPE_SPECIAL);
  CHECK_EQ(kPs4PadPortTypeSpecial, 2);
  CHECK_STREQ(kPs4ControllerType, "controller_ps4");
  CHECK_STREQ(kPs4ControllerTitle, "DUALSHOCK 4");

  const Ps4PadLayout& layout = ps4_default_layout();
  CHECK_EQ(layout.cross, static_cast<std::uint32_t>(ORBIS_PAD_BUTTON_CROSS));
  CHECK_EQ(layout.circle, static_cast<std::uint32_t>(ORBIS_PAD_BUTTON_CIRCLE));
  CHECK_EQ(layout.square, static_cast<std::uint32_t>(ORBIS_PAD_BUTTON_SQUARE));
  CHECK_EQ(layout.triangle, static_cast<std::uint32_t>(ORBIS_PAD_BUTTON_TRIANGLE));
  CHECK_EQ(layout.up, static_cast<std::uint32_t>(ORBIS_PAD_BUTTON_UP));
  CHECK_EQ(layout.right, static_cast<std::uint32_t>(ORBIS_PAD_BUTTON_RIGHT));
  CHECK_EQ(layout.down, static_cast<std::uint32_t>(ORBIS_PAD_BUTTON_DOWN));
  CHECK_EQ(layout.left, static_cast<std::uint32_t>(ORBIS_PAD_BUTTON_LEFT));
  CHECK_EQ(layout.l1, static_cast<std::uint32_t>(ORBIS_PAD_BUTTON_L1));
  CHECK_EQ(layout.r1, static_cast<std::uint32_t>(ORBIS_PAD_BUTTON_R1));
  CHECK_EQ(layout.l2, static_cast<std::uint32_t>(ORBIS_PAD_BUTTON_L2));
  CHECK_EQ(layout.r2, static_cast<std::uint32_t>(ORBIS_PAD_BUTTON_R2));
  CHECK_EQ(layout.l3, static_cast<std::uint32_t>(ORBIS_PAD_BUTTON_L3));
  CHECK_EQ(layout.r3, static_cast<std::uint32_t>(ORBIS_PAD_BUTTON_R3));
  CHECK_EQ(layout.options, static_cast<std::uint32_t>(ORBIS_PAD_BUTTON_OPTIONS));
  CHECK_EQ(layout.touchpad, static_cast<std::uint32_t>(ORBIS_PAD_BUTTON_TOUCH_PAD));
}

// ---------------------------------------------------------------------------
// ScePadSource field copy (src/input/ps4_input.cpp + fake libScePad)
// ---------------------------------------------------------------------------

TEST(Ps4Backend, ScePadSourceCopiesOrbisPadDataFields) {
  fake_sce::reset();
  fake_sce::State& f = fake_sce::state();
  f.open_rc = 19;

  OrbisPadData raw = pad_data(ORBIS_PAD_BUTTON_CROSS | ORBIS_PAD_BUTTON_OPTIONS);
  raw.leftStick.x = 10;
  raw.leftStick.y = 20;
  raw.rightStick.x = 30;
  raw.rightStick.y = 40;
  raw.analogButtons.l2 = 77;
  raw.analogButtons.r2 = 200;
  raw.quat.x = 0.5f;
  raw.quat.y = -0.25f;
  raw.vel.z = 9.75f;
  raw.acell.y = -1.5f;
  raw.touch.fingers = 1;
  raw.touch.touch[0].x = 1000;
  raw.touch.touch[0].y = 500;
  raw.connected = 1;
  f.read_state_data = raw;

  std::unique_ptr<Ps4PadSource> source = make_sce_pad_source();
  CHECK(source != nullptr);
  CHECK_EQ(source->init(), 0);
  CHECK_EQ(f.calls.init, 1);
  const std::int32_t handle = source->open(5, kPs4PadPortTypeStandard, 0);
  CHECK_EQ(handle, 19);
  CHECK_EQ(f.calls.open, 1);
  CHECK_EQ(f.last_open_user, 5);
  CHECK_EQ(f.last_open_type, ORBIS_PAD_PORT_TYPE_STANDARD);
  CHECK_EQ(f.last_open_index, 0);
  CHECK(f.last_open_param_was_null);

  Ps4PadSample sample;
  CHECK_EQ(source->read(handle, Ps4PadReadApi::ReadState, sample), 0);
  CHECK_EQ(f.calls.read_state, 1);
  CHECK_EQ(f.calls.read, 0);
  CHECK_EQ(f.last_read_state_handle, 19);
  CHECK_EQ(sample.buttons, raw.buttons);
  CHECK_EQ(sample.left_x, 10);
  CHECK_EQ(sample.left_y, 20);
  CHECK_EQ(sample.right_x, 30);
  CHECK_EQ(sample.right_y, 40);
  CHECK_EQ(sample.l2, 77);
  CHECK_EQ(sample.r2, 200);
  CHECK(sample.connected);

  // Conversion via the shared hook preserves c07 semantics: triggers come
  // from analogButtons.l2/r2 (0..255 -> [0,1]), sticks centre at 128.
  const GamepadState pad = ps4_pad_sample_to_gamepad(sample);
  CHECK(pad.connected);
  CHECK(pad.is_down(PadButton::ButtonA));
  CHECK(pad.is_down(PadButton::ButtonEscape));
  CHECK_NEAR(pad.left_stick.x, (10.0 - 128.0) / 127.0, 1e-5);
  CHECK_NEAR(pad.left_stick.y, (128.0 - 20.0) / 127.0, 1e-5);
  CHECK_NEAR(pad.right_stick.x, (30.0 - 128.0) / 127.0, 1e-5);
  CHECK_NEAR(pad.right_stick.y, (128.0 - 40.0) / 127.0, 1e-5);
  CHECK_NEAR(pad.left_trigger, 77.0 / 255.0, 1e-6);
  CHECK_NEAR(pad.right_trigger, 200.0 / 255.0, 1e-6);

  // scePadRead fallback path (api == Read) uses count == 1.
  OrbisPadData fallback = pad_data(ORBIS_PAD_BUTTON_CIRCLE);
  fallback.connected = 0;
  f.read_data = fallback;
  Ps4PadSample read_sample;
  CHECK_EQ(source->read(handle, Ps4PadReadApi::Read, read_sample), 0);
  CHECK_EQ(f.calls.read, 1);
  CHECK_EQ(f.calls.read_state, 1);
  CHECK_EQ(f.last_read_handle, 19);
  CHECK_EQ(f.last_read_count, 1);
  CHECK_EQ(read_sample.buttons, static_cast<std::uint32_t>(ORBIS_PAD_BUTTON_CIRCLE));
  CHECK(!read_sample.connected);

  // Read error propagates and leaves a zeroed sample.
  f.read_state_rc = -7;
  Ps4PadSample failed;
  failed.buttons = 0xffffffffu;
  failed.connected = true;
  CHECK_EQ(source->read(handle, Ps4PadReadApi::ReadState, failed), -7);
  CHECK_EQ(failed.buttons, 0u);
  CHECK(!failed.connected);

  // Controller info copy + error propagation.
  OrbisPadInformation info{};
  info.touchpadDensity = 1.25f;
  info.touchResolutionX = 1920;
  info.touchResolutionY = 943;
  info.stickDeadzoneL = 12;
  info.stickDeadzoneR = 34;
  info.connectionType = ORBIS_PAD_CONNECTION_TYPE_REMOTE;
  info.count = 1;
  info.connected = 1;
  info.deviceClass = ORBIS_PAD_DEVICE_CLASS_PAD;
  f.info = info;
  Ps4ControllerInfo copied{};
  CHECK_EQ(source->get_controller_info(handle, copied), 0);
  CHECK_NEAR(copied.touchpad_density, 1.25, 1e-6);
  CHECK_EQ(copied.touch_resolution_x, 1920);
  CHECK_EQ(copied.touch_resolution_y, 943);
  CHECK_EQ(copied.stick_deadzone_l, 12);
  CHECK_EQ(copied.stick_deadzone_r, 34);
  CHECK_EQ(copied.connection_type, ORBIS_PAD_CONNECTION_TYPE_REMOTE);
  CHECK_EQ(copied.count, 1);
  CHECK_EQ(copied.connected, 1);
  CHECK_EQ(copied.device_class, ORBIS_PAD_DEVICE_CLASS_PAD);
  f.info_rc = -3;
  CHECK_EQ(source->get_controller_info(handle, copied), -3);

  CHECK_EQ(source->close(handle), 0);
  CHECK_EQ(f.calls.close, 1);
  CHECK_EQ(f.last_close_handle, 19);
}

// ---------------------------------------------------------------------------
// Ps4InputBackend lifecycle / error handling
// ---------------------------------------------------------------------------

TEST(Ps4Backend, StartOpenReadStopLifecycle) {
  fake_sce::reset();
  fake_sce::State& f = fake_sce::state();
  f.open_rc = 17;
  f.read_state_data = pad_data(ORBIS_PAD_BUTTON_CROSS);
  f.read_state_data.leftStick.x = 255;
  f.read_state_data.leftStick.y = 128;
  f.info.touchpadDensity = 0.75f;
  f.info.connectionType = ORBIS_PAD_CONNECTION_TYPE_STANDARD;
  f.info.deviceClass = ORBIS_PAD_DEVICE_CLASS_PAD;

  std::unique_ptr<Ps4PadSource> source = make_sce_pad_source();
  Ps4BackendConfig config;
  config.user_id = 3;
  config.retry_interval_frames = 4;
  Ps4InputBackend backend(*source, config);
  CHECK(!backend.started());
  CHECK(!backend.connected());
  CHECK_EQ(backend.handle(), -1);

  // poll() before start() returns an idle frame and touches no SDK calls.
  RawInputFrame raw;
  raw.keyboard.set(Key::A);
  raw.gamepad.connected = true;
  CHECK(!backend.poll(raw));
  CHECK(!raw.gamepad.connected);
  CHECK_EQ(raw.keyboard.bits, 0u);
  CHECK_EQ(f.calls.init, 0);
  CHECK_EQ(f.calls.open, 0);
  CHECK_EQ(backend.stats().polls, 0u);

  CHECK(backend.start());
  CHECK(backend.started());
  CHECK(backend.init_ok());
  CHECK(backend.connected());
  CHECK_EQ(backend.handle(), 17);
  CHECK_EQ(f.calls.init, 1);
  CHECK_EQ(f.calls.open, 1);
  CHECK_EQ(f.last_open_user, 3);
  CHECK_EQ(f.last_open_type, ORBIS_PAD_PORT_TYPE_STANDARD);
  CHECK_EQ(f.last_open_index, 0);
  CHECK(f.last_open_param_was_null);
  CHECK_EQ(f.calls.controller_info, 1);
  CHECK_EQ(f.last_info_handle, 17);
  CHECK(backend.has_controller_info());
  CHECK_NEAR(backend.controller_info().touchpad_density, 0.75, 1e-6);
  CHECK_EQ(backend.controller_info().connection_type,
           ORBIS_PAD_CONNECTION_TYPE_STANDARD);
  CHECK_EQ(backend.stats().init_attempts, 1u);
  CHECK_EQ(backend.stats().open_attempts, 1u);
  CHECK_EQ(backend.stats().open_failures, 0u);

  // start() while already started is a no-op returning current open state.
  CHECK(backend.start());
  CHECK_EQ(f.calls.init, 1);
  CHECK_EQ(f.calls.open, 1);

  raw.keyboard.set(Key::B);
  raw.gamepad.buttons = 0xffffffffu;
  CHECK(backend.poll(raw));
  CHECK_EQ(raw.keyboard.bits, 0u);
  CHECK(raw.gamepad.connected);
  CHECK(raw.gamepad.is_down(PadButton::ButtonA));
  CHECK(!raw.gamepad.is_down(PadButton::ButtonB));
  CHECK_NEAR(raw.gamepad.left_stick.x, 1.0, 1e-6);
  CHECK_EQ(f.calls.read_state, 1);
  CHECK_EQ(f.calls.read, 0);
  CHECK_EQ(f.last_read_state_handle, 17);
  CHECK_EQ(backend.stats().polls, 1u);
  CHECK_EQ(backend.stats().read_ok, 1u);
  CHECK_EQ(backend.stats().read_failures, 0u);
  CHECK_EQ(backend.stats().fresh_frames, 1u);

  backend.stop();
  CHECK(!backend.started());
  CHECK(!backend.connected());
  CHECK(!backend.has_controller_info());
  CHECK_EQ(backend.handle(), -1);
  CHECK_EQ(f.calls.close, 1);
  CHECK_EQ(f.last_close_handle, 17);
  CHECK_EQ(backend.stats().close_calls, 1u);
  CHECK_EQ(backend.stats().close_failures, 0u);

  // Idempotent stop: no extra close call, and polling stops calling the SDK.
  backend.stop();
  CHECK_EQ(f.calls.close, 1);
  CHECK(!backend.poll(raw));
  CHECK(!raw.gamepad.connected);
  CHECK_EQ(f.calls.read_state, 1);
  CHECK_EQ(backend.stats().polls, 1u);
}

TEST(Ps4Backend, ReadApiFallbackUsesScePadReadWithCountOne) {
  fake_sce::reset();
  fake_sce::State& f = fake_sce::state();
  f.open_rc = 7;
  f.read_data = pad_data(ORBIS_PAD_BUTTON_CIRCLE);
  f.read_data.leftStick.x = 255;

  std::unique_ptr<Ps4PadSource> source = make_sce_pad_source();
  Ps4BackendConfig config;
  config.read_api = Ps4PadReadApi::Read;
  config.query_controller_info = false;
  Ps4InputBackend backend(*source, config);
  CHECK(backend.start());
  CHECK_EQ(f.calls.controller_info, 0);

  RawInputFrame raw;
  CHECK(backend.poll(raw));
  CHECK_EQ(f.calls.read, 1);
  CHECK_EQ(f.calls.read_state, 0);
  CHECK_EQ(f.last_read_handle, 7);
  CHECK_EQ(f.last_read_count, 1);
  CHECK(raw.gamepad.is_down(PadButton::ButtonB));
  CHECK_NEAR(raw.gamepad.left_stick.x, 1.0, 1e-6);

  backend.set_read_api(Ps4PadReadApi::ReadState);
  f.read_state_data = pad_data(ORBIS_PAD_BUTTON_CROSS);
  CHECK(backend.poll(raw));
  CHECK_EQ(f.calls.read, 1);
  CHECK_EQ(f.calls.read_state, 1);
  CHECK_EQ(f.last_read_state_handle, 7);
  CHECK(raw.gamepad.is_down(PadButton::ButtonA));
}

TEST(Ps4Backend, InitAndOpenFailuresBackOffThenRecover) {
  fake_sce::reset();
  fake_sce::State& f = fake_sce::state();
  f.init_rc = -1;
  f.open_rc = 11;

  std::unique_ptr<Ps4PadSource> source = make_sce_pad_source();
  Ps4BackendConfig config;
  config.retry_interval_frames = 3;
  config.query_controller_info = false;
  Ps4InputBackend backend(*source, config);

  CHECK(!backend.start());
  CHECK(backend.started());
  CHECK(!backend.init_ok());
  CHECK(!backend.connected());
  CHECK_EQ(backend.stats().init_attempts, 1u);
  CHECK_EQ(backend.stats().init_failures, 1u);
  CHECK_EQ(f.calls.open, 0);
  CHECK_EQ(backend.retry_countdown(), 3u);

  RawInputFrame raw;
  raw.gamepad.buttons = 0xffffffffu;
  raw.keyboard.set(Key::A);
  // Two polled frames count down without retrying; every failure leaves idle.
  CHECK(!backend.poll(raw));
  CHECK(!raw.gamepad.connected);
  CHECK_EQ(raw.gamepad.buttons, 0u);
  CHECK_EQ(raw.keyboard.bits, 0u);
  CHECK_EQ(backend.retry_countdown(), 2u);
  CHECK(!backend.poll(raw));
  CHECK_EQ(backend.retry_countdown(), 1u);
  CHECK_EQ(f.calls.init, 1);

  // Third poll retries init: now init succeeds but open fails (-2).
  f.init_rc = 0;
  f.open_rc = -2;
  CHECK(!backend.poll(raw));
  CHECK(backend.init_ok());
  CHECK(!backend.connected());
  CHECK_EQ(f.calls.init, 2);
  CHECK_EQ(f.calls.open, 1);
  CHECK_EQ(backend.retry_countdown(), 3u);
  CHECK_EQ(backend.stats().init_attempts, 2u);
  CHECK_EQ(backend.stats().init_failures, 1u);
  CHECK_EQ(backend.stats().open_attempts, 1u);
  CHECK_EQ(backend.stats().open_failures, 1u);

  CHECK(!backend.poll(raw));
  CHECK_EQ(backend.retry_countdown(), 2u);
  CHECK(!backend.poll(raw));
  CHECK_EQ(backend.retry_countdown(), 1u);
  CHECK_EQ(f.calls.open, 1);

  // Next retry opens handle 11 and reads a fresh frame in the same poll.
  f.open_rc = 11;
  f.read_state_data = pad_data(ORBIS_PAD_BUTTON_OPTIONS);
  CHECK(backend.poll(raw));
  CHECK(backend.connected());
  CHECK_EQ(backend.handle(), 11);
  CHECK_EQ(f.calls.open, 2);
  CHECK_EQ(f.calls.read_state, 1);
  CHECK(raw.gamepad.is_down(PadButton::ButtonEscape));
  CHECK_EQ(backend.retry_countdown(), 0u);
  CHECK_EQ(backend.stats().open_attempts, 2u);
  CHECK_EQ(backend.stats().open_failures, 1u);
  CHECK_EQ(backend.stats().read_ok, 1u);
  CHECK_EQ(backend.stats().fresh_frames, 1u);
  CHECK_EQ(backend.stats().reconnects, 0u);
}

TEST(Ps4Backend, ReadFailureClosesHandleAndReopens) {
  fake_sce::reset();
  fake_sce::State& f = fake_sce::state();
  f.open_rc = 20;

  std::unique_ptr<Ps4PadSource> source = make_sce_pad_source();
  Ps4BackendConfig config;
  config.retry_interval_frames = 2;
  Ps4InputBackend backend(*source, config);
  CHECK(backend.start());
  f.read_state_data = pad_data(ORBIS_PAD_BUTTON_CROSS);
  RawInputFrame raw;
  CHECK(backend.poll(raw));
  CHECK(raw.gamepad.is_down(PadButton::ButtonA));

  // Read error: close handle, schedule retry, idle frame.
  f.read_state_rc = -5;
  CHECK(!backend.poll(raw));
  CHECK(!raw.gamepad.connected);
  CHECK(!backend.connected());
  CHECK_EQ(backend.handle(), -1);
  CHECK_EQ(f.calls.close, 1);
  CHECK_EQ(f.last_close_handle, 20);
  CHECK_EQ(backend.stats().read_failures, 1u);
  CHECK_EQ(backend.stats().close_calls, 1u);
  CHECK_EQ(backend.retry_countdown(), 2u);

  // Countdown frame: no open attempt yet.
  CHECK(!backend.poll(raw));
  CHECK_EQ(f.calls.open, 1);
  CHECK_EQ(backend.retry_countdown(), 1u);

  // Retry: scePadInit is not called again (process-global init stays valid);
  // open succeeds with a new handle and reads in the same poll.
  f.read_state_rc = 0;
  f.open_rc = 30;
  f.read_state_data = pad_data(ORBIS_PAD_BUTTON_CIRCLE);
  CHECK(backend.poll(raw));
  CHECK(backend.connected());
  CHECK_EQ(backend.handle(), 30);
  CHECK_EQ(f.calls.init, 1);
  CHECK_EQ(f.calls.open, 2);
  CHECK_EQ(f.calls.close, 1);
  CHECK_EQ(f.calls.controller_info, 2);
  CHECK_EQ(backend.stats().reconnects, 1u);
  CHECK_EQ(backend.stats().fresh_frames, 2u);
  CHECK(raw.gamepad.is_down(PadButton::ButtonB));
}

TEST(Ps4Backend, DisconnectedFlagClosesAndAllowsImmediateReopen) {
  fake_sce::reset();
  fake_sce::State& f = fake_sce::state();
  f.open_rc = 7;

  std::unique_ptr<Ps4PadSource> source = make_sce_pad_source();
  Ps4BackendConfig config;
  config.retry_interval_frames = 0;
  config.query_controller_info = false;
  Ps4InputBackend backend(*source, config);
  CHECK(backend.start());
  RawInputFrame raw;

  f.read_state_data = pad_data(ORBIS_PAD_BUTTON_CROSS);
  CHECK(backend.poll(raw));
  CHECK(backend.connected());

  // rc == 0 but connected == 0: treated as disconnect + idle frame.
  OrbisPadData disconnected = pad_data(ORBIS_PAD_BUTTON_CROSS);
  disconnected.connected = 0;
  f.read_state_data = disconnected;
  CHECK(!backend.poll(raw));
  CHECK(!raw.gamepad.connected);
  CHECK_EQ(raw.gamepad.buttons, 0u);
  CHECK(!backend.connected());
  CHECK_EQ(f.calls.close, 1);
  CHECK_EQ(backend.stats().disconnected_samples, 1u);
  CHECK_EQ(backend.stats().read_ok, 2u);
  CHECK_EQ(backend.stats().read_failures, 0u);

  // retry_interval_frames == 0: next poll reopens immediately.
  f.open_rc = 12;
  f.read_state_data = pad_data(ORBIS_PAD_BUTTON_CROSS);
  CHECK(backend.poll(raw));
  CHECK(backend.connected());
  CHECK_EQ(backend.handle(), 12);
  CHECK_EQ(f.calls.open, 2);
  CHECK_EQ(backend.stats().reconnects, 1u);
  CHECK(raw.gamepad.is_down(PadButton::ButtonA));
}

TEST(Ps4Backend, StopCountsCloseFailureAndAllowsRestart) {
  fake_sce::reset();
  fake_sce::State& f = fake_sce::state();
  f.open_rc = 8;
  f.close_rc = -9;

  std::unique_ptr<Ps4PadSource> source = make_sce_pad_source();
  Ps4BackendConfig config;
  config.query_controller_info = false;
  Ps4InputBackend backend(*source, config);
  CHECK(backend.start());
  CHECK_EQ(backend.handle(), 8);
  backend.stop();
  CHECK(!backend.started());
  CHECK_EQ(f.calls.close, 1);
  CHECK_EQ(f.last_close_handle, 8);
  CHECK_EQ(backend.stats().close_calls, 1u);
  CHECK_EQ(backend.stats().close_failures, 1u);

  // Restart re-runs scePadInit and opens a new handle; close succeeds now.
  f.close_rc = 0;
  f.open_rc = 9;
  CHECK(backend.start());
  CHECK_EQ(backend.handle(), 9);
  CHECK_EQ(f.calls.init, 2);
  CHECK_EQ(f.calls.open, 2);
  backend.stop();
  CHECK_EQ(f.calls.close, 2);
  CHECK_EQ(f.last_close_handle, 9);
  CHECK_EQ(backend.stats().close_calls, 2u);
  CHECK_EQ(backend.stats().close_failures, 1u);
}

TEST(Ps4Backend, ControllerInfoFailureIsNonFatalAndOptional) {
  fake_sce::reset();
  fake_sce::State& f = fake_sce::state();
  f.open_rc = 7;
  f.info_rc = -1;

  std::unique_ptr<Ps4PadSource> source = make_sce_pad_source();
  Ps4BackendConfig config;
  Ps4InputBackend backend(*source, config);
  CHECK(backend.start());
  CHECK(backend.connected());
  CHECK(!backend.has_controller_info());
  CHECK_EQ(backend.stats().info_queries, 1u);
  CHECK_EQ(backend.stats().info_failures, 1u);
  f.read_state_data = pad_data(ORBIS_PAD_BUTTON_CROSS);
  RawInputFrame raw;
  CHECK(backend.poll(raw));
  CHECK(raw.gamepad.is_down(PadButton::ButtonA));
  backend.stop();

  // query_controller_info = false skips the diagnostic call entirely.
  fake_sce::reset();
  f.open_rc = 8;
  Ps4BackendConfig quiet;
  quiet.query_controller_info = false;
  Ps4InputBackend quiet_backend(*source, quiet);
  CHECK(quiet_backend.start());
  CHECK(!quiet_backend.has_controller_info());
  CHECK_EQ(f.calls.controller_info, 0);
  CHECK_EQ(quiet_backend.stats().info_queries, 0u);
}

TEST(Ps4Backend, CustomLayoutOverrideIsAppliedByBackend) {
  fake_sce::reset();
  fake_sce::State& f = fake_sce::state();
  f.open_rc = 7;
  f.read_state_data = pad_data(0x00000001u);

  std::unique_ptr<Ps4PadSource> source = make_sce_pad_source();
  Ps4BackendConfig config;
  config.query_controller_info = false;
  Ps4InputBackend backend(*source, config);
  Ps4PadLayout custom = ps4_default_layout();
  custom.cross = 0x00000001u;
  backend.set_layout(custom);
  CHECK_EQ(backend.config().layout.cross, 0x00000001u);
  CHECK(backend.start());
  RawInputFrame raw;
  CHECK(backend.poll(raw));
  CHECK(raw.gamepad.is_down(PadButton::ButtonA));
}

// ---------------------------------------------------------------------------
// Mapping through fake pad source: buttons in both action sets
// ---------------------------------------------------------------------------

TEST(Ps4Mapping, AllMappedButtonsInGameControls) {
  for (const ButtonMapping& mapping : kButtonMappings) {
    fake_sce::reset();
    fake_sce::State& f = fake_sce::state();
    f.open_rc = 7;
    std::unique_ptr<Ps4PadSource> source = make_sce_pad_source();
    Ps4BackendConfig backend_config;
    backend_config.retry_interval_frames = 0;
    Ps4InputSession session(*source, backend_config);
    CHECK(session.start());
    CHECK(session.action_set() == ActionSetId::GameControls);

    feed(session, pad_data(0));
    CHECK(!session.action_held(mapping.action));
    CHECK(no_action_held(session.state()));

    feed(session, pad_data(mapping.mask));
    CHECK(session.action_held(mapping.action));
    CHECK(session.action_just_pressed(mapping.action));
    CHECK(only_action_held(session.state(), mapping.action));
    CHECK(session.state().vdf_action_active(mapping.game_vdf));
    CHECK(!session.state().vdf_action_active(mapping.search_vdf));

    feed(session, pad_data(0));
    CHECK(!session.action_held(mapping.action));
    CHECK(session.action_just_released(mapping.action));
    CHECK(no_action_held(session.state()));
    CHECK_EQ(session.state().vdf_action_bits, 0u);
  }
}

TEST(Ps4Mapping, AllMappedButtonsInSearchControls) {
  for (const ButtonMapping& mapping : kButtonMappings) {
    fake_sce::reset();
    fake_sce::State& f = fake_sce::state();
    f.open_rc = 7;
    std::unique_ptr<Ps4PadSource> source = make_sce_pad_source();
    Ps4BackendConfig backend_config;
    backend_config.retry_interval_frames = 0;
    Ps4InputSession session(*source, backend_config);
    session.set_search_controls(true);
    CHECK(session.start());
    CHECK(session.action_set() == ActionSetId::SearchControls);

    feed(session, pad_data(0));
    CHECK(no_action_held(session.state()));

    feed(session, pad_data(mapping.mask));
    CHECK(session.action_held(mapping.action));
    CHECK(session.action_just_pressed(mapping.action));
    CHECK(only_action_held(session.state(), mapping.action));
    CHECK(session.state().vdf_action_active(mapping.search_vdf));
    CHECK(!session.state().vdf_action_active(mapping.game_vdf));

    feed(session, pad_data(0));
    CHECK(!session.action_held(mapping.action));
    CHECK(session.action_just_released(mapping.action));
    CHECK(no_action_held(session.state()));
    CHECK_EQ(session.state().vdf_action_bits, 0u);
  }
}

TEST(Ps4Mapping, UnboundControlsAndMotionProduceNoActions) {
  for (ActionSetId set : kAllActionSets) {
    fake_sce::reset();
    fake_sce::State& f = fake_sce::state();
    f.open_rc = 7;
    std::unique_ptr<Ps4PadSource> source = make_sce_pad_source();
    Ps4BackendConfig backend_config;
    backend_config.retry_interval_frames = 0;
    Ps4InputSession session(*source, backend_config);
    session.set_action_set(set);
    CHECK(session.start());

    feed(session, pad_data(0));

    // c07 unbound DS4 controls: Square, Triangle, L3, R3, L2/R2 digital bits,
    // touchpad click, analog triggers, touch surface and motion sensors.
    // (SHARE / PS buttons have no OrbisPadButton bit in OpenOrbis v0.5.4.)
    OrbisPadData unbound =
        pad_data(ORBIS_PAD_BUTTON_SQUARE | ORBIS_PAD_BUTTON_TRIANGLE |
                 ORBIS_PAD_BUTTON_L3 | ORBIS_PAD_BUTTON_R3 |
                 ORBIS_PAD_BUTTON_L2 | ORBIS_PAD_BUTTON_R2 |
                 ORBIS_PAD_BUTTON_TOUCH_PAD);
    unbound.analogButtons.l2 = 255;
    unbound.analogButtons.r2 = 200;
    unbound.quat.x = 0.5f;
    unbound.quat.w = 1.0f;
    unbound.vel.x = 0.25f;
    unbound.acell.y = -0.5f;
    unbound.touch.fingers = 1;
    unbound.touch.touch[0].x = 1024;
    unbound.touch.touch[0].y = 512;
    feed(session, unbound);

    CHECK_EQ(session.state().vdf_action_bits, 0u);
    CHECK(no_action_held(session.state()));
    for (LogicalAction action : kAllLogicalActions) {
      CHECK(!session.state().action(action).just_pressed);
      CHECK(!session.state().action(action).just_released);
    }
  }
}

// ---------------------------------------------------------------------------
// Sticks in both action sets
// ---------------------------------------------------------------------------

TEST(Ps4Mapping, LeftStickIsDigitalDpadInGameControlsAndAnalogMoveInSearch) {
  fake_sce::reset();
  fake_sce::State& f = fake_sce::state();
  f.open_rc = 7;
  std::unique_ptr<Ps4PadSource> source = make_sce_pad_source();
  Ps4BackendConfig backend_config;
  backend_config.retry_interval_frames = 0;
  Ps4InputSession session(*source, backend_config);
  CHECK(session.start());

  feed(session, pad_data(0));
  CHECK(no_action_held(session.state()));
  CHECK_EQ(session.state().vdf_action_bits, 0u);

  // GameControls: left stick up drives digital Up (stick-as-dpad), not Move.
  OrbisPadData d = pad_data(0);
  d.leftStick.y = 0;
  feed(session, d);
  CHECK(session.action_held(LogicalAction::Up));
  CHECK(only_action_held(session.state(), LogicalAction::Up));
  CHECK(session.state().vdf_action_active(VdfAction::GameUp));
  CHECK(!session.state().vdf_action_active(VdfAction::SearchUp));
  CHECK(!session.action_held(LogicalAction::MoveStick));

  // Diagonal up-left activates both D-pad directions (per-axis threshold).
  d = pad_data(0);
  d.leftStick.x = 0;
  d.leftStick.y = 0;
  feed(session, d);
  CHECK(session.action_held(LogicalAction::Up));
  CHECK(session.action_held(LogicalAction::Left));
  CHECK(!session.action_held(LogicalAction::Down));
  CHECK(!session.action_held(LogicalAction::Right));
  CHECK(session.state().vdf_action_active(VdfAction::GameUp));
  CHECK(session.state().vdf_action_active(VdfAction::GameLeft));
  CHECK(!session.state().vdf_action_active(VdfAction::GameRight));

  // Stick-as-dpad threshold is 0.50 AFTER the 0.20..0.95 deadzone rescale:
  // raw x=200 -> 0.5669 raw -> 0.4892 rescaled (below), x=203 -> 0.5207 (above).
  d = pad_data(0);
  d.leftStick.x = 200;
  feed(session, d);
  CHECK(!session.action_held(LogicalAction::Right));
  CHECK(no_action_held(session.state()));
  d.leftStick.x = 203;
  feed(session, d);
  CHECK(session.action_held(LogicalAction::Right));
  CHECK(only_action_held(session.state(), LogicalAction::Right));

  // SearchControls: left stick becomes analog Move (c07 SearchMove).
  session.set_search_controls(true);
  feed(session, pad_data(0));
  CHECK(no_action_held(session.state()));
  d = pad_data(0);
  d.leftStick.x = 254;  // > outer deadzone -> unit vector
  feed(session, d);
  CHECK(session.action_held(LogicalAction::MoveStick));
  CHECK(only_action_held(session.state(), LogicalAction::MoveStick));
  CHECK_NEAR(session.state().action(LogicalAction::MoveStick).x, 1.0, 1e-4);
  CHECK_NEAR(session.state().action(LogicalAction::MoveStick).y, 0.0, 1e-6);
  CHECK(session.state().vdf_action_active(VdfAction::SearchMove));
  CHECK(!session.state().vdf_action_active(VdfAction::SearchRight));
  CHECK(!session.action_held(LogicalAction::Right));

  // Just outside the inner deadzone: x=160 -> 0.25197 raw -> 0.06929 rescaled.
  d = pad_data(0);
  d.leftStick.x = 160;
  feed(session, d);
  CHECK(session.action_held(LogicalAction::MoveStick));
  CHECK_NEAR(session.state().action(LogicalAction::MoveStick).x, 0.06929, 1e-3);
  CHECK_NEAR(session.state().action(LogicalAction::MoveStick).y, 0.0, 1e-6);

  // Inside the inner deadzone: x=150 -> 0.17323 raw -> zero.
  d.leftStick.x = 150;
  feed(session, d);
  CHECK(!session.action_held(LogicalAction::MoveStick));
  CHECK(session.action_just_released(LogicalAction::MoveStick));
  CHECK(!session.state().vdf_action_active(VdfAction::SearchMove));

  // Physical D-pad still works normally in SearchControls.
  feed(session, pad_data(ORBIS_PAD_BUTTON_RIGHT));
  CHECK(session.action_held(LogicalAction::Right));
  CHECK(only_action_held(session.state(), LogicalAction::Right));
  CHECK(session.state().vdf_action_active(VdfAction::SearchRight));
  CHECK(!session.action_held(LogicalAction::MoveStick));
}

TEST(Ps4Mapping, RightStickIsAnalogCameraInBothActionSets) {
  fake_sce::reset();
  fake_sce::State& f = fake_sce::state();
  f.open_rc = 7;
  std::unique_ptr<Ps4PadSource> source = make_sce_pad_source();
  Ps4BackendConfig backend_config;
  backend_config.retry_interval_frames = 0;
  Ps4InputSession session(*source, backend_config);
  CHECK(session.start());

  // GameControls: right stick full left -> CameraStick x = -1.
  OrbisPadData d = pad_data(0);
  d.rightStick.x = 0;
  feed(session, d);
  CHECK(session.action_held(LogicalAction::CameraStick));
  CHECK(only_action_held(session.state(), LogicalAction::CameraStick));
  CHECK_NEAR(session.state().action(LogicalAction::CameraStick).x, -1.0, 1e-4);
  CHECK_NEAR(session.state().action(LogicalAction::CameraStick).y, 0.0, 1e-6);
  CHECK(session.state().vdf_action_active(VdfAction::GameCamera));
  CHECK(!session.state().vdf_action_active(VdfAction::SearchCamera));

  // SearchControls: right stick up -> CameraStick y = +1, Search_Camera.
  session.set_search_controls(true);
  feed(session, pad_data(0));
  d = pad_data(0);
  d.rightStick.y = 0;
  feed(session, d);
  CHECK(session.action_held(LogicalAction::CameraStick));
  CHECK(only_action_held(session.state(), LogicalAction::CameraStick));
  CHECK_NEAR(session.state().action(LogicalAction::CameraStick).x, 0.0, 1e-6);
  CHECK_NEAR(session.state().action(LogicalAction::CameraStick).y, 1.0, 1e-4);
  CHECK(session.state().vdf_action_active(VdfAction::SearchCamera));

  // Deadzone applies identically to the right stick in SearchControls.
  d.rightStick.y = 128;
  d.rightStick.x = 150;
  feed(session, d);
  CHECK(!session.action_held(LogicalAction::CameraStick));
  CHECK(session.action_just_released(LogicalAction::CameraStick));
  CHECK(!session.state().vdf_action_active(VdfAction::SearchCamera));
}

// ---------------------------------------------------------------------------
// Session: action-set switching and disconnect/reconnect
// ---------------------------------------------------------------------------

TEST(Ps4Session, ActionSetSwitchSuppressesEdgesWhileHeld) {
  fake_sce::reset();
  fake_sce::State& f = fake_sce::state();
  f.open_rc = 7;

  // Switching before the first update does not suppress the first edge.
  {
    std::unique_ptr<Ps4PadSource> source = make_sce_pad_source();
    Ps4BackendConfig backend_config;
    backend_config.retry_interval_frames = 0;
    Ps4InputSession pre(*source, backend_config);
    pre.set_search_controls(true);
    CHECK(pre.start());
    feed(pre, pad_data(ORBIS_PAD_BUTTON_CROSS));
    CHECK(pre.action_held(LogicalAction::Confirm));
    CHECK(pre.action_just_pressed(LogicalAction::Confirm));
    CHECK(pre.state().vdf_action_active(VdfAction::SearchInteract));
    pre.stop();
  }

  fake_sce::reset();
  f.open_rc = 7;
  std::unique_ptr<Ps4PadSource> source = make_sce_pad_source();
  Ps4BackendConfig backend_config;
  backend_config.retry_interval_frames = 0;
  Ps4InputSession session(*source, backend_config);
  CHECK(session.start());

  feed(session, pad_data(0));
  feed(session, pad_data(ORBIS_PAD_BUTTON_CROSS));
  CHECK(session.action_held(LogicalAction::Confirm));
  CHECK(session.action_just_pressed(LogicalAction::Confirm));
  CHECK_EQ(session.state().vdf_action_bits, vdf_action_bit(VdfAction::GameInteract));

  // Switch to SearchControls while Cross is held: held stays true, no
  // just_pressed/released, held_frames restarts at 1, Search_Interact active.
  session.set_search_controls(true);
  CHECK(session.action_set() == ActionSetId::SearchControls);
  feed(session, pad_data(ORBIS_PAD_BUTTON_CROSS));
  CHECK(session.action_held(LogicalAction::Confirm));
  CHECK(!session.action_just_pressed(LogicalAction::Confirm));
  CHECK(!session.action_just_released(LogicalAction::Confirm));
  CHECK(!session.action_repeated(LogicalAction::Confirm));
  CHECK_EQ(session.state().action(LogicalAction::Confirm).held_frames, 1u);
  CHECK(session.state().vdf_action_active(VdfAction::SearchInteract));
  CHECK(!session.state().vdf_action_active(VdfAction::GameInteract));

  // Following frames resume normal held counting without an edge.
  feed(session, pad_data(ORBIS_PAD_BUTTON_CROSS));
  CHECK(session.action_held(LogicalAction::Confirm));
  CHECK(!session.action_just_pressed(LogicalAction::Confirm));
  CHECK_EQ(session.state().action(LogicalAction::Confirm).held_frames, 2u);

  // Switching back to GameControls while held suppresses edges again.
  session.set_search_controls(false);
  feed(session, pad_data(ORBIS_PAD_BUTTON_CROSS));
  CHECK(session.action_held(LogicalAction::Confirm));
  CHECK(!session.action_just_pressed(LogicalAction::Confirm));
  CHECK_EQ(session.state().action(LogicalAction::Confirm).held_frames, 1u);
  CHECK(session.state().vdf_action_active(VdfAction::GameInteract));

  // Release -> press still emits normal edges.
  feed(session, pad_data(0));
  CHECK(!session.action_held(LogicalAction::Confirm));
  CHECK(session.action_just_released(LogicalAction::Confirm));
  feed(session, pad_data(ORBIS_PAD_BUTTON_CROSS));
  CHECK(session.action_held(LogicalAction::Confirm));
  CHECK(session.action_just_pressed(LogicalAction::Confirm));
}

TEST(Ps4Session, DisconnectFeedsIdleFrameAndReconnectResumes) {
  fake_sce::reset();
  fake_sce::State& f = fake_sce::state();
  f.open_rc = 7;
  std::unique_ptr<Ps4PadSource> source = make_sce_pad_source();
  Ps4BackendConfig backend_config;
  backend_config.retry_interval_frames = 0;
  Ps4InputSession session(*source, backend_config);
  CHECK(session.start());

  feed(session, pad_data(0));
  feed(session, pad_data(ORBIS_PAD_BUTTON_CROSS));
  CHECK(session.action_held(LogicalAction::Confirm));
  const std::uint64_t frame_before = session.state().frame_index;

  // Read failure: poll() returns false, InputManager still advances with the
  // idle frame so the held Confirm action raises just_released.
  f.read_state_rc = -3;
  CHECK(!session.poll());
  CHECK_EQ(session.state().frame_index, frame_before + 1);
  CHECK(!session.action_held(LogicalAction::Confirm));
  CHECK(session.action_just_released(LogicalAction::Confirm));
  CHECK(!session.backend().connected());
  CHECK_EQ(session.backend().stats().read_failures, 1u);
  CHECK_EQ(session.backend().stats().close_calls, 1u);
  CHECK_EQ(f.calls.close, 1);
  CHECK_EQ(f.last_close_handle, 7);

  // Immediate retry (retry_interval_frames = 0) reopens with handle 42 and
  // returns a fresh sample in the same poll; init is not called again.
  f.read_state_rc = 0;
  f.open_rc = 42;
  f.read_state_data = pad_data(ORBIS_PAD_BUTTON_CIRCLE);
  CHECK(session.poll());
  CHECK(session.backend().connected());
  CHECK_EQ(session.backend().handle(), 42);
  CHECK_EQ(session.backend().stats().reconnects, 1u);
  CHECK_EQ(f.calls.open, 2);
  CHECK_EQ(f.calls.init, 1);
  CHECK_EQ(session.state().frame_index, frame_before + 2);
  CHECK(session.action_held(LogicalAction::Cancel));
  CHECK(session.action_just_pressed(LogicalAction::Cancel));
  CHECK(!session.action_held(LogicalAction::Confirm));

  // Non-fresh failure path also keeps advancing InputManager (release edge).
  f.read_state_rc = -4;
  CHECK(!session.poll());
  CHECK(!session.action_held(LogicalAction::Cancel));
  CHECK(session.action_just_released(LogicalAction::Cancel));
  CHECK_EQ(session.state().frame_index, frame_before + 3);
}
