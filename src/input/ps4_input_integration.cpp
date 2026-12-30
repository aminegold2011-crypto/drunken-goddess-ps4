#include "input/ps4_input_integration.hpp"

#include <utility>

namespace dg::input {

Ps4InputIntegration::Ps4InputIntegration(Ps4PadSource& pad_source,
                                         Ps4UserServiceSource& user_source,
                                         Ps4InputIntegrationConfig config)
    : user_resolver_(user_source, config.user),
      config_(std::move(config)),
      session_(pad_source, config_.backend, config_.input, config_.keyboard) {}

Ps4InputIntegration::~Ps4InputIntegration() { stop(); }

bool Ps4InputIntegration::start() {
  ++stats_.start_calls;
  if (started_) {
    return user_ready_ && pad_started_ && session_.backend().connected();
  }
  started_ = true;
  user_ready_ = false;
  pad_started_ = false;
  user_retry_countdown_ = 0;

  const bool ready = start_pad_with_resolved_user();
  if (!user_ready_) {
    schedule_user_retry();
  }
  return ready;
}

void Ps4InputIntegration::stop() {
  session_.stop();
  // Feed one idle frame after closing the backend so held actions are
  // released deterministically for runtime consumers that stop input on
  // pause/teardown without polling again. ps4_input_core.cpp backend_.poll()
  // returns an idle frame without touching the SDK while stopped. Use the
  // timed overload with dt=0 so a release also clears the recovered timed
  // repeat state/timer while still emitting the release edge.
  session_.poll(0.0);
  user_resolver_.stop();
  started_ = false;
  user_ready_ = false;
  pad_started_ = false;
  user_retry_countdown_ = 0;
}

bool Ps4InputIntegration::poll() { return poll_impl(false, 0.0); }

bool Ps4InputIntegration::poll(double dt_seconds) {
  return poll_impl(true, dt_seconds);
}

bool Ps4InputIntegration::poll_impl(bool timed, double dt_seconds) {
  ++stats_.polls;
  if (started_ && !user_ready_) {
    if (user_retry_countdown_ > 0) {
      --user_retry_countdown_;
    }
    if (user_retry_countdown_ == 0) {
      const bool ready = start_pad_with_resolved_user();
      if (!ready && !user_ready_) {
        schedule_user_retry();
      }
    }
  }

  // Ps4InputSession::poll always updates InputManager, including with an
  // idle frame while the backend is stopped or retrying.
  const bool fresh = timed ? session_.poll(dt_seconds) : session_.poll();
  if (fresh) {
    ++stats_.fresh_frames;
  } else {
    ++stats_.idle_frames;
  }
  return fresh;
}

void Ps4InputIntegration::set_action_set(ActionSetId set) {
  session_.set_action_set(set);
}

void Ps4InputIntegration::set_search_controls(bool enabled) {
  session_.set_search_controls(enabled);
}

ActionSetId Ps4InputIntegration::action_set() const {
  return session_.action_set();
}

const FrameState& Ps4InputIntegration::state() const {
  return session_.state();
}

bool Ps4InputIntegration::connected() const {
  return pad_started_ && session_.backend().connected();
}

bool Ps4InputIntegration::start_pad_with_resolved_user() {
  if (!user_ready_) {
    ++stats_.user_resolve_attempts;
    if (!user_resolver_.start()) {
      return false;
    }
    user_ready_ = true;
    ++stats_.user_ready_events;
    session_.backend().set_user_id(user_resolver_.user_id());
  }

  if (!pad_started_) {
    ++stats_.pad_start_attempts;
    pad_started_ = true;
    const bool opened = session_.start();
    if (!opened) {
      ++stats_.pad_start_failures;
      return false;
    }
  }
  return session_.backend().connected();
}

void Ps4InputIntegration::schedule_user_retry() {
  user_retry_countdown_ = config_.user_retry_interval_frames;
}

}  // namespace dg::input
