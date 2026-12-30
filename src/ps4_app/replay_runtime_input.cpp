#include "ps4_app/replay_runtime_input.hpp"

#include <string>
#include <utility>
#include <vector>

#include "dg/replay/replay_codec.hpp"

namespace dg::ps4app {
namespace {

std::string action_summary(dg::input::LogicalAction action,
                           const dg::input::ActionState& state) {
  return std::string(dg::input::logical_action_name(action)) +
         (state.held ? ":held" : ":idle") +
         (state.just_pressed ? ":jp" : "") +
         (state.just_released ? ":jr" : "") +
         (state.repeated ? ":rep" : "") +
         " hf=" + std::to_string(state.held_frames);
}

}  // namespace

ReplayRuntimeInput::ReplayRuntimeInput(dg::replay::ReplayData data,
                                       dg::input::KeyboardConfig keyboard)
    : data_(std::move(data)),
      keyboard_(std::move(keyboard)),
      input_(data_.header.input_config, keyboard_) {
  std::string validation;
  if (!dg::replay::validate_replay(data_, &validation)) {
    load_error_ = validation.empty() ? "invalid replay data" : validation;
  }
}

ReplayRuntimeInput::~ReplayRuntimeInput() = default;

std::unique_ptr<ReplayRuntimeInput> ReplayRuntimeInput::load_from_file(
    const std::string& path, dg::input::KeyboardConfig keyboard,
    std::string* error) {
  if (error != nullptr) error->clear();
  if (path.empty()) {
    if (error != nullptr) *error = "empty replay path";
    return nullptr;
  }
  dg::replay::ReplayLoadResult loaded = dg::replay::load_replay_file(path);
  if (!loaded.ok) {
    if (error != nullptr) {
      *error = loaded.error.empty() ? "failed to load replay: " + path
                                    : loaded.error;
    }
    return nullptr;
  }
  auto replay = std::make_unique<ReplayRuntimeInput>(std::move(loaded.data),
                                                     std::move(keyboard));
  if (!replay->loaded()) {
    if (error != nullptr) *error = replay->load_error_;
    return nullptr;
  }
  return replay;
}

bool ReplayRuntimeInput::start() {
  if (!loaded()) return false;
  // Fresh InputManager so a restart is deterministic and identical to a newly
  // recorded input pipeline (configuration from the replay header).
  input_ = dg::input::InputManager(data_.header.input_config, keyboard_);
  raw_state_ = dg::input::RawInputFrame{};
  last_state_ = input_.state();
  cursor_ = 0;
  fresh_frames_ = 0;
  idle_polls_ = 0;
  error_.clear();
  finished_ = false;
  started_ = true;
  return true;
}

void ReplayRuntimeInput::stop() {
  // Feed one idle frame so held actions are released deterministically when
  // the runtime stops input, matching Ps4InputIntegration::stop().
  started_ = false;
  finished_ = true;
  raw_state_ = dg::input::RawInputFrame{};
  input_.update(raw_state_);
  last_state_ = input_.state();
}

bool ReplayRuntimeInput::poll() {
  if (!started_ || !loaded() || finished_ || !error_.empty()) {
    ++idle_polls_;
    return false;
  }
  if (cursor_ >= data_.frames.size()) {
    finished_ = true;
    ++idle_polls_;
    return false;
  }
  const dg::replay::ReplayFrame& frame = data_.frames[cursor_];
  if (!process_frame(frame)) {
    finished_ = true;
    return false;
  }
  ++cursor_;
  ++fresh_frames_;
  if (cursor_ >= data_.frames.size()) {
    finished_ = true;
  }
  return true;
}

bool ReplayRuntimeInput::process_frame(const dg::replay::ReplayFrame& frame) {
  const std::size_t frame_index = cursor_;
  std::vector<const dg::replay::InputEvent*> recorded_logical;
  for (const dg::replay::InputEvent& event : frame.events) {
    switch (event.kind) {
      case dg::replay::InputEventKind::RawKeyboard:
        raw_state_.keyboard.bits = event.keyboard_bits;
        break;
      case dg::replay::InputEventKind::RawGamepad:
        raw_state_.gamepad = event.gamepad;
        break;
      case dg::replay::InputEventKind::ActionSet:
        input_.set_action_set(event.action_set);
        break;
      case dg::replay::InputEventKind::LogicalAction:
        recorded_logical.push_back(&event);
        break;
      case dg::replay::InputEventKind::CoreEvent:
        // Core events belong to the state machine, not the input layer; the
        // PS4 runtime input adapter only reproduces the input stream.
        break;
    }
  }

  input_.update(raw_state_);
  const dg::input::FrameState& current = input_.state();

  // Re-derive the logical state from raw input and verify that the replay's
  // recorded logical events match what d07 produces (same rule as
  // ReplayPlayer::process_frame).
  struct ExpectedChange {
    dg::input::LogicalAction action;
    dg::input::ActionState state;
  };
  std::vector<ExpectedChange> expected;
  for (dg::input::LogicalAction action : dg::input::kAllLogicalActions) {
    if (!dg::replay::action_state_equal(last_state_.action(action),
                                        current.action(action))) {
      expected.push_back(ExpectedChange{action, current.action(action)});
    }
  }
  if (expected.size() != recorded_logical.size()) {
    return fail("frame " + std::to_string(frame_index) +
                ": logical input mismatch: replay records " +
                std::to_string(recorded_logical.size()) +
                " logical event(s), derived state changed " +
                std::to_string(expected.size()));
  }
  for (std::size_t i = 0; i < expected.size(); ++i) {
    const dg::replay::InputEvent& recorded = *recorded_logical[i];
    if (recorded.logical_action != expected[i].action ||
        recorded.action_set != current.action_set ||
        !dg::replay::action_state_equal(recorded.action_state,
                                        expected[i].state)) {
      return fail("frame " + std::to_string(frame_index) +
                  ": logical input mismatch at " + std::to_string(i) +
                  ": recorded " + action_summary(recorded.logical_action,
                                                 recorded.action_state) +
                  " set=" + dg::input::action_set_name(recorded.action_set) +
                  ", derived " + action_summary(expected[i].action,
                                                expected[i].state) +
                  " set=" + dg::input::action_set_name(current.action_set));
    }
  }
  last_state_ = current;
  return true;
}

bool ReplayRuntimeInput::fail(const std::string& message) {
  if (error_.empty()) error_ = message;
  return false;
}

void ReplayRuntimeInput::set_action_set(dg::input::ActionSetId set) {
  input_.set_action_set(set);
}

void ReplayRuntimeInput::set_search_controls(bool enabled) {
  input_.set_action_set(enabled ? dg::input::ActionSetId::SearchControls
                                : dg::input::ActionSetId::GameControls);
}

dg::input::ActionSetId ReplayRuntimeInput::action_set() const {
  return input_.action_set();
}

const dg::input::FrameState& ReplayRuntimeInput::state() const {
  return input_.state();
}

bool ReplayRuntimeInput::connected() const {
  return started_ && loaded() && !finished_;
}

}  // namespace dg::ps4app
