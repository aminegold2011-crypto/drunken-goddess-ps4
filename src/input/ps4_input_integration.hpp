// PS4 DualShock 4 input integration adapter (task r26).
//
// Composes the s04 pad backend/session (Ps4InputSession) with the user-service
// resolver (Ps4UserResolver) so the resolved PS4 user id, not a hard-coded
// caller value, feeds scePadOpen(). No PS4 SDK header is included here; host
// tests inject fake Ps4PadSource / Ps4UserServiceSource implementations and
// the PS4-only glue is compiled separately against fake_orbis headers.
//
// Ps4InputIntegration implements RuntimeInput (input/runtime_input.hpp), the
// isolated hook consumed by r11's runtime loop.
#pragma once

#include <cstdint>

#include "input/ps4_input_core.hpp"
#include "input/ps4_user_service.hpp"
#include "input/runtime_input.hpp"

namespace dg::input {

struct Ps4InputIntegrationConfig {
  Ps4BackendConfig backend{};
  Ps4UserConfig user{};
  InputConfig input{};
  KeyboardConfig keyboard = default_keyboard_config();
  // Backoff between failed user-service init/resolve attempts, in polled
  // frames. Pad-open retries use Ps4BackendConfig::retry_interval_frames.
  std::uint32_t user_retry_interval_frames = 60;
};

struct Ps4InputIntegrationStats {
  std::uint64_t polls = 0;
  std::uint64_t start_calls = 0;
  std::uint64_t user_resolve_attempts = 0;
  std::uint64_t user_ready_events = 0;
  std::uint64_t pad_start_attempts = 0;
  std::uint64_t pad_start_failures = 0;
  std::uint64_t fresh_frames = 0;
  std::uint64_t idle_frames = 0;
};

class Ps4InputIntegration final : public RuntimeInput {
 public:
  Ps4InputIntegration(Ps4PadSource& pad_source,
                      Ps4UserServiceSource& user_source,
                      Ps4InputIntegrationConfig config = {});
  ~Ps4InputIntegration() override;

  Ps4InputIntegration(const Ps4InputIntegration&) = delete;
  Ps4InputIntegration& operator=(const Ps4InputIntegration&) = delete;

  // RuntimeInput.
  bool start() override;
  void stop() override;
  bool poll() override;
  bool poll(double dt_seconds) override;
  void set_action_set(ActionSetId set) override;
  void set_search_controls(bool enabled) override;
  ActionSetId action_set() const override;
  const FrameState& state() const override;
  bool connected() const override;

  bool started() const { return started_; }
  bool user_ready() const { return user_ready_; }
  bool pad_started() const { return pad_started_; }
  std::int32_t user_id() const { return user_resolver_.user_id(); }
  Ps4UserResolveMethod user_method() const { return user_resolver_.method(); }
  const Ps4InputIntegrationConfig& config() const { return config_; }
  const Ps4InputIntegrationStats& stats() const { return stats_; }

  Ps4UserResolver& user_resolver() { return user_resolver_; }
  const Ps4UserResolver& user_resolver() const { return user_resolver_; }
  Ps4InputSession& session() { return session_; }
  const Ps4InputSession& session() const { return session_; }
  Ps4InputBackend& backend() { return session_.backend(); }
  const Ps4InputBackend& backend() const { return session_.backend(); }
  InputManager& input() { return session_.input(); }
  const InputManager& input() const { return session_.input(); }

 private:
  // Shared poll body. timed=false feeds the legacy frame-counted
  // InputManager::update(raw) path; timed=true feeds update(raw, dt).
  bool poll_impl(bool timed, double dt_seconds);
  // Resolves the user id once if needed, pushes it into the pad backend
  // config and starts the pad session. Returns true only when the pad handle
  // is open and ready.
  bool start_pad_with_resolved_user();
  void schedule_user_retry();

  Ps4UserResolver user_resolver_;
  Ps4InputIntegrationConfig config_;
  Ps4InputSession session_;
  bool started_ = false;
  bool user_ready_ = false;
  bool pad_started_ = false;
  std::uint32_t user_retry_countdown_ = 0;
  Ps4InputIntegrationStats stats_{};
};

}  // namespace dg::input
