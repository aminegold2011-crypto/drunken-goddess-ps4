// Host tests for dg::ps4app::ReplayRuntimeInput (task p27).
//
// Verifies the replay-backed RuntimeInput used for console input replay
// (--replay PATH): replay file loading (binary .dgrp and JSON), per-frame
// raw keyboard/gamepad/action-set playback through the real d07 InputManager,
// consistency checking against recorded logical events, stop/restart and
// invalid/corrupt replay rejection. No PS4 SDK headers are included.
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <memory>
#include <string>
#include <utility>
#include <vector>

#include "dg/replay/recorder.hpp"
#include "dg/replay/replay_codec.hpp"
#include "dg/replay/replay_types.hpp"
#include "input/actions.hpp"
#include "input/input_manager.hpp"
#include "input/raw_input.hpp"
#include "ps4_app/replay_runtime_input.hpp"

namespace {

using dg::input::ActionSetId;
using dg::input::ActionState;
using dg::input::FrameState;
using dg::input::GamepadState;
using dg::input::InputManager;
using dg::input::Key;
using dg::input::LogicalAction;
using dg::input::PadButton;
using dg::input::RawInputFrame;
using dg::input::Stick;
using dg::replay::InputEvent;
using dg::replay::InputEventKind;
using dg::replay::ReplayData;
using dg::replay::ReplayFormat;
using dg::replay::ReplayHeader;
using dg::replay::ReplayRecorder;
using dg::ps4app::ReplayRuntimeInput;

int g_checks = 0;
int g_failures = 0;

void report_failure(const char* file, int line, const std::string& what) {
  ++g_failures;
  std::fprintf(stderr, "FAIL %s:%d: %s\n", file, line, what.c_str());
}

#define CHECK(cond)                                                       \
  do {                                                                    \
    ++g_checks;                                                           \
    if (!(cond)) {                                                        \
      report_failure(__FILE__, __LINE__, #cond);                          \
    }                                                                     \
  } while (false)

#define CHECK_MSG(cond, msg)                                              \
  do {                                                                    \
    ++g_checks;                                                           \
    if (!(cond)) {                                                        \
      report_failure(__FILE__, __LINE__,                                  \
                     std::string(#cond) + " | " + std::string(msg));      \
    }                                                                     \
  } while (false)

bool action_equal(const ActionState& a, const ActionState& b) {
  return a.held == b.held && a.just_pressed == b.just_pressed &&
         a.just_released == b.just_released && a.repeated == b.repeated &&
         a.held_frames == b.held_frames && a.x == b.x && a.y == b.y &&
         a.magnitude == b.magnitude;
}

bool frame_equal(const FrameState& a, const FrameState& b) {
  if (a.action_set != b.action_set || a.frame_index != b.frame_index ||
      a.vdf_action_bits != b.vdf_action_bits) {
    return false;
  }
  for (LogicalAction action : dg::input::kAllLogicalActions) {
    if (!action_equal(a.action(action), b.action(action))) return false;
  }
  return true;
}

std::string frame_diff(const FrameState& actual, const FrameState& expected) {
  std::string text;
  if (actual.action_set != expected.action_set) {
    text += " action_set=" + std::string(dg::input::action_set_name(actual.action_set)) +
            " expected=" + dg::input::action_set_name(expected.action_set);
  }
  if (actual.frame_index != expected.frame_index) {
    text += " frame_index=" + std::to_string(actual.frame_index) +
            " expected=" + std::to_string(expected.frame_index);
  }
  for (LogicalAction action : dg::input::kAllLogicalActions) {
    const ActionState& a = actual.action(action);
    const ActionState& e = expected.action(action);
    if (!action_equal(a, e)) {
      text += " ";
      text += dg::input::logical_action_name(action);
      text += "(held=" + std::to_string(a.held) +
              " jp=" + std::to_string(a.just_pressed) +
              " jr=" + std::to_string(a.just_released) +
              " rep=" + std::to_string(a.repeated) +
              " hf=" + std::to_string(a.held_frames) +
              " x=" + std::to_string(a.x) + " y=" + std::to_string(a.y) +
              " mag=" + std::to_string(a.magnitude) + ") expected(held=" +
              std::to_string(e.held) + " jp=" + std::to_string(e.just_pressed) +
              " jr=" + std::to_string(e.just_released) +
              " rep=" + std::to_string(e.repeated) +
              " hf=" + std::to_string(e.held_frames) +
              " x=" + std::to_string(e.x) + " y=" + std::to_string(e.y) +
              " mag=" + std::to_string(e.magnitude) + ")";
    }
  }
  return text;
}

struct SampleReplay {
  ReplayData data;
  std::vector<FrameState> states;
};

// Records a deterministic replay through dg::replay::ReplayRecorder and the
// real d07 InputManager so recorded raw + logical events are guaranteed
// consistent with the d07 reference pipeline.  Frame plan in
// build_valid_replay():
//   0: idle
//   1: keyboard W down (Up just_pressed)
//   2: W held (Up held)
//   3: W released (Up just_released)
//   4: switch to SearchControls + gamepad left stick (0.9, 0.2)
//   5: left stick changed to (-0.4, 0.85)
//   6: gamepad disconnected
//   7: switch back to GameControls (idle)
//   8: gamepad Cross (ButtonA) down -> Confirm just_pressed
//   9: Cross up -> Confirm just_released
struct ReplayBuilder {
  ReplayRecorder rec;
  InputManager input;
  FrameState previous{};
  RawInputFrame raw{};
  std::uint64_t ts = 0;
  std::vector<FrameState> states;
  bool ok = true;

  ReplayBuilder() {
    ReplayHeader header;
    header.scenario = "p27_replay_input";
    rec = ReplayRecorder(header);
  }

  void frame(const RawInputFrame& next, bool set_search = false,
             bool set_game = false) {
    if (!ok) return;
    if (!rec.begin_frame(ts, 1.0 / 60.0, false)) {
      ok = false;
      return;
    }
    if (set_search) {
      input.set_action_set(ActionSetId::SearchControls);
      rec.record_action_set(ActionSetId::SearchControls, ts);
    }
    if (set_game) {
      input.set_action_set(ActionSetId::GameControls);
      rec.record_action_set(ActionSetId::GameControls, ts);
    }
    raw = next;
    rec.record_raw_input(raw, ts);
    input.update(raw);
    rec.record_logical_changes(previous, input.state(), ts);
    previous = input.state();
    states.push_back(input.state());
    if (!rec.end_frame()) {
      ok = false;
      return;
    }
    ts += 16666667;
  }
};

SampleReplay build_valid_replay() {
  SampleReplay sample;
  ReplayBuilder b;

  RawInputFrame idle{};
  RawInputFrame w_down{};
  w_down.keyboard.set(Key::W);

  RawInputFrame stick_a{};
  stick_a.gamepad.connected = true;
  stick_a.gamepad.left_stick = Stick{0.90f, 0.20f};
  stick_a.gamepad.left_trigger = 0.30f;
  stick_a.gamepad.right_trigger = 0.70f;

  RawInputFrame stick_b = stick_a;
  stick_b.gamepad.left_stick = Stick{-0.40f, 0.85f};
  stick_b.gamepad.right_stick = Stick{0.75f, -0.25f};

  RawInputFrame gamepad_connected{};
  gamepad_connected.gamepad.connected = true;

  RawInputFrame cross_down = gamepad_connected;
  cross_down.gamepad.buttons = dg::input::pad_button_mask(PadButton::ButtonA);

  RawInputFrame cross_released = gamepad_connected;

  b.frame(idle);                       // 0: idle
  b.frame(w_down);                     // 1: W down -> Up just_pressed
  b.frame(w_down);                     // 2: W held
  b.frame(idle);                       // 3: W up -> Up just_released
  b.frame(stick_a, true);              // 4: SearchControls + left stick
  b.frame(stick_b);                    // 5: stick moved
  b.frame(idle);                       // 6: gamepad disconnected
  b.frame(idle, false, true);          // 7: switch back to GameControls
  b.frame(cross_down);                 // 8: Cross down -> Confirm
  b.frame(cross_released);             // 9: Cross up -> Confirm released

  if (b.ok && b.rec.frame_count() == 10) {
    sample.states = b.states;
    std::string err;
    sample.data = b.rec.data();
    if (b.rec.encode_binary(&err).empty()) {
      // leave data valid; test checks will catch unexpected state
    }
  }
  return sample;
}

std::filesystem::path temp_file(const std::string& name) {
  return std::filesystem::temp_directory_path() / name;
}

void test_replay_file_roundtrip_and_state() {
  SampleReplay sample = build_valid_replay();
  CHECK_MSG(sample.states.size() == 10, "sample replay build failed");
  CHECK(sample.data.frames.size() == 10);
  if (sample.states.size() != 10) return;

  const std::filesystem::path bin_path = temp_file("dg_p27_runtime_replay.dgrp");
  const std::filesystem::path json_path = temp_file("dg_p27_runtime_replay.json");
  std::error_code ec;
  std::filesystem::remove(bin_path, ec);
  std::filesystem::remove(json_path, ec);

  std::string err;
  CHECK_MSG(dg::replay::save_replay_file(sample.data, bin_path.string(),
                                         ReplayFormat::Binary, &err),
            err);
  err.clear();
  CHECK_MSG(dg::replay::save_replay_file(sample.data, json_path.string(),
                                         ReplayFormat::Json, &err),
            err);

  for (const std::filesystem::path& path : {bin_path, json_path}) {
    std::string load_error = "stale";
    std::unique_ptr<ReplayRuntimeInput> replay =
        ReplayRuntimeInput::load_from_file(path.string(),
                                           dg::input::default_keyboard_config(),
                                           &load_error);
    CHECK_MSG(replay != nullptr, path.string() + ": " + load_error);
    if (!replay) continue;
    CHECK(replay->loaded());
    CHECK(load_error.empty());
    CHECK(replay->frame_count() == sample.data.frames.size());
    CHECK(!replay->started());
    CHECK(!replay->finished());
    CHECK(replay->frame_index() == 0);
    CHECK(replay->fresh_frames() == 0);

    CHECK(replay->start());
    CHECK(replay->started());
    CHECK(replay->connected());
    CHECK(replay->state().action_set == ActionSetId::GameControls);

    for (std::size_t i = 0; i < sample.data.frames.size(); ++i) {
      const bool fresh = replay->poll();
      CHECK_MSG(fresh, "frame " + std::to_string(i) + " poll returned false; error=" +
                          replay->error());
      CHECK(replay->error().empty());
      CHECK(replay->frame_index() == i + 1);
      CHECK(replay->fresh_frames() == i + 1);
      CHECK_MSG(frame_equal(replay->state(), sample.states[i]),
                "frame " + std::to_string(i) + " state mismatch:" +
                    frame_diff(replay->state(), sample.states[i]));
    }
    CHECK(replay->finished());
    CHECK(!replay->connected());
    CHECK(replay->frame_index() == sample.data.frames.size());
    CHECK(replay->fresh_frames() == sample.data.frames.size());
    // Further polls are idle and never advance.
    const std::uint64_t idle_before = replay->idle_polls();
    CHECK(!replay->poll());
    CHECK(!replay->poll());
    CHECK(replay->idle_polls() == idle_before + 2);
    CHECK(replay->frame_index() == sample.data.frames.size());

    // Restart replays deterministically from frame 0.
    CHECK(replay->start());
    CHECK(!replay->finished());
    CHECK(replay->frame_index() == 0);
    CHECK(replay->poll());
    CHECK_MSG(frame_equal(replay->state(), sample.states[0]),
              "restart frame 0 mismatch:" +
                  frame_diff(replay->state(), sample.states[0]));
    CHECK(replay->poll());
    CHECK_MSG(frame_equal(replay->state(), sample.states[1]),
              "restart frame 1 mismatch:" +
                  frame_diff(replay->state(), sample.states[1]));
    // Up was just pressed on frame 1.
    CHECK(replay->state().action(LogicalAction::Up).held);
    CHECK(replay->state().action(LogicalAction::Up).just_pressed);

    // Stop releases held actions and ends the replay stream.
    replay->stop();
    CHECK(!replay->started());
    CHECK(replay->finished());
    CHECK(!replay->connected());
    CHECK(!replay->state().action(LogicalAction::Up).held);
    CHECK(!replay->poll());
    CHECK(!replay->poll());
    CHECK(replay->idle_polls() == 2);
  }
  std::filesystem::remove(bin_path, ec);
  std::filesystem::remove(json_path, ec);
}

void test_semantic_actions() {
  SampleReplay sample = build_valid_replay();
  if (sample.states.size() != 10) {
    CHECK_MSG(false, "sample replay build failed");
    return;
  }
  ReplayRuntimeInput replay(sample.data);
  CHECK(replay.loaded());
  CHECK(replay.start());
  // 0: idle
  CHECK(replay.poll());
  CHECK(!replay.state().action(LogicalAction::Up).held);
  // 1: W down -> Up just_pressed
  CHECK(replay.poll());
  CHECK(replay.state().action(LogicalAction::Up).held);
  CHECK(replay.state().action(LogicalAction::Up).just_pressed);
  // 2: W held
  CHECK(replay.poll());
  CHECK(replay.state().action(LogicalAction::Up).held);
  CHECK(!replay.state().action(LogicalAction::Up).just_pressed);
  // 3: W released
  CHECK(replay.poll());
  CHECK(!replay.state().action(LogicalAction::Up).held);
  CHECK(replay.state().action(LogicalAction::Up).just_released);
  // 4: SearchControls + left stick
  CHECK(replay.poll());
  CHECK(replay.action_set() == ActionSetId::SearchControls);
  CHECK(replay.state().action_set == ActionSetId::SearchControls);
  CHECK(replay.state().action(LogicalAction::MoveStick).held);
  CHECK(replay.state().action(LogicalAction::MoveStick).magnitude > 0.0f);
  // 5: stick moved
  CHECK(replay.poll());
  CHECK(replay.state().action(LogicalAction::MoveStick).held);
  // 6: gamepad disconnected -> analog released
  CHECK(replay.poll());
  CHECK(!replay.state().action(LogicalAction::MoveStick).held);
  // 7: back to GameControls
  CHECK(replay.poll());
  CHECK(replay.action_set() == ActionSetId::GameControls);
  // 8: Cross down -> Confirm
  CHECK(replay.poll());
  CHECK(replay.state().action(LogicalAction::Confirm).held);
  CHECK(replay.state().action(LogicalAction::Confirm).just_pressed);
  // 9: Cross up -> Confirm released
  CHECK(replay.poll());
  CHECK(replay.state().action(LogicalAction::Confirm).just_released);
  CHECK(replay.finished());

  // set_action_set / set_search_controls mutate the active set.
  CHECK(replay.start());
  replay.set_search_controls(true);
  CHECK(replay.action_set() == ActionSetId::SearchControls);
  replay.set_search_controls(false);
  CHECK(replay.action_set() == ActionSetId::GameControls);
  replay.set_action_set(ActionSetId::SearchControls);
  CHECK(replay.action_set() == ActionSetId::SearchControls);
}

void test_mismatched_logical_event_rejected() {
  SampleReplay sample = build_valid_replay();
  if (sample.states.size() != 10) {
    CHECK_MSG(false, "sample replay build failed");
    return;
  }
  // Drop the recorded logical events from frame 1 (W down): raw input still
  // derives Up just_pressed while the replay records zero logical changes.
  ReplayData broken = sample.data;
  std::size_t erased = 0;
  auto& events = broken.frames[1].events;
  for (auto it = events.begin(); it != events.end();) {
    if (it->kind == InputEventKind::LogicalAction) {
      it = events.erase(it);
      ++erased;
    } else {
      ++it;
    }
  }
  CHECK(erased > 0);
  std::string validation;
  CHECK_MSG(dg::replay::validate_replay(broken, &validation), validation);

  ReplayRuntimeInput replay(broken);
  CHECK(replay.loaded());
  CHECK(replay.start());
  CHECK(replay.poll());  // frame 0 ok
  CHECK(!replay.poll());  // frame 1 mismatch
  CHECK(replay.finished());
  CHECK(replay.error().find("logical input mismatch") != std::string::npos);
  CHECK(replay.frame_index() == 1);

  // Alter a recorded logical action state instead of removing it.
  ReplayData altered = sample.data;
  bool altered_one = false;
  for (InputEvent& event : altered.frames[8].events) {
    if (event.kind == InputEventKind::LogicalAction &&
        event.logical_action == LogicalAction::Confirm) {
      event.action_state.held = !event.action_state.held;
      altered_one = true;
    }
  }
  CHECK(altered_one);
  ReplayRuntimeInput replay2(altered);
  CHECK(replay2.start());
  for (int i = 0; i < 8; ++i) {
    CHECK(replay2.poll());
  }
  CHECK(!replay2.poll());  // frame 8 mismatch
  CHECK(replay2.finished());
  CHECK(replay2.error().find("logical input mismatch") != std::string::npos);
  CHECK(replay2.error().find("Confirm") != std::string::npos);
}

void test_invalid_and_corrupt_replays() {
  // Constructor with invalid data: loaded() false, start() false, poll() idle.
  ReplayData invalid;
  invalid.header.fixed_dt = 0.0;
  ReplayRuntimeInput bad(std::move(invalid));
  CHECK(!bad.loaded());
  CHECK(!bad.start());
  CHECK(!bad.poll());
  CHECK(!bad.connected());
  CHECK(bad.idle_polls() == 1);
  CHECK(!bad.loaded());

  // Missing file.
  const std::string missing =
      (temp_file("dg_p27_runtime_replay_missing.dgrp")).string();
  std::error_code ec;
  std::filesystem::remove(missing, ec);
  std::string err = "stale";
  std::unique_ptr<ReplayRuntimeInput> replay =
      ReplayRuntimeInput::load_from_file(missing, dg::input::default_keyboard_config(),
                                         &err);
  CHECK(replay == nullptr);
  CHECK(!err.empty());
  CHECK(err != "stale");

  // Empty path.
  err.clear();
  replay = ReplayRuntimeInput::load_from_file("", dg::input::default_keyboard_config(),
                                               &err);
  CHECK(replay == nullptr);
  CHECK(err == "empty replay path");

  // Corrupted binary (CRC) is rejected by load_from_file.
  SampleReplay sample = build_valid_replay();
  if (sample.states.size() != 10) {
    CHECK_MSG(false, "sample replay build failed");
    return;
  }
  const std::filesystem::path bad_path = temp_file("dg_p27_runtime_replay_bad.dgrp");
  std::filesystem::remove(bad_path, ec);
  std::string save_err;
  CHECK(dg::replay::save_replay_file(sample.data, bad_path.string(),
                                     ReplayFormat::Binary, &save_err));
  {
    std::fstream file(bad_path, std::ios::in | std::ios::out | std::ios::binary);
    CHECK(file.good());
    file.seekp(0, std::ios::end);
    const auto size = file.tellp();
    CHECK(size > 16);
    file.seekp(static_cast<std::streamoff>(size) / 2);
    char c = 0;
    file.seekg(static_cast<std::streamoff>(size) / 2);
    file.get(c);
    c = static_cast<char>(c ^ 0x5A);
    file.seekp(static_cast<std::streamoff>(size) / 2);
    file.put(c);
    file.close();
  }
  err.clear();
  replay = ReplayRuntimeInput::load_from_file(bad_path.string(),
                                               dg::input::default_keyboard_config(),
                                               &err);
  CHECK(replay == nullptr);
  CHECK(!err.empty());

  // Corrupted JSON is rejected.
  const std::filesystem::path bad_json = temp_file("dg_p27_runtime_replay_bad.json");
  std::filesystem::remove(bad_json, ec);
  CHECK(dg::replay::save_replay_file(sample.data, bad_json.string(),
                                     ReplayFormat::Json, &save_err));
  {
    std::fstream file(bad_json, std::ios::in | std::ios::out | std::ios::binary);
    CHECK(file.good());
    file.seekp(0, std::ios::end);
    const auto size = file.tellp();
    file.seekp(static_cast<std::streamoff>(size) / 2);
    file.put('#');
    file.close();
  }
  err.clear();
  replay = ReplayRuntimeInput::load_from_file(bad_json.string(),
                                               dg::input::default_keyboard_config(),
                                               &err);
  CHECK(replay == nullptr);
  CHECK(!err.empty());

  std::filesystem::remove(bad_path, ec);
  std::filesystem::remove(bad_json, ec);
}

void test_empty_replay_finishes_after_start() {
  ReplayHeader header;
  header.scenario = "p27_empty";
  ReplayData data;
  data.header = header;
  std::string validation;
  CHECK_MSG(dg::replay::validate_replay(data, &validation), validation);
  ReplayRuntimeInput replay(data);
  CHECK(replay.loaded());
  CHECK(replay.frame_count() == 0);
  CHECK(replay.start());
  CHECK(!replay.poll());
  CHECK(replay.finished());
  CHECK(replay.error().empty());
  CHECK(replay.idle_polls() == 1);
}

}  // namespace

int main() {
  test_replay_file_roundtrip_and_state();
  test_semantic_actions();
  test_mismatched_logical_event_rejected();
  test_invalid_and_corrupt_replays();
  test_empty_replay_finishes_after_start();
  std::printf("dg_replay_runtime_input_tests: checks=%d failures=%d\n",
              g_checks, g_failures);
  return g_failures == 0 ? 0 : 1;
}
