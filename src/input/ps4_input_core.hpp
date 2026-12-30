// Host-testable PS4 DualShock 4 input backend core.
//
// This header deliberately contains no PS4 SDK headers. The PS4-only
// translation unit `ps4_input.cpp` implements Ps4PadSource with OpenOrbis
// `scePad*`; host tests inject FakePs4PadSource (and the small fake `scePad*`
// library used to exercise ps4_input.cpp against a stub <orbis/Pad.h>).
#pragma once

#include <cstdint>

#include "input/backend.hpp"
#include "input/input_manager.hpp"
#include "input/ps4_pad_hook.hpp"
#include "input/raw_input.hpp"

namespace dg::input {

// OpenOrbis v0.5.4 include/orbis/_types/pad.h:5-6.
inline constexpr std::int32_t kPs4PadPortTypeStandard = 0;  // ORBIS_PAD_PORT_TYPE_STANDARD
inline constexpr std::int32_t kPs4PadPortTypeSpecial = 2;   // ORBIS_PAD_PORT_TYPE_SPECIAL

// Steam Input controller type/title for the only pad modeled here (c07
// analysis/input/ps4_mapping.json ds4_controllers entry).
inline constexpr const char* kPs4ControllerType = "controller_ps4";
inline constexpr const char* kPs4ControllerTitle = "DUALSHOCK 4";

// c07 pins only the first standard DualShock 4 (slot index 0, port type 0,
// DS4 VDF title "DUALSHOCK 4"). The orientation/touch/motion fields returned by
// OrbisPadData are intentionally not sampled: the shipped VDFs bind none of
// them (c07 section 3.2), and the three StickPadGyro actions are driven by the
// analog sticks only.
enum class Ps4PadReadApi : std::uint8_t {
  // scePadReadState(handle, &state): OpenOrbis samples read buttons + analog
  // fields from it, while Pad.md:108 claims it is button-only. Default, with
  // hardware verification pending; switch to Read if analog data stays zero.
  ReadState = 0,
  // scePadRead(handle, &state, 1): documented fallback for full analog state.
  Read = 1,
};

// Subset of OrbisPadInformation (_types/pad.h:121-132) kept as diagnostics
// only. These values are never fed into InputConfig deadzones without
// hardware evidence (c07 section 10.1).
struct Ps4ControllerInfo {
  float touchpad_density = 0.0f;
  std::uint16_t touch_resolution_x = 0;
  std::uint16_t touch_resolution_y = 0;
  std::uint8_t stick_deadzone_l = 0;
  std::uint8_t stick_deadzone_r = 0;
  std::uint8_t connection_type = 0;
  std::uint8_t count = 0;
  std::int32_t connected = 0;
  std::int32_t device_class = 0;
};

// Abstract scePad* surface. The PS4 implementation lives in ps4_input.cpp and
// calls OpenOrbis <orbis/Pad.h>; host tests use FakePs4PadSource.
class Ps4PadSource {
 public:
  virtual ~Ps4PadSource() = default;

  // scePadInit(): 0 on success, non-zero on failure (OpenOrbis Pad.md:70-76).
  virtual std::int32_t init() = 0;

  // scePadOpen(user_id, port_type, index, nullptr): >= 0 handle on success,
  // negative error on failure (OpenOrbis Pad.h:23, Pad.md:78-84).
  virtual std::int32_t open(std::int32_t user_id, std::int32_t port_type,
                            std::int32_t index) = 0;

  // Read one pad state through scePadReadState or scePadRead(handle, &state, 1).
  // Returns 0 on success and fills `out`; negative error on failure.
  virtual std::int32_t read(std::int32_t handle, Ps4PadReadApi api,
                            Ps4PadSample& out) = 0;

  // scePadClose(handle): 0 on success, non-zero on failure.
  virtual std::int32_t close(std::int32_t handle) = 0;

  // Optional diagnostic: scePadGetControllerInformation(handle, &info).
  // Returns 0 on success and fills `out`. Failures are non-fatal.
  virtual std::int32_t get_controller_info(std::int32_t handle,
                                           Ps4ControllerInfo& out) = 0;
};

struct Ps4BackendConfig {
  // User id resolved by the PS4 user-service flow (sceUserServiceGetInitialUser
  // or foreground user, c07 section 10.1). The caller supplies it; the backend
  // never opens a different user.
  std::int32_t user_id = 0;
  // ORBIS_PAD_PORT_TYPE_STANDARD == 0.
  std::int32_t port_type = kPs4PadPortTypeStandard;
  // First standard DualShock 4.
  std::int32_t index = 0;
  // Backoff between failed init/open/read attempts, in polled frames
  // (60 frames = ~1 s at 60 FPS, c07 section 10.2).
  std::uint32_t retry_interval_frames = 60;
  Ps4PadReadApi read_api = Ps4PadReadApi::ReadState;
  bool query_controller_info = true;
  // The 16 OpenOrbis v0.5.4 ScePadButtonDataOffset masks match the defaults;
  // override here if a future SDK header differs.
  Ps4PadLayout layout{};
};

struct Ps4BackendStats {
  std::uint64_t polls = 0;
  std::uint64_t init_attempts = 0;
  std::uint64_t init_failures = 0;
  std::uint64_t open_attempts = 0;
  std::uint64_t open_failures = 0;
  std::uint64_t read_ok = 0;
  std::uint64_t read_failures = 0;
  std::uint64_t disconnected_samples = 0;
  std::uint64_t close_calls = 0;
  std::uint64_t close_failures = 0;
  std::uint64_t info_queries = 0;
  std::uint64_t info_failures = 0;
  std::uint64_t reconnects = 0;
  std::uint64_t fresh_frames = 0;
};

// Implements d07 InputBackend over a Ps4PadSource. Lifecycle:
//   start() -> poll()... -> stop()
// poll() always writes an idle RawInputFrame first. It returns true only when
// a fresh, connected pad sample was read and converted through
// ps4_pad_sample_to_gamepad(); read/connected failures close the handle, feed
// idle frames and retry scePadOpen after retry_interval_frames. The source must
// outlive the backend.
class Ps4InputBackend final : public InputBackend {
 public:
  explicit Ps4InputBackend(Ps4PadSource& source, Ps4BackendConfig config = {});
  ~Ps4InputBackend() override;

  Ps4InputBackend(const Ps4InputBackend&) = delete;
  Ps4InputBackend& operator=(const Ps4InputBackend&) = delete;

  // Calls source.init() and attempts scePadOpen immediately. On failure the
  // backend remains started, feeds idle frames, and retries after
  // retry_interval_frames. Calling start() while started is a no-op that
  // returns whether a handle is currently open.
  bool start();

  // Closes an open handle (if any) and stops retry/read activity. Idempotent.
  void stop();

  // InputBackend implementation.
  bool poll(RawInputFrame& out) override;

  bool started() const { return started_; }
  bool init_ok() const { return init_ok_; }
  bool connected() const { return handle_ >= 0; }
  std::int32_t handle() const { return handle_; }
  std::uint32_t retry_countdown() const { return retry_countdown_; }

  const Ps4BackendConfig& config() const { return config_; }
  // Runtime switch for the OpenOrbis Pad.md:108 ReadState/Read question.
  void set_read_api(Ps4PadReadApi api) { config_.read_api = api; }
  void set_layout(const Ps4PadLayout& layout) { config_.layout = layout; }
  // Update the user id used by the next open() attempt (for example after
  // resolving it through the PS4 user service, task r26). Does not affect an
  // already-open handle.
  void set_user_id(std::int32_t user_id) { config_.user_id = user_id; }

  const Ps4ControllerInfo& controller_info() const { return controller_info_; }
  bool has_controller_info() const { return has_controller_info_; }
  const Ps4BackendStats& stats() const { return stats_; }

 private:
  bool attempt_init();
  bool attempt_open();
  void close_handle();
  void schedule_retry();

  Ps4PadSource& source_;
  Ps4BackendConfig config_;
  Ps4ControllerInfo controller_info_{};
  bool has_controller_info_ = false;
  bool started_ = false;
  bool init_ok_ = false;
  bool ever_opened_ = false;
  std::int32_t handle_ = -1;
  std::uint32_t retry_countdown_ = 0;
  Ps4BackendStats stats_{};
};

// Convenience wiring of Ps4InputBackend + d07 InputManager with explicit
// action-set switching for gameplay/search mode boundaries.
class Ps4InputSession {
 public:
  explicit Ps4InputSession(Ps4PadSource& source,
                           Ps4BackendConfig backend_config = {},
                           InputConfig input_config = {},
                           KeyboardConfig keyboard_config = default_keyboard_config());

  bool start() { return backend_.start(); }
  void stop() { backend_.stop(); }

  // Switch action set (delegates to InputManager::set_action_set; the first
  // update after a switch suppresses edges, c07 section 7 / d07 semantics).
  void set_action_set(ActionSetId set) { input_.set_action_set(set); }
  void set_search_controls(bool enabled) {
    input_.set_action_set(enabled ? ActionSetId::SearchControls : ActionSetId::GameControls);
  }
  ActionSetId action_set() const { return input_.action_set(); }

  // Polls the backend once and always updates InputManager with the returned
  // frame (an idle frame when the backend returns false), so releases fire on
  // disconnect. Returns backend.poll().
  //
  // poll() keeps the legacy frame-counted repeat path (DGRP v1 replay
  // compatibility). poll(dt_seconds) feeds the recovered UINavPCComponent
  // seconds-based float32 repeat chain (0.5 s hold wait, 0.15 s interval;
  // p46) through InputManager::update(raw, dt).
  bool poll();
  bool poll(double dt_seconds);

  Ps4InputBackend& backend() { return backend_; }
  const Ps4InputBackend& backend() const { return backend_; }
  InputManager& input() { return input_; }
  const InputManager& input() const { return input_; }
  const FrameState& state() const { return input_.state(); }

  bool action_held(LogicalAction action) const { return input_.action_held(action); }
  bool action_just_pressed(LogicalAction action) const {
    return input_.action_just_pressed(action);
  }
  bool action_just_released(LogicalAction action) const {
    return input_.action_just_released(action);
  }
  bool action_repeated(LogicalAction action) const {
    return input_.action_repeated(action);
  }

 private:
  Ps4InputBackend backend_;
  InputManager input_;
};

}  // namespace dg::input
