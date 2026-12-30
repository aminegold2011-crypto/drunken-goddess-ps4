// Replay-backed RuntimeInput for the PS4 runtime (task p27).
//
// Drives the same d07 InputManager pipeline used by the hardware
// Ps4RuntimeInput, but feeds recorded raw keyboard/gamepad/action-set events
// from a validated dg::replay ReplayData (binary .dgrp or JSON) frame by
// frame.  Every frame re-derives the logical action state and verifies it
// against the logical events recorded in the replay (identical check to
// dg::replay::ReplayPlayer), so a mismatched replay is reported instead of
// silently producing wrong input.
//
// No PS4 SDK header is included: this class is host-testable and is wired into
// Ps4RuntimePorts when Ps4RuntimeConfig::replay_path is non-empty (console
// input replay, --replay PATH).
#pragma once

#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>

#include "dg/replay/replay_types.hpp"
#include "input/input_manager.hpp"
#include "input/runtime_input.hpp"

namespace dg::ps4app {

class ReplayRuntimeInput final : public dg::input::RuntimeInput {
 public:
  // `data` must already be a complete replay (validated in the constructor;
  // invalid data leaves loaded()==false and error() populated).
  explicit ReplayRuntimeInput(
      dg::replay::ReplayData data,
      dg::input::KeyboardConfig keyboard = dg::input::default_keyboard_config());

  ~ReplayRuntimeInput() override;

  ReplayRuntimeInput(const ReplayRuntimeInput&) = delete;
  ReplayRuntimeInput& operator=(const ReplayRuntimeInput&) = delete;

  // Loads a replay file through dg::replay::load_replay_file() (binary .dgrp
  // or JSON auto-detected).  Returns nullptr and fills *error when the file
  // cannot be read, decoded or validated.
  static std::unique_ptr<ReplayRuntimeInput> load_from_file(
      const std::string& path,
      dg::input::KeyboardConfig keyboard = dg::input::default_keyboard_config(),
      std::string* error = nullptr);

  // RuntimeInput.
  bool start() override;
  void stop() override;
  bool poll() override;
  void set_action_set(dg::input::ActionSetId set) override;
  void set_search_controls(bool enabled) override;
  dg::input::ActionSetId action_set() const override;
  const dg::input::FrameState& state() const override;
  bool connected() const override;

  bool loaded() const { return load_error_.empty(); }
  bool started() const { return started_; }
  // True once all frames were consumed or a replay consistency error was hit.
  bool finished() const { return finished_; }
  // Frame 0..N-1 was verified; empty until a mismatch occurs.
  const std::string& error() const { return error_; }
  std::size_t frame_index() const { return cursor_; }
  std::size_t frame_count() const { return data_.frames.size(); }
  std::uint64_t fresh_frames() const { return fresh_frames_; }
  std::uint64_t idle_polls() const { return idle_polls_; }
  const dg::replay::ReplayData& data() const { return data_; }

 private:
  bool process_frame(const dg::replay::ReplayFrame& frame);
  bool fail(const std::string& message);

  dg::replay::ReplayData data_;
  dg::input::KeyboardConfig keyboard_;
  dg::input::InputManager input_;
  dg::input::RawInputFrame raw_state_{};
  dg::input::FrameState last_state_{};
  std::size_t cursor_ = 0;
  bool started_ = false;
  bool finished_ = false;
  std::string load_error_;
  std::string error_;
  std::uint64_t fresh_frames_ = 0;
  std::uint64_t idle_polls_ = 0;
};

}  // namespace dg::ps4app
